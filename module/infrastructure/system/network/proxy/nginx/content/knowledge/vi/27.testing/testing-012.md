# Phân biệt tải kiểm thử, giới hạn máy phát tải và giới hạn hệ thống được đo

Một bài load test có thể báo rằng Nginx chỉ đạt 2.000 request/giây, nhưng con số đó chưa cho biết Nginx đã chạm giới hạn hay máy phát tải đã hết khả năng gửi request. Nếu máy phát tải bị bão hòa CPU, thiếu file descriptor, cạn cổng TCP tạm thời hoặc nghẽn network, hệ thống được đo có thể vẫn còn nhiều tài nguyên chưa sử dụng. Ngược lại, một máy phát tải khỏe có thể đẩy traffic vượt khả năng của Nginx hoặc backend, khiến latency và error rate tăng.

Muốn kết luận về năng lực của Nginx, phải đo đồng thời **tải dự kiến**, **tải thực tế máy phát gửi được**, **tài nguyên máy phát tải** và **tài nguyên hệ thống được đo**. Cần phân biệt mô hình tạo tải theo concurrency với mô hình tạo tải theo arrival rate, kiểm tra các giới hạn ở client, network, Nginx và backend, rồi tăng tải theo từng bước để xác định điểm nghẽn.

Bài học này trình bày cách thiết kế workload, nhận diện giới hạn máy phát tải, đo giới hạn Nginx và backend, dùng k6 hoặc wrk đúng mục đích, phân tích kết quả và lập báo cáo có thể tái lập.

## 1. Mô hình một bài load test

Một bài kiểm thử tải cho Nginx reverse proxy thường có các thành phần:

1. **Load generator:** tạo HTTP/TLS request theo workload đã định nghĩa.
2. **Network path:** DNS, routing, NAT, firewall, load balancer và đường truyền giữa generator với Nginx.
3. **Nginx:** nhận kết nối, xử lý TLS, chọn virtual host/location, áp dụng cache và chuyển request tới upstream.
4. **Backend:** xử lý request, truy cập database/cache hoặc dependency khác.
5. **Telemetry:** thu thập metric và log từ cả generator, Nginx, backend và network.

Sơ đồ:

~~~mermaid
flowchart LR
    G[Load generators] --> Nw[DNS / NAT / Network]
    Nw --> P[Nginx proxy]
    P --> A[Application upstream]
    A --> D[(Database / Cache)]
    G -. generator CPU, VUs, errors .-> M[Metrics and logs]
    P -. connections, latency, status .-> M
    A -. CPU, queue, DB time .-> M
    Nw -. throughput, drops, RTT .-> M
~~~

Kết quả chỉ có ý nghĩa khi biết request đi qua đường nào. Nếu mục tiêu là đánh giá Nginx public edge, generator cần đi qua cùng loại DNS, TLS và load balancer mà client thực tế sử dụng. Nếu mục tiêu là cô lập chi phí reverse proxy, có thể chạy thêm một bài gọi backend trực tiếp trong môi trường thử nghiệm. Hai bài này trả lời câu hỏi khác nhau và không nên gộp thành một kết quả.

## 2. Phân biệt tải yêu cầu, tải đạt được và năng lực hệ thống

Một báo cáo cần tách ít nhất ba đại lượng:

| Đại lượng | Câu hỏi | Ví dụ |
|---|---|---|
| **Target load** | Bài test muốn phát bao nhiêu request hoặc concurrency? | 500 request/giây, 300 kết nối đồng thời |
| **Achieved load** | Generator thực sự gửi và hoàn tất được bao nhiêu? | 420 request/giây, 250 VU hoạt động |
| **SUT capacity** | Hệ thống được đo xử lý được bao nhiêu trong các điều kiện đã nêu? | 420 request/giây ở p95 180 ms và error rate 0,2% |

SUT là **System Under Test**, tức hệ thống được đo. Nếu target load là 500 RPS nhưng generator chỉ đạt 420 RPS vì CPU 100% và có dropped iterations, không thể kết luận Nginx chỉ chịu được 420 RPS. Bài test chưa chứng minh được năng lực tối đa của Nginx.

Ngược lại, nếu generator đạt đủ 500 RPS, CPU generator còn dư, network không bão hòa nhưng Nginx hoặc backend tăng error/latency vượt ngưỡng, đó là bằng chứng tốt hơn cho thấy SUT đang tới giới hạn theo workload hiện tại.

### 2.1. RPS, concurrency và số kết nối không giống nhau

- **RPS (requests per second):** số request được gửi hoặc hoàn tất trong một giây; báo cáo phải ghi rõ đang dùng request started hay completed.
- **Concurrency:** số request/iteration đang được xử lý đồng thời.
- **Connections:** số kết nối TCP hoặc HTTP đang mở. Một kết nối keepalive có thể phục vụ nhiều request.
- **Virtual users (VU):** đơn vị người dùng ảo trong công cụ load test. VU không nhất thiết bằng một TCP connection hoặc một client thật.

Ví dụ, 100 kết nối keepalive có thể gửi hàng trăm request mỗi giây nếu response nhanh. Ngược lại, 1.000 kết nối có thể chỉ tạo ít request/giây nếu mỗi request chờ lâu.

### 2.2. Dùng định luật Little để ước lượng concurrency

Trong trạng thái ổn định, định luật Little cho quan hệ gần đúng:

\[
L = \lambda \times W
\]

Trong đó:

- \(L\): số request trung bình đang ở trong hệ thống.
- \(\lambda\): throughput trung bình, ví dụ request/giây.
- \(W\): thời gian xử lý trung bình tính bằng giây.

