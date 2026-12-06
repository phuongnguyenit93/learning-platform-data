# Chuyển Upgrade và Connection qua Nginx

WebSocket bắt đầu bằng một HTTP handshake, sau đó chuyển sang một kết nối hai chiều kéo dài. Khi Nginx làm reverse proxy, chỉ cấu hình `proxy_pass` tới backend thường là chưa đủ: hai header `Upgrade` và `Connection` thuộc nhóm **hop-by-hop headers**, nên Nginx không tự động chuyển tiếp chúng như các header thông thường. Nếu không thiết lập lại đúng cách, client có thể gửi yêu cầu WebSocket nhưng backend chỉ nhận một request HTTP bình thường, trả 400/426 hoặc không bao giờ chuyển sang chế độ tunnel.

Bài học thuộc chương **WebSocket** của module **NETWORK_PROXY_NGINX**. Nội dung tập trung vào cách Nginx chuyển tiếp `Upgrade` và `Connection`, dùng `map` để xử lý cả request có và không có Upgrade, cấu hình HTTP/1.1, nhận diện phản hồi 101 và duy trì tunnel. Bài cũng liên hệ với WSS/TLS, upstream, cân bằng tải, timeout, heartbeat, xác thực và kiểm thử.

Sau bài học, bạn có thể:

- Mô tả HTTP/1.1 WebSocket handshake và ý nghĩa của request/response 101.
- Giải thích vì sao `Upgrade` và `Connection` cần được thiết lập lại tại reverse proxy.
- Cấu hình `map`, `proxy_http_version 1.1`, `proxy_set_header Upgrade` và `proxy_set_header Connection` đúng ngữ cảnh.
- Phân biệt TLS client → Nginx với TLS Nginx → upstream trong mô hình WSS.
- Chọn timeout/heartbeat phù hợp cho kết nối kéo dài, đồng thời hiểu giới hạn của retry và load balancing sau khi tunnel đã hình thành.
- Kiểm tra handshake, xác minh virtual host và chẩn đoán 400/404/426/502/504 bằng curl, log và công cụ WebSocket chuyên dụng.

## 1. WebSocket bắt đầu bằng HTTP rồi chuyển thành tunnel

### 1.1. HTTP Upgrade là gì?

WebSocket cho phép client và server trao đổi dữ liệu hai chiều trên một kết nối kéo dài. Với handshake WebSocket cổ điển qua HTTP/1.1, client gửi một request GET kèm các header yêu cầu chuyển giao thức:

~~~http
GET /ws/chat HTTP/1.1
Host: ws.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app.example.test
~~~

Các trường chính:

| Header | Vai trò |
|---|---|
| `Upgrade: websocket` | Đề nghị chuyển kết nối sang giao thức WebSocket |
| `Connection: Upgrade` | Báo rằng `Upgrade` là header hop-by-hop cần được áp dụng cho chặng kết nối hiện tại |
| `Sec-WebSocket-Key` | Nonce Base64 do client tạo cho handshake |
| `Sec-WebSocket-Version: 13` | Phiên bản WebSocket được yêu cầu phổ biến hiện nay |
| `Origin` | Origin của trang khởi tạo kết nối trong trình duyệt; server có thể dùng để kiểm tra nguồn |

Nếu chấp nhận, server trả:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
~~~

Sau `101 Switching Protocols`, hai bên chuyển sang trao đổi WebSocket frames trên kết nối đã nâng cấp. Đây không còn là một request HTTP thông thường với một response body ngắn.

### 1.2. Vì sao phải có cả Upgrade và Connection?

`Upgrade` nêu giao thức mong muốn. `Connection` chỉ ra rằng header `Upgrade` áp dụng cho kết nối hiện tại. Trong HTTP/1.1, đây là một cặp có ý nghĩa với cơ chế chuyển giao thức.

Nginx không tự động chuyển tiếp một số header hop-by-hop. `Connection` và `Upgrade` thuộc nhóm này; reverse proxy cần **tạo lại các header phù hợp cho chặng Nginx → upstream**.

Nếu chỉ chuyển `Upgrade` nhưng thiếu `Connection`, backend có thể không nhận diện yêu cầu nâng cấp. Nếu gửi `Connection: upgrade` nhưng không có `Upgrade: websocket`, request cũng không phải handshake WebSocket hợp lệ.

### 1.3. Handshake thành công chưa có nghĩa ứng dụng hoạt động đúng

Sau khi backend chấp nhận, Nginx có thể chuyển sang chế độ tunnel và ghi status `101`. Nhưng vẫn có thể gặp lỗi sau đó:

- Backend không hiểu message format của ứng dụng.
- Authentication hết hạn hoặc session bị thu hồi.
- Client và server không thống nhất subprotocol.
- Một bên không gửi heartbeat nên kết nối bị idle timeout.
- Backend restart hoặc mạng đứt sau handshake.
- Message bị xử lý trùng khi client reconnect.

Do đó cần kiểm tra riêng **handshake**, **vòng đời kết nối** và **logic message**.

## 2. Nginx không tự chuyển tiếp hop-by-hop headers

### 2.1. Hành vi của reverse proxy

Giả sử client gửi:

~~~http
Connection: keep-alive, Upgrade
Upgrade: websocket
~~~

Nginx nhận request, chọn location rồi proxy tới backend. Các header hop-by-hop không tự được chuyển tiếp như header end-to-end. Cấu hình proxy mặc định có thể tạo header Connection riêng; nếu không thiết lập lại Upgrade, upstream không nhận được đúng yêu cầu.

Cấu hình cần có trong location WebSocket:

~~~nginx
proxy_http_version 1.1;
proxy_set_header Upgrade $http_upgrade;
proxy_set_header Connection $connection_upgrade;
~~~

- `proxy_http_version 1.1` yêu cầu Nginx dùng HTTP/1.1 khi nói chuyện với upstream.
- `$http_upgrade` chứa giá trị header Upgrade mà Nginx nhận từ client.
- `$connection_upgrade` là biến do `map` tạo, chọn giá trị Connection thích hợp.

Việc cấu hình HTTP/1.1 rõ ràng giúp tương thích với cách proxy WebSocket cổ điển hoạt động. Đừng giả định mọi phiên bản Nginx hoặc cấu hình mặc định đều dùng cùng một phiên bản HTTP upstream.

### 2.2. Vì sao không đặt Connection: upgrade cho mọi request?

Nếu dùng một cấu hình toàn cục như:

~~~nginx
# Không nên áp dụng tùy tiện cho tất cả HTTP request:
proxy_set_header Connection "upgrade";
~~~

mọi request proxy có thể mang Connection: Upgrade kể cả khi client không yêu cầu WebSocket. Điều này làm sai ngữ nghĩa của các request HTTP thông thường, ảnh hưởng cách upstream xử lý keepalive hoặc các kết nối trung gian.

Thay vào đó, dùng `map` để tạo giá trị có điều kiện: có Upgrade thì gửi `upgrade`; không có thì dùng `close` hoặc chính sách Connection phù hợp cho chặng upstream.

## 3. Dùng map để tạo Connection header đúng điều kiện

### 3.1. Khai báo map trong http context

Directive `map` phải được khai báo ở ngữ cảnh `http`, không đặt bên trong `server` hoặc `location`:

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    # Các upstream và server khác đặt ở đây.
}
~~~

Cách hoạt động:

| Giá trị `$http_upgrade` | `$connection_upgrade` | Header gửi upstream |
|---|---|---|
| `websocket` | `upgrade` | `Connection: upgrade` |
| Một giá trị Upgrade khác | `upgrade` | `Connection: upgrade` |
| Rỗng/không có header | `close` | `Connection: close` |

`map` được đánh giá khi dùng biến; nó không phải một proxy riêng hay một bước gọi backend. Cách này cho phép một location xử lý cả request HTTP thông thường và request yêu cầu Upgrade mà không gắn Connection Upgrade vào mọi request.

### 3.2. Vì sao dùng chuỗi rỗng?

Dòng:

~~~nginx
'' close;
~~~

là nhánh dành cho giá trị rỗng. Khi client không gửi `Upgrade`, Nginx không yêu cầu backend nâng cấp giao thức. Giá trị `close` yêu cầu upstream đóng kết nối sau response theo ngữ nghĩa HTTP/1.1 Connection header; nếu kiến trúc cần giữ keepalive cho request HTTP thường, hãy cân nhắc tách location hoặc chính sách kết nối riêng thay vì dùng map WebSocket chung cho mọi loại request.

Một mô hình khác là tách riêng location chỉ phục vụ WebSocket, kiểm tra Upgrade bắt buộc và dùng `Connection "upgrade"` cố định tại đó. Dù chọn cách nào, phải biết location đó có chấp nhận request thường hay không.

### 3.3. Biến map phải được đặt ở đúng phạm vi

Ví dụ sai về ngữ cảnh:

~~~nginx
server {
    listen 443 ssl;

    location /ws/ {
        # map không được khai báo tại location:
        # map $http_upgrade $connection_upgrade { ... }
    }
}
~~~

Khai báo `map` một lần trong `http` rồi dùng biến tại nhiều server/location. Điều này giúp cấu hình rõ ràng và tránh lỗi parser khi Nginx kiểm tra cấu hình.

## 4. Cấu hình WebSocket reverse proxy hoàn chỉnh

### 4.1. Mô hình HTTP giữa Nginx và backend

~~~mermaid
sequenceDiagram
    participant C as Browser / WebSocket client
    participant N as Nginx
    participant U as WebSocket backend
    C->>N: GET + Upgrade: websocket
    Note over N: map tạo Connection=upgrade
    N->>U: HTTP/1.1 GET + Upgrade + Connection
    U-->>N: 101 Switching Protocols
    N-->>C: 101 Switching Protocols
    loop WebSocket session
        C->>N: WebSocket frame
        N->>U: Chuyển frame
        U-->>N: WebSocket frame
        N-->>C: Chuyển frame
    end
~~~

Nginx xử lý handshake như HTTP trước. Khi client yêu cầu Upgrade và upstream trả `101`, Nginx chuyển sang tunnel hai chiều. Các frame sau đó đi qua tunnel; Nginx không cân bằng tải từng frame như một request HTTP độc lập.

### 4.2. Cấu hình ở cấp http và server

Ví dụ dưới đây dùng Nginx HTTPS ở phía client và HTTP nội bộ tới backend:

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    upstream websocket_backend {
        least_conn;
        server 10.30.0.21:8080;
        server 10.30.0.22:8080;
    }

    server {
        listen 443 ssl;
        server_name ws.example.test;

        ssl_certificate     /etc/nginx/tls/ws.fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/ws.key;

        location /ws/ {
            proxy_pass http://websocket_backend;

            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 3s;
            proxy_send_timeout 30s;
            proxy_read_timeout 75s;
        }
    }
}
~~~

Các IP backend, domain và đường dẫn certificate chỉ là ví dụ. Thay bằng hạ tầng đã được quản lý; Nginx worker cần quyền đọc certificate/private key. Đoạn này minh họa một cấu hình trong `http` hiện hữu, không phải yêu cầu tạo thêm một khối `http` nếu file chính đã có.

