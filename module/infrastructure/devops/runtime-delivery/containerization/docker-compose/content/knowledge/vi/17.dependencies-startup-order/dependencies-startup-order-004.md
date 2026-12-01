# Phụ thuộc và thứ tự chạy

## Kết hợp healthcheck với điều kiện service_healthy

Trong Docker Compose, **container đã được khởi động không có nghĩa ứng dụng bên trong đã sẵn sàng nhận yêu cầu**. PostgreSQL có thể còn khởi tạo dữ liệu, Redis chưa nhận kết nối, API vẫn đang nạp cấu hình hoặc migration chưa hoàn tất. Nếu service phụ thuộc bắt đầu gọi quá sớm, bạn có thể gặp lỗi **Connection refused**, **timeout** hoặc khởi động thất bại dù sau vài giây dependency hoạt động bình thường.

Compose cung cấp hai mảnh ghép để giải quyết **giai đoạn khởi tạo** này:

- **healthcheck:** một phép kiểm tra chạy trong ngữ cảnh container, giúp Docker đánh giá tình trạng **starting**, **healthy** hoặc **unhealthy**.
- **depends_on** với **condition: service_healthy:** yêu cầu Compose chờ dependency đạt trạng thái **healthy** trước khi khởi tạo service phụ thuộc theo thứ tự áp dụng.

Bài học thuộc chương **Phụ thuộc và thứ tự chạy** của module **DEVOPS_DOCKER_COMPOSE**. Module hướng đến khả năng khai báo và vận hành stack nhiều container với service, network, volume, biến môi trường, healthcheck, secrets, dữ liệu bền vững và xử lý sự cố cho môi trường phát triển hoặc kiểm thử tích hợp có thể tái tạo. Ở đây, ta thiết kế **readiness gate lúc startup** và quan sát những gì nó **làm được** cũng như **không làm được**.

**Ý tưởng quan trọng nhất:** **service_healthy giải quyết thứ tự khởi tạo dựa trên health status, không phải cam kết dependency sẽ luôn khỏe về sau**. Ứng dụng vẫn phải có timeout, retry/backoff và khả năng reconnect phù hợp.

### 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **container running**, **service ready** và **healthcheck healthy**.
2. Viết healthcheck cho service và đọc ý nghĩa **test**, **interval**, **timeout**, **retries**, **start_period**.
3. Dùng cú pháp dài **depends_on.<service>.condition: service_healthy**.
4. So sánh **service_started**, **service_healthy** và **service_completed_successfully** trong các tình huống phù hợp.
5. Thực hành stack **Redis → Python API → client**, trong đó API chờ Redis healthy và client chờ API healthy.
6. Kiểm tra bằng **docker compose ps**, **logs**, **exec**, **docker inspect** và HTTP.
7. Mô phỏng dependency mất kết nối **sau startup**, rồi giải thích tại sao Compose không tự điều phối lại toàn bộ stack chỉ vì health chuyển sang unhealthy.
8. Chẩn đoán healthcheck sai, readiness giả, thời gian grace period không hợp lý và lạm dụng sleep.

### 2. Started không đồng nghĩa ready

Cần tách các trạng thái và điều kiện:

| Khái niệm | Ví dụ | Có khẳng định sẵn sàng phục vụ nghiệp vụ? |
|---|---|---|
| **Container created** | Docker đã tạo metadata/container filesystem | Không |
| **Container running** | Tiến trình chính của container đang chạy | Không |
| **Port đang lắng nghe** | Redis mở cổng 6379 | Chưa chắc: ứng dụng có thể chưa nhận lệnh đúng |
| **Healthcheck healthy** | Lệnh probe do bạn định nghĩa trả exit code 0 | **Chỉ trong phạm vi điều probe kiểm tra** |
| **Service ready** | Ứng dụng có thể thực hiện các thao tác cần thiết | Phải được chứng minh bằng probe phù hợp |
| **Integration test đạt** | API gọi Redis, trả response và dữ liệu đúng | Bằng chứng mạnh hơn cho một luồng đã kiểm thử |

Ví dụ, PostgreSQL có thể đã khởi động tiến trình nhưng đang khởi tạo cluster, áp dụng recovery hoặc chưa cho phép kết nối. Với Redis, tiến trình chính có thể chạy nhưng thao tác **PING** vẫn chưa trả lời. Với API, cổng HTTP có thể mở trước khi ứng dụng nạp xong schema hoặc xác minh dependency.

**Lệnh sleep cố định không phải readiness check**. Viết **sleep 15** chỉ trì hoãn một khoảng thời gian tùy ý: đôi khi quá lâu, đôi khi chưa đủ. Một healthcheck phù hợp đo **trạng thái có thể sử dụng**, còn **service_healthy** giúp Compose chờ trạng thái đó tại thời điểm khởi tạo.

### 3. Sơ đồ phụ thuộc: định nghĩa thứ tự nhưng không thay thế phục hồi

~~~mermaid
flowchart TD
    R["Redis container đang chạy"] --> RH{"redis-cli ping<br/>healthy?"}
    RH -->|"Chưa"| RW["Chờ / thử healthcheck tiếp"]
    RW --> RH
    RH -->|"Có"| A["Compose khởi tạo API"]
    A --> AH{"GET /health<br/>API healthy?"}
    AH -->|"Chưa"| AW["Chờ API sẵn sàng"]
    AW --> AH
    AH -->|"Có"| C["Compose khởi tạo client"]
    C --> L["Client tiếp tục gọi API"]
    L -. "Dependency có thể hỏng về sau" .-> F["Cần retry/reconnect và giám sát"]
~~~

Mỗi mũi tên phụ thuộc thể hiện **điều kiện khi Compose khởi tạo service**, không phải một bộ giám sát tự động luôn khởi động lại mọi dependent nếu một service bất kỳ chuyển sang unhealthy.

### 4. Cấu trúc của healthcheck

Một ví dụ gọn cho Redis:

~~~yaml
services:
  cache:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 3s
      timeout: 2s
      retries: 5
      start_period: 10s
~~~

| Thành phần | Ý nghĩa | Điều cần lưu ý |
|---|---|---|
| **test** | Lệnh probe mà Docker thực thi trong container | Lệnh phải tồn tại trong image và phản ánh readiness mong muốn |
| **interval** | Khoảng giữa các lần probe theo cơ chế healthcheck | Quá ngắn có thể tạo tải không cần thiết |
| **timeout** | Thời gian tối đa cho mỗi lần probe | Quá ngắn tạo false negative khi service chậm |
| **retries** | Số lần lỗi liên tiếp để đánh giá unhealthy sau khi áp dụng grace period | Không phải số lần Compose tự restart |
| **start_period** | Thời gian ưu tiên cho quá trình khởi động, trong đó lỗi probe không bị tính vào ngưỡng thất bại | Không phải lệnh “sleep” chặn toàn bộ Docker |
| **start_interval** | Tùy chọn điều chỉnh nhịp probe trong giai đoạn khởi động trên phiên bản Compose/Engine hỗ trợ | Không bắt buộc cho ví dụ, kiểm tra phiên bản trước khi dùng |

**Cách diễn giải start_period:** khi service mới khởi động, các lần healthcheck lỗi trong khoảng grace period được bỏ qua cho mục đích đếm thất bại. Nếu một probe thành công ngay trong khoảng này, container có thể trở thành **healthy** sớm; những lỗi sau đó được tính theo quy tắc healthcheck bình thường. Vì vậy **start_period không bắt service phải chờ hết khoảng thời gian này mới được healthy**.

**Healthcheck là một lệnh có exit code:**

- Exit code **0**: probe thành công.
- Exit code **khác 0**: probe thất bại.
- Trạng thái **unhealthy** xảy ra khi đủ điều kiện thất bại liên tiếp theo cấu hình.

Tránh probe chỉ kiểm tra tiến trình còn sống nếu mục tiêu là readiness của dịch vụ. Ví dụ **ps** thấy Redis đang chạy là yếu hơn **redis-cli ping** khi bạn cần Redis thực sự trả lời lệnh.

### 5. CMD và CMD-SHELL khác nhau thế nào?

Hai kiểu viết đều hợp lệ nếu công cụ bên trong image đáp ứng:

~~~yaml
healthcheck:
  test: ["CMD", "redis-cli", "ping"]
~~~

Dạng **CMD** thực thi chương trình và tham số trực tiếp, không yêu cầu shell giải thích pipeline hoặc toán tử shell.

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "redis-cli ping | grep -q PONG"]
~~~

Dạng **CMD-SHELL** dùng shell trong container, cho phép pipeline, biến shell và các toán tử. Đổi lại, image phải có shell và các công cụ liên quan; một image tối giản có thể không chứa **sh**, **grep** hoặc **curl**.

**Không dùng test ["CMD", "curl -f http://..."]** với cả chuỗi command là một argument rồi mong shell tách lệnh. Hãy chọn dạng **CMD** với từng phần tử riêng hoặc **CMD-SHELL** nếu thực sự cần shell.

Ví dụ API có Python standard library, không cần cài **curl** chỉ để healthcheck:

~~~yaml
healthcheck:
  test:
    - CMD
    - python
    - -c
    - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
  interval: 4s
  timeout: 3s
  retries: 5
  start_period: 8s
~~~

Nếu endpoint trả **HTTP 503**, **urllib.request.urlopen** ném **HTTPError** và Python process kết thúc với exit code khác 0; probe thất bại. Nếu trả **HTTP 200**, lệnh hoàn tất thành công.

**Lưu ý loopback:** healthcheck của API chạy **bên trong container API**. Địa chỉ **127.0.0.1:8000** ở đây là loopback của API, không phải cổng host được publish. Một healthcheck localhost **không tự chứng minh** API có thể được gọi từ một container khác, từ host hoặc qua load balancer. Khi cần, bổ sung integration test theo đúng đường truy cập.

### 6. depends_on và ba điều kiện thường gặp

**Cú pháp ngắn**:

~~~yaml
services:
  api:
    image: example/api:dev
    depends_on:
      - cache
~~~

Cú pháp này thể hiện quan hệ phụ thuộc, và Compose đảm bảo service **cache được khởi động trước api** khi dùng các lệnh lifecycle có xét dependency. Tuy nhiên **khởi động trước không có nghĩa cache đã healthy**. Tương đương về ý nghĩa startup thông thường là **service_started**.

**Cú pháp dài, có health gate**:

~~~yaml
services:
  api:
    image: example/api:dev
    depends_on:
      cache:
        condition: service_healthy
~~~

Điều kiện này yêu cầu Compose chờ **cache** đạt health status **healthy** trước khi khởi tạo **api**, trong các luồng Compose áp dụng quan hệ phụ thuộc.

Bảng so sánh:

| Condition | Compose chờ điều gì? | Ví dụ phù hợp | Giới hạn |
|---|---|---|---|
| **service_started** | Container dependency đã được start | Dependency chỉ cần tiến trình chạy; ứng dụng tự retry khi cần | Không chờ readiness |
| **service_healthy** | Dependency đạt health status healthy | API chỉ bắt đầu khi database/cache trả lời probe hợp lệ | Chỉ đáng tin bằng chính nội dung healthcheck |
| **service_completed_successfully** | Dependency kiểu job chạy xong và exit code 0 | Migration/init job một lần trước khi API chạy | Không thay thế healthcheck cho service dài hạn |

**service_completed_successfully** thường dành cho job có vòng đời hữu hạn, không phải Redis/PostgreSQL chạy mãi. Ngược lại, dùng **service_healthy** cho một job kết thúc nhanh nhưng không có healthcheck sẽ không mô tả đúng ý định “đợi job hoàn tất thành công”.

