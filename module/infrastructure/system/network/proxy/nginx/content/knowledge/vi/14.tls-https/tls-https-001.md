# Vai trò của Nginx tại điểm kết thúc TLS

## 1. Điểm kết thúc TLS là gì?

Trong một hệ thống web, client thường truy cập `https://app.example.test` để trao đổi dữ liệu qua **HTTPS** (HTTP được bảo vệ bởi TLS). Khi Nginx là **điểm kết thúc TLS** (*TLS termination point*), chính Nginx nhận kết nối TLS, trình bày chứng chỉ, hoàn tất bắt tay mật mã và giải mã bản ghi TLS để xử lý HTTP request.

Ví dụ ứng dụng thương mại điện tử triển khai:

```text
Trình duyệt (HTTPS)
       |
       | TLS được thiết lập với Nginx
       v
Nginx (TLS endpoint + HTTP reverse proxy)
       |
       | HTTP nội bộ hoặc HTTPS riêng đến backend
       v
Ứng dụng (API, frontend, WebSocket, gRPC...)
```

**Điểm mấu chốt:** Nginx kết thúc TLS ở **chặng client → Nginx**. Chặng **Nginx → upstream** là kết nối riêng, có thể dùng HTTP không mã hóa hoặc HTTPS được thiết lập một lần nữa. Không được kết luận “toàn bộ đường đi đã an toàn” chỉ vì trình duyệt hiện ổ khóa HTTPS.

Bài thuộc chương **TLS và HTTPS** của module **NETWORK_PROXY_NGINX**. Nội dung đặt trong bối cảnh thực hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS; đồng thời liên hệ cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

**Kết quả mong đợi:** người học giải thích được ranh giới bảo vệ TLS, trách nhiệm chứng chỉ và private key, vai trò SNI/ALPN, thiết kế HTTP→HTTPS, cách gửi scheme cho backend, sự khác nhau giữa termination/re-encryption/passthrough, và cách kiểm tra bằng `openssl`, `curl`, log.

## 2. Nginx đồng thời giữ hai vai trò trên hai kết nối

Ở phía ngoài Nginx là **server TLS**. Sau khi bắt tay hoàn tất, nó là **HTTP server** đối với client. Ở phía trong nó có thể đồng thời là **HTTP client** khi gửi request đến ứng dụng.

```mermaid
flowchart LR
    C["Browser / API client"]
    N["Nginx<br/>TLS server + HTTP reverse proxy"]
    B["HTTP backend"]
    C -->|"TLS 1.2/1.3; HTTPS"| N
    N -->|"HTTP/1.1; không TLS"| B
    B -->|"HTTP response"| N
    N -->|"HTTPS response"| C
```

Ví dụ client gọi `GET /api/orders`:

1. Client kết nối tới địa chỉ IP/cổng HTTPS mà Nginx lắng nghe, thường TCP 443.
2. Client gửi TLS ClientHello, có thể chứa **SNI** (tên host) và danh sách **ALPN** (giao thức ứng dụng hỗ trợ).
3. Nginx lựa chọn cấu hình HTTPS phù hợp, gửi certificate chain và thực hiện các bước bắt tay TLS để thiết lập khóa phiên.
4. Sau khi TLS được thiết lập, Nginx nhận HTTP request **bên trong kết nối đã mã hóa**.
5. Nginx dùng `server_name`, `location`, chính sách truy cập và `proxy_pass` để quyết định cách xử lý.
6. Nginx tạo một request upstream **mới** đến backend, có thể không mã hóa hoặc qua một phiên TLS riêng.
7. Nginx nhận response backend và gửi nó lại cho client qua kết nối TLS phía ngoài.

Nếu client dùng **HTTP/2 over TLS** mà backend chỉ hỗ trợ HTTP/1.1, Nginx vẫn có thể phục vụ bình thường: đây là hai kết nối/giao thức khác nhau.

### Thế nào là “giải mã ở Nginx”?

Nginx thực hiện mã hóa/giải mã tại endpoint của nó nên có thể kiểm tra method, URI, headers và body sau TLS. Do đó Nginx mới có thể:

- Chọn `location /api/`, `/assets/` hoặc `/`.
- Áp dụng `limit_req`, `limit_conn`, `allow`/`deny` và các chính sách authentication thích hợp.
- Định tuyến `proxy_pass` tới `upstream`, sử dụng load balancing.
- Thêm, bỏ hoặc chuẩn hóa HTTP headers.
- Gzip, buffering, caching hoặc phục vụ file tĩnh tùy yêu cầu.
- Ghi access log với URI, status và upstream timing.

Đây là **khác biệt với TLS passthrough**, nơi Nginx không giải mã HTTP ở lớp HTTP cho luồng đi qua.

## 3. TLS handshake tại Nginx: những bước cần hiểu

Không cần thuộc mọi trường của TLS packet để cấu hình Nginx, nhưng cần biết nhiệm vụ của endpoint:

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx TLS endpoint
    participant A as HTTP backend
    C->>N: TCP connect / TLS ClientHello (SNI, ALPN)
    N-->>C: ServerHello, certificate, TLS handshake messages
    C->>C: Kiểm tra tên miền, CA, hạn dùng, chữ ký và policy
    C-->>N: Hoàn tất handshake TLS, thiết lập khóa phiên
    C->>N: HTTP request qua TLS
    N->>A: HTTP request (hoặc HTTPS riêng)
    A-->>N: HTTP response
    N-->>C: HTTP response được bảo vệ bởi TLS
```

Mô hình này **giản lược** trình tự TLS 1.2/1.3. Chứng chỉ không “mã hóa toàn bộ HTTP response” trực tiếp: TLS sử dụng khóa phiên được thỏa thuận để mã hóa dữ liệu, còn khóa riêng/chứng chỉ tham gia việc chứng minh danh tính và bảo vệ quá trình bắt tay theo bộ thuật toán.

Client kiểm tra:

- Chứng chỉ có hợp lệ cho **hostname** đang truy cập không (SAN/domain).
- Có thể xây dựng chain tin cậy từ chứng chỉ máy chủ qua CA trung gian đến trust store không.
- Chứng chỉ còn hạn và đáp ứng yêu cầu kiểm tra của client không.
- Handshake có phiên bản TLS/cipher suite/thuật toán phù hợp không.

Nginx cần giữ **private key** an toàn. Client bình thường chỉ nhận chứng chỉ công khai và các bản tin handshake, **không nhận private key**.

**Giới hạn của TLS:** TLS bảo vệ kết nối qua mạng khỏi nghe lén/sửa đổi không được phát hiện và xác thực endpoint theo cơ chế PKI, nhưng không ngăn ứng dụng backend có lỗ hổng SQL injection, authorization sai, response cache nhầm người dùng, hoặc việc hệ thống lưu log chứa dữ liệu nhạy cảm.

## 4. Certificate, private key và full chain: Nginx phải quản lý gì?

Trong cấu hình HTTPS của HTTP module:

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}
```

