# Ranh giới giữa ngữ cảnh http và stream trong Nginx

Trong module **NETWORK_PROXY_NGINX**, Nginx có thể phục vụ website và API qua HTTP/HTTPS, đồng thời chuyển tiếp những giao thức mạng khác như PostgreSQL, Redis, DNS, syslog hoặc dịch vụ TCP/UDP tùy chỉnh. Để cấu hình đúng, cần hiểu hai ngữ cảnh cấp cao **`http`** và **`stream`** trong cây cấu hình Nginx.

- **`http`** xử lý HTTP ở tầng ứng dụng. Nginx hiểu request line, method, URI, header, cookie, virtual host và response; từ đó có thể chọn `server`, `location`, cache, auth và proxy backend.
- **`stream`** xử lý luồng TCP hoặc phiên UDP ở tầng truyền tải. Nginx chuyển tiếp dữ liệu mạng giữa client và upstream mà không cần hiểu nội dung HTTP hay giao thức ứng dụng bên trong.

Hai ngữ cảnh này có một số directive mang tên giống nhau, chẳng hạn `server`, `upstream`, `listen`, `proxy_pass` và `access_log`, nhưng **ý nghĩa, module và phạm vi cấu hình khác nhau**. Đặt một directive HTTP vào `stream`, hoặc ngược lại, có thể khiến `nginx -t` báo lỗi hoặc làm hệ thống định tuyến sai tầng.

Bài học giúp bạn xác định đúng ngữ cảnh trước khi cấu hình Nginx làm web server, reverse proxy HTTP/HTTPS hoặc TCP/UDP proxy. Nội dung cũng kết nối tới virtual host, `location`, upstream, cân bằng tải, TLS/SNI, timeout, logging và chẩn đoán lỗi backend.

Sau bài này, bạn có thể:

- Đọc cây cấu hình Nginx và phân biệt `main`, `events`, `http` và `stream`.
- Giải thích vì sao `location`, `server_name`, `proxy_set_header` thuộc HTTP, còn `proxy_timeout` và `ssl_preread` thuộc stream.
- Phân biệt HTTP reverse proxy ở tầng ứng dụng với TCP/UDP proxy ở tầng truyền tải.
- Cấu hình các HTTP virtual hosts và stream servers trên những listener riêng.
- Nhận biết xung đột khi HTTP và stream cùng cố bind một địa chỉ/cổng TCP.
- Phân biệt TLS termination trong HTTP với TLS passthrough bằng SNI preread trong stream.
- Hiểu stream TCP session và UDP pseudo-session, timeout và upstream selection.
- Kiểm tra module stream và các module phụ thuộc trong binary Nginx.
- Xây dựng lab chạy HTTP server và TCP proxy song song trên các cổng thử nghiệm.
- Chẩn đoán lỗi sai context, thiếu module, xung đột port, sai giao thức và timeout.

## 1. Cây cấu hình Nginx và vị trí của http/stream

Nginx dùng một cây cấu hình có các context lồng nhau. Những directive chỉ hợp lệ tại một số context nhất định; vị trí đặt directive là một phần của ý nghĩa cấu hình.

Cấu trúc giản lược:

```nginx
# Main context
worker_processes auto;

events {
    # Event handling
}

http {
    # HTTP module configuration

    upstream web_backend {
        # HTTP upstream peers
    }

    server {
        # HTTP virtual server

        location / {
            # HTTP request routing
        }
    }
}

stream {
    # Stream module configuration

    upstream tcp_backend {
        # TCP/UDP upstream peers
    }

    server {
        # TCP/UDP listener and proxy behavior
    }
}
```

`http` và `stream` là **hai context cấp cao ngang hàng**, thường được khai báo bên trong main context. `events` cũng là một context cấp cao khác. Không đặt `stream` bên trong `http`, không đặt `http` bên trong `stream`, và không đặt `location` trong stream server.

```mermaid
flowchart TD
    M["main context"] --> E["events"]
    M --> H["http"]
    M --> S["stream"]
    H --> HU["upstream (HTTP)"]
    H --> HS["server (HTTP virtual host)"]
    HS --> L["location"]
    S --> SU["upstream (TCP/UDP)"]
    S --> SS["server (stream listener)"]
```

### 1.1. Main context

Main context chứa các directive điều khiển tiến trình và cách Nginx nạp cấu hình, ví dụ:

- `worker_processes`
- `worker_rlimit_nofile`
- `error_log`
- `pid`
- `load_module`

Các block `events`, `http` và `stream` được khai báo tại cấp này. `load_module`, nếu cần nạp dynamic module, phải được đặt trong main context, trước những context sử dụng module đó.

### 1.2. Events context

`events` điều khiển một số khía cạnh xử lý kết nối của worker:

```nginx
events {
    worker_connections 2048;
}
```

`worker_connections` giới hạn số connection mà mỗi worker có thể mở; các connection HTTP client, stream client và upstream đều cần được tính trong capacity planning. Đây là giới hạn ở tầng connection, không phải số HTTP request hay stream gRPC.

### 1.3. HTTP context

`http` chứa cấu hình cho HTTP module:

```nginx
http {
    include mime.types;

    upstream web_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 80;
        server_name app.example.test;

        location / {
            proxy_pass http://web_backend;
        }
    }
}
```

Trong HTTP context có thể khai báo:

- `upstream`: nhóm HTTP backend.
- `server`: HTTP virtual host/listener.
- `location`: chọn cách xử lý URI.
- `map`, `log_format`, `limit_req_zone`, `proxy_cache_path` và nhiều cấu hình HTTP khác.

### 1.4. Stream context

`stream` chứa cấu hình TCP/UDP proxy:

```nginx
stream {
    upstream tcp_backend {
        server 127.0.0.1:9001;
    }

    server {
        listen 127.0.0.1:19000;
        proxy_pass tcp_backend;
    }
}
```

Trong stream context có thể khai báo:

- `upstream`: nhóm TCP/UDP backend.
- `server`: listener TCP hoặc UDP và cách chuyển tiếp.
- `map`: ánh xạ biến dùng trong stream.
- `log_format`, `access_log`: log phiên TCP/UDP.
- Các directive stream như `proxy_timeout`, `proxy_connect_timeout`, `ssl_preread`.

Stream không có HTTP `location`, HTTP `server_name`, HTTP request method hay HTTP cookie routing.

## 2. Hai context xử lý hai loại công việc khác nhau

| Tiêu chí | `http` | `stream` |
|---|---|---|
| Tầng hoạt động chính | Application layer (HTTP) | Transport layer (TCP/UDP) |
| Đơn vị xử lý | HTTP request/response | TCP connection hoặc UDP session |
| Hiểu URI | Có | Không |
| Hiểu HTTP method | Có | Không |
| Đọc HTTP headers/cookies | Có sau khi HTTP được giải mã | Không |
| Virtual host theo `server_name` | Có | Không có HTTP server_name |
| `location` | Có | Không |
| HTTP cache | Có | Không phải HTTP proxy cache |
| HTTP auth/rate limit | Có module HTTP tương ứng | Dùng chính sách stream/network phù hợp |
| Proxy tới HTTP backend | `proxy_pass http://...` | Không xử lý như HTTP request |
| Proxy TCP service | Không dùng HTTP proxy module | Có |
| Proxy UDP service | Không dùng HTTP proxy module | Có |
| TLS | HTTP TLS termination | Stream TLS termination hoặc passthrough |
| SNI routing | Chọn HTTP TLS virtual server | Có thể preread SNI để chọn TCP upstream |
| Log | Request, URI, status, upstream | Protocol/session, bytes, duration, peer |
| Ví dụ | Website, REST API, HTTP/2, gRPC | PostgreSQL TCP, Redis TCP, DNS UDP, syslog UDP |

Điểm phân biệt cốt lõi: **HTTP hiểu thông điệp HTTP; stream chuyển tiếp dữ liệu của phiên mạng.**

### 2.1. HTTP proxy biết request đang yêu cầu điều gì

Một request HTTP có thể chứa:

```http
GET /products/42 HTTP/1.1
Host: shop.example.test
Cookie: session=...
Accept: application/json
```

