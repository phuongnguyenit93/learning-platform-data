# Định tuyến theo SNI với ssl_preread và các giới hạn quan sát

Trong module **NETWORK_PROXY_NGINX**, Nginx có thể đứng trước nhiều dịch vụ TLS dùng chung một địa chỉ IP và cổng TCP, rồi chuyển tiếp mỗi kết nối tới backend tương ứng. Khi Nginx không cần giải mã TLS mà chỉ cần chọn backend theo tên máy chủ mà client gửi trong TLS handshake, module **stream SSL preread** cung cấp cơ chế này.

**SNI (Server Name Indication)** là phần mở rộng TLS cho phép client gửi tên hostname dự định kết nối ngay trong thông điệp ClientHello. Directive `ssl_preread on;` của Nginx stream module yêu cầu Nginx đọc ClientHello để trích xuất một số thông tin như:

- `$ssl_preread_server_name`: hostname client gửi trong SNI.
- `$ssl_preread_alpn_protocols`: danh sách giao thức ứng dụng client quảng bá qua ALPN, ví dụ `h2` và `http/1.1`.
- `$ssl_preread_protocol`: phiên bản TLS cao nhất mà ClientHello cho biết client hỗ trợ.

Nginx có thể dùng các biến này trong `map` để chọn một TCP upstream, rồi chuyển tiếp kết nối TLS nguyên vẹn bằng `proxy_pass` trong context `stream`. Backend phía sau mới thực hiện TLS handshake, gửi certificate và xử lý giao thức ứng dụng.

Đây là **TLS passthrough theo SNI**. Nginx quan sát metadata có trong ClientHello, nhưng không giải mã HTTP, không đọc URI, cookie, header, gRPC method hoặc payload. SNI là tín hiệu định tuyến do client gửi, không phải bằng chứng xác thực danh tính hay quyền truy cập.

Bài học tập trung vào việc định tuyến theo SNI với `ssl_preread`, đồng thời làm rõ những giới hạn quan sát quan trọng khi Nginx làm TCP/UDP proxy. Nội dung liên hệ tới virtual host, upstream, cân bằng tải, TLS/HTTPS, timeout, logging, bảo mật và chẩn đoán lỗi backend.

Sau bài này, bạn có thể:

- Mô tả vị trí SNI và ALPN trong TLS ClientHello.
- Phân biệt TLS passthrough, TLS termination và TLS re-encryption.
- Cấu hình stream `map` để chọn upstream theo SNI.
- Xử lý hostname không có SNI, SNI không khớp và default route theo hướng fail-closed.
- Dùng `$ssl_preread_server_name`, `$ssl_preread_alpn_protocols` và `$ssl_preread_protocol` đúng ý nghĩa.
- Giới hạn việc quan sát: hiểu vì sao stream preread không đọc được HTTP URI, header, cookie, status hay gRPC method.
- Nhận biết ảnh hưởng của ECH, QUIC/HTTP/3, STARTTLS và client không gửi SNI.
- Cấu hình preread timeout/buffer, stream timeout, logging và upstream load balancing.
- Kiểm thử bằng OpenSSL và curl trên một lab Nginx có nhiều backend TLS.
- Phân tích rủi ro khi tin SNI như một cơ chế authorization hoặc dùng dynamic upstream không kiểm soát.

## 1. SNI xuất hiện ở đâu trong TLS?

Khi một client bắt đầu kết nối TLS, nó gửi thông điệp **ClientHello**. Thông điệp này chứa những tham số cần thiết để hai bên thương lượng TLS, có thể bao gồm cipher suites, extension, supported versions, ALPN và SNI.

Một ClientHello đơn giản có thể mang các thông tin như:

```text
ClientHello
  supported_versions: TLS 1.3, TLS 1.2
  server_name: app.example.test
  ALPN protocols: h2, http/1.1
  cipher_suites: ...
```

SNI cho server biết client muốn truy cập hostname nào, đặc biệt hữu ích khi nhiều tên miền cùng chia sẻ một IP và cổng 443. Nếu không có SNI, server có thể phải dùng certificate mặc định hoặc một cấu hình mặc định khác.

### 1.1. SNI không phải HTTP Host

SNI được gửi trong TLS ClientHello, trước khi TLS handshake hoàn tất và trước khi HTTP request được gửi. HTTP Host hoặc HTTP/2 pseudo-header `:authority` xuất hiện ở tầng HTTP sau khi TLS được thiết lập.

| Thành phần | Thời điểm | Ví dụ | Mục đích |
|---|---|---|---|
| DNS | Trước kết nối hoặc trong quá trình phân giải | `app.example.test → 203.0.113.10` | Tìm địa chỉ IP |
| SNI | TLS ClientHello | `app.example.test` | Cho TLS endpoint biết hostname dự định kết nối |
| ALPN offer | TLS ClientHello | `h2,http/1.1` | Quảng bá protocol ứng dụng client hỗ trợ |
| Certificate SAN | TLS handshake | `DNS:app.example.test` | Cho client xác minh danh tính hostname |
| HTTP Host / :authority | Sau TLS handshake | `app.example.test` | Định tuyến HTTP request |
| URI path | Trong HTTP request | `/api/orders` | Chọn tài nguyên/route ở tầng HTTP |

Nginx stream với `ssl_preread` chỉ quan sát được các thông tin có thể trích xuất từ ClientHello. Nó không đợi HTTP request để đọc Host hoặc URI.

### 1.2. SNI không có port, path hoặc query

SNI mang hostname, ví dụ `api.example.test`. Nó không mang:

- TCP port.
- URI path như `/v1/orders`.
- Query string như `?page=2`.
- Cookie hoặc Authorization header.
- User identity hoặc tenant authorization.

Vì vậy, một stream proxy có thể route `api.example.test` tới một backend, nhưng không thể route `api.example.test/admin` và `api.example.test/public` tới hai backend khác nhau bằng `ssl_preread`.

### 1.3. SNI là thông tin do client khai báo

Client có thể gửi SNI bất kỳ mà nó muốn. Nginx có thể dùng SNI làm khóa tra cứu trong một bảng định tuyến được quản lý, nhưng không nên coi tên này là bằng chứng người dùng được quyền truy cập dịch vụ.

Một client có thể kết nối IP của hệ thống rồi gửi SNI `admin.example.test` dù người dùng không có quyền quản trị. Backend vẫn cần xác thực và authorization theo danh tính thực; certificate server cũng cần được client xác minh.

## 2. TLS passthrough với stream ssl_preread

Trong mô hình passthrough, Nginx không kết thúc TLS. Nó đọc ClientHello để chọn backend, sau đó chuyển tiếp luồng TCP chứa TLS handshake tới backend.

```mermaid
sequenceDiagram
    participant C as TLS Client
    participant N as Nginx stream
    participant A as Backend A
    C->>N: TCP connect
    C->>N: TLS ClientHello (SNI=app.example.test)
    Note over N: ssl_preread đọc SNI/ALPN/version
    N->>A: Mở TCP tới upstream A
    N->>A: Chuyển tiếp ClientHello nguyên vẹn
    A-->>C: ServerHello + Certificate + TLS handshake
    Note over A,C: TLS được kết thúc giữa client và backend
    C->>A: Application data được mã hóa
    Note over N: Nginx chỉ chuyển tiếp byte, không giải mã HTTP
```

Nginx có thể nhìn thấy ClientHello, nhưng sau khi chọn backend, dữ liệu TLS được chuyển tiếp như một luồng TCP. Certificate của backend được gửi trực tiếp tới client qua Nginx.

### 2.1. Nginx không cần certificate cho listener passthrough

Cấu hình stream passthrough thường có dạng:

```nginx
stream {
    server {
        listen 443;
        ssl_preread on;
        proxy_pass app_tls_backend;
    }
}
```

Ở đây:

- `listen 443;` tạo TCP listener.
- Không có tham số `ssl` trong `listen` vì stream không kết thúc TLS tại listener.
- `ssl_preread on;` bật đọc ClientHello.
- `proxy_pass` chọn TCP upstream.
- Không khai báo `ssl_certificate` hoặc `ssl_certificate_key` cho listener passthrough.

Backend phải hỗ trợ TLS và gửi certificate phù hợp hostname client yêu cầu. Nếu backend chỉ nói plaintext HTTP, việc chuyển tiếp TLS bytes tới nó sẽ không tạo ra HTTPS hợp lệ.

### 2.2. Client xác minh certificate của backend

Do backend kết thúc TLS, client nhận certificate từ backend. Client cần kiểm tra:

- SAN có bao phủ hostname URL không.
- Certificate còn hiệu lực không.
- Chain có dẫn tới CA được tin không.
- Backend chứng minh sở hữu private key tương ứng.
- Protocol và thuật toán đáp ứng chính sách TLS của client.