### 4.3. Giải thích từng dòng quan trọng

- `upstream websocket_backend` nhóm các backend có thể nhận handshake.
- `least_conn` chọn server có ít kết nối đang hoạt động hơn theo cơ chế upstream; phù hợp trong một số hệ thống vì WebSocket có vòng đời dài và số kết nối ảnh hưởng tải.
- `proxy_pass http://websocket_backend` chuyển request đến nhóm backend.
- `proxy_http_version 1.1` dùng HTTP/1.1 cho chặng upstream.
- `Upgrade` và `Connection` được thiết lập lại cho handshake.
- `Host` giữ hostname public mà ứng dụng có thể cần để định tuyến; nếu backend cần hostname nội bộ riêng, đặt giá trị theo thiết kế.
- `X-Real-IP` và `X-Forwarded-For` chuyển thông tin client theo trust policy của hệ thống.
- `X-Forwarded-Proto` cho backend biết scheme mà Nginx nhận từ client. Nếu Nginx đứng sau một TLS terminator khác, phải xác minh nguồn header scheme trước khi tin.
- Timeout đặt giới hạn khoảng im lặng trong từng hướng proxy; cần điều chỉnh theo heartbeat và timeout của các lớp khác.

### 4.4. Chỉ phục vụ WebSocket tại một location

Nếu `/ws/` chỉ dành cho WebSocket, có thể từ chối request thiếu Upgrade:

~~~nginx
location /ws/ {
    if ($http_upgrade = "") {
        return 400;
    }

    proxy_pass http://websocket_backend;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
}
~~~

`if` dùng với `return` là một trường hợp đơn giản thường được dùng trong Nginx. Cần cân nhắc backend có hỗ trợ request không Upgrade trên cùng path hay không. Nếu có health endpoint hoặc HTTP fallback, hãy tách route hoặc cho phép hành vi đó có chủ đích.

## 5. Đường dẫn URI và Host khi proxy WebSocket

### 5.1. proxy_pass không có URI thay thế

Với:

~~~nginx
location /ws/ {
    proxy_pass http://websocket_backend;
}
~~~

Nginx chuyển URI request theo quy tắc location/proxy_pass, trong trường hợp này không có URI mới được chỉ định sau tên upstream. Backend có thể nhận `/ws/chat` như client gửi.

### 5.2. proxy_pass có URI có thể thay prefix

~~~nginx
location /ws/ {
    proxy_pass http://websocket_backend/socket/;
}
~~~

Với prefix location, phần URI khớp location có thể được thay bằng URI trong `proxy_pass`. Ví dụ `/ws/chat` có thể được chuyển thành `/socket/chat`. Đây là thay đổi route, không liên quan tới Upgrade header, nhưng nếu backend chỉ nghe path khác thì handshake có thể trả 404 dù headers đã đúng.

Hãy kiểm tra URI thực tế backend nhận được trong access log, đặc biệt khi dùng regex location, rewrite hoặc biến trong `proxy_pass`.

### 5.3. Host header và routing backend

Mặc định, Nginx có thể gửi Host theo giá trị proxy module cấu hình. Nếu backend dùng virtual host hoặc tenant routing, cần đặt Host phù hợp:

~~~nginx
proxy_set_header Host ws.internal.example.test;
~~~

Host header không thay SNI khi upstream dùng HTTPS. Nếu backend HTTPS, tên TLS được gửi qua `proxy_ssl_name`/SNI và Host HTTP cần được cấu hình độc lập theo hợp đồng ứng dụng.

## 6. WSS: TLS phía client và TLS phía upstream

### 6.1. Hai chặng mã hóa độc lập

~~~mermaid
flowchart LR
    C["Browser<br/>wss://ws.example.test"] -->|"TLS 1"| N["Nginx"]
    N -->|"ws://10.30.0.21:8080"| U["Backend"]
~~~

Trong mô hình này:

- Browser dùng `wss://` và xác minh certificate của Nginx.
- Nginx giải mã lưu lượng rồi chuyển WebSocket qua HTTP nội bộ tới backend.
- Backend không nhận TLS ở chặng này; cần bảo vệ bằng network segmentation và chính sách mạng phù hợp.

Nếu Nginx kết nối backend bằng WSS:

~~~mermaid
flowchart LR
    C["Browser"] -->|"TLS 1: public cert"| N["Nginx"]
    N -->|"TLS 2: internal cert"| U["WSS backend"]
~~~

Nginx phải xác minh certificate backend nếu yêu cầu bảo vệ danh tính upstream.

### 6.2. Cấu hình WSS tới upstream

~~~nginx
upstream websocket_tls_backend {
    server 10.30.0.31:8443;
}

location /ws/ {
    proxy_pass https://websocket_tls_backend;

    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_set_header Host ws.internal.example.test;

    proxy_ssl_server_name on;
    proxy_ssl_name ws.internal.example.test;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/pki/internal-ca.pem;
    proxy_ssl_verify_depth 2;

    proxy_read_timeout 75s;
}
~~~

Các directive `proxy_ssl_*` áp dụng cho kết nối TLS từ Nginx đến upstream. `proxy_ssl_server_name on` bật SNI; `proxy_ssl_name` chỉ định tên mong đợi; `proxy_ssl_verify on` bật xác minh certificate; CA file chứa CA tin cậy.

Nếu certificate backend không hợp lệ, handshake upstream phải thất bại thay vì âm thầm chuyển dữ liệu tới máy không được xác minh. Không dùng `proxy_ssl_verify off` như cách sửa lâu dài cho lỗi WSS.

