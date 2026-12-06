# Xây dựng cảnh báo cho lỗi 5xx, timeout và cạn tài nguyên

Một reverse proxy chỉ hữu ích khi đội vận hành biết dịch vụ đang lỗi trước khi người dùng báo sự cố. Nginx có thể trả 5xx khi không kết nối được backend, backend phản hồi sai, upstream timeout hoặc proxy chạm giới hạn tài nguyên. Nếu chỉ tạo một cảnh báo chung cho mọi lỗi 5xx, người trực sẽ khó xác định sự cố nằm ở Nginx, mạng, backend hay máy chủ.

Một hệ thống cảnh báo hiệu quả kết hợp ba nhóm tín hiệu: **lỗi người dùng nhìn thấy**, **thời gian chờ và độ trễ**, và **mức sử dụng tài nguyên**. Log cho biết request cụ thể đã xảy ra điều gì; metric cho biết xu hướng và mức độ; dashboard giúp đối chiếu Nginx với upstream, host và container. Cảnh báo cần chỉ rõ tác động, mức độ khẩn cấp và bước điều tra đầu tiên.

Bài học thuộc chương **Quan sát hệ thống** của module **NETWORK_PROXY_NGINX**. Bạn sẽ xây dựng cảnh báo cho lỗi 5xx, timeout và cạn tài nguyên trong hệ thống Nginx web server/reverse proxy; thiết kế metric từ access/error log, thu thập trạng thái Nginx, theo dõi CPU, memory, file descriptor, connection và disk; viết rule cảnh báo có cửa sổ thời gian, ngưỡng và hướng xử lý; sau đó kiểm thử cảnh báo trong môi trường lab.

Sau bài học, bạn có thể:

- Phân loại các mã 5xx thường gặp ở Nginx và backend.
- Phân biệt lỗi kết nối upstream, timeout và lỗi ứng dụng.
- Xây dựng chỉ số tỷ lệ lỗi, số lỗi tuyệt đối và latency theo route/upstream.
- Thu thập trạng thái Nginx và tài nguyên host/container.
- Đặt cảnh báo cho CPU, memory, file descriptor, connection, disk và worker capacity.
- Thiết kế ngưỡng, cửa sổ đánh giá, mức độ severity và chống cảnh báo nhiễu.
- Viết rule Prometheus mẫu dựa trên metric đã chuẩn hóa.
- Tạo dashboard, runbook và kiểm thử cảnh báo end-to-end.

## 1. Mô hình quan sát và cảnh báo

### 1.1. Ba lớp tín hiệu cần kết hợp

| Lớp | Câu hỏi cần trả lời | Nguồn tín hiệu |
|---|---|---|
| Tác động dịch vụ | Người dùng có nhận lỗi hoặc chờ quá lâu không? | HTTP status, request latency, synthetic probe |
| Thành phần trung gian và upstream | Nginx có kết nối được backend? Backend nào lỗi? | Access log, error log, upstream timing/status, health check |
| Tài nguyên | Nginx hoặc host có sắp hết năng lực không? | stub_status, CPU, memory, file descriptor, socket, disk, container metrics |

Một cảnh báo 5xx chỉ cho biết kết quả request không thành công. Cảnh báo tài nguyên giúp nhận ra dấu hiệu dẫn tới lỗi, ví dụ worker hết connection, process bị OOM hoặc filesystem đầy. Khi kết hợp, đội vận hành có thể phân biệt triệu chứng với nguyên nhân có khả năng gây ra triệu chứng.

### 1.2. Luồng dữ liệu quan sát

~~~text
Client
  |
  v
Nginx
  |-- access log: status, route, request_time, upstream timing
  |-- error log: connect failure, timeout, resource errors
  |-- stub_status: active/reading/writing/waiting, accepts/handled
  |
  v
Backend / upstream
  |-- application metrics, logs, traces, health
  |
  v
Host / container
  |-- CPU, memory, FD, socket, disk, network, OOM
  |
  v
Log pipeline + metrics collector
  |
  v
Time-series database / log store
  |
  v
Dashboard + alert rules + notification + runbook
~~~

Nginx không tự cung cấp một hệ thống alert manager hoặc bộ metric Prometheus đầy đủ. Cần chuyển log/metric tới hệ thống quan sát phù hợp, ví dụ Prometheus và Alertmanager, hệ thống log tập trung hoặc nền tảng giám sát đang dùng trong môi trường.

### 1.3. Phân biệt metric, log và trace

- **Metric** là số liệu có cấu trúc theo thời gian, thích hợp để tính rate, ratio, percentile, ngưỡng và xu hướng.
- **Log** ghi sự kiện cụ thể, chẳng hạn upstream connect refused hoặc upstream timed out.
- **Trace** nối các span của một request qua Nginx, ứng dụng và dependency nếu hệ thống có instrumentation.