| Thành phần | Vai trò | Nguyên tắc vận hành |
| --- | --- | --- |
| `ssl_certificate` | Đường dẫn PEM chứa chứng chỉ máy chủ và certificate chain cần thiết | Chứng chỉ máy chủ đứng trước, các CA intermediate đi sau; không tự đưa root CA nếu không cần |
| `ssl_certificate_key` | Private key tương ứng với chứng chỉ | Chỉ cấp quyền đọc cho tiến trình cần thiết; không đưa vào Git/repo/log |
| `server_name` | Tên host mà server block phục vụ | Không thay thế việc cert phải hợp lệ cho hostname |
| `listen 443 ssl` | Chỉ định socket nhận TLS ở HTTP context | `ssl` ở đây là tham số `listen`, không phải directive `ssl on;` cũ |
| Trust store client | Nơi client lưu CA tin cậy | Không phải một file mà Nginx có thể áp đặt cho mọi client |

Trong production, certificate chain thường gồm **leaf cert + intermediate CA cert(s)**. Nếu quên intermediate, một số client sẽ báo lỗi `unable to get local issuer certificate` dù browser khác đã cache intermediate và vẫn kết nối được.

**Chứng chỉ hợp lệ không làm cho private key an toàn nếu quyền truy cập tệp quá rộng.** Cần khóa file, backup, kiểm soát truy cập secrets và quy trình quay vòng. Nginx master process phải đọc được key để khởi động/reload, còn worker hoạt động theo quyền ứng dụng được cấp.

### Chứng chỉ tự ký và chứng chỉ được CA tin cậy

- **Self-signed**: hữu ích cho lab, nhưng client mặc định không tin nếu chưa thêm cert/CA vào trust store.
- **Chứng chỉ được CA công khai tin cậy**: phù hợp hostname public sau khi hoàn tất xác minh domain và chain.
- **CA nội bộ**: phù hợp backend/mạng doanh nghiệp nếu các client liên quan được cấu hình tin CA đó.

**Không dùng `curl -k`/`--insecure` làm giải pháp vận hành**; nó bỏ bước xác minh chứng chỉ và có thể che giấu một lỗi cấu hình hoặc kẻ trung gian.

## 5. SNI, `server_name` và virtual host HTTPS

Nhiều domain có thể cùng đi vào một địa chỉ IP/cổng 443:

```text
api.example.test ───┐
                    ├── 203.0.113.10:443 ──> Nginx HTTPS
shop.example.test ──┘                            |
                                                 +--> HTTP routing
```

**SNI (Server Name Indication)** là phần của TLS ClientHello cho phép client thông báo hostname dự định kết nối **trước khi HTTP request được giải mã**. Nginx dùng SNI và cấu hình server HTTPS để chọn chứng chỉ/những thiết lập liên quan; sau handshake, `Host` của HTTP request vẫn phải được xử lý ở lớp HTTP.

```nginx
server {
    listen 443 ssl;
    server_name api.example.test;

    ssl_certificate     /etc/nginx/tls/api-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/api-key.pem;

    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}

server {
    listen 443 ssl;
    server_name shop.example.test;

    ssl_certificate     /etc/nginx/tls/shop-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/shop-key.pem;

    location / {
        proxy_pass http://127.0.0.1:4173;
    }
}
```

Các tệp cert/key phải tồn tại, phù hợp hostname và có quyền đọc. Nếu client cũ **không gửi SNI**, Nginx có thể chọn certificate của default server trên cặp địa chỉ/cổng. Điều đó có thể dẫn tới lỗi hostname mismatch nếu default certificate không bao phủ tên miền client muốn truy cập.

**SNI và HTTP Host không phải một trường duy nhất.** Có thể có trường hợp SNI và Host khác nhau. Nếu chính sách bảo mật cần buộc chúng tương thích, phải thực thi kiểm tra phù hợp; không dựa vào việc server block được chọn là bằng chứng mọi tên miền đã được xác thực.

### Default server và chính sách đối với SNI không mong muốn

Một số hệ thống muốn từ chối handshake với tên miền không được phục vụ:

```nginx
# Dành cho bản Nginx hỗ trợ ssl_reject_handshake.
server {
    listen 443 ssl default_server;
    ssl_reject_handshake on;
}
```

Dùng tùy nhu cầu và bản Nginx. Một default server không có chứng chỉ không phù hợp mọi phiên bản/khách hàng; nên kiểm thử với client có/không có SNI, load balancer, health probe và quy tắc vận hành.

## 6. ALPN: Nginx chọn HTTP/1.1 hoặc HTTP/2 sau TLS

**ALPN** là extension trong TLS handshake để thương lượng giao thức ứng dụng cho kết nối ngoài, ví dụ `http/1.1` và `h2` (HTTP/2). HTTP/2 dùng ALPN khi chạy qua TLS trong triển khai phổ biến.

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    # Cú pháp cho ngx_http_v2_module từ Nginx 1.25.1:
    http2 on;

    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}
```

**Điều kiện:** `http2 on;` có từ phiên bản **1.25.1** và cần HTTP/2 module được build/nạp. Các bản cũ thường dùng `listen 443 ssl http2;`, không nên trộn cú pháp giữa các phiên bản khi chưa kiểm tra.

Dù client chọn `h2`, Nginx có thể tạo **HTTP/1.1 tới upstream** bằng `proxy_pass`. ALPN giữa client và Nginx không thương lượng thay cho kết nối Nginx → backend.

### HTTPS không đồng nghĩa HTTP/2 hoặc HTTP/3

- **HTTPS** mô tả HTTP được bảo vệ bằng TLS, không bắt buộc HTTP/2.
- HTTP/1.1 có thể chạy qua TLS.
- HTTP/2 thường chạy qua TLS trên kết nối TCP tới Nginx.
- HTTP/3 chạy trên **QUIC/UDP**, có cấu hình và hỗ trợ build riêng; không tự bật khi thêm `listen 443 ssl`.

**Nguyên tắc:** phân biệt TLS version, HTTP version và transport; đừng suy ra một thứ từ tên của thứ khác.

## 7. Ba kiến trúc phổ biến: termination, re-encryption và passthrough

Ba lựa chọn có cùng điểm tiếp nhận client nhưng ranh giới tin cậy khác nhau.

### Mô hình A — TLS termination rồi HTTP nội bộ

```mermaid
flowchart LR
    C["Client"] -->|"HTTPS"| N["Nginx<br/>giải mã HTTP"]
    N -->|"HTTP plaintext"| B["Backend"]
```

Điểm mạnh: Nginx tập trung chứng chỉ, routing, cache, WAF/ACL, log và cân bằng tải. Backend không phải xử lý TLS ở chặng này.

Đổi lại, dữ liệu từ Nginx đến backend **không được mã hóa trên đường truyền**. Cách này có thể hợp lý khi backend trên loopback/Unix socket hoặc mạng riêng được bảo vệ có threat model rõ; không tự coi một VPC/private subnet là bằng chứng mọi bên trong đều đáng tin.

### Mô hình B — Termination tại Nginx, sau đó TLS tới upstream

```mermaid
flowchart LR
    C["Client"] -->|"HTTPS TLS A"| N["Nginx<br/>decrypt + route"]
    N -->|"HTTPS TLS B"| B["Backend<br/>TLS server"]
```

Nginx **giải mã TLS A** để xử lý HTTP, rồi tạo kết nối **TLS B mới** bằng `proxy_pass https://...`. Chứng chỉ và trust/hostname verification ở hai kết nối được quản lý riêng.

Đây là **TLS re-encryption**, không phải “TLS gốc được giữ xuyên suốt”. Dữ liệu được giải mã trong Nginx; Nginx là một thực thể tin cậy có thể đọc nội dung và lập lại request.

### Mô hình C — TLS passthrough tới backend

