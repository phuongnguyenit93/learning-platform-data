# Phân tách lỗi client, lỗi Nginx và lỗi upstream

## 1. Vì sao phải xác định đúng nguồn lỗi?

Trong module **NETWORK_PROXY_NGINX**, Nginx được thực hành làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải, TLS/HTTPS, cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend. Khi một request thất bại, người vận hành thường nhìn thấy status code như 400, 403, 429, 499, 502, 503 hoặc 504. Tuy nhiên, status code chỉ mô tả kết quả HTTP hoặc trạng thái được ghi nhận; nó chưa đủ để kết luận thành phần nào gây ra lỗi.

Một response 500 có thể do ứng dụng upstream trả về, do Nginx phát sinh trong quá trình xử lý hoặc do một lớp trung gian khác. Một response 503 có thể do backend chủ động báo quá tải, do Nginx không còn upstream khả dụng hoặc do giới hạn request được cấu hình tại Nginx. Một dòng 499 có nghĩa Nginx ghi nhận peer phía client đóng kết nối trước khi response hoàn tất; peer này có thể là browser, CDN hoặc load balancer kết nối trực tiếp tới Nginx.

Muốn chẩn đoán chính xác, cần ghép nhiều tín hiệu:

- Access log: request nào được xử lý, status cuối cùng, thời gian và upstream liên quan.
- Error log: Nginx gặp lỗi gì trong lúc đọc request, kết nối upstream, đọc response hoặc ghi file.
- Upstream variables: địa chỉ backend, status từng lần thử, thời gian kết nối, thời gian nhận header và response.
- Request ID: mã tương quan để tìm cùng một request trong Nginx, gateway và ứng dụng.
- Metrics: tỷ lệ lỗi, connection, latency, CPU, memory, queue và sức khỏe backend.
- Kiểm tra trực tiếp: xác minh kết nối từ máy Nginx tới upstream và từ client tới Nginx.

Bài học xây dựng quy trình phân biệt ba nhóm chính: lỗi do client hoặc đường truyền phía client, lỗi do Nginx/gateway, và lỗi do upstream/application. Một request có thể liên quan tới nhiều nhóm cùng lúc; mục tiêu là xác định bằng chứng ở từng chặng trước khi thay đổi cấu hình.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt status code với nguồn phát sinh lỗi.
2. Nhận diện lỗi request/client như 400, 408, 413, 414, 429 và 499.
3. Nhận diện lỗi Nginx ở tầng cấu hình, TLS, quyền file, tài nguyên và xử lý request.
4. Phân biệt lỗi upstream như connection refused, reset, invalid header và timeout.
5. Dùng $status cùng $upstream_status để xác định response có đến từ upstream hay không.
6. Đọc $request_time, $upstream_connect_time, $upstream_header_time và $upstream_response_time.
7. Hiểu log nhiều lần thử upstream và cơ chế retry.
8. Cấu hình access log và error log phục vụ điều tra.
9. Tạo và truyền request ID qua reverse proxy.
10. Điều tra lỗi TLS handshake không xuất hiện trong access log.
11. Xác minh IP client khi Nginx đứng sau CDN/load balancer.
12. Thực hiện quy trình chẩn đoán có thứ tự và tránh kết luận từ một status code đơn lẻ.

## 2. Luồng request và các điểm có thể phát sinh lỗi

~~~text
Browser / API client
        |
        | DNS, TCP, TLS, HTTP request
        v
CDN / Load balancer (nếu có)
        |
        v
Nginx
  |-- nhận kết nối
  |-- TLS handshake
  |-- đọc và phân tích request
  |-- chọn server/location
  |-- access control / rate limit
  |-- cache lookup
  |-- kết nối upstream
  |-- gửi request và đọc response
  |-- gửi response về client
        |
        v
Application / Upstream
  |-- authentication / authorization
  |-- business logic
  |-- database / service dependency
        |
        v
Database / Internal services
~~~

Có thể chia các điểm lỗi thành ba nhóm:

| Nhóm | Ví dụ | Bằng chứng cần tìm |
| --- | --- | --- |
| Client hoặc đường truyền phía client | Request sai định dạng, upload quá lớn, client timeout/đóng kết nối, DNS/TCP lỗi | Client error, status 4xx/499, thời gian nhận request, CDN/LB log, browser/API log. |
| Nginx/gateway | Sai cấu hình, không chọn được server/location, TLS handshake, access rule, rate limit, hết file descriptor, không kết nối được upstream | Nginx error log, access log, nginx -t, metrics worker/OS, upstream variables. |
| Upstream/application | Backend trả 4xx/5xx, process chết, quá tải, response sai định dạng, database timeout | $upstream_status, upstream timings, application log, health/metrics backend, database log. |

Ranh giới không phải lúc nào cũng tuyệt đối. Ví dụ, Nginx có thể trả 504 vì upstream không phản hồi đúng thời hạn; nguyên nhân sâu hơn có thể là ứng dụng chờ database quá lâu. Nginx là nơi phát response 504, nhưng dependency chậm mới là nguyên nhân gốc.

## 3. Status code không tự nói lên nguồn phát sinh

HTTP status cho biết kết quả request theo góc nhìn thành phần tạo response. Khi Nginx làm reverse proxy, status cuối cùng trong access log có thể do Nginx tạo hoặc được chuyển tiếp từ upstream.

| Status | Ý nghĩa thường gặp | Nguồn có thể phát sinh |
| ---: | --- | --- |
| 400 | Bad Request | Nginx phát hiện request không hợp lệ hoặc upstream trả 400. |
| 401 | Unauthorized | Thường là authentication của ứng dụng/gateway; có thể do auth module. |
| 403 | Forbidden | Nginx access rule, WAF hoặc authorization của ứng dụng. |
| 404 | Not Found | Static file/location của Nginx hoặc route của ứng dụng. |
| 408 | Request Timeout | Nginx chờ client gửi request/header/body quá lâu. |
| 413 | Content Too Large | Request body vượt client_max_body_size hoặc giới hạn ở lớp khác. |
| 414 | URI Too Long | Request URI vượt giới hạn xử lý. |
| 429 | Too Many Requests | Nginx limit_req, WAF, CDN hoặc quota ứng dụng. |
| 499 | Client Closed Request | Nginx-specific log status khi peer phía client đóng kết nối trước khi response hoàn tất. |
| 500 | Internal Server Error | Ứng dụng trả 500 hoặc Nginx/module phát sinh lỗi nội bộ. |
| 502 | Bad Gateway | Nginx không nhận được response upstream hợp lệ hoặc một gateway trung gian báo lỗi. |
| 503 | Service Unavailable | Upstream trả 503 hoặc Nginx/lớp bảo vệ chủ động từ chối phục vụ, ví dụ limit module hoặc response được cấu hình. |
| 504 | Gateway Timeout | Nginx/gateway chờ upstream quá thời hạn. |

