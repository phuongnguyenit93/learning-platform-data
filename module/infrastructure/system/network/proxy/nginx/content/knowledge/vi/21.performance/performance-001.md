# Đo độ trễ, thông lượng và tỷ lệ lỗi trước khi chỉnh cấu hình

## 1. Vì sao phải đo trước khi tối ưu Nginx?

Hiệu năng reverse proxy là kết quả của cả đường đi từ client tới Nginx, qua mạng tới upstream/backend, rồi quay về client. Một request chậm có thể do DNS, TLS handshake, mạng, hàng đợi tại Nginx, backend xử lý lâu, database, cache miss hoặc client tải response chậm. Chỉ nhìn CPU Nginx hoặc tăng số worker không đủ để xác định nguyên nhân.

Trước khi chỉnh cấu hình, cần đo ít nhất ba nhóm chỉ số:

1. **Độ trễ (latency):** request mất bao lâu để hoàn thành; cần xem cả p50, p95 và p99.
2. **Thông lượng (throughput):** hệ thống xử lý được bao nhiêu request hoặc byte trong một đơn vị thời gian.
3. **Tỷ lệ lỗi (error rate):** bao nhiêu request thất bại, timeout, bị từ chối hoặc không nhận được response hợp lệ.

Ba nhóm chỉ số phải được đọc cùng nhau. Ví dụ, throughput tăng trong khi p99 latency tăng mạnh và 5xx tăng có thể cho thấy hệ thống đã đi qua điểm bão hòa. Một cấu hình có RPS cao nhưng trả lỗi nhiều không phải là cấu hình tốt.

Bài học thuộc chương **Hiệu năng** của mô-đun **NETWORK_PROXY_NGINX**. Mô-đun thực hành Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; nội dung cũng mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước backend. Bài này xây nền tảng đo lường để mọi quyết định tối ưu ở các phần đó có số liệu kiểm chứng.

**Mục tiêu học tập:**

- Phân biệt latency, throughput, bandwidth, concurrency và error rate.
- Đọc p50/p95/p99 và nhận diện tail latency.
- Đo thời gian request tại client, Nginx và upstream.
- Cấu hình access log có các biến thời gian và trạng thái cần thiết.
- Đọc `stub_status` và hiểu giới hạn của số liệu này.
- Kết hợp metric Nginx với CPU, memory, network, disk và backend metrics.
- Thiết kế load test có baseline, warm-up, steady state và workload đại diện.
- Xác định điểm bão hòa và so sánh thay đổi cấu hình bằng số liệu trước/sau.

## 2. Ba chỉ số cốt lõi và cách diễn giải

### 2.1. Độ trễ (latency)

Latency là thời gian từ một mốc bắt đầu đến một mốc kết thúc đã xác định. Trong hệ thống web, cần nói rõ đang đo latency nào:

- Client-observed latency: từ phía client, thường tính từ lúc bắt đầu request tới lúc nhận xong response.
- Time to first byte (TTFB): thời gian từ lúc client bắt đầu request đến khi nhận byte đầu tiên của response.
- Nginx request time: thời gian Nginx ghi nhận cho toàn bộ vòng đời HTTP request theo định nghĩa của biến log.
- Upstream timing: thời gian kết nối và nhận response từ backend/upstream.

Các con số này không thể thay thế cho nhau. Client-observed latency còn có thể bao gồm DNS lookup, TCP connect, TLS handshake và thời gian tải response. Nginx request time không nhất thiết phản ánh chính xác thời gian backend xử lý nghiệp vụ.

### 2.2. Thông lượng (throughput)

Throughput là lượng công việc hoàn thành trong một đơn vị thời gian. Trong dịch vụ HTTP thường đo:

- Requests per second (RPS): số request hoàn tất mỗi giây.
- Responses per second: số response được trả mỗi giây, tùy cách công cụ đếm.
- Bytes per second: tốc độ dữ liệu truyền.
- Successful RPS: số request thành công mỗi giây, theo định nghĩa status/response của bài đo.

RPS và bandwidth khác nhau. Một API trả JSON 1 KB và một endpoint tải file 20 MB có thể có cùng RPS nhưng tiêu thụ băng thông rất khác nhau. Khi benchmark cần ghi cả request rate lẫn byte rate nếu response size có ý nghĩa.

### 2.3. Tỷ lệ lỗi (error rate)

Error rate là tỷ lệ request không đáp ứng tiêu chí thành công đã xác định:

\[
\text{Error rate} = \frac{\text{Số request lỗi}}{\text{Tổng request được tính}} \times 100\%
\]

Cần định nghĩa rõ thế nào là lỗi. Với HTTP, có thể theo dõi 5xx, timeout, upstream connect failure, reset và các status nghiệp vụ. 4xx thường biểu thị request từ client không hợp lệ hoặc không được phép; không nên tự động cộng tất cả 4xx vào lỗi hạ tầng. 429 có thể là kết quả rate limit có chủ đích, nhưng vẫn cần đo riêng để biết client đang bị throttling.

Một request 200 nhưng body chứa thông báo lỗi nghiệp vụ vẫn có thể là lỗi ở góc nhìn ứng dụng. Vì vậy, HTTP status không thay thế validation ở client hoặc business metrics.

### 2.4. Đọc ba chỉ số cùng nhau

| Quan sát | Diễn giải có thể | Việc cần kiểm tra |
|---|---|---|
| Latency thấp, throughput thấp | Load generator chưa đủ tải, traffic ít hoặc giới hạn ở client | Client CPU, số worker của generator, số connection, offered load |
| Throughput tăng, latency ổn định, lỗi thấp | Hệ thống còn khả năng xử lý tải tăng | Tiếp tục tăng tải có kiểm soát |
| Throughput chững lại, p95/p99 tăng | Hàng đợi hoặc tài nguyên đang bão hòa | CPU, run queue, upstream time, connection pool, disk/network |
| Latency tăng, throughput giảm | Có thể đã quá tải hoặc upstream suy giảm | Error log, timeout, backend, packet loss |
| RPS cao nhưng 5xx/timeout tăng | Tải tạo ra nhiều request nhưng một phần thất bại | Successful RPS, upstream errors, retry, backend saturation |
| p50 ổn định nhưng p99 tăng | Tail latency ảnh hưởng một phần request | Endpoint chậm, lock, GC, queueing, cache miss, dependency |

Không kết luận nguyên nhân chỉ từ một hàng trong bảng. Đây là các giả thuyết để chọn lớp đo tiếp theo.

## 3. Percentile và tail latency

### 3.1. p50, p95 và p99 có nghĩa gì?

Percentile cho biết tỷ lệ quan sát nằm dưới một ngưỡng:

- **p50 (median):** 50% request hoàn thành trong hoặc dưới thời gian này.
- **p95:** 95% request hoàn thành trong hoặc dưới thời gian này; 5% chậm hơn.
- **p99:** 99% request hoàn thành trong hoặc dưới thời gian này; 1% chậm hơn.

Ví dụ:

| Chỉ số | Thời gian |
|---|---:|
| p50 | 35 ms |
| p95 | 120 ms |
| p99 | 480 ms |

Phần lớn request khá nhanh, nhưng một nhóm nhỏ chậm hơn nhiều. Nếu chỉ nhìn average hoặc p50, vấn đề tail latency có thể bị che khuất.

### 3.2. Vì sao average không đủ?

Giả sử 99 request mất 20 ms và một request mất 2.000 ms. Average sẽ tăng, nhưng không cho biết trực tiếp người dùng ở phần đuôi đang chịu thời gian chờ bao nhiêu. Trong hệ thống phân tán, một request có thể gọi nhiều service; chỉ cần một dependency chậm là latency toàn request có thể tăng đáng kể.

