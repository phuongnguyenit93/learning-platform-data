# Thêm cache, message broker và worker để kiểm chứng luồng nhiều service

> **Chương:** Thực hành tổng hợp  
> **Module:** DEVOPS_DOCKER_COMPOSE — Sử dụng Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; thực hành dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo, xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố khi chạy.

Một API ban đầu có thể xử lý mọi request ngay trong tiến trình HTTP. Khi công việc trở nên chậm (tạo báo cáo, xử lý ảnh, gửi thông báo hoặc tính toán), người dùng phải chờ lâu, request dễ timeout và scale API không nhất thiết giải quyết được tình trạng nghẽn. Một cách tách trách nhiệm là: API **nhận và xếp việc**, **message broker** giữ thông điệp chờ xử lý, **worker** tiêu thụ việc ở tiến trình/container riêng, còn **cache** lưu trạng thái và kết quả ngắn hạn để client tra cứu nhanh.

Nhưng thêm Redis, RabbitMQ và worker cũng bổ sung những vấn đề mới: readiness của từng service, DNS nội bộ, credentials, giới hạn tài nguyên, acknowledgement, retry, dữ liệu mất khi cache restart, thứ tự khởi động và quan sát một job đi xuyên nhiều container. Một stack có bốn container ở trạng thái `running` **chưa chứng minh** luồng nhiều service hoạt động đúng.

Bài này là một **bài thực hành tổng hợp tự chứa**. Bạn sẽ tạo các file minh họa ngay từ nội dung bên dưới, build **một application image** dùng chung cho API và worker, dựng Redis làm cache và RabbitMQ làm broker, gửi một HTTP job, theo dõi nó từ queue sang worker rồi đến kết quả trong Redis. Các bài thử tiếp theo chủ động dừng **worker của riêng lab** để xem thông điệp chờ trong queue, scale worker, khởi động lại cache để hiểu dữ liệu tạm, và quan sát cách hệ thống phục hồi.

> **Giới hạn an toàn:** Đây là stack học tập trên **Docker daemon local/Docker Desktop được phép thử**, sử dụng thông tin đăng nhập **giả cố định chỉ dành cho lab**, không chứa dữ liệu thật, không publish Redis/RabbitMQ ra host và không có lệnh xóa volume toàn hệ thống. Không triển khai nguyên cấu hình này lên Internet hoặc production. Các phần thử nghiệm được viết thành lệnh cho người học; trong bước biên soạn bài học, chúng **chưa được thực thi**.

## 1. Mục tiêu và kết quả cần nộp

### 1.1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò khác nhau của **API**, **message broker**, **worker** và **cache**; chỉ ra dữ liệu đi theo hướng nào.
2. Viết Compose có bốn service giao tiếp qua service DNS, không cần hard-code IP container.
3. Dùng healthcheck và `depends_on: condition: service_healthy` để giảm race condition lúc khởi động, nhưng không nhầm cơ chế đó với tự phục hồi runtime.
4. Build một image ứng dụng Python duy nhất dùng cho hai command/API và worker, trong khi Redis/RabbitMQ dùng image riêng.
5. Cấp biến môi trường, kết nối AMQP/Redis và giới hạn publish port chỉ tại loopback host.
6. Tạo **durable queue**, publish **persistent messages**, bật publisher confirms; phân biệt các cơ chế đó với bảo đảm “exactly once”.
7. Xử lý message với **manual ACK sau khi ghi kết quả**; giải thích lúc nào message được requeue.
8. Gửi job qua `POST /jobs`, lấy job ID, polling `GET /jobs/{id}` và xác minh worker log/Redis/RabbitMQ.
9. Dừng worker, quan sát queue tích lũy, start lại worker và scale nhiều worker trong cùng Docker Engine.
10. Khởi động lại Redis và giải thích vì sao trạng thái cache bị mất có thể trả 404 dù job đã xử lý.
11. Chẩn đoán lỗi port, queue, DNS, auth, persistence, memory, startup và consumer bằng các lệnh Compose/Engine.
12. Đề xuất cải tiến production: idempotency bền vững, dead-letter queue, outbox, secret manager, monitoring, retention, HA và graceful shutdown.

### 1.2. Sản phẩm thực hành

Người học hoàn thành bài khi có thể trình bày bằng chứng:

| Minh chứng | Kỳ vọng |
|---|---|
| `docker compose config --quiet` | Cấu hình không có lỗi schema/interpolation mà Compose phát hiện |
| `docker compose ps -a` | `api`, `worker`, `cache`, `broker` chạy hoặc healthy theo thiết kế |
| `GET /ready` | API kết nối được Redis và RabbitMQ tại thời điểm kiểm tra |
| `POST /jobs` | Trả HTTP 202 và một job ID |
| `GET /jobs/{id}` | Trạng thái chuyển từ queued/processing sang done khi worker hoạt động |
| Worker logs | Có bản ghi hoàn thành theo **đúng ID**, không in nội dung nhạy cảm |
| Redis | Có hash `job:<id>` và thời gian TTL cho kết quả |
| RabbitMQ | Queue tồn tại; số message thay đổi phù hợp khi dừng/start worker |
| Thử dừng worker | API có thể xếp job, nhưng công việc chờ; khi worker quay lại thì được xử lý |
| Thử restart cache | Minh họa status tạm mất và cần nguồn dữ liệu bền vững trong production |
| Cleanup | Chỉ dừng/xóa đúng Compose project lab, không ảnh hưởng volume của stack khác |

### 1.3. Điều kiện chuẩn bị

Cần Docker Engine hoặc Docker Desktop chạy **Linux containers**, Docker Compose V2, quyền pull image từ registry và terminal. Kiểm tra:

```bash
docker compose version
docker version
docker context show
docker info --format 'Name={{.Name}} OSType={{.OSType}} Arch={{.Architecture}}'
```

Chỉ tiếp tục khi Docker context là daemon **local/được phép thử**, `OSType=linux`, máy có đủ tài nguyên cho RabbitMQ, Redis, API và worker, và cổng loopback `18094` rảnh. Docker Desktop chạy các Linux containers trong VM/backend, nên cần dự trù RAM/disk ở **daemon backend**, không chỉ ở host macOS/Windows. Nếu port bị dùng, đổi port demo trong Compose rồi cập nhật mọi URL ở bước kiểm tra.

Ví dụ Bash hoạt động trên Linux/macOS/WSL. Windows PowerShell có lệnh thay thế ở phần thực hành; các lệnh `curl`/trích ID trong Bash không mặc định là PowerShell.

## 2. Kiến trúc: một công việc đi qua bốn service

### 2.1. Sơ đồ luồng chuẩn

```text
CLIENT trên Docker host (không trong container)
     |
     | POST http://127.0.0.1:18094/jobs
     v
 +------------------+
 | API              |-----------------------+
 | :8000 internal   |                       |
 | /jobs, /ready    |                       |
 +------------------+                       |
     |         |                            |
     |         | Redis SET/HGETALL          | AMQP publish persistent
     |         v                            v
     |   +----------------+         +----------------------+
     |   | CACHE: Redis   |         | BROKER: RabbitMQ     |
     |   | cache:6379     |         | broker:5672          |
     |   | job state+TTL  |         | durable "work_items" |
     |   +----------------+         +----------------------+
     |         ^                            |
     |         | result/state               | delivery
     |         |                            v
     |         |                    +----------------------+
     |         +--------------------| WORKER               |
     |                              | consume -> transform |
     |                              | Redis write -> ACK   |
     |                              +----------------------+
     |
     +--- GET /jobs/<id> -> đọc trạng thái từ Redis

NETWORK: tất cả service cùng private Compose network.
HOST PORT: chỉ API được publish trên 127.0.0.1:18094.
VOLUME: RabbitMQ dùng named volume lab; Redis cache không persistence.
```

**Lưu ý:** Một worker không cần `ports` để nhận message. Nó tạo **kết nối outbound tới broker** qua service DNS `broker:5672`. RabbitMQ gửi message trên kết nối AMQP hiện hữu; không có HTTP inbound request từ client vào worker.

### 2.2. Phân biệt vai trò và vòng đời dữ liệu

| Thành phần | Trách nhiệm | Không nên giao cho nó |
|---|---|---|
| **API** | Validate HTTP request, tạo job ID, publish công việc, tra cứu trạng thái | Chạy job nặng ngay trong HTTP thread |
| **RabbitMQ** | Buffer, điều phối message tới consumers, quản lý ACK/requeue | Làm database kết quả nghiệp vụ hoặc cache truy vấn |
| **Worker** | Consume, thực hiện business task, ghi kết quả và ACK | Giữ job state quan trọng chỉ trong RAM process |
| **Redis cache** | Tra cứu nhanh trạng thái/kết quả theo key có TTL | Là nguồn dữ liệu bền vững duy nhất của hệ thống |
| **Docker Compose** | Khai báo và chạy topology, network, healthchecks, volumes | Bảo đảm exactly-once, distributed transaction hoặc cluster HA |

Trong ví dụ, worker chỉ **chuyển chữ thành viết hoa** để kết quả xác định và an toàn. Production thay bằng logic thật phải cân nhắc side effects, timeout, retry, idempotency và tính bảo mật của dữ liệu.

### 2.3. Job state là một state machine nhỏ

```text
API nhận payload hợp lệ
          |
          v
       queued --------(worker nhận)------> processing
          |                                  |
          |                                  v
          |                                 done
          |
          +-- broker lỗi/publish không chắc đã tới
                 -> HTTP 503 (có thể có bản ghi queued tạm)

Redis TTL hết hoặc cache restart -> key biến mất -> GET có thể 404.
```

**Quan trọng:** Trong một hệ phân tán, thứ tự quan sát không luôn giống sơ đồ. Worker có thể xử lý rất nhanh, nên client polling lần đầu có thể thấy `done` ngay, không nhất thiết nhìn thấy cả `queued` và `processing`. HTTP 202 là xác nhận API **đã chấp nhận publish theo publisher confirm**, không bảo đảm kết quả hoàn thành hoặc tồn tại mãi mãi.

## 3. Các quyết định kỹ thuật để lab tái tạo được

