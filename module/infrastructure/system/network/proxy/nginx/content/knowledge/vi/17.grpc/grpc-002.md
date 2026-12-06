# Định tuyến dịch vụ gRPC bằng grpc_pass
gRPC là framework gọi thủ tục từ xa (RPC) thường chạy trên HTTP/2. Client gọi method của service, gửi message (thường là Protobuf), rồi nhận response, status và metadata. Khi đặt Nginx trước dịch vụ gRPC, Nginx cần nhận HTTP/2 đúng cách và chuyển request tới backend bằng directive `grpc_pass`.

Mỗi RPC dùng một HTTP/2 stream; path thể hiện service/method; kết quả RPC thường nằm trong `grpc-status` ở trailers. Vì vậy, một HTTP response có `:status 200` vẫn có thể biểu thị RPC thất bại. Cấu hình gRPC không dùng cặp `Upgrade`/`Connection` của WebSocket.

Bài học thuộc chương **gRPC** của module **NETWORK_PROXY_NGINX**. Nội dung áp dụng khi cấu hình Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải, TLS/HTTPS, logging và chẩn đoán lỗi trước backend.

Sau bài học, bạn có thể:
- Giải thích mối quan hệ giữa gRPC, HTTP/2, ALPN, service path và method.
- Cấu hình Nginx nhận gRPC qua HTTP/2 và định tuyến bằng `grpc_pass`.
- Dùng `upstream` và `location` để chuyển service/method tới backend phù hợp.
- Chuyển metadata và request ID, hiểu trailers và phân biệt HTTP status với gRPC status.
- Cấu hình TLS/mTLS từ Nginx tới backend và xác minh certificate.
- Chọn timeout, deadline và retry phù hợp cho unary và streaming RPC.
- Kiểm tra bằng `grpcurl`, `curl`, `openssl s_client` và log.

## 1. gRPC hoạt động trên HTTP/2

### 1.1. Một RPC là một HTTP/2 stream

gRPC thông thường dùng HTTP/2 làm transport. Mỗi RPC được gửi như một HTTP/2 stream trên kết nối, gồm request headers, message frames và response trailers. Một kết nối HTTP/2 có thể mang nhiều RPC đồng thời.

~~~mermaid
sequenceDiagram
    participant C as gRPC client
    participant N as Nginx
    participant B as gRPC backend
    C->>N: HTTP/2 stream: POST /package.Service/Method
    N->>B: grpc_pass: HTTP/2 request
    B-->>N: HTTP/2 response + message
    B-->>N: trailers: grpc-status
    N-->>C: HTTP/2 response + trailers
~~~

Method thường có path dạng `/package.Service/Method`, HTTP method thường là `POST`, content type thường là `application/grpc` hoặc biến thể như `application/grpc+proto`. Message thường được mã hóa theo Protobuf và đóng khung theo gRPC message framing. Metadata được truyền qua HTTP/2 headers và trailers.

Nginx không cần giải mã Protobuf để định tuyến cơ bản. Nó xử lý transport và route theo hostname/path/location, sau đó chuyển stream tới backend gRPC.

### 1.2. HTTP status không phải gRPC status

Response gRPC điển hình có HTTP/2 headers:

~~~http
:status: 200
content-type: application/grpc
grpc-encoding: identity
~~~

và trailers:

~~~text
grpc-status: 0
grpc-message:
~~~

Nếu RPC thất bại ở tầng ứng dụng, HTTP status vẫn có thể là `200` nhưng trailer có `grpc-status: 5` (NOT_FOUND), `7` (PERMISSION_DENIED), `14` (UNAVAILABLE) hoặc mã khác.

| Lớp | Ví dụ | Ý nghĩa |
|---|---|---|
| HTTP status | `:status 200` | HTTP/2 exchange ở tầng HTTP |
| gRPC status | `grpc-status: 0` | RPC thành công |
| gRPC status | `grpc-status: 14` | RPC không khả dụng |
| Nginx `$status` | `200` | Status HTTP mà Nginx ghi nhận |
| Log ứng dụng | `UNAVAILABLE` | Kết quả RPC ở tầng gRPC |

