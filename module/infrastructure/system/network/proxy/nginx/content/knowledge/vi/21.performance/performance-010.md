# Tái sử dụng kết nối và giảm chi phí thiết lập TCP/TLS

## 1. Vì sao cần tái sử dụng kết nối?

Mỗi lần tạo kết nối mới đều có chi phí. Với TCP, client và server cần thực hiện handshake trước khi trao đổi dữ liệu. Nếu dùng HTTPS, hai phía còn phải thương lượng TLS, xác thực chứng chỉ và tạo khóa phiên. Với request nhỏ, thời gian thiết lập kết nối có thể lớn hơn thời gian xử lý nội dung.

Một reverse proxy như Nginx thường có hai chặng kết nối:

1. **Client → Nginx:** trình duyệt hoặc ứng dụng mở kết nối tới listener HTTP/HTTPS của Nginx.
2. **Nginx → upstream:** Nginx mở kết nối tới backend để chuyển tiếp request.

Nếu mỗi request đều tạo kết nối TCP mới ở cả hai chặng, hệ thống phải lặp lại handshake, tiêu thụ CPU, cổng nguồn và tài nguyên socket. Khi traffic tăng, connection churn có thể làm tăng latency và tạo tải không cần thiết cho backend.

Nginx hỗ trợ các cơ chế khác nhau:

- HTTP keepalive giữ kết nối TCP đang mở để nhiều HTTP request dùng chung.
- Upstream keepalive giữ một pool kết nối nhàn rỗi từ worker Nginx tới backend.
- TLS session resumption giảm chi phí TLS khi vẫn phải tạo kết nối TLS mới.
- HTTP/2 multiplexing cho phép nhiều stream HTTP dùng chung một kết nối TCP.
- TCP keepalive probes kiểm tra peer còn phản hồi trên kết nối nhàn rỗi; đây là cơ chế khác với HTTP keepalive.

Trong module **NETWORK_PROXY_NGINX**, các cơ chế này giúp giảm thời gian thiết lập kết nối, cải thiện latency và giảm tải backend. Hiệu quả phụ thuộc thời gian giữ kết nối, số request trên mỗi connection, giới hạn worker và khả năng của upstream.

**Mục tiêu học tập:** sau bài này, người học có thể phân biệt client keepalive, upstream keepalive, TLS session resumption và TCP keepalive; cấu hình các directive tương ứng; đo mức tái sử dụng bằng log và công cụ hệ điều hành; đồng thời cân bằng giữa connection reuse và tài nguyên socket.

## 2. Các loại kết nối và cơ chế reuse

| Cơ chế | Kết nối nào được giữ hoặc tái sử dụng? | Chi phí được giảm |
| --- | --- | --- |
| HTTP keepalive phía client | TCP connection giữa client và Nginx | TCP handshake cho request tiếp theo |
| Upstream keepalive | TCP connection giữa Nginx và backend | TCP handshake và connection setup tới upstream |
| TLS session resumption | Phiên TLS giữa hai đầu TLS | Một phần chi phí TLS handshake/khóa phiên |
| HTTP/2 multiplexing | Nhiều HTTP stream trên cùng TCP connection | Số TCP connection cần mở cho nhiều request đồng thời |
| TCP SO_KEEPALIVE | Kiểm tra peer trên TCP connection nhàn rỗi | Phát hiện một số kết nối chết; không tự tái sử dụng connection |

### 2.1. Sơ đồ hai chặng reverse proxy

~~~mermaid
flowchart LR
    C["Client / Browser"] <-->|"HTTP keepalive hoặc HTTP/2"| N["Nginx"]
    N <-->|"Upstream keepalive pool"| U["Backend"]
    C -.->|"TLS session resumption"| N
    N -.->|"TLS session resumption nếu upstream dùng HTTPS"| U
~~~

HTTP keepalive và TLS session resumption giải quyết hai vấn đề khác nhau. Nếu TCP connection vẫn mở, request tiếp theo không cần TCP handshake mới. Nếu connection đã đóng, TLS session resumption có thể giúp một kết nối TLS mới thiết lập nhanh hơn.

### 2.2. Chi phí của một kết nối mới

Với kết nối TCP mới, một handshake thường cần một vòng trao đổi SYN/SYN-ACK/ACK. Với HTTPS, sau đó còn có TLS handshake. TLS 1.3 thường có thể hoàn tất full handshake với một round trip sau TCP setup; TLS 1.2 thường cần nhiều round trip hơn. Thời gian thực tế phụ thuộc RTT, cipher, xác thực, CPU và cách client/server thương lượng.

Khi tái sử dụng connection, hệ thống tránh được phần lớn chi phí thiết lập này. Tuy nhiên, connection mở lâu vẫn tiêu thụ socket, file descriptor, memory và một phần giới hạn connection của worker.

## 3. HTTP keepalive phía client

### 3.1. Cấu hình thời gian giữ kết nối

Nginx có thể giữ kết nối HTTP phía client sau khi hoàn tất response:

~~~nginx
http {
    keepalive_timeout 65s;
    keepalive_requests 1000;
    keepalive_time 1h;
}
~~~

