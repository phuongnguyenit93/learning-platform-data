# Thử lại yêu cầu đọc và đánh giá rủi ro lặp yêu cầu ghi

## 1. Mục tiêu và tình huống thực tế

Khi một upstream trả lỗi hoặc mất kết nối, Nginx có thể chuyển request sang upstream server khác. Cơ chế này tăng khả năng phục vụ, nhưng việc gửi lại request không phải lúc nào cũng an toàn. Một request đọc như GET thường có thể được thử lại mà không tạo thêm thay đổi dữ liệu. Một request ghi như POST có thể đã được backend xử lý trước khi kết nối lỗi hoặc response bị mất. Nếu Nginx gửi lại request đó, backend thứ hai có thể thực hiện cùng một thao tác lần nữa.

Lab này dựng một Nginx reverse proxy với hai backend và Redis dùng chung để lưu trạng thái. Backend A được cấu hình cố ý trả HTTP 503 sau khi đã ghi một đơn hàng vào Redis. Backend B nhận request nếu Nginx thử lại. Người học quan sát bốn trường hợp:

1. GET đọc dữ liệu: backend A trả 503 trước khi có side effect, Nginx thử backend B và nhận 200.
2. POST không bật `non_idempotent`: backend A đã ghi đơn hàng rồi trả 503; Nginx không gửi lại POST đã được gửi tới upstream.
3. POST bật tham số `non_idempotent`: Nginx thử backend B sau 503; nếu không có cơ chế chống trùng, cả A và B đều tạo đơn hàng.
4. POST có `Idempotency-Key`: Nginx vẫn có thể thử backend B, nhưng hai backend dùng chung kho trạng thái để nhận diện thao tác đã được thực hiện và không tạo đơn hàng thứ hai.

Kết quả mong đợi là hiểu được ranh giới giữa **retry transport** và **tính idempotent của nghiệp vụ**. Nginx có thể điều phối lần thử tiếp theo; ứng dụng và tầng dữ liệu phải bảo vệ side effect.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant A as Backend A
    participant B as Backend B
    participant R as Shared Redis
    C->>N: POST /orders/retry
    N->>A: POST /orders
    A->>R: Tạo order-2
    A-->>N: 503 sau khi đã commit
    N->>B: Retry cùng request
    B->>R: Tạo order-3
    B-->>N: 201 Created
    N-->>C: 201 Created
    Note over A,B: Một thao tác logic có thể tạo hai side effect
