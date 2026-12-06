# Cách đếm kết nối trong HTTP/1.1, HTTP/2 và HTTP/3

## 1. Cùng một client nhưng có thể có nhiều đơn vị đếm

Khi giới hạn lưu lượng tại Nginx, cần xác định chính xác đang giới hạn **số kết nối mạng**, **số request đang được xử lý đồng thời** hay **tốc độ request đến**. Ba đại lượng này liên quan nhưng không giống nhau.

- HTTP/1.1 thường xử lý một request tại một thời điểm trên mỗi TCP connection. Keepalive cho phép tái sử dụng connection cho request tiếp theo.
- HTTP/2 multiplex nhiều request stream đồng thời trên một TCP connection.
- HTTP/3 multiplex nhiều request stream đồng thời trên một QUIC connection chạy trên UDP.
- Nginx HTTP limit_conn có quy tắc riêng: với HTTP/2 và HTTP/3, mỗi request đồng thời được tính như một connection cho mục đích của module này.

Vì vậy, một client dùng HTTP/2 có thể chỉ mở một TCP connection nhưng tiêu thụ nhiều slot limit_conn cùng lúc. Tương tự, một QUIC connection HTTP/3 có thể mang nhiều request đồng thời và mỗi request đó được tính riêng.

~~~mermaid
flowchart TD
    C["Một client"] --> P{"HTTP protocol"}
    P -->|"HTTP/1.1"| H1["Nhiều TCP connections\nhoặc một keepalive connection"]
    P -->|"HTTP/2"| H2["Một TCP connection\nnhiều request streams"]
    P -->|"HTTP/3"| H3["Một QUIC connection\ntrên UDP, nhiều request streams"]
    H1 --> L["Nginx limit_conn"]
    H2 --> L
    H3 --> L
    L --> N["Đếm request đang xử lý\nsau khi đọc đủ request headers"]
~~~

Bài học thuộc chương **Giới hạn lưu lượng** của mô-đun **NETWORK_PROXY_NGINX**. Mô-đun thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt TCP connection, HTTP request và HTTP/2/HTTP/3 stream.
2. Giải thích cách Nginx đếm request trong HTTP/1.1, HTTP/2 và HTTP/3.
3. Hiểu vì sao keepalive nhàn rỗi không đồng nghĩa với một slot limit_conn đang bị chiếm.
4. Cấu hình limit_conn_zone và limit_conn theo IP, virtual host hoặc key phù hợp.
5. Kết hợp giới hạn theo client với giới hạn tổng trên một virtual host.
6. Hiểu tác động của NAT, reverse proxy và RealIP tới key đếm.
7. Phân biệt limit_conn với limit_req, worker_connections và giới hạn stream của HTTP/2/3.
8. Dùng dry-run và log để quan sát trước khi áp dụng giới hạn.
9. Kiểm thử cùng một chính sách bằng HTTP/1.1, HTTP/2 và HTTP/3.
10. Chẩn đoán tình trạng từ chối request, zone cạn bộ nhớ và giới hạn kế thừa.

## 2. Ba khái niệm cần phân biệt

### 2.1. Network connection

Network connection là trạng thái vận chuyển giữa hai endpoint:

- TCP dùng handshake, sequence number, retransmission và byte stream.
- QUIC chạy trên UDP, cung cấp connection và stream ở tầng giao thức QUIC.
- Một connection có thể tồn tại lâu hơn thời gian xử lý một request.
- Một connection có thể nhàn rỗi, đang truyền dữ liệu hoặc bị đóng.

Một socket TCP không tương đương một HTTP request. Một UDP datagram cũng không tương đương một HTTP/3 request.

### 2.2. HTTP request

HTTP request là một đơn vị giao tiếp ứng dụng gồm method, target, headers và có thể có body. Nginx xử lý request theo semantics HTTP và tạo response tương ứng.

Một request có thời gian sống từ lúc Nginx nhận đủ headers và xử lý request cho tới khi hoàn tất. Request có thể vẫn đang chiếm tài nguyên khi Nginx đọc body, chờ upstream hoặc gửi response.

### 2.3. HTTP/2 và HTTP/3 stream

HTTP/2 dùng stream ID để phân biệt nhiều request/response trên cùng một TCP connection. Các stream có thể hoạt động đồng thời và dữ liệu của chúng được multiplex.

HTTP/3 dùng QUIC streams. Một QUIC connection có thể chứa nhiều request streams độc lập. HTTP/3 chạy trên QUIC/UDP; nó không biến mỗi datagram UDP thành một HTTP request.

Đối với Nginx limit_conn, quy tắc quan trọng là **mỗi request đang đồng thời được xử lý trong HTTP/2 hoặc HTTP/3 được tính như một connection riêng**. Đây là cách đếm logic của module giới hạn, không phải số TCP socket hay số QUIC connection ở kernel.

## 3. Nginx limit_conn đếm khi nào?

Module HTTP limit_conn không đếm mọi kết nối ngay từ thời điểm TCP handshake.

Theo tài liệu Nginx, một connection chỉ được tính khi:

1. Server đang xử lý một request trên connection đó.
2. Toàn bộ request header đã được đọc.

Hệ quả:

- TCP connection vừa mở nhưng chưa gửi đủ HTTP headers chưa chiếm slot limit_conn.
- Client gửi headers chậm chưa được tính cho tới khi Nginx đọc đủ header.
- Keepalive connection đang nhàn rỗi, chờ request tiếp theo, không bị tính như một request đang xử lý.
- Khi request hoàn tất, slot đếm tương ứng được giải phóng.
- HTTP/2 và HTTP/3 có nhiều request đồng thời trên cùng connection, mỗi request được tính riêng.
- Request có key rỗng trong limit_conn_zone không được tính.

### 3.1. Vì sao phải đọc đủ request header?

Nginx cần đọc request và đánh giá key trước khi áp dụng giới hạn cho request đó. Vì vậy, limit_conn không phải biện pháp đầy đủ để chống client mở TCP rồi giữ kết nối mà không gửi đủ headers.

Để xử lý các tình huống giữ kết nối quá lâu, cần kết hợp timeout và giới hạn khác:

- **client_header_timeout:** giới hạn thời gian client được phép gửi request header.
- **client_body_timeout:** giới hạn khoảng thời gian giữa các lần đọc body từ client.
- **keepalive_timeout:** kiểm soát thời gian chờ trên keepalive connection.
- **limit_req:** giới hạn tốc độ request theo key.
- Firewall, connection tracking và bảo vệ tầng mạng: kiểm soát lượng kết nối hoặc traffic ở tầng phù hợp.

Các timeout này có semantics riêng; không coi chúng là một deadline tổng cho toàn bộ request.

### 3.2. Request đang chờ upstream vẫn chiếm slot

Một request đã được Nginx nhận đủ headers và đang chờ backend trả response vẫn là request đang được xử lý. Nó tiếp tục chiếm slot limit_conn cho đến khi xử lý xong.

Điều này có ích khi muốn hạn chế số request đồng thời làm backend bận. Nhưng nếu backend chậm, nhiều request có thể giữ slot lâu và client hợp lệ bị từ chối. Khi đó cần kiểm tra upstream latency, timeout và capacity backend thay vì chỉ tăng giới hạn.

## 4. HTTP/1.1: connection thường tương ứng một request đang chạy

### 4.1. Một TCP connection, các request tuần tự

