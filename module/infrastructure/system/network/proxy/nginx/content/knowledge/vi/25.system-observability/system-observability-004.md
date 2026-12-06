# Theo dõi lưu lượng, độ trễ, lỗi và mức sử dụng tài nguyên

## 1. Quan sát hệ thống Nginx là gì?

Nginx thường nằm ở ranh giới giữa client và các backend. Một request có thể đi qua DNS, CDN, load balancer, Nginx, upstream application và database trước khi trả response. Khi người dùng báo website chậm hoặc API lỗi, chỉ nhìn vào CPU của máy Nginx là chưa đủ để biết nút thắt nằm ở đâu.

Quan sát hệ thống (observability) là khả năng hiểu trạng thái bên trong hệ thống từ dữ liệu mà hệ thống phát ra. Với Nginx, cần kết hợp:

- **Metrics:** số liệu định lượng theo thời gian như request rate, latency, status code, connection và CPU.
- **Logs:** bản ghi từng request và sự kiện lỗi, giúp tìm nguyên nhân của một trường hợp cụ thể.
- **Traces:** dấu vết xuyên qua nhiều dịch vụ, giúp thấy request dành thời gian ở Nginx, backend hay dependency nào.

Trong module **NETWORK_PROXY_NGINX**, observability giúp đánh giá hiệu năng virtual host, upstream, TLS, cache và các chính sách bảo vệ; phát hiện backend chậm hoặc không sẵn sàng; đồng thời cung cấp dữ liệu để đặt cảnh báo và điều tra sự cố.

**Mục tiêu học tập:** sau bài này, người học có thể chọn metrics phù hợp cho Nginx, bật và bảo vệ `stub_status`, thu thập traffic/latency/error/upstream metrics từ access log, kết nối exporter với Prometheus, theo dõi CPU/RAM/file descriptor/network, thiết kế dashboard và alert, đồng thời tránh các nhãn có cardinality cao hoặc làm lộ dữ liệu.

## 2. Ba loại tín hiệu: metrics, logs và traces

| Tín hiệu | Trả lời câu hỏi | Ví dụ trong Nginx |
| --- | --- | --- |
| Metrics | Điều gì đang thay đổi và mức độ ra sao? | Request/giây, p95 latency, 5xx rate, active connections |
| Logs | Request hoặc sự kiện cụ thể đã xảy ra thế nào? | Request ID, host, URI, status, upstream address, error message |
| Traces | Một request đi qua các service theo thứ tự nào và tốn thời gian ở đâu? | Trace từ gateway qua Nginx tới application và database |

Ba loại tín hiệu bổ sung cho nhau. Dashboard có thể báo p95 latency tăng; metrics cho biết vấn đề tập trung ở upstream; trace cho thấy một dependency chậm; log cung cấp request ID để tìm request cụ thể.

### 2.1. Bốn nhóm tín hiệu cần theo dõi

Đối với reverse proxy, nên bắt đầu từ bốn nhóm:

1. **Traffic:** số request, connection, request theo virtual host và upstream.
2. **Latency:** thời gian xử lý toàn request và thời gian chờ upstream.
3. **Errors:** status 4xx/5xx, lỗi kết nối, timeout, retry và request bị client đóng.
4. **Saturation/resources:** CPU, memory, file descriptor, socket, network và dung lượng log.

Không có một metric đơn lẻ phản ánh toàn bộ sức khỏe Nginx. Cần xem chúng cùng nhau và so sánh với baseline của chính workload.

## 3. Theo dõi lưu lượng (traffic)

### 3.1. Request rate

Request rate là số request Nginx xử lý trong một đơn vị thời gian, thường biểu diễn bằng requests per second (RPS). Có thể tính từ access log hoặc lấy từ hệ thống metrics/exporter.

Request rate giúp trả lời:

- Lưu lượng có tăng đột biến so với giờ/ngày bình thường không?
- Một virtual host hoặc route có nhận nhiều request hơn dự kiến không?
- Sau khi triển khai cache hoặc thay đổi routing, số request tới backend có giảm không?
- Một đợt retry có đang khuếch đại traffic không?

Nên xem request rate tổng và phân tách theo virtual host, upstream hoặc nhóm route có ý nghĩa. Tránh gắn URI đầy đủ làm label metric vì mỗi path/query khác nhau có thể tạo hàng triệu time series.

### 3.2. Connection metrics

Nginx có thể phục vụ nhiều request trên một connection HTTP keepalive. Vì vậy, số request không bằng số TCP connection.

Các chỉ số connection thường quan tâm:

- Active connections: số connection hiện đang được Nginx quản lý.
- Accepted connections: tổng connection đã được chấp nhận.
- Handled connections: tổng connection đã được xử lý.
- Reading: connection đang đọc request header.
- Writing: connection đang gửi response.
- Waiting: connection keepalive đang chờ request tiếp theo.

Nếu connection tăng mạnh nhưng request rate không tăng tương ứng, có thể client giữ nhiều connection mở hoặc có vấn đề timeout/keepalive. Nếu Reading tăng kéo dài, cần xem client gửi header chậm hoặc slow-client behavior. Nếu Writing cao, có thể response lớn hoặc client nhận dữ liệu chậm.

### 3.3. Traffic theo virtual host và upstream

Một Nginx instance có thể phục vụ nhiều domain. Request rate tổng không cho biết virtual host nào đang chiếm capacity.

Access log nên ghi:

- `$host` hoặc `$server_name` để phân biệt virtual host.
- `$upstream_addr` để biết backend được chọn.
- `$upstream_status` để biết status từ backend.
- `$upstream_cache_status` nếu dùng proxy cache.

Từ dữ liệu này, hệ thống log analytics có thể tổng hợp request count theo host, backend, status và cache result. Khi chuyển thành metrics, chỉ dùng tập nhãn hữu hạn đã được chuẩn hóa.

## 4. Theo dõi độ trễ (latency)