Nginx stream passthrough không kiểm tra thay client. Nếu certificate backend sai hoặc hết hạn, client vẫn thấy lỗi TLS như khi kết nối trực tiếp tới backend.

### 2.3. Một địa chỉ IP, nhiều backend TLS

Ví dụ ba hostname:

```text
app.example.test  → backend app TLS
api.example.test  → backend API TLS
db.example.test   → backend service TLS
```

Cả ba tên có thể phân giải tới cùng một IP Nginx. Nginx đọc SNI và chọn backend tương ứng. Mỗi backend có certificate chứa SAN phù hợp hostname được phục vụ.

Lưu ý: nếu tất cả tên miền cần được Nginx giải mã HTTP để route theo URI, cache hoặc thêm header, passthrough không đáp ứng yêu cầu đó. Khi ấy cần TLS termination tại Nginx hoặc một HTTP gateway phía sau.

## 3. Kiểm tra module ssl_preread

Module `ngx_stream_ssl_preread_module` cung cấp directive `ssl_preread` và các biến preread. Module này không được build mặc định trong mọi binary Nginx; cần kiểm tra đúng package và binary đang chạy.

### 3.1. Kiểm tra phiên bản và build options

```bash
nginx -v 2>&1
nginx -V 2>&1
```

Tìm build option:

```text
--with-stream_ssl_preread_module
```

Đồng thời kiểm tra stream module:

```text
--with-stream
```

Một số package phân phối module theo dạng dynamic; output build và vị trí file module phụ thuộc bản phân phối. Không giả định module có sẵn chỉ vì lệnh `nginx -V` có một số tùy chọn stream.

### 3.2. Nạp dynamic module đúng context

Nếu package cung cấp stream module dạng dynamic, có thể cần nạp ở main context:

```nginx
load_module modules/ngx_stream_module.so;

events {
    worker_connections 2048;
}

stream {
    # stream configuration
}
```

Đường dẫn `modules/ngx_stream_module.so` chỉ là ví dụ. Dùng đường dẫn thực tế từ package/module path. Không đặt `load_module` bên trong `http` hoặc `stream`.

Module SSL preread có thể được build cùng stream module theo cách package cung cấp; kiểm tra tài liệu của bản binary đang dùng. Không tự tạo hoặc đoán tên file dynamic module.

### 3.3. Kiểm tra directive sau khi nạp module

Một cấu hình thử nghiệm có thể giúp xác minh:

```nginx
stream {
    server {
        listen 127.0.0.1:18443;
        ssl_preread on;
        proxy_pass 127.0.0.1:19443;
    }
}
```

Sau đó chạy:

```bash
nginx -t
```

Nếu nhận `unknown directive "ssl_preread"`, module chưa được build/nạp hoặc đang dùng binary khác. Nếu nhận `"stream" directive is not allowed here`, kiểm tra vị trí context: `stream` phải là block cấp cao trong main context, ngang hàng với `http` và `events`.

## 4. Các biến do ssl_preread cung cấp

Module preread cung cấp ba biến quan trọng:

| Biến | Nội dung | Giới hạn diễn giải |
|---|---|---|
| `$ssl_preread_server_name` | SNI hostname trong ClientHello | Có thể rỗng nếu client không gửi SNI hoặc thông tin không thể đọc |
| `$ssl_preread_alpn_protocols` | Danh sách protocol client quảng bá qua ALPN | Là danh sách client offer, không phải protocol cuối cùng đã thương lượng |
| `$ssl_preread_protocol` | Phiên bản TLS cao nhất mà client hỗ trợ theo ClientHello | Không phải kết quả TLS version đã thương lượng với backend |

### 4.1. $ssl_preread_server_name

Nếu client gửi:

```text
server_name = api.example.test
```

thì biến `$ssl_preread_server_name` có giá trị tương ứng. Nginx có thể dùng biến này trong `map` để tra cứu upstream.

Nếu client không gửi SNI, biến có thể rỗng. Điều này có thể xảy ra với client cũ, kết nối trực tiếp bằng IP literal, hoặc client/protocol không gửi extension SNI.

### 4.2. $ssl_preread_alpn_protocols

Client có thể quảng bá:

```text
h2,http/1.1
```

Biến `$ssl_preread_alpn_protocols` phản ánh các protocol mà client đề xuất. Nginx chưa biết backend sẽ chọn protocol nào, vì TLS handshake chưa kết thúc tại Nginx.

Nếu dùng ALPN để định tuyến, cần nhớ đây là lựa chọn dựa trên **offer**. Backend vẫn có thể chọn một protocol khác trong danh sách hoặc không chọn ALPN nào.

### 4.3. $ssl_preread_protocol

Biến này cho biết phiên bản SSL/TLS cao nhất client hỗ trợ theo ClientHello, ví dụ `TLSv1.3` hoặc `TLSv1.2`. Đây là thông tin do client quảng bá, không phải bằng chứng handshake đã thành công hoặc server đã thương lượng đúng phiên bản đó.

Không dùng biến này để khẳng định backend đã chấp nhận TLS 1.3. Muốn xác nhận phiên bản thực tế, cần quan sát ở TLS endpoint kết thúc handshake hoặc từ client sau khi handshake thành công.

### 4.4. Giá trị rỗng và dữ liệu không có

Nếu biến rỗng, không nên tự suy diễn thành hostname mặc định hay protocol cụ thể. Hãy thiết kế nhánh mặc định rõ ràng:

- Client không gửi SNI → default route hoặc từ chối.
- Client không gửi ALPN → nhánh không phụ thuộc ALPN.
- Client không gửi TLS ClientHello → không có metadata preread mong đợi; kết nối có thể timeout hoặc bị đóng tùy luồng xử lý.

## 5. Định tuyến theo SNI bằng map và upstream

Một mẫu phổ biến là dùng `map` để chuyển SNI hostname thành tên upstream group.

```nginx
stream {
    map $ssl_preread_server_name $tls_backend {
        app.example.test  app_tls;
        api.example.test  api_tls;
        default           127.0.0.1:9445;
    }

    upstream app_tls {
        server 10.20.0.11:443;
        server 10.20.0.12:443;
    }

    upstream api_tls {
        server 10.30.0.11:443;
        server 10.30.0.12:443;
    }

    server {
        listen 443;
        ssl_preread on;

        proxy_connect_timeout 3s;
        proxy_timeout 1h;
        proxy_pass $tls_backend;
    }
}
```

Trong ví dụ:

1. Nginx nhận TCP connection tại port 443.
2. Module preread đọc ClientHello và lấy SNI.
3. `map` chọn `app_tls`, `api_tls` hoặc địa chỉ default.
4. `proxy_pass` kết nối tới peer được chọn.
5. TLS handshake tiếp tục giữa client và backend.

Default endpoint `127.0.0.1:9445` được chọn làm đường fail-closed minh họa; lab/production cần có một reject sink được quản lý hoặc một chính sách từ chối phù hợp. Nếu không có service lắng nghe tại địa chỉ đó, Nginx sẽ không kết nối được và ghi lỗi upstream. Đừng để default route vô tình trỏ tới một backend nhạy cảm.

### 5.1. Map string matching

Các hostname được khai báo trong map thường được so sánh không phân biệt chữ hoa/chữ thường. Ví dụ `APP.EXAMPLE.TEST` và `app.example.test` có thể khớp cùng entry.

Nên khai báo rõ các hostname được phép thay vì cho mọi SNI tùy ý trở thành hostname upstream cần resolve. Một allowlist giúp tránh định tuyến tới dịch vụ ngoài dự kiến và giảm rủi ro SSRF hoặc truy cập nội bộ trái phép.

### 5.2. Wildcard trong map

Nginx map hỗ trợ các dạng mask như `*.example.test` hoặc `.example.test` trong một số quy tắc matching. Ví dụ:

```nginx
stream {
    map $ssl_preread_server_name $tls_backend {
        .example.test  tenant_tls;
        default        127.0.0.1:9445;
    }
}
```

Mask `.example.test` có thể khớp domain gốc và các subdomain theo quy tắc map. Nếu dùng wildcard, phải hiểu chính xác phạm vi hostname được bao phủ và tránh vô tình route một hostname không được phép tới tenant backend.

Với hệ thống có nhiều tenant, nên dùng allowlist được sinh từ nguồn cấu hình đáng tin cậy và kiểm tra domain ownership trước khi thêm route.

### 5.3. Regex và thứ tự ưu tiên