### 3.1. Dùng Docker service DNS, không dùng IP cố định

App sẽ cấu hình:

```dotenv
REDIS_HOST=cache
REDIS_PORT=6379
AMQP_URL=amqp://flow_lab:flow-lab-only@broker:5672/%2F
QUEUE_NAME=work_items
JOB_TTL_SECONDS=600
```

Đây là **mẫu giá trị lab**, không phải tệp cần tạo: Compose truyền trực tiếp `environment` cho API/worker. `cache` và `broker` là tên service trong Compose network. `/%2F` ở AMQP URL biểu diễn virtual host mặc định `/` theo URL encoding; tên user/password là giá trị **giả chỉ dùng local**.

Không dùng `localhost:6379` trong API container để kết nối Redis: `localhost` bên trong API trỏ tới **chính API container**, không phải Redis. Tương tự, RabbitMQ nội bộ là `broker:5672`, còn host port 18094 chỉ dành cho HTTP API.

### 3.2. Image và code

Lab sử dụng:

- `python:3.12-slim` làm base của **một application image** cho cả API và worker.
- `pika==1.3.2` làm AMQP client.
- `redis==5.2.1` làm Redis client.
- `redis:7-alpine` làm cache.
- `rabbitmq:4-management-alpine` làm broker; giao diện quản trị **không publish ra host**.

Các tag và thư viện được **pin ở mức minh họa** để tránh thay đổi code API bất ngờ giữa các lần chạy, nhưng base/image tags trên registry vẫn có thể dịch chuyển. Trước khi dùng thật, cập nhật theo chính sách hỗ trợ/bảo mật của tổ chức, kiểm tra tag/platform sẵn có và pin image digest trong release đã kiểm thử. Bài học không khẳng định các phiên bản này không có CVE tại thời điểm bạn triển khai.

### 3.3. Bền vững của broker khác bền vững của cache

Lab dùng queue RabbitMQ `durable=True`, message `delivery_mode=2`, publisher confirm và named volume `broker_data`. Chúng giúp giảm một số dạng mất message sau restart broker/container đúng quy trình; **không tạo HA, không bảo vệ trước mọi lỗi đĩa/host và không cung cấp exactly-once**.

Redis được chạy **không RDB/AOF** để người học thấy cache là dữ liệu tạm. Tình huống: một job đã ACK khỏi queue và kết quả chỉ nằm trong Redis; nếu Redis restart, HTTP API không còn biết kết quả đó. Production cần **database/source of truth** hoặc một cơ chế khôi phục/reconciliation phù hợp, không coi RabbitMQ durable queue là kho lịch sử job đã hoàn thành.

### 3.4. Credentials và phạm vi publish port

Ví dụ đặt user/password RabbitMQ **cố định, không bí mật, giả** để mọi file đầy đủ dễ chạy. Những giá trị này xuất hiện trong Compose model, container environment/inspect và có thể xuất hiện trong build/test logs nếu in sai.

- Chỉ dùng trên Docker daemon **cô lập** cho học tập.
- Không publish host port `5672`, `15672` (RabbitMQ) hoặc `6379` (Redis).
- Chỉ publish API HTTP `127.0.0.1:18094:8000`, không có auth, chỉ dành cho lab local.
- Không đặt thông tin đăng nhập thật vào `.env`, Dockerfile, build args hay Git.
- Production phải dùng secret manager/Compose secrets theo chính sách, ACL/permissions, broker vhosts riêng, TLS và network segmentation phù hợp.

**Một service không có `ports` vẫn có thể được service khác trên cùng network truy cập**. Network Compose không phải firewall/tenant security tuyệt đối; Docker socket access và đặc quyền host vẫn cần quản trị riêng.

## 4. Cấu trúc thư mục thực hành

Tạo thư mục:

```text
compose-cache-broker-worker-lab/
  compose.yaml
  Dockerfile
  requirements.txt
  .dockerignore
  api.py
  worker.py
```

Trên Bash/WSL/macOS:

```bash
mkdir -p compose-cache-broker-worker-lab
cd compose-cache-broker-worker-lab
```

Trên Windows PowerShell:

```powershell
New-Item -ItemType Directory -Force compose-cache-broker-worker-lab
Set-Location compose-cache-broker-worker-lab
```

Tất cả code và cấu hình trong sáu file dưới đây được cung cấp **đầy đủ** để tạo bằng editor. Không cần tạo source database hay script ở ngoài thư mục. Dùng riêng thư mục lab để tránh ảnh hưởng Dockerfile/Compose của project khác.

## 5. Tạo `requirements.txt`, `Dockerfile` và `.dockerignore`

### 5.1. File `requirements.txt`

```text
pika==1.3.2
redis==5.2.1
```

RabbitMQ được dùng qua AMQP với Pika; Redis được truy cập bằng thư viện redis-py. Không cần Flask/FastAPI cho bài lab vì Python standard library đủ dựng API HTTP nhỏ. Điều này giúp tập trung vào **network, queue và cache**.

### 5.2. File `Dockerfile`

```dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY api.py worker.py /app/

USER 65534:65534
EXPOSE 8000
```

Dockerfile không có `CMD` mặc định vì Compose chọn `command` khác nhau cho API và worker. Cả hai chạy **cùng filesystem code và dependencies** được build một lần; điều khác là entry command. Image tạo từ Dockerfile đã kiểm tra cần được phát hành theo digest nếu dùng cho CI/staging/production thực sự.

**Không nhúng password** vào Dockerfile hay `ARG`/`ENV` build-time. Credentials giả của lab được cấp ở runtime trong Compose chỉ để minh họa luồng.

### 5.3. File `.dockerignore`

```gitignore
.git/
.env
.env.*
__pycache__/
*.pyc
.venv/
secrets/
*.log
```

Mục tiêu là không đưa workspace tạm, secret files hoặc log vào build context. Với một Dockerfile production, còn cần khóa base image digest, SBOM, vulnerability scanning và kiểm chứng provenance, không chỉ `.dockerignore`.

## 6. Viết `api.py`: nhận job và tra cứu kết quả

### 6.1. API contract

| Endpoint | Đầu vào | Kết quả |
|---|---|---|
| `GET /health` | Không | HTTP 200 nếu HTTP process còn phục vụ request |
| `GET /ready` | Không | HTTP 200 nếu Redis và RabbitMQ hiện kết nối được; 503 khi dependency lỗi |
| `POST /jobs` | JSON `{"text":"xin chao"}` | HTTP 202 và `id` khi publish được xác nhận |
| `GET /jobs/{id}` | UUID job | HTTP 200 với status/result từ Redis; 404 nếu không có hoặc TTL hết |

Trong app thật, `/health` và `/ready` cần được thiết kế cẩn thận để tránh restart loop khi một dependency chậm. Bài lab dùng `/health` cho Docker healthcheck, còn `/ready` để người học chủ động kiểm chứng **dependency readiness**. Hai endpoint không có auth vì chỉ phục vụ lab loopback.

### 6.2. File `api.py` hoàn chỉnh

