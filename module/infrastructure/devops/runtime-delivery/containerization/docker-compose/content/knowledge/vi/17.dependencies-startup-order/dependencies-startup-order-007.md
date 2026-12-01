# Hiểu thứ tự dừng và tác động của dependency khi thao tác từng service

## Mục tiêu và bối cảnh

Trong chương **Phụ thuộc và thứ tự chạy** của module **DEVOPS_DOCKER_COMPOSE**, ứng dụng nhiều container thường có API, worker, Redis hoặc database. API cần cache để xử lý yêu cầu; worker lại cần API để hoàn thành tác vụ. Docker Compose cho phép mô tả các quan hệ đó qua `depends_on`.

Lúc khởi động, ta quan tâm **dependency có chạy trước hay chưa**. Nhưng lúc dừng hoặc bảo trì, những câu hỏi sau còn quan trọng hơn:

- Nếu dừng Redis trước, các API và worker đang chạy sẽ bị ảnh hưởng thế nào?
- Nếu chỉ dừng worker, Compose có tự dừng API và Redis không?
- Khi gọi `docker compose restart cache`, service phụ thuộc có được restart không?
- Nếu Redis tự crash rồi được Docker Engine khởi động lại, liệu `depends_on` tự chạy lại chuỗi service?
- `stop`, `down`, `start`, `restart` và `up --no-deps` khác nhau ở điểm nào?

Sau bài học, bạn có thể:

1. Đọc dependency graph và dự đoán thứ tự **khởi động, dừng, gỡ container**.
2. Phân biệt điều kiện `service_started`, `service_healthy` và `service_completed_successfully`.
3. Hiểu tác động của `depends_on.restart: true` so với `restart:` tại cấp service.
4. Dừng hoặc restart **một service cụ thể** mà không lầm tưởng Compose tự điều phối toàn bộ hệ thống.
5. Dùng `stop_signal`, `stop_grace_period` và log để đánh giá graceful shutdown.
6. Thực hành stack ba service **Redis → Python API → Python worker** có healthcheck và named volume.
7. Thiết kế ứng dụng có retry/reconnect khi dependency không còn sẵn sàng.

**Nguyên tắc:** `depends_on` mô tả quan hệ điều phối vòng đời **do Compose thực hiện**. Nó **không thay thế** logic xử lý lỗi, retry, reconnect, hoàn tất công việc khi dừng hoặc cơ chế giám sát liên tục bên trong ứng dụng.

## 1. Xác định chiều của quan hệ phụ thuộc

Ví dụ:

~~~yaml
services:
  cache:
    image: redis:7-alpine

  api:
    image: python:3.12-alpine
    depends_on:
      - cache

  worker:
    image: python:3.12-alpine
    depends_on:
      - api
~~~

Diễn giải:

- `api` **phụ thuộc** vào `cache`; `cache` là dependency của API.
- `worker` **phụ thuộc** vào `api`; `worker` là dependent của API.
- `cache` không phụ thuộc worker chỉ vì worker có thể truy cập cache qua API.

~~~mermaid
flowchart LR
    C["cache / Redis"] -->|"API cần cache"| A["api"]
    A -->|"Worker cần API"| W["worker"]
~~~

| Pha của toàn stack | Thứ tự cần hiểu | Lý do |
| --- | --- | --- |
| **Start/create** | `cache → api → worker` | Chạy dependency trước dependent |
| **Stop** | `worker → api → cache` | Dừng dependent trước khi tắt thành phần nó đang dùng |
| **Remove bằng `down`** | `worker → api → cache` | Gỡ container theo chiều ngược của phụ thuộc |

Khi hai service **không phụ thuộc nhau**, Compose không cần bảo đảm một thứ tự tuyệt đối giữa chúng. Các bước độc lập có thể diễn ra đồng thời. Đừng suy từ thứ tự dòng trong YAML rằng service được dừng theo thứ tự hiển thị.

**Dependency graph không phải sơ đồ mạng:** hai container có thể giao tiếp trên cùng network mà không có `depends_on`. Ngược lại, khai báo `depends_on` không tự làm chương trình kết nối, xác thực hoặc mở cổng.

## 2. Dạng ngắn và dài của `depends_on`

### 2.1. Dạng ngắn chỉ đảm bảo startup ordering

~~~yaml
services:
  api:
    image: python:3.12-alpine
    depends_on:
      - cache

  cache:
    image: redis:7-alpine
~~~

Compose đưa `cache` vào quy trình start trước `api`, nhưng dạng ngắn **không chờ `cache` healthy**. Redis có thể ở trạng thái container `running` trong khi ứng dụng đang khởi tạo và chưa phản hồi `PING`.

Dạng dài tương đương về điều kiện:

~~~yaml
depends_on:
  cache:
    condition: service_started
~~~

### 2.2. Chờ dependency healthy

~~~yaml
services:
  api:
    image: python:3.12-alpine
    depends_on:
      cache:
        condition: service_healthy

  cache:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 6