Dùng metric để phát hiện và định lượng; dùng log/trace để tìm nguyên nhân. Không biến mỗi log line thành một alert riêng vì một sự cố có thể tạo hàng nghìn log trùng lặp.

### 1.4. Định nghĩa dịch vụ và phạm vi cảnh báo

Trước khi viết rule, xác định:
- Virtual host/domain và route thuộc dịch vụ nào.
- Upstream group nào phục vụ route đó.
- Những endpoint nào là critical, chẳng hạn login, checkout hoặc API chính.
- Health endpoint nào được phép dùng để kiểm tra.
- Giờ vận hành, SLO và người/nhóm nhận cảnh báo.
- Nginx chạy trên VM, bare metal, container hay Kubernetes.
- Có bao nhiêu replica và traffic đi qua CDN/load balancer nào.

Không tạo alert theo từng URL chứa ID tài nguyên hoặc từng client IP. Những nhãn có cardinality cao làm tăng chi phí lưu trữ và khiến cảnh báo khó tổng hợp.

## 2. Phân loại lỗi 5xx qua Nginx

### 2.1. Ý nghĩa của các status thường gặp

| Status | Tình huống phổ biến | Hướng điều tra đầu tiên |
|---|---|---|
| 500 Internal Server Error | Nginx hoặc ứng dụng upstream phát sinh lỗi nội bộ | Xác định status đến từ Nginx hay upstream; đọc error/app log |
| 502 Bad Gateway | Nginx nhận phản hồi upstream không hợp lệ, kết nối bị đóng/reset hoặc upstream không nói đúng giao thức | Kiểm tra upstream address, connect error, reset, protocol và backend log |
| 503 Service Unavailable | Dịch vụ tạm không sẵn sàng; có thể do upstream không khả dụng, giới hạn hoặc chính sách bảo trì | Kiểm tra upstream health, limit_conn/limit_req, maintenance và capacity |
| 504 Gateway Timeout | Nginx không nhận được dữ liệu upstream trong khoảng timeout cho phép | Đối chiếu connect/header/response timing, timeout directive và backend trace |

Status code không tự xác định nguyên nhân. Ví dụ 503 có thể do Nginx từ chối vì giới hạn, do backend chủ động trả 503 hoặc do upstream group không còn server khả dụng. Phải xem `$upstream_status`, `$upstream_addr` và error log.

### 2.2. Phân biệt status cuối và status upstream

Trong access log:
- `$status` là status cuối Nginx gửi cho client.
- `$upstream_status` ghi status nhận từ upstream theo từng lần thử nếu có.
- `$upstream_addr` ghi địa chỉ upstream tương ứng.
- `$upstream_connect_time`, `$upstream_header_time` và `$upstream_response_time` cung cấp timing của các attempt.

Ví dụ Nginx trả 502 sau khi kết nối upstream thất bại có thể có `status=502` nhưng `upstream_status` là dấu gạch ngang vì chưa nhận response HTTP từ backend. Nếu backend trả 500, thường có `status=500` và `upstream_status=500`. Với retry, một request có thể có nhiều upstream status và status cuối có thể là 200 dù một attempt trước đã lỗi.

### 2.3. Đừng gom mọi 4xx thành lỗi server

Các status 4xx thường phản ánh request/client hoặc policy, không tự động là sự cố backend:
- 400: request không hợp lệ.
- 401/403: thiếu xác thực hoặc bị từ chối quyền.
- 404: route/tài nguyên không tồn tại hoặc location không khớp.
- 405: method không được hỗ trợ.
- 408: request timeout theo xử lý của server.
- 429: client vượt giới hạn hoặc quota.

499 là mã log thường dùng của Nginx khi client đóng kết nối trước khi Nginx gửi xong response. Nó không phải status chuẩn mà client nhận được. Theo dõi 499 như tín hiệu client abandon hoặc request quá lâu, nhưng không gộp vào tỷ lệ 5xx.

### 2.4. Phân loại theo nguồn phát sinh

Để phân biệt lỗi Nginx với lỗi upstream, nên giữ ít nhất:
- Status cuối gửi client.
- Upstream status theo attempt.
- Upstream address.
- Request ID/correlation ID.
- Error log có timestamp và thông điệp lỗi.
- Route đã chuẩn hóa, không chứa ID nhạy cảm.

Nếu status cuối là 5xx nhưng không có upstream attempt, kiểm tra access policy, limit, static/internal response, cấu hình Nginx hoặc lỗi trước khi proxy. Nếu upstream status là 5xx, điều tra thêm ứng dụng và dependency.

