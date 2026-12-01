# Thực hành tổng hợp

## Tách cấu hình phát triển, kiểm thử và triển khai trên host

Một hệ thống Docker Compose có thể sử dụng chung **api**, **redis** và **gateway** nhưng yêu cầu vận hành mỗi môi trường khác nhau:

- **Phát triển (dev):** lập trình viên build từ source, mount file để chỉnh sửa, publish một cổng loopback để debug, đọc logs và healthcheck.
- **Kiểm thử tích hợp (test/CI):** chạy một stack riêng và kiểm thử tự động, dùng **exit code** để quyết định pass/fail, không cần publish backend ports và dọn đúng tài nguyên.
- **Triển khai trên host (staging/production):** dùng **image đã test và phát hành**, chỉ pull/run artifact theo registry/digest đã duyệt, không build code tùy ý trên server; có secrets, backup, monitoring và rollback plan.

Nếu dồn mọi cài đặt vào một file với nhiều biến bật/tắt không kiểm soát, nhóm dễ vô tình đưa source hoặc published database port lên host production. Nếu copy ba file Compose hoàn toàn độc lập, các môi trường có thể **drift** về networks, healthchecks, secrets và startup dependencies.

Bài này sử dụng **một Compose base chứa kiến trúc chung**, ba **override files** theo mục đích, và các **env files chỉ chứa metadata không bí mật**. Người học luôn kiểm tra **effective Compose model** sau khi ghép files và nội suy biến, không coi YAML hợp lệ là bằng chứng ứng dụng chạy đúng.

Bài thuộc chương **Thực hành tổng hợp** của module **DEVOPS_DOCKER_COMPOSE**: khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường, healthcheck, phụ thuộc, secrets và dữ liệu bền vững; xây môi trường phát triển hoặc kiểm thử tích hợp tái tạo được và xử lý sự cố. Lab chỉ dùng token giả, host loopback và Compose projects tách biệt.

> **Nguyên tắc:** Chia sẻ **kiến trúc cần giống nhau**, tách **quyết định phụ thuộc môi trường** và xác minh **file set + env source + project + image + ports + volumes** trước khi chạy. Project name khác nhau không phải isolation security hay backup.

### 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân loại **common**, **dev-only**, **test-only**, **host-only** và đặt vào đúng Compose file.
2. Sử dụng **compose.yaml**, **compose.dev.yaml**, **compose.test.yaml**, **compose.host.yaml** theo thứ tự **-f** tường minh.
3. Phân biệt **Compose interpolation** từ **--env-file**, service **environment**, **file-backed secrets** và registry credentials.
4. Thiết kế API, Redis, gateway, backend/frontend networks, named volume, healthcheck và **depends_on**.
5. Chỉ bind source/app file ở dev; chỉ publish host port ở dev và host; test dùng network nội bộ.
6. Chạy one-shot smoke trong CI, lấy **exit code** của test service, lưu logs và dọn đúng project.
7. Vận hành **host image-only** bằng artifact đã có; phân biệt demo host-local image với registry image production.
8. Thực hành release flow **CI build/test/push → host pull digest → up --no-build → health/smoke**.
9. Kiểm tra config **--quiet**, **--services**, **--images**, **--profiles** và đầy đủ ports/mounts sau merge.
10. Tránh ghi đè volume hoặc secret, và phân biệt **image rollback** với **database restore**.
11. Chẩn đoán lỗi context, image/platform, bind mount, secret permission, port, readiness hoặc env drift.
12. Viết checklist go/no-go cho ba môi trường và report có bằng chứng.

### 2. Tiêu chí hoàn thành

| Môi trường | Bằng chứng cần có | Điều cần tránh |
|---|---|---|
| Dev | **127.0.0.1:18088**, API báo **mode=development**, source bind RO, Redis PONG | Không publish Redis 6379; không gắn Docker socket |
| Test | **smoke** exit 0 và in **SMOKE_PASS**, mode **integration-test** | Không publish API/gateway ra host, không phụ thuộc port dev |
| Host demo | **127.0.0.1:18089**, image **envsplit-lab-api:host-demo** được build sẵn; host Compose không có build | Không build khi deploy và không dùng registry placeholder như image thật |
| Chung | Redis volume, networks, secrets, healthchecks, logs và config được kiểm tra | Không dùng **down -v** trên môi trường có dữ liệu giá trị |

**Host demo không phải production**. Nó dùng local image đã build trước trong cùng Docker Engine, để thực hành được mà không sở hữu private registry. Khi triển khai thật, dùng CI artifact đã push và registry credential có quyền pull.

### 3. Sơ đồ kiến trúc và ranh giới

~~~mermaid
flowchart TB
    Code["Source + Dockerfile"] --> CI["Dev/CI build + test"]
    CI --> Artifact["Image đã kiểm thử"]
    Artifact --> Registry["Container registry + digest"]
    Registry -. "Host pull release đã duyệt" .-> Host["Docker Engine trên host"]
    Base["compose.yaml"] --> Dev["compose.dev.yaml"]
    Base --> Test["compose.test.yaml"]
    Base --> HostFile["compose.host.yaml"]
    Dev --> DevRun["Developer"]
    Test --> CI
    HostFile --> Host
~~~

~~~mermaid
flowchart LR
    Client["HTTP client / smoke"] --> Gateway["gateway:80"]
    Gateway -->|"Docker DNS api:8000"| API["api:8000"]
    API -->|"redis:6379"| Redis["redis"]
    Redis --> Data["Named volume redis_data"]
    API --> Secret["Secret api_token"]
    Redis --> Backend["backend network"]
    API --> Backend
    API --> Frontend["frontend network"]
    Gateway --> Frontend
~~~

Redis chỉ gắn **backend**, gateway chỉ gắn **frontend**, API ở cả hai. Việc phân network giúp tránh đặt Redis trực tiếp cùng mạng gateway; không thay thế xác thực ứng dụng, authorization, TLS hoặc network security policy.

### 4. Ma trận trách nhiệm của file

| Thành phần | Base compose.yaml | Dev override | Test override | Host override |
|---|---|---|---|---|
| Redis image/health/volume | Có | Dùng chung | Dùng chung | Thêm restart |
| API image | Bắt buộc APP_IMAGE | **build** và bind app.py RO | **build**, không bind source | Image đã phát hành; **không build** |
| APP_ENV/APP_REV | Qua env nội suy | APP_MODE development | APP_MODE integration-test | APP_MODE host |
| Backend/frontend | Có | Giữ nguyên | Giữ nguyên | Giữ nguyên |
| API secret | Từ TOKEN_FILE | Token giả lab | Token giả lab | Host secret ngoài Git |
| Gateway config | Bind RO | Port **18088** loopback | Không publish | Port **18089** loopback trong demo |
| One-shot smoke | Không | Không | Có | Không |
| Restart policy | Không | Không | Không | unless-stopped |
| Project name **-p** | Không hardcode | split-dev | split-test-001 | split-host-demo |

**Port chỉ ở overrides** vì Compose merge ports có quy tắc uniqueness/list; một override có thể thêm mapping thay vì xóa cổng base. Giữ base không publish sẽ dễ kiểm soát CI hơn.

### 5. Điều kiện tiên quyết và phạm vi an toàn

Cần Docker Engine, Docker Compose plugin v2, terminal và editor; Internet lần đầu để tải images hoặc mirror đáng tin. Lab chạy Linux containers, Windows/macOS nên sử dụng Docker Desktop/WSL được hỗ trợ.

~~~bash
docker --version
docker version
docker compose version
docker context show
docker info
~~~

**Đừng chạy lab trên daemon production dùng chung**. Nếu không có quyền Docker, xác minh account/context/daemon và chính sách thay vì đổi quyền socket thành 0666 hay chạy privileged.

### 6. Cấu trúc thư mục

~~~text
compose-environment-split-lab/
├── compose.yaml
├── compose.dev.yaml
├── compose.test.yaml
├── compose.host.yaml
├── .gitignore
├── env/
│   ├── dev.env
│   ├── test.env
│   ├── host.demo.env
│   └── host.release.env.example
├── app/
│   ├── app.py
│   ├── Dockerfile
│   └── .dockerignore
├── nginx/
│   └── default.conf
└── runtime-secrets/
    └── lab-token.txt   # Chỉ local, không commit
~~~

Chạy mọi lệnh từ thư mục **compose-environment-split-lab**. Trên POSIX shell:

~~~bash
mkdir -p app nginx env runtime-secrets
~~~

Trên PowerShell, dùng **New-Item -ItemType Directory** hoặc File Explorer. Dữ liệu Docker volumes không thuộc repository.

Tạo **.gitignore**:

~~~gitignore
runtime-secrets/
.env
.env.*
*.dump
*.bak
__pycache__/
*.pyc
.DS_Store
~~~

### 7. Tạo secret giả cho lab

Nội dung **runtime-secrets/lab-token.txt**:

~~~text
training-token-not-secret
~~~

Tạo file bằng POSIX shell:

~~~bash
printf '%s\n' 'training-token-not-secret' > runtime-secrets/lab-token.txt
~~~

API chạy UID 10001 và phải đọc **/run/secrets/api_token**. File-backed Compose secrets ở local có thể dùng bind mounts; UID/GID/mode trong Compose không phải lúc nào được điều chỉnh như kỳ vọng giữa Linux và Docker Desktop.

Nếu chỉ **file giả** này bị Permission denied, có thể cấp mode 0644 cho mục đích học:

~~~bash
chmod 644 runtime-secrets/lab-token.txt
~~~

**Tuyệt đối không cấp world-readable cho secret production.** Với secret thật, dùng secret provider hoặc host ownership/mode phù hợp runtime UID, kiểm soát truy cập và rotation. Compose secrets không tự mã hóa file nguồn; ứng dụng được cấp secret vẫn có thể đọc nó nếu bị compromise.

### 8. API demo: Redis và secret kiểm tra thao tác ghi

