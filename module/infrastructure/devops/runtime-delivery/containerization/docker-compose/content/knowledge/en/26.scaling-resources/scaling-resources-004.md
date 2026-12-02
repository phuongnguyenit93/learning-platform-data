# Thiết kế điểm cân bằng tải thay vì giả định Compose tự cung cấp mọi cơ chế

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Quy mô và tài nguyên  
> **Bài học:** Thiết kế điểm cân bằng tải thay vì giả định Compose tự cung cấp mọi cơ chế

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **tăng số replica bằng `docker compose up --scale`**, **khám phá địa chỉ qua Docker DNS** và **cân bằng tải HTTP/TCP thật sự**.
2. Giải thích vì sao một service `api` có ba container không đồng nghĩa client ngoài host có **điểm vào ổn định, health-aware routing, retry, failover hay autoscaling**.
3. Thiết kế luồng **host → Nginx reverse proxy → nhiều API replicas → PostgreSQL**, giữ một published port ở proxy và không publish fixed port cho từng API replica.
4. Dùng Docker DNS để tìm service name trên network chung; biết giới hạn của DNS caching, TTL, thay đổi IP khi recreate và việc không thể coi DNS là bộ điều phối health tự động.
5. Cấu hình Nginx upstream có cập nhật DNS động, passive failure handling và giới hạn retry phù hợp; biết sự khác nhau giữa probe của Compose với health check tại load balancer.
6. Kiểm tra nhiều API replica thật sự trả lời request bằng **instance ID** thay vì kết luận từ một lần `curl` hoặc chỉ từ `docker compose ps`.
7. Mô phỏng dừng một replica, theo dõi request trong cửa sổ DNS hội tụ, khôi phục số replica và đánh giá rủi ro gián đoạn.
8. Nhận diện giới hạn kiến trúc: session lưu trong RAM, tác vụ ghi không idempotent, database connection pool, single point of failure của proxy, graceful shutdown và nhu cầu quản lý tài nguyên.
9. Xây stack dev/test có network, named volume, secret, healthcheck và one-off smoke test theo profile; cô lập CI và dọn tài nguyên an toàn.
10. Chọn đúng mức giải pháp: khi Compose + proxy là đủ cho phát triển/kiểm thử, khi nào cần load balancer, service discovery và orchestrator chuyên dụng trong production.

## 1. Một service có nhiều container chưa phải hệ thống cân bằng tải

Xem lệnh:

~~~bash
docker compose up -d --scale api=3
~~~

Lệnh này có thể tạo **ba container của service `api`** trong một Compose project. Nhưng nó **không tự trả lời** các câu hỏi:

- Client ở host gọi **địa chỉ và cổng ổn định nào**?
- Ai chọn API replica cho mỗi HTTP request?
- Nếu một replica chạy nhưng trả HTTP 500/503, ai phát hiện và tránh gửi request mới đến nó?
- Khi replica bị recreate và đổi IP, ai cập nhật danh sách upstream?
- Nếu một request POST đã được ghi vào database nhưng response bị mất, việc retry có tạo dữ liệu trùng không?
- Làm sao dừng replica để hoàn thành in-flight request trước khi bị kill?
- Nếu toàn bộ proxy hoặc host Docker chết, ai tiếp nhận traffic?
- Nếu CPU quá tải, ai quyết định số replica tăng/giảm và giới hạn tài nguyên?

`--scale` giải quyết chủ yếu **số lượng container mong muốn tại thời điểm lệnh Compose được áp dụng**. Nó không phải hợp đồng cho tất cả yêu cầu routing, failover và autoscaling.

### 1.1. Sơ đồ ba lớp

~~~mermaid
flowchart LR
    HOST["Host / client"] -->|"127.0.0.1:8088"| LB["proxy<br/>Nginx LB"]
    LB -->|"api:8000 qua app_net"| A1["api replica 1"]
    LB -->|"api:8000 qua app_net"| A2["api replica 2"]
    LB -->|"api:8000 qua app_net"| A3["api replica 3"]
    A1 -->|"db:5432"| DB["PostgreSQL"]
    A2 -->|"db:5432"| DB
    A3 -->|"db:5432"| DB
    V[("pg_data named volume")] --- DB
    S["db_password secret"] --> DB
~~~

Trong bài lab:

- **Nginx proxy** là điểm vào duy nhất được publish ra host.
- **API** được scale; mỗi replica chạy cùng image, environment và network, không có cổng host cố định.
- **PostgreSQL** là một service stateful, **không được scale bằng cách cho nhiều tiến trình PostgreSQL cùng ghi một data directory**.
- Docker DNS cung cấp tên service `api` trên network, còn Nginx thực hiện định tuyến request theo cấu hình upstream.
- Network `app_net` và `data_net` tách giao tiếp gateway/API khỏi đường dữ liệu; database dùng named volume và secret.

**Thông điệp trung tâm:** Compose triển khai các container theo khai báo. Nếu muốn một **điểm cân bằng tải**, phải thiết kế và kiểm chứng nó, thay vì suy từ việc nhiều container cùng tên service.

## 2. Tách rõ bốn tầng: replica, discovery, balancer và orchestration

| Tầng | Công cụ/cơ chế trong lab | Nó cung cấp | Nó không tự bảo đảm |
| --- | --- | --- | --- |
| **Replica count** | `docker compose up --scale api=3` | Tạo/chạy ba container của service | Phân phối request, tự tăng/giảm theo CPU |
| **Service discovery** | Docker embedded DNS trên user-defined network | Phân giải tên `api` thành địa chỉ endpoint hiện có theo Engine/network | Active health check end-to-end, retry hay điều phối traffic chuẩn |
| **Load balancing** | Nginx reverse proxy và upstream pool | Một host entrypoint, lựa chọn backend cho request, retry giới hạn | Tự triển khai HA của chính proxy, chính sách dữ liệu |
| **Orchestration/HA** | Ngoài phạm vi Compose local đơn lẻ | Scheduling đa host, desired-state reconciliation, rollout, failure recovery tùy nền tảng | Không tự có chỉ nhờ dùng Compose YAML |

Một số client libraries có thể nhận nhiều A records từ DNS rồi chọn/đảo địa chỉ; cách đó là **hành vi của client và DNS resolver**, không phải một điểm cân bằng tải với chính sách thống nhất.

### 2.1. Docker DNS giúp gì?

Khi nhiều container `api` cùng gắn `app_net`, Docker có thể trả các bản ghi địa chỉ tương ứng khi một peer hỏi tên `api`.

Nhưng:

- Client có thể **cache** DNS lâu hơn mong muốn hoặc giữ kết nối cũ.
- Không phải mọi client resolver đều dùng tất cả địa chỉ trong cùng một DNS answer.
- Cơ chế DNS service name không mặc nhiên loại backend đang `unhealthy` theo business readiness.
- Khi container đổi IP sau recreate, cần cập nhật kết nối và discovery.
- Cách resolver xử lý nhiều records/TTL có thể khác nhau giữa thư viện, phiên bản và runtime.

Do đó không thể lấy phát biểu “Docker DNS trả nhiều IP” làm bằng chứng đủ cho **cân bằng tải đúng, ổn định và có giám sát**.

### 2.2. Load balancer bổ sung điều gì?

Một reverse proxy hoặc load balancer được thiết kế tốt có thể cung cấp:

- Một endpoint duy nhất cho client.
- Chiến lược chọn upstream như round-robin hoặc least connections theo khả năng sản phẩm.
- Retry có giới hạn khi kết nối upstream lỗi; điều kiện nào được retry phải rõ.
- Timeout, giới hạn số request/kết nối, buffering hoặc backpressure theo nhu cầu.
- TLS termination và routing theo hostname/path nếu có cấu hình.
- Logs/metrics thể hiện upstream nào được chọn, latency và tỷ lệ lỗi.
- Cơ chế cập nhật pool khi replica được thêm, gỡ hoặc đổi địa chỉ.

**Không phải bộ cân bằng tải nào cũng tự có toàn bộ tính năng.** Phải kiểm tra cấu hình, edition và phiên bản phần mềm, nhất là active health checking, service discovery và session stickiness.

## 3. `--scale` làm gì và những cấu hình ngăn scale

### 3.1. Scale một service đã khai báo

Ví dụ:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000"]
    networks:
      - app_net

networks:
  app_net: {}
~~~

Chạy:

~~~bash
docker compose up -d --scale api=3
docker compose ps -a api
docker compose ps -q api
~~~

Kỳ vọng ba container API cùng service, mỗi container có ID và IP nội bộ riêng. Tên container thường có hậu tố số replica do Compose quản lý; **không dùng tên container động làm hostname ứng dụng lâu dài**.

### 3.2. Anti-pattern: `container_name` cố định