Ví dụ, nếu workload đạt 500 request/giây và thời gian response trung bình là 0,2 giây:

\[
L = 500 \times 0,2 = 100
\]

Hệ thống có khoảng 100 request đang được xử lý đồng thời ở trạng thái ổn định. Nếu thời gian trung bình tăng lên 2 giây ở cùng arrival rate:

\[
L = 500 \times 2 = 1.000
\]

Nhu cầu concurrency tăng mạnh. Đây là lý do một generator có số VU tối đa quá thấp có thể không duy trì được arrival rate mục tiêu khi hệ thống chậm lại.

Công thức là ước lượng cho workload ổn định và thời gian trung bình; không thay thế việc đo phân bố latency, queue và concurrency thực tế.

## 3. Closed model và open model

Cách generator tạo request ảnh hưởng lớn tới kết luận của bài test.

### 3.1. Closed model: client chờ response rồi mới gửi tiếp

Trong closed model, mỗi virtual user gửi request, chờ response hoàn tất rồi mới bắt đầu lượt tiếp theo. Khi SUT chậm, mỗi VU tự giảm tốc độ gửi request.

Ví dụ với một VU:

~~~text
Gửi request -> chờ response 200 ms -> nghĩ 100 ms -> gửi request tiếp
~~~

Ưu điểm:

- Dễ mô phỏng nhóm người dùng có hành vi chờ kết quả.
- Concurrency được điều khiển tương đối rõ bằng số VU.
- Hữu ích khi muốn xem latency dưới một mức concurrency cố định.

Giới hạn:

- Khi SUT chậm, offered load cũng giảm theo.
- Generator có thể không tiếp tục gây áp lực ở arrival rate dự kiến.
- Latency có thể trông tốt hơn mức người dùng thực sự gặp trong tình huống có arrival rate độc lập với thời gian phản hồi. Đây là một dạng vấn đề **coordinated omission**.

Các công cụ như **wrk** thường tạo tải theo kiểu closed model: mỗi connection gửi request tiếp theo sau khi request trước hoàn tất. Tùy chọn **-c** đặt số connection, không đặt một arrival rate cố định.

### 3.2. Open model: request đến theo arrival rate được định trước

Trong open model, generator lên lịch request theo tốc độ đến mục tiêu, độc lập với việc request trước đã hoàn tất hay chưa. Nếu SUT chậm, số request đang chờ hoặc concurrency cần thiết sẽ tăng.

Ví dụ:

~~~text
Mục tiêu 300 request/giây
Tại mỗi khoảng thời gian, generator tiếp tục tạo request theo lịch
Response chậm -> số request đang xử lý tăng
Không đủ VU -> iteration bị bỏ lỡ và phải ghi nhận
~~~

Open model phù hợp với workload mà traffic đến từ bên ngoài và không tự giảm chỉ vì server chậm, ví dụ API nhận request từ nhiều client độc lập.

Ưu điểm:

- Giữ được offered load gần với mục tiêu khi SUT tăng latency.
- Dễ phát hiện queue buildup và điểm quá tải.
- Phù hợp kiểm tra SLO ở một arrival rate đã cam kết.

Giới hạn:

- Cần đủ VU, CPU, memory và network ở generator.
- Nếu generator không đủ VU, lịch arrival có thể không được thực hiện.
- Phải theo dõi dropped iterations hoặc chỉ số tương đương; chỉ nhìn request rate hoàn tất là chưa đủ.

### 3.3. Chọn mô hình theo câu hỏi

| Mục tiêu | Mô hình phù hợp | Chỉ số phải xem |
|---|---|---|
| Đo latency ở concurrency cố định | Closed model | VU/connections, achieved RPS, p95/p99 |
| Kiểm tra SLO tại 300 RPS | Open model | Scheduled/achieved iterations, dropped iterations, error rate, latency |
| Tìm throughput tối đa của proxy | Tăng concurrency hoặc arrival rate theo từng bước | Throughput, latency, generator headroom và SUT utilization |
| Mô phỏng traffic có thời điểm tăng đột biến | Open model với ramp/spike | Arrival rate, queue, dropped iterations và recovery time |
| Mô phỏng người dùng đọc trang rồi nghỉ | Closed model với think time | Số VU, request mix và thời gian chờ giữa hành động |

Không có một mô hình tốt cho mọi bài test. Báo cáo cần ghi rõ mô hình đã dùng, số VU/connection, arrival rate và hành vi chờ giữa các request.

## 4. Những giới hạn thường gặp ở máy phát tải

Generator có thể trở thành bottleneck trước khi Nginx đạt giới hạn. Hãy theo dõi các nhóm tài nguyên sau.

### 4.1. CPU và runtime của công cụ

Generator tiêu thụ CPU để:

- Tạo và mã hóa HTTP request.
- Thực hiện TLS handshake và mã hóa/giải mã dữ liệu.
- Parse response và chạy assertion/check.
- Lập lịch VU, coroutine hoặc thread.
- Ghi kết quả, histogram và log.

Dấu hiệu generator bị giới hạn CPU:

- CPU generator gần 100% kéo dài.
- Achieved RPS không tăng dù tăng target load.
- Dropped iterations tăng.
- SUT còn CPU và network headroom.
- Thêm generator node làm throughput tổng tăng đáng kể.

TLS handshake mới trên mỗi connection thường tốn CPU hơn request dùng keepalive. Nếu mục tiêu là đo năng lực xử lý HTTP trên kết nối tái sử dụng, cần giữ connection reuse giống workload thật. Nếu mục tiêu là đo TLS handshake capacity, phải tạo bài test riêng có connection churn rõ ràng.

### 4.2. File descriptor

