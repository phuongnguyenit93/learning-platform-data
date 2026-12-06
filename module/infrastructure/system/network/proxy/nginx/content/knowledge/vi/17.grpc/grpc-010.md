# Kiểm thử gRPC qua Nginx bằng grpcurl

## 1. Mục tiêu: kiểm tra trọn đường đi của một RPC

Trong chương **gRPC** của module **NETWORK_PROXY_NGINX**, người học thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS. Nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

Khi một dịch vụ gRPC chạy phía sau Nginx, kiểm tra bằng cách gọi thẳng backend chưa đủ. Cần xác nhận client thiết lập được HTTP/2 tới Nginx, Nginx định tuyến đúng phương thức RPC tới upstream, TLS và authority phù hợp, metadata được chuyển tiếp, timeout đủ cho kiểu RPC và response/trailer tới được client.

`grpcurl` là công cụ dòng lệnh để khám phá service và gọi phương thức gRPC. Công cụ nhận dữ liệu đầu vào dạng JSON hoặc protobuf text, dùng mô tả schema để mã hóa thành Protocol Buffers trên đường truyền và giải mã response để hiển thị dễ đọc. Nó hỗ trợ server reflection, file `.proto`, file descriptor `protoset`, TLS, mutual TLS và các kiểu streaming.

Sau bài này, bạn có thể:

1. Giải thích vì sao cần HTTP/2 và Nginx `grpc_pass` khi proxy gRPC.
2. Phân biệt đường client → Nginx và Nginx → upstream, gồm h2c và TLS.
3. Dùng `grpcurl` để liệt kê service, mô tả method và gọi RPC.
4. Chọn schema từ server reflection, file `.proto` hoặc `protoset`.
5. Kiểm thử unary, server streaming, client streaming và bidirectional streaming.
6. Gửi metadata, đặt `:authority`, deadline, CA và client certificate đúng cách.
7. Đọc gRPC status/trailer, timeout và log upstream để tìm lỗi ở đúng tầng.
8. Tạo lab có gRPC Greeter phía sau Nginx và kiểm tra trực tiếp lẫn qua proxy.

> **Phạm vi:** Bài tập trung vào Nginx HTTP gRPC module và `grpcurl`. Các địa chỉ, hostname, certificate và tên dịch vụ trong ví dụ là dữ liệu lab; thay bằng thông tin của môi trường do bạn quản lý.

## 2. Đường đi của gRPC qua Nginx

### 2.1. gRPC dùng HTTP/2 và Protocol Buffers

Một RPC gRPC thông thường được đóng gói trong HTTP/2. Đường truyền có thể gồm:

```mermaid
flowchart LR
    C["grpcurl / Application client"] -->|"HTTP/2 + TLS hoặc h2c"| N["Nginx"]
    N -->|"HTTP/2 + h2c hoặc TLS"| U["gRPC upstream"]
    U -->|"Protobuf message + gRPC status/trailers"| N
    N --> C
```

- **HTTP/2** cung cấp stream và framing để truyền RPC.
- **Protocol Buffers** định nghĩa schema và mã hóa message.
- **gRPC method path** xác định service và method.
- **Metadata** mang thông tin phụ như authorization, tenant ID và trace context.
- **Trailers** mang trạng thái cuối cùng của RPC, thường có `grpc-status` và có thể có `grpc-message`.

Nginx cần HTTP/2 support và module `ngx_http_grpc_module`. Module này hỗ trợ từ Nginx 1.13.10 và phụ thuộc `ngx_http_v2_module`. Nếu Nginx báo `unknown directive "grpc_pass"`, cần kiểm tra binary/module đang chạy và cách build hoặc đóng gói.

### 2.2. Hai chặng có thể dùng giao thức bảo mật khác nhau

| Chặng | Cấu hình ví dụ | Ý nghĩa |
| --- | --- | --- |
| Client → Nginx | HTTP/2 qua TLS | Client kết nối TLS tới endpoint công khai |
| Nginx → backend | gRPC cleartext HTTP/2 (h2c) | Nginx dùng `grpc://` trong mạng nội bộ |
| Nginx → backend | gRPC qua TLS | Nginx dùng `grpcs://`, xác minh certificate upstream |

Một kiến trúc phổ biến là client dùng TLS tới Nginx, còn Nginx dùng h2c tới backend trong mạng nội bộ được kiểm soát. Nếu yêu cầu bảo mật đòi mã hóa cả hai chặng, hãy dùng TLS tới upstream và bật xác minh certificate.

**Không nhầm h2c với HTTP/1.1 thường.** `grpcurl -plaintext` có nghĩa là dùng HTTP/2 không TLS; nó không biến một listener HTTP/1.1 thông thường thành gRPC endpoint.

### 2.3. Nginx dùng grpc_pass, không dùng proxy_pass

Một location gRPC được cấu hình với `grpc_pass`:

```nginx
upstream grpc_backend {
    server 127.0.0.1:50051;
}

server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;

    ssl_certificate     /etc/nginx/tls/grpc/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc/privkey.pem;

    location / {
        grpc_pass grpc://grpc_backend;
    }
}
```

`grpc_pass` chuyển request gRPC tới server hoặc upstream group. `grpc://` dùng gRPC qua kết nối không TLS tới upstream; `grpcs://` dùng gRPC qua TLS.

Nếu Nginx đã có khối `http { ... }`, hãy đặt `upstream` và `server` trong đúng context của cấu hình hiện tại. Ví dụ trên minh họa cấu trúc đầy đủ; không tạo thêm một khối `http` lồng bên trong cấu hình đang chạy.

### 2.4. Bật HTTP/2 theo phiên bản Nginx

Với Nginx hiện đại, có thể bật HTTP/2 trong server:

```nginx
server {
    listen 443 ssl;
    http2 on;
    # ...
}
```

Với các bản Nginx cũ hơn, cú pháp thường gặp là:

```nginx
server {
    listen 443 ssl http2;
    # ...
}
```

Chọn cú pháp phù hợp với phiên bản cài đặt. `http2 on;` xuất hiện ở các phiên bản mới; tham số `http2` của `listen` đã được thay thế trong cấu hình hiện đại. Kiểm tra phiên bản và chạy `nginx -t` trước reload.

### 2.5. Định tuyến theo service hoặc toàn bộ gRPC

