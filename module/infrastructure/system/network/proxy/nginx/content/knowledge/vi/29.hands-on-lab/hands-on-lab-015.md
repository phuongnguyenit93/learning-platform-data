# Thiết kế cấu hình tổng hợp cùng báo cáo kiểm chứng và runbook xử lý sự cố

## 1. Mục tiêu và phạm vi

Trong module **NETWORK_PROXY_NGINX**, Nginx đảm nhiệm web server và reverse proxy cho nhiều ứng dụng. Một cấu hình vận hành tốt cần kết hợp virtual host, location, upstream, cân bằng tải và TLS/HTTPS; đồng thời kiểm soát cache, WebSocket, gRPC, truy cập, giới hạn lưu lượng, logging và khả năng chẩn đoán lỗi trước backend.

Bài thực hành này yêu cầu người học thiết kế một cấu hình tổng hợp, xác định các giả định triển khai, kiểm tra cấu hình và đường đi của request, ghi nhận bằng chứng vào báo cáo kiểm chứng, rồi xây dựng runbook xử lý sự cố. Kết quả cần đủ rõ để một kỹ sư khác có thể review, triển khai theo change window và khôi phục nếu kiểm thử sau triển khai không đạt.

Phạm vi gồm:

- Một Nginx gateway phục vụ nhiều hostname.
- HTTPS tại edge và TLS riêng tới gRPC upstream.
- HTTP reverse proxy với upstream nhiều replica.
- WebSocket proxying.
- gRPC proxying qua HTTP/2.
- Cache có chọn lọc cho dữ liệu công khai.
- Kiểm soát truy cập bằng allow/deny và auth_request.
- Rate limiting và connection limiting.
- Access log có request ID và upstream timings.
- Kiểm tra cấu hình, kiểm thử chức năng, bảo mật, hiệu năng và khả năng phục hồi.
- Báo cáo bằng chứng, quyết định go/no-go và runbook cho các tình huống phổ biến.

Bài không giả định các địa chỉ IP, hostname, certificate, CIDR hay ngưỡng hiệu năng ví dụ có thể dùng nguyên trạng trong production. Trước khi áp dụng, thay bằng thông tin đã được chủ hệ thống xác nhận.

Sau bài học, người học có thể:

1. Chuyển yêu cầu dịch vụ thành sơ đồ request flow và bảng ánh xạ hostname/path/upstream.
2. Viết cấu hình Nginx tích hợp và giải thích các directive quan trọng.
3. Chọn chính sách cân bằng tải, timeout, buffering, cache và retry phù hợp.
4. Đặt trust boundary cho forwarded headers và real client IP.
5. Kiểm tra TLS ở cả client-to-Nginx và Nginx-to-upstream.
6. Thiết kế kiểm thử dương, âm, tải và phục hồi có kết quả mong đợi.
7. Thu thập request ID, status, upstream address và timing để chứng minh hành vi.
8. Viết báo cáo kiểm chứng có bằng chứng, sai lệch và quyết định phát hành.
9. Thực hiện runbook cho 4xx/5xx, TLS, DNS, backend, cache và quá tải.
10. Rollback có kiểm soát và xác nhận dịch vụ đã phục hồi.

## 2. Bối cảnh triển khai và giả định

### 2.1. Hệ thống mẫu

Giả sử tổ chức vận hành các hostname sau:

| Hostname | Chức năng | Kiểu upstream | Chính sách chính |
| --- | --- | --- | --- |
| www.example.test | Web frontend và static assets | HTTP application pool | HTTPS, static cache |
| api.example.test | REST API | Nhiều HTTP replicas | Rate limit, request ID, cache công khai có chọn lọc |
| admin.example.test | Giao diện quản trị | Admin application | Allowlist mạng và auth_request |
| ws.example.test | WebSocket endpoint | WebSocket service | Upgrade headers, timeout dài |
| grpc.example.test | gRPC API | gRPC service qua TLS | HTTP/2, certificate verification |

Các hostname dùng domain .test để tránh nhầm với domain public. Dải 10.20.0.0/16 là mạng ví dụ cho load balancer nội bộ và mạng quản trị. Những địa chỉ upstream 10.20.x.x trong cấu hình là placeholder.

### 2.2. Sơ đồ request flow

```text
                       Client / API Consumer
                                |
                         HTTPS / HTTP/2
                                |
                                v
                    +-----------------------+
                    |       NGINX EDGE      |
                    |                       |
                    | TLS / SNI / vhosts    |
                    | locations / policies  |
                    | rate / access control |
                    | cache / access logs   |
                    +-----------+-----------+
                                |
           +--------------------+--------------------+
           |                    |                    |
           v                    v                    v
     www.example.test     api.example.test     admin.example.test
           |                    |                    |
           v                    v                    v
      app_backend          api_backend          auth_backend
      static files         API replicas         admin_backend

           +--------------------+--------------------+
                                |
                  +-------------+-------------+
                  |                           |
                  v                           v
            ws.example.test             grpc.example.test
                  |                           |
                  v                           v
             ws_backend                 grpcs://grpc_backend
                                              |
                                        Internal CA
```

Request HTTP thông thường đi qua các bước:

1. Client phân giải hostname và kết nối tới listener Nginx.
2. TLS SNI giúp Nginx chọn virtual host/certificate khi dùng HTTPS.
3. Host và URI quyết định server block và location.
4. Nginx áp dụng access control, rate limit, cache policy và request size limit.
5. Nếu cần proxy, Nginx chọn peer trong upstream group.
6. Nginx truyền Host, forwarded headers và request ID tới backend.
7. Backend xử lý request và trả response.
8. Nginx ghi status, upstream address, timing và request ID vào access log.
9. Metrics/logs/traces được đối chiếu để xác nhận kết quả.

gRPC dùng HTTP/2 ở phía client và giao thức gRPC tới upstream. WebSocket bắt đầu bằng HTTP handshake rồi nâng cấp kết nối. Vì vậy không thể áp dụng cùng một bộ proxy directives cho mọi loại traffic.

### 2.3. Bảng quyết định thiết kế

| Chủ đề | Quyết định mẫu | Lý do và điều kiện |
| --- | --- | --- |
| TLS edge | TLS 1.2/1.3, certificate có SAN cho hostname được phục vụ | Client xác minh đúng hostname và chain |
| HTTP redirect | Hostname hợp lệ trên port 80 redirect sang HTTPS | Không tạo redirect dựa trên Host không được kiểm soát |
| HTTP upstream | least_conn cho API có request duration khác nhau | Phân phối theo số connection đang hoạt động |
| Retry | Chỉ retry lỗi kết nối/timeout và status được cho phép | Tránh retry vô điều kiện với thao tác ghi |
| Request ID | Nginx tạo $request_id, ghi log và gửi upstream | Correlate request qua nhiều lớp |
| Forwarded IP | Chỉ tin CIDR của load balancer đã xác nhận | Ngăn client giả mạo X-Forwarded-For |
| Cache | Chỉ endpoint GET/HEAD công khai, bỏ qua request có Authorization/Cookie | Giảm nguy cơ cache dữ liệu riêng tư |
| Admin | Allowlist mạng kết hợp auth_request | Kiểm soát lớp mạng và danh tính |
| Rate limit | Theo client IP đã xác thực qua trusted proxy chain | Giảm burst và bảo vệ backend |
| WebSocket | Upgrade headers và timeout riêng | Hỗ trợ kết nối dài |
| gRPC | HTTP/2 edge và TLS verification tới backend | Bảo vệ metadata và payload trên chặng nội bộ |
| Logging | JSON access log có status và upstream timings | Dễ tìm kiếm, so sánh và cảnh báo |

Các quyết định này là baseline để thực hành. Sản phẩm thực tế cần chọn theo traffic pattern, SLA, threat model và khả năng của Nginx edition/version.

## 3. Chuẩn bị trước khi viết cấu hình

### 3.1. Thu thập thông tin bắt buộc

Không viết cấu hình cuối cùng khi chưa xác nhận:

- Hostname và DNS record cho từng virtual host.
- Listener IP/port và load balancer đứng trước Nginx nếu có.
- CIDR chính xác của proxy/load balancer được tin cậy.
- Backend address, port, protocol và health endpoint.
- Certificate full chain, private key, SAN và ngày hết hạn.
- CA bundle dùng để xác minh TLS upstream.
- API route nào được cache và dữ liệu nào có tính cá nhân hóa.
- Admin network allowlist và auth service contract.
- WebSocket path, ping interval và thời gian idle dự kiến.
- gRPC service name, method, deadline và streaming behavior.
- Giới hạn request body, concurrency và rate phù hợp với ứng dụng.
- Log destination, retention, access control và masking policy.
- Metrics, alert thresholds, dashboard và người trực on-call.
- Config owner, approver, change window và rollback revision.