### 6.3. Test WSS từ client

~~~bash
curl -v --http1.1 https://ws.example.test/ws/
~~~

Lệnh này kiểm tra TLS và HTTP route, nhưng chưa gửi WebSocket handshake headers. Để kiểm tra handshake cần thêm các header ở phần lab bên dưới hoặc dùng công cụ WebSocket chuyên dụng.

Với certificate CA nội bộ:

~~~bash
curl -v --cacert /path/to/internal-root-ca.pem \
  https://ws.example.test/ws/
~~~

Không dùng `-k` trong kiểm thử production; bỏ xác minh certificate có thể che lỗi hostname, chain hoặc CA.

## 7. Timeout và heartbeat cho tunnel dài hạn

### 7.1. proxy_read_timeout và khoảng im lặng từ upstream

Sau khi WebSocket tunnel hình thành, `proxy_read_timeout` giới hạn khoảng thời gian giữa các lần đọc liên tiếp từ upstream. Giá trị mặc định của proxy module thường là 60 giây. Nếu backend không gửi dữ liệu trong khoảng đó, Nginx có thể đóng tunnel.

~~~nginx
location /ws/ {
    proxy_read_timeout 75s;
    proxy_send_timeout 30s;
    proxy_pass http://websocket_backend;
}
~~~

`proxy_read_timeout` không phải giới hạn tổng tuổi thọ của WebSocket. Một phiên có thể kéo dài nhiều giờ nếu có dữ liệu/heartbeat phù hợp và không có timeout ngắn hơn ở client, LB hoặc firewall.

### 7.2. Ping/Pong giữ kết nối sống

WebSocket hỗ trợ control frames Ping và Pong. Backend có thể gửi Ping định kỳ; client tự động hoặc ứng dụng phản hồi Pong. Khi backend gửi frame qua upstream, Nginx có dữ liệu để đọc và khoảng chờ upstream được làm mới.

Một quy tắc thực tế là heartbeat server-to-client phải ngắn hơn timeout idle nhỏ nhất trên toàn đường đi, có thêm dư địa cho jitter mạng. Ví dụ:

~~~text
Nginx proxy_read_timeout: 75s
Load balancer idle timeout: 90s
Firewall idle timeout: 120s
Backend Ping interval: 25s
~~~

Các giá trị này chỉ minh họa. Cần biết timeout thật của từng tầng. Ping do client gửi tới backend không nhất thiết đặt lại timer **đọc từ upstream** tại Nginx; backend phản hồi Pong hoặc gửi frame server-to-client mới tạo lưu lượng theo hướng đó.

### 7.3. Phân biệt các timeout

| Timeout | Hướng/giai đoạn | Tác dụng với WebSocket |
|---|---|---|
| `proxy_connect_timeout` | Nginx thiết lập kết nối upstream | Giới hạn mở kết nối tới backend cho handshake |
| `proxy_send_timeout` | Nginx ghi dữ liệu tới upstream | Giới hạn khoảng chờ giữa các lần ghi về backend |
| `proxy_read_timeout` | Nginx đọc dữ liệu từ upstream | Giới hạn khoảng im lặng từ backend |
| `send_timeout` | Nginx ghi response/dữ liệu tới client | Có thể ảnh hưởng khi client không nhận dữ liệu đủ nhanh |
| `keepalive_timeout` | HTTP keepalive trước khi request/tunnel hình thành | Không phải timeout tổng cho WebSocket tunnel đã nâng cấp |
| Client/LB idle timeout | Các chặng ngoài Nginx | Có thể đóng kết nối trước timeout Nginx |

Không tăng mọi timeout lên vô hạn. Kết nối lâu dài tiêu thụ file descriptor, socket, bộ nhớ và trạng thái ứng dụng. Cần giới hạn số session, heartbeat, cơ chế phát hiện client chết và chính sách reconnect.

## 8. Load balancing và vòng đời backend

### 8.1. Cân bằng tải chỉ diễn ra lúc chọn backend cho handshake

Khi Nginx nhận request WebSocket mới, nó chọn một server trong upstream group. Nếu backend trả 101, tunnel được gắn với server đó trong suốt phiên:

~~~mermaid
flowchart TD
    A["WebSocket handshake mới"] --> B["Nginx chọn backend"]
    B --> C["Backend A trả 101"]
    C --> D["Tunnel hai chiều gắn với A"]
    D --> E["Client gửi/nhận nhiều frame"]
    E --> F{"Tunnel kết thúc?"}
    F -->|"Chưa"| E
    F -->|"Đã kết thúc"| G["Client có thể reconnect"]
    G --> B
~~~

Nginx không chuyển từng frame sang backend khác để cân bằng tải. Nếu backend A restart giữa phiên, tunnel bị ngắt; client cần reconnect và Nginx có thể chọn backend B cho handshake mới.

### 8.2. Chọn thuật toán upstream

- **Round robin mặc định:** phân phối các handshake mới theo vòng.
- **`least_conn`:** hữu ích khi session dài và số lượng kết nối hoạt động phản ánh tải tốt hơn số request handshake.
- **`ip_hash`:** có thể tạo tính ổn định theo IP client trong một số trường hợp, nhưng NAT/proxy có thể gom nhiều người dùng cùng IP và phân phối lệch.
- **Shared state/pub-sub:** nếu backend cần chia sẻ trạng thái session hoặc phát broadcast giữa các node, giải quyết ở tầng ứng dụng/message broker; sticky routing không thay thế state replication.

Một WebSocket connection có thể sống lâu hơn nhiều request HTTP ngắn. Vì vậy số handshake mỗi giây không phản ánh số session đang hoạt động hoặc mức tiêu thụ tài nguyên.

