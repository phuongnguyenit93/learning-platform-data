# Truyền cấu hình kết nối giữa ứng dụng với cache hoặc message broker

> **Chương:** Ứng dụng nhiều tầng  
> **Module:** DEVOPS_DOCKER_COMPOSE — Khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck; dựng stack phát triển hoặc kiểm thử tích hợp có thể tái tạo, xử lý phụ thuộc, secrets, dữ liệu bền vững và sự cố khi chạy.

Trong ứng dụng nhiều tầng, API thường không hoạt động một mình. Nó có thể đọc/ghi **cache** Redis để giảm truy vấn database và trao đổi sự kiện qua **message broker** RabbitMQ để xử lý bất đồng bộ. Khi chuyển từ chạy tất cả trên laptop sang Docker Compose, một lỗi rất phổ biến là để ứng dụng tiếp tục kết nối tới `localhost:6379` hoặc `localhost:5672`. Trong container API, `localhost` là **chính container API**, không phải Redis, RabbitMQ hay máy host.

Giải pháp không chỉ là thay chuỗi host. Ứng dụng cần một **hợp đồng cấu hình kết nối** bao gồm hostname, cổng nội bộ, protocol, thông tin xác thực, virtual host/database, timeout, retry và phạm vi network. Compose cung cấp DNS theo **tên service** trên network chung; các trường `environment`, `env_file` và nguồn cấu hình/secret cho phép truyền dữ liệu cần thiết vào container. Nhưng Compose **không tự tạo credential, không sửa logic kết nối của ứng dụng và không bảo đảm dependency luôn sẵn sàng sau startup**.

Bài này hướng dẫn thiết kế hợp đồng đó và thực hành với ba container: **Python HTTP app**, **Redis cache**, **RabbitMQ broker**. App có endpoint kiểm tra liveness, readiness và thực hiện một lượt ghi/đọc Redis, gửi/nhận thông điệp RabbitMQ bằng client thật. Các credential trong lab đều **giả, chỉ dùng để học**, không áp dụng nguyên trạng cho production.

## 1. Mục tiêu học tập và chuẩn bị

Sau bài học, bạn có thể:

1. Phân biệt **host/port của service trong network Compose** với host/port publish ra máy phát triển.
2. Truyền `CACHE_HOST`, `CACHE_PORT`, `BROKER_HOST`, `BROKER_PORT`, `BROKER_USER`, `BROKER_PASSWORD` và `BROKER_VHOST` vào ứng dụng bằng Compose.
3. Hiểu quan hệ giữa `.env` dùng cho **nội suy cấu hình Compose**, `environment` dùng cho **môi trường container**, và `env_file`.
4. Kết nối Redis qua client protocol phù hợp và kết nối RabbitMQ qua **AMQP**, không nhầm cổng management UI.
5. Phân biệt container chạy, service healthy, TCP mở, authentication hợp lệ và một thao tác cache/publish/consume thực sự thành công.
6. Thiết kế `depends_on: condition: service_healthy` cho startup nhưng vẫn có timeout/retry khi dependency lỗi lúc runtime.
7. Phân biệt cấu hình không nhạy cảm (host/port) với credential; không biến biến môi trường, file `.env` hay URL kết nối thành “kho bí mật”.
8. Chẩn đoán các lỗi DNS, `localhost`, cổng sai, user/vhost sai, thiếu network, queue permission, volume cũ và kết nối bị đứt.
9. Biết khi nào cache có thể mất dữ liệu và khi nào thông điệp cần durability, ack, retry, idempotency.

**Chuẩn bị:** Docker Engine hoặc Docker Desktop, Docker Compose V2, editor và terminal. Ví dụ sử dụng `python:3.12-slim`, `redis:7-alpine` và `rabbitmq:4-management-alpine`; lần đầu cần tải các image và cài package Python trong bước build:

```bash
docker compose version
docker version
```

Lab chạy trong thư mục riêng với các cổng public chỉ dùng cho API và bind trên loopback host. Nếu máy không tải được package/image từ registry, cần xử lý kết nối registry hoặc dùng mirror nội bộ đã được phê duyệt; đó không phải lỗi service DNS của Compose.

## 2. Bức tranh kiến trúc: ba tầng giao tiếp thế nào?

```text
Trình duyệt / curl trên host
        |
        | http://127.0.0.1:18080
        | host port -> container port 8080
        v
 +-------------------------+
 | app (Python HTTP)       |
 | - CACHE_HOST=cache      |
 | - BROKER_HOST=broker    |
 | - /live, /ready, /demo  |
 +-------------------------+
        |              |
        | Redis TCP    | AMQP TCP
        | cache:6379   | broker:5672
        v              v
 +-------------+    +----------------------+
 | cache       |    | broker               |
 | Redis       |    | RabbitMQ             |
 | in-memory   |    | exchanges / queues   |
 +-------------+    +----------------------+
        ^              ^
        |              |
        +--------------+
       Compose network: backend

Không publish 6379 hoặc 5672 lên host để app nói chuyện nội bộ.
```

**Phân vai:**

| Thành phần | Mục đích | Giao thức/endpoint trong lab | Trạng thái dữ liệu |
|---|---|---|---|
| `app` | Nhận HTTP, đọc cache, gửi/nhận sự kiện | Lắng nghe `0.0.0.0:8080` trong container | Không lưu state quan trọng trong writable layer |
| `cache` | Trả dữ liệu nhanh; chấp nhận tái tạo cache khi mất | Redis protocol tại `cache:6379` | Lab **tắt persistence** để minh họa cache có thể mất |
| `broker` | Nhận/định tuyến message cho consumer | AMQP 0-9-1 tại `broker:5672` | Lab dùng named volume cho trạng thái broker; message thử nghiệm là tạm thời |
| Host | Gọi API demo | `127.0.0.1:18080` | Không kết nối trực tiếp cache/broker |

Trong thực tế, broker có thể có nhiều publisher và consumer, còn cache có eviction, TTL và quy tắc dữ liệu riêng. Chúng phục vụ mục đích khác nhau: **Redis không tự là hàng đợi có xác nhận kiểu RabbitMQ**, và RabbitMQ không được thay thế máy móc cho cache tra cứu.

## 3. Quy tắc quan trọng nhất: dùng tên service, không dùng localhost

### 3.1. DNS service name của Compose

Khi các container cùng tham gia network Compose, chúng thường có thể phân giải tên **service** thành địa chỉ IP hiện hành. Với cấu hình:

```yaml
services:
  app:
    networks: [backend]

  cache:
    networks: [backend]

  broker:
    networks: [backend]

networks:
  backend: {}
```

ứng dụng trong `app` có thể kết nối:

```text
Redis:     cache:6379
RabbitMQ:  broker:5672
```

Tên service tồn tại trong phạm vi network phù hợp; **không** giả định chúng được phân giải từ bất kỳ container tùy ý trên Docker Engine, từ máy host, hoặc qua Internet.

### 3.2. Bốn giá trị dễ bị lẫn

| Giá trị | Ý nghĩa | Dùng để kết nối từ app container? |
|---|---|---|
| `localhost:6379` | Port 6379 **trong chính app container** | **Không**, trừ khi Redis chạy trong cùng network namespace |
| `cache:6379` | Redis service trên shared Compose network | **Có**, trong lab |
| `127.0.0.1:18080` | Cổng HTTP API publish trên **máy host** | **Không** phải địa chỉ Redis/RabbitMQ |
| `broker:5672` | Cổng AMQP trong container RabbitMQ | **Có**, trong lab |
| `broker:15672` | Cổng HTTP Management Plugin của RabbitMQ (nếu bật) | **Không** phải AMQP của client |

Trong Compose, cổng ở `ports: "127.0.0.1:18080:8080"` là **host 18080 → container 8080**. App nói chuyện với cache/broker qua **container port**, không qua host port. Không cần `ports` trên Redis/RabbitMQ khi chỉ có các service cùng network sử dụng chúng.

