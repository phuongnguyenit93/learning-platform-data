# Tái sử dụng kết nối upstream với keepalive và các header phù hợp

## 1. Vì sao reverse proxy nên tái sử dụng kết nối tới backend?

Trong module **NETWORK_PROXY_NGINX**, Nginx làm web server và reverse proxy trước các backend, với virtual host, location, upstream, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán sự cố. Mỗi lần Nginx mở một kết nối TCP mới tới backend có thể phát sinh chi phí thiết lập kết nối, trao đổi TLS nếu dùng HTTPS upstream và tài nguyên socket ở cả hai phía.

Khi một API nhận hàng nghìn request ngắn, việc mở rồi đóng một kết nối upstream cho từng request có thể tạo nhiều TCP handshake, nhiều lần TLS handshake, nhiều socket ở trạng thái đóng chờ và tải không cần thiết lên backend. Nginx có thể **giữ lại một số kết nối upstream đã hoàn tất request ở trạng thái idle để tái sử dụng** cho request tiếp theo.

Cấu hình tối thiểu:

~~~nginx
http {
    upstream app_pool {
        server 10.20.1.11:8080;
        server 10.20.1.12:8080;

        keepalive 32;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;

            proxy_pass http://app_pool;
        }
    }
}
~~~

Có hai phần phải phối hợp:

- **keepalive 32** trong upstream: cho phép mỗi worker Nginx giữ tối đa 32 kết nối upstream nhàn rỗi trong cache của nhóm.
- **proxy_http_version 1.1** và **proxy_set_header Connection ""**: cho phép chặng HTTP proxy tới upstream sử dụng HTTP/1.1 persistent connection mà không gửi header Connection: close mặc định.

Chỉ khai báo **keepalive** mà vẫn gửi **Connection: close** tới backend thì kết nối không được giữ để tái sử dụng như mong muốn.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích khác nhau giữa kết nối client → Nginx và kết nối Nginx → upstream.
2. Cấu hình upstream keepalive với **keepalive**, **proxy_http_version** và các header phù hợp.
3. Hiểu keepalive là cache kết nối idle theo từng worker, không phải giới hạn tổng kết nối.
4. Phân biệt HTTP keepalive với TCP SO_KEEPALIVE, TLS session resumption và timeout.
5. Điều chỉnh **keepalive_requests**, **keepalive_time**, **keepalive_timeout** theo phiên bản và tải.
6. Hiểu tác động của keepalive lên **max_conns**, least_conn, nhiều worker và backend.
7. Kiểm tra tái sử dụng bằng log/backend connection metrics thay vì chỉ nhìn curl -v.
8. Nhận diện các trường hợp WebSocket, SSE và gRPC cần cấu hình riêng.

## 2. Kết nối client và kết nối upstream là hai chặng độc lập

Một request reverse proxy thường có hai kết nối:

~~~text
Browser / API client
        |
        | TCP + HTTP(S) connection A
        v
      Nginx
        |
        | TCP + HTTP(S) connection B
        v
   Backend application
~~~

Nginx kết thúc kết nối client ở một phía, sau đó tạo hoặc tái sử dụng một kết nối riêng tới upstream ở phía còn lại.

| Chặng | Kết nối | Chỉ thị thường liên quan |
| --- | --- | --- |
| Client → Nginx | Client keepalive | keepalive_timeout, keepalive_requests trong ngữ cảnh HTTP client |
| Nginx → HTTP upstream | Upstream keepalive cache | keepalive, keepalive_requests, keepalive_time, keepalive_timeout trong upstream; proxy_http_version, proxy_set_header |
| Nginx → TCP peer | TCP-level keepalive probes | proxy_socket_keepalive |
| Nginx → HTTPS upstream | TCP + TLS connection | Upstream keepalive và proxy_ssl_* |
| Client → HTTPS Nginx | TLS connection/session | ssl_* phía server, TLS session cache/ticket theo cấu hình |

Một client giữ kết nối tới Nginx không có nghĩa Nginx cũng giữ kết nối tới backend tương ứng. Tương tự, Nginx tái sử dụng upstream connection không yêu cầu client phải giữ cùng một kết nối HTTP.

**Upstream keepalive** trong bài này nói về HTTP proxy module với proxy_pass. Các module FastCGI, uwsgi, SCGI, gRPC và stream có chỉ thị/cơ chế riêng; không suy ra mọi cấu hình HTTP proxy đều áp dụng nguyên vẹn cho chúng.

## 3. TCP handshake, TLS handshake và chi phí của kết nối mới

### 3.1. Khi mở một TCP connection mới

Một kết nối TCP mới cần hoàn tất quá trình thiết lập kết nối giữa client và server, thường được minh họa bằng three-way handshake:

~~~text
Nginx                         Backend
  |                              |
  | -------- SYN --------------> |
  | <----- SYN + ACK ------------ |
  | -------- ACK --------------> |
  |                              |
  | ===== HTTP request =========>|
~~~

Khi upstream dùng HTTPS, sau TCP còn có quá trình TLS handshake để thương lượng tham số bảo mật và xác thực chứng thư theo cấu hình.

~~~text
Nginx                         HTTPS backend
  |                              |
  | ===== TCP established =====> |
  | ===== TLS handshake =======> |
  | <==== TLS handshake ======== |
  | ===== HTTP request =========>|
~~~

Khi kết nối HTTP/1.1 persistent được giữ mở sau một response, request tiếp theo có thể đi qua **cùng TCP/TLS connection**, không cần thiết lập lại từ đầu.

### 3.2. Lợi ích thực tế

Tái sử dụng upstream connection có thể:

- Giảm số TCP handshake.
- Giảm số TLS handshake cho HTTPS upstream.
- Giảm chi phí cấp phát/đóng socket và xử lý kết nối ở backend.
- Giảm số kết nối ngắn hạn và áp lực lên cổng ephemeral ở proxy/backend.
- Cải thiện latency của request ngắn khi trước đó chưa có kết nối tới backend.
- Làm lưu lượng giữa Nginx và backend ổn định hơn khi request đến liên tục.

Lợi ích thực tế phụ thuộc tỷ lệ request, thời gian giữ kết nối, backend, TLS, số worker và cấu hình. Nếu request rất dài hoặc traffic thưa, cache idle có thể ít được dùng; nếu backend đóng kết nối sớm, Nginx vẫn phải mở kết nối mới.

### 3.3. Keepalive không loại bỏ mọi handshake

