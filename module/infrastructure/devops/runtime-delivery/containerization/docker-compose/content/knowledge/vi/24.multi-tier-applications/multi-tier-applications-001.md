# Mô hình hóa frontend, API, cơ sở dữ liệu, cache và hàng đợi trong Docker Compose

Một ứng dụng web có thể bắt đầu từ một container duy nhất, nhưng khi cần phục vụ giao diện, xử lý nghiệp vụ, lưu dữ liệu, tăng tốc truy vấn và xử lý công việc nền, kiến trúc thường được tách thành nhiều **tầng (tier)**. Docker Compose giúp biểu diễn các tầng này dưới dạng **service**, kết nối chúng qua **network**, gắn dữ liệu vào **volume**, cấp cấu hình/secret có kiểm soát và xác định điều kiện khởi động bằng **healthcheck**.

Điểm quan trọng nhất không phải là “đưa năm image vào một file YAML”, mà là **định nghĩa ranh giới trách nhiệm và luồng giao tiếp**. Trình duyệt của người dùng không thể tự phân giải hostname Compose như `api` hay `db`; frontend cần một điểm vào HTTP phù hợp. API nên truy cập database bằng tên service và cổng nội bộ, không publish cổng database ra host nếu không cần. Cache không phải nguồn dữ liệu gốc. Queue lưu thông điệp chờ xử lý, còn worker tiêu thụ công việc bất đồng bộ. Những khác biệt này quyết định cách đặt network, healthcheck, volume và cơ chế phục hồi.

Bài học thuộc chương **Ứng dụng nhiều tầng** của module **DEVOPS_DOCKER_COMPOSE**. Ta sẽ xây một stack thực hành gồm **frontend Nginx, API Python, PostgreSQL, Redis, RabbitMQ và worker Python**. Trong đó PostgreSQL là dữ liệu nguồn, Redis là cache có TTL, RabbitMQ chuyển tác vụ nền, còn worker cập nhật trạng thái công việc. Bài học bao gồm cả thiết kế, YAML chạy được, kiểm tra dữ liệu và cách xử lý sự cố.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò của **frontend**, **API**, **database**, **cache**, **message queue** và **worker**.
2. Vẽ luồng request đồng bộ và luồng xử lý job bất đồng bộ; chỉ ra tầng nào giữ trạng thái lâu dài.
3. Chọn đúng service name, cổng nội bộ, cổng host và network trong một project Compose.
4. Tổ chức một điểm vào HTTP duy nhất bằng Nginx reverse proxy để trình duyệt gọi API **cùng origin**.
5. Dùng `depends_on: condition: service_healthy` để điều phối khởi động mà không nhầm nó với cơ chế phục hồi liên tục.
6. Gắn named volume cho PostgreSQL/RabbitMQ, giữ Redis cache có thể tái tạo và cấp mật khẩu PostgreSQL qua Compose secret dạng file.
7. Phân biệt cache hit/miss, TTL, queue durable, message acknowledgement, idempotency và giới hạn nhất quán.
8. Kiểm chứng toàn bộ pipeline: tạo job qua HTTP → API ghi database → phát message → worker xử lý → API trả trạng thái hoàn thành.
9. Biết cách kiểm tra, dừng, tạo lại và dọn project **mà không xóa nhầm dữ liệu**.

**Yêu cầu:** Docker Engine/Docker Desktop và Docker Compose plugin v2, khả năng tải image từ registry và truy cập mạng để build các thư viện Python. Lab dùng cổng host `127.0.0.1:8080`; cần có quyền tạo container, image, volume, network trên Docker host. Chỉ dùng dữ liệu giả trên máy phát triển/CI, **không triển khai nguyên cấu hình lab ra Internet hoặc production**.

## 2. Nhìn kiến trúc từ trách nhiệm và nguồn dữ liệu

| Tầng / service | Vai trò | Có giữ dữ liệu nguồn? | Đường giao tiếp chính |
| --- | --- | --- | --- |
| **Frontend** `frontend` | Phục vụ HTML/JS, reverse proxy đường dẫn `/api/` | Không; static asset có thể nằm trong image/bind mount | Browser → frontend:80 → API |
| **API** `api` | Kiểm tra input, xử lý HTTP, ghi job, đọc trạng thái, publish message | Không nên coi filesystem container là nguồn dữ liệu | Frontend → api:8000 → db/cache/queue |
| **Database** `db` | Lưu job và trạng thái nghiệp vụ bền vững | **Có**; PostgreSQL trên named volume | API/worker → db:5432 |
| **Cache** `cache` | Giữ bản sao kết quả truy vấn trong thời gian ngắn | **Không**; mất cache có thể đọc lại DB | API → cache:6379 |
| **Queue** `queue` | Nhận và phân phối công việc bất đồng bộ | Có trạng thái broker/message cần quản lý | API → queue:5672 → worker |
| **Worker** `worker` | Lấy job từ queue, xử lý và cập nhật DB | Không; kết quả ghi vào DB | Worker → queue và db |

**Cache không phải database:** dùng Redis để tăng tốc truy cập **không** có nghĩa dữ liệu chỉ nên lưu ở Redis. Nếu cache trống sau restart, ứng dụng phải có khả năng đọc dữ liệu gốc rồi dựng lại cache. Ngược lại, PostgreSQL lưu trạng thái nghiệp vụ cần backup, migration và cơ chế phục hồi.

**Queue không phải worker:** RabbitMQ nhận message và cung cấp cơ chế giao/nhận/ack; bản thân queue **không thực thi công việc**. Worker là một tiến trình độc lập, có thể scale/được restart riêng và phải xử lý message trùng lặp đúng cách.

### 2.1. Sơ đồ giao tiếp giữa các tầng

```mermaid
flowchart LR
    B["Trình duyệt"] -->|"HTTP :8080 trên host"| F["frontend / Nginx"]
    F -->|"HTTP api:8000"| A["api / Python"]
    A -->|"SQL db:5432"| D[("PostgreSQL\nnguồn dữ liệu")]
    A -->|"cache:6379"| C[("Redis\ncache TTL")]
    A -->|"AMQP queue:5672"| Q[["RabbitMQ\nhàng đợi"]]
    Q -->|"delivery + ack"| W["worker / Python"]
    W -->|"UPDATE jobs"| D
```

Mũi tên thể hiện **đường giao tiếp**, không có nghĩa tất cả service phải có cổng publish ra host. Trong lab, **chỉ frontend** có host port. Docker network tự cung cấp service DNS cho những container được nối vào cùng network tương ứng.

### 2.2. Luồng đồng bộ: browser → frontend → API

Ví dụ người dùng mở `http://127.0.0.1:8080/`:

1. Browser kết nối **host port 8080**, nhận HTML/JavaScript từ Nginx.
2. JavaScript gửi `GET /api/jobs` hoặc `POST /api/jobs` tới **cùng origin** `127.0.0.1:8080`.
3. Nginx chuyển request tới hostname Compose `api` và **container port 8000**.
4. API đọc PostgreSQL hoặc Redis và trả JSON.
5. Nginx trả response về browser.

Browser **không biết** DNS nội bộ `api`. Không viết `fetch("http://api:8000/jobs")` trong JavaScript chạy ở máy người dùng: tên `api` chỉ được Docker DNS phân giải **từ container trên network phù hợp**, không mặc nhiên được trình duyệt bên ngoài phân giải.

### 2.3. Luồng bất đồng bộ: tạo job rồi cập nhật kết quả

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant F as Frontend
    participant A as API
    participant D as PostgreSQL
    participant Q as RabbitMQ
    participant W as Worker
    U->>F: Submit job
    F->>A: POST /jobs
    A->>D: INSERT job status=queued
    A->>Q: Publish {id}
    A-->>F: HTTP 202 Accepted + job id
    Q->>W: Deliver message
    W->>D: UPDATE job status=done
    W->>Q: ACK khi cập nhật DB thành công
    F->>A: GET /jobs
    A->>D: SELECT trạng thái
    A-->>F: queued / done