gRPC method path có dạng:

```text
/<package>.<Service>/<Method>
```

Ví dụ:

```text
/demo.v1.Greeter/SayHello
/demo.v1.Greeter/WatchGreetings
```

Có thể định tuyến tất cả RPC qua một upstream:

```nginx
location / {
    grpc_pass grpc://grpc_backend;
}
```

Hoặc định tuyến một service cụ thể:

```nginx
location /demo.v1.Greeter/ {
    grpc_pass grpc://greeter_backend;
}

location /demo.v1.Inventory/ {
    grpc_pass grpc://inventory_backend;
}
```

Prefix của `location` phải khớp service path thực tế. Nếu cấu hình rewrite hoặc thay URI, hãy kiểm tra kỹ vì thay đổi path có thể khiến gRPC server không tìm thấy method.

## 3. grpcurl làm được gì và cần schema nào?

### 3.1. grpcurl là client gRPC, không phải HTTP curl

`curl` thông thường có thể kiểm tra kết nối HTTP/TLS hoặc HTTP/2 ở mức giao thức, nhưng không tự biết cách tạo message Protobuf cho một RPC cụ thể. `grpcurl` hiểu schema và có thể:

- Liệt kê service/method.
- Mô tả request/response message.
- Gửi request JSON và mã hóa thành Protobuf.
- Giải mã response Protobuf thành JSON dễ đọc.
- Gửi metadata và cấu hình TLS.
- Gọi unary và các kiểu streaming.
- Hiển thị thông tin chi tiết khi bật verbose.

Cài binary từ trang phát hành chính thức của dự án hoặc dùng phương thức cài đặt được tổ chức phê duyệt. Sau khi cài:

```bash
grpcurl -version
grpcurl -help
```

Tên lệnh và tùy chọn có thể thay đổi theo phiên bản; dùng `grpcurl -help` trên chính binary đang chạy khi cần xác nhận cú pháp.

### 3.2. Ba nguồn schema

Để tạo request đúng, `grpcurl` cần biết service descriptor và kiểu message. Có ba nguồn chính:

| Nguồn | Cách dùng | Khi phù hợp |
| --- | --- | --- |
| Server reflection | `grpcurl` hỏi service reflection từ server | Môi trường cho phép reflection |
| File `.proto` | Truyền file nguồn bằng `-proto` và đường dẫn import bằng `-import-path` | Reflection bị tắt hoặc không công khai |
| File `protoset` | Truyền descriptor set đã biên dịch bằng `-protoset` | CI/CD hoặc automation cần schema đã đóng gói |

Reflection là một gRPC service riêng do ứng dụng đăng ký. Không phải server gRPC nào cũng bật reflection. Tắt reflection ở production có thể là quyết định bảo mật/vận hành; khi đó client kiểm thử dùng `.proto` hoặc `protoset` được cung cấp qua kênh nội bộ.

### 3.3. Khám phá service qua reflection

Nếu endpoint bật server reflection:

```bash
# Liệt kê các service mà server công bố.
grpcurl grpc.example.test:443 list

# Liệt kê method của một service.
grpcurl grpc.example.test:443 list demo.v1.Greeter

# Mô tả service.
grpcurl grpc.example.test:443 describe demo.v1.Greeter

# Mô tả một method cụ thể.
grpcurl grpc.example.test:443 describe demo.v1.Greeter.SayHello
```

`grpcurl` mặc định dùng TLS nếu không có `-plaintext` hoặc tùy chọn transport khác. Các lệnh trên giả định certificate được hệ điều hành/client tin cậy và server hỗ trợ reflection.

Nếu reflection bị từ chối hoặc không tìm thấy service, không kết luận ngay backend chết. Có thể server không đăng ký reflection, gateway chặn reflection method, metadata xác thực còn thiếu hoặc client đang gọi sai authority.

### 3.4. Dùng file proto khi không có reflection

Ví dụ cấu trúc:

```text
project/
  proto/
    greeter.proto
    common/
      types.proto
```

Liệt kê service từ file proto:

```bash
grpcurl \
  -import-path ./proto \
  -proto greeter.proto \
  grpc.example.test:443 \
  list
```

Gọi method bằng schema cục bộ:

```bash
grpcurl \
  -import-path ./proto \
  -proto greeter.proto \
  -d '{"name":"Lan"}' \
  grpc.example.test:443 \
  demo.v1.Greeter/SayHello
```

Nếu proto import file khác, thêm `-import-path` cho thư mục chứa các dependency. Các tùy chọn phải đặt trước địa chỉ server và tên method.

### 3.5. Tạo và dùng protoset

Khi cần dùng cùng schema cho nhiều lần gọi hoặc trong pipeline, có thể tạo descriptor set:

```bash
protoc \
  --proto_path=. \
  --descriptor_set_out=greeter.protoset \
  --include_imports \
  proto/greeter.proto
```

`--include_imports` giúp descriptor set chứa các file được import. Sau đó:

```bash
grpcurl -protoset ./greeter.protoset grpc.example.test:443 list

grpcurl \
  -protoset ./greeter.protoset \
  -d '{"name":"Lan"}' \
  grpc.example.test:443 \
  demo.v1.Greeter/SayHello
```

File `.protoset` là dữ liệu nhị phân descriptor, không phải file `.proto` văn bản. Cần lưu trữ và phân phối đúng phiên bản schema tương ứng với service đang kiểm thử.

## 4. Gọi RPC qua Nginx bằng grpcurl

### 4.1. Gọi unary RPC

Unary RPC có một request message và một response message:

```bash
grpcurl \
  -d '{"name":"Lan"}' \
  grpc.example.test:443 \
  demo.v1.Greeter/SayHello
```

JSON được `grpcurl` chuyển thành message Protobuf theo schema. Tên method có dạng `package.Service/Method`, phân biệt chữ hoa/chữ thường theo định nghĩa protobuf.

Nếu method không cần trường bắt buộc theo schema, request rỗng có thể hợp lệ về protobuf nhưng vẫn bị backend từ chối vì validation nghiệp vụ.

### 4.2. Server streaming

Server streaming có một request và nhiều response message trên cùng RPC:

```bash
grpcurl \
  -d '{"name":"Lan","count":3}' \
  grpc.example.test:443 \
  demo.v1.Greeter/WatchGreetings
```