| Directive | Ý nghĩa |
| --- | --- |
| `keepalive_timeout` | Thời gian tối đa Nginx giữ connection nhàn rỗi để chờ request tiếp theo |
| `keepalive_requests` | Số request tối đa được xử lý trên một connection trước khi Nginx đóng connection sau response |
| `keepalive_time` | Tổng thời gian tối đa connection được dùng để xử lý request; khi vượt ngưỡng, connection được đóng sau một request tiếp theo |

Các directive này áp dụng cho kết nối phía client trong HTTP context. Chúng không cấu hình pool connection tới upstream.

Lưu ý phiên bản: `keepalive_requests` có từ Nginx 1.15.3; `keepalive_time` có từ 1.19.10. Nếu dùng bản cũ hơn, bỏ directive chưa được hỗ trợ và kiểm tra cú pháp bằng `nginx -t`.

### 3.2. Chọn timeout phù hợp

Timeout quá ngắn khiến client phải mở lại TCP/TLS connection thường xuyên. Timeout quá dài giữ nhiều socket nhàn rỗi, tiêu thụ worker connection và file descriptor.

Ví dụ:

- Website có nhiều request liên tiếp để tải HTML, CSS, JavaScript và ảnh có thể hưởng lợi từ keepalive timeout đủ dài.
- API có traffic ngắt quãng có thể cần timeout vừa phải để tránh giữ socket nhàn rỗi quá lâu.
- Mạng di động thay đổi thường xuyên có thể khiến connection nhàn rỗi biến mất trước khi timeout phía server hết hạn.

Nên đo tỷ lệ request trên mỗi connection và số connection ở trạng thái idle để chọn giá trị. Không tăng timeout chỉ với mục tiêu giảm handshake mà bỏ qua giới hạn socket.

### 3.3. Giới hạn request trên một connection

`keepalive_requests` giới hạn số request trên cùng một connection. Giá trị lớn giúp tận dụng connection lâu hơn, nhưng connection sống quá lâu có thể giữ tài nguyên và làm một số lỗi/rò rỉ trạng thái tồn tại lâu hơn.

`keepalive_time` đặt thêm giới hạn tuổi của connection. Đây là cách định kỳ thay connection mà không cần đóng nó sau mỗi request.

Khi Nginx đóng connection sau khi response hoàn tất, client có thể mở connection mới nếu còn request. Đây là hành vi bình thường, không nhất thiết là lỗi.

## 4. HTTP/2 và multiplexing

HTTP/1.1 keepalive cho phép tái sử dụng TCP connection theo tuần tự. HTTP/2 mở rộng mô hình này bằng multiplexing: nhiều stream có thể truyền đồng thời trên cùng một TCP connection.

~~~mermaid
flowchart TB
    A["Một TCP connection"] --> B["HTTP/2 connection"]
    B --> S1["Stream 1: HTML"]
    B --> S2["Stream 3: CSS"]
    B --> S3["Stream 5: JavaScript"]
    B --> S4["Stream 7: Image"]
~~~

Với HTTP/2, trình duyệt không cần mở một TCP connection riêng cho mỗi tài nguyên. Điều này giảm số handshake và tận dụng connection tốt hơn.

### 4.1. Bật HTTP/2

Với các phiên bản Nginx hiện đại hỗ trợ directive `http2` ở server context:

~~~nginx
server {
    listen 443 ssl;
    http2 on;
    server_name app.example.test;

    ssl_certificate /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;
}
~~~

Kiểm tra phiên bản Nginx trước khi dùng cú pháp. Các bản cũ có thể dùng tham số `http2` trên directive `listen`; cách khai báo đã thay đổi giữa các phiên bản.

Directive `http2 on` được bổ sung từ Nginx 1.25.1. Với phiên bản cũ hơn, dùng cú pháp tương ứng của bản đó và lên kế hoạch chuyển đổi khi nâng cấp.

### 4.2. Giới hạn stream đồng thời

HTTP/2 cho phép nhiều stream cùng tồn tại, nhưng server vẫn cần giới hạn để bảo vệ tài nguyên:

~~~nginx
http {
    http2_max_concurrent_streams 128;
}
~~~

Giới hạn này điều khiển số stream đồng thời trên một HTTP/2 connection, không phải số TCP connection hoặc số request mỗi giây. Giá trị cần được chọn theo RAM, worker capacity, workload và hành vi client.

### 4.3. HTTP/2 không loại bỏ mọi giới hạn TCP

HTTP/2 multiplexing giảm số TCP connection, nhưng tất cả stream vẫn chia sẻ một TCP connection. Packet loss ở tầng TCP có thể ảnh hưởng nhiều stream trên connection đó. Worker connection, socket buffer, TLS CPU và giới hạn stream vẫn cần được theo dõi.

HTTP/3 chạy trên QUIC/UDP thay vì TCP; không dùng TCP backlog để giải thích trực tiếp hành vi connection của HTTP/3.

## 5. Upstream keepalive tới backend

### 5.1. Vì sao cần pool upstream?

Trong reverse proxy, nếu Nginx mở một TCP connection mới tới backend cho mỗi request, backend phải xử lý nhiều handshake và socket churn. Upstream keepalive giữ các connection nhàn rỗi để request tiếp theo có thể tái sử dụng.

### 5.2. Cấu hình HTTP upstream

~~~nginx
upstream app_backend {
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;

    keepalive 64;
    keepalive_requests 1000;
    keepalive_time 1h;
    keepalive_timeout 60s;
}

