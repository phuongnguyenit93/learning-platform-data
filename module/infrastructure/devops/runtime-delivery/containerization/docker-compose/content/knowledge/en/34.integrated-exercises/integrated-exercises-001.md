# Dựng ứng dụng API và cơ sở dữ liệu với network cùng named volume

## 1. Đề bài tổng hợp và kết quả cần đạt

Bạn được giao dựng một ứng dụng quản lý công việc nhỏ, có HTTP API và cơ sở dữ liệu PostgreSQL. Mọi thành phần chạy bằng **Docker Compose**; API nhận request từ máy phát triển, kết nối PostgreSQL qua **network riêng của project**, còn dữ liệu database nằm trong **named volume** để không biến mất khi container bị thay thế.

Đây là bài thực hành tổng hợp của chương **Thực hành tổng hợp**, thuộc module **DEVOPS_DOCKER_COMPOSE**. Bài phối hợp các kỹ năng khai báo service, build image, networking/DNS, mapping port, biến môi trường, file-backed secret, healthcheck, startup dependencies, named volume, logs và chẩn đoán. Mục tiêu không phải chỉ có hai container hiện trạng thái `Up` mà là chứng minh được **API thực sự đọc/ghi PostgreSQL, cô lập đường truy cập và giữ dữ liệu qua vòng đời container**.

### 1.1. Tiêu chí hoàn thành

Sau bài thực hành, bạn cần chứng minh được:

1. Chạy `docker compose config --quiet` thành công trước khi tạo tài nguyên.
2. Build image API từ `Dockerfile`; PostgreSQL chạy bằng image chính thức được chọn phiên bản rõ.
3. Truy cập API qua `http://127.0.0.1:18080` trên Docker host thử nghiệm.
4. API kết nối database bằng hostname **`db`**, cổng **5432**, không dùng IP container hoặc `localhost`.
5. Service `api` và `db` cùng thuộc một Compose network; PostgreSQL **không publish host port**.
6. PostgreSQL có healthcheck; API đợi `db` healthy khi stack được khởi động bằng Compose.
7. Dữ liệu bảng `tasks` được lưu trong **named volume `pg_data`**, không phụ thuộc filesystem tạm của container.
8. HTTP API hỗ trợ **GET danh sách**, **GET chi tiết**, **POST tạo**, **PATCH trạng thái** và **DELETE**.
9. SQL dùng **parameter binding**, không nối input từ JSON thành câu SQL.
10. Sau khi tạo dữ liệu mới, `docker compose up -d --force-recreate` hoặc `docker compose down` rồi `up`, dữ liệu vẫn còn.
11. Khi tạm dừng DB, endpoint readiness phản ánh lỗi còn liveness của process API vẫn có thể trả 200; khôi phục DB xong endpoint hoạt động lại.
12. Biết cách xem log, trạng thái, network, volume, backup và cleanup mà **không xóa dữ liệu ngoài ý muốn**.

**Không có bước nào yêu cầu chạy trên production**. Lab dùng credential và dữ liệu giả, một PostgreSQL container và một HTTP server đơn giản; nó không thay thế kiến trúc HA, migration pipeline, auth, TLS, connection pool, backup và giám sát production.

### 1.2. Sơ đồ kiến trúc cần tạo

```mermaid
flowchart TB
    HOST["Trình duyệt / curl từ Docker host<br/>127.0.0.1:18080"]
    subgraph PROJECT["Compose project: api-db-lab"]
      subgraph NET["Network: app_net (bridge)"]
        API["api<br/>Python HTTP :8000<br/>GET/POST/PATCH/DELETE"]
        DB["db<br/>PostgreSQL 17 :5432<br/>healthcheck pg_isready"]
      end
      VOL[("Named volume: pg_data<br/>PostgreSQL cluster data")]
      SEC["Secret: db_password<br/>file /run/secrets/db_password"]
      API -->|"DNS db + TCP/5432<br/>Psycopg parameterized SQL"| DB
      DB -->|"PGDATA read/write"| VOL
      SEC -.->|"file mount"| API
      SEC -.->|"file mount"| DB
    end
    HOST -->|"Published 127.0.0.1:18080 → :8000"| API
```

Các mũi tên tương ứng những luồng khác nhau:

- HTTP request đi từ **host tới API** qua `ports`.
- Kết nối API → DB đi **bên trong Compose network** theo DNS service `db`.
- PostgreSQL đọc/ghi file cơ sở dữ liệu vào **named volume**, không thông qua API.
- Secret được cấp dưới dạng **file mount** cho hai container; ứng dụng không cần in password ra log.

### 1.3. Hợp đồng giao tiếp đơn giản

| Tác nhân | Endpoint/đích | Giao thức | Phạm vi |
|---|---|---|---|
| Host → API | `127.0.0.1:18080` | HTTP | Chỉ loopback của Docker host trong lab |
| API → DB | `db:5432` | PostgreSQL/TCP | Docker network `app_net` |
| PostgreSQL → volume | `/var/lib/postgresql/data` | Filesystem | Named volume `pg_data` |
| App → secret | `/run/secrets/db_password` | File đọc | Chỉ container được cấp secret |

Bảng này giúp tránh ba nhầm lẫn phổ biến: host port không phải DB port; `localhost` trong API không trỏ đến PostgreSQL; và named volume không phải một bảng SQL hay một network.

## 2. Chuẩn bị và lưu ý an toàn

### 2.1. Điều kiện tiên quyết

Bạn cần:

- Docker Engine đang chạy Linux containers, có Docker Compose V2 qua lệnh `docker compose`.
- Quyền sử dụng Docker Engine **thử nghiệm** và đủ tài nguyên cho API + PostgreSQL.
- Kết nối registry/PyPI để tải `postgres:17-alpine`, `python:3.12-slim` và cài package Psycopg, hoặc image/cache đã chuẩn bị sẵn.
- Terminal Bash/Zsh hoặc PowerShell, text editor lưu UTF-8, công cụ HTTP `curl` hoặc `Invoke-RestMethod`.
- Host port **18080** chưa bị ứng dụng khác chiếm.
- Không sử dụng mật khẩu/dữ liệu khách hàng thật.

Các lệnh đầu tiên:

```bash
docker compose version
docker context show
docker version
docker info --format 'Engine={{.Name}} OS={{.OSType}} Arch={{.Architecture}}'
```

**Kiểm tra Docker context rất quan trọng.** Nếu Docker CLI trỏ remote Engine, `127.0.0.1:18080` trong Compose chỉ là loopback của **Docker host từ xa**, không nhất thiết truy cập được từ laptop. Các lệnh `docker compose exec` vẫn có thể kiểm tra ứng dụng nội bộ trên Engine đó.

### 2.2. Cấu trúc thư mục của bài lab

Tạo workspace riêng:

```text
api-db-lab/
├── compose.yaml
├── .gitignore
├── api/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── .dockerignore
│   └── app.py
├── db/
│   └── init/
│       └── 001_init.sql
└── secrets/
    └── db_password.txt    # tạo local, KHÔNG commit
```

Mở terminal trong thư mục `api-db-lab` trước khi chạy các lệnh Compose. Không tạo những file lab này bên cạnh tệp Markdown của bài học; đây là **hướng dẫn để người học tạo trong workspace riêng**.

Bash/Zsh:

```bash
mkdir -p api db/init secrets
```

PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path api, db/init, secrets
```

### 2.3. Tạo secret demo

Bash/Zsh:

```bash
printf '%s' 'LAB_ONLY_CHANGE_ME_12345' > secrets/db_password.txt
```

PowerShell 5.1+:

```powershell
Set-Content -Path secrets/db_password.txt -Value 'LAB_ONLY_CHANGE_ME_12345' -NoNewline -Encoding Ascii
```

Giá trị chỉ dùng cho lab, không dùng lại ở staging/production. Không copy secret thật vào file này.

Tệp `.gitignore`:

```gitignore
secrets/
.env
.env.*
*.log
*.dump
*.backup
__pycache__/
```

`.gitignore` không xóa lịch sử secret từng commit. Nếu credential thật đã bị đưa vào Git hoặc log, phải xử lý lộ lọt và rotation theo chính sách.

**Lưu ý quyền file:** file-backed secrets trong Compose local có thể được triển khai bằng bind mount; việc hỗ trợ `uid`/`gid`/`mode` có giới hạn tùy platform. Lab chạy process API theo user mặc định của base image để tránh ép người học mở quyền secret trên host. Trong production, phải thiết kế **non-root user**, secret permissions và role DB riêng, không đổi `chmod 777` để “sửa nhanh”.

## 3. Định nghĩa schema ban đầu của PostgreSQL

### 3.1. Tệp db/init/001_init.sql

```sql
CREATE TABLE public.tasks (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title TEXT NOT NULL,
    done BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT tasks_title_valid
      CHECK (char_length(BTRIM(title)) BETWEEN 1 AND 200)
);

CREATE INDEX tasks_done_idx ON public.tasks (done);

INSERT INTO public.tasks (title, done)
VALUES
    ('Kiểm tra API kết nối PostgreSQL', FALSE),
    ('Kiểm tra named volume giữ dữ liệu', FALSE);
