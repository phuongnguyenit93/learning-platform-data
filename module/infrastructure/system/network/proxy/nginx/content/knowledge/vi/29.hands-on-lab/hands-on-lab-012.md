# Tạo log có cấu trúc, dashboard và cảnh báo cho một lỗi upstream

Trong module **NETWORK_PROXY_NGINX**, Nginx đứng trước một hoặc nhiều backend và là điểm quan sát quan trọng khi request gặp lỗi. Access log mặc định dạng văn bản có thể đủ cho việc đọc thủ công, nhưng khó tổng hợp theo route, peer, status và thời gian xử lý. Khi upstream trả lỗi rồi Nginx retry sang backend khác, client thậm chí có thể nhận HTTP 200 trong khi một backend đã thất bại. Nếu chỉ đếm status cuối cùng, dashboard sẽ bỏ sót sự cố đang được retry che khuất.

Bài thực hành này xây dựng một đường quan sát hoàn chỉnh cho một lỗi upstream: Nginx ghi access log JSON có request ID và timing; Grafana Alloy đọc log và gửi tới Loki; Grafana truy vấn Loki để hiển thị request rate, 5xx, p95 latency, lỗi upstream và error log; Grafana Alerting phát cảnh báo khi log ghi nhận upstream failure. Một backend primary cố ý trả 503 cho một route, Nginx retry sang backup và trả 200 cho client. Log vẫn giữ cả hai upstream status để phát hiện lỗi ban đầu.

Lab chạy bằng Docker Compose, chỉ dành cho môi trường local. Các image được pin phiên bản mẫu để kết quả dễ tái lập; khi cập nhật image, cần kiểm tra tính tương thích của Alloy, Loki và Grafana. Không expose Loki ra host, không gửi log ra dịch vụ bên ngoài và không đưa token, cookie hoặc query string nhạy cảm vào access log.

Sau bài này, bạn có thể:

- Thiết kế JSON access log với request ID, status, route, upstream và timing.
- Phân biệt status cuối cùng với các lần thử upstream trong cùng request.
- Tránh ghi query string, Authorization, cookie và request body vào log.
- Dùng Grafana Alloy để tail file và gửi log tới Loki.
- Cấu hình Loki datasource trong Grafana.
- Tạo dashboard theo dõi request volume, 5xx, upstream failure và p95 latency.
- Tạo cảnh báo cho upstream failure kể cả khi retry thành công.
- Tái hiện upstream 503, failover sang backup và lỗi 502 khi toàn bộ backend ngừng.
- Đối chiếu request ID giữa access log, error log và backend log.
- Đánh giá giới hạn của log-derived metrics và cách mở rộng sang metrics chuyên dụng.

## 1. Kiến trúc và mục tiêu quan sát

### 1.1. Đường đi của log

```mermaid
flowchart LR
    C[Client] --> N[Nginx reverse proxy]
    N --> P[Primary backend]
    N --> B[Backup backend]
    N -->|JSON access and error logs| F[Grafana Alloy]
    F --> L[Loki]
    L --> G[Grafana dashboard and alerting]
    P -->|Application log| G
    B -->|Application log| G
```

Nginx ghi log vào file dùng chung với Alloy. Alloy đọc file và chuyển log tới Loki. Grafana dùng Loki datasource để truy vấn log, tạo dashboard và đánh giá alert rule.

### 1.2. Sự cố mà lab sẽ mô phỏng

Upstream group có primary và backup. Khi client gọi /fault:

1. Primary trả HTTP 503.
2. Nginx coi 503 là điều kiện retry theo proxy_next_upstream.
3. Nginx chuyển request sang backup.
4. Backup trả HTTP 200.
5. Client nhận HTTP 200, nhưng access log có upstream_status chứa cả 503 và 200.

Đây là tình huống quan trọng: status cuối cùng cho biết trải nghiệm của client, còn upstream_status cho biết một peer đã thất bại trong quá trình xử lý request. Dashboard nên hiển thị cả hai tín hiệu.

### 1.3. Chọn log và metric đúng vai trò

| Dữ liệu | Trả lời câu hỏi | Nguồn |
|---|---|---|
| Final status | Client cuối cùng nhận status nào? | Nginx $status |
| Upstream status | Những peer đã trả status nào? | Nginx $upstream_status |
| Upstream address | Request đã thử peer nào? | Nginx $upstream_addr |
| Request time | Nginx xử lý request trong bao lâu? | Nginx $request_time |
| Connect time | Kết nối tới peer mất bao lâu? | Nginx $upstream_connect_time |
| Header time | Bao lâu mới nhận response header? | Nginx $upstream_header_time |
| Response time | Bao lâu mới đọc xong response upstream? | Nginx $upstream_response_time |
| Backend role/request ID | Backend nào xử lý và request nào? | Application log |

Log-derived dashboard phù hợp cho lab và phân tích request. Với production, nên bổ sung metrics chuyên dụng cho throughput, active connections, CPU, queue depth, database pool và dependency latency.

### 1.4. Log line là một request, không phải một attempt

Một dòng access log thường đại diện cho một request client. Nếu Nginx retry hai upstream, upstream_addr và upstream_status có thể chứa nhiều giá trị trong cùng dòng, ví dụ 503, 200. Truy vấn Loki đếm dòng như vậy là đếm request có ít nhất một attempt lỗi, không phải đếm chính xác số attempt lỗi.

Muốn đếm từng attempt riêng, cần pipeline tách danh sách attempt hoặc instrumentation riêng. Không diễn giải số dòng upstream failure như số lần thử backend chính xác.

## 2. Thiết kế JSON access log an toàn

### 2.1. Trường dữ liệu cần có

Một schema tối thiểu nên chứa:

- schema_version: version của cấu trúc log.
- time: timestamp do Nginx ghi.
- request_id: mã tương quan giữa Nginx và backend.
- host, method, uri: định tuyến request.
- status: status cuối cùng trả cho client.
- request_time: tổng thời gian tại Nginx.
- upstream_addr, upstream_status: peer và kết quả từng attempt.
- upstream_connect_time, upstream_header_time, upstream_response_time: timing upstream.
- bytes_sent: kích thước response gửi tới client.

Không cần ghi toàn bộ request. Đặc biệt, tránh ghi $request hoặc $request_uri nếu query string có thể chứa token, email, mã định danh hoặc dữ liệu cá nhân. Dùng $uri để ghi path đã chuẩn hóa mà không kèm query string.

### 2.2. Ví dụ log format

```nginx
http {
    log_format upstream_json escape=json
        '{'
          '"schema_version":"1",'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"host":"$host",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":"$status",'
          '"request_time":"$request_time",'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_connect_time":"$upstream_connect_time",'
          '"upstream_header_time":"$upstream_header_time",'
          '"upstream_response_time":"$upstream_response_time",'
          '"bytes_sent":"$bytes_sent"'
        '}';

    access_log /var/log/nginx/access.json upstream_json;
    error_log  /var/log/nginx/error.log warn;
}
```

escape=json giúp escape các ký tự cần thiết để mỗi request tạo một JSON line hợp lệ. Các giá trị được ghi dưới dạng chuỗi để xử lý được cả dấu gạch ngang khi request không đi qua upstream.

### 2.3. Vì sao giữ upstream_status và upstream_addr?

Khi có retry, Nginx có thể ghi chuỗi status/address của nhiều attempt. Ví dụ:

```json
{
  "schema_version": "1",
  "request_id": "6f1b...",
  "host": "lab.test",
  "method": "GET",
  "uri": "/fault",
  "status": "200",
  "request_time": "0.008",
  "upstream_addr": "172.20.0.3:8080, 172.20.0.4:8080",
  "upstream_status": "503, 200",
  "upstream_connect_time": "0.001, 0.001",
  "upstream_header_time": "0.002, 0.002",
  "upstream_response_time": "0.002, 0.003",
  "bytes_sent": "214"
}
```

Client nhận 200, nhưng attempt đầu trả 503. Alert chỉ dựa vào $status sẽ bỏ sót lần lỗi này. Truy vấn upstream_status giúp phát hiện lỗi peer và retry.

### 2.4. Request ID

Nginx có biến $request_id để tạo ID cho request. Chuyển nó tới backend và trả lại client:

```nginx
proxy_set_header X-Request-ID $request_id;
add_header X-Request-ID $request_id always;
```

Backend nên ghi cùng ID vào application log. Khi điều tra, dùng request ID để nối access log, error log và backend log.

Nếu có load balancer phía trước, xác định rõ lớp nào tạo request ID và lớp nào được phép chuyển tiếp ID. Không dùng request ID làm credential hoặc authorization token.

### 2.5. Không log dữ liệu nhạy cảm

Không đưa các trường sau vào access log mặc định:

- Authorization hoặc bearer token.
- Cookie/session ID.
- Request body.
- Query string có thể chứa secret hoặc PII.
- Header tùy ý do client cung cấp nếu chưa có allowlist.

$host và $uri cũng cần được xử lý như dữ liệu đầu vào, phân quyền truy cập log và đặt retention phù hợp. Nếu policy yêu cầu ẩn IP client, không thêm $remote_addr hoặc phải áp dụng masking ở pipeline.

### 2.6. Error log

Error log mặc định là text, vẫn giữ nguyên để Nginx cung cấp ngữ cảnh như upstream address, timeout phase và lỗi socket. Lab thu access JSON và error text vào hai stream Loki riêng bằng label log_type. Không bật debug log rộng trong production nếu chưa đánh giá dung lượng và dữ liệu nhạy cảm.

## 3. Dựng lab bằng Docker Compose

### 3.1. Cấu trúc thư mục

Tạo thư mục làm việc, ví dụ `nginx-observability-lab`:

```bash
mkdir -p nginx-observability-lab/alloy
mkdir -p nginx-observability-lab/grafana/provisioning/datasources
mkdir -p nginx-observability-lab/logs
cd nginx-observability-lab
```

Tạo các file sau:

```text
nginx-observability-lab/
├── docker-compose.yml
├── nginx.conf
├── backend.py
├── loki-config.yml
├── alloy/
│   └── config.alloy
├── grafana/
│   └── provisioning/
│       └── datasources/
│           └── datasource.yml
└── logs/
```

### 3.2. docker-compose.yml

Lưu nội dung sau vào docker-compose.yml:

```yaml
services:
  backend_primary:
    image: python:3.12-alpine
    command: ["python", "/app/backend.py", "primary"]
    volumes:
      - ./backend.py:/app/backend.py:ro
    networks:
      - observability
    restart: unless-stopped

  backend_backup:
    image: python:3.12-alpine
    command: ["python", "/app/backend.py", "backup"]
    volumes:
      - ./backend.py:/app/backend.py:ro
    networks:
      - observability
    restart: unless-stopped

  nginx:
    image: nginx:1.27-alpine
    ports:
      - "18087:8080"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
      - ./logs:/var/log/nginx
    depends_on:
      - backend_primary
      - backend_backup
    networks:
      - observability
    restart: unless-stopped

  loki:
    image: grafana/loki:3.4.2
    command: ["-config.file=/etc/loki/config.yml"]
    volumes:
      - ./loki-config.yml:/etc/loki/config.yml:ro
      - loki-data:/loki
    networks:
      - observability
    restart: unless-stopped

  alloy:
    image: grafana/alloy:v1.6.1
    command:
      - run
      - --server.http.listen-addr=0.0.0.0:12345
      - --storage.path=/var/lib/alloy/data
      - /etc/alloy/config.alloy
    volumes:
      - ./alloy/config.alloy:/etc/alloy/config.alloy:ro
      - ./logs:/var/log/nginx:ro
      - alloy-data:/var/lib/alloy/data
    depends_on:
      - nginx
      - loki
    networks:
      - observability
    restart: unless-stopped

  grafana:
    image: grafana/grafana:11.5.2
    ports:
      - "13000:3000"
    environment:
      GF_SECURITY_ADMIN_USER: admin
      GF_SECURITY_ADMIN_PASSWORD: "lab-only-change-this"
      GF_USERS_ALLOW_SIGN_UP: "false"
    volumes:
      - ./grafana/provisioning/datasources:/etc/grafana/provisioning/datasources:ro
      - grafana-data:/var/lib/grafana
    depends_on:
      - loki
    networks:
      - observability
    restart: unless-stopped

networks:
  observability:
    driver: bridge

volumes:
  loki-data:
  alloy-data:
  grafana-data:
```

Lab chỉ publish Nginx port 18087 và Grafana port 13000 ra máy host. Loki và Alloy chỉ giao tiếp trong Docker network. Password Grafana là giá trị lab; không tái sử dụng trong môi trường thật.

### 3.3. Backend Python primary/backup

Lưu vào backend.py:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
import json
import sys
import time

ROLE = sys.argv[1]
PORT = 8080

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        path = urlsplit(self.path).path
        request_id = self.headers.get("X-Request-ID", "-")
        print(
            "role=%s request_id=%s method=%s path=%s" %
            (ROLE, request_id, self.command, path),
            flush=True
        )

    def send_json(self, status, value):
        body = json.dumps(value).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
            self.wfile.flush()
        except OSError:
            # Client/proxy có thể đã đóng kết nối sau timeout.
            pass

    def do_GET(self):
        path = urlsplit(self.path).path
        request_id = self.headers.get("X-Request-ID", "-")

        if path == "/health":
            self.send_json(200, {
                "role": ROLE,
                "status": "ready",
                "request_id": request_id
            })
            return

        if path == "/fault" and ROLE == "primary":
            self.send_json(503, {
                "role": ROLE,
                "error": "intentional_upstream_failure",
                "request_id": request_id
            })
            return

        if path == "/slow":
            time.sleep(8)

        self.send_json(200, {
            "role": ROLE,
            "path": path,
            "request_id": request_id,
            "result": "ok"
        })

server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
server.daemon_threads = True
print("backend role=%s listening on %s" % (ROLE, PORT), flush=True)
server.serve_forever()
```

Primary trả 503 riêng cho /fault. Backup trả 200 cho cùng path. Endpoint /slow chờ 8 giây để tạo request chậm trong phần mở rộng. Backend log path nhưng không ghi query string.

### 3.4. Nginx config với structured logging

Lưu vào nginx.conf:

```nginx
worker_processes 1;
error_log /var/log/nginx/error.log warn;

events {
    worker_connections 512;
}

http {
    log_format upstream_json escape=json
        '{'
          '"schema_version":"1",'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"host":"$host",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":"$status",'
          '"request_time":"$request_time",'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_connect_time":"$upstream_connect_time",'
          '"upstream_header_time":"$upstream_header_time",'
          '"upstream_response_time":"$upstream_response_time",'
          '"bytes_sent":"$bytes_sent"'
        '}';

    access_log /var/log/nginx/access.json upstream_json;

    upstream app_backend {
        server backend_primary:8080 max_fails=1 fail_timeout=15s;
        server backend_backup:8080 backup;
        keepalive 16;
    }

    server {
        listen 8080;
        server_name _;

        add_header X-Request-ID $request_id always;

        location = /health {
            default_type text/plain;
            return 200 "nginx-ok\n";
        }

        location / {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 2s;
            proxy_send_timeout 5s;
            proxy_read_timeout 4s;

            proxy_next_upstream error timeout http_502 http_503 http_504;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 5s;

            proxy_pass http://app_backend;
        }
    }
}
```

Upstream có một primary và một backup. Nginx retry khi gặp 503, và max_fails=1 cho phép passive failure handling đánh dấu peer chính không khả dụng trong fail_timeout. Kết quả chính xác phụ thuộc trạng thái peer và timing; kiểm tra upstream_addr/upstream_status thực tế trong log thay vì chỉ giả định.

Location /health được Nginx trả trực tiếp, không đi qua backend. Các request khác được proxy tới upstream. Access log ghi $uri và không ghi query string.

### 3.5. Loki config

Lưu vào loki-config.yml:

```yaml
auth_enabled: false

server:
  http_listen_port: 3100

common:
  path_prefix: /loki
  storage:
    filesystem:
      chunks_directory: /loki/chunks
      rules_directory: /loki/rules
  replication_factor: 1
  ring:
    kvstore:
      store: inmemory

schema_config:
  configs:
    - from: 2024-01-01
      store: tsdb
      object_store: filesystem
      schema: v13
      index:
        prefix: index_
        period: 24h
```

Loki không publish port ra host và chỉ nằm trong network nội bộ của Compose. auth_enabled=false chỉ dùng cho lab cô lập; production cần xác thực, phân quyền, retention và storage policy phù hợp.

### 3.6. Grafana Alloy config

Lưu vào alloy/config.alloy:

```text
local.file_match "nginx_access" {
  path_targets = [
    {
      __path__ = "/var/log/nginx/access.json",
      job = "nginx",
      log_type = "access",
    },
  ]
}

loki.source.file "nginx_access" {
  targets    = local.file_match.nginx_access.targets
  forward_to = [loki.write.local.receiver]
}

