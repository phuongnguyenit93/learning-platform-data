# Kết nối grpc và grpcs tới upstream trong Nginx

Trong chương **gRPC** của module **NETWORK_PROXY_NGINX**, Nginx có thể đứng trước một hoặc nhiều dịch vụ gRPC để tiếp nhận RPC từ client, chọn backend, truyền metadata, áp dụng timeout và kết thúc TLS ở một hoặc hai chặng. Khi cấu hình, cần phân biệt rõ hai kiểu kết nối từ Nginx tới backend:

- **`grpc://`**: Nginx truyền gRPC qua HTTP/2 không mã hóa TLS (cleartext HTTP/2, thường gọi là h2c).
- **`grpcs://`**: Nginx truyền gRPC qua HTTP/2 được bảo vệ bằng TLS.

Đây là hai scheme của directive **`grpc_pass`** thuộc module `ngx_http_grpc_module`. Chúng xác định cách Nginx kết nối tới **upstream**; scheme không tự bật HTTPS ở phía client. Một client có thể gọi HTTPS tới Nginx, trong khi Nginx chuyển tiếp tới backend bằng `grpc://`. Ngược lại, client có thể kết nối tới một TLS listener khác, còn Nginx dùng `grpcs://` để bảo vệ chặng tới backend.

Bài học đặt trong bối cảnh Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; đồng thời kết nối với logging, timeout, kiểm soát truy cập, WebSocket và chẩn đoán lỗi trước backend.

Sau bài này, bạn có thể:

- Giải thích gRPC chạy trên HTTP/2 và vì sao cần module Nginx phù hợp.
- Phân biệt `grpc://`, `grpcs://`, TLS ở frontend và TLS ở upstream.
- Cấu hình `grpc_pass` tới một địa chỉ, upstream group hoặc Unix domain socket.
- Giữ nguyên đường dẫn service/method và chuyển tiếp metadata cần thiết.
- Bật xác minh certificate upstream bằng `grpc_ssl_verify`, `grpc_ssl_trusted_certificate`, `grpc_ssl_server_name` và `grpc_ssl_name`.
- Phân biệt mTLS ở client-facing listener với client certificate Nginx gửi tới gRPC backend.
- Chọn timeout phù hợp với unary RPC và streaming RPC.
- Thiết kế retry/cân bằng tải an toàn, tránh gửi lại RPC có tác dụng phụ.
- Kiểm tra bằng `grpcurl`, `openssl s_client`, access log và error log.
- Xây dựng lab có một backend plaintext và một backend TLS để so sánh cả hai scheme.

## 1. gRPC đi qua Nginx như thế nào?

gRPC là một framework RPC thường sử dụng Protocol Buffers để mô tả service/message và HTTP/2 để truyền request/response. Một lời gọi RPC thường có các thành phần:

- HTTP method thường là `POST`.
- HTTP/2 pseudo-header `:path` mang tên service và method.
- `content-type: application/grpc` hoặc biến thể phù hợp.
- Metadata của RPC được biểu diễn qua HTTP/2 headers.
- Payload được mã hóa theo protobuf và đóng khung theo định dạng gRPC.
- Trạng thái RPC thường được trả trong trailer, đặc biệt trường `grpc-status` và có thể có `grpc-message`.

Ví dụ một lời gọi:

```text
POST /acme.inventory.v1.Stock/GetItem
content-type: application/grpc
te: trailers
grpc-timeout: 3S
```

Đường dẫn `/acme.inventory.v1.Stock/GetItem` xác định service và method. Đây là **đường dẫn giao thức**, không phải URL REST tùy ý.

### 1.1. Sơ đồ hai chặng

```mermaid
flowchart LR
    C["gRPC client"] -->|"HTTP/2 + TLS hoặc h2c"| N["Nginx<br/>ngx_http_grpc_module"]
    N -->|"grpc://: HTTP/2 cleartext"| P["Plaintext gRPC backend"]
    N -->|"grpcs://: HTTP/2 + TLS"| S["TLS gRPC backend"]
```

Nginx nhận một request gRPC, chọn `location`, rồi dùng `grpc_pass` để chuyển tiếp tới gRPC server. Nếu upstream là một nhóm server, Nginx chọn peer theo thuật toán cân bằng tải và trạng thái upstream.

**`grpc://` và `grpcs://` nói về chặng Nginx → upstream.** Protocol ở chặng client → Nginx được quyết định riêng bởi listener, TLS và khả năng HTTP/2 của client.

### 1.2. gRPC không phải HTTP JSON thông thường

Một HTTP client thông thường có thể mở URL, gửi JSON và đọc status/body. Nhưng gRPC sử dụng framing protobuf, HTTP/2 và trailer. Vì vậy:

- `curl` thông thường không phải công cụ phù hợp để gọi RPC như một gRPC client hoàn chỉnh.
- `grpcurl` có thể đọc service reflection hoặc file `.proto`, chuyển JSON thành protobuf và gọi method.
- `grpc_pass` là directive dành cho gRPC; không thay bằng `proxy_pass http://...` chỉ vì cả hai cùng dùng HTTP.
- Một ứng dụng gRPC-Web trong browser không đồng nghĩa với native gRPC. gRPC-Web cần thành phần proxy/adapter hỗ trợ giao thức đó.

### 1.3. HTTP status và gRPC status là hai lớp khác nhau

Một RPC có thể hoàn tất với HTTP status `200` nhưng gRPC status trong trailer là `UNAVAILABLE`, `NOT_FOUND` hoặc một mã khác. Vì vậy:

- `$status` trong access log Nginx thường phản ánh HTTP status.
- `grpc-status` là trạng thái RPC ở trailer, không nên suy ra chỉ từ `$status`.
- Nginx chuyển tiếp trailer từ gRPC upstream tới client mà không diễn giải chúng như một mã lỗi HTTP thông thường.
- Khi chẩn đoán, cần xem kết quả từ `grpcurl` và log ứng dụng backend, không chỉ xem HTTP 200.

## 2. Module và phiên bản Nginx cần có

Module `ngx_http_grpc_module` được giới thiệu trong Nginx **1.13.10** và yêu cầu module `ngx_http_v2_module`. Hãy kiểm tra binary thực sự đang chạy:

```bash
nginx -v 2>&1
nginx -V 2>&1
```

Trong output build, tìm tùy chọn tương ứng với HTTP/2, ví dụ:

```text
--with-http_v2_module
```

Một số bản phân phối đóng gói module theo cách riêng; có thể không hiển thị chính xác cùng chuỗi build. Cần xác minh khả năng bằng tài liệu của binary và `nginx -t` với cấu hình thử nghiệm.

### 2.1. HTTP/2 ở listener client-facing

Nếu gRPC client kết nối HTTPS tới Nginx, listener phải hỗ trợ HTTP/2. Với Nginx mới có directive `http2` riêng (từ 1.25.1), có thể cấu hình:

```nginx
server {
    listen 443 ssl;
    http2 on;

    server_name grpc.example.test;

    ssl_certificate /etc/nginx/tls/grpc/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc/privkey.pem;

    location / {
        grpc_pass grpc://grpc_backend;
    }
}
```

Với các phiên bản cũ hơn, cú pháp thường gặp là:

```nginx
server {
    listen 443 ssl http2;
    server_name grpc.example.test;

    ssl_certificate /etc/nginx/tls/grpc/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc/privkey.pem;

    location / {
        grpc_pass grpc://grpc_backend;
    }
}
```

Tham số `http2` trong `listen` đã bị deprecated ở các phiên bản mới hơn. Chọn đúng cú pháp theo version; không ghép hai cách một cách tùy tiện.

### 2.2. TLS frontend không đồng nghĩa TLS upstream

Ví dụ:

```text
Client --HTTPS / HTTP2--> Nginx --grpc:// / h2c--> Backend
```

Kết nối client được mã hóa, nhưng đoạn từ Nginx tới backend là plaintext HTTP/2. Đây có thể là lựa chọn trong mạng nội bộ được bảo vệ bằng network policy, nhưng cần đánh giá rủi ro nghe lén, giả mạo backend và ranh giới mạng.

Nếu cần mã hóa cả hai chặng:

```text
Client --HTTPS / HTTP2--> Nginx --grpcs:// / TLS + HTTP2--> Backend
```

