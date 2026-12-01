# Thiết lập vòng lặp phát triển với bind mount hoặc Compose Watch

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Thực hành tổng hợp  
> **Bài học:** Thiết lập vòng lặp phát triển với bind mount hoặc Compose Watch

## Mục tiêu học tập

Sau bài thực hành, bạn có thể:

1. Dựng vòng lặp **sửa file trên host → đồng bộ tới container → quan sát thay đổi → chạy test**, mà không phải rebuild toàn bộ stack cho mỗi lần sửa mã nguồn.
2. Phân biệt **bind mount** (filesystem host xuất hiện trực tiếp tại container path) với **Compose Watch** (Compose CLI theo dõi thay đổi và áp dụng hành động cho container/image).
3. Chọn đúng hành động của Compose Watch: `sync` cho file đọc lại lúc runtime, `sync+restart` cho mã cần khởi động lại tiến trình và `rebuild` cho thay đổi Dockerfile/dependency.
4. Giải thích vì sao **file đã xuất hiện trong container** không đồng nghĩa **process đã nạp lại code**, và vì sao `docker compose restart` khác `up --build` hay `up --force-recreate`.
5. Dùng file Compose nền cùng hai overlay được chọn tường minh: `compose.bind.yaml` và `compose.watch.yaml`; tránh khởi động cả hai chế độ rồi cạnh tranh host port.
6. Dựng stack Docker Compose gồm Python API, PostgreSQL 17, frontend/backend networks, named volume, file-backed secret, healthcheck và one-off HTTP/SQL smoke tests.
7. Cấu hình quyền ghi path container cho Compose Watch, hiểu vai trò `USER`, `COPY --chown`, thư mục đích và các giới hạn trên Docker Desktop, WSL2, macOS, Linux.
8. Kiểm tra `docker compose config`, `ps`, `logs`, `exec`, `run`, `watch`, `port` và trạng thái test theo đúng project để cô lập lỗi.
9. Thiết kế `ignore` patterns và `.dockerignore` phù hợp, không đồng bộ secrets, Git metadata, database dumps, uploads hoặc dependency caches một cách vô ý.
10. Tạo một bài kiểm thử tái hiện được cho **file nội dung**, **Python code revision**, **Dockerfile**, **SQL persistence** và xử lý các lỗi port, quyền, Watch events, stale image.
11. Không mang bind source, `develop.watch` hoặc debug endpoints từ môi trường dev sang release, và biết vì sao Compose Watch **không phải** hot reload production.
12. Tổng kết tiêu chí chọn workflow theo chi phí I/O, tính ổn định, trải nghiệm developer, độ tái tạo và mức bảo vệ dữ liệu.

## 1. Bài toán tích hợp và tiêu chí đầu ra

Trong một ứng dụng nhiều container, developer thường phải đợi `docker compose build`, `up` rồi mới kiểm được một thay đổi nhỏ. Nếu API có database và volume, rebuild liên tục gây mất thời gian nhưng **không cần thiết** khi bạn chỉ sửa file Python hoặc nội dung text.

Ở chiều ngược lại, bind toàn bộ repository vào container có thể:

- Làm mất ý nghĩa của code đã `COPY` trong image.
- Đè file cài đặt sẵn hoặc dependency directory bằng thư mục host.
- Tạo khác biệt UID/GID, line endings, file watching giữa Linux, macOS, Windows/WSL2.
- Làm việc reload/import code trở nên mơ hồ nếu process giữ module trong memory.
- Mở rộng khả năng container thấy `.env`, private keys, Git metadata hoặc secrets nếu mount quá rộng.
- Làm môi trường dev dễ chạy nhưng release không còn tái tạo chỉ từ image artifact.

**Mục tiêu thực hành:** chọn một trong hai cách phát triển có kiểm soát, đo kết quả từ HTTP/SQL, trong khi database **không mất dữ liệu khi API được recreate**.

### 1.1. Ba loại thay đổi sẽ thực hành

| Thứ sửa trên host | Ứng dụng sử dụng khi nào? | Bind mount | Compose Watch |
| --- | --- | --- | --- |
| `api/content/message.txt` | Được API đọc **mỗi request** | Nội dung mới hiện ở request sau | `sync` đưa file vào container, không cần restart |
| `api/app.py` với `REVISION = "code-v1"` | Import/execution **khi process Python start** | File mới có mặt nhưng phải restart process | `sync+restart` đồng bộ rồi restart service |
| `api/Dockerfile` | Quyết định image khi build | Restart **không** đủ để áp dụng thay đổi Dockerfile | `rebuild` rồi để Compose recreate theo workflow Watch |

**Không đánh đồng ba cơ chế:** file visibility, process reload và image rebuild là ba tầng riêng.

### 1.2. Tiêu chí hoàn thành

Học viên phải chứng minh bằng output thực tế rằng:

- Stack lõi `db` và `api` healthy trong môi trường lab.
- HTTP trả `message=hello-from-source-v1`, `revision=code-v1` ban đầu.
- Chỉnh `message.txt` thành `hello-from-source-v2` thì HTTP thấy nội dung mới **không phải rebuild image**.
- Chỉnh Python constant thành `code-v2` chỉ được HTTP phản ánh **sau process restart/recreate phù hợp**.
- Watch rebuild nhận thay đổi Dockerfile, nhưng không xóa named volume PostgreSQL.
- One-off smoke tests đi từ container cùng Docker network, không phụ thuộc chỉ vào `localhost` của host.
- `db-smoke` chứng minh PostgreSQL đã nhận SQL authentication và giữ một record marker.
- Không có password thật, data dump, Docker socket hoặc toàn repo bị mount/sync trong cấu hình dev.

### 1.3. Sơ đồ đường request và thay đổi

~~~mermaid
flowchart LR
  DEV["Editor / Git working tree"] -->|"Bind hoặc Watch"| F["/app/app.py<br/>/app/content/message.txt"]
  F --> API["Python API<br/>:8000"]
  API -->|"db:5432"| DB[("PostgreSQL<br/>pg_data")]
  HOST["HTTP client host"] -->|"127.0.0.1:8086"| API
  SMOKE["HTTP smoke<br/>frontend network"] -->|"api:8000"| API
  DBSMOKE["SQL smoke<br/>backend network"] -->|"psql db:5432"| DB
~~~

Chỉ API publish host port; DB không mở `5432` trên host. Host port `8086` là ví dụ local-only, không được mặc nhiên suy rằng port đó an toàn để công khai trên một host production.

## 2. Khái niệm cốt lõi: edit, sync, reload, restart, rebuild, recreate

### 2.1. Edit trên host

Editor ghi thay đổi xuống filesystem host: file có thể được chỉnh trực tiếp hoặc save bằng thao tác ghi file tạm rồi rename/atomic replace. Công cụ Watch và bind mount có thể phát hiện/hành xử khác nhau khi gặp các kiểu save này trên từng hệ điều hành.

### 2.2. Bind mount

~~~yaml
services:
  api:
    volumes:
      - ./api/app.py:/app/app.py:ro
~~~

Với bind mount, path host được trình bày tại target container theo cơ chế filesystem Docker. Khi host sửa file, ứng dụng **có thể** nhìn thấy bytes mới ngay lúc nó đọc lại. Tuy nhiên process Python đã import file **không tự reload chỉ vì file thay đổi**.

Bind mount không làm Docker Compose tự biết cần `restart`/`build`; bạn tự chạy lệnh hoặc dùng một watcher của ứng dụng/framework.

### 2.3. Compose Watch

Khi hỗ trợ trên Docker Compose plugin đang dùng, service có thể định nghĩa:

~~~yaml
develop:
  watch:
    - action: sync
      path: ./api/content
      target: /app/content
~~~

Sau khi chạy `docker compose watch` hoặc dùng Watch mode tương ứng của `docker compose up`, Compose CLI theo dõi file host rồi thực hiện hành động được cấu hình. `develop.watch` là **workflow dev**, không phải một daemon mặc định tự chạy mãi chỉ vì container đang chạy.

### 2.4. `sync`

- Đồng bộ file thay đổi từ host vào container target.
- Không tự restart process.
- Thích hợp cho file được app đọc mỗi request, static assets hoặc code có hot-reloader **riêng**.
- Nếu ứng dụng cache nội dung lúc startup, `sync` thôi chưa đủ.

### 2.5. `sync+restart`

- Đồng bộ file rồi restart container/service theo semantics plugin.
- Phù hợp cho app demo chạy `python app.py` không có internal reload.
- Tạo khoảng gián đoạn ngắn trong lúc process restart; health status có thể chuyển tạm.
- Khả năng hỗ trợ action phụ thuộc Compose plugin version; kiểm `docker compose version`, `docker compose watch --help` và cấu hình thực tế. Nếu không được hỗ trợ, dùng `sync` + restart thủ công hoặc cập nhật plugin.

### 2.6. `rebuild`

- Build lại image theo build context/Dockerfile, rồi cập nhật service theo Compose Watch workflow.
- Cần thiết khi Dockerfile, dependency build hoặc các file thuộc layer build thay đổi.
- `rebuild` thường chậm hơn `sync`; không áp dụng nó cho mọi lần sửa text.
- `rebuild` API **không đồng nghĩa rebuild hoặc xóa PostgreSQL volume**.

### 2.7. Phân biệt Docker Compose CLI commands

| Lệnh | Mục tiêu | Điều không được suy ra |
| --- | --- | --- |
| `docker compose up -d` | Tạo/chạy/reconcile services theo model | Không tự quan sát file nếu chưa bật Watch |
| `docker compose up -d --build` | Build image có `build` rồi tạo/chạy stack | Không phải công cụ hot reload |
| `docker compose restart api` | Restart container/process đang có | Không tự áp dụng thay đổi env/image/mount config trong Compose |
| `docker compose up -d --force-recreate api` | Recreate container theo model được chọn | Không tự build lại nếu image chưa thay |
| `docker compose watch` | Theo dõi host changes và thực thi `develop.watch` | Không phải một container daemon chạy độc lập mãi |
| `docker compose up --watch` | Kết hợp chạy stack và watch theo CLI hỗ trợ | Không thay nguyên tắc kiểm health/SQL |
| `docker compose config` | Hiện model hiệu lực sau interpolation/merge | Không xác nhận runtime thực sự ready |
| `docker compose logs -f api` | Theo dõi stdout/stderr của container | Không chứng minh Watch đang được bật |

Nếu cần đổi `environment`, `ports`, `networks` hoặc `volumes`, thường phải áp dụng model bằng `up` để Compose recreate container nếu cần. **Restart process không thay cấu hình container đã được tạo.**

## 3. Chọn bind hay Watch bằng bài toán cụ thể

| Tiêu chí | Bind mount | Compose Watch |
| --- | --- | --- |
| Cơ chế cập nhật | Host filesystem xuất hiện tại target | CLI theo dõi, sync/restart/rebuild có chủ đích |
| Cần process reload? | Có nếu code không tự reload | Có thể dùng `sync+restart` |
| File lớn hoặc cây thư mục rộng | Mount toàn cây có thể tạo I/O cross-OS đáng kể | Đồng bộ có chọn lọc; vẫn có overhead Watch |
| Bảo vệ source path | Chọn mount cực hẹp, read-only khi có thể | Chọn `path`, `ignore`, `target` cực hẹp |
| Phụ thuộc CLI đang chạy? | Không, mount tồn tại khi container sống | Có, phải chạy/watch process để nhận edits |
| Dependency/build changes | Cần build/recreate thủ công | `rebuild` đúng file thay đổi |
| Quyền ghi phía container | Có thể dùng bind read-only nếu app chỉ đọc | Sync cần quyền ghi target trong container |
| Docker Desktop/WSL2 | Cần kiểm hiệu năng file sharing | Cần kiểm filesystem events và sync permissions |
| Độ trung thực với release image | Source bind có thể đè code image | Watch cũng sửa filesystem dev container, không phải release |
| Phù hợp nhất | Dev đơn giản, frameworks có reload riêng | Dev cần action-driven sync/restart/rebuild |