```mermaid
flowchart LR
    C["Client"] -->|"TLS đến backend"| N["Nginx stream TCP<br/>không giải mã HTTP"]
    N -->|"Chuyển TLS record"| B["Backend<br/>TLS endpoint"]
```

Ở mô hình này backend mới là TLS endpoint. Nginx có thể chuyển tiếp TCP/UDP ở `stream` và, khi module phù hợp, đọc trước **SNI/ALPN trong ClientHello** để chọn backend mà không giải mã nội dung HTTP.

**Nginx không thể áp dụng bình thường `location /api/`, `proxy_cache`, HTTP header rewriting hoặc body inspection** khi chỉ chuyển tiếp TLS ciphertext. Mô hình này phù hợp nếu backend cần sở hữu TLS key hoặc khi chính sách đòi TLS đến ứng dụng cuối.

| Tiêu chí | Terminate + HTTP | Terminate + HTTPS | TLS passthrough |
| --- | --- | --- | --- |
| Nginx giữ private key cho TLS ngoài | Có | Có | Không nhất thiết |
| Nginx đọc URI/HTTP headers | Có | Có | Không |
| Dùng `location`, HTTP cache, rate theo URI | Có | Có | Không ở HTTP layer của ciphertext |
| TLS mã hóa chặng backend | Không | Có, nếu xác thực đúng | Có, giữa client và backend |
| Chứng chỉ backend | Không bắt buộc | Có cho TLS B | Có cho TLS client |
| Nginx có thể ghi log URI HTTP | Có | Có | Không khi chỉ passthrough |

Không có mô hình “an toàn tuyệt đối”. Chọn theo yêu cầu quan sát HTTP, ownership khóa, năng lực backend và ranh giới mạng.

## 8. Cấu hình HTTPS cơ bản: Nginx làm TLS endpoint HTTP

Ví dụ dưới đây minh họa virtual host production **với certificate đã được cấp** và backend nội bộ HTTP:

```nginx
# Khối HTTP chuyển hướng tới HTTPS; đặt trong http context.
server {
    listen 80;
    server_name app.example.test;

    return 308 https://app.example.test$request_uri;
}

# Khối TLS endpoint.
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    # Tường minh chính sách giao thức trên build tương thích.
    ssl_protocols TLSv1.2 TLSv1.3;

    # Tái sử dụng session giúp giảm một phần chi phí handshake.
    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 10m;

    location ^~ /api/ {
        proxy_pass http://127.0.0.1:3000;
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        proxy_set_header Host              $host;
        proxy_set_header X-Real-IP         $remote_addr;
        proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location / {
        proxy_pass http://127.0.0.1:4173;
        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Giải thích ý chính:

1. `listen 443 ssl` khởi động listener HTTPS; Nginx cần có certificate và private key hợp lệ.
2. `ssl_protocols TLSv1.2 TLSv1.3` giới hạn phiên bản TLS; bản build/OpenSSL phải hỗ trợ TLS 1.3.
3. `ssl_session_cache` cho phép session reuse theo cơ chế TLS được hỗ trợ, không cache HTTP responses.
4. `proxy_pass http://...` tạo HTTP request **không có TLS** cho upstream nội bộ.
5. `X-Forwarded-Proto $scheme` cho backend biết rằng request phía ngoài Nginx được nhận qua HTTPS (khi Nginx trực tiếp kết thúc TLS).
6. `proxy_http_version 1.1` điều khiển **HTTP version upstream**, không phải TLS version hoặc HTTP version của client.
7. `return 308` ở cổng HTTP là **redirect cho client**. Nó không mã hóa request HTTP đầu tiên mà client đã gửi.

**Lưu ý hiện thực:** ví dụ giả định backend 3000/4173 thực sự chạy trên cùng host/network namespace. Khi Nginx nằm trong container riêng, `127.0.0.1` chỉ trỏ về container Nginx, không tự truy cập được backend container khác.

Với service được include vào `http`, chỉ thêm các khối `server` ở mức tương ứng; không lồng một khối `http { ... }` mới trong `http`.

## 9. Chính sách TLS: version, cipher, session và chi phí CPU

### Chọn phiên bản TLS

Dùng TLS 1.2 và TLS 1.3 trên những môi trường Nginx/OpenSSL hỗ trợ:

```nginx
ssl_protocols TLSv1.2 TLSv1.3;
```

**Không bật SSLv3, TLS 1.0/1.1 chỉ để một client cũ hoạt động** mà không phân tích yêu cầu bảo mật và ngoại lệ đã được phê duyệt. Từ Nginx 1.27.3, tài liệu chính thức ghi mặc định TLS protocol đã đổi về TLS 1.2/1.3 cho những build hỗ trợ; ở các bản cũ có lịch sử mặc định khác. Vì vậy xem `nginx -V` và tài liệu phiên bản, không học thuộc mặc định bất biến.

### Cipher suites

`ssl_ciphers` cấu hình nhóm cipher theo cách hiểu của OpenSSL cho các giao thức phù hợp, nhưng **TLS 1.3 cipher suites được quản lý khác** với nhiều cú pháp ciphers cũ. Không sao chép danh sách quá cũ có RC4/3DES chỉ vì xuất hiện trong tài liệu lịch sử. Nếu cần cấu hình tùy chỉnh, đánh giá cùng phiên bản OpenSSL, chính sách bảo mật và tập client hỗ trợ.

### Session resumption

```nginx
ssl_session_cache shared:SSL:10m;
ssl_session_timeout 10m;
```

Session resumption có thể giảm overhead handshake. Nó **không bảo đảm mọi lần kết nối lại đều reuse**; phụ thuộc client, TLS 1.2/1.3, ticket/key rotation, timeout và điều kiện Nginx. `ssl_session_tickets`, nếu dùng, cần chính sách khóa ticket phù hợp; bật/tắt theo mục tiêu vận hành, không áp một mẹo cũ cho mọi phiên bản.

### TLS 1.3 0-RTT

Early data/0-RTT có rủi ro **replay**, nhất là các request làm thay đổi trạng thái. Không bật chỉ để đạt TTFB thấp hơn. Nếu hệ thống cho phép early data, phải bảo đảm chính sách chống replay và phân biệt method/idempotency.

**Tóm lại:** Nginx kết thúc TLS phải chịu trách nhiệm chính sách cryptography, tài nguyên CPU, RAM session state, chứng chỉ và handshake lỗi; đây là chức năng hạ tầng, không chỉ một dòng `ssl on`.

## 10. HTTP → HTTPS và HSTS: redirect không thay thế TLS

Một cấu hình thường có hai server:

```nginx
server {
    listen 80;
    server_name app.example.test;
    return 308 https://app.example.test$request_uri;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    # Chỉ minh họa giai đoạn triển khai HSTS ngắn.
    add_header Strict-Transport-Security "max-age=300" always;

    location / {
        proxy_pass http://127.0.0.1:3000;
    }
}
```

**Redirect 308** hướng client truy cập lại qua HTTPS. Một request HTTP ban đầu vẫn không được TLS bảo vệ, nên người dùng gõ HTTP trực tiếp ở môi trường mạng không đáng tin có rủi ro trên chặng đầu. **HSTS** giúp browser ghi nhớ yêu cầu dùng HTTPS cho những lần truy cập sau khi đã nhận header qua kết nối HTTPS hợp lệ.

