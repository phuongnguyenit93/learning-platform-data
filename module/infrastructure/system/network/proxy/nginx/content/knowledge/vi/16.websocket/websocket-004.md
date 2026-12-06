# Cấu hình proxy HTTP cho endpoint WebSocket

## 1. Vì sao WebSocket cần cấu hình proxy riêng?

Trong module **NETWORK_PROXY_NGINX**, Nginx được thực hành làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. WebSocket là giao thức cho phép client và server trao đổi dữ liệu hai chiều trên một kết nối tồn tại lâu. Nó thường bắt đầu bằng một HTTP request, sau đó chuyển sang WebSocket khi handshake thành công.

Một HTTP reverse proxy thông thường không tự chuyển tiếp mọi header hop-by-hop. Vì vậy, khi Nginx làm proxy cho endpoint WebSocket, cần cấu hình rõ **Upgrade** và **Connection**, dùng HTTP/1.1 ở chặng upstream và điều chỉnh timeout cho kết nối dài.

Ví dụ kiến trúc:

~~~text
Browser / WebSocket client
        |
        | HTTPS + HTTP Upgrade
        v
Nginx :443
        |
        | HTTP/1.1 + Upgrade
        v
WebSocket application
        |
        +-- ws://app-1:9000
        +-- ws://app-2:9000
~~~

Luồng khởi tạo khái quát:

1. Client gửi HTTP request với header yêu cầu nâng cấp giao thức.
2. Nginx nhận request và chuyển tiếp các header cần thiết tới backend.
3. Backend chấp nhận handshake và trả **101 Switching Protocols**.
4. Nginx chuyển sang chế độ tunnel, chuyển tiếp dữ liệu hai chiều giữa client và backend.
5. Kết nối tồn tại cho đến khi một phía đóng, timeout, lỗi mạng hoặc ứng dụng chủ động kết thúc.

**Điểm cốt lõi:** Nginx chọn backend khi thiết lập kết nối WebSocket. Sau khi tunnel đã mở, đó là một kết nối dài gắn với backend được chọn. Nginx không tự di chuyển một WebSocket đang hoạt động sang backend khác khi backend cũ lỗi.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích HTTP Upgrade handshake và ý nghĩa của status 101.
- Cấu hình Nginx chuyển tiếp header Upgrade và Connection một cách có điều kiện bằng map.
- Đặt cấu hình trong đúng ngữ cảnh http, upstream, server và location.
- Giữ đúng URI khi dùng proxy_pass và chuyển tiếp Host/forwarded headers.
- Phân biệt HTTPS phía client với HTTPS tới upstream.
- Thiết lập timeout và heartbeat phù hợp với kết nối sống lâu.
- Hiểu cân bằng tải, giới hạn connection, session state và reconnect.
- Bảo vệ endpoint bằng xác thực, kiểm tra Origin, giới hạn truy cập và logging.
- Kiểm thử handshake, dữ liệu hai chiều, timeout, backend lỗi và graceful shutdown.

## 2. WebSocket bắt đầu bằng HTTP Upgrade

WebSocket chuẩn thường bắt đầu với một HTTP/1.1 request tương tự:

~~~http
GET /ws/chat HTTP/1.1
Host: chat.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app.example.test
~~~

Client yêu cầu chuyển từ HTTP sang WebSocket bằng các header:

| Header | Vai trò |
| --- | --- |
| Upgrade | Nêu giao thức muốn nâng cấp, trong trường hợp này là websocket. |
| Connection | Cho biết header Upgrade áp dụng cho hop kết nối HTTP hiện tại. |
| Sec-WebSocket-Key | Nonce do client tạo để server tính giá trị chấp nhận. |
| Sec-WebSocket-Version | Phiên bản giao thức WebSocket mà client yêu cầu. |
| Origin | Nguồn trang web khởi tạo kết nối; backend có thể dùng để kiểm tra chính sách truy cập. |

Nếu backend chấp nhận handshake, nó trả response:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
~~~

Sau response 101, kết nối được chuyển sang WebSocket. Dữ liệu tiếp theo không còn là chuỗi HTTP request/response thông thường; hai phía trao đổi các WebSocket frame trên cùng kết nối TCP.

### 2.1. Vì sao Nginx phải chuyển tiếp header rõ ràng?

Các header **Upgrade** và **Connection** là hop-by-hop headers. Nginx không tự động chuyển tiếp chúng như các end-to-end header thông thường. Cần cấu hình:

~~~nginx
proxy_http_version 1.1;
proxy_set_header Upgrade $http_upgrade;
proxy_set_header Connection $connection_upgrade;
~~~

- **proxy_http_version 1.1**: dùng HTTP/1.1 ở chặng Nginx → backend.
- **$http_upgrade**: giá trị Upgrade client gửi đến Nginx.
- **$connection_upgrade**: biến do map tạo ra để chọn giá trị Connection tương ứng.

Chỉ thêm header Upgrade mà thiếu Connection phù hợp có thể làm backend không nhận diện request nâng cấp. Chỉ đặt Connection thành upgrade cho mọi request HTTP cũng không phù hợp, vì các request không yêu cầu nâng cấp không nên bị gửi một header Upgrade giả.

### 2.2. WebSocket không phải HTTP polling

| Mô hình | Cách trao đổi | Đặc điểm |
| --- | --- | --- |
| HTTP polling | Client gửi request định kỳ | Mỗi lần hỏi thường là một HTTP request riêng. |
| Long polling | Client gửi request và server giữ đến khi có dữ liệu hoặc hết hạn | Sau response, client thường phải gửi request mới. |
| WebSocket | Handshake HTTP rồi chuyển thành kết nối hai chiều | Hai phía có thể gửi frame trên cùng kết nối đang mở. |
| Server-Sent Events | Một HTTP response stream từ server tới client | Luồng một chiều server → client; client gửi dữ liệu qua HTTP riêng. |

WebSocket phù hợp với chat, thông báo thời gian thực, dashboard cập nhật liên tục, game nhiều người chơi và ứng dụng cộng tác. Nó cũng tiêu thụ tài nguyên connection lâu hơn HTTP request ngắn, nên cần quản lý giới hạn và thời gian sống.

## 3. Cấu hình map và upstream đúng vị trí

