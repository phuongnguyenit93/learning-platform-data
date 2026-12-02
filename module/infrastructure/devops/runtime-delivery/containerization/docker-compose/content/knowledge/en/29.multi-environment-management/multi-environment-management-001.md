# Tách cấu hình dùng chung với phần thay đổi theo môi trường trong Docker Compose

## Mục tiêu học tập

Một ứng dụng Compose có thể phải chạy ở **máy phát triển (dev)**, **môi trường kiểm thử tích hợp (test/CI)**, **staging** và **production**. Những môi trường ấy thường dùng cùng các thành phần nghiệp vụ — API, database/cache, network nội bộ, volume dữ liệu và healthcheck — nhưng khác cách lấy image, mở cổng, mount mã nguồn, restart policy, cấu hình vận hành hoặc credentials. Nếu sao chép nguyên file Compose thành bốn bản độc lập, một thay đổi như sửa healthcheck, nâng Redis hoặc đổi hostname dễ bị bỏ sót ở một bản; nếu cố nhồi toàn bộ điều kiện vào một file, cấu hình trở nên khó đọc và khó kiểm soát.

Trong chương **Quản lý nhiều môi trường** của module `DEVOPS_DOCKER_COMPOSE`, bài này hướng dẫn cách **đặt phần bất biến của ứng dụng vào một mô hình Compose dùng chung và tách phần khác biệt thành các file override được lựa chọn tường minh**.

Sau bài học, bạn có thể:

1. Xác định đâu là **cấu trúc chung** của stack nhiều container (service, network, dependency, volume, healthcheck) và đâu là **thay đổi theo môi trường** (build/image, port host, bind mount, restart policy, secrets, resource limits, debug mode).
2. Tổ chức `compose.yaml`, `compose.dev.yaml`, `compose.test.yaml`, `compose.staging.yaml` và `compose.prod.yaml` mà không sao chép toàn bộ service definition.
3. Hiểu cách Compose merge nhiều file theo thứ tự `-f`: mapping, scalar, danh sách, `environment`, `command`, `ports` và `volumes` không phải lúc nào cũng có cùng hành vi.
4. Dùng `--env-file` và biểu thức `${VAR:-default}`, `${VAR:?error}` để nội suy mô hình, đồng thời phân biệt chúng với `services.<name>.env_file` để truyền biến vào container.
5. Xác minh cấu hình hiệu lực bằng `docker compose config` **với đúng file, thứ tự và nguồn biến môi trường sẽ dùng khi chạy**.
6. Dựng một lab tái tạo gồm Python API, Redis, network, named volume, healthcheck và một smoke-test service chỉ kích hoạt khi cần.
7. Dùng dev override để build từ source và bind mount, test override để chạy kiểm thử, staging/prod override để pull **image đã build** thay vì mang mã nguồn và chế độ debug vào môi trường phát hành.
8. Dùng `-p` hoặc `--project-name` để cô lập project, container, network và named volume, đồng thời nhận biết các tài nguyên **không** được cô lập tự động: host port, external network/volume, Docker daemon và image tag dùng chung.
9. Quản lý khác biệt cấu hình mà không commit secrets, xóa nhầm dữ liệu hoặc dùng profile thay cho phân quyền/bảo mật.
10. Thiết kế CI và runbook đảm bảo một lần chạy dev/test/staging/prod có thể truy vết, có điều kiện kiểm tra hợp lệ và biết cách chẩn đoán chênh lệch môi trường.

> Phạm vi: Docker Compose v2 chạy Linux containers. Đây là bài về **tổ chức cấu hình theo môi trường**, không phải khẳng định Compose tự cung cấp RBAC, secret vault, zero-downtime deployment hay high availability production. Các tệp `staging`/`prod` phía dưới là mẫu triển khai cần được hoàn thiện bằng image digest, TLS, authentication, backup và policy của tổ chức trước khi dùng với dữ liệu thật.

## 1. Vấn đề của một file Compose cho tất cả môi trường

Giả sử ứng dụng có API HTTP dùng Redis để lưu counter. Bản dev muốn:

- Build image từ source tại laptop.
- Bind mount mã Python để sửa nhanh.
- Publish API lên `127.0.0.1:8080` để dùng `curl` hoặc trình duyệt.
- Giữ log dễ quan sát, không cần restart policy kiểu server lâu dài.

Bản test/CI muốn:

- Build từ đúng source commit.
- Chạy container smoke test trên network nội bộ.
- Không cần publish host port nếu test gọi `http://api:8000`.
- Có project/volume riêng cho mỗi job; test pass/fail bằng exit code.

Bản staging muốn:

- Pull image đã qua build/test từ registry.
- Có hostname/port/feature flags chỉ dành cho staging.
- Dữ liệu staging không dùng chung Redis volume với dev/test/prod.
- Quan sát readiness và logs như mô hình thật.

Bản prod muốn:

- Chạy **chính digest image được phê duyệt**, không build mã trên máy production.
- Không mount source code phát triển, không bật debugger.
- Dùng restart/resource/permission policies chặt hơn.
- Bảo vệ credentials, dữ liệu và đầu vào HTTP theo chính sách triển khai.

Nếu đặt tất cả các lựa chọn vào một file `compose.yaml` bằng các giá trị mặc định mơ hồ, rất dễ phát sinh lỗi: prod vô tình dùng source bind mount, CI đụng port 8080 của job khác, staging kéo `:latest` khác phiên bản dev, hoặc `down -v` xóa DB volume sai project.

### Mục tiêu của tách cấu hình

~~~mermaid
flowchart TB
    Base["compose.yaml<br/>Topology chung: API, Redis,<br/>network, volume, healthcheck"]
    Dev["compose.dev.yaml<br/>build, source mount, loopback port"]
    Test["compose.test.yaml<br/>build, one-shot smoke"]
    Stage["compose.staging.yaml<br/>approved image, restart, port"]
    Prod["compose.prod.yaml<br/>approved image, hardening, port"]
    Var["--env-file .env.<môi trường><br/>giá trị không nhạy cảm"]
    V1["dev hiệu lực"]
    V2["test hiệu lực"]
    V3["staging hiệu lực"]
    V4["prod hiệu lực"]
    Base --> Dev --> V1
    Base --> Test --> V2
    Base --> Stage --> V3
    Base --> Prod --> V4
    Var -.-> V1
    Var -.-> V2
    Var -.-> V3
    Var -.-> V4
~~~

**Nguyên tắc:** Giữ một **nguồn sự thật cho topology chung**; mỗi môi trường chỉ khai báo điểm khác, được ghép bằng invocation minh bạch. Không dùng một override không xác định thứ tự hoặc tự động nạp nhầm vào nhiều môi trường.

## 2. Ba loại khác biệt cần phân loại trước khi viết YAML

| Loại khác biệt | Ví dụ | Nên đặt ở đâu? | Cảnh báo |
|---|---|---|---|
| Cấu trúc chung | `api` phụ thuộc `redis`, hostname `redis`, network `backend`, healthcheck, named volume | `compose.yaml` | Không sao chép nguyên service sang mọi file. |
| Cách triển khai/vận hành | `build`, image digest, host port, bind mount, `restart`, `read_only`, `cap_drop`, test job | File override dev/test/staging/prod | Một số danh sách được merge cộng dồn; phải kiểm tra output. |
| Giá trị không nhạy cảm | `APP_ENV=dev`, `WEB_PORT=8080`, nhãn version hoặc feature flag demo | `--env-file` có kiểm soát/biến CI | Biến shell có thể ghi đè file env; phải ghi nhận nguồn. |
| Bí mật và danh tính | DB password, API token, certificate private key, registry credentials | Secret store/runtime secrets/identity của môi trường | Không commit vào env file, YAML, image hoặc CI logs. |
| Trạng thái bền vững | Redis/DB named volume, schema migration, backup | Volume/project lifecycle + quy trình riêng | Không coi đổi env là được phép reset dữ liệu. |
| Ràng buộc hạ tầng | Docker context, platform, CPU/RAM, ingress/TLS | Deployment runbook và cấu hình môi trường được phê duyệt | Không tự động được Compose cô lập hay bảo đảm. |

Một quy tắc hữu ích: **giá trị khác nhau** không nhất thiết cần một file YAML khác; có thể dùng biến nội suy. Ngược lại, **hành vi khác nhau** — như dev bind mount nhưng prod không mount, test có một service one-shot — thường thích hợp với file override riêng.

## 3. Cấu trúc thư mục lab

Bài dùng một project nhỏ, có thể tái tạo trong một thư mục:

~~~text
compose-multi-env-lab/
├── compose.yaml
├── compose.dev.yaml
├── compose.test.yaml
├── compose.staging.yaml
├── compose.prod.yaml
├── .env.dev
├── .env.test
├── .env.staging.example
├── .env.prod.example
├── .dockerignore
├── .gitignore
├── Dockerfile
├── requirements.txt
├── src/
│   └── server.py
├── tests/
│   └── smoke.py
└── ci/
    └── integration.sh
~~~

Những tệp `.env.staging.example`/`.env.prod.example` chỉ là **mẫu giá trị không nhạy cảm**. Khi chạy staging/prod thật, người triển khai phải cung cấp file env/variables đã được phê duyệt và **image reference có digest hợp lệ**. Không được copy một placeholder digest vào production.

Trong bài, tất cả file Compose nằm ở **cùng thư mục project**. Điều này giúp những đường dẫn tương đối như `./src` và `./tests` rõ ràng. Khi dùng nhiều file `-f` ở các thư mục khác nhau, quy tắc xử lý path sẽ dựa vào base/project directory theo ngữ nghĩa Compose, không nhất thiết tương ứng thư mục riêng của mỗi override; cần kiểm tra bằng `docker compose config`.

