# Thời gian chờ, giới hạn kết nối và vòng đời phiên TCP/UDP

## 1. Bài toán: giữ phiên proxy đủ lâu, nhưng không giữ tài nguyên vô hạn

Trong module **NETWORK_PROXY_NGINX**, Nginx không chỉ chuyển tiếp HTTP và gRPC. Với **stream module**, Nginx còn có thể làm proxy ở tầng TCP và UDP cho các dịch vụ như DNS, database proxy, syslog, MQTT, game server, dịch vụ nội bộ và các giao thức nhị phân riêng.

Một phiên TCP/UDP qua Nginx có vòng đời và cách timeout khác với một HTTP request:

```text
                 TCP / UDP client
                       |
                       | kết nối TCP hoặc datagram UDP
                       v
                +-------------+
                |    NGINX    |
                | stream      |
                | proxy       |
                +-------------+
                       |
                       | kết nối tới upstream
                       v
                +-------------+
                |   backend   |
                +-------------+
```

Nginx phải quyết định:

- Mất bao lâu để kết nối tới upstream?
- Một phiên được phép im lặng trong bao lâu trước khi đóng?
- Một client được giữ tối đa bao nhiêu phiên đồng thời?
- Với UDP, một phiên gồm bao nhiêu datagram từ client và bao nhiêu datagram phản hồi?
- Khi một phía TCP đóng chiều gửi, phía còn lại có được tiếp tục gửi dữ liệu không?
- Khi backend hoặc client biến mất, làm sao quan sát và giải phóng tài nguyên?

Nếu timeout quá ngắn, phiên hợp lệ có thể bị ngắt giữa lúc ứng dụng đang chờ hoặc truyền dữ liệu. Nếu timeout quá dài, kết nối nhàn rỗi có thể giữ file descriptor, socket, bộ nhớ và trạng thái phiên trong thời gian không cần thiết. Nếu giới hạn kết nối quá thấp, người dùng sau NAT có thể bị ảnh hưởng; nếu quá cao, một nguồn có thể chiếm hết năng lực của proxy.

Bài học này tập trung vào vòng đời TCP/UDP trong Nginx stream, các chỉ thị timeout và giới hạn phiên, cách thiết kế giá trị theo giao thức, cùng lab quan sát hành vi khi phiên hoạt động, nhàn rỗi và kết thúc.

Sau bài học, người học có thể:

1. Phân biệt stream TCP proxy với stream UDP proxy và HTTP reverse proxy.
2. Giải thích các chỉ thị **proxy_connect_timeout**, **proxy_timeout**, **proxy_send_timeout** và sự khác nhau với timeout HTTP.
3. Phân biệt TCP keepalive, heartbeat ở tầng ứng dụng và timeout nhàn rỗi của Nginx.
4. Hiểu TCP FIN, half-close, RST và vòng đời một phiên qua proxy.
5. Hiểu UDP pseudo-session, **proxy_requests**, **proxy_responses** và thời gian hết hạn.
6. Giới hạn số phiên đồng thời bằng **limit_conn_zone** và **limit_conn**.
7. Cấu hình upstream TCP/UDP, ghi log thời lượng phiên và chẩn đoán lỗi.
8. Kiểm chứng hành vi bằng lab TCP echo và UDP echo chạy trên loopback.

## 2. Stream proxy khác HTTP proxy như thế nào?

### 2.1. HTTP proxy làm việc với request/response

Trong HTTP reverse proxy, Nginx hiểu cấu trúc HTTP: request line, headers, body, status và các khái niệm như keepalive hoặc HTTP/2 stream. Những chỉ thị như **proxy_read_timeout** và **proxy_send_timeout** áp dụng cho HTTP proxy module.

Ví dụ:

```nginx
location /api/ {
    proxy_pass http://app_pool;
    proxy_connect_timeout 2s;
    proxy_read_timeout 15s;
}
```

### 2.2. Stream proxy chuyển tiếp luồng TCP hoặc datagram UDP

Trong stream context, Nginx không phân tích giao thức ứng dụng bên trong payload. Nó chuyển tiếp dữ liệu ở tầng transport:

- TCP là một luồng byte có kết nối, thứ tự và cơ chế retransmission.
- UDP là datagram không có handshake TCP, mỗi datagram giữ ranh giới thông điệp.
- Nginx có thể duy trì một TCP connection tới client và một TCP connection tới upstream.
- Với UDP, Nginx quản lý một **phiên logic** gắn với client endpoint và socket upstream, dù UDP không có kết nối transport theo nghĩa TCP.

Cấu hình stream được đặt trong khối **stream {}** ở **main context**, cùng cấp với **http {}**:

```nginx
stream {
    upstream tcp_backend {
        server 127.0.0.1:9001;
    }

    server {
        listen 127.0.0.1:9000;
        proxy_pass tcp_backend;
    }
}
```

Không đặt **stream {}** bên trong **http {}**. Tên file include và vị trí include tùy cách đóng gói Nginx của hệ điều hành.

### 2.3. Xác nhận stream module có sẵn

Stream module có thể được build tĩnh hoặc cung cấp dưới dạng dynamic module. Kiểm tra:

```bash
nginx -v
nginx -V
nginx -T
```

Tìm thông tin build có **--with-stream** hoặc **--with-stream=dynamic**. Nếu module dynamic, cấu hình có thể cần nạp module bằng **load_module** ở main context, theo đường dẫn của gói cài đặt.

Nếu Nginx báo unknown directive stream hoặc không nhận proxy_pass trong stream context, hãy kiểm tra module và vị trí cấu hình. Không giải quyết bằng cách chuyển các chỉ thị stream vào http.

## 3. Vòng đời một phiên TCP qua Nginx

### 3.1. Hai kết nối được nối qua proxy

Khi client mở TCP connection tới Nginx, Nginx nhận socket client và thiết lập một kết nối khác tới upstream:

```text
Client                 NGINX                      Upstream
  |                       |                           |
  |--- TCP connect ------>|                           |
  |                       |--- TCP connect ---------->|
  |                       |<-- connect success -------|
  |<-- proxy session ---->|                           |
  |                       |                           |
  |==== byte stream =====>|==== byte stream =========>|
  |<==== byte stream =====|<==== byte stream =========|
  |                       |                           |
  |--- FIN -------------->|                           |
  |                       |--- FIN (tùy half-close) -->|
  |                       |<==== dữ liệu còn lại ======|
  |                       |                           |
  |                       |--- đóng phiên ------------|
```

Đây không phải một TCP connection đầu-cuối duy nhất. Nginx kết thúc TCP từ client và mở một TCP connection riêng tới upstream, sau đó chuyển tiếp dữ liệu giữa hai phía.

Do đó:

- TCP handshake client → Nginx và Nginx → upstream là hai lần thiết lập riêng.
- TCP sequence number, congestion control và retransmission độc lập trên từng hop.
- Nginx có thể đóng một hop do timeout hoặc lỗi trong hop còn lại.
- Backend thường nhìn thấy địa chỉ nguồn là Nginx, trừ khi giao thức hoặc cấu hình khác truyền thông tin client.

