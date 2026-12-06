# Cơ chế bắt tay HTTP Upgrade và kết nối hai chiều của WebSocket

## 1. Vì sao ứng dụng cần WebSocket?

Trong chương **WebSocket** của module **NETWORK_PROXY_NGINX**, người học thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS. Nội dung mở rộng gồm cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. WebSocket phù hợp khi client cần nhận dữ liệu ngay khi server có sự kiện mới, như chat, thông báo, bảng điều khiển realtime, trạng thái tác vụ hoặc trò chơi trực tuyến.

HTTP request/response truyền thống thường yêu cầu client gửi request rồi chờ response. Nếu dùng polling, client phải liên tục gửi request mới. WebSocket thiết lập một kết nối **hai chiều (full-duplex)**: sau một lần bắt tay dựa trên HTTP, client và server có thể gửi dữ liệu bất cứ lúc nào trên cùng kết nối.

Khi Nginx đứng trước backend WebSocket, nó phải chuyển tiếp đúng quá trình HTTP Upgrade và duy trì luồng hai chiều. Nếu thiếu header `Upgrade` hoặc `Connection`, backend có thể xử lý request như HTTP bình thường thay vì trả `101 Switching Protocols`.

Sau bài này, bạn có thể giải thích WebSocket khác HTTP request/response ra sao; đọc handshake và response 101; hiểu frame, masking, ping/pong, close; cấu hình Nginx proxy; phân biệt WS/WSS; chọn timeout, heartbeat, cân bằng tải, giới hạn kết nối và logging; kiểm thử hai chiều và chẩn đoán lỗi.

> **Phạm vi:** Bài tập trung vào WebSocket cổ điển qua HTTP/1.1 theo RFC 6455 và Nginx HTTP reverse proxy. WebSocket trên HTTP/2 dùng Extended CONNECT (RFC 8441), là cơ chế khác; không giả định cấu hình HTTP/1.1 Upgrade tự động hỗ trợ đường đó.

## 2. WebSocket khác HTTP request/response thế nào?

### 2.1. HTTP thông thường

Client gửi request, server trả response. Khi cần dữ liệu mới, client thường gửi request khác hoặc dùng long polling/SSE.

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant A as Application
    C->>N: GET /api/messages
    N->>A: Proxy HTTP request
    A-->>N: HTTP 200 + JSON
    N-->>C: HTTP 200 + JSON
    Note over C,A: Client gửi request khác để lấy dữ liệu mới
```

### 2.2. WebSocket

WebSocket bắt đầu bằng HTTP handshake, sau đó chuyển sang giao thức frame hai chiều:

```mermaid
sequenceDiagram
    participant C as WebSocket Client
    participant N as Nginx
    participant A as WebSocket Backend
    C->>N: HTTP GET + Upgrade: websocket
    N->>A: Chuyển tiếp HTTP Upgrade
    A-->>N: 101 Switching Protocols
    N-->>C: 101 Switching Protocols
    Note over C,A: Kết nối được nâng cấp thành WebSocket tunnel
    C->>N: WebSocket frame
    N->>A: Chuyển tiếp frame
    A-->>N: WebSocket frame
    N-->>C: Chuyển tiếp frame
    A-->>N: Server chủ động gửi event
```

| Đặc điểm | HTTP thông thường | WebSocket |
| --- | --- | --- |
| Bắt đầu | HTTP request | HTTP Upgrade handshake |
| Giao tiếp | Request/response | Hai chiều, full-duplex |
| Server chủ động gửi | Cần polling, long polling, SSE hoặc cơ chế khác | Có thể gửi frame bất cứ lúc nào |
| Kết thúc | Request/response hoàn tất | Close frame hoặc kết nối bị đóng |
| Kết nối | Có thể tái sử dụng keepalive | Một session giữ kết nối trong thời gian sống |
| Proxy | Xử lý request/response | Chuyển tiếp luồng hai chiều sau 101 |

WebSocket không thay HTTP cho mọi endpoint. Ứng dụng thường dùng HTTP cho đăng nhập, tải dữ liệu ban đầu và CRUD, rồi dùng WebSocket cho sự kiện realtime.

## 3. Bắt tay HTTP Upgrade theo RFC 6455

### 3.1. Request từ client

Client WebSocket cổ điển gửi HTTP/1.1 GET với các header đặc biệt:

```http
GET /ws/chat HTTP/1.1
Host: app.example.com
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app.example.com
```

- `GET`: handshake cổ điển dùng HTTP GET.
- `Upgrade: websocket`: client đề nghị chuyển giao thức sang WebSocket.
- `Connection: Upgrade`: báo rằng Upgrade áp dụng cho kết nối hop hiện tại.
- `Sec-WebSocket-Key`: nonce ngẫu nhiên mã hóa Base64 dùng để xác nhận handshake.
- `Sec-WebSocket-Version: 13`: phiên bản WebSocket chuẩn theo RFC 6455.
- `Origin`: origin của trang web khởi tạo kết nối trong trường hợp browser; backend có thể kiểm tra theo allowlist.

Client có thể gửi `Sec-WebSocket-Protocol` để đề nghị subprotocol và `Sec-WebSocket-Extensions` để thương lượng extension như nén frame.

### 3.2. Response 101 từ server

Nếu chấp nhận handshake, backend trả:

```http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
```

`101 Switching Protocols` xác nhận handshake HTTP/1.1 thành công. Sau đó hai bên trao đổi frame WebSocket trên kết nối đã nâng cấp.

### 3.3. Sec-WebSocket-Accept xác nhận handshake

Server tạo `Sec-WebSocket-Accept` từ `Sec-WebSocket-Key` của client, nối với GUID theo RFC 6455, tính SHA-1 rồi mã hóa Base64:

```text
Sec-WebSocket-Accept =
  Base64(SHA1(Sec-WebSocket-Key + WebSocket-GUID))