### `.gitignore` và chính sách commit file env

~~~gitignore
.env
.env.*
!.env.dev
!.env.test
!.env.*.example
artifacts/
__pycache__/
*.pyc
~~~

Ở ví dụ này, `.env.dev` và `.env.test` là fixture **không có secrets** nên có thể lưu cùng mã nguồn. Các file thật `.env.staging` và `.env.prod` bị ignore, còn file `.example` được lưu để mô tả các biến cần thiết. Với tổ chức dùng policy khác, hãy điều chỉnh danh sách allowlist và kiểm tra trước khi commit.

`.gitignore` chỉ ảnh hưởng file chưa được Git theo dõi, không bảo vệ credential đã từng commit hoặc bị in vào logs. Nếu secret thật bị lộ, phải rotate/revoke theo quy trình.

### Cấu hình nào sẽ được nạp?

| Môi trường | File dùng chung | Override duy nhất | Giá trị |
|---|---|---|---|
| dev | `compose.yaml` | `compose.dev.yaml` | `--env-file .env.dev` |
| test/CI | `compose.yaml` | `compose.test.yaml` | `--env-file .env.test` |
| staging | `compose.yaml` | `compose.staging.yaml` | `--env-file <file staging được phê duyệt>` |
| prod | `compose.yaml` | `compose.prod.yaml` | `--env-file <file prod được phê duyệt>` |

Không gộp cả `compose.dev.yaml` và `compose.prod.yaml` trong một lệnh rồi hy vọng Compose “biết” chỉ lấy môi trường đúng. **Compose merge đúng những file bạn truyền, theo thứ tự truyền.**

## 4. Mô hình chung: `compose.yaml`

Đây là phần không thay đổi giữa các môi trường trong lab:

~~~yaml
services:
  redis:
    image: redis:7.4-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    networks:
      - backend
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 5s

  api:
    image: "${APP_IMAGE:-multi-env-api:local}"
    environment:
      APP_ENV: "${APP_ENV:?Set APP_ENV via --env-file}"
      APP_MESSAGE: "${APP_MESSAGE:-hello-from-compose}"
      REDIS_HOST: redis
      REDIS_PORT: "6379"
      PYTHONDONTWRITEBYTECODE: "1"
      PYTHONUNBUFFERED: "1"
    networks:
      - backend
    depends_on:
      redis:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 5s

networks:
  backend:

volumes:
  redis_data:
~~~

### Vì sao đây là phần chung?

- `api` và `redis` là **những service giống nhau** ở mọi môi trường.
- API luôn tìm Redis qua hostname `redis` và container port `6379`, không cần biết host port.
- Healthcheck Redis thử `PING`; API thử HTTP `/healthz`, endpoint này thực sự ping Redis.
- `depends_on.condition: service_healthy` giúp API chờ Redis sẵn sàng ở startup. Nó không bảo đảm Redis không ngắt kết nối trong runtime.
- Redis dùng named volume `redis_data` để tồn tại qua recreate; việc test/dev/prod có **dữ liệu khác nhau** sẽ do project name/volume policy kiểm soát.
- Không service nào trong file chung có `ports`; các override môi trường quyết định có publish cổng ra host hay không.
- `api.image` là tham chiếu image. Dev/test sẽ bổ sung `build` để tạo image local; staging/prod sẽ sử dụng image đã được publish. Không để `build` trong file chung, để production không vô tình build tại host đích.
- `APP_ENV` **bắt buộc**; nếu không có giá trị nội suy, `config` fail sớm thay vì im lặng chạy nhầm “development”.
- `APP_MESSAGE` là dữ liệu demo không nhạy cảm; nó có default để có thể thử nội suy. Secret thực không được đặt dưới dạng default trong YAML.

**Một file chung không nhất thiết phải chạy độc lập.** Trong bài, `compose.yaml` cố ý chưa biết `APP_ENV` và có thể chỉ trỏ tới image local chưa được build; lệnh chuẩn luôn đi kèm đúng override và env file.

## 5. Mã ứng dụng dùng chung để chứng minh môi trường thực sự thay đổi

### 5.1. `requirements.txt`

~~~text
redis==5.2.1
~~~

Pin dependency trực tiếp giúp ví dụ ổn định tương đối. Với phát hành cần tái hiện chặt hơn, còn phải khóa dependency bắc cầu, image base digest, platform và quy trình build/test.

### 5.2. `Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY src/ /app/

EXPOSE 8000
CMD ["python", "-u", "/app/server.py"]
~~~

**Dockerfile không chứa môi trường dev/test/prod**. Image chứa code; giá trị `APP_ENV`/`APP_MESSAGE` sẽ được truyền vào lúc tạo container. Cùng một image artifact đã được kiểm thử có thể được promote sang staging/prod bằng cách đổi runtime config — nếu artifact thật sự được pin và hành vi khác biệt được kiểm thử đúng phạm vi.

### 5.3. `.dockerignore`

~~~dockerignore
.git/
.env
.env.*
compose*.yaml
tests/
ci/
__pycache__/
**/__pycache__/
*.pyc
~~~

Mục đích: build context không mang các file env, test artifacts hoặc dữ liệu không cần thiết vào image. Đây không phải giải pháp thu hồi secret đã từng được đưa vào image layer; cần kiểm soát build context, code review và quy trình secret riêng.

### 5.4. `src/server.py`

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
import json
import os

from redis import Redis
from redis.exceptions import RedisError

APP_ENV = os.environ["APP_ENV"]
APP_MESSAGE = os.getenv("APP_MESSAGE", "hello-from-compose")