Hãy theo dõi tối thiểu p50, p95 và p99 cùng số lượng mẫu. Khi số request ít, p99 có thể dao động mạnh hoặc không đại diện. Muốn đánh giá p99 đáng tin cậy cần đủ nhiều mẫu và nhiều lần chạy.

### 3.3. Histogram tốt hơn chỉ lưu average

Histogram lưu phân bố quan sát theo các bucket, từ đó tính percentile trong cửa sổ thời gian. Khi dùng hệ thống metrics, nên ưu tiên histogram latency thay vì chỉ có một gauge average.

Cần chú ý cách hệ thống tổng hợp histogram giữa nhiều instance. Percentile của từng instance rồi lấy trung bình không tương đương percentile của toàn bộ request. Hãy gộp bucket/count/sum theo đúng cách của hệ thống metrics trước khi tính percentile.

### 3.4. Tail latency thường xuất hiện ở đâu?

Các nguyên nhân phổ biến:
- Một số request gọi database query chậm hoặc scan dữ liệu lớn.
- Backend có hàng đợi hoặc thread/connection pool gần cạn.
- Cache miss tập trung vào object lớn hoặc backend chậm.
- DNS lookup hoặc kết nối upstream mới mất thời gian.
- TLS handshake tăng khi connection không được tái sử dụng.
- Disk I/O hoặc network congestion xuất hiện theo đợt.
- Một node backend yếu hơn các node còn lại.
- GC pause, lock contention hoặc tác vụ nền gây gián đoạn.

Cần phân nhóm latency theo endpoint, upstream, status, host, cache status và thời gian. Không gộp toàn bộ traffic nếu các route có đặc điểm tải khác nhau.

## 4. Đo latency ở client

### 4.1. Client nhìn thấy toàn bộ trải nghiệm request

Đo ở client giúp xác định trải nghiệm bên ngoài proxy. Với curl, có thể in các mốc thời gian:

~~~bash
curl -sS -o /dev/null \
  -w 'dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s size=%{size_download}B speed=%{speed_download}B/s\n' \
  https://shop.example.test/products?id=42
~~~

Các trường thường dùng:

| Trường curl | Ý nghĩa |
|---|---|
| `time_namelookup` | Thời gian hoàn tất DNS lookup |
| `time_connect` | Thời gian hoàn tất TCP connect |
| `time_appconnect` | Thời gian hoàn tất TLS handshake (nếu có) |
| `time_starttransfer` | Thời gian tới byte đầu tiên của response, tính từ lúc bắt đầu |
| `time_total` | Tổng thời gian hoàn tất transfer |
| `size_download` | Số byte tải về |
| `speed_download` | Tốc độ tải trung bình theo phép đo curl |

Các mốc là thời gian tích lũy tính từ lúc bắt đầu, không phải từng đoạn độc lập. Có thể ước lượng thời gian TLS riêng bằng hiệu giữa `time_appconnect` và `time_connect`; TTFB sau connect/TLS có thể ước lượng bằng cách trừ các mốc phù hợp, nhưng cần hiểu redirect, connection reuse và DNS cache ảnh hưởng phép đo.

### 4.2. Tách DNS, connect, TLS và response

Nếu `time_namelookup` cao, xem DNS resolver/client. Nếu `time_connect` cao, xem mạng, SYN retransmission hoặc tải listener. Nếu `time_appconnect` cao, xem TLS handshake, CPU crypto, certificate chain, RTT và connection reuse. Nếu connect/TLS thấp nhưng TTFB cao, phần chờ có thể nằm ở Nginx queue, upstream connect/processing hoặc network tới backend.

Nếu `time_starttransfer` gần `time_total`, response body được gửi nhanh sau byte đầu. Nếu `time_total` lớn hơn TTFB nhiều, body lớn hoặc client/network tải chậm có thể là nguyên nhân.

### 4.3. Lặp lại phép đo thay vì dựa vào một request

Một request curl chỉ là mẫu đơn lẻ. Chạy lặp lại với cùng URL, headers, connection behavior và trạng thái cache:

~~~bash
for i in $(seq 1 10); do
  curl -sS -o /dev/null \
    -w 'ttfb=%{time_starttransfer} total=%{time_total} size=%{size_download}\n' \
    https://shop.example.test/products?id=42
done
~~~

Đây là cách kiểm tra thủ công đơn giản, không thay thế load test. Cần lưu nhiều mẫu và tính percentile bằng công cụ phù hợp. Chú ý request đầu có thể chịu DNS/TLS/cache warm-up khác những request tiếp theo.

### 4.4. Đo direct backend và qua Nginx

Khi được phép truy cập backend trong môi trường test, so sánh:
- Client → Nginx → backend.
- Client → backend trực tiếp hoặc từ máy test gần backend.
- Nginx → backend bằng một phép đo nội bộ.

Nếu backend direct cũng chậm, Nginx không phải nghi phạm duy nhất. Nếu direct nhanh nhưng qua Nginx chậm, kiểm tra TLS, proxy buffering, connection reuse, network path, worker saturation, cache policy và access control.

Phép so sánh chỉ có giá trị khi request, payload, headers, auth, network location và backend instance tương đương. Truy cập trực tiếp có thể bỏ qua những middleware hoặc security policy bình thường; chỉ thực hiện trong lab/staging hoặc với quyền phù hợp.

## 5. Đo latency bên trong Nginx bằng access log

### 5.1. Các biến thời gian quan trọng

Nginx HTTP access log có thể ghi các biến sau:

| Biến | Ý nghĩa thực hành |
|---|---|
| `$request_time` | Thời gian từ khi Nginx đọc byte đầu tiên của request từ client đến khi ghi log sau khi gửi xong response |
| `$upstream_connect_time` | Thời gian thiết lập kết nối tới upstream |
| `$upstream_header_time` | Thời gian nhận response header từ upstream |
| `$upstream_response_time` | Thời gian nhận response từ upstream |
| `$upstream_status` | Status do upstream trả về; có thể có nhiều giá trị nếu retry/failover |
| `$status` | HTTP status Nginx trả cho client |
| `$request_length` | Kích thước request line, headers và body nhận được |
| `$bytes_sent` | Số byte gửi tới client |
| `$body_bytes_sent` | Số byte body gửi tới client |
| `$upstream_addr` | Địa chỉ upstream được sử dụng |
| `$upstream_cache_status` | Trạng thái proxy cache nếu có cache |

`$request_time` có thể lớn do client gửi request body chậm hoặc đọc response chậm, không chỉ do backend. `$upstream_response_time` giúp tập trung vào chặng upstream, nhưng không phải phép đo thời gian nghiệp vụ thuần túy bên trong ứng dụng.

### 5.2. Log format phục vụ điều tra hiệu năng

Ví dụ trong ngữ cảnh `http`:

~~~nginx
http {
    log_format performance
        'time=$time_iso8601 '
        'request_id=$request_id '
        'host=$host '
        'request="$request" '
        'status=$status '
        'request_time=$request_time '
        'upstream_addr=$upstream_addr '
        'upstream_status=$upstream_status '
        'upstream_connect_time=$upstream_connect_time '
        'upstream_header_time=$upstream_header_time '
        'upstream_response_time=$upstream_response_time '
        'cache=$upstream_cache_status '
        'request_length=$request_length '
        'bytes_sent=$bytes_sent '
        'body_bytes_sent=$body_bytes_sent';

    access_log /var/log/nginx/performance.log performance;
}
~~~

Log này cho phép nhóm theo host, request, status, upstream và cache status. Trong production, cân nhắc privacy: URI/query có thể chứa token hoặc dữ liệu cá nhân. Có thể thay `$request` bằng route template hoặc log path đã được làm sạch nếu query string nhạy cảm.

`$request_id` hữu ích để đối chiếu log giữa Nginx và backend nếu request ID được forward một cách có kiểm soát:

~~~nginx
proxy_set_header X-Request-ID $request_id;
~~~

Backend nên ghi cùng ID để nối các sự kiện trong một request. Không tin request ID do client gửi nếu hệ thống cần ID do proxy tạo; chọn một chính sách tạo/forward nhất quán.

### 5.3. Ghi log nhiều upstream attempt

Khi Nginx thử nhiều upstream peer, các biến upstream như `$upstream_addr`, `$upstream_status` và các biến timing có thể chứa nhiều giá trị được phân tách bằng dấu phẩy hoặc dấu hai chấm tùy nhóm attempt/internal redirect.

Không parse các giá trị đó như một số đơn lẻ. Khi phân tích retry/failover, giữ quan hệ giữa từng địa chỉ, status và timing theo định dạng Nginx ghi ra. Request có thể có một attempt thất bại rồi một attempt thành công; `$status` cuối cùng có thể là 200 trong khi upstream log vẫn cho thấy lần thử đầu có vấn đề.

### 5.4. Ví dụ diễn giải log

~~~text
host=shop.example.test status=200 request_time=0.085 upstream_addr=10.0.1.21:8080 upstream_status=200 upstream_connect_time=0.002 upstream_header_time=0.061 upstream_response_time=0.064 cache=MISS
host=shop.example.test status=200 request_time=0.012 upstream_addr=- upstream_status=- upstream_connect_time=- upstream_header_time=- upstream_response_time=- cache=HIT
host=shop.example.test status=504 request_time=5.004 upstream_addr=10.0.1.22:8080 upstream_status=504 upstream_connect_time=0.001 upstream_header_time=- upstream_response_time=5.001 cache=MISS
~~~

Diễn giải:
- Dòng đầu: request MISS, upstream connect nhanh, chờ header/response chiếm phần lớn thời gian.
- Dòng hai: HIT, không cần response mới từ upstream; các biến upstream có thể là `-` hoặc giá trị không có ý nghĩa upstream tùy tình huống/version.
- Dòng ba: request kết thúc 504 sau khoảng 5 giây; upstream không trả header trước timeout.

Các con số là minh họa. Không suy ra backend xử lý mất đúng 61 ms chỉ từ `$upstream_header_time`; nó phản ánh thời gian Nginx đo ở chặng upstream.

### 5.5. Phân biệt thời gian upstream và thời gian toàn request

Một số mẫu:
- `request_time` cao, `upstream_response_time` thấp: có thể client upload/download chậm, response body lớn, buffering hoặc network phía client.
- Cả hai cao: backend hoặc network upstream có thể chậm; cần xem connect/header time và backend trace.
- `upstream_connect_time` cao: có thể DNS/connect/network/connection backlog hoặc tạo kết nối mới thường xuyên.
- Connect thấp, `upstream_header_time` cao: backend chậm trước khi gửi header, hàng đợi hoặc dependency chậm.
- Header time thấp, response time cao: backend gửi body chậm, response lớn hoặc stream kéo dài.
- Cache HIT nhưng request time cao: kiểm tra disk/cache I/O, body size, client network và worker resource.

Đây là cách khoanh vùng, không phải kết luận tự động. Với streaming response hoặc WebSocket, thời lượng session có thể dài theo thiết kế; không dùng ngưỡng HTTP request thông thường để đánh giá như request ngắn.

### 5.6. Đo session ở Stream và WebSocket

Với TCP/UDP proxy trong `stream`, Stream access log dùng các biến theo session như `$session_time`, `$status`, `$bytes_received`, `$bytes_sent`, `$upstream_addr`, `$upstream_connect_time`, `$upstream_bytes_sent` và `$upstream_bytes_received`. Ví dụ đặt trong ngữ cảnh `stream`:

~~~nginx
stream {
    log_format stream_performance
        'client=$remote_addr:$remote_port status=$status '
        'session_time=$session_time bytes_received=$bytes_received '
        'bytes_sent=$bytes_sent upstream=$upstream_addr '
        'upstream_connect_time=$upstream_connect_time '
        'upstream_bytes_sent=$upstream_bytes_sent '
        'upstream_bytes_received=$upstream_bytes_received';

    access_log /var/log/nginx/stream-performance.log stream_performance;
}
~~~

Đây là số liệu của session, không phải latency từng message/datagram. Nếu cần độ trễ từng message, ứng dụng hoặc protocol-aware telemetry phải ghi timestamp/request ID ở tầng giao thức.

WebSocket bắt đầu bằng HTTP Upgrade nhưng sau đó là kết nối lâu dài. `$request_time` trong log có thể phản ánh thời gian sống của kết nối đến khi đóng; đo thêm session duration, reconnect rate, close code, message rate và byte throughput. Không trộn WebSocket session duration vào percentile của HTTP request ngắn.

## 6. Đo throughput và số request hoàn tất

### 6.1. Đếm request bằng access log hoặc metrics

Access log có thể dùng để tổng hợp số request theo cửa sổ thời gian. Với một khoảng đo \(\Delta t\):

\[
RPS = \frac{\text{Số request hoàn tất trong khoảng}}{\Delta t}
\]

Nên phân loại:
- Tổng RPS.
- Successful RPS theo tiêu chí cụ thể.
- 4xx RPS.
- 5xx RPS.
- RPS theo host, route và upstream.
- Cache HIT/MISS/BYPASS RPS.

Nếu dùng log, cần hiểu access log thường ghi khi request kết thúc; request đang chạy chưa được tính vào cửa sổ cho đến khi log được ghi. Với hệ thống metrics, dùng counter tăng đơn điệu rồi lấy rate/delta theo cửa sổ, thay vì đọc giá trị tổng tích lũy như RPS hiện tại.

### 6.2. Đo bandwidth

Có thể ước lượng byte throughput từ tổng `$bytes_sent` hoặc `$body_bytes_sent` trong khoảng:

\[
\text{Bytes/s} = \frac{\Delta \text{bytes sent}}{\Delta t}
\]

`$bytes_sent` bao gồm bytes response được gửi theo biến Nginx; `$body_bytes_sent` chỉ tính body. Khi đối chiếu với network interface counters, cần lưu ý khác biệt về headers, retransmission, framing, traffic khác và hướng ingress/egress.

### 6.3. Không nhầm số connection với RPS

Một client keepalive có thể gửi nhiều request trên một TCP connection. Ngược lại, HTTP/2 có thể multiplex nhiều request trên một connection. Vì vậy:
- Connection count không bằng request count.
- Số active connection không trực tiếp bằng throughput.
- RPS không cho biết số connection đang mở.
- Một request dài có thể chiếm connection lâu nhưng RPS thấp.

Cần đo cả request rate, connection state, latency và bytes.

## 7. Theo dõi trạng thái Nginx với stub_status

### 7.1. Bật endpoint trạng thái

Nếu Nginx được build với `ngx_http_stub_status_module`, có thể mở endpoint nội bộ:

Kiểm tra build option bằng `nginx -V`; trên bản build từ source thường tìm `--with-http_stub_status_module`. Một số package phân phối đã bật module sẵn.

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

Kiểm tra từ máy Nginx:

~~~bash
curl -sS http://127.0.0.1:8081/nginx_status
~~~

Không công khai endpoint trạng thái cho Internet. Nếu cần scrape từ monitoring server, giới hạn IP nguồn bằng firewall/ACL và đặt endpoint ở mạng quản trị.

### 7.2. Đọc output stub_status

Ví dụ:

~~~text
Active connections: 291
server accepts handled requests
 16630948 16630948 31070465
Reading: 6 Writing: 179 Waiting: 106
~~~