`grpcurl` hiển thị từng response khi nhận được. Với stream dài, đừng đặt deadline quá ngắn; hãy kiểm tra heartbeat, timeout đọc của Nginx và timeout ở các tầng CDN/load balancer.

### 4.3. Client streaming

Client streaming có nhiều request message và một response cuối cùng. Có thể truyền các message JSON qua stdin bằng `-d @`:

```bash
grpcurl -d @ grpc.example.test:443 demo.v1.Greeter/CollectNames <<'EOF'
{"name":"An"}
{"name":"Binh"}
{"name":"Chi"}
EOF
```

Mỗi JSON object là một request message trong stream. `grpcurl` đóng phía gửi khi hết stdin; server sau đó có thể tổng hợp các request và trả một response cuối.

### 4.4. Bidirectional streaming

Bidirectional streaming cho phép client và server gửi nhiều message trên cùng RPC:

```bash
grpcurl -d @ grpc.example.test:443 demo.v1.Greeter/Chat <<'EOF'
{"name":"An"}
{"name":"Binh"}
{"name":"Chi"}
EOF
```

Trong terminal tương tác, có thể chạy `grpcurl -d @ ...` rồi nhập từng message; kết thúc luồng stdin theo cách của shell để báo client đã gửi xong. Server có thể trả response trong lúc client tiếp tục gửi.

Không phải mọi method streaming đều có thể kiểm thử bằng một JSON object đơn. Cần xem định nghĩa `.proto` để biết request/response là stream ở phía nào.

### 4.5. Đặt deadline và timeout phía grpcurl

Ví dụ:

```bash
grpcurl \
  -connect-timeout 3 \
  -max-time 15 \
  -vv \
  grpc.example.test:443 \
  demo.v1.Greeter/SayHello
```

- `-connect-timeout` giới hạn thời gian thiết lập kết nối từ grpcurl.
- `-max-time` đặt deadline tổng cho RPC, giúp client và server biết khi nào phải dừng.
- `-vv` bật output chi tiết hơn, gồm thông tin timing.

`-max-time` là deadline của client/RPC, không phải `grpc_read_timeout` của Nginx. Một stream hợp lệ có thể kéo dài hơn thời gian mặc định nếu deadline client, ứng dụng và proxy được thiết kế phù hợp.

## 5. Kiểm thử metadata, authority và xác thực

### 5.1. Gửi metadata

gRPC metadata mang thông tin phụ ngoài protobuf message, thường dùng cho authentication, tenant, tracing và correlation ID.

Ví dụ gửi metadata cho RPC:

```bash
grpcurl \
  -rpc-header 'x-tenant-id: acme' \
  -rpc-header 'x-request-id: test-001' \
  -d '{"name":"Lan"}' \
  grpc.example.test:443 \
  demo.v1.Greeter/SayHello
```

Các metadata key thông thường nên dùng chữ thường. Không gửi token hoặc dữ liệu bí mật vào lệnh sẽ được lưu trong shell history hay log dùng chung.

Một số tùy chọn header:

| Tùy chọn | Phạm vi |
| --- | --- |
| `-H` | Header bổ sung; được dùng cả trong các request reflection |
| `-rpc-header` | Metadata chỉ gửi khi gọi RPC method |
| `-reflect-header` | Metadata chỉ gửi khi hỏi server reflection |

Nếu reflection yêu cầu xác thực riêng, có thể dùng `-reflect-header`; nếu chỉ method nghiệp vụ cần token, dùng `-rpc-header`.

### 5.2. Authority và SNI

Trong HTTP/2, `:authority` xác định authority của request. Với TLS, tên này cũng có thể được dùng để xác minh certificate và chọn SNI.

Khi kiểm thử qua IP/port cục bộ nhưng certificate dành cho hostname, dùng `-authority`:

```bash
grpcurl \
  -cacert ./ca.pem \
  -authority grpc.example.test \
  127.0.0.1:18443 \
  list
```

`-authority` ghi đè authority name; trong chế độ TLS, nó cũng được dùng làm tên server khi xác minh certificate. Đây là cách hữu ích để kiểm tra một địa chỉ IP/port mà vẫn giữ hostname dự kiến.

### 5.3. TLS và CA riêng

Nếu server dùng CA nội bộ:

```bash
grpcurl \
  -cacert ./internal-root-ca.pem \
  grpc.example.test:443 \
  list
```

Nếu server yêu cầu mutual TLS (mTLS), client cần gửi certificate và private key:

```bash
grpcurl \
  -cacert ./internal-root-ca.pem \
  -cert ./client.pem \
  -key ./client-key.pem \
  grpc.example.test:443 \
  list
```

`-insecure` bỏ qua xác minh certificate/hostname. Chỉ dùng tạm trong môi trường lab cô lập để khoanh vùng lỗi TLS; không dùng nó làm cấu hình kiểm thử chấp nhận được cho production. Ưu tiên `-cacert`, certificate đúng SAN và SNI/authority chính xác.

### 5.4. Xác thực bằng bearer token

Ví dụ dùng metadata authorization:

```bash
grpcurl \
  -rpc-header 'authorization: Bearer <TOKEN>' \
  -d '{"name":"Lan"}' \
  grpc.example.test:443 \
  demo.v1.Greeter/SayHello
```

Thay `<TOKEN>` bằng credential thử nghiệm được cấp an toàn. Không ghi token thật vào tài liệu, commit, ticket công khai hoặc log. Backend vẫn phải xác minh token và quyền của từng RPC; việc Nginx chuyển tiếp metadata không tự xác thực người dùng.

## 6. Cấu hình Nginx cho gRPC

### 6.1. TLS ở client, h2c tới upstream

Đây là mô hình thường dùng khi Nginx là TLS termination point:

```nginx
upstream greeter_backend {
    server 10.0.0.11:50051;
    server 10.0.0.12:50051;
}

server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;

    ssl_certificate     /etc/nginx/tls/grpc/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc/privkey.pem;

    location / {
        grpc_pass grpc://greeter_backend;

        grpc_connect_timeout 5s;
        grpc_send_timeout 30s;
        grpc_read_timeout 60s;

        grpc_set_header x-request-id $request_id;
        grpc_set_header x-forwarded-for $proxy_add_x_forwarded_for;
    }
}
```

Ở ví dụ này:

- Client kết nối HTTP/2 qua TLS tới Nginx.
- Nginx mở kết nối gRPC không TLS tới upstream group.
- `grpc_set_header` thêm metadata để backend có thể đối chiếu request.
- `grpc_read_timeout` và `grpc_send_timeout` là khoảng chờ giữa các thao tác I/O liên tiếp, không phải deadline tổng của toàn RPC.

Chỉ dùng h2c giữa Nginx và backend khi network path nội bộ được kiểm soát và chính sách bảo mật cho phép.

### 6.2. TLS cả hai chặng

Nếu backend yêu cầu TLS:

```nginx
upstream secure_greeter_backend {
    server greeter-1.internal.example:50051;
    server greeter-2.internal.example:50051;
}

server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;

    ssl_certificate     /etc/nginx/tls/grpc/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc/privkey.pem;

    location / {
        grpc_pass grpcs://secure_greeter_backend;

        grpc_ssl_server_name on;
        grpc_ssl_name greeter.internal.example;
        grpc_ssl_verify on;
        grpc_ssl_trusted_certificate /etc/nginx/ca/internal-root-ca.pem;

        grpc_connect_timeout 5s;
        grpc_send_timeout 30s;
        grpc_read_timeout 60s;
    }
}
```

`grpc_ssl_server_name on` bật SNI khi kết nối TLS tới upstream. `grpc_ssl_name` đặt tên dùng cho SNI và xác minh certificate. `grpc_ssl_verify on` bật kiểm tra certificate của backend; `grpc_ssl_trusted_certificate` cung cấp CA tin cậy.

Hãy bật xác minh certificate upstream rõ ràng trong môi trường yêu cầu TLS được xác thực. Không giải quyết lỗi bằng cách tắt xác minh certificate.

### 6.3. Timeout gRPC khác deadline RPC

| Directive/cơ chế | Vai trò |
| --- | --- |
| `grpc_connect_timeout` | Giới hạn thời gian thiết lập kết nối tới gRPC upstream |
| `grpc_send_timeout` | Khoảng chờ giữa hai lần ghi request liên tiếp tới upstream |
| `grpc_read_timeout` | Khoảng chờ giữa hai lần đọc response liên tiếp từ upstream |
| `grpcurl -connect-timeout` | Timeout kết nối của client grpcurl |
| `grpcurl -max-time` | Deadline tổng của RPC do client đặt |

Mặc định phổ biến của `grpc_read_timeout` và `grpc_send_timeout` là 60 giây. Với streaming, server có thể gửi message định kỳ trong thời gian dài mà không timeout nếu không có khoảng im lặng nào vượt giới hạn. Nếu ứng dụng cần deadline nghiệp vụ, hãy đặt deadline ở client/service và truyền/cancel đúng cách; không dùng idle timeout thay thế.

### 6.4. Cân bằng tải upstream

Nginx có thể chọn backend theo thuật toán upstream. Ví dụ:

```nginx
upstream greeter_backend {
    least_conn;

    server 10.0.0.11:50051;
    server 10.0.0.12:50051;
    server 10.0.0.13:50051;
}
```

Mỗi RPC stream được gắn với một upstream trong thời gian RPC đó hoạt động. Nginx không phân phối từng message trong cùng stream sang backend khác. Khi stream đã gửi response tới client, không thể chuyển phần còn lại sang peer khác như một request chưa gửi dữ liệu.

Retry cần thận trọng với RPC có side effect. Không bật retry cho thao tác ghi chỉ để che lỗi kết nối; client có thể không biết server đã thực hiện thao tác trước khi connection bị đứt. Thiết kế idempotency key hoặc hợp đồng retry ở tầng ứng dụng.

### 6.5. Routing theo service

Có thể chia backend theo service path:

```nginx
location /demo.v1.Greeter/ {
    grpc_pass grpc://greeter_backend;
}

location /demo.v1.Inventory/ {
    grpc_pass grpc://inventory_backend;
}
```

Đảm bảo package/service name khớp chính xác với `.proto`. Một `location /` tổng quát có thể dùng cho hệ thống chỉ có một upstream gRPC hoặc khi routing do backend xử lý.

## 7. Hiểu gRPC status, HTTP status và trailers

### 7.1. HTTP 200 không đồng nghĩa RPC thành công

gRPC thường dùng HTTP status 200 cho response ở tầng HTTP/2, còn kết quả cuối của RPC được thể hiện bằng `grpc-status` trong trailer. Vì vậy:

- HTTP status 200 có thể đi cùng gRPC status `OK`.
- HTTP status 200 cũng có thể đi cùng gRPC status `NOT_FOUND`, `UNAUTHENTICATED` hoặc `INTERNAL`.
- Lỗi kết nối/HTTP2/proxy có thể khiến client không nhận được trailer gRPC hợp lệ.

Không chỉ nhìn `$status` trong access log Nginx để kết luận RPC thành công. Hãy xem output của `grpcurl`, trailer/status phía client và log ứng dụng.

### 7.2. Một số gRPC status thường gặp

| gRPC status | Ý nghĩa điển hình | Hướng điều tra |
| --- | --- | --- |
| `OK` | RPC thành công | Xác minh response và dữ liệu |
| `INVALID_ARGUMENT` | Request không hợp lệ | Schema, validation, trường bắt buộc theo logic |
| `NOT_FOUND` | Không tìm thấy tài nguyên/method theo nghiệp vụ | Resource ID, route và service version |
| `UNAUTHENTICATED` | Thiếu hoặc sai danh tính | Token, mTLS, credential |
| `PERMISSION_DENIED` | Đã nhận diện nhưng không đủ quyền | Role, policy, tenant |
| `UNIMPLEMENTED` | Method chưa được triển khai hoặc không hỗ trợ | Tên service/method và phiên bản backend |
| `UNAVAILABLE` | Service tạm thời không sẵn sàng | Backend, network, upstream pool |
| `DEADLINE_EXCEEDED` | Deadline RPC đã hết | Client deadline, thời gian xử lý, dependency |
| `RESOURCE_EXHAUSTED` | Vượt quota/tài nguyên | Rate limit, concurrency, message size |
| `CANCELLED` | RPC bị hủy | Client đóng, deadline hoặc ứng dụng cancel |
| `INTERNAL` | Lỗi nội bộ server | Application log và trace |