Mỗi socket mở thường tiêu thụ một file descriptor. Generator có giới hạn file descriptor ở cấp process/user hoặc container. Nếu số connection yêu cầu vượt giới hạn, công cụ có thể báo lỗi mở socket, không tạo đủ connection hoặc giảm achieved load.

Kiểm tra trên Linux:

~~~bash
ulimit -n
cat /proc/$(pgrep -n k6)/limits
~~~

Tên process trong ví dụ cần đổi theo công cụ đang chạy. ulimit -n trong shell không nhất thiết là giới hạn của service/container nếu process được khởi chạy bởi systemd hoặc runtime có giới hạn riêng.

Nếu cần tăng giới hạn, thay đổi theo chính sách host/container và kiểm tra lại giá trị thực tế của process. Không tăng không giới hạn; số descriptor lớn vẫn tiêu thụ memory kernel và tài nguyên hệ điều hành.

### 4.3. Cổng TCP tạm thời và socket state

Khi generator liên tục mở kết nối mới tới cùng một đích, nó có thể gặp giới hạn cổng nguồn tạm thời hoặc tích tụ nhiều socket ở trạng thái TIME_WAIT. NAT/conntrack giữa generator và SUT cũng có thể có bảng trạng thái hoặc giới hạn connection riêng.

Kiểm tra tổng quan:

~~~bash
ss -s
ss -tan state time-wait | wc -l
ss -tan state established | wc -l
~~~

Nếu connection churn cao, kiểm tra:

- Dải ephemeral port của hệ điều hành.
- Số socket TIME_WAIT và ESTABLISHED.
- Giới hạn NAT/conntrack.
- Keepalive có được bật và sử dụng đúng không.
- Generator có đang mở một kết nối mới cho từng request ngoài ý muốn không.

Không bật các kernel tuning tùy tiện để che giới hạn. Trước hết xác định workload có thực sự cần connection churn hay nên tái sử dụng keepalive như client thật.

### 4.4. Network bandwidth và packet rate

Generator phải truyền cả request lẫn response. Response lớn có thể làm nghẽn NIC trước khi CPU đạt giới hạn.

Ước lượng băng thông payload:

\[
Bandwidth \approx RPS \times AverageResponseBytes \times 8
\]

Ví dụ, 800 response/giây, mỗi response trung bình 250 KiB:

\[
800 \times 250 \times 1024 \times 8
\approx 1,64 \text{ Gbit/s}
\]

Đây là payload một chiều xấp xỉ, chưa tính request, Ethernet/IP/TCP/TLS overhead và retransmission. Một đường truyền 1 Gbit/s không thể tạo đủ workload này theo giả định trên.

Kiểm tra network:

~~~bash
ip -s link
sar -n DEV 1
nstat -az
~~~

sar thuộc gói sysstat và không phải host nào cũng cài. Quan sát bytes/s, packets/s, drops, errors và retransmissions ở cả generator lẫn Nginx. Một chiều network có thể bão hòa trong khi chiều kia vẫn còn headroom.

### 4.5. DNS, NAT và đường truyền

Các giới hạn ngoài generator process gồm:

- DNS resolver bị giới hạn QPS hoặc latency.
- NAT gateway hoặc conntrack table đầy.
- Firewall có giới hạn số connection hoặc packet rate.
- Load balancer phía trước Nginx có quota hoặc giới hạn connection.
- RTT cao làm tăng số connection/VU cần thiết.
- Generator và Nginx ở cùng host hoặc cùng rack làm kết quả khác client Internet.

Nếu generator gọi hostname ở mỗi request với DNS cache không phù hợp, DNS có thể thành bottleneck. Ngược lại, nếu công cụ cache DNS lâu, test có thể không phản ánh hành vi phân giải tên thật. Ghi rõ cách resolve và kiểm tra DNS query rate.

### 4.6. Memory và lưu trữ kết quả

Nhiều VU, response body lớn, TLS buffer và log chi tiết có thể làm generator tăng memory. Ghi từng response body hoặc log mỗi request có thể khiến disk I/O và CPU của generator trở thành giới hạn.

Trong bài đo throughput, chỉ giữ các check cần thiết và tổng hợp metric. Nếu cần lưu raw output, dùng định dạng có kiểm soát, dung lượng đủ và ghi nhận chi phí logging.

## 5. Những giới hạn thường gặp ở Nginx và backend

Sau khi xác nhận generator còn headroom, mới phân tích SUT.

### 5.1. Nginx worker và connection limits

Các cấu hình và giới hạn cần xem:

- **worker_processes:** số worker process.
- **worker_connections:** số connection tối đa mỗi worker có thể mở đồng thời.
- **worker_rlimit_nofile:** giới hạn file descriptor cho worker nếu được cấu hình.
- Giới hạn **LimitNOFILE** của systemd hoặc ulimit/container.
- **listen backlog** và giới hạn socket của hệ điều hành.
- **limit_conn**, **limit_req** và các chính sách bảo vệ.
- CPU, memory, NIC và file I/O của host.

worker_connections tính cả connection tới client và upstream do worker quản lý; không thể coi toàn bộ giá trị là số client đồng thời. Với reverse proxy, một request đang được proxy thường cần socket client và socket upstream. Mức tối đa lý thuyết gần đúng là worker_processes nhân worker_connections, nhưng thực tế còn bị giới hạn bởi file descriptor, socket, listener, shared resource, cấu hình và workload.

Nếu worker_connections tăng mà worker_rlimit_nofile hoặc giới hạn service không tăng tương ứng, Nginx vẫn có thể gặp lỗi mở file/socket. Không điều chỉnh chỉ dựa trên một công thức; quan sát error log và file descriptor thực tế.