Chỉ thị **map** thuộc ngữ cảnh **http**, không đặt bên trong server hoặc location. Nó tạo biến được tính dựa trên giá trị đầu vào.

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ""      close;
    }

    upstream websocket_backend {
        server 10.20.1.11:9000;
        server 10.20.1.12:9000;
    }

    server {
        listen 8080;
        server_name ws.example.test;

        location /ws/ {
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;

            proxy_set_header Host $host;
            proxy_pass http://websocket_backend;
        }
    }
}
~~~

Cách hoạt động của map:

| Giá trị đầu vào | Giá trị Connection được tạo | Ý nghĩa |
| --- | --- | --- |
| Client gửi Upgrade có giá trị, ví dụ websocket | upgrade | Cho phép handshake nâng cấp ở chặng upstream. |
| Client không gửi Upgrade | close | Không yêu cầu giữ kết nối theo kiểu Upgrade. |

Cấu hình này là mẫu phổ biến cho HTTP/1.1 WebSocket proxy. Với request thông thường không có header Upgrade, biến Connection trả về close theo cấu hình map; backend xử lý request HTTP bình thường. Với request WebSocket, Nginx chuyển tiếp giá trị Upgrade và Connection phù hợp.

### 3.1. Vì sao không đặt Connection upgrade cố định cho mọi location?

Cấu hình:

~~~nginx
proxy_set_header Connection upgrade;
~~~

có thể khiến cả request không yêu cầu WebSocket cũng mang header Connection: upgrade. Điều đó không phản ánh đúng ngữ nghĩa request và có thể gây hành vi bất ngờ ở backend hoặc middleware.

Dùng map giúp chỉ gửi giá trị upgrade khi client thực sự gửi header Upgrade. Có thể dùng cùng map ở các location WebSocket thuộc một server hoặc nhiều server trong cùng khối http.

### 3.2. Không bỏ quên kế thừa proxy_set_header

Nếu một location khai báo một hoặc nhiều chỉ thị proxy_set_header, các chỉ thị cùng loại ở cấp cha không tự động được kế thừa từng dòng như nhiều người thường nghĩ. Hãy đặt đầy đủ các header cần thiết ở location hoặc tổ chức include dùng chung đã được kiểm tra.

Ví dụ:

~~~nginx
server {
    listen 8080;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

    location /ws/ {
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        # Khai báo lại các header cần có ở location này.
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

        proxy_pass http://websocket_backend;
    }
}
~~~

Nếu dùng snippet include, kiểm tra nội dung snippet và vị trí include để chắc chắn không bỏ sót header hoặc vô tình ghi đè Connection.

## 4. Cấu hình reverse proxy WebSocket hoàn chỉnh

Ví dụ sau phục vụ WebSocket ở path **/ws/** và phân phối kết nối mới tới một trong hai backend.

~~~nginx
worker_processes auto;

events {
    worker_connections 2048;
}

http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ""      close;
    }

    upstream websocket_backend {
        least_conn;

        server 10.20.1.11:9000 max_fails=2 fail_timeout=10s;
        server 10.20.1.12:9000 max_fails=2 fail_timeout=10s;
    }

    log_format websocket_access
        'client=$remote_addr host=$host '
        'request="$request" status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'request_time=$request_time '
        'connection=$connection '
        'connection_requests=$connection_requests';

    server {
        listen 8080;
        server_name ws.example.test;

        access_log /var/log/nginx/websocket-access.log websocket_access;

        location /ws/ {
            proxy_pass http://websocket_backend;

            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 5s;
            proxy_send_timeout 1h;
            proxy_read_timeout 1h;
        }
    }
}
~~~

Các phần:

- **map** tạo biến Connection có điều kiện.
- **upstream websocket_backend** định nghĩa các backend nhận kết nối mới.
- **least_conn** là ví dụ thuật toán lựa chọn peer; nó không đo CPU hay số message đang chờ trong ứng dụng.
- **proxy_pass** chuyển request tới upstream.
- **proxy_http_version 1.1** và hai header Upgrade/Connection thực hiện handshake.
- **proxy_send_timeout** và **proxy_read_timeout** được đặt dài hơn HTTP API ngắn để phù hợp kết nối sống lâu.
- **log_format** ghi thông tin handshake và kết nối để điều tra.

Địa chỉ IP và hostname là dữ liệu ví dụ. Khi triển khai thật, thay bằng backend có thể truy cập từ Nginx, kiểm tra firewall, readiness, xác thực, TLS và quyền ghi log.

### 4.1. Vì sao không cần keepalive cache cho tunnel?

Khi handshake thành công, Nginx giữ một kết nối upstream đang hoạt động làm tunnel cho WebSocket. Nó không phải một HTTP connection đã hoàn tất request và đang idle trong cache upstream keepalive.

Chỉ thị upstream **keepalive 32** chủ yếu lưu các kết nối HTTP upstream đã hoàn tất request để tái sử dụng. Nó không phải cơ chế giữ hoặc chia sẻ các WebSocket đang mở. Một kết nối WebSocket tồn tại lâu được quản lý như kết nối đang hoạt động.

### 4.2. HTTP endpoint và WebSocket endpoint có thể cùng một server

~~~nginx
server {
    listen 8080;
    server_name app.example.test;

    location /api/ {
        proxy_pass http://http_api;
    }

    location /ws/ {
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_pass http://websocket_backend;
    }
}
~~~

Một virtual host có thể phục vụ HTTP API và WebSocket ở các location khác nhau. Đừng áp header Connection upgrade toàn server nếu chỉ một endpoint dùng WebSocket.

## 5. proxy_pass và cách giữ URI

Path mà backend nhận phụ thuộc cách viết **proxy_pass** và quy tắc location.

### 5.1. Giữ nguyên prefix

~~~nginx
location /ws/ {
    proxy_pass http://websocket_backend;
}
~~~

Khi client gọi **/ws/chat?room=42**, backend thông thường nhận URI **/ws/chat?room=42**, nếu không có rewrite khác.

### 5.2. Thay prefix bằng URI

~~~nginx
location /ws/ {
    proxy_pass http://websocket_backend/socket/;
}
~~~

Trong trường hợp location prefix này, phần khớp **/ws/** được thay bằng **/socket/**. Backend có thể nhận **/socket/chat?room=42**.

### 5.3. Sai path khiến handshake trả 404

Nếu backend chỉ đăng ký route **/socket**, nhưng Nginx chuyển **/ws/socket** do proxy_pass không có URI thay thế như người cấu hình tưởng, backend có thể trả 404 thay vì 101.