Các status trên là điểm bắt đầu để điều tra. Hãy kiểm tra $upstream_status, error log và log ứng dụng trước khi gán trách nhiệm.

## 4. Lỗi phía client và request

Lỗi phía client thường xuất hiện trước khi Nginx gọi upstream, hoặc do client không hoàn tất giao tiếp với Nginx.

### 4.1. Request không hợp lệ: 400

Một request có thể bị từ chối khi request line hoặc header không đúng cú pháp, header có cấu trúc không hợp lệ, client dùng protocol không được listener hỗ trợ, hoặc một proxy phía trước làm sai request khi chuyển tiếp.

Nginx có thể ghi thông tin trong error log như request line không hợp lệ hoặc header không hợp lệ. Nếu upstream chưa được gọi, $upstream_status thường không có giá trị hữu ích cho lần request đó.

Không phải mọi 400 đều do browser. Một API client, CDN hoặc load balancer có thể tạo request sai khi chuyển tiếp.

### 4.2. Client gửi request quá chậm: 408

client_header_timeout và client_body_timeout kiểm soát thời gian chờ dữ liệu từ client.

~~~nginx
server {
    client_header_timeout 10s;
    client_body_timeout 15s;
}
~~~

- client_header_timeout: thời gian chờ để client gửi toàn bộ request header.
- client_body_timeout: khoảng thời gian tối đa giữa hai lần đọc liên tiếp của request body.

Các timeout này không phải tổng thời gian tối đa cho toàn bộ request. Một client gửi dữ liệu đều đặn trong từng khoảng nhỏ hơn timeout có thể giữ kết nối lâu hơn.

Nếu nhiều request 408 xuất hiện, kiểm tra client, mạng, CDN/LB timeout, tốc độ upload và giá trị timeout trước khi tăng giới hạn một cách đại trà.

### 4.3. Request body quá lớn: 413

Directive client_max_body_size giới hạn kích thước request body:

~~~nginx
location /api/ {
    client_max_body_size 2m;
    proxy_pass http://application;
}

location /upload/ {
    client_max_body_size 50m;
    proxy_pass http://upload_backend;
}
~~~

Nếu body vượt ngưỡng, Nginx trả 413 và không cần chuyển request tới upstream. Một số CDN hoặc load balancer cũng có body-size limit riêng; xác định lớp nào trả 413 bằng response header, log và thử gửi trực tiếp tới từng chặng trong môi trường kiểm soát.

Không tăng giới hạn cho toàn bộ server chỉ vì một endpoint upload cần file lớn.

### 4.4. URI quá dài: 414

Request URI quá dài có thể vượt giới hạn buffer xử lý request line. Kiểm tra client có đưa quá nhiều dữ liệu vào query string hay không. Nếu payload lớn, dùng request body theo API contract phù hợp thay vì nhét mọi dữ liệu vào URL.

### 4.5. Rate limit: 429

Nginx limit_req có thể trả 429 khi được cấu hình:

~~~nginx
limit_req_zone $binary_remote_addr zone=api_rate:10m rate=10r/s;

server {
    location /api/ {
        limit_req zone=api_rate burst=20;
        limit_req_status 429;
        proxy_pass http://application;
    }
}
~~~

Một status 429 không tự chứng minh client là bot. Có thể ngưỡng quá thấp, nhiều người dùng chia sẻ NAT, Real IP chưa cấu hình đúng hoặc CDN edge đang bị dùng làm key. Kiểm tra key, $limit_req_status, IP client/peer và traffic hợp lệ.

### 4.6. Client đóng kết nối: 499

499 là status nội bộ thường thấy trong Nginx access log, không phải status chuẩn trong danh sách HTTP response. Nó cho biết Nginx phát hiện client đóng kết nối trước khi response hoàn tất.

Các nguyên nhân thường gặp:

- Người dùng hủy request hoặc đóng tab.
- Client timeout ngắn hơn thời gian backend xử lý.
- CDN/load balancer đóng kết nối tới Nginx khi hết timeout.
- Mạng di động hoặc Wi-Fi bị ngắt.
- Một request upload/download dài bị hủy.
- Upstream xử lý chậm khiến client không chờ tiếp.

499 không nhất thiết là lỗi của người dùng cuối. Nếu Nginx đứng sau CDN, client trong ngữ cảnh kết nối có thể là CDN. Đối chiếu timeout ở mọi hop và request ID trước khi tăng proxy_read_timeout.

## 5. Lỗi do Nginx/gateway

Nginx có thể phát sinh lỗi ngay cả khi request từ client hợp lệ và ứng dụng upstream khỏe.

### 5.1. Lỗi cấu hình

Một cấu hình sai có thể khiến Nginx không khởi động hoặc không reload thành công. Luôn kiểm tra:

~~~bash
sudo nginx -t
sudo nginx -T
~~~

- nginx -t: kiểm tra cú pháp và khả năng mở các file được tham chiếu.
- nginx -T: kiểm tra cấu hình hiệu lực đã được nạp, bao gồm các file include.

Nếu nginx -t thất bại, lỗi thường được hiển thị ở terminal và/hoặc error log. Không reload cấu hình mới cho tới khi kiểm tra hợp lệ.

### 5.2. Quyền file và filesystem

Nginx có thể không đọc được certificate, private key, file static hoặc file cache/log vì user worker không có quyền đọc, thư mục cha không có quyền traverse, SELinux/AppArmor chặn truy cập, filesystem đầy/read-only, file descriptor bị cạn hoặc log/cache path không tồn tại.

Error log thường cung cấp syscall và đường dẫn gây lỗi. Kiểm tra quyền thực tế dưới user chạy worker, không chỉ kiểm tra owner của file.

### 5.3. Access control hoặc WAF tại Nginx

Nginx có thể chủ động trả 403, 404 hoặc 429 trước khi gọi upstream do:

- allow / deny.
- auth_basic hoặc auth request module.
- limit_req / limit_conn.
- WAF rule.
- Location hoặc method policy.
- return hoặc error_page trong cấu hình.

Nếu $upstream_status không có lần gọi upstream và access log cho thấy request bị từ chối, kiểm tra cấu hình Nginx và WAF. Tuy nhiên, một ứng dụng cũng có thể trả 403/429; cần kiểm tra upstream status để phân biệt.

### 5.4. Nginx tạo response 5xx