Nếu chỉ đếm HTTP 5xx ở Nginx, hệ thống có thể bỏ sót RPC HTTP 200 nhưng `grpc-status` khác 0. Cần metrics/log gRPC-aware từ backend hoặc telemetry của client.

### 1.3. gRPC không phải WebSocket

| Đặc điểm | gRPC | WebSocket |
|---|---|---|
| Transport phổ biến | HTTP/2 | HTTP/1.1 Upgrade hoặc Extended CONNECT khi hỗ trợ |
| Route | `/package.Service/Method` | URI do ứng dụng định nghĩa |
| Kết quả | HTTP response + gRPC trailers/status | WebSocket frames và close code |
| Nginx directive | `grpc_pass` | `proxy_pass` với Upgrade/Connection |
| Timeout | `grpc_*_timeout` | `proxy_*_timeout` |

Không thêm `Upgrade: websocket` hay `Connection: upgrade` vào cấu hình gRPC. HTTP/2 không cho phép các connection-specific headers này theo cách HTTP/1.1 sử dụng.

## 2. Đường đi và định tuyến service

### 2.1. Hai chặng HTTP/2

~~~mermaid
flowchart LR
    C["gRPC client"] -->|"TLS + ALPN h2"| N["Nginx: HTTP/2 listener"]
    N -->|"grpc_pass"| U["gRPC upstream"]
    U -->|"HTTP/2 response + trailers"| N
    N -->|"HTTP/2 response + trailers"| C
~~~

Client có thể kết nối TLS tới Nginx; TLS ALPN chọn `h2`. Nginx có thể dùng `grpc://` để gọi backend bằng HTTP/2 không mã hóa (h2c) trong mạng nội bộ, hoặc `grpcs://` để gọi backend qua TLS. TLS ở chặng client không tự mã hóa chặng upstream.

### 2.2. Định tuyến theo service path

Ví dụ method path:

~~~text
/helloworld.Greeter/SayHello
/inventory.v1.Inventory/GetItem
/payments.v1.Payment/Authorize
~~~

Nginx dùng `location` để chọn upstream theo prefix service:

~~~nginx
location /helloworld.Greeter/ {
    grpc_pass grpc://hello_backend;
}

location /inventory.v1.Inventory/ {
    grpc_pass grpc://inventory_backend;
}

location /payments.v1.Payment/ {
    grpc_pass grpcs://payment_backend;
}
~~~

Với method riêng, dùng exact match:

~~~nginx
location = /payments.v1.Payment/Authorize {
    grpc_pass grpcs://payment_backend;
}
~~~

Exact match hữu ích khi một method cần upstream, timeout hoặc mTLS riêng. Việc route tới upstream khác không tự xác thực hay cấp quyền cho client; backend vẫn phải kiểm tra authorization.

### 2.3. Bảo toàn service path

~~~nginx
location /helloworld.Greeter/ {
    grpc_pass grpc://hello_backend;
}
~~~

Khi `grpc_pass` dùng upstream group mà không thêm URI thay thế, Nginx chuyển path RPC như `/helloworld.Greeter/SayHello` tới backend. Backend cần đăng ký đúng package, service và method trong descriptor.

Không rewrite URI tùy tiện. Path là một phần của giao thức RPC; nếu thay đổi, cần xác minh backend nhận đúng method path và client/server vẫn tương thích.
## 3. Cấu hình Nginx nhận gRPC qua HTTPS

### 3.1. Bật HTTP/2 trên virtual host

Với Nginx hỗ trợ directive `http2 on`:

~~~nginx
server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;

    ssl_certificate     /etc/nginx/tls/grpc.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc.key;

    location / {
        grpc_pass grpc://grpc_backend;
    }
}
~~~

Với phiên bản cũ hơn, cú pháp thường dùng:

~~~nginx
server {
    listen 443 ssl http2;
    server_name grpc.example.test;

    ssl_certificate     /etc/nginx/tls/grpc.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc.key;

    location / {
        grpc_pass grpc://grpc_backend;
    }
}
~~~

Directive `http2 on` được bổ sung từ Nginx 1.25.1; tham số `http2` trên `listen` có lịch sử sử dụng trước đó và được đánh dấu deprecated ở các phiên bản mới. Kiểm tra bằng `nginx -V` và `nginx -t`. Client gRPC qua TLS cần thương lượng HTTP/2 bằng ALPN `h2`.

### 3.2. Khai báo upstream backend

~~~nginx
upstream grpc_backend {
    server 10.40.0.21:50051;
    server 10.40.0.22:50051;
}

server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;

    ssl_certificate     /etc/nginx/tls/grpc.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc.key;

    location / {
        grpc_pass grpc://grpc_backend;
    }
}
~~~

Địa chỉ IP và đường dẫn chứng chỉ chỉ là ví dụ. Backend cần lắng nghe gRPC trên port đã khai báo và cho phép kết nối từ Nginx. `grpc://` dùng HTTP/2 không mã hóa (h2c); nếu backend yêu cầu TLS, dùng `grpcs://` và cấu hình xác minh certificate.

### 3.3. Định tuyến nhiều service

~~~nginx
upstream hello_backend {
    server 10.40.0.21:50051;
    server 10.40.0.22:50051;
}

upstream inventory_backend {
    server 10.40.0.31:50052;
    server 10.40.0.32:50052;
}

server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;

    ssl_certificate     /etc/nginx/tls/grpc.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc.key;

    location /helloworld.Greeter/ {
        grpc_pass grpc://hello_backend;
    }

    location /inventory.v1.Inventory/ {
        grpc_pass grpc://inventory_backend;
    }
}
~~~

Một virtual host có thể phục vụ nhiều service. Cần route mặc định rõ ràng cho path không hỗ trợ và không để client tự chỉ định hostname upstream qua header/query. Định tuyến theo service path là routing; quyền gọi service/method vẫn thuộc authorization.

## 4. Metadata và headers cho gRPC

### 4.1. Metadata là gì?

gRPC metadata là thông tin phụ trợ đi cùng RPC, vận chuyển bằng HTTP/2 headers/trailers. Ví dụ: bearer token, request/correlation ID, tenant/locale theo chính sách ứng dụng, tracing và metadata do backend trả về.

Nginx có directive `grpc_set_header` để thiết lập header gửi tới gRPC upstream:

~~~nginx
location / {
    grpc_set_header x-request-id $request_id;
    grpc_set_header x-forwarded-for $proxy_add_x_forwarded_for;
    grpc_set_header x-forwarded-proto $scheme;
    grpc_pass grpc://grpc_backend;
}
~~~

Tên metadata/header nên viết chữ thường theo quy tắc HTTP/2. Không tự tạo metadata mang quyền cao hơn hoặc ghi đè identity mà backend tin cậy nếu không có chính sách rõ ràng.

### 4.2. Host và authority

Có thể đặt Host cho upstream:

~~~nginx
grpc_set_header Host grpc.internal.example.test;
~~~

Host/authority ảnh hưởng định tuyến virtual host ở tầng HTTP/2 hoặc gateway tiếp theo. Không dùng Host do client tự gửi để chọn đích upstream tùy ý. SNI khi kết nối upstream TLS là khái niệm riêng; Host/authority HTTP không thay thế certificate verification.

### 4.3. Không thêm header kiểu WebSocket

Trong HTTP/2, các header connection-specific như `Connection`, `Upgrade`, `Keep-Alive` và `Transfer-Encoding` không được dùng như trong HTTP/1.1.

~~~nginx
# Không dùng cấu hình WebSocket cho gRPC:
grpc_set_header Connection upgrade;
grpc_set_header Upgrade websocket;
~~~

