# Tăng replica của API và kiểm tra định tuyến cùng giới hạn tài nguyên bằng Docker Compose

## Mục tiêu và bối cảnh

Bạn có một API xử lý request HTTP, một gateway nhận traffic từ người dùng và Redis lưu trạng thái dùng chung. Khi số request tăng, bạn muốn tạo thêm bản sao API trên **một Docker host** mà không mở thêm nhiều cổng host, không nhân bản Redis một cách vô ý và không làm API replicas ghi dữ liệu mâu thuẫn. Nhưng nhìn thấy ba container `api` trong `docker compose ps` mới chỉ là **một phần** của kết quả: gateway có phân phối traffic đến cả ba container không, mỗi replica đã healthy chưa, resource limits được áp dụng thật chưa và mức tải tổng có phù hợp sức chứa host không?

Bài này thuộc chương **Thực hành tổng hợp** của module `DEVOPS_DOCKER_COMPOSE`. Nội dung liên kết các kỹ năng: khai báo service, build image, Docker DNS, network, named volume, environment, healthcheck, dependency, lifecycle, profiles, scale và quan sát giới hạn CPU/RAM/PID. Đây là **bài lab tích hợp có tiêu chí PASS/FAIL** chứ không chỉ một bộ lệnh `up --scale`.

### Kết quả cần đạt

Sau khi hoàn thành, bạn có thể:

1. Giải thích sự khác biệt giữa **scale số container API** và **scale toàn bộ hệ thống/DB**, cũng như giới hạn của scale trên một host.
2. Dùng `docker compose up -d --scale api=3` để vận hành nhiều bản sao cùng một service mà không khai báo thêm ba service riêng.
3. Thiết kế API **stateless ở tầng xử lý HTTP**, dùng Redis cho counter chung để replica nào nhận request cũng thấy cùng dữ liệu.
4. Hiểu điều kiện để service có thể scale: không đặt `container_name` cho service API, không cố publish cùng fixed host port cho mọi replica, không mount data directory chỉ hỗ trợ một writer vào nhiều process.
5. Dùng network nội bộ và hostname `api` để gateway truy cập các replicas qua Docker DNS; phân biệt **service discovery** với **load balancing thực tế**.
6. Tạo Nginx upstream, nhận biết việc upstream phân giải hostname lúc nạp config có thể không tự cập nhật khi replica tăng/giảm; reload gateway một cách có kiểm soát sau khi các replica healthy.
7. Kiểm tra số replica bằng `docker compose ps -q api`, health status và container identity bằng `docker inspect`.
8. Gửi hàng chục request qua gateway, thống kê `instance` của từng response để xác nhận traffic được phân phối và phân biệt kết quả phân phối với một lời hứa “cân bằng tuyệt đối”.
9. Khai báo `cpus`, `mem_limit`, `pids_limit` cho API; xác minh hiệu lực bằng `docker inspect` và quan sát `docker stats --no-stream`.
10. Hiểu **giới hạn theo từng container**: tăng từ 1 lên 3 replicas cũng tăng ngân sách tài nguyên danh nghĩa của API; giới hạn không phải reservation và không tự bổ sung CPU/RAM vật lý.
11. Thực hành tải CPU vừa phải, có giới hạn số request/độ nặng, không dùng stress vô hạn hoặc cố tình OOM trên host chia sẻ.
12. Scale về 1 replica, đồng bộ lại gateway upstream, xác minh Redis vẫn giữ counter và xử lý cảnh báo stale IP, 502 hoặc replica unhealthy.
13. Viết runbook và bảng chấm điểm có bằng chứng: config hợp lệ, số replica, phân phối request, resource cap, health, state chung, logs, cleanup và giới hạn thực nghiệm.

> **An toàn:** Chỉ thực hiện trên Docker Engine/host lab được phép sử dụng. API và Redis trong ví dụ **không có authentication**, vì vậy Nginx chỉ publish trên `127.0.0.1` và Redis/API chỉ nằm trong Docker network. Không đưa stack nguyên trạng lên Internet hoặc production. Dù lab có giới hạn CPU/RAM/PID, nhiều replicas vẫn có thể chiếm tài nguyên; đừng chạy load test trên daemon chứa workload quan trọng.

## 1. Hiểu bài toán scale trước khi mở terminal

### 1.1. Một service, nhiều container

Trong Compose, khai báo:

~~~yaml
services:
  api:
    image: example/api:approved
~~~

và chạy:

~~~bash
docker compose up -d --scale api=3
~~~

có nghĩa Compose cố tạo **ba container** dựa trên cùng service definition `api`. Nó **không** tạo ba file YAML mới và cũng không đảm bảo có ba máy chủ vật lý: cả ba replicas của lab đều chạy trên **một Docker daemon/host**.

Sơ đồ đích:

~~~mermaid
flowchart LR
    Client["curl / browser<br/>127.0.0.1:8080"] --> GW["gateway:80<br/>Nginx"]
    GW --> A1["api replica A<br/>:8000"]
    GW --> A2["api replica B<br/>:8000"]
    GW --> A3["api replica C<br/>:8000"]
    A1 --> Redis["redis:6379<br/>counter chung"]
    A2 --> Redis
    A3 --> Redis
    Redis --> Vol[("named volume<br/>redis_data")]
~~~

**Chú ý:** `gateway` vẫn là **một** container trong lab, Redis vẫn là **một** container và host vẫn là **một** điểm lỗi duy nhất. Tăng API replicas có thể cải thiện năng lực/khả năng chịu lỗi ở tầng API trong một số tình huống, nhưng **không** làm Nginx, Redis, disk, network hay host có high availability.

### 1.2. Scale có ích khi API stateless

Nếu session người dùng hoặc counter nằm trong RAM riêng của từng API instance, request được route sang replica khác có thể thấy state khác. Lab chọn:

- API process chỉ giữ cấu hình, connection pool và xử lý request.
- Counter nằm trong **một Redis** mà tất cả replicas cùng truy cập qua hostname `redis`.
- API trả hostname container trong field `instance` để quan sát routing.
- API replicas **không cùng mount data directory Redis**. Redis là service riêng có named volume riêng.

Đây là ví dụ **stateless ở tầng HTTP** — không có nghĩa toàn bộ hệ thống không còn state. Redis vẫn có state và phải được bảo vệ bằng volume, backup, security và sizing.

### 1.3. Scale không tự tạo load balancer

Một client trong cùng Compose network có thể truy cập hostname `api`. Với nhiều replicas, Docker embedded DNS của user-defined network thường có thể trả các địa chỉ container tương ứng. Nhưng việc **chọn backend** phụ thuộc client/proxy, caching DNS và cách giữ connection.

Ví dụ:

- Một client resolve `api` một lần rồi luôn dùng IP đầu tiên có thể dồn request vào một replica.
- Một Nginx cấu hình upstream hostname tĩnh thường resolve lúc nạp/reload config; sau khi scale, danh sách địa chỉ cũ có thể **không cập nhật**.
- Một proxy có service discovery/dynamic resolver hoặc được reload đúng lúc có thể nhìn thấy nhiều backend và phân phối request.
- HTTP keep-alive, sticky session và long-lived WebSocket/gRPC có thể tạo phân phối không đều ngay cả khi upstream có nhiều địa chỉ.

**Vì thế tiêu chí bài lab:** Không chỉ đếm container, mà phải **đếm instance IDs xuất hiện trong hàng loạt response qua cổng gateway**.

## 2. Các ràng buộc kỹ thuật trước khi scale

### 2.1. Không đặt `container_name` trên API

Đây là cấu hình **không phù hợp với `--scale api=3`**:

~~~yaml
services:
  api:
    image: example/api:approved
    container_name: my-one-api
~~~

`container_name` áp đặt tên Docker container duy nhất. Compose không thể dùng cùng tên đó cho ba replicas. Không đặt trường này trong API của lab; để Compose quản lý danh tính container theo project/service/replica.

Không hard-code giả định tên vật lý `project-api-1` hay thứ tự index để phục vụ request. Trong bài, ứng dụng dùng hostname container để nhận biết replica, còn lệnh `docker compose ps -q api` để liệt kê IDs thực tế.

### 2.2. Không publish cố định host port cho từng API replica

Cấu hình sau không thể cho nhiều replicas cùng bind một host IP/port:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8000:8000"
~~~

Hai containers không thể cùng bind `127.0.0.1:8000` trên một host theo cách này. Bạn có thể dùng cổng host được cấp phát động trong các bài khác, nhưng lab này **không publish API** ra host: chỉ `gateway` publish `127.0.0.1:8080`, còn tất cả API instances lắng nghe **container port 8000** trên network `backend`.

Tương tự, `expose` trong Compose không phải `ports` host binding; các service cùng user-defined network có thể kết nối tới port process lắng nghe bên trong network, không cần publish host port.

### 2.3. Cùng service config chưa chắc cùng dữ liệu

Mỗi API replica nhận cùng image, environment, network và limits; hostname/container ID riêng. Nếu một service có:

~~~yaml
volumes:
  - ./state:/app/state
~~~

thì ba replicas cùng nhìn một host path, có nguy cơ race/corruption nếu ứng dụng không có cơ chế multi-writer phù hợp. Thí nghiệm chọn **Redis làm chủ sở hữu duy nhất của named volume**, không cho API trực tiếp ghi chung file dữ liệu.

### 2.4. Không trộn `deploy.replicas`, `--scale` và autoscaling mà chưa định nghĩa policy

Lab dùng **CLI `--scale api=N`** làm nguồn quyết định số replica. Không khai báo thêm `deploy.replicas` gây mâu thuẫn trong file mẫu. Các trường `deploy.replicas`, `deploy.resources` và cơ chế tương thích của local Compose có khác biệt theo phiên bản/implementation; không coi chúng là hệ thống orchestration tự động.

`docker compose up --scale` là thao tác **manual scale**. Compose không tự xem CPU đang cao rồi tăng replica như một Horizontal Pod Autoscaler của hệ thống orchestration. Muốn automation/HA production phải có controller, capacity, proxy discovery và rollback logic riêng.

## 3. Cấu trúc project thực hành

~~~text
compose-api-replicas-lab/
├── compose.yaml
├── .env.lab
├── .gitignore
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   ├── requirements.txt
│   └── server.py
├── nginx/
│   └── default.conf
└── tests/
    ├── distribution.py
    └── load.py
~~~

**Chỉ có các file mã/config được nêu trong bài này mới cần tạo ở thư mục lab**. Không đọc hoặc sửa file module/course khác. Những ví dụ lệnh shell ở đây dành cho Bash trên Linux/macOS/WSL với Docker Compose v2.

Từ một thư mục thử nghiệm **không chứa dữ liệu quan trọng**:

~~~bash
mkdir -p compose-api-replicas-lab/api
mkdir -p compose-api-replicas-lab/nginx
mkdir -p compose-api-replicas-lab/tests
cd compose-api-replicas-lab
~~~

### 3.1. `.env.lab`

~~~dotenv
APP_ENV=lab
API_TAG=local
API_RELEASE=lab-1
WEB_PORT=8080
EXPECTED_REPLICAS=1
REQUESTS=60
LOAD_REQUESTS=40
LOAD_CONCURRENCY=6
CPU_ITERATIONS=150000
~~~

