# Tổ chức worker và tác vụ định kỳ tách khỏi dịch vụ nhận HTTP

Trong chương **Ứng dụng nhiều tầng** của module **DEVOPS_DOCKER_COMPOSE**, một kiến trúc thực tế thường không chỉ có web server và database. Hệ thống còn phải gửi email, xử lý ảnh, tạo báo cáo, đồng bộ dữ liệu, làm sạch bản ghi cũ hoặc chạy tác vụ định kỳ. Nếu đưa tất cả công việc vào tiến trình đang nhận HTTP, mỗi request có thể phải chờ rất lâu; khi tác vụ lỗi hoặc cần scale, nó kéo theo cả web service.

**Tách vai trò** giúp giải quyết vấn đề này:

- **HTTP API** nhận yêu cầu, xác thực/kiểm tra dữ liệu và **đưa job vào hàng đợi**, rồi trả phản hồi nhanh.
- **Worker** chạy trong container riêng, lấy job từ hàng đợi và thực hiện công việc nền.
- **Scheduler** chạy trong container riêng, **tạo job theo lịch** để worker xử lý, thay vì để web server tự đếm giờ.
- **Queue/broker** là lớp trung gian chuyển giao công việc; trong lab ta dùng **Redis**.
- **Network, volume, environment, healthcheck, secrets và chính sách shutdown** phục vụ các nhu cầu vận hành khác nhau của stack.

Bài này xây dựng một ví dụ **Python HTTP API + Redis + worker + scheduler** bằng Docker Compose, có thể chạy để quan sát job được tạo từ HTTP lẫn từ lịch định kỳ. Ngoài cách cấu hình, chúng ta sẽ phân tích **các giới hạn độ tin cậy của hàng đợi Redis List**, chiến lược scale worker, nguy cơ scheduler chạy trùng và cách tổ chức job an toàn khi triển khai thật.

## 1. Vì sao không chạy mọi việc trong HTTP request?

Giả sử người dùng bấm “Xuất báo cáo” và một báo cáo mất 40 giây để tổng hợp. Nếu HTTP handler tự làm toàn bộ:

1. Kết nối HTTP phải giữ lâu, dễ bị timeout tại browser, proxy hoặc load balancer.
2. Mỗi request giữ tài nguyên xử lý của web server.
3. Nếu worker nội bộ cần restart hoặc gặp lỗi, người dùng trực tiếp chịu tác động.
4. Việc scale HTTP và scale xử lý báo cáo bị gắn chặt với nhau.
5. Khi chạy nhiều web replica, logic tác vụ định kỳ đặt trong từng web process có thể **chạy nhiều lần**.

Trong kiến trúc tách tầng, HTTP handler chỉ **xác nhận nhận việc** bằng `HTTP 202 Accepted` và một mã job. Người dùng tra trạng thái sau; worker xử lý ở nền. Một scheduler đơn lẻ có thể tạo job định kỳ vào **cùng hàng đợi** thay vì thực hiện mọi công việc ngay trong process chạy lịch.

```mermaid
flowchart LR
    U["Client / browser"] -->|"POST /jobs"| API["api: HTTP, port 8000"]
    API -->|"LPUSH job"| REDIS[("cache: Redis queue + status")]
    S["scheduler: mỗi 20 giây"] -->|"LPUSH periodic job"| REDIS
    REDIS -->|"BRPOP"| W1["worker replica 1"]
    REDIS -->|"BRPOP"| W2["worker replica 2 nếu scale"]
    W1 -->|"Ghi trạng thái"| REDIS
    W2 -->|"Ghi trạng thái"| REDIS
    API -->|"GET /jobs/id"| REDIS
    API -->|"HTTP 202 / trạng thái"| U
```

Điểm kiến trúc quan trọng: **HTTP service không chờ worker chạy xong một job**, và **scheduler không cần nhận HTTP traffic**. Cả ba vẫn dùng chung một hệ thống queue với quyền truy cập phù hợp.

### Phân biệt bốn thành phần

| Thành phần | Nhận công việc từ đâu? | Vòng đời thường gặp | Có cần publish port host? |
|---|---|---|---|
| `api` | HTTP requests từ client | Chạy lâu dài, trả response nhanh | Có thể cần; lab bind `127.0.0.1` trên Docker host. |
| `worker` | Queue/broker | Chạy lâu dài, lặp nhận và xử lý job | **Không**; worker chủ động lấy job qua mạng nội bộ. |
| `scheduler` | Đồng hồ/lịch hoặc sự kiện thời gian | Chạy lâu dài, phát hành job định kỳ | **Không**; scheduler đẩy job vào queue. |
| `cache` / broker | Kết nối từ api, worker, scheduler | Chạy lâu dài, giữ hàng đợi/trạng thái | **Không** trong lab, các service dùng DNS nội bộ. |

Một **one-off job** (ví dụ migration) lại có vòng đời khác: chạy xong rồi exit code 0. Không nhầm worker chạy mãi, scheduler chạy mãi và một tác vụ hữu hạn cần `service_completed_successfully`.

## 2. Tổ chức service trong Docker Compose

Compose quản lý nhiều service trong cùng project nhưng **mỗi service có command, số replica, healthcheck, stop policy và tập network riêng**. Ta không cần tạo một Dockerfile riêng cho từng vai trò nếu tất cả dùng cùng code runtime.

Ví dụ khái niệm:

```yaml
services:
  api:
    build: ./app
    command: ["python", "service.py", "api"]
    ports:
      - "127.0.0.1:8086:8000"

  worker:
    build: ./app
    command: ["python", "service.py", "worker"]

  scheduler:
    build: ./app
    command: ["python", "service.py", "scheduler"]
```

Dù cùng `build: ./app`, ba service là **ba loại container/process khác nhau**:

- `api` chỉ chạy vòng lặp HTTP.
- `worker` chỉ chờ và xử lý công việc từ queue.
- `scheduler` chỉ quyết định **khi nào cần tạo job**, không xử lý nội dung job.
- Mỗi service có thể được cập nhật hoặc scale theo nhu cầu riêng.

Đây chưa phải file chạy được vì còn thiếu Redis, môi trường kết nối và code. Ở mục 4 sẽ có trọn bộ cấu hình.

### Đừng dùng depends_on như một queue

`depends_on` mô tả thứ tự khởi động container. Nó **không tự chuyển job** từ API sang worker, không bảo đảm worker sẵn sàng xử lý, không lưu dữ liệu và không thực hiện retry. Những trách nhiệm đó thuộc **broker/queue và logic ứng dụng**.

Ví dụ:

```yaml
depends_on:
  cache:
    condition: service_healthy
```

Điều kiện này cho phép worker/API/scheduler **chờ Redis healthy ở startup**. Nếu Redis ngắt kết nối sau khi các service đã chạy, ứng dụng vẫn cần xử lý lỗi kết nối, retry và reconnect.

## 3. Những lựa chọn queue và lịch chạy

Một hệ thống background job có các lựa chọn khác nhau:

| Giải pháp | Phù hợp cho | Điểm phải lưu ý |
|---|---|---|
| **Redis List + LPUSH/BRPOP** | Demo đơn giản hoặc job không quan trọng; dễ hiểu quan hệ HTTP/worker. | `BRPOP` lấy job ra khỏi queue **trước khi xử lý**; nếu worker chết giữa chừng, job có thể mất. |
| **Redis Streams + consumer groups** | Cần theo dõi job chưa ack, nhiều consumer. | Phải triển khai `XACK`, xử lý pending, reclaim, retry và idempotency. |
| **RabbitMQ** | Message queue có cơ chế acknowledgment/routing đa dạng. | Cần quản trị broker, durability, retry/dead-letter và cấu hình consumer phù hợp. |
| **Celery/RQ/Dramatiq** (tùy hệ sinh thái) | Muốn dùng framework task queue thay vì tự viết vòng lặp. | Đọc rõ kết quả, retry/ack/scheduling và tính tương thích broker/backend. |
| **Cron / dedicated scheduler / CronJob** | Tạo tác vụ định kỳ theo thời gian hoặc lịch lịch biểu. | Cần chống chạy trùng, timezone, xử lý lịch bị bỏ lỡ và theo dõi kết quả. |

**Lab dùng Redis List để minh họa kiến trúc**, không tuyên bố bảo đảm exactly-once, at-least-once hay phục hồi job đầy đủ. Redis AOF có thể giúp lưu **các phần tử vẫn còn trong queue**, nhưng không làm `BRPOP` có acknowledgment. Sau khi worker pop job, job đó không còn trong list. Nếu worker crash trước khi đánh dấu hoàn tất, phải có quy trình phục hồi/requeue riêng.

Cũng cần hiểu **scheduler là nơi phát hành job**, không phải nơi thực thi job. Việc chạy scheduler mỗi 20 giây trong lab chỉ mô phỏng **chu kỳ tương đối tính từ lúc process start**; đó **không phải** biểu thức cron theo giờ địa phương, không bảo đảm bù những lần chạy bị bỏ lỡ khi container ngừng.

## 4. Lab chạy được: Python API, worker, scheduler và Redis

### 4.1. Cấu trúc thư mục

Tạo một thư mục project mới:

```text
tiered-jobs-lab/
├── compose.yaml
└── app/
    ├── Dockerfile
    ├── requirements.txt
    └── service.py
```

Lab không yêu cầu Python được cài trên host; Docker Engine build image Python rồi chạy trong container. Khi làm việc trên Docker Desktop hoặc remote Engine, xác nhận Docker context và đường dẫn build context của project.

### 4.2. requirements.txt

Tại `app/requirements.txt`:

```text
redis==5.2.1
```

Redis Python client là thư viện cần thiết để service gọi Redis. Trong dự án thật, nên quản lý dependencies/lockfile, image digest và quét lỗ hổng theo chính sách. Bài minh họa một bản dependency cố định để giảm khác biệt giữa các lần cài.

### 4.3. Dockerfile dùng chung cho cả ba vai trò

Nội dung `app/Dockerfile`:

```dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

RUN addgroup -S app && adduser -S app -G app
COPY --chown=app:app service.py ./

USER app
CMD ["python", "service.py", "api"]
```

Cùng một image có thể chạy ba mode:

```text
python service.py api
python service.py worker
python service.py scheduler
```

Compose sẽ ghi đè `CMD` bằng `command` cho từng service. Sự tách biệt được xác định bởi **process được chạy**, không cần ba Dockerfile giống nhau. Image dùng non-root user cho các tiến trình Python. Ví dụ không cần bind mount code trong runtime: mã nguồn đã được COPY vào image tại build, dễ kiểm soát hơn khi kiểm thử.

### 4.4. service.py — toàn bộ code của lab

Nội dung `app/service.py`:

```python
import json
import os
import signal
import sys
import threading
import time
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from redis import Redis, RedisError


REDIS_URL = os.environ.get("REDIS_URL", "redis://cache:6379/0")
QUEUE = "queue:jobs"
PORT = int(os.environ.get("PORT", "8000"))
SCHEDULE_SECONDS = int(os.environ.get("SCHEDULE_SECONDS", "20"))
stopping = threading.Event()

redis_client = Redis.from_url(
    REDIS_URL,
    decode_responses=True,
    socket_connect_timeout=3,
    socket_timeout=5,
)


def now():
    return datetime.now(timezone.utc).isoformat()


def enqueue(source):
    """Ghi status và thêm job vào queue trong một Redis transaction."""
    job_id = uuid.uuid4().hex
    record = {"id": job_id, "source": source}
    pipeline = redis_client.pipeline(transaction=True)
    pipeline.hset(
        f"job:{job_id}",
        mapping={"state": "queued", "source": source, "created_at": now()},
    )
    pipeline.expire(f"job:{job_id}", 86400)
    pipeline.lpush(QUEUE, json.dumps(record))
    pipeline.execute()
    print(f"[queue] enqueued id={job_id} source={source}", flush=True)
    return job_id


class Handler(BaseHTTPRequestHandler):
    def send_json(self, code, data):
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        path = self.path.split("?", 1)[0]

        if path == "/health":
            try:
                redis_client.ping()
                self.send_json(200, {"status": "ok"})
            except RedisError:
                self.send_json(503, {"status": "redis_unavailable"})
            return

        if path.startswith("/jobs/"):
            job_id = path[len("/jobs/"):]
            try:
                state = redis_client.hgetall(f"job:{job_id}")
            except RedisError:
                self.send_json(503, {"error": "redis_unavailable"})
                return
            if not state:
                self.send_json(404, {"error": "job_not_found"})
            else:
                self.send_json(200, {"id": job_id, **state})
            return

        self.send_json(404, {"error": "not_found"})

    def do_POST(self):
        if self.path != "/jobs":
            self.send_json(404, {"error": "not_found"})
            return
        try:
            job_id = enqueue("http")
        except RedisError:
            self.send_json(503, {"error": "redis_unavailable"})
            return

        # API chỉ xác nhận đã nhận việc, không xử lý job tại đây.
        self.send_json(202, {"id": job_id, "state": "queued"})


def run_api():
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)

    def shutdown_api(signum, frame):
        print(f"[api] signal={signum}; stopping HTTP", flush=True)
        # shutdown() phải được gọi từ thread khác với serve_forever().
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, shutdown_api)
    signal.signal(signal.SIGINT, shutdown_api)

    print(f"[api] listening on 0.0.0.0:{PORT}", flush=True)
    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.server_close()
        print("[api] stopped", flush=True)


def request_stop(signum, frame):
    print(f"[process] signal={signum}; will stop", flush=True)
    stopping.set()


def run_worker():
    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)
    print("[worker] started; waiting for queue", flush=True)

    while not stopping.is_set():
        try:
            item = redis_client.brpop(QUEUE, timeout=2)
        except RedisError as exc:
            print(f"[worker] redis unavailable: {type(exc).__name__}", flush=True)
            time.sleep(2)
            continue

        if item is None:
            continue

        job_id = None
        try:
            job = json.loads(item[1])
            job_id = job["id"]
            redis_client.hset(f"job:{job_id}", "state", "running")
            print(f"[worker] start id={job_id} source={job['source']}", flush=True)

            # Mô phỏng một công việc mất 5 giây.
            time.sleep(5)

            redis_client.hset(
                f"job:{job_id}",
                mapping={"state": "done", "finished_at": now()},
            )
            print(f"[worker] done id={job_id}", flush=True)
        except Exception as exc:
            print(f"[worker] failed: {type(exc).__name__}", flush=True)
            if job_id:
                try:
                    redis_client.hset(f"job:{job_id}", "state", "failed")
                except RedisError:
                    pass

    print("[worker] shutdown complete", flush=True)


def run_scheduler():
    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)

    if SCHEDULE_SECONDS < 1:
        raise ValueError("SCHEDULE_SECONDS must be positive")

    next_run = time.monotonic() + SCHEDULE_SECONDS
    print(f"[scheduler] interval={SCHEDULE_SECONDS}s", flush=True)

    while not stopping.is_set():
        if time.monotonic() >= next_run:
            try:
                enqueue("periodic")
            except RedisError as exc:
                print(
                    f"[scheduler] redis unavailable: {type(exc).__name__}",
                    flush=True,
                )
            next_run = time.monotonic() + SCHEDULE_SECONDS
        time.sleep(0.5)

    print("[scheduler] shutdown complete", flush=True)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "api"
    if mode == "api":
        run_api()
    elif mode == "worker":
        run_worker()
    elif mode == "scheduler":
        run_scheduler()
    else:
        raise SystemExit(f"Unknown mode: {mode}")
```

