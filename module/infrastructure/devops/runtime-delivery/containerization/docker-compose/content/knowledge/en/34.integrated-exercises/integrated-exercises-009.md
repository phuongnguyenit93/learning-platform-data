# Mô phỏng lỗi DNS, cổng, quyền tệp và dependency chưa sẵn sàng

Trong chương **Thực hành tổng hợp** thuộc module **DEVOPS_DOCKER_COMPOSE**, mục tiêu không chỉ là viết một `compose.yaml` hợp lệ mà còn là **nhận diện, tái hiện, khoanh vùng và khắc phục lỗi khi ứng dụng nhiều container chạy**. Một lỗi “API không truy cập được” có thể do tên service không phân giải, hai container cùng chiếm host port, process không có quyền ghi tệp, hoặc database/cache tuy đã `running` nhưng chưa nhận kết nối. Bốn trường hợp có thể cho trải nghiệm người dùng giống nhau, nhưng nguyên nhân và cách xử lý hoàn toàn khác.

Bài thực hành này cung cấp một stack **Python HTTP API + Redis** với network, named volumes, biến nội suy, healthcheck, `depends_on` và smoke test tùy chọn. Sau khi chứng minh baseline khỏe mạnh, bạn sẽ **chủ động đưa vào từng lỗi bằng file override**, ghi lại triệu chứng, chọn lệnh chẩn đoán, sửa cấu hình, chạy phép kiểm tra xác nhận và trả project về trạng thái sạch. Không cần cài Python trên máy host vì code chạy trong container.

> **An toàn:** Tất cả thao tác dừng, recreate hoặc tạo xung đột cổng chỉ được thực hiện với **Docker project lab cô lập và dữ liệu thử nghiệm**. Đừng dùng file override gây lỗi, lệnh `down` hay `--force-recreate` trên Compose project phục vụ khách hàng. Không chạy `down --volumes` hoặc `docker system prune` để chữa lỗi đơn giản. Với Docker Engine từ xa, cổng host và bind mount thuộc **máy chạy daemon**, không mặc nhiên là laptop chạy CLI.

## 1. Kết quả cần đạt

Sau bài này, người học có thể:

1. Xác định **đúng Docker context, Compose project, tập `-f`, biến `--env-file`, profile** trước khi can thiệp.
2. Phân biệt **lỗi tên DNS** với **lỗi kết nối tới service đã phân giải được**, không dùng địa chỉ IP container cố định để né vấn đề.
3. Giải thích vì sao **host port đã được sử dụng** làm container không publish được cổng, trong khi service-to-service traffic thường dùng `api:8000` thay vì cổng host.
4. Chẩn đoán **read-only bind mount**, quyền sở hữu UID/GID và cách phân biệt `PermissionError` với quyền từ Docker Engine/SELinux.
5. So sánh `depends_on.condition: service_started` và `service_healthy`; nhận diện trường hợp dependency **running nhưng chưa ready**.
6. Biết `docker compose config --quiet` chỉ kiểm tra model, còn `ps`, `logs`, health endpoint, lệnh probe và exit code xác nhận runtime.
7. Dùng **negative test có chủ đích**: dự đoán điểm thất bại, chứng minh lỗi quan sát được, sau đó chứng minh đã khắc phục.
8. Bảo toàn named volume Redis qua recreate và teardown thông thường, không vô tình xóa dữ liệu vì thử nghiệm lỗi khác.

### Bản đồ bốn kịch bản

| Kịch bản | Cách tạo lỗi | Dấu hiệu chính | Điểm kiểm tra quyết định |
|---|---|---|---|
| **DNS** | API trỏ `REDIS_HOST=cache-does-not-exist.invalid` | `/live` 200; `/ready` 503 với lý do DNS | `getaddrinfo` từ **container API** và network membership. |
| **Port** | Bật `port_holder` cũng publish `127.0.0.1:8096` khi API đã giữ cổng | Compose báo port already allocated/address in use; một service không start | `docker compose port`, `docker ps` và host port binding. |
| **File permission / read-only** | Override thay named log volume bằng bind mount `./logs` read-only | API exit, traceback `Read-only file system` khi mở log | `config` effective mounts, `logs api` và metadata mount/UID. |
| **Dependency chưa ready** | Redis cố ý `sleep 18`; API chỉ đợi `service_started` | Web có thể `running` và `/live` 200 nhưng `/ready` 503 rồi thành 200 | Timeline HTTP, healthcheck Redis và điều kiện `depends_on`. |

**Đừng suy luận nguyên nhân chỉ từ HTTP 503.** Đó là tín hiệu cần phân loại tiếp bằng bằng chứng ở DNS, TCP/port, filesystem hoặc lifecycle.

## 2. Kiến trúc và ranh giới mạng

```mermaid
flowchart LR
    H["Client trên Docker host"] -->|"127.0.0.1:8096 (chỉ dev override)"| A["api:8000 — Python"]
    S["smoke — profile test"] -->|"http://api:8000"| A
    A -->|"DNS cache → TCP 6379"| R["cache — Redis"]
    R --> V[("cache_data — AOF")]
    A --> L[("api_logs — log volume")]
    F["faults/*.yaml"] -.->|"Chỉ ghép một lỗi mỗi lần"| A
    F -.-> R
    F -.-> P["port_holder — profile port-fault"]
    P -.->|"Tranh host port 8096"| H
```

Hai network được dùng:

- **`frontend_net`:** API và smoke giao tiếp bằng DNS service name `api`. API được publish trên loopback host **chỉ khi ghép** `overlays/local.yaml`.
- **`backend_net`:** API và Redis giao tiếp qua DNS `cache`. Redis **không publish port 6379 ra host**; backend có `internal: true` để giảm kết nối không cần thiết, không thay Redis authentication ở production.

**Quan trọng:** `localhost` bên trong API là API container, không phải Redis; `localhost` bên trong smoke là smoke container, không phải API. Khi hai service thuộc cùng network, gọi `cache:6379` hoặc `api:8000` thay vì hard-code IP container hoặc host port.

## 3. Cây thư mục lab và chuẩn bị

Tạo cấu trúc sau trong một thư mục làm việc mới:

```text
compose-fault-lab/
├── compose.yaml
├── env/
│   └── lab.env
├── app/
│   ├── server.py
│   └── smoke.py
├── overlays/
│   └── local.yaml
├── faults/
│   ├── dns.yaml
│   ├── port.yaml
│   ├── readonly.yaml
│   └── startup.yaml
└── logs/                    # để trống; dùng ở lỗi read-only
```

Ở root `compose-fault-lab`, tạo thư mục `app`, `env`, `overlays`, `faults` và `logs`. Những lệnh shell trong bài giả định **Bash trên Linux/macOS/WSL2**, Docker Compose V2 và Docker Engine chạy **Linux containers**. Nếu dùng PowerShell, cần đổi cú pháp function, vòng lặp và biến; nếu Docker Desktop dùng remote context, xác nhận nơi cổng localhost được publish.

### env/lab.env

```dotenv
API_PORT=8096
APP_REV=baseline
```

File này chỉ chứa **giá trị không nhạy cảm** để Compose CLI nội suy. Nếu shell đã `export API_PORT=...`, giá trị shell có thể ưu tiên hơn file. Kiểm tra `docker compose config` để biết host port thực tế; không suy luận chỉ từ file env.

**Lưu ý về secrets:** Redis lab không có password và chỉ hoạt động trong một mạng nội bộ của project. Production cần authentication, TLS/network policy thích hợp và secret manager; không cất DB password trong file lab hoặc đăng `docker compose config` chứa credential lên CI log.

## 4. Viết ứng dụng Python có liveness và readiness khác nhau

Tạo `app/server.py`:

```python
import json
import os
import signal
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


PORT = int(os.environ.get("PORT", "8000"))
REDIS_HOST = os.environ.get("REDIS_HOST", "cache")
REDIS_PORT = int(os.environ.get("REDIS_PORT", "6379"))
APP_REV = os.environ.get("APP_REV", "baseline")
LOG_PATH = os.environ.get("LOG_PATH", "/var/log/lesson/startup.log")


def redis_request(*items):
    request = b"*" + str(len(items)).encode() + b"\r\n"
    for item in items:
        raw = str(item).encode("utf-8")
        request += b"$" + str(len(raw)).encode() + b"\r\n" + raw + b"\r\n"

    with socket.create_connection((REDIS_HOST, REDIS_PORT), timeout=1.5) as sock:
        sock.settimeout(1.5)
        sock.sendall(request)
        with sock.makefile("rb") as stream:
            response = stream.readline().strip()

    if response.startswith(b"+"):
        return response[1:].decode("utf-8")
    if response.startswith(b":"):
        return int(response[1:])
    raise RuntimeError("Redis response was not supported")


def check_redis():
    try:
        socket.getaddrinfo(REDIS_HOST, REDIS_PORT)
    except socket.gaierror:
        return False, "dns_resolution_failed"

    try:
        if redis_request("PING") == "PONG":
            return True, "ready"
    except (OSError, RuntimeError):
        return False, "connect_or_response_failed"
    return False, "unexpected_ping_result"


class Handler(BaseHTTPRequestHandler):
    def json_response(self, code, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        route = self.path.split("?", 1)[0]

        if route == "/live":
            self.json_response(200, {"process": "running", "rev": APP_REV})
            return

        if route == "/ready":
            ready, reason = check_redis()
            self.json_response(
                200 if ready else 503,
                {"ready": ready, "reason": reason},
            )
            return

        if route == "/version":
            self.json_response(200, {"rev": APP_REV})
            return

        if route == "/counter":
            try:
                value = redis_request("INCR", "lab:count")
                self.json_response(200, {"count": value})
            except (OSError, RuntimeError):
                self.json_response(503, {"error": "cache_unavailable"})
            return

        self.json_response(404, {"error": "not_found"})


def main():
    # Bắt buộc mở tệp khi start: dùng để minh họa lỗi mount read-only.
    with open(LOG_PATH, "a", encoding="utf-8") as output:
        output.write("api_boot rev=" + APP_REV + "\n")

    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)

    def stop(signum, frame):
        print(f"[api] received signal={signum}", flush=True)
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    print(f"[api] listening port={PORT} rev={APP_REV}", flush=True)
    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
```

**Cách đọc hành vi:**

- `/live` trả 200 nếu process HTTP đang phục vụ, **không kiểm tra Redis**.
- `/ready` trả 200 khi tên `REDIS_HOST` phân giải được và Redis trả PONG; nếu sai DNS trả 503 `dns_resolution_failed`; nếu DNS được nhưng kết nối/response thất bại trả 503 `connect_or_response_failed`.
- `/counter` tăng giá trị thử nghiệm trong Redis AOF named volume. Đây là **đường ghi dữ liệu**; không dùng nó làm healthcheck trên production.
- Hàm `main()` ghi `startup.log` trước khi bind HTTP. Khi mount log dir read-only, API exit với `OSError`/`PermissionError` hoặc `Errno 30: Read-only file system`. Điểm lỗi cố ý nằm **trước khi web start**, nên có thể chẩn đoán qua `logs api`.
- Python HTTP server và đoạn Redis RESP tối giản **chỉ dành cho lab**, không có authentication/TLS/retries chuẩn sản xuất. HTTP response `reason` là mã chẩn đoán đơn giản; production không nên mở dữ liệu topology/stack trace nội bộ ra Internet.

### app/smoke.py

```python
import json
import os
import time
import urllib.error
import urllib.request


BASE_URL = os.environ.get("BASE_URL", "http://api:8000")
EXPECTED_REV = os.environ.get("EXPECTED_REV", "baseline")


def fetch(route):
    with urllib.request.urlopen(BASE_URL + route, timeout=3) as response:
        return response.status, json.load(response)


def main():
    # Retry hữu hạn để chịu startup latency nhỏ mà không treo CI vô hạn.
    for attempt in range(20):
        try:
            status, data = fetch("/ready")
            if status == 200 and data.get("ready") is True:
                break
        except (OSError, urllib.error.URLError, ValueError):
            pass
        time.sleep(1)
    else:
        raise SystemExit("SMOKE_FAIL: API not ready before timeout")

    status, info = fetch("/version")
    if status != 200 or info.get("rev") != EXPECTED_REV:
        raise SystemExit(
            f"SMOKE_FAIL: expected={EXPECTED_REV} actual={info}"
        )

    print(f"SMOKE_PASS rev={EXPECTED_REV}", flush=True)


if __name__ == "__main__":
    main()
```

Smoke **không tăng Redis counter**. Một lần test trả exit code 0 chỉ khi readiness và phiên bản thỏa điều kiện. Kiểm tra này không chứng minh mọi API nghiệp vụ đều đúng; trên dự án thật cần thêm integration tests, authorization tests và monitoring.

## 5. compose.yaml — mô hình baseline

Tạo `compose.yaml` tại root lab:

```yaml
name: integrated-fault-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 3s
      timeout: 2s
      retries: 12
      start_period: 3s
    networks:
      - backend_net

  api:
    image: python:3.12-alpine
    working_dir: /app
    command: ["python", "-u", "server.py"]
    environment:
      PORT: "8000"
      REDIS_HOST: cache
      REDIS_PORT: "6379"
      APP_REV: ${APP_REV:-baseline}
      LOG_PATH: /var/log/lesson/startup.log
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
      - type: volume
        source: api_logs
        target: /var/log/lesson
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
      interval: 3s
      timeout: 3s
      retries: 6
      start_period: 3s
    stop_grace_period: 10s
    networks:
      - frontend_net
      - backend_net

  smoke:
    image: python:3.12-alpine
    profiles: ["test"]
    working_dir: /app
    command: ["python", "smoke.py"]
    environment:
      BASE_URL: http://api:8000
      EXPECTED_REV: ${APP_REV:-baseline}
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
    depends_on:
      api:
        condition: service_healthy
    networks:
      - frontend_net

volumes:
  cache_data:
  api_logs:

networks:
  frontend_net:
  backend_net:
    internal: true
```

**Thiết kế chủ ý:**

- Không có `ports` trong base. Service-to-service dùng Docker network; CI có thể chạy nhiều project không phải tranh host port web.
- `cache` dùng Redis AOF trên named volume `cache_data`, không publish 6379.
- `api` dùng bind mount **read-only source code** và named volume **writable** `api_logs`. Tách này giúp mô phỏng lỗi log mà không sửa source.
- `depends_on: service_healthy` trong baseline làm API đợi Redis đã được healthcheck chứng nhận trước khi start.
- `smoke` chỉ chạy khi target trực tiếp hoặc dùng profile `test`.
- `frontend_net` phục vụ API/smoke; `backend_net` là đường API/Redis. `internal: true` không thay authorization và network policy production.

### overlays/local.yaml — host port chỉ dành cho lab

```yaml
services:
  api:
    ports:
      - "127.0.0.1:${API_PORT:-8096}:8000"
```

Nếu Docker host đã dùng cổng 8096, đổi `API_PORT` ở `env/lab.env` sang một cổng trống và **đổi mọi kỳ vọng/lệnh curl liên quan**. Kịch bản port conflict dùng đúng giá trị `API_PORT` được nội suy, không bắt buộc là 8096.

### Dùng cùng một bộ cờ cho toàn bộ bài

Trong **một phiên Bash** đang ở root `compose-fault-lab`, định nghĩa function:

```bash
compose() {
  docker compose \
    --env-file ./env/lab.env \
    -p integrated-fault-lab \
    -f compose.yaml -f overlays/local.yaml \
    "$@"
}
```

Từ đây, `compose config --quiet` tương đương `docker compose` với đầy đủ file, project và env. Để thử lỗi, ta dùng `compose -f faults/dns.yaml ...`; cờ `-f` bổ sung vào **sau base và override local**. Vì Bash function chỉ tồn tại trong shell hiện tại, nếu mở terminal mới hãy định nghĩa lại function hoặc dùng lệnh Docker Compose đầy đủ.

**Không đổi thứ tự file:** `-f compose.yaml -f overlays/local.yaml -f faults/....yaml`. Phần lớn đường dẫn tương đối của một mô hình ghép bằng nhiều `-f` được giải quyết theo file base đầu tiên; `./logs` trong fault override thuộc root `compose-fault-lab`, **không phải `faults/logs`**.

## 6. Chạy baseline và chụp kết quả trước khi gây lỗi

### 6.1. Preflight

```bash
docker context show
docker compose version
docker info --format '{{.OSType}}/{{.Architecture}}'

compose config --quiet
compose config
```

Trước khi start:

1. Docker Engine phải ở **Linux containers mode** và đang kết nối đúng host.
2. Các source files `./app/server.py`, `./app/smoke.py` có thật; Compose bind mount không tạo source path mới vì đã dùng `create_host_path: false`.
3. `compose config` thấy `api` có network `frontend_net` và `backend_net`, `REDIS_HOST: cache`, named log volume và published port `127.0.0.1:8096` từ override local.
4. `cache` có healthcheck và volume; không có host port 6379.
5. Không bật fault overlays hoặc profiles ở giai đoạn baseline.
6. Nếu `COMPOSE_PROFILES` đang được đặt ở shell/file khác, tắt profile tùy chọn không mong muốn trước khi thao tác.

**`config --quiet` chỉ kiểm tra parse/merge/nội suy**, không thử Docker DNS, host port availability hay quyền mount trong container. `config` đầy đủ có thể chứa secret khi dùng với dự án khác, nên không tự đưa output đó lên CI log công khai.

### 6.2. Dựng core stack

```bash
compose up -d
compose ps --all
compose logs --timestamps --tail=80 api cache
```

Đợi các healthchecks có thời gian hoàn thành. Trên máy hỗ trợ `docker compose up --wait` có thể dùng `--wait --wait-timeout 60` như một chốt readiness, nhưng nó **không tự đảm bảo zero downtime hay tự rollback khi lỗi**.

Kiểm tra tại **Docker host**:

```bash
curl -i http://127.0.0.1:8096/live
curl -i http://127.0.0.1:8096/ready
curl -i http://127.0.0.1:8096/version

compose port api 8000
compose --profile test run --rm smoke
```

Kết quả mong đợi:

| Phép kiểm tra | Kết quả khi baseline khỏe |
|---|---|
| `/live` | 200, process running. |
| `/ready` | 200, `ready=true`, `reason=ready`. |
| `/version` | `rev=baseline`. |
| `compose port api 8000` | `127.0.0.1:8096`, hoặc port đã thay trong env. |
| `compose --profile test run --rm smoke` | In `SMOKE_PASS rev=baseline`, exit 0. |
| `compose ps --all` | `api` và `cache` running/healthy; smoke one-shot được xóa sau `--rm`. |

### 6.3. Kiểm tra network và named volume

```bash
compose exec api python -c 'import socket; print(socket.getaddrinfo("cache", 6379)[0][4])'
compose exec cache redis-cli PING

curl -i http://127.0.0.1:8096/counter
compose exec cache redis-cli GET lab:count
```

`getaddrinfo("cache",6379)` trả địa chỉ được Docker DNS phân giải **trong container API**. Địa chỉ có thể thay sau recreate; **không chép IP đó vào environment hay /etc/hosts**. `redis-cli PING` trả PONG, và counter tăng trong `cache_data`.

**Đầu ra `GET lab:count` không mặc nhiên là 1** nếu volume đã dùng từ lần thực hành trước. Không dùng `down --volumes` chỉ để ép con số về 1; ghi lại baseline thực tế.

## 7. Nguyên tắc điều tra một lỗi có chủ đích

Trước mỗi lỗi:

1. **Giả thuyết:** lỗi nằm ở DNS, host port, filesystem hay startup dependency?
2. **Kỳ vọng âm tính:** lệnh hoặc endpoint nào phải thất bại, mã thoát/HTTP status nào thường thấy?
3. **Thực thi trong project lab:** chỉ ghép một fault override; xác định liệu cần recreate hay chỉ start service tùy chọn.
4. **Quan sát khách quan:** `config`, `ps --all`, `logs`, HTTP response, kiểm tra DNS/port/mount.
5. **Sửa đúng gốc:** không hard-code IP, không chmod 777, không reset volume hoặc tăng timeout vô hạn.
6. **Kiểm tra dương tính sau sửa:** health và smoke pass, log rõ, dữ liệu Redis vẫn có.
7. **Ghi kết quả:** thời điểm, bộ `-f`, expected/actual, root cause, corrective action, prevention.

### Thang bằng chứng

| Bằng chứng | Nói được điều gì | Không được suy ra |
|---|---|---|
| `compose config --quiet` PASS | YAML/merge/interpolation hợp lệ. | Host port trống, DNS đúng hay file mount ghi được. |
| `compose ps --all` | Trạng thái lifecycle của container. | Tất cả nghiệp vụ đang đúng. |
| `/live` 200 | Process API đang phục vụ HTTP. | Redis đã ready. |
| `/ready` 503, reason DNS | API không phân giải được hostname đang dùng. | Docker DNS toàn host hỏng; có thể chỉ sai giá trị. |
| Error bind port | Một service không publish được host port. | Cổng trong Docker network cũng lỗi. |
| Traceback `Read-only file system` | Process không ghi được ở mount/path cụ thể. | Cần chmod rộng hoặc chạy privileged. |
| `service_started` | Container dependency đã start. | App bên trong dependency nhận kết nối. |
| Smoke PASS | Những assertion được chọn đúng tại thời điểm kiểm tra. | Mọi giao dịch, secrets và dữ liệu production đều an toàn. |

## 8. Lỗi 1 — sai DNS service name

### 8.1. faults/dns.yaml

Tạo file:

```yaml
services:
  api:
    environment:
      REDIS_HOST: cache-does-not-exist.invalid
```

`cache-does-not-exist.invalid` được chọn cố ý: `.invalid` là một miền dành cho tên không hợp lệ; container sẽ không tìm thấy Redis tại đây. Compose vẫn có service `cache`, network vẫn tồn tại, Redis có thể healthy. **Chỉ giá trị hostname API dùng để kết nối bị sai**.

### 8.2. Kích hoạt trên API, giữ Redis nguyên trạng

Khi baseline vẫn đang chạy:

```bash
compose -f faults/dns.yaml config --quiet

compose -f faults/dns.yaml \
  up -d --no-deps --force-recreate api
```

Ý nghĩa:

- `-f faults/dns.yaml` **thêm một lớp override cuối**.
- `--force-recreate api` bảo đảm API nhận environment mới; không dùng `restart api` vì restart không áp thay đổi environment container.
- `--no-deps` giữ Redis baseline, tránh làm thay dependency ngoài mục tiêu.
- `config` hợp lệ không có nghĩa hostname DNS là một service có thật.

### 8.3. Quan sát và phân loại

```bash
compose -f faults/dns.yaml ps --all
compose -f faults/dns.yaml logs --tail=80 api
curl -i http://127.0.0.1:8096/live
curl -i http://127.0.0.1:8096/ready
```

Thông thường `/live` vẫn 200, `/ready` trả 503:

```json
{"ready": false, "reason": "dns_resolution_failed"}
```

Kết quả kiểm tra trong đúng namespace của API:

```bash
compose -f faults/dns.yaml \
  exec api python -c 'import socket; print(socket.getaddrinfo("cache", 6379)[0][4])'

compose -f faults/dns.yaml \
  exec api python -c 'import socket; socket.getaddrinfo("cache-does-not-exist.invalid", 6379)'
```

Lệnh đầu thành công nếu API và Redis cùng backend network. Lệnh thứ hai **dự kiến lỗi `socket.gaierror` và exit khác 0**, cho thấy hostname được cấu hình sai. Lệnh `compose exec cache redis-cli PING` vẫn có thể trả PONG: bản thân Redis chưa hỏng.

### 8.4. Sửa và kiểm chứng

Bỏ fault override và recreate API bằng model baseline:

```bash
compose up -d --no-deps --force-recreate api

curl -i http://127.0.0.1:8096/ready
compose --profile test run --rm smoke
```

Kỳ vọng `/ready` 200 và `SMOKE_PASS rev=baseline`. Có thể kiểm tra `compose config` thấy `REDIS_HOST: cache`.

**Bài học nguyên nhân gốc:** khi Compose service name là `cache`, phải dùng tên đó (hoặc alias mạng được khai báo rõ) trong ứng dụng cùng network. Không giải quyết bằng IP container cố định: IP có thể đổi khi recreate. Nếu DNS thật sự lỗi, kiểm tra containers có cùng network, custom alias, các network attach/detach và Docker context; đừng mặc định mọi lỗi `Name or service not known` là “daemon DNS hỏng”.

### 8.5. Biến thể bài tập

Hãy thử đổi `REDIS_HOST=localhost` và dự đoán kết quả. `localhost` từ API container không phải Redis. `getaddrinfo("localhost")` thường **thành công**, nhưng TCP 6379 có thể bị `connection refused`. Lúc đó `/ready` sẽ trả `connect_or_response_failed`, **khác loại lỗi DNS**. Đây là cách phân biệt “hostname phân giải được nhưng đích không lắng nghe” với “không phân giải được tên”.

## 9. Lỗi 2 — xung đột host port

Lỗi cổng thường có hai dạng:

- **Host port conflict:** hai container hoặc process host muốn bind cùng IP/protocol/port.
- **Sai nơi dùng port:** container A gọi `localhost:8096` thay vì `api:8000`, hoặc API service chưa lắng nghe bên trong container.

Ở bài này ta cố tình tạo **host port conflict**, không sửa network/Redis.

### 9.1. faults/port.yaml

```yaml
services:
  port_holder:
    image: python:3.12-alpine
    profiles: ["port-fault"]
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    ports:
      - "127.0.0.1:${API_PORT:-8096}:8000"
    networks:
      - frontend_net
```

`port_holder` là một web container thử nghiệm khác cũng muốn chiếm **chính host port của API**. Profile `port-fault` bảo đảm nó **không start mặc định** khi chạy baseline. Không publish port 6379 của Redis và không sử dụng dữ liệu thật.

### 9.2. Gây lỗi trong khi API baseline đang giữ cổng

Trước hết xác nhận API baseline healthy và port của nó:

```bash
compose port api 8000
curl -i http://127.0.0.1:8096/ready
```

Sau đó cố start **chỉ** `port_holder`:

```bash
compose -f faults/port.yaml --profile port-fault \
  config --quiet

compose -f faults/port.yaml --profile port-fault \
  up -d port_holder
```

Khi API vẫn đang bind 8096, lệnh thứ hai **dự kiến thất bại** vì không thể publish trùng IP:port. Docker có thể báo thông điệp như `port is already allocated` hoặc `bind: address already in use`; câu chữ thay đổi theo Engine/OS. **Một negative test PASS khi lỗi đúng dự kiến**, không phải khi CLI trả mã 0.

Nếu `port_holder` bất ngờ start được, không vội kết luận Docker đang sai. Có thể baseline API không giữ port, biến `API_PORT` bị ghi đè, Docker context khác, hoặc port binding không trùng đúng address/protocol. Kiểm tra **cấu hình hiệu lực và container đang chạy** thay vì đoán.

### 9.3. Kiểm tra ai đang sở hữu host port

```bash
compose ps --all
compose port api 8000

compose -f faults/port.yaml --profile port-fault ps --all

docker ps --format '{{.Names}}  {{.Ports}}'
```

Nếu kiểm tra thêm socket host:

```bash
# Chạy trên chính Docker daemon host Linux, không phải bắt buộc trên laptop:
ss -ltn
```

Có thể dùng `lsof -iTCP:8096 -sTCP:LISTEN` nếu host hỗ trợ. Trên Docker Desktop/VM và Docker remote context, process proxy/port forwarding có thể nằm ở lớp khác; **không chỉ nhìn `ss` trên laptop** rồi kết luận daemon host port trống.

### 9.4. Sửa lỗi mà không giết process khác

Trong lab, ta không cần sửa API hoặc đổi Redis network. Dừng/xóa service thử nghiệm:

```bash
compose -f faults/port.yaml --profile port-fault \
  rm -sf port_holder

compose ps --all
curl -i http://127.0.0.1:8096/ready
compose --profile test run --rm smoke
```

`rm -sf` nhắm **đích danh port_holder** của project lab; không sử dụng `docker rm -f` trên container không rõ owner. Với production, hãy chọn một port trống **đã được duyệt**, thay host port và proxy/ingress mapping tương ứng hoặc dùng một gateway duy nhất. Đừng kill ngẫu nhiên PID đang chiếm cổng: nó có thể phục vụ ứng dụng khác.

### 9.5. Bẫy merge khi sửa ports

Nếu base có `ports: ["8096:8000"]`, một override chỉ thêm `ports: ["8097:8000"]` **không mặc nhiên xóa mapping cũ**. Compose có quy tắc merge riêng cho port entries; model cuối có thể giữ **cả hai mapping**. Vì vậy, bài lab thiết kế base **không publish port**, chỉ `overlays/local.yaml` thêm một mapping được kiểm soát.

**Hãy luôn xem `docker compose ... config` trước khi deploy**, đặc biệt khi đổi `-f` hoặc muốn loại một port khỏi môi trường CI/production. Project name khác nhau giúp namespace container/network/volume, **không namespace host IP:port**.

## 10. Lỗi 3 — không ghi được tệp do bind mount read-only

Một API có thể exit ngay khi start dù source code và image không lỗi, vì nó cần ghi file log/session/upload ở một mount không có quyền ghi. Trên Linux native, UID/GID và SELinux có thể ảnh hưởng; trên Docker Desktop còn có file sharing/VM. Để lab **tái lập được trên nhiều môi trường**, ta dùng một mount `read_only: true` thay vì yêu cầu mọi người `chmod` tệp trên host.

### 10.1. faults/readonly.yaml

Đầu tiên bảo đảm thư mục `./logs` đã tồn tại trên host và là thư mục **lab trống** (không chứa dữ liệu thật). Tạo fault override:

```yaml
services:
  api:
    volumes:
      - type: bind
        source: ./logs
        target: /var/log/lesson
        read_only: true
        bind:
          create_host_path: false
```

Trong base, API đã mount named volume `api_logs` vào **cùng target** `/var/log/lesson`. Compose merge các volume entries theo **container target**; override này sẽ thay đích mount hiệu lực bằng bind mount read-only. Vì file override được ghép sau base, `./logs` vẫn giải quyết tương đối theo **thư mục của `compose.yaml` đầu tiên**.

**Không sửa cả directory `app` hoặc named volume thật để tạo lỗi.** Cấu hình này chỉ thay một mount trong project demo.

### 10.2. Gây lỗi và quan sát

```bash
compose -f faults/readonly.yaml config --quiet
compose -f faults/readonly.yaml config

compose -f faults/readonly.yaml \
  up -d --no-deps --force-recreate api

compose -f faults/readonly.yaml ps --all
compose -f faults/readonly.yaml logs --tail=100 api
```

Lệnh `up -d` có thể trả về trước khi process API exit; **mã 0 của `up -d` không bảo đảm app chạy được**. Vì Python gọi `open(LOG_PATH,"a")` trước khi mở HTTP server, log thường có lỗi tương tự:

```text
OSError: [Errno 30] Read-only file system: '/var/log/lesson/startup.log'
```

Tên exception có thể là `OSError`/`PermissionError` tùy kiểu lỗi và kernel. Điều quan trọng là **thấy syscall/path không ghi được và mount hiệu lực read-only**, không dựa vào đúng một chuỗi thông báo.

### 10.3. Chẩn đoán đúng lớp

Kiểm tra mô hình hiệu lực ở `compose -f faults/readonly.yaml config`:

- `api.volumes` phải thấy target `/var/log/lesson`, source tương ứng `./logs` ở host và thuộc tính read-only.
- Nếu vẫn thấy `api_logs` ở target đó, kiểm tra thứ tự `-f` và cách merge thực tế; không suy đoán.
- Không bị đánh lừa bởi `app/server.py` đã read-only ở `/app`: ứng dụng **đọc** code từ `/app` bình thường, nhưng cần **ghi** log ở `/var/log/lesson`.
- Nếu container exit, `compose exec api` không chạy được; dùng `ps --all` và `logs api` trước.

Có thể dùng một container thử nghiệm one-shot với đúng mount lỗi, **chỉ trong lab**:

```bash
compose -f faults/readonly.yaml \
  run --rm --no-deps --entrypoint sh api \
  -c 'id; ls -ld /var/log/lesson; touch /var/log/lesson/probe'
```

Lệnh `touch` **dự kiến thất bại** trên mount read-only và in lỗi; đây là một phép thử ghi, nên chỉ chạy trên thư mục lab. `run` mặc định không publish host port của service, giúp tránh tranh cổng khi container API khác tồn tại; `--no-deps` không tự start Redis khi chỉ muốn kiểm tra filesystem.

### 10.4. Sửa đúng nguyên nhân

Bỏ fault override, để API quay lại named log volume writable:

```bash
compose up -d --no-deps --force-recreate api

compose ps --all
compose logs --tail=80 api
curl -i http://127.0.0.1:8096/ready
compose --profile test run --rm smoke
```

**Không chữa mount read-only bằng `chmod 777`**: container mount là read-only thì đổi mode file không khiến filesystem có thể ghi. Thao tác đúng là sửa cấu hình mount và thiết kế writable path được phép.

### 10.5. Biến thể thực tế: UID/GID và permissions

Nếu mount **được phép ghi** nhưng user của container không có quyền trên host path:

```bash
# Chỉ chạy khi API đang hoạt động:
compose exec api id
compose exec api sh -c 'ls -ld /var/log/lesson; ls -l /var/log/lesson'
```