```

**HTTP 202 không có nghĩa job đã hoàn tất.** Nó chỉ có nghĩa API đã chấp nhận công việc theo quy ước của endpoint. Frontend cần hỏi trạng thái sau đó, hoặc hệ thống thật có thể dùng WebSocket/SSE/push notification.

**Bẫy quan trọng:** ghi DB thành công rồi publish RabbitMQ thất bại có thể để lại row `queued` mà không có message. Lab giải thích rủi ro này và không tự xưng đã giải quyết tính nhất quán phân tán. Production nên xem xét **transactional outbox**, retry có idempotency, publisher confirms và reconciliation.

## 3. Thiết kế service, network và cổng trước khi viết YAML

Mô hình có hai Docker network:

- **`edge`:** nối `frontend` với `api`. Chỉ frontend publish cổng trên loopback host.
- **`private`:** nối `api`, `worker`, `db`, `cache`, `queue`. Các service dữ liệu không publish port ra host.

```mermaid
flowchart TB
    subgraph E["edge network"]
      F["frontend"]
      A["api"]
    end
    subgraph P["private network"]
      A2["api (cùng container)"]
      W["worker"]
      D["db"]
      C["cache"]
      Q["queue"]
    end
    A --- A2
    F --> A
    A2 --> D
    A2 --> C
    A2 --> Q
    W --> D
    W --> Q
```

Trong Compose, **một service có thể tham gia nhiều network**. `api` nối cả `edge` và `private`. Hai hộp api trong sơ đồ là **một container logic**, được biểu diễn hai lần để thấy hai phía mạng.

### 3.1. Bảng địa chỉ và cổng

| Từ đâu | Muốn tới | Địa chỉ dùng | Có cần `ports` trên service đích? |
| --- | --- | --- | --- |
| Browser trên host | Frontend | `http://127.0.0.1:8080/` | **Có** ở frontend |
| Nginx trong frontend | API | `http://api:8000/` | **Không**, cùng `edge` |
| API trong container | PostgreSQL | `db:5432` | **Không**, cùng `private` |
| API trong container | Redis | `cache:6379` | **Không**, cùng `private` |
| API/worker | RabbitMQ | `queue:5672` | **Không**, cùng `private` |
| Worker | PostgreSQL | `db:5432` | **Không**, cùng `private` |

**Không hard-code IP container.** Sau `docker compose up`, recreate hoặc thay network, IP của container có thể đổi. Docker DNS cho phép gọi theo **service name** khi cả hai bên có network phù hợp.

### 3.2. Network không thay thế xác thực

Không publish cổng DB/queue/Redis ra host là một lớp giảm bề mặt truy cập, nhưng **không phải kiểm soát danh tính đầy đủ**. Các container có quyền tham gia cùng network vẫn có thể gửi kết nối tới service. Với production cần xác thực, quyền tối thiểu, TLS khi phù hợp, secrets manager, chính sách egress và kiểm soát Docker daemon.

Lab có Redis không bật auth và RabbitMQ dùng credential **giả, cố định trong YAML**. Những lựa chọn này giúp bài dễ chạy **trong môi trường học tập biệt lập**, không phải cấu hình an toàn cho triển khai thực tế.

## 4. Cấu trúc dự án thực hành

Tạo một thư mục trống riêng, ví dụ `multi-tier-lab`, với cấu trúc:

```text
multi-tier-lab/
├── compose.yaml
├── .gitignore
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── api.py
│   └── worker.py
├── db/
│   └── init.sql
├── frontend/
│   ├── nginx.conf
│   └── index.html
└── secrets/
    └── db_password.txt
```

**Không commit** `secrets/db_password.txt` vào Git. Dùng mật khẩu demo không có giá trị truy cập thật. Mọi lệnh `docker compose` trong bài chạy từ **thư mục `multi-tier-lab`** để relative path đúng.

Tệp `.gitignore`:

```gitignore
secrets/
.env
.env.*
!.env.example
__pycache__/
*.pyc
```

Tạo file `secrets/db_password.txt` với **một dòng nội dung thử nghiệm**:

```text
training-db-password-not-real
```

Trên shell POSIX có thể tạo thư mục/file:

```bash
mkdir -p backend db frontend secrets
printf 'training-db-password-not-real\n' > secrets/db_password.txt
chmod 600 secrets/db_password.txt
```

Trên Windows, có thể tạo file bằng editor, giữ nội dung giả, tránh ghi credential thật trong terminal. Cách đặt quyền file phụ thuộc hệ điều hành/driver mount; với môi trường thực cần provisioning secrets và quyền phù hợp.

**Lưu ý:** `.gitignore` không xóa dữ liệu từng được commit trước đó khỏi lịch sử Git. Nếu credential thật bị lộ, phải **thu hồi/rotation ở hệ thống xác thực** chứ không chỉ thêm ignore rule.

## 5. Database: bảng jobs là nguồn trạng thái nghiệp vụ

Tạo `db/init.sql`:

```sql
CREATE TABLE IF NOT EXISTS jobs (
    id           TEXT PRIMARY KEY,
    title        TEXT NOT NULL,
    status       TEXT NOT NULL DEFAULT 'queued',
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at TIMESTAMPTZ
);
```

Vai trò:

- `id` là khóa định danh job, phục vụ **idempotency** ở mức đơn giản của worker.
- `title` là dữ liệu demo; dữ liệu đầu vào không được chèn trực tiếp vào SQL string.
- `status` chuyển từ `queued` sang `done`.
- `created_at` và `completed_at` phục vụ quan sát quy trình.

Tệp SQL được mount vào `/docker-entrypoint-initdb.d/001-init.sql` của image PostgreSQL. **Script init chỉ được chạy khi PostgreSQL khởi tạo một data directory mới/trống.** Sau khi named volume đã có cluster, sửa `init.sql` rồi `up` **không tự chạy lại migration**.

Trong dự án thật, hãy dùng một công cụ migration có phiên bản (Alembic, Flyway, Liquibase hoặc công cụ phù hợp), có kế hoạch rollback/backup. **Không dùng `down -v` chỉ để áp dụng migration** vì có thể xóa toàn bộ dữ liệu database.

## 6. Backend image dùng chung thư viện cho API và worker

Tạo `backend/requirements.txt`:

```text
psycopg[binary]>=3.2,<4
redis>=5,<7
pika>=1.3,<2
```

Ba thư viện lần lượt kết nối PostgreSQL, Redis và RabbitMQ/AMQP. Version range giúp lab dễ cài ở môi trường học tập nhưng **không khóa chính xác dependency**; với CI/production cần lock file, pin image digest, quét lỗ hổng và chính sách nâng cấp được kiểm soát.

Tạo `backend/Dockerfile`:

```dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY api.py worker.py /app/
```

API và worker cùng một **cơ sở mã/thư viện**, nhưng **chạy bằng hai service khác nhau** với command khác nhau. Trong lab, Compose có thể build cùng Dockerfile cho cả hai image tag riêng; cách này rõ ràng hơn khi giới thiệu lần đầu, dù có thể build trùng lớp. Khi tối ưu dự án thật, cân nhắc một image đã build/publish với digest xác định dùng chung cho API và worker.

**Không chép secret vào Dockerfile hoặc build context.** Thư mục build `./backend` không chứa `secrets/`, và secret database chỉ được cấp cho container ở runtime. Ở production nên bổ sung user không đặc quyền, kiểm soát image và dependency pinning.

## 7. API: nhận request, lưu DB, dùng cache và phát job

Tạo `backend/api.py`:

```python
import json
import os
import socket
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pika
import psycopg
import redis


def db_connection():
    return psycopg.connect(
        host=os.environ["DB_HOST"],
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=Path("/run/secrets/db_password").read_text().strip(),
        connect_timeout=3,
    )


def cache_client():
    return redis.Redis(
        host=os.environ["CACHE_HOST"],
        port=6379,
        decode_responses=True,
        socket_connect_timeout=2,
        socket_timeout=2,
    )


def rabbit_connection():
    credentials = pika.PlainCredentials(
        os.environ["MQ_USER"], os.environ["MQ_PASSWORD"]
    )
    return pika.BlockingConnection(
        pika.ConnectionParameters(
            host=os.environ["MQ_HOST"],
            port=5672,
            credentials=credentials,
            blocked_connection_timeout=5,
            connection_attempts=3,
            retry_delay=1,
        )
    )


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, document):
        payload = json.dumps(document, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        try:
            if self.path == "/health":
                with db_connection() as db:
                    db.execute("SELECT 1 FROM jobs LIMIT 1")
                cache_client().ping()
                with socket.create_connection(
                    (os.environ["MQ_HOST"], 5672), timeout=2
                ):
                    pass
                self.reply(200, {"status": "ready"})
                return

            if self.path == "/jobs":
                with db_connection() as db:
                    rows = db.execute(
                        "SELECT id, title, status FROM jobs "
                        "ORDER BY created_at DESC LIMIT 20"
                    ).fetchall()
                self.reply(
                    200,
                    {
                        "jobs": [
                            {"id": row[0], "title": row[1], "status": row[2]}
                            for row in rows
                        ]
                    },
                )
                return

            if self.path == "/stats":
                cache = cache_client()
                cached = cache.get("stats:jobs")
                if cached is not None:
                    self.reply(200, json.loads(cached))
                    return
                with db_connection() as db:
                    queued, done = db.execute(
                        "SELECT "
                        "count(*) FILTER (WHERE status = 'queued'), "
                        "count(*) FILTER (WHERE status = 'done') "
                        "FROM jobs"
                    ).fetchone()
                result = {"queued": queued, "done": done}
                cache.setex("stats:jobs", 5, json.dumps(result))
                self.reply(200, result)
                return

            self.reply(404, {"error": "not_found"})
        except Exception as error:
            print("get-failed", type(error).__name__, flush=True)
            self.reply(503, {"error": "dependency_unavailable"})

    def do_POST(self):
        if self.path != "/jobs":
            self.reply(404, {"error": "not_found"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 2 or length > 4096:
                self.reply(400, {"error": "invalid_body_size"})
                return

            document = json.loads(self.rfile.read(length))
            title = document.get("title")
            if not isinstance(title, str) or not 1 <= len(title.strip()) <= 100:
                self.reply(400, {"error": "invalid_title"})
                return

            job_id = uuid.uuid4().hex
            with db_connection() as db:
                db.execute(
                    "INSERT INTO jobs (id, title, status) "
                    "VALUES (%s, %s, 'queued')",
                    (job_id, title.strip()),
                )

            # Lab: DB commit diễn ra trước publish; có rủi ro
            # trạng thái queued bị bỏ lại nếu publish thất bại.
            connection = rabbit_connection()
            try:
                channel = connection.channel()
                channel.queue_declare(queue="jobs", durable=True)
                channel.confirm_delivery()
                channel.basic_publish(
                    exchange="",
                    routing_key="jobs",
                    body=json.dumps({"id": job_id}).encode("utf-8"),
                    properties=pika.BasicProperties(delivery_mode=2),
                    mandatory=True,
                )
            finally:
                if not connection.is_closed:
                    connection.close()

            self.reply(202, {"id": job_id, "status": "queued"})
        except (ValueError, json.JSONDecodeError, AttributeError):
            self.reply(400, {"error": "invalid_json"})
        except Exception as error:
            print("post-failed", type(error).__name__, flush=True)
            self.reply(503, {"error": "dependency_unavailable"})

    def log_message(self, fmt, *args):
        # Không in HTTP Authorization, body hay connection strings.
        print("http-request", flush=True)


print("api-listening-8000", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

### 7.1. Đọc đường đi của từng endpoint

| Endpoint API nội bộ | Tác vụ | Phụ thuộc |
| --- | --- | --- |
| `GET /health` | Thử DB, Redis và khả năng mở TCP tới broker | DB + Redis + RabbitMQ |
| `GET /jobs` | Đọc danh sách 20 job gần nhất | PostgreSQL |
| `GET /stats` | Ưu tiên Redis cache; miss thì đọc DB và cache 5 giây | Redis + PostgreSQL khi miss |
| `POST /jobs` | Validate, INSERT job, publish RabbitMQ | PostgreSQL + RabbitMQ |

**Giới hạn readiness:** socket TCP tới RabbitMQ trong `/health` chỉ cho biết cổng broker đang mở, **không chứng minh đăng nhập AMQP/publish đã thành công**. Trong Compose còn có healthcheck RabbitMQ riêng. Production nên thiết kế readiness phù hợp nhưng không gửi các probe nặng hoặc giao dịch có tác dụng phụ quá thường xuyên.

### 7.2. Vì sao dùng truy vấn tham số?

Trong `POST /jobs`:

```python
db.execute(
    "INSERT INTO jobs (id, title, status) VALUES (%s, %s, 'queued')",
    (job_id, title.strip()),
)
```

Dữ liệu `title` được truyền **qua tham số**, không nối trực tiếp thành SQL string; cách này giảm nguy cơ SQL injection. Ứng dụng production còn cần xác thực, giới hạn rate, kiểm tra dữ liệu theo nghiệp vụ, transaction boundary rõ ràng và cơ chế chống gửi trùng.

### 7.3. Redis cache mang tính nhất thời

`GET /stats` lấy dữ liệu theo quy tắc:

```text
GET stats:jobs trên Redis
    ├─ hit  → trả JSON từ cache
    └─ miss → SELECT COUNT từ PostgreSQL
                → SETEX stats:jobs TTL=5 giây
                → trả JSON
```

Do có TTL, số lượng `queued/done` **có thể chậm tối đa khoảng một chu kỳ cache** so với DB. Trong bài này, `GET /jobs` đọc thẳng PostgreSQL để thấy trạng thái gần nhất. Cache là **bản sao có thể tái tạo**, không phải nơi lưu job duy nhất.

Trong production có thể cần invalidation khi worker cập nhật DB, TTL được chọn theo SLA, chống cache stampede và chính sách xử lý khi cache chết. Không giả định “Redis được cache” đồng nghĩa dữ liệu luôn chính xác ngay tức thì.

## 8. Worker: xử lý message rồi mới ACK

Tạo `backend/worker.py`:

```python
import json
import os
import time
from pathlib import Path

import pika
import psycopg


def db_connection():
    return psycopg.connect(
        host=os.environ["DB_HOST"],
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=Path("/run/secrets/db_password").read_text().strip(),
        connect_timeout=3,
    )


def rabbit_connection():
    credentials = pika.PlainCredentials(
        os.environ["MQ_USER"], os.environ["MQ_PASSWORD"]
    )
    return pika.BlockingConnection(
        pika.ConnectionParameters(
            host=os.environ["MQ_HOST"],
            port=5672,
            credentials=credentials,
            blocked_connection_timeout=5,
        )
    )


def handle_message(channel, delivery, properties, body):
    try:
        document = json.loads(body)
        job_id = document["id"]

        # Mô phỏng xử lý công việc ngắn trong lab.
        time.sleep(1)

        with db_connection() as db:
            db.execute(
                "UPDATE jobs SET status = 'done', "
                "completed_at = now() WHERE id = %s",
                (job_id,),
            )

        # Chỉ ACK sau khi giao dịch database đã commit.
        channel.basic_ack(delivery_tag=delivery.delivery_tag)
        print("job-processed", str(job_id)[:8], flush=True)
    except Exception as error:
        # Ném lỗi để connection bị đóng và message chưa ACK có
        # thể được broker redeliver. Lab chưa có DLQ/retry limit.
        print("worker-processing-error", type(error).__name__, flush=True)
        raise


while True:
    connection = None
    try:
        connection = rabbit_connection()
        channel = connection.channel()
        channel.queue_declare(queue="jobs", durable=True)
        channel.basic_qos(prefetch_count=1)
        channel.basic_consume(
            queue="jobs",
            on_message_callback=handle_message,
            auto_ack=False,
        )
        print("worker-consuming", flush=True)
        channel.start_consuming()
    except Exception as error:
        print("worker-reconnecting", type(error).__name__, flush=True)
        time.sleep(3)
    finally:
        if connection is not None and not connection.is_closed:
            try:
                connection.close()
            except Exception:
                pass
```

Giải thích:

- `queue_declare(..., durable=True)` yêu cầu hàng đợi được khai durable; API và worker phải **đồng thuận cùng tên và thuộc tính**.
- API publish với `delivery_mode=2` và bật publisher confirms ở mức minh họa.
- `auto_ack=False` yêu cầu **worker tự ACK** sau khi đã xử lý.
- `basic_qos(prefetch_count=1)` hạn chế số message chưa ACK một worker nhận cùng lúc.
- Câu lệnh `UPDATE jobs ... WHERE id = %s` có thể chạy lại trên cùng ID mà không tạo một row mới. Đây là **idempotency mức tối thiểu**, chưa xử lý mọi side effect ngoài database.
- Nếu worker crash sau DB commit nhưng trước ACK, broker có thể phát lại message: đây là đặc điểm **at-least-once**, không phải bug ngẫu nhiên.

**Không xem lab là một hệ thống retry hoàn chỉnh.** Message hỏng vĩnh viễn có thể liên tục được redeliver khi worker reconnect. Production cần **dead-letter queue (DLQ)**, retry có giới hạn/backoff, giới hạn payload, idempotency key và khả năng quan sát lag/message failure.

## 9. Frontend: một origin cho HTML và API

Tạo `frontend/nginx.conf`:

```nginx
events {}