Khi kết nối idle hết hạn, backend đóng socket, Nginx loại connection khỏi cache hoặc worker không có connection phù hợp, request tiếp theo sẽ cần một connection mới. Keepalive **giảm số lần mở mới**, không đảm bảo không bao giờ mở mới.

## 4. Cấu hình upstream keepalive đúng cách

### 4.1. Mẫu cấu hình HTTP/1.1 phổ biến

~~~nginx
http {
    upstream orders_backend {
        server 10.20.1.11:8080;
        server 10.20.1.12:8080;

        # Số kết nối upstream idle tối đa trong cache của mỗi worker.
        keepalive 32;
    }

    server {
        listen 8080;
        server_name orders.example.test;

        location /api/ {
            proxy_http_version 1.1;

            # Xóa Connection: close khỏi request gửi tới upstream.
            proxy_set_header Connection "";

            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_pass http://orders_backend;
        }
    }
}
~~~

Ba phần quan trọng:

1. **keepalive 32** nằm trong khối upstream.
2. **proxy_http_version 1.1** nằm trong ngữ cảnh HTTP proxy thích hợp; nó quy định phiên bản HTTP ở chặng Nginx → upstream.
3. **proxy_set_header Connection ""** làm Nginx không gửi header Connection tới upstream. HTTP/1.1 mặc định hỗ trợ persistent connection khi không bị yêu cầu đóng.

### 4.2. Vì sao phải xóa Connection?

Nginx có giá trị mặc định cho request gửi tới upstream:

~~~nginx
proxy_set_header Connection close;
~~~

Header **Connection** là hop-by-hop header, điều khiển kết nối của chặng HTTP hiện tại. Nếu request gửi đến backend có **Connection: close**, backend có thể đóng connection sau response, làm mất khả năng tái sử dụng.

Với upstream HTTP/1.1, cấu hình:

~~~nginx
proxy_http_version 1.1;
proxy_set_header Connection "";
~~~

xóa header Connection khỏi request được chuyển tiếp. Khi đó persistent connection có thể được dùng theo quy tắc HTTP/1.1 và cơ chế keepalive của Nginx.

Không cần đặt:

~~~nginx
# Thường không cần và không phải mẫu khuyến nghị:
# proxy_set_header Connection "keep-alive";
~~~

HTTP/1.1 đã hỗ trợ kết nối persistent theo mặc định. Xóa header hop-by-hop Connection là cách rõ ràng hơn và tránh truyền một giá trị Connection không phù hợp.

### 4.3. proxy_http_version và khác biệt phiên bản Nginx

Chỉ thị **proxy_http_version** điều khiển phiên bản HTTP được dùng khi proxy request tới upstream.

- Trong các phiên bản Nginx cũ, giá trị mặc định là **1.0**.
- Từ **Nginx 1.29.7**, mặc định được đổi thành **1.1**.
- Khai báo rõ **proxy_http_version 1.1;** giúp cấu hình dễ đọc và nhất quán giữa các bản Nginx đang vận hành.

Đừng dựa vào default của một máy phát triển rồi giả định tất cả container/VM production đang dùng cùng phiên bản. Kiểm tra binary thực tế bằng:

~~~bash
nginx -v
nginx -V
~~~

### 4.4. Header Host và các forwarded headers

Một cấu hình reverse proxy thường cần:

~~~nginx
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
~~~

| Header | Mục đích | Lưu ý |
| --- | --- | --- |
| Host | Cho backend biết hostname client yêu cầu | $host thường phù hợp khi backend cần nhận hostname public; một số backend cần host nội bộ khác. |
| X-Real-IP | Truyền địa chỉ client theo góc nhìn Nginx | Cần cấu hình RealIP/trusted proxy đúng nếu Nginx đứng sau load balancer. |
| X-Forwarded-For | Truyền chuỗi địa chỉ qua các proxy | Không tự xác thực IP; phải có ranh giới tin cậy. |
| X-Forwarded-Proto | Truyền scheme phía client đến Nginx | Nếu TLS kết thúc ở proxy trước, cần chuẩn hóa theo topology. |
| Connection | Header hop-by-hop điều khiển connection | Với upstream HTTP/1.1 keepalive thông thường, xóa bằng giá trị rỗng. |

**Host** và các forwarded headers không tự bật keepalive. Chúng mang ngữ cảnh request cho ứng dụng. **Connection ""** mới là phần cần chú ý để tránh gửi chỉ thị đóng kết nối tới upstream.

Một lưu ý về kế thừa: nếu khai báo bất kỳ **proxy_set_header** nào ở cấp location, các **proxy_set_header** ở cấp cha không tự động được kế thừa từng dòng. Hãy đặt đầy đủ các header cần thiết ở đúng cấp để tránh vô tình làm mất Host hoặc forwarded headers.

## 5. keepalive 32 nghĩa là gì?

Chỉ thị:

~~~nginx
upstream app_pool {
    server 10.20.1.11:8080;
    server 10.20.1.12:8080;
    keepalive 32;
}
~~~

**keepalive 32** đặt số lượng kết nối idle tối đa được lưu trong cache của mỗi worker process cho nhóm upstream đó.

Nó **không** có nghĩa:

- Tổng cộng toàn Nginx chỉ mở 32 kết nối tới backend.
- Mỗi backend chỉ nhận tối đa 32 kết nối.
- Nginx chỉ có thể xử lý 32 request đồng thời.
- 32 kết nối đang hoạt động được giữ lại trong cache.
- Mỗi client được gắn cố định vào một connection.
- Backend bắt buộc giữ kết nối trong một khoảng thời gian cụ thể.

Kết nối chỉ được giữ trong cache khi **đã hoàn thành request/response và trở thành idle**, backend không đóng nó và Nginx có thể tái sử dụng.

### 5.1. Cache được tính theo từng worker

Giả sử:

~~~nginx
worker_processes 4;

http {
    upstream app_pool {
        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
        keepalive 32;
    }
}
~~~

Mỗi worker có cache idle riêng. Trong điều kiện tất cả worker đều có thể lấp đầy cache, tổng số idle connection được giữ **có thể đạt khoảng 4 × 32 = 128** cho upstream group này.

| Worker | Giới hạn idle cache |
| --- | ---: |
| Worker 1 | 32 |
| Worker 2 | 32 |
| Worker 3 | 32 |
| Worker 4 | 32 |
| Tổng lý thuyết | 128 |

Đây là **giới hạn cache idle tối đa theo worker**, không phải số kết nối đang hoạt động và cũng không phải dự báo số socket thực tế. Traffic distribution, backend close, timeout và số request đồng thời sẽ quyết định lượng thực tế.