local.file_match "nginx_error" {
  path_targets = [
    {
      __path__ = "/var/log/nginx/error.log",
      job = "nginx",
      log_type = "error",
    },
  ]
}

loki.source.file "nginx_error" {
  targets    = local.file_match.nginx_error.targets
  forward_to = [loki.write.local.receiver]
}

loki.write "local" {
  endpoint {
    url = "http://loki:3100/loki/api/v1/push"
  }
}
```

Alloy tail hai file riêng và gắn nhãn job/log_type. Các field JSON như request_id, uri, upstream_status được giữ trong log line và parse khi truy vấn; không đưa request_id hoặc URI thành Loki stream label vì cardinality sẽ tăng rất nhanh.

### 3.7. Grafana datasource provisioning

Lưu vào grafana/provisioning/datasources/datasource.yml:

```yaml
apiVersion: 1

datasources:
  - name: Loki
    uid: loki
    type: loki
    access: proxy
    url: http://loki:3100
    isDefault: true
    editable: true
```

### 3.8. Kiểm tra và khởi động stack

Kiểm tra Compose syntax:

```bash
docker compose config
```

Khởi động:

```bash
docker compose up -d
docker compose ps
```

Compose depends_on đảm bảo thứ tự khởi động container, không bảo đảm mọi service đã sẵn sàng nhận request. Kiểm tra log:

```bash
docker compose logs --tail=80 nginx backend_primary backend_backup loki alloy grafana
```

Chờ Nginx, Loki, Alloy và Grafana khởi động xong trước khi chạy test. Nếu Alloy khởi động trước khi file log tồn tại, file_match sẽ tiếp tục tìm file theo chu kỳ.

### 3.9. Kiểm tra endpoint

```bash
curl -i http://localhost:18087/health
curl -i http://localhost:18087/health
```

Kết quả mong đợi: HTTP 200 và body nginx-ok. Request này được Nginx xử lý trực tiếp, upstream fields sẽ là dấu gạch ngang.

Gọi backend:

```bash
curl -i http://localhost:18087/ok
```

Kết quả mong đợi: HTTP 200 với JSON có role primary và request_id.

## 4. Tạo lỗi upstream và kiểm tra log

### 4.1. Tái hiện lỗi có retry thành công

Gọi route cố ý lỗi:

```bash
curl -i http://localhost:18087/fault
```

Mong đợi primary trả 503, Nginx thử backup và client nhận 200 từ backup. Response body cho biết role backup.

Nginx chỉ retry khi điều kiện proxy_next_upstream phù hợp và response chưa được gửi tới client. Nếu backend/peer state khác dự kiến, đọc error log và upstream fields để biết điều gì đã xảy ra.

### 4.2. Kiểm tra JSON local

Trên host có jq:

```bash
tail -n 10 logs/access.json | jq .
```

Lọc các field cần thiết:

```bash
tail -n 10 logs/access.json | jq -c \
  '{request_id, uri, status, upstream_addr, upstream_status, request_time}'
```

Với request /fault, tìm dòng có status cuối 200 nhưng upstream_status chứa 503 và 200. upstream_addr cho biết peer nào đã được thử.

Nếu primary bị đánh dấu unavailable trong 15 giây, request tiếp theo có thể đi thẳng tới backup và không còn tạo attempt 503. Chờ fail_timeout hết trước khi tái hiện lại, hoặc khởi động lại lab sạch.

### 4.3. Đối chiếu backend log

```bash
docker compose logs --tail=50 backend_primary backend_backup
```

Tìm request_id giống trong access log. Backend primary ghi request /fault; backend backup ghi request retry. Nhờ cùng request ID, có thể xác nhận hai backend thuộc cùng một request client.

### 4.4. Mô phỏng lỗi cuối cùng 502

Dừng cả hai backend:

```bash
docker compose stop backend_primary backend_backup
```

Gửi request mới:

```bash
curl -i http://localhost:18087/ok
```

Nginx không thể kết nối tới peer nào và thường trả 502. Error log có thể ghi connection refused hoặc no live upstreams tùy trạng thái passive failure.

Khởi động lại backend:

```bash
docker compose start backend_primary backend_backup
```

Chờ container sẵn sàng rồi thử /ok lại. Nếu Nginx vẫn dùng địa chỉ upstream đã resolve khi khởi động, stop/start cùng container thường giữ địa chỉ; nếu recreate container và IP thay đổi, cần reload Nginx hoặc cấu hình DNS động phù hợp phiên bản.

### 4.5. Kiểm tra error log

```bash
tail -n 50 logs/error.log
```

Error log bổ sung nguyên nhân transport như connect refused, timeout hoặc upstream prematurely closed. Access log cho biết request outcome và timing; error log cung cấp thông báo chi tiết. Kết hợp cả hai với request ID/timestamp.

## 5. Kết nối Grafana với Loki

### 5.1. Đăng nhập

Mở `http://localhost:13000`. Đăng nhập bằng:

- Username: admin
- Password: lab-only-change-this

Đây là credential chỉ dùng trong lab. Đổi password nếu giữ môi trường chạy lâu hơn buổi thực hành.

### 5.2. Xác nhận datasource

Trong Grafana, mở Connections hoặc Data sources và chọn Loki. Datasource đã được provision từ file datasource.yml với URL http://loki:3100.

Mở Explore, chọn Loki và chạy:

```logql
{job="nginx", log_type="access"}
```

Nếu chưa có log, tạo request mới, đợi Alloy đọc file và thử lại. Kiểm tra container Alloy/Loki nếu log không xuất hiện.

### 5.3. Xem JSON đã parse

```logql
{job="nginx", log_type="access"} | json
```

Lọc các request có upstream failure attempt:

```logql
{job="nginx", log_type="access"}
| json
| upstream_status=~".*(502|503|504).*"
```

Truy vấn này trả các request có ít nhất một upstream status 502/503/504, kể cả khi status cuối cùng là 200.

### 5.4. Xem error log upstream

```logql
{job="nginx", log_type="error"} |= "upstream"
```

Dùng truy vấn này để xem lỗi kết nối, timeout và peer failure. Có thể bổ sung filter theo chuỗi lỗi cụ thể sau khi quan sát format thực tế.

## 6. Tạo dashboard upstream observability

Tạo dashboard mới trong Grafana: Dashboards → New → New dashboard → Add visualization. Chọn datasource Loki cho từng panel.

### 6.1. Panel 1 — Request volume

Tên panel: **Requests per 5 minutes**.

```logql
sum(count_over_time({job="nginx", log_type="access"}[5m]))
```

Hiển thị dạng Time series hoặc Stat. Query đếm số access log line trong cửa sổ 5 phút.

### 6.2. Panel 2 — Request theo final status

Tên panel: **Requests by final status**.

```logql
sum by (status) (
  count_over_time(
    {job="nginx", log_type="access"} | json [5m]
  )
)
```

Hiển thị dạng Time series với legend theo status. Đây là status cuối client nhận, không phải status của mọi upstream attempt.

### 6.3. Panel 3 — Final 5xx

Tên panel: **Final 5xx responses**.

```logql
sum(
  count_over_time(
    {job="nginx", log_type="access"}
    | json
    | status=~"5.." [5m]
  )
)
```

Panel này cho biết số request kết thúc bằng status 5xx. Nó không phát hiện retry thành công nếu chỉ upstream attempt bị lỗi.

### 6.4. Panel 4 — Requests có upstream failure attempt

Tên panel: **Requests with upstream failure attempt**.

```logql
sum(
  count_over_time(
    {job="nginx", log_type="access"}
    | json
    | upstream_status=~".*(502|503|504).*" [5m]
  )
)
```

Đây là panel quan trọng của bài thực hành. Khi /fault trả 200 từ backup sau khi primary trả 503, panel này vẫn tăng. Giá trị là số request log line có chứa ít nhất một status upstream lỗi, không phải số attempt lỗi chính xác.

### 6.5. Panel 5 — p95 request time

Tên panel: **Nginx p95 request time**. Đặt unit là seconds.

```logql
quantile_over_time(
  0.95,
  {job="nginx", log_type="access"}
  | json
  | unwrap request_time [5m]
)
```

Log format ghi request_time dưới dạng chuỗi số; unwrap chuyển giá trị thành sample số. Nếu parser báo lỗi, mở log line gốc để kiểm tra JSON và field request_time.

### 6.6. Panel 6 — Upstream failure theo peer

Tên panel: **Upstream failures by peer**.

```logql
sum by (upstream_addr) (
  count_over_time(
    {job="nginx", log_type="access"}
    | json
    | upstream_status=~".*(502|503|504).*" [5m]
  )
)
```

upstream_addr có thể chứa nhiều địa chỉ trong một field khi retry. Panel nhóm theo chuỗi peer đã ghi trong request; nếu cần thống kê từng attempt riêng, cần tách danh sách upstream trước khi ingest hoặc phát metric chuyên dụng.

### 6.7. Panel 7 — Nginx upstream error log

Tên panel: **Nginx upstream error log**.

```logql
{job="nginx", log_type="error"} |= "upstream"
```

Dùng visualization Logs, hiển thị timestamp và message. Đây là nơi đọc chi tiết connect refused, timeout hoặc upstream prematurely closed.

### 6.8. Bố trí dashboard

Một bố cục thực dụng:

| Hàng | Panel |
|---|---|
| 1 | Requests per 5 minutes · Final 5xx · Requests with upstream failure attempt |
| 2 | p95 request time · Requests by final status |
| 3 | Upstream failures by peer |
| 4 | Nginx upstream error log |

Đặt dashboard time range là Last 15 minutes trong lab. Bật auto refresh 5s hoặc 10s để thấy request test. Lưu dashboard với tên Nginx Upstream Observability Lab.

## 7. Tạo cảnh báo upstream failure

### 7.1. Vì sao cảnh báo theo upstream_status?

Nếu chỉ alert final 5xx, tình huống primary 503 rồi backup 200 sẽ không kích hoạt cảnh báo. Nhưng lần retry có thể báo hiệu peer không khỏe và làm tăng tail latency/capacity pressure. Alert theo upstream_status giúp phát hiện lỗi sớm.

Nên tách ít nhất hai cảnh báo:

- Upstream failure attempt: phát hiện một peer đã lỗi dù request cuối có thể thành công.
- Final 5xx: phát hiện client request kết thúc bằng lỗi.

### 7.2. Tạo alert rule trong Grafana

Mở Alerting → Alert rules → New alert rule.

Tên: `NginxUpstreamFailureAttempt`.

Chọn Loki datasource và nhập query:

```logql
sum(
  count_over_time(
    {job="nginx", log_type="access"}
    | json
    | upstream_status=~".*(502|503|504).*" [5m]
  )
)
```

Cấu hình cho lab:

- Evaluate every: 1m.
- Pending period: 1m.
- Reduce: Last.
- Threshold: IS ABOVE 0.
- No data: Normal trong lab.
- Summary: Nginx ghi nhận request có upstream failure attempt.
- Description: Kiểm tra upstream_addr, upstream_status, error log và backend log theo request_id. Status cuối có thể vẫn là 200 nếu retry thành công.

Gửi /fault để kích hoạt. Đợi Alloy ingest log và chu kỳ đánh giá alert. Alert rule sẽ chuyển sang Pending/Firing tùy thời gian pending đã đặt.