- `max-age=300` là giai đoạn kiểm thử 5 phút, **không phải policy production mặc định**.
- Chỉ tăng thời gian và thêm `includeSubDomains`/`preload` sau khi kiểm kê mọi subdomain và quy trình khôi phục; các thiết lập đó có thể gây outage rộng nếu một host chưa có HTTPS hợp lệ.
- Header HSTS phải được gửi trong **response HTTPS**, không coi HSTS qua HTTP là tín hiệu có thể tin.
- `add_header ... always` giúp header xuất hiện cả với nhiều trạng thái lỗi; cần kiểm tra quy tắc **kế thừa `add_header`** khi location con khai báo header khác.
- Redirect canonical URL phải giữ query string đúng (`$request_uri`) và tránh xây URL từ header Host không được kiểm soát nếu có thể dẫn tới open redirect.

**Không nhầm port lab với production:** HTTPS thường là port 443. Khi dùng port 8443 thử nghiệm, redirect phải khai báo port đó trong URL đích nếu không có proxy/port mapping ngoài.

## 11. Hướng đi đến backend: HTTP thuần hay HTTPS riêng?

Một cấu hình kết thúc TLS ngoài nhưng chuyển HTTP nội bộ:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:3000;
}
```

**Không mã hóa** dữ liệu trên chặng đó. Nếu backend nằm trên host khác, traffic đi qua switch/VPC/cluster overlay vẫn có thể bị lộ trong một số threat model. Để mã hóa chặng sau, dùng HTTPS upstream **cùng xác thực certificate**.

```nginx
location /api/ {
    proxy_pass https://backend.internal.example:8443;
    proxy_http_version 1.1;

    # Tên dùng cho upstream TLS SNI và xác minh cert.
    proxy_ssl_server_name on;
    proxy_ssl_name backend.internal.example;

    # Bật xác thực chứng chỉ upstream, không mặc định tin.
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/pki/internal-ca.pem;
    proxy_ssl_verify_depth 2;

    proxy_set_header Host backend.internal.example;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

Điều kiện: `backend.internal.example` có DNS, IP/port, server TLS và certificate hợp lệ với CA trong `internal-ca.pem`; Nginx có quyền đọc CA. Trong nhiều ứng dụng, backend cần header `Host` là public host (ví dụ `app.example.test`) thay vì host nội bộ; khi đó cấu hình `Host` phải theo hợp đồng ứng dụng, còn tên để xác minh upstream TLS vẫn cần đúng certificate.

**Cẩn thận:** theo tài liệu Nginx, `proxy_ssl_verify` mặc định là `off`. Viết `proxy_pass https://...` **chưa đủ để bảo đảm Nginx xác thực hostname/certificate upstream**. Hãy bật `proxy_ssl_verify on`, cấu hình CA và SNI phù hợp, không dùng `proxy_ssl_verify off` để che lỗi chứng chỉ.

### Hai hệ TLS tách biệt

| Thuộc tính | Client → Nginx | Nginx → backend HTTPS |
| --- | --- | --- |
| TLS server | Nginx | Backend |
| TLS client | Browser/app client | Nginx |
| Chứng chỉ được trình bày | Cert public của app | Cert backend nội bộ |
| Kiểm tra certificate | Browser/client kiểm tra | Nginx kiểm tra khi bật verify |
| SNI | Tên public phía client | `proxy_ssl_name` của backend |
| Cipher/TLS session | Phiên A | Phiên B, độc lập |
| HTTP headers | Request client đã giải mã | Request Nginx tạo mới |

Vì dữ liệu đi qua bộ nhớ Nginx dưới dạng HTTP đã giải mã, đây là **re-encryption**, không phải mã hóa end-to-end không thể bị Nginx đọc.

## 12. Khi Nginx nằm sau một load balancer đã kết thúc TLS

Kiến trúc phổ biến khác:

```mermaid
flowchart LR
    C["Browser"] -->|"HTTPS"| LB["CDN / LB<br/>TLS termination"]
    LB -->|"HTTP nội bộ"| N["Nginx HTTP"]
    N -->|"HTTP hoặc HTTPS"| B["Backend"]
```

Ở đây, **load balancer mới là TLS endpoint phía client**, còn Nginx nhận HTTP từ LB. Nếu Nginx dùng `$scheme` trên kết nối vào, biến đó có thể bằng `http`, dù browser gốc dùng HTTPS.

Các header thường gặp:

- `X-Forwarded-Proto: https`: scheme của request tại chặng LB đã quan sát.
- `X-Forwarded-For`: chuỗi IP client/proxy đã đi qua.
- `Forwarded: for=...;proto=https`: dạng tiêu chuẩn RFC 7239.

**Không tin những header này chỉ vì tên của chúng.** Client cũng có thể tự gửi `X-Forwarded-Proto: https` trên kết nối HTTP. Chỉ chấp nhận metadata khi **peer trực tiếp là LB/CDN tin cậy**, tầng trước đã xóa/ghi đè giá trị giả, và Nginx không thể bị truy cập theo đường bỏ qua LB.

Nếu LB là nguồn ingress duy nhất và có hợp đồng gửi header sạch, ví dụ:

```nginx
# Chỉ cho ingress là LB đã xác thực; không dùng cho public Nginx trực tiếp.
location /api/ {
    proxy_pass http://127.0.0.1:3000;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
}
```

Ở Nginx trực tiếp nhận HTTPS từ browser, **ưu tiên `$scheme`** khi tạo `X-Forwarded-Proto` vì Nginx tự biết kết nối đến nó. Với Nginx sau TLS-offloading LB, cần một chính sách tin cậy để truyền scheme gốc. Nên kiểm tra cả redirect vòng lặp và cách backend tạo URL/cookie.

### Vì sao redirect có thể lặp vô hạn?

1. Browser gọi `https://app.example.test` tới LB.
2. LB giải mã TLS và gửi HTTP vào Nginx.
3. Backend/Nginx thấy `$scheme=http` rồi trả redirect tới `https://app.example.test`.
4. Browser theo redirect, vẫn đi qua LB → HTTP → Nginx, dẫn tới vòng lặp.

Không nên sửa bằng cách “cứ tin mọi `X-Forwarded-Proto`” trên public listener. Cần đặt rule HTTPS ở **đúng endpoint thật**, truyền scheme đáng tin qua các chặng và chỉ redirect khi request thực đến từ HTTP theo thiết kế.

## 13. Mutual TLS (mTLS): xác minh cả client

TLS server thông thường xác thực **server** cho client. Nếu cần xác thực thêm **client bằng chứng chỉ**, Nginx có thể cấu hình mTLS ở điểm kết thúc TLS.

```nginx
# Ví dụ Nginx HTTP mTLS: chỉ dùng khi đã có CA client nội bộ.
server {
    listen 443 ssl;
    server_name private.example.test;

    ssl_certificate     /etc/nginx/tls/server-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/server-key.pem;

    ssl_client_certificate /etc/nginx/pki/client-ca.pem;
    ssl_verify_client on;
    ssl_verify_depth 2;

    location /api/ {
        proxy_pass http://127.0.0.1:3000;
    }
}
```

Nếu policy mTLS được bật, client cần trình bày certificate chain có thể được Nginx xác minh theo CA và điều kiện đã cấu hình. Nhưng **mTLS không tự xác định quyền gọi từng API**: danh tính từ chứng chỉ cần được ánh xạ vào authentication/authorization theo nghiệp vụ.

Có thể dùng các biến như `$ssl_client_verify`, `$ssl_client_fingerprint` để log hoặc phục vụ chính sách có kiểm soát. **Không tự động forward toàn bộ nội dung certificate/client identity tới backend** nếu backend không cần: đó có thể là dữ liệu cá nhân/nhạy cảm, và backend phải biết chỉ tin header do Nginx tạo.

mTLS ở **Nginx → backend** là một cấu hình khác (proxy client certificate/key và verify server certificate), không phải tự động xuất hiện vì client đã mTLS vào Nginx:

```nginx
# Minh họa mTLS ở chặng upstream HTTPS.
location /internal/ {
    proxy_pass https://backend.internal.example:8443;

    proxy_ssl_server_name on;
    proxy_ssl_name backend.internal.example;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/pki/internal-ca.pem;

    proxy_ssl_certificate     /etc/nginx/pki/nginx-client.pem;
    proxy_ssl_certificate_key /etc/nginx/pki/nginx-client-key.pem;
}
```

Ở chặng này backend xác thực **Nginx với tư cách TLS client**. Nginx có thể cũng đã xác thực browser/client ngoài ở một phiên TLS độc lập. Hai xác thực có mục tiêu và chain tin cậy khác nhau.

## 14. TLS passthrough trong `stream`: giới hạn khả năng nhìn HTTP

Nếu mục tiêu là để backend nắm TLS session end-to-end, Nginx có thể dùng stream proxy để **chuyển tiếp TCP TLS** thay vì kết thúc TLS ở HTTP server.

```nginx
# Cấu hình ở main context, KHÔNG đặt trong http {}.
# Yêu cầu stream và stream_ssl_preread module được build/load.
stream {
    map $ssl_preread_server_name $tls_target {
        api.example.test 127.0.0.1:9443;
        default          127.0.0.1:9444;
    }

    server {
        listen 443;
        ssl_preread on;
        proxy_pass $tls_target;
    }
}
```

Ví dụ chọn backend dựa trên **SNI đọc từ ClientHello** nhưng không giải mã request. Nginx không cần private key cho TLS passthrough, vì TLS handshake được backend hoàn tất.

**Phân biệt kỹ:**

- `ssl_preread on` không phải `listen 443 ssl` của TLS termination.
- SNI trong ClientHello thông thường là dữ liệu để định tuyến ban đầu, **không phải danh tính đã được xác thực của client**; tên có thể bị giả.
- Backend phải có certificate/key và phải hỗ trợ hostname được chuyển tới.
- Nếu client không có SNI hoặc dùng cơ chế che SNI theo công nghệ liên quan, routing theo `$ssl_preread_server_name` cần fallback phù hợp.
- Với `stream` passthrough, Nginx không đọc được HTTP path, method, cookie, body và không thực thi HTTP `location` theo nội dung đã mã hóa.
- `stream` module và `stream_ssl_preread` có thể không được build mặc định. Dùng `nginx -V` để xem khả năng của binary hiện tại.

Trong một kiến trúc có thể có cả listener HTTP TLS termination và listener stream passthrough, **nhưng không thể cùng hai khối độc lập chiếm một địa chỉ IP:port giống nhau** nếu không có cơ chế listener/định tuyến cụ thể. Đừng đặt hai ví dụ trên cùng `0.0.0.0:443` rồi kỳ vọng cả hai tự hoạt động.

## 15. TLS termination tương tác với WebSocket, gRPC, cache và access control

### WebSocket

WebSocket truyền thống có handshake HTTP/1.1 Upgrade:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 443 ssl;
    server_name ws.example.test;

    ssl_certificate     /etc/nginx/tls/ws-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/ws-key.pem;

    location /ws/ {
        proxy_pass http://127.0.0.1:9010;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 1h;
    }
}
```

Client dùng **`wss://`** tới Nginx thì TLS ngoài kết thúc tại Nginx, còn Nginx có thể thiết lập tunnel WebSocket **không TLS** đến backend. `wss://` ở phía client **không tự đảm bảo** TLS từ Nginx đến backend. Header Upgrade và timeout là yêu cầu riêng của WebSocket, không phải nhiệm vụ được giải quyết chỉ bằng `ssl_certificate`.

