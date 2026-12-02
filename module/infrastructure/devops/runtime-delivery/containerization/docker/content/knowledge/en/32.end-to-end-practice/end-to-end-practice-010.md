# Chạy ứng dụng cùng cơ sở dữ liệu bằng Docker Compose

Một API chạy tốt bằng `docker run` trên laptop nhưng liên tục báo `connection refused` khi chuyển sang Docker Compose. Developer đã khởi động PostgreSQL, ứng dụng và database đều xuất hiện trong `docker ps`, song API vẫn không lưu được dữ liệu. Sau khi đổi `localhost` thành `db`, ứng dụng kết nối được; tuy nhiên một lần `docker compose down -v` lại khiến mọi bản ghi biến mất. Khi chạy lại trên máy đồng nghiệp, mật khẩu database bị lộ trong `compose.yaml`, container chạy bằng tài khoản có đặc quyền cao và không có cách kiểm chứng dữ liệu vẫn tồn tại sau khi recreate ứng dụng.

Đây là lý do một bài thực hành tổng hợp cần đi xa hơn việc viết hai khai báo service. **Docker Compose phải kết nối ứng dụng và database qua mạng nội bộ, quản lý cấu hình và quyền truy cập, đợi hệ thống đủ sẵn sàng, giữ dữ liệu trong volume, cung cấp quy trình backup/restore và có bằng chứng kiểm chứng từ phía client.**

Bài thuộc chương **Thực hành tổng hợp** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, vận dụng kiến thức Docker Engine, image/container, mạng, volume, Dockerfile, BuildKit, Compose, kiểm soát tài nguyên và bảo mật chuỗi cung ứng để xây dựng một ứng dụng nhỏ nhưng có quy trình vận hành rõ ràng.

**Bài thực hành chính:** một **Notes API** viết bằng Python standard library, dùng driver Psycopg để truy cập **PostgreSQL 17**, được chạy cùng database qua Docker Compose. API có `GET /live`, `GET /ready`, `GET /version`, `GET /notes`, `POST /notes`. Một service migration chạy một lần để tạo bảng và cấp quyền cho database role của ứng dụng. Database không publish port ra host; API chỉ được publish tới `127.0.0.1:18090`. Hai mật khẩu demo được cấp bằng file-backed Compose secrets; dữ liệu nằm trong named volume. Ta sẽ thử tạo note, kiểm tra SQL, recreate API, backup database và phục hồi trên một **Compose project riêng**.

Sau bài này, người học cần làm được:

1. Hiểu vai trò của API, PostgreSQL, Compose project, service, DNS, bridge network và named volume.
2. Tạo Dockerfile multi-stage dùng BuildKit, đóng gói ứng dụng Python không chạy bằng root.
3. Phân tách quyền database administrator dùng lúc khởi tạo với quyền `SELECT/INSERT` của ứng dụng.
4. Dùng Compose file secrets thay vì hardcode mật khẩu vào image hoặc YAML.
5. Dùng healthcheck và `depends_on` đúng phạm vi, không coi `running` là `ready`.
6. Chứng minh dữ liệu vẫn còn sau khi **recreate API**, nhưng hiểu vì sao xóa volume có thể gây mất dữ liệu.
7. Sao lưu PostgreSQL bằng công cụ database-native, xác minh checksum và restore có kiểm soát vào project tách biệt.
8. Đọc logs, inspect trạng thái và xử lý các lỗi network, authentication, migration, storage, resource limits và port.
9. Đưa ra khác biệt giữa lab một Docker host và hệ thống production cần backup, HA, monitoring, security, deploy/rollback.

## 1. Kết quả đích: một ứng dụng nhiều service có bằng chứng

```mermaid
flowchart TD
    CLI["Client trên Docker host"] -->|"127.0.0.1:18090"| API["api: Python HTTP :8000"]
    API -->|"DNS db:5432 qua backend bridge"| PG["db: PostgreSQL :5432"]
    PG --> VOL["pgdata: named volume"]
    MIG["migrate: one-off schema + DB role"] -->|"DB admin credentials"| PG
    ADMIN["File-backed Compose secret: db_admin_password"] --> MIG
    ADMIN --> PG
    APPSECRET["File-backed Compose secret: db_app_password"] --> MIG
    APPSECRET --> API
    COMPOSE["compose.yaml"] --> API
    COMPOSE --> PG
    COMPOSE --> MIG
```

**Hai đường kết nối khác nhau:**

- Người dùng thử nghiệm → API: `http://127.0.0.1:18090` từ **Docker host**.
- API container → DB: `db:5432` qua network do Compose tạo.

**Không có đường truy cập database trực tiếp từ host** trong cấu hình mẫu vì service `db` không khai báo `ports:`. Docker internal service DNS cho phép API dùng tên `db`, không cần IP container cố định.

## 2. Những gì bài lab này có và không có

| Có trong lab | Không tự có trong lab |
| --- | --- |
| Compose nhiều services trên một Engine | High availability khi Docker host bị mất |
| PostgreSQL với named volume | Replication/multi-host storage |
| BuildKit multi-stage cho Python API | Artifact signature/provenance/registry phát hành |
| File-backed Compose secrets | Secret manager/KMS và rotation automation |
| Healthcheck của DB và API | External LB tự rút backend unhealthy |
| Một service migration hoàn tất rồi mới chạy API | Hệ thống schema migrations production theo version |
| Database role riêng cho app | Đầy đủ tenant isolation/DB policy production |
| Endpoint API có giới hạn body/SQL parameters | Authorization/TLS/rate limiting cho Internet |
| `pg_dump` + restore vào project khác | PITR tự động với WAL/replica |
| Loopback host port và bridge network | Bảo đảm isolation với host/docker administrators |

Mục tiêu là **đọc hiểu và thực hành end-to-end đúng**, đồng thời biết những phần phải bổ sung trước khi triển khai production.

## 3. Điều kiện bắt buộc và phạm vi an toàn

Chỉ làm trên **Docker Engine/VM thử nghiệm riêng, được quyền quản trị**, không đặt trên host production hoặc shared CI runner. Những lệnh sau tạo image, containers, volumes, network, file mật khẩu demo và dữ liệu database.

Yêu cầu:

- Docker Engine hỗ trợ Linux containers, Docker Compose plugin hiện đại.
- Có thể tải `python:3.12-slim` và `postgres:17-alpine`.
- Máy có đủ CPU, disk và RAM cho build Python dependencies cùng PostgreSQL. Cần tính đến overhead của Docker Desktop VM nếu dùng Desktop.
- Shell POSIX/Bash, `curl`, `openssl`, `sha256sum` trên máy thực hành. Windows PowerShell cần cú pháp tạo file/biến môi trường tương đương.
- Host TCP port `18090` và `18091` chưa bị dùng; bản lab chỉ bind loopback.
- Project names `compose-notes-lab`, `notes-restore` chưa thuộc project của người khác.
- Chưa có tài nguyên nào cần giữ với names dự kiến; khi nghi ngờ, đổi tên project/ports và kiểm tra trước khi chạy.
- Không lưu dữ liệu khách hàng, access tokens hoặc credentials thật trong source/lab.
- Không chạy `docker system prune`, `docker volume prune`, `docker compose down -v` hay xóa named volume khi chưa xác định phạm vi.

**Đặc biệt:** `$PWD` trong lệnh tạo file phía dưới là shell trên máy thực hành. Nếu Docker CLI đang trỏ đến daemon từ xa, file-based Compose secrets và bind paths có những điều kiện truy cập khác; không copy nguyên bài sang remote production host mà chưa kiểm tra đường dẫn và quyền.

## 4. Kiểm tra Docker context để tránh chạy sai host

Trước mọi thao tác:

```bash
docker context show
docker version
docker compose version
docker compose ls
```

`docker context show` cho biết CLI đang nói chuyện với daemon nào. Một context remote hoặc Docker Desktop VM không nhất thiết có cùng filesystem, địa chỉ mạng hay volume như terminal hiện tại.

Trong lab mới, có thể kiểm tra các project/tài nguyên dự kiến:

```bash
docker ps -a --filter label=com.docker.compose.project=compose-notes-lab
docker volume ls --filter label=com.docker.compose.project=compose-notes-lab
docker ps -a --filter label=com.docker.compose.project=notes-restore
```

Nếu kết quả cho thấy resource thuộc người khác hoặc bài cũ chưa dọn, **không ghi đè hoặc xóa**. Dùng tên khác và cập nhật các ví dụ tương ứng.

## 5. Cấu trúc thư mục thực hành

Tạo một directory mới chỉ chứa mã và cấu hình của lab:

```text
compose-notes-lab/
├── .dockerignore
├── Dockerfile
├── requirements.txt
├── app.py
├── migrate.py
├── compose.yaml
├── secrets/
│   ├── db_admin_password.txt
│   └── db_app_password.txt
└── backups/
    └── (tạo khi làm bài sao lưu)
```

Các file thực hành được minh họa đầy đủ dưới đây. Để tránh lưu credentials vào source control, nếu project được quản lý bởi Git, phải tạo `.gitignore` thích hợp **trước khi commit**:

```gitignore
secrets/
backups/
.env
.env.*
__pycache__/
*.pyc
```

`.gitignore` không ngăn Docker build gửi một file vào build context; vì vậy cần thêm `.dockerignore`.

## 6. `.dockerignore`: không gửi secrets hay dữ liệu backup cho builder

Nội dung `.dockerignore`:

```dockerignore
.git
.gitignore
.env
.env.*
secrets/
backups/
__pycache__/
*.pyc
*.log
.venv/
```

**Lợi ích:**