Code được giữ ngắn để người học nhìn rõ **ranh giới vai trò**:

- `POST /jobs` chỉ gọi `enqueue("http")` rồi trả `202`. Nó không gọi `time.sleep(5)` để xử lý job.
- `GET /jobs/<id>` đọc trạng thái `queued`, `running`, `done` hoặc `failed` từ Redis.
- Worker chạy vòng lặp `BRPOP`, xử lý mỗi job trong 5 giây, ghi trạng thái rồi tiếp tục lấy job.
- Scheduler dùng `time.monotonic()` để tạo một job với `source=periodic` theo chu kỳ tương đối. Worker xử lý cả hai loại job như nhau.
- API có endpoint `/health` kiểm tra khả năng gọi Redis, giúp healthcheck Compose phản ánh mức sẵn sàng kỹ thuật.
- Worker và scheduler bắt `SIGTERM`, ngừng nhận/tạo job mới rồi kết thúc. Khi signal tới lúc worker đang xử lý, nó cố hoàn tất job hiện tại trước khi thoát khỏi vòng lặp.

**Giới hạn kỹ thuật của lab:** Redis List và `BRPOP` **không có bước acknowledgment**. Nếu worker bị kill sau khi pop nhưng trước khi cập nhật `done`, job có thể không còn trong queue để chạy lại. `state=running` có thể tồn tại trong hash nhưng không tự phục hồi thành công việc. Cần broker/queue framework và recovery logic phù hợp khi job quan trọng.

## 5. compose.yaml hoàn chỉnh

Tại gốc `tiered-jobs-lab`, tạo `compose.yaml`:

```yaml
name: tiered-jobs-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - backend_net

  api:
    build:
      context: ./app
      dockerfile: Dockerfile
    command: ["python", "service.py", "api"]
    environment:
      REDIS_URL: redis://cache:6379/0
      PORT: "8000"
    ports:
      - "127.0.0.1:${API_PORT:-8086}:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
    stop_grace_period: 10s
    networks:
      - frontend_net
      - backend_net

  worker:
    build:
      context: ./app
      dockerfile: Dockerfile
    command: ["python", "service.py", "worker"]
    environment:
      REDIS_URL: redis://cache:6379/0
    depends_on:
      cache:
        condition: service_healthy
    stop_grace_period: 20s
    networks:
      - backend_net

  scheduler:
    build:
      context: ./app
      dockerfile: Dockerfile
    command: ["python", "service.py", "scheduler"]
    environment:
      REDIS_URL: redis://cache:6379/0
      SCHEDULE_SECONDS: "20"
    depends_on:
      cache:
        condition: service_healthy
    stop_grace_period: 10s
    networks:
      - backend_net

volumes:
  redis_data:

networks:
  frontend_net:
  backend_net:
```

**Compose không tự sinh hàng đợi hay lịch:** File YAML tạo và chạy đúng các process; logic enqueue/consume/schedule nằm trong `service.py`. Khi tắt scheduler, worker vẫn xử lý job HTTP; khi tắt worker, API vẫn có thể đưa job vào queue nếu Redis đang chạy.

### Vai trò các trường quan trọng

| Trường/cấu hình | Tác dụng | Điểm cần lưu ý |
|---|---|---|
| `build.context: ./app` | Cả ba tiến trình Python được build từ một cây mã nguồn. | Các service có thể dùng build cache; trong hệ thống thật nên phân phối image theo tag/digest đã kiểm tra. |
| `command: ... api/worker/scheduler` | Chọn **vai trò process** của container. | Tránh để một container chạy cả HTTP listener và cron loop trong cùng process. |
| `cache.healthcheck` và `depends_on: service_healthy` | Chờ Redis phản hồi PING trước khi start các process còn lại. | Không bảo đảm Redis vẫn healthy sau startup. |
| `frontend_net`/`backend_net` | API ở cả hai network; worker, scheduler, Redis chỉ ở backend. | Network không tự thay authentication/secrets. |
| `127.0.0.1:8086:8000` | Host truy cập API ở cổng 8086; trong container API lắng nghe 8000. | Nếu Engine remote, `127.0.0.1` thuộc Docker host, không mặc định laptop gọi CLI. |
| Không có `ports` ở worker/scheduler/cache | Không cần mở HTTP hoặc broker ra host để chúng làm việc. | Các service cùng backend vẫn kết nối `cache:6379`. |
| `redis_data:/data` và `appendonly yes` | Redis có nơi lưu AOF trên named volume qua recreate. | AOF không tạo acknowledgment cho job đã `BRPOP`. |
| `stop_grace_period: 20s` ở worker | Docker dành thời gian để job 5 giây đang chạy có thể kết thúc khi nhận SIGTERM. | Job thực dài hơn phải thiết kế timeout/checkpoint, không chỉ tăng grace vô hạn. |
| `SCHEDULE_SECONDS: "20"` | Scheduler phát hành job theo chu kỳ 20 giây trong lab. | Không phải cron theo mốc giờ, không có bù lịch hay leader election. |

Có ba service cùng `build`; Compose có thể tái sử dụng cache build cho các context giống nhau. Trong production, thường build **một image phiên bản duy nhất** trong pipeline rồi gắn image đó cho nhiều role, tránh việc mỗi role vô tình chạy một bản code khác.

## 6. Khởi chạy và quan sát từ HTTP tới worker

### 6.1. Kiểm tra cấu hình rồi dựng stack

Tại thư mục chứa `compose.yaml`:

```bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose up --build -d
docker compose ps --all
```

Đọc log:

```bash
docker compose logs --tail=50 cache
docker compose logs --tail=50 api
docker compose logs --tail=50 worker
docker compose logs --tail=50 scheduler
```