HTTP/1.1 hỗ trợ persistent connection (keepalive). Client có thể gửi request, nhận response rồi dùng lại cùng TCP connection cho request tiếp theo.

~~~text
TCP connection A
    Request 1  ---->
    <---- Response 1
    (keepalive idle)
    Request 2  ---->
    <---- Response 2
    (keepalive idle)
    Request 3  ---->
    <---- Response 3
~~~

HTTP/1.1 không có multiplexing request như HTTP/2/3. Trên một connection thông thường, request được xử lý theo thứ tự; một connection đang xử lý một request sẽ chiếm một slot limit_conn cho key tương ứng.

Sau khi response hoàn tất, connection có thể chuyển sang trạng thái keepalive idle. Slot của request đã xử lý được giải phóng dù TCP connection vẫn được giữ mở.

### 4.2. Nhiều connection đồng thời

Một browser hoặc client có thể mở nhiều TCP connection tới cùng origin:

~~~text
Client IP 198.51.100.25
    TCP A -> Request /image-1.jpg
    TCP B -> Request /image-2.jpg
    TCP C -> Request /api/profile
    TCP D -> Request /api/orders
~~~

Nếu cả bốn request đang được xử lý và cùng dùng key $binary_remote_addr, limit_conn đếm bốn request đồng thời cho IP đó.

Với giới hạn 2, hai request đầu có thể được chấp nhận; request thứ ba và thứ tư bị từ chối khi hai slot vẫn đang được sử dụng.

### 4.3. Keepalive idle không phải request concurrency

Giả sử một client đã mở 6 TCP keepalive connections nhưng không có request nào đang chạy. Các connection đó không tự động chiếm 6 slot limit_conn.

Nếu client gửi một request trên mỗi connection và cả sáu request cùng đang xử lý, khi đó có sáu slot được tính.

Đây là lý do limit_conn không phải công cụ giới hạn tổng số socket mở của một IP. Muốn kiểm soát socket, cần xem xét giới hạn connection ở tầng mạng, cấu hình listener và tài nguyên hệ điều hành.

### 4.4. HTTP/1.1 pipelining

HTTP/1.1 có cơ chế pipelining cho phép client gửi nhiều request mà chưa chờ response trước, nhưng response phải được trả theo thứ tự và Nginx không xử lý chúng như các stream độc lập multiplex đồng thời giống HTTP/2/3.

Không lấy số request đã gửi vào buffer hoặc số request chờ làm số connection độc lập. Với limit_conn, đơn vị đếm vẫn gắn với connection đang có request được xử lý theo semantics của HTTP/1.x.

## 5. HTTP/2: một TCP connection có thể dùng nhiều slot

### 5.1. Multiplexing

HTTP/2 cho phép nhiều request stream đồng thời trên một TCP connection:

~~~text
Một TCP connection
    Stream 1: GET /api/profile      -------->
    Stream 3: GET /api/orders       -------->
    Stream 5: GET /images/logo.png  -------->
    Stream 7: POST /api/checkout   -------->
       Responses có thể xen kẽ theo frame
~~~

Giả sử một client có một TCP connection HTTP/2 và đang gửi 8 request đồng thời. Nginx limit_conn coi mỗi request đồng thời là một connection cho mục đích giới hạn.

Nếu giới hạn theo IP là 5, tối đa 5 request đang xử lý của key đó có thể được chấp nhận tại cùng thời điểm. Những request vượt quá giới hạn sẽ nhận status đã cấu hình, mặc định 503.

### 5.2. Một connection không có nghĩa một slot

| Tình huống | TCP connection | Request đang xử lý | Slot limit_conn |
| --- | ---: | ---: | ---: |
| HTTP/2 idle, không có request | 1 | 0 | 0 |
| HTTP/2 có 1 stream active | 1 | 1 | 1 |
| HTTP/2 có 5 stream active | 1 | 5 | 5 |
| HTTP/2 có 20 stream active | 1 | 20 | 20 |

Bảng giả định tất cả request dùng cùng một key và headers đã được đọc đầy đủ.

### 5.3. Giới hạn stream của HTTP/2 là cơ chế khác

HTTP/2 có giới hạn số stream đồng thời được thương lượng giữa client và server. Đây là giới hạn giao thức trên từng connection.

Nó khác limit_conn:

- Giới hạn stream HTTP/2: giới hạn số stream một connection có thể mở đồng thời.
- limit_conn: giới hạn số request đang được xử lý theo key trong shared memory zone; cùng key có thể trải qua nhiều TCP connections.
- Một client có thể mở nhiều HTTP/2 connections, vì vậy giới hạn stream trên từng connection không tự tạo ra giới hạn tổng theo IP.

Không coi **http2_max_concurrent_streams** là thay thế cho limit_conn. Cần chọn cả hai theo mục tiêu và phiên bản Nginx.

## 6. HTTP/3: một QUIC connection có thể dùng nhiều slot

### 6.1. HTTP/3 chạy trên QUIC/UDP

HTTP/3 dùng QUIC làm transport. QUIC chạy trên UDP nhưng cung cấp connection và stream ở tầng QUIC:

~~~text
Một QUIC connection (UDP)
    QUIC stream 0: GET /api/profile
    QUIC stream 4: GET /api/orders
    QUIC stream 8: GET /assets/app.js
    QUIC stream 12: POST /api/checkout
~~~

Một datagram UDP có thể chứa dữ liệu của một hoặc nhiều QUIC streams tùy packetization. Datagram không phải đơn vị request.

### 6.2. Quy tắc limit_conn với HTTP/3

Nginx áp dụng quy tắc tương tự HTTP/2: mỗi request HTTP/3 đang được xử lý đồng thời được coi là một connection cho mục đích limit_conn.

Ví dụ:

- Một QUIC connection có 12 request streams active.
- Cả 12 request có cùng key IP.
- Giới hạn per-IP là 4.
- Tại thời điểm đó, tối đa 4 request có thể được xử lý đồng thời; request vượt giới hạn bị từ chối.

Đây không phải giới hạn số QUIC connection, số UDP socket hoặc số UDP datagram.

### 6.3. http3_max_concurrent_streams khác limit_conn

Directive **http3_max_concurrent_streams** giới hạn số HTTP/3 request streams đồng thời trong một QUIC connection. Giá trị mặc định trong tài liệu hiện hành là 128.

Hai giới hạn giải quyết hai câu hỏi khác nhau:

| Cơ chế | Phạm vi | Đơn vị |
| --- | --- | --- |
| http3_max_concurrent_streams | Mỗi QUIC connection | Request stream |
| limit_conn theo IP | Tất cả request cùng key trong một Nginx instance | Request đang xử lý |
| limit_conn theo server_name | Tất cả request trong virtual server key | Request đang xử lý |
| Giới hạn UDP/network | Tùy firewall, kernel hoặc network appliance | Packet, flow hoặc transport state |

Một client có thể mở nhiều QUIC connections. Giới hạn stream trên mỗi connection không thay thế giới hạn aggregate theo IP.

### 6.4. Điều kiện hỗ trợ HTTP/3 trong Nginx

Tài liệu Nginx hiện hành ghi nhận ngx_http_v3_module được giới thiệu từ Nginx 1.25.0, hỗ trợ HTTP/3 ở trạng thái experimental và không được build mặc định. Khi build từ source, module cần được bật bằng **--with-http_v3_module** và cần OpenSSL 1.1.1 trở lên hoặc thư viện TLS tương thích được hỗ trợ.

