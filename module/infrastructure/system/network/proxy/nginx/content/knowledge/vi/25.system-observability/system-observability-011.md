# Thiết kế dashboard và ngưỡng cảnh báo dựa trên lưu lượng thực

## 1. Quan sát Nginx phải bắt đầu từ hành vi thực tế

Một dashboard hữu ích phải trả lời được những câu hỏi vận hành cụ thể:

- Người dùng có đang gửi request tới dịch vụ không?
- Lưu lượng hiện tại bình thường, tăng đột biến hay giảm bất thường?
- Tỷ lệ request thành công có giảm không?
- Người dùng đang chờ bao lâu để nhận response?
- Thời gian chậm phát sinh ở Nginx, network hay upstream backend?
- Nginx hoặc backend có gần chạm giới hạn tài nguyên không?
- Sự cố ảnh hưởng một virtual host, một route hay toàn bộ dịch vụ?
- Cần hành động nào và ai chịu trách nhiệm?

Nginx có thể phục vụ static content, reverse proxy, virtual host, WebSocket, gRPC và nhiều backend. Mỗi loại workload có hành vi khác nhau. Một API có request ngắn và đều đặn; một endpoint export có thể giữ request lâu; WebSocket có ít request handshake nhưng nhiều connection sống dài; tải file lớn có thể tiêu thụ bandwidth mà request rate thấp.

Vì vậy, không thể chọn một ngưỡng RPS hoặc số connection duy nhất cho mọi dịch vụ. Cần đo traffic thật, phân loại workload, xác định mục tiêu dịch vụ rồi mới thiết kế dashboard và cảnh báo.

~~~mermaid
flowchart TD
    T["Traffic thực"] --> M["Metrics"]
    T --> L["Access / error logs"]
    T --> R["Trace và backend telemetry"]
    M --> D["Dashboard"]
    L --> D
    R --> D
    D --> S["SLI / SLO"]
    S --> A["Alert rules"]
    A --> O["On-call / runbook"]
    O --> F["Điều tra và cải thiện"]
    F --> T
~~~

Bài học thuộc chương **Quan sát hệ thống** của mô-đun **NETWORK_PROXY_NGINX**. Mô-đun thực hành Nginx làm web server và reverse proxy với virtual host, location, upstream, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định câu hỏi vận hành và chỉ số phù hợp cho Nginx.
2. Phân biệt metric có sẵn từ stub_status với metric suy ra từ access log.
3. Đo lưu lượng thực theo thời gian, virtual host, route và status.
4. Xây dựng baseline theo giờ, ngày trong tuần và loại workload.
5. Tính request rate, error ratio, latency percentile và concurrency.
6. Thiết kế dashboard tổng quan và drill-down tới upstream.
7. Định nghĩa SLI/SLO và ngưỡng cảnh báo có căn cứ.
8. Tránh alert noise do lưu lượng thấp, health check hoặc thay đổi traffic bình thường.
9. Dùng Prometheus, Grafana và Nginx exporter trong lab.
10. Biến cảnh báo thành hành động có runbook và người nhận rõ ràng.

## 2. Mô hình quan sát: metrics, logs và traces

Ba tín hiệu quan sát bổ sung cho nhau. Không tín hiệu nào tự giải thích toàn bộ sự cố.

| Tín hiệu | Trả lời câu hỏi | Ví dụ với Nginx |
| --- | --- | --- |
| Metrics | Điều gì đang thay đổi theo thời gian? | RPS, 5xx ratio, p95 latency, active connections |
| Logs | Request hoặc sự kiện cụ thể nào xảy ra? | status 502, upstream timeout, host, URI, request ID |
| Traces | Request đã đi qua những thành phần nào và mất thời gian ở đâu? | Nginx → service API → database hoặc queue |

### 2.1. Metrics cho biết xu hướng và mức độ

Metrics thường được lưu theo chuỗi thời gian, có timestamp, tên metric và một tập label. Chúng phù hợp để:

- Vẽ traffic theo phút/giờ/ngày.
- Tính tỷ lệ lỗi.
- Theo dõi p50/p95/p99 latency.
- So sánh hiện tại với baseline.
- Phát hiện saturation hoặc capacity headroom.
- Đánh giá SLO và error budget.

Metrics nên có cardinality được kiểm soát. Không dùng raw URL, request ID, session ID, email hoặc IP làm label có vô số giá trị.

### 2.2. Logs giải thích request cụ thể

Access log giúp tìm một request có status bất thường, upstream chậm hoặc route cụ thể. Error log giúp hiểu lỗi Nginx, lỗi kết nối upstream, TLS handshake, DNS hoặc file.

Một access log hữu ích nên có các trường như:

- Timestamp.
- Virtual host.
- Route template hoặc URI đã loại query nhạy cảm.
- HTTP method và status.
- Request duration.
- Upstream address/status/response time.
- Request ID để ghép với backend.

Không nên biến mỗi request thành một metric label. Giữ chi tiết request trong log, còn metric chỉ tổng hợp theo chiều phân tích cần thiết.

### 2.3. Traces xác định vị trí tiêu tốn thời gian

Khi Nginx chuyển tiếp request tới nhiều service, trace giúp xác định thời gian nằm ở:

- Queue hoặc gateway trước Nginx.
- Xử lý tại Nginx.
- Network giữa Nginx và upstream.
- Ứng dụng backend.
- Database, cache hoặc dependency tiếp theo.

Nếu chỉ có access log, upstream response time là tín hiệu hữu ích nhưng không thay thế distributed trace khi request đi qua nhiều dependency.

### 2.4. Kết hợp tín hiệu theo một request

Ví dụ một request có request ID là mã tương quan:

1. Dashboard báo p95 upstream latency tăng.
2. Access log lọc route và upstream có thời gian cao.
3. Tìm request ID tương ứng trong backend log.
4. Mở trace để xác định service hoặc dependency chậm.
5. Đối chiếu thời điểm deploy, thay đổi traffic và saturation.

Request ID nên được Nginx tạo hoặc nhận từ một gateway đáng tin cậy theo policy đã thống nhất. Không đưa raw token hay dữ liệu cá nhân vào trace baggage hoặc label.

## 3. Chọn các chỉ số thực sự cần theo dõi

Không cần đưa mọi biến Nginx lên dashboard. Bắt đầu từ các nhóm chỉ số có thể dẫn tới hành động.

### 3.1. Traffic

| Chỉ số | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| Requests per second (RPS) | Số request mỗi giây | Nhận diện traffic tăng/giảm |
| Requests per minute | Tổng request trong một phút | So sánh theo thời gian |
| Bytes sent / received | Lượng dữ liệu truyền | Phân tích bandwidth và payload |
| Requests by virtual host | Lưu lượng theo hostname | Phát hiện một site có vấn đề |
| Requests by route | Lưu lượng theo nhóm endpoint | Phân biệt API, static, upload, export |
| Protocol distribution | HTTP/1.1, HTTP/2, HTTP/3 | Nhìn thay đổi protocol và client behavior |

RPS không phản ánh đầy đủ mức tải. Một request trả 1 KB khác với request stream file 1 GB; một API request mất 10 ms khác với request chờ backend 20 giây.

### 3.2. Availability và errors

Theo dõi số lượng và tỷ lệ response theo status:

- 2xx: request thành công theo HTTP semantics.
- 3xx: redirect; không tự động xem là lỗi.
- 4xx: request/client error; một số mã có thể cần chú ý nhưng không phải tất cả là lỗi dịch vụ.
- 5xx: server/gateway error; cần phân biệt Nginx tạo hay upstream trả.

Các status đáng chú ý:

| Status | Diễn giải thường gặp | Điều cần điều tra |
| --- | --- | --- |
| 400 | Request không hợp lệ | Client, header size, request syntax |
| 401 / 403 | Authentication/authorization | Policy hoặc thay đổi credential |
| 404 | Resource không tồn tại | Route, deploy, link hoặc crawler |
| 408 | Request timeout | Client/network/header behavior |
| 413 | Body vượt giới hạn | client_max_body_size và client behavior |
| 429 | Request bị rate/concurrency limit | limit_req, limit_conn hoặc gateway policy |
| 499 | Client đóng kết nối trước khi Nginx trả response | Client timeout, cancel, network hoặc backend chậm |
| 500 | Lỗi server hoặc ứng dụng | Error log và backend log |
| 502 | Gateway nhận response không hợp lệ hoặc không kết nối được upstream | Upstream health, protocol, reset |
| 503 | Service tạm thời không sẵn sàng | Capacity, maintenance, limit hoặc upstream |
| 504 | Gateway timeout khi chờ upstream | Backend latency, timeout và dependency |

