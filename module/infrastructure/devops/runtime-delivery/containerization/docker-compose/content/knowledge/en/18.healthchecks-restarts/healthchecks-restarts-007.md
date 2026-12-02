# Sức khỏe và khởi động lại

## Phân biệt healthcheck thất bại với điều kiện tự khởi động lại container

Một container có thể tiếp tục **running** dù Docker đánh dấu nó **unhealthy**. Ví dụ, tiến trình HTTP server vẫn phục vụ trang chủ, nhưng endpoint **/health** trả mã **503** vì không kết nối được Redis hoặc vì probe đang kiểm tra sai điều kiện. Nếu service được khai báo **restart: always** hay **restart: unless-stopped**, Docker **không tự động restart container chỉ vì healthcheck thất bại**.

Ngược lại, khi **tiến trình chính PID 1 kết thúc**, container chuyển khỏi trạng thái running. Docker Engine có thể khởi động lại container theo **restart policy**, tùy giá trị chính sách, exit code và việc container có bị dừng thủ công hay không. Hai cơ chế phục vụ hai câu hỏi khác nhau:

- **Healthcheck:** Theo phép kiểm tra đã định nghĩa, dịch vụ trong container có đang khỏe?
- **Restart policy:** Khi vòng đời của container kết thúc, Docker có nên thử khởi động lại?

Bài này thuộc chương **Sức khỏe và khởi động lại** của module **DEVOPS_DOCKER_COMPOSE**. Mục tiêu module là khai báo và vận hành stack nhiều container bằng service, network, volume, biến môi trường, healthcheck, phụ thuộc và secrets, có thể tái tạo môi trường phát triển hoặc kiểm thử tích hợp, bảo vệ dữ liệu bền vững và xử lý sự cố. Trong bài, bạn sẽ tự kiểm chứng rằng **healthcheck lỗi không làm RestartCount tăng**, nhưng việc PID 1 kết thúc có thể kích hoạt restart policy.

### 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **container lifecycle state** với **health status**.
2. Giải thích vì sao **healthcheck exit code khác 0** không đồng nghĩa **PID 1 exit**.
3. Đọc các chính sách **restart: "no"**, **always**, **unless-stopped**, **on-failure**.
4. Phân biệt service-level restart policy, **docker compose restart** và **depends_on.restart**.
5. Kiểm tra **State.Status**, **State.Health.Status**, **RestartCount** và health log bằng Docker CLI.
6. Chạy stack **Redis + Python API**, chủ động tạo trạng thái unhealthy nhưng container vẫn running.
7. Kiểm chứng restart policy bằng cách cho **PID 1 kết thúc trong lab**; phân biệt restart với recreate.
8. Phân tích cách hệ thống phục hồi khi Redis dừng sau startup mà không buộc phải restart API.
9. Tránh những cách xử lý nguy hiểm: biến healthcheck thành script kill PID 1, restart loop vô hạn, hoặc xóa volume.

### 2. Hai trục trạng thái khác nhau

Container lifecycle và healthcheck không phải một tín hiệu duy nhất.

| Khái niệm | Ý nghĩa | Lấy bằng gì? |
|---|---|---|
| **created** | Container đã được tạo nhưng chưa thực thi tiến trình chính | Docker container state |
| **running** | Tiến trình chính còn đang chạy | **.State.Status** |
| **exited** | Tiến trình chính đã kết thúc, container dừng | **.State.Status** và **.State.ExitCode** |
| **starting** | Healthcheck đang ở giai đoạn kiểm tra ban đầu | **.State.Health.Status** |
| **healthy** | Probe thành công theo cách đã định nghĩa | **.State.Health.Status** |
| **unhealthy** | Probe liên tiếp thất bại đủ ngưỡng | **.State.Health.Status** |
| **restart count** | Số lần Docker restart cùng container đó | **.RestartCount** |

Một tổ hợp hoàn toàn hợp lệ là:

~~~text
State.Status         = running
State.Health.Status  = unhealthy
RestartCount         = 0
~~~

Nó có nghĩa container đang chạy, nhưng phép kiểm tra sức khỏe không đạt. Nó **không tự nói** tiến trình bị crash, cũng không chứng minh restart policy chưa được cấu hình.

Ngược lại, một tiến trình có thể **exit 1** và được chính sách restart chạy lại dù service **không có healthcheck**. Chính sách restart không đòi có health status.

~~~mermaid
flowchart TD
    A["Container bắt đầu chạy"] --> B{"PID 1 còn sống?"}
    B -->|"Có"| C{"Healthcheck thành công?"}
    C -->|"Có"| D["running + healthy"]
    C -->|"Chưa đủ ngưỡng lỗi"| E["running + starting / đang đánh giá"]
    C -->|"Lỗi đủ ngưỡng"| F["running + unhealthy"]
    D --> B
    E --> B
    F --> B
    B -->|"Không"| G["Container exited"]
    G --> H{"Restart policy áp dụng?"}
    H -->|"Có"| I["Docker thử restart container"]
    I --> A
    H -->|"Không"| J["Giữ container ở trạng thái dừng"]
~~~

Sơ đồ giản lược cho mục đích học tập. Tín hiệu unhealthy **không có một cạnh mặc định tự dẫn tới restart**. Thời gian kích hoạt policy, manual stop và restart backoff còn phụ thuộc Docker Engine.

### 3. Healthcheck thực sự thực thi gì?

Ví dụ API có Python và endpoint **/health**:

~~~yaml
services:
  api:
    image: example/api:dev
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 3s
      timeout: 2s
      retries: 3
      start_period: 3s
~~~

Docker định kỳ chạy một **lệnh probe bên trong container**:

- Khi endpoint trả HTTP 200, lệnh Python thường hoàn thành với exit code 0.
- Khi endpoint trả HTTP 503, **urllib.request.urlopen** ném exception, tiến trình probe kết thúc khác 0.
- Nếu kết nối bị từ chối, timeout hoặc image không có binary **python**, healthcheck cũng thất bại.
- Tiến trình chạy lệnh healthcheck **không phải PID 1**. Việc nó thất bại **không làm ứng dụng chính tự thoát**.

Các tùy chọn:

| Trường | Công dụng | Lỗi thường gặp |
|---|---|---|
| **test** | Lệnh kiểm tra, dạng CMD/CMD-SHELL hoặc hình thức được hỗ trợ | Binary không nằm trong image, probe dùng nhầm hostname/port |
| **interval** | Tần suất probe | Quá dày gây tải, quá thưa phát hiện lỗi chậm |
| **timeout** | Thời gian tối đa cho một lần chạy probe | Quá ngắn gây false negative |
| **retries** | Ngưỡng các lần probe lỗi liên tiếp để chuyển unhealthy | Nhầm với số lần restart |
| **start_period** | Grace period cho giai đoạn khởi động | Tưởng rằng Docker bắt buộc chờ hết rồi mới healthy |
| **start_interval** | Nhịp probe trong giai đoạn startup ở phiên bản hỗ trợ | Dùng khi Compose/Engine quá cũ |

Trong **start_period**, các probe thất bại ban đầu không bị tính như lỗi để đạt ngưỡng unhealthy. Khi một probe thành công ngay trong khoảng này, Docker có thể chuyển sang healthy sớm; start_period **không phải sleep cố định**.

Nếu không có healthcheck, **.State.Health** có thể không tồn tại. Container running **không tự động** mang nghĩa đã healthy.

#### 3.1. CMD và CMD-SHELL

Ví dụ trực tiếp cho Redis:

~~~yaml
healthcheck:
  test: ["CMD", "redis-cli", "ping"]
~~~

Dạng CMD truyền chương trình và các tham số mà không yêu cầu shell xử lý. Nếu cần biểu thức shell:

~~~yaml
healthcheck:
  test: ["CMD-SHELL", "redis-cli ping | grep -q PONG"]
~~~

Dạng CMD-SHELL yêu cầu image có shell và các công cụ tương ứng. Dùng **curl** khi image không chứa curl sẽ báo probe fail dù tiến trình ứng dụng vẫn bình thường. Không thêm công cụ chỉ để có healthcheck nếu có một phép thử nhẹ hơn bằng binary đã tồn tại.

**Một healthcheck thành công chỉ chứng minh điều mà phép thử đang đo.** Probe localhost có thể trả 200 trong khi service không truy cập được từ container khác vì server chỉ bind 127.0.0.1 hoặc network bị cấu hình sai.

### 4. Chính sách restart của Docker Compose

Cấu hình restart policy ở mức service:

~~~yaml
services:
  api:
    image: example/api:dev
    restart: unless-stopped
~~~

Bảng ý nghĩa chính:

| Giá trị | Khi nào áp dụng | Healthcheck 503 trong lúc PID 1 vẫn sống |
|---|---|---|
| **"no"** | Không tự restart; là mặc định khi không khai báo | **Không restart** |
| **always** | Thử restart khi container kết thúc, tuân thủ ngoại lệ manual stop | **Không restart** |
| **unless-stopped** | Thử restart tương tự always, nhưng giữ trạng thái dừng có chủ đích qua daemon restart | **Không restart** |
| **on-failure** | Restart khi tiến trình chính kết thúc với exit code khác 0 | **Không restart** |
| **on-failure:5** | Tương tự on-failure nhưng có giới hạn retry | **Không restart** |

**Đặt dấu nháy cho restart: "no"** để YAML không diễn giải từ **no** thành boolean ở các parser dùng quy tắc YAML cũ.

Các giới hạn vận hành cần nhớ:

- Docker restart policy thường chỉ bắt đầu được áp dụng khi container đã chạy thành công một khoảng thời gian theo cơ chế Engine, thường được mô tả là **khoảng 10 giây**. Giết PID 1 ngay lập tức sau khi tạo container có thể không cho kết quả minh họa mong muốn.
- **Manual stop** do người vận hành gọi qua Docker/Compose được phân biệt với tiến trình tự exit. Container được stop thủ công không lập tức tự start lại chỉ vì đã đặt unless-stopped.
- Với **unless-stopped**, container đã dừng có chủ đích không tự khởi động lại khi Docker daemon khởi động lại.
- Với **on-failure**, **HTTP 500/503** không phải exit code của tiến trình chính; chỉ khi PID 1 thực sự kết thúc với mã lỗi phù hợp, policy mới có thể restart.
- Restart policy **không sửa cấu hình sai**. Nếu app crash vì không tìm thấy secret, nó có thể rơi vào crash loop.

Ví dụ **restart: on-failure:5** phù hợp hơn cho một số tác vụ có thể retry khi tiến trình báo thất bại; **restart: always** có thể khiến one-shot job hoàn thành exit 0 vẫn bị thực thi lại, gây lặp nghiệp vụ ngoài ý muốn.

### 5. Ba chữ restart rất dễ nhầm

**Một — service restart policy:**