## 3. Theo dõi timeout và độ trễ

### 3.1. Các timeout cần hiểu đúng

| Directive | Phạm vi | Ý nghĩa |
|---|---|---|
| `proxy_connect_timeout` | Nginx → upstream | Thời gian tối đa thiết lập kết nối upstream |
| `proxy_send_timeout` | Nginx → upstream | Khoảng thời gian tối đa giữa hai lần ghi liên tiếp khi gửi request tới upstream |
| `proxy_read_timeout` | Upstream → Nginx | Khoảng thời gian tối đa giữa hai lần đọc liên tiếp từ upstream |
| `send_timeout` | Nginx → client | Khoảng thời gian tối đa giữa hai lần ghi liên tiếp tới client |
| `client_header_timeout` | Client → Nginx | Thời gian chờ đọc request header |
| `client_body_timeout` | Client → Nginx | Khoảng thời gian tối đa giữa hai lần đọc liên tiếp request body |

Các timeout đọc/ghi thường giới hạn khoảng im lặng giữa các thao tác I/O liên tiếp, không phải tổng thời gian hoàn thành toàn bộ response hoặc upload. Ví dụ upstream vẫn gửi dữ liệu đều đặn trước mỗi `proxy_read_timeout`, request có thể kéo dài lâu hơn giá trị timeout đó.

### 3.2. Phân biệt connect timeout và read timeout

- Connect timeout: Nginx không thiết lập được kết nối upstream trong thời gian cho phép. Kiểm tra network path, firewall, backlog, DNS nếu dùng tên upstream động và khả năng accept của backend.
- Read timeout: Nginx đã gửi request hoặc đang chờ dữ liệu nhưng upstream không gửi thêm dữ liệu trong khoảng quy định. Kiểm tra queue, xử lý ứng dụng, database, dependency, streaming và timeout ở các tầng phía sau.
- Send timeout: Nginx không thể tiếp tục ghi dữ liệu tới client trong khoảng quy định. Kiểm tra client chậm, mạng downstream và response lớn.

Một thông điệp error log có cụm "while connecting to upstream" thường dẫn tới connect path; "while reading response header from upstream" thường dẫn tới thời gian chờ header; "while reading upstream" có thể xảy ra trong lúc nhận body. Hãy đọc đầy đủ log line và đối chiếu cấu hình thay vì chỉ tìm từ khóa.

### 3.3. Timing metrics giúp phân loại timeout

Các biến thường hữu ích:
- `$request_time`: toàn bộ vòng đời request ở Nginx.
- `$upstream_connect_time`: thời gian thiết lập kết nối upstream.
- `$upstream_header_time`: thời gian từ đầu attempt tới khi nhận response header.
- `$upstream_response_time`: thời gian từ đầu attempt tới khi nhận hết response.

Nếu connect time tăng đột biến, điều tra kết nối. Nếu connect time thấp nhưng header time cao, điều tra queue và xử lý trước response header. Nếu header time thấp nhưng response time cao, xem body streaming, response lớn hoặc đường truyền upstream. Nếu upstream timing thấp nhưng request_time cao, xem upload/download client, buffering và downstream.

### 3.4. Timeout không phải công cụ chữa backend chậm

Tăng `proxy_read_timeout` có thể tránh timeout cho request hợp lệ chạy lâu, nhưng cũng khiến request treo giữ tài nguyên lâu hơn. Giảm timeout quá thấp có thể tạo lỗi 504 cho request bình thường. Chọn timeout dựa trên latency distribution, thời gian nghiệp vụ tối đa và deadline của client; đồng bộ timeout giữa CDN, load balancer, Nginx và ứng dụng.

Với tác vụ kéo dài, cân nhắc chuyển sang job queue và trả job ID thay vì giữ một HTTP request mở rất lâu. Với streaming, đặt timeout theo khoảng im lặng dự kiến và kiểm thử bằng traffic mô phỏng.

## 4. Xây dựng metric từ access log và error log

### 4.1. Access log cho lỗi và timing

Ví dụ log format tối giản cho điều tra 5xx/timeout:

~~~nginx
http {
    log_format observability
        'time=$time_iso8601 '
        'request_id=$request_id '
        'host=$host method=$request_method uri="$uri" '
        'status=$status bytes_sent=$body_bytes_sent '
        'request_time=$request_time '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect_time="$upstream_connect_time" '
        'upstream_header_time="$upstream_header_time" '
        'upstream_response_time="$upstream_response_time"';

    access_log /var/log/nginx/access-observability.log observability;
}
~~~