client = Redis(
    host=os.getenv("REDIS_HOST", "redis"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2,
)


class Handler(BaseHTTPRequestHandler):
    def respond(self, code, value):
        body = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        try:
            if path == "/healthz":
                client.ping()
                self.respond(200, {"status": "ready"})
            elif path == "/info":
                self.respond(200, {
                    "environment": APP_ENV,
                    "message": APP_MESSAGE,
                })
            elif path == "/counter":
                value = int(client.get("counter") or 0)
                self.respond(200, {"counter": value})
            else:
                self.respond(404, {"error": "not found"})
        except RedisError as exc:
            print("Redis error:", type(exc).__name__, flush=True)
            self.respond(503, {"error": "redis unavailable"})

    def do_POST(self):
        if urlsplit(self.path).path != "/counter":
            self.respond(404, {"error": "not found"})
            return
        try:
            value = int(client.incr("counter"))
            self.respond(200, {"counter": value})
        except RedisError as exc:
            print("Redis error:", type(exc).__name__, flush=True)
            self.respond(503, {"error": "redis unavailable"})

    def log_message(self, fmt, *args):
        # Không log header chứa credential hoặc payload nhạy cảm.
        print("api:", fmt % args, flush=True)


if __name__ == "__main__":
    print("API listening on 0.0.0.0:8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

### Những gì API minh họa

| Endpoint | Đầu ra | Vì sao hữu ích khi tách môi trường? |
|---|---|---|
| `GET /healthz` | `{"status":"ready"}` nếu Redis `PING` thành công | Cùng một healthcheck ở mọi môi trường. |
| `GET /info` | `environment` và `message` | Chứng minh env file/runtime config được áp dụng. |
| `GET /counter` | Giá trị trong Redis | So sánh trạng thái volume theo project. |
| `POST /counter` | Tăng counter và trả giá trị mới | Kiểm tra đường ghi dữ liệu bền vững. |

Lab không có authentication cho HTTP API và Redis. **Chỉ dùng trên máy phát triển, runner CI cô lập hoặc môi trường lab không có dữ liệu nhạy cảm**. Mẫu staging/prod về sau vẫn cần auth/TLS, Redis ACL/secret và kiểm soát ingress theo yêu cầu hệ thống thật; việc tách file không tự tạo bảo mật.

## 6. Override cho dev: `compose.dev.yaml`

Ở dev, API được build từ source và mount thư mục mã Python để thay đổi trên host.

~~~yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
    volumes:
      - type: bind
        source: ./src
        target: /app
        read_only: true
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:8000"
~~~

Đây là một file **ngắn** vì Compose lấy sẵn `environment`, `networks`, `depends_on`, `healthcheck` và cấu trúc service từ `compose.yaml`.

Điểm cần đọc kỹ:

- `build` chỉ tồn tại ở dev/test; image local build có tag theo `APP_IMAGE` của môi trường đó.
- Bind mount `./src:/app:ro` giúp file source trên host xuất hiện ở container. Bởi code sử dụng HTTP server thuần không có auto-reloader, **sửa file chưa có hiệu lực trong process cũ**; phải restart API hoặc dùng một dev override khác bật reloader phù hợp.
- Port host `127.0.0.1:8080` chỉ publish trên loopback; Redis vẫn không được publish.
- Không áp dụng mount source dev vào staging/prod. Một image production được test chỉ có ý nghĩa nếu chạy đúng mã đã đóng gói trong image, không bị bind mount đè lên.
- `volumes` ở service API dùng để mount **mã nguồn**; `redis_data` ở top-level là **dữ liệu**. Hai mục đích và vòng đời khác nhau.

### File `.env.dev`

~~~dotenv
APP_ENV=dev
APP_MESSAGE=hello-dev
APP_IMAGE=multi-env-api:dev-local
WEB_PORT=8080
~~~

Trong bài, file này chỉ chứa dữ liệu demo không nhạy cảm. Với thông tin nhạy cảm, dùng secret store hoặc runtime secret thay vì đưa mật khẩu vào `.env.dev` rồi commit.

### Khởi động dev

~~~bash
docker compose \
  -p menv-dev \
  --env-file .env.dev \
  -f compose.yaml \
  -f compose.dev.yaml \
  config -q

docker compose \
  -p menv-dev \
  --env-file .env.dev \
  -f compose.yaml \
  -f compose.dev.yaml \
  up -d --build

docker compose \
  -p menv-dev \
  --env-file .env.dev \
  -f compose.yaml \
  -f compose.dev.yaml \
  ps -a
~~~

Sau khi API và Redis hoạt động:

~~~bash
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/info
curl -i http://127.0.0.1:8080/counter
curl -i -X POST http://127.0.0.1:8080/counter
~~~

`/info` phải có `environment=dev` và `message=hello-dev`. Nếu giá trị khác, chưa thể kết luận Docker “bị cache”: phải kiểm tra env file nào đã được đọc, biến shell nào ghi đè, image/container nào thực sự đang chạy và đã recreate sau khi đổi env hay chưa.

### Sửa mã và áp dụng thay đổi

Với ví dụ không có reloader:

~~~bash
# Sau khi sửa src/server.py:
docker compose -p menv-dev --env-file .env.dev \
  -f compose.yaml -f compose.dev.yaml \
  restart api
~~~

`restart api` khởi động lại process để import lại source từ bind mount; **nó không áp dụng environment hoặc cấu hình Compose đã thay đổi**. Nếu bạn sửa `APP_MESSAGE` trong env file hoặc sửa image/ports/mounts, hãy dùng `up -d` để Compose đối chiếu và recreate container khi cần, hoặc `up -d --force-recreate api` theo mục đích đã xác minh.

Việc dùng auto-reload/Compose Watch có thể là một tối ưu dev khác; không nên trộn bind mount với Watch sync vào cùng đường dẫn trong một benchmark mà không hiểu hành vi.

## 7. Override cho test/CI: `compose.test.yaml`

Khác với dev, test không cần host port hoặc bind mount source để lén dùng mã trên host. API sẽ chạy từ **image được build ở thời điểm CI**, còn container `smoke` thực thi assertions qua network nội bộ.

~~~yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile

  smoke:
    image: python:3.12-alpine
    profiles: ["tests"]
    volumes:
      - ./tests:/tests:ro
    networks:
      - backend
    depends_on:
      api:
        condition: service_healthy
    command: ["python", "-u", "/tests/smoke.py"]
~~~

Không có `ports` trong `compose.yaml` hoặc override test. `smoke` gọi `http://api:8000` bằng Docker DNS nội bộ nên **CI không cần bind port host**.

### File `.env.test`

~~~dotenv
APP_ENV=test
APP_MESSAGE=hello-test
APP_IMAGE=multi-env-api:test-local
~~~

Image dev và test có tag khác nhau để giảm rủi ro job test vô tình đổi tag local của dev. Tuy vậy, Docker images vẫn là tài nguyên của daemon, không tự được `-p` cô lập; trên runner chia sẻ hoặc chạy parallel, dùng tag/build ID riêng nếu cần.

### File `tests/smoke.py`

~~~python
import json
from urllib.request import Request, urlopen

BASE = "http://api:8000"


def request_json(path, method="GET"):
    request = Request(
        BASE + path,
        data=b"" if method == "POST" else None,
        method=method,
    )
    with urlopen(request, timeout=5) as response:
        assert response.status == 200
        return json.load(response)


def main():
    health = request_json("/healthz")
    assert health["status"] == "ready", health

    info = request_json("/info")
    assert info["environment"] == "test", info
    assert info["message"] == "hello-test", info

    before = request_json("/counter")["counter"]
    after = request_json("/counter", method="POST")["counter"]
    assert after == before + 1, (before, after)

    print("smoke passed", flush=True)


if __name__ == "__main__":
    main()
~~~

Test kiểm tra cả **environment đúng** lẫn **nghiệp vụ đọc/ghi Redis**. Nó không giả định counter ban đầu bằng 0, vì volume có thể tồn tại qua lần chạy trước. Với CI chạy đồng thời, mỗi job vẫn phải tách project/data để không có tác nhân khác tăng cùng counter.

### Chạy test với project riêng

~~~bash
docker compose \
  -p menv-test-local \
  --env-file .env.test \
  -f compose.yaml \
  -f compose.test.yaml \
  config -q

docker compose \
  -p menv-test-local \
  --env-file .env.test \
  -f compose.yaml \
  -f compose.test.yaml \
  up -d --build api

docker compose \
  -p menv-test-local \
  --env-file .env.test \
  -f compose.yaml \
  -f compose.test.yaml \
  --profile tests run --rm -T smoke
~~~

Kỳ vọng khi đúng:

~~~text
smoke passed
~~~

`docker compose up -d --build api` tự xử lý dependency `redis` theo ngữ nghĩa Compose, chờ Redis healthy trước khi start API. `smoke` chờ API healthy, nhưng **assertions** của script mới là điều xác nhận test pass.

Với test runner một lần, mã thoát của `docker compose run --rm -T smoke` là tín hiệu PASS/FAIL cho shell CI; đừng chỉ kiểm tra `docker compose ps` thấy API healthy rồi bỏ qua kết quả test.

### Dọn test sau khi ghi nhận kết quả

~~~bash
docker compose -p menv-test-local --env-file .env.test \
  -f compose.yaml -f compose.test.yaml \
  --profile tests down
~~~

Mặc định `down` không xóa named volume `redis_data`. Nếu đây là project test **chắc chắn disposable và cô lập**, một runbook có thể dùng `down -v` để thu hồi data volume do job sở hữu. Không sao chép `down -v` sang staging/prod hoặc daemon chung khi chưa xác minh quyền sở hữu dữ liệu.

## 8. Staging: `compose.staging.yaml` phải dùng image đã phát hành

Ở staging, mục tiêu không phải sửa mã nhanh, mà là **kiểm tra một image artifact đã build và các cấu hình runtime gần với môi trường đích**.

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?Set APP_IMAGE to an approved immutable image reference}"
    ports:
      - "127.0.0.1:${WEB_PORT:?Set WEB_PORT for staging}:8000"
    restart: unless-stopped

  redis:
    restart: unless-stopped
~~~

Override **không** có `build`. Người triển khai phải cung cấp `APP_IMAGE` trỏ tới image đã có trên registry, nên Compose sẽ pull/run image tương ứng khi được yêu cầu. Đây là điểm khác dev/test build từ source.

### Mẫu `.env.staging.example`

~~~dotenv
APP_ENV=staging
APP_MESSAGE=hello-staging
WEB_PORT=8081
APP_IMAGE=registry.example.com/team/multi-env-api@sha256:<verified-digest>
~~~

Đây là **file mẫu có placeholder**; reference `<verified-digest>` không chạy được nếu chưa thay bằng digest thật từ nguồn đáng tin. Đừng dùng một tag thay đổi như `latest` để so sánh chính xác staging với prod.

Trong môi trường staging được cấp phép và đã cung cấp file env thật:

~~~bash
docker compose \
  -p menv-staging \
  --env-file .env.staging \
  -f compose.yaml \
  -f compose.staging.yaml \
  config -q

docker compose \
  -p menv-staging \
  --env-file .env.staging \
  -f compose.yaml \
  -f compose.staging.yaml \
  pull

docker compose \
  -p menv-staging \
  --env-file .env.staging \
  -f compose.yaml \
  -f compose.staging.yaml \
  up -d --no-build
~~~

Các lệnh chỉ áp dụng **nếu** file `.env.staging` đã có giá trị thật và Docker context/registry permission phù hợp. Không chạy các lệnh này trên daemon production khi chưa có change approval.

Nếu cần kiểm tra từ đúng host chạy staging, mapping loopback ví dụ trên có thể dùng `http://127.0.0.1:8081/info`. Khi có remote context, loopback port được publish ở **host của daemon**, không nhất thiết ở laptop đang chạy Docker CLI; không tự giả định `curl localhost` trên máy cá nhân sẽ truy cập được remote daemon.

## 9. Production: `compose.prod.yaml` chỉ là baseline cần hardening thêm

Một sản phẩm thật cần cả auth, TLS, backup, log/metrics, access control và quy trình triển khai. Bài chỉ minh họa **khác biệt Compose** giữa prod và dev/test:

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?Set APP_IMAGE to an approved immutable image reference}"
    ports:
      - "127.0.0.1:${WEB_PORT:?Set WEB_PORT for production}:8000"
    restart: unless-stopped
    user: "65534:65534"
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true

  redis:
    restart: unless-stopped
~~~

Các mục đích:

- **Không build** image trên server production: source artifact đã đi qua pipeline build/test, được pin digest.
- **Không bind mount `./src`**: code chạy đúng nội dung đã đóng gói trong image.
- `user`/`read_only`/`tmpfs`/`cap_drop`/`no-new-privileges` giảm một số quyền của process API, không thay việc phân quyền Docker daemon.
- `restart: unless-stopped` là chính sách khởi động lại process/container; không tự sửa lỗi dependency, data corruption hoặc bảo đảm ứng dụng không gián đoạn.
- Loopback mapping giả định có reverse proxy/ingress đáng tin ở **cùng host** hoặc một giải pháp kết nối nội bộ được phê duyệt. Tự publish loopback không cung cấp HTTPS/auth cho client Internet.
- Redis trong lab vẫn là Redis không có authentication ứng dụng và volume demo, **không phải cấu hình database production an toàn**. Phải thiết kế Redis ACL/password, backup/restore, TLS/network isolation, resource policy và monitoring trước khi vận hành dữ liệu thật.

### Mẫu `.env.prod.example`

~~~dotenv
APP_ENV=prod
APP_MESSAGE=hello-prod
WEB_PORT=8082
APP_IMAGE=registry.example.com/team/multi-env-api@sha256:<verified-digest>
~~~