1. Không gửi file chứa mật khẩu demo vào build context.
2. Không vô tình đưa `pg_dump` hoặc dữ liệu database vào Docker image layers.
3. Không làm cache invalidation vì các file backup hoặc môi trường local thay đổi.
4. Giảm thời gian build và kích thước dữ liệu context.

`.dockerignore` **không phải một công cụ quét secret**. Nếu code trong `app.py` hardcode mật khẩu thì builder vẫn có thể chứa mật khẩu ấy; phải review source, Dockerfile, build args và intermediate layers riêng.

## 7. Tạo hai password files cho PostgreSQL

Trong thư mục lab trên **Linux/POSIX shell**:

```bash
mkdir -p secrets backups
chmod 700 secrets
openssl rand -hex 24 > secrets/db_admin_password.txt
openssl rand -hex 24 > secrets/db_app_password.txt
chmod 444 secrets/db_admin_password.txt secrets/db_app_password.txt
```

Ở đây:

- Directory `secrets/` trên Linux host được hạn chế quyền traversal bằng `0700`, giảm khả năng user khác đọc file.
- Files dùng `0444` **chỉ trong lab cô lập** để container process chạy nonroot đọc được khi Compose file-secret được bind mount. Trên host, directory `0700` vẫn hạn chế user khác đi vào.
- Database admin và application có **hai mật khẩu khác nhau**, không ghi giá trị vào YAML, Dockerfile hay logs.
- Docker admin/host root vẫn có thể truy cập file/mount; permissions của host filesystem không thay secret manager production.
- File-backed secrets của Docker Compose standalone không tự có đầy đủ bảo đảm mã hóa, replication hay quyền phân phối của Docker Swarm secrets.

**Không thực hiện `chmod 444` cho secret production**. Ở production cần secret provider, file ownership/mount permissions hỗ trợ nonroot một cách an toàn, policy rotation và quyền truy cập tối thiểu phù hợp nền tảng. Trên Docker Desktop/Windows, ACL và file mount behavior có thể khác; hãy kiểm tra thực tế.

### Nếu cần tạo lại password demo

Nếu volume PostgreSQL đã được khởi tạo, thay file `db_admin_password.txt` **không tự đổi mật khẩu database role đang tồn tại**. Phải rotate role bằng SQL và quản lý secret version/connection lifecycle. Trong lab mới, tạo passwords **trước lần `docker compose up` đầu tiên**.

## 8. Chọn dependency cho Python API

File `requirements.txt`:

```text
psycopg[binary]==3.2.3
```

Psycopg 3 là PostgreSQL driver cho Python. Mẫu này pin một phiên bản cụ thể để bài học dễ tái lập hơn so với dùng package không có version.

**Trong pipeline production:** cần cập nhật các phiên bản đã được tổ chức kiểm tra, quản lý dependency hashes/lockfile, xem license/CVE và nền tảng wheel tương thích. Mẫu pin ở đây là ví dụ huấn luyện, **không khẳng định đây là phiên bản mới nhất hoặc không có lỗ hổng**.

API HTTP và logic routing dùng **Python standard library**, không yêu cầu framework hay package web bổ sung.

## 9. Dockerfile multi-stage với BuildKit

File `Dockerfile`:

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-slim AS wheels

WORKDIR /build
COPY requirements.txt ./

RUN --mount=type=cache,target=/root/.cache/pip \
    python -m pip wheel \
      --wheel-dir /wheels \
      -r requirements.txt

FROM python:3.12-slim AS runtime

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements.txt ./requirements.txt
COPY --from=wheels /wheels /wheels

RUN python -m pip install \
      --no-index \
      --find-links=/wheels \
      -r requirements.txt \
    && rm -rf /wheels

COPY app.py migrate.py ./

USER 10001:10001
EXPOSE 8000
CMD ["python", "-u", "app.py"]
```

### Phân tích

- Stage `wheels` tải/build wheels theo `requirements.txt`.
- Cache mount của pip giúp builder tái sử dụng tải về khi RUN phải chạy lại.
- Stage runtime chỉ cài từ wheels đã chuẩn bị, không cần build tools.
- `COPY requirements.txt` trước source giúp thay `app.py` không làm dependency stage chạy lại không cần thiết.
- `PYTHONDONTWRITEBYTECODE=1` tránh nhu cầu ghi `__pycache__` khi runtime filesystem read-only.
- `USER 10001:10001` khiến app và migrator không chạy bằng root trong container.
- `EXPOSE 8000` là metadata; bản thân nó **không publish** host port.
- `CMD` dùng exec form để Python là tiến trình chính, dễ nhận signals hơn so với shell wrapper.

**Chú ý:** `FROM python:3.12-slim` là tag có thể đổi. Release production nên pin digest, kiểm tra SBOM/CVE và build/test theo platform mục tiêu. Multi-stage không tự đảm bảo toàn bộ dependencies an toàn.

## 10. Vì sao cần một service migration riêng?

Ứng dụng không nên khởi chạy rồi ngầm `CREATE TABLE` ở mỗi HTTP request. Nếu có hai API replicas cùng chạy, các migration tùy tiện dễ gây race/lock hoặc schema drift.

Trong lab, có một **one-off service `migrate`**:

```text
db starts
  ↓
PostgreSQL pg_isready (healthcheck)
  ↓
migrate kết nối bằng DB admin role
  ↓
Tạo table nếu chưa có, tạo/update app role
  ↓
Cấp đúng quyền SELECT/INSERT cho app role
  ↓
migrate exit 0
  ↓
api mới bắt đầu khởi chạy
```

Đây là migration tối giản để minh họa orchestration. **Production cần migration versioning**, kiểm tra tương thích ngược, migration locks và review các thay đổi schema; `CREATE TABLE IF NOT EXISTS` không chứng minh cấu trúc một table cũ đúng với kỳ vọng.

## 11. File `migrate.py`: khởi tạo schema và role ít quyền hơn

Nội dung `migrate.py`:

```python
import os
from pathlib import Path

import psycopg
from psycopg import sql


def password_from(path):
    value = Path(path).read_text(encoding="utf-8").strip()
    if not value:
        raise ValueError("password file is empty")
    return value


HOST = os.environ.get("DB_HOST", "db")
PORT = int(os.environ.get("DB_PORT", "5432"))
DB_NAME = os.environ.get("DB_NAME", "notesdb")
ADMIN_USER = os.environ.get("DB_ADMIN_USER", "notes_admin")
APP_USER = os.environ.get("DB_APP_USER", "notes_app")

ADMIN_PASSWORD = password_from(
    os.environ["DB_ADMIN_PASSWORD_FILE"]
)
APP_PASSWORD = password_from(
    os.environ["DB_APP_PASSWORD_FILE"]
)

with psycopg.connect(
    host=HOST,
    port=PORT,
    dbname=DB_NAME,
    user=ADMIN_USER,
    password=ADMIN_PASSWORD,
    connect_timeout=5,
) as conn:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT 1 FROM pg_roles WHERE rolname = %s",
            (APP_USER,),
        )
        if cur.fetchone() is None:
            cur.execute(
                sql.SQL("CREATE ROLE {} LOGIN").format(
                    sql.Identifier(APP_USER)
                )
            )

        cur.execute(
            sql.SQL(
                "ALTER ROLE {} WITH LOGIN PASSWORD {}"
            ).format(
                sql.Identifier(APP_USER),
                sql.Literal(APP_PASSWORD),
            )
        )

        cur.execute("""
            CREATE TABLE IF NOT EXISTS public.notes (
                id BIGSERIAL PRIMARY KEY,
                body TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                CONSTRAINT notes_body_length
                    CHECK (
                        char_length(btrim(body))
                        BETWEEN 1 AND 200
                    )
            )
        """)

        cur.execute(
            sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                sql.Identifier(DB_NAME),
                sql.Identifier(APP_USER),
            )
        )
        cur.execute(
            sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(
                sql.Identifier(APP_USER)
            )
        )
        cur.execute(
            sql.SQL(
                "GRANT SELECT, INSERT ON TABLE public.notes TO {}"
            ).format(sql.Identifier(APP_USER))
        )
        cur.execute(
            sql.SQL(
                "GRANT USAGE, SELECT "
                "ON SEQUENCE public.notes_id_seq TO {}"
            ).format(sql.Identifier(APP_USER))
        )

print("migration completed", flush=True)
```

### Các điểm quan trọng

1. Chỉ `migrate` có **admin password**. API chỉ nhận app password.
2. Role `notes_app` được tạo nếu chưa tồn tại và mật khẩu được đồng bộ từ secret file.
3. `sql.Identifier` và `sql.Literal` xử lý identifiers/literals theo cơ chế escaping của Psycopg; không nối thẳng untrusted strings để tạo SQL.
4. Table chứa `id`, `body`, `created_at`, và constraint độ dài `body`.
5. App role có quyền `CONNECT`, `USAGE` schema, `SELECT/INSERT` trên table và `USAGE/SELECT` trên sequence.
6. App **không** được cấp quyền `CREATE TABLE`, `DROP TABLE`, `DELETE` hoặc `UPDATE` trong mẫu này.
7. Context manager kết thúc thành công thì commit transaction; khi SQL lỗi, migrator kết thúc khác 0 và API bị chặn bởi dependency completion condition.

**Giới hạn:** Lab không dùng migration framework/locking, chưa quản lý schema version hoặc rotate credentials theo vòng đời; app role grants có thể cần mở rộng khi chức năng mới xuất hiện.

## 12. API dùng PostgreSQL, không truy cập `localhost` của database

File `app.py`:

```python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import psycopg
from psycopg.rows import dict_row


RELEASE = os.environ.get("APP_RELEASE", "lab-v1")
READ_ONLY = os.environ.get("APP_READ_ONLY", "0") == "1"