Không gộp tất cả 4xx thành sự cố dịch vụ. Ví dụ 404 có thể là traffic bình thường từ crawler hoặc người dùng gõ sai URL; 401 có thể tăng khi token hết hạn. Xác định status nào thuộc SLI và status nào cần alert theo từng ứng dụng.

### 3.3. Latency

Theo dõi latency phân vị thay vì chỉ trung bình:

- p50: request điển hình.
- p90: phần lớn request nằm dưới mức này.
- p95: 95% request nhanh hơn hoặc bằng mức này.
- p99: tail latency, hữu ích cho trải nghiệm request chậm.

Average có thể che giấu một nhóm request rất chậm. Nếu phần lớn request mất 20 ms nhưng 5% mất 3 giây, average không diễn tả đúng trải nghiệm của nhóm bị ảnh hưởng.

Phân biệt:

- Nginx request time: tổng thời gian Nginx xử lý request từ lúc đọc request tới khi hoàn tất response.
- Upstream response time: thời gian chờ upstream theo semantics của biến Nginx; có thể có nhiều giá trị khi retry.
- Time to first byte (TTFB): phụ thuộc cách đo ở client hoặc tracing; không đồng nghĩa hoàn toàn với request_time.

Histogram cần bucket phù hợp với latency mục tiêu. Nếu bucket không đủ chi tiết quanh SLO, p95/p99 ước lượng sẽ kém chính xác.

### 3.4. Upstream health và latency

Theo dõi theo upstream/service:

- Tỷ lệ request có upstream failure.
- Số lần connect timeout hoặc response timeout.
- Upstream status distribution.
- Upstream response time p95/p99.
- Số lần retry hoặc chuyển backend.
- Tỷ lệ request không có upstream.
- Backend được chọn và mức tải tương đối nếu exporter/application cung cấp.

Nginx có thể ghi các biến như $upstream_addr, $upstream_status, $upstream_connect_time, $upstream_header_time và $upstream_response_time trong access log. Một request retry qua nhiều backend có thể tạo nhiều giá trị; pipeline phải giữ được thông tin đó thay vì ép thành một backend đơn lẻ.

### 3.5. Saturation và capacity

Saturation cho biết tài nguyên hoặc giới hạn đang gần cạn:

- Active, reading, writing, waiting connections.
- Worker connection usage.
- CPU và memory của container/pod.
- File descriptors.
- Network throughput và packet drops.
- Upstream connection pool.
- Request concurrency.
- Queue depth hoặc worker pool ở backend.

Một chỉ số connection tăng không tự động chứng minh Nginx quá tải. Cần so với worker_connections, OS file descriptor limits, upstream capacity và baseline.

### 3.6. TLS và chứng chỉ

Với virtual host HTTPS, có thể theo dõi:

- Số lần TLS handshake lỗi.
- Tỷ lệ request HTTPS so với HTTP nếu còn cả hai listener.
- Certificate expiration timestamp.
- Certificate renewal failures.
- TLS protocol/cipher distribution khi có nhu cầu vận hành.

Cảnh báo chứng chỉ nên phát trước ngày hết hạn đủ lâu để gia hạn và xử lý lỗi DNS/ACME. Không đưa private key, session ticket key hoặc secret vào dashboard/log.

## 4. Lấy dữ liệu từ Nginx

### 4.1. stub_status: số liệu kết nối cơ bản

Nginx HTTP stub_status module cung cấp trạng thái cơ bản như:

- Active connections.
- Accepted connections.
- Handled connections.
- Total requests.
- Reading: đang đọc request header.
- Writing: đang gửi response tới client.
- Waiting: keepalive connections đang chờ request tiếp theo.

Ví dụ endpoint:

~~~nginx
server {
    listen 127.0.0.1:8081;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
~~~

Trong container, có thể bind status endpoint trên network nội bộ và chỉ cho phép exporter hoặc monitoring subnet truy cập. Không public endpoint này ra Internet vì nó tiết lộ trạng thái hoạt động.

Kiểm tra binary có module hay không bằng nginx -V; module có thể cần build option tương ứng.

### 4.2. Giới hạn của stub_status

stub_status không cung cấp đầy đủ:

- Request count theo HTTP status.
- RPS theo virtual host hoặc route.
- Latency histogram.
- Upstream latency chi tiết.
- User/tenant dimensions.

Vì vậy, chỉ dùng stub_status sẽ tạo được dashboard connection cơ bản, không đủ dashboard trải nghiệm người dùng.

### 4.3. Nginx Prometheus Exporter

Nginx Prometheus Exporter có thể scrape stub_status và expose metrics cho Prometheus. Tùy phiên bản exporter, các metric thường gặp gồm:

- nginx_up.
- nginx_connections_active.
- nginx_connections_reading.
- nginx_connections_writing.
- nginx_connections_waiting.
- nginx_connections_accepted.
- nginx_connections_handled.
- nginx_http_requests_total.

Kiểm tra endpoint /metrics của exporter và tài liệu phiên bản đang dùng để xác nhận tên metric, label và semantics. Không tự giả định exporter có status code hoặc latency histogram nếu nguồn stub_status không cung cấp các dữ liệu đó.

### 4.4. Access log làm nguồn traffic metrics

Để đo status, latency, route và upstream, hãy phát access log có cấu trúc:

~~~nginx
http {
    log_format access_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"host":"$host",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":$status,'
          '"request_time":$request_time,'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_response_time":"$upstream_response_time",'
          '"bytes_sent":$bytes_sent'
        '}';

    access_log /dev/stdout access_json;
}
~~~

Collector đọc stdout, parse JSON, chuẩn hóa route và tạo metrics/histograms. Có thể dùng OpenTelemetry Collector, Fluent Bit, Vector hoặc pipeline log tương đương. Lựa chọn cụ thể phụ thuộc hạ tầng đang có.

Không dùng $request_uri hoặc raw $request làm metric label. Query string có thể chứa token và tạo cardinality không giới hạn. Không dùng request ID làm label; giữ request ID trong log/trace.

### 4.5. Metric contract cho dashboard

Các truy vấn trong bài sử dụng một metric contract minh họa do log pipeline hoặc telemetry collector tạo:

| Metric | Loại | Labels đề xuất |
| --- | --- | --- |
| nginx_http_requests_total | Counter | service, virtual_host, route, method, status |
| nginx_http_request_duration_seconds_bucket | Histogram bucket | service, virtual_host, route, le |
| nginx_upstream_requests_total | Counter | service, upstream, status |
| nginx_upstream_request_duration_seconds_bucket | Histogram bucket | service, upstream, le |
| nginx_upstream_failures_total | Counter | service, upstream, failure_class |
| nginx_connections_active | Gauge | instance |
| nginx_connections_reading | Gauge | instance |
| nginx_connections_writing | Gauge | instance |
| nginx_connections_waiting | Gauge | instance |
| nginx_worker_connections_used | Gauge | instance, worker |
| nginx_worker_connections_limit | Gauge | instance, worker |
| nginx_tls_certificate_expiry_timestamp_seconds | Gauge | service, virtual_host |

Đây là tên metric chuẩn hóa cho ví dụ dashboard; không phải tất cả đều do Nginx OSS hoặc stub_status tự xuất. Hãy map metric thực tế của exporter/collector vào contract này hoặc sửa PromQL theo tên metric hiện có.

Labels nên có tập giá trị hữu hạn. Với route, dùng route template như /users/{id} thay cho /users/928374. Nếu route template không có, dùng allowlist hoặc nhóm route như api_read, api_write, static, upload, websocket. Tránh label theo client IP, user ID, request ID, query string hoặc upstream address có cardinality biến động cao.

## 5. Xây dựng baseline từ lưu lượng thực

### 5.1. Baseline là gì?

Baseline là mô tả định lượng về hành vi bình thường của dịch vụ trong những điều kiện đã biết. Nó giúp trả lời:

- RPS bình thường trong giờ làm việc là bao nhiêu?
- Cuối tuần traffic khác ngày thường thế nào?
- P95 latency thay đổi theo giờ ra sao?
- Tỷ lệ 5xx nền có khác nhau giữa API và static content không?
- Khi có campaign hoặc batch job, traffic tăng bao nhiêu?
- Một upstream có pattern tải khác upstream còn lại không?

Baseline không phải một con số bất biến. Nó có thể thay đổi khi sản phẩm tăng trưởng, user behavior đổi, backend được nâng cấp hoặc traffic chuyển qua CDN.

### 5.2. Thu thập đủ chu kỳ traffic

Một cách thực tế:

1. Bắt đầu thu thập metrics/logs liên tục.
2. Đánh dấu thời điểm deploy, thay đổi cấu hình, campaign, batch job và sự cố.
3. Quan sát tối thiểu một tuần để thấy chu kỳ ngày làm việc/cuối tuần.
4. Nếu traffic có seasonality theo tuần, dùng khoảng 2–4 tuần để có mẫu so sánh tốt hơn.
5. Tách traffic theo virtual host, route class, method và loại workload.
6. Ghi lại khoảng thời gian có sự cố hoặc dữ liệu thiếu; không dùng chúng làm baseline bình thường.

Khoảng thời gian cần thiết phụ thuộc chu kỳ nghiệp vụ. Một dịch vụ chỉ chạy batch mỗi tháng cần baseline dài hơn một API có traffic đều hằng ngày.

### 5.3. Không lấy một ngưỡng cố định cho mọi thời điểm

Giả sử traffic của một API như sau:

| Thời điểm | RPS điển hình | P95 latency | 5xx ratio |
| --- | ---: | ---: | ---: |
| 02:00 | 8 | 90 ms | 0.02% |
| 09:00 | 120 | 140 ms | 0.03% |
| 12:00 | 65 | 130 ms | 0.02% |
| 20:00 | 180 | 170 ms | 0.04% |
| 23:00 | 25 | 110 ms | 0.02% |

Đây là số minh họa. Nếu đặt alert "RPS trên 100 là bất thường", dịch vụ sẽ báo động đúng giờ 09:00 và 20:00 dù đó là hành vi bình thường. Nếu đặt "RPS dưới 100 là bất thường", dịch vụ sẽ báo động phần lớn thời gian.

Hãy so sánh cùng giờ/cùng ngày trong tuần, hoặc dùng rolling baseline có điều chỉnh seasonality.

### 5.4. Dùng phân vị và độ phân tán

Với mỗi nhóm traffic, có thể lưu:

- Median hoặc p50 RPS.
- P90/P95 RPS theo time bucket.
- Median/p95 latency.
- Error ratio nền.
- Active request/concurrency.
- Bytes per second.
- Upstream response time.

P95 RPS theo khung giờ giúp phân biệt traffic peak bình thường với spike bất thường. Median ít bị outlier ảnh hưởng; percentile mô tả tail. Không dùng mean đơn lẻ nếu traffic có đợt burst.

### 5.5. So sánh cùng kỳ

Ví dụ PromQL so RPS hiện tại với cùng thời điểm tuần trước:

~~~promql
sum by (service, virtual_host) (
  rate(nginx_http_requests_total[5m])
)
/
clamp_min(
  sum by (service, virtual_host) (
    rate(nginx_http_requests_total[5m] offset 1w)
  ),
  0.1
)
~~~

Kết quả lớn hơn 1 nghĩa là traffic hiện tại cao hơn cùng khoảng thời gian tuần trước. Đây chỉ là một phép so sánh, không tự nó chứng minh anomaly: ngày lễ, campaign hoặc lịch deploy có thể làm traffic thay đổi có chủ đích.

### 5.6. Ước lượng concurrency bằng Little's Law

Trong một hệ thống ổn định, quan hệ gần đúng:

\[
L = \lambda W
\]

Trong đó:

- L là số request trung bình đang ở trong hệ thống (concurrency).
- λ là arrival rate, ví dụ request/giây.
- W là thời gian trung bình một request ở trong hệ thống, tính bằng giây.

Ví dụ: API nhận 200 request/giây và thời gian xử lý trung bình là 0,15 giây:

\[
L = 200 \times 0.15 = 30
\]

Có thể kỳ vọng khoảng 30 request đang xử lý tại một thời điểm nếu hệ thống ở trạng thái ổn định. Dùng latency trung bình trong công thức, không thay bằng p95. Đây là ước lượng tổng thể, không phải giới hạn connection hay capacity chính xác cho từng worker.

Nếu request time tăng gấp đôi mà RPS giữ nguyên, concurrency trung bình cũng có thể tăng gấp đôi. Đây là lý do dashboard cần cả traffic và latency.

### 5.7. Phân nhóm workload trước khi đặt baseline

Không gộp các loại request có đặc tính khác nhau:

| Workload | Đặc điểm | Chỉ số nên chú ý |
| --- | --- | --- |
| API đọc | Nhiều request ngắn | RPS, p95, 5xx |
| API ghi | Có thể phụ thuộc database/queue | p95, upstream errors, retry |
| Static content | Cache/CDN có thể chi phối | bytes, cache hit ratio, 4xx/5xx |
| Upload | Body lớn, thời gian truyền dài | bytes received, request duration, client timeout |
| Download/export | Response dài hoặc nặng | bytes sent, active requests, upstream time |
| WebSocket | Ít handshake nhưng connection sống lâu | active connections, disconnects, duration |
| gRPC | RPC status và stream duration | RPC code, latency, stream count |

Một baseline tổng có thể che giấu sự cố chỉ ảnh hưởng một nhóm route.

## 6. Định nghĩa SLI và SLO trước khi đặt cảnh báo

### 6.1. SLI là gì?

Service Level Indicator (SLI) là phép đo phản ánh một khía cạnh chất lượng dịch vụ mà người dùng trải nghiệm.

Ví dụ:

- Availability SLI: tỷ lệ request hợp lệ nhận response thành công.
- Latency SLI: tỷ lệ request hoàn tất dưới ngưỡng thời gian mục tiêu.
- Throughput SLI: số request được phục vụ trong khoảng thời gian.
- Correctness SLI: tỷ lệ response hợp lệ theo kiểm tra nghiệp vụ, thường cần metric từ application.

Nginx status code có thể làm proxy SLI, nhưng không phải lúc nào 2xx cũng đồng nghĩa nghiệp vụ thành công. Ví dụ ứng dụng có thể trả 200 kèm nội dung lỗi; cần instrumentation từ backend để đo correctness.

### 6.2. SLO là gì?

Service Level Objective (SLO) là mục tiêu định lượng cho SLI trong một cửa sổ thời gian.

Ví dụ:

- 99,9% request hợp lệ có status thành công trong 30 ngày.
- 95% API read requests hoàn tất dưới 300 ms trong 30 ngày.
- 99% request đến payment endpoint hoàn tất dưới 800 ms.

Các con số là mục tiêu minh họa. Chủ sản phẩm và đội vận hành phải chọn mục tiêu dựa trên trải nghiệm người dùng, chi phí và khả năng kỹ thuật.

### 6.3. Xác định request nào nằm trong mẫu số

Trước khi tính availability, cần quyết định:

- Có loại health check khỏi SLI không?
- Có loại request static hoặc crawler không?
- 4xx nào là lỗi do client và không tính vào lỗi dịch vụ?
- 429 do rate limiting có được tính là request thất bại đối với user?
- 499 có phản ánh client cancel hay backend chậm khiến client timeout?
- Request bị chặn ở CDN/WAF có nằm trong phạm vi SLI của Nginx không?

Một ví dụ policy:

- Mẫu số gồm request nghiệp vụ hợp lệ tới API.
- Loại synthetic health checks và static assets.
- 5xx của Nginx hoặc upstream tính là lỗi dịch vụ.
- 429 được theo dõi riêng; nếu giới hạn do capacity dịch vụ làm user không dùng được, có thể tính vào availability theo định nghĩa sản phẩm.
- 499 được theo dõi riêng, điều tra tương quan với latency và client timeout trước khi phân loại.

Điều quan trọng là định nghĩa phải nhất quán và minh bạch. Không loại một status khỏi SLI chỉ để làm đẹp số liệu.

### 6.4. Error budget

Nếu SLO availability là 99,9%, error budget là:

\[
1 - 0.999 = 0.001 = 0.1\%
\]

Trong cửa sổ 30 ngày, dịch vụ có thể có tối đa 0,1% request lỗi theo định nghĩa SLI trước khi vi phạm SLO.

Error budget giúp quyết định mức độ ưu tiên:

- Burn rate thấp: tiếp tục phát triển bình thường.
- Burn rate cao trong thời gian ngắn: điều tra và giảm rủi ro.
- Burn rate rất cao kéo dài: ưu tiên khôi phục reliability, cân nhắc dừng rollout.

### 6.5. Latency SLI cần dùng histogram

Nếu SLO là 95% request dưới 300 ms, cần histogram có bucket quanh 0,3 giây. Chỉ có average hoặc p95 được tính từ summary không thể luôn tổng hợp chính xác giữa nhiều instance.

Histogram bucket từ Nginx access log pipeline hoặc instrumentation backend cho phép tính phân vị và tỷ lệ request dưới ngưỡng. Kiểm tra bucket boundaries trước khi viết alert.

## 7. Truy vấn Prometheus cho dashboard

Các truy vấn dưới đây sử dụng metric contract ở mục 4.5. Nếu exporter hoặc collector của bạn phát tên metric khác, map lại trước khi copy.

### 7.1. RPS toàn dịch vụ

~~~promql
sum by (service, virtual_host) (
  rate(nginx_http_requests_total[5m])
)
~~~

rate tính tốc độ tăng counter trên cửa sổ 5 phút. Với dashboard cần phản ứng nhanh hơn có thể dùng cửa sổ ngắn, nhưng traffic thấp sẽ tạo đường biểu diễn nhiễu. Chọn cửa sổ dựa trên scrape interval và lưu lượng thực.

### 7.2. RPS theo route

~~~promql
sum by (service, route) (
  rate(nginx_http_requests_total[5m])
)
~~~

Chỉ giữ route template có cardinality hữu hạn. Không group by raw URI, query string, client IP hoặc request ID.

### 7.3. Tỷ lệ 5xx

~~~promql
sum by (service, virtual_host) (
  rate(nginx_http_requests_total{status=~"5.."}[5m])
)
/
clamp_min(
  sum by (service, virtual_host) (
    rate(nginx_http_requests_total[5m])
  ),
  0.001
)
~~~

Kết quả là ratio từ 0 đến 1. Nhân 100 để hiển thị phần trăm. Mẫu số rất thấp có thể khiến một request lỗi tạo ratio lớn; dashboard nên hiển thị cả request volume và alert cần guard theo traffic tối thiểu.

### 7.4. Phân bố status

~~~promql
sum by (service, virtual_host, status) (
  rate(nginx_http_requests_total[5m])
)
~~~

Dùng stacked graph hoặc table để xem status class. Không chỉ hiển thị 5xx; sự gia tăng 401, 403, 404, 413 hoặc 429 có thể cho thấy thay đổi auth, route, client behavior hoặc policy.

### 7.5. P95 request latency

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, virtual_host) (
    rate(nginx_http_request_duration_seconds_bucket[5m])
  )
)
~~~