Khi đó Nginx phải xác minh certificate của backend theo một CA và hostname đáng tin. Chỉ dùng `grpcs://` chưa đủ nếu xác minh certificate bị tắt.

## 3. `grpc_pass` với `grpc://`

Cú pháp:

```nginx
location / {
    grpc_pass grpc://127.0.0.1:50051;
}
```

Hoặc tham chiếu một upstream group:

```nginx
upstream grpc_backend {
    server 10.20.0.11:50051;
    server 10.20.0.12:50051;
}

server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;

    ssl_certificate /etc/nginx/tls/grpc/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc/privkey.pem;

    location / {
        grpc_pass grpc://grpc_backend;
    }
}
```

`grpc://` dùng HTTP/2 không TLS giữa Nginx và backend. Nginx không thực hiện TLS handshake upstream ở chế độ này.

### 3.1. Khi nào dùng plaintext upstream?

Có thể cân nhắc khi:

- Nginx và backend nằm trong cùng host hoặc một mạng riêng đã được kiểm soát.
- Network policy/firewall giới hạn nguồn có thể kết nối tới cổng gRPC.
- Hạ tầng đã có lớp mã hóa/bảo vệ khác được đánh giá phù hợp.
- Dữ liệu và mô hình đe dọa cho phép truyền plaintext trên đoạn mạng đó.

Không coi “nằm trong VPC” hoặc “nằm trong Kubernetes cluster” tự động có nghĩa plaintext an toàn. Hãy đánh giá khả năng truy cập giữa workload, traffic capture, tenant boundary và chính sách tổ chức.

### 3.2. Plaintext upstream vẫn phải là HTTP/2

`grpc://` không có nghĩa gửi HTTP/1.1 tới backend. gRPC vẫn cần HTTP/2 framing. Backend phải lắng nghe và hỗ trợ gRPC qua HTTP/2 cleartext phù hợp với client Nginx.

Nếu backend chỉ nhận REST/HTTP/1.1, `grpc_pass grpc://...` không biến backend đó thành gRPC server. Cần một gRPC server hoặc gateway có khả năng chuyển đổi giao thức đúng thiết kế.

### 3.3. Địa chỉ IP, hostname và Unix socket

`grpc_pass` có thể tham chiếu địa chỉ IP/port, hostname/port, server group hoặc Unix domain socket:

```nginx
location / {
    grpc_pass grpc://grpc.internal.example:50051;
}
```

```nginx
location / {
    grpc_pass unix:/run/grpc/service.sock;
}
```

Khi hostname phân giải ra nhiều địa chỉ, Nginx có thể sử dụng các địa chỉ theo cơ chế round robin của module. Nếu dùng biến trong địa chỉ, cần hiểu quy tắc resolver và server group; không cho client tự chọn hostname upstream mà không có allowlist vì có thể tạo đường SSRF.

## 4. `grpc_pass` với `grpcs://`

Khi backend yêu cầu TLS:

```nginx
location / {
    grpc_pass grpcs://grpc.internal.example:50051;
}
```

Hoặc dùng upstream group:

```nginx
upstream grpc_tls_backend {
    server 10.20.0.21:50051;
    server 10.20.0.22:50051;
}

server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;

    ssl_certificate /etc/nginx/tls/grpc/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc/privkey.pem;

    location / {
        grpc_pass grpcs://grpc_tls_backend;
    }
}
```

`grpcs://` khiến Nginx tạo kết nối TLS tới gRPC upstream. Backend cần hỗ trợ gRPC trên HTTP/2 qua TLS.

**Điểm cần nhớ:** nếu upstream TLS dùng certificate nội bộ, Nginx cần CA tin cậy và hostname xác minh phù hợp. Đừng chỉ đổi `grpc://` thành `grpcs://` rồi bỏ qua xác minh danh tính.

## 5. Xác minh TLS của gRPC upstream

Các directive quan trọng:

| Directive | Tác dụng |
|---|---|
| `grpc_ssl_server_name on;` | Bật gửi SNI khi Nginx kết nối tới gRPC TLS upstream |
| `grpc_ssl_name name;` | Chỉ định tên dùng cho SNI và xác minh certificate upstream |
| `grpc_ssl_verify on;` | Bật xác minh certificate server upstream |
| `grpc_ssl_trusted_certificate file;` | File CA tin cậy dùng để xác minh certificate upstream |
| `grpc_ssl_verify_depth number;` | Giới hạn độ sâu chain |
| `grpc_ssl_protocols` | Giới hạn phiên bản TLS cho kết nối gRPC upstream |
| `grpc_ssl_certificate` / `grpc_ssl_certificate_key` | Client certificate/key Nginx trình lên backend khi cần mTLS |

Theo mặc định của module, `grpc_ssl_server_name` là `off` và `grpc_ssl_verify` cũng là `off`. Nếu muốn xác minh danh tính backend, cần bật rõ ràng.

### 5.1. Cấu hình upstream TLS có xác minh

```nginx
http {
    upstream grpc_tls_backend {
        server 10.20.0.21:50051;
        server 10.20.0.22:50051;
    }

    server {
        listen 443 ssl;
        http2 on;
        server_name grpc.example.test;

        ssl_certificate /etc/nginx/tls/grpc/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/grpc/privkey.pem;

        location / {
            grpc_pass grpcs://grpc_tls_backend;

            grpc_ssl_server_name on;
            grpc_ssl_name grpc.backend.internal;

            grpc_ssl_verify on;
            grpc_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
            grpc_ssl_verify_depth 2;
        }
    }
}
```

Trong ví dụ này:

1. Nginx chọn backend IP từ `grpc_tls_backend`.
2. Nginx mở TLS tới peer đã chọn.
3. `grpc_ssl_server_name on;` cho phép gửi SNI.
4. `grpc_ssl_name grpc.backend.internal;` đặt danh tính DNS mà backend certificate cần phù hợp.
5. `grpc_ssl_verify on;` yêu cầu xác minh chain.
6. `grpc_ssl_trusted_certificate` chỉ định CA được tin để dựng chain.

### 5.2. Vì sao phải đặt `grpc_ssl_name` khi dùng upstream group?

Nếu dùng:

```nginx
grpc_pass grpcs://grpc_tls_backend;
```

thì hostname trong địa chỉ `grpc_pass` có thể chỉ là tên nhóm upstream, không phải tên DNS xuất hiện trong SAN của certificate backend. Tài liệu Nginx quy định `grpc_ssl_name` mặc định lấy phần host của `grpc_pass`.

Do đó, khi certificate backend được cấp cho `grpc.backend.internal`, cần đặt rõ:

```nginx
grpc_ssl_server_name on;
grpc_ssl_name grpc.backend.internal;
```

Nếu không, Nginx có thể gửi tên SNI không phù hợp hoặc xác minh certificate theo tên không đúng với danh tính backend dự kiến.

### 5.3. Certificate chain và CA nội bộ

File `grpc_ssl_trusted_certificate` cần chứa CA certificates phù hợp để Nginx xác minh chain của backend. Với private PKI:

- CA root phải được tin theo chính sách.
- Backend cần gửi intermediate thích hợp nếu chain yêu cầu.
- SAN của certificate phải khớp `grpc_ssl_name`.
- Certificate phải còn hiệu lực và phù hợp mục đích TLS server.
- Đồng hồ Nginx/backend phải chính xác.

Không dùng certificate frontend của browser làm CA tin cậy cho backend chỉ vì chúng nằm cùng máy. Trust store của hai chặng TLS có thể khác nhau.

### 5.4. Không tắt xác minh để né lỗi

Cấu hình sau không phù hợp cho production nếu mục tiêu là xác minh danh tính backend:

```nginx
grpc_ssl_verify off;
```

Kết nối có thể vẫn được mã hóa, nhưng Nginx không xác minh certificate server theo chính sách mong muốn. Khi gặp lỗi, hãy xác định CA, SAN, SNI, thời hạn và chain. Chỉ bỏ verify trong một phép thử cô lập có chủ đích, không xem đó là bản sửa.

## 6. mTLS: ai xác thực ai?

Có thể có hai hướng xác thực client certificate khác nhau:

1. **Client → Nginx:** Nginx yêu cầu gRPC client trình certificate để xác thực client (mTLS ở frontend).
2. **Nginx → gRPC backend:** Nginx trình client certificate của chính nó để backend xác thực Nginx (mTLS ở upstream).