### 7.3. Alert cho final 5xx

Tạo rule thứ hai tên `NginxFinal5xx` với query:

```logql
sum(
  count_over_time(
    {job="nginx", log_type="access"}
    | json
    | status=~"5.." [5m]
  )
)
```

Đặt threshold theo SLO. Trong lab có thể dùng IS ABOVE 0 và pending 1m. Dừng cả hai backend rồi gọi /ok để tạo final 502 và kiểm tra rule này.

### 7.4. Threshold production

Threshold lab bằng 0 chỉ nhằm chứng minh rule hoạt động. Production nên đặt theo traffic và error budget:

- Số request có upstream failure trong một cửa sổ.
- Tỷ lệ request có upstream failure trên tổng request.
- Số peer lỗi liên tục.
- Final 5xx rate.
- p95/p99 latency vượt SLO.
- Tối thiểu số request để tránh cảnh báo do mẫu quá nhỏ.

Một retry đơn lẻ có thể chỉ cần warning; retry liên tục hoặc nhiều peer cùng lỗi có thể cần page. Định nghĩa severity và pending period theo runbook của service.

### 7.5. Contact point và notification policy

Grafana có thể hiển thị alert state mà chưa gửi thông báo ra ngoài. Muốn gửi email, chat hoặc webhook, cần cấu hình Contact point và Notification policy bằng endpoint/credential được tổ chức phê duyệt. Không đưa webhook token hoặc password vào file lab hay log.

## 8. Kiểm chứng toàn bộ luồng

### 8.1. Kịch bản A — Request thành công

```bash
curl -i http://localhost:18087/ok
```

Mong đợi:

- Client nhận 200.
- Backend role là primary.
- upstream_status có 200.
- Panel final 5xx không tăng.
- Panel upstream failure không tăng.

### 8.2. Kịch bản B — Primary lỗi, backup thành công

```bash
curl -i http://localhost:18087/fault
```

Mong đợi:

- Client nhận 200 từ backup.
- Log ghi upstream_status có 503 và 200.
- Log ghi upstream_addr của primary và backup.
- Panel upstream failure tăng.
- Panel final 5xx không tăng.
- Alert NginxUpstreamFailureAttempt chuyển trạng thái theo rule.

Nếu primary đã bị passive failure đánh dấu unavailable, request tiếp theo có thể đi thẳng tới backup. Chờ fail_timeout hết trước khi lặp lại để tạo attempt 503 mới.

### 8.3. Kịch bản C — Cả hai backend không sẵn sàng

```bash
docker compose stop backend_primary backend_backup
curl -i http://localhost:18087/ok
```

Mong đợi Nginx trả lỗi gateway, thường là 502 khi không kết nối được upstream. Access log ghi final status 502; error log ghi nguyên nhân kết nối hoặc trạng thái không còn peer.

Khởi động lại:

```bash
docker compose start backend_primary backend_backup
```

Đợi backend sẵn sàng rồi gọi /ok. Xác nhận final 5xx không tăng thêm và request thành công trở lại.

### 8.4. Kịch bản D — Backend chậm

```bash
curl -i http://localhost:18087/slow
```

Backend chờ 8 giây, trong khi proxy_read_timeout của lab là 4 giây. Nginx có thể timeout và thử backup theo policy; nếu cả hai attempt không hoàn tất trong budget, client có thể nhận 504. Đối chiếu upstream_response_time, upstream_status và error log.

### 8.5. Đối chiếu request ID

Lấy một request_id từ access log rồi tìm trong backend logs:

```bash
docker compose logs --since=5m backend_primary backend_backup
```

So sánh request ID, role và path. Với /fault, cùng một ID nên xuất hiện ở primary và backup nếu retry đã diễn ra.

## 9. Troubleshooting lab

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Grafana không mở | Container chưa sẵn sàng hoặc port conflict | docker compose ps và logs grafana |
| Loki datasource lỗi | Loki chưa sẵn sàng hoặc URL sai | docker compose logs loki; URL http://loki:3100 |
| Không có log trong Explore | Alloy không đọc file hoặc Loki chưa nhận log | logs alloy/loki; kiểm tra mount và file access.json |
| Access log không parse JSON | log_format sai hoặc file chứa dòng cũ khác schema | jq -c trên logs/access.json |
| Upstream fields là dấu gạch ngang | Request được Nginx xử lý trực tiếp hoặc không proxy | Kiểm tra route /health và location match |
| /fault trả 503 cuối cùng | Retry không bật/peer backup không sẵn sàng | proxy_next_upstream, max_fails, backup state và error log |
| /fault trả 200 nhưng alert không chạy | Alloy chưa ingest hoặc LogQL filter sai | Explore query upstream_status và thời gian đánh giá |
| Final 5xx panel không tăng sau /fault | Hành vi đúng: backup retry đã trả 200 | Xem panel upstream failure attempt |
| 502 không xuất hiện khi dừng backend | Request đi qua cache hoặc backend chưa dừng hết | Kiểm tra container state, access log và upstream fields |
| p95 query báo lỗi | request_time không parse thành số | Kiểm tra JSON field, unwrap request_time |
| Dashboard có nhiều label | Đưa request_id/uri thành stream labels | Chỉ dùng label có cardinality thấp như job/log_type |
| Error log không có request ID | Nginx error log không tự động gắn request ID theo JSON schema | Tương quan bằng timestamp/upstream address; dùng debug/structured error pipeline có kiểm soát nếu cần |
| Backend log không khớp request | Header X-Request-ID không được proxy_set_header | Kiểm tra request header tại backend |
| Alert lặp liên tục | Pending/threshold quá nhạy hoặc primary liên tục lỗi | Điều chỉnh window, threshold, peer health và notification grouping |
| Alloy không đọc file mới | Mount path hoặc file permissions không đúng | Kiểm tra compose volumes và Alloy logs |

