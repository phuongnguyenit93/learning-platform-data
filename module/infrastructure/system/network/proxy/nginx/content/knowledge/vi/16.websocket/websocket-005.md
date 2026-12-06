# Timeout khi kết nối WebSocket không có dữ liệu

## 1. Vì sao WebSocket kết nối thành công rồi vẫn tự ngắt?

Một ứng dụng chat, dashboard realtime hoặc game có thể mở kết nối WebSocket qua Nginx:

~~~mermaid
flowchart LR
    C["Browser / WebSocket client"] -->|"HTTP Upgrade"| N["Nginx reverse proxy"]
    N -->|"HTTP/1.1 Upgrade"| B["WebSocket backend"]
    B -->|"101 Switching Protocols"| N
    N -->|"101"| C
    C <-->|"WebSocket frames"| N
    N <-->|"WebSocket frames"| B
~~~

Client nhận response `101 Switching Protocols`, giao thức được nâng cấp thành WebSocket và ứng dụng hoạt động bình thường. Sau một khoảng thời gian không có tin nhắn, kết nối lại bị đóng. Người dùng có thể thấy “connection lost”, mã đóng bất thường hoặc phải tự kết nối lại.

Một nguyên nhân thường gặp là Nginx hết **thời gian chờ đọc dữ liệu từ upstream**. Với HTTP proxy, `proxy_read_timeout` mặc định thường là 60 giây và được tính **giữa hai lần đọc liên tiếp từ server được proxy**, không phải tổng tuổi thọ của response. Sau khi WebSocket upgrade, Nginx chuyển tiếp dữ liệu hai chiều; nếu backend không gửi byte nào trong thời gian vượt timeout, Nginx có thể đóng tunnel.

Điều đó có nghĩa:

- WebSocket hoạt động nhiều giờ vẫn có thể giữ kết nối nếu dữ liệu từ backend đến Nginx xuất hiện thường xuyên hơn idle timeout.
- WebSocket vừa handshake thành công vẫn có thể bị ngắt sau khoảng 60 giây nếu backend hoàn toàn im lặng và Nginx giữ timeout mặc định.
- Tăng `proxy_read_timeout` cho phép khoảng im lặng dài hơn, nhưng không tự tạo heartbeat, không phát hiện client chết và không giới hạn tổng thời gian sống của phiên.
- Ping/Pong, application heartbeat, TCP keepalive và reconnect là những cơ chế khác nhau; cần chọn đúng cơ chế cho yêu cầu ứng dụng.

Bài thuộc chương **WebSocket** của mô-đun **NETWORK_PROXY_NGINX**: thực hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải, TLS/HTTPS; đồng thời liên hệ cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả HTTP Upgrade handshake và thời điểm kết nối chuyển sang WebSocket tunnel.
2. Giải thích vì sao WebSocket không gửi dữ liệu có thể bị đóng bởi `proxy_read_timeout`.
3. Phân biệt `proxy_read_timeout`, `proxy_send_timeout`, `send_timeout`, `keepalive_timeout` và timeout của các tầng trung gian.
4. Hiểu chiều dữ liệu của Ping/Pong và vì sao heartbeat từ backend giúp giữ luồng upstream hoạt động.
5. Phân biệt WebSocket control Ping/Pong với application-level heartbeat và TCP keepalive.
6. Cấu hình Nginx chuyển tiếp `Upgrade`/`Connection` đúng cách, đặt timeout theo idle policy và bảo vệ kết nối dài.
7. Thiết kế phát hiện peer mất kết nối, reconnect, xác thực lại và phục hồi session.
8. Thực hành kiểm thử WebSocket có heartbeat và không heartbeat bằng Nginx cùng Node.js.

## 2. WebSocket handshake và tunnel sau khi upgrade

WebSocket thường bắt đầu bằng một HTTP/1.1 request có các header nâng cấp giao thức:

~~~http
GET /ws HTTP/1.1
Host: realtime.example.com
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app.example.com
~~~

Server chấp nhận upgrade bằng response:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
~~~

Sau response 101, hai phía trao đổi **WebSocket frames** trên cùng kết nối. Không còn mô hình một HTTP request rồi một HTTP response độc lập cho từng message. Kết nối có thể tồn tại lâu và truyền dữ liệu theo cả hai hướng.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant B as WebSocket backend
    C->>N: GET /ws + Upgrade: websocket
    N->>B: GET /ws + Upgrade headers
    B-->>N: 101 Switching Protocols
    N-->>C: 101 Switching Protocols
    loop Kết nối được giữ mở
        C->>N: WebSocket data / Ping
        N->>B: Frame từ client
        B-->>N: Data / Pong / Ping
        N-->>C: Frame từ backend
    end
~~~

Nginx phải chuyển tiếp các header hop-by-hop cần cho upgrade. Các header `Upgrade` và `Connection` không tự được chuyển tiếp như header thông thường; cấu hình proxy cần đặt rõ chúng.

**Điểm chuyển trạng thái quan trọng:** trước 101, Nginx đang proxy HTTP handshake và chờ response headers từ backend. Sau 101, kết nối trở thành tunnel hai chiều. Một lỗi trước 101 có thể biểu hiện thành HTTP 4xx/5xx; một idle timeout sau 101 thường biểu hiện bằng kết nối WebSocket bị đóng, không phải một HTTP response 504 mới.

## 3. Timeout nào theo dõi khoảng im lặng của WebSocket?

WebSocket đi qua Nginx có dữ liệu theo hai chiều:

- Client → Nginx → upstream.
- Upstream → Nginx → client.

Các timeout có hướng khác nhau:

| Directive | Chiều/giai đoạn | Ý nghĩa chính trong proxy | Có phải tuổi thọ tổng WebSocket? |
| --- | --- | --- | --- |
| `proxy_connect_timeout` | Nginx → upstream, lúc thiết lập kết nối | Giới hạn thời gian kết nối tới backend trước handshake. | Không. |
| `proxy_read_timeout` | Upstream → Nginx | Khoảng chờ giữa hai lần đọc liên tiếp từ upstream. Sau upgrade, đây là timeout idle thường gây ngắt WebSocket im lặng. | Không. |
| `proxy_send_timeout` | Nginx → upstream | Khoảng chờ giữa hai lần ghi liên tiếp khi gửi request/frame tới upstream. | Không. |
| `send_timeout` | Nginx → client | Khoảng chờ giữa hai lần ghi liên tiếp khi gửi dữ liệu tới client. | Không. |
| `keepalive_timeout` | Client ↔ Nginx, khi chờ request HTTP tiếp theo | Thời gian giữ kết nối HTTP keep-alive nhàn rỗi giữa các request. | Không áp dụng như WebSocket tunnel idle timer. |
| Timeout ở CDN/LB/firewall | Tùy từng hop | Có thể giới hạn idle connection hoặc hard connection lifetime. | Tùy chính sách của hop đó. |

### 3.1. proxy_read_timeout là timeout quan trọng với backend im lặng

Cấu hình:

~~~nginx
location /ws/ {
    proxy_pass http://websocket_backend;
    proxy_read_timeout 60s;
}
~~~

Nếu sau handshake backend không gửi dữ liệu về Nginx trong khoảng 60 giây, Nginx có thể đóng kết nối. Đây là **khoảng thời gian giữa các lần đọc**, không phải giới hạn toàn bộ phiên.