Khi chẩn đoán, kiểm tra đồng thời:

- Request URI client gửi.
- Location Nginx chọn.
- URI sau rewrite/proxy_pass.
- Route WebSocket backend thực sự đăng ký.
- Host header và Origin backend kiểm tra.

Đừng sửa lỗi 404 bằng cách thay đổi Upgrade header nếu path thực tế mới là nguyên nhân.

## 6. HTTPS phía client và WSS tới backend

WebSocket bảo mật trên trình duyệt thường dùng URL **wss://**. Có hai chặng TLS có thể được triển khai khác nhau:

~~~text
Browser -- WSS/TLS --> Nginx -- WS/HTTP --> Backend
~~~

Nginx kết thúc TLS ở edge, sau đó chuyển tiếp HTTP/1.1 Upgrade trong mạng nội bộ. Nếu chính sách yêu cầu mã hóa cả chặng backend, Nginx có thể kết nối HTTPS tới upstream.

### 6.1. TLS kết thúc tại Nginx

~~~nginx
server {
    listen 443 ssl;
    server_name ws.example.com;

    ssl_certificate /etc/nginx/tls/ws-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/ws-privkey.pem;

    location /ws/ {
        proxy_pass http://websocket_backend;

        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        proxy_set_header Host $host;
        proxy_read_timeout 1h;
        proxy_send_timeout 1h;
    }
}
~~~

Client dùng **wss://ws.example.com/ws/**, còn Nginx nói HTTP với backend. Cần bảo vệ mạng nội bộ và xác định mức rủi ro của dữ liệu truyền trên chặng này.

### 6.2. TLS cả chặng Nginx tới backend

~~~nginx
upstream secure_websocket_backend {
    server ws1.internal.example:9443;
    server ws2.internal.example:9443;
}

server {
    listen 443 ssl;
    server_name ws.example.com;

    ssl_certificate /etc/nginx/tls/ws-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/ws-privkey.pem;

    location /ws/ {
        proxy_pass https://secure_websocket_backend;

        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        proxy_set_header Host ws.internal.example;

        proxy_ssl_server_name on;
        proxy_ssl_name ws.internal.example;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;

        proxy_read_timeout 1h;
        proxy_send_timeout 1h;
    }
}
~~~

Tên upstream group **secure_websocket_backend** không nhất thiết là tên trong chứng thư. Cần đặt **proxy_ssl_name** đúng với SAN của backend, bật SNI khi cần và xác minh CA. Không tắt xác minh chứng thư chỉ để handshake hoạt động.

### 6.3. WSS không sửa được lỗi mixed content

Nếu một trang được tải qua HTTPS nhưng JavaScript mở **ws://** tới endpoint không mã hóa, trình duyệt có thể chặn theo chính sách bảo mật. Trang HTTPS thường phải dùng **wss://** cho WebSocket. Kiểm tra scheme mà frontend thực sự tạo, DNS, certificate chain và hostname.

## 7. Timeout cho kết nối WebSocket sống lâu

HTTP request ngắn có thể hoàn tất trong vài mili giây. WebSocket có thể tồn tại hàng phút hoặc hàng giờ mà không truyền message liên tục.

Chỉ thị thường cần xem xét:

| Chỉ thị | Hướng | Ý nghĩa |
| --- | --- | --- |
| **proxy_connect_timeout** | Nginx → backend | Thời gian chờ thiết lập kết nối upstream. |
| **proxy_send_timeout** | Nginx → backend | Khoảng thời gian tối đa giữa các lần ghi liên tiếp tới upstream. |
| **proxy_read_timeout** | Backend → Nginx | Khoảng thời gian tối đa giữa các lần đọc liên tiếp từ upstream. |

Giá trị mặc định thường gặp của **proxy_read_timeout** là 60 giây. Đây không phải giới hạn tổng tuổi thọ WebSocket. Nếu trong khoảng timeout không có dữ liệu đọc từ upstream, Nginx có thể đóng kết nối.

Ví dụ:

~~~nginx
location /ws/ {
    proxy_read_timeout 3600s;
    proxy_send_timeout 3600s;
    proxy_pass http://websocket_backend;
}
~~~

Chọn giá trị theo heartbeat, hạ tầng mạng và thời gian sống kỳ vọng. Đặt timeout rất dài không tự làm connection khỏe hơn; nếu backend chết mà không có dữ liệu, phát hiện có thể bị trì hoãn.

### 7.1. Heartbeat và ping/pong

WebSocket protocol định nghĩa control frames **Ping** và **Pong**. Backend hoặc thư viện WebSocket có thể định kỳ gửi Ping và phản hồi Pong để phát hiện connection còn sống.

Nếu backend gửi frame Ping thường xuyên hơn timeout đọc, Nginx có thể tiếp tục nhận dữ liệu và không coi kết nối là idle quá lâu. Khoảng heartbeat phải nhỏ hơn timeout của các lớp liên quan như Nginx, load balancer, firewall và NAT gateway.

**Browser WebSocket API không cung cấp phương thức JavaScript thông thường để tự gửi Ping control frame**; ứng dụng có thể dùng message heartbeat ở tầng ứng dụng, còn thư viện server quản lý Ping/Pong protocol. Không nhầm message JSON kiểu heartbeat với WebSocket Ping frame.

### 7.2. Phối hợp timeout giữa các lớp

~~~text
Backend heartbeat:              mỗi 20 giây
Nginx proxy_read_timeout:        75 giây
Load balancer idle timeout:      90 giây
Firewall/NAT idle timeout:      120 giây
~~~

Đây chỉ là ví dụ minh họa. Nên bảo đảm heartbeat có khoảng cách ngắn hơn timeout nhỏ nhất trên đường đi, có jitter hợp lý khi hàng nghìn client cùng kết nối và có cơ chế dọn connection ở backend.

Nếu load balancer bên ngoài có idle timeout 60 giây thì tăng Nginx lên 1 giờ không đủ; connection vẫn có thể bị lớp ngoài đóng sau 60 giây.

## 8. Cân bằng tải và trạng thái phiên

Một WebSocket được gắn với backend đã chọn trong suốt tunnel. Nginx không phân phối từng message qua các backend khác nhau.