Nginx có thể trả 500/503/504 do lỗi xử lý nội bộ, không có upstream khả dụng hoặc upstream không phản hồi. Mã 5xx cuối cùng chưa đủ để biết nguyên nhân.

Ví dụ, 503 có thể đến từ upstream application, directive return hoặc limit module (mặc định limit_req/limit_conn thường dùng 503 nếu không đổi status). Khi Nginx không tìm được upstream server khả dụng và ghi thông báo **no live upstreams**, response thường là **502 Bad Gateway**, không phải 503. Error log và upstream variables giúp xác định nhánh nào xảy ra.

### 5.5. 444 và các response đặc biệt

Nginx hỗ trợ mã không chuẩn **444**, đóng kết nối mà không gửi response HTTP. Nó thường được dùng để từ chối request không mong muốn ở server block. Client có thể thấy kết nối bị đóng hoặc lỗi giao thức thay vì một status response bình thường.

Không dùng 444 như status thay thế cho mọi lỗi. Nếu client hợp lệ cần hiểu lý do bị từ chối, 400/403/429 thường dễ quan sát và vận hành hơn.

## 6. Lỗi upstream: kết nối, response và ứng dụng

Upstream là backend mà Nginx chuyển request tới, thường là một ứng dụng HTTP, service nội bộ hoặc nhóm server.

### 6.1. Connection refused

Error log có thể chứa thông báo tương tự:

~~~text
connect() failed (111: Connection refused) while connecting to upstream
~~~

Nguyên nhân có thể:

- Backend process không chạy.
- Backend không lắng nghe đúng port/interface.
- Sai địa chỉ hoặc port trong upstream.
- Firewall chủ động reject kết nối.
- Container/service chưa sẵn sàng.
- Nginx đang dùng địa chỉ DNS cũ sau khi backend thay đổi.

Kiểm tra từ chính host/container chạy Nginx:

~~~bash
ss -lntp
curl -v http://127.0.0.1:9000/health
nc -vz 10.20.1.11 8080
~~~

Thay địa chỉ và port bằng upstream thật. Lệnh ss kiểm tra listener tại máy hiện tại; curl/nc kiểm tra đường kết nối từ môi trường Nginx.

### 6.2. Connection reset hoặc premature close

Các thông báo như connection reset by peer hoặc upstream prematurely closed connection cho biết kết nối bị đóng trước khi Nginx nhận response hoàn chỉnh.

Có thể do backend process crash/restart, backend timeout nội bộ, backend đóng socket khi quá tải, protocol mismatch, response streaming bị ngắt hoặc network path/firewall reset connection.

Đối chiếu log ứng dụng cùng timestamp/request ID và kiểm tra restart/OOM, connection pool, keepalive và network metrics.

### 6.3. Invalid response header

Nginx cần nhận response HTTP hợp lệ từ upstream. Nếu backend trả header sai định dạng, header quá lớn hoặc đóng kết nối trước header hoàn chỉnh, Nginx có thể trả 502.

Các hướng kiểm tra:

- Backend thực sự nói HTTP trên port được cấu hình hay đang dùng HTTPS/gRPC/fastcgi?
- proxy_pass có đúng scheme và port không?
- Backend có gửi header không hợp lệ hoặc quá lớn?
- TLS SNI/certificate có được cấu hình đúng khi proxy tới HTTPS upstream?
- Có proxy khác ở giữa sửa response không?

Không tăng proxy_buffer_size ngay khi thấy 502. Trước tiên đọc error log để biết lỗi là header too large, invalid header, connection reset hay timeout.

### 6.4. Upstream timeout: 504

Các directive timeout quan trọng:

~~~nginx
location /api/ {
    proxy_connect_timeout 3s;
    proxy_send_timeout 30s;
    proxy_read_timeout 30s;

    proxy_pass http://application;
}
~~~

- proxy_connect_timeout: thời gian thiết lập kết nối tới upstream.
- proxy_send_timeout: khoảng chờ giữa các lần ghi request tới upstream.
- proxy_read_timeout: khoảng chờ giữa các lần đọc response từ upstream.

Các timeout này không phải tổng thời gian tối đa cho toàn bộ request. Với SSE, WebSocket, streaming hoặc long polling, cần cân nhắc heartbeat và nhịp dữ liệu.

504 thường là dấu hiệu upstream không phản hồi trong thời hạn, nhưng nguyên nhân sâu có thể nằm ở database, dependency khác hoặc hàng đợi ứng dụng.

### 6.5. Upstream trả 500/503

Nếu ứng dụng trả status 500 hoặc 503, Nginx thường chuyển status đó về client nếu không có proxy_intercept_errors hoặc cơ chế xử lý khác.

Ví dụ:

- $status=500, $upstream_status=500: upstream đã trả 500.
- $status=503, $upstream_status=503: upstream đã trả 503.
- $status=502, $upstream_status=502: upstream/gateway phía sau có thể đã trả 502.
- $status=502, $upstream_status không có giá trị: Nginx có thể đã tạo 502 do không nhận được response hợp lệ; cần xác nhận bằng error log.

Nếu có retry qua nhiều backend, $upstream_status có thể chứa nhiều giá trị. Đọc toàn bộ chuỗi thay vì chỉ lấy status cuối.

## 7. Dùng upstream variables để tìm nguyên nhân

Nginx cung cấp các biến hữu ích trong access log:

| Biến | Ý nghĩa |
| --- | --- |
| $status | Status cuối cùng mà Nginx ghi cho client. |
| $upstream_status | Status nhận từ upstream cho từng lần thử, nếu có. |
| $upstream_addr | Địa chỉ upstream được kết nối tới. |
| $upstream_connect_time | Thời gian thiết lập kết nối upstream. |
| $upstream_header_time | Thời gian nhận response header từ upstream. |
| $upstream_response_time | Thời gian nhận response từ upstream. |
| $request_time | Thời gian xử lý request tại Nginx, từ khi đọc byte đầu tiên từ client tới khi ghi access log sau khi gửi response. |
| $upstream_bytes_sent | Số byte Nginx gửi tới upstream. |
| $upstream_bytes_received | Số byte Nginx nhận từ upstream. |

### 7.1. So sánh request_time và upstream_response_time

Ví dụ:

~~~text
request_time=2.450
upstream_response_time=2.100
~~~

Điều này cho thấy thời gian tổng thể request tại Nginx dài hơn thời gian nhận response upstream. Phần chênh có thể liên quan tới thời gian nhận request từ client, gửi response tới client, buffering hoặc các giai đoạn khác.

Không xem phép trừ hai giá trị là phép đo chính xác thời gian mạng client hoặc thời gian xử lý ứng dụng. Chúng có điểm bắt đầu/kết thúc khác nhau và request có thể được stream hoặc retry.