### 3.3. Tránh phụ thuộc IP của container

IP container có thể đổi khi `docker compose up` recreate service. Ví dụ **không nên** hard-code:

```text
CACHE_HOST=172.19.0.3
BROKER_HOST=172.19.0.4
```

Sử dụng `CACHE_HOST=cache` và `BROKER_HOST=broker`. Client vẫn cần xử lý **kết nối TCP cũ bị đóng** và phân giải lại DNS khi reconnect; DNS theo tên service không có nghĩa kết nối sống mãi.

### 3.4. Network scope quan trọng hơn container_name

Không cần `container_name` để service discovery hoạt động. Nếu `app` chỉ thuộc network `frontend`, còn `cache` chỉ thuộc `backend`, hai bên không tự kết nối được chỉ vì đang ở cùng một Compose project. Hãy để chúng có network chung phù hợp, hoặc thiết kế proxy/gateway được phép truy cập.

Gắn network giúp giới hạn đường kết nối khả dụng nhưng **không thay thế** xác thực, TLS, least privilege hoặc hardening Docker daemon.

## 4. Hợp đồng cấu hình kết nối: app phải nhận những gì?

Không nên viết cứng các địa chỉ/credential trong source code của ứng dụng. Một hợp đồng rõ ràng:

| Biến trong app | Ví dụ dev | Vai trò |
|---|---|---|
| `CACHE_HOST` | `cache` | Hostname service Redis trên network |
| `CACHE_PORT` | `6379` | Port Redis **trong container** |
| `CACHE_DB` (nếu dùng) | `0` | Logical database Redis trong cấu hình hỗ trợ |
| `CACHE_TTL_SECONDS` | `60` | Thời hạn lưu cache cho key nghiệp vụ |
| `BROKER_HOST` | `broker` | Hostname RabbitMQ |
| `BROKER_PORT` | `5672` | Port AMQP 0-9-1 không TLS của lab |
| `BROKER_USER` | `lab` | Identity client RabbitMQ |
| `BROKER_PASSWORD` | Chuỗi **giả** | Credential dùng xác thực AMQP; nhạy cảm trong production |
| `BROKER_VHOST` | `/` | Virtual host RabbitMQ, một không gian logical của queues/exchanges |
| `CONNECT_TIMEOUT_SECONDS` | `3` | Giới hạn thời gian kết nối |

Thực tế còn có TLS, CA bundle, username/password Redis ACL, retry limit, heartbeat, connection pool size và tên exchange/queue. Không nhất thiết mọi service dùng cùng một connection URL; hỗ trợ các trường riêng dễ cấu hình, validate và tránh lỗi encoding hơn trong bài lab.

### 4.1. Cấu hình không nhạy cảm và bí mật khác nhau

Hostname `broker`, port `5672` hay vhost `/` thường là **cấu hình**, có thể đặt trong `environment`. Password/token/private key là **bí mật**; production nên cấp qua secrets manager hoặc phương án secret injection thích hợp, phân quyền và rotation rõ ràng.

Trong lab, chỉ dùng chuỗi giả nhằm minh họa cách truyền dữ liệu. Đừng hiểu rằng việc đặt password trong `.env`, `environment` hoặc URI làm nó được mã hóa.

### 4.2. Khi nào dùng connection URI?

Một client Redis có thể nhận:

```text
redis://cache:6379/0
```

Một client AMQP thường có URI dạng:

```text
amqp://USER:PASSWORD@broker:5672/%2F
```

`%2F` là cách percent-encode cho **vhost `/`** trong URI AMQP. Nếu username/password có ký tự đặc biệt như `@`, `:`, `/`, `%` hoặc `?`, phải URL-encode đúng từng thành phần. Không ghép URI bằng nối chuỗi tùy tiện; **không in URI chứa password vào log**.

App lab sử dụng các trường riêng và thư viện client tạo kết nối, giảm lỗi encode và tránh hiển thị một URI nhạy cảm khi debug. Với TLS, scheme và port có thể khác (ví dụ `amqps` thường dùng 5671, Redis TLS tùy cấu hình), đồng thời phải cấu hình certificate verification thích hợp; không chỉ đổi scheme rồi coi là bảo mật.

## 5. `.env`, `environment`, `env_file` và nội suy của Compose

### 5.1. `.env` không đồng nghĩa container tự có biến

Compose có thể đọc `.env` để **nội suy các biểu thức `${VAR}` trong `compose.yaml`**. Nhưng chỉ vì một biến xuất hiện trong `.env`, không có nghĩa nó sẽ **tự động** đi vào environment của mọi container.

Ví dụ:

```dotenv
BROKER_DEMO_USER=lab
BROKER_DEMO_PASSWORD=lab-training-only-not-a-secret
```

Và:

```yaml
services:
  app:
    image: example/app:demo
    environment:
      BROKER_HOST: broker
      BROKER_PORT: "5672"
      BROKER_USER: "${BROKER_DEMO_USER:?Set BROKER_DEMO_USER}"
      BROKER_PASSWORD: "${BROKER_DEMO_PASSWORD:?Set BROKER_DEMO_PASSWORD}"
```

**Chính `environment`** là nơi khai báo hai biến `BROKER_USER` và `BROKER_PASSWORD` trong container; `.env` cung cấp giá trị cho Compose render chúng. Image `example/app:demo` là hình minh họa, không dùng chạy lab.

Biểu thức `${VAR:?message}` khiến Compose báo lỗi sớm nếu biến bắt buộc thiếu hoặc rỗng; tốt hơn là lặng lẽ tạo kết nối với password rỗng. Trong môi trường thật, hãy thay nguồn password giả bằng cơ chế quản lý secret được phê duyệt.

### 5.2. `env_file` là một đường truyền khác

```yaml
services:
  app:
    image: example/app:demo
    env_file:
      - ./app.dev.env
```

`env_file` đọc các biến trong file vào environment **của service**. Khác với `--env-file` ở CLI, vốn chủ yếu chọn file biến môi trường phục vụ **nội suy cấu hình Compose** trong lần gọi lệnh. Một project có thể dùng cả hai; cần xác định **tầng nào cung cấp giá trị**.

Nếu cùng một key được khai báo bởi `env_file` và `environment` của service, `environment` có quyền ưu tiên theo quy tắc Compose. Ngoài ra còn độ ưu tiên giữa shell environment, env files, giá trị nội suy và image `ENV`; với dự án quan trọng, xác minh bằng một phép kiểm tra an toàn thay vì đoán.

### 5.3. Không lộ password khi chẩn đoán

`docker compose config` thường hiển thị mô hình đã nội suy, có thể chứa credential. `docker inspect` và biến môi trường container cũng có thể bộc lộ giá trị nhạy cảm. Đừng đưa nguyên output vào ticket/CI artifact công khai.

Trong lab nên kiểm tra model bằng:

```bash
docker compose config --quiet
docker compose config --services
```

Khi cần xác minh app nhận đúng host/port, **chỉ in những key không bí mật**:

```bash
docker compose exec -T app python -c "import os; print(os.environ['CACHE_HOST']); print(os.environ['CACHE_PORT']); print(os.environ['BROKER_HOST']); print(os.environ['BROKER_PORT'])"
```

Tuyệt đối không dùng `print(os.environ)` hoặc `env` không lọc khi container có credential thật.

## 6. Cache Redis và broker RabbitMQ khác nhau về ngữ nghĩa

### 6.1. Cache không phải nguồn sự thật

Cache thường lưu dữ liệu có thể dựng lại từ database/service khác. Các chiến lược như **cache-aside** gồm: đọc cache; nếu miss, đọc dữ liệu gốc; ghi cache với TTL; trả kết quả. Khi Redis mất dữ liệu, ứng dụng có thể tăng tải lên nguồn dữ liệu nhưng không nên mất bản ghi nghiệp vụ **chỉ vì cache trống**.