Nginx HTTP module có thể dùng Host, URI, method, header và biến request để:

- Chọn virtual host.
- Chọn `location`.
- Phục vụ file tĩnh.
- Chuyển tiếp tới API/backend.
- Áp dụng auth, rate limit hoặc cache.
- Ghi request path, status và thời gian xử lý.

### 2.2. Stream proxy không cần hiểu nội dung ứng dụng

Một TCP client có thể gửi byte tới PostgreSQL, Redis, SSH hoặc giao thức riêng. Stream module chuyển tiếp byte giữa socket client và upstream:

```text
Client TCP socket
      |
      v
Nginx stream listener
      |
      v
TCP upstream socket
      |
      v
Application protocol server
```

Nginx stream không cần hiểu SQL, Redis command hay SSH packet. Điều đó giúp một cấu hình stream proxy dùng được cho nhiều giao thức TCP, nhưng cũng có nghĩa nó không thể áp dụng HTTP `location`, đọc cookie hoặc cache HTTP response.

### 2.3. UDP không có TCP connection

UDP không thiết lập TCP handshake và không có kết nối bền vững theo semantics của TCP. Stream module vẫn quản lý một **phiên xử lý** cho các datagram, gắn với địa chỉ client và thời gian hoạt động theo cơ chế của Nginx.

Vì vậy, có thể thấy những thuật ngữ như stream session và timeout trong log/cấu hình UDP, nhưng không nên mô tả UDP như một TCP connection. Datagram có thể bị mất, lặp hoặc đến sai thứ tự tùy mạng và ứng dụng.

## 3. Directive cùng tên nhưng khác context

Một số tên directive xuất hiện trong cả HTTP và stream. Không nên chỉ nhìn tên mà kết luận hai directive có cùng ngữ nghĩa.

| Directive | Trong HTTP | Trong stream |
|---|---|---|
| `server` | HTTP virtual host, thường có `server_name` và `location` | TCP/UDP listener/session handler |
| `upstream` | Nhóm HTTP backend | Nhóm TCP/UDP peer |
| `listen` | HTTP listener, ví dụ 80/443 | TCP/UDP listener, có thể có tham số `udp` |
| `proxy_pass` | Chuyển tiếp HTTP request tới HTTP upstream | Chuyển tiếp TCP stream hoặc UDP session |
| `proxy_connect_timeout` | Timeout kết nối HTTP upstream | Timeout kết nối stream upstream |
| `access_log` | Ghi log HTTP request | Ghi log stream session |
| `log_format` | Định dạng log HTTP variables | Định dạng log stream variables |
| `map` | Tạo biến theo request/HTTP context | Tạo biến theo stream session |
| `ssl`/certificate directives | TLS cho HTTP server | TLS cho stream listener, nếu module hỗ trợ |

Tên giống nhau không có nghĩa có thể đặt directive vào bất kỳ context nào. Hãy kiểm tra **module và context được tài liệu của directive công bố**.

### 3.1. Ví dụ: hai kiểu proxy_pass

HTTP:

```nginx
http {
    server {
        listen 8080;

        location /api/ {
            proxy_pass http://api_backend;
        }
    }
}
```

Stream:

```nginx
stream {
    server {
        listen 15432;
        proxy_pass database_backend;
    }
}
```

Trong HTTP, `proxy_pass` nằm trong `location` và chuyển một HTTP request. Trong stream, `proxy_pass` nằm trong stream server và chuyển tiếp phiên TCP/UDP tới upstream.

### 3.2. Directive chỉ thuộc HTTP

Các directive sau là những ví dụ thuộc HTTP module, không dùng trong stream server:

- `location`
- `server_name`
- `root`, `alias`, `try_files`
- `proxy_set_header`
- `proxy_cache`, `proxy_cache_key`
- `limit_req_zone`, `limit_req`
- `client_max_body_size`
- `grpc_pass`, `fastcgi_pass`

### 3.3. Directive chỉ thuộc stream

Các directive sau thuộc stream module hoặc module con của stream:

- `proxy_timeout`
- `proxy_responses` (điều chỉnh số datagram upstream mong đợi trong UDP session)
- `proxy_requests` (giới hạn số datagram client trong một UDP session theo cấu hình)
- `ssl_preread`
- `ssl_preread_server_name` (biến do module preread cung cấp)
- `proxy_half_close` (quản lý half-close của TCP stream, khi phiên bản/module hỗ trợ)

Không cố dùng `proxy_read_timeout` của HTTP để thay `proxy_timeout` trong stream; hoặc dùng `client_body_timeout` để điều khiển một UDP session. Hãy chọn directive đúng giao thức và đúng context.

## 4. HTTP server và stream server không phải cùng một loại server

Từ `server` xuất hiện trong cả hai context, nhưng mục tiêu khác nhau.

### 4.1. HTTP server: virtual host

```nginx
http {
    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate /etc/nginx/tls/app/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

        location /api/ {
            proxy_pass http://api_backend;
        }

        location / {
            root /srv/www/app;
        }
    }
}
```

HTTP server có thể được chọn theo địa chỉ/cổng, SNI trong TLS handshake và tên HTTP request. `location` sau đó chọn handler theo URI.

### 4.2. Stream server: listener transport

```nginx
stream {
    upstream postgres_backend {
        server 10.20.0.11:5432;
        server 10.20.0.12:5432;
    }

    server {
        listen 15432;
        proxy_connect_timeout 3s;
        proxy_timeout 1h;
        proxy_pass postgres_backend;
    }
}
```

Stream server lắng nghe cổng TCP 15432 rồi chuyển phiên tới một peer trong `postgres_backend`. Nó không biết request là `SELECT`, `INSERT` hay thao tác SQL nào. Việc xác thực và phân quyền database vẫn do PostgreSQL và hệ thống liên quan đảm nhiệm.

### 4.3. Không có location trong stream

Cấu hình sau không hợp lệ:

```nginx
stream {
    server {
        listen 15432;

        location /admin/ {
            proxy_pass postgres_backend;
        }
    }
}
```

Stream server không nhận HTTP URI để match. Nếu cần phân biệt ứng dụng ở tầng transport, có thể dùng những metadata có thể đọc được và module tương ứng, chẳng hạn SNI preread với TLS ClientHello. Không thể dùng path `/admin/` trong stream để chọn backend khi payload là HTTP/TLS đã mã hóa.

## 5. HTTP upstream và stream upstream

Cả hai context đều có thể khai báo nhóm peer bằng `upstream`, nhưng peer được sử dụng cho loại proxy tương ứng.

### 5.1. HTTP upstream

```nginx
http {
    upstream web_pool {
        server 10.20.0.11:8080;
        server 10.20.0.12:8080;
        keepalive 32;
    }

    server {
        listen 80;
        server_name app.example.test;

        location / {
            proxy_pass http://web_pool;
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
        }
    }
}
```

HTTP upstream có thể phối hợp với các tính năng HTTP như proxy headers, request routing, cache và cơ chế cân bằng tải HTTP. `keepalive 32` trong HTTP upstream cấu hình cache các kết nối upstream idle theo worker; nó không phải giới hạn tổng số kết nối active.

### 5.2. Stream upstream

```nginx
stream {
    upstream tcp_pool {
        server 10.20.0.21:5432;
        server 10.20.0.22:5432;
    }

    server {
        listen 15432;
        proxy_pass tcp_pool;
    }
}
```

Stream upstream chọn peer để phục vụ một TCP session. Nginx chuyển tiếp dữ liệu của phiên đó tới peer được chọn. Nó không chọn lại backend cho từng HTTP request nằm bên trong một TCP session.

### 5.3. Cân bằng tải có ý nghĩa khác nhau theo loại traffic

Với HTTP, một client keep-alive có thể gửi nhiều request và Nginx có thể chọn upstream cho từng request theo cấu hình. Với stream TCP, một phiên kết nối được gắn với peer upstream đã chọn; các byte tiếp theo của cùng phiên tiếp tục đi tới peer đó.

Với UDP, Nginx quản lý datagram theo session và cơ chế timeout/peer selection của stream module. Không nên suy rằng mỗi datagram luôn là một lựa chọn upstream mới độc lập.

