# Phân biệt kiểm tra tiến trình, kiểm tra HTTP và kiểm tra ứng dụng

## 1. Một trạng thái “healthy” có thể nói lên những điều rất khác nhau

Khi vận hành Nginx, dashboard hoặc load balancer thường hiển thị trạng thái xanh/đỏ cho một máy chủ. Nhưng trạng thái đó có thể đến từ nhiều phép kiểm tra khác nhau:

- Tiến trình Nginx còn chạy hay không?
- Cổng HTTP/HTTPS có nhận kết nối và trả response hay không?
- Virtual host có xử lý đúng request không?
- Nginx có kết nối được tới upstream không?
- Ứng dụng phía sau có sẵn sàng phục vụ người dùng không?
- Một luồng nghiệp vụ quan trọng có thực sự hoạt động không?

Các câu hỏi này thuộc những lớp khác nhau. Nginx master process có thể vẫn chạy trong khi worker bị lỗi hoặc cổng 443 không nhận kết nối. HTTP endpoint có thể trả 200 từ một trang tĩnh dù backend đã chết. Ứng dụng có thể trả 200 cho health endpoint nhưng chức năng tìm kiếm vẫn lỗi vì database hoặc dịch vụ phụ thuộc không sẵn sàng.

Cần phân biệt ba lớp kiểm tra:

1. **Process check — kiểm tra tiến trình/dịch vụ:** xác nhận Nginx service và các process cần thiết đang tồn tại, được supervisor quản lý.
2. **HTTP check — kiểm tra giao thức và endpoint:** xác nhận có thể kết nối tới Nginx qua HTTP/HTTPS, đúng virtual host và nhận response mong đợi.
3. **Application check — kiểm tra sức khỏe ứng dụng:** xác nhận ứng dụng đã sẵn sàng xử lý công việc thực tế, bao gồm dependency thiết yếu và hành vi nghiệp vụ cần thiết.

Ba lớp bổ sung cho nhau. Process check hữu ích cho system supervisor; HTTP check phù hợp với load balancer hoặc monitoring từ bên ngoài; application check cho biết backend có thực sự sẵn sàng nhận traffic. Không có một phép kiểm tra đơn lẻ nào chứng minh toàn bộ hệ thống hoạt động tốt.

Bài học thuộc chương **Quan sát hệ thống** của mô-đun **NETWORK_PROXY_NGINX**. Module thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; nội dung còn mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend.

**Mục tiêu học tập:**

- Phân biệt process check, HTTP check và application health check.
- Hiểu liveness, readiness và startup check.
- Viết endpoint health phù hợp cho Nginx và backend.
- Kiểm tra đúng host, TLS/SNI, response code, body và latency.
- Hiểu passive health check của Nginx OSS và active health check của NGINX Plus.
- Thiết kế timeout, failure threshold, recovery và tần suất probe.
- Đọc access log, upstream timing và status để chẩn đoán lỗi.
- Xây dựng quy trình giám sát từ process tới trải nghiệm người dùng.

## 2. Bản đồ ba lớp kiểm tra

| Lớp | Kiểm tra điều gì? | Ví dụ | Điều chưa chứng minh |
|---|---|---|---|
| Process | Service/process có tồn tại và được supervisor quản lý? | systemctl is-active nginx | Listener, TLS, HTTP route hoặc backend có hoạt động |
| HTTP | Nginx có nhận request và trả response đúng? | curl https://site.example/health/nginx | Ứng dụng và dependency có sẵn sàng |
| Application | Ứng dụng có thể thực hiện công việc cần thiết? | GET /health/ready, synthetic transaction | Mọi user journey hoặc mọi dependency đều không có lỗi |

Một mô hình quan sát thực tế:

~~~text
                 Monitoring / Load Balancer
                           |
               +-----------+-----------+
               |                       |
         Process check             HTTP check
               |                       |
               v                       v
        Nginx service -------> Nginx listener / TLS
                                       |
                                       v
                                  HTTP routing
                                       |
                                       v
                                Reverse proxy
                                       |
                                       v
                                Application check
                                       |
                         +-------------+-------------+
                         |             |             |
                       Cache        Database      Internal API
~~~

Process check thường chạy trên chính máy chủ hoặc trong container runtime. HTTP check nên chạy từ góc nhìn của load balancer hoặc monitoring network. Application check nên kiểm tra endpoint do ứng dụng định nghĩa và, khi cần, một giao dịch tổng hợp an toàn.

### 2.1. Vì sao không nên dùng một URL duy nhất cho mọi lớp?

Nếu /health chỉ trả về 200 từ Nginx, load balancer có thể tiếp tục gửi traffic tới backend đã hỏng. Nếu /health kiểm tra mọi dependency và trả 503 khi database tạm thời gián đoạn, orchestrator có thể liên tục restart ứng dụng dù process vẫn khỏe và chỉ cần chờ database phục hồi.

Tách endpoint theo mục đích giúp consumer đưa ra hành động đúng:
- Supervisor dùng liveness để quyết định có cần restart process.
- Load balancer dùng readiness để quyết định có gửi traffic tới instance.
- Monitoring dùng HTTP và synthetic check để đo trải nghiệm từ bên ngoài.
- Operator dùng process, Nginx metrics, upstream timing và application metrics để tìm nguyên nhân.

### 2.2. Kiểm tra chủ động và tín hiệu thụ động

**Active check** là probe được gửi định kỳ: chạy lệnh kiểm tra process, gửi HTTP request hoặc thực hiện synthetic transaction.

**Passive observation** thu thập kết quả từ traffic thật: status code, request duration, upstream error, connection reset, timeout, log và metrics.

Active check có thể phát hiện lỗi trước khi người dùng gửi request, nhưng chỉ kiểm tra một số đường đi và dữ liệu. Passive observation phản ánh traffic thật nhưng chỉ có dữ liệu khi traffic xuất hiện. Hệ thống vận hành tốt thường kết hợp cả hai.

## 3. Process check: Nginx service và process còn chạy

### 3.1. Process check xác nhận điều gì?

Process check xác nhận tiến trình hoặc service manager đang nhìn thấy Nginx ở trạng thái hoạt động. Trên Linux dùng systemd, có thể kiểm tra:

~~~bash
systemctl is-active nginx
systemctl status nginx --no-pager
systemctl show nginx -p ActiveState -p SubState -p MainPID
~~~

systemctl is-active thường trả active khi unit được systemd xem là đang hoạt động. systemctl status cho thêm thông tin về MainPID, trạng thái, lần khởi động gần nhất và một phần log.

Có thể xem master/worker process:

~~~bash
pgrep -a nginx
ps -o pid,ppid,stat,etime,cmd -C nginx
~~~

Trong mô hình Nginx thông thường:
- **Master process** đọc cấu hình, quản lý worker và điều phối reload.
- **Worker processes** nhận và xử lý kết nối.
- Master còn chạy không có nghĩa mọi worker đều xử lý request tốt.
- Worker có thể restart hoặc bị thiếu do lỗi cấu hình, giới hạn tài nguyên hoặc sự cố hệ thống.