```

## 2. Hiểu điều kiện retry của Nginx

Directive `proxy_next_upstream` xác định trường hợp Nginx có thể chuyển request sang upstream server kế tiếp.

Ví dụ:

```nginx
location / {
    proxy_pass http://app_pool;
    proxy_next_upstream error timeout http_503;
    proxy_next_upstream_tries 2;
    proxy_next_upstream_timeout 5s;
}
```

Ý nghĩa:

- `error`: lỗi khi kết nối, gửi request hoặc đọc response từ upstream.
- `timeout`: timeout trong khi kết nối hoặc trao đổi với upstream.
- `http_503`: response upstream có status 503 là điều kiện để thử server tiếp theo.
- `proxy_next_upstream_tries 2`: giới hạn số lần thử upstream.
- `proxy_next_upstream_timeout 5s`: giới hạn khoảng thời gian Nginx được phép chuyển request sang upstream tiếp theo.

Nếu không khai báo `proxy_next_upstream`, mặc định Nginx dùng `error timeout`; status 503 không tự động trở thành điều kiện retry. Cần cấu hình đúng điều kiện phù hợp với ứng dụng.

Nginx chỉ có thể thử server tiếp theo khi còn upstream peer phù hợp và response chưa được gửi cho client. Khi response đã bắt đầu truyền tới client, Nginx không thể đổi sang một response khác từ backend khác.

### Request đã gửi hay chưa là điểm quyết định

Nếu request chưa được gửi tới upstream, Nginx có thể chuyển nó sang server khác. Nhưng nếu request đã được gửi và backend có thể đã xử lý, retry có thể lặp side effect.

Với các method không idempotent như POST, LOCK và PATCH, Nginx mặc định không chuyển request sang server tiếp theo nếu request đã được gửi tới upstream. Tham số `non_idempotent` cho phép bật hành vi đó:

```nginx
proxy_next_upstream error timeout http_503 non_idempotent;
```

Tham số này thay đổi chính sách retry của proxy; nó không làm cho nghiệp vụ trở nên idempotent và không tự khử trùng lặp.

### Số lần thử và thời gian thử

`proxy_next_upstream_tries` và `proxy_next_upstream_timeout` là hai giới hạn khác nhau. Một request có thể hết số lần thử trước khi hết thời gian, hoặc hết cửa sổ retry trước khi dùng hết số lần thử. Không đặt retry vô hạn. Mỗi lần thử làm tăng latency và tải lên backend.

Một upstream chỉ có một server không đem lại khả năng failover sang peer khác. Lab sử dụng hai backend để quan sát lần thử kế tiếp.

### Request body và proxy_request_buffering

Mặc định Nginx bật `proxy_request_buffering`. Nginx đọc body của client trước khi gửi tới upstream, giúp có thể gửi lại body khi cần thử server khác.

Nếu đặt `proxy_request_buffering off`, Nginx truyền body tới upstream ngay khi nhận. Khi việc gửi body đã bắt đầu, request không thể được chuyển sang upstream khác. Tham số `non_idempotent` không biến một body stream đã gửi dở thành body có thể phát lại.

Với upload lớn, streaming, WebSocket hoặc gRPC stream, cần thiết kế retry/reconnect ở giao thức client và ứng dụng. Không giả định proxy có thể phát lại một stream đã đi qua.

## 3. An toàn khi thử lại request đọc và request ghi

Không nên quyết định retry chỉ dựa vào tên HTTP method. Hãy xem thao tác thực tế mà backend thực hiện.

| Loại thao tác | Đặc tính thường gặp | Cách đánh giá retry |
| --- | --- | --- |
| GET đọc catalog | Safe, không tạo thay đổi nghiệp vụ | Thường có thể retry khi backend lỗi |
| HEAD đọc metadata | Safe, không tạo thay đổi nghiệp vụ | Thường có thể retry |
| PUT cập nhật resource tới trạng thái xác định | Idempotent theo ngữ nghĩa HTTP nếu backend tuân thủ | Kiểm tra implementation và side effect phụ |
| DELETE xóa cùng một resource | Idempotent theo ngữ nghĩa HTTP nếu backend tuân thủ | Kiểm tra response và side effect phụ |
| POST tạo đơn hàng/thanh toán | Thường không idempotent | Chỉ retry khi có cơ chế idempotency/deduplication |
| PATCH thay đổi một phần dữ liệu | Có thể không idempotent tùy phép cập nhật | Phân tích operation và điều kiện lặp |
| Gửi email, phát hành vé, trừ tiền | Side effect bên ngoài | Cần khóa idempotency và cơ chế nhất quán ở tầng nghiệp vụ |

Một GET chỉ thực sự an toàn nếu backend không tạo side effect đáng kể. Nếu GET ghi audit event, tăng bộ đếm, cấp token dùng một lần hoặc kích hoạt tác vụ, cần xem xét tác động lặp riêng.

PUT và DELETE được định nghĩa idempotent về mặt HTTP, nhưng implementation vẫn phải bảo đảm cùng request lặp lại không tạo thêm tác động nghiệp vụ. Ví dụ endpoint PUT gửi email mỗi lần cập nhật sẽ có side effect lặp dù trạng thái resource cuối cùng không đổi.

### Vì sao POST có thể đã thành công dù client thấy lỗi?

Một trình tự phổ biến:

1. Client gửi POST tạo đơn hàng.
2. Backend A ghi đơn hàng vào database.
3. Backend A hoặc đường mạng gặp lỗi trước khi response đến Nginx.
4. Nginx hoặc client thấy timeout/503.
5. Request được gửi lại tới backend B.
6. Backend B không biết thao tác đã hoàn tất và tạo đơn hàng thứ hai.

HTTP status chỉ mô tả response mà proxy nhận được. Nó không chứng minh side effect ở backend chưa xảy ra. Timeout là trạng thái không chắc chắn: thao tác có thể chưa chạy, đang chạy hoặc đã commit.

## 4. Kiến trúc lab

Lab dùng Docker Compose, Nginx, hai backend Python và một Redis dùng chung.

```text
Client
  |
  v