~~~

Khi `api` được Compose khởi động trong graph này, `cache` cần đạt trạng thái healthy theo healthcheck đã khai báo.

| Điều kiện | Khi nào đạt? | Dùng cho |
| --- | --- | --- |
| `service_started` | Container dependency đã được khởi động | Service đơn giản, client có retry |
| `service_healthy` | Dependency có healthcheck và kết quả healthy | Redis, database, HTTP API có readiness probe |
| `service_completed_successfully` | Dependency chạy đến khi thoát thành công | Bước chuẩn bị hoặc migration được biểu diễn bằng service một lần |

Một healthcheck tốt phải đo **khả năng thực sự phục vụ yêu cầu cần thiết**, không chỉ kiểm tra có tiến trình đang chạy. `redis-cli ping` đo Redis phản hồi, nhưng không chứng minh toàn bộ dữ liệu đã được migration thành công.

### 2.3. Dependency tùy chọn với `required: false`

Từ Docker Compose **2.20.0**, có thể khai báo:

~~~yaml
depends_on:
  metrics:
    condition: service_started
    required: false
~~~

Nếu một dependency thật sự **tùy chọn** không sẵn sàng, Compose có thể cảnh báo thay vì coi nó là lỗi chặn startup. Ứng dụng vẫn phải có logic hoạt động khi thiếu dependency đó. Không đặt database bắt buộc thành `required: false` để né cảnh báo: như vậy có thể tạo stack báo running nhưng hỏng nghiệp vụ.

## 3. Khi dừng toàn bộ stack: thứ tự ngược chiều khởi động

Với graph `cache → api → worker`, khi thao tác trên **tất cả service**:

~~~bash
docker compose stop
~~~

Compose dừng theo dependency order: trước tiên xử lý các dependent như `worker`, sau đó `api`, cuối cùng `cache`. Cách này giúp worker có thể hoàn tất công việc với API còn sẵn sàng và API có thời gian xử lý trước khi database/cache ngừng phục vụ.

Với lệnh:

~~~bash
docker compose down
~~~

Compose cũng phải dừng/gỡ các container theo quan hệ phụ thuộc; với graph trên, worker được gỡ trước API, API trước Redis. `down` còn gỡ network thuộc project, trong khi `stop` giữ container và network.

~~~mermaid
flowchart TD
    R["cache + api + worker đang chạy"] --> Q{"Lệnh toàn stack"}
    Q -->|"docker compose stop"| S["Dừng worker → api → cache"]
    S --> T["Giữ container và network<br/>Có thể start lại"]
    Q -->|"docker compose down"| U["Dừng/gỡ worker → api → cache"]
    U --> V["Gỡ container/network<br/>Giữ named volume mặc định"]
~~~

**Lưu ý:** thời điểm các dòng log xuất hiện có thể bị ảnh hưởng bởi hệ thống ghi log, signal và độ trễ thực thi. Với những service độc lập, thứ tự có thể xen kẽ. Hãy kết hợp `ps`, `logs --timestamps` và tình trạng ứng dụng, không kết luận chỉ dựa vào một dòng console.

### Tại sao thứ tự dừng quan trọng?

Một worker đang xử lý job có thể phải báo kết quả cho API; API còn phải ghi Redis hoặc database trước khi đóng kết nối. Nếu dependency bị tắt trước, thao tác cleanup sẽ lỗi.

Tuy nhiên, Compose **không tự viết logic shutdown** cho các service:

- Worker phải ngừng nhận job mới và hoàn tất/ghi checkpoint job đang xử lý.
- API phải ngừng nhận request mới, xử lý phần còn lại và đóng kết nối.
- Redis/database phải lưu dữ liệu theo cấu hình persistence tương ứng.
- Nếu tiến trình treo hoặc bỏ qua SIGTERM, Docker có thể buộc dừng sau một khoảng chờ.

Thứ tự dừng chỉ **tạo điều kiện**, không đảm bảo giao dịch hoặc tác vụ đã hoàn thành.

## 4. SIGTERM, grace period và dữ liệu

Thông thường, Docker gửi stop signal cho tiến trình chính trong container (thường là SIGTERM trên Linux), đợi tiến trình thoát rồi có thể dùng SIGKILL khi quá thời hạn.

Ví dụ:

~~~yaml
services:
  worker:
    image: python:3.12-alpine
    stop_signal: SIGTERM
    stop_grace_period: 15s
~~~

- `stop_signal`: tín hiệu khi Docker yêu cầu dừng.
- `stop_grace_period`: thời gian cho phép ứng dụng shutdown trước khi bị buộc dừng.
- `docker compose stop -t 20`: có thể đặt timeout của **lệnh** `stop` khi thao tác.
- Container có thể bị buộc dừng nếu quá thời gian, ngay cả khi dependency graph đã đúng.

### PID 1 và chuyển tiếp signal