```

Khi PostgreSQL **khởi tạo cluster mới**, official image chạy các file `.sql` trong `/docker-entrypoint-initdb.d` theo thứ tự tên. Script tạo bảng, khóa chính, check constraint, index và hai bản ghi mẫu.

Ý nghĩa:

| Trường/constraint | Mục đích |
|---|---|
| `id BIGINT ... IDENTITY` | PostgreSQL tự cấp ID; không yêu cầu client tự đoán ID |
| `title TEXT NOT NULL` | Tiêu đề là bắt buộc |
| `done BOOLEAN DEFAULT FALSE` | Trạng thái hoàn thành có default |
| `created_at TIMESTAMPTZ` | Lưu thời điểm có timezone |
| `tasks_title_valid` | Ràng buộc độ dài tiêu đề sau trim, bảo vệ cả khi SQL được gọi ngoài API |
| `tasks_done_idx` | Index minh họa; với bảng cực nhỏ không phải tối ưu bắt buộc |

**Không viết SQL bằng cách nối dữ liệu JSON trực tiếp vào query.** App sẽ dùng placeholder `%s` của Psycopg.

### 3.2. Điều kiện tiên quyết cho init script

Cơ chế của PostgreSQL official image:

1. Nếu data directory **chưa có PostgreSQL cluster**, entrypoint khởi tạo database và user theo `POSTGRES_DB`/`POSTGRES_USER`/`POSTGRES_PASSWORD_FILE`.
2. Nó chạy các script phù hợp trong `/docker-entrypoint-initdb.d`.
3. Server PostgreSQL chính thức bắt đầu phục vụ kết nối.
4. Nếu volume đã có cluster ở lần khởi động sau, **không chạy lại init script**.

Hệ quả: thay đổi `001_init.sql` sau lần đầu **không** tự thêm cột hoặc chạy seed lại khi bạn gọi `docker compose restart db`. Muốn đổi schema của DB đang có dữ liệu, dùng migration có version, backup và rollback/roll-forward có kiểm soát, không dựa vào init script.

**Quan trọng theo phiên bản:** lab pin image `postgres:17-alpine` và mount data ở `/var/lib/postgresql/data`. PostgreSQL official image phiên bản 18 có thay đổi quy ước data path/PGDATA. Không thay tag thành `latest` hoặc `postgres:18` rồi giữ nguyên volume path mà không kiểm tra tài liệu upgrade.

## 4. Đóng gói API thành image riêng

### 4.1. Tệp api/requirements.txt

```text
psycopg[binary]==3.2.13
```

Psycopg 3 là PostgreSQL adapter cho Python. Extra `[binary]` cài package binary phù hợp với hệ điều hành/kiến trúc mà pip hỗ trợ; ví dụ dùng một phiên bản cố định để dễ tái tạo.

Với ứng dụng production, pin và kiểm tra cả transitive dependencies/hash, SBOM/security policy, native wheel cho `linux/amd64` và `linux/arm64`. Không tự giả định package mới nhất hoặc image tag luôn bất biến.

### 4.2. Tệp api/Dockerfile

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN python -m pip install --no-cache-dir -r /app/requirements.txt

COPY app.py /app/app.py

EXPOSE 8000

CMD ["python", "-u", "/app/app.py"]
```

Giải thích:

- `FROM python:3.12-slim` chọn Python 3.12 với base Linux nhỏ gọn, có nhiều kiến trúc thông dụng.
- `WORKDIR /app` thiết lập working directory bên trong image.
- `COPY requirements.txt` trước source cho phép tận dụng build cache khi chỉ sửa `app.py`.
- `RUN pip install` diễn ra **lúc build**, cần PyPI hoặc cache tương ứng.
- `EXPOSE 8000` chỉ khai báo cổng mà tiến trình sẽ nghe; host access còn cần `ports` trong Compose.
- `CMD` chạy Python dưới PID chính của container, unbuffered logs.
- File này **không tạo volume PostgreSQL** và không chứa password.

**Giới hạn có chủ đích:** Dockerfile lab chạy bằng user mặc định của image để đơn giản hóa file-backed secret permissions trên nhiều host. Production nên chạy API bằng non-root UID/GID và cấp quyền đọc secret tối thiểu, đồng thời thêm TLS, authentication, limits, image digest, vulnerability scanning, logging và graceful shutdown.

### 4.3. Tệp api/.dockerignore

```dockerignore
__pycache__/
*.pyc
.venv/
venv/
.git/
.env
.env.*
secrets/
*.log
*.dump
```

Build context của service `api` là `./api`; những file ở `../secrets` **không được đưa vào build context**. `.dockerignore` vẫn có ích để tránh kéo artifact/binary host và thông tin nhạy cảm nếu cấu trúc project thay đổi.

### 4.4. API dùng HTTP server của Python và Psycopg

Để tập trung vào Compose network/volume, ứng dụng sử dụng `http.server` trong Python standard library thay vì thêm framework. Cách này giảm số package, nhưng **không phải HTTP server có khả năng bảo mật và hiệu năng production**. Nó dành cho lab trên host loopback.

Tạo `api/app.py`:

```python
import json
import os
import re
import sys
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import psycopg
from psycopg.rows import dict_row


def log_event(event, **fields):
    payload = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "service": "api",
        "event": event,
        **fields,
    }
    print(json.dumps(payload), flush=True)


def require_env(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"required environment missing: {name}")
    return value


def load_settings():
    host = require_env("DB_HOST")
    name = require_env("DB_NAME")
    user = require_env("DB_USER")
    password_file = require_env("DB_PASSWORD_FILE")
    port = int(os.environ.get("DB_PORT", "5432"))

    password = Path(password_file).read_text(
        encoding="utf-8"
    ).rstrip("\r\n")
    if not password:
        raise RuntimeError("database password file is empty")

    return {
        "host": host,
        "port": port,
        "dbname": name,
        "user": user,
        "password": password,
        "connect_timeout": 3,
        "application_name": "api-db-lab",
    }


try:
    DB_SETTINGS = load_settings()
except (RuntimeError, OSError, ValueError) as exc:
    # Không in password; chỉ in loại lỗi cấu hình.
    log_event("configuration_failed", error_type=type(exc).__name__)
    raise SystemExit(2)


def connect_db():
    return psycopg.connect(
        **DB_SETTINGS,
        row_factory=dict_row,
    )


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Không in raw URL/query string ra stdout.
        pass

    def send_json(self, status, payload):
        body = (json.dumps(payload, ensure_ascii=False) + "\n").encode(
            "utf-8"
        )
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def read_json_object(self):
        # Lab giới hạn request body tối đa 4 KiB.
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return None
        if size <= 0 or size > 4096:
            return None
        try:
            parsed = json.loads(
                self.rfile.read(size).decode("utf-8")
            )
        except (ValueError, UnicodeDecodeError):
            return None
        return parsed if isinstance(parsed, dict) else None

    def run_query(self, operation):
        try:
            with connect_db() as conn:
                status, payload = operation(conn)
        except (psycopg.Error, OSError) as exc:
            # Không in connection string, SQL params hoặc secret.
            log_event(
                "database_request_failed",
                error_type=type(exc).__name__,
            )
            status, payload = 503, {"error": "database_unavailable"}
        self.send_json(status, payload)

    def path_and_id(self):
        path = urlsplit(self.path).path
        match = re.fullmatch(r"/tasks/([1-9][0-9]*)", path)
        item_id = int(match.group(1)) if match else None
        return path, item_id

    def do_GET(self):
        path, item_id = self.path_and_id()

        if path == "/health/live":
            self.send_json(200, {"alive": True})
            return

        if path == "/health/ready":
            def check(conn):
                # Lỗi nếu table chưa có hoặc DB không sẵn sàng.
                conn.execute("SELECT 1 FROM public.tasks LIMIT 1")
                return 200, {"ready": True}
            self.run_query(check)
            return

        if path == "/tasks":
            def list_tasks(conn):
                records = conn.execute(
                    """
                    SELECT id, title, done,
                           created_at::text AS created_at
                    FROM public.tasks
                    ORDER BY id
                    LIMIT 100
                    """
                ).fetchall()
                return 200, {"items": records, "count": len(records)}
            self.run_query(list_tasks)
            return

        if item_id is not None:
            def get_task(conn):
                record = conn.execute(
                    """
                    SELECT id, title, done,
                           created_at::text AS created_at
                    FROM public.tasks
                    WHERE id = %s
                    """,
                    (item_id,),
                ).fetchone()
                if record is None:
                    return 404, {"error": "task_not_found"}
                return 200, record
            self.run_query(get_task)
            return

        self.send_json(404, {"error": "not_found"})

    def do_POST(self):
        path, _ = self.path_and_id()
        if path != "/tasks":
            self.send_json(404, {"error": "not_found"})
            return

        data = self.read_json_object()
        title = data.get("title") if data else None
        if not isinstance(title, str):
            self.send_json(400, {"error": "title_must_be_string"})
            return
        title = title.strip()
        if not 1 <= len(title) <= 200:
            self.send_json(400, {"error": "title_length_must_be_1_to_200"})
            return

        def create(conn):
            task = conn.execute(
                """
                INSERT INTO public.tasks (title)
                VALUES (%s)
                RETURNING id, title, done,
                          created_at::text AS created_at
                """,
                (title,),
            ).fetchone()
            return 201, task

        self.run_query(create)

    def do_PATCH(self):
        _, item_id = self.path_and_id()
        if item_id is None:
            self.send_json(404, {"error": "not_found"})
            return

        data = self.read_json_object()
        if not data or type(data.get("done")) is not bool:
            self.send_json(400, {"error": "done_must_be_boolean"})
            return

        def update(conn):
            record = conn.execute(
                """
                UPDATE public.tasks SET done = %s
                WHERE id = %s
                RETURNING id, title, done,
                          created_at::text AS created_at
                """,
                (data["done"], item_id),
            ).fetchone()
            if record is None:
                return 404, {"error": "task_not_found"}
            return 200, record

        self.run_query(update)

    def do_DELETE(self):
        _, item_id = self.path_and_id()
        if item_id is None:
            self.send_json(404, {"error": "not_found"})
            return

        def delete(conn):
            record = conn.execute(
                "DELETE FROM public.tasks WHERE id = %s RETURNING id",
                (item_id,),
            ).fetchone()
            if record is None:
                return 404, {"error": "task_not_found"}
            return 200, {"deleted": record["id"]}

        self.run_query(delete)


log_event(
    "server_starting",
    port=8000,
    database_host=DB_SETTINGS["host"],
)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

### 4.5. Vì sao code này chứng minh kết nối DB thật?

App không trả dữ liệu giả trong bộ nhớ:

- `connect_db()` mở **PostgreSQL/TCP connection** tới host `db` theo cấu hình Compose.
- `GET /health/ready` thực hiện một SQL query vào bảng `public.tasks`. Nếu DB không mở cổng, login lỗi hoặc bảng chưa tồn tại, readiness trả 503.
- `POST /tasks` gửi `INSERT ... VALUES (%s)` và nhận ID từ PostgreSQL.
- `PATCH`/`DELETE` thực sự thay đổi dữ liệu tại DB.
- Mọi request tạo một connection mới, đóng khi ra khỏi context `with`. Đây là lựa chọn nhỏ gọn cho lab, không phải connection pooling production.
- `with psycopg.connect(...) as conn` commit khi hoàn thành thành công, rollback nếu exception và đóng kết nối khi thoát.
- `row_factory=dict_row` biến mỗi dòng query thành dict để trả JSON.
- `created_at::text` tránh phải serialize kiểu `datetime` trực tiếp.
- Không trả password qua endpoint hoặc in query params chứa dữ liệu nhạy cảm.

**Giới hạn:** đây là mẫu học tập, chưa có authentication/authorization, CSRF/CORS policy, idempotency key, rate limiting, request tracing, graceful draining, pagination tổng quát hoặc mapping HTTP error tinh vi. Hàm `run_query` đang quy mọi `psycopg.Error` thành 503 cho dễ nhận biết dependency error; ứng dụng thực tế cần phân biệt lỗi programming/constraint, timeout, SQLSTATE và mã 4xx/5xx phù hợp.

## 5. compose.yaml: kết nối network với named volume

Tạo `compose.yaml` ở thư mục root:

```yaml
name: api-db-lab