Khi service đã chạy đúng, dự kiến thấy:

- Redis trả lời healthcheck và có trạng thái healthy.
- API đang lắng nghe cổng 8000, healthcheck HTTP gọi được `/health`.
- Worker ghi `[worker] started; waiting for queue`.
- Scheduler ghi `[scheduler] interval=20s` rồi tạo job sau khoảng 20 giây.
- Worker/scheduler **không có HTTP healthcheck**; một container running chỉ chứng minh process còn tồn tại, không chứng minh đã xử lý một job thành công.

Nếu lần đầu build image tải dependencies từ Internet, thời gian có thể dài hơn những lần sau. `docker compose up --build -d` không phải bộ kiểm thử nghiệp vụ; cần các phép thử bên dưới.

### 6.2. Gọi HTTP API và lấy job ID

Từ Docker host chạy:

```bash
curl -i http://127.0.0.1:8086/health
curl -i -X POST http://127.0.0.1:8086/jobs
```

Kết quả `POST /jobs` đại diện:

```json
{
  "id": "e6f7a8b9c0d142fca8b9a1c2d3e4f567",
  "state": "queued"
}
```

Giá trị ID ở trên **chỉ là ví dụ**; mỗi request tạo UUID mới. `HTTP 202 Accepted` nghĩa là API đã enqueue được job vào Redis, **chưa** nghĩa job đã hoàn tất.

Trên PowerShell, nếu `curl` là alias khác với curl executable, có thể dùng `curl.exe` hoặc công cụ HTTP tương đương. Nếu API đang chạy trên remote Docker Engine và chỉ bind `127.0.0.1` tại Engine, bạn phải thực hiện phép thử từ đúng Docker host hoặc thiết kế truy cập phù hợp; không tự mở port ra LAN/Internet chỉ để thử lab.

### 6.3. Kiểm tra trạng thái job

Thay `JOB_ID` bằng ID thực tế từ response:

```bash
curl http://127.0.0.1:8086/jobs/JOB_ID
```

Kết quả có thể đổi theo thời điểm:

```json
{
  "id": "e6f7a8b9c0d142fca8b9a1c2d3e4f567",
  "state": "done",
  "source": "http",
  "created_at": "2026-01-01T00:00:00+00:00",
  "finished_at": "2026-01-01T00:00:05+00:00"
}
```

Các timestamp chỉ là ví dụ về định dạng ISO 8601 UTC. Ở lần gọi ngay sau `POST`, trạng thái thường là `queued` hoặc `running`; sau khi worker xử lý khoảng 5 giây, trạng thái trở thành `done` nếu không có lỗi.

Quan sát log trực tiếp:

```bash
docker compose logs --timestamps --tail=100 worker
docker compose logs --timestamps --tail=100 api
```

Các thông điệp cần thấy có dạng `[queue] enqueued ... source=http` ở API và `[worker] start/done ... source=http` ở worker. Từ đó xác nhận hai tiến trình tách biệt: API **nhận việc**, worker **xử lý việc**.

### 6.4. Quan sát tác vụ định kỳ

Đợi scheduler hoạt động qua ít nhất một chu kỳ `SCHEDULE_SECONDS=20`, rồi xem:

```bash
docker compose logs --timestamps --tail=100 scheduler
docker compose logs --timestamps --tail=100 worker
```

Log scheduler dự kiến chứa:

```text
[scheduler] interval=20s
[queue] enqueued id=... source=periodic
```

Log worker dự kiến có:

```text
[worker] start id=... source=periodic
[worker] done id=...
```

**Scheduler chỉ enqueue**; nó không mở HTTP listener và không tự thực hiện phần `time.sleep(5)` của job. Khi cả job từ HTTP và job định kỳ cùng nằm trong queue, worker xử lý theo thứ tự queue (lệnh `LPUSH` + `BRPOP` hình thành một hàng đợi FIFO đơn giản).

Đừng suy diễn rằng scheduler hoạt động đúng “mỗi đúng 20 giây tuyệt đối”: code dùng đồng hồ monotonic với polling 0,5 giây, việc enqueue có thể trễ do CPU, network hoặc Redis. Khi container restart, lịch bắt đầu lại từ đầu; không có cơ chế bù các lần chạy bị lỡ.

## 7. Scale worker độc lập với API và scheduler

Giá trị lớn của kiến trúc là **scale riêng tầng xử lý công việc**. Trong lab, worker không publish port, không có `container_name` cố định và chỉ lấy job qua Redis, nên có thể tăng replica bằng:

```bash
docker compose up -d --scale worker=3
docker compose ps --all
docker compose logs --tail=100 worker
```

Lúc này có thể có ba container `worker` cùng `BRPOP` trên queue. Mỗi phần tử Redis List bị pop bởi **một consumer** tại một thời điểm; nhiều worker có thể xử lý các job khác nhau song song.

Điều **không thay đổi**:

- API vẫn có thể có một container và trả HTTP nhanh.
- Scheduler vẫn nên có **một instance** cho lab này.
- Redis vẫn giữ queue chung ở project, không tạo ba queue riêng chỉ vì scale worker.
- Các worker dùng DNS service `cache` trên `backend_net`, không phụ thuộc IP container.

### Scale không thay thế kiểm soát tài nguyên

Nếu ba worker cùng chạy tác vụ nặng CPU hoặc I/O, Docker host có thể hết tài nguyên. Trong sản phẩm thật, cần đo throughput, queue length, latency, memory, concurrency giới hạn và yêu cầu DB/broker; không “scale tối đa” một cách mù quáng. Thêm worker cũng làm tăng số kết nối tới Redis/database và nguy cơ tranh chấp tài nguyên.

`docker compose up --scale worker=3` chỉ scale service có thể có nhiều replica theo cấu hình hiện hành; **không scale scheduler cùng lúc**. Không khai báo `container_name: worker` khi muốn scale nhiều replica cùng service.

### Vì sao không scale scheduler theo cách giống worker?

Nếu chạy:

```bash
docker compose up -d --scale scheduler=2
```

thì có **hai tiến trình scheduler** độc lập cùng tạo job mỗi 20 giây. Không có coordination, cùng một công việc định kỳ có thể bị enqueue **hai lần** (hoặc nhiều lần nếu scale thêm). Lab **không có leader election, distributed lock hoặc unique schedule ID**, nên tuyệt đối không coi `--scale scheduler=2` là cách tăng độ tin cậy lịch chạy.

Muốn chạy scheduler HA trong sản phẩm thật cần cơ chế chỉ một leader được phát hành từng lịch, khóa có thời hạn hoặc job deduplication có tính nguyên tử, và chính sách failover. Một cơ chế lock Redis đơn giản `SET key value NX EX` có thể giảm trùng trong một số tình huống nhưng **chưa** giải quyết hoàn toàn split-brain, lock expiry, clock skew, retry hoặc exactly-once.

## 8. Kiểm chứng hai chiều bằng cách dừng từng role

Bài thực hành này giúp hiểu các service thực sự độc lập.

### 8.1. Dừng worker, API vẫn nhận job

Trong môi trường lab:

```bash
docker compose stop worker
docker compose ps --all
curl -i -X POST http://127.0.0.1:8086/jobs
```

Khi Redis vẫn healthy, API có thể trả `202` và đưa job mới vào queue. Nhưng vì **không còn worker**, trạng thái job sẽ giữ `queued` cho đến khi có worker quay lại. Scheduler cũng tiếp tục thêm job định kỳ vào queue.

Khởi động worker trở lại:

```bash
docker compose start worker
docker compose logs --tail=100 worker
```

Worker bắt đầu pop và xử lý backlog. Nếu bạn từng scale 3 worker, thao tác stop/start theo tên service áp dụng cho các container trong service đó theo quy tắc CLI; xem `ps --all` để xác nhận trạng thái từng replica.

**Giới hạn:** Queue tồn tại không có nghĩa có một hạn mức vô hạn. Nếu worker dừng quá lâu, backlog tăng, Redis có thể dùng nhiều RAM/disk; hệ thống thật cần theo dõi queue depth, retention, quota và cảnh báo.

### 8.2. Dừng scheduler, job HTTP vẫn được xử lý

```bash
docker compose stop scheduler
curl -i -X POST http://127.0.0.1:8086/jobs
docker compose logs --tail=100 worker
```

Worker tiếp tục lấy job từ API vì nó **không phụ thuộc vào scheduler**. Điều này chứng minh scheduler và worker có trách nhiệm khác nhau: scheduler tạo việc theo lịch, worker thực hiện việc.

Khởi động lại scheduler:

```bash
docker compose start scheduler
```

Khoảng đếm 20 giây trong code bắt đầu lại từ lúc process mới start; không có logic tự bù những lần lịch đã bỏ lỡ trong lúc scheduler tắt.

### 8.3. Dừng API, lịch và worker vẫn có thể hoạt động

```bash
docker compose stop api
docker compose ps --all
docker compose logs --tail=100 scheduler worker
```

Không còn API nhận HTTP nhưng Redis, scheduler và worker vẫn tồn tại. Scheduler tiếp tục enqueue job định kỳ; worker tiếp tục xử lý queue. Khi cần:

```bash
docker compose start api
```

**Với hệ thống thật**, một số job có thể cần dữ liệu/credential từ API, database hoặc service khác; phải cấu hình dependency, retry và access control rõ ràng. Lab cố ý dùng cùng một queue Redis để minh họa ranh giới tiến trình.

## 9. Phân biệt queue bền vững với bảo đảm hoàn thành job

Đây là phần không nên bỏ qua khi áp dụng ví dụ ra môi trường thật.

### 9.1. AOF và named volume giúp gì?

Trong `compose.yaml`:

```yaml
cache:
  image: redis:7-alpine
  command: ["redis-server", "--appendonly", "yes"]
  volumes:
    - redis_data:/data
```

Redis ghi dữ liệu vào vùng lưu trữ do named volume `redis_data` quản lý. Khi `docker compose down` dừng container và `up -d` tạo lại, AOF/volume có thể giúp **khôi phục những job và status còn tồn tại tại thời điểm lưu bền vững**.

Nhưng **AOF và volume không phải backup đầy đủ, cũng không loại bỏ mọi cửa sổ mất dữ liệu**; cần hiểu chính sách fsync và phục hồi. Trong lab, việc dùng `down --volumes` có thể xóa volume Redis, làm mất queue và trạng thái job.

### 9.2. BRPOP có khoảng trống không xác nhận xử lý

```mermaid
sequenceDiagram
    participant R as Redis List
    participant W as Worker
    participant S as Status hash
    R-->>W: BRPOP lấy job và xóa khỏi list
    W->>S: state=running
    Note over W: Worker bắt đầu xử lý 5 giây
    alt Hoàn thành
        W->>S: state=done
    else Crash/SIGKILL
        Note over W,S: Job không còn trong list; state có thể kẹt running
    end
```

Vì `BRPOP` **xóa phần tử khỏi queue tại lúc nhận**, một worker chết trước khi xử lý xong sẽ để lại công việc chưa hoàn tất nhưng queue không còn phần tử để giao cho worker khác. Trong ví dụ, status hash có TTL 24 giờ, nên dấu vết cũng không phải lịch sử vĩnh viễn.

Để có xử lý tin cậy hơn, cân nhắc:

- Broker/framework có **acknowledgment sau xử lý**, retry, dead-letter và recovery.
- Redis Streams với `XREADGROUP`, `XACK`, xử lý pending qua `XAUTOCLAIM` hoặc chiến lược phù hợp.
- Cơ chế **idempotency key** để chạy lại job mà không gửi mail/thu tiền/tạo đơn hai lần.
- **Giới hạn retry và backoff**, timeout, phân loại lỗi tạm thời/vĩnh viễn.
- Bảng trạng thái/job bền vững, quan sát hàng đợi, reconciliation cho job bị kẹt.
- Transactional outbox nếu cần bảo đảm việc cập nhật database nghiệp vụ và phát hành event không bị lệch nhau.

Một queue có khả năng at-least-once thường cho phép **job bị xử lý lại** trong một số tình huống, nên idempotency rất quan trọng. **Không tuyên bố exactly-once chỉ bằng cách thêm Redis, volume hay `depends_on`**.

### 9.3. HTTP 202 không đồng nghĩa xử lý thành công

API trả `202 Accepted` khi Redis nhận job. Người gọi phải dùng job ID để tra trạng thái hoặc nhận callback/webhook được thiết kế riêng. Trong sản phẩm thật, cần có chính sách TTL kết quả, phân quyền truy vấn job ID, rate limit, audit và chống tạo job quá mức.

Trạng thái `failed` của lab chỉ mô tả lỗi worker bắt được; **không tự retry**. Nếu mất Redis khi ghi status, thông tin còn có thể không phản ánh chính xác thực tế. Đừng dùng bản lab như một hệ thống billing/payments hoặc workflow quan trọng khi chưa bổ sung bảo đảm.

## 10. Graceful shutdown của API, worker và scheduler

Ba role có nhu cầu shutdown khác nhau:

| Role | Khi nhận `SIGTERM` nên làm gì? | Điều quan trọng |
|---|---|---|
| **API** | Ngừng nhận kết nối/request mới, hoàn thành request ngắn đang xử lý. | Tránh báo `202` khi enqueue chưa thành công; không giữ HTTP socket trong suốt job nền. |
| **Worker** | Ngừng lấy job mới; hoàn thành hoặc checkpoint/requeue job đang xử lý. | Grace period phải phù hợp với thời gian xử lý hoặc cơ chế ack/retry. |
| **Scheduler** | Ngừng phát job mới; ghi nhận trạng thái scheduler nếu cần. | Tránh enqueue trùng khi restart/failover, rõ định nghĩa lịch. |
| **Redis/broker** | Flush dữ liệu theo cấu hình, dừng theo quy trình của image. | Đừng `kill -9` tùy tiện hoặc xóa volume khi dữ liệu còn cần giữ. |

Trong lab, worker xử lý job 5 giây và có `stop_grace_period: 20s`, nên khi `docker compose stop worker`, nó có cơ hội hoàn thành job hiện tại trước khi thoát. **Không được hiểu grace 20 giây là bảo đảm mọi job, kể cả job vô hạn, đều hoàn tất.**