Map hỗ trợ regex khi cần các quy tắc phức tạp hơn. Tuy nhiên, regex rộng có thể khớp nhiều hostname ngoài dự kiến. Ưu tiên exact match cho các hostname quan trọng; nếu cần regex, đặt thứ tự và phạm vi cụ thể, kiểm thử các tên biên.

Không dùng regex chỉ để tránh duy trì danh sách hostname nếu điều đó làm policy khó kiểm toán.

### 5.4. Giá trị map có thể là upstream group

Các giá trị `app_tls` và `api_tls` trong ví dụ tham chiếu tới upstream groups khai báo trong stream context. Khi `proxy_pass` nhận biến có giá trị khớp tên upstream group đã mô tả, Nginx có thể dùng group đó.

Nếu biến tạo ra một hostname động không khớp upstream group, Nginx có thể cần resolver theo quy tắc của stream proxy. Không cho phép SNI client tùy ý biến thành hostname DNS để Nginx kết nối; chỉ dùng các giá trị đã kiểm soát.

### 5.5. Default route phải được thiết kế có chủ đích

Default route được dùng khi:

- Client không gửi SNI.
- SNI không có trong bảng map.
- SNI rỗng hoặc không khớp entry được phép.

Các lựa chọn:

- Chuyển tới một TLS endpoint mặc định chỉ phục vụ nội dung công khai.
- Chuyển tới reject sink chuyên đóng kết nối.
- Dùng một chính sách từ chối được triển khai và kiểm thử riêng.

Không nên mặc định chuyển mọi SNI lạ tới backend quản trị, database hoặc tenant đầu tiên. Một route mặc định sai có thể tạo rò rỉ dịch vụ giữa các hostname.

## 6. Định tuyến theo ALPN và giới hạn của nó

Ngoài SNI, Nginx có thể đọc danh sách ALPN client quảng bá. Ví dụ client hỗ trợ HTTP/2 và HTTP/1.1:

```text
h2,http/1.1
```

Có thể dùng map để chọn backend khác nhau theo offer:

```nginx
stream {
    map $ssl_preread_alpn_protocols $alpn_backend {
        ~\bh2\b          h2_tls_backend;
        ~\bhttp/1\.1\b   http1_tls_backend;
        default          fallback_tls_backend;
    }

    upstream h2_tls_backend {
        server 10.20.0.11:443;
    }

    upstream http1_tls_backend {
        server 10.20.0.12:443;
    }

    upstream fallback_tls_backend {
        server 10.20.0.13:443;
    }

    server {
        listen 443;
        ssl_preread on;
        proxy_pass $alpn_backend;
    }
}
```

Ví dụ trên chỉ minh họa cách đọc chuỗi ALPN offer. Nếu kết hợp SNI và ALPN, nên tạo một map hoặc cấu trúc định tuyến rõ ràng theo chính sách hostname/protocol; tránh chọn backend chỉ vì client quảng bá một protocol mà backend không hỗ trợ.

### 6.1. ALPN offer không phải ALPN negotiated

Giả sử client gửi `h2,http/1.1`. Backend có thể chọn `h2`, chọn `http/1.1` hoặc không hoàn tất handshake. Nginx stream preread không biết lựa chọn cuối vì handshake được kết thúc tại backend.

Vì thế, route theo ALPN chỉ có thể chọn backend dựa trên **danh sách protocol client nói rằng nó hỗ trợ**. Nó không thể xác nhận protocol thực tế đã được chọn hoặc request có tuân thủ giao thức đó.

### 6.2. TLS version offer cũng không phải kết quả cuối

Tương tự, `$ssl_preread_protocol` phản ánh thông tin client offer. Nếu client hỗ trợ TLS 1.3, backend vẫn có thể thương lượng TLS 1.2 tùy cấu hình/capability. Không dùng preread variable làm bằng chứng audit cho phiên bản TLS cuối cùng.

## 7. Cân bằng tải phía sau một SNI

SNI chọn nhóm dịch vụ; upstream group chọn một peer trong nhóm đó.

```nginx
stream {
    map $ssl_preread_server_name $tls_backend {
        app.example.test  app_tls;
        default           127.0.0.1:9445;
    }

    upstream app_tls {
        server 10.20.0.11:443 weight=2;
        server 10.20.0.12:443 weight=1;
    }

    server {
        listen 443;
        ssl_preread on;
        proxy_pass $tls_backend;
    }
}
```

Mặc định Nginx stream upstream sử dụng Round Robin. Có thể dùng thuật toán khác khi phù hợp:

```nginx
upstream app_tls {
    least_conn;
    server 10.20.0.11:443;
    server 10.20.0.12:443;
}
```

Hoặc hash theo key:

```nginx
upstream app_tls {
    hash $remote_addr consistent;
    server 10.20.0.11:443;
    server 10.20.0.12:443;
}
```

### 7.1. Một TCP connection gắn với một peer

Trong TCP passthrough, Nginx chọn backend cho một kết nối. Toàn bộ TLS handshake và dữ liệu mã hóa sau đó tiếp tục qua cùng peer. Nginx không phân phối từng HTTP request nằm bên trong một TLS connection tới nhiều backend.

Nếu một HTTP/2 connection mang nhiều streams, tất cả streams đó vẫn nằm trong cùng TLS/TCP connection và đi tới backend đã chọn. Muốn cân bằng từng HTTP request/stream ở tầng ứng dụng, cần terminate TLS và xử lý HTTP ở Nginx hoặc một gateway có khả năng tương ứng.

### 7.2. Hash và source IP

`hash $remote_addr consistent;` có thể tạo tính ổn định peer theo source IP, nhưng nhiều người dùng có thể cùng xuất hiện dưới một NAT/proxy IP. Khi đó họ cùng được hash về một peer.

Ngoài ra, client IP có thể là địa chỉ của load balancer phía trước Nginx. Nếu cần giữ affinity theo client thật, phải thiết kế nguồn địa chỉ tin cậy và Proxy Protocol hoặc cơ chế tương ứng; không tin header HTTP trong stream.

### 7.3. Passive failure detection

Có thể cấu hình tham số peer:

```nginx
upstream app_tls {
    server 10.20.0.11:443 max_fails=2 fail_timeout=10s;
    server 10.20.0.12:443 max_fails=2 fail_timeout=10s;
}
```

Đây là cơ chế đánh dấu lỗi dựa trên các lần kết nối/giao tiếp upstream bị xem là thất bại. Nó không phải active health check gửi định kỳ tới endpoint ứng dụng. Với một peer duy nhất, cơ chế đánh dấu unavailable có giới hạn và không tạo ra failover thực.

### 7.4. Backend có thể chọn certificate theo SNI gốc

Trong passthrough, Nginx chuyển tiếp ClientHello gốc tới backend. Backend TLS endpoint vẫn nhìn thấy SNI mà client đã gửi và có thể dùng nó để chọn certificate. Vì vậy, route tới đúng IP backend nhưng backend không có virtual host/certificate phù hợp vẫn khiến client gặp lỗi.

Kiểm thử cả hai khía cạnh:

- Nginx đã chọn đúng upstream.
- Backend đã phục vụ certificate và protocol đúng cho SNI ban đầu.

## 8. Giới hạn quan sát: Nginx nhìn thấy gì và không thấy gì?

Đây là giới hạn cốt lõi của TLS passthrough.

| Thông tin | Stream + ssl_preread quan sát được? | Giải thích |
|---|---|---|
| Client IP/port | Có | Từ TCP socket, tùy proxy phía trước |
| Destination listener/port | Có | Nginx biết socket nhận kết nối |
| SNI hostname | Có nếu ClientHello gửi và thông tin nhìn thấy | `$ssl_preread_server_name` |
| ALPN client offer | Có nếu ClientHello có ALPN | `$ssl_preread_alpn_protocols` |
| TLS version client hỗ trợ cao nhất | Có thể trích xuất từ ClientHello | `$ssl_preread_protocol`, không phải negotiated version |
| Certificate server gửi | Không | Backend kết thúc TLS và gửi certificate |
| TLS version đã thương lượng | Không | Backend và client hoàn tất handshake |
| HTTP method | Không | Nằm trong dữ liệu ứng dụng được mã hóa |
| HTTP Host / :authority | Không | Nằm sau TLS handshake |
| URI path/query | Không | Nằm trong HTTP request mã hóa |
| Cookie/Authorization | Không | Nằm trong HTTP headers mã hóa |
| HTTP status | Không | Nằm trong HTTP response mã hóa |
| gRPC service/method/status | Không | Nằm trong HTTP/2/gRPC payload và trailers |
| WebSocket path/message | Không | Nằm trong dữ liệu ứng dụng |
| Request/response body | Không | Nằm trong TLS application data |
| Backend health nghiệp vụ | Không trực tiếp | Cần probe/monitoring ở tầng ứng dụng |

