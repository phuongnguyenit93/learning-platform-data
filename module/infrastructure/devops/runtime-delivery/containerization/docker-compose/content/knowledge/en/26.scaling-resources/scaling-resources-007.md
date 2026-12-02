# Phân biệt cấu hình resource của service với phần deploy được hỗ trợ

Trong chương **Quy mô và tài nguyên** của module **DEVOPS_DOCKER_COMPOSE**, chúng ta đã biết dùng Compose để dựng stack có nhiều container, network, volume, biến môi trường và healthcheck. Khi stack được sử dụng đồng thời bởi nhiều lập trình viên hoặc chạy trên CI runner, một câu hỏi mới xuất hiện: **mỗi service được phép sử dụng bao nhiêu CPU, RAM, tiến trình và tài nguyên hệ thống?**

Nếu không kiểm soát, một worker xử lý dữ liệu lớn có thể chiếm CPU làm API phản hồi chậm; một tiến trình dùng quá nhiều RAM có thể bị OOM kill; hoặc khi `--scale worker=3`, tổng lượng tài nguyên yêu cầu tăng theo số container. Docker Compose cung cấp các trường **ở cấp service** như `cpus`, `mem_limit`, `mem_reservation`, `pids_limit`, đồng thời định nghĩa **`deploy.resources`** trong Compose Deploy Specification. Hai cách biểu đạt có liên quan, nhưng **không được đồng nhất mọi hành vi hỗ trợ giữa Docker Compose chạy cục bộ và một nền tảng điều phối cluster**.

Mục tiêu của bài:

- Đọc đúng **giới hạn cứng (limits)** và **mức dự phòng/đề nghị tài nguyên (reservations)**.
- Phân biệt khóa tài nguyên **trực tiếp của service** với `deploy.resources.limits` và `deploy.resources.reservations`.
- Biết trường nào cần **kiểm chứng trên đúng Compose CLI, Docker Engine và môi trường chạy**.
- Tránh hai quan niệm sai: “mọi thứ trong `deploy` luôn bị bỏ qua bởi `docker compose up`” và “có khai báo `deploy` là hệ thống tự có scheduler, HA, quota cluster”.
- Thực hành cùng một stack Python API + Redis + worker bằng hai file override khác nhau, đọc cấu hình hiệu lực, `docker inspect`, `docker stats` và thử scale worker.
- Suy luận về OOM, CPU throttling, tổng tài nguyên khi scale, dữ liệu bền vững và quy trình CI.

## 1. Resource constraint giải quyết những vấn đề gì?

**Resource** ở đây là tài nguyên hệ thống mà container tiêu thụ hoặc được cho phép sử dụng:

| Tài nguyên | Ví dụ giới hạn/điều khiển | Vì sao cần quan tâm? |
|---|---|---|
| CPU | `cpus`, CPU quota, CPU shares, `cpuset` | Tránh một service dùng quá nhiều thời gian CPU, nhưng không tạo CPU vật lý riêng. |
| RAM | `mem_limit` hoặc `deploy.resources.limits.memory` | Giảm nguy cơ một container sử dụng RAM vượt mức dự kiến; vượt limit có thể bị OOM. |
| Memory reservation | `mem_reservation` hoặc `deploy.resources.reservations.memory` | Tín hiệu về nhu cầu/mức ưu tiên tài nguyên; không giống memory hard limit. |
| Số tiến trình | `pids_limit` hoặc giới hạn PID mà nền tảng hỗ trợ | Giảm nguy cơ process fork quá nhiều. |
| File descriptor | `ulimits.nofile` | Giới hạn số tài nguyên như socket/file mà process có thể mở, theo giới hạn hệ điều hành. |
| Shared memory | `shm_size` | Điều chỉnh vùng `/dev/shm` trong container, thường cần cho một số ứng dụng cụ thể. |
| Device/GPU | `deploy.resources.reservations.devices`, cấu hình thiết bị phù hợp | Chỉ có tác dụng khi host/runtime/driver có thiết bị và Compose hỗ trợ request. |

**Không có một giá trị “tốt nhất” cho mọi ứng dụng.** Một HTTP API chủ yếu chờ I/O, một worker mã hóa video, Redis và PostgreSQL có các đặc tính khác nhau. Các giá trị trong bài là **mức thử nghiệm để quan sát cơ chế**, không phải sizing production.

### Mô hình suy luận

```mermaid
flowchart TB
    Y["compose.yaml + resource override"] --> C["Docker Compose CLI"]
    C --> V["Kiểm tra / chuẩn hóa model"]
    V --> E["Gửi cấu hình được hỗ trợ tới runtime/backend"]
    E --> D["Docker Engine / cgroup trên host"]
    E --> O["Nền tảng điều phối, nếu triển khai nơi khác"]
    D --> I["docker inspect: cấu hình container thực tế"]
    D --> S["docker stats: mức sử dụng tại thời điểm đo"]
    O --> P["Scheduler / policy phụ thuộc platform"]
    I --> Q["Đối chiếu cấu hình mong muốn và giới hạn có hiệu lực"]
    S --> Q
```

**`docker compose config` chỉ cho biết Compose hiểu cấu hình như thế nào.** Nó không tự chứng minh kernel/cgroup đã áp dụng limit hoặc nền tảng đã đặt chỗ RAM/CPU. Cần kiểm tra container thật và đặc tính của môi trường chạy.

## 2. Các trường tài nguyên ở cấp service

Những trường dưới đây nằm **ngay dưới service**, cùng cấp với `image`, `ports`, `volumes` hoặc `healthcheck`:

```yaml
services:
  api:
    image: python:3.12-alpine
    cpus: 0.50
    mem_limit: 192m
    mem_reservation: 96m
    pids_limit: 80
```

Ý nghĩa:

- **`cpus: 0.50`:** giới hạn khả năng sử dụng CPU tương đương khoảng **nửa năng lực của một CPU logic**, được áp dụng bằng cơ chế CPU quota/runtime phù hợp. Không có nghĩa container sở hữu độc quyền 50% số core trên host.
- **`mem_limit: 192m`:** thiết lập hard memory limit mà container có thể bị giới hạn bởi cgroup/runtime. Nếu ứng dụng dùng quá mức và không giải phóng được, nó có thể bị OOM kill; không phải Compose tự điều chỉnh code để giảm dùng RAM.
- **`mem_reservation: 96m`:** giới hạn mềm/tín hiệu mức memory mong muốn; **không phải** lời hứa chắc chắn giữ sẵn 96 MiB RAM cho service trên mọi backend.
- **`pids_limit: 80`:** giới hạn số task/process theo cách runtime hỗ trợ; có thể giúp giảm sự cố fork quá mức nhưng cũng có thể làm ứng dụng không spawn được child nếu đặt quá thấp.

Trên Compose specification, `cpus` là số thập phân dương, `mem_limit`/`mem_reservation` là giá trị có đơn vị; cách chuyển đơn vị sang byte và cách thực thi chịu ảnh hưởng runtime. Không dùng một câu đoán rằng `192m` phải hiện đúng một số byte trên mọi output mà không xem kết quả thực tế.

### CPU shares, quota, period và affinity có khác nhau

Một vài trường cấp service liên quan CPU khác:

```yaml
services:
  worker:
    image: python:3.12-alpine
    cpu_shares: 512
    cpu_period: 100000
    cpu_quota: 50000
    cpuset: "0-1"
```

Đây là **đoạn minh họa**, không sử dụng đồng thời với mọi tùy chọn trong lab phía dưới:

- `cpu_shares` thể hiện **trọng số tương đối khi có cạnh tranh CPU** trên backend thích hợp; nó **không phải hard cap 50% CPU** chỉ vì đặt 512.
- `cpu_period` và `cpu_quota` điều khiển quota CPU theo chu kỳ; ví dụ trên tương ứng **50.000/100.000 = 0,5 CPU** khi cơ chế quota được áp dụng.
- `cpuset` giới hạn **những CPU logic được phép chạy**, không tự đặt quota tiêu thụ. `"0-1"` chỉ hợp lệ nếu host/backend có CPU tương ứng.
- `cpus` là biểu đạt trực tiếp, dễ đọc hơn khi chỉ cần giới hạn số CPU tương đương.

**Không đặt `cpus` và `cpu_quota`/`cpu_period` thành hai chính sách khác nhau mà không biết cách runtime phối hợp chúng.** Khi cần mức cap đơn giản, chọn `cpus`; khi cần kiểm soát chuyên sâu, đọc hỗ trợ của Docker Engine/cgroup ở đúng host.

### Các giới hạn khác không nhất thiết nằm trong deploy.resources

```yaml
services:
  worker:
    image: python:3.12-alpine
    ulimits:
      nofile:
        soft: 1024
        hard: 2048
    shm_size: 64m
```

`ulimits` và `shm_size` là cấu hình runtime của service, nhưng không nên mặc định có “đối ứng cùng tên” trong `deploy.resources`. `shm_size` điều khiển vùng shared memory, không tăng trực tiếp `mem_limit`; `ulimits.nofile` không phải giới hạn RAM.

## 3. deploy.resources có cấu trúc khác và mức hỗ trợ phụ thuộc nền tảng

Compose Deploy Specification định nghĩa cấu trúc `deploy`, trong đó có:

```yaml
services:
  api:
    image: python:3.12-alpine
    deploy:
      resources:
        limits:
          cpus: "0.50"
          memory: 192M
          pids: 80
        reservations:
          cpus: "0.20"
          memory: 96M
```

Ở đây:

- `deploy.resources.limits` mô tả **mức tối đa** nếu backend hỗ trợ áp đặt: CPU, memory, PID.
- `deploy.resources.reservations` mô tả **nguồn lực cần được dự trù/đề nghị** với scheduler/backend hỗ trợ; không phải hard cap.
- `deploy.resources.reservations.devices` có thể dùng để yêu cầu thiết bị như GPU trong ngữ cảnh phù hợp; không có GPU/driver tương thích thì không tự sinh ra thiết bị.
- Các khóa `deploy.replicas`, `placement`, `update_config`, `rollback_config` hoặc `mode` nằm trong **cùng phần deploy** nhưng **không phải giới hạn CPU/RAM**. Khả năng áp dụng của chúng rất khác nhau giữa môi trường cục bộ và orchestrator.

### Hai điều phải đúng cùng lúc

**Điều 1 — Không đúng nếu nói “docker compose up luôn bỏ qua mọi deploy resources”.** Các phiên bản Docker Compose V2 hiện đại có thể chuyển **một phần `deploy.resources`** sang cấu hình container trên Docker Engine, bao gồm một số limits. Do đó, cần kiểm tra phiên bản, backend và trạng thái thực tế thay vì đưa ra quy tắc tuyệt đối.

**Điều 2 — Không đúng nếu nói “đã khai báo deploy thì mọi khả năng deploy đều có hiệu lực khi docker compose up”.** `docker compose up` thường quản lý các container trên **một Docker Engine/context**, không trở thành scheduler nhiều node kiểu Swarm hoặc Kubernetes chỉ vì YAML có `deploy.placement`. Một số policy chỉ có ý nghĩa trên nền tảng triển khai có hỗ trợ.

### Bảng đối chiếu các khái niệm

| Mục tiêu | Cấu hình cấp service | Cấu hình ở `deploy` | Điều phải xác minh |
|---|---|---|---|
| CPU hard cap | `cpus: 0.50` | `resources.limits.cpus: "0.50"` | Runtime có áp quota/NanoCpus không? |
| Memory hard cap | `mem_limit: 192m` | `resources.limits.memory: 192M` | `HostConfig.Memory`/cgroup hiện ra bao nhiêu? |
| Memory reservation | `mem_reservation: 96m` | `resources.reservations.memory: 96M` | Có được backend áp dụng không? Không suy ra RAM được dành riêng. |
| PID cap | `pids_limit: 80` | `resources.limits.pids: 80` | Runtime/cgroup có áp limit không? |
| CPU reservation | Không đồng nhất với `cpu_shares` | `resources.reservations.cpus: "0.20"` | Có scheduler/điều phối CPU reservation thực sự không? |
| Mở file/socket | `ulimits.nofile` | Không thay thế trực tiếp bằng resource limit cùng tên | Process và runtime thực thi giá trị nào? |
| Tăng bản sao | `--scale worker=3` là thao tác CLI | `deploy.replicas` được platform hỗ trợ | Số container thực tế, port collision, tổng tài nguyên. |
| Phân bố node | Không có scheduler nhiều node trong một local Docker Engine | `deploy.placement`, `mode` | Có cluster scheduler hỗ trợ hay không? |

**CPU shares không phải CPU reservation.** CPU shares chỉ là trọng số chia sẻ tương đối trong điều kiện cạnh tranh, còn `reservations.cpus` thuộc ngữ nghĩa khai báo nhu cầu scheduler ở những nền tảng có hỗ trợ.

## 4. Quy tắc nhất quán khi khai báo cả hai cách

Compose Specification yêu cầu những trường cấp service và các trường tương ứng trong `deploy.resources`, khi cùng hiện diện, **phải nhất quán** ở những nơi có quan hệ như:

- `cpus` và `deploy.resources.limits.cpus`.
- `mem_limit` và `deploy.resources.limits.memory`.
- `mem_reservation` và `deploy.resources.reservations.memory`.
- `pids_limit` và `deploy.resources.limits.pids` khi implementation áp dụng ràng buộc tương ứng.

**Ví dụ cấu hình nên tránh:**

```yaml
services:
  api:
    image: python:3.12-alpine
    cpus: 0.50
    mem_limit: 192m
    deploy:
      resources:
        limits:
          cpus: "2.0"
          memory: 1G
```

Một service không thể đồng thời yêu cầu hard limit CPU 0,5 và 2,0 theo hai cách diễn đạt mà mong runtime tự đoán giá trị nào đúng. Một số CLI có thể từ chối cấu hình không nhất quán; trên nền tảng khác có thể có quy tắc ưu tiên riêng, dẫn tới khó vận hành.

**Phương án dễ kiểm soát khi học:** dùng **hai override thay thế**, không merge chúng đồng thời. `compose.service-limits.yaml` thể hiện cách đặt tài nguyên cấp service; `compose.deploy-limits.yaml` thể hiện cách đặt qua deploy. Chạy từng cặp cùng file base và so kết quả thực tế.

Nếu project thật cần khai báo cả hai do nhiều backend sử dụng chung mô hình, hãy giữ giá trị tương thích, xác minh các unit/parser và có test cấu hình trên từng môi trường mục tiêu.

## 5. Lab hoàn chỉnh: cùng một stack, hai cách khai báo resources

Ta sẽ tạo một thư mục:

```text
resource-lab/
├── compose.yaml
├── compose.service-limits.yaml
├── compose.deploy-limits.yaml
└── app/
    ├── server.py
    └── worker.py
```