def db_connection():
    password = Path(
        os.environ["DB_PASSWORD_FILE"]
    ).read_text(encoding="utf-8").strip()

    return psycopg.connect(
        host=os.environ.get("DB_HOST", "db"),
        port=int(os.environ.get("DB_PORT", "5432")),
        dbname=os.environ.get("DB_NAME", "notesdb"),
        user=os.environ.get("DB_USER", "notes_app"),
        password=password,
        connect_timeout=3,
    )


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        body = (
            json.dumps(
                payload,
                ensure_ascii=False,
                sort_keys=True,
            ) + "\n"
        ).encode("utf-8")
        self.send_response(status)
        self.send_header(
            "Content-Type",
            "application/json; charset=utf-8",
        )
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]

        if path == "/live":
            return self.send_json(200, {"live": True})

        if path == "/version":
            return self.send_json(
                200, {"release": RELEASE}
            )

        if path == "/ready":
            try:
                with db_connection() as conn:
                    with conn.cursor() as cur:
                        cur.execute(
                            "SELECT to_regclass('public.notes')"
                        )
                        if cur.fetchone()[0] is None:
                            return self.send_json(
                                503, {"ready": False}
                            )
            except (psycopg.Error, OSError, ValueError):
                return self.send_json(
                    503, {"ready": False}
                )

            return self.send_json(
                200, {"ready": True}
            )

        if path == "/notes":
            try:
                with db_connection() as conn:
                    with conn.cursor(
                        row_factory=dict_row
                    ) as cur:
                        cur.execute("""
                            SELECT id, body, created_at
                            FROM public.notes
                            ORDER BY id DESC
                            LIMIT 100
                        """)
                        rows = [
                            {
                                "id": r["id"],
                                "body": r["body"],
                                "created_at":
                                    r["created_at"].isoformat(),
                            }
                            for r in cur.fetchall()
                        ]
            except (psycopg.Error, OSError, ValueError):
                return self.send_json(
                    503, {"error": "database unavailable"}
                )

            return self.send_json(
                200, {"notes": rows, "count": len(rows)}
            )

        return self.send_json(
            404, {"error": "not found"}
        )

    def do_POST(self):
        if self.path != "/notes":
            return self.send_json(
                404, {"error": "not found"}
            )

        if READ_ONLY:
            return self.send_json(
                403, {"error": "read-only recovery"}
            )

        try:
            length = int(
                self.headers.get("Content-Length", "0")
            )
            if length < 1 or length > 1024:
                raise ValueError("invalid request size")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("body must be object")
            note = data.get("body")
            if not isinstance(note, str):
                raise ValueError("body must be string")
            note = note.strip()
            if not 1 <= len(note) <= 200:
                raise ValueError("body length out of range")
        except (
            ValueError,
            UnicodeDecodeError,
            json.JSONDecodeError,
        ):
            return self.send_json(
                400, {"error": "invalid note"}
            )

        try:
            with db_connection() as conn:
                with conn.cursor() as cur:
                    cur.execute(
                        "INSERT INTO public.notes(body) "
                        "VALUES (%s) RETURNING id",
                        (note,),
                    )
                    note_id = cur.fetchone()[0]
        except (psycopg.Error, OSError, ValueError):
            return self.send_json(
                503, {"error": "database unavailable"}
            )

        return self.send_json(
            201, {"id": note_id, "body": note}
        )


if __name__ == "__main__":
    print(
        f"starting notes-api release={RELEASE} "
        f"read_only={READ_ONLY}",
        flush=True,
    )
    server = ThreadingHTTPServer(
        ("0.0.0.0", 8000), Handler
    )
    server.serve_forever()
```

### Vì sao dùng parameterized SQL?

`cur.execute("... VALUES (%s)", (note,))` truyền input cho driver xử lý như **giá trị**, không ghép nội dung user vào SQL string. Không dùng phép nối `"... '" + note + "'"` hoặc f-string để tạo truy vấn có user input.

### Những giới hạn của API lab

- HTTP server standard library không phải ứng dụng production có authentication, TLS, API rate limits, tracing đầy đủ.
- Mỗi request mở kết nối DB mới; production cần pool, connection budgets và resource monitoring.
- `/ready` kiểm tra DB và table nhưng không kiểm tra đầy đủ business invariants.
- `GET /notes` giới hạn 100 records; `count` là số records **được trả về**, không phải tổng tất cả records khi bảng lớn hơn 100.
- `POST` chỉ thêm dữ liệu; không có edit/delete hay user identities.
- `APP_READ_ONLY=1` ngăn API POST trong bài recovery; nó không làm PostgreSQL server hoặc DB role tự thành read-only.
- Chưa có graceful SIGTERM handler hoàn chỉnh; production phải xử lý connection drain và stop grace.
- Exceptions trả message chung để không tiết lộ connection string, password hoặc SQL errors cho client.

## 13. File `compose.yaml`: mô tả toàn bộ stack

Nội dung `compose.yaml`:

```yaml
name: compose-notes-lab

services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: notes_admin
      POSTGRES_DB: notesdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_admin_password
    secrets:
      - db_admin_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test:
        - CMD-SHELL
        - pg_isready -U notes_admin -d notesdb
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 20s
    shm_size: 128mb
    mem_limit: 512m
    restart: unless-stopped
    networks:
      - backend

  migrate:
    image: compose-notes-api:lab
    command: ["python", "-u", "migrate.py"]
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: notesdb
      DB_ADMIN_USER: notes_admin
      DB_ADMIN_PASSWORD_FILE: /run/secrets/db_admin_password
      DB_APP_USER: notes_app
      DB_APP_PASSWORD_FILE: /run/secrets/db_app_password
    secrets:
      - db_admin_password
      - db_app_password
    depends_on:
      db:
        condition: service_healthy
    restart: "no"
    read_only: true
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    networks:
      - backend

  api:
    image: compose-notes-api:lab
    build:
      context: .
      dockerfile: Dockerfile
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: notesdb
      DB_USER: notes_app
      DB_PASSWORD_FILE: /run/secrets/db_app_password
      APP_RELEASE: "lab-v1"
      APP_READ_ONLY: ${APP_READ_ONLY:-0}
    secrets:
      - db_app_password
    depends_on:
      db:
        condition: service_healthy
      migrate:
        condition: service_completed_successfully
    ports:
      - "127.0.0.1:${API_PORT:-18090}:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 15s
    read_only: true
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    pids_limit: 128
    mem_limit: 256m
    restart: unless-stopped
    networks:
      - backend

networks:
  backend:
    driver: bridge

volumes:
  pgdata:

secrets:
  db_admin_password:
    file: ./secrets/db_admin_password.txt
  db_app_password:
    file: ./secrets/db_app_password.txt
```

**Trình tự trọng yếu:** `db` khởi động và được healthcheck, `migrate` tạo table/role rồi exit 0, sau đó `api` được Compose phép khởi động theo `service_completed_successfully`.

### Điều cần kiểm tra trước khi chạy

- Không có database `ports:`: DB không được publish ra host.
- API chỉ bind `127.0.0.1` của Docker host, không phải `0.0.0.0`.
- Named volume `pgdata` giữ database files.
- Image API được tạo bởi `docker compose build api` **trước khi** service `migrate` chạy từ image tag đó.
- `no-new-privileges` và `cap_drop` giúp giảm một số đặc quyền của app/migrator.
- Root filesystem của API/migrator read-only; secret files được mount read-only theo cơ chế Compose.
- Database official image có nhu cầu khởi tạo UID/permissions riêng nên **không áp dụng bừa `read_only: true`** cho `db`.
- `migrate` exit 0 là **trạng thái thành công** của one-off job, không phải service cần tự restart vĩnh viễn.

## 14. Mạng Compose: `db` có nghĩa gì?

Mỗi Compose service có thể được truy cập theo **service name** từ container trên network chung. Khi app gọi:

```text
host=db
port=5432
dbname=notesdb
user=notes_app
```

Docker embedded DNS trong container chuyển tên `db` thành endpoint phù hợp của DB trên network `backend`.

```text
API container network namespace
    ├── localhost:8000 = chính API
    ├── localhost:5432 = không phải PostgreSQL ở container khác
    └── db:5432       = PostgreSQL trên Compose network
```

**`localhost` luôn có nghĩa trong network namespace của tiến trình đang dùng nó.** Vì vậy `DB_HOST=localhost` trong API container là sai cho PostgreSQL service ở container khác, dù `localhost:5432` có thể đúng nếu chạy psql **bên trong chính db container**.

Container IP có thể đổi khi recreate. Không hardcode `172.x.x.x` trong code hoặc config.

## 15. Vì sao chỉ publish API chứ không publish database?

Khi Compose khai báo:

```yaml
ports:
  - "127.0.0.1:18090:8000"
```

bên host Docker, TCP port `18090` được forward tới container API port `8000`. API có thể nghe `0.0.0.0:8000` **trong container**, nhưng host chỉ publish ở loopback.

Database **không** có `ports:`; API vẫn truy cập được `db:5432` qua network nội bộ.

Phân biệt:

- `EXPOSE 8000` trong Dockerfile: metadata tài liệu.
- `ports:` trong Compose: publish tới host.
- `expose:` trong Compose: khai báo port nội bộ/metadata, **không yêu cầu để containers cùng network kết nối** nếu ứng dụng đã lắng nghe.
- `db:5432`: giao tiếp service-to-service qua bridge network, không phải published port.

**Cảnh báo nền tảng:** trên một số Docker Engine cũ hoặc network setup đặc biệt, port bind loopback có thể có hành vi khác kỳ vọng với LAN neighbors. Dùng VM thử nghiệm cô lập và host firewall, không mặc định rằng loopback bind một mình là security perimeter production.

## 16. `depends_on` không thay readiness trong suốt vòng đời

Docker Compose hỗ trợ long-form dependencies như:

```yaml
depends_on:
  db:
    condition: service_healthy
  migrate:
    condition: service_completed_successfully