### 8.1. Vì sao không thấy HTTP Host?

Trong TLS passthrough, sau khi ClientHello được chuyển tới backend, phần còn lại của TLS handshake diễn ra giữa client và backend. Sau khi hoàn tất, HTTP request được mã hóa. Nginx stream chỉ chuyển tiếp bytes, không có TLS session key để giải mã.

Vì vậy, access log stream không có biến `$host` hoặc `$request_uri` như HTTP access log. Các biến đó thuộc HTTP module và không thể dùng để quan sát request trong một TCP tunnel được mã hóa.

### 8.2. Không thể route theo path hoặc header

Yêu cầu sau không thể thực hiện bằng SNI preread:

```text
app.example.test/public  → backend A
app.example.test/admin   → backend B
```

Cả hai URL đều có SNI `app.example.test`. URI chỉ xuất hiện sau TLS handshake. Nginx stream sẽ chọn cùng route theo SNI cho cả hai connection.

Nếu cần route theo path, header, cookie hoặc gRPC method, phải giải mã TLS ở một tầng có quyền xử lý HTTP/gRPC.

### 8.3. Không thể xác nhận HTTP response thành công

Một TCP tunnel có thể được thiết lập và truyền nhiều bytes nhưng ứng dụng phía sau vẫn trả lỗi HTTP 500, gRPC `UNAVAILABLE` hoặc lỗi nghiệp vụ. Stream proxy không đọc được nội dung đó.

`$status` trong stream log phản ánh trạng thái xử lý phiên stream theo module, không phải HTTP status của ứng dụng được tunnel. Dùng application metrics/log hoặc một health probe riêng để kiểm tra nghiệp vụ.

## 9. Những giới hạn đặc biệt: ECH, QUIC, STARTTLS và no-SNI

### 9.1. Client không gửi SNI

Một số client không gửi SNI, chẳng hạn client cũ hoặc kết nối bằng IP literal trong một số trường hợp. Khi đó `$ssl_preread_server_name` có thể rỗng.

Phải quyết định rõ:

- Có một default TLS backend phục vụ client legacy?
- Có một default service công khai an toàn?
- Có từ chối kết nối không có SNI?
- Có listener riêng cho dịch vụ cần hỗ trợ client cũ?

Không để hostname rỗng tự động trỏ vào backend nhạy cảm. Test no-SNI bằng công cụ TLS phù hợp.

### 9.2. Encrypted ClientHello (ECH)

Trong TLS thông thường, SNI nằm trong ClientHello có thể quan sát được trên đường truyền. **Encrypted ClientHello (ECH)** được thiết kế để mã hóa phần ClientHello nhạy cảm, bao gồm thông tin tên thật (inner ClientHello) trong các triển khai tương thích.

Khi ECH được dùng:

- Một observer trung gian có thể chỉ thấy outer ClientHello và public name.
- Tên thật mà client muốn truy cập có thể không xuất hiện dưới dạng SNI có thể đọc.
- `ssl_preread_server_name` có thể phản ánh public name hoặc thông tin outer có thể quan sát, không nhất thiết là hostname origin.
- Route theo SNI thật có thể không còn khả thi ở tầng passthrough nếu Nginx không có quyền giải mã ECH.

Không giả định SNI luôn công khai trong mọi kiến trúc TLS tương lai. Nếu cần định tuyến theo hostname thật, cân nhắc terminate TLS/ECH tại edge được ủy quyền hoặc dùng topology/port/service discovery khác.

### 9.3. HTTP/3 và QUIC

HTTP/3 chạy trên QUIC qua UDP; TLS 1.3 handshake được mang trong QUIC CRYPTO frames. Nó không phải TLS record stream chạy trên TCP như HTTPS HTTP/1.1 hoặc HTTP/2 thông thường.

Module `ngx_stream_ssl_preread_module` đọc TLS ClientHello trong stream TCP; không thể dùng cấu hình TCP SNI preread đó để route QUIC/HTTP/3 UDP theo cách tương tự.

Nếu cần proxy HTTP/3/QUIC, cần một thành phần hỗ trợ QUIC/HTTP/3 thực sự. Không bật `listen ... udp` rồi giả định `ssl_preread on;` có thể đọc được SNI trong QUIC datagrams.

### 9.4. STARTTLS

Một số giao thức như SMTP, IMAP hoặc LDAP bắt đầu bằng trao đổi plaintext, sau đó client gửi lệnh STARTTLS để chuyển sang TLS. ClientHello chỉ xuất hiện **sau** phần trao đổi plaintext ban đầu.

Stream preread TLS không phải một parser STARTTLS tổng quát. Nó không tự gửi lệnh STARTTLS tới backend hoặc phân tích state machine của giao thức để đợi TLS ClientHello ở giữa phiên.

Với dịch vụ STARTTLS, cần proxy chuyên hiểu giao thức, listener/port riêng hoặc một kiến trúc khác đã được kiểm thử. Không route ngay theo SNI ở đầu connection khi bytes đầu tiên chưa phải ClientHello.

### 9.5. Non-TLS TCP traffic

Nếu client gửi plaintext protocol vào listener đang bật `ssl_preread on;`, module sẽ không có ClientHello hợp lệ để trích xuất. Kết nối có thể chờ preread rồi timeout hoặc không được route như mong đợi.

Không dùng một listener TLS passthrough để trộn tùy tiện HTTP plaintext, SSH, SMTP plaintext và TLS nếu không có một cơ chế phân loại protocol phù hợp.

## 10. Preread buffer và timeout

Để đọc ClientHello, Nginx cần nhận đủ dữ liệu cần thiết trước khi chọn upstream. ClientHello có thể được chia thành nhiều TCP segments/records; không phải lúc nào toàn bộ thông điệp cũng đến trong một lần đọc.

Hai directive stream core đáng chú ý:

- `preread_buffer_size`: kích thước buffer dùng trong preread phase.
- `preread_timeout`: thời gian tối đa cho preread phase.

Ví dụ:

```nginx
stream {
    server {
        listen 443;
        ssl_preread on;

        preread_buffer_size 16k;
        preread_timeout 5s;

        proxy_connect_timeout 3s;
        proxy_timeout 1h;
        proxy_pass $tls_backend;
    }
}
```

Giá trị cụ thể cần dựa trên ClientHello thực tế và tải. Không tăng buffer hoặc timeout quá lớn để che một client gửi dữ liệu chậm/bất thường.

### 10.1. ClientHello lớn

Client có thể gửi nhiều extension, danh sách cipher hoặc ALPN dài, làm ClientHello lớn hơn. Nếu buffer preread không đủ theo điều kiện cần, Nginx có thể không lấy được thông tin mong đợi.

Khi gặp lỗi:

1. Kiểm tra version/build module.
2. Thu thập trace ClientHello trong môi trường kiểm thử.
3. Kiểm tra log và thời gian preread.
4. Xem buffer size hiện tại.
5. Điều chỉnh vừa đủ, rồi thử với client thật và tải đồng thời.

Không đặt buffer hàng megabyte cho mọi connection chỉ vì một client bất thường. Mỗi connection đang ở preread phase có thể giữ bộ nhớ trong thời gian chờ.

### 10.2. Preread timeout và slow clients

Client có thể mở TCP connection nhưng gửi ClientHello chậm hoặc không gửi gì. `preread_timeout` giới hạn thời gian chờ trong preread phase. Giá trị quá cao làm connection chưa được route giữ tài nguyên lâu hơn; quá thấp có thể loại bỏ client có mạng chậm hoặc handshake lớn.

Chọn timeout theo network conditions và SLA. Theo dõi số connection đang ở preread, timeout count và nguồn client bất thường nếu có metric phù hợp.

### 10.3. Proxy timeout sau preread

`proxy_timeout` thuộc stream proxy module và kiểm soát khoảng thời gian giữa các lần đọc/ghi liên tiếp trong phiên stream. Nó khác `preread_timeout`:

| Directive | Giai đoạn | Mục đích |
|---|---|---|
| `preread_timeout` | Trước khi chọn upstream | Chờ dữ liệu đủ để preread |
| `proxy_connect_timeout` | Kết nối Nginx → upstream | Giới hạn thời gian mở kết nối backend |
| `proxy_timeout` | Trong phiên proxy | Giới hạn khoảng inactivity giữa các thao tác I/O |

Một TLS connection dài có thể hợp lệ nếu có traffic đều đặn; timeout nên phản ánh hành vi ứng dụng và chính sách idle session.

## 11. Logging: quan sát SNI mà không giải mã TLS

Stream log có thể ghi các biến preread để kiểm tra routing:

```nginx
stream {
    log_format sni_trace
        'time="$time_iso8601" '
        'client=$remote_addr:$remote_port '
        'protocol=$protocol '
        'sni="$ssl_preread_server_name" '
        'alpn="$ssl_preread_alpn_protocols" '
        'client_tls_offer="$ssl_preread_protocol" '
        'status=$status '
        'upstream="$upstream_addr" '
        'sent=$bytes_sent '
        'received=$bytes_received '
        'session_time=$session_time';

    access_log /var/log/nginx/sni-stream.log sni_trace;
}
```

### 11.1. Ý nghĩa các biến log

| Biến | Ý nghĩa |
|---|---|
| `$remote_addr` | Địa chỉ client mà Nginx nhìn thấy |
| `$remote_port` | Port nguồn client |
| `$protocol` | TCP hoặc UDP của phiên stream |
| `$ssl_preread_server_name` | SNI đọc từ ClientHello |
| `$ssl_preread_alpn_protocols` | ALPN protocols client quảng bá |
| `$ssl_preread_protocol` | TLS version cao nhất client hỗ trợ theo ClientHello |
| `$upstream_addr` | Địa chỉ upstream được chọn/thử |
| `$status` | Trạng thái phiên stream theo module |
| `$bytes_sent` | Số byte gửi tới client |
| `$bytes_received` | Số byte nhận từ client |
| `$session_time` | Thời lượng phiên stream |

Access log stream thường được ghi khi phiên kết thúc. Một TCP tunnel dài có thể chưa xuất hiện trong log cuối cùng cho tới khi đóng session; cần metrics/connection monitoring để quan sát session đang mở.

### 11.2. SNI trong log là dữ liệu do client khai báo

SNI có thể hữu ích để tìm route sai, nhưng log SNI không chứng minh client sở hữu domain hoặc được quyền truy cập tenant đó. Một client có thể cố tình gửi SNI khác.

Không dùng SNI log làm bằng chứng duy nhất cho audit authorization. Kết hợp danh tính TLS/client certificate, xác thực ứng dụng, backend logs và chính sách mạng.

### 11.3. Không log payload để tìm HTTP request

Trong passthrough, payload sau handshake được mã hóa. Stream access log không thể ghi HTTP path hoặc body. Không cố bật log format với `$request`, `$host` hoặc `$status` HTTP trong stream context; các biến đó thuộc HTTP module.

Nếu cần observability HTTP, terminate TLS ở một gateway có quyền giải mã và có policy logging phù hợp. Vẫn cần tránh ghi token, cookie hoặc payload nhạy cảm.

### 11.4. Log và privacy

SNI có thể tiết lộ hostname mà người dùng truy cập. Tùy môi trường, hostname có thể chứa tên tenant hoặc dịch vụ nội bộ. Giới hạn quyền đọc log, retention, export và chia sẻ dữ liệu theo chính sách privacy của hệ thống.

## 12. TLS passthrough, termination và re-encryption

Ba mô hình thường bị nhầm lẫn:

### 12.1. TLS passthrough

```text
Client --TLS nguyên vẹn--> Nginx stream --TCP tunnel--> Backend TLS
```

- Backend kết thúc TLS.
- Nginx chỉ đọc một số metadata ClientHello nếu preread bật.
- Client xác minh certificate backend.
- Nginx không đọc HTTP request/response.

### 12.2. TLS termination tại Nginx HTTP

```text
Client --TLS--> Nginx HTTP (decrypt)
                    |
                    +--HTTP--> Backend
```

- Nginx sở hữu certificate/private key frontend.
- Nginx kết thúc TLS.
- Nginx đọc HTTP Host, URI, header, cookie và có thể cache/auth/rate limit.
- Backend có thể nhận HTTP plaintext hoặc một kết nối TLS riêng tùy cấu hình.

### 12.3. TLS re-encryption

```text
Client --TLS #1--> Nginx (decrypt)
                     |
                     +--TLS #2--> HTTPS backend
```

- Nginx kết thúc TLS frontend.
- Nginx mở TLS connection mới tới backend.
- Có hai certificate identity/trust decisions độc lập.
- Nginx có thể xác minh certificate backend bằng directive proxy SSL tương ứng.

### 12.4. Bảng so sánh

| Khả năng | Stream passthrough | HTTP termination | HTTP re-encryption |
|---|---|---|---|
| Nginx giải mã TLS frontend | Không | Có | Có |
| Nginx cần frontend private key | Không | Có | Có |
| Route theo SNI | Có | Có qua TLS virtual server | Có |
| Route theo HTTP URI | Không | Có | Có |
| Đọc HTTP headers/cookie | Không | Có | Có |
| HTTP cache/auth/rate limit | Không | Có | Có |
| Backend nhận TLS nguyên gốc từ client | Có | Không | Không, Nginx tạo TLS session mới |
| Client xác minh certificate của | Backend | Nginx | Nginx |
| Nginx xác minh certificate backend | Không trong passthrough | Không nếu backend HTTP plaintext | Có thể bật |
| HTTP access log | Không có HTTP request semantics | Có | Có |

Chọn mô hình theo nhu cầu. Nếu mục tiêu là chia sẻ một IP:443 cho nhiều TLS service mà không can thiệp ứng dụng, passthrough theo SNI phù hợp. Nếu cần WAF, cache, URI routing hoặc auth ở gateway, phải có TLS termination ở một tầng được ủy quyền.

## 13. Xung đột listener và kiến trúc nhiều dịch vụ trên cổng 443

Một TCP listener chỉ có thể được một endpoint sở hữu trên cùng địa chỉ IP/port theo cách bind thông thường. Không thể để HTTP server và stream server độc lập cùng bind một IP:443 rồi mong cả hai nhận traffic.

Ví dụ không hợp lệ về kiến trúc:

```nginx
http {
    server {
        listen 0.0.0.0:443 ssl;
    }
}

stream {
    server {
        listen 0.0.0.0:443;
        ssl_preread on;
        proxy_pass tls_backend;
    }
}
```

Cả hai muốn bind cùng TCP socket. Hãy chọn một điểm nhận traffic:

- HTTP context kết thúc TLS và xử lý HTTP.
- Stream context nhận TCP/TLS và passthrough.
- Một proxy/LB khác ở phía trước phân phối traffic tới các listener khác nhau.
- Dùng các IP hoặc port riêng nếu kiến trúc cho phép.

### 13.1. Stream passthrough tới Nginx HTTP phía sau

Có thể dùng stream để route một hostname tới một Nginx HTTP instance nội bộ, nơi TLS được kết thúc:

```nginx
stream {
    map $ssl_preread_server_name $tls_target {
        www.example.test  127.0.0.1:8443;
        api.example.test  127.0.0.1:9443;
        default           127.0.0.1:9543;
    }

    server {
        listen 443;
        ssl_preread on;
        proxy_pass $tls_target;
    }
}
```

Các listener phía sau ở 8443/9443/9543 cần phục vụ TLS và certificate phù hợp. Nginx stream chỉ chọn backend; HTTP Nginx phía sau mới xử lý URI, cache, header hoặc API.

### 13.2. Một frontend Nginx HTTP cho nhiều hostname

Nếu tất cả hostname cần cùng một HTTP gateway và Nginx có thể kết thúc TLS, cấu hình HTTP virtual hosts thường đơn giản hơn:

```nginx
http {
    server {
        listen 443 ssl;
        server_name www.example.test;
        ssl_certificate /etc/nginx/tls/www/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/www/privkey.pem;
        location / {
            proxy_pass http://www_backend;
        }
    }

    server {
        listen 443 ssl;
        server_name api.example.test;
        ssl_certificate /etc/nginx/tls/api/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/api/privkey.pem;
        location / {
            proxy_pass http://api_backend;
        }
    }
}
```

Ở đây HTTP module xử lý TLS và Host/URI. Không cần stream preread chỉ để chọn certificate hoặc virtual host nếu Nginx HTTP có thể làm trực tiếp.

## 14. Bảo mật và ranh giới tin cậy

### 14.1. SNI không phải authorization

SNI là dữ liệu client gửi. Không cấp quyền truy cập chỉ vì SNI khớp hostname. Backend cần xác thực người dùng/service và kiểm tra quyền cho từng thao tác.

### 14.2. Allowlist hostname

Dùng map tĩnh hoặc nguồn cấu hình đã kiểm duyệt để ánh xạ hostname hợp lệ tới upstream. Không tạo route tùy ý từ input client, đặc biệt không dùng SNI làm DNS target động nếu chưa có kiểm soát.

### 14.3. Default route fail-closed