Một điểm nữa: **restart: always** trong Docker/container restart policy không tự khiến Compose chờ lại dependencies mỗi khi daemon restart một container. Trường **restart** trong cú pháp dài **depends_on** (nếu được hỗ trợ) nói về việc Compose cập nhật dependent trong một số thao tác Compose tường minh, không phải một bộ điều phối dựa trên health transitions. Không xem nó là giải pháp thay cho retry/reconnect.

### 7. Bài lab: Redis → API → client, chờ từng tầng khỏe

Bài lab gồm ba service:

- **cache:** Redis dùng image **redis:7-alpine**, named volume **redis_data**, healthcheck **redis-cli ping**.
- **api:** Python HTTP API tự build, phụ thuộc **cache: service_healthy**. Endpoint **/health** chỉ trả 200 khi API qua pha warmup minh họa **và** Redis đang phản hồi PING.
- **client:** container Python gọi API theo tên service **api**. Compose chỉ khởi tạo client sau khi **api: service_healthy**.

Với ba service, ta quan sát được **một chuỗi readiness gates**. Delay trong API chỉ phục vụ bài học để phân biệt **running** với **healthy**; production phải kiểm tra readiness thật chứ không cố tình ngủ đủ số giây.

#### 7.1. Điều kiện và cấu trúc thư mục

Cần Docker Engine, Docker Compose plugin v2 hiện đại, terminal, trình soạn thảo và Internet lần đầu tải image. Host TCP **8080** phải còn trống.

~~~bash
docker version
docker compose version
docker info
~~~

Tạo thư mục:

~~~text
compose-health-gate-lab/
├── compose.yaml
└── api/
    ├── Dockerfile
    ├── .dockerignore
    └── app.py
~~~

Chạy tất cả lệnh **docker compose** tiếp theo từ thư mục **compose-health-gate-lab**.

#### 7.2. Viết API: readiness phụ thuộc Redis và thời gian warmup

Tạo **api/app.py**:

~~~python
import json
import os
import socket
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


CACHE_HOST = os.environ.get("CACHE_HOST", "cache")
CACHE_PORT = int(os.environ.get("CACHE_PORT", "6379"))
READY_DELAY_SECONDS = int(os.environ.get("READY_DELAY_SECONDS", "12"))
STARTED_AT = time.monotonic()


def redis_ping():
    with socket.create_connection((CACHE_HOST, CACHE_PORT), timeout=2) as conn:
        conn.settimeout(2)
        # Redis Serialization Protocol (RESP): PING.
        conn.sendall(b"*1\r\n$4\r\nPING\r\n")
        return conn.recv(64).startswith(b"+PONG\r\n")


def readiness():
    elapsed = time.monotonic() - STARTED_AT
    if elapsed < READY_DELAY_SECONDS:
        return False, "warming_up"

    try:
        if redis_ping():
            return True, "ready"
        return False, "redis_unexpected_response"
    except OSError:
        return False, "redis_unavailable"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404, "Not Found")
            return

        ready, reason = readiness()
        status = 200 if ready else 503

        if self.path == "/health":
            payload = {"status": "ok" if ready else "not_ready"}
        else:
            payload = {
                "service": "api",
                "ready": ready,
                "reason": reason,
                "cache_host": CACHE_HOST,
            }

        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print(
        f"API listening 0.0.0.0:8000; "
        f"demo ready delay={READY_DELAY_SECONDS}s",
        flush=True,
    )
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Chương trình dùng **time.monotonic()** để mô phỏng một giai đoạn ứng dụng đang chuẩn bị. Trong **READY_DELAY_SECONDS** đầu tiên, API đã **running** và mở HTTP port, nhưng **/health trả 503**. Sau đó, **/health** chỉ thành công nếu Redis phản hồi **PONG**.

Khi Redis ngừng hoạt động sau startup, hàm readiness lại trả **not_ready**. Đây là kiểm tra trạng thái tại **thời điểm request**, chứ không chỉ lưu một biến **ready=True** vĩnh viễn sau khởi động.

**Hai điều cần phân biệt:**

1. **Warmup delay trong lab** là công cụ quan sát sự khác biệt giữa started và healthy; không dùng làm cơ chế readiness mặc định trong production.
2. **Redis PING** cho biết Redis trả lời lệnh, nhưng không bảo đảm mọi thao tác nghiệp vụ đều thành công. Với Redis yêu cầu authentication/TLS, cần thiết kế probe tương thích và không ghi secret vào log.

Tạo **api/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY app.py .

EXPOSE 8000
CMD ["python", "-u", "app.py"]
~~~

Tạo **api/.dockerignore**:

~~~text
.git/
__pycache__/
*.pyc
.venv/
.env
secrets/
~~~

Lab không cần package Python bên ngoài. Địa chỉ **0.0.0.0:8000** giúp API nghe trên các interface IPv4 của container để client cùng network gọi bằng tên **api**; host sẽ truy cập qua published port riêng.

#### 7.3. Khai báo compose.yaml hoàn chỉnh

~~~yaml
name: compose-health-gate-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 3s
      timeout: 2s
      retries: 6
      start_period: 5s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    environment:
      CACHE_HOST: cache
      CACHE_PORT: "6379"
      READY_DELAY_SECONDS: "12"
    depends_on:
      cache:
        condition: service_healthy
    ports:
      - "127.0.0.1:8080:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 3s
      timeout: 2s
      retries: 8
      start_period: 5s

  client:
    image: python:3.12-slim
    command:
      - python
      - -u
      - -c
      - |
        import time
        import urllib.request

        while True:
            try:
                with urllib.request.urlopen("http://api:8000/", timeout=3) as response:
                    print(
                        "client:", response.status,
                        response.read().decode("utf-8"),
                        flush=True,
                    )
            except Exception as exc:
                print(
                    "client_error:", type(exc).__name__, str(exc),
                    flush=True,
                )
            time.sleep(5)
    depends_on:
      api:
        condition: service_healthy