~~~mermaid
flowchart TD
    C1["Client A"]
    C2["Client B"]
    N["Nginx upstream selector"]
    A["Backend A"]
    B["Backend B"]
    C1 --> N
    C2 --> N
    N -->|"Handshake A"| A
    N -->|"Handshake B"| B
    A -->|"Giữ tunnel A"| C1
    B -->|"Giữ tunnel B"| C2
~~~

Thuật toán như round robin hoặc **least_conn** có thể quyết định backend cho **kết nối mới**. Khi một kết nối được nâng cấp, nó tiếp tục gắn với peer đó cho tới khi đóng.

### 8.1. least_conn và kết nối dài

~~~nginx
upstream websocket_backend {
    least_conn;
    server 10.20.1.11:9000;
    server 10.20.1.12:9000;
    server 10.20.1.13:9000;
}
~~~

**least_conn** chọn server có số kết nối hoạt động ít hơn theo quy tắc upstream. Nó có thể hữu ích khi WebSocket connection tồn tại lâu và số lượng connection là chỉ số tải có ý nghĩa.

Tuy nhiên:

- Một connection có thể gửi rất nhiều message hoặc gần như không có traffic.
- Nginx không đo trực tiếp CPU, bộ nhớ, queue hoặc số subscription bên trong ứng dụng.
- Một số client gửi nhiều dữ liệu, số khác chỉ giữ kết nối idle.
- Khi backend restart, các connection đang mở trên backend đó sẽ bị ảnh hưởng.

Vì vậy hãy theo dõi cả **active connections**, message rate, queue depth, CPU, memory và độ trễ ứng dụng.

### 8.2. Một connection không đồng nghĩa một session bền vững

Backend A có thể lưu trạng thái chat trong RAM. Nếu WebSocket đứt và client reconnect, Nginx có thể chọn backend B. B không có trạng thái A nếu hệ thống không đồng bộ.

Để hỗ trợ reconnect, ứng dụng nên dùng:

- Session hoặc room state ở kho dùng chung.
- Message ID/sequence number.
- Resume token hoặc cursor để client tiếp tục từ vị trí đã nhận.
- Idempotency hoặc deduplication nếu client có thể gửi lại message.
- Cơ chế xác thực lại khi reconnect.

**IP hash hoặc sticky routing có thể hỗ trợ affinity**, nhưng không thay thế state store chung và không bảo đảm người dùng giữ nguyên backend sau lỗi.

### 8.3. Backend lỗi và retry

Nếu backend từ chối handshake trước khi trả 101, Nginx có thể xử lý lỗi như một HTTP upstream response theo điều kiện proxy tương ứng. Nhưng sau khi đã gửi 101 và tunnel đã mở, lỗi backend làm connection đóng; Nginx không thể tạo tunnel mới trên backend khác mà vẫn giữ nguyên WebSocket session.

Client cần phát hiện close/error và reconnect theo chính sách có backoff. Không để hàng nghìn client reconnect đồng thời không giới hạn vì có thể tạo reconnect storm.

## 9. Bảo vệ endpoint WebSocket

WebSocket là kết nối lâu sống và có thể truy cập các chức năng nhạy cảm. Việc handshake thành công không có nghĩa client đã được phép tham gia mọi room hoặc gửi mọi message.

### 9.1. Kiểm tra Origin

Trình duyệt gửi header **Origin** khi khởi tạo WebSocket. Backend nên kiểm tra Origin theo allowlist phù hợp, đặc biệt khi xác thực dựa trên cookie phiên. Điều này giúp giảm rủi ro Cross-Site WebSocket Hijacking (CSWSH).

Có thể kiểm tra ở Nginx hoặc backend. Ví dụ map allowlist trong Nginx:

~~~nginx
http {
    map $http_origin $ws_origin_allowed {
        default 0;
        "https://app.example.com" 1;
        "https://admin.example.com" 1;
    }

    map $http_upgrade $connection_upgrade {
        default upgrade;
        "" close;
    }

    server {
        listen 443 ssl;
        server_name ws.example.com;

        location /ws/ {
            if ($ws_origin_allowed = 0) {
                return 403;
            }

            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_pass http://websocket_backend;
        }
    }
}
~~~

Ví dụ này chủ động **từ chối Origin vắng mặt hoặc không nằm trong allowlist**. Nếu hệ thống có client không phải trình duyệt, hãy định nghĩa chính sách riêng; không tự động cho phép mọi Origin chỉ để làm cho công cụ test hoạt động.

Origin không phải bằng chứng xác thực danh tính. Client không phải trình duyệt có thể tự tạo header này. Backend vẫn cần xác thực token/cookie và phân quyền từng hành động.

### 9.2. Xác thực và phân quyền

Một số lựa chọn:

- Cookie session bảo mật, có Secure/HttpOnly/SameSite phù hợp.
- Token ngắn hạn trong handshake theo thiết kế client và backend.
- Xác thực ở endpoint HTTP trước khi upgrade.
- Kiểm tra quyền theo room, channel, tenant và message ở tầng ứng dụng.

Không ghi token, cookie hoặc nội dung message nhạy cảm vào access log. Nếu dùng query string chứa token, URL có thể xuất hiện trong log/proxy analytics; nên cân nhắc cách truyền credential an toàn hơn.

### 9.3. Giới hạn kết nối và tốc độ

Nginx có thể giới hạn số kết nối đồng thời theo IP bằng **limit_conn**, hoặc giới hạn tốc độ handshake/request bằng **limit_req**. Các chỉ thị này cần khai báo vùng trạng thái ở ngữ cảnh phù hợp.

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=ws_per_ip:10m;
    limit_req_zone $binary_remote_addr zone=ws_handshake:10m rate=5r/s;

    map $http_upgrade $connection_upgrade {
        default upgrade;
        "" close;
    }

    upstream websocket_backend {
        server 10.20.1.11:9000;
        server 10.20.1.12:9000;
    }

    server {
        listen 8080;

        location /ws/ {
            limit_conn ws_per_ip 20;
            limit_req zone=ws_handshake burst=10 nodelay;

            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;

            proxy_pass http://websocket_backend;
        }
    }
}
~~~

Các giá trị 20 connection/IP và 5 request/giây chỉ là ví dụ. Nếu nhiều người dùng chia sẻ một NAT, giới hạn theo IP có thể ảnh hưởng cả văn phòng hoặc mạng di động. Khi cần quota theo tài khoản, backend phải quản lý danh tính đã xác thực.