http {
    server {
        listen 80;
        server_name _;

        root /usr/share/nginx/html;
        index index.html;

        location / {
            try_files $uri $uri/ /index.html;
        }

        location /api/ {
            proxy_pass http://api:8000/;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
        }
    }
}
```

**Dấu gạch chéo ở cuối `proxy_pass http://api:8000/;` có ý nghĩa**: với `location /api/` này, Nginx chuyển `/api/jobs` thành `/jobs` gửi tới Python API. Nếu thay cách khai `proxy_pass`, phải kiểm tra quy tắc rewrite path, tránh API nhận nhầm `/api/jobs` và trả 404.

Tạo `frontend/index.html`:

```html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Multi-tier Compose Lab</title>
</head>
<body>
  <h1>Multi-tier Compose Lab</h1>
  <form id="form">
    <label>
      Công việc:
      <input id="title" maxlength="100" value="Kiểm tra hàng đợi">
    </label>
    <button type="submit">Gửi công việc</button>
  </form>
  <p id="message">Sẵn sàng</p>
  <p id="stats"></p>
  <ul id="jobs"></ul>
  <button id="refresh" type="button">Làm mới trạng thái</button>

  <script>
    const form = document.getElementById("form");
    const message = document.getElementById("message");
    const jobs = document.getElementById("jobs");
    const stats = document.getElementById("stats");

    async function refresh() {
      const response = await fetch("/api/jobs");
      if (!response.ok) throw new Error("HTTP " + response.status);
      const data = await response.json();
      jobs.replaceChildren();
      for (const job of data.jobs) {
        const li = document.createElement("li");
        // textContent tránh chèn HTML trực tiếp từ title của người dùng.
        li.textContent = job.id.slice(0, 8) + " — " +
          job.title + " — " + job.status;
        jobs.appendChild(li);
      }

      const summaryResponse = await fetch("/api/stats");
      if (!summaryResponse.ok) {
        stats.textContent = "Không đọc được thống kê";
      } else {
        const summary = await summaryResponse.json();
        stats.textContent = "Queued: " + summary.queued +
          " / Done: " + summary.done + " (cache TTL 5 giây)";
      }
    }

    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      try {
        const title = document.getElementById("title").value;
        const response = await fetch("/api/jobs", {
          method: "POST",
          headers: {"Content-Type": "application/json"},
          body: JSON.stringify({title}),
        });
        if (!response.ok) throw new Error("HTTP " + response.status);
        const result = await response.json();
        message.textContent = "Đã nhận job " + result.id.slice(0, 8);
        await refresh();
      } catch (error) {
        message.textContent = "Lỗi: " + error.message;
      }
    });

    document.getElementById("refresh").addEventListener("click", async () => {
      try {
        await refresh();
      } catch (error) {
        message.textContent = "Lỗi: " + error.message;
      }
    });

    refresh().catch((error) => {
      message.textContent = "Không đọc được API: " + error.message;
    });
  </script>
</body>
</html>
```

Trong trình duyệt, `fetch("/api/jobs")` dùng **same-origin** với trang HTML. Nhờ Nginx reverse proxy, không cần hard-code hostname Compose trong JavaScript và không cần bật CORS chỉ để chạy lab này.

**Lưu ý về proxy khi API recreate:** với cấu hình Nginx tối giản ở trên, Nginx có thể giữ địa chỉ IP upstream đã phân giải khi khởi động. Nếu API bị recreate và đổi IP trong khi frontend vẫn chạy, proxy có thể cần **reload/recreate** để phân giải lại tên `api`. Production nên xem xét cấu hình resolver động/điểm vào service ổn định tương thích với Docker DNS và chiến lược deploy.

## 10. Compose.yaml: ghép đủ sáu service và hai network

Tạo `compose.yaml` ở thư mục gốc lab:

```yaml
name: multi-tier-lab

x-backend-env: &backend-env
  DB_HOST: db
  DB_NAME: appdb
  DB_USER: app
  CACHE_HOST: cache
  MQ_HOST: queue
  MQ_USER: labuser
  MQ_PASSWORD: training-queue-pass-not-real

services:
  frontend:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    volumes:
      - ./frontend/nginx.conf:/etc/nginx/nginx.conf:ro
      - ./frontend/index.html:/usr/share/nginx/html/index.html:ro
    networks:
      - edge
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/ || exit 1"]
      interval: 10s
      timeout: 3s
      retries: 10

  api:
    build:
      context: ./backend
    image: multi-tier-lab-api:local
    command: ["python", "-u", "api.py"]
    environment:
      <<: *backend-env
    secrets:
      - db_password
    networks:
      - edge
      - private
    depends_on:
      db:
        condition: service_healthy
      cache:
        condition: service_healthy
      queue:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 15s

  worker:
    build:
      context: ./backend
    image: multi-tier-lab-worker:local
    command: ["python", "-u", "worker.py"]
    environment:
      <<: *backend-env
    secrets:
      - db_password
    networks:
      - private
    depends_on:
      db:
        condition: service_healthy
      queue:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: app
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg-data:/var/lib/postgresql/data
      - ./db/init.sql:/docker-entrypoint-initdb.d/001-init.sql:ro
    networks:
      - private
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $$POSTGRES_USER -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 15
      start_period: 10s

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--save", "", "--appendonly", "no"]
    networks:
      - private
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

  queue:
    image: rabbitmq:4-alpine
    hostname: queue
    environment:
      RABBITMQ_NODENAME: rabbit@queue
      RABBITMQ_DEFAULT_USER: labuser
      RABBITMQ_DEFAULT_PASS: training-queue-pass-not-real
    volumes:
      - mq-data:/var/lib/rabbitmq
    networks:
      - private
    healthcheck:
      test: ["CMD-SHELL", "rabbitmq-diagnostics -q check_running"]
      interval: 10s
      timeout: 5s
      retries: 15
      start_period: 20s

  smoke:
    image: python:3.12-alpine
    profiles: ["test"]
    command:
      - python
      - -c
      - |
        import urllib.request
        with urllib.request.urlopen(
            "http://api:8000/health", timeout=5
        ) as response:
            assert response.status == 200
        print("smoke-PASS", flush=True)
    networks:
      - edge
    depends_on:
      api:
        condition: service_healthy

networks:
  edge:
  private:
    internal: true

volumes:
  pg-data:
  mq-data:

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

### 10.1. Đọc file theo nhóm trách nhiệm

| Thành phần Compose | Tại sao được khai |
| --- | --- |
| `services.frontend.ports` | Chỉ frontend được truy cập từ host; bind `127.0.0.1` để không mở tất cả interface |
| `services.api.networks` | API nối cả network phục vụ frontend lẫn network dữ liệu |
| `services.db/cache/queue.networks` | DB/cache/queue không tham gia `edge`, không publish host port |
| `services.worker.networks` | Worker chỉ dùng `private`, không cần nhận HTTP từ browser |
| `networks.private.internal: true` | Giảm khả năng routing từ network nội bộ ra bên ngoài theo cơ chế Docker, không thay quyền xác thực |
| `depends_on: service_healthy` | Chờ dependency được chọn đạt healthcheck trong quá trình startup |
| `pg-data:/var/lib/postgresql/data` | Giữ database cluster qua recreate/down-up |
| `mq-data:/var/lib/rabbitmq` | Giữ trạng thái broker trên volume; hostname/nodename ổn định giúp nhận dạng node khi recreate |
| `db_password` | Cấp mật khẩu DB dưới dạng file cho db/api/worker, không chép secret vào biến môi trường trực tiếp |
| `cache` không volume | Cache là bản sao có thể làm lại; dữ liệu cache mất khi container bị gỡ |
| `smoke.profiles: [test]` | Test một lần không khởi chạy mặc định cùng stack |

**Lưu ý về tên `private`:** đó là tên network do ta chọn. `internal: true` không biến Compose thành một hệ thống phân tách quyền production hoàn chỉnh; service `api` có chân trên cả hai mạng, nên logic ứng dụng vẫn là một điểm cần bảo vệ.

### 10.2. Vì sao healthcheck khác nhau?

- PostgreSQL dùng `pg_isready` để kiểm tra khả năng tiếp nhận kết nối, nhưng điều này **không kiểm chứng toàn bộ schema và quyền nghiệp vụ**.
- Redis dùng `redis-cli ping`, đủ nhẹ để phát hiện Redis trả lời trong lab.
- RabbitMQ dùng `rabbitmq-diagnostics -q check_running` để kiểm tra broker app trên node, không phải một message end-to-end.
- API dùng HTTP GET `/health`, có kiểm tra DB, Redis và khả năng mở socket broker.
- Frontend dùng HTTP GET tới chính Nginx; healthcheck này **không chứng minh API đã hoàn thành mọi tác vụ**, nên còn cần smoke/integration test.
- Worker là tiến trình tiêu thụ message **chạy nền**. Chỉ thấy worker container `running` chưa chứng minh có message được xử lý. Cần dùng đường đi end-to-end và xem log/DB.

**Healthcheck không tự restart container unhealthy.** `restart:` dựa trên vòng đời PID 1 theo chính sách Engine; không có cơ chế tự restart mặc định chỉ vì healthcheck chuyển `unhealthy`.

### 10.3. Lưu ý chính sách dữ liệu và mật khẩu

- PostgreSQL được cấp mật khẩu từ secret file khi khởi tạo. Nếu `pg-data` đã có cluster, **đổi file secret không tự đổi mật khẩu DB đang lưu trong cluster**. Rotation cần thao tác tại database và cập nhật client.
- RabbitMQ trong lab sử dụng chuỗi username/password **giả** tại `environment` cho dễ thực hành. Ở production phải dùng cách provision secrets, quyền truy cập và TLS phù hợp; không giữ password cố định trong Compose.
- Redis dùng cấu hình không xác thực, chỉ kết nối network riêng và không publish port. Chỉ dùng cho môi trường học tập biệt lập; cần bật ACL/auth/TLS khi triển khai phù hợp.
- Tài nguyên volume còn nằm trên host/Engine sau `down`, nên phải có backup nếu dữ liệu quan trọng.

## 11. Dựng stack và xác minh từng tầng

### 11.1. Kiểm tra file đầu vào

Trong thư mục `multi-tier-lab`, bảo đảm mọi file trên cây thư mục đã được tạo và file `secrets/db_password.txt` tồn tại.

Chạy:

```bash
docker compose version
docker compose config --quiet
docker compose config --services
```

Kỳ vọng danh sách service có `frontend`, `api`, `worker`, `db`, `cache` và `queue`; `smoke` được gắn profile `test` nên không chạy trong startup mặc định.

Trên môi trường thật, không nên in `docker compose config` đầy đủ vào log không kiểm soát vì các biến môi trường/metadata có thể lộ dữ liệu nhạy cảm. `config --quiet` phù hợp cho kiểm tra cú pháp/mô hình trước khi khởi chạy.

### 11.2. Build và up có chờ healthy

```bash
docker compose up -d --build --wait --wait-timeout 180
docker compose ps
```

- `--build` build các image API/worker từ `backend/Dockerfile` trước khi khởi động.
- `-d` chạy detached.
- `--wait` chờ trạng thái running/healthy theo cơ chế Compose, với giới hạn thời gian 180 giây trong ví dụ.
- Nếu phiên bản Compose không hỗ trợ `--wait` hoặc `--wait-timeout`, dùng `up -d --build` rồi kiểm tra `ps`/health/log thủ công.

**Đây là thời gian chờ tối đa của lệnh**, không phải cam kết mọi máy sẽ dựng xong trong khoảng đó. Lần đầu tải PostgreSQL/RabbitMQ hoặc cài thư viện Python có thể bị chậm vì network; build/download và runtime readiness là hai bước khác nhau.

Kỳ vọng:

- `db`, `cache`, `queue` báo healthy.
- `api`, `frontend` báo healthy.
- `worker` running và log có `worker-consuming`.
- `smoke` không khởi chạy mặc định vì thuộc profile `test`.

Xem log có chọn lọc:

```bash
docker compose logs --tail=50 db cache queue
docker compose logs --tail=50 api worker frontend
```

Nếu API chờ rất lâu, kiểm tra **DB init SQL**, RabbitMQ credentials, Docker network hoặc secret file; không vội `down -v`.

### 11.3. Kiểm tra HTTP và reverse proxy

Từ **máy host**:

```bash
curl -fsS http://127.0.0.1:8080/
curl -fsS http://127.0.0.1:8080/api/health
curl -fsS http://127.0.0.1:8080/api/stats
```

- URL `/` trả HTML giao diện.
- URL `/api/health` được Nginx chuyển thành `/health` của API, dự kiến JSON `{"status":"ready"}`.
- URL `/api/stats` trả JSON số job queued/done, ban đầu thường là 0/0.

Trên PowerShell nếu `curl` là alias, dùng `curl.exe`. Từ browser, mở `http://127.0.0.1:8080/` để xem giao diện.

**Không thử `http://api:8000/` từ browser trên host.** Tên service `api` chỉ được Docker DNS phân giải từ container cùng network. Việc frontend proxy thành công là bằng chứng tầng HTTP nội bộ đang kết nối đúng.

### 11.4. Gửi job qua API

Từ host:

```bash
curl -fsS -X POST http://127.0.0.1:8080/api/jobs \
  -H "Content-Type: application/json" \
  -d '{"title":"kiem-tra-hang-doi"}'
```

Với PowerShell, có thể viết một dòng để tránh khác cú pháp xuống dòng:

```powershell
curl.exe -fsS -X POST http://127.0.0.1:8080/api/jobs -H "Content-Type: application/json" -d '{"title":"kiem-tra-hang-doi"}'
```

Kết quả **minh họa**:

```json
{"id":"0af13d45c6ea40fab4239c02d44f1447","status":"queued"}
```

Giá trị `id` được sinh mới mỗi lần, không cố định. Response 202 có nghĩa job được nhận và message được publish theo luồng demo, **chưa phải đã xử lý xong**.

Sau khoảng ngắn, đọc danh sách:

```bash
curl -fsS http://127.0.0.1:8080/api/jobs
curl -fsS http://127.0.0.1:8080/api/stats
```

Bạn sẽ thấy job chuyển từ `queued` sang `done` nếu worker đang xử lý bình thường. Thống kê cache có thể chậm vài giây vì TTL.

### 11.5. Kiểm tra database, cache và queue từ đúng container

Không cần publish cổng quản trị của PostgreSQL/Redis/RabbitMQ ra host. Dùng `docker compose exec`:

```bash
docker compose exec db psql -U app -d appdb \
  -c "SELECT id, title, status FROM jobs ORDER BY created_at DESC LIMIT 5;"

docker compose exec cache redis-cli PING
docker compose exec cache redis-cli GET stats:jobs

docker compose exec queue rabbitmqctl list_queues \
  name messages_ready messages_unacknowledged
```

Khi chạy trên PowerShell, đặt mỗi lệnh trên **một dòng** nếu không dùng dấu continuation thích hợp của PowerShell.

**Kỳ vọng:**

- PostgreSQL hiển thị row job với trạng thái `done`.
- Redis PING trả `PONG`. Key `stats:jobs` có thể trả `(nil)` nếu TTL 5 giây đã hết, **không phải lỗi**.
- RabbitMQ có thể hiển thị queue tên `jobs` với `messages_ready=0` sau khi worker nhận và ACK hết việc. Cột chưa ACK thường bằng 0 khi worker đã hoàn tất.

Một queue trống **không tự chứng minh công việc thành công**: message có thể chưa được publish, đã ACK, bị bỏ hoặc đang ở trạng thái khác. Kết hợp log worker và row PostgreSQL mới xác minh end-to-end.

### 11.6. Chạy smoke test trong container tùy chọn

```bash
docker compose run --rm smoke
```

Kết quả mong đợi:

```text
smoke-PASS
```

Service `smoke` thuộc profile `test`. Lệnh `run --rm smoke` gọi đích danh test runner một lần và xóa container sau khi chạy; không cần bật toàn bộ profile hoặc publish port của smoke. Nó kiểm tra API từ **network `edge`**, không phụ thuộc cURL trên máy host.

Đây là **smoke test đơn giản**, không thay bài kiểm thử tạo job và worker xử lý thành công ở phần trên.

## 12. Quan sát từng tầng khi một service có sự cố

Một kiến trúc nhiều tầng cần **khả năng khoanh vùng lỗi**. Khi request từ trình duyệt thất bại, không nên restart tất cả service hoặc xóa volume ngay.

