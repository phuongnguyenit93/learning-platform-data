# Cập nhật image cùng cấu hình và hiểu container nào có thể bị tái tạo bằng Docker Compose

## Mục tiêu học tập

Khi triển khai một ứng dụng nhiều container trên **một host**, phiên bản ứng dụng thay đổi không chỉ vì image được build hoặc pull mới. Cấu hình container cũng có thể đổi: biến môi trường, lệnh chạy, port binding, mount, healthcheck, network hoặc secrets. Docker Compose cần đối chiếu **mô hình mong muốn** với các container đang tồn tại để quyết định service nào cần được tạo mới, container nào cần được **recreate**, và service nào có thể giữ nguyên.

Trong chương **Triển khai trên một host** của module `DEVOPS_DOCKER_COMPOSE`, bài này tập trung đúng một thao tác vận hành quan trọng: **cập nhật image cùng cấu hình, quan sát container được thay thế ra sao và giữ dữ liệu/dependency an toàn**.

Sau bài này, bạn có thể:

1. Giải thích sự khác nhau giữa **image reference/tag**, **image ID/digest**, **mô hình service hiệu lực** và **container instance**.
2. Hiểu lệnh `docker compose pull` hoặc `build` chỉ chuẩn bị image, còn `docker compose up -d` mới đối chiếu mô hình và có thể tái tạo container đang chạy.
3. Nhận biết khi đổi image, biến môi trường, healthcheck, ports, mounts, command hoặc network, những service nào **có thể** bị recreate, và khi nào thay đổi trong file bind mount không tự kích hoạt việc này.
4. Phân biệt `docker compose restart` với `docker compose up -d`, `--force-recreate`, `--no-recreate`, `--no-deps` và `--no-build`.
5. Tự dựng lab một host gồm Nginx gateway, Python API và Redis có named volume, healthcheck, network và one-shot smoke test.
6. Thực hiện bốn kịch bản: **chỉ đổi cấu hình**, **chỉ đổi image**, **đổi cả hai trong một lần cập nhật**, và **quay lại phiên bản trước**.
7. Chụp `container ID`, `image ID`, cấu hình hiệu lực và kết quả request trước/sau để **chứng minh** container nào đã bị recreate — không chỉ đoán từ lệnh vừa chạy.
8. Phân tích tác động của `depends_on`, healthcheck, IP container thay đổi, reverse proxy, restart policy, graceful shutdown và downtime trên một host.
9. Bảo vệ named volume/data, runtime secrets và khả năng rollback; không dùng `down -v`, `prune` hoặc tag có thể bị ghi đè như một thao tác phát hành mặc định.
10. Thiết kế checklist deploy có preflight, image approval, configuration review, quan sát, smoke test, xử lý thất bại và thu thập bằng chứng.

> Phạm vi: Docker Compose v2, một Docker Engine với Linux containers. Lab chạy HTTP trên loopback để học cách Compose recreate; các image được build tại host để không cần registry riêng. Đối với staging/production phải dùng artifact đã được build/publish, version/digest được duyệt, TLS/auth, secrets, backup và change control phù hợp. **Không có lệnh `up -d` nào trong bài được xem là bảo đảm zero-downtime.**

## 1. Bốn đối tượng dễ bị nhầm khi cập nhật

Trước khi bàn về recreate, cần tách bốn khái niệm:

| Đối tượng | Ví dụ trong lab | Ý nghĩa |
|---|---|---|
| **Image reference** | `rollout-api:v1`, `rollout-api:v2` | Tên/tag được Compose dùng để tìm image. Tag có thể bị gán lại cho nội dung khác. |
| **Image ID/digest** | `sha256:...` | Định danh nội dung image theo phạm vi thích hợp; ID của image local và registry manifest digest không phải lúc nào đồng nhất. |
| **Service configuration** | `services.api.environment.APP_MESSAGE`, `healthcheck`, `networks` | Mô hình container mà Compose định tạo, sau nội suy và merge. |
| **Container instance** | `rollout-lab-api-1` và container ID cụ thể | Một thực thể runtime có ID, thời điểm tạo, PID, network attachment và mount. |

Một image có thể được nhiều container cùng sử dụng. Một service Compose có thể được biểu diễn bởi một hoặc nhiều container, tùy cách chạy/scale. Đối với lab, mỗi service thường có **một container** để so sánh dễ hơn.

### Image mới chưa đồng nghĩa container mới

~~~mermaid
flowchart LR
    Source["Mã nguồn / registry"] --> Prep["docker build hoặc docker pull"]
    Prep --> LocalImage["Image đã sẵn trên daemon"]
    LocalImage --> Up["docker compose up -d"]
    Desired["Compose model hiệu lực<br/>image + environment + ..."] --> Up
    Old["Container hiện tại"] --> Compare{"Compose đối chiếu"}
    Up --> Compare
    Compare -->|Không đổi cần thiết| Keep["Giữ container cũ"]
    Compare -->|Image/config thay đổi| New["Stop & recreate<br/>container liên quan"]
    New --> Validate["Healthcheck + smoke"]
    Keep --> Validate
~~~

- `docker build` tạo/cập nhật image trong daemon hoặc builder; nó **không** tự thay process đang chạy từ image cũ.
- `docker compose pull` tải image từ registry; nó **không** tự recreate container hiện hữu.
- `docker compose up -d` tạo container còn thiếu và có thể **dừng/tái tạo** những container đã tồn tại khi cấu hình service hoặc image cần cập nhật.
- `docker compose restart api` chỉ khởi động lại container hiện có theo chính sách lệnh, **không áp dụng image/config mới trong Compose file**. Container ID thường giữ nguyên; `StartedAt` thay đổi.
- `docker compose down` dừng và xóa container/network project, không phải phương pháp phát hành bản mới với downtime tối thiểu.

**Điểm cốt lõi:** Thay tag trong file, pull image, hay sửa file env chỉ mới thay **đầu vào**. Phải có thao tác đối chiếu/recreate phù hợp, sau đó kiểm chứng thực tế bằng ID và request.

## 2. Compose quyết định recreate dựa trên điều gì?

Khi gọi `docker compose up` cho một service đã tồn tại, Compose so sánh mô hình service mong muốn với dấu vết cấu hình/image của container hiện tại. Nó có thể tạo container mới nếu có thay đổi mà phải áp dụng ở bước **container create**.

Các thay đổi thường ảnh hưởng:

- `image`: đổi image reference, hoặc image cục bộ được cập nhật sau pull/build khiến image ID cần chạy khác.
- `environment` và `env_file`: giá trị runtime khác, dù source code không đổi.
- `command`, `entrypoint`, `user`, `working_dir`, healthcheck, restart policy và nhiều thuộc tính container.
- `ports`: thêm/bớt host binding, đổi port/IP host.
- `volumes` và `mounts`: đổi nguồn hoặc target của mount, quyền read-only hoặc kiểu mount theo mô hình.
- `networks`: thay network attachment, aliases hoặc cấu hình liên quan.
- `secrets`/`configs` grant hoặc cấu hình mount theo mô hình.

**Không nên tuyệt đối hóa danh sách này như một hợp đồng recreate cho mọi version.** Compose implementation có quy tắc chuẩn hóa/merge, version và một số flag ảnh hưởng kế hoạch. Đặc biệt, thay **nội dung** của file được bind mount mà không đổi đường dẫn/field YAML thường **không** tự khiến Compose coi model đổi; daemon chỉ thấy file mới trong mount và ứng dụng có thể cần reload.

### Bảng quyết định ban đầu

| Thay đổi | Service thường bị ảnh hưởng | Cách áp dụng đúng | Điều cần kiểm chứng |
|---|---|---|---|
| `API_IMAGE=v1` → `v2` | API | Image tồn tại/pull rồi `up -d` | API container ID và `.Image` có đổi không? |
| `APP_MESSAGE=hello` → `welcome` | API | `up -d` để tạo container với env mới | `/api/info` và container ID. |
| Cùng lúc đổi `API_IMAGE` và `APP_MESSAGE` | API | Một `up -d` với config đích duy nhất | Một lần đối chiếu; smoke theo version/config mới. |
| `WEB_PORT=8080` → `8081` | Gateway | `up -d` với cấu hình port mới | Gateway có recreate? Host mapping thật là gì? |
| Nginx config **nội dung** trong cùng bind mount path đổi | Nginx process | `nginx -t` + reload/restart có kiểm soát | Compose có thể giữ nguyên container ID. |
| Redis image/command/mount đổi | Redis; có thể kéo theo dependency theo cấu hình/flag | `up` và kiểm tra availability | Redis có recreate? Volume và dữ liệu còn không? |
| Mã API được `COPY` trong image nhưng source host đổi | Chưa có image mới | Build image mới rồi `up` | Image ID/binary có đổi, API đang chạy đúng bản không? |
| Chỉ thay comment, thứ tự YAML tương đương | Thường không cần service recreate | `config` để xem model chuẩn hóa | Không suy ra recreate chỉ từ timestamp file. |
| `restart api` sau khi sửa env file | Container API cũ | **Không đủ**; dùng `up` | Env process thường vẫn là giá trị cũ. |
| `up --force-recreate api` không đổi cấu hình | API | Cố ý tạo container mới | ID đổi dù image/config tương đương. |
| `up --no-recreate` khi cần đổi image | Không áp dụng thay đổi đã cần recreate | Không dùng để phát hành bản mới | Có thể vẫn đang chạy image/config cũ. |

Một thay đổi có thể tác động **một service, vài service hoặc tất cả**. Ví dụ chạy `pull` hàng loạt với tag không pin có thể cập nhật image Redis và gateway cùng lúc với API; lần `up` sau đó có thể recreate nhiều container hơn bạn dự định.

## 3. Sơ đồ lab một host

Bài dùng ba service liên tục và một service test tạm:

~~~mermaid
flowchart LR
    Host["Browser / curl<br/>127.0.0.1:8080"]
    GW["gateway:80<br/>Nginx"]
    API["api:8000<br/>Python v1/v2"]
    Redis["redis:6379<br/>Redis + named volume"]
    Smoke["smoke<br/>profile tests"]
    Host -->|"published host port"| GW
    GW -->|"/api/*"| API
    API -->|"GET/INCR"| Redis
    Smoke -->|"HTTP qua gateway"| GW
~~~

**Mục tiêu kiến trúc và đo lường:**

- Chỉ `gateway` publish host port, mặc định `127.0.0.1:8080`; `api`/`redis` trao đổi qua network Compose `backend`.
- API lấy `APP_MESSAGE` từ environment **khi container được tạo**. `APP_VERSION` nằm trong image, được set khi build `v1` hoặc `v2`.
- Redis lưu counter trong named volume `redis_data`. Khi **API** bị recreate, Redis và volume không cần bị thay.
- Gateway có **dynamic name resolution** qua Docker embedded DNS để tránh phụ thuộc vào IP API đã phân giải một lần trước khi recreate. Đây là lựa chọn riêng của lab; một Nginx config dùng static upstream có thể cần reload sau khi API đổi IP.
- `smoke` chạy một lần, phụ thuộc gateway healthy và xác nhận version/config API. Nó không cần nhận Docker socket hoặc credential registry.
- Chúng ta sẽ chụp **container ID trước/sau** từng lần `up`. Việc ID không đổi có ý nghĩa với một service đang tồn tại; không đồng nghĩa service luôn khỏe hoặc không có request gián đoạn.

## 4. Chuẩn bị file và thư mục

~~~text
compose-single-host-rollout/
├── compose.yaml
├── .env.v1
├── .env.config-only
├── .env.image-only
├── .env.v2
├── .gitignore
├── api/
│   ├── .dockerignore
│   ├── Dockerfile
│   ├── requirements.txt
│   └── server.py
├── nginx/
│   └── default.conf
├── site/
│   └── index.html
└── tests/
    └── smoke.py
