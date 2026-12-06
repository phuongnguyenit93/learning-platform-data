# Cấu hình TLS và xác minh danh tính upstream gRPC

## 1. Vì sao cần bảo vệ chặng Nginx đến gRPC backend?

Trong kiến trúc reverse proxy, client thường gọi một endpoint duy nhất, còn Nginx chuyển tiếp lời gọi RPC tới dịch vụ nội bộ:

```text
gRPC client
    │
    │ HTTP/2 + TLS (chặng 1)
    ▼
Nginx reverse proxy
    │
    │ HTTP/2 + TLS (chặng 2: grpcs://)
    ▼
gRPC backend
    │
    ▼
Database / service khác
```

Một cấu hình phổ biến là client dùng TLS tới Nginx, nhưng Nginx chuyển request bằng gRPC rõ văn bản tới backend. Đó là mô hình **TLS termination ở Nginx**. Nếu backend nằm trên máy khác, qua mạng cloud, Kubernetes node hoặc mạng dùng chung, dữ liệu ở chặng Nginx–backend có thể cần được mã hóa và xác thực độc lập.

Nginx hỗ trợ proxy gRPC qua TLS bằng scheme **`grpcs://`** trong directive **`grpc_pass`**. Tuy nhiên, cần phân biệt hai mục tiêu:

1. **Mã hóa đường truyền:** dữ liệu gRPC giữa Nginx và backend đi qua TLS.
2. **Xác minh danh tính backend:** Nginx kiểm tra certificate backend, chuỗi CA và tên dịch vụ mà Nginx định kết nối.

Chỉ cấu hình `grpc_pass grpcs://...;` chưa đủ để đảm bảo backend đã được xác thực. Theo mặc định của module gRPC, xác minh certificate upstream bị tắt; SNI cũng không được gửi nếu chưa bật. Bài này hướng dẫn bật và cấu hình rõ các cơ chế đó.

Bài thuộc chương **gRPC** của module `NETWORK_PROXY_NGINX`. Module thực hành Nginx làm web server/reverse proxy với virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt TLS client–Nginx với TLS Nginx–gRPC backend.
2. Giải thích vì sao gRPC cần HTTP/2 và vì sao dùng `grpc_pass` thay cho `proxy_pass`.
3. Cấu hình `grpc_pass grpcs://...` cho một backend hoặc nhóm `upstream`.
4. Bật xác minh certificate bằng `grpc_ssl_verify` và `grpc_ssl_trusted_certificate`.
5. Thiết lập tên xác minh và SNI bằng `grpc_ssl_name` cùng `grpc_ssl_server_name`.
6. Phân biệt địa chỉ socket, tên TLS/SNI và HTTP authority/Host của dịch vụ.
7. Cấu hình mTLS để backend xác minh certificate client do Nginx trình ra.
8. Thiết kế timeout, retry và logging phù hợp với RPC unary hoặc streaming.
9. Thực hành tạo CA nội bộ, backend gRPC TLS và kiểm thử qua Nginx bằng `grpcurl`.

## 2. gRPC, HTTP/2 và vai trò của Nginx

gRPC là framework gọi thủ tục từ xa (Remote Procedure Call). Một lời gọi gRPC thường được biểu diễn bằng HTTP/2 request, có path theo dạng:

```text
/package.Service/Method
```

Payload thường được mã hóa bằng Protocol Buffers; response có thể mang message và metadata trong HTTP/2 headers/trailers. gRPC status của ứng dụng được truyền qua trailer `grpc-status`, vì vậy không thể chỉ nhìn HTTP status để kết luận RPC thành công hay thất bại.

Nginx có module `ngx_http_grpc_module` để proxy gRPC tới một dịch vụ gRPC. Module này cần hỗ trợ HTTP/2 trong bản Nginx. Khi Nginx nhận gRPC qua TLS từ client, frontend cần phục vụ HTTP/2; khi Nginx gọi backend gRPC qua TLS, module dùng `grpcs://`.

### 2.1. gRPC plaintext và gRPC TLS upstream

Hai scheme của `grpc_pass` thường gặp:

```nginx
# gRPC không mã hóa trên chặng upstream:
grpc_pass grpc://127.0.0.1:9000;

# gRPC qua TLS trên chặng upstream:
grpc_pass grpcs://127.0.0.1:9443;
```

`grpc://` không bật TLS. `grpcs://` tạo kết nối TLS đến gRPC server. Backend phải thật sự lắng nghe gRPC qua TLS và hỗ trợ HTTP/2; đổi scheme ở Nginx không thể biến một cổng plaintext thành TLS.

gRPC qua TLS thường dùng ALPN để thương lượng giao thức `h2`. TLS handshake thành công nhưng không thống nhất được HTTP/2 vẫn có thể khiến gRPC không hoạt động. Cần kiểm tra cả certificate lẫn giao thức ứng dụng trên chặng upstream.

### 2.2. Frontend HTTP/2

Ví dụ server Nginx nhận gRPC client qua TLS:

```nginx
server {
    listen 443 ssl;
    http2 on;

    server_name grpc.example.test;

    ssl_certificate     /etc/nginx/tls/grpc-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc-private.key;

    location / {
        grpc_pass grpcs://grpc_backend.internal.test:9443;
    }
}
```

Directive `http2 on;` là cách cấu hình ở các phiên bản Nginx mới. Với phiên bản cũ, cú pháp thường gặp là `listen 443 ssl http2;`; hãy dùng cú pháp được phiên bản cài đặt hỗ trợ. Module HTTP/2 cần được build/enabled trong Nginx.

Nếu client gRPC kết nối tới frontend qua TLS, certificate frontend phải hợp lệ với tên mà client sử dụng. Cấu hình frontend certificate không thay thế xác minh certificate backend ở chặng thứ hai.

### 2.3. Vì sao dùng grpc_pass thay vì proxy_pass?

`proxy_pass` dành cho HTTP reverse proxy thông thường. gRPC dùng HTTP/2 framing và trailers theo giao thức gRPC; Nginx cần module gRPC để chuyển tiếp đúng ngữ nghĩa đó.

```nginx
# Dùng cho gRPC:
location / {
    grpc_pass grpcs://grpc_backend.internal.test:9443;
}

# Không dùng proxy_pass để thay thế grpc_pass cho gRPC thông thường:
# location / {
#     proxy_pass https://grpc_backend.internal.test:9443;
# }
```

