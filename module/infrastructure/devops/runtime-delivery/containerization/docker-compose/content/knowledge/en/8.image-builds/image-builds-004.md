# Chọn target trong Dockerfile nhiều giai đoạn

Trong chương **Xây dựng image**, một khả năng quan trọng của Docker Compose là chọn **stage đích (target)** khi build image từ **Dockerfile nhiều giai đoạn (multi-stage build)**. Cùng một mã nguồn có thể có image dành cho phát triển, một stage chạy kiểm thử khi build và một image gọn hơn để chạy ứng dụng. Với Compose, trường `build.target` cho biết phải build đến stage nào trong Dockerfile.

Điểm cốt lõi: **`build.target` chọn kết quả của quá trình xây dựng image, còn `docker compose up` vận hành container từ image đã tạo**. Chọn sai target có thể làm container thiếu lệnh chạy, chứa công cụ phát triển không cần thiết, hoặc vô tình bỏ qua bước kiểm thử dự định. Bài này hướng dẫn phân biệt stage và target, cấu hình chính xác trong Compose, kiểm tra image được chọn và xử lý các lỗi khi chuyển giữa môi trường phát triển và kiểm thử tích hợp.

## 1. Vì sao một Dockerfile có nhiều stage?

Với Dockerfile đơn giản, các câu lệnh `FROM`, `RUN`, `COPY` và `CMD` thường xây dựng một image cuối cùng. Nhưng môi trường xây dựng có thể cần trình biên dịch, công cụ test, source code hay gói phụ thuộc mà image chạy thực tế không cần. **Multi-stage build** cho phép chia quá trình này thành các stage có tên.

~~~dockerfile
FROM python:3.12-slim AS base
# Thiết lập nền chung

FROM base AS development
# Cấu hình phục vụ phát triển

FROM base AS test
# Chạy bộ kiểm thử trong lúc build

FROM base AS production
# Cấu hình để chạy ứng dụng
~~~

Mỗi dòng `FROM ... AS <stage-name>` mở đầu một stage mới. Tên `base`, `development`, `test` và `production` là **bí danh stage**, không phải tên service trong Compose. Một stage có thể kế thừa stage trước qua `FROM base` hoặc lấy artifact từ stage khác bằng `COPY --from=...`. Docker build ra **target được chỉ định** và các stage mà target phụ thuộc; các stage không nằm trong chuỗi phụ thuộc không nhất thiết phải được build.

Không chọn target, một Dockerfile nhiều stage thông thường dùng **stage cuối cùng** làm đầu ra. Do đó, nếu Dockerfile kết thúc bằng `production`, lệnh `docker build .` cho đầu ra stage production; nếu Compose chọn `build.target: development`, image dành cho Compose là stage development dù stage đó không nằm cuối Dockerfile.

### Phân biệt các thuật ngữ

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `stage` | Một giai đoạn trong Dockerfile bắt đầu bằng `FROM` | `FROM base AS test` |
| `target` | Stage được chọn làm đầu ra khi build | `--target test` hoặc `build.target: test` |
| `build.context` | Thư mục nguồn Docker được phép truy cập để build | `./api` |
| `build.dockerfile` | Đường dẫn đến Dockerfile tương ứng context | `Dockerfile` |
| `build.args` | Giá trị cho Dockerfile `ARG`; thường điều chỉnh cách build | `PYTHON_VERSION: "3.12"` |
| `image` | Tên/tag của image được tạo hoặc dùng khi chạy container | `target-lab-api:production` |
| `service` | Định nghĩa thành phần ứng dụng trong Compose | `services.api` |
| `container` | Thực thể được tạo và chạy từ một image | `target-lab-api-1` |

Một **target không phải tên image tag**. `build.target: production` chọn stage `production`, còn `image: example-api:prod` đặt tên/tag cho image được build. Bạn có thể đặt hai giá trị khác nhau; nên có quy ước rõ để người vận hành dễ kiểm tra.

## 2. `build.target` trong Compose hoạt động ra sao?

Cú pháp tiêu biểu:

~~~yaml
services:
  api:
    image: example-api:dev
    build:
      context: ./api
      dockerfile: Dockerfile
      target: development
~~~

Khi chạy `docker compose build api`, Compose dùng thư mục `./api` làm build context, đọc `Dockerfile` trong context và yêu cầu Docker builder build đến stage `development`. Nếu thành công, image được tag là `example-api:dev`. **Lệnh `build` chỉ xây dựng image; nó không tự thay container đang chạy.**

Muốn áp dụng image và chạy service, dùng:

~~~bash
docker compose up -d --build api
~~~

Tùy chọn `--build` yêu cầu build image trước khi `up`. `up` sau đó tạo/khởi động hoặc tạo lại container liên quan nếu cấu hình hoặc image thay đổi. Nếu ứng dụng còn phụ thuộc vào các service khác, Compose cũng xử lý phụ thuộc theo mô hình.