### 4.1. `$request_time`

`$request_time` đo thời gian từ khi Nginx đọc byte đầu tiên của request tới khi ghi access log sau khi gửi response. Đơn vị là giây với độ chính xác mili giây.

Đây là góc nhìn về thời gian request ở Nginx, gồm cả thời gian đọc request và gửi response. Một response lớn tới client chậm có thể làm `$request_time` tăng dù backend đã trả dữ liệu nhanh.

### 4.2. Các biến upstream timing

| Biến | Ý nghĩa |
| --- | --- |
| `$upstream_connect_time` | Thời gian thiết lập kết nối tới upstream; với HTTPS có thể bao gồm TLS handshake |
| `$upstream_header_time` | Thời gian từ lúc bắt đầu kết nối upstream tới khi nhận response header |
| `$upstream_response_time` | Thời gian từ lúc bắt đầu kết nối upstream tới khi nhận response từ upstream |

Các biến này có thể chứa nhiều giá trị khi Nginx thử nhiều upstream hoặc có internal redirect. Khi log, nên giữ dạng chuỗi; không giả định mỗi request chỉ có đúng một backend attempt.

### 4.3. Phân biệt latency Nginx và latency backend

Ví dụ:

| Quan sát | Diễn giải có thể |
| --- | --- |
| `$request_time` cao, `$upstream_response_time` thấp | Backend phản hồi nhanh nhưng client tải response chậm, hoặc Nginx mất thời gian đọc request |
| `$request_time` và `$upstream_response_time` cùng cao | Backend chậm, network tới upstream chậm hoặc Nginx phải chờ nhiều lần thử |
| `$upstream_connect_time` cao | Kết nối tới backend chậm, DNS/TCP/TLS setup hoặc backend/network đang quá tải |
| `$upstream_header_time` cao | Backend mất nhiều thời gian trước khi gửi header đầu tiên |
| `$upstream_response_time` cao nhưng header time thấp | Backend gửi header sớm nhưng stream body chậm hoặc response lớn |

Đây là chỉ dấu để khoanh vùng. Cần kết hợp error log, backend metrics và trace để kết luận nguyên nhân.

### 4.4. Dùng percentile thay cho chỉ nhìn trung bình

Latency trung bình có thể che giấu một nhóm request rất chậm. Nên theo dõi:

- p50: request điển hình ở giữa phân phối.
- p90/p95: phần đuôi chậm mà một tỷ lệ đáng kể người dùng gặp.
- p99: các request chậm nhất trong nhóm lớn.

Ví dụ p50 = 40 ms nhưng p99 = 2,5 s cho thấy phần lớn request nhanh, song vẫn có một nhóm nhỏ gặp độ trễ nghiêm trọng.

Percentile cần được tính từ histogram hoặc dữ liệu request đủ chi tiết. Không lấy trung bình các percentile từ nhiều instance để suy ra percentile toàn cụm; hãy gộp bucket/count hoặc dùng backend metrics hỗ trợ histogram.

## 5. Theo dõi lỗi (errors)

### 5.1. Tỷ lệ status code

Nên theo dõi số lượng và tỷ lệ response theo nhóm status:

- 2xx: request thành công.
- 3xx: redirect hoặc cache validation.
- 4xx: request không hợp lệ, không được xác thực/ủy quyền hoặc bị giới hạn.
- 5xx: lỗi server, upstream hoặc gateway.

Không phải mọi 4xx đều là sự cố hệ thống. 404 có thể là hành vi bình thường; 401/403 có thể phản ánh chính sách xác thực; 429 có thể là rate limit đang hoạt động. Tuy nhiên, thay đổi đột ngột trong tỷ lệ từng nhóm cần được điều tra.

### 5.2. Các status đáng chú ý ở reverse proxy

| Status | Ý nghĩa thường gặp | Điều cần đối chiếu |
| --- | --- | --- |
| 499 | Client đóng kết nối trước khi Nginx hoàn tất response (mã riêng của Nginx) | Client timeout, người dùng hủy request, response/backend quá chậm |
| 500 | Internal Server Error | Ứng dụng hoặc cấu hình xử lý request |
| 502 | Bad Gateway | Connection refused, upstream đóng kết nối, response không hợp lệ |
| 503 | Service Unavailable | Backend quá tải/không sẵn sàng, giới hạn hoặc bảo trì |
| 504 | Gateway Timeout | Nginx chờ upstream quá thời gian cấu hình |

Một status 499 không nhất thiết có nghĩa Nginx bị lỗi. Nếu client timeout sau 2 giây trong khi backend mất 5 giây, Nginx có thể ghi 499 khi client đóng socket. Cần so sánh timeout của client, proxy và backend.

### 5.3. Tỷ lệ lỗi quan trọng hơn số lỗi tuyệt đối

100 lỗi trong 1 triệu request tương đương 0,01%; 100 lỗi trong 200 request tương đương 50%. Nên theo dõi error ratio cùng request volume:

\[
\text{error ratio} =
\frac{\text{5xx responses}}{\text{all responses}}
\]

Trong thực tế, cần xác định rõ numerator/denominator, loại trừ health check hoặc traffic không thuộc user journey nếu phù hợp, và tránh chia cho 0 khi không có request.

### 5.4. Upstream failures và retries

Theo dõi:

- Số lần upstream connection fail/refused.
- Số timeout khi connect, gửi request hoặc đọc response.
- Status từ upstream so với status cuối cùng Nginx trả client.
- Số lần retry/failover và backend được chọn.

`$upstream_status` và `$upstream_addr` có thể chứa nhiều phần tử nếu Nginx thử nhiều peer. Khi phân tích log, không giả định một request chỉ có một lần thử.

## 6. Theo dõi mức sử dụng tài nguyên

Nginx có thể xử lý nhiều connection đồng thời; giới hạn thực tế thường liên quan đến CPU, memory, file descriptor, socket và network.

