# Quản lý image cache cùng thông tin xác thực registry trong CI

Trong chương **Kiểm thử và CI** của module **DEVOPS_DOCKER_COMPOSE**, một pipeline thường dùng Docker Compose để tạo stack kiểm thử tích hợp gồm API, Redis hoặc database, healthcheck, network và volume. Pipeline cũng cần **build image**, có thể phải **pull image riêng tư** và, sau khi vượt qua kiểm thử, **push image lên registry**. Nếu mỗi job CI chạy trên một runner mới, build lại toàn bộ từ đầu sẽ tốn thời gian. Nếu thông tin xác thực registry được quản lý không đúng, một thao tác tối ưu cache lại trở thành nguy cơ lộ token hoặc ghi đè image của môi trường khác.

Có hai bài toán liên quan nhưng phải giải quyết riêng:

1. **Hiệu năng và tính tái tạo:** Tận dụng Docker/BuildKit cache để giảm việc build lại những layer không thay đổi, nhưng vẫn dùng image đúng commit, đúng nền tảng và đúng dependency.
2. **Bảo mật và quyền truy cập:** Cho job CI đủ quyền kéo image/cache cần thiết; chỉ cấp quyền push cho pipeline đáng tin cậy, không đưa mật khẩu/token vào Dockerfile, image, log, repository hay artifact không được bảo vệ.

Bài này giải thích cơ chế cache, cách đặt `build.cache_from`/`build.cache_to` trong Compose, lệnh `docker login --password-stdin` và việc tách quyền đọc/ghi registry. Phần thực hành xây dựng một **stack Python API + Redis + container test một lần** chạy được ở máy phát triển **không cần tài khoản registry**; sau đó thêm file override dành cho CI để dùng **remote build cache** và push image lên một registry có TLS, khi bạn có quyền truy cập phù hợp.

## 1. Vì sao CI cần quản lý image cache và registry?

Với một Dockerfile phổ biến:

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY server.py ./
CMD ["python", "server.py"]
```

Nếu chỉ sửa `server.py`, các bước tải image nền, copy dependency manifest và cài packages **có thể** được dùng lại từ BuildKit cache. Nếu `requirements.txt` đổi hoặc base image đổi, những bước liên quan phải được tính toán/build lại.

Nhưng trong CI:

- **Runner dùng lâu dài** có thể giữ cache image/layer cục bộ giữa các lần chạy.
- **Runner tạm thời/ephemeral** thường bắt đầu với Docker daemon hoặc BuildKit cache trống. Chỉ dựa vào cache local của job trước sẽ không ổn định.
- **Runner chia sẻ giữa nhiều job** có thể có cache nhanh nhưng cũng cần cách ly tenant, credentials và không xóa nhầm image/cache của job khác.
- **Private registry** yêu cầu auth để pull runtime image hoặc đọc/ghi cache do BuildKit lưu từ xa.

Giải pháp thực tế thường kết hợp **Dockerfile sắp xếp cache hợp lý** với **cache có thể tái sử dụng giữa các CI runs**, ví dụ BuildKit remote cache trên registry mà runner được phép đọc. Tuy nhiên, **cache chỉ là tối ưu hiệu năng**, không phải chứng cứ image đúng chức năng hay an toàn. Pipeline vẫn cần test, quét bảo mật và phát hành image theo commit/digest.

### Sơ đồ các luồng riêng biệt

```mermaid
flowchart LR
    SRC["Git commit + Dockerfile"] --> CI["CI runner"]
    CI --> BK["BuildKit builder"]
    R[("Registry có TLS")]
    R -->|"cache_from: đọc cache"| BK
    BK -->|"cache_to: xuất cache"| R
    BK -->|"local image: ci tag"| TEST["Compose integration test"]
    TEST -->|"pass mới cho publish"| PUSH["docker compose push"]
    PUSH -->|"runtime image: tag bất biến"| R
    R -->|"pull đúng image/tag/digest"| DEPLOY["Staging / deployment"]
    SEC["CI secret store"] -->|"token ít quyền, ngắn hạn"| CI
```

Mũi tên cache và mũi tên image **không phải cùng một thao tác**. `docker compose push` đẩy image runtime của service lên registry; cấu hình `cache_to` điều khiển việc BuildKit **xuất build cache** trong lúc build. Một tag cache chuyên dụng không được dùng như tag sản phẩm để chạy production.

## 2. Phân biệt các loại cache dễ nhầm

| Khái niệm | Nó lưu gì? | Ai sử dụng? | Lưu ý |
|---|---|---|---|
| **Docker/BuildKit build cache cục bộ** | Kết quả các bước build, layer và metadata tại builder/daemon. | `docker compose build`, BuildKit. | Có thể mất khi runner bị hủy hoặc cache bị dọn. |
| **BuildKit remote cache** | Cache record/layer được xuất sang backend như registry. | `build.cache_from`, `build.cache_to`. | Cần backend/driver hỗ trợ và quyền registry thích hợp. |
| **Runtime image** | Image đã build và gắn tag, có thể pull/chạy. | `docker compose up`, `pull`, `push`. | Image có thể pull được không đồng nghĩa có đủ cache cho mọi bước build. |
| **Registry cache tag** | Tham chiếu chuyên dùng để lưu cache build. | BuildKit cache importer/exporter. | Không deploy tag này như image sản phẩm. |
| **CI workspace/artifact cache** | File do công cụ CI lưu, ví dụ cache package manager. | CI provider/pipeline. | Không tự tương đương Docker layer cache; cần bảo vệ nội dung/khóa. |
| **Named volume** | Dữ liệu runtime của database/cache/app. | Container qua `volumes`. | Không phải build cache; `down --volumes` có thể làm mất dữ liệu. |

Ví dụ, `redis_data:/data` trong stack kiểm thử giúp Redis lưu dữ liệu khi container được tạo lại. Nó **không làm các bước `RUN pip install` build nhanh hơn**. Ngược lại, xóa BuildKit cache không tự xóa named volume Redis.

### Cache hit không có nghĩa không cần kiểm thử

BuildKit có thể hiển thị bước `CACHED` nếu đầu vào mà cơ chế cache theo dõi không thay đổi. Đây là kết quả của **khóa cache và dependency graph**, không phải bằng chứng rằng Python API vẫn đúng hoặc package không có lỗ hổng. Một pipeline có cache hit vẫn phải chạy cùng bộ kiểm thử, kiểm tra image provenance và chính sách phát hành cần thiết.

## 3. Thiết kế Dockerfile để tận dụng cache có chủ đích

Một Dockerfile tốt thường tách phần **ít đổi** và **đổi thường xuyên**:

```dockerfile
FROM python:3.12-alpine

WORKDIR /app

# Manifest được copy trước: sửa source không làm bước này tự bị invalidate.
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Source thay đổi thường xuyên hơn dependency manifest.
COPY server.py test_api.py ./