Không áp dụng máy móc `proxy_ssl_*` cho `grpc_pass`. Module gRPC có nhóm directive riêng là `grpc_ssl_*`, cũng như `grpc_connect_timeout`, `grpc_read_timeout` và `grpc_send_timeout`.

## 3. Hai phiên TLS độc lập trong mô hình re-encryption

Khi client dùng TLS tới Nginx và Nginx dùng TLS tới backend, có hai phiên TLS riêng biệt:

```text
Client                    Nginx                         gRPC backend
  │                         │                                  │
  │ ClientHello             │                                  │
  ├────────────────────────>│                                  │
  │<──── Server cert A ─────┤                                  │
  │                         │                                  │
  │     TLS session A       │ ClientHello + SNI                │
  │                         ├─────────────────────────────────>│
  │                         │<──── Server cert B ──────────────┤
  │                         │                                  │
  │                         │ Verify CA + certificate name     │
  │                         │                                  │
  │                         │     TLS session B                │
  │                         │                                  │
  │<══════ gRPC response ═══╪════ gRPC over HTTP/2 ═══════════>│
```

Nginx giải mã request từ phiên A, xử lý routing và tạo request gRPC mới qua phiên B. Vì vậy:

- Certificate frontend do **client** xác minh.
- Certificate upstream do **Nginx** xác minh.
- CA tin cậy ở client và CA tin cậy trong Nginx có thể khác nhau.
- SNI ở chặng client–Nginx và SNI ở chặng Nginx–backend là hai giá trị có thể khác nhau.
- TLS upstream không tự mã hóa các chặng khác, ví dụ backend tới database.

Đây là mô hình **TLS termination + TLS re-encryption**. Nó không phải TLS passthrough; Nginx là endpoint TLS ở cả hai phía.

## 4. Những directive grpc_ssl_* cần biết

Nginx có nhóm directive TLS riêng cho module gRPC:

| Directive | Chức năng |
|---|---|
| `grpc_ssl_verify on;` | Bật xác minh certificate server gRPC upstream |
| `grpc_ssl_trusted_certificate file;` | Chỉ định file PEM chứa CA tin cậy dùng để xác minh server |
| `grpc_ssl_verify_depth N;` | Giới hạn độ sâu chuỗi certificate |
| `grpc_ssl_server_name on;` | Bật gửi tên server qua TLS SNI |
| `grpc_ssl_name name;` | Chọn tên dùng để xác minh certificate và làm SNI khi SNI được bật |
| `grpc_ssl_protocols ...;` | Giới hạn phiên bản TLS được phép tới upstream |
| `grpc_ssl_ciphers ...;` | Cấu hình cipher suites theo cú pháp OpenSSL |
| `grpc_ssl_session_reuse on;` | Cho phép tái sử dụng TLS session |
| `grpc_ssl_certificate file;` | Certificate client mà Nginx trình cho backend khi dùng mTLS |
| `grpc_ssl_certificate_key file;` | Private key tương ứng với client certificate |
| `grpc_ssl_crl file;` | File CRL nếu chính sách xác minh certificate cần dùng |

Các directive này có thể đặt trong ngữ cảnh `http`, `server` hoặc `location` theo tài liệu module. Nên đặt ở scope hẹp phù hợp và kiểm tra cấu hình hợp nhất để tránh location ghi đè cấu hình xác minh.

### 4.1. Các mặc định có ý nghĩa bảo mật

Theo tài liệu module gRPC của Nginx:

| Directive | Mặc định | Hệ quả |
|---|---|---|
| `grpc_ssl_verify` | `off` | Certificate backend chưa được xác minh theo mặc định |
| `grpc_ssl_server_name` | `off` | SNI không được gửi theo mặc định |
| `grpc_ssl_name` | Host lấy từ phần host của `grpc_pass` | Nếu dùng tên nhóm upstream, mặc định có thể là tên nhóm |
| `grpc_ssl_verify_depth` | `1` | Độ sâu chuỗi verify mặc định là 1 |
| `grpc_ssl_protocols` | `TLSv1.2 TLSv1.3` | Chỉ cho phép các phiên bản này theo tài liệu hiện hành |
| `grpc_ssl_session_reuse` | `on` | Cho phép tái sử dụng TLS session |

**Điểm cần nhớ:** `grpcs://` bật TLS nhưng không tự bật xác minh certificate. Muốn xác thực backend, cần bật `grpc_ssl_verify on;`, chỉ định CA tin cậy và bảo đảm tên certificate phù hợp.

Không dùng `grpc_ssl_verify off;` như cách khắc phục lâu dài cho certificate lỗi, self-signed không được tin cậy hoặc hostname mismatch.

### 4.2. grpc_ssl_trusted_certificate không phải private key

`grpc_ssl_trusted_certificate` trỏ tới file PEM chứa các CA mà Nginx tin cậy để xác minh **certificate server upstream**.

File này không phải:

- Private key của backend.
- Certificate frontend dùng trong `ssl_certificate`.
- Client certificate Nginx dùng khi mTLS.
- Danh sách IP được phép kết nối.

Nếu backend dùng CA nội bộ, hãy đưa CA root/intermediate phù hợp vào file trust. Không thêm một certificate bất kỳ chỉ để bỏ qua lỗi verify.

## 5. SNI, tên xác minh và địa chỉ kết nối

Một lỗi thường gặp là backend có IP nội bộ nhưng certificate lại được cấp cho tên DNS của dịch vụ.

Giả sử:

- Nginx kết nối tới socket `10.0.0.21:9443`.
- Backend certificate có SAN `DNS:orders.grpc.internal`.
- Backend dùng SNI để chọn virtual host/certificate.
- Nginx cần xác minh certificate theo tên `orders.grpc.internal`.

Cấu hình:

```nginx
location / {
    grpc_pass grpcs://10.0.0.21:9443;

    grpc_ssl_server_name on;
    grpc_ssl_name orders.grpc.internal;

    grpc_ssl_verify on;
    grpc_ssl_trusted_certificate /etc/nginx/ca/internal-grpc-ca.pem;
    grpc_ssl_verify_depth 2;
}
```

| Thành phần | Giá trị | Vai trò |
|---|---|---|
| Địa chỉ kết nối | `10.0.0.21:9443` | Socket TCP mà Nginx kết nối |
| `grpc_ssl_name` | `orders.grpc.internal` | Tên dùng để xác minh certificate và làm SNI khi bật |
| `grpc_ssl_server_name` | `on` | Cho phép gửi SNI trong TLS ClientHello |
| `grpc_ssl_verify` | `on` | Yêu cầu xác minh certificate backend |
| Trusted CA | `internal-grpc-ca.pem` | CA ký certificate backend |