### Chọn target bằng Docker CLI và Compose CLI

| Cách | Cú pháp | Phạm vi |
| --- | --- | --- |
| Docker CLI | `docker build --target development -t example-api:dev ./api` | Chọn stage cho **một lệnh build trực tiếp**. |
| Compose YAML | `build: { context: ./api, target: development }` | Khai báo stage cho **service** khi Compose build. |
| Compose kết hợp biến | `target: ${BUILD_TARGET:-development}` | Nội suy tên stage trước khi build service. |

Lưu ý: cờ `--target` thuộc `docker build`; với `docker compose build`, hãy khai báo `build.target` trong mô hình Compose thay vì mặc định giả định có cùng cờ CLI.

### Mô hình phụ thuộc stage

~~~mermaid
flowchart TD
    B["base: Python + thư viện + app.py"]
    B --> D["development: CMD chạy API, APP_MODE=development"]
    B --> T["test: COPY tests + RUN unittest"]
    B --> P["production: CMD chạy API, USER không đặc quyền"]
    D --> R1["Build target=development → image dev"]
    T --> R2["Build target=test → image đã chạy test lúc build"]
    P --> R3["Build target=production → image runtime"]
~~~

Trong sơ đồ, `production` chỉ kế thừa `base`, **không kế thừa `test`**. Vì vậy build target production **không tự chạy** `RUN unittest` của stage test. Đây là khác biệt quan trọng: có một stage tên `test` trong Dockerfile không đồng nghĩa mọi target được kiểm thử.

Để bảo đảm kiểm thử trước khi xuất bản, một pipeline có thể build `--target test` và chỉ tiếp tục build production khi test thành công. Cách khác là thiết kế đồ thị phụ thuộc stage sao cho target cuối thực sự phụ thuộc artifact/kiểm tra cần thiết. Với lab này, hai bước build tách biệt giúp dễ quan sát.

## 3. Lab: một Dockerfile, ba target và stack hai container

Ta dựng ứng dụng Python HTTP nhỏ (service `api`) dùng Redis (service `redis`) để đếm lượt truy cập. Phần **multi-stage** chỉ áp dụng cho image `api`; Redis dùng image có sẵn. Stack có network nội bộ, named volume giữ dữ liệu Redis và healthcheck hỗ trợ kiểm thử tích hợp.

Mục tiêu học được:

1. Build target `development` để chạy API và nhận biết môi trường.
2. Build target `test` để chạy unit test **trong giai đoạn build**.
3. Build target `production` để chạy API bằng user không đặc quyền.
4. Đổi target qua `.env`, quan sát image/ID container thay đổi trong khi dữ liệu Redis tiếp tục tồn tại.

Cần Docker Engine/Docker Desktop và Docker Compose CLI v2. Kiểm tra bằng `docker compose version`. Tạo các tệp trong thư mục mới:

~~~text
target-lab/
├── compose.yaml
├── .env
└── api/
    ├── Dockerfile
    ├── requirements.txt
    ├── app.py
    └── tests/
        └── test_app.py
~~~

### 3.1. Ứng dụng và phụ thuộc

`api/requirements.txt`:

~~~text
redis==5.2.1
~~~

`api/app.py`:

~~~python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from redis import Redis
from redis.exceptions import RedisError


def format_message(mode):
    return f"Hello from {mode}"


class Handler(BaseHTTPRequestHandler):
    def respond(self, status_code, payload):
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/health":
            self.respond(200, {"status": "ok"})
            return

        if self.path != "/":
            self.respond(404, {"error": "not_found"})
            return

        try:
            client = Redis(
                host=os.environ.get("REDIS_HOST", "redis"),
                port=6379,
                socket_connect_timeout=2,
                socket_timeout=2,
                decode_responses=True,
            )
            visits = client.incr("visits")
        except RedisError:
            self.respond(503, {"error": "redis_unavailable"})
            return

        self.respond(
            200,
            {
                "message": format_message(
                    os.environ.get("APP_MODE", "unknown")
                ),
                "visits": visits,
            },
        )


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

API có hai endpoint: `/health` trả trạng thái máy chủ HTTP, còn `/` kết nối Redis và tăng biến `visits`. Health endpoint minh họa khả năng tiến trình HTTP trả lời, **không phải healthcheck toàn diện của kết nối Redis**. Ứng dụng trả HTTP 503 nếu Redis không kết nối được. Trong production thực tế cần thêm auth, kiểm soát tải, logging và chiến lược retry phù hợp.

`api/tests/test_app.py`:

~~~python
import unittest

from app import format_message