CMD ["python", "server.py"]
```

Đối với một ứng dụng Node.js, ý tưởng tương tự là copy `package.json`/lockfile, chạy `npm ci` rồi mới copy source. Với Java/Gradle, cần cấu trúc layer phù hợp với dependency cache, build output và công cụ build.

**Lưu ý về `--no-cache-dir` của pip:** Tùy chọn này tắt cache download/wheel riêng của **pip trong bước chạy đó**, **không** tương đương `docker compose build --no-cache` và không ngăn BuildKit tái sử dụng **layer của lệnh RUN** khi hợp lệ.

### Những yếu tố có thể gây cache miss

- Đổi `requirements.txt`, lockfile hoặc các file thuộc đầu vào `COPY`.
- Đổi Dockerfile, build args liên quan hoặc môi trường build ảnh hưởng cache key.
- Đổi base image digest hoặc nền tảng build.
- Đổi file source được copy vào layer trước đó.
- Thay builder/cache backend, mất cache remote hoặc lỗi quyền đọc cache.
- Thay version công cụ build hoặc thiết lập build khiến metadata/cache không tương thích.

**Không “sửa” cache miss bằng cách giữ dependency cũ mãi mãi.** Khi cần cập nhật bảo mật, phải quản lý base image/dependency có chủ đích. `docker compose build --pull` yêu cầu build cập nhật base image theo tham chiếu đang dùng khi có thể; nếu pin digest, cùng digest vẫn là cùng nội dung. `docker compose build --no-cache` buộc build lại mà không dùng cache layer cho các bước build, thường chỉ dùng để chẩn đoán hoặc khi thật sự cần, không nên đặt làm mặc định của mọi job CI.

### .dockerignore bảo vệ build context

Ví dụ file `app/.dockerignore` của lab:

```dockerignore
__pycache__/
*.pyc
.venv/
venv/
.env
.env.*
secrets/
coverage/
dist/
.git/
*.log
```

Tác dụng: hạn chế file không liên quan hoặc nhạy cảm bị đưa vào build context. Nó cũng giúp tránh vô tình invalidate cache khi file sinh/log thay đổi.

**.dockerignore không thay thế .gitignore, secret store hay review Dockerfile.** Nếu build script tự tải dữ liệu nhạy cảm, in token ra log hoặc copy token vào image, `.dockerignore` không thể tự sửa những sai lầm đó.

## 4. Lab local: API + Redis + test một lần, không cần registry

Lab này cho phép kiểm tra cấu trúc Compose và việc build lại khi source đổi **trước khi** nối với registry của công ty/CI. Toàn bộ ứng dụng dùng Python built-in HTTP server và gói `redis`; Redis chạy trong container riêng. Container test dùng cùng image với API và **kết thúc với exit code 0 hoặc khác 0** để CI có thể kết luận pass/fail.

### 4.1. Tạo cấu trúc

```text
ci-image-cache-lab/
├── compose.yaml
├── compose.ci.yaml             # Chỉ sử dụng ở mục 7 khi có registry.
└── app/
    ├── Dockerfile
    ├── .dockerignore
    ├── requirements.txt
    ├── server.py
    └── test_api.py
```

Bạn **chưa cần tạo `compose.ci.yaml` để chạy local**. File đó sẽ được cung cấp ở mục 7. Không đặt credential/token vào thư mục `app` hoặc Git repository.

File `app/requirements.txt`:

```text
redis==5.2.1
```

Đây là một bản dependency cố định làm ví dụ; với dự án thật cần quy trình khóa phụ thuộc, quản lý nguồn package và cập nhật lỗ hổng theo chính sách.

### 4.2. Viết Dockerfile

Nội dung `app/Dockerfile`:

```dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

RUN addgroup -S app && adduser -S app -G app
COPY --chown=app:app server.py test_api.py ./

USER app
EXPOSE 8000
CMD ["python", "server.py"]
```

Nội dung `app/.dockerignore`:

```dockerignore
__pycache__/
*.pyc
.venv/
.env
.env.*
secrets/
coverage/
dist/
.git/
*.log
```

Sắp xếp `COPY requirements.txt` trước `COPY server.py test_api.py` giúp cache của bước cài Redis Python client có cơ hội được dùng lại khi bạn chỉ đổi mã ứng dụng hoặc test. Nếu thay chính `requirements.txt`, bước cài dependencies cần được xét/build lại theo đầu vào mới.

### 4.3. Viết ứng dụng HTTP

Nội dung `app/server.py`:

```python
import json
import os
import signal
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from redis import Redis, RedisError


redis_client = Redis(
    host=os.environ.get("REDIS_HOST", "cache"),
    port=int(os.environ.get("REDIS_PORT", "6379")),
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2,
)


class Handler(BaseHTTPRequestHandler):
    def respond(self, code, data):
        body = json.dumps(data).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/health":
            try:
                redis_client.ping()
            except RedisError:
                self.respond(503, {"status": "cache_unavailable"})
                return
            self.respond(200, {"status": "ok"})
            return

        if path == "/counter":
            try:
                value = redis_client.incr("lab:counter")
            except RedisError:
                self.respond(503, {"error": "cache_unavailable"})
                return
            self.respond(200, {"counter": value})
            return

        self.respond(404, {"error": "not_found"})


def main():
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)

    def stop(signum, frame):
        print(f"[api] received signal {signum}", flush=True)
        # HTTPServer.shutdown cần được gọi từ thread khác với serve_forever.
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    print(f"[api] listening on 0.0.0.0:{port}", flush=True)

    try:
        server.serve_forever(poll_interval=0.2)
    finally:
        server.server_close()
        print("[api] stopped", flush=True)


if __name__ == "__main__":
    main()
```

Endpoint `/health` kiểm tra Redis từ chính API, hữu ích để tránh chạy test trước khi kết nối service-to-service hoạt động. Endpoint `/counter` tăng một counter trong Redis, dùng để chứng minh API đọc/ghi được qua Compose network.

Đây là HTTP server đơn giản cho lab, **không phải production server** có authentication, request limits, TLS hoặc xử lý lưu lượng lớn. Chỉ publish nó trên loopback của Docker host khi thực hành.

### 4.4. Viết bài integration test một lần

Nội dung `app/test_api.py`:

```python
import json
import os
import time
import urllib.error
import urllib.request


API_URL = os.environ.get("API_URL", "http://api:8000")


def read_json(path):
    with urllib.request.urlopen(API_URL + path, timeout=3) as response:
        return response.status, json.load(response)


def wait_ready():
    for attempt in range(20):
        try:
            status, payload = read_json("/health")
            if status == 200 and payload.get("status") == "ok":
                return
        except (urllib.error.URLError, TimeoutError, OSError):
            pass
        time.sleep(1)
    raise SystemExit("TEST_FAIL: API readiness timeout")


def main():
    wait_ready()
    status_1, first = read_json("/counter")
    status_2, second = read_json("/counter")

    assert status_1 == status_2 == 200
    assert isinstance(first["counter"], int)
    assert second["counter"] == first["counter"] + 1

    print("TEST_PASS: API -> Redis counter increments")