**Không có lựa chọn luôn tốt hơn.** Hãy đo latency của một change nhỏ, CPU/I/O, logs và độ ổn định khi rename/save; chọn theo platform và repo thực tế.

## 4. Điều kiện tiên quyết và phạm vi an toàn

### 4.1. Yêu cầu môi trường

- Docker Engine hoặc Docker Desktop được cài và daemon reachable.
- Docker Compose **plugin v2** với các tính năng Watch phù hợp; xác minh CLI thay vì suy đoán vì phiên bản có thể thay đổi.
- Bash/Zsh hoặc PowerShell để tạo file và chạy lệnh.
- HTTP client trên host (`curl` hoặc `Invoke-RestMethod`).
- Port host `8086` rảnh, hoặc đặt `APP_PORT` khác khi chạy.
- Quyền tạo Docker containers, build image và bind mount trong workspace riêng.

~~~bash
docker context show
docker version
docker compose version
docker compose watch --help
~~~

Nếu help không nhận lệnh/action cần thiết, cập nhật Compose plugin theo quy trình môi trường **hoặc** hoàn thành nhánh bind mount trước. Không yêu cầu tất cả người học dùng một phiên bản chính xác không được kiểm chứng.

### 4.2. Không làm bài trên host production

- Không dùng secret production, DB volume production hoặc external volume dùng chung.
- Không bind thư mục người dùng rộng, `~/.ssh`, Docker socket hoặc directory chứa mật khẩu.
- Không publish DB ra host.
- Không `docker compose down -v` nếu chưa chấp nhận xóa data lab thuộc đúng project.
- Với remote Docker context, bind source path có ngữ nghĩa trên host/Engine được quản lý; tài liệu này ưu tiên **local Docker Engine/Desktop**.

### 4.3. Lưu ý Linux, macOS, Windows/WSL2

- **Linux native:** owner UID/GID của source/target và quyền ghi trong container ảnh hưởng cả bind/Watch.
- **Docker Desktop macOS/Windows:** filesystem sharing, file event translation, case sensitivity và I/O latency có thể khác Linux.
- **WSL2:** đặt source code trong filesystem distro Linux thường giúp trải nghiệm container/Linux file watcher ổn định hơn so với host NTFS qua `/mnt/c`, nhưng cần đo trong môi trường thực.
- **Windows PowerShell 5.1:** thao tác tạo file UTF-8 với `Set-Content` có thể sinh encoding/BOM khác kỳ vọng; ví dụ dùng .NET `WriteAllText` không BOM khi cần.
- **macOS/Windows:** đừng mặc định `chmod 777` giải quyết vấn đề ownership; kiểm cả Docker Desktop file-sharing permissions.
- Nếu container không có `curl`/`ss`/`nslookup`, lab dùng Python standard library thay vì cài thêm tools vào image.

## 5. Tổ chức dự án và vòng lặp thao tác

### 5.1. Cấu trúc thư mục

~~~text
compose-devloop-lab/
├── compose.yaml
├── compose.bind.yaml
├── compose.watch.yaml
├── compose.release.yaml
├── .gitignore
├── .env.release.example
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── app.py
│   └── content/
│       └── message.txt
├── scripts/
│   └── check_release_model.py
└── local-secrets/
    └── db_password.txt
~~~

`compose.yaml` là nền: mô tả services, networks, volume, secret và healthcheck. **Không có source bind hoặc `develop.watch` trong file nền.**

`compose.bind.yaml` và `compose.watch.yaml` là **hai lựa chọn thay thế nhau**, không được ghép cả hai. `compose.release.yaml` chỉ dùng cho phần kiểm “dev config không đi vào release”, không phải bản deployment Internet hoàn chỉnh.

### 5.2. Chuẩn bị Bash/Zsh

~~~bash
mkdir -p compose-devloop-lab/api/content
mkdir -p compose-devloop-lab/local-secrets compose-devloop-lab/scripts
cd compose-devloop-lab

umask 077
printf '%s' 'devloop-lab-only-not-production' \
  > local-secrets/db_password.txt
printf '%s\n' 'hello-from-source-v1' \
  > api/content/message.txt

# Với lab local: bảo vệ traversal thư mục host; file phải
# có quyền đọc phù hợp với container dùng secret.
chmod 0700 local-secrets
chmod 0644 local-secrets/db_password.txt
~~~

Lưu ý quyền secret `0644` chỉ là đánh đổi của lab **file-backed** để container không cùng UID có thể đọc; directory host `0700` hạn chế host traversal theo DAC. Khi secret được mount vào container, quyền đọc có thể rộng hơn yêu cầu production. Với môi trường thật dùng secret manager/group/ACL phù hợp, không sao chép mode lab theo máy móc.

### 5.3. Chuẩn bị Windows PowerShell

~~~powershell
New-Item -ItemType Directory -Force compose-devloop-lab\api\content | Out-Null
New-Item -ItemType Directory -Force compose-devloop-lab\local-secrets | Out-Null
New-Item -ItemType Directory -Force compose-devloop-lab\scripts | Out-Null
Set-Location compose-devloop-lab

[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'local-secrets\db_password.txt'),
  'devloop-lab-only-not-production',
  (New-Object System.Text.UTF8Encoding($false))
)
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'api\content\message.txt'),
  "hello-from-source-v1`n",
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

Windows NTFS ACL không tự tương đương mode Linux `0600`. Với credential thật cần kiểm owner, ACL và quy tắc file sharing; ví dụ chỉ tạo password thử nghiệm.

### 5.4. File `.gitignore`

~~~gitignore
local-secrets/
.env
.env.*
!.env.release.example
backups/
uploads/
__pycache__/
*.pyc
*.dump
*.key
*.pem
~~~

`.gitignore` không xóa credential đã từng commit vào history; nếu thật sự lộ phải revoke/rotate. `.dockerignore` giới hạn build context và có mục đích khác. Không commit file chứa mật khẩu, CI tokens hoặc bản dump database.

## 6. Ứng dụng Python minh họa hai cơ chế cập nhật

### 6.1. Nội dung `api/content/message.txt`

~~~text
hello-from-source-v1
~~~

Ứng dụng sẽ đọc file này **mỗi HTTP GET `/`**. Vì vậy nhìn thấy file mới đủ để thay response; không cần reload Python code.

### 6.2. File `api/app.py`

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

REVISION = "code-v1"
MESSAGE_PATH = Path("/app/content/message.txt")
DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))


def database_tcp_ready():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=1.5):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, payload):
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/live":
            return self.reply(200, {"service": "api", "live": True})

        if self.path == "/ready":
            db_ok = database_tcp_ready()
            return self.reply(
                200 if db_ok else 503,
                {"service": "api", "ready": db_ok,
                 "dbTcpReachable": db_ok},
            )

        if self.path == "/":
            # Đọc lại nội dung ở MỖI request.
            message = MESSAGE_PATH.read_text("utf-8").strip()
            return self.reply(
                200,
                {"service": "api", "revision": REVISION,
                 "message": message,
                 "instance": socket.gethostname()},
            )

        return self.reply(404, {"error": "not found"})