### 9.1. Kiểm tra container và file log

```bash
docker compose ps
docker compose logs --tail=100 alloy loki nginx
tail -n 20 logs/access.json
```

### 9.2. Kiểm tra LogQL trực tiếp

Bắt đầu bằng selector đơn giản:

```logql
{job="nginx", log_type="access"}
```

Sau đó mới thêm parser và filter:

```logql
{job="nginx", log_type="access"}
| json
| upstream_status=~".*(502|503|504).*"
```

Nếu selector trả log nhưng parser/filter không trả, kiểm tra tên field và JSON line gốc trước khi sửa alert.

### 9.3. Không biến log thành metric có cardinality cao

Không tạo label từ request_id, user ID, session ID, raw URI có ID động hoặc IP nếu không cần. Các giá trị này nên nằm trong log line và chỉ được parse trong truy vấn. Stream labels nên ổn định và ít giá trị.

## 10. Vận hành và bảo mật khi đưa vào production

### 10.1. Retention và dung lượng

Ước lượng dung lượng theo request rate, bytes/log line, retention và replication. Đặt retention phù hợp chính sách dữ liệu. Theo dõi ingestion rate, disk usage, compaction và dropped entries.

### 10.2. Phân quyền truy cập

Log có thể chứa hostname nội bộ, upstream address và thông tin vận hành. Giới hạn quyền xem theo nhóm, dùng TLS/authentication cho endpoint và không expose Loki/Grafana trực tiếp ra Internet.

### 10.3. Schema evolution

Khi thêm/đổi field, tăng schema_version và cập nhật dashboard/query. Giữ tương thích trong giai đoạn chuyển đổi hoặc cập nhật query để đọc cả schema cũ/mới. Không đổi tên field lặng lẽ khiến alert ngừng hoạt động.

### 10.4. Alert quality

Alert cần gắn với hành động:

- Upstream failure attempt: kiểm tra peer, retry, error log.
- Final 5xx: kiểm tra ảnh hưởng client và backend availability.
- p95/p99 tăng: kiểm tra queue, dependency và capacity.
- Không có log: kiểm tra Nginx, Alloy, Loki và pipeline ingestion.

Cảnh báo pipeline mất log phải được phân biệt với việc dịch vụ không có request. Có thể dùng heartbeat hoặc metric riêng để xác nhận pipeline hoạt động.

### 10.5. Metrics chuyên dụng

Loki query tạo time series từ log, nhưng không thay thế mọi metric. Để quan sát active connections, reading/writing/waiting connections, CPU, memory, file descriptors và queue, bổ sung Nginx stub_status/exporter hoặc NGINX Plus API phù hợp phiên bản. Để đo backend pool/query/dependency, instrument application và database.

### 10.6. Log rotation

Khi rotate access/error log, yêu cầu Nginx mở lại file log theo runbook (ví dụ reopen signal) và xác minh Alloy theo dõi file mới. Kiểm tra không mất log trong lúc rename/reopen. Cách rotate phụ thuộc image, process manager và hệ điều hành.

### 10.7. Dọn lab

Dừng stack:

```bash
docker compose down
```

Nếu muốn xóa cả Loki/Grafana/Alloy volumes của lab:

```bash
docker compose down -v
```

Lệnh có -v xóa dữ liệu lưu trong named volumes của lab. Giữ lại thư mục logs nếu cần làm bằng chứng; chỉ xóa sau khi không còn cần đối chiếu.

## 11. Bài tập vận dụng có đáp án

### Bài 1. Vì sao cần upstream_status khi đã có status?

**Đáp án:** status là kết quả cuối cùng client nhận. upstream_status lưu kết quả các attempt tới backend; nó phát hiện peer lỗi dù retry sau đó thành công.

### Bài 2. Request /fault trả 200 nhưng upstream_status có 503, 200. Có phải log sai không?

**Đáp án:** Không. Primary trả 503, Nginx retry backup và backup trả 200. Hai status mô tả hai attempt của cùng request.

### Bài 3. Có nên log $request_uri trong mọi môi trường?

**Đáp án:** Không nếu query có thể chứa token/PII. Dùng $uri hoặc allowlist/redact query parameter cần thiết.

### Bài 4. Vì sao dùng escape=json?

**Đáp án:** Để escape các ký tự đặc biệt trong giá trị biến và giữ mỗi access log line là JSON hợp lệ.

### Bài 5. Có nên đưa request_id thành Loki stream label?

**Đáp án:** Không. Request ID có cardinality rất cao; giữ trong log line rồi parse khi cần tra cứu.

### Bài 6. Query count_over_time upstream failure đang đếm gì?

**Đáp án:** Số log line/request có ít nhất một upstream status lỗi trong cửa sổ thời gian, không phải số attempt lỗi chính xác.

### Bài 7. Vì sao cần alert final 5xx riêng?

**Đáp án:** Alert upstream failure phát hiện peer lỗi/retry; alert final 5xx đo request thực sự thất bại với client. Hai tín hiệu có ý nghĩa khác nhau.

### Bài 8. Alloy đã chạy nhưng Explore trống. Kiểm tra gì?

**Đáp án:** File mount/path, quyền đọc, Alloy component logs, Loki endpoint và selector labels job/log_type.

### Bài 9. Vì sao error log và access log cần hai stream?

**Đáp án:** Access log có schema request/timing; error log giữ message chẩn đoán native của Nginx. Tách log_type giúp query đúng loại.

### Bài 10. Có thể dùng Loki thay metrics CPU và active connections không?