### 5.2. Cache keepalive có phạm vi upstream group

Nếu upstream group có nhiều server, cache được sử dụng để giữ các connection nhàn rỗi tới những server trong nhóm. **keepalive 32** không phải “32 connection cho từng server”. Khi số idle connections vượt mức, Nginx đóng các kết nối ít được dùng gần đây hơn theo cơ chế cache.

### 5.3. keepalive không thay đổi thuật toán cân bằng tải

~~~nginx
upstream app_pool {
    least_conn;

    server 10.20.1.11:8080;
    server 10.20.1.12:8080;

    keepalive 32;
}
~~~

Ở đây:

- **least_conn** quyết định peer dựa trên số kết nối đang hoạt động theo quy tắc thuật toán.
- **keepalive** quyết định có giữ lại một số connection idle để tái sử dụng không.

Tương tự, có thể kết hợp keepalive với round robin mặc định, **ip_hash** hoặc **hash** nếu cấu hình và module hỗ trợ. Keepalive **không tạo sticky session**; request vẫn được chọn upstream theo thuật toán đang dùng.

## 6. Ba chỉ thị điều khiển vòng đời connection trong upstream

Ngoài **keepalive**, HTTP upstream module có ba chỉ thị giúp quản lý số request và thời gian sống của connection idle/đang được tái sử dụng.

### 6.1. keepalive_requests

~~~nginx
upstream app_pool {
    keepalive 32;
    keepalive_requests 1000;
}
~~~

**keepalive_requests** quy định số request tối đa có thể được phục vụ qua một keepalive connection. Sau khi đạt giới hạn, connection được đóng sau khi xử lý request cuối cùng.

- Default thông dụng: **1000**.
- Được giới thiệu từ **Nginx 1.15.3**.
- Tăng quá cao có thể làm bộ nhớ trên mỗi connection tăng theo thời gian ở một số trường hợp.
- Giảm quá thấp làm connection bị thay thường xuyên hơn và tăng chi phí handshake.

Không nên đặt một giá trị cực lớn với mục đích “không bao giờ đóng connection”. Việc xoay vòng connection có chủ đích giúp giải phóng tài nguyên và giảm tác động của connection tồn tại quá lâu.

### 6.2. keepalive_time

~~~nginx
upstream app_pool {
    keepalive 32;
    keepalive_requests 1000;
    keepalive_time 1h;
}
~~~

**keepalive_time** đặt thời gian tối đa mà một keepalive connection được dùng để xử lý request. Sau khi khoảng thời gian này qua đi, connection được đóng sau khi xử lý request tiếp theo.

- Default: **1 giờ**.
- Có từ **Nginx 1.19.10**.
- Không phải timeout chờ idle giữa hai request.
- Không phải tổng thời gian của một request đơn lẻ.
- Không phải thời hạn TLS certificate hoặc TLS session ticket.

Chỉ thị này giúp giới hạn tuổi đời của connection được tái sử dụng. Nó có thể hữu ích khi backend được rollout hoặc cần xoay vòng connection định kỳ.

### 6.3. keepalive_timeout

~~~nginx
upstream app_pool {
    keepalive 32;
    keepalive_requests 1000;
    keepalive_time 1h;
    keepalive_timeout 30s;
}
~~~

**keepalive_timeout** quy định thời gian tối đa một kết nối upstream idle được giữ trong cache trước khi Nginx đóng nó.

- Default: **60 giây**.
- Đây là thời gian idle của connection, không phải thời gian tối đa xử lý request.
- Nếu backend đóng connection sớm hơn, Nginx không thể buộc backend giữ nó.
- Giá trị cần tương thích với idle timeout ở backend, load balancer hoặc firewall trên đường đi.

Để giảm khả năng Nginx lấy lại một connection mà backend hoặc middlebox đã đóng do idle timeout, thường cân nhắc đặt upstream **keepalive_timeout ngắn hơn** timeout idle của backend/hạ tầng trung gian. Đây là cách giảm rủi ro, không loại bỏ mọi race condition: peer vẫn có thể đóng connection ngay sau khi Nginx kiểm tra.

### 6.4. So sánh ba chỉ thị

| Chỉ thị | Điều khiển | Default | Mốc phiên bản |
| --- | --- | --- | --- |
| keepalive_requests | Số request tối đa trên một keepalive connection | 1000 | 1.15.3 |
| keepalive_time | Thời gian tối đa connection được dùng để xử lý request | 1h | 1.19.10 |
| keepalive_timeout | Thời gian tối đa connection idle được giữ trong cache | 60s | Có từ 1.1.4 |

Các mốc và giá trị mặc định cần được đối chiếu với tài liệu của **binary đang chạy**. Nếu Nginx cũ không nhận một directive, **nginx -t** sẽ báo lỗi; không xóa directive theo phỏng đoán nếu chưa xem mục tiêu vận hành.

## 7. Cấu hình đầy đủ cho API HTTP phía sau Nginx

Một cấu hình tham khảo:

~~~nginx
worker_processes auto;

events {
    worker_connections 2048;
}

http {
    upstream api_nodes {
        least_conn;

        server 10.20.1.11:8080 max_fails=2 fail_timeout=10s;
        server 10.20.1.12:8080 max_fails=2 fail_timeout=10s;

        keepalive 64;
        keepalive_requests 1000;
        keepalive_time 1h;
        keepalive_timeout 30s;
    }

    log_format upstream_timing
        'client=$remote_addr request="$request" '
        'status=$status upstream="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'connect="$upstream_connect_time" '
        'header="$upstream_header_time" '
        'response="$upstream_response_time" '
        'request_time=$request_time';

    server {
        listen 8080;
        server_name api.example.test;

        access_log /var/log/nginx/api-upstream.log upstream_timing;

        location /api/ {
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_connect_timeout 3s;
            proxy_send_timeout 30s;
            proxy_read_timeout 30s;

            proxy_pass http://api_nodes;
        }
    }
}
~~~

Điểm cần đọc:

- Hai backend nằm trong một upstream group và được chọn bằng **least_conn**.
- **keepalive 64** là số idle connection tối đa trong cache của mỗi worker.
- Các header được gửi tới backend để truyền hostname và ngữ cảnh client.
- **proxy_http_version 1.1** và **Connection ""** cho phép persistent connection trên chặng upstream.
- Timeout điều khiển các giai đoạn giao tiếp, không thay thế keepalive timeout.
- Log cung cấp địa chỉ upstream và thời gian để điều tra.