Đây là hai cấu hình độc lập.

### 6.1. Client certificate ở frontend

Ví dụ Nginx yêu cầu client certificate:

```nginx
server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;

    ssl_certificate /etc/nginx/tls/grpc/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc/privkey.pem;

    ssl_client_certificate /etc/nginx/tls/client-ca.pem;
    ssl_verify_client on;

    location / {
        grpc_pass grpc://grpc_backend;
    }
}
```

`ssl_client_certificate` khai báo CA được dùng để xác minh certificate client; `ssl_verify_client on;` yêu cầu client cung cấp certificate hợp lệ theo cấu hình. Đây là kiểm tra TLS ở phía kết nối vào Nginx.

### 6.2. Client certificate ở upstream

Nếu backend yêu cầu Nginx xác thực bằng client certificate:

```nginx
location / {
    grpc_pass grpcs://grpc_tls_backend;

    grpc_ssl_server_name on;
    grpc_ssl_name grpc.backend.internal;
    grpc_ssl_verify on;
    grpc_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;

    grpc_ssl_certificate /etc/nginx/tls/nginx-client.crt;
    grpc_ssl_certificate_key /etc/nginx/tls/nginx-client.key;
}
```

Certificate/key ở đây là **danh tính Nginx khi kết nối tới backend**, không phải certificate browser gửi cho Nginx. Backend phải tin CA cấp client certificate và áp dụng policy kiểm tra phù hợp.

Không đưa private key vào repository hoặc file cấu hình được đọc công khai. Bảo vệ quyền file, secret store và quy trình rotation.

## 7. Giữ nguyên gRPC service path và định tuyến bằng location

Một gRPC method thường có đường dẫn:

```text
/package.Service/Method
```

Ví dụ:

```text
/acme.inventory.v1.Stock/GetItem
/acme.inventory.v1.Stock/UpdateItem
/grpc.health.v1.Health/Check
```

Nginx có thể định tuyến theo prefix:

```nginx
server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;

    location /acme.inventory.v1.Stock/ {
        grpc_pass grpc://inventory_backend;
    }

    location /acme.billing.v1.Payments/ {
        grpc_pass grpcs://billing_backend;

        grpc_ssl_server_name on;
        grpc_ssl_name billing.grpc.internal;
        grpc_ssl_verify on;
        grpc_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;
    }
}
```

### 7.1. Không viết lại method path một cách tùy tiện

Với REST proxy, người vận hành đôi khi thay prefix URI trước khi chuyển backend. Với gRPC, path là định danh service/method được client và server thống nhất. Nếu rewrite sai, backend có thể trả lỗi method không tồn tại hoặc gRPC status không mong muốn.

Ví dụ client gọi:

```text
/acme.inventory.v1.Stock/GetItem
```

Backend phải nhận đúng method path đó, trừ khi hệ thống có một thiết kế gateway chuyển đổi tên service/method rõ ràng. Dùng `location` để match route, giữ nguyên path khi `grpc_pass` và kiểm thử bằng `grpcurl`.

### 7.2. Match chính xác hoặc theo service prefix

Có thể match một method cụ thể:

```nginx
location = /grpc.health.v1.Health/Check {
    grpc_pass grpc://health_backend;
}
```

Hoặc toàn bộ service:

```nginx
location /grpc.health.v1.Health/ {
    grpc_pass grpc://health_backend;
}
```

Nếu muốn route mọi RPC trong hệ thống qua cùng một upstream:

```nginx
location / {
    grpc_pass grpc://grpc_backend;
}
```

Không đặt một location REST tổng quát có `proxy_pass` bắt trước đường gRPC nếu không chủ đích. Kiểm tra thứ tự ưu tiên location và các regex/prefix đang dùng.

## 8. Chuyển tiếp metadata và header

gRPC metadata được truyền qua HTTP/2 headers. Ứng dụng thường dùng metadata cho:

- Authorization token.
- Request ID/correlation ID.
- Tenant hoặc routing context.
- Trace context.
- Client identity đã được xác thực và được phép chuyển tiếp.

Nginx có directive `grpc_set_header` để đặt hoặc bổ sung header gửi tới gRPC upstream:

```nginx
location / {
    grpc_pass grpc://grpc_backend;

    grpc_set_header Host $host;
    grpc_set_header X-Real-IP $remote_addr;
    grpc_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    grpc_set_header X-Forwarded-Proto $scheme;
    grpc_set_header X-Request-ID $request_id;
}
```

`grpc_set_header` hỗ trợ text và biến. Nếu giá trị là chuỗi rỗng, header đó không được gửi tới upstream. Những directive này được kế thừa từ cấp cấu hình trước nếu cấp hiện tại không định nghĩa `grpc_set_header` nào; khi khai báo ở cấp thấp hơn, cần kiểm tra lại các header muốn giữ.

### 8.1. Metadata không phải dữ liệu protobuf

Metadata nằm ở HTTP/2 headers/trailers; payload message nằm trong protobuf framing. Không nhầm `grpc_set_header` với việc sửa trường trong message protobuf.

Nếu backend yêu cầu metadata bắt buộc, kiểm tra key name, giá trị, quy tắc lowercase của HTTP/2/gRPC và nguồn tin cậy. Không chuyển tiếp một header client tùy ý rồi coi nó là danh tính đã được xác minh.

### 8.2. Authorization và client identity

Nếu Nginx xác thực client bằng mTLS hoặc một cơ chế auth phía trước, chỉ chuyển thông tin identity tới backend khi header đó được Nginx **ghi đè từ nguồn đã xác minh**. Không tin một header do client tự gửi như `X-Authenticated-User`.

Ví dụ nếu có một quy trình xác thực riêng đã tạo biến tin cậy:

```nginx
grpc_set_header X-Authenticated-Subject $verified_subject;
```

Biến `$verified_subject` chỉ là tên minh họa; cần được tạo bởi cơ chế xác thực thực tế. Không dùng một biến chưa tồn tại hoặc header đầu vào trực tiếp như bằng chứng quyền truy cập.

## 9. Upstream group và cân bằng tải gRPC

Nginx có thể dùng upstream group:

```nginx
upstream grpc_backend {
    server 10.20.0.11:50051;
    server 10.20.0.12:50051;
    server 10.20.0.13:50051;
}

server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;

    location / {
        grpc_pass grpc://grpc_backend;
    }
}
```

Nếu không khai báo thuật toán khác, Nginx dùng Round Robin. Có thể cân nhắc `least_conn` nếu đặc điểm tải khiến số kết nối/hoạt động đang mở là tín hiệu hữu ích:

```nginx
upstream grpc_backend {
    least_conn;

    server 10.20.0.11:50051;
    server 10.20.0.12:50051;
    server 10.20.0.13:50051;
}
```

### 9.1. Unary RPC và streaming RPC có hành vi tải khác nhau

- **Unary RPC:** một request và một response; thường kết thúc tương đối nhanh.
- **Server streaming:** client gửi một request, backend trả nhiều message.
- **Client streaming:** client gửi nhiều message trong một RPC.
- **Bidirectional streaming:** hai phía gửi nhiều message trong cùng RPC.

Một streaming RPC dài có thể giữ backend được chọn trong thời gian dài. Nginx không chuyển từng message của cùng một RPC sang peer khác; stream đó gắn với kết nối upstream đã được chọn cho RPC.

Vì vậy, với workload streaming, Round Robin theo request có thể tạo phân bố số stream và thời gian sử dụng tài nguyên không đều. `least_conn` có thể hữu ích trong một số trường hợp, nhưng không phải lúc nào cũng đại diện chính xác chi phí CPU hoặc số message.

### 9.2. Session affinity và state

Nếu backend lưu state phiên trong RAM cục bộ, request tiếp theo có thể cần quay lại cùng backend. gRPC channel/client connection không tự bảo đảm state nghiệp vụ được chia sẻ giữa các backend.

Ưu tiên thiết kế backend stateless hoặc dùng shared state store/replication. Nếu cần affinity, xác định key, cách duy trì khi node lỗi và tác động tới phân bố tải. Không giả định một HTTP/2 connection client tương ứng với đúng một backend cho mọi RPC nếu Nginx xử lý nhiều request/stream qua proxy.

### 9.3. Passive failure detection

Có thể đặt tham số peer:

```nginx
upstream grpc_backend {
    server 10.20.0.11:50051 max_fails=2 fail_timeout=10s;
    server 10.20.0.12:50051 max_fails=2 fail_timeout=10s;
}
```

Các tham số này hỗ trợ phát hiện lỗi thụ động dựa trên các lần giao tiếp upstream bị xem là thất bại. Chúng không phải active probe tự gửi request health định kỳ.

Với nhóm chỉ có một peer, cơ chế đánh dấu peer không khả dụng theo `max_fails`/`fail_timeout` có giới hạn; cần có peer thay thế thực sự nếu muốn failover.

### 9.4. Active health check không tự xuất hiện chỉ vì có grpc_pass

Một chương trình giám sát gọi `grpc.health.v1.Health/Check` mỗi vài giây có thể phát hiện backend lỗi và cảnh báo. Nhưng điều đó **không tự động** khiến Nginx OSS loại peer khỏi upstream group.

Muốn health state tác động tới routing, cần một cơ chế tích hợp được hỗ trợ: controller/service discovery cập nhật upstream, load balancer có active health checks phù hợp, hoặc một giải pháp điều phối rõ ràng. Kiểm tra tính năng theo đúng sản phẩm/module/phiên bản.

## 10. Timeout cho gRPC và streaming

Các directive quan trọng:

| Directive | Mặc định thường gặp | Ý nghĩa |
|---|---:|---|
| `grpc_connect_timeout` | 60s | Thời gian thiết lập kết nối tới gRPC upstream |
| `grpc_send_timeout` | 60s | Khoảng tối đa giữa hai lần ghi request tới upstream |
| `grpc_read_timeout` | 60s | Khoảng tối đa giữa hai lần đọc response từ upstream |

Ví dụ:

```nginx
location / {
    grpc_pass grpcs://grpc_backend;

    grpc_connect_timeout 3s;
    grpc_send_timeout 30s;
    grpc_read_timeout 90s;
}
```

Các timeout `grpc_send_timeout` và `grpc_read_timeout` là khoảng thời gian giữa hai hoạt động I/O liên tiếp, **không phải tổng thời gian tối đa của toàn RPC**.

### 10.1. Unary RPC

Với unary RPC ngắn, có thể chọn connect timeout thấp và read timeout đủ lớn cho tail latency hợp lệ. Nếu backend mất nhiều thời gian xử lý, hãy đo thời gian DB/dependency và deadline do client gửi thay vì chỉ tăng timeout Nginx.

### 10.2. Streaming RPC

Với server/client/bidirectional streaming, một RPC có thể kéo dài nhiều phút hoặc nhiều giờ. Nếu stream không gửi dữ liệu trong khoảng vượt `grpc_read_timeout`, Nginx có thể đóng kết nối upstream.

Khi thiết kế stream dài:

- Chọn read timeout phù hợp với khoảng im lặng hợp lệ.
- Dùng heartbeat/keepalive ở tầng ứng dụng nếu phù hợp.
- Xem xét deadline và cancellation từ client.
- Đảm bảo client xử lý reconnect/resume nếu kết nối bị đóng.
- Đo số stream đồng thời và tài nguyên backend.
- Có quy trình draining khi deploy hoặc bảo trì backend.

Một heartbeat HTTP/2 ở tầng transport không nhất thiết tương đương một message nghiệp vụ của gRPC. Cần phân biệt TCP keepalive, HTTP/2 PING và application-level heartbeat.

### 10.3. Deadline của gRPC và timeout Nginx

gRPC client có thể gửi deadline qua metadata `grpc-timeout`. Deadline là ngân sách thời gian cho RPC theo semantics gRPC; `grpc_read_timeout` của Nginx chỉ giới hạn khoảng im lặng giữa các lần đọc response upstream.

Ví dụ client đặt deadline 3 giây nhưng Nginx có read timeout 90 giây: backend/client gRPC vẫn có thể hủy RPC theo deadline trước khi Nginx timeout. Ngược lại, Nginx có thể đóng upstream nếu không có dữ liệu trong 90 giây dù client đặt deadline dài hơn.

Cần phối hợp deadline client, deadline backend và timeout gateway; không coi một directive timeout là thay thế mọi deadline ở tầng ứng dụng.

## 11. Retry và gRPC status

Nginx cung cấp các directive:

```nginx
grpc_next_upstream error timeout;
grpc_next_upstream_tries 2;
grpc_next_upstream_timeout 3s;
```

`grpc_next_upstream` xác định những lỗi giao tiếp upstream có thể khiến Nginx thử peer khác. Mặc định thường là `error timeout`.

### 11.1. Retry có giới hạn

- `error`: lỗi thiết lập kết nối, gửi request hoặc đọc response header.
- `timeout`: timeout trong các bước tương ứng.
- `invalid_header`: upstream trả response rỗng/không hợp lệ.
- Các giá trị `http_500`, `http_502`, `http_503`, `http_504` và `http_429` có thể được chọn nếu đó là HTTP status upstream mà chính sách muốn coi là unsuccessful attempt.
- `grpc_next_upstream_tries` giới hạn số lần thử.
- `grpc_next_upstream_timeout` giới hạn thời gian dành cho các lần thử lại.

HTTP status và gRPC status trailer là hai lớp khác nhau. Không thêm `http_503` chỉ vì một RPC trả trailer `grpc-status: UNAVAILABLE`; Nginx không tự xem mã gRPC trailer đó như HTTP 503.

### 11.2. Không retry RPC có side effect một cách mù quáng

gRPC thường dùng HTTP method `POST`. Nginx có quy tắc không retry request non-idempotent đã được gửi tới upstream trong các điều kiện nhất định, trừ khi bật rõ `non_idempotent`. Đừng bật tùy chọn này chỉ để tăng tỷ lệ thành công.

Ví dụ một RPC `CreatePayment` có thể đã ghi giao dịch ở backend A nhưng response bị mất trên mạng. Nếu retry sang B, giao dịch có thể được tạo lần nữa.

Thiết kế retry an toàn cần:

- Xác định method nào idempotent theo nghiệp vụ.
- Dùng idempotency key cho thao tác có side effect nếu phù hợp.
- Đảm bảo backend lưu và kiểm tra khóa idempotency.
- Đặt số lần thử và tổng thời gian rõ ràng.
- Tránh retry đồng thời ở client, Nginx và service mesh theo cách nhân số lần gọi.

### 11.3. Không thể retry sau khi response đã bắt đầu gửi cho client

Nếu Nginx đã gửi một phần response tới client, một lỗi xảy ra giữa stream không thể được sửa bằng cách chọn backend khác rồi phát lại toàn bộ response như chưa có gì. Điều này đặc biệt quan trọng với server streaming và bidirectional streaming.

Retry hữu ích nhất khi lỗi xảy ra sớm, trước khi response được chuyển tới client, và thao tác có thể được thực hiện an toàn.

## 12. gRPC health service, reflection và kiểm soát truy cập

### 12.1. Health checking

gRPC có service chuẩn `grpc.health.v1.Health`. Method `Check` có thể trả trạng thái như `SERVING` hoặc `NOT_SERVING`; `Watch` có thể stream thay đổi trạng thái.

Health service giúp monitoring và orchestrator kiểm tra readiness. Nhưng cần xác định endpoint có phản ánh khả năng phục vụ thật hay chỉ process đang sống.

- `SERVING` nên thể hiện backend sẵn sàng nhận loại RPC tương ứng.
- `NOT_SERVING` phù hợp khi startup, draining hoặc dependency bắt buộc không sẵn sàng.
- Probe không nên tạo truy vấn quá nặng hoặc gây tải lớn khi được gọi liên tục.

### 12.2. Server reflection

Reflection cho phép công cụ như `grpcurl` hỏi server về service/method descriptors mà không cần file proto riêng. Đây là tiện ích phát triển/chẩn đoán, không phải điều kiện bắt buộc để gRPC hoạt động.

Chỉ bật reflection trên endpoint được phép. Trong production, có thể giới hạn quyền truy cập bằng mạng nội bộ, mTLS hoặc policy phù hợp; không công khai metadata service nếu không có nhu cầu.

### 12.3. Không coi health/reflection là authorization