Phân tích:

| Dấu hiệu | Có thể do | Hướng sửa |
|---|---|---|
| `Read-only file system` | Mount `:ro` / `read_only: true`, root filesystem read-only. | Dùng mount writable cho path cần ghi; không mở rộng quyền toàn filesystem. |
| `Permission denied` trên writable bind | UID/GID, ACL, host filesystem sharing, SELinux/AppArmor. | Kiểm tra user/group, owner/mode và chính sách host cụ thể. |
| Tạo file được trên host, không tạo được trong container | Container chạy user khác, userns/rootless, bind sharing hoặc LSM. | Thiết kế ownership/ACL phù hợp và xác minh với user của process. |
| File log chiếm hết disk | Dung lượng volume/filesystem, inode hoặc log retention. | Kiểm tra capacity, rotation, backup và data owner; không prune toàn host. |
| Bind source path không tồn tại | Sai đường dẫn base hay source thiếu. | `config` + host path; không để Compose tự tạo thư mục sai. |

Trong ứng dụng thật, ưu tiên chạy process **non-root**, cấp ownership và write permissions tối thiểu cho đúng thư mục. Không tự `chown -R` một data mount dùng chung nhiều service; có thể phá quyền của database. Với SELinux, giải pháp context labeling cần được đánh giá theo host policy, không tắt SELinux chỉ để chạy Compose.

## 11. Lỗi 4 — dependency đã started nhưng chưa ready

Một service Redis **running** nghĩa là container process đã được start, **không có nghĩa Redis đã mở cổng và sẵn sàng trả PING**. Việc phụ thuộc vào `service_started` thay cho `service_healthy` dễ tạo lỗi ngẫu nhiên khi startup chậm, khởi tạo dữ liệu hoặc migrate schema.

### 11.1. faults/startup.yaml

```yaml
services:
  cache:
    command:
      - sh
      - -ec
      - "sleep 18; exec docker-entrypoint.sh redis-server --appendonly yes"

  api:
    depends_on:
      cache:
        condition: service_started
```

Giải thích:

- Redis image khởi chạy một shell `sleep 18` **trước khi thực sự start Redis**. Container `cache` có thể `running` trong khi Redis port 6379 chưa nhận kết nối.
- `exec docker-entrypoint.sh redis-server --appendonly yes` gọi lại entrypoint chuẩn của Redis image sau khi chờ, giúp giữ cách setup user/permissions thông thường của image khi start Redis. Đây là **mẹo tạo trễ trong lab**, không dùng sleep vô cớ ở production.
- Override làm `api.depends_on.cache.condition` chuyển từ `service_healthy` sang `service_started`. API vì thế có thể start khi Redis chưa ready.
- Redis vẫn có healthcheck PING, nên ta có thể quan sát từ trạng thái `starting/unhealthy` đến `healthy`.

### 11.2. Tái tạo startup race từ trạng thái dừng

Để kết quả rõ, chạy sau khi đã sửa xong ba lỗi trước. **Chỉ với project lab**:

```bash
compose down

compose -f faults/startup.yaml config --quiet
compose -f faults/startup.yaml up -d

compose -f faults/startup.yaml ps --all
```

`down` ở đây dừng/xóa container/network nhưng **giữ hai named volumes `cache_data` và `api_logs`**. Không thêm `--volumes`. Nó chỉ dùng trong lab để ép dependency trải qua một lần startup mới; không thực hiện tương tự trên service thật mà thiếu maintenance window.

### 11.3. Quan sát hai endpoint qua thời gian

Ngay sau `up -d`, tại Docker host chạy vòng probe hữu hạn:

```bash
for i in $(seq 1 30); do
  live="$(curl -s --connect-timeout 1 --max-time 2 \
    -o /dev/null -w '%{http_code}' \
    http://127.0.0.1:8096/live 2>/dev/null || true)"
  ready="$(curl -s --connect-timeout 1 --max-time 2 \
    -o /dev/null -w '%{http_code}' \
    http://127.0.0.1:8096/ready 2>/dev/null || true)"
  printf 'probe=%02d live=%s ready=%s\n' "$i" "$live" "$ready"
  sleep 1
done
```

Quan sát kỳ vọng (tùy tốc độ host và thời điểm bắt đầu):

- Rất sớm có thể thấy `000` vì API HTTP chưa bind; `000` là giá trị `curl` khi **không nhận HTTP status**, không phải status code chuẩn.
- Khi API đã start nhưng Redis còn `sleep`: `live=200`, `ready=503`, body `reason=connect_or_response_failed` vì DNS `cache` đã phân giải nhưng Redis chưa lắng nghe.
- Sau khoảng thời gian chờ và khởi tạo Redis: `ready=200`; Redis healthcheck và API healthcheck tiến tới healthy.

Xem logs:

```bash
compose -f faults/startup.yaml ps --all
compose -f faults/startup.yaml logs --timestamps --tail=120 cache api

curl -i http://127.0.0.1:8096/ready
```

**Nếu bạn chỉ kịp thấy 200**, không có nghĩa race condition không tồn tại. Có thể vòng probe bắt đầu quá muộn hoặc máy quá nhanh. Lặp trên project lab sau `down`, giữ trễ ở mức hợp lý; không tăng `sleep` vô hạn hay tạo load trên host chia sẻ.

### 11.4. Sửa bằng readiness và ứng dụng chịu lỗi

Đưa model về baseline để API chờ cache healthy ở startup:

```bash
compose -f faults/startup.yaml down

compose config --quiet
compose up -d
compose ps --all
compose --profile test run --rm smoke
```

`depends_on: condition: service_healthy` giúp hạn chế startup race **lúc Compose điều phối khởi động**. Nhưng nó **không bảo đảm Redis luôn healthy về sau** và không làm application có khả năng reconnect tự động. Ở production cần:

- Healthcheck gắn với **khả năng phục vụ yêu cầu cần thiết**, không chỉ process existence.
- Ứng dụng có **retry/backoff hữu hạn, timeout, connection pool reconnect, idempotency** khi dependency gián đoạn.
- Migrations có kế hoạch riêng (ví dụ job one-shot `service_completed_successfully` khi hỗ trợ), schema version và rollback.
- Monitoring dependency health, error rate và phân biệt startup failure với runtime outage.
- Không tăng sleep tùy tiện để “hết race”; ngủ cố định vừa có thể thiếu khi chậm vừa lãng phí khi nhanh.

### 11.5. Service healthy không thay kiểm thử nghiệp vụ

Một Redis PING thành công không chứng minh database keyspace, ACL, persistence AOF hoặc dung lượng disk phù hợp. Một web healthcheck 200 không chứng minh tất cả API, job nền và queue consumer hoạt động. Vì vậy, sau khi sửa `depends_on`, vẫn cần **smoke test, logs và metrics**.

## 12. Tổng hợp bốn lỗi trong một cây quyết định

```mermaid
flowchart TD
    A["Client gọi API thất bại"] --> B{"API container running?"}
    B -->|"Không"| C["ps --all + logs api"]
    C --> D{"Log lỗi ghi tệp/mount?"}
    D -->|"Có"| E["config volumes, RO, UID/GID, mount source"]
    D -->|"Không"| F["Port binding, process crash, image, secrets"]
    B -->|"Có"| G{"Host curl có nhận HTTP?"}
    G -->|"Không"| H["compose port; host port conflict; daemon context"]
    G -->|"Có"| I{"GET /ready = 200?"}
    I -->|"Có"| J["Chạy smoke + kiểm tra nghiệp vụ/metrics"]
    I -->|"Không"| K{"reason = dns_resolution_failed?"}
    K -->|"Có"| L["REDIS_HOST, Docker DNS, cùng network?"]
    K -->|"Không"| M["Check cache PING, TCP, readiness timeline"]
    M --> N{"cache started nhưng chưa healthy?"}
    N -->|"Có"| O["depends_on service_healthy + app retry"]
    N -->|"Không"| P["DB lỗi thực, credentials, ACL, network, disk"]
```

Một lỗi có thể kéo theo lỗi khác. Ví dụ: API không ghi được log thì không mở HTTP; lúc đó `curl` báo không kết nối, nhưng **root cause là filesystem**, không phải published port. Vì vậy, thứ tự triage nên bắt đầu từ **container lifecycle và log**, rồi mới đến network và dependency.

### Bộ lệnh triage chuẩn

