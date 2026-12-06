# Cân bằng kết nối dài và ảnh hưởng của việc triển khai lại upstream

## 1. Vì sao WebSocket làm thay đổi cách cân bằng tải?

Một HTTP request thông thường thường hoàn tất trong thời gian ngắn: client gửi request, Nginx chuyển tới backend, nhận response rồi kết thúc. WebSocket bắt đầu bằng một HTTP handshake, nhưng sau khi nâng cấp thành công, kết nối được giữ mở để hai phía trao đổi dữ liệu hai chiều trong thời gian dài.

Ví dụ, một ứng dụng chat có 12.000 người dùng đang mở WebSocket qua Nginx. Mỗi kết nối được gắn với một backend cụ thể:

~~~text
Client A ── WebSocket ──> Nginx ──> API instance 1
Client B ── WebSocket ──> Nginx ──> API instance 2
Client C ── WebSocket ──> Nginx ──> API instance 1
~~~

Khi triển khai phiên bản mới, backend instance 1 được thay thế. Các kết nối đang mở tới instance đó không tự chuyển sang instance mới. Nginx không thể di chuyển trạng thái TCP, WebSocket session và dữ liệu ứng dụng đang truyền sang backend khác như thể không có gián đoạn.

Vì vậy, bài toán có hai phần khác nhau:

1. **Cân bằng các kết nối mới:** chọn backend phù hợp khi client bắt đầu WebSocket handshake.
2. **Xử lý các kết nối đang tồn tại:** drain, đóng có kiểm soát, reconnect và khôi phục trạng thái khi upstream được triển khai lại.

Trong module **NETWORK_PROXY_NGINX**, nội dung này giúp thiết kế reverse proxy cho WebSocket, cân bằng tải upstream, timeout, giới hạn kết nối, logging, rolling deployment và chẩn đoán lỗi khi backend thay đổi.

**Mục tiêu học tập:** sau bài này, người học có thể cấu hình WebSocket proxy, giải thích vì sao kết nối dài làm phân phối tải khác HTTP ngắn, chọn thuật toán upstream phù hợp, lập kế hoạch drain khi deploy, xử lý reconnect ở client và theo dõi sức khỏe của cả Nginx lẫn backend.

## 2. WebSocket handshake và thời điểm kết nối trở thành đường hầm

### 2.1. Handshake bắt đầu bằng HTTP

Với WebSocket qua HTTP/1.1, client gửi một request có các header nâng cấp giao thức:

~~~http
GET /ws/ HTTP/1.1
Host: app.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Origin: https://app.example.test
~~~

Nếu backend chấp nhận handshake, response thường có:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: ...
~~~

Sau response `101 Switching Protocols`, kết nối chuyển sang trao đổi WebSocket frames hai chiều. Nginx hoạt động như proxy tunnel giữa client và backend.

### 2.2. Một handshake được cân bằng tải, các frame sau đó không được cân bằng lại

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant A as Backend A
    C->>N: HTTP GET /ws/ + Upgrade
    N->>A: Forward handshake
    A-->>N: 101 Switching Protocols
    N-->>C: 101 Switching Protocols
    loop Trong suốt vòng đời WebSocket
        C->>N: WebSocket frame
        N->>A: Chuyển frame
        A-->>N: WebSocket frame
        N-->>C: Chuyển frame
    end
~~~

Nginx chọn backend ở giai đoạn xử lý handshake. Khi đường hầm đã mở, frame tiếp theo của kết nối đó vẫn đi qua cùng upstream. Thuật toán `round_robin`, `least_conn` hoặc `hash` không được chạy lại cho từng message WebSocket.

Đây là khác biệt quan trọng so với nhiều API HTTP ngắn: một backend có thể nhận ít handshake mới nhưng vẫn đang giữ rất nhiều kết nối lâu năm.

### 2.3. Các header Upgrade phải được chuyển tiếp

`Upgrade` và `Connection` là hop-by-hop headers. Nginx không tự động chuyển chúng như header thông thường trong mọi cấu hình reverse proxy; cần đặt lại rõ ràng để kích hoạt WebSocket tunnel.

Trong context `http`:

~~~nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}
~~~

Trong `server`:

~~~nginx
location /ws/ {
    proxy_pass http://ws_pool;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection $connection_upgrade;
    proxy_set_header Host $host;
}
~~~

`map` phải được khai báo trong context `http`, không đặt bên trong `server` hoặc `location`. `proxy_http_version 1.1` được ghi rõ để cấu hình handshake tương thích với HTTP/1.1 upstream.

Nếu thiếu header hoặc backend không hỗ trợ WebSocket, client có thể nhận response HTTP bình thường thay vì `101`, hoặc handshake thất bại. Không nên xử lý mọi lỗi này bằng cách tăng timeout.

### 2.4. HTTP/2 và WebSocket

Mẫu `Upgrade` ở trên mô tả WebSocket handshake qua HTTP/1.1. WebSocket qua HTTP/2 sử dụng cơ chế Extended CONNECT theo RFC 8441, có yêu cầu hỗ trợ riêng ở client, proxy và server. Không giả định rằng chỉ vì virtual host bật HTTP/2 thì cấu hình `Upgrade` HTTP/1.1 tự động bao phủ mọi cách kết nối WebSocket qua HTTP/2. Hãy kiểm tra phiên bản Nginx, giao thức frontend và backend đang triển khai.

## 3. Vì sao round robin có thể phân phối WebSocket không đều?

Giả sử Nginx có ba backend A, B, C và dùng round robin:

~~~nginx
upstream ws_pool {
    server 10.10.0.11:8080;
    server 10.10.0.12:8080;
    server 10.10.0.13:8080;
}
~~~

Với HTTP request ngắn, mỗi request hoàn tất nhanh nên phân phối request tương đối đều có thể dẫn đến số request xử lý gần nhau. Nhưng WebSocket giữ kết nối lâu:

| Backend | Kết nối mới trong 1 phút | Kết nối vẫn mở sau 30 phút |
| --- | ---: | ---: |
| A | 1.000 | 4.500 |
| B | 1.000 | 2.200 |
| C | 1.000 | 1.100 |

Số liệu chỉ minh họa. Dù mỗi backend đã nhận cùng số kết nối mới trong một khoảng thời gian, tuổi thọ kết nối khác nhau có thể khiến số kết nối đang mở chênh lệch lớn.