Nếu SNI rỗng hoặc không nhận diện, chuyển tới reject endpoint hoặc service mặc định an toàn. Kiểm tra default route bằng client no-SNI và SNI lạ. Tránh default route tới dashboard, admin hoặc backend dùng chung secrets.

### 14.4. TLS passthrough không xác minh certificate backend tại Nginx

Nginx không kết thúc TLS trong mô hình này nên không xác minh certificate server backend. Client xác minh certificate mà backend gửi. Nếu cần Nginx kiểm tra backend identity, phải chọn mô hình TLS termination/re-encryption hoặc một cơ chế kiểm tra riêng.

### 14.5. Giới hạn network và session

Stream proxy có thể làm lộ dịch vụ TCP nội bộ ra ngoài. Cần:

- Bind listener đúng địa chỉ.
- Firewall/security group/network policy.
- Giới hạn kết nối và session duration phù hợp.
- Timeout cho preread, connect và proxy.
- Giám sát byte/session/peer.
- Bảo vệ backend bằng authentication/mTLS nếu phù hợp.

### 14.6. SNI routing không chống giả mạo domain

Một client có thể gửi SNI của domain khác. Nginx chỉ chọn backend theo bảng map. Điều đó không chứng minh client đã được DNS xác thực hoặc có quyền sở hữu domain. Đừng dùng route thành công như một bước xác thực.

## 15. Lab: định tuyến hai backend TLS theo SNI

Lab tạo hai TLS backend riêng, mỗi backend có certificate SAN khác nhau. Nginx stream nhận một cổng chung và chọn backend dựa vào SNI. Client xác minh certificate do backend gửi, qua đó chứng minh TLS được passthrough.

**Yêu cầu:** Linux thử nghiệm có Nginx stream + ssl_preread, OpenSSL và curl. Lab dùng loopback và cổng không mặc định; không sửa Nginx production, không mở cổng ra Internet.

### 15.1. Chuẩn bị thư mục

```bash
mkdir -p /tmp/nginx-sni-lab/certs
mkdir -p /tmp/nginx-sni-lab/logs
cd /tmp/nginx-sni-lab
```

Kiểm tra Nginx:

```bash
nginx -V 2>&1
```

Xác nhận stream module và SSL preread module có sẵn. Nếu dynamic module, nạp đúng module theo package trước khi dùng context `stream` và directive `ssl_preread`.

### 15.2. Tạo CA gốc thử nghiệm

```bash
cd /tmp/nginx-sni-lab/certs

openssl req -x509 -newkey rsa:2048 -nodes -sha256 \
  -keyout lab-ca.key \
  -out lab-ca.crt \
  -days 30 \
  -subj "/CN=Lab SNI Root CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"
```

CA và private key này chỉ dùng trong lab. Không cài CA thử nghiệm vào trust store production và không đưa private key lên repository.

### 15.3. Cấp certificate riêng cho từng backend

Tạo key và CSR cho app:

```bash
openssl req -new -newkey rsa:2048 -nodes \
  -keyout app.key \
  -out app.csr \
  -subj "/CN=app.lab.test"
```

Tạo extensions:

```bash
cat > app.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:app.lab.test
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
EOF
```

Ký certificate app bằng CA lab:

```bash
openssl x509 -req -in app.csr \
  -CA lab-ca.crt -CAkey lab-ca.key -CAcreateserial \
  -out app.crt -days 7 -sha256 \
  -extfile app.ext
```

Lặp lại cho API:

```bash
openssl req -new -newkey rsa:2048 -nodes \
  -keyout api.key \
  -out api.csr \
  -subj "/CN=api.lab.test"
```

```bash
cat > api.ext <<'EOF'
basicConstraints=critical,CA:FALSE
keyUsage=critical,digitalSignature,keyEncipherment
extendedKeyUsage=serverAuth
subjectAltName=DNS:api.lab.test
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid,issuer
EOF
```

```bash
openssl x509 -req -in api.csr \
  -CA lab-ca.crt -CAkey lab-ca.key -CAcreateserial \
  -out api.crt -days 7 -sha256 \
  -extfile api.ext
```

Kiểm tra chain và hostname trước khi chạy backend:

```bash
openssl verify -CAfile lab-ca.crt -verify_hostname app.lab.test app.crt
openssl verify -CAfile lab-ca.crt -verify_hostname api.lab.test api.crt
```

Mỗi backend có leaf certificate SAN riêng, được cùng một CA lab ký. Client tin CA gốc qua file §lab-ca.crt§; private key CA chỉ dùng để ký và không được đặt vào Nginx/backend listener.

### 15.4. Chạy hai TLS backend

Mở terminal thứ nhất:

```bash
openssl s_server \
  -accept 127.0.0.1:19443 \
  -cert /tmp/nginx-sni-lab/certs/app.crt \
  -key /tmp/nginx-sni-lab/certs/app.key \
  -www
```

Mở terminal thứ hai:

```bash
openssl s_server \
  -accept 127.0.0.1:19444 \
  -cert /tmp/nginx-sni-lab/certs/api.crt \
  -key /tmp/nginx-sni-lab/certs/api.key \
  -www
```

Tùy phiên bản OpenSSL, output của `s_server` có thể khác nhau. `-www` bật trang trạng thái HTTP đơn giản qua TLS, đủ cho phép thử bằng curl. Hai server chỉ nghe loopback.

### 15.5. Cấu hình Nginx stream

Lưu file `/tmp/nginx-sni-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-sni-lab/nginx.pid;
error_log /tmp/nginx-sni-lab/logs/error.log notice;

events {
    worker_connections 512;
}

stream {
    map $ssl_preread_server_name $tls_target {
        app.lab.test  app_tls;
        api.lab.test  api_tls;

        # Fail closed: port này không có listener trong lab.
        default       127.0.0.1:19445;
    }

    upstream app_tls {
        server 127.0.0.1:19443;
    }

    upstream api_tls {
        server 127.0.0.1:19444;
    }

    log_format sni_lab
        'client=$remote_addr:$remote_port '
        'sni="$ssl_preread_server_name" '
        'alpn="$ssl_preread_alpn_protocols" '
        'tls_offer="$ssl_preread_protocol" '
        'protocol=$protocol '
        'upstream="$upstream_addr" '
        'status=$status '
        'sent=$bytes_sent received=$bytes_received '
        'session=$session_time';

    access_log /tmp/nginx-sni-lab/logs/access.log sni_lab;

    server {
        listen 127.0.0.1:18443;
        ssl_preread on;

        preread_buffer_size 16k;
        preread_timeout 5s;

        proxy_connect_timeout 2s;
        proxy_timeout 1m;
        proxy_pass $tls_target;
    }
}
```

Cổng `18443` là listener TCP Nginx. Các backend TLS chạy ở `19443` và `19444`. Default route tới `19445` không có listener, nên SNI lạ/no-SNI sẽ không được chuyển tới một backend hợp lệ.

Cấu hình này chỉ chứa stream context. Nếu package yêu cầu `load_module` cho stream, thêm directive đó ở main context đầu file theo đường dẫn module thực tế.

### 15.6. Kiểm tra và khởi động Nginx lab

```bash
nginx -t \
  -c /tmp/nginx-sni-lab/nginx.conf \
  -p /tmp/nginx-sni-lab/
```

Nếu kiểm tra thành công và cổng chưa bị chiếm:

```bash
nginx \
  -c /tmp/nginx-sni-lab/nginx.conf \
  -p /tmp/nginx-sni-lab/
```

Không chạy lệnh start nhiều lần. Khi thay config, dùng đúng `-c` và `-p` để kiểm tra/reload đúng instance lab.

### 15.7. Kiểm tra route app.lab.test

Dùng OpenSSL để kết nối tới Nginx, gửi SNI app và xác minh certificate:

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername app.lab.test \
  -showcerts \
  -CAfile /tmp/nginx-sni-lab/certs/lab-ca.crt \
  -verify_hostname app.lab.test \
  -verify_return_error \
  < /dev/null
```

Kết quả mong đợi là certificate có SAN `DNS:app.lab.test` và xác minh thành công. TLS handshake được kết thúc ở backend app, không phải Nginx stream.

Thử bằng curl:

```bash
curl --noproxy '*' -v \
  --resolve app.lab.test:18443:127.0.0.1 \
  --cacert /tmp/nginx-sni-lab/certs/lab-ca.crt \
  https://app.lab.test:18443/
```

Nếu thành công, curl sẽ nhận trang trạng thái do OpenSSL app backend cung cấp.

### 15.8. Kiểm tra route api.lab.test

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername api.lab.test \
  -showcerts \
  -CAfile /tmp/nginx-sni-lab/certs/lab-ca.crt \
  -verify_hostname api.lab.test \
  -verify_return_error \
  < /dev/null
```

