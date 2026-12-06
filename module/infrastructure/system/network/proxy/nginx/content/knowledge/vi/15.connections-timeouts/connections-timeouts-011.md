# Phân biệt giao thức phía client với giao thức kết nối upstream

Khi Nginx làm reverse proxy, giao thức mà trình duyệt sử dụng không nhất thiết là giao thức Nginx dùng để nói chuyện với backend. **Client → Nginx** và **Nginx → upstream** là hai chặng kết nối độc lập. Client có thể dùng HTTP/2 qua TLS, trong khi Nginx chuyển từng request sang backend bằng HTTP/1.1; client cũng có thể dùng HTTP/1.1 nhưng Nginx kết nối tới backend bằng HTTPS. Hai chặng có thể dùng phiên bản HTTP, TLS và chính sách keepalive khác nhau.

Phân biệt hai chặng giúp tránh các lỗi thường gặp: bật HTTP/2 ở frontend nhưng tưởng upstream tự động dùng HTTP/2; bật TLS cho website nhưng backend vẫn nhận HTTP plaintext; nhầm Host với SNI; cấu hình sai keepalive; hoặc áp dụng timeout của client cho kết nối upstream. Với WebSocket, gRPC và TCP stream, sự khác biệt càng quan trọng vì mỗi giao thức có cách thiết lập và giữ kết nối riêng.

Bài học thuộc chương **Kết nối và timeout**, module **NETWORK_PROXY_NGINX**. Mục tiêu là hiểu Nginx kết thúc giao thức ở từng chặng như thế nào, cấu hình proxy_http_version, TLS upstream, HTTP/2, gRPC, WebSocket, keepalive và timeout; sau đó kiểm chứng giao thức thực tế bằng log và một lab HTTP/2 frontend → HTTP/1.1 upstream.

## 1. Hai chặng kết nối độc lập

Một reverse proxy HTTP thông thường có hai kết nối:

~~~mermaid
flowchart LR
    C["Browser / API client<br/>HTTP/1.1 hoặc HTTP/2"] -->|"Kết nối A<br/>TCP + TLS tùy cấu hình"| N["Nginx<br/>kết thúc request client"]
    N -->|"Kết nối B<br/>HTTP/1.1 hoặc HTTPS"| U["Upstream / Backend"]
    U --> A["Ứng dụng"]
~~~

Nginx đóng vai trò **HTTP server** ở chặng đầu và **HTTP client** ở chặng sau. Nó nhận request từ client, xử lý virtual host/location, có thể giải mã TLS, áp dụng chính sách, rồi tạo một request mới gửi tới upstream.

Ví dụ:

~~~text
Client:
  HTTPS + HTTP/2
       |
       v
Nginx:
  kết thúc TLS, đọc HTTP/2 streams
  chuyển request sang HTTP/1.1
       |
       v
Backend:
  HTTP/1.1 trên mạng nội bộ
~~~

Trong mô hình này, client và backend **không có một phiên HTTP/2 end-to-end**. Nginx đã kết thúc phiên HTTP/2 phía client và tạo một phiên giao tiếp upstream riêng. Các request HTTP/2 có thể được chuyển thành những HTTP request thông thường; backend không cần biết client đã dùng HTTP/2.

### 1.1. Bảng phân biệt giao thức hai phía

| Thuộc tính | Client → Nginx | Nginx → upstream |
| --- | --- | --- |
| Bên mở kết nối | Browser, mobile app, API client | Nginx worker |
| Vai trò HTTP của Nginx | Server | Client |
| Phiên bản HTTP | Client và Nginx thương lượng/hỗ trợ | Do cấu hình proxy hoặc module giao thức quyết định |
| TLS | Cấu hình frontend như listen ssl, ssl_protocols, certificate | Cấu hình upstream như proxy_pass https://, proxy_ssl_* |
| Tên server ở HTTP | Host/:authority từ client | Host header Nginx gửi backend |
| SNI | Client có thể gửi SNI cho Nginx | Nginx có thể gửi SNI tới backend |
| Keepalive | Kết nối client tới Nginx | Pool kết nối Nginx tới backend |
| Timeout | client_header_timeout, client_body_timeout, keepalive_timeout, send_timeout | proxy_connect_timeout, proxy_send_timeout, proxy_read_timeout |
| Đơn vị request | Request HTTP/stream do client gửi | Request Nginx tạo để gửi upstream |

**TLS frontend và TLS upstream cũng độc lập.** Website có thể dùng HTTPS ở ngoài nhưng HTTP plaintext ở mạng backend; hoặc dùng HTTPS cả hai chặng để mã hóa lại traffic. Cấu hình nào phù hợp phụ thuộc ranh giới mạng, chính sách dữ liệu và khả năng xác thực backend.

### 1.2. Reverse proxy HTTP không phải TCP tunnel

Khi Nginx dùng **proxy_pass http://backend**, nó hiểu HTTP request và tạo một request HTTP mới cho upstream. Nó có thể thay Host, thêm X-Forwarded-For, route theo URI, áp dụng cache, giới hạn body hoặc logging status.

Khi Nginx dùng **stream TCP proxy**, nó chuyển byte của một kết nối TCP tới peer. Nginx không tự phân tích HTTP method, URI, header hoặc status để chuyển đổi phiên bản HTTP. Hai chế độ có mục tiêu khác nhau:

| Cấu hình | Ngữ nghĩa |
| --- | --- |
| http context + location + proxy_pass http://pool | Reverse proxy HTTP, xử lý request và response |
| http context + proxy_pass https://pool | Reverse proxy HTTP qua TLS tới backend |
| stream context + proxy_pass tcp_pool | Proxy kết nối TCP, chuyển luồng byte |
| http context + grpc_pass grpc://pool | Reverse proxy gRPC qua HTTP/2 |

Không thể dùng một chỉ thị proxy_http_version để biến TCP stream thành HTTP/2 hoặc gRPC; phải chọn đúng module và giao thức.