~~~yaml
services:
  api:
    image: python:3.12-alpine
    container_name: my-api
~~~

`container_name` buộc một tên container duy nhất. Nó **không tương thích với việc scale service thành nhiều container** theo quy tắc Compose; một tên cố định không thể dùng cho ba replica.

Với service cần scale, **bỏ `container_name`**. Dùng service name `api` và labels/project namespace để tìm container.

### 3.3. Anti-pattern: published host port cố định trên mỗi API

~~~yaml
services:
  api:
    image: python:3.12-alpine
    ports:
      - "127.0.0.1:8000:8000"
~~~

Khi scale thành ba replicas trên cùng Docker Engine, chúng **không thể đồng thời bind cùng một host IP:port**. Tùy thao tác, Compose/Engine báo port allocation conflict.

Hướng đúng của lab:

~~~yaml
services:
  api:
    expose:
      - "8000"
    networks:
      - app_net
~~~

và publish chỉ trên `proxy`:

~~~yaml
services:
  proxy:
    image: nginx:1.28-alpine
    ports:
      - "127.0.0.1:8088:80"
~~~

`expose` chỉ là metadata về container port, **không làm load balancing và không phải firewall**. API có thể tiếp nhận traffic từ peer cùng `app_net` khi tiến trình lắng nghe trên interface phù hợp, dù không khai báo `expose`.

### 3.4. Có thể dùng host port động cho từng replica không?

Có các cách publish port động/khác nhau theo container, nhưng client sẽ phải khám phá nhiều host ports hoặc cần một thành phần khác gom lại. Đó không phải endpoint ổn định mà ứng dụng web thường mong muốn.

Do đó với API replicas trên một host, cách đơn giản là **chỉ proxy có published port**, còn API nằm trên network nội bộ.

### 3.5. `deploy.replicas`, `scale` và orchestrator

Compose có các khai báo liên quan số replica và deploy model, nhưng **đừng đồng nhất** `deploy.replicas` hoặc `--scale` khi chạy Compose local với toàn bộ cơ chế Swarm/Kubernetes như routing mesh, rolling rollout, scheduler đa host, autoscaling và desired-state healing.

Trong lab ta dùng **`--scale api=3` tường minh** để số replica dễ kiểm tra. Với môi trường thật, xác minh ngữ nghĩa tài nguyên/replica mà công cụ đang dùng hỗ trợ.

## 4. Phân phối HTTP cần xét trạng thái và kiểu request

### 4.1. Thuật toán phổ biến

| Chiến lược | Ý tưởng | Điểm cần kiểm tra |
| --- | --- | --- |
| Round-robin | Lần lượt chọn các upstream hợp lệ | Không đồng nghĩa luôn phân đều khi connection pooling/weight khác |
| Least connections | Ưu tiên upstream ít active connections | Có phù hợp request kéo dài và mức tài nguyên không đồng nhất? |
| Weighted routing | Chỉ định tỷ lệ/độ ưu tiên theo weight | Backend mạnh/yếu, canary, thay đổi pool |
| Consistent hashing/sticky | Cố gắng giữ một khóa/client đến cùng backend | Session coupling, backend removal, phân phối không đều |
| Random | Chọn ngẫu nhiên theo cấu hình LB | Cần đủ mẫu để đo phân phối |

Trong lab, Nginx upstream mặc định dùng round-robin theo các backend mà nó thực sự biết/đánh giá có thể dùng. Docker Compose **không gán tự động trọng số HTTP** cho các API replicas.

### 4.2. Retry không phải miễn phí

Giả sử client gửi:

~~~text
POST /orders
~~~

API A đã commit order vào PostgreSQL nhưng response bị mất do connection reset. Nếu proxy gửi lại POST sang API B mà không có idempotency key, order có thể được ghi **hai lần**.

Vì vậy:

- Retry GET/HEAD hoặc thao tác idempotent có thể hợp lý hơn khi lỗi kết nối tạm thời.
- Không mặc định retry các request có side effect nếu chưa có idempotency và transaction semantics phù hợp.
- Nginx có những quy tắc riêng về retry request đã được gửi, các phương thức không-idempotent và timeout; cần kiểm tra cụ thể, không suy “proxy_next_upstream sẽ an toàn cho mọi POST”.
- Bất kể proxy có retry hay không, ứng dụng phải chuẩn bị cho client retry do timeout mạng.

### 4.3. Healthcheck ứng dụng và healthcheck của LB khác nhau

Ba tín hiệu cần tách:

1. **Docker healthcheck:** kiểm tra tiến trình/container theo một command; có thể làm trạng thái `unhealthy`.
2. **Load balancer health/failure detection:** quyết định có nên gửi request tới một upstream hay không, bằng active probe hoặc passive failures tùy sản phẩm.
3. **Business readiness:** endpoint/transaction phù hợp nghiệp vụ và dependency; có thể sâu hơn phép thử mà LB dùng.

Một container có thể `running (unhealthy)` nhưng vẫn được đăng ký địa chỉ DNS trong network. **Nginx open-source ở cấu hình lab dùng passive failure handling, không tự đọc `State.Health.Status` của Docker Engine.**

Không được kết luận rằng chỉ cần viết `healthcheck.retries: 3` là Nginx biết loại container API khỏi upstream.

## 5. Thiết kế điểm vào: Nginx và cập nhật pool theo DNS

### 5.1. Một upstream cần học được địa chỉ mới

Cách cấu hình quá đơn giản:

~~~nginx
upstream api_pool {
    server api:8000;
}
~~~

có thể khiến Nginx chỉ phân giải tên `api` lúc khởi động/reload tùy cách cấu hình và phiên bản. Nếu lúc đó chỉ thấy một IP hoặc API bị recreate đổi IP, proxy có thể tiếp tục dùng địa chỉ không còn tồn tại.

### 5.2. Cấu hình upstream hỗ trợ resolve động

Lab dùng `nginx:1.28-alpine` và upstream với các chỉ thị:

~~~nginx
upstream api_pool {
    zone api_pool 64k;
    resolver 127.0.0.11 valid=5s ipv6=off;
    server api:8000 resolve max_fails=2 fail_timeout=5s;
}
~~~

Ý nghĩa:

- `127.0.0.11` là DNS resolver tích hợp mà Docker Engine thường cung cấp cho container trên user-defined network.
- `server api:8000 resolve` yêu cầu cập nhật địa chỉ backend dựa trên DNS khi cần theo tính năng upstream DNS resolution của Nginx.
- `zone` tạo shared-memory zone cần cho danh sách upstream có thể thay đổi động.
- `valid=5s` trong lab yêu cầu thời hạn cache DNS ngắn; **không bảo đảm mọi request đều biết ngay lập tức replica đã mất**.
- `max_fails`/`fail_timeout` là cơ chế **passive** đánh giá lỗi backend; không phải active health probe của mọi bản Nginx.
- Tính năng `resolve` trên upstream của Nginx OSS cần **phiên bản đủ mới** (từ 1.27.3). Nếu dùng image/edition cũ, `nginx -t` có thể báo không hỗ trợ; không copy cấu hình này sang một bản Nginx cổ rồi coi như sẽ chạy.

Nginx có thể nhận nhiều A records cho `api` và sử dụng pool tương ứng. **Kết quả cần kiểm tra ở runtime**: Docker DNS, Nginx config, logs và instance ID; không xem một mẫu trả lời làm bằng chứng phân phối đều tuyệt đối.

### 5.3. Nếu DNS/proxy không làm được việc cần thiết?

Có thể dùng reverse proxy/service discovery phù hợp hơn với mục đích (Nginx cấu hình đúng, HAProxy, Traefik hoặc một nền tảng ingress/LB bên ngoài). Mỗi lựa chọn có cơ chế discovery, health, retries và TLS khác nhau.

Đừng thêm một image có nhãn “proxy” rồi giả định nó tự biết service nào cần cân bằng. **Cần một cấu hình cụ thể và phép thử failover**.

## 6. Network và dữ liệu trong kiến trúc nhiều replica

Ta chọn ba network:

~~~yaml
networks:
  edge: {}
  app_net:
    internal: true
  data_net:
    internal: true
~~~

Membership:

| Service | `edge` | `app_net` | `data_net` | Published port |
| --- | :---: | :---: | :---: | --- |
| `proxy` | ✓ | ✓ | — | Chỉ `127.0.0.1:8088:80` |
| `api` (mỗi replica) | — | ✓ | ✓ | Không |
| `db` | — | — | ✓ | Không |
| `smoke` (profile test) | ✓ | — | — | Không |

Proxy nhận HTTP qua host port, rồi gửi request tới `api:8000` trên `app_net`. Mỗi replica API dùng `db:5432` trên `data_net`.

### 6.1. Vì sao proxy không vào data network?

