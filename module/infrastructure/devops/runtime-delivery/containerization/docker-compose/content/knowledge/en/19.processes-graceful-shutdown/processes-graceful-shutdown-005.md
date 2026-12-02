# Ngừng nhận yêu cầu mới trước khi kết thúc tiến trình

## 1. Vấn đề: container dừng đúng lệnh nhưng request vẫn bị mất

Một ứng dụng HTTP trong Docker Compose đang xử lý đơn hàng, ghi database hoặc chuyển dữ liệu lên object storage. Khi người vận hành chạy `docker compose stop`, `docker compose down` hoặc cập nhật service, container phải dừng. Nếu chương trình thoát ngay khi nhận tín hiệu, những yêu cầu đang xử lý có thể:

- bị ngắt giữa chừng, khiến client nhận lỗi `connection reset` hoặc timeout;
- ghi một phần dữ liệu rồi chưa kịp commit hoặc xác nhận kết quả;
- chưa flush log, chưa đóng transaction, chưa trả kết quả cho client;
- tiếp tục nhận yêu cầu mới trong lúc không còn đủ thời gian xử lý chúng;
- buộc Docker dùng `SIGKILL` vì quá thời hạn dừng, làm mất cơ hội cleanup.

**Graceful shutdown** là quy trình dừng có chủ đích để giảm những rủi ro đó. Phần quan trọng nhất của quy trình là **ngừng nhận công việc mới trước khi kết thúc tiến trình**, đồng thời cho công việc đang thực thi một khoảng thời gian hoàn tất hoặc hủy một cách an toàn.

Bài thuộc chương **Tiến trình và dừng an toàn** của module **DEVOPS_DOCKER_COMPOSE**. Người học sẽ hiểu tín hiệu dừng, trạng thái readiness, cơ chế drain, cách phối hợp `stop_signal`/`stop_grace_period`, PID 1, `init`, healthcheck và ứng dụng thực tế. Ví dụ có một stack Compose nhiều service, network nội bộ, named volume và quy trình kiểm thử để tái tạo được kết quả; những giới hạn với database, secrets và gateway cũng được làm rõ.

> **Điểm mấu chốt:** Docker Compose có thể gửi tín hiệu cho tiến trình dừng, nhưng **Compose không tự làm cho ứng dụng ngừng nhận request mới hoặc đợi request đang xử lý theo logic nghiệp vụ**. Phần đó phải được thực hiện bởi ứng dụng và, khi có nhiều instance, bởi bộ định tuyến lưu lượng bên ngoài.

## 2. Định nghĩa “ngừng nhận yêu cầu mới” chính xác hơn

Một HTTP server bình thường có thể nhận thêm connection hoặc request trong khi những request cũ chưa hoàn thành. Dừng an toàn tách hai loại công việc:

| Loại yêu cầu | Trước khi drain | Sau khi bắt đầu drain | Mục tiêu |
|---|---|---|---|
| **Đang xử lý (in-flight)** | Được ứng dụng chấp nhận và đang chạy | Cho hoàn thành trong giới hạn thời gian, hoặc hủy có kiểm soát | Không làm hỏng dữ liệu và cố gắng trả response hợp lệ |
| **Mới đến** | Có thể được chấp nhận | Không nhận thêm việc mới; có thể trả `503 Service Unavailable`, đóng listener hoặc để gateway chuyển sang instance khác | Không làm tăng số việc đang chờ dừng |
| **Request kiểm tra readiness** | Trả healthy/ready | Trả **not ready** trong lúc drain | Báo cho thành phần có theo dõi readiness ngừng định tuyến |
| **Kết nối giữ lâu** | Có thể còn mở | Cần chính sách đóng/giới hạn thời gian riêng | Không để graceful shutdown kéo dài vô hạn |
| **Background job/consumer** | Tiếp tục lấy việc từ queue | Ngừng claim message mới; hoàn tất hoặc trả lại việc chưa ack | Tránh xử lý trùng/làm mất message |

**Drain** không nhất thiết là “dừng nhận TCP ngay lập tức”. Một service có thể vẫn giữ listener để trả HTTP 503 cho request mới và cho phép proxy kiểm tra readiness. Hoặc nó có thể ngừng accept connection mới. Cần chọn cách tương thích với giao thức và hạ tầng đang dùng.

### 2.1. Hai tầng ngừng nhận

Có hai việc bổ trợ nhưng khác nhau:

1. **Tầng gateway/load balancer:** rút instance khỏi nhóm upstream đang nhận traffic; chờ một thời gian để trạng thái mới được quan sát và các kết nối cũ được xử lý.
2. **Tầng ứng dụng:** đặt cờ `draining`, chuyển endpoint `/ready` sang 503, từ chối công việc mới, giữ những tác vụ đã chấp nhận tới khi hoàn thành hoặc timeout.

Nếu chỉ làm bước 2 nhưng gateway vẫn gửi request vào instance, client có thể thấy nhiều HTTP 503. Nếu chỉ làm bước 1 nhưng ứng dụng tiếp tục tự nhận việc từ queue, vẫn có công việc mới xuất hiện trước lúc dừng.

### 2.2. Chuỗi thời gian hợp lý

```mermaid
sequenceDiagram
    participant O as Operator/Deploy
    participant G as Gateway (nếu có)
    participant A as API container
    participant R as Request đang xử lý
    O->>A: Yêu cầu pre-drain
    A->>A: draining=true, readiness=503
    G->>A: Probe /ready (nếu được cấu hình)
    A-->>G: 503 Not Ready
    G->>G: Ngừng chuyển request mới tới instance
    O->>A: SIGTERM qua Docker stop
    A->>A: Ngừng accept/không nhận việc mới
    R->>A: Hoàn thành request đã được nhận
    A-->>R: Trả response hoặc kết thúc có kiểm soát
    A->>A: Flush, đóng pool và giải phóng tài nguyên
    A-->>O: Thoát tiến trình
```

Sơ đồ trên mô tả **quy trình có phối hợp**. Compose chạy trên một host **không tích hợp sẵn load balancer và không tự đợi gateway ngừng route**. Nếu không có gateway, phần pre-drain chỉ giúp ứng dụng từ chối request mới và hoàn thành những request cũ, **không bảo đảm triển khai không gián đoạn**.

## 3. Docker thực sự làm gì khi dừng container?

### 3.1. Mặc định: gửi tín hiệu dừng rồi chờ một khoảng grace

Trên Linux container, khi Docker dừng container theo cách bình thường:

1. Docker gửi tín hiệu dừng được cấu hình tới tiến trình chính **PID 1**. Nếu không cấu hình khác, đó là `SIGTERM`.
2. Docker chờ tiến trình thoát, trong một **grace period**.
3. Nếu hết hạn mà container vẫn chưa dừng, Docker có thể cưỡng bức kết thúc bằng `SIGKILL`.