Ví dụ cấu hình khái niệm cho Nginx hỗ trợ HTTP/3:

~~~nginx
server {
    listen 443 ssl;
    listen 443 quic reuseport;

    http3 on;
    http3_max_concurrent_streams 64;

    ssl_certificate     /etc/nginx/tls/site.crt;
    ssl_certificate_key /etc/nginx/tls/site.key;

    add_header Alt-Svc 'h3=":443"; ma=86400' always;
}
~~~

Cần giữ listener TCP/TLS cho HTTP/1.1 và HTTP/2, đồng thời mở UDP/443 cho QUIC. Directive **http2 on** được giới thiệu từ Nginx 1.25.1; các bản cũ có thể dùng tham số http2 trong listen. Kiểm tra tài liệu đúng release và nginx -V trước khi áp dụng.

## 7. Bảng so sánh cách đếm

| Tình huống | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Một transport connection idle | 0 slot nếu không có request đang xử lý | 0 | 0 |
| Một request active | 1 slot | 1 slot | 1 slot |
| Nhiều request active trên một transport connection | Không multiplex như H2/H3; thường xử lý tuần tự | Mỗi request active là 1 slot | Mỗi request active là 1 slot |
| Nhiều transport connections từ cùng IP | Mỗi request active trên mỗi connection được tính | Request active trên tất cả connections được cộng theo key | Request active trên tất cả QUIC connections được cộng theo key |
| Request headers chưa đọc đủ | Chưa được tính | Chưa được tính | Chưa được tính |
| Request hoàn tất, keepalive còn mở | Slot request được giải phóng | Slot request được giải phóng | Slot request được giải phóng |
| Một UDP datagram | Không áp dụng | Không áp dụng | Không phải một request/slot |

**Cách nhớ:** limit_conn là giới hạn số request đang xử lý theo key. Với HTTP/1.1, đơn vị này thường trùng với số connection có request active. Với HTTP/2 và HTTP/3, một connection có thể chứa nhiều request active nên module tính mỗi request riêng.

## 8. Cấu hình limit_conn_zone và limit_conn

### 8.1. Shared memory zone theo client IP

Directive **limit_conn_zone** khai báo key và vùng nhớ chia sẻ để lưu trạng thái đếm. Nó chỉ được đặt trong context **http**.

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=per_ip:10m;
}
~~~

Trong ví dụ:

- $binary_remote_addr là key theo địa chỉ IP nhị phân.
- per_ip là tên shared memory zone.
- 10m là dung lượng vùng nhớ.

Dùng $binary_remote_addr thay cho $remote_addr thường tiết kiệm bộ nhớ vì IPv4 được biểu diễn bằng 4 byte và IPv6 bằng 16 byte.

### 8.2. Áp giới hạn trong server/location

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=per_ip:10m;

    server {
        listen 443 ssl;
        server_name app.example.com;

        limit_conn per_ip 10;
        limit_conn_status 429;

        location / {
            proxy_pass http://app_backend;
        }
    }
}
~~~

Mỗi key IP được phép có tối đa 10 request đang xử lý đồng thời trong phạm vi server/location nhận policy này. Khi vượt quá, Nginx trả status 429 theo cấu hình.

Mặc định **limit_conn_status** là 503. Có thể chọn 429 nếu muốn thể hiện client đang vượt giới hạn concurrency. Lựa chọn status phải phù hợp với API contract, retry behavior, monitoring và cache policy.

### 8.3. Giới hạn theo IP và tổng virtual host

Có thể khai báo nhiều zone và nhiều limit_conn cùng lúc:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=per_ip:10m;
    limit_conn_zone $server_name zone=per_vhost:10m;

    server {
        listen 443 ssl;
        server_name app.example.com;

        limit_conn per_ip 10;
        limit_conn per_vhost 500;
        limit_conn_status 429;
    }
}
~~~

Request phải đồng thời thỏa cả hai giới hạn:

- Không vượt 10 request đang xử lý cho cùng IP.
- Không vượt 500 request đang xử lý cho virtual server key.

Giới hạn per-vhost có thể bảo vệ backend hoặc service khỏi tổng concurrency quá lớn, kể cả khi request đến từ nhiều IP khác nhau.

### 8.4. Giới hạn riêng cho endpoint nặng

Ví dụ endpoint upload có thể tiêu thụ nhiều memory, disk I/O hoặc backend worker hơn request đọc thông thường:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=per_ip:10m;
    limit_conn_zone $server_name zone=per_vhost:10m;

    server {
        server_name files.example.com;

        limit_conn per_ip 12;
        limit_conn per_vhost 300;

        location /upload/ {
            limit_conn per_ip 2;
            limit_conn per_vhost 300;

            client_max_body_size 100m;
            proxy_pass http://upload_backend;
        }
    }
}
~~~

Trong location /upload/, mỗi IP chỉ được có tối đa 2 request upload đang xử lý; toàn virtual host vẫn bị giới hạn tổng 300 request.

**Chú ý kế thừa:** nếu cấp hiện tại có bất kỳ directive limit_conn nào, các directive limit_conn từ cấp trước không được kế thừa. Vì vậy location đã khai báo per_ip phải khai báo lại per_vhost nếu muốn giữ cả hai giới hạn. Đây là một lỗi cấu hình dễ bỏ sót.

## 9. Chọn key đếm: IP, virtual host hay identity?

### 9.1. Key theo IP

~~~nginx
limit_conn_zone $binary_remote_addr zone=per_ip:10m;
~~~

Ưu điểm:

- Dễ triển khai.
- Không cần biết user đã đăng nhập.
- Phù hợp với endpoint public hoặc giới hạn cơ bản.

Giới hạn:

- Nhiều người dùng sau cùng NAT có thể chia sẻ một IP.
- Một người dùng có thể có nhiều địa chỉ IP theo mạng di động/VPN.
- IPv6 privacy address có thể thay đổi.
- Khi Nginx đứng sau proxy, remote address có thể là IP proxy.

Không coi IP là danh tính user. Đây là key theo nguồn mạng mà Nginx đã xác định.

### 9.2. Key theo virtual host

~~~nginx
limit_conn_zone $server_name zone=per_vhost:10m;
~~~

Key này hữu ích để giới hạn tổng concurrency cho một virtual host. Nếu nhiều client khác nhau cùng gọi một server_name, số request active của họ được cộng vào cùng key.

Đây là giới hạn tổng cho mỗi Nginx instance và zone. Nó không tự chia sẻ trạng thái giữa nhiều Nginx node độc lập.

### 9.3. Key theo người dùng đã xác thực

Có thể cần giới hạn theo user hoặc tenant thay vì IP, ví dụ một user không được mở quá 5 tác vụ export cùng lúc.

Key phải có sẵn trước khi Nginx chạy bước kiểm tra limit_conn. Directive limit_conn được xử lý ở preaccess phase, trong khi Basic Auth và nhiều cơ chế xác thực HTTP được xử lý ở access phase. Vì vậy không nên mặc định dùng $remote_user làm key limit_conn: identity có thể chưa được xác thực và biến chưa có giá trị tại thời điểm module đánh giá key.

Một cách triển khai là để một authentication gateway đáng tin cậy xác thực user trước Nginx, xóa header cùng tên do client gửi và ghi lại identity ổn định vào header nội bộ. Chỉ cho gateway đó truy cập listener Nginx:

~~~nginx
limit_conn_zone $http_x_verified_subject zone=per_user:10m;