Các thuật toán như Round Robin, `least_conn` hoặc hash cần được chọn theo đặc điểm workload và module. Với TCP protocol có state, chuyển tiếp giữa các backend giữa chừng có thể phá phiên; stream proxy không tự di chuyển một TCP session đang hoạt động sang peer khác.

## 6. Modules: HTTP và Stream phải được hỗ trợ riêng

HTTP core thường có sẵn trong các bản Nginx phổ biến, nhưng stream module có thể không được build hoặc cài đặt trong một số package.

Các module stream thường gặp:

| Module | Vai trò |
|---|---|
| `ngx_stream_core_module` | Context stream, listener, upstream và xử lý TCP/UDP |
| `ngx_stream_proxy_module` | Chuyển tiếp TCP/UDP tới upstream |
| `ngx_stream_ssl_module` | TLS termination và TLS tới upstream trong stream |
| `ngx_stream_ssl_preread_module` | Đọc một số thông tin TLS ClientHello như SNI/ALPN mà không kết thúc TLS |

### 6.1. Kiểm tra binary

```bash
nginx -v 2>&1
nginx -V 2>&1
```

Xem build options. Những tùy chọn compile thường gặp:

```text
--with-stream
--with-stream=dynamic
--with-stream_ssl_module
--with-stream_ssl_preread_module
```

Ý nghĩa tổng quát:

- `--with-stream`: build stream module vào binary theo cách static.
- `--with-stream=dynamic`: build stream module dạng dynamic module.
- `--with-stream_ssl_module`: bật khả năng TLS cho stream nếu được hỗ trợ/build phù hợp.
- `--with-stream_ssl_preread_module`: bật module preread TLS ClientHello.

Không phải mọi package đều dùng đúng các tùy chọn này; một số nhà phân phối đóng gói module riêng. Đọc thông tin build/package của đúng binary đang chạy.

### 6.2. Nạp dynamic module

Nếu stream được đóng gói thành dynamic module, Nginx cần nạp module ở **main context**:

```nginx
load_module modules/ngx_stream_module.so;

events {
    worker_connections 1024;
}

stream {
    # stream config
}
```

Đường dẫn module chỉ là ví dụ; vị trí thực tế tùy package và `--modules-path`. Một số bản cài đặt dùng file include riêng để nạp module. Không thêm `load_module` vào trong `http` hoặc `stream`.

Nếu stream module phụ thuộc các module con dynamic, chúng cũng phải được nạp đúng cách theo package. Không tự giả định file `.so` tồn tại chỉ vì tài liệu có ví dụ.

### 6.3. Kiểm tra cú pháp và module

Sau khi xác định module:

```bash
nginx -t
nginx -T
```

- `nginx -t`: kiểm tra cấu hình và nhiều tài nguyên được tham chiếu.
- `nginx -T`: kiểm tra và in cấu hình hiệu lực cùng các file include.

Nếu xuất hiện:

```text
unknown directive "stream"
```

có thể binary chưa hỗ trợ/nạp stream module, hoặc bạn đang dùng một binary khác với binary dự kiến.

Nếu xuất hiện:

```text
"stream" directive is not allowed here
```

hãy kiểm tra vị trí block. `stream` phải là context cấp cao phù hợp, không nằm bên trong `http`.

## 7. Listener và xung đột địa chỉ/cổng

Một listener thuộc về một transport endpoint. HTTP và stream TCP đều dùng TCP socket, nên không thể để hai block độc lập cùng bind một địa chỉ IP và cổng TCP như thể mỗi block sở hữu một listener riêng.

Ví dụ xung đột:

```nginx
http {
    server {
        listen 0.0.0.0:443 ssl;
        server_name app.example.test;
    }
}

stream {
    server {
        listen 0.0.0.0:443;
        proxy_pass tls_backend;
    }
}
```

Cả hai muốn dùng TCP `0.0.0.0:443`. Cấu hình này thường gây lỗi bind khi khởi động/reload hoặc không thể phục vụ như hai listener độc lập.

### 7.1. Cách chọn kiến trúc

| Mục tiêu | Cách triển khai phù hợp |
|---|---|
| Nginx kết thúc HTTPS và route theo Host/URI | Dùng HTTP `server { listen 443 ssl; }` |
| Chuyển tiếp TLS nguyên vẹn tới nhiều TLS backend theo SNI | Dùng stream listener TCP và `ssl_preread` |
| HTTP HTTPS public và TCP database proxy | Dùng listener riêng, ví dụ HTTP 443 và stream TCP 15432 |
| TCP và UDP cùng dùng số port 53 | Có thể cấu hình listener TCP 53 và UDP 53 riêng vì transport protocol khác nhau, nếu hệ điều hành và địa chỉ bind cho phép |
| HTTP trên một IP, stream TCP trên IP khác cùng port | Có thể dùng nếu hai listener bind hai địa chỉ IP cụ thể khác nhau và các địa chỉ đó tồn tại |

### 7.2. HTTP TLS termination và stream TLS passthrough không thể cùng sở hữu một socket

Với HTTP TLS termination, Nginx nhận TLS, giải mã, rồi phân tích HTTP request.

Với stream TLS passthrough, Nginx nhận TCP connection, đọc một phần ClientHello nếu bật preread, rồi chuyển tiếp TLS bytes nguyên vẹn tới backend. Backend mới là nơi kết thúc TLS.

Hai kiến trúc này đòi hỏi quyền sở hữu cùng endpoint khác nhau. Nếu muốn cùng một IP:443 vừa HTTP termination vừa TLS passthrough, phải có một lớp định tuyến/kiến trúc khác được thiết kế rõ ràng; không thể chỉ khai báo cả hai listener cùng bind socket.

## 8. HTTP routing: Nginx hiểu request và response

Ví dụ HTTP reverse proxy:

```nginx
http {
    upstream app_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_pass http://app_backend;
        }

        location /health {
            return 200 "ok\n";
        }
    }
}
```

Nginx HTTP module có thể:

1. Nhận HTTP request.
2. Chọn virtual host theo listener, SNI/Host và quy tắc server name.
3. Chọn location theo URI.
4. Áp dụng auth, rewrite, rate limit hoặc cache.
5. Gửi request tới HTTP upstream.
6. Nhận response, xử lý header/body và trả client.

### 8.1. URI và location

`location /api/` chỉ có ý nghĩa trong HTTP server. Nginx hiểu request path và chọn location theo quy tắc exact/prefix/regex. Stream không có khái niệm path ở tầng transport.

### 8.2. Header và cookie

HTTP proxy có thể dùng:

```nginx
proxy_set_header Host $host;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
```

Các header này được gửi tới HTTP backend. Stream proxy không tạo HTTP header hoặc chỉnh cookie vì nó không diễn giải payload thành HTTP message.

### 8.3. Cache và HTTP status

HTTP module có thể dùng proxy cache, cache key, response status và header như `Cache-Control`. Stream proxy không có HTTP response semantics để áp dụng `proxy_cache`; nếu cần cache dữ liệu ứng dụng TCP, phải dùng thành phần hiểu giao thức đó.

## 9. Stream TCP proxy: chuyển tiếp một phiên mạng

Một stream TCP proxy có thể dùng cho dịch vụ không phải HTTP:

```nginx
stream {
    upstream redis_backend {
        server 10.20.0.31:6379;
    }

    server {
        listen 127.0.0.1:16379;
        proxy_connect_timeout 3s;
        proxy_timeout 1h;
        proxy_pass redis_backend;
    }
}
```

Client kết nối tới Nginx ở cổng 16379. Nginx kết nối tới Redis backend và chuyển tiếp byte trong phiên TCP.

### 9.1. Một TCP session gắn với một upstream peer

Khi Nginx chọn backend cho phiên, dữ liệu của phiên đó tiếp tục được chuyển tiếp tới peer đã chọn. Nginx không phân tích từng Redis command để chọn backend theo command, cũng không chuyển một phiên TCP đang mở giữa các peer khi tải thay đổi.

