# Thiết lập healthcheck cùng migration một lần trước khi ứng dụng chạy

Một lỗi rất thường gặp khi dựng stack Docker Compose là API khởi động nhanh hơn cơ sở dữ liệu. API kết nối PostgreSQL ngay khi container database vừa ở trạng thái `running`, nhưng PostgreSQL còn đang khởi tạo cluster hoặc chưa sẵn sàng nhận kết nối. Một lỗi khác khó thấy hơn: PostgreSQL đã sẵn sàng, nhưng bảng mà API cần vẫn chưa được tạo. Đội triển khai thêm `depends_on: [db]`, thấy log ít lỗi hơn rồi kết luận đã giải quyết xong. Trên thực tế, **container đang chạy**, **database đã sẵn sàng**, **schema đã migration thành công** và **API phục vụ nghiệp vụ được** là **bốn trạng thái khác nhau**.

Docker Compose hỗ trợ biểu diễn đúng chuỗi phụ thuộc này bằng các điều kiện:

- `service_healthy`: chờ service có healthcheck báo **healthy**.
- `service_completed_successfully`: chờ một service dạng job **kết thúc với exit code 0**.
- Healthcheck riêng của API: kiểm tra nghiệp vụ tối thiểu sau khi ứng dụng bắt đầu.

Ở bài thực hành tổng hợp này, bạn sẽ dựng stack **PostgreSQL + migrator một lần + Python API + smoke test**, dùng named volume, Docker network, biến môi trường và một bài kiểm chứng dữ liệu. Migration được thực thi bằng `psql` trong **một transaction**, có bảng theo dõi phiên bản và advisory lock để tránh hai job tranh nhau sửa schema. API sẽ **không** được tạo như một service sẵn sàng trước khi migration đầu tiên thành công. Khi migration báo lỗi, ta sẽ thấy Compose từ chối thỏa mãn dependency của API thay vì cho ứng dụng chạy với schema thiếu.

> **Phạm vi:** đây là lab local/CI trên một Docker Engine, dùng mật khẩu giả khai trực tiếp trong Compose để bạn có thể sao chép ví dụ và chạy ngay. **Không sử dụng mật khẩu này hoặc pattern hard-code credential trong production.** Phần cuối chỉ ra cách chuyển sang secret manager/Compose secrets, artifact bất biến, migration chuyên dụng và rollback/backup. Không có tuyên bố rằng Compose bảo đảm một migration “exactly once” trong mọi lần triển khai hoặc trên mọi host.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Vẽ chuỗi phụ thuộc `db → migrate → api → smoke` và giải thích **điều kiện** trên mỗi cạnh.
2. Phân biệt `service_started`, `service_healthy`, `service_completed_successfully` và giới hạn của short-form `depends_on`.
3. Viết healthcheck PostgreSQL với `pg_isready` và hiểu vì sao nó **không chứng minh đã có bảng ứng dụng**.
4. Viết migration dưới dạng **one-off service**: chạy xong thì thoát 0, gặp lỗi SQL thì thoát khác 0.
5. Dùng `psql -v ON_ERROR_STOP=1 --single-transaction` để tránh nhận nhầm migration SQL thất bại thành công.
6. Biết vai trò của **bảng schema_migrations**, idempotency, transaction và **advisory lock** khi có nhiều người hoặc pipeline cùng khởi chạy.
7. Cấu hình API với hai dependency: DB healthy và migration đã completed successfully.
8. Xây API healthcheck kiểm tra **đúng phiên bản schema tối thiểu**, không chỉ lắng nghe một cổng TCP.
9. Thực hành fail-fast: migration lỗi thì API không được cho chạy theo dependency gate trong một lần khởi động mới.
10. Kiểm chứng dữ liệu PostgreSQL vẫn tồn tại sau `down`/`up`, migration chạy lại không reset counter.
11. Hiểu vì sao cập nhật file SQL không tự buộc Compose chạy lại một job đã completed.
12. Thiết kế runbook triển khai, giám sát, secret handling, backup, migration rollback và kiểm thử tích hợp.

**Yêu cầu:** Docker Engine hoặc Docker Desktop dùng Linux containers; Docker Compose plugin V2 hỗ trợ long-form `depends_on` cùng điều kiện `service_completed_successfully`. Có thể tải image `postgres:16-alpine`, `python:3.12-slim` và `python:3.12-alpine`; máy có thể build image Python bằng pip. Dùng một thư mục lab mới và **không chạy trên volume hoặc database production**.

## 2. Chuỗi phụ thuộc đúng: chạy tiến trình không phải sẵn sàng nghiệp vụ

```mermaid
flowchart TD
  DB[("PostgreSQL<br/>db")] -->|"service_healthy"| MIG["Migration job<br/>migrate: exit 0"]
  MIG -->|"service_completed_successfully"| API["Python API<br/>api: /healthz"]
  DB -->|"service_healthy"| API
  API -->|"service_healthy"| TEST["Smoke test<br/>one-off"]
```

Trong lab:

- **DB** chạy liên tục, giữ dữ liệu ở **named volume**. Healthcheck dùng `pg_isready` để đánh giá máy chủ PostgreSQL đang chấp nhận kết nối.
- **Migrator** dùng image client PostgreSQL, đợi DB healthy rồi gọi `psql` với file SQL. Nếu SQL và các kiểm tra thành công, job kết thúc **0**. Nếu SQL lỗi, job phải kết thúc **non-zero**.
- **API** chỉ được Compose khởi tạo khi DB báo healthy và migrator đã **completed successfully**. Khi chạy, endpoint `/healthz` thử query bảng cùng migration version đã ghi.
- **Smoke test** là one-off container theo profile `test`, chờ API healthy rồi gửi HTTP GET/POST để xác minh cả giao dịch DB.

### 2.1. Ba điều kiện của depends_on

| Điều kiện | Nghĩa tại thời điểm Compose khởi động/điều phối | Không bảo đảm |
| --- | --- | --- |
| `service_started` | Dependency đã được start theo điều kiện của Compose | Bên trong app đã ready hoặc kết nối DB thành công |
| `service_healthy` | Dependency có healthcheck và đã được báo healthy | Mọi nghiệp vụ/SQL/schema đều hợp lệ; dependency sẽ khỏe mãi |
| `service_completed_successfully` | Dependency dạng job đã kết thúc **exit code 0** | Job chỉ chạy một lần trong đời, side effect exactly-once, hay không cần migration ở release sau |

Short syntax:

```yaml
depends_on:
  - db
```

giúp xác định quan hệ/phạm vi startup, nhưng **không tự chờ DB đáp ứng truy vấn ứng dụng**. Với migration, chỉ đợi DB `started` là chưa đủ; chỉ đợi DB `healthy` cũng chưa đủ để API dùng được schema.

### 2.2. Thứ tự khởi động phải dựa vào các trạng thái khác nhau

```text
db container created/started
  -> PostgreSQL init/checkpoint/recovery
  -> db HEALTHY (pg_isready)
  -> migrate container starts
  -> migration transaction COMMIT
  -> migrate exits 0
  -> api container starts
  -> app checks schema_migrations + counters
  -> api HEALTHY
  -> smoke container runs GET/POST and exits 0
```

Một container `migrate` **exited (0)** không phải lỗi: đó chính là trạng thái thành công của job. Ngược lại, một API cứ restart vì bảng chưa tồn tại là dấu hiệu dependency contract chưa đúng hoặc migration fail.

## 3. Healthcheck: kiểm tra đúng lớp, đừng biến thành migration

### 3.1. PostgreSQL healthcheck nên đơn giản và nhanh

Ví dụ:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD: lab-only-password
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB -h 127.0.0.1"]
      interval: 5s
      timeout: 3s
      retries: 15
      start_period: 15s