### 3.2. Các trạng thái chính

Một phiên TCP proxy có thể trải qua:

1. **Chưa có kết nối:** client chưa mở socket tới Nginx.
2. **Client connected:** Nginx đã nhận kết nối từ client.
3. **Connecting upstream:** Nginx đang thiết lập kết nối tới backend.
4. **Bidirectional relay:** hai phía trao đổi dữ liệu.
5. **Half-closed:** một phía đã gửi FIN, nhưng chiều dữ liệu còn lại vẫn có thể hoạt động nếu proxy cho phép.
6. **Closed:** hai chiều kết thúc hoặc proxy đóng phiên do timeout, lỗi hoặc chính sách.

Nếu Nginx không kết nối được upstream, client có thể thấy kết nối bị đóng hoặc reset tùy thời điểm và lỗi. Không phải mọi lỗi upstream đều có thể biểu diễn thành HTTP 502, vì stream proxy không tạo HTTP response cho một giao thức TCP tùy ý.

### 3.3. FIN khác RST

- **FIN** biểu thị một phía không còn gửi thêm byte trong chiều đó. Phía còn lại có thể vẫn gửi dữ liệu.
- **RST** reset kết nối, thường làm kết thúc ngay trạng thái TCP thay vì đóng có trật tự.
- **Timeout** là quyết định của Nginx hoặc hệ điều hành khi không có tiến triển theo giới hạn cấu hình.
- **Process shutdown** có thể đóng socket dù timeout chưa hết.

Một ứng dụng có thể gửi xong request, half-close chiều gửi rồi tiếp tục chờ response. Nếu proxy đóng cả hai phía ngay khi thấy FIN đầu tiên, giao thức kiểu request-then-response có thể bị hỏng.

## 4. Timeout của stream proxy

### 4.1. proxy_connect_timeout

**proxy_connect_timeout** giới hạn thời gian Nginx chờ thiết lập kết nối tới upstream:

```nginx
stream {
    server {
        listen 127.0.0.1:19000;
        proxy_pass 127.0.0.1:19001;

        proxy_connect_timeout 3s;
    }
}
```

Chỉ thị này áp dụng cho giai đoạn Nginx mở kết nối upstream. Nó không giới hạn tổng thời gian phiên và cũng không phải timeout cho TCP handshake giữa client với Nginx.

Nếu backend không lắng nghe, bị firewall chặn hoặc quá tải khi accept connection, việc thiết lập upstream có thể thất bại hoặc hết thời gian. Kiểm tra cả error log, trạng thái listener và network path.

Giá trị mặc định thường là 60 giây; giới hạn thực tế còn phụ thuộc hệ điều hành và cơ chế kết nối. Nginx tài liệu hóa rằng giá trị này thông thường không thể lớn hơn 75 giây.

### 4.2. proxy_timeout

Trong stream proxy, **proxy_timeout** là timeout giữa hai thao tác đọc hoặc ghi liên tiếp trên kết nối client hoặc upstream. Nếu không có dữ liệu được truyền trong khoảng thời gian cấu hình, phiên bị đóng.

```nginx
server {
    listen 127.0.0.1:19000;
    proxy_pass tcp_backend;

    proxy_connect_timeout 2s;
    proxy_timeout 60s;
}
```

**Đây là timeout nhàn rỗi giữa các hoạt động I/O, không phải thời hạn tối đa cho toàn bộ phiên.**

Ví dụ với **proxy_timeout 60s**:

- Client gửi dữ liệu đều đặn, phiên có thể tồn tại lâu hơn 60 giây.
- Backend gửi response hoặc heartbeat đều đặn, phiên có thể tiếp tục.
- Cả hai phía im lặng quá 60 giây, Nginx có thể đóng phiên.
- Một stream dài hàng giờ vẫn có thể tồn tại nếu dữ liệu tiếp tục tiến triển và các tầng mạng khác cho phép.

Giá trị mặc định của **proxy_timeout** trong stream proxy thường là 10 phút. Không nên giữ mặc định mà không cân nhắc loại giao thức và chi phí phiên.

### 4.3. proxy_send_timeout

**proxy_send_timeout** giới hạn khoảng thời gian giữa hai lần ghi liên tiếp dữ liệu từ Nginx tới upstream:

```nginx
server {
    listen 127.0.0.1:19000;
    proxy_pass tcp_backend;

    proxy_send_timeout 10s;
}
```

Nó không phải tổng thời gian truyền toàn bộ dữ liệu. Nếu upstream không đọc hoặc không nhận dữ liệu đủ nhanh khiến Nginx không thể ghi tiếp trong thời gian quy định, kết nối có thể bị đóng.

Khi thiết kế cần phân biệt:

- **proxy_connect_timeout:** thiết lập upstream.
- **proxy_send_timeout:** khoảng chờ giữa các lần ghi tới upstream.
- **proxy_timeout:** khoảng chờ giữa các thao tác đọc/ghi trên các kết nối client và upstream.

### 4.4. Stream không dùng proxy_read_timeout như HTTP

Trong **stream {}**, timeout tổng quát cho hoạt động đọc/ghi là **proxy_timeout**. Không lấy cấu hình **proxy_read_timeout** từ HTTP location rồi đặt vào stream server.

| HTTP proxy module | Stream proxy module |
| --- | --- |
| proxy_connect_timeout | proxy_connect_timeout |
| proxy_send_timeout | proxy_send_timeout |
| proxy_read_timeout | proxy_timeout cho khoảng chờ đọc/ghi phiên |
| Request/response HTTP | TCP byte stream hoặc UDP datagram session |

Các chỉ thị cùng tên có thể có ý nghĩa theo ngữ cảnh module riêng. Đặt chúng trong đúng context và kiểm tra bằng **nginx -t**.

## 5. TCP keepalive, heartbeat và timeout proxy

Ba cơ chế này thường bị nhầm lẫn.

### 5.1. TCP keepalive ở tầng hệ điều hành

TCP keepalive là cơ chế socket có thể gửi probe khi connection nhàn rỗi để phát hiện peer hoặc đường truyền không còn phản hồi. Trong Nginx stream:

- **so_keepalive** trên listen cấu hình tùy chọn SO_KEEPALIVE cho listening socket.
- **proxy_socket_keepalive on;** bật SO_KEEPALIVE trên kết nối đi từ Nginx tới upstream.

Ví dụ:

```nginx
stream {
    server {
        listen 127.0.0.1:19000 so_keepalive=on;
        proxy_pass tcp_backend;

        proxy_socket_keepalive on;
        proxy_timeout 60s;
    }
}
```

Các probe và thời điểm bắt đầu probe phụ thuộc hệ điều hành. Bật SO_KEEPALIVE không đồng nghĩa Nginx sẽ phát hiện peer chết trong vài giây; cấu hình mặc định của kernel có thể khá dài.

### 5.2. Heartbeat ở tầng ứng dụng