server {
    listen 80;
    server_name app.example.test;

    location / {
        proxy_pass http://app_backend;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
    }
}
~~~

Các thành phần quan trọng:

- `keepalive 64` giữ tối đa 64 connection nhàn rỗi trong cache của mỗi worker cho upstream group này.
- `keepalive_requests` giới hạn số request được xử lý qua một upstream connection.
- `keepalive_time` giới hạn tuổi sử dụng connection.
- `keepalive_timeout` giới hạn thời gian connection nhàn rỗi được giữ trong pool.
- `proxy_http_version 1.1` dùng HTTP/1.1 tới upstream.
- `proxy_set_header Connection ""` loại bỏ header Connection mặc định để upstream có thể duy trì persistent connection.

Lưu ý phiên bản: `keepalive_requests` và `keepalive_timeout` trong upstream có từ Nginx 1.15.3; `keepalive_time` có từ 1.19.10. Kiểm tra phiên bản đang chạy trước khi dùng toàn bộ ví dụ.

### 5.3. Directive keepalive không phải giới hạn tổng connection

Giá trị `keepalive 64` là số connection nhàn rỗi tối đa được giữ trong pool của **mỗi worker**, không phải tổng số connection đang hoạt động tới backend.

Nếu có 8 worker và một upstream group, pool có thể giữ tối đa khoảng 8 × 64 = 512 connection nhàn rỗi, nếu traffic và backend tạo đủ connection để lấp pool. Nếu có nhiều upstream group, mỗi group có pool riêng theo worker.

Connection đang được dùng để xử lý request không nằm trong số connection nhàn rỗi mà `keepalive` giữ. Vì vậy tổng connection tới backend có thể lớn hơn nhiều con số `keepalive`.

### 5.4. Cấu hình HTTP version và Connection header

Để upstream keepalive hoạt động đúng, upstream phải hỗ trợ persistent connection và Nginx cần gửi HTTP version phù hợp. Ví dụ trên chủ động đặt HTTP/1.1 và xóa hop-by-hop `Connection` header.

Không chuyển tiếp nguyên header `Connection` từ client một cách máy móc. Đây là hop-by-hop header và có thể mang giá trị `close`, làm mất khả năng tái sử dụng upstream connection.

### 5.5. Keepalive và cân bằng tải

Upstream keepalive tương thích với các thuật toán cân bằng tải thông thường. Khi connection đã được tạo và đưa vào pool, request sau có thể tái sử dụng connection tới peer trước đó thay vì tạo TCP connection mới.

Điều này làm giảm số handshake nhưng cũng có nghĩa phân phối connection và phân phối request không hoàn toàn giống nhau. Một peer có thể giữ nhiều connection nhàn rỗi hơn peer khác. Cần quan sát tải thực tế theo backend, không chỉ nhìn số request đã được chọn ở thời điểm tạo connection.

## 6. Giới hạn connection tới upstream

Directive `max_conns` trong upstream server có thể giới hạn số connection đồng thời tới một backend:

~~~nginx
upstream app_backend {
    zone app_backend 64k;

    server 10.0.0.11:8080 max_conns=200;
    server 10.0.0.12:8080 max_conns=200;

    keepalive 64;
}
~~~

`zone` chia sẻ trạng thái upstream giữa worker. Khi dùng `max_conns` mà không có shared zone, giới hạn có thể được áp dụng riêng theo worker; tổng số connection toàn bộ Nginx có thể lớn hơn con số khai báo. Shared zone giúp theo dõi trạng thái chung giữa các worker.

`max_conns` giới hạn connection đang hoạt động tới peer. Khi kết hợp keepalive, connection nhàn rỗi trong pool vẫn cần được tính khi lập capacity cho backend; tổng connection có thể vượt `max_conns` tùy cách Nginx quản lý và phiên bản. Đọc tài liệu của phiên bản đang chạy và đo socket thực tế trước khi coi đây là hard cap toàn bộ connection.

Không đặt `max_conns` thấp hơn nhu cầu concurrency mà không hiểu tác động. Backend có thể khỏe nhưng Nginx phải chờ hoặc chuyển request sang peer khác.

## 7. TLS session resumption cho kết nối HTTPS phía client

HTTP keepalive giúp tránh tạo TCP connection mới. Khi connection vẫn phải được tạo mới, TLS session resumption có thể giảm chi phí handshake.

### 7.1. Shared session cache

~~~nginx
http {
    ssl_session_cache shared:TLS:20m;
    ssl_session_timeout 10m;
}
~~~

`shared:TLS:20m` tạo session cache dùng chung giữa các worker. Các worker có thể tra cứu session được tạo bởi worker khác, giúp tăng khả năng tái sử dụng khi client mở connection mới tới cùng Nginx instance.

Vùng shared memory này chỉ dùng chung giữa worker của cùng một Nginx instance; nó không tự đồng bộ session cache giữa nhiều máy Nginx độc lập. Với cluster nhiều node, cần cân nhắc ticket key dùng chung có quản lý/rotation an toàn hoặc cơ chế định tuyến phù hợp.

`ssl_session_timeout` đặt thời gian session được xem là hợp lệ để resume. Chọn giá trị phù hợp với chính sách bảo mật, traffic và nhu cầu kết nối lại.

### 7.2. Session tickets