Gateway chỉ cần API, không cần PostgreSQL trực tiếp. Nếu proxy bị xâm nhập, việc không nối `data_net` giảm một đường kết nối trực tiếp tới DB.

Đây là **phân tách topology**, không thay authentication, firewall hoặc quyền DB. Bất kỳ container nào được attach vào `data_net` vẫn có thể thử kết nối PostgreSQL nếu listener/auth cho phép.

### 6.2. API nối hai mạng không biến thành IP router tự động

API cố ý làm cầu nối **ở tầng ứng dụng**: nhận HTTP từ phía app, tạo TCP request tới DB phía data. Chỉ vì một container nối hai Docker networks không có nghĩa nó mặc định forward mọi IP packet giữa chúng.

Nhưng một API bị khai thác có thể lợi dụng chính khả năng kết nối DB hợp lệ. Vì vậy vẫn cần DB roles ít quyền, input validation, parameterized SQL, secrets và monitoring.

### 6.3. Named volume của DB không được nhân bản bằng scale

~~~yaml
volumes:
  pg_data: {}
~~~

Với PostgreSQL 17, ví dụ:

~~~yaml
volumes:
  - pg_data:/var/lib/postgresql/data
~~~

giữ cluster qua recreate nếu tái gắn đúng volume. **Đừng chạy `--scale db=3` để tạo ba PostgreSQL writers dùng chung volume đó**: đây không phải replication hay HA, và nhiều server processes cùng ghi một data directory có thể gây hỏng dữ liệu hoặc bị cơ chế khóa từ chối.

Muốn PostgreSQL HA/replication, cần cơ chế database-specific, backup/restore, failover, consistency và operator/tool phù hợp; không suy từ cấu hình API replicas.

## 7. Lab: ba API replicas với một Nginx gateway

Bài lab dùng:

- `db`: PostgreSQL 17, secret file, named volume, healthcheck.
- `api`: Python HTTP server trả **instance ID** (hostname container), có `/live` và `/ready`, không publish host port.
- `proxy`: Nginx 1.28 Alpine, một host port loopback, upstream DNS động tới `api:8000`.
- `smoke`: one-off test client theo profile `test`, ghi số response của từng instance và trả exit code cho CI.

Bài lab dành cho **Docker Engine Linux containers** hoặc Docker Desktop sử dụng Linux containers, có Docker Compose plugin. Không áp dụng nguyên cú pháp signal/network cho Windows containers mà không kiểm tra khả năng hỗ trợ.

### 7.1. Cấu trúc thư mục

~~~text
compose-load-balance-lab/
├── compose.yaml
├── .gitignore
├── proxy/
│   └── nginx.conf
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   └── app.py
├── tests/
│   └── smoke.py
└── secrets/
    └── db_password.txt
~~~

Bash/Zsh:

~~~bash
mkdir -p compose-load-balance-lab/proxy compose-load-balance-lab/api
mkdir -p compose-load-balance-lab/tests compose-load-balance-lab/secrets
cd compose-load-balance-lab
printf '%s' 'local-demo-password-change-me' > secrets/db_password.txt
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force compose-load-balance-lab\proxy | Out-Null
New-Item -ItemType Directory -Force compose-load-balance-lab\api | Out-Null
New-Item -ItemType Directory -Force compose-load-balance-lab\tests | Out-Null
New-Item -ItemType Directory -Force compose-load-balance-lab\secrets | Out-Null
Set-Location compose-load-balance-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) "secrets/db_password.txt"),
  "local-demo-password-change-me",
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

Tệp `.gitignore`:

~~~gitignore
secrets/
.env
__pycache__/
*.pyc
~~~

File mật khẩu chỉ để thực hành local. Không commit credential thật, không in secret ra log/Compose config hoặc gắn Docker socket vào công cụ debug.

### 7.2. API Dockerfile

`api/Dockerfile`:

~~~dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY app.py /app/app.py

USER 10001:10001
EXPOSE 8000

CMD ["python", "-u", "/app/app.py"]
~~~

`api/.dockerignore`:

~~~dockerignore
.git
.env
__pycache__/
*.pyc
secrets/
~~~

Cả ba API replicas sử dụng cùng image. Mỗi container được Docker cấp hostname riêng, đủ để minh họa **request nào đã tới container nào**. Trong hệ thống thật có thể dùng instance ID/trace ID ổn định hơn cho telemetry, nhưng đừng lấy hostname container làm business identity.

### 7.3. Python API trả instance ID

`api/app.py`:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

INSTANCE = os.getenv("INSTANCE_ID") or socket.gethostname()
DB_HOST = os.getenv("DB_HOST", "db")
DB_PORT = int(os.getenv("DB_PORT", "5432"))


def db_tcp_reachable():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=1.5):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?", 1)[0]

        if path == "/live":
            status = 200
            payload = {"service": "api", "live": True, "instance": INSTANCE}
        elif path == "/ready":
            ready = db_tcp_reachable()
            status = 200 if ready else 503
            payload = {
                "service": "api",
                "ready": ready,
                "instance": INSTANCE,
                "dbTcpReachable": ready,
            }
        elif path == "/":
            status = 200
            payload = {"service": "api", "instance": INSTANCE}
        else:
            status = 404
            payload = {"error": "not found", "instance": INSTANCE}

        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print(f"API instance={INSTANCE} listening on 0.0.0.0:8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Điểm đáng chú ý:

- Mỗi replica trả `instance` riêng theo hostname container.
- `/ready` thử TCP tới `db:5432`. Đây là **ready cơ bản cho lab**, không phải xác thực PostgreSQL hoặc SQL transaction.
- API bind `0.0.0.0:8000` **bên trong container** để proxy cùng network gọi được; nếu chỉ bind `127.0.0.1`, proxy sẽ gặp lỗi.
- API không lưu session hay cache người dùng trong RAM, phù hợp bài toán scale stateless.
- API không cần DB secret trong bài lab vì chỉ thử TCP; ứng dụng SQL thật cần cấp credential cho mỗi replica với quyền phù hợp.

### 7.4. Cấu hình Nginx load balancer

`proxy/nginx.conf`:

~~~nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    log_format upstream_log
        '$remote_addr "$request" status=$status '
        'upstream=$upstream_addr upstream_status=$upstream_status '
        'request_time=$request_time';

    access_log /var/log/nginx/access.log upstream_log;

    upstream api_pool {
        zone api_pool 64k;
        resolver 127.0.0.11 valid=5s ipv6=off;
        server api:8000 resolve max_fails=2 fail_timeout=5s;
    }

    server {
        listen 80;
        server_name _;

        location = /healthz {
            access_log off;
            default_type text/plain;
            return 200 "proxy-ok\n";
        }

        location / {
            proxy_pass http://api_pool;
            proxy_http_version 1.1;

            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

            proxy_connect_timeout 2s;
            proxy_send_timeout 8s;
            proxy_read_timeout 8s;

            proxy_next_upstream error timeout http_502 http_503 http_504;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 5s;

            # Chỉ để lab nhìn thấy địa chỉ upstream đã được chọn.
            add_header X-Upstream-Addr $upstream_addr always;
        }
    }
}
~~~

**Giải thích quyết định:**

- `upstream api_pool` định nghĩa **điểm chọn backend thực sự**.
- `resolver ...` và `resolve` giúp proxy cập nhật địa chỉ theo Docker DNS thay vì giữ mãi một IP đã resolve ban đầu.
- `zone` hỗ trợ cập nhật pool giữa các Nginx worker processes.
- `max_fails`/`fail_timeout` dùng passive failure handling; đây **không phải** active probing mọi replica ở tầng ứng dụng.
- `proxy_next_upstream_tries 2` và timeout giới hạn ngăn loop retry vô hạn cho các lỗi/phản hồi được cấu hình.
- `/healthz` chỉ xác nhận **proxy tự chạy**, không có nghĩa tất cả upstream API đã ready. Vì vậy smoke test còn gọi `/ready` qua proxy.
- `X-Upstream-Addr` hữu ích trong lab nhưng có thể tiết lộ IP topology nội bộ; **xóa header này ở production** nếu không có lý do công bố.

**Yêu cầu Nginx:** bản 1.28 hỗ trợ upstream `server ... resolve` trong Nginx OSS. Khi thay image, luôn chạy `nginx -t` và kiểm tra release/version. Không nhầm syntax này với một cấu hình Nginx cũ chỉ resolve upstream hostname một lần.

### 7.5. Smoke test từ container chỉ ở mạng edge

`tests/smoke.py`:

~~~python
import collections
import json
import sys
import urllib.request

BASE = "http://proxy"
seen = collections.Counter()