Hoặc:

```bash
curl --noproxy '*' -v \
  --resolve api.lab.test:18443:127.0.0.1 \
  --cacert /tmp/nginx-sni-lab/certs/lab-ca.crt \
  https://api.lab.test:18443/
```

Client nhận certificate của API backend. Điều này chứng minh SNI đã chọn upstream API và TLS được passthrough.

### 15.9. Kiểm tra hostname mismatch

Gửi SNI app nhưng xác minh bằng hostname API:

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername app.lab.test \
  -CAfile /tmp/nginx-sni-lab/certs/lab-ca.crt \
  -verify_hostname api.lab.test \
  -verify_return_error \
  < /dev/null
```

TLS có thể kết nối tới app backend, nhưng hostname verification phải thất bại vì certificate app không bao phủ `api.lab.test`. Đây là lỗi xác minh danh tính ở client, không phải lỗi map SNI.

### 15.10. Kiểm tra SNI không khớp

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -servername unknown.lab.test \
  < /dev/null
```

Map chọn default `127.0.0.1:19445`. Vì không có listener ở port này, Nginx không thể mở upstream và ghi lỗi trong error log. Client có thể thấy connection reset/closed hoặc lỗi kết nối tùy nền tảng.

Thử không gửi SNI (với bản OpenSSL hỗ trợ):

```bash
openssl s_client \
  -connect 127.0.0.1:18443 \
  -noservername \
  < /dev/null
```

Kết quả cũng phải đi vào default route. Nếu OpenSSL cũ không hỗ trợ `-noservername`, kiểm tra tùy chọn của phiên bản hoặc dùng một client có khả năng không gửi SNI.

### 15.11. Đọc log

```bash
tail -n 30 /tmp/nginx-sni-lab/logs/access.log
tail -n 30 /tmp/nginx-sni-lab/logs/error.log
```

Access log có thể cho thấy:

```text
sni="app.lab.test" upstream="127.0.0.1:19443"
sni="api.lab.test" upstream="127.0.0.1:19444"
sni="unknown.lab.test" upstream="127.0.0.1:19445"
```

Đây là ví dụ minh họa. Phiên stream có thể chỉ được ghi log sau khi connection kết thúc. Log xác nhận route/peer, không cho biết HTTP status/body bên trong TLS.

### 15.12. Dừng lab

Dừng đúng Nginx instance:

```bash
nginx -s quit \
  -c /tmp/nginx-sni-lab/nginx.conf \
  -p /tmp/nginx-sni-lab/
```

Kết thúc hai tiến trình `openssl s_server` trong terminal lab. Xác nhận process đã dừng trước khi dọn thư mục. Không gửi tín hiệu tới PID Nginx production.

## 16. Chẩn đoán lỗi SNI preread

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `unknown directive "stream"` | Stream module chưa build/nạp | `nginx -V`, package và dynamic module |
| `unknown directive "ssl_preread"` | SSL preread module chưa có | Kiểm tra `--with-stream_ssl_preread_module` |
| Mọi hostname vào default | Client không gửi SNI, map sai hoặc ClientHello không đọc được | Log `$ssl_preread_server_name`, OpenSSL `-servername` |
| App nhận certificate của API | Map trỏ nhầm upstream hoặc backend chọn certificate sai | So SNI, `$upstream_addr` và SAN certificate |
| TLS handshake thất bại ngay | Backend không TLS, backend port sai hoặc TLS policy không tương thích | Kết nối trực tiếp backend, error log |
| Client nhận certificate hết hạn | Backend TLS certificate hết hạn | Kiểm tra certificate tại backend endpoint |
| Client báo hostname mismatch | Backend certificate SAN không khớp URL | `-verify_hostname`, SAN và SNI |
| Nginx không kết nối upstream | IP/port, DNS, firewall hoặc peer không hoạt động | `$upstream_addr`, error log, connect timeout |
| Unknown SNI vẫn tới backend hợp lệ | Default route không fail-closed hoặc wildcard map quá rộng | Kiểm tra map/default và regex/masks |
| ALPN route sai | Nhầm offer với protocol đã negotiated | Log ALPN offer và xác minh ở backend/client |
| TLS version log gây hiểu nhầm | Dùng `$ssl_preread_protocol` như negotiated version | Nhớ đây là version client hỗ trợ cao nhất |
| HTTP/3 không route theo SNI | QUIC chạy trên UDP, không phải TLS-over-TCP preread | Dùng QUIC-aware proxy/HTTP3 terminator |
| ECH client route sai | Inner SNI được mã hóa, Nginx chỉ thấy outer/public name | Thiết kế route theo ECH-aware edge hoặc endpoint khác |
| STARTTLS không route | TLS ClientHello không phải bytes đầu phiên | Dùng proxy hiểu giao thức STARTTLS |
| Client no-SNI timeout | Default route hoặc preread timeout không phù hợp | Kiểm tra default policy và client behavior |
| ClientHello lớn/fragmented bị timeout | Buffer/timeout hoặc client gửi chậm | Kiểm tra preread trace, buffer và timeout |
| Stream log không có URI | Nginx không giải mã HTTP trong passthrough | Dùng HTTP termination/gateway để có L7 logs |
| Stream log chưa xuất hiện | Session vẫn mở, access log ghi khi kết thúc | Theo dõi connection metrics; chờ session đóng trong lab |

### 16.1. Kiểm tra SNI độc lập với DNS

Dùng OpenSSL kết nối tới IP cụ thể nhưng gửi SNI:

```bash
openssl s_client \
  -connect 203.0.113.10:443 \
  -servername app.example.test \
  -showcerts \
  < /dev/null
```

Cách này tách DNS lookup khỏi routing theo SNI. IP `203.0.113.10` chỉ là địa chỉ tài liệu minh họa; thay bằng endpoint kiểm thử được phép.

### 16.2. Kiểm tra từng backend trực tiếp

Nếu nghi ngờ Nginx route đúng nhưng backend certificate sai, kết nối trực tiếp tới backend trong mạng được phép và gửi cùng SNI:

```bash
openssl s_client \
  -connect 10.20.0.11:443 \
  -servername app.example.test \
  -showcerts \
  -verify_hostname app.example.test \
  -verify_return_error \
  < /dev/null
```

Nếu trực tiếp đã lỗi, cần sửa backend certificate/TLS. Nếu trực tiếp thành công nhưng qua Nginx lỗi, kiểm tra map, upstream, network path và default route.

### 16.3. Phân biệt lỗi routing và lỗi certificate

- Sai `$upstream_addr`: khả năng map/route chọn sai peer.
- Đúng upstream nhưng certificate sai: backend virtual host/certificate/SNI có vấn đề.
- Đúng certificate nhưng verify fail: CA chain, SAN, expiry, clock hoặc client trust store.
- Không kết nối upstream: port, firewall, DNS hoặc backend process.
- Handshake thành công nhưng HTTP lỗi: cần kiểm tra ứng dụng/backend, vì stream không nhìn thấy HTTP response.

## 17. Bài tập vận dụng có đáp án

### Bài 1. SNI xuất hiện trước hay sau HTTP Host?

Client kết nối HTTPS và gửi SNI `app.example.test`, sau đó gửi HTTP Host `api.example.test`. Nginx stream preread nhìn thấy trường nào?

**Đáp án:** SNI trong ClientHello. HTTP Host nằm sau TLS handshake và được mã hóa; stream passthrough không nhìn thấy Host. SNI và Host không tự động phải giống nhau, và backend/HTTP gateway cần xử lý authority theo chính sách.

### Bài 2. Một IP, hai hostname

`app.example.test` và `api.example.test` cùng trỏ tới một Nginx stream listener port 443. Cơ chế nào chọn backend?

**Đáp án:** `ssl_preread` trích xuất SNI; `map` ánh xạ hostname tới upstream group; `proxy_pass` chuyển tiếp TCP session tới peer đã chọn.

### Bài 3. Nginx có cần private key frontend?

Trong TLS passthrough, Nginx có cần `ssl_certificate_key` không?

**Đáp án:** Không. Nginx không kết thúc TLS; backend gửi certificate và sở hữu private key. Client xác minh backend certificate.

### Bài 4. SNI không có trong ClientHello

Biến `$ssl_preread_server_name` rỗng. Có thể tự kết luận client truy cập hostname mặc định không?

**Đáp án:** Không. Có thể client không gửi SNI. Cần route theo default policy rõ ràng, hoặc từ chối nếu hệ thống yêu cầu SNI.

### Bài 5. ALPN offer

Client quảng bá `h2,http/1.1`. Nginx preread có biết backend đã chọn `h2` chưa?