```

Đây là orchestration **khởi động** trên những phiên bản Compose hỗ trợ:

1. `db` được Docker Engine bắt đầu chạy.
2. Docker healthcheck có thể báo `healthy`.
3. `migrate` chạy một lần.
4. `api` chờ migrator exit 0.

Sau khi API đang chạy, nếu DB mất kết nối:

- Docker Compose không tự dựng transaction recovery logic cho API.
- `depends_on` không tự chuyển traffic sang một backend khác.
- API phải xử lý DB outage/timeouts/retries hợp lý.
- Docker health có thể chuyển `unhealthy` khi `/ready` trả 503.
- Docker Engine **không mặc định restart container chỉ vì unhealthy**.
- App phải tự hỗ trợ reconnect sau khi DB phục hồi.

**`pg_isready` chỉ kiểm tra trạng thái chấp nhận kết nối của PostgreSQL**, không chứng minh app role/password hoặc schema đã đúng. Đây là lý do có thêm migrator và API `/ready`.

## 17. Named volume: nơi dữ liệu sống ngoài writable layer

Dòng:

```yaml
volumes:
  - pgdata:/var/lib/postgresql/data
```

gắn named volume vào PostgreSQL data directory trên image PostgreSQL 17.

Nếu API container bị xóa và tạo lại, database data files vẫn ở volume. Nếu DB container được recreate và được gắn lại đúng volume, dữ liệu cũng có thể được giữ.

**Nhưng:**

- Named volume local nằm trên **Docker Engine host**, không tự copy sang máy khác.
- `docker compose down -v` có thể xóa volume khai báo bởi project, làm mất dữ liệu.
- PostgreSQL files cần được bảo vệ qua backup/replication; volume không phải backup.
- Với PostgreSQL image major version khác, đường data mount/PGDATA và upgrade requirements có thể thay; **đừng đổi từ PostgreSQL 17 sang 18 rồi giữ nguyên mount/path mà chưa xem hướng dẫn chính thức**.
- Nếu project name đổi, Compose có thể tạo một volume **khác, rỗng**, khiến người vận hành tưởng mất dữ liệu.

## 18. Tạo và build: thực thi theo thứ tự có kiểm soát

Trong thư mục lab, trước tiên kiểm tra cấu hình:

```bash
docker compose config
```

Lệnh này parse và nội suy Compose model. Với lab, secret values nằm trong file không được in trong YAML model; nhưng production `docker compose config` **có thể lộ environment values** nếu secrets được cấu hình sai, nên không công khai output.

Kiểm tra kiểu nhanh khi Compose phiên bản hỗ trợ:

```bash
docker compose config -q
```

Sau đó build **API image trước** để cả migrator và API dùng cùng artifact:

```bash
docker compose build api
```

Khởi động:

```bash
docker compose up -d
```

Kiểm tra các services, kể cả migrator đã hoàn tất:

```bash
docker compose ps -a
```

Trạng thái thường thấy ở lab sau khi startup thành công:

```text
db       Up (healthy)
migrate  Exited (0)
api      Up (healthy)
```

Đây là **kết quả kỳ vọng**, không phải output thực đã thu từ một Engine. Thứ tự khởi tạo và thông điệp chi tiết tùy Compose/Engine versions.

### Nếu migrator thoát khác 0

Không bắt API bằng cách bỏ dependency guard. Đọc:

```bash
docker compose logs --tail=100 db
docker compose logs --tail=100 migrate
```

Kiểm tra secret files, DB connectivity, SQL grants, permissions và image availability; **không reset database volume để chữa lỗi login**.

## 19. Xác minh bằng Docker inspect và Compose logs

```bash
docker compose ps -a
docker compose logs --timestamps --tail=100 api
docker compose logs --timestamps --tail=100 db
```

Lấy container ID đúng service:

```bash
docker compose ps -q api
```

Quan sát state/health:

```bash
docker inspect \
  "$(docker compose ps -q api)" \
  --format 'status={{.State.Status}} health={{.State.Health.Status}} image={{.Image}}'
```

Kiểm tra DB:

```bash
docker inspect \
  "$(docker compose ps -q db)" \
  --format 'status={{.State.Status}} health={{.State.Health.Status}}'
```

Nếu API chưa `healthy`, có thể Docker healthcheck vẫn `starting`; xem `.State.Health.Log`, thử API `/ready` và logs thay vì chỉ `sleep` một khoảng cố định rồi tuyên bố thành công.

**Không copy toàn bộ `docker inspect` của môi trường thật lên ticket công khai**: config, paths, environment và labels có thể chứa thông tin nhạy cảm.

## 20. Kiểm tra readiness và phiên bản từ host

Trên Docker host:

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18090/live
```

Kỳ vọng:

```json
{"live":true}
```

Readiness:

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18090/ready
```

Kỳ vọng:

```json
{"ready":true}
```

Phiên bản:

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18090/version
```

Kỳ vọng:

```json
{"release":"lab-v1"}
```

**`/live` trả 200 không chứng minh DB sẵn sàng.** `/ready` kết nối tới PostgreSQL và kiểm tra bảng `notes` tồn tại. Kết quả này phù hợp với lab nhỏ, nhưng production cần probe ít tốn tài nguyên và có thời gian chờ phù hợp SLO.

## 21. Ghi bản ghi qua API

Tạo note đầu tiên:

```bash
curl --fail --show-error \
  --header 'Content-Type: application/json' \
  --request POST \
  --data '{"body":"Hoc Docker Compose"}' \
  http://127.0.0.1:18090/notes
```

Ví dụ kết quả:

```json
{"body":"Hoc Docker Compose","id":1}
```

Tạo note thứ hai:

```bash
curl --fail --show-error \
  --header 'Content-Type: application/json' \
  --request POST \
  --data '{"body":"PostgreSQL luu trong named volume"}' \
  http://127.0.0.1:18090/notes
```

Kỳ vọng id tăng, chẳng hạn `2`.

Đọc danh sách:

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18090/notes
```

Ví dụ:

```json
{
  "count": 2,
  "notes": [
    {
      "id": 2,
      "body": "PostgreSQL luu trong named volume",
      "created_at": "2026-11-30T13:00:00+00:00"
    },
    {
      "id": 1,
      "body": "Hoc Docker Compose",
      "created_at": "2026-11-30T12:59:00+00:00"
    }
  ]
}
```

Timestamps chỉ là **ví dụ hình dạng đầu ra**, không phải dữ liệu của lần chạy thật. `ORDER BY id DESC` khiến bản ghi mới thường xuất hiện trước.

## 22. Kiểm tra validation và SQL injection safety

API chỉ cho phép `body` là chuỗi dài 1–200 ký tự sau `strip`, kích thước HTTP body không vượt 1024 bytes.

### Gửi ghi chú rỗng

```bash
curl --include --max-time 3 \
  -H 'Content-Type: application/json' \
  -d '{"body":"   "}' \
  http://127.0.0.1:18090/notes
```

Kỳ vọng HTTP `400`.

### Gửi một đoạn trông giống SQL

```bash
curl --include --max-time 3 \
  -H 'Content-Type: application/json' \
  -d "{\"body\":\"abc'); DROP TABLE notes; --\"}" \
  http://127.0.0.1:18090/notes
```

Đây là **chuỗi dữ liệu minh họa** được truyền qua parameterized query. Không nên tạo table drop: driver gửi chuỗi dưới dạng value của cột `body`, không phải câu lệnh SQL mới. Trong production vẫn cần security testing, input policies và account least privilege; parameterized SQL không thay những lớp ấy.

### Lưu ý khi dùng shell

Cách quote JSON khác nhau giữa Bash/PowerShell/cmd. Nếu lệnh `curl` lỗi ngay ở terminal trước khi gửi HTTP, kiểm tra quoting trước khi kết luận API lỗi.

## 23. Kiểm chứng DB thực sự chứa dữ liệu

Trong PostgreSQL container có `psql`. Từ host thử:

```bash
docker compose exec db sh -c \
  'PGPASSWORD="$(cat /run/secrets/db_admin_password)" \
   psql -h 127.0.0.1 -U notes_admin -d notesdb \
   -c "SELECT id, body FROM public.notes ORDER BY id;"'
```

Kết quả dự kiến hiển thị các notes đã tạo qua API. Có thể có thêm note chứa câu SQL dạng text nếu bạn đã chạy negative test ở phần trước.

**Không in mật khẩu**: biểu thức `$(cat ...)` cung cấp password qua biến môi trường cho **process `psql`** ở bên trong db container. Nó vẫn là credential của môi trường lab; không sao chép mẫu với superuser credential vào debug tools không được kiểm soát trong production.

Kiểm tra role:

```bash
docker compose exec db sh -c \
  'PGPASSWORD="$(cat /run/secrets/db_admin_password)" \
   psql -h 127.0.0.1 -U notes_admin -d notesdb \
   -c "\du"'
```

Kỳ vọng có `notes_admin` và `notes_app`. App role không nên có thuộc tính superuser hoặc quyền tạo DB/role. **Không suy ra khả năng phân quyền từ tên role**; phải kiểm chứng grants/attributes.

## 24. Chứng minh network DNS: API gọi `db`, không gọi host

Từ API container dùng Python:

```bash
docker compose exec api python -c \
  "import socket; print(socket.gethostbyname('db'))"