try:
    with urllib.request.urlopen(BASE + "/healthz", timeout=5) as response:
        if response.status != 200:
            raise AssertionError("proxy is not healthy")

    with urllib.request.urlopen(BASE + "/ready", timeout=5) as response:
        document = json.loads(response.read().decode("utf-8"))
        if response.status != 200 or document.get("ready") is not True:
            raise AssertionError("upstream API is not ready")

    for _ in range(30):
        with urllib.request.urlopen(BASE + "/", timeout=5) as response:
            document = json.loads(response.read().decode("utf-8"))
            if response.status != 200 or document.get("service") != "api":
                raise AssertionError("unexpected HTTP response")
            instance = document.get("instance")
            if not instance:
                raise AssertionError("missing instance identity")
            seen[instance] += 1

except Exception as exc:
    print(f"FAIL smoke: {type(exc).__name__}: {exc}", file=sys.stderr)
    sys.exit(1)

print(f"PASS 30 HTTP requests, observed {len(seen)} instance(s)")
for instance, count in sorted(seen.items()):
    print(f"  {instance}: {count}")

if len(seen) < 2:
    print(
        "WARN: one instance seen; inspect DNS/upstream and retry the observation",
        file=sys.stderr,
    )
~~~

Một bài smoke test nên **fail** khi endpoint không phản hồi, status sai hoặc payload không đúng. Nhưng thống kê chỉ 30 request **không phải bài kiểm chứng phân phối công bằng về thống kê**, nên việc chỉ thấy một instance được ghi WARN để điều tra chứ không tự suy ra cơ chế upstream chắc chắn hỏng.

Nếu muốn CI khẳng định cân bằng tải ở mức sâu hơn, cần phép thử có kiểm soát số replicas thật, instrumentation từ proxy và tiêu chí/timeout phù hợp thay vì chỉ một số mẫu may rủi.

### 7.6. File Compose hoàn chỉnh

`compose.yaml`:

~~~yaml
name: compose_lb_lab

services:
  db:
    image: postgres:17-alpine
    restart: unless-stopped
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    networks:
      - data_net
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 15s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: compose-lb-api:dev
    restart: unless-stopped
    environment:
      DB_HOST: db
      DB_PORT: "5432"
    expose:
      - "8000"
    networks:
      - app_net
      - data_net
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

  proxy:
    image: nginx:1.28-alpine
    restart: unless-stopped
    ports:
      - "127.0.0.1:${LB_PORT:-8088}:80"
    volumes:
      - type: bind
        source: ./proxy/nginx.conf
        target: /etc/nginx/nginx.conf
        read_only: true
        bind:
          create_host_path: false
    networks:
      - edge
      - app_net
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test:
        - CMD-SHELL
        - "wget -q -O /dev/null http://127.0.0.1/healthz"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 5s

  smoke:
    profiles: ["test"]
    image: python:3.12-alpine
    restart: "no"
    command: ["python", "/tests/smoke.py"]
    volumes:
      - type: bind
        source: ./tests/smoke.py
        target: /tests/smoke.py
        read_only: true
        bind:
          create_host_path: false
    networks:
      - edge
    depends_on:
      proxy:
        condition: service_healthy

networks:
  edge: {}
  app_net:
    internal: true
  data_net:
    internal: true

volumes:
  pg_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

### 7.7. Vì sao một API service có thể scale ở file này?

- **Không có `container_name`.** Compose được phép tạo nhiều container theo service.
- **Không có `ports` ở `api`.** Các replicas không cạnh tranh cùng host port.
- **Có `expose: ["8000"]`** để mô tả container port, nhưng việc kết nối được quyết định bởi listener/network.
- **Cùng `app_net`** cho proxy và mọi API replica. Nginx dùng `api:8000`, không hardcode IP.
- **Cùng `data_net`** cho mọi API replica và PostgreSQL. Mỗi replica tự mở connection tới DB khi cần.
- **Không có writable per-replica state quan trọng** trong API image. Code trả lời HTTP và không lưu session.
- **DB giữ một replica** cùng named volume/secret; database không được “scale theo API” bằng cách dùng chung volume.
- **Profile test** không được khởi chạy bởi `up -d` mặc định. Smoke job trả exit code cho pipeline khi gọi `run --rm`.

### 7.8. Healthcheck và recovery chỉ tới đâu?

- `db.healthcheck` phản ánh PostgreSQL listener, không chứng minh toàn bộ SQL auth/schema.
- `api.healthcheck` dùng `/ready` và TCP DB, không đọc Nginx status.
- `proxy.healthcheck` chỉ kiểm Nginx tự nhận request `/healthz`.
- `depends_on` hỗ trợ thứ tự/điều kiện startup; **không cung cấp vòng reconciliation toàn cục** cho cả hệ thống khi DB/proxy/API hỏng sau đó.
- `restart: unless-stopped` có thể khởi động lại **cùng container** khi tiến trình thoát theo cơ chế Engine; không tạo thêm replica mới để thay số lượng thiếu sau mọi kiểu dừng/xóa.
- Nginx passive failure detection khác với Docker health state; test HTTP end-to-end vẫn cần thiết.

## 8. Chạy lab: tạo ba API replicas nhưng chỉ một host port

### 8.1. Kiểm tra cấu hình và Nginx

~~~bash
docker context show
docker compose version
docker compose config --quiet
docker compose config
~~~

`docker compose config` cho thấy mô hình cuối, nội suy `LB_PORT` và các trường network/volume/healthcheck; nó **không chạy container**, cũng không xác minh Nginx config mount thực sự hợp lệ.

Build API:

~~~bash
docker compose build api
~~~

### 8.2. Scale và chờ readiness

~~~bash
docker compose up -d --scale api=3 --wait --wait-timeout 120
docker compose ps -a
docker compose ps -q api
~~~

`--wait`/`--wait-timeout` yêu cầu Compose plugin hỗ trợ. Nếu plugin cũ, chạy:

~~~bash
docker compose up -d --scale api=3
docker compose ps -a
docker compose logs --timestamps --tail=100 db api proxy
~~~

rồi dùng polling có deadline tới `/ready` và inspect health state, không chờ một khoảng `sleep` đoán mò.

**Điều cần xác minh:**

- Ba container API được tạo.
- Chỉ proxy có published host port, mặc định 8088.
- PostgreSQL ở trạng thái healthy; API replicas có healthcheck đạt; Nginx có thể chạy.
- Không có container `smoke` khi profile test chưa bật.

### 8.3. Xác minh Nginx thực sự nhận cấu hình

~~~bash
docker compose exec proxy nginx -t
docker compose logs --timestamps --tail=80 proxy
~~~

Nếu Nginx báo chỉ thị `resolve` không hợp lệ, kiểm tra phiên bản image/Nginx và cú pháp; đừng kết luận lỗi Docker Compose scale.

Xem DNS từ bên trong proxy nếu image có công cụ phù hợp:

~~~bash
docker compose exec proxy sh -c 'nslookup api'
~~~

Tùy Docker Engine resolver và thời điểm, DNS có thể cung cấp nhiều địa chỉ IP. Ghi nhận kết quả và đối chiếu IP với các container API, **không dùng các IP động này làm cấu hình upstream cố định**.

### 8.4. Truy cập bằng điểm vào ổn định

Bash/Zsh:

~~~bash
curl -fsS http://127.0.0.1:8088/
curl -fsS http://127.0.0.1:8088/live
curl -fsS http://127.0.0.1:8088/ready
~~~

PowerShell:

~~~powershell
Invoke-RestMethod http://127.0.0.1:8088/
Invoke-RestMethod http://127.0.0.1:8088/live
Invoke-RestMethod http://127.0.0.1:8088/ready
~~~

Kết quả mẫu:

~~~json
{"service": "api", "instance": "a13e4f4d2c8b"}
~~~

Các lần gọi có thể trả các giá trị `instance` khác nhau. Nếu `LB_PORT` khác 8088, thay đúng host port. Không gọi `127.0.0.1:8000` từ host vì API không có published port.

### 8.5. Chạy một smoke job trong network

~~~bash
docker compose --profile test run --rm --no-deps smoke
~~~

`--no-deps` chỉ được dùng ở đây vì stack core đã được khởi động và chờ trước; nếu chưa chạy proxy/API/DB, nó không tự khởi động những dependency để bảo đảm test pass.

Kết quả ví dụ:

~~~text
PASS 30 HTTP requests, observed 3 instance(s)
  0da67b14429a: 9
  5b78ca88c361: 11
  e3c921bc749f: 10
~~~

**Đây chỉ là minh họa phân phối**, không phải kết quả đã được thực thi. Số request mỗi instance có thể khác do DNS/cache/routing và tải thực tế. Mục tiêu chính là biết **backend nào trả lời** và chứng minh test nhận được response hợp lệ.

### 8.6. Đo phân phối từ host (không cần jq)