| Endpoint | Hành vi | Status |
|---|---|---|
| **GET /health** | Redis PING và secret tồn tại | 200 ready, 503 lỗi |
| **GET /** | APP_ENV, APP_MODE, APP_REV và số đếm Redis | 200 nếu ready |
| **POST /hit** | Kiểm tra header **X-Lab-Token**, gọi Redis INCR | 201 khi thành công |

Redis counter tồn tại trong named volume **redis_data** (khi bật append-only), không nằm trong API image/container.

Tạo **app/app.py**:

~~~python
import hmac
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


APP_ENV = os.environ.get("APP_ENV", "unknown")
APP_MODE = os.environ.get("APP_MODE", "base")
APP_REV = os.environ.get("APP_REV", "unset")
REDIS_HOST = os.environ.get("REDIS_HOST", "redis")
REDIS_PORT = int(os.environ.get("REDIS_PORT", "6379"))
TOKEN_FILE = Path("/run/secrets/api_token")


def get_token():
    try:
        token = TOKEN_FILE.read_text(encoding="utf-8").strip()
        return token if token else None
    except (OSError, UnicodeError):
        return None


def redis_command(*parts):
    encoded = [str(item).encode("utf-8") for item in parts]
    request = f"*{len(encoded)}\r\n".encode("ascii")
    for part in encoded:
        request += bytes([36]) + str(len(part)).encode("ascii") + b"\r\n"
        request += part + b"\r\n"

    with socket.create_connection(
        (REDIS_HOST, REDIS_PORT), timeout=3
    ) as conn:
        conn.settimeout(3)
        conn.sendall(request)
        with conn.makefile("rb") as response:
            prefix = response.read(1)
            line = response.readline().rstrip(b"\r\n")

            if prefix == b"+":
                return line.decode("utf-8")
            if prefix == b":":
                return int(line)
            if prefix == b"$":
                size = int(line)
                if size < 0:
                    return None
                data = response.read(size)
                response.read(2)
                return data.decode("utf-8")
            if prefix == b"-":
                raise RuntimeError("Redis returned an error")
            raise RuntimeError("Unexpected Redis response")


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_json(404, {"error": "not_found"})
            return

        try:
            ready = (
                get_token() is not None
                and redis_command("PING") == "PONG"
            )
            if not ready:
                self.send_json(503, {"status": "not_ready"})
                return

            if self.path == "/health":
                self.send_json(200, {"status": "ok"})
                return

            visits = redis_command("GET", "lab:visits")
            self.send_json(
                200,
                {
                    "status": "ok",
                    "environment": APP_ENV,
                    "mode": APP_MODE,
                    "revision": APP_REV,
                    "visits": int(visits or 0),
                },
            )
        except (OSError, ValueError, RuntimeError):
            self.send_json(503, {"status": "not_ready"})

    def do_POST(self):
        if self.path != "/hit":
            self.send_json(404, {"error": "not_found"})
            return

        token = get_token()
        if token is None:
            self.send_json(503, {"error": "secret_unavailable"})
            return

        provided = self.headers.get("X-Lab-Token", "")
        if not hmac.compare_digest(
            provided.encode("utf-8"), token.encode("utf-8")
        ):
            self.send_json(401, {"error": "unauthorized"})
            return

        try:
            visits = redis_command("INCR", "lab:visits")
            self.send_json(201, {"visits": visits})
        except (OSError, ValueError, RuntimeError):
            self.send_json(503, {"error": "redis_unavailable"})


if __name__ == "__main__":
    print("API listening on 0.0.0.0:8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

**Giải thích quyết định:**

- API phải listen **0.0.0.0:8000 trong container** để gateway ở container khác gọi được.
- REDIS_HOST là tên service **redis**, không dùng IP container cố định.
- API dùng Redis RESP đơn giản qua standard library để không cần pip; production nên dùng Redis client chính thức với pooling, reconnect, TLS và auth khi cần.
- **GET /health** không ghi dữ liệu và trả 503 khi dependency lỗi.
- **POST /hit** dùng token giả qua header và **hmac.compare_digest**. Đây chỉ là demo, không phải authentication production.
- API không chủ đích in token vào logs/response, nhưng secret vẫn tồn tại trong memory của process.
- Redis **INCR** atomically tăng số nguyên; named volume không tự là backup và có thể mất nếu host hỏng.

### 9. Dockerfile dùng chung cho artifacts

Tạo **app/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid 10001 \
       --create-home --shell /usr/sbin/nologin app

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

USER 10001:10001

EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
~~~

Tạo **app/.dockerignore**:

~~~text
.git/
.env
.env.*
runtime-secrets/
secrets/
__pycache__/
*.pyc
.venv/
*.log
~~~

UID/GID **10001** giảm quyền process. **EXPOSE** là metadata, không publish host port. **.dockerignore** chỉ áp dụng trong **./app** build context; nếu đổi context thành repository root phải review lại đường loại trừ file.

Image nền **python:3.12-slim** là tag thuận tiện cho lab, không phải bảo đảm bytes bất biến; CI production nên pin digest, scan và quản lý image retention.

### 10. Nginx gateway dùng tên service thay vì IP

Tạo **nginx/default.conf**:

~~~nginx
server {
    listen 80;
    server_name _;

    # Docker embedded DNS trong network do Compose quản lý.
    resolver 127.0.0.11 valid=5s ipv6=off;

    location / {
        set $upstream api;
        proxy_pass http://$upstream:8000;

        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_connect_timeout 2s;
        proxy_read_timeout 5s;
    }
}
~~~

Nginx chạy cổng **80 trong gateway container**, dùng DNS service **api:8000** trên frontend. Việc dùng biến **$upstream** cùng resolver khiến Nginx có thể phân giải lại backend khi container API bị recreate và IP thay đổi.

Đây là HTTP lab, **không có TLS, rate limiting, authentication đầy đủ hoặc high availability**. Ở production cần ingress/TLS, header trust boundary, log redaction, security monitoring và kế hoạch khôi phục.

### 11. Compose base: chung service, networks, secrets và persistence

Tạo **compose.yaml**:

~~~yaml
services:
  redis:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    networks:
      - backend
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 4s
      timeout: 3s
      retries: 15
      start_period: 5s

  api:
    image: "${APP_IMAGE:?APP_IMAGE must be supplied}"
    environment:
      APP_ENV: "${APP_ENV:?APP_ENV must be supplied}"
      APP_REV: "${APP_REV:-unset}"
      APP_MODE: base
      REDIS_HOST: redis
      REDIS_PORT: "6379"
    secrets:
      - api_token
    depends_on:
      redis:
        condition: service_healthy
    networks:
      - backend
      - frontend
    read_only: true
    tmpfs:
      - /tmp
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 4s
      timeout: 3s
      retries: 15
      start_period: 5s

  gateway:
    image: nginx:stable-alpine
    volumes:
      - type: bind
        source: ./nginx/default.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false
    networks:
      - frontend
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test:
        - CMD-SHELL
        - "wget -q -O /dev/null http://127.0.0.1/health || exit 1"
      interval: 4s
      timeout: 3s
      retries: 15
      start_period: 5s

volumes:
  redis_data:

networks:
  frontend:
  backend:
    internal: true

secrets:
  api_token:
    file: "${TOKEN_FILE:?TOKEN_FILE must be supplied}"
~~~

**Đây là hợp đồng chung**: API cần Redis healthy, API cần secret, gateway cần API healthy; Redis lưu dữ liệu trên named volume. Không có bất kỳ trường **ports** nào trong base.

| Thành phần base | Tại sao thuộc common |
|---|---|
| Redis **redis:7-alpine** | Mọi môi trường lab cần cache/data service |
| **redis_data** named volume | Dữ liệu không nằm trong API container writable layer |
| Backend **internal: true** | Redis không cần host published port |
| API trên backend + frontend | Kết nối Redis nội bộ và gateway HTTP |
| **depends_on + healthchecks** | Thể hiện startup readiness giống nhau |
| **read_only, cap_drop, no-new-privileges** | Các ràng buộc quyền tối thiểu áp dụng chung cho API |
| Secret **api_token** | Chỉ API được cấp secret; test runner được cấp riêng trong override |
| Gateway Nginx config read-only | Reverse proxy không cần sửa cấu hình host |
| **APP_IMAGE** bắt buộc | Không âm thầm chọn image mặc định ngoài file env |

**Healthcheck của Redis và API không có nghĩa tự restart khi bị unhealthy.** Condition **service_healthy** hữu ích để chờ trong quá trình khởi động Compose, nhưng không thay thế retry/reconnect, orchestrator health automation hoặc monitoring production.

**Điểm quan trọng về secrets:** File **TOKEN_FILE** được Compose tham chiếu theo đường dẫn đã nội suy. Nếu file thiếu hoặc process không có quyền đọc, API healthcheck fail. Trong production cần quản lý owner/permissions, không sửa bằng cách chmod 777.

### 12. Dev override: build, bind đúng file và mở loopback port

Tạo **compose.dev.yaml**:

~~~yaml
services:
  api:
    build:
      context: ./app
      dockerfile: Dockerfile
    environment:
      APP_MODE: development
    volumes:
      - type: bind
        source: ./app/app.py
        target: /app/app.py
        read_only: true
        bind:
          create_host_path: false

  gateway:
    ports:
      - "127.0.0.1:${DEV_PORT:-18088}:80"
~~~

Tệp này thêm **build** và mount **chỉ một file source** để giảm phạm vi host bind; không mount toàn repository chứa .env/secrets. Mount **read_only: true** tránh ứng dụng sửa file host qua mount; vẫn phải bảo đảm source là code tin cậy.

**Python standard library server trong lab không có hot reload.** Sửa **app/app.py** trên host sẽ thay file mà container thấy, nhưng để process Python nạp lại code cần **restart/recreate API**. Không mô tả bind mount như cơ chế tự khởi động lại app.

Chỉ **gateway** được publish trên **127.0.0.1:18088**, API/Redis vẫn không publish host ports. Không đặt mapping dev vào base vì test/host có nhu cầu khác.

### 13. Test override: build và một smoke runner có exit code

Tạo **compose.test.yaml**:

~~~yaml
services:
  api:
    build:
      context: ./app
      dockerfile: Dockerfile
    environment:
      APP_MODE: integration-test

  smoke:
    image: python:3.12-slim
    networks:
      - frontend
    secrets:
      - api_token
    depends_on:
      gateway:
        condition: service_healthy
    command:
      - python
      - -c
      - |
        import json
        import urllib.request
        from pathlib import Path

        base = "http://gateway:80"
        token = Path(
            "/run/secrets/api_token"
        ).read_text(encoding="utf-8").strip()

        def request(path="/", data=None, headers=None):
            req = urllib.request.Request(
                base + path,
                data=data,
                headers=headers or {},
                method="POST" if data is not None else "GET",
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, json.load(resp)

        status, before = request("/")
        assert status == 200, (status, before)
        assert before["environment"] == "test", before
        assert before["mode"] == "integration-test", before
        assert before["revision"] == "ci-001", before

        status, updated = request(
            "/hit",
            data=b"",
            headers={"X-Lab-Token": token},
        )
        assert status == 201, (status, updated)
        assert updated["visits"] == before["visits"] + 1, updated

        status, after = request("/")
        assert status == 200, (status, after)
        assert after["visits"] == updated["visits"], after

        print("SMOKE_PASS", after["environment"], after["visits"])
~~~

**Smoke test không dùng host published port**. Container smoke gọi gateway theo **Docker service DNS** trong frontend network; nó cũng được cấp secret demo để kiểm tra POST /hit.

Khi assertions đúng, script kết thúc với exit code **0**, in **SMOKE_PASS test N** (N là bộ đếm sau increment, có thể không phải 1 nếu volume còn dữ liệu). Khi sai environment/revision/auth/Redis, test exit khác 0 và CI phải báo fail.

### 14. Host override: chỉ image, restart và port đã phê duyệt

Tạo **compose.host.yaml**:

~~~yaml
services:
  redis:
    restart: unless-stopped

  api:
    image: "${APP_IMAGE:?Host requires an approved APP_IMAGE}"
    environment:
      APP_MODE: host
    restart: unless-stopped

  gateway:
    ports:
      - "${HOST_BIND_IP:-127.0.0.1}:${HOST_PORT:-18089}:80"
    restart: unless-stopped
~~~

**Không có build, không mount app.py, không có smoke runner**. API chỉ chạy từ **APP_IMAGE** được truyền qua env file của host.

Với host demo, **HOST_BIND_IP=127.0.0.1** và **HOST_PORT=18089**. Với production có ingress TLS, gateway có thể vẫn bind loopback và được fronting bởi proxy khác. **Không chuyển thành 0.0.0.0 chỉ để debug từ laptop**; listener trên mọi interface là quyết định bảo mật cần firewall/TLS/review.

**restart: unless-stopped** giúp Docker restart container trong một số tình huống tiến trình/daemon; không làm healthcheck unhealthy tự trigger restart và không thay high availability nhiều host.

### 15. Các env files: metadata khác nhau, không chứa token

Tạo **env/dev.env**:

~~~dotenv
APP_IMAGE=envsplit-lab-api:dev
APP_ENV=development
APP_REV=dev-local
TOKEN_FILE=./runtime-secrets/lab-token.txt
DEV_PORT=18088
~~~

Tạo **env/test.env**:

~~~dotenv
APP_IMAGE=envsplit-lab-api:test
APP_ENV=test
APP_REV=ci-001
TOKEN_FILE=./runtime-secrets/lab-token.txt
~~~

Tạo **env/host.demo.env**:

~~~dotenv
APP_IMAGE=envsplit-lab-api:host-demo
APP_ENV=staging
APP_REV=host-demo-r1
TOKEN_FILE=./runtime-secrets/lab-token.txt
HOST_BIND_IP=127.0.0.1
HOST_PORT=18089
~~~

Tạo **env/host.release.env.example** làm **mẫu tài liệu**, tuyệt đối không chạy nguyên:

~~~dotenv
# Thay bằng immutable digest image đã được CI phát hành.
APP_IMAGE=registry.example.org/team/api@sha256:REPLACE_WITH_REAL_DIGEST
APP_ENV=production
APP_REV=REPLACE_WITH_REAL_RELEASE_ID

# Secret file ở deploy host, cấp quyền theo runtime UID.
TOKEN_FILE=/opt/company-stack/secrets/api_token

# Cổng loopback trong ví dụ; ingress production là quyết định riêng.
HOST_BIND_IP=127.0.0.1
HOST_PORT=18089
~~~

**registry.example.org** và chuỗi **REPLACE_WITH_REAL_DIGEST** chỉ minh họa; không có image thật để pull bằng reference đó. **APP_REV** là metadata không bí mật.

**--env-file** giúp Compose nội suy **APP_IMAGE**, **APP_ENV**, **TOKEN_FILE** và host ports khi phân tích YAML; **environment** trong service khai báo các biến được truyền vào container. **env_file** ở cấp service là một cơ chế khác, đừng nhầm hai mục đích.

**Shell environment có thể có độ ưu tiên cao hơn --env-file.** Trước khi chạy, kiểm tra terminal có APP_IMAGE/APP_ENV/DEV_PORT/HOST_PORT cũ từ project khác không; nếu có, model có thể lệch env file. Không in những biến chứa secret ra terminal để debug.

### 16. Tập lệnh cố định để tránh ghép nhầm file

Sử dụng chính xác ba kiểu lệnh, luôn từ thư mục project:

~~~bash
# DEV
docker compose -p split-dev \
  --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  config --quiet

# TEST
docker compose -p split-test-001 \
  --env-file env/test.env \
  -f compose.yaml -f compose.test.yaml \
  config --quiet

# HOST DEMO
docker compose -p split-host-demo \
  --env-file env/host.demo.env \
  -f compose.yaml -f compose.host.yaml \
  config --quiet
~~~

**Không chỉ chạy docker compose up mà không chỉ định file set** và tin Compose tự hiểu bạn muốn dev/test/host. Tên **compose.dev.yaml**, **compose.test.yaml**, **compose.host.yaml** không tự được nạp trong mọi workflow; phải chọn tường minh.

**Thứ tự -f quan trọng:** File base đứng trước, override theo môi trường đứng sau. File thứ hai bổ sung/ghi đè các trường theo quy tắc merge. Với **ports** hoặc **volumes**, đọc model thực sau merge thay vì suy từ từng file riêng lẻ.

### 17. Phân tích ba model hiệu lực

Chạy:

~~~bash
docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  config --services

docker compose -p split-test-001 --env-file env/test.env \
  -f compose.yaml -f compose.test.yaml \
  config --services

docker compose -p split-host-demo --env-file env/host.demo.env \
  -f compose.yaml -f compose.host.yaml \
  config --services
~~~

Kỳ vọng:

| File set | Services | Image API |
|---|---|---|
| Dev | api, gateway, redis | **envsplit-lab-api:dev** |
| Test | api, gateway, redis, smoke | **envsplit-lab-api:test** |
| Host demo | api, gateway, redis | **envsplit-lab-api:host-demo** |

Thứ tự services trong output có thể khác; **đối chiếu tập tên**.

Xem image references:

~~~bash
docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml config --images

docker compose -p split-test-001 --env-file env/test.env \
  -f compose.yaml -f compose.test.yaml config --images

docker compose -p split-host-demo --env-file env/host.demo.env \
  -f compose.yaml -f compose.host.yaml config --images
~~~

**config --images** kiểm tra tên image sau nội suy, không chứng minh image đã build/pull hoặc chạy được với CPU/OS của daemon.

### 18. Quan sát ports, mounts, build và secrets sau merge

Xem model đã normalize:

~~~bash
docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml config

docker compose -p split-test-001 --env-file env/test.env \
  -f compose.yaml -f compose.test.yaml config

docker compose -p split-host-demo --env-file env/host.demo.env \
  -f compose.yaml -f compose.host.yaml config
~~~

Đối chiếu:

| Thuộc tính | Dev | Test | Host |
|---|---|---|---|
| **api.build** | Có | Có | **Không** |
| **api bind ./app/app.py** | Có RO | Không | **Không** |
| **gateway.ports** | **127.0.0.1:18088:80** | **Không** | **127.0.0.1:18089:80** |
| **redis.ports** | Không | Không | Không |
| **APP_ENV** | development | test | staging |
| **APP_MODE** | development | integration-test | host |
| **smoke service** | Không | Có | Không |
| **restart: unless-stopped** | Không | Không | Có |
| **api_token source** | File lab giả | File lab giả | File lab giả (chỉ host demo) |
| **redis_data** | Named volume theo project | Named volume theo project | Named volume theo project |

**Không đăng bản docker compose config của production lên kênh công khai.** Output có thể chứa đường dẫn host, metadata và biến đã nội suy. Cấu hình có thể hợp lệ dù trỏ tới thư mục/secret nhạy cảm.

Kiểm tra profiles nếu dùng:

~~~bash
docker compose -p split-test-001 --env-file env/test.env \
  -f compose.yaml -f compose.test.yaml config --profiles
~~~

Lab **không dùng profiles**, nên thường không có profile nào được liệt kê. Service smoke xuất hiện vì file test override, **không phải vì profile**.

### 19. Validation config không thay kiểm tra runtime

**docker compose config --quiet** có thể xác nhận YAML model hợp lệ, nhưng không nhất thiết xác nhận file **TOKEN_FILE** có thật, host bind path có đúng quyền, daemon hoạt động, image có platform phù hợp hoặc cổng loopback còn trống.

Preflight bổ sung:

1. Docker context trỏ đúng daemon chưa?
2. **nginx/default.conf**, **app/app.py**, secret fake đã tồn tại và readable chưa?
3. Có shell variable đang override env files không?
4. Project names **split-dev/split-test-001/split-host-demo** có trùng với workload khác không?
5. Cổng **18088/18089** còn trống chưa?
6. Images Python/Redis/Nginx có thể pull không?
7. Named volumes có dữ liệu từ lần lab trước không?
8. Docker data-root có đủ disk/inodes không?

**Không tạo source path thiếu bằng cách hạ bảo mật.** Trường **bind.create_host_path: false** giúp tránh một số lỗi tự tạo folder, nhưng cần phiên bản Compose hỗ trợ. Hãy sửa đúng source path, không nới quyền hệ thống hoặc bind cả home directory để né lỗi.

### 20. Chạy dev stack với build và bind mount

Từ thư mục project, với **env/dev.env** và đúng hai file dev:

~~~bash
docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  up -d --build

docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  ps -a

docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  logs --tail=60 redis api gateway
~~~

Trình tự startup dự kiến:

1. Compose tạo networks **backend** và **frontend**, named volume **redis_data** cho project.
2. Redis chạy với AOF và healthcheck **redis-cli ping**.
3. Khi Redis healthy, API khởi động, đọc secret demo và kết nối Redis qua DNS.
4. API healthcheck GET **/health** trả HTTP 200.
5. Gateway khởi động, resolver nhận **api** từ Docker DNS; gateway healthcheck trả 200 qua proxy.
6. Docker publish **127.0.0.1:18088** của host đến gateway:80.