### 7.2. Đọc nhiều lần thử upstream

Nếu Nginx thử nhiều upstream server, các biến upstream có thể chứa nhiều giá trị phân tách bằng dấu phẩy. Khi request được chuyển qua nhóm upstream khác do internal redirect, các nhóm có thể được phân tách bằng dấu hai chấm.

Ví dụ minh họa:

~~~text
upstream_addr=10.20.1.11:8080, 10.20.1.12:8080
upstream_status=502, 200
upstream_response_time=0.010, 0.145
~~~

Có thể hiểu lần thử đầu tại server thứ nhất thất bại nhanh, sau đó server thứ hai trả 200. Hãy đọc các biến cùng nhau và đối chiếu proxy_next_upstream để biết retry có được bật và điều kiện nào kích hoạt retry.

### 7.3. $upstream_status không có giá trị có nghĩa gì?

Giá trị dấu gạch ngang hoặc không có upstream attempt thường cho thấy request không được chuyển tới upstream, hoặc không có thông tin upstream tương ứng để ghi. Ví dụ:

- Request bị từ chối bởi access rule.
- Static file được Nginx phục vụ trực tiếp.
- Response đến từ cache.
- Request bị rate limit trước proxy.
- Nginx xử lý lỗi trước khi kết nối upstream.

Đây là dấu hiệu để khoanh vùng, không phải bằng chứng tuyệt đối rằng Nginx là nguyên nhân. Cần xem status, location, error log và cache status.

## 8. Access log phục vụ phân tích nguồn lỗi

Một format log có thể ghi request ID, status, thời gian và upstream:

~~~nginx
http {
    log_format observability escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"connection":"$connection",'
          '"connection_requests":"$connection_requests",'
          '"client_ip":"$remote_addr",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":$status,'
          '"request_time":"$request_time",'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_connect_time":"$upstream_connect_time",'
          '"upstream_header_time":"$upstream_header_time",'
          '"upstream_response_time":"$upstream_response_time"'
        '}';

    access_log /var/log/nginx/observability.json observability;
    error_log /var/log/nginx/error.log warn;
}
~~~

Biến $realip_remote_addr cần HTTP Real IP module. Kiểm tra nginx -V để xác nhận binary được build với --with-http_realip_module trước khi dùng trường này; nếu module không có, bỏ trường proxy_peer hoặc dùng log/metrics từ lớp load balancer.

Dùng $uri thay vì $request_uri để không ghi query string theo mặc định. Nếu path có dữ liệu cá nhân, cần route label đã chuẩn hóa từ gateway/ứng dụng.

### 8.1. Giữ error log ở mức phù hợp

~~~nginx
error_log /var/log/nginx/error.log warn;
~~~

Mức warn thường giữ các cảnh báo và lỗi nghiêm trọng hơn. Khi cần điều tra một vấn đề cụ thể, có thể tăng mức log có kiểm soát ở context phù hợp rồi khôi phục sau khi hoàn tất.

debug chỉ hoạt động nếu Nginx được build với --with-debug. Debug log có thể rất lớn và chứa thông tin request nhạy cảm; chỉ bật trong thời gian ngắn, giới hạn nguồn/connection khi có thể và bảo vệ file log.

Error log chuẩn không có cơ chế log_format để chèn tùy ý biến $request_id. Vì vậy, không giả định có thể tìm request ID trực tiếp trong mọi dòng error log. Có thể ghi thêm $connection và $connection_requests trong access log để đối chiếu mã kết nối dạng *N xuất hiện trong error log, cùng timestamp, client IP và request line. Request ID vẫn là khóa tương quan chính giữa Nginx access log và application log.

### 8.2. Error log không thay thế access log

Error log thường không ghi mọi HTTP 4xx/5xx hợp lệ. Ví dụ, một ứng dụng trả 404 hoặc 401 có thể không tạo error log ở Nginx. Access log mới cho biết request đã kết thúc với status nào.

Ngược lại, lỗi TLS handshake xảy ra trước khi có HTTP request hoàn chỉnh có thể chỉ xuất hiện trong error log, không có dòng access log tương ứng.

## 9. Request ID để nối log giữa Nginx và ứng dụng

Khi một request đi qua CDN, Nginx, gateway và nhiều service, timestamp/IP không phải lúc nào cũng đủ để nối đúng các dòng log. Một request ID giúp truy vết xuyên suốt.

Nginx có biến $request_id tạo mã định danh cho request (được hỗ trợ từ Nginx 1.11.0). Có thể ghi nó vào access log, gửi tới upstream và trả về client:

~~~nginx
location / {
    proxy_set_header X-Request-ID $request_id;

    proxy_hide_header X-Request-ID;
    add_header X-Request-ID $request_id always;

    proxy_pass http://application;
}
~~~

Ứng dụng cần đọc X-Request-ID và ghi lại trong log của nó. Khi điều tra, tìm cùng ID trong access log Nginx, application log, log của service phụ thuộc nếu ID được truyền tiếp và trace collector nếu request ID được ánh xạ sang trace context.

### 9.1. Tại sao ghi đè request ID do client gửi?

Nếu cần ID đáng tin cậy do Nginx tạo, hãy ghi đè header X-Request-ID từ client bằng $request_id. Nếu muốn giữ trace ID do một gateway tin cậy tạo, xác định rõ trust boundary và validate format trước khi truyền tiếp.

Không dùng raw request ID do client tùy ý làm bằng chứng danh tính hoặc quyền truy cập. Request ID chỉ để tương quan, không phải credential.

### 9.2. Request ID và distributed tracing

Request ID không tự thay thế W3C Trace Context. Nếu hệ thống dùng distributed tracing, hãy cấu hình truyền traceparent/tracestate theo chuẩn và bảo đảm gateway/ứng dụng xử lý đúng. Request ID của Nginx có thể bổ sung cho trace ID để hỗ trợ tra cứu log.

## 10. Lỗi TLS handshake có thể không có access log

Access log của HTTP chỉ được ghi khi Nginx xử lý request theo luồng HTTP. Nếu TLS handshake thất bại trước khi HTTP request được giải mã, có thể không có access log cho kết nối đó.

Các nguyên nhân thường gặp:

- Client không hỗ trợ TLS version/cipher được server chấp nhận.
- Client gửi SNI không khớp virtual host/certificate.
- Certificate chain hoặc private key cấu hình sai.
- Client certificate bắt buộc nhưng client không cung cấp hoặc certificate không hợp lệ.
- Client gửi plaintext HTTP tới cổng HTTPS.
- Proxy/LB phía trước dùng sai protocol tới Nginx.