volumes:
  redis_data:
~~~

Những dòng quan trọng:

| Vị trí | Vai trò |
|---|---|
| **cache.healthcheck** | Chạy **redis-cli ping** bên trong Redis container để cung cấp health status |
| **api.depends_on.cache.condition** | Chặn khởi tạo API tới khi Redis healthy |
| **api.healthcheck** | Kiểm tra **/health** từ loopback của chính API container |
| **client.depends_on.api.condition** | Chặn khởi tạo client tới khi API healthy |
| **READY_DELAY_SECONDS** | Mô phỏng API running nhưng chưa ready trong 12 giây |
| **ports: 127.0.0.1:8080:8000** | Chỉ publish API qua loopback máy host cho lab |
| **cache**, **api** | Hostname nội bộ từ service name trên default network Compose |
| **redis_data** | Named volume để tách dữ liệu Redis khỏi writable layer container |

Không service nào cần **links** hay IP cố định. **client** gọi **http://api:8000/** từ Docker network; nó **không** gọi cổng host **8080**. Redis không publish **6379** ra host, nhưng API cùng default network vẫn gọi được **cache:6379**.

**Về bảo mật:** Redis trong lab không dùng password để giảm thành phần thiết lập. Không đưa cấu hình này ra môi trường không tin cậy; trong thực tế cần authentication, network segmentation, secrets và giới hạn truy cập phù hợp.

### 8. Khởi động và xem các readiness gates

Kiểm tra cấu hình trước:

~~~bash
docker compose config --quiet
docker compose config --services
~~~

Kỳ vọng có ba service **cache**, **api**, **client**. Lệnh **config --quiet** kiểm tra cấu hình hiệu lực, không tự thực thi các healthchecks.

Khởi động:

~~~bash
docker compose up -d --build
docker compose ps
docker compose logs --tail=60 --timestamps cache api client
~~~

**Điều mong đợi:**

1. Compose khởi tạo **cache** trước, vì **api** phụ thuộc vào cache.
2. Compose chờ healthcheck Redis trả **healthy** rồi mới khởi tạo **api**.
3. API bắt đầu lắng nghe HTTP nhưng **/health** trả 503 trong khoảng warmup mô phỏng.
4. Compose chờ API trở thành **healthy** rồi mới khởi tạo **client**.
5. Khi client chạy, log của nó bắt đầu có response thành công từ **http://api:8000/**.

Với **up -d**, Compose có thể vẫn chờ các dependency gates trước khi trả lệnh dù container được chạy ở chế độ detached; điều này là bình thường. Để thấy diễn biến trong lúc startup, mở **terminal thứ hai** cùng thư mục và chạy **docker compose ps -a** hoặc quan sát trạng thái container trong Docker Desktop. Tùy thời điểm quan sát, một service chưa được tạo, đang được tạo hoặc đang chờ; không nên suy điều kiện thất bại chỉ từ một ảnh chụp trạng thái rất sớm.

**Nếu API đã healthy quá nhanh để quan sát**, đừng sửa cấu hình thực tế bằng một khoảng sleep vô hạn; bài lab có **READY_DELAY_SECONDS=12** giúp bạn nhìn thấy trạng thái starting và thời gian chờ client rõ hơn.

Kiểm tra HTTP sau khi stack sẵn sàng:

~~~bash
curl -i http://127.0.0.1:8080/health
curl -i http://127.0.0.1:8080/
~~~

Ví dụ phản hồi khi toàn bộ điều kiện đều đạt:

~~~json
{
  "service": "api",
  "ready": true,
  "reason": "ready",
  "cache_host": "cache"
}
~~~

Dòng **HTTP 200** từ API là kết quả của cả hai điều kiện readiness: warmup hoàn thành và Redis PING thành công. Trên PowerShell, nếu **curl** là alias khác, có thể dùng **curl.exe**.

### 9. Xem health status và log đúng cách

Các lệnh cơ bản:

~~~bash
docker compose ps
docker compose ps -a
docker compose logs --tail=80 cache
docker compose logs --tail=80 api
docker compose logs --tail=80 client
~~~

**docker compose ps** hiển thị trạng thái container, cổng publish và health status khi image/service có healthcheck. **docker compose logs** cho thấy log ứng dụng, không nhất thiết chứa chi tiết của mọi lần healthcheck.

Nếu cần xem lịch sử lệnh probe và exit codes của Docker Health (thay **CONTAINER_ID** bằng ID từ lệnh đầu):

~~~bash
docker compose ps -q api
docker inspect --format '{{json .State.Health}}' CONTAINER_ID
~~~

Lệnh **docker inspect** truy xuất metadata của một container cụ thể. Trường **.State.Health** thể hiện trạng thái health và những kết quả kiểm tra gần đây khi container có healthcheck. **Log healthcheck có thể chứa nội dung nhạy cảm** nếu command tự in credential/response; không đăng nguyên dữ liệu inspect của hệ thống thật lên nơi công khai mà chưa rà soát.

Kiểm tra Redis từ container Redis:

~~~bash
docker compose exec cache redis-cli ping
~~~

Kỳ vọng có **PONG**. Đây là phép đo trực tiếp service bên trong container, tương đương về ý tưởng với Redis healthcheck trong lab.

Kiểm tra DNS của Redis từ API:

~~~bash
docker compose exec api python -c "import socket; print(socket.gethostbyname('cache'))"
~~~

Tên **cache** thường phân giải ra IP nội bộ được Docker cấp trên mạng chung. IP có thể thay đổi khi container được tạo lại, do đó mã API dùng tên service và **không hardcode IP**.

Kiểm tra health endpoint từ chính container API:

~~~bash
docker compose exec api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).status)"
~~~

Kỳ vọng **200** khi healthy. Nếu endpoint trả 503, Python có thể kết thúc với **HTTPError**; đó là hành vi bình thường khi probe không đạt.

### 10. Thí nghiệm A: API running nhưng chưa healthy

