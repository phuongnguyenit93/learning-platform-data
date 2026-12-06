# Kiểm tra bắt tay thất bại và kết nối bị ngắt qua reverse proxy

WebSocket bắt đầu bằng một **HTTP handshake**, sau đó nâng cấp kết nối thành một kênh hai chiều để client và server trao đổi frame trong thời gian dài. Khi đặt Nginx ở giữa, một kết nối WebSocket có hai chặng: **client → Nginx** và **Nginx → backend**. Nginx phải chuyển tiếp đúng các header Upgrade ở chặng backend, chọn đúng virtual host/location, duy trì kết nối đủ lâu và chuyển dữ liệu hai chiều sau khi bắt tay thành công.

Một trang web có thể tải bình thường nhưng WebSocket lại thất bại. Trình duyệt có thể nhận 404 vì route sai, 400 vì handshake không hợp lệ, 403 do Origin hoặc xác thực, 502 vì Nginx không kết nối được backend, hoặc nhận 101 rồi bị ngắt sau một khoảng idle. Những tình huống này có nguyên nhân khác nhau và cần được tách thành **lỗi trước khi nâng cấp** và **lỗi sau khi tunnel đã hình thành**.

Bài học thuộc chương **WebSocket**, module **NETWORK_PROXY_NGINX**. Nội dung tập trung vào bắt tay HTTP/1.1 Upgrade, mã 101, header hop-by-hop, cấu hình reverse proxy, TLS/WSS, timeout và heartbeat, load balancing, bảo mật Origin, logging và một lab echo server để tái hiện lỗi. Mục tiêu là xác định đúng tầng gây lỗi và giữ kết nối ổn định qua Nginx mà không làm mất các ràng buộc bảo mật.

## 1. WebSocket hoạt động qua reverse proxy như thế nào?

WebSocket cung cấp kênh hai chiều full-duplex. Sau khi bắt tay, client có thể gửi frame và server có thể chủ động gửi frame mà không phải mở một HTTP request mới cho từng message.

~~~mermaid
sequenceDiagram
    participant C as Browser / WebSocket client
    participant N as Nginx reverse proxy
    participant B as WebSocket backend
    C->>N: HTTP/1.1 GET + Upgrade: websocket
    N->>B: HTTP/1.1 GET + Upgrade: websocket
    B-->>N: 101 Switching Protocols
    N-->>C: 101 Switching Protocols
    Note over C,B: Kết nối được chuyển thành tunnel hai chiều
    C->>B: WebSocket frame
    B-->>C: WebSocket frame
    C->>B: Close frame
    B-->>C: Close frame
~~~

Nginx nhận HTTP request ở phía client, chuyển tiếp handshake tới upstream. Khi backend trả về **101 Switching Protocols** với các header hợp lệ, Nginx chuyển sang chế độ tunnel và chuyển dữ liệu hai chiều giữa hai kết nối.

Điều này khác với reverse proxy REST thông thường:

| REST/HTTP thông thường | WebSocket |
| --- | --- |
| Một request, một response theo HTTP | Một handshake, sau đó nhiều frame hai chiều |
| Kết nối có thể đóng sau response hoặc tái sử dụng bằng keepalive | Kết nối thường tồn tại lâu sau mã 101 |
| Nginx xử lý status/body HTTP | Sau 101, dữ liệu là WebSocket frames |
| Có thể chọn backend cho từng HTTP request | Backend được chọn khi thiết lập WebSocket; phiên đang mở không tự chuyển backend |
| Timeout thường gắn với request/response | Cần xét khoảng idle, heartbeat và vòng đời phiên |

### 1.1. Một phiên WebSocket có hai kết nối TCP

Trong reverse proxy HTTP, Nginx không chuyển nguyên socket client sang backend. Nó có:

~~~text
Client  <---- TCP/TLS connection A ---->  Nginx
Nginx   <---- TCP connection B -------->  Backend
~~~

Nếu client truy cập bằng **wss://**, chặng A dùng TLS. Chặng B có thể dùng HTTP plaintext trong mạng nội bộ hoặc TLS riêng tới backend. Hai chặng có vòng đời và cấu hình độc lập; backend không nhất thiết biết phiên client đã dùng TLS hay HTTP/2 ở phía trước.

### 1.2. WebSocket không phải cứ dùng HTTPS là hoạt động

HTTPS bảo vệ HTTP handshake và dữ liệu trên TLS, nhưng chưa bảo đảm:

- Nginx chuyển tiếp đúng header Upgrade/Connection.
- Location khớp đường dẫn WebSocket.
- Backend có endpoint WebSocket đúng path.
- Origin và thông tin xác thực được chấp nhận.
- Backend trả 101 thay vì 200/404/426.
- Các thiết bị trung gian không đóng phiên do idle timeout.
- Nginx và backend còn đủ connection/file descriptor.

Vì vậy, khi REST API thành công nhưng WebSocket lỗi, hãy kiểm tra riêng handshake và tunnel thay vì chỉ xác nhận chứng thư HTTPS frontend.

## 2. Bắt tay HTTP/1.1 Upgrade và mã 101

### 2.1. Request từ client

Một handshake WebSocket cổ điển qua HTTP/1.1 có dạng:

~~~http
GET /ws/ HTTP/1.1
Host: app.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app.example.test
~~~

Các thành phần quan trọng:

- **GET**: phương thức dùng trong handshake WebSocket cổ điển.
- **Upgrade: websocket**: client đề nghị chuyển giao thức.
- **Connection: Upgrade**: khai báo header hop-by-hop Upgrade có hiệu lực cho kết nối này.
- **Sec-WebSocket-Key**: nonce Base64 do client tạo cho handshake.
- **Sec-WebSocket-Version: 13**: phiên bản WebSocket phổ biến hiện nay.
- **Origin**: nguồn trang web khởi tạo kết nối; backend có thể dùng để kiểm tra chính sách.

Nginx cần chuyển tiếp các header Upgrade/Connection tới backend. Theo mặc định, các header hop-by-hop như Connection và Upgrade không được proxy tự động chuyển như header thông thường.

### 2.2. Response thành công

Backend trả:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
~~~

Mã **101** cho biết server chấp nhận chuyển giao thức. Giá trị Sec-WebSocket-Accept được tính từ key client theo quy tắc của WebSocket protocol; nó giúp client kiểm tra response thuộc handshake tương ứng. Client không nên coi status 200 là một handshake WebSocket thành công.

Sau khi nhận 101 hợp lệ, client và server trao đổi WebSocket frames. Nginx chuyển dữ liệu qua tunnel; các HTTP header handshake không còn được gửi lại cho từng message.

### HTTP/2 Extended CONNECT không phải HTTP/1.1 Upgrade

HTTP/2 không cho phép sử dụng các header hop-by-hop như **Connection** và **Upgrade** theo cách HTTP/1.1 làm. WebSocket qua HTTP/2 được chuẩn hóa bằng cơ chế **Extended CONNECT** (RFC 8441), trong đó client gửi pseudo-header CONNECT và protocol websocket thay vì request GET với Connection: Upgrade.

Cấu hình map/Upgrade ở phần trước là mẫu cho **WebSocket handshake HTTP/1.1 cổ điển**. Không giả định Nginx tự chuyển một Extended CONNECT thành HTTP/1.1 Upgrade hoặc hỗ trợ RFC 8441 ở mọi phiên bản/build. Nếu cần WebSocket qua HTTP/2, phải xác minh rõ khả năng của Nginx, client và backend trong phiên bản triển khai; nếu stack không hỗ trợ tương thích, cung cấp endpoint WebSocket qua HTTP/1.1 hoặc dùng gateway có hỗ trợ cơ chế cần thiết.