class FormatMessageTest(unittest.TestCase):
    def test_development(self):
        self.assertEqual(
            format_message("development"),
            "Hello from development",
        )

    def test_production(self):
        self.assertEqual(
            format_message("production"),
            "Hello from production",
        )


if __name__ == "__main__":
    unittest.main()
~~~

Các unit test này không cần kết nối Redis. Chúng minh họa việc tạo target có `RUN` kiểm thử ngay trong quá trình xây dựng image. Một bộ kiểm thử tích hợp thực tế vẫn cần chạy API và Redis cùng nhau để xác nhận endpoint `/`.

### 3.2. Dockerfile nhiều stage

Nội dung `api/Dockerfile`:

~~~dockerfile
FROM python:3.12-slim AS base

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .

FROM base AS development
ENV APP_MODE=development
CMD ["python", "app.py"]

FROM base AS test
COPY tests/ ./tests/
RUN python -m unittest discover -s tests -v

FROM base AS production
ENV APP_MODE=production
USER 10001:10001
CMD ["python", "app.py"]
~~~

**Đọc Dockerfile theo từng stage:**

- **`base`**: dùng Python, đặt working directory, cài thư viện Redis và copy mã ứng dụng. Những stage `FROM base` dùng chung kết quả của các bước này, nhờ cache build.
- **`development`**: kế thừa `base`, đặt `APP_MODE=development`, và có `CMD` khởi động server. Đây là target chạy được.
- **`test`**: kế thừa `base`, copy tests và chạy `unittest` khi builder thực thi `RUN`. Nếu test thất bại, build target test thất bại. Đây là **target kiểm thử tại thời điểm build**, không được thiết kế để chạy như service HTTP lâu dài.
- **`production`**: kế thừa `base`, đặt `APP_MODE=production`, chuyển sang user ID không đặc quyền và có `CMD` chạy server. Stage này **không** mang thư mục `tests` đã copy riêng trong stage test.

Các stage hiện dùng cùng runtime Python và thư viện vì bài tập tập trung vào **chọn target**. Trong ứng dụng biên dịch, stage build thường có compiler, còn stage runtime có thể chỉ chứa binary và thư viện tối thiểu; `COPY --from=build` được dùng để mang artifact sang stage runtime. Việc đặt tên `production` tự nó không làm image nhỏ hay an toàn hơn; chất lượng image phụ thuộc nội dung Dockerfile.

**Lưu ý về cache:** đổi `app.py` làm layer `COPY app.py` và các bước phụ thuộc cần xây lại. Đổi `tests/test_app.py` tác động stage `test` nhưng không nhất thiết làm target `production` thay đổi, vì production không phụ thuộc test. Builder hiện đại như BuildKit đánh giá đồ thị phụ thuộc của target và thường bỏ qua các stage không cần.

### 3.3. Tệp Compose chọn target

Nội dung `compose.yaml`:

~~~yaml
name: target-lab

services:
  api:
    image: target-lab-api:${BUILD_TARGET:-development}
    build:
      context: ./api
      dockerfile: Dockerfile
      target: ${BUILD_TARGET:-development}
    environment:
      REDIS_HOST: redis
    ports:
      - "127.0.0.1:${API_PORT:-8000}:8000"
    depends_on:
      redis:
        condition: service_healthy
    networks:
      - backend
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  redis:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    networks:
      - backend
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

networks:
  backend: {}

volumes:
  redis_data: {}
~~~

Nội dung `.env` ban đầu:

~~~dotenv
BUILD_TARGET=development
API_PORT=8000
~~~

Ở đây `BUILD_TARGET` đồng thời nội suy vào **`build.target`** và **tag của `image`**. Mục đích là giúp quan sát rõ image nào được build và chạy: `target-lab-api:development`, `target-lab-api:production` hoặc `target-lab-api:test`. Đây là **quy ước của bài lab**, không phải quy định bắt buộc rằng tên stage phải giống tag image.

`build.context: ./api` làm Docker chỉ gửi các file cần thiết trong thư mục ứng dụng cho builder, không gửi toàn bộ thư mục lab. `dockerfile: Dockerfile` được hiểu theo build context. Nếu Dockerfile được đặt nơi khác, phải khai báo đường dẫn đúng. `redis` không có `build` nên Compose dùng image từ registry/cache; lựa chọn target của `api` không thay Dockerfile hoặc image của `redis`.

Các mục network và volume cho phép API truy cập Redis qua DNS service name `redis` mà không cần publish cổng 6379 ra host. Named volume `redis_data` giữ dữ liệu Redis ngoài vòng đời container. `depends_on.condition: service_healthy` đợi Redis healthy trong giai đoạn khởi động API. Đây không phải cơ chế liên tục sửa lỗi runtime khi Redis mất kết nối sau đó.

Sơ đồ logic:

~~~mermaid
flowchart LR
    DF["api/Dockerfile"]
    DF --> B["base"]
    B --> D["development"]
    B --> T["test"]
    B --> P["production"]
    E[".env: BUILD_TARGET"] --> C["Compose: build.target + image tag"]
    C --> D
    C --> T
    C --> P
    D --> API["Container api khi dùng dev target"]
    P --> API2["Container api khi dùng prod target"]
    API --> R["Service redis"]
    API2 --> R
    R --> V[("Named volume redis_data")]
~~~

## 4. Chọn development target và xác minh image đang chạy

Đứng trong thư mục `target-lab` và kiểm tra mô hình:

~~~bash
docker compose version
docker compose config -q
docker compose config
~~~

Trong phần `api.build.target` của `docker compose config`, mong đợi `development`. Trường `api.image` mong đợi `target-lab-api:development`. Lệnh `config` **chưa build image và chưa tạo container**. Nó giúp phát hiện sai tên biến, sai YAML hoặc sai trường Compose.

Build và chạy:

~~~bash
docker compose build api
docker compose images
docker compose up -d --wait
docker compose ps
~~~

- `docker compose build api` dùng target development để tạo image API. Nó không khởi động ứng dụng.
- `docker compose images` cho biết image của các container hiện có thuộc project; trước `up`, nếu chưa có container thì đầu ra này có thể chưa liệt kê image API vừa build. Muốn kiểm tra image local ngay, dùng `docker image ls target-lab-api`.
- `docker compose up -d --wait` tạo/khởi động API và Redis. Nếu Compose chưa hỗ trợ `--wait`, dùng `up -d` và kiểm tra `ps`/`logs`; `--wait` chỉ đợi trạng thái running/healthy theo khả năng healthcheck, chưa phải test nghiệp vụ.
- `docker compose ps` cho trạng thái các service; Redis cần healthy để điều kiện `depends_on` được thỏa trong giai đoạn khởi động API.

Mở **http://localhost:8000/** trong trình duyệt hoặc gửi HTTP GET bằng công cụ của bạn. Với Redis hoạt động, JSON gần như sau (giá trị `visits` thay đổi theo số lần truy cập):

~~~json
{
  "message": "Hello from development",
  "visits": 1
}
~~~

Thử `http://localhost:8000/health` sẽ thấy `{"status":"ok"}`. Trường `message` chứng minh ứng dụng đang đọc `APP_MODE` do **Dockerfile stage development** cấu hình; đây không phải bằng chứng duy nhất cho image provenance, nên kết hợp kiểm tra image tag và container inspect.

Quan sát:

~~~bash
docker compose ps -a
docker compose logs --tail=50 api
docker compose logs --tail=50 redis
docker compose exec api python -c "import os; print(os.getenv('APP_MODE'))"
docker image ls target-lab-api
~~~

Kết quả lệnh `exec` với API dev là `development`. Với Compose v2, container API mặc định thường có tên `target-lab-api-1` và network `target-lab_backend`; hãy dùng `docker compose ps` để xác nhận vì tên có thể thay đổi theo tên project hoặc tùy chọn chạy.

### Image ID và container ID khác nhau

**Image** là kết quả build của target, có ID và các layer riêng. **Container** là đối tượng được tạo từ image, có ID riêng. Khi đổi target và áp dụng lại bằng `up`, container API có thể bị tạo lại với image khác; ID container thường thay đổi, còn Redis và named volume có thể tiếp tục được dùng.

Bạn có thể dùng lệnh sau để quan sát image/tag cụ thể:

~~~bash
docker image inspect target-lab-api:development
docker compose ps -q api
~~~

Trong `docker image inspect`, tìm `Id`, `RepoTags`, `Config.Env` và `Config.Cmd`. Nếu muốn so với container đang chạy, lấy tên/ID từ `docker compose ps` rồi dùng `docker container inspect <container-id>`. Image tag là tên có thể gắn lại cho image khác khi rebuild; không phải bất biến như digest.

## 5. Build target test: kiểm thử diễn ra lúc nào?

Với Dockerfile ở mục 3, stage `test` kế thừa `base`, copy thư mục `tests` và chạy:

~~~dockerfile
RUN python -m unittest discover -s tests -v
~~~

Để kiểm tra stage test trực tiếp qua Docker CLI, chạy tại thư mục `target-lab`:

~~~bash
docker build --target test -t target-lab-api:test ./api
~~~

Nếu các unit test thành công, lệnh build kết thúc thành công và tạo image `target-lab-api:test`. Nếu một assertion thất bại, `RUN` trả mã lỗi và build thất bại. Mục đích của stage test là **chặn pipeline khi test lỗi**, không phải cung cấp một server HTTP cần chạy liên tục.

Muốn Compose thực hiện cùng việc chọn test stage:

1. Sửa `BUILD_TARGET=test` trong `.env`.
2. Chạy `docker compose config` và xác nhận `api.build.target: test` cùng tag `target-lab-api:test`.
3. Chạy `docker compose build api` để thực thi build test.
4. Sau khi xác nhận test PASS, **đổi `BUILD_TARGET` về `development` hoặc `production` trước khi chạy `docker compose up`**.

Stage test ở lab không khai báo `CMD` chạy server, vì nó được dùng cho bước kiểm thử build. Nếu dùng `up` trực tiếp với `BUILD_TARGET=test`, container không phục vụ HTTP như target development/production và healthcheck API sẽ không thể hoạt động như mong đợi.

### Test stage có tự chạy khi build production không?

**Không, với Dockerfile này.** `production` dùng `FROM base`, không dùng `FROM test` và không `COPY --from=test`. Vì vậy việc chạy:

~~~bash
docker build --target production -t target-lab-api:production ./api
~~~

không bảo đảm `RUN unittest` đã diễn ra. Việc đặt stage `test` trước `production` trong file không tạo phụ thuộc tự động. Docker builder như BuildKit chỉ cần xây các stage thuộc đồ thị phụ thuộc của target.

Trong CI, có thể đặt một chuỗi tuần tự:

~~~bash
docker build --target test -t target-lab-api:test ./api
docker build --target production -t target-lab-api:production ./api
~~~

Bước thứ hai chỉ được thực hiện nếu bước thứ nhất thành công theo cấu hình của pipeline. Để đảm bảo việc này khi chạy thủ công, hãy kiểm tra mã thoát của lệnh test trước khi chạy tiếp. Đây là kiểm thử **một phần logic**, còn kiểm thử tích hợp API + Redis cần chạy stack và gọi endpoint `/`.

### Nếu muốn production phụ thuộc trực tiếp vào test?

Có thể thiết kế Dockerfile khác để target production kế thừa hoặc copy artifact từ một stage đã chạy kiểm thử, qua `FROM test AS ...` hoặc `COPY --from=test`. Nhưng khi đó cần chủ động tránh mang test files, toolchain hay secret build vào image cuối. Lựa chọn phụ thuộc stage là quyết định kiến trúc Dockerfile, không phải tác dụng tự động của `build.target`.

## 6. Chuyển sang production target bằng Compose

Đổi `.env` thành:

~~~dotenv
BUILD_TARGET=production
API_PORT=8000
~~~

Xem cấu hình đã nội suy:

~~~bash
docker compose config
~~~

Kiểm tra hai trường của `api`:

~~~yaml
image: target-lab-api:production
build:
  context: ./api
  dockerfile: Dockerfile
  target: production
~~~

Đoạn trên chỉ trích phần liên quan, đầu ra thực tế của `config` có thể chuẩn hóa đường dẫn và các trường khác. Giờ áp dụng target mới:

~~~bash
docker compose up -d --build --wait
docker compose ps
docker compose exec api python -c "import os; print(os.getenv('APP_MODE'))"
docker image ls target-lab-api
~~~

Khi build target `production`, image mới mang tag `target-lab-api:production`. Vì image/cấu hình service `api` đã thay đổi, `up` có thể tạo lại container API. Redis không cần được xây lại do service này dùng `image: redis:7-alpine` và không phụ thuộc build target API. Named volume `redis_data` vẫn được gắn cho Redis.

Lệnh `exec` lúc này dự kiến in `production`. Endpoint `http://localhost:8000/` trả message `Hello from production` và số lần truy cập tiếp tục tăng, nếu Redis và volume dữ liệu cũ còn được giữ.

**Chú ý:** `docker compose build api` sau khi sửa target sẽ xây image mới nhưng **không tự thay container API đang chạy**. Muốn container sử dụng image vừa build, chạy `docker compose up -d`. Có thể kết hợp bằng `docker compose up -d --build` để tránh bỏ quên bước cập nhật.

### Dùng hai cấu hình Compose độc lập thay vì chỉnh `.env` liên tục

Trong dự án lớn, bạn có thể giữ một cấu hình chung và thêm tệp override riêng cho phát triển/kiểm thử/production. Ví dụ một override chỉ cần:

~~~yaml
services:
  api:
    build:
      target: production
    image: target-lab-api:production
~~~

Khi chạy với nhiều tệp `-f`, Compose hợp nhất các mô hình theo thứ tự chỉ định. Cần kiểm tra bằng `docker compose -f compose.yaml -f compose.prod.yaml config`. Đây là một **lựa chọn tổ chức cấu hình**, không phải yêu cầu bắt buộc; bài lab đang dùng `.env` để giữ ví dụ gọn và giúp thấy rõ nội suy target.