Thực hành để nhìn thấy giai đoạn warmup từ đầu:

~~~bash
docker compose down
docker compose up -d --build
~~~

Khi lệnh thứ hai đang chạy, có thể dùng terminal khác để quan sát:

~~~bash
docker compose ps -a
~~~

Kỳ vọng trong một khoảng thời gian có **api** ở trạng thái running nhưng health status **starting**, trong khi **client** chưa được Compose khởi tạo do **api: service_healthy** chưa đạt.

API bắt đầu lắng nghe ngay nhưng **/health** trả HTTP 503 cho tới khi đủ **READY_DELAY_SECONDS=12** và Redis phản hồi PING. Sau đó, healthcheck sẽ thành công, và Compose có thể tiếp tục khởi tạo client.

**Tại sao không chỉ đặt depends_on: [api] ở client?** Vì dạng ngắn chỉ đợi API container được start. Khi ấy client có thể bắt đầu gọi trong lúc API còn warmup và gặp HTTP 503. Với **condition: service_healthy**, Compose chờ kết quả probe xác nhận readiness như đã định nghĩa.

**Ghi chú đo lường:** Log của client có thể bắt đầu khi API đã ready, nhưng vẫn có thể gặp lỗi mạng về sau. Điều kiện startup không phải cam kết mỗi request tương lai sẽ luôn trả 200.

### 11. Thí nghiệm B: dependency mất kết nối sau startup

Sau khi toàn bộ stack healthy, chủ động dừng Redis:

~~~bash
docker compose stop cache
docker compose ps -a
docker compose logs --tail=30 api client
~~~

Từ host, thử request:

~~~bash
curl -i http://127.0.0.1:8080/health
curl -i http://127.0.0.1:8080/
~~~

Trong lab, API vẫn có thể **running**, nhưng phép kiểm tra Redis sẽ thất bại và các endpoint trả **HTTP 503**. Sau đủ các lần probe thất bại theo **retries/interval**, health status của API có thể chuyển thành **unhealthy**. Client đã được khởi tạo từ trước vẫn chạy và tiếp tục thử HTTP; log có thể xuất hiện **client_error: HTTPError ... 503**.

**Điều cần quan sát:** Compose **không tự động dừng client**, không tự tạo lại API và không khởi động lại Redis chỉ vì healthcheck phụ thuộc chuyển unhealthy. Health status là tín hiệu quan sát, không phải một controller khắc phục toàn bộ failure graph.

Khởi động Redis trở lại:

~~~bash
docker compose start cache
docker compose ps
docker compose logs --tail=30 api client
~~~

Sau khi Redis sẵn sàng, API sẽ lại trả kết quả readiness thành công ở các probe tiếp theo. Client cũng có thể phục hồi nhờ mỗi vòng lặp tự mở request mới và xử lý exception thay vì kết thúc vĩnh viễn khi một request thất bại.

**Không cần recreate toàn bộ stack để chứng minh recovery.** Tính ổn định thực tế phụ thuộc khả năng ứng dụng tự reconnect, giới hạn timeout, backoff, circuit breaker khi phù hợp và giám sát sau startup.

### 12. Thí nghiệm C: khi healthcheck sai làm dependency không khởi động

Một lỗi dễ mắc là khai báo healthcheck chỉ vì muốn có cờ healthy mà không chắc lệnh probe chạy thành công.

Hãy thực hiện **chỉ trên lab**, sau khi dừng stack:

~~~bash
docker compose down
~~~

Tạm đổi lệnh healthcheck của **api** từ:

~~~yaml
- "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
~~~

thành:

~~~yaml
- "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/not-exist', timeout=2)"
~~~

Endpoint **/not-exist** không được định nghĩa trong **app.py**, nên trả **404**, khiến healthcheck không đạt. Chạy:

~~~bash
docker compose config --quiet
docker compose up -d --build
docker compose ps -a
docker compose logs --tail=40 api
~~~

Kỳ vọng API có thể **running** nhưng chuyển **unhealthy** sau ngưỡng thất bại; service **client** bị chặn bởi điều kiện **api: service_healthy**. Tùy phiên bản Compose, lệnh **up** có thể kết thúc với lỗi rằng dependency không khởi động healthy thay vì chờ vô hạn.

**Điểm học được:** **service_healthy phụ thuộc chính xác vào healthcheck bạn viết**. Nếu probe gọi sai path, dùng binary không có trong image, timeout không thực tế hoặc kiểm tra sai port, một ứng dụng có thể thực sự hoạt động nhưng dependent vẫn không được tạo.

Sau khi quan sát, **khôi phục endpoint /health** trong Compose rồi chạy:

~~~bash
docker compose up -d --build
docker compose ps
~~~

**Không để cấu hình healthcheck sai vào project thật.** Ở hệ thống có data, các thao tác thử lỗi cần được giới hạn trong môi trường test cô lập.

### 13. Phân biệt retry của ứng dụng và readiness gate của Compose

Giả sử API cần kết nối database. Có hai thời điểm lỗi khác nhau:

| Thời điểm | Cơ chế phù hợp | Vì sao |
|---|---|---|
| **Lần khởi tạo API** | **depends_on: db: condition: service_healthy** | Giảm khả năng API gặp dependency chưa sẵn sàng ngay khi được tạo |
| **Database restart sau khi API đã chạy** | Retry/backoff/reconnect trong API hoặc thư viện DB | Compose không tự áp dụng lại startup gate cho mọi request đang chạy |
| **DNS/IP endpoint thay đổi khi container được recreate** | Dùng service name, tạo connection mới, xử lý lỗi I/O | Kết nối TCP cũ không thể tự hồi sinh |
| **Migration chưa chạy xong** | Dùng one-shot job với **service_completed_successfully** hoặc hệ thống migration chuyên dụng | Database healthy chưa có nghĩa schema ở phiên bản ứng dụng cần |
| **API đã mở HTTP port nhưng chưa sẵn sàng xử lý** | Readiness endpoint phản ánh trạng thái nghiệp vụ cần thiết | Chỉ kiểm tra TCP port có thể báo healthy giả |
| **Một dependency lỗi lâu dài** | Timeout, circuit breaker, log/cảnh báo và chính sách phục hồi | Retry vô hạn, quá dày có thể làm sự cố nghiêm trọng hơn |