Ví dụ dùng địa chỉ private minh họa. Trong production, thay bằng endpoint backend thực, kiểm tra firewall, routing, health, xác thực và quyền ghi log. Không copy giá trị **64**, timeout hoặc số worker mà chưa đo tải.

## 8. Backend cũng phải hỗ trợ persistent connection

Nginx không thể giữ một kết nối sống nếu backend chủ động đóng nó hoặc giao thức response không cho biết ranh giới message phù hợp.

### 8.1. HTTP/1.1 persistence

HTTP/1.1 hỗ trợ persistent connections theo mặc định, trừ khi một phía yêu cầu đóng connection. Backend cần:

- Không gửi **Connection: close** nếu muốn connection tiếp tục dùng.
- Trả response có framing hợp lệ, thường bằng **Content-Length** hoặc chunked transfer encoding.
- Đọc và xử lý đầy đủ request body trước khi tái sử dụng connection.
- Không để một request lỗi làm parser của request tiếp theo bị lệch trạng thái.
- Có idle timeout phù hợp với Nginx.

Nếu backend dùng HTTP/1.0 hoặc framework tự đóng connection sau response, keepalive pool của Nginx có thể không giữ được kết nối để tái sử dụng.

### 8.2. Backend đóng connection không phải lúc nào cũng là lỗi

Một server có thể đóng connection vì:

- Idle timeout đã đến.
- Đạt giới hạn số request trên connection.
- Đang graceful restart/deploy.
- Có lỗi giao thức hoặc server chủ động từ chối reuse.
- Network middlebox đã đóng socket.

Nginx cần tạo connection mới khi cache không còn connection dùng được. Đó là hành vi bình thường, không tự động có nghĩa cấu hình keepalive sai.

### 8.3. Phải phối hợp idle timeout hai phía

Ví dụ:

~~~text
Nginx upstream keepalive_timeout: 20s
Backend idle timeout:             30s
Load balancer idle timeout:       25s
~~~

Đặt Nginx ngắn hơn các timeout idle phía sau có thể giúp Nginx chủ động đóng connection trước khi backend/middlebox đóng nó. Tuy nhiên, các thiết bị mạng có thể có timeout khác nhau hoặc connection có thể bị reset bất ngờ. Cần đo bằng log và thử nghiệm, không xem con số minh họa là chuẩn chung.

## 9. keepalive và max_conns: giới hạn nào đang được đếm?

Một nhầm lẫn phổ biến là nghĩ:

~~~nginx
upstream app_pool {
    server 10.20.1.11:8080 max_conns=20;
    keepalive 20;
}
~~~

nghĩa là backend chỉ có tối đa 20 TCP connections. Thực tế hai chỉ thị khác nhau:

- **max_conns** giới hạn số kết nối đang hoạt động tới một upstream server theo phạm vi áp dụng.
- **keepalive** giới hạn số kết nối idle được cache của nhóm upstream trên mỗi worker.

Nếu có shared memory zone, trạng thái active connection và giới hạn **max_conns** có thể được phối hợp giữa các worker. Nhưng nếu có idle keepalive connections ở nhiều worker, **tổng active + idle TCP connections có thể vượt max_conns**.

Ví dụ:

~~~nginx
http {
    upstream app_pool {
        zone app_pool 128k;

        server 10.20.1.11:8080 max_conns=20;
        server 10.20.1.12:8080 max_conns=20;

        keepalive 32;
    }
}
~~~

Không nên diễn giải **max_conns=20** và **keepalive 32** như một giới hạn tổng socket là 20 hoặc 32. Muốn bảo vệ backend, hãy theo dõi active/idle connection, giới hạn ở backend/load balancer và capacity planning.

### 9.1. Keepalive không làm least_conn thấy CPU

**least_conn** dùng số kết nối đang hoạt động, không đo trực tiếp CPU, RAM, số query database hoặc độ phức tạp request. Kết nối idle trong cache không phải request đang xử lý.

Nếu backend A xử lý một request mất 10 ms còn backend B xử lý một request mất 30 giây, chỉ đếm request rate có thể không phản ánh tải. Keepalive giúp giảm chi phí mở kết nối, còn thuật toán cân bằng tải vẫn có tiêu chí riêng.

### 9.2. Nhiều worker làm tổng socket tăng

Nếu Nginx có 8 worker và **keepalive 32**, cache idle tối đa theo lý thuyết có thể lên đến 256 connection trong upstream group. Nếu backend cũng giữ connection từ các Nginx instance khác, số socket thực tế còn cao hơn.

Đừng đặt cache idle quá lớn cho mọi upstream nếu backend có giới hạn file descriptor hoặc connection thấp. Tính tổng theo **số worker × số instance × số upstream group**, rồi kiểm chứng bằng metric.

## 10. keepalive khác TCP SO_KEEPALIVE

Hai thuật ngữ đều có chữ keepalive nhưng phục vụ hai mục đích khác nhau.

### 10.1. HTTP upstream keepalive

~~~nginx
upstream app_pool {
    server 10.20.1.11:8080;
    keepalive 32;
}

location / {
    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_pass http://app_pool;
}
~~~

Nginx giữ connection HTTP đã hoàn thành request ở trạng thái idle để tái sử dụng cho request sau. Đây là **connection reuse ở tầng ứng dụng HTTP**.

### 10.2. TCP SO_KEEPALIVE

~~~nginx
location / {
    proxy_socket_keepalive on;
    proxy_pass http://app_pool;
}
~~~

**proxy_socket_keepalive on;** bật tùy chọn **SO_KEEPALIVE** trên socket TCP đi tới upstream. Hệ điều hành có thể gửi TCP keepalive probes để kiểm tra một kết nối TCP idle còn tồn tại hay không theo timer hệ thống.

Nó:

- Không tạo cache HTTP idle connections.
- Không làm mất tác dụng của **Connection: close**.
- Không thay thế **keepalive 32**.
- Không phải heartbeat nghiệp vụ hoặc HTTP health check.
- Không tự xác định backend có xử lý request đúng hay không.

TCP keepalive probes thường có thời gian chờ và chu kỳ do hệ điều hành điều khiển. Bật chỉ thị này không có nghĩa Nginx gửi probe sau đúng vài giây theo ý người cấu hình.

### 10.3. Bảng so sánh