Ý nghĩa:
- `Active connections`: số connection đang hoạt động theo cách module báo cáo.
- `accepts`: tổng số connection được accept kể từ khi Nginx khởi động.
- `handled`: tổng số connection đã xử lý; thường bằng `accepts`, trừ trường hợp giới hạn tài nguyên.
- `requests`: tổng số request client đã phục vụ.
- `Reading`: Nginx đang đọc request header.
- `Writing`: Nginx đang gửi response cho client.
- `Waiting`: connection idle đang chờ request tiếp theo, thường là keepalive.

`Active connections` bằng tổng Reading + Writing + Waiting trong snapshot. Đây là trạng thái connection tại thời điểm scrape, không phải RPS hoặc latency.

### 7.3. Tính rate từ counter

Các số `accepts`, `handled`, `requests` là counter tích lũy từ lúc process khởi động. Để tính request rate, lấy hiệu giữa hai lần scrape:

\[
RPS \approx \frac{requests(t_2)-requests(t_1)}{t_2-t_1}
\]

Ví dụ counter tăng 12.000 request trong 60 giây thì rate trung bình khoảng 200 RPS trong cửa sổ đó.

Nếu Nginx restart/reload theo cách làm counter reset, phép tính delta có thể âm hoặc sai; hệ thống metrics cần xử lý counter reset. Đừng chia tổng request từ khi khởi động cho uptime ngắn để suy ra peak capacity.

### 7.4. Giới hạn của stub_status

`stub_status` hữu ích cho connection counts và counter tổng quan. Nó không cung cấp:
- p50/p95/p99 latency.
- Phân bố status code.
- Thời gian từng upstream.
- Cache hit ratio chi tiết.
- CPU/memory của từng worker.
- Trạng thái nghiệp vụ backend.

Kết hợp `stub_status` với access log, metrics host và telemetry backend. Nếu cần metric sâu hơn, có thể dùng hệ thống monitoring hoặc Nginx Plus API theo giấy phép/phiên bản triển khai; không giả định `stub_status` có các trường đó.

## 8. Đo tỷ lệ lỗi và phân loại status

### 8.1. Tách 4xx, 5xx và lỗi transport

Không gom tất cả lỗi vào một nhóm:

| Nhóm | Ví dụ | Cách đọc |
|---|---|---|
| 2xx | 200, 204 | Response thành công theo HTTP status; vẫn cần business validation nếu cần |
| 3xx | 301, 302, 304 | Redirect hoặc cache revalidation; không mặc định là lỗi |
| 4xx | 400, 401, 403, 404, 429 | Request/client/auth/rate-limit; cần phân loại theo endpoint |
| 5xx | 500, 502, 503, 504 | Lỗi server/proxy/upstream hoặc quá tải; điều tra theo nguồn |
| 499 | Nginx client closed request | Client đóng kết nối trước khi Nginx hoàn tất response; có thể do client timeout/cancel |
| Timeout/connect/reset | Tùy log/status và tầng phát sinh | Lỗi transport hoặc upstream; đối chiếu error log và client metrics |

`499` là mã trạng thái nội bộ thường thấy trong Nginx access log, không phải mã HTTP chuẩn được server gửi tới client. Nó thường cho thấy client đóng kết nối trước khi Nginx trả xong response.

### 8.2. Tính error rate theo tiêu chí đã định nghĩa

Một dashboard có thể theo dõi riêng:

\[
\text{5xx rate} = \frac{\text{Số response 5xx}}{\text{Tổng response}} \times 100\%
\]

\[
\text{4xx rate} = \frac{\text{Số response 4xx}}{\text{Tổng response}} \times 100\%
\]

Và đo timeout/connect failure như nhóm riêng nếu chúng không được phản ánh đầy đủ trong HTTP status. Cần tránh đếm trùng: ví dụ một upstream timeout tạo 504, không cộng cả 504 và timeout thành hai lỗi nếu đang tính số request lỗi.

Có thể dùng access log để tổng hợp `$status` và `$upstream_status`; log error để phân loại connect refused, timeout, reset, no live upstreams. Tùy app, 404/401 có thể là traffic bình thường, còn 200 có thể vẫn chứa lỗi nghiệp vụ.

### 8.3. Các status thường gặp ở reverse proxy

- **502 Bad Gateway:** Nginx không nhận được response upstream hợp lệ hoặc gặp lỗi khi giao tiếp upstream. Kiểm tra backend process, protocol, reset, response header và error log.
- **503 Service Unavailable:** service không sẵn sàng hoặc request bị từ chối bởi policy/module; kiểm tra upstream availability, rate/connection limit và app.
- **504 Gateway Timeout:** upstream không phản hồi trong timeout cấu hình; kiểm tra `proxy_read_timeout`, backend queue, database và network.
- **499:** client đóng request; kiểm tra client timeout, người dùng hủy, load balancer timeout và response latency.
- **500:** backend hoặc Nginx/app layer trả lỗi nội bộ; xem application log và request ID.
- **429:** có thể do ứng dụng hoặc rate limit; phân biệt policy có chủ đích với quá tải ngoài dự kiến.

Status chỉ là điểm bắt đầu. Cần ghép với upstream timing và log backend.

Với gRPC, HTTP status 200 không đồng nghĩa RPC thành công: kết quả RPC còn được thể hiện bằng `grpc-status` trong trailer. Cần thu thập mã trạng thái gRPC từ client/server instrumentation hoặc tracing để phân loại lỗi ứng dụng. Với WebSocket, HTTP 101 chỉ xác nhận Upgrade; lỗi sau đó cần được quan sát bằng close code, disconnect/reconnect và message-level metrics.

## 9. Đo ở upstream và backend

### 9.1. Phân tách thời gian connect, header và response

Ba mốc upstream giúp khoanh vùng:
- Connect time cao: kết nối mới mất thời gian; kiểm tra DNS, route, SYN, upstream backlog, TLS tới upstream và connection reuse.
- Header time cao sau connect nhanh: backend mất thời gian trước byte response đầu; kiểm tra queue, app processing, DB, dependency.
- Response time cao hơn header time nhiều: body truyền lâu, payload lớn, streaming hoặc backend tạo response chậm sau header.

Nếu dùng upstream keepalive, connect time có thể gần 0 khi tái sử dụng connection. Điều đó không có nghĩa backend không xử lý request; nó chỉ cho biết Nginx không phải thiết lập connection mới trong lần đó.

### 9.2. Đối chiếu với backend metrics

Cùng một request có thể đi qua:

~~~text
Client
  │
  ▼
Nginx: request_time, status, cache status
  │
  ▼
Network/upstream: connect, RTT, packet loss
  │
  ▼
Backend: queue, worker pool, app duration
  │
  ▼
Database/cache/other dependency
~~~

Backend nên cung cấp:
- Request count/latency theo route và status.
- Queue depth và worker/thread pool utilization.
- Database query latency, connection pool wait và error rate.
- Cache hit/miss và dependency latency.
- CPU, memory, GC pause hoặc runtime event loop lag.
- Request ID hoặc trace ID để liên kết log.

Nếu Nginx báo upstream header time cao và backend app duration cũng cao, nghiêng về backend/dependency. Nếu Nginx thấy connect time cao nhưng backend app chưa nhận request, điều tra network/listener/connection pool. Nếu backend nhanh nhưng request_time cao, kiểm tra client transfer và proxy path.

### 9.3. Phân biệt latency proxy với latency nghiệp vụ

`$upstream_header_time` đo tới response header upstream; nó không nhất thiết là thời gian nghiệp vụ hoàn chỉnh nếu backend streaming hoặc gửi header sớm rồi tiếp tục xử lý body. Tracing ở ứng dụng cần ghi mốc bắt đầu/kết thúc handler và dependency spans.

Một endpoint streaming có thể có TTFB thấp nhưng total duration dài theo chủ đích. Một endpoint tải file có thể backend hoàn tất nhanh nhưng client download chậm. Đặt SLO phù hợp với loại endpoint thay vì áp một ngưỡng chung.