```bash
docker context show
compose config --quiet
compose ps --all
compose logs --timestamps --tail=100 api cache
compose port api 8000
compose exec cache redis-cli PING

curl -i http://127.0.0.1:8096/live
curl -i http://127.0.0.1:8096/ready
```

Nếu API exit, `compose exec api` không dùng được; đọc `logs` hoặc dùng one-shot diagnostic `run --rm --no-deps` đúng model. Nếu Redis không chạy, `exec cache` không dùng được; dùng `ps/logs` trước. Đừng tự động restart mọi container trước khi lấy bằng chứng.

## 13. Đừng nhầm các lớp mạng: DNS, TCP, host port và proxy

| Tình huống | Cách gọi đúng | Lỗi thường gặp |
|---|---|---|
| API → Redis trong Compose | `cache:6379` trên backend network | Dùng `localhost:6379` trong API, trỏ về chính API container. |
| Smoke → API | `http://api:8000` trên frontend network | Dùng `127.0.0.1:8096`, trong smoke đó là localhost của smoke. |
| Docker host → API của lab | `http://127.0.0.1:8096` qua published port | Quên file `overlays/local.yaml` hoặc host port bị chiếm. |
| Laptop → remote Docker Engine | Địa chỉ/đường truy cập đúng tới Engine host theo policy | Dùng laptop localhost tưởng là remote host loopback. |
| Reverse proxy → API trong Compose | Upstream theo service name/network/cổng container | Dùng một IP container tĩnh, mất sau recreate. |
| Host khác ngoài mạng | Chỉ qua ingress được phê duyệt/TLS/firewall | Publish admin/Redis ra mọi interface để “test nhanh”. |

Một service name chỉ được Docker DNS nhận diện **trong các network phù hợp**. Hai container cùng project nhưng đặt ở hai network tách biệt **không mặc nhiên phân giải/kết nối được với nhau**. Tương tự, project khác nhau được namespace network mặc định; nếu cố kết nối qua external network, cần đánh giá ranh giới và bảo mật.

## 14. Quyền tệp: read-only, UID/GID, mount và secrets

Trong lab, API viết log tới `/var/log/lesson/startup.log`. Nhưng trong hệ thống thật còn:

- App cần ghi file upload, cache nội bộ, socket, PID file hoặc migration marker.
- Bind mount source từ macOS/Windows có permissions/case sensitivity khác Linux native.
- Docker rootless/userns có UID/GID mapping khác và có thể hạn chế device/mount.
- SELinux/AppArmor có thể chặn I/O dù mode bits trên file trông phù hợp.
- Named volume có owner/permissions khác thư mục host.
- `read_only: true` trên mount khác với `read_only: true` ở root filesystem của service.
- File-backed Compose secrets thường **phải chỉ đọc**, không “sửa permission” bằng việc cho tất cả process ghi.
- In secret value ra `logs`, `docker inspect` hoặc chat để kiểm tra permission là hành vi nguy hiểm.

### Cách sửa an toàn hơn chmod 777

1. Xác định process **đang chạy UID/GID nào** bằng `id` hoặc Docker config.
2. Xác định path thực sự được mount từ đâu và mount có read-only không.
3. Kiểm tra owner/mode/ACL/LSM trên **Docker daemon host**, không chỉ máy chạy CLI.
4. Cấp quyền tối thiểu cho đúng user và directory, không áp `chmod -R 777` trên dữ liệu.
5. Tách path writable (`/var/log/lesson`) khỏi source code read-only (`/app`).
6. Với secrets, dùng secret manager/file-backed secret được phân quyền; không cho process ghi đè token.
7. Recreate đúng service để áp cấu hình mount nếu cần; `restart` không luôn áp model YAML mới.
8. Chạy health/smoke sau sửa và quan sát log/volume data.

**Đặc biệt:** Lệnh `docker compose config` có thể hiển thị source path và environment đã nội suy. Trên hệ thống thật, không upload đầy đủ output nếu có credential hoặc metadata nhạy cảm.

## 15. Dependency readiness và chiến lược phục hồi

Một lỗi dependency thường được nhầm là “Docker Compose chạy sai thứ tự”. Thực ra có nhiều tầng:

1. Container database **được tạo**.
2. Process database **được start**.
3. Database **lắng nghe cổng TCP**.
4. Database **có thể xác thực/nhận truy vấn**.
5. Database **có schema/data và migration phù hợp**.
6. App **có thể thực hiện nghiệp vụ** với DB, kể cả sau reconnect.

`service_started` mới xử lý điều kiện 2. `service_healthy` dựa vào **healthcheck do người viết định nghĩa**, có thể chỉ kiểm tra 3 hoặc 4. Nó không tự bảo đảm 5–6.

### Mẫu readiness có nghĩa

- Redis lab: `redis-cli PING` và API `/ready` dựa trên kết nối Redis.
- PostgreSQL: `pg_isready` kiểm tra DB chấp nhận kết nối, **không chắc schema/migration đã đúng**.
- API: endpoint sẵn sàng phục vụ request đại diện, có timeout, không tạo side effects.
- Worker: kiểm tra kết nối broker, trạng thái subscription và dependencies cần thiết theo nghiệp vụ.
- One-shot migration: kiểm tra job completion và schema version; không chạy đồng thời với nhiều instance không có locking.

### Khi service hỏng sau startup

`depends_on` không liên tục theo dõi để tự restart downstream mỗi khi Redis unhealthy. Restart policy container thường phản ứng việc process exit, **không tự restart chỉ vì healthcheck chuyển unhealthy**. Ứng dụng cần xử lý dependency disconnect, retry/backoff, circuit breaker và observability. Nếu cần HA, load balancing/replication và data failover phải được thiết kế ngoài việc đặt thêm `depends_on`.

## 16. Dùng mô hình lỗi như một bài kiểm thử CI có kiểm soát

Mỗi fault case nên có **precondition, negative assertion, recovery assertion**; không chỉ “mở browser thấy đỏ”.

| Case | Precondition | Negative assertion | Recovery assertion |
|---|---|---|---|
| DNS | Redis healthy, API baseline ready | DNS override: `/live` 200, `/ready` 503 + `dns_resolution_failed` | Bỏ override: `/ready` 200, smoke PASS. |
| Port | API đang giữ host port | Start port_holder trả nonzero với bind conflict; API không bị phá | Xóa port_holder, API và smoke PASS. |
| Read-only | API boot ghi log được | RO override: API exit/log lỗi read-only | Bỏ override: API healthy, log mount writable. |
| Startup | Cache tắt, project lab sạch về container | `service_started` + Redis delay: có thời điểm live 200/ready 503 | Baseline `service_healthy` + smoke PASS. |

### Ví dụ khung CI baseline không publish host port

Trong CI dùng **chỉ file base `compose.yaml`**, không ghép `overlays/local.yaml`. Smoke test truy cập `api:8000` trên network, nên không cần host port cố định:

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${CI_JOB_ID:?CI_JOB_ID_is_required}"
PROJECT="fault-ci-${CI_JOB_ID}"

compose_ci() {
  docker compose \
    --env-file ./env/lab.env \
    -p "$PROJECT" \
    -f compose.yaml \
    "$@"
}

cleanup() {
  result=$?
  compose_ci --profile test ps --all || true
  compose_ci --profile test logs --no-color --tail=100 api cache || true
  compose_ci --profile test down || true
  exit "$result"
}
trap cleanup EXIT

compose_ci config --quiet
compose_ci up -d
compose_ci --profile test run --rm smoke
echo "CPU_COMPOSE_BASELINE_PASS"
```

**Khung script này không phải pipeline production hoàn chỉnh.** `CI_JOB_ID` phải được chuẩn hóa thành ký tự hợp lệ cho Compose project name; runner có thể bị kill nên cleanup bổ sung phải do CI infrastructure quản lý. Trong CI thật, dùng image/test data riêng, secret test scoped và timeout cho job. Đừng mang dữ liệu Redis production vào fault injection.

### Không lạm dụng expected failure

Nếu chạy một lệnh được dự đoán sẽ fail, CI nên ghi **đúng nguyên nhân**; không viết `docker compose up ... || true` rồi đánh dấu PASS vô điều kiện. Một cách diễn đạt kiểm thử chuẩn:

```bash
# Ý tưởng, không chạy ngoài project lab:
if compose -f faults/port.yaml --profile port-fault up -d port_holder; then
  echo "FAULT_NOT_REPRODUCED: expected bind conflict" >&2
  exit 1
else
  echo "EXPECTED_FAILURE_OBSERVED: investigate port evidence"