Ví dụ với timeout 60 giây:

~~~text
Kết nối WebSocket được upgrade thành công
  |
  +-- Backend gửi message ở giây 10
  +-- Backend gửi Ping ở giây 30
  +-- Backend gửi message ở giây 55
  +-- Backend gửi Ping ở giây 80
  +-- ...
  |
Mỗi khoảng đọc upstream < 60 giây
Kết nối có thể sống lâu hơn 60 giây
~~~

Ngược lại:

~~~text
Kết nối WebSocket được upgrade thành công
  |
  +-- Backend gửi response 101
  +-- Backend không gửi frame nào trong 60 giây
  |
Nginx hết proxy_read_timeout
Tunnel có thể bị đóng
~~~

Không nhất thiết người dùng thấy chính xác 60.000 giây: timer, scheduler, thời điểm nhận byte, buffering của các hop và phiên bản có thể làm thời điểm quan sát chênh lệch.

### 3.2. proxy_send_timeout theo chiều Nginx ghi tới backend

Nếu client gửi message liên tục, nhưng backend ngừng đọc và Nginx không thể ghi dữ liệu tiếp theo tới upstream trong khoảng `proxy_send_timeout`, thao tác ghi có thể timeout.

Đây không phải idle timeout chung cho mọi kết nối không có message. Nếu không có dữ liệu cần ghi, không có thao tác ghi đang chờ để một khoảng im lặng đơn thuần kích hoạt timeout này. Hãy xem nó như giới hạn cho **việc ghi dữ liệu có tiến triển hay không**.

### 3.3. send_timeout theo chiều Nginx gửi tới client

Nếu backend gửi nhiều dữ liệu nhưng client không đọc, Nginx có thể gặp backpressure khi ghi xuống client. `send_timeout` giới hạn khoảng chờ giữa các lần ghi liên tiếp tới client.

Với WebSocket, đây là hướng upstream → Nginx → client. Nó không thay thế `proxy_read_timeout`, vì một timeout theo hướng đọc upstream và một timeout theo hướng ghi downstream có nguyên nhân khác nhau.

### 3.4. keepalive_timeout không giữ WebSocket sống

`keepalive_timeout` của HTTP core liên quan kết nối client nhàn rỗi **giữa các request HTTP**. Sau khi WebSocket đã upgrade, kết nối được dùng làm tunnel. Không nên tăng `keepalive_timeout` để sửa một WebSocket bị đóng bởi `proxy_read_timeout`.

## 4. Ping/Pong: dữ liệu điều khiển ở tầng WebSocket

Giao thức WebSocket định nghĩa control frames, trong đó có:

- **Ping**: một endpoint gửi để kiểm tra peer hoặc giữ kết nối có hoạt động.
- **Pong**: peer phản hồi Ping; payload thường được phản hồi tương ứng.
- **Close**: hai phía thực hiện đóng kết nối theo giao thức.

~~~mermaid
sequenceDiagram
    participant B as Backend
    participant N as Nginx
    participant C as Browser
    B->>N: WebSocket Ping frame
    N->>C: WebSocket Ping frame
    C-->>N: WebSocket Pong frame
    N-->>B: WebSocket Pong frame
    Note over B,N: Backend đã gửi dữ liệu qua upstream
    Note over N,C: Tunnel tiếp tục hoạt động
~~~

Trong trình duyệt, WebSocket API thường tự xử lý Pong khi nhận Ping; JavaScript không có phương thức chuẩn `ws.ping()` trên đối tượng `WebSocket` của browser để tự tạo control Ping. Ứng dụng web thường dùng **application-level heartbeat** nếu muốn gửi một message heartbeat từ JavaScript.

### 4.1. Vì sao backend nên chủ động gửi Ping?

`proxy_read_timeout` chờ dữ liệu **từ upstream**. Khi backend gửi Ping frame, frame đó đi từ backend qua Nginx tới client và tạo hoạt động đọc upstream. Client trả Pong, đi ngược lại backend.

Mô hình phổ biến:

1. Backend chủ động gửi WebSocket Ping theo chu kỳ.
2. Client tự động trả Pong theo giao thức (đối với browser WebSocket).
3. Backend theo dõi Pong để phát hiện client mất kết nối.
4. Nginx nhận frame từ upstream đều đặn, tránh khoảng im lặng dài hơn `proxy_read_timeout`.

Một heartbeat mỗi 20–30 giây thường là điểm bắt đầu khi idle timeout ngắn nhất của đường đi là 60 giây; hãy đo và đặt khoảng cách có dư địa. Đây là giá trị minh họa, không phải tiêu chuẩn bắt buộc.

### 4.2. Client Ping không thay thế được backend heartbeat trong mọi tình huống

Giả sử client gửi một Ping frame nhưng backend không phản hồi Pong. Nginx có hoạt động ghi client → upstream, nhưng không có dữ liệu mới đọc từ upstream. `proxy_read_timeout` vẫn có thể hết hạn.

Nếu backend nhận Ping và trả Pong, Pong là dữ liệu từ upstream và có thể giữ luồng đọc hoạt động. Nhưng với browser, ứng dụng JavaScript thường không chủ động tạo control Ping; và một client tùy chỉnh có thể có hành vi khác.

**Đừng chỉ kiểm tra “client có gửi gì đó không?”** Hãy kiểm tra dữ liệu có thực sự đi theo chiều **upstream → Nginx** trong khoảng timeout hay không.

### 4.3. Application heartbeat khác control Ping/Pong

Một số ứng dụng gửi message JSON:

~~~json
{"type":"heartbeat","timestamp":1730000000}
~~~

Backend phản hồi:

~~~json
{"type":"heartbeat-ack","timestamp":1730000000}
~~~

Đây là message ứng dụng, không phải WebSocket control frame. Nó có thể giúp:

- Kiểm tra session hoặc trạng thái người dùng.
- Đo latency ứng dụng.
- Đồng bộ thời gian hoặc trạng thái kết nối.
- Phát hiện backend không xử lý message dù TCP vẫn còn mở.

Nếu backend phản hồi ACK, dữ liệu upstream đi qua Nginx và reset khoảng chờ đọc. Nếu client gửi heartbeat nhưng server **không phản hồi**, message chỉ chứng minh chiều client → backend có hoạt động; nó không đảm bảo `proxy_read_timeout` được reset.

### 4.4. Nginx không tự tạo WebSocket Ping

Nginx reverse proxy chuyển tiếp frame giữa client và upstream. Không nên giả định Nginx tự gửi Ping/Pong định kỳ thay cho ứng dụng. Cần triển khai heartbeat ở WebSocket server/client hoặc một tầng ứng dụng có hiểu giao thức.

## 5. TCP keepalive không giống WebSocket heartbeat

TCP keepalive là cơ chế của hệ điều hành nhằm thăm dò một TCP peer khi connection idle theo cấu hình socket/kernel. Nó không phải WebSocket Ping frame và không mang ý nghĩa nghiệp vụ.