```

Giá trị này xác nhận server đã xử lý handshake theo giao thức. Nó **không phải mật khẩu, chữ ký xác thực người dùng hay bằng chứng mã hóa TLS**. Xác thực server dựa trên TLS/WSS và certificate; xác thực người dùng là lớp riêng.

### 3.4. Nếu backend không nâng cấp

Nếu backend trả `200 OK`, `400 Bad Request`, `401 Unauthorized` hoặc status khác thay vì `101`, kết nối chưa thành WebSocket tunnel. Kiểm tra route, hỗ trợ version, header Upgrade/Connection tới backend, Origin, cookie/token và proxy trung gian. Không thể chỉ nhìn HTTP 200 ở trang web rồi kết luận WebSocket hoạt động.

## 4. Vì sao Nginx phải chuyển tiếp Upgrade và Connection?

`Upgrade` và `Connection` là header hop-by-hop của HTTP/1.1. Proxy HTTP thông thường không tự động chuyển tiếp chúng như header end-to-end. Nginx cần được cấu hình rõ ràng để gửi giá trị cần thiết tới upstream.

Khai báo `map` trong context `http`:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}
```

Khi client gửi Upgrade, biến `$connection_upgrade` thành `upgrade`. Khi không có Upgrade, biến rỗng và Connection được đặt thành `close`. Cách này tránh gán `Connection: upgrade` vô điều kiện cho mọi request.

### 4.1. Cấu hình Nginx reverse proxy WebSocket

Ví dụ các phần cần có trong cấu hình HTTP hiện tại:

```nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    upstream websocket_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location /ws/ {
            # Không có URI suffix: giữ request URI theo cấu hình proxy.
            proxy_pass http://websocket_backend;
            proxy_http_version 1.1;

            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_read_timeout 75s;
            proxy_send_timeout 75s;
        }
    }
}
```

Nếu cấu hình đã có `http { ... }`, chỉ thêm `map` và `upstream` trong context HTTP, `server` vào đúng context tương ứng. Không lồng một khối `http` mới vào khối `http` đang tồn tại.

Các điểm cần chú ý:

1. `proxy_http_version 1.1` được đặt rõ để cấu hình nhất quán giữa các phiên bản Nginx.
2. `Upgrade` và `Connection` được chuyển tiếp theo yêu cầu handshake.
3. `proxy_read_timeout` giới hạn khoảng im lặng khi đọc từ upstream; không phải tuổi thọ tối đa của session.
4. `proxy_send_timeout` giới hạn khoảng giữa các lần ghi tới upstream; không phải thời lượng tối đa của WebSocket.
5. `Host` và `X-Forwarded-*` truyền thông tin hostname/scheme gốc theo hợp đồng ứng dụng.
6. Ví dụ dùng HTTP thường tới backend loopback port 9000. Nếu upstream dùng TLS, cần cấu hình `proxy_pass https://...`, SNI và xác minh certificate.

### 4.2. Vì sao không gán Connection upgrade cho mọi request?

Cấu hình ngắn sau có thể làm handshake hoạt động:

```nginx
proxy_set_header Upgrade $http_upgrade;
proxy_set_header Connection "upgrade";
```

Nhưng mọi request trong location đều gửi `Connection: upgrade`, kể cả request không có Upgrade. Dùng `map` để chọn giá trị theo request là cách rõ ràng hơn.

### 4.3. URI của proxy_pass

Nếu backend mong nhận path `/ws/chat`, cấu hình:

```nginx
location /ws/ {
    proxy_pass http://websocket_backend;
}
```