`grpcurl -vv` giúp xem thêm metadata/timing; đối chiếu với log backend để phân biệt lỗi do ứng dụng với lỗi do proxy.

### 7.3. Trailer được chuyển tiếp qua Nginx

Nginx gRPC module chuyển tiếp trailer fields từ upstream tới client mà không diễn giải nội dung. Vì vậy `grpcurl` vẫn có thể hiển thị trạng thái cuối của RPC khi request đi qua Nginx. Nếu trailer bị thiếu hoặc client báo lỗi HTTP/2, kiểm tra cả Nginx error log, upstream và các proxy/LB khác trên đường đi.

## 8. Streaming và timeout khi kiểm thử

### 8.1. Bốn kiểu RPC

| Kiểu | Request | Response | Ví dụ |
| --- | --- | --- | --- |
| Unary | Một message | Một message | `SayHello` |
| Server streaming | Một message | Nhiều message | `WatchGreetings` |
| Client streaming | Nhiều message | Một message | `CollectNames` |
| Bidirectional streaming | Nhiều message | Nhiều message | `Chat` |

Streaming có thể kéo dài nhiều phút hoặc lâu hơn. `grpc_read_timeout` chỉ đo khoảng im lặng giữa hai lần đọc từ upstream; nó không đặt giới hạn tổng thời gian stream. `grpc_send_timeout` tương tự cho việc ghi request tới upstream.

### 8.2. Heartbeat và keepalive

Với stream dài, hãy phân biệt:

- **Application message/heartbeat:** dữ liệu do ứng dụng gửi để xác nhận hoạt động.
- **HTTP/2 PING keepalive:** frame điều khiển ở tầng HTTP/2, phụ thuộc client/server và chính sách peer.
- **Nginx gRPC timeout:** khoảng chờ đọc/ghi giữa các thao tác I/O.
- **Deadline RPC:** giới hạn tổng thời gian nghiệp vụ.

Không giả định một HTTP/2 PING luôn được tính giống dữ liệu response cho mọi timer của proxy. Hãy kiểm thử bằng stream thực và xác định timeout của CDN/LB/Nginx/backend.

### 8.3. Kiểm thử stream bị ngắt

Nếu `grpcurl` đang chạy server streaming nhưng kết nối dừng sau một khoảng im lặng:

1. Kiểm tra `grpc_read_timeout` trên Nginx.
2. Kiểm tra idle timeout của CDN/load balancer/firewall.
3. Kiểm tra server có gửi response message hoặc heartbeat phù hợp không.
4. Kiểm tra `-max-time` của grpcurl có đặt deadline quá ngắn không.
5. Đối chiếu server log xem RPC đã bị cancel hay vẫn chạy sau khi client rời đi.

Nếu client streaming bị ngắt khi đang gửi request, kiểm tra `grpc_send_timeout`, tốc độ producer, backpressure và giới hạn message.

## 9. Logging và quan sát qua Nginx

### 9.1. Log thời gian upstream

Có thể cấu hình log trong context `http`:

```nginx
log_format grpc_timing
    '$time_iso8601 request_id=$request_id '
    '"$request" status=$status '
    'request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'connect_time="$upstream_connect_time" '
    'header_time="$upstream_header_time" '
    'response_time="$upstream_response_time"';

server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;

    access_log /var/log/nginx/grpc-access.log grpc_timing;

    location / {
        grpc_pass grpc://greeter_backend;
        grpc_read_timeout 60s;
    }
}
```

Các biến thời gian upstream giúp xác định chặng chậm:

| Biến | Ý nghĩa |
| --- | --- |
| `$request_time` | Thời gian request ở Nginx cho đến khi kết thúc |
| `$upstream_addr` | Địa chỉ backend được chọn/thử |
| `$upstream_status` | HTTP status từ upstream theo lần thử |
| `$upstream_connect_time` | Thời gian thiết lập kết nối upstream |
| `$upstream_header_time` | Thời gian tới khi nhận response header upstream |
| `$upstream_response_time` | Thời gian tương tác upstream tới khi kết thúc |

Với streaming, `$request_time` và `$upstream_response_time` có thể gần bằng thời lượng stream. Khi có retry, biến upstream có thể chứa nhiều giá trị. Access log `$status` là HTTP-level status; hãy đọc gRPC status ở client/backend telemetry để biết RPC có thành công hay không.

### 9.2. Các lỗi thường gặp trong error log

| Dấu hiệu | Nguyên nhân cần kiểm tra |
| --- | --- |
| `connect() failed` | Backend không listen, sai port, route hoặc firewall |
| `upstream timed out while connecting` | Kết nối tới backend không hoàn tất |
| `upstream timed out while reading response header` | Backend chậm trả header/trailer đầu tiên hoặc network bị nghẽn |
| `upstream sent invalid header` | Backend/proxy trả response không đúng giao thức kỳ vọng |
| TLS handshake/certificate error | CA, SNI, certificate name, TLS protocol |
| HTTP/2 protocol error | HTTP/2 không được bật hoặc proxy trung gian không tương thích |
| `grpcurl` báo Unavailable | Có thể là DNS, connect, TLS, HTTP/2 hoặc backend unavailable |

Không kết luận `UNAVAILABLE` luôn do backend chết. Dùng `grpcurl -vv`, Nginx error log và log ứng dụng cùng request ID để khoanh vùng.

### 9.3. Bảo vệ metadata và log

Metadata có thể chứa bearer token, session ID, email hoặc dữ liệu định danh. Không ghi toàn bộ metadata hoặc request body vào log Nginx một cách mặc định. Chỉ log request ID, service/method, upstream, thời gian và thông tin cần thiết cho chẩn đoán; đặt quyền đọc và retention phù hợp.

## 10. Lab: Python Greeter phía sau Nginx và kiểm thử bằng grpcurl

Lab tạo một gRPC server cục bộ, bật reflection, đặt Nginx làm HTTP/2 reverse proxy và gọi cả hai đường: trực tiếp tới backend và qua Nginx. Chỉ chạy trong môi trường lab với cổng riêng.

### 10.1. Tạo proto có đủ các kiểu RPC

Tạo thư mục làm việc:

```bash
mkdir -p /tmp/grpc-nginx-lab
cd /tmp/grpc-nginx-lab
```

Tạo file `greeter.proto`:

```protobuf
syntax = "proto3";

package demo.v1;

service Greeter {
  rpc SayHello(HelloRequest) returns (HelloReply);
  rpc WatchGreetings(WatchRequest) returns (stream HelloReply);
  rpc CollectNames(stream HelloRequest) returns (HelloReply);
  rpc Chat(stream HelloRequest) returns (stream HelloReply);
}

message HelloRequest {
  string name = 1;
}

message WatchRequest {
  string name = 1;
  int32 count = 2;
}

message HelloReply {
  string message = 1;
}
```

Service có một unary method, một server-streaming method, một client-streaming method và một bidirectional-streaming method.

### 10.2. Cài dependency và sinh mã Python

Tạo virtual environment và cài thư viện lab:

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install grpcio grpcio-tools grpcio-reflection
```

Trên Windows PowerShell, lệnh kích hoạt virtual environment có dạng `.venv\Scripts\Activate.ps1`; nếu chính sách PowerShell chặn script, dùng cách kích hoạt phù hợp với môi trường quản trị.

Sinh mã từ proto:

```bash
python -m grpc_tools.protoc \
  -I. \
  --python_out=. \
  --grpc_python_out=. \
  greeter.proto
```

Sau bước này cần có `greeter_pb2.py` và `greeter_pb2_grpc.py`.

### 10.3. Tạo gRPC server có reflection

Tạo `server.py`:

```python
from concurrent import futures
import grpc
from grpc_reflection.v1alpha import reflection

import greeter_pb2
import greeter_pb2_grpc


class Greeter(greeter_pb2_grpc.GreeterServicer):
    def SayHello(self, request, context):
        return greeter_pb2.HelloReply(
            message=f"Xin chao, {request.name}!"
        )

    def WatchGreetings(self, request, context):
        count = max(0, min(request.count, 10))
        for index in range(count):
            yield greeter_pb2.HelloReply(
                message=f"Chao {request.name}, lan {index + 1}"
            )

    def CollectNames(self, request_iterator, context):
        names = [request.name for request in request_iterator]
        return greeter_pb2.HelloReply(
            message="Da nhan: " + ", ".join(names)
        )

    def Chat(self, request_iterator, context):
        for request in request_iterator:
            yield greeter_pb2.HelloReply(
                message=f"Echo: {request.name}"
            )


def main():
    server = grpc.server(
        futures.ThreadPoolExecutor(max_workers=10)
    )

    greeter_pb2_grpc.add_GreeterServicer_to_server(
        Greeter(), server
    )

    service_names = (
        greeter_pb2.DESCRIPTOR.services_by_name["Greeter"].full_name,
        reflection.SERVICE_NAME,
    )
    reflection.enable_server_reflection(service_names, server)

    server.add_insecure_port("127.0.0.1:50051")
    server.start()
    print("gRPC server listening on 127.0.0.1:50051")
    server.wait_for_termination()


if __name__ == "__main__":
    main()
```

Chạy server:

```bash
python server.py
```

Server chỉ bind loopback `127.0.0.1:50051`, không mở ra mạng bên ngoài. Đây là server lab không có authentication, authorization hoặc TLS; không dùng cấu hình này cho production.

### 10.4. Kiểm tra backend trực tiếp bằng grpcurl

Trong terminal khác, kiểm tra reflection:

```bash
grpcurl -plaintext 127.0.0.1:50051 list
grpcurl -plaintext 127.0.0.1:50051 describe demo.v1.Greeter
```

Gọi unary method:

```bash
grpcurl -plaintext \
  -d '{"name":"Lan"}' \
  127.0.0.1:50051 \
  demo.v1.Greeter/SayHello
```

Kết quả mong đợi có nội dung chào Lan. Gọi server streaming:

```bash
grpcurl -plaintext \
  -d '{"name":"Lan","count":3}' \
  127.0.0.1:50051 \
  demo.v1.Greeter/WatchGreetings
```

Gọi client streaming:

```bash
grpcurl -plaintext -d @ \
  127.0.0.1:50051 \
  demo.v1.Greeter/CollectNames <<'EOF'
{"name":"An"}
{"name":"Binh"}
{"name":"Chi"}
EOF
```

Gọi bidirectional streaming:

```bash
grpcurl -plaintext -d @ \
  127.0.0.1:50051 \
  demo.v1.Greeter/Chat <<'EOF'
{"name":"An"}
{"name":"Binh"}
EOF
```

Nếu gọi trực tiếp đã lỗi, cần sửa server/schema/reflection trước khi thêm Nginx vào đường kiểm thử.

### 10.5. Tạo Nginx HTTP/2 proxy cho lab

Tạo file cấu hình độc lập `nginx-grpc-lab.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-grpc-lab.pid;
error_log /tmp/nginx-grpc-lab-error.log info;

events {
    worker_connections 256;
}

http {
    log_format grpc_lab
        '$time_iso8601 "$request" status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'connect="$upstream_connect_time" '
        'header="$upstream_header_time" '
        'response="$upstream_response_time"';

    access_log /tmp/nginx-grpc-lab-access.log grpc_lab;

    upstream greeter_backend {
        server 127.0.0.1:50051;
    }

    server {
        listen 127.0.0.1:18080;
        http2 on;
        server_name localhost;

        location / {
            grpc_pass grpc://greeter_backend;

            grpc_connect_timeout 3s;
            grpc_send_timeout 30s;
            grpc_read_timeout 30s;
        }
    }
}
```

Đây là cấu hình cấp `main` riêng cho lab. Nếu phiên bản Nginx cũ không hỗ trợ `http2 on;`, thay bằng cú pháp listener HTTP/2 tương ứng, ví dụ `listen 127.0.0.1:18080 http2;`. Không đặt đồng thời hai kiểu cấu hình nếu phiên bản không yêu cầu.

Kiểm tra và khởi động đúng instance:

```bash
sudo nginx -t -c /tmp/nginx-grpc-lab.conf
sudo nginx -c /tmp/nginx-grpc-lab.conf
```

Không dán nguyên khối `events`/`http` vào cấu hình Nginx production đang có các context đó. Lab dùng PID, log và port riêng.

### 10.6. Gọi cùng RPC qua Nginx

Gọi reflection qua Nginx:

```bash
grpcurl -plaintext 127.0.0.1:18080 list
grpcurl -plaintext 127.0.0.1:18080 describe demo.v1.Greeter
```

Gọi unary qua Nginx:

```bash
grpcurl -plaintext \
  -d '{"name":"Lan"}' \
  127.0.0.1:18080 \
  demo.v1.Greeter/SayHello