TLS session tickets là một cơ chế khác để client tiếp tục phiên TLS mà không cần server giữ toàn bộ trạng thái session theo cách thông thường. Nếu dùng tickets trong môi trường nhiều worker hoặc nhiều Nginx instance, cần có chiến lược quản lý và luân chuyển ticket key an toàn.

Ticket key là bí mật mật mã. Không ghi key vào repository công khai, log hoặc tài liệu học tập. Khi xoay key, cần tính đến thời gian sống của ticket và khả năng client resume qua các node khác nhau.

### 7.3. Session resumption không phải HTTP keepalive

| Tình huống | TCP handshake mới? | TLS full handshake? |
| --- | --- | --- |
| Cùng HTTP keepalive connection | Không | Không |
| Connection đóng, session TLS resume thành công | Có | Không, dùng resumed handshake |
| Connection đóng, session không resume | Có | Có |

Session resumption vẫn cần một TCP connection mới. Nó giảm chi phí TLS nhưng không loại bỏ TCP handshake.

### 7.4. TLS 1.3 và 0-RTT

TLS 1.3 có cơ chế PSK resumption và có thể hỗ trợ early data (0-RTT) nếu client/server bật. Early data có rủi ro replay: request có thể được gửi lại trong một số tình huống mạng.

Không bật 0-RTT cho request làm thay đổi trạng thái như thanh toán, tạo đơn hàng, chuyển tiền hoặc cập nhật dữ liệu nếu ứng dụng chưa có cơ chế chống replay. Chỉ cân nhắc early data cho request an toàn, có thể phát lại theo semantics và đã đánh giá rủi ro.

## 8. TLS từ Nginx tới upstream HTTPS

Khi backend dùng HTTPS, Nginx là TLS client ở chặng upstream. Có hai cách giảm chi phí:

- Giữ TCP/TLS connection mở bằng upstream keepalive.
- Nếu phải mở connection mới, dùng TLS session reuse khi upstream hỗ trợ.

### 8.1. Cấu hình upstream HTTPS

~~~nginx
upstream secure_backend {
    server 10.0.0.21:8443;
    server 10.0.0.22:8443;

    keepalive 32;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    location / {
        proxy_pass https://secure_backend;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;

        proxy_ssl_server_name on;
        proxy_ssl_name backend.internal.example;
        proxy_ssl_session_reuse on;

        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/ca/backend-ca.pem;
        proxy_ssl_verify_depth 2;
    }
}
~~~

Các directive TLS có vai trò riêng:

| Directive | Vai trò |
| --- | --- |
| `proxy_ssl_server_name on` | Gửi SNI trong TLS handshake tới upstream |
| `proxy_ssl_name` | Đặt tên dùng cho SNI và kiểm tra tên chứng chỉ |
| `proxy_ssl_session_reuse on` | Cho phép tái sử dụng TLS session khi tạo kết nối TLS mới nếu upstream hỗ trợ |
| `proxy_ssl_verify on` | Bật xác minh chứng chỉ upstream |
| `proxy_ssl_trusted_certificate` | Chỉ định CA tin cậy để xác minh chứng chỉ |
| `proxy_ssl_verify_depth` | Giới hạn độ sâu chuỗi chứng chỉ |

Trong ví dụ, upstream group có thể có nhiều server nhưng chứng chỉ phải hợp lệ cho tên `backend.internal.example`. Nếu mỗi peer dùng tên chứng chỉ khác nhau, cần thiết kế tên/SNI và upstream group phù hợp.

### 8.2. Keepalive và TLS session reuse có tác dụng khác nhau

Nếu upstream keepalive tái sử dụng đúng TCP connection đang mở, không cần thực hiện TLS handshake mới. Khi connection đã đóng và Nginx phải mở connection HTTPS mới, `proxy_ssl_session_reuse` có thể giúp resume TLS session.

Do đó, upstream keepalive thường loại bỏ cả TCP handshake và TLS handshake cho request kế tiếp trên connection được tái sử dụng. TLS session reuse chỉ giảm chi phí TLS của connection mới.

### 8.3. Không tắt xác minh chứng chỉ để tối ưu

Không dùng `proxy_ssl_verify off` chỉ để giảm lỗi kết nối hoặc cải thiện tốc độ. Xác minh chứng chỉ bảo đảm Nginx đang kết nối đúng backend. Hãy sửa CA trust, hostname/SNI, chain chứng chỉ và thời hạn chứng chỉ.

Nếu upstream dùng mTLS, có thể cần cấu hình client certificate/key riêng cho Nginx. Bảo vệ private key bằng quyền file và secret management của môi trường.

## 9. TCP keepalive probes khác HTTP keepalive

Tên gọi tương tự nhưng hai cơ chế khác nhau:

| Cơ chế | Tác dụng |
| --- | --- |
| HTTP keepalive | Giữ TCP connection mở để nhận thêm HTTP request |
| TCP SO_KEEPALIVE | Gửi probe ở tầng TCP để phát hiện một peer có thể đã mất trên connection nhàn rỗi |

TCP keepalive không làm connection có thể phục vụ thêm HTTP request nếu HTTP connection đã bị đóng. Nó cũng không thay thế timeout ứng dụng hoặc health check.

### 9.1. Bật TCP keepalive cho listener

Nginx có thể bật socket option SO_KEEPALIVE cho connection client:

~~~nginx
server {
    listen 443 ssl so_keepalive=on;
}
~~~

Trên hệ điều hành hỗ trợ, có thể chỉ định tham số probe theo cú pháp của Nginx:

~~~nginx
server {
    listen 443 ssl so_keepalive=30m::10;
}
~~~

Cú pháp có dạng keepidle:keepintvl:keepcnt; các trường có thể được để trống theo quy tắc Nginx. Giá trị cụ thể và hành vi phụ thuộc hệ điều hành.

### 9.2. Bật TCP keepalive cho socket upstream

~~~nginx
location / {
    proxy_pass http://app_backend;
    proxy_socket_keepalive on;
}
~~~

`proxy_socket_keepalive` bật SO_KEEPALIVE cho socket kết nối tới upstream. Nó giúp kernel phát hiện một số peer chết trên connection nhàn rỗi; nó không tạo pool và không tự bật HTTP persistent connection.

Directive `proxy_socket_keepalive` có từ Nginx 1.15.6. Nếu dùng phiên bản cũ hơn, bỏ directive và cấu hình keepalive ở tầng hệ điều hành hoặc nâng cấp theo kế hoạch.

### 9.3. Khi nào nên dùng?

TCP keepalive probes có thể hữu ích với connection sống lâu qua firewall/NAT hoặc mạng có khả năng mất peer im lặng. Tuy nhiên, probe thường dùng timer kernel và có thể mất nhiều phút mới phát hiện peer chết. Nếu cần phát hiện lỗi nhanh, hãy dùng timeout phù hợp ở tầng ứng dụng, health check hoặc cơ chế reconnect.

Không đặt probe interval quá ngắn một cách tùy tiện. Quá nhiều probe có thể tạo traffic nền và làm tăng tải ở hệ thống có hàng triệu socket.

## 10. Đo lường connection reuse

Không nên đánh giá hiệu quả chỉ bằng việc đã bật directive. Cần quan sát số request trên connection, số lần tạo connection mới, thời gian TCP/TLS setup và số socket mà backend thực sự nhận.

### 10.1. Log request trên một client connection

Nginx cung cấp các biến:

- `$connection`: số thứ tự connection được cấp bởi worker.
- `$connection_requests`: số request đã xử lý qua connection hiện tại.
- `$ssl_session_reused`: cho biết TLS session phía client có được resume hay không.
- `$ssl_protocol` và `$ssl_cipher`: phiên bản TLS và cipher đã thương lượng.

Ví dụ:

~~~nginx
http {
    log_format connection_metrics
        '$time_iso8601 '
        'remote=$remote_addr '
        'remote_port=$remote_port '
        'request="$request" status=$status '
        'connection=$connection '
        'connection_requests=$connection_requests '
        'ssl_reused=$ssl_session_reused '
        'ssl_protocol=$ssl_protocol '
        'request_time=$request_time';

    server {
        listen 443 ssl;
        access_log /var/log/nginx/connection-metrics.log connection_metrics;
    }
}
~~~

Khi nhiều request có cùng client address/port và connection identifier, đồng thời connection_requests tăng dần, client đang tái sử dụng connection. Giá trị connection là bộ đếm trong worker, không phải ID duy nhất toàn cụm Nginx. Với TLS, giá trị ssl_reused thể hiện session resumption cho handshake của connection hiện tại; giá trị r thường biểu thị session được resume, còn dấu chấm biểu thị không resume.

### 10.2. Đo thời gian upstream

Có thể ghi thêm các biến:

~~~nginx
log_format upstream_metrics
    '$request status=$status '
    'upstream_addr="$upstream_addr" '
    'connect="$upstream_connect_time" '
    'header="$upstream_header_time" '
    'response="$upstream_response_time"';
~~~

`$upstream_connect_time` đo thời gian thiết lập kết nối tới upstream; với HTTPS, thời gian này có thể bao gồm TLS handshake. Nếu upstream connection được tái sử dụng, connect time có thể rất thấp hoặc không có một lần thiết lập mới tương ứng.

Đây là chỉ dấu gián tiếp, không phải biến chuyên biệt báo upstream keepalive HIT. Cần đối chiếu với số connection được backend accept, số request backend xử lý và socket state.

### 10.3. Dùng curl đo kết nối và TLS

Với HTTPS:

~~~bash
curl -sS -o /dev/null \
  -w 'connect=%{time_connect} tls=%{time_appconnect} total=%{time_total} new_connections=%{num_connects}\n' \
  https://app.example.test/ \
  https://app.example.test/ \
  https://app.example.test/
~~~

Khi curl tái sử dụng connection trong cùng lần chạy, các transfer sau có thể không tạo connection mới. Trường num_connects và các mốc time_connect/time_appconnect giúp quan sát hành vi đó. Kết quả còn phụ thuộc curl build, HTTP version, redirect và server response.

Không so sánh một request lạnh với một request nóng rồi kết luận nếu workload, DNS, network path hoặc cache khác nhau. Lặp nhiều lần và giữ điều kiện thử nghiệm giống nhau.

### 10.4. Kiểm tra TLS session resumption

Có thể dùng OpenSSL client để quan sát session reuse nếu phiên bản OpenSSL hỗ trợ tùy chọn reconnect:

~~~bash
openssl s_client -connect app.example.test:443 \
  -servername app.example.test -reconnect