### 5.2. CPU, TLS và chi phí xử lý request

Nginx có thể bị giới hạn CPU bởi:

- TLS handshake và mã hóa.
- Compression/gzip hoặc brotli nếu module tương ứng được dùng.
- Regex rewrite hoặc nhiều quy tắc location.
- Logging quá chi tiết.
- Body buffering, chuyển file lớn hoặc xử lý response.
- Số lượng kết nối và context switch.

Một bài test với TLS session reuse sẽ có chi phí khác bài test bắt tay TLS mới trên mỗi connection. Ghi rõ protocol HTTP/1.1, HTTP/2, TLS version, cipher và connection reuse để kết quả có thể so sánh.

### 5.3. Upstream và backend

Nginx có thể còn nhiều CPU nhưng request vẫn chậm vì backend:

- Hết worker/thread hoặc connection pool.
- Database query chậm.
- Queue tăng.
- CPU hoặc memory backend bão hòa.
- Dependency ngoài chậm hoặc mất kết nối.
- Backend giới hạn request rate.
- Một upstream peer nhận phần tải không cân bằng.

Theo dõi **$upstream_connect_time**, **$upstream_header_time**, **$upstream_response_time**, **$upstream_status** và **$upstream_addr** trong access log. Nếu thời gian upstream tăng trong khi thời gian xử lý tại proxy thấp, cần điều tra backend và dependency.

### 5.4. Cache thay đổi workload

Khi proxy cache bật, cùng một URL có thể được phục vụ từ cache mà không gọi backend. Vì vậy cần tách các kịch bản:

- **Cold cache:** phần lớn request cần lấy response từ origin.
- **Warm cache:** request lặp lại dùng cache.
- **Mixed workload:** tỷ lệ cacheable/non-cacheable gần với traffic thực.
- **Bypass workload:** cố ý đo route không cache hoặc request có cookie/Authorization.

Không tạo query string ngẫu nhiên cho mọi request nếu mục tiêu là warm-cache và cache key bao gồm request URI; điều đó sẽ biến mỗi request thành một key khác và tạo nhiều MISS. Ngược lại, chỉ lặp một URL duy nhất có thể phóng đại cache hit ratio so với traffic thực. Chọn URL distribution và cache state theo câu hỏi cần trả lời.

### 5.5. Rate limit và access control

Nếu Nginx dùng **limit_req** hoặc **limit_conn**, generator có thể bị giới hạn bởi chính sách trước khi đạt năng lực xử lý tối đa. Đây có thể là kết quả đúng nếu mục tiêu là kiểm thử chính sách bảo vệ, nhưng không nên nhầm với giới hạn CPU hoặc connection capacity của proxy.

Nếu nhiều generator đi qua cùng NAT, Nginx có thể nhìn thấy cùng một địa chỉ client. Với **limit_req_zone $binary_remote_addr**, toàn bộ generator có thể chia sẻ một bucket và bị rate limit như một client duy nhất. Muốn kiểm tra chính sách theo IP, cần thiết kế nguồn IP thực tế và cấu hình trusted proxy/real_ip đúng cách; không giả mạo X-Forwarded-For từ nguồn không tin cậy để né kiểm soát.

## 6. Đo cả generator và SUT trong cùng một lần chạy

Một kết luận đáng tin cậy cần có timestamp đồng bộ và dữ liệu từ cả hai phía.

### 6.1. Metric ở generator

Theo dõi:

| Metric | Điều cần quan sát |
|---|---|
| Target/arrival rate | Tốc độ request được yêu cầu |
| Achieved request rate | Tốc độ request thực sự được gửi/hoàn tất |
| Active VUs/connections | Mức concurrency thực tế |
| Dropped iterations | Số lượt đến lịch nhưng không có VU để bắt đầu |
| Request failures | Lỗi kết nối, timeout, HTTP status hoặc check |
| Latency histogram | p50, p90, p95, p99 và max |
| CPU và memory | Generator có bão hòa không |
| File descriptors | Có chạm giới hạn không |
| NIC throughput/drops | Network generator có nghẽn không |
| Socket states | TIME_WAIT, ESTABLISHED và lỗi socket |

Không chỉ nhìn summary cuối cùng. Thu thập metric theo thời gian để biết generator đã bão hòa ở phút nào và SUT bắt đầu suy giảm khi nào.

### 6.2. Metric ở Nginx

Các nguồn có thể dùng:

- **stub_status** cho active, reading, writing, waiting, accepts, handled và requests tổng.
- **NGINX Plus Monitoring API** nếu cần thống kê upstream peer hoặc cache zone chi tiết hơn.
- Access log có request time, upstream timing, status, upstream address và bytes.
- Node/container metrics cho CPU, memory, file descriptor và network.

stub_status không cung cấp latency theo route hoặc chi tiết từng upstream peer. Cần access log, application metrics hoặc NGINX Plus API phù hợp với mục tiêu.

Số **Active connections** của stub_status là số kết nối client đang hoạt động và bao gồm cả kết nối keepalive đang chờ. Nó không phải số request đang chạy, không phải tổng số socket upstream và không tương đương số VU hoặc số connection của generator. Dùng nó cùng request rate, access log, file descriptor và metric upstream để hiểu tải thực tế.

Một log format thử nghiệm:

~~~nginx
log_format load_test
    '$time_iso8601 '
    'request_id=$request_id '
    'status=$status '
    'request_time=$request_time '
    'upstream_addr=$upstream_addr '
    'upstream_status=$upstream_status '
    'upstream_connect_time=$upstream_connect_time '
    'upstream_header_time=$upstream_header_time '
    'upstream_response_time=$upstream_response_time '
    'bytes=$body_bytes_sent';