**limit_req** kiểm soát tốc độ request/handshake, không giới hạn số message WebSocket bên trong một tunnel đã mở. Nginx HTTP request limiter không nhìn từng WebSocket message frame sau khi Upgrade. Muốn giới hạn message rate, kích thước message hoặc subscription, cần thực hiện ở ứng dụng hoặc gateway hiểu WebSocket.

### 9.4. Giới hạn payload

Nginx có thể áp giới hạn body trong giai đoạn HTTP handshake, nhưng payload WebSocket sau khi nâng cấp là dữ liệu tunnel, không phải các HTTP request body mới. Giới hạn message size, decompression, JSON depth và binary frame phải được kiểm soát tại WebSocket server/application.

## 10. HTTP/2, HTTP/3 và phạm vi của cấu hình Upgrade cổ điển

Cấu hình:

~~~nginx
proxy_http_version 1.1;
proxy_set_header Upgrade $http_upgrade;
proxy_set_header Connection $connection_upgrade;
~~~

minh họa cơ chế WebSocket cổ điển qua HTTP/1.1 Upgrade.

HTTP/2 không sử dụng các header hop-by-hop **Connection** và **Upgrade** theo cùng cách của HTTP/1.1. WebSocket qua HTTP/2 có cơ chế **Extended CONNECT** theo RFC 8441 và yêu cầu hỗ trợ tương ứng ở client, proxy và server.

Vì vậy:

- Không giả định việc bật HTTP/2 trên listener tự động làm cấu hình HTTP/1.1 Upgrade hỗ trợ WebSocket qua HTTP/2.
- Không gửi header Connection/Upgrade hop-by-hop theo cách HTTP/1.1 vào một request HTTP/2.
- Xác định client đang thương lượng HTTP/1.1 hay HTTP/2 và kiểm tra tính năng thực tế của phiên bản Nginx, module và upstream.
- Nếu dùng cấu hình classic WebSocket proxy, kiểm thử đường handshake HTTP/1.1 cụ thể thay vì suy ra từ việc website chính tải qua HTTP/2.

Không nên bật một tùy chọn giao thức chỉ vì tên có vẻ liên quan đến WebSocket. Hãy đối chiếu tài liệu phiên bản Nginx đang chạy và hỗ trợ RFC 8441 của toàn bộ đường đi.

## 11. Logging và giám sát kết nối WebSocket

Một log format cơ bản:

~~~nginx
http {
    log_format ws_access
        'time=$time_iso8601 '
        'client=$remote_addr '
        'host=$host '
        'request="$request" '
        'status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'request_time=$request_time '
        'connection=$connection '
        'connection_requests=$connection_requests '
        'bytes_sent=$bytes_sent';

    access_log /var/log/nginx/websocket-access.log ws_access;
}
~~~

Các biến:

| Biến | Ý nghĩa |
| --- | --- |
| **$status** | Status cuối Nginx trả về, handshake thành công thường là 101. |
| **$upstream_addr** | Backend được chọn/thử. |
| **$upstream_status** | Status upstream tương ứng. |
| **$request_time** | Thời gian xử lý request từ lúc Nginx đọc byte đầu tiên tới lúc kết thúc log request. Với WebSocket dài, thời gian có thể rất lớn. |
| **$connection** | Số thứ tự kết nối được Nginx gán trong worker. |
| **$connection_requests** | Số request trên kết nối client hiện tại. |
| **$bytes_sent** | Số byte Nginx gửi cho client theo request/kết nối được log. |

**Access log thường được ghi khi request kết thúc.** Với WebSocket sống lâu, log handshake có thể chỉ xuất hiện khi client/backend đóng tunnel. Nếu chỉ dựa vào access log, người vận hành có thể không thấy ngay số kết nối vừa được mở.

### 11.1. Metric nên theo dõi

- Số WebSocket connections đang mở theo backend và theo Nginx instance.
- Số handshake thành công (101), thất bại (4xx/5xx) và tỷ lệ lỗi.
- Connection duration và số lần disconnect.
- Reconnect rate, reconnect storm và số client bị mất kết nối đồng thời.
- Message rate/byte rate và queue depth ở ứng dụng.
- CPU, memory, file descriptors và network throughput.
- Lỗi timeout, upstream reset, backend shutdown và TLS handshake failure.

Nginx **stub_status** cung cấp số liệu tổng quan về kết nối Nginx, nhưng không tự cung cấp đầy đủ số WebSocket theo room/user/backend. Cần kết hợp log, metrics backend và hệ thống observability.

### 11.2. Logging riêng cho handshake và kết thúc tunnel

Nếu cần đo số kết nối hiện mở theo thời gian thực, không thể chỉ đếm access log cuối request. Dùng metric tăng khi handshake thành công và giảm khi connection đóng ở backend/application, hoặc hệ thống giám sát socket phù hợp.

Tránh ghi toàn bộ WebSocket frame vào access log. Nội dung có thể chứa tin nhắn riêng tư, token hoặc dữ liệu cá nhân. Log ID kết nối, trạng thái, số byte và mã close nếu ứng dụng cung cấp, với chính sách lưu trữ phù hợp.

## 12. Graceful shutdown và triển khai backend

WebSocket connection có thể tồn tại lâu hơn chu kỳ deploy của backend. Khi rollout, cần tránh dừng backend cũ đột ngột mà không có kế hoạch xử lý các tunnel đang mở.

Một quy trình triển khai có kiểm soát:

1. Đưa backend mới vào trạng thái ready.
2. Bắt đầu chuyển các handshake mới sang backend mới theo service discovery/load balancing.
3. Đánh dấu backend cũ không nhận connection mới theo cơ chế phù hợp.
4. Cho các WebSocket đang mở thời gian drain có giới hạn.
5. Gửi close frame hoặc thông báo reconnect nếu ứng dụng hỗ trợ.
6. Đóng các connection còn lại khi hết drain deadline.
7. Theo dõi reconnect và xác nhận client khôi phục session/message state.

Nginx không thể chuyển tunnel đang mở sang backend mới mà không có hỗ trợ từ ứng dụng. Graceful shutdown ở backend và reconnect/resume ở client là một phần của thiết kế.

### 12.1. Nginx reload