Nginx reverse proxy
  |                 |
  v                 v
Backend A         Backend B
  |                 |
  +--------+--------+
           |
           v
      Shared Redis
  order counter + idempotency records
```

Hai backend cùng truy cập Redis. A được cấu hình trả 503 sau khi ghi đơn hàng; B trả response bình thường. Các upstream group trong Nginx được tách riêng để mỗi phép thử bắt đầu từ backend A khi lab vừa khởi động. `max_fails=0` tắt việc tính peer thất bại cho lab để một lần 503 không làm thay đổi lựa chọn peer ở phép thử tiếp theo.

## 5. Tạo các file lab

Tạo một thư mục mới, ví dụ `nginx-retry-lab`, rồi tạo năm file sau trong thư mục đó:

- `compose.yaml`
- `Dockerfile`
- `requirements.txt`
- `backend.py`
- `nginx.conf`

### compose.yaml

```yaml
services:
  redis:
    image: redis:7-alpine
    command: ["redis-server", "--save", "", "--appendonly", "no"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 2s
      timeout: 2s
      retries: 20
    networks: [retry-lab]

  app-a:
    build: .
    environment:
      BACKEND_NAME: app-a
      FAIL_READ: "1"
      FAIL_POST_AFTER_COMMIT: "1"
      REDIS_HOST: redis
    depends_on:
      redis:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"]
      interval: 2s
      timeout: 2s
      retries: 20
    networks: [retry-lab]

  app-b:
    build: .
    environment:
      BACKEND_NAME: app-b
      FAIL_READ: "0"
      FAIL_POST_AFTER_COMMIT: "0"
      REDIS_HOST: redis
    depends_on:
      redis:
        condition: service_healthy
    healthcheck:
      test: ["CMD", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"]
      interval: 2s
      timeout: 2s
      retries: 20
    networks: [retry-lab]

  nginx:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
    depends_on:
      app-a:
        condition: service_healthy
      app-b:
        condition: service_healthy
    networks: [retry-lab]

networks:
  retry-lab:
```

Redis trong lab không dùng volume và tắt persistence để mỗi lần dựng lại môi trường có trạng thái sạch. Không kết nối lab này tới Redis hoặc database dùng chung của ứng dụng thật.

### Dockerfile

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY backend.py .
CMD ["python", "/app/backend.py"]
```

### requirements.txt

```text
redis==5.2.1
```

### backend.py

Backend dùng Redis Lua script để kiểm tra idempotency key, so sánh fingerprint của request body và ghi đơn hàng trong cùng một thao tác nguyên tử. Nếu key đã tồn tại với cùng payload, backend trả lại order ID cũ. Nếu cùng key nhưng payload khác, backend trả 409.

```python
import hashlib
import json
import os
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import redis

BACKEND_NAME = os.getenv("BACKEND_NAME", "app")
FAIL_READ = os.getenv("FAIL_READ", "0") == "1"
FAIL_POST_AFTER_COMMIT = os.getenv("FAIL_POST_AFTER_COMMIT", "0") == "1"

store = redis.Redis(
    host=os.getenv("REDIS_HOST", "redis"),
    port=6379,
    decode_responses=True,
    socket_connect_timeout=2,
)

for attempt in range(30):
    try:
        store.ping()
        break
    except redis.RedisError:
        time.sleep(1)
else:
    raise RuntimeError("Redis is not ready")

IDEMPOTENCY_SCRIPT = """
local old = redis.call('GET', KEYS[1])
if old then
    local separator = string.find(old, '|', 1, true)
    local old_hash = string.sub(old, 1, separator - 1)
    local order_id = string.sub(old, separator + 1)
    if old_hash ~= ARGV[1] then
        return {-1, order_id}
    end
    return {0, order_id}
end

local number = redis.call('INCR', 'lab:orders:count')
local order_id = 'order-' .. number
redis.call('SET', KEYS[1], ARGV[1] .. '|' .. order_id, 'EX', tonumber(ARGV[2]))
return {1, order_id}
"""


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/healthz":
            self.send_json(200, {"backend": BACKEND_NAME, "healthy": True})
            return

        if self.path == "/catalog":
            if FAIL_READ:
                self.send_json(503, {
                    "backend": BACKEND_NAME,
                    "message": "temporary read failure",
                })
            else:
                self.send_json(200, {
                    "backend": BACKEND_NAME,
                    "items": ["book", "pen"],
                })
            return

        if self.path == "/stats":
            count = int(store.get("lab:orders:count") or 0)
            self.send_json(200, {"orders_created": count})
            return

        self.send_json(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/orders":
            self.send_json(404, {"error": "not found"})
            return

        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        fingerprint = hashlib.sha256(body).hexdigest()
        supplied_key = self.headers.get("Idempotency-Key", "").strip()

        if supplied_key:
            key_hash = hashlib.sha256(
                ("lab-tenant:" + supplied_key).encode("utf-8")
            ).hexdigest()
            result = store.eval(
                IDEMPOTENCY_SCRIPT,
                1,
                "lab:idem:" + key_hash,
                fingerprint,
                3600,
            )
            state = int(result[0])
            order_id = result[1]

            if state == -1:
                self.send_json(409, {
                    "backend": BACKEND_NAME,
                    "error": "same idempotency key used with different payload",
                    "existing_order_id": order_id,
                })
                return

            if state == 0:
                status = 200
                outcome = "duplicate suppressed; original order returned"
            else:
                status = 201
                outcome = "order created"
        else:
            number = store.incr("lab:orders:count")
            order_id = "order-" + str(number)
            status = 201
            outcome = "order created without idempotency key"

        if BACKEND_NAME == "app-a" and FAIL_POST_AFTER_COMMIT:
            self.send_json(503, {
                "backend": BACKEND_NAME,
                "committed": True,
                "order_id": order_id,
                "message": "simulated response failure after commit",
            })
            return

        self.send_json(status, {
            "backend": BACKEND_NAME,
            "order_id": order_id,
            "outcome": outcome,
        })

    def log_message(self, fmt, *args):
        print("%s - %s" % (self.address_string(), fmt % args), flush=True)


server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
print("Starting %s on port 8000" % BACKEND_NAME, flush=True)
server.serve_forever()
```

Trong lab, A luôn trả 503 sau khi ghi một đơn hàng. Redis Lua script làm thao tác kiểm tra key và tạo đơn hàng nguyên tử để hai backend không thể đồng thời tạo hai đơn cho cùng key. TTL 3600 giây chỉ là giá trị minh họa.

## 6. Cấu hình Nginx theo từng chính sách retry

### nginx.conf

```nginx
worker_processes 1;

events {
    worker_connections 256;
}

http {
    log_format retry_lab
        '$request_method $request_uri status=$status '
        'upstream_addr=$upstream_addr '
        'upstream_status=$upstream_status '
        'request_time=$request_time';

    access_log /var/log/nginx/access.log retry_lab;
    error_log /var/log/nginx/error.log info;

    upstream catalog_read {
        server app-a:8000 max_fails=0;
        server app-b:8000 max_fails=0;
    }

    upstream orders_default {
        server app-a:8000 max_fails=0;
        server app-b:8000 max_fails=0;
    }

    upstream orders_retry {
        server app-a:8000 max_fails=0;
        server app-b:8000 max_fails=0;
    }

    upstream orders_idempotent {
        server app-a:8000 max_fails=0;
        server app-b:8000 max_fails=0;
    }

    server {
        listen 80;

        location = /catalog {
            proxy_pass http://catalog_read/catalog;
            proxy_request_buffering on;
            proxy_next_upstream error timeout http_503;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 5s;
        }

        location = /orders/default {
            proxy_pass http://orders_default/orders;
            proxy_request_buffering on;
            proxy_next_upstream error timeout http_503;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 5s;
        }

        location = /orders/retry {
            proxy_pass http://orders_retry/orders;
            proxy_request_buffering on;
            proxy_next_upstream error timeout http_503 non_idempotent;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 5s;
        }

        location = /orders/idempotent {
            proxy_pass http://orders_idempotent/orders;
            proxy_request_buffering on;
            proxy_set_header Idempotency-Key $http_idempotency_key;
            proxy_next_upstream error timeout http_503 non_idempotent;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 5s;
        }
    }
}
```

Mỗi location có upstream group riêng. Điều này giúp mỗi phép thử trong một lần chạy sạch bắt đầu với app-a. `max_fails=0` chỉ dùng để làm kết quả lab có thể lặp lại; môi trường thực tế cần chọn passive failure policy phù hợp.

Các location đều khai báo rõ điều kiện `http_503` để lab quan sát retry theo status. Location `/orders/default` không bật `non_idempotent`; đây là phần kiểm tra quy tắc bảo vệ mặc định của Nginx đối với POST đã được gửi tới upstream, không phải ví dụ về danh sách điều kiện retry mặc định (mặc định là `error timeout`). Cổng lab chỉ publish trên loopback `127.0.0.1`.

Log có hai biến quan trọng:

- `$upstream_addr`: địa chỉ upstream đã được thử; khi retry, có thể chứa nhiều địa chỉ.
- `$upstream_status`: status tương ứng từng lần thử, ví dụ `503, 201`.

## 7. Khởi động và kiểm tra request đọc

Trong thư mục lab:

```bash
docker compose up --build -d
docker compose ps
docker compose exec nginx nginx -t
```

Chờ Redis và hai backend ở trạng thái healthy. Nếu Nginx không start, đọc `docker compose logs nginx app-a app-b redis`.

Gửi GET tới catalog:

```bash
curl -i http://localhost:8080/catalog
```

Kết quả mong đợi:

- app-a nhận GET và trả 503 mà không ghi đơn hàng.
- Nginx thấy điều kiện `http_503`, chuyển request sang app-b.
- app-b trả 200 với danh sách catalog.
- Access log Nginx ghi hai upstream address và status tương ứng, thường là `503, 200`.

Kiểm tra log:

```bash
docker compose exec nginx sh -c "tail -n 20 /var/log/nginx/access.log"
docker compose logs --tail 50 app-a app-b
```

Đây là trường hợp retry đọc phù hợp: lần thử đầu không tạo side effect, và backend kế tiếp có thể phục vụ cùng một thao tác đọc.

## 8. Thử POST không bật non_idempotent: không retry sau khi đã gửi

Gửi một request tạo đơn hàng mà không có idempotency key:

```bash
curl -i -X POST http://localhost:8080/orders/default \
  -H 'Content-Type: application/json' \
  --data '{"sku":"book","quantity":1}'
```

Kết quả mong đợi:

- app-a nhận POST và tăng bộ đếm đơn hàng.
- app-a trả 503 sau khi đã commit side effect.
- Nginx không chuyển POST đã gửi tới app-a sang app-b vì location này không bật `non_idempotent`.
- Client nhận 503, nhưng thao tác tạo đơn hàng đã xảy ra.

Đọc bộ đếm:

```bash
docker compose exec redis redis-cli GET lab:orders:count
```

Giá trị dự kiến là `1`. Điều này chứng minh status 503 không có nghĩa backend chưa ghi dữ liệu.

## 9. Bật non_idempotent và quan sát side effect bị lặp

Thử lại cùng loại thao tác trên location cho phép retry POST:

```bash
curl -i -X POST http://localhost:8080/orders/retry \
  -H 'Content-Type: application/json' \
  --data '{"sku":"book","quantity":1}'
```

Vì location có `non_idempotent`, Nginx được phép gửi POST đã gửi tới upstream sang server kế tiếp khi nhận điều kiện retry `http_503`.

Kết quả mong đợi:

1. app-a ghi một đơn hàng mới rồi trả 503.
2. Nginx gửi lại cùng request tới app-b.
3. app-b không nhận được dấu hiệu cho biết app-a đã ghi dữ liệu, nên tạo thêm một đơn hàng.
4. app-b trả 201 và client nhận 201.

Đọc bộ đếm:

```bash
docker compose exec redis redis-cli GET lab:orders:count
```

Giá trị dự kiến tăng từ `1` lên `3`: một đơn hàng ở app-a và một đơn hàng ở app-b. Một thao tác logic của client đã tạo hai side effect. Kiểm tra access log để thấy hai upstream address và status `503, 201`.

Đây là rủi ro khi bật `non_idempotent` cho endpoint ghi mà backend không có idempotency hoặc deduplication.

## 10. Bật retry có kiểm soát bằng Idempotency-Key

Một cách phổ biến để bảo vệ thao tác ghi là yêu cầu client gửi một key duy nhất cho mỗi thao tác logic. Mọi lần retry của cùng thao tác phải dùng lại key đó và cùng payload.

Gửi POST có key:

```bash
curl -i -X POST http://localhost:8080/orders/idempotent \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: lab-order-0001' \
  --data '{"sku":"book","quantity":1}'
```

Kết quả mong đợi:

1. app-a kiểm tra key chưa tồn tại.
2. Redis Lua script ghi order ID và fingerprint của payload trong cùng thao tác nguyên tử.
3. app-a đã commit nhưng trả 503 mô phỏng lỗi response.
4. Nginx retry cùng POST sang app-b.
5. app-b tìm thấy key và fingerprint giống nhau, trả lại order ID cũ mà không tăng bộ đếm.
6. Client nhận response thành công từ app-b, thường là 200 với nội dung cho biết thao tác đã được khử trùng lặp.

Đọc bộ đếm:

```bash
docker compose exec redis redis-cli GET lab:orders:count
```

Giá trị dự kiến tăng từ `3` lên `4`, tức chỉ có một đơn hàng mới cho thao tác dùng key `lab-order-0001`. Nginx vẫn thực hiện retry; backend đảm bảo side effect không bị lặp.

### Thử dùng lại key với payload khác

Gửi lại cùng key nhưng thay nội dung:

```bash
curl -i -X POST http://localhost:8080/orders/idempotent \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: lab-order-0001' \
  --data '{"sku":"pen","quantity":1}'
```

Backend trả 409 vì cùng key được sử dụng với fingerprint khác. Đây là hành vi cần thiết để client không vô tình dùng một key cũ cho một thao tác nghiệp vụ khác.

### Đặt Idempotency-Key ở đúng tầng

Trong ứng dụng thật:
- Key phải duy nhất trong phạm vi tenant/user và loại thao tác phù hợp.
- Lưu key, fingerprint, trạng thái xử lý, order/resource ID và response cần phát lại.
- Việc claim key và commit nghiệp vụ phải nguyên tử hoặc có state machine xử lý trạng thái in-progress/failed.
- Cùng key và cùng payload phải trả lại kết quả cũ.
- Cùng key nhưng payload khác phải bị từ chối.
- TTL phải dài hơn khoảng thời gian client, proxy, queue và người dùng có thể retry.
- Các side effect ngoài database như thanh toán, email và phát hành vé cần idempotency ở downstream hoặc transactional outbox.

Không chỉ lưu key trong memory của một backend. Khi Nginx có nhiều upstream server, mọi instance phải tra cùng một kho idempotency hoặc một hệ thống dữ liệu có tính nhất quán phù hợp. Nếu A và B có bộ nhớ riêng, retry sang B sẽ không biết A đã xử lý.

## 11. Các giới hạn quan trọng khi retry

### Retry không phải exactly-once

Nginx không thể biết chắc backend đã commit hay chưa nếu response bị mất. Retry chỉ tạo thêm một lần thử. Để đạt hiệu ứng nghiệp vụ một lần, ứng dụng phải dùng idempotency key, unique constraint, transaction hoặc cơ chế deduplication tương đương.

### Response đã gửi tới client

Nếu Nginx đã gửi một phần response tới client, nó không thể thay response đó bằng response của upstream khác. Retry phải xảy ra trước khi response được chuyển cho client.

### Request body không thể phát lại trong mọi cấu hình

Với `proxy_request_buffering on`, Nginx buffer body trước khi gửi upstream, giúp phát lại request body khi điều kiện retry cho phép. Với `proxy_request_buffering off`, sau khi body bắt đầu được gửi tới upstream, Nginx không thể chuyển request sang server khác.

### Timeout không chứng minh backend thất bại

Timeout có thể xảy ra sau khi backend đã commit. Đối với POST tạo đơn hàng, thanh toán hoặc cập nhật trạng thái, timeout là kết quả không chắc chắn. Client nên truy vấn trạng thái bằng operation ID hoặc gửi lại cùng idempotency key thay vì tạo key mới.

### Retry có thể khuếch đại tải

Nếu tất cả backend đang quá tải, retry làm tăng request volume và có thể tạo retry storm. Giới hạn số lần thử, cửa sổ retry, timeout, circuit breaker ở tầng phù hợp và exponential backoff có jitter ở client. Không cấu hình mọi lớp proxy, service mesh và client cùng retry nhiều lần mà không tính tổng số lần thử.

### Streaming và kết nối dài

WebSocket, gRPC streaming và upload lớn có thể đã trao đổi một phần dữ liệu khi lỗi xảy ra. Nginx không thể tự phát lại toàn bộ phiên một cách trong suốt. Client phải reconnect và giao thức ứng dụng cần định danh thao tác để khử trùng lặp.

## 12. Đọc log, reset lab và đánh giá kết quả

### Quan sát số lần thử

```bash
docker compose exec nginx sh -c "tail -n 50 /var/log/nginx/access.log"
docker compose logs --tail 100 app-a app-b
docker compose exec redis redis-cli GET lab:orders:count
```

Đọc `$upstream_addr` cùng `$upstream_status`. Một request retry thành công vẫn có thể có status cuối là 200/201 trong khi log ghi nhận lần thử đầu 503. Điều này quan trọng khi phân tích tỷ lệ lỗi upstream: client success rate và upstream attempt failure rate là hai chỉ số khác nhau.

### Reset dữ liệu để chạy lại từ đầu

Redis trong lab chỉ chứa dữ liệu thử nghiệm. Có thể xóa DB:

```bash
docker compose exec redis redis-cli FLUSHDB
```

Các upstream group có trạng thái round-robin riêng trong Nginx. Để mỗi kịch bản lại bắt đầu với app-a như lần chạy đầu, dựng lại toàn bộ lab:

```bash
docker compose down
docker compose up --build -d
```

Chỉ chạy `docker compose down` trong đúng thư mục Compose của lab. Không trỏ Compose file này tới project hoặc network dùng chung.

### Kết quả cần ghi vào phiếu thực hành

| Phép thử | Backend A | Backend B | HTTP response client | Số đơn tăng |
| --- | --- | --- | --- | --- |
| GET /catalog | 503, không ghi | 200 | 200 | 0 |
| POST /orders/default | Ghi rồi trả 503 | Không nhận request | 503 | 1 |
| POST /orders/retry | Ghi rồi trả 503 | Ghi lần nữa, trả 201 | 201 | 2 |
| POST /orders/idempotent | Ghi key rồi trả 503 | Nhận diện key, trả kết quả cũ | 200 | 1 |

Số đơn là số tăng thêm của từng phép thử, không phải tổng bộ đếm tích lũy trong toàn lab.

## 13. Bài tập và câu hỏi đánh giá

**Bài 1.** Vì sao Nginx có thể retry GET khi upstream trả 503?

*Gợi ý:* GET thường là thao tác đọc safe; cấu hình `proxy_next_upstream` có `http_503` và còn peer khác.

**Bài 2.** Vì sao POST mặc định không được retry sau khi đã gửi tới upstream?

*Gợi ý:* Backend có thể đã thực hiện side effect. Nginx tránh gửi lại method không idempotent sau khi request đã được gửi.

**Bài 3.** `non_idempotent` thay đổi điều gì?

*Gợi ý:* Cho phép Nginx retry các method như POST, LOCK và PATCH sau khi request đã gửi. Nó không khử trùng lặp side effect.

**Bài 4.** Vì sao response 503 không chứng minh đơn hàng chưa được tạo?

*Gợi ý:* Backend có thể commit trước rồi lỗi khi tạo hoặc truyền response.

**Bài 5.** Hai backend độc lập có memory riêng thì Idempotency-Key có đủ bảo vệ không?

*Gợi ý:* Không. Mọi instance cần dùng chung kho idempotency hoặc storage có tính nhất quán phù hợp.

**Bài 6.** Tại sao phải lưu fingerprint của request body cùng idempotency key?

*Gợi ý:* Để phát hiện client dùng lại cùng key cho payload khác và trả lỗi thay vì trả nhầm kết quả cũ.

**Bài 7.** Vì sao claim key và tạo đơn hàng phải nguyên tử?

*Gợi ý:* Hai request đồng thời có thể cùng kiểm tra key chưa tồn tại rồi cùng tạo đơn nếu thao tác không atomic.

**Bài 8.** TTL idempotency key nên được chọn thế nào?

*Gợi ý:* Dài hơn thời gian tối đa mà client/proxy/queue có thể retry; cân nhắc thời gian người dùng gửi lại thao tác.

**Bài 9.** `proxy_request_buffering off` ảnh hưởng retry body ra sao?

*Gợi ý:* Khi body đã bắt đầu gửi tới upstream, Nginx không thể chuyển request đó sang server khác.

**Bài 10.** Khi nào Nginx không thể retry dù upstream tiếp theo còn healthy?

*Gợi ý:* Request không đủ điều kiện retry, hết tries/timeout, không còn peer, body stream đã gửi hoặc response đã được gửi tới client.

**Bài 11.** Retry ở Nginx và retry ở client có thể gây vấn đề gì?

*Gợi ý:* Một thao tác có thể được gửi nhiều lần ở nhiều tầng; dùng cùng idempotency key xuyên suốt và tính tổng số lần thử.

**Bài 12.** WebSocket hoặc gRPC stream có thể được Nginx phát lại toàn bộ sau khi lỗi không?

*Gợi ý:* Không thể giả định. Client cần reconnect/retry ở mức giao thức và ứng dụng cần định danh thao tác.

## 14. Checklist và kết luận

- [ ] Xác định request là đọc, cập nhật idempotent hay ghi tạo side effect.
- [ ] Chọn điều kiện retry phù hợp trong `proxy_next_upstream`.
- [ ] Chỉ thêm `http_503` hoặc điều kiện status khác khi ứng dụng có lý do rõ ràng.
- [ ] Giới hạn số lần thử bằng `proxy_next_upstream_tries`.
- [ ] Giới hạn cửa sổ retry bằng `proxy_next_upstream_timeout`.
- [ ] Hiểu request đã được gửi tới upstream hay chưa trước khi retry.
- [ ] Đánh giá tác động của `proxy_request_buffering`.
- [ ] Không bật `non_idempotent` cho endpoint ghi nếu backend chưa chống trùng.
- [ ] Dùng cùng Idempotency-Key cho mọi lần thử của một thao tác logic.
- [ ] Lưu key và fingerprint dùng chung giữa các backend.
- [ ] Xử lý nguyên tử việc claim key và commit nghiệp vụ.
- [ ] Từ chối cùng key nhưng payload khác.
- [ ] Chọn TTL lớn hơn retry horizon và lưu kết quả đủ để phát lại response.
- [ ] Log `$upstream_addr`, `$upstream_status` và request ID.
- [ ] Theo dõi retry rate, latency, duplicate rate và backend saturation.
- [ ] Kiểm tra client retry, proxy retry và service mesh retry để tránh retry storm.

**Kết luận:** Retry giúp Nginx chuyển request sang backend khác khi gặp lỗi, nhưng không thể xác định chắc chắn backend trước đã thực hiện side effect hay chưa. Request đọc thường phù hợp để retry; request ghi cần được đánh giá theo semantics và trạng thái nghiệp vụ. Chỉ bật `non_idempotent` khi backend có idempotency key hoặc cơ chế deduplication nguyên tử dùng chung. Giới hạn số lần thử, ghi log từng upstream attempt và kiểm chứng bằng lab giúp tránh biến lỗi tạm thời thành các đơn hàng, thanh toán hoặc thao tác bị lặp.

### Tài liệu tham khảo chính thức

- [NGINX — ngx_http_proxy_module: proxy_next_upstream](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream): điều kiện retry, non_idempotent, timeout và tries.
- [NGINX — ngx_http_proxy_module: proxy_request_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_request_buffering): buffering request body và giới hạn khi chuyển upstream.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): safe methods, idempotent methods và semantics của request.
- [Docker Compose — Services and depends_on](https://docs.docker.com/compose/how-tos/startup-order/): điều phối startup theo health check.
- [Redis — EVAL](https://redis.io/docs/latest/commands/eval/): thực thi Lua script nguyên tử ở Redis.