Những biến này **không nhạy cảm**. Một số biến ảnh hưởng Compose model (image tag, build arg, runtime env, host port); một số chỉ cấp kỳ vọng/tải cho tester. `--env-file .env.lab` không tự truyền tất cả biến vào container: cần mapping `services.<name>.environment`.

Lưu ý `EXPECTED_REPLICAS` **không tự thay đổi số container**. Số container thực phải được đặt bằng `--scale api=N`. Khi chuyển từ một sang ba replicas, ta giữ `.env.lab` ổn định và truyền `-e EXPECTED_REPLICAS=3` **chỉ cho container `probe`** bằng `docker compose run`; điều này đổi mục tiêu kiểm thử, không kích hoạt scaling. Nếu không đặt đúng kỳ vọng, phép thử sẽ báo mismatch dù gateway có thể vẫn định tuyến đúng.

### 3.2. `.gitignore`

~~~gitignore
.env.local
.env.production
secrets/
artifacts/
__pycache__/
*.pyc
~~~

Bài dùng `.env.lab` vì không chứa secrets. Với hệ thống thật, không commit registry password, Redis credential, TLS private key hoặc token vào Compose file/.env, logs hay image. `.gitignore` không thu hồi secret đã từng commit.

## 4. API Python stateless về request, dùng Redis giữ counter chung

### 4.1. `api/requirements.txt`

~~~text
redis==5.2.1
~~~

Phiên bản này minh họa việc pin dependency trực tiếp cho bài lab. Không có nghĩa đây là bản đã được quét và phê duyệt cho production; pipeline thật cần lockfile/scan/base image pin digest và cập nhật có kiểm soát.

### 4.2. `api/Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

ARG API_RELEASE=lab-1

WORKDIR /app

ENV API_RELEASE=${API_RELEASE} \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY server.py /app/server.py

EXPOSE 8000
CMD ["python", "-u", "/app/server.py"]
~~~

`API_RELEASE` là nhãn phiên bản build minh họa, không phải secret. API không yêu cầu root để listen `8000` hay đọc source. Image được **build một lần** rồi các replicas dùng cùng image ID. Việc scale không có nghĩa build ra ba images khác nhau.

### 4.3. `api/.dockerignore`

~~~dockerignore
__pycache__/
*.pyc
.env
.env.*
secrets/
artifacts/
~~~

Lệnh build dùng `./api` làm context, do đó `.dockerignore` cần ở `api/.dockerignore`. Nó giúp tránh gửi dữ liệu không cần thiết vào build context, không thay quy trình bảo vệ secrets đã lộ.

### 4.4. `api/server.py`

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit
import hashlib
import json
import os
import socket
import time

from redis import Redis
from redis.exceptions import RedisError

INSTANCE = socket.gethostname()
API_RELEASE = os.getenv("API_RELEASE", "unknown")
APP_ENV = os.environ["APP_ENV"]

redis_client = Redis(
    host=os.getenv("REDIS_HOST", "redis"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2,
)


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, data):
        payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        parsed = urlsplit(self.path)
        path = parsed.path

        try:
            if path == "/healthz":
                # Readiness có kiểm tra Redis, không chỉ TCP listener.
                redis_client.ping()
                self.send_json(200, {"status": "ready"})

            elif path == "/whoami":
                self.send_json(200, {
                    "instance": INSTANCE,
                    "release": API_RELEASE,
                    "environment": APP_ENV,
                })

            elif path == "/counter":
                value = int(redis_client.get("hit_count") or 0)
                self.send_json(200, {"counter": value})

            elif path == "/cpu":
                params = parse_qs(parsed.query)
                raw_value = params.get("iterations", ["150000"])[0]
                try:
                    iterations = int(raw_value)
                except ValueError:
                    self.send_json(400, {"error": "invalid iterations"})
                    return

                # Chặn việc dùng endpoint demo để chạy CPU vô hạn.
                if not 1000 <= iterations <= 500000:
                    self.send_json(400, {
                        "error": "iterations must be 1000..500000"
                    })
                    return

                started = time.perf_counter()
                digest = hashlib.sha256()
                for _ in range(iterations):
                    digest.update(b"bounded-cpu-lab")
                elapsed = time.perf_counter() - started

                self.send_json(200, {
                    "instance": INSTANCE,
                    "iterations": iterations,
                    "elapsed_seconds": round(elapsed, 3),
                    "digest_prefix": digest.hexdigest()[:12],
                })

            else:
                self.send_json(404, {"error": "not found"})

        except RedisError as exc:
            print("Redis request error:", type(exc).__name__, flush=True)
            self.send_json(503, {"error": "redis unavailable"})

    def do_POST(self):
        if urlsplit(self.path).path != "/hit":
            self.send_json(404, {"error": "not found"})
            return

        try:
            value = int(redis_client.incr("hit_count"))
            self.send_json(200, {
                "instance": INSTANCE,
                "counter": value,
            })
        except RedisError as exc:
            print("Redis write error:", type(exc).__name__, flush=True)
            self.send_json(503, {"error": "redis unavailable"})

    def log_message(self, fmt, *args):
        # Không log request body/credential; đây chỉ là lab HTTP.
        print("api:", fmt % args, flush=True)


if __name__ == "__main__":
    print(
        f"API {API_RELEASE} instance={INSTANCE} listening :8000",
        flush=True,
    )
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

### 4.5. Giải thích đường HTTP

| Endpoint | Chức năng | Ý nghĩa trong bài scale |
|---|---|---|
| `GET /healthz` | PING Redis, trả 200 nếu sẵn sàng | Healthcheck của **từng API replica**. |
| `GET /whoami` | Trả hostname container, release, môi trường | Đếm các backend thực sự nhận request. |
| `GET /counter` | Đọc counter chung từ Redis | Chứng minh state nằm ngoài replica API. |
| `POST /hit` | Tăng counter bằng lệnh Redis `INCR` | Gửi tới replica nào cũng tăng cùng key. |
| `GET /cpu?iterations=150000` | Hash có số vòng lặp tối đa 500.000 | Tạo tải CPU **có giới hạn** để quan sát throttling/stats. |

`INSTANCE` lấy từ hostname container khi process start, thông thường phân biệt các replicas trong cùng một service. **Không dùng PID hoặc thứ tự request** để định danh replica: nhiều containers có thể có cùng PID 1 trong namespace riêng, còn các request không đảm bảo được gửi theo thứ tự replica.

Endpoint `/cpu` trong lab **không bảo vệ bằng authentication**. Chỉ publish gateway trên loopback, không mở ra Internet. Khi test hiệu năng thật, không dùng một endpoint cố tình tính toán CPU ngoài phạm vi lab có kiểm soát.

## 5. Nginx gateway định tuyến tới các replicas

File `nginx/default.conf`:

~~~nginx
upstream api_pool {
    # Docker DNS phân giải service "api" khi Nginx nạp/reload config.
    # Nếu DNS trả nhiều IP, Nginx dùng các địa chỉ backend đó.
    server api:8000;
}

server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://api_pool;

        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header Connection "close";

        proxy_connect_timeout 3s;
        proxy_read_timeout 20s;
    }
}
~~~

Trong cấu hình này, Nginx **không tự động cập nhật danh sách IP upstream vô thời hạn**. Khi tăng/giảm replicas hoặc API containers đổi IP, cần kiểm tra rồi **reload gateway** để resolve hostname `api` lại.

Lệnh:

~~~bash
docker compose -p scale-api-lab --env-file .env.lab \
  -f compose.yaml exec -T gateway nginx -t

docker compose -p scale-api-lab --env-file .env.lab \
  -f compose.yaml exec -T gateway nginx -s reload
~~~

Điều kiện: gateway đã running, API replicas đích đã healthy và đang có DNS records. `nginx -t` chỉ xác minh cú pháp/cấu hình có thể nạp, **không** xác nhận mọi backend healthy. Nếu reload fail hoặc phân phối vẫn chỉ tới một instance, phải kiểm tra hostname resolution, Nginx upstream, logs và phiên bản Nginx; không gán PASS chỉ vì service có ba containers.

**Vì sao chọn cách reload thay vì mount Docker socket?** Một reverse proxy có tích hợp Docker API có thể tự khám phá containers, nhưng thường cần quyền xem metadata Docker. Quyền Docker socket rất nhạy cảm; bài chủ động dùng Docker DNS và reload để không cho proxy truy cập Docker daemon.

### Giới hạn của proxy Nginx tĩnh

- Nếu khởi động khi chỉ có 1 API, upstream ban đầu có thể chỉ chứa 1 IP.
- Sau khi scale lên 3, gateway có thể tiếp tục dùng danh sách cũ cho đến khi reload.
- Khi scale xuống 1, IP các replicas bị xóa có thể còn trong cấu hình cũ, gây 502 đến khi reload.
- DNS response/order, keep-alive hoặc state health từng backend có thể làm tỷ lệ request không đều.
- Dùng Nginx/DNS như ví dụ không tự tạo zero-downtime rollout; request giữa chừng vẫn có thể lỗi.

Các hệ thống cần service discovery tự động có thể chọn resolver/upstream dynamics của một Nginx version phù hợp, proxy khác hoặc orchestrator, nhưng phải kiểm thử cụ thể. Ở bài này, **reload là bước bắt buộc trong runbook scale** và giúp người học quan sát vì sao router không đồng nghĩa replica count.

## 6. File `compose.yaml` cho toàn bộ stack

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
      retries: 10
      start_period: 5s

  api:
    image: "scale-lab-api:${API_TAG:-local}"
    build:
      context: ./api
      args:
        API_RELEASE: "${API_RELEASE:-lab-1}"
    environment:
      APP_ENV: "${APP_ENV:?Set APP_ENV}"
      REDIS_HOST: redis
      REDIS_PORT: "6379"
      PYTHONDONTWRITEBYTECODE: "1"
    read_only: true
    tmpfs:
      - /tmp
    user: "65534:65534"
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
      retries: 10
      start_period: 5s
    cpus: 0.50
    mem_limit: 128m
    pids_limit: 128
    restart: "no"
    stop_grace_period: 10s

  gateway:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:80"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
    networks:
      - backend
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test:
        - CMD-SHELL
        - "wget -q -O /dev/null http://127.0.0.1/healthz || exit 1"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  probe:
    image: python:3.12-alpine
    profiles: ["tests"]
    networks:
      - backend
    volumes:
      - ./tests:/tests:ro
    environment:
      EXPECTED_REPLICAS: "${EXPECTED_REPLICAS:-1}"
      EXPECTED_ENV: "${APP_ENV:?Set APP_ENV}"
      EXPECTED_RELEASE: "${API_RELEASE:-lab-1}"
      REQUESTS: "${REQUESTS:-60}"
    depends_on:
      gateway:
        condition: service_healthy
    command: ["python", "-u", "/tests/distribution.py"]

  load:
    image: python:3.12-alpine
    profiles: ["tests"]
    networks:
      - backend
    volumes:
      - ./tests:/tests:ro
    environment:
      LOAD_REQUESTS: "${LOAD_REQUESTS:-40}"
      LOAD_CONCURRENCY: "${LOAD_CONCURRENCY:-6}"
      CPU_ITERATIONS: "${CPU_ITERATIONS:-150000}"
    depends_on:
      gateway:
        condition: service_healthy
    command: ["python", "-u", "/tests/load.py"]

networks:
  backend:

volumes:
  redis_data:
~~~

### 6.1. Vì sao cấu hình này cho phép `--scale api=3`?

