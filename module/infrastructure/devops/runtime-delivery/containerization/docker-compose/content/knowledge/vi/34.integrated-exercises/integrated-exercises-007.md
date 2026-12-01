# Chạy hai project độc lập và chứng minh không trùng cổng hoặc dữ liệu

Trong chương **Thực hành tổng hợp** của module **DEVOPS_DOCKER_COMPOSE**, một kỹ năng rất quan trọng là sử dụng **cùng một mô hình Docker Compose** để chạy **hai môi trường độc lập trên cùng Docker host**. Chẳng hạn, một nhóm cần chạy hai bản thử nghiệm tích hợp cho hai nhánh mã nguồn hoặc một máy phát triển cần dựng hai bộ API + database cạnh nhau. Cả hai project đều có service tên `api` và `db`; cả hai dùng cùng image và khai báo network `backend`, volume `db_data`. Làm thế nào để chúng không giành host port, không ghi chung PostgreSQL data directory và không đọc nhầm dữ liệu của nhau?

Đây là bài thực hành tích hợp về **project name, service, network, named volume, port publishing, environment interpolation, secrets, healthcheck, dependency và vòng đời container**. Bài có một ứng dụng HTTP nhỏ dùng PostgreSQL, hai bộ release environment riêng và một chuỗi thử nghiệm có thể quan sát bằng Docker CLI, HTTP và SQL.

**Kết quả cần chứng minh, không chỉ tuyên bố:**

1. Hai Compose projects tồn tại **đồng thời** với service `api`/`db` của riêng mỗi project.
2. API thứ nhất chỉ publish `127.0.0.1:18081`, API thứ hai chỉ publish `127.0.0.1:18082`; PostgreSQL không publish host port. Hai project **không tranh cùng tổ hợp host IP + port + protocol**.
3. Hai project tạo **named volumes khác nhau** cho `db_data`, **networks khác nhau** cho `backend` và containers có nhãn project đúng.
4. Cùng khóa nghiệp vụ `shared-check` được ghi với **hai giá trị khác nhau**: `blue-owned` ở project Blue, `green-owned` ở project Green. HTTP **và** SQL trực tiếp phải xác nhận mỗi project đọc lại **chính giá trị của mình**.
5. Dừng hoặc recreate API của một project không làm project còn lại ngừng hoạt động; `down` của một project không xóa data volume của project đó theo mặc định.
6. Các secret source files riêng được dùng qua Compose file-backed secrets; không đưa database password vào environment hay HTTP response.
7. Một trường hợp cấu hình sai (hai project chọn cùng host port hoặc trỏ cùng named volume) được nhận diện **trước khi thao tác gây hại**.

> **Phân biệt ba khái niệm:** hai project độc lập về **tên tài nguyên và vòng đời Compose** không đồng nghĩa hai host hoàn toàn cách ly về bảo mật. Chúng vẫn chia sẻ Docker Engine, filesystem, kernel, image cache và người có quyền quản trị host. Bài chứng minh **không trùng cổng hoặc dữ liệu theo cấu hình lab**, không tuyên bố đó là ranh giới bảo mật chống người dùng có quyền Docker.

## 1. Mục tiêu, tiêu chí chấm và bản đồ hệ thống

### 1.1. Bối cảnh tình huống

Một nhóm phát triển muốn chạy hai integration-test environments cạnh nhau:

- **Blue:** bộ API/DB phục vụ nhánh thử nghiệm A; truy cập từ host qua `http://127.0.0.1:18081`.
- **Green:** bộ API/DB phục vụ nhánh thử nghiệm B; truy cập từ host qua `http://127.0.0.1:18082`.
- Cả hai dùng **cùng một `compose.yaml` và cùng API image** để loại bỏ khác biệt cấu hình không cần thiết.
- Mỗi project có **project name**, environment file và PostgreSQL volume riêng; các service **bên trong project** vẫn dùng tên `db:5432`.
- Mật khẩu DB của Blue và Green **khác nhau**; file secret source của mỗi project là một file riêng trên host.

### 1.2. Sơ đồ kiến trúc

~~~mermaid
flowchart TB
    HOST["Docker host / Docker Desktop VM"]
    USER["Host client / curl"]
    BLUEPORT["127.0.0.1:18081"]
    GREENPORT["127.0.0.1:18082"]
    subgraph BLUE["Project: labblue"]
        APIB["api:8000"]
        DBB[("db:5432<br/>labblue_db_data")]
        NETB["labblue_backend"]
        APIB -->|"DB_HOST=db"| NETB
        NETB --> DBB
    end
    subgraph GREEN["Project: labgreen"]
        APIG["api:8000"]
        DBG[("db:5432<br/>labgreen_db_data")]
        NETG["labgreen_backend"]
        APIG -->|"DB_HOST=db"| NETG
        NETG --> DBG
    end
    USER --> BLUEPORT --> APIB
    USER --> GREENPORT --> APIG
    HOST --- BLUE
    HOST --- GREEN
~~~

Trên **hai user-defined networks khác nhau**, tên service `db` được phân giải trong phạm vi network mà container tham gia. `labblue` có service tên `db` và `labgreen` cũng có service tên `db`, nhưng API Blue chỉ gắn vào `labblue_backend`, còn API Green chỉ gắn vào `labgreen_backend`. Không cần đổi `DB_HOST` thành `labblue-db-1` hay pin IP container; Compose DNS theo service name là cách dễ bảo trì hơn.

### 1.3. Tiêu chí PASS/FAIL có thể kiểm chứng

| Kiểm tra | Điều kiện PASS | Dấu hiệu FAIL |
| --- | --- | --- |
| Project identity | `labblue` và `labgreen` cùng xuất hiện trong `docker compose ls`/labels | Hai lần `up` đều tác động cùng project do quên `-p`. |
| API host ports | Blue 18081, Green 18082, cùng host IP 127.0.0.1 | Cùng bind 18081 hoặc một API vô tình publish ra 0.0.0.0. |
| DB ports | Không có host binding cho `db:5432` | Compose `ports: ["5432:5432"]` trên cả hai DB. |
| Named volumes | `labblue_db_data` khác `labgreen_db_data` | Hai DB dùng cùng volume name, bind path hoặc external volume. |
| Networks | `labblue_backend` khác `labgreen_backend` | Dùng shared network không mong muốn; API gắn cả hai. |
| Credentials | Hai file secret source riêng, không log plaintext | Hai project vô tình sử dụng cùng file/secret không dự kiến. |
| Data Blue | `shared-check → blue-owned` qua HTTP và SQL | Blue trả `green-owned` hoặc khóa không tồn tại. |
| Data Green | `shared-check → green-owned` qua HTTP và SQL | Green trả `blue-owned` hoặc dùng chung DB. |
| Lifecycle | Stop Blue API, Green vẫn trả HTTP 200; re-up Blue dữ liệu còn | Stop/cleanup Blue làm Green lỗi hoặc mất data. |
| Destructive safety | Không dùng `down --volumes` trên project có dữ liệu cần giữ | Xóa nhầm PostgreSQL volume do nhầm project. |

**Chỉ thấy bốn container đang chạy không đủ để PASS.** Hai container API có thể cùng trả HTTP 200 nhưng vẫn trỏ một database chung, hoặc DB volumes khác nhau nhưng cả hai API đều bind một public address ngoài yêu cầu. Cần bằng chứng cho **từng thuộc tính**.

## 2. Compose project name là cơ sở của tính độc lập

Docker Compose gộp các service và resources của một deployment thành một **project**. Có thể chỉ định project bằng cờ `-p` của CLI hoặc các nguồn tên khác theo quy tắc ưu tiên Compose.

Trong bài này, dùng **cờ `-p` ở mọi lệnh** để không phụ thuộc thư mục làm việc:

~~~bash
docker compose -p labblue --env-file env/blue.env config
docker compose -p labgreen --env-file env/green.env config
~~~

### Cùng service key, hai container khác nhau

Cả hai file mô hình đều khai báo:

~~~yaml
services:
  api:
    # ...
  db:
    # ...
~~~

Nhưng `labblue` và `labgreen` sẽ có **resource identities khác nhau**. Tên container do Compose sinh có thể theo mẫu `labblue-api-1`, `labgreen-api-1` và tương tự cho DB; hình thức cụ thể phụ thuộc CLI/runtime, vì vậy **dùng labels và `docker compose ps` thay vì tự đoán tên**.

### Khi nào namespacing tự động bị vô hiệu?

Các trường sau cần được review đặc biệt:

| Cấu hình | Tác động đến hai project |
| --- | --- |
| `volumes: db_data: {}` | Mỗi project có named volume riêng, thường `labblue_db_data` và `labgreen_db_data`. |
| `networks: backend: {}` | Mỗi project có user-defined network riêng. |
| `container_name: app_fixed` | Cả hai cố lấy cùng tên global, dẫn tới xung đột; còn cản trở scaling. |
| `volumes.db_data.name: shared_pgdata` | Tên volume explicit **không được prefix theo project**; có thể dùng chung dữ liệu ngoài ý muốn. |
| `volumes.db_data.external: true` | Hai project có thể cố dùng một volume external chung. |
| `networks.backend.name: shared_backend` | Cả hai có thể cùng nối một network global, làm thay đổi phạm vi giao tiếp. |
| `./dbdata:/var/lib/postgresql/data` | Nếu dùng **cùng thư mục host** cho cả hai DB, tên project khác không ngăn cùng ghi dữ liệu. |
| `ports: ["127.0.0.1:18081:8000"]` cho cả hai | Project name không thay host port: **tranh cùng socket**. |
| `network_mode: host` | Bỏ cơ chế network namespace/host publishing kiểu bridge thường dùng; không phù hợp lab. |

Vì vậy, độc lập dựa trên **cả project name lẫn thiết kế tài nguyên**. Không có một phép màu khiến `-p` tự giải quyết mọi cổng, bind mount hoặc external resource trùng nhau.

### Không đặt `name:` cố định trong Compose file lab

Nếu `compose.yaml` có `name: shared-lab` nhưng ta luôn dùng `-p labblue`/`-p labgreen`, `-p` thường ưu tiên hơn top-level `name`. Dù vậy, để giảm nhầm lẫn, **lab cố ý không khai báo top-level `name`**, và luôn dùng `-p`. Không dùng hai lệnh `docker compose up` trần trong cùng thư mục vì chúng có thể tác động cùng project mặc định.

## 3. Host ports: tại sao hai API cần hai số khác nhau?

Container API Blue và Green **đều có thể nghe port 8000 ở bên trong** vì mỗi container có network namespace riêng. PostgreSQL Blue và Green cũng đều có thể nghe port 5432 bên trong hai container khác nhau.

Chỉ khi **publish ra host**, Docker Engine mới phải cấp một host IP/port/protocol có thể dùng được. Lab chọn:

~~~text
Project labblue:
  host 127.0.0.1:18081 → api container port 8000
  host (không publish) → db container port 5432

Project labgreen:
  host 127.0.0.1:18082 → api container port 8000
  host (không publish) → db container port 5432
~~~

**Không cần đổi port nội bộ thành 8001/8002**. Điều này quan trọng khi tái sử dụng cùng Dockerfile/image/config: ứng dụng chỉ cần listen `0.0.0.0:8000` trong container, còn host mapping được nội suy theo từng project.

### Vì sao bind `127.0.0.1`?

- Giới hạn phạm vi tiếp cận của endpoint demo trên loopback host (theo hành vi/nền tảng Docker phù hợp).
- Tránh vô tình mở một API **chưa có authentication/TLS** cho toàn bộ mạng LAN.
- Phù hợp integration tests chạy trên cùng Docker host.

Không coi loopback là kiểm soát bảo mật tuyệt đối, nhất là khi dùng remote Docker Engine, phiên bản Docker Desktop/Engine hoặc networking đặc thù. Nếu cần người dùng từ máy khác truy cập, phải thiết kế reverse proxy, TLS, firewall và authentication theo policy.

### Port khác nhau vẫn có thể bị xung đột

Nếu một tiến trình hoặc container **khác project** đã bind `127.0.0.1:18082`, Green vẫn không publish được cổng đó. Hai project không có đặc quyền được cấp một host port “dành riêng” chỉ vì tên khác. Kiểm tra trên Engine đích và chọn cổng rảnh theo quy trình; không tự stop/xóa container của người khác để giải phóng cổng.