fi
```

Sau nhánh `else`, vẫn phải **xác nhận loại lỗi** bằng `ps/logs` và thông báo Docker, rồi phục hồi project. Nonzero có thể do registry hết quyền, image pull thất bại hoặc host hết disk — **không phải mọi nonzero đều chứng minh port conflict**.

## 17. Runbook thao tác tổng hợp và cách ghi kết quả

Một nhóm trực ca có thể dùng mẫu:

```text
CASE_ID             : DNS | PORT | READONLY | DEPENDENCY
PROJECT             : integrated-fault-lab
DOCKER_CONTEXT      : <context thật>
COMPOSE_FILES       : compose.yaml + overlays/local.yaml + <fault file>
TIME_STARTED        : <timestamp thật>
BASELINE_STATE      : <ps/ready/smoke output không nhạy cảm>
EXPECTED_FAILURE    : <mã/triệu chứng>
ACTUAL_FAILURE      : <quan sát thực>
ROOT_CAUSE          : <DNS / publish port / mount / readiness>
REPAIR              : <bước sửa được phê duyệt>
RECOVERY_ASSERTIONS : <health/ready/smoke/data>
DATA_IMPACT         : <đã ghi / không có ghi / chưa xác định>
NEXT_ACTION         : <owner + evidence>
```

Không ghi password, token, private key, full `docker inspect` chứa secrets hoặc dữ liệu cá nhân vào report. Nếu thao tác vào môi trường thật, thêm incident/change ID và người phê duyệt từ hệ thống vận hành, không tạo ticket giả.

### Các câu hỏi quyết định trước khi sửa

1. **Có chắc đúng host/project?** `docker context show`, `-p` và `-f`.
2. **Thao tác có làm gián đoạn?** `up --force-recreate`, `restart`, `down` có thể cắt request.
3. **Dữ liệu có thuộc phạm vi?** Named volume Redis/DB không nên bị xóa để sửa DNS/port.
4. **Có bằng chứng nguyên nhân?** Traceback, network DNS, cổng host hoặc timeline readiness.
5. **Có phương án quay lại?** Lệnh baseline, cấu hình trước lỗi và smoke test.
6. **Ai phải phê duyệt nếu là production?** Service/platform/data owner theo quy trình tổ chức.
7. **Khi nào dừng?** Sai context, dữ liệu chưa backup, thiếu quyền, test lỗi ngoài dự kiến.

## 18. Những bẫy đặc thù nền tảng và Compose CLI

### 18.1. Docker Desktop, WSL2 và remote Engine

- Published `127.0.0.1` là trên **Docker daemon host/VM**; Docker Desktop có lớp chuyển tiếp cổng riêng. Khi dùng remote context, laptop localhost không phải remote host.
- Bind source `./logs` thuộc môi trường file sharing của Engine. Trên Docker Desktop, quyền POSIX và file metadata có thể được ánh xạ khác Linux native; dùng **read-only mount** làm negative test dễ tái tạo hơn.
- Một số lệnh host `ss`/`lsof`/`netstat` không có ở Windows/macOS mặc định, hoặc kết quả chỉ phản ánh laptop, không phản ánh daemon.
- Trên Windows containers mode, image `python:3.12-alpine`/`redis:7-alpine` của lab **không chạy theo mô hình Linux devices/filesystem tương ứng**.
- Nếu Docker Engine rootless, file permissions và network/port behavior có thể chịu thêm user namespace/cgroup restrictions.

### 18.2. Thứ tự -f và merge

Một lỗi có thể chỉ xuất hiện khi ghép khác thứ tự:

```bash
compose -f faults/dns.yaml config
```

Lệnh này áp **base → local → fault DNS**. Đảo thành fault trước base có thể khiến `REDIS_HOST: cache` trong base ghi đè lại lỗi. Tương tự, nếu chỉ xem file `faults/readonly.yaml` mà không chạy `config` sau merge, bạn có thể không biết named volume cùng target đã bị thay thế hay chưa.

**Không coi việc bỏ `ports` khỏi một override là thao tác xóa port đã có ở base.** Những trường list/mapping có quy tắc merge riêng. Hãy ưu tiên base không publish host port nếu CI/production không cần.

### 18.3. CLI --wait không thay các bài kiểm thử

Nếu CLI hỗ trợ:

```bash
docker compose up --help
```

`docker compose up --wait --wait-timeout 60` có thể chờ các service đạt `running/healthy`. Nó **không tự sửa DNS**, không loại host port conflict, không cấp quyền mount, không bảo đảm rằng một dependency luôn sẵn sàng và không tự rollback khi ứng dụng lỗi. `docker compose wait` là lệnh có ngữ nghĩa khác (đợi container dừng), không phải một phương án thay `up --wait` để kiểm tra readiness.

## 19. Troubleshooting nhanh: triệu chứng và hướng xác minh

| Triệu chứng | Khả năng | Lệnh/bằng chứng |
|---|---|---|
| API healthy trước fault, `/ready` 503 sau khi sửa REDIS_HOST | Sai service name hoặc DNS/network | `compose config`; `exec api python -c socket.getaddrinfo(...)`; network membership. |
| `/ready` 503 nhưng DNS thành công | Redis port chưa lắng nghe/Redis lỗi hoặc ACL | `ps cache`, `logs cache`, `redis-cli PING`, TCP timeout. |
| `up -d` báo port allocated | Trùng host IP/protocol/port | `compose port`, `docker ps --format`, kiểm tra host socket đúng daemon. |
| `curl localhost` không kết nối dù container API healthy | Không publish port hoặc client ở sai host | `-f overlays/local.yaml`, `compose port api 8000`, Docker context. |
| API exit ngay khi startup, `/live` lỗi | File log read-only hoặc process crash | `logs api`, `config` mounts, traceback. |
| `touch /var/log/lesson/probe` bị Errno 30 | Mount read-only | Sửa mount writable, không chmod 777. |
| `Permission denied` dù `read_only:false` | UID/GID, ACL, SELinux, file sharing | `id`, `ls -ld`, host path/LSM policy. |
| Redis container running nhưng PING fail | Redis process còn delay hoặc đang khôi phục dữ liệu | `logs cache` và healthcheck. |
| API running, `/live` 200, `/ready` 503 rồi 200 | Startup race khi chỉ dùng `service_started` | Compare startup overlay vs baseline `service_healthy`. |
| `restart api` không sửa REDIS_HOST | Restart không áp environment/container config mới | `up -d --force-recreate` đúng project và model. |
| Smoke treo/chờ quá lâu | API chưa healthy, dependencies chưa ready | Kiểm tra `ps/logs`, bounded timeout, đừng retry vô hạn. |
| Redis counter “mất” sau khi đổi project | Volume namespace theo project hoặc bị xóa | Kiểm tra `-p`, named volume/backup; không xóa volume để thử. |
| CI job A và B tranh port | Cùng host port dù `-p` khác | CI dùng base không publish port hoặc unique port. |
| Model hợp lệ nhưng app không chạy | Config parsing khác runtime environment | `config` rồi `ps/logs/health/exec`. |
| Một lỗi âm tính không tái hiện | Fault file chưa được ghép, shell env khác hoặc service chưa recreate | In `config` và xác minh đúng `-f`/flags. |
| Docker DNS hoạt động nhưng request proxy 502 | Upstream routing/health ngoài lab | Kiểm tra gateway, network, readiness, không hard-code IP. |

### Một quy trình bảy bước dễ ghi nhớ

**Nhận diện project → Xem model hiệu lực → Xem lifecycle → Đọc log → Thử DNS/TCP/mount đúng lớp → Sửa nguyên nhân → Health + smoke + kiểm tra dữ liệu.**

Không mở debug/admin/Redis port ra Internet chỉ để điều tra. Không dùng `privileged: true`, mount Docker socket hoặc tắt cơ chế bảo mật để biến một negative test thành PASS.

## 20. Tiêu chí hoàn thành bài thực hành

| Tiêu chí | Đạt khi |
|---|---|
| Baseline được tái tạo | API + Redis healthy, smoke exit 0, host port chỉ xuất hiện qua local override. |
| DNS fault có bằng chứng | Sai hostname làm `/ready` 503 reason DNS, Redis vẫn healthy; bỏ override về 200. |
| Port fault có bằng chứng | Start `port_holder` bị từ chối do bind trùng port, API baseline vẫn phục vụ; cleanup không ảnh hưởng dữ liệu. |
| Read-only fault có bằng chứng | API exit vì không ghi được log ở mount read-only; sửa model và API healthy. |
| Startup fault có bằng chứng | Có giai đoạn Redis running nhưng chưa trả PING; `service_started` không đợi readiness; baseline healthy gate khắc phục startup race. |
| Không làm mất dữ liệu | Key Redis `lab:count` giữ qua recreate/down thông thường trong cùng project. |
| Chẩn đoán đúng lớp | Không nhầm Docker DNS vs connection failure, port host vs internal, file mode vs read-only mount. |
| Bảo mật thao tác | Không dùng production credentials, không `down --volumes`, không chmod rộng/privileged hoặc kill process khác. |
| Hậu kiểm | `config --quiet`, `ps --all`, `/ready`, smoke và log đạt lại baseline. |
| Báo cáo rõ | Có expected/actual/root cause/fix/prevention và ghi nhận môi trường/Compose flags. |

## 21. Bài tập tăng dần và câu hỏi tự kiểm tra

**Bài 1 — Tự dựng baseline.** Dựng `cache` và `api` từ `compose.yaml` cùng `overlays/local.yaml`. Ghi chính xác output `config --quiet`, `ps --all`, `/ready` và smoke.

**Bài 2 — DNS đúng/sai.** Sửa hostname thành `cache-does-not-exist.invalid`. Vì sao Redis PING trong cache container vẫn thành công nhưng API readiness thất bại?

**Bài 3 — DNS vs localhost.** Thay `REDIS_HOST=localhost`. Vì sao lần này `getaddrinfo` có thể thành công nhưng TCP lại lỗi? Phân biệt hai mã reason của `/ready`.

**Bài 4 — Docker DNS scope.** Tách API khỏi `backend_net` bằng một override thử nghiệm. Kết quả khác gì so với DNS typo? Làm sao xác minh network membership mà không hard-code container IP?

**Bài 5 — Environment cần recreate.** Vì sao `restart api` không đủ để áp giá trị `REDIS_HOST` đã sửa trong Compose model? Nêu cách recreate có phạm vi chỉ API.

**Bài 6 — Service vs host port.** Từ smoke container, tại sao phải gọi `http://api:8000` thay vì `http://localhost:8096`?

