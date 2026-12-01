# Cập nhật từng service và đánh giá ảnh hưởng đến phụ thuộc

Trong một ứng dụng Docker Compose, nhiều service cùng hoạt động nhưng không có cùng vòng đời. Một thay đổi nhỏ ở API có thể khiến worker mất kết nối trong vài giây; nâng cấp database có thể cần migration tương thích ngược; cập nhật proxy có thể tạm làm gián đoạn những request đang xử lý. Nếu chạy lại toàn bộ stack sau mỗi lần sửa, ta dễ tạo downtime và sự cố dữ liệu không cần thiết.

Docker Compose cho phép chỉ định **một hoặc một số service** trong nhiều thao tác như `build`, `pull`, `up`, `logs`, `stop`, `restart`. Tuy nhiên, **chỉ định một service không có nghĩa mọi phụ thuộc và người tiêu thụ service đó đều không bị ảnh hưởng**. Cần phân biệt hai loại ảnh hưởng:

- **Ảnh hưởng điều khiển (control-plane):** Compose tạo lại, khởi động, dừng hoặc cập nhật container nào theo lệnh, `depends_on` và cấu hình.
- **Ảnh hưởng ứng dụng (data-plane):** kết nối TCP đang mở, DNS, transaction, queue, cache, dữ liệu lưu trữ và lưu lượng người dùng bị tác động thế nào.

Bài thuộc chương **Vận hành Compose**, module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Mục tiêu là cập nhật có kiểm soát một service, đo được ảnh hưởng lên các service phụ thuộc, phân biệt `restart` với `recreate`, bảo toàn volume và biết khi nào cần kế hoạch migration, rollback hoặc orchestrator chuyên dụng.

## 1. Mô hình phụ thuộc: cập nhật một service không chỉ là thay một container

Xét ứng dụng gồm:

- `db`: Redis làm nơi giữ dữ liệu mẫu.
- `api`: API đọc Redis và phục vụ HTTP.
- `consumer`: ứng dụng gọi API định kỳ.

~~~mermaid
flowchart LR
    USER["Client bên ngoài"] -->|"Host port đã publish"| API["api"]
    CON["consumer"] -->|"HTTP api:8000"| API
    API -->|"Redis db:6379"| DB[("db")]
    DB --> VOL[("Named volume<br/>redis_data")]
~~~

Quan hệ phụ thuộc có hai chiều cần đánh giá:

| Khi thay đổi | Thành phần có thể bị ảnh hưởng | Loại tác động |
| --- | --- | --- |
| `consumer` | Chủ yếu consumer và queue/job do nó xử lý | Tạm ngừng xử lý, duplicate task khi retry |
| `api` | Consumer và client bên ngoài | Đứt kết nối, request lỗi, DNS/IP container mới |
| `db` | API, rồi gián tiếp consumer và client | Timeout, mất connection pool, transaction/cache thay đổi |
| Network `backend` | Mọi service gắn vào network đó | Connectivity, địa chỉ IP, routing, DNS |
| Volume `redis_data` | Những service dùng dữ liệu hoặc DB | Mất dữ liệu/không tương thích schema nếu sai thao tác |
| Config/secret dùng chung | Các service được cấp tệp đó | Cần reload, recreate, rotation đồng bộ |
| Image tag dùng lại | Các lần pull/recreate về sau | Có thể nhận artifact mới dù chuỗi tag không đổi |

**Mối liên hệ trực tiếp trong `depends_on` chưa chắc phản ánh toàn bộ sự phụ thuộc nghiệp vụ.** Một service không khai báo `depends_on` vẫn có thể gọi API qua network hoặc thông qua queue. Khi đánh giá phạm vi ảnh hưởng, phải kết hợp **Compose model, sơ đồ mạng, lưu lượng thực và dữ liệu**.

### 1.1. Những câu hỏi trước khi sửa service

1. Đang thao tác **Docker context, Compose project, profile và bộ file cấu hình nào**?
2. Service được cập nhật dùng **image từ registry** hay **image build từ source**?
3. Thay đổi là code/image, environment/command, mount, port, healthcheck, network hay secret/config?
4. Có service nào gọi trực tiếp hoặc gián tiếp service này?
5. Các client có retry/reconnect, backoff và timeout không?
6. Có **persistent volume** hoặc migration cần backup và kiểm tra tương thích không?
7. Có sẵn log, metrics, healthcheck, smoke test và cách rollback không?
8. Standalone Compose có đủ đáp ứng yêu cầu downtime không?

## 2. Những thao tác Compose thường được dùng để cập nhật service

| Lệnh | Hành vi chính | Có áp cấu hình/image mới cho container đang chạy? |
| --- | --- | --- |
| `docker compose build api` | Build hoặc rebuild image của `api` khi có `build:` | **Chưa**; container hiện có không tự đổi |
| `docker compose pull api` | Pull image được tham chiếu cho service | **Chưa**; container đang chạy vẫn dùng image đã tạo trước đó |
| `docker compose up -d api` | Tạo/khởi động, có thể recreate khi config/image thay đổi; mặc định xét dependencies | **Có thể**, theo model và tình trạng service |
| `docker compose up -d --no-deps api` | Cập nhật `api` mà không khởi động thêm service phụ thuộc của `api` | **Có**, nếu cần recreate |
| `docker compose up -d --no-deps --build api` | Build trước khi start/update service `api` | **Có** đối với service có build hợp lệ |
| `docker compose up -d --force-recreate api` | Tạo lại service ngay cả khi không phát hiện thay đổi | **Có**, gián đoạn có thể xảy ra |
| `docker compose restart api` | Restart container đã tồn tại | **Không áp thay đổi Compose YAML** vào container cũ |
| `docker compose stop api` | Dừng service container | Không cập nhật model |
| `docker compose start api` | Start container đã tạo và đang dừng | Không tạo container mới/không áp model mới |
| `docker compose run --rm api COMMAND` | Chạy **container one-off** từ cấu hình service | Không thay service lâu dài; dành cho job/test |
| `docker compose down` | Dừng và xóa containers/networks của project | Tác động **toàn project**, không phải cách cập nhật một service |

**Lưu ý:** `up` có thể recreate container khi image hoặc configuration thay đổi, và thường giữ những mounted volumes theo quy tắc của Docker/Compose. Tuy nhiên, nó **không có bảo đảm zero-downtime** cho một service chỉ có một replica.

### 2.1. docker compose restart khác docker compose up

Ví dụ bạn sửa:

~~~yaml
services:
  api:
    image: example/api:2.0
    environment:
      LOG_LEVEL: warning
~~~

Nếu container `api` đang dùng `example/api:1.0`, gọi:

~~~bash
docker compose restart api
~~~

chỉ restart **container đã tồn tại**. Nó không thay image ID hay cập nhật `LOG_LEVEL` trong cấu hình tạo container.

Muốn Compose áp model mới:

~~~bash
docker compose up -d --no-deps api
~~~

Compose sẽ đối chiếu model/image và recreate service khi phù hợp. Sau đó cần **kiểm tra container mới** bằng `docker inspect`, `docker compose ps`, logs và smoke tests.

### 2.2. --no-deps là gì và không phải gì?

`--no-deps` trong `docker compose up` nghĩa là **không khởi động những service được khai báo là dependencies của service được chọn**.

Ví dụ `api` phụ thuộc `db`:

~~~bash
docker compose up -d --no-deps api
~~~