**SNI và hostname verification liên quan nhưng không đồng nghĩa.** SNI giúp backend chọn certificate phù hợp trong TLS handshake. Hostname verification kiểm tra certificate có đúng danh tính mà Nginx mong đợi hay không. `grpc_ssl_name` chỉ định tên; `grpc_ssl_server_name on;` bật gửi tên đó qua SNI.

### 5.1. Khi dùng tên nhóm upstream

Ví dụ:

```nginx
upstream grpc_pool {
    server 10.0.0.21:9443;
    server 10.0.0.22:9443;
}

location / {
    grpc_pass grpcs://grpc_pool;

    grpc_ssl_server_name on;
    grpc_ssl_name orders.grpc.internal;
    grpc_ssl_verify on;
    grpc_ssl_trusted_certificate /etc/nginx/ca/internal-grpc-ca.pem;
}
```

Tên nhóm `grpc_pool` là tên định tuyến trong cấu hình Nginx. Nó không nhất thiết là tên DNS xuất hiện trong SAN certificate. Nếu để mặc định, tên lấy từ host trong `grpc_pass` có thể không khớp certificate. Đặt rõ `grpc_ssl_name` theo danh tính dịch vụ đã cấp.

Các backend trong nhóm cần trình ra certificate hợp lệ cho tên dịch vụ chung `orders.grpc.internal` theo chính sách của hệ thống. Mỗi node có thể có key riêng; không bắt buộc dùng chung một private key. Điều quan trọng là danh tính được xác minh đúng và CA được tin cậy.

### 5.2. Host/authority của gRPC là lớp khác

HTTP/2 dùng pseudo-header `:authority` thay cho cách biểu diễn Host theo HTTP/1.1. `grpc_set_header` có thể thiết lập header gửi tới gRPC upstream, ví dụ:

```nginx
grpc_set_header Host orders.grpc.internal;
```

Header/authority phục vụ định tuyến HTTP/gRPC ở backend. Nó không thay thế `grpc_ssl_name` hoặc SNI; TLS handshake xảy ra trước khi HTTP/2 request được gửi. Khi backend route theo authority, cần cấu hình đúng cả hai lớp.

## 6. Cấu hình hoàn chỉnh: Nginx nhận gRPC TLS và gọi upstream TLS

Ví dụ dưới đây dùng một nhóm backend gRPC:

```nginx
# Trong ngữ cảnh http:
upstream orders_grpc_pool {
    server 10.0.0.21:9443;
    server 10.0.0.22:9443;
}

server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;

    # Certificate cho client -> Nginx.
    ssl_certificate     /etc/nginx/tls/grpc-public-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc-public.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        # HTTP/2 gRPC over TLS tới upstream group.
        grpc_pass grpcs://orders_grpc_pool;

        # Danh tính TLS của dịch vụ backend.
        grpc_ssl_server_name on;
        grpc_ssl_name orders.grpc.internal;

        # Xác minh certificate backend.
        grpc_ssl_verify on;
        grpc_ssl_trusted_certificate /etc/nginx/ca/internal-grpc-ca.pem;
        grpc_ssl_verify_depth 2;
        grpc_ssl_protocols TLSv1.2 TLSv1.3;

        # Authority/Host mà gRPC backend nhận.
        grpc_set_header Host orders.grpc.internal;

        grpc_connect_timeout 5s;
        grpc_send_timeout 30s;
        grpc_read_timeout 60s;
    }
}
```

Các điều kiện cần đúng:

1. Bản Nginx có module HTTP/2 và module gRPC.
2. Frontend certificate hợp lệ với tên `grpc.example.test`.
3. Backend `10.0.0.21:9443` và `10.0.0.22:9443` thực sự nói gRPC qua TLS/HTTP/2.
4. Cả hai certificate backend có SAN phù hợp với `orders.grpc.internal`.
5. File CA tin cậy đúng chuỗi ký của certificate backend.
6. Backend chấp nhận authority/Host mà Nginx gửi.
7. Tường lửa, DNS và định tuyến cho phép Nginx kết nối tới cả hai node.

Nếu backend chỉ chạy plaintext gRPC, phải dùng `grpc://` thay vì `grpcs://`; nếu backend TLS nhưng Nginx dùng `grpc://`, giao thức không khớp và request sẽ lỗi.

### Cú pháp HTTP/2 theo phiên bản Nginx

Trong ví dụ dùng:

```nginx
listen 443 ssl;
http2 on;
```

Với phiên bản Nginx cũ hơn chưa có directive `http2 on;`, cú pháp thường gặp là:

```nginx
listen 443 ssl http2;
```

Chọn cú pháp theo phiên bản đang cài; không khai báo cả hai cách một cách máy móc. Có thể kiểm tra phiên bản và module build bằng `nginx -V`.

## 7. Mutual TLS: backend yêu cầu certificate client từ Nginx

TLS server authentication cho phép Nginx xác minh backend. Trong một số môi trường, backend còn yêu cầu **mutual TLS (mTLS)**: Nginx phải trình certificate client để backend xác minh danh tính proxy.

```text
Nginx (gRPC TLS client)                  gRPC backend (TLS server)
          │                                         │
          ├──── ClientHello + SNI ─────────────────>│
          │<─── Server certificate ─────────────────┤
          ├─ Verify backend CA + hostname           │
          │<─── CertificateRequest (mTLS) ──────────┤
          ├──── Client certificate + proof of key ─>│
          │                      Backend verify CA/client identity
          └──────── TLS session established ─────────┘
```

Sơ đồ mô tả logic, không phải thứ tự byte chính xác của mọi phiên bản TLS.

### 7.1. Cấu hình phía Nginx

```nginx
location / {
    grpc_pass grpcs://orders.grpc.internal:9443;

    # Xác minh server backend:
    grpc_ssl_server_name on;
    grpc_ssl_name orders.grpc.internal;
    grpc_ssl_verify on;
    grpc_ssl_trusted_certificate /etc/nginx/ca/backend-server-ca.pem;
    grpc_ssl_verify_depth 2;

    # Certificate client mà Nginx trình cho backend:
    grpc_ssl_certificate     /etc/nginx/mtls/nginx-grpc-client.crt;
    grpc_ssl_certificate_key /etc/nginx/mtls/nginx-grpc-client.key;
}
```