if __name__ == "__main__":
    print(f"Starting API {REVISION} on 0.0.0.0:8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

**Hai đặc điểm cố ý:**

- `MESSAGE_PATH.read_text()` nằm trong handler, nên `message.txt` mới ảnh hưởng response ở request tiếp theo nếu file đã đồng bộ/được mount.
- `REVISION` được định nghĩa khi process Python chạy `app.py`. Sửa file code mà không restart Python **không thay giá trị constant đang ở trong memory**.

API có health `/ready` thử TCP PostgreSQL để thực hành phụ thuộc nhiều container. **TCP thành công không chứng minh SQL authentication hoặc schema đã đúng**. Service `db-smoke` sẽ kiểm SQL.

### 6.3. `api/Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py
COPY --chown=10001:10001 content/ /app/content/

# Compose Watch sync vào /app: thư mục đích phải writable
# bởi process/user mà cơ chế sync trong môi trường đang dùng yêu cầu.
RUN chown -R 10001:10001 /app

USER 10001:10001
EXPOSE 8000

CMD ["python", "-u", "/app/app.py"]
~~~

`COPY --chown` và `RUN chown` cung cấp các quyền thuận lợi cho Watch đồng bộ vào `/app`. Không nên chạy production app với root chỉ để giải quyết một lỗi Watch. `WORKDIR /app` và file code/content **đều nằm trong image**, vì thế bản build đầu tiên chạy được ngay cả khi chưa bật bind/Watch.

Trong Watch dev, root filesystem không đặt `read_only: true` vì sync cần ghi vào target. Ở release, cân nhắc read-only filesystem và tmpfs riêng theo policy.

### 6.4. `api/.dockerignore`

~~~dockerignore
.git
.env
.env.*
local-secrets/
secrets/
backups/
uploads/
__pycache__/
*.pyc
*.dump
*.key
*.pem
~~~

`build.context: ./api` chỉ gửi thư mục `api/` vào Docker builder; `local-secrets/` nằm ngoài context. Nếu sau này đổi context thành `.`, phải review lại `.dockerignore` ở đúng context root.

Không thêm `app.py` hoặc `content/` vào `.dockerignore`, nếu không image mới sẽ **không có các file `COPY` cần thiết**.

## 7. File nền `compose.yaml` có PostgreSQL và test clients

~~~yaml
name: compose_devloop_lab

services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s

  api:
    image: "${API_IMAGE:-compose-devloop-api:local}"
    environment:
      DB_HOST: db
      DB_PORT: "5432"
    depends_on:
      db:
        condition: service_healthy
    networks:
      - frontend
      - backend
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 6
      start_period: 10s

  smoke:
    profiles: ["test"]
    image: python:3.12-alpine
    restart: "no"
    environment:
      EXPECT_REVISION: code-v1
      EXPECT_MESSAGE: hello-from-source-v1
    command:
      - python
      - -c
      - |
        import json
        import os
        import urllib.request

        def get(path):
            with urllib.request.urlopen(
                "http://api:8000" + path, timeout=5
            ) as response:
                assert response.status == 200, response.status
                return json.loads(response.read().decode("utf-8"))

        live = get("/live")
        ready = get("/ready")
        data = get("/")
        assert live["live"] is True
        assert ready["ready"] is True
        assert data["revision"] == os.environ["EXPECT_REVISION"], data
        assert data["message"] == os.environ["EXPECT_MESSAGE"], data
        print("PASS HTTP devloop:", data["revision"], data["message"])
    networks:
      - frontend
    depends_on:
      api:
        condition: service_healthy

  db-smoke:
    profiles: ["test"]
    image: postgres:17-alpine
    restart: "no"
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        export PGPASSWORD="$$(cat /run/secrets/db_password)"
        psql -X -v ON_ERROR_STOP=1 -h db -U app -d appdb \
          -c "CREATE TABLE IF NOT EXISTS devloop_marker (key text PRIMARY KEY, value text NOT NULL);"
        psql -X -v ON_ERROR_STOP=1 -h db -U app -d appdb \
          -c "INSERT INTO devloop_marker (key,value) VALUES ('lab','persisted') ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value;"
        actual="$$(psql -X -At -v ON_ERROR_STOP=1 -h db -U app -d appdb \
          -c "SELECT value FROM devloop_marker WHERE key='lab';")"
        test "$$actual" = "persisted"
        echo "PASS authenticated SQL marker persisted"
    secrets:
      - db_password
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy

networks:
  frontend: {}
  backend:
    internal: true

volumes:
  pg_data: {}

secrets:
  db_password:
    file: ./local-secrets/db_password.txt
~~~

### 7.1. Đọc từng phần

- `db` có **named volume**; PostgreSQL 17 dùng `/var/lib/postgresql/data`. Khi đổi PostgreSQL major, phải đọc hướng dẫn layout/upgrade của image đang dùng, không suy rằng tất cả version có cùng data directory.
- `POSTGRES_PASSWORD_FILE` trỏ **file trong DB container**, được cấp từ Compose file-backed secret. `POSTGRES_PASSWORD_FILE` dùng lúc cluster init đầu; đổi file secret **không tự thay** password DB role trong cluster đã có.
- `api` chỉ được publish trên **host loopback** khi chọn overlay dev; file nền không có `ports`. Docker network clients dùng `api:8000`, không dùng `localhost:8086` từ container khác.
- `frontend` dành cho API và HTTP smoke. `backend` dành cho API/DB/db-smoke. `backend.internal` hỗ trợ tách topology, không thay PostgreSQL authentication.
- `smoke` không có DB credential và không cần gắn backend. Nó gọi API qua Docker DNS để kiểm thực tế peer network.
- `db-smoke` chỉ bật khi chạy test profile, dùng SQL và DB secret. Nó không chạy mặc định cùng `up -d`.
- `pg_data` bền qua API restart/recreate. Nó **không phải offsite backup**.

### 7.2. Những thứ cố ý không có ở file nền

- Không bind source code.
- Không `develop.watch`.
- Không `build` cho API ở base; chỉ overlay dev mới cho phép build từ host.
- Không expose/publish DB port 5432 ra host.
- Không `privileged`, Docker socket mount hoặc raw DB password trong YAML.
- Không bắt buộc một debug endpoint từ ứng dụng.

Cấu hình nền không publish host port, không build và không mount source. **Nó vẫn chưa phải manifest release hoàn chỉnh** nếu image reference, hardening, ingress, secret source và backup chưa được kiểm duyệt. Các overlay dev mới bổ sung `ports`; release giữ nguyên trạng thái không publish và được kiểm tra model cuối.

## 8. Overlay lựa chọn 1: `compose.bind.yaml`

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    ports:
      - "127.0.0.1:${APP_PORT:-8086}:8000"
    volumes:
      - type: bind
        source: ./api/app.py
        target: /app/app.py
        read_only: true
        bind:
          create_host_path: false
      - type: bind
        source: ./api/content
        target: /app/content
        read_only: true
        bind:
          create_host_path: false
~~~

### 8.1. Vì sao mount hẹp thay vì `.:/app`?

Hai bind chỉ cho container thấy:

- `api/app.py`, file mã nguồn chính.
- `api/content/`, thư mục nội dung text.

Không mount `.git/`, `local-secrets/`, home directory, Docker socket, DB volume hay toàn bộ repository. `read_only: true` đủ vì API **chỉ đọc** mã nguồn/nội dung; host editor ghi vào source file bên ngoài container.

Nếu ứng dụng cần ghi file cache/compiled assets, tạo **đường lưu riêng** có ownership rõ, không đổi toàn bộ code mount thành writable vô điều kiện.

### 8.2. Giới hạn của bind với Python

Sửa `api/content/message.txt`: vì API đọc mỗi request, phản hồi HTTP thay ngay khi bytes mới xuất hiện trong container.

Sửa `api/app.py`: file trong mount thay đổi nhưng process Python vẫn giữ `REVISION` đã nạp. Chạy `docker compose restart api` để process đọc lại code. **Không cần rebuild image** cho chỉnh sửa code đã được bind.

### 8.3. `create_host_path: false` và khởi tạo

Vì source paths đã được tạo trước, yêu cầu không tạo host path tự động giúp phát hiện gõ sai file. Nếu source file không tồn tại, Compose sẽ báo lỗi thay vì âm thầm tạo một **directory** làm hỏng target mount.

### 8.4. Bind mount và source ownership

Container dùng user `10001:10001`; file mount chỉ đọc. Nếu host bảo vệ file quá chặt, process vẫn có thể `Permission denied`. Trên Linux kiểm host owner/mode; trên Desktop kiểm file sharing/ACL. Không chạy `chmod -R 777` hoặc mount toàn `/home/user` để “chữa lỗi”.

## 9. Overlay lựa chọn 2: `compose.watch.yaml`

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    ports:
      - "127.0.0.1:${APP_PORT:-8086}:8000"
    develop:
      watch:
        # Thay nội dung: API đọc lại mỗi request, không restart.
        - action: sync
          path: ./api/content
          target: /app/content
          ignore:
            - "*.tmp"

        # Thay Python source: đồng bộ rồi restart process.
        # Ignore content và Dockerfile để tránh hai action đồng thời.
        - action: sync+restart
          path: ./api
          target: /app
          ignore:
            - content/
            - Dockerfile
            - .dockerignore
            - __pycache__/
            - "*.pyc"

        # Thay Dockerfile: cần rebuild image.
        - action: rebuild
          path: ./api/Dockerfile

        # Thay phạm vi build context exclusion: cũng cần rebuild.
        - action: rebuild
          path: ./api/.dockerignore
~~~

### 9.1. Giải thích từng rule

| Rule | Host path | Container target | Hành động |
| --- | --- | --- | --- |
| 1 | `api/content/` | `/app/content/` | `sync`, không restart |
| 2 | `api/` ngoại trừ `content/`, Dockerfile, `.dockerignore` | `/app/` | `sync+restart` cho Python source |
| 3 | `api/Dockerfile` | Không cần target | `rebuild` image |
| 4 | `api/.dockerignore` | Không cần target | `rebuild` theo build inputs |

**Kiểm tra phiên bản:** các action `sync+restart` và cách Watch áp dụng pattern/file riêng tùy Docker Compose plugin hỗ trợ. Nếu `docker compose config --quiet` từ chối một action hoặc Watch help không có chức năng tương ứng, dùng phiên bản plugin phù hợp hoặc giảm cấu hình thành `sync` + restart thủ công. Đừng khẳng định một version cố định mà không xác minh tool trong môi trường thật.

### 9.2. Vì sao `sync+restart` target là `/app`?

Rule thứ hai quan sát thư mục `./api` và đồng bộ những file được phép vào `/app`. Nhờ đó app code được đặt đúng `/app/app.py` trước khi restart. Các exclude patterns ngăn `content/` bị đồng bộ hai lần và ngăn Dockerfile bị xem như nội dung runtime.

### 9.3. `ignore` không phải chính sách bảo mật tổng thể

`ignore` kiểm những path sẽ trigger/copy trong Watch rule tương ứng; `.dockerignore` kiểm build context, `.gitignore` kiểm Git staging. Chúng **không thay thế nhau**. Nếu thư mục `api/` sau này chứa `.env`, keys hoặc data dump, phải cập nhật cả repo/build/watch exclusions và kiểm source ownership.

Ví dụ mở rộng rule thứ hai:

~~~yaml
ignore:
  - content/
  - Dockerfile
  - .dockerignore
  - .env
  - .env.*
  - secrets/
  - local-secrets/
  - backups/
  - uploads/
  - __pycache__/
  - "*.pyc"
~~~

Nếu bạn có `requirements.txt` hoặc `pyproject.toml` ảnh hưởng dependency installation trong image, hãy đặt **rule rebuild riêng** cho các files đó, đồng thời exclude chúng khỏi `sync+restart` để không nạp một environment có dependency chưa được cài.

### 9.4. Điều kiện ghi trong container

Compose Watch phải có cách ghi file target trong container. `/app` và `/app/content` được chown cho UID 10001 trong Dockerfile để giảm lỗi quyền. Nếu bạn đặt `read_only: true` lên root filesystem trong dev Watch, `sync` có thể fail vì không sửa được source target.

**Không chữa bằng `privileged: true` hoặc chạy container root:** hãy kiểm UID/GID, target owner, file mode và Watch output.

### 9.5. Watch process là thành phần của vòng lặp

`docker compose up -d --build` **không tự đồng bộ edits** từ `develop.watch` khi không bật chế độ Watch. Sau đó cần một terminal chạy:

~~~bash
docker compose -f compose.yaml -f compose.watch.yaml watch
~~~

Dấu hiệu hữu ích là CLI báo đang theo dõi/áp dụng hành động. Nếu terminal đóng hoặc Watch process dừng, container API có thể vẫn chạy nhưng **không nhận file host edits mới theo cơ chế Watch**. Đừng đánh đồng trạng thái `api healthy` với `watch đang active`.

## 10. Preflight cho cả hai chế độ

### 10.1. Docker context và plugin

~~~bash
docker context show
docker compose version
docker compose watch --help
~~~

Chỉ tiếp tục Watch nếu CLI hỗ trợ các action được khai báo. Nếu Docker Engine chạy remote, bind host path khác local editor path; Compose Watch sync có mô hình CLI/Engine khác nên cần kiểm security/latency và quyền của endpoint remote trước khi thực hành.

### 10.2. Validate Compose model theo từng file list

Bind:

~~~bash
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  config --quiet
~~~

Watch:

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  config --quiet
~~~

Dùng thêm `docker compose ... config` trong terminal được tin cậy để xem source/target paths, published ports, `develop.watch`, secrets references và **không có** bind mounts ở Watch model. `config` không xác minh Watch action thực sự chạy được: cần start/watch rồi sửa file.

### 10.3. Kiểm port host

~~~bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
~~~

Bind và Watch dùng cùng published host port `127.0.0.1:8086:8000`. **Chạy lần lượt**; nếu hai project cùng chạy trên một Engine, sẽ có xung đột host port. Project name khác không tạo host TCP namespace riêng. Khi cần chạy song song, cấp `APP_PORT` khác nhau có kiểm chứng.

### 10.4. Khởi tạo lại file trước mỗi nhánh

Nếu bạn đã hoàn thành nhánh bind và sửa file từ v1 sang v2, Watch sẽ build **từ source v2**, không phải tự quay về v1. Các smoke tests mặc định kỳ vọng v1. Trước mỗi nhánh:

- Đặt `api/content/message.txt` trở về `hello-from-source-v1`.
- Đặt `REVISION = "code-v1"` trong `api/app.py`.
- Không xóa named volume chỉ vì thay code.
- Rebuild image lần đầu với đúng Dockerfile.

Làm điều này trong thư mục **lab riêng**, không chạy `git restore` bừa bãi trong repository có thay đổi thật của người khác.

## 11. Thực hành nhánh A — Khởi động bằng bind mount

Thực hiện các lệnh trong thư mục `compose-devloop-lab`. Chỉ chạy **một nhánh tại một thời điểm** để không trùng host port 8086. Trước khi bắt đầu, `app.py` chứa `code-v1` và `message.txt` chứa `hello-from-source-v1`.

### 11.1. Validate và xem model hiệu lực

Bash/Zsh:

~~~bash
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  config --quiet

docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  config
~~~

PowerShell:

~~~powershell
docker compose -p devloop_bind -f compose.yaml -f compose.bind.yaml config --quiet
docker compose -p devloop_bind -f compose.yaml -f compose.bind.yaml config
~~~

Xác nhận:

- API có `build.context: ./api`.
- API có **hai bind mounts**, source paths đúng thư mục local và targets `/app/app.py`, `/app/content`.
- API chỉ publish `127.0.0.1:8086:8000` nếu chưa override `APP_PORT`.
- DB có `pg_data:/var/lib/postgresql/data`, file secret và backend network.
- Model không có `develop.watch` khi chỉ dùng bind overlay.

`docker compose config` chỉ chứng minh Compose model hợp lệ; chưa chứng minh container có quyền đọc source, database ready hay API trả HTTP.

### 11.2. Build và start services lõi

Bash/Zsh:

~~~bash
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  up -d --build --wait --wait-timeout 90 db api

docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml ps -a
~~~

PowerShell:

~~~powershell
docker compose -p devloop_bind -f compose.yaml -f compose.bind.yaml up -d --build --wait --wait-timeout 90 db api
docker compose -p devloop_bind -f compose.yaml -f compose.bind.yaml ps -a
~~~

Cờ `--wait` và `--wait-timeout` cần plugin Compose tương thích. Nếu không hỗ trợ, dùng `up -d --build` và thực hiện polling `/ready` có deadline. Không tăng timeout vô hạn khi logs báo DB init hoặc file secret lỗi.

### 11.3. HTTP từ host

Bash:

~~~bash
curl -fsS http://127.0.0.1:8086/live
curl -fsS http://127.0.0.1:8086/ready
curl -fsS http://127.0.0.1:8086/
~~~

PowerShell:

~~~powershell
Invoke-RestMethod http://127.0.0.1:8086/live
Invoke-RestMethod http://127.0.0.1:8086/ready
Invoke-RestMethod http://127.0.0.1:8086/
~~~

Kỳ vọng response `/` có dạng:

~~~json
{
  "service": "api",
  "revision": "code-v1",
  "message": "hello-from-source-v1",
  "instance": "<container-hostname>"
}
~~~

Giá trị `instance` tùy container, không copy literal placeholder vào assertion. API bind `0.0.0.0:8000` **trong container** để Docker network có thể gọi; host binding `127.0.0.1:8086:8000` nằm tại tầng port publishing, là hai vấn đề khác nhau.

### 11.4. HTTP smoke từ container trong frontend network

Bash/Zsh:

~~~bash
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  --profile test run --rm --no-deps smoke
~~~

PowerShell:

~~~powershell
docker compose -p devloop_bind -f compose.yaml -f compose.bind.yaml --profile test run --rm --no-deps smoke
~~~

Kỳ vọng:

~~~text
PASS HTTP devloop: code-v1 hello-from-source-v1
~~~

`smoke` **không dùng host port 8086**; nó gọi `api:8000` qua Docker DNS và `frontend` network. Điều này bắt được lỗi network/bind trong container mà một healthcheck tự gọi localhost có thể bỏ sót.

### 11.5. Authenticated SQL smoke

Bash/Zsh:

~~~bash
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  --profile test run --rm --no-deps db-smoke
~~~

PowerShell:

~~~powershell
docker compose -p devloop_bind -f compose.yaml -f compose.bind.yaml --profile test run --rm --no-deps db-smoke
~~~

Kỳ vọng:

~~~text
PASS authenticated SQL marker persisted
~~~

`db-smoke` dùng file secret, đăng nhập PostgreSQL thật, tạo bảng/record idempotent và assert kết quả. Nó minh họa **DB được giữ riêng khỏi vòng lặp code của API**.

### 11.6. Ghi đường cơ sở cho phép so sánh

~~~bash
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  ps -a

docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  port api 8000

docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  logs --timestamps --tail=40 api db
~~~

Ghi thời điểm, container ID, image ID nếu cần, HTTP body, health state. Đừng in raw secret file hoặc toàn bộ environment vào báo cáo lab.

## 12. Bind mount thay đổi nội dung: không cần restart

### 12.1. Sửa file trên host

Bash/Zsh:

~~~bash
printf '%s\n' 'hello-from-source-v2' > api/content/message.txt
~~~

PowerShell:

~~~powershell
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'api\content\message.txt'),
  "hello-from-source-v2`n",
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