Sẽ không tự khởi động `db` chỉ vì `api` cần nó. Điều này hữu ích khi `db` đã chạy và bạn chỉ muốn cập nhật API; nhưng cũng có thể khiến API startup **thất bại** nếu database đang dừng, chưa sẵn sàng hoặc không tương thích.

**`--no-deps` không có nghĩa “các service khác chắc chắn không chịu ảnh hưởng về kết nối, dữ liệu hoặc người dùng”.** Nó chỉ giới hạn một phần hành vi điều khiển của Compose. Đồng thời, các quy tắc `depends_on.restart` và tác động từ explicit Compose operations cần được đánh giá riêng theo file thực tế và phiên bản Compose.

### 2.3. Build và pull phải đi đúng nguồn image

Với service có `build:`:

~~~yaml
services:
  api:
    build: ./api
    image: team/api:local
~~~

quy trình phát triển thường là:

~~~bash
docker compose build api
docker compose up -d --no-deps api
~~~

Với service dùng image từ registry:

~~~yaml
services:
  api:
    image: registry.example.com/team/api:2.0
~~~

quy trình thường là:

~~~bash
docker compose pull api
docker compose up -d --no-deps api
~~~

`registry.example.com` chỉ là địa chỉ minh họa. Nếu dùng tag có thể thay đổi, nên xác minh registry digest, nguồn artifact, SBOM/provenance và policy phát hành. **Pull thành công không đồng nghĩa container đang chạy đã được cập nhật**.

## 3. Up nhắm vào service và phạm vi tự động thay đổi

Theo hành vi Compose CLI thông thường, `docker compose up -d api` có thể khởi động những dependency chưa chạy và có thể recreate một container khi nhận thấy image/config thay đổi. Điều này khác với `up --no-deps api`.

~~~bash
# Có thể bắt đầu cả dependency cần thiết theo model
docker compose up -d api

# Không khởi động dependency chỉ vì api yêu cầu
docker compose up -d --no-deps api
~~~

Trước khi thực hiện, xem **đúng model cuối**:

~~~bash
docker compose config --quiet
docker compose config --services
docker compose config
~~~

Nếu dự án dùng `-f compose.yaml -f compose.prod.yaml`, `-p ten-project`, `--profile` hay `--env-file`, phải dùng **cùng giá trị** cho thao tác config và up. Nếu dùng khác bộ file hay biến, container được tạo có thể không phải cấu hình vừa được duyệt.

### 3.1. --force-recreate không có nghĩa chỉ service thay đổi cần thiết

~~~bash
docker compose up -d --no-deps --force-recreate api
~~~

Dùng khi thực sự cần tạo lại `api` dù Compose không phát hiện model/image thay đổi. Tác động:

- Container cũ dừng và bị thay bằng container mới.
- Network endpoint/IP có thể khác.
- Kết nối TCP đang mở tới container cũ bị ngắt.
- Dữ liệu trong writable layer không được coi là nguồn lưu trữ bền vững khi container bị recreate.
- Named volumes thường được gắn lại, nhưng cần kiểm tra source và target.
- **Không tự bảo đảm zero-downtime** khi service chỉ có một container.

Tùy chọn đối lập `--no-recreate` ngăn tạo lại containers đã tồn tại ngay cả khi model/image khác. Không nên dùng nó trong release cần áp cấu hình mới rồi cho rằng `up` đã cập nhật.

### 3.2. --renew-anon-volumes và rủi ro dữ liệu

`up` hỗ trợ tùy chọn `-V` / `--renew-anon-volumes` để **tạo lại anonymous volumes** thay vì lấy dữ liệu từ volume của container trước. Đây có thể là thao tác phá hủy dữ liệu còn cần thiết.

**Named volume** như `db_data:/var/lib/...` có vòng đời riêng và thường được tái sử dụng. Nhưng vẫn phải xác minh loại mount thực tế, vì một image có thể tự khai báo `VOLUME` tạo anonymous volume không mong đợi.

Không dùng `docker compose down -v`, `docker volume prune` hoặc `up -V` như cách “cập nhật sạch” trên stack có dữ liệu thật.

## 4. Phụ thuộc khai báo: depends_on nói gì?

Compose có thể khai báo:

~~~yaml
services:
  db:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
~~~

`depends_on` giúp Compose sắp xếp/đánh giá **thứ tự khởi động và dừng** cho các thao tác mà nó quản lý. Các điều kiện thường gặp:

| Điều kiện | Ý nghĩa chủ đạo | Điều không bảo đảm |
| --- | --- | --- |
| `service_started` | Dependency được bắt đầu | Ứng dụng đã thực sự sẵn sàng |
| `service_healthy` | Chờ dependency có healthcheck đạt healthy theo điều kiện hỗ trợ | Luôn khỏe về sau |
| `service_completed_successfully` | Chờ job phụ thuộc hoàn tất thành công | Tự lặp migration đúng một lần cho mọi lần deploy |

**`depends_on` không tự biến ứng dụng thành resilient distributed system.** Sau startup, DB vẫn có thể chết, mạng vẫn có thể lỗi và API vẫn phải xử lý reconnect/timeouts.

### 4.1. depends_on.restart: true là một trường hợp riêng

~~~yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
        restart: true
~~~

Theo tài liệu Compose, khi **Compose trực tiếp thực hiện một số thao tác cập nhật/restart `db`**, phụ thuộc `api` có thể được restart theo `depends_on.restart: true` để thiết lập lại kết nối.

Điều này **khác** trường:

~~~yaml
services:
  api:
    restart: unless-stopped
~~~

là **restart policy của container** theo vòng đời PID 1.

**Không nhầm hai tính năng**:

- `depends_on.restart: true` theo explicit Compose operation, cần phiên bản hỗ trợ.
- `restart: unless-stopped` ở cấp service áp theo lifecycle container.
- Không trường nào tự khiến container **unhealthy** được restart chỉ vì healthcheck thất bại trong standalone Docker Engine.
- Một container bị runtime tự restart sau crash **không tự đồng nghĩa** mọi service phụ thuộc được Compose restart theo `depends_on.restart`.

Vì vậy, khi muốn thao tác **chỉ một service**, cần kiểm tra các service khác có khai báo `depends_on.restart: true` không, rồi quan sát `docker compose ps` và sự kiện thực tế.

### 4.2. Dependency graph không tự tạo chính sách traffic draining

Kể cả khi API chờ DB healthy khi khởi động, Compose cũng **không tự drain tất cả request đang chạy, đảm bảo giao dịch hoàn tất, tạo connection pool mới hoặc chạy migration tương thích**. Những việc này thuộc ứng dụng, gateway, bộ điều phối và quy trình vận hành.

Nếu API phục vụ người dùng thật và có một replica, recreate có thể gây downtime. Nếu cần không gián đoạn, cân nhắc blue/green, nhiều instances sau load balancer hoặc orchestrator có rolling update/traffic management phù hợp.

## 5. Phụ thuộc thực tế: đánh giá tác động ngược xuôi

Đồ thị thường được vẽ từ **consumer tới provider**:

~~~text
consumer → api → db
~~~

Nhưng khi cập nhật `api`, tác động có thể lan **ngược về consumer**:

~~~mermaid
flowchart LR
    API["api bị recreate"] --> NET["Kết nối cũ bị đóng<br/>IP container có thể đổi"]
    NET --> CON["consumer nhận lỗi/timeout"]
    CON --> RETRY["DNS lookup mới<br/>retry/backoff"]
    RETRY --> RECOVER["Khôi phục nếu API sẵn sàng"]
~~~