### gRPC

gRPC truyền thống dựa trên HTTP/2. Nginx có thể nhận gRPC over TLS từ client và proxy tới backend gRPC bằng `grpc_pass`:

```nginx
server {
    listen 443 ssl;
    http2 on; # Dành cho Nginx >= 1.25.1 có http_v2 module.
    server_name grpc.example.test;

    ssl_certificate     /etc/nginx/tls/grpc-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/grpc-key.pem;

    location /acme.EchoService/ {
        grpc_pass grpc://127.0.0.1:50051;
    }
}
```

Nếu backend gRPC phải dùng TLS, cấu hình `grpcs://` và chính sách verify phù hợp của **gRPC module**. Không đổi `proxy_http_version 1.1` thành giá trị tùy ý để “nâng cấp” `proxy_pass` lên gRPC.

### Cache và buffering

Chỉ sau khi giải mã HTTPS Nginx mới có thể đánh giá HTTP method, URI, response header và cache key ở tầng HTTP, nếu sử dụng `proxy_cache`. Không cache nhầm response cá nhân hóa, token hay dữ liệu nhạy cảm. Khi Nginx nhận HTTPS nhưng proxy HTTP nội bộ, cả cache policy và access log vẫn cần xử lý dữ liệu ứng dụng an toàn.

### Rate limit và địa chỉ IP

`limit_req_zone $binary_remote_addr` dựa trên địa chỉ client mà Nginx đang công nhận. Khi TLS kết thúc tại CDN/LB trước Nginx, `$remote_addr` có thể là IP proxy. Nếu cấu hình Real IP sai, nhiều client bị gom chung key hoặc có thể giả IP qua header. **TLS termination và xác định IP client là hai bài toán độc lập** cần thiết kế cùng nhau.

## 16. Logging và quan sát một TLS endpoint

Một log format cho Nginx HTTP HTTPS có thể khai báo ở `http`:

```nginx
log_format tls_diag
    '$remote_addr "$request" status=$status '
    'tls_version="$ssl_protocol" cipher="$ssl_cipher" '
    'sni="$ssl_server_name" alpn="$ssl_alpn_protocol" '
    'http_proto="$server_protocol" '
    'host="$host" upstream="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'request_time=$request_time upstream_time="$upstream_response_time"';
```

Sau đó trong `server`:

```nginx
access_log /var/log/nginx/tls-access.log tls_diag;
error_log  /var/log/nginx/tls-error.log warn;
```

| Biến | Mô tả | Tránh hiểu nhầm |
| --- | --- | --- |
| `$ssl_protocol` | TLS version của kết nối client → Nginx | Không nói backend HTTPS đang dùng TLS mấy |
| `$ssl_cipher` | Cipher suite của kết nối đã thiết lập | Không nói backend cipher |
| `$ssl_server_name` | Giá trị SNI mà client gửi | Không phải bằng chứng client sở hữu hostname |
| `$ssl_alpn_protocol` | Giao thức được thương lượng qua ALPN, nếu có | Không xác nhận HTTP version upstream |
| `$server_protocol` | Giao thức HTTP ở request phía Nginx nhận | Không phải giao thức của `proxy_pass` |
| `$upstream_addr` | Backend peer Nginx đã liên hệ | Không tự xác nhận TLS upstream an toàn |
| `$upstream_status` | HTTP status của upstream nếu có | Có thể trống khi fail trước HTTP |
| `$upstream_response_time` | Thời gian upstream | Không cho biết thời gian TLS handshake ngoài nếu request chưa hoàn tất |