Ba service:

- **`api`**: Python HTTP server có `/health`, `/busy` và kiểm tra Redis; bind port chỉ trên loopback Docker host.
- **`cache`**: Redis có healthcheck và AOF trên named volume `redis_data`.
- **`worker`**: Python process chạy nền, định kỳ gửi `PING` tới Redis; đặt trong profile `workers` và có thể scale 1→3 container để quan sát tổng resource.

Các image đã chứa công cụ cần thiết; **không cần Dockerfile và không cài thêm package trên host**. Mã Python được mount **read-only** vào container, đủ dùng trong lab phát triển. Một production image nên build mã vào image có version, quét bảo mật và quản lý quyền phù hợp.

### 5.1. Viết app/server.py

```python
import json
import os
import signal
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse


HOST = os.environ.get("REDIS_HOST", "cache")
REDIS_PORT = int(os.environ.get("REDIS_PORT", "6379"))
PORT = int(os.environ.get("PORT", "8000"))


def redis_ping():
    with socket.create_connection((HOST, REDIS_PORT), timeout=2) as conn:
        conn.settimeout(2)
        # Redis RESP: *1 CRLF $4 CRLF PING CRLF
        conn.sendall(b"*1\r\n$4\r\nPING\r\n")
        return conn.recv(64).startswith(b"+PONG")


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        route = urlparse(self.path)
        if route.path == "/health":
            try:
                ok = redis_ping()
            except OSError:
                ok = False
            self.send_json(200 if ok else 503, {"redis": ok})
            return

        if route.path == "/busy":
            # Giới hạn cố định 1-3 giây để không tạo benchmark phá host.
            query = parse_qs(route.query)
            try:
                seconds = float(query.get("seconds", ["2"])[0])
            except ValueError:
                seconds = 2
            seconds = min(3.0, max(1.0, seconds))
            deadline = time.monotonic() + seconds
            value = 0
            while time.monotonic() < deadline:
                value = (value * 1664525 + 1013904223) & 0xFFFFFFFF
            self.send_json(200, {"busy_seconds": seconds, "result": value})
            return

        if route.path == "/":
            self.send_json(200, {"service": "api", "status": "ok"})
            return

        self.send_json(404, {"error": "not_found"})


def main():
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)

    def stop(signum, frame):
        print(f"[api] received signal {signum}", flush=True)
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    print(f"[api] listening on port {PORT}", flush=True)
    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.server_close()
        print("[api] stopped", flush=True)


if __name__ == "__main__":
    main()
```

Ý nghĩa:

- `GET /health` dùng một Redis `PING` qua TCP từ trong container, xác nhận đường kết nối tới service `cache`.
- `GET /busy?seconds=2` tạo một khoảng hoạt động CPU ngắn, giới hạn tối đa khoảng ba giây để quan sát `docker stats`. Nó **không** phân bổ bộ nhớ lớn và **không phải công cụ benchmark năng lực host**.
- HTTP server nhận `SIGTERM` để dừng tương đối an toàn; graceful shutdown thật còn cần xử lý request đang chạy, proxy, timeout và lưu dữ liệu.
- Lab dùng thư viện chuẩn Python, không cần cài Redis Python client.
- Endpoint `/busy` **chỉ nên dùng trên host lab cô lập**; đừng đưa vào API production vì có thể bị lạm dụng để tiêu tốn CPU.

### 5.2. Viết app/worker.py

```python
import os
import signal
import socket
import time


HOST = os.environ.get("REDIS_HOST", "cache")
REDIS_PORT = int(os.environ.get("REDIS_PORT", "6379"))
INSTANCE = socket.gethostname()
stopping = False


def stop(signum, frame):
    global stopping
    stopping = True
    print(f"[worker {INSTANCE}] signal={signum}", flush=True)


def ping():
    with socket.create_connection((HOST, REDIS_PORT), timeout=2) as conn:
        conn.settimeout(2)
        conn.sendall(b"*1\r\n$4\r\nPING\r\n")
        return conn.recv(64).startswith(b"+PONG")


signal.signal(signal.SIGTERM, stop)
signal.signal(signal.SIGINT, stop)

print(f"[worker {INSTANCE}] started", flush=True)
while not stopping:
    try:
        print(f"[worker {INSTANCE}] redis_ping={ping()}", flush=True)
    except OSError as exc:
        print(
            f"[worker {INSTANCE}] redis unavailable: {type(exc).__name__}",
            flush=True,
        )

    # Chia giấc ngủ nhỏ để có thể thoát khi SIGTERM đến.
    for _ in range(10):
        if stopping:
            break
        time.sleep(1)

print(f"[worker {INSTANCE}] stopped", flush=True)
```

**Worker này chỉ minh họa process nền và tiêu thụ tài nguyên theo replica**, không phải queue consumer hoàn chỉnh. Nó không nhận job nghiệp vụ, không có retry queue/ACK và không xử lý tác vụ dài. Trong hệ thống thực, worker có thể dùng Celery, RQ hoặc broker khác, nhưng nguyên lý **giới hạn per-container** và **tổng tài nguyên khi scale** vẫn tương tự.

### 5.3. Tạo compose.yaml — topology không chứa limits

```yaml
name: resource-lab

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
      - app_net

  api:
    image: python:3.12-alpine
    working_dir: /app
    command: ["python", "server.py"]
    environment:
      PORT: "8000"
      REDIS_HOST: cache
      REDIS_PORT: "6379"
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:${API_PORT:-8095}:8000"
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
    networks:
      - app_net

  worker:
    image: python:3.12-alpine
    working_dir: /app
    command: ["python", "worker.py"]
    profiles: ["workers"]
    environment:
      REDIS_HOST: cache
      REDIS_PORT: "6379"
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
    depends_on:
      cache:
        condition: service_healthy
    networks:
      - app_net

volumes:
  redis_data:

networks:
  app_net:
```

File base tách **topology** khỏi **chính sách resources**:

- `api` và `cache` là service mặc định; `worker` chỉ được chọn khi kích hoạt profile `workers`.
- `app_net` cho phép API/worker kết nối Redis theo tên `cache:6379`; không cần publish cổng Redis.
- `redis_data` lưu AOF của Redis; khi `down` thông thường, volume vẫn được giữ.
- `api` publish trên `127.0.0.1:8095` ở **Docker host**; từ container khác, API ở `api:8000`.
- `depends_on: condition: service_healthy` điều phối startup, **không liên quan trực tiếp đến đặt hạn mức CPU/RAM**.
- Thư mục `./app` là bind source của host, không phải named volume; `create_host_path: false` giúp báo lỗi nếu đường dẫn source thiếu.

### 5.4. Override A — đặt resources trực tiếp ở service

File `compose.service-limits.yaml`:

```yaml
services:
  api:
    cpus: 0.50
    mem_limit: 192m
    mem_reservation: 96m
    pids_limit: 80

  cache:
    cpus: 0.25
    mem_limit: 192m
    mem_reservation: 64m
    pids_limit: 80

  worker:
    cpus: 0.25
    mem_limit: 96m
    mem_reservation: 32m
    pids_limit: 40
```

Đây là cấu hình **giới hạn theo từng container** được tạo từ service tương ứng. Mỗi worker replica nhận một bộ giới hạn riêng nếu runtime hỗ trợ; không phải ba worker cùng chia sẻ một quota CPU 0,25 được đặt chung trong Compose.