Một người dùng có thể giữ WebSocket trong nhiều giờ, trong khi người dùng khác đóng tab sau vài giây. Round robin chỉ phân phối **handshake mới**, không cân bằng lại những kết nối cũ.

### 3.1. `least_conn` thường phù hợp hơn cho kết nối dài

`least_conn` chọn peer có ít kết nối đang hoạt động hơn trong nhóm, xét theo trạng thái mà Nginx quan sát được:

~~~nginx
upstream ws_pool {
    least_conn;
    server 10.10.0.11:8080;
    server 10.10.0.12:8080;
    server 10.10.0.13:8080;
}
~~~

Khi có handshake mới, Nginx có thể ưu tiên backend đang giữ ít kết nối hơn. Điều này thường giúp phân phối số lượng WebSocket đang mở tốt hơn round robin thuần.

Tuy nhiên, `least_conn` không biết đầy đủ:

- Mỗi kết nối đang tiêu tốn bao nhiêu CPU hoặc bộ nhớ.
- Một kết nối có gửi message liên tục hay gần như idle.
- Backend có đang chờ database, hàng đợi hoặc dịch vụ phụ thuộc không.
- Một số kết nối có tải message lớn hơn nhiều kết nối khác hay không.

Nếu workload khác biệt mạnh, có thể cần giới hạn theo user/tenant, đo tài nguyên backend hoặc thiết kế admission control ở tầng ứng dụng.

### 3.2. Chia sẻ trạng thái upstream giữa worker bằng `zone`

Nginx có thể dùng vùng nhớ chia sẻ cho upstream:

~~~nginx
upstream ws_pool {
    zone ws_pool 64k;
    least_conn;
    server 10.10.0.11:8080;
    server 10.10.0.12:8080;
    server 10.10.0.13:8080;
}
~~~

`zone` cho phép các worker của cùng một Nginx instance chia sẻ trạng thái runtime của nhóm upstream. Điều này hữu ích khi nhiều worker cùng lựa chọn backend và cần nhìn thấy trạng thái kết nối nhất quán hơn.

Vùng `zone` này không phải một kho trạng thái phân tán giữa nhiều máy Nginx. Nếu có nhiều edge node, mỗi node vẫn có trạng thái upstream riêng trừ khi có cơ chế khác được thiết kế.

### 3.3. Giới hạn kết nối trên từng peer

Có thể đặt `max_conns` để giới hạn số kết nối hoạt động tới một backend:

~~~nginx
upstream ws_pool {
    zone ws_pool 64k;
    least_conn;

    server 10.10.0.11:8080 max_conns=2000;
    server 10.10.0.12:8080 max_conns=2000;
    server 10.10.0.13:8080 max_conns=2000;
}
~~~

Với WebSocket, mỗi tunnel đã nâng cấp là một kết nối upstream đang hoạt động trong suốt vòng đời của nó. Khi peer đạt giới hạn, Nginx cần chọn peer khác nếu có thể; nếu không còn peer phù hợp, handshake mới có thể thất bại.

Một số điểm cần lưu ý:

- Dùng `zone` để trạng thái số kết nối được chia sẻ giữa worker; nếu không có shared zone, giới hạn có thể được áp dụng riêng theo worker và tổng thực tế có thể vượt con số cấu hình.
- `max_conns` không phải giới hạn tổng file descriptor của toàn máy.
- Giới hạn phải thấp hơn khả năng backend đã đo và cần chừa chỗ cho HTTP request thông thường hoặc tác vụ nội bộ.
- `max_conns` không tự đóng những kết nối WebSocket đã tồn tại khi bạn hạ giới hạn.

Đừng đặt `max_conns=2000` chỉ vì ví dụ dùng con số đó. Hãy tính dựa trên bộ nhớ, CPU, giới hạn socket, số worker backend và số kết nối đồng thời thực tế.

## 4. Một cấu hình Nginx WebSocket có cân bằng tải

Ví dụ sau mô tả Nginx làm TLS termination ở frontend và chuyển WebSocket qua HTTP tới ba backend. Đặt `map`, `upstream` trong context `http`; `server` cũng thuộc context `http`.

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ''      close;
    }

    upstream ws_pool {
        zone ws_pool 64k;
        least_conn;

        server 10.10.0.11:8080 max_conns=2000;
        server 10.10.0.12:8080 max_conns=2000;
        server 10.10.0.13:8080 max_conns=2000;
    }

    server {
        listen 443 ssl;
        server_name ws.example.test;

        ssl_certificate /etc/nginx/tls/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/privkey.pem;

        location /ws/ {
            proxy_pass http://ws_pool;
            proxy_http_version 1.1;

            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 5s;
            proxy_send_timeout 75s;
            proxy_read_timeout 75s;
            send_timeout 45s;
        }
    }
}
~~~

Đây là cấu hình minh họa, không thể chạy nguyên trạng nếu chưa có chứng chỉ hợp lệ, các backend thật sự lắng nghe ở địa chỉ đã khai báo và ứng dụng hỗ trợ WebSocket tại `/ws/`.

Ý nghĩa các lựa chọn:

1. `least_conn` phân phối **handshake mới** dựa trên số kết nối đang hoạt động.
2. `zone` chia sẻ trạng thái peer giữa worker của một Nginx instance.
3. `max_conns` hạn chế số kết nối hoạt động tới mỗi backend theo cơ chế upstream.
4. `Upgrade` và `Connection` chuyển tiếp yêu cầu nâng cấp giao thức.
5. `proxy_read_timeout` giới hạn khoảng giữa các lần Nginx đọc dữ liệu từ upstream.
6. `proxy_send_timeout` giới hạn khoảng giữa các lần Nginx ghi dữ liệu tới upstream.
7. `send_timeout` giới hạn khoảng giữa các lần Nginx ghi response/dữ liệu tới client.

Các timeout là khoảng chờ giữa các thao tác đọc/ghi liên tiếp, không phải thời gian tối đa của toàn bộ WebSocket. Nếu backend không gửi dữ liệu nào trong thời gian dài, tunnel có thể bị đóng bởi `proxy_read_timeout`.

## 5. Heartbeat và timeout cho kết nối dài