## 4. Cấu trúc bài lab

Chúng ta sẽ tạo bộ file sau **trong ví dụ học tập**:

~~~text
compose-two-projects-lab/
├── compose.yaml
├── api/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app.py
├── db/
│   └── init/
│       └── 001-schema.sql
├── env/
│   ├── blue.env
│   └── green.env
└── secrets/
    ├── blue_db_password.txt
    └── green_db_password.txt
~~~

Yêu cầu:

- Docker Engine hoặc Docker Desktop chạy Linux containers.
- Docker Compose CLI v2 với khả năng sử dụng `--env-file`, `-p` và healthcheck dependencies.
- Image `python:3.12-slim` và `postgres:16-alpine` có thể pull hoặc đã có sẵn.
- Python + package `psycopg[binary]` được cài vào image API bằng Dockerfile.
- Một Docker Engine có quyền tạo container, network, named volume và publish hai host ports.
- Lệnh ví dụ dùng shell POSIX; trên PowerShell cần điều chỉnh cú pháp shell, nhưng `docker compose` và HTTP logic giữ nguyên.

Tất cả thao tác phải chạy từ **thư mục gốc** chứa `compose.yaml`. Nếu dùng remote Engine, cần xác nhận host port thật nằm ở **máy có Docker daemon** chứ không mặc định trên laptop điều khiển, và các bind-mounted source/secret files được Engine/Compose xử lý trong bối cảnh đúng.

### 4.1. Tạo hai file secret source khác nhau

Tạo hai file **một dòng, không rỗng**, với **hai mật khẩu lab khác nhau**:

~~~text
secrets/blue_db_password.txt
secrets/green_db_password.txt
~~~

Dùng công cụ an toàn hoặc secret manager để sinh password, không tái sử dụng thông tin thật. Không đưa password vào command history, chat, source code, image layers hay log. Thêm `secrets/` vào `.gitignore` của repository nếu cần.

**Trong lab**, API và DB cùng được cấp file-backed secret `db_password` của **chính project đó**. Cùng target `/run/secrets/db_password` nhưng file nguồn khác nhau là hoàn toàn hợp lệ. Đây **không phải security isolation cấp host**: hai files vẫn nằm trên cùng filesystem và người có quyền quản trị Docker/host có thể tiếp cận.

Lưu ý file-backed Compose secrets có các giới hạn quyền UID/GID/mode trên một số nền tảng vì được triển khai bằng bind mount. Để lab đơn giản và không yêu cầu thay quyền secret thành world-readable, Python API mẫu chạy bằng user mặc định của image; **production cần thiết kế non-root, secret delivery/permissions và role DB quyền tối thiểu riêng**. Không áp dụng `chmod 777` lên secret để “sửa nhanh” lỗi quyền truy cập.

### 4.2. Hai file env dùng để nội suy Compose

`env/blue.env`:

~~~dotenv
HOST_PORT=18081
PROJECT_LABEL=blue
SECRET_SOURCE=./secrets/blue_db_password.txt
~~~

`env/green.env`:

~~~dotenv
HOST_PORT=18082
PROJECT_LABEL=green
SECRET_SOURCE=./secrets/green_db_password.txt
~~~

Ba biến có vai trò khác nhau:

| Biến | Dùng ở đâu? | Tác dụng |
| --- | --- | --- |
| `HOST_PORT` | `services.api.ports` | Chọn cổng host khác nhau cho API. |
| `PROJECT_LABEL` | `services.api.environment` | Trả nhãn demo an toàn để nhận biết request đi vào API nào. |
| `SECRET_SOURCE` | `secrets.db_password.file` | Chọn file secret source **riêng** cho từng project. |

Các file `--env-file` là **nguồn nội suy Compose**, không tự động cấp mọi biến vào mọi container. `HOST_PORT` và `SECRET_SOURCE` không cần xuất hiện ở `os.environ` của API. Chỉ `PROJECT_LABEL` được đưa vào API qua `environment` và các biến kết nối DB cũng được khai báo riêng.

**Lưu ý precedence:** biến đã đặt ở shell có thể ghi đè nội dung file `--env-file`. Nếu shell đang có `HOST_PORT=18081`, việc chạy `--env-file env/green.env` chưa chắc chọn 18082. Vì thế phải kiểm tra **cấu hình hiệu lực** ở cả Blue và Green trước `up`.

## 5. Database schema: cùng cấu trúc nhưng dữ liệu phải độc lập

`db/init/001-schema.sql`:

~~~sql
CREATE TABLE IF NOT EXISTS records (
    record_key text PRIMARY KEY,
    value text NOT NULL CHECK (length(value) BETWEEN 1 AND 120),
    created_at timestamptz NOT NULL DEFAULT now()
);
~~~

Bảng cố ý đơn giản:

- `record_key` là khóa nghiệp vụ. Cả hai project sẽ ghi **cùng `record_key=shared-check`**.
- `value` là chuỗi ngắn phải đọc lại đúng theo project.
- Khóa chính bảo vệ khỏi tạo **hai record trùng key trong cùng database**.
- Constraint kiểm tra length tránh dữ liệu rỗng và quá dài (trên môi trường PostgreSQL tương ứng).
- Không có bảng hay volume nào chứa dữ liệu dùng chung theo cấu hình lab.

**Quan trọng:** official PostgreSQL image chỉ chạy scripts trong `/docker-entrypoint-initdb.d` khi thư mục PGDATA **chưa khởi tạo**. Khi Blue đã có named volume, sửa SQL file rồi `docker compose restart db` sẽ **không tự chạy schema migration**. Muốn thay schema thật, phải dùng migration có version/backup; không dùng `down --volumes` như phương pháp nâng cấp.

### Named volume giúp giữ state qua recreate

Với Compose top-level:

~~~yaml
volumes:
  db_data: {}
~~~

project `labblue` sẽ có volume riêng (thường `labblue_db_data`); `labgreen` có volume riêng (`labgreen_db_data`). Cả hai mount tới cùng **container path** `/var/lib/postgresql/data`, nhưng đó là **hai volumes khác nhau** nên không trùng filesystem state.

Named volume vẫn tồn tại khi dùng `docker compose down` theo mặc định. Nếu xóa volume bằng `down --volumes` hoặc lệnh tương đương thì dữ liệu PostgreSQL trong volume có thể mất không thể tự phục hồi; cần backup và xác minh chính xác project trước thao tác phá hủy.

## 6. API image: một image chạy cho cả hai project

`api/requirements.txt`:

~~~text
psycopg[binary]==3.2.3
~~~

`api/Dockerfile`:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY app.py /app/app.py

EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
~~~

Hai project dùng **chung image `compose-two-projects-api:1.0`**, nhưng mỗi container nhận `PROJECT_LABEL` và file secret khác nhau qua Compose. Image không bake database password hoặc host port vào artifact.

**Vì sao không build riêng một image cho Blue và Green?** Mục đích bài là chứng minh **cùng artifact, khác project context → các tài nguyên độc lập**. Sự khác biệt nên nằm ở `-p`, môi trường và secret/volume, không phụ thuộc hai codebase hay hai image khác nhau.

Trong lab, Dockerfile chạy process theo user mặc định của base image để tránh khác biệt file-backed secret permissions giữa các Engine. Trong production, cần **non-root user**, thư mục ghi phù hợp, secret source ownership/mode được thiết kế đúng và hardening bổ sung. Đây là mẫu thực hành Compose, không phải Dockerfile chuẩn vận hành bảo mật hoàn chỉnh.

### 6.1. Python HTTP API với PostgreSQL

Nội dung `api/app.py`:

~~~python
import json
import os
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

import psycopg
from psycopg.errors import UniqueViolation
from psycopg.rows import dict_row


DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))
DB_NAME = os.environ.get("DB_NAME", "appdb")
DB_USER = os.environ.get("DB_USER", "demo")
PASSWORD_FILE = os.environ.get(
    "DB_PASSWORD_FILE", "/run/secrets/db_password"
)
PROJECT_LABEL = os.environ.get("PROJECT_LABEL", "unknown")
KEY_PATTERN = re.compile(r"[A-Za-z0-9_-]{1,64}")


def connect_db():
    # Đọc từ file secret mỗi lần kết nối; không in credential.
    password = Path(PASSWORD_FILE).read_text(
        encoding="utf-8"
    ).strip()
    return psycopg.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=password,
        connect_timeout=3,
        row_factory=dict_row,
    )


def record_public(row):
    return {
        "record_key": row["record_key"],
        "value": row["value"],
    }


def count_records():
    with connect_db() as conn:
        row = conn.execute(
            "SELECT count(*) AS total FROM records"
        ).fetchone()
    return row["total"]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format_string, *args):
        # Tránh log raw URL, header, body và secret.
        pass

    def send_json(self, status, data):
        payload = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def read_json_body(self):
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise ValueError("invalid Content-Length") from exc
        if not 0 < length <= 1024:
            raise ValueError("body must be 1..1024 bytes")
        try:
            obj = json.loads(
                self.rfile.read(length).decode("utf-8")
            )
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("invalid JSON") from exc
        if not isinstance(obj, dict):
            raise ValueError("expected JSON object")
        return obj

    def do_GET(self):
        path = urlsplit(self.path).path
        try:
            if path == "/health":
                # Kiểm tra SQL/table tồn tại, không chỉ DB TCP port.
                total = count_records()
                self.send_json(
                    200,
                    {"status": "ok", "project": PROJECT_LABEL,
                     "db_readable": True, "record_count": total},
                )
                return

            if path == "/info":
                self.send_json(
                    200,
                    {"project": PROJECT_LABEL,
                     "service": "api",
                     "db_host": DB_HOST,
                     "record_count": count_records()},
                )
                return

            prefix = "/records/"
            if path.startswith(prefix):
                key = unquote(path[len(prefix):])
                if not KEY_PATTERN.fullmatch(key):
                    self.send_json(400, {"error": "invalid_key"})
                    return
                with connect_db() as conn:
                    row = conn.execute(
                        "SELECT record_key, value FROM records "
                        "WHERE record_key = %s",
                        (key,),
                    ).fetchone()
                if row is None:
                    self.send_json(404, {"error": "not_found"})
                else:
                    self.send_json(
                        200, {"project": PROJECT_LABEL,
                              **record_public(row)}
                    )
                return

            self.send_json(404, {"error": "route_not_found"})
        except (psycopg.Error, OSError, RuntimeError):
            self.send_json(503, {"error": "database_unavailable"})

    def do_POST(self):
        if urlsplit(self.path).path != "/records":
            self.send_json(404, {"error": "route_not_found"})
            return
        try:
            obj = self.read_json_body()
            key = obj.get("record_key")
            value = obj.get("value")
            if not isinstance(key, str) or not KEY_PATTERN.fullmatch(key):
                raise ValueError("invalid record_key")
            if (
                not isinstance(value, str)
                or not 1 <= len(value) <= 120
            ):
                raise ValueError("value must be 1..120 characters")

            with connect_db() as conn:
                row = conn.execute(
                    "INSERT INTO records (record_key, value) "
                    "VALUES (%s, %s) RETURNING record_key, value",
                    (key, value),
                ).fetchone()
            self.send_json(
                201, {"project": PROJECT_LABEL, **record_public(row)}
            )
        except ValueError as exc:
            self.send_json(400, {"error": str(exc)})
        except UniqueViolation:
            self.send_json(409, {"error": "record_key_exists"})
        except (psycopg.Error, OSError, RuntimeError):
            # Không trả raw DB error hoặc DSN/credential ra client.
            print("Database operation failed", file=sys.stderr,
                  flush=True)
            self.send_json(503, {"error": "database_unavailable"})