**Một vài giây đầu health có thể ở trạng thái starting**. Đừng suy ngay có lỗi chỉ vì ps chưa healthy; đọc logs và chờ trong thời gian healthcheck/retries đã khai báo. Nếu một service không healthy, xác minh secret/source mount/Redis thay vì xóa volume.

### 21. Kiểm chứng dev bằng HTTP và Redis

Trên **chính Docker host** đang chạy project (Linux/macOS shell có curl):

~~~bash
curl -i http://127.0.0.1:18088/health
curl -fsS http://127.0.0.1:18088/
~~~

Kỳ vọng trạng thái HTTP **200** và JSON của GET / tương tự:

~~~json
{
  "status": "ok",
  "environment": "development",
  "mode": "development",
  "revision": "dev-local",
  "visits": 0
}
~~~

**visits=0** chỉ là lần đầu trên volume Redis sạch. Nếu bạn đã chạy lab trước đó với cùng project, nó có thể lớn hơn. Không reset volume chỉ vì counter khác 0.

Tăng counter qua token giả:

~~~bash
curl -i -X POST \
  -H "X-Lab-Token: training-token-not-secret" \
  http://127.0.0.1:18088/hit

curl -fsS http://127.0.0.1:18088/
~~~

Dự kiến POST trả **201** và **visits** tăng thêm đúng 1.