Hai file staging/prod có thể trỏ **cùng digest image đã được phê duyệt** khi promote artifact. Lợi ích: mã và dependency của API giữ nguyên; sự khác biệt nằm ở runtime config, data và hạ tầng đã khai báo. Đó là **một điều kiện mạnh cho reproducibility**, nhưng không đảm bảo hành vi giống nhau khi Redis state, CPU/architecture, feature flags hay network khác.

### Trước khi deploy

~~~bash
docker context show
docker compose -p menv-prod --env-file .env.prod \
  -f compose.yaml -f compose.prod.yaml config -q

docker compose -p menv-prod --env-file .env.prod \
  -f compose.yaml -f compose.prod.yaml config
~~~

Đây là **mẫu kiểm tra**; lệnh `config` đầy đủ có thể in giá trị environment đã nội suy, nên không dump lên CI logs công khai nếu chứa dữ liệu nhạy cảm. Sau khi xác minh image digest, context và quyền triển khai mới chạy `pull`/`up` theo quy trình của tổ chức.

Không dùng `down -v` trong luồng deploy production: nó có thể xóa named volume Redis cùng dữ liệu. Đổi file `compose.prod.yaml` hoặc biến `APP_ENV` **không** thay cho migration, backup và rollback plan.

## 10. Lệnh chuẩn luôn chỉ rõ ba thứ: project, biến và bộ file

Để tránh sai ngữ nghĩa, mỗi thao tác nên biết chính xác:

1. **Project name:** `-p menv-dev`, `menv-test-local`, `menv-staging` hoặc `menv-prod`.
2. **Nguồn nội suy:** `--env-file .env.dev`, `.env.test` hoặc nguồn env của staging/prod.
3. **File Compose và thứ tự:** `-f compose.yaml -f compose.<môi trường>.yaml`.

Ví dụ một lệnh đầy đủ:

~~~bash
docker compose \
  -p menv-dev \
  --env-file .env.dev \
  -f compose.yaml \
  -f compose.dev.yaml \
  config
~~~

Để xem danh sách service, image hoặc volume trong mô hình hiệu lực (tùy phiên bản Compose hỗ trợ các option):

~~~bash
docker compose -p menv-dev --env-file .env.dev \
  -f compose.yaml -f compose.dev.yaml \
  config --services

docker compose -p menv-dev --env-file .env.dev \
  -f compose.yaml -f compose.dev.yaml \
  config --volumes
~~~

**Không trộn** lệnh `up` dùng dev override và lệnh `down` thiếu `-p` hoặc dùng một bộ file khác mà chưa xác định resource scope; bạn có thể đang nhìn hoặc dọn **project khác**.

### Tên `compose.override.yaml` có hành vi nạp mặc định cần lưu ý

Với cách gọi Compose mặc định mà không chỉ rõ `-f`, Compose có thể tự tìm `compose.yaml` kèm `compose.override.yaml` (hoặc tên tương đương được hỗ trợ) theo quy ước. Vì thế **không nên đặt nội dung dev/debug vào `compose.override.yaml` rồi giả định production sẽ chỉ đọc base**, nếu các lệnh deploy có thể bỏ quên `-f`.

Trong lab, ta chọn các tên riêng `compose.dev.yaml`, `compose.test.yaml`, `compose.staging.yaml` và `compose.prod.yaml`, rồi truyền `-f` tường minh. Biến đặc biệt như `COMPOSE_FILE` cũng có thể thay bộ file được chọn nếu cấu hình/CLI của người chạy không được kiểm soát. Khi cần xác định thực tế Compose đang nạp gì, đừng đoán từ tên thư mục: xem invocation và output `docker compose config` trên cùng context.

## 11. Cách Compose merge nhiều file

Compose áp dụng các file theo thứ tự: **file sau điều chỉnh hoặc bổ sung mô hình từ file trước**. Nhưng “file sau thắng” chỉ là mô tả gần đúng: tùy **kiểu field**, giá trị có thể được thay thế, merge theo key hoặc hợp nhất danh sách.

### 11.1. Mapping: merge theo key

`compose.yaml`:

~~~yaml
services:
  api:
    environment:
      APP_ENV: "${APP_ENV}"
      REDIS_HOST: redis
      LOG_FORMAT: json
~~~

`compose.dev.yaml`:

~~~yaml
services:
  api:
    environment:
      LOG_FORMAT: pretty
      DEBUG_HINT: "true"
~~~

Cấu hình hiệu lực (minh họa, khi `APP_ENV=dev`):

~~~yaml
environment:
  APP_ENV: dev
  REDIS_HOST: redis
  LOG_FORMAT: pretty
  DEBUG_HINT: "true"
~~~

`LOG_FORMAT` bị thay bởi key cùng tên trong file dev, nhưng `REDIS_HOST` từ file chung **không biến mất**. Đừng sao chép nguyên block environment chỉ để đổi một giá trị.

### 11.2. Scalar: file sau có thể thay giá trị

`image`, `restart`, `user`, `read_only` hoặc các field scalar tương tự có thể được override. Ví dụ:

~~~yaml
# compose.yaml
services:
  api:
    image: multi-env-api:local
~~~

~~~yaml
# compose.prod.yaml
services:
  api:
    image: registry.example.com/team/api:approved
~~~

Sau merge, `api.image` có giá trị từ prod override. Trong lab thật, ta còn dùng biến `APP_IMAGE` với check bắt buộc/digest.

### 11.3. `command` và `entrypoint` là những trường có ngữ nghĩa thay thế

Nếu file chung khai báo:

~~~yaml
services:
  worker:
    command: ["python", "worker.py", "--mode=normal"]
~~~

còn override dev:

~~~yaml
services:
  worker:
    command: ["python", "worker.py", "--mode=debug"]
~~~

giá trị `command` hiệu lực là command dev, **không** phải nối hai list thành một command dài. Với `entrypoint` cũng phải xem ngữ nghĩa override tương ứng. Đây là lý do không nên đoán mọi YAML list đều append.

### 11.4. `ports` là dạng đặc biệt — tránh khai báo trong file chung nếu môi trường cần khác nhau

Giả sử base:

~~~yaml
services:
  api:
    ports:
      - "8080:8000"
~~~

và prod override thêm:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8082:8000"
~~~

**Không được giả định** file sau thay hoàn toàn danh sách ports bằng dòng mới. Compose có quy tắc merge đặc thù cho port mapping và có thể giữ nhiều binding cùng lúc nếu chúng khác khóa nhận diện; kết quả là mở cổng ngoài ý muốn hoặc xung đột.

**Cách tránh trong lab:** base **không khai báo ports**, chỉ dev/staging/prod override khai báo mapping tương ứng, còn test không cần host port. Nếu phải xóa/replace cả một danh sách kế thừa, hãy kiểm tra cơ chế `!reset`/`!override` mà bản Compose đang dùng hỗ trợ; không sao chép syntax mới mà chưa xác minh phiên bản.

### 11.5. `volumes` cũng có quy tắc hợp nhất riêng

Một bind mount dev:

~~~yaml
services:
  api:
    volumes:
      - ./src:/app:ro
~~~

không tự xóa các volume của service có target **khác** trong file chung. Compose có quy tắc merge cho service mounts, trong đó target path có vai trò quan trọng. Với prod, nếu file chung đã chứa bind mount dev, một override prod không khai báo `volumes` **không thể được xem là bảo đảm đã gỡ mount đó**.

Đây là lý do **không đưa dev bind mount vào file chung ngay từ đầu**. Base giữ runtime topology, file dev mới bổ sung source mount.

### 11.6. Danh sách, custom tags và phiên bản Compose

Có trường list được ghép, có trường thay thế theo quy tắc riêng, và có tài nguyên có khóa uniqueness. Đối với các trường hợp cần xóa hoặc thay hẳn một giá trị đã merge, Compose phiên bản phù hợp hỗ trợ YAML tags như `!reset` và `!override` trong những ngữ cảnh nhất định; `!override` yêu cầu bản Compose đủ mới.

Không xem chúng là cú pháp tương thích toàn bộ môi trường cũ. Nếu dự án bắt buộc dùng tag đặc biệt, phải pin minimum Compose version, test `docker compose config` trên chính runner mục tiêu và có review kiểm soát. Với thiết kế mới, cách đơn giản nhất là **đừng đưa thay đổi chỉ thuộc dev vào base**.

## 12. Nội suy biến xảy ra trước khi merge mô hình

Đây là một sắc thái quan trọng: Docker Compose **nội suy biểu thức biến theo từng file trước khi merge**. Vì vậy override file không thể được dùng như một phép “xóa hậu kỳ” để che mọi tham chiếu biến bắt buộc đang lỗi trong file base.

Ví dụ base:

~~~yaml
services:
  api:
    image: "${APP_IMAGE:?APP_IMAGE must be set}"
~~~

Nếu không cung cấp `APP_IMAGE`, lệnh `docker compose config` có thể fail **ngay cả khi override phía sau muốn thay image**. Do đó cấu hình chung trong lab đặt default `${APP_IMAGE:-multi-env-api:local}`, còn file staging/prod đặt check bắt buộc cho image phát hành.

### Những biểu thức thường dùng

| Cú pháp | Hành vi khi biến chưa được đặt | Khi nên dùng |
|---|---|---|
| `${VAR}` | Có thể thành chuỗi rỗng và cảnh báo nếu unset. | Khi chấp nhận giá trị rỗng có chủ đích. |
| `${VAR:-default}` | Dùng default khi unset **hoặc rỗng**. | Giá trị demo/lokal an toàn. |
| `${VAR-default}` | Dùng default khi **unset**, không thay giá trị rỗng. | Khi rỗng có ý nghĩa riêng. |
| `${VAR:?message}` | Báo lỗi nếu unset **hoặc rỗng**. | Môi trường, image, host port hoặc tham số bắt buộc. |
| `${VAR?message}` | Báo lỗi nếu unset. | Khi chuỗi rỗng vẫn được phép theo hợp đồng. |
| `${VAR:+replacement}` | Dùng replacement nếu biến set và không rỗng. | Biến đổi có chủ đích; không lạm dụng để che logic. |
| `${VAR+replacement}` | Dùng replacement nếu biến set, kể cả rỗng. | Tình huống cấu hình cần phân biệt unset và empty. |
| `$$VAR` | Escape ký hiệu `$` để chuyển nguyên literal `$VAR` vào mô hình/container theo vị trí phù hợp. | Khi biến cần được xử lý bởi shell trong container thay vì Compose. |