Đây là p95 ước lượng từ histogram bucket. Nếu metric không phải histogram hoặc thiếu label le, truy vấn này không dùng được.

### 7.6. P99 theo route

~~~promql
histogram_quantile(
  0.99,
  sum by (le, service, route) (
    rate(nginx_http_request_duration_seconds_bucket[5m])
  )
)
~~~

P99 theo route có thể hữu ích cho endpoint quan trọng, nhưng cần đủ traffic để percentile có ý nghĩa. Với route ít request, xem histogram/count và trace cụ thể thay vì diễn giải p99 một cách chắc chắn.

### 7.7. Upstream p95

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service, upstream) (
    rate(nginx_upstream_request_duration_seconds_bucket[5m])
  )
)
~~~

Nếu upstream latency tăng nhưng request time tổng tăng ít, cần kiểm tra cách collector định nghĩa duration. Nếu request time và upstream time cùng tăng, backend hoặc network giữa proxy/backend có thể là nguyên nhân.

### 7.8. Active connections

~~~promql
nginx_connections_active
~~~

Tách trạng thái:

~~~promql
nginx_connections_reading
nginx_connections_writing
nginx_connections_waiting
~~~

Đây là các metric từ stub_status exporter nếu phiên bản exporter cung cấp. Active connections là trạng thái connection, không đồng nghĩa số request đang xử lý; keepalive waiting cũng có thể nằm trong active count.

### 7.9. Traffic hiện tại so với tuần trước

~~~promql
sum by (service, virtual_host) (rate(nginx_http_requests_total[5m]))
/
clamp_min(
  sum by (service, virtual_host) (rate(nginx_http_requests_total[5m] offset 1w)),
  0.1
)
~~~

Dùng panel ratio hoặc percent change. Thêm annotation cho campaign/deploy để giải thích spike có chủ đích.

### 7.10. Certificate còn bao lâu

Metric minh họa:

~~~promql
(
  nginx_tls_certificate_expiry_timestamp_seconds - time()
) / 86400
~~~

Metric expiry phải được exporter hoặc certificate monitor tạo ra. Nginx stub_status không cung cấp ngày hết hạn certificate. Chia cho 86400 để hiển thị số ngày còn lại.

## 8. Thiết kế dashboard để tìm vấn đề nhanh

Dashboard không phải bộ sưu tập tất cả metrics. Sắp xếp panel theo thứ tự từ ảnh hưởng người dùng tới nguyên nhân kỹ thuật.

### 8.1. Hàng đầu: tình trạng dịch vụ

Các panel nên có:

1. Request rate hiện tại và baseline.
2. Availability/5xx ratio.
3. P95 và p99 request latency.
4. Upstream p95 latency.
5. Active connections.
6. SLO/error budget burn.

Dùng cùng time range và cùng bộ lọc service/virtual host để các panel so sánh được với nhau.

### 8.2. Hàng hai: traffic và status

- RPS theo virtual host.
- RPS theo route group.
- Stacked status 2xx/3xx/4xx/5xx.
- Bytes sent/received per second.
- HTTP protocol distribution.
- 429/499/502/503/504 riêng nếu có ý nghĩa.

### 8.3. Hàng ba: latency và upstream

- Request latency p50/p95/p99.
- Upstream latency theo backend.
- Upstream failure rate.
- Retry/failover count.
- Top route theo p95 hoặc error ratio.
- Backend saturation nếu có metrics từ ứng dụng.

Nếu Nginx proxy tới nhiều upstream group, filter dashboard theo upstream/service. Tránh biểu đồ top N không có giới hạn hoặc có label quá nhiều.

### 8.4. Hàng bốn: Nginx và hạ tầng

- Active/reading/writing/waiting connections.
- Worker connection utilization nếu có metric phù hợp.
- CPU/memory và restart count.
- File descriptor usage.
- Network throughput/errors.
- Exporter/collector health.
- Certificate expiry.

Connection count cần đặt cạnh capacity. Không kết luận overload chỉ từ active connection cao nếu chưa biết worker count, worker_connections, FD limit và upstream connection behavior.

### 8.5. Bộ lọc và drill-down

Bộ lọc phổ biến:

- Environment: production/staging.
- Service.
- Instance/pod.
- Virtual host.
- Route group.
- Upstream.

Drill-down mẫu:

1. Chọn virtual host có 5xx tăng.
2. Lọc status 502/504.
3. Xem route nào bị ảnh hưởng.
4. Xem upstream latency/failure.
5. Mở logs theo khoảng thời gian và request ID.
6. Mở trace hoặc backend dashboard.
7. Đối chiếu deploy annotation.

### 8.6. Annotation là phần quan trọng

Đánh dấu trên dashboard:

- Deploy/release.
- Nginx config reload.
- Thay đổi upstream membership.
- Certificate renewal.
- Traffic campaign.
- Database migration.
- Incident start/end.
- Thay đổi rate limit hoặc cache policy.

Annotation giúp phân biệt thay đổi traffic tự nhiên với thay đổi do triển khai.

### 8.7. Một panel cần có context

Mỗi panel nên có:

- Tên đo lường rõ.
- Đơn vị: req/s, %, seconds, bytes/s hoặc connections.
- Label scope: service/host/route/upstream.
- Time range và aggregation window.
- Threshold/SLO nếu có.
- Link tới log, trace hoặc runbook liên quan.