Nếu cần routing theo câu lệnh Redis, query SQL hoặc message nghiệp vụ, cần một proxy chuyên hiểu giao thức hoặc một tầng ứng dụng có chức năng đó.

### 9.2. Client IP và Proxy Protocol

Backend thường chỉ thấy địa chỉ IP của Nginx nếu kết nối được proxy qua TCP thông thường. Nếu cần truyền thông tin client gốc, có thể cân nhắc Proxy Protocol khi cả Nginx và backend đều hỗ trợ và đã cấu hình tin cậy.

Ví dụ:

```nginx
stream {
    server {
        listen 15432;
        proxy_pass database_backend;
        proxy_protocol on;
    }
}
```

Directive `proxy_protocol on;` khiến Nginx gửi Proxy Protocol header tới upstream. Backend phải được cấu hình để đọc định dạng này; nếu không, nó có thể coi header đó là dữ liệu ứng dụng và làm hỏng giao thức.

Proxy Protocol không phải HTTP `X-Forwarded-For`. Nó được gửi ở tầng kết nối trước dữ liệu ứng dụng. Không bật tùy tiện khi backend không hỗ trợ.

### 9.3. Half-close và phiên TCP

Một phía TCP có thể đóng chiều gửi trong khi vẫn nhận dữ liệu ở chiều còn lại (half-close). Với một số giao thức, hành vi này quan trọng. Stream proxy có directive `proxy_half_close` ở những phiên bản hỗ trợ để điều khiển việc giữ nửa kết nối.

Không bật/tắt theo cảm tính; hãy xác định giao thức backend, phiên bản Nginx và hành vi khi client gửi FIN. Một proxy cắt nửa kết nối sai thời điểm có thể làm ứng dụng mất response cuối hoặc giữ session quá lâu.

## 10. Stream UDP proxy: datagram và session timeout

UDP không có handshake như TCP. Nginx stream module có thể nhận datagram và chuyển tiếp tới UDP upstream:

```nginx
stream {
    upstream dns_backend {
        server 127.0.0.1:5353;
    }

    server {
        listen 127.0.0.1:15353 udp;

        proxy_timeout 5s;
        proxy_responses 1;
        proxy_pass dns_backend;
    }
}
```

Ví dụ giả định backend DNS lab nhận truy vấn tại UDP 5353. Client gửi DNS query tới Nginx UDP 15353; Nginx chuyển tiếp tới backend.

### 10.1. Tham số udp trong listen

`listen 127.0.0.1:15353 udp;` khai báo listener UDP. Nếu bỏ `udp`, stream listener mặc định là TCP. TCP và UDP là hai transport khác nhau, vì vậy cùng số port có thể tồn tại hai socket riêng nếu bind address/port được hệ điều hành cho phép.

### 10.2. UDP session không phải TCP connection

Nginx quản lý session để liên kết datagram client với hoạt động upstream và thời gian sống. `proxy_timeout` trong stream điều khiển thời gian inactivity giữa các thao tác đọc/ghi liên tiếp; nó không phải thời hạn tuyệt đối của mọi truy vấn.

`proxy_responses 1;` minh họa trường hợp một datagram request mong đợi một response datagram. Không áp dụng giá trị này cho mọi giao thức UDP: một số giao thức trả nhiều datagrams, không trả lời hoặc có cơ chế session riêng.

### 10.3. UDP có giới hạn vận hành riêng

Khi dùng UDP proxy, xem xét:

- Datagram có thể mất, lặp hoặc đến sai thứ tự.
- Kích thước datagram và giới hạn MTU/path fragmentation.
- Số session đồng thời và thời gian giữ session.
- Số response mong đợi theo giao thức.
- Rate limiting/anti-abuse ở mạng hoặc ứng dụng.
- Cơ chế retransmission nếu ứng dụng yêu cầu; Nginx không biến UDP thành giao thức tin cậy như TCP.

## 11. TLS trong HTTP và stream

TLS có thể được xử lý ở cả hai context, nhưng hành vi sau khi TLS được giải mã khác nhau.

### 11.1. HTTP TLS termination

```nginx
http {
    server {
        listen 443 ssl;
        http2 on;
        server_name app.example.test;

        ssl_certificate /etc/nginx/tls/app/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

        location /api/ {
            proxy_pass http://api_backend;
        }
    }
}
```

HTTP module kết thúc TLS, sau đó phân tích HTTP request. Nginx có thể chọn certificate theo SNI, đọc Host, route theo URI, xử lý cookie/header và proxy tới backend.

### 11.2. Stream TLS passthrough bằng ssl_preread

Nếu cần chuyển TLS handshake nguyên vẹn tới backend, có thể dùng stream và module preread:

```nginx
stream {
    map $ssl_preread_server_name $tls_backend {
        app.example.test   127.0.0.1:9443;
        api.example.test   127.0.0.1:9543;
        default            127.0.0.1:9643;
    }

    server {
        listen 443;
        ssl_preread on;
        proxy_pass $tls_backend;
    }
}
```

Nginx stream đọc thông tin có thể quan sát trong TLS ClientHello, như SNI, rồi chọn upstream. TLS handshake tiếp tục tới backend; backend mới gửi certificate cho client.

**Nginx stream không giải mã HTTP trong mô hình này.** Nó không thể chọn `/api/` hay `/admin/`, không đọc cookie và không áp dụng HTTP cache. Nếu client không gửi SNI hoặc SNI bị che bởi cơ chế như Encrypted ClientHello trong một môi trường tương thích, việc định tuyến dựa vào SNI có thể không có thông tin như mong đợi.

### 11.3. Stream TLS termination

Stream module cũng có thể kết thúc TLS nếu build hỗ trợ:

```nginx
stream {
    server {
        listen 8443 ssl;

        ssl_certificate /etc/nginx/tls/tcp-service/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/tcp-service/privkey.pem;

        proxy_pass 127.0.0.1:9001;
    }
}
```

Trong trường hợp này, stream module xử lý TLS ở listener rồi chuyển dữ liệu ứng dụng đã giải mã tới upstream TCP. Nó vẫn không tự phân tích HTTP request. Nếu upstream là một HTTP server, server đó sẽ nhận dữ liệu HTTP plaintext trên port nội bộ.

### 11.4. So sánh ba cách xử lý TLS

| Kiến trúc | Ai kết thúc TLS? | Nginx đọc được gì? | Backend nhận gì? |
|---|---|---|---|
| HTTP `listen 443 ssl` | HTTP module Nginx | HTTP request sau giải mã, Host, URI, headers | HTTP request qua upstream |
| Stream `listen 443` + `ssl_preread on` | Backend phía sau | Một số thông tin ClientHello như SNI/ALPN | TLS handshake/bytes nguyên vẹn |
| Stream `listen 8443 ssl` | Stream module Nginx | TLS session và dữ liệu TCP đã giải mã, nhưng không parse HTTP | Payload ứng dụng plaintext qua TCP |

### 11.5. SNI trong HTTP khác SNI preread trong stream

Trong HTTP TLS termination, Nginx chọn TLS virtual server/certificate và sau đó xử lý HTTP Host/URI. Trong stream preread, SNI chỉ là metadata dùng để chọn một upstream TCP; stream không tạo HTTP virtual host.

Không nhầm biến `$ssl_server_name` của HTTP SSL module với `$ssl_preread_server_name` của stream preread module. Chúng thuộc các module/context khác nhau và có thời điểm sử dụng khác nhau.

## 12. Timeout và logging ở hai context

Timeout HTTP và stream phản ánh các đơn vị hoạt động khác nhau.

| Tình huống | HTTP | Stream |
|---|---|---|
| Thiết lập upstream connection | `proxy_connect_timeout` | `proxy_connect_timeout` |
| Đọc response upstream | `proxy_read_timeout` | Không dùng directive HTTP này; dùng `proxy_timeout` |
| Ghi request tới upstream | `proxy_send_timeout` | Không dùng directive HTTP này; dùng `proxy_timeout` |
| Client gửi request header/body | `client_header_timeout`, `client_body_timeout` | Không có HTTP header/body |
| Giữ client keep-alive | `keepalive_timeout` | Không phải HTTP keep-alive; session TCP/UDP theo transport |
| Log | HTTP request log | Stream session log |