```

Thử streaming qua Nginx bằng các lệnh ở phần 10.4, chỉ thay địa chỉ backend bằng `127.0.0.1:18080`. Nếu gọi trực tiếp thành công nhưng qua Nginx thất bại, tập trung kiểm tra listener HTTP/2, `grpc_pass`, port, location và log Nginx.

### 10.7. Kiểm tra access log và error log

Sau khi RPC hoàn tất, đọc:

```bash
tail -n 30 /tmp/nginx-grpc-lab-access.log
tail -n 30 /tmp/nginx-grpc-lab-error.log
```

Đối chiếu upstream address `127.0.0.1:50051`, status HTTP, thời gian connect/header/response và lỗi nếu có. gRPC stream dài có thể khiến access log chỉ được ghi khi RPC kết thúc.

### 10.8. Thử các lỗi có kiểm soát

- Dừng Python server rồi gọi lại qua Nginx: quan sát lỗi kết nối upstream.
- Đổi port `grpc_pass` sang port không có listener: kiểm tra error log.
- Tắt reflection trong server: lệnh `list` có thể thất bại, nhưng gọi method bằng `-proto` hoặc `-protoset` vẫn có thể thực hiện nếu service hoạt động.
- Đặt `grpc_read_timeout` ngắn rồi tạo server streaming có khoảng im lặng dài: quan sát stream bị ngắt.
- Gọi method không tồn tại: phân biệt lỗi method/service với lỗi kết nối.
- Gửi request thiếu hoặc sai dữ liệu: xem gRPC status do ứng dụng trả.

Không tạo lỗi bằng cách thay đổi firewall hoặc route của máy production.

### 10.9. Dừng instance lab

Dừng Nginx instance lab bằng:

```bash
sudo nginx -s quit -c /tmp/nginx-grpc-lab.conf
```

Dừng Python server bằng Ctrl+C ở terminal đang chạy. Không dùng `systemctl restart nginx` để dọn một instance lab có PID riêng.

## 11. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `grpcurl` báo connection refused | Sai port hoặc backend/Nginx không listen | `ss -lntp`, process, upstream address |
| `grpcurl` báo deadline exceeded khi kết nối | Network, DNS, TLS handshake hoặc listener HTTP/2 | `-vv`, connect timeout, Nginx error log |
| `grpcurl list` báo server không hỗ trợ reflection | Reflection chưa bật hoặc bị chặn | Dùng `.proto`/`protoset`, kiểm service reflection |
| Gọi trực tiếp được nhưng không qua Nginx | HTTP/2 listener, `grpc_pass`, location hoặc upstream | So sánh lệnh direct/proxy và access/error log |
| Nginx báo `unknown directive grpc_pass` | Binary/module không có gRPC module | Kiểm tra phiên bản/build/package |
| Client báo HTTP/2 protocol error | HTTP/2 không được bật hoặc proxy trung gian không hỗ trợ | ALPN, listener, CDN/LB và Nginx config |
| TLS certificate verify failed | CA, SAN, hostname hoặc chain không hợp lệ | `-cacert`, `-authority`, certificate chain |
| Backend TLS lỗi sau Nginx | Thiếu SNI hoặc CA trust upstream | `grpc_ssl_server_name`, `grpc_ssl_name`, `grpc_ssl_verify` |
| HTTP status 200 nhưng RPC thất bại | gRPC `grpc-status` trailer khác 0 | Đọc grpcurl output và backend status |
| `UNAUTHENTICATED` | Thiếu/sai token hoặc client certificate | Metadata, token expiry, mTLS |
| `PERMISSION_DENIED` | Danh tính hợp lệ nhưng không đủ quyền | Authorization policy, tenant/role |
| `UNIMPLEMENTED` | Sai service/method hoặc backend chưa triển khai | `describe`, proto version, deployment |
| `UNAVAILABLE` | Backend, network, upstream hoặc proxy lỗi | Direct vs proxy, Nginx error log |
| `DEADLINE_EXCEEDED` | Deadline client/backend quá ngắn hoặc RPC xử lý lâu | `-max-time`, service deadline, trace |
| Stream bị ngắt khi im lặng | `grpc_read_timeout` hoặc idle timeout tầng trước | Heartbeat, timeout từng hop |
| Stream upload bị ngắt | `grpc_send_timeout`, producer chậm hoặc backpressure | Client input, Nginx log, server read |
| Kết quả sai schema | Proto/protoset không khớp phiên bản server | Đồng bộ descriptor với deployment |
| RPC lặp hoặc side effect trùng | Retry sau khi server đã xử lý một phần | Idempotency key, retry policy và app log |

### 11.1. Quy trình chẩn đoán theo thứ tự

1. Gọi backend trực tiếp bằng `grpcurl` từ môi trường Nginx có thể truy cập.
2. Gọi cùng lệnh qua Nginx, giữ nguyên schema, metadata và deadline.
3. Kiểm tra DNS/IP/port và kết nối TCP tới upstream.
4. Xác nhận HTTP/2 ở client → Nginx và Nginx → backend.
5. Xác minh TLS, CA, SNI và authority trên từng chặng.
6. Kiểm tra reflection hoặc nguồn schema local.
7. Đối chiếu gRPC status/trailers, HTTP status và Nginx error log.
8. Kiểm tra deadline, `grpc_read_timeout`, `grpc_send_timeout` và timeout của CDN/LB.
9. Kiểm tra metadata/authentication, routing method và phiên bản service.
10. Chỉ thay đổi một yếu tố mỗi lần rồi chạy lại cùng một RPC để so sánh.

## 12. Bài tập thực hành

### Bài tập A — Phân biệt h2c và HTTP thường

Nginx nghe port 8080 bằng HTTP/1.1. Bạn chạy:

```bash
grpcurl -plaintext localhost:8080 list
```

Lệnh thất bại với lỗi HTTP/2.

**Câu hỏi:** Vì sao `-plaintext` không làm lệnh thành công?

**Đáp án:** `-plaintext` chỉ chọn HTTP/2 không TLS (h2c). Listener vẫn phải hỗ trợ HTTP/2; một listener HTTP/1.1 thuần không đủ để phục vụ gRPC.

### Bài tập B — Reflection không được bật

`grpcurl host:443 list` báo server không hỗ trợ reflection, nhưng backend owner cung cấp `greeter.proto`.

**Yêu cầu:** viết lệnh liệt kê service và gọi `SayHello`.

**Đáp án mẫu:**

```bash
grpcurl -import-path ./proto -proto greeter.proto host:443 list