Hãy đánh giá theo bảng sau:

| Hạng mục | Nếu cập nhật provider | Cần làm ở consumer |
| --- | --- | --- |
| TCP/HTTP keep-alive | Kết nối cũ có thể bị reset | Retry có timeout, tạo kết nối mới |
| Docker DNS | Service name thường giữ, IP container có thể đổi | Re-resolve DNS, tránh cache IP quá lâu |
| gRPC/WebSocket | Stream dài bị gián đoạn | Reconnect, resume nếu ứng dụng hỗ trợ |
| Redis/DB connections | Connection pool hỏng khi DB restart | Detect stale connections, retry và transaction safety |
| Queue jobs | Job đang chạy có thể bị xử lý dở | Ack đúng thời điểm, idempotency, deduplication |
| Migration/schema | Phiên bản API cũ và mới dùng chung dữ liệu | Expand–migrate–contract, compatibility tests |
| Shared volume | Các service dùng chung dữ liệu bị ảnh hưởng bởi ghi/xóa | Backup, concurrency control và ownership |
| Secrets/certs | File/connection có thể cần nạp lại | Rotation theo pha, hỗ trợ old/new credentials |
| Metrics/tracing | Một khoảng lỗi ngắn có thể xuất hiện | Theo dõi SLO và cảnh báo hợp lý |

**Không dùng service name ổn định để kết luận kết nối không bị gián đoạn.** DNS giúp tìm endpoint mới; TCP connections đã mở tới container cũ không được tự chuyển tiếp sang container mới.

## 6. Thực hành: cập nhật riêng API trong stack Redis–API–consumer

Bài thực hành minh họa những gì Compose làm và những gì **ứng dụng phải tự làm**. Sử dụng Redis cho dữ liệu thử nghiệm, Python HTTP server tự tạo bằng standard library và BusyBox làm consumer. Không cần thêm Dockerfile.

**Điều kiện:**

- Docker Engine chạy Linux containers và Docker Compose plugin hiện đại.
- Có thể pull `redis:7-alpine`, `python:3.13-alpine` và `busybox:1.36`.
- Host port TCP `18093` chưa được sử dụng; không có project `compose-rollout-lab` thuộc người khác.
- Chạy trên lab/local, không chạy trên production/shared host mà chưa có thẩm quyền.
- Dùng dữ liệu giả; Redis trong ví dụ **không bật xác thực** và không publish ra host.

### 6.1. Tạo compose.yaml

Trong một thư mục riêng tên `compose-rollout-lab`, tạo file sau:

~~~yaml
name: compose-rollout-lab

services:
  db:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    networks: [backend]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

  api:
    image: python:3.13-alpine
    environment:
      API_REVISION: "v1"
    command:
      - python
      - -u
      - -c
      - |
        import os
        import socket
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/ready":
                    try:
                        with socket.create_connection(("db", 6379), timeout=2) as conn:
                            conn.sendall(b"*1\r\n$4\r\nPING\r\n")
                            ok = conn.recv(16).startswith(b"+PONG")
                    except OSError:
                        ok = False
                    status = 200 if ok else 503
                    body = b"ready\n" if ok else b"db unavailable\n"
                elif self.path == "/":
                    status = 200
                    body = (os.environ.get("API_REVISION", "unknown") + "\n").encode()
                else:
                    status = 404
                    body = b"not found\n"
                self.send_response(status)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    ports:
      - "127.0.0.1:18093:8000"
    networks: [backend]
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

  consumer:
    image: busybox:1.36
    command:
      - sh
      - -c
      - |
        while :; do
          wget -qO- -T 2 http://api:8000/ || true
          sleep 5
        done
    networks: [backend]
    depends_on:
      api:
        condition: service_healthy

networks:
  backend: {}

volumes:
  redis_data: {}
~~~

**Giải thích hoạt động:**

- `db` dùng một named volume `redis_data` để giữ dữ liệu qua lần recreate.
- `api` có hai endpoint: `/` trả `API_REVISION`, `/ready` thử lệnh `PING` tới Redis bằng socket TCP và trả HTTP 200/503.
- `consumer` liên tục gọi `http://api:8000/` theo DNS service trong mạng Compose; vòng lặp dùng `wget` và `sleep` để dễ nhìn thấy thay đổi.
- `api` chờ `db` healthy ở startup; `consumer` chờ `api` healthy. **Không khai báo `depends_on.restart: true`** trong lab để dễ quan sát việc các consumer không mặc nhiên bị restart khi API được cập nhật.
- Chỉ API có host port `127.0.0.1:18093`; Redis không mở cổng cho host.

**Giới hạn của lab:** Redis không xác thực, các image dùng tag thay vì pin digest, API Python chỉ là server thực hành và `consumer` bỏ qua lỗi HTTP. Production cần authentication, TLS, image verification, retry có kiểm soát, metrics và xử lý trạng thái job.

### 6.2. Preflight trước khi up

Trong thư mục chứa `compose.yaml`:

~~~bash
docker context show
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config

# Chỉ đọc metadata project đã có, không xóa
docker compose ps -a
~~~

Nếu project name trùng với một stack khác đã tồn tại, **đổi `name:` trước khi chạy**, không dùng `down` để “dọn” tài nguyên của người khác. Đảm bảo port 18093 còn trống. Cẩn thận nếu CLI trỏ tới Docker context remote: published port nằm trên host daemon, không nhất thiết trên laptop.

### 6.3. Khởi động lần đầu và ghi nhận baseline

~~~bash
docker compose up -d --wait --wait-timeout 90

docker compose ps
docker compose logs --tail 30 db
docker compose logs --tail 30 api
docker compose logs --tail 30 consumer

curl -fsS http://127.0.0.1:18093/
curl -fsS http://127.0.0.1:18093/ready
~~~

Kết quả HTTP dự kiến:

~~~text
v1
ready
~~~

Nếu môi trường/phiên bản Compose không hỗ trợ `--wait` hoặc `--wait-timeout`, dùng `up -d` rồi kiểm tra `ps`, health, logs và retry lệnh `curl` sau khi ready. **`--wait` giúp xác nhận running/healthy theo model, không bảo đảm mọi luồng nghiệp vụ đều thành công.**

Ghi lại container IDs của ba service:

~~~bash
docker compose ps -q db
docker compose ps -q api
docker compose ps -q consumer
~~~

Với Bash, có thể lưu baseline:

~~~bash
API_BEFORE="$(docker compose ps -q api)"
CONSUMER_BEFORE="$(docker compose ps -q consumer)"
printf 'api before: %s\nconsumer before: %s\n' "$API_BEFORE" "$CONSUMER_BEFORE"
~~~

Không cần lưu ID vào file ngoài học liệu; đây chỉ là biến shell trong môi trường thực hành của người học.

### 6.4. Tạo một dữ liệu mẫu trong named volume

~~~bash
docker compose exec -T db redis-cli SET course:marker preserved
docker compose exec -T db redis-cli GET course:marker
~~~

Kết quả của lệnh `GET` dự kiến là `preserved`. Mục đích kiểm chứng rằng khi cập nhật **service khác**, Redis và named volume không bị thay đổi vô tình.

### 6.5. Tạo compose.release.yaml chỉ override API

Tạo file thứ hai cạnh `compose.yaml`:

~~~yaml
services:
  api:
    environment:
      API_REVISION: "v2"
~~~

Override này đổi `API_REVISION` chứ không đổi image, volumes, networks hay dependency model. Nó đủ để Compose xem service `api` có thay đổi cấu hình và có thể cần recreate.