### 5.1. Vì sao WebSocket cần heartbeat?

Một WebSocket có thể không gửi message ứng dụng trong nhiều phút. Khi đó Nginx, firewall, NAT hoặc load balancer trung gian có thể coi kết nối idle là không còn cần thiết và đóng nó.

WebSocket định nghĩa control frames:

- **Ping:** một phía gửi để kiểm tra peer còn hoạt động.
- **Pong:** phía nhận phản hồi ping.
- **Close:** hai phía thực hiện quy trình đóng kết nối.

Backend có thể gửi ping định kỳ. Nginx nhận dữ liệu từ upstream và chuyển frame tới client; việc này giúp reset khoảng chờ đọc upstream. Tài liệu Nginx nêu rõ `proxy_read_timeout` có thể được gia hạn bằng cách tăng timeout hoặc để WebSocket server định kỳ gửi ping frames.

Ví dụ backend gửi ping mỗi 25 giây, Nginx đặt `proxy_read_timeout 75s`. Khoảng cách cần đủ ngắn để không vượt timeout và nên tính đến jitter, tải hệ thống cùng timeout của các proxy khác.

**Lưu ý với trình duyệt:** WebSocket API tiêu chuẩn trong JavaScript không cung cấp phương thức để ứng dụng web chủ động phát Ping control frame. Browser thường tự trả Pong khi nhận Ping từ server. Nếu ứng dụng cần heartbeat ở tầng message, có thể dùng message nghiệp vụ riêng, nhưng cần phân biệt nó với WebSocket Ping/Pong control frame.

### 5.2. Timeout có ý nghĩa ở từng chiều

| Directive | Nginx đang chờ | Tác động |
| --- | --- | --- |
| `proxy_connect_timeout` | Thiết lập kết nối tới backend | Chủ yếu ảnh hưởng lúc bắt đầu handshake |
| `proxy_send_timeout` | Khoảng giữa các lần ghi dữ liệu tới backend | Có thể ảnh hưởng khi client gửi dữ liệu nhưng upstream không nhận kịp |
| `proxy_read_timeout` | Khoảng giữa các lần đọc dữ liệu từ backend | Có thể đóng tunnel nếu upstream không gửi dữ liệu/heartbeat kịp |
| `send_timeout` | Khoảng giữa các lần ghi dữ liệu tới client | Có thể đóng kết nối khi client không nhận dữ liệu đủ lâu |

`client_body_timeout` chủ yếu áp dụng trước khi request HTTP hoàn tất; nó không phải timeout quản lý toàn bộ vòng đời WebSocket sau khi handshake đã nâng cấp.

### 5.3. Không đặt timeout vô hạn theo phản xạ

Tăng `proxy_read_timeout` lên nhiều giờ có thể giảm việc đóng kết nối idle, nhưng đồng thời làm các kết nối chết hoặc backend treo tồn tại lâu hơn nếu không có heartbeat/health detection phù hợp.

Một thiết kế tốt kết hợp:

- Ping/Pong hoặc heartbeat định kỳ.
- Timeout đủ dài cho chu kỳ heartbeat và độ trễ dự kiến.
- Kiểm tra client có thực sự còn hoạt động.
- Giới hạn số kết nối đồng thời.
- Quy trình đóng kết nối khi deploy hoặc khi user hết quyền.

## 6. Triển khai lại upstream: điều gì xảy ra với kết nối đang mở?

### 6.1. Đổi IP hoặc thay container không di chuyển WebSocket

Giả sử client đã kết nối qua Nginx tới backend A tại `10.10.0.11:8080`. Sau đó hệ thống thay container A bằng container A2 ở IP mới.

DNS hoặc service discovery có thể cập nhật tên dịch vụ sang IP mới, nhưng tunnel WebSocket hiện tại đã được thiết lập trên TCP connection tới IP cũ. Nginx không thể chỉ đổi địa chỉ đích giữa chừng và tiếp tục truyền frame mà giữ nguyên session.

Kết quả có thể là:

- Kết nối cũ tiếp tục hoạt động nếu backend cũ còn chạy trong giai đoạn drain.
- Kết nối bị đóng khi backend cũ dừng hoặc network socket bị reset.
- Client nhận close frame nếu ứng dụng chủ động đóng có kiểm soát.
- Client chỉ phát hiện kết nối chết sau một khoảng thời gian nếu không có heartbeat.

**DNS cập nhật chỉ ảnh hưởng việc tìm địa chỉ cho những kết nối mới**, không thay đổi peer của một TCP connection đã mở.

### 6.2. Failover khác với reconnect

~~~mermaid
flowchart TD
    C["Client WebSocket đang mở"] --> N["Nginx tunnel"]
    N --> A["Backend A"]
    A --> D{"A bị deploy/terminate"}
    D --> E["Tunnel hiện tại bị đóng"]
    E --> F["Client phát hiện close/disconnect"]
    F --> G["Client reconnect với backoff"]
    G --> H["Nginx chọn backend hiện còn sẵn sàng"]
    H --> B["Backend B hoặc A2"]
    B --> I["Ứng dụng xác thực và khôi phục trạng thái"]
~~~

Failover upstream có thể giúp chọn backend khác cho một handshake mới nếu request ban đầu thất bại trước khi nâng cấp. Nhưng sau khi đã nhận `101 Switching Protocols`, kết nối đã trở thành tunnel; Nginx không thể chuyển các frame tiếp theo sang peer khác như retry một HTTP request mới.

Client reconnect là **một kết nối WebSocket mới**, có handshake mới và có thể được cân bằng sang backend khác.

## 7. Quy trình drain backend trước khi deploy

Mục tiêu của drain là ngừng nhận kết nối mới trên backend sắp thay thế, cho các kết nối đang mở cơ hội kết thúc có kiểm soát, rồi mới dừng tiến trình.

Một quy trình thường gồm:

1. **Đánh dấu backend không còn sẵn sàng nhận kết nối mới.** Với Kubernetes, readiness và EndpointSlice/Service cập nhật trạng thái endpoint; với Nginx upstream tĩnh, cần thay đổi membership hoặc điều khiển lưu lượng theo cách triển khai.
2. **Chờ hệ thống phân phối ngừng gửi handshake mới tới backend cũ.** Cần xác minh propagation của service discovery, load balancer hoặc cấu hình Nginx.
3. **Thông báo cho các kết nối WebSocket đang mở.** Ứng dụng có thể gửi sự kiện bảo trì hoặc close frame với mã phù hợp, ví dụ `1012 Service Restart`.
4. **Cho client reconnect có kiểm soát.** Client dùng exponential backoff kèm jitter, tránh hàng nghìn kết nối đồng loạt quay lại.
5. **Chờ thời gian drain đã định.** Theo dõi số kết nối còn lại, message đang xử lý và tác vụ chưa hoàn tất.
6. **Dừng backend cũ sau thời hạn.** Nếu còn kết nối, chính sách phải quyết định đóng cưỡng bức hay kéo dài drain trong giới hạn cho phép.
7. **Xác nhận backend mới đã ready.** Sau đó theo dõi handshake thành công, phân phối kết nối và lỗi ứng dụng.

### 7.1. Readiness không tự đóng kết nối cũ

Khi một pod Kubernetes chuyển sang NotReady, Service có thể ngừng chọn pod đó cho các kết nối mới theo trạng thái endpoint. Tuy nhiên, những TCP connection đã thiết lập tới pod vẫn có thể tồn tại.

Do đó, readiness chỉ giải quyết một phần bài toán: **ngừng đưa kết nối mới tới backend**. Ứng dụng vẫn cần drain và xử lý các kết nối cũ trước khi tiến trình kết thúc.

Trong môi trường Docker Compose hoặc VM với Nginx upstream khai báo tĩnh, việc thay đổi IP/membership còn phụ thuộc cách Nginx được cập nhật. Không giả định Nginx tự phát hiện mọi thay đổi của container chỉ vì tên service không đổi.

### 7.2. Close frame có chủ đích

Ứng dụng WebSocket có thể gửi Close frame trước khi tắt. Ví dụ:

~~~text
Close code: 1012
Reason: Service restart
~~~

Mã `1012` biểu thị Service Restart. Client có thể dùng thông tin này để bắt đầu quy trình reconnect. Nếu ứng dụng không hỗ trợ close frame hoặc backend chết đột ngột, client có thể chỉ thấy abnormal closure hoặc network error.

Không nên gửi thông báo bảo trì rồi đóng ngay lập tức nếu còn message cần hoàn tất. Cần xác định thời gian cho phép xử lý message đang chạy và quy tắc xác nhận delivery.

### 7.3. Drain theo thời hạn

Một backend không nên chờ vô hạn cho tất cả client tự đóng. Ví dụ chính sách:

| Giai đoạn | Hành động |
| --- | --- |
| T-60 giây | Đánh dấu backend không nhận kết nối mới |
| T-45 giây | Gửi thông báo chuẩn bị bảo trì tới các WebSocket |
| T-30 giây | Gửi Close `1012` cho kết nối chưa tự kết thúc |
| T-0 | Hoàn tất deadline drain; dừng backend theo quy trình |

Mốc thời gian chỉ là ví dụ. Hệ thống thực tế cần chọn dựa trên thời gian xử lý message, SLO, số lượng kết nối và thời gian shutdown được cấp.

## 8. Graceful reload Nginx và kết nối WebSocket

### 8.1. Reload cấu hình không giống restart cưỡng bức

Khi Nginx nhận tín hiệu reload (ví dụ `nginx -s reload`), master process kiểm tra cấu hình và tạo worker mới nếu cấu hình hợp lệ. Worker mới bắt đầu nhận kết nối theo cấu hình mới; worker cũ ngừng nhận kết nối mới và tiếp tục xử lý các kết nối hiện tại trong quá trình graceful shutdown.

Với WebSocket:

- Kết nối đã mở thường vẫn gắn với worker cũ.
- Worker mới nhận các handshake mới.
- Worker cũ tiếp tục giữ tunnel cho tới khi kết nối kết thúc hoặc thời hạn shutdown được áp dụng.
- Nếu hàng nghìn WebSocket tồn tại lâu, worker cũ có thể tiếp tục sống lâu sau reload.

Đây là hành vi có chủ đích của graceful reload, giúp giảm gián đoạn khi thay đổi cấu hình. Nó không có nghĩa kết nối sẽ được chuyển sang worker mới.

### 8.2. `worker_shutdown_timeout`

Nginx có directive `worker_shutdown_timeout` trong context chính:

~~~nginx
worker_processes auto;
worker_shutdown_timeout 30s;

events {
    worker_connections 8192;
}
~~~

Directive này đặt thời hạn cho graceful shutdown của worker. Khi hết thời hạn, Nginx cố gắng đóng các kết nối đang mở để hoàn tất shutdown.

Nếu đặt quá ngắn, nhiều WebSocket có thể bị đóng cùng lúc khi reload. Nếu đặt quá dài hoặc không giới hạn, worker cũ có thể tồn tại lâu trong khi vẫn giữ tài nguyên. Cần cân bằng thời gian drain với yêu cầu triển khai và giới hạn tài nguyên.

`worker_shutdown_timeout` không phải timeout của một WebSocket thông thường và không thay thế heartbeat hay timeout upstream. Nó tác động khi worker đang trong quá trình shutdown.

### 8.3. Thay đổi cấu hình upstream

Khi cần loại backend cũ khỏi nhóm:

1. Chuẩn bị backend mới và kiểm tra readiness.
2. Cập nhật cấu hình upstream để các worker mới không chọn backend cũ cho handshake mới.
3. Kiểm tra cấu hình bằng `nginx -t`.
4. Reload Nginx theo quy trình triển khai.
5. Theo dõi worker cũ và số WebSocket còn gắn với backend cũ.
6. Chỉ dừng backend cũ khi drain hoàn tất hoặc deadline đã tới.

Nếu backend bị dừng trước khi Nginx ngừng gửi handshake mới, người dùng có thể gặp lỗi. Nếu dừng ngay sau reload trong khi worker cũ còn nhiều tunnel, các kết nối hiện hữu vẫn bị ngắt.

## 9. Reconnect và khôi phục trạng thái ở client

### 9.1. Reconnect phải có backoff và jitter

Khi backend restart, hàng nghìn client có thể cùng mất kết nối. Nếu tất cả lập tức reconnect, backend mới có thể bị quá tải bởi một đợt handshake lớn (thundering herd).