```text
GET dữ liệu K
    |
    v
Hỏi cache Redis
    |
    +-- Hit  --> trả nhanh
    |
    +-- Miss --> đọc database/source of truth
                       |
                       +-- set cache K với TTL
                       +-- trả kết quả
```

Không nên giả định mọi dữ liệu trong Redis đều là cache có thể mất: Redis cũng có các tính năng data structure, stream và persistence. **Trong bài lab**, ta chủ động tắt Redis persistence để nhấn mạnh rằng demo cache **không bền vững**.

### 6.2. Broker nhận message, không chỉ trả dữ liệu theo key

RabbitMQ cung cấp exchange, queue, binding, publisher, consumer và cơ chế xác nhận message. Trong luồng thực tế:

```text
Publisher (app)
    |
    | basic_publish
    v
Exchange / routing key
    |
    v
Queue
    |
    | delivery
    v
Consumer (worker)
    |
    +-- Xử lý thành công --> ack
    +-- Lỗi tạm thời     --> retry/nack/requeue theo policy
    +-- Lỗi cố định      --> dead-letter/quarantine theo policy
```

Không có cam kết exactly-once chỉ vì RabbitMQ đang chạy trong Compose. Consumer cần idempotency, ranh giới transaction, cách ack an toàn, xử lý duplicate, publisher confirms và dead-letter policy khi có yêu cầu độ tin cậy cao.

### 6.3. Cổng và giao thức phải khớp client

| Dịch vụ | Cổng thường gặp | Mục đích |
|---|---|---|
| Redis | `6379/TCP` | Redis protocol (non-TLS mặc định của lab) |
| RabbitMQ | `5672/TCP` | AMQP không TLS trong lab |
| RabbitMQ | `5671/TCP` | AMQP qua TLS **nếu đã cấu hình listener TLS** |
| RabbitMQ Management | `15672/TCP` | HTTP management UI/API khi plugin được bật |

Client Pika dùng `BROKER_PORT=5672`. Cố kết nối AMQP vào `15672` (HTTP UI) sẽ thất bại dù hostname `broker` đã đúng.

## 7. Readiness: đừng nhầm listener, authentication và thao tác nghiệp vụ

### 7.1. Ba tầng kiểm tra

| Tầng | Phép thử | Giới hạn |
|---|---|---|
| Container state | `docker compose ps -a` cho thấy `running` | Tiến trình có thể chưa sẵn sàng nhận kết nối |
| Dependency health | `redis-cli ping`; `rabbitmq-diagnostics -q ping` | Redis trả lời PING và RabbitMQ Erlang node trả lời; **chưa chứng minh** credential/vhost AMQP của app đúng |
| App connectivity | App thật gọi `Redis.ping()`, mở AMQP connection/channel bằng identity app | Phát hiện lỗi hostname, TCP, xác thực, vhost, permission/client |
| Functional smoke test | App `SET/GET` Redis; publish rồi consume message trên queue demo | Chứng minh đường đi dữ liệu cụ thể **tại thời điểm thử** |

Một healthcheck server không thể tự kiểm chứng tất cả workload/application permission. Đặc biệt, `rabbitmq-diagnostics -q ping` thường xác nhận node RabbitMQ đang hoạt động, **không** chứng minh client ở container khác mở được AMQP 5672 bằng user/vhost riêng.

### 7.2. Dùng `depends_on` để giảm race lúc khởi động

```yaml
services:
  app:
    depends_on:
      cache:
        condition: service_healthy
      broker:
        condition: service_healthy
```

Compose chờ hai dependency đạt healthcheck trước khi start app trong đồ thị startup. Nhưng `service_healthy` chỉ có nghĩa **điều kiện mà healthcheck kiểm tra**. Nếu credential app sai hoặc broker đổi trạng thái sau khi app chạy, `depends_on` không tự sửa lỗi hoặc reconnect.

### 7.3. Timeout và retry ở client

Khi RabbitMQ khởi động lại:

- Các connection/socket cũ có thể bị đóng.
- Consumer có thể cần mở channel và subscribe lại.
- Publisher có thể cần retry **có kiểm soát** và xử lý publish chưa biết thành công hay chưa.
- Dùng backoff và jitter trong môi trường nhiều client để tránh “thundering herd”.

Khi Redis không sẵn sàng, client nên có `socket_connect_timeout` và `socket_timeout` phù hợp; ứng dụng phải xác định **fallback** hoặc trạng thái không ready, tránh treo request vô hạn.

**Không** để một vòng lặp retry vô hạn che lỗi password/vhost không hợp lệ. Phân biệt lỗi transient (network, listener boot) với lỗi cấu hình cố định (credential, permission, tên vhost).

## 8. Bài lab: Python app kết nối Redis và RabbitMQ thật

Lab có ba service: `cache`, `broker` và `app`. App lắng nghe HTTP và cung cấp:

| Endpoint | Mục đích | Tác động |
|---|---|---|
| `GET /live` | Xác nhận HTTP process còn trả lời | Không phụ thuộc cache/broker |
| `GET /ready` | Kết nối Redis và mở kết nối/channel RabbitMQ | Read-only/không gửi message thử nghiệm |
| `POST /demo` | Ghi/đọc một key Redis và publish/consume một thông điệp RabbitMQ qua queue tạm | Có tác động demo, không dùng làm healthcheck |

Lần đầu hãy chạy **chỉ project lab**, không chỉnh sửa stack đang phục vụ dữ liệu thật. App sử dụng user RabbitMQ riêng của lab chứ không dùng `guest` mặc định, do `guest` của RabbitMQ thường bị hạn chế kết nối từ localhost của broker.

### 8.1. Cấu trúc thư mục

```text
compose-cache-broker-lab/
  compose.yaml
  .env
  .dockerignore
  Dockerfile
  requirements.txt
  app.py
```

Tạo thư mục rồi đặt đúng sáu file vào đó. Các code block tiếp theo là **nội dung từng file**, không phải một lệnh tự sinh file. Mật khẩu trong `.env` là chuỗi giả có thể công khai trong bài học.

### 8.2. File `.env` — dữ liệu demo, không phải kho bí mật

```dotenv
BROKER_DEMO_USER=lab
BROKER_DEMO_PASSWORD=lab-training-only-not-a-real-secret
```

Giá trị này dùng để tạo user RabbitMQ **trong quá trình khởi tạo broker demo** và được đưa vào app environment thông qua `environment` của Compose. Trong dự án thật, đừng commit `.env` chứa secret; cân nhắc cung cấp `.env.example` chỉ có tên biến và placeholder an toàn.

### 8.3. File `requirements.txt`

```text
redis==5.2.1
pika==1.3.2
```

`redis` là client Python cho Redis; `pika` là client AMQP 0-9-1 cho RabbitMQ. Pin phiên bản trong lab làm kết quả ít thay đổi bất ngờ. Với dự án production, còn cần quy trình cập nhật dependency, kiểm tra tương thích và kiểm toán lỗ hổng. Image/packages phải tải được khi build.

### 8.4. File `Dockerfile` của app

```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt
COPY app.py /app/app.py

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

EXPOSE 8080
CMD ["python", "app.py"]
```

Image app **không chứa host/port/password của Redis hay RabbitMQ**. Những giá trị này được truyền lúc tạo container, vì vậy cùng một image có thể dùng ở các môi trường khác với cấu hình khác nhau.

### 8.5. File `.dockerignore`

```gitignore
.git/
.env
.env.*
secrets/
__pycache__/
*.pyc
.venv/
```

File này giảm rủi ro đưa secret/context không cần thiết vào image nếu Dockerfile sau này thay đổi. Nó **không** mã hóa giá trị đã cấp vào container và không thay thế secret manager.