### 12.1. HTTP timeout

Ví dụ:

```nginx
http {
    server {
        client_header_timeout 10s;
        client_body_timeout 30s;
        send_timeout 30s;

        location /api/ {
            proxy_connect_timeout 3s;
            proxy_send_timeout 30s;
            proxy_read_timeout 60s;
            proxy_pass http://api_backend;
        }
    }
}
```

Các timeout đọc/gửi thường đo khoảng thời gian giữa các lần I/O liên tiếp, không phải tổng thời gian tuyệt đối cho toàn request. Ví dụ backend gửi dữ liệu liên tục trong giới hạn timeout có thể tạo response kéo dài hơn 60 giây.

### 12.2. Stream timeout

```nginx
stream {
    server {
        listen 15432;
        proxy_connect_timeout 3s;
        proxy_timeout 1h;
        proxy_pass tcp_backend;
    }
}
```

`proxy_timeout` điều khiển thời gian giữa các thao tác đọc/ghi liên tiếp trong phiên stream. Nó thường được dùng để quản lý thời gian inactivity cho TCP/UDP proxy. Một TCP session có dữ liệu đều đặn có thể kéo dài lâu hơn giá trị timeout tính từ lúc bắt đầu.

### 12.3. HTTP access log

```nginx
http {
    log_format http_trace
        'client=$remote_addr '
        'protocol="$server_protocol" '
        'host="$host" '
        'request="$request" '
        'status=$status '
        'request_time=$request_time '
        'upstream="$upstream_addr"';

    access_log /var/log/nginx/http-access.log http_trace;
}
```

HTTP log có thể ghi method, URI, Host, status, request time và upstream peer. Những dữ liệu này chỉ có vì HTTP module phân tích request.

### 12.4. Stream access log

```nginx
stream {
    log_format stream_trace
        'client=$remote_addr '
        'protocol=$protocol '
        'status=$status '
        'sent=$bytes_sent '
        'received=$bytes_received '
        'session_time=$session_time '
        'upstream="$upstream_addr"';

    access_log /var/log/nginx/stream-access.log stream_trace;
}
```

Stream log ghi thông tin phiên như protocol TCP/UDP, byte gửi/nhận, thời lượng và upstream peer. Nó không có HTTP URI hoặc HTTP response status semantics.

### 12.5. Không dùng log HTTP để kết luận mọi stream session

Nếu một TCP client mở database connection và giữ 30 phút, sẽ không có một HTTP access log cho từng SQL statement vì Nginx stream không parse SQL. Stream access log thường ghi theo phiên, tùy thời điểm phiên kết thúc và cấu hình log.

## 13. Cân bằng tải và health checking

Cả HTTP và stream đều hỗ trợ upstream groups, nhưng cách hiểu traffic khác nhau.

### 13.1. HTTP load balancing

HTTP proxy có thể chọn peer cho từng request. Một client keep-alive có thể gửi nhiều request qua cùng connection client; các request đó không nhất thiết phải đến cùng upstream nếu không có affinity/policy khác.

### 13.2. Stream load balancing

Stream TCP proxy chọn peer cho session. Một TCP session có state; các byte trong cùng phiên phải đến cùng backend để giao thức hoạt động đúng. Nếu backend bị lỗi giữa phiên, Nginx không thể chuyển phần còn lại của cùng session sang một peer khác và giả định ứng dụng tiếp tục bình thường.

### 13.3. Passive health/failure detection

Cấu hình peer có thể dùng tham số như:

```nginx
stream {
    upstream tcp_pool {
        server 10.20.0.11:5432 max_fails=2 fail_timeout=10s;
        server 10.20.0.12:5432 max_fails=2 fail_timeout=10s;
    }
}
```

Đây là cơ chế dựa trên kết quả giao tiếp upstream theo cách module xác định; không phải active health probe gửi định kỳ. Với nhóm chỉ có một peer, cơ chế đánh dấu peer lỗi có giới hạn và không tạo ra backend dự phòng.

Active health checks của một số sản phẩm/module thương mại hoặc controller không tự có chỉ vì khai báo `upstream`. Cần xác minh tính năng và phiên bản cụ thể.

### 13.4. UDP và cân bằng tải

UDP không có connection state ở tầng transport, nhưng Nginx stream vẫn quản lý session để xử lý datagram. Việc phân phối query, số response, thời gian inactivity và source port có thể ảnh hưởng session mapping. Hãy thử đúng đặc tính giao thức UDP, không áp dụng suy luận của HTTP request hoặc TCP connection một cách máy móc.

## 14. Những mẫu cấu hình sai context thường gặp

### 14.1. Đặt location trong stream

Sai:

```nginx
stream {
    server {
        listen 9000;
        location / {
            proxy_pass backend;
        }
    }
}
```

Lý do: stream server không parse HTTP URI.

Sửa: nếu backend là HTTP, đặt listener trong `http` và dùng `location`; nếu backend là TCP protocol, bỏ location và dùng stream `proxy_pass`.

### 14.2. Đặt proxy_set_header trong stream

Sai:

```nginx
stream {
    server {
        listen 15432;
        proxy_set_header Host $host;
        proxy_pass tcp_backend;
    }
}
```

Lý do: `proxy_set_header` thuộc HTTP proxy module. Stream không tạo HTTP request header.

Sửa: nếu cần chuyển tiếp metadata client cho TCP backend, đánh giá Proxy Protocol hoặc một cơ chế ở tầng ứng dụng được backend hỗ trợ.

### 14.3. Đặt proxy_timeout trong HTTP location

Sai:

```nginx
http {
    server {
        location /api/ {
            proxy_timeout 1h;
            proxy_pass http://api_backend;
        }
    }
}
```

Lý do: `proxy_timeout` là directive của stream proxy module. HTTP proxy dùng những directive như `proxy_connect_timeout`, `proxy_send_timeout` và `proxy_read_timeout`.

### 14.4. Dùng grpc_pass trong stream

Sai:

```nginx
stream {
    server {
        listen 50051;
        grpc_pass grpc_backend;
    }
}
```

Lý do: `grpc_pass` thuộc HTTP gRPC module và xử lý gRPC request trong HTTP context. Nếu muốn TCP pass-through cho một cổng gRPC, stream có thể chuyển tiếp TCP session tới gRPC server, nhưng không hiểu method, metadata hoặc gRPC status.

### 14.5. Đặt stream trong http

Sai:

```nginx
http {
    stream {
        server {
            listen 5432;
            proxy_pass database_backend;
        }
    }
}
```

Lý do: `stream` là context cấp cao, không được lồng trong `http`.

### 14.6. Dùng HTTP upstream trong stream

Không dùng tên upstream chỉ vì nó được khai báo ở context khác. Hãy khai báo peer group trong đúng context:

```nginx
http {
    upstream web_pool {
        server 127.0.0.1:9000;
    }
}

stream {
    upstream tcp_pool {
        server 127.0.0.1:9001;
    }
}
```

Dù cú pháp `upstream` tương tự, đây là hai nhóm dành cho hai module proxy khác nhau. Không dựa vào việc trùng tên để chia sẻ group giữa context.

## 15. Lab: HTTP server và TCP stream proxy chạy song song

Lab này tạo hai listener khác nhau để quan sát ranh giới giữa hai context:

- HTTP frontend: `127.0.0.1:18080`.
- TCP backend echo: `127.0.0.1:19001`.
- Stream TCP frontend: `127.0.0.1:19002`.
- HTTP server trả nội dung text theo URI.
- Stream proxy chuyển tiếp byte tới TCP echo backend.

**Yêu cầu:** môi trường Linux thử nghiệm có Nginx build hỗ trợ stream module, curl, netcat và socat. Các cổng chỉ bind loopback. Không dùng config/PID/certificate hoặc cổng production.

### 15.1. Chuẩn bị thư mục

```bash
mkdir -p /tmp/nginx-context-lab/logs
```

Kiểm tra module:

```bash
nginx -V 2>&1
```

Nếu stream module không có, cài đúng package/module theo bản phân phối hoặc sử dụng binary có hỗ trợ. Không tự thêm đường dẫn dynamic module đoán mò.