Nếu entrypoint của image là một shell chạy lệnh con mà không chuyển tiếp signal, chương trình thật có thể không nhận được SIGTERM như mong đợi. Một entrypoint shell có thể dùng `exec`:

~~~sh
#!/bin/sh
set -e
# Chuẩn bị trạng thái rồi thay thế shell bằng process ứng dụng.
exec python app.py
~~~

Docker Compose cũng hỗ trợ `init: true` khi phù hợp để thêm init process có chức năng chuyển signal và thu gom process con. Đó là cơ chế **bên trong container**, khác với thứ tự **giữa các service**.

### Volume vẫn cần chính sách riêng

Khi Redis gắn named volume vào `/data`, các lệnh `stop` và `down` thông thường không xóa named volume. Nhưng `docker compose down --volumes` có thể **xóa dữ liệu**. Không thêm `-v` chỉ vì muốn reset thứ tự startup.

Dù giữ volume, vẫn cần cấu hình Redis persistence và backup phù hợp; việc dừng đúng thứ tự không tự đảm bảo dữ liệu đã được ứng dụng flush thành công.

## 5. Tác động của lệnh chỉ nhắm một service

**Điểm quan trọng:** `depends_on` điều phối graph khi Compose thực hiện một thao tác có nhiều service liên quan. Không suy ra rằng cứ nhắm vào **một** service thì toàn bộ dependent/dependency luôn tự dừng hoặc tự chạy lại.

| Lệnh | Thao tác chính | Điều cần kiểm tra |
| --- | --- | --- |
| `docker compose up -d worker` | Khởi động worker và những dependency cần thiết theo model | API/cache có được start và đạt điều kiện? |
| `docker compose up -d --no-deps worker` | Khởi động worker **không khởi động dependency** | Worker có lỗi khi API chưa chạy? |
| `docker compose stop worker` | Dừng worker | API và cache thường **tiếp tục chạy** |
| `docker compose stop cache` | Dừng Redis | API/worker có thể vẫn running nhưng hoạt động lỗi |
| `docker compose start worker` | Bật container worker **đã tồn tại** | Có thay đổi model chưa được áp dụng? Dependency đang healthy chưa? |
| `docker compose restart cache` | Restart Redis | Edge có `depends_on.restart: true` có thể khiến API cũng restart |
| `docker compose restart --no-deps cache` | Restart Redis **không restart dependent** | API phải tự reconnect |
| `docker compose stop` | Dừng toàn stack | Dependent được xử lý trước dependency, container vẫn còn |
| `docker compose down` | Dừng/gỡ toàn stack | Container/network bị gỡ; named volume mặc định được giữ |

### Dừng riêng worker

~~~bash
docker compose stop worker
docker compose ps
~~~

Không có lý do chỉ vì worker bị dừng mà API và Redis phải dừng. Điều này hữu ích khi muốn ngừng xử lý queue nhưng vẫn giữ API hoạt động hoặc khi debug worker riêng.

Khởi động worker theo mô hình Compose:

~~~bash
docker compose up -d worker
~~~

Nếu chỉ muốn bật lại container đã tồn tại, có thể dùng `docker compose start worker`, nhưng lệnh đó **không cập nhật** image, environment, volume hay các thay đổi YAML mới.

### Dừng riêng cache

~~~bash
docker compose stop cache
docker compose ps
~~~

API và worker có thể vẫn hiển thị `running`. Tuy nhiên:

- API không còn nhận phản hồi Redis.
- Endpoint nghiệp vụ của API có thể trả lỗi 503.
- Healthcheck API có thể chuyển `unhealthy` sau chu kỳ kiểm tra.
- Worker có thể tiếp tục retry hoặc bị lỗi, tùy cách lập trình.

**Compose không phải bộ giám sát liên tục tự dừng dependent khi dependency vừa unhealthy**. Ngược lại, khi Redis healthy trở lại, Compose cũng không cam kết tự thực thi lại một chu trình start/stop toàn graph.

## 6. Hai ý nghĩa khác nhau của `restart`

### 6.1. `restart:` tại cấp service: chính sách Docker Engine

~~~yaml
services:
  cache:
    image: redis:7-alpine
    restart: unless-stopped
~~~

Chính sách này điều chỉnh khả năng Docker Engine khởi động lại **chính container cache** sau sự kiện container dừng/thoát theo quy tắc tương ứng.

Các giá trị thường gặp là `no`, `on-failure`, `always`, `unless-stopped`. Nó không mô tả việc **API phải restart** khi Redis tự crash rồi runtime tự khôi phục.

**`unhealthy` không đồng nghĩa Docker Engine tự restart container.** Restart policy chủ yếu dựa vào sự kiện vòng đời process; healthcheck thay đổi không phải cam kết restart mặc định.

### 6.2. `restart: true` bên trong `depends_on`

~~~yaml
services:
  api:
    image: python:3.12-alpine
    depends_on:
      cache:
        condition: service_healthy
        restart: true

  cache:
    image: redis:7-alpine