Các biểu thức mặc định dùng **nguồn nội suy của Compose**, không đồng nghĩa container chắc chắn nhận biến đó; container chỉ có biến khi được khai báo qua `environment`, `env_file` hoặc image ENV tương ứng.

### Tránh shell override ngoài ý muốn

Với invocation:

~~~bash
docker compose --env-file .env.test \
  -f compose.yaml -f compose.test.yaml config
~~~

nếu shell đang export `APP_ENV=prod`, giá trị đó có thể có độ ưu tiên cao hơn nội dung `.env.test` trong nguồn nội suy. Do đó kết quả có thể thành `APP_ENV=prod` dù test file khai báo `test`.

Trước khi gọi CI, cần sử dụng môi trường biến được kiểm soát (runner workspace sạch, không export chồng bừa bãi) và kiểm tra `docker compose config`. Khi debug, có thể kiểm tra các biến **không nhạy cảm** trong shell; không upload toàn bộ `env` hoặc output chứa credentials lên log.

## 13. Phân biệt `--env-file` với `services.<name>.env_file`

Hai tính năng có tên gần nhau nhưng giải quyết **hai câu hỏi khác nhau**.

### 13.1. `--env-file` chọn nguồn nội suy của Compose CLI

Ví dụ:

~~~bash
docker compose --env-file .env.dev \
  -f compose.yaml -f compose.dev.yaml \
  config
~~~

File `.env.dev` cung cấp giá trị cho những biểu thức như `${APP_ENV}`, `${WEB_PORT}`, `${APP_IMAGE}` **khi Compose dựng mô hình**. Bản thân `--env-file` không bảo đảm mọi biến trong file đó đều được đưa vào environment của container.

Trong lab, container API nhận `APP_ENV` và `APP_MESSAGE` là nhờ `services.api.environment` của file chung:

~~~yaml
services:
  api:
    environment:
      APP_ENV: "${APP_ENV:?Set APP_ENV via --env-file}"
      APP_MESSAGE: "${APP_MESSAGE:-hello-from-compose}"
~~~

Nếu bỏ mapping này, không thể chỉ dựa vào `--env-file .env.dev` để kết luận process Python sẽ thấy `APP_MESSAGE` trong `os.environ`.

### 13.2. `env_file:` cấp biến runtime cho **một service**

Đây là **ví dụ riêng**, không phải file bắt buộc của lab chính:

~~~yaml
services:
  api:
    env_file:
      - ./config/runtime-common.env
    environment:
      APP_ENV: "${APP_ENV:?Set APP_ENV}"
~~~

`env_file:` chỉ định một hoặc nhiều file có nội dung biến được đưa vào environment container cho **service đó** khi Compose tạo container. Giá trị này được áp dụng theo ngữ nghĩa precedence của Compose; nếu một key cũng được khai báo trong `environment` của service, `environment` thường có ưu tiên cao hơn, kể cả những trường hợp giá trị được khai báo rỗng/unset theo quy tắc tương ứng.

Ví dụ file `config/runtime-common.env`:

~~~dotenv
LOG_LEVEL=info
FEATURE_PREVIEW=false
~~~

Khi đó service có thêm `LOG_LEVEL` và `FEATURE_PREVIEW`; nhưng một service khác không tự nhận các biến ấy trừ khi được khai báo `env_file` riêng.

### 13.3. Bảng so sánh

| Tiêu chí | `--env-file .env.dev` | `services.api.env_file: ...` |
|---|---|---|
| Thuộc tầng nào? | Compose CLI đọc mô hình. | Cấu hình runtime environment của một service. |
| Dùng để làm gì? | Cấp biến cho `${VAR}` và các biểu thức nội suy. | Cấp biến environment cho process container. |
| Service nào nhận biến? | Không tự truyền mọi key vào container. | Chỉ những service khai báo `env_file`. |
| Cấu hình ở đâu? | Flag của invocation `docker compose`. | Trường YAML trong service. |
| Có thể bị biến shell ảnh hưởng? | Có, theo precedence của nguồn nội suy. | Có thể có nội suy/precedence khác tùy cách khai báo; cần xem mô hình hiệu lực. |
| Có dùng để giữ secrets lâu dài được không? | Không phải secret vault. | Không phải secret vault; biến có thể lộ qua inspect/process. |
| Cách xác minh | `docker compose config`/nguồn nội suy đã lọc. | Model `config` và behavior của container bằng giá trị **không nhạy cảm**. |

### 13.4. `.env` tự động và lỗi “tôi đã truyền file nhưng giá trị không đúng”

Khi không dùng `--env-file`, Compose có cơ chế tìm `.env` và chịu ảnh hưởng bởi working directory, project directory và biến đặc biệt theo phiên bản/cách gọi. Việc có một file tên `.env` trong repository **không** có nghĩa nó luôn là nguồn nội suy duy nhất.

Cách giảm nhầm lẫn là **luôn truyền `--env-file` tường minh** trong runbook và CI. Sau đó kiểm tra:

~~~bash
docker compose -p menv-test-local --env-file .env.test \
  -f compose.yaml -f compose.test.yaml \
  config -q
~~~

Nếu một biến shell đã export đang ghi đè env file, kiểm tra nguồn ở phạm vi **không nhạy cảm**. Không giải quyết bằng cách in toàn bộ `printenv` hoặc `docker compose config --environment` vào artifact công khai; chúng có thể chứa giá trị nhạy cảm.

## 14. Mỗi môi trường cần project và trạng thái dữ liệu riêng

### 14.1. Project name không phải một thuộc tính của môi trường bên trong ứng dụng

Mô hình này dùng `-p` làm định danh project Compose:

~~~bash
docker compose -p menv-dev ...
docker compose -p menv-test-local ...
docker compose -p menv-staging ...
docker compose -p menv-prod ...
~~~

Với những tài nguyên không được đặt tên tuyệt đối hoặc external, Compose thường tạo container, network, named volume với scope/naming liên quan project. Ví dụ `redis_data` có thể tương ứng các volume khác nhau:

~~~text
menv-dev_redis_data
menv-test-local_redis_data
menv-staging_redis_data
menv-prod_redis_data
~~~

Tên cụ thể có thể chịu ảnh hưởng các trường Compose `name` hoặc cơ chế platform; **đừng hard-code giả định tên vật lý** trong script. Kiểm tra resource thực tế từ lệnh Compose/Docker khi cần.

### 14.2. `-p` không cô lập mọi thứ

| Tài nguyên | Có tự tách theo project không? | Rủi ro |
|---|---|---|
| Container do Compose tạo | Thường được scope/naming theo project. | Quyền daemon vẫn có thể ảnh hưởng các project khác. |
| Default/user-defined network Compose | Thường khác tên giữa các project nếu không dùng external/name cố định. | External network có thể nối nhiều project. |
| Named volume khai báo bình thường | Thường khác tên theo project. | `external: true` hoặc `name:` cố định có thể chia sẻ volume. |
| Host port | **Không.** Tất cả cạnh tranh trên host/daemon. | Hai project cùng bind `127.0.0.1:8080` sẽ xung đột. |
| Image được build/tag | **Không tự scope theo project** nếu `image:` là tag cố định. | Hai project khác nhau có thể ghi đè cùng local image tag. |
| Docker daemon/context | **Không.** Cùng daemon có quyền chung theo API. | Một principal mạnh có thể tác động project khác. |
| File bind mount trên host | **Không.** Phụ thuộc host path thực. | Hai project có thể ghi vào cùng source/data path. |
| External volume/network | **Không.** Được sở hữu/quản lý bên ngoài project. | `down` không thay nghĩa vụ quản trị, có thể chia sẻ dữ liệu. |

Vì vậy lab dùng `APP_IMAGE=multi-env-api:dev-local` và `...:test-local` để giảm xung đột tag. Trong CI chạy song song trên **cùng daemon**, nên tạo image tag riêng cho mỗi job hoặc dùng runner/builder cô lập; project name khác nhau chưa đủ ngăn xung đột build cùng tag.

### 14.3. Dữ liệu Redis của dev/test/staging/prod không được “di chuyển” chỉ vì đổi env

`redis_data` lưu dữ liệu theo volume thực tế. Khi chuyển từ `-p menv-dev` sang `-p menv-staging`, bạn không “biến volume dev thành staging”. Một project mới có thể dùng một volume mới với Redis trống; một project cũ giữ dữ liệu qua lần `down`.

Muốn promote schema/dữ liệu thì cần migration, seed, backup/restore, data masking và quy trình vận hành **riêng**. Không coi việc copy `.env.prod` sang host là thao tác di chuyển database.

### 14.4. Dùng `down` và `down -v` khác nhau

~~~bash
docker compose -p menv-dev --env-file .env.dev \
  -f compose.yaml -f compose.dev.yaml \
  down
~~~

`down` thông thường xóa container và network thuộc project nhưng **giữ named volume**. Điều này có ích để dev giữ counter giữa các lần khởi động.

~~~bash
docker compose -p menv-test-local --env-file .env.test \
  -f compose.yaml -f compose.test.yaml \
  down -v
~~~