thường giữ URI gốc khi không có rewrite. Nếu viết `proxy_pass http://websocket_backend/;`, Nginx thay prefix khớp `/ws/` bằng `/`; backend có thể nhận `/chat` thay vì `/ws/chat`. Cần thống nhất route giữa Nginx và ứng dụng.

## 5. Sau 101: frame và kết nối hai chiều

### 5.1. Nginx chuyển tiếp luồng, không xử lý logic ứng dụng

Sau response 101, Nginx chuyển tiếp dữ liệu hai chiều giữa client và upstream. Nó không cần hiểu nội dung JSON, sự kiện chat hoặc message nghiệp vụ để thực hiện tunnel.

```mermaid
flowchart LR
    C["Browser / Client"] <-->|"TCP/TLS + WebSocket frames"| N["Nginx tunnel"]
    N <-->|"TCP + WebSocket frames"| A["WebSocket application"]
```

Nginx không tự xác thực ý nghĩa từng message, đồng bộ session ứng dụng hay kiểm tra một message có được phép thực hiện nghiệp vụ hay không. Những trách nhiệm đó thuộc backend/lớp ứng dụng.

### 5.2. Frame, masking và control frame

WebSocket truyền dữ liệu thành frame. Các thành phần chính gồm FIN (kết thúc message), Opcode (text/binary/continuation/close/ping/pong), payload length, mask bit, masking key và payload.

Theo RFC 6455, frame **client gửi lên server phải được mask**; frame server gửi về client không được mask theo quy tắc thông thường. Masking không phải mã hóa và không thay TLS.

Ping/Pong giúp kiểm tra kết nối; Close frame báo hiệu kết thúc session. Một message có thể chia thành nhiều frame, nên không phải frame nào cũng là message nghiệp vụ hoàn chỉnh.

### 5.3. Subprotocol và extension

Client có thể đề nghị:

```http
Sec-WebSocket-Protocol: chat.v2, notifications.v1
```

Backend chọn protocol phù hợp và trả `Sec-WebSocket-Protocol` trong response 101. Extension như `permessage-deflate` có thể nén payload, giảm băng thông nhưng tăng CPU và có thể tạo rủi ro side-channel nếu secret và dữ liệu do attacker kiểm soát được nén chung. Chỉ bật khi cần và đã đánh giá bảo mật.

## 6. WSS: WebSocket qua TLS

| Scheme | Ý nghĩa | Bảo vệ đường truyền |
| --- | --- | --- |
| `ws://` | WebSocket không TLS | Không mã hóa ở tầng transport |
| `wss://` | WebSocket qua TLS | Mã hóa và xác thực server theo certificate |

Browser tải trang HTTPS thường không nên mở `ws://` vì mixed content có thể bị chặn. Dùng `wss://` cho ứng dụng công khai qua HTTPS.

### 6.1. TLS termination tại Nginx, HTTP tới backend

```text
Browser -- WSS/TLS --> Nginx -- WS/HTTP nội bộ --> Backend
```

Cấu hình minh họa:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream websocket_backend {
    server 10.0.0.11:9000;
    server 10.0.0.12:9000;
}

server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/tls/app/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/app/privkey.pem;

    location /ws/ {
        proxy_pass http://websocket_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

        proxy_read_timeout 75s;
    }
}
```

Client dùng `wss://app.example.com/ws/`. Đường Nginx tới backend là HTTP thường; chỉ dùng khi network path nội bộ được bảo vệ và chính sách bảo mật cho phép.

### 6.2. TLS cả hai chặng

```text
Browser -- WSS/TLS --> Nginx -- WSS/TLS --> Backend
```

```nginx
location /ws/ {
    proxy_pass https://secure_websocket_backend;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_set_header Host ws.internal.example.com;

    proxy_ssl_server_name on;
    proxy_ssl_name ws.internal.example.com;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/trust/internal-ca.pem;

    proxy_read_timeout 75s;
}
```

Backend cần certificate phù hợp, CA trust đúng, SNI đúng và TLS tương thích. Không tắt `proxy_ssl_verify` trong production chỉ để bỏ qua lỗi certificate. TLS phía client và TLS phía upstream là hai kết nối riêng.

## 7. Cân bằng tải các kết nối WebSocket

### 7.1. Cân bằng theo kết nối, không phải theo message

Một WebSocket session được thiết lập tới một backend tại handshake. Sau 101, toàn bộ frame trong session được chuyển tới **cùng backend** cho tới khi kết nối đóng. Nginx không phân phối từng message sang backend khác.

```text
Handshake A -> backend-1
Frame 1    -> backend-1
Frame 2    -> backend-1
Frame 3    -> backend-1
Close      -> backend-1

Handshake B -> backend-2
Frame 1    -> backend-2
```

### 7.2. least_conn phù hợp với session dài