### 8.6. File `app.py` — client thật, không hard-code endpoint

```python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pika
import redis


CACHE_HOST = os.environ["CACHE_HOST"]
CACHE_PORT = int(os.environ["CACHE_PORT"])
BROKER_HOST = os.environ["BROKER_HOST"]
BROKER_PORT = int(os.environ["BROKER_PORT"])
BROKER_USER = os.environ["BROKER_USER"]
BROKER_PASSWORD = os.environ["BROKER_PASSWORD"]
BROKER_VHOST = os.environ.get("BROKER_VHOST", "/")


def cache_client():
    return redis.Redis(
        host=CACHE_HOST,
        port=CACHE_PORT,
        decode_responses=True,
        socket_connect_timeout=3,
        socket_timeout=3,
    )


def broker_connection():
    credentials = pika.PlainCredentials(BROKER_USER, BROKER_PASSWORD)
    params = pika.ConnectionParameters(
        host=BROKER_HOST,
        port=BROKER_PORT,
        virtual_host=BROKER_VHOST,
        credentials=credentials,
        socket_timeout=3,
        blocked_connection_timeout=3,
        connection_attempts=3,
        retry_delay=1,
        heartbeat=30,
    )
    return pika.BlockingConnection(params)


def check_dependencies():
    # Redis PING: xác minh app kết nối Redis bằng cấu hình hiện tại.
    cache_client().ping()

    # RabbitMQ: xác minh được auth, vhost và mở AMQP channel.
    conn = broker_connection()
    try:
        conn.channel()
    finally:
        if conn.is_open:
            conn.close()


def run_demo():
    cache = cache_client()
    cache.set("lab:cache-probe", "cache-ok", ex=60)
    value = cache.get("lab:cache-probe")
    if value != "cache-ok":
        raise RuntimeError("unexpected cache value")

    conn = broker_connection()
    try:
        channel = conn.channel()
        # Queue ngẫu nhiên, exclusive: xóa khi kết nối này đóng.
        name = channel.queue_declare(
            queue="", exclusive=True, auto_delete=True
        ).method.queue

        channel.basic_publish(
            exchange="",
            routing_key=name,
            body=b"broker-ok",
        )
        method, _, body = channel.basic_get(queue=name, auto_ack=False)
        if method is None:
            raise RuntimeError("no message in demo queue")
        channel.basic_ack(delivery_tag=method.delivery_tag)
        if body != b"broker-ok":
            raise RuntimeError("unexpected broker message")
    finally:
        if conn.is_open:
            conn.close()

    return {"cache": value, "broker": "broker-ok"}


class Handler(BaseHTTPRequestHandler):
    def respond(self, code, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/live":
            self.respond(200, {"status": "alive"})
            return
        if self.path != "/ready":
            self.respond(404, {"error": "not_found"})
            return
        try:
            check_dependencies()
        except Exception as exc:
            # Chỉ log loại lỗi; không in URI hay credential.
            print("readiness_failed:", type(exc).__name__, flush=True)
            self.respond(503, {"status": "dependencies_unavailable"})
        else:
            self.respond(200, {"status": "ready"})

    def do_POST(self):
        if self.path != "/demo":
            self.respond(404, {"error": "not_found"})
            return
        try:
            result = run_demo()
        except Exception as exc:
            print("demo_failed:", type(exc).__name__, flush=True)
            self.respond(503, {"status": "demo_failed"})
        else:
            self.respond(200, result)


if __name__ == "__main__":
    print(
        f"APP_STARTED cache={CACHE_HOST}:{CACHE_PORT} "
        f"broker={BROKER_HOST}:{BROKER_PORT}",
        flush=True,
    )
    ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

**Tại sao app dùng hai phép thử?** `GET /ready` chỉ kiểm tra các kết nối mà không ghi dữ liệu demo; `POST /demo` ghi một key có TTL ở Redis và kiểm tra publish/consume trên một queue RabbitMQ tạm, sau đó ack. Code tránh in password và trả response JSON không chứa credential.

**Giới hạn của mã demo:** Dùng `BlockingConnection` cho mỗi request để dễ hiểu, **không** phải thiết kế connection pool thông lượng cao; `/demo` không có publisher confirms, durable queue, dead-letter, idempotency business hoặc transaction phân tán. Bản production cần connection management, publisher confirms, error handling cụ thể và backpressure.

### 8.7. File `compose.yaml` đầy đủ

```yaml
name: compose-cache-broker-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--save", "", "--appendonly", "no"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 3s
      timeout: 3s
      retries: 15
      start_period: 3s
    networks:
      - backend

  broker:
    image: rabbitmq:4-management-alpine
    environment:
      RABBITMQ_DEFAULT_USER: "${BROKER_DEMO_USER:?Set BROKER_DEMO_USER in .env}"
      RABBITMQ_DEFAULT_PASS: "${BROKER_DEMO_PASSWORD:?Set BROKER_DEMO_PASSWORD in .env}"
    volumes:
      - broker_data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 5s
      timeout: 5s
      retries: 24
      start_period: 15s
    networks:
      - backend

  app:
    build:
      context: .
    environment:
      CACHE_HOST: cache
      CACHE_PORT: "6379"
      BROKER_HOST: broker
      BROKER_PORT: "5672"
      BROKER_USER: "${BROKER_DEMO_USER:?Set BROKER_DEMO_USER in .env}"
      BROKER_PASSWORD: "${BROKER_DEMO_PASSWORD:?Set BROKER_DEMO_PASSWORD in .env}"
      BROKER_VHOST: "/"
    depends_on:
      cache:
        condition: service_healthy
      broker:
        condition: service_healthy
    ports:
      - "127.0.0.1:18080:8080"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/live', timeout=2).read()"
      interval: 10s
      timeout: 4s
      retries: 3
      start_period: 5s
    networks:
      - backend
    restart: "no"

networks:
  backend: {}

volumes:
  broker_data: {}