`api` đăng ký handler `SIGTERM` và gọi `server.shutdown()` từ thread khác để tránh deadlock khi dừng HTTP server. `scheduler` và `worker` dùng signal handler đánh dấu `stopping`. Docker dừng các service phụ thuộc Redis trước Redis theo đồ thị `depends_on` trong những thao tác Compose thông thường, cho chúng cơ hội ghi trạng thái kết thúc.

Nếu một service được khởi chạy qua shell wrapper mà không forward signal, ứng dụng có thể không nhận `SIGTERM`. Lab chạy Python trực tiếp trong `command` và Dockerfile dùng exec form, giúp tín hiệu đến tiến trình ứng dụng. Với nhiều tiến trình con, cân nhắc `init: true` hoặc supervisor có nhiệm vụ forward signal và reap zombie phù hợp.

## 11. Scheduler thật: cron, timezone, bù lịch và tránh chạy trùng

Một vòng lặp kiểu `SCHEDULE_SECONDS=20` minh họa **interval**, không tương đương “chạy lúc 02:00 mỗi ngày”. Lịch thực cần xét:

- **Timezone**: thời điểm 02:00 theo UTC hay múi giờ nghiệp vụ? Thời gian tiết kiệm ánh sáng ban ngày (DST) có thể khiến một mốc địa phương lặp lại hoặc không tồn tại.
- **Missed runs**: nếu scheduler tắt trong 3 giờ, có tạo bù ba tác vụ không? Có cần gộp thành một tác vụ tổng hợp?
- **Overlapping jobs**: nếu job cũ chưa xong, lần lịch tiếp theo được chạy đồng thời, bỏ qua hay xếp hàng?
- **Deduplication**: nhiều scheduler/replica có thể phát cùng một mốc lịch; cần khóa/unique job key.
- **Clock vs monotonic**: `time.monotonic()` ổn cho đo khoảng cách trong process; cron theo lịch thực cần đồng hồ thời gian và timezone có kiểm soát.
- **Ownership**: ai chịu trách nhiệm lịch chạy — container scheduler, CI, hệ thống orchestration hay dịch vụ lịch dùng chung?
- **Audit/monitoring**: phải biết lịch nào chạy, job nào được phát, xử lý thành công hay bỏ lỡ.

Một số phương án thực tế:

| Nhu cầu | Cách tổ chức phù hợp |
|---|---|
| Dev/test đơn giản, chỉ cần thấy một job định kỳ | Một `scheduler` container như lab, giữ replica bằng 1. |
| Ứng dụng có task queue framework | Dùng scheduler tích hợp (ví dụ Celery Beat) với chiến lược chỉ một scheduler hoạt động. |
| Hạ tầng có Kubernetes | CronJob hoặc controller chuyên dụng theo chính sách concurrency/success history. |
| Lịch doanh nghiệp chính xác, nhiều môi trường | Managed scheduler, hệ thống lịch tập trung có dedupe/audit và kiểm soát quyền. |
| Nhiều scheduler HA | Leader election/lease hoặc distributed lock có fencing phù hợp, unique schedule IDs và idempotent jobs. |

Compose **không cung cấp trực tiếp một bộ điều phối cron HA hoàn chỉnh** chỉ bằng việc khai báo service `scheduler`. Nếu một container tắt, nó không có tiến trình chạy lịch để bù lần bỏ lỡ trừ khi ứng dụng thực thi logic đó.

## 12. Network, secrets và quyền truy cập theo từng tầng

### 12.1. Network phân tách phạm vi kết nối

Stack lab có:

```yaml
networks:
  frontend_net:
  backend_net:
```

- `api` nằm trên cả hai network để sau này có thể kết nối reverse proxy/frontend cùng `frontend_net` và truy cập Redis qua `backend_net`.
- `worker`, `scheduler` và `cache` chỉ nằm trên `backend_net`.
- Không cần publish cổng host cho worker/scheduler/Redis. Các role gọi Redis bằng **`cache:6379`**.

**Lưu ý:** Trong bản lab hiện tại, chưa có service frontend/reverse proxy riêng; `frontend_net` là chỗ mở rộng kiến trúc. Việc tách network giúp giảm kết nối trực tiếp không cần thiết nhưng **không thay thế authentication, TLS, firewall hoặc secrets**.

### 12.2. Redis không password chỉ phù hợp môi trường lab cô lập

Redis trong ví dụ không cấu hình ACL/password. Nó **không publish host port**, nhưng các container cùng backend network vẫn có đường kết nối tới Redis. Trong sản phẩm thật cần xác thực/authorization, credential an toàn và bảo vệ kết nối theo môi trường; không đưa `redis://cache:6379/0` không xác thực vào production.

Nếu dùng `secrets:` của Compose:

- Chỉ cấp secret cho role thật sự cần.
- Không đặt password/token trực tiếp vào log hoặc payload job.
- Tránh truyền secret qua environment nếu hệ thống có cách cấp qua file/secret store an toàn hơn.
- Bảo vệ file nguồn trên host nếu secret là file-backed; không mặc định Compose local mã hóa file đó.
- Không đưa secret vào Dockerfile, Git hoặc image build layer.

### 12.3. Job payload cũng có thể là dữ liệu nhạy cảm

Dù queue nội bộ, nội dung job có thể chứa email, ID khách hàng, địa chỉ hoặc dữ liệu nhạy cảm. Ví dụ lab chỉ lưu `id` và `source`; không đẩy dữ liệu người dùng thực lên Redis. Với job thật, cân nhắc gửi **tham chiếu tài nguyên** thay vì payload chứa secret, giới hạn retention và kiểm soát ai có quyền đọc status qua HTTP.

## 13. Dùng profiles và build image chung khi phát triển

Có lúc chỉ cần API + worker, không cần scheduler. Có thể khai báo:

```yaml
services:
  scheduler:
    # Giữ các trường còn lại của scheduler từ file lab.
    profiles: ["periodic"]
```

Đoạn này là **thay đổi cục bộ minh họa**, không phải service hoàn chỉnh. Khi có profile:

```bash
# Mặc định không chọn scheduler khi khởi chạy project sạch.
docker compose up -d

# Chọn cả scheduler cho vòng thử tác vụ định kỳ.
docker compose --profile periodic up -d
```

**Không nhầm profile với dừng container cũ:** nếu scheduler đã chạy từ trước, việc gọi `up -d` không có profile không đảm bảo tự dừng/xóa scheduler; kiểm tra `ps --all` và dừng/xóa service có chủ đích.

Khi build/release thật, thường sử dụng **một image ứng dụng** với cùng version/digest và ba command khác nhau. Điều này giúp API và worker dùng cùng contract/job schema; nhưng khi cần nâng phiên bản, phải đảm bảo **job producer và consumer tương thích ngược** trong giai đoạn rolling update. Tránh đổi định dạng payload khiến job cũ đang nằm trong queue không được worker mới xử lý.

## 14. Kiểm thử tích hợp và CI cho stack nhiều tầng