Xác minh effective config trước khi triển khai:

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.release.yaml \
  config --quiet

docker compose \
  -f compose.yaml \
  -f compose.release.yaml \
  config
~~~

Hãy kiểm tra `api.environment.API_REVISION` là `v2`; phần `db` và `consumer` giữ nguyên cấu hình như trong base file.

### 6.6. Cập nhật riêng API

~~~bash
docker compose \
  -f compose.yaml \
  -f compose.release.yaml \
  up -d --no-deps api
~~~

Đây là **lệnh trung tâm** của bài:

- Compose xử lý service `api` và thấy `environment` đã thay đổi.
- Container API cũ thường bị dừng và recreate để áp config mới.
- `--no-deps` tránh tự khởi động các dependencies của `api`, ví dụ `db`, chỉ vì lệnh `up api`.
- Redis vẫn cần **đang chạy và sẵn sàng** vì API sử dụng nó.
- `consumer` không được định nghĩa restart theo dependency trong lab, nên không có cơ chế mặc định “tự restart consumer khi API được recreate”.
- Những kết nối từ consumer/client tới API cũ có thể lỗi ngắn hạn; consumer phải tự phát hiện và kết nối lại.

Quan sát:

~~~bash
docker compose -f compose.yaml -f compose.release.yaml ps

docker compose -f compose.yaml -f compose.release.yaml \
  logs --tail 40 api

docker compose -f compose.yaml -f compose.release.yaml \
  logs --tail 40 consumer

curl -fsS http://127.0.0.1:18093/
curl -fsS http://127.0.0.1:18093/ready
~~~

Khi API mới sẵn sàng, đầu ra:

~~~text
v2
ready
~~~

Đối chiếu container IDs:

~~~bash
API_AFTER="$(docker compose -f compose.yaml -f compose.release.yaml ps -q api)"
CONSUMER_AFTER="$(docker compose -f compose.yaml -f compose.release.yaml ps -q consumer)"
printf 'api after: %s\nconsumer after: %s\n' "$API_AFTER" "$CONSUMER_AFTER"
~~~

Kỳ vọng trong lab: **`API_AFTER` khác `API_BEFORE`**, còn **`CONSUMER_AFTER` bằng `CONSUMER_BEFORE`** nếu không có ai hoặc hệ thống bên ngoài chủ động thao tác tới consumer.

Dù consumer ID không đổi, ứng dụng consumer vẫn có thể từng gặp lỗi request ngắn hạn. Điều này minh họa sự khác biệt giữa **không recreate container** và **không gây tác động nghiệp vụ**.

### 6.7. Đối chiếu trạng thái image, config và runtime

~~~bash
docker inspect "$(docker compose -f compose.yaml -f compose.release.yaml ps -q api)" \
  --format 'ID={{.Id}} Started={{.State.StartedAt}} Image={{.Image}}'

docker inspect "$(docker compose -f compose.yaml -f compose.release.yaml ps -q api)" \
  --format 'API_REVISION={{range .Config.Env}}{{println .}}{{end}}'

docker compose -f compose.yaml -f compose.release.yaml images
~~~

Dòng in toàn bộ `.Config.Env` có thể **làm lộ credentials** trong stack thật; chỉ dùng với lab không có secrets. Trong production, truy vấn cấu hình đã được duyệt hoặc lọc theo khóa không nhạy cảm, không in toàn bộ environment.

Trong lab này, image digest/ID của API có thể **không đổi** vì chỉ thay environment tại runtime; **container ID** thay để áp cấu hình mới. Đó là một ví dụ chứng minh image và container là hai đối tượng có vòng đời khác nhau.

### 6.8. Dừng API và đánh giá tác động đến consumer

Trong môi trường lab có thể tạo gián đoạn có chủ đích:

~~~bash
docker compose -f compose.yaml -f compose.release.yaml stop api

docker compose -f compose.yaml -f compose.release.yaml \
  logs --tail 30 consumer
~~~

Consumer có thể ghi lỗi khi `wget` không kết nối được. Nhưng tiến trình consumer vẫn chạy, vì vòng lặp được thiết kế retry theo chu kỳ. Nếu consumer ở production không có retry hoặc giữ socket cũ mãi, tác động sẽ khác.

Khởi động lại API đã tạo trước đó:

~~~bash
docker compose -f compose.yaml -f compose.release.yaml start api

curl -fsS http://127.0.0.1:18093/ready
~~~

`start` ở đây chỉ bắt đầu lại container API hiện có, **không recreate và không tự đọc một bộ config mới**. Nếu API chưa ready ngay, kiểm tra health/log rồi thực hiện lại phép thử.

### 6.9. Cập nhật DB: thấy tác động theo chiều phụ thuộc

Nếu muốn minh họa một lỗi dependency mà vẫn giữ dữ liệu thử nghiệm:

~~~bash
# Kiểm tra giá trị đã được lưu
docker compose -f compose.yaml -f compose.release.yaml \
  exec -T db redis-cli GET course:marker

# Tạo lại DB container, chỉ dùng trong LAB
docker compose -f compose.yaml -f compose.release.yaml \
  up -d --no-deps --force-recreate db

# Sau khi DB đã sẵn sàng, kiểm tra lại
docker compose -f compose.yaml -f compose.release.yaml \
  exec -T db redis-cli GET course:marker

curl -fsS http://127.0.0.1:18093/ready
~~~

Mục tiêu:

- DB container có thể bị thay, nhưng named volume `redis_data` được gắn lại.
- Dữ liệu `course:marker` thường còn sau khi DB shutdown bình thường và bật lại, nhờ Redis AOF và volume.
- API có thể tạm trả `503` ở `/ready` khi Redis chưa kết nối được; trạng thái health có thể thay đổi sau các chu kỳ.
- Consumer vẫn cần retry vì một lần DB restart có thể gián tiếp ảnh hưởng API.
- **Không có cam kết mọi ứng dụng/transaction đều phục hồi an toàn chỉ vì volume còn dữ liệu**.

Không chạy phép thử recreate DB ở production để “xem thử”; phải kiểm tra backup, replication, failover và kế hoạch downtime theo database thực.

### 6.10. Kết thúc lab mà không xóa dữ liệu vô ý

Sau khi xác nhận đúng project name và các container chỉ thuộc bài thực hành:

~~~bash
docker compose -f compose.yaml -f compose.release.yaml ps
docker compose -f compose.yaml -f compose.release.yaml down
~~~

`down` thông thường xóa containers/networks của project và **giữ named volume `redis_data`**. Nếu muốn xóa dữ liệu giả, cần xác minh volume vật lý và quyền sở hữu trước một thao tác xóa riêng. **Không dùng `down --volumes` cho project có dữ liệu quan trọng**.

## 7. Chuỗi thao tác thực tế với service build từ Dockerfile

Lab dùng image có sẵn để tập trung vào Compose operations. Với ứng dụng build từ source, có thể áp dụng một quy trình tương tự.

`compose.yaml`:

~~~yaml
services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: organization/api:local
    depends_on:
      db:
        condition: service_healthy
~~~

Đây là mẫu cấu hình; chưa kèm Dockerfile/application source thực. Sau khi thay code:

~~~bash
# Bước 1: build chỉ image của api
docker compose build api

# Bước 2: apply chỉ service api
docker compose up -d --no-deps api

# Bước 3: xác minh runtime
docker compose ps api
docker compose logs --tail 100 api
~~~

Hoặc:

~~~bash
docker compose up -d --no-deps --build api
~~~