`log_format` phải khai báo trong context `http`. Đặt `access_log` ở context phù hợp để áp dụng cho server/location cần quan sát. Nếu đã có format chuẩn, mở rộng format hiện có theo quy trình vận hành để tránh ghi log trùng không cần thiết.

`$uri` tránh ghi query string như `$request_uri`, nơi có thể chứa token, email hoặc dữ liệu nhạy cảm. Không ghi Authorization, Cookie, session ID hay request body vào log. Nếu có correlation ID từ client, chỉ tin giá trị đã được xác thực hoặc tạo ID ở edge theo chính sách của hệ thống.

### 4.2. Các metric nên tạo từ access log

Log pipeline có thể chuyển access log thành metric tổng hợp:
- Tổng request theo service, virtual host, route template, method và status class.
- Số lượng 5xx theo status cụ thể: 500, 502, 503, 504.
- Tỷ lệ 5xx trên tổng request.
- Tỷ lệ 502/504 theo upstream group.
- Histogram request duration hoặc percentile theo route.
- Số request 499 để theo dõi client abandon.
- Số request có upstream timeout hoặc retry.
- Cache status nếu cache ảnh hưởng luồng request.

Tên metric phụ thuộc log collector/exporter. Ví dụ `nginx_http_requests_total` và `nginx_request_duration_seconds_bucket` trong bài là tên metric chuẩn hóa minh họa; không phải mọi Nginx exporter đều phát đúng các tên này. Cần map dữ liệu thực tế vào schema nhất quán trước khi sao chép rule.

### 4.3. Error log cho nguyên nhân

Error log ghi chi tiết lỗi ở các tầng như connect, read/write, SSL, file I/O, worker và resource. Mức log cần đủ để phát hiện sự cố nhưng tránh bật debug toàn hệ thống trong thời gian dài.

~~~nginx
error_log /var/log/nginx/error.log warn;
~~~

Có thể đặt error_log ở main, http, server hoặc location theo phạm vi phù hợp. Đảm bảo log được rotate và chuyển tới nơi lưu trữ tập trung. Khi alert dựa trên error log, parse theo loại sự kiện và upstream group; không gửi một notification cho từng dòng lặp.

### 4.4. Tạo event counter từ error log

Một pipeline log có thể phân loại sự kiện:
- `upstream_connect_failure`: connect refused, no route, network unreachable.
- `upstream_connect_timeout`: kết nối upstream quá thời gian.
- `upstream_read_timeout`: chờ response header/body quá lâu.
- `upstream_invalid_response`: upstream đóng/reset hoặc phản hồi không hợp lệ.
- `worker_resource_error`: lỗi mở file, cấp phát socket hoặc tài nguyên worker.
- `client_abort`: client đóng request trước khi hoàn tất.

Các nhãn nên giới hạn ở service, upstream group, error class và environment. Không tạo nhãn theo nguyên văn error message, IP, request ID hoặc URL chứa ID vì cardinality sẽ tăng nhanh.

## 5. Thu thập trạng thái Nginx

### 5.1. Dùng stub_status

Module `ngx_http_stub_status_module` cung cấp số liệu kết nối cơ bản như active connections, accepts, handled, requests và trạng thái Reading/Writing/Waiting. Module này không cung cấp trực tiếp số 5xx, latency histogram hoặc per-upstream metrics.

Ví dụ endpoint nội bộ:

~~~nginx
server {
    listen 127.0.0.1:8081;
    server_name localhost;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
        access_log off;
    }
}
~~~

Endpoint chỉ lắng nghe loopback trong ví dụ nên collector chạy cùng host có thể truy cập. Nếu collector ở máy khác, dùng interface private và allowlist đúng địa chỉ/dải monitoring; không công khai endpoint status ra Internet. Khi tự build Nginx, kiểm tra `nginx -V` xem module stub_status có được build hay không.

### 5.2. Đọc các trường stub_status

Ví dụ output:

~~~text
Active connections: 291
server accepts handled requests
  16630948 16630948 31070465
Reading: 6 Writing: 34 Waiting: 251
~~~

- `Active connections`: số kết nối client đang hoạt động theo cách module báo cáo.
- `accepts`: tổng kết nối client được chấp nhận.
- `handled`: tổng kết nối được xử lý; thường bằng accepts.
- `requests`: tổng request client đã phục vụ.
- `Reading`: Nginx đang đọc request header.
- `Writing`: Nginx đang ghi response về client.
- `Waiting`: kết nối keep-alive đang chờ request tiếp theo.