| Cơ chế | Tầng | Mục đích | Có thể thay `proxy_read_timeout`? |
| --- | --- | --- | --- |
| WebSocket Ping/Pong | WebSocket | Kiểm tra peer, giữ hoạt động ở tầng giao thức. | Không thay directive; Ping từ upstream tạo traffic mà Nginx có thể đọc. |
| Application heartbeat | Ứng dụng | Xác nhận session/logic ứng dụng còn hoạt động. | Không thay directive; ACK từ upstream có thể tạo dữ liệu đọc. |
| TCP keepalive | TCP/kernel | Phát hiện một số peer/network chết trong trạng thái idle. | Không. TCP probe thường không được xem là dữ liệu WebSocket mà proxy đọc để reset timer. |
| `proxy_read_timeout` | Nginx HTTP proxy | Đóng kết nối nếu không có dữ liệu upstream trong khoảng cấu hình. | Đây chính là timeout cần cấu hình theo idle policy. |

Nginx có tùy chọn TCP keepalive riêng, ví dụ `proxy_socket_keepalive` cho socket kết nối upstream trên các phiên bản hỗ trợ, hoặc `so_keepalive` ở listener. Chúng cấu hình hành vi TCP socket; không tự sinh WebSocket Ping frame và không thay thế heartbeat ở tầng ứng dụng.

## 6. Cấu hình Nginx để proxy WebSocket

Một cấu hình cơ bản:

~~~nginx
# Đặt trong context http.
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream websocket_backend {
    server 127.0.0.1:19081;
}

server {
    listen 80;
    server_name realtime.example.com;

    location /ws/ {
        proxy_pass http://websocket_backend;

        # WebSocket Upgrade qua HTTP/1.1.
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;

        # Host và thông tin client cho ứng dụng.
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # Idle/read-write gap timeout cho tunnel.
        proxy_read_timeout 75s;
        proxy_send_timeout 75s;
    }
}
~~~

### 6.1. Vì sao cần map cho Connection?

`Upgrade` và `Connection` là các header hop-by-hop. Nginx không tự chuyển tiếp chúng theo cách ứng dụng WebSocket cần, nên phải đặt rõ:

~~~nginx
proxy_set_header Upgrade $http_upgrade;
proxy_set_header Connection $connection_upgrade;
~~~

`map` cho phép:

- Khi client có `Upgrade` header, upstream nhận `Connection: upgrade`.
- Khi request không có Upgrade, giá trị Connection có thể là `close` theo mẫu phổ biến.

Nếu một location chỉ phục vụ WebSocket và luôn yêu cầu upgrade, cấu hình cố định `Connection "upgrade"` có thể hoạt động, nhưng map linh hoạt hơn khi server/location còn xử lý request HTTP khác.

### 6.2. Vì sao khai báo proxy_http_version 1.1?

Cấu hình tường minh:

~~~nginx
proxy_http_version 1.1;
~~~

đảm bảo request Nginx gửi tới upstream dùng HTTP/1.1 để thực hiện cơ chế Upgrade truyền thống. Một số phiên bản Nginx cũ có mặc định upstream HTTP/1.0; mặc định và khả năng giao thức thay đổi theo phiên bản. Viết rõ directive giúp cấu hình tương thích và dễ kiểm tra hơn.

Bài lab dùng HTTP/1.1 Upgrade. Các cơ chế WebSocket qua HTTP/2 như extended CONNECT có điều kiện hỗ trợ riêng; không suy ra cấu hình Upgrade này tự động bao phủ mọi phương thức WebSocket qua HTTP/2.

### 6.3. proxy_pass và URI

Trong ví dụ:

~~~nginx
location /ws/ {
    proxy_pass http://websocket_backend;
}
~~~

`proxy_pass` không có phần URI, nên Nginx chuyển URI request theo quy tắc proxy tương ứng; backend cần phục vụ đường dẫn `/ws/...`.

Nếu backend chỉ lắng nghe `/socket`, cần thiết kế ánh xạ URI đúng. Dấu slash ở `proxy_pass` có thể làm thay đổi cách thay prefix location; kiểm tra request path thực tế ở backend trước khi chẩn đoán nhầm thành lỗi timeout.

### 6.4. Timeout phải lớn hơn khoảng heartbeat, nhưng vẫn có giới hạn

Ví dụ:

~~~nginx
proxy_read_timeout 75s;
proxy_send_timeout 75s;
~~~

Backend có thể gửi Ping mỗi 20 giây. Khoảng heartbeat phải nhỏ hơn **idle timeout ngắn nhất** trong đường đi, bao gồm CDN, load balancer, ingress, firewall và Nginx. Đặt Nginx 1 giờ nhưng một LB phía trước đóng connection sau 60 giây vẫn không giữ được kết nối 1 giờ.

Đặt timeout quá lớn cũng không thay thế heartbeat. Một backend chết nhưng TCP socket chưa được phát hiện có thể giữ connection và tài nguyên lâu hơn; cần ping/pong, timeout phát hiện peer chết và reconnect policy.

## 7. Chọn heartbeat interval và timeout

Giả sử đường đi có:

| Thành phần | Idle timeout ví dụ |
| --- | ---: |
| CDN | 90 giây |
| Load balancer | 75 giây |
| Nginx `proxy_read_timeout` | 75 giây |
| Firewall/NAT | 120 giây |
| Client policy | 100 giây |

Idle timeout ngắn nhất là **75 giây**. Backend gửi Ping mỗi 20 giây tạo dư địa tương đối lớn, miễn là frame thực sự đi qua mọi hop.

Một cách tính khởi đầu:

~~~text
Heartbeat interval < smallest idle timeout
~~~

Ví dụ:

~~~text
Idle timeout ngắn nhất: 75s
Heartbeat server → client: 20s
Dư địa: khoảng 55s
~~~

Không có công thức phần trăm bắt buộc. Hãy tính tới jitter, event loop pause, GC, CPU pressure, network congestion và việc timer có thể bị trễ. Nếu chu kỳ heartbeat là 70 giây và timeout là 75 giây, một khoảng trễ nhỏ cũng có thể gây disconnect.

### 7.1. Heartbeat có chi phí

Một hệ thống có 100.000 WebSocket connections và Ping mỗi 20 giây tạo khoảng 5.000 Ping mỗi giây, chưa tính Pong và framing. Đây là lưu lượng và công việc xử lý đáng kể.

Cần cân bằng:

- Heartbeat đủ thường xuyên để vượt idle timeout.
- Không quá thường xuyên gây tải CPU/network không cần thiết.
- Có jitter để tránh tất cả connection gửi Ping cùng một thời điểm.
- Dùng heartbeat để phát hiện dead peer, không chỉ để reset timer.
- Theo dõi số connection, ping timeout, RTT và reconnect rate.

Với nhiều client, nên phân tán thời điểm heartbeat theo connection thay vì dùng một nhịp đồng bộ tuyệt đối.

### 7.2. Heartbeat không nên là một message nghiệp vụ

Không dùng một event chat giả hoặc giao dịch giả làm heartbeat nếu có thể dùng Ping/Pong. Control frame không làm nhiễu event stream và có semantics chuẩn. Nếu cần kiểm tra logic ứng dụng, dùng application heartbeat riêng nhưng định nghĩa rõ ACK, timeout và quyền truy cập.

## 8. Kết nối im lặng, peer chết và cách phát hiện

Có nhiều trạng thái trông giống nhau từ phía Nginx:

1. **Backend khỏe nhưng không có event:** ứng dụng realtime không có dữ liệu mới.
2. **Client ngủ hoặc mất mạng:** backend vẫn nghĩ socket còn mở.
3. **Backend process bị treo:** TCP vẫn mở nhưng không gửi frame.
4. **NAT/firewall loại bỏ state:** một chiều hoặc cả hai chiều không truyền được.
5. **Mạng bị partition:** client và server không thể trao đổi nhưng chưa nhận FIN/RST.
6. **Backend đã chết:** kernel có thể chưa thông báo ngay cho peer ở phía kia.

`proxy_read_timeout` chỉ biết **không có dữ liệu upstream trong khoảng thời gian**; nó không biết nguyên nhân nghiệp vụ nào xảy ra.

Một WebSocket server có thể duy trì trạng thái:

~~~text
connection opened
    |
    +-- send Ping
    |
    +-- receive Pong before deadline?
          |
          +-- yes: mark peer alive; schedule next Ping
          |
          +-- no: terminate connection; release session/resources
~~~

Khi client biến mất mà không gửi Close frame, backend có thể chỉ phát hiện sau Ping/Pong timeout hoặc lỗi socket. Nếu server chỉ chờ message ứng dụng và không heartbeat, connection zombie có thể tồn tại lâu hơn mong muốn.

### 8.1. Không phải mọi kết nối không có message đều là kết nối chết

Một dashboard ít cập nhật có thể không có event trong vài phút nhưng vẫn cần giữ subscription. Nếu chính sách timeout thấp, hãy gửi heartbeat phù hợp. Nếu ứng dụng không cần giữ kết nối khi không có dữ liệu, có thể chủ động đóng và để client reconnect khi cần.

**Idle không đồng nghĩa unhealthy.** Heartbeat cho biết peer còn đáp ứng; business health cần kiểm tra riêng.

## 9. Kết nối lại và failover: tunnel đang mở không tự chuyển backend

Nginx chọn upstream khi bắt đầu WebSocket handshake. Sau khi `101 Switching Protocols` thành công, connection được tunnel tới peer đã chọn.

~~~mermaid
flowchart TD
    A["Client bắt đầu WebSocket"] --> B["Nginx chọn upstream A"]
    B --> C["Handshake 101 thành công"]
    C --> D["Tunnel hai chiều tới A"]
    D --> E{"A lỗi / tunnel timeout?"}
    E -->|"Không"| D
    E -->|"Có"| F["Connection đóng"]
    F --> G["Client reconnect"]
    G --> H["Nginx chọn upstream theo cấu hình mới"]
~~~

Nginx không thể chuyển một tunnel đang mở từ backend A sang backend B mà giữ nguyên trạng thái WebSocket, sequence message và session. Nếu A chết hoặc tunnel bị timeout:

- Client cần phát hiện `close`/`error` và reconnect.
- Request handshake mới có thể được Nginx gửi tới một upstream khác.
- Backend mới có thể không biết session, subscription hay message state cũ.
- Ứng dụng cần xác thực lại và phục hồi trạng thái phù hợp.

### 9.1. Reconnect cần backoff và jitter

Không để hàng nghìn client reconnect đồng loạt khi backend hoặc Nginx phục hồi. Một chiến lược phổ biến:

- Thử lại sau khoảng 1 giây.
- Tăng dần delay theo exponential backoff.
- Đặt giới hạn tối đa, ví dụ 30 giây.
- Thêm random jitter để phân tán tải.
- Reset backoff sau khi connection sống ổn định đủ lâu.

Các giá trị là ví dụ; ứng dụng phải cân đối với trải nghiệm người dùng và khả năng phục hồi backend.

### 9.2. Session và message replay

Nếu client cần tiếp tục từ trạng thái cũ:

- Dùng user/session token đã xác minh.
- Dùng sequence number hoặc event ID.
- Lưu subscription/state ở nơi backend mới có thể truy cập.
- Client gửi cursor/last-seen ID khi reconnect.
- Server trả snapshot hoặc replay phần dữ liệu còn thiếu.
- Xử lý message gửi trước lúc disconnect có kết quả chưa rõ ràng bằng idempotency/deduplication.

WebSocket chỉ cung cấp kênh truyền hai chiều; nó không tự đảm bảo message được xử lý đúng một lần qua reconnect.

## 10. TLS: WebSocket và WSS qua Nginx

WebSocket có thể dùng:

- `ws://`: WebSocket qua HTTP không mã hóa.
- `wss://`: WebSocket qua TLS.

Một Nginx public có thể kết thúc TLS rồi proxy HTTP nội bộ:

~~~nginx
server {
    listen 443 ssl;
    server_name realtime.example.com;

    ssl_certificate /etc/nginx/tls/realtime.fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/realtime.key;

    location /ws/ {
        proxy_pass http://websocket_backend;

        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;

        proxy_read_timeout 75s;
        proxy_send_timeout 75s;
    }
}
~~~

Đây là TLS client → Nginx; chặng Nginx → backend vẫn là HTTP. Nếu mạng nội bộ cần TLS end-to-end hoặc trust boundary yêu cầu, dùng HTTPS upstream:

~~~nginx
location /ws/ {
    proxy_pass https://websocket_backend_tls;

    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_set_header Host $host;

    proxy_ssl_server_name on;
    proxy_ssl_name websocket.internal.example;
    proxy_ssl_verify on;
    proxy_ssl_trusted_certificate /etc/nginx/tls/internal-ca.pem;

    proxy_read_timeout 75s;
    proxy_send_timeout 75s;
}
~~~

Tên TLS, CA và certificate phải đúng với backend. TLS frontend hợp lệ không chứng minh TLS upstream đã được xác minh. Nếu upstream group có nhiều server, tất cả peer được chọn phải có certificate phù hợp với tên verify hoặc cần thiết kế trust/name riêng.

WebSocket Ping/Pong được truyền bên trong kết nối TLS khi dùng WSS; TLS không thay đổi ý nghĩa idle timeout của tunnel.

## 11. Bảo mật WebSocket và các header liên quan

### 11.1. Kiểm tra Origin

Browser gửi `Origin` trong handshake. Server nên kiểm tra origin theo allowlist phù hợp để giảm nguy cơ Cross-Site WebSocket Hijacking, đặc biệt khi xác thực dựa trên cookie tự động gửi.

Ví dụ logic ở ứng dụng:

~~~javascript
const allowedOrigins = new Set([
  "https://app.example.com",
  "https://admin.example.com"
]);

function isAllowedOrigin(origin) {
  return allowedOrigins.has(origin);
}
~~~

Không coi `Origin` là authentication; client không phải browser có thể tự tạo header này. Server vẫn phải xác thực token/session và authorization cho từng hành động.

### 11.2. Host và forwarded headers

~~~nginx
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
~~~

Các header này giúp backend biết hostname/scheme/IP theo mô hình proxy, nhưng phải xác định trust boundary. Nếu Nginx đứng sau CDN/LB, `$remote_addr` có thể là IP proxy trước đó; chỉ tin forwarded headers từ proxy được cho phép. Không dùng header do client tùy ý gửi để cấp quyền.

### 11.3. Token trong query string có thể lọt vào log

Một số client đặt access token trong query:

~~~text
wss://realtime.example.com/ws?token=secret
~~~