### 3.2. Kiểm tra binary và module

```bash
nginx -v
nginx -V 2>&1
```

Xác nhận phiên bản, configure arguments và module có trong build. Cấu hình mẫu bên dưới dùng directive http2 on;, có trong Nginx từ nhánh 1.25.1 trở lên. Nếu dùng phiên bản cũ, phải điều chỉnh cú pháp HTTP/2 theo tài liệu của chính phiên bản đó và test trên staging.

Kiểm tra các module cần thiết:

- HTTP SSL module cho HTTPS.
- HTTP proxy module cho HTTP upstream.
- HTTP real IP module nếu nhận traffic qua trusted load balancer.
- HTTP auth_request module cho subrequest xác thực.
- HTTP limit_req và limit_conn modules.
- HTTP cache support.
- HTTP/2 và gRPC module.
- Stub status module nếu dùng endpoint trạng thái tích hợp.

Không suy luận module đã có chỉ vì file config chứa directive. nginx -V và nginx -t trên đúng binary sẽ xác nhận build và khả năng nạp cấu hình.

### 3.3. Quy ước thay placeholder

Các giá trị mẫu:

| Placeholder | Giá trị ví dụ | Thay bằng |
| --- | --- | --- |
| 10.20.0.0/16 | Trusted load balancer/admin CIDR | CIDR thực tế được phê duyệt |
| 10.20.1.11:8080 | API replica A | Backend IP/port thực tế |
| 10.20.1.12:8080 | API replica B | Backend IP/port thực tế |
| 10.20.2.11:8080 | Web application | Backend thực tế |
| 10.20.3.11:8080 | WebSocket service | Backend thực tế |
| 10.20.4.11:8080 | Auth service | Backend thực tế |
| 10.20.5.11:50051 | gRPC service | Backend thực tế |
| 10.20.6.11:8080 | Admin application | Backend thực tế |
| /etc/nginx/tls/... | Certificate/key | Secret mount path thực tế |
| /etc/nginx/ca/internal-ca.pem | Internal CA | CA bundle được quản lý |

Dải ví dụ không đại diện cho mạng thật. Không thay trusted CIDR bằng 0.0.0.0/0; điều đó sẽ khiến mọi client có thể giả mạo forwarded address.

## 4. Cấu hình Nginx tổng hợp

### 4.1. Cấu trúc file

Ví dụ dùng một file cấu hình chính để người học nhìn được toàn bộ request path:

```text
/etc/nginx/
├── nginx.conf
├── tls/
│   ├── example.fullchain.pem
│   └── example.key
├── ca/
│   └── internal-ca.pem
├── logs/
└── cache/
    └── public/
```

Trong production, certificate/private key/CA nên được mount từ secret manager hoặc cơ chế quản lý secret của nền tảng. Private key cần quyền đọc giới hạn cho master process/user phù hợp. Không commit private key vào source repository.

Thư mục cache gốc phải tồn tại và writable bởi worker user của Nginx trước khi nạp cấu hình. Tạo thư mục theo ownership/security policy của hệ điều hành; không cấp quyền ghi rộng cho mọi user.

### 4.2. Phần main, events và http

Cấu hình sau là một baseline tích hợp. Thay địa chỉ, hostname, certificate và ngưỡng trước khi triển khai.

```nginx
worker_processes auto;
pid /run/nginx.pid;
error_log /var/log/nginx/error.log warn;

events {
    worker_connections 4096;
}

http {
    include       /etc/nginx/mime.types;
    default_type  application/octet-stream;

    server_tokens off;
    sendfile on;
    tcp_nopush on;
    keepalive_timeout 65s;

    client_header_timeout 15s;
    client_body_timeout 30s;
    send_timeout 30s;
    client_max_body_size 20m;

    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_session_cache shared:TLS:20m;
    ssl_session_timeout 1d;

    log_format access_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"server_name":"$server_name",'
          '"host":"$host",'
          '"remote_addr":"$remote_addr",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":$status,'
          '"request_length":$request_length,'
          '"bytes_sent":$bytes_sent,'
          '"request_time":$request_time,'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_connect_time":"$upstream_connect_time",'
          '"upstream_header_time":"$upstream_header_time",'
          '"upstream_response_time":"$upstream_response_time"'
        '}';

    access_log /var/log/nginx/access.log access_json;

    # Trust only the actual load balancer/proxy CIDRs.
    set_real_ip_from 10.20.0.0/16;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    map $http_authorization $has_authorization {
        default 1;
        ''      0;
    }

    map $http_cookie $has_cookie {
        default 1;
        ''      0;
    }

    map "$has_authorization:$has_cookie" $skip_public_cache {
        default 1;
        "0:0"   0;
    }

    map $request_method $skip_cache_method {
        default 1;
        GET     0;
        HEAD    0;
    }

    limit_req_zone $binary_remote_addr
        zone=api_per_ip:20m rate=10r/s;

    limit_conn_zone $binary_remote_addr
        zone=addr_conn:10m;

    limit_req_status 429;
    limit_conn_status 429;

    proxy_cache_path /var/cache/nginx/public
        levels=1:2
        keys_zone=public_cache:20m
        max_size=2g
        inactive=60m;

    upstream app_backend {
        least_conn;
        server 10.20.1.11:8080 max_fails=3 fail_timeout=10s;
        server 10.20.1.12:8080 max_fails=3 fail_timeout=10s;
        keepalive 32;
    }

    upstream web_backend {
        server 10.20.2.11:8080;
        keepalive 16;
    }

    upstream websocket_backend {
        server 10.20.3.11:8080;
    }

    upstream auth_backend {
        server 10.20.4.11:8080;
        keepalive 8;
    }

    upstream admin_backend {
        server 10.20.6.11:8080;
        keepalive 8;
    }

    upstream grpc_backend {
        server 10.20.5.11:50051;
    }

    # Unknown HTTP hostnames are not routed to an application.
    server {
        listen 80 default_server;
        server_name _;
        return 444;
    }

    # Unknown HTTPS hostnames complete TLS with the default certificate,
    # then close without routing to an application.
    server {
        listen 443 ssl default_server;
        http2 on;
        server_name _;

        ssl_certificate     /etc/nginx/tls/example.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/example.key;

        return 444;
    }

    # Only explicitly listed names receive the HTTPS redirect.
    server {
        listen 80;
        server_name
            www.example.test
            api.example.test
            admin.example.test
            ws.example.test
            grpc.example.test;

        return 308 https://$host$request_uri;
    }

    # Web frontend.
    server {
        listen 443 ssl;
        http2 on;
        server_name www.example.test;

        ssl_certificate     /etc/nginx/tls/example.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/example.key;

        add_header X-Request-ID $request_id always;
        add_header X-Content-Type-Options nosniff always;

        location /assets/ {
            root /srv/www;
            expires 7d;
            add_header Cache-Control "public, max-age=604800" always;
            add_header X-Request-ID $request_id always;
            add_header X-Content-Type-Options nosniff always;
        }

        location / {
            proxy_pass http://web_backend;
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            proxy_connect_timeout 3s;
            proxy_send_timeout 30s;
            proxy_read_timeout 60s;
        }
    }

    # REST API. The public catalog path is the only cacheable route.
    server {
        listen 443 ssl;
        http2 on;
        server_name api.example.test;

        ssl_certificate     /etc/nginx/tls/example.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/example.key;

        add_header X-Request-ID $request_id always;

        location = /healthz {
            access_log off;
            default_type text/plain;
            return 200 "api-edge-ok\n";
        }

        location /v1/public/catalog/ {
            limit_req zone=api_per_ip burst=20 nodelay;
            limit_conn addr_conn 20;

            proxy_pass http://app_backend;
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            proxy_connect_timeout 3s;
            proxy_send_timeout 30s;
            proxy_read_timeout 60s;

            proxy_cache public_cache;
            proxy_cache_methods GET HEAD;
            proxy_cache_key "$scheme$request_method$host$request_uri";
            proxy_cache_valid 200 5m;
            proxy_cache_lock on;
            proxy_cache_revalidate on;
            proxy_cache_bypass $skip_public_cache $skip_cache_method;
            proxy_no_cache $skip_public_cache $skip_cache_method $upstream_http_set_cookie;

            add_header X-Cache-Status $upstream_cache_status always;
            add_header X-Request-ID $request_id always;
        }

        location /v1/ {
            limit_req zone=api_per_ip burst=20 nodelay;
            limit_conn addr_conn 20;

            proxy_pass http://app_backend;
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            proxy_connect_timeout 3s;
            proxy_send_timeout 30s;
            proxy_read_timeout 60s;

            proxy_next_upstream error timeout http_502 http_503;
            proxy_next_upstream_tries 2;
        }

        location / {
            return 404;
        }
    }

    # Administrative application: network allowlist and identity check.
    server {
        listen 443 ssl;
        http2 on;
        server_name admin.example.test;

        ssl_certificate     /etc/nginx/tls/example.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/example.key;

        add_header X-Request-ID $request_id always;

        location = /_auth {
            internal;
            proxy_pass http://auth_backend/verify;
            proxy_pass_request_body off;
            proxy_set_header Content-Length "";

            proxy_set_header X-Original-URI $request_uri;
            proxy_set_header X-Original-Method $request_method;
            proxy_set_header X-Request-ID $request_id;
            proxy_set_header X-Real-IP $remote_addr;
        }

        location / {
            allow 10.20.0.0/16;
            deny all;

            auth_request /_auth;

            proxy_pass http://admin_backend;
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            proxy_connect_timeout 3s;
            proxy_read_timeout 60s;
        }
    }

    # WebSocket service.
    server {
        listen 443 ssl;
        http2 on;
        server_name ws.example.test;

        ssl_certificate     /etc/nginx/tls/example.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/example.key;

        add_header X-Request-ID $request_id always;

        location /ws/ {
            proxy_pass http://websocket_backend;
            proxy_http_version 1.1;

            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;

            proxy_buffering off;
            proxy_read_timeout 1h;
            proxy_send_timeout 1h;
        }

        location / {
            return 404;
        }
    }

    # gRPC service. Client-to-edge uses HTTP/2; edge-to-backend uses TLS.
    server {
        listen 443 ssl;
        http2 on;
        server_name grpc.example.test;

        ssl_certificate     /etc/nginx/tls/example.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/example.key;

        add_header X-Request-ID $request_id always;

        location / {
            grpc_pass grpcs://grpc_backend;

            grpc_set_header Host grpc.internal;
            grpc_set_header X-Request-ID $request_id;
            grpc_set_header X-Forwarded-For $remote_addr;
            grpc_set_header X-Forwarded-Proto $scheme;

            grpc_connect_timeout 3s;
            grpc_send_timeout 60s;
            grpc_read_timeout 60s;

            grpc_ssl_server_name on;
            grpc_ssl_name grpc.internal;
            grpc_ssl_verify on;
            grpc_ssl_verify_depth 3;
            grpc_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;
        }
    }
}
```