~~~yaml
services:
  api:
    image: example/api:dev
    restart: unless-stopped
~~~

Đây là chính sách Docker Engine thực thi đối với vòng đời container.

**Hai — lệnh của người vận hành:**

~~~bash
docker compose restart api
~~~

Lệnh này chủ động restart service. Nó **không chứng minh healthcheck gây restart** và không tự nạp mọi thay đổi trong YAML hoặc biến môi trường vào một container đã tạo. Khi sửa Compose config, dùng **docker compose up -d api** để Compose áp dụng cấu hình/recreate khi cần.

**Ba — restart trong depends_on dạng dài:**

~~~yaml
services:
  cache:
    image: redis:7-alpine

  api:
    image: example/api:dev
    depends_on:
      cache:
        condition: service_started
        restart: true
~~~

**depends_on.cache.restart: true** liên quan đến một số thao tác Compose tường minh cập nhật/restart dependency (trên phiên bản hỗ trợ). Nó **không làm API tự restart bất cứ khi nào Redis unhealthy hoặc crash**.

Một số nền tảng còn có **deploy.restart_policy**. Không coi tất cả các trường restart là tương đương nếu chưa xác nhận nền tảng và phiên bản cụ thể.

### 6. Bài lab: Redis healthy, API unhealthy nhưng PID 1 vẫn chạy

Lab gồm hai service:

- **cache:** Redis image **redis:7-alpine**, healthcheck Redis PING, named volume **redis_data**, restart policy.
- **api:** Python HTTP API tự build, bind 0.0.0.0:8000, chờ Redis healthy lúc khởi tạo và dùng **restart: unless-stopped**. Ban đầu **HEALTH_MODE=fail** khiến **/health** trả 503 có chủ đích, nhưng endpoint **/** vẫn trả 200.

Ta dùng API để quan sát **health failure mà không có process exit**, rồi cho PID 1 kết thúc để kiểm tra restart policy. Sau đó, ta sửa biến môi trường, recreate service và thử phụ thuộc Redis mất sau startup.

#### 6.1. Chuẩn bị

Cần Docker Engine, Docker Compose plugin v2, terminal, editor và kết nối mạng cho lần tải image đầu tiên. Bài lab publish TCP **8080** trên loopback host; nếu đã có ứng dụng giữ cổng đó, chọn cổng host khác.

~~~bash
docker version
docker compose version
docker info
~~~

Tạo thư mục:

~~~text
compose-health-restart-lab/
├── compose.yaml
└── api/
    ├── Dockerfile
    ├── .dockerignore
    └── app.py
~~~

Chạy mọi lệnh Compose tiếp theo từ **compose-health-restart-lab**.

#### 6.2. Viết API cố tình phân biệt root endpoint và health endpoint

Nội dung **api/app.py**:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


HEALTH_MODE = os.environ.get("HEALTH_MODE", "fail").lower()
CACHE_HOST = os.environ.get("CACHE_HOST", "cache")
CACHE_PORT = int(os.environ.get("CACHE_PORT", "6379"))


def redis_ping():
    try:
        with socket.create_connection((CACHE_HOST, CACHE_PORT), timeout=2) as conn:
            conn.settimeout(2)
            conn.sendall(b"*1\r\n$4\r\nPING\r\n")
            return conn.recv(64).startswith(b"+PONG\r\n")
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404, "Not Found")
            return

        redis_ok = redis_ping()
        healthy = HEALTH_MODE == "ok" and redis_ok

        if self.path == "/health":
            http_status = 200 if healthy else 503
            payload = {
                "status": "ok" if healthy else "unhealthy"
            }
        else:
            http_status = 200
            payload = {
                "service": "api",
                "health_mode": HEALTH_MODE,
                "redis_ok": redis_ok,
                "process_still_running": True
            }

        body = json.dumps(payload).encode("utf-8")
        self.send_response(http_status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print(
        f"Listening on 0.0.0.0:8000, HEALTH_MODE={HEALTH_MODE}",
        flush=True
    )
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

API kiểm tra Redis bằng **PING**. **GET /** trả 200 để cho thấy server còn phục vụ HTTP và kèm trường **redis_ok**. **GET /health** chỉ trả 200 khi **HEALTH_MODE=ok** và Redis PING thành công; còn lại trả 503. Không có chỗ nào trong chương trình tự thoát khi /health trả 503.

Đây là một HTTP server minh họa bằng Python standard library, không phải một dịch vụ production. Trong thực tế cần readiness phù hợp, timeouts, graceful shutdown, authentication và tránh trả quá nhiều dữ liệu vận hành lên endpoint công khai.

Tạo **api/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY app.py .

EXPOSE 8000
CMD ["python", "-u", "app.py"]
~~~

**CMD dạng exec** giúp Python chạy với vai trò tiến trình chính của container để minh họa PID 1. Không thay bằng một shell wrapper không có **exec** rồi vẫn suy luận như cũ về tín hiệu gửi tới PID 1.

Nội dung **api/.dockerignore**:

~~~text
.git/
__pycache__/
*.pyc
.venv/
.env
secrets/
~~~

#### 6.3. Khai báo Compose đầy đủ

~~~yaml
name: compose-health-restart-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 3s
      timeout: 2s
      retries: 5
      start_period: 5s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    environment:
      HEALTH_MODE: "fail"
      CACHE_HOST: cache
      CACHE_PORT: "6379"
    ports:
      - "127.0.0.1:8080:8000"
    restart: unless-stopped
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 3s
      timeout: 2s
      retries: 3
      start_period: 3s

volumes:
  redis_data:
~~~

Đọc các cấu hình chính:

| Khai báo | Ý nghĩa |
|---|---|
| **cache.healthcheck** | Redis PING để đánh giá cache có phản hồi lệnh |
| **api.depends_on.cache.condition: service_healthy** | Compose chờ cache healthy trước khi tạo api |
| **api.healthcheck** | Gọi **/health** trong chính container API |
| **HEALTH_MODE: "fail"** | Cố ý làm healthcheck của API thất bại |
| **api.restart: unless-stopped** | Chính sách khi container API dừng do vòng đời tiến trình |
| **ports: 127.0.0.1:8080:8000** | Publish API qua loopback của host cho lab |
| **redis_data** | Named volume cho Redis, tách dữ liệu khỏi writable layer |