| Cơ chế | Tầng | Mục tiêu |
| --- | --- | --- |
| upstream keepalive | HTTP upstream | Tái sử dụng connection đã hoàn thành request. |
| proxy_http_version 1.1 + Connection rỗng | HTTP | Cho phép persistence trên chặng proxy. |
| proxy_socket_keepalive on | TCP | Bật SO_KEEPALIVE/probe của hệ điều hành trên socket. |
| keepalive_timeout trong upstream | HTTP upstream cache | Đóng connection idle sau thời gian quy định. |
| keepalive_timeout ở server/http | Client → Nginx | Thời gian chờ kết nối client idle. |
| TLS session resumption | TLS | Giảm chi phí handshake cho một kết nối TLS mới trong điều kiện hỗ trợ. |

Không dùng **proxy_socket_keepalive** như cách sửa lỗi Nginx không tái sử dụng HTTP connection. Trước hết phải kiểm tra upstream keepalive và các header HTTP.

## 11. TLS upstream: reuse connection khác TLS session resumption

Nếu Nginx kết nối HTTPS tới backend:

~~~nginx
http {
    upstream secure_api {
        server api.internal.example:8443;
        keepalive 32;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_http_version 1.1;
            proxy_set_header Connection "";

            proxy_ssl_server_name on;
            proxy_ssl_name api.internal.example;

            proxy_ssl_verify on;
            proxy_ssl_trusted_certificate /etc/nginx/ca/internal-ca.pem;

            proxy_pass https://secure_api;
        }
    }
}
~~~

Một upstream keepalive connection có thể tái sử dụng **cùng TCP connection và TLS connection đã thiết lập**, tránh phải bắt đầu một TLS handshake mới cho request tiếp theo trên connection đó.

Phân biệt:

- **Connection reuse:** giữ nguyên một connection đang mở và dùng tiếp.
- **TLS session resumption:** mở một connection TLS mới nhưng có thể rút ngắn handshake bằng session/ticket nếu client và server hỗ trợ.
- **TLS certificate verification:** vẫn cần xác minh danh tính backend khi thiết lập connection; keepalive không làm chứng thư sai trở thành hợp lệ.

Tên nhóm **secure_api** khác hostname trong chứng thư. Vì vậy cần cấu hình đúng SNI, tên xác minh và CA trust. Không tắt **proxy_ssl_verify** để “tăng tốc keepalive”.

## 12. Những trường hợp cần cơ chế riêng: WebSocket, SSE và gRPC

### 12.1. WebSocket

WebSocket bắt đầu bằng HTTP Upgrade và sau đó trở thành một kết nối hai chiều sống lâu:

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        ""      close;
    }

    upstream ws_pool {
        server 10.20.1.11:9000;
        server 10.20.1.12:9000;
    }

    server {
        listen 8080;

        location /ws/ {
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;

            proxy_read_timeout 1h;
            proxy_pass http://ws_pool;
        }
    }
}
~~~

Ở đây **Connection: upgrade** là một phần của handshake WebSocket, không được thay bằng **Connection ""** giống HTTP request thông thường. Sau khi Upgrade thành công, kết nối đang hoạt động không phải idle connection trong upstream keepalive cache.

**Đừng áp dụng cấu hình HTTP keepalive thông thường vào location WebSocket rồi xóa header Connection**, vì có thể làm hỏng handshake Upgrade.

### 12.2. Server-Sent Events (SSE)

SSE là response HTTP dạng stream từ backend tới client. Kết nối đang truyền event là active, không phải idle connection chờ tái sử dụng.

~~~nginx
location /events/ {
    proxy_buffering off;
    proxy_read_timeout 1h;
    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_pass http://events_pool;
}
~~~

**proxy_buffering off** liên quan đến buffering response, không phải upstream keepalive. Khi stream kết thúc, connection có thể được xử lý theo cơ chế HTTP và có thể được tái sử dụng nếu các điều kiện persistence phù hợp; trong khi stream đang mở, nó không nằm trong cache idle.

### 12.3. gRPC

gRPC sử dụng HTTP/2 và có module/chỉ thị riêng như **grpc_pass**. Không giả định **proxy_http_version 1.1** hoặc cấu hình **proxy_set_header Connection ""** của HTTP proxy là cách cấu hình gRPC upstream.

**proxy_socket_keepalive** cũng là TCP-level socket option, có thể liên quan đến kết nối TCP dài, nhưng không phải HTTP/2 stream keepalive hay gRPC health checking. Với gRPC, hãy dùng cấu hình module gRPC, deadline, keepalive/health policy của client/server và tài liệu phiên bản tương ứng.

## 13. Keepalive và timeout: không nhầm idle timeout với thời gian xử lý

Các timeout khác nhau điều khiển các giai đoạn khác nhau.

| Chỉ thị | Phạm vi | Ý nghĩa |
| --- | --- | --- |
| keepalive_timeout trong upstream | Nginx → upstream | Thời gian connection idle được giữ trong cache. |
| keepalive_time trong upstream | Nginx → upstream | Tuổi tối đa connection được dùng để xử lý request trước khi đóng sau request tiếp theo. |
| keepalive_requests trong upstream | Nginx → upstream | Số request tối đa qua một connection. |
| proxy_connect_timeout | Nginx → upstream | Thời gian chờ thiết lập kết nối. |
| proxy_send_timeout | Nginx → upstream | Khoảng chờ giữa các lần ghi request tới upstream. |
| proxy_read_timeout | Upstream → Nginx | Khoảng chờ giữa các lần đọc response từ upstream. |
| client_body_timeout | Client → Nginx | Khoảng chờ giữa các lần đọc request body từ client. |
| keepalive_timeout ở HTTP/server | Client → Nginx | Thời gian chờ kết nối client idle. |

**proxy_read_timeout** không phải giới hạn tổng thời gian backend xử lý một request. Nó là khoảng chờ giữa các lần đọc liên tiếp; nếu backend vẫn gửi dữ liệu định kỳ, response stream có thể kéo dài hơn giá trị này.

Ví dụ:

~~~nginx
upstream api_pool {
    server 10.20.1.11:8080;
    keepalive 32;
    keepalive_timeout 20s;
}

location /api/ {
    proxy_http_version 1.1;
    proxy_set_header Connection "";

    proxy_connect_timeout 3s;
    proxy_send_timeout 30s;
    proxy_read_timeout 30s;

    proxy_pass http://api_pool;
}
~~~

**keepalive_timeout 20s** không có nghĩa một request được phép xử lý tối đa 20 giây. Nó là thời gian Nginx giữ connection sau khi connection đã idle.