Một bài test có giá trị không chỉ gọi `/health` rồi kết luận hệ thống đúng. Nó cần kiểm tra **luồng đầu cuối**:

1. Dựng Redis, API, worker, scheduler với project name riêng.
2. Đợi healthcheck của Redis/API; xác minh worker đã start.
3. Gửi `POST /jobs` và lấy job ID.
4. Poll `GET /jobs/<id>` với **timeout hữu hạn** tới khi `state=done`; báo lỗi nếu `failed` hoặc hết hạn.
5. Kiểm tra log hoặc metric xác nhận worker xử lý, không chỉ API enqueue.
6. Kiểm tra một job `source=periodic` được scheduler tạo khi lịch đến, nếu đó là phần cần test.
7. Thu thập `ps --all` và `logs` khi thất bại; cleanup dù test fail.

Ví dụ các lệnh mở đầu:

```bash
docker compose -p ci-jobs-lab config --quiet
docker compose -p ci-jobs-lab up --build -d
docker compose -p ci-jobs-lab ps --all
curl -i -X POST http://127.0.0.1:8086/jobs
```

Đây là **khung**, chưa phải pipeline tự động đầy đủ vì ID cần được lấy từ JSON và dùng trong vòng polling có timeout. Với CI thực, dùng script/test framework đọc JSON, so sánh trạng thái `done` và trả exit code khác 0 khi test thất bại. Không dùng `sleep 60` cố định như cách thay cho readiness hoặc xử lý race startup.

Compose CLI có hỗ trợ `docker compose up --wait` có thể chờ các service **running/healthy** theo healthcheck. Tuy nhiên, worker và scheduler trong lab **không có healthcheck riêng**, nên `running` không khẳng định job đã xử lý thành công. Chỉ bài test enqueue → done mới kiểm tra được chuỗi thực tế.

### CI song song và port host

Nếu hai CI job cùng một Docker Engine đều publish `127.0.0.1:8086`, chúng có thể **tranh chấp cùng cổng host** dù `-p` khác nhau. Có thể cấp `API_PORT` riêng cho mỗi job, để Compose tự chọn host port rồi truy vấn qua `docker compose port`, hoặc chạy test trong container cùng network mà không publish host port.

Tên project riêng cũng giúp mỗi job có network và named volume tách biệt. Với CI có dữ liệu thử nghiệm hoàn toàn độc lập, quy trình cleanup nên quyết định rõ có xóa volume của **đúng project test** hay giữ làm bằng chứng điều tra. Không chạy `down --volumes` trên project production hoặc môi trường có dữ liệu cần giữ.

### Cleanup khi test lỗi

`docker compose down` ở cuối một chuỗi shell **không được bảo đảm sẽ chạy** nếu runner dừng ngay lúc test trả lỗi. Hãy dùng cơ chế `finally`, `after_script` hoặc teardown bảo đảm chạy của công cụ CI. Đồng thời, lưu log có kiểm soát để tránh làm lộ credentials hoặc dữ liệu nhạy cảm.

## 15. Chẩn đoán sự cố theo triệu chứng

| Triệu chứng | Nguyên nhân cần xem xét | Cách kiểm tra |
|---|---|---|
| `POST /jobs` trả 503 | API không kết nối được Redis, Redis unavailable hoặc network lỗi. | `logs api cache`, `ps`, `/health`, network backend. |
| API trả 202 nhưng job luôn `queued` | Worker dừng, không kết nối queue hoặc backlog lớn. | `ps --all`, `logs worker`, số worker, queue length. |
| Job giữ `running` rất lâu | Worker có thể crash sau `BRPOP`, lỗi ghi status hoặc job bị kẹt. | `logs worker`, Redis status/queue; cân nhắc recovery/ack. |
| Không có job `source=periodic` | Scheduler chưa start, bị stop hoặc chưa qua chu kỳ 20 giây. | `logs scheduler`, `ps --all`, `SCHEDULE_SECONDS`. |
| Job định kỳ bị lặp nhiều lần | Có nhiều scheduler replica hay nhiều project cùng dùng một Redis chung. | Xem số process scheduler và cấu hình broker/lock. |
| Scale worker gây lỗi xung đột tên container | Dùng `container_name` cố định hoặc một tài nguyên độc quyền. | Bỏ container_name; thiết kế worker stateless và externalized state. |
| Worker bị kill khi job đang chạy | Grace period không đủ, process chưa nhận SIGTERM hoặc job quá lâu. | `stop_grace_period`, log signal, job timeout/ACK. |
| Redis healthy nhưng API không làm việc | Sai `REDIS_URL`, credential, role, network hoặc code lỗi. | `logs api`, env không nhạy cảm, DNS service; healthcheck không bao phủ mọi chức năng. |
| Redis mất queue sau recreate | Volume sai, `down --volumes`, AOF chưa ghi hoặc thay project. | Kiểm tra `redis_data`, project name, logs/volume và backup. |
| HTTP port không truy cập từ laptop | Docker Engine ở xa, chỉ bind loopback host hoặc sai `API_PORT`. | `docker context show`, `docker compose port api 8000`, host đang publish. |
| API xử lý job ngay trong handler làm request chậm | Chưa tách background worker thật sự. | Profile thời gian request, xem luồng enqueue và worker logs. |
| Worker xử lý lại job gây hiệu ứng kép | Queue/retry không có idempotency. | Thiết kế job ID/unique key, transaction và kiểm tra kết quả trước side effect. |

Các lệnh chẩn đoán cơ bản:

```bash
docker compose config --quiet
docker compose ps --all
docker compose logs --timestamps --tail=100 api
docker compose logs --timestamps --tail=100 worker
docker compose logs --timestamps --tail=100 scheduler
docker compose logs --timestamps --tail=100 cache

docker compose exec cache redis-cli LLEN queue:jobs
docker compose exec cache redis-cli INFO persistence
docker compose port api 8000
docker context show
```

`LLEN queue:jobs` cho biết **số job chưa bị pop khỏi list**, không phải tổng số job đang chạy, đã xong hoặc thất bại. Trong lab, trạng thái mỗi job còn nằm ở hash `job:<id>` trong Redis. Không in toàn bộ Redis key hoặc payload của môi trường thật ra log/issue công khai.

Nếu container `api`/`cache` chưa chạy, `docker compose exec` không thể thực thi; cần xử lý lỗi `up --build -d`, image, healthcheck, network hoặc volume trước. Nếu Compose cấu hình đúng nhưng app lỗi, đọc traceback/log ứng dụng; không sửa bằng cách xóa queue hay volume ngay.

## 16. Checklist thiết kế worker/scheduler cho ứng dụng thực tế