```mermaid
flowchart TD
    Stop["docker compose stop / down<br/>hoặc thao tác recreate"]
    Signal["Docker gửi stop_signal<br/>mặc định SIGTERM"]
    Handler["Ứng dụng nhận tín hiệu<br/>đặt draining và dừng nhận mới"]
    Inflight{"In-flight đã hoàn tất<br/>trước thời hạn?"}
    Exit["Thoát bình thường<br/>đóng tài nguyên"]
    Kill["Hết grace period<br/>Docker gửi SIGKILL"]
    Stop --> Signal --> Handler --> Inflight
    Inflight -->|"Có"| Exit
    Inflight -->|"Chưa"| Kill
```

**SIGTERM không phải SIGKILL**: SIGTERM có thể được ứng dụng xử lý, còn SIGKILL không thể bị ứng dụng bắt hoặc trì hoãn. Nếu handler SIGTERM không được thực thi do tín hiệu không tới chương trình thật, tăng timeout có thể không giúp.

Mặc định thời gian chờ của Docker Engine thường là **10 giây với Linux container** nếu không có cấu hình khác; trên nền tảng khác giá trị có thể khác. Không dựa vào mặc định này cho một request có thể cần 20–30 giây.

### 3.2. stop_signal và stop_grace_period trong Compose

```yaml
services:
  api:
    image: your-api-image:approved
    stop_signal: SIGTERM
    stop_grace_period: 30s
```

- `stop_signal: SIGTERM` chọn tín hiệu Docker gửi khi yêu cầu dừng container. Nếu image Dockerfile dùng `STOPSIGNAL` khác, Compose có thể ghi đè bằng giá trị được khai báo.
- `stop_grace_period: 30s` cho phép tiến trình một khoảng thời gian để xử lý tín hiệu và tự thoát trước khi bị Docker cưỡng bức dừng.
- Đây là **giới hạn an toàn bên ngoài**, không phải yêu cầu tự động ngừng request mới. Ứng dụng vẫn phải biết xử lý SIGTERM.

Mẫu image ở ví dụ chỉ là placeholder; thay bằng image thật có ứng dụng hỗ trợ shutdown thích hợp.

### 3.3. Thao tác CLI và sự khác nhau

| Lệnh | Hành vi chính | Có thực hiện drain nghiệp vụ tự động không? |
|---|---|---|
| `docker compose stop api` | Yêu cầu container service dừng, giữ container để có thể start lại | **Không**; chỉ gửi tín hiệu và chờ |
| `docker compose stop -t 30 api` | Stop với timeout chờ 30 giây cho thao tác này | Không; ứng dụng phải tự drain |
| `docker compose restart api` | Stop rồi start lại container đã có | Không tự phối hợp gateway; không áp dụng các thay đổi Compose YAML mới |
| `docker compose down` | Dừng rồi xóa container/network do project quản lý | Không tự đảm bảo hoàn thành request; named volume thường được giữ |
| `docker compose up -d` với config/image mới | Có thể stop/recreate container | Cần app hỗ trợ shutdown; có thể gián đoạn |
| `docker compose kill api` | Mặc định gửi `SIGKILL` để buộc dừng | **Không**; thường bỏ qua cơ hội graceful cleanup |
| `docker compose kill -s SIGUSR1 api` | Gửi tín hiệu được chọn thay vì SIGKILL | Chỉ có tác dụng pre-drain nếu **app đăng ký xử lý SIGUSR1** |

Đừng dùng `docker compose kill` không có `-s` để kiểm thử graceful shutdown; nó mặc định gửi SIGKILL. Với PostgreSQL, Redis hoặc API có dữ liệu quan trọng, việc kill cưỡng bức có thể gây recovery hoặc rủi ro hỏng giao dịch, tùy hệ thống.

**`docker compose stop -t`** là tùy chọn timeout cho lệnh; **`stop_grace_period`** là cấu hình lưu trong service khi tạo container. Khi điều tra, xác minh cả hai thay vì suy một giới hạn từ lệnh chưa được ghi lại.

### 3.4. Đừng nhầm stop_grace_period với healthcheck

- `healthcheck` đánh giá ứng dụng có sẵn sàng/khỏe theo probe hay không.
- `stop_grace_period` đặt thời gian Docker cho phép container dừng.
- `restart: unless-stopped` quản lý việc chạy lại container khi tiến trình thoát theo chính sách.
- `depends_on: condition: service_healthy` chủ yếu là **điều phối khởi động**, không phải cơ chế drain lúc dừng.

Chuyển từ `healthy` sang `unhealthy` **không khiến Docker Engine tự stop hoặc restart container**. Và healthcheck `unhealthy` **không tự khiến proxy ngừng gửi traffic** nếu proxy không được cấu hình sử dụng trạng thái readiness đó.

## 4. Tầng ứng dụng: thứ tự dừng an toàn

Một trình tự thực dụng:

1. **Đặt cờ draining** ngay khi nhận yêu cầu dừng (hoặc tín hiệu pre-drain). Thao tác phải idempotent nếu bị gọi nhiều lần.
2. **Báo không ready**: endpoint `/ready` trả 503. Nếu có ingress/load balancer, chờ nó ngừng định tuyến trước khi tắt listener; chỉ có hiệu quả khi gateway thực sự theo dõi readiness.
3. **Ngăn request/job mới**: từ chối request mới bằng 503 hoặc dừng accept, ngừng poll queue, ngừng scheduler lấy công việc mới.
4. **Đợi in-flight** hoàn thành trong **ngân sách nội bộ nhỏ hơn grace period**; theo dõi số tác vụ đang chạy.
5. **Đóng tài nguyên có trật tự**: flush log/buffer, commit hoặc rollback transaction, đóng connection pool, giải phóng lock/lease và ghi nhận tiến trình.
6. **Thoát tiến trình** trước khi Docker hết hạn; nếu quá hạn, app cần chính sách hủy an toàn thay vì đợi mãi.
7. **Xác minh kết quả** qua logs, exit code, request đang chờ và dữ liệu bền vững.

### 4.1. Có một điểm giao tranh (race) phải tránh

Giả sử thread A kiểm tra `draining == false` rồi định bắt đầu request, đúng lúc thread B nhận SIGTERM và đặt `draining = true`. Nếu việc kiểm tra cờ và tăng đếm in-flight không được đồng bộ đúng, request mới có thể được chấp nhận **sau thời điểm cắt nhận** nhưng không được tính vào số request phải đợi.

Với ứng dụng đa luồng, cần **atomic check-and-register**: kiểm tra draining và ghi nhận tác vụ đang chạy trong cùng vùng được đồng bộ. Với async server dùng event loop, tương đương là cơ chế đăng ký request và trạng thái đóng listener được phối hợp có chủ đích.

Không thể giải quyết race này chỉ bằng cách thêm `sleep 5` vào entrypoint.

### 4.2. Thế nào là request in-flight đã hoàn thành?

Tùy nghiệp vụ, điều kiện hoàn thành có thể là:

- HTTP response đã được gửi thành công hoặc client đã nhận một trạng thái cuối cùng;
- transaction đã commit hoặc rollback rõ ràng;
- message từ queue đã được xử lý và ack sau khi side effect thành công;
- file đã được ghi vào nơi lưu trữ cần thiết, checksum hoặc metadata đã được xác minh;
- tác vụ có cơ chế idempotency/retry khi client không nhận được xác nhận dù server đã commit.

**Graceful shutdown không thể bảo đảm “exactly once” chỉ bằng việc đợi thêm**. Ví dụ server commit database thành công nhưng kết nối bị cắt trước khi trả response; client retry có thể tạo tác vụ trùng nếu API không hỗ trợ idempotency key.

### 4.3. Giao thức giữ kết nối lâu cần quy tắc riêng

HTTP keep-alive, WebSocket, server-sent events, gRPC streaming, long polling và các consumer đọc queue có thể giữ connection hoặc job rất lâu. Server cần giới hạn:

- không nhận stream mới sau khi drain;
- thông báo đóng kết nối theo giao thức nếu có thể;
- đặt deadline cho stream hiện có;
- tránh chờ vô hạn vì client không chịu đóng;
- có cơ chế tiếp tục/reconnect an toàn từ instance mới.

Một `stop_grace_period: 30s` không bảo đảm hoàn tất một stream sống hàng giờ. Cần thiết kế giao thức và ứng dụng để chuyển phiên/tiếp tục công việc.

## 5. Readiness, healthcheck và load balancer: đừng đánh đồng

### 5.1. Readiness báo “đừng gửi việc mới”, không phải “process đã chết”

Ví dụ ứng dụng có hai endpoint:

```text
GET /live  -> 200 nếu process và event loop vẫn hoạt động
GET /ready -> 200 khi nhận việc; 503 khi draining
```

Sau khi nhận pre-drain:

- `/live` có thể vẫn trả 200 vì process còn sống và cần hoàn tất request cũ.
- `/ready` phải trả 503 để báo instance **không nên nhận thêm công việc**.
- Request nghiệp vụ **mới** nên bị từ chối hoặc được gateway chuyển sang instance khác.
- Request nghiệp vụ **đã chấp nhận** tiếp tục tới kết quả cuối cùng nếu nằm trong deadline.

Chỉ báo readiness 503 **không thay thế** việc ứng dụng tự từ chối công việc mới. Gateway có thể quan sát chậm, cấu hình sai hoặc bỏ qua healthcheck; app nên tự có chốt nhận việc khi draining.

### 5.2. Compose healthcheck không phải load balancer

```yaml
services:
  api:
    image: your-api-image:approved
    healthcheck:
      test: ["CMD", "/app/healthcheck", "--ready"]
      interval: 3s
      timeout: 2s
      retries: 2
```

Healthcheck theo dõi trạng thái ứng dụng và có thể hỗ trợ `depends_on` lúc startup. Nhưng Docker Compose **không tự rút một container khỏi mọi proxy bên ngoài** chỉ vì health chuyển sang unhealthy. Nếu front door đang publish port thẳng vào một container, client có thể gặp 503 hoặc connection refused trong quá trình dừng.

Với một hệ thống nhiều instance và gateway, cần cấu hình gateway thật sự theo dõi readiness hoặc cơ chế service discovery phù hợp, rồi bố trí một khoảng **propagation delay** trước khi gửi tín hiệu dừng.

### 5.3. Không nên phụ thuộc vào thời gian healthcheck cố định

Ví dụ healthcheck chạy mỗi 5 giây, gateway kiểm tra tình trạng mỗi 10 giây và còn thời gian duy trì kết nối. Nếu ứng dụng chuyển `/ready` sang 503 rồi ngay lập tức stop, gateway có thể chưa kịp quan sát trạng thái mới.

Khoảng **pre-drain delay** cần được thiết kế theo:

- chu kỳ probe và ngưỡng unhealthy;
- thời gian gateway cập nhật danh sách upstream;
- connection draining timeout của proxy;
- thời gian tối đa của request đang chạy.

Đó là **đặc tính của hạ tầng triển khai**, không có một số giây cố định đúng cho mọi stack. Bài lab sẽ dùng tín hiệu pre-drain để nhìn thấy 503 trước khi stop, không tuyên bố có zero-downtime.

## 6. Tín hiệu có đến đúng ứng dụng hay không? PID 1, exec và init

### 6.1. Dạng exec giúp tiến trình nhận SIGTERM

Trong Compose, nếu muốn chạy Python app trực tiếp:

```yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/server.py"]
    stop_signal: SIGTERM
```

Dạng danh sách rõ ràng không cần shell để parse command. Nếu không có `init: true` hoặc entrypoint trung gian, Python có thể là PID 1 của container và nhận stop signal trực tiếp. Ứng dụng phải **tự đăng ký signal handler** để phản ứng đúng.

### 6.2. Bẫy shell wrapper không dùng exec

Một script entrypoint kiểu:

```sh
#!/bin/sh
python /app/server.py
```

có thể khiến `/bin/sh` là PID 1 còn Python là process con. Docker gửi SIGTERM tới PID 1, nhưng shell không nhất thiết chuyển tiếp tín hiệu đó đúng cách cho con. Kết quả: Python không nhận được yêu cầu drain, Docker hết hạn rồi cưỡng bức dừng.

Trong wrapper đơn giản, nên dùng:

```sh
#!/bin/sh
exec python -u /app/server.py
```

`exec` **thay** tiến trình shell bằng Python, để tín hiệu dừng đến đúng ứng dụng. Nếu cần chạy thêm tiến trình con/background job, phải có chiến lược quản lý/forward signal và reap child phù hợp; `exec` một mình không giải quyết mọi cây tiến trình.

### 6.3. init: true hỗ trợ nhưng không viết thay shutdown logic

```yaml
services:
  api:
    image: your-api-image:approved
    init: true
```

`init: true` cho Docker chạy một init process nhỏ làm PID 1, có nhiệm vụ **forward signals** và **reap zombie processes**. Điều này hữu ích cho ứng dụng sinh process con. Tuy nhiên:

- Init không tự thiết lập `/ready` thành 503.
- Init không tự biết request nào đang in-flight.
- Nếu shell wrapper không forward tín hiệu cho child, thêm init chưa chắc thay được việc sửa wrapper bằng `exec`.
- Ứng dụng vẫn cần handler và deadline nội bộ.

### 6.4. stop_signal khác lệnh signal thử nghiệm

Một số chương trình dùng SIGINT hoặc SIGQUIT cho graceful shutdown thay vì SIGTERM. Dockerfile có thể khai báo `STOPSIGNAL`; Compose cho phép `stop_signal` khi biết rõ ứng dụng cần tín hiệu gì.

Trong bài lab, ta dùng:

- `SIGUSR1` **chỉ để bắt đầu pre-drain**, vì chương trình Python tự đăng ký xử lý nó.
- `SIGTERM` làm tín hiệu **stop chính thức** từ Docker/Compose.
- `SIGKILL` là bước cuối của Docker nếu tiến trình không tự thoát kịp.