### 4.3. Giải thích cấu hình chung

**Process và connection**

- worker_processes auto chọn số worker theo CPU được Nginx nhận diện.
- worker_connections là giới hạn connection mỗi worker, không phải số request đồng thời tuyệt đối. File descriptor, memory, upstream connection và OS limit vẫn giới hạn capacity.
- keepalive_timeout điều khiển thời gian giữ client connection idle.
- client_header_timeout, client_body_timeout và send_timeout là timeout theo khoảng I/O; không phải tổng deadline cho toàn bộ request.

**TLS**

- ssl_protocols giới hạn protocol được chấp nhận.
- ssl_certificate cần chain phù hợp với hostname.
- ssl_certificate_key phải khớp certificate và được bảo vệ.
- Certificate SAN phải bao phủ các hostname được phục vụ.
- Certificate edge và CA dùng để xác minh gRPC upstream là hai mục đích khác nhau.

**Real IP và trust boundary**

set_real_ip_from chỉ khai báo CIDR proxy được tin cậy. Nginx chỉ xử lý forwarded address từ các peer thuộc CIDR này. Phải thay dải mẫu bằng địa chỉ của load balancer thực tế. Nếu client kết nối trực tiếp, không bật trust cho mọi nguồn.

Cấu hình mẫu ghi đè X-Forwarded-For bằng $remote_addr sau real-IP processing. Cách này chuyển một địa chỉ client đã được Nginx xác minh tới backend và loại bỏ chuỗi do client tự gửi. Nếu hệ thống cần giữ cả proxy chain, phải xác định trusted hop và cách parse chain ở từng lớp; không chuyển tiếp một chuỗi không được kiểm chứng rồi xem nó là dữ liệu tin cậy.

**Map và cache bypass**

Các map đánh dấu request có Authorization hoặc Cookie để bỏ qua cache. Map method chỉ cho GET/HEAD đi vào cache. Đây là lớp bảo vệ bổ sung; route cache vẫn phải được thiết kế cho dữ liệu công khai, không chứa nội dung theo user hoặc tenant.

**Rate limit**

limit_req_zone tạo shared-memory zone theo client IP đã được xác minh. rate=10r/s và burst=20 là giá trị mẫu, cần đo tải thực và đánh giá NAT/shared IP. limit_conn giới hạn số connection cùng key; không nên áp dụng máy móc cho endpoint streaming hoặc WebSocket.

**Access log**

escape=json escape dữ liệu để log có thể được ingest như JSON. $uri được chọn thay cho $request_uri để tránh ghi query string có thể chứa token hoặc dữ liệu nhạy cảm. Log vẫn có thể chứa địa chỉ IP và metadata nhạy cảm; cần retention, access control và masking policy.

### 4.4. Upstream và cân bằng tải

Trong cấu hình mẫu, app_backend có hai peer và dùng least_conn. Nginx Open Source mặc định dùng round robin nếu không khai báo thuật toán khác. Các lựa chọn phổ biến:

| Thuật toán | Khi phù hợp | Điểm cần cân nhắc |
| --- | --- | --- |
| Round robin | Request duration và capacity tương đối đồng đều | Đơn giản, phân phối theo lượt |
| least_conn | Request có thời gian xử lý khác nhau | Phân phối theo connection đang hoạt động |
| ip_hash | Cần affinity đơn giản theo client IP | NAT có thể gom nhiều user vào một peer |
| hash | Cần consistent mapping theo key ứng dụng | Key và membership change ảnh hưởng phân phối |

max_fails và fail_timeout hỗ trợ passive failure handling theo request. Chúng không thay thế active health check. Với Nginx Open Source, health check chủ động nâng cao có thể cần giải pháp bên ngoài; tính năng còn phụ thuộc edition/version.

keepalive 32 giữ số upstream idle connection trong cache của mỗi worker. Tổng số idle connection trên toàn instance có thể lớn hơn con số này khi có nhiều worker.

### 4.5. Retry và tính idempotent

proxy_next_upstream trong API cho phép thử peer khác khi gặp một số lỗi. Không thêm non_idempotent một cách tùy tiện. Retry một thao tác ghi có thể tạo hiệu ứng lặp nếu backend đã commit nhưng response bị mất. Với POST/PUT hoặc thao tác thanh toán/tạo tài nguyên, cần idempotency key và logic deduplication ở application.

### 4.6. Cache và quyền riêng tư

Cache chỉ được bật ở /v1/public/catalog/. Các request có Authorization, Cookie hoặc method ngoài GET/HEAD sẽ bypass và không ghi cache. Cần kiểm tra thêm:

- Response không chứa dữ liệu user-specific.
- Cache key bao gồm mọi biến làm thay đổi representation.
- Vary và response headers được application thiết kế đúng.
- Không cache response có Set-Cookie hoặc policy cấm cache.
- Không bật proxy_ignore_headers để ép cache trái với policy.
- Có cách purge/invalidate được kiểm soát nếu dữ liệu thay đổi.

X-Cache-Status giúp quan sát MISS/HIT/BYPASS/EXPIRED/STALE. Không xem HIT là bằng chứng response đúng; phải test nội dung và isolation giữa người dùng.

### 4.7. Authentication và allowlist

Admin location kết hợp allow/deny với auth_request:

- CIDR allowlist giới hạn nguồn mạng.
- Auth subrequest hỏi auth service trước khi chuyển tới admin backend.
- internal ngăn client gọi trực tiếp endpoint /_auth.
- Body request không được gửi tới auth service.
- Original URI, method, request ID và client IP được truyền để auth service quyết định.

Auth service cần có contract rõ: 2xx cho phép, 401/403 từ chối; lỗi kết nối hoặc status bất thường phải được giám sát như lỗi dependency. Kiểm tra module auth_request trong build.

### 4.8. WebSocket và gRPC

WebSocket cần Upgrade và Connection headers, HTTP/1.1 tới backend và timeout phù hợp. Ứng dụng nên gửi ping/pong để phát hiện kết nối chết. proxy_read_timeout 1h là ví dụ, không phải yêu cầu giữ mọi socket vô hạn.