~~~

Các file `.env.*` trong lab chỉ chứa biến **không nhạy cảm**. Không đặt DB password, registry PAT, SSH key hay token production vào file mẫu rồi commit.

`.gitignore`:

~~~gitignore
.env.local
.env.production
secrets/
artifacts/
__pycache__/
*.pyc
~~~

Vì lệnh build dùng **`./api` làm build context**, file `.dockerignore` cần đặt trong chính thư mục đó. Nội dung `api/.dockerignore`:

~~~dockerignore
__pycache__/
*.pyc
.env
.env.*
secrets/
~~~

File này hạn chế đưa dữ liệu không cần thiết vào build context; nó **không mã hóa hay thu hồi** credential đã bị commit hoặc đưa vào một image layer trước đó. Không để secret thật trong thư mục nguồn build.

## 5. API Python: version nằm trong image, message nằm trong cấu hình runtime

Đây là điểm chủ ý để phân biệt hai loại cập nhật.

### 5.1. `api/requirements.txt`

~~~text
redis==5.2.1
~~~

Dùng driver Redis để API kiểm tra readiness và đọc/ghi counter. Pin một package trực tiếp chưa phải dependency lock đầy đủ; production cần lockfile/hashes hoặc quy trình quản lý dependency được phê duyệt.

### 5.2. `api/Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

ARG APP_VERSION=v1

WORKDIR /app

ENV APP_VERSION=${APP_VERSION} \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY server.py /app/server.py

# Port nội bộ, không phải host publish port.
EXPOSE 8000

CMD ["python", "-u", "/app/server.py"]
~~~

`ARG APP_VERSION` là **tham số build công khai của lab**, không chứa secret. `ENV APP_VERSION` đóng dấu chuỗi version vào image. Khi build `v1` và `v2` với các giá trị khác nhau, `APP_VERSION` của hai image khác nhau dù mã Python giống nhau.

**Không dùng `ARG` hoặc `ENV` để đóng token/mật khẩu vào image.** Với image phát hành thật, version thường đến từ build metadata, VCS revision/label và immutable image digest; không chỉ từ chuỗi `APP_VERSION` tự khai báo.

### 5.3. `api/server.py`

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
import json
import os

from redis import Redis
from redis.exceptions import RedisError

APP_VERSION = os.getenv("APP_VERSION", "unknown")
APP_MESSAGE = os.environ["APP_MESSAGE"]