### 6.1. CPU

Theo dõi CPU tổng và CPU theo worker process. CPU tăng có thể do:

- TLS handshake hoặc mã hóa/giải mã HTTPS.
- Nhiều request nhỏ với rate cao.
- Regex/location phức tạp hoặc rewrite tốn chi phí.
- Logging, compression hoặc xử lý response lớn.
- Module bên thứ ba hoặc cấu hình không hiệu quả.

CPU thấp không đảm bảo hệ thống khỏe: Nginx có thể đang chờ backend hoặc bị giới hạn bởi network/file descriptor.

### 6.2. Memory

Quan sát resident memory của master/worker và xu hướng theo thời gian. Memory tăng có thể liên quan tới connection concurrency, buffers, cache, TLS sessions, module hoặc workload.

Không suy ra memory leak chỉ từ một snapshot. So sánh theo thời gian trong cùng điều kiện tải, theo dõi restart/worker respawn và phân biệt page cache của hệ điều hành với RSS của process.

### 6.3. File descriptor và giới hạn connection

Mỗi socket/file log/file tĩnh đang mở tiêu thụ file descriptor. Nếu process chạm giới hạn, Nginx có thể báo lỗi mở file hoặc accept connection.

Theo dõi:

- Số FD đang mở của master và worker.
- Giới hạn `worker_rlimit_nofile` và OS limit.
- `worker_connections` và số connection thực tế.
- Socket state như ESTABLISHED, TIME_WAIT và LISTEN.

`worker_connections` giới hạn số connection mỗi worker có thể mở, gồm cả client và upstream connection; nó không phải số request/giây. Với reverse proxy, một request thường có thể chiếm ít nhất một client connection và một upstream connection.

### 6.4. Network và disk I/O

Network throughput, retransmission, packet drop và bandwidth saturation có thể khiến latency tăng dù CPU thấp. Access log lớn có thể tạo disk I/O và làm đầy filesystem.

Nên giám sát interface throughput, packet errors/drops, filesystem usage, log write rate và dung lượng log. Nếu log được gửi qua syslog/agent, theo dõi cả queue và trạng thái collector.

### 6.5. Lệnh kiểm tra trên Linux

~~~bash
ps -o pid,ppid,%cpu,%mem,rss,stat,cmd -C nginx
ss -s
ss -tan state established
cat /proc/1234/limits
df -h
vmstat 1
~~~

Thay PID mẫu 1234 bằng PID master process đang chạy. Các lệnh chỉ là ví dụ cho Linux. PID path, quyền đọc `/proc`, tên process và công cụ sẵn có tùy bản phân phối/container. Trong container, cần phân biệt giới hạn tài nguyên của container với tài nguyên toàn host.

## 7. Nginx stub_status

### 7.1. stub_status cung cấp gì?

Module `ngx_http_stub_status_module` cung cấp trang trạng thái cơ bản:

~~~text
Active connections: 291
server accepts handled requests
 16630948 16630948 31070465
Reading: 6 Writing: 179 Waiting: 106
~~~

Ý nghĩa:

| Trường | Ý nghĩa |
| --- | --- |
| Active connections | Tổng connection đang hoạt động, bao gồm Reading, Writing và Waiting |
| accepts | Tổng connection client được chấp nhận |
| handled | Tổng connection đã được xử lý |
| requests | Tổng request client đã phục vụ |
| Reading | Connection đang đọc request header |
| Writing | Connection đang gửi response |
| Waiting | Connection keepalive đang chờ request tiếp theo |

Số request có thể lớn hơn số connection vì một connection keepalive có thể mang nhiều request. Nếu `accepts` lớn hơn `handled`, Nginx đã gặp một số giới hạn tài nguyên khi xử lý connection; hãy kiểm tra worker connections, file descriptor và error log.

Các bộ đếm `accepts`, `handled` và `requests` là số tích lũy từ khi Nginx khởi động hoặc worker được khởi tạo lại. Khi tính tốc độ, lấy chênh lệch theo thời gian hoặc dùng exporter chuyển counter thành metric; không đọc một giá trị tổng như RPS tức thời.

### 7.2. Bật endpoint nội bộ

Ví dụ cấu hình status chỉ cho phép truy cập từ loopback:

~~~nginx
server {
    listen 127.0.0.1:8081;
    server_name localhost;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
~~~

Kiểm tra từ chính máy Nginx:

~~~bash
curl http://127.0.0.1:8081/nginx_status
~~~

Nếu exporter chạy trên host khác hoặc trong container riêng, cần thiết kế allowlist/network policy để chỉ exporter được truy cập. Không public endpoint status trên Internet; trang này tiết lộ thông tin vận hành và có thể bị dùng để lập hồ sơ traffic.

### 7.3. Kiểm tra module

Module `ngx_http_stub_status_module` không được build trong mọi binary mặc định. Kiểm tra:

~~~bash
nginx -V 2>&1
~~~

Tìm `--with-http_stub_status_module`. Nếu module không có, cần dùng package/build có module phù hợp hoặc chọn nguồn metrics khác. Không thêm directive `stub_status` rồi reload khi chưa xác nhận binary hỗ trợ.

### 7.4. Giới hạn của stub_status

`stub_status` cung cấp connection counters tổng quan. Nó không cung cấp sẵn:

- Request rate và latency theo từng virtual host.
- Status code breakdown đầy đủ.
- p50/p95/p99 latency.
- Chi tiết từng upstream/backend.
- CPU, RAM, file descriptor hoặc disk usage.

Muốn có các số liệu này, cần kết hợp access log, OS metrics, exporter khác hoặc NGINX Plus API. Endpoint `stub_status` không phải health check cho backend.

## 8. Tạo metrics từ access log

### 8.1. Format log phục vụ quan sát

Có thể ghi một JSON record cho mỗi request:

~~~nginx
http {
    log_format observability escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"host":"$host",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":$status,'
          '"request_length":$request_length,'
          '"body_bytes_sent":$body_bytes_sent,'
          '"request_time":$request_time,'
          '"ssl_protocol":"$ssl_protocol",'
          '"ssl_cipher":"$ssl_cipher",'
          '"ssl_session_reused":"$ssl_session_reused",'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_connect_time":"$upstream_connect_time",'
          '"upstream_header_time":"$upstream_header_time",'
          '"upstream_response_time":"$upstream_response_time",'
          '"cache_status":"$upstream_cache_status"'
        '}';

    access_log /var/log/nginx/observability.json observability;
}
~~~

Format này có dữ liệu để tổng hợp traffic, status, byte request/response, latency, thông tin TLS, upstream và cache. Các trường TLS có thể rỗng với request HTTP không mã hóa. Nếu URI có thể chứa dữ liệu nhạy cảm, chỉ ghi `$uri` như ví dụ và không thêm `$request_uri` hoặc query string nếu chưa có chính sách redaction.

### 8.2. Từ log thành metrics

Một log collector có thể đọc JSON và tổng hợp:

- Request count theo virtual host và status class.
- 5xx ratio theo host hoặc route group.
- Histogram của `request_time`.
- Histogram của `upstream_response_time`.
- Số lần upstream timeout/fail theo backend.
- Tỷ lệ cache HIT/MISS/BYPASS.

Log là dữ liệu theo từng request; metrics là dữ liệu đã tổng hợp theo chu kỳ. Chuyển log thành metrics giúp dashboard nhẹ hơn, nhưng cần đặt quy tắc aggregation và retention rõ ràng. Log-derived metrics thường có độ trễ ingest/aggregation, vì vậy không thay thế hoàn toàn metrics trực tiếp cho cảnh báo cần phản ứng rất nhanh.

### 8.3. Tránh cardinality cao

Không dùng các giá trị thay đổi gần như mỗi request làm metric label:

- Request ID.
- IP client đầy đủ.
- URI có ID tài nguyên hoặc query string.
- User ID, session ID, token hoặc API key.
- Error message tự do.

Các nhãn này có thể tạo số lượng time series rất lớn, làm tăng memory và chi phí truy vấn của Prometheus/TSDB. Dùng nhãn hữu hạn như `host_group`, `route_group`, `method`, `status_class`, `upstream_pool` hoặc `cache_status`. Giữ request ID và URI chi tiết trong logs/traces để drill down.

## 9. Thu thập metrics bằng Prometheus exporter

### 9.1. Nginx Prometheus Exporter với stub_status

Với Nginx Open Source, cách phổ biến để đưa các counters cơ bản vào Prometheus là chạy exporter đọc endpoint `stub_status`. Exporter chuyển output dạng text của Nginx thành metrics mà Prometheus scrape được.

Luồng dữ liệu:

~~~mermaid
flowchart LR
    N["Nginx stub_status"] --> E["Nginx Prometheus Exporter"]
    E --> P["Prometheus"]
    P --> G["Grafana dashboard / alerts"]
    N --> L["Access log JSON"]
    L --> C["Log collector"]
    C --> P
    H["Node Exporter / host metrics"] --> P
~~~

Ví dụ chạy exporter trên cùng host:

~~~bash
nginx-prometheus-exporter \
  --nginx.scrape-uri=http://127.0.0.1:8081/nginx_status \
  --web.listen-address=127.0.0.1:9113
~~~

Tham số có thể khác giữa các phiên bản exporter. Kiểm tra `--help` của binary đang cài và chọn đúng URI status. Ở ví dụ này exporter chỉ listen loopback; nếu Prometheus chạy trên host khác, cần mở listener trên interface nội bộ và giới hạn bằng firewall/network policy.

Prometheus scrape endpoint exporter:

~~~yaml
scrape_configs:
  - job_name: nginx
    static_configs:
      - targets:
          - 127.0.0.1:9113
~~~

Prometheus thường chạy độc lập với Nginx; địa chỉ target phải là địa chỉ exporter mà Prometheus thực sự truy cập được. Trong Docker/Kubernetes, dùng DNS service/container network thay cho loopback nếu hai process ở container khác nhau.

### 9.2. Exporter không tự cung cấp mọi metric

Exporter đọc `stub_status` chỉ có thể xuất các counters mà endpoint này cung cấp. Nó không tự biết p95 latency, status breakdown theo vhost hay CPU/RAM.

Để có dashboard đầy đủ, kết hợp:

- Nginx exporter cho active/accepted/handled connections và request counter.
- Log pipeline để tổng hợp status, latency và cache metrics.
- Node Exporter hoặc agent hệ điều hành cho CPU, memory, disk, network và file descriptor.
- Container/Kubernetes metrics nếu Nginx chạy trong container hoặc pod.

### 9.3. NGINX Plus API

NGINX Plus cung cấp API trạng thái động với metrics chi tiết hơn về server zones, upstream groups, peers, cache zones và các thành phần khác. Khả năng và schema phụ thuộc phiên bản NGINX Plus.

Ví dụ cấu hình API chỉ mở trong mạng nội bộ:

~~~nginx
server {
    listen 127.0.0.1:8082;

    location /api/ {
        api;
        allow 127.0.0.1;
        deny all;
    }
}
~~~

API động là tính năng của NGINX Plus. Không đưa directive `api` vào Nginx Open Source và kỳ vọng nó hoạt động. Nếu triển khai Plus, dùng exporter tương thích với phiên bản API và bảo vệ endpoint như một giao diện quản trị.

### 9.4. Bảo vệ endpoint metrics

- Không public `stub_status`, NGINX Plus API hoặc exporter endpoint ra Internet.
- Chỉ cho phép Prometheus/agent trong mạng giám sát truy cập.
- Dùng firewall, security group hoặc network policy để giới hạn nguồn.
- Nếu scrape qua mạng không tin cậy, dùng TLS và cơ chế xác thực phù hợp.
- Không trả status page trên virtual host công khai chỉ vì tiện cấu hình.

## 10. Metrics của hệ điều hành và container

Nginx exporter không thay thế giám sát máy chủ. Cần quan sát cả môi trường mà Nginx đang chạy.

### 10.1. Host metrics

Node Exporter hoặc agent tương đương có thể cung cấp:

- CPU utilization, load average và context switch.
- Memory available, swap và page fault.
- Filesystem usage, inode và disk I/O.
- Network bytes, packets, errors và drops.
- File descriptor và process metrics (tùy exporter/collector).

Đối chiếu host metrics với Nginx metrics để phân biệt Nginx bận xử lý request hay host bị tranh chấp tài nguyên với process khác.

### 10.2. Container và Kubernetes

Nếu Nginx chạy trong container, theo dõi:

- CPU/memory limit và mức sử dụng so với limit.
- Container restart, OOMKilled và exit code.
- Network throughput/drop ở interface container.
- Pod readiness/liveness và số replica.
- Scheduling, node pressure và resource throttling.

CPU của host có thể còn dư nhưng container đã bị giới hạn CPU quota. Memory của process cần so với cgroup/container limit, không chỉ so với tổng RAM máy.

### 10.3. File descriptor và worker capacity

Theo dõi tỷ lệ FD đang dùng so với soft/hard limit, không chỉ đếm tuyệt đối. Nếu Nginx có nhiều worker, kiểm tra worker có mức sử dụng lệch nhau không và đối chiếu với `worker_connections`.

Khi số connection tiến sát capacity, hãy kiểm tra cả client connection, upstream connection, keepalive pool, file cache và log file. Tăng giới hạn mà không kiểm tra OS limits hoặc backend capacity có thể chỉ chuyển điểm nghẽn sang nơi khác.

## 11. Dashboard và cảnh báo

### 11.1. Dashboard tối thiểu

Một dashboard Nginx có thể chia thành các hàng:

| Hàng | Panel | Mục đích |
| --- | --- | --- |
| Traffic | Requests/s, active connections, requests theo host | Nhìn tải tổng và phân bố |
| Latency | p50/p95/p99 request time và upstream time | Phát hiện độ trễ tăng |
| Errors | 4xx/5xx rate, 502/503/504, 499 | Phân biệt lỗi client và gateway |
| Upstream | Request theo peer, connect time, failure/retry | Tìm backend chậm hoặc lỗi |
| Cache | HIT/MISS/BYPASS ratio và bytes saved nếu có | Đánh giá hiệu quả cache |
| Resources | CPU, memory, FD, network, disk | Phát hiện saturation |
| Availability | Probe kết quả, health state và replica | Theo dõi khả năng phục vụ |

Nên có bộ lọc theo environment, instance, virtual host và upstream pool. Dùng dashboard tổng quan để phát hiện bất thường, sau đó drill down vào logs/traces.

### 11.2. Alert theo SLI/SLO

Không đặt alert chỉ vì một metric vượt một con số tùy ý. Xác định SLI (chỉ số phản ánh trải nghiệm) và SLO (mục tiêu dịch vụ), ví dụ:

- Tỷ lệ request thành công trong cửa sổ 5 phút và 1 giờ.
- p95/p99 latency của các route quan trọng.
- Tỷ lệ 5xx theo host hoặc upstream pool.
- Availability của endpoint public và backend health.
- Mức sử dụng FD/connection so với capacity.

Alert nên gắn với ảnh hưởng người dùng và đủ bền để tránh cảnh báo giả do một spike rất ngắn. Có thể dùng multi-window burn-rate alert cho error budget của SLO nếu hệ thống có dữ liệu và quy trình phù hợp.

### 11.3. Ví dụ nhóm cảnh báo

| Cảnh báo | Điều kiện minh họa | Phản ứng ban đầu |
| --- | --- | --- |
| 5xx tăng | 5xx ratio vượt ngưỡng SLO trong vài cửa sổ | Kiểm tra status, upstream và deploy gần nhất |
| Latency tăng | p95/p99 vượt mục tiêu | So sánh request time và upstream timings |
| Upstream unavailable | Nhiều connection failure/504 tới cùng pool | Kiểm tra backend, DNS, network và health |
| Connection saturation | Active connections/worker capacity tiến sát giới hạn | Kiểm tra traffic, keepalive, FD và worker limits |
| Host saturation | CPU, memory, disk hoặc network vượt ngưỡng vận hành | Xác định resource gây nghẽn và tải cạnh tranh |
| Log pipeline lag | Collector queue/backlog tăng hoặc ingest ngừng | Kiểm tra agent, network, disk và downstream storage |

Các ngưỡng trong production phải được hiệu chỉnh bằng baseline, load test và SLO thực tế. Không dùng bảng minh họa làm ngưỡng mặc định cho mọi hệ thống.

## 12. Health check và availability

### 12.1. Phân biệt Nginx còn sống và backend sẵn sàng

Một endpoint `stub_status` trả 200 chỉ cho biết Nginx đang phục vụ trang trạng thái. Nó không chứng minh application backend, database hoặc dịch vụ phụ thuộc đều khỏe.

Nên phân biệt:

- **Process/liveness:** Nginx process còn chạy và event loop có phản hồi không?
- **Readiness:** Nginx có thể nhận traffic và chuyển request tới dependency cần thiết không?
- **Synthetic availability:** một probe bên ngoài thực hiện user journey hoặc request đại diện có thành công không?
- **Backend health:** từng upstream peer có khả năng phục vụ request không?

Không dùng một probe đơn giản thay cho tất cả các khái niệm này. Nếu readiness phụ thuộc backend, hãy xác định rõ backend nào là dependency bắt buộc và tránh tạo vòng lặp health check.

### 12.2. Passive health checks trong Nginx Open Source

Nginx Open Source có thể đánh giá peer dựa trên lỗi request thực tế bằng các tham số upstream như `max_fails` và `fail_timeout`:

~~~nginx
upstream app_backend {
    server 10.0.0.11:8080 max_fails=3 fail_timeout=30s;
    server 10.0.0.12:8080 max_fails=3 fail_timeout=30s;
}
~~~

Đây là passive health checking: Nginx chỉ nhận ra peer có vấn đề khi request thật gặp lỗi được tính là unsuccessful attempt theo chính sách retry, chẳng hạn các điều kiện trong `proxy_next_upstream`. Không có probe độc lập gửi định kỳ để kiểm tra peer.

Hành vi phụ thuộc loại upstream, cấu hình peer và phiên bản. Nếu upstream group chỉ có một server, `max_fails` và `fail_timeout` bị bỏ qua; peer đó không bị đánh dấu unavailable theo cơ chế này. Kiểm tra tài liệu upstream module của phiên bản đang dùng.

### 12.3. Active health checks

NGINX Plus hỗ trợ active health checks với directive `health_check` trong cấu hình phù hợp. Nginx chủ động gửi probe tới peer theo chu kỳ và có thể đánh dấu peer unhealthy trước khi user request tiếp theo được gửi tới đó.

Tính năng này thuộc NGINX Plus; không thêm `health_check` vào Nginx Open Source. Với Open Source, có thể dùng blackbox probe, orchestrator, service discovery hoặc công cụ bên ngoài để kiểm tra backend và cập nhật routing theo kiến trúc triển khai.

### 12.4. Tránh tạo tải từ health check

- Dùng endpoint nhẹ, không chạy truy vấn database nặng mỗi lần probe.
- Chọn interval/timeout hợp lý và tránh tất cả node probe đồng bộ.
- Không ghi mọi health check vào access log nếu không cần, nhưng giữ metrics riêng để biết probe có chạy.
- Phân biệt lỗi probe đơn lẻ với tình trạng kéo dài; dùng threshold và hysteresis để tránh flapping.
- Không cho endpoint health trả thông tin nội bộ hoặc secret.

## 13. Quy trình chẩn đoán theo tín hiệu

### 13.1. Khi request rate tăng đột biến

1. Xác định traffic tăng ở toàn instance hay chỉ một virtual host/route.
2. So sánh active connections, request rate và upstream request rate.
3. Kiểm tra cache HIT/MISS để biết request có dồn xuống backend không.
4. Kiểm tra 429, retry và user agent/IP pattern trong logs.
5. Đối chiếu CPU, network, FD và backend capacity.

Nếu request rate tăng nhưng backend traffic không tăng tương ứng, cache có thể đang hấp thụ một phần tải. Nếu cả request rate và upstream rate cùng tăng, cần xem backend scaling và rate limiting.

### 13.2. Khi latency tăng nhưng CPU Nginx thấp

1. So sánh `$request_time` với `$upstream_connect_time`, `$upstream_header_time` và `$upstream_response_time`.
2. Kiểm tra upstream connection errors, DNS, TCP retransmission và network path.
3. Kiểm tra backend CPU, thread pool, database latency và dependency.
4. Xem client disconnect/499 để đối chiếu timeout phía client.
5. Dùng request ID/trace để tìm request cụ thể.

CPU Nginx thấp trong trường hợp này thường cho thấy Nginx đang chờ I/O hoặc backend, nhưng vẫn cần bằng chứng từ upstream và host metrics.

### 13.3. Khi 502/503/504 tăng

- 502: kiểm tra connection refused/reset, upstream response không hợp lệ và backend restart.
- 503: kiểm tra backend capacity, maintenance, circuit breaker hoặc request bị từ chối.
- 504: phân biệt connect timeout, send timeout và read timeout; so sánh với backend processing time.

Kiểm tra `$upstream_status`, `$upstream_addr`, upstream timings và error log. Nếu Nginx retry qua nhiều peer, log có thể chứa nhiều giá trị; cần xác định peer nào fail trước và peer nào trả response cuối.

### 13.4. Khi active connections tiến sát giới hạn

Kiểm tra `worker_connections`, số worker, file descriptor limit, client keepalive timeout, upstream keepalive pool và số socket đang mở. Đừng chỉ tăng `worker_connections`: OS file descriptor limit và capacity backend cũng phải đủ.

### 13.5. Khi metrics không cập nhật

1. Kiểm tra Nginx status endpoint bằng curl từ đúng host/network.
2. Kiểm tra exporter có scrape thành công và endpoint exporter có trả metrics.
3. Kiểm tra Prometheus target state, scrape interval và scrape error.
4. Kiểm tra firewall, DNS/service discovery và TLS/auth nếu có.
5. Kiểm tra timestamp, clock skew và collector queue.

Nếu `stub_status` vẫn trả dữ liệu nhưng Prometheus không có sample mới, lỗi có thể nằm ở exporter hoặc scrape pipeline chứ không phải Nginx.

## 14. Thực hành lab: quan sát Nginx bằng stub_status và access log

### 14.1. Chuẩn bị endpoint trạng thái

Thêm server nội bộ vào cấu hình lab:

~~~nginx
server {
    listen 127.0.0.1:8081;
    server_name localhost;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
~~~

Kiểm tra cú pháp và reload:

~~~bash
nginx -t
nginx -s reload
curl http://127.0.0.1:8081/nginx_status
~~~

Nếu `nginx -t` báo directive không hợp lệ, kiểm tra binary có module stub status và kiểm tra context của cấu hình.

### 14.2. Gửi traffic thử nghiệm

Gửi một số request tới virtual host lab:

~~~bash
for i in $(seq 1 20); do
    curl -sS -o /dev/null http://127.0.0.1:8080/
done
~~~

Đọc lại status endpoint và quan sát counters `accepts`, `handled`, `requests`. Gửi nhiều request trên một connection keepalive và so sánh số request với số connection để thấy hai đại lượng không giống nhau.

### 14.3. Ghi và tổng hợp latency

Bật JSON access log ở phần 8, gửi request có response nhanh và request tới backend lab có độ trễ khác nhau. Dùng `jq` để xem các trường:

~~~bash
jq '{host, method, status, request_time,
     upstream_addr, upstream_status,
     upstream_connect_time, upstream_header_time,
     upstream_response_time}' \
    /var/log/nginx/observability.json
~~~

So sánh request time với upstream response time. Nếu backend không được gọi, các trường upstream có thể là dấu gạch ngang hoặc rỗng tùy biến và ngữ cảnh.

### 14.4. Thử exporter và Prometheus

Chạy Nginx Prometheus Exporter với scrape URI trỏ tới endpoint status. Sau đó kiểm tra endpoint exporter:

~~~bash
curl http://127.0.0.1:9113/metrics
~~~

Xác nhận các connection/request counters xuất hiện. Cấu hình Prometheus scrape exporter và kiểm tra target chuyển sang trạng thái UP. Nếu chạy Prometheus ở container khác, thay địa chỉ loopback bằng tên service/địa chỉ có thể định tuyến trong mạng container.

### 14.5. Thử chẩn đoán lỗi

Tạm dừng backend lab hoặc trỏ một route tới port không có service lắng nghe. Gửi request và quan sát:

- Status cuối cùng client nhận.
- `$upstream_status` và `$upstream_addr`.
- Error log Nginx.
- Request time và upstream connect time.

Khôi phục backend/cấu hình lab sau khi hoàn tất. Không tạo lỗi có chủ đích trên production.

## 15. Thiết kế metric và dashboard có ý nghĩa

### 15.1. Chọn nhãn theo câu hỏi vận hành

Mỗi label cần trả lời một câu hỏi cụ thể:

| Label | Câu hỏi |
| --- | --- |
| `environment` | Lỗi xuất hiện ở staging hay production? |
| `instance` | Nginx node nào bị ảnh hưởng? |
| `virtual_host` | Domain nào đang có vấn đề? |
| `upstream_pool` | Backend pool nào chậm hoặc lỗi? |
| `method` | Request GET hay POST bị ảnh hưởng? |
| `status_class` | Tỷ lệ lỗi 4xx hay 5xx tăng? |
| `cache_status` | Cache đang HIT hay MISS? |

Giữ tập giá trị của label nhỏ và ổn định. Nếu mỗi request tạo một label mới, TSDB sẽ phải lưu quá nhiều time series.

### 15.2. Histogram latency

Nếu log pipeline hoặc application instrumentation có thể tạo histogram, chọn bucket tập trung quanh mục tiêu latency của dịch vụ. Ví dụ API có SLO p95 dưới 300 ms nên có bucket dày hơn quanh 50–500 ms và có bucket lớn hơn để quan sát phần đuôi chậm.

Không chọn bucket theo một request đơn lẻ. Dùng cùng bucket schema trên các instance để có thể tổng hợp histogram toàn cụm. Nếu exporter chỉ cung cấp counters, cần một nguồn dữ liệu khác để tính percentile.

### 15.3. Ví dụ truy vấn PromQL

Tên metric phụ thuộc exporter và phiên bản. Với exporter xuất counter tổng request tên `nginx_http_requests_total`, có thể tính tốc độ request:

~~~promql
sum by (instance) (
  rate(nginx_http_requests_total[5m])
)
~~~

Tính tốc độ tăng counter cần dùng `rate()` thay vì lấy giá trị counter hiện tại làm RPS. Khi exporter dùng tên metric khác, thay bằng tên thực tế hiển thị ở endpoint `/metrics`.

`stub_status` exporter không có status code breakdown. Muốn truy vấn 5xx ratio hoặc p95 latency, cần metrics được tạo từ access log hoặc một nguồn instrumentation khác. Không viết dashboard dựa trên metric chưa được exporter cung cấp.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ theo dõi CPU | Bỏ sót upstream chậm, network hoặc FD saturation | Theo dõi traffic, latency, errors và resources cùng nhau |
| Xem average latency | Che giấu request ở phần đuôi rất chậm | Theo dõi p50/p95/p99 hoặc histogram |
| Coi `stub_status` là health check backend | Nginx có thể khỏe trong khi backend chết | Dùng backend health probe và synthetic availability riêng |
| Public status/API endpoint | Lộ thông tin vận hành | Bind loopback/private interface và allowlist |
| Gắn request ID/URI/IP vào metric label | Cardinality và chi phí TSDB tăng mạnh | Giữ dữ liệu chi tiết trong logs/traces |
| Coi mọi 4xx là lỗi server | Alert nhiễu và khó nhận ra lỗi thật | Phân loại 4xx/5xx theo semantics |
| Chỉ xem `$status` | Không biết upstream nào trả lỗi | Ghi `$upstream_status`, `$upstream_addr` và timings |
| Coi `$request_time` là backend time | Chẩn đoán sai khi client tải response chậm | So sánh request time với upstream timings |
| Tăng `worker_connections` mà không kiểm tra FD | Chạm giới hạn OS trước khi đạt capacity mới | Kiểm tra cả worker và OS limits |
| Không theo dõi log collector | Mất dữ liệu quan sát dù Nginx vẫn hoạt động | Alert collector lag, queue và ingest failure |

## 17. Bài tập tình huống và lời giải

### Bài 1 — Active connections tăng nhưng RPS ổn định

Nginx có active connections tăng gấp ba, trong khi request rate gần như không đổi.

**Đáp án:** kiểm tra keepalive timeout, Waiting connections, client giữ socket lâu, slow clients và upstream connection. Số connection không đồng nghĩa số request; xem Reading/Writing/Waiting và FD để xác định tài nguyên bị giữ ở đâu.

### Bài 2 — p50 tốt nhưng p99 tăng mạnh

**Đáp án:** một nhóm request nhỏ đang rất chậm. Phân tách theo host/route/upstream, xem histogram, upstream header/response time và traces. Không chỉ tối ưu theo average.

### Bài 3 — CPU thấp nhưng 504 tăng

**Đáp án:** Nginx có thể đang chờ backend hoặc network. So sánh upstream connect/header/response time, error log, backend CPU/database và client/proxy timeouts.

### Bài 4 — stub_status trả 200 nhưng website lỗi

**Đáp án:** stub_status chỉ phản ánh connection counters của Nginx. Kiểm tra upstream peer, backend health, application status và synthetic probe từ bên ngoài.

### Bài 5 — Prometheus báo target DOWN nhưng curl status endpoint thành công

**Đáp án:** xác minh exporter có đọc được status endpoint, exporter listen address, scrape target/network namespace, firewall và Prometheus scrape error. Nginx có thể khỏe trong khi exporter hoặc scrape path bị lỗi.

### Bài 6 — 5xx ratio tăng sau deploy

**Đáp án:** phân tách theo virtual host, upstream pool và status; đối chiếu thời điểm deploy, backend logs, error log và retry. Nếu có thể, rollback hoặc chuyển traffic theo quy trình release trong khi tiếp tục thu thập bằng chứng.

### Bài 7 — Dashboard có hàng triệu time series mới

**Đáp án:** kiểm tra labels có chứa request ID, IP, user ID hoặc URI động không. Loại bỏ nhãn có cardinality cao, thay bằng route group/status class và giữ dữ liệu chi tiết trong logs.

### Bài 8 — Backend peer bị lỗi nhưng vẫn nhận traffic

**Đáp án:** Nginx Open Source chủ yếu dùng passive health checks qua request thật và cấu hình peer. Kiểm tra `max_fails`/`fail_timeout`, loại lỗi có được tính là unsuccessful attempt không và cân nhắc active health check qua NGINX Plus hoặc hệ thống bên ngoài.

## 18. Checklist triển khai observability

- [ ] Xác định SLI/SLO và các user journey quan trọng.
- [ ] Theo dõi request rate và active/accepted/handled connections.
- [ ] Theo dõi p50/p95/p99 hoặc histogram latency.
- [ ] Ghi `$request_time` và upstream connect/header/response timings.
- [ ] Theo dõi 4xx/5xx, 499, 502, 503, 504 và upstream failures.
- [ ] Phân biệt `$status` với `$upstream_status`.
- [ ] Ghi virtual host/upstream/cache status bằng label có cardinality hữu hạn.
- [ ] Bật `stub_status` nếu binary hỗ trợ và bảo vệ endpoint nội bộ.
- [ ] Kết hợp exporter, access log pipeline và host/container metrics.
- [ ] Theo dõi CPU, memory, FD, worker connections, network và disk.
- [ ] Không coi `stub_status` là health check cho backend.
- [ ] Phân biệt passive health check của Open Source và active health check của NGINX Plus.
- [ ] Thiết kế dashboard theo traffic, latency, errors, upstream, cache và resources.
- [ ] Alert theo SLO/baseline, tránh ngưỡng tùy ý và alert nhiễu.
- [ ] Theo dõi exporter, Prometheus target và log collector health.
- [ ] Không public metrics/status/API endpoint ra Internet.
- [ ] Không dùng request ID, IP, token hoặc URI động làm metric label.
- [ ] Kiểm tra dashboard/alert bằng lab hoặc staging trước production.

## 19. Kết luận

Quan sát Nginx cần kết hợp metrics, logs và traces. Traffic cho biết hệ thống đang nhận bao nhiêu request và connection; latency cho biết thời gian nằm ở Nginx hay upstream; error metrics chỉ ra status và failure pattern; resource metrics cho biết CPU, memory, file descriptor, network hoặc disk đang tiến gần giới hạn.

`stub_status` là điểm bắt đầu hữu ích cho Nginx Open Source nhưng chỉ cung cấp connection counters cơ bản. Muốn có status breakdown, latency percentile, metrics theo virtual host/upstream và host resources, hãy kết hợp access log JSON, exporter, Prometheus, host/container agents và tracing. NGINX Plus cung cấp API trạng thái chi tiết hơn cùng active health checks trong các cấu hình được hỗ trợ.

Dashboard và alert cần phản ánh trải nghiệm người dùng, SLI/SLO và baseline của workload. Bảo vệ endpoint metrics, tránh cardinality cao, giữ dữ liệu chi tiết trong logs/traces và dùng request ID để điều tra từng request. Khi có sự cố, đối chiếu traffic, latency, errors, upstream timings và resource saturation trước khi thay đổi cấu hình.

## 20. Tài liệu tham khảo

- [Nginx — ngx_http_stub_status_module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html): trạng thái connection và các counters cơ bản.
- [Nginx — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): access log, log format, buffering và conditional logging.
- [Nginx — Embedded Variables](https://nginx.org/en/docs/http/ngx_http_core_module.html#variables): request timing, upstream timing và các biến HTTP.
- [Nginx — Upstream module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): peer state, max_fails, fail_timeout và upstream configuration.
- [NGINX Plus — Live Activity Monitoring](https://docs.nginx.com/nginx/admin-guide/monitoring/live-activity-monitoring/): API và metrics trạng thái NGINX Plus.
- [NGINX Prometheus Exporter](https://github.com/nginx/nginx-prometheus-exporter): xuất metrics từ Nginx stub status/NGINX Plus API.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): counters, gauges, histograms và cách thiết kế metrics.
- [Prometheus — Alerting practices](https://prometheus.io/docs/practices/alerting/): thiết kế cảnh báo hữu ích.
- [OpenTelemetry — Trace Context](https://opentelemetry.io/docs/concepts/context-propagation/): truyền context và correlation giữa các dịch vụ.