Ví dụ API có memory hard limit 192m và reservation 96m. Khi cần phân tích, đừng suy luận “96m luôn được giữ độc quyền” hoặc “API phải sử dụng đủ 96m”. Giá trị đó mô tả mức reservation/soft limit theo backend, không phải lượng RAM thực tế đo được.

### 5.5. Override B — đặt resources trong deploy

File `compose.deploy-limits.yaml`:

```yaml
services:
  api:
    deploy:
      resources:
        limits:
          cpus: "0.50"
          memory: 192M
          pids: 80
        reservations:
          cpus: "0.20"
          memory: 96M

  cache:
    deploy:
      resources:
        limits:
          cpus: "0.25"
          memory: 192M
          pids: 80
        reservations:
          cpus: "0.10"
          memory: 64M

  worker:
    deploy:
      resources:
        limits:
          cpus: "0.25"
          memory: 96M
          pids: 40
        reservations:
          cpus: "0.10"
          memory: 32M
```

**Chỉ chọn một override tại mỗi lần thực hành.** Nếu dùng cả hai file cùng lúc, bạn đang kết hợp hai cách biểu đạt và có thể gặp mâu thuẫn về đơn vị, giá trị hoặc cách implement hỗ trợ.

`deploy.resources.reservations.cpus` trong file B **không thể mặc nhiên được xem là CPU thực đã được scheduler giữ sẵn** khi chạy local Compose trên một Docker Engine. Cũng vậy, `deploy.resources.limits.pids` chỉ có giá trị khi backend hỗ trợ request đó. Toàn bộ phần B cần **kiểm tra khả năng CLI/backend** và đối chiếu bằng inspect, không chỉ nhìn `config`.

## 6. Chạy override A và kiểm tra giới hạn cấp service

Tại thư mục `resource-lab`, trước hết kiểm tra CLI/context:

```bash
docker compose version
docker context show
docker compose -f compose.yaml -f compose.service-limits.yaml config --quiet
docker compose -f compose.yaml -f compose.service-limits.yaml config
```

**Đừng in toàn bộ `docker compose config` lên log công khai** trong dự án thật nếu configuration có nội suy credential. Lab này dùng biến không nhạy cảm.

Chạy stack:

```bash
docker compose -f compose.yaml -f compose.service-limits.yaml up -d
docker compose -f compose.yaml -f compose.service-limits.yaml ps --all
```

Kiểm tra API từ Docker host:

```bash
curl http://127.0.0.1:8095/
curl http://127.0.0.1:8095/health
```

Phản hồi tương ứng sẽ có dạng:

```json
{"service": "api", "status": "ok"}
```

và:

```json
{"redis": true}
```

Nếu cổng 8095 bận, có thể đặt `API_PORT` theo môi trường CLI để đổi host port. Không đổi địa chỉ service-to-service `cache:6379` chỉ vì đã đổi host port của API.

### 6.1. Đọc cấu hình runtime qua docker inspect

Trên Bash/POSIX shell:

```bash
CID="$(docker compose -f compose.yaml -f compose.service-limits.yaml ps -q api)"

docker inspect --format \
  'Memory={{.HostConfig.Memory}} Reservation={{.HostConfig.MemoryReservation}} NanoCpus={{.HostConfig.NanoCpus}} PidsLimit={{.HostConfig.PidsLimit}}' \
  "$CID"
```

Ý nghĩa các thuộc tính:

- `HostConfig.Memory`: memory hard limit mà Docker Engine ghi nhận, thường tính bằng byte.
- `HostConfig.MemoryReservation`: cấu hình mềm/memory reservation mà Engine ghi nhận nếu được hỗ trợ.
- `HostConfig.NanoCpus`: một cách biểu diễn CPU quota với đơn vị nanocpu; `0.5 CPU` có thể được lưu là `500000000`.
- `HostConfig.PidsLimit`: giới hạn PID nếu được áp dụng.

Các giá trị có thể khác hoặc bằng 0 khi backend/driver không hỗ trợ, khi giới hạn không được đặt, hoặc khi runtime biểu diễn CPU bằng quota/period khác. **Đừng kết luận chỉ dựa vào một trường `NanoCpus=0`**: khi cần, hãy kiểm tra thêm `HostConfig.CpuQuota`, `HostConfig.CpuPeriod` hoặc cgroup tương ứng.

Nếu dùng PowerShell, cú pháp gán biến khác Bash; có thể lấy ID theo hai bước:

```powershell
$cid = docker compose -f compose.yaml -f compose.service-limits.yaml ps -q api
docker inspect --format 'Memory={{.HostConfig.Memory}} Reservation={{.HostConfig.MemoryReservation}} NanoCpus={{.HostConfig.NanoCpus}} PidsLimit={{.HostConfig.PidsLimit}}' $cid
```

**Không hard-code container name** như `resource-lab-api-1` nếu có thể lấy ID bằng `docker compose ps -q api`; tên và project có thể thay đổi.

### 6.2. Xem tài nguyên đang sử dụng

```bash
docker stats --no-stream
```

Output thường có CPU %, memory usage/limit, network I/O, block I/O và PIDs của container. Nó phản ánh **thời điểm đo**, không phải một bản cam kết rằng service luôn tiêu thụ ở mức đó.

Trong terminal khác, gọi đoạn CPU ngắn:

```bash
curl "http://127.0.0.1:8095/busy?seconds=2"
```

Có thể chạy lại và quan sát `docker stats` trong lúc request còn chạy. Giới hạn `cpus: 0.50` hướng đến giới hạn năng lực tính toán tương đương nửa CPU logic, **không** đảm bảo cột CPU % sẽ luôn hiển thị đúng một con số trong mọi công cụ/host. Ngay cả không có limit, lúc service idle CPU có thể gần 0%.

**Đừng cố cấp phát RAM vượt limit để “thử chắc chắn OOM” trên máy có dữ liệu thật**. Việc ép OOM có thể ảnh hưởng log, container đang phục vụ và workload khác trên Docker host.

## 7. Chuyển sang override B: deploy.resources

Trước khi so sánh, tháo các container của lab bằng **cùng file đã dùng khởi động**:

```bash
docker compose -f compose.yaml -f compose.service-limits.yaml down
```

Lệnh `down` giữ named volume `redis_data` theo mặc định. Sau đó kiểm tra và chạy **cặp file khác**:

```bash
docker compose -f compose.yaml -f compose.deploy-limits.yaml config --quiet
docker compose -f compose.yaml -f compose.deploy-limits.yaml config
docker compose -f compose.yaml -f compose.deploy-limits.yaml up -d
docker compose -f compose.yaml -f compose.deploy-limits.yaml ps --all
```

Nếu CLI/Engine hỗ trợ, một số hạn mức trong `deploy.resources.limits` có thể xuất hiện trong cấu hình container thực tế. Dùng đúng lệnh `docker inspect` nhưng thay cặp `-f` để lấy container ID mới:

```bash
CID="$(docker compose -f compose.yaml -f compose.deploy-limits.yaml ps -q api)"

docker inspect --format \
  'Memory={{.HostConfig.Memory}} Reservation={{.HostConfig.MemoryReservation}} NanoCpus={{.HostConfig.NanoCpus}} PidsLimit={{.HostConfig.PidsLimit}}' \
  "$CID"
```

Ghi kết quả kiểm tra vào bảng so sánh:

| Thuộc tính | Override A (service) | Override B (deploy) |
|---|---|---|
| Memory hard limit | Đọc `HostConfig.Memory` | Đọc `HostConfig.Memory` |
| Memory reservation | Đọc `HostConfig.MemoryReservation` | Đọc `HostConfig.MemoryReservation` nếu backend chuyển đổi |
| CPU cap | Đọc `NanoCpus`/quota | Đọc `NanoCpus`/quota nếu hỗ trợ |
| PID limit | Đọc `PidsLimit` | Đọc `PidsLimit` nếu hỗ trợ |
| CPU reservation | Không đặt theo `deploy` | Không suy ra CPU đã được đặt chỗ chỉ vì model có `reservations.cpus` |
| Khả năng scheduling nhiều node | Không có trên local Engine | **Không tự xuất hiện** chỉ vì có `deploy` |

**Có thể kết quả ở hai cách khá giống nhau cho một số limits, nhưng không được hứa mọi backend đều giống.** Trường `deploy` là một phần tùy chọn theo khả năng triển khai; mức hỗ trợ phụ thuộc phiên bản Compose CLI, Docker Engine, builder/runtime, hệ điều hành và môi trường điều phối.

### config PASS nhưng runtime không áp limit?

Có thể có những nguyên nhân:

1. Backend không hỗ trợ một trường tài nguyên cụ thể.
2. Docker Engine chạy ở chế độ rootless/cgroup/hệ điều hành có giới hạn khác với môi trường bạn kỳ vọng.
3. Bạn chỉ đổi file Compose nhưng container **chưa được recreate** để nhận cấu hình mới.
4. Bạn inspect nhầm container từ project/context khác.
5. Cấu hình `deploy` có policy mà local Compose không thực hiện, ví dụ placement cluster.
6. Giá trị inspect được lưu qua cơ chế quota/period khác với trường bạn đang nhìn.

Khi thay limits, dùng `docker compose up -d` để Compose đối chiếu và recreate container khi cần; trong lab chúng ta dùng `down`/`up` để đảm bảo rõ trạng thái. `docker compose restart` đơn thuần **không phải cách chắc chắn áp dụng thay đổi tài nguyên trong YAML**.

## 8. Deploy Specification không đồng nghĩa Docker Swarm/Kubernetes

Một Compose file có thể mô tả:

```yaml
services:
  worker:
    image: python:3.12-alpine
    deploy:
      replicas: 3
      placement:
        constraints:
          - node.labels.workload == background
      resources:
        limits:
          cpus: "0.25"
          memory: 96M
```

Đây là **cấu trúc mang ý nghĩa deployment**, không phải tệp chạy hoàn chỉnh (thiếu code/command của worker). Khi dùng `docker compose up` trên một Engine, Compose **không tạo ra nhiều node hoặc scheduler placement** để chọn host có `node.labels.workload` tương ứng.

Trong Docker Swarm, thao tác thường thuộc hệ sinh thái `docker stack deploy` và cần quy trình/khả năng của Swarm; trong Kubernetes, resource `requests`/`limits` được khai báo theo manifest/cơ chế Kubernetes. **Không coi `docker compose up` là bản thay thế trực tiếp cho hai hệ thống đó.**

### So sánh ở mức mục tiêu

| Khía cạnh | Compose trên một Docker Engine | Orchestrator có scheduler |
|---|---|---|
| Thực thi container | Start/recreate container trên Engine đang kết nối. | Có thể phân bố workload qua nhiều node theo policy. |
| CPU/RAM limit | Một số keys service/deploy có thể được chuyển sang runtime; phải inspect. | Áp dụng theo resource model và runtime của nền tảng. |
| CPU/RAM reservation | Không mặc định có cơ chế đặt chỗ và từ chối scheduling như cluster. | Có thể dùng reservation/request để ra quyết định placement. |
| Scale | `docker compose up --scale worker=3` tạo nhiều container trên Engine theo khả năng cấu hình. | Replicas được scheduler quản lý theo node/capacity/HA policy. |
| Placement/rolling update | Không mặc nhiên có orchestration nhiều node. | Có thể có constraints, rollout, rollback và rescheduling. |
| Khi node chết | Một Engine chết làm các container trên host đó mất khả dụng. | Nền tảng có thể reschedule/failover nếu thiết kế phù hợp. |

**Không gọi mọi trường `deploy` là “chỉ dành cho Swarm”.** Có trường được local Compose V2 hỗ trợ; chỉ cần nhớ **mức hỗ trợ từng trường khác nhau** và phải đo bằng hành vi thực tế.

## 9. Scale service: mỗi replica cần tài nguyên riêng

Với lab, `worker` không publish cổng host và không có `container_name` cố định, nên có thể scale. Trên override A:

```bash
docker compose -f compose.yaml -f compose.service-limits.yaml \
  --profile workers up -d --scale worker=3

docker compose -f compose.yaml -f compose.service-limits.yaml \
  --profile workers ps --all
```

Mỗi worker có:

- `cpus: 0.25`.
- `mem_limit: 96m`.
- `mem_reservation: 32m`.
- `pids_limit: 40`.

Nếu chạy **ba container** worker, giới hạn áp cho **mỗi container**, không tạo một hard CPU cap chung `0.25` cho cả nhóm.

### Tính tổng mức đặt giới hạn để lập kế hoạch

Giả sử số replica thật đúng là 3:

| Thành phần | Số replica | CPU cap/container | Tổng CPU cap lý thuyết | Memory hard cap/container |
|---|---:|---:|---:|---:|
| `api` | 1 | 0,50 | 0,50 CPU | 192m |
| `cache` | 1 | 0,25 | 0,25 CPU | 192m |
| `worker` | 3 | 0,25 | 0,75 CPU | 96m |
| **Tổng** | **5** | — | **1,50 CPU** | Không cộng một giá trị đơn lẻ thay cho kiểm tra từng container |

Về mặt tổng giới hạn bộ nhớ, nếu cộng theo giả định mọi container đều đạt hard cap, ta có **192m + 192m + 3 × 96m = 672m** theo đơn vị viết trong YAML. **Đây chỉ là tổng mức cap lý thuyết**, không phải lượng RAM được Docker đặt sẵn hay mức tiêu thụ hiện tại. Runtime còn cần tài nguyên cho daemon, kernel, page cache, filesystem và workload khác.

Với `--scale worker=10`, tổng hard cap và nhu cầu tài nguyên có thể tăng đáng kể. Hãy đo thông lượng, CPU thực tế, memory usage/peak, queue depth và lỗi OOM trước khi quyết định replica count.

### Tránh những cấu hình cản trở scale

- **Không đặt `container_name` cố định** cho worker khi muốn nhiều replica cùng service.
- **Không publish cùng host port tĩnh** cho mọi replica; nếu cần ingress, dùng load balancer/reverse proxy phù hợp hoặc tránh publish cổng cho worker.
- **Không dùng chung một file state cần exclusive lock** qua bind mount giữa các worker nếu code không hỗ trợ concurrency.
- **Không scale scheduler không có cơ chế chống chạy trùng**; scale worker lấy job từ queue khác với scale tiến trình phát job định kỳ.
- **Không chỉ nhìn `deploy.replicas` để đo số replica thật**; xác minh bằng `docker compose ps --all` và container ID trên Engine đang chạy.

Nếu muốn quay lại một worker:

```bash
docker compose -f compose.yaml -f compose.service-limits.yaml \
  --profile workers up -d --scale worker=1
```