server {
    location /export/ {
        limit_conn per_user 5;
        proxy_pass http://export_backend;
    }
}
~~~

Header X-Verified-Subject chỉ đáng tin nếu gateway luôn ghi đè giá trị từ client và Nginx không thể bị gọi trực tiếp từ nguồn khác. Các request không có identity có thể có key rỗng và không được đếm. Hãy quyết định rõ cách xử lý anonymous request, user chưa xác thực và request không có key. Nếu không có identity đáng tin trước preaccess phase, hãy thực hiện quota theo user ở gateway hoặc application sau khi xác thực.

Không dùng raw bearer token, password, session cookie hoặc API secret làm key. Chúng là credential nhạy cảm, có thể có cardinality cao và thay đổi thường xuyên. Nếu cần per-user/per-tenant limit, hãy cung cấp một identity variable ổn định từ authentication layer đã tin cậy, hoặc dùng API gateway/application có khả năng quản lý policy đó.

### 9.4. Reverse proxy và RealIP

Nếu Nginx đứng sau load balancer, $remote_addr có thể là địa chỉ load balancer. Khi đó mọi client đi qua một proxy có thể bị tính chung vào một key.

Chỉ tin forwarded address từ proxy thực sự được quản lý:

~~~nginx
http {
    set_real_ip_from 10.20.0.0/16;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    limit_conn_zone $binary_remote_addr zone=per_client:10m;
}
~~~

CIDR ở ví dụ chỉ là minh họa. Dùng dải IP chính xác của CDN/load balancer; firewall cũng cần chặn đường truy cập trực tiếp có thể giả header.

Nếu trust list quá rộng, client có thể giả địa chỉ để né giới hạn hoặc làm người khác bị giới hạn nhầm. Nếu không cấu hình RealIP, hãy hiểu rằng limit_conn đang đếm theo peer mà Nginx trực tiếp nhìn thấy.

### 9.5. NAT và fairness

Một công ty, trường học hoặc nhà mạng có thể đưa hàng trăm người dùng ra Internet qua một địa chỉ NAT. Với key theo IP, họ dùng chung một quota.

Ví dụ:

- Per-IP limit là 10.
- 20 người dùng cùng NAT đồng thời tải file.
- Tổng request active vượt 10.
- Một số người dùng hợp lệ bị từ chối dù từng người chỉ mở một request.

Cách xử lý tùy yêu cầu:

- Tăng limit phù hợp với nhóm NAT.
- Kết hợp per-IP và per-user identity đã xác thực.
- Dùng per-vhost limit để giữ tổng backend capacity.
- Tách endpoint nặng khỏi endpoint đọc thông thường.
- Dùng gateway/application cho quota theo tenant hoặc subscription.

Không đặt giới hạn IP quá thấp mà chưa quan sát phân bố client và NAT.

## 10. limit_conn khác limit_req như thế nào?

Hai module thường được dùng cùng nhau nhưng đo hai đại lượng khác nhau.

| Cơ chế | Đo gì? | Ví dụ mục tiêu |
| --- | --- | --- |
| limit_conn | Số request đang xử lý đồng thời theo key | Một IP không có quá 10 tác vụ đang chạy |
| limit_req | Tốc độ request đến theo thời gian theo key | Một IP trung bình không gửi quá 5 request/giây |
| worker_connections | Số connection mà một worker có thể mở | Giới hạn tài nguyên socket của worker |
| http2_max_concurrent_streams | Số HTTP/2 streams đồng thời trên một connection | Giới hạn multiplexing mỗi H2 connection |
| http3_max_concurrent_streams | Số HTTP/3 request streams đồng thời trên một QUIC connection | Giới hạn multiplexing mỗi H3 connection |
| Network firewall/conntrack | Connection hoặc packet theo cơ chế tầng mạng | Giảm số kết nối nguồn hoặc traffic bất thường |

### 10.1. Ví dụ limit_req

~~~nginx
http {
    limit_req_zone $binary_remote_addr zone=req_per_ip:10m rate=5r/s;

    server {
        location /api/ {
            limit_req zone=req_per_ip burst=10 nodelay;
            proxy_pass http://api_backend;
        }
    }
}
~~~

limit_req dùng thuật toán leaky bucket để giới hạn tốc độ request. Nó xử lý tần suất request đến, không phải số request đang đồng thời chờ backend.

Một client có thể gửi 5 request/giây nhưng mỗi request mất 10 giây mới hoàn tất, tạo nhiều request active. Ngược lại, một client có thể gửi một đợt burst nhanh rồi không gửi gì nữa. Do đó concurrency và rate cần được thiết kế riêng.

### 10.2. Kết hợp cả hai

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=per_ip:10m;
    limit_req_zone $binary_remote_addr zone=req_rate:10m rate=5r/s;

    server {
        location /api/ {
            limit_conn per_ip 20;
            limit_req zone=req_rate burst=10 nodelay;
            proxy_pass http://api_backend;
        }
    }
}
~~~

Ví dụ giới hạn:

- Tốc độ trung bình theo key là 5 request/giây.
- Cho phép burst theo policy limit_req.
- Không quá 20 request đang xử lý đồng thời.

Giá trị thực tế phải dựa trên latency backend, workload và nhu cầu của client. Không copy con số mẫu vào production.

## 11. limit_conn khác worker_connections và keepalive

### 11.1. worker_connections

Directive worker_connections giới hạn số connection mà mỗi worker có thể mở. Nó tính cả client connections và upstream connections, cùng các connection khác mà worker quản lý.

Đây là giới hạn tài nguyên process/socket. Nó không phải quota request theo IP.

Một HTTP/2 TCP connection có thể mang nhiều request streams nhưng vẫn là một transport connection ở tầng mạng. limit_conn đếm từng request đồng thời cho mục đích module; không được lấy số slot limit_conn để suy ra số socket hoặc file descriptor.

### 11.2. keepalive_timeout và keepalive_requests

- **keepalive_timeout** kiểm soát thời gian chờ trên connection keepalive.
- **keepalive_requests** giới hạn số request được phục vụ qua một keepalive connection trước khi đóng connection.
- **limit_conn** giới hạn số request đang xử lý đồng thời theo key.

Giảm keepalive_timeout không phải cách tương đương để giới hạn request concurrency. Tăng keepalive_requests cũng không làm tăng giới hạn đồng thời.

### 11.3. Backend keepalive

Một HTTP proxy có thể giữ connection idle tới upstream để tái sử dụng. Các connection idle tới backend không phải request client đang xử lý và không nên được diễn giải thành slot limit_conn theo IP client.

Hãy theo dõi riêng:

- Client active requests.
- Client keepalive connections.
- Upstream active connections.
- Upstream idle keepalive pool.
- Worker connection slots.
- Backend connection pool.

Mỗi metric trả lời một câu hỏi vận hành khác nhau.

## 12. Shared memory zone và kế thừa cấu hình

### 12.1. Zone lưu trạng thái theo key

Ví dụ:

~~~nginx
limit_conn_zone $binary_remote_addr zone=per_ip:10m;
~~~

Nginx lưu trạng thái đếm trong shared memory zone để các worker trong cùng instance nhìn thấy chung. Zone không tự chia sẻ trạng thái giữa hai máy Nginx độc lập.