Một request `Health/Check` thành công không chứng minh người gọi có quyền gọi `Payments/Create`. Nginx có thể kiểm soát truy cập theo listener, mTLS, IP hoặc lớp auth phù hợp; backend vẫn phải kiểm tra authorization cho từng RPC.

Nếu cần xác thực người dùng bằng metadata token, hãy bảo đảm header được xác minh và backend kiểm tra quyền. SNI, Host, health status hay server reflection không thay thế authorization.

## 13. Logging và quan sát gRPC qua Nginx

Access log có thể ghi thông tin HTTP/upstream:

```nginx
http {
    log_format grpc_trace
        'time="$time_iso8601" '
        'client=$remote_addr '
        'host="$host" '
        'protocol="$server_protocol" '
        'status=$status '
        'request_time=$request_time '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect="$upstream_connect_time" '
        'upstream_response="$upstream_response_time" '
        '"$request"';

    server {
        listen 443 ssl;
        http2 on;
        server_name grpc.example.test;

        access_log /var/log/nginx/grpc-access.log grpc_trace;

        location / {
            grpc_pass grpc://grpc_backend;
        }
    }
}
```

Các trường:

| Trường | Ý nghĩa |
|---|---|
| `$server_protocol` | Protocol HTTP mà Nginx nhận, thường HTTP/2.0 với gRPC |
| `$status` | HTTP status của response |
| `$request_time` | Thời gian xử lý request theo cách Nginx đo |
| `$upstream_addr` | Backend peer đã được thử |
| `$upstream_status` | HTTP status từ upstream attempts |
| `$upstream_connect_time` | Thời gian kết nối upstream |
| `$upstream_response_time` | Thời gian nhận response upstream |

### 13.1. HTTP 200 không có nghĩa RPC thành công

Một dòng access log có thể cho thấy:

```text
protocol="HTTP/2.0" status=200 upstream_status="200"
```

Nhưng trailer gRPC có thể mang `grpc-status` khác 0. Nginx không nên được coi là nguồn duy nhất để xác định kết quả nghiệp vụ RPC. Kết hợp:

- Client-side `grpcurl` output và status.
- Application log có method, trace/request ID và gRPC status.
- Nginx access/error log với upstream peer và latency.
- Metrics gRPC như số call theo method/status, thời gian xử lý và số stream đang mở.

### 13.2. Tránh ghi metadata nhạy cảm

Không log toàn bộ Authorization metadata, cookie, payload protobuf hoặc private token chỉ để chẩn đoán. Ghi request ID, method/path, peer, status, latency và trace ID khi đủ; bảo vệ log và áp dụng thời hạn lưu phù hợp.

### 13.3. Error log

Những lỗi cần nhận biết:

- Không kết nối được backend.
- TLS handshake upstream thất bại.
- Certificate upstream không hợp lệ.
- Timeout gửi/đọc gRPC.
- Upstream trả response không hợp lệ.
- Không resolve được hostname.
- Không có peer khả dụng.

Đối chiếu error log với `$upstream_addr` và thời điểm RPC; đừng chỉ nhìn status cuối.

## 14. Lab tự chứa: Nginx nhận gRPC và chuyển tới grpc:// hoặc grpcs://

Lab dùng hai backend nhỏ cùng cung cấp gRPC Health service và Server Reflection:

- Backend plaintext: `127.0.0.1:50051`.
- Backend TLS: `127.0.0.1:50052`.
- Nginx frontend plaintext-upstream: `127.0.0.1:18443`.
- Nginx frontend TLS-upstream: `127.0.0.1:18444`.
- Cả hai frontend đều dùng TLS và HTTP/2 tới client, nhưng mỗi listener dùng scheme upstream khác nhau.

Lab cần Linux hoặc môi trường có Nginx hỗ trợ HTTP/2/gRPC, Go SDK, OpenSSL và `grpcurl`. Có thể chạy trong VM/container cô lập. Không dùng các cổng/PID/certificate production.

### 14.1. Chuẩn bị thư mục

```bash
mkdir -p /tmp/nginx-grpc-lab/certs
mkdir -p /tmp/nginx-grpc-lab/logs
cd /tmp/nginx-grpc-lab
```

Cần bảo đảm Nginx worker có quyền đọc certificate/key và ghi log. Các backend chỉ lắng nghe loopback để giới hạn phạm vi lab.

### 14.2. Tạo một Go gRPC server dùng Health và Reflection

Tạo file `server.go`:

```go
package main

import (
    "flag"
    "log"
    "net"

    "google.golang.org/grpc"
    "google.golang.org/grpc/credentials"
    health "google.golang.org/grpc/health"
    healthpb "google.golang.org/grpc/health/grpc_health_v1"
    "google.golang.org/grpc/reflection"
)

func main() {
    listenAddr := flag.String("listen", "127.0.0.1:50051", "listen address")
    certFile := flag.String("tls-cert", "", "TLS certificate PEM")
    keyFile := flag.String("tls-key", "", "TLS private key PEM")
    flag.Parse()

    listener, err := net.Listen("tcp", *listenAddr)
    if err != nil {
        log.Fatalf("listen: %v", err)
    }

    options := []grpc.ServerOption{}
    if *certFile != "" || *keyFile != "" {
        if *certFile == "" || *keyFile == "" {
            log.Fatal("both tls-cert and tls-key are required")
        }

        transportCredentials, err := credentials.NewServerTLSFromFile(
            *certFile,
            *keyFile,
        )
        if err != nil {
            log.Fatalf("load TLS credentials: %v", err)
        }
        options = append(options, grpc.Creds(transportCredentials))
    }

    server := grpc.NewServer(options...)

    healthServer := health.NewServer()
    healthServer.SetServingStatus(
        "",
        healthpb.HealthCheckResponse_SERVING,
    )
    healthpb.RegisterHealthServer(server, healthServer)

    reflection.Register(server)

    log.Printf("gRPC server listening on %s", *listenAddr)
    if err := server.Serve(listener); err != nil {
        log.Fatalf("serve: %v", err)
    }
}
```

Đây là server lab tối giản, không phải ứng dụng nghiệp vụ production. Nó đăng ký Health service và Reflection; chế độ TLS được bật khi truyền cả certificate và private key.

Khởi tạo Go module và tải dependency:

```bash
go mod init example.test/nginx-grpc-lab
go get google.golang.org/grpc
```

Các phiên bản thư viện thực tế phụ thuộc Go SDK và thời điểm thực hiện. Với môi trường cần tái lập, nên pin phiên bản dependency trong `go.mod` sau khi đã kiểm thử.

### 14.3. Tạo CA thử nghiệm

```bash
cd /tmp/nginx-grpc-lab/certs

openssl req -x509 -newkey rsa:2048 -nodes -sha256 \
  -keyout lab-ca.key \
  -out lab-ca.crt \
  -days 30 \
  -subj "/CN=Lab gRPC Root CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"
```

CA và private key này chỉ dành cho lab. Không đưa `lab-ca.key` vào repository hoặc trust store production.

### 14.4. Tạo certificate cho Nginx frontend

Tạo key và CSR:

```bash
openssl req -new -newkey rsa:2048 -nodes \
  -keyout front.key \
  -out front.csr \
  -subj "/CN=grpc.front.test"
```

Tạo extension:

```bash
cat > front.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:grpc.front.test
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
EOF
```

Ký bằng CA lab:

```bash
openssl x509 -req -in front.csr \
  -CA lab-ca.crt -CAkey lab-ca.key -CAcreateserial \
  -out front.crt -days 7 -sha256 \
  -extfile front.ext
```

### 14.5. Tạo certificate cho TLS gRPC backend

Tạo key và CSR:

```bash
openssl req -new -newkey rsa:2048 -nodes \
  -keyout backend.key \
  -out backend.csr \
  -subj "/CN=grpc.backend.test"
```

Tạo extension:

```bash
cat > backend.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:grpc.backend.test
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
EOF
```

Ký bằng CA lab:

```bash
openssl x509 -req -in backend.csr \
  -CA lab-ca.crt -CAkey lab-ca.key -CAcreateserial \
  -out backend.crt -days 7 -sha256 \
  -extfile backend.ext
```

Kiểm tra SAN và thời hạn:

```bash
openssl x509 -in front.crt -noout -dates -ext subjectAltName
openssl x509 -in backend.crt -noout -dates -ext subjectAltName
```

### 14.6. Chạy hai backend