Cấu hình này dùng handshake WebSocket kiểu RFC 6455 qua HTTP/1.1 tới Nginx. Kiểm thử client bằng HTTP/1.1 upgrade; không suy luận rằng việc bật HTTP/2 cho virtual host tự động hỗ trợ WebSocket extended CONNECT.

gRPC cần HTTP/2 ở phía client và grpc_pass tới upstream. Trong ví dụ, grpcs:// dùng TLS tới backend; Nginx xác minh certificate bằng internal CA và server name grpc.internal. Các timeout gRPC cũng là khoảng giữa các lần I/O, không thay thế deadline của RPC client. Application phải đặt deadline và xử lý cancellation đúng.

## 5. Kiểm tra cấu hình trước khi phát hành

### 5.1. Kiểm tra đúng binary và file config

```bash
command -v nginx
nginx -v
nginx -V 2>&1
ps -eo pid,ppid,user,args | grep '[n]ginx'
systemctl cat nginx
```

Đối chiếu executable, tham số -c, prefix -p, PID file và service unit. Nếu Nginx chạy trong container, thực hiện kiểm tra trong đúng container/image đang phục vụ traffic.

### 5.2. Syntax test và effective config

```bash
sudo nginx -t -c /etc/nginx/nginx.conf
sudo nginx -T -c /etc/nginx/nginx.conf > /secure/path/nginx-effective-config.txt
```

- nginx -t kiểm tra cú pháp và khả năng mở các file được tham chiếu.
- nginx -T in cấu hình chính cùng các file include.
- Output nginx -T có thể chứa nội bộ/secret; lưu trong nơi có quyền truy cập hạn chế và redact trước khi chia sẻ.
- Syntax pass không chứng minh DNS, certificate, route, backend hay policy runtime hoạt động.

### 5.3. Kiểm tra cấu hình bằng checklist

- [ ] Tất cả hostname nằm trong server_name đúng.
- [ ] Default server không route nhầm vào ứng dụng.
- [ ] Mỗi location có proxy_pass/grpc_pass/root/return đúng.
- [ ] Không có location regex bắt nhầm route.
- [ ] URI sau proxy_pass đúng với API contract.
- [ ] Upstream peer/port có thể truy cập từ Nginx.
- [ ] Keepalive và proxy HTTP version tương thích.
- [ ] Forwarded headers không tin dữ liệu từ client tùy ý.
- [ ] Trusted proxy CIDR chính xác.
- [ ] Certificate có SAN, chain và private key khớp.
- [ ] gRPC upstream CA/SNI/hostname verification đúng.
- [ ] Cache chỉ áp dụng cho route công khai đã được duyệt.
- [ ] Auth/rate limit/allowlist đặt ở đúng location.
- [ ] Timeout, body size và buffer phù hợp với workload.
- [ ] Access/error log có đủ trường chẩn đoán và không ghi secret.
- [ ] Không còn placeholder 10.20.x.x, .test hoặc đường dẫn certificate mẫu trong config production.

### 5.4. Kiểm tra DNS và socket upstream

```bash
getent hosts app-backend.internal
nc -vz 10.20.1.11 8080
nc -vz 10.20.1.12 8080
nc -vz 10.20.5.11 50051
```

Chạy từ host/container/network namespace của Nginx. DNS resolve trên laptop quản trị không chứng minh Nginx resolve cùng kết quả. TCP connect thành công cũng chưa chứng minh HTTP/gRPC application khỏe; cần gọi endpoint/protocol thực tế.

### 5.5. Kiểm tra certificate và TLS

```bash
openssl x509 -in /etc/nginx/tls/example.fullchain.pem -noout -subject -issuer -dates -ext subjectAltName
openssl pkey -in /etc/nginx/tls/example.key -check -noout
openssl s_client -connect 203.0.113.10:443 -servername api.example.test -alpn h2
```

Kiểm tra hostname, ngày hiệu lực, issuer, SAN, chain và ALPN. 203.0.113.10 chỉ là địa chỉ tài liệu; thay bằng IP staging/production đã xác nhận. Không in private key vào terminal log hoặc ticket.

### 5.6. So sánh cấu hình trước và sau

Lưu:

- Config revision/hash.
- Output nginx -V.
- Effective config đã redact.
- Certificate serial/expiry, không lưu private key trong report.
- Upstream inventory.
- DNS answers.
- Test results.
- Thay đổi so với revision đang chạy.

Mỗi thay đổi nên có owner, reviewer, thời điểm, phạm vi rollout và rollback revision.

## 6. Bộ kiểm thử nghiệm thu

### 6.1. Quy ước kiểm thử

Mỗi test case cần có:

- ID test.
- Môi trường và build/config revision.
- Điều kiện trước test.
- Request/command đã chạy.
- Kết quả mong đợi.
- Kết quả thực tế.
- Request ID hoặc evidence link.
- PASS/FAIL/BLOCKED.
- Người thực hiện và thời gian.

Không đánh dấu PASS chỉ vì lệnh exit code 0. Phải đối chiếu status, header, body, upstream và log với expected result.

### 6.2. Kiểm thử virtual host và HTTPS

```bash
curl --resolve www.example.test:443:203.0.113.10 \
  --cacert /etc/nginx/ca/public-root.pem \
  -sS -D - https://www.example.test/

curl --resolve api.example.test:443:203.0.113.10 \
  --cacert /etc/nginx/ca/public-root.pem \
  -sS -D - https://api.example.test/healthz

curl --resolve api.example.test:80:203.0.113.10 \
  -sS -D - http://api.example.test/v1/status
```

Kết quả cần xác nhận:

- HTTPS tới đúng hostname trả certificate hợp lệ.
- X-Request-ID có mặt.
- API health route trả status/body đúng.
- HTTP hostname đã khai báo redirect 308 tới HTTPS.
- Hostname không khai báo không bị route tới application.
- TLS client thương lượng protocol được policy cho phép.

### 6.3. Kiểm thử upstream và load balancing

Gửi đủ request để quan sát nhiều peer:

```bash
for i in 1 2 3 4 5 6 7 8 9 10; do
  curl --resolve api.example.test:443:203.0.113.10 \
    --cacert /etc/nginx/ca/public-root.pem \
    -sS -o /dev/null \
    -w '%{http_code} %{time_total}\n' \
    https://api.example.test/v1/items
done
```

Đối chiếu access log upstream_addr và upstream_response_time. Với least_conn, không kỳ vọng thứ tự peer xen kẽ cứng. Xác nhận tất cả peer dự kiến đều nhận traffic trong điều kiện test thích hợp.

### 6.4. Kiểm thử cache

Gọi cùng endpoint công khai nhiều lần:

```bash
curl --resolve api.example.test:443:203.0.113.10 \
  --cacert /etc/nginx/ca/public-root.pem \
  -sS -D - https://api.example.test/v1/public/catalog/items

curl --resolve api.example.test:443:203.0.113.10 \
  --cacert /etc/nginx/ca/public-root.pem \
  -sS -D - https://api.example.test/v1/public/catalog/items
```

Kỳ vọng lần đầu thường là MISS và lần sau có thể HIT nếu backend response cho phép cache. Kiểm tra thêm:

- Có Authorization: BYPASS.
- Có Cookie: BYPASS.
- Method POST: BYPASS.
- Response có dữ liệu user-specific: không cache.
- Cache hết hạn: EXPIRED/MISS theo policy.
- Cache backend lỗi: stale behavior chỉ xảy ra nếu policy đã cấu hình và được phê duyệt.

Không dùng dữ liệu production nhạy cảm để thử cache isolation.

### 6.5. Kiểm thử rate limit và connection limit

Tạo burst có kiểm soát trên staging:

```bash
for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24 25; do
  curl --resolve api.example.test:443:203.0.113.10 \
    --cacert /etc/nginx/ca/public-root.pem \
    -sS -o /dev/null -w '%{http_code}\n' \
    https://api.example.test/v1/items
done
```

Xác nhận response 429 xuất hiện theo rate/burst policy và access log ghi request bị giới hạn. Đánh giá NAT/shared IP trước khi áp dụng ngưỡng trên production. Không chạy load test lớn trên production nếu chưa có phê duyệt và giới hạn traffic.

### 6.6. Kiểm thử admin access

Chạy từ một mạng thuộc allowlist và một mạng không thuộc allowlist:

- Mạng được phép nhưng chưa xác thực: auth service phải trả 401/403 theo contract.
- Mạng được phép và xác thực hợp lệ: request được chuyển tới admin backend.
- Mạng không được phép: Nginx trả 403 trước khi chuyển request tới admin backend.
- Auth service không khả dụng: kiểm tra error handling, alert và quyết định fail closed.

Không giả mạo client IP bằng header tự gửi. Kiểm tra từ network path thật hoặc staging proxy đã được cấu hình trusted.