services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: appuser
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - type: volume
        source: pg_data
        target: /var/lib/postgresql/data
      - type: bind
        source: ./db/init/001_init.sql
        target: /docker-entrypoint-initdb.d/001_init.sql
        read_only: true
        bind:
          create_host_path: false
    networks:
      - app_net
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -t 2'
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 20s
    stop_grace_period: 30s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: api-db-lab-api:dev
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: appdb
      DB_USER: appuser
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    networks:
      - app_net
    ports:
      - "127.0.0.1:18080:8000"
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=3).close()"
      interval: 5s
      timeout: 4s
      retries: 3
      start_period: 10s
    stop_grace_period: 20s

networks:
  app_net:
    driver: bridge

volumes:
  pg_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Cấu hình dùng Compose V2 với cú pháp `services`, `networks`, `volumes` và `secrets` chuẩn. `name: api-db-lab` giúp đặt tên tài nguyên nhất quán trong lab. Trên một Docker Engine dùng chung, chạy hai bản lab cùng tên project có thể gây trùng tài nguyên; dùng `-p <tên riêng>` khi chủ ý tạo project khác và điều chỉnh host port cho tương ứng.

### 5.1. Phân tích phần network

```yaml
services:
  db:
    networks: [app_net]
  api:
    networks: [app_net]

networks:
  app_net:
    driver: bridge
```

Compose tạo một network ở cấp **project**. Nếu không đặt top-level `networks`, Compose cũng tự tạo network `default`; ở lab, khai báo `app_net` tường minh để học viên quan sát.

Trên network này:

- Service `db` có DNS hostname **`db`**.
- API gửi đến `db:5432`; hostname được Docker embedded DNS giải quyết.
- Container DB có thể được recreate và nhận IP mới; tên service vẫn là cách tham chiếu ổn định trong network.
- Không cần `links`, `extra_hosts`, `container_name`, IP tĩnh hay tự cấu hình `/etc/hosts`.
- API và DB cùng network **không có nghĩa** DB được publish ra host.
- Hai container chia sẻ network theo project, không dùng `network_mode: host`.

### 5.2. Phân tích phần named volume

```yaml
services:
  db:
    volumes:
      - type: volume
        source: pg_data
        target: /var/lib/postgresql/data

volumes:
  pg_data: {}
```

- `pg_data` là **logical volume name** trong Compose file.
- Theo `name: api-db-lab`, Docker thường tạo volume thực như `api-db-lab_pg_data`, trừ khi có override/cấu hình khác; luôn xác minh bằng `docker volume ls`.
- Volume lưu dữ liệu cluster PostgreSQL ở đúng đường dẫn của image **PostgreSQL 17**.
- Container mới gắn lại **cùng named volume** sẽ thấy database và bảng cũ.
- `docker compose down` bình thường **không xóa named volume**.
- `docker compose down -v` **có thể xóa named volumes** được khai báo; không dùng chỉ để “refresh” API/DB.

Một named volume khác bind mount: volume là tài nguyên Docker quản lý, không nhất thiết nằm ở một đường dẫn host bạn tự chọn. Không chọc sửa file `PGDATA` trực tiếp trên host khi server đang chạy.

### 5.3. Phân tích bind mount SQL khởi tạo

```yaml
- type: bind
  source: ./db/init/001_init.sql
  target: /docker-entrypoint-initdb.d/001_init.sql
  read_only: true
  bind:
    create_host_path: false
```

Đây là **bind mount** một tệp SQL từ source lab vào container, **khác** named volume `pg_data`. `create_host_path: false` giúp phát hiện lỗi quên tạo file, tránh âm thầm tạo thư mục mang tên file.

`read_only: true` chặn container sửa trực tiếp file SQL trên host; nó **không** làm PostgreSQL data directory read-only, vì thư mục dữ liệu vẫn được mount volume có quyền ghi.

### 5.4. Phân tích secret

```yaml
services:
  db:
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets: [db_password]
  api:
    environment:
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets: [db_password]

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Compose mount file secret cho **service đã khai báo `secrets`**, không tự mount mọi secret cho mọi container. Official PostgreSQL image hỗ trợ biến `POSTGRES_PASSWORD_FILE` để đọc password từ file khi init; Python API đọc từ `DB_PASSWORD_FILE` theo logic của `app.py`.

**Cần hiểu giới hạn:** file-backed secret trên Compose local không phải vault có rotation/ACL đầy đủ. Người có quyền Docker Engine có thể inspect/mount/copy dữ liệu; khi production cần quản lý quyền và nguồn secret phù hợp. Trong lab, `appuser` được POSTGRES_USER tạo với quyền quản trị database theo cách entrypoint demo, không phải app role tối thiểu production.

Đổi nội dung `db_password.txt` **sau khi cluster đã khởi tạo** không tự thay password PostgreSQL lưu trong DB. Muốn xoay mật khẩu phải có quy trình `ALTER ROLE`/cập nhật client và xác minh, không xóa volume cho tiện.

### 5.5. Phân tích healthcheck và depends_on

```yaml
db:
  healthcheck:
    test:
      - CMD-SHELL
      - 'pg_isready -h 127.0.0.1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB" -t 2'

api:
  depends_on:
    db:
      condition: service_healthy
```

- `pg_isready` kiểm tra PostgreSQL có nhận kết nối hay không; nó **không** chứng minh password app đúng hoặc bảng `tasks` tồn tại.
- Cú pháp `$$POSTGRES_USER`/`$$POSTGRES_DB` escape dấu `$` trong Compose, để **shell bên trong container** lấy biến của PostgreSQL thay vì Compose nội suy trước trên host.
- `-h 127.0.0.1` kiểm tra listener TCP của PostgreSQL container. Với official init flow, điều này giúp tránh đọc health từ **temporary Unix-socket-only postmaster** trong quá trình chạy init scripts.
- `depends_on.condition: service_healthy` khiến Compose đợi DB healthy trước khi bắt đầu tạo/start API trong vòng `up` được điều phối.
- API healthcheck còn thực hiện `GET /health/ready`, đi qua connection + bảng thực; vì thế giúp phát hiện lỗi credential/schema ở tầng ứng dụng.

**Cảnh báo quan trọng:** `depends_on` **không phải service discovery** (DNS do network thực hiện), **không phải runtime reconnect** và **không tự restart API khi DB bị unhealthy về sau**. API vẫn cần timeout/retry an toàn và endpoint readiness riêng.

### 5.6. Phân tích mapping port

```yaml
ports:
  - "127.0.0.1:18080:8000"
```

Trong lab:

- `18080` là cổng **Docker host**.
- `8000` là cổng API **bên trong container**.
- `127.0.0.1` giới hạn publish ở loopback của Docker host trên Engine hỗ trợ binding này.
- PostgreSQL **không có `ports`**, vì API truy cập DB trong Docker network nên không cần công bố `5432` trên host.
- `EXPOSE 8000` trong Dockerfile **không tự publish** host port.

Trên Docker Desktop/remote Engine, cách truy cập loopback có thể khác theo môi trường; nếu không gửi được request từ máy client, kiểm tra Docker host/context trước khi đổi `ports` thành `0.0.0.0`. Không mở DB lên Internet để “kiểm tra cho tiện”.

## 6. Preflight: xác minh model trước khi chạy

### 6.1. Kiểm tra cú pháp và file thực có mặt

Đứng tại thư mục `api-db-lab`:

```bash
docker context show
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config --networks
docker compose config --volumes
```

Kỳ vọng:

- Service: `db`, `api`.
- Network: `app_net`.
- Volume: `pg_data`.
- Secret file `./secrets/db_password.txt` đã được tạo.
- Bind mount source `./db/init/001_init.sql` tồn tại.
- Không có host port mapping cho `db`.

`config --quiet` kiểm tra Compose model, nội suy và một số ràng buộc cấu hình, **không đảm bảo** image pull được, password đúng, PostgreSQL init thành công hoặc API SQL query hợp lệ.

### 6.2. Kiểm tra dữ liệu nhạy cảm trước khi chia sẻ output

```bash
docker compose config --images
docker compose config --hash
```

`--images` liệt kê image references; `--hash` hiển thị hash cấu hình service theo Compose version hỗ trợ. Những phép kiểm tra này giúp nhận diện model đã resolve nhưng **không thay test runtime**.

**Không dán public output đầy đủ của `docker compose config` hay `docker inspect` khi làm việc với stack thật**, vì environment nội suy có thể chứa password/token hoặc host paths nhạy cảm. Lab dùng path secret và user demo; trong production phải áp dụng data classification.

### 6.3. Một “cổng kiểm” trước khi chạy

```text
[ ] Docker context = Engine test, KHÔNG phải production
[ ] Working directory = api-db-lab
[ ] compose.yaml có đúng 2 service api và db
[ ] api chỉ publish 127.0.0.1:18080
[ ] db không publish 5432 lên host
[ ] secret file local được ignore trong Git
[ ] app.py, Dockerfile, requirements.txt tồn tại
[ ] db/init/001_init.sql tồn tại và đọc được
[ ] named volume pg_data chưa bị gắn nhầm external/name cố định
[ ] Dung lượng disk đủ để build image và init DB
```

Nếu Docker Engine đang chứa dữ liệu quan trọng của người khác, nên tạo project name riêng hoặc dùng VM lab tách biệt. Tên project bảo vệ **phạm vi tài nguyên Compose**, nhưng không thay quản lý quyền của Docker Engine.

## 7. Dựng và chạy toàn bộ stack

### 7.1. Build image và chờ hai service healthy

```bash
docker compose up -d --build --wait --wait-timeout 120
```

`--build` yêu cầu build API image từ Dockerfile. `--wait` yêu cầu CLI đợi các service running/healthy theo trạng thái; các Docker Compose V2 cũ có thể chưa hỗ trợ flag này.

Nếu phiên bản cũ không hỗ trợ `--wait`:

```bash
docker compose up -d --build
docker compose ps -a
docker compose logs --tail=80 db api
```

Rồi đợi DB/API health chuyển sang `healthy` trước khi gọi API.

**Đừng xem một dòng “Started” trong output của `up` là bằng chứng DB schema đã đúng**. API readiness mới thực hiện SQL thực.

### 7.2. Kiểm tra trạng thái

```bash
docker compose ps -a
docker compose logs --tail=60 --timestamps db
docker compose logs --tail=60 --timestamps api
```

Các trạng thái mong đợi:

| Service | Trạng thái | Điều kiện |
|---|---|---|
| `db` | Up (healthy) | `pg_isready` chấp nhận kết nối TCP |
| `api` | Up (healthy) | HTTP request nội bộ `/health/ready` có thể query bảng `tasks` |
| Network | Đã tạo | Cả API và DB tham gia `app_net` |
| Volume | Đã tạo | `pg_data` được mount vào thư mục PGDATA |
| Image API | Đã build | Tag `api-db-lab-api:dev` có trong image store local |

Nếu API unhealthy, đừng bắt đầu bằng tăng retries vô hạn. Kiểm tra DB logs, schema, password file và kết nối.

### 7.3. Kiểm tra HTTP readiness

Trên Docker host local, Bash/Zsh:

```bash
curl -i http://127.0.0.1:18080/health/live
curl -i http://127.0.0.1:18080/health/ready
```

Dự kiến:

```text
HTTP/1.0 200 OK
...
{"alive": true}