Mở terminal thứ nhất tại thư mục `/tmp/nginx-grpc-lab`, chạy backend plaintext:

```bash
go run server.go -listen 127.0.0.1:50051
```

Mở terminal thứ hai, chạy backend TLS:

```bash
go run server.go \
  -listen 127.0.0.1:50052 \
  -tls-cert /tmp/nginx-grpc-lab/certs/backend.crt \
  -tls-key /tmp/nginx-grpc-lab/certs/backend.key
```

Cả hai backend cung cấp cùng service `grpc.health.v1.Health` và reflection, nhưng transport khác nhau.

### 14.7. Kiểm tra backend trực tiếp bằng grpcurl

Plaintext:

```bash
grpcurl -plaintext 127.0.0.1:50051 list
```

TLS:

```bash
grpcurl \
  -cacert /tmp/nginx-grpc-lab/certs/lab-ca.crt \
  -authority grpc.backend.test \
  127.0.0.1:50052 list
```

Nếu lệnh TLS báo lỗi certificate, kiểm tra SAN, CA file, hostname authority và thời gian hệ thống. Không thêm `-insecure` như một cách sửa lâu dài.

Gọi Health/Check trực tiếp:

```bash
grpcurl -plaintext \
  -d '{"service":""}' \
  127.0.0.1:50051 \
  grpc.health.v1.Health/Check
```

```bash
grpcurl \
  -cacert /tmp/nginx-grpc-lab/certs/lab-ca.crt \
  -authority grpc.backend.test \
  -d '{"service":""}' \
  127.0.0.1:50052 \
  grpc.health.v1.Health/Check
```

Kết quả mong đợi có trạng thái `SERVING`. Nếu server reflection không hoạt động, `grpcurl list` không thể khám phá schema; khi đó cần cung cấp file proto hoặc protoset phù hợp.

### 14.8. Cấu hình Nginx đầy đủ

Lưu file `/tmp/nginx-grpc-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-grpc-lab/nginx.pid;
error_log /tmp/nginx-grpc-lab/logs/error.log notice;

events {
    worker_connections 512;
}

http {
    log_format grpc_lab
        'time="$time_iso8601" '
        'protocol="$server_protocol" '
        'host="$host" '
        'status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'connect="$upstream_connect_time" '
        'response="$upstream_response_time" '
        '"$request"';

    access_log /tmp/nginx-grpc-lab/logs/access.log grpc_lab;

    upstream grpc_plain_backend {
        server 127.0.0.1:50051;
    }

    upstream grpc_tls_backend {
        server 127.0.0.1:50052;
    }

    # Client -> Nginx: TLS/HTTP2
    # Nginx -> backend: grpc:// (HTTP/2 cleartext)
    server {
        listen 127.0.0.1:18443 ssl;
        http2 on;
        server_name grpc.front.test;

        ssl_certificate /tmp/nginx-grpc-lab/certs/front.crt;
        ssl_certificate_key /tmp/nginx-grpc-lab/certs/front.key;

        location / {
            grpc_pass grpc://grpc_plain_backend;

            grpc_set_header Host $host;
            grpc_set_header X-Real-IP $remote_addr;
            grpc_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            grpc_set_header X-Forwarded-Proto $scheme;

            grpc_connect_timeout 3s;
            grpc_send_timeout 30s;
            grpc_read_timeout 90s;
        }
    }

    # Client -> Nginx: TLS/HTTP2
    # Nginx -> backend: grpcs:// (TLS/HTTP2, certificate verified)
    server {
        listen 127.0.0.1:18444 ssl;
        http2 on;
        server_name grpc.front.test;

        ssl_certificate /tmp/nginx-grpc-lab/certs/front.crt;
        ssl_certificate_key /tmp/nginx-grpc-lab/certs/front.key;

        location / {
            grpc_pass grpcs://grpc_tls_backend;

            grpc_ssl_server_name on;
            grpc_ssl_name grpc.backend.test;
            grpc_ssl_verify on;
            grpc_ssl_trusted_certificate /tmp/nginx-grpc-lab/certs/lab-ca.crt;
            grpc_ssl_verify_depth 2;

            grpc_set_header Host $host;
            grpc_set_header X-Real-IP $remote_addr;
            grpc_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            grpc_set_header X-Forwarded-Proto $scheme;

            grpc_connect_timeout 3s;
            grpc_send_timeout 30s;
            grpc_read_timeout 90s;
        }
    }
}
```

Cả hai listener dùng cùng certificate frontend vì SAN `grpc.front.test`. Listener `18443` dùng plaintext upstream; listener `18444` dùng TLS upstream và xác minh backend bằng CA lab.

Đây là cấu hình độc lập cho instance lab, không phải fragment để dán vào một `http` block đang tồn tại. Nếu phiên bản Nginx cũ không nhận `http2 on;`, dùng cú pháp listener HTTP/2 tương ứng với version.

### 14.9. Kiểm tra và khởi động Nginx lab

```bash
nginx -t \
  -c /tmp/nginx-grpc-lab/nginx.conf \
  -p /tmp/nginx-grpc-lab/
```

`nginx -t` chỉ kiểm tra cấu hình và một số tài nguyên; nó không khởi động instance. Nếu cấu hình hợp lệ và cổng loopback chưa bị chiếm:

```bash
nginx \
  -c /tmp/nginx-grpc-lab/nginx.conf \
  -p /tmp/nginx-grpc-lab/
```

Không khởi chạy thêm một instance nếu lab đã hoạt động. Khi sửa cấu hình, luôn kiểm tra và reload đúng `-c`/`-p` để tránh tác động nhầm Nginx production.

### 14.10. Gọi backend plaintext qua Nginx

Client kết nối tới Nginx bằng TLS, Nginx chuyển tiếp bằng `grpc://`:

```bash
grpcurl \
  -cacert /tmp/nginx-grpc-lab/certs/lab-ca.crt \
  -authority grpc.front.test \
  127.0.0.1:18443 \
  list
```

Gọi Health/Check:

```bash
grpcurl \
  -cacert /tmp/nginx-grpc-lab/certs/lab-ca.crt \
  -authority grpc.front.test \
  -d '{"service":""}' \
  127.0.0.1:18443 \
  grpc.health.v1.Health/Check
```

Nếu thành công, client đã xác minh certificate frontend và gọi được backend plaintext thông qua Nginx. Chặng Nginx → backend vẫn không mã hóa TLS.

### 14.11. Gọi backend TLS qua Nginx

Client vẫn kết nối tới frontend certificate `grpc.front.test`, nhưng Nginx sử dụng `grpcs://` và xác minh backend:

```bash
grpcurl \
  -cacert /tmp/nginx-grpc-lab/certs/lab-ca.crt \
  -authority grpc.front.test \
  127.0.0.1:18444 \
  list
```

Gọi Health/Check:

```bash
grpcurl \
  -cacert /tmp/nginx-grpc-lab/certs/lab-ca.crt \
  -authority grpc.front.test \
  -d '{"service":""}' \
  127.0.0.1:18444 \
  grpc.health.v1.Health/Check
```

Nếu chặng upstream bị lỗi certificate, Nginx thường ghi nguyên nhân vào error log và client có thể nhận lỗi gateway. Kiểm tra `grpc_ssl_name`, SAN `grpc.backend.test`, CA lab và `grpc_ssl_verify` trước khi điều chỉnh timeout.

### 14.12. Cố ý tạo lỗi SNI upstream

Trong listener `18444`, tạm đổi:

```nginx
grpc_ssl_name wrong.backend.test;
```

Chạy `nginx -t`, reload đúng instance lab rồi gọi lại `grpcurl`. Certificate backend chỉ có SAN `grpc.backend.test` nên xác minh hostname phải thất bại.

Khôi phục:

```nginx
grpc_ssl_name grpc.backend.test;
```

Kiểm tra và reload lại. Phép thử cho thấy **TCP có thể kết nối tới đúng IP nhưng TLS vẫn thất bại vì danh tính hostname không khớp**.

### 14.13. Quan sát log và peer

```bash
tail -n 30 /tmp/nginx-grpc-lab/logs/access.log
tail -n 50 /tmp/nginx-grpc-lab/logs/error.log
```

So sánh request tới `18443` và `18444`:

- `$upstream_addr` cho biết peer được Nginx chọn.
- `$upstream_status` cho biết HTTP status upstream.
- `$upstream_connect_time` và `$upstream_response_time` giúp tìm lỗi kết nối/chậm.
- `$status` là HTTP status cuối, không nhất thiết phản ánh `grpc-status` trailer.

Dùng `grpcurl` để xác nhận RPC status thật sự. Đừng kết luận RPC thành công chỉ vì access log có HTTP 200.

### 14.14. Dừng lab

Dừng đúng instance:

```bash
nginx -s quit \
  -c /tmp/nginx-grpc-lab/nginx.conf \
  -p /tmp/nginx-grpc-lab/
```

Xác nhận Nginx lab đã dừng trước khi dọn thư mục. Dừng hai Go server bằng cách kết thúc đúng hai tiến trình lab. Không gửi lệnh stop tới PID production.

## 15. Lỗi thường gặp khi kết nối grpc/grpcs

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `unknown directive "grpc_pass"` | Build/module không có gRPC module hoặc binary khác dự kiến | `nginx -V`, package/module, version |
| `grpc_pass` không hoạt động với backend HTTP/1.1 | Backend không phục vụ gRPC/HTTP2 | Xác minh backend gRPC và HTTP/2 |
| Client báo protocol/HTTP2 error | Listener Nginx chưa bật HTTP/2 hoặc module thiếu | `http2 on`/cú pháp version, ALPN, build |
| `grpc://` connect được nhưng RPC lỗi | Sai method path, backend không có service hoặc payload/schema sai | `grpcurl list/describe`, path và proto |
| `grpcs://` báo handshake failure | TLS protocol, certificate, SNI, CA hoặc backend không nghe TLS | Error log, `grpc_ssl_*`, `openssl s_client` |
| Certificate verify failed | CA không tin hoặc chain thiếu | `grpc_ssl_trusted_certificate`, chain backend |
| Certificate hostname mismatch | `grpc_ssl_name` không khớp SAN | Đặt đúng danh tính backend và bật SNI |
| Nginx kết nối đúng IP nhưng nhận default certificate | `grpc_ssl_server_name` đang off hoặc SNI sai | Bật SNI, kiểm tra `grpc_ssl_name` |
| Client nhận HTTP 502 | Upstream connection/TLS/protocol lỗi | Error log, peer, connect time |
| Client nhận HTTP 504 | Timeout kết nối/đọc upstream hoặc mạng | `grpc_connect_timeout`, `grpc_read_timeout` |
| Unary RPC chạy, streaming bị ngắt | Khoảng im lặng vượt read timeout hoặc connection bị đóng | Heartbeat, read timeout, stream lifecycle |
| Health Check trả SERVING nhưng method nghiệp vụ lỗi | Health endpoint không phản ánh dependency/method đó | Readiness contract, backend logs |
| Access log status 200 nhưng grpcurl báo lỗi | gRPC status trailer khác 0 | Đọc gRPC status, không chỉ HTTP status |
| Retry tạo thao tác trùng | RPC có side effect bị retry sau khi backend đã xử lý | Idempotency key, retry policy |
| Nhiều RPC bị phân bố lệch | Stream dài, thuật toán/peer state hoặc traffic không đều | Peer metrics, active streams, balancing |
| Reflection list không hoạt động | Backend không bật reflection hoặc reflection bị chặn | Dùng proto/protoset, cấu hình reflection |
| Client gửi gRPC-Web nhưng Nginx dùng grpc_pass | Giao thức client không phải native gRPC | Dùng gateway/adapter hỗ trợ gRPC-Web |
| Nginx không resolve hostname upstream | DNS/resolver hoặc hostname sai | DNS trong đúng network namespace và config |
| Một backend lỗi nhưng peer khác không được thử | Retry policy/tries/response đã bắt đầu hoặc RPC không an toàn để retry | `grpc_next_upstream`, method semantics, log |

### 15.1. Phân biệt HTTP 502/504 với gRPC status

HTTP 502/504 thường cho biết gateway không thể kết nối hoặc nhận response upstream theo điều kiện timeout/lỗi. gRPC status như `UNAVAILABLE`, `DEADLINE_EXCEEDED`, `NOT_FOUND` được truyền trong protocol gRPC.

Một HTTP 200 với trailer `grpc-status: 14` là một RPC thất bại ở tầng gRPC nhưng không phải HTTP 502. Cần xác định lỗi xảy ra ở gateway hay trong ứng dụng backend.

### 15.2. Phân biệt lỗi frontend với lỗi upstream

- Nếu client không hoàn thành TLS tới Nginx: xem certificate frontend, SNI, listener, ALPN.
- Nếu client hoàn thành TLS nhưng gRPC protocol không được chấp nhận: xem HTTP/2 module/listener và client.
- Nếu Nginx nhận RPC nhưng không kết nối được backend: xem `grpc_pass`, upstream address, port và network.
- Nếu `grpcs` handshake lỗi: xem SNI, certificate, CA và TLS policy upstream.
- Nếu backend nhận request nhưng trả gRPC error: xem method, metadata, deadline và application logs.

## 16. Bảo mật khi proxy gRPC

### 16.1. Bảo vệ cả hai chặng

Nếu dữ liệu nhạy cảm đi qua mạng giữa Nginx và backend, cân nhắc `grpcs://` và xác minh certificate. TLS mã hóa traffic nhưng chỉ bảo vệ danh tính khi xác minh certificate được bật và cấu hình đúng.

### 16.2. Không mở reflection/health service rộng hơn cần thiết

Reflection giúp khám phá schema, health service giúp probe. Cả hai có thể hữu ích nhưng không nên mặc định công khai tới mọi client Internet. Giới hạn qua network, mTLS hoặc policy xác thực phù hợp.

### 16.3. Kiểm soát metadata

Không chuyển tiếp header tùy ý thành identity. Xác thực token và quyền ở tầng phù hợp; nếu Nginx thêm metadata đã xác minh, phải ghi đè giá trị client có thể tự gửi.

### 16.4. Rate limiting và concurrency

Một gRPC stream có thể sống lâu và giữ tài nguyên. Cân nhắc `limit_conn`, `limit_req` ở Nginx, giới hạn phía ứng dụng, quota theo tenant và giới hạn số stream/request. Đảm bảo key giới hạn lấy từ nguồn đáng tin cậy; NAT có thể khiến nhiều client dùng chung một IP.

### 16.5. Bảo vệ private key và CA

- Private key frontend/backend client certificate không đưa vào repository.
- CA private key chỉ được sử dụng trong hệ thống PKI.
- Trust bundle chỉ chứa CA được phê duyệt.
- Gia hạn/rotation certificate cần kiểm tra qua mạng và rollback.
- Log không được chứa token hoặc payload nhạy cảm.

## 17. Bài tập vận dụng có đáp án

### Bài 1. Phân biệt hai scheme

Một Nginx nhận gRPC client qua HTTPS nhưng dùng `grpc_pass grpc://grpc_backend;`. Chặng nào được mã hóa?

**Đáp án:** Client → Nginx được mã hóa TLS. Nginx → backend dùng HTTP/2 cleartext vì `grpc://`. Muốn mã hóa chặng upstream, dùng `grpcs://` và cấu hình xác minh certificate.

### Bài 2. Backend chỉ hỗ trợ HTTP/1.1

Có thể dùng `grpc_pass grpc://rest_backend;` để gửi RPC tới một REST server HTTP/1.1 không?

**Đáp án:** Không. `grpc://` vẫn yêu cầu gRPC qua HTTP/2. REST server cần một gateway/adapter chuyển đổi giao thức nếu muốn nhận lời gọi từ gRPC client.

### Bài 3. SNI upstream

Upstream group tên `grpc_tls_backend` nhưng certificate backend có SAN `grpc.backend.internal`. Cần cấu hình gì?

**Đáp án:** Bật `grpc_ssl_server_name on;` và đặt `grpc_ssl_name grpc.backend.internal;`, đồng thời bật `grpc_ssl_verify on;` và cung cấp CA phù hợp.

### Bài 4. Mã HTTP 200

Access log ghi HTTP 200 nhưng `grpcurl` trả `Unavailable`. Có mâu thuẫn không?

**Đáp án:** Không. HTTP status và gRPC status trailer là hai lớp khác nhau. RPC có thể thất bại ở tầng gRPC dù HTTP response status là 200.