Handshake và WebSocket frame cũng là hai giai đoạn khác nhau. Sec-WebSocket-Key, Sec-WebSocket-Accept, Origin và subprotocol thuộc giai đoạn HTTP handshake. Sau 101, dữ liệu được trao đổi theo WebSocket framing; không dùng HTTP status để mô tả close code của một phiên đã hoạt động.

### 2.3. Vì sao 101 là dấu mốc quan trọng?

Trước 101:

- Request vẫn là HTTP.
- Có thể gặp lỗi route, xác thực, Origin, DNS, TCP, TLS hoặc response HTTP.
- Nginx có thể thử peer khác trong một số trường hợp lỗi trước khi gửi response cho client, nếu chính sách proxy cho phép.

Sau 101:

- Tunnel hai chiều đã hình thành.
- Nginx không đọc từng WebSocket message để chọn lại upstream.
- Một backend disconnect không thể được thay bằng peer khác để tiếp tục nguyên phiên.
- Muốn phục hồi cần client reconnect và ứng dụng khôi phục trạng thái theo thiết kế.

## 3. Cấu hình Nginx tối thiểu để proxy WebSocket

Nginx cần chuyển tiếp Upgrade và Connection một cách có điều kiện. Cấu hình thường dùng một chỉ thị map trong ngữ cảnh http:

~~~nginx
# Đặt trong http { ... }, không đặt trong location.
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
    server_name app.example.test;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/app.key;

    location /ws/ {
        proxy_pass http://websocket_pool;
        proxy_http_version 1.1;

        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_connect_timeout 3s;
        proxy_read_timeout 75s;
        proxy_send_timeout 75s;
    }
}
~~~

Đây là cấu hình minh họa khi Nginx trực tiếp nhận kết nối công khai. Nếu có CDN hoặc load balancer phía trước, cần xác định client IP/scheme từ proxy đáng tin cậy; không lấy mù quáng X-Forwarded-For do client tự gửi.

### 3.1. Giải thích các chỉ thị cốt lõi

| Chỉ thị | Tác dụng |
| --- | --- |
| **map $http_upgrade $connection_upgrade** | Chọn giá trị Connection theo việc request có Upgrade hay không |
| **proxy_http_version 1.1** | Dùng HTTP/1.1 khi Nginx gửi handshake tới backend |
| **proxy_set_header Upgrade** | Chuyển header Upgrade của client tới upstream |
| **proxy_set_header Connection** | Chuyển token Upgrade trong header hop-by-hop |
| **proxy_pass http://websocket_pool** | Chuyển handshake tới nhóm backend |
| **proxy_read_timeout** | Giới hạn khoảng chờ giữa các lần đọc dữ liệu từ upstream |
| **proxy_send_timeout** | Giới hạn khoảng chờ giữa các lần ghi request/dữ liệu tới upstream |

Hai header Upgrade và Connection phải được thiết lập ở phía Nginx → backend. Chỉ thêm Upgrade mà thiếu Connection: Upgrade có thể làm backend không nhận ra yêu cầu nâng cấp.

### 3.2. Vì sao dùng map?

Map cho phép Nginx chỉ gửi Connection: Upgrade khi client có header Upgrade. Với request HTTP thông thường, biến sẽ thành close theo ví dụ trên. Điều này tránh ép mọi request qua location dùng cùng Connection: Upgrade.

Nếu endpoint chỉ phục vụ WebSocket và không nhận request HTTP thông thường, có thể cấu hình giá trị cố định:

~~~nginx
location /ws/ {
    proxy_pass http://websocket_pool;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "Upgrade";
}
~~~

Map linh hoạt hơn khi một location phục vụ nhiều kiểu request hoặc khi muốn tái sử dụng cấu hình. Cần nhớ map được khai báo trong ngữ cảnh http.

### 3.3. proxy_pass và đường dẫn backend

Hai cấu hình sau có quy tắc URI khác nhau:

~~~nginx
location /ws/ {
    proxy_pass http://websocket_pool;
}
~~~

Với proxy_pass không có URI ở cuối, Nginx chuyển tiếp URI request ban đầu theo quy tắc proxy_pass.

~~~nginx
location /ws/ {
    proxy_pass http://websocket_pool/;
}
~~~

Với URI dấu slash cuối, phần URI khớp location có thể được thay bằng URI đã khai báo. Ví dụ client gọi /ws/chat thì backend có thể nhận /chat thay vì /ws/chat. Nếu backend chỉ đăng ký endpoint /ws/, cấu hình thứ hai có thể dẫn tới 404.

Hãy ghi rõ path mà backend mong đợi rồi kiểm thử request thực tế. Không thêm dấu slash cuối theo thói quen nếu chưa hiểu cách Nginx ghép URI.

## 4. Host, Origin, subprotocol và xác thực handshake

### 4.1. Host header chọn virtual host phía backend

Mặc định, Nginx có thể gửi Host theo tên upstream mà proxy_pass sử dụng. Nếu backend chọn virtual host theo Host, hãy đặt giá trị phù hợp:

~~~nginx
proxy_set_header Host ws.service.internal;
~~~

Nếu backend cần hostname public, có thể dùng $host. Giá trị đúng phụ thuộc hợp đồng giữa proxy và ứng dụng. Host HTTP không phải SNI của TLS; nếu upstream dùng HTTPS/WSS, tên SNI và xác minh certificate được cấu hình bằng nhóm proxy_ssl_*.

### 4.2. Origin là chính sách bảo vệ trình duyệt

Trình duyệt thường gửi header Origin khi mở WebSocket từ một trang web. Backend nên kiểm tra Origin theo allowlist, nhất là khi dùng cookie phiên đăng nhập. Nếu chấp nhận mọi Origin, website của kẻ tấn công có thể tìm cách mở kết nối WebSocket bằng thông tin xác thực sẵn có của người dùng, tạo nguy cơ Cross-Site WebSocket Hijacking.

Ví dụ allowlist ở Nginx:

~~~nginx
# Đặt trong http { ... }.
map $http_origin $ws_origin_allowed {
    default 0;
    "https://app.example.test" 1;
    "https://admin.example.test" 1;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    location /ws/ {
        if ($ws_origin_allowed = 0) {
            return 403;
        }

        proxy_pass http://websocket_pool;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;
    }
}
~~~

Đây là ví dụ chính sách chỉ cho phép hai Origin được nêu. Nếu có client không phải trình duyệt và không gửi Origin, cần quyết định rõ có cho phép trường hợp Origin rỗng hay không; không tự động mở rộng allowlist. Kiểm tra Origin **không phải xác thực người dùng**: client không phải trình duyệt có thể tự đặt header Origin. Vẫn cần session, token hoặc cơ chế xác thực ứng dụng.

### 4.3. CORS không thay thế kiểm tra Origin của WebSocket

WebSocket handshake không sử dụng cơ chế CORS preflight và quy trình response giống fetch/XHR thông thường. Cấu hình Access-Control-Allow-Origin không thay thế việc backend xác minh Origin trong handshake. Nên có chính sách rõ ở backend, có thể thêm kiểm soát ở Nginx theo nhu cầu.

### 4.4. Sec-WebSocket-Protocol