Khi không cần profile worker, bạn có thể chủ động `stop worker` rồi dọn riêng theo project; việc bỏ `--profile workers` khỏi lệnh mới **không phải cam kết các container worker cũ tự biến mất**.

## 10. Hard limit, soft reservation và OOM trong vận hành

### Memory hard limit

`mem_limit` và `deploy.resources.limits.memory` (nếu được runtime hỗ trợ) hướng đến **giới hạn trên**. Khi memory charge của cgroup vượt mức mà kernel không thể xử lý bằng reclaim, tiến trình/container có thể bị OOM kill.

Triệu chứng có thể là:

- Container đột ngột exit.
- Ứng dụng nhận tín hiệu kill mà không ghi được graceful shutdown log.
- Có `ExitCode` mang giá trị như 137 trong một số tình huống.
- `docker inspect` có thể cho biết `State.OOMKilled=true`.
- Redis mất kết nối, API trở nên unhealthy hoặc worker phải làm lại công việc theo thiết kế queue.

**Exit code 137 không tự chứng minh chắc chắn là OOM**; một container bị `SIGKILL` vì lý do khác cũng có thể xuất hiện mã tương tự. Cần đối chiếu `State.OOMKilled`, log và tình trạng host/cgroup.

### Memory reservation

`mem_reservation: 96m` hoặc `deploy.resources.reservations.memory: 96M` có thể được backend sử dụng như **soft limit/yêu cầu đặt chỗ**, nhưng **không bảo đảm 96m RAM luôn được giữ sẵn** trên mọi môi trường. Khi host thiếu RAM, cách kernel/runtime/scheduler ưu tiên có thể khác.

Đối với production, nếu cần đảm bảo capacity, phải có **quy hoạch tổng tải và nền tảng scheduler/resource admission phù hợp**. Một project Compose không tự có cơ chế phân phối RAM của cả cluster chỉ nhờ khai báo reservation.

### CPU cap và throttling

CPU quota có thể khiến process bị **throttling** khi đã dùng hết thời gian CPU được phép trong chu kỳ. Nó không nhất thiết làm container dừng; thay vào đó, request có thể chậm, job mất nhiều thời gian hơn, hoặc healthcheck timeout dưới tải.

Ví dụ CPU-bound service bị đặt `cpus: 0.25` trong khi cần 1 CPU để đạt SLA; thêm healthcheck đơn giản không chữa được việc thiếu CPU. Cần đo latency, CPU throttling và tải thực, rồi xem lại giới hạn hoặc phân phối job.

### Bảng suy luận

| Hiện tượng | Đừng kết luận vội | Nên kiểm tra |
|---|---|---|
| API trả HTTP chậm, CPU usage gần cap | `cpus` “không có tác dụng” hoặc code chắc chắn lỗi. | CPU throttling, queue/request concurrency, số core host và profiling. |
| Container exit 137 | Chắc chắn do vượt `mem_limit`. | `State.OOMKilled`, log, event và các nguồn SIGKILL khác. |
| `docker stats` memory dưới 96m | Reservation “không hoạt động”. | Reservation không phải mức tiêu thụ tối thiểu hay RAM được cấp sẵn. |
| `NanoCpus=0` | Chắc chắn không có giới hạn CPU. | `CpuQuota`/`CpuPeriod`, backend/cgroup và cấu hình container. |
| `deploy.resources` có trong `config` | Tất cả limits/reservations đã được Engine áp dụng. | `docker inspect`, `stats`, CLI/Engine/cgroup support. |
| Worker bị kill sau scale | `--scale` không hỗ trợ. | Tổng tài nguyên, PID/memory caps, logs và process behavior. |
| Redis dữ liệu không còn | Lỗi `mem_limit` chắc chắn xóa volume. | `down --volumes`, project name, AOF persistence và mount thực tế. |

## 11. Phân biệt giới hạn tài nguyên với restart, healthcheck và bảo vệ dữ liệu

Một Compose stack thực tế dùng nhiều nhóm cấu hình:

| Nhóm | Câu hỏi trả lời | Không tự giải quyết |
|---|---|---|
| `cpus`/`mem_limit`/`pids_limit` | Container tối đa được dùng bao nhiêu tài nguyên? | Không tự làm ứng dụng xử lý nhanh hơn hoặc phục hồi khi OOM. |
| `mem_reservation`/`deploy.resources.reservations` | Nhu cầu/ưu tiên tài nguyên được diễn đạt thế nào? | Không cam kết tài nguyên dành riêng nếu backend không có reservation scheduler. |
| `healthcheck` | Service có đáp ứng phép thử sức khỏe đã chọn không? | Không tự restart chỉ vì unhealthy. |
| `restart: unless-stopped` | Khi tiến trình chính kết thúc, Engine restart ra sao theo policy? | Không tự sửa giới hạn quá thấp hoặc khôi phục job đã mất. |
| `depends_on` | Dependency nào cần start/healthy trước? | Không bảo đảm dependency mãi khỏe hoặc đặt chỗ CPU/RAM. |
| `stop_grace_period` | Docker chờ bao lâu để service dọn dẹp khi stop? | Không cứu ứng dụng khỏi OOM/SIGKILL không thể bắt. |
| `volumes` | Dữ liệu nào tồn tại qua recreate/down? | Không phải cache build hay reservation RAM. |
| `secrets` | Cấp thông tin nhạy cảm theo cơ chế phù hợp. | Không hạn chế CPU/RAM hoặc tự giải quyết lộ dữ liệu log. |

### Dữ liệu Redis trong lab

Từ project đang chạy:

```bash
docker compose -f compose.yaml -f compose.service-limits.yaml \
  exec cache redis-cli SET lesson:resources retained

docker compose -f compose.yaml -f compose.service-limits.yaml \
  exec cache redis-cli GET lesson:resources
```

Nếu bạn chuyển sang override B qua `down` rồi `up` nhưng vẫn dùng **cùng project name** và không xóa volume, Redis AOF/named volume thường giữ key. Giới hạn RAM của container không phải cơ chế xóa dữ liệu có chủ đích; tuy nhiên, **OOM hoặc dừng cưỡng bức trong lúc ghi có thể gây mất phần dữ liệu chưa kịp lưu bền vững**, nên không bỏ qua backup/recovery.

**Không dùng `docker compose down --volumes` để thử lại một cấu hình limit.** Cờ này có thể xóa named volume của cả project. Đổi CPU/RAM limit là thay đổi runtime config, không phải lý do xóa dữ liệu database/cache.

### Secrets và an toàn khi thử tải

- Không copy credential vào image, file Compose hay log `docker inspect` công khai.
- Không chạy stress test gây OOM trên runner/host chia sẻ có workload cần bảo vệ.
- Với CI, sử dụng project name riêng; nếu nhiều job dùng cùng host, cần tính **tổng** capacity và tránh va chạm host port.
- Không cấp `privileged: true` hoặc tăng mọi `ulimits` chỉ để “sửa” một lỗi limit chưa chẩn đoán.
- Không đưa API `/busy` của lab ra Internet; chỉ bind loopback và loại bỏ endpoint trước production.

## 12. Kiểm tra thực tế trên Linux, Docker Desktop và rootless

Cơ chế resource constraint liên quan đến **Docker Engine và kernel/cgroup**:

- **Linux:** CPU/memory/PID controls thường dựa trên cgroup v1/v2 và khả năng của host. Nếu daemon thiếu controller/quyền phù hợp, một số limit có thể không thực thi như mong đợi.
- **Docker Desktop trên macOS/Windows:** các Linux container chạy qua môi trường VM; mức RAM/CPU của VM tạo thêm một trần chung. Host báo có nhiều RAM không có nghĩa VM/Engine được cấp toàn bộ.
- **Docker rootless:** quyền quản lý cgroup/controller có thể hạn chế theo cấu hình hệ điều hành và systemd.
- **Remote Docker Engine:** limit áp dụng tại **máy chứa Engine**. `docker context show` giúp xác định context, nhưng không cho phép đo tài nguyên laptop để suy ra capacity remote Engine.
- **CI runner:** nếu runner dùng một daemon chia sẻ, nhiều job có thể tranh tài nguyên ngay cả khi mỗi project có giới hạn riêng.

Các lệnh đọc thông tin thường hữu ích:

```bash
docker context show
docker info
docker compose version
docker compose -f compose.yaml -f compose.service-limits.yaml ps --all
docker stats --no-stream
```

Đừng chia sẻ nguyên `docker info` hoặc inspect configuration lên kênh công khai nếu nó chứa metadata hạ tầng nhạy cảm. Khi xem trên hệ thống thật, chỉ thu thập thông tin cần thiết để đối chiếu khả năng cgroup, phiên bản Engine và backend.

## 13. CI và kiểm thử tích hợp: limits giúp ổn định nhưng không bảo đảm pass

Một CI job có thể chạy:

```bash
docker compose -p ci-resource-example \
  -f compose.yaml -f compose.service-limits.yaml \
  config --quiet

docker compose -p ci-resource-example \
  -f compose.yaml -f compose.service-limits.yaml \
  up -d

docker compose -p ci-resource-example \
  -f compose.yaml -f compose.service-limits.yaml \
  ps --all

# Đặt integration tests thực sự sau bước readiness.
# Cleanup phải được CI bảo đảm chạy ngay cả khi test thất bại.

docker compose -p ci-resource-example \
  -f compose.yaml -f compose.service-limits.yaml \
  down
```

Đây chỉ là trình tự minh họa, **không tự bảo đảm `down` chạy khi một bước trước đó thất bại**. CI thực tế nên dùng `finally`/`after_script` hoặc cleanup trap có kiểm soát và thu thập `ps`/`logs` khi job fail.

### Các rủi ro đặc thù của tài nguyên trong CI

1. **Giới hạn quá thấp:** API bị throttling, healthcheck timeout, integration test flaky, Redis bị OOM.
2. **Giới hạn quá cao hoặc không có:** Một job có thể khiến runner thiếu RAM/CPU, ảnh hưởng các job khác.
3. **Nhiều job song song:** Tổng giới hạn per-container không tự khớp với capacity host; nếu mỗi job có 5 container, cần dự trù nhiều project.
4. **Host port trùng nhau:** Project name khác **không ngăn xung đột cổng** khi đều publish `127.0.0.1:8095`. Đặt `API_PORT` riêng hoặc chạy test từ container cùng network.
5. **Nhiều môi trường không đồng nhất:** Docker Desktop/local và Linux CI có khả năng resource controller khác nhau; phải đo trên runner đích.
6. **Sai model:** `docker compose config` pass nhưng nền tảng chưa hỗ trợ field hoặc container chưa được recreate.
7. **Dọn sai project:** Quên `-p` ở lệnh cleanup có thể không xóa đúng tài nguyên hoặc tác động project khác.

### Mẫu đánh giá dung lượng trước khi tăng replica

Đừng chỉ hỏi “CPU limit mỗi worker bằng bao nhiêu?”; cần hỏi:

- Có bao nhiêu API, Redis/database, worker và scheduler replica?
- CPU/memory hard caps per-container là bao nhiêu?
- Peak thực tế của ứng dụng khi có workload là bao nhiêu?
- Có workload khác cùng host không, và có chấp nhận oversubscription không?
- Queue depth, latency, OOM/restart và sức khỏe dependency biến động ra sao?
- Có cần resource reservations có tác dụng scheduling, HA hoặc multi-node không? Nếu có, Compose local có còn phù hợp hay phải dùng nền tảng khác?

**Không xem tổng memory limits là lượng RAM được reserve tuyệt đối.** Tổng đó chỉ là **kịch bản nếu các container cùng muốn dùng tới cap**, phục vụ capacity planning theo hướng thận trọng.

## 14. Quy trình chẩn đoán khi resources không đúng kỳ vọng

```mermaid
flowchart TD
    A["Service chạy chậm, OOM hoặc inspect khác YAML"] --> B{"Đúng Compose project/context?"}
    B -->|"Không"| C["Kiểm tra -p, -f, profile, docker context"]
    B -->|"Có"| D{"config đã parse đúng?"}
    D -->|"Không"| E["Sửa YAML, đơn vị, merge, field trùng"]
    D -->|"Có"| F{"Container đã nhận config mới?"}
    F -->|"Không"| G["up -d để recreate khi cần"]
    F -->|"Có"| H{"Engine/cgroup có hỗ trợ?"}
    H -->|"Chưa rõ"| I["docker info, inspect, runtime"]
    H -->|"Có"| J["docker stats, logs, OOMKilled, CPU throttling"]
    J --> K["Điều chỉnh limit theo workload đo được"]
```

### Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hành động |
|---|---|---|
| `docker compose config` báo trường không hợp lệ | CLI/spec chưa hỗ trợ key, sai thụt lề hoặc mâu thuẫn resource. | Kiểm tra version, cú pháp và file override đúng. |
| `HostConfig.Memory=0` | Giới hạn không được truyền, container cũ, backend không áp dụng hoặc cấu hình sai. | Xem `config`, `ps -q`, recreate, daemon/cgroup. |
| `NanoCpus=0` nhưng nghi ngờ đã đặt quota | CPU quota có thể lưu qua period/quota hoặc chưa hỗ trợ. | Xem `CpuPeriod`/`CpuQuota`, config runtime và host. |
| `mem_reservation` không hiện thành RAM sử dụng | Reservation không phải mức tiêu thụ, hoặc backend không áp dụng. | Phân biệt soft reservation với usage thực tế. |
| `deploy.placement` không phân tán container | `docker compose up` local không chạy scheduler nhiều node. | Dùng orchestrator phù hợp nếu cần placement. |
| Worker scale gây thiếu RAM | Mỗi worker có hard cap riêng; tổng nhu cầu tăng khi thêm replica. | Giảm scale/giới hạn, theo dõi peak và capacity host. |
| Container exit với 137 | OOM hoặc SIGKILL do nguyên nhân khác. | `docker inspect` `State.OOMKilled`, log/metric và sự kiện host. |
| Healthcheck timeout sau hạ CPU cap | CPU throttling hoặc ứng dụng cần thêm capacity. | Đo latency, xem healthcheck timeout và workload thực. |
| Thay YAML nhưng số liệu inspect không đổi | `restart` không recreate container để áp config mới. | `docker compose up -d`, xác nhận container mới/HostConfig. |
| Redis mất dữ liệu sau `down` | Có thể đã thêm `--volumes` hoặc đổi project/volume. | Đọc project/volume thực và xem persistence/AOF. |
| `--scale worker=3` thất bại | `container_name`/host port cố định hoặc resource host không đủ. | Bỏ cấu hình cản scale, kiểm tra port/capacity và logs. |
| Local chạy nhưng CI bị từ chối/không áp limit | Khác CLI, Engine, cgroup/rootless/OS. | Kiểm chứng trực tiếp trên CI runner, không suy theo laptop. |