### 8.3. Health check và passive failure

Một backend trả 101 cho handshake không chứng minh mọi chức năng message đều khỏe. Ngược lại, Nginx có thể chỉ nhận biết một backend lỗi khi kết nối hoặc request thực tế thất bại, tùy cấu hình health check và phiên bản/edition.

Cần health endpoint riêng cho readiness, metrics session, lỗi message, reconnect rate và queue/backpressure. Khi triển khai, drain backend trước khi restart để giảm số tunnel bị cắt đột ngột.

### 8.4. Không thể retry một tunnel đã bắt đầu

`proxy_next_upstream` có thể giúp thử backend khác trong một số lỗi **trước khi response được gửi tới client**. Nhưng khi backend đã trả 101 và Nginx đã nâng cấp, tunnel đã bắt đầu; Nginx không thể âm thầm chuyển các frame đang chạy sang một server khác.

Khi reconnect, ứng dụng phải quyết định:

- Client có cần xác thực lại không?
- Có thể khôi phục subscription/room/session không?
- Có sequence number hoặc cursor để nhận lại message bị lỡ không?
- Message cuối cùng có thể đã được backend xử lý dù client không nhận được ACK không?
- Gửi lại message có cần idempotency key không?

## 9. Bảo mật handshake và kiểm soát Origin

### 9.1. Origin giúp chống Cross-Site WebSocket Hijacking

Trình duyệt gửi `Origin` trong WebSocket handshake. Nếu ứng dụng dùng cookie session tự động kèm theo request, một website khác có thể thử mở WebSocket tới domain ứng dụng của người dùng. Backend nên kiểm tra Origin theo allowlist phù hợp để giảm rủi ro Cross-Site WebSocket Hijacking (CSWSH).

Ví dụ Nginx chỉ cho phép một origin trình duyệt cụ thể:

~~~nginx
map $http_origin $ws_origin_allowed {
    default 0;
    "https://app.example.test" 1;
}

server {
    location /ws/ {
        if ($ws_origin_allowed = 0) {
            return 403;
        }

        proxy_pass http://websocket_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
    }
}
~~~

Đây là ví dụ cho endpoint chỉ phục vụ browser có Origin xác định. Client không gửi Origin sẽ bị từ chối; nếu có native client, cần quy định xác thực và chính sách Origin riêng thay vì mở mặc định mà không đánh giá.

**Origin không phải authentication.** Một client không phải trình duyệt có thể tự đặt header Origin. Backend vẫn phải xác thực session/token/certificate và phân quyền từng hành động. Không coi một Origin hợp lệ là bằng chứng người dùng đã đăng nhập.

### 9.2. Authentication và authorization

Handshake là request HTTP nên có thể được bảo vệ bằng cookie/session, token, mTLS hoặc cơ chế xác thực phù hợp. Sau khi tunnel hình thành, HTTP headers không được gửi lại cho từng message. Backend cần:

- Xác thực kết nối ngay khi handshake.
- Gắn session với danh tính và quyền cụ thể.
- Kiểm tra quyền của từng loại message/action.
- Xử lý logout, token expiry và thu hồi quyền trong khi socket còn mở.
- Đóng kết nối khi session bị thu hồi hoặc vượt chính sách.

Không dựa vào URL query token nếu token có thể lọt vào access log, browser history hoặc hệ thống tracing. Nếu giao thức/client buộc dùng query token, cần giới hạn thời gian, quyền và redaction log.

### 9.3. Giới hạn request và message

`limit_req` có thể giới hạn tần suất HTTP handshake theo route/khóa ở thời điểm request được xử lý. Nhưng sau khi 101 hoàn tất, Nginx không phân tích từng WebSocket frame để áp một quota message-level.

Tương tự, `client_max_body_size` giới hạn HTTP request body, không phải kích thước từng WebSocket frame trong tunnel. Backend phải tự áp:

- Giới hạn kích thước frame/message.
- Giới hạn message mỗi giây theo user/session.
- Giới hạn số subscription, room và concurrent session.
- Giới hạn tốc độ phát dữ liệu để chống client chậm.
- Validation schema và authorization cho từng message.

Nginx có thể giới hạn kết nối ở tầng HTTP theo cấu hình phù hợp, nhưng quota theo user/account và từng message nên được thực hiện trong ứng dụng hoặc gateway hiểu WebSocket protocol.

## 10. HTTP/2 và WebSocket: đừng nhầm Upgrade cổ điển với Extended CONNECT

Bài cấu hình `Upgrade`/`Connection` ở trên mô tả **WebSocket handshake qua HTTP/1.1**. Với HTTP/2, connection-specific hop-by-hop headers như `Connection` và `Upgrade` không được dùng theo cách HTTP/1.1. WebSocket qua HTTP/2 được định nghĩa bằng cơ chế **Extended CONNECT** (RFC 8441), dùng pseudo-header `:protocol` khi các bên hỗ trợ.

Do đó:

- `proxy_http_version 1.1` trong cấu hình Nginx là thiết lập **chặng Nginx → upstream**; nó không tự bật WebSocket Extended CONNECT ở chặng client → Nginx.
- Không mặc định client HTTP/2 có thể gửi header Upgrade cổ điển trong HTTP/2.
- Khả năng hỗ trợ Extended CONNECT phụ thuộc Nginx version, module, cấu hình và các proxy/CDN trung gian.
- Khi cần tương thích rộng, có thể dùng HTTP/1.1 Upgrade cho WebSocket cổ điển và kiểm tra rõ giao thức thực tế bằng client/network trace.