Không cần thiết lập `proxy_http_version 1.1` hoặc `proxy_set_header Upgrade` cho location dùng `grpc_pass`. Nginx gRPC module chịu trách nhiệm transport tới upstream.

### 4.4. Bảo vệ metadata nhạy cảm

- Không ghi bearer token/cookie vào access log.
- Chỉ chuyển metadata cần thiết tới service tương ứng.
- Không tin metadata identity từ client nếu chưa xác thực.
- Backend phải xác minh token và authorization độc lập.
- Tránh dùng metadata tùy ý làm route tới IP/hostname.
- Dùng request ID/tracing ID không chứa bí mật.

Nginx là gateway vận chuyển; nó không tự hiểu ý nghĩa authorization của từng RPC method.

## 5. TLS và mTLS tới backend

TLS client → Nginx và TLS Nginx → backend là hai chặng độc lập. Certificate public của Nginx không xác minh backend.

~~~nginx
upstream secure_grpc_backend {
    server grpc.internal.example.test:50052;
}

location /payments.v1.Payment/ {
    grpc_pass grpcs://secure_grpc_backend;

    grpc_ssl_server_name on;
    grpc_ssl_name grpc.internal.example.test;
    grpc_ssl_verify on;
    grpc_ssl_trusted_certificate /etc/nginx/pki/internal-ca.pem;
    grpc_ssl_verify_depth 2;
}
~~~

- `grpc_ssl_server_name on` bật SNI tới upstream.
- `grpc_ssl_name` xác định hostname dùng cho SNI/xác minh.
- `grpc_ssl_verify on` bật xác minh certificate.
- `grpc_ssl_trusted_certificate` chỉ CA được tin cậy.
- SAN certificate backend phải khớp hostname được xác minh.

Không tắt xác minh chỉ để tránh 502. Nếu backend yêu cầu mTLS, Nginx có thể xuất trình client certificate:

~~~nginx
grpc_ssl_certificate     /etc/nginx/mtls/grpc-client.crt;
grpc_ssl_certificate_key /etc/nginx/mtls/grpc-client.key;
~~~

Đây là certificate Nginx gửi tới backend, khác với certificate Nginx gửi cho client. Quản lý CA, private key và service identity theo quyền tối thiểu.
## 6. Timeout, deadline và streaming

Nginx có nhóm timeout riêng cho gRPC:

| Directive | Mặc định thường gặp | Ý nghĩa |
|---|---:|---|
| `grpc_connect_timeout` | 60s | Thiết lập kết nối upstream |
| `grpc_send_timeout` | 60s | Khoảng chờ giữa các lần ghi request |
| `grpc_read_timeout` | 60s | Khoảng chờ giữa các lần đọc response |

Ví dụ:

~~~nginx
location /reports.v1.Report/ {
    grpc_connect_timeout 3s;
    grpc_send_timeout 15s;
    grpc_read_timeout 45s;
    grpc_pass grpc://report_backend;
}
~~~

Timeout send/read là khoảng chờ giữa những lần I/O liên tiếp, không phải tổng thời gian RPC. Streaming RPC có thể kéo dài nếu dữ liệu tiếp tục được truyền trong giới hạn. Unary RPC không gửi response trong khoảng read timeout có thể bị ngắt.

gRPC client thường đặt deadline cho RPC. Deadline là ngân sách thời gian từ góc nhìn client; các timeout Nginx giới hạn từng giai đoạn kết nối/gửi/đọc. Backend nên có deadline/cancellation riêng cho DB và downstream.

| Loại RPC | Đặc điểm | Điều cần cân nhắc |
|---|---|---|
| Unary | Một request, một response | Deadline và thời gian xử lý |
| Server streaming | Một request, nhiều response | Khoảng im lặng, flow control |
| Client streaming | Nhiều request, một response | Gửi request lâu, backpressure |
| Bidirectional streaming | Hai chiều trong một RPC | Lifetime, heartbeat, cancellation |