### 12.1. Nếu frontend trả 502 Bad Gateway

Có thể Nginx không kết nối được API. Kiểm tra:

```bash
docker compose ps
docker compose logs --tail=100 frontend api
docker compose exec frontend nginx -t
```

Những câu hỏi:

- API có đang chạy và healthy?
- Nginx đang proxy `api:8000` hay nhầm `localhost:8000`?
- Frontend và API có cùng network `edge`?
- API vừa recreate và đổi IP khiến Nginx chưa phân giải lại upstream?

Trong lab, có thể áp dụng lại frontend khi API đổi container:

```bash
docker compose up -d --force-recreate frontend
```

Đây là bước xử lý tình huống lab, không phải chiến lược high availability. Hệ thống thật cần resolver/routing và rollout phù hợp.

### 12.2. Nếu API trả 503 ở /health

Kiểm tra dependency theo thứ tự:

```bash
docker compose ps
docker compose logs --tail=100 api db cache queue
docker compose exec db pg_isready -U app -d appdb
docker compose exec cache redis-cli PING
docker compose exec queue rabbitmq-diagnostics -q check_running
```

- Nếu DB fail: xem init SQL, secret file, data volume và readiness.
- Nếu Redis fail: cache có thể được tái tạo, nhưng API demo xem Redis là dependency cho readiness.
- Nếu RabbitMQ fail: API có thể không publish job; frontend không nên báo job hoàn tất.
- Nếu healthcheck gọi nhầm port: trong container dùng cổng **8000**, không phải host port 8080.

`depends_on: condition: service_healthy` giúp sắp xếp **giai đoạn khởi động**, không tự bảo đảm dependency luôn hoạt động về sau. Ứng dụng vẫn cần retry/timeout/reconnect khi dịch vụ chết trong lúc đang chạy.

### 12.3. Nếu POST /jobs trả 202 nhưng job không chuyển done

Kiểm tra:

```bash
docker compose logs --tail=100 worker
docker compose exec queue rabbitmqctl list_queues \
  name messages_ready messages_unacknowledged
docker compose exec db psql -U app -d appdb \
  -c "SELECT id, status FROM jobs ORDER BY created_at DESC LIMIT 10;"
```

Các khả năng:

1. Worker không chạy/không đăng nhập được RabbitMQ.
2. Worker nhận message nhưng lỗi kết nối DB trước khi ACK.
3. Message bị redeliver sau crash; SQL update theo ID là một phần của idempotency.
4. API đã ghi row DB nhưng publish thất bại; đây là khoảng trống nhất quán của demo, cần outbox/reconciliation khi triển khai thật.
5. Job đã `done` nhưng endpoint `/stats` còn dữ liệu cache vài giây.

**Không dùng trạng thái `healthy` của broker làm bằng chứng job đã xử lý.** Healthcheck broker khác với nghiệp vụ worker.

### 12.4. Nếu database “mất” row sau recreate

Kiểm tra project name, tên named volume và mount của DB. `pg-data:/var/lib/postgresql/data` giữ dữ liệu qua recreate/down-up trên cùng Docker Engine **nếu chưa bị xóa volume**. Thay project name có thể tạo volume mới, khiến DB trông như bắt đầu lại.

Đừng chạy `docker compose down -v` để sửa lỗi: lệnh này có thể xóa chính volume chứa dữ liệu cần tìm. Ưu tiên:

```bash
docker compose config --volumes
docker volume ls
docker compose ps -a
docker compose logs --tail=100 db
```

Kiểm tra dữ liệu ở nguồn trước khi thay cấu hình và đặc biệt trước khi upgrade version PostgreSQL.

## 13. Thử nghiệm vòng đời: stop, recreate, down và dữ liệu bền vững

### 13.1. Dừng worker nhưng giữ API hoạt động

```bash
docker compose stop worker
```

Gửi thêm job từ frontend hoặc cURL. API vẫn có thể ghi row vào PostgreSQL và publish message vào RabbitMQ, nhưng **không có worker tiêu thụ**, nên job sẽ chờ trong queue.

Quan sát:

```bash
docker compose exec queue rabbitmqctl list_queues name messages_ready
curl -fsS http://127.0.0.1:8080/api/jobs
```

Sau đó:

```bash
docker compose start worker
docker compose logs --tail=50 worker
```

Các message phù hợp có thể được giao lại và trạng thái job chuyển sang `done`. **Queue durable + persistent message** giúp tăng khả năng giữ message khi broker restart có kiểm soát, nhưng không phải cam kết mọi failure đều không mất dữ liệu; production cần replication/quorum queues, backup và khuyến nghị chính thức của RabbitMQ.

### 13.2. Recreate API không có nghĩa phải xóa DB

Khi sửa `backend/api.py`, vì lab **COPY mã vào image lúc build**, cần build lại và recreate API:

```bash
docker compose up -d --build --force-recreate api
docker compose ps
```

Nếu frontend giữ upstream IP cũ sau khi API bị recreate, có thể recreate frontend theo bước xử lý ở trên. PostgreSQL volume và RabbitMQ volume không cần bị xóa chỉ vì code API thay đổi.

Khác với bind mount source code trong dev, image đã build **không tự thấy mã mới trên host** cho tới khi build lại.

### 13.3. Down rồi up: DB/queue giữ dữ liệu, cache có thể trống

```bash
docker compose down
docker compose up -d --build --wait --wait-timeout 180
curl -fsS http://127.0.0.1:8080/api/jobs
```

Đối chiếu:

| Thành phần | Mặc định qua `down` rồi `up` | Điều phải hiểu |
| --- | --- | --- |
| PostgreSQL `pg-data` | **Giữ dữ liệu** | Cùng project name và volume chưa xóa |
| RabbitMQ `mq-data` | **Giữ trạng thái broker** theo cấu hình volume/nodename | Không thay thế phương án HA/backup |
| Redis cache không volume | **Mất dữ liệu cache** khi container được tạo mới | API có thể dựng lại cache từ DB |
| API/worker containers | Được tạo mới | Code/config được quyết định bởi image và Compose |
| Frontend container | Được tạo mới | Static file mount vẫn nằm trên host |

Trong lab, `GET /jobs` vẫn trả các row đã lưu trong PostgreSQL, còn `GET /stats` cần cache lại kết quả trong Redis.

### 13.4. Dọn lab và cảnh báo xóa dữ liệu

Dọn container/network nhưng **giữ named volume**:

```bash
docker compose down
```

Đây là thao tác dọn mặc định được khuyến nghị cho môi trường còn dữ liệu muốn giữ.

Chỉ khi **chủ động muốn xóa dữ liệu demo** và đã kiểm tra đúng project:

```bash
# CHỈ DÙNG CHO LAB, KHÔNG DÙNG TRÊN DATA QUAN TRỌNG:
docker compose down -v
```

Cờ `-v` có thể xóa `pg-data` và `mq-data` thuộc project. **Không** dùng nó để “chạy lại migration”, “sửa healthcheck”, “nạp secret mới” hay “restart API”. Nếu một volume còn chứa dữ liệu cần khôi phục, phải backup trước.

## 14. Điểm cần bổ sung nếu chuyển từ lab sang hệ thống thật

Compose rất hữu ích cho development, integration test và một số quy mô triển khai có kiểm soát. Tuy nhiên, một lab chạy được **không đồng nghĩa kiến trúc đã sẵn sàng production**.

| Khía cạnh | Lab minh họa | Nâng cấp cần cân nhắc |
| --- | --- | --- |
| **Frontend** | Nginx HTTP trên loopback host | TLS, reverse proxy công khai có auth, rate limit, static assets version hóa |
| **API** | Python server thư viện chuẩn, không auth | Framework/server production, authentication, request validation, tracing, quotas |
| **Database** | PostgreSQL một instance, named volume | Backup/restore, migration, HA, monitoring, quyền tách role, mã hóa |
| **Cache** | Redis không auth, TTL 5 giây | ACL/TLS, eviction policy, chiến lược cache miss/invalidations, HA nếu cần |
| **Queue** | RabbitMQ một node, durable queue | Quorum queue, DLQ, retry/backoff, publisher confirms, capacity planning |
| **Worker** | Một consumer, ACK sau DB commit | Idempotency toàn diện, poison message handling, bounded concurrency, metrics |
| **Secrets** | DB password từ file, Rabbit credentials giả trong YAML | Secret manager, rotation, quyền tối thiểu, không hard-code credential |
| **Networking** | Hai Docker networks, chỉ frontend publish | Firewall, zero-trust/service auth nếu cần, TLS giữa service |
| **Healthcheck** | Probe từng service | Phân biệt liveness/readiness, tránh probe nặng, alerting |
| **Image/build** | Version range cho pip và image tags | Lock dependencies, pin digests, SBOM, scan CVE, cập nhật có kiểm soát |
| **Triển khai** | `docker compose up -d` | Rollout/rollback, controller giám sát, multi-host orchestration nếu cần |