Client có thể đề nghị một hoặc nhiều subprotocol:

~~~http
Sec-WebSocket-Protocol: chat, superchat
~~~

Backend chọn một subprotocol phù hợp và trả lại trong response 101. Hai phía phải thống nhất giao thức message. Nginx thông thường chuyển các header này như header HTTP khác; nếu tự sửa hoặc xóa, client và backend có thể không thống nhất format.

### 4.5. Cookie và Authorization

Handshake có thể mang cookie hoặc Authorization header. Nginx cần chuyển tiếp chúng theo chính sách ứng dụng, đồng thời tránh ghi token/cookie vào access log. Backend phải xác thực trước khi trả 101; sau khi kết nối đã nâng cấp, HTTP middleware thông thường không còn được gọi cho từng WebSocket frame.

Nếu token hết hạn trong một phiên dài, ứng dụng cần định nghĩa cách re-authenticate, đóng kết nối hoặc cấp lại quyền. Không mặc định xác thực một lần lúc handshake sẽ phù hợp với mọi phiên kéo dài nhiều giờ.

## 5. WSS: TLS phía client và TLS phía upstream

WSS là WebSocket chạy trên TLS. Nếu browser dùng wss://, Nginx thường kết thúc TLS ở frontend rồi chuyển WebSocket tới backend qua HTTP hoặc HTTPS tùy thiết kế.

### 5.1. WSS frontend, WebSocket plaintext tới backend

~~~nginx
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
    }
}
~~~

Client mã hóa chặng tới Nginx. Nginx giải mã handshake/frame rồi gửi qua TCP nội bộ tới backend. Chỉ dùng mô hình này nếu mạng giữa Nginx và backend được bảo vệ và chính sách dữ liệu cho phép.

### 5.2. WSS frontend, WSS tới backend

~~~nginx
location /ws/ {
    proxy_pass https://websocket_tls_pool;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_set_header Host ws.service.internal;

    proxy_ssl_server_name on;
    proxy_ssl_name ws.service.internal;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/ca/websocket-root.pem;
    proxy_ssl_verify_depth 2;
}
~~~

Nginx là TLS client ở chặng upstream. HTTPS trong proxy_pass bảo vệ handshake và frame trên kết nối Nginx → backend; các chỉ thị proxy_ssl_* xác minh danh tính server. Chứng thư frontend và CA tin cậy upstream phục vụ hai mục tiêu riêng.

### 5.3. Không nhầm WSS reverse proxy với TLS passthrough

Với HTTP reverse proxy dùng proxy_pass https://, Nginx kết thúc TLS upstream rồi xử lý HTTP handshake. Với stream TCP passthrough, Nginx chuyển luồng TLS mà không đọc HTTP Upgrade, Origin hay path. Hai mô hình có khả năng chẩn đoán và chính sách bảo mật khác nhau.

## 6. Các mã lỗi thường gặp khi bắt tay

Handshake WebSocket thành công thường có status **101**. Các mã khác cần được phân loại theo nơi tạo response:

| Status/triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| **400 Bad Request** | Key/version/headers handshake sai, backend từ chối request | Kiểm tra Sec-WebSocket-Key, Version, Upgrade, Connection và backend log |
| **401 Unauthorized** | Thiếu hoặc hết hạn thông tin xác thực | Cookie, Authorization, token/session và middleware |
| **403 Forbidden** | Origin không được phép, ACL hoặc quyền truy cập sai | Origin allowlist, auth, IP policy |
| **404 Not Found** | Nginx location hoặc backend path sai | location, proxy_pass URI slash, Host và route backend |
| **426 Upgrade Required** | Backend mong Upgrade nhưng request tới backend không có header phù hợp | proxy_http_version, Upgrade, Connection |
| **301/302 Redirect** | URL bị chuyển hướng do HTTP→HTTPS, canonical path hoặc slash | Kiểm tra Location; WebSocket client không nhất thiết theo redirect như browser navigation |
| **200 OK** | Backend trả HTTP thường, không thực hiện Upgrade | Backend endpoint, Upgrade headers, middleware route |
| **502 Bad Gateway** | Backend từ chối kết nối, DNS/TLS lỗi, upstream đóng kết nối bất thường | Nginx error log, upstream_addr, TCP/TLS |
| **503 Service Unavailable** | Không có backend khả dụng hoặc ứng dụng từ chối phục vụ | upstream health, readiness, backend status |
| **504 Gateway Timeout** | Không kết nối hoặc không nhận dữ liệu đúng thời hạn | proxy_connect_timeout, proxy_read_timeout, proxy_send_timeout |
| **101 rồi đóng ngay** | Handshake thành công nhưng backend/app/client đóng phiên, subprotocol sai hoặc lỗi runtime | WebSocket close event, backend logs, frame và heartbeat |

Không kết luận status do Nginx tạo chỉ từ mã client nhận. Ví dụ, 403 có thể do Nginx Origin allowlist hoặc backend authorization; 502 có thể do DNS, TCP, TLS hoặc response upstream không hợp lệ. Cần đọc error log và upstream status.

### 6.1. 200 OK thay vì 101

Nếu client gửi Upgrade nhưng response là 200:

- Request có thể đã đi vào location HTTP thông thường.
- Backend route /ws/ không bật WebSocket handler.
- Nginx chưa chuyển tiếp Upgrade/Connection.
- Middleware backend đã xử lý request như REST và trả body bình thường.
- Một proxy khác phía trước đã loại bỏ header Upgrade.

Kiểm tra request mà backend thực sự nhận, không chỉ cấu hình trong file Nginx.

### 6.2. 404 do path mapping

Giả sử backend đăng ký /ws/ nhưng Nginx dùng:

~~~nginx
location /ws/ {
    proxy_pass http://websocket_pool/;
}
~~~

Khi client gọi /ws/, backend có thể nhận / thay vì /ws/. Nếu route backend chỉ chấp nhận /ws/, nó trả 404. Thử bỏ URI slash cuối ở proxy_pass hoặc viết rewrite rõ ràng theo hợp đồng route.

### 6.3. 502 do upstream TLS

Nếu proxy_pass dùng HTTPS, lỗi certificate verify, SNI hoặc TLS protocol có thể làm handshake upstream thất bại trước khi WebSocket 101. Khi đó kiểm tra:

- Nginx có gửi SNI phù hợp không.
- proxy_ssl_name có khớp SAN của certificate không.
- proxy_ssl_trusted_certificate có CA cần thiết không.
- Backend có gửi đủ intermediate và certificate còn hạn không.
- Backend có yêu cầu mTLS không.

Không tắt xác minh TLS chỉ để làm handshake WebSocket qua được; phải sửa đúng danh tính/chứng thư backend.

## 7. Kết nối bị ngắt sau khi nhận 101

Sau 101, cần chuyển từ chẩn đoán HTTP handshake sang chẩn đoán **phiên WebSocket dài hạn**.

### 7.1. Timeout mặc định của Nginx

Với proxy HTTP, **proxy_read_timeout** mặc định thông thường là 60 giây. Chỉ thị này giới hạn khoảng thời gian giữa hai lần đọc dữ liệu liên tiếp từ upstream. Nếu backend không gửi dữ liệu trong thời gian đó, Nginx có thể đóng kết nối.

Đây không phải tổng thời gian tối đa của WebSocket. Một kết nối có thể tồn tại nhiều giờ nếu vẫn có dữ liệu/heartbeat và các timeout trên toàn đường đi cho phép.