Số worker mong đợi phụ thuộc cấu hình worker_processes, CPU affinity và cách triển khai. Không hardcode một con số cố định vào health check nếu cấu hình cho phép tự động hóa.

### 3.2. Kiểm tra cấu hình không phải kiểm tra process health

Lệnh:

~~~bash
nginx -t
~~~

kiểm tra cú pháp và khả năng mở các file cấu hình mà binary đang đọc. Nó hữu ích trước reload/deploy, nhưng không chứng minh daemon hiện tại đang chạy, port đã listen, TLS handshake thành công hoặc backend phục vụ được.

Lệnh nginx -T in toàn bộ cấu hình sau khi include. Nó hữu ích khi điều tra cấu hình thực tế, nhưng output có thể chứa hostname nội bộ, đường dẫn, thông tin xác thực hoặc dữ liệu nhạy cảm từ cấu hình. Không đưa output này vào log/issue công khai.

### 3.3. Kiểm tra listener và socket

Có thể xem port Nginx đang listen:

~~~bash
ss -ltnp | grep -E ':(80|443)[[:space:]]'
~~~

Process active nhưng không có listener có thể do:
- listen không được cấu hình như dự kiến.
- Bind thất bại vì port đã được process khác sử dụng.
- Nginx chỉ listen trên interface/address khác.
- Firewall hoặc network namespace làm đường truy cập khác với nơi kiểm tra.
- Cấu hình mới chưa được reload thành công.

Listener tồn tại vẫn chưa chứng minh request được xử lý. TLS, virtual host, location và upstream vẫn có thể lỗi.

### 3.4. Giới hạn của process check

| Tình huống | Process check có thể báo | Trải nghiệm người dùng |
|---|---|---|
| Master process đang chạy, worker bị lỗi | Active | Request có thể thất bại |
| Nginx chạy nhưng port 443 không bind | Active | HTTPS không kết nối được |
| Nginx phục vụ trang tĩnh, backend chết | Active | API lỗi |
| Nginx nhận request nhưng upstream timeout | Active | Request chậm hoặc 504 |
| Backend sẵn sàng nhưng Nginx process dừng | Inactive | Người dùng không truy cập qua proxy được |

Process check nên được dùng để supervisor phát hiện process chết hoặc service không khởi động. Không dùng nó làm bằng chứng duy nhất để đánh dấu website/API là healthy.

## 4. HTTP check: kiểm tra listener, TLS và virtual host

### 4.1. HTTP check đi qua những lớp nào?

Một HTTP check từ client tới Nginx có thể xác minh:
1. DNS hoặc địa chỉ đích có phân giải đúng.
2. TCP connection tới port 80/443 thành công.
3. TLS handshake và certificate được chấp nhận.
4. SNI và HTTP Host chọn đúng virtual host.
5. Location/routing trả đúng status.
6. Body hoặc header có nội dung mong đợi.
7. Response đến trong thời gian cho phép.

Một check chỉ kiểm tra TCP port không xác minh HTTP. Một check chỉ xác minh status 200 có thể vẫn bỏ sót sai virtual host, response mặc định hoặc nội dung lỗi được trả với status thành công.

### 4.2. Kiểm tra HTTPS và đúng virtual host

Để kiểm tra Nginx local nhưng vẫn giữ đúng Host và TLS SNI, dùng curl --resolve:

~~~bash
curl --resolve app.example.test:443:127.0.0.1 \
  --connect-timeout 2 \
  --max-time 5 \
  -sS -o /dev/null \
  -w 'code=%{http_code} connect=%{time_connect}s ttfb=%{time_starttransfer}s total=%{time_total}s remote=%{remote_ip}\n' \
  https://app.example.test/health/nginx
~~~

--resolve ánh xạ hostname và port tới địa chỉ chỉ định trong lần gọi đó. URL vẫn dùng hostname app.example.test, nên curl gửi đúng Host header và dùng hostname đó cho SNI/certificate validation.

Không dùng -k trong health check production chỉ để bỏ qua lỗi certificate. Nếu TLS certificate hết hạn, hostname không khớp hoặc chain không tin cậy, đó là lỗi mà check nên phát hiện. Dùng -k chỉ trong thử nghiệm có chủ đích để khoanh vùng TLS, không dùng làm tiêu chí healthy.

### 4.3. Kiểm tra status và body

Một endpoint có thể trả 200 nhưng nội dung không đúng. Để kiểm tra cả status và body:

~~~bash
curl --connect-timeout 2 --max-time 5 -sS \
  -o /tmp/app-health.body \
  -w '%{http_code}\n' \
  https://app.example.test/health/ready

cat /tmp/app-health.body
~~~

Consumer của health check cần so sánh status/body với hợp đồng đã thống nhất. Ví dụ:
- Nginx liveness endpoint: HTTP 200, body nginx-ok.
- Application readiness endpoint: HTTP 200, body ready.
- Application not ready: HTTP 503, body hoặc JSON nêu trạng thái tổng quát không chứa secret.

Không yêu cầu body phải có nội dung dài. Health response nên nhỏ, ổn định, không chứa token, connection string, stack trace hoặc thông tin hạ tầng nhạy cảm.

### 4.4. Timeout và latency

Một HTTP check cần timeout cho từng giai đoạn:
- Connect timeout giới hạn thời gian thiết lập TCP.
- TLS handshake có thể chịu ảnh hưởng bởi network và certificate chain.
- Total timeout giới hạn toàn bộ lần probe.
- Response timeout/read timeout cần đủ để endpoint health trả kết quả.

Nếu total timeout quá dài, monitoring phát hiện sự cố chậm và giữ probe pending. Nếu quá ngắn, một đợt latency tăng nhẹ có thể làm instance bị đánh dấu unhealthy dù người dùng vẫn truy cập được.

Đo latency cùng status. Một endpoint liên tục trả 200 nhưng TTFB tăng từ 30 ms lên 4 giây có thể là dấu hiệu backend đang suy giảm.

### 4.5. Kiểm tra từ đúng vị trí mạng

Một request từ localhost không đi qua cùng đường mạng với người dùng hoặc load balancer. Có thể tồn tại khác biệt về:
- DNS resolver và record.
- Firewall/security group.
- Routing, NAT và proxy trung gian.
- TLS termination ở CDN/load balancer.
- IPv4 so với IPv6.
- Network policy trong container/orchestrator.

Nên có ít nhất một check local để khoanh vùng Nginx và một check từ network path mà load balancer/monitoring thực sự sử dụng. Không suy luận external availability từ một lệnh curl chạy ngay trên máy Nginx.

## 5. Application check: ứng dụng có thực sự sẵn sàng?

### 5.1. Application check xác nhận điều gì?