HTTP/1.0 200 OK
...
{"ready": true}
```

HTTP server trong lab dùng `BaseHTTPRequestHandler` nên có thể trả dòng trạng thái HTTP/1.0; đó không phải dấu hiệu lỗi Compose.

Trên PowerShell:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:18080/health/live'
Invoke-RestMethod -Uri 'http://127.0.0.1:18080/health/ready'
```

Khi dùng **Windows PowerShell 5.1**, `curl` có thể là alias cho `Invoke-WebRequest`. Muốn dùng cú pháp curl của Bash, gọi rõ `curl.exe` hoặc dùng `Invoke-RestMethod`.

### 7.4. Nếu Docker Engine là remote

`ports: 127.0.0.1:18080:8000` bind tại loopback Docker host **từ xa**, không trực tiếp tại laptop. Bạn có thể gọi API bên trong container để xác minh mà không mở host binding rộng hơn:

```bash
docker compose exec -T api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=3).read().decode())"
```

Nếu cần truy cập API từ máy client khác, dùng phương án network/SSH tunnel được phê duyệt. Không sửa `127.0.0.1` thành `0.0.0.0` trên một host công khai chỉ để vượt qua lỗi kết nối.

## 8. Thử API CRUD thật với PostgreSQL

### 8.1. GET danh sách bản ghi khởi tạo

```bash
curl -i http://127.0.0.1:18080/tasks
```

JSON minh họa:

```json
{
  "items": [
    {
      "id": 1,
      "title": "Kiểm tra API kết nối PostgreSQL",
      "done": false,
      "created_at": "2026-11-30 03:00:00+00"
    },
    {
      "id": 2,
      "title": "Kiểm tra named volume giữ dữ liệu",
      "done": false,
      "created_at": "2026-11-30 03:00:00+00"
    }
  ],
  "count": 2
}
```

Thời điểm `created_at` là **giá trị ví dụ**, phụ thuộc lúc DB thực thi script. Nếu volume đã từng khởi tạo, ID/số bản ghi có thể khác; dùng `GET /tasks` và SQL để xác minh trạng thái thực.

PowerShell:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:18080/tasks'
```

### 8.2. POST thêm một task

Bash/Zsh:

```bash
curl -i -X POST http://127.0.0.1:18080/tasks \
  -H 'Content-Type: application/json' \
  --data '{"title":"Hoàn thành bài Docker Compose tổng hợp"}'
```

PowerShell:

```powershell
$body = ${ title = 'Hoàn thành bài Docker Compose tổng hợp' } | ConvertTo-Json -Compress
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:18080/tasks' -ContentType 'application/json' -Body $body
```

Dự kiến `HTTP 201` và response chứa ID tự cấp (thường là 3 nếu database hoàn toàn mới). Không hardcode ID bằng assumption trong chương trình production; client phải lấy ID thực từ response.

### 8.3. GET chi tiết task

Nếu POST vừa trả `id=3`:

```bash
curl -i http://127.0.0.1:18080/tasks/3
```

Nếu ID của bạn khác, thay `3` bằng ID trong JSON từ bước POST.

### 8.4. PATCH trạng thái done

Bash/Zsh:

```bash
curl -i -X PATCH http://127.0.0.1:18080/tasks/3 \
  -H 'Content-Type: application/json' \
  --data '{"done":true}'
```

PowerShell:

```powershell
$body = ${ done = $true } | ConvertTo-Json -Compress
Invoke-RestMethod -Method Patch -Uri 'http://127.0.0.1:18080/tasks/3' -ContentType 'application/json' -Body $body
```

Dự kiến task trả về có `done: true`.

### 8.5. DELETE một task được chọn

Chỉ xóa task **bạn chủ ý tạo** trong lab:

```bash
curl -i -X DELETE http://127.0.0.1:18080/tasks/3
```

Ví dụ phản hồi:

```json
{"deleted": 3}
```

Nếu mục tiêu của bước kế tiếp là **kiểm tra dữ liệu bền vững qua recreate**, hãy **tạo thêm một task mới và KHÔNG xóa nó**. Chúng ta sẽ dùng nó làm dấu mốc.

### 8.6. Trường hợp lỗi cần kiểm tra

| Request | Kỳ vọng | Ý nghĩa |
|---|---|---|
| `GET /tasks` | 200 | DB đọc được danh sách |
| `GET /tasks/999999` | 404 | Không có bản ghi |
| `POST /tasks` với `{"title":"abc"}` | 201 | DB insert thành công |
| `POST /tasks` với `{"title":""}` | 400 | API chặn input rỗng |
| `PATCH /tasks/1` với `{"done":true}` | 200 | DB update có transaction |
| `PATCH /tasks/1` với `{"done":"true"}` | 400 | String khác JSON boolean |
| `DELETE /tasks/999999` | 404 | Không có dữ liệu để xóa |
| `GET /health/ready` khi DB down | 503 | Readiness phát hiện dependency lỗi |
| `GET /health/live` khi DB down | 200 nếu API process còn | Liveness không lệ thuộc DB |

API có giới hạn 4 KiB cho JSON input và 100 task trả về ở endpoint list; với workload production cần pagination, limits, auth và request validation chuẩn hơn.

### 8.7. SQL injection: vì sao dùng parameter binding?

Đoạn đúng trong `app.py`:

```python
record = conn.execute(
    "SELECT id, title FROM public.tasks WHERE id = %s",
    (item_id,),
).fetchone()
```

Tham số `item_id` được driver bind như **giá trị**, không phải chuỗi SQL nối vào câu lệnh. Tương tự `title` khi insert cũng dùng `VALUES (%s)`.

**Không viết:**

```python
# PHẢN VÍ DỤ: đừng dùng input để xây chuỗi SQL.
query = "INSERT INTO public.tasks (title) VALUES ('" + title + "')"
```

Một input chứa dấu nháy có thể phá cú pháp hoặc thành SQL injection. Psycopg placeholder bảo vệ phần **values**; nếu xây động tên bảng/cột thì phải dùng cơ chế identifier quoting an toàn như `psycopg.sql.Identifier`, không nhét identifier qua value placeholder.

## 9. Kiểm chứng kết nối network bằng Docker CLI

### 9.1. Service DNS tên db hoạt động

API và DB ở cùng `app_net`. Gọi DNS resolver bên trong **API container**:

```bash
docker compose exec -T api python -c "import socket; print('db resolves to:', socket.gethostbyname('db'))"
```

Kết quả là một IP động trên Docker network, ví dụ `172.20.0.2`. **Không hardcode IP đó** trong app hoặc Compose file: IP có thể đổi sau recreate.

Kiểm tra khả năng mở TCP:

```bash
docker compose exec -T api python -c "import socket; s=socket.create_connection(('db',5432),timeout=3); print('db TCP reachable:', s.getpeername()); s.close()"
```

Lệnh chỉ kiểm tra TCP connection, **không** kiểm tra SQL authentication. Endpoint `/health/ready` và thử CRUD mới chứng minh API dùng PostgreSQL thật.

### 9.2. Xem Docker network được tạo

```bash
docker network ls --filter label=com.docker.compose.project=api-db-lab
```

Compose thường tạo `api-db-lab_app_net`. Xem metadata:

```bash
docker network inspect api-db-lab_app_net
```

Kiểm tra container IDs/names của `api` và `db` cùng tham gia network. Địa chỉ IP phụ thuộc Engine/driver, không phải cấu hình cố định.

Với project được chọn bằng `docker compose -p ten-khac`, tên network thực đổi theo project, nên hãy dùng kết quả `docker network ls` thay vì copy cứng `api-db-lab_app_net`.

### 9.3. Phân biệt service DNS và localhost

Từ **API container**:

```text
db:5432          -> PostgreSQL qua Docker network
127.0.0.1:5432   -> chính API container, thường KHÔNG có PostgreSQL
127.0.0.1:8000   -> HTTP server trong API container
```

Từ **Docker host local**:

```text
127.0.0.1:18080  -> published API port
127.0.0.1:5432   -> không được lab publish; nếu có server khác thì là dịch vụ khác
```

Từ **PostgreSQL container**:

```text
127.0.0.1:5432   -> PostgreSQL của chính container db
api:8000         -> HTTP server của service api trên cùng network
```

Đừng chẩn đoán “Compose network hỏng” khi thực tế code API đang dùng `DB_HOST=localhost`.

### 9.4. Vì sao DB không có ports mà API vẫn kết nối được?

`ports` chỉ publish cổng container tới một interface/cổng của **Docker host**. Hai service trên cùng Docker bridge network vẫn truy cập trực tiếp cổng **bên trong container** thông qua service DNS.

Việc không publish `5432` giúp giảm bề mặt truy cập từ host nhưng **không phải firewall hoàn chỉnh** cho container và người có quyền Engine. Với production, tiếp tục tách frontend/backend networks, DB roles, ACL/firewall, TLS và quyền hạ tầng.

## 10. Kiểm chứng named volume và dữ liệu bền vững

Đây là phần bắt buộc quan trọng nhất của bài.

### 10.1. Tạo một “dấu mốc” dữ liệu

Trước khi recreate, gửi POST tạo task mới:

```bash
curl -i -X POST http://127.0.0.1:18080/tasks \
  -H 'Content-Type: application/json' \
  --data '{"title":"PERSISTENCE-CHECK-DO-NOT-DELETE"}'