**Chú ý khác biệt:**

- `build` tạo image mới nhưng không tự thay thế container đang chạy.
- `up` mới xử lý recreate khi cần.
- `--build` trong `up` yêu cầu build trước khi start.
- Không mặc định `build api` là build **toàn bộ các service phụ thuộc**; lệnh build có `--with-dependencies` riêng khi thực sự muốn xử lý build dependencies.
- Không đưa secret vào `ARG`/`ENV` hoặc layer image; dùng BuildKit secret mount khi build cần credential.
- Nếu build nhiều nền tảng, phải kiểm tra builder/platform/image store phù hợp trước khi triển khai.

### 7.1. Docker image không phải container runtime

Cùng một service có thể:

~~~text
Trước build:     image A → container X
Sau build:       image B đã tồn tại, container X vẫn dùng image A
Sau Compose up:  image B → container Y
~~~

Vì vậy khi báo “đã deploy”, cần có bằng chứng container thực sự dùng image mới: so image ID/digest, thời điểm tạo, container ID, startup logs và response version. **Không chỉ dựa vào thông báo build successful**.

## 8. Cập nhật service từ registry và chính sách artifact

Với service chỉ dùng `image:`, bước thường gặp là pull rồi up:

~~~bash
docker compose pull api
docker compose up -d --no-deps api
~~~

Nếu tag `api:stable` mutable, cùng chuỗi image reference có thể trỏ tới manifest khác theo thời gian. Để tái lập rollback, dùng artifact định danh bất biến khi policy yêu cầu, ví dụ:

~~~yaml
services:
  api:
    image: registry.example.com/team/api@sha256:REPLACE_WITH_REAL_DIGEST
~~~

`REPLACE_WITH_REAL_DIGEST` chỉ là placeholder, không phải digest hợp lệ. Khi production release, phải ghi lại digest thực và đảm bảo platform tương ứng.

Cần phân biệt:

- `docker compose pull api`: tải image cho service.
- `docker compose up -d --no-deps api`: cập nhật container từ model/image hiện có theo logic Compose.
- `docker compose images`: cho thấy image/container theo công cụ, nhưng không tự chứng minh chain-of-custody.
- Registry manifest digest, OCI index digest, image configuration ID và container ID **không phải cùng một mã định danh**.
- Khi production image thay đổi, xem scan/SBOM/provenance và kiểm soát quyền push/pull theo chính sách.

Một thay đổi code/API có thể có tác động nghiệp vụ lớn dù Docker Engine chỉ nhìn đó là một image khác.

## 9. Khi nào cần cập nhật nhiều service cùng nhau?

### 9.1. Những thay đổi có thể tương thích ngược

Ví dụ API thêm một trường response không bắt buộc. Consumer cũ vẫn hoạt động nếu biết bỏ qua trường lạ, thì có thể cập nhật API trước, giám sát, rồi cập nhật consumer.

~~~text
Consumer v1 -> API v1 (baseline)
Consumer v1 -> API v2 (compatibility window)
Consumer v2 -> API v2 (complete)
~~~

Phải kiểm thử compatibility. Không tự coi mọi API version mới đều backward-compatible.

### 9.2. Database migrations: expand–migrate–contract

Khi schema database thay đổi:

1. **Expand:** thêm trường/bảng/index mới mà mã cũ vẫn dùng được.
2. **Migrate:** chuyển/đồng bộ dữ liệu theo quy trình có thể theo dõi, kiểm soát lock và rollback.
3. **Deploy:** cập nhật những services cần schema mới, giữ compatibility window.
4. **Contract:** chỉ xóa/đổi schema cũ sau khi mọi client đã chuyển, backup và rollback plan đã được đánh giá.

Đừng recreate database container và coi đó là migration; storage volume giữ dữ liệu nhưng **không giải quyết schema compatibility**. Migration script phải có cơ chế đúng-once/idempotency và quyền truy cập phù hợp, không được chạy lặp không kiểm soát.

### 9.3. Secret rotation và network/config changes

Nếu cập nhật credential chung của API và DB, có thể cần **rotation hai pha** (server chấp nhận cũ và mới một thời gian, client chuyển dần, cuối cùng thu hồi cũ). Cập nhật chỉ API trước khi DB chấp nhận credential mới có thể làm API mất kết nối.

Thay network, hostname, port hoặc secret path cũng có thể khiến nhiều services cần recreate hoặc reload. Hãy kiểm tra **effective Compose model** cho mọi service bị tác động, không chỉ service bạn định thay.

### 9.4. Khi nào update theo nhóm tốt hơn?

Nên cập nhật một nhóm có kiểm soát nếu:

- Có contract change không backward-compatible và không thể tạo giai đoạn chuyển tiếp an toàn.
- Cần đồng bộ config/protocol/secret giữa nhiều services.
- Một lần thay network topology gây thay đổi endpoints của cả nhóm.
- Có migration và traffic draining phụ thuộc chặt chẽ.
- Một service chỉ chạy được với dependency phiên bản tương ứng.

Tuy vậy, cập nhật đồng thời nhiều service không tự bảo đảm consistency, rollback hay zero downtime. Cần choreography rõ ràng và verification ở mỗi bước.

## 10. Quan sát cập nhật thành công: có những bằng chứng gì?

### 10.1. Ba cấp xác minh

| Cấp | Kiểm tra | Cần xem gì? |
| --- | --- | --- |
| **Compose model** | `docker compose config` | Image, env không bí mật, ports, mounts, networks, depends_on đúng |
| **Runtime objects** | `docker compose ps`, `docker inspect` | Container ID/image ID, `StartedAt`, `State`, `Mounts`, network |
| **Application** | Healthcheck, logs, metrics, smoke tests | Readiness, version endpoint, request errors, latency, job lag |

Một lần `up -d` kết thúc thành công **không đồng nghĩa release thành công về nghiệp vụ**.

### 10.2. Những lệnh đọc sau cập nhật

~~~bash
docker compose config --quiet
docker compose ps --all

# Quan sát logs mới của từng service
docker compose logs --tail 100 api
docker compose logs --tail 100 consumer

# Xem trạng thái sức khỏe/tài nguyên
docker compose ps
docker compose top api

# Xác định ID của container mới
docker compose ps -q api

# Kiểm tra đúng phiên bản service
curl -fsS http://127.0.0.1:18093/
~~~

Chú ý: các lệnh trên phải được đặt trong đúng project và truyền cùng flags như lần cập nhật. Nếu dùng nhiều Compose files thì ghi đủ `-f` trong mọi command; bảng chỉ trình bày dạng ngắn để dễ nhìn.

### 10.3. Events và thời điểm cần quan sát

~~~bash
docker compose events
~~~

Lệnh `events` nhận luồng sự kiện liên tục đến khi người vận hành dừng, có thể thấy service container được tạo, dừng, start hoặc health status thay đổi. Không chạy không giới hạn trong CI: dùng cơ chế timeout/thu thập log phù hợp.

Bên cạnh sự kiện Compose, nên thu thập các metrics trước/sau:

- HTTP p95/p99, error rate, connection resets và tỉ lệ retry.
- Throughput, queue backlog, số job trùng/lỗi.
- DB connections, transaction errors, replication lag khi có.
- CPU throttling, memory/OOM, disk I/O và volume capacity.
- Độ dài khoảng gián đoạn, thời gian phục hồi và số lượng người dùng bị ảnh hưởng.