**Không đưa token production vào argument shell/history hoặc curl verbose logs theo mẫu này.** Chuỗi được dùng trong lab là fake, không mang quyền thật.

Xác minh Redis trong container:

~~~bash
docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  exec redis redis-cli GET lab:visits
~~~

Kết quả là số đếm đang có, ví dụ **1** sau một POST từ volume mới. API không publish cổng 8000; Docker gateway và API giao tiếp qua service DNS.

Trên PowerShell, có thể dùng:

~~~powershell
Invoke-RestMethod -Uri http://127.0.0.1:18088/
Invoke-RestMethod -Uri http://127.0.0.1:18088/health
~~~

Để kiểm tra POST giả trên PowerShell:

~~~powershell
Invoke-RestMethod -Uri http://127.0.0.1:18088/hit -Method Post -Headers @{"X-Lab-Token"="training-token-not-secret"}
~~~

PowerShell trên một số hệ thống dùng alias **curl** cho lệnh khác; vì vậy không giả định flags **curl -fsS** của POSIX hoạt động giống hệt.

### 22. Kiểm tra tác động của source bind trong dev

Trong **compose.dev.yaml**, API mount duy nhất **./app/app.py** RO vào **/app/app.py**. Hệ quả:

- Sửa code Python trên host sẽ thay nội dung file mà container đọc được tại đường mount.
- **Process đã khởi động không tự reload code**, vì bài dùng Python **http.server** không có file watcher.
- Nếu bạn chỉ sửa nội dung **app.py** mà không thay Dockerfile hoặc môi trường container, có thể restart service API để process nạp lại file:

~~~bash
docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  restart api
~~~

Sau restart, gateway có thể tạm trả 502/503 cho tới khi API lại ready; kiểm tra logs/health. **restart** không tự rebuild image, không áp dụng thay đổi ports/volumes/environment trong Compose model. Nếu đổi Dockerfile, dependencies hoặc cấu hình runtime, dùng quy trình **build/up** phù hợp.

**Không cần bind cả repository** vào API để chứng minh dev workflow. Bind hẹp giảm rủi ro lộ **.env, secrets, SSH keys** hoặc tạo xung đột dependency trên host.

### 23. Kiểm tra Redis persistence mà không xóa volume

Sau khi đã tăng **lab:visits** ở dev, recreate riêng API:

~~~bash
docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  up -d --no-deps --force-recreate api
~~~

Dùng **--no-deps** khi Redis đang chạy và healthy; thao tác này không nên làm tùy tiện trong sự cố dependency. Sau khi API và gateway sẵn sàng, gọi:

~~~bash
curl -fsS http://127.0.0.1:18088/
~~~

Kỳ vọng **visits** giữ nguyên như trước khi recreate API, vì dữ liệu nằm trong Redis volume, không nằm trong writable layer của API.

Đây là minh họa **persistence qua recreate**, **không phải backup**. Nếu xóa volume, hỏng host disk hoặc dữ liệu bị ghi đè, counter vẫn có thể mất. Với database thật cần backup/off-host và restore drill; không dùng ví dụ Redis counter để suy rằng sản phẩm đã có disaster recovery.

### 24. Chạy test project không publish host port

Test sử dụng **split-test-001** và file set hoàn toàn riêng. Có thể chạy đồng thời dev/test trên cùng daemon do project names khác nhau, nhưng vẫn chia sẻ **CPU/RAM/disk**, image cache và quyền Docker daemon.

~~~bash
docker compose -p split-test-001 --env-file env/test.env \
  -f compose.yaml -f compose.test.yaml \
  up --build --exit-code-from smoke
~~~

**--exit-code-from smoke** làm Compose trả mã thoát của service smoke; trong workflow này, các containers liên quan được dừng khi smoke kết thúc. **Việc API/Redis/gateway dừng sau one-shot test không tự là thất bại**. Điều cần kiểm tra:

- Smoke thực hiện request tới **http://gateway:80/**, không cần host port.
- APP_ENV trả **test**, APP_MODE là **integration-test**, APP_REV là **ci-001**.
- **POST /hit** làm visits tăng đúng 1.
- Service **smoke** in **SMOKE_PASS test N** và exit code **0**.
- Nếu assertion fail, command nhận exit code khác 0 và CI phải báo lỗi.

Dùng logs khi cần chẩn đoán:

~~~bash
docker compose -p split-test-001 --env-file env/test.env \
  -f compose.yaml -f compose.test.yaml \
  ps -a

docker compose -p split-test-001 --env-file env/test.env \
  -f compose.yaml -f compose.test.yaml \
  logs --tail=100
~~~

**Không dùng || true sau lệnh up trong CI**: điều đó có thể biến lỗi smoke thành trạng thái xanh giả. Khi thu logs/cleanup, phải lưu và trả lại exit code gốc.

### 25. Vì sao CI test độc lập với host ports?

Smoke container có network **frontend**, vì vậy nó gọi **gateway:80** bằng Docker DNS. Nếu dùng HTTP request từ host tới **127.0.0.1:18088**, CI sẽ phụ thuộc vào việc host port đó rảnh và mapping dev đã bật.

Trong test model không có **ports** ở API/gateway/Redis, giúp:

1. Tránh trùng host port giữa nhiều CI jobs.
2. Giảm khả năng vô tình expose test backend.
3. Kiểm tra thật sự network-to-network giữa services.
4. Dùng lại model trên nhiều runner có địa chỉ host khác nhau.
5. Dễ áp dụng một project name riêng cho từng run.

**Không có published ports không có nghĩa test container hoàn toàn bị chặn internet egress.** Bảo mật CI cần thêm runner isolation, network policy, registry credentials scope và tránh cho code PR không tin cậy quyền Docker Engine production.

### 26. Dọn một lần test không làm mất dev data

Sau khi xem logs, dừng project test:

~~~bash
docker compose -p split-test-001 --env-file env/test.env \
  -f compose.yaml -f compose.test.yaml \
  down
~~~

Lệnh này mặc định giữ named volume Redis của project **split-test-001**. Dev volume của **split-dev** là một named volume khác, vì Compose đặt tên resources theo project. Tuy nhiên **project name không phải security boundary** đối với người có full Docker API.

Đối với CI ephemeral và **project name duy nhất**, pipeline có thể dọn cả disposable volumes sau test bằng **down --volumes**, nhưng chỉ khi chắc data test có thể xóa. Bài học local dùng **down** để mặc định bảo toàn dữ liệu.

### 27. Host demo: tạo artifact sẵn, không build trong Compose host

Bài host-demo mô phỏng tách **build phase** khỏi **deploy phase**. Trên cùng Docker daemon lab, build image một lần **trước khi chạy lệnh host deployment**:

~~~bash
docker build -t envsplit-lab-api:host-demo ./app
~~~

Kiểm tra local artifact:

~~~bash
docker image inspect envsplit-lab-api:host-demo \
  --format '{{.Id}} {{.Os}}/{{.Architecture}}'

docker image inspect envsplit-lab-api:host-demo \
  --format '{{.Config.User}}'
~~~

Kỳ vọng image tồn tại, có OS/architecture tương thích và **Config.User=10001:10001**. Trong tình huống thực tế, image này thường được CI build/push, còn host deploy **pull image được phê duyệt** từ registry.

Tại host-demo, **không chạy docker compose build** và không thêm build vào **compose.host.yaml**. Dù source folder còn ở repository lab, model host **không dùng source build/bind cho API**.

### 28. Host demo: deploy image-only với restart policy

Chạy preflight lần cuối:

~~~bash
docker compose -p split-host-demo --env-file env/host.demo.env \
  -f compose.yaml -f compose.host.yaml \
  config --quiet

docker compose -p split-host-demo --env-file env/host.demo.env \
  -f compose.yaml -f compose.host.yaml \
  config --images
~~~

Xác minh image API là **envsplit-lab-api:host-demo** và model **không có api.build**. Sau đó:

~~~bash
docker compose -p split-host-demo --env-file env/host.demo.env \
  -f compose.yaml -f compose.host.yaml \
  up -d --no-build

docker compose -p split-host-demo --env-file env/host.demo.env \
  -f compose.yaml -f compose.host.yaml \
  ps -a

docker compose -p split-host-demo --env-file env/host.demo.env \
  -f compose.yaml -f compose.host.yaml \
  logs --tail=80 redis api gateway
~~~

**Lệnh up --no-build không tạo ra image API**. Nếu thiếu image local, Docker có thể tìm cách pull theo image reference/pull policy và thất bại. Trong host demo, vì image API đã được build trước, không cần registry riêng để tạo API container; Redis/Nginx có thể phải pull public images ở lần đầu.