Client deadline hết không tự rollback giao dịch backend. Nếu backend đã commit trước khi client nhận response, retry có thể tạo tác dụng phụ trùng. Dùng idempotency key, transaction và trạng thái truy vấn được; backend nên xử lý cancellation context.

## 7. Load balancing, health check và retry

~~~nginx
upstream catalog_grpc {
    least_conn;
    server 10.40.0.41:50051 max_fails=2 fail_timeout=10s;
    server 10.40.0.42:50051 max_fails=2 fail_timeout=10s;
}

location /catalog.v1.Catalog/ {
    grpc_pass grpc://catalog_grpc;
    grpc_connect_timeout 3s;
    grpc_read_timeout 30s;
}
~~~

Nginx phân phối RPC tới server trong upstream group. `least_conn` là một lựa chọn; cần đánh giá bằng tải thực tế. HTTP/2 multiplex nhiều RPC trên một kết nối, vì vậy số TCP connection không nhất thiết phản ánh chính xác số RPC stream, CPU hoặc queue depth.

`max_fails` và `fail_timeout` hỗ trợ passive failure detection dựa trên các lần request thực tế. Chúng không phải phép kiểm tra đầy đủ readiness của ứng dụng. gRPC có Health Checking Protocol, ví dụ `grpc.health.v1.Health/Check` và `Watch`; có thể dùng probe của nền tảng hoặc công cụ gRPC-aware.

Retry có thể được giới hạn bằng:

~~~nginx
grpc_next_upstream error timeout http_502 http_503 http_504;
grpc_next_upstream_tries 2;
grpc_next_upstream_timeout 5s;
~~~

Không retry mù quáng:
- Không thể chuyển backend sau khi response đã bắt đầu gửi tới client.
- Mất response không chứng minh backend chưa thực hiện nghiệp vụ.
- gRPC thường dùng HTTP POST ở transport; RPC ghi dữ liệu có thể có side effect.
- Retry ở client, Nginx và service khác có thể cộng dồn thành retry storm.

Nginx retry theo điều kiện HTTP không tương đương retry theo gRPC status trong trailers. Nếu cần policy theo gRPC status, đặt ở client/service mesh/gateway hiểu gRPC.

## 8. Error handling và trailers

`grpc_intercept_errors on` cho phép Nginx xử lý một số HTTP response lỗi từ upstream qua `error_page`:

~~~nginx
location / {
    grpc_intercept_errors on;
    error_page 502 503 504 /__errors/grpc-gateway.html;
    grpc_pass grpc://grpc_backend;
}
~~~

Điều này áp dụng cho HTTP status 502/503/504. Nó không có nghĩa Nginx tự hiểu mọi `grpc-status` trailer. Một RPC có HTTP 200 và `grpc-status 14` vẫn có thể được xem là HTTP 200 ở lớp proxy.

Client gRPC cần trailers để biết kết quả. Không để gateway/CDN/WAF làm mất trailers hoặc chuyển response thành HTML tùy tiện. Nếu cần lỗi RPC có ngữ nghĩa chính xác, để gRPC server/gateway trả gRPC status phù hợp.

## 9. gRPC-Web và trình duyệt

Native gRPC và gRPC-Web là hai giao thức khác nhau. Nếu browser gửi gRPC-Web, Nginx `grpc_pass` không tự chuyển đổi request thành native gRPC. Cần gateway/bridge tương thích gRPC-Web.

Nếu ứng dụng browser cần gọi service, kiểm tra hỗ trợ protocol của toàn bộ chuỗi proxy và gateway. Không giả định route native gRPC có thể phục vụ trực tiếp mọi request fetch từ browser.

## 10. Logging và quan sát

~~~nginx
log_format grpc_audit
    'rid=$request_id host="$host" request="$request" '
    'status=$status upstream_status="$upstream_status" '
    'upstream="$upstream_addr" '
    'connect="$upstream_connect_time" '
    'header="$upstream_header_time" '
    'response="$upstream_response_time" '
    'request_time=$request_time';