Ví dụ:

~~~nginx
location /ws/ {
    proxy_pass http://websocket_pool;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;

    proxy_read_timeout 75s;
    proxy_send_timeout 75s;
    send_timeout 75s;
}
~~~

Các giá trị 75 giây chỉ minh họa. Chọn timeout dựa trên heartbeat, idle timeout của load balancer/firewall/CDN và yêu cầu sản phẩm. Không đặt thời gian rất dài mà không tính đến connection capacity.

### 7.2. Phân biệt các timeout

| Chỉ thị | Hướng/đối tượng | Ý nghĩa |
| --- | --- | --- |
| **proxy_connect_timeout** | Nginx → upstream | Thời gian thiết lập kết nối tới backend |
| **proxy_send_timeout** | Nginx → upstream | Khoảng chờ giữa các lần ghi dữ liệu tới backend |
| **proxy_read_timeout** | Upstream → Nginx | Khoảng chờ giữa các lần đọc dữ liệu từ backend |
| **send_timeout** | Nginx → client | Khoảng chờ giữa các lần ghi response/frame tới client |
| **client_header_timeout** | Client → Nginx | Thời gian chờ nhận request header ban đầu |
| **client_body_timeout** | Client → Nginx | Thời gian giữa các lần đọc request body; không phải timeout frame WebSocket sau Upgrade |
| **keepalive_timeout** | Client HTTP keepalive | Thời gian giữ kết nối HTTP nhàn rỗi trước request tiếp theo; không phải timeout chính của tunnel WebSocket đang hoạt động |

Các timeout send/read của Nginx thường đo khoảng giữa các thao tác I/O, không phải tổng tuổi thọ phiên. Vì vậy, hãy xem log và xác định hướng không có dữ liệu thay vì tăng tất cả timeout cùng lúc.

### 7.3. Heartbeat bằng Ping/Pong

WebSocket protocol có control frame **Ping** và **Pong**. Một bên gửi Ping, bên kia nên phản hồi Pong. Heartbeat giúp:

- Phát hiện kết nối đã chết nhưng chưa nhận FIN/RST.
- Tạo lưu lượng định kỳ để các thiết bị trung gian không coi phiên là idle.
- Đo độ trễ và tình trạng phản hồi.
- Phát hiện client hoặc backend không còn xử lý frame.

Nếu shortest idle timeout trên toàn đường đi là 60 giây, ứng dụng có thể gửi Ping mỗi 20–30 giây, tùy chính sách và tải. Khoảng thời gian phải **ngắn hơn timeout idle nhỏ nhất** với một khoảng an toàn. Cả client và backend cần xử lý Pong; chỉ gửi Ping từ một phía không bảo đảm nếu đường truyền hoặc ứng dụng không trả lời.

Nginx không tự tạo WebSocket Ping/Pong ở tầng ứng dụng chỉ nhờ tăng proxy_read_timeout. Heartbeat thường do client và backend triển khai.

### 7.4. TCP keepalive khác WebSocket heartbeat

| Cơ chế | Tầng | Mục tiêu |
| --- | --- | --- |
| HTTP keepalive | HTTP | Tái sử dụng kết nối HTTP cho request tiếp theo |
| TCP keepalive | TCP/kernel | Phát hiện peer/socket không còn phản hồi theo timer hệ điều hành |
| WebSocket Ping/Pong | WebSocket | Kiểm tra phiên ứng dụng và giữ traffic trên tunnel |

Chỉ thị **proxy_socket_keepalive on** (nếu phiên bản/build hỗ trợ) bật SO_KEEPALIVE trên socket upstream. Timer probe do hệ điều hành kiểm soát và có thể dài hơn idle timeout của load balancer. Nó không thay Ping/Pong và không chứng minh ứng dụng còn xử lý được message.

### 7.5. Timeout của các tầng trung gian

Đường đi thực tế có thể là:

~~~text
Browser
  -> CDN / WAF
  -> External Load Balancer
  -> Nginx
  -> Internal Load Balancer / Service Mesh
  -> WebSocket backend
~~~

Nếu một thành phần có idle timeout 60 giây, còn Nginx và backend đều đặt 1 giờ, phiên vẫn có thể bị thành phần 60 giây đóng. Hãy lập bảng timeout của từng hop và chọn heartbeat nhỏ hơn giới hạn ngắn nhất.

## 8. Đóng kết nối có thể là bình thường hoặc bất thường

WebSocket có Close frame và close code để hai phía báo lý do kết thúc. Một số mã thường gặp:

| Close code | Ý nghĩa khái quát |
| --- | --- |
| **1000** | Normal Closure |
| **1001** | Going Away, ví dụ endpoint rời đi hoặc trang đóng |
| **1002** | Protocol Error |
| **1003** | Unsupported Data |
| **1008** | Policy Violation |
| **1011** | Unexpected Condition phía server |
| **1012** | Service Restart |
| **1006** | Abnormal Closure được client API dùng khi không nhận close frame; không được gửi trong Close frame trên wire |

Mã 1006 thường cho biết kết nối biến mất mà client không nhận được close handshake bình thường; nó không phải close code mà server có thể gửi trực tiếp. Có thể do TCP reset, proxy timeout, mạng đổi, process bị kill hoặc máy sleep.

### 8.1. Dấu hiệu ở browser

Trong Developer Tools:

1. Mở tab **Network** và lọc **WS**.
2. Chọn request WebSocket.
3. Xem URL, status handshake, Request Headers và Response Headers.
4. Xem tab Messages/Frames để biết có frame nào được gửi/nhận.
5. Ghi thời điểm kết nối mở và đóng, close code/reason nếu browser hiển thị.

Nếu không thấy request hoặc handshake chưa tạo, kiểm tra JavaScript, URL scheme, DNS và TLS frontend. Nếu có 101 nhưng không có message, kiểm tra backend và giao thức ứng dụng. Nếu hoạt động một lúc rồi ngắt, tập trung vào idle timeout, heartbeat và deployment.

### 8.2. Dấu hiệu ở backend

Ứng dụng nên log:

- Thời điểm connection open/close.
- User/session hoặc connection ID đã được che/ẩn danh phù hợp.
- Close code và reason hai phía quan sát được.
- Số message/byte gửi nhận, ping/pong latency.
- Lý do server chủ động đóng, ví dụ logout, policy hoặc shutdown.
- Lỗi xử lý message và thời gian xử lý.

Nginx access log không phân tích nội dung WebSocket frames để ghi close code. Muốn biết nguyên nhân nghiệp vụ, cần log ở ứng dụng hoặc client.

## 9. Cân bằng tải và vòng đời phiên WebSocket

Nginx chọn backend trong giai đoạn handshake. Khi backend trả 101, phiên được gắn với backend đó cho tới khi kết nối đóng.

~~~mermaid
flowchart TD
    C["Client mở WebSocket"] --> N["Nginx chọn upstream"]
    N --> A["Backend A trả 101"]
    A --> T["Tunnel giữ nguyên tới A"]
    T --> M["Nhiều frame hai chiều"]
    M --> X["Kết nối đóng"]
    X --> C2["Client reconnect"]
    C2 --> N2["Nginx chọn peer mới"]
    N2 --> B["Backend B có thể được chọn"]
~~~

### 9.1. Không cân bằng lại từng message