Nếu dùng override production như trên, cũng cần tránh để giá trị `BUILD_TARGET` trong `.env` mâu thuẫn với các trường khác. Trong thực tế nên duy trì một nguồn quyết định target rõ ràng.

## 7. Khi nào nên chọn mỗi target?

| Target | Nhu cầu | Nội dung image cần có | Điều không nên giả định |
| --- | --- | --- | --- |
| `development` | Chạy local, debug nhanh | Công cụ và cấu hình phát triển cần thiết | Không tự đạt mức tối ưu/bảo mật production. |
| `test` | Chạy unit test, kiểm tra build trong CI | Mã ứng dụng, dependency và test | Build stage test không có nghĩa image là server sẵn sàng chạy. |
| `production` | Chạy ứng dụng sau khi đã qua quy trình kiểm thử | Runtime và artifact thực sự cần | Tên stage production không tự làm image gọn, an toàn hoặc đã qua test. |

Đối với môi trường kiểm thử tích hợp, thường chạy API + Redis bằng target gần với production, sau đó gọi HTTP endpoint và xác nhận dữ liệu. Nếu chỉ build test stage, bạn mới biết bộ unit test chạy trong build thành công; chưa biết network, volume, healthcheck hay khả năng kết nối Redis tại runtime.

### Một cách tổ chức pipeline hợp lý

~~~mermaid
flowchart TD
    A["Mã nguồn + Dockerfile + Compose YAML"]
    A --> T["Build --target test"]
    T --> Q{"Unit test đạt?"}
    Q -->|Không| X["Dừng pipeline, xem log build"]
    Q -->|Có| P["Build production target"]
    P --> U["Compose up -d --build"]
    U --> H{"API + Redis healthy?"}
    H -->|Không| L["Đọc ps / logs / healthcheck"]
    H -->|Có| I["Gọi API và kiểm thử tích hợp"]
~~~

Tùy dự án, pipeline có thể bổ sung quét lỗ hổng image, pin digest, ký image, migration database và quản lý secrets. `build.target` chỉ giải quyết việc **chọn stage đầu ra**, không thay thế những bước đó.

## 8. Tùy chọn build và những điều dễ nhầm

| Thuộc tính/lệnh | Tác dụng | Nhầm lẫn cần tránh |
| --- | --- | --- |
| `build.context` | Chọn thư mục nguồn cho builder. | Không phải tên Dockerfile hay stage. |
| `build.dockerfile` | Chỉ định Dockerfile để đọc. | Không phải target. |
| `build.target` | Chọn stage đầu ra trong Dockerfile. | Không phải `command` khi container chạy. |
| `build.args` | Truyền giá trị Dockerfile `ARG` vào build. | Không tự thay đổi target nếu Dockerfile không dùng arg cho mục đích đó. |
| `image` | Đặt tên/tag cho image dùng bởi service. | Image tag không tự chứng minh stage đã được chọn đúng. |
| `docker compose build api` | Build image của service. | Không khởi động/tạo lại container đang chạy. |
| `docker compose up -d --build` | Build rồi áp dụng service đang chạy. | Không tự chạy stage test độc lập nếu target không phụ thuộc test. |
| `docker compose pull` | Tải image theo chính sách/kịch bản phù hợp. | Không thay cho build từ source local khi service dùng `build`. |
| `docker compose build --no-cache api` | Bỏ cache build để xây lại các bước. | Không phải cách chọn stage mới; target vẫn lấy từ Compose. |
| `docker compose down` | Xóa container/network do project quản lý. | Mặc định vẫn giữ named volume và image. |

### Thay `build.args` có tương đương thay `build.target`?

Không. Xét:

~~~dockerfile
ARG PYTHON_VERSION=3.12
FROM python:${PYTHON_VERSION}-slim AS base
~~~

và trong Compose:

~~~yaml
build:
  context: ./api
  args:
    PYTHON_VERSION: "3.12"
  target: production
~~~

`args.PYTHON_VERSION` thay giá trị build argument mà Dockerfile dùng để chọn base image; `target: production` chọn stage đầu ra. Cần khai báo `ARG` trước `FROM` nếu tham chiếu argument đó trong dòng `FROM` như ví dụ. Không dùng build args để chứa mật khẩu hoặc token: giá trị có thể xuất hiện trong metadata/history, logs hoặc cơ chế cache tùy cách dùng.

### Còn secrets ở thời điểm build?

Secret dùng khi **build** (ví dụ lấy dependency từ registry riêng) khác secret cấp cho container khi **runtime**. Với BuildKit, một cách phù hợp là dùng cơ chế secret mount cho câu lệnh `RUN --mount=type=secret,...` và khai báo nguồn phù hợp qua `build.secrets` trong Compose. Secret runtime thường khai báo bằng `services.<service>.secrets`. Không đưa token vào `ARG` hoặc `ENV` chỉ để builder truy cập.