~~~

Đọc thông tin session ở output và kiểm tra log $ssl_session_reused của Nginx. Kết quả phụ thuộc TLS version, ticket/cache policy, OpenSSL và cách client giữ session.

### 10.5. Quan sát socket trên hệ điều hành

~~~bash
ss -s
ss -tan state established
ss -tan state time-wait
ss -lntp
~~~

Trên backend, có thể lọc socket theo cổng dịch vụ để xem số connection Nginx đang giữ. So sánh số connection với request rate và số worker. Một backend nhận ít connection hơn nhiều so với số request có thể đang hưởng lợi từ upstream keepalive.

Không dùng số socket ESTABLISHED đơn lẻ để kết luận reuse hiệu quả. Socket có thể thuộc nhiều client, nhiều upstream group hoặc ứng dụng khác; cần lọc theo địa chỉ, port, PID và thời gian.

## 11. Chọn timeout và pool size

### 11.1. Các tham số không cùng một phạm vi

| Tham số | Phạm vi | Điều chỉnh điều gì? |
| --- | --- | --- |
| HTTP keepalive_timeout | Client → Nginx | Thời gian giữ client connection nhàn rỗi |
| HTTP keepalive_requests | Client → Nginx | Số request tối đa trên client connection |
| HTTP keepalive_time | Client → Nginx | Tuổi tối đa connection được dùng |
| Upstream keepalive | Nginx → backend | Số connection nhàn rỗi giữ trong pool mỗi worker |
| Upstream keepalive_timeout | Nginx → backend | Thời gian giữ upstream connection nhàn rỗi |
| Upstream keepalive_requests | Nginx → backend | Số request tối đa trên upstream connection |
| ssl_session_timeout | TLS session | Thời gian session có thể được resume |
| TCP SO_KEEPALIVE | TCP socket | Lịch probe để phát hiện peer nhàn rỗi có thể đã mất |

Tên directive có thể giống nhau nhưng context và chặng kết nối khác nhau. Đặt keepalive_timeout trong HTTP server context không tự điều chỉnh pool upstream; directive cùng tên trong upstream context mới điều khiển pool đó.

### 11.2. Ước lượng số upstream idle connection

Giả sử:

- 6 Nginx worker.
- Một upstream group.
- Upstream keepalive bằng 40.

Số connection nhàn rỗi tối đa lý thuyết trong pool là:

\[
6 \times 40 = 240
\]

Nếu có 3 upstream group với cùng cấu hình, tổng pool nhàn rỗi có thể đạt khoảng 720 connection. Đây là capacity tối đa của pool, không phải số connection chắc chắn đang mở.

Hãy cộng thêm connection đang xử lý request, các Nginx instance khác và client/backend traffic trực tiếp khi tính giới hạn connection của backend.

### 11.3. Chọn timeout theo backend

Nếu backend chủ động đóng keepalive connection sau 30 giây idle, đặt upstream keepalive_timeout dài hơn nhiều không tạo lợi ích; Nginx có thể lấy phải connection đã bị peer đóng và phải retry.

Nên phối hợp timeout:

- Nginx không giữ idle connection lâu hơn chính sách của backend.
- Backend có đủ file descriptor và memory cho pool từ tất cả Nginx worker/instance.
- Connection được xoay vòng trước khi chạm giới hạn tuổi hoặc request của backend.
- Health check và retry không tạo thêm tải bất thường khi peer đóng connection.

### 11.4. Cân bằng reuse và tài nguyên

| Cấu hình | Lợi ích | Chi phí/rủi ro |
| --- | --- | --- |
| Idle timeout dài | Tăng cơ hội reuse | Nhiều socket nhàn rỗi hơn |
| Pool upstream lớn | Giảm tạo connection mới khi burst | Backend phải giữ nhiều idle connection |
| Requests per connection cao | Khấu hao handshake qua nhiều request | Connection sống lâu, cần quản lý vòng đời |
| TLS session cache lớn | Tăng khả năng resume | Dùng shared memory |
| HTTP/2 stream limit cao | Nhiều request đồng thời trên một TCP connection | Tăng concurrency và memory trên connection |

Không tối ưu riêng latency mà bỏ qua file descriptor, RAM, connection limit của backend và độ công bằng khi phân phối tải.

## 12. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Backend nhận gần một connection cho mỗi request | Upstream keepalive chưa bật hoặc peer đóng connection | Kiểm tra upstream keepalive, HTTP version và Connection header |
| Upstream connection cứ bị đóng | Header Connection: close hoặc timeout hai bên không tương thích | Kiểm tra proxy_set_header và backend keepalive timeout |
| TLS handshake vẫn xuất hiện nhiều | TCP connection upstream thường xuyên đóng hoặc session không resume | Đo upstream connect time, SSL logs và backend connection rate |
| Nginx giữ quá nhiều socket idle | keepalive timeout/pool size quá lớn | Đo ESTABLISHED, worker FD và backend idle connection |
| 502 sau khi reuse connection | Backend/firewall đóng idle socket hoặc timeout không đồng bộ | Đối chiếu error log, socket state và timeout peer |
| TLS session không resume | Session cache/ticket policy, node routing hoặc client behavior | Kiểm tra ssl_session_reused, cache và ticket key policy |
| Client phải tạo connection mới thường xuyên | keepalive_timeout thấp, proxy/LB trung gian đóng connection | So sánh connection_requests và client timing |
| HTTP/2 có ít connection nhưng latency cao | Stream concurrency, TCP loss hoặc upstream chậm | Theo dõi stream, TCP retransmission và upstream timing |
| TCP keepalive không phát hiện lỗi đủ nhanh | Probe interval theo kernel quá dài | Kiểm tra sysctl và dùng timeout/health check phù hợp |