```nginx
upstream websocket_backend {
    least_conn;
    server 10.0.0.11:9000;
    server 10.0.0.12:9000;
    server 10.0.0.13:9000;
}
```

`least_conn` có thể chọn peer đang có ít kết nối active hơn. Nó không đo CPU, memory, queue length hoặc tải nghiệp vụ. Round robin mặc định có thể phân phối số handshake tương đối đều nhưng không bảo đảm số session đang mở đều nếu tuổi thọ kết nối khác nhau.

### 7.3. Sticky session và trạng thái ứng dụng

Nếu session nằm trong RAM của backend, reconnect có thể được đưa sang peer khác và mất state. Có thể lưu session/state ở Redis hoặc hệ thống chia sẻ; dùng token/session ID để backend mới khôi phục; dùng affinity khi có yêu cầu rõ; dùng pub/sub để các instance nhận sự kiện chung; thiết kế client reconnect và resubscribe.

`ip_hash` hoặc hash theo địa chỉ client có thể giữ một số client về cùng peer, nhưng nhiều người dùng sau NAT có thể tập trung vào một backend. Sticky routing không thay thế state store bền vững.

### 7.4. Một backend lỗi không thể chuyển session đang mở

`proxy_next_upstream` có thể cho phép thử peer khác trong một số tình huống **trước khi handshake hoàn tất**, tùy lỗi và điều kiện retry. Sau khi 101 đã được gửi và tunnel hoạt động, Nginx không thể chuyển session đang chạy sang backend khác.

Khi backend mất kết nối, session hiện tại bị ngắt; client cần reconnect theo backoff/jitter; handshake mới được cân bằng tới peer còn khả dụng; ứng dụng khôi phục subscription/state nếu cần.

## 8. Timeout, heartbeat và kết nối sống lâu

Nginx thường có `proxy_read_timeout` mặc định 60 giây. Directive này giới hạn khoảng thời gian giữa hai lần đọc liên tiếp từ upstream. Nếu backend không gửi dữ liệu trong khoảng đó, Nginx có thể đóng kết nối. Nó **không phải tuổi thọ tối đa của session**.

```nginx
location /ws/ {
    proxy_pass http://websocket_backend;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_read_timeout 1h;
}
```

`1h` là ví dụ; không tăng timeout cực dài nếu ứng dụng không có heartbeat, giới hạn session hoặc chính sách dọn kết nối chết.

Nếu backend gửi WebSocket Ping mỗi 30 giây và Nginx có `proxy_read_timeout 75s`, frame ping từ upstream giúp dữ liệu đi qua kết nối và làm mới khoảng chờ đọc. Heartbeat nên ngắn hơn timeout của **mọi tầng trung gian**, không chỉ Nginx. Nếu LB có idle timeout 60 giây, đặt Nginx 1 giờ không ngăn LB đóng session sau 60 giây.

| Cơ chế | Kiểm tra điều gì? |
| --- | --- |
| WebSocket Ping/Pong | Peer ở tầng WebSocket còn phản hồi không |
| TCP keepalive | Socket TCP idle còn phản hồi ở tầng mạng không |
| Application heartbeat | Ứng dụng còn xử lý logic không |
| `proxy_read_timeout` | Upstream có gửi dữ liệu trong khoảng cho phép không |
| Timeout CDN/LB | Kết nối qua tầng trung gian có idle quá lâu không |

TCP keepalive không chứng minh backend khỏe về nghiệp vụ. WebSocket Ping/Pong cũng không chứng minh database hoặc dependency phía server hoạt động tốt.

Khi rút peer khỏi upstream, WebSocket đang mở vẫn có thể tồn tại trên worker/connection cũ. Đặt peer `down` và reload Nginx chỉ ngừng chọn peer cho handshake mới theo cấu hình hiệu lực; nó không tự chuyển session cũ. Ứng dụng cần ngừng nhận handshake mới, thông báo session sắp đóng nếu hỗ trợ, cho client reconnect và khôi phục state, chờ active session giảm hoặc đạt deadline bảo trì.

## 9. Tài nguyên và khả năng mở rộng

Một kết nối WebSocket proxied thường cần hai socket/file descriptor tại Nginx:

```text
Client socket <----> Nginx worker <----> Upstream socket
                       |    |
                       |    +-- một FD cho upstream
                       +------- một FD cho client
```

Đây là ước lượng để lập capacity; còn có kết nối quản trị, DNS, log, HTTP thông thường và tài nguyên khác.

```nginx
worker_processes auto;
worker_rlimit_nofile 65535;

events {
    worker_connections 8192;
}
```

`worker_connections` giới hạn số kết nối đồng thời mà **mỗi worker** có thể mở; bao gồm kết nối client và upstream. Số thực tế còn bị giới hạn bởi file descriptor của OS/service manager, RAM, CPU và network stack.