access_log /var/log/nginx/load-test.log load_test;
~~~

Log format có thể làm tăng CPU và I/O. Dùng cùng cấu hình logging trong các lần so sánh, hoặc đo riêng chi phí logging. Không ghi token, cookie hoặc dữ liệu cá nhân chỉ để phân tích load test.

### 6.3. Metric ở backend

Theo dõi:

- Request rate và concurrency theo service/route.
- CPU, memory và network.
- Queue depth, worker utilization và connection pool.
- Database query rate, latency và số connection.
- Cache hit/miss ở backend.
- Error rate và dependency timeout.

Nếu Nginx trả 504 nhưng backend CPU thấp, có thể backend đang chờ database hoặc một dependency khác. Nếu Nginx trả 502 khi generator và Nginx đều còn headroom, kiểm tra upstream connection, DNS, backend restart và port.

### 6.4. Đồng bộ thời gian

Đảm bảo generator, Nginx, backend và hệ thống metric dùng thời gian đồng bộ (NTP/chrony hoặc cơ chế tương đương). Nếu clock lệch, khó đối chiếu một đợt latency tăng với CPU, queue hoặc error log ở các host khác nhau.

Gắn run ID vào request header hoặc log field nếu cấu hình cho phép. Dùng giá trị không nhạy cảm, không tạo label cardinality cao trong Prometheus.

## 7. Dùng công cụ tạo tải đúng mục đích

### 7.1. wrk: kiểm tra throughput theo concurrency

**wrk** phù hợp để tạo tải HTTP với nhiều thread và connection, thường hữu ích khi muốn quan sát throughput và latency dưới một mức concurrency nhất định.

Ví dụ:

~~~bash
wrk -t8 -c400 -d5m --latency https://staging.example.com/
~~~

Ý nghĩa:

- **-t8:** dùng 8 thread tạo tải.
- **-c400:** duy trì mục tiêu 400 connection.
- **-d5m:** chạy trong 5 phút.
- **--latency:** hiển thị phân bố latency trong summary.

Các giá trị chỉ là ví dụ. Điều chỉnh theo CPU, file descriptor và network của generator. wrk thường hoạt động theo closed model; khi response chậm, tốc độ request trên mỗi connection cũng giảm. Không diễn giải lệnh này là “gửi cố định 400 RPS”.

Với workload có nhiều route hoặc header/body khác nhau, có thể dùng Lua script của wrk. Script cũng tiêu thụ tài nguyên generator; phải kiểm tra CPU và đảm bảo logic script không trở thành bottleneck.

### 7.2. k6: tạo arrival rate cố định

k6 hỗ trợ executor **constant-arrival-rate** để lên lịch iteration theo tốc độ cố định. Nếu một iteration gửi đúng một HTTP request, rate có thể được hiểu gần như số request được lên lịch mỗi giây.

Ví dụ script:

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    api_load: {
      executor: 'constant-arrival-rate',
      rate: 300,
      timeUnit: '1s',
      duration: '5m',
      preAllocatedVUs: 200,
      maxVUs: 600,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<300', 'p(99)<800'],
    dropped_iterations: ['count==0'],
    checks: ['rate>0.99'],
  },
};

export default function () {
  const response = http.get(__ENV.BASE_URL + '/api/catalog', {
    tags: { name: 'catalog-list' },
    timeout: '3s',
  });

  check(response, {
    'catalog returns 200': (r) => r.status === 200,
  });
}
~~~

Chạy:

~~~bash
BASE_URL=https://staging.example.com k6 run catalog-load.js
~~~

Các giá trị trong ví dụ là ngưỡng minh họa, cần thay bằng SLO và workload thực tế. **rate: 300** đặt 300 iteration/giây; do ví dụ chỉ có một request trong mỗi iteration, đó cũng là khoảng 300 request/giây được lên lịch. Nếu một iteration gửi nhiều request, iteration rate không bằng request rate.

**preAllocatedVUs** là số VU được cấp trước. **maxVUs** giới hạn số VU có thể dùng khi cần thêm concurrency. Nếu request chậm, k6 cần nhiều VU hơn để duy trì arrival rate. Nếu không đủ VU, **dropped_iterations** tăng. Đây là dấu hiệu generator không thực hiện được toàn bộ lịch tải; phải kiểm tra CPU, memory, VU và latency trước khi quy lỗi cho SUT.

Ước lượng VU cần thiết bằng Little's Law: arrival rate nhân thời gian iteration trung bình, rồi cộng headroom cho tail latency và biến động. Không đặt maxVUs quá thấp. Đồng thời, không tăng VU vô hạn vì bản thân generator có thể cạn CPU hoặc memory.

k6 cung cấp các metric như **http_req_duration**, **http_req_waiting**, **http_req_connecting**, **http_req_tls_handshaking**, **http_req_blocked**, **http_req_failed** và **dropped_iterations**. Dùng chúng để phân biệt thời gian chờ response, thiết lập TCP/TLS và thời gian bị chặn trước khi request bắt đầu.

### 7.3. Không so sánh công cụ nếu workload khác nhau

Kết quả từ wrk và k6 không thể so sánh trực tiếp nếu khác:

- Closed model/open model.
- Số connection, VU và arrival rate.
- HTTP/1.1 hay HTTP/2.
- TLS session reuse và connection keepalive.
- URL distribution, request body và response size.
- Header, authentication và cookie.
- Think time, timeout và retry.
- Cách đo latency và xử lý coordinated omission.

Khi so sánh phiên bản Nginx hoặc cấu hình, giữ nguyên generator, script, workload, network path và test duration.