### 12.1. Upstream keepalive không hoạt động

Kiểm tra lần lượt:

1. Có khai báo keepalive trong đúng upstream group không?
2. Proxy location có dùng đúng upstream group đó không?
3. Nginx có gửi HTTP/1.1 tới backend không?
4. Header Connection có được xóa để tránh gửi close không?
5. Backend có hỗ trợ persistent connection không?
6. Backend có chủ động đóng connection do idle timeout hoặc request limit không?
7. Nginx có đang tạo nhiều upstream group/cache pool riêng ngoài dự kiến không?

### 12.2. TLS session không được resume

Kiểm tra TLS version, session cache, ticket key rotation, thời gian sống session và việc client có giữ session state hay không. Trong cluster nhiều node, client có thể được chuyển sang node khác; nếu session state/ticket không dùng chung theo cách an toàn, tỷ lệ resume có thể thấp.

Không chia sẻ ticket key bằng cách chép thủ công vào repository. Dùng secret management và quy trình rotation có kiểm soát.

## 13. Quy trình benchmark

Để đánh giá reuse, so sánh hai cấu hình với cùng workload:

1. **Baseline:** keepalive phía client và upstream theo cấu hình hiện tại.
2. **Reuse enabled:** bật hoặc điều chỉnh client keepalive, upstream pool và TLS session resumption.
3. Giữ nguyên số client, request mix, payload, backend, TLS version và thời gian chạy.
4. Làm nóng hệ thống trước khi lấy số liệu; ghi riêng cold-start và steady-state.
5. Đo p50/p95/p99 latency, throughput, TCP connection rate, TLS handshake rate, upstream accepted connections, CPU, RAM và FD.
6. Lặp lại đủ lần để tránh kết luận từ dao động ngẫu nhiên.
7. Tăng tải theo từng mức concurrency và dừng nếu error rate hoặc tài nguyên vượt ngưỡng an toàn.

Một thay đổi tốt thường làm giảm connection/handshake rate và giữ hoặc cải thiện latency mà không làm số socket idle, FD hay backend memory vượt ngân sách.

## 14. Thực hành lab

### 14.1. Chuẩn bị upstream

Chạy một HTTP backend đơn giản có hỗ trợ persistent connection. Ghi nhận số connection được accept và số request xử lý. Nếu backend có access log, log connection identifier hoặc peer port để nhận diện nhiều request cùng một socket.

### 14.2. Cấu hình Nginx upstream keepalive

~~~nginx
upstream lab_backend {
    server 127.0.0.1:9000;
    keepalive 16;
    keepalive_requests 200;
    keepalive_timeout 30s;
}

server {
    listen 8080;
    server_name localhost;

    location / {
        proxy_pass http://lab_backend;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
    }
}
~~~

Kiểm tra cấu hình bằng `nginx -t`, sau đó reload instance lab.

### 14.3. Gửi nhiều request trên cùng client handle

~~~bash
curl -sS -o /dev/null \
  -w 'connect=%{time_connect} new=%{num_connects} total=%{time_total}\n' \
  http://127.0.0.1:8080/ \
  http://127.0.0.1:8080/ \
  http://127.0.0.1:8080/
~~~

Quan sát số connection mới từ curl và số connection được backend accept. Khi upstream keepalive hoạt động, backend có thể nhận ít TCP connection hơn tổng số request được proxy.

### 14.4. Thử timeout và pool size

1. Ghi số connection backend accept khi pool có 16 connection.
2. Thử giảm pool xuống 2 và lặp lại cùng workload.
3. Thử giảm upstream keepalive_timeout rồi quan sát connection churn.
4. So sánh backend accepted connections, latency, Nginx FD và socket idle.
5. Khôi phục cấu hình lab sau khi hoàn tất.

Không chạy benchmark cường độ cao trên backend production hoặc dịch vụ của bên thứ ba.

## 15. Bài tập tình huống và lời giải

### Bài 1 — HTTP keepalive và upstream keepalive

Nginx giữ kết nối trình duyệt mở 60 giây. Điều đó có đồng nghĩa Nginx tái sử dụng connection tới backend không?

**Đáp án:** không. Client keepalive chỉ điều khiển chặng client → Nginx. Cần cấu hình upstream keepalive riêng trong upstream group và thiết lập HTTP version/Connection header phù hợp.

### Bài 2 — Pool upstream 32 có nghĩa là 32 connection tổng?

Nginx có 4 worker và upstream khai báo keepalive 32.

**Đáp án:** pool giữ tối đa 32 connection nhàn rỗi trên mỗi worker. Tổng lý thuyết có thể đạt 4 × 32 = 128 connection nhàn rỗi cho upstream group đó, chưa tính connection đang hoạt động.

### Bài 3 — Vì sao cần xóa Connection header?