### 15.2. Khởi động TCP echo backend

Trong terminal lab:

```bash
socat -v TCP-LISTEN:19001,bind=127.0.0.1,reuseaddr,fork EXEC:/bin/cat
```

Backend này nhận TCP connection và echo dữ liệu. Nếu môi trường không có socat, dùng một TCP echo server tương đương. Backend chỉ nghe loopback và phục vụ lab.

### 15.3. Cấu hình Nginx đầy đủ

Lưu file `/tmp/nginx-context-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-context-lab/nginx.pid;
error_log /tmp/nginx-context-lab/logs/error.log notice;

events {
    worker_connections 512;
}

http {
    log_format http_lab
        'HTTP protocol="$server_protocol" '
        'host="$host" request="$request" '
        'status=$status time=$request_time';

    access_log /tmp/nginx-context-lab/logs/http-access.log http_lab;

    server {
        listen 127.0.0.1:18080;
        server_name localhost;

        default_type text/plain;

        location / {
            return 200 "HTTP context: uri=$request_uri\n";
        }
    }
}

stream {
    log_format stream_lab
        'STREAM client=$remote_addr '
        'protocol=$protocol status=$status '
        'sent=$bytes_sent received=$bytes_received '
        'duration=$session_time upstream="$upstream_addr"';

    access_log /tmp/nginx-context-lab/logs/stream-access.log stream_lab;

    upstream tcp_echo_backend {
        server 127.0.0.1:19001;
    }

    server {
        listen 127.0.0.1:19002;
        proxy_connect_timeout 3s;
        proxy_timeout 30s;
        proxy_pass tcp_echo_backend;
    }
}
```

Cấu hình thể hiện:

- `http` và `stream` là hai block ngang hàng.
- HTTP có `server_name` và `location`.
- Stream có `upstream`, `listen`, `proxy_pass`, `proxy_timeout`.
- Hai listener dùng cổng khác nhau nên không tranh cùng TCP socket.
- Hai access log ghi dữ liệu theo mô hình riêng.

Nếu Nginx phiên bản/package yêu cầu nạp stream dynamic module, thêm đúng `load_module` tại đầu file main context theo đường dẫn thực tế. Không đặt dòng này bên trong `http` hoặc `stream`.

### 15.4. Kiểm tra và khởi động Nginx

```bash
nginx -t \
  -c /tmp/nginx-context-lab/nginx.conf \
  -p /tmp/nginx-context-lab/
```

Nếu kiểm tra thành công và cổng còn trống:

```bash
nginx \
  -c /tmp/nginx-context-lab/nginx.conf \
  -p /tmp/nginx-context-lab/
```

`nginx -t` chỉ kiểm tra cấu hình, không khởi động instance. Dùng đúng `-c` và `-p` khi kiểm tra/reload/stop để tránh tác động tới Nginx khác.

### 15.5. Thử HTTP listener

```bash
curl -i http://127.0.0.1:18080/hello?name=nginx
```

Kết quả mong đợi là HTTP response có body tương tự:

```text
HTTP context: uri=/hello?name=nginx
```

Nginx đã parse URI và trả nội dung theo HTTP request. Thử thêm một path khác:

```bash
curl -i http://127.0.0.1:18080/api/items
```

Nó vẫn vào location `/` vì lab chỉ khai báo một location. Điểm quan sát là HTTP module có thể đọc URI; stream proxy không làm việc này.

### 15.6. Thử TCP stream listener

Mở một terminal khác:

```bash
nc 127.0.0.1 19002
```

Nhập một dòng như:

```text
hello over tcp
```

Backend echo sẽ trả dữ liệu về qua Nginx. Kết nối đi theo đường:

```text
nc client → Nginx stream :19002 → TCP echo :19001
```

Nginx không phân tích dòng text, không tạo HTTP response và không có URI. Nó chỉ chuyển byte hai chiều.

Nếu netcat của hệ thống có cú pháp khác, dùng client TCP tương đương. Nếu không có response, kiểm tra backend socat, cổng listener, error log và firewall local.

### 15.7. Đọc hai loại log

```bash
tail -n 20 /tmp/nginx-context-lab/logs/http-access.log
tail -n 20 /tmp/nginx-context-lab/logs/stream-access.log
```

HTTP log có request URI và HTTP status. Stream log có protocol, bytes, session duration và upstream peer. Một TCP echo session không sinh ra HTTP access log vì không đi qua HTTP listener.

### 15.8. Thử lỗi thiếu stream module

Trong bản sao cấu hình lab, nếu bỏ nạp module dynamic hoặc dùng binary không hỗ trợ stream, directive `stream` có thể bị báo unknown. Khôi phục module đúng rồi chạy lại `nginx -t`.

Không thử bằng cách chỉnh file production hoặc dừng service đang phục vụ. Mục tiêu là nhận biết lỗi build/module, không gây outage.

### 15.9. Dừng lab

Dừng đúng instance lab:

```bash
nginx -s quit \
  -c /tmp/nginx-context-lab/nginx.conf \
  -p /tmp/nginx-context-lab/
```

Sau khi xác nhận Nginx lab đã dừng, kết thúc tiến trình socat của lab. Chỉ dọn thư mục thử nghiệm sau khi xác minh không còn process dùng file/log/PID đó.

## 16. Lab mở rộng: UDP listener và DNS proxy

Lab này minh họa cấu hình stream UDP; cần một DNS backend thử nghiệm đang nghe UDP port 5353 trên loopback.

### 16.1. Cấu hình UDP stream

Thêm trong context `stream`:

```nginx
upstream dns_udp_backend {
    server 127.0.0.1:5353;
}

server {
    listen 127.0.0.1:15353 udp;
    proxy_timeout 5s;
    proxy_responses 1;
    proxy_pass dns_udp_backend;
}
```

`proxy_responses 1;` chỉ phù hợp nếu mỗi query UDP dự kiến một response datagram. Nếu backend hoặc giao thức có số datagram khác, điều chỉnh theo contract. Không dùng cấu hình này cho DNS TCP; DNS TCP cần một listener TCP riêng.

### 16.2. Gửi truy vấn DNS thử nghiệm

Nếu có `dig` và backend lab trả lời trên UDP 5353:

```bash
dig @127.0.0.1 -p 15353 example.test A
```

Nginx nhận UDP datagram ở 15353, chuyển tới backend 5353 và trả response về client. Nếu query timeout, kiểm tra backend UDP, port, firewall và session timeout.

### 16.3. UDP và TCP DNS là hai listener riêng

DNS thường hỗ trợ cả UDP và TCP port 53. Một hệ thống proxy có thể cần cấu hình cả hai transport:

```nginx
stream {
    upstream dns_tcp_backend {
        server 127.0.0.1:5353;
    }

    upstream dns_udp_backend {
        server 127.0.0.1:5353;
    }

    server {
        listen 127.0.0.1:15353;
        proxy_pass dns_tcp_backend;
    }

    server {
        listen 127.0.0.1:15353 udp;
        proxy_timeout 5s;
        proxy_responses 1;
        proxy_pass dns_udp_backend;
    }
}
```

Cùng số port 15353 có thể được dùng cho TCP và UDP vì đây là hai transport socket khác nhau, nếu hệ điều hành và địa chỉ bind cho phép. Cần kiểm thử cả hai bằng client tương ứng.

## 17. Chẩn đoán lỗi theo context

### 17.1. Nginx không khởi động vì unknown directive

Ví dụ:

```text
unknown directive "stream"
```

Kiểm tra:

1. Binary đang chạy có stream module không?
2. Stream module là static hay dynamic?
3. Nếu dynamic, `load_module` đã đặt ở main context chưa?
4. Đường dẫn module có đúng package không?
5. Service đang chạy có dùng binary/config khác với lệnh kiểm tra không?

### 17.2. Directive không được phép ở context hiện tại

Ví dụ:

```text
"location" directive is not allowed here
```

Hoặc:

```text
"proxy_set_header" directive is not allowed here
```

Đọc lại cây context. Đừng di chuyển directive theo tên gọi; xác định module và mục tiêu protocol trước.