`-v` có thể xóa named volume của project, gây **mất dữ liệu test**. Chỉ dùng khi volume thuộc một CI/test project **disposable đã được xác nhận**, không phải production hay volume chia sẻ. Không dùng `down -v` làm cách sửa lỗi routing/healthcheck.

### 14.5. Docker context cũng là một phần của môi trường

Hai lệnh cùng `-p menv-prod` nhưng chạy với Docker context khác nhau có thể trỏ tới **hai daemon khác nhau**. Trước khi thao tác môi trường có dữ liệu thật:

~~~bash
docker context show
docker compose -p menv-prod --env-file .env.prod \
  -f compose.yaml -f compose.prod.yaml \
  ps -a
~~~

Trong quy trình nhạy cảm, nên chỉ rõ context đã được phê duyệt và xác minh daemon trước `pull`/`up`/`down`. Không dùng quyền daemon root-level rộng chỉ vì Compose file có tên `prod`.

## 15. Có nên dùng profiles thay cho file override theo môi trường?

**Không nên coi `profiles` là bộ lựa chọn độc lập cho dev/test/prod.** Profile dùng để chọn những service tùy chọn trong một mô hình, ví dụ profiler, database UI hoặc one-shot smoke test.

Trong lab:

~~~yaml
services:
  smoke:
    profiles: ["tests"]
~~~

Điều này giúp `smoke` không tự chạy khi chỉ dựng API. Nhưng profile **không**:

- Tự thay host port 8080 bằng 8081.
- Tự thay image build source thành digest đã phát hành.
- Tự gỡ bind mount mã nguồn dev.
- Tự cô lập Docker network/volume của các project.
- Xác thực ai có quyền chạy một service nhạy cảm.
- Thay secret grant, auth/RBAC hoặc Docker daemon permission.

Một lệnh nhắm đích service có profile cũng có thể khiến nó chạy mà không bật profile trên toàn mô hình, tùy điều kiện phụ thuộc. Không xem việc service không nằm trong profile mặc định là chính sách bảo mật.

**Hướng phối hợp đúng:** File override mô tả khác biệt môi trường; profile chỉ lựa chọn **dịch vụ tùy chọn** bên trong môi trường ấy.

## 16. Secret và cấu hình nhạy cảm phải được tách khỏi biến môi trường thông thường

### 16.1. Những giá trị phù hợp để nội suy bằng env file

- `APP_ENV=dev/test/staging/prod`.
- `APP_MESSAGE` demo, log level không chứa credential.
- `WEB_PORT` cho local/staging/prod loopback mapping.
- `APP_IMAGE` (image reference/digest không chứa token).
- Tên feature flag/đường dẫn config public không nhạy cảm.

### 16.2. Những giá trị không nên commit vào env file

- DB password, Redis admin token, API access token.
- Private key TLS/SSH, registry password/PAT.
- Connection string có credential nhúng.
- Cloud credentials hoặc session key của CI.

`--env-file` và `env_file` không phải kho secret: những giá trị được truyền vào container environment có thể lộ qua inspect/log/crash dump, và file trên host có thể bị đọc bởi người có quyền truy cập filesystem.

### 16.3. Mẫu mở rộng với Compose runtime secret

Đây là **đoạn cấu hình bổ sung minh họa**, không phải thành phần cần thiết của lab API–Redis đang chạy:

~~~yaml
services:
  api:
    secrets:
      - api_credential
    environment:
      APP_CREDENTIAL_FILE: /run/secrets/api_credential

secrets:
  api_credential:
    file: "${APP_CREDENTIAL_FILE:?Set the approved local secret file path}"
~~~

Ý nghĩa:

- `APP_CREDENTIAL_FILE` tại **Compose CLI** chỉ là đường dẫn tới file secret nguồn trên host. Giá trị này không phải nội dung secret.
- `APP_CREDENTIAL_FILE` trong **container** có thể trỏ tới `/run/secrets/api_credential`; app phải thực sự đọc file đó.
- Grant `api_credential` chỉ cho service cần, không tự cấp cho mọi service trong project.
- Local Compose file secret mount không tự là encrypted secret store, và quyền file/UID/mode có thể có giới hạn implementation; phải kiểm tra trên platform thật.

Để bảo mật production, tổ chức có thể dùng secret manager, machine identity, certificate rotation và network controls riêng. Chỉ thay `.env.dev` bằng `.env.prod` không khiến quyền truy cập và vòng đời secret trở nên an toàn.

### 16.4. Registry credentials là một quyền khác

Nếu `compose.prod.yaml` dùng private image, Docker CLI/CI cần quyền `pull` của registry trong giai đoạn phân phối image. Container API đã chạy **không cần** mặc định nhận registry PAT. Không mount `~/.docker/config.json` hoặc Docker socket vào API để “giúp image pull được”.

Image reference pin digest không phải credential; quyền pull và xác minh provenance/signature là những bước độc lập. Tách identity build/push và deploy/pull theo nguyên tắc ít quyền.

## 17. Một pipeline CI dùng đúng bộ file và thu bằng chứng khi lỗi

Mẫu Bash dưới đây chạy **chỉ môi trường test** từ base + test override. Nó sử dụng project name riêng và image tag riêng theo job, giữ test exit code và chụp logs trước cleanup.

### File `ci/integration.sh`

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail

# Trên CI, truyền một tên project/job đã được chuẩn hóa.
project="${1:-menv-ci-local}"

if [[ ! "$project" =~ ^[a-z][a-z0-9-]*$ ]]; then
  echo "Invalid project name: use lowercase letters/digits/hyphens" >&2
  exit 2
fi

# Tránh các job cùng Docker daemon build ghi đè một image tag.
export APP_IMAGE="multi-env-api:${project}"

mkdir -p artifacts

compose=(
  docker compose
  -p "$project"
  --env-file .env.test
  -f compose.yaml
  -f compose.test.yaml
)

finish() {
  local original_rc="$1"
  trap - EXIT

  if [ "$original_rc" -ne 0 ]; then
    "${compose[@]}" ps -a \
      > artifacts/compose-ps.txt 2>&1 || true

    "${compose[@]}" logs --timestamps --no-color --tail=200 \
      > artifacts/services.log 2>&1 || true
  fi

  # Dọn container/network nhưng mặc định không xóa volume dữ liệu.
  "${compose[@]}" --profile tests down \
    > artifacts/cleanup.log 2>&1 || true

  # Cleanup thành công không được che một test failure trước đó.
  exit "$original_rc"
}

trap 'finish "$?"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

"${compose[@]}" config -q \
  > artifacts/config-check.log 2>&1

"${compose[@]}" up -d --build api \
  > artifacts/startup.log 2>&1

"${compose[@]}" --profile tests run --rm -T smoke \
  > artifacts/smoke.log 2>&1

cat artifacts/smoke.log
echo "Integration test passed for project=$project"
~~~

Chạy trên máy lab:

~~~bash
bash ci/integration.sh menv-ci-demo
~~~

Đối với runner CI chạy đồng thời, nên truyền **ID riêng đã chuẩn hóa** và dùng workspace/artifact directory riêng cho mỗi job; nếu không, file `artifacts/smoke.log` của job khác có thể ghi đè kết quả. Nếu một daemon được chia sẻ cho mã không tin cậy, project name/tag riêng **không thay thế isolation của runner và quyền Docker daemon**.

### Script này bảo đảm điều gì?

1. `config -q` kiểm tra mô hình từ **cùng hai file** dùng khi chạy.
2. `APP_IMAGE` được đặt riêng theo project để hạn chế xung đột tag local.
3. `up -d --build api` tạo image từ source và khởi động Redis/API theo dependency/health.
4. `smoke` thực thi assertions qua service DNS và trả exit code.
5. Nếu bất kỳ lệnh bắt buộc nào fail, `trap EXIT` chụp `ps -a` và `logs` trước khi `down`.
6. `original_rc` là mã lỗi gốc, không bị thay bởi lệnh logs hoặc cleanup.
7. Named volume còn theo mặc định; runner disposable có thể bổ sung chính sách thu hồi volume riêng sau khi chắc chắn dữ liệu chỉ thuộc job.

**Giới hạn:** Script này chỉ là smoke test cho mẫu API–Redis, không phải integration suite đầy đủ. Nó không tạo JUnit XML, không triển khai TLS/auth và không chạy migration. CI thật cần tích hợp test reporter, image signature policy, log redaction, artifact retention và các bài kiểm thử theo dự án.

## 18. So sánh cấu hình hiệu lực mà không đoán từ file YAML riêng lẻ

Một thay đổi chỉ nên được merge vào branch khi biết **mỗi môi trường hiệu lực ra sao**. Với đúng các file trong lab:

~~~bash
docker compose -p menv-dev --env-file .env.dev \
  -f compose.yaml -f compose.dev.yaml config -q

docker compose -p menv-test-local --env-file .env.test \
  -f compose.yaml -f compose.test.yaml config -q
~~~

Khi có file env staging/prod đã được cấp:

~~~bash
docker compose -p menv-staging --env-file .env.staging \
  -f compose.yaml -f compose.staging.yaml config -q

docker compose -p menv-prod --env-file .env.prod \
  -f compose.yaml -f compose.prod.yaml config -q
~~~

### Bảng kiểm soát kết quả mong đợi

| Đặc điểm | Dev | Test/CI | Staging | Prod mẫu |
|---|---|---|---|---|
| `api.image` | Local tag dev | Local tag test/job | Approved registry digest | Approved registry digest |
| `api.build` | Có | Có | Không | Không |
| `api.volumes /app` | Bind `./src` read-only | Không | Không | Không |
| `api.ports` | Loopback 8080 | Không | Loopback 8081 (ví dụ) | Loopback 8082 (ví dụ) |
| `APP_ENV` | dev | test | staging | prod |
| `api.restart` | Theo mặc định | Theo mặc định | `unless-stopped` | `unless-stopped` |
| `api.read_only` | Theo mặc định | Theo mặc định | Theo mặc định | `true` |
| `smoke` | Không có service smoke trong bộ file | Có, profile `tests` | Không | Không |
| `redis_data` | Volume theo project dev | Volume theo project test | Volume staging | Volume prod |
| App secret/registry auth | Demo không dùng | Demo không dùng | Policy riêng | Policy riêng bắt buộc trước triển khai thật |