`SIGUSR1` trên Linux **không phải** tín hiệu có ý nghĩa “drain” mặc định của mọi ứng dụng. Gửi nó cho một tiến trình chưa đăng ký handler có thể khiến tiến trình bị kết thúc; **chỉ dùng với chương trình lab**.

## 7. Lab thực hành: từ chối request mới nhưng hoàn tất request đang chạy

Lab sử dụng **Python standard library** nên không cần cài thêm package hoặc xây dựng Dockerfile. Có hai service:

- `api`: HTTP server nhiều luồng, cổng **8000 bên trong container**, publish `127.0.0.1:18080` trên Docker host. Ứng dụng có cờ `draining`, endpoint `/ready`, request `/work` chạy chậm 8 giây và một named volume để lưu marker hoàn thành.
- `client`: một container Python trên network Compose để gửi HTTP request nội bộ tới `api:8000`. Nó không publish port, chỉ làm công cụ quan sát.

**Mục tiêu quan sát:** request bắt đầu **trước** pre-drain hoàn tất; request bắt đầu **sau** pre-drain nhận 503; khi `docker compose stop` gửi SIGTERM, server chờ request in-flight rồi tự thoát. Lab dùng Linux containers vì Python xử lý `SIGUSR1` và `SIGTERM` theo POSIX.

### 7.1. Cấu trúc thư mục

Trong một thư mục thực hành riêng, tạo:

```text
graceful-drain-lab/
├── compose.yaml
└── app/
    └── server.py
```

Không đặt các file lab trong thư mục bài học đang được tạo; hãy tạo chúng trong một workspace riêng khi thực hành.

### 7.2. Tệp app/server.py

Đoạn mã sau là **server demo**, không phải HTTP server production. Nó chủ ý chỉ dùng HTTP/1.0 để tránh kết nối keep-alive giữ các thread chờ quá lâu.

```python
import signal
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

draining = threading.Event()
counter_lock = threading.RLock()
active_requests = 0

class DemoHandler(BaseHTTPRequestHandler):
    # Đóng kết nối sau mỗi response; lab không xử lý keep-alive/WebSocket.
    protocol_version = "HTTP/1.0"

    def reply(self, status: int, message: str):
        body = message.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        global active_requests

        # Readiness không tính như một request nghiệp vụ.
        if self.path == "/ready":
            if draining.is_set():
                self.reply(503, "draining\n")
            else:
                self.reply(200, "ready\n")
            return

        # Check-and-register được đồng bộ để không nhận mới sau khi drain.
        with counter_lock:
            reject = draining.is_set()
            if not reject:
                active_requests += 1

        if reject:
            self.reply(503, "not accepting new requests\n")
            return

        try:
            if self.path == "/work":
                print("[WORK] started", flush=True)
                time.sleep(8)

                # Marker nằm trong named volume, không ở writable layer.
                Path("/data/last_completed.txt").write_text(
                    "work-finished\n", encoding="utf-8"
                )
                print("[WORK] finished", flush=True)
                self.reply(200, "work completed\n")
            elif self.path == "/":
                self.reply(200, "hello\n")
            else:
                self.reply(404, "not found\n")
        finally:
            with counter_lock:
                active_requests -= 1

    def log_message(self, fmt, *args):
        print("[HTTP] " + (fmt % args), flush=True)


class GracefulHTTPServer(ThreadingHTTPServer):
    # ThreadingHTTPServer mặc định có thể dùng daemon threads.
    # Chọn non-daemon để server_close đợi handler đang xử lý.
    daemon_threads = False
    block_on_close = True


server = GracefulHTTPServer(("0.0.0.0", 8000), DemoHandler)


def begin_drain(signum, frame):
    # Đồng bộ ranh giới đổi trạng thái với bước đăng ký request.
    with counter_lock:
        draining.set()
    print("[SIGNAL] pre-drain activated", flush=True)


def stop_server(signum, frame):
    with counter_lock:
        draining.set()
    print("[SIGNAL] SIGTERM: stop accepting, wait in-flight", flush=True)

    # shutdown() phải được gọi từ một thread khác với serve_forever().
    threading.Thread(target=server.shutdown, daemon=True).start()


signal.signal(signal.SIGUSR1, begin_drain)
signal.signal(signal.SIGTERM, stop_server)

print("[START] accepting HTTP :8000", flush=True)
server.serve_forever(poll_interval=0.1)

# server_close đợi các non-daemon request threads, kể cả /work còn chạy.
server.server_close()

with counter_lock:
    remaining = active_requests
print(f"[EXIT] remaining active requests: {remaining}", flush=True)
```

**Đọc kỹ mã lab:**

1. `/ready` trả 200 khi nhận việc, 503 sau pre-drain/SIGTERM.
2. Những request nghiệp vụ mới được kiểm tra cờ drain. Ứng dụng không đẩy thêm việc vào hàng xử lý sau khi đã chuyển trạng thái.
3. `active_requests` theo dõi số request nghiệp vụ đang chạy; cùng một lock bảo vệ bước đăng ký request và chuyển trạng thái draining.
4. `/work` ngủ 8 giây, sau đó ghi marker `work-finished` vào **named volume** và trả HTTP 200.
5. `SIGUSR1` chỉ chuyển sang draining, **không ngừng listener**; client có thể quan sát 503.
6. `SIGTERM` chuyển sang draining và gọi `server.shutdown()` từ thread khác, làm vòng accept kết thúc.
7. `server.daemon_threads = False` cùng `server_close()` cho phép đợi các handler đang chạy thay vì cho tiến trình thoát ngay. Đây là lựa chọn demo để chứng minh drain, không thay cho timeout ứng dụng production.
8. `protocol_version = "HTTP/1.0"` tránh giữ kết nối HTTP/1.1 vô hạn. Với server thực tế, cần chính sách timeout/connection close phù hợp.
9. Nếu còn request vượt `stop_grace_period`, Docker vẫn có thể cưỡng bức kết thúc. Vì vậy **đợi thread không giới hạn trong demo không phải phương án sản xuất**; cần deadline nội bộ và hủy tác vụ an toàn.

**Lưu ý về race:** demo dùng cùng `counter_lock` cho thao tác **kiểm tra-và-đăng-ký** request và **chuyển sang draining**. Request giành lock trước khi cờ được bật được tính là in-flight; request giành lock sau khi cờ bật bị từ chối. Điều này không đồng nghĩa mọi TCP connection đã được rút khỏi gateway hoặc một request tới sát thời điểm SIGUSR1 đều bị từ chối: kết quả phụ thuộc ranh giới đồng bộ thực tế. Trong production, còn phải phối hợp listener, connection draining, gateway và các worker không đi qua HTTP handler.

### 7.3. Tệp compose.yaml

```yaml
name: graceful-drain-lab

services:
  api:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/server.py"]
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
      - work_data:/data
    ports:
      - "127.0.0.1:18080:8000"
    stop_signal: SIGTERM
    stop_grace_period: 20s
    restart: "no"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=1).close()"
      interval: 2s
      timeout: 2s
      retries: 2
      start_period: 5s

  client:
    image: python:3.12-alpine
    command: ["sleep", "3600"]
    depends_on:
      api:
        condition: service_healthy

volumes:
  work_data: {}
```