redis_client = Redis(
    host=os.getenv("REDIS_HOST", "redis"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2,
)


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path

        try:
            if path == "/healthz":
                # Probe readiness qua Redis, không chỉ kiểm tra port TCP.
                redis_client.ping()
                self.respond(200, {"status": "ready"})

            elif path == "/info":
                self.respond(200, {
                    "version": APP_VERSION,
                    "message": APP_MESSAGE,
                })

            elif path == "/counter":
                value = int(redis_client.get("counter") or 0)
                self.respond(200, {"counter": value})

            else:
                self.respond(404, {"error": "not found"})

        except RedisError as exc:
            print("redis read error:", type(exc).__name__, flush=True)
            self.respond(503, {"error": "redis unavailable"})

    def do_POST(self):
        if urlsplit(self.path).path != "/counter":
            self.respond(404, {"error": "not found"})
            return

        try:
            value = int(redis_client.incr("counter"))
            self.respond(200, {"counter": value})
        except RedisError as exc:
            print("redis write error:", type(exc).__name__, flush=True)
            self.respond(503, {"error": "redis unavailable"})

    def log_message(self, fmt, *args):
        print("api:", fmt % args, flush=True)


if __name__ == "__main__":
    print(
        f"API version={APP_VERSION} listening on 0.0.0.0:8000",
        flush=True,
    )
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Mỗi request `/info` trả hai giá trị **có nguồn khác nhau**:

| Trường response | Được thiết lập lúc nào? | Khi nào giá trị mới xuất hiện? |
|---|---|---|
| `version` | Image build (`ARG` → image `ENV`) | Container mới chạy từ image đã build/pull với version mới. |
| `message` | Compose `services.api.environment.APP_MESSAGE` khi container tạo | Container mới được tạo lại với runtime environment mới. |

Nếu bạn chỉ `docker compose restart api` sau khi sửa `.env.v2`, container cũ vẫn dùng environment được ghi lúc **create**. Vì vậy output `/info` là phép đo trực tiếp giúp phát hiện “tưởng đã cập nhật nhưng đang chạy cấu hình cũ”.

API chỉ dùng cho lab local. Endpoint POST chưa có authentication và Redis không có ACL trong ví dụ; không publish stack nguyên trạng ra Internet.

## 6. Nginx gateway: dùng hostname service và xử lý IP API thay đổi

Đối với Nginx, một cấu hình đơn giản như:

~~~nginx
location /api/ {
    proxy_pass http://api:8000/;
}
~~~

có thể phân giải `api` khi Nginx nạp config. Sau khi Compose recreate container API với IP mới, Nginx có thể giữ địa chỉ upstream cũ và trả 502 cho tới khi reload. Đó là tác động vận hành **ngoài** câu hỏi service nào bị recreate.

Để lab chạy lặp lại mà không phụ thuộc thao tác reload sau mỗi lần API đổi IP, ta dùng biến trong `proxy_pass` và Docker embedded DNS resolver. File `nginx/default.conf`:

~~~nginx
server {
    listen 80;
    server_name _;

    root /usr/share/nginx/html;
    index index.html;

    # Docker embedded DNS trong user-defined network.
    resolver 127.0.0.11 valid=5s ipv6=off;
    resolver_timeout 3s;

    location /api/ {
        set $api_host "api:8000";

        # Đổi /api/info thành /info cho server.py.
        rewrite ^/api/(.*)$ /$1 break;

        # Proxy_pass có biến và KHÔNG kèm URI;
        # dùng URI đã được rewrite.
        proxy_pass http://$api_host;

        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_connect_timeout 3s;
        proxy_read_timeout 10s;
    }

    location / {
        try_files $uri $uri/ =404;
    }
}
~~~

Cấu hình này phù hợp **Docker Compose user-defined network** của lab, nơi Docker DNS thường là `127.0.0.11`. Cơ chế resolver/`proxy_pass` có biến **khác** với cấu hình proxy tĩnh có dấu `/` ở cuối; vì vậy đã dùng `rewrite ... break` tường minh để backend nhận `/info` thay vì `/api/info`.

Dynamic DNS chỉ giảm vấn đề IP cũ; **không bảo đảm luôn có backend sẵn sàng** trong khoảng API bị dừng/recreate. Resolver vẫn có cache và request đang diễn ra có thể thất bại. Với production cần proxy/service discovery, retry/backoff, readiness/traffic draining và quy trình phát hành phù hợp.

### File `site/index.html`

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Compose single-host rollout</title>
</head>
<body>
  <h1>Compose single-host rollout</h1>
  <p>API image và runtime configuration có thể cập nhật độc lập.</p>
  <pre id="info">Đang đọc /api/info ...</pre>
  <script>
    fetch("/api/info")
      .then(response => {
        if (!response.ok) throw new Error("HTTP " + response.status);
        return response.json();
      })
      .then(value => {
        document.getElementById("info").textContent =
          JSON.stringify(value, null, 2);
      })
      .catch(error => {
        document.getElementById("info").textContent =
          "Lỗi: " + error.message;
      });
  </script>
</body>
</html>
~~~

Browser tải HTML qua gateway và gọi API qua **cùng origin** `http://127.0.0.1:8080`, không cần publish cổng API riêng ra host.

## 7. File `compose.yaml` — mô hình chung của stack một host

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
    image: "${API_IMAGE:?Set API_IMAGE in the deployment env file}"
    environment:
      APP_MESSAGE: "${APP_MESSAGE:?Set APP_MESSAGE in the deployment env file}"
      REDIS_HOST: redis
      REDIS_PORT: "6379"
    read_only: true
    tmpfs:
      - /tmp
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
    stop_grace_period: 10s

  gateway:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
      - ./site/index.html:/usr/share/nginx/html/index.html:ro
    networks:
      - backend
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/api/healthz || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 5s

  smoke:
    image: python:3.12-alpine
    profiles: ["tests"]
    volumes:
      - ./tests:/tests:ro
    networks:
      - backend
    environment:
      EXPECTED_VERSION: "${EXPECTED_VERSION:-v1}"
      EXPECTED_MESSAGE: "${EXPECTED_MESSAGE:-welcome-v1}"
    depends_on:
      gateway:
        condition: service_healthy
    command: ["python", "-u", "/tests/smoke.py"]

networks:
  backend:

volumes:
  redis_data:
~~~

### Đọc Compose theo trách nhiệm

| Service | Image | Network | Host port | Thay đổi chủ yếu trong lab |
|---|---|---|---|---|
| `redis` | `redis:7.4-alpine` | `backend` | Không | Không thay đổi image/config giữa các lần cập nhật API. |
| `api` | `${API_IMAGE}` | `backend` | Không | Đổi image và `APP_MESSAGE`. |
| `gateway` | `nginx:1.27-alpine` | `backend` | `127.0.0.1:8080→80` | Không đổi trong các kịch bản API, chỉ proxy tới API. |
| `smoke` | `python:3.12-alpine` | `backend` | Không | One-shot tester, chỉ chạy khi gọi profile/nhắm đích. |

**Những điều không thay đổi trong kịch bản chuẩn:**

- Không đổi file `compose.yaml`, network definition, Redis image hoặc Redis volume.
- Không dùng `depends_on.restart: true`; do đó không yêu cầu Compose restart gateway chỉ vì thao tác Compose cập nhật API.
- Không thêm `--always-recreate-deps` hay `--force-recreate`; các flag đó có thể làm phạm vi thay đổi rộng hơn.
- Redis giữ named volume `redis_data`. Khi API được recreate, Redis **không cần** bị xóa/tạo lại để API dùng image/config mới.

**Chú ý:** Khi chạy Compose với registry image tag có thể thay đổi và dùng lệnh pull nhiều service, image Redis/Nginx cũng có thể được cập nhật dù YAML giữ nguyên. Bài cố ý build **chỉ API** local và không pull các image nền mỗi lần rollout để có phép đo dễ giải thích.

## 8. Smoke test xác nhận cả version, config và dữ liệu

File `tests/smoke.py`:

~~~python
import json
import os

from urllib.request import Request, urlopen

BASE = "http://gateway"


def call(path, method="GET"):
    request = Request(
        BASE + path,
        data=b"" if method == "POST" else None,
        method=method,
    )
    with urlopen(request, timeout=8) as response:
        assert response.status == 200, response.status
        return json.load(response)


def main():
    expected_version = os.environ["EXPECTED_VERSION"]
    expected_message = os.environ["EXPECTED_MESSAGE"]

    info = call("/api/info")
    assert info["version"] == expected_version, info
    assert info["message"] == expected_message, info

    before = call("/api/counter")["counter"]
    after = call("/api/counter", method="POST")["counter"]
    assert after == before + 1, (before, after)

    print(
        "smoke passed",
        json.dumps(info, ensure_ascii=False),
        f"counter={after}",
        flush=True,
    )


if __name__ == "__main__":
    main()
~~~

Smoke test chạy **từ container khác qua gateway** và thực hiện:

1. `GET /api/info` để biết image version và runtime configuration đang dùng.
2. `GET /api/counter` để đọc state Redis.
3. `POST /api/counter` để chứng minh ghi state.
4. Assert counter tăng đúng 1, không giả định volume bắt đầu ở 0.

Nhờ đó bài tách được ba câu hỏi: image mới đã chạy chưa, config mới đã áp dụng chưa, dữ liệu Redis có còn giao tiếp được không.

Phép thử này **không** chứng minh zero-downtime hay Redis backup/restore. Nó chỉ xác minh các đường HTTP/Redis và hai giá trị đã được kỳ vọng ở thời điểm chạy.

## 9. Bốn file env để tách từng yếu tố thay đổi

### 9.1. Bản đầu `.env.v1`

~~~dotenv
API_IMAGE=rollout-api:v1
APP_MESSAGE=welcome-v1
EXPECTED_VERSION=v1
EXPECTED_MESSAGE=welcome-v1
WEB_PORT=8080
~~~

### 9.2. Chỉ đổi cấu hình `.env.config-only`

~~~dotenv
API_IMAGE=rollout-api:v1
APP_MESSAGE=welcome-config-only
EXPECTED_VERSION=v1
EXPECTED_MESSAGE=welcome-config-only
WEB_PORT=8080
~~~

### 9.3. Chỉ đổi image `.env.image-only`

~~~dotenv
API_IMAGE=rollout-api:v2
APP_MESSAGE=welcome-config-only
EXPECTED_VERSION=v2
EXPECTED_MESSAGE=welcome-config-only
WEB_PORT=8080
~~~

Từ trạng thái **config-only** sang **image-only**, `APP_MESSAGE` vẫn là `welcome-config-only`; chỉ `API_IMAGE` đổi từ `v1` sang `v2`. Các biến `EXPECTED_*` chỉ ảnh hưởng **smoke test container tạm**, không khiến `api` hoặc `redis` nhận cấu hình mới trực tiếp.

### 9.4. Image và cấu hình đều đổi `.env.v2`

~~~dotenv
API_IMAGE=rollout-api:v2
APP_MESSAGE=welcome-v2
EXPECTED_VERSION=v2
EXPECTED_MESSAGE=welcome-v2
WEB_PORT=8080
~~~

Để quan sát riêng kịch bản **đổi cả hai trong cùng một lần `up`**, bài sẽ chủ động đưa API về `.env.v1` trước khi chuyển thẳng tới `.env.v2`, thay vì đi từ `.env.image-only` qua.

### Chú ý về precedence

`docker compose --env-file .env.v2` cung cấp giá trị nội suy khi Compose đọc mô hình; biến có cùng tên đã export trong shell có thể ghi đè giá trị từ file này. Nếu `/api/info` không như dự kiến, kiểm tra **mô hình hiệu lực** và biến shell không nhạy cảm. Đừng cho rằng việc file tên `.env.v2` tồn tại là đủ.

Trong lab, `API_IMAGE`/`APP_MESSAGE` là giá trị không nhạy cảm. Không dùng `--env-file` như kho secrets.

## 10. Build hai image API cục bộ trước khi rollout

Từ thư mục `compose-single-host-rollout`:

~~~bash
docker version
docker compose version
docker context show

docker build \
  --build-arg APP_VERSION=v1 \
  -t rollout-api:v1 \
  -f api/Dockerfile \
  api

docker build \
  --build-arg APP_VERSION=v2 \
  -t rollout-api:v2 \
  -f api/Dockerfile \
  api
~~~

Kiểm tra hai image:

~~~bash
docker image inspect rollout-api:v1 --format 'v1 image ID={{.Id}}'
docker image inspect rollout-api:v2 --format 'v2 image ID={{.Id}}'
~~~

Dự kiến chúng có image ID khác nhau do `APP_VERSION` trong image. Nếu hai bản có cùng ID, phải kiểm tra bạn có truyền `--build-arg` đúng chưa, build có thực sự chạy trên daemon/context mong muốn không và image tag có đang trỏ tới artifact dự định không.

**Local tags vẫn có thể bị ghi đè.** Chúng chỉ là phương tiện lab giúp quan sát. Khi triển khai staging/prod, nên build trong CI, push artifact có digest được xác minh, kiểm tra provenance/signature theo policy và dùng **image reference bất biến** thay vì dựa vào hai tag local tồn tại trên một host.

## 11. Chuẩn hóa lệnh gọi Compose để tránh tác động nhầm project

Trong Bash, tạo helper cho phiên lab:

~~~bash
dc() {
  local env_file="$1"
  shift
  docker compose \
    -p rollout-lab \
    --env-file "$env_file" \
    -f compose.yaml \
    "$@"
}
~~~

Từ đây:

~~~bash
dc .env.v1 config -q
dc .env.v1 config --services
dc .env.v1 config --images
~~~

`-p rollout-lab` đảm bảo bạn theo dõi cùng project khi đổi file env. **Không đổi project name giữa các bước** rồi so sánh container IDs: các project khác nhau có thể có container/volume khác nhau dù cấu hình giống nhau.

Trước thao tác quan trọng, nhìn `docker context show` để xác minh Docker CLI đang trỏ đúng một host được phép. Cờ `-p` chỉ phân nhóm resource trong một daemon; nó **không** ngăn thao tác nhầm daemon từ context khác.

### Hàm chụp trạng thái container

~~~bash
snapshot() {
  local env_file="$1"
  local service cid

  echo "=== snapshot with $env_file ==="
  dc "$env_file" ps -a

  for service in redis api gateway; do
    cid="$(dc "$env_file" ps -q "$service")"

    if [ -z "$cid" ]; then
      echo "$service: no running container"
      continue
    fi

    docker inspect --format \
      '{{.Name}} id={{.Id}} image_id={{.Image}} image_ref={{.Config.Image}} created={{.Created}} started={{.State.StartedAt}} restarts={{.RestartCount}}' \
      "$cid"
  done
}
~~~

Các trường cần đọc:

| Trường | Ý nghĩa |
|---|---|
| `.Id` | Container identity. **ID đổi** là bằng chứng container khác đã được tạo. |
| `.Image` | ID image mà container hiện tại thực sự dùng. |
| `.Config.Image` | Image reference tại thời điểm container được tạo; tag có thể bị gán lại về sau. |
| `.Created` | Thời gian **container instance** được tạo, thay đổi khi recreate. |
| `.State.StartedAt` | Thời gian process bắt đầu lần gần nhất; thay đổi khi restart, kể cả cùng container. |
| `.RestartCount` | Số lần runtime restart theo trạng thái ghi nhận, không phải bộ đếm “đã deploy bao nhiêu lần”. |

Không phải mọi lần thay đổi process đều thể hiện bằng đổi container ID. Ngược lại, ID đổi **chưa đủ chứng minh** ứng dụng đúng version hoặc đã sẵn sàng.

### Chụp cả cấu hình hiệu lực

~~~bash
dc .env.v1 config -q
dc .env.v1 config
~~~

Output `config` là mô hình **sau khi nội suy và chuẩn hóa**, hữu ích để xem `api.image`, `api.environment.APP_MESSAGE`, host port, volumes và healthcheck. Nhưng trong hệ thống thật, `config` có thể in thông tin nhạy cảm được nội suy. Không upload nguyên output vào artifact public mà không lọc.

## 12. Kịch bản A — khởi động lần đầu từ image v1

Từ thư mục project, sau khi đã build cả hai image, chạy:

~~~bash
dc .env.v1 config -q
dc .env.v1 up -d --no-build
dc .env.v1 ps -a
dc .env.v1 logs --timestamps --no-color --tail=60 redis api gateway

curl -i http://127.0.0.1:8080/
curl -i http://127.0.0.1:8080/api/info
curl -i http://127.0.0.1:8080/api/counter

dc .env.v1 --profile tests run --rm -T smoke
snapshot .env.v1
~~~

Nếu host port 8080 đã được sử dụng bởi ứng dụng khác, dừng lại kiểm tra chủ sở hữu; có thể đổi sang một loopback port khác **nhưng phải giữ giá trị `WEB_PORT` nhất quán trong mọi file env** của các kịch bản.

Kết quả mong đợi của `/api/info`:

~~~json
{
  "version": "v1",
  "message": "welcome-v1"
}
~~~

`/api/counter` có một số nguyên, còn smoke tăng số ấy lên một đơn vị. Lần đầu dùng Redis volume mới thường bắt đầu 0, nhưng **không dùng 0 làm điều kiện bắt buộc**, vì volume cũ của cùng project có thể còn tồn tại.

### Chụp IDs trước khi cập nhật

~~~bash
redis_before="$(dc .env.v1 ps -q redis)"
api_before="$(dc .env.v1 ps -q api)"
gateway_before="$(dc .env.v1 ps -q gateway)"

printf 'redis_before=%s\n' "$redis_before"
printf 'api_before=%s\n' "$api_before"
printf 'gateway_before=%s\n' "$gateway_before"
~~~

Trong lab mặc định, ba biến chứa ba container IDs khác nhau và **không rỗng** sau startup thành công. Chúng sẽ được đối chiếu ở bước sau.

### Vì sao `--no-build` được dùng?

File `compose.yaml` của bài **không khai báo `build` cho `api`**. Chúng ta đã chủ động build image `rollout-api:v1` và `rollout-api:v2` bằng `docker build`. `--no-build` nhấn mạnh rằng lệnh deploy chỉ sử dụng image sẵn có, không phát sinh build ngầm.

Trên staging/prod, nguyên tắc tương tự là **đưa image đã build/publish/digest được phê duyệt đến host trước**, sau đó `up` theo cấu hình đích. Không build source không kiểm soát ngay trên host sản xuất.

## 13. Kịch bản B — chỉ đổi runtime config, image vẫn v1

Trước tiên, đối chiếu:

| Biến | `.env.v1` | `.env.config-only` |
|---|---|---|
| `API_IMAGE` | `rollout-api:v1` | **Giữ nguyên `rollout-api:v1`** |
| `APP_MESSAGE` | `welcome-v1` | **Đổi sang `welcome-config-only`** |
| `EXPECTED_VERSION` | `v1` | `v1` |
| `EXPECTED_MESSAGE` | `welcome-v1` | `welcome-config-only` |
| `WEB_PORT` | `8080` | `8080` |

Lưu ý `EXPECTED_MESSAGE` chỉ được cấp cho `smoke` khi chạy one-shot; API không nhận biến này. Cấu hình thay đổi đối với **service API** chính là `APP_MESSAGE`.

### 13.1. Kiểm tra mô hình đích

~~~bash
dc .env.config-only config -q
dc .env.config-only config
~~~

Trong output hiệu lực, xác minh:

~~~text
api.image = rollout-api:v1
api.environment.APP_MESSAGE = welcome-config-only
~~~

Hai dòng trên là **cách diễn đạt kết quả mong đợi**, không phải cú pháp YAML nguyên văn do `config` in ra. Không cần sửa Dockerfile hoặc build lại image để thay chuỗi cấu hình.

### 13.2. Đưa cấu hình vào container

~~~bash
dc .env.config-only up -d --no-build

curl -fsS http://127.0.0.1:8080/api/info

dc .env.config-only --profile tests run --rm -T smoke
snapshot .env.config-only
~~~

Kết quả mong đợi:

~~~json
{
  "version": "v1",
  "message": "welcome-config-only"
}
~~~

### 13.3. Đối chiếu container ID

~~~bash
redis_after_config="$(dc .env.config-only ps -q redis)"
api_after_config="$(dc .env.config-only ps -q api)"
gateway_after_config="$(dc .env.config-only ps -q gateway)"

printf 'Redis same?  %s\n' "$([ "$redis_before" = "$redis_after_config" ] && echo yes || echo no)"
printf 'API same?    %s\n' "$([ "$api_before" = "$api_after_config" ] && echo yes || echo no)"
printf 'Gateway same?%s\n' "$([ "$gateway_before" = "$gateway_after_config" ] && echo yes || echo no)"
~~~

**Kỳ vọng với Compose và lab chuẩn:**

- **API:** container ID **đổi**, bởi runtime environment khác và cần container mới. `.Image` vẫn là ID của image v1.
- **Redis:** container ID **giữ nguyên**, bởi image/config Redis không đổi.
- **Gateway:** container ID **giữ nguyên**, vì config/image gateway không đổi và ta không bật `depends_on.restart: true` để restart gateway khi API được cập nhật.
- **Smoke:** container test chỉ được tạo trong `run --rm`, sau đó xóa; không phải service resident để đưa vào so sánh IDs trên.

Nếu một ID không như dự đoán, đừng ghi đè bằng lý thuyết. Hãy xem `config`, `ps -a`, Docker events/logs, phiên bản Compose và có ai khác thao tác cùng project/daemon không.

### Tại sao `restart api` không thay thế kịch bản này?

`APP_MESSAGE` là biến environment được gắn vào container lúc tạo. Nếu thay `.env.v1` bằng `.env.config-only` rồi chỉ gọi:

~~~bash
dc .env.config-only restart api
~~~

Compose **không tạo lại container từ environment mới** theo chức năng `restart`. Process được khởi động lại với environment đã nằm trong container trước đó. Trong lab, chỉ `up` đối chiếu mô hình mới và thực hiện recreate khi cần.

## 14. Kịch bản C — chỉ đổi image, giữ nguyên runtime message

Đây là lúc `.env.image-only` phát huy tác dụng. Từ trạng thái **config-only** ở phần trước, nó chỉ thay image API `v1` thành `v2`.

### 14.1. Kiểm tra image v2 đã sẵn có

~~~bash
docker image inspect rollout-api:v2 --format '{{.Id}}'
dc .env.image-only config -q
dc .env.image-only config --images
~~~

`docker image inspect` chứng minh tag local đang trỏ tới image ID có thể đọc được; nó **không chứng minh image đến từ CI đáng tin**. Lab dùng image do bạn vừa build.

### 14.2. Cập nhật image

~~~bash
dc .env.image-only up -d --no-build

curl -fsS http://127.0.0.1:8080/api/info

dc .env.image-only --profile tests run --rm -T smoke
snapshot .env.image-only
~~~

Kết quả mong đợi:

~~~json
{
  "version": "v2",
  "message": "welcome-config-only"
}
~~~

Đây là điểm rất quan trọng: **image version đã đổi nhưng runtime message không đổi**. Nếu bạn chỉ nhìn `/api/info.version`, bạn không biết một flag/config runtime có đúng hay không; nếu chỉ nhìn `message`, bạn không biết binary/image nào đang chạy.

### 14.3. So sánh trạng thái

~~~bash
api_after_image="$(dc .env.image-only ps -q api)"
redis_after_image="$(dc .env.image-only ps -q redis)"
gateway_after_image="$(dc .env.image-only ps -q gateway)"

printf 'API recreated since config-only? %s\n' \
  "$([ "$api_after_config" != "$api_after_image" ] && echo yes || echo no)"

printf 'Redis stayed? %s\n' \
  "$([ "$redis_after_config" = "$redis_after_image" ] && echo yes || echo no)"

printf 'Gateway stayed? %s\n' \
  "$([ "$gateway_after_config" = "$gateway_after_image" ] && echo yes || echo no)"
~~~

**Kỳ vọng:**

- API có ID mới và `.Image` trỏ tới image ID của `rollout-api:v2`.
- Redis và gateway không cần recreate.
- Counter trong Redis vẫn tồn tại; mỗi smoke chỉ tăng counter thêm một lần.

Nếu `docker compose up` chỉ báo “running” nhưng response vẫn `v1`, cần kiểm tra image ref, image ID, env-source precedence, context và container ID. Không giải quyết bằng cách xóa Redis volume: Redis không quyết định version API.

## 15. Kịch bản D — đổi **cùng lúc** image v1→v2 và config v1→v2

Hai kịch bản trước nhằm tách nguyên nhân. Lúc deploy thật, một bản release thường mang **cả image và runtime configuration đã được review**. Để minh họa đúng tình huống đó, trước tiên đưa API về trạng thái `v1` đã biết:

~~~bash
dc .env.v1 config -q
dc .env.v1 up -d --no-build
dc .env.v1 --profile tests run --rm -T smoke
snapshot .env.v1
~~~

Chụp ID của API và các service ổn định:

~~~bash
api_v1_before_release="$(dc .env.v1 ps -q api)"
redis_v1_before_release="$(dc .env.v1 ps -q redis)"
gateway_v1_before_release="$(dc .env.v1 ps -q gateway)"
~~~

Bây giờ so sánh hai file:

| Giá trị | Trước | Sau |
|---|---|---|
| `API_IMAGE` | `rollout-api:v1` | **`rollout-api:v2`** |
| `APP_MESSAGE` | `welcome-v1` | **`welcome-v2`** |
| `EXPECTED_VERSION` | `v1` | `v2` |
| `EXPECTED_MESSAGE` | `welcome-v1` | `welcome-v2` |
| `WEB_PORT` | `8080` | **Không đổi** |
| Redis image/volume | Redis `7.4` + `redis_data` | **Không đổi** |
| Nginx image/config | Nginx `1.27` + same bind-mounted config | **Không đổi** |

### 15.1. Vì sao dùng **một** `up`?

Lý do vận hành: thay vì cập nhật cấu hình trước rồi image sau — tạo hai lần gián đoạn API — hãy chuẩn bị đầy đủ cả hai đầu vào, xác minh model đích, rồi cho Compose đối chiếu **một lần**.

~~~bash
dc .env.v2 config -q
dc .env.v2 config --images
dc .env.v2 up -d --no-build
~~~

Trong lab này, API là service có image/config khác. Compose sẽ tạo container API mới theo mô hình v2 khi cần; không cần tạo container API trung gian chỉ có một nửa bản release.

**Không nên coi “một lần `up`” là transaction phân tán có rollback tự động.** Compose có thể hoàn thành một số tác vụ trước khi một service khác fail. Khi deploy nhiều service, bạn phải chụp trạng thái và có kế hoạch phục hồi.

### 15.2. Quan sát kết quả

~~~bash
curl -i http://127.0.0.1:8080/api/healthz
curl -i http://127.0.0.1:8080/api/info

dc .env.v2 --profile tests run --rm -T smoke
snapshot .env.v2
~~~

Kỳ vọng:

~~~json
{
  "version": "v2",
  "message": "welcome-v2"
}
~~~

Kiểm tra IDs:

~~~bash
api_v2_after_release="$(dc .env.v2 ps -q api)"
redis_v2_after_release="$(dc .env.v2 ps -q redis)"
gateway_v2_after_release="$(dc .env.v2 ps -q gateway)"

printf 'API recreated? %s\n' \
  "$([ "$api_v1_before_release" != "$api_v2_after_release" ] && echo yes || echo no)"

printf 'Redis same? %s\n' \
  "$([ "$redis_v1_before_release" = "$redis_v2_after_release" ] && echo yes || echo no)"

printf 'Gateway same? %s\n' \
  "$([ "$gateway_v1_before_release" = "$gateway_v2_after_release" ] && echo yes || echo no)"
~~~

### 15.3. Ma trận kết quả mong đợi của bốn kịch bản

| Giai đoạn | Image API | Runtime message | API ID | Redis ID | Gateway ID |
|---|---|---|---|---|---|
| Bắt đầu `.env.v1` | v1 | `welcome-v1` | Tạo mới | Tạo mới (nếu project chưa có) | Tạo mới (nếu project chưa có) |
| `.env.config-only` | v1 | `welcome-config-only` | **Đổi** | Giữ | Giữ |
| `.env.image-only` | v2 | `welcome-config-only` | **Đổi** | Giữ | Giữ |
| Trở lại `.env.v1` | v1 | `welcome-v1` | **Đổi** | Giữ | Giữ |
| Chuyển thẳng `.env.v2` | v2 | `welcome-v2` | **Đổi** | Giữ | Giữ |

Đây là dự báo cho **một host và đúng cấu hình lab**, không phải lời hứa rằng mọi bản Compose đều giữ nguyên dependency trong mọi trường hợp. Khi bật những flag/phần cấu hình khác hoặc khi image nền có version mới, kết quả có thể khác; phải đối chiếu IDs thực tế.

## 16. Phân biệt restart, recreate và các lệnh thường bị dùng nhầm

### 16.1. `docker compose restart api`

~~~bash
dc .env.v2 restart api
~~~

- Dừng/khởi động lại tiến trình của container API hiện hữu.
- Container ID thường **không đổi**.
- `.State.StartedAt` có thể đổi, nhưng `.Created` và `.Image` vẫn như container cũ.
- Không reload toàn bộ cấu hình Compose vào container dưới dạng mới.
- Không thay image đã được container dùng, kể cả local tag có image ID mới.

**Ứng dụng:** khởi động lại một tiến trình sau sự cố hoặc sau sửa file bind mount mà process chỉ đọc lúc startup, khi bạn đã xác minh đây là hành động phù hợp. Không dùng làm deploy image/config mới.

### 16.2. `docker compose up -d`

~~~bash
dc .env.v2 up -d --no-build
~~~

- Đối chiếu service config/image với container hiện hữu.
- Tạo container thiếu, recreate container khi image hoặc config cần cập nhật.
- Có thể giữ container service không đổi.
- Mặc định không biến một host thành hệ thống rolling-update/zero-downtime.
- Chỉ một exit code 0 không bảo đảm API đúng nghiệp vụ; cần readiness và smoke.

### 16.3. `--force-recreate`

~~~bash
dc .env.v2 up -d --no-build --force-recreate api
~~~

Dùng khi thật sự cần thay container dù model không đổi, ví dụ phục hồi một trạng thái container cụ thể. **Không dùng mặc định** trong mọi lần deploy nếu mục tiêu hạn chế downtime và không làm phiền những service ổn định.

Cờ này áp dụng cho service nằm trong phạm vi lệnh và có thể tương tác với dependency theo cách Compose xử lý. Muốn hạn chế dependency, cân nhắc `--no-deps` khi dependency đã sẵn sàng.

### 16.4. `--no-recreate`

~~~bash
dc .env.v2 up -d --no-build --no-recreate
~~~

Cờ này ngăn Compose recreate các container đang có, kể cả khi model/image đã thay đổi. Nó có ích trong một số luồng cần giữ instance, **nhưng trái với mục tiêu rollout phiên bản mới** nếu container cũ cần được thay.

Đừng kết luận “deploy thành công” chỉ vì lệnh dùng `--no-recreate` trả 0; response `/api/info` có thể vẫn là bản cũ.

### 16.5. `--no-deps`

~~~bash
dc .env.v2 up -d --no-build --no-deps api
~~~

Lệnh chỉ nhắm tới API và bỏ qua việc khởi động dependency từ quan hệ `depends_on` trong invocation đó. Đây có thể là cách **giảm phạm vi can thiệp** trên một stack đã khỏe, nhưng:

- Redis phải đang sẵn sàng từ trước.
- API vẫn có thể bị recreate và gián đoạn.
- Gateway phải đủ khả năng cập nhật upstream IP; lab dùng DNS động, không phải mọi Nginx config đều làm vậy.
- Không dùng `--no-deps` để bỏ qua dependency chưa có hoặc healthy chưa đạt.

### 16.6. `--no-build`, `build` và `pull`

~~~bash
docker build -t rollout-api:v2 \
  --build-arg APP_VERSION=v2 \
  -f api/Dockerfile api

dc .env.v2 up -d --no-build
~~~

Trong lab, `docker build` chuẩn bị image; `up` dùng image đó. Trên production, thay build local bằng:

~~~bash
# Mẫu: image đã được publish và env file trỏ tới digest được duyệt.
docker compose -p rollout-prod --env-file .env.production \
  -f compose.yaml pull api

docker compose -p rollout-prod --env-file .env.production \
  -f compose.yaml up -d --no-build
~~~

Các lệnh production chỉ là **mẫu**: `.env.production` không có trong lab, image phải tồn tại ở registry, và phải kiểm tra quyền/context/ingress trước khi chạy.

**Pull không recreate.** Nếu `docker compose pull api` tải một image mới dưới cùng tag, container API cũ vẫn chạy image ID đã được ghi ở lúc create cho đến khi lệnh `up` phù hợp tái tạo nó. Ngược lại, nếu image không thay đổi và cấu hình không thay đổi, `up` có thể giữ nguyên container.

### 16.7. Không phải mọi image tag là bất biến

Tag `rollout-api:v2` có thể bị build lại hoặc gán sang image khác. Nếu cùng tên tag trỏ tới image ID mới, Compose có thể phát hiện sự khác biệt và recreate container khi `up`. **Tên tag hiển thị giống nhau không đủ chứng minh binary không đổi.**

Với release có yêu cầu kiểm soát cao, dùng registry digest đã xác minh:

~~~yaml
services:
  api:
    image: "registry.example.com/team/api@sha256:<verified-digest>"
~~~

Đây là snippet minh họa; digest placeholder phải được thay bằng giá trị thật. Docker image ID local, registry manifest digest và multi-platform manifest list digest cần được đọc đúng ngữ cảnh, không coi mọi chuỗi `sha256` hiển thị là có cùng ý nghĩa.

## 17. Tại sao đổi một service có thể ảnh hưởng service khác?

### 17.1. Dependency trong Compose

Trong lab:

~~~yaml
services:
  api:
    depends_on:
      redis:
        condition: service_healthy

  gateway:
    depends_on:
      api:
        condition: service_healthy
~~~

Khi bắt đầu từ project trống, Compose hỗ trợ khởi động theo quan hệ và điều kiện `service_healthy`. Khi **API đã chạy rồi được recreate**, cần phân biệt:

- Compose có thể dừng/tạo lại API do image/config mới.
- Redis không cần recreate nếu image/config Redis không đổi.
- Gateway không có image/config thay đổi nên thường giữ nguyên container instance.
- Gateway có thể **nhìn thấy lỗi HTTP tạm thời** trong lúc API chưa sẵn sàng, dù chính container Nginx không bị recreate.
- Healthcheck của gateway trong lab gọi `/api/healthz`, nên nó cũng có thể tạm thời `unhealthy` khi backend gián đoạn.

Điểm cuối cực kỳ quan trọng: **container không bị recreate không đồng nghĩa ứng dụng phía trước không bị ảnh hưởng**.

### 17.2. `depends_on.restart: true` khác restart policy của container

Một số phiên bản Docker Compose hỗ trợ long-form dependency:

~~~yaml
services:
  gateway:
    depends_on:
      api:
        condition: service_healthy
        restart: true
~~~

Đây là **ví dụ tùy chọn**, không có trong lab. `restart: true` **bên trong `depends_on`** yêu cầu Compose restart dependent trong một số thao tác cập nhật/restart dependency do Compose điều khiển; không phải restart policy của service và không có nghĩa tự restart dependent cho mọi crash tự động của dependency.

So sánh:

| Cấu hình | Ý nghĩa |
|---|---|
| `services.api.restart: unless-stopped` | Chính sách Docker restart API khi process kết thúc/dựa vào điều kiện runtime. |
| `services.gateway.depends_on.api.restart: true` | Quan hệ điều phối khi Compose chủ động cập nhật/restart service `api`, theo hỗ trợ của Compose version. |
| `services.gateway.depends_on.api.condition: service_healthy` | Điều kiện khởi động phụ thuộc readiness, không bảo đảm backend mãi healthy. |

Nếu bật `depends_on.restart: true` hoặc dùng `up --always-recreate-deps`, **phạm vi restart/recreate có thể rộng hơn** so với lab. Khi vận hành, phải dùng container IDs và events để xem thực tế dependent được restart hay recreate — hai thao tác không đồng nhất.

### 17.3. Backend IP đổi, proxy có thể giữ IP cũ

Docker Compose gắn service vào network và cung cấp DNS theo hostname `api`. Khi container API được recreate, nó có thể nhận IP mới. Một Nginx upstream tĩnh phân giải tên chỉ lúc startup có thể giữ IP cũ và trả 502.

Lab dùng:

~~~nginx
resolver 127.0.0.11 valid=5s ipv6=off;
set $api_host "api:8000";
proxy_pass http://$api_host;
~~~

kèm `rewrite` để Nginx tái phân giải hostname theo cơ chế đã định nghĩa. Nếu dùng cấu hình khác, cần kiểm tra kỹ path rewriting và cache DNS. Đừng giả định “hostname service không đổi” nghĩa mọi process tự dùng IP mới mà không cần thay đổi.

### 17.4. Healthcheck không làm recreate trở thành atomic

Healthcheck giúp xác định API đã sẵn sàng tại thời điểm probe. Nó không tạo ra một API thứ hai để duy trì tất cả request cũ trong lúc API thứ nhất bị dừng. Một request đang đi qua gateway lúc API bị thay có thể lỗi, timeout hoặc bị ngắt.

Với single-host deployment, chiến lược không gián đoạn thường đòi hỏi **nhiều instance**, proxy/load balancer điều phối, drain kết nối, readiness thực sự, dữ liệu/schema tương thích và orchestration phù hợp. Compose `up -d` mặc định không tự cung cấp rolling deployment với cam kết zero-downtime.

## 18. Cập nhật port, mounts, healthcheck và nội dung file

Bài lab chủ yếu đổi API image/config, nhưng runbook thật có thể đổi nhiều trường khác. Cần nhận biết những thao tác nào yêu cầu recreate.

### 18.1. Thay host port của gateway

Giả sử đổi `WEB_PORT=8080` thành `WEB_PORT=8081` trong file env mới. Khi `up`, cấu hình `gateway.ports` thay đổi; Compose có thể recreate gateway để tạo mapping mới.

Không làm như sau:

~~~bash
dc .env.v2 restart gateway
~~~

rồi kỳ vọng Docker thay mapping host port. `restart` không tạo lại container với port binding mới; cần `up` với model đích.

Sau đó xác minh:

~~~bash
dc .env.v2 port gateway 80
~~~

Nếu đang dùng env file vừa đổi port, helper phải được gọi **bằng đúng file mới**. Không dựa vào port cũ đã ghi trong tài liệu.

### 18.2. Sửa nội dung Nginx config được bind mount

Nếu chỉ sửa `nginx/default.conf` mà không đổi nguồn/target mount trong YAML, Compose có thể không thấy khác biệt service config hash. Nginx cũng không tự reload chỉ vì file trên host đổi.

Với gateway vẫn chạy:

~~~bash
dc .env.v2 exec -T gateway nginx -t
dc .env.v2 exec -T gateway nginx -s reload
~~~

Kiểm tra request thật sau reload. Với config lỗi khiến gateway không start, đọc `docker compose logs gateway`, sửa file nguồn trên host rồi khởi động lại theo runbook. Không sửa file trực tiếp trong container rồi mong thay đổi sống qua recreate.

### 18.3. Thay đường dẫn/target mount

Nếu đổi `./site/index.html:/usr/share/nginx/html/index.html:ro` sang một source hoặc target khác trong model Compose, đó là thay đổi cấu hình container và thường cần recreate service. Việc đổi **nội dung** `site/index.html` tại cùng bind mount thì Nginx có thể phục vụ bản mới mà không đổi container ID.

Điều này minh họa vì sao **thay file** và **thay khai báo mount** không phải cùng một sự kiện đối với Compose.

### 18.4. Thay command, entrypoint hoặc environment

Nếu chuyển API command, user hoặc runtime environment, thông thường cần container mới theo model hiệu lực. Chỉ `restart` vẫn sử dụng cấu hình đã có lúc container create.

Nếu một script entrypoint bên trong image thay đổi nhưng image/container cũ vẫn chạy, cũng phải build/pull image mới và reconcile bằng `up`; việc sửa source trên host không tự đổi image đã được tạo.

### 18.5. Thay healthcheck

Thay healthcheck trong model service có thể dẫn đến recreate để áp dụng `Config.Healthcheck` mới. Nhưng **không được bỏ healthcheck để che lỗi readiness**; thay probe phải đi cùng lý do và test tương ứng.

Một thay đổi nội dung script healthcheck được mount từ host có thể khác với thay healthcheck YAML: process kiểm tra có thể đọc nội dung script mới mà Compose không coi model khác, tùy cách mount/call. Vì vậy nên kiểm tra config và health logs thực tế.

## 19. Redis volume và bảo toàn dữ liệu khi API được thay

### 19.1. Điều gì tồn tại qua việc recreate API?

Redis có:

~~~yaml
services:
  redis:
    volumes:
      - redis_data:/data

volumes:
  redis_data:
~~~

Trong các kịch bản của bài, **Redis container không cần được recreate**, nên volume của Redis cũng không cần đổi. Bộ đếm đã tăng qua smoke test vẫn lưu trong Redis và có thể tiếp tục được đọc sau mỗi lần thay API.

Để kiểm tra:

~~~bash
curl -fsS http://127.0.0.1:8080/api/counter

dc .env.v2 ps -a
dc .env.v2 logs --timestamps --no-color --tail=80 redis
~~~

Dữ liệu Redis có cơ chế persistence AOF theo lệnh command. Dù vậy, **named volume không phải backup**, và một bài smoke nhỏ không chứng minh độ bền dữ liệu dưới mọi điều kiện crash, mất điện hoặc disk full. Production vẫn cần backup/restore verification và chính sách data durability phù hợp.

### 19.2. Nếu Redis được recreate thì sao?

Nếu bạn đổi image Redis, command hoặc cấu hình Redis rồi `up` khiến service Redis bị recreate, named volume `redis_data` vẫn có thể được mount lại vào container mới miễn là cấu hình volume, project và dữ liệu thật không bị xóa.

Nhưng **khả năng tương thích dữ liệu/format** giữa các phiên bản Redis vẫn là việc cần đánh giá. Thay image Redis là một thay đổi data service có rủi ro riêng, không nên gộp mặc định với mọi release API.

### 19.3. Vì sao không dùng `down -v` khi cập nhật API?

~~~bash
# KHÔNG dùng làm lệnh deploy chuẩn nếu dữ liệu cần được giữ:
docker compose down -v
~~~

`-v` có thể xóa named volumes do Compose quản lý, gây mất Redis data. Tương tự, `docker volume prune` hoặc `docker system prune` trên daemon dùng chung có thể ảnh hưởng tài nguyên không thuộc rollout.

Một bản API mới **không có lý do** yêu cầu xóa Redis volume nếu schema/data contract không thay đổi. Nếu có migration bất tương thích, cần kế hoạch migration/backup/rollback riêng — không dùng reset dữ liệu như một cách “triển khai sạch”.

### 19.4. Runtime secrets và image registry credential không nên lẫn

Lab không cần mật khẩu Redis vì chỉ dùng network nội bộ trong môi trường học tập. Với production, Redis/DB và API cần cơ chế xác thực, secrets và phân quyền riêng.

Nếu Compose model thay cách cấp secret hoặc đường dẫn secret mount cho service, service liên quan có thể cần recreate/reload để nhận cấu hình mới. Nhưng **đổi nội dung secret** hoặc rotate credential ở backend còn tùy cơ chế mount và cách app đọc/reload; không coi `up` là cơ chế rotation hoàn chỉnh.

Registry credential để pull image private thuộc Docker CLI/daemon workflow, không phải một biến nên đưa vào `services.api.environment` chỉ để image pull thành công.

## 20. Rollback: đưa image và cấu hình trở về **cùng một** bản đã biết

Một rollback dễ làm sai khi chỉ sửa image reference nhưng để nguyên cấu hình của release lỗi. Ví dụ đưa image API về `v1` mà vẫn giữ `APP_MESSAGE=welcome-v2` có thể khiến code/config không tương thích trong hệ thống thật.

Trong lab, `.env.v1` định nghĩa **cặp image + runtime config** đã được kiểm thử trước. Nếu v2 fail và vẫn giữ image `rollout-api:v1` cục bộ:

~~~bash
# Ghi nhận bằng chứng trước khi thay container thêm lần nữa.
dc .env.v2 ps -a
dc .env.v2 logs --timestamps --no-color --tail=100 api redis gateway

# Đối chiếu mô hình rollback.
dc .env.v1 config -q
dc .env.v1 config --images

# Reconcile API image và message về bản v1.
dc .env.v1 up -d --no-build

curl -fsS http://127.0.0.1:8080/api/info
dc .env.v1 --profile tests run --rm -T smoke
snapshot .env.v1
~~~

Kỳ vọng `/api/info`:

~~~json
{
  "version": "v1",
  "message": "welcome-v1"
}
~~~

API có thể bị recreate **một lần nữa** để khôi phục image/config. Redis và gateway thường tiếp tục giữ container cũ. Counter Redis **không** quay về giá trị ở thời điểm trước khi deploy v2; các smoke test đã thực hiện vẫn làm tăng nó.

### Rollback ứng dụng không đồng nghĩa rollback dữ liệu

Nếu release v2 thực thi migration database, ghi state dưới schema mới hoặc phát sự kiện cho hệ thống khác, chỉ thay image/config về v1 chưa chắc an toàn. Cần đánh giá:

- API v1 có hiểu dữ liệu/schema mà v2 đã ghi không?
- Migration có tương thích ngược/expand-contract hay cần forward fix?
- Có dữ liệu nào đã thay đổi mà restore backup có thể mất giao dịch hợp lệ không?
- Các worker/client/caches có còn dùng hợp đồng API v2 không?
- Có cần dừng ghi, quiesce traffic hoặc yêu cầu change approval không?

Trong bài lab, Redis chỉ có counter đơn giản nên rollback image/config không đòi migration. **Không suy rộng điều đó cho hệ thống SQL hoặc nghiệp vụ production.**

### Giữ bản image cũ đủ lâu để rollback

Trên một host, rollback chỉ hoạt động nếu image được tham chiếu vẫn tải/đọc được và credential pull còn hợp lệ. Không xóa image cũ ngay sau deploy bằng `docker image prune -a` hoặc gắn lại tag v1 cho image mới.

Trong production, lưu image digest đã phê duyệt của cả bản trước và bản mới, kiểm tra registry retention và năng lực pull; cân nhắc giữ image locally trong cửa sổ rollback phù hợp. Không copy toàn bộ Docker image cache như một cơ chế backup dữ liệu.

## 21. Tác động về uptime khi cập nhật trên **một host**

### 21.1. `up -d` có thể gây khoảng trống phục vụ

Khi API container đang chạy bị thay bằng container mới, Compose có thể:

1. Yêu cầu process cũ dừng.
2. Chờ hết khoảng grace period hoặc force stop nếu process chưa thoát.
3. Xóa container cũ và tạo container mới với image/config đích.
4. Gắn container mới vào network, mount và khởi động process.
5. Chờ điều kiện dependency/healthcheck theo thao tác và version Compose.

Trong thời gian ấy, gateway có thể vẫn ở trạng thái running nhưng **không có upstream API khỏe để nhận request**.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Nginx gateway
    participant O as API v1 container
    participant P as Compose
    participant N as API v2 container
    participant R as Redis

    C->>G: GET /api/info
    G->>O: HTTP v1
    O-->>G: 200 v1
    G-->>C: 200 v1
    P->>O: stop/recreate
    Note over G,O: Upstream có thể không sẵn sàng
    C->>G: GET /api/info
    G-->>C: Có thể 502/503 hoặc timeout
    P->>N: create & start v2
    N->>R: PING
    R-->>N: PONG
    N-->>P: healthcheck ready
    C->>G: GET /api/info
    G->>N: HTTP v2
    N-->>G: 200 v2
    G-->>C: 200 v2
~~~

Đây là sơ đồ hành vi **có thể xảy ra**, không phải trace runtime đã đo. Thứ tự thao tác cụ thể và cách Compose xử lý dependency thay đổi theo model/phiên bản/flags. **Điều không được hứa** là mọi client request đều thành công xuyên suốt lệnh cập nhật.

### 21.2. Healthcheck không phải traffic draining

Healthcheck cho biết một probe đạt điều kiện, không giữ một bản API cũ phục vụ cho tới khi bản mới sẵn sàng. Nếu gateway vẫn gửi request tới IP API cũ khi nó vừa bị xóa, request sẽ thất bại. Lab dùng DNS động để giảm lỗi stale-IP lâu dài, nhưng vẫn có thể có khoảng gián đoạn.

Trong hệ thống nhiều người dùng, cần xem xét:

- Hai hoặc nhiều instance để tránh hết backend cùng lúc.
- Reverse proxy/load balancer hỗ trợ cập nhật endpoint và loại instance chưa ready.
- Khả năng drain in-flight requests, graceful SIGTERM và giới hạn timeout phù hợp.
- Backward compatibility của API, schema và dữ liệu khi hai phiên bản cùng tồn tại.
- Session/state externalization, idempotency cho request có retry.
- Monitoring lỗi 5xx/latency và tín hiệu rollback.

Những kỹ thuật này vượt chức năng rollout mặc định của Compose single-host. Có thể xây một cơ chế trên một host với proxy/đa instance và script riêng, nhưng **Compose không tự cung cấp orchestration/rolling deployment HA như một hệ thống chuyên dụng**. Host vẫn là một điểm lỗi duy nhất.

### 21.3. Graceful shutdown phải được ứng dụng hỗ trợ

`stop_grace_period: 10s` trong lab là khoảng Compose/Docker có thể chờ sau tín hiệu dừng trước khi cưỡng bức kết thúc. Nó **không tự tạo** graceful shutdown cho process Python.

API lab dùng server tiêu chuẩn đơn giản để dễ đọc; không có cơ chế drain request hoặc xử lý signal tinh vi. Production cần server/runtime có signal handling, đóng kết nối, hoàn tất tác vụ in-flight, ngừng nhận request mới và exit code thích hợp.

### 21.4. Restart policy không phải cơ chế rollout

`restart: unless-stopped` có thể giúp một container tự khởi động lại khi process kết thúc theo policy. Nó không tự pull image mới hoặc áp dụng environment đã sửa. Một process crash/restart có thể giữ **cùng container ID, cùng image ID, cùng runtime env**, hoàn toàn khác recreate do `up`.

## 22. Readiness, health, exit code: không được chỉ nhìn `up` trả 0

Có bốn câu hỏi cần xác minh riêng:

| Tín hiệu | Ý nghĩa | Bẫy cần tránh |
|---|---|---|
| `docker compose up -d` exit code 0 | Lệnh đối chiếu/start đã hoàn thành theo ngữ nghĩa CLI. | Không tương đương smoke test nghiệp vụ. |
| `docker compose ps -a` | Container đang running, exited hoặc health status gì. | Running không bảo đảm API trả đúng version. |
| API/gateway healthcheck | Probe HTTP/Redis đạt điều kiện ở thời điểm thử. | Có thể chỉ đo một endpoint, không đo config release. |
| `smoke.py` exit code | Assertions version/message/counter đạt hay không. | Chỉ chứng minh các case trong test, không chứng minh không gián đoạn. |

### Kiểm tra sau deploy

~~~bash
dc .env.v2 ps -a
dc .env.v2 logs --timestamps --no-color --tail=100 api gateway redis
dc .env.v2 port gateway 80

curl -i http://127.0.0.1:8080/api/healthz
curl -i http://127.0.0.1:8080/api/info

dc .env.v2 --profile tests run --rm -T smoke
~~~

Nếu bản Compose hỗ trợ `docker compose up --wait`, tùy chọn này có thể hỗ trợ chờ các service đạt trạng thái running/healthy theo mô hình thay vì script `sleep` cố định. Nhưng **`--wait` không thay smoke test** có assertions về version và config; kiểm tra `docker compose up --help` trên runner trước khi sử dụng.

### Đọc log đúng service

~~~bash
dc .env.v2 logs --timestamps --no-color --tail=80 api
dc .env.v2 logs --timestamps --no-color --tail=80 gateway
dc .env.v2 logs --timestamps --no-color --tail=80 redis
~~~

Với một lỗi `502` sau recreate, cần phân biệt:

- API thực sự không chạy hoặc không lắng nghe port 8000?
- API đang unhealthy do Redis?
- Nginx không phân giải được `api` hoặc giữ IP cũ theo cấu hình?
- Path rewrite `/api/info` → `/info` đúng không?
- Process API v2 startup crash do environment thiếu?
- Gateway healthcheck/timing có đang kiểm tra thời điểm sớm không?

Không dùng `docker compose down -v` hoặc reset Redis chỉ vì một lỗi proxy 502.

## 23. Giới hạn phạm vi cập nhật và giữ tính tái hiện

### 23.1. Nhắm service khi cần giảm blast radius

Nếu API là service duy nhất thay đổi và các dependency đã healthy, có thể cân nhắc:

~~~bash
dc .env.v2 up -d --no-build --no-deps api
~~~

Sau đó thử HTTP qua gateway và kiểm tra logs. Lệnh này không chủ động reconcile Redis/gateway, vì thế giảm khả năng một thay đổi ngoài ý muốn ở những service đó được áp dụng trong cùng thao tác. Tuy nhiên, **đừng dùng `--no-deps` khi Redis chưa sẵn sàng**.

Khi cần cập nhật gateway, Redis hoặc network top-level, kế hoạch phải xét phạm vi đầy đủ và tính tương thích dữ liệu. Một lệnh chỉ nhắm API không thể áp dụng mọi thay đổi hệ thống một cách thần kỳ.

### 23.2. Kiểm soát image nền

Trong lab, `redis:7.4-alpine` và `nginx:1.27-alpine` được giữ nguyên dưới dạng tag minh họa. Nếu một pipeline chạy `docker compose pull` toàn bộ service trước mỗi deploy, tag có thể trỏ tới image mới và lần `up` tiếp theo có thể recreate Redis/gateway **dù bạn nghĩ chỉ đang phát hành API**.

Trong production, nên dùng image digest/định danh immutable cho **tất cả** service quan trọng, kế hoạch update riêng cho Redis/gateway và quét lỗ hổng theo policy. Một cập nhật bảo mật của image nền là chính đáng, nhưng cần được ghi trong release scope, backup và test phù hợp.

### 23.3. Kiểm soát cấu hình hiệu lực

Compose nội suy biến theo file/shell rồi merge mô hình. Với env files của lab:

~~~bash
dc .env.v1 config -q
dc .env.config-only config -q
dc .env.image-only config -q
dc .env.v2 config -q
~~~

Muốn chắc một lần deploy có cùng đầu vào ở CI và host, ghi nhận:

- Source revision/commit của `compose.yaml`, Nginx config và API source.
- Image references và digest/image ID đã được phê duyệt.
- File Compose + thứ tự `-f`, `--env-file` và các biến **không nhạy cảm** có thể ảnh hưởng nội suy.
- Docker context, project name, Engine/Compose version.
- Những service sẽ bị ảnh hưởng theo kế hoạch.
- Backup/data migration version khi có database/volume.
- Thời điểm UTC, operator/change ID và kết quả health/smoke.

Đừng tự động in toàn bộ `docker compose config`, environment, `docker inspect` hoặc file secrets vào artifact public. Những output này có thể chứa thông tin nhạy cảm.

### 23.4. Dấu vết cấu hình trên container

Compose thường gắn labels/metadata để quản lý container. Khi cần điều tra, có thể xem label config hash theo implementation:

~~~bash
cid="$(dc .env.v2 ps -q api)"

docker inspect --format \
  '{{index .Config.Labels "com.docker.compose.config-hash"}}' \
  "$cid"
~~~

Một số phiên bản Compose cũng có công cụ kiểm tra hash của mô hình; cú pháp và phạm vi tùy phiên bản. **Không dùng riêng hash làm bằng chứng đầy đủ**: cần kết hợp container ID, image ID, `config` hiệu lực và request smoke. Một label/hash có thể đổi do chuẩn hóa model hoặc metadata, còn image reference/tag và image ID là các dữ kiện khác nhau.

## 24. Quy trình triển khai image và cấu hình **cùng một release**

Một runbook đáng tin trên một host thường có các cổng kiểm tra:

~~~mermaid
flowchart TD
    A["Chuẩn bị release<br/>image digest + config revision"]
    B["Kiểm tra context/project<br/>quyền daemon và registry"]
    C["Validate Compose model hiệu lực"]
    D["Backup/migration plan<br/>và compatibility review"]
    E["Pull image approved<br/>không thay container chạy"]
    F["Chụp IDs/logs/state trước deploy"]
    G["Một lần Compose up<br/>với image + config đích"]
    H["Health + smoke/monitoring"]
    I{"Đạt điều kiện chấp nhận?"}
    J["Ghi release evidence<br/>kết thúc thành công"]
    K["Giữ bằng chứng lỗi<br/>phân tích rollback/forward fix"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
    I -->|Có| J
    I -->|Không| K
~~~

### Bước 1 — Chốt release artifact

Không nói chung chung “triển khai `v2`” nếu `v2` là tag có thể bị ghi đè. Ghi rõ:

~~~text
release_id: example-2026-11
api_image: registry.example.com/team/api@sha256:<approved-digest>
config_revision: <reviewed-source-commit>
environment: production
docker_context: <approved-context>
project_name: <approved-project>
~~~

Đây là **mẫu metadata**, không phải giá trị thực. Image digest và tên context phải được thay bằng dữ liệu đã xác minh từ CI/registry.

### Bước 2 — Xác định daemon và quyền

~~~bash
docker context show
docker compose version
docker version
~~~

Nếu cần remote context, chỉ rõ trong invocation và kiểm tra identity/daemon được cho phép. Có quyền pull image không đồng nghĩa có quyền Docker socket, và có quyền Docker daemon không tự cấp quyền trên private registry.

### Bước 3 — Chạy config preflight cho đúng file đích

~~~bash
docker compose -p rollout-prod --env-file .env.production \
  -f compose.yaml config -q
~~~

Nếu môi trường dùng nhiều Compose files, **giữ đúng danh sách `-f`/thứ tự cho mọi lệnh**. `.env.production` trong ví dụ này phải được tạo bởi quy trình an toàn và chứa reference/giá trị thích hợp; đừng lấy file mẫu chứa digest placeholder để triển khai.

### Bước 4 — Xem tác động đến các service

Đọc mô hình hiệu lực có kiểm soát, so với revision hiện tại:

- Service nào đổi `image`/image ID?
- Service nào đổi environment, command, health, mount, port?
- Có thêm/bớt network, secret grant hoặc volume?
- Dùng `--force-recreate`, `--no-deps` hay `depends_on.restart: true` không?
- Data service/DB có cần migration, backup/restore không?
- Gateway có giữ upstream DNS cũ sau recreate không?
- Có artifact rollback và cấu hình tương thích ngược không?

### Bước 5 — Lấy image nhưng chưa thay runtime

~~~bash
docker compose -p rollout-prod --env-file .env.production \
  -f compose.yaml pull api
~~~

Với registry private, CLI cần quyền `pull` đúng image/digest; không mount registry PAT vào API container. Nếu pull fail, **dừng trước khi up**, không “sửa” bằng cách gắn Docker socket vào container.

### Bước 6 — Reconcile một lần

~~~bash
docker compose -p rollout-prod --env-file .env.production \
  -f compose.yaml up -d --no-build
~~~

Không dùng lệnh này trên host đang chạy dữ liệu thật khi chưa có approval/backup/runbook. Với image và config đã được chuẩn bị **cùng nhau**, Compose có thể recreate các service cần thiết trong một lượt đối chiếu, nhưng không bảo đảm atomic deploy cho cả stack.

### Bước 7 — Chấp nhận release bằng bằng chứng

Kiểm tra `ps -a`, log, HTTP readiness, image ID, container ID và những smoke test **read-only** phù hợp production. Smoke test lab `POST /counter` **thay đổi dữ liệu**, nên không dùng nguyên trạng để test production có dữ liệu thật.

Ghi lại kết quả, lỗi 5xx/latency, thời điểm, trạng thái Redis/DB và quyết định giữ hoặc rollback/forward fix. Nếu kết quả không đạt, ưu tiên thu thập bằng chứng **trước** thao tác thay container tiếp theo.

## 25. Một script kiểm tra rollout trong lab, bảo toàn mã lỗi

Để người học thực hành tránh trường hợp `up -d` thành công nhưng smoke fail, có thể tạo một script **bổ sung** `ops/release-check.sh` (thư mục `ops` không nằm trong bộ file tối thiểu và cần tạo nếu muốn dùng script).

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail

env_file="${1:-.env.v2}"

case "$env_file" in
  .env.v1|.env.config-only|.env.image-only|.env.v2)
    ;;
  *)
    echo "Only the four lab env files are supported" >&2
    exit 2
    ;;