```python
import json
import logging
import os
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pika
import redis


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

AMQP_URL = os.environ["AMQP_URL"]
QUEUE = os.environ.get("QUEUE_NAME", "work_items")
TTL = int(os.environ.get("JOB_TTL_SECONDS", "600"))
CACHE = redis.Redis(
    host=os.environ.get("REDIS_HOST", "cache"),
    port=int(os.environ.get("REDIS_PORT", "6379")),
    decode_responses=True,
    socket_connect_timeout=3,
    socket_timeout=3,
)


def broker_channel():
    params = pika.URLParameters(AMQP_URL)
    params.socket_timeout = 3
    params.blocked_connection_timeout = 3
    params.connection_attempts = 1
    conn = pika.BlockingConnection(params)
    channel = conn.channel()
    channel.queue_declare(queue=QUEUE, durable=True)
    return conn, channel


def reply(handler, status, payload):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            reply(self, 200, {"alive": True})
            return

        if self.path == "/ready":
            conn = None
            try:
                CACHE.ping()
                conn, _ = broker_channel()
                reply(self, 200, {"ready": True})
            except Exception as exc:
                logging.warning("readiness_failed error_type=%s", type(exc).__name__)
                reply(self, 503, {"ready": False})
            finally:
                if conn is not None and conn.is_open:
                    conn.close()
            return

        if self.path.startswith("/jobs/"):
            raw_id = self.path[len("/jobs/"):]
            try:
                job_id = str(uuid.UUID(raw_id))
                if raw_id != job_id:
                    raise ValueError("noncanonical UUID")
            except ValueError:
                reply(self, 400, {"error": "invalid_job_id"})
                return

            try:
                record = CACHE.hgetall("job:" + job_id)
            except redis.RedisError as exc:
                logging.warning("cache_get_failed error_type=%s", type(exc).__name__)
                reply(self, 503, {"error": "cache_unavailable"})
                return

            if not record:
                reply(self, 404, {"error": "not_found_or_expired", "id": job_id})
                return

            reply(self, 200, {"id": job_id, **record})
            return

        reply(self, 404, {"error": "unknown_endpoint"})

    def do_POST(self):
        if self.path != "/jobs":
            reply(self, 404, {"error": "unknown_endpoint"})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 2048:
                raise ValueError("content length out of range")
            request = json.loads(self.rfile.read(length).decode("utf-8"))
            if not isinstance(request, dict):
                raise ValueError("object required")
            text = request.get("text")
            if not isinstance(text, str) or not 1 <= len(text.strip()) <= 160:
                raise ValueError("text length must be 1..160")
            text = text.strip()
        except (ValueError, UnicodeError, json.JSONDecodeError):
            reply(self, 400, {"error": "invalid_request"})
            return

        job_id = str(uuid.uuid4())
        key = "job:" + job_id

        try:
            pipe = CACHE.pipeline(transaction=True)
            pipe.hset(key, mapping={"state": "queued", "result": ""})
            pipe.expire(key, TTL)
            pipe.execute()
        except redis.RedisError as exc:
            logging.warning("cache_write_failed error_type=%s", type(exc).__name__)
            reply(self, 503, {"error": "cache_unavailable"})
            return

        message = json.dumps({"id": job_id, "text": text}).encode("utf-8")
        conn = None
        try:
            conn, channel = broker_channel()
            channel.confirm_delivery()
            confirmed = channel.basic_publish(
                exchange="",
                routing_key=QUEUE,
                body=message,
                properties=pika.BasicProperties(
                    content_type="application/json",
                    delivery_mode=2,
                    message_id=job_id,
                ),
                mandatory=True,
            )
            if not confirmed:
                raise RuntimeError("publish was not confirmed")
        except Exception as exc:
            logging.warning(
                "publish_not_confirmed id=%s error_type=%s",
                job_id,
                type(exc).__name__,
            )
            # Không khẳng định broker đã nhận hoặc chưa nhận message.
            reply(self, 503, {"error": "publish_not_confirmed", "id": job_id})
            return
        finally:
            if conn is not None and conn.is_open:
                conn.close()

        logging.info("job_accepted id=%s", job_id)
        reply(
            self,
            202,
            {"id": job_id, "state": "queued", "status_url": "/jobs/" + job_id},
        )


if __name__ == "__main__":
    logging.info("api_listening host=0.0.0.0 port=8000")
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

### 6.3. Giải thích các quyết định quan trọng của API

**Thứ nhất: không thực thi nội dung job như mã.** API chỉ nhận một chuỗi không rỗng dài tối đa 160 ký tự và chuyển nó thành JSON; không shell command, không file path và không chạy code do client gửi. Payload tối đa 2048 bytes giúp lab tránh request body quá lớn, nhưng **không phải một web server production-hardened**.

**Thứ hai: tạo job ID trước khi publish.** Cùng `id` được lưu vào Redis key `job:<uuid>`, đặt trong AMQP message và dùng trong log, giúp truy vết xuyên service. Những log thật cần correlation ID/tracing và chính sách không ghi dữ liệu nhạy cảm.

**Thứ ba: publish persistent vào durable queue và bật publisher confirms.** Publisher confirm giúp API biết broker đã ACK một lần publish trên kết nối AMQP; nó không bảo đảm worker đã xử lý, database đã commit hoặc thông điệp sẽ tồn tại qua mọi sự cố.

**Thứ tư: lỗi xác nhận publish là trạng thái mơ hồ.** Nếu API mất kết nối đúng lúc broker đã nhận message nhưng confirm chưa trở về, HTTP 503 `publish_not_confirmed` **không chứng minh job chắc chắn không được xử lý**. Một client retry POST mù quáng có thể tạo job trùng. Bài lab giữ ID trong response lỗi để điều tra; production cần **idempotency key**, transactional outbox hoặc một protocol xác nhận bền vững.

**Thứ năm: trạng thái trong Redis có TTL.** Khi job bị chậm hơn 600 giây hoặc Redis bị xóa/restart, key có thể mất. Đây là **demo cache**, không phải một job database đủ tin cậy. Ngoài ra việc ghi Redis rồi publish RabbitMQ là **hai hệ thống độc lập**, không có atomic transaction giữa chúng; hệ thống thật cần thiết kế reconciliation/outbox.

## 7. Viết `worker.py`: xử lý và ACK sau khi ghi kết quả

### 7.1. Hợp đồng xử lý

Worker sẽ:

1. Kết nối RabbitMQ và đảm bảo queue `work_items` được khai báo với `durable=True` giống API.
2. Đăng ký `basic_consume` với `auto_ack=False` và `prefetch_count=1`.
3. Nhận message JSON có `id` và `text`.
4. Ghi state `processing` vào Redis; thực hiện phép đổi chữ hoa.
5. Ghi `done` và `result` bằng Redis pipeline transaction, gia hạn TTL.
6. **ACK RabbitMQ chỉ sau khi ghi kết quả thành công.**
7. Khi Redis tạm lỗi, NACK/requeue và thử lại, có khoảng chờ tránh tight loop quá nhanh.
8. Nếu message sai format, reject không requeue để không tạo vòng lặp vô hạn **trong lab**; production phải có dead-letter policy riêng.

### 7.2. File `worker.py` hoàn chỉnh

```python
import json
import logging
import os
import time
import uuid

import pika
import redis


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

AMQP_URL = os.environ["AMQP_URL"]
QUEUE = os.environ.get("QUEUE_NAME", "work_items")
TTL = int(os.environ.get("JOB_TTL_SECONDS", "600"))
CACHE = redis.Redis(
    host=os.environ.get("REDIS_HOST", "cache"),
    port=int(os.environ.get("REDIS_PORT", "6379")),
    decode_responses=True,
    socket_connect_timeout=3,
    socket_timeout=3,
)


def connect_broker():
    params = pika.URLParameters(AMQP_URL)
    params.socket_timeout = 3
    params.blocked_connection_timeout = 3
    params.connection_attempts = 1
    conn = pika.BlockingConnection(params)
    channel = conn.channel()
    channel.queue_declare(queue=QUEUE, durable=True)
    channel.basic_qos(prefetch_count=1)
    return conn, channel


def on_message(channel, delivery, properties, body):
    try:
        event = json.loads(body.decode("utf-8"))
        if not isinstance(event, dict):
            raise ValueError("message must be object")

        raw_id = event["id"]
        text = event["text"]
        if not isinstance(raw_id, str) or not isinstance(text, str):
            raise ValueError("invalid message fields")
        if not 1 <= len(text) <= 160:
            raise ValueError("invalid text length")

        job_id = str(uuid.UUID(raw_id))
        key = "job:" + job_id

        # Best-effort duplicate detection trong TTL của cache, KHÔNG exactly-once.
        if CACHE.hget(key, "state") == "done":
            logging.info("already_done id=%s", job_id)
            channel.basic_ack(delivery_tag=delivery.delivery_tag)
            return

        CACHE.hset(key, mapping={"state": "processing", "result": ""})
        CACHE.expire(key, TTL)

        time.sleep(1)
        result = text.upper()

        pipe = CACHE.pipeline(transaction=True)
        pipe.hset(key, mapping={"state": "done", "result": result})
        pipe.expire(key, TTL)
        pipe.execute()

        # ACK chỉ sau khi Redis xác nhận lệnh ghi kết quả.
        channel.basic_ack(delivery_tag=delivery.delivery_tag)
        logging.info("job_done id=%s", job_id)

    except (ValueError, KeyError, UnicodeError, json.JSONDecodeError) as exc:
        logging.warning("invalid_message error_type=%s", type(exc).__name__)
        # Lab không có DLQ: reject và bỏ message sai định dạng khỏi queue.
        channel.basic_reject(delivery_tag=delivery.delivery_tag, requeue=False)

    except Exception as exc:
        logging.warning("job_retry error_type=%s", type(exc).__name__)
        time.sleep(2)
        # Nếu channel đóng, broker tự requeue unacked message khi connection mất.
        if channel.is_open:
            channel.basic_nack(delivery_tag=delivery.delivery_tag, requeue=True)


def main():
    while True:
        conn = None
        try:
            conn, channel = connect_broker()
            channel.basic_consume(
                queue=QUEUE,
                on_message_callback=on_message,
                auto_ack=False,
            )
            logging.info("worker_ready queue=%s", QUEUE)
            channel.start_consuming()
        except KeyboardInterrupt:
            logging.info("worker_interrupted")
            break
        except Exception as exc:
            logging.warning("broker_reconnect error_type=%s", type(exc).__name__)
            time.sleep(3)
        finally:
            if conn is not None and conn.is_open:
                conn.close()


if __name__ == "__main__":
    main()
```

### 7.3. Vì sao thứ tự “ghi kết quả → ACK” quan trọng?

```text
Worker nhận message
         |
         v
   Ghi state "processing"
         |
         v
   Xử lý công việc
         |
         v
   Ghi state/result "done" vào Redis
         |
         +-- THẤT BẠI: chưa ACK -> NACK/requeue
         |
         v
   RabbitMQ ACK
         |
         v
   Message bị loại khỏi queue
```

Nếu ACK **trước khi ghi kết quả** rồi Redis lỗi, message có thể đã bị xóa khỏi queue mà kết quả chưa được lưu. Ngược lại, **ghi trước ACK** giảm nguy cơ mất kết quả nhưng vẫn có tình huống worker ghi thành công rồi crash trước ACK: RabbitMQ sẽ redeliver và worker có thể xử lý lại. Do đó mô hình này gần với **at-least-once** khi kết hợp các điều kiện phù hợp, **không có exactly-once processing**.

Trong lab, worker kiểm tra `state=done` để bỏ qua một số trường hợp redelivery. Đây chỉ là **best-effort** vì Redis là cache có TTL và có thể bị reset/evict, không phải cơ chế idempotency bền vững. Với side effects thật (thanh toán, gửi email, tạo đơn), phải kiểm soát trùng lặp tại database/transaction hoặc nghiệp vụ đích.

### 7.4. Vì sao consumer cần reconnect và retry?

`depends_on: condition: service_healthy` chỉ giúp giảm rủi ro ở giai đoạn **khởi động**. RabbitMQ có thể restart sau đó, cache có thể tạm mất kết nối, network có thể dao động. Vì vậy worker có vòng lặp reconnect và NACK/requeue khi lỗi tạm thời.

Tuy vậy, vòng retry này **chưa phải production-grade**: chưa có exponential backoff có jitter, DLQ, giới hạn retry theo nguyên nhân, metrics backlog, structured shutdown hoặc job timeout/cancellation. Nó phục vụ bài thực hành an toàn để quan sát cơ chế delivery và ACK.

## 8. File `compose.yaml` đầy đủ: bốn service và một mạng nội bộ

### 8.1. Nội dung file

```yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--save", "", "--appendonly", "no"]
    networks:
      - app_net
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s
    mem_limit: 128m
    restart: unless-stopped

  broker:
    image: rabbitmq:4-management-alpine
    environment:
      RABBITMQ_DEFAULT_USER: "flow_lab"
      RABBITMQ_DEFAULT_PASS: "flow-lab-only"
    networks:
      - app_net
    volumes:
      - broker_data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      timeout: 10s
      retries: 12
      start_period: 30s
    mem_limit: 512m
    restart: unless-stopped

  api:
    build:
      context: .
      dockerfile: Dockerfile
    image: compose-flow-app:lab
    command: ["python", "-u", "api.py"]
    environment:
      REDIS_HOST: "cache"
      REDIS_PORT: "6379"
      AMQP_URL: "amqp://flow_lab:flow-lab-only@broker:5672/%2F"
      QUEUE_NAME: "work_items"
      JOB_TTL_SECONDS: "600"
    networks:
      - app_net
    depends_on:
      cache:
        condition: service_healthy
      broker:
        condition: service_healthy
    ports:
      - "127.0.0.1:18094:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s
    read_only: true
    user: "65534:65534"
    cap_drop: [ALL]
    security_opt:
      - "no-new-privileges:true"
    mem_limit: 128m
    restart: unless-stopped

  worker:
    image: compose-flow-app:lab
    command: ["python", "-u", "worker.py"]
    environment:
      REDIS_HOST: "cache"
      REDIS_PORT: "6379"
      AMQP_URL: "amqp://flow_lab:flow-lab-only@broker:5672/%2F"
      QUEUE_NAME: "work_items"
      JOB_TTL_SECONDS: "600"
    networks:
      - app_net
    depends_on:
      cache:
        condition: service_healthy
      broker:
        condition: service_healthy
    read_only: true
    user: "65534:65534"
    cap_drop: [ALL]
    security_opt:
      - "no-new-privileges:true"
    mem_limit: 128m
    restart: unless-stopped