Heartbeat là dữ liệu do chính giao thức ứng dụng gửi định kỳ. Ví dụ:

- MQTT PINGREQ/PINGRESP.
- Database protocol keepalive hoặc health query.
- Message ping/pong của giao thức riêng.
- Heartbeat của game session.

Heartbeat có thể chứng minh ứng dụng ở đầu kia còn xử lý được thông điệp, trong khi TCP keepalive chỉ kiểm tra phản hồi ở tầng TCP.

Nếu **proxy_timeout** là 60 giây và giao thức gửi heartbeat mỗi 20 giây, phiên có thể không bị đóng do idle timeout miễn heartbeat thực sự đi qua proxy theo chiều được theo dõi.

### 5.3. Timeout proxy

**proxy_timeout** là chính sách của Nginx về thời gian không có thao tác đọc/ghi. Nó có thể đóng phiên ngay cả khi TCP keepalive được bật, nếu không có dữ liệu ứng dụng trong khoảng cấu hình.

```text
TCP keepalive:
    Probe ở tầng TCP để kiểm tra peer/đường truyền

Application heartbeat:
    Message ở tầng ứng dụng để kiểm tra phiên/service

Nginx proxy_timeout:
    Đóng phiên nếu không có hoạt động I/O trong thời gian cho phép
```

Ba cơ chế có thể bổ sung nhau, nhưng không thay thế nhau.

### 5.4. Chọn heartbeat và timeout có margin

Nếu heartbeat được phát mỗi 30 giây, không nên đặt **proxy_timeout 30s** đúng bằng chu kỳ. Jitter, scheduler, queue và network delay có thể làm heartbeat tới muộn hơn.

Ví dụ, với heartbeat 20 giây, có thể bắt đầu kiểm thử **proxy_timeout 60s**, sau đó đo p99 khoảng cách heartbeat thực tế và điều chỉnh. Đây chỉ là ví dụ, phải theo đặc tính giao thức và yêu cầu phát hiện phiên chết.

## 6. TCP half-close và proxy_half_close

### 6.1. Tại sao cần half-close?

Một số giao thức dùng TCP theo trình tự:

1. Client gửi xong request.
2. Client gửi FIN để báo không gửi thêm dữ liệu.
3. Client vẫn chờ backend trả kết quả.
4. Backend gửi response rồi mới đóng chiều gửi của nó.

Nếu proxy đóng cả hai kết nối ngay khi nhận FIN từ client, response từ backend có thể bị mất.

### 6.2. proxy_half_close

Nginx stream hỗ trợ:

```nginx
server {
    listen 127.0.0.1:19000;
    proxy_pass tcp_backend;

    proxy_half_close on;
    proxy_timeout 60s;
}
```

**proxy_half_close on;** cho phép giữ chiều kết nối còn lại hoạt động khi một phía đã đóng chiều gửi. Khi cả hai chiều đã đóng hoặc phiên kết thúc theo điều kiện khác, Nginx giải phóng phiên.

Chỉ thị này được giới thiệu từ Nginx 1.21.4. Kiểm tra phiên bản trước khi dùng. Mặc định là **off**.

### 6.3. Không phải giao thức nào cũng cần half-close

Với protocol có semantics half-close, bật tùy chọn có thể cần thiết. Với giao thức không sử dụng half-close, giá trị mặc định có thể phù hợp.

Không bật chỉ vì muốn giữ kết nối lâu hơn: nó có thể làm phiên tồn tại lâu hơn sau khi một phía đã ngừng gửi và cần timeout/giới hạn phiên hợp lý để quản lý tài nguyên.

## 7. Giới hạn số kết nối đồng thời

### 7.1. limit_conn_zone và limit_conn

Stream module có thể giới hạn số kết nối/phiên đồng thời theo một key. Ví dụ dùng địa chỉ IP client:

```nginx
stream {
    limit_conn_zone $binary_remote_addr zone=per_client:10m;

    upstream tcp_pool {
        server 127.0.0.1:19001;
        server 127.0.0.1:19002;
    }

    server {
        listen 127.0.0.1:19000;

        limit_conn per_client 20;

        proxy_pass tcp_pool;
        proxy_connect_timeout 2s;
        proxy_timeout 60s;
    }
}
```

- **limit_conn_zone** tạo vùng nhớ chia sẻ giữa worker và xác định key dùng để đếm.
- **$binary_remote_addr** là dạng nhị phân gọn của địa chỉ nguồn.
- **zone=per_client:10m** cấp vùng shared memory có tên per_client.
- **limit_conn per_client 20** giới hạn số phiên đồng thời cho mỗi key theo cấu hình server.

Trong stream, giới hạn được áp dụng cho connection/session Nginx quản lý. Với UDP, đó là phiên logic mà Nginx tạo, không phải mỗi datagram được tính như một connection TCP mới.

### 7.2. Giới hạn đồng thời khác giới hạn tốc độ tạo kết nối

**limit_conn** giới hạn **số phiên đang tồn tại cùng lúc** theo key. Nó không trực tiếp giới hạn số lần client tạo phiên trong một giây.

Một client có thể mở rồi đóng nhiều phiên liên tiếp mà không vượt giới hạn đồng thời. Nếu cần chống connection churn hoặc giới hạn tốc độ tạo phiên, hãy kết hợp firewall, load balancer, cơ chế bảo vệ mạng và năng lực kiểm soát phù hợp.

### 7.3. Chọn key phù hợp

Dùng **$binary_remote_addr** là lựa chọn cơ bản, nhưng cần cân nhắc:

- Nhiều người dùng sau cùng NAT có thể chia sẻ một IP và cùng bị tính vào một giới hạn.
- Client đi qua TCP/UDP load balancer có thể khiến Nginx chỉ nhìn thấy địa chỉ của LB.
- Nếu dùng PROXY protocol, chỉ chấp nhận từ địa chỉ LB đáng tin cậy và cấu hình real IP đúng.
- Không dùng một giá trị metadata tùy ý làm key nếu client có thể tự giả mạo nó.
- Với giao thức có danh tính đã xác thực, có thể cân nhắc key phù hợp hơn nếu Nginx có thể trích xuất an toàn; stream proxy thuần không tự hiểu mọi protocol identity.

### 7.4. Ước lượng tài nguyên

Giới hạn phiên nên dựa trên tải và tài nguyên thực tế:

- Mỗi TCP session có socket phía client và socket upstream.
- Nginx cần file descriptor, connection state và buffer.
- Một UDP pseudo-session cũng cần trạng thái và socket liên quan trong thời gian tồn tại.
- Phiên lâu dài làm số session đồng thời tăng dù tốc độ request thấp.
- Một client sau NAT có thể đại diện cho nhiều thiết bị thật.

Nếu có N phiên TCP đồng thời, số socket liên quan thường xấp xỉ hai phía cho mỗi phiên, cộng socket listener, upstream keepalive và các kết nối quản trị khác. Đây chỉ là cách ước lượng ban đầu; cần đo trên hệ thống thật và đối chiếu **worker_connections**, giới hạn file descriptor của process/OS và các giới hạn upstream.