Reload Nginx tạo worker mới cho cấu hình mới và yêu cầu worker cũ graceful shutdown. Các WebSocket đang mở có thể giữ worker cũ tồn tại cho tới khi kết nối kết thúc hoặc bị đóng theo chính sách shutdown.

Vì vậy, khi thay đổi cấu hình Nginx, không nên mặc định toàn bộ WebSocket sẽ chuyển ngay sang worker mới. Theo dõi worker cũ, connection duration và giới hạn thời gian shutdown theo nhu cầu vận hành.

### 12.2. Client reconnect có backoff

Nếu backend đóng kết nối, client nên thử lại với backoff và jitter:

~~~text
Lần 1: chờ khoảng 1 giây
Lần 2: chờ khoảng 2 giây
Lần 3: chờ khoảng 4 giây
...
Có giới hạn tối đa và jitter ngẫu nhiên
~~~

Đây là ví dụ minh họa, không phải lịch cố định. Client cần phân biệt close bình thường, lỗi xác thực, lỗi policy và lỗi tạm thời; không retry vô hạn khi server trả lỗi vĩnh viễn.

## 13. Lab: dựng endpoint WebSocket sau Nginx

Lab sử dụng một ứng dụng WebSocket test ở **127.0.0.1:9001** và Nginx lắng nghe ở **127.0.0.1:8080**. Ứng dụng backend phải có route **/ws/**, hỗ trợ WebSocket RFC 6455 và trả 101 khi handshake hợp lệ.

### 13.1. Điều kiện lab

- Nginx có HTTP proxy module.
- Có backend WebSocket test độc lập; ví dụ dùng ứng dụng Node.js/Python hoặc server demo đã được cài trong môi trường lab.
- Cổng **8080** và **9001** đang rảnh.
- Backend có thể echo lại message để xác nhận dữ liệu hai chiều.
- Người học có quyền chạy Nginx và xem access/error log.

Không giả định Nginx tự cung cấp WebSocket application. Backend phải được chạy riêng và biết xử lý route/handshake.

### 13.2. Cấu hình Nginx

~~~nginx
worker_processes 1;

events {
    worker_connections 1024;
}

http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        "" close;
    }

    upstream ws_lab_backend {
        server 127.0.0.1:9001;
    }

    log_format ws_lab
        'request="$request" status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'request_time=$request_time '
        'connection=$connection bytes_sent=$bytes_sent';

    server {
        listen 127.0.0.1:8080;
        server_name localhost;

        access_log /var/log/nginx/ws-lab-access.log ws_lab;

        location /ws/ {
            proxy_pass http://ws_lab_backend;

            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;

            proxy_set_header Host $host;
            proxy_read_timeout 90s;
            proxy_send_timeout 90s;
        }

        location = /health {
            default_type text/plain;
            return 200 "nginx-ok\n";
        }
    }
}
~~~

Cấu hình chỉ bind loopback để tránh vô tình công khai endpoint lab. Nếu Nginx đã có cấu hình chính, đừng ghi đè toàn bộ file đang dùng; hãy tích hợp các block vào đúng ngữ cảnh của bản lab riêng.

### 13.3. Kiểm tra cấu hình và backend

~~~bash
# Kiểm tra cấu hình.
sudo nginx -t

# Chỉ reload instance lab sau khi test thành công.
sudo nginx -s reload

# Kiểm tra HTTP endpoint nội bộ của Nginx.
curl -i http://127.0.0.1:8080/health
~~~

Xác nhận backend đang lắng nghe **127.0.0.1:9001** và route **/ws/** hoạt động trực tiếp trong môi trường lab. Nếu backend chỉ bind một interface khác hoặc chạy trong container riêng, điều chỉnh địa chỉ upstream phù hợp.

### 13.4. Thử handshake

Dùng một WebSocket client như trình duyệt, wscat hoặc công cụ kiểm thử tương thích. Kết nối tới:

~~~text
ws://127.0.0.1:8080/ws/
~~~

Khi backend chấp nhận handshake, client phải báo kết nối mở; ở Nginx access log, status handshake thường là **101**. Sau đó gửi một message text và xác nhận backend echo lại message.

Nếu test qua TLS ở môi trường có chứng thư hợp lệ, dùng URL **wss://** thay vì **ws://**.

### 13.5. Kiểm tra header và URI

Nếu handshake thất bại:

1. Kiểm tra client có gửi Upgrade: websocket hay không.
2. Kiểm tra map có tạo Connection: upgrade hay không.
3. Kiểm tra Nginx dùng proxy_http_version 1.1.
4. Kiểm tra backend nhận đúng path /ws/.
5. Kiểm tra Host và Origin có được backend chấp nhận.
6. Xem backend có trả 101 hay trả 301/400/401/403/404/426/500.
7. Đối chiếu Nginx error log và access log.

### 13.6. Thử timeout

Trong môi trường lab, giảm tạm **proxy_read_timeout** xuống một giá trị ngắn để quan sát kết nối idle bị đóng khi không có dữ liệu đọc từ upstream. Sau đó cấu hình backend heartbeat hoặc tăng timeout phù hợp và thử lại.

Không áp timeout cực ngắn lên production khi chưa hiểu lượng client idle, heartbeat và timeout của các lớp mạng trung gian.

### 13.7. Thử backend mất kết nối

Đóng backend test một cách có kiểm soát. Quan sát:

- WebSocket đang mở nhận close/error ở client.
- Nginx ghi lỗi upstream tương ứng.
- Nginx không tự chuyển tunnel hiện tại sang backend khác.
- Client reconnect có thể tạo handshake mới và được chọn backend còn khả dụng.
- Ứng dụng có khôi phục session/message state hay không.

Không dừng backend production để làm bài thực hành.

## 14. Troubleshooting: lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Handshake trả 400 hoặc 426 | Thiếu Upgrade/Connection, sai HTTP version hoặc backend yêu cầu header khác | Kiểm tra request/response headers và proxy_http_version. |
| Handshake trả 404 | URI sau proxy_pass không khớp route backend | So location, proxy_pass có URI thay thế và route ứng dụng. |
| Handshake trả 301/302 | Backend hoặc virtual host redirect endpoint | Kiểm tra Host, scheme, path và chính sách redirect. |
| Handshake trả 401/403 | Thiếu cookie/token hoặc Origin không nằm allowlist | Kiểm tra auth, Origin và log backend. |
| Nginx trả 502 | Backend không lắng nghe, kết nối bị reset hoặc response handshake không hợp lệ | Kiểm tra upstream address, backend logs, TCP connectivity và error log. |
| Nginx trả 504 | Kết nối hoặc đọc upstream timeout | Phân biệt connect timeout với read timeout; kiểm tra backend. |
| Kết nối mở rồi đóng sau khoảng 60 giây | proxy_read_timeout mặc định hoặc timeout middlebox | Kiểm tra heartbeat và idle timeout trên mọi lớp. |
| Chỉ một số client kết nối được | Origin, cookie, TLS, DNS, IPv6 hoặc proxy network khác nhau | So handshake headers, endpoint và browser console. |
| Browser báo mixed content | Trang HTTPS cố mở ws:// | Chuyển frontend sang wss:// và kiểm tra chứng thư. |
| Nginx có status 101 nhưng không thấy access log ngay | Access log thường ghi khi request/kết nối hoàn tất | Quan sát backend/connection metrics và chờ tunnel đóng. |
| Một backend bị quá tải dù least_conn | Một số connection có message rate/CPU rất cao | Đo message rate, queue, CPU và active connections theo node. |
| Reconnect storm sau rollout | Nhiều client cùng reconnect tức thì | Dùng backoff/jitter, drain có kiểm soát và capacity planning. |
| Client reconnect sang node khác rồi mất room/session | State chỉ nằm trong RAM backend cũ | Dùng shared state, resume token, sequence number và session store. |
| WebSocket qua HTTP/2 không hoạt động với config Upgrade | Cấu hình classic dùng HTTP/1.1 hop-by-hop headers | Xác định protocol frontend và hỗ trợ Extended CONNECT thực tế. |
| Connection bị đóng dù Nginx timeout dài | Load balancer/firewall/NAT/backend có idle timeout ngắn hơn | Đối chiếu timeout mọi lớp và heartbeat. |
| WebSocket hoạt động trực tiếp nhưng lỗi qua Nginx | Sai path, Host, Origin, header hoặc proxy timeout | So request trực tiếp với request backend nhận từ Nginx. |

### Quy trình chẩn đoán theo thứ tự

1. Xác định URL client dùng: **ws://** hay **wss://**, hostname, port và path.
2. Xác nhận DNS và TLS certificate nếu dùng WSS.
3. Kiểm tra Nginx chọn đúng server_name và location.
4. Kiểm tra map, Upgrade, Connection và proxy_http_version.
5. Đối chiếu URI backend thực sự nhận.
6. Xem status handshake: 101, 400, 401, 403, 404, 426 hay 5xx.
7. Kiểm tra backend có chấp nhận Origin, cookie/token và Host không.
8. Nếu kết nối mở rồi đóng, xem heartbeat và timeout nhỏ nhất trên đường đi.
9. Nếu backend lỗi, xác định lỗi trước hay sau 101; sau 101 cần reconnect chứ không retry tunnel.
10. Nếu tải lệch, đo active connections và message rate theo backend.
11. Nếu sau deploy mất session, kiểm tra shared state và cơ chế resume.
12. Kiểm tra error log, access log và metric mà không ghi lộ nội dung message/credential.

## 15. Những quyết định thiết kế trước production

### 15.1. Tách endpoint WebSocket khỏi HTTP API nếu cần

Tách path hoặc hostname giúp đặt timeout, authentication, connection limit và logging riêng. Ví dụ:

~~~text
https://app.example.com/api/...
wss://ws.example.com/ws/...
~~~

Điều này cũng giúp áp dụng chính sách CDN, firewall và rate limit khác nhau. Tuy nhiên, tách hostname không thay thế kiểm tra Origin, xác thực hoặc phân quyền.

### 15.2. Xác định chính sách kết nối và reconnect

Trước khi triển khai, cần biết:

- Một người dùng có thể mở bao nhiêu connection?
- Một account có được kết nối từ nhiều thiết bị không?
- Connection idle tối đa bao lâu?
- Server gửi Ping/Pong hoặc heartbeat ứng dụng theo chu kỳ nào?
- Client reconnect khi nào và có backoff/jitter không?
- Session và message sequence được lưu ở đâu?
- Khi backend deploy, client có nhận close code và hướng dẫn reconnect không?

### 15.3. Tài nguyên và scale

Mỗi WebSocket connection tiêu thụ file descriptor, memory, socket buffer và một phần tài nguyên ứng dụng. Nginx cần đủ **worker_connections**, giới hạn file descriptor của process/OS và năng lực network. Con số worker_connections không đồng nghĩa số WebSocket tối đa vì còn các socket client, upstream và connection khác.

Đo trên staging:

- Concurrent connections ở mức bình thường và đỉnh.
- Memory trên mỗi connection ở Nginx và backend.
- Message throughput và payload size.
- CPU khi broadcast tới nhiều subscriber.
- Reconnect sau sự cố hoặc deploy.
- File descriptor và socket backlog.
- Độ trễ p95/p99 của message.

Không đặt giới hạn cao hơn năng lực backend chỉ vì Nginx có thể giữ nhiều socket.

### 15.4. Không cache WebSocket handshake như response API thông thường

WebSocket endpoint là request nâng cấp giao thức, không phải nội dung GET thông thường để cache như HTML/JSON. Không cấu hình proxy_cache cho handshake như một API response có thể chia sẻ giữa người dùng. Cache nội dung HTTP ở các location khác vẫn có thể dùng riêng.

### 15.5. Bảo vệ message ở ứng dụng

Nginx nhìn thấy handshake và tunnel bytes, nhưng không tự hiểu quyền nghiệp vụ của từng message. Backend cần kiểm tra:

- Danh tính và quyền room/channel ở mỗi hành động nhạy cảm.
- Kích thước frame/message và cấu trúc payload.
- Rate limit theo account, token hoặc tenant.
- Validation, encoding và chống injection.
- Close code, heartbeat, timeout và dọn tài nguyên.
- Quy tắc lưu trữ/log dữ liệu cá nhân.

## 16. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài 1. Hoàn thiện cấu hình Upgrade

Một location đang có:

~~~nginx
location /ws/ {
    proxy_pass http://ws_backend;
}
~~~

Hãy bổ sung **map**, **proxy_http_version 1.1**, **Upgrade** và **Connection** đúng cách. Giải thích vì sao map đặt ở http chứ không phải location và vì sao không gửi Connection: upgrade cho mọi request.

### Bài 2. Phân tích handshake

Client gửi request có Upgrade: websocket, Nginx chuyển tiếp đúng header nhưng backend trả 404. Hãy lập danh sách kiểm tra URI, proxy_pass, Host, route backend và Origin. Vì sao đây có thể không phải lỗi cấu hình Upgrade?

### Bài 3. Timeout và heartbeat

Một WebSocket bị đóng gần như chính xác sau 60 giây không có message. Hãy phân biệt proxy_read_timeout, idle timeout của load balancer và heartbeat backend. Đề xuất cách đo để xác định lớp nào đóng trước.

### Bài 4. Cân bằng tải

Hai backend có số connection lần lượt 1.000 và 200. Backend thứ nhất xử lý message rất nhẹ, backend thứ hai xử lý message tốn CPU. Hãy phân tích vì sao least_conn không đủ để kết luận backend nào khỏe hơn. Đề xuất metric bổ sung.

### Bài 5. Session và reconnect

Client đang ở room chat trên backend A. Backend A restart, client reconnect và được Nginx chọn backend B. Hãy thiết kế session store, room membership, message sequence và resume token để client không mất message hoặc nhận trùng.

### Bài 6. Bảo mật Origin

Một website có cookie session đăng nhập và endpoint WebSocket. Vì sao phải kiểm tra Origin theo allowlist? Vì sao Origin không thay thế authentication? Xử lý ra sao với client native không gửi Origin?

### Bài 7. Giới hạn kết nối

Văn phòng có 500 người dùng đi qua cùng public IP NAT. Nginx đặt limit_conn theo IP là 20. Hãy phân tích ảnh hưởng và đề xuất kết hợp giới hạn ở Nginx với quota theo tài khoản ở backend.

### Bài 8. Deploy backend

Một backend có 10.000 WebSocket đang mở và cần rollout. Hãy lập kế hoạch readiness, ngừng nhận handshake mới, drain, close frame, reconnect backoff và xác nhận session state.

### Câu hỏi tự kiểm tra

1. WebSocket handshake cổ điển bắt đầu bằng HTTP method nào và thường kết thúc thành công với status nào?
2. Vì sao Nginx không tự chuyển tiếp Upgrade và Connection như end-to-end headers?
3. map tạo biến Connection như thế nào khi client có/không có Upgrade?
4. Vì sao cần proxy_http_version 1.1 cho cấu hình Upgrade cổ điển?
5. Sau status 101, Nginx chuyển sang vai trò gì?
6. proxy_read_timeout đo khoảng thời gian nào?
7. Backend gửi Ping định kỳ có tác dụng gì với timeout đọc?
8. Vì sao access log có thể chỉ xuất hiện khi WebSocket đóng?
9. least_conn chọn backend theo chỉ số nào và không đo chỉ số nào?
10. Vì sao một WebSocket đang mở không thể live-migrate sang backend khác?
11. Tại sao cần kiểm tra Origin khi dùng cookie session?
12. Origin có thể thay thế authentication không?
13. limit_req có giới hạn từng WebSocket message sau handshake không?
14. Vì sao trang HTTPS nên dùng wss://?
15. Cấu hình HTTP/1.1 Upgrade có đồng nghĩa hỗ trợ WebSocket qua HTTP/2 Extended CONNECT không?
16. Khi backend restart, client cần cơ chế gì để resume?
17. keepalive cache khác một WebSocket tunnel đang hoạt động ở điểm nào?
18. Cần metric nào để biết hệ thống có chịu được số connection đỉnh?

## 17. Kiến thức cần ghi nhớ

- WebSocket cổ điển bắt đầu bằng HTTP/1.1 Upgrade; backend chấp nhận handshake bằng **101 Switching Protocols**, sau đó Nginx chuyển tiếp dữ liệu hai chiều trên tunnel.
- Nginx cần cấu hình **proxy_http_version 1.1**, **proxy_set_header Upgrade $http_upgrade** và **proxy_set_header Connection $connection_upgrade**; biến Connection thường được tạo bằng **map** trong ngữ cảnh http.
- Header Upgrade và Connection là hop-by-hop; không gửi Connection: upgrade cố định cho mọi request HTTP.
- **proxy_pass** quyết định URI backend nhận; kiểm tra path sau location, rewrite và URI thay thế.
- **proxy_read_timeout** là khoảng chờ giữa các lần đọc từ upstream, không phải tổng tuổi thọ kết nối. Heartbeat Ping/Pong hoặc message định kỳ phải phù hợp timeout nhỏ nhất trên đường đi.
- WebSocket được gắn với backend đã chọn trong suốt tunnel. Khi backend lỗi sau status 101, Nginx không thể chuyển tunnel đang mở sang peer khác; client phải reconnect và ứng dụng cần resume state.
- Bảo vệ endpoint bằng TLS/WSS, authentication, Origin allowlist, giới hạn kết nối/handshake và kiểm tra message ở backend. Origin không thay thế authentication.
- **limit_req** kiểm soát HTTP request/handshake, không giới hạn message frame sau khi tunnel mở.
- WebSocket connection đang mở không nằm trong idle upstream keepalive cache. WebSocket, SSE và gRPC có cơ chế kết nối/stream riêng.
- Access log thường được ghi khi request kết thúc; cần metrics kết nối đang mở, reconnect rate và message rate để quan sát theo thời gian thực.

### Tài liệu chính thức để đối chiếu

- Nginx — WebSocket proxying: https://nginx.org/en/docs/http/websocket.html
- Nginx — HTTP proxy module: https://nginx.org/en/docs/http/ngx_http_proxy_module.html
- Nginx — map directive: https://nginx.org/en/docs/http/ngx_http_map_module.html
- Nginx — limit_conn module: https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html
- Nginx — limit_req module: https://nginx.org/en/docs/http/ngx_http_limit_req_module.html
- RFC 6455 — The WebSocket Protocol: https://www.rfc-editor.org/rfc/rfc6455
- RFC 8441 — Bootstrapping WebSockets with HTTP/2: https://www.rfc-editor.org/rfc/rfc8441

Khi triển khai, đối chiếu phiên bản Nginx và giao thức client/backend thực tế. Các địa chỉ IP, hostname, timeout và giới hạn trong ví dụ chỉ là giá trị minh họa; cần kiểm thử với tải, heartbeat và chính sách bảo mật của hệ thống.