Điểm quan trọng nhất: cấu hình hiệu lực không chỉ là **tổng số dòng YAML**. Nó là mô hình cuối cùng sau nội suy và merge, trên đúng Docker context, profile và project name.

### So sánh cấu hình cần tránh lộ secrets

Một cách kiểm tra thủ công: lưu output `docker compose config` trong phạm vi workspace nội bộ có quyền phù hợp và so sánh phần service/network/volume cần review. Nhưng **không** tự động upload toàn bộ output config lên issue/CI public: environment, build args hoặc đường dẫn bí mật có thể bị hiện ra.

Với model có secret mount, kiểm tra tên grant, nguồn secret và service được phép; **không in nội dung secret** để chứng minh cấu hình “đúng”.

## 19. Chẩn đoán lỗi nhiều môi trường

| Triệu chứng | Nguyên nhân hay gặp | Cách kiểm tra |
|---|---|---|
| `APP_ENV` vẫn là prod khi chạy test | Shell export `APP_ENV=prod` ưu tiên hơn `.env.test`. | Kiểm tra nguồn nội suy không nhạy cảm, `config` hiệu lực, cách CI thiết lập env. |
| `config` báo missing `APP_ENV` | Không dùng đúng `--env-file` hoặc file thiếu key. | Kiểm tra invocation và nội dung env file được phê duyệt. |
| `config` staging báo thiếu `APP_IMAGE` | Chưa đặt image reference bắt buộc hoặc biến rỗng. | Xác minh file env staging, image digest và registry permission. |
| Dev dùng code mới nhưng test chạy code cũ | Dev bind mount che image cũ; test chạy image build khác/không rebuild. | Kiểm tra `build`, cache, Dockerfile COPY, source commit và image tag. |
| Production vô tình mount source | Bind mount nằm ở base hoặc nạp nhầm dev override. | Xem `config` prod, danh sách `-f`, mapping `volumes`. |
| Prod có thêm cổng ngoài ý muốn | Base và prod cùng khai báo `ports`, merge không thay hoàn toàn. | Kiểm tra `config`/`port`; chỉ đặt ports ở override đúng môi trường. |
| Hai môi trường cùng port 8080 | Host ports không được `-p` cô lập. | `docker compose port` và process/container đang bind host port. |
| Hai môi trường dùng chung Redis data | Dùng cùng project hoặc external/named volume cố định. | `-p`, `volumes` effective, Docker volume thực, Docker context. |
| Dữ liệu mất sau dọn test | `down -v` xóa volume hoặc project/volume name khác. | Kiểm tra lệnh cleanup và ownership của volume. |
| `docker compose down` không dừng stack định tìm | Sai `-p`, context hoặc working directory/tập file. | `context show`, `ps -a` với cùng invocation đã up. |
| `up` chạy image cũ dù env file đổi | Container không được recreate, image cache/tag khác, biến bị override. | `config`, image ID/digest, `up -d` và smoke test `/info`. |
| Thay `.env.prod` nhưng `restart api` không đổi env | Restart process không recreate container với environment mới. | Dùng `up -d` với đúng file, kiểm tra mô hình và change approval. |
| CI job ghi đè image job khác | Cùng local image tag trên daemon chia sẻ. | Dùng tag theo job/digest và runner/builder cô lập. |
| Service `smoke` tự chạy ở prod | Nạp nhầm test override hoặc bật profile ngoài ý muốn. | Danh sách `-f`, `--profile`, `COMPOSE_PROFILES`, `config`. |
| Test không gọi được API qua `localhost` | `localhost` trong tester trỏ chính tester, không trỏ API. | Dùng `http://api:8000` trên network chung. |
| `depends_on` đạt nhưng Redis crash sau đó | Startup ordering không phải runtime dependency supervision. | Health/logs và code retry/reconnect; không xóa healthcheck. |
| Staging trên remote daemon không thấy mount | Bind path thuộc daemon host, không phải tự động là laptop CLI. | Docker context, volume/bind paths, ownership trên host thực. |
| Prod pull image fail `denied` | Registry identity thiếu quyền hoặc image ref sai. | Kiểm tra token read scope, repository, tag/digest, Docker CLI credential. |

### Quy trình điều tra có thứ tự

~~~mermaid
flowchart TD
    A["Stack có hành vi khác mong đợi"] --> B["Xác định context + project name"]
    B --> C["Xác định --env-file và danh sách -f"]
    C --> D["Chạy docker compose config -q"]
    D --> E{"Hợp lệ?"}
    E -->|Không| F["Sửa interpolation/schema/path"]
    E -->|Có| G["Xem model hiệu lực có lọc"]
    G --> H["Kiểm tra build/image, mounts, ports,<br/>networks, secrets, volume"]
    H --> I["ps -a, logs, healthcheck,<br/>smoke/integration request"]
    I --> J{"Nghiệp vụ và state đúng?"}
    J -->|Không| K["Chẩn đoán theo service,<br/>dependency/data và logs"]
    J -->|Có| L["Ghi nhận PASS trong<br/>phạm vi phép thử"]
~~~

Không bắt đầu bằng `docker system prune` hoặc `down -v` để “làm sạch” khi chưa biết nguyên nhân. Những lệnh đó có thể tác động image/volume không thuộc bài lab.

## 20. Những anti-pattern thường gặp

### Anti-pattern A — Copy nguyên `compose.yaml` cho mỗi môi trường

~~~text
compose-dev.yaml:  300 dòng độc lập
compose-test.yaml: 300 dòng độc lập
compose-prod.yaml: 300 dòng độc lập
~~~

Khi sửa một healthcheck hoặc dependency, có thể một file bị bỏ sót. **Cải thiện:** Giữ topology chung ở base, override chỉ khai báo điểm thay đổi. Tuy nhiên, cũng không ép các stack thực sự khác nhau phải chia sẻ một base quá lớn khó hiểu.

### Anti-pattern B — Base mặc định mở port/debug

Nếu base chứa:

~~~yaml
services:
  api:
    ports:
      - "0.0.0.0:8080:8000"
    volumes:
      - ./src:/app
~~~

rồi hy vọng prod override sẽ “tắt” chúng, rất dễ mở cổng ngoài ý muốn hoặc mang source mount sang production. **Cải thiện:** Base chỉ có mạng nội bộ và behavior chung; dev override mới được phép mount source/publish debug port.

### Anti-pattern C — Chỉ đổi `APP_ENV=prod` là coi đã triển khai production

Đổi một chuỗi trong env file không tự:

- Thay image thành artifact đã phê duyệt.
- Tạo TLS/auth cho HTTP API.
- Bảo vệ Redis bằng ACL/secrets.
- Tạo backup và migration database.
- Cấp quyền Docker daemon an toàn.
- Thay host resource limits/monitoring.
- Tạo HA hoặc rolling deployment.

**Cải thiện:** Có override vận hành, quy trình kiểm tra image/digest, bảo mật, dữ liệu và quyền triển khai.

### Anti-pattern D — Dùng profile làm bảo mật môi trường

Service profile `debug` không có nghĩa người có Docker API access không thể chạy nó. Profile lựa chọn service; nó không giới hạn người được phép và không thay secret/network permission.

### Anti-pattern E — Tin rằng `-p` cô lập host port và local images

Project name giúp scope một số tài nguyên Compose, **không cô lập daemon, host port hoặc tag image cố định**. CI chạy song song phải tách cả image tags/runner và dữ liệu.

### Anti-pattern F — Chỉ kiểm tra `compose.yaml` mà không kiểm tra override

`docker compose -f compose.yaml config -q` có thể pass, nhưng `compose.prod.yaml` có biến bắt buộc thiếu, port mapping sai hoặc service mới không hợp lệ. **Cải thiện:** Chạy `config -q` với chính bộ file/env của từng môi trường trong matrix CI.

### Anti-pattern G — Để môi trường “trôi” theo shell của từng người

Một developer export `APP_ENV=prod` từ tác vụ trước; một máy khác để `WEB_PORT=8080`; CI runner có biến `APP_IMAGE` do job khác kế thừa. Dù file env giống nhau, cấu hình hiệu lực có thể khác. **Cải thiện:** Cô lập shell/runner, truyền env file tường minh, kiểm tra model và ghi metadata không nhạy cảm.

### Anti-pattern H — Dùng một volume/database chung cho test và prod

Test thay dữ liệu hoặc dọn state có thể ảnh hưởng production. **Cải thiện:** Project/daemon/volume, credentials và seed/test data riêng; không dùng external shared volume khi chưa có thiết kế chính sách.

## 21. Bài tập thực hành

### Bài A — Phân loại chung và riêng

Với stack `api` + `redis`, phân loại các giá trị: Redis host, Redis volume, API healthcheck, Dockerfile build, host port, APP_ENV, image digest, dev bind mount, restart policy và secret DB. Giải thích vì sao mỗi mục nên nằm ở base, override, env file hay secret store.

**Tiêu chí đạt:** Phân biệt topology chung, runtime policy và dữ liệu nhạy cảm.

### Bài B — Dựng dev mà không đổi source Compose

Chạy:

~~~bash
docker compose -p menv-dev --env-file .env.dev \
  -f compose.yaml -f compose.dev.yaml up -d --build
curl -fsS http://127.0.0.1:8080/info
~~~