```

**Đọc sơ đồ Compose:**

- `app`, `cache` và `broker` cùng trên network `backend`, nên app kết nối theo hostname service.
- Không có `ports` ở Redis/RabbitMQ: app vẫn nói chuyện được qua network nội bộ; máy host không cần cổng 6379/5672.
- Chỉ app publish HTTP `18080` trên loopback host. Nếu cổng này đã bận, thay số **18080** bằng cổng rảnh và sửa URL `curl` tương ứng.
- `cache` tắt RDB snapshot và AOF trong lab. Dữ liệu Redis của bài học **không nhằm tồn tại** qua recreate/restart.
- `broker_data` là **named volume** để minh họa dữ liệu broker khác với cache. Nhưng code demo dùng **queue tạm/exclusive**, nên không kiểm chứng durability của message chỉ bằng việc thấy volume tồn tại.
- Hai dependency có healthcheck để hỗ trợ startup; healthcheck app chỉ kiểm tra `/live` cho tiến trình HTTP. Kiểm tra `/ready` mới phản ánh kết nối cache/broker tại thời điểm gọi.
- `RABBITMQ_DEFAULT_USER` và `RABBITMQ_DEFAULT_PASS` là cơ chế tạo user ban đầu của image trong môi trường demo; với dữ liệu RabbitMQ đã tồn tại trên volume, thay biến môi trường **không nên được coi là thao tác đổi mật khẩu user hiện có**.

### 8.8. Kiểm tra cấu hình rồi khởi động

Từ thư mục chứa sáu file:

```bash
docker compose config --quiet
docker compose config --services
docker compose up -d --build
docker compose ps -a
```

Kỳ vọng có ba service `app`, `cache`, `broker`. RabbitMQ có thể khởi động chậm hơn Redis do cần mở Erlang node/plugins và kiểm tra listener. Compose chờ `cache` và `broker` healthy theo rule trước khi start app, nhưng `rabbitmq-diagnostics ping` không kiểm tra trực tiếp user/vhost AMQP; app vẫn cần thử kết nối.

Quan sát logs, tránh công khai credential:

```bash
docker compose logs --no-color --tail=60 cache broker app
```

Kỳ vọng app ghi tên các host và port **không nhạy cảm**:

```text
APP_STARTED cache=cache:6379 broker=broker:5672
```

Không coi log này là bằng chứng hai dependency đã được xác thực thành công: nó chỉ xác nhận app đã nhận các giá trị host/port.

### 8.9. Xác minh HTTP liveness và readiness

Từ Bash, WSL, macOS hoặc terminal có `curl`:

```bash
curl -fsS http://127.0.0.1:18080/live
curl -fsS http://127.0.0.1:18080/ready
```

Kỳ vọng:

```json
{"status":"alive"}
```

và khi hai dependency dùng được với credential app:

```json
{"status":"ready"}
```

Trên PowerShell, có thể dùng:

```powershell
Invoke-RestMethod -Method Get -Uri "http://127.0.0.1:18080/live"
Invoke-RestMethod -Method Get -Uri "http://127.0.0.1:18080/ready"
```

Nếu `/live` trả 200 nhưng `/ready` trả 503, điều đó có nghĩa HTTP process còn chạy nhưng **ít nhất một kết nối dependency không thành công** tại thời điểm thử. Không ép restart app ngay; kiểm tra Redis/RabbitMQ logs và cấu hình liên quan.

### 8.10. Thực hiện thao tác nghiệp vụ giả qua cả hai tầng

```bash
curl -fsS -X POST http://127.0.0.1:18080/demo
```

Trên PowerShell:

```powershell
Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:18080/demo"
```

Khi thành công, JSON tương đương:

```json
{"cache":"cache-ok","broker":"broker-ok"}
```

Lệnh này chứng minh:

1. Python app phân giải và kết nối `cache:6379`.
2. App ghi key `lab:cache-probe` có TTL 60 giây rồi đọc lại.
3. App xác thực tới RabbitMQ `broker:5672` với `BROKER_USER`, `BROKER_PASSWORD`, `BROKER_VHOST`.
4. App tạo một queue tạm, publish message, lấy message bằng `basic_get`, gọi `basic_ack` và đóng connection.

Không xem kết quả trên là một bài kiểm thử về message durability, exactly-once hoặc khả năng xử lý hàng triệu request. Nó chỉ xác minh **đường cấu hình/kết nối và thao tác giao thức đơn giản**.

### 8.11. Kiểm chứng ngay từ container dependency

Từ thư mục lab:

```bash
docker compose exec -T cache redis-cli ping
docker compose exec -T broker rabbitmq-diagnostics -q ping
```

Kỳ vọng Redis in `PONG` và lệnh diagnostics RabbitMQ trả thành công. Đây là hai phép thử ở **bên trong chính container dependency**; chúng không thay thế `GET /ready`, bởi vì app có thể vẫn sai user/vhost hoặc không truy cập được do network.

Muốn xem tên host/port mà app thực nhận, chỉ lấy biến không nhạy cảm:

```bash
docker compose exec -T app python -c "import os; print('cache='+os.environ['CACHE_HOST']+':'+os.environ['CACHE_PORT']); print('broker='+os.environ['BROKER_HOST']+':'+os.environ['BROKER_PORT'])"
```

Nếu cần kiểm chứng service DNS từ container app, có thể dùng Python chuẩn:

```bash
docker compose exec -T app python -c "import socket; print(socket.getaddrinfo('cache',6379)[0][4]); print(socket.getaddrinfo('broker',5672)[0][4])"
```

IP in ra chỉ có giá trị quan sát nhất thời. **Không copy IP** vào `compose.yaml` hoặc connection string.

## 9. Thử lỗi chủ đích: service đang chạy nhưng dependency biến mất

Thí nghiệm giúp thấy sự khác biệt giữa liveness, readiness và tính liên tục của kết nối. Đừng chạy những lệnh stop này trên project đang phục vụ người dùng thật.

### 9.1. Dừng Redis cache

```bash
docker compose stop cache
docker compose ps -a
curl -i http://127.0.0.1:18080/live
curl -i http://127.0.0.1:18080/ready
```

Kỳ vọng:

- `/live` vẫn trả HTTP 200 vì app process còn chạy.
- `/ready` trả HTTP 503 vì app không gọi được Redis `cache:6379`.
- `/demo` cũng có thể trả 503 vì thao tác cache không hoàn tất.

Trong Windows PowerShell, có thể dùng `Invoke-WebRequest` và quan sát HTTP status; các phiên bản PowerShell có thể ném exception khi nhận 503. Đó là **kết quả thất bại có chủ đích**, không phải lỗi của ví dụ.

### 9.2. Khởi động Redis trở lại

```bash
docker compose start cache
docker compose ps -a cache
curl -i http://127.0.0.1:18080/ready
```

Chỉ thử lại `/ready` sau khi Redis đã nhận kết nối. Kỳ vọng app phục hồi mà **không cần tạo lại app container** vì mỗi request mở client Redis và AMQP mới. Một ứng dụng dùng connection pool lâu dài phải có cơ chế tái kết nối/phát hiện connection chết phù hợp.

Giá trị cache thử nghiệm có thể mất sau Redis restart vì lab đã **tắt persistence**. Khi chạy lại `POST /demo`, app sẽ ghi lại key. Không biến dữ liệu cache thành nguồn dữ liệu duy nhất cho nghiệp vụ quan trọng.

### 9.3. Dừng RabbitMQ

```bash
docker compose stop broker
curl -i http://127.0.0.1:18080/live
curl -i http://127.0.0.1:18080/ready
```

Lúc này `/live` vẫn có thể trả 200, nhưng `/ready` trả 503 vì AMQP connection không mở được. Một request có thể mất thêm thời gian do client có retry ngắn theo `connection_attempts=3`. Đây là lý do cần timeout, giới hạn retry và HTTP request budget hợp lý.

Khôi phục:

```bash
docker compose start broker
docker compose ps -a broker
curl -i http://127.0.0.1:18080/ready
```

Đừng thử kết nối trước khi RabbitMQ thực sự ready, và nhớ diagnostics `ping` không kiểm tra trực tiếp credential/vhost app. Nếu readiness vẫn lỗi, đọc log app/broker để chẩn đoán.

### 9.4. Vì sao không cần tự restart app mỗi khi DB/cache/broker đổi trạng thái?

`depends_on.condition: service_healthy` chủ yếu điều phối **thứ tự khởi động ban đầu**. Nó không duy trì “hợp đồng sống mãi” giữa app và các dependency. Nếu Redis mất kết nối lúc runtime, ứng dụng phải trả lỗi/fallback phù hợp và thử kết nối lại. Nếu RabbitMQ restart, publisher và consumer phải tạo lại connection/channel và xử lý trạng thái message chưa được xác nhận.

Compose restart policy của app cũng **không tự kích hoạt chỉ vì healthcheck của Redis hay RabbitMQ bị unhealthy**. Reconnect và xử lý lỗi ở tầng ứng dụng vẫn là yêu cầu cốt lõi.

## 10. Dữ liệu, message delivery và độ bền khác nhau

### 10.1. Cache: TTL và khả năng dựng lại

Redis `SET` trong lab có `ex=60`. Sau 60 giây, key có thể hết hạn dù Redis vẫn chạy. Kết quả đó là bình thường đối với cache. Với cache production:

- Thiết kế TTL, invalidation và eviction policy theo nghiệp vụ.
- Xác định “cache miss” khác “cache unavailable”.
- Tránh cache stampede khi nhiều request cùng miss.
- Đánh giá persistence Redis nếu Redis cũng lưu dữ liệu **không thể tái tạo**, nhưng khi đó vai trò không còn là cache thuần.
- Đặt giới hạn memory và giám sát hit/miss, latency, connection errors.

`--save "" --appendonly no` trong lab chỉ để biểu diễn **Redis không lưu snapshot/AOF**; không nên copy tùy chọn này vào Redis đang giữ dữ liệu quan trọng.

### 10.2. Broker: queue và message durability là hợp đồng riêng

Lab mount `broker_data:/var/lib/rabbitmq`, nhưng queue trong `/demo` là **exclusive, tự xóa theo vòng đời connection**, không phải hàng đợi durable. Dùng named volume **không tự biến message transient thành persistent**.

Để xây dựng luồng có độ tin cậy cao cần hiểu kết hợp:

| Cơ chế | Câu hỏi giải quyết | Ghi chú |
|---|---|---|
| Durable queue/quorum queue theo loại phù hợp | Queue definition có tồn tại qua broker restart? | Cần chọn loại queue/độ bền theo RabbitMQ và version |
| Persistent message | Message có được lưu bền theo chính sách broker? | Phối hợp với queue phù hợp; không tự là bảo đảm tuyệt đối |
| Publisher confirms | Broker có xác nhận nhận/trách nhiệm với publish? | Giảm khả năng “publish thành công giả” |
| Consumer manual ack | Message đã được consumer xử lý xong chưa? | Ack **sau** xử lý an toàn; tránh mất/nhân đôi |
| Retry/dead-letter | Message lỗi được xử lý thế nào? | Có giới hạn, delay và quan sát rõ |
| Idempotency | Nếu message giao lại, có ghi trùng nghiệp vụ không? | Bắt buộc xem xét với at-least-once delivery |
| Backup/cluster topology | Broker/host/volume lỗi thì phục hồi ra sao? | Volume cục bộ không thay thế HA hay backup |

Một ví dụ RabbitMQ publisher/consumer thực tế cần chọn exchange, queue, routing key, permission, version và consumer concurrency. Đừng dùng một request `GET /ready` để publish thử vào **queue production** và tạo dữ liệu nghiệp vụ rác.

### 10.3. Không dùng `docker compose down -v` để “reset credential”

Trong lab:

```bash
docker compose down
```

theo mặc định giữ named volume `broker_data`. Nếu đổi `BROKER_DEMO_PASSWORD` trong `.env` rồi `up` trên cùng volume, **không được mặc định cho rằng user RabbitMQ trong data store đã đổi password**. Với môi trường thật, dùng quy trình thay credential của RabbitMQ/identity provider, phân phối secret mới cho client, kiểm tra và revoke credential cũ.

Lệnh:

```bash
# CẢNH BÁO: có thể xóa named volume broker của project.
docker compose down --volumes
```

chỉ được cân nhắc khi **chủ động xóa sạch một môi trường lab cô lập** và đã xác minh không có dữ liệu cần giữ. Nó không phải chiến lược rotate secret trong production.

## 11. Thiết kế thông tin xác thực an toàn hơn cho production

### 11.1. Giá trị nào nên đặt ở đâu?

| Loại dữ liệu | Kênh phù hợp thường gặp | Tránh |
|---|---|---|
| Service hostname, internal port, vhost name | `environment`/config file có kiểm soát | Hard-code IP/container ID |
| TTL, retry limit, timeout | `environment`/config có validate | Giá trị vô hạn/không giới hạn |
| Redis ACL user, RabbitMQ username | Config có phân quyền; một số nơi coi username là thông tin nhạy cảm | Chia sẻ không cần thiết |
| Password/token/private key | Secret manager, runtime secret mount, identity phù hợp | Commit Git, Dockerfile ARG/ENV, log |
| CA certificate/trust bundle | File/config/secret theo độ nhạy và trust policy | Vô hiệu hóa TLS verification để “chạy được” |

Trong Docker Compose local, `secrets` thường được cấp thành file dưới `/run/secrets/...`. **App phải được viết để đọc file đó** (hoặc sử dụng biến dạng `*_FILE` khi client/image thật sự hỗ trợ).

### 11.2. Minh họa cách cấp password qua file cho app

Ví dụ chuyển sang chế độ cấp secret qua file:

```yaml
services:
  app:
    build: .
    environment:
      BROKER_HOST: broker
      BROKER_PORT: "5672"
      BROKER_USER: lab
      BROKER_VHOST: "/"
      BROKER_PASSWORD_FILE: /run/secrets/broker_password
    secrets:
      - broker_password