Kỳ vọng: Redis và API healthy; gateway healthy; chỉ gateway publish **127.0.0.1:18089:80**; tất cả ba services có **restart: unless-stopped**.

### 29. Smoke test host-demo và phân biệt APP_ENV với APP_MODE

Trên Docker host:

~~~bash
curl -i http://127.0.0.1:18089/health
curl -fsS http://127.0.0.1:18089/
~~~

Phản hồi minh họa:

~~~json
{
  "status": "ok",
  "environment": "staging",
  "mode": "host",
  "revision": "host-demo-r1",
  "visits": 0
}
~~~

**APP_ENV=staging** là nhãn môi trường do env file cung cấp, **APP_MODE=host** do host override khai báo. Hai giá trị không mâu thuẫn: một giá trị mô tả môi trường, một giá trị mô tả cách chạy.

Nếu bạn đã dùng project **split-host-demo** trước đó, visits có thể không bằng 0 do named volume Redis tồn tại. Đừng dùng số này làm bằng chứng image mới/cũ; phải kiểm tra **image ID** và revision metadata.

Có thể tăng visits bằng **token fake** qua cổng host-demo nếu muốn thực hành persistence:

~~~bash
curl -i -X POST \
  -H "X-Lab-Token: training-token-not-secret" \
  http://127.0.0.1:18089/hit
~~~

**Không dùng API demo này như dịch vụ public production.** Nó thiếu TLS, identity management, rate limiting, audit và nhiều biện pháp cần cho ứng dụng thật.

### 30. Xác minh host container chạy đúng image artifact

Lấy ID API:

~~~bash
docker compose -p split-host-demo --env-file env/host.demo.env \
  -f compose.yaml -f compose.host.yaml \
  ps -q api
~~~

Thay **CONTAINER_ID** bằng ID thực, rồi kiểm tra:

~~~bash
docker inspect --format '{{.Config.Image}}' CONTAINER_ID
docker inspect --format '{{.Image}}' CONTAINER_ID
docker inspect --format '{{.State.Status}}' CONTAINER_ID
docker inspect --format '{{.State.Health.Status}}' CONTAINER_ID
~~~

**.Config.Image** thể hiện reference đã yêu cầu khi tạo container; **.Image** thể hiện image ID thực. Nếu image được pull từ registry, **RepoDigests** và release record giúp xác minh digest; local image chưa push có thể không có RepoDigests tương ứng.

**Container running/healthy không chứng minh release đúng nếu chỉ nhìn tag mutable.** Trong deployment thật nên pin digest, ghi commit, image ID, version endpoint và thời điểm deploy. Việc build source lại trên host ở mỗi lần deploy sẽ phá ranh giới artifact đã được CI test.

### 31. Những điểm chung và khác nhau sau ba lượt chạy

| Bằng chứng | Dev | Test | Host demo |
|---|---|---|---|
| Source dùng ở runtime | **app.py bind RO** | Image build từ source | Chỉ image đã build sẵn |
| API image tag | **:dev** | **:test** | **:host-demo** |
| External host port | **18088** | **Không có** | **18089** |
| Redis và secret | Cùng definition base | Cùng definition base | Cùng definition base |
| APP_ENV | development | test | staging |
| APP_MODE | development | integration-test | host |
| Test mechanism | curl/manual | **one-shot smoke exit code** | curl/monitoring |
| Restart policy | Không đặt | Không đặt | unless-stopped |
| Named volume | Project split-dev | Project split-test-001 | Project split-host-demo |
| Cleanup | down giữ volume | down hoặc disposable CI cleanup có kiểm soát | down giữ volume |

**Cùng base không có nghĩa các môi trường dùng chung volume vật lý.** Mỗi Compose project tạo network/volume theo tên riêng trừ khi cố ý khai báo external resource; các projects vẫn chia sẻ Docker Engine và host capacity.

**Điểm cốt lõi:** Người học kiểm soát khác biệt bằng **file set có chủ đích**, không bằng việc để dev config tự trôi sang CI/host.

### 32. Chuyển host-demo thành một quy trình triển khai thật

Trong **host demo**, image đã build sẵn ở local Docker Engine. Với host thật, phải thêm một **registry promotion stage** và chỉ mang những artifacts cần thiết tới deploy host.

~~~mermaid
flowchart LR
    S["Git source và commit"] --> CI["CI: build/test/scan"]
    CI --> Image["Image được tag và xác định digest"]
    Image --> Reg["Private registry"]
    Reg -->|"Host pull bằng deploy identity"| Host["Docker host"]
    Files["compose.yaml + compose.host.yaml + nginx config + env release"] --> Host
    Secret["Host secret provider"] --> Host
    Host --> Health["Compose up + health/smoke"]
    Health --> Record["Ghi release record và rollback point"]
~~~

**Trên CI build/publish identity** (ví dụ cú pháp, chỉ chạy khi có registry và quyền thật):

~~~bash
APP_IMAGE="registry.example.org/team/envsplit-api:release-abc123"

docker build -t "$APP_IMAGE" ./app
docker push "$APP_IMAGE"
docker image inspect "$APP_IMAGE" --format '{{json .RepoDigests}}'
~~~

Địa chỉ **registry.example.org** là placeholder; việc push thành công chưa đủ để xác định digest/manifest có trên đúng registry và đúng platform. Trên CI thực tế cần test, artifact signing/provenance, scanning, pin base image, ghi commit và build metadata.

Nếu host có CPU **arm64** nhưng CI chỉ phát hành image **linux/amd64**, deployment có thể lỗi manifest hoặc chạy emulation không mong muốn. Release pipeline phải xuất các platform đã được hỗ trợ và test.

### 33. Deploy host không cần source app hoặc build tools

Một host release thật chỉ cần các resources cần cho runtime:

~~~text
/opt/company-stack/
├── compose.yaml
├── compose.host.yaml
├── nginx/
│   └── default.conf
├── env/
│   └── host.release.env
└── secrets/
    └── api_token
~~~

Đây là sơ đồ **tham khảo**, không phải đường dẫn file đang tồn tại. File **env/host.release.env** được tạo từ template sau khi điền đúng image digest và release metadata; đừng commit raw credentials.

**API source và Dockerfile không bắt buộc nằm trên host** vì host override không chứa **build** hoặc bind **app/app.py**. Tuy nhiên host vẫn phải có **nginx/default.conf** mà base đang bind, hoặc phải thay nó bằng một image/config deployment đã được đóng gói.

Với registry private, deploy identity cần credentials chỉ có quyền **pull**. Trên shell POSIX, ví dụ login sau khi secret store đã cấp biến:

~~~bash
printf '%s' "$REGISTRY_TOKEN" |
  docker login "$REGISTRY_HOST" \
    --username "$REGISTRY_USER" \
    --password-stdin
~~~

**--password-stdin** tránh đặt token trực tiếp trong đối số password; không làm environment, logs hoặc credential store tự an toàn. Registry credentials không nên được mount vào API container. **Docker daemon access** của deploy identity cũng rất mạnh, cần được bảo vệ riêng, nhất là rootful host.

**TOKEN_FILE** là application secret source, khác với token registry. Bảo vệ file secret ở host, UID/GID/mode phù hợp service user và rotation theo chính sách. File-backed secrets có thể vẫn được bind từ host; không đưa chúng vào image layer.

### 34. Quy trình pull/up image digest trên deploy host

Khi **env/host.release.env** đã chứa image digest **hợp lệ, có thật** cùng APP_ENV/APP_REV/TOKEN_FILE/HOST_BIND_IP/HOST_PORT, thực hiện preflight:

~~~bash
docker context show
docker version
docker compose version

docker compose -p company-prod \
  --env-file env/host.release.env \
  -f compose.yaml -f compose.host.yaml \
  config --quiet

docker compose -p company-prod \
  --env-file env/host.release.env \
  -f compose.yaml -f compose.host.yaml \
  config --images
~~~

**company-prod** chỉ là project name minh họa; phải dùng tên thật và xác minh daemon target. Nếu file env vẫn có giá trị **REPLACE_WITH_REAL_DIGEST**, không tiếp tục.

Sau khi image đã được test/scanned và dữ liệu được bảo vệ theo runbook:

~~~bash
docker compose -p company-prod \
  --env-file env/host.release.env \
  -f compose.yaml -f compose.host.yaml \
  pull

docker compose -p company-prod \
  --env-file env/host.release.env \
  -f compose.yaml -f compose.host.yaml \
  up -d --no-build

docker compose -p company-prod \
  --env-file env/host.release.env \
  -f compose.yaml -f compose.host.yaml \
  ps -a

docker compose -p company-prod \
  --env-file env/host.release.env \
  -f compose.yaml -f compose.host.yaml \
  logs --tail=80 api gateway redis
~~~

**Không chạy nguyên đoạn trên một máy production không được phê duyệt.** Đây là runbook mẫu; phải có change approval, backup, firewall, TLS, secret management, monitoring và image compatibility thực tế.

Đối với production, nên pin **digest của mọi image quan trọng**, không chỉ API; Redis/Nginx dùng floating tags trong lab để dễ chạy. Dùng **pull** trước **up** giúp biết rõ thời điểm tải artifacts. Nếu registry gián đoạn, containers đang chạy có thể vẫn hoạt động, nhưng deployment/recreate mới có thể thất bại.

**up -d --no-build không tự chứng minh release đang chạy đúng digest**; sau đó inspect image ID, config, endpoint version và metrics. Nếu image tag mutable, release record phải lưu immutable digest.

### 35. Trước khi mở port host ra Internet

Trong **compose.host.yaml** lab, gateway bind loopback. Một host muốn nhận traffic công khai cần thiết kế ingress riêng:

1. DNS và domain thật, xác minh quyền quản lý record.
2. TLS/HTTPS và certificate provisioning/renewal.
3. Firewall, cloud security group và chỉ published port cần thiết.
4. Authentication/authorization, request/response limits, rate limiting khi phù hợp.
5. Security headers và trusted reverse proxy forwarding đúng mô hình.
6. Không publish Redis backend 6379 hay Docker Engine API.
7. Metrics, logs, alert, backup/restore, incident contact và runbook.
8. Kế hoạch bảo trì hoặc lưu lượng khi ứng dụng recreate/restart.