Nếu accepts lớn hơn handled, có thể Nginx đã chạm giới hạn tài nguyên như `worker_connections`. Đây là tín hiệu cần điều tra, không phải kết luận duy nhất. Các số cumulative cần được chuyển thành rate bằng cách lấy chênh lệch theo thời gian.

### 5.3. Giới hạn của stub_status

stub_status không cho biết:
- Status code 5xx theo route.
- Thời gian từng upstream.
- Số request đang chờ ở từng backend.
- CPU/memory của worker.
- File descriptor còn trống.
- Số kết nối trên từng upstream server.

Kết hợp nó với access/error log, exporter phù hợp, host/container metrics và health checks. Nếu dùng Prometheus, một exporter có thể scrape stub_status và chuyển các giá trị sang metric; xác minh metric names và semantics theo exporter đang cài.
## 6. Cảnh báo cạn tài nguyên

### 6.1. CPU và CPU throttling

CPU cao kéo dài có thể làm worker xử lý request chậm, tăng latency và góp phần gây timeout. Trong container, CPU quota có thể khiến process bị throttling dù mức sử dụng nhìn trên host chưa đạt 100%.

Theo dõi:
- CPU utilization của host và container.
- CPU throttling time/period nếu chạy container có quota.
- Run queue/load average và CPU pressure.
- Tương quan giữa CPU, request rate, latency và 5xx.

Không cảnh báo chỉ vì CPU vượt 80% trong vài giây. Một host có thể sử dụng CPU cao bình thường khi xử lý tải lớn. Dùng cửa sổ vài phút, ngưỡng kéo dài và kiểm tra đồng thời latency/error rate.

### 6.2. Memory, swap và OOM

Memory pressure có thể khiến kernel reclaim, swap hoặc OOM-kill process/container. Với Nginx, OOM hoặc restart worker có thể làm giảm năng lực phục vụ; nếu container bị kill, health check và scrape target có thể mất.

Theo dõi:
- Memory available của host.
- Memory working set/usage so với memory limit của container.
- Swap in/out và memory pressure.
- OOM kill count/event.
- Restart count và thời điểm process Nginx thay đổi.

Ví dụ cảnh báo memory available dưới 10% trong 10 phút chỉ là điểm bắt đầu. Với container, phải so sánh với memory limit của container; host còn nhiều RAM không có nghĩa container không thể bị OOM.

### 6.3. File descriptor và socket

Nginx cần file descriptor cho client connection, upstream connection, file tĩnh, log và các tài nguyên khác. Khi chạm giới hạn, error log có thể xuất hiện thông báo như `too many open files`, request mới có thể thất bại hoặc worker không mở thêm connection.

Theo dõi:
- File descriptor đang dùng so với `RLIMIT_NOFILE`.
- `worker_rlimit_nofile` và giới hạn process/service thực tế.
- Tổng connection và số socket ở trạng thái bất thường.
- Error log có `EMFILE`/`ENFILE` hoặc lỗi mở file.
- Connection tới upstream và client.

Ví dụ metric từ Node Exporter:

~~~promql
node_filefd_allocated / node_filefd_maximum > 0.90
~~~

Tên metric này thuộc Node Exporter; xác minh exporter có phát chúng trong môi trường. Giới hạn process của Nginx có thể khác giới hạn toàn host, nên cần thu thập đúng scope process/container.

### 6.4. Worker connections và backlog

Directive `worker_connections` đặt số connection tối đa mà mỗi worker có thể mở đồng thời; connection tới client và upstream đều tiêu thụ năng lực này. Tổng lý thuyết thường được ước lượng bằng `worker_processes × worker_connections`, nhưng năng lực thực tế còn phụ thuộc file descriptor, phân bố connection, OS và cấu hình khác.

Theo dõi:
- Active/reading/writing/waiting connections từ stub_status.
- Accepted và handled connections.
- Error log về worker connections hoặc accept.
- Listen queue/backlog và socket errors từ hệ điều hành.
- Số upstream connection mở cùng lúc.

Không dùng riêng `Active connections / (worker_processes × worker_connections)` làm bằng chứng tuyệt đối rằng worker còn đủ chỗ. stub_status là số tổng hợp, còn connection capacity được quản lý theo worker và bao gồm cả upstream connection.

### 6.5. Disk, inode và log pipeline

Filesystem đầy có thể khiến Nginx không ghi được access/error log, không tạo được file tạm khi buffering hoặc ứng dụng phụ thuộc cùng volume gặp lỗi. Disk có thể còn dung lượng byte nhưng hết inode.

Theo dõi riêng:
- Tỷ lệ dung lượng còn trống trên filesystem chứa log.
- Tỷ lệ inode còn trống.
- Tốc độ tăng log và thời gian lưu trữ.
- Lỗi ghi log, permission hoặc file tạm.
- Log collector có bị drop event, lag hoặc mất kết nối không.