Không đổi `api/app.py`. Do bind mount trỏ thẳng thư mục host `api/content` tới `/app/content`, request tiếp theo đọc file mới.

### 12.2. Xác minh từ host

Bash/Zsh:

~~~bash
curl -fsS http://127.0.0.1:8086/
~~~

PowerShell:

~~~powershell
Invoke-RestMethod http://127.0.0.1:8086/
~~~

Kỳ vọng:

~~~json
{
  "service": "api",
  "revision": "code-v1",
  "message": "hello-from-source-v2",
  "instance": "<container-hostname>"
}
~~~

**Chứng minh:** Revision vẫn `code-v1`, tức process chưa restart, nhưng nội dung mới được đọc. Nếu nội dung cũ còn, kiểm editor đã save đúng file chưa, `docker inspect .Mounts`, target path và chương trình có thật sự đọc mỗi request không.

### 12.3. Xem file trong container bằng Python standard library

~~~bash
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  exec -T api python -c \
  "from pathlib import Path; print(Path('/app/content/message.txt').read_text().strip())"
~~~

PowerShell một dòng:

~~~powershell
docker compose -p devloop_bind -f compose.yaml -f compose.bind.yaml exec -T api python -c "from pathlib import Path; print(Path('/app/content/message.txt').read_text().strip())"
~~~

Kỳ vọng `hello-from-source-v2`. Đây là bằng chứng **bytes đã hiện ở container path**, độc lập với việc process đã restart hay chưa.

### 12.4. Chạy lại smoke với expectation mới

~~~bash
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  --profile test run --rm --no-deps \
  -e EXPECT_MESSAGE=hello-from-source-v2 smoke
~~~

Smoke vẫn kỳ vọng `code-v1`, chỉ thay expected message. Nếu response chưa đồng bộ hoặc chương trình đọc file cũ, test sẽ non-zero.

## 13. Bind mount sửa code: file mới chưa có nghĩa process đã reload

### 13.1. Dùng editor đổi đúng một constant

Trong **`api/app.py`**:

~~~python
REVISION = "code-v1"
~~~

thành:

~~~python
REVISION = "code-v2"
~~~

Không sửa đường dẫn file, port hoặc code SQL trong thí nghiệm này.

### 13.2. Quan sát trước khi restart

~~~bash
curl -fsS http://127.0.0.1:8086/
~~~

Bạn có thể thấy `revision=code-v1`, dù file `/app/app.py` trong container đã chứa `code-v2`. Lý do: Python process đã đọc code lúc khởi động, constant được giữ trong memory.

Để kiểm file đã mount đúng, dùng Python process **mới**:

~~~bash
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  exec -T api python -c \
  "from pathlib import Path; p=Path('/app/app.py').read_text(); print('code-v2' in p)"
~~~

Kỳ vọng `True`, trong khi API process cũ có thể vẫn trả `code-v1`. Hai tín hiệu này không mâu thuẫn.

### 13.3. Restart đúng service API

~~~bash
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  restart api
~~~

Sau khi `/ready` trở lại 200:

~~~bash
curl -fsS http://127.0.0.1:8086/
~~~

Kỳ vọng `revision=code-v2`, `message=hello-from-source-v2`.

### 13.4. Smoke đầy đủ sau restart

~~~bash
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  --profile test run --rm --no-deps \
  -e EXPECT_REVISION=code-v2 \
  -e EXPECT_MESSAGE=hello-from-source-v2 smoke
~~~

**Kết luận:** Bind đưa bytes mới vào container, **restart làm Python nạp code mới**; không cần rebuild image vì file bind nằm đè lên file đã `COPY` trong image.

Nếu bạn đổi Compose `environment`, `ports` hoặc mount config thay vì source code, `restart` **không tự áp dụng** model mới. Khi đó phải dùng `up`/recreate với đúng file list.

## 14. Chấm dứt nhánh bind trước khi chuyển sang Watch

Trước khi chuyển nhánh, dừng riêng project bind để trả lại host port:

Bash/Zsh:

~~~bash
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  down
~~~

PowerShell:

~~~powershell
docker compose -p devloop_bind -f compose.yaml -f compose.bind.yaml down
~~~

`down` mặc định **giữ named volume** của project. Đừng chạy `down -v` chỉ để giải phóng port, vì nó có thể xóa dữ liệu PostgreSQL lab. File nguồn host vẫn ở trạng thái `code-v2`, `hello-from-source-v2` sau nhánh bind; cần reset **có chủ đích** trước thí nghiệm Watch.

### 14.1. Đặt lại file nguồn mà không động tới volume

Trong editor, đổi `REVISION` thành `code-v1`. Đặt nội dung text về v1:

Bash:

~~~bash
printf '%s\n' 'hello-from-source-v1' > api/content/message.txt
~~~

PowerShell:

~~~powershell
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'api\content\message.txt'),
  "hello-from-source-v1`n",
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

Nếu lab nằm trong Git repository có những thay đổi thật, kiểm diff trước khi reset file; không dùng `git restore .` một cách mù quáng.

## 15. Thực hành nhánh B — Chạy Compose Watch

### 15.1. Validate Watch model

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  config --quiet

docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  config
~~~

Xác minh:

- API có `build.context: ./api`.
- API có **`develop.watch`** với `sync`, `sync+restart`, `rebuild`.
- API **không có bind mounts** trong model này.
- Host port vẫn loopback 8086 (vì dev Watch overlay).
- DB named volume và secret không thay đổi.

Nếu Compose báo lỗi schema/action, kiểm `docker compose version` và tính năng Watch được hỗ trợ. Không sửa syntax phỏng đoán hoặc bật quyền privileged để làm Watch chạy.

### 15.2. Build và chạy services lõi ở chế độ detached

Terminal A/Bash:

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  up -d --build --wait --wait-timeout 90 db api
~~~

PowerShell:

~~~powershell
docker compose -p devloop_watch -f compose.yaml -f compose.watch.yaml up -d --build --wait --wait-timeout 90 db api
~~~

`up -d --build` tạo baseline image/container; **chưa tự chạy Watch**. Do project name là `devloop_watch` khác `devloop_bind`, named volume DB của nhánh Watch là một resource khác. Không suy rằng SQL marker của bind project phải xuất hiện ở Watch project.

### 15.3. Mở terminal thứ hai để chạy Watch ở foreground

Terminal B:

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  watch
~~~

PowerShell:

~~~powershell
docker compose -p devloop_watch -f compose.yaml -f compose.watch.yaml watch
~~~

Giữ terminal B đang chạy. Terminal A dành cho edit/probes. Lệnh `watch` theo dõi files và áp dụng actions; **đừng đánh đồng với `logs -f`**.

Nếu Compose plugin hiện tại hỗ trợ, có thể dùng workflow một lệnh:

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  up --watch
~~~

Tuy nhiên cách hai-terminal ở trên dễ quan sát ranh giới giữa **container lifecycle** và **Watch process**. Khi dùng `up --watch`, hiểu cách Ctrl+C xử lý stack theo CLI hiện tại, tránh vô tình dừng DB giữa lúc kiểm thử.

### 15.4. Kiểm tra baseline khi Watch đang chạy

Tại terminal A:

~~~bash
curl -fsS http://127.0.0.1:8086/
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  --profile test run --rm --no-deps smoke
~~~

Kỳ vọng code/message đều v1. Nếu không, kiểm bạn đã reset file nguồn ở bước 14.1, đã build đúng image và đang gọi đúng project/port chưa.

### 15.5. Quan sát logs để phân biệt startup lỗi với sync lỗi

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  logs --timestamps --tail=80 api db
~~~

`logs` cho biết app/DB. **Watch event/action logs** phải xem ở terminal B; đừng kết luận Watch hoạt động chỉ vì API `/live` trả 200.

## 16. Watch action `sync`: thay file nội dung, không restart

### 16.1. Chỉnh `message.txt` từ host

Bash:

~~~bash
printf '%s\n' 'hello-from-source-v2' > api/content/message.txt
~~~

PowerShell:

~~~powershell
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'api\content\message.txt'),
  "hello-from-source-v2`n",
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

### 16.2. Xem Watch terminal

Terminal B phải ghi nhận thay đổi thuộc rule `action: sync` (cú pháp output cụ thể tùy Compose version). Nếu không có event:

- Watch process có thực sự đang chạy không?
- File host đã save và timestamp/content đổi chưa?
- Có đang sửa **đúng folder** mà rule `path` quan sát không?
- `.dockerignore`/`ignore` có vô tình loại file không?
- Docker Desktop/WSL2 có chuyển filesystem events bình thường không?
- Có lỗi quyền ghi `/app/content` hoặc file sharing không?

### 16.3. Đo lại từ HTTP, không dựa hoàn toàn vào Watch log

~~~bash
curl -fsS http://127.0.0.1:8086/
~~~

Kỳ vọng:

~~~json
{
  "service": "api",
  "revision": "code-v1",
  "message": "hello-from-source-v2",
  "instance": "<container-hostname>"
}
~~~

Vì `sync` không restart, `revision` vẫn v1 và thường `instance` không đổi. Nếu request thực hiện trước khi sync hoàn tất, response có thể còn v1 trong chốc lát; **đợi event hoàn tất rồi test bằng deadline**, không tăng sleep tùy tiện rồi coi là bảo đảm.