```

Ghi lại **ID thực tế** của task và xác nhận `GET /tasks` có tiêu đề `PERSISTENCE-CHECK-DO-NOT-DELETE`.

Bạn cũng có thể kiểm tra trực tiếp bằng SQL:

```bash
docker compose exec -T db \
  psql -U appuser -d appdb \
  -c "SELECT id, title, done FROM public.tasks ORDER BY id;"
```

`psql` trong container DB kết nối qua Unix socket nội bộ của official image lab; không cần mở host port `5432`. Trong hệ production, tài khoản DB app/backup phải được quản lý quyền tối thiểu, không dùng mô hình superuser demo.

### 10.2. Quan sát volume trước khi thay container

```bash
docker volume ls --filter label=com.docker.compose.project=api-db-lab
docker volume inspect api-db-lab_pg_data
```

Tên volume `api-db-lab_pg_data` là tên phổ biến khi top-level `name: api-db-lab`; nếu không thấy, đọc danh sách thực từ `volume ls`. Quan sát:

- `Name`, `Driver`, `Mountpoint` (phụ thuộc Engine/OS).
- Labels liên quan project/volume logical name.
- Volume tồn tại khi containers đang chạy.

**Không chỉnh sửa trực tiếp Mountpoint của volume** bằng filesystem host. PostgreSQL quản lý WAL và các tệp dữ liệu; copy/sửa chúng khi database đang chạy không phải cách backup nhất quán.

### 10.3. Recreate container nhưng giữ volume

Sau khi có dữ liệu mốc, chạy:

```bash
docker compose up -d --force-recreate --no-build
docker compose ps -a
```

Lệnh `--force-recreate` yêu cầu Compose thay container ngay cả khi cấu hình không đổi. Nó có thể làm gián đoạn API một khoảng; chỉ thực hiện trên lab.

Khi DB/API healthy trở lại:

```bash
curl -i http://127.0.0.1:18080/health/ready
curl -i http://127.0.0.1:18080/tasks
```

**Kết quả PASS:** task có title `PERSISTENCE-CHECK-DO-NOT-DELETE` vẫn tồn tại, dù container ID có thể đã thay đổi.

Vì sao?

- PostgreSQL data nằm trong named volume `pg_data`.
- Container mới mount lại volume đó.
- Init script không chạy lại, bởi data directory đã có cluster.
- API query DB qua service DNS, không phụ thuộc container IP cũ.

### 10.4. Down rồi up: container/network bị xóa, data vẫn còn

```bash
docker compose down
docker volume ls --filter label=com.docker.compose.project=api-db-lab
docker compose up -d --build
docker compose ps -a
```

Đợi services healthy, rồi:

```bash
curl -i http://127.0.0.1:18080/tasks
```

Task mốc vẫn phải còn. `docker compose down` xóa container và network của project, nhưng mặc định **giữ named volume**. Khi `up` lần sau, network được tạo lại và data volume được gắn lại.

### 10.5. Phân biệt các lệnh ảnh hưởng dữ liệu

| Thao tác | Container | Named volume PostgreSQL |
|---|---|---|
| `docker compose restart api` | Restart API container | Không xóa dữ liệu |
| `docker compose restart db` | Restart DB | Thường giữ volume/dữ liệu |
| `docker compose up -d --force-recreate` | Recreate các container | Giữ volume đã khai báo |
| `docker compose down` | Xóa container/network project | **Giữ** named volume |
| `docker compose down -v` | Xóa container/network và volume liên quan | **Có nguy cơ xóa toàn bộ DB data của lab** |
| `docker volume rm <volume>` | Xóa một volume cụ thể khi được phép | Có thể xóa dữ liệu không phục hồi nếu thiếu backup |
| `docker system prune --volumes` | Dọn các tài nguyên/volume theo phạm vi lệnh | Không dùng làm thao tác sửa lỗi ứng dụng |

**Không thực hiện `down -v` trong bài kiểm chứng persistence.** Nó là phép thử phá dữ liệu, không phải bước làm mới image API.

### 10.6. Nếu đổi project name thì có thấy cùng dữ liệu không?

Ví dụ chạy cùng `compose.yaml` nhưng chỉ định:

```bash
docker compose -p api-db-lab-copy up -d
```

Compose sẽ tạo project khác, thường có volume `api-db-lab-copy_pg_data`. Khi đó dữ liệu mới **không giống** `api-db-lab_pg_data`. Nếu muốn chạy đồng thời trên cùng Engine, bạn cũng phải thay host port vì cả hai cùng publish 18080.

Đừng tự kết luận “DB mất dữ liệu” khi thực ra bạn đang xem **named volume của project khác**. Kiểm tra `docker context show`, project name và `docker volume ls` trước khi đụng đến backup/restore.

## 11. Healthcheck, startup dependency và lỗi runtime

### 11.1. Bốn trạng thái khác nhau

| Trạng thái | Đo cái gì? | Cần hiểu |
|---|---|---|
| Container running | PID chính có đang sống? | Không chứng minh API phục vụ tốt |
| DB healthy | `pg_isready` thấy PostgreSQL nhận kết nối? | Không chứng minh SQL/schema/credential app |
| API liveness | `GET /health/live` trả 200? | Process HTTP còn trả lời |
| API readiness | `GET /health/ready` query PostgreSQL/bảng `tasks`? | API có thể đáp ứng workload cần DB |

Ví dụ API vẫn Running nhưng DB bị dừng: `/health/live` có thể 200 trong khi `/health/ready` trả 503. Đó là thiết kế có chủ đích, không phải hai endpoint mâu thuẫn.

### 11.2. Tạm dừng database để quan sát lỗi

**Chỉ trên project lab**, không trên DB production:

```bash
docker compose stop db
docker compose ps -a
```

Từ Docker host:

```bash
curl -i http://127.0.0.1:18080/health/live
curl -i http://127.0.0.1:18080/health/ready
curl -i http://127.0.0.1:18080/tasks
```

Dự kiến:

- Liveness API: 200, nếu Python process còn chạy.
- Readiness: 503 với JSON `{"error":"database_unavailable"}`.
- GET /tasks: 503; không có dữ liệu trả về từ cache giả hay filesystem.
- App logs có `database_request_failed` nhưng **không chứa password**.

Khởi động lại DB:

```bash
docker compose start db
docker compose ps -a
docker compose logs --tail=50 db api
```

Chờ PostgreSQL healthy rồi gọi lại `/health/ready` và `/tasks`. Vì API mở connection mới cho từng request, nó có thể phục hồi kết nối khi DB trở lại mà không cần recreate API.

**Không suy rằng Compose tự làm runtime retry.** Code API và cách xử lý connection hiện tại là lý do lab phục hồi được.

### 11.3. Healthcheck có làm container tự restart không?

Không mặc định. Khi healthcheck thất bại, Docker Engine đánh dấu `unhealthy` nếu đạt ngưỡng. Bản thân trạng thái unhealthy **không tự tạo một restart loop**, và `depends_on.condition: service_healthy` không liên tục kéo API restart khi DB trở thành unhealthy.

Nếu cần hành vi self-healing production, phải thiết kế restart/orchestrator/monitoring phù hợp và đảm bảo transaction, connection pool, idempotency, graceful shutdown.

### 11.4. Nếu database chưa có bảng nhưng pg_isready healthy?

Khi PostgreSQL port đã nhận connection, `pg_isready` có thể healthy ngay cả khi app schema bị thiếu trong một cluster cũ hoặc migration thất bại. API healthcheck `/health/ready` sẽ báo lỗi vì query `public.tasks` không chạy được.

Đừng tăng `start_period` hay `retries` để che bảng bị thiếu. Kiểm tra đã dùng đúng volume/project chưa; chạy schema migration theo quy trình, không xóa volume.

## 12. Logs và lệnh chẩn đoán có kiểm soát

### 12.1. Xem đúng service và đủ số dòng

```bash
docker compose ps -a
docker compose logs --tail=50 api
docker compose logs --tail=80 db
docker compose logs --since=10m --timestamps api db
```

Nếu có nhiều lỗi, thu hẹp theo service và thời gian, không đọc toàn bộ log ngay từ đầu. Các dòng log API chỉ chứa `event`/`error_type` nên không tự hiển thị SQL parameter hay secret.

### 12.2. Đọc health metadata thực

Bash/Zsh:

```bash
id="$(docker compose ps -q api)"
docker inspect "$id" --format '{{json .State.Health}}'
```

PowerShell:

```powershell
$id = docker compose ps -q api
if ($id) {
    docker inspect $id --format '{{json .State.Health}}'
}
```

Khi container không tồn tại/không được tạo, `id` rỗng; dùng `ps -a` và output `up` để điều tra, không chạy inspect với ID rỗng.

### 12.3. Kiểm tra PostgreSQL SQL trực tiếp

```bash
docker compose exec -T db \
  psql -U appuser -d appdb \
  -c "SELECT COUNT(*) AS total, COUNT(*) FILTER (WHERE done) AS completed FROM public.tasks;"