Hai nhóm certificate có vai trò khác nhau:

- `grpc_ssl_trusted_certificate`: CA Nginx tin để xác minh **certificate backend**.
- `grpc_ssl_certificate`: certificate **client** Nginx trình cho backend.
- `grpc_ssl_certificate_key`: private key tương ứng với client certificate.

Backend cần cấu hình tin CA đã cấp client certificate cho Nginx và yêu cầu client certificate trong TLS handshake. Việc đặt `grpc_ssl_certificate` ở Nginx không tự khiến backend chấp nhận nó.

### 7.2. Phía backend cần tin CA client

Backend gRPC phải:

1. Bật yêu cầu client certificate trong cấu hình TLS.
2. Tin CA phát hành client certificate của Nginx.
3. Kiểm tra danh tính client certificate và chính sách dịch vụ.
4. Từ chối certificate không hợp lệ hoặc không thuộc nhóm được phép.

Nếu backend là một TLS gateway đứng trước ứng dụng gRPC plaintext, gateway xác minh mTLS rồi chuyển tiếp nội bộ. Khi đó cần thiết kế metadata danh tính qua gateway có kiểm soát; ứng dụng phía sau không tự động biết certificate đã được xác minh.

mTLS xác thực **dịch vụ/proxy ở tầng kết nối**. Nó không thay thế xác thực người dùng cuối, token, authorization hoặc quyền gọi từng RPC.

## 8. CA, certificate chain và SAN

Để Nginx xác minh upstream, certificate backend phải có chuỗi tin cậy và danh tính đúng:

```text
Root CA
  └── Intermediate CA (nếu có)
        └── Server certificate của gRPC backend
              SAN: DNS:orders.grpc.internal
              EKU: serverAuth
```

Những điều cần kiểm tra:

- **SAN (Subject Alternative Name):** chứa tên DNS hoặc IP mà Nginx xác minh.
- **Issuer/chain:** certificate được ký bởi CA có trong file trusted certificate, hoặc chuỗi có thể dẫn tới CA tin cậy.
- **Thời hạn:** certificate chưa hết hạn và chưa ở ngoài thời gian hiệu lực.
- **Key usage/EKU:** phù hợp vai trò server authentication.
- **Private key:** backend sở hữu private key tương ứng và không để lộ cho Nginx.
- **Intermediate:** backend gửi chain cần thiết; CA bundle của Nginx có root/intermediate tin cậy theo thiết kế.

Có thể kiểm tra certificate backend bằng OpenSSL:

```bash
openssl s_client \
  -connect 10.0.0.21:9443 \
  -servername orders.grpc.internal \
  -alpn h2 \
  -CAfile /etc/nginx/ca/internal-grpc-ca.pem \
  -verify_hostname orders.grpc.internal \
  -verify_return_error < /dev/null
```

Các tham số quan trọng:

| Tùy chọn | Vai trò |
|---|---|
| `-connect` | Địa chỉ socket TCP |
| `-servername` | Gửi tên SNI trong TLS ClientHello |
| `-alpn h2` | Đề nghị thương lượng HTTP/2 |
| `-CAfile` | Chỉ định CA tin cậy |
| `-verify_hostname` | Xác minh hostname trong certificate |
| `-verify_return_error` | Dừng khi xác minh thất bại |

Kết quả xác minh certificate thành công không chứng minh RPC nghiệp vụ hoạt động. Cần thêm một client gRPC thật để kiểm tra HTTP/2, service/method và message.

## 9. Timeout, deadline và retry trong gRPC

gRPC có thể xử lý RPC ngắn, RPC kéo dài và streaming. Timeout của Nginx và deadline của ứng dụng là hai khái niệm khác nhau.

### 9.1. Các timeout grpc_*

| Directive | Mặc định thường được tài liệu nêu | Ý nghĩa |
|---|---:|---|
| `grpc_connect_timeout` | `60s` | Thời gian thiết lập kết nối tới gRPC upstream |
| `grpc_send_timeout` | `60s` | Khoảng giữa các lần ghi request tới upstream |
| `grpc_read_timeout` | `60s` | Khoảng giữa các lần đọc response từ upstream |

`grpc_connect_timeout` thường không thể vượt quá giới hạn khoảng 75 giây do điều kiện hệ thống. `grpc_send_timeout` và `grpc_read_timeout` không phải tổng thời gian truyền toàn bộ request/response; chúng theo dõi khoảng giữa hai lần I/O liên tiếp.

Ví dụ RPC streaming có thể sống lâu hơn 60 giây nếu dữ liệu tiếp tục được truyền trong khoảng cho phép:

```text
Server gửi message/heartbeat
  0s ─── 20s ─── 40s ─── 60s ─── 80s

grpc_read_timeout = 30s
Mỗi khoảng im lặng là 20s, nên kết nối có thể tiếp tục.
```

Nếu server im lặng quá 30 giây, Nginx có thể đóng kết nối dù RPC chưa đạt deadline nghiệp vụ.

### 9.2. Deadline tổng phải do client/ứng dụng quản lý

Một RPC cần hoàn tất trong 2 giây nên có deadline tổng ở client hoặc tầng ứng dụng. `grpc_read_timeout` không thay deadline vì server có thể gửi một phần response trước mỗi khoảng timeout và kéo dài vô hạn nếu không có giới hạn khác.

Khi client hủy RPC hoặc deadline hết hạn, ứng dụng backend cần xử lý cancellation và giải phóng công việc tương ứng. Nginx timeout chỉ đóng luồng kết nối ở proxy; nó không đảm bảo mọi công việc nền trong backend tự động dừng.

### 9.3. Retry có thể lặp tác vụ

Nginx hỗ trợ `grpc_next_upstream` để chuyển request sang server khác trong một số trường hợp:

```nginx
location / {
    grpc_pass grpcs://orders_grpc_pool;

    grpc_next_upstream error timeout;
    grpc_next_upstream_tries 2;
    grpc_next_upstream_timeout 5s;
}
```

Cần thận trọng với RPC có tác dụng phụ. Một lời gọi gRPC thường được biểu diễn bằng HTTP POST. Nếu backend đã thực hiện giao dịch nhưng kết nối lỗi trước khi Nginx nhận được response, retry có thể khiến thao tác được thực hiện lần nữa nếu cho phép retry request không idempotent.