Một WebSocket connection có thể mang hàng nghìn message. Nginx không chọn lại backend cho mỗi frame; nếu backend A chết giữa phiên, Nginx không thể chuyển phần còn lại của byte stream sang backend B và giả vờ phiên chưa từng gián đoạn.

Client cần reconnect, ứng dụng cần xác định cách khôi phục trạng thái, ví dụ:

- Dùng connection/session ID.
- Đồng bộ state qua store dùng chung.
- Ghi nhận message sequence/offset.
- Cho client yêu cầu replay từ vị trí cuối đã xác nhận.
- Thiết kế message có idempotency khi client gửi lại.

### 9.2. least_conn có thể hữu ích với phiên dài

Vì WebSocket thường giữ kết nối lâu, round robin có thể phân phối số phiên mới tương đối đều nhưng số phiên đang mở vẫn lệch khi thời lượng phiên khác nhau. Thuật toán **least_conn** có thể chọn backend có ít kết nối active hơn:

~~~nginx
upstream websocket_pool {
    least_conn;
    server 10.0.2.11:8080 weight=1;
    server 10.0.2.12:8080 weight=1;
}
~~~

least_conn dựa trên số kết nối active mà Nginx quản lý, không đo số message/giây, CPU, memory hoặc độ đắt của từng phiên. Nếu mỗi WebSocket có workload rất khác nhau, cần metric ứng dụng và capacity policy riêng.

### 9.3. Sticky session không thay thế shared state

Một số ứng dụng dùng session affinity để client reconnect về cùng backend. Có thể cân nhắc ip_hash hoặc cơ chế sticky khác nếu phiên bản/edition hỗ trợ, nhưng:

- Nhiều người dùng có thể đi qua cùng NAT và chia sẻ một IP.
- Client đổi mạng sẽ có IP khác.
- Backend có thể đã bị thay hoặc đang bảo trì.
- Affinity không khôi phục dữ liệu nếu process/node chết.

Shared session store hoặc cơ chế resume thường bền vững hơn việc phụ thuộc duy nhất vào một backend cụ thể.

### 9.4. Retry chỉ có ý nghĩa trước khi tunnel được thiết lập

Nếu Nginx không kết nối được backend hoặc handshake thất bại trước khi trả response cho client, cơ chế proxy_next_upstream có thể thử peer khác trong những điều kiện được cấu hình và còn đủ thời gian. Nhưng sau khi đã gửi 101 và tunnel hoạt động, Nginx không thể retry/migrate một phiên đang mở.

Không tăng retry để che backend liên tục đóng WebSocket. Hãy xác định lỗi handshake, lỗi runtime và lỗi triển khai riêng.

## 10. Capacity: mỗi WebSocket chiếm tài nguyên lâu dài

Một WebSocket được proxy thường giữ tối thiểu:

- Một socket phía client → Nginx.
- Một socket phía Nginx → backend.
- Bộ nhớ trạng thái connection, buffer, timer và cấu trúc event.
- Tài nguyên tương ứng ở backend.

Chỉ thị:

~~~nginx
worker_processes auto;

events {
    worker_connections 4096;
}
~~~

**worker_connections** là số kết nối tối đa mà một worker có thể mở theo cấu hình; nó bao gồm cả kết nối client và upstream, không chỉ số client. Do một WebSocket proxied thường cần hai connection ở Nginx, giới hạn lý thuyết về số phiên sẽ thấp hơn tổng connection slots và còn bị giới hạn bởi file descriptor, OS, memory, traffic khác và phân bố tải giữa workers.

Không lấy phép chia worker_connections/2 làm capacity cam kết. Hãy load test có kiểm soát và theo dõi:

- Active WebSocket connections theo worker/backend.
- File descriptor đang dùng và giới hạn nofile.
- Memory/buffer trên mỗi connection.
- CPU do frame rate, TLS và compression.
- Network throughput và số message.
- Số lần reconnect đồng thời sau sự cố.

### 10.1. Reconnect storm sau khi backend restart

Nếu backend restart làm hàng chục nghìn WebSocket đóng cùng lúc, client có thể đồng loạt reconnect. Cần:

- Exponential backoff và jitter ở client.
- Giới hạn tốc độ reconnect.
- Thời gian drain kết nối trước rollout khi có thể.
- Khả năng phục hồi state hoặc replay.
- Capacity đủ cho handshake và auth burst.

Nginx có thể nhận nhiều handshake HTTP mới trong một đợt; rate limiting và giới hạn kết nối cần thiết kế phù hợp. Không để client reconnect vòng lặp không delay.

## 11. TLS, DNS và backend health trong chẩn đoán WebSocket

Một WebSocket có thể thất bại ở nhiều tầng:

~~~mermaid
flowchart TD
    A["Client mở wss://"] --> B{"DNS frontend"}
    B -->|"Fail"| C["Không tới Nginx"]
    B -->|"OK"| D{"TLS client → Nginx"}
    D -->|"Fail"| E["Certificate/SNI/protocol frontend"]
    D -->|"OK"| F{"HTTP Upgrade route"}
    F -->|"Fail"| G["Location, Origin, auth, headers"]
    F -->|"Pass"| H{"Nginx → backend"}
    H -->|"DNS/TCP/TLS fail"| I["502 / upstream error"]
    H -->|"Handshake không phải 101"| J["400/404/426/200 hoặc status khác"]
    H -->|"101"| K["WebSocket tunnel"]
    K --> L{"Idle, heartbeat, process, mạng"}
    L -->|"Lỗi"| M["Kết nối bị đóng"]
    L -->|"Ổn định"| N["Trao đổi frame"]
~~~

### 11.1. DNS upstream

Nếu Nginx dùng hostname backend, hãy xác định tên được phân giải khi nạp cấu hình hay runtime. Hostname tĩnh có thể giữ IP cũ cho tới lần reload thành công; runtime resolver cần DNS server phù hợp. Khi lỗi, xem error log và upstream_addr thay vì mặc định mọi 502 là WebSocket header.

### 11.2. TLS upstream

Nếu dùng proxy_pass https://:

- Backend phải phục vụ TLS đúng cổng.
- SNI phải phù hợp virtual host.
- CA trust và hostname verification phải được cấu hình nếu cần xác minh danh tính.
- Backend có thể yêu cầu mTLS client certificate.

Lỗi TLS xảy ra trước khi WebSocket 101; kiểm tra SSL handshake log, certificate chain và proxy_ssl_*.

### 11.3. Backend readiness và deploy

Một backend có thể mở TCP port nhưng WebSocket route chưa sẵn sàng hoặc đang shutdown. Health check TCP không bảo đảm endpoint WebSocket có thể hoàn thành handshake. Có thể kiểm tra endpoint HTTP health riêng, đồng thời thực hiện một handshake thử ở staging hoặc synthetic monitor.

Trong rolling deployment, hãy ngừng đưa phiên mới vào node sắp dừng trước, cho các phiên hiện tại thời gian drain nếu ứng dụng hỗ trợ, rồi đóng có chủ đích với mã phù hợp. Không kỳ vọng Nginx tự chuyển các tunnel đang mở sang node khác.

## 12. Logging và quan sát lỗi

### 12.1. Access log cho handshake

Ví dụ:

~~~nginx
log_format websocket_trace
    'time="$time_iso8601" '
    'rid="$request_id" '
    'client="$remote_addr" '
    'request="$request" status=$status '
    'upgrade="$http_upgrade" connection="$http_connection" '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'connect_time="$upstream_connect_time" '
    'upstream_time="$upstream_response_time" '
    'request_time=$request_time';