```

Nếu số bản ghi qua SQL không khớp API, kiểm tra ứng dụng đang dùng đúng `DB_HOST`, `DB_NAME`, network, project và database instance.

### 12.4. Phân biệt lỗi theo lớp

```mermaid
flowchart TD
    ERR["API request lỗi / DB không đọc được"]
    CTX["Kiểm tra Engine + project<br/>docker context show, ps -a"]
    MODEL{"Compose config hợp lệ?"}
    CONFIG["Fix YAML/build paths/secret source"]
    STATE{"db container healthy?"}
    DBLOG["DB logs / PGDATA / init / password"]
    DNS{"api resolve db?"}
    NET["Network attachments/DNS/service name"]
    AUTH{"API readiness query pass?"}
    APP["Credentials, schema, SQL, permissions"]
    VERIFY["CRUD + persistence recheck"]
    ERR --> CTX --> MODEL
    MODEL -->|"Không"| CONFIG --> VERIFY
    MODEL -->|"Có"| STATE
    STATE -->|"Không"| DBLOG --> VERIFY
    STATE -->|"Có"| DNS
    DNS -->|"Không"| NET --> VERIFY
    DNS -->|"Có"| AUTH
    AUTH -->|"Không"| APP --> VERIFY
    AUTH -->|"Có"| VERIFY
```

Sơ đồ phân biệt lỗi **mô hình Compose**, lỗi **startup**, lỗi **network/DNS**, lỗi **database**, lỗi **ứng dụng** và lỗi **dữ liệu bền vững**. Không chữa tất cả bằng `docker compose down -v`.

## 13. Quản lý database schema sau lần khởi tạo đầu

### 13.1. Vì sao không chỉnh 001_init.sql rồi restart?

Giả sử bạn thêm cột:

```sql
ALTER TABLE public.tasks
ADD COLUMN priority INTEGER NOT NULL DEFAULT 1;
```

vào file `001_init.sql` rồi chạy:

```bash
docker compose restart db
```

PostgreSQL **không** tự áp dụng lệnh mới vào cluster đã tồn tại trong `pg_data`. Init script thuộc giai đoạn **khởi tạo database trống**, khác migration schema trên database đang có dữ liệu.

### 13.2. Migration đúng hướng

Với một thay đổi sau bootstrap, quy trình khái niệm:

1. Backup và kiểm tra khả năng restore.
2. Viết SQL migration **có version** (ví dụ `002_add_priority.sql`) thay vì sửa lịch sử init đã chạy.
3. Kiểm tra compatibility với phiên bản app hiện tại; nếu cần áp dụng expand → deploy → contract.
4. Chạy migration **một lần** bằng job/pipeline có khóa và trạng thái version.
5. Kiểm tra schema, dữ liệu và API sau migration.
6. Không chạy migration trong entrypoint của từng replica API.
7. Có rollback/roll-forward/backup plan khi DDL không tương thích.

Ví dụ chỉ để minh họa cú pháp, **không chạy trên DB có dữ liệu thật mà chưa được phê duyệt**:

```sql
BEGIN;
ALTER TABLE public.tasks
ADD COLUMN IF NOT EXISTS priority INTEGER NOT NULL DEFAULT 1;
COMMIT;
```

`IF NOT EXISTS` chỉ tránh lỗi thêm trùng cột; **không thay thế** migration ledger, kiểm tra type/default/version. Nếu bạn thực hành câu lệnh trên lab, phải ghi nhận đây là thay đổi schema của dữ liệu persistent và cập nhật app/SQL tests theo mục đích.

### 13.3. Giữ dữ liệu khi nâng PostgreSQL major version

`postgres:17-alpine` và `postgres:18` có thể khác major version/data layout. Không đổi image tag thành major mới và gắn lại PGDATA cũ với kỳ vọng server tự nâng cấp cluster.

Cần quy trình PostgreSQL `pg_upgrade`, logical dump/restore hoặc công cụ nâng cấp được hỗ trợ, kèm backup và diễn tập. Named volume giúp **giữ bytes**, không tự đảm bảo **tương thích định dạng dữ liệu giữa các major versions**.

## 14. Bảo mật và hạn chế phạm vi lab

### 14.1. Những phần đang được bảo vệ trong lab

- API chỉ publish host loopback `127.0.0.1`.
- PostgreSQL không publish `5432` ra host.
- API và DB dùng service DNS của project bridge network.
- Password nằm trong file secret local, không hardcode trong image/`compose.yaml`.
- Init SQL bind mount read-only, API source nằm trong build context riêng.
- SQL value params dùng Psycopg placeholders, tránh injection qua title/ID.
- Không có `privileged: true`, `network_mode: host` hay bind mount Docker socket.
- Named volume được giữ qua `down`/recreate, tránh mất dữ liệu do lifecycle thường.

### 14.2. Những phần **chưa** đạt chuẩn production

| Thành phần | Lab đã có | Production thường cần thêm |
|---|---|---|
| HTTP API | HTTP server đơn giản và loopback port | Web server phù hợp, TLS, authn/authz, rate limit |
| Docker image | Python slim + pinned Psycopg version | Pin digest, scan, SBOM, provenance, base patches |
| Container user | Image default user | Non-root, capabilities tối thiểu, rootfs read-only nếu phù hợp |
| Database user | `POSTGRES_USER=appuser` cho demo | Tách bootstrap/superuser, migrator và app least-privilege roles |
| Secret | Local file-backed Compose secret | Secret manager/rotation/ACL/audit theo nền tảng |
| DB network | Không publish host port | Network segmentation, firewall, encryption/TLS nếu cần |
| Data | Một named volume local | Backup/PITR, restore drills, HA/replication, capacity |
| Health | pg_isready + SQL readiness | SLO/alerts, traffic gating, dependency failures có kiểm soát |
| Query handling | Connection mới/request | Pool, timeout budget, retry/idempotency, structured errors |
| HTTP requests | Giới hạn JSON đơn giản | Validation chuẩn, auditing và privacy controls |
| Build | `docker compose up --build` | CI image build/test/sign/publish rồi deploy pin digest |

**Đặc biệt:** trong official PostgreSQL image, role `POSTGRES_USER` được dùng để init và có quyền quản trị cluster cho demo. Không cho API production dùng role superuser chỉ vì code lab đã làm như vậy.

### 14.3. Không nhầm network isolation với database authorization

Docker network giúp định tuyến và giới hạn kết nối ở cấp mạng. Nó **không** thay thế password/roles, kiểm soát truy cập ứng dụng hoặc Docker daemon permissions.

Ngay cả khi không publish `5432`:

- Container khác được kết nối vào network vẫn có thể thử truy cập DB.
- Người có quyền Docker Engine có thể `exec`/inspect/mount.
- Tên service `db` không phải bí mật bảo mật.
- Một password bị lộ vẫn phải được rotate đúng quy trình.

### 14.4. Không lưu credential vào environment nếu có lựa chọn phù hợp

Có thể cấu hình `POSTGRES_PASSWORD` trực tiếp trong `environment` cho demo, nhưng giá trị environment thường nằm trong metadata container và có thể xuất hiện trong output `docker compose config`/inspect. File secret giúp hạn chế một số bề mặt lộ lọt, song **không thay** secret manager hay nguyên tắc quyền tối thiểu.

Với ứng dụng thật, nên phân loại rõ:

```text
DB_HOST, DB_PORT, DB_NAME          -> non-secret config
DB_USER                           -> internal identity/config
DB_PASSWORD_FILE                  -> file path, không phải password
/run/secrets/db_password          -> secret value, không log / không commit
```

## 15. Bài tập mở rộng có độ khó tăng dần

### 15.1. Mở rộng A — Test khác dev bằng project name và port riêng

Mục tiêu: chạy hai stack trên cùng Engine mà **không** dùng chung named volume.

Bạn có thể tạo thêm file `compose.test.yaml`:

```yaml
services:
  api:
    ports: !override
      - "127.0.0.1:18081:8000"
```

**Chú ý version:** cú pháp `!override` được Docker Compose hỗ trợ từ các phiên bản gần đây (**2.24.4+**). Nếu CLI không hỗ trợ tag này, dùng một phương án được phiên bản đó hỗ trợ như tách file base không có `ports` rồi khai báo ports trong từng override, hoặc dùng biến host port nội suy với giá trị khác.

Ví dụ phương án khác **không dùng `!override`** cho khả năng tương thích rộng hơn: sửa trong bản sao lab của bạn:

```yaml
ports:
  - "127.0.0.1:${API_HOST_PORT:-18080}:8000"
```

Sau đó đặt `API_HOST_PORT=18081` trong shell/`--env-file` khi chạy project thứ hai, đồng thời dùng `-p api-db-lab-test`. Nhớ kiểm tra cả port lẫn volume: `-p` tách resources Compose, nhưng host port **vẫn là tài nguyên chia sẻ**.

**Không thực hiện cả hai biến thể cùng lúc**. Đây là bài nâng cao về quản lý nhiều môi trường, không phải điều kiện bắt buộc của lab chính.

### 15.2. Mở rộng B — Thử HTTP request khi DB bị dừng

1. Gửi `GET /health/ready` khi DB healthy → 200.
2. `docker compose stop db`.
3. Xác minh `GET /health/live` còn 200 nhưng `/health/ready` → 503.
4. `docker compose start db`, đợi healthy.
5. Xác minh GET/POST hoạt động và dữ liệu cũ còn nguyên.

Giải thích vì sao `depends_on` không tự “giữ cho DB luôn healthy”.

### 15.3. Mở rộng C — Chứng minh host port và container port

Đổi host port API từ 18080 sang 18082 trong bản sao lab (không đổi container port 8000), áp dụng bằng `docker compose up -d` với recreate nếu cần.

So sánh:

- Từ host: `127.0.0.1:18082`.
- Từ API container: `127.0.0.1:8000`.
- Từ DB container: `api:8000` trên network.
- API → PostgreSQL vẫn dùng `db:5432`.

Không publish DB port chỉ để thử tính năng này.

### 15.4. Mở rộng D — Thêm service smoke test

Một service thử nghiệm có thể nằm trên cùng `app_net` và đợi API healthy trước khi kiểm tra HTTP:

```yaml
services:
  smoke:
    image: python:3.12-alpine
    profiles: ["test"]
    networks:
      - app_net
    depends_on:
      api:
        condition: service_healthy
    command:
      - python
      - -c
      - |
        import json
        import urllib.request
        with urllib.request.urlopen(
            "http://api:8000/health/ready", timeout=5
        ) as response:
            payload = json.load(response)
        assert payload["ready"] is True
        print("SMOKE PASS")