Ví dụ pseudo-code retry khi API bắt đầu kết nối database:

~~~python
import time

for attempt in range(1, 6):
    try:
        connection = connect_to_database()
        break
    except TransientConnectionError:
        if attempt == 5:
            raise
        time.sleep(min(2 ** attempt, 10))
~~~

Đây là **mã giả**: **connect_to_database** và **TransientConnectionError** đại diện cho hàm/exception do thư viện database cung cấp, không phải Python standard library. Trong dự án thật, chỉ retry các lỗi tạm thời, có giới hạn thời gian và tránh retry các lỗi xác thực/cấu hình cố định. Một số client library đã có chiến lược reconnect riêng.

**Vì sao vẫn cần cả hai?** **service_healthy** là giải pháp cho bài toán **thứ tự tạo service khi startup**; retry/backoff là một phần của bài toán **độ bền kết nối trong toàn bộ vòng đời ứng dụng**.

### 14. Không nhầm healthcheck với liveness, readiness hay migration hoàn tất

Trong một số nền tảng orchestration, liveness và readiness là hai khái niệm riêng. Với Docker healthcheck truyền thống, bạn thường cung cấp **một trạng thái health duy nhất** bằng một lệnh test. Điều này có thể dẫn đến lựa chọn khó:

- Nếu probe chỉ kiểm tra **process còn chạy**, false positive: app vẫn healthy dù không gọi được database.
- Nếu probe đòi **mọi dependency bên ngoài đều hoạt động**, app có thể chuyển unhealthy khi xảy ra lỗi tạm thời, dù chính HTTP server còn sống và đang có thể trả lỗi có kiểm soát.
- Nếu probe luôn thử **ghi dữ liệu thật**, nó có thể gây tác dụng phụ hoặc tải lớn.

Vì vậy, hãy xác định healthcheck dùng để làm gì. Trong bài này, API cần Redis để cung cấp chức năng; readiness phụ thuộc Redis nên được chọn làm healthcheck nhằm phục vụ điều kiện startup cho client. Với production, có thể cần tách endpoint **/live** và **/ready** cho mục đích giám sát/orchestration khác nhau. Docker Compose không tự biến hai endpoint đó thành hai bộ tín hiệu riêng.

**Database healthy không chứng minh migration đã chạy.** Một pipeline nâng cấp thường cần bước migration riêng và bằng chứng hoàn thành thành công.

Ví dụ minh họa cấu trúc one-shot job (các image/command mang tính biểu diễn, **không phải compose.yaml chạy trực tiếp**):

~~~yaml
services:
  db:
    image: postgres:16-alpine
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]

  migrate:
    image: example/migrator:1.0
    command: ["run-migrations"]
    depends_on:
      db:
        condition: service_healthy

  api:
    image: example/api:1.0
    depends_on:
      migrate:
        condition: service_completed_successfully
~~~

Trong dự án thật cần cung cấp cấu hình DB, authentication, secrets, migration script và các version image hợp lệ. **pg_isready** chủ yếu kiểm tra PostgreSQL có chấp nhận kết nối hay không; nó **không phải phép kiểm chứng migration, quyền role hay schema**. Không dùng **service_healthy** cho migration job nếu điều bạn muốn là đợi process kết thúc thành công.

### 15. Chẩn đoán timeout khi chờ healthy

Nếu chạy **docker compose up -d** và API/client không khởi tạo theo kỳ vọng:

1. **Kiểm tra healthcheck có nằm đúng dưới service chưa.**
2. **Xem dependency đang ở starting, healthy hay unhealthy** bằng **docker compose ps -a**.
3. **Xem log dependency** để biết service thật sự đã mở cổng hoặc database có lỗi khởi tạo.
4. **Chạy probe trực tiếp bên trong dependency**, ví dụ **docker compose exec cache redis-cli ping**.
5. **Xem lịch sử health** bằng **docker inspect** nếu cần xác định exit code và output của test.
6. **Kiểm tra interval/timeout/retries/start_period** có phù hợp tốc độ khởi động thực tế không.
7. **Xem lại DNS, tên service, network và cổng đích** nếu healthcheck liên quan đến service khác.
8. **Phân biệt lỗi probe với lỗi ứng dụng:** container healthy không tự bảo đảm endpoint từ host hoặc dependent thực sự truy cập được.