Nếu có 4 Nginx replicas và mỗi replica đặt per-IP limit là 10, một client phân phối request tới cả 4 replicas có thể có tổng concurrency lớn hơn 10 trên toàn cụm. Muốn giới hạn global cluster cần một lớp có state phân tán hoặc enforcement chung ở gateway/load balancer.

### 12.2. Dung lượng zone

Zone phải đủ lớn cho số key đồng thời. Theo tài liệu Nginx, trên nền tảng 64-bit, mỗi trạng thái key sử dụng khoảng 64 byte; 1 MB zone giữ được xấp xỉ 16 nghìn trạng thái trước khi tính đến overhead và phân mảnh.

Nếu zone hết chỗ, Nginx không thể lưu trạng thái mới và các request mới có thể nhận lỗi. Hãy theo dõi error log, số key ước lượng và số client/identity thực tế.

### 12.3. Key rỗng

Request có key rỗng không được ghi nhận. Điều này có thể xảy ra khi dùng một biến identity không có giá trị cho anonymous request hoặc khi chọn biến chỉ được thiết lập ở phase chạy sau limit_conn. Đảm bảo key đã có giá trị tại thời điểm limit_conn đánh giá request.

### 12.4. Kế thừa limit_conn

Các directive limit_conn ở cấp cha được kế thừa nếu và chỉ nếu cấp hiện tại không có directive limit_conn nào.

Ví dụ:

~~~nginx
server {
    limit_conn per_ip 10;
    limit_conn per_vhost 500;

    location /upload/ {
        limit_conn per_ip 2;
    }
}
~~~

Trong location /upload/, khi khai báo limit_conn riêng, các directive limit_conn ở server không tự được kế thừa. Vì vậy per_vhost 500 bị mất ở location này.

Cách viết rõ ràng:

~~~nginx
location /upload/ {
    limit_conn per_ip 2;
    limit_conn per_vhost 500;
}
~~~

Đây là khác biệt về inheritance cần kiểm tra khi chia policy giữa server và location.

## 13. Dry-run, status và logging

### 13.1. Dry-run trước khi enforce

Directive **limit_conn_dry_run on** cho phép quan sát request vượt giới hạn mà không từ chối request. Directive xuất hiện từ Nginx 1.17.6.

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=per_ip:10m;

    server {
        limit_conn per_ip 10;
        limit_conn_dry_run on;
    }
}
~~~

Trong dry-run:

- Nginx vẫn đếm số request.
- Request vượt giới hạn được ghi nhận.
- Request không bị từ chối bởi limit_conn.
- Có thể đánh giá tác động lên người dùng trước khi enforce.

Dry-run không phải trạng thái giới hạn đang hoạt động. Khi kết thúc quan sát, cần chủ động chuyển về off để enforce nếu policy yêu cầu.

### 13.2. limit_conn_status

Mặc định khi vượt giới hạn, Nginx trả **503 Service Temporarily Unavailable**.

Có thể cấu hình:

~~~nginx
limit_conn_status 429;
~~~

429 phù hợp khi muốn biểu thị client đang vượt giới hạn request/concurrency. 503 có thể phù hợp khi biểu diễn service tạm thời không thể nhận thêm tải. Hãy thống nhất semantics với client và monitoring.

### 13.3. $limit_conn_status

Biến **$limit_conn_status** ghi trạng thái kiểm tra:

- PASSED: request không vượt giới hạn.
- REJECTED: request bị giới hạn.
- REJECTED_DRY_RUN: request vượt ngưỡng trong dry-run nhưng vẫn được xử lý.

Ví dụ:

~~~nginx
http {
    log_format concurrency
        '$time_iso8601 client=$remote_addr '
        'request="$request" status=$status '
        'limit_conn=$limit_conn_status '
        'request_time=$request_time';

    access_log /var/log/nginx/concurrency.log concurrency;
}
~~~

Log giúp xác định request nào bị từ chối, key nào đang dùng và tình trạng có tăng sau một đợt rollout hay không. Không log token hoặc cookie nhạy cảm chỉ để nhận diện client.

## 14. HTTP/2 và HTTP/3 configuration: giới hạn trên nhiều stream

Ví dụ cấu hình policy per-IP:

~~~nginx
http {
    limit_conn_zone $binary_remote_addr zone=per_ip:10m;
    limit_conn_zone $server_name zone=per_vhost:10m;

    server {
        listen 443 ssl;
        server_name app.example.com;

        # Với Nginx mới, HTTP/2 có thể bật bằng http2 on;
        # phiên bản cũ có thể dùng listen 443 ssl http2;
        http2 on;

        # HTTP/3 chỉ dùng nếu binary có ngx_http_v3_module.
        listen 443 quic reuseport;
        http3 on;
        http3_max_concurrent_streams 64;

        ssl_certificate     /etc/nginx/tls/app.crt;
        ssl_certificate_key /etc/nginx/tls/app.key;

        limit_conn per_ip 12;
        limit_conn per_vhost 1000;
        limit_conn_status 429;

        location /api/ {
            proxy_pass http://api_backend;
        }
    }
}
~~~

Ví dụ minh họa policy; kiểm tra phiên bản Nginx và build options trước khi dùng các directive HTTP/2/HTTP/3. HTTP/3 module không được build mặc định trong Nginx source và tài liệu hiện hành mô tả hỗ trợ này là experimental.

### 14.1. Đọc đúng ba giới hạn

Trong ví dụ:

- http3_max_concurrent_streams 64: tối đa 64 request streams đồng thời trên một QUIC connection.
- limit_conn per_ip 12: tối đa 12 request đang xử lý cho cùng IP key trên Nginx instance.
- limit_conn per_vhost 1000: tối đa 1000 request đang xử lý cho key virtual host.

Nếu một client mở nhiều QUIC connections, tổng request active từ IP đó vẫn bị per_ip limit kiểm soát. Nếu 100 clients cùng truy cập, tổng request active trên virtual host vẫn bị per_vhost limit kiểm soát.

### 14.2. HTTP/2 syntax theo phiên bản

Một số bản Nginx cũ bật HTTP/2 bằng tham số listen:

~~~nginx
listen 443 ssl http2;
~~~

Các bản mới hỗ trợ directive riêng:

~~~nginx
listen 443 ssl;
http2 on;
~~~

Không khai báo cả hai kiểu một cách máy móc. Kiểm tra release note và tài liệu đúng version để tránh warning hoặc directive không được hỗ trợ.

## 15. Lab: quan sát limit_conn bằng HTTP/1.1, HTTP/2 và HTTP/3

Lab tạo backend Node.js có response chậm để nhiều request cùng tồn tại trong trạng thái active. Nginx giới hạn 2 request đồng thời theo client IP. Người học quan sát sự khác nhau giữa nhiều TCP connections HTTP/1.1 và multiplexed streams HTTP/2/3.

**Điều kiện:** Linux lab hoặc container có Nginx, Node.js, OpenSSL, curl, h2load; để kiểm tra HTTP/3 cần Nginx build có HTTP/3 module và h2load build hỗ trợ HTTP/3. Các cổng 18090, 18091 và 18443 chưa bị chiếm. Chỉ chạy trên loopback hoặc mạng lab riêng, không dùng load generator này với máy chủ public.

### 15.1. Tạo thư mục lab

~~~bash
mkdir -p /tmp/nginx-limit-conn-lab/conf
mkdir -p /tmp/nginx-limit-conn-lab/certs
mkdir -p /tmp/nginx-limit-conn-lab/logs
~~~

### 15.2. Tạo Node.js backend phản hồi chậm