### 6.7. Kiểm thử WebSocket

Dùng client WebSocket đã cài trong môi trường staging:

```bash
websocat --ping-interval 20 wss://ws.example.test/ws/
```

Xác nhận handshake 101, message hai chiều, ping/pong, idle connection và behavior khi backend drain/restart. Nếu client không có websocat, dùng công cụ WebSocket tương đương. Kiểm tra access/error logs và số active connections trong lúc test.

### 6.8. Kiểm thử gRPC

Nếu service bật server reflection:

```bash
grpcurl -cacert /etc/nginx/ca/public-root.pem \
  -authority grpc.example.test \
  grpc.example.test:443 list
```

Nếu reflection bị tắt, gọi method đã biết với proto descriptor phù hợp thay vì bật reflection chỉ để test. Kiểm tra unary và streaming RPC, deadline, cancellation, status code, TLS edge và certificate verification của Nginx tới gRPC backend.

### 6.9. Kiểm thử access/error log và request correlation

Gửi một request có thể nhận diện, lấy response header X-Request-ID, rồi tìm ID trong:

- Nginx access log.
- Nginx error log nếu request gây lỗi.
- Backend application log.
- Auth service log nếu có auth subrequest.
- Distributed trace nếu application đã instrument.

Xác nhận log ghi đúng virtual host, URI, status, upstream address và timing. Không yêu cầu mọi request phải xuất hiện trong mọi backend: cache HIT hoặc local return có thể không gọi upstream.

### 6.10. Kiểm thử hiệu năng và capacity

Đo baseline trước và sau thay đổi:

- Requests/s và concurrency.
- p50/p95/p99 latency.
- 4xx/5xx/429/499.
- Upstream connect/header/response time.
- Active connections và worker CPU.
- Memory, file descriptor, disk và inode.
- Cache hit ratio.
- Backend queue và connection pool.

Đặt ngưỡng theo SLO thực tế. Không chọn ngưỡng CPU hoặc latency tùy tiện chỉ để tạo một PASS giả.

### 6.11. Ma trận nghiệm thu tổng hợp

| ID | Nhóm | Điều kiện PASS |
| --- | --- | --- |
| T01 | Syntax | nginx -t thành công trên đúng binary/config |
| T02 | Effective config | nginx -T khớp revision đã review |
| T03 | Virtual host | Mỗi hostname vào đúng server block |
| T04 | HTTP redirect | Host hợp lệ redirect 308 sang HTTPS |
| T05 | TLS | SAN, chain, expiry và protocol hợp lệ |
| T06 | API upstream | Request tới đúng peer, response đúng contract |
| T07 | Load balancing | Nhiều peer nhận traffic theo thuật toán đã chọn |
| T08 | Request ID | ID ghép được edge và application logs |
| T09 | Cache | HIT/MISS/BYPASS đúng và không lộ dữ liệu |
| T10 | Rate limit | Burst bị kiểm soát theo policy |
| T11 | Admin | Allowlist và auth_request cùng hoạt động |
| T12 | WebSocket | Handshake 101 và kết nối hai chiều ổn định |
| T13 | gRPC | Unary/streaming, deadline và TLS đạt |
| T14 | Error handling | 502/503/504 được log và alert đúng |
| T15 | Rollback | Quay về revision trước và smoke test PASS |
| T16 | Observability | Dashboard/alerts có dữ liệu đủ để on-call điều tra |

## 7. Báo cáo kiểm chứng và quyết định phát hành

### 7.1. Mục đích của báo cáo

Báo cáo kiểm chứng là hồ sơ chứng minh cấu hình đã được kiểm tra trên một revision cụ thể. Báo cáo giúp reviewer trả lời:

- Cấu hình nào được test?
- Test trong môi trường nào?
- Những hostname/route nào đã được kiểm tra?
- TLS, upstream, auth, cache và rate limit có hoạt động theo thiết kế?
- Những test nào thất bại hoặc chưa thể thực hiện?
- Có rủi ro nào được chấp nhận?
- Ai quyết định go/no-go?
- Rollback về revision nào nếu phát hành không đạt?

Không ghi PASS nếu chỉ đọc cấu hình mà chưa chạy test runtime. Phân biệt PASS, FAIL, BLOCKED và NOT RUN.

### 7.2. Mẫu báo cáo

Sao chép mẫu sau vào change record hoặc tài liệu vận hành của dự án:

```markdown
# Nginx Configuration Verification Report

## 1. Change identity

- Change ID:
- Service:
- Environment:
- Nginx version/build:
- Config revision/hash:
- Test window:
- Operator:
- Reviewer:
- Approver:

## 2. Scope

- Virtual hosts:
- HTTP routes:
- Upstream groups:
- TLS edge certificate:
- TLS upstream dependencies:
- Cacheable routes:
- Protected/admin routes:
- WebSocket routes:
- gRPC services:

## 3. Preconditions

- DNS verified:
- Trusted proxy CIDRs verified:
- Backend inventory verified:
- Certificate and CA verified:
- Disk/cache capacity verified:
- Rollback revision available:
- Monitoring and on-call ready:

## 4. Configuration checks

| Check | Result | Evidence |
| --- | --- | --- |
| nginx -t | PASS/FAIL | |
| nginx -T review | PASS/FAIL | |
| Binary/version/modules | PASS/FAIL | |
| Certificate/SAN/expiry | PASS/FAIL | |
| Upstream reachability | PASS/FAIL | |
| Trusted proxy policy | PASS/FAIL | |
| Cache and auth policy | PASS/FAIL | |

## 5. Runtime test results

| Test ID | Expected | Actual | Result | Evidence/request ID |
| --- | --- | --- | --- | --- |
| T01 | | | | |
| T02 | | | | |
| T03 | | | | |
| T04 | | | | |
| T05 | | | | |
| T06 | | | | |
| T07 | | | | |
| T08 | | | | |
| T09 | | | | |
| T10 | | | | |

## 6. Performance observations

- Request rate:
- Concurrency:
- p50 latency:
- p95 latency:
- p99 latency:
- 4xx/5xx/429/499:
- Upstream connect/header/response time:
- CPU/memory/file descriptors:
- Cache hit ratio:
- Backend queue/connection pool:

## 7. Deviations and risks

| Deviation | Impact | Mitigation | Owner | Due date |
| --- | --- | --- | --- | --- |
| | | | | |

## 8. Rollback readiness

- Previous config revision:
- Rollback command/procedure:
- Rollback test result:
- Data/cache considerations:
- Decision owner:

## 9. Release decision

- Decision: GO / NO-GO
- Accepted risks:
- Blocking failures:
- Approver:
- Decision timestamp:
- Post-release monitoring window:
```

### 7.3. Quy tắc chấm kết quả

- **PASS:** test đã chạy, kết quả thực tế khớp expected result và có bằng chứng.
- **FAIL:** test đã chạy nhưng kết quả không đạt.
- **BLOCKED:** không thể test vì dependency, quyền, môi trường hoặc dữ liệu chưa sẵn sàng.
- **NOT RUN:** chưa thực hiện; không được tính là PASS.

Một test quan trọng bị FAIL hoặc BLOCKED có thể khiến quyết định NO-GO. Việc chấp nhận rủi ro cần có owner, lý do, thời hạn và approver.

### 7.4. Điều kiện GO

Có thể đề xuất GO khi:

- Syntax và effective config đều đúng revision đã review.
- DNS, listener và upstream connectivity đạt.
- TLS certificate và upstream verification đạt.
- Virtual host và location routing đúng.
- Access control và cache isolation đạt.
- Rate limit không gây từ chối nhầm traffic hợp lệ.
- WebSocket/gRPC đạt nếu nằm trong scope release.
- Metrics/logging và alert đã quan sát được.
- Rollback revision sẵn sàng và quy trình được xác nhận.
- Không còn blocking failure chưa có quyết định xử lý.

### 7.5. Điều kiện NO-GO

Dừng phát hành nếu có một trong các tình huống:

- nginx -t thất bại.
- Hostname route nhầm ứng dụng hoặc certificate không hợp lệ.
- TLS upstream verification thất bại.
- Admin endpoint có thể truy cập ngoài policy.
- Cache có thể trả dữ liệu riêng tư sai user/tenant.
- Upstream không đủ capacity hoặc 5xx vượt ngưỡng.
- Rate limit chặn nhầm traffic theo NAT/key.
- WebSocket/gRPC không đạt contract đã cam kết.
- Log/metrics không đủ để phát hiện và xử lý lỗi.
- Không có rollback revision hoặc không xác định được owner quyết định.

## 8. Runbook xử lý sự cố