secrets:
  broker_password:
    file: ./secrets/broker_password.txt
```

Trong app Python, có thể đọc:

```python
from pathlib import Path
import os

password_path = os.environ["BROKER_PASSWORD_FILE"]
broker_password = Path(password_path).read_text(encoding="utf-8").rstrip("\r\n")
```

Đây là **minh họa thay thế** cho đường cấp biến môi trường plaintext trong lab; không ghép nguyên fragment này vào lab rồi bỏ cấu hình identity của RabbitMQ. Broker cũng phải có cùng credential hợp lệ được cấp/quản lý thông qua phương thức **thực sự hỗ trợ của image và hệ thống secrets**. Không khẳng định mọi official image tự hiểu `*_FILE`.

Compose local secrets giúp kiểm soát **service nào được mount file**; nó **không mặc nhiên cung cấp mã hóa at rest, rotation, IAM và audit tập trung** như secret manager được quản trị. File nguồn trên host/CI vẫn cần bảo vệ.

### 11.3. Không dùng default guest account để kết nối cross-container

RabbitMQ có tài khoản `guest` mặc định trong nhiều cấu hình phát triển, thường bị hạn chế kết nối từ localhost broker. App nằm ở **container khác**, nên đừng cấu hình `guest/guest` rồi coi đó là cách production. Lab tạo `lab` chỉ để tránh nhầm với hạn chế này; production cần role, vhost, quyền configure/write/read tối thiểu và cơ chế rotation.

### 11.4. TLS là phần của connection contract

Với broker/cache nằm qua trust boundary, cần TLS:

- Xác thực **hostname/server certificate** bằng CA phù hợp.
- Cấu hình client dùng TLS context đúng thư viện (Pika hoặc redis-py).
- Không log connection URL chứa password; không bỏ verify certificate.
- Phân biệt `amqp`/`amqps` và `redis`/`rediss` với port/listener thực sự bật.
- Tính đến cert rotation và reconnect; một client giữ connection cũ không tự chuyển sang cert mới.

Compose network riêng giúp hạn chế bề mặt kết nối, nhưng không bảo đảm dữ liệu được mã hóa trên đường truyền hoặc chống được một service đã bị chiếm quyền.

## 12. Kiểm tra chính xác các lớp cấu hình khi gặp sự cố

### 12.1. Chuỗi kiểm tra khuyến nghị

```text
App không kết nối cache/broker được?
   |
   +-- (1) Biến trong app đúng chưa?
   |      CACHE_HOST=cache / BROKER_HOST=broker
   |      port 6379 / 5672, user, vhost, TLS?
   |
   +-- (2) Service được tạo và running chưa?
   |      docker compose ps -a
   |
   +-- (3) App và dependency có shared network không?
   |      docker inspect Mounts/Networks (chọn trường cần thiết)
   |
   +-- (4) DNS từ app container phân giải được không?
   |      socket.getaddrinfo("cache", 6379)
   |
   +-- (5) Dependency listener/health có hoạt động?
   |      redis-cli ping / rabbitmq-diagnostics ping
   |
   +-- (6) Client của app xác thực được không?
   |      Redis.ping / Pika BlockingConnection + channel
   |
   +-- (7) Functional command có quyền và chạy thành công?
          Redis SET/GET, RabbitMQ queue/publish/consume