### 17.3. Bind() failed / address already in use

Ví dụ:

```text
bind() to 0.0.0.0:443 failed (98: Address already in use)
```

Kiểm tra:

- HTTP và stream TCP có cùng bind địa chỉ/cổng không?
- Một Nginx instance khác hoặc service khác đang dùng listener?
- Có nhiều server block khai báo trùng listener không?
- IPv4 và IPv6 có cấu hình khác nhau không?
- Listener UDP có bị trùng với một service UDP khác không?

Không giải quyết bằng cách đổi ngẫu nhiên port production; trước hết xác định ai sở hữu socket và kiến trúc cần HTTP termination hay TCP passthrough.

### 17.4. HTTP request gửi vào stream TCP port

Nếu dùng browser hoặc curl HTTP tới một TCP stream proxy của PostgreSQL/Redis, Nginx stream vẫn chuyển byte tới backend. Backend có thể trả lỗi giao thức hoặc đóng kết nối.

Đây không nhất thiết là lỗi stream module. Client đã nói sai protocol so với dịch vụ đích.

### 17.5. TCP client không kết nối được upstream

Kiểm tra:

- Backend có listen đúng IP/port?
- Nginx có route/firewall tới backend?
- Upstream hostname có phân giải được?
- Timeout connect và trạng thái peer?
- Backend có yêu cầu TLS hoặc handshake riêng?
- Stream access/error log có ghi peer nào?

### 17.6. UDP query không có response

Kiểm tra:

- Listener có tham số `udp`?
- Backend có thực sự nhận UDP hay chỉ TCP?
- `proxy_responses` có phù hợp số response?
- `proxy_timeout` có quá ngắn?
- Firewall/NAT có cho phép datagram hai chiều?
- Datagram có bị fragment/drop do MTU?
- DNS query có được gửi đúng port và đúng format?

### 17.7. TLS SNI passthrough chọn sai backend

Kiểm tra:

- Client có gửi SNI không?
- `ssl_preread on;` có được bật trong stream server?
- Module `ngx_stream_ssl_preread_module` có sẵn không?
- `map` có đúng context và default mapping không?
- SNI có khớp chính xác các key trong map?
- Backend được chọn có thể hoàn tất TLS và certificate có đúng hostname?

Nếu TLS đã được kết thúc tại CDN/LB trước Nginx stream, Nginx sẽ không nhận ClientHello gốc như một TLS passthrough endpoint.

## 18. Bảo mật và vận hành

### 18.1. Giới hạn bề mặt mạng

Stream proxy có thể mở một cổng TCP/UDP cho dịch vụ vốn chỉ nên truy cập nội bộ. Vì stream không hiểu user/session ở tầng ứng dụng, cần giới hạn bằng:

- Bind đúng địa chỉ IP cần thiết.
- Firewall/security group/network policy.
- mTLS/TLS khi phù hợp với giao thức và module.
- Authentication/authorization tại backend.
- Connection/rate controls phù hợp.
- Log, metrics và cảnh báo bất thường.

Không để database port lộ ra Internet chỉ vì Nginx có thể proxy TCP.

### 18.2. TLS passthrough không có nghĩa Nginx xác minh backend

Trong TLS passthrough, Nginx stream không kết thúc TLS và thường không xác minh certificate của backend. Client TLS kết nối xuyên qua Nginx tới backend, rồi client xác minh certificate do backend gửi.

Nếu Nginx stream tự kết thúc TLS và mở một TLS connection khác tới upstream, cần cấu hình TLS client-side verification riêng theo stream SSL module. Đừng nhầm passthrough với TLS termination hoặc TLS re-encryption.

### 18.3. Không chuyển HTTP header thành identity trong stream

Stream không parse HTTP header. Nếu backend cần client IP, có thể dùng Proxy Protocol khi cả hai bên hỗ trợ. Nếu cần user identity hoặc tenant, phải lấy từ cơ chế xác thực ở tầng ứng dụng/tầng tin cậy và thiết kế một contract rõ ràng; IP hoặc SNI không thay thế authorization.

### 18.4. Quản lý timeout và session dài

Một TCP session database có thể tồn tại hàng giờ; một UDP session DNS có thể chỉ cần vài giây. Chọn timeout theo đặc điểm giao thức, không dùng cùng một giá trị cho mọi stream.

Với kết nối dài, cần xem xét draining khi deploy, giới hạn session đồng thời và hành vi khi backend đóng kết nối. Stream proxy không thể di chuyển một phiên TCP đang hoạt động sang backend khác.

### 18.5. Bảo vệ log

HTTP log có thể chứa URI, query string, Host, client IP. Stream log có thể chứa IP, port, peer, số byte và thời gian phiên. Không log payload TCP/UDP tùy tiện; dữ liệu có thể chứa thông tin nhạy cảm hoặc bí mật ứng dụng.

## 19. Bảng chọn context theo nhu cầu

| Nhu cầu | Context phù hợp | Directive/cơ chế thường dùng |
|---|---|---|
| Phục vụ HTML/CSS/JS | `http` | `root`, `try_files`, `location` |
| Reverse proxy REST/HTTP API | `http` | `proxy_pass`, `proxy_set_header` |
| HTTPS virtual host theo domain | `http` | `listen 443 ssl`, `server_name`, certificate |
| gRPC reverse proxy | `http` | `grpc_pass`, HTTP/2, grpc SSL directives |
| HTTP cache | `http` | `proxy_cache`, cache key |
| HTTP rate limiting | `http` | `limit_req`, `limit_conn` |
| TCP database proxy | `stream` | `listen`, `proxy_pass`, stream upstream |
| TCP TLS passthrough theo SNI | `stream` | `ssl_preread`, `map`, `proxy_pass` |
| UDP DNS proxy | `stream` | `listen ... udp`, `proxy_pass`, `proxy_responses` |
| TLS termination cho raw TCP service | `stream` | stream `listen ... ssl`, stream SSL module |
| HTTP WebSocket | `http` | HTTP Upgrade headers và proxy |
| SSH TCP passthrough | `stream` | TCP `listen` và `proxy_pass` |
| Syslog UDP/TCP | `stream` | TCP/UDP listener và upstream |

## 20. Bài tập vận dụng có đáp án

### Bài 1. Vì sao không có location trong stream?

Một người cấu hình:

```nginx
stream {
    server {
        listen 9000;
        location /api/ {
            proxy_pass api_backend;
        }
    }
}
```

Vì sao Nginx từ chối?

**Đáp án:** Stream server xử lý TCP/UDP session, không parse HTTP URI. `location` thuộc HTTP server. Nếu đây là API HTTP, chuyển cấu hình vào `http`; nếu là TCP protocol, dùng stream `proxy_pass` trực tiếp.

### Bài 2. Cùng tên proxy_pass

`proxy_pass http://web_pool;` và `proxy_pass db_pool;` có giống nhau không?

**Đáp án:** Không. Directive cùng tên nhưng module/context khác. Trong HTTP location, nó proxy HTTP request; trong stream server, nó chuyển tiếp TCP/UDP session.

### Bài 3. Chuyển tiếp PostgreSQL

Muốn client kết nối database qua Nginx mà Nginx không phân tích SQL, chọn context nào?

**Đáp án:** `stream`, vì PostgreSQL dùng TCP protocol. Backend vẫn chịu trách nhiệm xác thực và phân quyền SQL.

### Bài 4. Chọn backend theo URI

Muốn `/api/` tới API backend và `/static/` tới file server, chọn context nào?

**Đáp án:** `http`, vì cần đọc HTTP URI và chọn location.

### Bài 5. Cùng port 443

Có thể khai báo một HTTP server `listen 0.0.0.0:443 ssl;` và một stream TCP server `listen 0.0.0.0:443;` để cả hai cùng nhận kết nối trên cùng IP không?

**Đáp án:** Không như hai listener độc lập thông thường. Cả hai muốn bind cùng TCP socket. Phải chọn HTTP TLS termination hoặc stream passthrough cho endpoint đó, hoặc thiết kế địa chỉ/IP/cổng riêng.

### Bài 6. TCP và UDP cùng port