### 7.5. Ví dụ giới hạn riêng cho TCP và UDP

```nginx
stream {
    limit_conn_zone $binary_remote_addr zone=stream_per_ip:10m;

    upstream tcp_pool {
        least_conn;
        server 10.10.0.11:9000;
        server 10.10.0.12:9000;
    }

    server {
        listen 0.0.0.0:9000;

        limit_conn stream_per_ip 30;
        proxy_connect_timeout 2s;
        proxy_timeout 120s;
        proxy_pass tcp_pool;
    }

    upstream udp_pool {
        server 10.10.0.21:5353;
        server 10.10.0.22:5353;
    }

    server {
        listen 0.0.0.0:5353 udp;

        limit_conn stream_per_ip 100;
        proxy_timeout 5s;
        proxy_requests 1;
        proxy_responses 1;
        proxy_pass udp_pool;
    }
}
```

Các con số 30 và 100 chỉ minh họa. UDP server này giả định mô hình một datagram request và một datagram response; không dùng nguyên cấu hình cho mọi UDP protocol.

## 8. Vòng đời phiên UDP

### 8.1. UDP không có TCP handshake

UDP không có SYN/SYN-ACK/ACK, FIN hay RST theo cơ chế TCP. Client gửi datagram tới địa chỉ/port của Nginx. Nginx tạo một phiên logic để chuyển tiếp datagram tới upstream và chuyển response ngược lại.

```text
UDP client             NGINX stream                UDP backend
    |                       |                           |
    |--- datagram #1 ------>|                           |
    |                       |--- datagram #1 ---------->|
    |                       |<-- response #1 -----------|
    |<-- response #1 -------|                           |
    |                       |                           |
    |--- datagram #2 ------>|--- datagram #2 ---------->|
    |                       |<-- response #2 -----------|
    |<-- response #2 -------|                           |
    |                       |                           |
    |         không có datagram trong thời gian timeout |
    |                       |                           |
    |                Nginx đóng pseudo-session          |
```

Nginx theo dõi phiên UDP dựa trên endpoint client và trạng thái socket/phiên. Các datagram tiếp theo từ cùng client endpoint có thể được xử lý trong phiên đang tồn tại cho tới khi phiên đóng hoặc hết hạn.

Đây là **pseudo-session ở tầng proxy**, không phải kết nối TCP và không đảm bảo delivery, ordering hoặc retransmission như TCP.

### 8.2. proxy_timeout cho UDP

**proxy_timeout** cũng điều khiển khoảng chờ giữa các hoạt động đọc/ghi trong phiên UDP. Nếu không có datagram phù hợp trong khoảng thời gian cấu hình, Nginx đóng phiên logic và giải phóng trạng thái.

Ví dụ DNS UDP có thể dùng timeout vài giây:

```nginx
server {
    listen 127.0.0.1:5353 udp;
    proxy_pass dns_upstream;

    proxy_connect_timeout 1s;
    proxy_timeout 5s;

    proxy_requests 1;
    proxy_responses 1;
}
```

Thời gian cụ thể phụ thuộc độ trễ resolver, retry của client và đặc tính dịch vụ. Nếu đặt quá ngắn, response hợp lệ có thể đến muộn và bị bỏ; nếu quá dài, pseudo-session nhàn rỗi tồn tại lâu hơn.

### 8.3. proxy_requests

**proxy_requests** đặt số datagram từ client sau khi nhận đủ thì Nginx đóng phiên UDP:

```nginx
proxy_requests 1;
```

Giá trị 1 phù hợp với mô hình request/response đơn giản một datagram từ client. Nếu protocol cần nhiều datagram client trong cùng một phiên, phải đặt giá trị theo thiết kế hoặc không giới hạn bằng chỉ thị này.

Đây là số **datagram**, không phải số byte hay số message được ứng dụng giải mã bên trong datagram.

### 8.4. proxy_responses

**proxy_responses** đặt số datagram Nginx kỳ vọng nhận từ upstream cho một phiên UDP:

```nginx
proxy_responses 1;
```

Với một request và một response, cấu hình 1 giúp Nginx biết khi nào đã nhận đủ response theo mô hình đó. Nếu không đặt giới hạn, số response datagram không bị giới hạn bởi chỉ thị này. Giá trị và cách dùng phải phù hợp với protocol: một số dịch vụ gửi nhiều response cho một request hoặc có luồng dữ liệu không theo cặp đơn giản.

**proxy_requests** và **proxy_responses** không thay thế **proxy_timeout**. Hai chỉ thị đầu đếm datagram; **proxy_timeout** giới hạn khoảng im lặng.

### 8.5. UDP session không đồng nghĩa một datagram

Một số protocol có thể dùng nhiều datagram trong một giao dịch hoặc gửi nhiều giao dịch trên cùng một client endpoint. Không đặt **proxy_requests 1** và **proxy_responses 1** nếu protocol cần nhiều datagram qua cùng pseudo-session.

Ngược lại, nếu mỗi truy vấn là một giao dịch độc lập, giới hạn datagram và timeout ngắn giúp giải phóng trạng thái sớm. Cần đọc protocol specification và quan sát traffic thực tế trước khi chọn.

### 8.6. NAT và client endpoint

UDP thường đi qua NAT. Khi mapping NAT hết hạn hoặc client đổi source port, Nginx có thể thấy một endpoint mới và tạo pseudo-session khác. Một client logic có thể vì vậy xuất hiện thành nhiều session.

Timeout Nginx, timeout NAT/firewall và timeout ứng dụng cần phối hợp. Đừng giả định pseudo-session của Nginx còn tồn tại thì mapping NAT cũng còn, hoặc ngược lại.

## 9. Cân bằng tải TCP và UDP

### 9.1. Upstream TCP

```nginx
stream {
    upstream tcp_pool {
        least_conn;

        server 127.0.0.1:19001;
        server 127.0.0.1:19002;
    }

    server {
        listen 127.0.0.1:19000;
        proxy_pass tcp_pool;

        proxy_connect_timeout 2s;
        proxy_timeout 30s;
    }
}
```

Nginx chọn một peer khi thiết lập phiên upstream. Dữ liệu của cùng TCP session tiếp tục đi tới peer đó trong suốt phiên. Nginx không chia các byte của một TCP stream sang nhiều backend.

### 9.2. Upstream UDP

```nginx
stream {
    upstream udp_pool {
        hash $remote_addr:$remote_port consistent;

        server 127.0.0.1:19053;
        server 127.0.0.1:19055;
    }

    server {
        listen 127.0.0.1:19054 udp;
        proxy_pass udp_pool;

        proxy_timeout 5s;
        proxy_requests 1;
        proxy_responses 1;
    }
}
```

Một pseudo-session UDP được gắn với peer đã chọn. Hash theo endpoint có thể giúp các datagram cùng phiên đi tới cùng backend trong thời gian session còn tồn tại.