**Bài 7 — Port conflict.** Bật `port_holder` cùng host port API. Có thể dùng `--scale api=2` để giải quyết xung đột đó không? Tại sao cần ingress/load balancer nếu muốn nhiều replica?

**Bài 8 — Tìm chủ cổng.** So sánh `compose port api 8000` với `docker ps --format` và `ss -ltn`. Trên remote Engine, kiểm tra `ss` phải thực hiện ở host nào?

**Bài 9 — Merge ports.** Giả sử một override thêm port 8097 trong khi mapping 8096 vẫn ở base. Vì sao không được đoán rằng 8096 sẽ biến mất? Kiểm tra model hiệu lực thế nào?

**Bài 10 — Read-only.** Gây lỗi ở `/var/log/lesson` rồi xem traceback. Vì sao `chmod 777` không sửa được mount `read_only: true`?

**Bài 11 — UID/GID.** Process trong container chạy UID 10001, host bind directory thuộc UID khác và mode 0755. Hãy dự đoán khả năng ghi, cách xem `id`/`ls -ld` và cách cấp quyền tối thiểu.

**Bài 12 — Named volume.** Tại sao log named volume `api_logs` writable trong baseline nhưng bind mount read-only ở cùng target làm app exit? Liên hệ quy tắc merge theo mount target.

**Bài 13 — Startup race.** Bật `faults/startup.yaml`. Trong 18 giây đầu, cache `running` nhưng API `/ready` 503 có thể xuất hiện. Điều này chứng minh giới hạn nào của `service_started`?

**Bài 14 — service_healthy.** Đưa về baseline với condition `service_healthy`. Healthcheck Redis PING bảo đảm những điều gì, và chưa bảo đảm schema/data/service ổn định điều gì?

**Bài 15 — Retry/backoff.** Nếu Redis đã healthy rồi chết sau 10 phút, `depends_on` có tự restart hoặc reconnect API không? Ứng dụng nên có cơ chế nào?

**Bài 16 — Không dùng sleep cố định.** Tại sao đặt `sleep 30` trước mọi lần start API không phải giải pháp vững chắc cho dependency readiness?

**Bài 17 — Zero downtime.** Tại sao `up -d` có thể recreate API và tạo khoảng gián đoạn? `up --wait` giúp gì và còn thiếu gì để bảo đảm availability cao?

**Bài 18 — Data safety.** Tăng Redis counter rồi chạy bốn fault cases. Những thao tác nào giữ volume? Vì sao không cần `down --volumes` khi sửa DNS, port hoặc read-only?

**Bài 19 — CI negative tests.** Thiết kế assert cho bốn fault. Làm sao tránh `|| true` khiến mọi lỗi bất kỳ bị coi là expected failure?

**Bài 20 — Platform differences.** Với Docker Desktop/WSL2 và remote Docker Engine, những gì khác về host port, bind mounts và lệnh `ss`? Phải nhận diện Docker context bằng cách nào?

**Bài 21 — Secrets.** Một người đề xuất thêm password Redis vào `env/lab.env` rồi gửi output `docker compose config` cho nhóm debug. Rủi ro là gì? Cần quản lý secret thế nào?

**Bài 22 — Quyền và bảo mật.** Vì sao không mount Docker socket, cấp `privileged` hoặc `chmod -R 777` để chữa lỗi permissions? Đề xuất cách kiểm tra root cause an toàn hơn.

**Bài 23 — Healthcheck chất lượng.** Một API trả `/live` 200 trong lúc Redis mất kết nối. Làm sao thiết kế liveness và readiness khác nhau để tránh lặp restart không cần thiết?

**Bài 24 — Runbook.** Viết bảng cho mỗi lỗi gồm giả thuyết, bước repro, lệnh quan sát, root cause, fix, verification, rollback và người được phép thực hiện.

**Bài 25 — Dự án song song.** Hai nhóm dùng hai project names nhưng cùng `127.0.0.1:8096`. Vì sao vẫn xung đột? Cách sửa CI tốt hơn đổi project name là gì?

**Bài 26 — Bài cuối.** Giả sử `/live` không trả 200 sau khi bật read-only fault, nhưng người học nghi DNS. Hãy viết decision tree chứng minh nguyên nhân thật trước khi thay network.

### Dọn lab không xóa dữ liệu

Sau khi sửa lại baseline và xác minh smoke, nếu muốn dừng lab:

```bash
compose --profile test down
```

`down` mặc định xóa container/network của project và **giữ `cache_data` và `api_logs`**. Nếu `port_holder` còn tồn tại, xóa bằng lệnh service cụ thể trong mục 9 trước khi dọn. File `./logs` trên host cũng không tự bị Compose xóa.

**Không dùng `down --volumes` hoặc `docker volume prune` như một bước dọn lỗi.** Nếu sau này muốn xóa dữ liệu thử nghiệm, phải xác định đúng project/volume, chắc chắn không còn cần dữ liệu và tuân thủ chính sách retention. Không thực hiện trên môi trường chứa dữ liệu thật.

## 22. Tổng kết

- **Bốn lỗi có thể cùng biểu hiện “API không hoạt động”, nhưng nằm ở các lớp khác nhau:** Docker DNS, host port publishing, filesystem permissions/mount và dependency startup/readiness.
- **Một model Compose hợp lệ chưa phải runtime khỏe mạnh.** Dùng `config` để xác minh cấu hình đã merge, `ps/logs` cho lifecycle, `exec` cho DNS/TCP/filesystem, health/smoke cho hành vi.
- **Service-to-service gọi theo tên DNS trên cùng network và cổng container**, không dùng localhost hoặc IP container cố định.
- **Host port là tài nguyên của Docker host**, không namespace theo Compose project; đừng kill process khác để lấy cổng.
- **Read-only mount là ràng buộc thật**, không thể sửa bằng chmod rộng. Tách source code read-only khỏi dữ liệu/log cần ghi và kiểm tra UID/GID/LSM khi cần.
- **`service_started` không tương đương service sẵn sàng.** `service_healthy` giúp ở startup; ứng dụng vẫn cần timeout/retry/reconnect để chịu dependency lỗi về sau.
- **Mỗi negative test phải có giả thuyết, bằng chứng lỗi đúng, cách sửa và recovery assertion**; tránh coi mọi lệnh nonzero là PASS.
- **Bảo vệ dữ liệu, secrets và host:** profile/override giúp cô lập bài lab; không dùng `down --volumes`, privileged hay Docker socket để giải quyết các lỗi cơ bản.