`curl --http2` kiểm tra HTTP/2 cho HTTP request thông thường; nó không tự tạo một WebSocket Extended CONNECT session chỉ vì ALPN chọn `h2`. Hãy dùng client WebSocket hỗ trợ đúng phương thức transport đang thử.

## 11. Kiểm tra handshake bằng curl

### 11.1. Gửi request HTTP/1.1 Upgrade

Có thể dùng một key mẫu trong môi trường lab:

~~~bash
curl --http1.1 -i -v --max-time 3 \
  -H 'Host: ws.example.test' \
  -H 'Origin: https://app.example.test' \
  -H 'Upgrade: websocket' \
  -H 'Connection: Upgrade' \
  -H 'Sec-WebSocket-Version: 13' \
  -H 'Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==' \
  https://ws.example.test/ws/chat
~~~

Nếu handshake hợp lệ, phần response headers có thể có:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
~~~

Key trong ví dụ là key thử nghiệm công khai theo ví dụ giao thức; client thực tế phải tạo nonce mới cho mỗi handshake. Lệnh curl này kiểm tra handshake ở mức HTTP. Sau 101, tunnel vẫn mở nên `--max-time 3` có thể khiến curl kết thúc với mã timeout sau khi đã in response 101. Trong bài test này, hãy phân biệt **handshake đã thành công** với **curl kết thúc vì tunnel còn mở**.

### 11.2. Vì sao curl không phải công cụ kiểm thử message đầy đủ?

Curl có thể gửi HTTP headers và cho biết server có trả 101 hay không, nhưng không phải client WebSocket tương tác hoàn chỉnh trong cách dùng thông thường. Nó không tự giúp kiểm tra toàn bộ:

- Gửi frame text/binary có masking đúng.
- Nhận Pong và xử lý Ping.
- Subprotocol negotiation.
- Fragmentation, close code và reconnect.
- Message schema, auth và quyền nghiệp vụ.

Dùng công cụ WebSocket chuyên dụng như `websocat` hoặc `wscat` để trao đổi message. Ví dụ với một client đã cài và được phép sử dụng:

~~~bash
websocat wss://ws.example.test/ws/chat
~~~

Hoặc:

~~~bash
wscat -c wss://ws.example.test/ws/chat
~~~

Cú pháp và tính năng xác minh CA tùy công cụ/phiên bản. Với CA nội bộ, cấu hình trust store của client đúng cách; không vô hiệu hóa xác minh TLS để “làm cho WebSocket kết nối được”.

### 11.3. Kiểm tra từng IP trong khi giữ SNI/hostname

Nếu có nhiều node Nginx hoặc LB:

~~~bash
curl --resolve ws.example.test:443:192.0.2.45 \
  --http1.1 -i -v --max-time 3 \
  -H 'Upgrade: websocket' \
  -H 'Connection: Upgrade' \
  -H 'Sec-WebSocket-Version: 13' \
  -H 'Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==' \
  https://ws.example.test/ws/chat
~~~

`--resolve` giúp kiểm tra một IP cụ thể mà URL vẫn dùng hostname `ws.example.test`, nhờ đó giữ đúng SNI và certificate hostname verification. IP tài liệu `192.0.2.45` cần được thay bằng IP node trong môi trường kiểm thử.

### 11.4. Không dùng HEAD để thử Upgrade

WebSocket handshake cổ điển yêu cầu GET. Lệnh `curl -I` gửi HEAD nên không chứng minh endpoint Upgrade hoạt động. Dùng GET với các header handshake như ví dụ trên hoặc client WebSocket chuyên dụng.

## 12. Log và chẩn đoán lỗi

### 12.1. Log access cho session

Một access log có thể ghi thông tin lúc request/tunnel kết thúc:

~~~nginx
log_format websocket_audit
    'rid=$request_id remote="$remote_addr" host="$host" '
    'uri="$request_uri" status=$status '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'request_time=$request_time '
    'bytes_sent=$bytes_sent body_bytes_sent=$body_bytes_sent '
    'upstream_sent="$upstream_bytes_sent" '
    'upstream_received="$upstream_bytes_received"';

server {
    access_log /var/log/nginx/websocket-access.log websocket_audit;
}
~~~

Các trường hữu ích:

| Biến | Cách dùng |
|---|---|
| `$status` | Handshake thành công thường ghi 101; lỗi trước tunnel có thể là 4xx/5xx |
| `$upstream_status` | Status backend trả cho handshake, nếu có |
| `$upstream_addr` | Backend được chọn |
| `$request_time` | Có thể phản ánh thời gian request/tunnel đến lúc kết thúc và ghi log |
| `$bytes_sent` | Số byte Nginx gửi cho client trong response/kết nối |
| `$upstream_bytes_sent` | Số byte Nginx gửi lên upstream |
| `$upstream_bytes_received` | Số byte Nginx nhận từ upstream |
| `$request_id` | Correlation ID để liên hệ log backend nếu đã chuyển tiếp |

Với session dài, access log thường chỉ xuất hiện khi request/tunnel kết thúc. Muốn quan sát session đang mở, cần metrics từ ứng dụng hoặc hệ thống giám sát kết nối đang hoạt động; không chờ access log đóng mới biết số session hiện tại.