Một consumer tự reconnect nhanh có thể không cần recreate, nhưng vẫn phải được quan sát. Một consumer **không tự reconnect** có thể cần restart chủ động sau API/DB cập nhật để bỏ connection pool cũ.

## 11. Healthcheck, readiness và giới hạn của Compose standalone

### 11.1. Healthcheck không tự chữa lỗi

Trong Docker Engine standalone, healthcheck chỉ cập nhật trạng thái `starting`, `healthy`, `unhealthy` khi đã cấu hình. Một container `unhealthy` **không tự restart chỉ vì kết quả healthcheck**, kể cả có `restart: always` hoặc `restart: unless-stopped`.

Nếu cần tự phục hồi theo health, phải có application logic, watchdog có kiểm soát hoặc orchestrator phù hợp. Đừng viết script vô hạn `docker compose restart` mỗi khi unhealthy mà không có backoff và phân biệt dependency failure.

### 11.2. Compose --wait hữu ích nhưng có giới hạn

~~~bash
docker compose up -d --wait --wait-timeout 90
~~~

Lệnh có thể chờ các service đạt `running` hoặc `healthy` theo healthcheck/implementation. Nhưng:

- Healthcheck có thể chỉ gọi localhost và không kiểm chứng đường truy cập từ client thật.
- Service có thể healthy rồi trở nên unhealthy sau đó.
- Container không có healthcheck có thể chỉ cần đang running để đáp ứng điều kiện chờ.
- Một lần `--wait` không tạo controller tự động restart/rollback trong tương lai.

Do đó, cần smoke tests ở **đúng vị trí của client thực tế**, với timeout và assertions về response version, dữ liệu và dependency.

### 11.3. Readiness trong triển khai nhiều replica

Compose standalone không tự bảo đảm triển khai rolling update không gián đoạn. Khi cập nhật một service đang có một replica, thường có khoảng mất kết nối.

Nếu yêu cầu high availability, cân nhắc nhiều replicas sau proxy/load balancer có readiness-aware routing, hoặc một orchestrator thực hiện rollout, health-based traffic shifting, restart/backoff và policy đồng bộ. **Scale lên hai container không tự giải quyết session affinity, state, DB migration hoặc port publishing**.

## 12. Chiến lược cập nhật theo mức độ rủi ro

| Mức thay đổi | Ví dụ | Hướng tiếp cận |
| --- | --- | --- |
| Nhỏ, tương thích ngược | Sửa thông báo/log level | Cập nhật một service, smoke test, quan sát |
| Thay code/image nhưng API contract giữ nguyên | API v1 → v2 tương thích | Pull/build + up service, theo dõi consumer retries |
| Thay command/env/healthcheck | Timeout, worker count, readiness | Recreate service để áp model; đừng chỉ `restart` |
| Thay resource limits | CPU quota, memory | Kiểm tra giới hạn hiệu lực và nguy cơ health timeout |
| Thay network/ports | Service attach network khác, port publish đổi | Kiểm tra routing, DNS, firewall và kết nối liên service |
| Thay database image minor | Patch DB phù hợp | Backup, kiểm tra compatibility và thủ tục DB restart |
| Thay database major/schema | Migration | Kế hoạch dữ liệu, runbook/rollback chuyên biệt |
| Thay credential/secrets | Credential rotation | Chuyển tiếp nhiều bước, tránh cắt kết nối hàng loạt |
| Thay shared volume/driver | Storage migration | Backup/restore test, consistency, owner và downtime |
| Thay API contract không tương thích | Đổi protocol/schema | Compatibility window hoặc coordinated rollout |

**Không có một lệnh `docker compose up` chung thay thế được đánh giá tác động.** Một số thay đổi đòi hỏi điều phối nghiệp vụ dù số container bị recreate chỉ là một.

## 13. Rollback có kiểm soát

Một rollback đúng phải biết **đang rollback cái gì**: image artifact, Compose config, schema, secret hay dữ liệu.

### 13.1. Rollback API version khi chỉ thay config

Trong lab, để trở lại `API_REVISION=v1`, có thể áp lại base model:

~~~bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml up -d --no-deps api

curl -fsS http://127.0.0.1:18093/
~~~

Kỳ vọng `v1` sau khi API sẵn sàng. **Không gọi `docker compose restart api` rồi mong environment quay về v1**, vì restart không đọc lại config tạo container.

### 13.2. Rollback image bằng digest đã ghi nhận

Với image production, ghi lại digest đã triển khai và giữ artifact có thể pull được. Rollback là thay image reference về artifact trước rồi recreate service, với kiểm thử compatibility.

Nếu image v2 đã chạy migration **không tương thích ngược** với v1, rollback image đơn độc có thể làm hệ thống lỗi nặng hơn. Vì vậy **khả năng rollback dữ liệu/schema** phải được đánh giá trước khi rollout, không chờ lúc incident mới hỏi.

### 13.3. Đừng dùng down -v làm rollback

~~~bash
# NGUY HIỂM với named volumes chứa dữ liệu thật
docker compose down --volumes
~~~

Lệnh này xóa volumes do project quản lý theo chính sách Compose; **không khôi phục image cũ, schema cũ hay dữ liệu đúng phiên bản**. Nó có thể phá hủy điều kiện cần để rollback.

Một chính sách rollback thực tế cần: artifact cũ, config cũ, migration compatibility, backup và kiểm thử restore, rõ ràng ai có quyền kích hoạt, dựa trên SLO/incident criteria.

## 14. Tránh những thao tác tưởng nhỏ nhưng ảnh hưởng rộng

### 14.1. Compose file merge và profile

Giả sử service `api` có cấu hình trong `compose.prod.yaml` nhưng operator chỉ chạy:

~~~bash
docker compose -f compose.yaml up -d --no-deps api
~~~

Thay vì:

~~~bash
docker compose -f compose.yaml -f compose.prod.yaml \
  up -d --no-deps api
~~~

Kết quả có thể **đổi lại env, ports, mounts hoặc resource limits** dù chỉ nhắm vào một service. Vì vậy trong runbook, **khóa nguyên bộ `-f`, `--env-file`, `-p`, `--profile` và Docker context** giữa validate và apply.

### 14.2. Docker context sai host

`docker context show` quyết định daemon đang thao tác. Một lệnh `docker compose up` có thể nhắm vào Docker Desktop VM, daemon staging hoặc production remote nếu context bị đổi. Tên project giống nhau **không bảo vệ khỏi chọn sai host**.

Trước khi tác động:

~~~bash
docker context show
docker compose ls
docker compose ps
~~~

Nếu host remote, host ports, bind mounts và volume drivers cần được hiểu theo daemon host, không phải vị trí terminal local.

### 14.3. Sử dụng docker compose run thay vì exec

`docker compose exec api COMMAND` chạy command **trong container service đang tồn tại**.

`docker compose run --rm api COMMAND` tạo **container one-off** theo cấu hình service, có thể khởi động dependencies theo tùy chọn và **không publish service ports theo mặc định**. Nó phù hợp cho job/migration/test, không thay container API đang phục vụ.

Đừng dùng `run` để “cập nhật service” rồi kỳ vọng các client đang gọi API sẽ đi sang container one-off.

### 14.4. Restart một service còn lại config cũ

`docker compose restart api` restart container hiện tại. Nếu đã thay:

- `image`,
- `environment`,
- `ports`,
- `volumes`,
- `networks`,
- `healthcheck`,

thì **restart đơn thuần không làm Docker tạo lại container với model mới**. Dùng `up` phù hợp và kiểm tra có recreate.