Điều này có thể làm token xuất hiện trong access log, tracing, analytics hoặc lịch sử chẩn đoán. Ưu tiên cơ chế xác thực phù hợp với nền tảng (cookie bảo mật, header khi client hỗ trợ, ticket ngắn hạn dùng một lần); nếu buộc dùng query token, phải giới hạn thời hạn và loại bỏ/redact query khỏi log.

### 11.4. Rate limit và connection limit

WebSocket có thể tạo ít request HTTP nhưng giữ rất nhiều connection lâu dài. `limit_req` giới hạn tốc độ request handshake, còn các message không phải request HTTP độc lập nên `limit_req` không giới hạn message rate bên trong tunnel.

Muốn giới hạn message/user/tenant, backend WebSocket phải thực thi quota, message size, authorization và rate policy ở tầng ứng dụng. `limit_conn` có thể giúp giới hạn số connection đồng thời theo key phù hợp, nhưng cần thiết kế key tránh gom nhiều người dùng hợp lệ sau NAT thành một nhóm quá chặt.

Cần giám sát:

- Tổng số WebSocket đang mở.
- Connection theo user/tenant/IP đã chuẩn hóa.
- Handshake failures và HTTP status.
- Ping/Pong timeout và close reason.
- Reconnect rate, session restore failures.
- Message rate, message size và queue/backpressure.

## 12. Logging và chẩn đoán idle timeout

Nginx thường ghi access log khi request kết thúc. Với WebSocket, access log có thể chỉ xuất hiện sau khi tunnel đóng; trong thời gian connection còn mở, log request chưa hoàn tất có thể chưa được ghi.

Một log format hữu ích:

~~~nginx
log_format websocket_trace
    'time=$time_iso8601 '
    'remote=$remote_addr host=$host request="$request" '
    'status=$status request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_header_time="$upstream_header_time" '
    'upstream_response_time="$upstream_response_time"';

server {
    listen 8080;
    server_name realtime.lab.test;

    access_log /var/log/nginx/websocket-access.log websocket_trace;
    error_log /var/log/nginx/websocket-error.log info;

    location /ws/ {
        proxy_pass http://websocket_backend;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_read_timeout 75s;
    }
}
~~~

Đây là ví dụ minh họa; nếu server xử lý cả request HTTP thường, dùng `map` như phần 6 thay vì đặt `Connection "upgrade"` cho mọi request.

### 12.1. Các biến log nói lên điều gì?

| Biến | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| `$status` | Status handshake/response ở phía client, thường `101` nếu upgrade thành công. | Không phản ánh mã đóng WebSocket ở tầng ứng dụng. |
| `$request_time` | Thời gian request tồn tại cho tới khi ghi log. | Không cho biết từng message hoặc heartbeat đến lúc nào. |
| `$upstream_addr` | Backend được chọn. | Không biểu thị toàn bộ trạng thái session ở backend. |
| `$upstream_status` | Status từ upstream, thường `101` khi upgrade thành công. | Không phải WebSocket close code. |
| `$upstream_connect_time` | Thời gian thiết lập kết nối upstream. | Không đo thời gian tunnel hoạt động. |
| `$upstream_header_time` | Thời gian tới response headers upstream. | Với WebSocket thường liên quan handshake `101`, không phải từng frame. |
| `$upstream_response_time` | Thời gian upstream response/tunnel theo cách đo module. | Không phải latency của từng message. |

Sau khi upgrade thành công, `status=101` trong access log rồi connection bị đóng không có nghĩa HTTP handshake thất bại. Cần xem error log, backend heartbeat logs, client close/error events và timeout cấu hình.

### 12.2. Mã đóng WebSocket khác HTTP status

Một số close code chuẩn:

- `1000`: đóng bình thường.
- `1001`: endpoint rời đi, ví dụ server shutdown hoặc client điều hướng.
- `1006`: trạng thái bất thường do connection đóng mà không nhận Close frame; đây là mã dành riêng cho quan sát cục bộ, không được gửi như Close frame.
- `1008`: vi phạm policy.
- `1011`: lỗi server.

Nếu Nginx đóng TCP tunnel do timeout, client có thể báo `1006` vì không nhận được WebSocket Close frame hợp lệ. Đây không phải HTTP 1006 và không nên tìm `status=1006` trong Nginx access log.

## 13. Lab: so sánh WebSocket có heartbeat và không có heartbeat

Lab sử dụng:

- Nginx loopback tại `127.0.0.1:18080`.
- WebSocket backend Node.js tại `127.0.0.1:19081`.
- `proxy_read_timeout 60s`.
- Backend gửi Ping mỗi 20 giây ở chế độ heartbeat.
- Chế độ `?heartbeat=off` để backend không gửi frame định kỳ.

Mục tiêu là chứng minh một kết nối không có dữ liệu từ upstream bị đóng bởi idle timeout, trong khi một kết nối có Ping định kỳ vẫn sống lâu hơn timeout.

**Điều kiện:** máy Linux lab có Nginx, Node.js và npm; cổng 18080/19081 chưa bị chiếm; có quyền tạo file lab và reload Nginx. Các lệnh dưới đây là hướng dẫn thực hành cho người học, không tạo thêm file trong thư mục học liệu ngoài hai tệp bài học được giao. Chỉ bind loopback, không phơi endpoint thử nghiệm ra Internet.

### 13.1. Cài dependency và tạo Node.js WebSocket server

Tạo thư mục lab và cài package:

~~~bash
mkdir -p websocket-timeout-lab
cd websocket-timeout-lab
npm init -y
npm install ws wscat
~~~

Tạo file `server.js`:

~~~javascript
const http = require("node:http");
const { WebSocketServer, WebSocket } = require("ws");

const server = http.createServer((req, res) => {
  if (req.url === "/health") {
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.end("backend-ok\n");
    return;
  }

  res.writeHead(404);
  res.end("not found\n");
});

const wss = new WebSocketServer({
  server,
  path: "/ws"
});

function markAlive() {
  this.isAlive = true;
}

wss.on("connection", (socket, req) => {
  const url = new URL(req.url, "http://127.0.0.1");
  const heartbeatOff = url.searchParams.get("heartbeat") === "off";

  socket.isAlive = true;
  socket.on("pong", markAlive);

  socket.on("message", (data) => {
    if (socket.readyState === WebSocket.OPEN) {
      socket.send("echo: " + data.toString());
    }
  });

  console.log(
    "WebSocket connected; heartbeat=",
    heartbeatOff ? "off" : "on"
  );

  if (!heartbeatOff) {
    const timer = setInterval(() => {
      if (socket.readyState !== WebSocket.OPEN) {
        clearInterval(timer);
        return;
      }

      if (socket.isAlive === false) {
        console.log("Pong not received; terminating peer");
        clearInterval(timer);
        socket.terminate();
        return;
      }

      socket.isAlive = false;
      socket.ping();
    }, 20000);

    socket.on("close", () => clearInterval(timer));
    socket.on("error", () => clearInterval(timer));
  }

  socket.on("close", (code, reason) => {
    console.log("WebSocket closed:", code, reason.toString());
  });
});

server.listen(19081, "127.0.0.1", () => {
  console.log("WebSocket backend on 127.0.0.1:19081");
});
~~~

Backend dùng package `ws` để phát Ping control frame. Browser WebSocket client và `wscat` tự động phản hồi Pong theo hành vi WebSocket client thông thường. Chế độ `heartbeat=off` bỏ qua timer Ping để mô phỏng một backend im lặng.