## 10. Đo tài nguyên hệ điều hành và mạng

### 10.1. CPU và scheduling

Công cụ thường dùng trên Linux:
- `top` hoặc `htop`: quan sát CPU, process và load.
- `pidstat -u -p <pid> 1`: CPU theo process/worker.
- `vmstat 1`: run queue, blocked process, memory và CPU.
- `mpstat -P ALL 1`: phân bố CPU theo core.

Quan sát:
- CPU user/system và mức sử dụng từng core.
- Run queue có liên tục lớn hơn năng lực CPU không.
- Một worker có nóng bất thường so với worker khác không.
- Context switch và system CPU tăng có thể gợi ý quá nhiều connection/event hoặc kernel overhead.

CPU thấp không chứng minh Nginx đang khỏe; hệ thống có thể bị chờ network, disk, lock hoặc backend.

### 10.2. Memory, file descriptor và connection

Theo dõi:
- RSS/memory của master và worker.
- File descriptor đang mở và giới hạn `worker_rlimit_nofile`/OS.
- Socket states, listen queue và connection backlog.
- Số connection active, keepalive và upstream connection reuse.
- Kernel socket buffer pressure.

Lệnh tham khảo:

~~~bash
ps -o pid,ppid,%cpu,%mem,rss,cmd -C nginx
ulimit -n
sudo ss -s
sudo ss -lnt
~~~

`ulimit -n` trong shell hiện tại không nhất thiết là limit của service Nginx đang chạy; kiểm tra service manager/process limits khi cần. Không tăng file descriptor hoặc backlog nếu chưa xác định đang chạm giới hạn nào.

### 10.3. Network

Dùng:
- `sar -n DEV 1`: byte/packet theo interface.
- `ip -s link`: packet/error/drop counters.
- `ss -ti` hoặc `ss -u -a`: socket state và thông tin transport.
- `nstat`: các counter network stack.
- `tcpdump`: xác nhận packet, retransmission, reset, handshake và timing.
- `ethtool -S <interface>`: NIC counters nếu driver hỗ trợ.

Tìm:
- Packet drops/errors.
- TCP retransmissions hoặc RTT tăng.
- Interface bão hòa bandwidth/packet rate.
- UDP receive buffer errors nếu có UDP traffic.
- MTU/fragmentation hoặc firewall drops.

Không kết luận packet loss từ một counter tăng mà không xem delta theo cửa sổ và interface/traffic tương ứng.

### 10.4. Disk I/O và cache storage

Nếu Nginx dùng proxy cache hoặc phục vụ static file, disk có thể ảnh hưởng latency. Theo dõi `iostat -xz 1`, disk utilization, queue depth, await và filesystem capacity/inode.

Cache HIT không đảm bảo luôn nhanh nếu cache object nằm trên storage chậm hoặc metadata lookup gây I/O. Cũng cần theo dõi cache manager, inactive cleanup, temp file và disk saturation.

### 10.5. Backend và database

Nginx có thể hoàn toàn rảnh trong khi database đã bão hòa. Theo dõi:
- Backend CPU/memory.
- Application queue và thread pool.
- Database active connections, pool wait, slow query và lock.
- Downstream API latency và error rate.
- Cache backend latency.
- Container throttling, CPU quota, memory pressure và restart.

Một hệ thống proxy chỉ có thể được tối ưu đúng khi nhìn thấy cả dependency mà request phải chờ.

## 11. Thiết kế load test có thể lặp lại

### 11.1. Định nghĩa workload trước khi chạy

Một load test có ý nghĩa cần mô tả:
- Endpoint/route và tỷ lệ traffic từng route.
- HTTP method, request headers, auth state và payload.
- Response size và phân bố dữ liệu.
- Cache state: cold, warm, HIT/MISS mix.
- TLS và connection reuse.
- Số client/connection và tốc độ request mục tiêu.
- Thời gian warm-up, steady state và cooldown.
- SLO latency/error rate cần giữ.

Không benchmark chỉ một static endpoint nhỏ rồi suy ra toàn bộ hệ thống API có thể chịu cùng RPS.

### 11.2. Công cụ load test

Có thể chọn công cụ theo nhu cầu:

| Công cụ | Điểm mạnh | Ví dụ sử dụng |
|---|---|---|
| `wrk` | HTTP load test, concurrency, latency distribution | Kiểm tra RPS/latency ở một endpoint |
| `hey` | Lệnh đơn giản, concurrency và số request | Smoke/load test nhanh |
| `k6` | Script workload, thresholds, scenarios | Mô phỏng user journey và SLO |
| `vegeta` | Rate-based HTTP load generation | Đặt offered request rate ổn định |
| `curl` | Timing của một request | Debug DNS/connect/TLS/TTFB |

Công cụ benchmark cần chạy từ máy đủ năng lực. Nếu client generator CPU/network đã bão hòa, kết quả phản ánh generator thay vì Nginx.

### 11.3. Ví dụ dùng wrk

~~~bash
wrk -t4 -c100 -d60s --latency http://127.0.0.1/
~~~

Các tham số:
- `-t4`: 4 thread tạo tải.
- `-c100`: 100 connection đồng thời.
- `-d60s`: chạy trong 60 giây.
- `--latency`: in phân bố latency theo báo cáo của wrk.

Đây là ví dụ lab. Điều chỉnh endpoint, thread và connection theo workload. Chạy cùng một cấu hình nhiều lần để đánh giá độ dao động.

### 11.4. Ví dụ dùng hey

~~~bash
hey -n 10000 -c 100 http://127.0.0.1/
~~~

- `-n`: tổng request.
- `-c`: số request concurrency.

Đọc số request hoàn tất, latency distribution, status code và lỗi. Kiểm tra xem công cụ có thực sự gửi đủ tải dự kiến không.

### 11.5. Closed-loop và rate-based load

Nhiều công cụ concurrency-based hoạt động gần kiểu closed-loop: client gửi request mới khi request trước hoàn tất. Khi server chậm, tốc độ phát request của client tự giảm; cách này có thể che khuất lượng tải mà hệ thống sẽ nhận từ một nguồn traffic liên tục.

Rate-based/open-loop test cố định offered rate để quan sát hệ thống khi request đến theo tốc độ đã đặt. Cách này hữu ích khi muốn biết tại mức 500 RPS, latency và error rate thay đổi ra sao. Tuy nhiên, cần tránh để generator tích lũy backlog vô hạn hoặc tự drop request mà không báo.

Closed-loop có thể che một phần tail latency khi client chỉ gửi request tiếp theo sau khi request trước hoàn tất; hiện tượng này thường được gọi là **coordinated omission** trong benchmark. Với SLO cần đánh giá theo tốc độ request đến thực tế, dùng rate-based test hoặc công cụ có cách ghi nhận thời gian chờ phù hợp, đồng thời theo dõi dropped/queued requests ở generator.

Với workload có burst, hãy mô phỏng burst và steady traffic riêng. Không dùng một chế độ test duy nhất để đại diện mọi hình thức traffic production.

### 11.6. Warm-up, steady state và cooldown

Một lần chạy nên có:
1. Warm-up: khởi động connection pool, JIT/runtime, TLS session/cache và page cache tùy ứng dụng.
2. Steady state: giữ offered load ổn định đủ lâu để đo latency, throughput và lỗi.
3. Cooldown: giảm tải, quan sát backlog/connection có trở về bình thường không.

Không gộp warm-up vào steady-state percentile nếu mục tiêu là đo hiệu năng ổn định. Nhưng nếu cold-start là một phần SLO, hãy đo nó như một kịch bản riêng.

### 11.7. Tăng tải theo từng nấc

Ví dụ ma trận:
- 25 concurrent users/connections.
- 50.
- 100.
- 200.
- 400.