## 14. Logging và quan sát connection reuse

### 14.1. Log thời gian upstream

~~~nginx
http {
    log_format upstream_keepalive
        'client=$remote_addr request="$request" status=$status '
        'upstream="$upstream_addr" upstream_status="$upstream_status" '
        'connect="$upstream_connect_time" '
        'header="$upstream_header_time" '
        'response="$upstream_response_time" '
        'request_time=$request_time';

    access_log /var/log/nginx/upstream-keepalive.log upstream_keepalive;
}
~~~

Các biến hữu ích:

| Biến | Ý nghĩa |
| --- | --- |
| $upstream_addr | Địa chỉ upstream đã được thử/chọn; có thể chứa nhiều giá trị nếu retry. |
| $upstream_status | HTTP status của upstream theo từng lần thử. |
| $upstream_connect_time | Thời gian thiết lập kết nối upstream. |
| $upstream_header_time | Thời gian nhận response header từ upstream. |
| $upstream_response_time | Thời gian nhận response upstream. |
| $request_time | Thời gian xử lý request tổng thể ở Nginx. |

Nếu connection được tái sử dụng, thời gian connect có thể rất nhỏ hoặc được thể hiện theo cách khác tùy trường hợp và phiên bản. **Không dùng riêng $upstream_connect_time để kết luận chắc chắn một request đã reuse connection**.

### 14.2. Backend cần ghi nhận connection ID hoặc remote port

Một cách xác minh tốt là để backend ghi log:

~~~text
timestamp
request path
remote address
remote source port
connection ID
request sequence on connection
response status
~~~

Nếu nhiều request liên tiếp đến từ cùng một Nginx source port và backend ghi nhận chúng trên cùng connection, đó là bằng chứng tốt hơn về reuse so với việc chỉ nhìn client curl -v.

Với HTTP/1.1, nhiều request có thể đi qua cùng TCP connection tuần tự. Nếu backend hỗ trợ concurrent protocol khác hoặc nhiều connection, cách nhận diện cần phù hợp giao thức.

### 14.3. Kiểm tra socket ở máy backend

Trên Linux, có thể xem các TCP connection hiện có:

~~~bash
# Liệt kê TCP socket đang established.
sudo ss -tnp state established

# Xem thông tin socket và process theo quyền hiện có.
sudo ss -tnp
~~~

Lọc theo địa chỉ/cổng backend trong môi trường thực tế để quan sát connection từ Nginx. Số socket đang mở không nói riêng socket nào idle trong cache hay đang phục vụ request; kết hợp với log ứng dụng và thời điểm request.

### 14.4. curl -v chỉ quan sát chặng client → Nginx

~~~bash
curl -v http://127.0.0.1:8080/api/health
~~~

Dòng như **Connection #0 left intact** nói về connection giữa curl và Nginx. Nó **không chứng minh** Nginx đã tái sử dụng connection tới backend. Muốn đo upstream reuse, cần log hoặc metrics ở backend, Nginx và hệ điều hành.

## 15. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Nginx vẫn mở connection mới cho mỗi request | Chưa có keepalive, sai ngữ cảnh hoặc header Connection: close còn được gửi | Kiểm tra upstream, proxy_http_version, proxy_set_header Connection. |
| keepalive 32 không làm giảm số socket như kỳ vọng | Request quá thưa, backend đóng connection, worker khác nhau hoặc timeout idle ngắn | Quan sát remote port, backend close logs và cache theo worker. |
| Backend log Connection: close | Nginx gửi header close hoặc cấu hình/backend chủ động đóng | Kiểm tra header nhận được và response headers. |
| Backend trả lỗi sau khi tái sử dụng connection | Backend/middlebox đã đóng idle socket, race condition hoặc keepalive timeout không phù hợp | So sánh idle timeout hai phía, log reset/close, thử timeout ngắn hơn. |
| nginx -t báo unknown directive keepalive_time | Phiên bản Nginx cũ chưa hỗ trợ directive | Kiểm tra nginx -v, nginx -V, tài liệu đúng phiên bản. |
| HTTP/1.1 được bật nhưng không reuse | Connection: close vẫn có mặt, backend không persistent hoặc response framing sai | Kiểm tra request/response headers và connection log ở backend. |
| Tổng socket vượt max_conns | Idle keepalive, nhiều worker/instance; nhầm active với total connections | Đếm active và idle riêng, xem shared zone và từng worker. |
| Tăng keepalive làm backend quá nhiều idle connection | Cache mỗi worker quá lớn và nhiều Nginx instance | Tính tổng worker × instance × cache; giảm keepalive và theo dõi. |
| 502 sau một thời gian idle | Upstream hoặc middlebox đóng connection trước khi Nginx tái sử dụng | Kiểm tra error log, idle timeout, stale connection và backend. |
| WebSocket handshake thất bại | Xóa Connection hoặc thiếu Upgrade headers | Dùng cấu hình Upgrade/Connection riêng cho WebSocket. |
| SSE không gửi event ngay | Response buffering hoặc proxy_read_timeout không phù hợp | Kiểm tra proxy_buffering, heartbeat và timeout. |
| gRPC lỗi khi copy cấu hình proxy HTTP | Dùng sai module/directive hoặc HTTP version | Dùng grpc_pass và cấu hình gRPC tương ứng. |
| curl -v cho thấy client keepalive nhưng backend vẫn mở socket mới | Đang quan sát nhầm chặng client → Nginx | Xem remote port/connection ID ở backend. |
| Latency không cải thiện dù có keepalive | Chi phí backend/DB/CPU chi phối hoặc traffic không reuse được | Đo connect time, TLS handshake, p95/p99 và backend metrics. |

### Quy trình chẩn đoán

1. Xác định Nginx đang proxy tới upstream group nào.
2. Kiểm tra **keepalive** nằm trong đúng upstream group.
3. Xác nhận **proxy_http_version 1.1** trên location proxy HTTP.
4. Xác nhận **proxy_set_header Connection ""** không bị ghi đè bởi cấu hình cấp thấp hơn.
5. Kiểm tra backend response có **Connection: close** hay không và body framing có hợp lệ.
6. So sánh idle timeout của Nginx, backend và load balancer.
7. Đếm số worker và ước lượng cache idle tối đa.
8. Đối chiếu **max_conns**, shared zone và số socket thực tế.
9. Dùng backend connection logs để xác nhận reuse.
10. Kiểm tra WebSocket/SSE/gRPC có đang dùng cơ chế riêng hay bị áp cấu hình HTTP thông thường.