Tránh panel chỉ ghi "Latency" mà không nêu p95 hay p99, hoặc panel "Errors" mà không nêu status nào được tính.

## 9. Thiết kế ngưỡng cảnh báo dựa trên traffic

### 9.1. Không copy threshold từ hệ thống khác

Một alert như "5xx trên 1%" có thể hợp lý với một API nhưng quá nhạy với một endpoint có traffic thấp hoặc không phù hợp với một dịch vụ có SLO khác.

Đặt ngưỡng theo thứ tự:

1. Xác định user journey và SLI.
2. Chọn SLO và error budget.
3. Đo baseline traffic và latency.
4. Chọn cửa sổ quan sát phù hợp.
5. Thêm minimum traffic guard.
6. Xác nhận alert có action/runbook.
7. Chạy ở warning/dry-run hoặc quan sát lịch sử trước khi paging.

### 9.2. Absolute threshold và relative threshold

**Absolute threshold** phù hợp với mục tiêu sản phẩm hoặc capacity đã biết:

- P95 API latency vượt 300 ms.
- 5xx ratio vượt 1%.
- Certificate còn dưới 14 ngày.
- Worker connection utilization vượt 80%.

**Relative threshold** so với baseline:

- RPS cao gấp 3 lần cùng giờ tuần trước.
- Error ratio tăng 5 lần so với baseline.
- P95 latency tăng gấp đôi so với median 4 tuần.

Relative threshold phát hiện anomaly nhưng có thể báo nhầm khi baseline rất thấp hoặc traffic thay đổi theo mùa. Dùng cả absolute và relative signal cùng ngữ cảnh.

### 9.3. Minimum traffic guard

Một request lỗi trong 2 request tạo error ratio 50%, nhưng không nhất thiết là sự cố diện rộng. Ngược lại, 1% lỗi trên 100.000 request/giây là lượng lỗi rất lớn.

Alert ratio nên xem thêm số request:

~~~promql
sum by (service, virtual_host) (
  rate(nginx_http_requests_total[5m])
) > 1
~~~

Con số 1 request/giây chỉ là ví dụ. Chọn guard theo baseline và mức ảnh hưởng tối thiểu có ý nghĩa. Với dịch vụ ít traffic, dùng synthetic probe hoặc kiểm tra request mẫu thay vì chỉ dựa vào tỷ lệ.

### 9.4. Dùng multi-window burn rate

Burn rate là tốc độ tiêu thụ error budget so với tốc độ cho phép.

Với SLO 99,9%, error ratio cho phép là 0,1%. Nếu error ratio thực tế là 1,44%, burn rate là:

\[
1.44\% \div 0.1\% = 14.4
\]

Có thể dùng cửa sổ ngắn và dài cùng lúc để tránh alert do spike rất ngắn hoặc bỏ lỡ sự cố kéo dài.

Ví dụ minh họa cho burn rate cao:

- 5 phút gần nhất vượt 14,4 lần budget burn.
- 1 giờ gần nhất cũng vượt 14,4 lần.
- Traffic đủ lớn để tỷ lệ có ý nghĩa.

Các ngưỡng burn rate cần được chọn theo cửa sổ SLO, thời gian phản ứng và quy ước on-call của tổ chức.

### 9.5. Chia mức cảnh báo

| Mức | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Page / critical | Người dùng bị ảnh hưởng đáng kể, cần phản ứng ngay | 5xx burn rate cao, toàn bộ upstream unavailable |
| Warning | Có dấu hiệu suy giảm cần điều tra trong giờ làm việc | P95 tăng, 429 tăng, traffic anomaly |
| Info | Thay đổi đáng chú ý nhưng chưa cần hành động ngay | Traffic peak, certificate còn 30 ngày |
| Dashboard only | Theo dõi xu hướng | Bytes, protocol distribution, connection states |

Không page cho mọi metric vượt một ngưỡng. Alert phải đại diện một vấn đề cần hành động, có owner và runbook.
## 10. Quy tắc cảnh báo Prometheus

Các rule dưới đây là ví dụ cho metric contract ở mục 4.5. Chúng cần được điều chỉnh theo SLO, traffic baseline, tên metric thực tế và routing policy của tổ chức.

### 10.1. Cảnh báo tỷ lệ 5xx tăng

~~~yaml
groups:
  - name: nginx-availability
    rules:
      - alert: NginxHigh5xxRatio
        expr: |
          (
            sum by (service, virtual_host) (
              rate(nginx_http_requests_total{status=~"5.."}[5m])
            )
            /
            clamp_min(
              sum by (service, virtual_host) (
                rate(nginx_http_requests_total[5m])
              ),
              0.001
            )
          ) > 0.02
          and on (service, virtual_host)
          sum by (service, virtual_host) (
            rate(nginx_http_requests_total[5m])
          ) > 1
        for: 10m
        labels:
          severity: warning
          team: edge
        annotations:
          summary: "Nginx 5xx ratio tăng"
          description: "5xx ratio của {{ $labels.virtual_host }} vượt 2% trong 10 phút."
          runbook_url: "https://runbooks.example.invalid/nginx/high-5xx"
~~~

Trong ví dụ, 2% và 1 request/giây là ngưỡng minh họa. Điều chỉnh theo baseline và SLO. Với traffic thấp, có thể dùng synthetic probe hoặc số lỗi tuyệt đối thay vì ratio đơn lẻ.

### 10.2. Cảnh báo p95 latency

~~~yaml
- alert: NginxHighP95Latency
  expr: |
    histogram_quantile(
      0.95,
      sum by (le, service, virtual_host) (
        rate(nginx_http_request_duration_seconds_bucket[5m])
      )
    ) > 0.8
    and on (service, virtual_host)
    sum by (service, virtual_host) (
      rate(nginx_http_requests_total[5m])
    ) > 1
  for: 10m
  labels:
    severity: warning
    team: edge
  annotations:
    summary: "Nginx p95 latency cao"
    description: "P95 của {{ $labels.virtual_host }} vượt 800 ms."
~~~

Ngưỡng 800 ms chỉ là ví dụ. Nên lấy từ latency SLO hoặc user journey. Nếu SLO là 95% request dưới 300 ms, đặt alert theo SLI đó sẽ có ý nghĩa hơn một ngưỡng chung.

### 10.3. Cảnh báo upstream failure

~~~yaml
- alert: NginxUpstreamFailures
  expr: |
    sum by (service, upstream) (
      rate(nginx_upstream_failures_total[5m])
    ) > 0.5
  for: 5m
  labels:
    severity: critical
    team: backend
  annotations:
    summary: "Upstream có lỗi liên tục"
    description: "Upstream {{ $labels.upstream }} có failure rate tăng."
~~~

Failure metric cần được định nghĩa nhất quán. Có thể phân loại connect error, timeout, invalid response hoặc upstream 5xx. Không cộng retry attempt và user request thành cùng một denominator nếu không xác định rõ semantics.

### 10.4. Cảnh báo worker connection saturation

Nếu telemetry có metric utilization đã chuẩn hóa:

~~~promql
nginx_worker_connections_used
/
clamp_min(nginx_worker_connections_limit, 1)
~~~

Có thể alert khi utilization vượt ngưỡng trong một khoảng thời gian. Hai metric này cần được exporter hoặc agent tạo đúng semantics theo worker/process. Không thay bằng phép chia đơn giản giữa stub_status active connections và worker_connections nếu chưa tính worker count, upstream sockets và file descriptor limit.

### 10.5. Cảnh báo certificate sắp hết hạn

~~~yaml
- alert: NginxCertificateExpiringSoon
  expr: |
    (nginx_tls_certificate_expiry_timestamp_seconds - time()) < 14 * 24 * 3600
  for: 30m
  labels:
    severity: warning
    team: platform
  annotations:
    summary: "TLS certificate sắp hết hạn"
    description: "Certificate cho {{ $labels.virtual_host }} còn dưới 14 ngày."
~~~

Certificate expiry metric phải đến từ certificate exporter hoặc job kiểm tra certificate. stub_status không cung cấp dữ liệu ngày hết hạn.

### 10.6. Cảnh báo exporter hoặc scrape target mất

~~~yaml
- alert: NginxExporterDown
  expr: up{job="nginx-exporter"} == 0
  for: 2m
  labels:
    severity: critical
    team: platform
  annotations:
    summary: "Không scrape được Nginx exporter"
    description: "Prometheus không scrape được exporter tại {{ $labels.instance }}."