### 16.4. Kiểm bytes trong container

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  exec -T api python -c \
  "from pathlib import Path; print(Path('/app/content/message.txt').read_text().strip())"
~~~

Kỳ vọng `hello-from-source-v2`.

### 16.5. HTTP smoke với expected message mới

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  --profile test run --rm --no-deps \
  -e EXPECT_MESSAGE=hello-from-source-v2 smoke
~~~

Vẫn kỳ vọng revision v1. Nếu Watch terminal báo sync thành công nhưng HTTP cũ, cần kiểm ứng dụng có cache content ở startup không. Trong lab code đã đọc lại mỗi request, vì vậy một response stale kéo dài gợi ý sai target/file/project.

## 17. Watch action `sync+restart`: thay Python code

### 17.1. Đổi revision qua editor

Trong `api/app.py`, đổi:

~~~python
REVISION = "code-v1"
~~~

thành:

~~~python
REVISION = "code-v2"
~~~

Đừng sửa `content/message.txt` cùng lúc nếu bạn muốn quan sát riêng action.

### 17.2. Theo dõi terminal B

Watch rule thứ hai quan sát `./api`, bỏ qua `content`, Dockerfile, `.dockerignore`, cache. Khi `app.py` đổi, kỳ vọng Compose:

1. Phát hiện thay đổi file host.
2. Đồng bộ `app.py` vào `/app/app.py`.
3. Restart service API theo action `sync+restart`.
4. API process nạp revision `code-v2`.
5. Healthcheck API lại đánh giá `/ready`.

Có thể có vài giây request fail trong khoảng process restart. Bài lab không hứa zero-downtime. Docker Compose Watch không thay rolling orchestrator hay reverse proxy chịu lỗi.

### 17.3. Kiểm kết quả HTTP

~~~bash
curl -fsS http://127.0.0.1:8086/
~~~

Kỳ vọng `revision=code-v2`, `message=hello-from-source-v2`.

Nếu revision vẫn v1, trước tiên kiểm Watch terminal/action đã hoàn thành và source path/container target đã đúng. **Không tự thêm `restart api` ngay lập tức**, vì như vậy bạn sẽ che mất việc Watch không tự hoạt động. Chỉ dùng manual fallback khi xác định action/phiên bản plugin không hỗ trợ.

### 17.4. Chạy smoke end-to-end

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  --profile test run --rm --no-deps \
  -e EXPECT_REVISION=code-v2 \
  -e EXPECT_MESSAGE=hello-from-source-v2 smoke
~~~

Kỳ vọng smoke exit 0. Watch event log, HTTP response và smoke exit code là **ba bằng chứng bổ sung**, không nên chỉ lấy nhãn `healthy`.

### 17.5. Nếu `sync+restart` không được hỗ trợ

Kiểm `docker compose version` và Watch configuration. Một workaround có kiểm soát là:

- Chuyển rule code thành `sync` nếu plugin hỗ trợ, giữ Watch để đồng bộ file.
- Sau khi Watch sync xong, chạy `docker compose ... restart api` thủ công.
- Hoặc dùng dev server/framework có hot-reloader riêng và sync code tới target đúng.

Ghi rõ trade-off và phiên bản plugin; không giả định mọi máy đều có action tương đương.

## 18. Watch action `rebuild`: thay Dockerfile

### 18.1. Chỉnh metadata của image an toàn

Trong `api/Dockerfile`, thêm dòng sau **trước `USER 10001:10001`**:

~~~dockerfile
LABEL org.example.devloop="lab-v2"
~~~

Label là metadata image, không có secret. Chọn một thay đổi có thể kiểm trong image inspect mà không làm hỏng app.

### 18.2. Quan sát Watch terminal B

Rule:

~~~yaml
- action: rebuild
  path: ./api/Dockerfile
~~~

phải trigger build mới theo Compose Watch khi Dockerfile đổi và phiên bản/plugin hỗ trợ pattern file tương ứng. Nó có thể mất lâu hơn `sync`; không phải bất kỳ chỉnh sửa file nào cũng cần rebuild.

### 18.3. Xác minh image metadata

~~~bash
docker image inspect compose-devloop-api:local \
  --format '{{index .Config.Labels "org.example.devloop"}}'
~~~

Kỳ vọng `lab-v2` sau rebuild thành công. Docker image tag trong lab có thể dùng lại nhưng image ID/digest thay đổi; không coi mutable tag là release provenance.

Tiếp tục xác minh API:

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  ps -a

curl -fsS http://127.0.0.1:8086/
~~~

Nếu Watch `rebuild` thay image/container, API vẫn cần phục vụ đúng revision/message mới. Label inspect chứng minh image build input đã được xử lý; HTTP smoke chứng minh ứng dụng sau update còn chạy được.

### 18.4. Dockerfile thay đổi không đồng nghĩa DB bị xóa

Chạy lại SQL test:

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  --profile test run --rm --no-deps db-smoke
~~~

Marker idempotent phải vẫn pass. API image rebuild không phải thao tác trên `pg_data`. **Một named volume bền qua container recreate nhưng không phải backup chống mất host**.

### 18.5. Khi thay dependencies

Nếu sau này ứng dụng có `requirements.txt`, ví dụ Dockerfile chạy `pip install -r requirements.txt`, phải:

1. Đảm bảo dependency file nằm trong build context.
2. Dùng Watch `rebuild` cho file dependency/lockfile.
3. Exclude file đó khỏi rule `sync+restart` để tránh code mới chạy với dependency chưa được cài.
4. Xác minh dependency version/lockfile và test sau rebuild.
5. Không tự truyền token cài private package qua `ARG`/`ENV` làm lộ secrets trong image history.

Với Dockerfile hiện tại **không có third-party Python dependencies**, nên không tạo thêm `requirements.txt` giả rồi nghĩ `pip` đang được chạy.

## 19. Ma trận kết quả và cách nhận biết update đúng tầng

| Thí nghiệm | Thay đổi file | Quan sát cần đạt | Có build image? | Có restart API? |
| --- | --- | --- | --- | --- |
| Bind A | `message.txt` v1 → v2 | HTTP message v2, revision v1 | Không | Không |
| Bind B | `app.py` code-v1 → code-v2 | Trước restart còn v1; sau restart v2 | Không | **Thủ công** |
| Watch A | `message.txt` v1 → v2 | Watch `sync`, HTTP message v2 | Không | Không |
| Watch B | `app.py` code-v1 → code-v2 | Watch `sync+restart`, HTTP revision v2 | Không | **Tự động theo rule** |
| Watch C | `Dockerfile` thêm image label | Watch `rebuild`, image metadata mới | **Có** | Service được cập nhật theo Watch |
| DB control | SQL marker | SQL authentication và marker pass | Không liên quan | Không liên quan |

### 19.1. Ghi lại event timeline

~~~text
T0: Developer lưu file host
T1: Watch ghi nhận event (nếu bật)
T2: Sync/restart/rebuild hoàn tất
T3: HTTP /ready trả 200
T4: HTTP / trả đúng revision/message
T5: One-off smoke assertions pass
~~~

Không bịa độ trễ “100 ms” cho mọi máy. Windows file sharing, remote Engine, WSL2 và Docker Desktop có performance khác nhau. Nếu muốn benchmark, đo **cùng máy, cùng source, cùng số lần lặp**, ghi thời gian/tài nguyên và giới hạn từng cấu hình.

### 19.2. `healthy` không chứng minh thay đổi mới

Healthcheck API trong lab gọi `/ready`: nó có thể pass ngay cả khi revision cũ vẫn đang chạy. Cần một **functional assertion** trên response `/` (revision/message). Đây là lý do smoke tests nhận `EXPECT_REVISION` và `EXPECT_MESSAGE` rõ ràng.

### 19.3. Restart ảnh hưởng connection lifecycle

`sync+restart` gián đoạn process API và có thể làm request đang chạy fail. Nếu app thật có transaction, worker queue hoặc long-lived connections, cần shutdown signal handling, retry/backoff, idempotency và kiểm tra graceful stop riêng. Không đánh giá chỉ bằng việc file đã sync.

## 20. Dữ liệu PostgreSQL qua vòng lặp dev

Một lỗi phổ biến là lẫn **code state** và **data state**. API container có thể được rebuild/recreate nhiều lần trong một ngày, nhưng PostgreSQL data không được phụ thuộc vào layer API.

### 20.1. Kiểm marker được ghi vào named volume

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  --profile test run --rm --no-deps db-smoke
~~~

Service test tạo bảng và upsert marker `lab=persisted`. Lặp lại không làm bảng bị nhân đôi vì có `CREATE TABLE IF NOT EXISTS` và `ON CONFLICT`.

### 20.2. Recreate API có chủ đích

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  up -d --force-recreate api
~~~

Trong trường hợp Compose vẫn dùng image local mới nhất, app API được tạo lại theo model; DB không bị recreate nếu không cần. Sau đó:

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  --profile test run --rm --no-deps db-smoke
~~~

DB SQL assertion phải pass. **Nhưng lệnh `up -d --force-recreate api` có thể khởi động/kiểm tra dependencies theo Compose model**, do đó không dùng trên môi trường không kiểm soát; trong lab chạy core đã healthy.

### 20.3. Không đồng bộ PGDATA bằng Watch hoặc bind vào API

Không thêm rule:

~~~yaml
# Không làm:
develop:
  watch:
    - action: sync
      path: ./db-data
      target: /var/lib/postgresql/data
~~~

Dữ liệu PostgreSQL là state có quy tắc consistency riêng, **không phải source code** để Watch sync. Không bind trực tiếp data directory đang chạy vào nhiều DB writers. Backup phải dùng PostgreSQL-specific methods và restore drill.

### 20.4. Khi bạn đổi project name

`devloop_bind` và `devloop_watch` thường có named volumes khác nhau vì Compose tạo volume theo project. Không thấy SQL marker của project bind trong project watch **không có nghĩa đã mất dữ liệu**. Kiểm:

~~~bash
docker volume ls
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  ps -q db
~~~

Sau đó inspect container ID thật:

~~~bash
docker container inspect DB_CONTAINER_ID --format '{{json .Mounts}}'
~~~

Thay `DB_CONTAINER_ID` bằng output của `ps -q`. Không đoán tên volume rồi chạy `docker volume rm`.

## 21. Fault injection: thử các lỗi thường xảy ra

Thực hiện trên project lab riêng. Mỗi lỗi cần **bằng chứng trước khi sửa**, và sau khi sửa chạy lại HTTP/SQL smoke.

### 21.1. Lỗi A — Trùng host port

Nếu nhánh bind còn chạy ở `127.0.0.1:8086`, khởi động nhánh Watch với cùng port trên cùng Engine có thể báo:

~~~text
bind: address already in use
~~~

hoặc:

~~~text
port is already allocated
~~~

Cách xác minh:

~~~bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  ps -a
~~~

Chọn **một** project để dừng, hoặc đặt `APP_PORT` khác có chủ đích. Ví dụ Bash/Zsh:

~~~bash
APP_PORT=18086 docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  up -d api
~~~

PowerShell:

~~~powershell
$env:APP_PORT = "18086"
docker compose -p devloop_watch -f compose.yaml -f compose.watch.yaml up -d api
Remove-Item Env:APP_PORT -ErrorAction SilentlyContinue
~~~

Nếu đổi port qua environment, dùng **cùng giá trị** cho các lần `config`/`up`/`port` cần tái lập model. Nếu port đã được đổi lúc container tạo, chạy `config` với env khác không chứng minh runtime đang publish ở đâu. Khi cần xem port thực:

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  port api 8000
~~~

### 21.2. Lỗi B — Watch chạy nhưng không đồng bộ

Triệu chứng: Watch terminal không ghi nhận save hoặc log báo path ignored. Kiểm:

1. CLI Watch có đang chạy foreground không?
2. File host được save đúng `./api/content` hay `./api/app.py`?
3. Watch rule có ignore nhầm file không?
4. Có phải một editor đang dùng atomic rename/temporary file? Thử save bằng cách khác.
5. Code nằm trong filesystem được Watch theo dõi hiệu quả không?
6. Trong Watch model có path/target đúng sau merge không?
7. Có đang sửa một checkout Git khác với working directory của Compose không?