**Không thay HOST_BIND_IP bằng 0.0.0.0 chỉ vì muốn gọi từ laptop khác**. Có thể dùng SSH tunnel hoặc VPN khi được cho phép để kiểm tra loopback từ remote host:

~~~bash
ssh -L 18089:127.0.0.1:18089 deployer@your-host.example
~~~

Đường dẫn và identity chỉ minh họa; SSH host key phải được xác minh. Khi có tunnel, laptop gọi local **http://127.0.0.1:18089** nhưng kết nối đi tới loopback trên host đích.

### 36. Tách nhãn môi trường khỏi release artifact

Trong ba env files:

| Môi trường | APP_ENV | APP_MODE | APP_REV | APP_IMAGE |
|---|---|---|---|---|
| Dev | development | development | dev-local | local :dev |
| Test | test | integration-test | ci-001 | local :test |
| Host demo | staging | host | host-demo-r1 | local :host-demo |
| Production mẫu | production | host | release được duyệt | registry digest thực |

**APP_ENV** biểu thị môi trường, **APP_MODE** thể hiện cách chạy do override khai báo, **APP_REV** là metadata. **APP_IMAGE** mới xác định artifact code đang chạy. Không đánh đồng APP_REV với image bytes nếu nó chỉ là chuỗi environment không được liên kết bằng build/release record.

Nếu muốn cùng một image artifact được promotion từ CI sang staging/production, image phải hỗ trợ cấu hình runtime qua environment/secrets mà **không rebuild chỉ để đổi APP_ENV**. Đây là lợi thế quan trọng của image promotion: bản chạy production có thể là đúng binary đã được test.

### 37. GitHub Actions minh họa: validate cả ba models trước test

Một workflow mẫu dùng runner Linux với Docker Engine/Compose đã được cài và được phép dùng. Đây là **ví dụ trong tài liệu**, không phải một file CI được worker tạo.

~~~yaml
name: compose-environment-contract

on:
  pull_request:
  push:

jobs:
  integration:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Show tooling
        run: |
          docker --version
          docker version
          docker compose version
          docker context show

      - name: Prepare fake secret for isolated CI
        shell: bash
        run: |
          mkdir -p runtime-secrets
          printf '%s\n' 'training-token-not-secret' > runtime-secrets/lab-token.txt
          chmod 644 runtime-secrets/lab-token.txt

      - name: Validate dev, test and host models
        shell: bash
        run: |
          set -euo pipefail
          docker compose -p check-dev \
            --env-file env/dev.env \
            -f compose.yaml -f compose.dev.yaml config --quiet
          docker compose -p check-test \
            --env-file env/test.env \
            -f compose.yaml -f compose.test.yaml config --quiet
          docker compose -p check-host \
            --env-file env/host.demo.env \
            -f compose.yaml -f compose.host.yaml config --quiet

      - name: Integration test with isolated project
        shell: bash
        run: |
          set -euo pipefail
          project="split-ci-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"

          cleanup() {
            status=$?
            docker compose -p "$project" \
              --env-file env/test.env \
              -f compose.yaml -f compose.test.yaml \
              logs --tail=100 || true
            docker compose -p "$project" \
              --env-file env/test.env \
              -f compose.yaml -f compose.test.yaml \
              down --volumes --remove-orphans || true
            exit "$status"
          }
          trap cleanup EXIT

          docker compose -p "$project" \
            --env-file env/test.env \
            -f compose.yaml -f compose.test.yaml \
            up --build --exit-code-from smoke
~~~

**Lưu ý với workflow ví dụ:**

- **ubuntu-latest** có thể cập nhật Docker/Compose versions theo thời gian. Trong CI production, cần pin/kiểm soát toolchain và support matrix; **in version ra log không đồng nghĩa đã pin**.
- **actions/checkout@v4** là ví dụ phụ thuộc workflow, không khẳng định bản mới nhất; policy có thể yêu cầu pin action theo commit SHA được review.
- **Trước khi tin cậy pull request từ bên ngoài**, xem chính sách quyền GitHub token, secrets exposure và runner isolation. Không cho code PR không tin cậy quyền Docker daemon production hoặc dùng self-hosted runner chung với workloads nhạy cảm.
- **down --volumes** ở đây chỉ chấp nhận vì project name có **run ID** riêng và dữ liệu Redis là **disposable**. Đừng dùng cleanup tương tự trên production database.
- **trap cleanup EXIT** giữ exit code gốc của lệnh test, thu logs best-effort rồi dọn project. Lỗi smoke vẫn làm job fail.
- Kiểm tra cả ba **config --quiet** đảm bảo schema/merge hợp lệ nhưng chưa bảo đảm host deploy thiếu/đủ artifact; host release cần smoke riêng trên staging/production.
- Dù workflow có secret giả, **không tự in docker compose config đầy đủ nếu file chứa secrets thật**; model có thể hiển thị thông tin nội suy/host paths.

### 38. Những kiểm soát CI quan trọng hơn “test xanh”

| Kiểm soát | Vì sao cần | Bằng chứng |
|---|---|---|
| Toolchain Compose được kiểm soát | Tránh parser drift | Version đã duyệt, CI test matrix |
| Test isolated project name | Tránh đụng network/volume của job khác | Project theo run ID |
| Không publish host ports | Giảm xung đột và bề mặt mạng | Effective test config |
| Không inject production secrets | PR test code có thể không tin cậy | Fake fixtures, scoped CI permissions |
| Smoke **exit code** thật | Job phải fail khi assertion sai | --exit-code-from smoke |
| Cleanup giữ exit status | Không báo success khi test fail | trap status rồi return/exit |
| Không xóa shared volumes | Dữ liệu cần được bảo vệ | Disposable test-only project |
| Image artifacts được quản lý | Build local không tự là release | Registry digest, scanning/provenance |
| Host deployment có approval | CI xanh chưa là quyền deploy production | Release gate, audit và rollback |

**CI integration test không thay staging smoke và production readiness checks.** Engine, architecture, permissions, firewall, secret files và storage có thể khác giữa CI và deploy host.

### 39. Release rollback và dữ liệu không phải cùng một thao tác

Với host production, thay APP_IMAGE từ digest v2 về digest v1 rồi chạy **up -d --no-build** có thể recreate API container với image cũ. Nhưng **Redis named volume** hoặc PostgreSQL volume không tự được restore theo image.

| Hành động | Container/image | Named volume/database |
|---|---|---|
| **docker compose restart api** | Restart container hiện có | Không đổi schema/data |
| **docker compose up -d** sau đổi image/config | Có thể recreate API theo model mới | Volume vẫn là volume cũ |
| **docker compose down** | Dừng/xóa containers/network | Named volume mặc định được giữ |
| **docker compose down --volumes** | Dừng/xóa resources | Có thể xóa named volumes của project |
| **Rollback APP_IMAGE** | API quay release code | Không undo Redis writes/DB migration |
| **Restore database từ backup** | Không tự đổi image API | Khôi phục dữ liệu về backup point, có thể mất writes mới |

Nếu database migration đã thay schema không tương thích app cũ, **rollback image v1 không đủ**. Khi đó cân nhắc hotfix/fix-forward, data repair hoặc restore/PITR có kiểm soát. Cần **RPO/RTO, backup và restore drill**, không dùng **down -v** như quy trình rollback.

### 40. Chính sách dọn và backup theo môi trường

| Môi trường | Cleanup | Data handling |
|---|---|---|
| Dev | **down**, mặc định giữ volume | Nhà phát triển quyết định seed/reset có chủ đích |
| Test local | **down**, có thể giữ volume để debug | Đừng nhầm data cũ với test mới |
| Test CI ephemeral | **down --volumes** khi project riêng, disposable | Không chia sẻ volume với prod |
| Host demo | **down**, giữ volume | Counter lab vẫn tồn tại nếu chạy lại |
| Staging | Cleanup theo runbook/chủ sở hữu dữ liệu | Backup/restore trước test destructive |
| Production | Không tự dọn volume khi deploy | Backup off-host, RPO/RTO, restore drill, retention |

**Named volume không phải bản sao lưu.** Nó có thể tồn tại sau recreate/down nhưng không bảo vệ trước mất host hoặc disk corruption. Khi cần chuyển từ một Compose project name sang tên khác, volume names có thể thay đổi, khiến ứng dụng thấy dữ liệu “mất” dù volume cũ còn ở daemon.

### 41. Quy trình trước một lần deploy host thật

~~~text
A. Identity:
   - Đúng host, Docker context, operator và project

B. Infrastructure:
   - Engine/Compose version, CPU arch, RAM, disk, DNS/registry

C. Release:
   - Image digest đã duyệt, tests, scanning, retention

D. Compose:
   - Đúng -f order, --env-file, APP_IMAGE, ports, source paths

E. Security:
   - Không có docker.sock, secret đúng scope, TLS/firewall

F. Data:
   - Volume mapping, backup ID, restore plan, schema compatibility

G. Deploy:
   - Pull trước, up -d --no-build, không build trên host

H. Validate:
   - ps, health/logs, route smoke, image IDs/revision

I. Observe:
   - Error rate, latency, restarts, disk và rollback window

J. Record:
   - Ai deploy, host, time UTC, digest, result, incident contact
~~~

Không dùng một lệnh **config --quiet** làm toàn bộ “go/no-go”: model hợp lệ vẫn có thể chứa image sai platform, host port đã chiếm hoặc thiếu quyền secret. Vận hành production cần kết hợp **static model checks + runtime smoke + dữ liệu/recovery review**.

### 42. Mini-incident A: dev thay source nhưng vẫn thấy code cũ

**Hiện tượng:** Người học sửa file **app/app.py** và thấy file đã thay đổi trong editor, nhưng GET / ở host vẫn trả response cũ.

**Nguyên nhân thường gặp:**

1. Python process đã nạp code lúc start, không có watcher/hot reload.
2. Dev override chưa được ghép, nên API đang chạy từ image thay vì source bind.
3. Người học đang gọi port **18089** của host-demo thay vì **18088** của dev.
4. Docker context/project name đang trỏ một daemon hoặc stack khác.

**Chẩn đoán:**

~~~bash
docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml config

docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml ps -a

docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml restart api
~~~

Chỉ restart API sau khi xác nhận **dev project** và **source bind**. Nếu thay **Dockerfile hoặc dependencies**, chạy lại build/up, không coi restart là cách áp dụng image mới.

### 43. Mini-incident B: Redis dừng làm healthcheck fail

**Thực hành chỉ trên split-dev disposable lab**, không thực hiện với Redis production. Dừng Redis rồi kiểm tra ứng dụng:

~~~bash
docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  stop redis

curl -i http://127.0.0.1:18088/health
~~~

Kỳ vọng một trạng thái không ready như **HTTP 503** từ API qua gateway, hoặc lỗi upstream tạm thời nếu proxy/backend đang thay đổi trạng thái. API process có thể vẫn **running** dù healthcheck **unhealthy**: Docker không tự restart chỉ vì Redis PING thất bại.

Khởi động lại Redis:

~~~bash
docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  start redis
~~~

Sau khi Redis healthy, gọi lại **/health** và **/**. Redis AOF và named volume giúp counter có thể còn sau restart; điều đó không bảo đảm backup/HA.

**Bài học:** Healthcheck, restart policy, depends_on và retry của ứng dụng giải quyết các vấn đề khác nhau. **depends_on: service_healthy** hỗ trợ thứ tự startup, không liên tục dừng/recreate API khi Redis mất kết nối.

### 44. Mini-incident C: bản test vô tình mở host port

Giả sử CI script nhầm thêm **compose.dev.yaml** vào file set:

~~~bash
# Chỉ dùng để đọc cấu hình, KHÔNG up trong tình huống này.
docker compose -p inspect-wrong \
  --env-file env/test.env \
  -f compose.yaml -f compose.test.yaml -f compose.dev.yaml \
  config
~~~

Có thể xuất hiện **gateway.ports** từ dev override dù đây là test project. Điều này rất nguy hiểm với CI runner dùng chung: host port có thể bị chiếm, hoặc test service bị mở ngoài phạm vi cần thiết.

**Cách sửa:** CI phải dùng duy nhất **compose.yaml + compose.test.yaml** và env/test.env; kiểm tra effective ports như một policy gate trước up. **Không dùng một env variable để tắt tạm host port nếu vẫn ghép nhầm file** mà chưa hiểu merge semantics.

### 45. Mini-incident D: sai file secret hoặc quyền UID

**Triệu chứng:** Docker daemon có thể tạo container nhưng API unhealthy, gateway không sẵn sàng; logs/health cho thấy secret không đọc được.

**Cần kiểm tra:**

- **TOKEN_FILE** sau nội suy có trỏ đúng đường dẫn trong project/host thật không?
- File nguồn tồn tại trước Compose up chưa, có bị rename hoặc thiếu trên remote host không?
- File có permission phù hợp với user **10001** trong container không?
- Có đang sử dụng rootless Docker, Docker Desktop file sharing hoặc user namespace khiến UID mapping khác không?
- Môi trường dùng demo fake token hay đã thay bằng secret manager hợp lệ?
- Có lệnh/config nào vô tình in token vào logs không?

**Không sửa bằng cách cho API chạy privileged hoặc chmod 777 mọi secrets.** Với lab chỉ dùng file fake, bạn có thể điều chỉnh quyền đúng file giả hoặc tạo lại file mẫu. Với production phải chọn cơ chế secret provisioning phù hợp, kiểm thử non-root access và giữ least privilege.

### 46. Mini-incident E: host dùng nhầm image hoặc không có image

**Tình huống:** Host file set đúng nhưng **APP_IMAGE** đã nội suy thành **envsplit-lab-api:dev** hoặc một tag release không tồn tại.

Phép kiểm tra không tạo container:

~~~bash
docker compose -p split-host-demo --env-file env/host.demo.env \
  -f compose.yaml -f compose.host.yaml \
  config --images
~~~

Kỳ vọng API là **envsplit-lab-api:host-demo** trong demo. Nếu ảnh khác, kiểm tra env file và shell variables; **đừng chạy up -d để xem thử** trên một daemon dùng chung.

Với host production, kiểm tra **registry hostname, image digest, platform, credentials và image retention**. Nếu host thiếu artifact, **docker compose pull** có thể thất bại; đừng tự biến host production thành nơi build source chỉ để bỏ qua registry issue.

### 47. Mini-incident F: đổi project name và “mất” dữ liệu

Dev đã dùng project **split-dev** và Redis named volume tương ứng. Nếu người vận hành đổi sang **split-dev2**, Compose tạo namespace resources khác. API có thể thấy visits=0 dù volume của split-dev vẫn tồn tại trong daemon.

**Đó không nhất thiết là database corruption hoặc việc Docker tự xóa dữ liệu.** Kiểm tra project name, volume labels/names và mount thực tế trước khi làm bất kỳ thao tác restore nào.

Các lệnh quan sát:

~~~bash
docker volume ls

docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  ps -a
~~~

**Không dùng docker volume rm hoặc down -v để “sửa” sai project name.** Khi đổi project thực tế, cần kế hoạch migration dữ liệu/backup, hoặc cấu hình volumes có chủ đích với quyền hạn và naming rõ ràng.

### 48. Bảng xử lý sự cố tích hợp

| Hiện tượng | Lớp xảy ra lỗi | Bước xử lý |
|---|---|---|
| **docker compose** không được nhận diện | Tooling | Cài/kiểm tra Compose v2 plugin |
| **Cannot connect to Docker daemon** | Engine/context/quyền | docker version/info/context, không chmod 666 socket |
| **config --quiet** lỗi | YAML/merge/interpolation | Kiểm tra -f order, env file, key được hỗ trợ |
| Host config có **api.build** | File set ghép sai | Chỉ base + host override; kiểm tra config |
| Test config có host port | Đã ghép dev override | Bỏ dev override khỏi test |
| APP_IMAGE sai | Shell env override, env file sai | config --images, release record |
| **No matching manifest** | Registry/architecture | Kiểm tra image platform amd64/arm64 |
| **Unauthorized** khi pull | Registry credentials/RBAC | Login an toàn, đúng pull scope |
| **no space left on device** | Docker data-root/capacity | df/docker system df; cleanup có kiểm soát |
| **port is already allocated** | Host binding | Host listeners, project khác, chọn đúng port |
| **bind source path does not exist** | File set/working dir | Kiểm tra Nginx config và source, không tạo path mù |
| API health 503 vì secret | Secrets/UID/GID | Kiểm tra TOKEN_FILE và file permissions |
| API health 503 vì Redis | Dependency/network | Redis PING, logs, DNS/backend network |
| Gateway 502/504 | Proxy/backend readiness | Logs gateway/API, resolver, healthchecks |
| Test smoke exit nonzero | Integration assertion | Logs smoke, APP_ENV/mode/revision, POST |
| Test kết thúc và service stopped | One-shot semantics | Xem exit code của smoke, không kết luận theo stopped |
| GET / báo visits cũ | Named volume được giữ | Đây có thể là persistence mong đợi |
| Host sau up vẫn image cũ | Model/image/config chưa thay hoặc recreate chưa xảy ra | Inspect image ID và release digest |
| **docker compose restart** không đổi APP_REV | Restart không áp dụng env/config mới | Dùng up -d để recreate theo thay đổi |
| Dùng down -v làm mất data | Destructive cleanup | Backup/restore theo runbook, không dùng làm reset mặc định |
| API chạy ở host nhưng không truy cập từ laptop | Loopback thuộc Docker host | SSH tunnel/VPN/ingress hợp lệ, không mở port tùy tiện |
| Dev chạy được, CI fail path case | Filesystem sharing/case sensitivity | Sửa tên source/target, kiểm tra Git checkout |
| Running nhưng unhealthy | Health và process state khác nhau | Kiểm tra dependency thay vì chỉ restart liên tục |

**Thứ tự chẩn đoán tối thiểu:** context → version/quyền Engine → file set/env/image refs → model config → build/pull → ps/logs/health → network/ports → dữ liệu và release identity. Chỉ sau đó mới xem xét recreate/rollback/restore.

### 49. Sơ đồ quyết định khi cấu hình chạy khác dự kiến

~~~mermaid
flowchart TD
    A["Dev/test/host có kết quả khác dự kiến"] --> B{"config --quiet PASS?"}
    B -->|"Không"| C["Kiểm tra merge, env, plugin version"]
    B -->|"Có"| D{"Effective services/images/ports/mounts đúng?"}
    D -->|"Không"| E["Sửa file set và interpolation inputs"]
    D -->|"Có"| F{"Engine, quyền, image và host paths sẵn sàng?"}
    F -->|"Không"| G["Sửa daemon, registry, UID/path, disk/port"]
    F -->|"Có"| H{"Services healthy?"}
    H -->|"Không"| I["Xem Redis, token, Nginx, logs"]
    H -->|"Có"| J{"HTTP/smoke đúng và version được xác nhận?"}
    J -->|"Không"| K["Xem app behavior, test assertions, artifact ID"]
    J -->|"Có"| L["Ghi bằng chứng PASS + bảo toàn dữ liệu"]
    C --> M["Chạy lại validation"]
    E --> M
    G --> M
    I --> M
    K --> M
~~~

**Không dùng sudo/root, prune hoặc xóa volume làm thao tác đầu tiên khi không biết nguyên nhân.** Một lỗi môi trường có thể được sửa bằng một thay đổi env/file set đơn giản hơn nhiều và an toàn hơn.

### 50. Bài tập tổng hợp theo cấp độ

**Bài 1 — Phân loại file.** Liệt kê những trường phải ở base và trường chỉ nên ở dev/test/host. Vì sao host published port không thuộc base trong lab?

**Bài 2 — Merge order.** Nếu chạy **-f compose.dev.yaml -f compose.yaml** thay vì base trước, những loại khác biệt nào có thể xuất hiện? Vì sao phải kiểm tra effective model?

**Bài 3 — Host image-only.** Trong config của host-demo, hãy chứng minh **api.build** không tồn tại. Vì sao việc repository vẫn có app/Dockerfile không có nghĩa Compose host đang build?

**Bài 4 — Environment.** Phân biệt **APP_ENV**, **APP_MODE**, **APP_REV**, **APP_IMAGE**. Dòng nào quyết định image bytes chạy thật, dòng nào chỉ là metadata?

**Bài 5 — Secret scope.** Vì sao API được cấp api_token nhưng gateway không được cấp? Vì sao smoke test runner trong test override cũng cần secret?

**Bài 6 — UID permissions.** API chạy user 10001 không đọc được file-backed secret trên Linux. Hãy đề xuất cách kiểm tra source file, quyền user/namespace và provisioning mà không mở secret production cho mọi user.

**Bài 7 — Network.** Vẽ lại luồng HTTP client → gateway → API → Redis. Tại sao API dùng **redis:6379** mà không dùng host published port?

**Bài 8 — Health.** Redis container đang running nhưng PING fail. Vì sao app có thể unhealthy, gateway trả lỗi và restart policy không tự sửa dependency?

**Bài 9 — Dev source.** Bạn sửa app.py nhưng response chưa đổi. Phân biệt bind file mới, Python process reload, docker compose restart và image rebuild.

**Bài 10 — Test exit code.** Smoke assert sai nhưng cleanup down thành công. Làm sao để pipeline giữ exit status thất bại ban đầu?

**Bài 11 — Published port.** Vì sao test runner nên gọi **gateway:80** thay vì **127.0.0.1:18088**? Nêu ba lợi ích.

**Bài 12 — Project name.** Đổi split-dev thành split-dev2 rồi Redis count trở về 0. Dữ liệu cũ có chắc bị mất không? Cần kiểm tra volume nào?

**Bài 13 — Registry.** Phân biệt demo artifact local và image digest được CI phát hành. Vì sao production host không nên tự build từ source tại thời điểm deploy?

**Bài 14 — Deployment access.** Host có private registry. Tại sao registry pull token không nên cấp cho API container? Vì sao Docker group có quyền rộng trên rootful host?

**Bài 15 — Host safety.** Cần truy cập dịch vụ trên remote host nhưng gateway bind loopback. Hãy mô tả SSH tunnel/VPN hoặc ingress TLS thay vì mở wildcard port.

**Bài 16 — Rollback.** App v2 vừa chạy migration thay PostgreSQL schema, image v1 vẫn có. Vì sao đổi APP_IMAGE về v1 chưa chắc rollback an toàn? Nêu kiểm tra app/schema compatibility và RPO.

**Bài 17 — CI concurrency.** Hai jobs cùng sử dụng project name split-test-001. Có thể xung đột những gì? Hãy đặt tên project theo CI run ID và định nghĩa cleanup đúng run.

**Bài 18 — Security review.** Một developer thêm Docker socket bind mount vào API để debug. Vì sao read-only socket vẫn là rủi ro control-plane? Đề xuất cách debug từ operator bên ngoài app container.

**Bài 19 — Port merging.** Nếu base publish 8088:80 và host override thêm 18089:80, có thể nhận bao nhiêu mappings? Vì sao đặt ports chỉ trong overrides an toàn hơn?

**Bài 20 — Go/no-go.** Host đã pull image nhưng disk gần đầy, backup chưa restore thử và APP_IMAGE là tag mutable. Bạn có phê duyệt production deploy không? Những bằng chứng nào còn thiếu?

### 51. Phiếu nộp kết quả thực hành

Hãy ghi lại các mục sau **bằng dữ liệu của chính lab**, không copy số minh họa nếu máy khác:

~~~text
Context/Engine:
  Docker context: ...
  Docker Engine version: ...
  Docker Compose version: ...

Dev:
  Project: split-dev
  Effective image: ...
  Published host ports: ...
  API environment/mode/revision: ...
  Redis count trước/sau POST: ...
  API/gateway health: ...

Test:
  Project: split-test-001 hoặc project theo run ID
  Service set: ...
  Published host ports: ...
  Smoke exit code: ...
  Smoke output: ...
  Cleanup outcome: ...

Host demo:
  Project: split-host-demo
  Effective API image reference: ...
  API image ID: ...
  Confirm no api.build: PASS/FAIL
  Published host ports: ...
  API environment/mode/revision: ...
  Health/smoke: ...

Safety:
  Redis port not published: PASS/FAIL
  No Docker socket mount: PASS/FAIL
  Real secret values in Git/logs: NONE/FOUND
  Volume cleanup decision: ...
  Unresolved blockers: ...
~~~

**Phiếu đánh giá không yêu cầu đưa password, token, private key hoặc đầy đủ logs production vào bài nộp.** Nếu gửi ảnh/chụp màn hình, ẩn thông tin định danh môi trường thật, registry credentials và đường dẫn nội bộ nhạy cảm.

### 52. Rubric đánh giá bài thực hành

| Tiêu chí | Điểm | Dấu hiệu đạt |
|---|---:|---|
| **Tổ chức file** | 15 | Base chung, ba overrides đúng trách nhiệm |
| **Model chính xác** | 15 | Config/merge/env/ports/secrets/networks được kiểm chứng |
| **Dev workflow** | 15 | Build + bind source RO + HTTP loopback + Redis |
| **Test automation** | 15 | Smoke one-shot, assertion và exit code chính xác |
| **Host image-only** | 15 | Image sẵn có, không build, metadata/health đúng |
| **Bảo mật và dữ liệu** | 15 | Không lộ Redis/secret/socket, hiểu named volume và backup |
| **Bằng chứng/troubleshooting** | 10 | Ghi logs, versions, image ID và giải thích lỗi |
| **Tổng** | **100** | Có thể tái tạo, giải thích được và không phá dữ liệu |

**Mục tiêu không phải chỉ chạy được curl**. Người học cần giải thích **vì sao** mỗi file/mount/port/secret thuộc đúng môi trường và chứng minh pipeline test có thể fail khi cấu hình sai.

### 53. Checklist trước khi kết luận PASS

- [ ] Tôi đã xác minh đúng Docker Engine/context trước các lệnh runtime.
- [ ] Tôi dùng cùng compose.yaml và chỉ đúng một overlay mỗi workflow.
- [ ] Tôi hiểu Compose merge order và kiểm tra model sau nội suy.
- [ ] Tôi dùng các env files chỉ chứa metadata không bí mật.
- [ ] Tôi không lưu token/SSH key/registry credentials thật trong Git.
- [ ] Tôi biết file-backed Compose secret có permission considerations.
- [ ] Tôi không mount Docker socket vào application/test containers.
- [ ] Tôi dùng backend/frontend networks để giới hạn service connectivity.
- [ ] Tôi không publish Redis 6379 ra host.
- [ ] Tôi kiểm tra Redis/API/gateway healthchecks và dependencies.
- [ ] Tôi phân biệt **running** với **healthy**.
- [ ] Tôi kiểm tra **api.build** chỉ có ở dev/test.
- [ ] Tôi kiểm tra **app.py bind** chỉ có ở dev.
- [ ] Tôi kiểm tra dev published port chỉ là loopback 18088.
- [ ] Tôi kiểm tra test không có host published ports.
- [ ] Tôi kiểm tra smoke runner gọi gateway bằng service DNS.
- [ ] Tôi kiểm tra smoke exit code thật, không bị cleanup che mất.
- [ ] Tôi kiểm tra host-demo published port chỉ là loopback 18089.
- [ ] Tôi xác minh host model không chứa build hoặc source bind.
- [ ] Tôi biết host demo local image khác release registry artifact thật.
- [ ] Tôi biết production cần image digest/registry auth, TLS và approval.
- [ ] Tôi kiểm tra named volume theo project và không coi nó là backup.
- [ ] Tôi biết restart khác recreate và image rollback khác restore data.
- [ ] Tôi có runbook xử lý port, secret, registry, platform và health failures.
- [ ] Tôi không dùng **down -v** hoặc prune toàn host theo phản xạ.
- [ ] Tôi có phiếu nộp chứa versions, model, test outputs và safety checks.

### 54. Cleanup an toàn sau lab

Kết thúc **dev** khi không còn cần chạy:

~~~bash
docker compose -p split-dev --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  down
~~~

Kết thúc **test** nếu còn containers:

~~~bash
docker compose -p split-test-001 --env-file env/test.env \
  -f compose.yaml -f compose.test.yaml \
  down
~~~

Kết thúc **host-demo**:

~~~bash
docker compose -p split-host-demo --env-file env/host.demo.env \
  -f compose.yaml -f compose.host.yaml \
  down
~~~

**Ba lệnh down trên giữ named volumes theo mặc định.** Đây là cách dừng containers/network mà không chủ ý xóa dữ liệu. Nếu thực sự cần loại bỏ volumes test disposable, phải xác nhận tên project/volume và không ảnh hưởng các project khác.

Image local **envsplit-lab-api:dev**, **:test**, **:host-demo** có thể còn trong Docker image store; không cần dùng **docker system prune -a --volumes** để kết thúc bài. Cleanup image riêng chỉ sau khi chắc không có container/release cần dùng, giữ artifact phục vụ rollback nếu cần.

### 55. Tổng kết

Bài thực hành sử dụng **một kiến trúc chung** API Python + Redis + Nginx với healthchecks, backend/frontend networks, named volume và secret, nhưng chạy bằng **ba Compose file sets khác nhau**:

- **Dev:** build từ source, bind app.py RO, publish gateway loopback **18088**, kiểm tra HTTP thủ công.
- **Test:** build từ source, không publish host ports, one-shot smoke gọi gateway DNS và trả exit code cho CI.
- **Host:** chạy image đã build/phát hành, không có build/source bind, publish loopback **18089** trong demo và kiểm tra image/health sau up.

Cách tách này giúp kiểm soát **điều gì cần giống nhau** và **điều gì không được rò từ dev sang CI/host**. Bài cũng phân biệt host demo với production thật: chỉ sau khi có registry digest, quyền pull/deploy, TLS/firewall, backup/restore và release approval mới có thể coi một stack Compose trên host là triển khai được quản lý.

**Kết quả mong đợi:** Bạn có thể tự tổ chức, chạy và chứng minh ba môi trường phát triển — kiểm thử — triển khai trên host dùng chung một Compose base, kiểm tra cấu hình hiệu lực và exit code trước khi triển khai, đồng thời bảo vệ secrets, published ports và volumes thay vì hy sinh an toàn dữ liệu để lệnh chạy thành công.