Một chiến lược phổ biến:

~~~text
delay = min(max_delay, base_delay * 2^attempt) + random_jitter
~~~

Ví dụ:

| Lần thử | Khoảng chờ cơ sở | Khoảng chờ thực tế |
| ---: | ---: | --- |
| 1 | 1 giây | 1–2 giây |
| 2 | 2 giây | 2–4 giây |
| 3 | 4 giây | 4–6 giây |
| 4 | 8 giây | 8–10 giây |

Các con số chỉ minh họa. Client nên có giới hạn delay, chính sách reset số lần thử khi kết nối ổn định và cách xử lý khi nhận close code cho biết lỗi không thể khôi phục.

### 9.2. Reconnect không tự khôi phục message đã mất

WebSocket cung cấp kênh hai chiều, không tự tạo cơ chế exactly-once cho message ở cấp ứng dụng. Khi kết nối bị đóng giữa lúc gửi hoặc xử lý message, client có thể không biết backend đã xử lý thành công hay chưa.

Ứng dụng cần xác định:

- Message nào đã được server xác nhận?
- Client có thể gửi lại message chưa được xác nhận không?
- Message có ID/sequence number duy nhất không?
- Backend có thể phát hiện message trùng không?
- Có thể resume từ event/message offset cuối cùng không?
- Trạng thái session có nằm ở backend cũ hay được chia sẻ giữa các instance?

Ví dụ, client chat có thể gửi `last_received_event_id` khi reconnect để server gửi lại sự kiện còn thiếu. Với lệnh có tác dụng phụ, dùng message ID/idempotency key để tránh thực thi trùng.

### 9.3. Xác thực lại khi reconnect

Kết nối mới phải thực hiện handshake và xác thực theo chính sách hiện hành. Cookie có thể đã hết hạn, access token có thể hết hạn trong thời gian WebSocket mở, hoặc user đã bị thu hồi quyền.

Không nên cho phép reconnect tự động bỏ qua authentication chỉ vì client trước đó từng có một kết nối hợp lệ. Ứng dụng phải kiểm tra danh tính/quyền khi handshake mới và có chính sách re-authentication hoặc đóng kết nối khi quyền thay đổi.

## 10. Session affinity và trạng thái ứng dụng

### 10.1. Khi nào cần affinity?

Một số hệ thống lưu trạng thái kết nối trong bộ nhớ backend. Nếu client reconnect sang backend khác, backend mới có thể không biết session cũ.

Có thể cân nhắc affinity, ví dụ:

~~~nginx
upstream ws_pool {
    hash $remote_addr consistent;
    server 10.10.0.11:8080;
    server 10.10.0.12:8080;
    server 10.10.0.13:8080;
}
~~~

`hash $remote_addr consistent` tạo ánh xạ theo địa chỉ IP client và dùng consistent hashing để giảm số ánh xạ bị thay đổi khi membership thay đổi.

Nhưng affinity có trade-off:

- Nhiều người dùng cùng NAT/proxy có thể tập trung vào một backend.
- Client đổi IP có thể được ánh xạ sang backend khác.
- Khi backend bị loại khỏi nhóm, ánh xạ của một số client sẽ thay đổi.
- Affinity không phục hồi trạng thái nếu backend chứa session đã bị xóa.
- Nó không cân bằng theo mức tiêu thụ tài nguyên thực tế của từng kết nối.

`ip_hash` cũng có thể tạo affinity theo IP trong những trường hợp phù hợp, nhưng không giải quyết tất cả vấn đề trên. Không dùng affinity để thay thế shared session store hoặc message broker nếu ứng dụng cần khả năng chuyển backend thực sự.

### 10.2. Shared state và pub/sub

Với ứng dụng chat, notification hoặc live dashboard chạy nhiều replica, một kiến trúc phổ biến là:

~~~mermaid
flowchart TB
    C1["Client A"] --> N["Nginx"]
    C2["Client B"] --> N
    N --> A["WebSocket backend A"]
    N --> B["WebSocket backend B"]
    A <--> Q["Shared pub/sub broker"]
    B <--> Q
    A <--> DB["Shared state / database"]
    B <--> DB
~~~

Khi client reconnect từ backend A sang B, B có thể khôi phục trạng thái từ storage/broker chung. Backend vẫn phải quản lý subscription, quyền truy cập và thứ tự message.

Một message được publish vào broker không tự đảm bảo client đã nhận; ứng dụng cần acknowledgement, replay hoặc lưu offset nếu yêu cầu độ tin cậy cao.

### 10.3. Bảo mật handshake và kết nối kéo dài

WebSocket handshake ban đầu vẫn là một HTTP request, vì vậy ứng dụng cần kiểm tra danh tính và quyền truy cập ngay từ đầu. Với browser, cần kiểm tra header `Origin` theo danh sách origin được phép; không chấp nhận mọi origin chỉ vì request đã đi qua Nginx.

`Origin` là tín hiệu về trang khởi tạo kết nối, **không phải thông tin xác thực người dùng**. CORS policy thông thường cũng không thay thế kiểm tra Origin và authorization cho WebSocket. Dùng cookie phiên hoặc token theo thiết kế phù hợp, tránh đưa bearer token nhạy cảm vào query string vì URL có thể xuất hiện trong log và công cụ quan sát.

Kết nối có thể tồn tại lâu hơn thời hạn của access token hoặc thời gian người dùng còn quyền. Ứng dụng cần quyết định cách re-authenticate, gia hạn quyền hoặc chủ động đóng kết nối khi session hết hạn/bị thu hồi. Mỗi message vẫn phải được kiểm tra quyền theo user, tenant và loại thao tác; xác thực lúc handshake không đồng nghĩa mọi message về sau đều được phép.

Khi triển khai công khai, dùng `wss://` để bảo vệ dữ liệu trên chặng client → Nginx. Nếu Nginx tiếp tục dùng TLS tới upstream, cần xác minh chứng chỉ và danh tính backend riêng; TLS ở frontend không tự bảo vệ chặng Nginx → backend.

## 11. Giới hạn tài nguyên khi giữ hàng nghìn kết nối

### 11.1. `worker_connections` và file descriptor

Ví dụ:

~~~nginx
worker_processes auto;

events {
    worker_connections 8192;
}
~~~