### 14.1. Tính nhất quán giữa database và broker

Trong API demo, hai thao tác **không cùng một transaction**:

1. INSERT row job ở PostgreSQL.
2. Publish message lên RabbitMQ.

Nếu bước 1 thành công nhưng bước 2 thất bại, row có thể bị kẹt `queued`. Nếu retry POST không có idempotency key, có thể tạo **hai job khác nhau**.

Một kiến trúc production thường cân nhắc:

- **Transactional outbox:** ghi row job và event cần publish **trong cùng transaction DB**; một publisher riêng chuyển outbox sang RabbitMQ.
- **Publisher confirms:** biết broker đã nhận message theo giao thức, nhưng vẫn phải giải quyết retry/duplicate.
- **Consumer idempotency:** job id được lưu và mọi side effect phải chịu được xử lý lặp.
- **Reconciliation:** định kỳ kiểm tra row queued quá lâu, message failure và xử lý thích hợp.
- **Dead-letter queue:** message lỗi nhiều lần được tách ra thay vì quay vòng vô hạn.

### 14.2. Cache consistency và “đúng dữ liệu”

Cache có thể giúp giảm tải DB, nhưng luôn cần nói rõ dữ liệu **có thể stale trong bao lâu**. Với `GET /stats` TTL 5 giây, UI có thể hiển thị `queued=1` dù DB đã là `done`. Đó là lựa chọn nhất quán của cache chứ không nhất thiết lỗi worker.

Tầng nghiệp vụ cần quyết định endpoint nào được phép eventual consistency và endpoint nào phải đọc nguồn sự thật. Không dùng cache làm nguồn duy nhất của tiền, quyền truy cập hoặc giao dịch quan trọng mà chưa có mô hình nhất quán phù hợp.

### 14.3. Healthcheck và depends_on không thay retry

`depends_on: condition: service_healthy` giúp Compose đợi dependency lúc startup, nhưng khi PostgreSQL hoặc RabbitMQ đứt kết nối **sau đó**, Compose không tự sửa connection pool cho API. Backend cần timeout, reconnect và retry **có giới hạn**, không lặp vô hạn mọi thao tác khiến message/SQL bị thực thi trùng.

Healthcheck `unhealthy` cũng **không mặc nhiên kích hoạt restart policy** khi PID 1 vẫn chạy. Với production cần monitoring và cơ chế tự phục hồi được thiết kế ngoài health state.

## 15. Quy trình phân tích lỗi theo lớp

| Triệu chứng | Khả năng nguyên nhân | Bước đầu nên kiểm tra |
| --- | --- | --- |
| Browser không mở được `127.0.0.1:8080` | Frontend chưa chạy, host port bị chiếm | `docker compose ps`, logs frontend, `ports` |
| Frontend trả 502 | API down/unhealthy, sai proxy hostname/port, Nginx giữ IP cũ | `logs frontend api`, shared `edge`, recreate/reload proxy |
| GET `/api/health` trả 503 | DB/cache/queue chưa sẵn sàng | Healthchecks, logs và service DNS trên `private` |
| Browser gọi `http://api:8000` và lỗi DNS | Browser không nằm trên Docker DNS | Gọi `/api/...` qua frontend same-origin |
| API kết nối DB bị refused | DB chưa ready, sai hostname/cổng/network | `pg_isready`, network `private`, DB logs |
| API nhận lỗi password dù đã đổi secret file | DB cluster cũ không tự đổi role password | Kiểm tra role, quy trình rotation DB, tránh xóa volume |
| Redis `GET stats:jobs` trả nil | TTL hết hạn hoặc Redis vừa restart | Gọi `/api/stats` để tái tạo cache |
| API POST trả 503 nhưng DB có row queued | DB insert thành công, publish thất bại | Broker logs, transactional outbox/reconciliation |
| Job mãi queued dù RabbitMQ healthy | Worker không chạy, auth lỗi hoặc process message lỗi | `logs worker`, queue depth, DB row |
| Worker xử lý lại một ID | Message chưa ACK, broker redeliver | Đảm bảo idempotency, audit side effects |
| Queue có messages_ready tăng | Worker chưa tiêu thụ đủ nhanh | Worker status/logs, prefetch, capacity |
| Queue hiện 0 mà DB chưa done | Message chưa publish, đã ack sai hoặc bị mất | Theo dõi cả DB, broker publish/ack, logs |
| Sau `down/up` DB trống | Đổi project/volume, mount sai, volume bị xóa | `config --volumes`, `docker volume ls`, inspect mount |
| API sửa code nhưng chưa thấy thay đổi | Image có COPY code, chưa rebuild | `up -d --build --force-recreate api` |
| frontend 502 sau recreate API | Nginx cần cập nhật DNS upstream | Reload/recreate frontend hoặc thiết kế resolver động |
| Test trên laptop được nhưng CI xung đột cổng | Cả hai publish 8080 trên cùng Engine | Không publish trong CI hoặc cấp host port riêng |
| Full `docker compose config` làm lộ credential | Environment chứa giá trị nhạy cảm | Không in config có secrets, dùng secret manager, rotate nếu lộ |

### 15.1. Chẩn đoán có thứ tự, không thay tất cả cùng lúc

1. **Công cụ:** `docker compose version`, `docker info` xác nhận Engine/Compose hoạt động.
2. **Cấu hình:** `docker compose config --quiet` xác nhận YAML, network, volume, secret file path.
3. **Trạng thái:** `docker compose ps -a`, xem service nào `exited`/`unhealthy`.
4. **Log:** `docker compose logs --tail=100 frontend api worker db cache queue`, không in secret.
5. **HTTP:** `curl -fsS http://127.0.0.1:8080/api/health`, phân biệt frontend/proxy/API.
6. **Backend:** dùng `exec` kiểm tra DB SQL, Redis PING và RabbitMQ queue.
7. **Pipeline:** tạo job mới, nhìn response 202, queue depth, worker log và DB status.
8. **Dữ liệu:** nếu status khác sau restart, kiểm tra project name/named volume trước khi nghĩ tới reset.

Đừng lấy một trạng thái đơn lẻ như `running` hoặc queue depth 0 để kết luận toàn pipeline thành công.

## 16. Bài tập thực hành và câu hỏi tự kiểm tra

**Câu 1.** Vì sao trình duyệt gọi `http://api:8000/jobs` thường không hoạt động trong lab, dù từ Nginx gọi được?

**Đáp án:** Hostname `api` do Docker DNS phân giải trong network Compose. Browser trên host không tự ở trong network đó. Gọi `/api/jobs` tới Nginx cùng origin, Nginx mới proxy đến `api:8000`.

**Câu 2.** Service nào cần publish cổng host, và những service nào không cần?

**Đáp án:** Trong lab chỉ `frontend` publish `127.0.0.1:8080:80`. API, PostgreSQL, Redis, RabbitMQ, worker trao đổi trên Docker network bằng service name/cổng nội bộ, không cần publish.

**Câu 3.** Vì sao `api` tham gia cả `edge` và `private` nhưng worker chỉ tham gia `private`?

**Đáp án:** API nhận traffic từ frontend và kết nối các service dữ liệu. Worker chỉ cần RabbitMQ và PostgreSQL, không cần nhận request trực tiếp từ browser.

**Câu 4.** Redis cache mất sau `down/up` có đồng nghĩa mất danh sách job không?

**Đáp án:** Không. Nguồn job nằm trong PostgreSQL `pg-data`. Redis chỉ giữ bản sao thống kê có TTL; API có thể dựng cache lại từ DB.

**Câu 5.** Tại sao PostgreSQL và RabbitMQ có named volume, còn Redis lab không có?

**Đáp án:** DB giữ nguồn dữ liệu nghiệp vụ; broker có trạng thái/message cần quản lý, còn cache có thể tái tạo. Mức bền vững thực tế còn phụ thuộc backup/HA và cấu hình từng hệ thống.