Ví dụ metric Node Exporter cho filesystem:

~~~promql
node_filesystem_avail_bytes{mountpoint="/"} /
node_filesystem_size_bytes{mountpoint="/"} < 0.10
~~~

Lọc filesystem phù hợp với môi trường, loại bỏ tmpfs, overlay hoặc mount không cần cảnh báo. Dùng mountpoint thực tế của `/var/log/nginx` và thư mục proxy temp; không mặc định mọi hệ thống đều ghi log ở root filesystem.

### 6.6. Network và upstream capacity

Network packet loss, retransmission, interface errors hoặc conntrack exhaustion có thể làm tăng connect/read time và gây 502/504. Backend có thể hết worker, thread, connection pool hoặc queue dù Nginx/host vẫn còn tài nguyên.

Theo dõi:
- Interface drops/errors và retransmissions.
- Connection refused/reset và connect timeout.
- Upstream health, active connections và queue depth nếu backend cung cấp.
- Database pool saturation và dependency latency.
- Nginx upstream retry rate.

Alert Nginx nên liên kết với dashboard của backend và network. Đừng kết luận Nginx là nguồn lỗi chỉ vì client nhận status 502/504 ở edge.

## 7. Thiết kế ngưỡng và mức độ cảnh báo

### 7.1. Ưu tiên tác động người dùng

Thứ tự ưu tiên nên dựa trên:
1. Dịch vụ không truy cập được hoặc lỗi tăng trên route critical.
2. Tỷ lệ lỗi/latency vượt SLO trong thời gian đủ dài.
3. Một upstream group mất khả năng phục vụ hoặc timeout tăng.
4. Tài nguyên sắp cạn và có dấu hiệu ảnh hưởng service.
5. Cảnh báo xu hướng sớm để xử lý trong giờ làm việc.

Không đánh thức người trực cho mọi spike ngắn nếu chưa có tác động. Ngược lại, không chờ CPU đạt 100% khi tỷ lệ 5xx đã tăng và request critical không sử dụng được.

### 7.2. Tỷ lệ 5xx và số lỗi tuyệt đối

Dùng cả tỷ lệ và số lỗi:
- Tỷ lệ 5xx cao trên traffic thấp có thể chỉ là một vài request.
- Số lỗi tuyệt đối cao trên traffic lớn có thể ảnh hưởng nhiều người dùng dù tỷ lệ còn thấp.
- Tỷ lệ 5xx cần có điều kiện traffic tối thiểu để tránh chia cho mẫu số quá nhỏ.

Một ngưỡng khởi đầu trong lab có thể là 5xx ratio trên 2% trong 5 phút, với request rate lớn hơn 1 request/giây và kéo dài 10 phút. Đây không phải giá trị mặc định cho production; hãy điều chỉnh theo SLO, traffic nền và mức độ quan trọng của route.

### 7.3. Tách 500, 502, 503 và 504

Nên có metric/status breakdown để xác định loại lỗi đang tăng:
- 500: xem app log hoặc lỗi nội bộ Nginx.
- 502: xem connect/reset/protocol và upstream health.
- 503: xem backend unavailable, giới hạn request/connection, maintenance.
- 504: xem connect/read timeout, backend queue và dependency.

Có thể dùng một alert tổng 5xx để phát hiện nhanh, rồi dashboard hoặc alert phụ theo status/upstream để hỗ trợ điều tra. Không tạo quá nhiều alert trùng cho cùng một đợt sự cố.

### 7.4. Severity và ví dụ ngưỡng ban đầu

| Severity | Ví dụ điều kiện | Hành động |
|---|---|---|
| Critical / P1 | Route critical mất khả năng phục vụ; 5xx ratio cao kéo dài hoặc blackbox probe thất bại ở nhiều điểm | Đánh thức on-call, xử lý ngay |
| Warning / P2 | 502/504 tăng theo một upstream, latency p95 vượt SLO, memory/FD/disk tiến sát giới hạn | Điều tra sớm, xác định xu hướng và capacity |
| Info / P3 | Tăng nhẹ 499, CPU ngắn hạn hoặc một replica có metric bất thường nhưng chưa ảnh hưởng người dùng | Ghi nhận và theo dõi |

Ví dụ resource threshold:
- File descriptor usage trên 90% trong 5 phút.
- Memory available dưới 10% trong 10 phút hoặc container working set gần memory limit.
- Disk/inode còn dưới 10% trong 10 phút.
- CPU trên 90% liên tục 10–15 phút và latency/error tăng.
- Connection/worker utilization tiến sát capacity cùng với lỗi accept hoặc 5xx.