~~~

Phân biệt exporter down với Nginx down. Exporter có thể lỗi trong khi Nginx vẫn phục vụ traffic; cần kiểm tra cả metric nginx_up nếu exporter phát metric đó.

### 10.7. Cảnh báo traffic giảm bất thường

Một rule đơn giản so với cùng thời điểm tuần trước:

~~~yaml
- alert: NginxTrafficDropped
  expr: |
    (
      sum by (service, virtual_host) (
        rate(nginx_http_requests_total[10m])
      )
      <
      0.2 *
      sum by (service, virtual_host) (
        rate(nginx_http_requests_total[10m] offset 1w)
      )
    )
    and on (service, virtual_host)
    sum by (service, virtual_host) (
      rate(nginx_http_requests_total[10m] offset 1w)
    ) > 2
  for: 15m
  labels:
    severity: warning
    team: edge
  annotations:
    summary: "Traffic giảm so với baseline tuần trước"
    description: "Kiểm tra DNS, routing, upstream, client và lịch hoạt động."
~~~

Rule chỉ hợp lý với service có lịch traffic tương đối lặp lại. Không dùng cho dịch vụ có traffic ngẫu nhiên, campaign hoặc lịch batch thay đổi mạnh. Nên kết hợp synthetic check để phát hiện service không truy cập được ngay cả khi traffic tự nhiên thấp.

### 10.8. Multi-window burn-rate alert

Với availability SLO 99,9%, error budget ratio là 0,001. Có thể tạo recording rule cho error ratio:

~~~yaml
groups:
  - name: nginx-slo-recording
    rules:
      - record: nginx:request_error_ratio:rate5m
        expr: |
          sum by (service, virtual_host) (
            rate(nginx_http_requests_total{status=~"5.."}[5m])
          )
          /
          clamp_min(
            sum by (service, virtual_host) (
              rate(nginx_http_requests_total[5m])
            ),
            0.001
          )
~~~

Ví dụ cảnh báo burn rate 14,4 lần trên cả cửa sổ 5 phút và 1 giờ:

~~~yaml
- alert: NginxSLOBurnRateFast
  expr: |
    (
      nginx:request_error_ratio:rate5m > 14.4 * 0.001
    )
    and on (service, virtual_host)
    (
      sum by (service, virtual_host) (
        rate(nginx_http_requests_total{status=~"5.."}[1h])
      )
      /
      clamp_min(
        sum by (service, virtual_host) (
          rate(nginx_http_requests_total[1h])
        ),
        0.001
      )
    ) > 14.4 * 0.001
    and on (service, virtual_host)
    sum by (service, virtual_host) (
      rate(nginx_http_requests_total[5m])
    ) > 1
  for: 2m
  labels:
    severity: critical
    team: edge
  annotations:
    summary: "Nginx đang tiêu thụ error budget quá nhanh"
    description: "Error ratio duy trì ở mức burn rate cao trên hai cửa sổ."
~~~

Công thức cần dùng đúng SLI denominator. Ví dụ trên lấy mọi status 5xx làm lỗi; nếu SLI có policy loại một số request hoặc tính 429/499 khác đi, phải điều chỉnh biểu thức. Với dịch vụ ít traffic, dùng minimum request count hoặc synthetic measurement để tránh ratio thiếu ý nghĩa.

## 11. Vận hành alert để giảm noise

### 11.1. Alert phải có owner và hành động

Một alert tốt nên trả lời:

- Dịch vụ hoặc virtual host nào bị ảnh hưởng?
- Mức độ nghiêm trọng là gì?
- Người nhận hoặc team nào chịu trách nhiệm?
- Tín hiệu nào kích hoạt alert?
- Người on-call cần kiểm tra panel/log nào trước?
- Runbook hoặc bước khôi phục ở đâu?

Một alert chỉ có nội dung "CPU high" hoặc "latency high" mà không có scope, impact và runbook thường khiến người trực mất thời gian.

### 11.2. Grouping và deduplication

Alertmanager có thể group các alert theo service, virtual_host hoặc cluster. Ví dụ, khi toàn bộ upstream của một service lỗi, nhiều route cùng báo 502; grouping giúp tránh gửi hàng trăm notification giống nhau.

Chọn group labels theo miền sự cố. Không group quá rộng đến mức gộp hai sự cố độc lập, cũng không group quá chi tiết khiến mỗi route tạo một notification riêng.

### 11.3. Inhibition và dependency

Nếu Prometheus exporter down, nhiều alert connection metrics có thể chuyển sang NoData. Có thể dùng inhibition hoặc routing để thông báo một alert gốc là scrape target unavailable và tránh hàng loạt alert phụ gây nhiễu.

Nếu toàn bộ cluster hoặc network gặp sự cố, các alert từ từng virtual host có thể là hệ quả chung. Dùng dependency và grouping để giúp on-call thấy nguyên nhân có khả năng cao trước.

### 11.4. No data khác zero

Phân biệt:

- Metric bằng 0: hệ thống đã scrape thành công và giá trị hiện tại là 0.
- Không có series: metric chưa được tạo, label không khớp, exporter không phát metric hoặc dữ liệu chưa tới.
- Scrape target down: Prometheus không lấy được dữ liệu.
- Dashboard NoData: truy vấn không trả series trong khoảng thời gian đang xem.

Không chuyển NoData thành 0 một cách máy móc. Một dashboard traffic bằng 0 có thể là service không có request hoặc pipeline telemetry đang chết. Cần panel riêng cho scrape health và telemetry freshness.

### 11.5. Kiểm thử alert trước khi paging

Trước khi bật paging:

1. Dùng lịch sử traffic để đánh giá tần suất alert.
2. Chạy rule trong môi trường staging hoặc warning.
3. Tạo tình huống test 5xx/latency trong lab.
4. Kiểm tra label và routing.
5. Xác nhận runbook link truy cập được.
6. Xác nhận alert tự resolve khi sự cố hết.
7. Ghi nhận false positive và điều chỉnh.

Không tắt alert chỉ vì nó gây phiền. Tìm nguyên nhân: threshold sai, metric sai, thiếu traffic guard, grouping chưa đúng hay service thực sự không ổn định.
## 12. Thực hành: dựng dashboard Nginx bằng Prometheus và Grafana

Lab dùng Nginx stub_status, Nginx Prometheus Exporter, Prometheus và Grafana. Nó tạo dashboard cơ bản về connection state và tổng request counter. Lab **không** tạo status breakdown hoặc latency histogram từ stub_status; phần đó cần pipeline access log ở môi trường thực tế.

### 12.1. Cấu trúc thư mục

Tạo thư mục:

~~~text
nginx-observability-lab/
  compose.yaml
  nginx.conf
  prometheus.yml
  grafana-datasources.yml
~~~

### 12.2. Cấu hình Nginx

Tạo file nginx.conf:

~~~nginx
worker_processes 1;
pid /tmp/nginx.pid;
error_log stderr warn;

events {
    worker_connections 512;
}

http {
    log_format access_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"host":"$host",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":$status,'
          '"request_time":$request_time'
        '}';

    access_log /dev/stdout access_json;

    server {
        listen 8080;
        server_name _;

        location = /nginx_status {
            stub_status;
            allow 172.30.0.3;
            deny all;
        }

        location = /healthz {
            access_log off;
            default_type text/plain;
            return 200 "ok\n";
        }

        location / {
            default_type text/plain;
            return 200 "nginx observability lab\n";
        }
    }
}
~~~

Status endpoint chỉ cho exporter có địa chỉ 172.30.0.3 truy cập trong network lab. Không publish đường dẫn /nginx_status ra host public. Kiểm tra binary có stub_status module bằng nginx -V; nếu thiếu, cần build Nginx với --with-http_stub_status_module.

### 12.3. Cấu hình Prometheus

Tạo prometheus.yml:

~~~yaml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: nginx-exporter
    static_configs:
      - targets:
          - nginx-exporter:9113
~~~

Prometheus scrape exporter mỗi 15 giây. Các truy vấn rate cần cửa sổ có đủ samples; 5 phút thường dễ quan sát hơn cửa sổ vài giây.

### 12.4. Cấu hình datasource Grafana

Tạo grafana-datasources.yml:

~~~yaml
apiVersion: 1