### 14.5. Không gắn --remove-orphans tùy tiện

`docker compose up --remove-orphans` có thể xóa containers thuộc project nhưng không được định nghĩa trong Compose model đang chọn. Nếu một nhóm sử dụng nhiều profiles/file lists, một container hợp lệ ở file khác có thể bị xem là orphan trong lệnh hiện tại.

Chỉ dùng khi đã kiểm tra project scope và biết chính xác danh sách service cần tồn tại. **Không biến một thao tác cập nhật đơn service thành thao tác dọn toàn project ngoài ý muốn**.

## 15. Bảo mật khi cập nhật từng service

Đổi image hoặc cấu hình service là một thay đổi **chuỗi cung ứng và runtime security**, không chỉ là thao tác vận hành:

- **Nguồn artifact:** kiểm tra registry, image digest, vulnerability scan, SBOM/provenance/signature theo policy.
- **Quyền runtime:** so sánh `user`, `privileged`, Linux capabilities, security options và root filesystem read-only trước/sau.
- **Network:** xác minh host published ports, DNS service và network attachments, không vô tình public DB/admin endpoints.
- **Mount và dữ liệu:** không đưa Docker socket, private host directories hoặc credentials vào container mới nếu trước đó không có.
- **Secrets:** kiểm tra nguồn cấp, thời gian rotation và redaction; `docker compose config` có thể in env nhạy cảm.
- **Tài nguyên:** nếu thay CPU/memory limits, đánh giá ảnh hưởng đến healthcheck, connection timeout và latency.
- **Audit:** ghi ai triển khai, lúc nào, service nào, image/config version nào, và kết quả post-deploy.
- **Khôi phục:** backup/restore được thử nghiệm, giới hạn restart loops và có phương án rollback.

**Không chạy lệnh `docker compose config --environment` hoặc `docker inspect .Config.Env` rồi đưa output công khai khi cấu hình chứa secrets.**

## 16. Troubleshooting khi cập nhật một service

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `compose build api` thành công nhưng API vẫn version cũ | Chưa recreate container | `up -d --no-deps api`, kiểm tra image ID/container ID |
| `compose pull api` thành công nhưng client vẫn gọi code cũ | Container cũ chưa được tạo lại | `compose ps`, inspect image ID, rollout service |
| Sửa `environment` rồi `restart api` nhưng không đổi | Restart không áp Compose model mới | `compose config`, `up -d api`, inspect container mới |
| `up -d api` làm DB cũng được khởi động | Dependency traversal mặc định | Xem `depends_on`; dùng `--no-deps` khi dependency đã sẵn sàng |
| `up --no-deps api` lỗi khi DB dừng | Không tự khởi động dependency | Kiểm tra `db` readiness, startup order |
| API container mới nhưng consumer không bị restart | `depends_on` không tự đảm bảo restart consumer | Kiểm tra restart:true, consumer retry/connection pools |
| Consumer restart sau thao tác cập nhật DB | Có `depends_on.restart: true` và explicit Compose operation | Inspect Compose model và events |
| Container mới không giống env đã duyệt | Khác file list, profile, env file hoặc project | `docker compose config` với cùng flags |
| Recreate khiến client nhận 502/503 | API tạm dừng/chưa ready, proxy giữ upstream cũ | Readiness, logs, retry, dynamic discovery |
| API healthy nhưng consumer request lỗi | Healthcheck nội bộ không test path từ peer | Test từ consumer network, DNS, TLS/auth |
| Service name ổn định nhưng TCP bị reset | Container IP đổi, kết nối cũ chết | Re-resolve DNS, reconnect, retry có giới hạn |
| DB marker không còn sau update | Mount sai, volume khác, persistence/migration lỗi | `.Mounts`, volume name, DB logs, backup |
| `down -v` làm mất dữ liệu | Named volumes bị xóa | Backup/restore; tránh dọn dữ liệu khi update |
| Healthcheck chuyển unhealthy sau giảm CPU limit | Throttling/timeout dưới tải | `docker stats`, cpu.stat, probe timeout |
| Restart loop sau deploy | App exit fatal, config/secret thiếu, restart policy | Logs, exit code, config, resource metrics |
| One-off container `run` hoạt động nhưng service cũ không đổi | `run` không update service container | Dùng build/pull + up; phân biệt exec/run |
| `--force-recreate` gây downtime không mong đợi | Đã chủ động thay container dù image/config không đổi | Chỉ force khi cần, chuẩn bị rollout |
| Dùng `--remove-orphans` làm mất container khác | File list/profiles của project không đầy đủ | Rà soát project resources trước dọn |
| Port host bị chiếm lúc recreate | Một process/stack khác giữ IP:port | `docker compose ps`, docker port, host listener |
| Image mới làm schema DB không tương thích | Release không có migration plan | Rollback theo compatibility/backup, không blind restart |

### 16.1. Chuỗi lệnh điều tra nhanh

~~~bash
# 1. Đúng Docker Engine và Compose model?
docker context show
docker compose version
docker compose config --quiet
docker compose config --services

# 2. Container nào đang chạy, có unhealthy/restarting không?
docker compose ps --all

# 3. Logs/health
docker compose logs --tail 100 api
docker compose logs --tail 100 db
docker compose logs --tail 100 consumer

# 4. Image và container ID
docker compose images
docker compose ps -q api

# 5. Xem metadata của container đang chạy
docker inspect "$(docker compose ps -q api)" \
  --format 'Started={{.State.StartedAt}} Image={{.Image}} Status={{.State.Status}}'

# 6. Smoke test đúng client/port
curl -fsS http://127.0.0.1:18093/ready
~~~

Những lệnh trên là mẫu cho lab và giả định Bash/Linux/macOS/WSL. Với stack thật, thay service/port và **dùng cùng `-f`, `-p`, `--env-file`, `--profile` trong mọi câu lệnh**.

### 16.2. Quy trình chẩn đoán theo loại thay đổi

~~~mermaid
flowchart TD
    START["Service update không đúng kỳ vọng"] --> CFG{"Effective Compose model đúng?"}
    CFG -->|Không| FILE["Kiểm tra -f order, env, profile, project"]
    CFG -->|Có| ID{"Container ID/image ID mới đúng?"}
    ID -->|Không| RECREATE["Pull/build + up service, tránh restart đơn thuần"]
    ID -->|Có| HEALTH{"Container healthy/ready?"}
    HEALTH -->|Không| APP["Logs, env, dependency, resource limits"]
    HEALTH -->|Có| PEER{"Consumer/client kết nối được?"}
    PEER -->|Không| NET["DNS, IP thay đổi, TCP reconnect, firewall"]
    PEER -->|Có| DATA{"Dữ liệu/schema/contract phù hợp?"}
    DATA -->|Không| MIGRATE["Compatibility, migration, rollback/restore"]
    DATA -->|Có| DONE["Thu metrics, ghi lại release, theo dõi"]
~~~

Một lỗi có thể đồng thời liên quan nhiều tầng. Không chạy `--force-recreate` hoặc `down -v` trước khi thu thập bằng chứng nếu chưa hiểu hậu quả.

## 17. Checklist vận hành trước, trong và sau cập nhật

### Trước cập nhật

- [ ] Xác minh **Docker context**, Compose project, file list, env source, profiles.
- [ ] Xác định service/provider bị thay, các consumer **trực tiếp và gián tiếp**.
- [ ] Có image digest/config revision mong muốn, artifact được duyệt.
- [ ] Đánh giá network, ports, mounts, secrets, resource limits sẽ thay đổi.
- [ ] Kiểm tra database compatibility và kế hoạch backup/migration.
- [ ] Có baseline health, logs, metrics, request success và consumer lag.
- [ ] Đã thống nhất khoảng gián đoạn cho phép và rollback criteria.