if __name__ == "__main__":
    main()
```

Nếu test gặp lỗi request/JSON/assertion, tiến trình Python sẽ thoát khác 0; nếu cả hai lần tăng counter đúng, nó in `TEST_PASS` và thoát 0. Hàm `wait_ready` thử tối đa 20 lần có thời gian đợi, tránh dựa vào một `sleep 30` cố định. Trong CI nghiêm ngặt, cần giới hạn tổng timeout cả network call và có cách thu log khi test fail.

### 4.5. Khai báo compose.yaml

Nội dung `compose.yaml`:

```yaml
name: ci-image-cache-lab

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
    image: ${API_IMAGE:-ci-cache-lab-api:dev}
    build:
      context: ./app
      dockerfile: Dockerfile
    environment:
      PORT: "8000"
      REDIS_HOST: cache
      REDIS_PORT: "6379"
    ports:
      - "127.0.0.1:${API_PORT:-8092}:8000"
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

  test:
    image: ${API_IMAGE:-ci-cache-lab-api:dev}
    profiles: ["test"]
    command: ["python", "test_api.py"]
    environment:
      API_URL: http://api:8000
    depends_on:
      api:
        condition: service_healthy
    networks:
      - app_net

networks:
  app_net:

volumes:
  redis_data:
```

Các điểm cần chú ý:

| Khai báo | Ý nghĩa |
|---|---|
| `api.image: ${API_IMAGE:-ci-cache-lab-api:dev}` | Local dùng tag `ci-cache-lab-api:dev`; trong CI có thể cung cấp image tag theo commit. |
| `api.build.context: ./app` | Dockerfile và `.dockerignore` nằm trong thư mục context `app`. |
| `test.image` bằng `api.image` | Test container dùng **chính image API đã build**, ghi đè command để chạy script test. |
| `test.profiles: ["test"]` | Không tự chạy test one-shot khi `up -d` mặc định; chỉ chọn khi cần. |
| `test.depends_on.api.condition: service_healthy` | Cho test một dấu hiệu API sẵn sàng trước khi chạy. |
| `REDIS_HOST: cache` | Container API dùng tên service trên network, không hard-code IP. |
| `redis_data:/data` | Named volume lưu Redis data qua recreate; **không phải build cache**. |
| `127.0.0.1:8092:8000` | Chỉ publish API ra loopback Docker host; Redis không publish port. |

**Bảo mật:** Redis lab không đặt password, chỉ phù hợp môi trường thực hành cô lập. Trong production/CI có dữ liệu nhạy cảm phải dùng credential, secrets, network isolation và không đẩy dữ liệu thật vào queue/cache của lab.

## 5. Chạy lab local và quan sát cache

### 5.1. Build rồi chạy các service lâu dài

Ở thư mục `ci-image-cache-lab`:

```bash
docker compose version
docker compose config --quiet
docker compose build api
docker compose up -d --no-build cache api
docker compose ps --all
```

`docker compose build api` build image và gắn tag từ `api.image`. `up -d --no-build` dùng image đã build để khởi động service thay vì tự build lại, vì thế ranh giới giữa **build** và **run/test** rõ ràng hơn khi học cache.

Kiểm tra từ Docker host:

```bash
curl http://127.0.0.1:8092/health
curl http://127.0.0.1:8092/counter
```

Nếu lần đầu Redis/API còn khởi tạo, đợi healthcheck hoàn thành rồi thử lại. Host dùng cổng 8092; container test dùng `http://api:8000` trên network.

### 5.2. Chạy test one-shot và kiểm tra exit code

```bash
docker compose --profile test run --rm test
```

Kết quả mong đợi:

```text
TEST_PASS: API -> Redis counter increments
```

Container `test` chạy xong và được xóa nhờ `--rm`; `cache` và `api` vẫn là service lâu dài. Lệnh `run` phản ánh exit code của test process; nếu test thất bại, job CI phải coi đó là thất bại và **không push image như thể đã được xác minh**.

Nếu CLI/runner có khác biệt về xử lý startup, `test_api.py` đã có vòng đợi readiness hữu hạn. Tuy nhiên, một service `api` unhealthy cần được chẩn đoán qua `ps`/`logs`, không chỉ tăng vòng retry vô hạn.

### 5.3. Chạy build lần hai, xem layer CACHED

Không sửa source hoặc Dockerfile, build lại:

```bash
docker compose build api
```

Trong output BuildKit, một số bước có thể được ghi `CACHED`. Nếu bạn sửa **chỉ `app/server.py`** rồi build lần nữa, bước `RUN pip install` có thể vẫn hit cache, còn `COPY server.py test_api.py` được thực hiện lại. Nếu sửa `app/requirements.txt`, bước cài dependencies có thể bị invalidated.

**Không cam kết mọi lần chạy đều có cache hit.** Điều đó phụ thuộc builder, image base/digest, nền tảng, phiên bản và dữ liệu cache còn hiện hữu. Lab local chỉ chứng minh cấu trúc Dockerfile có cơ hội tái sử dụng cache; nó không đo chính xác thời gian tiết kiệm trên mọi môi trường.

### 5.4. Dọn stack mà không xóa cache toàn cục

```bash
docker compose down
```

`down` xóa container/network trong phạm vi project, **giữ named volume Redis theo mặc định** và không nhằm xóa toàn bộ BuildKit cache của Docker host. Không dùng `docker builder prune -a` hoặc `docker system prune -a` vô điều kiện trên runner chia sẻ: có thể làm mất cache/image của job hoặc người khác, khiến build tiếp theo chậm hơn và gây ảnh hưởng ngoài phạm vi project.

## 6. Đăng nhập registry trong CI: token, quyền và phạm vi

Khi dùng registry riêng tư, job CI cần auth để thực hiện một hoặc nhiều hành động:

- **Pull** image runtime, image nền riêng tư hoặc remote build cache.
- **Push** image ứng dụng sau khi test pass.
- **Push cache** tới một cache ref nếu dùng BuildKit registry cache exporter.
- Có thể truy cập nhiều registry khác nhau cho base image và artifact, với các quyền khác nhau.

**Nguyên tắc:** Cấp credential **ít quyền nhất**, phạm vi repository rõ, thời hạn ngắn, chỉ cho nhánh/job được tin cậy. Một token đọc cache không nhất thiết cần quyền ghi; job từ pull request của fork **không nên được nhận token push production**.

### 6.1. Không dùng docker login -p với token trên command line

Cách nên tránh:

```bash
docker login registry.example.com -u ci-user -p my-plain-text-token
```

Token có thể xuất hiện trong shell history, process command line, log pipeline hoặc bản ghi lỗi. Trong automation, dùng **`--password-stdin`**:

```bash
printf '%s' "$REGISTRY_TOKEN" |
  docker login "$REGISTRY_HOST" \
    --username "$REGISTRY_USER" \
    --password-stdin
```