### 8.1. Quy tắc chung khi nhận alert

1. Xác nhận alert, service, environment và thời điểm bắt đầu.
2. Xác định phạm vi: một hostname, route, Nginx node, upstream hay toàn hệ thống.
3. Lấy request ID mẫu, timestamp và status code.
4. Đọc access log và error log của đúng instance.
5. Kiểm tra upstream address/status/timing.
6. Đối chiếu backend log, health và dependency.
7. Đưa ra giả thuyết có bằng chứng.
8. Chỉ thay đổi một nhóm cấu hình nhỏ mỗi lần.
9. Chạy syntax test trước reload.
10. Smoke test và theo dõi metrics sau hành động.
11. Rollback nếu lỗi tăng hoặc test không đạt.
12. Ghi lại timeline, quyết định và kết quả.

Không bắt đầu bằng restart hàng loạt hoặc tăng timeout theo cảm tính. Những hành động đó có thể làm mất bằng chứng và tăng tải lên backend.

### 8.2. Runbook: HTTP 502 Bad Gateway

**Triệu chứng:** client nhận 502 hoặc access log có status 502.

**Bằng chứng cần lấy:**

- request_id
- upstream_addr
- upstream_status
- upstream_connect_time
- Error log cùng timestamp
- Backend health/process state

**Các bước:**

1. Xác định Nginx node và upstream peer đã được thử.
2. Tìm error log: connect() failed, upstream prematurely closed connection hoặc SSL_do_handshake() failed.
3. Kiểm tra DNS từ đúng host/container.
4. Kiểm tra listener/port và TCP connect.
5. Gọi health endpoint trực tiếp từ network namespace Nginx.
6. Đối chiếu backend logs để xác định request đã tới ứng dụng chưa.
7. Nếu chỉ một peer lỗi, kiểm tra health và cân nhắc loại peer theo quy trình quản lý upstream.
8. Nếu mọi peer lỗi, kiểm tra deployment, network policy, firewall và dependency chung.

**Hành động khôi phục:**

- Khôi phục backend process/listener hoặc network path đã xác định.
- Chỉ cập nhật upstream membership khi có bằng chứng peer không còn phục vụ.
- Kiểm tra nginx -t và reload nếu cấu hình thay đổi.
- Gửi smoke request và xác nhận 2xx cùng upstream peer khỏe.

Không tăng retry nếu toàn bộ backend đang lỗi. Retry có thể làm backend còn sống quá tải hơn.

### 8.3. Runbook: HTTP 503 Service Unavailable

**Triệu chứng:** upstream hoặc application trả 503; có thể kèm no live upstreams.

**Các bước:**

1. Đọc upstream_status để biết 503 do backend hay Nginx/policy.
2. Kiểm tra backend maintenance flag, readiness và health.
3. Kiểm tra upstream peer state và service discovery.
4. Kiểm tra traffic spike, queue, worker pool và database pool.
5. Xác định rate limit, WAF hoặc maintenance rule có trả 503 không.
6. Đối chiếu deployment vừa thay đổi.

**Khôi phục:**

- Khôi phục dependency hoặc backend capacity.
- Tháo maintenance mode chỉ khi backend sẵn sàng.
- Cân nhắc giảm traffic hoặc bảo vệ backend theo incident policy.
- Theo dõi 5xx, queue và latency sau khi khôi phục.

### 8.4. Runbook: HTTP 504 Gateway Timeout

**Triệu chứng:** Nginx không nhận dữ liệu upstream trong khoảng timeout.

**Phân biệt directive:**

- proxy_connect_timeout: thời gian thiết lập kết nối.
- proxy_send_timeout: khoảng giữa các lần ghi request tới upstream.
- proxy_read_timeout: khoảng giữa các lần đọc response từ upstream.

Các timeout này không phải tổng deadline của request. Với gRPC, grpc_connect_timeout, grpc_send_timeout và grpc_read_timeout cũng cần được xem cùng deadline do client/application quản lý.

**Các bước:**

1. Đọc error log để biết timeout xảy ra khi connecting, sending hay reading.
2. Đối chiếu upstream connect/header/response time.
3. Kiểm tra backend queue, worker utilization và dependency.
4. Kiểm tra network retransmission/latency nếu connect hoặc response bất thường.
5. So sánh route chậm với route khỏe và backend peer khác.
6. Xác định timeout có thấp hơn SLO/application deadline hay không.

**Khôi phục:**

- Sửa nguyên nhân backend/dependency nếu có.
- Tăng timeout chỉ khi thời gian xử lý dài là behavior được thiết kế, có capacity và deadline phù hợp.
- Không tăng timeout đồng loạt; việc đó có thể giữ connection và tài nguyên lâu hơn.
- Test lại bằng request có cùng workload và theo dõi p95/p99.

### 8.5. Runbook: TLS handshake hoặc certificate failure

**Triệu chứng:** client báo certificate/handshake error, Nginx log TLS alert hoặc gRPC upstream trả lỗi handshake.

**Các bước:**

1. Xác định lỗi nằm ở client-to-Nginx hay Nginx-to-upstream.
2. Kiểm tra hostname/SNI và SAN.
3. Kiểm tra certificate expiry, issuer, chain và clock.
4. Kiểm tra private key khớp certificate mà không in key ra log.
5. Với upstream TLS, kiểm tra proxy_ssl_* hoặc grpc_ssl_* policy tương ứng.
6. Kiểm tra CA bundle và server name được xác minh.
7. Dùng openssl s_client từ đúng network path để xác nhận handshake.

**Khôi phục:**

- Cấp/triển khai certificate và chain đúng qua secret management.
- Kiểm tra permission của key.
- Chạy nginx -t, reload và kiểm tra hostname.
- Không tắt certificate verification làm workaround mặc định.

### 8.6. Runbook: DNS hoặc upstream address thay đổi

**Triệu chứng:** host not found, connect tới IP cũ hoặc chỉ một Nginx node không resolve được backend.

**Các bước:**

1. Resolve hostname từ host/container/network namespace Nginx.
2. Kiểm tra DNS resolver, TTL và record A/AAAA.
3. Kiểm tra service discovery và backend IP sau deploy.
4. So sánh DNS answers giữa các Nginx node.
5. Kiểm tra upstream static resolution hay runtime resolver behavior của phiên bản đang dùng.

**Khôi phục:**

- Khôi phục DNS record/service discovery nếu sai.
- Nếu config static chứa IP cũ, cập nhật theo quy trình rồi nginx -t và reload.
- Nếu dùng DNS động, xác minh resolver directive và semantics phù hợp với cấu hình/version.
- Không reload toàn cụm chỉ vì một node có lỗi DNS cục bộ.

### 8.7. Runbook: 401/403 ở admin

**Triệu chứng:** admin user hợp lệ nhận 401/403 hoặc user ngoài policy truy cập được.

**Các bước:**

1. Xác định status do Nginx access module, auth_request hay admin application tạo.
2. Kiểm tra source address sau real IP processing.
3. Xác minh trusted proxy CIDR và forwarded chain.
4. Đọc auth service decision theo request ID.
5. Kiểm tra token expiry, identity mapping và clock.
6. Xem allow/deny order và location match.
7. Kiểm tra request không đi vào một virtual host/location khác.

**Khôi phục:**

- Sửa trusted CIDR hoặc identity mapping đã được xác nhận.
- Chỉ điều chỉnh allowlist theo change approval.
- Giữ fail-closed nếu auth service không khả dụng theo security policy.
- Test cả mạng được phép và không được phép sau thay đổi.

Không log token hoặc mở admin cho toàn bộ internet để khắc phục nhanh.

### 8.8. Runbook: 429 tăng bất thường

**Triệu chứng:** client nhận 429 từ rate limit hoặc quota policy.

**Các bước:**

1. Xác nhận 429 được tạo bởi limit_req, limit_conn, API gateway hay application.
2. Kiểm tra key và real client IP.
3. Kiểm tra NAT/shared IP, burst và rate.
4. Đối chiếu traffic hợp lệ, bot và traffic spike.
5. Xem $limit_req_status nếu log format đã cấu hình và phiên bản hỗ trợ.
6. Xác định zone là local instance hay quota toàn cụm.

**Khôi phục:**

- Sửa key/rate/burst sau khi đo traffic.
- Nếu nhiều user hợp lệ chung NAT, cân nhắc identity key ở API gateway/application thay vì chỉ IP.
- Không xóa giới hạn toàn cục khi chưa đánh giá backend capacity.
- Theo dõi 429, 5xx và latency sau thay đổi.

### 8.9. Runbook: Cache trả dữ liệu cũ hoặc sai user