networks:
  app_net: {}

volumes:
  broker_data: {}
```

### 8.2. Đọc đúng ý nghĩa các trường quan trọng

| Trường | Ý nghĩa trong lab | Điều không nên suy ra |
|---|---|---|
| `services.api.build` và `image` | Chủ động build image Python **một lần** và gắn tag local | Tag local tự bất biến/đã kiểm chứng production |
| `worker.image` | Worker dùng **chính image đã build cho API** | Tự build lại worker nếu image chưa tồn tại |
| `depends_on ... service_healthy` | Khi Compose start, chờ cache/broker healthcheck pass | Tự reconnect và self-healing mọi dependency về sau |
| `rabbitmq-diagnostics -q ping` | Broker process/Erlang node phản hồi theo probe | AMQP auth/queue publish luôn thành công |
| `redis-cli ping` | Redis sẵn sàng trả PONG theo probe | Cache có persistence, dữ liệu không mất |
| `broker_data` | Giữ RabbitMQ runtime state khi recreate cùng volume backend | Quorum/replication nhiều host và durability tuyệt đối |
| `app_net` | DNS nội bộ giữa services | Firewall chặn mọi egress hoặc tenant isolation |
| `ports` ở API | HTTP từ Docker host tới API trên loopback | Redis/RabbitMQ cũng tự publish ra host |
| `read_only`, `user`, `cap_drop` | Giảm quyền app containers theo runtime hỗ trợ | Không thể bị khai thác hoặc không có mount writable khác |
| `mem_limit` | Hard memory limit theo Docker Engine/cgroup khi hỗ trợ | Đã reserve RAM vật lý cho từng service |
| `restart: unless-stopped` | Chính sách restart khi container exit theo Docker rules | Tự phục hồi khi cả host chết, hoặc tự restart chỉ vì unhealthy |

RabbitMQ image dùng biến `RABBITMQ_DEFAULT_USER`/`PASS` cho lần khởi tạo khi data directory chưa được cấu hình. Nếu cố tái sử dụng volume đã có từ một lần chạy khác, chỉ đổi env **không nhất thiết đổi user/password trong broker**. Lab dùng **Compose project riêng `flow-lab-002`** để giảm va chạm.

### 8.3. Sơ đồ tài nguyên Compose

```text
Compose project: flow-lab-002
  network: flow-lab-002_app_net
     api -------> broker (5672 internal)
      |              ^
      +-> cache      |
            ^        |
            |        |
           worker ---+

  volume: flow-lab-002_broker_data -> /var/lib/rabbitmq
  published: 127.0.0.1:18094 -> api:8000 only
  application image: compose-flow-app:lab -> api and worker
```

Tên network/volume thực có thể thay đổi nếu Compose model/`-p`/project naming thay đổi; sơ đồ nêu cách đặt tên thông thường. Không dựa vào tên container sinh tự động cho hostname; ứng dụng sử dụng **service DNS** `cache` và `broker`.

## 9. Build ứng dụng và kiểm tra cấu hình trước khi chạy

### 9.1. Preflight

Trong thư mục `compose-cache-broker-worker-lab`:

```bash
docker context show
docker compose version
docker compose -p flow-lab-002 -f compose.yaml config --quiet
docker compose -p flow-lab-002 -f compose.yaml config --services
docker compose -p flow-lab-002 -f compose.yaml config --images
```

Kỳ vọng có services `api`, `worker`, `cache`, `broker`. Nếu config báo lỗi, sửa YAML/input trước khi chạy. Nếu Docker context là daemon production/remote không được phép, **dừng lại**, không tạo container để “xem thử”.

`docker compose config --quiet` chỉ kiểm tra model, không chứng minh host đủ RAM, registry pull thành công hoặc RabbitMQ sẽ ready; các bằng chứng đó phải được thu trong các bước sau.

### 9.2. Build **một** application image

```bash
docker compose -p flow-lab-002 -f compose.yaml build api
docker image inspect --format '{{.Id}}' compose-flow-app:lab
```

Dockerfile đóng gói cả `api.py` và `worker.py`. Vì vậy chỉ cần build service `api` để tạo local image `compose-flow-app:lab`; service `worker` tham chiếu lại cùng image đó.

**Đừng chạy `docker compose build api worker` chỉ để “cho đủ service”.** Worker không có `build` riêng. Trong phần thực hành tiếp theo, `up --no-build` sẽ tránh build application image lại ngoài dự kiến. Image Redis/RabbitMQ nếu thiếu vẫn được pull từ registry.

### 9.3. Kiểm tra image và tài nguyên trước khi start

```bash
docker image inspect --format \
  'id={{.Id}} os={{.Os}} arch={{.Architecture}}' \
  compose-flow-app:lab

docker info --format 'daemon_cpus={{.NCPU}} daemon_memory_bytes={{.MemTotal}}'
```

Không ép `platform: linux/amd64` trên ARM64 nếu official images có bản native phù hợp. Với laptop có RAM backend hạn chế, broker có thể mất nhiều thời gian start; việc tăng resource budget Docker Desktop chỉ nên thực hiện khi không ảnh hưởng workload khác và có quyền.

## 10. Khởi động stack và xác minh healthcheck

### 10.1. Start không build lại ứng dụng

```bash
docker compose -p flow-lab-002 -f compose.yaml up -d --no-build
docker compose -p flow-lab-002 -f compose.yaml ps -a
```

Lệnh `--no-build` **không ngăn việc pull** image Redis/RabbitMQ nếu cần. Khi môi trường mới không có image `compose-flow-app:lab`, nó có thể báo thiếu image thay vì tự build. Vì lab dùng local tag chứ không phải registry artifact đã pin digest, lệnh này **không phải workflow deploy production đầy đủ**.

Chờ `cache` và `broker` đạt `healthy`, `api` đạt `healthy`; `worker` phải đang running và log báo sẵn sàng. Nếu trạng thái vẫn `starting`, đợi thêm rồi kiểm tra lại; không lập tức chạy `down -v` hoặc xóa volume.

### 10.2. Đọc trạng thái/log mà không in secret

```bash
docker compose -p flow-lab-002 -f compose.yaml ps -a
docker compose -p flow-lab-002 -f compose.yaml logs --no-color --tail=50 api worker
docker compose -p flow-lab-002 -f compose.yaml logs --no-color --tail=40 cache broker
```

Kỳ vọng có log `api_listening` và `worker_ready queue=work_items` khi các thành phần hoạt động. Trong production, tránh in toàn bộ environment, AMQP URL có password hoặc dữ liệu job có thông tin khách hàng vào CI log.

### 10.3. Phân biệt `/health` và `/ready`

**Bash/Linux/macOS/WSL:**

```bash
curl -fsS http://127.0.0.1:18094/health
curl -fsS http://127.0.0.1:18094/ready
```

**Windows PowerShell:**

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:18094/health"
Invoke-RestMethod -Uri "http://127.0.0.1:18094/ready"
```

Kỳ vọng lần lượt:

```json
{"alive": true}
```

và:

```json
{"ready": true}
```

`/health` chỉ chứng minh API process đang phục vụ HTTP. `/ready` thử Redis ping và kết nối RabbitMQ. Ngay cả `/ready` pass cũng **không chứng minh toàn bộ job workflow đã pass**; bằng chứng đó đến từ POST, worker, Redis và queue kiểm chứng ở phần sau.

### 10.4. Inspect runtime: container nào publish cổng?

**Bash:**

```bash
api_id="$(docker compose -p flow-lab-002 -f compose.yaml ps -q api)"
test -n "$api_id"
docker inspect --format '{{json .HostConfig.PortBindings}}' "$api_id"
docker inspect --format '{{json .State.Health}}' "$api_id"
```

Kỳ vọng chỉ API có mapping host loopback 18094. Đối với Redis/broker, **không** có `ports` ở Compose model. Container khác trong cùng `app_net` vẫn truy cập được chúng qua service DNS; đó là cách thiết kế mong muốn trong bài.

**PowerShell:**

```powershell
$apiId = docker compose -p flow-lab-002 -f compose.yaml ps -q api
docker inspect --format '{{json .HostConfig.PortBindings}}' $apiId
docker inspect --format '{{json .State.Health}}' $apiId
```

## 11. Gửi job qua HTTP và theo dõi kết quả

### 11.1. Gửi job đầu tiên từ Bash

```bash
curl -fsS -X POST 'http://127.0.0.1:18094/jobs' \
  -H 'Content-Type: application/json' \
  --data '{"text":"docker compose multi service"}'
```

Kỳ vọng response **HTTP 202** với JSON tương đương:

```json
{
  "id": "00000000-0000-4000-8000-000000000001",
  "state": "queued",
  "status_url": "/jobs/00000000-0000-4000-8000-000000000001"
}
```

ID trên là **giá trị minh họa**; phải dùng UUID thật trả về từ lệnh của bạn. Muốn xem mã HTTP cùng response:

```bash
curl -i -X POST 'http://127.0.0.1:18094/jobs' \
  -H 'Content-Type: application/json' \
  --data '{"text":"flow with status"}'
```

### 11.2. Windows PowerShell gửi cùng job

```powershell
$job = Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:18094/jobs" -ContentType "application/json" -Body '{"text":"docker compose multi service"}'
$job
$job.id
```

PowerShell `Invoke-RestMethod` tự giải JSON thành object, dễ lấy `$job.id`. Không dùng bản PowerShell nếu terminal của bạn là Bash.

### 11.3. Polling một job trong Bash

Sao chép UUID thực tế vào biến:

```bash
JOB_ID='dan-uuid-thuc-tu-POST'
curl -fsS "http://127.0.0.1:18094/jobs/$JOB_ID"
```

Chuỗi `dan-uuid-thuc-tu-POST` là placeholder, phải thay bằng UUID thực (kết quả 36 ký tự có dấu gạch ngang). Bạn có thể kiểm tra vài lần cách nhau 1–2 giây. Khi worker xử lý xong, output dự kiến:

```json
{
  "id": "00000000-0000-4000-8000-000000000001",
  "state": "done",
  "result": "DOCKER COMPOSE MULTI SERVICE"
}
```

Nếu vừa submit xong mà lần GET đầu tiên đã `done`, đó là kết quả bình thường vì worker chạy nhanh. Nếu thấy `queued`/`processing`, chờ tiếp và kiểm tra logs khi quá lâu.

### 11.4. Polling trong PowerShell

```powershell
Invoke-RestMethod -Uri ("http://127.0.0.1:18094/jobs/" + $job.id)
```

Nếu response 404, phân biệt job ID bị copy sai, TTL hết, Redis restart/evict hay API đang trỏ sai môi trường. **HTTP 404 không tự chứng minh job chưa từng được RabbitMQ nhận hoặc chưa từng chạy**.

### 11.5. Kiểm tra worker log theo ID

```bash
docker compose -p flow-lab-002 -f compose.yaml logs \
  --no-color --tail=80 worker
```

Kỳ vọng một dòng `job_done id=<UUID thực>`. Mục tiêu là chứng minh consumer đã xử lý thông điệp tương ứng. Không cần in `text` gốc vào logs; ID đủ để đối chiếu với API và cache trong bài.

### 11.6. Đọc dữ liệu cache an toàn trong lab

Với UUID đã nhận:

```bash
docker compose -p flow-lab-002 -f compose.yaml exec -T cache \
  redis-cli HGETALL "job:$JOB_ID"

docker compose -p flow-lab-002 -f compose.yaml exec -T cache \
  redis-cli TTL "job:$JOB_ID"
```

Kỳ vọng `HGETALL` có `state`, `done`, `result` và chữ viết hoa; `TTL` là số giây còn lại, thường nhỏ hơn hoặc bằng 600. Redis `TTL=-2` nghĩa key không còn; `TTL=-1` nghĩa key còn nhưng không có expiration. Trong lab, worker gia hạn TTL khi ghi kết quả, nên dự kiến TTL dương nếu chưa hết hạn.

PowerShell thay `"job:$JOB_ID"` bằng `("job:" + $job.id)`. Chỉ dùng các lệnh đọc đơn giản này cho **Redis demo không chứa dữ liệu thật**; với hệ thống có credentials/PII, phải tuân thủ quy định truy cập và không in raw cache vào log công khai.

## 12. Kiểm chứng RabbitMQ: queue, message và ACK

### 12.1. Xem queue từ trong broker container

```bash
docker compose -p flow-lab-002 -f compose.yaml exec -T -u rabbitmq broker \
  rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
```

Kỳ vọng queue `work_items` xuất hiện. Khi worker xử lý xong và không còn message chờ, `messages_ready` và `messages_unacknowledged` thường bằng 0. `consumers` ít nhất 1 khi worker đang kết nối/subscribe; nếu không, kiểm tra worker logs và auth.

**Diễn giải đúng chỉ số:**

| Chỉ số | Điều cho biết | Không chứng minh |
|---|---|---|
| `messages_ready` | Message đang sẵn sàng được giao cho consumer | Tổng số job từng chạy |
| `messages_unacknowledged` | Message đã giao nhưng broker chưa nhận ACK | Job đang thành công hay không |
| `consumers` | Số consumer subscriptions hiện hoạt | Mọi worker đã xử lý đúng nghiệp vụ |
| Queue durable | Queue definition được đánh dấu durable | Mọi dạng mất dữ liệu đều được loại bỏ |
| Message persistent | Publisher đánh dấu delivery mode 2 | Exactly-once, dữ liệu kết quả bền vững |

RabbitMQ CLI có thể cần thời gian để liên hệ Erlang node, và cú pháp/format có thể thay theo phiên bản. Nếu `rabbitmqctl` báo permission/cookie error, kiểm tra image/user/daemon được phép, không tự cấp `privileged` hoặc xóa volume.

### 12.2. ACK xuất hiện ở đâu trong kiến trúc?

```text
RabbitMQ queue
  ready -> delivered/unacked -> ACK -> removed
                              |
                              +-- NACK(requeue=True) -> ready (hoặc redeliver)
                              |
                              +-- connection lost -> unacked được requeue
```

ACK ở mức broker **không đồng nghĩa transaction của database nghiệp vụ đã commit**. Worker trong lab ACK sau khi ghi Redis xong; nhưng Redis chỉ là cache, nên vẫn có thể mất kết quả đã ACK sau restart. Đây là lý do bài thực hành phải kiểm chứng cả queue, worker và cache — **không chỉ** một thành phần.

## 13. Bài thử A: dừng worker để tạo backlog có kiểm soát

### 13.1. Dừng chỉ một service của project lab

**Điều kiện an toàn:** Đây là Docker daemon thực hành, không phải worker production. Hãy thực hiện sau khi job đầu tiên đã `done`:

```bash
docker compose -p flow-lab-002 -f compose.yaml stop worker
docker compose -p flow-lab-002 -f compose.yaml ps -a
```

`restart: unless-stopped` không mặc nhiên khởi động lại container ngay sau **manual stop**; đây là hành vi Docker cần phân biệt với một process crash. API, broker và cache vẫn có thể tiếp tục phục vụ.

### 13.2. Gửi hai job khi worker đang dừng

```bash
curl -fsS -X POST http://127.0.0.1:18094/jobs \
  -H 'Content-Type: application/json' \
  --data '{"text":"message one"}'

curl -fsS -X POST http://127.0.0.1:18094/jobs \
  -H 'Content-Type: application/json' \
  --data '{"text":"message two"}'
```

Ghi lại hai ID thực. Vì không còn consumer, API vẫn có thể publish nếu broker/cache healthy. Khi worker chưa chạy:

- Redis có thể giữ `state=queued` cho các ID.
- RabbitMQ có `messages_ready` tăng lên (nếu không có consumer khác ngoài lab).
- `messages_unacknowledged` thường 0 vì chưa giao message cho worker.
- HTTP `/ready` của API **vẫn có thể trả true**: API có thể xếp việc, nhưng hệ thống tổng thể **chưa xử lý xong** job.

Đây là minh chứng rằng **API readiness khác end-to-end business readiness**. Tại production có thể cần thêm backlog/queue-age SLO, alerts và status API phản ánh trạng thái xử lý.

### 13.3. Đọc backlog

```bash
docker compose -p flow-lab-002 -f compose.yaml exec -T -u rabbitmq broker \
  rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
```

Kỳ vọng `work_items` có ít nhất hai messages ready nếu bạn chỉ vừa gửi hai job và chưa có consumer nào khác. Không suy ra mỗi job phải tương ứng một hàng được nhìn thấy ổn định tại mọi thời điểm nếu worker đã được start/scale hoặc có consumer khác.

### 13.4. Start worker và quan sát queue drain

```bash
docker compose -p flow-lab-002 -f compose.yaml start worker
docker compose -p flow-lab-002 -f compose.yaml logs --no-color --tail=50 worker
docker compose -p flow-lab-002 -f compose.yaml exec -T -u rabbitmq broker \
  rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
```

Sau khi worker xử lý xong, hai ID dự kiến chuyển sang `done` trong Redis và queue giảm về 0 ready/unacked. Vì phép xử lý là `text.upper()` nên kết quả dự kiến `MESSAGE ONE` và `MESSAGE TWO`.

**Chú ý TTL:** nếu để job chờ hơn 600 giây, Redis hash `queued` có thể hết hạn trước khi worker chạy. Worker vẫn có thể consume message và tạo lại hash khi hoàn thành, nhưng việc tra cứu state **trong thời gian chờ** không còn đáng tin. Đây là một giới hạn cố ý của kiến trúc demo; production cần job record bền vững.

## 14. Bài thử B: scale worker nhưng không nhân đôi cổng HTTP

### 14.1. Scale thành hai replicas

Khi broker/cache đang healthy và image đã có:

```bash
docker compose -p flow-lab-002 -f compose.yaml \
  up -d --no-build --scale worker=2

docker compose -p flow-lab-002 -f compose.yaml ps -a
docker compose -p flow-lab-002 -f compose.yaml logs --no-color --tail=60 worker
```

Kỳ vọng có **hai container worker** nhưng vẫn chỉ một service API publish `127.0.0.1:18094`. Worker không có `ports` và không có `container_name` cố định, nên nhiều replica có thể cùng consume `work_items` theo cơ chế competing consumers của RabbitMQ.

### 14.2. Gửi một nhóm job ngắn

Trên Bash:

```bash
for text in alpha bravo charlie delta echo foxtrot; do
  curl -fsS -X POST http://127.0.0.1:18094/jobs \
    -H 'Content-Type: application/json' \
    --data "{\"text\":\"$text\"}"
  printf '\n'
done
```