server {
    access_log /var/log/nginx/grpc-access.log grpc_audit;
}
~~~

`$status` và `$upstream_status` là HTTP status, không phải gRPC status. Backend nên ghi request ID cùng service/method, gRPC status, latency, cancellation và kết quả transaction.

Theo dõi HTTP/2 handshake, TLS/ALPN, upstream connect/read timeout, retry, số RPC theo service/method, gRPC status code, latency, deadline exceeded, stream đang mở, cancellation, queue depth và lỗi downstream.

Không ghi token, Protobuf payload hoặc metadata nhạy cảm vào access log. Dùng tracing có redaction.
## 11. Kiểm thử bằng grpcurl, curl và openssl

Kiểm tra TLS, SNI và ALPN:

~~~bash
openssl s_client \
  -connect grpc.example.test:443 \
  -servername grpc.example.test \
  -alpn h2 \
  -verify_hostname grpc.example.test \
  -verify_return_error \
  -brief </dev/null
~~~

Kết quả mong đợi là TLS handshake thành công, certificate khớp hostname và ALPN chọn `h2`. Đây là kiểm tra transport; nó chưa gọi RPC method. Nếu dùng CA nội bộ, thêm `-CAfile /path/to/internal-ca.pem`.

Kiểm tra HTTP/2:

~~~bash
curl -v --http2 https://grpc.example.test/
~~~

curl kiểm tra TLS/HTTP2 cơ bản, nhưng không tự tạo Protobuf request và gRPC trailers.

Nếu server bật reflection:

~~~bash
grpcurl -vv \
  -cacert /path/to/internal-ca.pem \
  grpc.example.test:443 list
~~~

Gọi method khi reflection tắt, dùng file proto:

~~~bash
grpcurl \
  -cacert /path/to/internal-ca.pem \
  -import-path ./proto \
  -proto helloworld.proto \
  -d '{"name":"Ada"}' \
  grpc.example.test:443 \
  helloworld.Greeter/SayHello
~~~

Trong lab h2c:

~~~bash
grpcurl -plaintext \
  -import-path ./proto \
  -proto helloworld.proto \
  -d '{"name":"Ada"}' \
  127.0.0.1:50051 \
  helloworld.Greeter/SayHello
~~~

`-plaintext` chỉ phù hợp endpoint h2c trong mạng lab. Không dùng để gọi backend production cần TLS. Khi reflection tắt, cần proto/descriptor đúng với server.

## 12. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra |
|---|---|---|
| TLS thành công nhưng gRPC báo protocol error | ALPN không chọn h2 hoặc proxy không hỗ trợ gRPC | `openssl s_client -alpn h2`, grpcurl |
| HTTP 400/404 | Location/path không khớp | `nginx -T`, service/method path |
| HTTP 502 | Backend refused, TLS verify lỗi hoặc upstream protocol lỗi | Error log, upstream address, grpc_ssl |
| HTTP 504 | Connect/read timeout hoặc backend im lặng | Timeout, timing, backend log |
| HTTP 200 nhưng RPC báo UNAVAILABLE | gRPC status trailer khác 0 | grpcurl và telemetry |
| UNIMPLEMENTED | Sai package/service/method hoặc backend không đăng ký method | Proto, path, backend |
| UNAUTHENTICATED | Token/credential thiếu hoặc sai | Metadata và auth middleware |
| PERMISSION_DENIED | Identity hợp lệ nhưng thiếu quyền | Authorization policy |
| DEADLINE_EXCEEDED | Deadline client hoặc downstream vượt ngân sách | Client deadline, trace, grpc_read_timeout |
| Stream idle bị ngắt | Read timeout, LB idle timeout hoặc server restart | Heartbeat và timeout các tầng |

Không sửa UNAVAILABLE bằng cách tăng timeout ngay lập tức. Lỗi có thể đến từ DNS, TCP, TLS, server unavailable, load shedding hoặc ứng dụng. Phân loại từng lớp trước khi thay cấu hình.

## 13. Checklist triển khai