~~~

Với Docker Compose **2.17.0 trở lên**, `depends_on.cache.restart: true` có ý nghĩa: sau khi Compose cập nhật hoặc restart dependency `cache` trong một thao tác Compose tường minh được hỗ trợ, Compose sẽ restart dependent `api` để ứng dụng có cơ hội thiết lập lại kết nối.

Nó **không** có nghĩa mọi lần Redis crash hoặc tự restart theo policy của Docker Engine đều khiến API restart.

~~~mermaid
flowchart TD
    X["docker compose restart cache"] --> Y["Compose restart cache"]
    Y --> Z{"api depends_on cache<br/>restart: true?"}
    Z -->|"Có"| A["Compose restart api"]
    Z -->|"Không"| B["Không có cam kết tự restart api"]
    C["cache tự crash / Docker Engine tự restart"] --> D["Không tự kích hoạt cơ chế<br/>depends_on.restart: true"]
~~~

Tùy chọn CLI `docker compose restart --no-deps cache` có tác dụng tránh restart các dependent trong thao tác đó.

**Không suy rộng cạnh quan hệ.** Nếu worker phụ thuộc API nhưng không có `restart: true` ở cạnh `worker → api`, không có cơ sở khẳng định nó luôn được restart theo API. Hãy kiểm tra từng edge và trạng thái thực tế.

## 7. Lab: Redis → Python API → worker, kiểm chứng thứ tự dừng

Lab dựng ba service trong một project:

- **`cache`** là Redis bật AOF và named volume `redis_data`; healthcheck dùng `redis-cli ping`.
- **`api`** là Python HTTP server, endpoint `/ready` kiểm tra Redis `PING`. API có SIGTERM handler in log trước khi thoát.
- **`worker`** là Python process gọi API `/ready` định kỳ. Nếu mất kết nối, worker log loại lỗi và retry, không tự exit.
- API phụ thuộc cache ở điều kiện `service_healthy`, có `restart: true` trên quan hệ này.
- Worker phụ thuộc API ở điều kiện `service_healthy`, **không có `restart: true`**.

**Điều kiện:** Docker Engine/Desktop và Compose hoạt động, có thể tải `redis:7-alpine` và `python:3.12-alpine`, cổng TCP host `18181` chưa bị chiếm. Dùng một thư mục lab riêng, không sử dụng dữ liệu thật.

### Bước 1: Tạo `compose.yaml`

~~~yaml
name: dependency-stop-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 6
    stop_grace_period: 10s

  api:
    image: python:3.12-alpine
    environment:
      CACHE_HOST: cache
    command:
      - python
      - -u
      - -c
      - |
        import os
        import signal
        import socket
        import time
        from http.server import BaseHTTPRequestHandler, HTTPServer

        def on_stop(signum, frame):
            print("api: SIGTERM; finishing requests", flush=True)
            time.sleep(1)
            print("api: shutdown complete", flush=True)
            raise SystemExit(0)

        signal.signal(signal.SIGTERM, on_stop)

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                pass

            def do_GET(self):
                if self.path != "/ready":
                    self.send_response(404)
                    self.end_headers()
                    return
                try:
                    with socket.create_connection(
                        (os.environ["CACHE_HOST"], 6379), timeout=2
                    ) as connection:
                        connection.sendall(b"PING\r\n")
                        reply = connection.recv(64)
                    ready = reply.startswith(b"+PONG")
                except (OSError, KeyError):
                    ready = False

                status = 200 if ready else 503
                payload = b"ready\n" if ready else b"cache-unavailable\n"
                self.send_response(status)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

        print("api: listening on 8000", flush=True)
        HTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    ports:
      - "127.0.0.1:18181:8000"
    depends_on:
      cache:
        condition: service_healthy
        restart: true
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=3)"
      interval: 5s
      timeout: 4s
      retries: 4
    stop_grace_period: 8s

  worker:
    image: python:3.12-alpine
    environment:
      API_URL: http://api:8000/ready
    command:
      - python
      - -u
      - -c
      - |
        import os
        import signal
        import time
        import urllib.request

        def on_stop(signum, frame):
            print("worker: SIGTERM; finishing task", flush=True)
            time.sleep(1)
            print("worker: shutdown complete", flush=True)
            raise SystemExit(0)

        signal.signal(signal.SIGTERM, on_stop)

        while True:
            try:
                with urllib.request.urlopen(
                    os.environ["API_URL"], timeout=3
                ) as response:
                    print(
                        "worker: api status", response.status,
                        flush=True
                    )
            except Exception as exc:
                print(
                    "worker: api unavailable",
                    type(exc).__name__,
                    flush=True
                )
            time.sleep(4)
    depends_on:
      api:
        condition: service_healthy
    stop_grace_period: 8s

volumes:
  redis_data:
~~~

**Mục tiêu thiết kế lab:**