Round robin, **least_conn** hoặc hash có trade-off riêng. Với UDP, cần hiểu rõ key và tuổi thọ pseudo-session; không giả định mỗi datagram luôn được cân bằng lại độc lập.

### 9.3. Sticky routing không thay thế state store

Nếu backend lưu trạng thái phiên trong bộ nhớ process, việc peer restart hoặc thay đổi membership có thể làm mất trạng thái. Hash/sticky routing chỉ tăng xác suất chọn cùng peer; nó không đảm bảo dữ liệu tồn tại qua deploy, failover hoặc thay đổi topology.

Với phiên quan trọng, cân nhắc shared state, replication, session resumption hoặc protocol reconnect.

## 10. Cấu hình mẫu theo từng loại dịch vụ

### 10.1. TCP service tương tác

Ví dụ một dịch vụ TCP tương tác có thể im lặng ngắn trong khi người dùng đọc:

```nginx
stream {
    upstream terminal_service {
        server 10.20.0.11:2323;
        server 10.20.0.12:2323;
    }

    server {
        listen 0.0.0.0:2323;

        proxy_pass terminal_service;
        proxy_connect_timeout 3s;
        proxy_timeout 10m;
        proxy_socket_keepalive on;
    }
}
```

Timeout dài có thể cần thiết nếu người dùng không nhập trong một khoảng thời gian. Tuy nhiên, cần kết hợp giới hạn kết nối theo client, xác thực và kiểm soát mạng; không mở dịch vụ quản trị trực tiếp ra Internet chỉ vì muốn giữ phiên lâu.

### 10.2. TCP database proxy

Một kết nối database có thể giữ lâu và có khoảng nhàn rỗi tùy pool/application. Timeout phải phối hợp với:

- Connection pool idle timeout của client.
- Server-side idle/session timeout của database.
- TCP keepalive của OS.
- Nginx **proxy_timeout**.
- Graceful shutdown/draining khi database failover.

Ví dụ minh họa:

```nginx
stream {
    upstream db_pool {
        least_conn;
        server 10.30.0.11:5432;
        server 10.30.0.12:5432;
    }

    server {
        listen 127.0.0.1:15432;

        proxy_pass db_pool;
        proxy_connect_timeout 2s;
        proxy_timeout 15m;
        proxy_socket_keepalive on;
    }
}
```

Không đặt database timeout dài hơn mọi timeout phía client mà không có lý do. Nếu Nginx giữ socket sau khi ứng dụng đã bỏ connection pool entry, tài nguyên có thể bị giữ không cần thiết.

### 10.3. UDP request/response ngắn

Một dịch vụ UDP request/response đơn giản:

```nginx
stream {
    upstream telemetry_udp {
        server 10.40.0.11:8125;
        server 10.40.0.12:8125;
    }

    server {
        listen 0.0.0.0:8125 udp;

        proxy_pass telemetry_udp;
        proxy_timeout 3s;
        proxy_requests 1;
        proxy_responses 1;
    }
}
```

Cấu hình này giả định một datagram client và một response datagram. Một số hệ thống telemetry chỉ gửi một chiều, không có response; khi đó cần xem **proxy_responses** và cách kết thúc phiên phù hợp.

### 10.4. UDP telemetry một chiều

Với UDP chỉ gửi dữ liệu tới collector, không chờ response:

```nginx
server {
    listen 0.0.0.0:9125 udp;
    proxy_pass telemetry_collector;

    proxy_timeout 5s;
    proxy_requests 1;
    proxy_responses 0;
}
```

Giá trị 0 biểu thị không kỳ vọng datagram phản hồi theo cấu hình này. Kiểm thử với protocol thực tế để chắc rằng client không cần response hoặc acknowledgment.

## 11. Lab: TCP echo, UDP echo và timeout session

Lab chạy trên Linux có Nginx stream module, Node.js và netcat hoặc socat. Tất cả dịch vụ bind vào loopback để tránh mở cổng thử nghiệm ra mạng.

### 11.1. Sơ đồ cổng

| Thành phần | Địa chỉ | Vai trò |
| --- | --- | --- |
| Nginx TCP proxy | **127.0.0.1:19000** | Client TCP kết nối |
| TCP backend A | **127.0.0.1:19001** | Echo server A |
| TCP backend B | **127.0.0.1:19002** | Echo server B |
| Nginx UDP proxy | **127.0.0.1:19054** | Client gửi datagram |
| UDP backend | **127.0.0.1:19053** | Echo server UDP |

### 11.2. Tạo backend Node.js

Tạo file **servers.js** trong thư mục lab:

```javascript
const net = require("node:net");
const dgram = require("node:dgram");

function startTcp(name, port) {
  const server = net.createServer((socket) => {
    console.log(name, "connected", socket.remoteAddress, socket.remotePort);

    socket.on("data", (data) => {
      console.log(name, "received", data.length, "bytes");
      socket.write(Buffer.from(name + ": "));
      socket.write(data);
    });

    socket.on("end", () => {
      console.log(name, "client sent FIN");
    });

    socket.on("close", (hadError) => {
      console.log(name, "closed", { hadError });
    });

    socket.on("error", (error) => {
      console.error(name, "socket error", error.message);
    });
  });

  server.listen(port, "127.0.0.1", () => {
    console.log(name, "listening on", port);
  });
}

startTcp("tcp-A", 19001);
startTcp("tcp-B", 19002);

const udp = dgram.createSocket("udp4");

udp.on("message", (message, remote) => {
  console.log("udp received", message.length, "bytes from",
    remote.address, remote.port);

  const reply = Buffer.concat([
    Buffer.from("udp-echo: "),
    message
  ]);

  udp.send(reply, remote.port, remote.address);
});

udp.on("error", (error) => {
  console.error("udp error", error.message);
});

udp.bind(19053, "127.0.0.1", () => {
  console.log("udp echo listening on 19053");
});
```

Chạy:

```bash
node servers.js
```

Kiểm tra hai TCP listener và UDP listener đã khởi động. Nếu cổng bị chiếm, chọn cổng khác và cập nhật đồng bộ trong Nginx.

### 11.3. Cấu hình Nginx stream

Tạo file stream config theo cấu trúc cài đặt của hệ thống. Ví dụ:

```nginx
stream {
    limit_conn_zone $binary_remote_addr zone=stream_clients:10m;

    upstream tcp_echo_pool {
        least_conn;
        server 127.0.0.1:19001;
        server 127.0.0.1:19002;
    }

    server {
        listen 127.0.0.1:19000;

        limit_conn stream_clients 5;

        proxy_pass tcp_echo_pool;
        proxy_connect_timeout 2s;
        proxy_timeout 10s;
        proxy_send_timeout 10s;
        proxy_socket_keepalive on;
    }

    upstream udp_echo_pool {
        server 127.0.0.1:19053;
    }

    server {
        listen 127.0.0.1:19054 udp;

        proxy_pass udp_echo_pool;
        proxy_timeout 5s;
        proxy_requests 1;
        proxy_responses 1;
    }
}
```