```

Giải thích:

- `pg_isready` là công cụ sẵn có trong image PostgreSQL, trả trạng thái máy chủ có nhận kết nối hay chưa.
- `CMD-SHELL` chạy chuỗi trong shell của container, để `$$POSTGRES_USER` và `$$POSTGRES_DB` được **shell bên trong container** mở rộng.
- Viết `$$` trong Compose YAML để giữ nguyên một dấu `$` gửi cho shell; nếu viết `$POSTGRES_USER`, Compose có thể nội suy từ host trước.
- `interval`/`timeout`/`retries`/`start_period` giúp phù hợp thời gian khởi động; không nên dùng một lệnh probe kéo dài hoặc sửa dữ liệu.
- Probe chạy định kỳ nên cần nhẹ, có timeout và không làm biến đổi state.

**Giới hạn quan trọng:** `pg_isready` không chứng minh user/password ứng dụng đúng, không chứng minh migration đã tạo bảng `counters` và cũng không thay backup/monitoring. Nó là **một tầng health**, không phải kết luận về nghiệp vụ.

### 3.2. Không chạy DDL trong healthcheck

Phản ví dụ:

```yaml
# KHÔNG LÀM THẾ NÀY
healthcheck:
  test: ["CMD-SHELL", "psql -c 'CREATE TABLE IF NOT EXISTS ...'"]
```

Healthcheck chạy lặp lại. Đặt DDL/schema change vào đây có thể gây lock, thao tác ngoài dự kiến, cạnh tranh giữa replica và che lỗi migration. Dùng **job migration riêng** với exit status và log riêng.

### 3.3. API healthcheck phải có tiêu chí nghiệp vụ tối thiểu

Một API trả 200 ở `/` chỉ vì HTTP server lắng nghe port có thể vẫn không truy cập được DB. Trong lab, `/healthz` sẽ kết nối database rồi kiểm tra:

1. Có dòng `schema_migrations.version = '001_init'`.
2. Bảng `counters` tồn tại và có row `name = 'visits'`.
3. Query trả kết quả không lỗi.

Khi DB unavailable hoặc schema chưa migration, endpoint trả **503**. Healthcheck container gọi endpoint này để chuyển trạng thái `healthy/unhealthy` phù hợp với bài lab.

Ở production, nên phân biệt `/livez` (tiến trình còn sống) và `/readyz` (đủ điều kiện nhận traffic), tránh dùng một readiness probe rất nặng làm CPU/DB bị quá tải. Docker Engine **không tự restart chỉ vì healthcheck unhealthy**: restart policy chủ yếu phản ứng theo lifecycle của process/container. Việc tự phục hồi khi dependency lỗi còn cần retry, monitoring và orchestration phù hợp.

## 4. “Migration một lần” không có nghĩa exactly-once mãi mãi

Một **one-off migration job** là container chạy một công việc hữu hạn rồi exit, trái với API/DB chạy liên tục. Tuy nhiên Compose không giữ sổ cái toàn cầu rằng SQL `001_init` “đã chạy vĩnh viễn” trên tất cả host và database.

### 4.1. Những trường hợp migration có thể bị gọi lại

- Operator chạy `docker compose run --rm migrate`.
- CI retry do timeout hoặc mạng chập chờn.
- Người khác dùng `docker compose up --force-recreate migrate`.
- Thay project name làm Compose tạo database volume khác.
- Chạy nhiều Compose projects cùng trỏ tới **một database external**.
- Deployment mới thay command/image của migrator hoặc Compose quyết định recreate container.
- Khôi phục database từ backup cũ rồi triển khai release mới.

Do đó cần **idempotency ở tầng database**, không chỉ dựa vào tên container `migrate`.

### 4.2. Ba cơ chế bảo vệ bổ sung

| Cơ chế | Mục đích | Giới hạn |
| --- | --- | --- |
| Migration version ledger | Ghi phiên bản đã áp dụng | Phải ghi **trong cùng transaction** với DDL có thể transaction |
| SQL transaction | Thành công toàn bộ hoặc rollback trong phạm vi hỗ trợ | Một số lệnh DDL/operation không chạy trong transaction; external side effects không tự rollback |
| Advisory lock | Ngăn hai migrator cạnh tranh cùng một database theo quy ước lock key | Chỉ hiệu quả nếu **mọi migrator liên quan đều dùng cùng lock** và phạm vi khóa đúng |

**Exactly-once business side effect** đối với API bên ngoài, email, object storage, queue không thể bảo đảm chỉ bằng transaction PostgreSQL + Compose. Các thao tác đó cần cơ chế deduplication, transactional outbox, idempotency keys hoặc protocol phân tán phù hợp.

### 4.3. Một bản migration là một thay đổi có phiên bản

Quy trình tốt hơn mẫu `CREATE TABLE IF NOT EXISTS` chạy tùy tiện là:

1. Tạo bảng `schema_migrations` để ghi từng version.
2. Kiểm tra version trong transaction có khóa.
3. Nếu version đã tồn tại, **skip** lần áp dụng lại.
4. Nếu chưa tồn tại, chạy DDL/dữ liệu khởi tạo.
5. Ghi version **sau khi thay đổi thành công** trong cùng transaction.
6. Exit non-zero nếu SQL thất bại; không nuốt lỗi rồi cho API chạy.

Lưu ý: dùng `CREATE TABLE IF NOT EXISTS` không đảm bảo schema hiện có **đúng hình dạng**. Một bảng sai columns/constraints vẫn có thể tồn tại và câu lệnh chỉ cảnh báo. Khi migration quan trọng, nên dùng framework chuyên dụng, kiểm tra preconditions và chỉ phát hành migration bất biến.

## 5. Cấu trúc lab đầy đủ

Tạo một thư mục riêng:

```text
compose-health-migration-lab/
├── compose.yaml
├── compose.fail.yaml            # chỉ tạo ở phần thử lỗi có chủ đích
├── migrations/
│   └── 001_init.sql
├── api/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app.py
└── tests/
    └── smoke.py
```

Trong lab, tên project cố định `compose-health-migration-lab`. PostgreSQL dùng named volume của project, **không lưu PGDATA trong source tree**, không publish cổng 5432 lên host.

Có thể tạo thư mục con bằng shell POSIX:

```bash
mkdir -p compose-health-migration-lab/{migrations,api,tests}
cd compose-health-migration-lab
```

Trên Windows PowerShell, nếu không có Bash:

```powershell
New-Item -ItemType Directory -Force compose-health-migration-lab/migrations
New-Item -ItemType Directory -Force compose-health-migration-lab/api
New-Item -ItemType Directory -Force compose-health-migration-lab/tests
Set-Location compose-health-migration-lab
```

Đặt đúng các file trong mục 6–9. Những đoạn sau dùng code block nguyên vẹn; khi tạo file, không chép nhãn `yaml`/`python` vào nội dung.

## 6. File migrations/001_init.sql: SQL có khóa, transaction và version

Tạo `migrations/001_init.sql`:

```sql
-- File này chạy bởi psql --single-transaction -v ON_ERROR_STOP=1.
-- Mọi thao tác phía dưới thuộc cùng một PostgreSQL transaction.
-- Các migrator dùng chung khóa này sẽ chạy lần lượt.
SELECT pg_advisory_xact_lock(2400501);

-- Ledger của từng version migration.
CREATE TABLE IF NOT EXISTS schema_migrations (
    version TEXT PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Không chạy lại DDL/data seed nếu version đã được ghi.
DO $migration$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM schema_migrations WHERE version = '001_init'
    ) THEN
        CREATE TABLE counters (
            name TEXT PRIMARY KEY,
            value BIGINT NOT NULL DEFAULT 0 CHECK (value >= 0)
        );

        INSERT INTO counters (name, value)
        VALUES ('visits', 0);

        -- Chỉ ghi version sau khi bảng và seed được tạo thành công.
        INSERT INTO schema_migrations (version)
        VALUES ('001_init');
    END IF;