esac

mkdir -p artifacts

compose=(
  docker compose
  -p rollout-lab
  --env-file "$env_file"
  -f compose.yaml
)

on_exit() {
  local original_rc="$1"
  trap - EXIT

  if [ "$original_rc" -ne 0 ]; then
    "${compose[@]}" ps -a \
      > artifacts/compose-ps.txt 2>&1 || true
    "${compose[@]}" logs --timestamps --no-color --tail=200 \
      > artifacts/services.log 2>&1 || true
  fi

  # Không tự down: đây là bài quan sát container tồn tại sau rollout.
  exit "$original_rc"
}

trap 'on_exit "$?"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

"${compose[@]}" config -q \
  > artifacts/config-check.log 2>&1

"${compose[@]}" up -d --no-build \
  > artifacts/deploy.log 2>&1

"${compose[@]}" --profile tests run --rm -T smoke \
  > artifacts/smoke.log 2>&1

cat artifacts/smoke.log
echo "Release verification PASS for $env_file"
~~~

Chạy trong thư mục lab:

~~~bash
mkdir -p ops artifacts
# Lưu mã script trên thành ops/release-check.sh.
bash ops/release-check.sh .env.v2
~~~

### Vì sao script không dùng `down` tự động?

Bài này dạy quan sát **container nào được giữ hoặc recreate** sau rollout. Nếu script chạy `down` ngay cuối, bạn sẽ mất các container để `inspect`, và phép so sánh ID trước/sau không còn ý nghĩa.