```

Docker DNS có thể trả một địa chỉ IP trong mạng bridge do Compose tạo.

So sánh:

```text
db:5432            → service database trong mạng Compose
127.0.0.1:5432     → API container itself, không phải db
127.0.0.1:18090    → API published port trên Docker host
```

Nếu muốn xem networks:

```bash
docker network ls \
  --filter label=com.docker.compose.project=compose-notes-lab
```

Tên network thường có prefix theo project, nhưng cần xem **kết quả thực** thay vì hardcode network name. Cùng một Compose file với project name khác sẽ tạo network scope riêng, giúp tránh các services hai project vô tình truy cập nhau.

## 25. Chứng minh dữ liệu tồn tại khi recreate API

Trước tiên ghi nhận số note:

```bash
curl --fail --show-error \
  http://127.0.0.1:18090/notes
```

Sau đó chỉ recreate **API** trong lab:

```bash
docker compose up -d \
  --no-deps \
  --force-recreate \
  api
```

Lệnh có thể gây **ngắt kết nối ngắn** vì lab chỉ có một API instance. Không sử dụng với production nếu chưa có load balancer và kế hoạch đảm bảo availability.

Đợi API healthy:

```bash
docker compose ps -a
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18090/ready
```

Đọc lại:

```bash
curl --fail --show-error \
  http://127.0.0.1:18090/notes
```

**Kỳ vọng:** những notes được lưu trong PostgreSQL vẫn tồn tại. API container có thể đổi ID, nhưng `db` và `pgdata` không bị xóa.

### Chứng minh điều gì?

- App container writable layer không là nơi lưu ghi chú.
- Data nằm trong DB data directory gắn named volume.
- Docker Compose có thể recreate API mà không cần copy database files vào API image.
- API vẫn resolve `db` qua service discovery sau recreate.

**Chưa chứng minh** sống sót khi cả Docker host/volume bị mất; cần backup và restore.

## 26. Dừng DB có kiểm soát: readiness có thay đổi không?

**Chỉ trong VM lab**, không trên production:

```bash
docker compose stop db
```

Bây giờ API process có thể vẫn `running`, nhưng:

```bash
curl --include --max-time 3 \
  http://127.0.0.1:18090/live
```

có thể trả HTTP `200`, trong khi:

```bash
curl --include --max-time 3 \
  http://127.0.0.1:18090/ready
```

thường trả `503` vì DB không reachable. Docker healthcheck của API có thể chuyển `unhealthy` sau số retries đã cấu hình.

Khôi phục DB:

```bash
docker compose start db
```

Khi Postgres đã ready lại, API có thể reconnect ở các requests tiếp theo vì `db_connection()` mở kết nối mới cho mỗi request. Thử lại:

```bash
docker compose ps -a
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18090/ready
```

Nếu API không phục hồi, xem DB logs, API logs, passwords, network và volume. **Healthcheck không tự restart DB/API chỉ vì dependency đang unhealthy.**

## 27. `restart:` không giải quyết mất dữ liệu và downtime

Cấu hình:

```yaml
restart: unless-stopped
```

giúp Docker Engine khởi động lại container theo policy khi một số điều kiện xảy ra. Nó không:

- Tự thay thế VM/host bị mất.
- Tự sao lưu PostgreSQL hoặc replicate named volume.
- Tự thực hiện failover đa node.
- Tự đợi API business readiness trước khi đưa traffic qua một external LB.
- Tự replay queue messages hoặc rollback DB schema.
- Tự sửa memory leak hoặc secrets sai.
- Bảo đảm mọi transaction in-flight thành công.

Nếu bạn **chủ động stop** bằng `docker compose stop db`, restart behavior có semantics khác với process crash; không mặc định DB tự khởi động lại ngay. `docker compose start db` là bước phục hồi có chủ đích trong lab.

## 28. Secrets: vì sao API không dùng database superuser?

Trước khi migration chạy:

```text
PostgreSQL admin role: notes_admin
    → tạo schema, tạo app role, GRANT

Ứng dụng API: notes_app
    → SELECT/INSERT bảng notes
    → USAGE sequence notes_id_seq
    → không cần CREATE/DROP/ALTER schema
```

Một ứng dụng bị compromise mà chỉ có app role không nên được cấp quyền tạo role, drop database hoặc sửa bảng tùy ý. Đây là một lớp hạn chế blast radius, **không thay authentication/API authorization**.

Trong lab:

- `migrate` có hai secret files, vì cần tạo/sửa app DB role.
- `db` chỉ cần admin password cho khởi tạo/lifecycle theo image entrypoint.
- `api` chỉ cần app password.
- Passwords không được `COPY` vào image.
- Compose secrets là file-mounted data; process có quyền Docker/host root vẫn có thể đọc secret.

**Production nâng cấp:** secret manager hỗ trợ rotation/ACL, hạn chế role theo từng schema, database firewall/TLS/mTLS, audit privilege grants và versioned migrations.

## 29. PostgreSQL official image: init chỉ diễn ra trên data directory mới

Một chi tiết quan trọng: `POSTGRES_USER`, `POSTGRES_DB` và `POSTGRES_PASSWORD_FILE` được PostgreSQL official image dùng trong **quá trình khởi tạo database cluster khi data directory chưa có dữ liệu**.

Sau khi `pgdata` có cluster đã initialized:

- Đổi `POSTGRES_DB` không tự tạo một database mới trên cluster cũ.
- Đổi file `POSTGRES_PASSWORD_FILE` không tự rotate password đã lưu trong PostgreSQL.
- Đổi `POSTGRES_USER` không tự rename existing role.
- Đổi major PostgreSQL image không tự thực hiện major-version data migration.
- Nếu mount nhầm volume mới rỗng, entrypoint có thể khởi tạo cluster mới khiến app trông như mất dữ liệu.

**Đừng xóa volume để “buộc apply environment mới”.** Dùng SQL role/config changes hoặc quy trình upgrade/restore chính thức.

## 30. `docker compose down`, `down -v` và nguy cơ mất dữ liệu

Dừng nhưng giữ data:

```bash
docker compose down
```

Lệnh này thường xóa containers và networks do project tạo nhưng **không xóa named volume theo mặc định**. Khi `up` trở lại với cùng project/volume, PostgreSQL có thể mở cluster đã tồn tại.

Ngược lại:

```bash
docker compose down -v
```

có thể xóa named volumes được khai báo bởi project và các anonymous volumes liên quan, vì thế mất database trong lab.

**Không chạy `down -v` như cách “reset lỗi DB” khi chưa có backup và quyền xóa dữ liệu.** Cũng không dùng `docker volume prune`/`docker system prune --volumes` khi đang điều tra một sự cố stateful.

Để xem volume cụ thể của project:

```bash
docker volume ls \
  --filter label=com.docker.compose.project=compose-notes-lab
```

## 31. Sao lưu database đúng cách: dùng `pg_dump`, không tar nóng data directory

PostgreSQL đang phục vụ giao dịch; copy trực tiếp toàn bộ file trong `/var/lib/postgresql/data` khi nó còn đang ghi **không phải một logical backup có bảo đảm transaction consistency**.

Dùng công cụ database-native như `pg_dump`, kết hợp backup/replication/WAL theo RPO/RTO mục tiêu.

Với lab, tạo một **custom format dump**:

```bash
mkdir -p backups

docker compose exec -T db sh -c \
  'PGPASSWORD="$(cat /run/secrets/db_admin_password)" \
   pg_dump \
     -h 127.0.0.1 \
     -U notes_admin \
     -d notesdb \
     -Fc' \
  > backups/notesdb.dump
```

### Vì sao `-T`?

`docker compose exec -T` tắt pseudo-TTY. Nếu dùng TTY khi redirect stream binary như `pg_dump -Fc`, output có thể bị biến đổi/ảnh hưởng và hỏng archive. Đây là chi tiết quan trọng khi kết nối Docker CLI với binary backup.

### Kiểm tra kết quả

```bash
test -s backups/notesdb.dump
sha256sum backups/notesdb.dump \
  > backups/notesdb.dump.sha256
sha256sum -c backups/notesdb.dump.sha256
```

`test -s` yêu cầu file không rỗng. Checksum giúp phát hiện bytes thay đổi sau khi tạo hash; **chưa chứng minh DB có đủ tất cả transactions mong đợi**.

### Những gì `pg_dump` chưa tự bao gồm

- Cluster-wide users/roles và password management theo phương thức của bạn.
- Các database khác hoặc replication slots.
- Một số global objects/settings cần backup riêng.
- WAL chain cần để PITR ở mốc cụ thể.
- Object storage/queue/external services.
- Secrets/certificates/config vận hành.

Bài đã có `migrate.py` có thể tạo `notes_app` khi dựng môi trường mới. Trong hệ thống thật, cần chính sách backup global roles/extensions và schema migrations tương ứng.

## 32. Kiểm tra archive trước khi restore

PostgreSQL custom dump có metadata có thể liệt kê bằng `pg_restore --list`:

```bash
docker compose exec -T db \
  pg_restore --list \
  < backups/notesdb.dump
```

`pg_restore --list` giúp kiểm tra archive structure nhưng **không thay restore thực**. Có thể xem tables/constraints/sequence/data entries, nhưng nếu source DB đã thiếu records thì archive vẫn có thể hợp lệ về cấu trúc.

Một số câu hỏi cần trả lời:

- Dump thuộc database/release nào?
- Có đúng bảng `public.notes` và sequence?
- Kích thước có phù hợp số records?
- Có warning/error trong job backup?
- Có role/extension dependency cần dựng trước?
- Archive hash có khớp manifest đã được bảo vệ?
- Có đáp ứng RPO được phê duyệt hay không?

**Không lưu `notesdb.dump` trên cùng ổ đĩa host như bản backup duy nhất ở production**. Di chuyển tới storage tách failure domain, mã hóa và kiểm soát quyền.

## 33. Phục hồi vào một Compose project riêng

Bài tập này **không restore đè** volume primary. Ta dùng `notes-restore` làm Compose project mới, vì Compose tự tạo network và volume riêng theo project name khi không khai báo volume name cố định.

Sơ đồ:

```text
Project compose-notes-lab
  api :18090
  db  → compose-notes-lab_pgdata  (giữ nguyên)