**Triệu chứng:** response không khớp dữ liệu backend, user thấy dữ liệu của user khác hoặc application log không có request.

**Các bước:**

1. Đọc X-Cache-Status và cache key policy.
2. Xác định route có thật sự là public/cacheable không.
3. Kiểm tra Authorization, Cookie, Vary và response headers.
4. Kiểm tra cache key có đủ hostname/path/query và mọi representation dimension không.
5. Kiểm tra proxy_cache_bypass/proxy_no_cache.
6. Đối chiếu response body với backend từ môi trường test.
7. Kiểm tra thời điểm invalidation/expiry.

**Khôi phục:**

- Bypass cache cho route nghi ngờ ngay khi có nguy cơ data leakage.
- Sửa cache key/policy và test isolation.
- Purge chỉ theo quy trình được phê duyệt; purge toàn bộ có thể tạo backend surge.
- Ghi lại phạm vi dữ liệu và người dùng bị ảnh hưởng để incident owner đánh giá.

### 8.10. Runbook: WebSocket bị ngắt

**Triệu chứng:** handshake không phải 101, connection idle bị đóng hoặc stream ngắt sau thời gian cố định.

**Các bước:**

1. Kiểm tra client handshake và response status.
2. Kiểm tra Upgrade/Connection headers.
3. Kiểm tra upstream address và backend log.
4. Kiểm tra proxy_read_timeout/proxy_send_timeout.
5. Kiểm tra ping/pong và idle policy ở load balancer phía trước.
6. Kiểm tra backend drain/restart và client reconnect behavior.

**Khôi phục:**

- Sửa header/timeout đúng theo protocol.
- Bảo đảm application gửi heartbeat phù hợp.
- Drain backend theo kế hoạch và kiểm tra reconnect.
- Không tăng timeout nếu network/load balancer khác vẫn có idle timeout thấp hơn.

### 8.11. Runbook: gRPC lỗi hoặc stream bị timeout

**Triệu chứng:** gRPC status unavailable/deadline exceeded, TLS upstream failure hoặc stream bị đóng.

**Các bước:**

1. Xác nhận client dùng HTTP/2 và hostname/SNI đúng.
2. Kiểm tra grpc_pass và upstream protocol.
3. Kiểm tra CA, SNI, certificate verify ở upstream.
4. Đối chiếu gRPC status, client deadline và Nginx error log.
5. Kiểm tra backend queue, stream duration và network idle timeout.
6. Test unary và streaming riêng biệt.

**Khôi phục:**

- Khôi phục CA/certificate hoặc backend availability.
- Điều chỉnh timeout chỉ khi phù hợp RPC deadline và service contract.
- Giữ cancellation/deadline propagation để không giữ công việc vô ích.
- Theo dõi status code và stream termination sau thay đổi.

## 9. Quy trình phát hành và rollback

### 9.1. Trước change window

- Chốt config revision và reviewer.
- Xác nhận DNS, upstream inventory và certificate.
- Chạy toàn bộ test trên staging.
- Lưu báo cáo kiểm chứng.
- Xác nhận backup/revision trước.
- Xác nhận quyền truy cập, người trực và alert.
- Thông báo change window theo quy trình nội bộ.

### 9.2. Triển khai theo canary

Nếu kiến trúc có nhiều Nginx node:

1. Chọn một node canary.
2. Đưa node vào trạng thái nhận traffic có kiểm soát.
3. Deploy config đã review.
4. Chạy nginx -t.
5. Reload Nginx.
6. Smoke test virtual hosts và routes.
7. Theo dõi error rate, latency, upstream health và TLS.
8. Chỉ mở rộng sang node tiếp theo khi canary đạt.

Nếu chỉ có một node, dùng maintenance/drain window phù hợp và có kế hoạch rollback rõ ràng.

### 9.3. Reload an toàn

```bash
sudo nginx -t -c /etc/nginx/nginx.conf
sudo nginx -T -c /etc/nginx/nginx.conf
sudo systemctl reload nginx
sudo systemctl status nginx
```

Đảm bảo lệnh chạy đúng binary/config path của service. Reload yêu cầu master process đọc cấu hình mới và tạo worker mới; worker cũ có thể hoàn tất request đang xử lý. Theo dõi error log và smoke test sau reload.

### 9.4. Tiêu chí kích hoạt rollback

Rollback nếu:

- Nginx không reload được hoặc service không healthy.
- TLS handshake/certificate lỗi với hostname hợp lệ.
- Route đi sai upstream.
- 5xx vượt ngưỡng đã thống nhất.
- p95/p99 latency vượt SLO.
- Admin access control hoặc cache isolation thất bại.
- WebSocket/gRPC stream bị lỗi trên phạm vi đáng kể.
- Log/metrics không còn đủ để quan sát sự cố.

### 9.5. Các bước rollback

1. Dừng rollout trên các node chưa cập nhật.
2. Khôi phục config revision trước từ nguồn quản lý đã xác nhận.
3. Chạy nginx -t với đúng binary/config path.
4. Reload hoặc dùng quy trình restart/binary upgrade theo loại thay đổi.
5. Gửi smoke test cho từng hostname và route trọng yếu.
6. Kiểm tra TLS, upstream health và access/error logs.
7. Theo dõi metrics cho tới khi trở lại baseline.
8. Ghi lại revision, thời điểm, người thực hiện và nguyên nhân rollback.

Không dùng nginx -s stop hoặc kill worker tùy tiện trong rollback. Không xóa log hay cache evidence trước khi incident owner xác nhận đã lưu đủ.

## 10. Dashboard và cảnh báo vận hành

### 10.1. Các chỉ số cần theo dõi

| Nhóm | Metric/log field | Mục đích |
| --- | --- | --- |
| Traffic | Requests/s, active connections | Nhận biết spike và concurrency |
| HTTP | 4xx, 5xx, 429, 499 theo host/route | Phân biệt client/policy/backend |
| Latency | p50/p95/p99 request time | Phát hiện suy giảm trải nghiệm |
| Upstream | connect/header/response time | Xác định hop chậm |
| Load balancing | Request count theo peer, peer failures | Tìm backend lệch tải hoặc down |
| TLS | Handshake failures, certificate expiry | Tránh gián đoạn do certificate |
| Cache | HIT/MISS/BYPASS/STALE ratio | Đánh giá hiệu quả và policy |
| Rate limit | Rejected/delayed requests | Phát hiện abuse hoặc ngưỡng sai |
| Resources | CPU, memory, FD, disk, inode | Phát hiện cạn tài nguyên |
| Backend | Queue, worker pool, DB pool | Tìm dependency gây nghẽn |
| Protocol | WebSocket active/closed, gRPC status/deadline | Giám sát traffic dài và RPC |

### 10.2. Alert cần gắn với hành động

Một alert hữu ích phải có:

- Tên service/environment.
- Hostname/route bị ảnh hưởng.
- Thời gian và mức độ.
- Dashboard link.
- Query/log field để tìm request.
- Runbook tương ứng.
- Owner/on-call.

Ví dụ alert:

- 5xx ratio của API tăng liên tục trong cửa sổ đã định nghĩa.
- p99 upstream response time vượt SLO.
- Certificate còn ít ngày tới expiry theo policy.
- Không còn upstream peer khỏe.
- Disk/inode của cache/temp path xuống dưới ngưỡng.
- 429 tăng đột biến hoặc lệch theo client key.
- gRPC deadline exceeded tăng.
- WebSocket disconnect tăng bất thường.

Không chọn threshold chung cho mọi hệ thống. Dùng baseline, SLO và error budget của service.

## 11. Thực hành diễn tập sự cố

### 11.1. Kịch bản A — Một API peer bị lỗi

**Chuẩn bị:** staging có hai API replicas.

**Thực hiện:**

1. Ghi baseline request rate, status và upstream address.
2. Dừng một peer trong môi trường staging.
3. Gửi GET request có request ID.
4. Đọc access/error log và upstream attempts.
5. Kiểm tra peer còn lại có nhận traffic không.
6. Khôi phục peer và xác nhận health.

**Kết quả mong đợi:** lỗi được phát hiện; traffic chuyển theo behavior đã thiết kế; không có retry vô hạn; sau khôi phục, peer quay lại pool theo cơ chế đã cấu hình.

### 11.2. Kịch bản B — Auth service không khả dụng

**Thực hiện:**

1. Chạy admin request hợp lệ khi auth service khỏe.
2. Tạm dừng auth service trong staging.
3. Gọi lại admin endpoint.
4. Ghi status, error log và auth backend evidence.
5. Xác nhận admin không mở truy cập ngoài policy.
6. Khôi phục auth service và test lại.