Không tự động restart API để “làm hết lỗi” trước khi đã ghi bằng chứng vì như vậy có thể che mất nguyên nhân Watch không chạy.

### 21.3. Lỗi C — `Permission denied` khi sync

Triệu chứng Watch báo không ghi được `/app` hoặc `/app/content`.

- Kiểm `USER 10001`, `COPY --chown`, `RUN chown -R /app` của Dockerfile.
- Xem user/owner thực trong container:

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  exec -T api id

docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  exec -T api python -c \
  "from pathlib import Path; import os; print(os.access('/app',os.W_OK),os.access('/app/content',os.W_OK))"
~~~

- Nếu root filesystem đã `read_only` thì Sync có thể không ghi được.
- Xem logs Watch terminal để biết **target thật bị từ chối**.
- Đừng bật `privileged`, root user hoặc `chmod -R 777` như bản sửa chung.

### 21.4. Lỗi D — File thay đổi nhưng API trả code cũ

Nếu chỉnh `app.py` và HTTP vẫn `code-v1`:

- Kiểm file **trong container** có `code-v2` không.
- Nếu có mà process chưa restart: rule chỉ `sync` hoặc Watch action chưa restart.
- Nếu process đã restart mà vẫn v1: kiểm image/container/project và path app thực sự đang chạy.
- Nếu dùng bind mount, `docker compose restart api` là bước có chủ đích.
- Nếu dùng Watch, cần thấy action `sync+restart` trong terminal rồi mới kết luận.

### 21.5. Lỗi E — Watch rebuild nhưng image vẫn cũ

- Có sửa đúng `api/Dockerfile` không?
- File đang nằm trong build context nào?
- Rule `rebuild` có được hỗ trợ và đang chạy không?
- Có đặt `image:` tag khác trong shell/Compose overlay so với image bạn inspect không?
- Build có thất bại do syntax/image pull/dependency/network không?
- Xem Watch output, build logs và actual image ID/label; không chỉ dựa vào file timestamp trên host.

### 21.6. Lỗi F — API unhealthy do DB

Kiểm:

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  ps -a

docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  logs --timestamps --tail=100 db api
~~~

Phân biệt:

- DB init chưa xong.
- Secret source không tồn tại/permission sai.
- PostgreSQL data directory/mount không phù hợp image.
- API không phân giải được `db` do network khác.
- DB reachable qua TCP nhưng SQL auth fails.

`depends_on` với `service_healthy` chỉ giúp startup ordering, không bảo đảm app không gặp DB outage sau khi khởi động. Không thêm published DB port để “sửa” Docker service name.

### 21.7. Lỗi G — Windows/WSL2 hoặc macOS file update không ổn định

- Kiểm đường dẫn source có nằm trên filesystem tối ưu cho Docker Desktop/WSL2 không.
- Kiểm file-sharing permissions và event forwarding của host.
- Tránh watch toàn bộ dependency/vendor/git directories.
- Thử một file text đơn giản như `message.txt` trước khi điều tra full framework.
- Ghi phiên bản Engine/Desktop/Compose, OS và editor save mode vào báo cáo lỗi.
- Nếu Watch không ổn định, dùng bind + manual restart để duy trì workflow dev, đồng thời xử lý nguyên nhân Watch riêng.

## 22. Bảng troubleshooting theo tín hiệu, không theo phỏng đoán

| Tín hiệu | Lớp nghi ngờ đầu tiên | Probe và cách sửa |
| --- | --- | --- |
| `docker compose config` báo schema invalid | Plugin/Watch YAML | Xem version, action, indentation |
| `port is already allocated` | Host published port | `docker ps`, project owner, đổi port/dừng đúng stack |
| API `running` nhưng `/ready` 503 | DB TCP/readiness | `logs db api`, network, `db-smoke` |
| `db-smoke` auth fail, `pg_isready` pass | SQL credential/schema | Secret initialization/role/password process |
| Bind `message.txt` v2 nhưng HTTP v1 | Path/app caching | Inspect `.Mounts`, container file, code đọc mỗi request |
| Bind `app.py` v2 nhưng code v1 | Python import memory | Restart API process đúng project |
| Watch `sync` không kích hoạt | Watch process/path/ignore/events | Terminal B, `config`, filesystem |
| Watch sync báo permission denied | Container target owner/read_only | UID, `/app` owner, `USER`, Dockerfile |
| Watch `sync+restart` có event nhưng HTTP cũ | Action fail/target sai | Process logs, verify file + actual container |
| Watch `rebuild` không đổi label | Build không chạy hoặc inspect sai image | Build logs, tag, image ID |
| Image rebuild xong nhưng DB marker mất | Project/volume khác hoặc data bị xóa | `.Mounts`, `docker volume ls`, SQL test |
| CPU/I/O cao trên Desktop | Watch quá rộng, file sharing overhead | Giới hạn `path`, `ignore`, benchmark |
| `smoke` pass nhưng HTTP host fail | Host port binding/context | `docker compose port api 8000`, Docker context |
| HTTP host pass nhưng `smoke` fail | Docker DNS/network/service bind | Frontend membership, `api:8000` |
| `down -v` xóa DB | Dữ liệu bị xóa do cleanup | Backup/restore; sửa runbook |
| Watch stopped nhưng containers healthy | Watch là CLI process riêng | Khởi động lại Watch cho dev, không nhầm health |

## 23. Bảo mật và ranh giới giữa dev loop với release

### 23.1. Dev workflow không phải release workflow

| Thuộc tính | Cho phép trong lab dev? | Nên làm gì ở release? |
| --- | --- | --- |
| Bind host source `./api` | Chọn đúng file/path, read-only nếu đủ | Không mang source bind vào container release |
| `develop.watch` | Có, khi người phát triển thật sự chạy Watch | Không sử dụng trong production |
| `build: ./api` | Có, cho local edit/build | CI build/publish image; deploy artifact được duyệt |
| `ports: 127.0.0.1:8086:8000` | Có, để thử host-local | Ingress/network được thiết kế và review riêng |
| `image: compose-devloop-api:local` | Có, mutable tag cho lab | Registry digest/provenance được kiểm soát |
| Docker file secret trong repo ignored | Chỉ local demo | Secret provider, file ACL/rotation theo chính sách |
| `USER 10001:10001` | Có | Tiếp tục non-root và hardening tương thích workload |
| Writable `/app` cho Watch sync | Cần trong dev Watch | Release có thể read-only root filesystem |
| DB named volume | Có | Có backup/restore, resource ownership, RPO/RTO |
| Debug/verbose logs | Chỉ khi kiểm soát dữ liệu | Redaction, log level và retention đã review |

**Compose Watch thực hiện thay đổi runtime theo host source**, nên nếu dùng nhầm ở production, code thực tế có thể không còn khớp image digest đã duyệt. Vì vậy Watch configuration chỉ có trong dev overlay và pipeline release phải kiểm normalized model cuối.

### 23.2. Đừng dùng profiles làm ranh giới quyền

Ví dụ:

~~~yaml
services:
  dev-shell:
    profiles: ["debug"]
~~~

Profile giúp chọn service tùy chọn, không ngăn người có Docker daemon access chạy nó. Với release, phải quản lý Docker context, permissions, pipeline, secret scope và approved Compose files.

### 23.3. Không đồng bộ secrets qua Watch

Không bao giờ cấu hình kiểu:

~~~yaml
# KHÔNG DÙNG:
develop:
  watch:
    - action: sync
      path: .
      target: /app
~~~

khi repository chứa source secret, local `.env`, files dump, Git metadata hay Docker socket. Rule quá rộng vừa tốn I/O vừa mở bề mặt lộ dữ liệu.

Chọn `./api/content` hoặc `./api` với `ignore` kỹ, thêm secret scanning và build context review. `.gitignore`, `.dockerignore` và Watch `ignore` phục vụ **ba công việc khác nhau**.

### 23.4. Không sửa Watch lỗi bằng quyền root hoặc privileged

Nếu không sync được file:

1. Kiểm Watch process đang chạy và event path đúng.
2. Kiểm `docker compose config`.
3. Kiểm target `/app` và `/app/content` tồn tại, có đúng owner/mode không.
4. Kiểm container `USER` và root filesystem writable ở dev mode.
5. Thử đồng bộ một file text không nhạy cảm trước.
6. Kiểm Docker Desktop/WSL2 file sharing.

Đừng mount Docker socket, chạy `privileged: true`, mở host network hoặc cấp root vô điều kiện. Các thay đổi này không sửa nguyên nhân Watch event/target path.

### 23.5. API demo không có authentication

Endpoint `/` và `/ready` chỉ phục vụ học tập. Published port host loopback giảm bề mặt từ mạng ngoài theo cấu hình Docker Engine phù hợp, nhưng **không thay ứng dụng auth**. Không đưa API demo chưa có TLS/auth/quota lên Internet.

DB không có published host port. SQL test dùng secret chỉ cấp cho `db` và `db-smoke`. Trong hệ thống thật, API cần role DB quyền tối thiểu nếu truy vấn SQL, không tái dùng tài khoản khởi tạo cho mọi service.

## 24. Kiểm tra release model không mang bind/Watch/dev build

### 24.1. File `compose.release.yaml`

~~~yaml
services:
  api:
    image: "${API_RELEASE_IMAGE:?set approved release image}"
    environment:
      APP_ENV: production
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
~~~

Vì file nền **không có `build`, `develop.watch`, bind mounts hoặc host `ports`**, release overlay không phải “xóa hộ” các thuộc tính dev. Nó chỉ thêm image release reference/hardening.

**Giới hạn:** Đây là `release-preview` dùng Docker network để test, chưa có ingress/TLS/managed secrets/monitoring/backup thực tế. Không copy nguyên file này làm production deployment manifest.

### 24.2. File `.env.release.example`

~~~dotenv
# Local lab artifact, not a production digest.
API_RELEASE_IMAGE=compose-devloop-api:release-preview
~~~

Đây là file mẫu không chứa secret value. Với production thật, dùng image đã được CI build/scan/test, lấy digest đã phê duyệt và cung cấp qua hệ thống release. Không dùng mutable local tag như bằng chứng bất biến.

### 24.3. Bổ sung script `scripts/check_release_model.py`

~~~python
#!/usr/bin/env python3
"""Fail closed if the effective release Compose model contains dev artifacts."""
import json
import sys

try:
    model = json.load(sys.stdin)
except (ValueError, OSError) as exc:
    print(f"FAIL invalid Compose JSON: {exc}", file=sys.stderr)
    sys.exit(2)

services = model.get("services")
if not isinstance(services, dict):
    print("FAIL services must be a mapping", file=sys.stderr)
    sys.exit(2)

errors = []
for required in ("api", "db", "smoke", "db-smoke"):
    if required not in services:
        errors.append(f"missing required service: {required}")

for name, service in services.items():
    if not isinstance(service, dict):
        errors.append(f"{name}: invalid service model")
        continue

    if "build" in service:
        errors.append(f"{name}: local build forbidden")
    if "develop" in service:
        errors.append(f"{name}: develop/watch forbidden")
    if service.get("ports"):
        errors.append(f"{name}: host ports forbidden in release-preview")
    if service.get("privileged") is True:
        errors.append(f"{name}: privileged forbidden")
    if service.get("cap_add"):
        errors.append(f"{name}: extra Linux capabilities not reviewed")
    if service.get("network_mode") == "host":
        errors.append(f"{name}: host network forbidden")
    if service.get("pid") == "host":
        errors.append(f"{name}: host PID namespace forbidden")
    if service.get("stdin_open") or service.get("tty"):
        errors.append(f"{name}: interactive dev shell settings forbidden")

    for volume in service.get("volumes") or []:
        if not isinstance(volume, dict):
            errors.append(f"{name}: unnormalized volume requires review")
            continue
        source = str(volume.get("source", ""))
        target = str(volume.get("target", ""))
        if volume.get("type") == "bind":
            errors.append(f"{name}: host bind mount forbidden: {target}")
        if "/var/run/docker.sock" in (source + " " + target):
            errors.append(f"{name}: Docker socket mount forbidden")

    for field in ("command", "entrypoint"):
        raw = service.get(field)
        value = " ".join(map(str, raw)) if isinstance(raw, list) else str(raw or "")
        lower = value.lower()
        if any(x in lower for x in ("--reload", "--inspect", "debugpy")):
            errors.append(f"{name}: dev command in {field}")