## 8. Hiệu chuẩn máy phát tải trước khi đo SUT

Trước khi chạy bài test chính, cần xác nhận generator đủ năng lực.

### 8.1. Chạy baseline với tải thấp

Bắt đầu bằng mức tải thấp để xác minh:

- DNS resolve đúng.
- TLS handshake và certificate hợp lệ.
- Request đi đúng virtual host và location.
- Response status/body đúng kỳ vọng.
- Generator có thể duy trì connection reuse.
- Metric và log xuất hiện ở cả generator, Nginx và backend.

Không tăng tải khi request cơ bản đang trả sai nội dung hoặc đi nhầm backend.

### 8.2. Tăng tải trên một endpoint kiểm soát

Có thể dùng một endpoint trả response nhỏ và ổn định trong môi trường thử nghiệm để ước lượng khả năng generator. Tuy nhiên, endpoint này chỉ kiểm tra đường truyền và một phần chi phí proxy; nó không đại diện cho API thật có database, cache hoặc xử lý nghiệp vụ.

Tăng tải từng bước và quan sát CPU, memory, NIC, file descriptor, socket state cùng achieved rate. Nếu generator đạt trần trước khi SUT có dấu hiệu suy giảm, tăng tài nguyên generator hoặc phân phối tải qua nhiều máy.

### 8.3. Dùng nhiều generator khi cần

Khi một máy phát tải không đủ, có thể phân phối workload trên nhiều node. Cần:

- Dùng cùng script và version công cụ.
- Chia target rate rõ ràng giữa các node.
- Tổng hợp request rate và latency histogram đúng cách.
- Kiểm tra mỗi generator có headroom riêng.
- Xem NAT, firewall và load balancer có trở thành bottleneck chung không.
- Đồng bộ thời gian và gắn cùng run ID.

Không cộng p95 của từng node hoặc lấy trung bình các p95 để tạo p95 toàn hệ thống. Cần hợp nhất histogram/bucket hoặc dữ liệu quan sát phù hợp rồi tính percentile trên phân bố tổng.

## 9. Thiết kế workload có thể tái lập

Một bài test chỉ có thể so sánh khi các biến đầu vào được kiểm soát.

### 9.1. Ghi rõ request mix

Ví dụ workload:

| Nhóm request | Tỷ lệ | Cache policy | Response điển hình |
|---|---:|---|---|
| GET trang catalog | 50% | Cacheable | JSON 30 KiB |
| GET asset | 30% | Warm cache | JS/CSS 200 KiB |
| GET hồ sơ người dùng | 15% | Không cache hoặc theo danh tính | JSON 8 KiB |
| POST tìm kiếm | 5% | Không cache | JSON 2 KiB |

Đây chỉ là workload mẫu. Thay bằng phân bố traffic thực tế đã được ẩn dữ liệu nhạy cảm. Tỷ lệ request và kích thước response ảnh hưởng trực tiếp đến CPU, network và backend cost.

### 9.2. Kiểm soát cache state

Ghi rõ test chạy với cold cache, warm cache hay mixed cache. Nếu cache key bao gồm query string, random query parameter có thể làm tăng số cache MISS. Nếu chỉ dùng một key lặp lại, test có thể làm cache hit ratio cao hơn thực tế.

Không xóa cache production để chuẩn bị test. Dùng môi trường thử nghiệm hoặc namespace cache riêng có dữ liệu được kiểm soát.

### 9.3. Kiểm soát connection và TLS behavior

Ghi rõ:

- HTTP/1.1 hay HTTP/2.
- Keepalive có bật không.
- Số connection TCP dự kiến.
- TLS handshake có được tái sử dụng không.
- Có tạo connection mới liên tục không.
- Client có dùng compression hay không.

Một test giữ 400 keepalive connections không tương đương test tạo 400 TLS handshake mỗi giây. Hai bài test cần được đặt tên và báo cáo riêng.

### 9.4. Warm-up, steady state và cool-down

Một lượt test nên có các giai đoạn:

1. **Warm-up:** tạo kết nối, nạp cache và làm nóng runtime.
2. **Ramp-up:** tăng dần tới target load.
3. **Steady state:** duy trì target trong khoảng thời gian đủ dài để đo.
4. **Ramp-down/cool-down:** giảm tải và quan sát hệ thống phục hồi.

Không lấy vài giây đầu của cold start làm kết quả steady state. Đồng thời, không bỏ qua warm-up khi nó là một phần trải nghiệm triển khai cần đo. Báo cáo riêng startup/cold cache và steady-state nếu cả hai quan trọng.

## 10. Cách nhận diện giới hạn generator hay giới hạn SUT

Dùng dữ liệu hai phía để phân loại:

| Dấu hiệu | Generator | Nginx/SUT |
|---|---|---|
| CPU gần 100% | Có thể là bottleneck | Có thể còn dư |
| Dropped iterations tăng | Thiếu VU hoặc năng lực lập lịch | Không trực tiếp chứng minh SUT quá tải |
| File descriptor chạm giới hạn | Không tạo đủ socket | Cần kiểm tra giới hạn riêng của Nginx |
| NIC generator bão hòa | Không thể gửi/nhận thêm dữ liệu | SUT có thể còn headroom |
| Nginx CPU bão hòa, generator còn dư | Generator chưa phải giới hạn chính | Có khả năng Nginx là bottleneck |
| Backend CPU/queue tăng mạnh | Generator có thể còn khỏe | Backend là bottleneck hoặc dependency đang chậm |
| Achieved RPS không tăng khi thêm target | Kiểm tra generator trước | Nếu generator còn dư, xem Nginx/backend |
| Nhiều 499 | Generator/client có thể timeout hoặc đóng kết nối | Nginx ghi client đã đóng trước khi response hoàn tất |
| 502/504 tăng, upstream time tăng | Kiểm tra client timeout và network | Có thể upstream lỗi hoặc chậm |