access_log /var/log/nginx/websocket-access.log websocket_trace;
error_log /var/log/nginx/websocket-error.log warn;
~~~

Với WebSocket, access log thường được ghi khi request hoàn tất, tức là khi tunnel đóng. Vì vậy request_time có thể gần với thời lượng kết nối chứ không chỉ thời gian handshake. Một kết nối kéo dài một giờ có thể chỉ xuất hiện trong access log sau khi nó kết thúc.

Khi handshake thành công, status thường là **101**, upstream_status cũng thường ghi **101**. Nếu Nginx thử nhiều peer trước khi thành công, các biến upstream có thể chứa nhiều giá trị tương ứng.

### 12.2. Access log không ghi nội dung frame

Nginx HTTP access log không tự ghi mọi WebSocket message, Ping/Pong payload hoặc close code. Việc ghi payload có thể gây lộ dữ liệu nhạy cảm và làm log tăng rất nhanh. Hãy để ứng dụng ghi metadata phù hợp như connection ID, thời gian sống, close code, số frame/byte và lý do đóng, không log token hay nội dung riêng tư nếu không có nhu cầu và kiểm soát rõ.

### 12.3. Bật debug log có chọn lọc

Nginx debug log có thể cung cấp thông tin chi tiết về event và kết nối nhưng cần build có debug support và cấu hình đúng. Chỉ bật trong thời gian ngắn, phạm vi hẹp, bảo vệ quyền truy cập và dung lượng log. Không bật debug trên toàn bộ traffic production kéo dài nếu chưa đánh giá tác động.

### 12.4. Metric cần theo dõi

| Metric | Điều cần phát hiện |
| --- | --- |
| Handshake attempts/s và tỷ lệ 101 | Lỗi bắt tay hoặc reconnect burst |
| 400/401/403/404/426/502/503/504 | Phân loại lỗi theo tầng |
| Active connections theo upstream | Backend mất cân bằng hoặc capacity |
| Connection duration | Phiên bị đóng sớm hoặc có vòng đời bất thường |
| Disconnects theo close code | Lỗi ứng dụng, policy, shutdown, abnormal close |
| Ping/Pong RTT và heartbeat misses | Độ trễ, kết nối chết, idle timeout |
| Bytes/messages per connection | Workload và tiêu thụ tài nguyên |
| Upstream connect/response time | Kết nối backend và handshake |
| Reconnect rate | Client retry storm |
| File descriptors, memory, worker connections | Giới hạn Nginx/OS |

## 13. Lab: dựng WebSocket echo backend sau Nginx

Lab sử dụng một ứng dụng Node.js nhỏ với thư viện ws và Nginx chạy trên localhost. Mục tiêu là quan sát handshake 101, thử lỗi thiếu Upgrade header và mô phỏng timeout khi không có heartbeat. Chỉ chạy trên máy/VM thử nghiệm; không công khai cổng lab ra Internet.

### 13.1. Tạo echo server

Tạo thư mục lab và cài thư viện:

~~~bash
mkdir nginx-websocket-lab
cd nginx-websocket-lab
npm init -y
npm install ws
~~~

Tạo file server.js:

~~~javascript
const http = require("node:http");
const { WebSocketServer } = require("ws");

const server = http.createServer((req, res) => {
  res.writeHead(200, { "Content-Type": "text/plain" });
  res.end("HTTP backend is alive\n");
});

const wss = new WebSocketServer({
  server,
  path: "/ws/"
});

wss.on("connection", (socket, request) => {
  console.log("connected", request.socket.remoteAddress);
  socket.send("connected to websocket backend");

  socket.on("message", (data, isBinary) => {
    socket.send(data, { binary: isBinary });
  });

  socket.on("close", (code, reason) => {
    console.log("closed", code, reason.toString());
  });
});

const heartbeat = setInterval(() => {
  for (const socket of wss.clients) {
    if (socket.isAlive === false) {
      socket.terminate();
      continue;
    }

    socket.isAlive = false;
    socket.ping();
  }
}, 25000);

wss.on("connection", (socket) => {
  socket.isAlive = true;
  socket.on("pong", () => {
    socket.isAlive = true;
  });
});

wss.on("close", () => clearInterval(heartbeat));

server.listen(19099, "127.0.0.1", () => {
  console.log("HTTP and WebSocket backend listening on 127.0.0.1:19099");
});
~~~

Ứng dụng gửi Ping mỗi 25 giây; thư viện ws tự phản hồi Pong ở client tương thích. Server đánh dấu socket chưa phản hồi và terminate ở chu kỳ tiếp theo. Đây là heartbeat minh họa; production cần quản lý timer, đóng server và quan sát lỗi kỹ hơn.

Chạy:

~~~bash
node server.js
~~~

### 13.2. Cấu hình Nginx lab

Đặt map ở ngữ cảnh **http** và thêm upstream/server block vào cấu hình thử nghiệm:

~~~nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream websocket_lab_pool {
    server 127.0.0.1:19099;
}

server {
    listen 127.0.0.1:18099;
    server_name _;

    location /ws/ {
        proxy_pass http://websocket_lab_pool;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;
        proxy_read_timeout 60s;
        proxy_send_timeout 60s;
    }
}
~~~

Vì proxy_pass không có URI ở cuối, path /ws/ được giữ lại cho backend. Nếu thay bằng proxy_pass http://websocket_lab_pool/;, backend có thể nhận path khác.

Trước khi reload, xác nhận các cổng localhost chưa bị sử dụng và cấu hình được include đúng ngữ cảnh:

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

### 13.3. Kiểm tra handshake bằng curl

Dùng một WebSocket key ví dụ đã biết:

~~~bash
curl -i --http1.1 --max-time 3 \
  -H "Connection: Upgrade" \
  -H "Upgrade: websocket" \
  -H "Sec-WebSocket-Version: 13" \
  -H "Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==" \
  http://127.0.0.1:18099/ws/
~~~

Kỳ vọng handshake trả **101 Switching Protocols**, có Upgrade: websocket, Connection: Upgrade và Sec-WebSocket-Accept. Với key mẫu này, giá trị Accept theo ví dụ chuẩn là:

~~~text
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
~~~

Do kết nối được giữ mở sau 101, curl có thể kết thúc bằng timeout do --max-time sau khi đã in header. Điều đó không đồng nghĩa handshake thất bại. Curl ở đây chỉ giúp kiểm tra response handshake; để gửi/nhận frame tương tác hãy dùng client WebSocket.

### 13.4. Trao đổi frame bằng websocat hoặc wscat

Nếu có websocat:

~~~bash
websocat -v ws://127.0.0.1:18099/ws/
~~~

Hoặc dùng wscat:

~~~bash
npx wscat -c ws://127.0.0.1:18099/ws/
~~~

Client nhận message connected, gửi một dòng văn bản và quan sát server echo lại. Giữ kết nối idle để quan sát Ping/Pong; ứng dụng lab gửi Ping theo chu kỳ 25 giây.

### 13.5. Tái hiện handshake thất bại

Thử bỏ các header Upgrade:

~~~bash
curl -i --http1.1 http://127.0.0.1:18099/ws/
~~~

Request này không phải WebSocket handshake. Backend có thể trả 200 từ HTTP handler hoặc một response lỗi khác tùy cách route; nó không nên được coi là kết nối WebSocket thành công.

Các thí nghiệm tiếp theo:

1. Đổi location Nginx thành /socket/ nhưng vẫn gọi /ws/: quan sát 404 hoặc route khác.
2. Tạm bỏ proxy_set_header Upgrade và Connection: quan sát backend không nâng cấp.
3. Đặt proxy_read_timeout rất ngắn và tạm tắt heartbeat backend: kết nối idle có thể bị đóng.
4. Dừng backend sau khi handshake: phiên hiện tại bị ngắt; Nginx không tự chuyển tunnel sang peer khác.
5. Khôi phục cấu hình đúng, kiểm tra nginx -t và reload.

Không dừng backend hoặc thay đổi timeout trên dịch vụ production để tái hiện lỗi. Lab chỉ bind localhost.

### 13.6. Giới hạn của lab

- Chỉ có một backend và một Nginx listener localhost; không benchmark số lượng kết nối.
- Lab dùng ws library; hành vi cụ thể của client/browser có thể khác.
- Curl kiểm tra handshake, không thay thế client kiểm thử frame và close behavior.
- Lab không mô phỏng CDN, firewall, load balancer hoặc TLS/WSS ngoài Internet.
- Muốn thử WSS upstream cần thêm certificate, CA trust và cấu hình proxy_ssl_* riêng.

## 14. Bảo mật WebSocket qua reverse proxy

### 14.1. Chỉ mở endpoint cần thiết

Chỉ route path WebSocket đã xác định, ví dụ /ws/. Không tạo proxy_pass động theo URL client. Nếu Nginx cho client tự chọn host đích, có thể tạo SSRF/open proxy vào mạng nội bộ.

### 14.2. Kiểm tra Origin và danh tính

Backend phải xác thực cookie/token/session và kiểm tra Origin theo allowlist khi phù hợp. Origin không thay authentication vì client ngoài browser có thể tự đặt header này. Với cookie, chú ý SameSite, Secure và thời hạn phiên.

### 14.3. Giới hạn connection và message

WebSocket là kết nối lâu dài. Ứng dụng cần giới hạn:

- Số kết nối đồng thời trên user/tenant.
- Kích thước message và tốc độ message.
- Số subscription/channel và số room.
- Thời gian không hoạt động.
- Số lần reconnect trong một khoảng thời gian.

Nginx có thể giới hạn kết nối theo module/cấu hình phù hợp, nhưng không tự hiểu user ID hoặc message rate bên trong WebSocket frames. Hạn mức nghiệp vụ cần được thực thi ở ứng dụng.

### 14.4. Không tin header do client tự khai

X-Forwarded-For, X-Forwarded-Proto và các header custom cần được tạo tại proxy tin cậy. Nếu Nginx đứng sau LB, hãy cấu hình realip chỉ với dải proxy được tin. Không cho phép client tự ghi đè IP gốc để vượt ACL hoặc quota.

### 14.5. TLS và dữ liệu frame

Sử dụng wss:// cho client trên mạng không tin cậy. Nếu Nginx chuyển plaintext tới backend, giới hạn đường mạng và đánh giá rủi ro; với dữ liệu nhạy cảm, cân nhắc TLS/mTLS upstream và xác minh certificate. Không log frame, token hoặc cookie một cách không cần thiết.

## 15. Bảng quy trình chẩn đoán từ triệu chứng

| Triệu chứng | Bằng chứng đầu tiên | Tầng nên kiểm tra |
| --- | --- | --- |
| Browser không tạo WS request | Console, JavaScript, URL scheme | Frontend application/DNS/TLS |
| Handshake trả 400 | Request/response headers và backend log | Format handshake, key/version, middleware |
| Handshake trả 403 | Origin, cookie, Authorization | Origin policy, authentication/authorization |
| Handshake trả 404 | Request URI, server_name, location, backend path | Virtual host và URI mapping |
| Handshake trả 426 | Upgrade headers và server protocol expectation | proxy_http_version, Upgrade, Connection |
| Handshake trả 200 | Backend có xử lý Upgrade không? | Route/middleware, header forwarding |
| Handshake trả 502 | Error log và upstream_addr | DNS, TCP, TLS, backend process |
| Handshake trả 504 | Connect/read timeout | Mạng, backend saturation, timeout |
| Trả 101 rồi đóng ngay | Close event, frame đầu tiên, app log | Subprotocol, auth, backend exception |
| Đóng sau gần 60 giây idle | Heartbeat và proxy_read_timeout | Timeout Nginx/intermediary |
| Chỉ một backend gây lỗi | upstream_addr và certificate/health của node | Pool consistency |
| Lỗi sau deploy | Thời điểm shutdown, drain, reconnect burst | Rollout, graceful shutdown, client backoff |
| Chỉ lỗi khi qua CDN | Header, idle timeout, WebSocket support của CDN | Từng hop trên đường đi |
| Lỗi khi client đổi mạng | TCP reconnect và session resume | Client reconnect/state recovery |

Một quy trình hiệu quả:

1. Ghi URL, thời điểm, client, backend và correlation ID.
2. Xem handshake có tới Nginx không.
3. Xác nhận request có Upgrade/Connection đúng không.
4. Xác định status response là 101 hay status lỗi.
5. Nếu chưa 101, kiểm tra route/auth/DNS/TCP/TLS/backend.
6. Nếu đã 101, xác định thời điểm ngắt và hướng dữ liệu bị idle.
7. So sánh timeout nhỏ nhất giữa mọi hop với chu kỳ heartbeat.
8. Đọc close code ở client/backend và log connection duration.
9. Xác định backend đã được chọn; không giả định retry có thể di chuyển tunnel.
10. Thay một cấu hình ở staging, kiểm thử lại cả handshake và phiên dài.

## 16. Những hiểu nhầm thường gặp

### 16.1. Chỉ cần proxy_pass là WebSocket tự hoạt động

Không đúng. Nginx cần HTTP/1.1 upstream và chuyển tiếp Upgrade/Connection. Nếu thiếu, backend có thể trả response HTTP thường thay vì 101.

### 16.2. Status 200 có nghĩa handshake thành công

Không đúng. Handshake WebSocket cổ điển cần 101 Switching Protocols và response headers phù hợp.

### 16.3. HTTPS frontend bảo vệ luôn backend

Không đúng. Chặng Nginx → backend có thể là HTTP plaintext hoặc TLS riêng. Nếu dùng HTTPS upstream, phải xác minh certificate theo chính sách.

### 16.4. keepalive_timeout quyết định tuổi thọ WebSocket

Không đúng. Đây là timeout của kết nối HTTP client nhàn rỗi. Sau 101, tunnel WebSocket có timeout I/O và idle policy riêng.

### 16.5. proxy_read_timeout là tổng tuổi thọ phiên

Không đúng. Nó là khoảng chờ giữa các lần đọc từ upstream. Heartbeat định kỳ có thể giữ phiên sống lâu hơn tổng giá trị timeout.

### 16.6. TCP keepalive tương đương WebSocket Ping

Không đúng. TCP keepalive thuộc kernel/socket; Ping/Pong là frame ở tầng WebSocket và kiểm tra phản hồi của peer theo protocol.

### 16.7. Nginx có thể chuyển backend sau khi đã 101

Không đúng. Tunnel đã gắn với backend. Khi backend chết, client phải reconnect và ứng dụng khôi phục trạng thái.

### 16.8. CORS tự bảo vệ WebSocket

Không đúng. WebSocket cần chính sách Origin và authentication phù hợp; Access-Control-Allow-Origin không thay thế kiểm tra handshake.