Ý nghĩa:

- Service `api` chạy chương trình Python trực tiếp, không bọc bởi `sh -c`.
- Named volume `work_data` giữ marker hoàn thành sau khi container `api` dừng/tạo lại.
- Cổng `18080` là **host port**; client cùng network kết nối tới `api:8000`.
- `stop_grace_period: 20s` lớn hơn request demo 8 giây và đủ chỗ cho thao tác shutdown. **Không bảo đảm** kết thúc nếu host quá tải hoặc app bị treo.
- `restart: "no"` tránh cơ chế tự chạy lại che khuất việc quan sát trạng thái dừng trong lab.
- `/ready` được dùng làm healthcheck; khi pre-drain, health có thể chuyển unhealthy sau vài lượt probe, nhưng **Docker không tự stop container chỉ vì unhealthy**.
- `depends_on.condition: service_healthy` chỉ giúp `client` chờ khi **khởi động lần đầu**, không tự dừng client khi api chuyển unhealthy.
- Không khai báo database hay secret vì lab tập trung vào request drain; các tác động lên chúng sẽ được phân tích ở phần ứng dụng thực tế.

### 7.4. Preflight và khởi động

Đứng trong thư mục `graceful-drain-lab`:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose logs --tail=30 api
```

Khi healthcheck `/ready` thành công, `api` được báo healthy và `client` có thể được khởi động. Nếu `api` unhealthy từ đầu, kiểm tra tệp `app/server.py`, đường dẫn mount, port, Python exception và `docker inspect .State.Health` trước khi tiếp tục.

Từ máy có Docker Engine cục bộ, kiểm tra:

```bash
curl http://127.0.0.1:18080/ready
```

Dự kiến:

```text
ready
```

Với Engine từ xa, `127.0.0.1` trong mapping thuộc **host của Docker Engine**, không phải loopback laptop. Hãy ưu tiên các lệnh `docker compose exec client ...` để thử trong Docker network của lab.

### 7.5. Gửi một request chậm (Terminal A)

Mở **Terminal A** tại thư mục lab, chạy:

```bash
docker compose exec client python -c "import time,urllib.request; t=time.monotonic(); print(urllib.request.urlopen('http://api:8000/work',timeout=15).read().decode().strip()); print('elapsed_seconds',round(time.monotonic()-t,1))"
```

Lệnh chờ khoảng 8 giây để server xử lý `/work`. Đầu ra kỳ vọng **sau khi request kết thúc**:

```text
work completed
elapsed_seconds 8.0
```

Số giây chỉ là giá trị minh họa; thực tế có thể khác vì overhead và scheduling. **Không chạy pre-drain trước khi Terminal A bắt đầu nhận request**, nếu không request sẽ bị 503 thay vì trở thành in-flight.

### 7.6. Pre-drain bằng SIGUSR1 (Terminal B)

Khi Terminal A đang chờ và log api đã in `[WORK] started`, mở **Terminal B**, trong cùng thư mục:

```bash
docker compose logs --tail=15 api
docker compose kill -s SIGUSR1 api
```

Trong bài lab, SIGUSR1 được ứng dụng xử lý để **chuyển sang draining nhưng vẫn giữ tiến trình chạy**. Nếu gửi SIGUSR1 tới app khác chưa đăng ký handler, nó có thể kết thúc; không dùng thao tác này cho service thật khi chưa biết tín hiệu được hỗ trợ.

Kiểm tra request readiness mới từ service `client`:

```bash
docker compose exec client python -c "import http.client; c=http.client.HTTPConnection('api',8000,timeout=3); c.request('GET','/ready'); r=c.getresponse(); print('ready_http_status',r.status); r.read(); c.close()"
```

Dự kiến:

```text
ready_http_status 503
```

Kiểm tra request nghiệp vụ **mới**:

```bash
docker compose exec client python -c "import http.client; c=http.client.HTTPConnection('api',8000,timeout=3); c.request('GET','/work'); r=c.getresponse(); print('new_work_http_status',r.status); r.read(); c.close()"
```

Dự kiến:

```text
new_work_http_status 503
```

**Tại sao không dùng `urllib.request.urlopen` ở bước này?** Với response 503, `urllib.request` thường ném `HTTPError`; dùng `http.client` giúp đọc status 503 rõ ràng mà không xem đây là lỗi của tool.

### 7.7. Dừng API bằng SIGTERM, chờ in-flight rồi thoát

Trong Terminal B, khi Terminal A **còn đang xử lý** nếu kịp:

```bash
docker compose stop -t 20 api
```

`-t 20` là giới hạn của lệnh stop cho phép Docker chờ; Compose sẽ gửi tín hiệu dừng đã khai báo `SIGTERM`. Chương trình thực hiện:

1. Đặt/giữ `draining=true`.
2. Không nhận thêm connection mới sau khi `server.shutdown()` kết thúc accept loop.
3. Đợi handler `/work` còn in-flight.
4. Ghi marker và trả response nếu client vẫn kết nối.
5. In `[EXIT] remaining active requests: 0` rồi tự thoát.

Nếu request của Terminal A đã hoàn thành trước khi bạn chạy stop, vẫn có thể quan sát trình tự tín hiệu và exit nhưng **không còn chứng minh được stop đợi một request đang chạy**. Hãy thực hành lại với lần chạy mới, hoặc tăng thời gian `time.sleep` **chỉ trong lab**, đồng thời tăng `stop_grace_period` để phù hợp.

Dùng:

```bash
docker compose ps -a
docker compose logs --tail=60 api
```

Log mong đợi chứa các marker tương ứng:

```text
[WORK] started
[SIGNAL] pre-drain activated
[WORK] finished
[SIGNAL] SIGTERM: stop accepting, wait in-flight
[EXIT] remaining active requests: 0
```

**Thứ tự `[WORK] finished` và `[SIGNAL] SIGTERM` có thể hoán đổi** tùy bạn stop lúc nào. Điều cần chứng minh là request được chấp nhận trước khi drain **không bị kết thúc cưỡng bức** nếu còn đủ thời gian và app xử lý đúng.

### 7.8. Xem dữ liệu sau stop

Named volume `work_data` lưu marker. Có thể đọc bằng một container one-off chạy cùng volume của service `api` mà không publish host port:

```bash
docker compose run --rm --no-deps api python -c "from pathlib import Path; print(Path('/data/last_completed.txt').read_text().strip())"
```

Dự kiến:

```text
work-finished
```

Lệnh này tạo container **one-off** từ service để đọc dữ liệu; nó không khởi động lại long-running API. Nếu marker không tồn tại, kiểm tra log request, quyền mount và thời gian stop để biết request có thực sự hoàn thành không.

Để khởi động lại API với cờ draining được reset trong process mới:

```bash
docker compose up -d api
docker compose ps
```

Kiểm tra lại từ client:

```bash
docker compose exec client python -c "import http.client; c=http.client.HTTPConnection('api',8000,timeout=3); c.request('GET','/ready'); r=c.getresponse(); print(r.status); r.read(); c.close()"
```

Dự kiến in `200`. Có thể cần chờ API khởi động và healthcheck hoàn thành trước khi kiểm tra.

### 7.9. So sánh hành vi cưỡng bức dừng (chỉ mô tả)

Lệnh:

```bash
docker compose kill api
```

mặc định gửi SIGKILL. Nó **không** cho Python chạy handler graceful, không đợi flush hay ghi marker đang chờ. **Không cần thực hiện lệnh này trong lab** để hiểu sự khác nhau, và tuyệt đối không dùng thử trên database hoặc workload có dữ liệu quan trọng.

Nếu request đang thực thi bị cưỡng bức dừng, client có thể nhận lỗi, còn marker trong volume có thể chưa được ghi. Chạy lại container sau SIGKILL không tự làm request cũ hoàn tất. Đây là lý do cần retry/idempotency và lưu trạng thái công việc ở hệ thống bền vững.

### 7.10. Dọn lab không xóa dữ liệu nhầm

```bash
docker compose down
```

`down` thường xóa container và network của project, nhưng **giữ named volume** `work_data`. Chỉ khi bạn chủ ý bỏ toàn bộ marker lab mới cân nhắc:

```bash
docker compose down -v
```

`down -v` có thể xóa named volume. Không bao giờ dùng nó để “sửa” timeout, request lỗi hoặc shutdown handler trong một stack có database/volume quan trọng.

## 8. Cách đặt ngân sách thời gian dừng

Một chiến lược an toàn phải có cả **deadline bên ngoài** và **deadline nội bộ**, không chỉ tăng `stop_grace_period` vô hạn.

Ví dụ một dịch vụ có:

- pre-drain propagation dự kiến: 3 giây;
- request in-flight bình thường tối đa: 10 giây;
- flush/cleanup tối đa: 3 giây;
- phần dự phòng cho scheduler/network: vài giây.

Khi đó có thể thiết kế một pha pre-drain tách biệt trước `docker compose stop`, rồi đặt `stop_grace_period` đủ cho **thời gian drain sau SIGTERM + cleanup + dự phòng**. Nếu app đã bắt đầu drain trước stop, một số request có thể đã hoàn tất trước khi grace period bắt đầu. Những con số chỉ **minh họa**, không phải công thức áp dụng cho mọi API.

### 8.1. Phân biệt ba “đồng hồ”

| Đồng hồ | Bắt đầu khi nào | Ai quản lý | Ảnh hưởng |
|---|---|---|---|
| **Pre-drain delay** | Khi thông báo gateway/app không nhận request mới | Công cụ deploy + gateway/app | Cho định tuyến mới được cập nhật và client ngừng gửi |
| **Application drain deadline** | Khi app bắt đầu chờ in-flight | Ứng dụng | Quyết định khi nào kết thúc chờ, hủy công việc hoặc lưu trạng thái |
| **Docker stop grace** | Khi Docker gửi tín hiệu dừng | Docker Engine/Compose | Sau hạn có thể nhận SIGKILL |

Nếu application drain deadline dài hơn stop grace, Docker có thể SIGKILL trước khi app cleanup xong. Nếu app drain deadline quá ngắn, request hợp lệ chưa kịp hoàn thành. Cần đo bằng dữ liệu latency thực tế, độ dài message/stream và chi phí flush.

### 8.2. Những số đo nên thu thập

- `in_flight_requests` / số message đang xử lý.
- `draining` flag / thời điểm chuyển readiness false.
- `new_requests_rejected` trong giai đoạn drain.
- Thời gian từ nhận SIGTERM tới exit.
- Số request/transaction hoàn thành, bị hủy hoặc chuyển tiếp.
- Số lần Docker stop phải dùng SIGKILL (nếu có thể đo qua log/exit code).
- Lỗi kết nối của client trong lúc deploy/stop.
- Thời gian hồi phục readiness của instance mới.

Không ghi request body, token hoặc mật khẩu vào log để “chứng minh” drain. ID tương quan, trạng thái và số đếm là những tín hiệu phù hợp hơn.

## 9. Áp dụng vào stack API + PostgreSQL + Redis

Graceful shutdown thường diễn ra trong một hệ nhiều service. Giả sử:

```text
Client → Gateway → API → PostgreSQL
                     ↘ Redis / Queue