- API **thực sự cần Redis** để báo `ready`; Redis dừng thì `/ready` trả 503.
- Worker chịu lỗi bằng retry, minh họa khác biệt giữa ứng dụng còn `running` và dependency còn `healthy`.
- SIGTERM handler của API/worker in thông báo để quan sát thứ tự shutdown.
- Redis dùng named volume, không publish cổng ra host. API publish `127.0.0.1:18181:8000` để thử từ host.
- `depends_on` điều phối startup, nhưng chính mã Python mới thực hiện kết nối và xử lý lỗi.

### Bước 2: Kiểm tra mô hình trước khi chạy

~~~bash
docker compose version
docker compose config --quiet
docker compose config
docker compose config --services
~~~

Xác minh: `cache` có healthcheck; `api` phụ thuộc `cache` healthy và có `restart: true`; `worker` phụ thuộc `api` healthy. Mô hình không tạo chu trình `cache → api → worker → cache`.

### Bước 3: Khởi động và kiểm tra readiness

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=30 cache api worker
~~~

Thứ tự mong đợi:

1. Redis start và healthcheck đạt healthy khi `PING` phản hồi.
2. Compose start API sau khi cache healthy.
3. API healthcheck gọi `/ready`; endpoint trả 200 khi Redis healthy.
4. Worker start sau khi API healthy và in `worker: api status 200`.

Trên Docker host:

~~~bash
curl -i http://127.0.0.1:18181/ready
~~~

Kết quả thường là HTTP 200 và body `ready`. Nếu Docker Engine ở máy remote, `localhost` của người dùng không nhất thiết là Docker host đang publish port.

Ghi dữ liệu Redis để kiểm chứng persistence:

~~~bash
docker compose exec cache redis-cli SET shutdown_lesson "persisted"
docker compose exec cache redis-cli GET shutdown_lesson
~~~

### Bước 4: Dừng **chỉ worker**

~~~bash
docker compose stop worker
docker compose ps
docker compose logs --tail=15 worker
~~~

Kết quả kỳ vọng:

- Container `worker` chuyển sang trạng thái stopped.
- `api`, `cache` tiếp tục hoạt động.
- Log worker có `worker: SIGTERM` và `worker: shutdown complete`.
- Endpoint API vẫn trả HTTP 200 nếu cache đang khỏe.

Xác minh:

~~~bash
curl -i http://127.0.0.1:18181/ready
docker compose up -d worker
docker compose ps
~~~

Dùng `up` để Compose xét model hiện tại; `start worker` chỉ khởi động container cũ mà không tự cập nhật cấu hình.

### Bước 5: Dừng **chỉ cache** và quan sát dependent

~~~bash
docker compose stop cache
docker compose ps
docker compose logs --tail=20 api worker
~~~

Sau khi healthcheck chạy lại:

- Redis ở trạng thái stopped.
- API có thể vẫn **running** nhưng `/ready` trả HTTP 503 và healthcheck chuyển unhealthy.
- Worker có thể vẫn **running**, nhưng ghi `worker: api unavailable HTTPError` hoặc lỗi tương đương.
- Compose không bắt buộc tự dừng hoặc restart worker khi một dependency đang chạy trước đó chuyển unhealthy.

Kiểm tra:

~~~bash
curl -i http://127.0.0.1:18181/ready
~~~

HTTP 503 là **kết quả chủ ý của thí nghiệm**. Nếu không kết nối được, kiểm tra `docker compose ps` và `logs` để phân biệt API đã dừng hay chưa.

Khôi phục Redis:

~~~bash
docker compose up -d cache
docker compose ps
docker compose exec cache redis-cli GET shutdown_lesson
~~~

Sau khi Redis healthy, API và worker có thể phục hồi qua lần thử tiếp theo nhờ **logic ứng dụng kiểm tra và retry**. Không nên coi đây là bằng chứng Compose đã tự chạy lại `depends_on` liên tục.

### Bước 6: Restart cache bằng Compose và xem tác động cạnh `restart: true`

Bảo đảm cache/API hoạt động trở lại, sau đó:

~~~bash
docker compose restart cache
docker compose ps
docker compose logs --timestamps --tail=35 cache api worker
~~~

Do API khai báo `depends_on.cache.restart: true`, thao tác Compose restart cache được hỗ trợ sẽ khiến API được restart theo. Trong log API có thể xuất hiện `api: SIGTERM` và `api: listening on 8000` lần nữa.

**Không khẳng định worker sẽ tự restart**: cạnh `worker → api` không khai báo `restart: true`. Worker vẫn phải chịu được khoảng gián đoạn API bằng retry.

So sánh:

~~~bash
docker compose restart --no-deps cache
docker compose ps
docker compose logs --timestamps --tail=25 api worker
~~~

`--no-deps` yêu cầu không restart dependent services trong thao tác restart này. Cả hai cách vẫn có thể tạo khoảng mất kết nối tới Redis. Vì thế `restart: true` **không thay thế** reconnect/timeout ở ứng dụng.