Tạo file **server.js**:

~~~javascript
const http = require("node:http");
const { URL } = require("node:url");

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://localhost");

  if (url.pathname !== "/slow") {
    res.writeHead(404, { "Content-Type": "text/plain" });
    res.end("not found\n");
    return;
  }

  const delay = Math.min(Number(url.searchParams.get("ms") || 4000), 10000);

  setTimeout(() => {
    res.writeHead(200, { "Content-Type": "text/plain" });
    res.end("completed after " + delay + " ms\n");
  }, delay);
});

server.listen(18091, "127.0.0.1", () => {
  console.log("slow backend listening on 127.0.0.1:18091");
});
~~~

Chạy:

~~~bash
cd /tmp/nginx-limit-conn-lab
node server.js
~~~

Mỗi request /slow giữ trạng thái active khoảng 4 giây trước khi response hoàn tất.

### 15.3. Tạo certificate lab

~~~bash
openssl req -x509 -newkey rsa:2048 -nodes -days 1 \
  -keyout certs/lab.key \
  -out certs/lab.crt \
  -subj "/CN=localhost" \
  -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"
~~~

Certificate tự ký chỉ dùng cho lab. Client benchmark có thể cần bỏ qua kiểm tra trust của certificate. Không dùng private key lab cho production.

### 15.4. Tạo nginx.conf độc lập

Tạo file **/tmp/nginx-limit-conn-lab/conf/nginx.conf**:

~~~nginx
worker_processes 1;
pid logs/nginx.pid;
error_log logs/error.log notice;

events {
    worker_connections 1024;
}

http {
    limit_conn_zone $binary_remote_addr zone=per_ip:10m;
    limit_conn_zone $server_name zone=per_vhost:10m;

    log_format limit_test
        '$time_iso8601 client=$remote_addr '
        'protocol=$server_protocol request="$request" '
        'status=$status limit_conn=$limit_conn_status '
        'request_time=$request_time';

    upstream slow_backend {
        server 127.0.0.1:18091;
    }

    # HTTP/1.1 listener.
    server {
        listen 127.0.0.1:18090;
        server_name localhost;

        access_log logs/http1.log limit_test;

        limit_conn per_ip 2;
        limit_conn per_vhost 100;
        limit_conn_status 429;

        location / {
            proxy_pass http://slow_backend;
        }
    }

    # HTTP/2 listener. Nginx mới dùng http2 on;
    # phiên bản cũ có thể cần listen ... ssl http2.
    server {
        listen 127.0.0.1:18443 ssl;
        http2 on;
        server_name localhost;

        ssl_certificate certs/lab.crt;
        ssl_certificate_key certs/lab.key;

        access_log logs/http2.log limit_test;

        limit_conn per_ip 2;
        limit_conn per_vhost 100;
        limit_conn_status 429;

        location / {
            proxy_pass http://slow_backend;
        }
    }
}
~~~

Cấu hình HTTP/2 dùng cú pháp hiện hành của directive http2. Nếu Nginx lab cũ hơn, thay bằng cú pháp listen tương ứng theo release. Không đặt block server này bên ngoài context http trong file cấu hình đầy đủ.

### 15.5. Kiểm tra và khởi động Nginx lab

~~~bash
nginx -p /tmp/nginx-limit-conn-lab/ -c conf/nginx.conf -t
nginx -p /tmp/nginx-limit-conn-lab/ -c conf/nginx.conf
ss -lntp
~~~

Xác nhận:

- Nginx HTTP/1.1 nghe 127.0.0.1:18090.
- Nginx TLS/HTTP/2 nghe 127.0.0.1:18443.
- Node backend nghe 127.0.0.1:18091.

### 15.6. Thử HTTP/1.1 với nhiều connection

~~~bash
seq 1 8 | xargs -P8 -I{} curl --http1.1 -sS -o /dev/null \
  -w '%{http_code}\n' \
  'http://127.0.0.1:18090/slow?ms=4000'
~~~

Mỗi tiến trình curl tạo một request HTTP/1.1 riêng. Với 8 request bắt đầu gần nhau và mỗi request mất 4 giây, dự kiến hai request đầu được xử lý, các request vượt giới hạn trong lúc hai slot đang bận nhận 429.

Kết quả có thể khác nếu các request không bắt đầu cùng thời điểm hoặc backend trả response trước khi tất cả request còn lại tới Nginx. Lặp lại test và quan sát log.

### 15.7. Thử HTTP/2 với một client và nhiều stream

~~~bash
h2load -n 8 -c 1 -m 8 -t 1 --insecure https://127.0.0.1:18443/slow?ms=4000
~~~

Ý nghĩa:

- -n 8: tổng cộng 8 request.
- -c 1: một client/session.
- -m 8: tối đa 8 stream đồng thời trên session.
- -t 1: một thread tạo tải.
- --insecure: bỏ qua xác minh certificate tự ký trong lab.

Với một HTTP/2 session và 8 request streams đồng thời, Nginx limit_conn vẫn tính các request riêng biệt. Giới hạn 2 theo IP sẽ chỉ cho phép tối đa hai request active cùng key tại một thời điểm; các request vượt ngưỡng nhận status đã cấu hình.

Nếu h2load build hoặc phiên bản không hỗ trợ một option, xem h2load --help và dùng cú pháp phù hợp. Kiểm tra log Nginx để xác nhận protocol và kết quả limit_conn.

### 15.8. Bật HTTP/3 tùy chọn

Chỉ thực hiện bước này nếu Nginx được build với ngx_http_v3_module và h2load hỗ trợ HTTP/3.

Thêm listener QUIC vào server HTTP/2 lab:

~~~nginx
listen 127.0.0.1:18443 quic reuseport;
http3 on;
http3_max_concurrent_streams 32;
add_header Alt-Svc 'h3=":18443"; ma=3600' always;
~~~

Nginx cần listener UDP cho QUIC cùng listener TCP/TLS. Kiểm tra firewall lab cho phép UDP trên cổng 18443. Sau khi sửa:

~~~bash
nginx -p /tmp/nginx-limit-conn-lab/ -c conf/nginx.conf -t
nginx -p /tmp/nginx-limit-conn-lab/ -c conf/nginx.conf -s reload
~~~

Chạy:

~~~bash
h2load --h3 -n 8 -c 1 -m 8 -t 1 --insecure https://127.0.0.1:18443/slow?ms=4000
~~~

Nếu Nginx hoặc h2load không hỗ trợ HTTP/3, bỏ qua phần này và ghi rõ môi trường không có H3. Không kết luận từ test HTTP/2 thay cho HTTP/3.

### 15.9. Đọc log

~~~bash
cat /tmp/nginx-limit-conn-lab/logs/http1.log
cat /tmp/nginx-limit-conn-lab/logs/http2.log
~~~

Quan sát:

- $server_protocol cho biết HTTP/1.1 hoặc HTTP/2.
- $status cho biết response code.
- $limit_conn_status cho biết PASSED, REJECTED hoặc trạng thái dry-run.
- request_time cho biết thời gian request.
- Với HTTP/3, bổ sung access log riêng hoặc log_format có $http3 để xác nhận protocol đã thương lượng.

### 15.10. So sánh kết quả