Không thể nói “8 worker × 8192 nghĩa là chính xác 65.536 WebSocket client”. Một tunnel proxied thường cần hai connection ở worker; phải trừ các kết nối khác và xét phân bố tải.

Có thể dùng `limit_conn` để giới hạn kết nối đang hoạt động:

```nginx
http {
    limit_conn_zone $binary_remote_addr zone=ws_per_ip:10m;

    server {
        listen 8080;
        location /ws/ {
            limit_conn ws_per_ip 20;
        }
    }
}
```

WebSocket giữ request mở nên có thể được tính là một kết nối đang hoạt động theo zone. Giới hạn theo IP có thể ảnh hưởng nhiều người dùng cùng NAT. `limit_req` có thể giới hạn tốc độ handshake mới; đây là giới hạn tốc độ request, khác với số session đồng thời.

## 10. Bảo mật WebSocket

### 10.1. Kiểm tra Origin

Browser gửi header `Origin` trong WebSocket handshake. Backend nên kiểm tra origin theo allowlist nếu ứng dụng chỉ chấp nhận website cụ thể.

```nginx
map $http_origin $ws_origin_allowed {
    default 0;
    "https://app.example.com" 1;
    "https://admin.example.com" 1;
}
```

Trong location:

```nginx
location /ws/ {
    if ($ws_origin_allowed = 0) {
        return 403;
    }

    proxy_pass http://websocket_backend;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
}
```

Mẫu `if ... return` này dùng để từ chối origin không được phép. Cần xác định có cho phép client không gửi `Origin` hay không, ví dụ native client. Backend vẫn nên kiểm tra origin theo hợp đồng ứng dụng.

**Origin không phải xác thực người dùng.** Client không phải browser có thể tự tạo header Origin. Cần xác thực session/token và kiểm tra quyền cho từng hành động/message.

### 10.2. Authentication và authorization

Một số cách xác thực WebSocket: cookie session đã đăng nhập qua HTTPS/WSS; token trong subprotocol hoặc cơ chế xác thực được thiết kế rõ; endpoint handshake kiểm tra session trước 101; backend gắn connection với user identity và kiểm tra quyền từng message.

Browser WebSocket API không cho ứng dụng tùy ý thêm mọi HTTP header như HTTP client thông thường. Không mặc định có thể gửi `Authorization` tùy ý từ JavaScript WebSocket constructor. Nếu dùng token trong query string, token có thể xuất hiện trong access log, lịch sử hoặc telemetry; cần hạn chế log và có TTL/rotation. Cookie cần chính sách `Secure`, `HttpOnly`, `SameSite` và chống Cross-Site WebSocket Hijacking phù hợp.

Nginx proxy tunnel không tự kiểm tra schema message. Backend cần giới hạn kích thước message/buffer, tốc độ message, số kết nối trên mỗi user; kiểm tra định dạng/quyền; xử lý payload sai; đóng session bất thường; tránh log token hoặc payload nhạy cảm.

## 11. HTTP/2, Extended CONNECT và phạm vi cấu hình

WebSocket cổ điển theo RFC 6455 dùng HTTP/1.1 `Upgrade` và response 101. WebSocket qua HTTP/2 dùng **Extended CONNECT** theo RFC 8441, với pseudo-header và quy trình khác; không đơn giản là gửi `Connection: Upgrade` trên một stream HTTP/2.

Cấu hình trong bài dùng:

```nginx
proxy_http_version 1.1;
proxy_set_header Upgrade $http_upgrade;
proxy_set_header Connection $connection_upgrade;
```

Đây là đường **HTTP/1.1 Upgrade** tới upstream. Bật HTTP/2 ở listener client không tự chứng minh Nginx sẽ chuyển tiếp WebSocket qua Extended CONNECT. Khả năng hỗ trợ phụ thuộc Nginx, module, phiên bản, client và backend; kiểm tra tài liệu và thử nghiệm end-to-end.

## 12. Logging và giám sát kết nối WebSocket

WebSocket request có thể tồn tại hàng giờ. Nginx thường ghi access log khi request kết thúc, vì vậy dòng log handshake có thể **chỉ xuất hiện sau khi session đóng**.

```nginx
log_format websocket_access
    '$time_iso8601 "$request" '
    'status=$status '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'request_time=$request_time '
    'bytes_sent=$bytes_sent '
    'request_length=$request_length '
    'connection=$connection '
    'connection_requests=$connection_requests';

server {
    listen 8080;
    server_name app.example.test;

    access_log /var/log/nginx/websocket-access.log websocket_access;

    location /ws/ {
        proxy_pass http://websocket_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 75s;
    }
}
```