END
$migration$;
```

### 6.1. Phân tích tính đúng đắn

- `pg_advisory_xact_lock(2400501)` yêu cầu khóa **trong transaction**, được giữ tới COMMIT/ROLLBACK. Nếu hai migrator dùng cùng lock key trên cùng database, một process chờ process kia.
- `schema_migrations.version` là khóa chính; trùng version không thể được ghi lần nữa.
- Trong `DO`, khi đã có version `001_init`, migration bỏ qua phần tạo bảng và seed.
- Nếu migration chưa ghi version, `CREATE TABLE counters` chạy. Việc **không dùng IF NOT EXISTS** cho bảng nghiệp vụ giúp phát hiện schema trạng thái bất thường thay vì âm thầm chấp nhận cấu trúc sai.
- Câu lệnh `INSERT ... schema_migrations` chạy **cuối cùng** và vẫn trong transaction.
- Lệnh `psql --single-transaction` ở service migration bọc toàn file SQL trong một transaction. Nếu SQL lỗi, `ON_ERROR_STOP=1` làm `psql` trả exit non-zero và transaction không được commit.
- Nếu crash trước COMMIT, database rollback những thay đổi transactional chưa hoàn tất; lần chạy tiếp theo có thể thử lại.

**Giới hạn:** đây là một migration mẫu cho PostgreSQL. Các lệnh như `CREATE INDEX CONCURRENTLY` không thể chạy trong transaction block, và migration thực tế có thể phải tách pha, dùng framework hoặc quy trình riêng. Không mặc định mọi DB engine đều có cùng DDL transaction semantics.

### 6.2. Tại sao không nhét migration vào /docker-entrypoint-initdb.d?

Image PostgreSQL có thể thực thi các file khởi tạo trong `/docker-entrypoint-initdb.d/` khi **data directory trống và cluster được tạo lần đầu**. Sau khi named volume có cluster, sửa file ở đó **không có nghĩa được chạy lại** trên lần deploy tiếp theo.

Migration nâng schema của ứng dụng là một vòng đời riêng:

- Khởi tạo cluster: thao tác của image PostgreSQL khi nguồn data trống.
- Migration ứng dụng: thay đổi schema theo **phiên bản release**, chạy có điều kiện trên database đang có dữ liệu.
- Seed dữ liệu mẫu: có thể thuộc migration đầu tiên hoặc job riêng với idempotency rõ.

Không xóa named volume chỉ để ép `initdb.d` chạy lại: đó là cách **mất dữ liệu**, không phải nâng schema.

## 7. api/Dockerfile và requirements.txt

Tạo `api/requirements.txt`:

```text
psycopg[binary]>=3.2,<4
```

Đây là version range thuận tiện cho lab, **chưa đạt reproducibility của một release production**. Trên CI/production cần khóa dependency chính xác, kiểm tra supply chain, CVE và build từ artifact được phê duyệt.

Tạo `api/Dockerfile`:

```dockerfile
FROM python:3.12-slim

WORKDIR /srv

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY requirements.txt /srv/requirements.txt
RUN pip install --no-cache-dir -r /srv/requirements.txt

COPY app.py /srv/app.py

RUN useradd --uid 10001 --create-home appuser
USER 10001:10001

CMD ["python", "-u", "/srv/app.py"]
```

API chạy bằng UID/GID không phải root, không có nhu cầu chạy migration hoặc ghi vào PGDATA. Với production, nên pin base image digest, dùng dependency lock và scan image; ở đây dùng Python 3.12 và psycopg để giữ ví dụ có thể hiểu.

## 8. api/app.py: API kiểm tra schema và thao tác dữ liệu

Tạo `api/app.py`:

```python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psycopg


def connect_db():
    return psycopg.connect(
        host=os.environ["DB_HOST"],
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        connect_timeout=3,
    )


def ensure_migrated(conn):
    marker = conn.execute(
        "SELECT 1 FROM schema_migrations WHERE version = %s",
        ("001_init",),
    ).fetchone()

    if marker is None:
        raise RuntimeError("migration_version_missing")

    row = conn.execute(
        "SELECT value FROM counters WHERE name = %s",
        ("visits",),
    ).fetchone()

    if row is None:
        raise RuntimeError("counter_missing")

    return row[0]