## 17. Checklist vận hành WebSocket qua Nginx

1. Xác nhận client dùng ws:// hay wss:// và endpoint/path chính xác.
2. Xác nhận frontend Nginx có TLS/certificate hợp lệ nếu dùng wss://.
3. Đặt map cho Connection và chuyển tiếp Upgrade ở đúng ngữ cảnh http.
4. Dùng proxy_http_version 1.1 cho handshake HTTP/1.1 cổ điển.
5. Kiểm tra proxy_pass URI và path backend mong đợi.
6. Đặt Host, forwarded headers và SNI upstream theo hợp đồng dịch vụ.
7. Nếu upstream dùng HTTPS, xác minh CA, SAN, SNI và certificate expiry.
8. Kiểm tra Origin, cookie/token, authentication và subprotocol trước 101.
9. Xác nhận response 101 cùng Upgrade/Connection/Sec-WebSocket-Accept hợp lệ.
10. Đặt proxy_read_timeout/proxy_send_timeout theo heartbeat và idle timeout của mọi hop.
11. Thiết kế Ping/Pong và close behavior ở client/backend.
12. Theo dõi active connections, worker_connections, file descriptors, memory và backend capacity.
13. Thiết kế least_conn/weight, session state và reconnect/resume khi backend thay đổi.
14. Không kỳ vọng proxy_next_upstream chuyển một tunnel đã mở sang peer khác.
15. Log status, upstream_addr, upstream_status, connection duration và close code ở ứng dụng.
16. Kiểm thử cả handshake thành công, handshake lỗi, idle disconnect và backend restart trên staging.
17. Dùng jitter/backoff cho reconnect để tránh reconnect storm.
18. Rà soát Origin, auth, message size/rate limit và network egress.

## 18. Bài tập vận dụng

### Tình huống A — Nginx trả 200 thay vì 101

Client gửi GET /ws/ với Upgrade: websocket nhưng response là 200 OK. Backend hoạt động bình thường khi gọi trực tiếp.

**Yêu cầu:** kiểm tra proxy_http_version, Upgrade, Connection, location và backend route. Vì sao header Connection là hop-by-hop và không tự được chuyển tiếp như Host?

### Tình huống B — 404 do dấu slash

Backend chỉ nhận /ws/, Nginx dùng location /ws/ và proxy_pass http://websocket_pool/.

**Yêu cầu:** dự đoán URI backend nhận, sửa proxy_pass để giữ path gốc, rồi xác nhận qua backend log.

### Tình huống C — Handshake bị 403

Một browser từ https://evil.example mở WebSocket tới app.example.test. Backend dùng cookie phiên hợp lệ nhưng không kiểm tra Origin.

**Yêu cầu:** phân tích Cross-Site WebSocket Hijacking, thiết kế allowlist Origin và giải thích vì sao Origin không thay authentication.

### Tình huống D — 101 rồi đóng sau 60 giây

WebSocket hoạt động ngay sau khi mở, nhưng luôn đóng gần 60 giây nếu không có message. Nginx dùng proxy_read_timeout mặc định.

**Yêu cầu:** giải thích khoảng chờ giữa các lần đọc, thiết kế Ping/Pong khoảng 20–30 giây và kiểm tra idle timeout CDN/LB. Vì sao keepalive_timeout không phải chỉ thị chính?

### Tình huống E — Backend restart

Một node backend đang giữ 5.000 phiên WebSocket và được restart. Nginx có hai backend khác trong pool.

**Yêu cầu:** giải thích vì sao các tunnel hiện tại không tự chuyển peer, thiết kế close code/reconnect jitter, session store và resume/replay.

### Tình huống F — Chỉ một node trả 502

Pool có ba backend, chỉ node B dùng certificate hết hạn khi proxy_pass https://. Lỗi xuất hiện không đều.

**Yêu cầu:** dùng upstream_addr, error log, openssl s_client với SNI và verify hostname để cô lập node; đề xuất sửa certificate và quy trình loại node khỏi pool.

### Tình huống G — Phân phối lệch số phiên

Round robin phân phối kết nối mới đều, nhưng backend A có số active WebSocket gấp ba backend B do phiên A sống lâu hơn.

**Yêu cầu:** giải thích khác biệt giữa số kết nối mới và số phiên active; cân nhắc least_conn, weight, session affinity và workload theo message.

### Tình huống H — Đo capacity

Nginx có 4 worker, worker_connections 4096. Mỗi WebSocket proxy giữ một socket client và một socket upstream.

**Yêu cầu:** tính giới hạn lý thuyết sơ bộ nếu toàn bộ slot chỉ dùng cho WebSocket; sau đó nêu ít nhất năm yếu tố khiến capacity thực thấp hơn. Không coi kết quả phép chia là cam kết production.

### Tình huống I — Lab handshake

Dựng Node.js echo server và Nginx theo phần 13. Gọi bằng curl handshake rồi websocat/wscat. Bỏ Upgrade header, đổi location và giảm proxy_read_timeout để quan sát từng lỗi.

**Yêu cầu:** ghi status, error log, upstream status, thời gian sống và close behavior cho từng thí nghiệm; khôi phục cấu hình đúng sau khi thử.

### Câu hỏi tự kiểm tra

1. WebSocket handshake cổ điển dùng HTTP method và status nào?
2. Sec-WebSocket-Key và Sec-WebSocket-Accept có vai trò gì?
3. Vì sao Nginx phải chuyển tiếp cả Upgrade và Connection?
4. map $http_upgrade dùng để giải quyết điều gì?
5. proxy_http_version 1.1 tác động tới chặng nào?
6. proxy_pass có dấu slash cuối ảnh hưởng URI như thế nào?
7. Host và Origin khác nhau ra sao?
8. Vì sao CORS không thay kiểm tra Origin của WebSocket?
9. Status 200/404/426/502 có thể chỉ ra những nhóm lỗi nào?
10. Khi nào một handshake được coi là thành công?
11. proxy_read_timeout đo tổng tuổi thọ WebSocket hay khoảng idle giữa các lần đọc?
12. Phân biệt TCP keepalive và WebSocket Ping/Pong.
13. Vì sao một phiên WebSocket đang mở không thể được load balance lại từng message?
14. least_conn có ưu điểm gì với phiên dài và hạn chế gì?
15. Khi nào retry upstream còn có thể hữu ích, và khi nào không thể di chuyển tunnel?
16. Nginx access log thường được ghi vào thời điểm nào với một tunnel dài?
17. Vì sao access log không đủ để biết WebSocket close code?
18. Mỗi phiên WebSocket proxied thường chiếm ít nhất bao nhiêu socket ở Nginx?
19. Cần quan sát những giới hạn OS/worker nào khi tăng số phiên đồng thời?
20. Vì sao client reconnect cần backoff và jitter?

**Kết luận:** bắt tay WebSocket qua Nginx cần đúng **HTTP/1.1 Upgrade, Connection và response 101**; sau đó phiên trở thành tunnel hai chiều gắn với một backend. Khi handshake lỗi, kiểm tra route, header, Origin/auth, DNS, TCP và TLS. Khi đã 101 nhưng bị ngắt, tập trung vào heartbeat, proxy_read_timeout, timeout của các hop, backend restart và tài nguyên kết nối. Nginx không chuyển một tunnel đang mở sang backend khác; khả năng phục hồi phải được thiết kế bằng reconnect, backoff, shared state và resume ở client/ứng dụng.