**Đáp án:** Connection là hop-by-hop header. Xóa header này trong cấu hình HTTP/1.1 upstream cho phép persistent connection; nếu chuyển tiếp giá trị close, backend có thể đóng connection sau response.

### Bài 4 — TLS session reuse có loại bỏ TCP handshake không?

**Đáp án:** không. Khi connection đã đóng, session resumption vẫn thiết lập TCP connection mới. Nó chỉ giảm chi phí TLS handshake. HTTP keepalive mới tránh cả TCP handshake cho request tiếp theo trên cùng connection.

### Bài 5 — TCP SO_KEEPALIVE có giữ HTTP connection không?

**Đáp án:** không. SO_KEEPALIVE gửi probe ở tầng TCP để phát hiện peer có thể đã mất. HTTP keepalive mới giữ connection mở để nhận request HTTP tiếp theo.

### Bài 6 — Vì sao upstream connect time giảm sau khi bật keepalive?

**Đáp án:** Nginx có thể tái sử dụng connection đã mở nên ít phải thiết lập TCP/TLS mới. Tuy nhiên, connect time chỉ là bằng chứng gián tiếp; cần so sánh backend accept count và socket metrics.

### Bài 7 — Backend đóng idle connection sau 15 giây

Nginx upstream keepalive_timeout đặt 60 giây.

**Đáp án:** timeout không tương thích. Nginx có thể lấy phải connection đã bị peer đóng, dẫn tới lỗi khi tái sử dụng. Điều chỉnh timeout Nginx ngắn hơn hoặc bằng chính sách backend và kiểm tra hành vi reconnect.

### Bài 8 — Bật 0-RTT cho API tạo đơn hàng

**Đáp án:** không nên bật nếu ứng dụng chưa có cơ chế chống replay. Early data có thể bị phát lại; chỉ cân nhắc cho request an toàn và có semantics phù hợp.

## 16. Checklist triển khai

- [ ] Phân biệt client HTTP keepalive và upstream keepalive.
- [ ] Đặt keepalive_timeout, keepalive_requests và keepalive_time theo workload.
- [ ] Bật upstream keepalive trong đúng upstream group.
- [ ] Dùng HTTP version phù hợp và xóa hop-by-hop Connection header.
- [ ] Ước lượng pool idle theo số worker và số upstream group.
- [ ] Cân đối pool size với file descriptor, RAM và backend connection limits.
- [ ] Phối hợp upstream keepalive timeout với timeout của backend.
- [ ] Dùng TLS session cache/tickets theo chính sách bảo mật và rotation.
- [ ] Bật proxy_ssl_session_reuse khi upstream HTTPS cần resume session.
- [ ] Bật SNI và xác minh chứng chỉ upstream; không tắt verify để tối ưu.
- [ ] Phân biệt TLS session resumption với TCP connection reuse.
- [ ] Chỉ bật TCP SO_KEEPALIVE khi cần phát hiện peer chết trên socket nhàn rỗi.
- [ ] Theo dõi connection_requests, ssl_session_reused và upstream connect time.
- [ ] Đo backend accepted connections, socket idle, CPU, memory và FD.
- [ ] Benchmark cùng workload và có kế hoạch rollback.
- [ ] Không bật 0-RTT cho thao tác thay đổi trạng thái nếu chưa chống replay.

## 17. Kết luận

Tái sử dụng kết nối giảm chi phí thiết lập TCP/TLS, nhưng cần chọn đúng cơ chế cho từng chặng. HTTP keepalive giữ kết nối client tới Nginx; upstream keepalive giữ pool connection từ Nginx tới backend; TLS session resumption giảm chi phí TLS khi phải tạo connection mới; còn TCP SO_KEEPALIVE chỉ gửi probe để phát hiện peer có thể đã mất.

Với reverse proxy, cần bật upstream keepalive trong đúng upstream group, dùng HTTP/1.1 phù hợp và xóa hop-by-hop Connection header. Pool size là số connection nhàn rỗi trên mỗi worker, không phải giới hạn tổng connection. Khi backend dùng HTTPS, cần cấu hình SNI và xác minh chứng chỉ; session reuse không thay thế TCP keepalive hay upstream connection pool.

Đánh giá hiệu quả bằng connection requests, TLS session reuse, upstream connect time, backend accept count, socket metrics và latency p95/p99. Tăng thời gian giữ connection có thể giảm handshake nhưng cũng giữ thêm socket, FD và memory. Hãy benchmark cùng workload và chọn điểm cân bằng theo năng lực thực tế của Nginx và backend.

## 18. Tài liệu tham khảo

- [Nginx — HTTP core module](https://nginx.org/en/docs/http/ngx_http_core_module.html): keepalive_timeout, keepalive_requests, keepalive_time và HTTP/2 stream limits.
- [Nginx — Upstream module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): keepalive pool, keepalive_requests, keepalive_time, keepalive_timeout, max_conns và zone.
- [Nginx — Proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): proxy_http_version, proxy_set_header, proxy_socket_keepalive và proxy_ssl_session_reuse.
- [Nginx — SSL module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): ssl_session_cache, ssl_session_timeout, session tickets và TLS settings.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): multiplexing, streams và connection management.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): handshake, PSK resumption và early data.
- [Linux — tcp(7)](https://man7.org/linux/man-pages/man7/tcp.7.html): TCP socket options và SO_KEEPALIVE.