API không có dependent nào yêu cầu **api: service_healthy**, vì vậy **docker compose up -d** có thể hoàn tất sau khi API được start dù health của API sẽ chuyển sang unhealthy. Nếu bạn thêm dependent chờ API healthy hoặc chạy **docker compose up --wait**, việc cố tình fail health có thể dẫn đến lỗi chờ; đó là kết quả đúng theo cơ chế chờ healthy, không phải restart.

Redis trong bài lab không bật xác thực nhưng không publish cổng host. Không dùng cấu hình này trên mạng không tin cậy; trong môi trường thật cần secrets, xác thực và network segmentation.

### 7. Thí nghiệm A: Unhealthy nhưng không restart

Kiểm tra và khởi động:

~~~bash
docker compose config --quiet
docker compose config --services
docker compose up -d --build
docker compose ps
docker compose logs --tail=40 api cache
~~~

Khi đủ các lần probe thất bại, **api** dự kiến hiển thị **running/unhealthy** (ví dụ Up (unhealthy) tùy Docker CLI). **cache** dự kiến healthy.

Gọi từ host:

~~~bash
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/health
~~~

Trên PowerShell, nếu **curl** được ánh xạ thành alias khác, dùng **curl.exe**.

| Endpoint | Kết quả kỳ vọng | Điều chứng minh |
|---|---|---|
| **GET /** | HTTP 200 | HTTP server vẫn chạy và phản hồi |
| **GET /health** | HTTP 503 | Healthcheck đang kiểm tra điều kiện cố tình thất bại |

Một phản hồi ví dụ từ **GET /**:

~~~json
{
  "service": "api",
  "health_mode": "fail",
  "redis_ok": true,
  "process_still_running": true
}
~~~

Lấy container ID:

~~~bash
docker compose ps -q api
~~~

Thay chữ **CONTAINER_ID** trong các lệnh sau bằng ID thực tế (không nhập nguyên chữ placeholder):

~~~bash
docker inspect --format '{{.State.Status}}' CONTAINER_ID
docker inspect --format '{{.State.Health.Status}}' CONTAINER_ID
docker inspect --format '{{.RestartCount}}' CONTAINER_ID
docker inspect --format '{{json .State.Health.Log}}' CONTAINER_ID
~~~

Sau khi healthcheck chuyển unhealthy, kỳ vọng ở một container mới chưa từng restart:

~~~text
State.Status         = running
State.Health.Status  = unhealthy
RestartCount         = 0
~~~

**Điều quyết định:** nhiều kết quả probe trong Health.Log có thể mang exit code khác 0, nhưng **RestartCount không tăng chỉ vì những probe lỗi đó**. Nếu RestartCount trước bài lab khác 0, cần so giá trị trước/sau trên **cùng container ID**, không giả định luôn bằng 0.

Thông tin từ **Health.Log** có thể chứa output/traceback của lệnh probe. Với môi trường thật, kiểm tra dữ liệu nhạy cảm trước khi chia sẻ log hoặc output của **docker inspect**.

### 8. Thí nghiệm B: PID 1 kết thúc và restart policy kích hoạt

Giữ **HEALTH_MODE=fail** và **restart: unless-stopped**. Chỉ thực hiện khi container đã chạy đủ lâu để policy của Docker Engine có hiệu lực; hoàn thành thí nghiệm A và quan sát tới unhealthy thường tạo khoảng thời gian phù hợp.

Ghi nhận container ID và RestartCount trước thao tác. Sau đó gửi tín hiệu **SIGTERM** tới PID 1 **từ bên trong container**:

~~~bash
docker compose exec -T api python -c "import os, signal; os.kill(1, signal.SIGTERM)"
~~~

**Chỉ chạy lệnh này trong môi trường lab có quyền thử nghiệm.** Do Python server là PID 1, tín hiệu làm tiến trình chính kết thúc. Phiên **exec** có thể bị ngắt hoặc trả lỗi vì container dừng; điều đó không tự chứng minh thí nghiệm thất bại.

Quan sát Docker Engine đưa container trở lại chạy:

~~~bash
docker compose ps -a
docker compose logs --tail=50 api
docker compose ps -q api
~~~

Dùng ID thực tế của API sau thao tác để kiểm tra:

~~~bash
docker inspect --format '{{.State.Status}}' CONTAINER_ID
docker inspect --format '{{.State.Health.Status}}' CONTAINER_ID
docker inspect --format '{{.RestartCount}}' CONTAINER_ID
~~~

**Kỳ vọng:** restart policy **unless-stopped** làm Docker tự khởi động lại cùng container; **RestartCount tăng**. Health có thể tạm starting rồi trở về **unhealthy**, vì môi trường của API vẫn chứa **HEALTH_MODE=fail**.

Điều vừa xảy ra là **PID 1 kết thúc** nên restart policy được xét; **không phải healthcheck thất bại tự gây restart**. Việc server có log khởi động thêm lần nữa sau tín hiệu cũng là bằng chứng bổ sung.

Một restart do Engine thường giữ cùng **container ID**. Ngược lại, khi Compose **recreate**, container ID đổi và RestartCount của container mới được tính riêng. Vì vậy phải luôn đối chiếu ID trước/sau khi muốn so restart counts.

### 9. Thí nghiệm C: Sửa health bằng recreate, không nhầm thành restart

Trong **compose.yaml**, sửa trường môi trường của API từ:

~~~yaml
environment:
  HEALTH_MODE: "fail"
  CACHE_HOST: cache
  CACHE_PORT: "6379"
~~~

sang:

~~~yaml
environment:
  HEALTH_MODE: "ok"
  CACHE_HOST: cache
  CACHE_PORT: "6379"
~~~

Áp dụng:

~~~bash
docker compose config --quiet
docker compose up -d api
docker compose ps
curl -i http://127.0.0.1:8080/health
~~~

Khi Redis khỏe, **GET /health** dự kiến trả HTTP 200; API chuyển healthy sau probe. Chỉ đổi runtime environment nên **không cần build lại image**.

Đây là **Compose áp dụng cấu hình thay đổi và có thể recreate container**, không phải restart tự động do health. Container ID có thể đổi và RestartCount của container mới có thể quay về 0.

**docker compose restart api** chỉ chủ động restart container đã tồn tại; nó không tự cập nhật tập biến môi trường đã lưu khi container được tạo. Để nhận giá trị **HEALTH_MODE=ok** trong YAML, dùng **up** như trên hoặc **up -d --force-recreate api** nếu muốn bắt buộc recreate có chủ đích.

### 10. Thí nghiệm D: Cache dừng, API unhealthy nhưng không restart toàn stack

Giữ HEALTH_MODE=ok và xác minh Redis/API healthy. Sau đó dừng Redis bằng lệnh thủ công:

~~~bash
docker compose stop cache
docker compose ps -a
curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/health
~~~

Dự kiến:

- Redis được **stop thủ công**, nên không bật lại ngay chỉ vì có **restart: unless-stopped**.
- API vẫn chạy HTTP; **GET /** trả 200 với **redis_ok=false**.
- **GET /health** trả 503; sau đủ probe lỗi, Health.Status có thể thành **unhealthy**.
- **RestartCount của API không tăng do healthcheck lỗi**.

Bật lại Redis:

~~~bash
docker compose start cache
docker compose ps
curl -i http://127.0.0.1:8080/health
~~~

Khi Redis trả PONG và API thử kết nối mới, **/health** sẽ trở lại 200; health status trở thành healthy ở lần probe phù hợp **không cần restart API**.