Nếu file được include bên trong một **stream {}** có sẵn, chỉ đặt các chỉ thị bên trong, không lồng một khối stream khác. Nếu hệ thống chưa có stream context, thêm nó ở main context và kiểm tra module.

### 11.4. Kiểm tra cấu hình và listener

```bash
sudo nginx -t
sudo nginx -T
sudo ss -lntup
```

Chỉ reload khi **nginx -t** thành công:

```bash
sudo systemctl reload nginx
```

Nếu hệ thống không dùng systemd, dùng cách reload phù hợp với service manager hoặc PID của Nginx. Kiểm tra cổng 19000 và 19054 đang bind loopback.

### 11.5. Thử TCP echo

Dùng netcat:

```bash
nc 127.0.0.1 19000
```

Nhập một dòng, ví dụ hello tcp. Kỳ vọng nhận dữ liệu có tiền tố tcp-A: hoặc tcp-B:. Mở kết nối mới vài lần để quan sát peer được chọn.

Netcat có nhiều biến thể; cách đóng stdin hoặc timeout có thể khác nhau. Có thể dùng socat nếu netcat trên hệ thống không hỗ trợ tùy chọn cần thiết.

### 11.6. Thử TCP idle timeout

Mở kết nối:

```bash
nc 127.0.0.1 19000
```

Không gửi dữ liệu trong hơn 10 giây. Nginx được cấu hình **proxy_timeout 10s**, vì vậy phiên có thể bị đóng do không có hoạt động đọc/ghi trong khoảng thời gian này.

Quan sát:

- Terminal client báo socket đóng hoặc EOF.
- Log Node.js ghi sự kiện socket đóng.
- Nginx access log ghi thời lượng phiên.
- Nếu có error log, đối chiếu thời điểm timeout.

Thử lại với **proxy_timeout 30s** và quan sát sự khác biệt. Đây là timeout nhàn rỗi, không phải giới hạn tổng phiên.

### 11.7. Thử TCP half-close

Một số client có thể gửi FIN ở chiều gửi nhưng vẫn đọc response. Dùng công cụ hỗ trợ half-close hoặc một client nhỏ để thực hiện:

1. Kết nối tới Nginx.
2. Gửi một request hoàn chỉnh.
3. Shutdown chiều ghi của socket.
4. Tiếp tục đọc response từ backend.

Nếu protocol cần half-close, thử với **proxy_half_close on;** trên phiên bản Nginx hỗ trợ. So sánh với mặc định **off** và kiểm tra backend có nhận FIN cũng như client có đọc được response hay không.

Không dùng một terminal nc bất kỳ để kết luận half-close nếu công cụ đó đóng cả socket khi stdin kết thúc; xác nhận hành vi của client test trước.

### 11.8. Thử UDP echo

Nếu có netcat hỗ trợ UDP:

```bash
printf 'hello udp\n' | nc -u -w 2 127.0.0.1 19054
```

Hoặc dùng socat:

```bash
printf 'hello udp\n' | socat -T2 - UDP:127.0.0.1:19054
```

Cú pháp và hành vi nhận response của netcat/socat tùy phiên bản. Kỳ vọng nhận udp-echo: hello udp từ backend qua Nginx.

Vì cấu hình đặt **proxy_requests 1** và **proxy_responses 1**, đây là phép thử một datagram request và một datagram response. Gửi thêm datagram trong một phiên/endpoint mới và quan sát session được tạo lại theo vòng đời của client tool.

### 11.9. Thử UDP idle expiry

Tạo client UDP giữ socket mở, gửi một datagram rồi chờ lâu hơn **proxy_timeout 5s**. Pseudo-session của Nginx sẽ hết hạn sau khoảng im lặng theo cấu hình.

Đừng nhầm việc client UDP socket vẫn mở trong process với việc Nginx còn giữ pseudo-session. UDP không có FIN để báo đóng phiên; Nginx dựa vào timeout, số datagram và trạng thái phiên để giải phóng tài nguyên.

### 11.10. Thử giới hạn kết nối

Trong lab, **limit_conn stream_clients 5** giới hạn số phiên theo IP client. Mở nhiều TCP client đồng thời từ cùng máy loopback để thử. Vì các kết nối đều có cùng địa chỉ nguồn 127.0.0.1, chúng cùng tiêu thụ một quota.

Khi vượt ngưỡng, Nginx từ chối hoặc đóng kết nối theo hành vi module/phiên bản và status được cấu hình. Kiểm tra error/access log thay vì giả định mọi client sẽ nhận cùng một mã lỗi.

Sau khi đóng các phiên, mở lại để xác minh quota được giải phóng. Với UDP, cần thử riêng vì đơn vị đếm là pseudo-session do Nginx quản lý, không phải từng datagram.

## 12. Logging và quan sát vòng đời phiên

### 12.1. Log format trong stream context

Nginx stream có log format riêng. Ví dụ:

```nginx
stream {
    log_format stream_session
        'client=$remote_addr:$remote_port '
        'protocol=$protocol status=$status '
        'session_time=$session_time '
        'bytes_in=$bytes_received bytes_out=$bytes_sent '
        'upstream=$upstream_addr '
        'upstream_connect=$upstream_connect_time '
        'upstream_first_byte=$upstream_first_byte_time '
        'upstream_session=$upstream_session_time';

    access_log /var/log/nginx/stream-access.log stream_session;
}
```

Các biến hữu ích:

- **$remote_addr** và **$remote_port**: endpoint client mà Nginx nhìn thấy.
- **$protocol**: giao thức của phiên.
- **$status**: kết quả phiên theo stream log.
- **$session_time**: tổng thời lượng phiên được Nginx ghi nhận.
- **$bytes_received** và **$bytes_sent**: byte nhận từ client và gửi về client.
- **$upstream_addr**: địa chỉ peer được chọn.
- **$upstream_connect_time**: thời gian thiết lập kết nối upstream.
- **$upstream_first_byte_time**: thời gian tới byte đầu tiên từ upstream.
- **$upstream_session_time**: thời lượng tương tác upstream.

Không phải mọi biến đều có giá trị trong mọi trường hợp, nhất là UDP, nhiều peer hoặc lỗi xảy ra trước khi kết nối upstream hoàn tất. Kiểm tra tài liệu phiên bản và dữ liệu log thực tế.

### 12.2. Phân biệt thời gian kết nối và thời lượng phiên

| Chỉ số | Diễn giải |
| --- | --- |
| upstream_connect_time cao | Nginx mất thời gian để thiết lập kết nối tới backend |
| session_time cao, byte thấp | Phiên kéo dài nhưng ít dữ liệu; có thể là idle session hoặc giao thức tương tác |
| session_time cao, byte tăng đều | Phiên dài đang hoạt động hoặc stream |
| upstream_first_byte_time cao | Backend chậm gửi byte đầu tiên hoặc xử lý trước khi phản hồi |
| Nhiều phiên kết thúc cùng một mốc | Có thể timeout cấu hình, deploy, LB idle timeout hoặc sự cố mạng |
| Nhiều phiên từ cùng IP | Client NAT, connection pool hoặc nguồn tạo nhiều session |