### 10.1. Kiểm tra TLS bằng OpenSSL

~~~bash
openssl s_client -connect app.example.com:443 -servername app.example.com -showcerts
~~~

Tham số -servername gửi SNI để kiểm tra certificate của đúng virtual host. So sánh kết quả từ client ngoài và từ mạng nội bộ khi cần khoanh vùng CDN/LB.

### 10.2. Kiểm tra certificate và cấu hình

~~~bash
sudo nginx -t
sudo nginx -T
~~~

Đối chiếu ssl_certificate, ssl_certificate_key, chain, SNI và listener. Lỗi handshake thường cần error log và TLS test; không chỉ nhìn access log.

## 11. Phân biệt client IP, proxy peer và upstream

Khi Nginx đứng sau CDN/load balancer, cần phân biệt ba địa chỉ:

- Client IP: địa chỉ người truy cập được khôi phục từ trusted proxy.
- Proxy peer: địa chỉ CDN/load balancer mở kết nối tới Nginx.
- Upstream address: địa chỉ backend mà Nginx kết nối tới.

Ví dụ cấu hình Real IP:

~~~nginx
http {
    set_real_ip_from 10.20.0.10;
    set_real_ip_from 10.20.0.11;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    log_format route
        'client=$remote_addr '
        'peer=$realip_remote_addr '
        'upstream=$upstream_addr '
        'status=$status '
        'upstream_status=$upstream_status';

    access_log /var/log/nginx/route.log route;
}
~~~

Chỉ khai báo proxy thực sự tin cậy. Nếu trust sai, client có thể giả mạo forwarded IP và làm sai log, rate limit hoặc điều tra.

## 12. Bảng đối chiếu nhanh theo dấu hiệu

| Dấu hiệu | Khả năng cần kiểm tra trước | Bằng chứng tiếp theo |
| --- | --- | --- |
| 400 và upstream_status là - | Request parsing/HTTP protocol ở Nginx hoặc lớp trước | Error log, raw request, proxy/LB log. |
| 401/403 và upstream_status có giá trị | Authentication/authorization từ upstream | Application auth log, user/role, policy. |
| 403 và upstream_status là - | Nginx allow/deny, auth module, WAF hoặc local policy | nginx -T, WAF audit, error log. |
| 404 và upstream_status là - | Static root/alias/location hoặc local error_page | Location matching, file path, access log. |
| 404 và upstream_status là 404 | Ứng dụng không có route/resource | Application route log, deployment/version. |
| 408 | Client gửi header/body chậm hoặc network path chậm | client timeouts, LB/CDN timeout, error log. |
| 413 | Body vượt giới hạn tại một lớp | Nginx client_max_body_size, CDN/LB body limit. |
| 429 | Rate limit ở một lớp | $limit_req_status, WAF/CDN quota, app quota. |
| 499 | Peer phía client đóng kết nối trước khi response hoàn tất | Client/CDN timeout, request_time, upstream timing. |
| 500 và upstream_status=500 | Backend trả 500 | Application exception log, dependency errors. |
| 500 và upstream_status là - | Nginx/module/local handler có thể tạo response | Error log, config, resource pressure. |
| 502 và upstream status không có response hợp lệ | Kết nối/response upstream lỗi | Error log, connect/reset/header details, backend health. |
| 503 và upstream_status=503 | Backend chủ động báo unavailable | App overload/maintenance log, queue, capacity. |
| 503 và upstream_status là - | Nginx hoặc lớp bảo vệ tạo response trước upstream | Kiểm tra limit_req/limit_conn, return/error_page, WAF và error log. |
| 504 và upstream attempt có thời gian dài | Upstream/dependency chậm hoặc timeout | upstream timings, app/database trace, timeout config. |
| Không có access log nhưng TLS error log có dòng | Lỗi trước khi HTTP request hoàn tất | TLS handshake, SNI, certificate, client protocol. |

Các trường hợp trên là heuristic. Internal redirect, cache, retry, error_page và nhiều lớp proxy có thể làm log phức tạp hơn. Đọc toàn bộ dữ liệu liên quan thay vì áp dụng bảng như quy tắc tuyệt đối.

## 13. Quy trình chẩn đoán theo thứ tự

Khi có phản ánh request lỗi, thực hiện theo trình tự:

1. Xác định phạm vi: một user, một IP, một endpoint, một region hay toàn hệ thống?
2. Ghi thời điểm và request ID: dùng timezone rõ ràng; lấy URL đã loại bỏ token/query nhạy cảm.
3. Kiểm tra đường đi: client kết nối trực tiếp, qua CDN, load balancer hay nhiều proxy?
4. Đọc access log: status, method, URI, client IP, request time, upstream address/status/time.
5. Đọc error log: tìm thông điệp cùng thời điểm/request ID và phân biệt lỗi connect, timeout, reset, invalid header, file permission.
6. Xác định upstream có được gọi không: xem $upstream_addr và $upstream_status; lưu ý cache/local response có thể không có upstream.
7. Đối chiếu ứng dụng: tìm request ID trong application log, exception, queue, database và dependency.
8. Kiểm tra cấu hình Nginx: chạy nginx -t, xem nginx -T, location matching, timeout, retry, header và TLS.
9. Kiểm tra network từ Nginx: DNS, route, firewall, port listener và kết nối trực tiếp tới backend.
10. Đối chiếu metrics: request rate, 4xx/5xx, latency, CPU, memory, file descriptor, connection pool và queue.
11. Kiểm thử có kiểm soát: tái hiện từ đúng mạng/hop, dùng curl/openssl và cùng request ID nếu có thể.
12. Sửa nguyên nhân nhỏ nhất: tránh tăng timeout, buffer hoặc retry hàng loạt khi chưa có bằng chứng.
13. Xác minh sau sửa: so sánh status, error log, upstream timings và application logs.
14. Ghi lại kết luận: nguồn lỗi, bằng chứng, thay đổi, rủi ro và cách rollback.

## 14. Cấu hình mẫu: log đủ dữ liệu để phân biệt nguồn lỗi

Ví dụ sau kết hợp access log JSON, error log và request ID. Địa chỉ upstream chỉ là minh họa.

~~~nginx
http {
    log_format observability escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"client_ip":"$remote_addr",'
          '"proxy_peer":"$realip_remote_addr",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":$status,'
          '"request_time":"$request_time",'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_connect_time":"$upstream_connect_time",'
          '"upstream_header_time":"$upstream_header_time",'
          '"upstream_response_time":"$upstream_response_time"'
        '}';

    upstream application {
        server 10.20.1.11:8080;
        server 10.20.1.12:8080;
    }

    server {
        listen 8080;
        server_name app.example.test;

        access_log /var/log/nginx/app-access.json observability;
        error_log /var/log/nginx/app-error.log warn;

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_hide_header X-Request-ID;
            add_header X-Request-ID $request_id always;

            proxy_connect_timeout 3s;
            proxy_send_timeout 30s;
            proxy_read_timeout 30s;

            proxy_pass http://application;
        }
    }
}
~~~