**depends_on: condition: service_healthy** trong Compose giúp chờ dependency healthy **khi startup**, không phải một controller liên tục khởi động lại mọi dependent mỗi khi Redis unhealthy.

### 11. Dừng thủ công khác process exit

Hai thao tác sau mang ý nghĩa khác nhau.

**Manual stop do người vận hành yêu cầu:**

~~~bash
docker compose stop api
docker compose ps -a
~~~

Docker sẽ tôn trọng hành động dừng có chủ đích theo quy tắc restart policy. Với **unless-stopped**, container không lập tức tự khởi động lại. Khi muốn chạy lại:

~~~bash
docker compose start api
~~~

**PID 1 kết thúc do tín hiệu gửi trong container:**

~~~bash
docker compose exec -T api python -c "import os, signal; os.kill(1, signal.SIGTERM)"
~~~

Trường hợp này không phải lệnh Docker stop; Engine quan sát tiến trình chính kết thúc và có thể kích hoạt restart policy nếu đủ điều kiện.

Vì vậy không thể kết luận **unless-stopped không hoạt động** chỉ vì sau **docker compose stop api** container vẫn dừng. Đó là hành vi được thiết kế.

Một khác biệt thực tế: với **always**, quy tắc khi Docker daemon restart có thể khiến container bị stop thủ công được chạy lại trong hoàn cảnh thích hợp; còn **unless-stopped** nhằm giữ trạng thái stop có chủ đích. Trước khi dựa vào hành vi đó cho maintenance, kiểm tra tài liệu và runtime của môi trường sử dụng.

### 12. on-failure không dựa trên HTTP status

Ví dụ:

~~~yaml
services:
  api:
    image: example/api:dev
    restart: "on-failure:5"
~~~

Chính sách này dựa vào **exit code của tiến trình chính**.

| Tình huống | PID 1 | Restart theo on-failure? |
|---|---|---|
| API trả HTTP 503 nhưng server vẫn chạy | Vẫn sống | **Không** |
| API phát sinh lỗi chưa xử lý và kết thúc với exit 1 | Đã kết thúc không thành công | **Có thể**, theo policy và giới hạn |
| One-shot job hoàn thành bình thường với exit 0 | Đã kết thúc thành công | **Không** |

Dù lệnh healthcheck trả exit code 1, đó là **mã thoát của tiến trình probe**, không phải PID 1. Do đó không tự kích hoạt **on-failure**.

Nếu muốn một service tự phục hồi khi một phép đo sức khỏe không đạt trong thời gian dài, phải thiết kế **giám sát/controller bổ sung có điều kiện rõ ràng**, hoặc để ứng dụng tự xử lý lỗi thích hợp. Docker healthcheck riêng lẻ **không trở thành restart controller**.