- Không có `container_name` trên `api`.
- `api` không có `ports` publish fixed host binding; tất cả containers vẫn lắng nghe port 8000 **trong namespace của từng container**.
- `api` chỉ được nối mạng `backend`, chung Docker DNS hostname `api`.
- `api` **không** mount Redis data directory; chỉ `redis` gắn `redis_data:/data`.
- Tất cả replicas nhận cùng build/image reference và runtime environment, nhưng có container ID/hostname khác nhau.
- Healthcheck được thực thi **cho từng container**, không chỉ service name.
- `cpus`, `mem_limit`, `pids_limit` được áp dụng **cho từng replica container** theo hỗ trợ Docker Compose/Engine mục tiêu.

### 6.2. Vì sao không thêm `deploy.replicas: 3`?

Bài sử dụng manual CLI scaling làm đối tượng đánh giá, không đưa thêm cơ chế khác vào Compose model. Một số Compose phiên bản có khả năng đọc `deploy.replicas`; tuy nhiên nếu khai báo một số rồi chạy `--scale` khác, cần hiểu precedence/quy tắc tương thích theo implementation. Thí nghiệm rõ ràng hơn khi **số replicas hoàn toàn nằm trong lệnh `up --scale api=N`**, còn YAML giữ service definition duy nhất.

### 6.3. Tài nguyên nào không nhân lên cùng API?

| Thành phần | Khi scale API 1 → 3 | Ghi chú |
|---|---|---|
| API container | Từ 1 thành 3 | Mỗi container có identity và caps riêng. |
| API image | Vẫn có thể cùng **một image ID** | Không tạo ba image artifacts khác nhau. |
| Redis container | Vẫn 1 | Chưa scale database; có thể thành nút nghẽn. |
| Redis named volume | Vẫn một volume | Bảo toàn counter theo project; không gọi `down -v`. |
| Gateway container | Vẫn 1 | Cần reload để cập nhật upstream IPs trong lab. |
| Network `backend` | Một logical network của project | Thêm endpoints/container IPs. |
| Host port `8080` | Vẫn một binding loopback | Chỉ gateway publish. |
| Healthcheck | Ba probes API riêng | Gateway health không thay kiểm tra từng API. |
| CPU/RAM vật lý host | **Không tự tăng** | Chỉ thay số container có thể cạnh tranh tài nguyên. |

### 6.4. Giới hạn rõ của model

`cpus: 0.50` là CPU quota tương đương khoảng nửa CPU logic cho **mỗi API container** khi có workload thực, không phải reserve trước nửa core cứng. `mem_limit: 128m` là hard memory limit cho từng API container; `pids_limit: 128` giới hạn số tasks/processes theo cơ chế của Engine/cgroup.

Các trường này có thể gặp khác biệt hỗ trợ trên OS/Engine/Compose version; bài sẽ dùng `docker inspect` kiểm tra, không suy ra “đã enforce” chỉ vì YAML hợp lệ. Trên Docker Desktop, quota chịu thêm giới hạn tài nguyên của VM.

### 6.5. `restart: "no"` trong lab

Chúng ta chọn restart policy `no` cho API để khi có failure, container không lặng lẽ restart rồi che tình trạng. Trong production, policy có thể khác và phải đi cùng monitoring/health/alert. Dù `restart: always` hoặc `unless-stopped` được chọn, Compose **không tự scale thêm replicas** khi CPU cao.

## 7. Viết phép thử phân phối request và trạng thái Redis chung

File `tests/distribution.py`:

~~~python
from collections import Counter
from urllib.request import Request, urlopen
import json
import os

BASE = "http://gateway"
EXPECTED_REPLICAS = int(os.environ["EXPECTED_REPLICAS"])
EXPECTED_ENV = os.environ["EXPECTED_ENV"]
EXPECTED_RELEASE = os.environ["EXPECTED_RELEASE"]
REQUESTS = int(os.environ.get("REQUESTS", "60"))

if not 1 <= EXPECTED_REPLICAS <= 5:
    raise SystemExit("EXPECTED_REPLICAS must be in 1..5")
if not 10 <= REQUESTS <= 200:
    raise SystemExit("REQUESTS must be in 10..200")


def get_json(path):
    with urlopen(BASE + path, timeout=8) as response:
        assert response.status == 200
        return json.load(response)


def post_json(path):
    req = Request(BASE + path, data=b"", method="POST")
    with urlopen(req, timeout=8) as response:
        assert response.status == 200
        return json.load(response)


counts = Counter()

for _ in range(REQUESTS):
    data = get_json("/whoami")
    assert data["environment"] == EXPECTED_ENV, data
    assert data["release"] == EXPECTED_RELEASE, data
    counts[data["instance"]] += 1

before = get_json("/counter")["counter"]

write_instances = Counter()
for _ in range(5):
    response = post_json("/hit")
    write_instances[response["instance"]] += 1

after = get_json("/counter")["counter"]
assert after == before + 5, (before, after)

print("ROUTING_INSTANCES", json.dumps(dict(counts), sort_keys=True))
print("WRITE_INSTANCES", json.dumps(dict(write_instances), sort_keys=True))
print(f"REDIS_COUNTER before={before} after={after}")

if len(counts) != EXPECTED_REPLICAS:
    raise SystemExit(
        f"ROUTING_FAIL expected={EXPECTED_REPLICAS} observed={len(counts)}; "
        "check API health, gateway DNS/upstream and Nginx reload"
    )

print(f"DISTRIBUTION_PASS replicas={len(counts)} requests={REQUESTS}")
~~~

Phép thử gồm ba tầng độc lập:

1. **Routing:** Gửi 60 request qua hostname `gateway`, đếm các container hostname mà `/whoami` trả về. Scale ba replicas chỉ đạt nếu nhận đủ **ba hostname phân biệt**, không phải chỉ một backend nhận toàn bộ traffic.
2. **Phiên bản và môi trường:** Mọi response phải cùng `release=lab-1`, `environment=lab`. Một replica cũ có thể làm phân phối đạt ba địa chỉ nhưng vẫn vi phạm tính đồng nhất của release.
3. **Dữ liệu chung:** `GET /counter`, năm lần `POST /hit`, rồi `GET /counter` phải tăng đúng năm. Đây là phép thử state chung qua Redis, không giả định counter ban đầu bằng 0 vì named volume có thể tồn tại.

**Không ép mỗi backend nhận đúng 20/60 request.** Round-robin, DNS, HTTP keep-alive và request duration có thể làm phân phối lệch. Điều kiện của bài là **đủ số backend thực sự nhận request**, không có HTTP error, version/env đúng và counter nhất quán.

**Giới hạn:** Probe không đo availability trong đúng khoảnh khắc scale, không chứng minh throughput tuyến tính, không xác nhận bản backup Redis hay chứng thực API. Các điều đó cần phép thử riêng.

## 8. Viết tải CPU nhỏ, hữu hạn và có thống kê

File `tests/load.py`:

~~~python
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.request import urlopen
import json
import math
import os
import time

BASE = "http://gateway"
TOTAL = int(os.environ.get("LOAD_REQUESTS", "40"))
CONCURRENCY = int(os.environ.get("LOAD_CONCURRENCY", "6"))
ITERATIONS = int(os.environ.get("CPU_ITERATIONS", "150000"))

if not 1 <= TOTAL <= 120:
    raise SystemExit("LOAD_REQUESTS must be 1..120")
if not 1 <= CONCURRENCY <= 8:
    raise SystemExit("LOAD_CONCURRENCY must be 1..8")
if not 1000 <= ITERATIONS <= 500000:
    raise SystemExit("CPU_ITERATIONS must be 1000..500000")


def one_request():
    started = time.perf_counter()
    with urlopen(
        f"{BASE}/cpu?iterations={ITERATIONS}", timeout=20
    ) as response:
        assert response.status == 200
        data = json.load(response)
    assert data["iterations"] == ITERATIONS
    return data["instance"], time.perf_counter() - started


started_all = time.perf_counter()
counts = Counter()
latencies = []

with ThreadPoolExecutor(max_workers=CONCURRENCY) as executor:
    jobs = [executor.submit(one_request) for _ in range(TOTAL)]
    for future in as_completed(jobs):
        instance, elapsed = future.result()
        counts[instance] += 1
        latencies.append(elapsed)

wall = time.perf_counter() - started_all
latencies.sort()
p95_index = max(0, math.ceil(0.95 * len(latencies)) - 1)

print(
    "LOAD_RESULT",
    f"requests={TOTAL}",
    f"concurrency={CONCURRENCY}",
    f"wall_seconds={wall:.3f}",
    f"rps={TOTAL / wall:.2f}",
    f"p95_seconds={latencies[p95_index]:.3f}",
)
print("LOAD_INSTANCES", json.dumps(dict(counts), sort_keys=True))
print("LOAD_PASS")
~~~

`/cpu` có upper bound 500.000 iterations; tester còn giới hạn 120 requests và tám concurrent workers. Bài **không** cố allocate RAM vô hạn, spawn vô hạn threads hoặc làm OOM host để chứng minh memory cap.

Tải CPU dạng này chỉ để quan sát `docker stats` và so sánh tương đối. **Không dùng RPS của Python server lab làm benchmark chính thức**: nó phụ thuộc host cores, Docker Desktop VM, CPU quota, Redis, Nginx, cgroup, warm-up, nguồn tải và nhiều yếu tố khác.

## 9. Preflight với Docker Compose v2 và helper lệnh thống nhất

Các lệnh sau dùng Bash/Linux/macOS/WSL tại thư mục `compose-api-replicas-lab`, nơi đã tạo đủ `compose.yaml`, `.env.lab`, mã API, Nginx và hai tester.

### 9.1. Xem đúng daemon trước khi chạy

~~~bash
docker context show
docker version
docker compose version
~~~

Nếu Docker CLI trỏ sang remote daemon thì host port `127.0.0.1:8080` xuất hiện ở **host của daemon**, không tự xuất hiện trên laptop. Không chạy scale/load trên production daemon không được phê duyệt.

### 9.2. Hàm gọi Compose

~~~bash
dc() {
  docker compose \
    -p scale-api-lab \
    --env-file .env.lab \
    -f compose.yaml \
    "$@"
}
~~~

Tất cả lệnh phải dùng cùng project name `scale-api-lab` và env source. Nếu project này đã tồn tại trên daemon chia sẻ, dừng lại xác minh ownership. Đừng xóa volume hoặc container chỉ để làm lab “sạch”.

### 9.3. Kiểm tra cấu hình hiệu lực

~~~bash
dc config -q
dc config --services
dc config --images
dc config --volumes
~~~

Trong output `config`, phải nhận thấy:

- `api` có `build: ./api`, `image: scale-lab-api:local`, CPU 0.5, memory 128m, PIDs 128, và **không có `container_name`/`ports`**.
- `gateway` publish loopback 8080, mount `nginx/default.conf`, có healthcheck.
- `redis` có named volume và healthcheck.
- `api` thuộc `backend`; `probe`/`load` dùng profile `tests`.
- Không có `deploy.replicas` mâu thuẫn với số `--scale` ở CLI.

`config -q` chỉ xác thực model, **không chứng minh container đã được tạo, cgroups đã enforce hoặc gateway cân bằng tải**. Một số CLI có thể liệt kê cả services dùng profile ở `config --services`; đừng suy chúng tự chạy mặc định.

## 10. Khởi động với một API replica

### 10.1. Build và up