Giả định `REGISTRY_TOKEN` đã được CI secret store cấp một cách an toàn, `REGISTRY_HOST` là hostname registry thật có TLS hợp lệ và `REGISTRY_USER` là account/identity được cấp quyền thích hợp.

**Không in biến token ra terminal** để kiểm tra. Không bật `set -x` trong shell đang dùng credential; công cụ CI cần masking secret và giới hạn người đọc log. `--password-stdin` giảm rủi ro lộ token trong argument, **nhưng không làm credential biến mất khỏi Docker client config**.

### 6.2. Cô lập DOCKER_CONFIG trên runner

Docker CLI lưu hoặc tham chiếu credential trong thư mục cấu hình `DOCKER_CONFIG` (mặc định thường là `~/.docker`). Tùy cấu hình credential helper/store, dữ liệu có thể được quản lý theo cách khác nhau; khi không có helper, auth có thể được lưu ở dạng mã hóa Base64 **không phải mã hóa bảo mật** trong `config.json`.

Trên runner tạm thời có Bash, có thể tạo một thư mục cấu hình riêng cho job:

```bash
CI_DOCKER_CONFIG="$(mktemp -d)"
chmod 700 "$CI_DOCKER_CONFIG"
export DOCKER_CONFIG="$CI_DOCKER_CONFIG"

printf '%s' "$REGISTRY_TOKEN" |
  docker login "$REGISTRY_HOST" \
    --username "$REGISTRY_USER" \
    --password-stdin

# ... build / test / push ...

docker logout "$REGISTRY_HOST"
# Xóa thư mục tạm bằng bước cleanup được bảo vệ của CI.
```

Đừng gắn `DOCKER_CONFIG` chứa token lên Docker volume dùng chung hoặc upload làm CI artifact. Với **self-hosted runner**, quan trọng hơn là tách quyền giữa các job, kiểm soát credential helper, chạy trên workspace/worker thích hợp và **cleanup kể cả khi pipeline fail**.

### 6.3. Không đưa token vào Dockerfile, build arg hoặc image

Cách nguy hiểm:

```dockerfile
ARG REGISTRY_TOKEN
RUN echo "$REGISTRY_TOKEN" > /app/token.txt
```

Token có nguy cơ nằm trong layer, build history, cache hoặc image artifact. Đừng dùng `ARG`/`ENV` để cấp credential bí mật cho một lệnh `RUN` chỉ vì nó tiện.

Nếu build cần tải dependency private, dùng cơ chế **BuildKit secret mount** và cấu hình nguồn secret tương ứng cho builder/Compose, không copy token vào filesystem được commit thành layer. Ví dụ **minh họa một đoạn Dockerfile, không phải lệnh chạy độc lập**:

```dockerfile
# syntax=docker/dockerfile:1
RUN --mount=type=secret,id=private_repo_token \
    test -s /run/secrets/private_repo_token
```

Bạn vẫn phải cấu hình nguồn `private_repo_token` cho BuildKit và quyền CI trước khi chạy. Đoạn trên chỉ xác nhận secret được mount tạm trong bước build; không mô tả cách xác thực package manager cụ thể. **Không in giá trị secret bằng cat/echo ra log**, và không copy nó sang nơi được lưu trong layer.

## 7. Dùng registry remote cache qua Compose override

Bài lab local không yêu cầu registry. Khi muốn cache được **tái sử dụng qua nhiều runner tạm thời**, tạo thêm file **`compose.ci.yaml`** ở **cùng thư mục gốc** với `compose.yaml`:

```yaml
services:
  api:
    build:
      cache_from:
        - "type=registry,ref=${CACHE_REF:?CACHE_REF_is_required}"
      cache_to:
        - "type=registry,ref=${CACHE_REF:?CACHE_REF_is_required},mode=max"
```

Các trường `build.context` và `build.dockerfile` được kế thừa từ `compose.yaml` theo quy tắc merge khi gọi `-f compose.yaml -f compose.ci.yaml`. Không thay thế nguyên service `api` bằng đoạn override ngắn này; nó chỉ bổ sung cấu hình cache cho **build**.

- **`cache_from`**: BuildKit thử đọc cache có sẵn tại registry ref. Lần chạy đầu, cache ref có thể chưa tồn tại; tùy builder/registry, nó có thể tiếp tục build bình thường nhưng ghi cảnh báo.
- **`cache_to`**: Sau khi build, BuildKit xuất các record/layer cache phù hợp sang ref đó.
- **`mode=max`**: Khi exporter hỗ trợ, xuất nhiều kết quả trung gian hơn `mode=min`, thường giúp reuse rộng hơn nhưng có thể tốn thêm dung lượng/băng thông.
- **`CACHE_REF`**: Phải là một tham chiếu mà job có quyền đọc/ghi đúng mức, ví dụ `registry.example.com/team/ci-cache-api:buildcache`.

**Điều kiện môi trường:** Docker Compose CLI/BuildKit/builder driver và registry phải hỗ trợ backend `type=registry`. Một số cấu hình builder `docker` hoặc image store cũ không hỗ trợ registry cache exporter theo cách này. Trước khi tự động hóa, kiểm tra:

```bash
docker compose version
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
docker compose -f compose.yaml -f compose.ci.yaml config --quiet
```

Nếu builder báo kiểu lỗi `cache export is not supported for the docker driver`, hãy dùng Buildx builder/BuildKit backend hỗ trợ (chẳng hạn driver `docker-container` theo chính sách runner) hoặc cơ chế cache khác được CI cung cấp. **Đừng mặc định có registry là cache exporter sẽ hoạt động**; một số registry còn có hạn chế manifest/OCI media type.

### 7.1. Đặt image tag sản phẩm và cache ref khác nhau

Ví dụ biến cho một pipeline đã được cấp registry:

```bash
export REGISTRY_HOST=registry.example.com
export REGISTRY_NAMESPACE=team-example
export CI_COMMIT_SHA=replace-with-real-commit-sha

export API_IMAGE="$REGISTRY_HOST/$REGISTRY_NAMESPACE/ci-cache-api:$CI_COMMIT_SHA"
export CACHE_REF="$REGISTRY_HOST/$REGISTRY_NAMESPACE/ci-cache-api:buildcache"
```

Các giá trị `registry.example.com`, `team-example` và `replace-with-real-commit-sha` chỉ là **placeholder**. Phải thay bằng registry có TLS thật, repository được cấp quyền, commit SHA thật và credential CI đúng. Nếu không, build/push cache có thể báo auth hoặc repository not found.

**Vì sao không dùng `:latest` làm định danh phát hành duy nhất?** Tag dễ bị thay đổi; để truy xuất chính xác, nên dùng tag chứa commit SHA và/hoặc **image digest** được ghi nhận sau push. Một digest `sha256:...` xác định đúng nội dung image; trong quy trình release có thể pin digest để tránh “tag vẫn tên cũ nhưng trỏ tới image khác”.