grpcurl -import-path ./proto -proto greeter.proto \
  -d '{"name":"Lan"}' host:443 demo.v1.Greeter/SayHello
```

### Bài tập C — HTTP 200 nhưng RPC trả lỗi

Nginx access log có `$status=200`, nhưng `grpcurl` hiển thị `NOT_FOUND`.

**Câu hỏi:** Vì sao hai kết quả không mâu thuẫn?

**Đáp án:** `$status` là HTTP-level status. gRPC status được gửi trong trailer `grpc-status`; HTTP 200 không bảo đảm RPC status là `OK`.

### Bài tập D — Authority và certificate

Bạn gọi `127.0.0.1:18443`, nhưng certificate hợp lệ cho `grpc.example.test`.

**Yêu cầu:** viết lệnh dùng CA nội bộ và authority đúng.

**Đáp án:**

```bash
grpcurl -cacert ./ca.pem -authority grpc.example.test \
  127.0.0.1:18443 list
```

### Bài tập E — Streaming bị timeout

Một server stream gửi message mỗi 10 giây, Nginx có `grpc_read_timeout 5s`.

**Câu hỏi:** Điều gì xảy ra? Tăng `grpc_read_timeout` hay đặt deadline client?

**Đáp án:** Khoảng im lặng giữa hai lần đọc vượt 5 giây nên Nginx có thể đóng stream. `grpc_read_timeout` cần lớn hơn khoảng im lặng hợp lệ; deadline tổng client là giới hạn riêng và phải phù hợp với nghiệp vụ.

### Bài tập F — Retry RPC ghi dữ liệu

Một RPC tạo đơn hàng gặp lỗi mạng sau khi backend đã commit nhưng client chưa nhận response. Proxy hoặc client tự retry.

**Câu hỏi:** Rủi ro và biện pháp?

**Đáp án:** Có thể tạo đơn hàng trùng vì server đã xử lý lần đầu. Dùng idempotency key/operation ID, transaction và retry policy an toàn; không bật retry cho RPC có side effect mà không có thiết kế chống trùng.

### Bài tập G — mTLS

Endpoint gRPC yêu cầu client certificate. `grpcurl` chỉ dùng `-cacert` nên handshake bị từ chối.

**Yêu cầu:** cần bổ sung gì?

**Đáp án:** Cung cấp cặp client certificate/private key bằng `-cert` và `-key`, đồng thời tiếp tục dùng CA phù hợp để xác minh server:

```bash
grpcurl -cacert ./root-ca.pem \
  -cert ./client.pem \
  -key ./client-key.pem \
  grpc.example.test:443 list
```

## 13. Checklist trước khi kiểm thử hoặc triển khai

- [ ] Nginx binary có HTTP/2 support và gRPC module cần thiết.
- [ ] Client-facing listener bật HTTP/2 và TLS đúng phiên bản.
- [ ] `grpc_pass` trỏ đúng upstream; phân biệt `grpc://` với `grpcs://`.
- [ ] Đã xác minh backend trực tiếp bằng `grpcurl` trước khi kiểm tra qua Nginx.
- [ ] Reflection được bật có chủ đích hoặc có `.proto`/`protoset` phù hợp.
- [ ] Service path và method name khớp package/service trong proto.
- [ ] JSON request đúng schema và được `grpcurl` mã hóa thành Protobuf.
- [ ] Đã kiểm tra unary, server streaming, client streaming và bidi streaming nếu service hỗ trợ.
- [ ] Metadata, authorization, tenant và trace ID được gửi đúng phạm vi.
- [ ] `:authority`, SNI, SAN, CA và client certificate đúng khi dùng TLS/mTLS.
- [ ] `grpc_connect_timeout`, `grpc_send_timeout`, `grpc_read_timeout` phù hợp kiểu workload.
- [ ] Deadline RPC ở client/backend không bị nhầm với idle timeout Nginx.
- [ ] Đọc gRPC status/trailer, không kết luận thành công chỉ từ HTTP 200.
- [ ] Access/error log có upstream address và timing cần thiết; không log token/secret.
- [ ] Retry không tạo side effect trùng; RPC ghi dữ liệu có idempotency.
- [ ] Đã kiểm tra đường qua CDN/LB/WAF và timeout ở từng tầng.
- [ ] `nginx -t` thành công trước reload; quan sát log sau thay đổi.

## 14. Tài liệu tham khảo

- [NGINX HTTP gRPC module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html) — `grpc_pass`, timeout, TLS upstream và các directive liên quan.
- [grpcurl README](https://github.com/fullstorydev/grpcurl) — cài đặt, reflection, proto/protoset, metadata, TLS và streaming.
- [gRPC Core Concepts](https://grpc.io/docs/what-is-grpc/core-concepts/) — RPC, metadata, deadline và streaming.
- [gRPC Server Reflection](https://grpc.io/docs/guides/reflection/) — bật và sử dụng reflection.

---

### Ghi nhớ

Kiểm thử gRPC qua Nginx phải xác nhận **cả hai chặng HTTP/2**, đúng schema, đúng authority/TLS, metadata và trạng thái cuối RPC. Nginx dùng `grpc_pass` để chuyển gRPC; `grpcurl` dùng reflection, `.proto` hoặc `protoset` để khám phá và gọi method. Hãy thử backend trực tiếp trước, sau đó chạy cùng RPC qua Nginx để khoanh vùng lỗi.

Một response HTTP 200 chưa chắc RPC thành công: hãy đọc `grpc-status` trong trailer và output của `grpcurl`. Với stream, `grpc_read_timeout`/`grpc_send_timeout` là khoảng chờ I/O, còn `-max-time` là deadline tổng do client đặt. Kết hợp kiểm tra TLS/mTLS, metadata, timeout, retry, log upstream và idempotency để kiểm thử dịch vụ gRPC an toàn và có thể lặp lại.