## 2. Client dùng HTTP/1.1, HTTP/2 hay HTTP/3?

### 2.1. HTTP/1.1

HTTP/1.1 là giao thức có request line, header và body. Kết nối có thể được tái sử dụng để gửi nhiều request nếu hai phía hỗ trợ keepalive. Mỗi request vẫn có cấu trúc riêng.

~~~http
GET /api/products HTTP/1.1
Host: shop.example.test
Accept: application/json
Connection: keep-alive
~~~

Một client có thể gửi nhiều request trên cùng một TCP connection theo cơ chế HTTP/1.1 persistent connection. Nginx có thể nhận các request đó rồi proxy từng request tới upstream.

### 2.2. HTTP/2

HTTP/2 mã hóa thông điệp thành frame và hỗ trợ **multiplexing**: nhiều stream HTTP có thể hoạt động đồng thời trên cùng một kết nối TCP/TLS. Với HTTPS, client thường thương lượng giao thức bằng TLS ALPN, ví dụ h2 cho HTTP/2 và http/1.1 cho HTTP/1.1.

~~~text
Một kết nối TLS client → Nginx
  Stream 1: GET /api/products
  Stream 3: GET /api/orders
  Stream 5: POST /api/cart
  Stream 7: GET /static/app.js
~~~

Nginx HTTP có thể kết thúc HTTP/2 và xử lý từng stream như request HTTP ở tầng ứng dụng. Tùy location, mỗi request có thể được route tới upstream khác nhau. Nginx không cần giữ một kết nối HTTP/2 tương ứng ở phía backend.

Để bật HTTP/2 ở frontend, cú pháp Nginx phụ thuộc phiên bản:

~~~nginx
server {
    listen 443 ssl;

    # Cú pháp hiện đại trên các phiên bản hỗ trợ.
    http2 on;

    server_name shop.example.test;
    ssl_certificate     /etc/nginx/certs/shop-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/shop.key;
}
~~~

Trên các bản Nginx cũ hơn, cú pháp thường gặp là:

~~~nginx
server {
    listen 443 ssl http2;
    server_name shop.example.test;
    ssl_certificate     /etc/nginx/certs/shop-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/shop.key;
}
~~~

Hai ví dụ là **các cách khai báo thay thế theo phiên bản**, không đặt cả http2 on và tham số http2 trên listen một cách tùy tiện. Kiểm tra nginx -v, nginx -V và tài liệu đúng bản đang chạy.

### 2.3. HTTP/3

HTTP/3 sử dụng QUIC trên UDP thay cho TCP và thường được thương lượng bằng ALPN h3. Nếu Nginx được build/cấu hình để phục vụ HTTP/3, đây vẫn là giao thức **client → Nginx**. Chặng Nginx → upstream tiếp tục được quyết định riêng: reverse proxy HTTP có thể chuyển request theo cấu hình HTTP upstream, còn gRPC hoặc TCP proxy cần module tương ứng.

Không suy rằng client dùng HTTP/3 thì Nginx phải dùng HTTP/3 tới backend. Cũng không thể dùng một phép thử curl HTTP/1.1 để chứng minh client đã đàm phán HTTP/3; cần kiểm tra phiên bản curl, ALPN và log/metrics ở frontend.

## 3. proxy_http_version quyết định giao thức HTTP tới upstream

Với HTTP reverse proxy, chỉ thị **proxy_http_version** quyết định phiên bản HTTP Nginx sử dụng khi gửi request tới upstream.

Ví dụ:

~~~nginx
upstream api_pool {
    server 10.0.1.11:8080;
    server 10.0.1.12:8080;
}

server {
    listen 80;
    server_name api.example.test;

    location /api/ {
        proxy_pass http://api_pool;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header Connection "";
    }
}
~~~

Trong cấu hình này, dù client dùng HTTP/1.1 hay HTTP/2 ở frontend, Nginx gửi request upstream theo HTTP/1.1. **proxy_http_version không thay đổi giao thức phía client**.

### 3.1. Vì sao cần khai báo tường minh?

Giá trị mặc định của proxy_http_version đã thay đổi theo các phiên bản Nginx; các bản cũ thường mặc định HTTP/1.0, còn các bản mới hơn đã chuyển sang HTTP/1.1. Để tránh phụ thuộc mặc định và bảo đảm tương thích, hãy đặt rõ:

~~~nginx
proxy_http_version 1.1;
~~~

Nếu cần tính năng đặc biệt như WebSocket Upgrade hoặc upstream keepalive, việc đặt HTTP/1.1 tường minh giúp cấu hình dễ hiểu và dễ kiểm tra hơn. Các giá trị được hỗ trợ cụ thể cần xem tài liệu phiên bản Nginx đang chạy; không sao chép tùy chọn phiên bản mới vào bản cũ mà chưa kiểm tra nginx -t.

### 3.2. HTTP/2 frontend không tự động thành HTTP/2 upstream

~~~mermaid
flowchart LR
    C["Client<br/>HTTP/2"] --> N["Nginx HTTP<br/>kết thúc HTTP/2"]
    N -->|"proxy_http_version 1.1"| U["Backend<br/>HTTP/1.1"]
~~~

Một HTTP/2 connection có thể mang nhiều request đồng thời. Nginx xử lý từng request và gửi chúng tới upstream theo giao thức đã cấu hình. Nginx có thể dùng một hoặc nhiều kết nối HTTP/1.1 tới backend, tùy tải, keepalive pool và hoạt động worker; không có yêu cầu mỗi HTTP/2 stream phải ánh xạ thành một TCP connection riêng.

Đây là một ưu điểm quan trọng của reverse proxy: client và backend có thể nâng cấp giao thức độc lập, trong khi API contract ở tầng HTTP vẫn tương thích.

## 4. Host, :authority, SNI và địa chỉ upstream

Khi hai chặng kết nối độc lập, các giá trị định danh cũng có thể khác nhau:

~~~text
Client kết nối:
  TCP destination: 203.0.113.10:443
  TLS SNI: shop.example.test
  HTTP Host / :authority: shop.example.test

Nginx kết nối:
  TCP destination: 10.0.1.11:8443
  TLS SNI: orders.service.internal
  TLS verify name: orders.service.internal
  HTTP Host: orders.service.internal
~~~

| Giá trị | Tầng | Tác dụng |
| --- | --- | --- |
| IP:port đích | TCP/IP | Xác định socket mà kết nối hướng tới |
| SNI | TLS ClientHello | Giúp TLS server chọn certificate/config phù hợp |
| Host (HTTP/1.1) | HTTP header | Chọn virtual host hoặc ứng dụng phía HTTP |
| :authority (HTTP/2) | HTTP pseudo-header | Biểu diễn authority của request HTTP/2 |
| proxy_ssl_name | Xác minh TLS upstream | Tên Nginx dùng để kiểm tra certificate upstream và liên quan tới SNI |

**Host không phải SNI.** Khi Nginx đã kết thúc TLS frontend, nó có thể gửi một SNI khác tới backend. Chỉnh proxy_set_header Host không tự sửa chứng thư TLS upstream; chỉnh proxy_ssl_name cũng không tự thay Host header mà ứng dụng nhận.

### 4.1. Chuyển Host tới backend

~~~nginx
location /api/ {
    proxy_pass http://api_pool;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_set_header X-Request-ID $request_id;
}
~~~

Ở đây $host là Host mà Nginx dùng cho request, còn $scheme phản ánh scheme mà Nginx thấy ở chặng client. Nếu Nginx đứng sau load balancer đã kết thúc TLS, $scheme có thể là http dù scheme công khai là HTTPS; khi đó cần thiết lập trust boundary và nhận thông tin scheme từ proxy đáng tin cậy, không tin header client tự gửi.

### 4.2. HTTPS tới upstream

~~~nginx
location /api/ {
    proxy_pass https://orders_pool;

    proxy_ssl_server_name on;
    proxy_ssl_name orders.service.internal;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/orders-root.pem;

    proxy_set_header Host orders.service.internal;
}
~~~

proxy_pass https:// chọn TLS cho chặng upstream. proxy_ssl_* điều khiển TLS client của Nginx; proxy_http_version điều khiển phiên bản HTTP gửi trên kết nối sau khi TLS được thiết lập. Đây là hai lớp khác nhau.

## 5. Giữ kết nối phía client và phía upstream

Một reverse proxy có ít nhất hai nhóm keepalive:

~~~text
Client <---- keepalive frontend ----> Nginx
Nginx  <---- keepalive upstream ----> Backend
~~~

Không nên gọi chung hai nhóm này là “keepalive của Nginx” vì chúng có phạm vi và chỉ thị riêng.

### 5.1. Keepalive phía client

Các chỉ thị thường gặp trong HTTP:

~~~nginx
http {
    keepalive_timeout 65s;
    keepalive_requests 1000;
}
~~~

- **keepalive_timeout**: thời gian Nginx giữ kết nối client nhàn rỗi để chờ request tiếp theo.
- **keepalive_requests**: số request tối đa được phục vụ qua một keepalive connection trước khi Nginx đóng kết nối.

Các giá trị trên là ví dụ; không phải giới hạn số request/giây hoặc số kết nối đồng thời toàn hệ thống. Khi connection đóng, client có thể mở connection mới; điều đó không đồng nghĩa session ứng dụng được giữ hay mất.

### 5.2. Keepalive tới upstream

Ví dụ:

~~~nginx
upstream api_pool {
    server 10.0.1.11:8080;
    server 10.0.1.12:8080;

    # Cache tối đa 32 kết nối upstream nhàn rỗi cho mỗi worker.
    keepalive 32;
}