Application health check gọi endpoint do ứng dụng cung cấp để xác nhận ứng dụng có thể xử lý công việc. Endpoint có thể kiểm tra:
- Event loop/thread pool còn phản hồi.
- Cấu hình đã được nạp và ứng dụng hoàn tất startup.
- Connection pool có thể sử dụng.
- Database hoặc cache thiết yếu có thể truy cập.
- Dependency nội bộ cần cho request đang phục vụ có hoạt động.
- Một thao tác đọc đơn giản trả dữ liệu đúng cấu trúc.

Health check phải phản ánh mục tiêu của consumer. Nếu load balancer cần biết instance có nhận traffic hay không, readiness check nên xác nhận các dependency thiết yếu cho request thông thường. Nếu operator cần biết luồng thanh toán hoạt động, cần synthetic transaction riêng thay vì biến readiness thành chuỗi kiểm tra mọi hệ thống.

### 5.2. Liveness: process có còn tiến triển?

Liveness check trả lời: “Ứng dụng có bị treo hoặc ở trạng thái không thể tự phục hồi không?”

Một liveness endpoint thường:
- Xác nhận process/event loop có thể trả lời.
- Có timeout ngắn.
- Không kiểm tra mọi dependency bên ngoài.
- Trả lỗi khi ứng dụng deadlock, không tiến triển hoặc rơi vào trạng thái cần restart.

Nếu liveness phụ thuộc database, một sự cố database có thể làm tất cả instance bị restart đồng loạt. Khi database phục hồi, ứng dụng phải khởi động lại, tạo thêm tải và có thể gây một vòng lặp lỗi. Vì vậy dependency tạm thời thường thuộc readiness hơn liveness.

### 5.3. Readiness: instance có nhận request mới được không?

Readiness check trả lời: “Instance này có đủ điều kiện phục vụ traffic tại thời điểm hiện tại không?”

Readiness có thể kiểm tra:
- Startup đã hoàn tất.
- Worker pool và connection pool đã sẵn sàng.
- Database chính có thể thực hiện truy vấn cần thiết.
- Dependency bắt buộc cho route được kiểm tra có thể truy cập.
- Instance không ở chế độ drain/maintenance.

Nếu readiness thất bại, load balancer/orchestrator nên ngừng gửi request mới tới instance theo cơ chế tích hợp. Điều đó không nhất thiết có nghĩa phải restart process.

### 5.4. Startup check: ứng dụng đã khởi động xong chưa?

Một ứng dụng lớn có thể cần thời gian để:
- Nạp cache ban đầu.
- Chạy migration hoặc warm-up.
- Nạp model/configuration.
- Khởi tạo pool và kết nối dependency.
- Đồng bộ dữ liệu cần thiết.

Startup check giúp phân biệt “đang khởi động” với “đã khởi động nhưng bị treo”. Trong môi trường có orchestrator, startup probe có thể tạm hoãn liveness/readiness cho tới khi quá trình khởi động hoàn tất.

### 5.5. Bảng so sánh liveness, readiness và startup

| Check | Câu hỏi | Khi thất bại | Dependency bên ngoài |
|---|---|---|---|
| Liveness | Process có còn hoạt động và tiến triển? | Có thể restart instance | Thường không kiểm tra dependency dễ gián đoạn |
| Readiness | Instance có thể nhận request mới? | Loại khỏi traffic, giữ process chạy | Kiểm tra dependency thiết yếu |
| Startup | Khởi động đã hoàn tất? | Chưa đưa vào phục vụ; chờ hoặc xử lý startup failure | Có thể kiểm tra tài nguyên cần cho startup |

Tên endpoint chỉ là quy ước. Điều quan trọng là định nghĩa response và hành động của consumer nhất quán. /health, /livez, /readyz, /startupz không tự mang semantics nếu orchestrator/load balancer không được cấu hình sử dụng đúng endpoint.

### 5.6. Shallow check, deep check và synthetic transaction

**Shallow check** kiểm tra process hoặc khả năng trả lời đơn giản, nhanh và ít tốn tài nguyên.

**Deep check** kiểm tra một số dependency quan trọng như database hoặc cache. Deep check nên có timeout và chỉ kiểm tra những dependency thực sự quyết định khả năng phục vụ.

**Synthetic transaction** mô phỏng một hành động gần với người dùng: gọi API bằng tài khoản test, truy vấn một bản ghi kiểm thử hoặc đọc dữ liệu qua luồng đầy đủ. Synthetic check có giá trị cao nhưng dễ gây side effect và tốn tài nguyên; cần dữ liệu riêng, thao tác idempotent hoặc cleanup rõ ràng.

Không nên chạy một giao dịch nghiệp vụ nặng mỗi vài giây từ mọi load balancer. Tách readiness probe nhẹ khỏi synthetic monitoring định kỳ.

### 5.7. Health check cho gRPC và WebSocket

Backend gRPC không nhất thiết cung cấp HTTP GET endpoint. Một lựa chọn là triển khai gRPC Health Checking Protocol với service `grpc.health.v1.Health` và RPC `Check`; probe phải hiểu gRPC/HTTP/2 hoặc đi qua một health bridge được thiết kế rõ. Một HTTP 200 ở route web thông thường không chứng minh gRPC service nhận và xử lý RPC được.

Với WebSocket, HTTP 101 chỉ xác nhận Upgrade handshake. Nếu ứng dụng cần xác nhận khả năng trao đổi message, synthetic monitor nên mở WebSocket, gửi ping hoặc message kiểm thử và xác nhận pong/response trong timeout. Không dùng một kết nối health probe tồn tại vô hạn; đóng session sau khi hoàn tất và tránh tạo side effect trong ứng dụng.

## 6. Thiết kế health endpoint khi Nginx làm reverse proxy

### 6.1. Tách endpoint của Nginx khỏi endpoint của ứng dụng

Một thiết kế thường dùng có ít nhất hai endpoint:

- **Nginx liveness/status:** trả lời từ chính Nginx, không phụ thuộc backend.
- **Application readiness:** được Nginx proxy tới endpoint readiness của backend.

Ví dụ:

~~~nginx
http {
    upstream app_backend {
        zone app_backend 64k;
        server 127.0.0.1:8081 max_fails=2 fail_timeout=10s;
        server 127.0.0.1:8082 max_fails=2 fail_timeout=10s;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate     /etc/nginx/tls/app.crt;
        ssl_certificate_key /etc/nginx/tls/app.key;

        location = /health/nginx {
            allow 127.0.0.1;
            allow 10.20.0.0/16;
            deny all;

            access_log off;
            default_type text/plain;
            alias /var/lib/nginx-health/nginx-ok.txt;
        }

        location = /health/app {
            allow 127.0.0.1;
            allow 10.20.0.0/16;
            deny all;

            proxy_connect_timeout 1s;
            proxy_read_timeout 2s;
            proxy_pass http://app_backend/health/ready;
        }

        location / {
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_pass http://app_backend;
        }
    }
}
~~~