Giữ thời gian chạy và workload tương tự ở từng nấc. Ghi offered rate, completed RPS, p50/p95/p99, error rate, CPU, memory, network và backend utilization. Dừng tăng khi error/latency vượt ngưỡng an toàn hoặc backend có dấu hiệu quá tải.

Không lấy một kết quả peak ngắn vài giây làm capacity bền vững.

## 12. Baseline và phương pháp so sánh trước/sau

### 12.1. Chụp baseline trước khi đổi cấu hình

Trước mỗi thay đổi, lưu:
- Nginx version/build options.
- Cấu hình liên quan và hash/commit của cấu hình.
- OS/kernel, CPU/memory, network và disk.
- Backend version, replica count và dependency state.
- Workload, offered rate, connection count và thời gian test.
- p50/p95/p99, RPS, bandwidth, error rate.
- Nginx access log/status counters và backend metrics.

Baseline là mốc để so sánh. Nếu không ghi workload và môi trường, hai con số throughput khác nhau không chứng minh cấu hình mới tốt hơn.

### 12.2. Chỉ thay đổi một nhóm biến mỗi lần

Ví dụ muốn đánh giá upstream keepalive:
1. Đo baseline với cùng traffic.
2. Thay cấu hình keepalive.
3. Kiểm tra `nginx -t`.
4. Chạy lại đúng workload.
5. So sánh upstream connect time, p95/p99, RPS, errors và connection count.

Không đồng thời thay worker count, buffer, timeout, cache policy và backend replica nếu mục tiêu là biết yếu tố nào tạo ra cải thiện. Nếu phải thay nhiều thứ cho một rollout, hãy chia thành các bước quan sát được.

### 12.3. So sánh bằng bảng

| Metric | Baseline | Sau thay đổi | Đánh giá |
|---|---:|---:|---|
| p50 latency | 40 ms | 38 ms | Cải thiện nhẹ |
| p95 latency | 160 ms | 110 ms | Cải thiện |
| p99 latency | 620 ms | 590 ms | Cải thiện ít |
| Successful RPS | 800 | 920 | Tăng |
| 5xx rate | 0,2% | 0,1% | Giảm |
| Nginx CPU | 55% | 63% | Tăng nhưng còn headroom |
| Backend CPU | 82% | 95% | Backend gần bão hòa |

Các số liệu trên chỉ minh họa. Dù proxy cải thiện, backend CPU đã gần bão hòa nên không thể kết luận có thể tiếp tục tăng tải vô hạn. Phải đánh giá cả latency, errors và headroom.

### 12.4. Chú ý độ biến thiên và sai số

Chạy benchmark nhiều lần trong điều kiện tương đương. Báo median/range hoặc confidence interval nếu phương pháp thống kê phù hợp. Ghi lại thay đổi môi trường như noisy neighbor, background job, cache state, CPU frequency scaling, network route hoặc backend deployment.

Một cải thiện nhỏ hơn độ dao động tự nhiên của phép đo chưa đủ bằng chứng để triển khai thay đổi rộng.

## 13. Tìm điểm bão hòa và bottleneck

### 13.1. Đường cong tải

Khi tăng offered load, hệ thống thường có ba vùng:

~~~text
Latency
  ^
  |                              /
  |                           __/
  |                        __/
  |_______________________/____________> Offered load
       vùng ổn định       vùng bão hòa
~~~

- Vùng ổn định: throughput tăng gần theo offered load, latency/error tương đối ổn định.
- Vùng chuyển tiếp: queue bắt đầu tăng, p95/p99 tăng nhanh hơn p50.
- Vùng bão hòa: throughput không tăng tương ứng, latency tăng mạnh và lỗi/timeout xuất hiện.

Mục tiêu vận hành thường là giữ tải dưới vùng bão hòa với headroom đủ cho burst và lỗi node.

### 13.2. Little’s Law và concurrency

**Định luật Little (Little’s Law)** liên hệ số request trung bình đang ở trong hệ thống với throughput và thời gian lưu trú trung bình. Với hệ thống ổn định:

\[
L = \lambda W
\]

Trong đó:
- \(L\): số request trung bình đang ở trong hệ thống.
- \(\lambda\): throughput trung bình (request/giây).
- \(W\): thời gian trung bình một request ở trong hệ thống (giây).

Ví dụ 500 RPS với thời gian trung bình 0,1 giây tương ứng khoảng 50 request đang được xử lý/đang chờ trung bình trong hệ thống. Đây là quan hệ trung bình, không phải cấu hình concurrency tối ưu hay giới hạn worker.

Nếu latency tăng lên 0,5 giây ở cùng 500 RPS, số request đồng thời trung bình có thể tăng lên khoảng 250. Hàng đợi lớn hơn có thể làm latency tăng tiếp, tạo vòng lặp quá tải.

### 13.3. CPU bottleneck

Dấu hiệu:
- CPU gần 100% liên tục trên các core liên quan.
- Run queue tăng.
- Throughput không tăng theo offered load.
- Latency và errors tăng khi tăng concurrency.

Kiểm tra CPU Nginx và backend riêng. Nếu Nginx CPU cao, xem TLS, compression, logging, regex/location complexity, số connection và packet rate. Nếu backend CPU cao, tối ưu handler/dependency hoặc mở rộng backend theo capacity.

### 13.4. Network bottleneck

Dấu hiệu:
- Interface gần giới hạn bandwidth/packet rate.
- Drop/error counter tăng.
- TCP retransmission hoặc RTT tăng.
- Nginx/backend CPU chưa cao nhưng latency vẫn tăng.

Kiểm tra NIC, route, MTU, firewall, conntrack, packet rate, TLS path và network giữa proxy/upstream. RPS không phản ánh tải mạng nếu response size biến động.

### 13.5. Backend queue hoặc dependency bottleneck

Dấu hiệu:
- Upstream connect time thấp nhưng header time cao.
- Backend queue/pool wait tăng.
- DB query latency hoặc dependency timeout tăng.
- Nginx có thể còn CPU headroom.

Tăng worker Nginx không làm database xử lý nhanh hơn. Cần tìm điểm chờ trong application trace, connection pool, DB và service phụ thuộc.

### 13.6. Disk/cache bottleneck

Dấu hiệu:
- Cache HIT vẫn có latency cao.
- Disk await/queue tăng.
- Cache directory đầy hoặc I/O bão hòa.
- Static file response chậm dù upstream không được gọi.

Đo cache HIT/MISS riêng, disk I/O và response size. So sánh cache trên storage phù hợp, nhưng thay đổi storage phải dựa trên bằng chứng I/O là nút thắt.

## 14. Đo hiệu năng khi Nginx dùng cache

### 14.1. HIT và MISS là hai workload khác nhau

Cache HIT có thể bỏ qua backend; MISS cần truy cập upstream. Nếu chỉ benchmark HIT, kết quả không đại diện cho tải backend. Nếu chỉ benchmark cold cache, kết quả không đại diện cho production có hit ratio cao.

Tạo các kịch bản riêng:
- Cold cache: entry chưa có.
- Warm cache: entry đã được tạo và còn fresh.
- Mixed traffic: tỷ lệ HIT/MISS gần production.
- Revalidation/expired: entry hết freshness và cần xác nhận hoặc lấy mới.
- Bypass: request auth/private hoặc policy không cache.

Ghi `$upstream_cache_status`, `$upstream_response_time`, `$request_time`, status và bytes để phân biệt.

### 14.2. Hit ratio cần có mẫu số rõ ràng

Có thể tính:

\[
\text{Cache hit ratio} = \frac{\text{Số cache HIT}}{\text{Số request đủ điều kiện cache}} \times 100\%
\]

Không nên chia HIT cho mọi request nếu endpoint private, POST, bypass hoặc response không được phép cache được tính vào tổng. Cần định nghĩa denominator là request nào có thể được cache theo policy.

### 14.3. Cache stampede và cập nhật đồng thời