Lab API + Redis ở trên không cần build secret; không cần thêm token giả vào YAML để minh họa.

### Cache và bản build có lặp lại được không?

Nếu source và dependency không đổi, builder có thể tái sử dụng layer cache, giúp build nhanh. Chạy `docker compose build --no-cache api` khi cần kiểm chứng một bản build sạch, nhưng lưu ý việc chạy lại có thể tải dependency mới nếu không pin phiên bản/digest. Để tăng khả năng tái tạo giữa máy phát triển và CI:

- Pin base image bằng tag phù hợp hoặc digest khi cần độ chính xác cao.
- Pin phiên bản thư viện và dùng lockfile/kiểm soát dependency phù hợp.
- Dùng `.dockerignore` để loại file không cần gửi vào build context, đặc biệt file chứa secrets, dữ liệu test cồng kềnh và artifact build local.
- Bảo đảm tên target được chọn có trong Dockerfile đang dùng.
- Kiểm tra kết quả build bằng test và image/container inspect, không chỉ dựa vào tên tag.

## 9. Xử lý sự cố khi build target sai

Khi gặp lỗi, trước tiên đối chiếu **target mong muốn** với **target Compose đã nội suy**, sau đó xem **image được build** và **container đang chạy**.

~~~bash
docker compose config
docker compose build api
docker compose ps -a
docker compose logs --tail=100 api
docker image ls target-lab-api
~~~

| Triệu chứng | Nguyên nhân có thể | Cách xác minh/khắc phục |
| --- | --- | --- |
| Build báo không tìm thấy target | `build.target` không khớp tên stage sau `AS` | Kiểm tra Dockerfile và `docker compose config`; dùng đúng tên stage. |
| Build đến stage sai | `BUILD_TARGET` từ shell/`.env` hoặc override file khác dự kiến | Đọc cấu hình đã nội suy; kiểm tra tên project và danh sách `-f`. |
| Build thành công nhưng API không chạy | Đã chọn `test`, stage không có CMD phù hợp | Dùng target development/production cho service runtime. |
| API vẫn in “development” sau khi chọn production | Chỉ `build` mà chưa `up`, hoặc container còn image cũ | Chạy `docker compose up -d --build`; kiểm tra `exec`/image inspect. |
| Đổi Dockerfile nhưng không thấy khác biệt | Cache build hoặc thay đổi không nằm trong đồ thị phụ thuộc target | Đọc log build; xác nhận `COPY` và stage phụ thuộc; chỉ dùng `--no-cache` khi có lý do. |
| Unit test không chạy khi build production | `production` không phụ thuộc `test` | Build target test riêng trước production hoặc tổ chức lại stage graph. |
| API healthy nhưng endpoint `/` trả 503 | API HTTP chạy, Redis không kết nối được | Kiểm tra `docker compose ps`, log Redis, network, tên host và ứng dụng. |
| Redis mất dữ liệu sau khi chạy lại | Đã dùng `down --volumes`, đổi project hoặc thay mount | Kiểm tra `docker volume ls`/`inspect`; không xóa volume có dữ liệu cần giữ. |
| Build lỗi vì không thấy `requirements.txt` hoặc `tests/` | Sai `build.context` hay `COPY` | Kiểm tra thư mục `./api`, file cần copy và `.dockerignore`. |
| Image production vẫn chứa file test | Dockerfile stage production kế thừa/copy từ stage có tests | Xem phụ thuộc `FROM`/`COPY --from` và nội dung image. |

Khi một container dùng image tag có vẻ đúng nhưng hành vi sai, xem `docker container inspect` để kiểm tra `Image`, `Config.Env` và `Config.Cmd`. Nếu Compose đang dùng project khác (do `-p`, `COMPOSE_PROJECT_NAME`, `name` hoặc thư mục làm việc), có thể bạn đang quan sát container của stack khác. Hãy xác minh trước khi xóa/tạo lại.

## 10. Vòng đời dữ liệu khi đổi target

Đổi target của image API tác động đến **container API**, không có nghĩa dữ liệu Redis phải xóa. Trong lab, named volume `redis_data` gắn vào `/data` của Redis; Redis bật AOF qua `--appendonly yes`. Khi chuyển development → production bằng `up -d --build`, Redis có thể tiếp tục chạy cùng volume, nên biến đếm `visits` thường còn nguyên và tiếp tục tăng.

Để xác minh, quan sát:

~~~bash
docker compose exec redis redis-cli GET visits
docker compose ps -a
docker volume ls --filter "label=com.docker.compose.project=target-lab"
~~~

Nếu API vẫn chạy, có thể truy cập `/` thêm vài lần, rồi đọc `visits` lại. Trong trường hợp Redis được tạo lại, dữ liệu vẫn có thể được giữ nếu tên project, volume và cấu hình mount không đổi.