Bash/Zsh:

~~~bash
for i in $(seq 1 24); do
  curl -fsS http://127.0.0.1:8088/
  printf '\n'
done
~~~

PowerShell:

~~~powershell
1..24 | ForEach-Object {
    (Invoke-RestMethod http://127.0.0.1:8088/).instance
} | Group-Object | Sort-Object Name | Format-Table Count, Name
~~~

Trong Bash, mỗi JSON response có `instance`, bạn có thể đối chiếu bằng mắt hoặc dùng parser JSON tùy môi trường. Không yêu cầu tất cả replicas nhận **chính xác 8/24** request.

### 8.7. Kiểm tra logs và metrics

~~~bash
docker compose logs --timestamps --tail=100 api
docker compose logs --timestamps --tail=100 proxy
docker stats --no-stream
~~~

Nginx `access_log` trong lab in `upstream=IP:port` và `status`. Với một số request thất bại rồi được retry, `$upstream_addr`/`$upstream_status` có thể chứa nhiều upstream entries; đây là bằng chứng nên quan sát, không chỉ nhìn HTTP cuối cùng.

`docker stats --no-stream` là snapshot tài nguyên, không phải đo đầy đủ throughput/p95/p99. Để benchmark kết luận scale có lợi, cần tool tải được kiểm soát, đủ thời gian warm-up, metrics hệ thống và so sánh điều kiện tương đương.

## 9. Kiểm tra khi thay đổi số replica

### 9.1. Tăng từ ba lên bốn

~~~bash
docker compose up -d --scale api=4
docker compose ps -a api
docker compose logs --timestamps --tail=50 proxy
~~~

Dùng smoke test hoặc nhiều HTTP requests để quan sát instance mới. Nginx cần thời gian cập nhật DNS theo cấu hình; không cam kết **request ngay sau `up`** sẽ đi tới replica mới.

### 9.2. Giảm xuống hai

~~~bash
docker compose up -d --scale api=2
docker compose ps -a api
~~~

Compose có thể dừng/xóa các container vượt số mong muốn; quá trình đó cần ứng dụng và load balancer **chịu được kết nối đang chạy bị rút khỏi pool**.

Một service HTTP production nên có graceful shutdown: ngừng nhận việc mới, drain in-flight requests và thoát trong `stop_grace_period` phù hợp. Lab Python tối giản **chưa cài đặt signal handler/drain hoàn chỉnh**, vì vậy không dùng nó làm bằng chứng zero-downtime rollout.

### 9.3. Khôi phục ba replica

~~~bash
docker compose up -d --scale api=3 --wait --wait-timeout 120
docker compose --profile test run --rm --no-deps smoke
~~~

Luôn ghi lại số replica được yêu cầu và số thực tế, vì `docker compose ps` có thể hiển thị các container đã dừng khi dùng `-a`.

### 9.4. Đừng scale PostgreSQL như API stateless

~~~bash
# KHÔNG chạy trên cùng named volume PostgreSQL của lab:
docker compose up -d --scale db=3
~~~

Ba PostgreSQL processes dùng cùng một `pg_data` không tạo ra một cụm database có replication. Đó là anti-pattern có nguy cơ hỏng dữ liệu.

Muốn tăng database capacity, có thể cần tối ưu truy vấn/index, connection pooling, read replicas, partitioning, vertical resources hoặc kiến trúc database HA chuyên dụng, tùy workload.

## 10. Giả lập mất một API replica và quan sát failover

Chỉ thử trên project lab riêng, không trên ứng dụng đang có traffic thật.

### 10.1. Xác định container cần dừng

~~~bash
docker compose ps -q api
~~~

Trong Bash:

~~~bash
CID="$(docker compose ps -q api | head -n 1)"
printf "chosen=%s\n" "$CID"
~~~

PowerShell:

~~~powershell
$cid = @(docker compose ps -q api)[0]
Write-Output "chosen=$cid"
~~~

**Bảo đảm ID không rỗng và đó thực sự là một container API của đúng project/Engine.** Không dùng container ID từ project khác.

### 10.2. Dừng đúng một container, không dừng cả service

Bash:

~~~bash
docker stop -t 10 "$CID"
~~~

PowerShell:

~~~powershell
docker stop -t 10 $cid
~~~

Ta dùng `docker stop <container-id>` để dừng **một replica cụ thể**. Lệnh:

~~~bash
docker compose stop api
~~~

có thể dừng **toàn bộ các replica của service `api`**, không phù hợp với bài thử “mất một replica”.

### 10.3. Quan sát trong cửa sổ hội tụ

~~~bash
docker compose ps -a api
docker compose logs --timestamps --tail=80 proxy
~~~

Gọi lại nhiều request qua Nginx:

~~~bash
for i in $(seq 1 20); do
  curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8088/
done
~~~

Kỳ vọng sau khi DNS/proxy hội tụ, traffic có thể tiếp tục phục vụ bằng những API replicas còn chạy.

**Không cam kết mọi request đều trả 200 trong suốt thời điểm replica mất.** Có thể có kết nối/reset, lỗi 502/504 hoặc request đang chạy bị ngắt trước khi Nginx nhận biết upstream không còn dùng được. Mức gián đoạn phụ thuộc timeout, DNS, retry policy, tải và cách application shutdown.

### 10.4. Kiểm tra Docker health và Nginx failure detection là hai lớp

Nếu chỉ một API container bị đánh dấu `unhealthy` nhưng vẫn **running**, Docker DNS không nhất thiết loại endpoint đó ngay theo health status. Nginx passive failure handling chỉ dựa vào những lỗi upstream nó quan sát, **không tự đọc Docker health log**.

Để thực sự có active health-aware routing, cần tích hợp cơ chế health của balancer/service registry hoặc nền tảng orchestration tương ứng và test failure modes cụ thể.

### 10.5. Khôi phục số replica

~~~bash
docker compose up -d --scale api=3 --wait --wait-timeout 120
docker compose ps -a api
docker compose --profile test run --rm --no-deps smoke
~~~

Lệnh này chủ động đưa stack về **ba API replicas**. Đừng ngầm giả định Compose local liên tục tạo một container thay thế ngay khi bạn dừng một replica, như một desired-state controller có scheduler đầy đủ.

## 11. Một proxy cũng có thể là single point of failure

Trong lab chỉ có **một Nginx proxy**:

~~~text
Client → proxy → 3 API replicas
~~~

Nếu proxy container, Docker host, network ingress hoặc kết nối host port gặp lỗi, **cả ba API replicas vẫn có thể healthy nhưng client ngoài host vẫn không truy cập được**.

### 11.1. Không có HA chỉ vì API có ba replica

Một kiến trúc HA cần xét tối thiểu:

- Nhiều điểm ingress/load balancer hoặc dịch vụ LB được nhà cung cấp vận hành với HA.
- Health/failure detection và chuyển traffic khi một ingress node mất.
- Host/availability-zone failure domain, không chỉ container process failure.
- Cơ chế DNS/VIP/anycast/service routing phù hợp môi trường.
- Triển khai, rollback, restart/draining và quan sát được.
- Database availability, durability, backup và failover riêng.

Compose local trên một Docker Engine có thể phục vụ rất tốt lab dev/test và dịch vụ nhỏ, nhưng **không tự biến một host thành nền tảng multi-host HA**.

### 11.2. Điểm vào ổn định không có nghĩa Internet-ready

Lab dùng:

~~~yaml
ports:
  - "127.0.0.1:8088:80"
~~~

Điều này chỉ publish trên host loopback cho phát triển cục bộ. Nếu cần public traffic, phải thiết kế DNS, TLS certificate, firewall, reverse proxy trust headers, authentication/rate limiting và quyền truy cập riêng.

Không thay thành `0.0.0.0:80:80` rồi coi đó là toàn bộ checklist production.

## 12. Stateless API và dữ liệu được chia sẻ: điều kiện trước khi scale

### 12.1. Tại sao stateless quan trọng?

Nếu API A lưu giỏ hàng/session người dùng chỉ trong RAM của container A, request tiếp theo được Nginx chuyển tới API B có thể **không nhìn thấy trạng thái đó**.

Cách xử lý:

- Lưu session/state trong database hoặc kho state dùng chung phù hợp.
- Dùng token/session stateless được ký đúng nếu hợp với mô hình bảo mật.
- Sử dụng idempotency key và transaction cho thao tác ghi quan trọng.
- Không lưu upload quan trọng trong lớp ghi container; dùng object store/volume theo kiến trúc an toàn.
- Nếu cần sticky sessions, coi đó là **lựa chọn có giới hạn**, không phải biện pháp thay thế cho thiết kế state bền vững.

### 12.2. Sticky sessions có giới hạn

LB có thể hỗ trợ stickiness ở tầng cookie/client key tùy công cụ. Nhưng:

- Backend chết làm session gắn với nó mất đường.
- Thay replica hoặc scale down có thể buộc client đổi backend.
- Phân phối không đều nếu một số user chiếm nhiều tài nguyên.
- Không tự giải quyết tính nhất quán dữ liệu hoặc các yêu cầu cache invalidation.

Trong lab, để đơn giản, API trả ID và không giữ session. Không tự thêm stickiness nếu mục tiêu là **thấy request được phân tán**.

### 12.3. Mọi API replica đều có thể tạo kết nối DB

Nếu mỗi API instance có pool tối đa 15 connections, scale từ hai lên bốn có thể tăng ngân sách kết nối từ khoảng 30 lên 60, chưa tính worker/maintenance tools. PostgreSQL có giới hạn connection và chi phí bộ nhớ/tài nguyên cho mỗi connection.

Khi thiết kế quy mô:

- Đặt tổng connection budget phù hợp `max_connections` và nhu cầu DB.
- Có thể dùng connection pooling chuyên dụng như PgBouncer với kiến trúc đúng.
- Đo CPU, disk IOPS, network, locks, slow queries.
- Tránh tăng API replicas khi bottleneck thật là một query chậm hoặc database lock.
- Đo và giới hạn concurrency theo upstream.

**Scale chiều ngang có thể tăng tải cho dependency**, nên cần đo toàn bộ đường request, không chỉ CPU của API.

## 13. Tài nguyên: scale không làm CPU và RAM vô hạn

### 13.1. Số replica nhân lên chi phí

Nếu một API replica dùng khoảng 120 MiB RAM trong một workload cụ thể, bốn replica có thể cần xấp xỉ 480 MiB cho riêng tiến trình đó, chưa tính proxy, DB, cache, page cache và overhead của Engine. Đây là **ví dụ số học**, không phải benchmark của image Python trong lab.

Hãy đo trước/sau:

~~~bash
docker stats --no-stream
docker compose ps -a
~~~

`docker stats --no-stream` là snapshot ngắn; không đủ để kết luận p95/p99 latency, throughput hoặc memory leak. Cần metrics theo thời gian và tải tương đương.

### 13.2. Giới hạn tài nguyên ở cấp service

Một cấu hình minh họa có thể dùng:

~~~yaml
services:
  api:
    cpus: 0.50
    mem_limit: 256m
~~~

Tùy Docker Engine/Compose version, các trường `cpus`, `mem_limit` áp dụng giới hạn tài nguyên tương ứng trong môi trường hỗ trợ. **Không thêm số này mù quáng**: nếu quá thấp, app có thể bị throttling hoặc OOM, làm hệ thống chậm hơn dù đã tăng replica.

Đối với `deploy.resources`, phải kiểm tra semantics được triển khai trong Compose local và công cụ orchestrator thật. Khai báo YAML tồn tại không phải bảo đảm mọi runtime đều thực thi cùng một cách.

### 13.3. Scale đúng bottleneck

| Tín hiệu | Cách phân tích | Scale API có thể giúp? |
| --- | --- | --- |
| CPU API bão hòa, requests độc lập | Đo CPU/throughput trước-sau | Có thể, nếu host còn CPU |
| RAM API tăng theo số phiên, OOM | Memory profile, limit, session handling | Có thể làm OOM lan ra nhiều replica nếu chưa sửa |
| DB query chậm | Slow query, locks, index, I/O | Thường **không** chữa được bằng API scale |
| Upstream SaaS rate-limited | 429, retry budget, quotas | Thường làm tệ hơn nếu tăng concurrency |
| Nginx proxy bão hòa | LB metrics, worker_connections, CPU | Cần thiết kế/scale ingress, không chỉ API |
| Host NIC/disk/CPU hết tài nguyên | Host metrics và container stats | Thêm replica trên cùng host không tạo tài nguyên mới |
| Một replica chết | Kiểm tra logs, health, signal và routing | Replica khác có thể tiếp tục nếu LB xử lý đúng |

### 13.4. Backpressure và concurrency

Ngay cả khi có ba replica, có thể cần rate limit, queue depth limit, timeout và circuit breaker để tránh upstream bị dồn request. Một hệ thống “có load balancer” nhưng không có **giới hạn tải** vẫn có thể sụp do database hoặc dịch vụ ngoài quá tải.

Không cấu hình retry vô hạn ở cả client, proxy và ứng dụng: các lớp retry chồng nhau có thể làm số lần gọi downstream tăng mạnh trong một sự cố.

## 14. Graceful shutdown, draining và thay replica

### 14.1. Khi scale down hoặc deploy image mới

Một container API có thể đang xử lý request dài. Compose gửi stop signal, thường `SIGTERM` theo mặc định/config, sau đó đợi khoảng `stop_grace_period` trước khi có thể buộc kết thúc.

Ví dụ:

~~~yaml
services:
  api:
    stop_signal: SIGTERM
    stop_grace_period: 20s
~~~

Cấu hình này **không tự viết shutdown handler**. Ứng dụng phải nhận tín hiệu, ngừng nhận request mới, đợi in-flight requests rồi đóng connection trước deadline.

### 14.2. Load balancer cần ngừng chọn backend cũ

Một kế hoạch deploy giảm gián đoạn thường gồm:

1. Đăng ký/khởi động replica mới.
2. Đợi startup/readiness thật sự đạt.
3. Đưa replica mới vào upstream pool.
4. Đánh dấu replica cũ không nhận traffic mới.
5. Drain requests/connection của replica cũ.
6. Stop/recreate replica cũ có deadline.
7. Kiểm tra lỗi, latency và rollback khi cần.

Compose local có thể tạo/recreate container theo lệnh, nhưng **không tự cung cấp một rolling update controller đầy đủ với traffic draining theo tất cả các bước này**. Nginx và cơ chế deploy phải được phối hợp thực tế.

### 14.3. WebSocket, streaming và long polling

Một request HTTP ngắn khác một kết nối WebSocket/stream tồn tại hàng phút. Khi giảm replica:

- Kết nối đang mở có thể bị ngắt và client cần reconnect.
- Proxy có thể cần các header/timeouts phù hợp với protocol.
- Session routing và auth phải còn đúng sau reconnect.
- Dữ liệu không được chỉ giữ trong bộ nhớ một container.

Lab JSON/HTTP request ngắn không kiểm chứng các yêu cầu đó; đừng lấy kết quả smoke test làm cam kết zero-downtime WebSocket.

## 15. CI và kiểm thử: xác minh LB không chỉ bằng một request

### 15.1. Những điều nên kiểm tra tự động

1. `docker compose config --quiet` thành công và image build được.
2. `docker compose ps -q api` cho thấy **đúng số container mong muốn** ở thời điểm test.
3. Mỗi replica có healthcheck phù hợp, không có restart loop.
4. Proxy startup và `nginx -t` thành công.
5. HTTP qua **điểm vào proxy** trả status/payload đúng.
6. Truy cập lặp có thể quan sát identity của backend phục vụ; proxy log ghi upstream.
7. Sau mất một replica, hệ thống vẫn phục vụ ở mức kỳ vọng theo chính sách failure/timeouts.
8. Không có fixed host port trên API replicas; không publish DB.
9. Network membership và secret mount đúng.
10. Cleanup chỉ xóa project/test volume được sở hữu riêng.

### 15.2. Cách chạy trên project CI riêng

Giả sử runner cung cấp file secret lab/tương đương và tên job duy nhất:

~~~bash
docker compose -p lb_ci_42 config --quiet
docker compose -p lb_ci_42 build api
docker compose -p lb_ci_42 up -d --scale api=3 --wait --wait-timeout 120
docker compose -p lb_ci_42 exec proxy nginx -t
docker compose -p lb_ci_42 --profile test run --rm --no-deps smoke
docker compose -p lb_ci_42 down
~~~

Những lệnh này là **minh họa theo thứ tự**. Pipeline thật phải fail ngay khi một lệnh non-zero, thu `ps/logs/inspect` khi lỗi và chạy cleanup trong khối `finally`/`always`.

Nếu nhiều jobs dùng cùng Docker Engine, chỉ đổi `-p` vẫn không tách host port. File lab có published port 8088 cố định, nên CI song song có thể cần:

- Cấp `LB_PORT` khác cho từng job.
- Dùng file override CI **không publish host port**, chạy `smoke` nội bộ Docker network.
- Dùng runner/Engine riêng mỗi job.

Một CI test service không cần host port vì nó gọi `http://proxy` trong `edge`.

### 15.3. CI không nên chỉ đo tần suất instance trên 30 request

Cơ chế DNS/cache, request concurrency, keepalive, trạng thái backend và thuật toán của LB đều ảnh hưởng mẫu phân phối. Một test “30 requests phải chia 10/10/10” rất dễ **flaky** dù LB có hoạt động.

Phép thử ổn định hơn là:

- Xác minh có ba replicas thật.
- Xác minh DNS/resolver/proxy config hỗ trợ cập nhật địa chỉ.
- Xác minh một luồng request qua proxy đạt status/payload.
- Quan sát được instance ID/upstream logs theo tải có kiểm soát.
- Kiểm chứng failure handling với deadline và lỗi được cho phép đã xác định.
- Chạy load test riêng có độ dài và số mẫu đủ để đánh giá fairness/latency.

### 15.4. Đo đúng chỉ số vận hành

| Chỉ số | Tại sao quan trọng |
| --- | --- |
| Throughput requests/s | Đo khả năng xử lý hữu ích, không chỉ số replica |
| Latency p50/p95/p99 | Đo tail latency, tránh kết luận từ thời gian trung bình |
| 5xx và upstream retries | Phát hiện backend lỗi hoặc proxy retry nhiều |
| Active connections và queue depth | Tìm nghẽn tại proxy/API/DB |
| Container CPU/RAM/OOM | Phân biệt bottleneck tài nguyên và lỗi logic |
| DB connections/locks/query duration | Tìm bottleneck chung khi tăng API |
| Service replica count theo thời gian | Phát hiện mất replica, recreate và scale ngoài ý muốn |
| Readiness/health transitions | Phát hiện backend không sẵn sàng |
| Deployment/recreate timeline | Liên hệ lỗi với thay image, config và stop |

Không chạy benchmark tải cao trên hạ tầng chia sẻ hoặc DB chứa dữ liệu thật nếu chưa có mức tải an toàn và quyền phù hợp.

## 16. Troubleshooting: vì sao scale rồi vẫn lỗi?

| Triệu chứng | Nguyên nhân có thể | Bằng chứng/hướng xử lý |
| --- | --- | --- |
| `--scale api=3` báo lỗi | Có `container_name` hoặc xung đột cấu hình replica | Bỏ container_name, xem `docker compose config` |
| Chỉ một API replica chạy | Scale command không dùng đúng project, image crash hoặc resource thiếu | `ps -a api`, logs, ExitCode/health |
| Port already allocated | API replicas cùng publish host port cố định | Chỉ proxy publish host port |
| Host gọi API trực tiếp `:8000` không được | API chỉ có container port, không có `ports` | Gọi qua proxy `:8088` hoặc client trong network |
| Proxy trả 502 sau scale | Nginx upstream chưa thấy IP mới, backend chưa ready, stale DNS | `nginx -t`, logs, DNS/resolver, readiness |
| Proxy luôn trả cùng instance | Nginx chỉ resolve một IP hoặc pool/requests chưa phân phối | `nslookup api`, Nginx config/logs, kiểm tra mẫu |
| API `unhealthy` nhưng vẫn nhận traffic | LB không đọc Docker health state, passive failure detection khác | Health logs, upstream status, thiết kế active checks nếu cần |
| Một replica stop nhưng request đôi lúc 502 | DNS convergence, connection reset, thiếu retry/timeout/draining | Timeline Nginx logs và container states |
| Nginx `nginx -t` báo unknown parameter `resolve` | Phiên bản/edition Nginx không hỗ trợ upstream dynamic resolve | Dùng image đủ mới hoặc đổi cơ chế discovery |
| Nginx khỏe nhưng toàn bộ API mất | `/healthz` chỉ kiểm proxy process | Kiểm tra `/ready` qua proxy và upstream logs |
| API trả 503 khi DB dừng | API readiness phụ thuộc DB TCP | DB logs, `pg_isready`, connection handling |
| Tăng API mà throughput không tăng | DB, proxy, host CPU/network hoặc upstream là bottleneck | Metrics end-to-end, load test có kiểm soát |
| PostgreSQL báo too many connections | Mỗi replica mở thêm connection pools | Giới hạn pool/concurrency, DB capacity |
| User session “mất” sau request | Session lưu RAM từng replica | Shared session store/token phù hợp |
| POST bị xử lý trùng sau retry | Side effect không idempotent | Idempotency key/transaction/điều kiện retry |
| Đổi image làm một số replica trả payload khác | Rolling/recreate không đồng bộ hoặc image tag mutability | Image digests, deployment version headers |
| API replica CPU cao nhưng DB idle | App logic hoặc uneven load/sticky routing | Per-replica metrics, queue, algorithm |
| Stop một replica làm mất tất cả traffic | Đã dừng cả service hoặc proxy chỉ biết một backend | Kiểm tra command `stop` và upstream membership |
| DB "trống" sau đổi project | Named volume đổi tên theo project | `docker volume ls/inspect`, `.Mounts` |
| CI jobs đụng cổng 8088 | `-p` không cô lập host port | Dynamic `LB_PORT`, no-publish CI override |
| Nguy cơ lộ IP upstream ra client | `X-Upstream-Addr` bật ở public ingress | Chỉ dùng trong lab, bỏ ở production |

### 16.1. Lộ trình điều tra theo bằng chứng

~~~text
1. docker context show / docker compose config
                         │
                         ▼
2. docker compose ps -a api proxy db
                         │
                         ▼
3. Xác minh số replica, ExitCode, health state
                         │
                         ▼
4. docker network inspect / Docker DNS "api"
                         │
                         ▼
5. Nginx -t, upstream logs và request qua proxy
                         │
                         ▼
6. Phân biệt lỗi kết nối, timeout, HTTP status, auth
                         │
                         ▼
7. Đo CPU/RAM, DB pool và request latency
                         │
                         ▼
8. Sửa root cause, xác minh scale/failure/recovery
~~~

Không chỉ tăng `proxy_next_upstream_tries`, `healthcheck.retries` hay số API replicas khi chưa biết lỗi thuộc tầng nào. Các retry chồng nhau có thể tạo thêm tải khi hệ thống đã quá tải.

### 16.2. Lệnh inspect khi cần

~~~bash
docker compose ps -q api
docker compose logs --timestamps --tail=150 api proxy db
docker network ls --filter "label=com.docker.compose.project=compose_lb_lab"
docker volume ls --filter "label=com.docker.compose.project=compose_lb_lab"
~~~

Sau khi lấy ID container từ output:

~~~bash
docker container inspect API_CONTAINER_ID --format '{{json .State.Health}}'
docker container inspect API_CONTAINER_ID --format 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}'
docker container inspect API_CONTAINER_ID --format '{{json .NetworkSettings.Networks}}'
~~~