server {
    listen 80;
    server_name api.example.test;

    location /api/ {
        proxy_pass http://api_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
~~~

Để tái sử dụng kết nối upstream HTTP/1.1, cấu hình thường cần:

1. proxy_http_version 1.1;
2. proxy_set_header Connection ""; để bỏ header Connection có thể làm đóng kết nối.
3. keepalive 32; trong upstream group để lưu các kết nối upstream nhàn rỗi trong cache của worker.

**keepalive 32 không giới hạn tổng số kết nối hoạt động của cả upstream ở 32.** Nó là số kết nối nhàn rỗi được giữ trong cache **mỗi worker**. Nếu có nhiều worker, tổng số kết nối idle có thể lớn hơn 32. Các giới hạn tổng kết nối, nếu cần, phải được thiết kế bằng cơ chế khác và phù hợp phiên bản.

### 5.3. Kết nối frontend không ánh xạ một-một sang upstream

Một client HTTP/2 connection có thể mang nhiều stream. Nginx xử lý từng request và có thể sử dụng pool upstream HTTP/1.1. Một client HTTP/1.1 keepalive cũng có thể gửi nhiều request nhưng không nhất thiết buộc chúng dùng cùng backend. Ngược lại, một upstream keepalive connection có thể được tái sử dụng cho các request đến từ những client khác nhau theo quy tắc pool.

Vì vậy:

- Đóng kết nối client không nhất thiết làm backend đóng ngay mọi kết nối idle trong pool.
- Một request client không nhất thiết tạo một TCP connection mới tới backend.
- keepalive không phải sticky session và không bảo đảm request của cùng user đi cùng một backend.
- Khi backend được thay IP/DNS, các kết nối đã thiết lập vẫn có vòng đời riêng; DNS đổi không di chuyển socket đang mở.

## 6. TLS frontend và TLS upstream

### 6.1. HTTPS ngoài, HTTP nội bộ

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/app.key;

    location / {
        proxy_pass http://app_pool;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto https;
    }
}
~~~

Client kết nối HTTPS tới Nginx. Nginx giải mã request và chuyển HTTP plaintext tới backend. Cách này có thể phù hợp khi hai máy ở mạng nội bộ được bảo vệ và chính sách cho phép, nhưng phải đánh giá rủi ro nghe lén hoặc can thiệp trên chặng nội bộ.

### 6.2. HTTPS ngoài, HTTPS tới backend (TLS re-encryption)

~~~nginx
location / {
    proxy_pass https://app_pool;
    proxy_ssl_server_name on;
    proxy_ssl_name app.service.internal;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/internal-root.pem;
    proxy_set_header Host app.service.internal;
}
~~~

Nginx kết thúc TLS phía client rồi thiết lập TLS mới tới backend. Cần xác minh chứng thư backend bằng CA và tên đúng; chỉ ghi https:// chưa đồng nghĩa đã bật xác minh danh tính upstream.

### 6.3. TLS passthrough qua stream

~~~nginx
stream {
    upstream tls_pool {
        server 10.0.1.11:443;
        server 10.0.1.12:443;
    }

    server {
        listen 443;
        proxy_pass tls_pool;
    }
}
~~~

Trong ví dụ stream này, Nginx chuyển luồng TCP/TLS tới một backend; nó không giải mã HTTP để route theo location. Backend tự kết thúc TLS với client. Đây là mô hình khác với HTTP reverse proxy có proxy_pass https://..., nơi Nginx là TLS client ở chặng upstream.

## 7. WebSocket: giao thức kết nối sau HTTP Upgrade

WebSocket thường bắt đầu bằng một HTTP/1.1 request có Upgrade: websocket. Khi Nginx chấp nhận và chuyển Upgrade tới upstream, kết nối được nâng cấp thành kênh hai chiều dài hạn. Backend được chọn lúc thiết lập kết nối; Nginx không cân bằng lại từng WebSocket message.

Ví dụ:

~~~nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream websocket_pool {
    server 10.0.2.11:8080;
    server 10.0.2.12:8080;
}

server {
    listen 443 ssl;
    server_name ws.example.test;
    ssl_certificate     /etc/nginx/certs/ws-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/ws.key;

    location /ws/ {
        proxy_pass http://websocket_pool;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;
        proxy_read_timeout 1h;
    }
}
~~~

Upgrade và Connection là các header hop-by-hop; cần cấu hình chuyển tiếp phù hợp. Không dùng proxy_set_header Connection ""; trong location này nếu mục tiêu là chuyển header Upgrade theo cách cổ điển.

### 7.1. HTTP/2 frontend và WebSocket

Một website có thể phục vụ HTTP/2 cho các request thông thường, nhưng WebSocket kiểu HTTP/1.1 Upgrade có quy tắc riêng. Không suy rằng mọi client HTTP/2 đều có thể dùng cùng cơ chế Upgrade cổ điển trên cùng một request. HTTP/2 có cơ chế Extended CONNECT cho WebSocket trong các triển khai hỗ trợ; phải xác minh khả năng tương thích giữa client, Nginx và backend trước khi triển khai.

### 7.2. Timeout cho kết nối dài

proxy_read_timeout là khoảng chờ giữa các lần đọc dữ liệu từ upstream, không phải thời gian tối đa tổng cộng của một WebSocket. Nếu không có frame hoặc heartbeat trong thời gian cấu hình, Nginx có thể đóng kết nối. Hệ thống nên thiết kế ping/pong hoặc heartbeat phù hợp và chọn timeout lớn hơn chu kỳ idle dự kiến.

## 8. gRPC: HTTP/2 ở tầng ứng dụng

gRPC thường sử dụng HTTP/2, pseudo-header, stream và trailer. Nginx HTTP module hỗ trợ reverse proxy gRPC qua chỉ thị **grpc_pass**, thay vì dùng proxy_pass HTTP thông thường cho mọi trường hợp.

Ví dụ:

~~~nginx
upstream grpc_pool {
    server 10.0.3.11:50051;
    server 10.0.3.12:50051;
}

server {
    listen 443 ssl;
    http2 on;
    server_name grpc.example.test;
    ssl_certificate     /etc/nginx/certs/grpc-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/grpc.key;

    location / {
        grpc_pass grpc://grpc_pool;
        grpc_set_header Host $host;
        grpc_read_timeout 60s;
        grpc_send_timeout 60s;
    }
}
~~~

Trong mô hình này, client nói HTTP/2/gRPC tới Nginx và Nginx dùng giao thức gRPC/HTTP/2 tới backend. Đây là cách khác với ví dụ proxy_http_version 1.1.

Nếu backend gRPC dùng TLS, có thể sử dụng grpcs:// và các chỉ thị grpc_ssl_* phù hợp để cấu hình xác minh CA, tên và SNI. Không dùng nhầm proxy_ssl_verify cho một location grpc_pass; hãy kiểm tra đúng module và tài liệu phiên bản.

### 8.1. Streaming RPC và connection reuse

Một HTTP/2 connection có thể mang nhiều RPC stream đồng thời. RPC streaming có thể tồn tại lâu; timeout cần phù hợp thời gian chờ giữa các frame và SLA. Khi một stream bị ngắt, Nginx không thể mặc định phát lại những message đã được gửi và xử lý. Client và ứng dụng cần có semantics reconnect/resume, offset hoặc idempotency khi nghiệp vụ yêu cầu.

## 9. TCP stream: giữ nguyên giao thức kết nối

Nếu backend sử dụng TCP protocol không phải HTTP hoặc cần TLS passthrough, Nginx có thể dùng module **stream**:

~~~nginx
stream {
    upstream database_pool {
        server 10.0.4.11:5432;
        server 10.0.4.12:5432;
    }

    server {
        listen 15432;
        proxy_connect_timeout 3s;
        proxy_timeout 30m;
        proxy_pass database_pool;
    }
}
~~~

Nginx chọn peer khi thiết lập kết nối TCP và chuyển byte hai chiều. Nó không đọc HTTP request, không thay Host header, không thực hiện URI rewrite và không sử dụng proxy_http_version.

### 9.1. TCP connection không tương đương HTTP request

Một TCP connection có thể mang nhiều message của protocol ứng dụng. Với database connection, một socket có thể chứa nhiều query; với TLS passthrough, một connection có thể chứa nhiều HTTP/2 streams. Stream proxy chọn peer cho **connection**, không chọn lại cho từng query hoặc stream bên trong.

### 9.2. Timeout stream khác timeout HTTP

Trong stream:

- **proxy_connect_timeout** giới hạn thời gian thiết lập kết nối upstream.
- **proxy_timeout** giới hạn khoảng thời gian giữa các thao tác đọc/ghi trên hai phía theo module stream; không phải thời lượng tối đa tuyệt đối của mọi phiên.

Không đưa proxy_read_timeout hoặc proxy_send_timeout vào stream server như thể đây là HTTP location. Các chỉ thị cùng tên/ý nghĩa gần nhau có ngữ cảnh module khác nhau.

## 10. Timeout ở từng chặng

Timeout phải đặt theo giai đoạn và hướng dữ liệu:

| Chỉ thị | Phạm vi | Ý nghĩa |
| --- | --- | --- |
| **client_header_timeout** | Client → Nginx | Thời gian chờ đọc request header |
| **client_body_timeout** | Client → Nginx | Thời gian giữa các lần đọc body từ client |
| **send_timeout** | Nginx → Client | Thời gian giữa các thao tác ghi response tới client |
| **keepalive_timeout** | Client ↔ Nginx | Thời gian giữ kết nối client nhàn rỗi |
| **proxy_connect_timeout** | Nginx → upstream | Thời gian thiết lập kết nối upstream |
| **proxy_send_timeout** | Nginx → upstream | Thời gian giữa các thao tác ghi request tới upstream |
| **proxy_read_timeout** | Upstream → Nginx | Thời gian giữa các thao tác đọc response từ upstream |
| **proxy_next_upstream_timeout** | Chuyển upstream peer | Giới hạn thời gian cho cơ chế chuyển peer theo chỉ thị này |
| **proxy_timeout** | Stream TCP | Khoảng chờ giữa các thao tác I/O trong kết nối stream |

Các timeout như client_body_timeout, proxy_send_timeout và proxy_read_timeout thường đo **khoảng thời gian giữa các thao tác I/O**, không phải tổng thời gian một upload hoặc response. Nếu backend gửi một byte trước khi timeout giữa các lần đọc hết hạn, kết nối có thể tiếp tục lâu hơn tổng giá trị timeout.

### 10.1. Timeout không phải deadline end-to-end

Giả sử:

~~~text
Client deadline: 3 giây
Nginx proxy_connect_timeout: 1 giây
Nginx proxy_read_timeout: 2 giây
Backend xử lý: 2,5 giây
~~~

Không thể cộng đơn giản các con số để kết luận request chắc chắn hoàn tất trong 3 giây. Kết nối, gửi request, xử lý backend, đọc response và retry có thể chồng lấn hoặc diễn ra tuần tự. Client deadline là giới hạn tổng từ góc nhìn client; Nginx timeout chủ yếu giới hạn từng giai đoạn/hoạt động. Muốn có deadline end-to-end, các tầng ứng dụng cần phối hợp ngân sách thời gian và hủy công việc khi phù hợp.

### 10.2. Chọn timeout theo workload

- **API ngắn:** connect timeout nhỏ, read timeout dựa trên latency p99 và SLA.
- **Upload lớn:** body timeout phù hợp với tốc độ client tối thiểu chấp nhận được; xét request buffering và dung lượng tệp tạm.
- **SSE/WebSocket:** cần timeout dài và heartbeat; timeout quá ngắn sẽ đóng kết nối hợp lệ.
- **gRPC streaming:** timeout phải xét thời gian giữa message và thời gian sống stream; một RPC có thể lâu hơn API unary.
- **Database TCP:** proxy_timeout phải phù hợp heartbeat/idle policy của protocol và pool connection.

Không tăng tất cả timeout lên hàng giờ để che backend chậm; điều đó có thể làm kết nối treo chiếm worker/socket lâu hơn và trì hoãn phát hiện lỗi.

## 11. Kiểm chứng giao thức thực tế bằng log

Nên đo **cả phía client lẫn backend**, vì một access log HTTP ở frontend không luôn cho biết phiên bản HTTP được dùng ở upstream.

### 11.1. Log giao thức client tại Nginx

Trong ngữ cảnh http:

~~~nginx
log_format protocol_trace
    'client="$remote_addr" request="$request" '
    'server_protocol="$server_protocol" '
    'status=$status upstream="$upstream_addr" '
    'request_time=$request_time';

access_log /var/log/nginx/protocol-trace.log protocol_trace;
~~~

Biến **$server_protocol** phản ánh giao thức request mà Nginx nhận ở chặng HTTP, ví dụ HTTP/1.1 hoặc HTTP/2. Nó không cho biết phiên bản HTTP mà Nginx dùng để gọi backend.

### 11.2. Log giao thức tại backend

Nếu backend cũng là Nginx, có thể log:

~~~nginx
log_format backend_protocol
    'request="$request" server_protocol="$server_protocol" '
    'host="$http_host" connection="$http_connection"';

access_log /var/log/nginx/backend-protocol.log backend_protocol;
~~~

Backend ghi $server_protocol theo request nó nhận. Nếu client gửi HTTP/2 tới Nginx nhưng backend log **HTTP/1.1**, điều đó chứng minh hai chặng đang dùng phiên bản HTTP khác nhau.

### 11.3. Không suy giao thức upstream từ User-Agent hoặc header

User-Agent chỉ mô tả client tự khai. Header X-Forwarded-Proto thường mô tả scheme công khai mà proxy muốn truyền cho ứng dụng, không nói phiên bản HTTP của upstream. Để xác minh giao thức thật, xem log ở backend, debug log phù hợp hoặc bắt tay giao thức trong môi trường kiểm thử được phép.

## 12. Lab: HTTP/2 frontend nhưng HTTP/1.1 upstream

Mục tiêu lab:

1. Nginx nhận HTTPS và HTTP/2 ở cổng frontend.
2. Nginx gửi request tới backend bằng HTTP/1.1.
3. Dùng curl -v và log/backend response để chứng minh hai giao thức khác nhau.

Lab dùng hai server block Nginx trên localhost và một chứng thư tự ký chỉ dành cho thử nghiệm. Không đưa private key lab vào production.

### 12.1. Tạo certificate lab cho frontend

Trên máy thử nghiệm có OpenSSL:

~~~bash
mkdir -p "$HOME/nginx-protocol-lab"
cd "$HOME/nginx-protocol-lab"
umask 077

openssl req -x509 -newkey rsa:2048 -sha256 -nodes \
  -keyout frontend.key \
  -out frontend.crt \
  -days 2 \
  -subj "/CN=lab.proxy.test" \
  -addext "subjectAltName=DNS:lab.proxy.test"
~~~

Chứng thư tự ký chỉ được curl tin khi dùng rõ ràng --cacert frontend.crt. Đây là lab cô lập, không phải certificate chain cho website công khai. -addext cần OpenSSL hỗ trợ; nếu bản cũ không nhận, tạo SAN bằng file cấu hình OpenSSL tương ứng, không bỏ kiểm tra hostname.

### 12.2. Cấu hình backend HTTP và frontend HTTPS/HTTP2

Đặt các khối dưới đây trong ngữ cảnh **http** của Nginx thử nghiệm. Nếu file được include bên trong http, không thêm một khối http lồng nữa.

~~~nginx
# Backend chỉ nói HTTP, lắng nghe localhost.
server {
    listen 127.0.0.1:19098;
    server_name _;
    default_type text/plain;

    location /protocol {
        return 200 "backend_server_protocol=$server_protocol\nbackend_host=$http_host\nbackend_connection=$http_connection\n";
    }
}

# Cache một số kết nối upstream HTTP/1.1 nhàn rỗi.
upstream backend_http11 {
    server 127.0.0.1:19098;
    keepalive 16;
}

# Frontend HTTPS có thể nhận HTTP/2.
server {
    listen 127.0.0.1:18443 ssl;
    http2 on;
    server_name lab.proxy.test;

    ssl_certificate     /etc/nginx/protocol-lab/frontend.crt;
    ssl_certificate_key /etc/nginx/protocol-lab/frontend.key;

    location /protocol {
        proxy_pass http://backend_http11;

        # Giao thức upstream được chọn riêng.
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;
    }
}
~~~

Nếu Nginx cũ chưa hỗ trợ http2 on;, dùng cú pháp listen 127.0.0.1:18443 ssl http2; theo đúng phiên bản. Chỉ chọn **một** cú pháp. Cần đặt certificate/key đúng đường dẫn và quyền đọc cho Nginx; port 18443/19098 phải chưa bị chiếm.

Ví dụ cài certificate vào thư mục lab:

~~~bash
sudo install -d -m 0750 /etc/nginx/protocol-lab
sudo install -m 0644 frontend.crt /etc/nginx/protocol-lab/frontend.crt
sudo install -m 0600 frontend.key /etc/nginx/protocol-lab/frontend.key
~~~

### 12.3. Kiểm tra cấu hình và gọi HTTP/2

~~~bash
sudo nginx -t
sudo nginx -s reload

curl -v --http2 \
  --cacert "$HOME/nginx-protocol-lab/frontend.crt" \
  --resolve lab.proxy.test:18443:127.0.0.1 \
  https://lab.proxy.test:18443/protocol
~~~

Trong output curl -v, xác nhận ALPN thương lượng h2 hoặc thông báo client đang dùng HTTP/2. Response body từ backend cần có:

~~~text
backend_server_protocol=HTTP/1.1
backend_host=lab.proxy.test
~~~

Điều đó chứng minh client dùng HTTP/2 tới Nginx nhưng backend nhận HTTP/1.1. $http_connection có thể rỗng vì Nginx đã bỏ header Connection khi proxy; đây là chủ đích để hỗ trợ upstream keepalive.

### 12.4. So sánh bằng HTTP/1.1 frontend

~~~bash
curl -v --http1.1 \
  --cacert "$HOME/nginx-protocol-lab/frontend.crt" \
  --resolve lab.proxy.test:18443:127.0.0.1 \
  https://lab.proxy.test:18443/protocol
~~~

Frontend lần này dùng HTTP/1.1, backend vẫn báo HTTP/1.1. So sánh hai lần gọi:

| Lệnh client | Giao thức client → Nginx | Backend ghi nhận |
| --- | --- | --- |
| curl --http2 ... | HTTP/2 nếu ALPN h2 được thương lượng | HTTP/1.1 |
| curl --http1.1 ... | HTTP/1.1 | HTTP/1.1 |

Nếu curl báo không hỗ trợ HTTP/2, kiểm tra curl -V để xem build có HTTP2 không. Không được coi việc curl --http2 trả lỗi option là lỗi Nginx upstream.

### 12.5. Đọc log ở hai phía

Nginx frontend:

~~~text
server_protocol="HTTP/2.0" request="GET /protocol HTTP/2.0"
~~~

Backend:

~~~text
server_protocol="HTTP/1.1" request="GET /protocol HTTP/1.1"
~~~

Giá trị hiển thị chính xác phụ thuộc log format/phiên bản, nhưng điều cần chứng minh là **Nginx nhận request theo một phiên bản HTTP và gửi một request mới theo phiên bản khác**.

### 12.6. Giới hạn của lab

- Lab dùng một backend HTTP plaintext ở localhost; không chứng minh TLS upstream.
- Chứng thư frontend tự ký chỉ dùng để curl tin cậy có chủ đích.
- Lab không benchmark throughput hoặc chứng minh HTTP/2 luôn nhanh hơn HTTP/1.1.
- Upstream keepalive là cache kết nối nhàn rỗi theo worker; một lần curl đơn lẻ chưa đủ chứng minh socket đã được tái sử dụng.
- Nếu frontend không thương lượng h2, kiểm tra Nginx HTTP/2 support, cấu hình listen/http2, TLS/ALPN và curl build trước khi kết luận.

## 13. Chẩn đoán lỗi do nhầm giao thức hai phía

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Client dùng HTTP/2 nhưng backend chỉ log HTTP/1.1 | Đây có thể là cấu hình bình thường | Kiểm tra proxy_http_version; không mặc định lỗi |
| Backend yêu cầu HTTP/1.1 nhưng Nginx gửi HTTP/1.0 | proxy_http_version chưa đặt phù hợp | Đặt rõ proxy_http_version 1.1 |
| Upstream keepalive không tái sử dụng | HTTP/1.0, Connection: close hoặc chưa cấu hình upstream keepalive | Kiểm tra proxy_http_version, Connection header và keepalive pool |
| WebSocket trả 400/426 hoặc không Upgrade | Thiếu Upgrade/Connection, HTTP version hoặc backend không hỗ trợ | Kiểm tra request/response Upgrade và cấu hình location |
| gRPC backend báo protocol error | Dùng proxy_pass HTTP thường thay cho grpc_pass hoặc HTTP/2 không phù hợp | Kiểm tra grpc_pass, h2 frontend/upstream, grpc module |
| HTTPS frontend thành công nhưng backend trả lỗi TLS | TLS upstream có CA/SNI/hostname/protocol khác | Kiểm tra proxy_pass https:// và proxy_ssl_* |
| Nginx báo upstream prematurely closed connection | Backend đóng socket, timeout hoặc protocol mismatch | Error log, upstream log, HTTP version, body framing |
| Header Host không đúng virtual host backend | Host header được đặt sai hoặc dùng mặc định ngoài ý muốn | proxy_set_header Host ... và log backend |
| Timeout khi request upload lớn | Client body timeout, upstream send timeout hoặc backend đọc chậm | Phân biệt client_body_timeout với proxy_send_timeout |
| SSE/streaming response bị gom thành đợt | Response buffering hoặc timeout/flush ở tầng ứng dụng | Kiểm tra proxy_buffering và backend flush |
| Nhiều HTTP request đi cùng một TCP backend trong stream | Stream cân bằng theo connection | Dùng HTTP proxy nếu cần route từng request |
| HTTP/3 client nhưng upstream HTTP/1.1 | Hai chặng độc lập, có thể là bình thường | Kiểm tra ALPN frontend và log backend |

### 13.1. Các lệnh kiểm tra nhanh

~~~bash
# Phiên bản và build options của Nginx.
nginx -v
nginx -V

# Cấu hình hiệu lực; cần quyền phù hợp, output có thể nhạy cảm.
sudo nginx -T

# Kiểm tra frontend theo HTTP/1.1.
curl -v --http1.1 https://app.example.test/health

# Kiểm tra frontend theo HTTP/2 nếu curl hỗ trợ.
curl -v --http2 https://app.example.test/health

# Kiểm tra handshake TLS và ALPN frontend.
openssl s_client -connect app.example.test:443 \
  -servername app.example.test -alpn h2,http/1.1 </dev/null
~~~

Để xác định **giao thức upstream thực**, cần log hoặc endpoint quan sát tại backend. curl --http2 chỉ kiểm tra client → Nginx; nó không ép Nginx dùng HTTP/2 tới upstream.

### 13.2. Lỗi TLS và lỗi HTTP là hai lớp

Nếu proxy_pass dùng HTTPS:

1. Nginx phải kết nối TCP tới backend.
2. Hai bên thực hiện TLS handshake, thương lượng phiên bản/cipher, SNI và certificate.
3. Sau khi TLS thành công, Nginx gửi HTTP request theo cấu hình HTTP upstream.
4. Backend xử lý và trả response HTTP.

Lỗi ở bước 2 không sửa bằng cách thay proxy_http_version. Lỗi backend trả 404 sau bước 4 không sửa bằng cách đổi proxy_ssl_protocols. Chẩn đoán đúng lớp giúp tránh thay đổi bảo mật không cần thiết.

## 14. Checklist cấu hình kết nối hai chặng

1. **Vẽ hai kết nối riêng:** client → Nginx và Nginx → upstream.
2. **Ghi rõ giao thức client:** HTTP/1.1, HTTP/2 hoặc HTTP/3; TLS/ALPN có được bật không.
3. **Ghi rõ giao thức upstream:** HTTP/1.1, HTTPS, gRPC/HTTP2 hay TCP stream.
4. **Chọn đúng module:** proxy_pass trong http, grpc_pass cho gRPC, proxy_pass trong stream cho TCP.
5. **Đặt proxy_http_version rõ ràng** theo khả năng và yêu cầu backend.
6. **Thiết lập Connection header đúng:** bỏ header hop-by-hop khi muốn upstream keepalive; chuyển Upgrade khi dùng WebSocket cổ điển.
7. **Tách keepalive:** keepalive_timeout cho client và keepalive trong upstream cho pool kết nối idle tới backend.
8. **Tách TLS:** ssl_protocols/certificate frontend và proxy_ssl_protocols/proxy_ssl_* cho upstream.
9. **Tách tên:** TCP destination, SNI, proxy_ssl_name, HTTP Host/:authority.
10. **Đặt timeout theo giai đoạn:** connect, send, read, body, keepalive, stream; tránh nhầm timeout I/O với deadline tổng.
11. **Xét kết nối dài:** WebSocket, SSE, gRPC streaming và TCP session cần heartbeat, draining, reconnect.
12. **Log hai phía:** $server_protocol ở Nginx và backend để chứng minh giao thức từng chặng.
13. **Kiểm thử ALPN:** dùng curl/openssl với đúng phiên bản hỗ trợ HTTP2/HTTP3.
14. **Kiểm tra cấu hình:** nginx -t trước reload, kiểm thử một request qua đúng virtual host/location.
15. **Theo dõi sau triển khai:** 4xx/5xx, upstream latency, connection count, timeout, retry và protocol mismatch.

## 15. Bài tập vận dụng

### Tình huống A — HTTP/2 frontend, backend HTTP/1.1

Client dùng HTTP/2 và Nginx access log ghi HTTP/2. Backend log $server_protocol=HTTP/1.1.

**Câu hỏi:** Đây có nhất thiết là lỗi không? Chỉ thị nào quyết định HTTP version phía upstream? Làm sao chứng minh client và backend dùng hai giao thức khác nhau?

### Tình huống B — Backend cần keepalive

Một API có nhiều request nhỏ; backend log rất nhiều TCP handshake mới. Nginx đang dùng proxy_http_version 1.0 và Connection: close.

**Yêu cầu:** viết lại upstream group với keepalive, đặt HTTP/1.1 và bỏ header Connection phù hợp. Giải thích vì sao keepalive 32 không giới hạn tổng số connection đang hoạt động.

### Tình huống C — TLS ngoài, HTTP trong

Website HTTPS thành công nhưng chính sách mới yêu cầu mã hóa traffic Nginx → backend.

**Yêu cầu:** thay proxy_pass sang HTTPS, chỉ ra các chỉ thị proxy_ssl_* cần thiết, phân biệt ssl_protocols với proxy_ssl_protocols, và giải thích CA frontend có bắt buộc giống CA upstream không.

### Tình huống D — WebSocket Upgrade

Client mở WebSocket qua HTTPS nhưng backend trả 400. Nginx đã proxy request thông thường thành công.

**Yêu cầu:** kiểm tra proxy_http_version, Upgrade, Connection, timeout và backend support. Vì sao không nên xóa Connection header như cấu hình upstream keepalive REST trong location WebSocket?

### Tình huống E — gRPC qua proxy_pass

Một backend gRPC báo HTTP/2 protocol error sau khi Nginx chuyển request bằng proxy_pass http://grpc_pool.

**Yêu cầu:** giải thích khác biệt giữa proxy HTTP thông thường và grpc_pass, viết một location gRPC phù hợp và nêu timeout cần xét với streaming RPC.

### Tình huống F — HTTP/2 multiplexing và stream proxy

Một client tạo 100 HTTP/2 streams trên cùng một TCP connection. Nginx stream TCP proxy chọn backend A.

**Câu hỏi:** có thể phân phối 100 stream tới nhiều backend bằng stream proxy không? Vì sao cần HTTP-aware proxy nếu muốn chọn theo từng request/RPC?

### Tình huống G — Timeout upload

Client upload chậm; Nginx báo lỗi đọc body từ client trước khi upstream nhận đủ request. Một người đề xuất tăng proxy_read_timeout.

**Yêu cầu:** giải thích vì sao đây có thể là nhầm hướng timeout; phân biệt client_body_timeout, proxy_send_timeout, proxy_read_timeout và deadline tổng.

### Tình huống H — Kiểm chứng lab

Thực hiện lab HTTP/2 frontend → HTTP/1.1 upstream. Chạy curl --http2 và --http1.1, so sánh ALPN ở frontend và $server_protocol ở backend.

**Yêu cầu:** nêu bằng chứng nào xác nhận HTTP/2 đã được thương lượng và bằng chứng nào xác nhận backend nhận HTTP/1.1. Vì sao chỉ nhìn User-Agent là không đủ?

### Câu hỏi tự kiểm tra

1. Vì sao client protocol và upstream protocol là hai cấu hình độc lập?
2. Nginx làm vai trò gì ở chặng client và ở chặng upstream?
3. proxy_http_version 1.1 điều khiển giao thức nào?
4. Client HTTP/2 có bắt buộc backend HTTP/2 không?
5. HTTP/2 multiplexing khác HTTP/1.1 keepalive ở điểm nào?
6. HTTP/3 sử dụng QUIC/UDP ở chặng nào trong reverse proxy?
7. Host, :authority, SNI và proxy_ssl_name khác nhau thế nào?
8. Vì sao proxy_set_header Host không sửa được lỗi certificate verify?
9. keepalive_timeout và keepalive trong upstream tác động hai nhóm kết nối nào?
10. Vì sao keepalive 32 không phải giới hạn tổng kết nối tới backend?
11. Muốn dùng upstream HTTP/1.1 keepalive, cần xét những chỉ thị nào?
12. WebSocket Upgrade cần chuyển tiếp header nào?
13. Vì sao gRPC cần grpc_pass và cấu hình HTTP/2 phù hợp?
14. Stream TCP proxy cân bằng theo request hay connection?
15. proxy_read_timeout là tổng thời gian response hay khoảng giữa các lần đọc?
16. Khi nào nên dùng TLS passthrough thay vì TLS termination/re-encryption?
17. $server_protocol trong log Nginx cho biết giao thức ở chặng nào?
18. Làm thế nào kiểm tra ALPN bằng curl và openssl?
19. Vì sao một kết nối HTTP/2 frontend có thể dẫn đến nhiều kết nối upstream?
20. Khi backend đổi giao thức, cần kiểm tra lại timeout, keepalive và health behavior nào?

**Kết luận:** giao thức client và giao thức upstream là **hai quyết định riêng** trong một reverse proxy Nginx. Client có thể dùng HTTP/2 hoặc HTTP/3, trong khi Nginx chuyển request bằng HTTP/1.1, HTTPS hoặc gRPC tùy module và cấu hình. Hãy tách rõ **HTTP version, TLS, Host/SNI, keepalive và timeout** ở từng chặng; dùng proxy_http_version cho HTTP upstream, grpc_pass cho gRPC, stream cho TCP thuần và log ở cả Nginx lẫn backend để xác minh giao thức thực tế. Cấu hình đúng giúp tận dụng kết nối hiệu quả, tương thích backend và chẩn đoán lỗi theo đúng tầng.