api = services.get("api", {})
if isinstance(api, dict):
    if api.get("read_only") is not True:
        errors.append("api: expected read_only root filesystem")
    env = api.get("environment") or {}
    if not isinstance(env, dict):
        errors.append("api: normalized environment must be mapping")
    elif str(env.get("APP_ENV", "")).lower() != "production":
        errors.append("api: APP_ENV must be production")

if errors:
    for problem in errors:
        print("BLOCK: " + problem, file=sys.stderr)
    sys.exit(1)

print("PASS: release-preview Compose model guardrails")
~~~

Script dùng JSON đã được Compose normalize. Nó **không cần quyền xem secret values** và chỉ in lỗi metadata, tránh đăng toàn bộ model lên log công khai.

Đây là policy **cho release-preview**: cấm tất cả host ports và bind mounts. Một production thật có thể cho phép ingress port hoặc read-only certificate/config bind đã phê duyệt; lúc ấy cần allowlist **cụ thể theo service, path, protocol và quyền**. Không bỏ hoàn toàn kiểm tra chỉ vì có một ngoại lệ hợp lệ.

### 24.4. Tạo image release-preview từ baseline có kiểm soát

Sau khi kết thúc Watch và dừng project Watch, đưa `api/app.py` và `api/content/message.txt` về **v1**; có thể giữ hoặc loại bỏ metadata label thí nghiệm trong Dockerfile (nó không ảnh hưởng API). Dùng source hiện tại để build artifact demo:

~~~bash
docker build -t compose-devloop-api:release-preview ./api
~~~

Trong CI production thật, build nên diễn ra trong runner được kiểm soát, chạy tests, scan, lưu provenance, push registry rồi deploy theo digest. Lệnh local ở đây **không phải** quy trình production.

### 24.5. Kiểm model release với file mẫu

Bash/Zsh:

~~~bash
docker compose --env-file .env.release.example \
  -p devloop_release \
  -f compose.yaml -f compose.release.yaml \
  config --quiet

set -o pipefail
docker compose --env-file .env.release.example \
  -p devloop_release \
  -f compose.yaml -f compose.release.yaml \
  config --format json \
  | python3 scripts/check_release_model.py
~~~

PowerShell:

~~~powershell
$json = docker compose --env-file .env.release.example -p devloop_release -f compose.yaml -f compose.release.yaml config --format json
if ($LASTEXITCODE -ne 0) { throw "Compose config failed" }
$json | py -3 scripts/check_release_model.py
if ($LASTEXITCODE -ne 0) { throw "Release model guard failed" }
~~~

Kỳ vọng `PASS: release-preview Compose model guardrails`, vì model release:

- Không có `develop.watch`.
- Không có `build` hoặc source bind mounts.
- Không có host published ports.
- Có API image release-preview và read-only root filesystem.
- Có database named volume và healthchecks.
- Test clients ở Docker networks phù hợp.

### 24.6. Negative test: trộn nhầm overlay dev vào release

**Chỉ chạy `config | guard`, không deploy**:

~~~bash
set -o pipefail
docker compose --env-file .env.release.example \
  -p devloop_release \
  -f compose.yaml -f compose.watch.yaml -f compose.release.yaml \
  config --format json \
  | python3 scripts/check_release_model.py
~~~

Model trên chứa `build`, `develop.watch` và dev published host port từ Watch overlay. **Guard phải trả non-zero.**

Thử bind nhầm:

~~~bash
set -o pipefail
docker compose --env-file .env.release.example \
  -p devloop_release \
  -f compose.yaml -f compose.bind.yaml -f compose.release.yaml \
  config --format json \
  | python3 scripts/check_release_model.py
~~~

Model trên vẫn chứa `build`, bind mounts và host port từ bind overlay. **Guard phải trả non-zero** dù release overlay đứng cuối.

### 24.7. Vì sao negative test là bằng chứng quan trọng?

`config --quiet` chỉ kiểm structure; nó có thể pass với model **hợp lệ nhưng nguy hiểm**. Một pipeline dùng `grep APP_ENV=production` có thể thấy `APP_ENV` đúng mà bỏ sót `develop.watch`/bind/ports còn lại sau merge. Production acceptance phải xét **whole effective model**.

Trong CI Bash, khi negative test mong đợi non-zero, bắt status có chủ đích:

~~~bash
if docker compose --env-file .env.release.example \
  -p devloop_release \
  -f compose.yaml -f compose.bind.yaml -f compose.release.yaml \
  config --format json \
  | python3 scripts/check_release_model.py
then
  echo "FAIL: guard accepted a dev overlay in release" >&2
  exit 1
else
  echo "PASS: guard rejected mixed dev and release"
fi
~~~

Dùng `set -o pipefail` trong script driver. Đối với pipeline thực, cần phân biệt lỗi input/parser bất ngờ với lỗi rule đúng dự kiến để negative test không “pass vì Compose bị hỏng”.

## 25. Thử release-preview không có host port và Watch

### 25.1. Khởi động release-preview sau khi guard pass

~~~bash
docker compose --env-file .env.release.example \
  -p devloop_release \
  -f compose.yaml -f compose.release.yaml \
  up -d --wait --wait-timeout 90 db api
~~~

**Không thêm `--build`**. Tài liệu này giả định image `compose-devloop-api:release-preview` đã có từ bước 24.4, và source đã được đặt về v1.

### 25.2. HTTP test chạy từ frontend network

~~~bash
docker compose --env-file .env.release.example \
  -p devloop_release \
  -f compose.yaml -f compose.release.yaml \
  --profile test run --rm --no-deps smoke
~~~

`smoke` gọi `http://api:8000`, không đòi host published port. Kỳ vọng `PASS HTTP devloop: code-v1 hello-from-source-v1` nếu đã build từ baseline v1. Nếu build từ source v2, phải ghi expected revision/message tương ứng artifact đã build, không tự chỉnh assertion để che image drift.

### 25.3. Authenticated SQL test của release-preview

~~~bash
docker compose --env-file .env.release.example \
  -p devloop_release \
  -f compose.yaml -f compose.release.yaml \
  --profile test run --rm --no-deps db-smoke
~~~

SQL marker phải pass. Vì project name `devloop_release` khác hai nhánh dev, named volume của nó **được quản lý riêng** theo project naming thông thường; vẫn cần kiểm actual mount names và tránh external/global volumes dùng chung.

### 25.4. Những điều release-preview chưa mô phỏng

- Ingress reverse proxy, TLS và authentication thật.
- Managed DB hoặc secret manager production.
- External backups, RPO/RTO và restore drills.
- Tài nguyên production, runner rights và image provenance đầy đủ.
- Zero-downtime rolling/canary deployment và graceful shutdown ở tải cao.

Release-preview chỉ chứng minh **dev loop artifacts không lọt qua Compose file selection/CI guard**, không chứng minh production readiness toàn bộ.

## 26. CI kiểm riêng dev loop và release artifacts

Một pipeline có thể tách hai cấp:

~~~mermaid
flowchart TD
  PR["PR sửa Python/Compose/docs"] --> VAL["Validate base+bind, base+watch, base+release"]
  VAL --> UNIT["Build image + static/unit checks"]
  UNIT --> IT["DB/API HTTP + SQL integration tests"]
  IT --> GUARD["Release JSON guard"]
  GUARD --> NEG["Negative tests: dev overlays phải bị chặn"]
  NEG --> IMG["Publish approved image digest"]
  IMG --> STAGE["Deploy staging, runtime smoke"]
  STAGE --> APPROVE{"Approval / data migration check?"}
  APPROVE -->|"Không"| BLOCK["Block release"]
  APPROVE -->|"Có"| PROD["Controlled production deploy"]
~~~

### 26.1. Những gì CI nên kiểm bằng lệnh

~~~bash
docker compose -p ci_bind \
  -f compose.yaml -f compose.bind.yaml config --quiet

docker compose -p ci_watch \
  -f compose.yaml -f compose.watch.yaml config --quiet

docker compose --env-file .env.release.example \
  -p ci_release \
  -f compose.yaml -f compose.release.yaml config --quiet
~~~

Sau đó chạy JSON release guard, negative tests và build/integration tests trên **runner có Docker Engine cô lập**. Tránh để PR không tin cậy có quyền truy cập secret production hoặc Docker daemon trên production host.

### 26.2. Khi CI không có Watch terminal tương tác

Đừng làm mọi integration test phụ thuộc editor/file watcher. Test build image artifact và HTTP/SQL behavior bằng `docker compose up -d --wait`; Watch workflow có thể được kiểm riêng qua test chuyên dụng của Dev Experience hoặc manual exercise. **Khả năng test release không được phụ thuộc Watch process đang chạy.**

### 26.3. CI không nên publish debug DB host port

Các one-off clients `smoke`/`db-smoke` đã nằm đúng network. Với CI, có thể dùng release-preview model không host ports để tránh conflict giữa jobs. Đừng thêm `5432:5432` để cho runner từ host dùng SQL client nếu test có thể chạy từ backend service.

### 26.4. Thông tin nên thu khi test thất bại

- Git commit/release digest và Compose plugin version.
- Docker context/Engine version, project name, file list và profiles.
- `docker compose ps -a` và logs `--timestamps`.
- Actual image ID, health state, network/mount metadata không có secrets.
- Watch terminal action logs khi đang test Watch.
- HTTP/SQL assertion fail với expected/actual không nhạy cảm.

**Không in** raw secret, Authorization headers, full environment dump hay dữ liệu upload thật vào CI log.

## 27. Dọn lab an toàn và xử lý vòng đời volume

### 27.1. Dừng Watch foreground trước

Ở terminal B đang chạy:

~~~text
Ctrl+C
~~~

Sau đó dùng terminal A để dừng đúng project. Việc dừng Watch CLI **không xóa source code trên host** và không tự thực hiện backup; hành vi container của `up --watch` hoặc phiên bản Compose cần được kiểm theo lệnh bạn đã dùng.

### 27.2. Dừng nhánh Watch

~~~bash
docker compose -p devloop_watch \
  -f compose.yaml -f compose.watch.yaml \
  down
~~~

### 27.3. Dừng nhánh bind nếu còn chạy

~~~bash
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml \
  down
~~~

### 27.4. Dừng release-preview

~~~bash
docker compose --env-file .env.release.example \
  -p devloop_release \
  -f compose.yaml -f compose.release.yaml \
  down
~~~

`down` thông thường xóa containers/networks của project, **giữ named volumes**. Các source files trên host không mất. Không tự chạy `down -v` chỉ vì kết thúc buổi học; named volume PostgreSQL của mỗi project có thể chứa dữ liệu bạn muốn thử lại.

### 27.5. Chỉ xóa volume demo khi thực sự muốn reset DB

Nếu bạn **chắc chắn** đây là các project lab ephemeral và chấp nhận mất DB marker, có thể dùng đúng project trong lệnh riêng:

~~~bash
# Chỉ dùng với dữ liệu disposable, khi đã xác minh context/project:
docker compose -p devloop_bind \
  -f compose.yaml -f compose.bind.yaml down -v
~~~

Không copy lệnh trên sang production/staging. Nếu đã chạy `down` trước đó, `down -v` ở lần sau có thể không còn đủ metadata container để xóa những volume cũ trong vài tình huống; cần xác định **actual volume name/ownership** thay vì đoán và xóa bừa.

### 27.6. Cập nhật kết quả lab

Ghi một bảng ngắn:

| Evidence | Bind | Watch |
| --- | --- | --- |
| Compose version, OS, Docker context | ... | ... |
| Edit `message.txt` → HTTP v2 | Pass/fail + thời điểm | Pass/fail + Watch sync log |
| Edit `app.py` → revision v2 | Manual restart + test | Sync+restart action + test |
| Edit Dockerfile → image label v2 | Build thủ công nếu cần | Rebuild action + inspect |
| DB SQL marker | Pass/fail | Pass/fail |
| Errors/retries/permissions | Nêu root cause | Nêu root cause |
| Developer experience | Đánh giá dựa trên bằng chứng | Đánh giá dựa trên bằng chứng |

Không cần báo những con số latency giả nếu chưa đo. Chỉ so sánh dữ liệu quan sát thực tế.

## 28. Bài tập nâng cao và tình huống đánh giá

### 28.1. Tình huống A — Framework có hot reload

Giả sử bạn thay Python HTTP server bằng framework có dev server tự theo dõi source changes. Hãy quyết định:

- Bind mount code + framework hot reload có đủ chưa?
- Compose Watch `sync` có thể kết hợp app hot-reloader thế nào?
- Có nên dùng `sync+restart` nữa không, hay gây restart hai tầng thừa?
- Dependency lockfile thay đổi phải trigger `rebuild` ra sao?
- Tài liệu nào nêu rõ giới hạn dev-only server, không dùng ở production?

**Tiêu chí:** Không tự động kết luận “Compose Watch luôn nhanh hơn” nếu framework đã có watcher hiệu quả, và không đưa `--reload` vào image release.

### 28.2. Tình huống B — Frontend có `node_modules`

Một frontend JavaScript dùng dependencies cài trong image. Nếu bind cả thư mục host vào `/app`, `node_modules` trong image có thể bị che bởi host path khác platform.

Thiết kế hai lựa chọn:

- Bind hẹp `src/`, `public/` và mount phụ cho thư mục dependency nếu framework cần.
- Watch `sync` source/assets nhưng `ignore: node_modules/`, `rebuild` khi `package.json` hoặc lockfile đổi.

Hãy giải thích version lockfile, ownership, cache và dev/prod artifact separation. Không đồng bộ host `node_modules` giữa các kiến trúc một cách mặc định.

### 28.3. Tình huống C — Repo nhiều services

Một monorepo có `api/`, `worker/`, `web/`. Nếu Watch path là `.`, một lần chạy formatter có thể trigger hàng trăm events và rebuild không cần thiết.

Yêu cầu:

1. Chọn Watch path theo từng service.
2. Dùng ignore cho `.git`, caches, build outputs, uploaded files, local secrets.
3. Gắn `sync`/`sync+restart`/`rebuild` theo build/runtime semantics của từng service.
4. Kiểm cùng một file không bị nhiều rule chồng chéo gây restart/rebuild lặp.
5. Đo độ trễ và resource consumption khi đổi 1 file, 100 files.
6. Nêu khi nào tách Compose profiles/project để giảm container footprint.

### 28.4. Tình huống D — Windows editor dùng atomic save

Tệp được editor ghi vào file tạm rồi rename đè `app.py`. Bind mount **file riêng** có thể biểu hiện khác với bind thư mục khi source được thay inode hoặc Desktop file-sharing dịch sự kiện.

Hãy:

- So nội dung file host và `/app/app.py` sau save.
- Thử bind directory hẹp thay vì bind file nếu vấn đề phát sinh.
- Kiểm editor save settings, Docker Desktop sharing, WSL filesystem.
- Thử Watch `sync+restart` với path folder và ignore rõ.
- Không xóa volume DB trong quá trình điều tra.

### 28.5. Tình huống E — Watch rebuild lỗi giữa chừng

Dockerfile bị chỉnh sai syntax. Watch cố rebuild và báo fail:

- Dữ liệu PostgreSQL đang ở đâu? Có bị xóa không?
- API container cũ có còn chạy hay đã thay? **Quan sát runtime thật** thay vì phỏng đoán.
- Roll back Dockerfile source và cho Watch rebuild lại.
- Kiểm image label/ID và HTTP/SQL smoke sau khi sửa.
- Không chạy `docker system prune -a` hoặc `down -v` để “dọn build lỗi”.

### 28.6. Tình huống F — Môi trường dev nhiều người dùng chung Docker Engine

Hai developer cùng publish host port 8086 và có Compose project names khác nhau. Hãy thiết kế:

- Project name theo user/task, không trùng và được ghi log.
- Host port allocation hoặc test bằng network-only clients.
- Source workspace và secret source riêng.
- Không dùng global volume `name:` trỏ DB dùng chung.
- Cleanup chỉ theo ownership, không xóa image/volume của người khác.
- CI guard không cho dùng Docker context production cho lab.

## 29. Câu hỏi tự kiểm tra và bài tập thực hành

**Bài 1 — Bốn tầng.** Giải thích khác nhau giữa edit host file, sync/mount into container, process reload và image rebuild. Ví dụ nào cần từng tầng?

**Bài 2 — Hai phương án.** So sánh bind mount với Compose Watch theo quyền file, độ trễ cập nhật, dependency changes, Desktop/WSL2 và bảo mật.

**Bài 3 — Baseline.** Tạo toàn bộ file dự án ở mục 5–9, chạy `docker compose config --quiet` cho base+bind và base+watch.

**Bài 4 — Secret.** Giải thích tại sao `POSTGRES_PASSWORD_FILE` được dùng thay raw password trong Compose YAML. Vì sao file secret lab không được commit?

**Bài 5 — Networks.** Vì sao `smoke` chỉ ở frontend còn `db-smoke` chỉ ở backend? Vì sao `localhost:5432` trong API không gọi được DB?

**Bài 6 — Healthcheck.** `pg_isready` và API `/ready` đang chứng minh gì? Tại sao vẫn cần authenticated SQL assertion?

**Bài 7 — Named volume.** Vì sao rebuild/recreate API không xóa record PostgreSQL? Khi nào `down -v` làm mất dữ liệu?

**Bài 8 — Bind mounts.** Tại sao chỉ mount `/app/app.py` và `/app/content`, không mount toàn repository?

**Bài 9 — Bind read-only.** Container API không sửa được bind source, vậy editor host vẫn có thể cập nhật file không? Phân biệt hai chiều quyền ghi.

**Bài 10 — Bind file visibility.** Sửa `message.txt` thành v2; thu chứng cứ từ host HTTP và container file.

**Bài 11 — Python process state.** Sửa `REVISION` thành v2 nhưng chưa restart API. Vì sao HTTP có thể vẫn v1 dù source file đã đổi?

**Bài 12 — Restart.** Sau `docker compose restart api`, những thay đổi nào được áp dụng? `ports` hoặc `environment` mới có tự vào container không?

**Bài 13 — HTTP smoke.** Chạy one-off smoke sau đổi message và revision với `-e EXPECT_MESSAGE`/`-e EXPECT_REVISION`; mô tả exit code khi assertion fail.

**Bài 14 — SQL smoke.** Chạy DB test hai lần. Vì sao upsert marker có thể lặp lại mà không tạo nhiều rows?

**Bài 15 — Watch action sync.** Xác định vì sao `api/content/message.txt` dùng `sync`, không `rebuild`.

**Bài 16 — Watch sync+restart.** Vì sao `api/app.py` cần `sync+restart` trong lab? Điều gì khác nếu dùng framework tự reload?

**Bài 17 — Watch rebuild.** Thêm Dockerfile label và xác minh qua image inspect. Vì sao thay Dockerfile không thể giải quyết chỉ bằng `restart api`?

**Bài 18 — Overlapping Watch rules.** Giải thích vì sao `content/` và Dockerfile phải bị ignore ở rule `sync+restart` nếu có rules sync/rebuild riêng.

**Bài 19 — Ignore patterns.** Đề xuất danh sách ignore phù hợp khi `api/` có `__pycache__`, `.env`, credentials, uploads và dependency caches.

**Bài 20 — File permissions.** Vì sao Watch sync cần ghi vào `/app`, nhưng bind read-only vẫn cho process API đọc file? `COPY --chown` giúp gì?

**Bài 21 — Port conflict.** Hai project khác tên cùng publish `127.0.0.1:8086`. Vì sao `-p` không tự tránh conflict? Nêu cách chọn port khác.

**Bài 22 — Docker Desktop/WSL2.** Nếu Watch không nhận event, hãy lập một runbook có kiểm editor save mode, host path, file-sharing và actual target.

**Bài 23 — Watch process.** Vì sao API healthy không chứng minh CLI Watch đang chạy? Cần bằng chứng nào từ Watch terminal?

**Bài 24 — Recreate semantics.** `docker compose up -d --force-recreate api` khác gì `restart api` và `up --build`?

**Bài 25 — Database isolation.** Vì sao `devloop_bind`, `devloop_watch`, `devloop_release` có thể có volumes khác nhau dù cùng logical `pg_data`?

**Bài 26 — Security.** Vì sao không thêm Docker socket, `privileged`, root user hay public DB host port để sửa một lỗi Watch?

**Bài 27 — Release overlay.** Kiểm effective model của base+release không có `build`, `develop.watch`, bind source hoặc host port.

**Bài 28 — Negative test.** Cố tình ghép base+watch+release. Guard phải trả lỗi gì? Vì sao prod overlay đứng cuối vẫn không đủ?

**Bài 29 — CI.** Thiết kế các bước config validation, image build/test, Watch-specific check, HTTP/SQL smoke, release guard và artifact digest.

**Bài 30 — Backend data.** Nếu muốn thay PostgreSQL 17 bằng major mới, có nên để Watch `rebuild` database image tự giải quyết data migration không? Vì sao?

**Bài 31 — Tốc độ.** Đo latency của 5 lần sửa message bằng bind và Watch trên cùng máy. Ghi thời điểm và ý nghĩa thay vì bịa kết quả.

**Bài 32 — Rollback.** Sau khi cập nhật API code bị lỗi, cách khôi phục dev source và container khác gì rollback một release image có DB schema changes?

**Bài 33 — Monorepo.** Thiết kế Watch rules cho `api`, `worker`, `frontend` mà không sync `node_modules`, `.git` và secrets.

**Bài 34 — Fault injection.** Chủ động làm sai một Watch `target` rồi phân tích logs, file thực trong container và HTTP; sửa đúng path mà không xóa volume.

**Bài 35 — Tổng kết.** Viết README tối đa một trang cho người mới: preflight, chọn bind/Watch, start/stop, expected HTTP/SQL results, lỗi thường gặp, release safety, cleanup.

**Tiêu chí đạt bài:** Học viên nộp hai file overlay và model `config` hợp lệ, các bằng chứng HTTP/SQL trong cả hai chế độ, ảnh/log Watch actions `sync`, `sync+restart`, `rebuild` (nếu plugin hỗ trợ), kết quả release guard và negative tests. Báo cáo phải phân biệt **file đã đồng bộ**, **process đã nạp code**, **image đã rebuild** và **data vẫn bền**. Không được tuyên bố đã kiểm thử nếu chưa chạy thực tế.

## Kết luận

Vòng lặp phát triển Docker Compose không chỉ là “sửa file rồi refresh trình duyệt”. Nó cần hiểu **file visibility**, **process lifecycle**, **image build** và **data persistence**. Bind mount hợp với nguồn file được đọc thường xuyên hoặc framework có dev reloader; Compose Watch phù hợp khi cần quy tắc `sync`, `sync+restart`, `rebuild` rõ ràng và tránh mount source rộng. Trong cả hai cách, stack nhiều container vẫn cần Docker service DNS, healthchecks, SQL/HTTP smoke tests, secret scope và named volume bền vững. Hãy chọn overlay dev **tường minh**, kiểm Watch version/permissions/ignore patterns và đo kết quả trên platform thực tế; đừng đưa Watch, source bind hoặc debug setup vào release model. Một vòng lặp dev tốt giúp sửa nhanh mà vẫn giữ được sự rõ ràng về **code nào đang chạy, dữ liệu nào được bảo vệ và lỗi nào cần sửa ở đúng tầng**.