**Đáp án:** Không. Log-derived series hữu ích cho request events; CPU, connection state và resource saturation cần exporter/metrics chuyên dụng.

### Bài 11. Alert một retry có thể quá nhạy không?

**Đáp án:** Có. Threshold/pending period phải theo traffic, SLO và mức độ nghiêm trọng; lab dùng ngưỡng thấp chỉ để chứng minh rule.

### Bài 12. Vì sao không expose Loki port ra host?

**Đáp án:** Lab không cần truy cập trực tiếp Loki từ host; Grafana và Alloy giao tiếp nội bộ. Điều này giảm bề mặt truy cập không cần thiết.

### Bài 13. Khi nào status upstream là dấu gạch ngang?

**Đáp án:** Request không đi qua upstream, ví dụ endpoint /health được Nginx trả trực tiếp.

### Bài 14. Khi backend container được recreate, tại sao Nginx có thể vẫn dùng IP cũ?

**Đáp án:** Upstream hostname tĩnh thường được resolve khi Nginx nạp config. Nếu IP thay đổi, cần reload hoặc dùng cơ chế DNS động phù hợp phiên bản.

### Bài 15. Dashboard có request count nhưng không có upstream failures. Có nghĩa backend chắc chắn khỏe?

**Đáp án:** Không. Có thể không có request proxy, log parser sai, pipeline ingest thiếu hoặc filter sai. Kiểm tra /fault, raw log và Alloy/Loki.

### Bài 16. Vì sao cần request ID ở cả Nginx và backend?

**Đáp án:** Để nối request client với các lần retry, backend logs và trace; giảm thời gian khoanh vùng lỗi.

### Bài 17. Nên dùng cùng một dashboard threshold cho mọi service?

**Đáp án:** Không. Request volume, latency SLO, retry policy và error budget khác nhau. Chọn threshold theo service.

### Bài 18. Alert đang Firing nhưng không nhận email/chat. Nguyên nhân?

**Đáp án:** Alert rule có thể đã đánh giá đúng nhưng chưa có contact point hoặc notification policy phù hợp. Kiểm tra routing và delivery logs.

## 12. Checklist hoàn thành lab

### Nginx structured logging

- [ ] Access log là JSON hợp lệ, một request mỗi dòng.
- [ ] Có schema_version, time và request_id.
- [ ] Có host, method, uri và final status.
- [ ] Có upstream_addr và upstream_status.
- [ ] Có request_time và upstream timing.
- [ ] Không ghi query string, Authorization, cookie hoặc body nhạy cảm.
- [ ] Backend nhận và ghi cùng X-Request-ID.

### Log pipeline

- [ ] Docker Compose khởi động Nginx, primary, backup, Loki, Alloy và Grafana.
- [ ] Alloy tail access.json và error.log.
- [ ] Loki nhận được cả hai log_type.
- [ ] Grafana datasource Loki hoạt động.
- [ ] Request log xuất hiện trong Explore.

### Dashboard và alert

- [ ] Có request volume và request theo final status.
- [ ] Có final 5xx.
- [ ] Có request chứa upstream failure attempt.
- [ ] Có p95 request_time.
- [ ] Có upstream failure theo peer và error log panel.
- [ ] Alert upstream failure kích hoạt với /fault.
- [ ] Alert final 5xx kích hoạt khi cả hai backend ngừng.
- [ ] Hiểu khác biệt giữa số request lỗi attempt và số attempt lỗi.

### Vận hành

- [ ] Không publish Loki/Alloy ra host nếu không cần.
- [ ] Password lab không được dùng ở production.
- [ ] Có retention, access control và log redaction policy.
- [ ] Có kế hoạch schema evolution và log rotation.
- [ ] Có metrics chuyên dụng cho connection/resource/backend saturation.
- [ ] Đã dọn stack/volume khi hoàn tất nếu không cần giữ dữ liệu.

## 13. Tổng kết

Một hệ thống reverse proxy cần quan sát được cả kết quả cuối cùng mà client nhận và các lần Nginx thử upstream. Structured access log với request ID, upstream_addr/status và timing là nền tảng để nối request qua Nginx và backend. Dùng $uri thay vì ghi toàn bộ request giúp tránh đưa query string nhạy cảm vào log.

Trong lab, Grafana Alloy đọc access JSON và error log, Loki lưu trữ, Grafana truy vấn và tạo dashboard/alert. Panel final 5xx cho biết request thất bại với client; panel upstream failure attempt phát hiện primary trả 503 dù backup retry thành công và client nhận 200. Đây là khác biệt cốt lõi khi giám sát hệ thống có retry/failover.

Log-derived metrics hữu ích cho request events nhưng không thay thế metrics chuyên dụng cho active connections, CPU, queue, database pool hoặc dependency latency. Production cần retention, phân quyền, authentication, schema evolution, log rotation và contact point được phê duyệt. Alert threshold phải gắn với SLO/error budget và có runbook hành động.

## Tài liệu tham khảo

- [NGINX — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html)
- [NGINX — Embedded Variables](https://nginx.org/en/docs/varindex.html)
- [NGINX — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [NGINX — proxy_next_upstream](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_next_upstream)
- [Grafana Alloy — loki.source.file](https://grafana.com/docs/alloy/latest/reference/components/loki/loki.source.file/)
- [Grafana Alloy — loki.write](https://grafana.com/docs/alloy/latest/reference/components/loki/loki.write/)
- [Grafana Loki — LogQL](https://grafana.com/docs/loki/latest/query/)
- [Grafana — Loki data source](https://grafana.com/docs/grafana/latest/datasources/loki/)
- [Grafana — Alerting](https://grafana.com/docs/grafana/latest/alerting/)
- [Docker Compose — Get started](https://docs.docker.com/compose/gettingstarted/)