Đây là ví dụ sử dụng các chuỗi cố định an toàn, không lấy input tùy ý từ shell. Nếu dùng PowerShell, gửi các request với `Invoke-RestMethod` và chuỗi JSON tương đương, không copy nguyên `for ...; do`.

Kiểm tra:

```bash
docker compose -p flow-lab-002 -f compose.yaml logs --no-color --tail=100 worker
docker compose -p flow-lab-002 -f compose.yaml exec -T -u rabbitmq broker \
  rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged consumers
```

Bạn có thể thấy `worker_ready` từ hai replica và những `job_done` được phân phối giữa chúng. Nhưng scheduler/broker không bắt buộc chia chính xác 50/50; với job cực nhanh hoặc một worker đến sớm, phân phối có thể lệch.

### 14.3. Tham số `prefetch_count=1` có tác dụng gì?

`basic_qos(prefetch_count=1)` giới hạn số message chưa ACK mà broker được phép giao cho **mỗi consumer** trong semantics áp dụng. Điều đó giúp tránh một worker chiếm quá nhiều việc chưa hoàn thành, nhưng không phải cơ chế bảo đảm công bằng tuyệt đối hoặc tối ưu throughput.

Nếu worker xử lý nhiệm vụ tốn CPU, hai replica trên **cùng Docker daemon** có thể tăng concurrency khi còn capacity. Chúng **không** tạo high availability đa host. Nếu broker chết hoặc host mất điện, cả hai consumers vẫn bị ảnh hưởng.

### 14.4. Giảm scale về một replica

```bash
docker compose -p flow-lab-002 -f compose.yaml \
  up -d --no-build --scale worker=1
```

Chỉ thực hiện khi công việc demo đã hoàn thành. Với workload thật, scale down khi worker đang xử lý có thể dẫn đến redelivery và duplicate side effects; cần graceful shutdown, drain/in-flight controls và idempotency ở business layer.

## 15. Bài thử C: restart Redis để thấy giới hạn của cache

### 15.1. Đọc trạng thái của một job đã `done`

Chọn job vừa thành công, xác minh lần cuối:

```bash
JOB_ID='dan-uuid-da-done'
curl -fsS "http://127.0.0.1:18094/jobs/$JOB_ID"
```

Đợi job thực sự `done` để tránh lẫn với việc Redis bị reset khi message còn in-flight. Trong lab Redis được cấu hình `--save "" --appendonly no`, nên **không có persistence qua restart process**.

### 15.2. Restart **chỉ cache của lab**

```bash
docker compose -p flow-lab-002 -f compose.yaml restart cache
docker compose -p flow-lab-002 -f compose.yaml ps -a
```

Khi Redis khởi động lại, dữ liệu in-memory biến mất. API Redis client có thể kết nối lại qua pool; trong lúc cache đang restart, `GET /jobs/{id}` có thể tạm 503, còn sau khi cache ready thì thường 404:

```bash
curl -i "http://127.0.0.1:18094/jobs/$JOB_ID"
curl -fsS http://127.0.0.1:18094/ready
```

Kỳ vọng sau khi Redis phục hồi: `/ready` có thể trở lại true, nhưng `GET` với ID cũ trả `not_found_or_expired`. Vì RabbitMQ đã ACK job khi worker xử lý xong, message **không còn trong queue** để tự tái tạo kết quả. Đây là sự phân biệt quan trọng giữa **cache** và **source of truth**.

### 15.3. Sau khi mất cache, luồng mới còn hoạt động không?

```bash
curl -fsS -X POST http://127.0.0.1:18094/jobs \
  -H 'Content-Type: application/json' \
  --data '{"text":"new after redis restart"}'
```

Sau khi Redis/RabbitMQ ready và worker kết nối, job mới dự kiến hoàn tất. Cách API/worker khôi phục socket phụ thuộc client library và lỗi cụ thể; nếu không phục hồi, đọc logs để xác định thay vì mặc định `depends_on` sẽ restart mọi dependent.

**Không dùng bài thử này trên một cache production**, vì việc restart có thể mất trạng thái, tăng tải database hoặc ảnh hưởng service khác.

## 16. Bài thử D (tùy chọn): broker tạm ngừng và phục hồi

### 16.1. Mục tiêu thử nghiệm

Thử **chỉ trong lab** sau khi không còn job quan trọng. Dừng RabbitMQ để quan sát:

- API `/health` có thể vẫn 200 vì HTTP process sống.
- API `/ready` chuyển 503 do AMQP connection không thành công.
- `POST /jobs` có thể trả 503 `publish_not_confirmed` thay vì mất request silently.
- Worker có thể phát hiện disconnect, đăng nhập lại sau khi broker phục hồi.

### 16.2. Thao tác có kiểm soát

```bash
docker compose -p flow-lab-002 -f compose.yaml stop broker

curl -i http://127.0.0.1:18094/ready

docker compose -p flow-lab-002 -f compose.yaml start broker
docker compose -p flow-lab-002 -f compose.yaml ps -a
docker compose -p flow-lab-002 -f compose.yaml logs --no-color --tail=80 worker broker
```

Đợi broker healthy trước khi POST lại một job mới. Không dùng `docker compose down -v` hoặc xóa volume để “khôi phục” broker. Lệnh `stop broker` ở đây tác động lên một service của đúng Compose project lab, không phải mọi RabbitMQ instance trên host.

### 16.3. Message durable có ý nghĩa tới đâu?

Nếu broker bị restart đúng quy trình, queue durable và messages persistent đã được broker nhận/ghi nhận theo contract có thể tiếp tục tồn tại khi dùng cùng volume. Nhưng:

- Không bảo đảm durability trước mọi tình huống mất ổ đĩa hoặc corrupt volume.
- Không bảo đảm một single-node RabbitMQ phục vụ liên tục khi container/host chết.
- Không bảo đảm consumer không nhận message trùng sau reconnect.
- Không bảo đảm job result trong Redis còn nếu Redis cũng restart.
- Không thay thế backup, quorum queue/HA design và kiểm chứng recovery.

**Không cần phá host hoặc kill -9 broker** để “chứng minh” lý thuyết. Hãy hiểu semantics qua các bước dừng/start trong lab và tài liệu chính thức.

## 17. Xác minh image, network, volumes và giới hạn tài nguyên

### 17.1. API và worker có dùng cùng image ID không?

Trên Bash:

```bash
api_id="$(docker compose -p flow-lab-002 -f compose.yaml ps -q api)"
worker_id="$(docker compose -p flow-lab-002 -f compose.yaml ps -q worker)"

test -n "$api_id" && test -n "$worker_id"

docker inspect --format '{{.Image}}' "$api_id"
docker inspect --format '{{.Image}}' "$worker_id"
docker image inspect --format '{{.Id}}' compose-flow-app:lab
```

Khi worker đang scale **1 replica** trên cùng Docker Engine và image local tag chưa bị ghi đè, ba image IDs dự kiến khớp. Nếu worker scale nhiều replicas, `ps -q worker` có thể in nhiều IDs; phải inspect từng container thay vì truyền tất cả vào một string.

Việc **cùng local image ID** trong lab không thay thế registry digest/signature/provenance ở production. Với multi-platform images, host AMD64/ARM64 có thể có local IDs khác nhau dù thuộc cùng release index digest.

### 17.2. Kiểm tra service DNS và mạng nội bộ

API/worker gửi request qua `cache:6379` và `broker:5672`. Có thể kiểm tra việc phân giải DNS bằng lệnh chỉ đọc từ application container:

```bash
docker compose -p flow-lab-002 -f compose.yaml exec -T api \
  python -c "import socket; print('cache', socket.gethostbyname('cache')); print('broker', socket.gethostbyname('broker'))"
```

IP được in có thể thay đổi khi recreate; ứng dụng cần **tiếp tục dùng service names** và client library reconnect, không lưu IP container cố định trong cấu hình.

Không publish Redis/RabbitMQ ra `0.0.0.0` để giải quyết lỗi kết nối nội bộ. Phần lớn lỗi là hostname/env/credentials/dependency chưa ready, không phải thiếu host port.

### 17.3. Kiểm tra memory và root filesystem

```bash
docker inspect --format \
  'user={{.Config.User}} readonly={{.HostConfig.ReadonlyRootfs}} memory_bytes={{.HostConfig.Memory}}' \
  "$api_id"

docker stats --no-stream
```

Trên Engine/Linux cgroup hỗ trợ, `mem_limit: 128m` được ánh xạ thành giới hạn khoảng `134217728 bytes`; nếu thiếu hoặc khác, cần kiểm tra phiên bản, HostConfig và kernel thay vì coi `config --quiet` là bằng chứng enforcement. `docker stats` là số liệu thời điểm lấy mẫu, không tự xác nhận hiệu năng ổn định.

### 17.4. Kiểm tra named volume thuộc đúng project

```bash
docker volume ls --filter label=com.docker.compose.project=flow-lab-002
docker network ls --filter label=com.docker.compose.project=flow-lab-002
```

Kỳ vọng volume cho RabbitMQ và network `app_net` thuộc project được gắn label tương ứng. **Chỉ liệt kê** để kiểm chứng ownership, không chạy prune/xóa dữ liệu.

## 18. Ma trận sự cố: bắt đầu từ đâu khi job không `done`?