Project notes-restore
  api :18091
  db  → notes-restore_pgdata      (mới)
```

Cần kiểm tra các project names chưa thuộc người khác:

```bash
docker compose ls
docker volume ls --filter label=com.docker.compose.project=notes-restore
```

Nếu có tài nguyên không rõ owner, dừng lại. Không dùng lệnh xóa của bài học để dọn tài nguyên đang tồn tại.

### Một điều kiện về Compose model

File đã dùng:

```yaml
ports:
  - "127.0.0.1:${API_PORT:-18090}:8000"
```

Khi chạy project recovery, truyền `API_PORT=18091`. **Cùng Compose definition nhưng khác project/port** giúp tránh xung đột port và volume.

## 34. Recovery bước 1: dựng một database rỗng mới

Trên POSIX shell, trong thư mục lab:

```bash
API_PORT=18091 \
docker compose -p notes-restore config
```

Đọc kết quả, xác nhận project thực là `notes-restore` và API port nếu chạy sẽ là `18091`. **Không để một service recovery publish port `18090` đang thuộc primary.**

Chỉ chạy database của recovery:

```bash
API_PORT=18091 \
docker compose -p notes-restore up -d db
```

Xem:

```bash
docker compose -p notes-restore ps -a
```

Với database mới, official Postgres entrypoint tạo cluster và `notesdb` theo env/secret của lab.

**Nếu `notes-restore` project đã tồn tại**, không chạy tiếp; tìm đúng volume và xác định owner. Không tự `down -v` để làm sạch rồi tiếp tục.

## 35. Recovery bước 2: restore dump vào database mới

Trước khi restore, xác minh archive checksum:

```bash
sha256sum -c backups/notesdb.dump.sha256
```

Chờ PostgreSQL `db` của project recovery healthy:

```bash
docker compose -p notes-restore ps
```

Từ host, stream archive vào `pg_restore` bên trong database recovery:

```bash
docker compose -p notes-restore exec -T db sh -c \
  'PGPASSWORD="$(cat /run/secrets/db_admin_password)" \
   pg_restore \
     --clean \
     --if-exists \
     --no-owner \
     --no-acl \
     -h 127.0.0.1 \
     -U notes_admin \
     -d notesdb' \
  < backups/notesdb.dump
```

### Vì sao dùng những flags này trong lab?

- `--clean --if-exists`: drop những objects có trong archive nếu đã có, trước khi restore; với **database recovery mới chưa có dữ liệu quan trọng**, giảm conflict.
- `--no-owner`: objects được restore với owner là user restore, không phụ thuộc exact owner từ source.
- `--no-acl`: bỏ grants trong dump để `migrate.py` thiết lập app role/permissions ở bước kế.
- `-T`: binary stream không đi qua TTY.
- `-h 127.0.0.1`: kết nối tới PostgreSQL **bên trong DB container recovery**, không qua host published port.

**Cảnh báo quan trọng:** `--clean` có tính phá hủy. Chỉ dùng khi đã chứng minh target là **database mới, tách biệt và được phép ghi**, không dùng trên DB production hoặc project primary. Nếu restore command thất bại, không khởi động API rồi kết luận đã phục hồi.

### Không dùng kết quả shell im lặng làm bằng chứng đủ

Phải xem exit code/console warnings của `pg_restore` và tiếp tục với SQL/application tests. Một dump hợp lệ chưa chứng minh data/business state đúng nếu backup point quá cũ.

## 36. Recovery bước 3: chạy migration rồi API ở chế độ chỉ đọc

Bây giờ database recovery có schema/dữ liệu từ dump. Chạy migrator để dựng `notes_app` role/grants với secrets lab:

```bash
API_PORT=18091 \
APP_READ_ONLY=1 \
docker compose -p notes-restore up -d migrate
```

Đợi migrator exit 0:

```bash
docker compose -p notes-restore ps -a
docker compose -p notes-restore logs --tail=100 migrate
```

Sau khi đã thấy migrator thành công, chạy API recovery:

```bash
API_PORT=18091 \
APP_READ_ONLY=1 \
docker compose -p notes-restore up -d api
```

`api` phụ thuộc `migrate: service_completed_successfully`, nên nếu migration không đạt thì không nên vượt dependency gate.

### Vì sao `APP_READ_ONLY=1`?

API recovery chỉ phục vụ **xem dữ liệu và kiểm chứng**. Endpoint `POST /notes` trả 403, hạn chế việc một tester vô tình tạo records trong bản snapshot vừa phục hồi.

**Đây là app-level control, không phải read-only PostgreSQL filesystem**. Database vẫn cần quyền ghi nội bộ để vận hành; nếu cần chống mọi writes ở DB, phải cấu hình role/transaction/read-only server phù hợp, không chỉ dựa vào biến môi trường của API.

### Quản lý biến môi trường giữa các lệnh

`APP_READ_ONLY=1 API_PORT=18091` trong POSIX shell áp dụng cho **câu lệnh ngay sau**. Khi chạy lệnh sau có thể recreate/reconcile resource, cần **truyền lại chính xác project/env overrides**. Không để mặc định `APP_READ_ONLY=0` vô tình cập nhật recovery API từ read-only sang writable.

## 37. Recovery bước 4: xác minh không làm thay đổi primary

Kiểm tra API recovery:

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18091/ready
```

Đọc notes:

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18091/notes
```

So sánh với primary:

```bash
curl --fail --show-error --max-time 3 \
  http://127.0.0.1:18090/notes
```

Với lab không có writes mới sau backup, hai bản sẽ có các records tương ứng.

**Lưu ý:** `created_at` và IDs được phục hồi đúng theo dump, nhưng nếu primary tiếp tục nhận writes sau lúc backup, hai project **không nhất thiết có cùng kết quả**. Đây là RPO reality, không phải lỗi của `pg_restore`.

### Negative test: không cho API recovery nhận writes

```bash
curl --include --max-time 3 \
  -H 'Content-Type: application/json' \
  -d '{"body":"khong duoc ghi"}' \
  http://127.0.0.1:18091/notes
```

Kỳ vọng HTTP `403` với `{"error":"read-only recovery"}`.

**Không chuyển production traffic** sang recovery stack của lab; đây chỉ là kiểm chứng restore và không có application-auth/TLS.

## 38. Recovery bước 5: SQL data integrity, ownership và role

Một API trả 200 chưa đủ chứng minh dữ liệu đã được phục hồi đúng.

Kiểm tra SQL trên recovery DB:

```bash
docker compose -p notes-restore exec db sh -c \
  'PGPASSWORD="$(cat /run/secrets/db_admin_password)" \
   psql -h 127.0.0.1 -U notes_admin -d notesdb \
   -c "SELECT COUNT(*) FROM public.notes;"'
```

Kiểm tra quyền app role/roles:

```bash
docker compose -p notes-restore exec db sh -c \
  'PGPASSWORD="$(cat /run/secrets/db_admin_password)" \
   psql -h 127.0.0.1 -U notes_admin -d notesdb \
   -c "\du"'
```

Đối với production phải còn:

- Schema version, constraints/indexes/foreign keys.
- DB roles và ACL đúng hơn chỉ nhìn role name.
- Sequence state: record `id` mới không xung đột sau restore.
- Dữ liệu nghiệp vụ đối soát với external systems.
- Database consistency checks theo DB version.
- File attachments/object storage, queue offsets và secrets đúng mốc.
- WAL/binlog recovery nếu RPO đòi hỏi.

**`pg_dump`/`pg_restore` chưa phải backup full cluster hoặc point-in-time restore**. Khi có yêu cầu chặt chẽ hơn, thiết kế physical backup/PITR cùng monitoring và recovery drills.

## 39. Recovery bước 6: dọn project mới mà không xóa dữ liệu nguồn

Nếu bài recovery đã hoàn thành và cần dừng project kiểm chứng:

```bash
API_PORT=18091 \
APP_READ_ONLY=1 \
docker compose -p notes-restore down
```

Đây là `down` **không có `-v`**; mặc định không xóa named volume. Khi project tắt, `notes-restore_pgdata` có thể còn và phải được xử lý theo chính sách giữ bằng chứng/dữ liệu của lab.

Trên **VM lab dùng một lần**, sau khi xác nhận rõ tên volume và owner, người vận hành có thể lên kế hoạch xóa tài nguyên riêng của lab nếu không còn cần. Không biến một lệnh xóa volume thành bước mặc định của backup/restore. **Tuyệt đối không dùng `docker compose down -v` với primary khi có dữ liệu cần giữ.**

## 40. Khi database bị lỗi: chẩn đoán theo lớp

```text
Client gọi API?
  ↓
Host port 18090 có publish đúng?
  ↓
API process alive và đúng image?
  ↓
API resolve service DNS "db"?
  ↓
PostgreSQL health/pass connection?
  ↓
Credentials/role grants đúng?
  ↓
Migration hoàn tất và schema đúng?
  ↓
Volume mount/permissions/data có hợp lệ?
  ↓