### Trong cập nhật

- [ ] Chạy `docker compose config --quiet` theo **chính xác input deploy**.
- [ ] Chọn đúng `build` hoặc `pull`, **không nhầm với recreate**.
- [ ] Dùng `up -d SERVICE` hoặc `up -d --no-deps SERVICE` theo dependency state thực tế.
- [ ] Tránh `down --volumes`, `up -V`, `--remove-orphans` tùy tiện.
- [ ] Ghi lại ID/image version của container trước và sau.
- [ ] Theo dõi consumer errors, retry, network và dependency health.

### Sau cập nhật

- [ ] API/readiness và endpoint nghiệp vụ trả đúng version.
- [ ] Các service phụ thuộc **thực sự hoạt động**, không chỉ vẫn running.
- [ ] Dữ liệu volume vẫn đúng; không có schema drift.
- [ ] Error rate/latency/queue lag trở lại mức chấp nhận được.
- [ ] Kiểm tra security posture sau recreate.
- [ ] Ghi release notes, artifact digest và kết quả smoke tests.
- [ ] Nếu thất bại, rollback có kiểm soát và lưu bằng chứng sự cố.

## 18. Câu hỏi tự kiểm tra

1. **`docker compose build api` có tự cập nhật API container đang chạy không?** Không; cần `up` để áp image mới.
2. **`docker compose pull api` có tự recreate API không?** Không; nó chỉ tải image.
3. **Vì sao `docker compose restart api` không áp biến môi trường mới?** Nó restart container cũ, không tạo container với Compose model mới.
4. **`docker compose up -d --no-deps api` làm gì?** Cập nhật/tạo/khởi động api theo model, không tự khởi động dependencies của api.
5. **`--no-deps` có bảo đảm consumer không gặp lỗi khi api bị recreate không?** Không. Client vẫn có thể mất kết nối.
6. **`--force-recreate` có thể làm gì dù config không đổi?** Dừng container cũ và tạo mới, gây gián đoạn.
7. **`--no-recreate` phù hợp khi cần áp image mới không?** Thường không, vì nó ngăn tạo lại container đã có.
8. **Named volume có thường còn sau recreate service không?** Có, nếu vẫn mount đúng named volume; phải kiểm tra source/driver.
9. **`--renew-anon-volumes` có thể gây rủi ro gì?** Thay anonymous volumes và mất dữ liệu cũ của chúng.
10. **`depends_on.condition: service_healthy` đảm bảo gì?** Chờ dependency healthy trong luồng startup tương ứng, không đảm bảo luôn khỏe.
11. **`depends_on.restart: true` khác service-level `restart:` thế nào?** Một bên liên quan explicit Compose updates/restarts dependency, một bên là chính sách lifecycle.
12. **Container API mới giữ service name nhưng IP có thể đổi không?** Có.
13. **IP đổi thì TCP connection cũ có tự chuyển sang container mới không?** Không; client phải reconnect/retry.
14. **Consumer vẫn running có chứng minh không bị ảnh hưởng không?** Không; nó có thể ghi request errors hoặc treo connection pool.
15. **Vì sao không nên update database bằng recreate mà không có runbook?** Có thể mất kết nối, lock/transaction lỗi và rủi ro dữ liệu/schema.
16. **Rollback image v1 sau migration không tương thích có an toàn không?** Không chắc; cần compatibility và dữ liệu phù hợp.
17. **`docker compose run --rm api COMMAND` có thay container API đang phục vụ không?** Không; nó tạo container one-off.
18. **`docker compose start api` có áp Compose config mới không?** Không; nó start container đã tạo.
19. **Lệnh nào xem effective model trước release?** `docker compose config` với đúng `-f`, env, profile và project.
20. **Vì sao healthcheck healthy chưa đủ chứng minh rollout thành công?** Probe có thể không kiểm tra client thật hoặc nghiệp vụ.
21. **Có cần restart mọi consumer sau API update không?** Không mặc định; phụ thuộc khả năng reconnect, contract và policy.
22. **Thay secret cho API có thể làm DB lỗi không?** Có nếu DB chưa chấp nhận credential mới; cần rotation theo pha.
23. **Khi nào phải cập nhật nhiều service theo nhóm?** Khi protocol/config/schema cần phối hợp, không tương thích ngược hoặc thay đổi shared dependency.
24. **Một replica Compose có mặc nhiên zero-downtime update không?** Không.
25. **Khi `up -d --no-deps api` thành công nhưng app vẫn lỗi, bước tiếp theo là gì?** Kiểm tra image/container ID, logs, health, dependency connectivity và smoke test.
26. **Vì sao phải ghi lại image digest cũ trước khi release?** Để có artifact rollback chính xác và tránh tag mutable.
27. **`down --volumes` có phải thao tác rollback không?** Không; nó có thể xóa dữ liệu.
28. **`--remove-orphans` có thể gây bất ngờ gì?** Xóa container hợp lệ không nằm trong model file/profile đang chọn.
29. **Làm sao chứng minh API container được recreate nhưng consumer không?** So sánh container IDs trước/sau của cả hai và xem events.
30. **Đâu là thước đo cuối cùng của cập nhật thành công?** Tài nguyên/cấu hình đúng **và** người dùng/consumer tiếp tục hoạt động, dữ liệu nhất quán, metrics đạt SLO.

## Tài liệu tham khảo

- [Docker Docs – docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): create/recreate, `--no-deps`, `--build`, `--force-recreate`, `--wait`.
- [Docker Docs – Deploying changes with Compose](https://docs.docker.com/compose/how-tos/production/): build lại và `up --no-deps -d SERVICE` để cập nhật riêng service.
- [Docker Docs – docker compose build](https://docs.docker.com/reference/cli/docker/compose/build/): build/rebuild image của service, `--with-dependencies`.
- [Docker Docs – docker compose pull](https://docs.docker.com/reference/cli/docker/compose/pull/): pull images cho service.
- [Docker Docs – docker compose restart](https://docs.docker.com/reference/cli/docker/compose/restart/): restart không áp Compose file changes.
- [Docker Docs – docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/): one-off containers và khác biệt với service container.
- [Docker Docs – Compose startup order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on`, `service_healthy`, `depends_on.restart: true`.
- [Docker Docs – Compose services](https://docs.docker.com/reference/compose-file/services/): service-level restart, healthcheck và dependencies.
- [Docker Docs – docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): cấu hình hiệu lực trước rollout.
- [Docker Docs – docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): vòng đời container/network/volume.
- [Docker Docs – Container resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): CPU/memory và tác động tới readiness.
- [Docker Docs – Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): service names, IP container thay đổi sau recreate và reconnect.

**Mô hình ghi nhớ:** **`build` và `pull` chuẩn bị image; `up` tạo hoặc recreate container; `restart` chỉ khởi động lại container đã có**. Với service độc lập, `up -d --no-deps SERVICE` giúp giới hạn **thao tác khởi động dependency** của Compose, **không cô lập ảnh hưởng ứng dụng**: clients có thể mất TCP connections, DB cần migration và shared volumes cần bảo vệ. Hãy kiểm tra **dependency graph, effective config, container IDs/image IDs, health, error rates, retry và dữ liệu** trước khi kết luận cập nhật thành công.