Bảng tình huống:

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| **dependency failed to start: container ... is unhealthy** | Dependency không đạt healthcheck sau các lần probe | Inspect health log, startup log, sửa nguyên nhân thay vì bỏ gate ngay |
| Redis đang chạy nhưng API không được tạo | Redis healthcheck thiếu lệnh, sai cú pháp hoặc timeout quá thấp | **docker compose exec cache redis-cli ping**, kiểm tra image và test |
| Redis healthy nhưng API trả 503 khi mới start | API đang warmup hoặc lỗi runtime riêng | Xem **READY_DELAY_SECONDS**, logs API và thời gian grace period |
| API running nhưng client chưa được tạo | API health status chưa healthy | Kiểm tra endpoint **/health** và điều kiện **client.depends_on.api** |
| API healthy ngay dù DB/cache thực tế không dùng được | Probe chỉ kiểm tra TCP/process | Viết readiness test phù hợp với dependency cần thiết |
| **curl localhost** trong API thành công nhưng client gọi **api:8000** thất bại | API bind 127.0.0.1 thay vì interface network, hoặc network membership sai | Kiểm tra listen address và network, đừng chỉ sửa ports |
| API unhealthy sau khi Redis stop; client vẫn chạy | **depends_on** không phải lifecycle controller liên tục | Thiết kế retry/reconnect và giám sát, khôi phục Redis |
| Healthcheck dùng **curl** báo **not found** | Image tối giản không chứa curl | Dùng binary hiện có, ví dụ Python urllib, wget phù hợp hoặc lệnh ứng dụng |
| Healthcheck trả 0 nhưng response sai | Shell pipeline trả exit code thành công của lệnh khác, hoặc probe không validate response | Xem CMD/CMD-SHELL và exit code đúng |
| Lệnh probe lâu, health hay flapping | timeout, interval hoặc probe quá nặng | Giảm chi phí probe, điều chỉnh ngưỡng theo SLO thực tế |
| Đổi healthcheck YAML nhưng trạng thái vẫn cũ | Container chưa được recreate với config mới | **docker compose up -d SERVICE** để áp dụng; chỉ force recreate khi cần |
| **docker compose restart api** vẫn dùng biến môi trường cũ | Restart không tạo container mới | Dùng **up** để cập nhật cấu hình container đã thay |
| **--no-deps** khiến API chạy trước Redis | Cờ bỏ qua xử lý dependency của lệnh Compose | Chỉ dùng khi chủ đích vận hành service độc lập và có chiến lược phục hồi |
| API phụ thuộc DB healthy nhưng migration chưa xong | Healthcheck DB không đo schema version | Dùng migration job và **service_completed_successfully** nếu phù hợp |

**Không sửa lỗi bằng cách đặt healthcheck luôn trả 0** chỉ để làm cho Compose hoàn tất. Điều đó phá hỏng giá trị quan sát của tín hiệu healthy.

### 16. Những giới hạn vận hành cần biết

#### 16.1. Khởi động có điều kiện không phải vòng đời có điều kiện vĩnh viễn

Sau khi Compose đã tạo **api** và **client**, trạng thái health của Redis thay đổi **không mặc nhiên làm Compose chạy lại toàn bộ logic startup**, rollback data hoặc restart dependent. Docker có thể áp dụng restart policy cho container khi **tiến trình chính thoát** theo chính sách, nhưng health status **unhealthy** một mình không phải một lệnh **restart container**.

Vì thế, hệ thống phải có khả năng xử lý **dependency tạm mất**, timeout, reconnect, giới hạn retry và degradation theo nghiệp vụ.

#### 16.2. Healthcheck không thay bảo mật

Redis lab không publish cổng host, nhưng dịch vụ trên cùng mạng vẫn có thể truy cập. Trong hệ thống thật, cần authentication, TLS khi phù hợp, secrets, phân tách network và kiểm soát quyền. **Không đặt credential vào command healthcheck dạng literal** vì inspect/log có thể làm lộ.

Một healthcheck thành công cũng không chứng minh backup có thể restore, dữ liệu volume còn nguyên hoặc trạng thái replication đã đồng bộ. Phải kiểm tra các mục tiêu đó bằng quy trình phù hợp.

#### 16.3. Phạm vi phiên bản Compose

Cú pháp **depends_on** dạng dài, các giá trị condition và tùy chọn healthcheck mở rộng có thể khác về mức hỗ trợ giữa các bản Compose và các nền tảng triển khai. Bài lab dành cho **Docker Compose plugin v2 hiện đại**. Dùng:

~~~bash
docker compose version
docker compose config --quiet
~~~

Nếu một trường không được hỗ trợ, kiểm tra plugin/Compose Specification đúng phiên bản thay vì tự đổi tên trường. **docker-compose** v1 cũ và **docker compose** v2 không phải cùng đường phát triển, và một số tính năng khác nhau.

#### 16.4. Cần phân biệt docker compose up và docker compose run

**docker compose up** áp dụng dependency graph theo cấu hình để tạo stack. Với một số lệnh nhắm riêng service, chẳng hạn **docker compose up -d --no-deps api**, bạn yêu cầu Compose bỏ qua khởi tạo dependency theo mục tiêu thao tác. Đừng dùng **--no-deps** nếu đang trông cậy hoàn toàn vào health gate để bảo đảm dependency sẵn sàng.

Lệnh **docker compose run** tạo container one-off theo mục đích riêng, không tự suy rằng mọi điều kiện/port/lifecycle giống **up**. Khi kiểm tra luồng startup đầy đủ, ưu tiên dùng **up** đúng cấu hình.

### 17. Thực hành mở rộng: thiết kế một startup chain hoàn chỉnh

Một stack ứng dụng có thể có:

~~~text
database (healthcheck)
    ↓ service_healthy
migration job (exit 0 khi hoàn tất)
    ↓ service_completed_successfully
API (healthcheck thực)
    ↓ service_healthy
worker/client
~~~

Mỗi cạnh có điều kiện riêng:

- Database phải **trả lời kiểm tra readiness**.
- Migration phải **thực thi thành công một lần**.
- API phải **sẵn sàng phục vụ** các request cần thiết.
- Worker/client nên có **retry/reconnect** khi API thay đổi trạng thái sau startup.

Tuy nhiên, **đừng đặt quá nhiều dependency không cần thiết**: một service chỉ thực hiện tác vụ độc lập với API không cần bị chặn bởi health của API. Chọn quan hệ theo **nhu cầu thực** chứ không phải một chuỗi toàn hệ thống để trông có thứ tự.

Phải tránh vòng phụ thuộc như **api depends_on worker** và **worker depends_on api**; một đồ thị startup có chu trình không có thứ tự topo hợp lệ. Nếu hai service cần giao tiếp hai chiều sau khi chạy, hãy thiết kế một chiều startup khi thực sự cần, hoặc để ứng dụng tự tìm lại dependency khi cả hai đã lên.

### 18. Bài tập thực hành

**Bài 1 — Dự đoán thứ tự.** Cho:

~~~yaml
services:
  cache:
    image: redis:7-alpine
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]

  api:
    image: example/api:dev
    depends_on:
      cache:
        condition: service_healthy