Ý nghĩa:
- /health/nginx xác nhận Nginx listener, TLS, virtual host và location có thể trả response. Nó không kiểm tra backend.
- /health/app kiểm tra đường reverse proxy tới ứng dụng và readiness endpoint của backend.
- Ứng dụng nên trả 200 khi sẵn sàng và 503 khi chưa sẵn sàng theo hợp đồng đã thống nhất.
- Chỉ cho phép monitoring/load balancer và máy quản trị truy cập endpoint nội bộ. Thay subnet ví dụ bằng nguồn probe thực tế.

Location /health/nginx phục vụ một file tĩnh để access phase có thể áp dụng allow/deny trước khi static content handler đọc file. Tạo file marker với nội dung nginx-ok tại /var/lib/nginx-health/nginx-ok.txt và bảo đảm worker process có quyền đọc. Tránh thay alias bằng return 200 trong cùng location rồi trông cậy allow/deny tại đó: return có thể kết thúc request ở rewrite phase trước khi access module áp dụng ACL. Với endpoint trả bằng return, giới hạn nguồn probe ở firewall/security group hoặc listener riêng.

Trong ví dụ, hai backend là địa chỉ minh họa. Nếu chỉ có một backend, không nên kỳ vọng max_fails/fail_timeout đánh dấu nó unavailable theo cơ chế passive upstream của Nginx OSS; xem phần sau.

### 6.2. Endpoint trả 200 từ Nginx không chứng minh upstream khỏe

Location trả response tĩnh có ích để kiểm tra Nginx process và HTTP stack. Tuy nhiên, nó có thể vẫn trả 200 khi:
- Tất cả backend đã dừng.
- DNS upstream không phân giải được.
- Backend trả 500 hoặc timeout.
- Ứng dụng chưa hoàn tất startup.
- Database chính không thể truy cập.

Vì vậy, load balancer đặt trước Nginx có thể dùng endpoint Nginx để kiểm tra node proxy, nhưng cần một check khác nếu mục tiêu là biết ứng dụng phía sau có sẵn sàng nhận traffic.

### 6.3. Endpoint proxy tới ứng dụng có thể kiểm tra nhiều lớp hơn

Khi /health/app đi qua proxy_pass, một lần probe thành công có thể chứng minh:
- Listener Nginx nhận request.
- Virtual host/location được chọn đúng.
- Nginx có thể chọn upstream.
- Kết nối tới backend được thiết lập.
- Backend trả readiness response trong timeout.

Nhưng endpoint này vẫn chỉ kiểm tra đúng backend được chọn cho lần request đó. Nếu upstream có nhiều server, một lần probe không đảm bảo mọi server đều khỏe. Cần health check theo từng upstream server hoặc monitoring riêng từng instance.

### 6.4. Tránh tạo health endpoint gây lộ thông tin

Health endpoint public không nên trả:
- Database hostname, username hoặc connection string.
- Secret/token/API key.
- Stack trace và exception chi tiết.
- Đường dẫn nội bộ hoặc topology nhạy cảm.
- Danh sách toàn bộ dependency cùng thông tin lỗi chi tiết.

Đối với operator, chi tiết dependency có thể được ghi trong metrics/log bảo vệ quyền truy cập. Client và load balancer thường chỉ cần trạng thái tổng quát ready/not ready.

### 6.5. stub_status là số liệu Nginx, không phải application health

Nếu binary có module ngx_http_stub_status_module, có thể cấu hình endpoint nội bộ:

~~~nginx
server {
    listen 127.0.0.1:8080;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
~~~

Kiểm tra module trong build bằng nginx -V. stub_status cung cấp thông tin connection và request counters cơ bản như Active connections, accepts, handled, requests, Reading, Writing và Waiting.

Các số liệu này giúp quan sát tải Nginx:
- Active connections cho biết số kết nối đang hoạt động tại thời điểm lấy mẫu.
- accepts/handled/requests là counter tích lũy; cần tính delta trong một cửa sổ để biết tốc độ.
- Reading/Writing/Waiting mô tả trạng thái connection ở snapshot đó.

stub_status trả response từ Nginx và không kiểm tra ứng dụng, database hoặc từng upstream server. Không diễn giải endpoint này trả 200 thành bằng chứng end-to-end healthy.

## 7. Health check của upstream: passive và active

### 7.1. Passive health check trong Nginx OSS

Nginx Open Source có cơ chế phát hiện upstream lỗi dựa trên request thật. Các directive quan trọng trong upstream server:

- max_fails: số lần giao tiếp thất bại trong khoảng fail_timeout để xem server là unavailable.
- fail_timeout: khoảng thời gian dùng để tính lần thất bại và thời gian server được xem là unavailable.
- zone: vùng nhớ dùng chung cho cấu hình và trạng thái runtime của upstream group giữa các worker.

Ví dụ:

~~~nginx
http {
    upstream app_backend {
        zone app_backend 64k;

        server 10.0.1.21:8080 max_fails=3 fail_timeout=15s;
        server 10.0.1.22:8080 max_fails=3 fail_timeout=15s;
    }

    server {
        listen 8080;

        location / {
            proxy_connect_timeout 2s;
            proxy_read_timeout 5s;
            proxy_next_upstream error timeout http_502 http_503 http_504;
            proxy_next_upstream_tries 2;

            proxy_pass http://app_backend;
        }
    }
}
~~~

Đây là passive health check: Nginx chỉ có thể đánh giá server khi có request thật được gửi tới server đó. Nếu traffic không đi tới một server, Nginx OSS không tự gửi probe định kỳ tới server ấy.

Theo cấu hình mặc định, max_fails là 1 và fail_timeout là 10 giây. Khi chỉ có một server trong upstream group, max_fails và fail_timeout bị bỏ qua; Nginx không đánh dấu server đó unavailable theo cách này. Đọc tài liệu phiên bản đang chạy trước khi dựa vào các giá trị mặc định.

### 7.2. Điều kiện nào được tính là upstream failure?

Các điều kiện Nginx xem là unsuccessful attempt phụ thuộc proxy_next_upstream và loại lỗi giao tiếp. Ví dụ có thể gồm:
- Không kết nối được tới upstream.
- Timeout khi giao tiếp.
- Upstream đóng kết nối hoặc trả response không hợp lệ.
- Các HTTP status được liệt kê trong proxy_next_upstream như 502, 503 hoặc 504.

Một response 200 với nội dung “application degraded” vẫn là response thành công ở góc nhìn HTTP proxy, trừ khi có cơ chế health check chủ động hoặc logic riêng kiểm tra semantics. Passive check không tự hiểu nội dung nghiệp vụ.

proxy_next_upstream điều khiển khi nào Nginx thử server tiếp theo; nó không phải một bộ health probe. Việc retry request có giới hạn và phụ thuộc loại request. Không bật retry cho thao tác ghi không idempotent một cách tùy tiện vì request có thể đã được backend đầu tiên thực hiện trước khi connection lỗi.

### 7.3. Active health check trong NGINX Plus

NGINX Plus cung cấp active health checks cho upstream. Nginx gửi probe định kỳ tới server, kể cả khi không có request người dùng đi qua server đó.

Ví dụ minh họa:

~~~nginx
upstream app_backend {
    zone app_backend 64k;
    server 10.0.1.21:8080;
    server 10.0.1.22:8080;
}

server {
    listen 8080;

    location / {
        proxy_pass http://app_backend;
        health_check uri=/health/ready interval=5s fails=3 passes=2;
    }
}
~~~

Trong ví dụ, NGINX Plus gửi request tới URI health đã khai báo. Có thể điều chỉnh interval, số lần thất bại và số lần thành công liên tiếp để đánh dấu server unhealthy/healthy.

Chỉ thị health_check active thuộc NGINX Plus. Không sao chép ví dụ này vào Nginx OSS rồi kỳ vọng directive hoạt động. Với OSS, dùng passive failure detection, monitoring bên ngoài hoặc một cơ chế health check phù hợp khác.

### 7.4. Passive check và active check có giới hạn khác nhau

| Đặc điểm | Passive (Nginx OSS) | Active (NGINX Plus) |
|---|---|---|
| Nguồn tín hiệu | Request người dùng | Probe định kỳ |
| Phát hiện lỗi khi không có traffic | Không | Có |
| Có thể kiểm tra URI health chuyên dụng | Không tự probe URI | Có |
| Phản ánh request thật | Có | Không hoàn toàn |
| Tạo thêm traffic probe | Không | Có |
| Nhận biết trạng thái nghiệp vụ | Chỉ khi thể hiện qua lỗi giao tiếp/status được cấu hình | Có thể kiểm tra response theo health-check rule |

Dù dùng active check, health endpoint vẫn cần được thiết kế tốt. Một endpoint luôn trả 200 từ web server mà không kiểm tra trạng thái ứng dụng có thể khiến backend lỗi vẫn được đánh dấu healthy.

## 8. Log và metric để giải thích kết quả health check

### 8.1. Ghi thời gian xử lý và upstream timing

HTTP access log có thể ghi các biến timing quan trọng:

~~~nginx
http {
    log_format upstream_observe
        'time=$time_iso8601 '
        'host=$host status=$status '
        'request_time=$request_time '
        'upstream_addr=$upstream_addr '
        'upstream_status=$upstream_status '
        'connect_time=$upstream_connect_time '
        'header_time=$upstream_header_time '
        'response_time=$upstream_response_time';

    access_log /var/log/nginx/upstream-observe.log upstream_observe;
}
~~~

Cách đọc:
- request_time: tổng thời gian Nginx xử lý request.
- upstream_connect_time: thời gian thiết lập kết nối tới upstream.
- upstream_header_time: thời gian nhận byte đầu tiên của response header từ upstream.
- upstream_response_time: thời gian nhận response từ upstream.
- upstream_status: status do upstream trả.
- upstream_addr: địa chỉ upstream được chọn.

Nếu Nginx thử nhiều upstream server, một số biến upstream có thể chứa nhiều giá trị tương ứng các lần thử. Đọc chúng theo thứ tự, không giả định chỉ có một địa chỉ hoặc một status.

### 8.2. Kết hợp HTTP status với upstream status

| Quan sát | Hướng điều tra |
|---|---|
| HTTP 200, upstream_status 200 | Proxy và upstream đã trả thành công cho request đó; chưa chứng minh mọi dependency hoặc route khỏe |
| HTTP 502, upstream_status 502 hoặc trống | Kiểm tra kết nối, response không hợp lệ, upstream process và error log |
| HTTP 503 | Có thể do ứng dụng, policy, không có upstream khả dụng hoặc cấu hình trả lỗi |
| HTTP 504 | Kiểm tra timeout, backend queue, dependency chậm và proxy timeout |
| HTTP 200 nhưng upstream_response_time tăng | Backend vẫn trả response nhưng latency suy giảm |
| /health/nginx 200, /health/app 503 | Nginx listener hoạt động; ứng dụng/upstream chưa sẵn sàng hoặc health route lỗi |

Không gán một nguyên nhân duy nhất chỉ từ status code. Ghép access log, error log, process state, upstream metrics và application logs theo timestamp/request ID.

### 8.3. Các chỉ số cần theo dõi theo lớp

| Lớp | Metric/log hữu ích |
|---|---|
| Process | Service state, MainPID, master/worker count, restart count, CPU, memory, file descriptors |
| Listener/network | Listening sockets, connection errors, TLS handshake/certificate expiry, packet drops |
| HTTP | Request rate, status distribution, request_time, TTFB, response bytes |
| Upstream | upstream_addr/status, connect/header/response time, retry count, timeout, active/passive failures |
| Application | Readiness, error rate, queue depth, thread/event-loop saturation, dependency latency |
| User journey | Synthetic transaction success, end-to-end latency, business operation result |

Một endpoint health màu xanh không thay thế dashboard các chỉ số trên. Hãy dùng health status để trả lời “có nên gửi traffic không?”, và dùng metrics/log để trả lời “vì sao trạng thái thay đổi?”.

## 9. Chọn probe interval, timeout và ngưỡng lỗi

### 9.1. Tần suất probe

Probe quá thường xuyên có thể tạo tải không cần thiết:
- Một cụm load balancer có thể gửi nhiều request health tới mỗi Nginx node.
- Deep health endpoint có thể truy vấn database liên tục.
- Synthetic transaction có thể tạo dữ liệu hoặc side effect.
- Nhiều monitor đồng bộ thời điểm có thể tạo burst probe.

Chọn interval dựa trên thời gian phát hiện lỗi mong muốn, năng lực hệ thống và chi phí endpoint. Với process check nội bộ, interval có thể khác HTTP check từ load balancer và synthetic check từ monitoring độc lập.

### 9.2. Timeout và failure threshold

Một lần probe thất bại không nhất thiết là instance hỏng. Network jitter, scheduler pause, CPU spike hoặc GC pause có thể tạo một lỗi ngắn.

Load balancer thường có các tham số theo sản phẩm như:
- Interval: khoảng cách giữa các probe.
- Timeout: thời gian chờ một probe.
- Unhealthy threshold/fall: số lần lỗi liên tiếp trước khi loại instance.
- Healthy threshold/rise: số lần thành công liên tiếp trước khi đưa instance trở lại.

Tên và semantics cụ thể tùy load balancer/orchestrator. Đây không phải directive Nginx chung. Cần đọc tài liệu của consumer đang thực hiện probe.

### 9.3. Recovery và flapping

Một instance có thể liên tục chuyển healthy/unhealthy nếu ngưỡng quá nhạy hoặc dependency chập chờn. Hậu quả:
- Load balancer thêm/bớt node liên tục.
- Traffic dồn sang số node còn lại.
- Node vừa phục hồi bị nhận traffic quá sớm rồi lại lỗi.
- Alert liên tục mở/đóng gây nhiễu vận hành.

Dùng failure threshold và recovery threshold có hysteresis; đặt readiness response theo trạng thái có ý nghĩa; quan sát latency/error rate trước khi đưa node trở lại. Không chọn số lần probe chỉ theo thói quen mà không tính tổng thời gian phát hiện và phục hồi.

### 9.4. Tránh probe tạo vòng lặp lỗi

Không để health endpoint gọi ngược qua cùng load balancer hoặc gọi chính URL public có thể được route sang một instance khác. Ví dụ một node hỏi /health ở domain chung, request lại được load balancer chuyển sang node khỏe khác; node đang hỏng có thể tự đánh giá nhầm mình healthy.

Probe cho một instance nên đi trực tiếp tới instance đó, giữ đúng Host/SNI cần thiết và xác định rõ upstream/backend được kiểm tra.

## 10. Bảng chẩn đoán khi các lớp check không đồng thuận

| Process check | HTTP check | Application check | Cách diễn giải ban đầu |
|---|---|---|---|
| Fail | Fail | Fail/không chạy | Nginx service/process dừng hoặc host không hoạt động |
| Pass | Fail | Có thể Pass | Listener, firewall, TLS, DNS, virtual host hoặc HTTP routing có vấn đề |
| Pass | Pass trên /health/nginx | Fail trên /health/app | Nginx còn phục vụ nhưng upstream/app chưa sẵn sàng |
| Pass | Pass | Fail trên synthetic transaction | Endpoint readiness có thể quá nông hoặc một user journey/dependency cụ thể bị lỗi |
| Pass | Chậm hoặc timeout | App endpoint nội bộ Pass | Kiểm tra đường mạng, TLS, proxy, queue hoặc timeout giữa monitor và Nginx |
| Pass | Pass | Pass nhưng người dùng báo lỗi | Probe chưa đại diện cho route, tenant, vùng mạng hoặc dữ liệu người dùng thực |

Bảng này dùng để định hướng điều tra, không phải kết luận tự động. Ví dụ process check có thể báo fail vì agent giám sát bị lỗi trong khi Nginx vẫn phục vụ; cần đối chiếu bằng HTTP probe độc lập.

### 10.1. Nginx process active nhưng HTTP check fail

Kiểm tra theo thứ tự:
1. Service state, master/worker process và error log.
2. Listener trên đúng IP/port.
3. Firewall, security group và network namespace.
4. TLS certificate, chain, SNI và thời hạn.
5. DNS/Host header và virtual host được chọn.
6. Location, access control và response status.

Dùng curl từ cùng vị trí mạng với health checker. Nếu local check thành công nhưng remote check thất bại, ưu tiên kiểm tra network path và firewall.

### 10.2. HTTP check pass nhưng application check fail

Nếu /health/nginx trả 200 còn /health/app trả 503:
- Kiểm tra upstream_addr và upstream_status.
- Đọc Nginx error log để tìm connect failure hoặc timeout.
- Kiểm tra process/backend port trên từng application node.
- Gọi trực tiếp readiness endpoint từ network được phép.
- Kiểm tra dependency bắt buộc như database/cache.
- Xác nhận readiness endpoint có đúng semantics và không kiểm tra dependency không thiết yếu.

Không restart Nginx chỉ vì application readiness fail. Nếu proxy khỏe, nguyên nhân có thể nằm ở backend hoặc dependency.

### 10.3. Application check pass nhưng user journey fail

Một endpoint readiness có thể chỉ kiểm tra database ping trong khi chức năng thực tế cần thêm cache, message broker hoặc API nội bộ. Đối chiếu route lỗi, tenant, region, dữ liệu và request ID. Bổ sung synthetic transaction cho các hành trình quan trọng, nhưng giữ chúng tách khỏi liveness/readiness cơ bản.

### 10.4. Phân biệt 502, 503 và 504

- **502 Bad Gateway:** Nginx không nhận được response upstream hợp lệ; kiểm tra connect, reset, protocol mismatch và backend response.
- **503 Service Unavailable:** Có thể do ứng dụng chủ động báo chưa sẵn sàng, không còn upstream khả dụng, maintenance hoặc policy khác.
- **504 Gateway Timeout:** Upstream không phản hồi trong timeout; kiểm tra queue, dependency latency, read timeout và backend saturation.

Đọc error log và upstream timing trước khi kết luận. Một status code giống nhau có thể đến từ các tầng khác nhau.

## 11. Tích hợp với load balancer và container orchestrator

### 11.1. Load balancer kiểm tra Nginx node

Nếu load balancer đứng trước nhiều Nginx node, HTTP health check của nó thường cần xác nhận node proxy có thể nhận traffic. Endpoint nên:
- Đi trực tiếp tới node đang được đánh giá.
- Dùng Host header và TLS SNI đúng.
- Trả status ổn định khi Nginx node sẵn sàng.
- Có timeout và failure threshold phù hợp.
- Không phụ thuộc một backend duy nhất nếu mục tiêu là kiểm tra riêng proxy node.

Nếu mục tiêu là kiểm tra application pool, load balancer có thể cần một health endpoint khác được proxy tới app hoặc active health check từng upstream server. Hãy xác định rõ consumer muốn loại Nginx node hay loại application instance.

### 11.2. Kubernetes liveness, readiness và startup probes

Trong Kubernetes:
- Liveness probe thất bại đủ số lần có thể khiến container bị restart.
- Readiness probe thất bại khiến Pod không được đưa vào endpoints phục vụ traffic.
- Startup probe cho ứng dụng thời gian khởi động trước khi liveness/readiness bắt đầu có hiệu lực theo cấu hình.

Với Pod chạy Nginx reverse proxy, có thể cần:
- Liveness kiểm tra Nginx process/HTTP endpoint nội bộ.
- Readiness kiểm tra Nginx listener và khả năng phục vụ cấu hình đã nạp.
- Application readiness riêng cho backend mà Nginx proxy tới.

Không để readiness của một Nginx sidecar/edge proxy phụ thuộc tất cả backend nếu mục tiêu là giữ proxy node trong service pool; thiết kế probe theo đúng vai trò Pod và kiến trúc routing. Ngược lại, nếu Pod đại diện cho một app instance gắn với sidecar, readiness của Pod cần phản ánh app có thể nhận traffic hay không.

### 11.3. Container healthcheck không thay thế endpoint bên ngoài

Docker/container runtime có thể chạy lệnh healthcheck bên trong container. Điều đó hữu ích để phát hiện process hoặc endpoint nội bộ không phản hồi, nhưng không chứng minh:
- Port được publish ra host đúng.
- Ingress/load balancer route đúng.
- TLS/certificate public hợp lệ.
- DNS public trỏ đúng node.
- Người dùng ở network khác có thể truy cập.

Kết hợp container health với HTTP probe từ network bên ngoài và application readiness.

## 12. Quy trình vận hành và runbook

### Bước 1 — Xác định đối tượng cần kiểm tra

Ghi rõ health checker đang đánh giá Nginx host, Nginx listener, một upstream server, application instance hay user journey.

### Bước 2 — Chọn phép kiểm tra phù hợp

- Process/service: supervisor hoặc host agent.
- HTTP/TLS/vhost: curl hoặc load balancer health checker.
- Application readiness: endpoint do app cung cấp qua Nginx hoặc trực tiếp theo kiến trúc.
- User journey: synthetic transaction định kỳ.

### Bước 3 — Đặt hợp đồng response

Quy định status, body/header, timeout, auth/network access và hành động khi check fail. Không để nhiều consumer hiểu khác nhau về cùng endpoint.

### Bước 4 — Kiểm tra từ nhiều vantage point

Chạy local, từ load balancer network và từ monitoring bên ngoài. Dùng đúng hostname/SNI và địa chỉ node khi cần.

### Bước 5 — Ghép log và metrics

Dùng timestamp/request ID để đối chiếu process restart, Nginx error log, HTTP access log, upstream timing và application logs.

### Bước 6 — Đánh giá failure/recovery threshold

Tính thời gian phát hiện lỗi và phục hồi theo interval, timeout và số lần probe. Tránh flapping và probe quá tải.

### Bước 7 — Canary thay đổi health policy

Thay endpoint hoặc threshold trên một node/nhóm nhỏ trước. Theo dõi số lần bị loại khỏi pool, false positive và thời gian phục hồi.

### Bước 8 — Ghi lại quyết định và kiểm tra định kỳ

Lưu mục tiêu, endpoint, owner, consumer, timeout, expected response và runbook. Rà soát sau khi đổi topology, backend, TLS, DNS hoặc orchestrator.

## 13. Bài lab: phân biệt Nginx health và application health

### 13.1. Mục tiêu và topology

Lab dùng một Nginx reverse proxy và một upstream ứng dụng trong môi trường staging:

~~~text
curl / monitoring
       |
       v
Nginx :443
  |             \
  |              \-- /health/nginx -> response tĩnh từ Nginx
  |
  +-- /health/app -----------------> app_backend /health/ready
                                      |
                                      +-- readiness của ứng dụng
~~~

Mục tiêu là quan sát hai endpoint có thể cho kết quả khác nhau:
- Nginx còn nhận request và tự trả lời.
- Backend có thể không sẵn sàng hoặc không trả lời.
- Một HTTP 200 từ Nginx không đồng nghĩa application healthy.

Dùng hostname, certificate, backend và địa chỉ mạng của lab. Không dừng backend production để thử nghiệm.

### 13.2. Kiểm tra process và cấu hình

Trên Linux/systemd:

~~~bash
systemctl is-active nginx
systemctl show nginx -p ActiveState -p SubState -p MainPID
pgrep -a nginx
nginx -t
~~~

Ghi lại trạng thái service, MainPID, master/worker process và kết quả kiểm tra cấu hình. Nếu service active nhưng không có worker như mong đợi, kiểm tra system journal và Nginx error log.

### 13.3. Kiểm tra HTTP endpoint của Nginx

Từ chính node proxy, kiểm tra đúng virtual host và TLS:

~~~bash
curl --resolve app.example.test:443:127.0.0.1 \
  --connect-timeout 2 --max-time 5 -sS \
  -w 'status=%{http_code} total=%{time_total}\n' \
  https://app.example.test/health/nginx
~~~

Kết quả mong đợi là HTTP 200 và body nginx-ok. Nếu thất bại, kiểm tra listener, certificate, SNI, virtual host, location và access control.

### 13.4. Kiểm tra application readiness qua Nginx

Gửi request tới endpoint proxy:

~~~bash
curl --resolve app.example.test:443:127.0.0.1 \
  --connect-timeout 2 --max-time 5 -sS \
  -w 'status=%{http_code} total=%{time_total}\n' \
  https://app.example.test/health/app
~~~

Kết quả mong đợi khi ứng dụng sẵn sàng là HTTP 200 theo hợp đồng của backend. Nếu backend trả 503, endpoint proxy có thể trả 503. Nếu Nginx không kết nối được hoặc upstream timeout, response có thể là 502/504 tùy lỗi.

### 13.5. So sánh khi backend test không sẵn sàng

Trong staging, dùng một backend test riêng và dừng nó theo quy trình lab hoặc chặn kết nối từ Nginx tới port test:
- Lặp lại /health/nginx.
- Lặp lại /health/app.
- Đọc access log và error log.
- Đối chiếu upstream_addr, upstream_status, upstream_connect_time và upstream_response_time.

Kết quả mong đợi:
- /health/nginx vẫn trả 200 vì Nginx tự xử lý endpoint.
- /health/app thất bại hoặc trả not-ready vì upstream không phục vụ.
- Process check có thể vẫn báo active.

Khôi phục backend test, xác nhận readiness trả 200 và quan sát thời gian Nginx tiếp tục proxy thành công. Nếu upstream group có nhiều backend, thử từng backend để hiểu passive health check và cách load balancing phân phối request.

### 13.6. Kiểm tra từ load balancer/monitoring network

Lặp lại HTTP checks từ đúng network path mà load balancer hoặc monitoring agent sử dụng. Không chỉ dùng địa chỉ loopback:
- Xác minh firewall/security group.
- Xác minh DNS và IP đích.
- Giữ đúng Host/SNI.
- Kiểm tra cả IPv4 và IPv6 nếu dịch vụ hỗ trợ.
- Xác nhận health endpoint chỉ cho phép nguồn monitoring cần thiết.

Ghi lại process state, endpoint, thời gian, status và nguồn probe. So sánh kết quả local với remote để tìm lớp gây khác biệt.

## 14. Bài tập thực hành kèm đáp án gợi ý

### Bài 1 — Service active nhưng website không truy cập được

systemctl báo Nginx active, nhưng curl tới HTTPS thất bại.

**Gợi ý:** Process check chỉ xác nhận service state. Kiểm tra worker, socket listen, firewall, TLS certificate, SNI, virtual host và error log.

### Bài 2 — Nginx health 200, API lỗi

/health/nginx trả 200 nhưng API trả 502.

**Gợi ý:** Endpoint Nginx không phụ thuộc backend. Kiểm tra upstream process, port, connect timeout, upstream response và error log. Bổ sung application readiness endpoint qua proxy.

### Bài 3 — Readiness 503, process vẫn khỏe

Ứng dụng trả /health/ready là 503 do database chính không kết nối được.

**Gợi ý:** Instance chưa sẵn sàng nhận traffic nếu database là dependency bắt buộc. Readiness có thể fail và loại instance khỏi pool; không nhất thiết restart process. Liveness nên tránh phụ thuộc database tạm thời.

### Bài 4 — Liveness check liên tục restart mọi instance

Database ngừng hoạt động, liveness endpoint kiểm tra database và tất cả Pod bị restart.

**Gợi ý:** Liveness đang gộp dependency availability vào process liveness. Chuyển dependency check sang readiness/deep health; liveness nên kiểm tra ứng dụng có còn tiến triển và tự phục hồi hay không.

### Bài 5 — HTTP 200 nhưng nội dung sai

Health checker chỉ xem status code. Nginx trả 200 từ default virtual host dù hostname ứng dụng cấu hình sai.

**Gợi ý:** Kiểm tra đúng Host/SNI bằng URL hostname và curl --resolve. Kiểm tra body/header hoặc response marker để xác nhận đúng virtual host.

### Bài 6 — stub_status trả 200

/nginx_status trả 200 và Active connections có giá trị.

**Hỏi:** Có thể kết luận backend healthy không?

**Gợi ý:** Không. stub_status cung cấp connection/request counters của Nginx, không gọi application hoặc dependency.

### Bài 7 — Nginx OSS không phát hiện backend chết khi không có traffic

Một upstream server đã dừng nhưng không có request mới tới server đó; dashboard chưa báo lỗi.

**Gợi ý:** Passive health check chỉ quan sát request thật. Dùng active check của NGINX Plus hoặc monitoring ngoài probe từng backend nếu cần phát hiện khi idle.

### Bài 8 — HTTP 200 nhưng ứng dụng đang degraded

Backend trả 200 nhưng body báo trạng thái degraded; passive upstream vẫn coi response là thành công.

**Gợi ý:** Passive check đánh giá giao tiếp và status theo cấu hình, không hiểu semantics nghiệp vụ. Thiết kế readiness endpoint trả status đúng hợp đồng hoặc dùng active health check có response matching.

### Bài 9 — Health status chập chờn

Node liên tục bị loại khỏi và thêm lại load balancer.

**Gợi ý:** Kiểm tra timeout, interval, failure/recovery threshold, network jitter, dependency latency và probe load. Điều chỉnh hysteresis, không chỉ tăng timeout một cách mù quáng.

### Bài 10 — Probe local pass, probe bên ngoài fail

curl trên Nginx node thành công nhưng load balancer không đánh dấu healthy.

**Gợi ý:** Kiểm tra network path, firewall, port publish, routing, DNS, TLS/SNI, IPv4/IPv6 và allowlist của health endpoint. Local success không chứng minh external reachability.

## 15. Checklist thiết kế và vận hành health check

- **Đối tượng:** Health check đang đánh giá process, Nginx node, upstream server, application instance hay user journey?
- **Consumer:** Ai dùng kết quả — systemd, load balancer, orchestrator, monitoring hay operator?
- **Process:** Có kiểm tra service state, master/worker process và restart count không?
- **Listener:** Có xác minh port đang listen trên interface cần thiết không?
- **HTTP:** Có kiểm tra TCP, TLS, Host/SNI, status, body và latency không?
- **Application:** Readiness có phản ánh dependency thật sự cần cho request không?
- **Liveness:** Có tránh restart hàng loạt khi dependency bên ngoài gặp sự cố không?
- **Startup:** Ứng dụng khởi động chậm có được phân biệt với process treo không?
- **Endpoint:** Nginx self-check và application readiness có được tách rõ không?
- **Upstream:** Đã hiểu passive check, max_fails, fail_timeout và giới hạn một-server group chưa?
- **NGINX Plus:** Nếu dùng active health_check, đã xác minh edition và directive hỗ trợ chưa?
- **Logging:** Có status, request_time, upstream_addr/status và upstream timing không?
- **Security:** Health endpoint có giới hạn nguồn truy cập và không tiết lộ secret/topology không?
- **Probe load:** Interval/deep check/synthetic transaction có tạo tải đáng kể không?
- **Threshold:** Timeout, failure threshold và recovery threshold có tránh flapping không?
- **Vantage point:** Có kiểm tra local, từ load balancer network và từ monitoring bên ngoài không?
- **Runbook:** Khi check fail, operator biết bước điều tra và owner của từng lớp không?
- **Canary:** Thay đổi endpoint/threshold có được thử trên một node hoặc nhóm nhỏ trước không?

## 16. Tổng kết

1. **Process check xác nhận service/process, không xác nhận website hoạt động.** Master process còn chạy chưa chứng minh listener và worker xử lý request tốt.
2. **HTTP check xác nhận đường HTTP/TLS tới endpoint.** Cần kiểm tra đúng Host/SNI, status, body và latency.
3. **Application check xác nhận khả năng phục vụ công việc.** Readiness có thể phụ thuộc các dependency thiết yếu và trạng thái startup.
4. **Liveness, readiness và startup có hành động khác nhau.** Liveness có thể restart, readiness loại khỏi traffic, startup cho thời gian khởi động.
5. **Tách Nginx health khỏi application health.** Endpoint Nginx trả 200 không chứng minh backend sẵn sàng.
6. **Nginx OSS chủ yếu phát hiện upstream lỗi thụ động.** NGINX Plus có active health check; passive check cần request thật để quan sát.
7. **stub_status là số liệu của Nginx.** Nó không phải endpoint kiểm tra ứng dụng hoặc dependency.
8. **Ghép status với timing và log.** upstream_status, upstream_connect_time, upstream_header_time và upstream_response_time giúp khoanh vùng lỗi.
9. **Thiết kế probe có timeout và hysteresis.** Tần suất quá cao hoặc threshold quá nhạy có thể tạo tải và flapping.
10. **Kiểm tra từ đúng network path.** Local success không chứng minh load balancer hoặc người dùng bên ngoài truy cập được.

Một hệ thống có thể báo Nginx process healthy, HTTP endpoint healthy và application readiness unhealthy cùng lúc. Đây không phải mâu thuẫn: mỗi check trả lời một câu hỏi khác nhau. Xác định rõ consumer và hành động của từng check giúp vận hành tránh restart không cần thiết, tránh gửi traffic tới backend lỗi và chẩn đoán sự cố theo đúng lớp.

**Tài liệu tham khảo chính thức:**

- [Nginx HTTP Upstream module — server health and passive failure detection](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [Nginx Proxy module — proxy_next_upstream and timeout directives](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [Nginx stub_status module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html)
- [NGINX Plus — Active Health Checks](https://docs.nginx.com/nginx/admin-guide/load-balancer/http-health-check/)
- [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)
- [gRPC — Health Checking Protocol](https://github.com/grpc/grpc/blob/master/doc/health-checking.md)
- [systemd — systemctl manual](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html)
- [Dockerfile HEALTHCHECK reference](https://docs.docker.com/reference/dockerfile/#healthcheck)