Với CI integration test disposable, có thể bổ sung cleanup sau khi đã thu bằng chứng; với deploy trên một host đang phục vụ người dùng, **không được down toàn stack theo mặc định**.

### Vì sao giữ mã lỗi gốc?

- `set -Eeuo pipefail` khiến script không tiến tới bước sau khi config/up/smoke fail.
- `trap 'on_exit "$?"' EXIT` nhận exit code ban đầu.
- Lệnh diagnostic logs/ps dùng `|| true` để thất bại khi lấy log không ghi đè failure gốc.
- Sau cùng `exit "$original_rc"` trả đúng mã cho CI hoặc người gọi.

Các file `artifacts/` dùng tên cố định; khi chạy CI thật, dùng workspace/run ID riêng, tránh ghi đè hoặc nhầm artifacts cũ. Script không thay preflight image digest, authorization hoặc security review.

## 26. Sơ đồ xử lý sự cố sau cập nhật

~~~mermaid
flowchart TD
    A["up -d đã chạy"] --> B["ps -a + container IDs"]
    B --> C{"API container ID đổi?"}
    C -->|Không| D["Kiểm tra image/config có thật sự đổi?<br/>--no-recreate, env precedence, wrong context?"]
    C -->|Có| E["inspect .Image và config hiệu lực"]
    E --> F{"API health ready?"}
    F -->|Không| G["Đọc API/Redis logs,<br/>mount/env/port/healthcheck"]
    F -->|Có| H{"Gateway /api/info đúng?"}
    H -->|Không| I["502/404/path rewrite,<br/>DNS stale, gateway/ports"]
    H -->|Có| J["Smoke version + message + state"]
    J --> K{"Pass?"}
    K -->|Không| L["Test expectation, code/data,<br/>runtime config và logs"]
    K -->|Có| M["Ghi nhận accepted release<br/>theo phạm vi smoke"]
    D --> N["Reconcile đúng model hoặc<br/>chọn rollback có kiểm soát"]
    G --> N
    I --> N
    L --> N