Một quy trình kiểm tra đúng thứ tự:

1. **Xác nhận context, project name, cặp `-f` và profile** dùng ở lần chạy.
2. **`docker compose config --quiet`** để phát hiện lỗi mô hình/nội suy; xem `config` khi an toàn.
3. **`docker compose ps --all`** để biết service/container ID thực sự.
4. **`docker inspect`** để xem giới hạn ở HostConfig và trạng thái OOMKilled.
5. **`docker stats`** và log ứng dụng để đo tài nguyên trong tải thực tế.
6. **`docker info`/cgroup support** nếu giá trị runtime không phù hợp kỳ vọng.
7. **Điều chỉnh một nhóm giá trị mỗi lần**, recreate và đo lại; tránh vừa đổi CPU cap, memory limit, healthcheck và replica count rồi không biết thay đổi nào gây ảnh hưởng.

## 15. Bài thực hành và câu hỏi tự kiểm tra

**Bài 1 — Cấp service và deploy.** Viết hai đoạn YAML tương ứng cho CPU cap 0,5 và RAM hard limit 192m: một đoạn dùng `cpus`/`mem_limit`, một đoạn dùng `deploy.resources.limits`. Vì sao không nên mặc định cùng hiệu lực ở mọi backend?

**Bài 2 — Giới hạn cứng và reservation.** `mem_limit: 192m` khác `mem_reservation: 96m` thế nào? Có thể kết luận container luôn được dành riêng 96m RAM không?

**Bài 3 — CPU shares vs quota.** Một người dùng `cpu_shares: 512` và nói “đây là hard cap 0,5 CPU”. Điều đó sai ở đâu? Khi nào `cpus: 0.50` hoặc quota/period có ý nghĩa phù hợp hơn?

**Bài 4 — Kiểm chứng hiệu lực.** Vì sao `docker compose config --quiet` chưa đủ để xác nhận memory/CPU limit đã áp dụng? Hãy dùng `docker compose ps -q api`, `docker inspect` và `docker stats` để thu bằng chứng.

**Bài 5 — Mô hình mâu thuẫn.** Một service có `cpus: 0.50` và `deploy.resources.limits.cpus: "2.0"`. Rủi ro là gì? Bạn sẽ chuẩn hóa cấu hình để hai cách biểu đạt nhất quán như thế nào?

**Bài 6 — So sánh hai override.** Với lab, chạy `compose.service-limits.yaml` rồi `compose.deploy-limits.yaml` (không cùng lúc), đọc HostConfig và điền bảng so sánh. Trường nào có thể được áp dụng, trường nào cần kiểm tra backend?

**Bài 7 — CPU throttling.** Hạ cap API xuống 0,10 CPU trong một lab cô lập, gọi `/busy` ngắn rồi quan sát độ trễ/CPU stats. Vì sao response chậm không có nghĩa Compose sai? Khi nào healthcheck có thể bị ảnh hưởng?

**Bài 8 — OOM và exit code.** Nếu API exit 137, phải kiểm tra `State.OOMKilled` và log thế nào trước khi kết luận hard memory limit quá thấp? Vì sao không nên cố tình ép OOM trên host dùng chung?

**Bài 9 — Scale worker.** Bật profile `workers` và dùng `--scale worker=3`. Với cap 0,25 CPU và 96m RAM/container, tổng cap lý thuyết của 3 worker là bao nhiêu? Nó có phải mức RAM/CPU được cấp sẵn không?

**Bài 10 — Deploy không phải scheduler.** Vì sao khai báo `deploy.replicas` hoặc `deploy.placement.constraints` chưa biến một lần `docker compose up` thành hệ điều phối nhiều node? Khi nào cần Swarm/Kubernetes hoặc nền tảng tương đương?

**Bài 11 — PID và ulimits.** `pids_limit` khác `ulimits.nofile` và `shm_size` thế nào? Những lỗi runtime nào có thể xuất hiện nếu các giá trị bị đặt quá thấp?

**Bài 12 — Dữ liệu Redis.** Ghi một key vào Redis, `down` rồi chạy lại bằng override khác. Vì sao dữ liệu có thể tồn tại khi dùng named volume/AOF? `down --volumes` sẽ thay đổi điều gì?

**Bài 13 — Docker Desktop/rootless.** Cùng một Compose file nhưng memory reservation/CPU config khác nhau giữa laptop và runner CI. Hãy nêu các lớp cần kiểm tra: Docker Engine, VM, cgroup, rootless, CLI và context.

**Bài 14 — CI song song.** Ba CI jobs dùng chung Engine, mỗi job tạo 1 API, 1 Redis và 3 worker. Hãy tính tổng số container và lập phương án capacity/host-port/project-name/cleanup để không gây ảnh hưởng lẫn nhau.

**Bài 15 — Security và resource policy.** Một team đề xuất bật `privileged: true`, bỏ memory limit và dùng `docker system prune -a` mỗi khi test chậm. Vì sao đây là cách xử lý rủi ro? Bạn sẽ đo/điều chỉnh gì trước?

**Bài 16 — Checklist đưa vào production.** Hãy thiết kế quy trình chọn CPU/memory/PID limits cho API, Redis và worker dựa trên peak metric, concurrency, khả năng failover, healthcheck, reservation/scheduling thực tế và kiểm thử recovery khi bị OOM.

### Dọn lab an toàn

Nếu đang dùng override A và đã bật workers:

```bash
docker compose -f compose.yaml -f compose.service-limits.yaml \
  --profile workers down
```

Nếu đang dùng override B:

```bash
docker compose -f compose.yaml -f compose.deploy-limits.yaml \
  --profile workers down
```

Cả hai câu lệnh đều cần chạy ở **đúng thư mục/project/context đã dùng**. `down` mặc định dừng/xóa container và network của project nhưng **không xóa named volume `redis_data`**. Chỉ xóa dữ liệu test khi đã xác định đúng project và chủ động cho phép, không dùng `down --volumes` như cách sửa lỗi resource.

## 16. Ghi nhớ

- **Resource cấp service** như `cpus`, `mem_limit`, `mem_reservation` và `pids_limit` mô tả ràng buộc của container; `cpu_shares` là trọng số tương đối, **không phải** hard CPU cap.
- **`deploy.resources.limits` và `deploy.resources.reservations` có ngữ nghĩa khác nhau**: limit là trần, reservation là nhu cầu/mức mềm theo hỗ trợ của backend. Không nhầm reservation với mức tiêu thụ hay tài nguyên đã được giữ sẵn.
- **Đừng khẳng định `docker compose up` luôn bỏ qua mọi cấu hình `deploy`; cũng đừng tin nó hỗ trợ mọi tính năng cluster.** Khả năng hỗ trợ từng trường phụ thuộc Compose CLI/runtime/platform.
- **`docker compose config` không đủ để xác nhận limit hiệu lực.** Hãy đối chiếu `docker inspect`, `docker stats`, cgroup, log và đúng Docker context/project/container.
- **Mỗi replica có giới hạn riêng**. Scale worker tăng tổng tài nguyên có thể sử dụng; không dùng `container_name` hoặc host port tĩnh làm cản trở scale.
- **Tài nguyên không thay thế healthcheck, restart, secrets, volume hoặc backup**. Khi gặp throttling/OOM, xử lý bằng dữ liệu đo được và giữ nguyên tắc dọn đúng project, không xóa volume để chữa lỗi cấu hình.