```

### 12.2. Bảng triệu chứng và nguyên nhân

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `Name or service not known` cho `cache` | Sai hostname service, app không ở cùng network, sai Compose project | Kiểm tra `services`/`networks` và DNS từ app container |
| `Connection refused` tới `localhost:6379` | `localhost` trỏ về app container | Dùng `CACHE_HOST=cache` trong network chung |
| Kết nối RabbitMQ cổng 15672 không được | Nhầm HTTP management với AMQP | Dùng `broker:5672` cho Pika client trong lab |
| Từ host không ping được `cache` bằng tên | Compose DNS scoped cho container network | Test từ app container hoặc publish đúng port khi thật sự cần |
| `cache` healthy nhưng app báo lỗi | Sai endpoint/port, ACL/TLS hoặc network từ app | Kiểm tra app config, Redis client và network; health server không đủ |
| `broker` healthy nhưng `/ready` 503 | User/vhost/permission sai hoặc listener AMQP chưa sẵn sàng | Xem app/broker logs đã redact, kiểm tra auth/vhost/listener |
| RabbitMQ báo `ACCESS_REFUSED` | Credential/vhost/permission không hợp lệ; user `guest` bị hạn chế từ xa | Provision user riêng, vhost và permission đúng |
| Thay password trong `.env` rồi không kết nối được | Credential RabbitMQ trên volume cũ không được đổi theo biến bootstrap | Thực hiện rotation user/password bằng cơ chế broker |
| `docker compose config` trông đúng nhưng app không có env | Biến chỉ nằm trong `.env`, chưa được đưa qua `environment`/`env_file` | Kiểm tra env contract và code đọc biến |
| App bị treo khi dependency tắt | Client thiếu connect/read timeout hoặc retry vô hạn | Đặt timeout và retry có giới hạn |
| App start thành công rồi lỗi sau restart broker | Connection/channel cũ bị đóng | Reconnect, recreate channel/consumer, xử lý publish/ack không chắc chắn |
| Redis key biến mất sau restart | Lab tắt persistence hoặc key hết TTL | Phân biệt cache miss với sự cố dữ liệu gốc |
| Broker có volume nhưng message test mất | Queue exclusive/transient, delivery mode không durable | Thiết kế durability theo queue/message và broker policy |
| CI job này đọc dữ liệu job khác | Cùng project name, external volume/network/backend | Tách project/volume/credential theo môi trường |
| Host port 18080 đang bận | Process khác dùng cổng | Đổi host port, giữ container port 8080 |
| Container app đang `running` nhưng HTTP chưa usable | App chưa mở listener hoặc thiếu readiness | Kiểm tra `/live`, `/ready`, logs và thời điểm startup |
| `BROKER_PASSWORD` rò rỉ trong log | In env/URI hoặc bật verbose debug | Redact, rotate credential thật và sửa logging |

### 12.3. Lệnh quan sát không in password

```bash
docker compose version
docker compose config --quiet
docker compose ps -a
docker compose logs --no-color --tail=80 app cache broker
docker compose ps -q app
```

Để kiểm tra network của container app, thay `CONTAINER_ID` bằng ID vừa lấy:

```bash
docker inspect --format '{{json .NetworkSettings.Networks}}' CONTAINER_ID
```

Chọn đúng trường thay vì dump toàn bộ environment hoặc `docker inspect`, vì thông tin cấu hình có thể chứa bí mật. Nếu cần test port từ app container mà không có netcat, có thể dùng Python:

```bash
docker compose exec -T app python -c "import socket; s=socket.create_connection(('cache',6379),3); print('cache TCP reachable'); s.close()"
docker compose exec -T app python -c "import socket; s=socket.create_connection(('broker',5672),3); print('broker TCP reachable'); s.close()"
```

**Một phép thử TCP thành công không chứng minh** Redis ACL, RabbitMQ AMQP authentication, virtual host hoặc publish permission đúng. Hãy gọi `/ready` và `/demo` để kiểm tra ở mức protocol/ứng dụng.

## 13. Quy trình phát triển, kiểm thử tích hợp và release

### 13.1. Local development

```text
1. Chuẩn bị Compose file + .env với giá trị DEMO
2. docker compose config --quiet
3. docker compose up -d --build
4. docker compose ps -a
5. GET /live; GET /ready; POST /demo
6. Sửa app -> build lại image/app khi cần
7. Xem logs và HTTP status không in password
8. docker compose down (giữ volume nếu cần)
```

Không ép cache/broker publish port ra host chỉ để ứng dụng container truy cập. Nếu cần debug bằng GUI host, publish localhost có kiểm soát và xem xét xác thực/CSRF/TLS phù hợp; tắt khi không sử dụng.

### 13.2. CI/integration test

CI cần stack tái tạo được và mỗi job có dữ liệu/tên project riêng. Một quy trình:

1. Checkout đúng commit, build/pull image app và dùng phiên bản image dependency đã kiểm chứng.
2. Cấp credential giả/test hoặc secret từ CI theo policy; không dùng user/password production.
3. Start stack với `docker compose up -d --build` và đợi readiness.
4. Test `GET /ready` và các thao tác end-to-end (publish/consume, cache hit/miss) với exit code kiểm thử rõ ràng.
5. Mô phỏng dependency restart ở môi trường test riêng để xác minh reconnect và duplicate handling.
6. Thu logs/artifacts đã redact; cleanup container, network và **volume thử nghiệm** theo chính sách.

Không coi `docker compose up -d` thành công là test kết nối thành công. Lệnh đó có thể chỉ xác nhận việc tạo/start container, chưa chứng minh app đã thực hiện Redis/RabbitMQ operations.

### 13.3. Production

Production cần xem xét những điều lab không giải quyết:

- Redis: ACL/TLS nếu cần, eviction/memory, persistence theo nhu cầu, HA hoặc managed cache, giám sát cache miss và latency.
- RabbitMQ: users/vhosts/permissions tối thiểu, TLS, durable queues phù hợp, publisher confirms, consumer ack, retry/dead-letter, monitoring, HA/topology.
- App: pooling/reconnect, error budget, idempotency, circuit breaker, liveness/readiness riêng, graceful shutdown và giới hạn tài nguyên.
- Secrets: secret manager hoặc cơ chế runtime mount phù hợp, rotation, revoke và audit.
- Release: image version/digest, backup/restore (với state cần giữ), rollback, cảnh báo và kiểm thử tương thích.

Compose phù hợp cho nhiều môi trường dev/test và một số triển khai nhỏ, nhưng **không tự cung cấp** distributed broker failover, high availability hay điều phối bảo mật/độ bền của hệ thống phân tán.

## 14. Những tình huống nâng cao hay làm sai cấu hình

### 14.1. Dùng Redis làm cache và RabbitMQ làm bus, nhưng tái dùng cùng URL

Redis và RabbitMQ không cùng giao thức. Redis client cần endpoint Redis, còn Pika cần AMQP connection. Cùng là TCP không có nghĩa có thể hoán đổi `redis://` và `amqp://`. Tách biến và thư viện client theo protocol.

### 14.2. App chỉ có một biến `BROKER_URL` nhưng vhost là `/`

Trong URI AMQP, dấu `/` của vhost phải được biểu diễn đúng (ví dụ `%2F` ở URI). Nếu tự nối chuỗi với mật khẩu có ký tự đặc biệt, parser có thể hiểu nhầm host hoặc path. Dùng builder/encoder chuẩn hoặc các trường host/port/user/password/vhost riêng như lab.

### 14.3. App chạy trên host, cache/broker chạy trong Compose

Khi **app thực sự chạy trên máy host**, hostname `cache` hoặc `broker` của Compose có thể không được host DNS phân giải. Khi đó cần lựa chọn kết nối khác: publish port có giới hạn, SSH tunnel, dev proxy hoặc chuyển app vào cùng Compose network. Nếu publish:

```yaml
services:
  cache:
    image: redis:7-alpine
    ports:
      - "127.0.0.1:16379:6379"
```

đây chỉ là ví dụ mô tả **host 16379 → Redis container 6379**. Nó không tự cung cấp Redis authentication/TLS và không nên áp dụng máy móc trong môi trường có dữ liệu thật. Khi app trở lại chạy **trong** Compose, vẫn dùng `cache:6379`, không dùng `localhost:16379`.

### 14.4. App lẫn cấu hình khi có nhiều Compose project

Trong cùng project, DNS name `cache` có ý nghĩa trên network project. Nếu chạy hai project tách biệt, mỗi project có thể có Redis riêng với cùng service name. Không giả định `cache` luôn trỏ tới cache bạn vừa định dùng khi container tham gia nhiều network hoặc network external chia sẻ. Cần thiết kế rõ network aliases, project name và ownership.

### 14.5. Vừa khởi động DB/cache/broker là bật retry vô hạn

Retry vô hạn có thể khiến startup/job treo mà không báo lỗi cấu hình cố định. Dùng healthcheck cho readiness ban đầu, timeout và backoff có giới hạn ở client, sau đó báo lỗi/không ready có thể quan sát. Chỉ retry thao tác **có thể thực thi lặp an toàn**; không gửi lại message/payment khi không biết lần trước đã được broker/xử lý thành công mà không có idempotency strategy.

### 14.6. Dùng connection check trong healthcheck quá nặng

Healthcheck chạy rất thường xuyên; nếu mỗi lần đều tạo queue/message hoặc ghi vào database, nó có thể gây tải và side effect không mong muốn. Lab đặt `/live` trong Docker healthcheck, `/ready` để thử kết nối bằng request chủ động, `/demo` để thực thi thao tác có tác động. Trong production, thiết kế probes theo mục đích và ngưỡng tải thật.

## 15. Checklist trước khi bàn giao một stack nhiều tầng

- [ ] App, cache, broker có **shared Compose network** đúng phạm vi; không dựa vào container IP cố định.
- [ ] Trong container app, `localhost` không bị dùng nhầm làm hostname cache/broker ở container khác.
- [ ] Tôi dùng **internal service port** `6379`/`5672` thay vì cổng publish host hoặc RabbitMQ UI `15672`.
- [ ] Tôi đã phân biệt hostname/service DNS, hostname host và daemon/container network scope.
- [ ] Những biến host/port/vhost/timeout/TTL được cấu hình rõ ràng và validate ở startup.
- [ ] Tôi biết `.env` phục vụ nội suy, còn `environment`/`env_file` quyết định env container.
- [ ] Password/token thật không được commit vào Compose YAML/Dockerfile/`.env` public hoặc in trong log.
- [ ] App và broker được cấp credential/role/vhost/permission tương thích, có phương án rotation.
- [ ] Redis client có timeout và xử lý cache miss/cache unavailable hợp lý.
- [ ] RabbitMQ client có timeout/reconnect, xử lý channel reconnect, publish confirms/ack/idempotency theo yêu cầu nghiệp vụ.
- [ ] Dependency có healthcheck phù hợp, app dùng `depends_on.condition: service_healthy` khi cần.
- [ ] Tôi hiểu Docker health status không chứng minh quyền AMQP app; test protocol/app readiness riêng.
- [ ] Tôi phân biệt `GET /live`, `GET /ready` và một functional smoke test có side effect.
- [ ] Tôi không biến healthcheck thành job gửi message hoặc ghi dữ liệu liên tục.
- [ ] Tôi biết Redis demo không persistence còn RabbitMQ có volume nhưng queue demo không durable.
- [ ] Tôi không xóa volume broker để thay mật khẩu; dùng quy trình rotation hợp lệ.
- [ ] Các service stateful có backup/restore/HA phù hợp; named volume không thay thế chúng.
- [ ] CI chạy với project name, secrets và dữ liệu test được cô lập; logs đã redact.
- [ ] Tôi đã thử dependency stop/start và quan sát app thay đổi readiness mà không phải restart vô hạn.
- [ ] Tôi có runbook kiểm tra logs, DNS, TCP, authentication, vhost, permission và functional command đúng thứ tự.

**Câu hỏi tự kiểm tra**

1. Tại sao `CACHE_HOST=localhost` sai khi Redis chạy trong container `cache` còn app ở container khác?
2. Trong Compose, `ports: "127.0.0.1:18080:8080"` nghĩa là cổng nào của host và cổng nào của container?
3. Từ app container, nên kết nối RabbitMQ ở `broker:5672` hay `broker:15672`? Vì sao?
4. Khi app và Redis cùng Compose project nhưng ở hai network không giao nhau, tên `cache` có tự dùng được không?
5. Vì sao đặt `BROKER_DEMO_PASSWORD` trong `.env` không tự tạo biến `BROKER_PASSWORD` trong container app?
6. `env_file` của service khác `--env-file` của CLI thế nào?
7. `rabbitmq-diagnostics -q ping` thành công có chứng minh Pika kết nối được bằng đúng user/vhost không?
8. Vì sao `depends_on.condition: service_healthy` không thay thế reconnect của app sau khi broker restart?
9. Vì sao `GET /live` có thể trả 200 trong khi `GET /ready` trả 503?
10. Vì sao message trong queue `exclusive` của lab có thể biến mất dù RabbitMQ dùng named volume?
11. Nếu đổi password trong `.env` nhưng giữ RabbitMQ volume cũ, bước nào cần thực hiện ngoài `up`?
12. Nếu chạy app trên máy host thay vì trong container, hostname `cache` có còn là địa chỉ đáng tin cậy không?
13. Vì sao URL chứa vhost `/` và password ký tự đặc biệt dễ gặp lỗi nếu nối chuỗi thủ công?
14. Vì sao nên hạn chế publish Redis/RabbitMQ port lên host nếu các service chỉ cần giao tiếp nội bộ?
15. Những tầng nào phải kiểm tra để phân biệt lỗi DNS, TCP, authentication và message permission?

## Tài liệu tham khảo chính thức

- [Docker Compose — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [Compose Specification — Services: environment](https://docs.docker.com/reference/compose-file/services/#environment)
- [Compose Specification — Services: env_file](https://docs.docker.com/reference/compose-file/services/#env_file)
- [Docker Compose — Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker Compose — Set environment variables](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/)
- [Compose Specification — Services: depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on)
- [Docker Compose — Control startup/shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Compose — Use secrets](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Compose CLI — up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Redis — Connect to Redis](https://redis.io/docs/latest/develop/clients/redis-py/connect/)
- [Redis — EXPIRE and key expiration](https://redis.io/docs/latest/commands/expire/)
- [RabbitMQ — Networking, listeners and ports](https://www.rabbitmq.com/docs/networking)
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control)
- [RabbitMQ — Virtual Hosts](https://www.rabbitmq.com/docs/vhosts)
- [RabbitMQ — URI Specification](https://www.rabbitmq.com/docs/uri-spec)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [Pika — BlockingConnection examples](https://pika.readthedocs.io/en/stable/examples.html)

**Ghi nhớ:** Ứng dụng trong Compose nên dùng **tên service và cổng nội bộ**, ví dụ `cache:6379` và `broker:5672`, chứ không dùng `localhost` để tìm container khác. **`environment`/`env_file` mang cấu hình vào app**, còn `.env` thường phục vụ nội suy Compose; credential thật cần kênh secret được bảo vệ. **Healthcheck + `depends_on` hỗ trợ startup, không thay thế xác thực, kiểm tra nghiệp vụ hay reconnect lúc runtime.** Cache, broker và app có ngữ nghĩa dữ liệu/độ bền khác nhau; xác minh từng tầng bằng DNS, TCP, client protocol, readiness và một bài smoke test có kiểm soát.