| Câu hỏi | Lựa chọn cần thiết |
|---|---|
| HTTP cần phản hồi trong bao lâu? | Enqueue nhanh, `202 Accepted` và job ID; tránh giữ request cho công việc dài. |
| Job có thể bị xử lý trùng không? | Idempotency key, unique constraint, transactional side effect hoặc hợp đồng xử lý rõ. |
| Worker chết giữa job thì sao? | ACK/requeue/pending claim, retry và dead-letter phù hợp queue đã chọn. |
| Worker xử lý song song bao nhiêu job? | Concurrency có giới hạn, đo CPU/RAM/I/O và broker/database capacity. |
| Scheduler có thể có nhiều instance không? | Cần leader/lock, dedupe theo lịch và xử lý failover. |
| Khi bỏ lỡ một mốc lịch thì sao? | Xác định catch-up, skip, coalesce và lịch dựa trên timezone. |
| Payload có chứa dữ liệu nhạy cảm không? | Quyền đọc broker, TTL, mã hóa nơi thích hợp, secret store và audit. |
| Queue cần bền vững đến mức nào? | Volume, cấu hình persistence, backup/restore và ack semantics. |
| Khi tắt worker thì job đang chạy thế nào? | SIGTERM handling, drain, timeout, checkpoint/ack hoặc retry. |
| Deploy API/worker lệch phiên bản có ổn không? | Payload schema version, backward compatibility và rollout theo bước. |
| Làm sao biết hệ thống backlog? | Queue depth, oldest-job age, throughput, success/failure, stuck jobs và alert. |
| CI xác nhận điều gì? | Test enqueue → worker done, scheduler create job, timeout và cleanup đúng project. |

**Nguyên tắc:** Scale worker, tăng restart policy hoặc thêm healthcheck không tự tạo ra hệ thống hàng đợi có bảo đảm. Độ tin cậy nằm ở **giao thức lấy job–ack–retry–idempotency**, nơi lưu dữ liệu và quy trình khôi phục đã kiểm chứng.

## 17. Bài thực hành và câu hỏi tự kiểm tra

**Bài 1 — Tách vai trò.** Vì sao không nên chạy việc mất 40 giây trực tiếp trong HTTP handler? Phân biệt trách nhiệm của `api`, `worker` và `scheduler` trong lab.

**Bài 2 — Đọc Compose.** Service nào publish cổng host? Những service nào **không** cần publish port nhưng vẫn truy cập Redis được? Vai trò của `backend_net` và `frontend_net` là gì?

**Bài 3 — Theo dõi một HTTP job.** Gửi `POST /jobs`, ghi lại ID, dùng `GET /jobs/<id>` và xem log worker. Lúc nào API trả `202`? Lúc nào job chuyển sang `done`?

**Bài 4 — Job định kỳ.** Vì sao scheduler log `source=periodic` dù không có client gọi HTTP? Vì sao worker vẫn là thành phần xử lý công việc thực tế?

**Bài 5 — Dừng worker.** Dùng `docker compose stop worker` rồi gửi hai job HTTP. Trạng thái nào sẽ xuất hiện khi không còn worker? Khi `start worker` lại thì điều gì xảy ra?

**Bài 6 — Dừng scheduler.** Dừng riêng scheduler nhưng giữ API và worker. Tại sao job HTTP vẫn có thể được xử lý? Những lần lịch bị lỡ có tự tạo bù không?

**Bài 7 — Scale worker.** Dùng `--scale worker=3` và gửi nhiều job. Điều gì thay đổi về concurrency? Vì sao không đặt một `container_name` cố định cho worker?

**Bài 8 — Scale scheduler.** Dự đoán điều xảy ra nếu dùng `--scale scheduler=2`. Nêu ít nhất ba cơ chế cần có để chống phát hành tác vụ định kỳ trùng trong production.

**Bài 9 — Rủi ro BRPOP.** Khi Redis đã pop job nhưng worker bị `SIGKILL` trước khi hoàn thành, job có còn trong list không? AOF/named volume có tự đưa nó quay lại queue không? Hướng nâng cấp là gì?

**Bài 10 — Idempotency.** Một job gửi email hoặc cập nhật giao dịch có thể bị chạy hai lần trong hệ thống retry. Vì sao job ID, unique constraint và ghi nhận side effect là cần thiết?

**Bài 11 — Graceful shutdown.** Trong lab worker ngủ 5 giây để xử lý, `stop_grace_period` là 20 giây. Giải thích vì sao stop thường có thể hoàn tất job đang chạy, và điều gì xảy ra nếu tác vụ thật kéo dài 3 phút.

**Bài 12 — Healthcheck và dependency.** Redis healthy có bảo đảm mọi job được xử lý đúng không? Tại sao `depends_on: service_healthy` không thay thế retry/reconnect của worker sau startup?

**Bài 13 — Scheduler theo lịch thật.** Nếu cần chạy lúc 02:00 mỗi ngày theo múi giờ nghiệp vụ, tại sao vòng lặp `time.monotonic() + 20` không đủ? Cần quyết định gì về timezone, DST, missed run và overlap?

**Bài 14 — Dữ liệu bền vững.** Khi có job đang queued, chạy `docker compose down` rồi `up -d`. Redis AOF và named volume giúp điều gì? Vì sao một job đã bị BRPOP nhưng chưa xử lý xong vẫn có thể mất?

**Bài 15 — Bảo mật.** Một team muốn đưa API token và toàn bộ payload khách hàng vào queue dưới dạng JSON và cho mọi container nối vào broker. Hãy nhận diện rủi ro và cách phân quyền, giảm payload nhạy cảm, bảo vệ secrets.

**Bài 16 — CI tích hợp.** Hãy thiết kế một test gửi job từ API rồi poll trạng thái tới `done` với timeout. CI phải báo lỗi và thu log thế nào nếu worker không xử lý? Cần cleanup ra sao khi nhiều job chạy song song?

### Dọn lab

Trong đúng thư mục `tiered-jobs-lab` và đúng Docker context:

```bash
docker compose down
```

Lệnh `down` mặc định dừng/xóa container và network do Compose quản lý nhưng **giữ named volume `redis_data`**. Khi khởi động lại, Redis có thể khôi phục dữ liệu theo AOF và trạng thái của volume. **Không dùng `down --volumes` chỉ để chữa lỗi queue/worker** vì có thể xóa dữ liệu thử nghiệm còn cần thiết.

Khi không còn dùng lab và chắc chắn dữ liệu Redis không cần nữa, việc xóa volume phải được quyết định có chủ đích, đúng project và sau khi xem xét backup/log phục hồi.

## 18. Ghi nhớ

- **API nhận và enqueue; worker xử lý; scheduler tạo job theo lịch.** Ba role nên là các service/process riêng trong Compose, không để HTTP handler chịu công việc nặng.
- **Scale worker độc lập**, không tự scale scheduler thiếu coordination. Một scheduler duy nhất của lab không thay thế leader election, idempotency hoặc cron chuyên dụng.
- **Redis List + BRPOP chỉ là demo đơn giản**: AOF/volume giúp lưu dữ liệu còn trong Redis nhưng không bảo vệ job đã pop mà chưa ack. Job quan trọng cần ACK/retry/recovery phù hợp.
- **Network, healthcheck, depends_on, stop_grace_period và secrets có trách nhiệm khác nhau**. Không publish port không cần thiết, không đưa credential vào payload, và xử lý SIGTERM/graceful drain rõ ràng.
- **Kiểm thử toàn bộ đường đi**: HTTP 202 → queue → worker → trạng thái done; theo dõi backlog, failure, duplicate schedule và cleanup đúng project trong CI.