## 16. Lab: chứng minh Nginx tái sử dụng HTTP upstream connection

Bài lab dùng một Nginx reverse proxy và một backend HTTP có khả năng ghi log **remote port/connection ID**. Mục tiêu là quan sát nhiều request từ Nginx tới backend đi qua cùng một TCP connection.

### 16.1. Sơ đồ lab

~~~text
Client (curl hoặc HTTP test client)
       |
       | HTTP/1.1
       v
Nginx :8080
       |
       | HTTP/1.1 persistent
       v
Backend :3000
       |
       +-- Log remote source port
       +-- Log connection ID / request sequence
~~~

Giả định backend lab hỗ trợ HTTP/1.1 persistent connection, response có framing hợp lệ và **không tự gửi Connection: close**. Nếu backend tự đóng mỗi response, Nginx không thể reuse connection dù cấu hình keepalive đúng.

### 16.2. Cấu hình Nginx

~~~nginx
events {
    worker_connections 1024;
}

http {
    log_format keepalive_lab
        'request="$request" status=$status '
        'upstream="$upstream_addr" '
        'connect="$upstream_connect_time" '
        'response="$upstream_response_time"';

    upstream backend_lab {
        server 127.0.0.1:3000;

        keepalive 16;
        keepalive_requests 100;
        keepalive_time 10m;
        keepalive_timeout 20s;
    }

    server {
        listen 127.0.0.1:8080;
        server_name keepalive.lab.test;

        access_log /var/log/nginx/keepalive-lab.log keepalive_lab;

        location / {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;

            proxy_connect_timeout 3s;
            proxy_read_timeout 10s;

            proxy_pass http://backend_lab;
        }
    }
}
~~~

Các con số trong lab được đặt nhỏ để dễ quan sát. **keepalive_requests 100** và **keepalive_time 10m** là giá trị thử nghiệm, không phải đề xuất production. Nếu binary không hỗ trợ **keepalive_time**, hãy kiểm tra phiên bản và bỏ chỉ thị đó chỉ trong bản lab phù hợp, không thay đổi cấu hình production.

### 16.3. Kiểm tra và nạp cấu hình

~~~bash
# Kiểm tra cấu hình.
sudo nginx -t

# Xem cấu hình hiệu lực nếu cần.
sudo nginx -T

# Chỉ reload trong môi trường lab.
sudo nginx -s reload
~~~

Không chạy reload trên dịch vụ đang phục vụ người dùng chỉ để thực hành. Trong container, lệnh và đường dẫn log có thể khác.

### 16.4. Gửi nhiều request qua cùng client connection

Dùng một HTTP/1.1 test client có khả năng gửi **nhiều request tuần tự trên cùng kết nối tới Nginx**. Gửi nhiều request tới /health hoặc endpoint echo. Không dùng nhiều lần gọi curl độc lập rồi giả định chúng cùng một client connection.

Một ví dụ request bằng curl để kiểm tra phản hồi:

~~~bash
curl -v --http1.1 \
  -H 'Host: keepalive.lab.test' \
  http://127.0.0.1:8080/health
~~~

Lệnh trên quan sát kết nối curl → Nginx. Muốn chứng minh **Nginx → backend** được reuse, backend cần log remote port/connection ID qua nhiều request.

### 16.5. Quan sát backend và Nginx

Ghi lại:

- Số TCP connections mới được backend chấp nhận.
- Remote source port mà backend thấy từ Nginx.
- Số request xử lý trên mỗi connection.
- Số idle connections còn lại sau khi request hoàn tất.
- Thời điểm backend hoặc Nginx đóng connection.
- Log Nginx gồm upstream address, status và connect time.

**Kết quả mong đợi:** khi nhiều request được chuyển tới cùng worker và backend không đóng connection, một số request tiếp theo có thể sử dụng cùng remote source port/connection ID. Không nhất thiết mọi request đều dùng cùng connection: worker khác có cache riêng, request có thể được chọn worker khác và connection có thể hết hạn.

### 16.6. Thử tắt keepalive đúng cách để so sánh

Trong lab riêng, thay upstream:

~~~nginx
upstream backend_lab {
    server 127.0.0.1:3000;
}
~~~

và cấu hình proxy:

~~~nginx
location / {
    # Giá trị Connection close làm backend đóng sau response.
    proxy_http_version 1.1;
    proxy_set_header Connection close;

    proxy_pass http://backend_lab;
}
~~~

Sau **nginx -t** và reload lab, gửi cùng lượng request. Backend thường sẽ ghi nhận nhiều connection mới hơn so với cấu hình reuse.

Đây là phép thử đối chứng. **Không triển khai Connection close trong cấu hình production chỉ để đơn giản hóa**, vì nó triệt tiêu lợi ích upstream keepalive.

### 16.7. Thử idle timeout và connection đóng từ backend

Nếu backend có thể cấu hình idle timeout trong lab:

1. Đặt idle timeout backend dài hơn Nginx.
2. Gửi request, chờ connection idle, gửi request tiếp.
3. Quan sát cùng remote port được reuse nếu connection còn sống.
4. Đảo lại: đặt backend idle timeout ngắn hơn Nginx.
5. Chờ backend đóng connection, gửi request mới và quan sát Nginx mở connection khác hoặc xử lý lỗi kết nối tùy thời điểm.

Không giả định Nginx có thể luôn phát hiện một socket đã bị middlebox đóng trước khi ghi request tiếp theo. Theo dõi error log và thử trên backend lab có thể tái lập.

## 17. Bài tập và câu hỏi tự kiểm tra

### Bài 1. Sửa cấu hình thiếu header

Cho cấu hình:

~~~nginx
upstream app_pool {
    server 10.20.1.11:8080;
    keepalive 32;
}

location /api/ {
    proxy_pass http://app_pool;
}
~~~

Hãy giải thích vì sao chỉ thêm **keepalive 32** chưa đủ. Viết lại location với **proxy_http_version 1.1**, **proxy_set_header Connection ""** và các header Host/forwarded phù hợp.

### Bài 2. Tính cache idle theo worker

Nginx có **6 worker**, một upstream group đặt **keepalive 24**.

1. Cache idle tối đa theo lý thuyết của cả instance là bao nhiêu?
2. Nếu chỉ có một worker nhận traffic, các worker khác có tự chia sẻ cache idle của nó không?
3. Nếu có ba Nginx pod giống nhau, tổng cache idle tối đa lý thuyết thay đổi thế nào?
4. Vì sao không được coi kết quả đó là giới hạn tổng TCP socket tới backend?