| Test | Transport session | Request concurrency | Cách limit_conn tính |
| --- | --- | ---: | --- |
| HTTP/1.1, 8 curl song song | Thường 8 TCP connections | Tối đa 8 | Mỗi request active chiếm một slot |
| HTTP/2, h2load -c 1 -m 8 | 1 TCP connection | Tối đa 8 streams | Mỗi request active chiếm một slot |
| HTTP/3, h2load --h3 -c 1 -m 8 | 1 QUIC connection | Tối đa 8 streams | Mỗi request active chiếm một slot |

Cả ba test đều dùng key IP giống nhau và limit 2. Điểm khác biệt là HTTP/2 và HTTP/3 có thể tạo nhiều request active trên một transport connection.

### 15.11. Thử dry-run

Trước khi enforce, thêm vào server lab:

~~~nginx
limit_conn_dry_run on;
~~~

Kiểm tra và reload, rồi chạy lại các test. Các request vượt ngưỡng vẫn được xử lý nhưng log có thể ghi trạng thái **REJECTED_DRY_RUN**.

Sau khi đánh giá, bỏ dry-run nếu muốn thực sự giới hạn. Không để dry-run on trong production rồi nghĩ rằng request đã bị từ chối.

### 15.12. Dọn dẹp

~~~bash
nginx -p /tmp/nginx-limit-conn-lab/ -c conf/nginx.conf -s quit
~~~

Sau khi xác nhận Nginx lab đã dừng:

- Dừng Node.js backend.
- Xóa thư mục /tmp/nginx-limit-conn-lab theo chính sách máy lab.
- Kiểm tra không còn listener 18090, 18091 hoặc 18443 TCP/UDP.
- Không gửi lệnh stop tới Nginx production.

## 16. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| HTTP/2 chỉ có một TCP connection nhưng nhận 429 | Nhiều request streams đồng thời được tính riêng | Kiểm tra limit_conn key và active streams |
| HTTP/3 một QUIC connection vẫn vượt per-IP limit | Mỗi request stream đồng thời là một slot | Đọc log và biến $http3 |
| Keepalive idle vẫn tưởng như chiếm quota | Nhầm socket count với request concurrency | Kiểm tra request active, không chỉ ss |
| Người dùng sau NAT bị từ chối cùng lúc | Nhiều user chia sẻ một IP key | Kiểm tra remote_addr, NAT và phân bố client |
| Tất cả client bị tính là load balancer | Chưa cấu hình RealIP hoặc trust chain sai | Kiểm tra set_real_ip_from và real_ip_header |
| Request không bị giới hạn dù key đã cấu hình | Key rỗng, directive không ở context đúng hoặc request chưa đọc đủ headers | Kiểm tra key, location và log |
| Location có giới hạn nhưng bỏ mất per-vhost limit | Có limit_conn ở location nên không kế thừa các limit_conn cấp cha | Khai báo lại tất cả limit_conn cần giữ |
| Dry-run không trả 429 | Dry-run chỉ quan sát, không enforce | Kiểm tra limit_conn_dry_run |
| Request bị 503 thay vì 429 | limit_conn_status chưa được đặt | Kiểm tra status mặc định và server/location |
| Request bị từ chối dù IP khác nhau | Có thêm giới hạn per-vhost hoặc key dùng chung | Kiểm tra tất cả limit_conn directives |
| Một Nginx replica không biết tải ở replica khác | Shared memory zone chỉ chia sẻ trong cùng instance | Dùng global limiter hoặc policy tại gateway |
| Zone đầy và request mới gặp lỗi | Shared memory không đủ key state | Ước lượng cardinality, tăng zone hoặc đổi key |
| Request headers chậm không bị limit_conn bắt | Chưa đọc đủ headers nên chưa tính | Dùng client_header_timeout và bảo vệ tầng mạng |
| Request body upload chậm giữ slot lâu | Request vẫn đang xử lý sau khi headers đã đọc | Kiểm tra client_body_timeout, body size và upload policy |
| limit_conn không chặn request rate cao | Đây là giới hạn concurrency | Dùng thêm limit_req |
| Tăng worker_connections nhưng vẫn bị 429 | worker_connections không điều khiển limit_conn policy | Kiểm tra zone và key limit |
| HTTP/3 test không kết nối | Thiếu module, UDP listener, certificate hoặc client H3 | Kiểm tra nginx -V, UDP port và h2load build |
| HTTP/2 config báo directive không hợp lệ | Cú pháp không phù hợp phiên bản | Kiểm tra version và listen/http2 syntax |

### 16.1. Quy trình chẩn đoán

1. Xác nhận protocol đang được thương lượng: HTTP/1.1, HTTP/2 hay HTTP/3.
2. Xác định key của limit_conn_zone.
3. Xác định socket peer và client IP sau RealIP.
4. Kiểm tra toàn bộ limit_conn ở http, server và location.
5. Kiểm tra key có rỗng hay không.
6. Xác nhận request headers đã được đọc đầy đủ.
7. Kiểm tra limit_conn_status và limit_conn_dry_run.
8. Đọc $limit_conn_status trong access log.
9. Đối chiếu thời gian request và upstream latency.
10. Kiểm tra shared memory zone có đủ capacity.
11. Nếu có nhiều Nginx replicas, tính tổng concurrency có thể phân tán qua các instance.
12. Kiểm tra client NAT, proxy chain và retry behavior.

## 17. Checklist thiết kế

### Định nghĩa đơn vị đếm

1. Xác định cần giới hạn transport connections hay request concurrency.
2. Với HTTP/1.1, tính tới nhiều TCP connections và keepalive reuse.
3. Với HTTP/2, nhớ mỗi concurrent request stream là một slot limit_conn.
4. Với HTTP/3, nhớ mỗi concurrent request stream là một slot limit_conn.
5. Không đếm UDP datagram hoặc QUIC connection như một HTTP request.
6. Không tính keepalive idle thành request active.
7. Nhớ request chỉ được tính sau khi đọc đủ request headers.

### Chọn key và quota

8. Chọn per-IP, per-vhost hay identity key theo mục tiêu.
9. Đánh giá ảnh hưởng NAT, VPN, CDN và proxy.
10. Chỉ dùng RealIP với trusted proxy CIDR chính xác.
11. Không dùng raw token/password/cookie làm key.
12. Kết hợp per-IP và per-vhost nếu cần bảo vệ cả client lẫn backend tổng thể.
13. Kiểm tra zone size và số key dự kiến.
14. Nhớ zone không chia sẻ giữa các Nginx instances độc lập.

### Cấu hình và vận hành

15. Đặt limit_conn_zone trong http context.
16. Đặt limit_conn ở server/location phù hợp.
17. Khi location có limit_conn riêng, khai báo lại mọi giới hạn cấp cha cần giữ.
18. Chọn limit_conn_status phù hợp, mặc định là 503.
19. Dùng dry-run trước khi enforce nếu chưa rõ traffic baseline.
20. Ghi $limit_conn_status trong log.
21. Dùng limit_req riêng nếu cần giới hạn request rate.
22. Dùng timeout phù hợp để xử lý slow headers/body và request kéo dài.
23. Phân biệt limit_conn với worker_connections và protocol stream limits.

### Kiểm thử

24. Test HTTP/1.1 nhiều connection song song.
25. Test HTTP/2 một connection nhiều streams.
26. Test HTTP/3 một QUIC connection nhiều streams nếu môi trường hỗ trợ.
27. Test request hoàn tất và keepalive idle.
28. Test nhiều client sau cùng NAT.
29. Test RealIP với trusted proxy và request giả header.
30. Test dry-run và enforce.
31. Test nhiều Nginx replicas để xác định phạm vi quota.
32. Chạy nginx -t trước reload và theo dõi log sau rollout.