```

Đây là một **đoạn bổ sung cho `compose.yaml`**, không phải Compose file độc lập. Sau khi thêm service, bạn có thể chạy:

```bash
docker compose --profile test run --rm smoke
```

Lệnh `run --rm` xóa container smoke one-off khi xong; **không xóa named volume DB**. Trong CI, hãy kiểm tra **exit code** của lệnh và không coi log chứa chuỗi PASS là đủ nếu command đã fail.

### 15.5. Mở rộng E — Backup và restore vào nơi cô lập

Để hiểu dữ liệu bền vững hơn, hãy xuất **logical PostgreSQL dump** từ DB lab và thử restore vào một project/cluster mới. Đừng dùng `docker cp` của raw PGDATA khi DB đang ghi làm backup nhất quán.

Ví dụ chỉ tạo archive trong DB container:

```bash
docker compose exec -T db \
  pg_dump -U appuser -d appdb -Fc -f /tmp/appdb.dump
```

Để lưu file nhị phân lên host, có thể dùng `docker cp`, tránh redirect binary qua PowerShell text pipeline:

```bash
mkdir -p backups
id="$(docker compose ps -q db)"
docker cp "${id}:/tmp/appdb.dump" ./backups/appdb.dump
```

Đây **chưa phải** backup production: còn phải checksum, encryption, retention, off-host copy, globals/roles, extensions và **restore drill**. Không dùng bản dump để restore đè vào `api-db-lab` đang chứa dữ liệu cần giữ.

## 16. Troubleshooting bài thực hành

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra / sửa |
|---|---|---|
| `docker compose config` báo YAML lỗi | Sai indent/kiểu/field | `config --quiet`, xem đúng file YAML |
| `failed to read dockerfile` | Đặt sai `api/Dockerfile` hoặc context | Đứng ở root, kiểm tra `build.context: ./api` |
| `pip install` lỗi khi build | Mạng/registry/Python wheel | Xem build output, PyPI access, package/version/arch |
| `secrets/db_password.txt not found` | Quên tạo file hoặc sai working directory | Tạo demo secret, không đưa password vào YAML |
| `file is a directory` tại init.sql | Mount file source không tồn tại, bị tạo thành folder từ trước | Xác minh path/file; không xóa đường dẫn nếu chứa data cần giữ |
| PostgreSQL exit ngay lúc init | Secret trống, permission, old volume hoặc init SQL lỗi | `logs db`, kiểm tra source secret và PGDATA state |
| DB `healthy` nhưng API `unhealthy` | DB nhận TCP nhưng schema/credential app lỗi | `logs api`, `/health/ready`, kiểm tra bảng/role |
| API `connection refused` | DB dừng/chưa listen hoặc sai host | `ps -a`, `DB_HOST=db`, `pg_isready` |
| API `could not translate host name` | DNS/network khác nhau | `docker network inspect`, `networks`, service name |
| API dùng `localhost:5432` và lỗi | Localhost chỉ API container | Dùng hostname service `db` |
| Host curl 127.0.0.1:18080 lỗi | Sai Engine/port hoặc API chưa start | `context show`, `ps -a`, logs API |
| `port is already allocated` | Host port 18080 đã có process khác | Chọn host port khác cho lab, không đổi DB cổng 5432 |
| DB không publish 5432, nhưng API kết nối được | Đây là hành vi đúng | Network DNS + container port đủ |
| `POST /tasks` trả 400 | JSON/title invalid hoặc request body quá lớn | Sửa payload, HTTP Content-Type/body |
| `POST /tasks` trả 503 | DB lỗi, credential/schema/connect timeout | Xem `logs api db`, readiness |
| `GET /tasks` chỉ thấy hai seed rows | Chưa POST thành công hoặc dùng project/volume khác | Kiểm tra response 201, SQL và project name |
| Đổi init.sql nhưng bảng không đổi | Init script chỉ chạy trên data directory trống | Dùng migration riêng; không xóa volume |
| `up --force-recreate` mà dữ liệu vẫn còn | Named volume giữ dữ liệu | Đây là hành vi đúng và là mục tiêu bài |
| `down` xong data vẫn còn | Named volume không bị xóa | Đây là hành vi đúng |
| Đổi `-p` rồi thấy DB trống | Project mới có volume mới | `volume ls`, không xóa volume cũ |
| Đổi password file rồi API 503 | Password cluster chưa được rotate | Đổi role/password có kiểm soát, cập nhật client |
| `pg_isready` healthy nhưng SQL authentication lỗi | Probe không xác nhận credential app | Dùng SQL readiness ở API, kiểm tra role |
| Docker CLI là ARM nhưng image lỗi | Builder/Engine/manifest khác platform | `docker version`, image manifest, build context |
| API đã start nhưng healthcheck không chạy | Image thiếu Python hoặc health URL sai | Kiểm tra Dockerfile và `State.Health` |
| Dữ liệu mất sau cleanup | Đã chạy `down -v`/xóa volume hoặc dùng project khác | Kiểm tra backup và volume names; tránh lệnh hủy dữ liệu |
| File PGDATA không ghi được | Quyền volume, user, SELinux/rootless/platform | Xem DB logs/mount, không `chmod 777` toàn host |
| DB không khởi tạo bảng lần đầu | Script SQL lỗi hoặc data volume không trống | `logs db`, kiểm tra init directory và volume lifecycle |

### 16.1. Bộ lệnh điều tra nhanh

```bash
docker context show
docker compose version
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=80 --timestamps api db
docker network ls --filter label=com.docker.compose.project=api-db-lab
docker volume ls --filter label=com.docker.compose.project=api-db-lab
```

Cách làm ít rủi ro: **đọc trạng thái và bằng chứng trước**, sửa đúng tầng (build, network, credential, schema, volume), sau đó mới recreate service có kiểm soát. Không dùng `docker compose down -v`, `docker volume rm` hoặc prune để “tẩy lỗi” một cách vô điều kiện.

## 17. Biên bản thực hành và tiêu chí chấm

Sau lab, học viên nên điền một biên bản ngắn:

```text
Exercise: API + PostgreSQL + Compose network + named volume
Docker context/Engine: <đã xác minh>
Compose project name: api-db-lab
API image: api-db-lab-api:dev
DB image: postgres:17-alpine
Network (actual name): <docker network ls>
Named volume (actual name): <docker volume ls>
DB published host port: NONE

PRECHECK
docker compose config --quiet: PASS/FAIL
Dockerfile/API build: PASS/FAIL
db healthcheck: PASS/FAIL
api readiness query: PASS/FAIL

FUNCTIONAL
GET /tasks seeded records: PASS/FAIL
POST creates task: PASS/FAIL, returned ID: <id>
GET /tasks/<id>: PASS/FAIL
PATCH done true: PASS/FAIL
DELETE selected lab task: PASS/FAIL
Invalid JSON/title rejected: PASS/FAIL

NETWORK
API resolves hostname db: PASS/FAIL
API connects to db:5432: PASS/FAIL
DB not published on host: PASS/FAIL

PERSISTENCE
Marker task title: PERSISTENCE-CHECK-DO-NOT-DELETE
After force-recreate: PRESENT/MISSING
After down + up: PRESENT/MISSING
Named volume identity recorded: YES/NO

FAILURE TEST
After docker compose stop db:
  /health/live = <status actually observed>
  /health/ready = <status actually observed>
After docker compose start db:
  /health/ready = <status actually observed>
  Marker task = PRESENT/MISSING