Nếu nhiều replica API, inspect **từng ID**. Một instance healthy không chứng minh ba instance đều ready. Khi container bị recreate, ID mới có thể có `RestartCount=0`; đó không phải lịch sử toàn bộ các lần deploy.

## 17. Khi nào Compose + Nginx đủ, khi nào cần nền tảng khác?

| Tình huống | Giải pháp có thể phù hợp | Lý do |
| --- | --- | --- |
| Dev/test trên một máy | Compose + một proxy và `--scale` | Đơn giản, quan sát được request routing |
| Demo phân phối HTTP và failover cơ bản | Compose + Nginx DNS upstream | Học discovery, health limitations, retries |
| Dịch vụ nhỏ có một host được quản trị | Compose + LB/proxy và monitoring | Có thể phù hợp nếu chấp nhận giới hạn host/HA và có runbook |
| Nhiều host, rolling update, self-healing | Orchestrator có scheduling/health/reconciliation | Compose local một mình không đáp ứng tất cả |
| Cần ingress HA, TLS/edge WAF/traffic policy | Load balancer/ingress được quản trị hoặc triển khai HA | Tránh một proxy là single point of failure |
| Cần autoscaling theo metric | Controller/platform có autoscaling policy | `--scale` thủ công không đo CPU/latency để tự quyết định |
| Database HA/replication | Công cụ PostgreSQL/DB chuyên dụng | API scale không tạo DB replication |
| Stateful jobs dài, message processing | Worker/queue architecture, idempotency, drain | Không thể dựa vào HTTP LB để bảo đảm job semantics |