### 13. Tại sao không dùng healthcheck để kill PID 1?

Đôi khi có gợi ý: healthcheck thất bại thì chạy **kill 1**, rồi để restart policy cứu container. Đó **không nên** là thiết kế mặc định:

1. Một sự cố mạng tạm thời có thể khiến nhiều service cùng exit, làm gián đoạn lớn hơn.
2. Probe sai đường dẫn, thiếu binary hoặc timeout quá ngắn có thể gây restart loop dù ứng dụng hoạt động.
3. Restart liên tục tiêu hao CPU, I/O, thời gian khởi tạo và có thể phá vỡ các request đang xử lý.
4. Một container vừa restart có thể mất thông tin hữu ích để chẩn đoán lỗi ban đầu.
5. Việc gửi tín hiệu dừng không thay cho graceful shutdown, xử lý transaction và bảo toàn dữ liệu.
6. Restart không sửa được password sai, schema không tương thích hay dependency đang bị mất.

**Healthcheck nên là phép đo.** Nếu cần tự động điều phối phục hồi theo sức khỏe, đó là chính sách vận hành riêng cần có ngưỡng, giám sát, chống crash loop, quyền truy cập và kiểm thử.

### 14. Ứng dụng cần cơ chế phục hồi sau startup

Cả **service_healthy** và **restart policy** đều chưa đủ để bảo đảm một API gọi Redis/PostgreSQL ổn định trong toàn bộ vòng đời.

Chiến lược quan trọng:

- **Timeout:** tránh lệnh mạng treo mãi.
- **Retry có giới hạn:** thử lại lỗi tạm thời, tránh retry vô hạn lỗi password/schema cố định.
- **Exponential backoff và jitter:** tránh tất cả replica tấn công dependency ngay sau khi phục hồi.
- **Reconnect:** loại bỏ kết nối TCP chết và tạo kết nối mới khi endpoint thay đổi.
- **Circuit breaker** khi phù hợp: giảm tải dependency đang lỗi và cho phép phục hồi từng phần.
- **Graceful degradation:** trả thông báo lỗi có kiểm soát khi chức năng phụ thuộc không sẵn sàng.
- **Health/readiness phù hợp:** đo điều kiện đủ mạnh cho luồng cần chạy, không chỉ thấy PID tồn tại.
- **Alerting:** cảnh báo unhealthy kéo dài, crash loop, OOM và số lỗi nghiệp vụ tăng.

Mã giả minh họa:

~~~python
def fetch_with_retry():
    for attempt in range(5):
        try:
            return fetch_dependency(timeout=2)
        except TransientNetworkError:
            if attempt == 4:
                raise
            sleep_with_backoff_and_jitter(attempt)
~~~

Đoạn này **không phải mã Python chạy độc lập**: các tên **fetch_dependency**, **TransientNetworkError** và **sleep_with_backoff_and_jitter** là vị trí dành cho hàm/cơ chế thực tế của thư viện client. Với các thao tác tạo giao dịch, cần bảo đảm idempotency trước khi retry để tránh tác vụ bị thực hiện lặp.

### 15. Điều tra có bằng chứng trước khi quyết định restart

Các lệnh đọc trạng thái:

~~~bash
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=80 api cache
docker compose ps -q api
~~~

Với **CONTAINER_ID** đã lấy ở lệnh cuối:

~~~bash
docker inspect --format '{{.State.Status}}' CONTAINER_ID
docker inspect --format '{{.State.Health.Status}}' CONTAINER_ID
docker inspect --format '{{.State.ExitCode}}' CONTAINER_ID
docker inspect --format '{{.RestartCount}}' CONTAINER_ID
docker inspect --format '{{json .State.Health.Log}}' CONTAINER_ID
~~~

| Chỉ số | Hỗ trợ trả lời |
|---|---|
| **State.Status** | Container đang running hay exited? |
| **State.Health.Status** | Probe đang starting, healthy hay unhealthy? |
| **State.ExitCode** | Nếu PID 1 kết thúc, nó trả mã thoát nào? |
| **RestartCount** | Docker Engine đã restart container bao nhiêu lần? |
| **State.Health.Log** | Probe gần đây chạy lệnh gì, exit code và output ra sao? |

Một container đang running có thể có **State.ExitCode** còn giá trị mặc định; không dùng trường đó độc lập để phán đoán sức khỏe của tiến trình hiện tại. Khi không có healthcheck, **State.Health** có thể không tồn tại; phải kiểm tra trước khi đọc trường con.

Có thể quan sát các sự kiện Docker bằng terminal khác:

~~~bash
docker compose events
~~~

Lệnh events là nguồn dấu vết bổ sung, không thay inspect hoặc log. Cần chú ý quyền truy cập Docker Engine và không đưa dữ liệu nhạy cảm có thể xuất hiện trong log/inspect lên nơi công khai.