Directive `grpc_next_upstream non_idempotent` có thể cho phép retry thêm những request không idempotent trong các trường hợp tương ứng. Không bật tùy chọn đó chỉ để giảm lỗi nếu chưa có idempotency key, deduplication hoặc cơ chế bảo vệ giao dịch.

Ngoài ra, gRPC status nằm trong trailer; HTTP status cuối cùng và gRPC application status không đồng nghĩa. Một RPC có thể có HTTP 200 nhưng trailer `grpc-status` biểu thị lỗi ứng dụng. Không giả định mọi gRPC status lỗi sẽ tự động được xử lý như `http_503` trong retry policy.

## 10. Lab: tạo CA và certificate cho gRPC backend

Lab sử dụng một gRPC health server Go với TLS, Nginx làm gRPC reverse proxy và `grpcurl` làm client. Nginx nhận TLS/HTTP2 từ client rồi tạo TLS/HTTP2 mới tới backend. Đây là hướng dẫn thực hành; các lệnh chưa được chạy trên môi trường thực tế trong lúc soạn bài.

Yêu cầu:

- Nginx có module HTTP/2 và gRPC.
- OpenSSL, Go và `grpcurl`.
- Các cổng loopback 18443 và 19443 chưa bị sử dụng.
- Môi trường có thể tải dependency Go nếu chưa có.

### 10.1. Tạo CA lab

```bash
mkdir -p /tmp/nginx-grpc-tls
cd /tmp/nginx-grpc-tls
umask 077

openssl req -x509 -newkey rsa:2048 -nodes -sha256 -days 7 \
  -keyout ca.key -out ca.crt \
  -subj "/CN=Nginx gRPC Lab Root CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"
```

`ca.key` là private key của CA lab, phải được bảo vệ; `ca.crt` là certificate CA dùng để xác minh server trong bài. Không dùng CA này làm CA production, không commit private key vào Git và không thêm nó vào trust store toàn hệ thống.

### 10.2. Tạo certificate cho backend

Backend sẽ lắng nghe `127.0.0.1:19443` nhưng Nginx xác minh theo tên `backend.grpc.test`. Certificate có SAN DNS tương ứng và IP loopback để tiện kiểm tra trực tiếp bằng client.

```bash
openssl req -new -newkey rsa:2048 -nodes -sha256 \
  -keyout backend.key -out backend.csr \
  -subj "/CN=backend.grpc.test"

cat > backend.ext <<'EOF'
subjectAltName=DNS:backend.grpc.test,IP:127.0.0.1
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
EOF

openssl x509 -req -in backend.csr \
  -CA ca.crt -CAkey ca.key -CAcreateserial \
  -out backend.crt -days 7 -sha256 -extfile backend.ext
```

### 10.3. Tạo certificate cho frontend Nginx

Client lab kết nối tới `127.0.0.1:18443`. Tạo certificate frontend có IP SAN tương ứng:

```bash
openssl req -new -newkey rsa:2048 -nodes -sha256 \
  -keyout frontend.key -out frontend.csr \
  -subj "/CN=127.0.0.1"

cat > frontend.ext <<'EOF'
subjectAltName=IP:127.0.0.1
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
EOF

openssl x509 -req -in frontend.csr \
  -CA ca.crt -CAkey ca.key -CAcreateserial \
  -out frontend.crt -days 7 -sha256 -extfile frontend.ext
```

Hai certificate được CA lab ký. Frontend certificate dùng cho client → Nginx; backend certificate dùng cho Nginx → gRPC server. Chúng là hai danh tính khác nhau.

### 10.4. Kiểm tra certificate

```bash
openssl verify -CAfile ca.crt backend.crt
openssl verify -CAfile ca.crt frontend.crt

openssl x509 -in backend.crt -noout -subject -issuer -dates -ext subjectAltName
openssl x509 -in frontend.crt -noout -subject -issuer -dates -ext subjectAltName
```

Kỳ vọng hai lệnh verify trả `OK`. Điều này kiểm tra chuỗi CA cơ bản; bước kiểm thử gRPC/TLS tiếp theo còn xác minh hostname, SNI và HTTP/2.

## 11. Lab: chạy gRPC backend TLS bằng Go

### 11.1. Khởi tạo chương trình

Trong thư mục lab:

```bash
go mod init grpc-tls-lab
go get google.golang.org/grpc
```

Tạo file `main.go`:

```go
package main

import (
    "log"
    "net"

    "google.golang.org/grpc"
    "google.golang.org/grpc/credentials"
    "google.golang.org/grpc/health"
    healthpb "google.golang.org/grpc/health/grpc_health_v1"
)

func main() {
    creds, err := credentials.NewServerTLSFromFile("backend.crt", "backend.key")
    if err != nil {
        log.Fatalf("load TLS credentials: %v", err)
    }

    listener, err := net.Listen("tcp", "127.0.0.1:19443")
    if err != nil {
        log.Fatalf("listen: %v", err)
    }

    server := grpc.NewServer(grpc.Creds(creds))
    healthServer := health.NewServer()
    healthServer.SetServingStatus("", healthpb.HealthCheckResponse_SERVING)
    healthpb.RegisterHealthServer(server, healthServer)

    log.Println("gRPC TLS backend listening on 127.0.0.1:19443")
    if err := server.Serve(listener); err != nil {
        log.Fatalf("serve: %v", err)
    }
}
```

Chạy backend:

```bash
go run main.go
```

Server chỉ bind loopback trong lab và cung cấp gRPC health service. Nó dùng certificate backend đã tạo. Đây không phải ứng dụng production; chưa có authentication, authorization, rate limit hoặc business method.

### 11.2. Tạo proto descriptor cho grpcurl

Tạo file `health.proto`:

```protobuf
syntax = "proto3";

package grpc.health.v1;

service Health {
  rpc Check(HealthCheckRequest) returns (HealthCheckResponse);
}

message HealthCheckRequest {
  string service = 1;
}

message HealthCheckResponse {
  enum ServingStatus {
    UNKNOWN = 0;
    SERVING = 1;
    NOT_SERVING = 2;
    SERVICE_UNKNOWN = 3;
  }
  ServingStatus status = 1;
}
```

File proto này mô tả method Check của gRPC health service để `grpcurl` biết cấu trúc request/response; Go server đã đăng ký service chuẩn từ thư viện gRPC.

### 11.3. Kiểm tra trực tiếp backend trước khi đi qua Nginx

```bash
grpcurl \
  -import-path . \
  -proto health.proto \
  -cacert ca.crt \
  127.0.0.1:19443 \
  grpc.health.v1.Health/Check
```