Lưu ý:

- Nếu có Real IP, khai báo trusted proxy và real_ip_header trước khi ghi client_ip.
- Nếu không đứng sau proxy, $realip_remote_addr có thể phản ánh peer tương ứng theo cấu hình.
- $uri tránh ghi query string, nhưng path vẫn có thể chứa dữ liệu cá nhân; chuẩn hóa route nếu cần.
- Không log Authorization, Cookie, token hoặc request body nhạy cảm.
- Request ID phải được ứng dụng ghi lại để có thể tìm chéo.
- Không dùng proxy_intercept_errors hoặc error_page mà không hiểu cách chúng thay đổi response và luồng upstream.

## 15. Kiểm tra retry và nhiều upstream attempt

Nginx có thể thử server khác trong upstream group khi một số điều kiện lỗi xảy ra và proxy_next_upstream cho phép.

~~~nginx
location /api/ {
    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;

    proxy_connect_timeout 2s;
    proxy_read_timeout 10s;

    proxy_pass http://application;
}
~~~

Cấu hình retry cần cân nhắc:

- Không phải mọi request đều an toàn để gửi lại. Mặc định Nginx không retry request non-idempotent sau khi request đã được gửi tới upstream; tham số non_idempotent của proxy_next_upstream mới cho phép hành vi đó. Client hoặc lớp proxy khác vẫn có thể tự retry, và thao tác POST có thể đã tạo side effect trước khi kết nối bị ngắt.
- Backend có thể nhận request nhưng response bị mất; retry có thể tạo thao tác trùng.
- proxy_next_upstream_tries giới hạn số lần thử server, không phải cam kết request sẽ thành công. Các lần thử thực tế còn phụ thuộc trạng thái peer, lỗi gặp phải và thời hạn retry.
- Thời gian retry có thể làm tăng latency tổng.
- Retry đồng loạt khi backend quá tải có thể làm tăng tải lên các server còn khỏe.

Với thao tác ghi, dùng idempotency key và thiết kế idempotent ở ứng dụng nếu cần retry an toàn. Đọc chuỗi $upstream_addr, $upstream_status và timings để biết Nginx đã thử những backend nào.

## 16. Lab A: phân biệt response do upstream trả về và lỗi kết nối upstream

Lab dùng một backend HTTP local và Nginx reverse proxy. Mục tiêu là quan sát access log và error log ở các tình huống khác nhau.

### 16.1. Sơ đồ

~~~text
curl
 |
 v
Nginx 127.0.0.1:8080
 |             |
 |             +--> Access log / Error log
 |
 +--> Upstream 127.0.0.1:9000
~~~

Chuẩn bị một HTTP backend thử nghiệm ở 127.0.0.1:9000 có các endpoint:

- /ok: trả 200.
- /fail: trả 500.
- /slow: trì hoãn response lâu hơn timeout Nginx.
- /health: trả 200.

### 16.2. Cấu hình Nginx

~~~nginx
http {
    log_format lab
        'time=$time_iso8601 '
        'request_id=$request_id '
        'uri=$uri '
        'status=$status '
        'request_time=$request_time '
        'upstream_addr=$upstream_addr '
        'upstream_status=$upstream_status '
        'upstream_connect_time=$upstream_connect_time '
        'upstream_header_time=$upstream_header_time '
        'upstream_response_time=$upstream_response_time';

    upstream lab_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 127.0.0.1:8080;
        server_name localhost;

        access_log /var/log/nginx/observability-lab.log lab;
        error_log /var/log/nginx/observability-lab-error.log info;

        location / {
            proxy_connect_timeout 1s;
            proxy_read_timeout 2s;
            proxy_pass http://lab_backend;
        }
    }
}
~~~

### 16.3. Kiểm tra cú pháp

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

Dùng đúng binary/config prefix của Nginx lab.

### 16.4. Thử response thành công và lỗi ứng dụng

~~~bash
curl -i http://127.0.0.1:8080/ok
curl -i http://127.0.0.1:8080/fail
~~~

Quan sát:

- /ok: $status và $upstream_status thường cùng là 200.
- /fail: nếu backend trả 500, hai giá trị thường cùng là 500.

Điều này chứng minh status 500 có thể đến từ ứng dụng upstream.

### 16.5. Thử backend không lắng nghe

Tạm dừng backend lab hoặc đổi upstream sang port không có listener, sau đó gọi:

~~~bash
curl -i http://127.0.0.1:8080/ok
~~~

Nginx có thể trả 502. Error log thường ghi connection refused hoặc lỗi kết nối. $upstream_status có thể không có HTTP status hợp lệ vì chưa nhận được response.

### 16.6. Thử timeout

Gọi endpoint /slow nếu backend trì hoãn lâu hơn proxy_read_timeout:

~~~bash
curl -i http://127.0.0.1:8080/slow
~~~

Nginx có thể trả 504. Kiểm tra error log và upstream timings. Tăng timeout không phải kết luận mặc định; trước tiên xác định vì sao backend phản hồi chậm.

### 16.7. Đọc log

~~~bash
sudo tail -n 50 /var/log/nginx/observability-lab.log
sudo tail -n 50 /var/log/nginx/observability-lab-error.log
~~~

Đối chiếu request ID, status, upstream address và timing của từng lần thử.

## 17. Lab B: quan sát client đóng kết nối và lỗi request

Lab này dùng môi trường local, không tạo tải lớn trên hệ thống production.

### 17.1. Request bình thường

~~~bash
curl -i http://127.0.0.1:8080/ok
~~~

Xác nhận status và request ID trong access log.

### 17.2. Request body vượt giới hạn

Tạo location lab:

~~~nginx
location /upload/ {
    client_max_body_size 64k;
    proxy_pass http://lab_backend;
}
~~~

Gửi body lớn hơn 64 KB và quan sát 413. Nếu request bị từ chối tại Nginx, upstream có thể chưa được gọi.

### 17.3. Client hủy request

Dùng một endpoint /slow phản hồi chậm. Bắt đầu curl với giới hạn thời gian ngắn:

~~~bash
curl --max-time 1 -i http://127.0.0.1:8080/slow
~~~

Client có thể đóng kết nối trước khi Nginx gửi xong response. Nếu Nginx ghi nhận điều này, access log có thể xuất hiện status 499. Hành vi phụ thuộc thời điểm hủy và tình trạng kết nối; không phải mọi lần curl timeout đều tạo đúng một dòng 499.