class Handler(BaseHTTPRequestHandler):
    def send_json(self, code, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        try:
            if self.path == "/healthz":
                with connect_db() as conn:
                    ensure_migrated(conn)
                self.send_json(200, {"status": "ready"})
                return

            if self.path == "/visits":
                with connect_db() as conn:
                    count = ensure_migrated(conn)
                self.send_json(200, {"visits": count})
                return

            self.send_json(404, {"error": "not_found"})

        except Exception as error:
            # Chỉ ghi loại lỗi; không in DB password/connection string.
            print("request_failed", type(error).__name__, flush=True)
            self.send_json(503, {"error": "dependency_unavailable"})

    def do_POST(self):
        if self.path != "/visits":
            self.send_json(404, {"error": "not_found"})
            return

        try:
            with connect_db() as conn:
                ensure_migrated(conn)
                row = conn.execute(
                    "UPDATE counters SET value = value + 1 "
                    "WHERE name = %s RETURNING value",
                    ("visits",),
                ).fetchone()

            if row is None:
                self.send_json(503, {"error": "counter_missing"})
                return

            self.send_json(200, {"visits": row[0]})

        except Exception as error:
            print("request_failed", type(error).__name__, flush=True)
            self.send_json(503, {"error": "dependency_unavailable"})

    def log_message(self, fmt, *args):
        # Lab không in query string, secret hoặc request headers.
        print("http_request_handled", flush=True)


if __name__ == "__main__":
    print("api_listening_on_8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

### 8.1. Các endpoint có ý nghĩa gì?

| Endpoint | Method | Điều được kiểm tra/thay đổi |
| --- | --- | --- |
| `/healthz` | GET | Kết nối DB, bảng schema_migrations và counters hợp lệ, trả 200/503 |
| `/visits` | GET | Đọc giá trị counter từ PostgreSQL |
| `/visits` | POST | Tăng counter bằng `UPDATE ... RETURNING` |
| Khác | GET/POST | Trả 404 |

**GET không thay đổi state.** Việc tăng counter dùng POST để healthcheck, crawler hoặc load balancer không tạo side effect mỗi lần kiểm tra. Câu lệnh `UPDATE value = value + 1` do PostgreSQL thực hiện nguyên tử đối với một row, tránh mẫu read–modify–write ngoài DB có thể bị lost update.

### 8.2. API readiness không thay lỗi handling

Even khi API đã healthy ở startup, DB vẫn có thể ngừng hoạt động sau đó. Hàm `connect_db` dùng timeout, endpoint trả 503 khi dependency lỗi; với hệ thống thật còn cần connection pool, retry/backoff có giới hạn, circuit breaker, timeout HTTP và monitoring.

Bài này không triển khai authentication/rate limiting. Chỉ bind host port vào loopback và không dùng nó làm public production API.

## 9. tests/smoke.py: xác minh toàn chuỗi nghiệp vụ

Tạo `tests/smoke.py`:

```python
import json
from urllib.request import Request, urlopen

BASE = "http://api:8000"


def call(path, method="GET"):
    payload = b"" if method == "POST" else None
    request = Request(BASE + path, data=payload, method=method)
    with urlopen(request, timeout=5) as response:
        assert response.status == 200
        return json.load(response)


ready = call("/healthz")
assert ready["status"] == "ready", ready

before = call("/visits")["visits"]
after = call("/visits", method="POST")["visits"]
observed = call("/visits")["visits"]

assert after == before + 1, (before, after)
assert observed == after, (observed, after)

print("migration-health-smoke: PASS", flush=True)
```

Smoke chạy từ một container trong Docker network `edge`, gọi hostname service `api` thay vì IP container. Nó kiểm tra API sau migration có thể đọc và ghi DB. Assertion `observed == after` giả định lab **không có request ghi đồng thời khác**; với workload đa client thực tế phải kiểm tra invariants phù hợp thay vì giả định counter không đổi giữa hai lần đọc.

## 10. compose.yaml: DB healthy → migrate exit 0 → API healthy

Tạo `compose.yaml` tại thư mục gốc:

```yaml
name: compose-health-migration-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD: lab-only-password
    volumes:
      - pg-data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB -h 127.0.0.1"]
      interval: 5s
      timeout: 3s
      retries: 15
      start_period: 15s
    restart: unless-stopped
    stop_grace_period: 30s

  migrate:
    image: postgres:16-alpine
    depends_on:
      db:
        condition: service_healthy
    environment:
      PGHOST: db
      PGPORT: "5432"
      PGDATABASE: appdb
      PGUSER: app
      PGCONNECT_TIMEOUT: "5"
      PGPASSWORD: lab-only-password
    volumes:
      - ./migrations:/migrations:ro
    networks:
      - backend
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        echo "migration: starting"
        psql -X \
          -v ON_ERROR_STOP=1 \
          --single-transaction \
          --file=/migrations/001_init.sql
        echo "migration: completed successfully"
    restart: "no"

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: compose-health-migration-lab-api:local
    depends_on:
      db:
        condition: service_healthy
      migrate:
        condition: service_completed_successfully
    environment:
      DB_HOST: db
      DB_NAME: appdb
      DB_USER: app
      DB_PASSWORD: lab-only-password
    networks:
      - backend
      - edge
    ports:
      - "127.0.0.1:8097:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3).read()"
      interval: 5s
      timeout: 4s
      retries: 12
      start_period: 10s
    read_only: true
    tmpfs:
      - /tmp
    restart: unless-stopped
    stop_grace_period: 15s

  smoke:
    image: python:3.12-alpine
    profiles: ["test"]
    depends_on:
      api:
        condition: service_healthy
    networks:
      - edge
    volumes:
      - ./tests/smoke.py:/tests/smoke.py:ro
    command: ["python", "/tests/smoke.py"]
    restart: "no"

networks:
  backend:
    internal: true
  edge:

volumes:
  pg-data:
```

### 10.1. Vì sao mạng và volume được tách như vậy?

- `db` và `migrate` chỉ thuộc `backend`, nên không cần publish port 5432 lên host.
- `api` ở cả `backend` (truy cập DB) và `edge` (cho smoke HTTP).
- `smoke` chỉ ở `edge`, không có quyền truy cập trực tiếp PostgreSQL qua backend network.
- `backend.internal: true` mô tả mạng nội bộ; **không tự tạo hệ thống zero-trust** hoặc bảo vệ trước process có đặc quyền trên Docker daemon.
- `pg-data` là named volume, dữ liệu tồn tại qua recreate/down-up thông thường nhưng **không phải backup**.
- `./migrations:/migrations:ro` cho migrator **đọc file SQL mà không sửa được nguồn qua mount**.
- `api.ports` bind `127.0.0.1:8097` trên host, chỉ phục vụ lab local. Trong CI có nhiều jobs cùng host, cần cổng/project riêng hoặc chỉ dùng network internal.
- `smoke` nằm trong profile `test` vì không nên chạy thành long-lived service khi khởi động stack thông thường.

### 10.2. Vì sao migrate không dùng profile tùy chọn?

Một lỗi phổ biến:

```yaml
# VÍ DỤ SAI CHO LUỒNG STARTUP MẶC ĐỊNH
services:
  migrate:
    profiles: ["tools"]
  api:
    depends_on:
      migrate:
        condition: service_completed_successfully
```

Nếu `api` hoạt động trong default model nhưng `migrate` bị loại vì profile không bật, dependency có thể không hợp lệ hoặc hành vi không như dự định. Trong lab, migrator là **dependency bắt buộc** cho API nên **không gắn profile**. Smoke test là optional và được gọi đích danh.

### 10.3. Đọc ba health/lifecycle contract

| Service | Kiểu sống | Tín hiệu thành công | Nếu thất bại |
| --- | --- | --- | --- |
| `db` | Long-running | Healthcheck `pg_isready` → healthy | Migrator không được chạy theo dependency healthy |
| `migrate` | One-off job | `psql` exit 0 → container exited (0) | API không đủ điều kiện `service_completed_successfully` |
| `api` | Long-running | `/healthz` query DB/schema → healthy | Smoke bị chặn/chưa chạy; cần logs và xử lý dependency |
| `smoke` | One-off test | GET/POST assertions thành công → exit 0 | CI/test phải fail và không coi release thành công |

**Đừng gắn `restart: unless-stopped` cho migrator**. Job migration phải kết thúc rõ ràng với exit code; tự động retry không kiểm soát có thể lặp migration khi SQL hỏng. Các bản release thật có thể dùng migration framework chuyên dụng với retry policy/locking, nhưng phải có idempotency và báo lỗi minh bạch.

## 11. Chạy lab: từ trạng thái trống đến API healthy

### 11.1. Preflight

Đứng trong thư mục `compose-health-migration-lab`:

```bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --services
```

Phải có `db`, `migrate`, `api` trong mô hình mặc định, còn `smoke` chỉ bật theo profile/test hoặc khi nhắm đích trực tiếp. Danh sách do `config --services` trả về có thể phụ thuộc tùy chọn profile và phiên bản plugin. Điều quan trọng là phụ thuộc bắt buộc `migrate` **được Compose nhận diện**.

**Nếu `service_completed_successfully` không được plugin nhận**, cập nhật Compose V2 theo chính sách tổ chức; không xóa điều kiện rồi gọi migration “đã được bảo đảm”.

### 11.2. Khởi động bằng một lệnh

```bash
docker compose up -d --build api
```

Điều mong đợi theo dependency graph:

1. Compose tạo network và `pg-data` trong project lab.
2. `db` khởi động và tự khởi tạo cluster nếu volume mới.
3. Compose chờ `db` healthy.
4. `migrate` chạy SQL và exit 0.
5. Compose tạo/start `api` sau khi migration thành công.

Tùy máy, build API kéo Python image và cài psycopg từ registry; cần internet để build. Không suy ra startup đã hoàn tất vì lệnh tạo container trả về, hãy đọc trạng thái và chạy smoke test.

```bash
docker compose ps -a
docker compose logs --tail=100 db migrate api
```

Ví dụ trạng thái về mặt **ý nghĩa**:

```text
db       running (healthy)
migrate  exited (0)
api      running (healthy)
```

Format thật của `docker compose ps -a` phụ thuộc phiên bản plugin; API có thể ở trạng thái starting trong một khoảng ngắn trước healthy. `migrate exited (0)` là kết quả **đúng**, không phải lỗi restart.

### 11.3. Kiểm tra HTTP từ host

```bash
curl -fsS http://127.0.0.1:8097/healthz
curl -fsS http://127.0.0.1:8097/visits
```

Kỳ vọng:

```json
{"status": "ready"}
```

và (nếu volume mới, trước mọi POST):

```json
{"visits": 0}
```

Tăng bộ đếm:

```bash
curl -fsS -X POST http://127.0.0.1:8097/visits
curl -fsS http://127.0.0.1:8097/visits
```

Bộ đếm tăng lên 1 sau một POST. Trên PowerShell, có thể dùng `curl.exe` thay vì alias `curl` để tránh hành vi khác của PowerShell. Nếu host port 8097 đang bị chiếm, sửa cổng host trong Compose (phía trái) hoặc dùng môi trường test cô lập, không sửa container port 8000 tùy tiện.

### 11.4. Xác minh migration ledger bằng SQL

Không cần publish DB ra host:

```bash
docker compose exec db psql -U app -d appdb \
  -c "SELECT version, applied_at FROM schema_migrations ORDER BY version;"

docker compose exec db psql -U app -d appdb \
  -c "SELECT name, value FROM counters ORDER BY name;"
```

Kỳ vọng bảng `schema_migrations` có **một dòng** version `001_init`, bảng `counters` có row `visits`. Một job trả exit 0 mà không có version marker **không đạt mục tiêu bài này**; kiểm tra exit/log/SQL cụ thể.

### 11.5. Chạy smoke service theo profile

```bash
docker compose run --rm smoke
```

Kết quả mong đợi:

```text
migration-health-smoke: PASS
```

Lệnh nhắm trực tiếp `smoke` nên không cần bật profile `test` cho toàn bộ stack. Smoke chờ API healthy theo dependency, gửi GET/POST và kết thúc. Nếu smoke báo lỗi, **không sửa bằng cách xóa volume**, hãy phân biệt lỗi DB, migration, API, network và test.

## 12. Kiểm tra idempotency: chạy lại migration nhưng không reset dữ liệu

### 12.1. Chạy lại một job migration có chủ đích

Sau khi bộ đếm đã tăng:

```bash
docker compose run --rm migrate
```

Lệnh trên tạo **một container one-off mới** cho service `migrate`, chờ DB healthy theo dependency rồi thực thi lại file `001_init.sql`. Vì bảng `schema_migrations` đã ghi `001_init` và script có guard, job **skip phần tạo schema/seed**, exit 0.

Xác minh:

```bash
docker compose exec db psql -U app -d appdb \
  -c "SELECT version, count(*) FROM schema_migrations GROUP BY version;"

docker compose exec db psql -U app -d appdb \
  -c "SELECT name, value FROM counters;"
```

Kỳ vọng vẫn **một** row migration version; counter không bị đặt về 0.

**Cảnh báo ngữ nghĩa:** một lệnh `docker compose run --rm migrate` không đồng nghĩa đánh dấu container service `migrate` của một lần `docker compose up api` **đã completed successfully**. One-off `run` và service container do `up` quản lý là các thực thể khác. Gate trong `api.depends_on` vẫn dựa vào dependency service theo mô hình Compose; pipeline riêng phải kiểm tra **exit code của chính lệnh `run`**.

### 12.2. Thử down/up để thấy named volume và migration ledger tồn tại

Đọc counter trước, sau đó:

```bash
docker compose down
docker compose up -d --build api
docker compose run --rm smoke
```

`down` không có `-v` thông thường giữ named volume `pg-data`; khi khởi động lại, migrator có thể được tạo mới và chạy `001_init.sql`, nhưng thấy ledger đã có nên bỏ qua bước tạo bảng/seed.

**Giá trị counter không tự reset.** Do smoke có POST, tổng số lần truy cập có thể tăng sau các bước, nên chỉ kỳ vọng **dữ liệu vẫn tồn tại và tăng theo các lệnh bạn đã gọi**, không kỳ vọng một giá trị cố định.

**Không chạy `down -v` để “reset migration” trên dữ liệu cần giữ**. Đó là xóa volume database, không phải nâng schema.

### 12.3. Rerun không đồng nghĩa tự áp migration phiên bản mới

Nếu bạn thêm file `002_add_column.sql` vào thư mục, service `migrate` hiện tại chỉ gọi:

```bash
psql ... --file=/migrations/001_init.sql
```

Vì vậy file `002_add_column.sql` **không tự được áp dụng**. Bạn phải cập nhật runner/schema migration framework để phát hiện, áp các bản chưa chạy, và tổ chức release sao cho mã ứng dụng chỉ dùng schema sau khi bản migration tương ứng thành công.

Ngay cả khi bạn sửa nội dung file SQL đang bind mount, **Compose không nhất thiết phát hiện thay đổi nội dung file và recreate một job exited**. Thay đổi file mount không tương đương đổi Compose service configuration. Hãy thiết kế **bước migrate tường minh cho mỗi release** hoặc dùng migration image immutable có version để cập nhật có kiểm soát.

## 13. Diễn tập migration thất bại: app không được khởi động sớm

Phần này mô phỏng job exit 42 trong **project lab disposable khác**, **không thay file SQL thật** và không chạm dữ liệu project nguồn.

### 13.1. Tạo compose.fail.yaml

Tạo `compose.fail.yaml` ở cạnh `compose.yaml`:

```yaml
services:
  migrate:
    # Giữ entrypoint /bin/sh -ec từ file cơ sở.
    # Thay command bằng lệnh chủ động báo lỗi.
    command:
      - "echo 'migration: simulated failure' >&2; exit 42"
```

Compose merge thay `command` theo ngữ nghĩa đặc biệt của field này, không nối thêm vào command SQL của file cơ sở. **Chỉ dùng overlay để kiểm thử**, không đưa vào cấu hình production.

### 13.2. Preflight overlay

```bash
docker compose \
  -p migration-failure-demo \
  -f compose.yaml -f compose.fail.yaml \
  config --quiet
```

Dùng project name `migration-failure-demo` để có named volume/database tách biệt. **Không** sử dụng project chứa dữ liệu cần giữ. Host port `8097` chỉ thuộc API nếu nó start; migration fail thì API sẽ không thỏa dependency.

### 13.3. Thử startup lỗi

```bash
docker compose \
  -p migration-failure-demo \
  -f compose.yaml -f compose.fail.yaml \
  up -d api
```

**Đây là lệnh dự kiến thất bại** vì `migrate` exit 42. Compose sẽ không thể thỏa mãn `service_completed_successfully`, nên API không được bắt đầu như một dependency graph hợp lệ. Thông báo CLI khác nhau theo phiên bản; điều cần khẳng định là migration non-zero và API **không phục vụ request** ở project lỗi.

Quan sát:

```bash
docker compose \
  -p migration-failure-demo \
  -f compose.yaml -f compose.fail.yaml \
  ps -a

docker compose \
  -p migration-failure-demo \
  -f compose.yaml -f compose.fail.yaml \
  logs --tail=50 migrate
```

Kỳ vọng:

```text
migration: simulated failure
migrate exited with status 42
api not started because dependency failed
```

Đây là **mô tả ý nghĩa**, không phải chuỗi output chuẩn của mọi Compose plugin.

### 13.4. Vì sao đây là kiểm tra quan trọng?

Nếu migration fail nhưng ứng dụng vẫn start trong một workflow khác, thường do:

- API không khai dependency `migrate: service_completed_successfully`.
- Pipeline chạy migration bằng one-off `run` nhưng **bỏ qua exit code** và vẫn deploy.
- API đã chạy **từ trước** rồi; điều kiện `depends_on` không tự dừng một container đang chạy khi job mới fail.
- Người vận hành trực tiếp start container bằng `docker start`, bypass Compose startup contract.
- Deploy trên nhiều host/stack với các dependency graph độc lập.

**Một gate của Compose chủ yếu kiểm soát một lần tạo/start theo Compose**, không tự rollback/dừng toàn bộ API đã phục vụ traffic từ release cũ. Do đó CI và deployment controller cũng phải có gate rõ, và application cần xử lý schema compatibility.

### 13.5. Dọn project lỗi

Chỉ với project disposable **`migration-failure-demo`**:

```bash
docker compose \
  -p migration-failure-demo \
  -f compose.yaml -f compose.fail.yaml \
  down -v
```

Lệnh này có thể xóa **named volume của project failure-demo**. Không bỏ `-p migration-failure-demo` rồi chạy `down -v` trên project lab chính hoặc database thật.

## 14. Phân biệt Compose startup gate với deployment gate trong CI

Một pipeline an toàn phải có **hai tầng xác minh**:

1. **Startup gate:** `depends_on` và healthcheck điều phối container trong model.
2. **Release gate:** CI/deployment script chỉ triển khai API mới khi migration command có exit code 0, schema compatible, các kiểm tra ứng dụng PASS.

### 14.1. Luồng triển khai có kiểm soát

```mermaid
flowchart TD
  A["PR: image + SQL migration + config"] --> B["Static review / security scan"]
  B --> C["Backup/restore readiness + change window"]
  C --> D["docker compose config --quiet"]
  D --> E["Đảm bảo PostgreSQL healthy"]
  E --> F["Chạy migration job + kiểm tra exit code"]
  F --> G{"Migration PASS?"}
  G -->|Không| STOP["Stop rollout, giữ dữ liệu, điều tra"]
  G -->|Có| H["Up/recreate API phiên bản tương thích"]
  H --> I["API health + smoke/integration tests"]
  I --> J{"Test PASS?"}
  J -->|Có| K["Ghi release/digest + giám sát"]
  J -->|Không| R["Rollback/can thiệp theo kế hoạch"]
```

### 14.2. Ví dụ runbook CLI cho lab

Một cách diễn tập tường minh:

```bash
# 1. Kiểm tra cấu hình.
docker compose config --quiet

# 2. Khởi động DB theo đúng project.
docker compose up -d db

# 3. Chạy một one-off migration job, kiểm tra exit status.
docker compose run --rm migrate

# 4. Nếu lệnh migration thành công, tạo/cập nhật API.
#    Lưu ý: với app.depends_on, Compose còn quản lý service migrate
#    của lần "up"; có thể chạy thêm 001_init, nên SQL phải idempotent.
docker compose up -d --build api

# 5. Chạy smoke và chặn release nếu thất bại.
docker compose run --rm smoke
```

**Lưu ý cho CI:** đây là từng lệnh riêng. Pipeline phải **stop ngay khi bước 3 hoặc 5 trả non-zero**; chỉ nối các lệnh bằng cơ chế có kiểm soát exit code. Trong một shell POSIX script, `set -e` có thể hỗ trợ với lệnh tuyến tính nhưng cần hiểu semantics khi dùng pipelines, subshell hoặc điều kiện.

Lệnh `run --rm migrate` có thể chạy migration ngoài lifecycle container `migrate` do `up` tạo, nên một migration **có thể được thực thi hai lần** trong runbook này. Nó vẫn an toàn đối với **migration idempotent** đã thiết kế; production nên dùng migration runner/flow rõ để tránh lặp hoặc audit không rõ.

### 14.3. Đừng sử dụng up --wait như phép chứng minh migration đúng

`docker compose up --wait` (trên plugin hỗ trợ) chờ service `running|healthy` theo cơ chế của Compose. Với stack có job thoát 0, hành vi quan sát/wait có thể phụ thuộc phiên bản và lựa chọn target. **Không dùng --wait thay việc kiểm tra migration exit code và schema version**.

Với lab, kiểm chứng rõ ràng nhất là:

```bash
docker compose ps -a
docker compose logs --tail=100 migrate api
docker compose exec db psql -U app -d appdb \
  -c "SELECT version FROM schema_migrations;"
docker compose run --rm smoke
```

### 14.4. Các loại lỗi phải khiến release bị chặn

| Điều kiện lỗi | Hành động |
| --- | --- |
| Database không healthy | Dừng migration, điều tra DB, disk, credential, network |
| Migration exit non-zero | Không cập nhật API mới; giữ logs và backup |
| Migration exit 0 nhưng thiếu marker mong đợi | Không coi đạt; kiểm tra SQL/DB target |
| API healthy nhưng smoke fail | Không chấp nhận release, điều tra nghiệp vụ |
| Schema đã bị update nhưng API cũ không tương thích | Kích hoạt kế hoạch compatibility/rollback, không vội xóa DB |
| Secret sai/không đọc được | Chặn deploy, sửa cấp phát secret; không in giá trị |
| Image/tag khác artifact đã phê duyệt | Chặn, đối chiếu digest/build pipeline |
| Có nhiều migrator chạy cùng DB | Dùng locking/ledger/leader election và policy một nơi chạy |
| Giám sát phát hiện unhealthy sau startup | Alert và ứng dụng retry; Compose gate không tự phục hồi mọi thứ |

## 15. Secrets, quyền và production hardening

Lab dùng mật khẩu giả để tách chủ đề health/migration khỏi cấu hình secret theo OS. Trong production, **không commit mật khẩu vào Compose YAML**, không đưa secret vào logs hoặc image layer.

### 15.1. Hướng dùng Compose secret

Một mẫu để **đánh giá riêng** (chưa runnable nếu chưa có file/secret và chưa đổi toàn bộ service theo cùng cách):

```yaml
services:
  db:
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

  migrate:
    secrets:
      - db_password

  api:
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Khi thay lab password:

- Database image PostgreSQL dùng `POSTGRES_PASSWORD_FILE` trong **lần khởi tạo cluster mới**. Thay file khi volume đã có dữ liệu **không tự đổi password role đang lưu trong DB**; phải rotation tại DB.
- Migrator có thể đọc `/run/secrets/db_password` rồi cấp credential cho `psql` theo cơ chế được quản lý, tránh in ra log. Với libpq có thể dùng cơ chế password file/secret manager thích hợp.
- API phải đọc secret từ file/secret manager thay vì environment hard-code; cần xét quyền đọc file của process non-root.
- Với local Compose, secret nguồn file thường được thực thi bằng **file-backed mount** và thuộc tính `uid/gid/mode` có thể có giới hạn; không mặc định mọi máy đều tự remap quyền cho non-root.
- Không dùng `chmod 777` file secret để sửa nhanh. Hãy kiểm tra quyền host, mount và cơ chế quản lý secret.

### 15.2. Migration job là thành phần đặc quyền về dữ liệu

Migrator thường cần quyền DDL nhiều hơn API. Trong hệ thống thật nên cân nhắc:

- User/role **migration** có quyền tạo/đổi schema và user/role **runtime API** chỉ có quyền DML cần thiết.
- Chỉ migrator có quyền sửa schema; API không được chạy migration lúc startup trên mọi replica.
- Image migration từ nguồn tin cậy, không pull script trực tiếp từ Internet trong `entrypoint`.
- File SQL trong image hoặc volume read-only, phiên bản đã kiểm tra, có audit/checksum.
- Job có memory/CPU limits, timeout, logs và thông báo lỗi rõ.
- Không mount Docker socket vào migrator hoặc cấp `privileged: true` để “chữa lỗi permission”.
- Thử migration lên **copy dữ liệu staging** để đo lock duration, downtime và compatibility trước khi chạy production.

### 15.3. Không để healthcheck lộ thông tin nhạy cảm

Healthcheck được Docker Engine chạy lặp và output có thể tồn tại trong metadata/events phục vụ điều tra. Không đưa password/token vào command line hoặc in response có secret.

API lab trả `{"status": "ready"}`, không in DB connection string. Ở production, healthcheck không nên trả stack trace, chi tiết SQL nhạy cảm hoặc trạng thái quyền truy cập nội bộ cho public clients.

## 16. Migration và rollback: ưu tiên tương thích tiến/lùi

### 16.1. Vấn đề khi migration đã commit nhưng API mới lỗi

Giả sử `002_add_column` thành công, nhưng API version mới fail ở smoke test. Nếu API cũ chỉ hiểu schema cũ, **rollback image không tự rollback schema**. Thậm chí một DDL `DROP COLUMN` có thể đã làm mất dữ liệu.

Vì vậy migration production nên ưu tiên **expand–migrate–contract**:

1. **Expand:** thêm bảng/cột/chỉ mục theo cách backward compatible với phiên bản API cũ.
2. **Migrate/backfill:** chuyển dữ liệu từng phần, idempotent, có kiểm tra tiến độ.
3. **Release API mới:** app có thể đọc schema mới, vẫn tương thích trong cửa sổ chuyển đổi.
4. **Contract:** chỉ bỏ cột cũ sau khi mọi consumer được cập nhật, dữ liệu an toàn và đã qua thời hạn rollback.

Không thực hiện `DROP TABLE` hoặc xóa named volume như cách “rollback nhanh”.

### 16.2. Khi nào cần maintenance window?

- Migration tạo index lớn, lock bảng lâu hoặc rewrite nhiều row.
- API cũ/mới không thể cùng dùng một schema trong giai đoạn chuyển tiếp.
- Có trigger/constraint/default mới ảnh hưởng nhiều giao dịch.
- Migration chạy nhiều phút/giờ, RTO/RPO nghiêm ngặt.
- Cần sao lưu nhất quán, kiểm tra restore hoặc tạm dừng writer trước thay đổi.

Compose dependency giúp **thứ tự khởi tạo**; nó không cung cấp rolling deployment, active-passive failover, distributed database migration locking hay zero-downtime cam kết trên một host.

### 16.3. Chiến lược xử lý migration fail

- Dừng rollout API mới, giữ database và logs để điều tra.
- Xem migration đã commit phần nào; nếu dùng transaction SQL, kiểm tra kết quả rollback.
- Đối chiếu schema_migrations và actual schema, không dựa duy nhất vào log.
- Kiểm tra migration đã thay đổi dữ liệu không thể đảo ngược hay chưa.
- Dùng backup/restore **theo quy trình DB** nếu cần, không xóa volume tùy tiện.
- Sửa một migration **mới có version mới** khi migration trước đã được áp dụng nhiều nơi; tránh âm thầm sửa file version đã phát hành trên các môi trường.

## 17. Những lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `service_completed_successfully` không được nhận | Compose plugin cũ hoặc model sai | Kiểm tra `docker compose version`/`config --quiet`, nâng plugin được phê duyệt |
| `db` healthy nhưng migrate không kết nối | Hostname/port/user/password sai hoặc probe chưa kiểm auth | Kiểm tra service DNS, PGPASSWORD và logs, không mở 5432 ra host để chữa |
| `pg_isready` healthy nhưng bảng thiếu | Healthcheck DB không kiểm schema | Đọc migration logs/ledger; healthcheck API kiểm query |
| Migrator exit 0 dù SQL có lỗi | Không dùng `ON_ERROR_STOP=1` hoặc shell nuốt lỗi | Dùng `sh -ec`, `psql -v ON_ERROR_STOP=1`, kiểm tra exit status |
| Migrator failed, API vẫn phục vụ | API đã chạy từ trước hoặc bypass Compose gate | Phân biệt startup vs live rollout, bổ sung release gate |
| API đợi mãi hoặc không start | Migration chưa completed, DB chưa healthy, job hang/lock | `ps -a`, logs, SQL lock inspection, timeout/policy |
| `migrate` exited (0) bị hiểu là lỗi | Nhầm one-off job với service dài hạn | Đây là trạng thái thành công, cần check exit code và marker |
| `migrate` liên tục restart | Đặt restart policy cho one-off job | Dùng `restart: "no"` và kiểm soát retry trong pipeline |
| API healthcheck trả 503 | DB down, thiếu migration marker hoặc table | Đọc logs, chạy SQL kiểm tra marker, không sửa bằng cách bật privileged |
| Healthcheck fail vì thiếu curl | Image Python slim không có curl theo mặc định | Dùng urllib của Python stdlib như lab |
| Smoke fail mặc dù api healthy | Endpoint POST lỗi, kết quả DB chưa đúng hoặc concurrent write | Xem app/database logs, kiểm tra test assumption |
| `docker compose run --rm migrate` PASS nhưng app vẫn không start | One-off run khác service container do up quản lý | Kiểm tra `up api` và dependency service lifecycle |
| Chỉnh SQL file mà migration không chạy | Job exited cũ không được recreate / command chỉ gọi 001 | Bước migrate rõ ở deployment, version new script/runner |
| Migration được gọi lại và reset dữ liệu | SQL seed không idempotent hoặc thiếu ledger | Sửa migration versioning/transaction/lock, không dựa Compose alone |
| Hai pipeline cùng migrate DB | Không có DB lock/coordination | Advisory lock theo cùng key, một deployment owner |
| API cũ lỗi sau migration mới | DDL không backward compatible | Expand/contract và migration rollout có kế hoạch |
| DB “mất dữ liệu” sau đổi project | Named volume theo tên project khác | Kiểm tra project/volume, không `down -v` |
| Port 8097 bị dùng | Host port trùng service khác | Đổi host port/test project hoặc bỏ publish trong CI |
| Secrets lộ trong `config`/logs | Hard-code/runtime env hoặc debug thô | Rotate nếu thật, dùng secrets/credential store, scrub logs |
| `docker compose up --wait` không như mong đợi | One-off exited và hành vi wait khác plugin version | Kiểm tra ps/exit/ledger/smoke thay vì dựa duy nhất --wait |
| PostgreSQL không init lại file sau down/up | Named volume đã có cluster | Migration riêng, không xóa volume để buộc init lại |
| `down -v` làm mất DB | Xóa named volume | Phục hồi từ backup đã kiểm chứng; giới hạn cleanup |

### 17.1. Runbook điều tra ngắn

```bash
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=100 db migrate api
docker compose exec db pg_isready -U app -d appdb

docker compose exec db psql -U app -d appdb \
  -c "SELECT version, applied_at FROM schema_migrations;"
```

Nếu bảng `schema_migrations` chưa tồn tại, câu SQL cuối có thể lỗi; đó là một **bằng chứng migration chưa hoàn thành** hoặc target DB sai, không phải lý do để chạy lại toàn bộ stack không kiểm soát.

### 17.2. Chẩn đoán migration bị lock

Nếu migrate cứ chạy mà không hoàn tất:

- Xem `docker compose logs migrate` và trạng thái job.
- Kiểm tra kết nối DB, queries blocking, advisory locks và những transaction đang mở theo quyền phù hợp.
- Nếu có hai migrator cùng DB/lock key, một job có thể chờ job kia; đây có thể là hành vi **được thiết kế**.
- Đặt timeout/giới hạn thời gian migration theo policy, đánh giá long-running DDL trước triển khai.
- Không kill PostgreSQL hoặc `down -v` để “giải phóng lock”.

### 17.3. Khi đổi bản image PostgreSQL

Một migration schema ứng dụng **không thay thế** quy trình nâng major version PostgreSQL. Named volume PGDATA từ PostgreSQL major cũ có thể không tương thích với binary major mới. Phải đọc hướng dẫn vendor, có backup/restore/migration riêng, và không nâng DB major trong cùng một bước thử Compose healthcheck lần đầu.

## 18. Bài tập tự kiểm tra có đáp án

**Câu 1.** Tại sao `depends_on: [db]` chưa đủ để API query được PostgreSQL?

**Đáp án:** Nó xác định dependency/start ordering, không tự đợi DB đã ready hoặc schema ứng dụng tồn tại.

**Câu 2.** `pg_isready` healthy chứng minh điều gì và không chứng minh điều gì?

**Đáp án:** Nó kiểm tra server sẵn sàng chấp nhận kết nối theo probe, không chứng minh password/runtime role/schema/migrations đã đúng.

**Câu 3.** Condition nào phù hợp để migrator chờ DB?

**Đáp án:** `db: condition: service_healthy`, với DB có healthcheck thật.

**Câu 4.** Condition nào phù hợp để API chờ migration job?

**Đáp án:** `migrate: condition: service_completed_successfully`, vì cần exit code 0 của job.

**Câu 5.** Vì sao migrator cần exit 0/non-zero rõ ràng?

**Đáp án:** Compose/CI phải phân biệt migration thành công và thất bại để quyết định cho phép API start/rollout.

**Câu 6.** Vì sao cần `psql -v ON_ERROR_STOP=1`?

**Đáp án:** Để psql dừng và trả lỗi khi câu SQL fail, tránh tiếp tục/exit 0 sai.

**Câu 7.** Vì sao dùng `--single-transaction` khi migration tương thích transaction?

**Đáp án:** Để các câu SQL trong file cùng COMMIT hoặc ROLLBACK, tránh schema nửa vời khi lỗi.

**Câu 8.** Ý nghĩa của `schema_migrations`?

**Đáp án:** Ghi version đã áp dụng, giúp skip phiên bản cũ và audit deployment, không tự chứng minh mọi schema luôn đúng.

**Câu 9.** Advisory lock giúp điều gì?

**Đáp án:** Phối hợp giữa các migrator cùng tuân thủ lock key trên database, giảm nguy cơ chạy DDL trùng song song.

**Câu 10.** Một job `migrate exited (0)` có được coi là `healthy` long-running không?

**Đáp án:** Không cần. Đây là trạng thái hoàn thành của one-off job; API đợi `service_completed_successfully`.

**Câu 11.** `restart: always` có phù hợp cho migration một lần không?

**Đáp án:** Thường không; job cần kết thúc với exit status và retry do pipeline kiểm soát.

**Câu 12.** Vì sao `docker compose run --rm migrate` không tự bảo đảm app dependency gate đã pass?

**Đáp án:** One-off container của `run` khác service container mà `up` dùng để theo dõi dependency. Pipeline phải kiểm exit status của run và Compose startup phải kiểm riêng.

**Câu 13.** Nếu chạy lại `001_init.sql`, dữ liệu visits đã có có nên reset về 0 không?

**Đáp án:** Không. Migration có version guard phải skip khi đã áp dụng; lab dùng marker để giữ dữ liệu.

**Câu 14.** Thay nội dung file SQL ở bind mount có tự recreate container migrate đã exited không?

**Đáp án:** Không thể giả định như vậy. Cần orchestration/runner/version change tường minh.

**Câu 15.** API trả 200 trên `/` có đủ chứng minh migration đã chạy không?

**Đáp án:** Không. Lab dùng `/healthz` truy vấn ledger và bảng nghiệp vụ.

**Câu 16.** Tại sao smoke cần kiểm GET/POST thay vì chỉ gọi /healthz?

**Đáp án:** Vì cần chứng minh cả chuỗi API → SQL đọc/ghi hoạt động; healthcheck chỉ đánh giá một tập điều kiện giới hạn.

**Câu 17.** Nếu PostgreSQL đã có named volume, file trong initdb.d mới có tự được chạy lại không?

**Đáp án:** Không theo quy trình khởi tạo thông thường của official image; migration phải là vòng đời riêng.

**Câu 18.** Nếu một script DDL không hỗ trợ chạy trong transaction, có thể dùng chung phương pháp `--single-transaction` không?

**Đáp án:** Không. Phải thiết kế migration framework/pha riêng đúng PostgreSQL và đánh giá rollback.

**Câu 19.** Vì sao migrate thành công nhưng API cũ vẫn có thể lỗi?

**Đáp án:** Schema mới có thể không backward compatible; Compose dependency không kiểm soát compatibility của code đã chạy từ trước.

**Câu 20.** Có nên dùng `down -v` để chạy lại migration khi fail?

**Đáp án:** Không trên dữ liệu cần giữ. Nó xóa named volume; phải sửa lỗi, dùng transaction/idempotency và backup/restore theo quy trình.

**Câu 21.** Vì sao migration user và runtime API user nên tách trong production?

**Đáp án:** Migrator cần quyền DDL, API thường chỉ cần quyền DML tối thiểu. Tách quyền giảm rủi ro runtime bị lợi dụng sửa schema.

**Câu 22.** Healthcheck DB và healthcheck API khác gì?

**Đáp án:** DB probe kiểm khả năng sẵn sàng của PostgreSQL; API probe kiểm luồng nghiệp vụ/điều kiện schema mà ứng dụng cần.

**Câu 23.** Một stack Compose trên một host có failover tự động khi host chết không?

**Đáp án:** Không. Healthchecks và depends_on không tạo host dự phòng; cần kiến trúc khác nếu có yêu cầu HA cấp host.

**Câu 24.** Vì sao có bảng version migration vẫn cần backup?

**Đáp án:** Ledger không phục hồi dữ liệu mất/hỏng và không đảo ngược DDL đã commit; backup/restore drill vẫn cần.

## 19. Checklist trước khi dùng mô hình trên dự án thật

### Model và startup

- [ ] Docker Compose V2 đích hỗ trợ `service_completed_successfully`.
- [ ] DB healthcheck dùng công cụ có trong image và có timeout/retries hợp lý.
- [ ] Không nhầm DB healthy với schema migrated.
- [ ] Migrator là **job hữu hạn**, không long-running vô hạn.
- [ ] Migrator đợi DB healthy và trả **exit code khác 0 khi lỗi**.
- [ ] API khai cả dependency DB healthy và migrator completed successfully khi cần.
- [ ] API có readiness check dựa trên schema/version/nhu cầu nghiệp vụ.
- [ ] Smoke/integration test được chạy sau API healthy, kiểm tra cả đọc/ghi.
- [ ] App vẫn xử lý timeout/reconnect khi DB gặp sự cố **sau startup**.
- [ ] Không gắn profile tùy chọn lên dependency bắt buộc của default API.

### Migration an toàn

- [ ] SQL migration có version riêng, được review, lưu immutable artifact trong release.
- [ ] Có bảng migration ledger, transaction/rollback khi lệnh DB hỗ trợ.
- [ ] Có advisory lock/coordination nếu nhiều pipelines/hosts có thể migrate cùng DB.
- [ ] Re-run không reset dữ liệu hoặc tạo duplicate objects.
- [ ] Không nhét schema mutation vào Docker healthcheck hoặc mỗi API replica entrypoint.
- [ ] Biết việc thay SQL bind file **không tự buộc** exited job chạy lại.
- [ ] Có lệnh migration tường minh trong CI và check exit status.
- [ ] Đã test migration trên dữ liệu staging với volume/schema thực tế.
- [ ] Lệnh DDL dài/không transactional có kế hoạch riêng.
- [ ] Migration mới backward compatible với API version cũ trong thời gian rollout.
- [ ] Có kế hoạch rollback/restore khi data migration không thể đảo ngược.

### Security, data và operations

- [ ] Không dùng mật khẩu giả hard-coded của lab trong production.
- [ ] Secrets được cấp qua cơ chế phù hợp; role migrator có quyền DDL tối thiểu, API có DML tối thiểu.
- [ ] Không in credential trong healthcheck, Compose config logs hoặc psql command trace.
- [ ] DB không publish host port nếu không cần; network được phân tách hợp lý.
- [ ] DB data nằm trên volume/storage đúng ownership và có backup ngoài host.
- [ ] Không dùng `down -v` làm bước deploy/migrate/rollback mặc định.
- [ ] Image base/dependency có provenance/scan/pinning và kiểm thử.
- [ ] Có monitoring cho `unhealthy`, migration non-zero, API 503, logs và tài nguyên DB.
- [ ] Có owner/maintenance window, RTO/RPO và runbook ứng phó khi migration lỗi.
- [ ] CI fail closed nếu migration hoặc smoke chưa chạy/không đạt.
- [ ] Đã đối chiếu Docker context/project name/volumes trước khi chạy lệnh có side effect.

## 20. Tổng kết

- **Đúng thứ tự chưa đủ; cần đúng trạng thái.** Container DB `started` khác DB `healthy`, và DB `healthy` khác schema đã migration.
- **`depends_on.condition: service_healthy`** phù hợp để migrator và API chờ dependency readiness ban đầu.
- **`depends_on.condition: service_completed_successfully`** phù hợp để API chờ **migration job exit 0**.
- **Migrator là one-off job** với `restart: "no"`, `psql -v ON_ERROR_STOP=1` và SQL transaction khi hỗ trợ.
- **Migration ledger + version guard + advisory lock** giúp rerun an toàn và chống tranh chấp, nhưng Compose không cung cấp exactly-once bảo đảm xuyên mọi job/host.
- **Healthcheck API nên kiểm nghiệp vụ tối thiểu** như migration version/bảng cần thiết; healthcheck không nên chạy DDL hoặc ghi dữ liệu.
- **Smoke test là bước chấp nhận riêng**, kiểm tra API/DB đọc-ghi thực, không thay bằng `docker compose config --quiet` hoặc `pg_isready`.
- **Cập nhật SQL/ảnh ứng dụng cần quy trình release tường minh**: exited migration job không chắc tự rerun khi file bind thay đổi.
- **Rollback ứng dụng không tự rollback schema hoặc dữ liệu**; cần backward compatibility, migration strategy, backup và restore drills.
- **Named volume giữ dữ liệu sau down/up thông thường nhưng không là backup**. Không dùng `down -v` để chữa lỗi migration.
- **Compose startup gate không thay CI deployment gate hoặc HA cấp host**. Với production cần kiểm soát security, monitor, incident response và architecture phù hợp.

### Tài liệu chính thức để tham khảo

- [Docker Docs — Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Compose services: depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on)
- [Docker Docs — Compose services: healthcheck](https://docs.docker.com/reference/compose-file/services/#healthcheck)
- [Docker Docs — Compose application model](https://docs.docker.com/compose/intro/compose-application-model/)
- [Docker Docs — Compose profiles](https://docs.docker.com/compose/how-tos/profiles/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Docs — docker compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/)
- [Docker Docs — Use Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/)
- [PostgreSQL — psql](https://www.postgresql.org/docs/current/app-psql.html)
- [PostgreSQL — Transaction management](https://www.postgresql.org/docs/current/tutorial-transactions.html)
- [PostgreSQL — Advisory locks](https://www.postgresql.org/docs/current/explicit-locking.html#ADVISORY-LOCKS)
- [PostgreSQL — Data Definition](https://www.postgresql.org/docs/current/ddl.html)
- [PostgreSQL — Backup and Restore](https://www.postgresql.org/docs/current/backup.html)

Khi thiết kế một stack Compose có migration, hãy hỏi **“API đang đợi điều kiện gì?”** thay vì chỉ hỏi “service nào chạy trước?”. Một hệ thống đáng tin không để API truy cập schema chưa sẵn sàng, không đánh đồng one-off job với exactly-once và luôn giữ được bằng chứng migration thành công trước khi chấp nhận traffic.