`worker_connections` là số kết nối đồng thời tối đa mà một worker có thể mở theo cấu hình. Với reverse proxy WebSocket, mỗi tunnel thường cần ít nhất:

1. Một socket từ client tới Nginx.
2. Một socket từ Nginx tới upstream.

Do đó, giới hạn kết nối thực tế thấp hơn con số `worker_connections` nếu tính theo số WebSocket được proxy. Đây chỉ là ước lượng trần; kết nối HTTP thông thường, listening sockets, upstream khác và file descriptor cũng dùng tài nguyên.

Ngoài ra cần kiểm tra giới hạn file descriptor của tiến trình/hệ điều hành, ví dụ systemd `LimitNOFILE`, giới hạn container và năng lực kernel. Tăng `worker_connections` mà không tăng giới hạn file descriptor phù hợp có thể không mang lại số kết nối mong muốn.

### 11.2. `limit_conn` theo client

Có thể hạn chế số kết nối đồng thời từ một IP:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=ws_per_ip:10m;

    server {
        listen 8088;

        location /ws/ {
            limit_conn ws_per_ip 20;
            proxy_pass http://ws_pool;
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
        }
    }
}
~~~

Ví dụ giới hạn 20 kết nối trên một địa chỉ IP chỉ là chính sách mẫu. Nếu nhiều người dùng đi qua cùng NAT hoặc corporate proxy, họ có thể chia sẻ một IP và bị giới hạn chung. Trong hệ thống đa tenant, giới hạn theo user ID đã xác thực có thể phù hợp hơn, nhưng cần thiết kế biến và thời điểm xác thực đúng.

`limit_conn` không thay thế giới hạn tổng kết nối backend, admission control hoặc rate limit message ở ứng dụng.

### 11.3. Số kết nối không phản ánh toàn bộ tải

Một backend có 1.000 WebSocket idle có thể nhẹ hơn backend có 200 kết nối liên tục gửi message lớn và truy vấn database. Theo dõi:

- Kết nối đang mở theo backend và theo tenant.
- Message/giây, byte/giây và kích thước message.
- CPU, RAM, event loop lag và số file descriptor.
- Ping/Pong RTT và tỷ lệ connection close.
- Reconnect rate, handshake failure và message delivery delay.
- Hàng đợi pub/sub và độ trễ database.

`least_conn` là một tín hiệu cân bằng hữu ích, không phải mô hình định lượng toàn bộ chi phí ứng dụng.

## 12. Logging và quan sát kết nối WebSocket

### 12.1. Log handshake và thời lượng kết nối

Trong context `http`:

~~~nginx
log_format ws_trace
    '$remote_addr "$request" status=$status '
    'connection=$connection requests=$connection_requests '
    'request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect="$upstream_connect_time"';
~~~

Trong server:

~~~nginx
access_log /var/log/nginx/websocket-access.log ws_trace;
error_log /var/log/nginx/websocket-error.log warn;
~~~

Với WebSocket, access log thường được ghi khi request hoàn tất/kết nối đóng. Vì vậy `$request_time` có thể gần bằng thời lượng sống của tunnel, không chỉ thời gian handshake.

Các trường có ích:

| Biến | Ý nghĩa |
| --- | --- |
| `$status` | Status của handshake/response, thường là 101 khi upgrade thành công |
| `$request_time` | Thời gian xử lý request đến lúc log được ghi; với tunnel có thể phản ánh thời lượng kết nối |
| `$upstream_addr` | Backend đã nhận handshake |
| `$upstream_status` | Status upstream, thường có 101 nếu handshake thành công |
| `$upstream_connect_time` | Thời gian kết nối tới backend |
| `$connection` | Số thứ tự kết nối theo worker |
| `$connection_requests` | Số request trên một kết nối |

Access log không ghi từng WebSocket frame. Nếu cần theo dõi message delivery, close code, user ID hoặc room/subscription, ứng dụng phải cung cấp instrumentation phù hợp; không ghi token hoặc nội dung riêng tư vào log tùy tiện.

### 12.2. Phân biệt lỗi handshake và lỗi sau upgrade

| Triệu chứng | Giai đoạn | Nơi kiểm tra |
| --- | --- | --- |
| Không nhận được `101` | HTTP handshake | Header Upgrade/Connection, path, auth, backend route |
| Nhận `502` khi mở WebSocket | Kết nối upstream/handshake | Error log, backend listener, peer availability |
| Kết nối mở rồi đóng sau khoảng 60 giây | Tunnel idle | `proxy_read_timeout`, ping/heartbeat, proxy trung gian |
| Kết nối mất ngay khi deploy | Backend cũ bị dừng hoặc socket bị reset | Drain, termination grace, close frame |
| Chỉ một backend có nhiều kết nối | Phân phối handshake không cân bằng | Thuật toán upstream, `least_conn`, peer health |
| Reconnect dồn dập sau rollout | Client thiếu backoff/jitter | Client reconnect policy và rollout pacing |
| Kết nối reconnect nhưng mất trạng thái | Session/message state chỉ nằm ở backend cũ | Shared state, replay, affinity và application logs |

### 12.3. Request ID và correlation

Có thể chuyển request ID từ Nginx tới backend:

~~~nginx
location /ws/ {
    proxy_set_header X-Request-ID $request_id;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    # Các header Upgrade được cấu hình như phần trước.
}
~~~

Với WebSocket tồn tại lâu, một request ID chỉ nhận diện handshake ban đầu. Nếu cần correlation cho message về sau, ứng dụng nên tạo connection/session ID riêng, liên kết với request ID ban đầu và quản lý dữ liệu nhạy cảm an toàn.

## 13. Thực hành kiểm tra trong môi trường lab

### 13.1. Chuẩn bị mô hình

Giả sử:

- Nginx lab lắng nghe `127.0.0.1:8088`.
- Backend A lắng nghe `127.0.0.1:9001`.
- Backend B lắng nghe `127.0.0.1:9002`.
- Cả hai backend có cùng endpoint WebSocket `/ws/` và có thể trả tên instance trong message.
- Công cụ client như `websocat` hoặc `wscat` đã được cài trong môi trường lab.

Hai backend phải là ứng dụng WebSocket thật. Một HTTP server chỉ trả JSON không thể chứng minh handshake `101` và việc chuyển frame hai chiều.