~~~

### Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra/khắc phục có mục tiêu |
|---|---|---|
| `API_IMAGE=v2` nhưng `/api/info.version` vẫn v1 | Chưa `up`, chạy `restart`, dùng nhầm env/context/project hoặc image tag trỏ v1. | `config`, `docker image inspect`, `docker inspect .Image`, container ID. |
| Config mới không xuất hiện sau `restart api` | Runtime env được gắn lúc container create. | Gọi `up -d` với model đích, xác minh ID và `/info`. |
| API ID đổi nhưng image ID không đổi | Chỉ thay config hoặc forced recreate. | So image ID và runtime env, xem flag thực tế. |
| Image ID đổi nhưng API ID vẫn cũ | Mới build/pull, chưa recreate container đang chạy. | `up -d` theo cấu hình đích sau preflight. |
| Cùng tag image nhưng API bị recreate | Tag đã bị gán tới image ID mới, config khác hoặc force flag. | So image ID, config hash/labels và logs. |
| Gateway ID giữ nhưng `/api/info` lỗi 502 | API đang được thay/không ready hoặc Nginx giữ upstream IP cũ. | API health, DNS/resolver, logs gateway, path/proxy. |
| API healthy nhưng smoke fail | APP_VERSION/APP_MESSAGE không như kỳ vọng hoặc logic test sai. | Xem `/api/info`, `EXPECTED_*` và env precedence. |
| Gateway HTTP 200 nhưng API route 404 | Sai `rewrite`, upstream path hoặc file Nginx chưa reload. | `nginx -t`, `nginx -T`, proxy path và API logs. |
| Redis ID đổi khi tưởng chỉ cập nhật API | Redis image/tag hoặc config đã thay, flag tác động dependency, thao tác khác trên daemon. | `ps` trước/sau, `config`, image ID Redis, Compose events/logs. |
| Redis counter biến mất | Volume/project/context đổi, volume bị xóa hoặc Redis data không persist như dự định. | `-p`, volume mapping, `down -v`/prune history, Redis logs. |
| `up` fail do port 8080 đã được dùng | Host port không rảnh hoặc gateway trước vẫn chiếm. | `port gateway 80`, host sockets, logs, project khác. |
| `up` thành công nhưng `ps` còn unhealthy | Probe/Redis chưa ready hoặc app không phục vụ đúng đường. | Service logs, healthcheck test và dependency. |
| `docker compose pull` báo unauthorized | Registry permission/identity/image ref không đúng. | Login/config/robot pull scope, registry host, digest. |
| `docker compose config -q` báo missing API_IMAGE | Không truyền đúng env file hoặc bị ghi đè/rỗng. | `--env-file`, biến shell, file thật trên host. |
| `down` làm mất khả năng inspect container | Teardown xóa container trước khi lấy bằng chứng. | Thu IDs/logs/inspect trước rollback hoặc cleanup. |
| `--no-recreate` làm deploy “xanh” nhưng code cũ | Cờ chủ động chặn thay container hiện tại. | Không dùng khi rollout yêu cầu recreate. |
| Data migration khiến rollback image v1 lỗi | API v1 không đọc được schema/data mới. | Compatibility review, backup/migration/forward fix. |
| Một số request lỗi trong lúc cập nhật | Recreate có downtime, gateway không có backend healthy một khoảng. | 5xx/latency, graceful drain, multi-instance deployment strategy. |