1. Client kết nối qua HTTP/2 và ALPN h2 chưa?
2. Nginx có hỗ trợ HTTP/2 và gRPC module cần thiết không?
3. Cú pháp http2 phù hợp version đang chạy?
4. `grpc_pass` dùng đúng scheme `grpc://` hay `grpcs://`?
5. Backend hỗ trợ gRPC/HTTP2 trên port đã khai báo?
6. Location khớp chính xác service/method path?
7. Host/authority và metadata được đặt đúng?
8. TLS upstream có SNI, CA và `grpc_ssl_verify on`?
9. Timeout phù hợp deadline client và backend?
10. Streaming có flow control, heartbeat và cancellation?
11. Retry có giới hạn và an toàn theo idempotency?
12. Health check đo readiness gRPC hay chỉ TCP?
13. Log có upstream, timing, request ID và gRPC status từ telemetry ứng dụng?
14. Gateway/CDN phía trước hỗ trợ HTTP/2 gRPC và trailers?
15. Browser có cần gRPC-Web translation?

## 14. Bài tập thực hành và tự kiểm tra

1. Vẽ đường đi một unary RPC qua Nginx, đánh dấu HTTP/2 stream và trailers.
2. Vì sao listener chỉ phục vụ HTTP/1.1 không đáp ứng gRPC native dù TLS certificate hợp lệ?
3. Phân biệt `grpc://` và `grpcs://`.
4. Viết virtual host HTTP/2 cho gRPC theo cú pháp Nginx mới và cũ.
5. Route `/inventory.v1.Inventory/GetItem` tới upstream riêng.
6. Route exact method `/payments.v1.Payment/Authorize` và prefix các method khác.
7. Vì sao không dùng Upgrade/Connection của WebSocket cho gRPC?
8. Giải thích HTTP 200 đi cùng `grpc-status 14`.
9. Nginx log `$status=200` nhưng client báo UNAVAILABLE: cần xem telemetry nào?
10. Viết `grpc_set_header x-request-id` và giải thích correlation ID.
11. Phân biệt HTTP Host/authority với TLS SNI.
12. Viết cấu hình grpcs có SNI, CA và `grpc_ssl_verify on`.
13. Backend yêu cầu mTLS: certificate Nginx được gửi ở chặng nào?
14. So sánh grpc_connect/send/read timeout với deadline client.
15. Server-streaming gửi message mỗi 20 giây, read timeout 60 giây, stream kéo dài 10 phút: có nhất thiết timeout?
16. Client deadline hết nhưng backend đã commit DB: vì sao và cần idempotency nào?
17. Vì sao số TCP connection không nhất thiết bằng số HTTP/2 RPC streams?
18. Khi nào retry RPC có thể gây side effect trùng?
19. grpc_intercept_errors có xử lý grpc-status trailers như HTTP 503 không?
20. Client nhận UNIMPLEMENTED: kiểm tra package, service, method, location hay backend?
21. Vì sao curl --http2 không đủ gọi RPC Protobuf? Dùng grpcurl khi reflection tắt thế nào?
22. Viết openssl s_client kiểm tra SNI, hostname và ALPN h2.
23. Health service trả NOT_SERVING trong khi TCP port mở: vì sao TCP check chưa đủ?
24. Vì sao CDN chỉ hỗ trợ HTTP/1.1 không thể chuyển tiếp gRPC native?
25. Lập test matrix cho unary và ba kiểu streaming, ghi HTTP status, grpc-status, deadline, backend và cancellation.

Khi thực hành, ghi riêng **hostname/SNI**, **HTTP/2/ALPN**, **service/method path**, **upstream được chọn**, **HTTP status**, **gRPC status/trailers**, **deadline**, **thời gian connect/header/response** và **kết quả nghiệp vụ**. Phân biệt các lớp này giúp định tuyến đúng bằng `grpc_pass` và tìm lỗi ở transport, gateway hay service mà không nhầm HTTP 200 với RPC thành công.