### 13.2. Cấu hình upstream và server

~~~nginx
# Đặt trong http context.
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream ws_lab {
    zone ws_lab 64k;
    least_conn;
    server 127.0.0.1:9001 max_conns=100;
    server 127.0.0.1:9002 max_conns=100;
}

server {
    listen 127.0.0.1:8088;
    server_name localhost;

    location /ws/ {
        proxy_pass http://ws_lab;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;

        proxy_read_timeout 75s;
        proxy_send_timeout 75s;
        send_timeout 45s;
    }
}
~~~

Đây là cấu hình lab. Nếu Nginx đã có khối `http { ... }`, đặt `map`, `upstream` và `server` vào đúng vị trí bên trong, không lồng thêm một khối `http`. `zone` và `max_conns` cần được kiểm tra theo phiên bản/build Nginx.

### 13.3. Kiểm tra cấu hình và handshake

~~~bash
nginx -V 2>&1
nginx -t
nginx -T
~~~

Nếu lab dùng prefix/config riêng, truyền đúng `-p` và `-c`; `nginx -T` có thể chứa thông tin nội bộ, không chia sẻ đầu ra không kiểm soát.

Kết nối bằng `websocat`:

~~~bash
websocat -v ws://127.0.0.1:8088/ws/
~~~

Hoặc bằng `wscat`:

~~~bash
wscat -c ws://127.0.0.1:8088/ws/
~~~

Gửi một message và xác nhận backend trả phản hồi. Lặp lại kết nối mới để quan sát `$upstream_addr` và cách Nginx chọn peer. Không kết luận round robin hoặc `least_conn` chỉ từ hai lần thử; cần đủ kết nối và quan sát số active connection.

### 13.4. Mô phỏng deploy backend

Trong lab:

1. Mở nhiều WebSocket và ghi lại backend instance mà mỗi kết nối đang sử dụng.
2. Ngừng cấp kết nối mới cho backend A bằng cơ chế membership/điều khiển phù hợp.
3. Giữ A chạy trong thời gian drain; mở kết nối mới và xác nhận chúng đi tới backend còn lại.
4. Gửi Close `1012` từ A hoặc đóng có kiểm soát các session còn lại.
5. Quan sát client reconnect, xác thực lại và khôi phục trạng thái.
6. Dừng A sau thời hạn drain; kiểm tra kết nối tới B vẫn hoạt động.
7. Khởi động instance A mới và xác nhận các handshake mới có thể dùng nó sau khi backend ready.

Nếu chỉ kill A ngay lập tức, bài thử chứng minh kết nối bị mất nhưng không kiểm tra được quy trình drain. Không dừng backend production để thực hiện bài lab.

### 13.5. Mô phỏng client không gửi heartbeat

Tạm cấu hình `proxy_read_timeout 10s` và để backend không gửi dữ liệu trong thời gian dài. Quan sát kết nối bị đóng khi không có dữ liệu upstream trong khoảng timeout.

Sau đó bật Ping định kỳ từ backend, ví dụ mỗi 3 giây trong lab, và lặp lại. Kết nối có thể được duy trì nếu các tầng liên quan cho phép. Không dùng chu kỳ ping quá dày trong production mà chưa đánh giá tải và hành vi client.

## 14. Lỗi thiết kế và cách khắc phục

| Sai lầm | Hậu quả | Hướng xử lý |
| --- | --- | --- |
| Dùng round robin và nghĩ số kết nối luôn cân bằng | Backend có kết nối sống lâu tích lũy nhiều session hơn | Cân nhắc `least_conn`, shared zone và metric theo backend |
| Coi mỗi WebSocket message là một request cân bằng tải mới | Hiểu sai cách Nginx chọn peer | Nhớ rằng peer được chọn tại handshake; tunnel giữ nguyên backend |
| Restart backend ngay khi deploy | Mất toàn bộ tunnel đang gắn với instance đó | Drain, close frame và client reconnect |
| Chỉ cập nhật DNS sau khi đổi IP | Kết nối hiện tại không chuyển backend; Nginx có thể giữ địa chỉ cũ cho handshake mới tùy cơ chế resolver | Thiết kế service discovery/re-resolution và drain riêng |
| Tăng `proxy_read_timeout` nhưng không có heartbeat | Kết nối chết có thể tồn tại lâu hơn | Ping/Pong, timeout và phát hiện client chết |
| Đặt `max_conns` quá thấp | Handshake mới có thể không tìm được peer còn chỗ | Tính capacity và theo dõi active connection |
| Chỉ tăng `worker_connections` | Hết file descriptor hoặc giới hạn OS trước khi đạt mục tiêu | Kiểm tra `LimitNOFILE`, worker và tài nguyên kernel |
| Dùng IP affinity như shared session | Client reconnect sang backend khác vẫn mất state | Shared session/store, broker hoặc cơ chế resume |
| Client reconnect ngay lập tức | Thundering herd sau sự cố/deploy | Exponential backoff và jitter |
| Nghĩ Nginx graceful reload chuyển tunnel sang worker mới | Kết nối cũ vẫn gắn với worker cũ | Drain và chờ/đóng có kiểm soát; hiểu `worker_shutdown_timeout` |
| Chỉ đo HTTP status cuối | Không thấy backend đã lỗi hoặc reconnect tăng | Log upstream, handshake rate, close code và app metrics |

## 15. Bài tập tình huống và lời giải

### Bài 1 — Vì sao round robin vẫn lệch tải?

Ba backend nhận cùng số handshake mới trong 10 phút. Sau một giờ, backend A giữ 5.000 WebSocket, B giữ 2.000 và C giữ 1.000.

**Đáp án:** tuổi thọ kết nối khác nhau khiến số kết nối đang mở khác nhau. Round robin phân phối handshake mới, không di chuyển kết nối đã mở. Có thể cân nhắc `least_conn` cho handshake mới và theo dõi tải thực tế.

### Bài 2 — `least_conn` có cân bằng từng message không?

Một client gửi 10.000 message trên WebSocket đã mở tới backend A.

**Đáp án:** không. Nginx không chọn lại upstream peer cho từng message trong tunnel đã upgrade. Mọi frame tiếp tục qua kết nối đã gắn với A cho tới khi đóng.

### Bài 3 — DNS đổi IP sau deploy