Vì certificate backend có SAN `IP:127.0.0.1`, grpcurl có thể xác minh tên khi kết nối trực tiếp tới loopback. Kết quả dự kiến có status `SERVING`. Nếu lệnh lỗi, xử lý backend TLS/gRPC trước khi thêm Nginx vào đường đi.

Có thể kiểm tra TLS/ALPN độc lập:

```bash
openssl s_client \
  -connect 127.0.0.1:19443 \
  -servername backend.grpc.test \
  -alpn h2 \
  -CAfile ca.crt \
  -verify_hostname backend.grpc.test \
  -verify_return_error < /dev/null
```

Kỳ vọng xác minh certificate thành công và ALPN chọn `h2` nếu server/client thương lượng hỗ trợ. TLS handshake thành công nhưng không có HTTP/2 phù hợp vẫn chưa đủ để chứng minh RPC hoạt động.

## 12. Lab: cấu hình Nginx xác minh upstream gRPC

Đặt khối cấu hình sau trong ngữ cảnh `http` của Nginx. Nếu file nằm trong `/etc/nginx/conf.d/*.conf` đã được include từ `http`, không tạo thêm một khối `http` lồng nhau.

```nginx
upstream grpc_tls_backend {
    server 127.0.0.1:19443;
}

server {
    listen 127.0.0.1:18443 ssl;
    http2 on;
    server_name grpc-front.test;

    # TLS certificate cho client -> Nginx.
    ssl_certificate     /tmp/nginx-grpc-tls/frontend.crt;
    ssl_certificate_key /tmp/nginx-grpc-tls/frontend.key;
    ssl_protocols TLSv1.2 TLSv1.3;

    location / {
        grpc_pass grpcs://grpc_tls_backend;

        # Xác minh danh tính backend theo DNS SAN.
        grpc_ssl_server_name on;
        grpc_ssl_name backend.grpc.test;
        grpc_ssl_verify on;
        grpc_ssl_trusted_certificate /tmp/nginx-grpc-tls/ca.crt;
        grpc_ssl_verify_depth 2;
        grpc_ssl_protocols TLSv1.2 TLSv1.3;

        grpc_connect_timeout 5s;
        grpc_send_timeout 30s;
        grpc_read_timeout 30s;
    }
}
```

Trong ví dụ:

- Nginx nhận TLS/HTTP2 ở `127.0.0.1:18443`.
- Nginx kết nối tới upstream socket `127.0.0.1:19443`.
- Certificate backend được kiểm tra theo `backend.grpc.test`.
- SNI được gửi bằng `grpc_ssl_server_name on;`.
- CA tin cậy là `ca.crt`.
- Frontend certificate và backend certificate là hai file khác nhau.

Tên upstream `grpc_tls_backend` chỉ dùng để định tuyến; nó không phải tên SAN. `grpc_ssl_name backend.grpc.test;` chỉ định danh tính cần xác minh.

### Kiểm tra và reload

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -ltnp | grep -E ':18443|:19443'
```

Chỉ reload khi `nginx -t` thành công. Nếu Nginx không đọc được certificate/key hoặc directive HTTP/2 không được hỗ trợ, cần sửa theo phiên bản/module và quyền file thực tế.

## 13. Kiểm thử qua Nginx và tạo lỗi có kiểm soát

### 13.1. Gọi gRPC qua Nginx

```bash
grpcurl \
  -import-path . \
  -proto health.proto \
  -cacert ca.crt \
  127.0.0.1:18443 \
  grpc.health.v1.Health/Check
```

Kết quả dự kiến vẫn là `SERVING`. Lời gọi đi qua frontend Nginx rồi tới backend TLS. Client xác minh certificate frontend; Nginx xác minh certificate backend.

Nếu gọi trực tiếp backend thành công nhưng qua Nginx lỗi, xem error log của Nginx và các directive `grpc_ssl_*`.

### 13.2. Thử hostname mismatch

Trong lab, đổi tạm:

```nginx
grpc_ssl_name wrong.grpc.test;
```

Giữ `grpc_ssl_verify on;` và `grpc_ssl_server_name on;`. Sau `nginx -t` và reload, gọi lại bằng grpcurl. Backend certificate không có SAN `wrong.grpc.test`, vì vậy xác minh danh tính được kỳ vọng thất bại; client có thể nhận lỗi gRPC transport/Unavailable hoặc lỗi gateway.

Khôi phục `grpc_ssl_name backend.grpc.test;` rồi kiểm tra và reload lại. Không tắt verify để “sửa” hostname mismatch.

### 13.3. Thử CA không tin cậy

Có thể tạm trỏ `grpc_ssl_trusted_certificate` tới một CA khác không ký backend certificate. Kết nối phải thất bại ở bước xác minh chuỗi. Khôi phục đúng `ca.crt` sau thử nghiệm.

Phép thử này giúp phân biệt:

- TCP kết nối được.
- TLS handshake có thể bắt đầu.
- Certificate chain có được tin cậy không.
- Tên server có khớp không.
- HTTP/2/gRPC có hoạt động không.

Đây là các điều kiện riêng biệt.

### 13.4. Sai scheme hoặc backend plaintext

Nếu backend chỉ hỗ trợ plaintext gRPC nhưng Nginx cấu hình `grpcs://`, TLS handshake sẽ thất bại. Nếu backend yêu cầu TLS mà Nginx dùng `grpc://`, hai phía cũng không thống nhất giao thức.

Kiểm tra scheme, listener và cổng thực tế. Không suy luận chỉ từ việc cổng là 443/9443; cần xác nhận dịch vụ thật sự chạy TLS và HTTP/2.

### 13.5. Dọn lab

Dừng Go server bằng `Ctrl+C`. Gỡ riêng server block lab, chạy `nginx -t` và reload cấu hình hợp lệ. Sau khi không còn cấu hình tham chiếu certificate, xóa các file thử nghiệm do bạn tạo trong `/tmp/nginx-grpc-tls`. Không xóa file cấu hình hoặc key ngoài phạm vi lab.

## 14. Logging và phân biệt lỗi TLS với lỗi gRPC

Một request gRPC có thể gặp lỗi ở nhiều tầng:

1. DNS/TCP không kết nối được.
2. TLS handshake thất bại.
3. Certificate chain hoặc hostname không hợp lệ.
4. TLS thành công nhưng HTTP/2/ALPN không phù hợp.
5. gRPC method/path không tồn tại.
6. Ứng dụng trả gRPC status lỗi trong trailers.
7. Timeout hoặc backend ngắt stream.