**Lưu ý:** access log thông thường thường được ghi **sau khi có HTTP request**. Nếu TLS handshake thất bại trước khi client gửi HTTP, có thể không có dòng access log tương ứng. Khi đó cần xem **error log**, số liệu listener hoặc công cụ quan sát TLS có quyền phù hợp.

Không log private key, toàn bộ Authorization header, client certificate hay session ticket secrets. Các biến TLS phục vụ debug vẫn có thể cung cấp thông tin hạ tầng, vì vậy cần quản lý retention và quyền đọc.

## 17. Thực hành lab: tự tạo chứng chỉ, chạy HTTPS tại Nginx

Bài lab dùng Linux, OpenSSL, Nginx và Node.js. **Chỉ minh họa trong môi trường người học được phép thay đổi**. Đừng đặt chứng chỉ tự ký thử nghiệm hoặc endpoint echo chứa thông tin nội bộ trên public Internet.

### Chuẩn bị

Giả sử:

- Nginx có quyền đọc cấu hình và key.
- Port `127.0.0.1:8443` dành cho HTTPS lab và `127.0.0.1:8080` dành cho redirect.
- Backend Node.js lắng nghe `127.0.0.1:3000` trên cùng host/network namespace.
- Binary Nginx có `ngx_http_ssl_module` và OpenSSL hỗ trợ TLS 1.2/1.3.

**Bước 1 — tạo cert/key tự ký cho đúng SAN**

```bash
sudo install -d -m 755 /etc/nginx/tls-lab

sudo openssl req -x509 -newkey rsa:3072 -sha256 -nodes \
  -keyout /etc/nginx/tls-lab/server.key \
  -out /etc/nginx/tls-lab/server.crt \
  -days 2 \
  -subj "/CN=app.example.test" \
  -addext "subjectAltName=DNS:app.example.test"

sudo chmod 600 /etc/nginx/tls-lab/server.key
sudo chmod 644 /etc/nginx/tls-lab/server.crt
```

Trong ví dụ, private key chỉ cho owner đọc; thư mục cho phép truy cập tới chứng chỉ công khai. Nginx master hoặc user chạy Nginx cần quyền đọc key phù hợp. Với môi trường có sandbox/systemd `PrivateTmp`/SELinux/AppArmor, đường dẫn file cần được thiết kế theo policy tương ứng. Chứng chỉ chỉ có hạn **2 ngày** để dùng trong lab và **chưa được CA công khai tin**.

**Bước 2 — dựng backend echo**

Tạo file `https-echo.js` trong thư mục lab riêng của người học:

```javascript
const http = require("node:http");

http.createServer((req, res) => {
  res.writeHead(200, { "Content-Type": "application/json; charset=utf-8" });
  res.end(JSON.stringify({
    method: req.method,
    path: req.url,
    host: req.headers.host ?? null,
    forwardedProto: req.headers["x-forwarded-proto"] ?? null,
    forwardedFor: req.headers["x-forwarded-for"] ?? null,
    peer: req.socket.remoteAddress
  }, null, 2) + "\n");
}).listen(3000, "127.0.0.1", () => {
  console.log("Lab backend at http://127.0.0.1:3000");
});
```

Chạy ở terminal khác:

```bash
node https-echo.js
```

Dữ liệu `peer` ở backend thường là Nginx, không phải IP client gốc: backend thấy **chặng TCP mới do Nginx tạo**.

**Bước 3 — cấu hình Nginx ở cổng không đặc quyền**

```nginx
server {
    listen 127.0.0.1:8080;
    server_name app.example.test;

    return 308 https://app.example.test:8443$request_uri;
}

server {
    listen 127.0.0.1:8443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls-lab/server.crt;
    ssl_certificate_key /etc/nginx/tls-lab/server.key;

    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_session_cache shared:LAB_TLS:2m;
    ssl_session_timeout 10m;

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```

Đoạn code gồm các server block **ở ngữ cảnh `http`**. Nếu file site đã nằm dưới `conf.d` được include trong `http` thì không tạo thêm `http { ... }` bên ngoài. Kiểm tra trước khi reload:

```bash
sudo nginx -t
sudo nginx -T
```

Chỉ sau khi `nginx -t` đạt, áp dụng theo cơ chế quản lý Nginx của máy:

```bash
sudo systemctl reload nginx
```

Nếu reload báo lỗi do file key, port trùng, module không hỗ trợ TLSv1.3 hoặc context sai, xử lý nguyên nhân trước, không bỏ qua kiểm tra.

**Bước 4 — thử redirect HTTP sang HTTPS**

```bash
curl -i \
  -H 'Host: app.example.test' \
  'http://127.0.0.1:8080/api/orders?sort=desc'
```

Dự kiến response HTTP `308` có header:

```http
Location: https://app.example.test:8443/api/orders?sort=desc
```

Đây là redirect, **không** phải TLS handshake trên cổng 8080. Nếu client không theo redirect, Nginx không tự tạo thêm request HTTPS hộ client.

**Bước 5 — gọi HTTPS và xác minh cert không dùng `-k`**

Dùng `--resolve` để ánh xạ hostname lab về loopback mà vẫn giữ SNI/Host đúng:

```bash
curl -i \
  --cacert /etc/nginx/tls-lab/server.crt \
  --resolve app.example.test:8443:127.0.0.1 \
  'https://app.example.test:8443/api/orders?sort=desc'
```

Khi chứng chỉ tự ký trùng hostname và được dùng làm trust anchor riêng cho phép thử, `curl` có thể xác minh TLS. Nếu client `curl` của máy không hỗ trợ chính sách trust đó hoặc đường dẫn cert không đọc được, cần sửa cấu hình CA/trust/permission phù hợp thay vì thêm `-k`.

Backend echo thường nhận JSON chứa:

```json
{
  "method": "GET",
  "path": "/api/orders?sort=desc",
  "host": "app.example.test",
  "forwardedProto": "https",
  "forwardedFor": "127.0.0.1",
  "peer": "127.0.0.1"
}
```

Điểm cần xác nhận là **`forwardedProto=https` trong khi backend thực sự đang nghe HTTP**. Như vậy Nginx đã kết thúc TLS phía ngoài rồi proxy HTTP mới vào trong. Hai lần xuất hiện `127.0.0.1` chỉ do lab chạy loopback; trên hệ nhiều host, peer Nginx và IP client có thể khác nhau.

**Bước 6 — xem TLS handshake và chứng chỉ**

```bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername app.example.test \
  -alpn h2,http/1.1 \
  -showcerts
```

Quan sát cert chain, TLS protocol, cipher và ALPN đã chọn (nếu có). Ví dụ lab **không bật HTTP/2**, vì vậy có thể chỉ chọn `http/1.1` hoặc không chọn ALPN tùy build/config. Tham số `-alpn h2,http/1.1` là **đề xuất của client**, không phải bằng chứng server đã bật HTTP/2.

Lệnh kiểm tra thông tin cert:

```bash
openssl x509 -in /etc/nginx/tls-lab/server.crt \
  -noout -subject -issuer -dates -ext subjectAltName
```