**`CACHE_REF=:buildcache` có thể được cập nhật nhiều lần**, vì mục tiêu là lưu cache mới nhất cho nhánh/cache scope; nó không phải artifact bất biến để deploy. Để giảm cache poisoning và xung đột giữa các nhánh, cache ref ghi được thường nên giới hạn ở nhánh tin cậy hoặc chia riêng theo scope.

### 7.2. Chạy build cache qua hai file Compose

Với các biến trên và sau khi `docker login` thành công:

```bash
docker compose -f compose.yaml -f compose.ci.yaml config --quiet

docker compose -f compose.yaml -f compose.ci.yaml build --pull api
```

Ở lần build tiếp theo trên một builder phù hợp, BuildKit có thể import cache từ `CACHE_REF` và hit những bước không thay đổi. Nếu không hit cache, hãy đọc output build để biết có lỗi đọc cache, thay digest/platform, đổi context hoặc hết retention; **đừng coi thời gian build nhanh/chậm một mình là đủ để kết luận**.

Khi kiểm thử pass và pipeline đã được phép publish:

```bash
docker compose -f compose.yaml -f compose.ci.yaml push api
```

`push api` đẩy **runtime image** theo `API_IMAGE`. Việc export cache theo `cache_to` là hoạt động **trong bước build**, không phải “đẩy cache lần nữa” bằng `push`. Nếu registry cache exporter hoặc chính sách registry không hoạt động, hãy tách lỗi cache khỏi lỗi publish image.

### 7.3. Khi nào pull một image thay vì build?

Nếu có image theo commit/digest đã được CI khác build và publish, một job test/deploy sau đó có thể **pull đúng image**:

```bash
docker compose pull api
docker compose up -d --no-build api cache
```

Khi `api` có cả `build` và `image` trong YAML, cần hiểu chính sách pull/build của Compose và version CLI. `--no-build` giúp không âm thầm build lại image trong bước kiểm thử; job phải pull hoặc chuẩn bị đúng image trước. Nếu project có service `test` dùng cùng image, kiểm thử bằng đúng tag/digest đã chọn. Một pipeline nên quyết định rõ **build một lần rồi test/chạy image đó** hay **pull artifact đã được build từ pipeline tin cậy**, tránh trộn tag dễ đổi với build không kiểm soát.

## 8. Mẫu pipeline Bash: build → integration test → push, cleanup luôn chạy

Đoạn dưới là một **mẫu cho runner CI dùng Bash**, không phải lệnh cần chạy trên laptop khi chưa có tài khoản registry. Giả định hệ thống CI cung cấp sẵn:

- `CI_JOB_ID`: định danh job đã được chuẩn hóa an toàn để dùng trong project name.
- `CI_COMMIT_SHA`: commit SHA thật.
- `REGISTRY_HOST`, `REGISTRY_NAMESPACE`, `REGISTRY_USER`.
- `REGISTRY_TOKEN`: token bí mật, cấp từ secret store, **chỉ có trên job/nhánh đáng tin cậy**.
- `API_PORT`: một cổng loopback chưa bị chiếm, **riêng cho job** nếu nhiều job cùng Docker Engine.

**Không chạy job có quyền push trên pull request không tin cậy hoặc code chưa được kiểm tra quyền.** Cách cấp quyền publish nên được cấu hình ở **CI provider** (protected branch/environment, approval, read/write token scope), không dựa duy nhất vào một dòng `if` dễ bị sửa trong source của chính PR.

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${CI_JOB_ID:?CI_JOB_ID is required}"
: "${CI_COMMIT_SHA:?CI_COMMIT_SHA is required}"
: "${REGISTRY_HOST:?REGISTRY_HOST is required}"
: "${REGISTRY_NAMESPACE:?REGISTRY_NAMESPACE is required}"
: "${REGISTRY_USER:?REGISTRY_USER is required}"
: "${REGISTRY_TOKEN:?REGISTRY_TOKEN must come from CI secrets}"
: "${API_PORT:?Assign a unique free host port for this CI job}"

# CI_JOB_ID cần được CI cung cấp ở dạng an toàn, ví dụ chỉ [a-z0-9-].
PROJECT="ci-cache-${CI_JOB_ID}"
export API_IMAGE="$REGISTRY_HOST/$REGISTRY_NAMESPACE/ci-cache-api:$CI_COMMIT_SHA"
export CACHE_REF="$REGISTRY_HOST/$REGISTRY_NAMESPACE/ci-cache-api:buildcache"

# Docker auth tách khỏi cấu hình của người dùng / job khác.
CI_DOCKER_CONFIG="$(mktemp -d)"
chmod 700 "$CI_DOCKER_CONFIG"
export DOCKER_CONFIG="$CI_DOCKER_CONFIG"

compose=(docker compose -p "$PROJECT" -f compose.yaml -f compose.ci.yaml)

cleanup() {
  result=$?
  # Log ở lab không chứa secret; với sản phẩm thật phải lọc dữ liệu nhạy cảm.
  "${compose[@]}" ps --all || true
  "${compose[@]}" logs --no-color --tail=100 api cache || true
  "${compose[@]}" down || true
  docker logout "$REGISTRY_HOST" >/dev/null 2>&1 || true
  if [ -n "$CI_DOCKER_CONFIG" ] && [ -d "$CI_DOCKER_CONFIG" ]; then
    rm -rf -- "$CI_DOCKER_CONFIG"
  fi
  exit "$result"
}
trap cleanup EXIT

printf '%s' "$REGISTRY_TOKEN" |
  docker login "$REGISTRY_HOST" \
    --username "$REGISTRY_USER" \
    --password-stdin

"${compose[@]}" config --quiet
"${compose[@]}" build --pull api
"${compose[@]}" up -d --no-build cache api

# One-shot integration test: nonzero => CI fail, push không được thực hiện.
"${compose[@]}" --profile test run --rm test