Ví dụ access log trong ngữ cảnh `http`:

```nginx
log_format grpc_upstream_diag
    '$remote_addr "$request" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'connect="$upstream_connect_time" '
    'header="$upstream_header_time" '
    'response="$upstream_response_time" '
    'request_time=$request_time';
```

Trong server frontend:

```nginx
access_log /var/log/nginx/grpc_upstream.log grpc_upstream_diag;
error_log  /var/log/nginx/error.log warn;
```

Các biến:

| Biến | Ý nghĩa |
|---|---|
| `$upstream_addr` | Địa chỉ peer Nginx đã liên hệ |
| `$upstream_status` | HTTP status của upstream nếu có |
| `$upstream_connect_time` | Thời gian kết nối tới upstream, có thể gồm TLS setup |
| `$upstream_header_time` | Thời gian nhận response header |
| `$upstream_response_time` | Thời gian nhận response upstream |
| `$request_time` | Thời gian xử lý request tổng tại Nginx |
| `$status` | HTTP status Nginx gửi client |

**Không đồng nhất `$status` với gRPC status.** Một response có HTTP 200 vẫn có thể mang `grpc-status` lỗi trong HTTP/2 trailers. Access log HTTP cơ bản không nhất thiết diễn giải đầy đủ trạng thái nghiệp vụ gRPC; cần metric/log của ứng dụng hoặc client tracing.

Nếu TLS handshake lỗi trước khi có HTTP response, `$upstream_status` có thể không có mã ứng dụng hữu ích. Hãy đọc error log và thử `openssl s_client` từ đúng network namespace của Nginx.

### Thông báo lỗi cần nhận diện

| Dấu hiệu | Nguyên nhân cần kiểm tra |
|---|---|
| `certificate verify failed` | CA không tin cậy, chain thiếu, certificate hết hạn hoặc lỗi xác minh |
| `hostname mismatch` | `grpc_ssl_name` không khớp SAN |
| Backend trả certificate không mong đợi | SNI tắt/sai hoặc backend virtual host chọn certificate mặc định |
| `wrong version number` | Dùng grpcs tới listener plaintext hoặc scheme/port không đúng |
| TLS thành công nhưng gRPC lỗi | ALPN/HTTP2, service path, protobuf, method hoặc backend protocol |
| HTTP 502 | Kết nối upstream/handshake/protocol thất bại hoặc lỗi gateway |
| HTTP 504 | Timeout kết nối/gửi/đọc theo cấu hình |
| HTTP 200 nhưng grpc-status lỗi | Lỗi ở tầng ứng dụng gRPC; xem trailers và log service |

## 15. Các lỗi cấu hình thường gặp

| Cấu hình hoặc hiện tượng | Vấn đề | Cách sửa |
|---|---|---|
| Dùng `proxy_pass https://...` cho gRPC | Dùng HTTP proxy module thay cho gRPC module | Dùng `grpc_pass grpcs://...` |
| Chỉ đổi `grpc://` thành `grpcs://` | TLS có nhưng verify vẫn mặc định off | Bật `grpc_ssl_verify on;` và cấu hình CA/name |
| Verify on nhưng không khai báo CA phù hợp | Nginx không có nguồn trust đúng cho backend | Dùng `grpc_ssl_trusted_certificate` với CA hợp lệ |
| Có CA nhưng tên sai | Certificate không khớp danh tính yêu cầu | Cấp SAN đúng hoặc đặt `grpc_ssl_name` đúng |
| Dùng upstream group làm TLS name | Tên group có thể không nằm trong SAN | Đặt `grpc_ssl_name` theo tên dịch vụ |
| Không bật SNI | Backend chọn certificate/virtual host mặc định | `grpc_ssl_server_name on;` |
| Nhầm `ssl_certificate` với `grpc_ssl_certificate` | Cấu hình certificate sai chiều | Phân biệt frontend server cert và mTLS client cert |
| Chỉ bật client cert ở Nginx | Backend chưa trust hoặc chưa yêu cầu mTLS | Cấu hình CA/client-auth ở backend |
| Client tới Nginx không dùng HTTP/2 | gRPC frontend không nhận đúng protocol | Bật HTTP/2 và kiểm tra ALPN h2 |
| Backend TLS nhưng không hỗ trợ HTTP/2 | TLS handshake có thể thành công nhưng RPC không chạy | Bảo đảm backend phục vụ gRPC/HTTP2 |
| Dùng `grpc_read_timeout` làm deadline tổng | Đây là khoảng giữa hai lần đọc | Đặt deadline ở client/application |
| Retry RPC tạo tác dụng phụ | Có thể thực hiện thao tác hai lần | Idempotency key, deduplication và retry policy thận trọng |

## 16. Checklist triển khai HTTPS upstream gRPC

Trước khi triển khai production, kiểm tra:

- [ ] Nginx build có module HTTP/2 và gRPC.
- [ ] Frontend gRPC nhận HTTP/2; TLS frontend dùng certificate đúng tên.
- [ ] `grpc_pass grpcs://...` trỏ tới đúng gRPC TLS listener.
- [ ] Backend hỗ trợ HTTP/2/ALPN phù hợp với gRPC.
- [ ] `grpc_ssl_verify on;` được bật ở scope cần bảo vệ.
- [ ] `grpc_ssl_trusted_certificate` chứa CA đã được phê duyệt.
- [ ] `grpc_ssl_name` khớp SAN của backend hoặc danh tính dịch vụ.
- [ ] `grpc_ssl_server_name on;` khi backend cần SNI.
- [ ] Các backend trong upstream group đều có certificate phù hợp với tên dịch vụ chung.
- [ ] Nếu dùng mTLS, Nginx có client cert/key và backend trust đúng CA client.
- [ ] Timeout connect/send/read phù hợp; deadline RPC được quản lý ở ứng dụng.
- [ ] Retry không làm lặp thao tác có tác dụng phụ.
- [ ] Logging có upstream/time/status nhưng không lộ token hoặc payload nhạy cảm.
- [ ] Đã kiểm thử từng backend trực tiếp, sau đó qua Nginx.
- [ ] Đã thử certificate sai CA, hostname sai và backend không sẵn sàng trong môi trường test.
- [ ] Có quy trình gia hạn, rotation và thu hồi certificate.

## 17. Bài tập tự kiểm tra