### 17.1. Chọn theo yêu cầu, không theo độ nổi tiếng của công cụ

Một team chỉ cần chạy kiểm thử tích hợp trong CI có thể không cần Kubernetes. Ngược lại một dịch vụ có yêu cầu phục vụ liên tục đa vùng/đa host khó đáp ứng bằng một `compose.yaml` và một proxy trên cùng máy.

Nên quyết định dựa trên SLO, recovery time, ngân sách vận hành, lưu lượng, yêu cầu bảo mật và năng lực đội ngũ.

### 17.2. Đừng nhầm hình thức cấu hình với năng lực runtime

Một YAML có `services`, `deploy`, `healthcheck`, `scale` hoặc `networks` là **mô tả mong muốn**, không tự xác nhận platform sẽ thực thi mọi cơ chế như active health routing, autoscaler, rollout orchestration và HA. Luôn thử trên đúng Engine/orchestrator/Compose version được dùng.

## 18. Checklist trước khi gọi một stack là "có cân bằng tải"

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Service nào được scale? | `api` stateless, đúng số replica |
| Đã bỏ `container_name` cố định? | Có |
| API có host port cố định không? | Không, chỉ container port |
| Điểm vào HTTP ổn định ở đâu? | `proxy` publish host port phù hợp |
| Proxy dùng upstream pool thật? | `nginx -t`, `upstream api_pool` |
| DNS có được cập nhật khi IP đổi? | `resolve`/resolver và test recreate |
| Các replicas có cùng network với proxy? | `app_net` membership |
| API kết nối data tier thế nào? | `data_net`, `db:5432` |
| DB có bị scale nhầm? | Chỉ một PostgreSQL writer trên volume |
| Docker health và LB health có bị nhầm? | Phân biệt readiness và passive LB failures |
| Nginx health endpoint có quá nông? | Có thêm end-to-end `/ready` test |
| Retry có giới hạn thời gian/số lần? | Timeout và chính sách idempotency |
| Session có bị giữ riêng trong RAM? | Không, hoặc có thiết kế shared state/sticky rõ |
| Có graceful drain khi giảm replica? | Signal handler, stop grace, traffic draining plan |
| Mất một replica có còn phục vụ? | Fault-injection test với logs/metrics |
| Mất proxy/host thì sao? | Có SLO/HA plan tương ứng |
| Đã đo bottleneck end-to-end? | p95/p99, 5xx, DB connections, CPU/RAM |
| Resource limits có hợp lý? | Được đo, không OOM/throttling bất ngờ |
| Secrets có cấp quyền tối thiểu? | DB password không phát tán vào proxy/test |
| Data PostgreSQL có bền vững? | Volume đúng path, backup/restore riêng |
| CI có project riêng và host port không xung đột? | `-p` + dynamic/no published port |
| Có artifact chẩn đoán khi lỗi? | `ps`, logs, health, upstream metrics |
| Có hiểu ranh giới Compose local? | Không hứa autoscaling hay HA đa host nếu chưa triển khai |