SQL query và business response đúng?
```

Đừng tăng CPU/RAM, xóa volume hoặc bỏ qua migration **trước khi** xác định tầng lỗi.

Lệnh read-only thường dùng:

```bash
docker compose ps -a
docker compose logs --timestamps --tail=100 api
docker compose logs --timestamps --tail=100 db
docker compose logs --timestamps --tail=100 migrate
docker compose config
```

Lệnh `docker compose config` có thể nội suy settings; redaction là trách nhiệm của người vận hành trước khi chia sẻ outputs production.

## 41. Bảng xử lý sự cố end-to-end

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra tiếp |
| --- | --- | --- |
| `docker compose up` báo image migrate không có | Chưa build API image | `docker compose build api` trước up |
| API báo `could not translate host name db` | Sai network/project/service DNS | `docker compose ps`, network membership |
| API kết nối `localhost:5432` lỗi | `localhost` là API container | `DB_HOST=db` |
| `connection refused` dù service db có tên | PostgreSQL chưa nghe/khởi động | DB logs, readiness, port |
| `pg_isready` healthy nhưng app không truy cập | DB role/password/grants sai | Migrate logs, app DB credentials |
| `role notes_app does not exist` | Migrator chưa hoàn tất/thất bại | `compose ps -a`, migrator exit code |
| `permission denied for table notes` | GRANT chưa chạy hoặc sai role | SQL privileges, schema |
| `permission denied for sequence notes_id_seq` | Thiếu sequence usage grant | Migrator grants |
| PostgreSQL init lỗi do password | File secret thiếu/rỗng/sai path | Compose secrets, `POSTGRES_PASSWORD_FILE` |
| API nonroot đọc secret bị denied | File-backed secret permissions không phù hợp | Mount mode/host ACL, lab permissions |
| PostgreSQL tạo DB trống sau restart | Sai volume/project name | `docker volume ls`, Compose config |
| `POSTGRES_PASSWORD_FILE` đổi nhưng login cũ vẫn dùng | Init chỉ chạy lần đầu | SQL ALTER ROLE/rotation policy |
| Docker host port 18090 bị chiếm | Một process/service khác bind port | `ss -lnt`, Compose port config |
| Host truy cập DB:5432 không được | DB không publish port, đúng thiết kế | Dùng API hoặc `compose exec db` |
| API vẫn running nhưng `/ready` 503 | DB/schema unavailable | DB health/logs và API logs |
| API health `unhealthy` | Probe thất bại đủ retries | `.State.Health.Log`, `/ready` |
| Migrator `Exited (0)` | One-off job thành công | Không phải lỗi cần restart |
| App `Exited (1)` | Import, syntax, env hoặc runtime error | API logs, image ID |
| `no space left on device` | Docker host/volume disk hoặc inode | Filesystem/volume capacity |
| PostgreSQL OOMKilled | Limit quá thấp hoặc workload spike | Inspect, kernel/cgroup metrics |
| PG dump file hỏng | Dùng TTY hoặc command failed | `exec -T`, archive list/hash |
| `pg_restore` lỗi role ownership | Owners/grants khác source | `--no-owner --no-acl` có điều kiện |
| Restore API port trùng primary | Không truyền `API_PORT=18091` | Compose config trước up |
| Restore lại ghi dữ liệu | Quên `APP_READ_ONLY=1` | Recovery env, POST negative test |
| Restore dữ liệu cũ hơn primary | Recovery point ở trước writes mới | RPO, WAL/CDC, decision log |
| `postgres:18` không nhận data mount cũ | Major-version PGDATA/layout/upgrade khác | Upgrade guide và backup |
| `docker compose down -v` xóa DB | Named volume bị xóa | Restore từ backup, sửa runbook |
| API mới build nhưng vẫn chạy image cũ | Chưa recreate/rebuild đúng service | Image ID, `docker compose up -d --build` theo kế hoạch |
| Data biến mất khi đổi tên project | Volume prefix đổi | `-p`, volumes label và name |
| `curl` báo SSL handshake lỗi | Lab chỉ có HTTP, không có TLS | Đúng scheme/port, production TLS config |
| DB connection count tăng mạnh | Mỗi request mở DB connection | Pooling và connection budget |
| API public ngoài ý định | Host publish/interface/firewall sai | Bind loopback, network ACL |

**Không dùng `docker system prune` như biện pháp sửa lỗi**. Nếu volume/mount/role là nguyên nhân, dọn toàn Engine có thể xóa chính dữ liệu cần phục hồi.

## 42. Hiệu năng và giới hạn tài nguyên

API lab tạo một kết nối mới cho mỗi HTTP request; PostgreSQL có overhead cho connection management. Với traffic lớn, nên cân nhắc:

- Connection pooling tại app hoặc PgBouncer.
- Max connections phù hợp CPU/RAM DB và số replicas.
- Query/index optimization trước khi tăng memory.
- Backpressure, request concurrency limits và timeouts.
- Statement timeout ở database, circuit breakers có kiểm soát.
- CPU/memory/PID limits và OOM monitoring.
- Volume filesystem và I/O latency metrics.
- Tránh retry storm khi DB vừa hồi phục.
- Readiness không gọi truy vấn nặng mỗi vài giây.

### Giới hạn trong Compose

```yaml
mem_limit: 256m
pids_limit: 128
```

áp cho API lab, có thể được Engine/cgroups thực thi theo platform hỗ trợ. Chúng không đồng nghĩa API “được đặt trước RAM” và không thay capacity planning host.

Docker CPU quota nếu đặt quá thấp có thể làm request chậm, backlog tăng rồi memory pressure tăng. PostgreSQL có `shm_size` riêng, nhưng tăng `/dev/shm` **không tạo thêm RAM miễn phí**.

**Không mặc định `OOMKilled=true` khi thấy `ExitCode=137`**; phải đối chiếu kernel logs, cgroup memory events và Docker inspect.

## 43. Bảo mật trong mô hình Compose có database

### Những điểm lab đã cố gắng làm đúng

- Database chỉ nối mạng Compose, không publish port tới host.
- API publish port chỉ trên host loopback.
- App/migrator chạy UID nonroot.
- API chỉ nhận application DB credentials.
- Migrator có admin credentials chỉ vì cần thao tác schema/role.
- Secrets không được viết vào source YAML, Dockerfile hoặc image.
- App root filesystem read-only, `no-new-privileges`, `cap_drop`.
- SQL insert dùng parameter placeholders.
- Input length validation và response errors không lộ raw DB exception.
- Database data ở named volume; backup sử dụng pg_dump và checksum.

### Điều chưa đủ cho production

- Không có authentication/authorization cho người dùng cuối.
- Không có TLS/mTLS cho API, chưa cấu hình PostgreSQL connection TLS.
- Secret files local không tự được mã hóa/rotate.
- Image tags chưa pin digest và chưa được ký/scan theo policy.
- Chưa có SBOM/provenance/attestation.
- Chưa có centralized logs/metrics/traces/alerting.
- Chưa có CI/CD approvals hay canary/blue-green deployment.
- Chưa có database backup tới storage tách host, PITR hoặc HA.
- Chưa có full schema-migration toolchain và rollback design.
- Không có load balancing hay nhiều host failure domains.
- Không có application-level audit trail và rate limiting.

**Một stack có healthcheck và nonroot vẫn chưa phải production-ready theo nghĩa bảo mật, availability hay compliance.**

## 44. Compose config và môi trường: tránh cấu hình trôi dạt

Trong lab:

```yaml
APP_READ_ONLY: ${APP_READ_ONLY:-0}
```

và:

```yaml
- "127.0.0.1:${API_PORT:-18090}:8000"
```

dùng biến nội suy **từ môi trường chạy Compose CLI**. Chúng khác `environment:` được truyền vào process trong container.

Quy tắc:

1. Biết `docker compose` nhận environment từ đâu, có `.env` hay không.
2. Giữ project name, profile, file set `-f`, `--env-file` nhất quán.
3. Với recovery project, truyền lại `API_PORT=18091 APP_READ_ONLY=1` trong các lệnh có thể sửa/reconcile.
4. Không lưu plaintext secrets trong `.env` như production credentials khi có secret manager thích hợp.
5. Không in full effective config ra logs công khai nếu có env nhạy cảm.
6. So desired Compose model với **runtime `docker inspect`** để biết cấu hình đã apply chưa.
7. Trước khi nâng PostgreSQL major version, kiểm tra PGDATA path, backup format và migration requirements.

## 45. Từ demo đến triển khai nhiều môi trường

Một team có thể quản lý:

```text
compose.yaml             → mô tả service chung
compose.dev.yaml         → dev mounts/hot reload theo quyền
compose.prod.yaml        → resource limits, policies, secrets
.env.example             → chỉ non-secret variable keys
```

Đây là cấu trúc gợi ý, không phải các file thực được cung cấp trong lab.

Ví dụ kết hợp:

```bash
docker compose \
  -f compose.yaml \
  -f compose.prod.yaml \
  config
```

Các file được merge theo Compose semantics. Nếu build context, volume source, port hoặc secret path bị override, phải review effective model trước khi deploy.

**Không đồng nhất** `docker compose up` với `docker stack deploy` của Swarm: hai mô hình có hành vi support/mapping khác nhau đối với một số Compose fields. Với Swarm, tasks có thể được đặt trên node khác nhưng **named volume local không tự di chuyển theo task**.

## 46. Một pipeline CI/CD hợp lý cho stack này

```mermaid
flowchart TD
    CODE["Source commit + lockfile + Dockerfile"] --> TEST["Unit/integration tests"]
    TEST --> BUILD["BuildKit cache, image build"]
    BUILD --> SCAN["Image scan/SBOM/provenance"]
    SCAN --> GATE{"Policy đạt?"}
    GATE -->|Không| STOP["Dừng phát hành"]
    GATE -->|Có| REG["Push immutable image digest"]
    REG --> DBPLAN["DB migration plan + backup"]
    DBPLAN --> DEPLOY["Deploy app/DB config đúng môi trường"]
    DEPLOY --> READY["Ready + smoke tests + traffic gate"]
    READY --> OBS["Monitoring/SLO + rollback window"]