**Câu 6.** HTTP 202 từ `POST /jobs` có chứng minh worker đã xử lý xong không?

**Đáp án:** Không. Nó chứng minh yêu cầu được nhận theo hợp đồng endpoint. Cần đọc trạng thái trong DB/API để biết job đã `done`.

**Câu 7.** Nếu worker cập nhật DB rồi crash trước ACK, điều gì có thể xảy ra?

**Đáp án:** RabbitMQ có thể redeliver message chưa ACK. Worker phải hỗ trợ xử lý lặp theo job ID, đồng thời kiểm soát các side effect.

**Câu 8.** Tại sao API có thể để lại job `queued` nếu publish message thất bại?

**Đáp án:** INSERT DB và publish RabbitMQ là hai thao tác tách biệt, không có transaction phân tán chung. Production có thể dùng transactional outbox/reconciliation.

**Câu 9.** `depends_on: service_healthy` có bảo đảm kết nối DB không bao giờ mất về sau không?

**Đáp án:** Không. Nó điều phối khởi động; API/worker vẫn cần timeout, retry, reconnect và xử lý lỗi runtime.

**Câu 10.** Vì sao dùng `docker compose down -v` để sửa lỗi API là nguy hiểm?

**Đáp án:** Nó có thể xóa named volume `pg-data` và `mq-data`, làm mất dữ liệu. Sửa code/image/config không đòi hỏi xóa volume.

**Câu 11.** Sau khi sửa `backend/api.py`, vì sao `docker compose restart api` có thể chưa đủ?

**Đáp án:** Dockerfile dùng `COPY`, code đã nằm trong image cũ. Cần build lại image và recreate container, ví dụ `docker compose up -d --build --force-recreate api`.

**Câu 12.** Vì sao `GET /api/stats` có thể còn hiển thị queued trong vài giây khi job đã done?

**Đáp án:** Kết quả thống kê đang được Redis cache với TTL 5 giây; đây là eventual consistency của cache trong demo.

**Câu 13.** Redis không có password nhưng chỉ gắn internal network có đủ an toàn cho production không?

**Đáp án:** Không. Network isolation giảm bề mặt truy cập nhưng không thay Redis ACL/auth/TLS, quyền container/daemon, firewall và phân quyền vận hành.

**Câu 14.** Nếu đổi `secrets/db_password.txt` sau khi DB đã có named volume, mật khẩu role PostgreSQL có tự đổi không?

**Đáp án:** Không. Script khởi tạo/mật khẩu đầu vào thường chỉ có hiệu lực khi tạo cluster mới. Rotation phải thay mật khẩu tại database rồi cập nhật consumer theo quy trình.

**Câu 15.** API/worker cần message broker, nhưng trong Compose chỉ có queue mà không có worker thì job sẽ ra sao?

**Đáp án:** API có thể publish message vào broker; công việc chờ được tiêu thụ. Broker tự nó không chạy logic nghiệp vụ của worker.

### 16.1. Bài tập mở rộng có hướng giải

1. **Mất worker:** dừng `worker`, tạo hai job, quan sát `messages_ready`, rồi start worker. Ghi nhận trạng thái job trước/sau; giải thích vì sao broker giữ message chờ.
2. **Cache miss:** gọi `/api/stats`, chờ qua TTL, xem lại Redis và gọi tiếp. Giải thích tại sao dữ liệu DB không mất.
3. **Recreate API:** build/recreate API, kiểm tra Nginx có còn proxy đúng không. Nếu 502, kiểm tra DNS upstream và thực hiện reload/recreate frontend.
4. **Dữ liệu bền vững:** tạo job, `down`, `up`, xác minh job còn trong PostgreSQL. Tuyệt đối không dùng `down -v` khi muốn chứng minh giữ dữ liệu.
5. **Thiết kế production:** vẽ thêm outbox publisher, DLQ và monitoring; chỉ rõ vị trí transactional boundary và nơi phát hiện job stuck.

## 17. Checklist thiết kế trước khi đưa lên CI hoặc môi trường khác

- [ ] Đã xác định frontend, API, database, cache, queue và worker làm đúng một nhóm trách nhiệm rõ ràng.
- [ ] Browser chỉ truy cập endpoint được publish; không hard-code Docker service DNS trong browser JavaScript.
- [ ] Chỉ những service thật sự cần mới được publish host port; cổng dữ liệu không mở không cần thiết.
- [ ] Các service giao tiếp bằng tên Compose service và đúng container port.
- [ ] DB dùng named volume, backup và chiến lược schema migration phù hợp.
- [ ] Cache có TTL/eviction/invalidation rõ, không được coi là nguồn sự thật.
- [ ] Queue có chính sách durable, ACK, retry, DLQ, idempotency và theo dõi lag cho môi trường thật.
- [ ] API có timeout khi gọi DB/cache/queue và xử lý lỗi sau startup, không phụ thuộc hoàn toàn vào `depends_on`.
- [ ] Healthcheck đo tín hiệu có ích; không nhầm unhealthy với tự restart.
- [ ] Secret file không được commit; không in credential vào config/env/log/health output.
- [ ] Đã kiểm thử từ host qua frontend, từ container qua service DNS và qua luồng tạo job → worker → DB.
- [ ] Đã xác định điều gì còn lại sau `stop`, `down` và điều gì có thể bị xóa bởi `down -v`.
- [ ] CI có project name riêng, không xung đột host port, cleanup đúng phạm vi.
- [ ] Image tags/dependencies được kiểm soát, không dùng mật khẩu lab trong production.

## 18. Tổng kết

- **Frontend** phục vụ giao diện và làm cổng HTTP; **API** nhận request và điều phối nghiệp vụ; **PostgreSQL** là nguồn dữ liệu; **Redis** là cache có thể làm lại; **RabbitMQ** vận chuyển message; **worker** xử lý công việc bất đồng bộ.
- **Một Compose service là một ranh giới vận hành**, không nhất thiết là một tầng độc lập về máy chủ. Nhiều service có thể chạy trên cùng Docker Engine nhưng tách process, network và data lifecycle.
- **Browser và container có môi trường DNS khác nhau**. Browser gọi frontend; Nginx proxy tới `api:8000` bên trong Docker network.
- **Không publish DB/cache/queue** nếu chúng chỉ cần phục vụ container nội bộ. Có thể dùng nhiều network để giới hạn đường giao tiếp, song vẫn cần xác thực và quyền.
- **Healthcheck và depends_on** giúp điều phối startup; ứng dụng vẫn cần retry/reconnect và kiểm thử end-to-end.
- **Database, cache và queue có ngữ nghĩa dữ liệu khác nhau.** Named volume cho DB/broker không thay backup; cache TTL không phải commit nghiệp vụ; queue durable không có nghĩa exactly-once.
- **ACK sau xử lý và idempotency** giúp đối phó message redelivery. Để tránh row queued bị bỏ lại khi publish lỗi, xem xét outbox/reconciliation.
- **Tạo lại container không đồng nghĩa xóa dữ liệu.** `docker compose down` thông thường giữ named volumes; `down -v` có thể xóa chúng.
- **Lab chạy được chỉ là bước đầu.** Khi triển khai thật cần secret manager, auth/TLS, migration/backup, HA, observability và kiểm soát version.

### Tài liệu Docker và công nghệ chính thức để đọc thêm

- [Docker Docs — Compose application model](https://docs.docker.com/compose/intro/compose-application-model/)
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Compose services: depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on)
- [Docker Docs — Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — Manage secrets in Compose](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [PostgreSQL — Documentation](https://www.postgresql.org/docs/)
- [Redis — Documentation](https://redis.io/docs/latest/)
- [RabbitMQ — Publisher confirms and consumer acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability)
- [NGINX — Reverse Proxy](https://docs.nginx.com/nginx/admin-guide/web-server/reverse-proxy/)

Khi nhìn một stack nhiều tầng qua **luồng dữ liệu, điểm vào, phụ thuộc và vòng đời trạng thái**, bạn sẽ biết **service nào cần kết nối với service nào, dữ liệu nào phải được giữ, và lỗi nên được điều tra ở tầng nào**. Docker Compose giúp mô hình hóa và thực hành những ranh giới đó trong một cấu hình có thể tái tạo, nhưng tính an toàn và độ tin cậy cuối cùng còn phụ thuộc thiết kế ứng dụng và quy trình vận hành.