Khi một object phổ biến hết hạn, nhiều request đồng thời có thể cùng gọi upstream nếu không có chính sách chống stampede phù hợp. Theo dõi:
- MISS/EXPIRED tăng đột ngột.
- Upstream RPS tăng theo đợt.
- p95/p99 và backend queue tăng khi cache expiry.
- Request cùng key có chờ response đầu tiên hay gọi upstream song song.

Nginx có các chỉ thị như `proxy_cache_lock`, `proxy_cache_use_stale` và `proxy_cache_background_update` để điều khiển một số hành vi. Cần hiểu policy và kiểm thử đúng version trước khi dùng; không bật stale cho dữ liệu mà tính đúng freshness là yêu cầu bắt buộc.

### 14.4. Đo cache không chỉ bằng hit ratio

Một hit ratio cao vẫn có thể che:
- Object lớn khiến disk/network bandwidth cao.
- Cache key phân mảnh theo query tracking.
- Entry stale hoặc TTL không phù hợp.
- Cache HIT cho endpoint không nên public.
- Backend vẫn quá tải vì phần lớn request quan trọng là MISS.

Đọc latency, bytes, status, cache status và backend load cùng nhau.

## 15. TLS, keepalive và connection reuse trong phép đo

### 15.1. TLS handshake và request latency

Một kết nối HTTPS mới phải thực hiện TCP connect và TLS handshake trước khi gửi request. Nếu load test tạo connection mới liên tục, CPU crypto và RTT có thể làm latency cao hơn workload thực tế dùng keepalive.

Đo riêng:
- Cold connection: DNS/TCP/TLS handshake.
- Reused connection: request trên connection đã thiết lập.
- TLS version/cipher nếu cần kiểm tra.
- Session resumption và connection reuse theo client/server.

Không benchmark bằng cách tắt TLS rồi suy ra năng lực production HTTPS nếu production luôn bật TLS.

### 15.2. Client keepalive và upstream keepalive khác nhau

Client keepalive tái sử dụng connection giữa client và Nginx. Upstream keepalive tái sử dụng connection giữa Nginx và backend. Hai chặng có pool và giới hạn khác nhau.

Khi connect time upstream cao, hãy kiểm tra upstream keepalive và số connection mới. Khi Nginx có nhiều connection client idle, kiểm tra keepalive timeout và active/waiting counts. Không tăng mọi timeout chỉ để giảm handshake; connection lâu có thể giữ tài nguyên và làm giới hạn file descriptor tăng.

### 15.3. HTTP/2 và multiplexing

HTTP/2 có thể mang nhiều request đồng thời trên một TCP connection. Do đó, số connection thấp không đồng nghĩa request concurrency thấp. Load test phải hỗ trợ giao thức tương ứng nếu cần mô phỏng production HTTP/2; nếu công cụ chỉ dùng HTTP/1.1 thì cần ghi rõ giới hạn.

## 16. Logging, sampling và chi phí quan sát

### 16.1. Log đầy đủ có chi phí

Access log hữu ích để điều tra nhưng ghi log mọi request với format lớn có thể tiêu thụ CPU, I/O và disk. Khi traffic cao:
- Chọn các trường cần thiết.
- Tránh log payload, token và dữ liệu nhạy cảm.
- Dùng log buffering phù hợp nếu policy cho phép.
- Đặt rotation, retention và dung lượng.
- Có thể sampling cho một số loại telemetry, nhưng giữ đủ dữ liệu cho error/slow request.

Không tắt access log hoàn toàn chỉ để cải thiện benchmark nếu production cần log. Hãy đo với cấu hình quan sát giống production và báo rõ nếu benchmark dùng logging khác.

### 16.2. Slow request log

Có thể tạo dashboard hoặc truy vấn log cho request vượt ngưỡng latency, ví dụ:
- `$request_time > 1s`.
- `$upstream_response_time > 800ms`.
- Status 5xx/499.
- Một upstream cụ thể có p95/p99 cao.
- Cache MISS hoặc EXPIRED có latency bất thường.

Có thể lọc log sau khi ghi hoặc dùng hệ thống metrics/tracing. Đừng nhầm một ngưỡng log cảnh báo với SLO; SLO cần được định nghĩa theo phân bố và thời gian cửa sổ.

### 16.3. Correlation ID và tracing

Để truy tìm một request xuyên nhiều thành phần:
- Gán request ID ở edge theo chính sách tin cậy.
- Forward ID tới backend.
- Ghi ID trong Nginx và application log.
- Nếu có distributed tracing, truyền trace context theo chuẩn được ứng dụng hỗ trợ.
- Đồng bộ thời gian giữa các node.

Không dùng timestamp đơn lẻ làm định danh request; nhiều request xảy ra cùng thời điểm.

## 17. Ví dụ quy trình benchmark từ đầu tới cuối

### Bước 1 — Chọn endpoint và tiêu chí

Chọn endpoint đọc public có payload ổn định, xác định SLO ví dụ:
- p95 dưới 200 ms.
- 5xx dưới 0,1%.
- Successful RPS tối thiểu 500.
- Không vượt ngưỡng CPU/memory/network đã thống nhất.

Đây là tiêu chí minh họa; production cần SLO theo nhu cầu thực tế.

### Bước 2 — Ghi baseline

- Lưu cấu hình Nginx và phiên bản.
- Ghi CPU/memory/backend state.
- Chọn cùng một máy load generator.
- Warm-up theo kịch bản.
- Chạy steady state 60–180 giây hoặc đủ dài theo traffic.
- Lưu p50/p95/p99, RPS, bytes/s, status và error rate.

### Bước 3 — Tìm bottleneck

Dùng log timing:
- Connect cao: điều tra upstream connection.
- Header time cao: điều tra backend processing/queue.
- Response time cao sau header: body transfer/streaming.
- Request time cao hơn upstream nhiều: client transfer, buffering hoặc proxy path.

Đối chiếu CPU, network, disk và backend metrics để xác nhận.

### Bước 4 — Thay một yếu tố

Chỉ thay một nhóm cấu hình có giả thuyết rõ, ví dụ upstream keepalive hoặc cache policy. Chạy `nginx -t`, reload trong môi trường được phép và xác nhận cấu hình đang hoạt động.

### Bước 5 — Chạy lại cùng workload

Giữ nguyên endpoint, payload, rate, duration, concurrency, TLS, cache state và load generator. So sánh:
- p50/p95/p99.
- Successful RPS và total RPS.
- 4xx/5xx/timeout/499.
- Upstream connect/header/response time.
- CPU, memory, disk, network và backend queue.

### Bước 6 — Quyết định theo bằng chứng

Chấp nhận thay đổi nếu cải thiện chỉ số mục tiêu mà không làm SLO khác xấu đi quá giới hạn. Nếu kết quả không ổn định hoặc khác biệt nhỏ hơn noise, chạy lại hoặc tăng độ dài/mẫu đo.

## 18. Sai lầm phổ biến khi đo hiệu năng

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ nhìn average latency | Che tail latency | Theo dõi p50/p95/p99 và histogram |
| Chỉ nhìn CPU Nginx | Bỏ sót backend/network/disk | Đo toàn đường đi |
| Dùng connection count làm RPS | Diễn giải sai tải HTTP/2/keepalive | Dùng request counter và delta |
| Benchmark chỉ một endpoint | Không đại diện traffic mix | Dùng workload nhiều route/payload |
| Chỉ test cache HIT | Đánh giá thiếu backend load | Tách HIT/MISS/mixed/bypass |
| Không warm-up hoặc warm-up không nhất quán | Kết quả dao động | Tách warm-up khỏi steady state |
| Load generator bị nghẽn | Đánh giá thấp server | Theo dõi CPU/network generator |
| Tăng concurrency vô hạn | Tạo overload không giống production | Tăng theo nấc, có ngưỡng dừng |
| Thay nhiều tham số cùng lúc | Không biết yếu tố nào tác động | Một nhóm thay đổi mỗi lần |
| Chỉ tính 5xx, bỏ timeout/499 | Bỏ sót request thất bại từ góc nhìn client | Theo dõi transport/client errors riêng |
| So sánh hai môi trường khác nhau | Kết luận sai | Cố định hardware, version, route và workload |
| Tắt log/TLS trong benchmark | Không phản ánh production | Dùng cấu hình gần production và ghi rõ khác biệt |

