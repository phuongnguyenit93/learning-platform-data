# Rủi ro khi áp dụng kỳ vọng về HTTP vào một proxy tầng vận chuyển

## 1. Cùng là proxy nhưng xử lý ở hai tầng khác nhau

Nginx có hai nhóm khả năng thường được dùng để chuyển tiếp traffic:

- **HTTP reverse proxy (Layer 7):** Nginx hiểu cấu trúc HTTP request/response. Nó có thể định tuyến theo host, URI, method, header, cookie, xác thực, sửa header, cache response và ghi log theo từng request.
- **Stream proxy (Layer 4):** Nginx chuyển tiếp TCP connection hoặc UDP datagram/session. Với TCP thông thường, nó xử lý luồng byte và trạng thái kết nối; nó không tự phân tích request line, URI, cookie, HTTP status hay body để đưa ra quyết định theo nghiệp vụ.

Cả hai đều có thể đứng trước backend, nhưng khả năng quan sát và điểm ra quyết định khác nhau:

~~~mermaid
flowchart TD
    C["Client"] --> N["Nginx"]
    N --> Q{"Cấu hình ở module nào?"}
    Q -->|"HTTP module"| H["Đọc HTTP request"]
    H --> H1["Host / URI / method / headers"]
    H1 --> H2["Chọn location, upstream,\ncache, auth, response policy"]
    Q -->|"Stream module"| S["Nhận TCP connection\nhoặc UDP datagram"]
    S --> S1["Địa chỉ peer, port,\nprotocol, SNI nếu preread"]
    S1 --> S2["Chọn upstream cho connection\nhoặc UDP session"]
~~~

**Rủi ro lớn nhất** là áp dụng kỳ vọng của HTTP vào một proxy chỉ chuyển tiếp tầng vận chuyển. Một kết nối TCP thành công không chứng minh HTTP request bên trong hợp lệ; một backend được chọn cho kết nối không đồng nghĩa Nginx có thể chọn backend khác cho từng URL; và một session được ghi log là thành công không có nghĩa nghiệp vụ HTTP bên trong đã thành công.

Bài thuộc chương **Proxy TCP/UDP** của mô-đun **NETWORK_PROXY_NGINX**. Mô-đun thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt HTTP reverse proxy với TCP/UDP proxy trong Nginx.
2. Giải thích vì sao Stream proxy không định tuyến theo URI, method, cookie hoặc HTTP header.
3. Phân biệt cân bằng tải theo HTTP request với cân bằng tải theo TCP connection.
4. Hiểu ảnh hưởng của HTTP keepalive, HTTP/2 multiplexing và kết nối dài.
5. Chọn đúng timeout, retry, health check và access control cho từng tầng.
6. Hiểu giới hạn khi proxy WebSocket, gRPC, TLS passthrough và UDP ở Layer 4.
7. Tránh dùng nhầm directive HTTP trong context Stream và ngược lại.
8. Thiết kế logging/monitoring phản ánh đúng trạng thái kết nối và trạng thái ứng dụng.
9. Chọn kiến trúc L4, L7 hoặc kết hợp cả hai theo yêu cầu.
10. Thực hành kiểm tra cùng một HTTP service qua HTTP proxy và TCP Stream proxy.

## 2. HTTP proxy hiểu request; Stream proxy chuyển tiếp kết nối

### 2.1. HTTP reverse proxy

Một HTTP request có cấu trúc mà Nginx có thể phân tích:

~~~http
GET /products/42?view=full HTTP/1.1
Host: shop.example.com
Accept: application/json
Authorization: Bearer example-token
Cookie: session=abc123
~~~

HTTP module có thể đọc các thành phần này và quyết định:

- Chọn virtual host theo Host.
- Chọn location theo URI và quy tắc location matching.
- Chọn upstream theo location hoặc biến.
- Thêm, xóa hoặc thay header gửi tới upstream.
- Dùng auth request, giới hạn request hoặc cache response.
- Ghi log theo request, status, upstream timing và cache status.

Ví dụ:

~~~nginx
http {
    upstream product_api {
        server 10.0.2.11:8080;
        server 10.0.2.12:8080;
    }

    server {
        listen 80;
        server_name shop.example.com;

        location /products/ {
            proxy_pass http://product_api;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        }

        location /admin/ {
            proxy_pass http://admin_api;
        }
    }
}
~~~

Nginx có thể đưa request /products/ tới product_api và request /admin/ tới admin_api vì nó hiểu URI.

### 2.2. Stream TCP proxy

Với TCP Stream proxy, Nginx nhận một connection rồi mở connection khác tới upstream:

~~~nginx
stream {
    upstream database_nodes {
        server 10.0.2.21:5432;
        server 10.0.2.22:5432;
    }

    server {
        listen 15432;
        proxy_connect_timeout 3s;
        proxy_timeout 1h;
        proxy_pass database_nodes;
    }
}
~~~

Nginx biết peer kết nối, địa chỉ/cổng, trạng thái kết nối và lượng byte truyền. Nếu payload là HTTP, HTTP vẫn chỉ là byte trong TCP stream đối với Stream module. Nếu payload là PostgreSQL, SSH, SMTP, TLS hoặc giao thức riêng, Stream cũng chuyển tiếp byte mà không tự biến thành HTTP-aware proxy.

### 2.3. So sánh năng lực

| Khả năng | HTTP reverse proxy | Stream TCP proxy |
| --- | --- | --- |
| Chọn virtual host theo Host | Có | Không đọc HTTP Host; có thể dùng SNI preread ở TLS ClientHello |
| Định tuyến theo URI/path | Có | Không |
| Định tuyến theo HTTP method | Có | Không |
| Định tuyến theo cookie/header | Có | Không |
| Thêm X-Forwarded-For | Có, bằng HTTP header directives | Không có HTTP header để thêm |
| Cache HTTP response | Có, bằng proxy_cache | Không |
| Xem HTTP status và response header | Có | Không phân tích response HTTP |
| Xác thực theo HTTP request | Có thể tích hợp auth_request và cơ chế HTTP | Không có request context |
| Giới hạn request HTTP | Có thể dùng limit_req | Không đếm từng HTTP request bên trong TCP |
| Giới hạn connection | Có limit_conn | Có limit_conn trong Stream |
| TLS termination | Có | Có thể dùng Stream SSL listener, nhưng vẫn không tự parse HTTP |
| TLS passthrough | Có thể qua HTTP/stream tùy kiến trúc | Có thể chuyển tiếp TCP, hoặc route SNI với ssl_preread |
| UDP proxy | Không phải HTTP proxy thông thường | Có |
| Log theo từng HTTP request | Có | Không; log theo session/connection |

Không phải mọi cấu hình HTTP proxy đều cần dùng hết các tính năng trên. Bảng mô tả ranh giới chức năng quan trọng: HTTP module có request/response context; Stream module có connection/session context.

## 3. Rủi ro 1: tưởng rằng có thể định tuyến theo URI hoặc HTTP header

Một Stream listener TCP chỉ nhận connection. Ví dụ client gửi hai request trên cùng một kết nối HTTP/1.1:

~~~http
GET /images/logo.svg HTTP/1.1
Host: example.com
Connection: keep-alive

GET /api/orders HTTP/1.1
Host: example.com
Connection: keep-alive
~~~

Stream proxy không nhìn thấy hai URI như hai đối tượng định tuyến độc lập. Nó chọn upstream khi thiết lập connection và chuyển tiếp toàn bộ byte của connection đó tới peer đã chọn.

Nếu connection mang HTTP/2, một TCP connection có thể chứa nhiều HTTP/2 stream, mỗi stream có method/path riêng. Stream proxy vẫn nhìn thấy một TCP connection và không tự chọn một backend khác cho từng HTTP/2 stream.

**Hệ quả:** cấu hình L4 không thể thay thế location routing của HTTP. Không dùng Stream proxy để kỳ vọng:

- /api/ đi tới API backend.
- /images/ đi tới static backend.
- /admin/ đi tới admin backend.
- Request có cookie VIP đi tới một backend riêng.
- Method POST được xử lý khác GET.

Nếu cần các quyết định đó, dùng HTTP module hoặc một gateway hiểu giao thức ứng dụng.

### 3.1. Ngoại lệ có giới hạn: SNI preread

Với TLS passthrough, Nginx Stream có thể đọc một số thông tin từ TLS ClientHello qua ssl_preread module, ví dụ SNI và ALPN, mà không giải mã TLS.

~~~nginx
stream {
    map $ssl_preread_server_name $tls_backend {
        api.example.com    api_tls;
        files.example.com  files_tls;
        default            fallback_tls;
    }

    upstream api_tls {
        server 10.0.2.31:443;
    }

    upstream files_tls {
        server 10.0.2.32:443;
    }

    upstream fallback_tls {
        server 10.0.2.33:443;
    }

    server {
        listen 443;
        ssl_preread on;
        proxy_pass $tls_backend;
    }
}
~~~

Đây là routing theo **hostname trong TLS ClientHello**, không phải routing theo HTTP Host header, URI, cookie hoặc method. Nginx chưa giải mã TLS nên không thể đọc HTTP request bên trong.

SNI preread cũng có giới hạn: ClientHello có thể không có SNI; một số trường hợp dùng ECH có thể che hostname; ALPN chỉ cho biết giao thức được đề xuất/thương lượng ở TLS layer chứ không tiết lộ HTTP path. Cần có default upstream và kiểm thử client thực tế.

Nếu cần dùng ssl_preread, kiểm tra Nginx build/module. Module thường cần được bật khi build bằng tùy chọn Stream SSL preread tương ứng hoặc được cung cấp dưới dạng module động trong gói.

### 3.2. Không nhầm TLS SNI với HTTP Host

SNI xuất hiện trong TLS handshake, trước khi dữ liệu HTTP được gửi trong TLS. HTTP Host nằm bên trong HTTP request sau khi TLS được thiết lập.

Hai giá trị thường giống nhau nhưng không phải cùng một field và không nên mặc định luôn khớp. Nếu TLS kết thúc ở một thiết bị trước Nginx, Nginx Stream không thể đọc ClientHello đã đi qua thiết bị đó như một luồng TLS nguyên vẹn.

## 4. Rủi ro 2: tưởng rằng cân bằng tải diễn ra theo từng request

### 4.1. Stream chọn upstream cho connection

Trong Stream TCP proxy:

~~~nginx
stream {
    upstream app_tcp {
        least_conn;
        server 10.0.2.11:9000;
        server 10.0.2.12:9000;
    }

    server {
        listen 9000;
        proxy_pass app_tcp;
    }
}
~~~

Nginx chọn một upstream peer khi xử lý connection. Toàn bộ TCP byte stream của connection đó được chuyển tới peer đã chọn. Khi connection kết thúc, session kết thúc.

Nếu một connection giữ mở lâu, nó tiếp tục gắn với backend đó. least_conn trong Stream cân nhắc số connection/session đang hoạt động, không đếm số HTTP request hoặc số HTTP/2 RPC đang chạy bên trong connection.

### 4.2. HTTP proxy có thể chọn backend cho từng request

HTTP reverse proxy có request context. Một HTTP/1.1 keepalive connection từ client có thể mang nhiều request tuần tự; Nginx vẫn xử lý từng request và có thể chọn upstream theo chính sách HTTP. Với HTTP/2, nhiều request stream có thể đồng thời đi qua một connection TCP tới Nginx; HTTP module nhìn thấy các HTTP/2 request stream và xử lý theo semantics HTTP.

Điều này khác hẳn một Stream TCP proxy ở trước backend: nếu toàn bộ TCP connection HTTP/2 được chuyển tiếp nguyên vẹn qua Stream, các RPC/request bên trong connection cùng đi tới một backend.

~~~mermaid
flowchart TD
    C["Client TCP connection"] --> N{"Proxy layer"}
    N -->|"Stream L4"| S["Chọn backend một lần\ncho TCP connection"]
    S --> B1["Backend A\nmọi request/stream trên connection"]
    N -->|"HTTP L7"| H["Parse từng HTTP request/stream"]
    H --> R1["Request /api -> Backend A"]
    H --> R2["Request /images -> Backend B"]
    H --> R3["Request /admin -> Backend C"]
~~~

### 4.3. Hệ quả với connection dài và multiplexing

Một client HTTP/2 hoặc gRPC có thể tạo nhiều request/RPC trên một TCP connection. Nếu Stream proxy chọn backend A cho connection đó, tất cả các RPC multiplexed trên connection tiếp tục đi tới A.

Có thể xảy ra:

- Một backend nhận nhiều RPC hơn dù số TCP connection giữa các backend gần bằng nhau.
- Một connection dài chiếm tài nguyên backend trong thời gian dài.
- Số connection không phản ánh chính xác số request, số RPC hay mức CPU.
- Một tenant tạo ít connection nhưng mỗi connection có nhiều stream hoạt động, gây lệch tải.
- Đổi upstream policy không tự di chuyển những connection đang mở.

**Không đánh giá cân bằng tải L4 chỉ bằng số connection nếu workload bên trong mỗi connection có chi phí rất khác nhau.** Cần quan sát thêm active requests/streams, CPU, queue depth và latency ở ứng dụng.

### 4.4. Hash theo IP có thể gây lệch tải

Ví dụ:

~~~nginx
upstream tcp_by_client {
    hash $remote_addr consistent;

    server 10.0.2.11:9000;
    server 10.0.2.12:9000;
    server 10.0.2.13:9000;
}
~~~

Hash theo địa chỉ client có thể giữ các connection từ cùng một IP trên cùng backend. Nhưng nhiều người dùng có thể đi qua cùng NAT/proxy nên cùng IP; một client có thể mở nhiều connection; hoặc địa chỉ peer Nginx nhìn thấy là load balancer thay vì client gốc.

Nếu dùng địa chỉ từ PROXY protocol hoặc Stream RealIP, phải xác minh trust boundary trước. Hash theo client IP cũng không phải sticky session theo cookie: Stream không đọc cookie.

## 5. Rủi ro 3: coi một TCP connection là một HTTP request

HTTP có request/response lifecycle; TCP có byte stream lifecycle.

Một TCP connection có thể:

- Mang một HTTP request rồi đóng.
- Mang nhiều HTTP/1.1 request trên keepalive.
- Mang nhiều HTTP/2 stream đồng thời.
- Mang WebSocket sau HTTP Upgrade.
- Mang một phiên SSH hoặc database kéo dài.
- Mang TLS records mà proxy không giải mã.

Một Stream session không có khái niệm HTTP request count. Nó không biết một request kết thúc ở byte nào nếu không parse giao thức ứng dụng.

### 5.1. Không áp dụng request timeout vào connection timeout

HTTP module có các directive như:

- proxy_connect_timeout: thời gian kết nối upstream.
- proxy_send_timeout: khoảng chờ giữa các lần ghi request tới upstream.
- proxy_read_timeout: khoảng chờ giữa các lần đọc response từ upstream.
- send_timeout: khoảng chờ giữa các lần ghi response tới client.

Stream module có các directive riêng:

- proxy_connect_timeout: thời gian kết nối upstream.
- proxy_timeout: khoảng chờ giữa các thao tác đọc/ghi liên tiếp trên kết nối proxy.
- proxy_half_close: điều khiển xử lý half-closed TCP connection ở phiên bản hỗ trợ.
- proxy_socket_keepalive: bật SO_KEEPALIVE trên socket kết nối upstream.

Tên directive tương tự không có nghĩa chúng dùng cùng context hoặc có cùng phạm vi. proxy_read_timeout là directive HTTP; proxy_timeout là directive Stream.

### 5.2. Timeout khoảng im lặng không phải tuổi thọ tổng

Trong HTTP proxy, proxy_read_timeout là khoảng thời gian tối đa giữa hai lần đọc liên tiếp từ upstream, không phải thời gian tối đa cho toàn bộ response.

Trong Stream, proxy_timeout cũng giới hạn khoảng thời gian giữa các thao tác đọc/ghi liên tiếp trong một kết nối proxy, không phải tổng tuổi thọ của TCP session.

Ví dụ Stream:

~~~nginx
stream {
    server {
        listen 9000;
        proxy_pass tcp_backend;
        proxy_connect_timeout 3s;
        proxy_timeout 10m;
    }
}
~~~

Một connection có thể sống lâu hơn 10 phút nếu dữ liệu tiếp tục được truyền và không có khoảng im lặng vượt timeout. Một connection không truyền dữ liệu trong khoảng timeout có thể bị đóng dù ứng dụng vẫn coi phiên đó là hợp lệ.

### 5.3. TCP keepalive không phải application heartbeat

proxy_socket_keepalive on; bật TCP keepalive socket ở chặng Nginx → upstream. Đây là cơ chế kernel kiểm tra peer ở tầng TCP theo các tham số hệ điều hành.

Nó không tương đương với:

- HTTP ping endpoint.
- WebSocket Ping/Pong.
- gRPC heartbeat message.
- Database query kiểm tra ứng dụng.
- Một HTTP request mới.

TCP keepalive có thể giúp phát hiện peer chết sau các khoảng thời gian kernel cấu hình, nhưng không chứng minh backend còn xử lý request nghiệp vụ bình thường.

## 6. Rủi ro 4: chờ HTTP status hoặc HTTP error từ Stream proxy

HTTP proxy có thể nhận và chuyển tiếp status như 200, 301, 404, 500 hoặc tạo một số lỗi gateway như 502/504 khi upstream gặp sự cố.

Stream proxy không tạo HTTP response status chỉ vì nó là proxy. Nó có thể:

- Không thiết lập được kết nối tới upstream.
- Đóng hoặc reset kết nối.
- Chuyển tiếp dữ liệu TCP nhận được.
- Ghi trạng thái session trong Stream access log.

Biến $status trong Stream log là trạng thái xử lý session của Nginx, không phải HTTP status line mà client nhận. Ví dụ một dòng log có status=200 không chứng minh ứng dụng bên trong TCP trả HTTP 200; nó chỉ thể hiện trạng thái Stream session theo semantics của module.

Nếu client gửi HTTP qua Stream proxy, backend HTTP vẫn có thể trả HTTP 404 hoặc 500 dưới dạng bytes. Nhưng Stream proxy không hiểu đó là status và không thể tự quyết định retry, cache hoặc sửa response dựa trên status đó.

### 6.1. TCP connect thành công chưa chứng minh ứng dụng sẵn sàng

Một cổng TCP có thể accept connection dù:

- Ứng dụng chưa khởi tạo xong.
- Database chưa kết nối được.
- Worker pool đã cạn.
- API dependency đang lỗi.
- Service trả HTTP 500 cho mọi request.
- gRPC service chưa đăng ký đúng method.

Health check TCP chỉ chứng minh có thể thiết lập kết nối ở tầng transport. Muốn xác minh nghiệp vụ, cần health endpoint hoặc health check hiểu giao thức ứng dụng.

## 7. Rủi ro 5: retry và failover không thể replay một TCP session

### 7.1. Stream proxy retry ở thời điểm kết nối

Stream upstream có thể cấu hình passive failure handling và chuyển sang peer khác khi kết nối tới peer được chọn không thiết lập được, tùy cấu hình proxy_next_upstream, số lần thử và cửa sổ thời gian.

~~~nginx
stream {
    upstream tcp_app {
        server 10.0.2.11:9000 max_fails=2 fail_timeout=10s;
        server 10.0.2.12:9000 max_fails=2 fail_timeout=10s;
    }

    server {
        listen 9000;
        proxy_pass tcp_app;

        proxy_connect_timeout 2s;
        proxy_next_upstream on;
        proxy_next_upstream_tries 2;
        proxy_next_upstream_timeout 5s;
    }
}
~~~

Các directive retry cần kiểm tra theo phiên bản và loại upstream. Chúng hỗ trợ chọn peer khác khi kết nối upstream không thành công trong phạm vi điều kiện cho phép.

### 7.2. Không thể chuyển một TCP session đang hoạt động sang backend khác

Giả sử client đã kết nối backend A và đã gửi một phần dữ liệu:

1. Backend A nhận một phần request hoặc transaction.
2. Backend A cập nhật trạng thái nội bộ.
3. Kết nối bị đứt.
4. Nginx không thể biết chính xác backend đã xử lý tới đâu.
5. Nginx không thể tự tạo lại session trên backend B và tiếp tục từ đúng byte/transaction state.

TCP sequence number, receive window, socket state, TLS state, database protocol state và application session state gắn với kết nối đã thiết lập. Chuyển sang backend khác không phải thao tác thay địa chỉ peer đơn giản.

**Failover khi chưa kết nối upstream khác với khôi phục một session đã bắt đầu.** Đối với session đang chạy, client hoặc ứng dụng cần reconnect và có protocol-level recovery nếu muốn tiếp tục.

### 7.3. Retry HTTP cũng có giới hạn

HTTP proxy có nhiều thông tin hơn về request và response, nhưng retry vẫn không luôn an toàn. Nếu một POST đã được backend xử lý và commit nhưng response bị mất, retry có thể thực hiện side effect lần thứ hai.

Với HTTP, có thể dùng idempotency key, transaction ID, deduplication và retry policy theo method/nghiệp vụ. Với Stream TCP, Nginx không biết method hoặc idempotency semantics để tự quyết định replay an toàn.

### 7.4. Retry storm

Nếu client, Nginx, load balancer và ứng dụng đều retry độc lập, một backend chậm có thể nhận nhiều lần cùng một tác vụ. Khi lỗi xảy ra trên diện rộng, số request có thể tăng nhanh và làm sự cố nặng hơn.

Cần xác định một retry budget, backoff, jitter, deadline và giới hạn số lần thử. Không tăng retry count chỉ vì kết nối bị đóng.

## 8. Rủi ro 6: nhầm health check L4 với readiness L7

Nginx Stream Open Source có thể dùng passive health checking thông qua kết quả kết nối và các tham số upstream như max_fails và fail_timeout (trừ trường hợp cấu hình đặc biệt như chỉ có một server, nơi một số quy tắc passive failure không áp dụng như với nhóm nhiều peer).

~~~nginx
stream {
    upstream tcp_service {
        server 10.0.2.11:9000 max_fails=3 fail_timeout=15s;
        server 10.0.2.12:9000 max_fails=3 fail_timeout=15s;
    }

    server {
        listen 9000;
        proxy_pass tcp_service;
    }
}
~~~

Passive health check quan sát lỗi xảy ra trong các lần proxy thực tế. Nó không tự gửi HTTP GET /health tới backend.

Nginx Plus cung cấp active health checks cho Stream; khả năng và cú pháp cụ thể phụ thuộc phiên bản và loại protocol được hỗ trợ. Nếu yêu cầu kiểm tra trạng thái nghiệp vụ, cần thiết kế health check phù hợp hoặc dùng hệ thống điều phối/monitoring có khả năng kiểm tra ứng dụng.

| Kiểm tra | Điều nó chứng minh | Điều nó không chứng minh |
| --- | --- | --- |
| TCP connect | Cổng backend có thể nhận kết nối | HTTP route, database query hay business operation hoạt động |
| TLS handshake | TLS endpoint hoàn tất handshake | Ứng dụng phía sau trả dữ liệu đúng |
| HTTP GET /health | HTTP endpoint trả trạng thái mong muốn | Mọi transaction hoặc dependency đều khỏe |
| gRPC health check | Service health protocol trả trạng thái | Tất cả method nghiệp vụ đều đúng |
| Synthetic transaction | Một luồng nghiệp vụ thử nghiệm hoàn tất | Mọi tenant/user và mọi đường đi đều khỏe |

Đừng gắn nhãn một backend là healthy chỉ vì TCP port accept connection khi hệ thống cần readiness ở tầng ứng dụng.

## 9. Rủi ro 7: tưởng rằng Stream proxy có thể sửa header, cookie hoặc xác thực HTTP

Stream proxy không có HTTP request/response context. Vì vậy các directive HTTP như:

- proxy_set_header
- proxy_hide_header
- proxy_cookie_domain
- proxy_cookie_path
- proxy_cache
- proxy_cache_bypass
- proxy_no_cache
- proxy_redirect
- proxy_intercept_errors

không phải bộ công cụ của Stream context.

Trong Stream, proxy_pass có nghĩa chuyển tiếp connection tới upstream; trong HTTP, proxy_pass có nghĩa chuyển tiếp HTTP request tới upstream. Cùng tên nhưng semantics và context khác nhau.

### 9.1. X-Forwarded-For không tự xuất hiện

HTTP reverse proxy có thể thêm:

~~~nginx
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Real-IP $remote_addr;
~~~

Stream proxy không thể thêm các HTTP headers này vào một raw TCP session. Nếu backend TCP hỗ trợ PROXY protocol, có thể gửi metadata kết nối bằng:

~~~nginx
stream {
    server {
        listen 9000;
        proxy_pass tcp_backend;
        proxy_protocol on;
    }
}
~~~

Backend phải parse PROXY protocol trước payload. Nếu backend không hỗ trợ, header sẽ trở thành dữ liệu rác đối với giao thức ứng dụng.

### 9.2. Không thể xác thực theo cookie/session bằng Stream

Một Stream listener có thể giới hạn địa chỉ nguồn bằng allow/deny, giới hạn connection hoặc dùng thông tin TLS preread cho routing. Nó không thể đọc cookie HTTP để xác định user hoặc kiểm tra JWT trong Authorization header.

Nếu yêu cầu authorization theo user, role, tenant hoặc resource, hãy đặt một HTTP-aware gateway/application ở vị trí có thể parse request. IP ACL ở L4 không thay thế authorization ở L7.

## 10. Rủi ro 8: nhầm rate limit và connection limit

Một HTTP client có thể gửi nhiều request qua một keepalive connection. Một HTTP/2 connection có thể đồng thời mang nhiều request streams.

- HTTP limit_req giới hạn tốc độ request theo key.
- HTTP limit_conn giới hạn số request đang được xử lý đồng thời theo key; với HTTP/2 và HTTP/3, mỗi request đồng thời được tính như một connection cho mục đích giới hạn này.
- Stream limit_conn giới hạn số TCP connections hoặc UDP sessions theo key trong Stream context.
- Stream connection limit không đếm từng HTTP request hoặc gRPC message nằm trong TCP connection.

Ví dụ Stream:

~~~nginx
stream {
    limit_conn_zone $binary_remote_addr zone=per_ip:10m;

    server {
        listen 9000;
        limit_conn per_ip 20;
        proxy_pass tcp_backend;
    }
}
~~~

Cấu hình trên giới hạn số connection/session theo địa chỉ key được chọn. Nếu nhiều user nằm sau cùng NAT, họ có thể cùng chia sẻ một IP và bị giới hạn chung. Nếu proxy phía trước không truyền client address đáng tin cậy, Nginx có thể chỉ nhìn thấy IP của load balancer và gom mọi client vào cùng key.

Không coi connection limit là request rate limit. Một connection có thể gửi hàng nghìn request hoặc message trong thời gian sống của nó. Muốn giới hạn HTTP request, RPC method hoặc message rate, cần enforcement ở tầng hiểu được các đơn vị đó.

## 11. Rủi ro 9: tưởng TLS passthrough đồng nghĩa TLS termination

Hai cấu hình có mục tiêu khác nhau:

### 11.1. TLS passthrough

Nginx Stream chuyển tiếp TCP bytes có chứa TLS handshake và TLS records tới backend. Nginx không giải mã payload TLS.

~~~nginx
stream {
    upstream tls_backend {
        server 10.0.2.20:443;
    }

    server {
        listen 443;
        proxy_pass tls_backend;
        proxy_connect_timeout 3s;
        proxy_timeout 1h;
    }
}
~~~

Backend sở hữu certificate và xử lý TLS. Nginx không thể đọc HTTP path, Authorization, cookie hoặc response status bên trong TLS.

### 11.2. SNI routing nhưng vẫn passthrough

~~~nginx
stream {
    map $ssl_preread_server_name $backend {
        app.example.com app_tls;
        admin.example.com admin_tls;
        default fallback_tls;
    }

    upstream app_tls {
        server 10.0.2.21:443;
    }

    upstream admin_tls {
        server 10.0.2.22:443;
    }

    upstream fallback_tls {
        server 10.0.2.23:443;
    }

    server {
        listen 443;
        ssl_preread on;
        proxy_pass $backend;
    }
}
~~~

Nginx chỉ đọc metadata TLS ClientHello để chọn backend. Certificate vẫn do backend cung cấp; Nginx không thể route theo HTTP URI.

### 11.3. TLS termination ở Stream

Stream có thể kết thúc TLS trên listener:

~~~nginx
stream {
    server {
        listen 443 ssl;
        ssl_certificate     /etc/nginx/tls/site.crt;
        ssl_certificate_key /etc/nginx/tls/site.key;

        proxy_pass 10.0.2.20:8080;
    }
}
~~~

TLS được giải mã tại Nginx Stream, nhưng Stream vẫn không trở thành HTTP module. Nó chuyển tiếp byte plaintext tới upstream theo connection. Nếu cần route theo URI, sửa HTTP headers, cache response hoặc auth theo request, cần HTTP module hoặc gateway L7.

Có thể cấu hình TLS cả chặng upstream riêng bằng các directive Stream SSL như proxy_ssl on;, certificate trust và SNI theo nhu cầu. TLS phía client và TLS phía upstream là hai cấu hình riêng.

### 11.4. Rủi ro bảo mật

TLS passthrough giữ TLS tới backend, nhưng Nginx không thể áp dụng HTTP WAF, kiểm tra path, xóa header hoặc xác thực token bên trong. TLS termination tại Nginx cho phép kiểm tra plaintext ở tầng trên chỉ khi dùng một thành phần hiểu giao thức đó; Stream module vẫn không tự cung cấp đầy đủ HTTP security policy.

## 12. Rủi ro 10: nhầm WebSocket/gRPC transport với semantics ứng dụng

WebSocket và gRPC có thể chạy qua TCP, nhưng giao thức ứng dụng của chúng khác nhau.

### 12.1. WebSocket

Một WebSocket session bắt đầu bằng HTTP Upgrade handshake, sau đó dùng frames hai chiều trên connection.

- Stream TCP proxy có thể chuyển tiếp byte của WebSocket.
- Stream không tự kiểm tra path của Upgrade request, Origin, Cookie hay header Upgrade.
- Stream không thêm Upgrade/Connection headers.
- Stream không quan sát WebSocket close code, Ping/Pong frame hay message type ở tầng ứng dụng.

Nếu cần route theo path, xử lý Upgrade headers, auth hoặc log HTTP handshake, dùng HTTP reverse proxy. Nếu cần passthrough thuần TCP và backend tự xử lý toàn bộ handshake, Stream có thể phù hợp.

### 12.2. gRPC

gRPC native dùng HTTP/2, method path và trailers chứa grpc-status.

- Stream có thể chuyển tiếp TCP connection mang HTTP/2/gRPC.
- Stream không định tuyến theo /package.Service/Method.
- Stream không đọc grpc-status trailers hoặc phân biệt unary với streaming RPC.
- Một HTTP/2 TCP connection có thể multiplex nhiều RPC; Stream giữ toàn bộ connection ở một backend.

Nếu cần gRPC-aware routing hoặc grpc_pass, dùng HTTP module với hỗ trợ HTTP/2 và gRPC proxy directives. Nếu chỉ cần TCP passthrough tới một gRPC endpoint, Stream có thể chuyển tiếp connection nhưng ứng dụng/backend phải xử lý protocol.

## 13. Rủi ro 11: áp dụng HTTP caching vào TCP session

HTTP response cache lưu representation theo cache key, method, status, headers, freshness và các điều kiện liên quan. Một response GET public có thể được tái sử dụng cho request phù hợp.

Stream proxy không biết payload TCP có phải GET hay không, không biết response kết thúc ở đâu theo HTTP semantics và không biết Cache-Control, ETag, Vary hoặc Set-Cookie.

Vì vậy không có ý nghĩa khi đặt kỳ vọng:

- Cache response theo URI.
- Cache riêng GET nhưng bỏ qua POST.
- Tôn trọng Cache-Control: private/no-store.
- Revalidate bằng If-None-Match.
- Trả stale HTTP response khi backend lỗi.
- Tách cache theo Authorization hoặc cookie.

Nếu cần cache HTTP response, dùng HTTP proxy cache hoặc CDN/cache layer hiểu HTTP. Với TCP protocol riêng, caching phải được triển khai trong ứng dụng hoặc một proxy chuyên dụng hiểu protocol đó.

## 14. Rủi ro 12: UDP không phải TCP connection rút gọn

Nginx Stream cũng có thể proxy UDP:

~~~nginx
stream {
    upstream dns_nodes {
        server 10.0.2.31:53;
        server 10.0.2.32:53;
    }

    server {
        listen 5353 udp;
        proxy_pass dns_nodes;
        proxy_timeout 5s;
        proxy_responses 1;
    }
}
~~~

UDP không thiết lập TCP handshake, không có byte stream có thứ tự và không có FIN/RST. Nginx quản lý pseudo-session theo đặc điểm của traffic UDP để chuyển tiếp datagram và response theo cấu hình.

Một datagram thường tương ứng một đơn vị message ở tầng UDP, nhưng không đồng nghĩa với một HTTP request hoặc một transaction nghiệp vụ. Một ứng dụng UDP có thể gửi nhiều datagram cho một transaction, hoặc một datagram chứa nhiều trường dữ liệu theo protocol riêng.

proxy_responses trong Stream UDP kiểm soát số datagram response mà Nginx mong đợi từ upstream trước khi kết thúc pseudo-session. Nó không phải số HTTP response và không thay thế sequence number, transaction ID hoặc timeout của protocol ứng dụng.

UDP proxy không thể cung cấp bảo đảm delivery, ordering hay retransmission như TCP. Ứng dụng phải tự xử lý mất gói, duplicate, timeout và correlation nếu protocol yêu cầu.

### 14.1. DNS minh họa

Một DNS query UDP là một datagram; DNS response là datagram khác. Nginx Stream không phân tích QNAME, record type hoặc RCODE chỉ vì traffic đi qua cổng 53. Nếu cần routing theo tên miền trong DNS question, filtering record hoặc cache DNS, cần một DNS-aware resolver/proxy.

Không nhầm TLS SNI preread với DNS query inspection. Chúng là hai giao thức và hai điểm quan sát khác nhau.

## 15. Rủi ro 13: log Stream không thể thay log HTTP access

HTTP access log có thể ghi:

- Request method và URI.
- HTTP status.
- Request length và response length.
- Request time, upstream response time.
- Cache status.
- Host, referer, user agent và các header được chọn.

Stream access log ghi thông tin session/connection như:

- Địa chỉ peer và port.
- Protocol TCP/UDP.
- Trạng thái session của Stream module.
- Bytes received/sent.
- Session duration.
- Upstream address và upstream connect/session timing nếu cấu hình biến phù hợp.
- PROXY protocol address nếu listener nhận header.

Ví dụ:

~~~nginx
stream {
    log_format tcp_session
        'client=$remote_addr:$remote_port '
        'protocol=$protocol status=$status '
        'received=$bytes_received sent=$bytes_sent '
        'session_time=$session_time '
        'upstream=$upstream_addr '
        'upstream_connect=$upstream_connect_time '
        'upstream_session=$upstream_session_time';

    server {
        listen 9000;
        access_log /var/log/nginx/stream-access.log tcp_session;
        proxy_pass tcp_backend;
    }
}
~~~

Một dòng Stream log thường được ghi khi session kết thúc. Với connection dài hàng giờ, log cuối có thể chưa xuất hiện trong lúc session đang mở. Cần metrics live và telemetry ở ứng dụng để biết số request, số RPC, số message, lỗi nghiệp vụ và latency trong session.

### 15.1. Stream status không phải HTTP status

Biến $status trong Stream access log thể hiện kết quả session theo Nginx Stream module. Nó không phải HTTP status code bên trong payload. Nếu ứng dụng trả HTTP 500 nhưng TCP connection vẫn truyền bình thường rồi đóng, Stream log có thể không biểu diễn HTTP 500.

Để quan sát HTTP status, cần log tại HTTP module hoặc backend HTTP application.

### 15.2. Đếm bytes không phải đo request throughput

$bytes_received và $bytes_sent cho biết byte ở session. Chúng không cho biết có bao nhiêu HTTP request, gRPC message hoặc transaction bên trong. Compression, framing, TLS overhead và protocol metadata cũng làm byte count khác payload nghiệp vụ.

## 16. Rủi ro 14: ACL theo IP không thay thế authorization

Stream access module hỗ trợ allow/deny theo địa chỉ client:

~~~nginx
stream {
    server {
        listen 9000;

        allow 10.0.0.0/8;
        deny all;

        proxy_pass tcp_backend;
    }
}
~~~

Đây là kiểm soát truy cập ở tầng mạng. Nó hữu ích để giới hạn nguồn kết nối tới service nội bộ, nhưng không trả lời các câu hỏi:

- Người dùng đã đăng nhập chưa?
- User có quyền đọc record này không?
- Token đã hết hạn chưa?
- Tenant nào được phép gọi method này?
- HTTP request có CSRF/CORS policy phù hợp không?
- Client có được phép thực hiện thao tác ghi hay không?

Nếu Nginx đứng sau load balancer, $remote_addr có thể là địa chỉ load balancer. Có thể dùng PROXY protocol và Stream RealIP để nhận client address, nhưng chỉ tin đúng sender được phép gửi header. Nếu tin địa chỉ từ nguồn không xác thực, ACL có thể bị bypass bằng IP giả.

## 17. Rủi ro 15: dùng nhầm directive giữa HTTP và Stream context

Một số directive có tên giống nhau nhưng thuộc module/context khác nhau:

| Mục đích | HTTP module | Stream module |
| --- | --- | --- |
| Chuyển tiếp | proxy_pass http://... | proxy_pass ... trong stream |
| Kết nối upstream | proxy_connect_timeout | proxy_connect_timeout |
| Timeout đọc/ghi | proxy_read_timeout, proxy_send_timeout | proxy_timeout |
| Gửi IP client | proxy_set_header X-Forwarded-For ... | proxy_protocol on nếu upstream hiểu PROXY protocol |
| Cache | proxy_cache, proxy_cache_path | Không có HTTP response cache tương đương |
| Request rate limit | limit_req | Không đếm HTTP request bên trong connection |
| Connection limit | limit_conn | limit_conn trong Stream context |
| TLS | HTTP server SSL directives | Stream listener SSL và Stream proxy SSL directives |
| Log | HTTP request access log | Stream session access log |

Cùng tên directive không bảo đảm cùng context. Ví dụ proxy_connect_timeout tồn tại trong cả hai module nhưng các directive khác có thể không dùng được trong context tương ứng.

Một cấu hình sai context có thể khiến nginx -t báo lỗi như:

~~~text
"proxy_read_timeout" directive is not allowed here
"proxy_set_header" directive is not allowed here
"proxy_cache" directive is not allowed here
~~~

Đừng sửa bằng cách chuyển directive vào một block ngẫu nhiên. Xác định traffic đang được xử lý bởi HTTP hay Stream, rồi dùng đúng module và tài liệu tương ứng.

## 18. Chọn L4, L7 hay kết hợp cả hai?

### 18.1. Khi chọn Stream L4

Stream phù hợp khi:

- Cần TCP/UDP proxy cho database, SMTP, SSH, DNS hoặc protocol riêng.
- Cần TLS passthrough để backend giữ certificate và kết thúc TLS.
- Cần route theo địa chỉ/cổng hoặc SNI preread.
- Cần proxy một connection dài mà không thay đổi payload.
- Không cần đọc URI, cookie, HTTP status hoặc body.

### 18.2. Khi chọn HTTP L7

HTTP reverse proxy phù hợp khi:

- Cần virtual host theo Host.
- Cần location theo URI.
- Cần route theo method, header hoặc cookie.
- Cần HTTP auth, CORS, redirect, response header policy.
- Cần cache HTTP response.
- Cần định tuyến gRPC theo method path hoặc xử lý WebSocket handshake.
- Cần log từng HTTP request/status/latency.

### 18.3. Khi kết hợp L4 và L7

Có thể dùng L4 ở biên để tiếp nhận traffic, sau đó chuyển tới HTTP gateway ở bên trong:

~~~mermaid
flowchart LR
    C["Client"] --> L4["Nginx Stream\nTCP/TLS ingress"]
    L4 --> L7["Nginx HTTP\nTLS termination / routing"]
    L7 --> A["API backend"]
    L7 --> S["Static content"]
    L7 --> G["gRPC service"]
~~~

Ví dụ:

- Stream nhận TCP/443 và dùng SNI preread để chọn một cụm HTTP gateway.
- HTTP gateway kết thúc TLS và route theo Host/URI.
- HTTP module áp dụng cache/auth/header policy.
- Backend nhận request đã được định tuyến theo semantics ứng dụng.

Một tầng L4 bổ sung cũng làm tăng một hop, một connection và một tập timeout/log riêng. Chỉ thêm khi có lợi ích rõ như TLS passthrough, tập trung listener, protocol multiplexing ở mức SNI hoặc yêu cầu mạng.

### 18.4. Ma trận quyết định

| Yêu cầu | L4 Stream | HTTP L7 |
| --- | --- | --- |
| Proxy PostgreSQL/SSH/raw TCP | Phù hợp | Không phù hợp |
| Proxy UDP/DNS datagram | Phù hợp | Không phù hợp |
| Route theo URI | Không | Phù hợp |
| Route theo HTTP Host header | Không | Phù hợp |
| Route theo TLS SNI mà không decrypt | Có với ssl_preread | Cần kết thúc TLS hoặc một tầng TLS-aware |
| Route theo cookie/JWT | Không | Phù hợp khi cấu hình auth/gateway |
| Cache GET response | Không | Có |
| Giới hạn số TCP connection | Có | Có |
| Giới hạn HTTP request rate | Không theo từng request bên trong TCP | Có |
| Kiểm tra HTTP health endpoint | Không tự hiểu HTTP | Có thể qua HTTP-aware health check/gateway |
| Log HTTP method/status | Không | Có |
| Giữ TLS end-to-end tới backend | Có | Thường kết thúc TLS tại HTTP proxy, có thể mã hóa lại upstream |

## 19. Lab: cùng một HTTP service qua HTTP proxy và Stream proxy

Lab giúp quan sát khác biệt quan trọng: HTTP proxy trả được header debug và có thể route theo path; Stream proxy chỉ chuyển tiếp TCP connection, nên không tạo X-Cache-Status hay X-Forwarded-For.

Mô hình:

~~~mermaid
flowchart TD
    C["curl client"] --> H["Nginx HTTP :18080"]
    C --> S["Nginx Stream :18443"]
    H --> A["Node HTTP backend :18081"]
    S --> A
~~~

**Điều kiện:** Linux lab có Nginx build với HTTP và Stream modules, Node.js, curl và quyền tạo cấu hình thử nghiệm. Các cổng 18080, 18081 và 18443 chưa bị chiếm. Lab chỉ bind loopback.

### 19.1. Tạo HTTP backend có bộ đếm

Tạo thư mục lab và file server.js:

~~~bash
mkdir -p nginx-l4-l7-lab
cd nginx-l4-l7-lab
~~~

~~~javascript
const http = require("node:http");

let count = 0;

const server = http.createServer((req, res) => {
  count += 1;

  res.writeHead(200, {
    "Content-Type": "application/json",
    "X-Origin-Count": String(count)
  });

  res.end(JSON.stringify({
    method: req.method,
    url: req.url,
    host: req.headers.host,
    forwardedFor: req.headers["x-forwarded-for"] || null,
    count
  }) + "\n");
});

server.listen(18081, "127.0.0.1", () => {
  console.log("HTTP origin listening on 127.0.0.1:18081");
});
~~~

Chạy:

~~~bash
node server.js
~~~

Backend phản hồi thông tin method, URL, Host, X-Forwarded-For và bộ đếm request.

### 19.2. Cấu hình HTTP reverse proxy

Trong context http:

~~~nginx
upstream lab_http_backend {
    server 127.0.0.1:18081;
}

server {
    listen 127.0.0.1:18080;
    server_name l7.lab.test;

    location /api/ {
        proxy_pass http://lab_http_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        add_header X-Proxy-Layer "HTTP-L7" always;
    }

    location /admin/ {
        return 403;
    }
}
~~~

Ở đây Nginx có thể route theo /api/ và từ chối /admin/. HTTP module thêm header X-Forwarded-For để backend quan sát địa chỉ client theo policy.

### 19.3. Cấu hình Stream TCP proxy

Trong context stream:

~~~nginx
upstream lab_stream_backend {
    server 127.0.0.1:18081;
}

server {
    listen 127.0.0.1:18443;
    proxy_connect_timeout 2s;
    proxy_timeout 30s;
    proxy_pass lab_stream_backend;
}
~~~

Stream proxy chuyển tiếp TCP connection tới cùng Node HTTP backend. Nó không thêm X-Forwarded-For, không thêm X-Proxy-Layer và không route theo /api/ hay /admin/.

Nginx phải có Stream module và cấu hình stream block ở đúng vị trí trong nginx.conf. Không đặt stream block bên trong http block.

### 19.4. Kiểm tra cấu hình

~~~bash
sudo nginx -t
sudo systemctl reload nginx
sudo ss -ltnp
~~~

Chỉ reload khi nginx -t thành công. Nếu chạy Nginx trong container không dùng systemd, dùng cơ chế quản lý của môi trường đó.

Xác nhận:

- HTTP proxy lắng nghe 127.0.0.1:18080.
- Node origin lắng nghe 127.0.0.1:18081.
- Stream proxy lắng nghe 127.0.0.1:18443.

### 19.5. Gọi HTTP proxy

~~~bash
curl -i http://127.0.0.1:18080/api/orders
~~~

Kỳ vọng:

- HTTP status 200.
- Header X-Proxy-Layer: HTTP-L7.
- Backend nhận URL /api/orders.
- Backend có thể nhận X-Forwarded-For.
- Response JSON có method, URL, Host và count.

Thử path bị từ chối:

~~~bash
curl -i http://127.0.0.1:18080/admin/settings
~~~

Nginx HTTP module trả HTTP 403 do location /admin/.

### 19.6. Gọi cùng HTTP backend qua Stream proxy

~~~bash
curl -i http://127.0.0.1:18443/api/orders
~~~

Kỳ vọng:

- Backend vẫn trả HTTP 200 vì payload HTTP được chuyển tiếp nguyên vẹn.
- Không có header X-Proxy-Layer: HTTP-L7.
- Backend không nhận X-Forwarded-For do Stream proxy không thêm HTTP header.
- URL /api/orders được backend xử lý, nhưng Stream không biết đó là URI.

Thử path /admin/settings qua Stream:

~~~bash
curl -i http://127.0.0.1:18443/admin/settings
~~~

Nếu backend Node xử lý mọi path, request vẫn có thể trả HTTP 200. Stream proxy không áp dụng location /admin/ của HTTP server block vì request đi qua listener Stream khác.

Đây là phép thử trọng tâm: cùng một HTTP service vẫn có thể hoạt động qua TCP proxy, nhưng các policy L7 của HTTP server block không áp dụng trên đường Stream.

### 19.7. So sánh bộ đếm backend

Gọi lần lượt các URL qua hai listener và quan sát X-Origin-Count. Backend tăng bộ đếm cho mỗi HTTP request thực sự tới nó.

- HTTP proxy xử lý từng request và có thể áp dụng route/policy theo URI.
- Stream proxy chuyển tiếp connection; HTTP request bên trong vẫn được backend xử lý, nhưng Stream không đọc method/path.
- Nếu tái sử dụng một TCP connection, Stream giữ connection đó ở một upstream; nó không chọn backend mới cho từng request bên trong.

### 19.8. Kiểm tra keepalive và connection dài

Có thể dùng curl verbose để quan sát kết nối và thử nhiều request. Với HTTP/1.1, client có thể giữ kết nối mở; với HTTP/2, một TCP connection có thể multiplex nhiều stream nếu frontend hỗ trợ.

Để chứng minh khác biệt về đơn vị cân bằng tải, tạo hai backend Node riêng biệt trên hai cổng, cấu hình upstream có hai server, rồi gửi nhiều request:

- Qua HTTP module, Nginx xử lý từng HTTP request và có thể phân phối request theo upstream policy.
- Qua Stream module, Nginx chọn peer cho TCP connection; nhiều request trên cùng connection đi tới cùng peer.
- Khi tạo connection mới, Stream có thể chọn peer khác theo policy.

Không suy ra phân phối hoàn hảo chỉ từ vài request vì thuật toán, keepalive, connection lifetime và trạng thái peer ảnh hưởng kết quả.

### 19.9. Dọn dẹp lab

- Gỡ server block HTTP và Stream thử nghiệm khỏi cấu hình include.
- Chạy nginx -t và reload đúng instance.
- Dừng Node.js backend.
- Xóa thư mục lab và log thử nghiệm.
- Xác nhận không còn listener loopback 18080, 18081 hoặc 18443.
- Không thay đổi cấu hình production khi chạy lab.

## 20. Chẩn đoán theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| Stream proxy không route /api và /admin riêng | Stream không parse URI. | Kiểm tra listener thuộc stream hay http context. |
| Backend không thấy X-Forwarded-For | Stream không thêm HTTP headers. | Dùng HTTP module hoặc PROXY protocol nếu backend hỗ trợ. |
| Nginx báo directive HTTP không được phép ở đây | Đặt proxy_set_header, proxy_cache hoặc proxy_read_timeout trong stream. | Kiểm tra module/context và dùng directive đúng. |
| Một backend nhận nhiều HTTP/2 RPC | Stream cân bằng tải theo TCP connection, không theo từng RPC. | Quan sát số connection, active streams và backend metrics. |
| TCP connect thành công nhưng API trả lỗi | L4 chỉ chứng minh transport connect được. | Gọi health endpoint hoặc synthetic transaction ở L7. |
| Stream log status=200 nhưng API báo lỗi | Stream status không phải HTTP status. | Kiểm tra HTTP access log/backend log. |
| Client không nhận HTTP 502/504 từ Stream | Stream proxy không tự tạo HTTP gateway response. | Kiểm tra socket close/reset và error log; backend có thể tự gửi HTTP status. |
| Stream connection đóng sau khoảng im lặng | proxy_timeout hết khoảng chờ I/O. | Kiểm tra khoảng idle và heartbeat của protocol. |
| Kết nối sống lâu dù vượt proxy_timeout | Có dữ liệu tiếp tục được truyền trước khi idle gap timeout. | Phân biệt idle timeout với tổng session lifetime. |
| Retry không khôi phục phiên database | TCP session state không thể replay sang peer mới. | Thiết kế reconnect/resume ở client/application. |
| Nginx route TLS theo SNI nhưng không theo path | ssl_preread chỉ đọc ClientHello metadata. | Kết thúc TLS và dùng HTTP routing nếu cần URI. |
| IP ACL chặn nhiều user sau NAT | Nhiều user chia sẻ một địa chỉ peer. | Chọn key phù hợp, tin PROXY protocol đúng nguồn hoặc xác thực ở L7. |
| limit_conn không giới hạn request rate | Directive đếm connection/session, không đếm request HTTP bên trong. | Dùng limit_req ở HTTP hoặc rate limit trong application. |
| UDP query không nhận response | Upstream, timeout, proxy_responses hoặc protocol mismatch. | Kiểm tra datagram path và semantics của UDP service. |
| WebSocket handshake lỗi qua Stream | Backend/Client không thống nhất TLS, Upgrade hoặc đường đi. | Kiểm tra byte stream, TLS termination và HTTP handshake tại endpoint. |
| gRPC RPC bị dồn vào một backend | Một HTTP/2 connection mang nhiều RPC qua cùng Stream peer. | Dùng HTTP gRPC-aware proxy nếu cần method-level routing. |

### 20.1. Quy trình xác định nhầm tầng

Khi một kỳ vọng không hoạt động, hãy hỏi:

1. Listener đang nằm trong http hay stream context?
2. Nginx đang nhìn thấy request/response hay chỉ connection/byte stream?
3. Đơn vị routing là HTTP request, HTTP/2 stream, TCP connection hay UDP session?
4. Timeout đang đo connect, khoảng im lặng I/O hay deadline nghiệp vụ?
5. Log ghi HTTP request hay Stream session?
6. Health check đang kiểm tra TCP port hay endpoint nghiệp vụ?
7. Backend có hiểu header/metadata mà proxy gửi hay không?

Câu trả lời giúp xác định directive đúng và vị trí cần quan sát.

## 21. Checklist thiết kế và vận hành

### Chọn đúng module

1. Dùng HTTP module khi cần host, URI, method, header, cookie, cache, auth hoặc HTTP response policy.
2. Dùng Stream module khi cần proxy TCP/UDP mà không cần phân tích request ứng dụng.
3. Dùng ssl_preread chỉ khi routing theo TLS ClientHello metadata là đủ.
4. Không coi TLS termination trong Stream là tự động có HTTP routing.

### Routing và cân bằng tải

5. Xác định rõ đơn vị cân bằng tải: HTTP request hay TCP connection/UDP session.
6. Đánh giá connection dài, HTTP keepalive và HTTP/2 multiplexing.
7. Không dùng cookie/session stickiness trong Stream vì module không đọc cookie.
8. Dùng hash theo IP có cân nhắc NAT và trust boundary.
9. Đo active request/stream và backend load, không chỉ số TCP connection.

### Timeout, retry và health

10. Phân biệt HTTP proxy_read_timeout với Stream proxy_timeout.
11. Phân biệt idle gap timeout với tổng deadline/session lifetime.
12. Không kỳ vọng retry có thể di chuyển TCP session đã thiết lập.
13. Dùng idempotency và recovery ở ứng dụng khi retry có side effect.
14. Phân biệt TCP connect health với HTTP/gRPC/application readiness.
15. Có timeout, backoff, jitter và retry budget trên toàn hệ thống.

### Security và observability

16. Không kỳ vọng Stream thêm X-Forwarded-For hoặc kiểm tra JWT/cookie.
17. Dùng PROXY protocol chỉ khi receiver hỗ trợ và sender được tin cậy.
18. Giới hạn TCP connection ở Stream không thay thế HTTP request rate limit.
19. Log Stream session và HTTP request ở đúng module.
20. Không diễn giải Stream $status thành HTTP status.
21. Kiểm tra TLS passthrough/termination và nơi certificate được quản lý.
22. Đo lỗi, latency, bytes, active connections và application-level metrics.

### Kiểm chứng triển khai

23. Chạy nginx -t trước reload.
24. Test từng listener và từng protocol riêng biệt.
25. Test connection mới, keepalive, connection dài và reconnect.
26. Test backend TCP connect được nhưng application health fail.
27. Test HTTP status, URI routing, cache và auth ở HTTP path.
28. Test Stream path không có các policy HTTP ngoài dự kiến.
29. Có rollback nếu thay đổi module hoặc listener làm sai protocol contract.

~~~mermaid
flowchart TD
    A["Cần proxy traffic"] --> B{"Cần hiểu HTTP request?"}
    B -->|"Có"| C["HTTP reverse proxy"]
    C --> D["Route theo Host/URI/method/header"]
    D --> E["Auth, cache, rate limit,\nHTTP log/status"]
    B -->|"Không"| F{"TCP hay UDP?"}
    F -->|"TCP"| G["Stream TCP proxy"]
    F -->|"UDP"| H["Stream UDP proxy"]
    G --> I["Route theo peer/SNI metadata\nvà cân bằng theo connection"]
    H --> J["Chuyển tiếp datagram/session"]
    I --> K["Timeout, connection limit,\nPROXY protocol, session log"]
    J --> K
    E --> L["Kiểm tra readiness và SLO"]
    K --> L
~~~

## 22. Câu hỏi tự kiểm tra

**Câu 1.** HTTP reverse proxy khác Stream TCP proxy ở dữ liệu mà Nginx phân tích như thế nào?

**Câu 2.** Vì sao Stream proxy không thể route /api và /images tới hai backend khác nhau chỉ bằng URI?

**Câu 3.** Một TCP connection HTTP/2 mang 100 RPC. Stream proxy có thể chọn 100 backend khác nhau cho 100 RPC đó không?

**Câu 4.** SNI preread cho Nginx biết điều gì và không cho biết điều gì?

**Câu 5.** Vì sao SNI không đồng nghĩa với HTTP Host header?

**Câu 6.** Trong Stream upstream, least_conn cân nhắc đơn vị nào?

**Câu 7.** Vì sao cân bằng tải theo số TCP connection có thể lệch khi mỗi connection chứa số lượng request khác nhau?

**Câu 8.** Stream proxy_timeout là tổng tuổi thọ connection hay khoảng im lặng giữa các thao tác I/O?

**Câu 9.** proxy_socket_keepalive có tương đương application heartbeat không?

**Câu 10.** Stream $status=200 có chứng minh backend trả HTTP 200 không?

**Câu 11.** TCP connect thành công có chứng minh API readiness không?

**Câu 12.** Vì sao Nginx không thể tự chuyển một TCP session database đang hoạt động sang backend khác?

**Câu 13.** PROXY protocol có thể truyền thông tin gì mà X-Forwarded-For không thể truyền trong raw TCP?

**Câu 14.** Vì sao limit_conn trong Stream không thay thế limit_req cho HTTP?

**Câu 15.** TLS passthrough có cho phép Stream route theo URI không?

**Câu 16.** Nếu Stream kết thúc TLS, nó có tự trở thành HTTP module không?

**Câu 17.** Vì sao Stream không thể cache HTTP response theo Cache-Control hoặc ETag?

**Câu 18.** Một WebSocket session có thể đi qua Stream proxy không? Stream có kiểm tra được Origin hoặc Upgrade header không?

**Câu 19.** Vì sao nhiều gRPC RPC có thể cùng đi tới một backend khi dùng Stream proxy?

**Câu 20.** UDP proxy session khác TCP connection và HTTP request như thế nào?

**Câu 21.** Vì sao Stream access log có thể chưa xuất hiện trong lúc connection vẫn mở?

**Câu 22.** Khi backend TCP port hoạt động nhưng API trả 500, nên kiểm tra ở tầng nào?

### Đáp án tham khảo

1. HTTP module parse request/response; Stream chủ yếu xử lý connection/session và byte/datagram.
2. URI là nội dung HTTP; Stream không parse HTTP request line.
3. Không. Stream chọn upstream cho TCP connection, không cho từng HTTP/2 stream.
4. SNI/metadata TLS ClientHello; không cho biết URI, cookie, Authorization hay HTTP response.
5. SNI nằm trong TLS handshake; Host nằm trong HTTP request sau handshake và hai giá trị có thể khác nhau.
6. Số connection/session đang hoạt động ở upstream peer.
7. Vì một connection có thể chứa nhiều request/RPC hoặc giữ mở lâu, nên số connection không phản ánh công việc thực tế.
8. Khoảng im lặng giữa các thao tác đọc/ghi, không phải tổng tuổi thọ.
9. Không. TCP keepalive là cơ chế kernel ở tầng transport; heartbeat là tín hiệu protocol/application.
10. Không. Stream status là trạng thái session của Nginx Stream, không phải HTTP status trong payload.
11. Không. Nó chỉ chứng minh cổng TCP có thể accept connection.
12. Socket/TCP/TLS/application state gắn với peer cũ; Nginx không thể replay chính xác byte và transaction state.
13. PROXY protocol có source/destination address và port ở đầu connection; X-Forwarded-For là HTTP header.
14. limit_conn đếm connection/session; limit_req đếm HTTP request.
15. Không. TLS passthrough không giải mã HTTP payload; SNI preread chỉ cho routing theo ClientHello metadata.
16. Không. TLS được giải mã nhưng Stream vẫn không cung cấp HTTP request/response routing semantics.
17. Vì Stream không parse HTTP method, status, headers, cache key hay freshness policy.
18. Có, vì WebSocket chạy trên TCP; nhưng Stream không parse handshake, Origin, cookie hay Upgrade headers.
19. Nhiều RPC được multiplex trong cùng HTTP/2 TCP connection, mà Stream chọn peer theo connection.
20. UDP dùng datagram và pseudo-session, không có TCP handshake/byte stream; datagram không đồng nghĩa HTTP request.
21. Stream access log thường được ghi khi session kết thúc.
22. Tầng ứng dụng/HTTP: kiểm tra endpoint, request logs, dependencies và health/readiness, không chỉ TCP connect.

## 23. Tài liệu tham khảo

- [Nginx Stream Core Module](https://nginx.org/en/docs/stream/ngx_stream_core_module.html) — Stream context, listener, biến và routing.
- [Nginx Stream Proxy Module](https://nginx.org/en/docs/stream/ngx_stream_proxy_module.html) — TCP/UDP proxy, timeout, retry, upstream và proxy protocol.
- [Nginx HTTP Proxy Module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html) — HTTP request proxying, headers, timeouts, cache và retry.
- [Nginx Stream SSL Preread Module](https://nginx.org/en/docs/stream/ngx_stream_ssl_preread_module.html) — đọc SNI/ALPN từ TLS ClientHello mà không kết thúc TLS.
- [Nginx Stream Access Module](https://nginx.org/en/docs/stream/ngx_stream_access_module.html) — allow/deny theo địa chỉ nguồn.
- [Nginx Stream Limit Conn Module](https://nginx.org/en/docs/stream/ngx_stream_limit_conn_module.html) — giới hạn số connection/session.
- [Nginx Stream Log Module](https://nginx.org/en/docs/stream/ngx_stream_log_module.html) — access log theo Stream session.

**Kết luận:** một proxy tầng vận chuyển chuyển tiếp kết nối hoặc datagram; nó không tự có ngữ nghĩa của HTTP. Hãy xác định chính xác đơn vị định tuyến, timeout, retry, health check, access control và logging trước khi chọn module. Khi cần URI, method, cookie, header, HTTP cache hoặc status, dùng HTTP-aware proxy. Khi cần chuyển TCP/UDP trong suốt hoặc TLS passthrough, Stream phù hợp hơn, với điều kiện hiểu rõ giới hạn của connection-level proxying và bổ sung telemetry ở tầng ứng dụng.