### 10.1. Quy trình chẩn đoán

Khi achieved RPS thấp hơn target:

1. Kiểm tra dropped_iterations hoặc chỉ số tương đương.
2. Kiểm tra CPU, memory và VU/connections ở generator.
3. Kiểm tra file descriptor, socket state và lỗi mở kết nối.
4. Kiểm tra NIC, retransmission và network drops ở generator.
5. Kiểm tra DNS, NAT, firewall và load balancer trung gian.
6. Kiểm tra Nginx CPU, active connections, worker/file descriptor và error log.
7. Kiểm tra upstream timing, backend CPU, queue và database.
8. Tăng năng lực generator hoặc giảm một nguồn chi phí phụ nếu generator là giới hạn.
9. Chạy lại cùng workload để xác nhận kết quả thay đổi.
10. Chỉ kết luận về SUT khi generator đã chứng minh đủ headroom để duy trì target load.

### 10.2. Phân biệt error của generator và HTTP error của SUT

Không gộp mọi lỗi thành một error rate:

- **Generator/network error:** DNS failure, connection refused, socket error, TLS error trước khi nhận HTTP response, timeout ở client.
- **HTTP response error:** Nginx hoặc backend trả 4xx/5xx.
- **Check/assertion failure:** HTTP response có status thành công nhưng body hoặc nội dung không đúng mong đợi.
- **Dropped iteration:** generator không bắt đầu được iteration theo lịch.

Ví dụ, một request timeout ở client có thể làm Nginx ghi 499 nếu client đóng kết nối trước khi Nginx gửi xong response. Điều đó không giống Nginx tự trả 499 cho một lỗi ứng dụng. Cần đối chiếu log hai phía và request ID.

## 11. Xác định capacity và điểm quá tải

Capacity không phải một con số duy nhất. Nó phụ thuộc workload, latency target, error budget, cache state, protocol và cấu hình.

Một cách tìm capacity:

1. Chọn SLO, ví dụ p95 dưới 300 ms và error rate dưới 1%.
2. Chạy workload cố định với arrival rate thấp.
3. Tăng arrival rate theo từng bậc, giữ đủ lâu để có mẫu ổn định.
4. Ở mỗi bậc, xác minh generator đạt target và còn headroom.
5. Quan sát throughput hoàn tất, p95/p99, error rate, queue, CPU và upstream time.
6. Dừng khi SLO bị vi phạm kéo dài hoặc có dấu hiệu quá tải nguy hiểm.
7. Lặp lại ở mức ngay dưới điểm vi phạm để xác nhận vùng hoạt động ổn định.
8. Ghi capacity dưới dạng workload và điều kiện cụ thể, ví dụ “300 RPS, request mix X, warm cache, HTTP/1.1 keepalive, p95 220 ms”.

Không lấy mức RPS cao nhất từng đạt được làm capacity nếu error rate hoặc latency đã vượt SLO. Nên phân biệt:

- **Maximum throughput:** mức request hoàn tất cao nhất quan sát được.
- **Sustainable capacity:** mức tải duy trì được trong thời gian quy định mà vẫn đạt SLO.
- **Overload point:** mức tải tại đó latency/error/queue tăng mất kiểm soát.
- **Recovery time:** thời gian hệ thống trở lại baseline sau khi giảm tải.

### 11.1. Dấu hiệu bão hòa và queue buildup

Khi arrival rate vượt service rate, queue có xu hướng tăng. Dấu hiệu:

- p95/p99 tăng nhanh hơn p50.
- Active connections hoặc request in-flight tăng.
- Upstream response time tăng.
- Backend queue hoặc connection pool đầy.
- 502/503/504 tăng.
- CPU có thể gần 100%, hoặc vẫn thấp nếu hệ thống đang chờ I/O/dependency.
- Khi dừng tải, hệ thống mất thời gian drain queue và phục hồi.

Không phải mọi bottleneck đều thể hiện bằng CPU 100%. Một backend chờ database hoặc một network path nghẽn có thể làm latency tăng trong khi CPU thấp.

## 12. Báo cáo kết quả load test

Một báo cáo có thể tái lập nên ghi:

| Nhóm | Thông tin |
|---|---|
| SUT | Nginx version/build, cấu hình worker, upstream, cache, TLS và số replica |
| Backend | Version, số instance, CPU/memory limit, database/dependency |
| Generator | Tool/version, số node, CPU/memory, file descriptor và network |
| Workload | URL mix, method, body/response size, cache state, think time |
| Load model | Closed/open, VU/connections, target arrival rate |
| Duration | Warm-up, ramp-up, steady state, cool-down |
| Protocol | HTTP version, TLS, keepalive, compression |
| Achieved load | Request started/completed per second, concurrency, dropped iterations |
| SUT result | p50/p95/p99, error rate, CPU, memory, network, upstream timing |
| Generator result | CPU, memory, NIC, FD, socket state và errors |
| Conclusion | Bottleneck, sustainable capacity, SLO và điều kiện áp dụng |

Không lấy trung bình các percentile từ nhiều node hoặc nhiều cửa sổ rồi gọi đó là percentile tổng. Dùng histogram/bucket tổng hợp đúng cách. Ghi cả số mẫu và thời gian đo; p99 từ một số lượng request rất nhỏ có thể không ổn định.

## 13. Bài thực hành: xác định máy phát tải hay Nginx là bottleneck