### Bước 7: Dừng **toàn bộ** và quan sát thứ tự ngược

~~~bash
docker compose stop
docker compose ps -a
docker compose logs --timestamps --tail=100 worker api cache
~~~

Kỳ vọng:

- Worker in SIGTERM và hoàn tất shutdown trước API.
- API in SIGTERM và hoàn tất shutdown trước Redis.
- Redis log quá trình dừng; các container vẫn tồn tại ở trạng thái stopped.
- Nếu có biến động timestamp/log, kiểm tra thêm cấu hình và trạng thái thật, không suy ra mọi thao tác dừng diễn ra tức thời.

Dựng lại:

~~~bash
docker compose up -d
docker compose ps
docker compose exec cache redis-cli GET shutdown_lesson
~~~

Redis vẫn có `"persisted"` nhờ AOF và named volume.

### Bước 8: So sánh dừng với gỡ project

~~~bash
docker compose down
docker compose ps -a
docker volume ls --filter "label=com.docker.compose.project=dependency-stop-lab"
~~~

Khác `stop`, lệnh `down` gỡ container và network. Log chỉ nằm ở container bị xóa có thể không còn xem được bằng `docker compose logs`; nếu cần điều tra, **thu thập trước khi `down`**.

Named volume Redis vẫn còn theo mặc định. Thử:

~~~bash
docker compose up -d
docker compose exec cache redis-cli GET shutdown_lesson
~~~

Giá trị `"persisted"` vẫn được kỳ vọng tồn tại.

Chỉ khi dữ liệu **thực sự là dữ liệu lab có thể xóa**:

~~~bash
docker compose down --volumes
~~~

`--volumes` có thể xóa named volume `redis_data`; không dùng trên database cần giữ.

## 8. Những lưu ý khi sử dụng từng lệnh

### `docker compose start` không thay `up`

~~~bash
docker compose start api
~~~

Lệnh `start` khởi động container API **đã tồn tại**, không tạo container mới nếu chưa có và không tự lấy thay đổi image, environment, ports hoặc mounts mới từ YAML. Với thay đổi config hoặc muốn Compose đánh giá dependency theo model hiện tại, `docker compose up -d api` phù hợp hơn.

### `up --no-deps` cố ý bỏ qua dependency

~~~bash
docker compose up -d --no-deps api
~~~

Tùy chọn `--no-deps` bỏ việc khởi động dependency. Nó hữu ích cho phép thử resilience, nhưng nếu API bắt buộc phải có Redis thì cách chạy này có thể khiến API báo lỗi. Không dùng mặc định trong đường khởi động chính khi đang trông cậy vào `service_healthy`.

### `run --no-deps` tạo container một lần

~~~bash
docker compose run --rm --no-deps worker python -c "print('one-off check')"
~~~

Lệnh này tạo container one-off dùng cấu hình service `worker` và không khởi động dependency. Nó **không restart container worker** đã chạy từ `up`. Các quy tắc port publishing của `run` cũng khác `up`; không dùng một lần chạy `run` để suy ra toàn bộ lifecycle của stack.

### `restart` không áp dụng thay đổi YAML mới

~~~bash
docker compose restart api
~~~

Restart thao tác với container hiện có. Nếu đã sửa Compose file hoặc nguồn environment, `restart` không tự tạo lại container để cập nhật những thay đổi đó. Dùng `docker compose up -d api` khi cần áp dụng model mới.

### `kill` khác graceful stop

~~~bash
docker compose kill worker
~~~

`kill` thường gửi SIGKILL để buộc container dừng, không có bảo đảm tiến trình sẽ chạy các handler SIGTERM và flush dữ liệu. Chỉ dùng khi hiểu hậu quả; với job quan trọng, ưu tiên `stop` và graceful shutdown.

## 9. Tại sao `depends_on` không phải cơ chế tự phục hồi liên tục?

~~~mermaid
flowchart TD
    A["up: cache healthy"] --> B["api healthy"]
    B --> C["worker started"]
    C --> D["cache mất kết nối / dừng"]
    D --> E["api có thể vẫn running<br/>nhưng /ready trả 503"]
    E --> F["worker có thể vẫn running<br/>nhưng HTTP request lỗi"]
    F --> G["Ứng dụng phải retry/reconnect<br/>hoặc được điều phối phục hồi"]
~~~

Các phân biệt cần giữ:

- **`running` khác `ready`:** tiến trình vẫn sống không đồng nghĩa phục vụ được request.
- **`unhealthy` khác `stopped`:** healthcheck lỗi nhưng tiến trình có thể vẫn chạy.
- **`restart: always` khác health monitoring:** Docker Engine không mặc định restart container chỉ vì healthcheck thất bại.
- **`depends_on.restart: true` khác recovery tự động:** không áp dụng cho mọi lần crash/runtime restart.
- **Graceful stop khác việc hoàn tất transaction:** ứng dụng phải thiết kế idempotency, checkpoint, acknowledgment và chiến lược shutdown riêng.