```

Một trình tự dừng API hợp lý:

1. Gateway ngừng gửi request mới tới instance API được rút.
2. API đặt `draining` và báo `/ready` không sẵn sàng.
3. API ngừng lấy message mới từ queue/consumer; giữ những message đã nhận đến khi hoàn tất hoặc trả lại an toàn.
4. API chờ in-flight, xử lý transaction database, flush dữ liệu cần thiết và ack message **sau khi** side effect đã thành công.
5. API đóng pool kết nối PostgreSQL/Redis; không ngắt DB trước khi API hoàn tất công việc đang sử dụng nó.
6. API thoát rồi mới để công cụ triển khai xử lý các dịch vụ phụ thuộc theo kế hoạch.
7. Khi triển khai phiên bản mới, instance mới đạt readiness trước khi nhận lưu lượng.

### 9.1. Compose có thứ tự dừng dependency, nhưng không thay nghiệp vụ

Compose có thể dùng `depends_on` và thiết kế thứ tự dừng để tránh dừng dependency quá sớm trong các trường hợp thông thường; tuy nhiên đây **không phải bảo đảm transaction đang xử lý đã hoàn tất**, cũng không là cơ chế quiesce một queue consumer.

Với database, cần điều phối thứ tự ứng dụng đóng kết nối/commit trước khi DB dừng. `depends_on: condition: service_healthy` chủ yếu phục vụ **startup readiness**, không phải “DB luôn healthy tới request cuối cùng”.

### 9.2. Secrets và dữ liệu bền vững khi shutdown

Khi server nhận SIGTERM:

- Không log nội dung secret để debug.
- Không xóa file secret đang được mount trước khi các thao tác cần credential hoàn tất.
- Đóng kết nối dùng token/mật khẩu theo chính sách ứng dụng.
- Với dữ liệu trong named volume, ghi/flush theo API của ứng dụng và filesystem; named volume **giữ dữ liệu qua recreate** nhưng không tự bảo đảm mọi transaction đã commit đúng.
- Nếu đang luân chuyển credential cùng lúc deploy, cần phối hợp server-side rotation và client cutover; graceful shutdown không tự giải quyết credential conflict.

**Không dùng `docker compose down -v` để ép DB “khởi tạo lại” sau một lần shutdown lỗi.** Đây là lệnh có thể xóa volume dữ liệu thật.

### 9.3. Background job/queue consumer phải ngừng claim trước

Với worker xử lý message:

```text
Running: poll → claim → work → commit/ack
Draining: stop poll → finish/rollback current work → ack/nack → close
Stopped:  no active message
```

Nếu dừng ngay sau khi claim nhưng trước ack, hàng đợi có thể chuyển message cho worker khác. Điều này thường là hành vi **at-least-once**. Thiết kế handler idempotent và transaction/outbox phù hợp; đừng hứa không có duplicate chỉ vì container nhận SIGTERM.

## 10. Các lỗi thiết kế và cách phân biệt

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `docker compose stop` thoát gần như tức thì, request đang chạy rớt | App không xử lý SIGTERM hoặc không đợi in-flight | Thêm handler, drain logic, thời gian chờ hữu hạn |
| Tăng `stop_grace_period` mà vẫn không thấy log shutdown | SIGTERM không đến app, shell PID 1 không forward | Kiểm tra `command`/`entrypoint`, dùng `exec`, `init` khi phù hợp |
| Client mới vẫn vào khi app đang dừng | Chưa đặt cờ draining; gateway chưa rút backend | Có readiness + chốt nhận việc; cấu hình upstream thực tế |
| `/ready` 503 nhưng client vẫn gửi request | Gateway không theo dõi readiness hoặc cập nhật chậm | Thiết kế pre-drain propagation, xác minh LB health discovery |
| Client nhận 503 trong pre-drain | App từ chối request mới đúng thiết kế, nhưng không có upstream thay thế | Thêm instance/gateway hợp lệ nếu cần liên tục dịch vụ; client retry |
| Request chậm bị ngắt sau gần đúng 10 giây | Docker grace mặc định hết hạn | Cấu hình `stop_grace_period` phù hợp và giới hạn drain nội bộ |
| Request không bao giờ kết thúc, stop chờ đến SIGKILL | Long-poll/stream/lock hoặc handler bị treo | Deadline cho stream, cancellation và rollback an toàn |
| Container `unhealthy` nhưng vẫn chạy | Healthcheck không điều khiển restart theo mặc định | Xem `docker inspect .State.Health`; không nhầm với SIGTERM |
| `restart: always` làm container chạy lại sau lỗi | Tiến trình thoát/Engine restart theo policy | Phân biệt restart policy và readiness/draining |
| Chạy `docker compose kill api` làm request mất | SIGKILL mặc định, không cleanup | Chọn stop thông thường và handler thích hợp |
| DB báo lỗi sau khi API restart trong deploy | Đóng DB quá sớm hoặc chưa flush/commit | Sắp xếp thứ tự dừng và transaction, kiểm tra logs |
| Worker xử lý trùng message khi thay phiên bản | Message đã claim chưa ack và bị giao lại | Idempotency, ack sau commit, checkpoint và retry |
| HTTP healthcheck vẫn báo ready khi app đã draining | Readiness endpoint không đọc trạng thái drain hoặc container chưa nhận code mới | Sửa app/healthcheck và recreate theo cấu hình |
| Trên laptop không thấy cổng 18080 của remote Engine | `127.0.0.1` thuộc host của Docker Engine từ xa | Kiểm tra context, dùng network/tunnel hợp lệ |

### 10.1. Lệnh điều tra ít phá dữ liệu

```bash
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=100 api
```

Khi cần xác minh stop signal/timeouts của **container hiện tại**:

```bash
docker inspect <container-id> --format '{{json .Config.StopSignal}}'
docker inspect <container-id> --format '{{json .HostConfig.StopTimeout}}'
```

`<container-id>` là placeholder, thay bằng ID thực từ `docker compose ps -q api`. Metadata cho biết một phần cấu hình tạo container, **không chứng minh ứng dụng có handler hoặc đợi request**.

Kiểm tra PID1 và cây tiến trình khi image có công cụ phù hợp:

```bash
docker compose exec api ps -o pid,ppid,args
```

Lệnh `ps` không có trên mọi image tối giản; nếu thiếu, hãy đọc Dockerfile và dùng công cụ quan sát được phép của Engine. Không cài thêm package thủ công vào container production chỉ để chẩn đoán rồi quên ghi lại thay đổi.

### 10.2. Kiểm chứng shutdown không chỉ bằng exit code

Kết quả exit code 0 là một tín hiệu hữu ích, nhưng để xác nhận drain đúng cần đối chiếu:

- Không có request **mới** được chấp nhận sau khi gate drain có hiệu lực.
- Request **đang chạy** được hoàn tất hoặc hủy theo chính sách đã công bố.
- Đủ thời gian trước SIGKILL.
- Dữ liệu/transaction nhất quán và client có phản hồi/khả năng retry hợp lệ.
- Gateway đã rút instance cũ và instance mới nhận request bình thường.
- Không rò rỉ connection, lock, file descriptor hoặc unacked message.

## 11. Những giới hạn không nên hứa quá mức

### 11.1. Một container Compose không tạo thành zero-downtime deployment

Nếu chỉ có **một instance API** publish `127.0.0.1:18080`, sau khi stop sẽ không còn backend tại cổng đó. Dù request cũ kết thúc an toàn, request mới sẽ gặp 503 hoặc connection refused. **Graceful shutdown bảo vệ công việc đã nhận; không tự bảo đảm availability liên tục.**

Để deploy ít gián đoạn, cần topology có nhiều instance được điều phối, gateway thật sự theo dõi readiness, chính sách routing, connection draining và cách triển khai/cắt chuyển hợp lệ. Compose hỗ trợ dựng nhiều container nhưng không phải trình điều phối zero-downtime đầy đủ.

### 11.2. Không thể cứu transaction sau SIGKILL bằng handler

Khi Docker gửi SIGKILL, ứng dụng không chạy tiếp cleanup code. Thứ có thể cứu dữ liệu là thiết kế durability: WAL/transaction của database, write-ahead log, idempotency key, retry/replay và checkpoint. Named volume một mình không bảo đảm nghiệp vụ hoàn tất hoặc client nhận phản hồi.

### 11.3. Cần thử trong đúng môi trường

Tín hiệu POSIX và `SIGUSR1` trong lab dựa trên Linux containers. Hành vi trên Windows containers hoặc runtime đặc biệt có thể khác. Với Docker Desktop/remote host, đường đi host port, network và filesystem khác môi trường Linux native. Không dùng script lab như mẫu production mà chưa đánh giá concurrency, timeout và security.

## 12. Checklist trước khi triển khai/dừng một service

1. **Đường nhận request mới là gì?** HTTP listener, gateway, queue consumer hay scheduler?
2. **Có cơ chế pre-drain không?** Flag nội bộ, readiness 503, rút upstream và chờ propagation.
3. **Ứng dụng có chốt không nhận việc mới không?** Không chỉ trông vào load balancer.
4. **Có đếm và đợi in-flight không?** Có timeout/cancellation/rollback hữu hạn và xử lý race.
5. **Tín hiệu đến đúng tiến trình không?** Dạng exec, PID 1, `init` và signal handler.
6. **Stop signal đúng không?** `SIGTERM` mặc định hay tín hiệu đặc biệt đã được app hỗ trợ.
7. **stop_grace_period đủ không?** Tính theo latency thực tế, cleanup và phần dự phòng.
8. **Có kết nối/stream dài không?** Đặt deadline, thông báo close và retry hợp lệ.
9. **Healthcheck/readiness có phản ánh drain không?** Tránh tiếp tục báo healthy khi đã ngừng nhận.
10. **Dữ liệu, secrets và queue có được hoàn tất an toàn không?** Flush, commit/rollback, ack/nack, checkpoint.
11. **Đã thử request chậm song song với stop chưa?** Quan sát log, response, dữ liệu bền vững và exit code.
12. **Có phương án ứng dụng mới nhận request không?** Single-instance Compose không tự loại bỏ downtime.
13. **Có tránh thao tác phá dữ liệu không?** Không dùng `down -v` hoặc `kill` không cần thiết.

## 13. Bài tập tự kiểm tra

### Câu 1 — Tại sao phải chặn request mới trước?

Một API có một request 8 giây đang chạy. Khi SIGTERM tới, server vẫn nhận thêm request mỗi giây và chờ “tất cả request hoàn thành”. Hệ quả?

**Đáp án:** Số in-flight có thể không về 0 trước deadline vì vẫn có request mới. Cần **ngừng nhận** trước, sau đó mới chờ phần công việc đã chấp nhận hoàn tất.

### Câu 2 — Readiness 503 có làm Compose ngừng route không?

API đổi `/ready` thành 503. Compose có tự rút service khỏi proxy ngoài hoặc đóng host port không?

**Đáp án:** Không tự động. Healthcheck của Compose chỉ cung cấp trạng thái; phải có gateway/service discovery thật sự dùng readiness hoặc app tự từ chối/đóng listener.

### Câu 3 — Vì sao stop_grace_period không đủ?

Compose có `stop_grace_period: 45s`, nhưng app là con của shell PID1 không forward SIGTERM. Đợi 45 giây có bảo đảm request hoàn tất không?

**Đáp án:** Không. App có thể không nhận tín hiệu và không bắt đầu drain. Cần sửa `entrypoint`/`command` dùng `exec` hoặc signal forwarding phù hợp, sau đó kiểm chứng handler.

### Câu 4 — SIGTERM khác SIGKILL ra sao?

So sánh `docker compose stop api` với `docker compose kill api`.

**Đáp án:** `stop` dùng stop signal (mặc định SIGTERM) và chờ một thời gian trước khi cưỡng bức; `kill` mặc định gửi SIGKILL ngay, không để handler cleanup thực hiện.

### Câu 5 — Request đang chạy có được phép hoàn tất không?

App đã đánh dấu draining và trả 503 cho `/ready`. Một request `/work` đã được chấp nhận trước drain vẫn chạy 6 giây. Có nên hủy ngay chỉ vì readiness 503?

**Đáp án:** Không nhất thiết. Một mục tiêu của drain là **cho in-flight hoàn tất** trong deadline. Nếu vượt deadline, cần hủy/rollback an toàn theo chính sách.

### Câu 6 — Healthcheck và restart policy

Container chuyển `unhealthy` nhưng PID 1 vẫn chạy. `restart: unless-stopped` có tự restart chỉ vì unhealthy không?

**Đáp án:** Không trong Docker Engine/Compose thông thường. Restart policy quản lý khi container thoát và một số tình huống của Engine; healthcheck chỉ cập nhật trạng thái khỏe.

### Câu 7 — Gateway có ích thế nào?

Khi thay một instance API trong hệ thống có nhiều instance và load balancer, tại sao cần pre-drain trước SIGTERM?

**Đáp án:** Để gateway có thời gian ngừng gửi request mới tới instance sắp dừng. Nếu SIGTERM đến ngay, gateway có thể vẫn gửi traffic cho backend đã dừng, gây connection refused/503. App vẫn phải có cơ chế chặn request mới như lớp bảo vệ cuối.

### Câu 8 — Database commit nhưng client timeout

Một request đã commit DB thành công, nhưng Docker SIGKILL trước khi HTTP response gửi xong. Client retry tạo thêm đơn hàng. Graceful shutdown tự đảm bảo không trùng dữ liệu chưa?

**Đáp án:** Chưa. Cần thiết kế **idempotency key**, transaction/outbox hoặc cơ chế xử lý duplicate; chỉ tăng grace period không tạo guarantee exactly-once.

### Câu 9 — Dữ liệu trong named volume còn nhưng request mất?

Lab ghi marker `/data/last_completed.txt` vào named volume. Nếu container bị SIGKILL trước khi ghi marker, `down` rồi `up` có tự tạo marker không?

**Đáp án:** Không. Named volume giữ **những gì đã thực sự được ghi**, không tự hoàn tất request đang chạy. Cần retry/recovery đúng nghiệp vụ.

### Câu 10 — Có cần tăng stop_grace_period vô hạn?

Một WebSocket session có thể tồn tại 2 giờ. Cấu hình `stop_grace_period: 2h` có phải cách tối ưu để shutdown an toàn không?

**Đáp án:** Không thường là lựa chọn tốt. Nên thiết kế thông báo đóng phiên, reconnect/resume, deadline và state checkpoint; thời gian chờ vô hạn gây khó triển khai và không giải quyết recovery.

---

## Tài liệu tham khảo

- [Docker Docs — Compose container specification: stop_signal, stop_grace_period và init](https://docs.docker.com/reference/compose-file/container-spec/)
- [Docker Docs — docker compose stop và tùy chọn --timeout](https://docs.docker.com/reference/cli/docker/compose/stop/)
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Docs — docker compose kill](https://docs.docker.com/reference/cli/docker/compose/kill/)
- [Docker Docs — Docker container stop, SIGTERM và SIGKILL](https://docs.docker.com/reference/cli/docker/container/stop/)
- [Docker Docs — docker compose restart](https://docs.docker.com/reference/cli/docker/compose/restart/)
- [Docker Docs — Compose healthcheck và depends_on](https://docs.docker.com/reference/compose-file/services/)
- [Docker Docs — Dockerfile STOPSIGNAL và exec/shell form](https://docs.docker.com/reference/dockerfile/)
- [Python Docs — socketserver: shutdown, daemon_threads, block_on_close](https://docs.python.org/3/library/socketserver.html)
- [Python Docs — signal handlers](https://docs.python.org/3/library/signal.html)

**Ghi nhớ:** Graceful shutdown đúng bắt đầu từ **chuyển sang draining, báo not-ready và ngừng nhận request mới**, rồi mới **đợi in-flight, flush/commit/rollback và thoát trong giới hạn `stop_grace_period`**. Docker Compose gửi tín hiệu dừng nhưng không viết thay logic của ứng dụng, không tự điều phối load balancer và không bảo đảm zero-downtime. Khi triển khai, kiểm tra tín hiệu tới đúng PID 1, kiểm thử request chậm song song với `docker compose stop`, giữ named volume và xây dựng timeout/idempotency để giảm mất dữ liệu khi không thể dừng êm.