### Bài 1 — Chọn directive

Bạn cần proxy một gRPC service chạy TLS tại `10.0.0.21:9443`. Directive nào phù hợp?

**Đáp án:** `grpc_pass grpcs://10.0.0.21:9443;`. `grpcs://` dùng TLS cho gRPC upstream.

### Bài 2 — Mặc định xác minh

Nếu chỉ cấu hình `grpc_pass grpcs://backend:9443;`, Nginx có xác minh certificate backend theo mặc định không?

**Đáp án:** không. `grpc_ssl_verify` mặc định là `off`; cần bật rõ và cấu hình CA tin cậy.

### Bài 3 — SNI

Vì sao cần `grpc_ssl_server_name on;` khi backend phục vụ nhiều tên gRPC trên cùng IP?

**Đáp án:** để Nginx gửi tên dịch vụ qua TLS SNI, giúp backend chọn certificate/virtual host phù hợp. SNI không tự thay thế hostname verification.

### Bài 4 — Tên nhóm upstream

Cấu hình `grpc_pass grpcs://grpc_pool;` nhưng certificate có SAN `DNS:orders.grpc.internal`. Cần làm gì?

**Đáp án:** đặt `grpc_ssl_name orders.grpc.internal;` và bật `grpc_ssl_server_name on;`; bật verify và cung cấp CA tin cậy. Tên group không nhất thiết là danh tính certificate.

### Bài 5 — Phân biệt hai CA

Nginx tin CA A để xác minh backend; backend tin CA B để xác minh client certificate. Các directive Nginx nào liên quan?

**Đáp án:** `grpc_ssl_trusted_certificate` trỏ CA A; `grpc_ssl_certificate` và `grpc_ssl_certificate_key` cung cấp client cert/key do CA B cấp. Backend phải được cấu hình trust CA B.

### Bài 6 — TLS thành công, gRPC thất bại

OpenSSL xác minh certificate thành công nhưng `grpcurl` không gọi được method. Cần kiểm tra thêm gì?

**Đáp án:** ALPN/HTTP2, gRPC service/method path, protobuf descriptor, listener và log backend. TLS chỉ xác minh kênh và danh tính, không xác nhận RPC method tồn tại.

### Bài 7 — Timeout

`grpc_read_timeout 30s` có nghĩa một RPC không được kéo dài quá 30 giây?

**Đáp án:** không. Đây là khoảng giữa các lần đọc response từ upstream. RPC có thể dài hơn nếu dữ liệu tiếp tục đến; deadline tổng cần được đặt ở client/application.

### Bài 8 — HTTP 200 nhưng RPC lỗi

Nginx log `status=200` nhưng client báo gRPC status lỗi. Có mâu thuẫn không?

**Đáp án:** không. HTTP status và gRPC status là hai lớp khác nhau; gRPC status được truyền trong trailers. Cần xem client result và log/metric ứng dụng.

### Bài 9 — Retry POST

Một RPC tạo giao dịch đã được backend thực hiện nhưng kết nối bị đứt trước response. Nếu Nginx retry request sang backend khác có thể xảy ra điều gì?

**Đáp án:** giao dịch có thể bị thực hiện lần thứ hai nếu ứng dụng không có idempotency/deduplication. Retry cần chính sách theo ngữ nghĩa RPC, không bật non-idempotent một cách tùy tiện.

### Bài 10 — Backend group

Một nhóm có ba backend, mỗi backend có certificate riêng nhưng đều chứa SAN `DNS:orders.grpc.internal`. Cấu hình một `grpc_ssl_name orders.grpc.internal;` có phù hợp không?

**Đáp án:** có, nếu mọi certificate đều có chuỗi CA hợp lệ, còn hạn và chứa SAN đó. Mỗi node có thể giữ private key riêng; không cần chia sẻ private key.

## 18. Tổng kết và tài liệu tham khảo

- gRPC dùng HTTP/2; Nginx cần module gRPC và HTTP/2. Dùng `grpc_pass` để proxy gRPC; dùng `grpcs://` khi upstream cần TLS.
- TLS client → Nginx và TLS Nginx → backend là hai phiên độc lập. Certificate frontend không xác minh backend.
- `grpc_ssl_verify` mặc định `off`; `grpc_ssl_server_name` mặc định `off`. Cần bật tường minh khi muốn xác minh backend.
- `grpc_ssl_trusted_certificate` cung cấp CA tin cậy; `grpc_ssl_name` chọn danh tính kiểm tra và SNI khi SNI được bật.
- Tên group upstream không nhất thiết là tên certificate. Với nhiều node, có thể dùng một danh tính DNS dịch vụ chung trong SAN của từng certificate.
- mTLS cần client certificate/key ở Nginx và backend phải tin CA phát hành client certificate.
- `grpc_read_timeout` và `grpc_send_timeout` là khoảng giữa các lần I/O, không phải deadline tổng. Retry RPC có tác dụng phụ phải được thiết kế idempotent.
- Log HTTP status không thay cho gRPC status trong trailers; cần kết hợp log/metric ứng dụng và chẩn đoán TLS/HTTP2.

Tài liệu chính thức:

- [Nginx — ngx_http_grpc_module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html): `grpc_pass`, `grpcs://`, `grpc_ssl_*`, timeout, retry và header.
- [Nginx — HTTP/2 module](https://nginx.org/en/docs/http/ngx_http_v2_module.html): bật HTTP/2 cho frontend.
- [Nginx — HTTP SSL module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): certificate và TLS cho client → Nginx.
- [gRPC — Authentication](https://grpc.io/docs/guides/auth/): TLS, mutual TLS và xác thực trong gRPC.
- [gRPC — Deadlines](https://grpc.io/docs/guides/deadlines/): deadline và thời gian sống của RPC.
- [gRPC — Health Checking](https://grpc.io/docs/guides/health-checking/): health service và kiểm tra trạng thái gRPC.
- [OpenSSL — s_client](https://docs.openssl.org/master/man1/openssl-s_client/): kiểm tra TLS, SNI, ALPN và certificate.

Khi cấu hình TLS cho gRPC upstream, hãy xác định rõ **Nginx đang kết nối tới địa chỉ nào, backend phải chứng minh danh tính nào, CA nào được tin và HTTP/2 có được thương lượng đúng không**. Chỉ khi cả bốn điều kiện được kiểm chứng, chặng Nginx–gRPC backend mới vừa được mã hóa vừa xác thực đúng dịch vụ nhận request.
