# notebooklm-web

一个极简的 NotebookLM Web 前端 + FastAPI 后端封装：让你把自己的 NotebookLM 笔记通过网页分享给别人使用（对方不需要 Google 账号），但 **所有提问都会使用你的 Google 会话/权限**。

> 适合：私域、小范围、可信朋友/同事。
> 
> 不适合：公网开放、匿名用户、大规模并发。

## Features

- 左侧：Notebook 列表（来自 `config.yml` 白名单）
- 右侧：提问与回答（Markdown 渲染在前端完成）
- 后端调用 `notebooklm` CLI：`notebooklm ask -n <id> "<question>"`
- 代理支持：通过环境变量为 CLI 注入 `http_proxy/https_proxy`
- 并发保护：后端对 `notebooklm ask` 做了串行化（排队等待），避免并发调用导致失败

## Security / 风险说明（务必阅读）

这个项目的核心机制是“**复用你的 Google 登录态**”。因此风险非常明确：

- 任何访问者都可能间接访问到你 NotebookLM 能访问的内容
- 访问者的提问内容会与你账号的使用痕迹相关
- 如果你把服务公开到公网，等于把你的 NotebookLM 权限公开

强烈建议：

- 只给可信的人使用（最好加一层访问控制：Basic Auth / Zero Trust / VPN）
- 不要把敏感笔记加入白名单
- 限流：避免被刷爆、触发 Google/Cloudflare 风控

## Requirements

- Python 3.10+
- `notebooklm` CLI 已安装并可在服务器上运行
- 本机可用的 Google 登录态（由 `notebooklm login` 维护）

Python 依赖见 `requirements.txt`。

## Project Structure

- `main.py`：FastAPI 后端（API + 静态页面）
- `static/`：前端静态文件（index.html / js / css）
- `config.yml`：允许访问的 notebooks 白名单
- `docker-compose.yml`：Docker 启动（若你用 Docker）

## Config

编辑 `config.yml`：

```yml
allowed_notebooks:
  - id: 30cf1daf-7cf4-482d-b0aa-f4b8a0c9e2e8
    name: PDMS12.1 用户手册
  - id: ccf4ab95-4736-43aa-9378-e5d6c7b8a9f0
    name: E3D2.1 用户手册
```

> 注意：后端会校验 `notebook_id` 必须在白名单中。

## Run (Local)

```bash
cd /mnt/f/notebooklm-web
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 main.py
```

访问：`http://127.0.0.1:8001/`

## Run (Docker)

```bash
docker compose up -d --build
```

> 如果你的 `notebooklm` CLI / 登录态在宿主机（而不是容器）里，建议用 host network 或把必要的目录挂载进容器。

## Token / Login

典型做法：

- 在服务器上执行一次：`notebooklm login`
- 之后定时刷新登录态（可用脚本每小时触发一次 login）

## Concurrency / 并发说明

NotebookLM CLI 通常不支持并发（共享会话/本地 state/锁文件）。

后端实现为：

- 同一时刻只跑 1 个 `notebooklm ask`
- 其他请求 **排队等待**（不会直接失败）

## Troubleshooting

### 1) 前端报错：`Unexpected end of JSON input`

含义：前端在 `resp.json()` 解析时，响应体为空或被中途断开。

常见原因：
- 你本地开了网络代理，导致到你的服务域名（例如 `your.domain.com`）的请求被代理中断
- 上游/隧道层超时（长时间等待 NotebookLM 回复）

建议：
- 先关闭本地代理测试
- 或改前端容错：先 `resp.text()` 再尝试 JSON.parse（可增强鲁棒性）

### 2) 403：`Notebook not allowed`

你提交的 `notebook_id` 不在 `config.yml` 白名单中。

## License

MIT