Đây là ngưỡng khởi đầu để thiết kế bài lab. Production cần benchmark, baseline theo giờ/ngày, capacity của máy và SLO thực tế.

### 7.5. Cửa sổ đánh giá và chống nhiễu

Dùng `for` để một điều kiện phải duy trì trong một khoảng thời gian trước khi firing. Cửa sổ `rate(...[5m])` giúp làm mượt counter; cửa sổ dài hơn giảm nhiễu nhưng phát hiện chậm hơn.

Một thiết kế tốt thường có:
- Cửa sổ ngắn để phát hiện sự cố nghiêm trọng.
- Cửa sổ dài để xác nhận vấn đề kéo dài.
- Điều kiện traffic tối thiểu.
- Nhãn severity, service, environment và upstream group.
- Grouping theo service/alertname thay vì từng request.
- Inhibition để cảnh báo phụ thuộc được gom khi service chính đã down.

Không đặt `for` quá dài cho lỗi mất dịch vụ hoàn toàn; cũng không đặt quá ngắn cho metric dao động tự nhiên.

### 7.6. SLO và error budget

Nếu dịch vụ có SLO availability, hãy liên hệ 5xx/failed request với error budget. Multi-window burn-rate alert có thể phát hiện khi error budget đang bị tiêu thụ nhanh, đồng thời tránh cảnh báo vì một vài request lỗi rời rạc.

Cần định nghĩa rõ:
- Request nào thuộc SLI.
- Status nào tính là failed request.
- Có loại trừ endpoint health check, static asset hoặc request do client hủy không.
- SLO được tính theo route hay toàn service.
- Cửa sổ ngắn/dài và ngưỡng burn rate.

Đừng lấy mọi status 5xx của mọi virtual host làm SLI duy nhất nếu service có nhiều route với mức độ quan trọng khác nhau.

## 8. Prometheus alert rule mẫu

Các ví dụ bên dưới dùng metric chuẩn hóa từ log pipeline và exporter; tên metric cần được ánh xạ theo bộ exporter thực tế.
### 8.1. Quy ước metric dùng trong ví dụ

Các rule sau giả định log pipeline/exporter đã tạo metric chuẩn hóa:
- `nginx_http_requests_total{service,route,status}`: counter request hoàn tất.
- `nginx_upstream_timeout_total{service,upstream,kind}`: counter timeout đã phân loại từ error log.
- `nginx_request_duration_seconds_bucket{service,route,le}`: histogram thời gian request.
- `nginx_connections_active{instance}`: active connections được scrape từ stub_status.
- `nginx_connections_accepted_total` và `nginx_connections_handled_total`: counter kết nối.
- `nginx_upstream_health{service,upstream}`: health signal do health checker/exporter cung cấp.

Đây là tên metric minh họa, không phải metric mặc định được mọi Nginx exporter phát ra. Trước khi dùng, kiểm tra Prometheus `/graph` hoặc endpoint `/metrics`, sửa tên metric/label theo exporter và log pipeline thực tế. Với counter, dùng `rate()` trước khi tổng hợp.

### 8.2. Cảnh báo tỷ lệ 5xx

~~~yaml
groups:
  - name: nginx-service-errors
    rules:
      - alert: NginxHigh5xxRatio
        expr: |
          (
            sum by (service) (
              rate(nginx_http_requests_total{status=~"5.."}[5m])
            )
            /
            clamp_min(
              sum by (service) (rate(nginx_http_requests_total[5m])),
              0.001
            )
          ) > 0.02
          and
          sum by (service) (
            rate(nginx_http_requests_total[5m])
          ) > 1
        for: 10m
        labels:
          severity: critical
        annotations:
          summary: "Tỷ lệ HTTP 5xx tăng cao ở {{ $labels.service }}"
          description: "Tỷ lệ 5xx vượt 2% trong ít nhất 10 phút. Kiểm tra status breakdown, upstream và error log."
          runbook_url: "https://runbooks.example.test/nginx/high-5xx"
~~~

Ngưỡng 2%, traffic 1 request/giây và `for: 10m` chỉ là giá trị minh họa. Đổi theo SLO và traffic nền. Nếu cần phát hiện mất dịch vụ với traffic thấp, thêm blackbox probe thay vì chỉ dựa trên tỷ lệ request.
### 8.3. Cảnh báo timeout upstream

~~~yaml
groups:
  - name: nginx-upstream-timeouts
    rules:
      - alert: NginxUpstreamTimeouts
        expr: |
          sum by (service, upstream) (
            rate(nginx_upstream_timeout_total[5m])
          ) > 0.1
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Timeout tăng ở upstream {{ $labels.upstream }}"
          description: "Timeout upstream đang tăng. Phân biệt connect timeout và read timeout; kiểm tra backend queue, dependency và timing."
          runbook_url: "https://runbooks.example.test/nginx/upstream-timeout"