| Triệu chứng | Giả thuyết chính | Lệnh/quan sát | Hướng xử lý |
|---|---|---|---|
| `config --quiet` fail | YAML/schema/đường dẫn nội suy sai | `docker compose config` | Sửa model trước khi start |
| `api` không build | Base image/registry hoặc pip/requirements | `docker compose build api` output | Kiểm tra network, image, dependency version |
| Broker unhealthy | RabbitMQ chưa startup, cookie/volume, memory pressure | `logs broker` và health | Đợi startup, kiểm tra volume/RAM; không xóa data |
| Redis unhealthy | Redis chưa start hoặc command sai | `logs cache`, `redis-cli ping` | Kiểm tra config, runtime |
| API trả 503 `/ready` | Một dependency down/auth/network sai | API logs, broker/cache health | Sửa kết nối; không bật host ports |
| API healthy nhưng POST 503 | Broker chưa xác nhận publish | `publish_not_confirmed` và broker logs | Kiểm tra AMQP, không retry mù quáng |
| POST 202, GET `queued` mãi | Worker down/disconnected, queue backlog | `ps worker`, `list_queues`, worker logs | Start/reconnect worker, xem backlog |
| GET `processing` kéo dài | Worker lỗi, Redis lỗi, message unacked | Queue unacked, worker logs | Xử lý retry/timeout; tránh xử lý hai lần |
| GET 404 ngay | UUID sai, TTL expired, cache mất | Redis `HGETALL`/`TTL` | Kiểm tra ID và lịch sử logs/broker |
| `work_items` chưa xuất hiện | API/worker chưa declare queue được | Logs, RabbitMQ CLI | Kiểm tra creds, AMQP URL, queue params |
| `consumers=0` | Worker không kết nối/subscribe | Worker logs, `ps` | Điều tra auth/reconnect |
| `messages_ready` tăng | Consumer không theo kịp hoặc bị stop | Queue depth/age, worker health | Thêm capacity có đo, kiểm tra bottleneck |
| `messages_unacknowledged` tăng | Worker đang xử lý lâu hoặc không ACK | Worker logs, prefetch, metrics | Xem runtime, timeout và idempotency |
| Worker logs `invalid_message` | Payload khác schema | Logs và publisher schema | Validation, versioning, DLQ; lab reject |
| Duplicate `job_done` | Redelivery hoặc retry | Job ID + delivery logs | Idempotency bền vững tại nghiệp vụ |
| API bị port conflict | Host 18094 bị chiếm | `ps -a`, port bindings | Chọn cổng loopback rảnh |
| Worker scale fail | Fixed name/host port hoặc thiếu tài nguyên | `ps`, Compose errors | Bỏ cổng/`container_name` ở worker |
| Cache restart làm mất history | Redis được cấu hình ephemeral | Redis TTL/keys, GET 404 | Production cần durable job DB |
| Broker restart vẫn mất queue | Volume reset/corrupt, durable/persistent config sai | Broker logs, queue state | Review storage/retention/backup |
| Container exit 137 | Có thể OOM hoặc SIGKILL khác | `docker inspect` State.OOMKilled, host logs | Xác minh OOM trước khi tăng limit |
| API/worker chạy nhưng khác code | Build/tag stale hoặc container cũ | Image ID/runtime inspect | Rebuild/promote đúng image đã test |
| Docker Desktop chạy chậm | VM memory/disk hoặc file sharing | `docker info`, stats, Desktop resource budget | Điều chỉnh có quản trị/đo đạc |

### 18.1. Trình tự truy vết một job

```text
POST /jobs trả gì?
  |
  +-- 400: validate payload
  |
  +-- 503: kiểm tra Redis/RabbitMQ, publisher confirmation mơ hồ
  |
  +-- 202 + UUID
          |
          v
      GET /jobs/<id>
          |
          +-- queued/processing -> xem worker và queue
          |
          +-- done -> đối chiếu worker log + Redis TTL + queue ACK
          |
          +-- 404 -> cache expired/restarted hoặc UUID sai
          |
          +-- 503 -> Redis không sẵn sàng
```

Không kết luận một job “mất” chỉ vì API không thấy Redis key. RabbitMQ có thể còn pending/unacked message; ngược lại message có thể đã ACK nhưng cache bị mất. Cần liên kết **job ID** với cả ba nguồn bằng chứng và nhận diện đâu là sự thật bền vững trong thiết kế.

## 19. Các bảo đảm mà lab **không** cung cấp

### 19.1. Publisher confirm và ACK không tạo một transaction xuyên Redis/RabbitMQ

Giả sử API thực hiện:

```text
Redis HSET job:123 = queued -> OK
RabbitMQ publish -> lỗi trước confirm
```

Redis có thể vẫn nói `queued` dù broker không nhận message. Hoặc broker **đã nhận** nhưng API không nhận được confirm. Hai kết quả cần thiết kế idempotency/compensation; chỉ dùng `try/except` không biến chúng thành một atomic transaction.

### 19.2. “At least once” nghĩa là phải chịu trùng lặp

Giả sử worker ghi Redis `done` thành công, ngay trước `basic_ack` thì kết nối broker mất. Broker có thể redeliver thông điệp đó. Nếu worker thực hiện một external side effect không idempotent, side effect có thể xảy ra lần thứ hai.

Production nên tạo record xử lý job ID **bền vững** ở database có unique constraint/transaction, hoặc API đích hỗ trợ idempotency key. Redis state có TTL chỉ đủ minh họa và có thể mất.

### 19.3. Cache không thể là nguồn kết quả cuối cùng

Trong lab, Redis `done` là nơi **duy nhất** lưu kết quả đã ACK. Sau restart, kết quả biến mất; nó không tồn tại trong RabbitMQ queue vì message đã ACK. Hệ thống thật thường có:

```text
Database source of truth: jobs(id, status, result_ref, version...)
       |
       +-- Outbox event cùng transaction
                |
                v
           RabbitMQ broker
                |
                v
            Worker -> DB commit + idempotency
                |
                v
          Redis cache/read model (có thể làm mới lại từ DB)
```

Đây là sơ đồ **mở rộng kiến trúc**, không phải tệp/lệnh runnable của lab. Cần thiết kế transaction boundaries, message schema, outbox relay, event reconciliation và lỗi partial commit riêng.

### 19.4. Persistent queue không đồng nghĩa high availability

Lab chỉ có **một broker container/một Docker daemon/một named volume**. Khi host mất nguồn hoặc đĩa hỏng, cả API, worker, Redis và RabbitMQ đều bị ảnh hưởng. Nếu có mục tiêu RTO/RPO và chịu lỗi node, cần xem xét broker replication/quorum queues, storage, backup, HA và platform orchestration phù hợp; chỉ `docker compose up --scale worker=3` không tạo failure domain khác.

### 19.5. Redis là cache, nhưng cũng có thể chạy các chế độ khác

Redis có hỗ trợ persistence, replication và các cấu hình khác ngoài lab. Bài này **cố ý tắt persistence** để minh họa tính tạm của cache. Không được suy rằng “Redis luôn làm mất dữ liệu khi restart” trong mọi hệ thống; hành vi phụ thuộc cấu hình, workload và recovery.

## 20. Checklist bảo mật và vận hành cho phiên bản production

### 20.1. Chuyển secret/config khỏi chuỗi demo

| Nhóm | Lab | Production cần xem xét |
|---|---|---|
| RabbitMQ user/password | Giá trị giả trong YAML | Secret manager, TLS AMQP, vhost/user riêng và least privilege |
| Redis auth | Không có auth, chỉ dùng network nội bộ demo | Redis ACL/TLS/network isolation theo threat model |
| API auth | Không có, chỉ bind host loopback | Authentication/authorization, rate limit, WAF/gateway nếu cần |
| Queue/payload | Text không nhạy cảm | Schema/version, PII classification, encryption, log redaction |
| Image | Tag demo và pip pinned | Digest/SBOM/scanning/signature/provenance, patch policy |
| Logs | In job ID | Structured logs/trace, retention, access control |
| Storage | Single broker named volume, cache ephemeral | Backup/restore, RPO/RTO, queue durability, DB source of truth |
| Worker retry | Backoff cố định và NACK | Backoff+jitter, retry limit, DLQ, poison message handling |
| Scaling | `--scale worker=2` trên host đơn | Capacity planning, autoscaling/queue depth, failure domains |
| Shutdown | Docker default termination | SIGTERM/drain, in-flight ACK, job timeout/lease |

**Không được dùng** image `rabbitmq:4-management-alpine` với admin credentials giả trên host public và cho rằng “không publish UI là đủ”. Production cần quyền broker, network policies, secrets, image updates và monitoring đúng mức.

### 20.2. Healthcheck theo đúng chức năng

Healthcheck Redis `redis-cli ping` chỉ chứng minh server trả lời Redis ping; RabbitMQ `rabbitmq-diagnostics -q ping` chủ yếu xác minh node phản hồi. API `/health` chỉ kiểm tra process; `/ready` phụ thuộc Redis/RabbitMQ. Một hệ thống còn cần:

- **Queue age:** job lâu nhất đang chờ đã bao lâu?
- **Backlog:** tốc độ publish so với tốc độ consume?
- **Consumer count:** có worker đủ năng lực hay không?
- **Error/retry rate:** có message poison hoặc retry vô hạn?
- **End-to-end latency:** thời gian từ POST 202 tới `done`.
- **Business success rate:** kết quả đúng với dữ liệu thật và invariants.

Không biến probe healthcheck thành một thao tác nặng gây writes hoặc side effects liên tục.

### 20.3. Memory/resource isolation

Redis, RabbitMQ và Python có usage pattern khác nhau. Tăng `mem_limit` không tự tăng throughput nếu bottleneck là disk, DB hay network; tăng worker replicas không miễn phí về RAM/CPU và có thể làm broker chậm do quá nhiều connections. Đo `docker stats`, queue metrics và host/VM capacity, kiểm tra OOM thực tế trước khi chỉnh giới hạn.

Trên Docker Desktop Windows/macOS, Docker Engine chạy trong backend Linux VM nên tổng tài nguyên có thể bị giới hạn thấp hơn RAM vật lý của laptop. Không bắt hệ thống phải làm OOM để chứng minh giới hạn.

### 20.4. Không chẩn đoán bằng các lệnh phá dữ liệu

Với stack có broker volume:

- `docker compose down` thường **giữ** named volume.
- `docker compose down --volumes` có thể **xóa broker data** của project; không dùng trong chuỗi cleanup mặc định của bài.
- `docker system prune -a --volumes` là thao tác toàn daemon, có thể ảnh hưởng dự án khác; **không dùng**.
- Reset Docker Desktop backend có thể xóa dữ liệu Docker-managed; cần backup trước khi xử lý sự cố thật.

## 21. Checklist nghiệm thu bài tập tổng hợp

Đánh dấu từng mục sau khi **đã quan sát bằng chứng**, không đánh dấu chỉ vì copy code:

- [ ] Tôi hiểu bốn trách nhiệm API, Redis cache, RabbitMQ broker và worker.
- [ ] Có đúng sáu file lab; không cần file bí mật hoặc dữ liệu production.
- [ ] `docker compose config --quiet` pass và `config --services` có bốn service.
- [ ] Tôi biết Docker context nào đang chạy lab và host port 18094 có thể truy cập từ chính Docker host.
- [ ] Tôi chỉ build **một application image** cho API/worker.
- [ ] API/worker dùng service DNS `cache` và `broker`, không dùng IP cố định.
- [ ] Redis/RabbitMQ không được publish ra host, chỉ API trên `127.0.0.1`.
- [ ] Broker/Redis healthchecks đạt và worker có log `worker_ready`.
- [ ] Tôi phân biệt `GET /health` và `GET /ready`.
- [ ] `POST /jobs` trả 202 + ID khi publish confirm thành công.
- [ ] `GET /jobs/{id}` cuối cùng có `state=done` và kết quả chuyển chữ hoa.
- [ ] Tôi tìm được cùng ID trong worker log và Redis hash.
- [ ] Tôi kiểm tra RabbitMQ queue, `messages_ready`, `messages_unacknowledged` và `consumers`.
- [ ] Dừng worker làm backlog xuất hiện, nhưng API vẫn có thể xếp job.
- [ ] Start worker làm message được xử lý, có ACK sau Redis write.
- [ ] Scale worker lên hai replica mà không xung đột host port.
- [ ] Tôi biết `prefetch_count=1` và `auto_ack=False` giúp điều khiển delivery như thế nào.
- [ ] Restart Redis cho thấy kết quả đã ACK có thể mất khi cache không persistence.
- [ ] Tôi giải thích được vì sao publisher confirm vẫn có khoảng mơ hồ nếu connection lỗi.
- [ ] Tôi giải thích được vì sao at-least-once yêu cầu idempotency bền vững.
- [ ] Tôi biết queue durable và named volume broker không có nghĩa đã có HA.
- [ ] Tôi có ý tưởng bổ sung durable job DB/outbox/DLQ/retry metrics cho production.
- [ ] Tôi không dùng secret demo hoặc API không auth ở production.
- [ ] Tôi không xóa named volume hoặc chạy prune toàn daemon khi cleanup.

### 21.1. Rubric chấm bài gợi ý

| Tiêu chí | Điểm | Bằng chứng chấp nhận |
|---|---:|---|
| Compose topology + DNS + network | 20 | Bốn services chạy, chỉ API publish host port, config pass |
| API → broker → worker → Redis | 25 | Job ID từ POST xuất hiện ở worker và GET `done` đúng result |
| Healthcheck và dependency behavior | 15 | Có `ps`/`ready` và giải thích được giới hạn `depends_on` |
| Queue reliability semantics | 15 | Biết manual ACK, confirm, backlog và giới hạn exactly-once |
| Failure drills an toàn | 15 | Dừng/start worker, restart cache, giải thích kết quả |
| Bảo mật, tài nguyên và cleanup | 10 | Không public broker/cache, không secret thật, cleanup đúng project |
| **Tổng** | **100** | Đánh giá trên kết quả quan sát và lập luận, không chỉ số dòng code |

Nếu một bước thất bại vì image không có hỗ trợ architecture/registry/network của máy, ghi lại **blocker có bằng chứng** thay vì bật privileged/host networking hoặc xóa volume không kiểm soát.

## 22. Bài tập mở rộng sau khi lab cơ bản pass

### 22.1. Thêm test one-shot

Thiết kế một service `integration-test` chạy Python/curl, chỉ kích hoạt bằng profile `test`, chờ `api` healthy rồi gửi job và polling kết quả với timeout hữu hạn. Kết quả test service phải trả **exit code khác 0** khi không đạt; trong CI, dùng `--exit-code-from`/`--abort-on-container-exit` theo lệnh hỗ trợ để chặn pipeline.

**Tiêu chí:** Không bỏ qua exit code, không phụ thuộc job ID cũ, dọn project ngay cả khi test fail và không chạy test vô hạn.

### 22.2. Thêm dead-letter queue cho payload không hợp lệ

Vì worker hiện tại `basic_reject(requeue=False)`, message sai định dạng có thể bị drop khi chưa cấu hình DLX/DLQ. Hãy thiết kế queue arguments/policies có dead-letter exchange, retention và cơ chế kiểm tra message poison có quyền phù hợp.

**Tiêu chí:** Một message không hợp lệ không làm worker retry vô hạn; nội dung bị giữ/giám sát theo policy, tránh lộ PII. Nếu test cần publish message thô, chỉ làm trên RabbitMQ lab hoàn toàn cô lập.

### 22.3. Bổ sung durable job database

Thêm PostgreSQL hoặc managed database làm nguồn lưu `job_id`, `state`, `result`; Redis chuyển thành cache có thể làm mới từ DB. Khi API/worker ghi nhận thay đổi, dùng transaction/idempotency key, cân nhắc transactional outbox để giải quyết dual write giữa database và broker.

**Tiêu chí:** Restart Redis không làm API “quên” job đã hoàn thành; backup/restore data của DB được kiểm chứng. Đừng bind mount live PostgreSQL data vào workspace rồi copy nóng để backup.

### 22.4. Đo hàng đợi thay vì chỉ đếm container

Tạo 20 job với chuỗi ngắn, đo throughput và latency khi worker=1 so với worker=2, nhưng giữ request rate thấp trên máy lab. Quan sát `messages_ready`/`unacknowledged`, CPU/RAM Docker và thời gian hoàn thành.

**Tiêu chí:** Báo cáo có số đo, không khẳng định tốc độ tăng đúng gấp đôi; phân tích broker, Redis, Python worker và host resource budget.

### 22.5. Chuẩn hóa config cho dev/test/staging

Chuyển thông số không nhạy cảm vào `--env-file` và Compose overrides được review; secrets đi qua cơ chế riêng, không commit password. Dùng `docker compose config --quiet` và lọc những trường cần thiết, tránh in toàn bộ resolved environment có bí mật.

**Tiêu chí:** Cùng image digest đã kiểm thử được triển khai với cấu hình môi trường khác; không build lại ứng dụng tùy tiện ở staging/prod.

## 23. Dọn tài nguyên sau thực hành

### 23.1. Xem đúng project trước khi dọn

```bash
docker context show
docker compose -p flow-lab-002 -f compose.yaml ps -a
docker compose -p flow-lab-002 -f compose.yaml config --quiet
```

Xác minh bạn đang đứng trong **thư mục lab**, Docker context đúng và `flow-lab-002` thực sự là project do bạn tạo. Nếu còn bài thử cần kết quả, thu logs/IDs trước khi dừng.

### 23.2. Dừng/xóa containers/network, giữ broker volume

```bash
docker compose -p flow-lab-002 -f compose.yaml down
docker compose -p flow-lab-002 -f compose.yaml ps -a
docker volume ls --filter label=com.docker.compose.project=flow-lab-002
```

`down` thông thường xóa containers và network của project, nhưng **không tự xóa named volume** `broker_data` hay image cache. Lần sau dựng lại với cùng project name, broker có thể đọc state còn lưu trên volume đó; test cần môi trường sạch phải được thiết kế/đồng ý riêng, không tự động xóa.

Nếu muốn giải phóng volume lab sau này, phải chắc chắn volume đó **chỉ chứa dữ liệu giả của chính bài tập** và thực hiện quy trình xóa có kiểm tra tên/ownership; bài này **không cung cấp một lệnh xóa volume tự động**.

### 23.3. Không nhầm cleanup với reset nguồn dữ liệu

Redis cache trong bài được cấu hình không persistence nên đã mất state sau restart; RabbitMQ sử dụng volume riêng nên có lifecycle khác. Không có một lệnh `down` nào biến chúng thành **cùng semantics lưu trữ**. Trong hệ thống thật, container lifecycle, data retention, backup/restore, schema và secrets rotation là các quy trình riêng.

## 24. Tài liệu tham khảo và kết luận

- [Docker Compose — Overview](https://docs.docker.com/compose/)
- [Compose Specification — Services](https://docs.docker.com/reference/compose-file/services/)
- [Docker Compose — Networking](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Compose — Startup order và dependencies](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Compose — Healthchecks và restart trong service model](https://docs.docker.com/reference/compose-file/services/#healthcheck)
- [Docker Compose — Volumes](https://docs.docker.com/reference/compose-file/volumes/)
- [Docker Compose — Use secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Compose CLI — up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose CLI — exec](https://docs.docker.com/reference/cli/docker/compose/exec/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Engine — Storage volumes](https://docs.docker.com/engine/storage/volumes/)
- [Docker Engine — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring)
- [Redis — Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Redis — EXPIRE](https://redis.io/docs/latest/commands/expire/)
- [Redis — TTL](https://redis.io/docs/latest/commands/ttl/)
- [Pika — BlockingConnection adapter](https://pika.readthedocs.io/en/stable/modules/adapters/blocking.html)
- [redis-py — Client documentation](https://redis.readthedocs.io/en/stable/)

**Kết luận:** Một hệ thống nhiều container chỉ được chứng minh khi ta theo dõi được **một job đi hết đường: HTTP API nhận yêu cầu → RabbitMQ giữ và giao message → worker xử lý và ACK → Redis giữ state/result → API đọc ra kết quả**. `docker compose ps`, healthchecks và `depends_on` là điểm bắt đầu, nhưng không thay thế kiểm thử nghiệp vụ xuyên service. RabbitMQ durable/persistent messages, publisher confirms và manual ACK giúp kiểm soát các bước giao nhận; chúng **không bảo đảm exactly-once hoặc tạo database kết quả**. Redis cache có TTL hữu ích để tra cứu nhanh, nhưng một cache không persistence có thể mất kết quả đã ACK. Muốn dùng trong hệ thống quan trọng, cần thêm nguồn dữ liệu bền vững, idempotency, outbox/DLQ, secret management, metrics, backup, graceful shutdown và thử nghiệm recovery trong phạm vi an toàn.