Có thể dùng TCP 53 và UDP 53 trên cùng địa chỉ không?

**Đáp án:** Có thể, vì TCP và UDP là hai transport socket khác nhau, nếu hệ điều hành và ứng dụng cho phép. Trong Nginx stream, khai báo listener TCP và listener có tham số `udp` riêng.

### Bài 7. SNI passthrough

Nginx stream bật `ssl_preread on;` và route theo `$ssl_preread_server_name`. Nginx có gửi certificate cho client không?

**Đáp án:** Không trong mô hình passthrough. Nginx chỉ đọc metadata ClientHello để chọn upstream; backend TLS mới gửi certificate và kết thúc handshake.

### Bài 8. SNI và HTTP path

Có thể dùng stream preread để route `/admin/` sang backend admin không?

**Đáp án:** Không. URI nằm trong HTTP request sau TLS handshake; stream preread chỉ đọc được một số thông tin ClientHello như SNI/ALPN. Muốn route theo URI, phải kết thúc TLS và dùng HTTP context.

### Bài 9. TLS frontend và plaintext backend

Browser HTTPS tới Nginx HTTP, Nginx proxy HTTP plaintext tới backend. Đây có phải stream không?

**Đáp án:** Không. Đây là HTTP TLS termination và HTTP reverse proxy. Scheme `proxy_pass http://...` nằm trong HTTP context.

### Bài 10. Thiếu stream module

`nginx -t` báo `unknown directive "stream"`. Có nên đặt stream block vào trong http để sửa không?

**Đáp án:** Không. Kiểm tra binary/package và nạp hoặc cài stream module đúng cách. Stream là context cấp cao, không được lồng trong http.

### Bài 11. Dùng proxy_set_header trong stream

Backend TCP cần biết client IP. Có thể thêm `proxy_set_header X-Forwarded-For ...;` trong stream không?

**Đáp án:** Không. Stream không tạo HTTP headers. Nếu backend hỗ trợ, dùng Proxy Protocol; hoặc dùng cơ chế metadata ở tầng ứng dụng được thiết kế riêng.

### Bài 12. Timeout nào dùng cho TCP session?

Một database TCP session idle bị đóng sau một khoảng không có dữ liệu. Directive stream nào cần xem?

**Đáp án:** `proxy_timeout`, cùng timeout của OS/firewall/backend. `proxy_read_timeout` là directive HTTP proxy, không dùng trong stream.

### Bài 13. UDP không trả response

Một DNS UDP listener dùng `proxy_responses 1;` nhưng backend không trả lời. Điều gì cần xem?

**Đáp án:** Backend, port, firewall, timeout và liệu một response có đúng với giao thức. `proxy_responses` không tạo response và không sửa lỗi backend.

### Bài 14. Cân bằng tải TCP

Một TCP session đã kết nối tới peer A. Khi peer B khỏe hơn, Nginx có thể chuyển phần byte tiếp theo sang B không?

**Đáp án:** Không. Một phiên TCP phải duy trì trạng thái cùng peer. Muốn đổi backend cần kết thúc/reconnect hoặc dùng một tầng giao thức/ứng dụng hỗ trợ di chuyển phiên.

### Bài 15. HTTP 200 trong stream log

Một stream session được log status thành công. Có thể kết luận ứng dụng TCP bên trong đã xử lý nghiệp vụ thành công không?

**Đáp án:** Không. Stream log phản ánh trạng thái phiên proxy ở tầng transport. Nginx không hiểu protocol nghiệp vụ; cần metrics/log của backend.

### Bài 16. gRPC trong stream

Muốn proxy gRPC mà không terminate TLS, có thể dùng stream TCP passthrough không?

**Đáp án:** Có thể chuyển tiếp TCP/TLS tới gRPC server, nhưng Nginx stream không hiểu service/method, metadata hay gRPC status. Nếu cần gRPC-aware routing, dùng HTTP context với `grpc_pass`.

## 21. Checklist trước khi viết cấu hình

- [ ] Đã xác định traffic là HTTP/HTTPS/gRPC hay TCP/UDP protocol khác.
- [ ] Đã xác định cần đọc URI/header hay chỉ cần chuyển tiếp transport session.
- [ ] Đã đặt `http` và `stream` thành các context ngang hàng trong main.
- [ ] Đã kiểm tra binary/package có stream module và module con cần thiết.
- [ ] Nếu dynamic module, `load_module` nằm trong main context và path đúng.
- [ ] HTTP virtual hosts dùng `server_name`/ `location` đúng; stream servers dùng listener và proxy phù hợp.
- [ ] Không đặt `location`, `proxy_set_header`, `proxy_cache` trong stream.
- [ ] Không đặt `grpc_pass`, `proxy_read_timeout` hoặc HTTP directives vào stream.
- [ ] HTTP upstream và stream upstream được khai báo trong đúng context.
- [ ] Không để HTTP và stream TCP cùng bind một địa chỉ/cổng.
- [ ] TCP listener không bị nhầm thành UDP; UDP listener có tham số `udp`.
- [ ] Đã chọn rõ TLS termination, stream TLS termination hay TLS passthrough.
- [ ] Nếu route theo SNI, module preread có sẵn và default mapping được xử lý.
- [ ] Đã đặt timeout theo HTTP request hoặc stream session đúng loại.
- [ ] Đã kiểm tra health/failover và ảnh hưởng của stateful TCP session.
- [ ] Logging phản ánh đúng request HTTP hoặc stream session, không nhầm hai loại status.
- [ ] Đã giới hạn network exposure và bảo vệ backend/private service.
- [ ] Đã chạy `nginx -t`, kiểm tra đúng instance và thử traffic thực tế trên từng listener.

## 22. Tổng kết

`http` và `stream` là hai context cấp cao phục vụ hai kiểu proxy khác nhau:

- **HTTP** hiểu request/response, virtual host, URI, header, cookie và status. Dùng nó cho web server, REST API, HTTP/HTTPS, gRPC, HTTP cache và các policy ở tầng ứng dụng.
- **Stream** chuyển tiếp TCP/UDP session. Dùng nó cho database TCP, Redis, SSH, DNS UDP/TCP và những giao thức không cần Nginx phân tích nội dung ứng dụng.

Một số directive như `server`, `upstream`, `listen`, `proxy_pass`, `log_format` có tên giống nhau ở hai context nhưng thuộc module và semantics riêng. HTTP có `location` và `server_name`; stream không có hai khái niệm đó. Stream TLS preread có thể route theo SNI mà không giải mã HTTP; HTTP TLS termination có thể đọc Host và URI sau handshake.

Khi thiết kế, hãy xác định giao thức và tầng cần quan sát trước, kiểm tra module, chọn đúng listener, tránh bind trùng TCP address/port, rồi kiểm tra bằng log và client phù hợp. **Chọn đúng context ngay từ đầu giúp cấu hình rõ ràng, tránh nhầm directive và bảo đảm Nginx xử lý đúng trách nhiệm của từng tầng.**

## Tài liệu tham khảo

- [NGINX — Beginner's Guide: Configuration File's Structure](https://nginx.org/en/docs/beginners_guide.html#conf_structure)
- [NGINX — Core functionality: Contexts and directives](https://nginx.org/en/docs/ngx_core_module.html)
- [NGINX — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html)
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [NGINX — ngx_stream_core_module](https://nginx.org/en/docs/stream/ngx_stream_core_module.html)
- [NGINX — ngx_stream_proxy_module](https://nginx.org/en/docs/stream/ngx_stream_proxy_module.html)
- [NGINX — ngx_stream_ssl_module](https://nginx.org/en/docs/stream/ngx_stream_ssl_module.html)
- [NGINX — ngx_stream_ssl_preread_module](https://nginx.org/en/docs/stream/ngx_stream_ssl_preread_module.html)
- [NGINX — Building nginx from Sources](https://nginx.org/en/docs/configure.html)
- [RFC 9293 — Transmission Control Protocol (TCP)](https://www.rfc-editor.org/rfc/rfc9293)
- [RFC 768 — User Datagram Protocol (UDP)](https://www.rfc-editor.org/rfc/rfc768)
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446)