Lệnh `openssl s_client` chỉ in kết quả handshake; phải kiểm tra thêm trạng thái xác minh cert/hostname nếu muốn chứng minh trust. Dùng `curl --cacert` với hostname phù hợp là một phép thử dễ diễn giải cho lab.

## 18. Kiểm tra TLS theo từng lỗi và đúng ranh giới

| Triệu chứng | Khả năng nguyên nhân | Cách xác minh |
| --- | --- | --- |
| `nginx -t` báo không đọc được key | Quyền file hoặc đường dẫn `ssl_certificate_key` sai | Kiểm tra owner/mode, secret mount, error log |
| TLS báo hostname mismatch | Cert SAN không có hostname client yêu cầu | Xem `openssl x509 -ext subjectAltName`, `curl` hostname và SNI |
| Client báo chain không đáng tin | Thiếu intermediate CA hoặc cert tự ký chưa được tin | Kiểm tra fullchain, trust store và `--cacert` lab |
| `wrong version number` / `HTTP request was sent to HTTPS port` | Gửi HTTP plaintext vào socket TLS hoặc ngược lại | So sánh URL scheme, port, `listen ... ssl` |
| SNI không khớp, trả cert domain khác | Default server được dùng, client không gửi/đổi SNI | `openssl s_client -servername ...`, `server_name` |
| HTTP/2 không được thương lượng | Module chưa build, `http2 on;` chưa bật, ALPN khác | `nginx -V`, `curl -v --http2`, `$ssl_alpn_protocol` |
| Client HTTPS thành công nhưng backend chỉ thấy HTTP | Đây có thể là termination đúng thiết kế | Xem `proxy_pass http://...` và backend echo |
| HTTPS tới backend bị lỗi verify | CA/SNI/hostname/chain upstream sai | `proxy_ssl_verify`, `proxy_ssl_name`, error log |
| `502 Bad Gateway` | Backend không chạy, sai port/protocol, upstream TLS lỗi | `$upstream_addr`, error log, gọi backend từ Nginx host |
| Redirect HTTPS lặp sau CDN | LB đã terminate TLS nhưng tầng sau nghĩ request gốc là HTTP | Kiểm tra scheme tin cậy, redirect ở từng hop |
| `curl -k` thành công nhưng `curl` thường thất bại | Xác minh chứng chỉ bị bỏ qua | Sửa cert/hostname/CA, không để `-k` trong automation |
| HSTS gây lỗi khó rollback | `max-age`/`includeSubDomains`/preload quá rộng | Kiểm kê host/subdomain, thiết kế rollout |
| Không có access log cho client lỗi TLS | Handshake fail trước HTTP request | Kiểm tra error log và số liệu kết nối |
| TLS passthrough không chạy `location /api/` | Stream không giải mã HTTP | Chọn termination/re-encryption nếu cần HTTP routing |
| Client mTLS fail handshake | Client không có cert hoặc CA/client policy sai | Xem `ssl_verify_client`, cert chain và error log |

### Phương pháp chẩn đoán theo từng chặng

1. **DNS, IP và port:** client thật đang kết nối tới đâu?
2. **TCP/QUIC:** đúng giao thức truyền tải? Nginx có listener phù hợp?
3. **TLS:** cert, SNI, chain, hostname, version và ALPN đạt không?
4. **HTTP:** method, Host, URI, `location`, redirect và headers?
5. **Proxy:** `proxy_pass` trỏ HTTP hay HTTPS, port và URL path đúng chưa?
6. **Backend TLS (nếu có):** Nginx đã verify cert upstream đúng chưa?
7. **Response:** status lỗi xuất phát từ Nginx hay backend? Có bảo vệ cache/access đúng không?

Đừng tăng `proxy_read_timeout` để sửa lỗi certificate mismatch. Đừng tắt `proxy_ssl_verify` để sửa lỗi backend không mở port. Cần chữa đúng lớp gây lỗi.

## 19. Vận hành TLS endpoint: đo hiệu năng và quản lý vòng đời

### Chi phí handshake và session reuse

TLS handshake dùng CPU và tạo round-trip trước khi client gửi HTTP. Session resumption, keepalive và HTTP/2 có thể giảm overhead kết nối trong các điều kiện phù hợp. Nhưng TLS session cache **không** bảo đảm giảm latency nếu nút thắt là backend database, file I/O hoặc network chậm.

Các chỉ số cần theo dõi:

- Tỉ lệ handshake thành công/thất bại, phiên bản TLS và cipher đã thương lượng.
- Lượng kết nối mới/giữ sống, request/connection, resumption nếu có thể quan sát.
- CPU/RAM worker, latency P95/P99, error rates.
- Số lần reload, lỗi key/cert, thời gian hết hạn cert.
- Backend response time, số kết nối upstream và lỗi TLS nếu re-encryption.

### Quay vòng chứng chỉ

Chứng chỉ public thường cần được cấp/gia hạn tự động theo quy trình ACME/CA phù hợp. Một lần thay cert nên:

1. Đặt **đúng cert/key và intermediate chain** tại nơi Nginx có thể đọc.
2. Kiểm tra SAN, ngày hết hạn, chủ thể/issuer và match của cert/key.
3. Kiểm tra Nginx config bằng `nginx -t`.
4. Reload Nginx theo cách an toàn, quan sát lỗi.
5. Gọi HTTPS bằng client **có verify cert** và xác minh cert mới đã được phục vụ cho từng hostname.
6. Theo dõi expiry trong monitoring, không đợi người dùng báo lỗi.

Nginx có thể giữ connection cũ trong worker đang drain sau graceful reload; cần hiểu lifecycle thay cert và tính nhất quán khi có nhiều instance phía trước.

### HSTS và client compatibility

Không bắt đầu production với `preload` hoặc `includeSubDomains` khi chưa có danh mục domain/subdomain đầy đủ. Khi nâng TLS policy, kiểm tra client legacy thật trước khi tắt protocol/cipher; loại bỏ giao thức yếu theo policy bảo mật và kế hoạch thông báo/di trú đã phê duyệt.

### Giới hạn của TLS endpoint

TLS chỉ mã hóa **các kết nối mà nó bảo vệ**. Nó không mã hóa file tạm, cache, memory dump, backup, audit log hoặc request nội bộ HTTP. Tại vị trí termination, Nginx có quyền nhìn thấy HTTP data nên phải quản lý quyền truy cập, access log, lưu trữ và secret handling theo mức nhạy cảm của ứng dụng.

## 20. Bài tập tự kiểm tra

**Bài 1.** Client kết nối Nginx bằng `https://`, Nginx có `proxy_pass http://127.0.0.1:3000;`. Backend có nhận HTTPS không?

*Đáp án gợi ý:* Không. Nginx đã kết thúc TLS và tạo HTTP upstream mới không mã hóa. Backend chỉ thấy kết nối HTTP từ Nginx.

**Bài 2.** Nếu client dùng HTTP/2 qua TLS và backend dùng HTTP/1.1, có vi phạm HTTPS không?

*Đáp án gợi ý:* Không. Client → Nginx và Nginx → backend là hai chặng HTTP riêng; Nginx có thể chuyển giữa các version được module hỗ trợ.

**Bài 3.** Vì sao cần `ssl_certificate_key`, và có được gửi private key cho client không?