~~~mermaid
flowchart TD
    A["Chọn chính sách giới hạn"] --> B{"Muốn giới hạn gì?"}
    B -->|"Số request đang chạy"| C["limit_conn"]
    B -->|"Tốc độ request"| D["limit_req"]
    B -->|"Số socket/process"| E["worker_connections / OS"]
    C --> F["Chọn key và shared zone"]
    F --> G["Xác định protocol HTTP/1.1, H2, H3"]
    G --> H["Dry-run và ghi log"]
    H --> I{"Có từ chối nhầm?"}
    I -->|"Có"| J["Điều chỉnh key/quota/NAT"]
    I -->|"Không"| K["Enforce và giám sát"]
~~~

## 18. Câu hỏi tự kiểm tra

**Câu 1.** limit_conn đếm TCP connection ngay khi handshake hoàn tất không?

**Câu 2.** Điều kiện nào khiến một connection được tính bởi HTTP limit_conn?

**Câu 3.** Vì sao keepalive connection đang idle không chiếm slot limit_conn?

**Câu 4.** Trong HTTP/1.1, một connection keepalive tái sử dụng cho nhiều request tuần tự được đếm thế nào?

**Câu 5.** HTTP/2 multiplexing làm thay đổi cách đếm limit_conn ra sao?

**Câu 6.** Một HTTP/2 TCP connection có 8 request streams active. Có bao nhiêu slot limit_conn nếu tất cả cùng key?

**Câu 7.** HTTP/3 chạy trên transport nào và có đơn vị multiplexing nào?

**Câu 8.** Vì sao một QUIC connection có nhiều streams vẫn có thể vượt limit_conn?

**Câu 9.** UDP datagram có phải một request HTTP/3 không?

**Câu 10.** http3_max_concurrent_streams khác limit_conn thế nào?

**Câu 11.** limit_conn_zone đặt trong context nào?

**Câu 12.** Vì sao dùng $binary_remote_addr thay cho $remote_addr?

**Câu 13.** Có thể đặt nhiều limit_conn directives cho cùng request không?

**Câu 14.** Khi location khai báo limit_conn riêng, các giới hạn từ server có được kế thừa không?

**Câu 15.** limit_conn_status mặc định là gì?

**Câu 16.** limit_conn_dry_run on có từ chối request vượt ngưỡng không?

**Câu 17.** $limit_conn_status có những trạng thái nào?

**Câu 18.** Vì sao nhiều người dùng sau NAT có thể bị giới hạn chung?

**Câu 19.** Khi Nginx đứng sau load balancer, cần cấu hình gì để đếm theo client IP đúng?

**Câu 20.** Vì sao không dùng raw bearer token làm key limit_conn?

**Câu 21.** limit_conn khác limit_req thế nào?

**Câu 22.** worker_connections khác limit_conn thế nào?

**Câu 23.** Một shared memory zone có chia sẻ trạng thái giữa nhiều Nginx replicas không?

**Câu 24.** Vì sao slow request headers chưa được limit_conn tính?

**Câu 25.** Nếu backend chậm, request đang chờ upstream có còn chiếm slot không?

### Đáp án tham khảo

1. Không. Nó chỉ được tính khi có request đang xử lý và toàn bộ request header đã được đọc.
2. Server đang xử lý request và đã đọc đầy đủ headers.
3. Vì không có request đang được xử lý trên connection đó.
4. Một request active chiếm một slot; sau khi hoàn tất, slot được giải phóng dù TCP keepalive vẫn mở.
5. Mỗi concurrent request stream được coi là một connection riêng cho mục đích limit_conn.
6. Tám slot, nếu cả tám request đang được xử lý và cùng key.
7. HTTP/3 chạy trên QUIC/UDP và multiplex các request streams.
8. Vì module đếm từng request active, không chỉ một QUIC transport connection.
9. Không. Datagram là packet ở tầng UDP/QUIC, không phải đơn vị HTTP request.
10. http3_max_concurrent_streams giới hạn stream trên một QUIC connection; limit_conn giới hạn request active theo key trên Nginx instance.
11. http context.
12. Địa chỉ nhị phân có kích thước cố định 4 byte cho IPv4 và 16 byte cho IPv6, tiết kiệm zone memory.
13. Có. Có thể đồng thời giới hạn theo IP và theo virtual host.
14. Không, nếu location có bất kỳ limit_conn riêng thì các limit_conn cấp cha không được kế thừa.
15. 503.
16. Không. Nó ghi nhận trạng thái vượt ngưỡng nhưng vẫn cho request đi tiếp.
17. PASSED, REJECTED và REJECTED_DRY_RUN.
18. Nhiều user chia sẻ cùng một địa chỉ IP nguồn nên dùng chung key.
19. Cấu hình RealIP chỉ tin các proxy thực sự được quản lý, ví dụ set_real_ip_from và real_ip_header, đồng thời giới hạn đường truy cập tới origin.
20. Token là credential nhạy cảm, có cardinality cao và thay đổi; nên dùng identity ổn định đã xác thực.
21. limit_conn giới hạn số request đang chạy đồng thời; limit_req giới hạn tốc độ request đến.
22. worker_connections giới hạn số connection/socket mà worker mở; limit_conn đếm request active theo key.
23. Không. Shared memory zone chỉ chia sẻ giữa workers trong cùng một Nginx instance.
24. Vì module chỉ tính sau khi đọc đủ request headers; dùng client_header_timeout và bảo vệ tầng mạng cho trường hợp này.
25. Có. Request vẫn đang xử lý nên tiếp tục chiếm slot tới khi hoàn tất.

## 19. Tài liệu tham khảo

- [Nginx HTTP Limit Conn Module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html) — điều kiện đếm, HTTP/2/HTTP/3 semantics, zone, dry-run, status và biến limit_conn_status.
- [Nginx HTTP Limit Req Module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html) — giới hạn request rate bằng leaky bucket.
- [Nginx HTTP/2 Module](https://nginx.org/en/docs/http/ngx_http_v2_module.html) — HTTP/2 và giới hạn stream đồng thời.
- [Nginx HTTP/3 Module](https://nginx.org/en/docs/http/ngx_http_v3_module.html) — QUIC, HTTP/3, http3_max_concurrent_streams và điều kiện build.
- [Nginx HTTP RealIP Module](https://nginx.org/en/docs/http/ngx_http_realip_module.html) — xác định client address qua trusted proxy.
- [Nginx Core Module](https://nginx.org/en/docs/ngx_core_module.html) — worker_connections và giới hạn process/connection.
- [nghttp2 h2load documentation](https://nghttp2.org/documentation/h2load.1.html) — tạo tải với một client và nhiều concurrent streams; HTTP/3 khi công cụ được build hỗ trợ.

**Kết luận:** Nginx limit_conn giới hạn số request đang được xử lý theo key sau khi đã đọc đầy đủ request headers. Trong HTTP/1.1, request active thường gắn với một TCP connection; trong HTTP/2 và HTTP/3, nhiều request active có thể nằm trên cùng một transport connection và mỗi request vẫn chiếm một slot riêng. Hãy chọn key phù hợp, tính đến NAT và trusted proxy, kết hợp per-client với per-vhost nếu cần, và phân biệt concurrency limit với request rate, socket limit và protocol stream limit.