**Tình huống:** Một Nginx reverse proxy nhận traffic HTTPS và chuyển tới backend API. Nhóm kiểm thử muốn xác định liệu mức 500 request/giây có thể duy trì với p95 dưới 300 ms và error rate dưới 1%.

**Thực hiện:**

1. Ghi lại Nginx version/build, worker_processes, worker_connections, file descriptor limit, TLS, keepalive, upstream và cache policy.
2. Ghi lại backend version, replica count, CPU/memory, connection pool và database.
3. Chọn request mix đại diện, ví dụ GET catalog, GET asset và GET endpoint cá nhân hóa; xác định route nào cacheable.
4. Chọn open model với constant arrival rate nếu mục tiêu là duy trì 500 request/giây độc lập với response time.
5. Chuẩn bị generator đủ CPU, memory, network, file descriptor và VU; kiểm tra DNS/TLS tới staging.
6. Chạy baseline ở 50 RPS trong 2 phút; xác nhận response đúng, log và metric được thu thập.
7. Ramp qua 100, 200, 300, 400 rồi 500 RPS; giữ mỗi mức đủ lâu để quan sát steady state.
8. Ở từng mức, ghi target rate, achieved rate, dropped iterations, p95/p99, error rate và generator CPU/NIC/FD.
9. Đồng thời thu Nginx CPU, connections, 4xx/5xx, request time, upstream time và backend CPU/queue.
10. Nếu generator CPU gần bão hòa hoặc dropped iterations tăng trong khi Nginx còn headroom, tăng tài nguyên hoặc thêm generator node rồi chạy lại.
11. Nếu generator còn headroom nhưng Nginx CPU/worker/FD hoặc backend queue bão hòa, xác định lớp giới hạn và dừng tăng tải theo ngưỡng an toàn.
12. Chạy một bài warm-cache và một bài cold-cache riêng; ghi rõ cache key distribution.
13. Giữ nguyên script, protocol và workload khi lặp lại để kiểm tra tính ổn định.
14. Kết luận mức sustainable capacity chỉ khi target load đạt được, generator còn headroom và SLO được giữ trong toàn bộ cửa sổ steady state.

Ví dụ lệnh closed-model để so sánh concurrency:

~~~bash
wrk -t8 -c200 -d5m --latency https://staging.example.com/api/catalog
~~~

Ví dụ k6 open-model cho một request mỗi iteration:

~~~javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    fixed_arrival: {
      executor: 'constant-arrival-rate',
      rate: 500,
      timeUnit: '1s',
      duration: '5m',
      preAllocatedVUs: 300,
      maxVUs: 1200,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<300'],
    dropped_iterations: ['count==0'],
    checks: ['rate>0.99'],
  },
};

export default function () {
  const response = http.get(__ENV.BASE_URL + '/api/catalog', {
    tags: { name: 'catalog-list' },
    timeout: '3s',
  });

  check(response, {
    'status is 200': (r) => r.status === 200,
  });
}
~~~

Các tham số chỉ là ví dụ. Ở mức 500 iteration/giây, số VU cần thiết phụ thuộc thời gian iteration thực tế. Nếu response mất trung bình 0,5 giây, nhu cầu trung bình xấp xỉ 250 VU theo Little's Law; cần thêm headroom cho tail latency. Theo dõi **dropped_iterations** và generator CPU để xác nhận công cụ thực sự phát đủ tải.

**Tiêu chí hoàn thành:**

- Phân biệt được target load, achieved load và SUT capacity.
- Giải thích được RPS, concurrency, connection và VU.
- Chọn được closed model hoặc open model theo mục tiêu.
- Nhận diện được CPU, file descriptor, ephemeral port và network bottleneck ở generator.
- Kiểm tra được worker_connections, file descriptor, TLS, cache và upstream ở Nginx.
- Đo đồng thời generator, Nginx và backend.
- Phân biệt generator error, HTTP error, check failure và dropped iteration.
- Xác định được sustainable capacity theo SLO thay vì chỉ lấy peak throughput.
- Viết được báo cáo có workload, protocol, load model và điều kiện tái lập.

## 14. Câu hỏi tự kiểm tra

1. Vì sao target load 500 RPS không chứng minh generator đã gửi đủ 500 RPS?
2. RPS, concurrency, TCP connection và VU khác nhau như thế nào?
3. Closed model làm offered load thay đổi ra sao khi response time tăng?
4. Khi nào nên dùng open model với constant arrival rate?
5. dropped_iterations trong k6 cho biết điều gì?
6. Vì sao cần kiểm tra CPU, file descriptor và NIC của generator?
7. Tại sao connection churn có thể gây áp lực lên ephemeral port và NAT?
8. worker_connections có phải số client tối đa cho mỗi worker không?
9. Vì sao cần tách test warm-cache và cold-cache?
10. Nhiều generator sau cùng một NAT có thể làm sai bài test limit_req theo IP như thế nào?
11. Vì sao không thể lấy trung bình p95 của nhiều generator để tạo p95 tổng?
12. Sustainable capacity khác maximum throughput như thế nào?
13. Khi Nginx CPU thấp nhưng p99 tăng, cần kiểm tra thêm những lớp nào?

Một bài load test chỉ đo đúng năng lực của Nginx khi generator thực sự tạo được workload đã định nghĩa và mọi giới hạn ở phía phát tải đều được theo dõi. Hãy ghi rõ load model, target và achieved rate, đo CPU/network/socket ở generator, đồng thời quan sát Nginx và backend. Chỉ kết luận sustainable capacity khi hệ thống đạt SLO trong workload có thể tái lập và máy phát tải vẫn còn đủ headroom.