## 19. Bài tập thực hành kèm đáp án gợi ý

### Bài 1 — Average che tail latency

Một API có p50 30 ms, p95 90 ms, p99 1.200 ms.

**Hỏi:** Người vận hành nên kiểm tra điều gì trước?

**Gợi ý:** Nhóm request ở tail: route, upstream, status, cache state, backend dependency, queue và node cụ thể. Average thấp không loại trừ vấn đề p99.

### Bài 2 — Throughput tăng nhưng lỗi tăng

Khi tăng load từ 400 lên 700 RPS, total RPS tăng nhưng 5xx từ 0,1% lên 4%.

**Gợi ý:** Tính successful RPS và xác định điểm bão hòa. Kiểm tra upstream timeouts, backend CPU/queue, DB pool và giới hạn tài nguyên.

### Bài 3 — Request time cao, upstream time thấp

Nginx log `request_time=2.0s`, `upstream_response_time=0.1s`.

**Gợi ý:** Xem client upload/download chậm, response size, network client, buffering và keepalive. Không quy toàn bộ 2 giây cho backend.

### Bài 4 — Upstream header time cao

`upstream_connect_time=0.002s`, `upstream_header_time=1.5s`.

**Gợi ý:** Connection đã nhanh nhưng backend mất thời gian trước response header. Kiểm tra app queue, DB, dependency và backend trace.

### Bài 5 — Stub status và RPS

Counter `requests` tăng từ 1.000.000 lên 1.012.000 trong 60 giây.

**Gợi ý:** RPS trung bình khoảng 200. Đây là delta counter trong cửa sổ, không phải active connection count.

### Bài 6 — 499 tăng

Nginx ghi nhiều status 499 trong lúc p99 tăng.

**Gợi ý:** Client hoặc load balancer đóng request trước khi Nginx trả xong. So sánh client timeout, Nginx request time, upstream time và LB timeout; 499 không nhất thiết do Nginx tự tạo lỗi.

### Bài 7 — Cache HIT vẫn chậm

HIT ratio 95% nhưng p95 vẫn cao và disk await tăng.

**Gợi ý:** Kiểm tra storage cache, object size, disk I/O, client transfer và worker resource. HIT không đồng nghĩa cache lookup/transfer không tốn thời gian.

### Bài 8 — RPS thấp, CPU thấp

Load generator báo 100 RPS, Nginx CPU 10%, backend CPU 15%.

**Gợi ý:** Kiểm tra generator có đủ thread/connection không, offered rate, network path, DNS/TLS, request pacing và giới hạn client. Không vội tăng worker Nginx.

### Bài 9 — HTTP/2 và connection count

Nginx có 20 active connections nhưng đang phục vụ hàng trăm request/giây.

**Gợi ý:** HTTP/2 multiplexing và keepalive cho phép nhiều request trên ít connection. Cần request counter/RPS và latency thay vì suy từ connection count.

### Bài 10 — Thiết kế baseline trước tuning

Một nhóm muốn thay `worker_processes`, `worker_connections`, upstream keepalive và timeout cùng lúc.

**Gợi ý:** Lưu baseline, chọn giả thuyết, đo một nhóm biến mỗi lần, chạy lại workload giống nhau và so sánh p95/p99, successful RPS, error rate cùng tài nguyên.

## 20. Checklist trước khi chỉnh cấu hình Nginx

- **SLO:** Đã định nghĩa latency, successful throughput và error rate mục tiêu chưa?
- **Measurement point:** Đang đo từ client, Nginx, upstream hay backend? Mốc bắt đầu/kết thúc có rõ không?
- **Latency:** Có p50, p95, p99 và đủ mẫu không?
- **Throughput:** Có offered RPS, completed/successful RPS và bytes/s không?
- **Errors:** Có phân loại 4xx, 5xx, 499, timeout, connect failure và lỗi nghiệp vụ không?
- **Nginx log:** Có `$request_time`, `$upstream_connect_time`, `$upstream_header_time`, `$upstream_response_time`, `$upstream_status`, `$upstream_addr` không?
- **Cache:** Có tách HIT/MISS/BYPASS/EXPIRED và cache eligible requests không?
- **Status:** Có `stub_status` nội bộ hoặc metric tương đương không? Có tính rate bằng delta counter không?
- **Máy chủ:** Đã quan sát CPU, memory, file descriptor, run queue, disk, NIC và socket drops chưa?
- **Backend:** Có app latency, queue, database/dependency metrics và request correlation ID không?
- **Load test:** Workload, payload, headers, TLS, connection reuse, cache state và offered rate có đại diện không?
- **Generator:** Máy tạo tải có đủ CPU/network và không phải bottleneck không?
- **Repeatability:** Có warm-up, steady-state, cooldown và nhiều lần chạy không?
- **Change isolation:** Mỗi lần chỉ thay một nhóm biến có giả thuyết rõ không?
- **Rollback:** Có baseline và cấu hình trước thay đổi để khôi phục không?

## 21. Tổng kết

1. **Đo trước khi tuning.** Hiệu năng phải được đánh giá trên toàn tuyến client → Nginx → upstream → dependency.
2. **Latency cần percentile.** p50 mô tả median; p95/p99 làm lộ tail latency mà average có thể che khuất.
3. **Throughput không chỉ là RPS.** Ghi cả successful RPS, bytes/s, offered load và concurrency.
4. **Error rate phải có định nghĩa.** Tách 4xx, 5xx, 499, timeout, transport failure và lỗi nghiệp vụ.
5. **Nginx access log là nguồn timing quan trọng.** Đọc `$request_time` cùng upstream connect/header/response time để khoanh vùng.
6. **`stub_status` là counter và snapshot connection.** Tính RPS bằng delta counter; nó không cung cấp percentile hoặc upstream timing.
7. **Đo cả hệ điều hành và backend.** CPU, queue, network, disk, database và dependency đều có thể là bottleneck.
8. **Load test phải lặp lại được.** Dùng workload gần production, warm-up, steady state, ramp theo nấc và kiểm tra generator.
9. **Tìm điểm bão hòa bằng latency, throughput và errors cùng lúc.** Không tối ưu một metric rồi bỏ qua SLO khác.
10. **Thay đổi có giả thuyết và baseline.** Thử từng nhóm cấu hình, chạy lại cùng workload và chỉ giữ thay đổi có bằng chứng.

Nginx chỉ là một chặng trong đường đi của request. Đo đúng mốc, phân tích percentile, throughput và lỗi, rồi đối chiếu upstream/backend sẽ giúp xác định nơi cần tối ưu. Mọi thay đổi cấu hình cần chứng minh được bằng phép đo trước/sau trong điều kiện tương đương.

**Tài liệu tham khảo chính thức:**

- [Nginx log module — access_log và log_format](https://nginx.org/en/docs/http/ngx_http_log_module.html)
- [Nginx core module — request processing variables](https://nginx.org/en/docs/http/ngx_http_core_module.html#variables)
- [Nginx stub status module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html)
- [Nginx upstream module — upstream timing variables](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [Nginx proxy module — proxy timeouts and buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [wrk — HTTP benchmarking tool](https://github.com/wg/wrk)
- [k6 documentation — load testing](https://grafana.com/docs/k6/latest/)