### Bài 5. Timeout streaming

Một server stream gửi message mỗi 20 giây nhưng `grpc_read_timeout` là 15 giây. Điều gì có thể xảy ra?

**Đáp án:** Khoảng im lặng giữa hai lần đọc vượt timeout, Nginx có thể đóng kết nối. Cần điều chỉnh timeout phù hợp hoặc thiết kế heartbeat/message theo hợp đồng ứng dụng.

### Bài 6. Retry RPC tạo đơn hàng

Nginx có `grpc_next_upstream error timeout`. RPC `CreateOrder` có thể đã tạo đơn ở backend A nhưng response bị mất. Có thể bật `non_idempotent` để tăng tỷ lệ thành công không?

**Đáp án:** Không nên bật mù quáng. Có thể tạo đơn trùng. Cần idempotency key và hợp đồng nghiệp vụ an toàn trước khi retry.

### Bài 7. Reflection không hoạt động

`grpcurl list` báo không lấy được service descriptors. Có chắc `grpc_pass` sai không?

**Đáp án:** Không. Backend có thể chưa bật server reflection hoặc bị chặn. Có thể dùng file proto/protoset để gọi method; kiểm tra Health service và method thực tế riêng.

### Bài 8. HTTP/2 frontend, gRPC upstream

Browser/client dùng HTTP/2 tới Nginx; backend cũng là gRPC. Có nên dùng `proxy_pass http://...` không?

**Đáp án:** Dùng `grpc_pass` với scheme phù hợp. Module gRPC xử lý gRPC framing/trailer và chuyển tiếp tới gRPC server. `proxy_pass` dành cho HTTP proxy thông thường.

### Bài 9. Một backend bị lỗi

Upstream có hai peer, một peer không kết nối được. Điều kiện nào cho phép Nginx thử peer tiếp theo?

**Đáp án:** Lỗi phải thuộc chính sách `grpc_next_upstream`, còn số lần/thời gian thử cho phép, và chưa có response nào được gửi cho client. Cũng cần peer còn lại khỏe.

### Bài 10. Health check SERVING

Health service trả `SERVING` nhưng một method nghiệp vụ vẫn lỗi vì database. Có thể kết luận backend khỏe toàn diện không?

**Đáp án:** Không. Health endpoint chỉ phản ánh những điều kiện mà ứng dụng thiết kế để kiểm tra. Readiness cần phù hợp loại request, nhưng không nên biến probe thành truy vấn quá nặng.

### Bài 11. TLS upstream nhưng verify off

Nginx dùng `grpcs://`, traffic được mã hóa nhưng `grpc_ssl_verify off;`. Danh tính backend có được xác minh không?

**Đáp án:** Không theo cơ chế certificate verification. Cần bật verify, chỉ định CA tin cậy và tên/SNI phù hợp.

### Bài 12. Streaming và cân bằng tải

Một backend nhận một bidirectional stream kéo dài 30 phút. Nginx có chuyển các message tiếp theo sang backend khác khi tải tăng không?

**Đáp án:** Không. Một RPC stream đã được gắn với upstream được chọn. Muốn phân phối lại, cần client kết thúc/reconnect hoặc thiết kế application-level streaming/resume.

### Bài 13. HTTP 503 và gRPC UNAVAILABLE

Backend trả HTTP 200 nhưng trailer `grpc-status` là `UNAVAILABLE`. Thêm `http_503` vào `grpc_next_upstream` có giúp retry không?

**Đáp án:** Không dựa trên gRPC trailer. `http_503` xét HTTP status response của upstream, không tự chuyển gRPC status trailer thành HTTP 503.

### Bài 14. Client certificate

Backend yêu cầu mTLS từ Nginx. Directive nào cấu hình client identity ở chặng upstream?

**Đáp án:** `grpc_ssl_certificate` và `grpc_ssl_certificate_key`. Để xác minh server backend vẫn cần `grpc_ssl_verify`, `grpc_ssl_trusted_certificate` và SNI/name phù hợp.

### Bài 15. Gọi bằng grpcurl qua Nginx

Muốn thử frontend certificate tự ký do CA lab cấp và ép authority là `grpc.front.test` khi kết nối tới loopback, dùng cách nào?

**Đáp án:** Dùng `grpcurl -cacert lab-ca.crt -authority grpc.front.test 127.0.0.1:18443 list`. `-authority` đặt HTTP/2 authority và server name dùng cho TLS verification; `-cacert` cung cấp root CA lab.

## 18. Checklist triển khai grpc/grpcs

- [ ] Nginx binary có `ngx_http_grpc_module` và `ngx_http_v2_module`.
- [ ] Listener client-facing hỗ trợ HTTP/2 và TLS theo yêu cầu.
- [ ] Đã xác định rõ chặng client → Nginx và Nginx → upstream.
- [ ] `grpc://` chỉ dùng khi plaintext upstream được chấp nhận theo mô hình đe dọa.
- [ ] `grpcs://` được cấu hình SNI, tên xác minh, CA và verify.
- [ ] Nếu dùng upstream group, `grpc_ssl_name` khớp SAN backend thay vì tên nhóm tùy tiện.
- [ ] Client certificate/key cho mTLS upstream được bảo vệ.
- [ ] `location` match đúng service/method path; không rewrite path sai.
- [ ] Metadata được giới hạn, xác thực và không tin header client tùy ý.
- [ ] Timeout connect/send/read phù hợp unary và streaming.
- [ ] Deadline gRPC của client/backend được phối hợp với timeout gateway.
- [ ] Retry có số lần/thời gian giới hạn và không gây side effect trùng.
- [ ] Đã cân nhắc stream dài, draining và reconnect khi deploy.
- [ ] Health/reflection chỉ mở cho phạm vi được phép.
- [ ] Access log ghi peer, HTTP status, latency và request ID; application log ghi gRPC status.
- [ ] Đã kiểm thử cả plaintext và TLS upstream bằng `grpcurl`.
- [ ] Đã kiểm thử certificate mismatch, CA thiếu, timeout và backend không sẵn sàng.
- [ ] Đã chạy `nginx -t` và reload đúng instance.
- [ ] Đã xác minh RPC thực tế sau deploy, không chỉ kiểm tra cú pháp.

## 19. Tổng kết

`grpc://` và `grpcs://` là hai cách Nginx kết nối tới gRPC upstream qua HTTP/2:

- `grpc://` truyền gRPC bằng HTTP/2 cleartext.
- `grpcs://` truyền gRPC bằng HTTP/2 qua TLS.

Một triển khai đúng cần phân biệt TLS frontend và TLS upstream. Với `grpcs://`, hãy bật `grpc_ssl_server_name` khi cần SNI, đặt `grpc_ssl_name` theo hostname trong certificate, bật `grpc_ssl_verify` và cung cấp CA phù hợp. Nếu backend yêu cầu mTLS, dùng `grpc_ssl_certificate` và `grpc_ssl_certificate_key` cho danh tính của Nginx ở chặng upstream.

`grpc_pass` cần đúng module HTTP/2/gRPC, giữ nguyên service/method path, chuyển metadata phù hợp và đặt timeout theo loại RPC. Streaming RPC có thể giữ kết nối lâu; retry không thể sửa response đã bắt đầu gửi và có thể tạo side effect trùng nếu method không idempotent.

Một phép kiểm tra hoàn chỉnh cần chứng minh **client xác minh được frontend, Nginx kết nối đúng upstream, TLS upstream được xác minh nếu dùng grpcs, và RPC trả gRPC status như mong đợi**. HTTP 200 hoặc `nginx -t` thành công riêng lẻ không đủ chứng minh toàn bộ luồng gRPC hoạt động.

## Tài liệu tham khảo

- [NGINX — ngx_http_grpc_module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html)
- [NGINX — ngx_http_v2_module](https://nginx.org/en/docs/http/ngx_http_v2_module.html)
- [NGINX — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [gRPC — Core concepts, architecture and lifecycle](https://grpc.io/docs/what-is-grpc/core-concepts/)
- [gRPC — Health Checking](https://grpc.io/docs/guides/health-checking/)
- [gRPC — Server Reflection](https://grpc.io/docs/guides/reflection/)
- [gRPCurl — Command-line tool for gRPC](https://github.com/fullstorydev/grpcurl)
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113)
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446)