**Tiêu chí đạt:** API trả `dev` và `hello-dev`; Redis chỉ truy cập qua network nội bộ. Không cần sửa file `compose.yaml` để đổi host port.

### Bài C — Chạy test không publish cổng host

Chạy đúng hai file `compose.yaml` và `compose.test.yaml`; bật profile `tests` khi gọi `smoke`. Giải thích vì sao job có thể gọi `api:8000` nhưng host không có port mapping cho service API.

**Tiêu chí đạt:** Bài test pass qua service DNS, không mở cổng cho test chỉ để truy cập nội bộ.

### Bài D — Thay bind mount bằng image-based

Trong dev, sửa `src/server.py` và restart API; ở test, rebuild API từ source rồi kiểm tra. Giải thích tại sao một image cũ có thể bị dev bind mount che đi và vì sao CI phải chạy ít nhất một lượt **không** mount source.

### Bài E — Phân biệt `--env-file` và `env_file`

Giả sử `.env.test` có `APP_MESSAGE=hello-test` nhưng `services.api.environment` không nhắc đến `APP_MESSAGE`. Test container có chắc nhận biến đó không? Hãy sửa mô hình theo một trong hai cách và kiểm tra bằng response `/info`.

**Tiêu chí đạt:** Không coi `--env-file` là lệnh export toàn bộ biến vào mọi service.

### Bài F — Bắt lỗi shell ghi đè env file

Trong một môi trường lab, thiết lập `APP_ENV=prod` ở shell rồi cố chạy test với `--env-file .env.test`. Quan sát `config` và smoke assertion; sau đó bỏ override shell và chạy lại.

**Tiêu chí đạt:** Hiểu precedence của nguồn nội suy, không chỉnh trực tiếp YAML chỉ để che shell bị ô nhiễm.

### Bài G — Tìm lỗi `ports` merge

Trong bản sao lab, cố ý thêm một port publish vào base rồi thêm port khác trong prod override. Kiểm tra model hiệu lực và ghi lý do phương án an toàn là giữ port chỉ trong override.

**Tiêu chí đạt:** Không giả định mọi list trong YAML bị thay hoàn toàn bởi file sau.

### Bài H — Cô lập dev và test

Dùng hai project khác nhau, tăng counter trong dev rồi chạy test; giải thích tại sao test không được thấy Redis volume của dev. Sau đó xem khả năng conflict nếu cả hai cố publish cùng host port.

**Tiêu chí đạt:** Phân biệt project-scoped volume với host port global.

### Bài I — Thử staging bằng image đã publish

Với một registry test được phép sử dụng, build/publish image API, xác minh digest rồi dùng image đó trong `.env.staging`. Chạy `config -q` và `pull` trước `up`. Giải thích vì sao staging không nên có `build` hoặc source bind mount.

**Tiêu chí đạt:** Biết phân biệt image distribution với build/development, không coi placeholder digest là image thật.

### Bài J — Lập CI matrix ba môi trường

Thiết kế CI kiểm tra `config -q` cho dev/test/staging, nhưng chỉ chạy integration smoke ở test; thêm một bước xác minh metadata/digest staging. Với prod, yêu cầu thông tin image được duyệt và gate trước deploy.

**Tiêu chí đạt:** Không chỉ chạy `config -q` của base rồi tuyên bố mọi môi trường hợp lệ.

### Bài K — Chẩn đoán sai Docker context

Một người dùng `-p menv-prod` trên laptop nhưng Docker CLI đang trỏ tới remote staging daemon. Viết checklist xác định context, endpoint, project và lệnh an toàn cần chạy trước `down`.

### Bài L — Dữ liệu prod và `down -v`

Một operator muốn sửa lỗi API healthcheck bằng cách chạy `down -v` trên prod. Giải thích vì sao thao tác này có thể xóa Redis volume và đề xuất kế hoạch kiểm tra logs/health/network không phá dữ liệu.

### Bài M — Thiết kế hardening theo môi trường

So sánh dev/test/prod về image digest, non-root, read-only FS, secrets, TLS/auth, restart policy, resource limits, backup và log retention. Nêu những điểm **không** thể được bảo đảm chỉ từ `APP_ENV=prod`.

### Bài N — Tối giản override

Một đồng nghiệp copy toàn bộ service `api` vào `compose.dev.yaml` chỉ để thêm `ports` và `volumes`. Hãy rút gọn override, dùng `config` để chứng minh environment, network, healthcheck và depends_on vẫn được kế thừa.

## 22. Câu hỏi ôn tập

1. Vì sao sao chép toàn bộ `compose.yaml` sang dev/test/prod có thể làm cấu hình trôi dạt?
2. Nên phân biệt khác biệt **giá trị** với khác biệt **hành vi** như thế nào khi chọn env file hay override?
3. Những thành phần nào của API–Redis lab được xem là dùng chung?
4. Vì sao file base không publish host port?
5. Compose merge hai file theo thứ tự nào khi dùng hai cờ `-f`?
6. Mapping như `environment` được merge theo key hay bị thay toàn bộ?
7. Vì sao `command` không nên được hiểu là list cộng dồn?
8. Tại sao `ports` ở base có thể gây lỗi khi prod override một binding khác?
9. Tại sao dev source bind mount không nên được đặt trong base?
10. Nội suy `${VAR:?}` xảy ra vào thời điểm nào so với merge?
11. `${VAR:-default}` khác `${VAR-default}` ở điều kiện nào?
12. `--env-file` khác `services.api.env_file` ở trách nhiệm gì?
13. Vì sao biến shell có thể khiến giá trị test khác file `.env.test`?
14. `-p` giúp cô lập những tài nguyên nào và không tự cô lập tài nguyên nào?
15. Vì sao hai CI jobs có project name riêng vẫn có thể đụng host port hoặc image tag?
16. Vì sao test container không cần host port của API?
17. Profile `tests` có thay được file override test hoặc quyền truy cập không?
18. Vì sao `docker compose restart api` không áp dụng một môi trường runtime mới khi environment đã đổi?
19. Tại sao cùng image digest staging/prod vẫn chưa chứng minh hai môi trường có cùng hành vi?
20. Vì sao không nên để production build image tại host khi mục tiêu là chạy artifact đã phê duyệt?
21. Khi nào `down -v` được chấp nhận, và khi nào nó nguy hiểm?
22. Docker context có thể khiến `-p menv-prod` thao tác nhầm daemon như thế nào?
23. Secret DB nên đặt ở đâu so với `APP_MESSAGE`?
24. Vì sao registry token để pull image không nên được mount vào container API?
25. Bước CI nào giúp phát hiện một override bị sai trước khi có container?
26. Vì sao `docker compose config -q` chưa thay thế được smoke test nghiệp vụ?
27. Nếu service API unhealthy dù Redis healthy, cần xem những nguồn thông tin nào?
28. Trong một incident, làm sao phân biệt lỗi config merge với dữ liệu volume cũ?
29. Cần ghi nhận những metadata gì để đồng nghiệp tái hiện việc “dev được, prod lỗi”?
30. Nguyên tắc nào giúp bạn giữ cấu hình nhỏ nhưng vẫn review được toàn bộ khác biệt của từng môi trường?

## 23. Checklist trước khi đưa một môi trường mới vào vận hành

| Điều cần xác nhận | Bằng chứng nên có |
|---|---|
| Base chứa đúng topology chung, không có debug/host mounts chỉ thuộc dev? | Review `compose.yaml` và các override. |
| Bộ file `-f` đúng môi trường và đúng thứ tự? | Command/runbook của CI/deploy. |
| Project name và Docker context đã được xác nhận? | `docker context show`, invocation có `-p`. |
| Biến nội suy lấy từ nguồn đã kiểm soát? | `--env-file`/shell precedence được review. |
| Môi trường quan trọng có kiểm tra biến bắt buộc? | `${VAR:?message}` cho image/port/role. |
| Cấu hình hiệu lực hợp lệ? | `docker compose ... config -q` với đúng bộ file/env. |
| Dev/test không vô tình được nạp vào prod? | Output effective `build`, `volumes`, `ports` và services. |
| Prod có image digest được duyệt, không build source? | Image ref/digest, build/publish provenance. |
| Cổng host được giới hạn đúng phạm vi? | `ports` hiệu lực, mapping và ingress/TLS policy. |
| Network và DNS giữa các service đúng? | `networks`, healthcheck, smoke HTTP. |
| Volume dữ liệu thuộc môi trường nào? | Project/volume ownership, backup/retention. |
| Runtime secrets và registry auth được tách? | Secret grants, CI identity, không lộ plaintext. |
| CI có test nghiệp vụ và mã thoát đúng? | Smoke/integration result, logs khi fail. |
| Không dùng `down -v` bừa trên data thật? | Quy trình cleanup riêng cho disposable test. |
| Quy trình migration, rollback, backup, monitoring đã có? | Runbook vận hành và change approval. |
| Đã thử trên OS/architecture/daemon mục tiêu? | Version, context, image platform và test logs. |

**Ghi nhớ:** **Tách cấu hình dùng chung với phần thay đổi theo môi trường là cách giảm drift và giảm rủi ro triển khai trong Docker Compose.** Đặt service topology, network, dependency, healthcheck và dữ liệu bền vững trong `compose.yaml`; đưa build/bind mount dev, one-shot test, image digest staging/prod, host port và hardening vào override đúng nơi; cung cấp giá trị không nhạy cảm bằng nguồn nội suy tường minh. Mỗi lần chạy phải xác định đủ **project name + env file + danh sách Compose files + Docker context**, kiểm tra `docker compose config` rồi mới vận hành và smoke test. Cấu hình được tách gọn không thay thế quản lý secret, quyền daemon, kiểm soát registry, backup hay giám sát production.