## 27. Bài tập thực hành

### Bài A — Chứng minh build image không tự cập nhật process

Build `rollout-api:v2` khi stack vẫn chạy v1. Không gọi `up`. Kiểm tra `/api/info` và `docker inspect .Image` của API.

**Tiêu chí đạt:** Image v2 đã tồn tại trên daemon nhưng API container v1 không tự biến thành v2.

### Bài B — Chỉ đổi config

Từ `.env.v1` chuyển sang `.env.config-only`. Ghi API/Redis/gateway container ID trước và sau, response `/api/info` và counter.

**Tiêu chí đạt:** API ID đổi, version vẫn v1, message mới; Redis/gateway thường giữ ID và dữ liệu Redis còn.

### Bài C — Chỉ đổi image

Từ `.env.config-only` chuyển sang `.env.image-only`. Không đổi runtime message. Kiểm tra API image ID và response.

**Tiêu chí đạt:** Version v2, message `welcome-config-only`, API recreate; không tự đổi host port hay Redis volume.

### Bài D — Đổi cả image và config trong một `up`

Đưa về `.env.v1` rồi cập nhật thẳng tới `.env.v2`. Chứng minh API không phải chạy một container trung gian chỉ đổi một trong hai đầu vào.

**Tiêu chí đạt:** So model trước/sau và IDs, smoke `version=v2`/`message=welcome-v2`.