## 19. Câu hỏi tự kiểm tra và bài tập thực hành

**Bài 1 — Phân biệt ba cơ chế.** Giải thích sự khác nhau giữa `--scale api=3`, Docker DNS service name `api` và Nginx upstream. Cơ chế nào là điểm quyết định backend cho mỗi HTTP request trong lab?

**Bài 2 — Trùng host port.** Vì sao khai báo `ports: ["127.0.0.1:8000:8000"]` trực tiếp trên API gây lỗi khi scale ba replicas trên cùng host? Đề xuất một điểm vào ổn định.

**Bài 3 — `container_name`.** Một service có `container_name: api-prod` và `--scale api=4`. Vấn đề là gì? Compose cần quản lý tên container theo cách nào?

**Bài 4 — DNS không đồng nghĩa LB.** Giả sử Docker DNS trả ba A records. Vì sao một HTTP client có thể vẫn gửi hầu hết request tới một replica? Kể ít nhất ba yếu tố ngoài DNS ảnh hưởng phân phối.

**Bài 5 — Nginx dynamic discovery.** Nêu vai trò của `zone`, `resolver 127.0.0.11` và `server api:8000 resolve`. Vì sao phải chạy `nginx -t` và kiểm tra Nginx version?

**Bài 6 — Healthcheck hai tầng.** API container bị `unhealthy` nhưng vẫn chạy. Nginx có tự đọc `State.Health.Status` để bỏ upstream không? Phân biệt active/passive LB checks.

**Bài 7 — Lab ban đầu.** Tạo file ở mục 7, chạy `up -d --scale api=3 --wait`. Ghi lại ba container IDs, network membership và published host port duy nhất.

**Bài 8 — Quan sát phân phối.** Gọi proxy 24–30 lần, ghi các `instance` khác nhau và xem Nginx upstream logs. Vì sao không đòi phân phối chính xác 10/10/10 trong test ngắn?

**Bài 9 — Smoke job.** Chạy `docker compose --profile test run --rm --no-deps smoke`. Vì sao test cần xác minh HTTP status/payload và trả exit code chứ không chỉ in “ready”?

**Bài 10 — Tăng/giảm scale.** Scale lên bốn, giảm xuống hai, rồi khôi phục ba replicas. Quan sát quá trình Nginx cập nhật pool và giải thích vì sao request vừa tới backend bị dừng có thể thất bại.

**Bài 11 — Dừng một replica.** Vì sao `docker compose stop api` khác `docker stop <API_CONTAINER_ID>`? Trong lab mất một replica, lệnh nào cho phép kiểm tra failover mà không dừng cả service?

**Bài 12 — Single point of failure.** Nếu cả ba API replicas healthy nhưng Nginx proxy chết, client ở host có còn truy cập qua `127.0.0.1:8088` được không? Muốn HA, cần xem xét thêm thành phần nào?

**Bài 13 — Session.** Một ứng dụng lưu giỏ hàng trong biến RAM của API container. Điều gì xảy ra khi request tiếp theo được gửi sang replica khác? Đề xuất shared state hoặc chiến lược session đúng.

**Bài 14 — Retry POST.** API A có thể đã commit order nhưng connection bị reset. Tại sao proxy retry sang API B có nguy cơ trùng dữ liệu? Thiết kế idempotency key như thế nào?

**Bài 15 — PostgreSQL.** Vì sao không được scale service `db` dùng chung `pg_data:/var/lib/postgresql/data` thành ba replica? Phân biệt HTTP replica với database replication.

**Bài 16 — Resource budget.** Mỗi API replica có một connection pool 15 kết nối. Nếu scale hai lên bốn replicas, ngân sách kết nối tối đa thay đổi như thế nào? Cần theo dõi gì ở PostgreSQL?

**Bài 17 — Network separation.** Vì sao proxy chỉ cần `edge` và `app_net`, còn API cần `app_net` và `data_net`? Tại sao `internal: true` không thay auth/firewall?

**Bài 18 — Graceful drain.** Khi scale down một API replica đang xử lý request dài, `stop_grace_period` có đủ bảo đảm zero downtime không? Cần application signal handler và traffic draining thế nào?

**Bài 19 — CI parallelism.** Hai jobs có `-p` khác nhau nhưng cùng publish `127.0.0.1:8088` trên một Engine. Vì sao vẫn conflict? Hãy thiết kế test trong network không cần host port.

**Bài 20 — Chẩn đoán.** Sau khi scale lên ba, bạn chỉ thấy một instance trả lời và Nginx đôi lúc 502. Lập chuỗi kiểm tra từ `config`, replica count, `nginx -t`, DNS, Nginx logs, health, network tới upstream retries. Chỉ ra rõ trước khi tăng số lần retry cần biết điều gì.

**Bài 21 — Quyết định kiến trúc.** So sánh yêu cầu của một stack CI chạy trên một laptop với một dịch vụ Internet có SLO cao, multi-host failover và autoscaling. Phần nào Compose + proxy có thể làm, phần nào phải có kiến trúc/nền tảng bổ sung?

**Tiêu chí hoàn thành:** Bạn tạo được nhiều API replicas **không trùng host port**, thiết kế một Nginx gateway có upstream và DNS refresh, quan sát instance ID qua request, thử dừng/khôi phục một replica, biết giới hạn của healthcheck/retry/Compose local và đánh giá tài nguyên/DB/session trước khi scale.

## Kết luận

**Tăng số container bằng Docker Compose không đồng nghĩa đã có hệ thống cân bằng tải.** `--scale` tạo replicas; Docker DNS hỗ trợ khám phá service endpoints; một reverse proxy như Nginx mới là nơi chủ động định tuyến HTTP theo upstream pool và chính sách timeout/retry đã cấu hình. Để hệ thống đáng tin cậy cần quan sát DNS updates, readiness, passive/active health checks, graceful draining và hành vi khi replica biến mất. API nên được thiết kế stateless, tránh published port cố định, không dùng `container_name` khi scale và phải tính tổng tài nguyên/DB connection pools; PostgreSQL có state cần volume, secret, backup và cơ chế HA riêng. Với dev/test và CI, Compose + một điểm vào proxy là mô hình học tập và kiểm thử hiệu quả, nhưng **không tự cung cấp autoscaling, zero-downtime rollout, multi-host failover hoặc HA cho chính proxy**. Hãy dùng bằng chứng từ container IDs, upstream logs, HTTP response, health và metrics để xác định giải pháp có thật sự đáp ứng tải và mức độ sẵn sàng mong muốn.