~~~

Nếu metric phân biệt `kind="connect"` và `kind="read"`, có thể tạo rule riêng. Đảm bảo parser log không đếm một sự kiện nhiều lần và metric chỉ tăng khi thực sự phát sinh timeout.

### 8.4. Cảnh báo latency p95

~~~yaml
groups:
  - name: nginx-latency
    rules:
      - alert: NginxHighRequestLatencyP95
        expr: |
          histogram_quantile(
            0.95,
            sum by (le, service) (
              rate(nginx_request_duration_seconds_bucket[5m])
            )
          ) > 1
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Request latency p95 cao ở {{ $labels.service }}"
          description: "p95 vượt 1 giây trong 10 phút. Đối chiếu request_time, upstream timing, route và kích thước response."
~~~

Ngưỡng 1 giây là ví dụ; dùng latency objective theo endpoint. Histogram cần được ghi nhận nhất quán và có bucket phù hợp với ngưỡng SLO. Nếu exporter chỉ cung cấp summary quantile, cách tổng hợp nhiều replica có thể khác; không cộng hoặc lấy trung bình các quantile độc lập.
### 8.5. Cảnh báo file descriptor gần cạn

~~~yaml
groups:
  - name: nginx-host-resources
    rules:
      - alert: NginxHostFileDescriptorsNearlyExhausted
        expr: |
          node_filefd_allocated / node_filefd_maximum > 0.90
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "File descriptor host gần chạm giới hạn"
          description: "Tỷ lệ FD vượt 90%. Kiểm tra process Nginx, systemd limit, socket và error log."
~~~

Metric host không nhất thiết là giới hạn FD của riêng process Nginx. Với service có giới hạn process thấp hơn, cần metric riêng cho process/container và so sánh đúng quota thực tế.

### 8.6. Cảnh báo filesystem gần đầy

~~~yaml
groups:
  - name: nginx-host-resources
    rules:
      - alert: NginxLogFilesystemNearlyFull
        expr: |
          (
            node_filesystem_avail_bytes{mountpoint="/var/log"} /
            node_filesystem_size_bytes{mountpoint="/var/log"}
          ) < 0.10
        for: 10m
        labels:
          severity: critical
        annotations:
          summary: "Filesystem log Nginx gần đầy"
          description: "Dung lượng trống dưới 10%. Kiểm tra log rotation, log collector và file tạm."
~~~

Đổi mountpoint theo hệ thống thực tế. Nên tạo thêm alert inode thấp và kiểm tra cả filesystem chứa proxy temp/cache. Tránh cảnh báo trên filesystem ảo hoặc mount không thuộc phạm vi vận hành.

### 8.7. Cảnh báo scrape target mất

~~~yaml
groups:
  - name: nginx-monitoring
    rules:
      - alert: NginxMetricsTargetDown
        expr: up{job="nginx"} == 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "Không scrape được Nginx exporter"
          description: "Kiểm tra Nginx process, exporter, endpoint metrics, network và quyền truy cập."
~~~

Target scrape down không luôn có nghĩa dịch vụ người dùng down. Kết hợp với blackbox probe từ bên ngoài để phân biệt lỗi monitoring path với lỗi phục vụ HTTP thực tế.

Các metric trong ví dụ là hợp đồng chuẩn hóa của pipeline. Trước khi triển khai, xác nhận type counter/gauge/histogram, label names và reset behavior trên hệ thống thật.
### 8.8. Cảnh báo memory và CPU pressure

~~~yaml
groups:
  - name: nginx-host-pressure
    rules:
      - alert: NginxHostMemoryLow
        expr: |
          node_memory_MemAvailable_bytes /
          node_memory_MemTotal_bytes < 0.10
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Memory khả dụng của host Nginx thấp"
          description: "Memory available dưới 10%. Kiểm tra process/container usage, swap, OOM và memory pressure."
      - alert: NginxHostCPUHigh
        expr: |
          1 - avg by (instance) (
            rate(node_cpu_seconds_total{mode="idle"}[5m])
          ) > 0.90
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "CPU host Nginx cao kéo dài"
          description: "CPU busy vượt 90%. Đối chiếu latency, request rate, throttling và backend load."
~~~

Các metric trên thuộc Node Exporter. Với container, bổ sung metric cgroup/container để phát hiện memory limit hoặc CPU throttling; host memory/CPU có thể che giấu container đã chạm quota.