Trong một worker thực tế, nên ngừng nhận việc mới trước khi exit, hoàn thành hoặc ghi checkpoint job hiện tại, và không báo thành công cho queue trước khi dữ liệu đã được xác nhận. Tùy nghiệp vụ, thêm timeout, exponential backoff, jitter và circuit breaker. Compose không sinh ra các cơ chế đó.

## 10. Bảng chẩn đoán sự cố

| Triệu chứng | Nguyên nhân khả dĩ | Xử lý |
| --- | --- | --- |
| API lỗi kết nối Redis ngay sau `up` | `depends_on` dạng ngắn chỉ chờ started | Dùng Redis healthcheck và `service_healthy`, thêm retry ứng dụng |
| Worker chạy khi API chưa sẵn sàng | Healthcheck chưa phản ánh readiness, chạy `--no-deps` hoặc sai graph | Kiểm tra `config`, healthcheck, startup logs |
| Dừng cache nhưng API vẫn running | `stop cache` nhắm service cụ thể | Đây có thể đúng; kiểm tra API health, 503 và retry |
| Redis đã stopped nhưng API vẫn healthy | API healthcheck chỉ đo HTTP server, không đo cache | Dùng endpoint readiness có kiểm tra dependency cần thiết |
| API unhealthy nhưng runtime không restart | Healthcheck không đồng nghĩa process exit | Chẩn đoán root cause; thêm cơ chế recovery phù hợp |
| `restart cache` kéo theo API | Có `depends_on.cache.restart: true` | Kiểm tra cạnh và dùng `--no-deps` khi muốn cô lập thao tác |
| Redis tự crash rồi được Engine restart nhưng API không restart | Runtime restart không kích hoạt `depends_on.restart` | Thiết kế reconnect, kiểm tra restart policy |
| Worker bị SIGKILL hoặc mất job | Quá grace period, signal handler sai hoặc job không được checkpoint | Kiểm tra `stop_signal`, `stop_grace_period`, PID 1, job logic |
| `start api` không lấy config mới | `start` không recreate container | Dùng `up -d api` để áp dụng cấu hình |
| `down` làm mất log container | Container được xóa | Xuất log trước `down` hoặc dùng thu thập log tập trung |
| Redis mất dữ liệu sau dọn | Đã dùng `down -v` hoặc đổi volume/project name | Kiểm tra mount và backup, không tự dùng `-v` để sửa startup |
| Một service dừng mà dependency không dừng | Targeted operation không nhất thiết điều phối toàn graph | Phân biệt thao tác một service với `stop` toàn stack |
| Thứ tự log ngược dự kiến | Graph có cạnh khác, service độc lập hoặc log flush trễ | Kiểm tra model, `ps`, timestamps và log thực tế |

### Bộ lệnh kiểm tra

~~~bash
# Compose đã hiểu quan hệ phụ thuộc nào?
docker compose config --quiet
docker compose config

# Service nào stopped, running hoặc unhealthy?
docker compose ps -a

# Dòng log và thời gian shutdown?
docker compose logs --timestamps --tail=100 cache api worker

# Kiểm tra Redis (khi container còn đang chạy):
docker compose exec cache redis-cli PING

# API còn ready không?
curl -i http://127.0.0.1:18181/ready
~~~

Nếu `exec cache` thất bại vì container stopped, đó là kết quả khác với Redis đang running nhưng không trả PONG. Không sửa bằng cách thay `depends_on` một cách mù quáng; phân biệt **container lifecycle**, **network connectivity**, **health** và **nghiệp vụ**.

## 11. Checklist trước khi bảo trì dependency

1. **Đúng phạm vi chưa?** Kiểm tra Docker context, project name `-p`, file `-f` và profiles.
2. **Graph là gì?** Service nào dùng Redis trực tiếp? Dependent nào dùng API?
3. **Mục tiêu cụ thể?** Muốn dừng worker, restart cache hay hạ cả stack? Chọn `stop SERVICE`, `restart SERVICE` hoặc `down` đúng mục đích.
4. **Readiness được định nghĩa ra sao?** Healthcheck có đo đúng đường nghiệp vụ cần phục vụ không?
5. **Ứng dụng có chịu lỗi tạm thời không?** Timeout, retry, reconnect, job acknowledgment và idempotency đã có chưa?
6. **Restart propagation thế nào?** Cạnh nào khai báo `depends_on.restart: true`? Có cần `--no-deps` cho phép thử không?
7. **Graceful shutdown có đủ thời gian không?** SIGTERM tới đúng process; grace period phù hợp job, có checkpoint/flush?
8. **Dữ liệu được giữ ở đâu?** Redis/database có named volume và backup không? Có tránh `down -v` khi chỉ muốn restart không?
9. **Có thể xác nhận kết quả?** Chuẩn bị `ps`, logs, healthcheck và phép thử nghiệp vụ sau thao tác.
10. **Khôi phục thế nào?** Có kế hoạch đưa dependency trở lại, kiểm tra readiness và xử lý job lỗi không?