### 12.2. Các triệu chứng thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| `400 Bad Request` | Handshake thiếu/sai header hoặc backend từ chối | Request headers, version/key, backend log |
| `404 Not Found` | URI được proxy sai hoặc backend không có route | `location`, `proxy_pass` URI, backend access log |
| `426 Upgrade Required` | Backend yêu cầu Upgrade nhưng Nginx không chuyển tiếp đúng | `proxy_http_version`, Upgrade/Connection |
| `502 Bad Gateway` | Không kết nối được backend, backend đóng sớm hoặc TLS upstream lỗi | `$upstream_addr`, error log, connect/TLS |
| `504 Gateway Timeout` | Backend không trả dữ liệu trong timeout | `proxy_read_timeout`, heartbeat, backend |
| Handshake 101 nhưng ngắt sau khoảng 60 giây | Backend không gửi dữ liệu/heartbeat trong default read timeout hoặc tầng khác idle timeout | Ping/Pong, LB/firewall timeout, error log |
| Một node chạy, node khác lỗi | Config/certificate/upstream không đồng bộ | Test từng IP bằng `--resolve` |
| Chỉ trình duyệt bị 403 | Origin/cookie/auth policy | `Origin`, cookie, backend authorization |
| Handshake thành công nhưng message bị lỗi | Ứng dụng/protocol/subprotocol/schema | Backend logs và WebSocket frame trace |
| Reconnect dồn dập | Backend restart, timeout, mạng hoặc client reconnect storm | Metrics session, close code, retry backoff |

Không kết luận `101` đồng nghĩa session đã hoạt động tốt. Nó chỉ cho biết handshake chuyển giao thức đã được chấp nhận; message sau đó vẫn có thể lỗi.

### 12.3. Error log và cấu hình đã nạp

Kiểm tra:

~~~bash
nginx -t
nginx -T
~~~

`nginx -T` giúp xác nhận `map` ở trong `http`, location đúng, upstream có tên phù hợp và các header proxy không bị location con ghi đè. Nếu có nhiều file include, đọc cấu hình tổng hợp thay vì chỉ nhìn một đoạn file riêng lẻ.

Không bật debug log rộng trong production lâu dài. Log WebSocket có thể tiết lộ IP, URI, session ID hoặc metadata; không ghi toàn bộ message/token vào access log Nginx.

## 13. Kiểm tra cấu hình và các quy tắc kế thừa

### 13.1. proxy_set_header có quy tắc kế thừa dễ gây bất ngờ

Nginx kế thừa các directive `proxy_set_header` từ cấp trên **chỉ khi cấp hiện tại không có directive `proxy_set_header` nào**. Ví dụ:

~~~nginx
server {
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

    location /ws/ {
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_pass http://websocket_backend;
    }
}
~~~

Trong location này, vì đã khai báo `proxy_set_header`, các header ở cấp server **có thể không được kế thừa** như người cấu hình mong đợi. Cần khai báo lại toàn bộ header quan trọng trong location:

~~~nginx
location /ws/ {
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-Proto $scheme;

    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;

    proxy_pass http://websocket_backend;
}
~~~

Đây là nguyên nhân phổ biến khiến backend mất Host hoặc forwarded client IP sau khi thêm hai dòng Upgrade/Connection.

### 13.2. map và upstream phải được đặt đúng context

- `map`: khai báo trong `http`.
- `upstream`: khai báo trong `http`.
- `proxy_set_header`: dùng trong `http`, `server` hoặc `location` theo phạm vi directive.
- `proxy_pass`: dùng trong location phù hợp.
- `listen ... ssl` và certificate: đặt trong server HTTPS tương ứng.

Đặt directive sai context khiến `nginx -t` báo lỗi. Đừng chỉ kiểm tra snippet mới; cần kiểm tra cấu hình tổng thể sau khi include.

### 13.3. Không cache một WebSocket tunnel như response HTTP thông thường

Handshake 101 tạo tunnel, không phải một representation HTTP thông thường để proxy cache lưu và phát lại cho client khác. Không áp `proxy_cache` cho route WebSocket theo cách dùng cache cho GET JSON/HTML. Tách location hoặc cache policy rõ ràng nếu cùng một server có cả REST API và WebSocket.

## 14. Các giao thức và tính năng liên quan

### 14.1. WebSocket khác SSE

| Thuộc tính | WebSocket | Server-Sent Events |
|---|---|---|
| Hướng dữ liệu | Hai chiều | Chủ yếu server → client |
| Handshake | HTTP Upgrade 101 (cổ điển HTTP/1.1) | HTTP response bình thường, thường 200 |
| Dữ liệu | WebSocket frames | Text stream theo định dạng SSE |
| Proxy headers | Cần xử lý Upgrade/Connection cho handshake cổ điển | Không cần Upgrade |
| Reconnect | Ứng dụng/client thiết kế | EventSource có cơ chế reconnect và event ID theo đặc tả |
| Buffering | Sau 101 là tunnel | `proxy_buffering off` thường hữu ích để chuyển sự kiện kịp thời |

Không thêm Upgrade/Connection vào mọi location chỉ vì SSE cũng là stream. SSE không chuyển giao thức bằng WebSocket handshake.

### 14.2. WebSocket khác gRPC

gRPC sử dụng HTTP/2 và các RPC stream, không dùng cặp HTTP/1.1 `Upgrade`/`Connection` theo cấu hình WebSocket cổ điển. Với Nginx, thường dùng `grpc_pass` và các directive `grpc_*`. Không copy nguyên location WebSocket sang gRPC.

### 14.3. HTTP/3 không dùng TCP Upgrade như HTTP/1.1

HTTP/3 chạy trên QUIC. Cơ chế WebSocket trên HTTP/2/HTTP/3 cần được xem theo Extended CONNECT và hỗ trợ cụ thể của client, server và proxy. Không suy rằng một cấu hình HTTP/1.1 Upgrade tự động bao phủ mọi phiên bản HTTP/2/HTTP/3.

## 15. Checklist triển khai WebSocket qua Nginx