### Bài E — So sánh `restart` và `up`

Từ v1, gọi `dc .env.v2 restart api` trước rồi quan sát `.Id` và `.State.StartedAt`. Sau đó gọi `dc .env.v2 up -d --no-build`.

**Tiêu chí đạt:** `restart` thường giữ container ID và image/env cũ; `up` có thể recreate để áp dụng model v2.

### Bài F — Giữ nguyên Redis qua rollout

Tăng counter vài lần, rollout API v1→v2→v1 rồi kiểm tra counter. Tại sao không nên gọi `down -v` khi chỉ cập nhật API?

**Tiêu chí đạt:** Phân biệt vòng đời API container với named volume Redis và backup.

### Bài G — Gateway không bị recreate vẫn có downtime

Trong một môi trường lab disposable, liên tục gọi `/api/info` trong khi chuyển v1→v2 rồi ghi nhận HTTP status/timing. Không giả định mọi request thành công.

**Tiêu chí đạt:** Hiểu gateway ID giữ nguyên nhưng một số request có thể lỗi khi API bị thay, và DNS động không tạo zero-downtime.

### Bài H — Thay host port

Tạo một env file copy của lab với `WEB_PORT=8081`. Gọi `up` rồi kiểm tra gateway ID và `docker compose port gateway 80`. Vì sao `restart gateway` không đủ?

**Tiêu chí đạt:** Host binding là cấu hình container create, không phải runtime env của Nginx.

### Bài I — Sửa file Nginx bind mount

Thay một dòng trong `nginx/default.conf` (trong bản sao lab), kiểm tra `nginx -t`, reload và so container ID trước/sau. Phân biệt thay **nội dung file** với thay **mount path** trong YAML.

### Bài J — Phân tích `depends_on.restart`

Thêm `depends_on.api.restart: true` cho gateway trong bản sao lab. Chạy một Compose operation cập nhật API và ghi nhận gateway được restart hay recreate, so với cấu hình gốc. Giải thích khác biệt với `services.gateway.restart`.

### Bài K — Phân biệt image tag và digest

Giả sử tag `team/api:stable` bị ghi đè bằng image mới. Làm sao biết container đã chạy đúng image mong muốn? Đề xuất dùng registry digest đã xác minh và ghi release metadata.

### Bài L — Rollback đúng cặp image/config

Sau `.env.v2`, rollback về `.env.v1`. Vì sao chỉ đổi image v1 nhưng giữ `APP_MESSAGE=welcome-v2` có thể nguy hiểm với production? Nêu điều kiện database migration tương thích ngược.

### Bài M — Thiết kế release cho host thực

Đề xuất checklist gồm context, project name, image digest/provenance, env-file, secrets, backup, schema compatibility, phạm vi recreate, readiness, smoke, logs, rollback và quyền deploy.

**Tiêu chí đạt:** Không coi `up -d` trả 0 là đủ để tuyên bố production release đã được chấp nhận.

### Bài N — Giải thích “đột nhiên recreate Redis”

Một pipeline dùng `docker compose pull` toàn bộ stack trước `up`, còn các image dùng tag nổi. Sau deploy, Redis container ID cũng đổi.

**Tiêu chí đạt:** Chỉ ra khả năng image Redis đã được cập nhật hoặc config/flag thay đổi và cách giới hạn release scope bằng pin digest.

### Bài O — Thu bằng chứng failure trước rollback

Một API v2 không healthy sau `up`. Hãy liệt kê thứ tự `config`, `ps -a`, `logs`, `inspect`, response, sự kiện thay container, rồi mới rollback. Tại sao không `down -v`?

### Bài P — Không cần build ở production

Chuyển quy trình lab local sang registry: CI build và push image, staging kiểm tra digest, production pull đúng digest, kiểm tra config rồi `up --no-build`. Phân biệt quyền build/push của CI và quyền pull/deploy của host.

## 28. Câu hỏi ôn tập

1. Image reference/tag khác image ID và container ID ở điểm nào?
2. Vì sao `docker build` thành công không tự đổi process API đang chạy?
3. Vì sao `docker compose pull api` thành công không tự recreate container API?
4. `docker compose up -d` dùng mô hình cấu hình và image như thế nào để quyết định recreate?
5. Khi chỉ đổi `APP_MESSAGE`, API có thể bị recreate dù image không đổi không?
6. Khi chỉ đổi `API_IMAGE`, Redis/gateway có bắt buộc bị recreate không?
7. Một lần `up` có thể áp dụng đồng thời image và runtime environment không?
8. Tại sao phải so image ID thực thay vì chỉ xem tag hiển thị?
9. `.Created` và `.State.StartedAt` cho biết hai sự kiện nào khác nhau?
10. Container ID không đổi có chứng minh HTTP request không gián đoạn không?
11. `docker compose restart api` có áp dụng image/config mới không?
12. `--force-recreate` khác `--no-recreate` ở mục đích gì?
13. `--no-deps` giúp thu hẹp phạm vi cập nhật nhưng có rủi ro nào?
14. `--no-build` có tác dụng gì khi deploy image đã build/publish?
15. Vì sao bind-mounted file content đổi thường không tự kích hoạt Compose recreate?
16. Vì sao đổi host port thường cần recreate gateway?
17. Vì sao Nginx có thể trả 502 sau API recreate dù hostname `api` không đổi?
18. Trong lab, vai trò của `resolver 127.0.0.11` và `rewrite` là gì?
19. `depends_on.condition: service_healthy` khác `depends_on.restart: true` như thế nào?
20. Restart policy `unless-stopped` có tự cập nhật image từ registry không?
21. Vì sao một gateway vẫn running có thể tạm thời unhealthy trong lúc API được cập nhật?
22. `up -d` và healthcheck có bảo đảm zero-downtime không?
23. Thay APP_VERSION trong image khác thay APP_MESSAGE qua env thế nào?
24. Vì sao smoke cần kiểm tra cả version và message?
25. Vì sao test counter nên kiểm tra tăng tương đối thay vì giả định Redis luôn ở 0?
26. Named volume giữ được gì khi API container bị recreate?
27. `down -v` có thể gây mất dữ liệu gì?
28. Khi Redis image cũng đổi trong đợt API release, rủi ro phát sinh là gì?
29. Khi nào rollback image/config có thể không rollback được schema/data?
30. Vì sao production nên dùng immutable digest thay vì tag có thể bị ghi đè?
31. Phải lưu những metadata nào để biết container nào đã bị recreate sau deploy?
32. Vì sao không nên upload toàn bộ Docker inspect/config/environment vào public CI logs?
33. Có thể dùng service-targeted `up ... api` để giảm phạm vi cập nhật trong điều kiện nào?
34. Vì sao single-host Compose cần thêm chiến lược nếu yêu cầu duy trì request xuyên suốt release?
35. Quy trình phản ứng tốt nhất khi API v2 không healthy là gì trước khi rollback?

## 29. Checklist kiểm soát một lần cập nhật image + config

| Kiểm tra | Bằng chứng/đầu ra cần có |
|---|---|
| Đang thao tác đúng host/daemon? | `docker context show`, endpoint/identity được duyệt. |
| Đúng Compose project? | `-p` nhất quán qua config, pull, up, logs và rollback. |
| Đúng image cần cập nhật? | Registry digest/CI artifact hoặc image ID local lab. |
| Đúng bộ biến runtime? | `--env-file`, nguồn shell precedence được kiểm soát. |
| Compose model đích hợp lệ? | `docker compose config -q` với đúng file/env. |
| Scope thay đổi rõ chưa? | Image/config/ports/mounts/network/health/service list. |
| Có image/tag của Redis/Nginx thay đổi vô tình? | Diffs reference/digest và kế hoạch pull có phạm vi. |
| Các volume có giữ nguyên mục đích và owner? | `volumes` hiệu lực, project/daemon, backup/restore. |
| Runtime secrets có được cấp đúng service? | Secret grants, không in/mount credential thừa. |
| API và dependency readiness đã được định nghĩa? | Healthcheck, Redis readiness, retry/reconnect. |
| Gateway chịu được API container đổi IP? | DNS refresh/service discovery và proxy route test. |
| Có kế hoạch xử lý downtime/in-flight request? | Graceful shutdown, traffic routing, error budget. |
| Đã chụp container ID/image ID trước deploy? | `snapshot`, logs, thời điểm UTC. |
| Đã hoàn tất pull/build trước `up`? | Image tồn tại và từ nguồn được phép. |
| Chỉ reconcile những service cần thiết? | `up`/target/flags được review. |
| Có chụp trạng thái sau deploy? | IDs, `ps -a`, health và log theo service. |
| Có test image **và** runtime config? | `/api/info` + smoke/read-only prod probes. |
| Có kiểm tra dữ liệu vẫn đúng? | Counter/DB query hoặc nghiệp vụ có kiểm soát. |
| Có kế hoạch rollback tương thích schema? | Image + config bản trước, migration/data plan. |
| Không dùng `down -v`/prune để deploy? | Cleanup policy chỉ với disposable resource. |
| Nếu lỗi, đã thu bằng chứng trước rollback? | Logs, ps, inspect, exit code, test result. |
| Release được ghi nhận đúng phạm vi? | Commit, digest, config revision, thời điểm, người duyệt. |

**Ghi nhớ:** **Image mới và cấu hình mới không tự biến container đang chạy thành phiên bản mới.** `docker compose build`/`pull` chuẩn bị image; `docker compose up -d` đối chiếu image/config mong muốn với container hiện tại và có thể **recreate đúng những service cần thay**, trong khi service không đổi thường giữ container ID. `restart` chỉ khởi động lại container cũ, không thay image hoặc environment lúc create. Hãy đo container ID, image ID, runtime version/config và smoke test trước/sau, giữ volume/data an toàn, tránh pull/recreate những service không thuộc release và chuẩn bị downtime/rollback như một phần kế hoạch triển khai **trên một host**.