Quy trình dev/test ít rủi ro là: **kiểm tra graph → ghi nhận trạng thái → thao tác đúng service → quan sát dependent → khôi phục dependency → xác nhận readiness và dữ liệu**.

## 12. Tự kiểm tra kiến thức

**Câu 1.** `worker` phụ thuộc `api`, `api` phụ thuộc `cache`. Khi dừng toàn stack, service nào xử lý trước?  
**Đáp án:** Worker trước, API sau, cache cuối cùng.

**Câu 2.** `depends_on: [cache]` có đợi Redis trả PONG không?  
**Đáp án:** Không. Dạng ngắn chỉ đảm bảo dependency được started, không chờ healthy.

**Câu 3.** Muốn API chỉ start khi Redis healthy, cần gì?  
**Đáp án:** Redis có healthcheck; API dùng `depends_on.cache.condition: service_healthy`.

**Câu 4.** Dùng `docker compose stop cache`, worker có bắt buộc tự dừng không?  
**Đáp án:** Không. Dependent có thể tiếp tục running nhưng request lỗi; xác minh trạng thái và ứng dụng.

**Câu 5.** `restart: unless-stopped` trên Redis có nghĩa API được restart khi Redis tự crash không?  
**Đáp án:** Không. Đó là chính sách restart cho Redis, không phải dependency propagation.

**Câu 6.** `depends_on.cache.restart: true` kích hoạt trong tình huống nào?  
**Đáp án:** Khi Compose cập nhật/restart cache bằng thao tác Compose tường minh được hỗ trợ, Compose restart dependent API; không phải mọi runtime restart.

**Câu 7.** `docker compose restart --no-deps cache` dùng để làm gì?  
**Đáp án:** Restart cache mà không restart các dependent qua dependency graph.

**Câu 8.** Vì sao `docker compose start api` không thay `docker compose up -d api`?  
**Đáp án:** `start` chỉ bật container đã tồn tại; `up` xử lý model hiện tại và có thể tạo/tạo lại container, khởi động dependency.

**Câu 9.** Thứ tự dừng đúng nhưng worker mất job vẫn có thể xảy ra không?  
**Đáp án:** Có. Ứng dụng phải xử lý SIGTERM, checkpoint/acknowledgment và thời gian graceful shutdown.

**Câu 10.** `stop` và `down` khác nhau ở điểm quan trọng nào?  
**Đáp án:** `stop` giữ container để start lại; `down` gỡ container/network nhưng mặc định giữ named volume.

**Câu 11.** API running nhưng readiness trả 503 có được coi là sẵn sàng không?  
**Đáp án:** Không. Running là trạng thái tiến trình; readiness phản ánh khả năng phục vụ.

**Câu 12.** Có nên chạy `down -v` để “bảo đảm restart đúng thứ tự” không?  
**Đáp án:** Không. `-v` có thể xóa volume/dữ liệu và không điều khiển thứ tự shutdown.

**Ghi nhớ:** Compose start dependency trước dependent và dừng toàn stack theo chiều ngược, nhưng **thao tác từng service không đồng nghĩa dừng hoặc phục hồi toàn graph**. Hãy tách rõ **lifecycle của Compose**, **health của service** và **khả năng chịu lỗi của ứng dụng**.

## Tài liệu tham khảo

- Docker Docs — [Control startup and shutdown order in Compose](https://docs.docker.com/compose/how-tos/startup-order/): thứ tự start/stop, healthcheck và `restart: true`.
- Docker Docs — [Compose Workload Specification: `depends_on`](https://docs.docker.com/reference/compose-file/workload-spec/#depends_on): dạng ngắn/dài, `condition`, `restart`, `required` và thứ tự gỡ service.
- Docker Docs — [`docker compose stop`](https://docs.docker.com/reference/cli/docker/compose/stop/): dừng service, giữ container và timeout.
- Docker Docs — [`docker compose start`](https://docs.docker.com/reference/cli/docker/compose/start/): khởi động container đã tồn tại.
- Docker Docs — [`docker compose restart`](https://docs.docker.com/reference/cli/docker/compose/restart/): thao tác restart, `--no-deps`, không cập nhật cấu hình mới.
- Docker Docs — [`docker compose up`](https://docs.docker.com/reference/cli/docker/compose/up/): tạo/start và cập nhật container, `--no-deps`.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): gỡ container/network và tùy chọn `--volumes`.
- Docker Docs — [Compose services: `stop_signal`, `stop_grace_period`](https://docs.docker.com/reference/compose-file/services/): graceful shutdown.
- Docker Docs — [Start containers automatically](https://docs.docker.com/engine/containers/start-containers-automatically/): restart policies ở Docker Engine.