### 16. Bảng gỡ lỗi thực tế

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/khắc phục |
|---|---|---|
| **Up (unhealthy)** nhưng không restart | PID 1 vẫn running | Đọc Status, Health, RestartCount; kiểm tra probe và lỗi nghiệp vụ |
| **restart: always** không sửa HTTP 503 | Restart policy không phản ứng trực tiếp với health | Sửa readiness/dependency và logic retry |
| Probe fail sau startup trong thời gian ngắn | Warmup hoặc start_period quá ít | Điều chỉnh grace period và điều kiện probe theo thời gian thực tế |
| Health báo fail nhưng API vẫn trả **/** 200 | Endpoint chính và /health đo hai thứ khác nhau | Gọi đúng /health, xem health log, đối chiếu code |
| **curl: not found** trong health log | Image không có curl | Dùng binary hiện có hoặc thêm probe đúng cách |
| Process crash liên tục, RestartCount tăng | Lỗi ứng dụng, tín hiệu hoặc tài nguyên/OOM | Xem logs, State.ExitCode, OOMKilled và tài nguyên host |
| Dùng **docker compose stop** nhưng không auto restart | Docker tôn trọng manual stop | Dùng **docker compose start** khi muốn chạy lại |
| **on-failure** không restart sau exit 0 | Exit thành công không phải lỗi | Chọn policy phù hợp với lifecycle của job |
| RestartCount trở về 0 sau chỉnh YAML | Compose recreate container mới | So container ID trước/sau |
| **docker compose restart** không nhận biến mới | Restart không recreate config | Dùng **docker compose up -d api** |
| Redis stop, API unhealthy, client vẫn chạy | Health không phải controller cho cả dependency graph | Xây retry/reconnect; khôi phục Redis |
| API khỏe qua localhost nhưng container khác không gọi được | Server chỉ bind 127.0.0.1 hoặc sai network | Kiểm tra bind address, DNS, network membership |
| Đã thêm **depends_on.restart: true** nhưng không auto restart khi cache crash | Trường này phục vụ thao tác Compose tường minh | Không dùng thay runtime monitoring |
| Healthcheck khác sau cập nhật nhưng container vẫn dùng giá trị cũ | Container chưa được recreate | Dùng **up** để áp dụng thay đổi |
| No space left on device, dữ liệu volume lỗi | Vấn đề hạ tầng/data, không phải chỉ restart | Xem dung lượng, logs, volume, backup và khôi phục |

Quy trình chẩn đoán đề xuất: **Xác nhận PID 1 còn chạy → đọc health status/log → xem restart count/exit code → thử endpoint và dependency → phân loại lỗi runtime/cấu hình → chọn sửa đúng nguyên nhân**. Không thay bằng một lệnh restart lặp đi lặp lại.

### 17. Cơ chế phụ thuộc không tự restart mọi dependent

Một ví dụ:

~~~yaml
services:
  cache:
    image: redis:7-alpine
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]

  api:
    image: example/api:dev
    restart: unless-stopped
    depends_on:
      cache:
        condition: service_healthy
~~~

Khi Compose **khởi tạo API**, nó chờ cache healthy. Nếu sau đó Redis bị lỗi:

- Nếu **Redis PID 1 thoát**, restart policy của **cache** có thể làm Redis restart.
- Nếu **Redis vẫn chạy nhưng unhealthy**, policy không tự restart chỉ vì health.
- **API không tự bị Compose restart** mỗi lần cache thay health.
- API cần khả năng **reconnect**, còn hệ thống cần monitoring về việc cache có thật sự phục hồi.

Khi cần một migration job trước API, có thể dùng **service_completed_successfully** cho job một lần. Không dùng healthcheck của Redis để suy ra một schema migration đã hoàn tất. Một dependency graph đúng không đồng nghĩa có khả năng chịu lỗi runtime nếu ứng dụng không xử lý kết nối mất.

### 18. Không dùng restart để thay backup và quản lý dữ liệu

Redis trong lab gắn named volume:

~~~yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    restart: unless-stopped

volumes:
  redis_data:
~~~

Dữ liệu trong named volume thường còn qua việc thay container và restart. **Đó là persistence, không phải backup**. Restart không bảo đảm transaction không mất hoặc host/volume không hỏng. Với dữ liệu quan trọng cần bản sao độc lập và restore test.

Đừng sử dụng **docker compose down -v** chỉ để “dọn sạch” khi thấy unhealthy: cờ này có thể xóa named volume, gây mất dữ liệu. Không xóa secrets/configs/volumes như một biện pháp thử may rủi khi điều tra health. Nếu healthcheck cần xác thực, tránh đặt mật khẩu trực tiếp trong command rồi để lộ qua **docker inspect** hoặc log.

### 19. Lựa chọn giải pháp theo tình huống

| Mục tiêu | Lựa chọn cần cân nhắc | Không nên kỳ vọng |
|---|---|---|
| API dài hạn cần bật lại sau PID 1 crash | **restart: unless-stopped/always** + graceful shutdown | Mọi HTTP 503 tự làm container restart |
| Job chỉ nên retry khi process exit lỗi | **on-failure**, giới hạn retry, idempotency | Probe HTTP thất bại kích hoạt exit policy |
| Job migration hoàn tất với exit 0 | Cấu hình lifecycle job phù hợp; dependent chờ **service_completed_successfully** | **always** là lựa chọn an toàn mặc định |
| API còn sống nhưng DB tạm mất | Retry/backoff/reconnect và readiness phù hợp | Restart toàn bộ API tự sửa DB |
| Deadlock nhưng PID 1 vẫn sống | Detect qua health, alerting, controller bổ sung có kiểm soát | Service-level restart một mình nhận biết deadlock |
| Probe sai port hoặc thiếu binary | Sửa healthcheck và apply config | Tăng retries vô hạn chữa lỗi cú pháp |
| Dừng service để bảo trì | **docker compose stop** và kế hoạch start lại | Unless-stopped bỏ qua thao tác stop |
| CI integration test | Health gate lúc startup + end-to-end tests | Healthcheck thay toàn bộ kiểm thử nghiệp vụ |

Trong môi trường sản xuất, nên quan sát kết hợp **health status, restart count, exit code, OOM, logs, latency, lỗi nghiệp vụ và dependency health**. Từng chỉ số cung cấp một phần sự thật.

### 20. Bài tập và câu hỏi thực hành

**Bài 1 — Đọc trạng thái.** Container có **restart: always**, PID 1 là HTTP server vẫn chạy, **/health** trả 503 nhiều lần. Health và lifecycle sẽ như thế nào? Có tự restart không? Đáp án định hướng: **running + unhealthy** và **không restart chỉ vì health**.