```

Các điểm quan trọng:

- `Dockerfile` nên dùng base digest và dependencies pin/hash phù hợp.
- Cache BuildKit chỉ tăng tốc, không được bỏ qua tests/scans khi cache hit.
- Push image bằng tag chứa commit và lưu **registry digest** được phê duyệt.
- App deployment và schema migration phải có compatibility/rollback policy.
- Các file secrets không thuộc artifact Git repository.
- Deployment không chỉ dựa `docker compose up -d` trả 0; cần readiness và synthetic checks.
- Database không được recreate với **volume khác** do đổi project/file sets ngoài ý định.
- Backup trước migration nguy hiểm phải được restore-tested.
- Phát hành cần kiểm tra artifact, cấu hình và dữ liệu độc lập.

## 47. Kiểm tra failure modes trước khi đưa vào sử dụng

Thực hành có chủ đích trên **VM lab riêng**, không ảnh hưởng production:

| Thử nghiệm | Lệnh/hành động | Kỳ vọng |
| --- | --- | --- |
| API recreate | `docker compose up -d --no-deps --force-recreate api` | Notes còn trong DB |
| DB restart | `docker compose restart db` | API có thể tạm 503 rồi ready lại |
| DB stop | `docker compose stop db` | `/live` có thể 200, `/ready` 503 |
| DB start | `docker compose start db` | Readiness phục hồi |
| Invalid input | POST `{"body":""}` | HTTP 400 |
| Query-like payload | POST body chứa SQL ký tự | Lưu như text, không execute SQL |
| Recovery read-only | POST tới port 18091 | HTTP 403 |
| Separate project | `-p notes-restore` | Network/volume tách primary |
| Backup archive verify | `sha256sum -c` và `pg_restore --list` | Kiểm chứng bytes/structure |
| Restore data | `pg_restore` vào DB mới | Notes đọc được trên API recovery |
| Resource stress | Quan sát `docker stats --no-stream` | Không tự suy OOM từ snapshot |
| Host failure | Chỉ mô phỏng ở môi trường dedicated DR | Local volume không tự replicate |

**Không cố tình phá named volume hoặc chạy stress memory trên host chia sẻ** để “chứng minh volume có thể mất”. Dữ liệu quan trọng cần kiểm chứng qua bản sao, không qua xóa nguồn.

## 48. Checklist nghiệm thu bài thực hành

| Câu hỏi | Bằng chứng |
| --- | --- |
| Đang ở đúng Docker context? | `docker context show` |
| Project names/ports chưa xung đột? | `docker compose ls`, `docker ps -a` |
| Source không chứa secrets/backup? | `.dockerignore`, source review |
| API image build thành công? | `docker compose build api`, image ID |
| `migrate` dùng đúng image? | Image tag/ID, migration logs |
| File secrets đã tạo đúng? | Host ACL/path, mount readability |
| Postgres admin và app role tách biệt? | SQL role/grant checks |
| DB chỉ ở internal service network? | `db` không có `ports:` |
| API chỉ publish loopback? | Compose config và host port |
| DB `healthy`? | `docker compose ps`, health logs |
| Migrator `Exited (0)`? | `docker compose ps -a` |
| API `healthy` và `/ready=200`? | HTTP + Docker health |
| POST note thành công? | HTTP 201 và returned ID |
| GET notes trả dữ liệu đúng? | HTTP 200, record body và count |
| Input không hợp lệ bị chặn? | HTTP 400 |
| Recreate API không xóa data? | Notes trước/sau giống nhau |
| Named volume nhận đúng PGDATA path? | Mount inspect, volume labels |
| Không dùng `down -v`? | Change/runbook policy |
| `pg_dump -Fc` và hash tạo hợp lệ? | Dump file, SHA256SUMS |
| Backup archive đọc được? | `pg_restore --list` |
| Restore dùng database/project mới? | `notes-restore`, separate pgdata |
| Recovery API read-only? | `APP_READ_ONLY=1`, POST 403 |
| SQL row count và API data khớp? | Query và JSON response |
| Secrets không bị in logs? | Review/redaction |
| Resource limits và healthchecks phù hợp? | `docker inspect`, monitoring |
| Có plan cho downtime/rollback? | RPO/RTO và release gate |
| Đã nhận diện giới hạn single-host? | Failure-domain review |

**Đạt bài** khi các chức năng create/read thông qua API đều hoạt động, database thực sự được sử dụng, dữ liệu tồn tại sau recreate API, backup có thể kiểm tra và restore sang project riêng, đồng thời không có credential hoặc port database bị công khai ngoài dự kiến.

## 49. Các câu hỏi tự kiểm tra

1. Docker Compose giải quyết vấn đề gì khi chạy một API và một PostgreSQL container?
2. Service name `db` được resolve từ đâu khi API gọi database?
3. Vì sao `localhost:5432` trong API container không trỏ tới PostgreSQL container?
4. `ports:` khác `EXPOSE` của Dockerfile ở điểm nào?
5. Vì sao service DB không cần publish port tới Docker host?
6. Một named volume khác container writable layer như thế nào?
7. Tại sao xóa API container không nhất thiết làm mất dữ liệu PostgreSQL?
8. Vì sao `docker compose down -v` nguy hiểm với database?
9. `docker compose -p` ảnh hưởng tên network và volume ra sao?
10. Tại sao nên kiểm tra Docker context trước khi chạy Compose?
11. Dockerfile multi-stage giúp tách build dependencies khỏi runtime thế nào?
12. BuildKit cache mount giúp điều gì, và vì sao nó không phải source of truth?
13. Vì sao `.dockerignore` phải loại secrets và backup files?
14. Vì sao source file Python được copy sau requirements?
15. `USER 10001:10001` và `no-new-privileges` bảo vệ những gì?
16. Compose file-backed secret khác secret manager production ra sao?
17. Tại sao không đưa mật khẩu DB vào `ARG` hoặc Dockerfile `ENV`?
18. Database admin và app role cần được phân tách theo quyền nào?
19. Trong lab, migrator làm những công việc gì trước khi API chạy?
20. Vì sao app role cần quyền USAGE trên sequence `notes_id_seq`?
21. Vì sao `CREATE TABLE IF NOT EXISTS` chưa phải hệ thống migration đầy đủ?
22. `depends_on: condition: service_healthy` có tự quản lý dependency outages sau startup không?
23. `service_completed_successfully` phù hợp với kiểu service nào?
24. Vì sao migrator `Exited (0)` được coi là kết quả thành công?
25. `pg_isready` có chứng minh app password/role/schema đúng chưa?
26. `/live` và `/ready` của API có thể khác nhau khi DB dừng như thế nào?
27. Vì sao Docker healthcheck `unhealthy` không tự chuyển traffic hoặc restart?
28. Một yêu cầu `POST /notes` được kiểm tra những điều kiện nào?
29. Psycopg parameter placeholders ngăn nhóm lỗi SQL injection nào?
30. Vì sao API không nên trả raw database exception cho client?
31. `GET /notes` trong lab trả tối đa bao nhiêu rows?
32. App process đọc mật khẩu từ đâu? DB nhận admin password từ đâu?
33. Vì sao Postgres image dùng POSTGRES_* chủ yếu ở lần khởi tạo data directory?
34. Đổi POSTGRES_PASSWORD_FILE có tự rotate role password không?
35. Vì sao một volume rỗng do đổi project name có thể bị hiểu là dữ liệu biến mất?
36. Lệnh nào chỉ recreate API mà không recreate DB trong lab?
37. Sau API recreate, bằng chứng nào cho thấy DB vẫn giữ records?
38. `docker compose stop db` khác process crash/restart policy ở đâu?
39. Vì sao `pg_dump` an toàn hơn tar data directory đang ghi trong ví dụ này?
40. Trong lệnh `docker compose exec -T db`, `-T` bảo vệ điều gì với dump binary?
41. `pg_dump -Fc` và `pg_restore --list` cung cấp những bằng chứng gì?
42. Vì sao SHA-256 checksum chưa chứng minh restore nghiệp vụ đúng?
43. Vì sao recovery phải dùng project và volume mới thay vì ghi lên primary?
44. Các flags `--clean --if-exists` có rủi ro gì nếu target nhầm DB?
45. `APP_READ_ONLY=1` có tự làm database server read-only không?
46. Vì sao phải kiểm tra row count/schema/sequence sau restore?
47. Nếu primary có writes mới sau backup, recovery có bắt buộc giống primary không?
48. Khi nào cần PITR/WAL và backup ở failure domain khác?
49. Những thiếu sót nào khiến lab chưa sẵn sàng chạy production Internet-facing?
50. Một quy trình CI/CD cần ghi nhận những artifact và gate nào để deploy API+DB tin cậy?

**Ghi nhớ:** **Docker Compose kết nối ứng dụng với PostgreSQL qua service DNS trên mạng chung**, không phải bằng `localhost` của API container. Dùng **named volume** cho data, **healthcheck và one-off migration** cho startup, **file-backed secrets** và **app DB role ít quyền** để tránh hardcode mật khẩu hoặc cấp quyền admin cho API. Xây API image bằng Dockerfile/BuildKit, xác minh **POST/GET thực sự ghi và đọc từ database**, thử **recreate API mà không xóa volume**, và **backup PostgreSQL bằng `pg_dump` rồi restore vào project mới** trước khi tuyên bố phục hồi. **Không coi Compose `up`, Docker `healthy` hay tồn tại một file backup là bằng chứng production-ready**: còn phải kiểm soát image digest, TLS/auth, backup offsite, RPO/RTO, migration compatibility, monitoring và rollback.