*Đáp án gợi ý:* Key được TLS server dùng cho vai trò chứng minh danh tính/handshake theo bộ thuật toán. Client nhận chứng chỉ công khai chứ không nhận private key.

**Bài 4.** Hai virtual host HTTPS dùng chung IP:443 và khác certificate. Client dùng gì giúp Nginx chọn chứng chỉ đúng trước HTTP Host?

*Đáp án gợi ý:* TLS **SNI** trong ClientHello, nếu client hỗ trợ và gửi hostname.

**Bài 5.** Nginx có `listen 443 ssl;` nhưng chưa bật `http2 on;` ở bản 1.25.1+. Có chắc client dùng HTTP/2 không?

*Đáp án gợi ý:* Không. HTTPS không tự bật HTTP/2; cần module, ALPN và cấu hình thích hợp.

**Bài 6.** Từ browser nhìn thấy khóa HTTPS, vậy chặng Nginx → backend an toàn chưa?

*Đáp án gợi ý:* Chưa thể kết luận. Kiểm tra `proxy_pass http://` hay `https://`, việc verify TLS upstream và network threat model.

**Bài 7.** `proxy_pass https://backend.internal.example;` đã đủ xác minh cert upstream chưa?

*Đáp án gợi ý:* Chưa. Theo mặc định module proxy, `proxy_ssl_verify` là `off`; cần bật verify, CA, SNI/name phù hợp.

**Bài 8.** Nginx dùng `stream { ssl_preread on; }` để route theo SNI. Nó có dùng `location /api/` để route URI không?

*Đáp án gợi ý:* Không. Nó không kết thúc TLS để đọc HTTP path; chỉ nhìn metadata ClientHello mà module hỗ trợ.

**Bài 9.** Client đi HTTPS tới LB, LB nối HTTP tới Nginx. Nếu Nginx đặt `X-Forwarded-Proto $scheme`, backend nhận gì?

*Đáp án gợi ý:* Thường là `http`, vì đó là scheme của chặng tới Nginx. Muốn truyền HTTPS gốc cần metadata từ LB tin cậy.

**Bài 10.** Vì sao không để Nginx public tin `$http_x_forwarded_proto` từ mọi request?

*Đáp án gợi ý:* Client có thể tự gửi XFP giả, dẫn tới redirect/cookie/authorization dựa trên scheme sai. Cần ingress/trust boundary có kiểm soát.

**Bài 11.** Vì sao `return 308 https://...` không mã hóa request HTTP đầu tiên?

*Đáp án gợi ý:* Redirect chỉ là HTTP response yêu cầu client tạo request tiếp theo. TLS bắt đầu khi client thực sự kết nối tới HTTPS endpoint.

**Bài 12.** Khi Nginx làm mTLS server, `ssl_verify_client on;` có đảm bảo client được phép đọc mọi API?

*Đáp án gợi ý:* Không. Chứng chỉ xác thực client, còn authorization theo nghiệp vụ vẫn phải thực thi.

**Bài 13.** `curl -k` gọi Nginx thành công nhưng `curl --cacert` thất bại. Nên xử lý thế nào?

*Đáp án gợi ý:* Kiểm tra SAN/hostname, trust anchor, chain, expiry và CA. Không dùng `-k` như phương án vận hành.

**Bài 14.** Browser báo lỗi TLS nhưng Nginx không có dòng access log. Vì sao?

*Đáp án gợi ý:* TLS handshake có thể thất bại **trước khi HTTP request tồn tại**. Xem error log và handshake bằng `openssl s_client`.

## 21. Checklist triển khai và tổng kết

Trước khi đưa Nginx TLS endpoint vào môi trường sử dụng thực:

- [ ] Xác định đúng **điểm kết thúc TLS** trên sơ đồ client/CDN/LB/Nginx/backend.
- [ ] Chọn kiến trúc termination → HTTP, termination → HTTPS hay passthrough theo ranh giới tin cậy.
- [ ] Đảm bảo hostname công khai, `server_name`, SNI và SAN của certificate phù hợp.
- [ ] Bảo vệ private key; cung cấp leaf + intermediate certificate chain đầy đủ.
- [ ] Chỉ bật TLS protocols/cipher suites phù hợp policy và khả năng build thực tế.
- [ ] Kiểm tra HTTP/2 ALPN và cú pháp `http2 on;` đúng version/module khi cần.
- [ ] Kiểm tra cổng HTTP redirect HTTPS, URI/query và chính sách HSTS được rollout an toàn.
- [ ] Nếu TLS offload ở LB trước Nginx, chỉ tin `X-Forwarded-Proto` từ proxy đã được kiểm soát.
- [ ] Nếu HTTPS đến backend, bật và kiểm tra `proxy_ssl_verify`, CA, SNI/name; không coi HTTPS tự kiểm chứng.
- [ ] Nếu dùng mTLS, xác định CA client, client identity và authorization ở lớp ứng dụng.
- [ ] Nếu dùng `stream` passthrough, không mong Nginx đọc/route HTTP URI.
- [ ] Với WebSocket/gRPC, kiểm tra protocol/module upstream riêng.
- [ ] Không log secret/certificate private key; quản lý retention của log và cache/temp data.
- [ ] Dùng `nginx -t` trước reload; kiểm tra cert bằng client có verify và thử lỗi không có SNI.
- [ ] Theo dõi cert expiry, handshake failures, error rate, session resumption, CPU và backend latency.
- [ ] Test tình huống backend lỗi, chứng chỉ hết hạn, CDN/LB đổi scheme và kế hoạch rollback.

**Tổng kết:** Khi Nginx là TLS termination point, Nginx sở hữu **TLS handshake phía client**, chứng chỉ/private key, chính sách mã hóa, lựa chọn SNI/ALPN và khả năng giải mã HTTP để áp dụng virtual host, `location`, reverse proxy và bảo vệ ứng dụng. Chặng Nginx → backend được thiết lập riêng và **không tự trở thành HTTPS**; nếu cần mã hóa thêm phải tạo TLS upstream và xác thực chứng chỉ. Ngược lại, nếu muốn backend giữ TLS end-to-end, kiến trúc passthrough không cho Nginx quan sát HTTP để route theo URI. Hiểu **ranh giới mà TLS thực sự bảo vệ** là nền tảng trước mọi tối ưu HTTPS nâng cao.

### Tài liệu tham khảo chính thức

- [NGINX — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html): certificate/key, chain, SNI và TLS termination.
- [NGINX — ngx_http_ssl_module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): `ssl_certificate`, `ssl_protocols`, session cache, mTLS và biến TLS.
- [NGINX — ngx_http_v2_module](https://nginx.org/en/docs/http/ngx_http_v2_module.html): HTTP/2, ALPN và `http2 on`.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): HTTPS upstream, `proxy_ssl_verify`, `proxy_ssl_name` và SNI.
- [NGINX — ngx_http_headers_module](https://nginx.org/en/docs/http/ngx_http_headers_module.html): `add_header` và header HSTS.
- [NGINX — ngx_stream_ssl_preread_module](https://nginx.org/en/docs/stream/ngx_stream_ssl_preread_module.html): phân tích SNI/ALPN ClientHello mà không kết thúc TLS.
- [NGINX — ngx_http_grpc_module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html): proxy gRPC bằng `grpc_pass`/`grpcs`.
- [NGINX — WebSocket proxying](https://nginx.org/en/docs/http/websocket.html): HTTP Upgrade và tunnel.