### 12.3. Không log payload tùy tiện

Stream proxy có thể chuyển tiếp dữ liệu nhị phân, token, thông tin xác thực hoặc nội dung nhạy cảm. Log metadata về endpoint, thời gian, byte và upstream thường đủ để chẩn đoán. Không dump toàn bộ payload hoặc bí mật ra access log nếu chưa có lý do và biện pháp bảo vệ phù hợp.

## 13. Chẩn đoán sự cố TCP/UDP

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Client TCP kết nối được Nginx nhưng bị đóng sớm | Upstream connect failure hoặc timeout | proxy_connect_timeout, error log, listener backend |
| Phiên TCP bị đóng sau khoảng im lặng cố định | proxy_timeout hoặc timeout của LB/firewall | So sánh thời gian log ở Nginx và các tầng mạng |
| Backend nhận FIN sớm | Client đóng chiều gửi, proxy half-close hoặc shutdown | Packet capture, proxy_half_close, log socket |
| Backend thấy RST | Peer/process/network reset | Kernel log, packet capture, shutdown behavior |
| Nhiều phiên idle chiếm tài nguyên | Timeout quá dài hoặc heartbeat không đúng | session_time, active sessions, proxy_timeout |
| Một IP bị từ chối kết nối | Vượt limit_conn hoặc ACL | Key limit, NAT, log limit_conn |
| Kết nối tới backend timeout | Firewall, route, backend accept queue hoặc port sai | ss, nc, route, Nginx error log |
| UDP request không có response | Backend không phản hồi, sai port, packet loss hoặc response count/timeout | tcpdump, proxy_responses, backend log |
| UDP session tồn tại lâu hơn dự kiến | proxy_timeout dài hoặc datagram tiếp tục đến | Session logs, packet capture |
| UDP client nhận response đầu nhưng không nhận response sau | proxy_responses 1 đã kết thúc session hoặc client tạo endpoint khác | Kiểm tra số datagram, session lifecycle |
| Nhiều UDP pseudo-session cho cùng client | NAT source port thay đổi hoặc client tạo nhiều socket | Remote address/port, NAT mapping |
| Nginx báo unknown directive stream | Stream module chưa có hoặc chưa load | nginx -V, module package, load_module |
| Stream config lỗi context | Đặt stream bên trong http hoặc dùng chỉ thị sai module | nginx -t, kiểm tra vị trí include |

### 13.1. Quy trình điều tra

1. Xác định client endpoint, protocol, thời điểm bắt đầu và thời điểm kết thúc.
2. Xem Nginx access log: **$session_time**, byte count và upstream address.
3. Xem error log để phân biệt upstream connect failure, timeout và lỗi cấu hình.
4. Kiểm tra listener backend và số kết nối đang hoạt động.
5. Với TCP, xem FIN/RST và trạng thái socket bằng ss hoặc packet capture.
6. Với UDP, kiểm tra datagram count, source port, **proxy_requests**, **proxy_responses** và **proxy_timeout**.
7. Đối chiếu timeout tại firewall, NAT, load balancer và ứng dụng.
8. Kiểm tra giới hạn file descriptor, **worker_connections** và quota **limit_conn**.

Các lệnh tham khảo:

```bash
sudo nginx -t
sudo nginx -T
sudo ss -lntup
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/stream-access.log
```

Đường dẫn log phụ thuộc bản cài đặt. **nginx -T** có thể hiển thị cấu hình nội bộ và đường dẫn bí mật; kiểm duyệt trước khi chia sẻ.

### 13.2. Packet capture

Với TCP:

```bash
sudo tcpdump -ni lo 'tcp port 19000 or tcp port 19001 or tcp port 19002'
```

Với UDP:

```bash
sudo tcpdump -ni lo 'udp port 19054 or udp port 19053'
```

Packet capture giúp xác định FIN, RST, retransmission, datagram request/response và khoảng im lặng. Capture payload có thể chứa dữ liệu nhạy cảm; giới hạn interface/filter và bảo vệ file capture.

## 14. Thiết kế timeout và giới hạn theo loại workload

### 14.1. TCP request/response ngắn

Ví dụ dịch vụ nội bộ phản hồi trong vài trăm millisecond:

- **proxy_connect_timeout** ngắn để phát hiện backend không nhận kết nối.
- **proxy_timeout** đủ lớn cho p99 và jitter.
- **limit_conn** theo client hoặc identity đáng tin cậy.
- Backend có timeout xử lý riêng.
- Log connect time và session time.

Không đặt **proxy_timeout** sát p99 nếu còn biến động queue hoặc mạng.

### 14.2. TCP stream liên tục

Với stream liên tục, có thể dùng timeout dài hơn hoặc heartbeat theo giao thức. Cần đánh giá:

- Chu kỳ dữ liệu/heartbeat.
- Mất kết nối có thể phát hiện trong bao lâu.
- Số lượng stream đồng thời.
- Chính sách reconnect.
- Cách drain backend khi deploy.
- Tài nguyên giữ cho mỗi session.

Nếu giao thức cần sống lâu ngay cả khi không truyền payload, **proxy_timeout** quá ngắn sẽ ngắt phiên hợp lệ. Nếu không có heartbeat, cần chấp nhận phát hiện dead peer chậm hơn hoặc dùng TCP keepalive với kernel tuning phù hợp.

### 14.3. UDP request/response

Với UDP request/response ngắn:

- **proxy_timeout** phải dài hơn độ trễ phản hồi hợp lệ và jitter.
- **proxy_requests**/**proxy_responses** phải khớp số datagram trong một giao dịch.
- Kiểm tra response có thể bị mất hoặc tới trễ.
- Client cần retry và transaction ID nếu protocol hỗ trợ.
- Giới hạn phiên để tránh giữ trạng thái lâu.

UDP không đảm bảo datagram được giao, nên timeout không thể xác định chắc backend chưa xử lý request. Một client retry datagram có thể tạo side effect trùng nếu protocol không có request ID hoặc deduplication.

### 14.4. NAT, firewall và load balancer

Mỗi tầng có thể có idle timeout riêng:

```text
Client NAT idle timeout
        |
Edge firewall idle timeout
        |
Load balancer TCP/UDP idle timeout
        |
Nginx proxy_timeout
        |
Backend application session timeout
```

Nếu một tầng ở giữa đóng mapping trước, Nginx có thể vẫn giữ session nội bộ nhưng client không còn đường truyền tới nó. Đặt timeout có margin và theo dõi log ở các tầng. Không giả định tăng **proxy_timeout** sẽ sửa được NAT mapping đã hết hạn.

### 14.5. Giới hạn phiên và công suất worker

**worker_connections** giới hạn số connection mà một worker có thể mở, bao gồm client và upstream connection; không phải số người dùng hay số RPC nghiệp vụ. Tổng năng lực còn phụ thuộc worker count, file descriptor OS, memory, buffers, upstream capacity và các listener khác.

Đặt **limit_conn** chỉ là một lớp bảo vệ. Cần đo:

- Active TCP sessions.
- Active UDP pseudo-sessions.
- Session duration distribution.
- Connection attempts per second ở firewall/LB.
- File descriptor usage.
- Upstream connection failures.
- CPU và memory theo worker.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế |
| --- | --- |
| proxy_timeout là thời hạn tối đa của TCP session | Sai: là khoảng chờ giữa các thao tác đọc/ghi |
| proxy_read_timeout dùng trong stream | Sai: stream dùng proxy_timeout |
| TCP keepalive thay thế proxy_timeout | Sai: một là socket probe, một là idle policy của Nginx |
| UDP không có connection nên không cần timeout | Sai: Nginx quản lý pseudo-session cần được hết hạn |
| Một UDP datagram tương ứng một TCP connection | Sai: datagram không có TCP handshake; session logic do proxy quản lý |
| limit_conn giới hạn số connection mới mỗi giây | Sai: nó giới hạn số phiên đồng thời theo key |
| proxy_requests 1 nghĩa một byte request | Sai: đếm datagram từ client |
| proxy_responses 1 nghĩa một response HTTP | Sai: đếm datagram từ upstream |
| FIN đồng nghĩa cả hai chiều TCP đã kết thúc | Sai: FIN đóng chiều gửi của một phía; có thể còn dữ liệu chiều ngược |
| Bật half-close làm phiên không bao giờ timeout | Sai: proxy_timeout và điều kiện đóng khác vẫn áp dụng |
| Hash/sticky routing bảo đảm session sống qua restart | Sai: nó chỉ ảnh hưởng lựa chọn peer, không lưu trạng thái |
| UDP response không tới nghĩa backend chưa xử lý | Sai: response có thể bị mất sau khi side effect đã xảy ra |

## 16. Bài tập thực hành

### Bài 1 — Phân biệt timeout

Giải thích sự khác nhau giữa **proxy_connect_timeout**, **proxy_send_timeout**, **proxy_timeout**, TCP keepalive và application heartbeat. Nêu ví dụ một phiên có thể sống lâu hơn **proxy_timeout** được cấu hình nếu vẫn có dữ liệu đều đặn.

### Bài 2 — Quan sát TCP idle

Chạy lab TCP echo với **proxy_timeout 10s**. Giữ socket nhàn rỗi, đo thời gian Nginx đóng phiên. Đổi thành 30 giây và so sánh log.

### Bài 3 — Kiểm tra half-close

Tạo TCP client gửi request rồi shutdown chiều ghi nhưng tiếp tục đọc response. So sánh **proxy_half_close on** với mặc định. Giải thích FIN và chiều dữ liệu còn lại.

### Bài 4 — UDP session một request một response

Cấu hình **proxy_requests 1** và **proxy_responses 1**. Gửi một datagram, nhận response rồi gửi datagram mới. Quan sát session được tạo/đóng và giải thích vì sao số datagram khác số TCP connection.

### Bài 5 — UDP nhiều datagram

Mở rộng client/server để một giao dịch gửi ba datagram và nhận ba response. Đặt giá trị **proxy_requests** và **proxy_responses** phù hợp; thử đặt thấp hơn và quan sát phiên kết thúc sớm.

### Bài 6 — Giới hạn theo IP

Cấu hình **limit_conn_zone $binary_remote_addr** và **limit_conn**. Mở nhiều client từ cùng IP, sau đó thử từ IP khác trong môi trường lab. Giải thích ảnh hưởng của NAT khi nhiều người dùng chia sẻ một địa chỉ.

### Bài 7 — Thiết kế timeout cho database proxy

Một database pool giữ connection lâu, application có idle timeout 5 phút, firewall idle timeout 10 phút. Đề xuất **proxy_timeout**, TCP keepalive và quy trình connection draining; giải thích các tầng nào có thể đóng socket trước.

### Bài 8 — Chẩn đoán UDP mất response

Gửi UDP request, quan sát Nginx log và tcpdump. Tái hiện các trường hợp backend không phản hồi, response trễ quá **proxy_timeout** và **proxy_responses** đặt sai. Phân biệt packet loss với session hết hạn.

### Bài 9 — Ước lượng năng lực

Giả sử có 4 worker, mỗi worker **worker_connections 4096**. Ước lượng giới hạn lý thuyết ban đầu khi mỗi TCP proxy session dùng một client socket và một upstream socket. Sau đó nêu các giới hạn OS, file descriptor, memory và overhead khiến năng lực thực thấp hơn.

### Tiêu chí nghiệm thu

- Phân biệt HTTP proxy với TCP/UDP stream proxy.
- Giải thích đúng **proxy_connect_timeout**, **proxy_send_timeout** và **proxy_timeout**.
- Không nhầm idle timeout với tuổi thọ tối đa phiên.
- Phân biệt TCP keepalive, application heartbeat và timeout của Nginx.
- Hiểu FIN, RST và half-close.
- Mô tả được UDP pseudo-session và cách **proxy_requests**/**proxy_responses** kết thúc phiên.
- Cấu hình giới hạn phiên đồng thời bằng **limit_conn_zone** và **limit_conn**.
- Biết tác động của NAT, client IP chung và file descriptor.
- Đọc log stream và dùng công cụ mạng để xác định nguyên nhân phiên bị đóng.

## 17. Tài liệu tham khảo chính thức

- [NGINX Stream Core Module](https://nginx.org/en/docs/stream/ngx_stream_core_module.html): stream context, listener TCP/UDP và biến phiên.
- [NGINX Stream Proxy Module](https://nginx.org/en/docs/stream/ngx_stream_proxy_module.html): proxy_connect_timeout, proxy_timeout, proxy_send_timeout, proxy_half_close, UDP request/response count.
- [NGINX Stream Limit Conn Module](https://nginx.org/en/docs/stream/ngx_stream_limit_conn_module.html): giới hạn số kết nối theo key.
- [NGINX Stream Log Module](https://nginx.org/en/docs/stream/ngx_stream_log_module.html): access log và biến thời lượng phiên.
- [NGINX Stream Upstream Module](https://nginx.org/en/docs/stream/ngx_stream_upstream_module.html): cân bằng tải và lựa chọn peer.
- [Linux socket(7)](https://man7.org/linux/man-pages/man7/socket.7.html): tùy chọn socket và SO_KEEPALIVE.
- [Linux tcp(7)](https://man7.org/linux/man-pages/man7/tcp.7.html): TCP keepalive và hành vi TCP.
- [RFC 9293 — Transmission Control Protocol](https://www.rfc-editor.org/rfc/rfc9293): trạng thái và kết thúc TCP.
- [RFC 768 — User Datagram Protocol](https://www.rfc-editor.org/rfc/rfc768): đặc tính UDP datagram.