if __name__ == "__main__":
    print("API started for project=" + PROJECT_LABEL, flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

### 6.2. Tại sao ví dụ có thể chứng minh tách dữ liệu?

**Chỉ có một code path ghi/đọc PostgreSQL**: `POST /records` tạo record trong DB mà API kết nối qua `DB_HOST=db`, `GET /records/<key>` đọc record theo khóa ấy. Hai API dùng cùng source/image nhưng được gắn vào **hai networks khác nhau** và nhận password file riêng. Nếu ghi cùng `record_key` với hai `value` khác nhau rồi đọc lại qua cả HTTP và SQL của từng DB, ta có bằng chứng thực nghiệm mạnh rằng chúng không chia sẻ cùng bảng/volume dữ liệu ở thời điểm kiểm thử.

**`PROJECT_LABEL` không phải bằng chứng độc lập tự thân.** Một app Blue bị cấu hình sai để đọc Green DB vẫn có thể trả nhãn `blue`. Vì vậy bài kiểm tra không dừng ở `/info.project`, mà phải đối chiếu **giá trị record, SQL trực tiếp và mount volume/labels**.

**Hạn chế security:** API demo không có user authentication, rate limiting, TLS, authorization hay log/tracing đầy đủ. Chỉ chạy ở loopback host trong lab, không công bố ra Internet. Role PostgreSQL `demo` của official image có quyền quản trị cluster trong bài học để giảm cấu hình; production cần database admin role tách khỏi app role ít quyền.

## 7. Compose YAML hoàn chỉnh: cùng file nhưng tài nguyên tự tách theo project

Nội dung `compose.yaml`:

~~~yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: "demo"
      POSTGRES_DB: "appdb"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
      - ./db/init/001-schema.sql:/docker-entrypoint-initdb.d/001-schema.sql:ro
    networks:
      - backend
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -p 5432 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s
    stop_grace_period: 20s

  api:
    image: compose-two-projects-api:1.0
    build:
      context: ./api
    init: true
    environment:
      PROJECT_LABEL: "${PROJECT_LABEL:?set PROJECT_LABEL}"
      DB_HOST: "db"
      DB_PORT: "5432"
      DB_NAME: "appdb"
      DB_USER: "demo"
      DB_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    ports:
      - "127.0.0.1:${HOST_PORT:?set HOST_PORT}:8000"
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"
      interval: 5s
      timeout: 4s
      retries: 12
      start_period: 5s
    stop_grace_period: 15s

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: "${SECRET_SOURCE:?set SECRET_SOURCE}"
~~~

**Một vài quyết định quan trọng:**

- **Không có `name:` top-level và không có `container_name:`.** Lệnh `-p` quyết định project và Compose sinh tên container theo project.
- **Không có `name:` hoặc `external: true` trên `backend` và `db_data`**. Do đó Compose quản lý resource identities riêng theo project.
- **Chỉ API có `ports`**, host IP là loopback và host port được nội suy theo env file. Container port API ở cả hai project đều là **8000**.
- DB **không có `ports`**; các API kết nối DB qua Docker DNS `db`, port 5432 nội bộ.
- `db_password` có cùng tên logic và target trong container, nhưng `SECRET_SOURCE` trỏ tới file khác nhau cho Blue/Green. PostgreSQL dùng `POSTGRES_PASSWORD_FILE`, Python API tự đọc `DB_PASSWORD_FILE`.
- `db_data` là named volume bền vững, tách theo project. Source SQL bind read-only **cố ý dùng chung** vì đó là **mã schema**, không phải data đang ghi.
- `depends_on.condition: service_healthy` hỗ trợ thứ tự startup, nhưng không tự bảo đảm DB sẵn sàng mãi mãi. Healthcheck API có truy vấn SQL để xác minh schema hiện tại đọc được.
- `init: true` giúp quản lý tín hiệu/process con cơ bản; API single process vẫn cần kiểm thử graceful shutdown nếu dùng thực tế.
- `build:` phục vụ lần build ban đầu; khi chạy hai project, ta dùng `--no-build` để **không vô tình rebuild cùng image tag theo môi trường khác**.

### 7.1. Vì sao file YAML không tự tạo data chung?

Hai project sẽ có **container network namespaces** và named volumes riêng dù cùng key `db_data`. Sự tách biệt đến từ cách Compose tạo resource names và labels theo project, **không phải do tên bảng `records` khác nhau**. Bảng có thể có đúng cùng schema và record_key ở mỗi DB.

Cần tránh sửa:

~~~yaml
volumes:
  db_data:
    name: shared_database_data
~~~

hoặc:

~~~yaml
volumes:
  db_data:
    external: true
    name: one_global_volume
~~~

vì lúc ấy **tên volume không còn phụ thuộc project như mong đợi**. Hai PostgreSQL processes cùng ghi một PGDATA directory có thể gây lỗi khóa/khởi động và nguy cơ hỏng dữ liệu. **Không chạy các anti-pattern này trên host thật để “thử tách dữ liệu”.** Chỉ đọc cấu hình rồi phân tích hậu quả.

### 7.2. Healthcheck không phải kiểm tra cách ly

`pg_isready` xác minh PostgreSQL nhận kết nối ở mức readiness, không xác thực thành công bằng password như một ứng dụng thật. API `/health` thực hiện câu SQL `SELECT count(*) FROM records`, tốt hơn kiểm tra TCP đơn thuần, nhưng **vẫn không chứng minh DB thuộc đúng project**. Cần kiểm tra mounts, network/project labels và dữ liệu sentinel riêng.

## 8. Preflight: kiểm tra hai mô hình trước khi tạo bất kỳ container nào

**Đây là bước bắt buộc.** Nếu cấu hình Green vô tình chọn `HOST_PORT=18081`, đừng khởi động nó rồi đợi Docker báo port conflict. Nếu `db_data` vô tình được khai báo `external`, cần phát hiện trước khi tạo PostgreSQL container.

### 8.1. Kiểm tra file và Docker Compose version

Trong thư mục gốc lab, ở shell POSIX:

~~~bash
test -f compose.yaml
test -f api/Dockerfile
test -f api/requirements.txt
test -f api/app.py
test -f db/init/001-schema.sql
test -f env/blue.env
test -f env/green.env
test -s secrets/blue_db_password.txt
test -s secrets/green_db_password.txt

docker compose version
docker context show
~~~

**Các lệnh `test` trả exit code nhưng không tự dừng terminal tương tác** nếu file không tồn tại. Trong CI/script nên fail-fast và ghi lý do. Không dùng `cat` để kiểm tra mật khẩu; `test -s` chỉ xác nhận file không rỗng. Đồng thời cần đảm bảo hai file secret thực sự có **nội dung khác nhau**, nhưng **không xuất giá trị hoặc checksum của password ra report công khai**.

### 8.2. Render model Blue và Green với đầy đủ cờ

~~~bash
docker compose -p labblue --env-file env/blue.env config -q
docker compose -p labgreen --env-file env/green.env config -q

docker compose -p labblue --env-file env/blue.env config
docker compose -p labgreen --env-file env/green.env config
~~~

Trong output, kiểm tra:

| Field hiệu lực | Blue | Green |
| --- | --- | --- |
| Project name | `labblue` | `labgreen` |
| `api.image` | `compose-two-projects-api:1.0` | Cùng image |
| `api.ports` | `127.0.0.1:18081 → 8000` | `127.0.0.1:18082 → 8000` |
| `api.environment.PROJECT_LABEL` | `blue` | `green` |
| `api.environment.DB_HOST` | `db` | `db` |
| `db.ports` | **Không có** | **Không có** |
| Top-level `db_data` | Resource do project quản lý, không external/name | Tương tự |
| Top-level `backend` | Resource do project quản lý, không external/name | Tương tự |
| Secret source | `blue_db_password.txt` | `green_db_password.txt` |

Nếu render `config` hiện password plaintext, bạn đã làm sai thiết kế: trong lab, chỉ có **đường dẫn file secret** xuất hiện, không có nội dung password trong `environment`. Trong dự án khác, `config` có thể chứa môi trường nhạy cảm nên không dán toàn bộ vào ticket/CI public log.

### 8.3. Vì sao `config -q` chưa đủ?

Compose có thể xác nhận cả hai model đều hợp lệ **ngay cả khi cả hai chọn `HOST_PORT=18081`**. Mỗi project riêng lẻ đều có một host port hợp lệ về cú pháp, nhưng Docker host không thể bind cùng địa chỉ/port/protocol đang được chiếm. Cần **so sánh chéo hai model**.

Tương tự, một model dùng external volume hợp lệ về cú pháp nhưng **không đáp ứng bài toán data isolation**. Vì vậy cần assertion riêng về topology và cổng.

### 8.4. Kiểm tra tự động với `jq` (tùy chọn)

Nếu CLI hỗ trợ `config --format json` và host có `jq`, có thể kiểm tra phần không nhạy cảm:

~~~bash
docker compose -p labblue --env-file env/blue.env \
  config --format json |
jq -e '
  .name == "labblue"
  and (.services.api.environment.PROJECT_LABEL == "blue")
  and (.services.api.environment.DB_HOST == "db")
  and (.services.db.ports == null)
  and ((.services.api.ports | length) == 1)
  and (.services.api.ports[0].host_ip == "127.0.0.1")
  and ((.services.api.ports[0].published | tostring) == "18081")
'

docker compose -p labgreen --env-file env/green.env \
  config --format json |
jq -e '
  .name == "labgreen"
  and (.services.api.environment.PROJECT_LABEL == "green")
  and (.services.api.environment.DB_HOST == "db")
  and (.services.db.ports == null)
  and ((.services.api.ports | length) == 1)
  and (.services.api.ports[0].host_ip == "127.0.0.1")
  and ((.services.api.ports[0].published | tostring) == "18082")
'
~~~

`jq -e` trả exit khác 0 khi assertion là `false`/lỗi. Với shell pipeline trong CI, cần bảo đảm lỗi của `docker compose config` không bị che bởi lệnh `jq` thành công — ví dụ dùng `set -o pipefail` trên shell hỗ trợ hoặc tách bước `config -q` và xử lý exit code từng lệnh.

Hai phép kiểm trên **không thay toàn bộ security review**: chúng chưa kiểm tra explicit external volume/network, mount source, container name hay host firewall. Kết hợp với việc audit raw model và Docker runtime sau khi tạo.

### 8.5. Phạm vi secret source và biến shell

Lệnh:

~~~bash
docker compose -p labgreen --env-file env/green.env config
~~~

chỉ nên nội suy `SECRET_SOURCE` tới file Green. Nếu terminal có `SECRET_SOURCE` hoặc `HOST_PORT` được export sẵn, giá trị này có thể được Compose ưu tiên hơn nội dung file Green. Hãy kiểm tra shell và output `config` của môi trường thật.

**Không giải quyết bằng cách xóa mọi biến environment của máy hoặc in nguyên environment chứa secret.** Chỉ kiểm tra/cô lập ba key dùng trong bài hoặc chạy lệnh trong môi trường shell CI được quản trị rõ nguồn biến.

## 9. Build API image một lần, sau đó chạy cả hai project

### 9.1. Build image chung

Tại thư mục lab:

~~~bash
docker compose -p labblue --env-file env/blue.env build api

docker image inspect compose-two-projects-api:1.0 \
  --format '{{.Id}}'
~~~

Docker Compose build API theo `build.context: ./api` và gắn tag `compose-two-projects-api:1.0`. Nếu build fail do package install/network/architecture, dừng và giải quyết trước khi triển khai cả hai projects.

**Không build lại cùng tag khác source cho project Green.** Hai project muốn dùng cùng artifact, nên kiểm chứng image ID rồi dùng `up --no-build`. Trong release thực, pin registry digest và ghi artifact vào release manifest; local tag không tự bất biến.

### 9.2. Khởi động Blue

~~~bash
docker compose -p labblue --env-file env/blue.env \
  up -d --no-build --wait db api

docker compose -p labblue --env-file env/blue.env ps -a
docker compose -p labblue --env-file env/blue.env \
  logs --tail=40 db
docker compose -p labblue --env-file env/blue.env \
  logs --tail=40 api
~~~

Lần đầu, PostgreSQL tạo PGDATA trong named volume và chạy SQL init. Compose `--wait` (ở CLI hỗ trợ) chờ trạng thái running/healthy; nếu CLI cũ không hỗ trợ, thay bằng `up -d --no-build db api` rồi quan sát `ps`/`logs` và `curl`.

Đối với `db`, `pg_isready` có thể báo ready trước khi ứng dụng SQL chạy được đầy đủ trong một số tình huống. API healthcheck ở lab có truy vấn table `records` và sẽ unhealthy nếu schema chưa có. Nếu API không healthy, đọc logs và kiểm tra DB init; không xóa volume theo phản xạ.

### 9.3. Khởi động Green trong khi Blue vẫn chạy

~~~bash
docker compose -p labgreen --env-file env/green.env \
  up -d --no-build --wait db api

docker compose -p labgreen --env-file env/green.env ps -a
docker compose -p labgreen --env-file env/green.env \
  logs --tail=40 db
docker compose -p labgreen --env-file env/green.env \
  logs --tail=40 api
~~~

**Không gọi `docker compose down` cho Blue trước khi khởi động Green**: mục tiêu là chứng minh cả hai môi trường **đang chạy đồng thời**. Nếu Green fail port allocation hoặc mount, đừng dừng Blue để che lỗi. Kiểm tra `--env-file`, shell override, `-p`, host ports và nguồn secret.

### 9.4. Xem cả hai project trên cùng Engine

~~~bash
docker compose ls

docker compose -p labblue --env-file env/blue.env ps -a
docker compose -p labgreen --env-file env/green.env ps -a
~~~

Bạn mong đợi mỗi project có service `api` và `db`, tổng cộng **bốn service containers** trong lab cơ bản. `docker compose ls` cũng có thể hiện các project khác trên host; **không dừng, xóa hoặc thay đổi chúng**.

Dùng:

~~~bash
docker compose -p labblue --env-file env/blue.env ps -q api
docker compose -p labblue --env-file env/blue.env ps -q db
docker compose -p labgreen --env-file env/green.env ps -q api
docker compose -p labgreen --env-file env/green.env ps -q db
~~~

để lấy container IDs trực tiếp theo project và service, không suy đoán từ tên do Compose tạo.

## 10. Chứng minh host ports không trùng

### 10.1. Xem host port thật được Compose công bố

~~~bash
docker compose -p labblue --env-file env/blue.env \
  port api 8000

docker compose -p labgreen --env-file env/green.env \
  port api 8000
~~~

Kết quả cần có ý nghĩa tương đương:

~~~text
Blue:  127.0.0.1:18081
Green: 127.0.0.1:18082
~~~

Đây là hai dòng **minh họa** để so, không phải một output ghép tự động của lệnh Docker. Nếu Engine bind address khác kỳ vọng, phải kiểm tra mô hình và runtime chứ không chỉ thấy hai số port khác nhau.

### 10.2. Dùng HTTP thử cả hai đầu vào

~~~bash
curl -fsS http://127.0.0.1:18081/health
curl -fsS http://127.0.0.1:18082/health

curl -fsS http://127.0.0.1:18081/info
curl -fsS http://127.0.0.1:18082/info
~~~

Dự kiến `/info` của Blue:

~~~json
{
  "project": "blue",
  "service": "api",
  "db_host": "db",
  "record_count": 0
}
~~~

Green tương tự nhưng `project=green`. Nếu database đã có record từ buổi lab trước, `record_count` không nhất thiết bằng 0; đó là dấu hiệu **volume persistence**, không tự xóa dữ liệu để khớp ví dụ.

**Hai HTTP 200 chứng minh hai host addresses đang phục vụ một API hợp lệ, nhưng chưa chứng minh hai project độc lập hoàn toàn.** Có thể có reverse proxy khác hoặc hai API trỏ cùng DB. Cần bước inspect port bindings và data proof sau.

### 10.3. Inspect host bindings của từng container

Lấy ID ở bước 9.4, thay `<BLUE_API_ID>` và `<GREEN_API_ID>`:

~~~bash
docker container inspect --format \
  '{{json .HostConfig.PortBindings}}' <BLUE_API_ID>

docker container inspect --format \
  '{{json .HostConfig.PortBindings}}' <GREEN_API_ID>
~~~

Với API Blue, `8000/tcp` cần map tới `HostIp=127.0.0.1`, `HostPort=18081`. Với Green, `8000/tcp` map tới `127.0.0.1:18082`.

Nếu muốn kiểm tra **host không bind port PostgreSQL**:

~~~bash
docker compose -p labblue --env-file env/blue.env \
  ps -a

docker compose -p labgreen --env-file env/green.env \
  ps -a
~~~

Rồi lấy DB IDs và xem `.HostConfig.PortBindings` tương ứng. DB có thể có `EXPOSE 5432` trong image metadata, nhưng **`EXPOSE` không phải host-published port**. Không nhầm `5432/tcp` hiển thị như internal port với một mapping `0.0.0.0:5432->5432/tcp`.

### 10.4. Mấu chốt kỹ thuật về IP/port

Tính trùng host endpoint phải xét **host IP, port, protocol và wildcard bindings**. Chẳng hạn, một process đang bind `0.0.0.0:18081` có thể chiếm cả loopback port 18081; không thể coi `0.0.0.0:18081` và `127.0.0.1:18081` luôn là hai endpoints độc lập. IPv6, Engine port publishing/proxy settings và host firewall cũng ảnh hưởng khả năng truy cập.

Lab tránh điều này bằng cách dùng **hai số published ports khác nhau** và chỉ loopback. Trên shared host, phải kiểm tra cổng có người sử dụng trước khi tạo container, không giả định một khoảng port cố định luôn rảnh.

## 11. Chứng minh hai projects có networks và volumes khác nhau

Đây là **bằng chứng tài nguyên** độc lập với HTTP response.

### 11.1. Xem resources theo Docker Compose labels

~~~bash
docker network ls \
  --filter "label=com.docker.compose.project=labblue"

docker network ls \
  --filter "label=com.docker.compose.project=labgreen"

docker volume ls \
  --filter "label=com.docker.compose.project=labblue"

docker volume ls \
  --filter "label=com.docker.compose.project=labgreen"
~~~

Tên thường gặp:

~~~text
labblue_backend
labgreen_backend
labblue_db_data
labgreen_db_data
~~~

Những tên trên là kết quả mong đợi khi **không đặt explicit `name`/`external`**, dùng Docker Compose hiện đại và project names tương ứng. Nếu Compose phiên bản khác tạo naming pattern khác, ưu tiên **labels/project scoping và mount identities**, không chỉ so text.

### 11.2. Inspect labels cho network/volume

~~~bash
docker network inspect labblue_backend \
  --format '{{json .Labels}}'

docker network inspect labgreen_backend \
  --format '{{json .Labels}}'

docker volume inspect labblue_db_data \
  --format '{{json .Labels}}'

docker volume inspect labgreen_db_data \
  --format '{{json .Labels}}'
~~~

Kỳ vọng có các project labels khác nhau, ví dụ `com.docker.compose.project=labblue` hoặc `labgreen`. Volume label `com.docker.compose.volume=db_data` có thể **giống nhau**, vì đó là logical key trong hai project khác nhau; phần project label và resource identity phải tách biệt.

**Không hiểu sai:** cùng mount target `/var/lib/postgresql/data` bên trong DB container **không phải cùng volume**. Bằng chứng cần là **source/name** của mount, và labels/project.

### 11.3. Kiểm tra DB container đang mount volume nào

Lấy IDs:

~~~bash
docker compose -p labblue --env-file env/blue.env ps -q db
docker compose -p labgreen --env-file env/green.env ps -q db
~~~

Sau đó:

~~~bash
docker container inspect \
  --format '{{json .Mounts}}' <BLUE_DB_ID>

docker container inspect \
  --format '{{json .Mounts}}' <GREEN_DB_ID>
~~~

Tìm mục `Destination=/var/lib/postgresql/data`:

- Blue phải có `Type=volume`, `Name=labblue_db_data` (hoặc identity thực thuộc Blue).
- Green phải có `Type=volume`, `Name=labgreen_db_data` (hoặc identity thực thuộc Green).
- Hai tên/identities **phải khác nhau**.
- Mount `/docker-entrypoint-initdb.d/001-schema.sql` là **bind mount read-only source schema chung**, hợp lệ vì nó không chứa PGDATA.

Nếu thấy cả hai cùng mount `shared_database_data`, **dừng thử nghiệm ghi dữ liệu** và kiểm tra Compose model. Không tiếp tục tạo record để chứng minh bằng hỏng dữ liệu PostgreSQL.

### 11.4. Kiểm tra network membership

~~~bash
docker container inspect \
  --format '{{json .NetworkSettings.Networks}}' <BLUE_API_ID>

docker container inspect \
  --format '{{json .NetworkSettings.Networks}}' <GREEN_API_ID>
~~~

Blue API chỉ nên thuộc `labblue_backend`, Green API chỉ `labgreen_backend`. DB tương ứng cũng ở network cùng project. Hai networks không có shared external network trong lab.

**Không dùng IP container làm bằng chứng lâu dài.** IP do Docker cấp có thể đổi khi recreate. Tên service `db` và network ownership/labels là những hợp đồng ổn định hơn.

### 11.5. Kiểm tra container labels để tránh nhầm project

~~~bash
docker container inspect \
  --format '{{index .Config.Labels "com.docker.compose.project"}}' \
  <BLUE_API_ID>

docker container inspect \
  --format '{{index .Config.Labels "com.docker.compose.project"}}' \
  <GREEN_API_ID>
~~~

Kỳ vọng lần lượt là `labblue` và `labgreen`. Container ID và labels là bằng chứng tốt hơn nhãn `PROJECT_LABEL` ứng dụng tự trả, vì env app có thể bị cấp sai. Tuy vậy, labels cũng là metadata do Engine quản lý; **không biến labels thành ranh giới bảo mật**.

## 12. Phép thử quyết định: cùng khóa, dữ liệu khác nhau

Đây là phần trọng tâm của bài. Chỉ thực hiện khi **Blue và Green đều healthy** và đã xác minh **hai DB volumes khác nhau** ở mục 11.

### 12.1. Tạo record `shared-check` ở Blue

~~~bash
curl -i -X POST http://127.0.0.1:18081/records \
  -H "Content-Type: application/json" \
  -d '{"record_key":"shared-check","value":"blue-owned"}'
~~~

Trên database mới của lab, mong đợi HTTP 201, response có:

~~~json
{
  "project": "blue",
  "record_key": "shared-check",
  "value": "blue-owned"
}
~~~

### 12.2. Tạo **cùng khóa** `shared-check` ở Green

~~~bash
curl -i -X POST http://127.0.0.1:18082/records \
  -H "Content-Type: application/json" \
  -d '{"record_key":"shared-check","value":"green-owned"}'
~~~

Mong đợi HTTP **201**, không phải 409, và response:

~~~json
{
  "project": "green",
  "record_key": "shared-check",
  "value": "green-owned"
}
~~~

Nếu **hai API ghi vào cùng database**, khóa chính `record_key` khiến một trong hai request trùng `shared-check` phải gặp conflict/đọc cùng một value; với hai volumes tách biệt, **hai databases đều có thể lưu cùng khóa với values khác nhau**.

**Nếu chạy lại bài trên một named volume đã có `shared-check`, một POST có thể trả 409.** Đó là dữ liệu bền vững từ lần trước, không phải lỗi isolation tự động. Đừng xóa volume chỉ để được HTTP 201; hãy dùng khóa kiểm thử mới có thể truy vết và vẫn tạo **cùng key mới ở cả hai**. Có thể chọn `shared-check-run2` với Blue/Green values tương ứng.

### 12.3. Đọc lại cả hai qua HTTP

~~~bash
curl -fsS http://127.0.0.1:18081/records/shared-check
curl -fsS http://127.0.0.1:18082/records/shared-check
~~~

Kỳ vọng:

| HTTP endpoint | `record_key` | `value` |
| --- | --- | --- |
| Blue `127.0.0.1:18081` | `shared-check` | **`blue-owned`** |
| Green `127.0.0.1:18082` | `shared-check` | **`green-owned`** |

Đây là **assertion chính** cho data independence. Một bảng `records` giống hệt nhau ở hai DB và cùng `record_key` không gây xung đột vì chúng là **hai database instances khác nhau**.

### 12.4. Tạo record chỉ tồn tại trong một project

Blue:

~~~bash
curl -i -X POST http://127.0.0.1:18081/records \
  -H "Content-Type: application/json" \
  -d '{"record_key":"blue-private","value":"blue-only"}'
~~~

Green:

~~~bash
curl -i -X POST http://127.0.0.1:18082/records \
  -H "Content-Type: application/json" \
  -d '{"record_key":"green-private","value":"green-only"}'
~~~

Kiểm tra record có đúng nơi:

~~~bash
curl -fsS http://127.0.0.1:18081/records/blue-private
curl -fsS http://127.0.0.1:18082/records/green-private
~~~

Và **không tồn tại** ở project còn lại:

~~~bash
curl -i http://127.0.0.1:18081/records/green-private
curl -i http://127.0.0.1:18082/records/blue-private
~~~

Hai lệnh cuối mong đợi HTTP **404**; không dùng `curl -f` cho các phép thử mong đợi 404 vì nó trả exit code lỗi cho HTTP >=400. Điều quan trọng là **kiểm tra chính xác status và không trả dữ liệu của project khác**.

### 12.5. Đối chiếu trực tiếp SQL ở hai PostgreSQL containers

Blue:

~~~bash
docker compose -p labblue --env-file env/blue.env \
  exec -T db psql -U demo -d appdb -c \
  "SELECT record_key, value FROM records ORDER BY record_key;"
~~~

Green:

~~~bash
docker compose -p labgreen --env-file env/green.env \
  exec -T db psql -U demo -d appdb -c \
  "SELECT record_key, value FROM records ORDER BY record_key;"
~~~

Kỳ vọng khi lab mới, mỗi DB có hai rows:

| Database container | `record_key` | `value` |
| --- | --- | --- |
| Blue DB | `blue-private` | `blue-only` |
| Blue DB | `shared-check` | `blue-owned` |
| Green DB | `green-private` | `green-only` |
| Green DB | `shared-check` | `green-owned` |

**SQL trực tiếp là bằng chứng bổ sung quan trọng**: nó giảm khả năng bạn chỉ đang nhìn response mock/cache hoặc một service sai mà vẫn trả nhãn project đúng. Tuy nhiên, vẫn phải xác minh target DB container thuộc đúng project qua labels/mounts, vì `psql` tự nó không biết bạn định kiểm tra project nào.

### 12.6. Kiểm tra count và khóa uniqueness

~~~bash
docker compose -p labblue --env-file env/blue.env \
  exec -T db psql -U demo -d appdb -c \
  "SELECT count(*) AS total FROM records;"

docker compose -p labgreen --env-file env/green.env \
  exec -T db psql -U demo -d appdb -c \
  "SELECT count(*) AS total FROM records;"
~~~

Nếu bắt đầu từ hai volumes mới, `total` là 2 ở cả hai DB. Đây chỉ là **dữ liệu test**, không phải quy tắc rằng project độc lập buộc có cùng row count. Nếu volume đã tồn tại và có nhiều records, dùng `WHERE record_key IN (...)` để kiểm tra riêng fixtures.

### 12.7. Negative check: duplicate key trong **cùng** database

Gọi lại Blue với cùng `shared-check`:

~~~bash
curl -i -X POST http://127.0.0.1:18081/records \
  -H "Content-Type: application/json" \
  -d '{"record_key":"shared-check","value":"blue-owned"}'
~~~

Mong đợi **409 Conflict**, không ghi đè giá trị cũ. Điều đó chứng minh constraint hoạt động **trong từng DB**; việc Blue và Green chấp nhận cùng key ở hai lần POST khác nhau **không phải do thiếu unique constraint**.

Trong hệ thống thật, có thể thiết kế POST idempotent để retry trả 200; bài lab chọn 409 để thể hiện rõ uniqueness. Đó là contract của ví dụ, không phải quy tắc HTTP chung.

## 13. Chứng minh vòng đời quản lý độc lập

Tách cổng và dữ liệu là chưa đủ nếu lệnh dừng một môi trường lại xóa hoặc restart môi trường còn lại. Ta sẽ thử lifecycle nhưng **không xóa volume của bất kỳ project nào**.

### 13.1. Dừng chỉ API Blue

~~~bash
docker compose -p labblue --env-file env/blue.env stop api
docker compose -p labblue --env-file env/blue.env ps -a
docker compose -p labgreen --env-file env/green.env ps -a
~~~

Mong đợi Blue API ở trạng thái stopped/exited; Blue DB có thể vẫn running; Green API + DB vẫn running/healthy.

Kiểm chứng Green còn hoạt động:

~~~bash
curl -fsS http://127.0.0.1:18082/health
curl -fsS http://127.0.0.1:18082/records/shared-check
~~~

`green-owned` phải còn, vì lệnh `stop api` chỉ chọn service API thuộc `labblue`. Không dùng `docker stop $(docker ps -q)` hoặc lệnh theo glob toàn host; các lệnh ấy không giới hạn project.

### 13.2. Khởi động lại Blue

~~~bash
docker compose -p labblue --env-file env/blue.env start api

curl -fsS http://127.0.0.1:18081/health
curl -fsS http://127.0.0.1:18081/records/shared-check
~~~

`start` khởi động container đã tồn tại, không cấp lại environment/port/mount nếu Compose file thay đổi. Ở bước này **không có thay đổi cấu hình**, nên `start` phù hợp. Nếu sửa `env/blue.env` hoặc image version, cần `up -d`/recreate và kiểm tra lại thay vì dùng `start`/`restart`.

### 13.3. Gỡ các container/network Blue nhưng giữ volume

~~~bash
docker compose -p labblue --env-file env/blue.env down

docker compose -p labgreen --env-file env/green.env ps -a
curl -fsS http://127.0.0.1:18082/records/shared-check

docker volume ls \
  --filter "label=com.docker.compose.project=labblue"
~~~

Theo mặc định, `down` xóa container/network Compose quản lý trong **project Blue**, **không xóa named volume `labblue_db_data`**. Project Green và `labgreen_db_data` không bị target bởi lệnh `-p labblue`. Dữ liệu Blue còn trong volume dù container DB không chạy.

**Không nhầm:** `down` cũng có thể gỡ tài nguyên network của project; nó không phải lệnh phù hợp để giữ API Blue luôn phục vụ traffic. Chỉ chạy trong môi trường lab hoặc khi chấp nhận dừng project Blue.

### 13.4. Dựng lại Blue, xác minh dữ liệu vẫn có

~~~bash
docker compose -p labblue --env-file env/blue.env \
  up -d --no-build --wait db api

curl -fsS http://127.0.0.1:18081/records/shared-check

docker compose -p labblue --env-file env/blue.env \
  exec -T db psql -U demo -d appdb -c \
  "SELECT record_key, value FROM records ORDER BY record_key;"
~~~

Bản ghi `shared-check → blue-owned` và `blue-private → blue-only` vẫn có, vì `db_data` đã được giữ. PostgreSQL entrypoint không tái chạy SQL init cho PGDATA đã có. Green vẫn giữ dữ liệu riêng, không cần tạo lại.

### 13.5. Vì sao không dùng `down --volumes`?

~~~bash
# CHỈ LÀ CẢNH BÁO — KHÔNG CHẠY VỚI DỮ LIỆU CẦN GIỮ:
docker compose -p labblue --env-file env/blue.env down --volumes
~~~

Cờ `--volumes` có thể xóa `labblue_db_data` cùng tất cả dữ liệu PostgreSQL thuộc Blue, và làm `blue-owned` biến mất khi dựng DB mới. Nó không cần thiết để chứng minh hai projects độc lập.

Nếu bắt buộc reset một lab có thể xóa, cần có **quy trình riêng** xác minh tên project, labels, volumes, backup và sự chấp nhận mất dữ liệu; không biến thao tác phá hủy thành một bước mặc định của bài.

## 14. Negative tests: phát hiện cấu hình sai mà không gây sự cố thật

Một bài tích hợp tốt không chỉ xác minh happy path. Cần hiểu **nếu cấu hình sai thì điều gì sẽ xảy ra**, và thực hành nhận diện vấn đề **trước khi khởi động hai DB cùng đụng dữ liệu**.

### 14.1. Cố tình chọn cùng host port — **chỉ render, không up**

Trong shell POSIX, có thể tạm override biến để xem model Green nếu nó vô tình dùng port Blue:

~~~bash
HOST_PORT=18081 \
  docker compose -p labgreen --env-file env/green.env config
~~~

Tìm `services.api.ports`. Nếu model Green hiện `127.0.0.1:18081` và Blue cũng đang dùng `127.0.0.1:18081`, **đây là lỗi thiết kế cần sửa ngay**.

**Không chạy `up` với override này khi Blue đang phục vụ hoặc khi Green có dữ liệu cần giữ.** Cố recreate Green để tranh cổng có thể làm gián đoạn Green và phát sinh lỗi Engine `port is already allocated`. Bài kiểm thử âm chỉ cần chứng minh **cấu hình sau nội suy trùng host endpoint** là đủ để chặn deploy.

**Điểm rút ra:** `-p labgreen` không đổi host port. Chính sách port uniqueness phải được kiểm tra **giữa các project**, không chỉ trong từng `compose.yaml`.

### 14.2. Sai `-p`: hai lần up không tạo hai projects

Nếu người học chạy:

~~~bash
docker compose --env-file env/blue.env up -d db api
docker compose --env-file env/green.env up -d db api
~~~

trong **cùng một thư mục, không chọn `-p`**, Compose có thể sử dụng **cùng project name mặc định** từ thư mục. Lệnh thứ hai điều chỉnh/recreate service của project thứ nhất, chứ không tạo một project độc lập thứ hai. Điều này có thể làm API đổi port/secret/env nhưng **vẫn dùng named volume cũ**, rất nguy hiểm nếu người học tưởng đang test Green.

Đây là **anti-pattern cần phân tích, không phải đoạn lệnh nên thực thi** trên một môi trường có dữ liệu quan trọng. Lab đã chỉ rõ `-p labblue` và `-p labgreen` trong mọi lệnh.

### 14.3. `container_name` cố định

Ví dụ sai:

~~~yaml
services:
  db:
    container_name: my_postgres
~~~

Nếu hai project trên cùng Docker Engine cùng dùng `my_postgres`, container name là một tên global trong Engine và có thể gây conflict. Đừng đổi container name thành một chuỗi cố định để “cho dễ nhớ”; dùng `docker compose -p ... ps -q db` và service DNS `db`.

Ngoài xung đột, `container_name` cũng hạn chế khả năng scale service bằng Compose. Với một DB có dữ liệu bền vững, scaling không phải cách chia sẻ một data directory; cần thiết kế replication/HA riêng nếu yêu cầu.

### 14.4. Named volume hoặc bind mount được share ngoài ý định

**Không chạy** một thay đổi kiểu:

~~~yaml
volumes:
  db_data:
    name: fixed_pgdata
~~~

trên hai projects, vì explicit volume name có thể làm cả hai DB chọn **cùng data volume**. Tương tự:

~~~yaml
services:
  db:
    volumes:
      - ./shared-pgdata:/var/lib/postgresql/data
~~~

Nếu hai project dùng cùng host directory `./shared-pgdata`, khác `-p` cũng không ngăn việc chạm cùng files. **Đặc biệt tránh hai PostgreSQL instances cùng ghi PGDATA directory**: điều này không chứng minh cơ chế volume isolation, mà có thể phá dữ liệu.

### 14.5. Shared external network

Hai projects có thể **cố tình** tham gia một network external chung để giao tiếp với reverse proxy hoặc service dùng chung. Đây là thiết kế hợp lệ nếu được phê duyệt, nhưng khi đó **không còn tuyên bố “chỉ có backend network riêng từng project”** như lab.

Ví dụ cần review, không thay vào lab:

~~~yaml
networks:
  backend:
    external: true
    name: shared-backend
~~~

Nếu Blue và Green cùng attach `shared-backend`, các container có thể giao tiếp trên cùng network theo policy. Service names trùng trên mạng chung còn có thể khiến DNS resolution không còn phản ánh ý định rõ ràng. Nếu thật sự cần shared network, dùng tên/alias và security boundaries phù hợp, không dùng chung một network backend chỉ để khỏi phân biệt project.

### 14.6. Secret source file trùng

Trong lab, Blue/Green dùng:

~~~text
./secrets/blue_db_password.txt
./secrets/green_db_password.txt
~~~

Nếu cả hai env files vô tình đặt `SECRET_SOURCE=./secrets/blue_db_password.txt`, chúng có thể dùng **cùng credential material** dù mỗi project vẫn có secret grant/resource logic riêng. Điều này **không tự làm DB volumes thành chung**; nó làm **credential separation** không đạt yêu cầu.

Nếu DB Green đã khởi tạo với password khác, việc sửa file secret sau đó **không tự thay password PostgreSQL role** đã tồn tại trong Green PGDATA. Cần quy trình credential rotation SQL + secret sync đúng cách; **không xóa Green volume** để giải quyết nhầm secret.

### 14.7. Cùng host port nhưng khác protocol/IP

Đừng đơn giản so hai chuỗi published port rồi kết luận tuyệt đối. Một UDP listener và TCP listener cùng số port có semantics khác; wildcard bind `0.0.0.0` có thể chồng lên loopback `127.0.0.1`; IPv6 bind ảnh hưởng theo Engine/host. Đối với lab, yêu cầu rõ **hai số published TCP ports khác nhau** và cả hai bind loopback.

## 15. Kiểm thử tự động bằng Python chỉ đọc

Sau khi đã tạo fixtures ở mục 12, có thể viết script `verify_isolation.py` **trên máy học**, dùng Python standard library để kiểm tra response theo **giá trị dự kiến**, không chỉ HTTP 200.

~~~python
import json
import sys
from urllib.error import HTTPError
from urllib.request import urlopen


BASES = {
    "blue": "http://127.0.0.1:18081",
    "green": "http://127.0.0.1:18082",
}


def require(condition, message):
    if not condition:
        raise SystemExit("FAIL: " + message)


def get(project, path):
    url = BASES[project] + path
    try:
        with urlopen(url, timeout=5) as response:
            return response.status, json.load(response)
    except HTTPError as err:
        return err.code, json.loads(err.read().decode("utf-8"))


def check_project(project, expected_value, own_key, other_key):
    status, info = get(project, "/info")
    require(status == 200, project + " info not ready")
    require(info.get("project") == project, "wrong project label")
    require(info.get("db_host") == "db", "wrong DB_HOST")
    require(info.get("record_count", 0) >= 2,
            "expected test records missing")

    status, record = get(project, "/records/shared-check")
    require(status == 200, project + " shared-check missing")
    require(record.get("record_key") == "shared-check",
            "wrong record key")
    require(record.get("value") == expected_value,
            "cross-project value mismatch")
    require(record.get("project") == project,
            "wrong project in record response")

    status, own = get(project, "/records/" + own_key)
    require(status == 200, own_key + " missing")
    require(own.get("project") == project, "wrong own project")

    status, other = get(project, "/records/" + other_key)
    require(status == 404, other_key + " unexpectedly visible")
    require(other.get("error") == "not_found",
            "wrong missing-record response")


def main():
    check_project(
        "blue", "blue-owned", "blue-private", "green-private"
    )
    check_project(
        "green", "green-owned", "green-private", "blue-private"
    )
    print("PASS: two independent HTTP data views")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("FAIL: verification error (" +
              type(exc).__name__ + ")", file=sys.stderr)
        raise SystemExit(1) from exc
~~~

Chạy:

~~~bash
python3 verify_isolation.py
~~~

Script này **chỉ đọc**, không tạo dữ liệu, do đó có thể chạy lại mà không thay DB. Nếu người học dùng `record_key` khác vì volume đã có dữ liệu từ lần trước, cần sửa test fixtures/expected keys cho đúng; **không xem PASS của một script test sai fixtures là bằng chứng isolation**.

Script chưa kiểm tra Docker resources, secret sources hay ports thông qua Engine. Để hoàn tất bài, phải kết hợp với **`docker inspect`, `docker volume inspect`, `docker network inspect` và SQL** ở các mục trước.

### 15.1. Kết hợp assertions HTTP và SQL

Một CI job nên có hai nhóm kiểm thử:

1. **Application assertions:** gọi HTTP trên hai endpoints, so project label, `shared-check` values, private keys và negative 404.
2. **Infrastructure assertions:** kiểm tra project labels, distinct named volumes, distinct backend networks, host bindings, DB no published ports và secret references theo allowlist.

Một ứng dụng có thể trả hai giá trị khác nhau nhờ hard-code trong service dù cả hai DB là một; **HTTP alone không phải đủ**. Ngược lại, hai named volumes khác nhau không đủ nếu hai API được cấu hình kết nối một DB bên ngoài chung. Bằng chứng vững nhất là **cả topology lẫn dữ liệu thực được đo trên đúng container DB**.

### 15.2. Ghi exit code trong CI

`python3 verify_isolation.py` trả 0 khi mọi assertion PASS, trả khác 0 khi có bất kỳ failure. Nếu gói nó vào script CI, phải bảo đảm bước cleanup **không ghi đè mã lỗi kiểm thử**:

~~~sh
#!/bin/sh
set -u

if python3 verify_isolation.py; then
  test_status=0
else
  test_status=$?
fi

# Chỉ thu log cần thiết, rà soát secret/PII trước khi lưu artifact.
docker compose -p labblue --env-file env/blue.env logs --tail=100 api
docker compose -p labgreen --env-file env/green.env logs --tail=100 api

# Cleanup nếu policy/job cho phép; giữ volumes theo mặc định.
docker compose -p labblue --env-file env/blue.env down
docker compose -p labgreen --env-file env/green.env down

exit "$test_status"
~~~

**Đây là skeleton**, không phải CI production hoàn chỉnh. Nó giả sử hai projects là **tài nguyên do chính job sở hữu**. Trên shared host, không chạy nó để dọn một môi trường mà người khác vẫn đang dùng. Production CI cần project names duy nhất từng job, timeout, trap/finally, artifact redaction, quyền secrets và cơ chế dọn volumes riêng sau khi dữ liệu test không cần nữa.

## 16. Nâng mức thực hành: hai integration-test jobs song song trong CI

Trên một runner, hai pipeline builds có thể chạy đồng thời. Tư duy từ lab được áp dụng như sau:

### 16.1. Project name phải duy nhất và có nguồn gốc rõ

Ví dụ naming pattern:

~~~text
ci_job_1401_blue
ci_job_1401_green
ci_job_1402_blue
ci_job_1402_green
~~~

Mỗi tên phải hợp lệ theo Docker Compose naming rules và không trùng một project còn chạy. Khi job hoàn tất, cleanup chỉ target **tên project mà chính job đã tạo**; không dùng glob từ `docker ps` trên cả host.

### 16.2. Host port không tự duy nhất theo job ID

Hai pipelines cùng chọn `HOST_PORT=18081` vẫn xung đột ngay cả nếu project names khác. Có ba hướng phù hợp:

- Một **runner cô lập**/Docker daemon riêng cho từng job, nên port space không chia sẻ với job khác.
- Hệ thống cấp phát **ports duy nhất có phối hợp** và kiểm tra thực tế trước khi publish; tránh công thức cộng port modulo một số nhỏ làm va chạm.
- **Không publish API ra host** nếu test có thể thực hiện từ một test container trong cùng project network hoặc `docker compose exec` vào API; có thể dùng profile/file override CI để bỏ `ports` và gọi port nội bộ 8000. Khi cần dùng `!reset`/`!override`, kiểm tra Compose CLI version và model cuối.

Trong bài này, ta chủ động publish 18081/18082 để **học về host port collisions**. Trong CI quy mô lớn, host port publishing không phải cách duy nhất để thử integration.

### 16.3. Tránh cleanup race và project reuse

Nếu CI job A và B dùng chung project name `ci_test`, lệnh `down` của job A có thể xóa containers/network của job B dù env files khác nhau. Đây không phải “Compose bất ổn”: là **điều phối project identity sai**.

Tương tự, nếu hai jobs dùng một external volume name hoặc bind PGDATA vào cùng host directory, project names khác nhau không còn bảo đảm data isolation. CI nên có policy kiểm tra resource references, không chỉ `-p`.

### 16.4. Kết quả thử nghiệm cần được ghi có cấu trúc

Một bản ghi job minh họa:

~~~yaml
run_id: ci-example-1401
docker_context: test-engine
projects:
  blue: ci_job_1401_blue
  green: ci_job_1401_green
expected_ports:
  blue: 18081
  green: 18082
resource_assertions:
  distinct_projects: pass
  distinct_named_volumes: pass
  distinct_backend_networks: pass
  db_unpublished: pass
  distinct_secret_sources: pass
business_assertions:
  blue_shared_check: blue-owned
  green_shared_check: green-owned
  cross_project_private_keys: absent
  persistence_after_blue_down_up: pass
overall: pass
~~~

Đây là **mẫu báo cáo**, không phải kết quả đã đo thật. Các trường `pass` chỉ được ghi khi CI thực sự đã chạy từng phép kiểm và lưu bằng chứng; không đưa plaintext secrets hoặc full environment dump vào artifact.

## 17. Đối chiếu ba phạm vi: environment, service DNS và host

Khi hai projects cùng tồn tại, người học thường nhầm `localhost` ở ba vị trí:

| Nơi chạy request | `localhost` trỏ đến | Địa chỉ đúng cho lab |
| --- | --- | --- |
| Trên host có Docker port bindings | Host/Engine port publishing surface | Blue `127.0.0.1:18081`, Green `127.0.0.1:18082`. |
| Trong container `labblue-api` | Chính **container API Blue** | DB qua `db:5432`, không phải `localhost:5432`. |
| Trong container `labgreen-api` | Chính **container API Green** | DB qua `db:5432` trên `labgreen_backend`. |
| Trong PostgreSQL Blue container | Chính DB Blue | PostgreSQL local `127.0.0.1:5432`. |
| Trong PostgreSQL Green container | Chính DB Green | PostgreSQL local `127.0.0.1:5432`. |
| Trên máy chạy Docker CLI tới remote Engine | Máy CLI, **không mặc định host Engine** | Cần URL/SSH/proxy/port forwarding được thiết kế riêng. |

### DNS scoped theo network

Cả hai API đều có:

~~~yaml
environment:
  DB_HOST: db
  DB_PORT: "5432"
~~~

**Không có xung đột DNS chỉ vì cùng tên `db`** khi hai networks tách biệt. Service discovery xảy ra trong network mà container tham gia. Không pin DB container IP hoặc tên được tự động sinh theo project; chúng có thể thay đổi khi recreate.

Có thể quan sát từ mỗi API:

~~~bash
docker compose -p labblue --env-file env/blue.env \
  exec -T api python -c \
  'import socket; print(socket.getaddrinfo("db", 5432)[0][4])'

docker compose -p labgreen --env-file env/green.env \
  exec -T api python -c \
  'import socket; print(socket.getaddrinfo("db", 5432)[0][4])'
~~~

Kết quả giúp hiểu service-name DNS, nhưng **không dùng IP khác nhau làm bằng chứng chính**: một địa chỉ IP có thể được cấp lại trong những mạng tách biệt, và IP có thể đổi khi container recreate. Dùng labels, network identities và SQL data assertions mới phù hợp để chứng minh project isolation.

### DNS/network independence không đồng nghĩa firewall giữa mọi process

Host có thể truy cập cả hai API qua published ports; process có quyền Docker có thể attach container vào nhiều networks. Vì vậy project-scoped backend networks là cơ chế **tổ chức và tách giao tiếp mặc định**, không thay mạng/firewall policies hoặc tenant isolation khi cần yêu cầu bảo mật cao.

## 18. Ma trận chẩn đoán khi hai project không độc lập như mong đợi

| Triệu chứng | Nguyên nhân có thể gặp | Bước kiểm tra an toàn |
| --- | --- | --- |
| Chỉ thấy hai container thay vì bốn | Dùng chung project name, lệnh Green recreate Blue | Kiểm tra `-p`, `docker compose ls`, labels project của containers. |
| Green báo `port is already allocated` | Cùng `HOST_PORT`, shell override hoặc host port bị process khác chiếm | Render hai models, so host IP/port/protocol và inspect bindings; không dừng Blue tùy tiện. |
| Blue API hiện nhãn `green` sau khi chạy Green | Hai lần `up` dùng một project; environment bị cập nhật | `config`/`ps`/container labels, thống nhất `-p` trong mọi lệnh. |
| Green API trả dữ liệu của Blue | Cùng DB endpoint, external volume, bind PGDATA path hoặc nhầm network | `inspect Mounts`/Networks, SQL trực tiếp từng DB, kiểm tra `DB_HOST`. |
| Hai DB cùng lỗi lock PGDATA | Hai PostgreSQL processes cố mount cùng data directory | Dừng thao tác ghi, xác minh volume sources; không thử tiếp gây hỏng dữ liệu. |
| HTTP Blue/Green đều trả 200 nhưng dữ liệu giống hệt | Dùng chung DB hoặc fixtures vô tình được nhập giống nhau | Ghi cùng key với hai values **khác**, đối chiếu SQL/mount labels. |
| `/health` healthy nhưng API POST trả 503 | DB grants/schema/secret hoặc write path lỗi | PostgreSQL logs, API logs, SQL table/role, kiểm thử POST; không chỉ tin health. |
| `/info` trả `record_count=0` sau khi re-up | Có thể dùng project/volume mới, init DB lại | So project name, mount `Name`, nguồn volume cũ; không tạo dữ liệu mới vội. |
| `POST /records` trả 409 ở lần đầu trong buổi hiện tại | Named volume có record từ lần test trước | `GET` và SQL kiểm tra giá trị; dùng key mới, đừng xóa volume. |
| Blue API không connect `db` | Sai network membership, typo `DB_HOST`, DB chưa ready | `config`, `ps`, container networks, service DNS, healthcheck. |
| Container dùng `DB_HOST=localhost` | `localhost` trỏ container API, không trỏ DB | Đặt `DB_HOST=db` và kiểm tra backend network. |
| `pg_isready` healthy nhưng API không đăng nhập DB | Healthcheck PostgreSQL không xác minh credential path như API | Đọc secret source/role state, test SQL qua API, kiểm tra password rotation. |
| Thay secret file rồi container DB vẫn dùng password cũ | PGDATA đã khởi tạo; `POSTGRES_PASSWORD_FILE` không đổi role password tự động | Thực hiện DB credential rotation có kiểm soát, giữ volume. |
| Green model có đúng `HOST_PORT` nhưng runtime dùng cũ | Chỉ `restart` container hoặc `up` chọn sai file/project | Inspect actual PortBindings, chạy `up` đúng mô hình nếu cần recreate. |
| Project names khác nhưng volume vẫn giống nhau | Có `volumes.db_data.name`/`external` hoặc bind cùng host path | Review Compose model và inspect mount source; dừng trước khi ghi. |
| Network names khác nhưng app vẫn truy cập chung DB | API được cấp external DB_HOST hoặc nhiều networks | Review container env/labels và DB endpoint, test SQL. |
| Hai API có cùng local image ID | **Đúng kỳ vọng** vì dùng một artifact chung | Đừng coi image ID giống nhau là data sharing; xem volumes/networks. |
| API file secret không đọc được | Host file permissions/file-backed secrets khác nền tảng | Kiểm tra grants/mounts/ownership an toàn; không in password hay chmod 777. |
| Docker Compose báo secret source không tồn tại | Sai `SECRET_SOURCE` hoặc relative path | Render `config`, kiểm tra file trong thư mục lab, đúng file base. |
| Host không truy cập được `127.0.0.1:18081` | Docker Engine chạy ở remote host/VM hoặc port chưa publish | `docker context show`, `docker compose port`, host/VM network. |
| Port 5432 xuất hiện trong `docker compose ps` | Image có internal `EXPOSE`; không nhất thiết publish | Xem `HostConfig.PortBindings` và cột host mapping. |
| DB init SQL không chạy sau sửa file | PGDATA đã tồn tại, entrypoint chỉ init lần đầu | Dùng migration phù hợp; không xóa volume chỉ để chạy script. |
| `docker compose down` của Blue khiến Green lỗi | Có thể thực tế cùng `-p`, shared resources, app dependency chung | Audit project/resource ownership trước cleanup, tìm shared external network/volume. |
| Image tag giống nhau nhưng runtime byte khác | Image tag bị rebuild/ghi đè | So container image ID/digest với artifact đã phê duyệt. |
| CI song song thất bại ngẫu nhiên | Project/port reuse, shared runner hoặc cleanup race | Tạo project names độc lập, port allocation phối hợp, test runner isolation. |
| Đĩa host gần đầy dù hai volumes tách biệt | Hai databases + image/build cache + logs cùng chiếm host disk | Đo disk/VM metrics; đặt budget/rotation, không xóa volumes bừa bãi. |
| DNS/network tests cho IP giống nhau | Có thể IP/subnet được reuse trong các namespace tách biệt | Không dùng IP khác nhau làm PASS; inspect network identity và data proof. |
| Dọn project xong còn volume cũ | `down` giữ named volumes theo mặc định | Đúng behavior; kiểm kê retention/backup, không coi là lỗi. |
| `config -q` PASS nhưng source secrets trùng | Cấu hình vẫn hợp lệ về cú pháp | So `SECRET_SOURCE` hiệu lực theo allowlist, chính sách credentials. |
| Health Blue/Green giống nhau nhưng key `shared-check` khác | **Đúng kỳ vọng** | Kết hợp thêm SQL và mount evidence trước khi kết luận PASS. |

### Thứ tự điều tra tránh phá dữ liệu

~~~mermaid
flowchart TD
    A["Hai project hoạt động không đúng?"]
    B["Xác định context, -p,<br/>--env-file, compose.yaml"]
    C["config -q + kiểm tra model<br/>ports, secret, network, volume"]
    D{"Model bảo đảm tách?"}
    E["Sửa model trước khi up<br/>không xóa PGDATA"]
    F["ps/inspect labels, host ports,<br/>Mounts và Networks"]
    G{"Runtime khớp model?"}
    H["up/recreate đúng project<br/>theo kế hoạch"]
    I["HTTP sentinel + SQL trực tiếp<br/>mỗi database"]
    J{"Giá trị khác nhau<br/>và lifecycle độc lập?"}
    K["PASS + evidence + cleanup đúng scope"]
    L["FAIL: chẩn đoán app/DB/secret,<br/>không tự xóa volume"]
    A --> B --> C --> D
    D -->|"Không"| E --> C
    D -->|"Có"| F --> G
    G -->|"Không"| H --> F
    G -->|"Có"| I --> J
    J -->|"Có"| K
    J -->|"Không"| L
~~~

**Chẩn đoán đúng tầng:** Nếu cả hai project trùng host port, sửa nội suy `HOST_PORT` và xác minh runtime. Nếu ports đúng nhưng dữ liệu chéo, kiểm tra DB mounts/networks/credentials. Nếu topology đúng mà API trả dữ liệu sai, kiểm tra code và SQL. Không gọi `down --volumes` để “bắt đầu lại” khi chưa hiểu nguyên nhân.

## 19. Runbook tổng hợp từ chuẩn bị đến nghiệm thu

### Giai đoạn A — Chuẩn bị và kiểm tra cấu hình

1. Xác nhận Docker context/Engine đang chọn, host IP và cổng 18081/18082 không bị chiếm; không can thiệp tài nguyên của người khác.
2. Chuẩn bị đúng một `compose.yaml`, source API/SQL, hai env files và **hai file secret source khác nhau**.
3. Chọn `-p labblue` và `-p labgreen`; không ghi cố định `container_name`, explicit shared names hoặc external resources.
4. Render cả hai models bằng `config -q`/`config`; xác minh project names, host ports, DB không publish và secret paths.
5. Kiểm tra hiện trạng `docker compose ls`/`volume ls`: nếu đã có volume từ lần trước, xác định dữ liệu/backup trước khi thay.
6. Build API image **một lần**, ghi image ID/digest dùng cho cả hai project.

### Giai đoạn B — Triển khai đồng thời

7. `up -d --no-build --wait db api` cho Blue, kiểm tra `ps -a`, health và logs.
8. Giữ Blue chạy, `up` Green với `-p` và env file riêng; kiểm tra `ps -a` cả hai.
9. Xác minh `docker compose port api 8000` và container PortBindings: Blue 18081, Green 18082.
10. Kiểm tra DB không host-published; nội bộ API vẫn dùng `DB_HOST=db`.

### Giai đoạn C — Chứng minh tài nguyên và dữ liệu

11. Kiểm tra Docker labels/mounts/networks: `labblue_db_data` khác `labgreen_db_data`; `labblue_backend` khác `labgreen_backend`.
12. Dùng HTTP tạo `shared-check=blue-owned` trên Blue và `shared-check=green-owned` trên Green.
13. Đọc lại hai giá trị qua HTTP; ghi thêm `blue-private` và `green-private`, xác nhận 404 khi đọc từ project còn lại.
14. Dùng `docker compose exec -T db psql ...` trên **từng project** để so SQL state.
15. Thử duplicate key trong **một** project trả 409, chứng minh uniqueness nằm trong từng database.

### Giai đoạn D — Vòng đời và kết quả

16. Dừng Blue API, xác nhận Green vẫn healthy và trả `green-owned`.
17. `start` Blue API, kiểm tra data cũ còn.
18. `down` Blue **không có `--volumes`**, kiểm tra Green vẫn chạy và Blue volume vẫn còn.
19. `up` Blue lại, xác nhận `blue-owned` tồn tại sau container/network recreation.
20. Chạy lại toàn bộ assertions và lưu biên bản PASS/FAIL, lưu output đã được review/redact.

### Giai đoạn E — Cleanup đúng quyền sở hữu

21. Chỉ sau khi lưu evidence, dùng `down` cho đúng hai projects nếu không còn nhu cầu phục vụ.
22. Quyết định xử lý named volumes theo **retention/backup policy riêng**. Không tự xóa dữ liệu vì bài học kết thúc.
23. Giữ image/build artifact nếu cần tái hiện cùng version; không dùng global `docker system prune -a --volumes` trên shared host.
24. Ghi rõ những gì chưa được chứng minh, ví dụ không có test multi-host security isolation hoặc PostgreSQL HA.

## 20. Mẫu biên bản nghiệm thu có bằng chứng

Không dùng một dòng “OK, chạy hai project rồi” làm kết quả. Biên bản tốt tách **điều kiện thiết kế** và **quan sát thực tế**.

~~~text
EXERCISE_ID: two-compose-projects-lab
DATE_UTC: [thời điểm kiểm thử]
DOCKER_CONTEXT: [engine/context]
COMPOSE_VERSION: [version thực tế]
IMAGE_API_ID_OR_DIGEST: [image ID/digest thực tế]
COMPOSE_REVISION: [commit/version config]

PROJECT_BLUE: labblue
ENV_BLUE: env/blue.env
BLUE_HOST_ENDPOINT: 127.0.0.1:18081
BLUE_DB_VOLUME: [volume name/source đã inspect]
BLUE_NETWORK: [network name/labels đã inspect]
BLUE_SECRET_SOURCE: [đường dẫn source, KHÔNG ghi mật khẩu]

PROJECT_GREEN: labgreen
ENV_GREEN: env/green.env
GREEN_HOST_ENDPOINT: 127.0.0.1:18082
GREEN_DB_VOLUME: [volume name/source đã inspect]
GREEN_NETWORK: [network name/labels đã inspect]
GREEN_SECRET_SOURCE: [đường dẫn source, KHÔNG ghi mật khẩu]

CHECKS:
  - distinct_project_labels: PASS/FAIL
  - distinct_host_ip_port_tcp: PASS/FAIL
  - db_has_no_published_host_port: PASS/FAIL
  - distinct_backend_networks: PASS/FAIL
  - distinct_pgdata_volume_sources: PASS/FAIL
  - distinct_secret_sources: PASS/FAIL
  - both_api_db_healthy: PASS/FAIL
  - shared_check_blue_is_blue_owned: PASS/FAIL
  - shared_check_green_is_green_owned: PASS/FAIL
  - cross_project_private_keys_return_404: PASS/FAIL
  - SQL_rows_match_HTTP_in_each_project: PASS/FAIL
  - stop_blue_does_not_interrupt_green: PASS/FAIL
  - down_up_blue_preserves_blue_records: PASS/FAIL

RESULT: PASS/FAIL
UNVERIFIED: [điều chưa thử, không đoán]
BLOCKERS: [lỗi và bằng chứng có liên quan]
NEXT_ACTION: [owner/việc cần sửa]
~~~

**Tên project và volume là metadata, không phải credential.** Dù vậy, biên bản có thể chứa topology và đường dẫn nội bộ, nên lưu đúng phạm vi quyền. Không lưu các mật khẩu hoặc file secret contents vào báo cáo.

### Tại sao bằng chứng phải có cả kết quả âm?

Nếu `green-private` trả 404 ở Blue và `blue-private` trả 404 ở Green, ta không chỉ chứng minh **đọc được dữ liệu đúng**, mà còn chứng minh ở thời điểm test **không nhìn thấy fixture độc quyền của project còn lại** qua API. Khi kết hợp SQL và mount identities, kết quả âm làm bằng chứng isolation mạnh hơn.

Còn nếu chỉ test `GET /health` và cùng nhận 200, bạn mới chứng minh API/DB tối thiểu đang sẵn sàng, **chưa hề kiểm tra sai ranh giới dữ liệu**.

## 21. Checklist tự đánh giá trước khi kết luận PASS

~~~text
[ ] Cùng một compose.yaml đã được dùng cho cả labblue và labgreen.
[ ] Hai lệnh deploy dùng -p labblue / -p labgreen khác nhau.
[ ] env/blue.env và env/green.env được kiểm tra sau nội suy.
[ ] Hai host published TCP ports khác nhau, bind loopback đúng yêu cầu.
[ ] PostgreSQL service không publish host port.
[ ] Không có container_name cố định.
[ ] Không có volume/network external hoặc explicit global name gây share.
[ ] Không có bind mount chung vào PGDATA directory.
[ ] Hai file secret source là khác nhau và được cấp đúng project.
[ ] Không in password vào env, logs, HTTP response hoặc report.
[ ] Có đúng các service api, db trong mỗi project và đều healthy.
[ ] API Blue/Green có cùng image ID/digest theo chủ đích.
[ ] Container labels com.docker.compose.project là hai giá trị khác.
[ ] Named volume DB source của Blue khác Green.
[ ] Backend network identity/labels của Blue khác Green.
[ ] API Blue chỉ gắn network của Blue; API Green chỉ gắn mạng của Green.
[ ] Hai API đều DB_HOST=db trên network tương ứng, không pin container IP.
[ ] GET /info trả đúng project label, không in secrets.
[ ] Ghi cùng record_key=shared-check nhưng hai value khác nhau.
[ ] Blue GET/SQL trả blue-owned, Green GET/SQL trả green-owned.
[ ] blue-private chỉ tồn tại trong Blue, green-private chỉ trong Green.
[ ] Cross-project private keys trả 404 ở project đối diện.
[ ] Duplicate key trong cùng DB bị kiểm soát bởi primary key.
[ ] Stop API Blue không làm Green ngừng hoặc mất dữ liệu.
[ ] Down Blue không xóa volume theo mặc định, re-up vẫn đọc dữ liệu Blue.
[ ] Không dùng down --volumes hoặc global prune để "reset" tình huống lỗi.
[ ] Không coi tên service trùng là DNS conflict khi network tách biệt.
[ ] Không coi project names là security boundary tuyệt đối của Docker host.
[ ] Có bản ghi expected/actual, commands và PASS/FAIL sau diễn tập.
~~~

Nếu một bước thất bại, hãy ghi **FAIL cho tiêu chí đó** và điều tra. Không xóa DB volume để tạo trạng thái “sạch” rồi kết luận thiết kế hiện tại đúng. Dữ liệu bền vững là điều kiện cần được kiểm thử, không phải chướng ngại nên loại bỏ.

## 22. Bài tập thực hành theo mức độ

**Bài 1 — Mô hình project.** Vì sao cùng một `compose.yaml` có thể tạo hai container `api` và hai container `db` nhưng vẫn hoạt động đồng thời? `-p` tác động tới những tài nguyên nào?

**Bài 2 — Port nội bộ và host.** Hai API đều listen `0.0.0.0:8000` trong container. Vì sao vẫn có thể publish `127.0.0.1:18081` và `127.0.0.1:18082` trên host?

**Bài 3 — Dựng file lab.** Tạo API Dockerfile, Python app, SQL schema, Compose YAML, hai env files và hai file secret; kiểm tra không commit plaintext secrets.

**Bài 4 — Preflight.** Chạy `config -q` và `config` cho từng project. Liệt kê chính xác host port, secret source, project name và volume/network keys của Blue/Green.

**Bài 5 — Image dùng chung.** Build API image một lần, lưu image ID. Vì sao việc Green dùng cùng image ID không có nghĩa Green dùng chung DB data?

**Bài 6 — Hai projects đồng thời.** Khởi động Blue rồi Green, không dừng Blue. Dùng `docker compose ls` và `ps -a` để chỉ ra bốn containers thuộc hai project names.

**Bài 7 — Không trùng port.** Dùng `docker compose port api 8000` và inspect PortBindings. Bằng chứng nào cho thấy Blue/Green không dùng cùng host IP/port/protocol?

**Bài 8 — DB không publish.** Phân biệt `EXPOSE 5432` của image với một published port trong Compose. Vì sao hai PostgreSQL cùng port 5432 bên trong không conflict?

**Bài 9 — Network labels.** Dùng `docker network inspect` cho hai backend networks. Project labels nào khác nhau? Vì sao không nên chỉ so IP cấp động?

**Bài 10 — Volume labels.** Dùng `docker volume inspect` và DB container Mounts. Vì sao cùng container target `/var/lib/postgresql/data` không có nghĩa cùng data directory?

**Bài 11 — Shared record_key.** POST `shared-check` với `blue-owned` và `green-owned`, sau đó GET từ hai endpoints. Giải thích ý nghĩa của hai response khác nhau.

**Bài 12 — SQL evidence.** Dùng `docker compose exec -T db psql` ở từng project. Kiểm tra value của `shared-check` và so với HTTP response.

**Bài 13 — Private fixtures.** Tạo `blue-private` và `green-private`. Vì sao đọc chéo phải trả 404? Đây là phép thử gì so với happy path?

**Bài 14 — Duplicate key.** POST trùng `shared-check` lần hai trên Blue. Kỳ vọng code 409, liên quan gì tới primary key uniqueness trong từng DB?

**Bài 15 — Stop một project.** `stop api` Blue rồi gọi Green `/health` và `/records/shared-check`. Điều này kiểm tra độc lập về phạm vi nào?

**Bài 16 — Volume persistence.** `down` Blue, xác minh `labblue_db_data` vẫn tồn tại; `up` lại Blue. Tại sao dữ liệu `blue-owned` còn?

**Bài 17 — Project name sai.** Giả sử hai lần `up` đều không có `-p` trong cùng thư mục. Vì sao Green có thể recreate Blue chứ không tạo project thứ hai?

**Bài 18 — Host port collision.** Render Green với `HOST_PORT=18081` mà không `up`. Vì sao `config -q` có thể PASS dù khi chạy song song sẽ conflict?

**Bài 19 — Volume explicit name.** Nếu khai báo `db_data: {name: shared_db}` ở cả hai project, cách đặt tên volume thay đổi thế nào? Vì sao không thử cho hai PostgreSQL ghi chung PGDATA?

**Bài 20 — Bind mount.** Đổi named volume thành `./data:/var/lib/postgresql/data` ở cả hai projects. Dù `-p` khác nhau, dữ liệu có thể trùng vì nguyên nhân gì?

**Bài 21 — `container_name`.** Nếu cả hai service `db` khai báo `container_name: postgres_db`, Docker Engine có cho phép cả hai containers cùng tồn tại với một tên không? Có ảnh hưởng scaling không?

**Bài 22 — External network.** Cả hai projects attach `shared-backend`. Phạm vi service discovery/network connectivity khác lab gốc thế nào?

**Bài 23 — Secrets.** Hai projects dùng cùng target `/run/secrets/db_password` nhưng source files khác nhau. Điều này có nghĩa file password thực được chia sẻ hay chỉ tên target giống nhau?

**Bài 24 — Secret rotation.** Green volume đã có PGDATA với password cũ, bạn thay source secret file. Vì sao PostgreSQL role password không tự đổi? Cần làm gì để đồng bộ mà không xóa data?

**Bài 25 — DNS service name.** Cả hai API có `DB_HOST=db`. Tại sao Blue không bắt buộc phải gọi `labblue-db-1`? Vì sao `DB_HOST=localhost` là sai trong API container?

**Bài 26 — CI parallelism.** Hai CI jobs dùng project names khác nhau nhưng cả hai publish `127.0.0.1:18081`. Đề xuất cách cấp port hoặc chạy tests nội bộ mà không publish.

**Bài 27 — Runtime khác model.** Bạn sửa `HOST_PORT` trong env file rồi chỉ chạy `docker compose restart api`. Vì sao container có thể vẫn giữ mapping cũ? Lệnh nào cần để áp dụng model mới?

**Bài 28 — Python verification.** Chạy `verify_isolation.py`. Tại sao script chỉ đọc HTTP phải được bổ sung SQL, volume, network và port inspections?

**Bài 29 — Security scope.** Liệt kê ít nhất ba cách hai Compose projects trên cùng host vẫn có thể tác động lẫn nhau dù network/volume riêng (disk, Engine quyền quản trị, host port, shared mounts hoặc external services).

**Bài 30 — Runbook nghiệm thu.** Soạn biên bản có project labels, image ID, two host endpoints, two volume sources, two networks, two secret source paths, HTTP/SQL assertions, lifecycle persistence và các tiêu chí PASS/FAIL.

**Bài 31 — Sửa lỗi data chéo.** API Blue trả `green-owned` mặc dù nhãn `PROJECT_LABEL=blue`. Lập quy trình kiểm tra SQL target, `DB_HOST`, network, volume source và external DB references **không làm mất dữ liệu**.

**Bài 32 — Khôi phục khi lỡ xóa volume.** Nếu một người chạy `down --volumes` cho Blue trong khi Green vẫn chạy, điều gì xảy ra với dữ liệu Blue và Green? Cần backup/restore riêng thế nào nếu Blue chứa dữ liệu quan trọng?

**Bài 33 — Nâng cấp API chung.** Hai projects dùng cùng local image tag. Một người rebuild tag ấy từ source mới, rồi chỉ recreate Green. Vì sao Blue đang chạy có thể dùng image ID cũ còn Green dùng image ID mới dù tag text giống nhau?

**Bài 34 — Tái chạy bài trên volume cũ.** `POST shared-check` trả 409 từ lần trước. Làm sao dùng một key mới có thể truy vết mà vẫn chứng minh **hai values khác nhau trên cùng key** ở hai projects, không reset PGDATA?

**Bài 35 — Bảo trì multi-project.** Muốn tắt Green mà giữ Blue và giữ khả năng chạy lại Green, viết các lệnh `ps`/`down`/`up` có `-p`/`--env-file` phù hợp. Vì sao `docker system prune -a --volumes` không phải bước cleanup hợp lệ?

**Tiêu chí đạt:** bạn chạy được hai Compose projects đồng thời từ cùng file với **project names, host ports, networks, named volumes và secret source paths tách biệt**; chứng minh qua **container labels/PortBindings/Mounts/Networks**, HTTP và SQL rằng cùng `record_key` có hai values khác nhau, private records không đọc chéo, và stop/down/up một project không làm mất data hay dừng project còn lại. Bạn cũng phát hiện được lỗi cấu hình bằng preflight thay vì tạo port conflict hoặc để hai PostgreSQL dùng chung PGDATA.

## 23. Ghi nhớ

**Hai project Docker Compose độc lập không cần tên service hay port container khác nhau.** Ta có thể dùng cùng `compose.yaml` và cùng image API, cho cả hai service `api` listen 8000 và hai DB listen 5432, miễn là **project names** được phân biệt, **host ports** được cấp riêng, và **named volumes/networks** không bị biến thành tài nguyên global dùng chung ngoài ý định. Trong lab, `-p labblue`/`-p labgreen` tạo backend networks và `db_data` riêng; `--env-file` chọn `18081`/`18082`, project label và secret source tương ứng.

Bằng chứng mạnh nhất không phải hai HTTP 200 mà là **hai container/project labels đúng, hai PortBindings khác nhau, hai DB volume sources khác nhau, hai backend networks khác nhau và cùng khóa `shared-check` được lưu với `blue-owned`/`green-owned` tương ứng** — kiểm chứng qua cả API lẫn SQL. Stop/down/up Blue không được làm Green dừng; `down` mặc định giữ named volume nên dữ liệu Blue vẫn còn sau khi dựng lại.

Cuối cùng, `container_name` cố định, external/explicit shared volume, bind PGDATA chung, shared network và trùng host port đều có thể phá giả định độc lập. **Không thực hiện các thử nghiệm phá dữ liệu để chứng minh lỗi**; hãy render/inspect model và dùng assertions an toàn. Không dùng `down --volumes` hoặc global prune để sửa sai project, vì dữ liệu PostgreSQL có thể mất. Sự độc lập theo Compose là **tách tài nguyên/vòng đời trong cùng Docker host**, không thay thế security isolation, backup, quyền quản trị Engine hoặc orchestration cho hệ thống nhiều host.