Trước khi đưa route WebSocket vào production, xác nhận:

1. Client dùng URL `ws://` hay `wss://`? TLS kết thúc ở đâu?
2. Client và Nginx đang dùng HTTP/1.1 Upgrade hay một cơ chế Extended CONNECT khác?
3. `map` được đặt ở `http` và biến `$connection_upgrade` có đúng không?
4. Location có `proxy_http_version 1.1` không?
5. `Upgrade` và `Connection` được chuyển tiếp rõ ràng không?
6. `proxy_set_header` ở location có làm mất Host/X-Forwarded-* kế thừa không?
7. URI backend nhận được có đúng prefix/path không?
8. Upstream có trả 101 và các header handshake hợp lệ không?
9. Nếu dùng WSS upstream, Nginx có xác minh CA, SAN và SNI không?
10. Origin được kiểm tra ở đâu? Origin allowlist có được xem là một lớp chống CSWSH, không phải authentication không?
11. Authentication, authorization và thu hồi session trong lúc tunnel mở được xử lý ra sao?
12. Heartbeat server-to-client có ngắn hơn idle timeout nhỏ nhất trên toàn đường đi không?
13. Giới hạn kết nối/session, message size, message rate và backpressure nằm ở đâu?
14. Backend restart/drain thì client reconnect và khôi phục subscription thế nào?
15. Log có status 101, upstream, thời lượng, byte count và request ID mà không lộ token/message không?
16. Đã kiểm tra từng node/backend và các trường hợp 400/404/426/502/504 chưa?

## 16. Bài tập thực hành và tự kiểm tra

1. Vẽ handshake HTTP/1.1 WebSocket từ client qua Nginx tới upstream. Đánh dấu thời điểm Upgrade/Connection được chuyển tiếp và thời điểm tunnel hình thành.
2. Giải thích vì sao Nginx không tự chuyển tiếp `Connection` và `Upgrade` như các header thông thường. Điều gì xảy ra nếu thiếu một trong hai?
3. Viết `map` trong `http` để `$connection_upgrade` nhận giá trị `upgrade` khi client có Upgrade và `close` khi không có.
4. Một location khai báo `proxy_set_header Upgrade` và `Connection`, nhưng backend không nhận `Host`. Giải thích quy tắc kế thừa `proxy_set_header` và sửa cấu hình.
5. Backend trả 200 thay vì 101. Hãy nêu các nguyên nhân có thể ở client headers, proxy headers, path và backend handshake.
6. Vì sao `proxy_http_version 1.1` cần được đặt rõ cho cấu hình WebSocket cổ điển?
7. So sánh `proxy_pass http://backend;` và `proxy_pass http://backend/socket/;` khi location là `/ws/`. URI nào backend nhận?
8. Một website dùng `wss://` đến Nginx nhưng Nginx dùng `ws://` tới backend. Những chặng nào được mã hóa và rủi ro nào cần đánh giá?
9. Viết cấu hình WSS upstream có `proxy_ssl_server_name on`, `proxy_ssl_name`, `proxy_ssl_verify on` và CA nội bộ. Vì sao không được tắt verify chỉ để tránh 502?
10. Nginx trả 101 nhưng kết nối đóng sau 60 giây. Giải thích vai trò của `proxy_read_timeout` và thiết kế heartbeat server-to-client.
11. Backend gửi Ping mỗi 25 giây, Nginx read timeout 75 giây, LB idle timeout 60 giây. Kết nối có thể bị đóng ở đâu? Điều chỉnh chính sách ra sao?
12. Vì sao client gửi Ping nhưng backend không gửi Pong hoặc frame ngược lại có thể vẫn khiến Nginx không nhận được dữ liệu từ upstream trong thời gian timeout?
13. Nginx dùng `least_conn` với hai backend. Vì sao nó có thể hữu ích cho WebSocket? Vì sao không cân bằng từng message sau 101?
14. Backend A restart giữa tunnel. Nginx có thể tự chuyển tunnel sang backend B không? Ứng dụng cần cơ chế reconnect/resume nào?
15. Một client gửi Origin không nằm trong allowlist. Nginx trả 403. Vì sao vẫn cần authentication và authorization ở backend?
16. `limit_req` có thể giới hạn điều gì trong WebSocket và điều gì nó không thể giới hạn sau khi tunnel đã mở?
17. Vì sao `client_max_body_size` không phải giới hạn kích thước WebSocket frame?
18. Viết lệnh curl HTTP/1.1 có Upgrade, Connection, Sec-WebSocket-Version và Sec-WebSocket-Key. Nếu curl exit 28 sau khi đã in 101, cần diễn giải thế nào?
19. Một client HTTP/2 muốn WebSocket Extended CONNECT. Vì sao không thể gửi `Connection: Upgrade` như HTTP/1.1? Cần kiểm tra hỗ trợ của những thành phần nào?
20. Hãy lập ma trận test gồm handshake thành công, thiếu Upgrade, sai path, Origin bị từ chối, upstream refused, upstream timeout, backend restart và idle session. Với mỗi test, ghi status, error log, upstream và hành vi reconnect.

Khi thực hành, ghi riêng **protocol client dùng**, **SNI/hostname**, **HTTP Host**, **Upgrade**, **Connection**, **status handshake**, **backend được chọn**, **thời điểm tunnel đóng**, **heartbeat gần nhất** và **close/reconnect reason**. Cách quan sát theo từng giai đoạn giúp phân biệt lỗi handshake với lỗi vòng đời WebSocket, thay vì chỉ thấy “socket bị disconnect” rồi thay đổi timeout một cách cảm tính.