Chạy backend:

~~~bash
node server.js
~~~

### 13.2. Cấu hình Nginx

Tạo file được include bên trong context `http`. Nếu file nằm trong `conf.d/*.conf` đã được include từ `http`, không lồng thêm `http { ... }`.

~~~nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream websocket_lab_backend {
    server 127.0.0.1:19081;
}

log_format websocket_lab
    'time=$time_iso8601 host=$host request="$request" '
    'status=$status request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status"';

server {
    listen 127.0.0.1:18080;
    server_name websocket.lab.test;

    access_log /var/log/nginx/websocket-lab-access.log websocket_lab;
    error_log  /var/log/nginx/websocket-lab-error.log info;

    location = /health-nginx {
        default_type text/plain;
        return 200 "nginx-ok\n";
    }

    location /ws {
        proxy_pass http://websocket_lab_backend;

        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;

        proxy_read_timeout 60s;
        proxy_send_timeout 60s;
    }
}
~~~

`proxy_read_timeout 60s` cố ý đặt thấp để quan sát nhanh. Backend heartbeat mỗi 20 giây, tạo dư địa cho tunnel. Các timeout chỉ là giá trị lab, không phải khuyến nghị cho mọi production service.

### 13.3. Kiểm tra cấu hình và listener

~~~bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -ltnp
~~~

Chỉ reload nếu `nginx -t` thành công. Nếu Nginx chưa chạy, dùng quy trình start của môi trường. Trong container không dùng systemd, dùng cơ chế quản lý Nginx tương ứng.

Kiểm tra Nginx listener `127.0.0.1:18080`, Node listener `127.0.0.1:19081`. Nếu cổng đang được sử dụng, chọn cổng khác và cập nhật nhất quán mọi cấu hình/lệnh lab.

### 13.4. Kiểm tra HTTP trước khi upgrade

~~~bash
curl -i http://127.0.0.1:18080/health-nginx
curl -i http://127.0.0.1:19081/health
~~~

Hai endpoint health xác nhận Nginx và Node đang chạy. Chúng không chứng minh WebSocket Upgrade đã đúng; phải thử handshake bằng WebSocket client.

### 13.5. Thử kết nối không heartbeat

Mở terminal thứ hai trong thư mục lab:

~~~bash
npx wscat -c "ws://127.0.0.1:18080/ws?heartbeat=off"
~~~

Kỳ vọng kết nối được thiết lập. `wscat` thường hiển thị trạng thái Connected. Không gửi message và không có frame nào từ backend sau handshake.

Sau khoảng 60 giây idle, Nginx có thể đóng tunnel vì `proxy_read_timeout` hết hạn. Client có thể báo disconnected/abnormal closure; nếu không có WebSocket Close frame, nhiều client hiển thị code `1006`.

**Điểm cần quan sát:** HTTP handshake đã thành công (101), nhưng tunnel kết thúc sau đó. Đây là lỗi idle ở giai đoạn WebSocket, không phải Nginx không hỗ trợ Upgrade.

### 13.6. Thử kết nối có heartbeat

Kết nối lại:

~~~bash
npx wscat -c "ws://127.0.0.1:18080/ws"
~~~

Backend gửi Ping mỗi 20 giây. Client `wscat` phản hồi Pong tự động. Để kết nối mở hơn 60 giây (ví dụ 2 phút) mà không gõ message.

Kỳ vọng connection vẫn sống vì backend định kỳ gửi Ping frame, Nginx đọc được dữ liệu từ upstream trước khi khoảng 60 giây hết hạn.

Thử gửi message trong terminal:

~~~text
hello
~~~

Backend echo lại:

~~~text
< echo: hello
~~~

Message echo là dữ liệu ứng dụng; Ping/Pong vẫn là control frame riêng. Hai loại dữ liệu đều có thể giúp connection hoạt động nhưng phục vụ mục tiêu khác nhau.

### 13.7. Thử heartbeat nhưng client không trả Pong

Để kiểm tra phát hiện dead peer ở backend, cần một client test không tự động Pong hoặc chủ động ngăn xử lý control frame. `wscat` thông thường tự phản hồi Pong, nên không phải công cụ phù hợp cho phép thử này.

Khi server gửi Ping nhưng không nhận Pong trước chu kỳ tiếp theo, ví dụ server Node trong lab đánh dấu `isAlive=false` rồi terminate socket. Đây là **server phát hiện peer không đáp ứng**, khác việc Nginx đóng tunnel vì `proxy_read_timeout`.

### 13.8. Đối chiếu log

~~~bash
sudo tail -n 80 /var/log/nginx/websocket-lab-access.log
sudo tail -n 80 /var/log/nginx/websocket-lab-error.log
~~~

Sau khi tunnel đóng, access log có thể ghi:

- `status=101`: handshake Upgrade thành công.
- `request_time` gần 60 giây trong trường hợp backend không heartbeat.
- `upstream_addr` là backend đã nhận connection.

Với heartbeat, `request_time` có thể dài hơn nhiều và chỉ được ghi khi connection đóng. Error log có thể cho biết upstream timed out hoặc peer đóng kết nối, nhưng nội dung cụ thể phụ thuộc Nginx version và thời điểm đóng.

### 13.9. Thử tăng timeout không có heartbeat

Trong lab, đổi:

~~~nginx
proxy_read_timeout 180s;
~~~

Chạy `nginx -t`, reload, rồi thử `heartbeat=off` lần nữa. Connection có thể sống lâu hơn trước khi bị đóng, nhưng vẫn có thể timeout sau khoảng 180 giây im lặng.

Điều này chứng minh tăng timeout chỉ **kéo dài khoảng im lặng được phép**. Nó không tạo heartbeat, không xác nhận peer còn sống và có thể giữ connection zombie lâu hơn.

### 13.10. Khôi phục và dọn lab

- Bỏ server block thử nghiệm khỏi cấu hình được include.
- Chạy `nginx -t`, sau đó reload đúng instance.
- Dừng Node server và các client `wscat`.
- Dọn log, thư mục package và file lab theo chính sách máy thử.
- Xác nhận không còn listener thử nghiệm.

Không để timeout lab 60 giây hoặc listener loopback này trở thành cấu hình production ngoài ý muốn.