# Chỉ tới bước này nếu test trả exit code 0.
"${compose[@]}" push api
echo "Published tested image: $API_IMAGE"
```

**Đọc mẫu theo các lớp:**

1. `set -euo pipefail` giúp pipeline không tiếp tục một cách lặng lẽ khi một lệnh quan trọng thất bại; `pipefail` quan trọng với lệnh `printf | docker login`.
2. `DOCKER_CONFIG` riêng hạn chế credential rơi vào `~/.docker/config.json` của user dùng chung trên self-hosted runner.
3. `trap cleanup EXIT` cố gắng dừng/xóa tài nguyên đúng project ngay cả khi login, build, test hoặc push thất bại. `result=$?` giữ lại mã lỗi của pipeline.
4. Build trước, `up --no-build` sau, test dùng **chính tag image** trong biến `API_IMAGE`; không build một image rồi kiểm thử một tag khác.
5. `docker compose --profile test run --rm test` trả exit code của tiến trình kiểm thử. `push` chỉ diễn ra nếu các bước trước thành công.
6. `CACHE_REF` là cache để tiết kiệm thời gian giữa các job; nó có thể được cập nhật trong bước build **trước khi test hoàn tất**. Nếu chính sách yêu cầu chỉ job tin cậy được ghi cache, điều đó phải được bảo vệ bởi permission của registry và CI.

**Giới hạn của mẫu:** Nó dùng một host port riêng theo job; nếu hai job cùng chọn `API_PORT`, vẫn xảy ra xung đột dù project name khác nhau. Với runner có môi trường cô lập, có thể tránh publish cổng host bằng override chuyên dụng và để test giao tiếp trong Compose network. Mẫu cũng giả định builder đã được cấu hình hỗ trợ registry cache exporter trước khi chạy; nếu không, bước build có thể lỗi. Cần đưa bước cấu hình builder vào runner bootstrap theo chính sách tổ chức, thay vì chèn một `docker buildx create` ngẫu nhiên vào mọi pipeline.

### Vì sao không push trước khi integration test?

Nếu image lỗi được push và tag bị sử dụng ngay cho deployment, test sau đó không còn ngăn được artifact sai lọt ra môi trường. Một số quy trình tổ chức có thể push **artifact tạm/quarantine** trước khi kiểm thử bằng máy khác, sau đó mới promote digest đã pass; khi đó phải có quyền và registry repository tách biệt. Nguyên tắc vẫn là **chỉ promote artifact đã được kiểm chứng sang phạm vi phát hành**.

### CI dùng một runner khác cho test

Nếu build trên runner A, test trên runner B:

- Runner A build và push image vào một **registry/repository trung gian đáng tin cậy**.
- Runner B đăng nhập **read-only** và pull **chính xác image digest** đó.
- Test thành công mới cho phép promote/tag/publish tới repository triển khai.
- Không cho runner B tự build lại từ source rồi kết luận đã test đúng artifact của runner A.

Ở mô hình này, build cache và registry image vẫn là hai luồng riêng: cache phục vụ lần build sau, còn image digest phục vụ truy xuất artifact đã test.

## 9. Quyền registry theo pha và theo mức độ tin cậy

Một pipeline CI có thể có nhiều loại job:

| Job/nguồn code | Quyền registry đề xuất | Có nên có token push? |
|---|---|---|
| Pull request từ fork/nguồn chưa tin cậy | Không có secret nhạy cảm; dùng image public hoặc cache read-only được phép. | **Không** cấp token push. |
| Job build kiểm thử từ nhánh nội bộ đáng tin cậy | Read image/cache, write cache trong scope riêng nếu được phép. | Chỉ nếu chính sách cho phép; không phải quyền production mặc định. |
| Job publish trên protected branch sau test | Read cần thiết; write vào repository artifact được kiểm soát. | **Có, với token ngắn hạn và tối thiểu quyền.** |
| Job deploy staging/production | Read chính xác digest/tag đã promote; có thể cần quyền deploy riêng. | Thường **không cần** quyền push build artifact. |
| Job duy trì cache | Read/write cache scope được chỉ định, retention và quota riêng. | Không cần quyền publish image production. |

**Rủi ro cache poisoning:** Nếu job không tin cậy có quyền ghi lên một cache ref được job phát hành tin cậy dùng làm `cache_from`, nó có thể làm nhiễu đầu vào build/cache theo cách không mong muốn. Cache nên được phân tách theo nhánh/nguồn tin cậy, giới hạn quyền ghi và kết hợp kiểm chứng build/provenance. **Không coi cache registry là nguồn tin cậy tuyệt đối chỉ vì nó nằm cùng registry với image chính thức.**

Với token có thời hạn ngắn, hãy ưu tiên token phát sinh theo job hoặc cơ chế liên kết identity từ CI (nếu registry/provider hỗ trợ) hơn là mật khẩu cá nhân sống lâu. Khi xoay token, cân nhắc phạm vi quyền read/push của cả image lẫn cache.

### Không dùng cùng tài khoản cho mọi registry

Nếu pull base image từ một registry và push sản phẩm lên registry khác, thông tin xác thực có thể khác nhau. Hãy đăng nhập **đúng hostname**, bằng credential tối thiểu cho từng nơi. Đừng chia sẻ token push production với registry chỉ cần đọc dependency hoặc image nền.

## 10. Tag, digest, platform và tính tái tạo

### Tag có thể đổi; digest mô tả nội dung

Ví dụ:

```text
registry.example.com/team/ci-cache-api:4d2e...    # tag theo commit
registry.example.com/team/ci-cache-api@sha256:...  # digest thật sau push
registry.example.com/team/ci-cache-api:buildcache  # cache ref, không deploy
```

Các chuỗi trên là ví dụ định dạng, không phải image đã tồn tại. Nếu tag được push lại, nó **có thể** trỏ đến image khác. CI nên lưu lại **digest thực tế** của artifact vừa publish, nhất là khi chuyển từ build sang test/deploy ở các runner khác nhau.

Không mặc định commit SHA tag bảo đảm image được build một lần duy nhất: người có quyền push vẫn có thể ghi đè tag đó. Registry policy như immutability, quyền push/approve và provenance hỗ trợ đảm bảo tốt hơn.

### Platform làm thay đổi cache và image tương thích

Image cho `linux/amd64` có thể khác `linux/arm64`; dependency có native binary cũng phụ thuộc architecture. Khi cache từ xa được tạo trên một nền tảng, BuildKit có thể không tái sử dụng tất cả layer cho nền tảng khác. Nếu CI phát hành multi-platform image, cần builder hỗ trợ và kiểm tra manifest/digest phù hợp.

**Không sửa lỗi cache miss do platform bằng cách cưỡng ép chạy image sai kiến trúc**. Hãy xác định target platform, builder và cách phân phối cache theo nền tảng một cách có chủ đích.

### Pin base image và dependency

`FROM python:3.12-alpine` là tag thuận tiện cho lab, nhưng nó có thể thay đổi theo thời gian. Trong production/CI nghiêm ngặt, cân nhắc pin digest của base image đã được xét duyệt, pin dependency bằng lockfile/hash phù hợp và có quy trình cập nhật theo chu kỳ. Một image chạy được từ cache cũ không đồng nghĩa nó đã nhận bản vá mới.

## 11. Kiểm tra cache hit và xử lý cache miss

Khi build chậm bất thường, phân tách nguyên nhân:

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra |
|---|---|---|
| Mỗi job runner mới đều cài lại dependencies | Chỉ có cache local; runner ephemeral không giữ trạng thái. | Có `cache_from/cache_to` từ backend dùng chung chưa; exporter/importer có thành công không? |
| `cache_from` báo access denied | Token thiếu quyền pull cache ref hoặc login sai registry host. | Kiểm tra repository, token read scope và `docker login` trên runner. |
| `cache_to` báo denied dù pull được | Token chỉ có quyền đọc, cache ref được bảo vệ hoặc registry không hỗ trợ. | Kiểm tra quyền ghi cache ref riêng, quota, registry backend. |
| Lỗi `cache export is not supported` | Builder driver/backend không hỗ trợ exporter. | `docker buildx ls`, `inspect --bootstrap`, chọn builder phù hợp. |
| Sửa một file source làm chạy lại `pip install` | `COPY . .` quá sớm, lockfile/manifest thay đổi hoặc layer trước bị invalidated. | Xem thứ tự Dockerfile, `.dockerignore` và output BuildKit. |
| `CACHED` xuất hiện nhưng test fail | Cache hit không chứng minh correctness; lỗi code/logic/test vẫn có thể tồn tại. | Xem log test, reproducer, dependency versions, image digest. |
| Cache từ nhánh khác không được dùng | Cache ref khác scope, platform khác, importer không đọc được. | Xác minh `CACHE_REF`, architecture, builder và source trust. |
| Build cache lớn dần làm registry đầy | `mode=max` xuất nhiều layer, thiếu retention/quota. | Áp dụng retention, giới hạn scope, xoay cache refs có kiểm soát. |
| Build đột ngột chậm sau dọn máy | Runner/shared builder bị prune cache. | Kiểm tra chính sách dọn cache, không prune bừa trên shared host. |
| `docker compose pull` thành công nhưng build vẫn chậm | Pull runtime image khác với import build cache. | Kiểm tra `cache_from` và BuildKit, đừng coi `pull` là đủ. |
| Cache hit nhưng image chứa package cũ | Base/tag pin lâu, dependency lock chưa cập nhật. | Quy trình cập nhật, scan và rebuild có chủ đích. |

Có thể dùng các lệnh:

```bash
docker compose version
docker buildx version
docker buildx ls
docker buildx inspect --bootstrap
docker compose -f compose.yaml -f compose.ci.yaml config --quiet
docker compose -f compose.yaml -f compose.ci.yaml build api
```

Đọc log BuildKit để tìm `CACHED`, thông báo import/export cache và lệnh build nào bị invalidate. Khi phân tích sự cố registry, **không copy output chứa token, auth header hay cấu hình Docker client** vào issue.

### Phân biệt lệnh build/pull/push/prune

| Lệnh | Mục đích chính | Không nên hiểu nhầm |
|---|---|---|
| `docker compose build api` | Build image API theo cấu hình Compose. | Không tự chạy test hoặc đảm bảo image đã được publish. |
| `docker compose build --pull api` | Yêu cầu build kiểm tra/pull bản base image phù hợp khi có thể. | Không tự cập nhật dependency đã pin hay làm image an toàn. |
| `docker compose build --no-cache api` | Build không tái sử dụng cache layer thông thường. | Không phải cách sửa mọi lỗi build; tốn thời gian. |
| `docker compose pull api` | Pull image runtime theo cấu hình/tag và auth registry. | Không giống `build.cache_from`. |
| `docker compose push api` | Push image runtime theo `image` tag. | Không có nghĩa đẩy cache của mọi bước build. |
| `docker compose down` | Tháo container/network của project. | Không phải lệnh xóa toàn bộ BuildKit cache. |
| `docker builder prune` | Dọn build cache thuộc builder. | Có thể ảnh hưởng job khác trên shared runner; cần phạm vi, policy rõ. |

## 12. Lỗi xác thực registry và cách chẩn đoán an toàn

| Lỗi | Khả năng nguyên nhân | Cách xử lý |
|---|---|---|
| `unauthorized: authentication required` | Chưa login, token hết hạn hoặc registry/repository riêng tư. | Xác nhận registry host, secret CI có được cấp, scope read/push phù hợp. |
| `denied: requested access to the resource is denied` | Token không có quyền repository/tag hoặc chính sách protected registry. | Kiểm tra quyền ở registry; không nâng tất cả token lên admin. |
| `no basic auth credentials` | Job BuildKit/Docker không nhận được credential từ client config phù hợp. | Kiểm tra `DOCKER_CONFIG` và credential helper trong **đúng process/builder context**. |
| `x509: certificate signed by unknown authority` | Runner không tin chứng chỉ TLS/CA của registry. | Cài CA được tổ chức phê duyệt hoặc sửa TLS server; không tắt xác minh TLS tùy tiện. |
| `manifest unknown` | Tag/digest/cache ref chưa tồn tại hoặc đã bị xóa. | Kiểm tra tên repository/tag, thứ tự publish và retention. |
| `rate limit exceeded` | Registry có hạn mức pull/push. | Xem policy, mirror/cache hợp lệ, credentials/giới hạn song song. |
| Cache pull thành công, push thất bại | Token chỉ có quyền đọc hoặc cache ref protected. | Phân quyền theo pha, ghi đúng scope hoặc dùng cache read-only. |
| Token xuất hiện trong log | Script in biến, bật `set -x` hoặc dùng `-p TOKEN`. | Thu hồi/rotate credential ngay, xử lý log/artifact và sửa pipeline. |
| Job từ fork không có token | CI bảo vệ secret khỏi code không tin cậy. | Đúng chủ đích; dùng build/test không cần credential push hoặc cache read-only được phép. |
| Runner self-hosted còn `config.json` sau job | Không cách ly `DOCKER_CONFIG` hoặc cleanup fail. | Dùng config riêng, helper phù hợp và teardown tin cậy, kiểm tra permission. |

**Không sửa lỗi TLS bằng `--insecure-registry` hay tắt certificate verification như biện pháp mặc định.** Nếu registry nội bộ có CA riêng, xử lý trust store đúng của Docker daemon, BuildKit builder và runner theo hướng dẫn vận hành của tổ chức.

### Các bước điều tra không làm lộ secret

1. Xem `docker compose version` và `docker buildx ls`; xác định builder/driver thực tế.
2. Xác nhận registry host/repository/tag/cache ref đã được cấu hình đúng, nhưng **không in token**.
3. Kiểm tra CI job có được phép nhận secret (nhánh protected, quyền pipeline, fork PR) không.
4. Xác nhận token có đúng quyền **read** cho pull/cache_from và **write** riêng khi push/cache_to.
5. Kiểm tra `DOCKER_CONFIG` của job và credential helper với quyền hạn phù hợp.
6. Chạy build/test có kiểm soát, xem mã thoát và log importer/exporter.
7. Khi có nghi ngờ lộ secret hoặc cache bị ghi bởi nguồn không tin cậy, **thu hồi token**, thay cache ref và điều tra image/provenance theo quy trình bảo mật.

## 13. Cân bằng tốc độ, tính tái tạo và độ tin cậy trong CI

Cache càng mạnh không phải lúc nào pipeline càng tốt. Cần nhìn cả **độ đúng, thời gian và rủi ro**:

- **Build từ cùng commit và base/dependency đã pin** để có thể tái tạo có chủ đích.
- **Remote cache** giúp runner mới tránh build lại layer không đổi, nhưng việc import/export cũng tốn băng thông và dung lượng registry.
- **Cache từ nhánh đáng tin cậy** nên có quyền ghi kiểm soát; job PR không tin cậy không được ghi đè cache dùng cho phát hành.
- **Tag theo commit và digest** phân biệt artifact đã test với image tag dễ bị thay đổi.
- **Integration tests** phải chạy với image thực sự được build/pull của commit đó, không dựa vào kết quả build từ job khác không có provenance.
- **Read-only registry token** đủ cho job chỉ pull/test; quyền publish tách biệt và ngắn hạn.
- **Runner cleanup** không xóa cache/volume của job khác trên shared Engine.
- **Secret hygiene** gồm CI secret store, credential helper, `DOCKER_CONFIG` cô lập, log masking và rotation khi lộ.
- **Observability**: đo cache hit rate, thời gian build, thời gian import/export, tỷ lệ fail và độ ổn định registry.

Một pipeline tốt có thể nhanh **và** an toàn nếu tối ưu đúng layer, xuất cache trong scope phù hợp và kiểm thử artifact đã build thay vì bỏ qua bước test vì “cache hit rồi”.

## 14. Bài thực hành và câu hỏi tự kiểm tra

**Bài 1 — Phân loại cache.** Phân biệt BuildKit local cache, BuildKit registry cache, runtime image và named volume Redis. Vì sao `docker compose down` không phải lệnh dọn toàn bộ build cache?

**Bài 2 — Dockerfile tối ưu.** Trong lab, vì sao `COPY requirements.txt` nằm trước `RUN pip install`, còn `COPY server.py test_api.py` nằm sau? Nếu chỉ sửa `server.py`, bước nào có cơ hội hit cache?

**Bài 3 — Chạy test một lần.** Build API, start Redis/API rồi `docker compose --profile test run --rm test`. Vì sao test trả exit code là bằng chứng phù hợp hơn việc chỉ thấy `up -d` thành công?

**Bài 4 — .dockerignore.** Nếu thư mục `app/.venv` hoặc `app/.env` bị đưa vào build context, những rủi ro nào xảy ra về cache, tính tương thích và bảo mật? `.dockerignore` có thay `.gitignore` được không?

**Bài 5 — Cache remote qua runner mới.** Một runner CI bị xóa sau mỗi job. Vì sao cache local không đủ? Giải thích vai trò `cache_from` và `cache_to` trong `compose.ci.yaml`.

**Bài 6 — Phân biệt quyền.** Một job chỉ pull image đã kiểm thử để deploy staging có cần token push image production không? Một job export `cache_to` cần thêm quyền gì so với chỉ import `cache_from`?

**Bài 7 — Login an toàn.** Vì sao `docker login -p TOKEN` có rủi ro? `--password-stdin` giảm những đường lộ token nào và vì sao vẫn cần kiểm soát `DOCKER_CONFIG`?

**Bài 8 — Lưu credential.** Trên self-hosted runner dùng chung, nếu `~/.docker/config.json` còn credential từ job trước, điều gì có thể xảy ra? Thiết kế config directory tạm và cleanup ra sao?

**Bài 9 — Fail không được push.** Nếu integration test trả exit code khác 0, pipeline mẫu phải làm gì với `docker compose push api`? Có trường hợp nào cần push artifact vào repository cách ly trước test không?

**Bài 10 — Tag và digest.** Một tag `:latest` bị ghi đè sau khi test. Làm cách nào để deploy đúng nội dung đã kiểm thử? Vì sao tag theo commit và registry immutability tốt hơn việc dùng lại một tag chung?

**Bài 11 — Cache poisoning.** Hai nhánh, một đáng tin cậy và một từ fork, cùng được quyền ghi `:buildcache`. Rủi ro là gì? Hãy đề xuất phạm vi cache và quyền registry theo nguồn code.

**Bài 12 — Builder không hỗ trợ exporter.** Runner báo `cache export is not supported`. Bạn sẽ kiểm tra `docker buildx ls`, Compose CLI và backend trước khi thay đổi pipeline thế nào?

**Bài 13 — Platform.** Vì sao cache xây cho `linux/amd64` không bảo đảm mọi layer được dùng lại cho `linux/arm64`? Điều gì cần thay đổi nếu phát hành multi-platform image?

**Bài 14 — Registry auth thất bại.** Phân biệt `unauthorized`, `denied`, `manifest unknown` và lỗi TLS. Vì sao không nên xử lý mọi lỗi bằng quyền admin hoặc tắt TLS?

**Bài 15 — CI song song.** Hai job có project name khác nhau nhưng cùng publish host port 8092. Vì sao vẫn có xung đột? Đề xuất cách cấp cổng riêng hoặc chạy test trong Compose network không publish host port.

**Bài 16 — Giữ dữ liệu và cleanup.** Lệnh nào dọn stack test mà giữ Redis volume theo mặc định? Nếu job cần xóa dữ liệu thử nghiệm hoàn toàn, phải xác minh project/volume nào trước khi xóa?

**Bài 17 — Chuỗi kiểm chứng hoàn chỉnh.** Hãy viết một checklist cho build với remote cache, test một lần, push theo commit, ghi nhận digest, cấp token ít quyền, log lỗi có kiểm soát và cleanup khi pipeline fail.

### Dọn lab

Sau khi kiểm thử trên máy cá nhân, tại đúng thư mục `ci-image-cache-lab`:

```bash
docker compose down
```

Lệnh này không xóa toàn bộ image/build cache và **giữ named volume `redis_data` theo mặc định**. Nếu cần loại bỏ dữ liệu Redis thử nghiệm, hãy xác nhận đúng project và có chủ đích trước khi xóa volume; không dùng `down --volumes` để xử lý lỗi registry hoặc cache.

Trong CI, luôn kết thúc bằng bước teardown đáng tin cậy, `docker logout` khi cần, dọn thư mục cấu hình Docker tạm và không để credential/image nhạy cảm lưu lại trong artifact ngoài phạm vi cho phép.

## 15. Ghi nhớ

- **Build cache khác runtime image và khác volume.** BuildKit cache giúp tái sử dụng layer; `pull`/`push` xử lý image, còn volume giữ dữ liệu runtime.
- **Runner tạm thời thường cần remote cache** nếu muốn tái sử dụng layer qua nhiều job; Compose có `build.cache_from` và `build.cache_to` khi CLI/BuildKit/registry hỗ trợ.
- **Dockerfile và .dockerignore quyết định chất lượng cache**: copy manifest trước source, không đẩy dependencies host, tệp sinh hoặc secrets vào build context.
- **Registry auth trong CI dùng token ngắn hạn, ít quyền và `docker login --password-stdin`**; cô lập `DOCKER_CONFIG`, không đưa token vào Dockerfile/ARG/log, không cấp quyền push cho job không tin cậy.
- **Test đúng image/tag của commit trước khi publish**; ưu tiên digest/immutability để deploy đúng artifact, còn cache ref có thể cập nhật theo chính sách đáng tin cậy.
- **Cache hit không chứng minh chất lượng hay an toàn**. Vẫn cần integration tests, quét image/provenance, quan sát lỗi và cleanup đúng project.