### 17.4. Diễn giải

- 413 cho thấy body vượt giới hạn tại một lớp; xác định Nginx hay proxy phía trước.
- 499 cho biết peer phía client đóng kết nối trước khi response hoàn tất.
- Nếu upstream vẫn xử lý request sau khi client đóng kết nối, cần kiểm tra cancellation behavior của ứng dụng.
- Một CDN/LB có thể là peer đã đóng kết nối, không nhất thiết là browser.

## 18. Lab C: tương quan request ID giữa Nginx và backend

### 18.1. Cấu hình Nginx

~~~nginx
server {
    listen 127.0.0.1:8083;
    server_name localhost;

    access_log /var/log/nginx/request-id-lab.log
        '$request_id $status $uri $upstream_status';

    location / {
        proxy_set_header X-Request-ID $request_id;
        proxy_hide_header X-Request-ID;
        add_header X-Request-ID $request_id always;

        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

### 18.2. Backend ghi request ID

Backend thử nghiệm đọc header X-Request-ID và ghi cùng ID vào log ứng dụng. Nếu backend không ghi header, Nginx vẫn có thể trả ID trong response header.

### 18.3. Gửi request

~~~bash
curl -i http://127.0.0.1:8083/ok
~~~

Lấy response header X-Request-ID rồi tìm cùng giá trị trong Nginx access log, application log và trace/log của service phụ thuộc nếu được truyền tiếp.

Mục tiêu là theo dõi một request qua nhiều thành phần mà không phải dựa hoàn toàn vào timestamp hoặc IP.

## 19. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| 500 nhưng không rõ nguồn | Ứng dụng hoặc Nginx/module tạo response | So sánh $status, $upstream_status và error log. |
| 500 với upstream_status=500 | Backend trả 500 | Tìm request ID trong application log và exception. |
| 502 connection refused | Backend không lắng nghe hoặc sai host/port | Kiểm tra ss, curl/nc từ môi trường Nginx, upstream config. |
| 502 connection reset | Backend/process/network đóng kết nối | Đối chiếu app restart, OOM, firewall và error log. |
| 502 invalid header | Upstream trả HTTP response header không hợp lệ hoặc quá lớn | Đọc error log, kiểm tra protocol và response header. |
| 502 no live upstreams | Nginx không chọn được upstream server khả dụng hoặc đã hết peer có thể thử | Kiểm tra upstream health, max_fails/fail_timeout, số lần retry và error log. |
| 503 với upstream_status=503 | Backend chủ động trả unavailable | Kiểm tra application maintenance/overload và dependency. |
| 504 upstream timed out | Backend/dependency phản hồi quá chậm | So sánh upstream timings, app trace, database và timeout. |
| 499 tăng đột biến | Client/CDN/LB timeout hoặc người dùng hủy request | Đối chiếu timeout từng hop, request_time và client logs. |
| 408 tăng | Client gửi header/body chậm hoặc mạng không ổn định | Kiểm tra client_header_timeout/body_timeout và network. |
| 413 dù upload hợp lệ | client_max_body_size thấp hơn yêu cầu nghiệp vụ | Tạo location upload riêng và giới hạn theo loại file. |
| 429 bất thường | Rate limit key sai, NAT hoặc threshold quá thấp | Kiểm tra limit_req_status, Real IP và shared network. |
| Không có access log cho TLS failure | Handshake thất bại trước HTTP request | Kiểm tra error log, SNI, certificate và TLS client. |
| upstream_status là - | Không có upstream attempt, cache/local response hoặc bị chặn trước proxy | Kiểm tra location, access rule, cache và error log. |
| request_time cao nhưng upstream_response_time thấp | Client upload/download chậm hoặc overhead ở Nginx/network | Kiểm tra body size, client timing, buffering và bandwidth. |
| upstream_connect_time cao | Network connect, DNS hoặc backend accept queue chậm | Kiểm tra DNS, route, SYN, listen backlog và backend. |
| upstream_header_time cao | Backend chậm trước khi gửi response header | Tìm application trace, database và dependency latency. |
| Nginx không khởi động/reload | Cấu hình sai, file/certificate không đọc được | Chạy nginx -t, nginx -T và xem error log. |
| Log không nối được với backend | Request ID không được truyền hoặc backend không ghi | Kiểm tra proxy_set_header và application logging. |
| Retry làm request lâu hơn | Nginx thử nhiều upstream hoặc timeout mỗi lần thử | Kiểm tra chuỗi upstream variables và proxy_next_upstream. |

### Quy trình chẩn đoán ngắn

1. Ghi status, timestamp, request ID và endpoint.
2. Đọc access log và lấy upstream variables.
3. Đọc error log cùng thời điểm.
4. Nếu upstream_status có giá trị, tìm request tương ứng trong application log.
5. Nếu upstream_status là dấu gạch ngang, kiểm tra cache, access rule, static response và lỗi trước proxy.
6. Với 502/504, kiểm tra kết nối và timings từ chính host Nginx.
7. Với 499/408, kiểm tra client/CDN/LB timeout và upload/download.
8. Với TLS failure, dùng error log và OpenSSL; đừng chờ access log.
9. Kiểm tra cấu hình đang chạy bằng nginx -T.
10. Xác minh sau khi sửa bằng cùng endpoint và request ID.

## 20. Checklist vận hành và bài tập

### Checklist quan sát

- Access log ghi request ID, status, URI đã an toàn và request time.
- Log có upstream address/status/connect/header/response timings.
- Error log có level phù hợp và retention/rotation.
- Không ghi raw cookie, Authorization, token hoặc request body nhạy cảm.
- Trusted proxy/Real IP được cấu hình đúng nếu có CDN/LB.
- Application ghi cùng request ID nhận từ Nginx.
- Metrics có 4xx/5xx, 499, latency, upstream health, CPU, memory và connection.
- Có runbook riêng cho 502, 503, 504, 499 và TLS handshake failure.
- Retry policy phù hợp với idempotency và không khuếch đại tải.
- Có cách kiểm tra backend trực tiếp từ môi trường Nginx.

### Bài tập 1. Phân biệt 500

Access log ghi $status=500 và $upstream_status=500. Nêu nguồn lỗi có khả năng cao nhất và các log cần kiểm tra.

### Bài tập 2. Phân biệt 502

Nginx trả 502 và error log ghi connection refused. Viết danh sách kiểm tra từ listener backend, host/port, container, firewall tới upstream config.

### Bài tập 3. Phân biệt 503

Một request có $status=503 nhưng $upstream_status là dấu gạch ngang. Nêu các khả năng tại Nginx và cách kiểm tra limit module/no live upstreams.

### Bài tập 4. Phân biệt 504

Một API trả 504 với $upstream_response_time gần bằng timeout. Hãy xây dựng quy trình theo dõi từ Nginx tới application, database và dependency.

### Bài tập 5. Điều tra 499

Nginx ghi nhiều 499 ở endpoint export. Xác định các timeout cần so sánh giữa browser, CDN, load balancer, Nginx và backend. Vì sao không nên mặc định tăng proxy_read_timeout?

### Bài tập 6. Request time và upstream time

Một request có request_time 8 giây nhưng upstream_response_time 1 giây. Nêu các giai đoạn khác có thể làm tổng thời gian dài và cách đo thêm.

### Bài tập 7. Nhiều lần retry

Log có hai upstream address và hai upstream status. Giải thích cách Nginx thử backend và cách kiểm tra proxy_next_upstream.

### Bài tập 8. TLS handshake

Một client không truy cập được HTTPS nhưng không có access log. Nêu lý do và cách kiểm tra bằng error log cùng openssl s_client.

### Bài tập 9. Request ID

Thiết kế cấu hình Nginx truyền X-Request-ID tới backend và ghi ID trong access log. Mô tả cách tìm cùng request ở ba service.

### Bài tập 10. Runbook

Viết runbook ngắn cho tình huống toàn hệ thống tăng 502/504 trong 5 phút. Nêu dữ liệu cần lấy, cách xác định phạm vi và tiêu chí rollback.

### Câu hỏi tự kiểm tra

1. Vì sao status code không đủ để kết luận nguồn lỗi?
2. 499 có phải HTTP status chuẩn không?
3. Client trong ngữ cảnh 499 có thể là CDN/LB không?
4. 408 khác 499 như thế nào?
5. 413 thường liên quan directive nào?
6. 429 có thể được tạo ở những lớp nào?
7. 502 connection refused thường gợi ý điều gì?
8. 502 invalid header khác timeout ra sao?
9. 503 no live upstreams khác upstream trả 503 như thế nào?
10. 504 thường liên quan timeout nào?
11. $status và $upstream_status khác nhau ra sao?
12. Giá trị upstream_status là dấu gạch ngang có thể có nghĩa gì?
13. $upstream_addr cho biết điều gì?
14. $upstream_connect_time đo giai đoạn nào?
15. $upstream_header_time đo giai đoạn nào?
16. $upstream_response_time đo giai đoạn nào?
17. $request_time bắt đầu và kết thúc ở đâu?
18. Vì sao không thể lấy request_time trừ upstream_response_time để có chính xác client network time?
19. Nhiều lần thử upstream được phân tách trong log như thế nào?
20. proxy_next_upstream có thể làm tăng latency ra sao?
21. Vì sao retry POST có thể gây side effect trùng?
22. Request ID giúp điều tra nhiều service như thế nào?
23. Vì sao cần ghi đè X-Request-ID từ client nếu Nginx tạo ID mới?
24. TLS handshake failure có nhất thiết có access log không?
25. Nên dùng công cụ nào để kiểm tra SNI/certificate?
26. Vì sao cần log cả client IP và proxy peer?
27. Error log level warn giữ những mức nào?
28. Khi nào cần debug build?
29. Vì sao debug log cần được bật có kiểm soát?
30. Nên kiểm tra những gì trước khi tăng timeout hoặc buffer?

## 21. Kiến thức cần ghi nhớ

- Status code mô tả kết quả response, không tự chứng minh thành phần gây lỗi.
- Access log cho biết request/status/timing; error log cho biết sự kiện lỗi trong quá trình Nginx xử lý.
- 4xx có thể do client, Nginx access rule, WAF hoặc ứng dụng; hãy kiểm tra upstream_status và log.
- 499 là trạng thái riêng trong Nginx log khi peer phía client đóng kết nối trước khi response hoàn tất; peer có thể là CDN hoặc load balancer.
- 502 thường liên quan kết nối hoặc response upstream không hợp lệ; 503 có thể do backend hoặc Nginx không có upstream khả dụng; 504 thường do upstream không phản hồi kịp.
- $status là status cuối cùng Nginx ghi cho client; $upstream_status cho biết status từ các lần upstream attempt nếu có.
- $upstream_connect_time, $upstream_header_time, $upstream_response_time giúp phân biệt chậm ở kết nối, trước response header và trong quá trình nhận response.
- $request_time bao gồm thời gian xử lý request tại Nginx từ byte đầu tiên đọc từ client tới khi access log được ghi sau response; không thể coi nó là thời gian xử lý thuần của backend.
- Nhiều upstream attempt có thể xuất hiện thành chuỗi trong các biến upstream; phải đọc cùng địa chỉ, status và timing.
- TLS handshake failure có thể xảy ra trước HTTP request nên chỉ xuất hiện trong error log.
- Request ID giúp nối log Nginx và application; nó dùng để tương quan, không phải credential.
- Không log token, cookie, Authorization hoặc request body nhạy cảm.
- Retry có thể tăng latency và gây side effect trùng nếu thao tác không idempotent.
- Chẩn đoán cần ghép access log, error log, upstream variables, application logs, metrics và kiểm tra network trực tiếp.

### Tài liệu chính thức để đối chiếu

- Nginx — ngx_http_log_module: https://nginx.org/en/docs/http/ngx_http_log_module.html
- Nginx — Embedded Variables (request and upstream variables): https://nginx.org/en/docs/http/ngx_http_core_module.html#variables
- Nginx — Proxy module (timeouts and retry): https://nginx.org/en/docs/http/ngx_http_proxy_module.html
- Nginx — Upstream module (server availability and failure parameters): https://nginx.org/en/docs/http/ngx_http_upstream_module.html
- NGINX — Capturing 5xx Errors with a Debug Server (retry and idempotency): https://blog.nginx.org/blog/capturing-5xx-errors-debug-server
- Nginx — Core module (error_log): https://nginx.org/en/docs/ngx_core_module.html#error_log
- Nginx — Real IP module: https://nginx.org/en/docs/http/ngx_http_realip_module.html
- Nginx — Command-line switches: https://nginx.org/en/docs/switches.html
- OpenSSL — s_client: https://docs.openssl.org/3.0/man1/openssl-s_client/

Các hostname, IP, timeout và log path trong ví dụ chỉ để minh họa. Trước production, xác minh phiên bản Nginx, cấu hình đang được nạp, trust boundary của proxy, retry policy và log retention; dùng request ID để đối chiếu từng hop trước khi thay đổi timeout hoặc tài nguyên.