CLEANUP
docker compose down (without -v): DONE/NOT DONE
Named volume retained: YES/NO
Data-delete command executed: NO
Known limitations: <điền>
```

Các nhãn PASS/FAIL và ID trong mẫu **phải được điền từ kết quả thực tế**, không copy trực tiếp thành báo cáo đã kiểm thử.

### 17.1. Rubric gợi ý

| Nhóm | Trọng số | Điều kiện đạt |
|---|---:|---|
| Compose model, Dockerfile và build | 20% | Valid YAML, 2 services, image/API start |
| Network/DNS/ports | 20% | `db:5432`, no DB host port, API loopback |
| Named volume và data persistence | 25% | Task marker còn sau recreate/down-up |
| API CRUD, SQL parameterization | 20% | GET/POST/PATCH/DELETE đúng, input 400 |
| Healthcheck, secrets, troubleshooting | 15% | DB healthy, readiness có SQL, không lộ password |

Tổng 100%. Trong bối cảnh học, phần **volume persistence** nặng hơn vì đó là tiêu chí phân biệt “có chạy demo” và “hiểu trạng thái dữ liệu của container”.

## 18. Checklist tự kiểm tra cuối bài

1. Đã đứng đúng thư mục có `compose.yaml`.
2. Đã xác minh Docker context/Engine test.
3. Đã tạo đúng `api/app.py`, `Dockerfile` và `requirements.txt`.
4. Đã tạo `db/init/001_init.sql` **trước lần init PostgreSQL đầu tiên**.
5. Đã tạo file secret demo, không commit.
6. `docker compose config --quiet` pass.
7. `docker compose up -d --build` tạo hai containers.
8. `docker compose ps` cho thấy DB và API healthy.
9. API được publish ở loopback host 18080, DB không có host port.
10. Cả hai services ở cùng `app_net`.
11. API dùng `DB_HOST=db` và cổng container 5432.
12. DNS `db` được resolve từ container API.
13. `/health/ready` thực hiện SQL query thành công.
14. POST tạo một bản ghi mới với ID từ PostgreSQL.
15. PATCH/DELETE thực sự thay đổi DB.
16. Invalid JSON/title/boolean bị từ chối với HTTP 400.
17. Query dùng placeholders `%s` chứ không nối input vào SQL.
18. Data directory được mount từ named volume `pg_data`.
19. Dữ liệu mốc còn sau `--force-recreate`.
20. Dữ liệu mốc còn sau `down` rồi `up`.
21. Biết rằng thay init.sql không tác động cluster đã tồn tại.
22. Phân biệt `/health/live` và `/health/ready` khi DB dừng.
23. Biết khi nào cần migration thay vì bootstrap init script.
24. Hiểu ranh giới bảo mật: network không thay DB auth/role.
25. Không sử dụng `down -v`/prune để giải quyết lỗi vận hành.
26. Đã ghi network/volume/project name và các phép thử vào biên bản.
27. Biết cách dọn container mà vẫn giữ dữ liệu.
28. Biết rằng production cần backup, non-root, app DB least privilege, TLS và CI/CD riêng.

## 19. Bài tập tự kiểm tra

### Câu 1 — Vì sao API kết nối bằng db?

API và PostgreSQL cùng tham gia `app_net`. Tại sao `DB_HOST=db` hợp lý hơn một địa chỉ IP như `172.20.0.2`?

**Đáp án:** Docker embedded DNS giải tên service `db` trên project network. IP có thể đổi khi container recreate, còn service name ổn định ở cấp mạng Compose.

### Câu 2 — localhost ở đâu?

Bên trong container API, kết nối `127.0.0.1:5432` có đến container PostgreSQL không?

**Đáp án:** Không. `127.0.0.1` là loopback của **container API**; cần dùng `db:5432` để tới service DB.

### Câu 3 — Có cần publish DB port?

Trong lab, PostgreSQL không có `ports`. API vẫn query được DB không?

**Đáp án:** Có, vì hai service cùng network. `ports` chỉ cần khi publish ra Docker host; container-to-container dùng cổng nội bộ.

### Câu 4 — EXPOSE 8000 có đủ không?

Dockerfile API có `EXPOSE 8000`. Từ host có truy cập ngay được `localhost:8000` không?

**Đáp án:** Không. `EXPOSE` chỉ khai báo metadata; Compose `ports` mới publish host port 18080 tới container port 8000.

### Câu 5 — named volume giữ gì?

Named volume `pg_data` được mount vào đâu và lưu gì?

**Đáp án:** Ở `/var/lib/postgresql/data` trong image PostgreSQL 17; nó lưu database cluster files/WAL và dữ liệu SQL do PostgreSQL quản lý.

### Câu 6 — Down có xóa DB không?

Bạn dùng `docker compose down` rồi `up -d` với cùng project name. Dữ liệu có còn không?

**Đáp án:** Thông thường còn, vì named volume không bị `down` mặc định xóa và được mount lại.

### Câu 7 — Vậy down -v?

Điều gì xảy ra nếu bạn chạy `docker compose down -v`?

**Đáp án:** Nó yêu cầu xóa named volumes liên quan đến project; có thể mất toàn bộ database nếu không có backup. Không dùng trong bài kiểm chứng persistence.

### Câu 8 — Recreate container có khác restart?

`docker compose up -d --force-recreate` thay container và đổi IP/ID. Vì sao API vẫn truy cập PostgreSQL và dữ liệu vẫn còn?

**Đáp án:** Service DNS vẫn dùng `db` theo network mới/cập nhật, và PostgreSQL mount lại named volume `pg_data` chứa cluster cũ.

### Câu 9 — Healthcheck DB có đủ để đảm bảo app sẵn sàng?

`pg_isready` trả 0. Có chứng minh role app login và bảng `tasks` tồn tại không?

**Đáp án:** Không. Nó đo server nhận kết nối; API `/health/ready` còn query bảng thực để xác minh tầng ứng dụng.

### Câu 10 — depends_on có tự reconnect không?

Khi DB bị stop sau startup, `depends_on: service_healthy` có tự reconnect connection cho API không?

**Đáp án:** Không. Ứng dụng cần logic connection/retry/timeout. Lab mở connection mới mỗi request và xử lý lỗi 503.

### Câu 11 — Sửa init.sql có tạo lại bảng không?

Bạn sửa `001_init.sql` rồi gọi `docker compose restart db`. PostgreSQL có tự chạy lại script đó không?

**Đáp án:** Không nếu cluster đã tồn tại trên volume. Sử dụng migration có version cho schema hiện hữu.

### Câu 12 — Vì sao SQL dùng %s?

POST nhận title từ JSON. Tại sao sử dụng `INSERT ... VALUES (%s)` với tuple tham số an toàn hơn nối title vào chuỗi SQL?

**Đáp án:** Driver bind title như giá trị SQL, không cho dấu nháy trong title trở thành cú pháp SQL injection.

### Câu 13 — Đổi mật khẩu file có đủ không?

Bạn thay nội dung `secrets/db_password.txt` trên host sau khi DB khởi tạo. Password của PostgreSQL có tự đổi không?

**Đáp án:** Không. `POSTGRES_PASSWORD_FILE` là input init/config cho image, không phải cơ chế tự chạy `ALTER ROLE`. Phải rotate credential theo quy trình DB và cập nhật clients.

### Câu 14 — Khác project, khác volume?

Bạn chạy cùng Compose model bằng `-p api-db-lab-copy` và thấy tasks chỉ có hai bản ghi seed. Có chắc project gốc mất dữ liệu không?

**Đáp án:** Không. Project mới có named volume riêng; cần kiểm tra volume/project/Engine gốc và không xóa tài nguyên cũ.

### Câu 15 — API unhealthy nhưng process còn sống?

Khi DB down, `/health/ready` trả 503, nhưng `/health/live` vẫn 200. Có phải code đang lỗi logic không?

**Đáp án:** Không. Liveness và readiness đo hai điều khác nhau; ứng dụng còn sống nhưng chưa đủ khả năng phục vụ request cần DB.

### Câu 16 — Dọn dữ liệu bằng xóa container?

Bạn muốn đổi phiên bản PostgreSQL 17 sang 18, thấy volume cũ không tương thích và đề nghị `down -v` để “sửa lỗi”. Có đúng không?

**Đáp án:** Không. Volume vẫn chứa dữ liệu quan trọng; cần backup và quy trình major upgrade/restore tương thích, không xóa dữ liệu.

### Câu 17 — Network app_net có bảo vệ toàn bộ database không?

DB không publish host port và nằm trong project network. Có thể bỏ password/roles và coi DB đã an toàn production không?

**Đáp án:** Không. Network chỉ là một lớp; cần xác thực DB, least privilege, firewall, encryption và kiểm soát Docker Engine.

### Câu 18 — Vì sao cần dùng -T với psql?

Lệnh `docker compose exec -T db psql ...` có ưu điểm gì khi dùng trong script/CI?

**Đáp án:** `-T` tắt pseudo-TTY, tránh hành vi interactive không phù hợp với pipeline và giúp kiểm soát output/exit code.

### Câu 19 — Không cần hardcode IP?

Nếu Docker thay container DB và IP đổi, điều gì giúp API vẫn tìm DB?

**Đáp án:** Embedded DNS của user-defined bridge network và service name `db`; ứng dụng cần reconnect/tạo connection mới khi connection cũ mất.

### Câu 20 — Điều kiện kết thúc bài?

Bạn có hai container `Up` và trang `/health/live` trả 200, nhưng chưa chạy POST và persistence test. Đã hoàn thành bài chưa?

**Đáp án:** Chưa. Phải chứng minh API thực hiện SQL CRUD và dữ liệu còn sau recreate/down-up; trạng thái container chỉ là một phần tiêu chí.

## 20. Kết thúc lab và dọn tài nguyên an toàn

Sau khi đã chụp bằng chứng và hoàn tất các phép thử:

```bash
docker compose ps -a
docker compose logs --tail=50 api db
docker compose down
```

Lệnh `down` dừng và xóa containers/network thuộc project nhưng **giữ named volume PostgreSQL**. Kiểm tra:

```bash
docker volume ls --filter label=com.docker.compose.project=api-db-lab
```

Nếu cần tiếp tục bài vào ngày sau, chạy `docker compose up -d --build` với cùng project/config/volume, dữ liệu sẽ được dùng lại.

**Không tự động dùng:**

```bash
# Lệnh phá dữ liệu có chủ đích; KHÔNG chạy để kết thúc lab này.
docker compose down -v
```

Khi thực sự cần xóa dữ liệu demo theo chính sách, phải xác minh **đúng Docker context, project, volume name/ID, backup/evidence cần giữ**, rồi mới dùng một quy trình xóa đã được phê duyệt. Với production, xóa volume có thể gây mất dữ liệu không thể phục hồi.

---

## Tài liệu tham khảo

- [Docker Docs — Compose quickstart và ví dụ healthcheck](https://docs.docker.com/compose/gettingstarted/)
- [Docker Docs — Compose file services](https://docs.docker.com/reference/compose-file/services/)
- [Docker Docs — Compose networking và DNS theo service name](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Compose networks: bridge và internal](https://docs.docker.com/reference/compose-file/networks/)
- [Docker Docs — Compose volumes](https://docs.docker.com/reference/compose-file/volumes/)
- [Docker Docs — Docker volumes và persistence](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — Control startup order with service_healthy](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Using secrets with Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — Docker Compose up / --wait](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — Docker Compose down / --volumes](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Docs — Compose config / --quiet](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Docs — PostgreSQL initialization and persistence](https://docs.docker.com/guides/postgresql/immediate-setup-and-data-persistence/)
- [PostgreSQL official Docker image — POSTGRES_PASSWORD_FILE và initdb scripts](https://github.com/docker-library/docs/blob/master/postgres/README.md)
- [PostgreSQL 17 Docs — Constraints](https://www.postgresql.org/docs/17/ddl-constraints.html)
- [PostgreSQL 17 Docs — Identity columns](https://www.postgresql.org/docs/17/ddl-identity-columns.html)
- [Psycopg 3 Docs — Connecting to PostgreSQL / transaction context](https://www.psycopg.org/psycopg3/docs/basic/usage.html)
- [Psycopg 3 Docs — Parameter binding và SQL injection safety](https://www.psycopg.org/psycopg3/docs/basic/params.html)
- [Psycopg 3 Docs — dict_row row factory](https://www.psycopg.org/psycopg3/docs/advanced/rows.html)

**Ghi nhớ:** một ứng dụng API và PostgreSQL chạy đúng trong Docker Compose phải có cả **đường kết nối** lẫn **nơi giữ trạng thái**. Dùng Compose network để API gọi `db:5432` qua service DNS; chỉ publish API port ra loopback host và **không cần publish PostgreSQL**. Dùng named volume `pg_data` cho data directory của PostgreSQL 17 để dữ liệu vẫn còn sau recreate/`down`. Cấu hình `depends_on.condition: service_healthy` giúp điều phối startup nhưng không thay SQL readiness và reconnect runtime. Secret file, parameterized SQL, healthcheck, CRUD tests, network inspection và persistence test giúp biến một cấu hình “Up” thành bài thực hành có bằng chứng. **Không dùng `down -v` để sửa lỗi hoặc kết thúc bài nếu muốn giữ dữ liệu bền vững.**