| Biến | Ý nghĩa |
| --- | --- |
| `$status` | Status handshake; WebSocket HTTP/1.1 thành công thường là 101 |
| `$upstream_addr` | Backend đã nhận handshake |
| `$upstream_status` | Status phía upstream, thường 101 khi thành công |
| `$request_time` | Thời gian xử lý đến khi kết thúc; có thể gần bằng thời lượng session |
| `$bytes_sent` | Số byte Nginx gửi tới client theo cách ghi nhận |
| `$request_length` | Độ dài request client gửi, chủ yếu phản ánh handshake HTTP ban đầu |
| `$connection` | Số thứ tự connection của worker |
| `$connection_requests` | Số request đã xử lý trên connection |

Không coi `$request_length` là tổng byte WebSocket client đã gửi trong suốt session. Muốn có số message, loại message, user và thời gian xử lý, cần metric/log ở backend.

Theo dõi tỷ lệ handshake 101/400/401/403/404/426/5xx, số session đang mở theo peer, kết nối mới mỗi giây, thời lượng session, close bất thường, Ping/Pong timeout, reconnect rate, message rate/size, queue lag, CPU/memory/file descriptors và network throughput. Không log cookie, token, authorization header hoặc toàn bộ payload nếu không có nhu cầu được kiểm soát.

## 13. Chẩn đoán lỗi WebSocket qua Nginx

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Browser báo handshake failed | Backend không trả 101, path sai, auth/origin bị từ chối | DevTools Network, status và response headers |
| Nginx trả 200 thay vì 101 | Backend xử lý HTTP thường hoặc Upgrade không được chuyển tiếp | Kiểm tra Upgrade, Connection và route backend |
| Nginx trả 400/426 | Thiếu header, version không hỗ trợ hoặc handshake sai | Request handshake và server log |
| Nginx trả 502 | Backend không kết nối được hoặc đóng trước handshake | Error log, upstream address, port/process |
| Nginx trả 504 | Timeout khi chờ upstream phản hồi handshake | Connect/read timeout và backend |
| Kết nối đóng sau khoảng 60 giây idle | proxy_read_timeout mặc định hoặc timeout LB/CDN | Heartbeat server và timeout từng hop |
| WSS lỗi nhưng WS lab chạy | Certificate, SNI, TLS termination hoặc mixed content | TLS handshake, SAN, browser console |
| Chỉ một số client không kết nối | Origin, cookie, proxy client, IPv4/IPv6, TLS | So sánh request/headers và network path |
| Session đang chạy bị ngắt khi deploy | Backend restart hoặc worker shutdown | Drain, session metrics, reconnect policy |
| Reconnect làm tải tăng đột biến | Client reconnect không backoff/jitter | Client backoff và rate limit handshake |
| Kết nối phân bố lệch backend | Session dài, round robin theo handshake, affinity/NAT | least_conn, connection metrics, sticky policy |
| Origin lạ vẫn handshake được | Chưa có allowlist/validation | Kiểm tra backend và chính sách Origin |
| Chưa có access log khi socket vẫn mở | Access log chờ request kết thúc | Kiểm tra connection hiện tại và metric backend |

Quy trình điều tra: kiểm tra URL/Origin tại client; virtual host/TLS/route ở Nginx; DNS/IP/port/header/timeout tới upstream; endpoint/auth/subprotocol ở backend; frame, Ping/Pong và close; rồi đến CDN/LB/WAF và capacity. Thử trực tiếp backend trước, rồi qua Nginx với cùng URL/Origin/credentials.

## 14. Lab: WebSocket echo server phía sau Nginx

Lab dùng Python WebSocket backend và một Nginx instance độc lập trên loopback. Chỉ chạy trong môi trường lab, dùng cổng riêng, không thay cấu hình production. Package được pin phiên bản để ví dụ API nhất quán.

### 14.1. Cài package và tạo echo server

```bash
python3 -m venv /tmp/ws-venv
/tmp/ws-venv/bin/python -m pip install "websockets==12.0"
```

Tạo `/tmp/ws_echo.py`:

```python
import asyncio
from websockets.server import serve

async def echo(websocket, path):
    print(f"connected path={path}")
    try:
        async for message in websocket:
            print(f"received: {message!r}")
            await websocket.send(f"echo: {message}")
    except Exception as exc:
        print(f"connection ended: {exc!r}")

async def main():
    async with serve(
        echo,
        "127.0.0.1",
        19000,
        ping_interval=20,
        ping_timeout=20,
    ):
        print("WebSocket backend listening on 127.0.0.1:19000")
        await asyncio.Future()

asyncio.run(main())
```

Chạy backend:

```bash
/tmp/ws-venv/bin/python /tmp/ws_echo.py
```