Tên `ws-api` trước đây trỏ tới IP A, sau deploy trỏ tới IP B. Một client đang giữ WebSocket tới A.

**Đáp án:** DNS mới chỉ có thể ảnh hưởng kết nối mới sau khi Nginx phân giải/áp dụng địa chỉ mới. TCP/WebSocket hiện tại vẫn tới A; cần drain hoặc đóng session và để client reconnect.

### Bài 4 — Readiness đã false nhưng backend vẫn có socket

Một pod được đánh dấu NotReady và không còn nhận kết nối mới từ Service. Nó vẫn có 300 WebSocket mở.

**Đáp án:** readiness ngăn hoặc giảm việc chọn pod cho kết nối mới, nhưng không tự đóng các socket đã thiết lập. Backend cần drain, gửi thông báo/Close frame và chờ các client kết thúc hoặc reconnect trước khi bị terminate.

### Bài 5 — Nginx reload nhưng worker cũ chưa thoát

Sau `nginx -s reload`, process worker cũ vẫn tồn tại 20 phút.

**Đáp án:** worker cũ có thể đang giữ WebSocket hoặc kết nối dài chưa đóng. Graceful reload cho phép worker cũ hoàn tất kết nối hiện tại. Kiểm tra số tunnel còn lại và `worker_shutdown_timeout`; không kill worker cưỡng bức trước khi hiểu tác động.

### Bài 6 — Tại sao cần jitter?

Sau deploy, 8.000 client cùng mất kết nối và reconnect ngay lập tức.

**Đáp án:** các handshake dồn vào một thời điểm có thể làm Nginx và backend quá tải. Exponential backoff kèm random jitter phân tán các lần reconnect theo thời gian; backend vẫn cần giới hạn admission và xác thực.

### Bài 7 — Affinity có giải quyết được mất session?

Một ứng dụng dùng `hash $remote_addr consistent`, nhưng backend A bị xóa khỏi nhóm.

**Đáp án:** consistent hashing giảm số ánh xạ thay đổi khi membership đổi, nhưng client có thể được ánh xạ sang backend khác. Nếu session chỉ nằm trong RAM A, trạng thái vẫn mất. Cần shared state hoặc khả năng khôi phục session.

### Bài 8 — `proxy_read_timeout` 60 giây

Backend không gửi frame nào trong 70 giây. Client vẫn mở tab và không gửi message.

**Đáp án:** Nginx có thể đóng tunnel vì khoảng chờ đọc upstream vượt timeout mặc định thường gặp 60 giây. Có thể tăng timeout hoặc để backend gửi Ping/heartbeat định kỳ; đồng thời kiểm tra timeout của CDN, load balancer và firewall.

## 16. Checklist trước khi triển khai WebSocket upstream

### Handshake và proxy

- [ ] Backend hỗ trợ WebSocket trên đúng route.
- [ ] Nginx chuyển tiếp `Upgrade` và `Connection`.
- [ ] `proxy_http_version 1.1` được đặt rõ cho HTTP/1.1 upstream.
- [ ] Virtual host và TLS certificate đúng hostname.
- [ ] Xác thực và kiểm tra `Origin` được thực hiện ở tầng phù hợp.

### Cân bằng tải và capacity

- [ ] Chọn round robin, `least_conn` hoặc affinity theo workload.
- [ ] Dùng `zone` nếu cần chia sẻ trạng thái peer giữa worker.
- [ ] `max_conns` phù hợp capacity backend.
- [ ] `worker_connections` và file descriptor đủ cho cả socket client lẫn upstream.
- [ ] Có giới hạn theo IP/user/tenant và theo dõi kết nối đồng thời.

### Timeout và heartbeat

- [ ] `proxy_read_timeout` phù hợp chu kỳ Ping/heartbeat.
- [ ] `proxy_send_timeout` và `send_timeout` được xem xét riêng theo từng chiều.
- [ ] Backend phát Ping hoặc heartbeat nếu kết nối có thể idle lâu.
- [ ] Có cơ chế phát hiện client chết và dọn session.

### Deploy và khôi phục

- [ ] Backend mới đạt readiness trước khi nhận kết nối.
- [ ] Backend cũ ngừng nhận handshake mới trước khi terminate.
- [ ] Có drain window và chính sách đóng kết nối.
- [ ] Client reconnect với exponential backoff và jitter.
- [ ] Có message ID/sequence hoặc cơ chế resume nếu cần khôi phục dữ liệu.
- [ ] Trạng thái cần thiết được chia sẻ hoặc có thể tái tạo ở backend mới.

### Quan sát

- [ ] Log được status handshake, upstream address và thời lượng kết nối.
- [ ] Metric có số active connection theo backend.
- [ ] Theo dõi close code, reconnect rate, ping RTT và message throughput.
- [ ] Không ghi token, cookie hoặc nội dung riêng tư vào log.

## 17. Kết luận

WebSocket biến reverse proxy thành hệ thống quản lý **kết nối dài**, không chỉ là nơi chuyển tiếp các HTTP request ngắn. Nginx chọn upstream khi handshake; sau khi nhận `101 Switching Protocols`, toàn bộ frame của tunnel tiếp tục tới cùng backend. Vì thế, round robin không đảm bảo số kết nối đang mở cân bằng, còn `least_conn`, shared zone và giới hạn kết nối có thể giúp phân phối handshake mới hợp lý hơn.

Khi triển khai lại upstream, DNS hoặc membership mới không thể di chuyển một WebSocket đã mở. Muốn giảm gián đoạn cần phối hợp readiness, drain, close frame, thời hạn shutdown, reconnect có backoff/jitter và khôi phục trạng thái ở ứng dụng. Graceful reload của Nginx cũng giữ worker cũ cho các kết nối hiện tại cho tới khi chúng kết thúc hoặc hết thời hạn shutdown.

**Một hệ thống WebSocket vận hành tốt cần đo cả số kết nối đang mở lẫn tải message, quản lý vòng đời kết nối và thiết kế reconnect như một phần của giao thức ứng dụng.** Chỉ khi ba phần đó phối hợp với Nginx upstream, việc rollout backend mới có thể diễn ra có kiểm soát mà không phụ thuộc vào giả định rằng kết nối dài sẽ tự chuyển sang máy chủ mới.
