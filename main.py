from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel
import yaml
import subprocess
import os
import traceback
import asyncio
from typing import List, Optional

app = FastAPI(title="NotebookLM Web Service")

# notebooklm CLI 很可能无法并发运行（共享会话/本地状态）。
# 用全局锁把 ask 串行化：A 进行中时，B 排队等待，避免请求失败。
ASK_LOCK = asyncio.Lock()

# Load configuration
def load_config():
    config_path = os.path.join(os.path.dirname(__file__), "config.yml")
    with open(config_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

# Pydantic models
class Notebook(BaseModel):
    id: str
    name: str

class AskRequest(BaseModel):
    notebook_id: str
    question: str

class AskResponse(BaseModel):
    answer: str

# API Routes
@app.get("/api/notebooks")
async def get_notebooks():
    """Return list of allowed notebooks from config"""
    config = load_config()
    notebooks = config.get("allowed_notebooks", [])
    return {"notebooks": notebooks}

@app.post("/api/ask", response_model=AskResponse)
async def ask_notebook(request: AskRequest):
    """Ask a question to a specific notebook"""
    config = load_config()
    allowed_ids = {nb["id"] for nb in config.get("allowed_notebooks", [])}
    
    # Validate notebook_id
    if request.notebook_id not in allowed_ids:
        raise HTTPException(status_code=403, detail=f"Notebook not allowed: {request.notebook_id}")
    
    try:
        # Call notebooklm ask command with -n flag
        cmd = ["notebooklm", "ask", "-n", request.notebook_id, request.question]

        # Set up environment with proxy
        env = os.environ.copy()
        env["https_proxy"] = "http://127.0.0.1:30000"
        env["http_proxy"] = "http://127.0.0.1:30000"

        async with ASK_LOCK:
            print(f"Executing (serialized): {' '.join(cmd)}")

            # subprocess.run 会阻塞事件循环；放到线程池里执行
            def _run():
                return subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=300,
                    env=env,
                )

            result = await asyncio.to_thread(_run)

        print(f"Return code: {result.returncode}")
        print(f"Stderr: {result.stderr[:500]}")

        if result.returncode != 0:
            raise HTTPException(
                status_code=500,
                detail=f"notebooklm command failed: {result.stderr}",
            )

        return AskResponse(answer=result.stdout)

    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=504, detail="Request timeout")
    except Exception as e:
        print(f"Exception: {str(e)}")
        print(traceback.format_exc())
        raise HTTPException(status_code=500, detail=str(e))

# Serve static files
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
async def root():
    return FileResponse("static/index.html")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