datasources:
  - name: Prometheus
    type: prometheus
    access: proxy
    url: http://prometheus:9090
    isDefault: true
    editable: true
~~~

Grafana và Prometheus nằm cùng Docker network nên datasource dùng service name prometheus, không dùng localhost.

### 12.5. Tạo compose.yaml

~~~yaml
services:
  nginx:
    image: nginx:stable
    container_name: nginx-observability
    ports:
      - "127.0.0.1:18080:8080"
    volumes:
      - "./nginx.conf:/etc/nginx/nginx.conf:ro"
    networks:
      monitor:
        ipv4_address: 172.30.0.2

  nginx-exporter:
    image: nginx/nginx-prometheus-exporter:1.4.2
    command:
      - "--nginx.scrape-uri=http://nginx:8080/nginx_status"
    depends_on:
      - nginx
    networks:
      monitor:
        ipv4_address: 172.30.0.3

  prometheus:
    image: prom/prometheus:v3.5.0
    container_name: prometheus-lab
    command:
      - "--config.file=/etc/prometheus/prometheus.yml"
      - "--storage.tsdb.path=/prometheus"
    ports:
      - "127.0.0.1:19090:9090"
    volumes:
      - "./prometheus.yml:/etc/prometheus/prometheus.yml:ro"
    depends_on:
      - nginx-exporter
    networks:
      monitor:
        ipv4_address: 172.30.0.4

  grafana:
    image: grafana/grafana:12.1.0
    container_name: grafana-lab
    environment:
      GF_SECURITY_ADMIN_USER: admin
      GF_SECURITY_ADMIN_PASSWORD: lab-only-change-me
    ports:
      - "127.0.0.1:13000:3000"
    volumes:
      - "./grafana-datasources.yml:/etc/grafana/provisioning/datasources/prometheus.yml:ro"
    depends_on:
      - prometheus
    networks:
      monitor:
        ipv4_address: 172.30.0.5

networks:
  monitor:
    ipam:
      config:
        - subnet: 172.30.0.0/24
~~~

Các image tag ở đây phục vụ lab minh họa. Với môi trường dùng lâu dài, pin phiên bản đã kiểm thử và cập nhật theo quy trình quản lý image. Mật khẩu Grafana là giá trị lab; thay bằng secret an toàn nếu sử dụng ngoài máy cá nhân.

### 12.6. Khởi động và kiểm tra

~~~bash
docker compose config
docker compose up -d
docker compose ps
docker compose exec nginx nginx -t
~~~

Kiểm tra Nginx:

~~~bash
curl -i http://127.0.0.1:18080/
curl -i http://127.0.0.1:18080/healthz
~~~

Endpoint status bị giới hạn theo source IP exporter; host truy cập trực tiếp sẽ bị từ chối:

~~~bash
curl -i http://127.0.0.1:18080/nginx_status
~~~

Kiểm tra Prometheus target tại:

~~~text
http://127.0.0.1:19090/targets
~~~

Target nginx-exporter cần ở trạng thái UP. Nếu DOWN, kiểm tra log exporter, địa chỉ status endpoint, Docker network và stub_status module.
### 12.7. Tạo traffic thử nghiệm

Gửi một số request:

~~~bash
for i in $(seq 1 100); do
  curl -sS -o /dev/null http://127.0.0.1:18080/
done
~~~

Gửi thêm request health:

~~~bash
for i in $(seq 1 20); do
  curl -sS -o /dev/null http://127.0.0.1:18080/healthz
done
~~~

Đợi vài chu kỳ scrape rồi mở Prometheus expression browser và thử:

~~~promql
rate(nginx_http_requests_total[5m])
~~~

~~~promql
nginx_connections_active
~~~

~~~promql
nginx_connections_reading
~~~

~~~promql
nginx_connections_writing
~~~

~~~promql
nginx_connections_waiting
~~~

Tên metric có thể khác theo exporter version. Mở endpoint metrics của exporter để xác nhận trước khi tạo panel:

~~~text
http://127.0.0.1:9113/metrics
~~~

Port exporter không được publish ra host trong Compose mẫu; có thể kiểm tra từ Prometheus target page hoặc chạy curl trong container cùng network.

### 12.8. Tạo dashboard Grafana

Mở:

~~~text
http://127.0.0.1:13000
~~~

Đăng nhập bằng user admin và password lab-only-change-me, sau đó tạo dashboard với các panel:

| Panel | PromQL |
| --- | --- |
| Total requests/s | rate(nginx_http_requests_total[5m]) |
| Active connections | nginx_connections_active |
| Reading | nginx_connections_reading |
| Writing | nginx_connections_writing |
| Waiting | nginx_connections_waiting |
| Accepted connections/s | rate(nginx_connections_accepted[5m]) |

Trong panel, chọn unit phù hợp: requests/sec hoặc connections. Dùng time range 15 phút để thấy traffic test; tăng time range nếu cần xem xu hướng dài hơn.

### 12.9. Quan sát access log

Đọc access log JSON và error log của container:

~~~bash
docker logs --tail=100 nginx-observability
~~~

Log có status, route, request time và request ID. Để tạo panel status ratio và p95 latency, đưa access log qua collector, chuẩn hóa route và xuất metric theo metric contract ở mục 4.5. Không suy ra status/latency từ stub_status.

### 12.10. Dọn dẹp

~~~bash
docker compose down
~~~

Lab dùng network riêng và chỉ publish các giao diện web trên loopback. Không chạy load test vào host public; không dùng password lab trong production.
## 13. Chẩn đoán dashboard và cảnh báo

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Dashboard không có dữ liệu | Prometheus scrape target down hoặc datasource sai | Kiểm tra /targets, Grafana datasource và exporter log |
| RPS bằng 0 nhưng site vẫn có traffic | Metric exporter chỉ có stub_status hoặc log pipeline không hoạt động | So sánh nginx_http_requests_total, access log và pipeline health |
| RPS tăng nhưng bytes thấp | Nhiều request nhỏ hoặc cache hit | Xem route/status và bytes per request |
| P95 tăng nhưng average ổn định | Tail latency tăng ở một nhóm request | Drill-down p99, route, upstream và trace |
| 5xx ratio cao do vài request | Traffic denominator quá thấp | Thêm minimum volume guard và xem số lỗi tuyệt đối |
| 499 tăng | Client timeout/cancel hoặc upstream chậm | So sánh request_time, upstream time và client timeout |
| 502/504 tăng ở một upstream | Backend/network/timeout | Lọc upstream, error log và backend metrics |
| Active connections cao nhưng latency ổn | Keepalive hoặc traffic tăng bình thường | Xem waiting, RPS, capacity và baseline |
| Alert traffic spike mỗi ngày | Ngưỡng không tính seasonality | So sánh cùng giờ/cùng weekday và dùng baseline |
| Alert không firing khi service mất traffic | Metric series biến mất hoặc không có synthetic probe | Kiểm tra scrape health, zero series và synthetic check |
| Alert lặp lại quá nhiều | Không grouping/dedup hoặc threshold quá nhạy | Kiểm tra Alertmanager labels, for và routing |
| Certificate expiry không có dữ liệu | Chưa scrape certificate exporter | Kiểm tra nguồn metric expiry |
| Route dashboard có hàng triệu series | Dùng raw URI hoặc ID làm label | Chuẩn hóa route template và giảm cardinality |
| p95 thay đổi bất thường sau deploy | Histogram bucket hoặc metric schema thay đổi | So sánh deployment, bucket boundaries và collector version |
| Nginx exporter UP nhưng Nginx metrics thiếu | Exporter không đọc được stub_status hoặc metric đổi tên | Kiểm tra nginx_up, exporter logs và /metrics |

### 13.1. Quy trình điều tra một alert 5xx

1. Xác định service, virtual host và khoảng thời gian.
2. Xem RPS để biết tỷ lệ có đủ volume hay không.
3. Xem status distribution để xác định mã lỗi.
4. Xác định route bị ảnh hưởng.
5. So sánh request latency với upstream latency.
6. Xem upstream failure count và backend health.
7. Mở access/error logs theo timestamp và request ID.
8. Kiểm tra deploy/config reload hoặc thay đổi upstream.
9. Xác định tác động người dùng và error budget burn.
10. Thực hiện runbook, ghi nhận timeline và xác nhận alert resolve.

### 13.2. Quy trình điều tra latency tăng