~~~

Hỏi: API có được tạo chỉ vì Redis container đang running hay không? **Đáp án:** Không; Compose chờ **cache** được đánh dấu healthy theo probe **redis-cli ping** trong các luồng startup phụ thuộc áp dụng.

**Bài 2 — Tại sao health status vẫn starting?** API có **start_period: 5s**, **interval: 3s**, **retries: 8**, và warmup mô phỏng 12 giây. Hãy giải thích tại sao nó có thể running nhưng chưa healthy; vì sao healthcheck có thể trả HTTP 503 nhiều lần mà chưa trở thành unhealthy ngay.

**Bài 3 — Phát hiện probe không đủ mạnh.** API healthcheck chỉ kiểm tra **socket lắng nghe 8000**, trong khi chức năng chính cần truy cập PostgreSQL. Hãy đề xuất một readiness probe phản ánh điều kiện nghiệp vụ thực sự, đồng thời cân nhắc chi phí và việc không gây thay đổi dữ liệu.

**Bài 4 — Sửa lỗi thiếu chương trình kiểm tra.** Image không có curl nhưng Compose healthcheck dùng **curl -f http://localhost:8000/health**. Hãy sửa sang dùng Python urllib nếu image chứa Python, hoặc bổ sung một công cụ probe phù hợp trong build theo nhu cầu. Giải thích vì sao shell/CMD sai cũng làm probe fail.

**Bài 5 — Chứng minh phụ thuộc chỉ ở startup.** Dựng lab, chờ cả ba service hoạt động, chạy **docker compose stop cache** rồi quan sát **ps**, **logs client**, endpoint **/health**. Sau đó **docker compose start cache**. Hãy giải thích vì sao client vẫn tồn tại và có thể hồi phục khi Redis trở lại.

**Bài 6 — Migration job.** Một job chạy migration rồi exit 0; API chỉ được start khi migration hoàn tất. Vì sao chọn **service_completed_successfully** thay vì **service_healthy**? Hãy vẽ chuỗi database → migrate → api với condition phù hợp.

**Bài 7 — Healthcheck localhost.** API chạy và trả HTTP 200 khi gọi **127.0.0.1:8000/health** từ chính container, nhưng client không truy cập được **api:8000**. Hãy nêu ít nhất ba kiểm tra tiếp theo: server bind address, network chung/DNS, cổng thực sự lắng nghe và firewall/namespace khi cần.

**Bài 8 — Tránh thiết kế giả an toàn.** Đồng đội đề xuất **sleep 30** cho mọi service, sau đó bỏ healthcheck và retry. Hãy chỉ ra ba vấn đề: thời gian cố định không phản ánh readiness, khởi động chậm không cần thiết và không phục hồi được dependency bị mất sau startup.

**Bài 9 — Đánh giá cảnh báo.** API chuyển **unhealthy** khi Redis down nhưng tiến trình HTTP vẫn chạy. Đây có nhất thiết là lỗi healthcheck không? Hãy giải thích ý nghĩa của readiness đã chọn và lý do cần phân biệt tín hiệu readiness với liveness trong hệ thống lớn.

### 19. Checklist tự đánh giá

- [ ] Tôi phân biệt được **started**, **running**, **healthy** và **ready**.
- [ ] Tôi viết được healthcheck phù hợp với service và biết nó chạy bên trong container.
- [ ] Tôi hiểu **test**, **interval**, **timeout**, **retries**, **start_period**.
- [ ] Tôi biết khi nào dùng **CMD** và **CMD-SHELL**.
- [ ] Tôi biết khai báo **depends_on.cache.condition: service_healthy**.
- [ ] Tôi hiểu cú pháp ngắn **depends_on** không bảo đảm dependency ready.
- [ ] Tôi phân biệt được **service_started**, **service_healthy**, **service_completed_successfully**.
- [ ] Tôi chạy được lab với thứ tự **Redis → API → client** dựa trên readiness gates.
- [ ] Tôi quan sát được API running nhưng /health trả 503 trước khi ready.
- [ ] Tôi biết kiểm tra bằng **docker compose ps**, **logs**, **exec** và **docker inspect**.
- [ ] Tôi giải thích được vì sao client không bị Compose tự dừng khi Redis chuyển unhealthy.
- [ ] Tôi biết ứng dụng vẫn cần retry, timeout và reconnect sau startup.
- [ ] Tôi không dùng healthcheck luôn trả 0 hoặc **sleep** cố định như giải pháp thay readiness thật.
- [ ] Tôi hiểu healthcheck không thay thế bảo mật, backup hay xử lý dữ liệu bền vững.
- [ ] Tôi biết không dùng **down -v** chỉ để sửa một lỗi startup.

Khi hoàn thành lab và không còn cần container:

~~~bash
docker compose down
~~~

Lệnh này dừng và xóa container cùng network do project tạo, **mặc định giữ named volume redis_data**. Không dùng **docker compose down -v** để kết thúc bài thử readiness nếu bạn muốn bảo toàn dữ liệu Redis đã lưu trong volume. Khi cần chạy lại từ đầu, dùng **docker compose up -d --build**; nếu muốn kiểm tra thứ tự từng bước, có thể mở một terminal thứ hai để quan sát **docker compose ps -a** khi lệnh **up** đang áp dụng các health gates.

**Kết quả mong đợi:** Bạn có thể cấu hình healthcheck phản ánh readiness của dependency, dùng **depends_on: condition: service_healthy** để kiểm soát thứ tự tạo service trong Docker Compose, và xác minh bằng trạng thái/HTTP/log thay vì đoán theo thời gian. Đồng thời, bạn biết rõ giới hạn: điều kiện healthy giúp giảm lỗi khởi động quá sớm nhưng **không thay thế** cơ chế chịu lỗi, giám sát và phục hồi kết nối trong toàn bộ vòng đời một stack nhiều container.