Server nghe loopback port 19000, echo message và gửi Ping định kỳ. Đây là server học tập, không có authentication, authorization hay kiểm soát Origin production.

### 14.2. Cấu hình Nginx riêng cho lab

Tạo file `/tmp/nginx-websocket-lab.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-websocket-lab.pid;
error_log /tmp/nginx-websocket-lab-error.log info;

events {
    worker_connections 512;
}

http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    log_format websocket_lab
        '$time_iso8601 "$request" status=$status '
        'upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'request_time=$request_time';

    access_log /tmp/nginx-websocket-lab-access.log websocket_lab;

    upstream ws_backend {
        server 127.0.0.1:19000;
    }

    server {
        listen 127.0.0.1:18080;
        server_name localhost;

        location /ws/ {
            proxy_pass http://ws_backend;
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;

            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_read_timeout 75s;
            proxy_send_timeout 75s;
        }
    }
}
```

Đây là cấu hình cấp `main` riêng cho lab. Nếu Nginx hiện tại đã có `events`/`http`, không dán nguyên hai khối đó vào cấu hình hiện tại. Cổng 18080/19000 và file PID/log phải chưa bị instance khác sử dụng.

Kiểm tra và khởi động đúng instance:

```bash
sudo nginx -t -c /tmp/nginx-websocket-lab.conf
sudo nginx -c /tmp/nginx-websocket-lab.conf
```

### 14.3. Tạo client gửi và nhận message

Tạo `/tmp/ws_client.py`:

```python
from websockets.sync.client import connect

url = "ws://127.0.0.1:18080/ws/"

with connect(url, open_timeout=5) as websocket:
    websocket.send("xin chao tu client")
    print(websocket.recv())

    websocket.send("message thu hai")
    print(websocket.recv())
```

Chạy:

```bash
/tmp/ws-venv/bin/python /tmp/ws_client.py
```

Kết quả kỳ vọng:

```text
echo: xin chao tu client
echo: message thu hai
```

Điều này chứng minh handshake và truyền dữ liệu hai chiều qua Nginx hoạt động trong lab.

### 14.4. Kiểm tra log và timeout

Sau khi client đóng session, đọc:

```bash
tail -n 30 /tmp/nginx-websocket-lab-access.log
tail -n 30 /tmp/nginx-websocket-lab-error.log
```

Kỳ vọng access log có `status=101` và upstream `127.0.0.1:19000`. Dòng log có thể chỉ được ghi **sau khi client đóng kết nối**.

Thử giảm `proxy_read_timeout` xuống 5 giây, tắt ping ở backend hoặc cấu hình khoảng ping dài hơn. Quan sát kết nối bị đóng khi upstream không gửi dữ liệu trong thời gian timeout. Khôi phục heartbeat nhỏ hơn timeout rồi kiểm tra lại.

### 14.5. Dừng instance lab

```bash
sudo nginx -s quit -c /tmp/nginx-websocket-lab.conf
```

Dừng Python server bằng Ctrl+C trong terminal backend. Không dùng `systemctl restart nginx` để dọn một instance lab có PID riêng.

## 15. Bài tập thực hành

### Bài tập A — Đọc handshake

Client gửi Upgrade và Sec-WebSocket-Version 13 nhưng backend trả `HTTP/1.1 200 OK` thay vì `101`.

**Câu hỏi:** Kết nối đã thành WebSocket chưa? Cần kiểm tra gì?

**Đáp án:** Chưa. Kiểm tra backend route, header Upgrade/Connection tới upstream, xác thực, version, Origin và response backend. 200 có thể là trang HTTP bình thường chứ không phải tunnel.

### Bài tập B — Sửa cấu hình thiếu header

Cấu hình:

```nginx
location /ws/ {
    proxy_pass http://ws_backend;
    proxy_http_version 1.1;
}
```

Bổ sung:

```nginx
proxy_set_header Upgrade $http_upgrade;
proxy_set_header Connection $connection_upgrade;
```