1. Xác nhận p95/p99 tăng trên một hay nhiều virtual host.
2. Tìm route và method bị ảnh hưởng.
3. So sánh request_time với upstream_response_time.
4. Nếu upstream time tăng, kiểm tra backend, database, queue và network.
5. Nếu request time tăng nhưng upstream time ổn, xem client upload/download, buffering, TLS hoặc network.
6. Kiểm tra connection states, CPU, memory, file descriptors.
7. So sánh traffic hiện tại với baseline và thời điểm deploy.
8. Mở trace cho request đại diện.
9. Xác định bottleneck và thực hiện thay đổi có kiểm soát.
10. Theo dõi SLI sau khôi phục.

## 14. Checklist trước khi đưa dashboard và alert vào production

### Metric quality

1. Có metrics, logs và traces phù hợp với câu hỏi vận hành.
2. Phân biệt stub_status metrics với log-derived/application metrics.
3. Metric counter có reset semantics rõ.
4. Histogram có bucket quanh latency SLO.
5. Labels có cardinality hữu hạn.
6. Route được chuẩn hóa, không chứa user ID hoặc raw query.
7. Scrape interval phù hợp với cửa sổ rate.
8. Có metric telemetry/exporter health.

### Baseline và SLO

9. Thu thập traffic qua các chu kỳ ngày/tuần phù hợp.
10. Đánh dấu deploy, campaign, batch và incident.
11. Tách API, static, upload, download, WebSocket và gRPC.
12. Định nghĩa SLI denominator rõ.
13. Quy định cách tính 4xx, 429 và 499.
14. Chọn SLO dựa trên user journey.
15. Tính error budget và burn rate.
16. So sánh traffic theo cùng thời điểm khi có seasonality.

### Dashboard

17. Hàng đầu hiển thị RPS, availability, p95/p99, upstream latency và SLO.
18. Có breakdown status, route và virtual host.
19. Có upstream health/failure và latency.
20. Có connection states và resource saturation.
21. Có filter environment/service/instance/host/route.
22. Có annotation deploy/config/certificate.
23. Panel có đơn vị, scope, legend và link drill-down.
24. Có synthetic check cho service ít traffic hoặc critical.

### Alerting

25. Alert theo SLO/baseline, không copy threshold tùy ý.
26. Có minimum traffic guard khi dùng ratio.
27. Dùng multi-window burn rate cho SLO paging khi phù hợp.
28. Có owner, severity, summary và runbook.
29. Group/deduplicate các alert cùng nguyên nhân.
30. Phân biệt zero, NoData và scrape failure.
31. Test alert trong staging trước khi paging.
32. Theo dõi false positive và điều chỉnh có kiểm soát.

## 15. Câu hỏi tự kiểm tra

**Câu 1.** Metrics, logs và traces trả lời những câu hỏi khác nhau nào?

**Câu 2.** Vì sao stub_status không đủ để tạo dashboard status code và latency?

**Câu 3.** RPS có phản ánh đầy đủ mức tải của request upload/download không?

**Câu 4.** Vì sao cần xem p95/p99 thay vì chỉ average latency?

**Câu 5.** 499 khác 502 và 504 thế nào?

**Câu 6.** Vì sao không nên gộp mọi 4xx thành lỗi dịch vụ?

**Câu 7.** Baseline nên bao phủ những chu kỳ traffic nào?

**Câu 8.** Vì sao so sánh cùng giờ tuần trước có thể hữu ích?

**Câu 9.** Little's Law mô tả quan hệ nào giữa RPS, latency và concurrency?

**Câu 10.** Vì sao phải tách baseline API, static, upload và WebSocket?

**Câu 11.** SLI và SLO khác nhau thế nào?

**Câu 12.** Vì sao phải xác định rõ request nào nằm trong mẫu số availability?

**Câu 13.** Error budget của SLO 99,9% là bao nhiêu?

**Câu 14.** Vì sao histogram cần bucket quanh latency SLO?

**Câu 15.** Metric label nào dễ gây cardinality bùng nổ?

**Câu 16.** Vì sao request ID nên ở log/trace chứ không làm metric label?

**Câu 17.** nginx_http_requests_total từ stub_status exporter cho biết điều gì và không cho biết điều gì?

**Câu 18.** Vì sao dashboard cần cả request latency và upstream latency?

**Câu 19.** Minimum traffic guard giúp tránh false positive thế nào?

**Câu 20.** Burn rate 14,4 có ý nghĩa gì khi error budget ratio là 0,1%?

**Câu 21.** Vì sao alert cần owner và runbook?

**Câu 22.** NoData khác metric bằng 0 thế nào?

**Câu 23.** Vì sao exporter UP chưa chứng minh upstream application khỏe?

**Câu 24.** Nếu active connections cao nhưng latency bình thường, cần kiểm tra gì trước khi kết luận quá tải?

**Câu 25.** Khi 5xx tăng, thứ tự drill-down hợp lý là gì?

### Đáp án tham khảo

1. Metrics cho xu hướng, logs cho sự kiện, traces cho đường đi và thời gian từng thành phần.
2. stub_status chỉ có connection state và tổng request; không có status breakdown hay latency histogram.
3. Không; payload lớn và request dài có thể tạo tải cao dù RPS thấp.
4. Average che giấu tail latency; p95/p99 cho thấy nhóm request chậm.
5. 499: client đóng; 502: bad gateway; 504: timeout khi chờ upstream.
6. Nhiều 4xx là lỗi client hoặc policy hợp lệ.
7. Ngày làm việc/cuối tuần, peak/off-peak và chu kỳ nghiệp vụ.
8. Nó kiểm soát seasonality theo ngày và giờ.
9. L = λW: concurrency trung bình bằng arrival rate nhân thời gian trung bình.
10. Vì request duration, bandwidth và connection lifetime khác nhau.
11. SLI là phép đo; SLO là mục tiêu cho phép đo trong một cửa sổ.
12. Để error ratio phản ánh đúng user journey.
13. 0,1% request lỗi theo định nghĩa SLI.
14. Bucket quanh SLO giúp ước lượng percentile chính xác hơn.
15. Raw URI/query, IP, request ID, user ID và session ID.
16. Cardinality cao; giữ ID trong log/trace.
17. Tổng request và connection state; không có status/route/latency.
18. Để phân biệt thời gian ở proxy với thời gian chờ backend.
19. Đòi hỏi đủ volume trước khi đánh giá ratio.
20. Error budget bị tiêu thụ nhanh gấp 14,4 lần tốc độ cho phép.
21. Để biết tác động, người chịu trách nhiệm và bước xử lý.
22. Zero là giá trị đo; NoData là không có series/mẫu.
23. Exporter khỏe không chứng minh upstream khỏe.
24. Kiểm tra keepalive, RPS, capacity, FD, CPU/memory và baseline.
25. Scope/volume → status → route → upstream → logs/traces → deploy/backend.
## 16. Tài liệu tham khảo

- [Nginx stub_status module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html) — trạng thái connection và request cơ bản.
- [Nginx HTTP Log module](https://nginx.org/en/docs/http/ngx_http_log_module.html) — access log và các biến ghi log.
- [Nginx Prometheus Exporter](https://github.com/nginx/nginx-prometheus-exporter) — scrape stub_status và expose Prometheus metrics.
- [Prometheus querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — time series, labels và query semantics.
- [Prometheus functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — rate, histogram_quantile và các hàm truy vấn.
- [Prometheus alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/) — recording/alerting rules.
- [Prometheus Alertmanager](https://prometheus.io/docs/alerting/latest/alertmanager/) — grouping, routing, inhibition và notification.
- [Grafana dashboards](https://grafana.com/docs/grafana/latest/dashboards/) — panel, variable, dashboard design.
- [Grafana alerting](https://grafana.com/docs/grafana/latest/alerting/) — alert rules và notification.
- [Google SRE Workbook: Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/) — burn-rate alerting và multi-window policy.

**Kết luận:** Dashboard và alert Nginx cần dựa trên traffic thật, workload, SLI/SLO và baseline theo chu kỳ. Dùng stub_status/exporter để theo dõi connection state và tổng request; dùng access log hoặc application telemetry để có status, route và latency; kết hợp logs/traces để tìm nguyên nhân. Alert tốt phải có minimum traffic guard, cửa sổ phù hợp, owner và runbook.