**Bài 2 — Mã thoát nào quan trọng?** Phân biệt exit code 1 của healthcheck với exit code 1 của PID 1. Khi nào **restart: on-failure** có thể hoạt động? Khi nào không?

**Bài 3 — Đo RestartCount.** Chạy thí nghiệm A, ghi container ID và RestartCount sau khi API unhealthy. Thực hiện thí nghiệm B để PID 1 kết thúc. So sánh cùng container ID và giải thích nguyên nhân thay đổi counter.

**Bài 4 — Recreate hay restart?** Sửa HEALTH_MODE từ fail thành ok và dùng **docker compose up -d api**. Vì sao ID có thể đổi? Tại sao RestartCount của container mới không so trực tiếp với container cũ?

**Bài 5 — Lỗi sau startup.** Stop Redis trong thí nghiệm D. API có thể chạy nhưng health fail; nó có tự bị restart không? Khi Redis start lại, vì sao API có thể healthy mà không cần restart?

**Bài 6 — Dừng thủ công.** Dùng **docker compose stop api** với chính sách unless-stopped. Vì sao API không bật lại ngay? Thao tác nào giúp chạy lại có chủ đích?

**Bài 7 — Phê bình cách sửa lỗi.** Một đồng đội muốn healthcheck thực thi **kill -9 1** ngay khi database timeout. Hãy nêu hậu quả về false negative, mất request, crash loop và nguy cơ lan truyền sự cố; đề xuất retry/backoff, alerting, timeout thay thế.

**Bài 8 — Job hoàn tất.** Một job xuất báo cáo thành công và exit 0. Dùng **restart: always** có thể gây hậu quả gì? Lựa chọn nào hợp hơn cho one-shot job?

**Bài 9 — depends_on.restart.** Tại sao **depends_on.cache.restart: true** không có nghĩa API sẽ restart khi cache chuyển unhealthy? So sánh với **api.restart: unless-stopped**.

**Bài 10 — Sửa healthcheck.** API trả trang chủ HTTP 200 ngay cả khi Redis mất, trong khi chức năng chính cần Redis. Hãy thiết kế endpoint health phản ánh dependency phù hợp, không chứa secrets và không tạo write side effects.

### 21. Checklist tự đánh giá

- [ ] Tôi hiểu **unhealthy** không tự kích hoạt restart policy.
- [ ] Tôi phân biệt được **State.Status**, **State.Health.Status**, **RestartCount**.
- [ ] Tôi biết healthcheck là tiến trình probe khác PID 1.
- [ ] Tôi biết vai trò **test**, **interval**, **timeout**, **retries**, **start_period**.
- [ ] Tôi hiểu khác biệt giữa **restart: "no"**, **always**, **unless-stopped**, **on-failure**.
- [ ] Tôi biết **on-failure** dựa trên exit code PID 1 chứ không phải HTTP 503.
- [ ] Tôi phân biệt manual stop với process exit.
- [ ] Tôi phân biệt service restart policy, **docker compose restart** và **depends_on.restart**.
- [ ] Tôi dùng được **docker compose ps**, **logs** và **docker inspect** để kiểm chứng.
- [ ] Tôi làm được lab unhealthy không restart nhưng kill PID 1 kích hoạt restart.
- [ ] Tôi không nhầm việc **up/recreate** sau sửa environment với Engine restart.
- [ ] Tôi hiểu health gate **service_healthy** có phạm vi startup, không điều phối vòng đời liên tục.
- [ ] Tôi biết ứng dụng vẫn cần timeout, retry, backoff, reconnect và alerting.
- [ ] Tôi không biến healthcheck thành hành động kill hoặc làm health luôn trả 0 để che lỗi.
- [ ] Tôi không dùng **down -v** để sửa lỗi sức khỏe và làm mất dữ liệu Redis.

Khi không cần lab:

~~~bash
docker compose down
~~~

Lệnh này dừng và xóa container/network của project, **mặc định giữ named volume redis_data**. Không thêm **-v** nếu cần giữ dữ liệu. Nếu muốn quay lại thí nghiệm ban đầu, sửa HEALTH_MODE về **fail** và gọi **docker compose up -d --build**; nhớ rằng thao tác up/recreate **do người vận hành khởi xướng** không phải restart tự động do healthcheck.

**Kết quả mong đợi:** Bạn chứng minh được bằng health log, PID 1 state và RestartCount rằng **healthcheck thất bại chỉ làm trạng thái sức khỏe chuyển unhealthy**, còn **restart policy chỉ tham gia khi vòng đời tiến trình/container đáp ứng điều kiện của Docker Engine**. Hiểu rõ ranh giới này giúp bạn sửa nguyên nhân thật, phục hồi dependency an toàn và thiết kế stack Compose nhiều service mà không dựa vào những kỳ vọng restart sai lệch.