Và khai báo `map` ở context `http`:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}
```

### Bài tập C — Kết nối tự đóng sau 60 giây

WebSocket hoạt động bình thường nhưng session idle bị đóng sau khoảng 60 giây. Backend không phát message hoặc ping.

**Đáp án:** `proxy_read_timeout` mặc định hoặc timeout LB/CDN có thể là 60 giây. Tăng timeout theo yêu cầu và thiết kế server Ping/heartbeat định kỳ nhỏ hơn idle timeout ngắn nhất của toàn tuyến. Không chỉ tăng Nginx nếu tầng trước vẫn đóng kết nối.

### Bài tập D — Backend restart giữa session

Một backend đang giữ 5.000 WebSocket bị restart. Nginx có hai backend còn khỏe.

**Đáp án:** Nginx không chuyển 5.000 session đang mở sang backend thứ hai. Tunnel đã gắn với peer ban đầu; client cần reconnect và backend mới khôi phục state/subscription nếu ứng dụng hỗ trợ.

### Bài tập E — Chọn thuật toán cân bằng tải

Hai backend nhận số handshake tương đương, nhưng session trên backend A trung bình 10 phút, backend B trung bình 20 giây.

**Đáp án:** Round robin cân bằng số lần chọn lúc handshake, không cân bằng tuổi thọ session; A có thể tích lũy nhiều kết nối hơn. Có thể đánh giá `least_conn` và đo session count/tải thực tế.

### Bài tập F — Bảo mật Origin

Backend chỉ xác thực cookie session nhưng không kiểm tra Origin. Một website khác có thể khiến browser của người dùng đã đăng nhập mở WebSocket tới endpoint.

**Đáp án:** Có nguy cơ Cross-Site WebSocket Hijacking nếu browser tự gửi cookie phù hợp. Cần allowlist Origin, cookie policy, xác thực và authorization phía server. Origin không thay authentication vì client không phải browser có thể giả mạo header.

### Bài tập G — Tính capacity sơ bộ

Một Nginx có 4 worker, `worker_connections 4096` mỗi worker. Một WebSocket proxied cần hai socket ở Nginx.

**Đáp án:** Không thể khẳng định phục vụ chính xác 8.192 session. `4 × 4096` là giới hạn kết nối danh nghĩa trước khi trừ kết nối khác; một tunnel thường cần hai connection, nhưng còn FD limit, phân bố, HTTP traffic, upstream khác, memory và OS. Đây chỉ là ước lượng ban đầu; phải load test và đo.

## 16. Checklist triển khai WebSocket qua Nginx

- [ ] Backend có endpoint WebSocket đúng path và hỗ trợ version phù hợp.
- [ ] Handshake client gửi `Upgrade: websocket`, `Connection: Upgrade` và `Sec-WebSocket-Version` hợp lệ.
- [ ] Backend trả `101 Switching Protocols` cùng header handshake đúng.
- [ ] Nginx đặt `proxy_http_version 1.1` cho đường HTTP/1.1 Upgrade.
- [ ] Có `proxy_set_header Upgrade` và `Connection` điều khiển bằng `map`.
- [ ] `proxy_pass` giữ/biến đổi URI đúng với route backend.
- [ ] Host và `X-Forwarded-*` được truyền theo hợp đồng ứng dụng.
- [ ] Dùng `wss://` cho ứng dụng công khai; certificate, SNI và TLS hợp lệ.
- [ ] Nếu TLS tới upstream, xác minh CA, SAN, SNI và certificate.
- [ ] `proxy_read_timeout` phù hợp heartbeat và idle timeout của mọi tầng.
- [ ] Backend/client xử lý Ping/Pong, Close, reconnect với backoff/jitter.
- [ ] Thuật toán cân bằng tải phù hợp session dài; đo kết nối active theo peer.
- [ ] Ứng dụng khôi phục session/state sau reconnect; không dựa vào tunnel cũ.
- [ ] Đã tính worker connections, hai socket mỗi tunnel, FD, memory và network capacity.
- [ ] Có giới hạn handshake/session hợp lý và không làm nghẽn reconnect sau sự cố.
- [ ] Origin được kiểm tra theo allowlist; xác thực và authorization do ứng dụng đảm nhiệm.
- [ ] Message size/rate/schema được kiểm soát ở backend.
- [ ] Log ghi status 101, upstream, duration và lỗi mà không làm lộ token/payload.
- [ ] Đã test handshake, hai chiều, idle timeout, backend restart và CDN/LB.
- [ ] Chạy `nginx -t` trước reload và quan sát log/metrics sau triển khai.

---

### Ghi nhớ

**WebSocket bắt đầu bằng HTTP/1.1 Upgrade handshake và chỉ trở thành kết nối WebSocket sau response `101 Switching Protocols` hợp lệ.** Nginx reverse proxy phải chuyển tiếp rõ ràng `Upgrade` và `Connection`; dùng `map` để xử lý đúng request có và không có Upgrade. Sau handshake, Nginx chuyển tiếp frame hai chiều trên tunnel đã gắn với một backend.

WebSocket thường giữ kết nối lâu, nên cần phối hợp `proxy_read_timeout`, heartbeat Ping/Pong và timeout ở CDN/LB. Cân bằng tải diễn ra khi handshake, không phải cho từng message; tunnel đang mở không thể được Nginx tự chuyển sang backend khác. Client reconnect, state recovery, xác thực, Origin validation, giới hạn kết nối và giám sát tài nguyên là phần thiết kế cần có để dịch vụ realtime vận hành ổn định.