### Bài 3. Phân biệt ba timeout

Một cấu hình có:

~~~nginx
upstream app_pool {
    server 10.20.1.11:8080;
    keepalive 32;
    keepalive_timeout 20s;
    keepalive_time 1h;
    keepalive_requests 1000;
}
~~~

Giải thích:

- Khi nào connection bị đóng do **keepalive_timeout**?
- Khi nào connection bị xoay vòng do **keepalive_time**?
- Khi nào connection đóng sau **keepalive_requests**?
- Vì sao không chỉ tăng tất cả lên giá trị rất lớn?

### Bài 4. max_conns và keepalive

Upstream dùng **max_conns=20**, có zone và bốn worker, mỗi worker **keepalive 32**. Vì sao backend vẫn có thể nhìn thấy tổng số TCP socket lớn hơn 20? Phân biệt active connections với idle keepalive connections.

### Bài 5. Backend đóng connection sớm

Nginx giữ idle connection 60 giây, backend chỉ giữ 15 giây. Sau khi chờ 20 giây, Nginx thử dùng lại connection cũ. Hãy giải thích các khả năng xảy ra và đề xuất điều chỉnh timeout, log và kiểm thử. Vì sao đặt Nginx ngắn hơn backend có thể giảm rủi ro nhưng không đảm bảo tuyệt đối?

### Bài 6. HTTP keepalive và TCP keepalive

Một đồng nghiệp bật **proxy_socket_keepalive on;** nhưng vẫn thấy mỗi request tạo TCP connection mới. Giải thích vì sao TCP SO_KEEPALIVE không thay thế upstream keepalive. Viết cấu hình cần thiết cho HTTP/1.1 connection reuse.

### Bài 7. TLS upstream

Nginx proxy tới backend HTTPS. Hãy giải thích lợi ích của việc tái sử dụng cùng TLS connection, khác với TLS session resumption. Viết cấu hình **proxy_ssl_server_name**, **proxy_ssl_name**, **proxy_ssl_verify** và CA trust phù hợp khi backend dùng chứng thư cho hostname nội bộ.

### Bài 8. WebSocket

Một location WebSocket được cấu hình:

~~~nginx
proxy_http_version 1.1;
proxy_set_header Connection "";
proxy_pass http://ws_pool;
~~~

Vì sao cấu hình này có thể làm handshake Upgrade thất bại? Hãy viết cấu hình **map**, **Upgrade** và **Connection** thích hợp cho WebSocket, rồi giải thích vì sao connection đang mở không nằm trong idle keepalive cache.

### Câu hỏi tự kiểm tra

1. **keepalive 32** đặt ở đâu và đếm loại connection nào?
2. Vì sao phải dùng **proxy_http_version 1.1** và **proxy_set_header Connection ""** cho mẫu HTTP/1.1 phổ biến?
3. Connection là end-to-end header hay hop-by-hop header?
4. **keepalive 32** có giới hạn tổng active connection tới backend không?
5. Cache idle được chia sẻ giữa các worker hay mỗi worker có cache riêng?
6. **keepalive_requests**, **keepalive_time** và **keepalive_timeout** khác nhau thế nào?
7. **proxy_read_timeout** có phải idle timeout của upstream keepalive cache không?
8. **proxy_socket_keepalive on** có tái sử dụng HTTP connection không?
9. Vì sao curl báo “Connection #0 left intact” chưa chứng minh upstream reuse?
10. Backend có thể làm Nginx không reuse connection bằng cách nào?
11. Vì sao tổng TCP socket có thể vượt **max_conns**?
12. WebSocket và SSE đang mở có được tính là connection idle trong cache không?
13. Upstream HTTPS keepalive khác TLS session resumption ở điểm nào?
14. Khi có nhiều upstream server, **keepalive 32** có phải 32 idle connections cho từng server không?
15. Vì sao nên đặt Nginx idle timeout phù hợp với timeout backend và load balancer?

## 18. Kiến thức cần ghi nhớ

- **Upstream keepalive** là cache các HTTP connection đã hoàn thành request và đang idle để tái sử dụng giữa Nginx và backend.
- Với HTTP/1.1, mẫu cấu hình phổ biến cần **keepalive trong upstream**, **proxy_http_version 1.1** và **proxy_set_header Connection ""**. Chỉ có keepalive directive mà vẫn gửi **Connection: close** thì không đạt mục tiêu.
- **keepalive 32 là số idle connections tối đa trong cache của mỗi worker**, không phải giới hạn tổng active connection hay tổng TCP socket toàn instance.
- **keepalive_requests** giới hạn số request trên một connection; **keepalive_time** giới hạn thời gian connection được dùng để xử lý request; **keepalive_timeout** giới hạn thời gian connection idle được giữ trong cache.
- **max_conns** và **keepalive** đếm những trạng thái khác nhau. Idle connections, nhiều worker và nhiều Nginx instance có thể khiến tổng socket vượt giá trị max_conns.
- HTTP keepalive khác **TCP SO_KEEPALIVE**, client keepalive và TLS session resumption. Mỗi cơ chế có tầng và mục tiêu riêng.
- Backend phải hỗ trợ persistent HTTP/1.1, response framing đúng và không chủ động đóng connection sau mỗi response. Timeout hai phía cần được phối hợp.
- WebSocket, SSE và gRPC có vòng đời stream/kết nối riêng; không áp dụng mù quáng cấu hình HTTP keepalive thông thường.
- Xác minh reuse bằng **backend connection ID/remote port**, socket metrics, log upstream và tải thử; không chỉ dựa vào curl -v.

### Tài liệu chính thức để đối chiếu

- Nginx HTTP upstream module — keepalive, keepalive_requests, keepalive_time, keepalive_timeout, max_conns: https://nginx.org/en/docs/http/ngx_http_upstream_module.html
- Nginx HTTP proxy module — proxy_http_version, proxy_set_header, proxy_socket_keepalive: https://nginx.org/en/docs/http/ngx_http_proxy_module.html
- Nginx — HTTP proxying và connection handling: https://nginx.org/en/docs/http/ngx_http_proxy_module.html

Khi triển khai thực tế, đối chiếu phiên bản Nginx đang chạy, khả năng HTTP của backend và idle timeout của các load balancer/firewall ở giữa. Không sao chép nguyên số worker, kích thước cache hay timeout từ ví dụ vào production khi chưa đo tài nguyên và lưu lượng.