## 14. Những lỗi cấu hình WebSocket thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Handshake trả 400/426 hoặc không có 101 | Thiếu Upgrade/Connection, backend không hỗ trợ WebSocket, sai URI. | Xem request/response handshake và backend log. |
| Handshake trả 502 | Backend không reachable, DNS/TCP/TLS upstream lỗi. | `$upstream_addr`, error log, kết nối trực tiếp tới backend. |
| Handshake 101 rồi đóng sau khoảng 60 giây | `proxy_read_timeout` mặc định hoặc idle timeout ở một hop. | Đo thời gian idle, heartbeat từ backend, timeout LB/CDN. |
| Gửi message client → server nhưng vẫn timeout | Backend không gửi dữ liệu ngược lại; client traffic không bảo đảm reset read timer. | Quan sát chiều upstream → Nginx; kiểm tra Pong/ACK. |
| Có Ping từ backend nhưng vẫn bị đóng | Heartbeat interval quá dài, event loop trễ, một hop khác có timeout thấp hơn. | Timestamp Ping, timeout ngắn nhất, log ở từng tầng. |
| WebSocket chỉ chạy khi đặt `Connection "upgrade"` | Map/forward header chưa đúng hoặc request không gửi Upgrade. | Kiểm tra `$http_upgrade`, `$connection_upgrade`, handshake headers. |
| HTTP route thường bị ảnh hưởng khi bật Upgrade cố định | `Connection: upgrade` bị gửi cho request không nâng cấp. | Dùng `map` và chỉ chuyển tiếp đúng khi có Upgrade. |
| Chỉ một số client bị ngắt | Mạng/NAT, browser sleep, LB/CDN policy, client idle policy. | So client version/network và từng hop timeout. |
| Reconnect thành công nhưng mất trạng thái | Backend mới không có session/subscription/message cursor cũ. | Shared state, resume token, replay/snapshot. |
| Sau reload Nginx connection cũ bị đóng | Worker graceful shutdown/hard shutdown, deploy/drain. | Worker lifecycle, `worker_shutdown_timeout`, reconnect. |
| Nhiều connection bị đóng cùng lúc | Heartbeat đồng bộ, LB maintenance, Nginx reload hoặc network event. | Correlate timestamps, heartbeat jitter, node events. |
| Nginx trả 200 thay vì 101 | Request không được xử lý như WebSocket hoặc route vào HTTP handler thường. | Kiểm tra Upgrade headers, location và backend route. |

### 14.1. 101 không có nghĩa phiên sẽ sống mãi

`101 Switching Protocols` chỉ xác nhận handshake được chấp nhận. Nó không cam kết:

- Backend luôn sẵn sàng.
- Connection không bị idle timeout.
- Client không sleep hoặc đổi mạng.
- Load balancer không đóng connection.
- Session tồn tại sau reconnect.
- Message được xử lý exactly-once.

Giám sát cần theo dõi cả **handshake success** lẫn **connection lifetime, close reason, ping timeout và reconnect success**.

### 14.2. Không nhầm HTTP status và WebSocket close code

HTTP status xuất hiện trong handshake. Sau upgrade, kết nối được quản lý bằng WebSocket frames và close handshake. Client nhận `1006` thường là quan sát rằng transport đóng bất thường; không phải backend gửi HTTP 1006 hoặc Nginx trả status 1006.

## 15. Hiệu năng và khả năng mở rộng kết nối dài

WebSocket giữ một kết nối TCP và thường một upstream connection trong suốt phiên. 50.000 người dùng đồng thời có thể tương ứng hàng chục nghìn socket ở Nginx và backend, dù mỗi giây chỉ có ít message.

Cần quan tâm:

- `worker_connections` và số worker Nginx.
- Giới hạn file descriptor của OS/process.
- Số socket upstream/backend và connection pool.
- Bộ nhớ mỗi connection, TLS state và buffer.
- Message queue, backpressure và client đọc chậm.
- CPU của heartbeat, serialization và authorization.
- Network bandwidth và số lượng reconnect đồng loạt.
- Connection limits ở CDN, LB, firewall và Kubernetes ingress.

Không đặt `worker_connections` bằng số người dùng dự kiến một cách máy móc: mỗi client connection, upstream connection và các kết nối khác đều tiêu thụ tài nguyên. Hãy load test và theo dõi số socket thực tế.

### 15.1. Rate limit handshake khác giới hạn message

`limit_req` ở Nginx giới hạn tốc độ request HTTP handshake. Sau khi WebSocket upgrade, các message không phải request HTTP độc lập nên `limit_req` không giới hạn message rate bên trong tunnel.

Muốn giới hạn message/user/tenant, backend WebSocket phải thực thi quota, message size, authorization và rate policy ở tầng ứng dụng. `limit_conn` có thể giúp giới hạn số connection đồng thời theo key phù hợp, nhưng cần thiết kế key tránh gom nhiều người dùng hợp lệ sau NAT thành một nhóm quá chặt.

### 15.2. Load balancing chỉ chọn backend lúc handshake

Khi Nginx chọn một peer cho WebSocket, tunnel giữ tới peer đó. `least_conn` hoặc round robin có thể ảnh hưởng backend được chọn cho **connection mới**, nhưng không phân phối từng frame của một tunnel qua nhiều backend.

Nếu một node bị quá tải hoặc chết, connection của node đó phải được đóng và client reconnect để Nginx chọn peer khác. Hệ thống cần session state dùng chung hoặc cơ chế resume nếu muốn trải nghiệm liên tục.

## 16. Chẩn đoán theo trình tự

Khi một kết nối WebSocket tự ngắt, điều tra theo thứ tự:

1. **Handshake có nhận 101 không?** Nếu không, xem routing, Upgrade headers, backend availability và TLS.
2. **Kết nối đóng sau bao lâu?** Một mốc lặp lại gần 60 giây gợi ý `proxy_read_timeout` mặc định, nhưng cần xác nhận từng hop.
3. **Backend có gửi frame upstream trong khoảng đó không?** Kiểm tra Ping, Pong, message và timestamp.
4. **Client có gửi dữ liệu không?** Phân biệt chiều client → upstream với upstream → Nginx.
5. **Timeout ngắn nhất của chuỗi proxy là gì?** CDN/LB/firewall có thể ngắn hơn Nginx.
6. **Có server/client heartbeat không?** Kiểm tra chu kỳ, jitter, event loop và phản hồi Pong.
7. **Có Nginx reload/deploy hoặc backend restart không?** Correlate thời điểm connection close.
8. **Client có reconnect và khôi phục state không?** Kiểm tra session, token, cursor và replay.

### Ví dụ log và cách diễn giải

~~~text
status=101 request_time=60.002 upstream_addr="127.0.0.1:19081"
~~~

Có thể cho thấy handshake thành công và request tồn tại khoảng 60 giây. Nó **chưa chứng minh** chắc chắn `proxy_read_timeout` là nguyên nhân; cần đối chiếu error log và backend heartbeat timestamps.

~~~text
upstream timed out (110: Connection timed out) while reading upstream
~~~

Dạng thông báo này gợi ý Nginx không nhận dữ liệu upstream trong khoảng timeout. Cụm từ chính xác có thể khác theo phiên bản và giai đoạn. Kiểm tra route, heartbeat và cấu hình `proxy_read_timeout`.

~~~text
client prematurely closed connection
~~~

Có thể client đã đóng connection trước khi Nginx hoàn tất; cần xem browser/app log, reconnect, mạng client và LB. Không kết luận backend timeout chỉ từ thông báo này.

## 17. Checklist triển khai production

### Handshake và routing

- Đúng `location` và URI WebSocket.
- `proxy_http_version 1.1` theo cơ chế Upgrade truyền thống.
- Chuyển tiếp `Upgrade` và `Connection` đúng bằng `map`.
- Backend trả `101 Switching Protocols`.
- Host, Origin, authentication và forwarded headers có chính sách rõ.

### Timeout và heartbeat

- Xác định timeout idle ngắn nhất trong toàn bộ đường đi.
- Đặt `proxy_read_timeout` đủ lớn cho khoảng heartbeat và jitter.
- Đặt `proxy_send_timeout`/`send_timeout` theo khả năng ghi dữ liệu và backpressure.
- Backend chủ động Ping hoặc trả ACK heartbeat upstream.
- Theo dõi Pong và đóng peer chết ở ứng dụng.
- Không dựa vào TCP keepalive để thay thế WebSocket heartbeat.
- Không nhầm idle timeout với hard connection lifetime.