**Kết quả mong đợi:** hệ thống xử lý theo fail-closed policy đã chọn và có alert cho dependency lỗi.

### 11.3. Kịch bản C — Cache bypass và data isolation

**Thực hiện:**

1. Gọi public endpoint hai lần và quan sát MISS/HIT.
2. Gọi với Authorization header.
3. Gọi với Cookie.
4. Gọi endpoint cá nhân hóa.
5. So sánh body, cache status và backend logs.

**Kết quả mong đợi:** chỉ public GET/HEAD được cache theo policy; request có credential hoặc dữ liệu cá nhân được bypass và không ghi vào public cache.

### 11.4. Kịch bản D — Certificate gần hết hạn

**Thực hiện:**

1. Dùng certificate staging có expiry ngắn.
2. Quan sát certificate expiry metric/alert.
3. Cập nhật certificate từ nguồn test.
4. Chạy syntax test và reload.
5. Dùng openssl s_client kiểm tra SAN/chain.
6. Gửi HTTPS smoke request.

**Kết quả mong đợi:** alert xuất hiện trước expiry; thay certificate không làm sai hostname/chain và request tiếp tục thành công.

### 11.5. Kịch bản E — gRPC backend chậm

**Thực hiện:**

1. Gọi unary RPC với deadline hợp lý.
2. Gọi streaming RPC trong thời lượng được phép.
3. Mô phỏng backend chậm trong staging.
4. Đọc gRPC status, Nginx error log và upstream timing.
5. Kiểm tra cancellation và deadline propagation.

**Kết quả mong đợi:** client nhận status phù hợp, connection không bị giữ vô hạn và runbook xác định được chặng gây chậm.

## 12. Các lỗi thiết kế thường gặp

| Lỗi thiết kế | Hậu quả | Cách ngăn ngừa |
| --- | --- | --- |
| Trust X-Forwarded-For từ mọi nguồn | Client giả mạo IP, bypass ACL/rate limit | Chỉ trust CIDR proxy được xác nhận |
| Redirect HTTPS dựa trên hostname bất kỳ | Có thể tạo open redirect hoặc route ngoài ý muốn | Chỉ redirect hostname đã khai báo |
| Cache API có Authorization/Cookie | Rò dữ liệu giữa user | Bypass/no-cache và kiểm thử isolation |
| Retry mọi method/status | Duplicate side effect và tăng tải | Giới hạn retry, idempotency key |
| Timeout tăng không có đo đạc | Giữ connection/tài nguyên lâu | Dựa vào deadline, latency và capacity |
| Dùng allowlist thay authentication | Người trong mạng bị xâm nhập vẫn có quyền | Kết hợp network ACL với identity |
| WebSocket dùng timeout HTTP ngắn | Connection bị ngắt khi idle | Heartbeat và timeout phù hợp |
| gRPC thiếu HTTP/2 hoặc TLS verify | RPC lỗi hoặc upstream không được xác thực | Test protocol, SNI, CA và deadline |
| Không ghi upstream timing | Khó xác định hop gây chậm | Log connect/header/response time |
| Log request URI vô điều kiện | Có thể ghi query secret | Ưu tiên URI đã chuẩn hóa, masking và retention |
| nginx -t pass được xem là đủ | Runtime DNS/backend/TLS vẫn có thể lỗi | Smoke tests và runtime evidence |
| Reload không kiểm tra config path | Nạp nhầm file hoặc binary | Đối chiếu service command và nginx -T |
| Dùng max_fails như active health check | Hiểu sai trạng thái backend | Phân biệt passive failure và active health check |
| Không có rollback revision | Khó phục hồi khi release lỗi | Lưu revision và diễn tập rollback |
| Không có owner cho alert | Alert không dẫn tới hành động | Gắn runbook, team và escalation |

## 13. Bài tập và tiêu chí nghiệm thu cuối

### Bài 1 — Hoàn thiện inventory

Tạo bảng hostname, listener, location, upstream, protocol, auth policy, cache policy và owner cho tất cả dịch vụ. Chỉ ra dữ liệu nào còn là placeholder.

### Bài 2 — Review cấu hình

Đọc cấu hình tích hợp, tìm ít nhất năm rủi ro hoặc giả định cần xác nhận. Với mỗi mục, ghi bằng chứng cần thu thập trước khi phát hành.

### Bài 3 — Kiểm thử TLS

Chứng minh certificate có SAN đúng, chain đầy đủ, TLS protocol hợp lệ và gRPC upstream được xác minh bằng internal CA.

### Bài 4 — Kiểm thử cache isolation

Tạo hai identity khác nhau, xác nhận endpoint public cache được và endpoint riêng tư không được trả chéo. Lưu request ID, cache status và response evidence.

### Bài 5 — Kiểm thử load balancing và retry

Dừng một API peer trong staging. Đo số attempt, status và latency. Đánh giá retry có phù hợp với method và idempotency không.

### Bài 6 — Kiểm thử access control

Thử admin từ mạng được phép và không được phép; thử auth success, auth denied và auth dependency unavailable. Chứng minh không có đường vòng qua hostname/location khác.

### Bài 7 — Kiểm thử WebSocket và gRPC

Ghi handshake, stream duration, gRPC status, deadline và error evidence. So sánh behavior khi backend restart hoặc chậm.

### Bài 8 — Viết báo cáo kiểm chứng

Điền mẫu report với revision, version, test ID, kết quả thực tế, evidence, deviations, risk owner và quyết định GO/NO-GO.

### Bài 9 — Viết runbook theo alert

Chọn 502, 504, TLS expiry hoặc 429. Viết triệu chứng, dữ liệu cần lấy, lệnh kiểm tra, quyết định khôi phục, điều kiện rollback và tiêu chí đóng incident.

### Bài 10 — Diễn tập rollback

Trên staging, đưa một thay đổi cấu hình có kiểm soát, chạy syntax test, reload, phát hiện test fail và rollback. Ghi thời gian phục hồi và smoke test sau rollback.

### Tiêu chí nghiệm thu

- Sơ đồ request flow và inventory khớp cấu hình.
- Cấu hình Nginx được kiểm tra trên đúng version/binary.
- Virtual host, location, upstream và URI routing đúng.
- TLS edge và TLS upstream được xác minh riêng.
- Cache không rò dữ liệu và chỉ bật trên route được duyệt.
- Admin access control có cả network ACL và authentication.
- Rate limiting có key/trust boundary và ngưỡng được đo.
- WebSocket/gRPC đạt protocol contract trong phạm vi triển khai.
- Access log có request ID, upstream status/address và timing.
- Bộ test có expected/actual/evidence và trạng thái rõ ràng.
- Báo cáo kiểm chứng nêu deviations, risk owner và quyết định phát hành.
- Runbook có bước điều tra, khôi phục, xác minh và rollback.
- Rollback đã được diễn tập trên môi trường phù hợp.

## 14. Tài liệu tham khảo chính thức

- [NGINX Beginner's Guide](https://nginx.org/en/docs/beginners_guide.html): cấu trúc cấu hình, server và location.
- [NGINX Core Module](https://nginx.org/en/docs/ngx_core_module.html): worker process, connection và error log.
- [NGINX HTTP Core Module](https://nginx.org/en/docs/http/ngx_http_core_module.html): server_name, location, root, timeout và request handling.
- [NGINX HTTP Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy_pass, forwarded headers, buffering, retry và upstream timing.
- [NGINX Upstream Module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): load balancing, peer failure và keepalive.
- [NGINX SSL Module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): TLS listener, certificate, protocol và session.
- [NGINX Real IP Module](https://nginx.org/en/docs/http/ngx_http_realip_module.html): trusted proxy và client address.
- [NGINX Auth Request Module](https://nginx.org/en/docs/http/ngx_http_auth_request_module.html): subrequest authorization.
- [NGINX Limit Req Module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html): request rate limiting.
- [NGINX Limit Conn Module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html): concurrent connection limits.
- [NGINX Proxy Cache Guide](https://docs.nginx.com/nginx/admin-guide/content-cache/content-caching/): cache configuration and behavior.
- [NGINX WebSocket Proxying](https://nginx.org/en/docs/http/websocket.html): Upgrade/Connection và WebSocket proxy.
- [NGINX gRPC Module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html): grpc_pass, TLS và gRPC upstream.
- [curl Manual](https://curl.se/docs/manpage.html): HTTP, resolve, timing và TLS test.
- [OpenSSL s_client](https://docs.openssl.org/3.0/man1/openssl-s_client/): TLS handshake, SNI và ALPN.
- [gRPC Documentation](https://grpc.io/docs/): RPC semantics, deadlines và streaming.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): traceparent và tracestate.
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/): instrumentation, context propagation và observability.