Đối chiếu các lệnh:

| Lệnh | Ảnh hưởng chính | Dữ liệu Redis ở named volume |
| --- | --- | --- |
| `docker compose build api` | Xây image API | Không đụng dữ liệu volume trực tiếp. |
| `docker compose up -d --build` | Build và áp dụng các service | Thường giữ volume Redis hiện có. |
| `docker compose stop` | Dừng container | Giữ volume. |
| `docker compose down` | Xóa container và network project | **Giữ named volume theo mặc định.** |
| `docker compose down --volumes` | Xóa thêm named volume khai báo và anonymous volume liên quan | **Xóa dữ liệu chưa sao lưu.** |

Không dùng `down --volumes` để “sửa target” khi dữ liệu có giá trị. Với môi trường test cần dữ liệu sạch, hãy quy định rõ thời điểm reset và cách tạo lại fixture; với môi trường cần giữ trạng thái, sao lưu volume và dữ liệu ứng dụng theo yêu cầu.

## 11. Bài tập áp dụng và tự kiểm tra

**Bài 1 – Đọc đồ thị stage.** Từ Dockerfile lab, vẽ quan hệ `base → development`, `base → test`, `base → production`. Khi build target production, có chạy `RUN unittest` không? Vì sao? Nếu muốn đảm bảo test chạy, bạn sẽ thay đổi pipeline ra sao?

**Bài 2 – Chọn target đúng.** Giữ `BUILD_TARGET=development`, chạy `docker compose config`, `docker compose build api` và `docker compose up -d --wait`. Ghi lại tag image API, container ID, `APP_MODE` và JSON từ endpoint `/`.

**Bài 3 – Kiểm thử lúc build.** Chạy `docker build --target test -t target-lab-api:test ./api`. Sau đó tạm đổi một assertion trong file test để test thất bại, chạy lại build và quan sát mã thoát/log. Hoàn nguyên assertion. Vì sao chạy `up` trực tiếp với target test không đáp ứng mục tiêu service HTTP lâu dài?

**Bài 4 – Chuyển sang production.** Đổi `BUILD_TARGET=production` trong `.env`, chạy `docker compose up -d --build --wait`. So image tag/container ID và `APP_MODE` với development. Số đếm Redis có tiếp tục tăng không? Giải thích sự khác nhau giữa vòng đời container API và volume Redis.

**Bài 5 – Dự đoán khi chỉ build.** Với API đang chạy development, đổi target sang production và chỉ chạy `docker compose build api`. Điều gì sẽ xảy ra với container đang chạy? Lệnh nào cần thêm để áp dụng image mới?

**Bài 6 – Phân tích lỗi.** Một pipeline có Dockerfile chứa stage test nhưng build thẳng target production. Build thành công, sau đó integration test thất bại vì kết nối Redis. Chỉ ra hai giới hạn: (a) vì sao unit test ở stage test có thể chưa chạy; (b) vì sao unit test thành công cũng không thay thế phép kiểm tra mạng/dịch vụ Redis ở runtime.

**Bài 7 – Tổ chức cấu hình.** So sánh hai cách chọn target: (a) biến `BUILD_TARGET` trong `.env`; (b) tệp override Compose riêng. Nêu cách dùng `docker compose config` để tránh deploy sai target và lý do không nên dựa duy nhất vào tag image làm bằng chứng.

**Đạt yêu cầu khi bạn có thể:** nhận diện các stage `FROM ... AS ...` và đồ thị phụ thuộc của chúng; cấu hình đúng `build.context`/`dockerfile`/`target`; phân biệt target với image tag, service và container; chuyển môi trường bằng `up -d --build`; kiểm tra bằng `config`, image/container inspect và endpoint ứng dụng; giữ dữ liệu Redis khi tạo lại container API; biết lúc nào cần thực hiện stage test riêng trước production.

## Ghi nhớ

**`build.target` là cách Docker Compose chọn một stage trong Dockerfile nhiều giai đoạn để tạo image cho service.** Target quyết định các chỉ dẫn Dockerfile và stage phụ thuộc nào góp vào image, còn `image` chỉ là tên/tag để nhận diện kết quả. `docker compose build` xây image nhưng không cập nhật container đang chạy; `docker compose up -d --build` vừa xây vừa áp dụng stack. Stage `test` chỉ được thực thi khi có mặt trong đồ thị build đã chọn hoặc được build riêng. Trong ứng dụng nhiều container, việc thay target API không tự xóa network/volume hay thay đổi logic quản trị dữ liệu Redis. Cần kiểm tra cả kết quả build, trạng thái runtime, healthcheck và dữ liệu để dựng môi trường phát triển hoặc kiểm thử tích hợp có thể tái tạo.