### Khả dụng và phục hồi

- Client có reconnect với exponential backoff và jitter.
- Có xác thực lại sau reconnect.
- Có sequence ID, replay/snapshot hoặc resume khi nghiệp vụ cần.
- Backend có state dùng chung nếu connection mới có thể vào node khác.
- Có drain/rollout policy cho kết nối dài.
- Giới hạn connection/message và bảo vệ trước reconnect storm.

### Quan sát và bảo mật

- Log handshake status, request time, upstream peer và lỗi proxy.
- Theo dõi số connection, lifetime, Ping/Pong timeout và reconnect rate.
- Không ghi token/cookie bí mật vào access log.
- Xác minh Origin, session/token và quyền cho từng message.
- Load test connection count, memory, file descriptor và heartbeat traffic.
- Chạy `nginx -t` trước reload và thử cả kết nối có/không heartbeat trong môi trường kiểm soát.

~~~mermaid
flowchart TD
    A["WebSocket tự ngắt"] --> B{"Handshake có 101?"}
    B -->|"Không"| C["Kiểm tra Upgrade, route,\nTLS và backend"]
    B -->|"Có"| D{"Đóng sau khoảng idle cố định?"}
    D -->|"Có"| E["Đo timeout ngắn nhất\nvà upstream heartbeat"]
    D -->|"Không"| F["Kiểm tra client/network,\nreload và backend lifecycle"]
    E --> G{"Backend gửi frame\nupstream đều đặn?"}
    G -->|"Không"| H["Thêm Ping/heartbeat\nvà kiểm tra flush"]
    G -->|"Có"| I["Kiểm tra LB/CDN/firewall,\njitter và log từng hop"]
    H --> J["Thử reconnect và phục hồi session"]
    I --> J
    C --> J
    F --> J
~~~

## 18. Câu hỏi tự kiểm tra

**Câu 1.** HTTP `101 Switching Protocols` chứng minh điều gì, và không chứng minh điều gì?

**Câu 2.** Vì sao một WebSocket im lặng có thể bị Nginx đóng sau khoảng 60 giây dù handshake thành công?

**Câu 3.** `proxy_read_timeout 60s` là tổng tuổi thọ WebSocket hay khoảng chờ giữa các lần đọc?

**Câu 4.** Backend gửi Ping mỗi 20 giây trong khi `proxy_read_timeout` là 60 giây. Vì sao connection có thể sống lâu hơn 60 giây?

**Câu 5.** Client gửi message mỗi 10 giây nhưng backend không gửi gì ngược lại. Điều đó có bảo đảm reset `proxy_read_timeout` không?

**Câu 6.** `proxy_send_timeout` và `send_timeout` áp dụng cho hai chiều ghi nào?

**Câu 7.** `keepalive_timeout` có thay thế `proxy_read_timeout` sau khi WebSocket upgrade không?

**Câu 8.** Vì sao TCP keepalive không thay thế WebSocket Ping/Pong?

**Câu 9.** Browser WebSocket API có cung cấp phương thức JavaScript chuẩn để gửi control Ping không?

**Câu 10.** Nếu backend Ping nhưng không nhận Pong, backend có thể làm gì để phát hiện dead peer?

**Câu 11.** Nginx có tự phát WebSocket Ping theo chu kỳ để giữ tunnel không?

**Câu 12.** Vì sao đặt `proxy_read_timeout 1h` không đảm bảo WebSocket sống một giờ?

**Câu 13.** Khi backend A chết sau khi handshake, Nginx có thể chuyển tunnel đang mở sang backend B mà không ngắt không?

**Câu 14.** Vì sao client reconnect có thể được đưa tới backend khác và mất session?

**Câu 15.** Access log có thể ghi `status=101` sau khi connection cuối cùng bị timeout không?

**Câu 16.** Mã WebSocket `1006` có phải HTTP status do Nginx trả không?

**Câu 17.** `limit_req` có giới hạn từng WebSocket message sau khi upgrade không?

**Câu 18.** Nếu CDN idle timeout 45 giây nhưng Nginx `proxy_read_timeout` là 300 giây, heartbeat nên được thiết kế theo mốc nào?

### Đáp án tham khảo

1. Handshake Upgrade được chấp nhận; không chứng minh tunnel sẽ sống mãi hoặc ứng dụng/backend luôn khỏe.
2. `proxy_read_timeout` mặc định thường là 60 giây và Nginx không nhận dữ liệu từ upstream trong khoảng đó.
3. Là khoảng chờ giữa hai lần đọc liên tiếp từ upstream, không phải tuổi thọ tổng.
4. Mỗi Ping tạo dữ liệu upstream đi qua Nginx trước khi khoảng idle hết hạn.
5. Không. Client traffic đi theo chiều Nginx ghi tới upstream; `proxy_read_timeout` chờ dữ liệu theo chiều ngược lại.
6. `proxy_send_timeout`: Nginx ghi tới upstream; `send_timeout`: Nginx ghi response tới client.
7. Không. `keepalive_timeout` chủ yếu xử lý client connection nhàn rỗi giữa các HTTP request; WebSocket đã upgrade thành tunnel.
8. TCP keepalive ở kernel không mang WebSocket frame và không thay thế hoạt động ứng dụng mà proxy đang chờ.
9. Không có phương thức chuẩn `ping()` trên browser WebSocket API; browser tự phản hồi Pong khi nhận Ping.
10. Gửi Ping, đặt cờ chờ Pong, nếu không nhận trước deadline thì terminate connection và giải phóng state.
11. Không. Heartbeat cần được triển khai ở backend/client hoặc tầng ứng dụng.
12. CDN/LB/firewall/client có thể có idle timeout ngắn hơn; backend cũng có thể chết hoặc bị restart.
13. Không. Tunnel gắn với peer đã chọn; client phải reconnect để tạo handshake mới.
14. Nginx chọn peer mới cho connection mới, trong khi session/state cũ có thể nằm ở backend trước.
15. Có. `101` ghi nhận handshake; access log thường được ghi khi request/tunnel kết thúc.
16. Không. `1006` là mã quan sát cục bộ cho đóng bất thường khi không có Close frame hợp lệ.
17. Không. `limit_req` giới hạn HTTP handshake/request; message rate cần policy ở backend.
18. Dùng idle timeout ngắn nhất 45 giây làm mốc, đặt heartbeat có dư địa rõ ràng, ví dụ 10–15 giây sau khi kiểm thử toàn đường đi.

**Kết luận:** WebSocket handshake thành công chỉ mở đầu cho một tunnel sống lâu. Khi kết nối không có dữ liệu, hãy xác định **chiều upstream → Nginx**, khoảng im lặng và idle timeout ngắn nhất của toàn bộ đường đi. `proxy_read_timeout` là khoảng chờ đọc giữa các lần I/O; backend Ping hoặc application ACK có thể giữ luồng upstream hoạt động, còn TCP keepalive và `keepalive_timeout` không thay thế được heartbeat WebSocket. Khi tunnel bị đóng, client phải reconnect và ứng dụng cần phục hồi session/state theo thiết kế; Nginx không thể chuyển một WebSocket đang mở sang backend khác mà vẫn giữ nguyên phiên.