**Đáp án:** Không. Biến ALPN chứa danh sách client offer. Backend chọn protocol trong TLS handshake; Nginx passthrough không nhìn thấy lựa chọn cuối.

### Bài 6. TLS version

`$ssl_preread_protocol` ghi `TLSv1.3`. Có thể kết luận phiên TLS đã thương lượng TLS 1.3 không?

**Đáp án:** Không. Biến phản ánh phiên bản cao nhất client hỗ trợ theo ClientHello. Backend có thể thương lượng phiên bản khác.

### Bài 7. Route theo URI

Muốn `app.example.test/admin` và `app.example.test/public` tới hai backend khác nhau. SNI preread có làm được không?

**Đáp án:** Không. Cả hai có cùng SNI. Cần terminate TLS ở HTTP gateway để đọc URI và route bằng location.

### Bài 8. Backend certificate mismatch

Nginx route `api.example.test` tới backend đúng IP, nhưng client nhận certificate SAN chỉ có `app.example.test`. Lỗi nằm ở đâu?

**Đáp án:** Backend TLS virtual host/certificate không phù hợp SNI, hoặc backend không chọn đúng certificate. Nginx passthrough không sửa certificate.

### Bài 9. Unknown SNI

Map có default trỏ tới backend admin. Rủi ro là gì?

**Đáp án:** Client gửi SNI tùy ý hoặc không gửi SNI có thể được chuyển vào backend nhạy cảm. Default route cần fail-closed hoặc endpoint mặc định an toàn, và backend phải xác thực độc lập.

### Bài 10. HTTP/3 qua stream ssl_preread

Có thể dùng cùng cấu hình TCP SNI preread để route QUIC/HTTP/3 UDP không?

**Đáp án:** Không. QUIC mang TLS handshake trong QUIC CRYPTO frames qua UDP; module SSL preread xử lý TLS ClientHello trên stream TCP, không phải QUIC-aware proxy.

### Bài 11. ECH

Một client dùng ECH, Nginx không thấy hostname origin như trước. Vì sao?

**Đáp án:** ECH mã hóa inner ClientHello chứa tên thật. Nginx có thể chỉ thấy outer/public name. Cần ECH-aware edge hoặc kiến trúc route khác nếu cần hostname thật.

### Bài 12. STARTTLS

Một SMTP client kết nối plaintext, nhận greeting rồi gửi STARTTLS. Vì sao stream ssl_preread không route theo SNI ngay khi kết nối?

**Đáp án:** ClientHello chỉ xuất hiện sau lệnh STARTTLS, không phải dữ liệu đầu tiên. Cần proxy hiểu STARTTLS hoặc một thiết kế listener riêng.

### Bài 13. Một HTTP/2 connection

Client mở một HTTP/2 connection và gửi 50 streams. Nginx stream passthrough có thể phân phối 50 streams tới nhiều backend không?

**Đáp án:** Không. Nginx chọn backend cho TCP connection; toàn bộ TLS connection và các streams bên trong đi tới cùng peer.

### Bài 14. Log không có request URI

Vì sao stream access log chỉ có SNI, bytes và session time?

**Đáp án:** TLS được kết thúc ở backend. Nginx không giải mã HTTP request nên không có URI, method hoặc HTTP status. Cần L7 gateway hoặc application logs nếu cần các trường đó.

### Bài 15. SNI là authorization?

Client gửi SNI `payments.example.test`. Có thể cấp quyền gọi API thanh toán dựa trên đó không?

**Đáp án:** Không. SNI chỉ là hostname client yêu cầu, không xác thực người dùng hay quyền nghiệp vụ. Backend phải kiểm tra authentication/authorization.

### Bài 16. Preread timeout

Một client mở TCP connection nhưng không gửi ClientHello. Directive nào giới hạn thời gian chờ preread?

**Đáp án:** `preread_timeout` trong stream context. Cần chọn giá trị phù hợp để tránh giữ tài nguyên quá lâu mà vẫn hỗ trợ client mạng chậm hợp lệ.

## 18. Checklist triển khai

- [ ] Đã xác định mục tiêu là TLS passthrough hay TLS termination.
- [ ] Đã xác minh stream module và `ngx_stream_ssl_preread_module` có trong binary.
- [ ] `ssl_preread on;` nằm trong stream server đúng listener TCP.
- [ ] `$ssl_preread_server_name` được dùng làm khóa map với hostname allowlist.
- [ ] Default route cho SNI rỗng/không khớp được thiết kế fail-closed.
- [ ] Map values trỏ tới upstream group/địa chỉ đã kiểm soát; không dùng SNI tùy ý làm DNS target.
- [ ] Backend TLS có certificate SAN phù hợp hostname và chain được client tin.
- [ ] Đã phân biệt SNI với HTTP Host, URI, ALPN offer và negotiated protocol.
- [ ] Không giả định `$ssl_preread_protocol` là TLS version đã thương lượng.
- [ ] Đã đánh giá ECH, QUIC/HTTP3, STARTTLS và client không gửi SNI.
- [ ] `preread_buffer_size` và `preread_timeout` phù hợp ClientHello thực tế.
- [ ] `proxy_connect_timeout` và `proxy_timeout` phù hợp session backend.
- [ ] Stream access log ghi SNI, ALPN offer, upstream, bytes và session time khi cần.
- [ ] Đã hiểu access log stream không chứa URI/HTTP status và có thể chỉ ghi khi session đóng.
- [ ] Đã kiểm tra route bằng OpenSSL/curl trên từng hostname và từng backend.
- [ ] Đã kiểm tra no-SNI, unknown SNI, certificate mismatch và upstream down.
- [ ] Không coi SNI là authorization; backend có xác thực và phân quyền.
- [ ] Đã tránh xung đột listener HTTP/stream cùng IP:port.
- [ ] Đã chạy `nginx -t` và reload đúng instance.
- [ ] Đã kiểm tra log/metrics sau thay đổi và có phương án rollback.

## 19. Tổng kết

`ssl_preread` cho phép Nginx stream đọc một số thông tin trong TLS ClientHello, đặc biệt là SNI, ALPN offer và phiên bản TLS cao nhất client hỗ trợ. Kết hợp `map` với upstream groups, Nginx có thể chọn backend theo hostname mà không kết thúc TLS.

Cơ chế này phù hợp khi cần chia sẻ một TCP listener cho nhiều dịch vụ TLS và giữ nguyên TLS handshake tới backend. Backend mới gửi certificate, thương lượng TLS và xử lý giao thức ứng dụng. Client xác minh certificate của backend; Nginx stream chỉ chuyển tiếp luồng dữ liệu.

Các giới hạn phải được hiểu rõ: preread không đọc HTTP Host, URI, cookie, header, body, HTTP status hay gRPC method. ALPN và TLS version là thông tin client offer, không phải kết quả handshake cuối. Client có thể không gửi SNI; ECH có thể che hostname thật; QUIC/HTTP3 và STARTTLS không hoạt động như TLS-over-TCP ClientHello thông thường.

SNI là tín hiệu định tuyến do client cung cấp, không phải authorization. Hãy dùng hostname allowlist, default route fail-closed, upstream được kiểm soát, timeout/logging phù hợp và kiểm tra certificate ở đúng TLS endpoint. Khi cần quan sát hoặc định tuyến theo nội dung HTTP, hãy kết thúc TLS ở một gateway có quyền giải mã.

## Tài liệu tham khảo

- [NGINX — ngx_stream_ssl_preread_module](https://nginx.org/en/docs/stream/ngx_stream_ssl_preread_module.html)
- [NGINX — ngx_stream_core_module](https://nginx.org/en/docs/stream/ngx_stream_core_module.html)
- [NGINX — ngx_stream_proxy_module](https://nginx.org/en/docs/stream/ngx_stream_proxy_module.html)
- [NGINX — ngx_stream_upstream_module](https://nginx.org/en/docs/stream/ngx_stream_upstream_module.html)
- [NGINX — ngx_stream_log_module](https://nginx.org/en/docs/stream/ngx_stream_log_module.html)
- [NGINX — ngx_stream_map_module](https://nginx.org/en/docs/stream/ngx_stream_map_module.html)
- [RFC 6066 — Transport Layer Security (TLS) Extensions: Server Name Indication](https://www.rfc-editor.org/rfc/rfc6066)
- [RFC 7301 — TLS Application-Layer Protocol Negotiation Extension](https://www.rfc-editor.org/rfc/rfc7301)
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446)
- [RFC 9849 — TLS Encrypted Client Hello](https://www.rfc-editor.org/rfc/rfc9849)
- [RFC 9000 — QUIC: A UDP-Based Multiplexed and Secure Transport](https://www.rfc-editor.org/rfc/rfc9000)
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114)