~~~bash
dc up -d --build --scale api=1
dc ps -a
dc logs --timestamps --no-color --tail=80 redis api gateway
~~~

`--build` bảo đảm lệnh dùng mã API Dockerfile của lab thay vì vô tình chỉ dùng tag local cũ. Các image Redis/Nginx/Python có thể cần được pull ở lần đầu.

### 10.2. Hàm đợi **từng** API replica healthy

~~~bash
wait_api_healthy() {
  local wanted="$1"
  local deadline=$((SECONDS + 90))
  local -a ids
  local id status
  local all_ok

  while (( SECONDS < deadline )); do
    mapfile -t ids < <(dc ps -q api)

    if (( ${#ids[@]} == wanted )); then
      all_ok=1

      for id in "${ids[@]}"; do
        status="$(
          docker inspect -f \
            '{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' \
            "$id"
        )" || {
          all_ok=0
          break
        }

        if [ "$status" != "healthy" ]; then
          all_ok=0
          break
        fi
      done

      if (( all_ok == 1 )); then
        echo "API_HEALTHY replicas=$wanted"
        return 0
      fi
    fi

    sleep 2
  done

  echo "TIMEOUT: API replicas not healthy" >&2
  dc ps -a
  dc logs --no-color --tail=100 api redis
  return 1
}
~~~

Hàm này đếm đúng số container API `running` và xem `State.Health.Status` của **từng container**. Nó không chỉ kiểm tra một gateway healthy rồi suy ra toàn bộ replicas tốt.

~~~bash
wait_api_healthy 1

dc port gateway 80
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/whoami
curl -i http://127.0.0.1:8080/counter
~~~

`/whoami` sẽ chứa hostname container thật, release `lab-1` và environment `lab`. Không hard-code hostname minh họa trong assertions.

### 10.3. Chạy probe với kỳ vọng một replica

~~~bash
dc --profile tests run --rm -T \
  -e EXPECTED_REPLICAS=1 \
  probe
~~~

`run -e EXPECTED_REPLICAS=1` chỉ override **environment của container tester** trong lần chạy này, không đổi số API instances. Vì vậy có thể giữ `.env.lab` không đổi khi chuyển các kịch bản.

Kỳ vọng có `DISTRIBUTION_PASS replicas=1 requests=60` và Redis counter tăng năm. Test không bắt đầu counter từ 0 nếu volume tồn tại từ lần trước.

### 10.4. Chụp container IDs ban đầu

~~~bash
api_before="$(dc ps -q api)"
redis_before="$(dc ps -q redis)"
gateway_before="$(dc ps -q gateway)"

printf 'api_before=%s\n' "$api_before"
printf 'redis_before=%s\n' "$redis_before"
printf 'gateway_before=%s\n' "$gateway_before"
~~~

Khi API mới có một replica, `api_before` là một ID. Sau scale ba replicas, `ps -q api` trả nhiều ID, nên phải xử lý như **danh sách**.

## 11. Scale từ một lên ba replicas

### 11.1. Tăng số container

~~~bash
dc up -d --no-build --scale api=3
wait_api_healthy 3
dc ps -a
~~~

Lệnh sử dụng cùng image API đã build, không yêu cầu build ba image riêng. Redis và gateway vẫn một container mỗi service khi không có thay đổi khác. Không thêm `--force-recreate` chỉ để scale, vì nó tăng phạm vi can thiệp.

### 11.2. Đếm container IDs và image IDs

~~~bash
mapfile -t api_ids < <(dc ps -q api)

printf 'Running API replicas: %s\n' "${#api_ids[@]}"

for id in "${api_ids[@]}"; do
  docker inspect --format \
    '{{.Name}} id={{.Id}} image_id={{.Image}} created={{.Created}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' \
    "$id"
done
~~~

Kỳ vọng ba container IDs riêng, trạng thái healthy và cùng image ID. Nếu thiếu replica hoặc một instance unhealthy, dừng ở bước này để xem `dc logs api`, `ps -a`, Docker events và tài nguyên host.

### 11.3. Kiểm tra API cũ có được giữ không

~~~bash
original_present=no
for id in "${api_ids[@]}"; do
  if [ "$id" = "$api_before" ]; then
    original_present=yes
  fi
done
echo "Original API container retained: $original_present"
~~~

Thông thường Compose giữ replica cũ rồi thêm hai nếu image/config không đổi. Nhưng nếu pipeline đã rebuild/pull, cấu hình bị nội suy khác hoặc có người dùng `--force-recreate`, cả ID cũ có thể thay; bằng chứng container thực tế quan trọng hơn dự đoán.

### 11.4. Port host vẫn chỉ thuộc gateway

~~~bash
dc port gateway 80
~~~

`dc port api 8000` không có published port trong lab. Mỗi API dùng container port 8000 **trong network namespace riêng**, nên không có host port collision.

## 12. Nginx phải cập nhật upstream sau khi scale

Nginx đã start khi có một API, và cấu hình upstream `server api:8000` thường được DNS resolve khi Nginx nạp config. Vì vậy chỉ tăng số container có thể khiến gateway **vẫn gửi mọi request đến IP cũ**.

Sau khi `wait_api_healthy 3` đạt:

~~~bash
dc exec -T gateway nginx -t
dc exec -T gateway nginx -s reload
dc logs --timestamps --no-color --tail=80 gateway
~~~

**Nếu `nginx -t` fail, không reload**. Sửa config, xem logs và test lại. `nginx -t` không chứng minh đủ ba backends healthy; nó chỉ kiểm tra khả năng nạp cấu hình.

Docker embedded DNS trên user-defined network thường cung cấp nhiều địa chỉ cho service name với nhiều endpoints; khi Nginx resolve lại, nó có thể cấu hình các địa chỉ này thành nhóm backend. Tuy nhiên DNS/cache/upstream behavior còn phụ thuộc version, network và timing. **Bắt buộc đo response distribution**, không chỉ tuyên bố “có DNS nên đã cân bằng”.

Khi probe sau reload chỉ thấy một instance, kiểm tra:

1. Các container API có đang healthy và gắn vào `backend` không?
2. Gateway reload **sau** khi ba replicas đã tạo và healthy chưa?
3. `dc exec -T gateway nginx -T` có upstream đúng không?
4. Gateway logs có `host not found in upstream`, `connect() failed`, `no live upstreams` hoặc DNS errors không?
5. DNS query từ container cùng network có trả nhiều địa chỉ không (dùng công cụ có sẵn/phù hợp)?
6. Nginx version/upstream có hỗ trợ phương thức discovery mà bạn mong đợi không?

Không mount Docker socket vào gateway chỉ để tự phát hiện replicas; nó tạo rủi ro quyền Docker daemon đáng kể.

## 13. Chứng minh gateway định tuyến tới cả ba replicas

Chạy:

~~~bash
dc --profile tests run --rm -T \
  -e EXPECTED_REPLICAS=3 \
  probe
~~~

Một output **minh họa**, không phải kết quả đã chạy:

~~~text
ROUTING_INSTANCES {"api-A": 19, "api-B": 21, "api-C": 20}
WRITE_INSTANCES {"api-A": 2, "api-B": 2, "api-C": 1}
REDIS_COUNTER before=5 after=10
DISTRIBUTION_PASS replicas=3 requests=60
~~~

Điều kiện PASS:

- Có ba hostname thực tế khác nhau trong 60 HTTP responses qua gateway.
- Tất cả trả cùng release và environment đã kỳ vọng.
- Năm lần `POST /hit` làm Redis counter tăng đúng năm, khi không có writer khác đang thay đổi key.
- Không có HTTP error/timeout trong chính lượt probe ở trạng thái ổn định.

Nếu chỉ có một hostname, **không sửa `EXPECTED_REPLICAS=1` để làm test xanh**. Điều đó bỏ qua mục tiêu của bài. Phải chẩn đoán DNS/upstream, Nginx reload và health.

Kiểm tra state trực tiếp (không publish Redis port):

~~~bash
dc exec -T redis redis-cli GET hit_count
~~~

Bài không dùng session ở RAM API; bất kỳ replica nào cũng có thể đọc/ghi counter chung qua Redis. Tuy vậy Redis vẫn là một data service duy nhất và nút nghẽn/điểm lỗi đơn lẻ.

## 14. Xác minh resource limits **trên từng container API**

Trong `compose.yaml`, API khai báo:

~~~yaml
services:
  api:
    cpus: 0.50
    mem_limit: 128m
    pids_limit: 128
~~~

Các giá trị này không tạo một pool tài nguyên dùng chung cho service `api`. Chúng là giới hạn **theo từng replica** theo khả năng áp dụng của Docker Compose/Engine/cgroups.

### 14.1. Inspect HostConfig thực tế

~~~bash
mapfile -t api_ids < <(dc ps -q api)

for id in "${api_ids[@]}"; do
  docker inspect --format \
    '{{.Name}} memory_bytes={{.HostConfig.Memory}} nanocpus={{.HostConfig.NanoCpus}} cpu_quota={{.HostConfig.CpuQuota}} cpu_period={{.HostConfig.CpuPeriod}} pids_limit={{.HostConfig.PidsLimit}} oom_killed={{.State.OOMKilled}}' \
    "$id"
done
~~~

Thông thường:

- Memory hard limit `128m` hiển thị dưới dạng bytes theo quy ước suffix của Docker.
- CPU quota `0.50` có thể hiện ở `NanoCpus` (xấp xỉ `500000000`) hoặc trong `CpuQuota/CpuPeriod`, tùy implementation.
- `PidsLimit` phản ánh 128.
- `OOMKilled=false` ở một thời điểm chỉ có nghĩa không ghi nhận OOM kill cho container ấy, **không chứng minh** hard memory limit đã được enforce.

Nếu toàn bộ CPU quota fields bằng 0/unset, xem version Compose/Engine, cgroup support, rootless constraints và platform. Không khẳng định YAML đã áp dụng chỉ vì `docker compose config -q` pass.

### 14.2. Xem usage bằng Docker stats

~~~bash
docker stats --no-stream "${api_ids[@]}"
~~~

`stats` hiển thị CPU %, memory usage/limit, PIDs và I/O theo container tại thời điểm lấy mẫu. Một snapshot lúc API idle có thể gần 0 CPU. Muốn quan sát throttling/tải thực tế, chạy load script trong một terminal khác rồi lấy mẫu khi job chưa kết thúc.

### 14.3. Tài nguyên nhóm API tăng theo số replica, không tăng RAM vật lý

| Số replicas | Tổng hạn mức CPU danh nghĩa | Tổng hard memory limits | Tổng PID limits danh nghĩa |
|---|---:|---:|---:|
| 1 | 0,5 CPU | 128 MiB | 128 |
| 2 | 1,0 CPU | 256 MiB | 256 |
| 3 | 1,5 CPU | 384 MiB | 384 |
| 4 | 2,0 CPU | 512 MiB | 512 |

Đây là **phép cộng hạn mức container**, không phải mức CPU/RAM đã dùng, không phải reservation đảm bảo và không phải sức chứa vật lý của host. Redis, Nginx, Docker Engine, hệ điều hành và process khác **chưa được tính** trong bảng. `cpus: 0.50` giới hạn thời gian CPU mỗi container khi nó muốn chạy nhiều hơn; `mem_limit` có thể dẫn tới OOM kill khi usage vượt cgroup limit.

### 14.4. Không suy throughput tăng tuyến tính

Ba replicas có thể không nhanh gấp ba bởi:

- Host thiếu CPU cores hoặc các containers cạnh tranh cùng cores.
- Python GIL giới hạn concurrency CPU-bound trong **một process**, nhưng các container/processes khác nhau có thể song song nếu host đủ CPU.
- Redis vẫn là một service; ghi counter phụ thuộc Redis.
- Gateway duy nhất có throughput/connection overhead riêng.
- Connection reuse, request duration, disk/network, latency và CPU throttling ảnh hưởng kết quả.
- `cpus` là quota, không bảo đảm container luôn được cấp 0,5 CPU khi host quá tải.

Không dùng một phép đo throughput duy nhất làm bằng chứng khả năng mở rộng production.

## 15. Chạy tải có giới hạn và quan sát

Khi đang có ba API replicas và gateway đã reload:

~~~bash
dc --profile tests run --rm -T load
~~~

Trong terminal Bash khác cùng lab (định nghĩa lại `dc` ở terminal đó), khi job load đang chạy:

~~~bash
mapfile -t api_ids < <(dc ps -q api)
docker stats --no-stream "${api_ids[@]}"
~~~

Output load có dạng:

~~~text
LOAD_RESULT requests=40 concurrency=6 wall_seconds=<measured> rps=<measured> p95_seconds=<measured>
LOAD_INSTANCES {"api-A": 13, "api-B": 14, "api-C": 13}
LOAD_PASS
~~~

Các giá trị được đo **phải lấy từ lần chạy thực tế**, không ghi numbers giả trong báo cáo CI. Nếu load job kết thúc quá nhanh để lấy `stats`, có thể lặp lại trong giới hạn đã định, nhưng không tăng request/concurrency vô hạn.

Để so một và ba replicas có ý nghĩa, giữ cùng image, request count, iterations, concurrency và mức tải nền càng giống càng tốt. Ghi:

| Chỉ số | 1 replica | 3 replicas | Diễn giải |
|---|---|---|---|
| API containers healthy | 1 | 3 | Inspect từng container. |
| Unique backends qua gateway | 1 | 3 | Probe, sau khi upstream cập nhật. |
| RPS | Giá trị đo | Giá trị đo | Phụ thuộc host/Redis/gateway. |
| p95 latency | Giá trị đo | Giá trị đo | Chỉ áp dụng trong mẫu tải này. |
| CPU % của từng API | Snapshot | Snapshots | Có thể bị quota throttling. |
| Memory usage/limit mỗi API | Snapshot | Snapshots | Cần xét tổng của nhiều containers. |
| Redis CPU/memory | Snapshot | Snapshot | Có thể là bottleneck. |
| HTTP failures | Số lỗi | Số lỗi | Throughput không hữu ích nếu errors cao. |

Không chạy lệnh load từ host production hoặc tăng concurrency nhiều lần chỉ để “chứng minh 100% CPU”.

## 16. CPU throttling, OOM và PID limit: cách đọc dấu hiệu

### CPU throttling

`cpus: 0.50` hạn chế CPU time quota của mỗi replica. Nếu API muốn xử lý CPU-bound quá mức, kernel có thể throttle và làm tăng latency. Docker stats phản ánh usage nhưng không thay metric chuyên biệt throttle của cgroup. Muốn xác định chính xác phải kết hợp cgroup counters/observability phù hợp platform và một phép thử có điều kiện.

### Memory hard limit

`mem_limit: 128m` là cgroup memory limit theo Docker Engine. Khi container vượt ngưỡng, kernel có thể OOM kill process; nếu container đã bị recreate/remove, trạng thái `OOMKilled` của ID cũ có thể không còn để inspect. Không cần cố tình kích OOM để học.

~~~bash
dc ps -a

for id in "${api_ids[@]}"; do
  docker inspect --format \
    '{{.Name}} status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
    "$id"
done

dc logs --timestamps --no-color --tail=120 api
~~~

Exit code 137 **không tự chứng minh** OOM, vì SIGKILL bởi nguyên nhân khác cũng có thể cho mã tương tự. Hãy đối chiếu `OOMKilled`, daemon/kernel events và thời điểm failure.

### PID limit

`pids_limit: 128` hạn chế số tasks/processes mà container có thể tạo theo cơ chế host. Không coi số này là 128 HTTP requests tối đa; server có thể dùng thread/process pool, nhiều request chia cùng worker hoặc một request tạo nhiều tasks.

### Reservation khác hard cap

Nếu tổ chức dùng `mem_reservation`/`deploy.resources.reservations`, cần xem ngữ nghĩa và khả năng hỗ trợ theo Compose/Engine phiên bản cụ thể. Reservation là tín hiệu/soft threshold tùy runtime, **không phải `mem_limit`**, và không biến local Compose thành scheduler multi-host.

### Điều không nên làm

Không stress RAM vô hạn, không scale hàng trăm containers trên host dùng chung, không mount Docker socket/`--privileged` để “sửa” lỗi quota, không tắt monitoring. Nếu hệ thống quá tải, dừng bài load, giảm mức thử trong phạm vi được phép, giữ logs/metrics và đánh giá host capacity.

## 17. Scale giảm từ ba về một replica và xử lý upstream cũ

Tăng replica chưa đủ; hệ thống vận hành còn phải **scale xuống** mà không nhầm dữ liệu hoặc route tới container đã bị xóa.

### 17.1. Trước khi scale xuống

Ghi nhận container IDs, counter và logs khi đang có ba replicas:

~~~bash
mapfile -t api_ids_before_down < <(dc ps -q api)
redis_id_before_down="$(dc ps -q redis)"
gateway_id_before_down="$(dc ps -q gateway)"

printf 'API before scale-down: %s\n' "${#api_ids_before_down[@]}"
curl -fsS http://127.0.0.1:8080/counter
dc logs --timestamps --no-color --tail=50 api gateway redis
~~~

Những lệnh này không tạo/xóa dữ liệu. Không cần dự đoán API replica index nào sẽ được giữ lại; Compose có thể chọn container để loại bỏ theo quy tắc orchestration.

### 17.2. Thu về một API container

~~~bash
dc up -d --no-build --scale api=1
wait_api_healthy 1
dc ps -a
~~~

Sau đó **reload gateway để loại các địa chỉ upstream cũ**:

~~~bash
dc exec -T gateway nginx -t
dc exec -T gateway nginx -s reload
~~~

Nếu chỉ scale xuống mà không reload, Nginx cấu hình static upstream có thể còn IP của replicas đã bị xóa, gây `502 Bad Gateway` hoặc connection timeout dù API còn lại healthy.

### 17.3. Kiểm tra sau scale-down

~~~bash
dc --profile tests run --rm -T \
  -e EXPECTED_REPLICAS=1 \
  probe

curl -fsS http://127.0.0.1:8080/counter

redis_id_after_down="$(dc ps -q redis)"
gateway_id_after_down="$(dc ps -q gateway)"

printf 'Redis ID unchanged? %s\n' \
  "$([ "$redis_id_before_down" = "$redis_id_after_down" ] && echo yes || echo no)"

printf 'Gateway ID unchanged? %s\n' \
  "$([ "$gateway_id_before_down" = "$gateway_id_after_down" ] && echo yes || echo no)"
~~~

**Kỳ vọng:**

- `dc ps -q api` có một ID, API healthy.
- Distribution probe chỉ thấy một hostname, và counter tiếp tục tăng từ giá trị đã có.
- Redis giữ volume `redis_data`; gateway chỉ reload process config, container ID có thể giữ nguyên.
- Redis/gateway container IDs thường không đổi nếu không có image/config change hoặc thao tác ngoài bài lab.
- Những API replicas bị thu hồi không còn nhận request mới sau gateway reload đúng, nhưng **request đang chạy lúc thu hồi có thể lỗi**.

### 17.4. Cần drainage nếu có request dài

`up --scale api=1` không tự bảo đảm mọi request in-flight ở container sắp bị xóa sẽ hoàn tất. `stop_grace_period` chỉ đặt khoảng chờ trước forced kill; ứng dụng còn phải có signal handling, readiness/draining và shutdown logic phù hợp.

Trong production cần kế hoạch:

1. Chọn replicas rút khỏi traffic, ngừng cấp request mới.
2. Chờ request đang chạy hoàn tất trong thời gian cho phép.
3. Cập nhật service discovery/proxy backend list.
4. Stop containers với grace period phù hợp.
5. Theo dõi 5xx/latency và state còn tồn tại.

**Lab không triển khai đầy đủ traffic draining**; do đó không dùng bài này để chứng minh scale-down zero-downtime.

## 18. Bài thử quan sát chênh lệch giữa replica count và routing

Để hiểu nguy cơ “scale rồi mà gateway không biết”, trong **một lab disposable** bạn có thể so:

| Thời điểm | API containers running/healthy | Nginx upstream đang biết | Phép thử routing |
|---|---:|---|---|
| Sau `--scale api=1` | 1 | Thường 1 IP | 1 unique instance |
| Ngay sau `--scale api=3`, **trước** reload | 3 | Có thể vẫn 1 IP cũ | Có thể vẫn 1 instance |
| Sau `nginx -t` + reload | 3 | Có thể gồm 3 IP nếu DNS trả đủ | Kỳ vọng 3 instances |
| Ngay sau scale xuống 1, **trước** reload | 1 | Có thể còn IP của 3 containers | Có thể có 502 |
| Sau reload scale-down | 1 | Kỳ vọng 1 IP còn tồn tại | 1 instance |

Các ô “có thể” **không phải output đã được đo**. Tùy Nginx/Compose/DNS version, Nginx process restart, cache hoặc upstream resolution timing, hiện tượng cụ thể khác nhau. Mục tiêu là **đo và diễn giải**, không tạo một lỗi 502 cưỡng bức rồi chấm PASS.

**Thao tác an toàn:** Không scale lên xuống trong khi có người dùng thật. Khi đánh giá lỗi trong quá trình thay đổi, chụp HTTP status và logs có giới hạn, không chạy load flood. Kết thúc bằng reload và verify ở trạng thái đích.

## 19. Tổng hợp ý nghĩa của state và volume khi tăng API replicas

### 19.1. API stateless là một lựa chọn kiến trúc

API instances trả `instance` khác nhau nhưng cùng `counter` sau khi đọc Redis. Đó là vì state được đưa ra một service chung, **không** phải Compose tự đồng bộ RAM giữa các replicas.

Nếu ứng dụng web có session đăng nhập:

- Lưu session trong RAM riêng của API có thể làm request qua replica khác thấy trạng thái khác.
- Có thể dùng session store chung, token/identity phù hợp hoặc thiết kế sticky sessions được kiểm soát.
- Sticky sessions **không sửa** vấn đề dữ liệu bất nhất/độc quyền file và không phải HA tự động.

### 19.2. Redis vẫn là một container, một volume

Trong lab:

~~~yaml
services:
  redis:
    volumes:
      - redis_data:/data
~~~

Nếu scale API lên ba, **không** scale Redis thành ba. Redis có AOF và named volume giữ counter qua recreate API hoặc dừng/start stack khi volume không bị xóa. Tuy vậy volume **không phải backup**; production còn cần Redis ACL/auth, backup/restore, data durability, resource sizing và có thể replication/failover theo mục tiêu.

Một API có thể healthy khi Redis ping thành công nhưng business query vẫn fail. Healthcheck phải được thiết kế theo readiness thật, không chỉ chứng minh TCP port đang mở.

### 19.3. Không mount data directory của database vào ba API containers

Một anti-pattern:

~~~yaml
services:
  api:
    volumes:
      - db_files:/var/lib/postgresql/data
~~~

và dùng ba replicas API làm “ba DB writers” khi ứng dụng truy cập trực tiếp data directory sẽ tạo rủi ro hỏng dữ liệu nghiêm trọng. Database engine thường yêu cầu một server quản lý đúng data directory và một topology replication phù hợp nếu scale database. **Tăng API replicas không làm tăng database replicas theo cách an toàn.**

### 19.4. Named volume gắn với Compose project

`redis_data` thường tạo tên thực liên quan `-p scale-api-lab`. Nếu lần sau deploy bằng project name khác, Compose có thể tạo một volume khác và counter “mất” dù volume cũ còn nguyên. Luôn ghi rõ Docker context, `-p`, các file `-f` và env source.

**Không dùng `down -v` làm thao tác mặc định sau bài lab** nếu muốn giữ counter để kiểm chứng vòng đời dữ liệu.

## 20. Scale không phải tăng năng lực vô hạn hay high availability

### 20.1. Một host vẫn là single point of failure

Ba API containers trên cùng host chịu chung các rủi ro:

- Host mất nguồn, disk fail hoặc Docker daemon không hoạt động.
- Gateway Nginx hoặc port binding không phục vụ.
- Redis lỗi/hết RAM/storage.
- Physical CPU/RAM thiếu dù từng API bị cap.
- Network/bridge, disk hoặc host kernel lỗi.
- Deployment lỗi config/image xảy ra đồng thời cho cả ba replicas.

Có thể giảm ảnh hưởng của **một API process** bị lỗi trong một số trường hợp, nhưng Docker Compose local không tự di chuyển replica sang host khác nếu host chết.

### 20.2. Gateway là một nút định tuyến đơn

Gateway chính là nơi quyết định request được gửi tới backend nào; khi Nginx misconfig, gateway unhealthy hoặc proxy chưa reload, số API replicas khỏe không giúp client truy cập được.

Ở production, cân nhắc reverse proxy/load balancer được giám sát, service discovery tự động, health-based routing và khả năng failover theo SLO. Những tính năng đó không tự xuất hiện chỉ nhờ `--scale api=3`.

### 20.3. Không nên tin một ngưỡng CPU tự động quyết định replica

Ngay cả khi CPU của mỗi API cao, scale thêm có thể không giúp nếu Redis/storage là nút nghẽn. Quyết định capacity nên dựa trên latency/throughput/error rate, resource metrics, bottleneck analysis và dự báo tải, cùng giới hạn host.

## 21. Lệnh vận hành dễ nhầm và phạm vi tác động

| Lệnh | Có tác dụng gì? | Cảnh báo |
|---|---|---|
| `dc up -d --scale api=3` | Reconcile service API tới 3 replicas cùng các services cần thiết. | Không tự reload một Nginx static upstream đang chạy. |
| `dc up -d --no-build --scale api=1` | Giảm API về 1. | Có thể ngắt request đang chạy trên replica bị xóa. |
| `dc restart api` | Restart processes các API containers đang thuộc service. | Không phải scale và không áp dụng image/config mới. |
| `dc up -d --force-recreate api` | Recreate các API instances thuộc phạm vi lệnh. | Có downtime/blast radius; không giúp phân phối nếu Nginx chưa biết IP mới. |
| `dc up -d --no-recreate` | Giữ instances hiện hữu. | Không phải cách áp dụng image/env/config thay đổi cần recreate. |
| `dc ps -q api` | Lấy container IDs running của service. | Chỉ đếm containers chưa nói được traffic distribution. |
| `dc ps -a` | Xem cả exited/unhealthy containers. | Running không đồng nghĩa healthy. |
| `dc port gateway 80` | Kiểm tra gateway host binding. | Không liệt kê IP/ports của API replicas. |
| `dc exec -T gateway nginx -s reload` | Nginx process đọc lại config/upstream. | Không tạo/scale API containers. |
| `docker stats --no-stream ...` | Snapshot sử dụng resources của containers. | Không phải toàn bộ benchmark throughput. |
| `dc --profile tests run --rm -T probe` | Chạy tester một lần. | Cần `-e EXPECTED_REPLICAS=N` để so đúng mục tiêu. |
| `dc down` | Xóa containers/network của project, mặc định giữ named volume. | Stop toàn stack; không phải zero-downtime deployment. |
| `dc down -v` | Có thể xóa cả named volume `redis_data`. | Không dùng để reset trừ disposable lab đã xác nhận ownership. |

### Quản lý flags khi scale

- Nếu Compose model có `deploy.replicas` nhưng CLI cũng có `--scale`, phải kiểm tra precedence/hỗ trợ theo phiên bản. Bài không khai báo trường đó.
- `--no-deps` có thể bỏ dependency startup trong một invocation có target service. Không dùng khi Redis chưa chạy/healthy.
- `--force-recreate` có thể khiến container API cũ bị thay và IP đổi; Nginx static upstream có thể stale dù replica count không đổi.
- `--wait` nếu phiên bản Compose hỗ trợ có thể hỗ trợ chờ health, nhưng không thay distribution probe và resource inspect.
- `restart: unless-stopped` chỉ là policy process/container restart; không tự tăng số API replicas hoặc sửa router.

## 22. Mẫu script kiểm thử tích hợp dành cho CI disposable

Một CI job nên có project name riêng để tránh trùng volume/container/network với job khác. Script sau minh họa **một lượt test 1→3→1**, giữ mã lỗi gốc và chụp logs trước cleanup. Đây là **script tùy chọn**, không bắt buộc phải tạo file thật trong STEP 4.

File giả định `ci/scale-check.sh`:

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail

project="${1:-scale-ci-local}"

if [[ ! "$project" =~ ^[a-z][a-z0-9-]*$ ]]; then
  echo "Invalid project name" >&2
  exit 2
fi

mkdir -p artifacts

compose=(
  docker compose
  -p "$project"
  --env-file .env.lab
  -f compose.yaml
)

# Tránh concurrent jobs cùng daemon ghi đè một API image tag.
export API_TAG="${project}"

check_healthy() {
  local expected="$1"
  local attempt all_ok id status
  local -a ids

  for ((attempt=1; attempt<=45; attempt++)); do
    mapfile -t ids < <("${compose[@]}" ps -q api)

    if (( ${#ids[@]} == expected )); then
      all_ok=1

      for id in "${ids[@]}"; do
        status="$(
          docker inspect -f \
            '{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' \
            "$id"
        )" || {
          all_ok=0
          break
        }

        if [ "$status" != "healthy" ]; then
          all_ok=0
          break
        fi
      done

      if (( all_ok == 1 )); then
        return 0
      fi
    fi

    sleep 2
  done

  echo "API health did not reach expected count=$expected" >&2
  return 1
}

finish() {
  local original_rc="$1"
  trap - EXIT

  if [ "$original_rc" -ne 0 ]; then
    "${compose[@]}" ps -a \
      > artifacts/failed-ps.txt 2>&1 || true
    "${compose[@]}" logs --no-color --timestamps --tail=200 \
      > artifacts/failed-logs.txt 2>&1 || true
  fi

  # Dọn containers/network của project CI nhưng giữ volume mặc định.
  "${compose[@]}" --profile tests down \
    > artifacts/cleanup.txt 2>&1 || true

  # Không che failure gốc bằng exit code của cleanup.
  exit "$original_rc"
}

trap 'finish "$?"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

"${compose[@]}" config -q \
  > artifacts/config-check.txt 2>&1

"${compose[@]}" up -d --build --scale api=1 \
  > artifacts/up-one.txt 2>&1
check_healthy 1

"${compose[@]}" --profile tests run --rm -T \
  -e EXPECTED_REPLICAS=1 probe \
  > artifacts/probe-one.txt 2>&1

"${compose[@]}" up -d --no-build --scale api=3 \
  > artifacts/up-three.txt 2>&1
check_healthy 3

"${compose[@]}" exec -T gateway nginx -t
"${compose[@]}" exec -T gateway nginx -s reload

"${compose[@]}" --profile tests run --rm -T \
  -e EXPECTED_REPLICAS=3 probe \
  > artifacts/probe-three.txt 2>&1

"${compose[@]}" up -d --no-build --scale api=1 \
  > artifacts/down-one.txt 2>&1
check_healthy 1

"${compose[@]}" exec -T gateway nginx -t
"${compose[@]}" exec -T gateway nginx -s reload

"${compose[@]}" --profile tests run --rm -T \
  -e EXPECTED_REPLICAS=1 probe \
  > artifacts/probe-after-down.txt 2>&1

cat artifacts/probe-one.txt
cat artifacts/probe-three.txt
cat artifacts/probe-after-down.txt

echo "SCALE_CHECK_PASS project=$project"
~~~

### Vai trò từng kiểm tra CI

| Bước | Failure phải phát hiện |
|---|---|
| `config -q` | Cấu hình YAML/biến nội suy không hợp lệ. |
| `up --build --scale api=1` | Image build/start service thất bại. |
| `check_healthy 1` | Một API chưa healthy sau thời hạn. |
| `probe ... EXPECTED_REPLICAS=1` | Gateway không route đúng; state/release sai. |
| `up --scale api=3` | Không đủ containers được tạo. |
| `check_healthy 3` | Một replica unhealthy dù service group tồn tại. |
| `nginx -t` + reload | Proxy không nạp được upstream mới. |
| `probe ... EXPECTED_REPLICAS=3` | Không phân phối tới cả ba backends hoặc Redis counter lỗi. |
| Scale-down và probe cuối | Stale IP, lỗi route hoặc mất state sau thu hồi replica. |
| `trap EXIT` | Lấy `ps/logs` khi fail, giữ original exit code. |

### Những điều cần sửa khi đưa mẫu vào CI thật

- **Project name phải duy nhất theo job** và được chuẩn hóa, chẳng hạn từ pipeline/run ID; không để mọi job mặc định `scale-ci-local` trên daemon chung.
- `artifacts/` phải là workspace riêng; output được phân quyền và có retention. Không thu secrets/`docker inspect` đầy đủ vào public artifacts.
- `API_TAG` theo project giảm xung đột local image tags, nhưng nếu jobs không tin cậy cùng chia daemon, cần **runner/daemon cô lập**, không chỉ tag khác.
- Script mẫu dùng `down` giữ named volume để không phá data. Với project CI disposable có ownership rõ, cleanup volume có thể được đặt trong workflow **riêng được duyệt** sau khi thu bằng chứng, không copy `down -v` sang production.
- CI chạy Bash; cần Docker Engine Linux và Compose version hỗ trợ fields của lab. Nếu runner dùng PowerShell/Windows containers, script và model phải điều chỉnh.
- Không sử dụng load generator nặng làm default CI gate trên shared runner; có thể có test performance/capacity riêng.
- Kết quả `DISTRIBUTION_PASS` trên một host không chứng minh HA hay zero-downtime.

## 23. Bảng chẩn đoán lỗi scaling, routing và tài nguyên

| Triệu chứng | Giả thuyết thường gặp | Cách kiểm tra |
|---|---|---|
| `--scale api=3` báo lỗi về `container_name` | API bị đặt tên container cố định. | Xem `services.api.container_name` trong config, bỏ trường này. |
| Scale API lỗi bind port đã dùng | API publish một fixed host port cho mọi replica. | Xem `services.api.ports`, chỉ publish gateway. |
| `dc ps -q api` chỉ có 2 IDs | Một replica failed/exited hoặc chưa start. | `ps -a`, logs, events, image/build/resource constraints. |
| Ba API running nhưng một unhealthy | Redis/downstream lỗi hoặc /healthz không đạt. | Inspect health logs, Redis health, API logs. |
| Ba API healthy nhưng probe thấy một hostname | Gateway chưa reload hoặc DNS/upstream không có đủ backend IPs. | `nginx -t`/reload, Nginx -T, Docker DNS, gateway logs. |
| Probe thấy hai hostname dù kỳ vọng ba | Một backend chưa trong upstream hoặc một replica bị lỗi khi request. | Health từng ID, Nginx resolution, logs/request count. |
| `/whoami` báo version/env không đồng nhất | Một replica dùng image/config cũ do recreate/pull không đầy đủ. | `docker inspect .Image` từng ID, effective config, build artifact. |
| Gateway trả 502 ngay sau scale-down | Nginx giữ upstream IP của replica đã xóa. | Reload sau scale-down, xem gateway logs. |
| Gateway healthy nhưng probe distribution fail | Healthcheck chỉ chạm ít nhất một backend. | Không thay distribution test bằng gateway health. |
| Test counter tăng sai | Có writer khác chạy cùng project, Redis state sai hoặc POST fail/retry. | Tắt concurrent writers, Redis logs, request results, project isolation. |
| Counter mất sau restart | Nhìn nhầm project/volume, down -v, Redis persistence/volume lỗi. | `-p`, `volume inspect`, Redis logs, backup. |
| `docker stats` gần 0 CPU | Đang idle hoặc job tải kết thúc trước khi chụp. | Chạy tải giới hạn và lấy mẫu khi còn hoạt động. |
| `HostConfig.NanoCpus=0` | Engine dùng CpuQuota/CpuPeriod hoặc limit chưa áp dụng. | Inspect cả quota fields, Compose/Engine/cgroup version. |
| `mem_limit` trong config nhưng stats không có limit đúng | Platform cgroup/rootless support/daemon policy khác. | Inspect `.HostConfig.Memory` và runtime cgroup. |
| CPU/RPS không cải thiện khi 3 replicas | Host chỉ có ít cores, Redis/gateway bottleneck hoặc quota thấp. | Per-container metrics, host capacity, latency/error measurements. |
| PIDs tăng mạnh | Server tạo quá nhiều threads/tasks hoặc leak. | Stats PIDs, app logs, cgroup limit, concurrency. |
| Container exited với 137 | Có thể OOM hoặc SIGKILL khác. | `OOMKilled`, daemon/kernel events, logs. |
| Load script timeout | CPU quota, gateway timeout, host overload hoặc API unready. | Giảm load, xem p95/errors, CPU stats và service health. |
| `docker compose exec gateway nginx -t` thất bại | Gateway chưa running hoặc Nginx config sai. | `ps -a`, logs, bind source/permissions. |
| Docker Desktop khác Linux host | VM resource cap, file sharing, cgroup/version. | Desktop settings, Docker context, Engine limits. |
| Scale CLI khác kỳ vọng từ `deploy.replicas` | Có hai nguồn số lượng replicas. | Xem model, CLI version và policy; thống nhất một nguồn. |
| `run probe` báo expected 1 sau scale 3 | Chưa truyền `-e EXPECTED_REPLICAS=3`. | Kiểm tra lệnh tester, không tự hạ assertion. |
| Tester không gọi được `localhost:8000` | localhost trong tester là chính tester. | Dùng `http://gateway` hoặc hostname service trên network. |
| HTTP responses chỉ tới container cũ sau recreate | Proxy upstream/IP cache stale. | Reload/re-resolve, xem Docker DNS/Nginx logs. |

### Trình tự điều tra ngắn

~~~mermaid
flowchart TD
    A["Scale/probe thất bại"] --> B["Xem Docker context và<br/>Compose project/file/env"]
    B --> C["docker compose config -q"]
    C --> D["ps -a và số API container IDs"]
    D --> E{"Đủ N healthy?"}
    E -->|Không| F["API/Redis logs, inspect health,<br/>image và resource limits"]
    E -->|Có| G["nginx -t + reload<br/>xác minh upstream"]
    G --> H["Chạy distribution probe"]
    H --> I{"Đủ N unique instances?"}
    I -->|Không| J["DNS/upstream, stale IP,<br/>cache, Nginx logs"]
    I -->|Có| K["Inspect resource caps,<br/>stats/load hữu hạn"]
    K --> L["Kiểm tra Redis counter,<br/>evidence và PASS phạm vi lab"]
~~~

Đừng bắt đầu bằng `docker system prune` hoặc `down -v`. Chúng không phải công cụ sửa DNS/upstream và có thể tác động dữ liệu.

## 24. Những anti-pattern cần tránh

### A — Scale API với `container_name`

Tên container cố định không cho phép Compose tạo nhiều instances cùng tên. Để Compose tự quản lý IDs/naming.

### B — Publish cùng host port cho mọi replica

Ba API cùng bind `8080:8000` gây xung đột. Chỉ gateway publish host port, API truy cập qua network backend.

### C — Scale số container rồi gọi là load-balanced

Router có thể vẫn biết một IP cũ. Chạy probe unique hostnames và cập nhật proxy DNS/upstream.

### D — Dùng `depends_on` thay readiness và runtime monitoring

`depends_on.condition: service_healthy` giúp startup theo điều kiện, **không** điều phối từng request hoặc tự xóa backend unhealthy khỏi mọi proxy.

### E — Lưu session/state trong RAM replica nhưng kỳ vọng đồng nhất

Một request có thể tới instance khác. Thiết kế stateless session/token hoặc shared state store; không nghĩ Compose tự đồng bộ RAM.

### F — Cho ba replicas cùng ghi một DB data directory

Gắn cùng file database volume vào nhiều API processes không thay cho database engine/replication; nguy cơ corruption cao.

### G — Hiểu `cpus: 0.5` là giữ riêng 0,5 CPU vật lý cho mỗi container

Đây thường là quota CPU, không đảm bảo reservation. Tổng quotas có thể vượt physical capacity.

### H — Hiểu `mem_limit: 128m` là tổng memory của cả service ba replicas

Đây là **per-container** limit. Ba replicas có tổng hard caps danh nghĩa lớn hơn một replica, chưa kể Redis/gateway.

### I — Cố chạy tải cực lớn để làm OOM

Không cần. Dùng inspect và load CPU có giới hạn; chỉ nghiên cứu failure injection trên environment isolated/disposable được cho phép.

### J — Dùng `restart api` để tăng replicas hoặc áp dụng image mới

`restart` không phải `up --scale` hay image/config reconciliation. Không dùng sai lifecycle action.

### K — Scale trên host với tài nguyên không đủ

Replica mới có thể gây pressure lên host, làm Redis/gateway chậm hoặc khiến toàn bộ stack kém hơn. Capacity planning phải tính toàn bộ stack.

### L — Tắt healthcheck khi một replica fail

Một service group có thể “running” nhưng phục vụ lỗi. Điều tra API/Redis/limits thay vì xóa probe để qua kiểm thử.

### M — Tin rằng Compose tự autoscale

Compose CLI không tự tăng replica dựa CPU/memory thresholds. Manual scale chỉ có hiệu lực khi operator/pipeline chạy lệnh.

### N — Dùng `down -v` làm cleanup không điều kiện

Named volume Redis có thể bị xóa. Chỉ xóa project/volume disposable với ownership và retention đã kiểm tra.

## 25. Ma trận nghiệm thu bài lab tích hợp

| Mục | Bằng chứng yêu cầu | Tiêu chí |
|---|---|---|
| Preflight | Docker context/Compose version, `config -q` | Đúng daemon lab, model hợp lệ. |
| Cấu trúc | `compose.yaml` hiệu lực | Không có `container_name`/API host `ports`; Redis volume và gateway port đúng. |
| Build | Docker build/up logs, API image ID | Tạo được image, không có secret trong build. |
| Baseline 1 replica | `ps -q`, inspect health | Đúng 1 API healthy. |
| Routing 1 replica | `DISTRIBUTION_PASS replicas=1` | Request qua gateway đúng image/env. |
| Scale 3 replicas | IDs, image IDs, health statuses | Đúng 3 API healthy, image/version đồng nhất. |
| Proxy update | `nginx -t` và reload/logs | Gateway nạp config, không báo lỗi upstream. |
| Routing 3 replicas | `DISTRIBUTION_PASS replicas=3` | 3 unique hostnames; không có errors/timeout trong probe. |
| Redis shared data | Counter before/after | Năm POST tăng counter đúng năm, không phụ thuộc replica. |
| CPU cap | Engine inspect per API | Giới hạn 0,5 CPU/quota tương đương trên từng ID. |
| Memory cap | Engine inspect per API | Giới hạn `128m` được báo cho từng container. |
| PID cap | Engine inspect per API | 128 tasks limit tương ứng. |
| Resource usage | `docker stats --no-stream` khi có tải | Có số liệu thực, không suy từ YAML. |
| Bounded load | Script `LOAD_PASS` | Concurrency/requests/iterations không vượt guardrails. |
| Scale-down | IDs/health + Nginx reload | Còn 1 API healthy, routing 1 unique hostname. |
| Persistence | Redis counter sau scale-down | Giá trị vẫn tiếp tục tăng; không reset data. |
| Sự cố | Logs, DNS/health/mount/resource diagnostics | Giải thích được khi probe fail. |
| Cleanup | `down` không `-v` theo runbook | Không xóa volume ngoài phạm vi. |

**Điều kiện để báo PASS:** Không được chọn một vài dòng output “đẹp” rồi bỏ qua lỗi routing hoặc thiếu resource caps. Nếu platform không hỗ trợ field giới hạn nào, ghi **NOT VERIFIED/UNSUPPORTED**, không tự ghi PASS. Thực nghiệm Docker runtime thật là công việc của người học/QA ở môi trường được cấp quyền, không thể được suy ra từ việc bài Markdown đã được viết.

## 26. Bài tập mở rộng theo mức độ

### Bài A — Chứng minh service API scale được

Bỏ mọi `container_name` và host `ports` của API nếu người học lỡ thêm. Scale 1→3; lấy ba container IDs bằng `ps -q api`.

**PASS:** Có ba IDs riêng, cùng image ID, mỗi container healthy.

### Bài B — Phân biệt Docker DNS và routing

Scale API lên ba nhưng chưa reload Nginx. Quan sát histogram `/whoami` rồi reload và đo lại. Giải thích vì sao replica count không bảo đảm upstream được refresh.

**PASS:** Phân tích dựa trên output thật; không khẳng định 502 hoặc một backend sẽ xuất hiện ở mọi Engine.

### Bài C — Đếm backend bằng response

Sửa probe để ghi histogram count của từng `instance`, nhưng **không hard-code container hostnames** và không yêu cầu phân phối đều tuyệt đối.

**PASS:** 3 unique instances khi scale ba trong trạng thái ổn định.

### Bài D — Shared state thay vì in-memory state

Đổi `POST /hit` để thử dùng biến global Python thay vì Redis, quan sát counter khác nhau theo replica (chỉ ở bản sao disposable của lab), rồi khôi phục Redis `INCR`.

**PASS:** Giải thích được state divergence; không áp dụng demo thay đổi này vào production.

### Bài E — So sánh resource caps per-container và group

Với 1, 2, 3 replicas, ghi `.HostConfig.Memory`, `.NanoCpus/CpuQuota/CpuPeriod` và `.PidsLimit` của từng API container.

**PASS:** Không gọi 128m là “tổng service”, ghi đúng kết quả thực tế của platform.

### Bài F — CPU throttle và host capacity

Chạy load script giới hạn cho 1 và 3 replicas. Ghi RPS, p95 latency, CPU stats, Redis metrics và giải thích vì sao throughput không tăng tuyến tính.

**PASS:** Chỉ dùng số đo thực, không chỉnh random load đến khi biểu đồ đẹp.

### Bài G — Thử scale-down

Từ ba về một replica, chờ healthy, reload Nginx, chạy probe và đối chiếu counter trước/sau.

**PASS:** Một backend nhận request; Redis volume còn dữ liệu.

### Bài H — Resource failure investigation

Giả lập một replica API exited trên môi trường disposable (không cần gây OOM), xem `ps -a`, `logs`, `Health.Status`/exit code rồi phân biệt lỗi container với lỗi proxy.

**PASS:** Không suy 137 luôn là OOM, không dùng `down -v` để sửa lỗi.

### Bài I — Bật memory soft reservation có lý do

Nghiên cứu `mem_reservation` của phiên bản Compose/Engine mục tiêu, khai báo phù hợp mà không xung đột hard limit, inspect kết quả.

**PASS:** Phân biệt reservation với cap và nêu các giới hạn platform.

### Bài J — Tổ chức deployment CI có project riêng

Dùng `ci/scale-check.sh` trong một runner disposable, chuyển project name thành giá trị unique theo job và chọn chiến lược cleanup volumes đã phê duyệt.

**PASS:** Một job không phá state của job khác; mã lỗi smoke được giữ nguyên.

### Bài K — Dynamic service discovery nâng cao

Đề xuất sửa gateway để tự cập nhật upstream khi replica IPs thay đổi (Nginx feature theo version hoặc proxy có discovery), phân tích quyền Docker socket và kiểm thử scaling liên tục.

**PASS:** Có phương pháp xác minh traffic qua đủ replicas sau thay đổi; không mở Docker API cho untrusted workloads.

### Bài L — Session và sticky routing

Thiết kế API có session đăng nhập, giải thích vì sao Redis/session store hoặc một identity layer là cần thiết khi request đi qua nhiều API replicas.

**PASS:** Không coi sticky routing là biện pháp đồng bộ dữ liệu hay tự tạo HA.

### Bài M — Di chuyển sang đa host

Một host chết kéo theo ba API replicas. Đề xuất yêu cầu mới: load balancer, multi-host scheduling, data replication, secrets, distributed metrics và network service discovery.

**PASS:** Nhận biết phạm vi Docker Compose single-host và không gọi `--scale` là HA multi-host.

### Bài N — Cấu hình limits trong production

Với tài nguyên host thực tế đã được đo và SLO được giao, lập resource budget cho API, Redis, gateway, headroom hệ điều hành, burst traffic và bảo trì.

**PASS:** Có xét tổng API replicas, không nhân số replica để suy vật lý CPU/RAM tăng.

### Bài O — Healthcheck xanh nhưng routing chưa đúng

Gateway healthcheck chỉ cần một backend trả 200; phân phối thực tế lại chỉ tới một instance dù API đã scale ba. Hãy phân loại tín hiệu và đưa ra acceptance gates.

**PASS:** Phân biệt readiness của service, readiness từng replica và distribution.

### Bài P — Không làm mất dữ liệu khi cleanup

Từ một project có Redis counter, dùng `down` thông thường, sau đó up lại (cùng `-p`) và kiểm tra counter còn. Nêu vì sao `down -v` khác và nguy hiểm.

**PASS:** Không xóa volume thật trong quá trình luyện tập.

### Bài Q — Kỳ vọng tester không tự scale

Đổi `EXPECTED_REPLICAS=3` trong env nhưng không gọi `up --scale api=3`. Chạy probe. Vì sao không tạo thêm container? Sau đó dùng `run -e EXPECTED_REPLICAS=1` khi chỉ có một API.

**PASS:** Hiểu khác biệt giữa test expectation và desired replica count.

### Bài R — Nâng image khi đang scale

Cập nhật API image/APP_ENV khi ba replicas đang chạy, quan sát IDs và gateway DNS. Thiết kế plan reload/health/smoke và rollback không làm mất Redis.

**PASS:** Không nhầm `restart` với recreate image/config, không khẳng định zero-downtime.

## 27. Câu hỏi ôn tập

1. `docker compose up -d --scale api=3` tạo ba service definitions hay ba container instances?
2. Vì sao `container_name` khiến việc scale API bị giới hạn?
3. Vì sao cùng một fixed host port không thể được bind bởi ba API containers?
4. Tại sao API không cần publish port host nếu gateway ở cùng user-defined network?
5. `api` hostname trong Docker network khác `localhost` như thế nào?
6. Vì sao DNS trả nhiều A records không tự bảo đảm client cân bằng request?
7. Một Nginx static upstream thường cần làm gì sau khi scale thay đổi?
8. Tại sao `nginx -t` pass chưa chứng minh đủ ba backends nhận traffic?
9. `gateway healthy` khác `ba API replicas healthy` như thế nào?
10. Vì sao probe cần đếm unique `instance` chứ không chỉ HTTP 200?
11. Trong 60 requests, có cần mỗi replica nhận đúng 20 request không?
12. Tại sao cần kiểm tra release/env nhất quán ở từng API response?
13. Vì sao đặt counter trong Redis giúp API replicas xử lý chung state?
14. Điều gì sai nếu mỗi API lưu session vào biến global Python?
15. Có nên gắn chung Postgres data volume vào ba API containers để “scale database” không?
16. Named volume của Redis có tự tăng theo số API replicas không?
17. Vì sao named volume chưa phải backup?
18. `EXPECTED_REPLICAS` ảnh hưởng tester hay Compose desired replica count?
19. `docker compose ps -q api` chứng minh điều gì và **không** chứng minh điều gì?
20. Khi nào nên dùng `docker inspect .State.Health.Status` cho từng container?
21. `cpus: 0.50` là hạn mức theo container hay tổng service group?
22. Vì sao ba replicas có tổng CPU quotas danh nghĩa 1,5 nhưng host không tự có thêm cores?
23. `mem_limit: 128m` trên ba API có phải tổng 128 MiB không?
24. `pids_limit: 128` có đồng nghĩa 128 HTTP requests không?
25. `mem_reservation` khác `mem_limit` ở điểm nào?
26. `docker stats --no-stream` là measurement hay proof của cấu hình cap?
27. Vì sao cần inspect cả `NanoCpus` và `CpuQuota/CpuPeriod`?
28. Exit code 137 có đủ kết luận OOM không?
29. Vì sao không nên cố tình tạo OOM trên Docker daemon dùng chung?
30. Vì sao tăng replicas không đảm bảo throughput gấp ba?
31. Tại sao Redis và Nginx có thể trở thành bottleneck?
32. Scale-down có thể gây 502 dù còn một API healthy vì sao?
33. `stop_grace_period` có tự giúp ứng dụng drain request không?
34. Vì sao Docker Compose single-host không đồng nghĩa high availability?
35. `restart: unless-stopped` có tự tăng replicas theo CPU usage không?
36. Vì sao nên pin project name trong lab/CI và theo dõi Docker context?
37. `down` khác `down -v` trong vòng đời Redis volume thế nào?
38. Làm sao biết một CI job thất bại ở health, routing hay resource-cap step?
39. Những dữ kiện nào đủ cho báo cáo “scale 1→3→1 đã pass”?
40. Nếu routing test fail nhưng ba API đều healthy, bước điều tra tiếp theo là gì?

## 28. Checklist cuối bài và quy trình bàn giao

| Câu hỏi | Bằng chứng nên lưu |
|---|---|
| Đúng host/daemon lab, quyền thao tác hợp lệ? | Docker context, Engine/Compose version. |
| Compose model đúng các mục tiêu scaling? | `config -q`, không có API `container_name`/host `ports`. |
| Gateway port có giới hạn loopback? | `docker compose port gateway 80`. |
| API/Redis nằm trong network nội bộ? | Effective `networks` và service DNS. |
| Tất cả API cùng image/runtime config? | `docker inspect .Image`, response release/env. |
| API từ 1 lên 3 có đúng số container? | `ps -q api`, health từng ID. |
| Nginx đã reload sau khi đủ 3 healthy? | `nginx -t`, reload command, gateway logs. |
| Routing nhận đủ 3 backend? | Histogram `ROUTING_INSTANCES` và PASS. |
| Shared Redis counter không bị phân tách? | Counter trước/sau năm POST. |
| CPU quota per-container có hiệu lực? | `HostConfig.NanoCpus` hoặc quota/period. |
| Memory hard limits per-container đúng? | `HostConfig.Memory`. |
| PIDs limit per-container đúng? | `HostConfig.PidsLimit`. |
| Đã quan sát actual resource usage? | `docker stats --no-stream` trong khi có tải. |
| Load generator có guardrails? | Request/concurrency/iterations caps. |
| Đã scale xuống 1 và reload gateway? | IDs, health, proxy reload logs. |
| Probe cuối vẫn PASS, dữ liệu Redis còn? | Probe one replica, counter continuity. |
| Có giải thích được lỗi giả định stale IP/502? | Nginx logs/DNS/health diagnostic notes. |
| Không đánh đồng tăng replicas với multi-host HA? | Capacity/topology and SPOF analysis. |
| Không xóa named volume ngoài ý muốn? | Cleanup dùng `down`, không `-v`. |
| CI giữ mã lỗi của test/health? | `trap` và logs sau failure. |
| Có ghi các giới hạn của phép thử? | Không claiming benchmark/zero-downtime/production readiness. |

## 29. Kết luận thực hành

Để **tăng replica của API và kiểm tra định tuyến cùng giới hạn tài nguyên**, phải tách bạch bốn tầng:

1. **Compose scale:** Một service `api` không có `container_name` hoặc fixed host port binding được tạo thành N containers; `ps` và health từng container cho biết N instances có thực sự running/ready không.
2. **Gateway routing:** Docker service DNS và Nginx upstream quyết định request đi đâu; sau thay đổi số replicas, lab cần `nginx -t` và reload, rồi **đếm unique instance IDs qua HTTP** để chứng minh backend pool được sử dụng.
3. **Shared state:** API replicas không sở hữu chung file DB; Redis giữ counter và named volume riêng. Scale API không tự scale Redis hoặc tạo backup/HA.
4. **Resource controls:** `cpus`, `mem_limit` và `pids_limit` được xét **theo từng container**; inspect Engine xác nhận caps, stats/load hữu hạn quan sát usage. Thêm containers không tạo thêm CPU/RAM vật lý và không bảo đảm throughput tuyến tính.

Một bài thực hành được coi là đạt khi bạn **chứng minh cả bốn tầng bằng output thật**, thực hiện được scale 1→3→1, không để gateway route tới IP lỗi kéo dài, không reset dữ liệu Redis, và nêu rõ những giới hạn về downtime, capacity, security và single-host availability.





