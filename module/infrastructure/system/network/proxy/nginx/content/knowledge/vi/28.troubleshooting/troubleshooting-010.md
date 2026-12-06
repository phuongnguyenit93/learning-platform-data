# Lỗi 504 và cách xác định chặng đang vượt thời gian chờ

Trong module **NETWORK_PROXY_NGINX**, Nginx nhận request từ client rồi chuyển tới upstream. Khi một request kéo dài quá lâu, client có thể nhận **504 Gateway Timeout**. Mã 504 cho biết một gateway/proxy không nhận được phản hồi kịp thời từ upstream theo timeout đang áp dụng. Nó chưa nói rõ chặng nào chậm, backend có bị treo hay không, hay một gateway phía trước Nginx đã tự hết thời gian chờ.

Muốn xử lý đúng, cần tách đường đi thành các chặng: client tới load balancer/CDN, load balancer tới Nginx, Nginx thiết lập kết nối upstream, Nginx gửi request, backend xử lý và đọc dependency, rồi Nginx nhận response header/body và trả về client. Mỗi chặng có timeout và log riêng. Một request có thể mất thời gian ở DNS, TCP connect, TLS handshake, hàng đợi connection, xử lý ứng dụng, truy vấn database hoặc chờ dữ liệu tiếp theo trong một response stream.

Nginx cung cấp các biến timing như `$upstream_connect_time`, `$upstream_header_time`, `$upstream_response_time` và `$request_time`. Kết hợp chúng với error log, request ID, client timing và application trace sẽ giúp xác định giai đoạn đáng nghi. **Đừng tăng mọi timeout ngay khi thấy 504.** Trước hết phải xác định ai tạo status 504, timeout directive nào hết hạn và backend đang chờ điều gì.

Bài học tập trung vào **lỗi 504 và cách xác định chặng đang vượt thời gian chờ**, gồm phân biệt 504 do Nginx/upstream/load balancer, semantics của proxy timeout, đọc upstream timing, thiết kế deadline giữa các lớp, retry/failover, slow header/body, database và dependency latency, cùng một lab tái hiện các tình huống. Nội dung gắn với Nginx reverse proxy, upstream, load balancing, logging, observability và chẩn đoán backend.

Sau bài này, bạn có thể:

- Giải thích 504 Gateway Timeout và phân biệt nó với 502, 503, 499.
- Xác định gateway nào đã tạo response 504.
- Phân biệt timeout khi connect, gửi request, chờ response header và đọc response body.
- Hiểu proxy_connect_timeout, proxy_send_timeout và proxy_read_timeout.
- Đọc upstream timing variables và error log theo request ID.
- Phân biệt thời gian ở Nginx với thời gian xử lý bên trong ứng dụng.
- Dùng curl timing để tách DNS, TCP connect, TLS handshake, first byte và total time.
- Xây dựng timeout/deadline budget giữa client, load balancer, Nginx và backend.
- Xác định khi nào retry/failover có ích và khi nào chỉ làm tăng tải.
- Điều tra slow database query, connection pool, queue và dependency bên ngoài.
- Kiểm thử response header chậm, body chậm và upstream timeout trong lab.
- Chọn biện pháp khắc phục dựa trên bằng chứng thay vì tăng timeout theo cảm tính.

## 1. 504 có nghĩa gì?

### 1.1. Vai trò của gateway

HTTP 504 Gateway Timeout là status cho biết một server đang hoạt động như gateway hoặc proxy không nhận được phản hồi kịp thời từ server upstream cần thiết để hoàn tất request. Trong kiến trúc Nginx, Nginx có thể tự tạo 504 khi một thao tác với upstream vượt timeout.

Ví dụ:

1. Client gửi request tới Nginx.
2. Nginx kết nối được backend.
3. Backend mất 40 giây để xử lý.
4. Nginx có proxy_read_timeout là 30 giây.
5. Backend chưa gửi response header hoặc dữ liệu tiếp theo trong khoảng timeout.
6. Nginx kết thúc thao tác và thường trả 504 nếu response chưa bắt đầu gửi tới client.

504 không tự chứng minh backend đã crash. Backend có thể vẫn chạy nhưng đang chờ database, khóa, connection pool, queue hoặc dịch vụ bên ngoài.

### 1.2. 504 có thể đến từ nhiều lớp

Một hệ thống có thể có nhiều proxy:

```mermaid
flowchart LR
    C[Client] --> E[CDN / External LB]
    E --> N[Nginx]
    N --> U[Application upstream]
    U --> D[Database / Cache / External API]
    D --> U
    U --> N
    N --> E
    E --> C
```

Một 504 có thể được tạo bởi:

- CDN hoặc external load balancer khi chờ Nginx.
- Nginx khi chờ upstream.
- Một proxy/gateway nằm bên trong backend.
- Chính ứng dụng nếu nó chủ động trả HTTP 504 sau khi dependency timeout.

Vì vậy, bước đầu tiên là xác định response đến từ lớp nào. Kiểm tra response headers, body/error page, request ID, access log của Nginx và log của load balancer. Nếu client nhận 504 nhưng Nginx không có access log tương ứng, hãy kiểm tra lớp phía trước hoặc request chưa tới Nginx.

### 1.3. Phân biệt 502, 503, 504 và 499

| Mã | Ý nghĩa thường gặp | Dấu hiệu cần xem |
|---|---|---|
| 502 Bad Gateway | Kết nối upstream thất bại, upstream đóng sớm hoặc response không hợp lệ | connection refused/reset, invalid header |
| 503 Service Unavailable | Dịch vụ chủ động báo không sẵn sàng hoặc không còn upstream phù hợp | readiness, maintenance, capacity |
| 504 Gateway Timeout | Gateway không nhận được phản hồi upstream trong timeout | timeout phase, timing variables |
| 499 (Nginx log) | Client đóng request trước khi Nginx hoàn tất | client deadline, abort, network |

499 là status log nội bộ thường gặp của Nginx, không phải HTTP response chuẩn mà Nginx gửi tới client. Nếu client đã đóng kết nối, Nginx không còn client để gửi status.

### 1.4. 504 do upstream trả về và 504 do Nginx tạo

Hai trường hợp có thể cùng hiện status 504 trong access log:

- **Upstream trả HTTP 504:** backend/gateway phía sau đã gửi response HTTP hợp lệ. Nginx có thể chuyển tiếp status này.
- **Nginx tự tạo 504:** Nginx không nhận được dữ liệu upstream đúng thời hạn. Error log thường có thông báo upstream timed out.

Dùng `$upstream_status`, error log và backend logs để phân biệt. Nếu upstream_status là 504 nhưng không có dòng upstream timed out tương ứng, backend có thể đã trả 504. Nếu error log chỉ rõ timeout trong khi connect/read/send, Nginx nhiều khả năng là nơi tạo lỗi.

### 1.5. Response đã bắt đầu gửi thì sao?

Nginx chỉ có thể tạo một response lỗi mới khi chưa gửi response header cho client. Nếu upstream đã gửi header hoặc một phần body và sau đó ngừng gửi, Nginx không thể thay phần response đã gửi bằng trang 504 khác. Client có thể nhận body thiếu hoặc connection bị đóng.

Vì vậy, test **chậm trước response header** khác với test **chậm giữa các chunk body**.

## 2. Bản đồ các chặng và điểm đo

### 2.1. Các chặng trong một request

| Chặng | Hoạt động | Nơi thường có bằng chứng |
|---|---|---|
| Client → DNS | Phân giải hostname | curl time_namelookup, resolver log |
| Client → LB/CDN | TCP/TLS tới edge | client timing, LB access log |
| LB → Nginx | Kết nối tới Nginx | LB target metrics, Nginx access log |
| Nginx → upstream | Thiết lập TCP/TLS/socket | error log, upstream_connect_time |
| Nginx gửi request | Gửi header/body tới backend | error log, upstream application log |
| Backend xử lý | Queue, code, DB, cache, external API | distributed trace, application metrics |
| Upstream trả header | Backend bắt đầu response | upstream_header_time |
| Upstream trả body | Nginx nhận response | upstream_response_time |
| Nginx trả client | Gửi response ra ngoài | request_time, client timing |

Không phải mọi chặng đều được đo trực tiếp bởi Nginx. Nginx nhìn thấy tổng thời gian giao tiếp với upstream; nó không tự biết database query bên trong backend mất bao lâu nếu ứng dụng không phát trace/metric.

### 2.2. Xác định phạm vi sự cố

Trước khi xem từng request, hãy hỏi:

- 504 xảy ra trên mọi route hay chỉ một API?
- Chỉ một upstream server hay toàn bộ pool?
- Chỉ một vùng/availability zone hay mọi nơi?
- Chỉ request lớn, query nặng hoặc user cụ thể?
- Bắt đầu sau deployment, traffic spike hay thay đổi dependency?
- Tỷ lệ lỗi tăng theo concurrency hay xuất hiện cả khi tải thấp?
- Client nhận 504 ở một thời điểm cố định hay thời gian biến thiên?

Nếu chỉ một route bị ảnh hưởng, tập trung vào location, backend handler và dependency của route đó. Nếu mọi route cùng bị chậm, kiểm tra tài nguyên Nginx, network, load balancer hoặc dependency dùng chung.

### 2.3. Dùng request ID xuyên suốt

Tạo hoặc tiếp nhận request ID đáng tin cậy tại edge và chuyển tiếp tới backend:

```nginx
location /api/ {
    proxy_set_header X-Request-ID $request_id;
    proxy_pass http://api_backend;
}
```

Ghi request ID trong Nginx access log và application log. Nếu có nhiều proxy, quy định rõ lớp nào tạo ID và lớp nào chỉ chuyển tiếp ID đã được tin cậy. Không dùng request ID làm credential hoặc authorization token.

### 2.4. Không chỉ nhìn dashboard tổng hợp

Một biểu đồ 504 tăng cho biết có vấn đề nhưng chưa chỉ ra chặng. Chọn một request ID cụ thể, lấy access log/error log, upstream timing và application trace cùng khoảng thời gian. Sau đó so sánh với request thành công cùng route, payload và backend.

## 3. Ba timeout HTTP proxy quan trọng

### 3.1. proxy_connect_timeout

`proxy_connect_timeout` giới hạn thời gian thiết lập kết nối tới upstream:

```nginx
location /api/ {
    proxy_connect_timeout 3s;
    proxy_pass http://api_backend;
}
```

Nó áp dụng cho giai đoạn connect, không phải thời gian ứng dụng xử lý request. TCP connection có thể thất bại tức thì với connection refused hoặc mất nhiều thời gian nếu packet bị drop/route không phản hồi.

Với HTTPS upstream, thời gian kết nối được ghi nhận có thể bao gồm TLS handshake theo cách Nginx đo upstream connection. Vì vậy, nếu connect time cao, kiểm tra cả network handshake và TLS negotiation.

### 3.2. proxy_send_timeout

`proxy_send_timeout` đặt khoảng thời gian tối đa giữa hai lần ghi liên tiếp khi Nginx gửi request tới upstream:

```nginx
location /upload/ {
    proxy_send_timeout 30s;
    proxy_pass http://upload_backend;
}
```

Nó không phải tổng thời gian để gửi toàn bộ request body. Nếu backend đọc request body quá chậm, Nginx có thể không ghi được dữ liệu tiếp theo trong khoảng timeout.

Tình huống này dễ gặp với upload lớn, backend bị nghẽn hoặc request body buffering/temp storage có vấn đề. Xem error log để biết timeout xảy ra while sending request to upstream.

### 3.3. proxy_read_timeout

`proxy_read_timeout` đặt khoảng thời gian tối đa giữa hai lần đọc liên tiếp từ upstream:

```nginx
location /reports/ {
    proxy_read_timeout 60s;
    proxy_pass http://report_backend;
}
```

Đây là directive thường được nhắc tới khi backend xử lý lâu trước khi gửi response. Nếu Nginx đã kết nối và gửi request nhưng backend không gửi dữ liệu tiếp theo trong khoảng timeout, Nginx có thể trả 504.

**Đây không phải deadline tổng của response.** Nếu backend gửi một chunk mỗi 20 giây và proxy_read_timeout là 30 giây, response có thể kéo dài hơn 30 giây tổng mà không vượt idle interval. Nếu backend im lặng 31 giây giữa hai lần gửi, Nginx có thể timeout.

### 3.4. Các timeout không thay thế nhau

| Directive | Giai đoạn | Câu hỏi chẩn đoán |
|---|---|---|
| proxy_connect_timeout | Thiết lập kết nối upstream | Nginx có kết nối được backend đúng hạn không? |
| proxy_send_timeout | Gửi request tới upstream | Backend có đọc request đủ nhanh không? |
| proxy_read_timeout | Đọc response từ upstream | Backend có gửi dữ liệu tiếp theo đủ nhanh không? |

Không tăng cả ba chỉ vì thấy 504. Một request có thể không đi qua giai đoạn send chậm, trong khi read timeout mới là nguyên nhân.

### 3.5. Giá trị mặc định và giới hạn

Các timeout proxy HTTP phổ biến có mặc định 60 giây trong Nginx. Hãy kiểm tra tài liệu đúng phiên bản và cấu hình hiệu lực của instance, vì directive có thể được đặt ở http/server/location hoặc kế thừa từ include khác.

`proxy_connect_timeout` thường không thể vượt quá khoảng 75 giây do giới hạn của hệ điều hành. Tránh đặt timeout rất dài chỉ để làm lỗi biến mất; điều đó có thể giữ connection và worker lâu hơn, làm tăng số request đang chờ.

### 3.6. Timeout phía client khác timeout phía upstream

Các directive như `client_header_timeout` và `client_body_timeout` kiểm soát thời gian Nginx chờ dữ liệu từ client. `send_timeout` kiểm soát khoảng thời gian giữa các lần ghi response tới client. Chúng không phải proxy_read_timeout.

Nếu Nginx đang chờ client upload request body, vấn đề nằm ở chiều client → Nginx. Nếu Nginx đã gửi request tới backend và chờ backend trả response, kiểm tra timeout upstream.

## 4. Đọc upstream timing variables

### 4.1. Bộ biến cơ bản

Một access log có thể ghi:

```nginx
log_format upstream_timing
    'time="$time_iso8601" '
    'request_id="$request_id" '
    'host="$host" uri="$uri" '
    'status=$status request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_header_time="$upstream_header_time" '
    'upstream_response_time="$upstream_response_time"';

access_log /var/log/nginx/upstream-timing.log upstream_timing;
```

Dùng `$uri` thay vì `$request` khi không muốn ghi query string vào log. Query có thể chứa token hoặc dữ liệu cá nhân.

### 4.2. $upstream_connect_time

Thời gian thiết lập kết nối tới upstream server. Nếu giá trị cao hoặc gần timeout, điều tra:

- DNS/resolution nếu upstream dùng hostname động.
- TCP route/firewall/security group.
- SYN retransmission hoặc packet loss.
- Backend accept queue và file descriptor.
- TLS handshake và certificate validation nếu upstream HTTPS.
- Connection reuse/keepalive behavior.

Nếu connect time nhỏ nhưng header time lớn, khả năng cao Nginx kết nối được nhưng phải chờ backend xử lý trước khi trả header.

### 4.3. $upstream_header_time

Thời gian nhận response header từ upstream. Giá trị cao thường gợi ý backend chậm trước khi bắt đầu response hoặc một dependency phía sau đang chờ.

Có thể liên quan:

- Request queue trong application server.
- Thread/worker pool cạn.
- Connection pool database hết.
- Query chậm hoặc lock contention.
- External API chậm.
- GC pause hoặc CPU throttling.
- Cold start/cache miss.

Timing này không tự chỉ ra database là nguyên nhân. Cần application trace để phân tách thời gian handler, query và dependency.

### 4.4. $upstream_response_time

Thời gian nhận response từ upstream. Nếu header time thấp nhưng response time cao, phần body có thể mất lâu để truyền, backend stream chậm hoặc payload lớn.

Kiểm tra kích thước response, tốc độ sinh dữ liệu, network throughput, buffering và khoảng nghỉ giữa các chunk. Với streaming, đo inter-chunk gap thay vì chỉ nhìn tổng thời gian.

### 4.5. $request_time

Thời gian xử lý request tại Nginx, từ lúc đọc byte đầu tiên của request client tới khi ghi log sau khi response hoàn tất. Giá trị này có thể bao gồm thời gian chờ upstream và gửi response ra client.

Nếu request_time lớn hơn upstream_response_time đáng kể, điều tra các phần ngoài upstream như client gửi request chậm, client nhận response chậm, buffering hoặc các phase trước/sau proxy. Không lấy phép trừ hai giá trị làm số đo chính xác của một chặng nếu chưa xét semantics và buffering.

### 4.6. Các biến có thể chứa nhiều lần thử

Khi Nginx thử nhiều upstream peer, các biến như upstream_addr, upstream_status và upstream timing có thể chứa nhiều giá trị. Các giá trị được phân tách bằng dấu phẩy hoặc dấu hai chấm tùy cách chuyển giữa server/group/attempt.

Ví dụ log có thể cho thấy primary timeout rồi backup trả 200. Nếu chỉ nhìn status cuối là 200, bạn có thể bỏ sót backend primary đang lỗi. Giữ nguyên toàn bộ chuỗi attempt trong log và đối chiếu thứ tự với error log.

### 4.7. Giá trị rỗng hoặc dấu gạch ngang

Một số request không đi tới upstream, chẳng hạn health endpoint được trả trực tiếp bởi Nginx. Khi đó upstream fields có thể rỗng hoặc là dấu gạch ngang. Không xem đây là log hỏng; kiểm tra route có proxy_pass hay không.

## 5. Đọc error log theo giai đoạn timeout

### 5.1. Timeout khi connect

Thông báo thường có dạng:

```text
upstream timed out (110: Connection timed out) while connecting to upstream
```

Nginx chưa hoàn tất kết nối tới backend. Kiểm tra địa chỉ/port, network path, firewall, SYN retransmission, accept backlog và TLS handshake nếu dùng HTTPS upstream.

### 5.2. Timeout khi gửi request

Thông báo thường có dạng:

```text
upstream timed out (110: Connection timed out) while sending request to upstream
```

Nginx đã kết nối nhưng không thể tiếp tục ghi request tới upstream đúng hạn. Kiểm tra backend có đọc request body không, server đang quá tải, request upload lớn hay flow control/socket buffer bị nghẽn.

### 5.3. Timeout khi chờ response header

Thông báo thường có dạng:

```text
upstream timed out (110: Connection timed out) while reading response header from upstream
```

Đây là dấu hiệu phổ biến của backend chưa bắt đầu response kịp thời. Kiểm tra queue, application handler, database, lock, connection pool, external API và deadline bên trong service.

### 5.4. Timeout khi đọc response body

Thông báo có thể cho biết Nginx timeout while reading upstream. Backend có thể đã gửi header và một phần body nhưng sau đó im lặng quá lâu.

Nếu response đã bắt đầu gửi cho client, Nginx không thể đổi status thành 504 một cách sạch sẽ. Client có thể nhận body bị cắt hoặc connection đóng.

### 5.5. Không phải mọi 504 đều có error log upstream timed out

Nếu upstream tự trả HTTP 504, Nginx có thể ghi access log status 504 mà không có lỗi timeout do Nginx tạo. Nếu CDN/LB phía trước trả 504, Nginx có thể không nhận request hoặc không ghi một request tương ứng.

Phải đối chiếu log ở tất cả proxy hop và request ID.

## 6. Dùng curl để đo phía client

### 6.1. Các mốc thời gian của curl

curl hỗ trợ các biến trong `-w` để đo:

| Biến | Ý nghĩa |
|---|---|
| time_namelookup | Thời gian phân giải hostname |
| time_connect | Thời gian tới khi TCP connect hoàn tất |
| time_appconnect | Thời gian hoàn tất TLS handshake |
| time_pretransfer | Thời điểm sẵn sàng bắt đầu transfer |
| time_starttransfer | Thời gian tới byte response đầu tiên |
| time_total | Tổng thời gian hoàn tất transfer |

Ví dụ:

```bash
curl -sS -o /dev/null \
  -w 'code=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://app.example.test/api/health
```

Các mốc này đo từ client tới endpoint công khai. Nếu endpoint có CDN/LB/Nginx/backend, time_starttransfer là tổng thời gian tới byte đầu tiên từ toàn bộ đường đi, không phải thời gian riêng backend.

### 6.2. Giới hạn tổng thời gian client

Dùng `--max-time` để đặt deadline tổng cho curl:

```bash
curl --max-time 20 -i https://app.example.test/api/report
```

Nếu client timeout trước Nginx, Nginx có thể log 499 khi phát hiện client đóng kết nối. Nếu Nginx timeout upstream trước, client có thể nhận 504. So sánh client deadline và Nginx logs để xác định bên nào kết thúc trước.

### 6.3. Kiểm tra hostname và IP riêng

Dùng `--resolve` để giữ hostname/SNI nhưng kết nối tới IP test:

```bash
curl --resolve app.test:18445:127.0.0.1 \
  --cacert ./test-ca.pem \
  https://app.test:18445/api/health
```

Cách này hữu ích khi test local TLS mà không thay DNS. Không dùng `-k` để xác nhận certificate verification; tùy chọn đó bỏ qua kiểm tra chứng thư.

### 6.4. So sánh response chậm và client chậm

Nếu curl time_starttransfer cao, backend/proxy có thể chậm trước byte đầu tiên. Nếu first byte nhanh nhưng time_total cao, body truyền lâu hoặc client đọc chậm. Đối chiếu upstream_header_time/upstream_response_time để biết phần chậm xuất hiện trước hay trong body.

## 7. Xác định backend chậm ở đâu

### 7.1. Nginx không nhìn thấy nội bộ handler

Nginx chỉ đo giao tiếp với upstream. Một backend có thể nhận request ngay nhưng mất thời gian trong:

- Request queue.
- Worker/thread pool.
- Authentication middleware.
- Database pool acquisition.
- SQL query hoặc lock.
- Cache miss.
- External API call.
- Serialization và tạo response.
- Ghi log/telemetry đồng bộ.

Cần application tracing hoặc log timing theo từng phase. Dùng cùng request ID để nối trace với Nginx access log.

### 7.2. Database query chậm

Nếu trace cho thấy thời gian lớn nằm ở database:

- Xem query plan và index.
- Kiểm tra lock/wait và transaction kéo dài.
- Kiểm tra connection pool exhaustion.
- Kiểm tra số query trên một request (N+1).
- Kiểm tra database CPU/IO và replica lag.
- Đặt statement timeout phù hợp.
- Phân trang hoặc chuyển tác vụ lớn sang job bất đồng bộ.

Không chỉ tăng proxy_read_timeout khi một query vốn dự kiến 100 ms lại mất 30 giây do lock hoặc thiếu index.

### 7.3. Connection pool cạn

Nếu application chờ connection pool, request chưa chạy query vẫn có thể tiêu thụ worker. Kiểm tra:

- Active/idle/waiting connection.
- Pool max size và queue wait.
- Thời gian giữ connection.
- Connection leak.
- Database max connections.
- Số replicas nhân với pool size.

Tăng pool size thiếu tính toán có thể làm database quá tải hơn. Cần cân bằng tổng connection từ tất cả instance.

### 7.4. External API chậm

Một backend có thể chờ payment, identity, search hoặc service khác. Dùng timeout riêng cho từng dependency, deadline propagation và circuit breaker ở application. Không để một dependency chậm giữ request vô hạn.

### 7.5. CPU throttling và queue saturation

Trong container/Kubernetes, CPU limit quá thấp có thể khiến handler chậm dù host còn CPU. Queue và worker pool cũng có thể đầy. Kiểm tra CPU throttling, memory pressure, GC pause, restart count, queue depth và concurrency.

### 7.6. Network và TLS

Nếu upstream_connect_time cao, kiểm tra packet loss, route, DNS, TLS handshake, certificate validation và connection reuse. Nếu connect nhanh nhưng header chậm, network connect không phải nghi phạm chính; tập trung vào backend processing và dependencies.

## 8. Thiết kế timeout budget giữa các lớp

### 8.1. Deadline và idle timeout khác nhau

Một deadline tổng giới hạn thời gian tối đa cho cả operation. Một idle timeout giới hạn khoảng thời gian không có tiến triển giữa hai lần I/O.

`proxy_read_timeout` là idle interval giữa các lần đọc upstream, không phải deadline tổng. Client max-time thường là tổng thời gian transfer. Load balancer có thể có idle timeout hoặc response timeout theo semantics riêng.

Không so sánh các con số mà không hiểu chúng đo điều gì.

### 8.2. Một ví dụ budget cho API ngắn

Giả sử API có deadline nghiệp vụ 20 giây:

| Lớp | Ví dụ cấu hình | Vai trò |
|---|---:|---|
| Application deadline | 20s | Ngừng xử lý khi vượt deadline |
| Nginx proxy_read_timeout | 24s | Cho phép app trả lỗi có kiểm soát trước idle timeout |
| External LB response/idle timeout | 28s | Không cắt request trước Nginx |
| Client deadline | 32s | Cho phép nhận response lỗi từ gateway |

Đây chỉ là ví dụ. Vì proxy_read_timeout là idle timeout, nó không thay thế application deadline 20 giây. Nếu backend gửi heartbeat đều đặn, tổng thời gian có thể vượt 24 giây. Cần deadline tổng trong ứng dụng và deadline ở client.

### 8.3. Timeout phải có margin

Các lớp timeout cần khoảng đệm để lớp bên trong có thể trả lỗi có ý nghĩa trước khi lớp bên ngoài đóng kết nối. Nếu external LB timeout thấp hơn Nginx timeout, client có thể nhận 504 từ LB trước khi Nginx ghi lỗi upstream.

Nếu client timeout ngắn hơn mọi gateway, Nginx có thể ghi 499 và backend vẫn tiếp tục xử lý nếu ứng dụng không hủy công việc.

### 8.4. Propagate deadline tới backend

Nếu kiến trúc hỗ trợ, truyền deadline/remaining budget tới application bằng header được gateway kiểm soát hoặc metadata giao thức. Backend nên tính thời gian còn lại trước khi gọi database/external API, thay vì bắt đầu một operation biết chắc client đã hết deadline.

Không tin deadline header do client tùy ý gửi nếu nó ảnh hưởng resource policy. Nginx hoặc trusted edge cần ghi đè header đó.

### 8.5. Streaming và heartbeat

Với WebSocket, gRPC streaming hoặc SSE, idle timeout có thể được duy trì bằng heartbeat/keepalive phù hợp. Tuy nhiên heartbeat không thay thế giới hạn thời gian session và không bảo đảm client vẫn còn quan tâm. Thiết kế reconnect/resume và close semantics rõ ràng.

## 9. Retry và failover khi gặp 504

### 9.1. proxy_next_upstream

Nginx có thể chuyển request sang upstream khác theo policy:

```nginx
location /api/ {
    proxy_connect_timeout 2s;
    proxy_send_timeout 15s;
    proxy_read_timeout 20s;

    proxy_next_upstream error timeout http_502 http_503 http_504;
    proxy_next_upstream_tries 2;
    proxy_next_upstream_timeout 5s;

    proxy_pass http://api_backend;
}
```

Retry có thể hữu ích khi một peer tạm thời không kết nối được hoặc timeout trước khi response bắt đầu gửi tới client. Nó không bảo đảm mọi request sẽ được thử lại và không thay thế health check.

### 9.2. Response đã gửi thì không thể retry sạch

Nếu Nginx đã gửi response header/body cho client, nó không thể đổi sang response từ upstream khác. Khi backend chậm giữa body, client có thể thấy response bị truncate thay vì nhận một response 504 đầy đủ.

### 9.3. Request không idempotent

POST/PATCH có thể tạo side effect. Nếu backend đã commit nhưng response bị mất, retry sang backend khác có thể thực hiện thao tác lần hai. Chỉ retry khi semantics cho phép hoặc application có idempotency key/transaction protection.

### 9.4. Retry storm

Nếu tất cả request timeout rồi retry cùng lúc, backup có thể quá tải. Giới hạn số lần thử, tổng retry window, concurrency và client retry. Dùng exponential backoff với jitter ở client; cân nhắc circuit breaker/bulkhead trong application.

### 9.5. Retry không chữa backend chậm đồng loạt

Nếu tất cả backend cùng chờ một database chậm, retry chỉ chuyển tải giữa các peer mà không giảm nguyên nhân. Trước khi bật retry rộng, xác định lỗi là instance-specific hay dependency-wide.

## 10. Cấu hình logging để tìm chặng timeout

### 10.1. Access log cho upstream timing

```nginx
log_format timeout_diag
    'time="$time_iso8601" '
    'request_id="$request_id" '
    'host="$host" method="$request_method" uri="$uri" '
    'status=$status request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_header_time="$upstream_header_time" '
    'upstream_response_time="$upstream_response_time"';

access_log /var/log/nginx/timeout-diag.log timeout_diag;
```

### 10.2. Error log

Trong staging hoặc thời gian điều tra có kiểm soát:

```nginx
error_log /var/log/nginx/error.log info;
```

Error log ở mức info có thể giúp thấy lỗi upstream. Không bật debug log rộng trong production nếu chưa đánh giá volume và dữ liệu nhạy cảm. Sau điều tra, đưa mức log về policy vận hành.

### 10.3. Log không ghi query secret

Dùng `$uri` thay vì `$request_uri` hoặc `$request` nếu query có thể chứa token/PII. Nếu cần query để debug, chỉ ghi các tham số allowlisted đã redact.

Không log Authorization, Cookie, bearer token, password hoặc request body nhạy cảm. Log request ID, status, timings và upstream address thường đủ để bắt đầu điều tra.

### 10.4. Nhiều upstream attempt

Khi retry, giữ nguyên các giá trị upstream trong access log. So sánh từng attempt với error log theo timestamp và request ID. Một request status 200 cuối cùng vẫn có thể chứa một lần upstream timeout trước đó.

### 10.5. Metrics nên có

Theo dõi theo route/upstream/version:

- Tỷ lệ 504 và 502.
- p50/p95/p99 request latency.
- Upstream connect/header/response time.
- Số request đang hoạt động.
- Upstream peer failure/retry.
- Backend queue depth và worker saturation.
- Database pool wait/query duration.
- Dependency latency/error.
- Client abort/499.
- Nginx CPU, memory, file descriptors và network errors.

## 11. Quy trình chẩn đoán 504 từng bước

### Bước 1: Xác nhận gateway trả 504

Thu thập response headers/body, request ID, timestamp và route. Xác định response đến từ CDN/LB, Nginx hay backend. Kiểm tra Nginx access log có request tương ứng không.

### Bước 2: Tìm access log theo request ID

Lấy status, request_time, upstream_addr, upstream_status, upstream_connect_time, upstream_header_time và upstream_response_time. Nếu không có upstream address, request có thể chưa proxy hoặc lỗi trước upstream.

### Bước 3: Đọc error log cùng thời điểm

Tìm cụm while connecting, while sending request hoặc while reading response header/upstream. Ghi lại upstream address và lỗi hệ điều hành.

### Bước 4: So sánh request thành công cùng route

Chọn request gần thời điểm, cùng method/payload/backend nếu có. So sánh connect/header/response timing. Một request thành công với header time thấp và request lỗi với header time gần timeout gợi ý backend processing/queue.

### Bước 5: Xem application trace

Dùng request ID để tìm:

- Queue wait.
- Handler duration.
- Database pool wait/query duration.
- External dependency call.
- Serialization/body streaming.
- Exception/retry.

Nếu không có trace, thêm phase timing có cấu trúc trong ứng dụng.

### Bước 6: Kiểm tra dependency

Đối chiếu database, cache, message broker, DNS, service mesh và external API. Tìm saturation, latency spike, connection exhaustion, lock wait và deploy/change cùng thời điểm.

### Bước 7: Kiểm tra timeout budget

So sánh application deadline, Nginx timeout, LB idle/response timeout và client deadline. Xác định timeout nào hết trước và có phù hợp semantics không.

### Bước 8: Chọn biện pháp khắc phục

Sửa nguyên nhân gốc trước: query, pool, queue, capacity, network, dependency hoặc streaming. Chỉ tăng timeout nếu operation hợp lệ cần thời gian dài hơn và các lớp khác có budget tương ứng.

### Bước 9: Kiểm thử và rollout

Tái hiện lỗi trong staging, thêm regression test, chạy candidate config, rollout có kiểm soát và theo dõi timing/status sau deploy.

## 12. Lab: tái hiện 504 ở response header và body

Lab tạo một Python backend với các endpoint phản hồi nhanh, chậm trước header và chậm giữa các chunk. Nginx proxy ở port riêng, có proxy_read_timeout ngắn để quan sát lỗi.

**Yêu cầu:** Linux lab có Nginx với HTTP proxy module, Python 3 và curl. Dùng Nginx port 18085, backend port 19092. File nằm trong `/tmp/nginx-504-lab`. Chỉ bind loopback; không dùng PID/config/log path của Nginx production.

### 12.1. Tạo thư mục

```bash
mkdir -p /tmp/nginx-504-lab/logs
```

### 12.2. Tạo Python backend

Lưu file `/tmp/nginx-504-lab/backend.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
import json
import time
import sys

PORT = 19092

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        path = urlsplit(self.path).path
        print("method=%s path=%s" % (self.command, path), flush=True)

    def send_json(self, status, value):
        body = json.dumps(value).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)
        self.wfile.flush()
        self.close_connection = True

    def do_GET(self):
        parsed = urlsplit(self.path)
        query = parse_qs(parsed.query)

        if parsed.path == "/ok":
            self.send_json(200, {"result": "ok"})
            return

        if parsed.path == "/delay-header":
            seconds = float(query.get("seconds", ["5"])[0])
            seconds = max(0, min(seconds, 20))
            time.sleep(seconds)
            self.send_json(200, {
                "result": "header_delayed",
                "seconds": seconds
            })
            return

        if parsed.path == "/slow-body":
            gap = float(query.get("gap", ["5"])[0])
            gap = max(0, min(gap, 20))
            first = b"first-"
            second = b"second"

            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(first) + len(second)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(first)
            self.wfile.flush()
            time.sleep(gap)
            try:
                self.wfile.write(second)
                self.wfile.flush()
            except OSError:
                pass
            self.close_connection = True
            return

        if parsed.path == "/status-504":
            self.send_json(504, {
                "result": "backend_generated_504"
            })
            return

        self.send_json(404, {"error": "not_found"})

server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
server.daemon_threads = True
print("backend listening on 127.0.0.1:%s" % PORT, flush=True)
server.serve_forever()
```

### 12.3. Chạy backend

Mở terminal A:

```bash
python3 /tmp/nginx-504-lab/backend.py
```

Giữ terminal mở trong suốt lab.

### 12.4. Tạo Nginx config

Lưu file `/tmp/nginx-504-lab/nginx.conf`:

```nginx
worker_processes 1;
pid /tmp/nginx-504-lab/nginx.pid;
error_log /tmp/nginx-504-lab/logs/error.log info;
worker_shutdown_timeout 10s;

events {
    worker_connections 256;
}

http {
    log_format timeout_lab
        'time="$time_iso8601" request_id="$request_id" '
        'uri="$uri" status=$status request_time=$request_time '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect_time="$upstream_connect_time" '
        'upstream_header_time="$upstream_header_time" '
        'upstream_response_time="$upstream_response_time"';

    access_log /tmp/nginx-504-lab/logs/access.log timeout_lab;

    upstream slow_backend {
        server 127.0.0.1:19092;
    }

    server {
        listen 127.0.0.1:18085;
        server_name timeout-lab.test;

        location / {
            proxy_connect_timeout 1s;
            proxy_send_timeout 3s;
            proxy_read_timeout 2s;
            proxy_next_upstream off;

            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://slow_backend;
        }
    }
}
```

### 12.5. Kiểm tra và khởi động Nginx

```bash
nginx -t \
  -c /tmp/nginx-504-lab/nginx.conf \
  -p /tmp/nginx-504-lab/
```

Chỉ tiếp tục nếu config test PASS:

```bash
nginx \
  -c /tmp/nginx-504-lab/nginx.conf \
  -p /tmp/nginx-504-lab/
```

### 12.6. Test response nhanh

```bash
curl -i http://127.0.0.1:18085/ok
```

Kết quả mong đợi là HTTP 200. Access log có upstream address và timing nhỏ.

### 12.7. Test backend chậm trước header

```bash
curl -i 'http://127.0.0.1:18085/delay-header?seconds=5'
```

Backend chờ 5 giây trước khi gửi header, trong khi proxy_read_timeout là 2 giây. Nginx thường trả 504. Error log thường cho biết timeout while reading response header from upstream.

Kiểm tra access log: upstream_connect_time thường nhỏ, còn upstream_header_time/upstream_response_time gần timeout hoặc được ghi theo attempt đã timeout. Không dùng một con số riêng lẻ để kết luận database chậm; backend trace mới xác định được phase nội bộ.

### 12.8. Test body có khoảng nghỉ dài

```bash
curl -i 'http://127.0.0.1:18085/slow-body?gap=5'
```

Backend gửi response header và chunk đầu, sau đó chờ 5 giây trước chunk tiếp theo. Khoảng nghỉ vượt proxy_read_timeout 2 giây. Nginx có thể đóng response đang truyền; client thường thấy body thiếu hoặc lỗi transfer thay vì một response 504 mới, vì response header đã bắt đầu gửi.

### 12.9. Phân biệt 504 do backend trả

```bash
curl -i http://127.0.0.1:18085/status-504
```

Backend chủ động trả HTTP 504 ngay lập tức. So sánh access log/error log với test delay-header. Trường hợp này thường không có thông báo Nginx upstream timed out; upstream đã gửi status 504 hợp lệ.

### 12.10. Đo timing phía curl

```bash
curl -sS -o /dev/null \
  -w 'code=%{http_code} connect=%{time_connect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  http://127.0.0.1:18085/ok
```

So sánh với delay-header:

```bash
curl -sS -o /dev/null \
  -w 'code=%{http_code} connect=%{time_connect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  'http://127.0.0.1:18085/delay-header?seconds=5'
```

Curl đo thời gian tới Nginx endpoint. Khi Nginx timeout trước khi upstream trả header, first byte thường gần thời điểm Nginx trả 504.

### 12.11. Kiểm tra error và access log

```bash
tail -n 50 /tmp/nginx-504-lab/logs/error.log
tail -n 50 /tmp/nginx-504-lab/logs/access.log
```

Đối chiếu status, request_time, upstream_addr, upstream_status, connect/header/response time. Tìm các thông báo while reading response header from upstream và while reading upstream.

### 12.12. Thử thay timeout có chủ đích

Trong lab, tăng proxy_read_timeout từ 2s lên 7s, chạy nginx -t rồi reload lab. Test delay-header 5s lại; response dự kiến chuyển thành 200.

Điều này chỉ chứng minh timeout là ngưỡng đã bị vượt. Nó không chứng minh 7 giây là timeout phù hợp cho production. Trước khi tăng timeout thật, cần xác định vì sao backend mất 5 giây và operation có SLA cho phép thời gian đó hay không.

### 12.13. Dừng lab

```bash
nginx -s quit \
  -c /tmp/nginx-504-lab/nginx.conf \
  -p /tmp/nginx-504-lab/
```

Sau khi Nginx thoát, dừng Python backend bằng Ctrl+C ở terminal A. Xác nhận process lab đã dừng trước khi dọn thư mục.

## 13. Những cách khắc phục thường phù hợp

### 13.1. Nếu connect timeout

- Xác minh upstream host/port và DNS resolution.
- Kiểm tra firewall, security group, route và packet loss.
- Kiểm tra backend accept backlog và file descriptor.
- Kiểm tra TLS handshake và upstream certificate.
- Xem backend có đang restart hoặc scale không ổn định.
- Chỉ tăng proxy_connect_timeout nếu network handshake hợp lệ cần thêm thời gian và SLA cho phép.

### 13.2. Nếu send timeout

- Kiểm tra backend có đọc request body không.
- Kiểm tra upload size, buffering và temp disk.
- Kiểm tra application server có bị block hoặc quá tải.
- Kiểm tra socket buffer/network throughput.
- Xem request body có cần upload trực tiếp tới object storage thay vì đi qua app không.

### 13.3. Nếu header timeout

- Dùng trace phân tách queue wait, handler time, DB time và external API time.
- Tối ưu query/index/lock.
- Sửa connection pool exhaustion.
- Giảm N+1 query hoặc gọi dependency tuần tự không cần thiết.
- Giới hạn concurrency và queue.
- Chuyển tác vụ dài sang asynchronous job, trả 202 và cung cấp job status endpoint nếu phù hợp.

### 13.4. Nếu body timeout

- Kiểm tra response generator/stream có bị pause không.
- Kiểm tra backend có flush chunk đúng cách không.
- Đánh giá payload lớn và throughput.
- Với stream, dùng heartbeat phù hợp và giới hạn session.
- Kiểm tra proxy buffering và temp file/disk.
- Thiết kế client resume/reconnect nếu stream bị gián đoạn.

### 13.5. Nếu client abort

- So sánh client deadline với Nginx/LB/backend deadline.
- Kiểm tra browser/SDK retry và user cancellation.
- Hủy backend work khi client disconnect nếu framework hỗ trợ và an toàn.
- Không tiếp tục transaction tốn kém nếu kết quả không còn được dùng, trừ khi nghiệp vụ yêu cầu hoàn tất.
- Tránh retry storm bằng backoff/jitter.

### 13.6. Khi nào nên tăng timeout?

Tăng timeout có thể đúng nếu operation hợp lệ vốn cần thời gian dài, chẳng hạn report lớn hoặc export file. Trước khi tăng:

1. Đo latency distribution và xác định phase chậm.
2. Xác nhận operation có SLA/deadline tương ứng.
3. Đảm bảo backend có capacity giữ request lâu hơn.
4. Đồng bộ timeout giữa Nginx, LB và client.
5. Xem xét giới hạn concurrency để tránh giữ quá nhiều connection.
6. Thêm metric/alert cho duration và timeout rate.
7. Kiểm thử cả success, timeout và client disconnect.

Nếu tác vụ có thể kéo dài vài phút, asynchronous job thường phù hợp hơn một HTTP request đồng bộ giữ connection lâu.

## 14. Bài tập vận dụng có đáp án

### Bài 1. 504 có chứng minh backend crash không?

**Đáp án:** Không. Backend có thể còn sống nhưng không trả dữ liệu trong timeout do queue, query, lock hoặc dependency chậm.

### Bài 2. Connect nhanh, header chậm

upstream_connect_time nhỏ nhưng upstream_header_time gần 30 giây. Nên điều tra ở đâu trước?

**Đáp án:** Backend processing/queue/dependency sau khi kết nối thành công. Dùng application trace để tách handler, database và external API.

### Bài 3. proxy_read_timeout là deadline tổng?

**Đáp án:** Không. Nó giới hạn khoảng thời gian giữa hai lần đọc liên tiếp từ upstream.

### Bài 4. Backend gửi chunk đều

proxy_read_timeout là 20 giây; backend gửi chunk mỗi 15 giây trong 2 phút. Có nhất thiết timeout không?

**Đáp án:** Không nhất thiết. Khoảng nghỉ giữa các lần đọc dưới 20 giây dù tổng response kéo dài 2 phút.

### Bài 5. Error log while connecting

Nginx ghi upstream timed out while connecting to upstream. Kiểm tra giai đoạn nào?

**Đáp án:** Thiết lập kết nối tới upstream: route, firewall, SYN/accept backlog, DNS/TLS handshake theo cấu hình.

### Bài 6. Error log while sending request

Nginx timeout while sending request to upstream. Backend có thể đang gặp vấn đề gì?

**Đáp án:** Backend không đọc request đủ nhanh, server quá tải, upload body lớn hoặc socket/network bị nghẽn.

### Bài 7. Error log while reading response header

Đây thường là dấu hiệu gì?

**Đáp án:** Nginx đã gửi request nhưng chưa nhận được response header đúng hạn; điều tra queue và xử lý bên trong ứng dụng/dependency.

### Bài 8. 504 từ upstream

Backend trả HTTP 504 hợp lệ. Có nhất thiết xuất hiện upstream timed out trong Nginx error log không?

**Đáp án:** Không. Nginx có thể chỉ chuyển tiếp status 504 và ghi upstream_status tương ứng.

### Bài 9. Client timeout trước Nginx

Client deadline ngắn hơn proxy timeout. Nginx có thể ghi status nào?

**Đáp án:** Thường là 499 khi Nginx phát hiện client đóng request trước khi hoàn tất.

### Bài 10. request_time và upstream_response_time

Có thể lấy request_time trừ upstream_response_time để có chính xác thời gian application xử lý không?

**Đáp án:** Không. Các biến có semantics và buffering khác nhau; cần application trace để đo phase nội bộ.

### Bài 11. Retry mọi 504

Nếu mọi backend đều chờ chung một database chậm, retry sang backend khác có giúp không?

**Đáp án:** Thường không. Nó có thể khuếch đại tải và làm dependency quá tải hơn.

### Bài 12. Tăng timeout tất cả location

Tại sao đây là cách khắc phục rủi ro?

**Đáp án:** Có thể giữ connection/worker lâu hơn, làm queue và resource exhaustion nghiêm trọng hơn mà không sửa nguyên nhân.

### Bài 13. External load balancer 504

Client nhận 504 nhưng Nginx không có access log request tương ứng. Nên kiểm tra đâu?

**Đáp án:** CDN/load balancer phía trước, kết nối LB tới Nginx, log propagation và request ID.

### Bài 14. Header nhanh, body chậm

upstream_header_time thấp nhưng upstream_response_time cao. Nên kiểm tra gì?

**Đáp án:** Body generation/streaming, payload size, throughput, chunk interval và buffering.

### Bài 15. Connection pool cạn

Application trace cho thấy pool wait chiếm gần hết thời gian. Có nên chỉ tăng Nginx timeout không?

**Đáp án:** Không. Kiểm tra pool size, connection leak, query duration, tổng connections và database capacity.

### Bài 16. Report mất vài phút

Một report hợp lệ cần xử lý 3 phút. Có nên giữ HTTP request mở 3 phút không?

**Đáp án:** Cân nhắc asynchronous job trả 202 và endpoint theo dõi trạng thái. Nếu vẫn dùng đồng bộ, cần deadline, capacity, timeout và client behavior được thiết kế rõ.

### Bài 17. Slow body bị cắt

Backend đã gửi header 200 rồi ngừng gửi chunk quá lâu. Nginx có thể thay response bằng 504 mới không?

**Đáp án:** Không thể thay response sau khi header đã gửi; client có thể nhận body thiếu hoặc connection đóng.

### Bài 18. Bằng chứng tối thiểu

Để xác định 504 ở chặng nào, cần kết hợp dữ liệu gì?

**Đáp án:** Request ID, access/error log, upstream timing, client timing, LB log và application trace/dependency metrics.

## 15. Checklist điều tra và phòng ngừa 504

### Xác định nguồn 504

- [ ] Xác định gateway nào trả response 504.
- [ ] Lấy request ID, timestamp, host, URI và method.
- [ ] Kiểm tra Nginx access log có request tương ứng.
- [ ] Phân biệt upstream trả 504 với Nginx tự tạo 504.
- [ ] Kiểm tra CDN/LB phía trước nếu Nginx không có record.

### Xác định phase

- [ ] Đọc error log để biết connecting, sending hay reading.
- [ ] Ghi upstream_addr và upstream_status.
- [ ] Ghi upstream_connect_time.
- [ ] Ghi upstream_header_time.
- [ ] Ghi upstream_response_time.
- [ ] Ghi request_time.
- [ ] So sánh request lỗi với request thành công cùng route.
- [ ] Kiểm tra client timing và client deadline.
- [ ] Dùng request ID tìm application trace.

### Điều tra backend/dependency

- [ ] Kiểm tra request queue và worker/thread pool.
- [ ] Kiểm tra database pool wait, query duration và lock.
- [ ] Kiểm tra cache miss và external API latency.
- [ ] Kiểm tra CPU throttling, memory pressure và GC pause.
- [ ] Kiểm tra network loss, DNS và TLS handshake.
- [ ] Kiểm tra payload/body size và streaming chunk interval.
- [ ] Kiểm tra concurrency, queue depth và retry amplification.

### Timeout/retry policy

- [ ] Phân biệt connect/send/read timeout.
- [ ] Không coi proxy_read_timeout là deadline tổng.
- [ ] Đồng bộ deadline/idle timeout giữa app, Nginx, LB và client.
- [ ] Retry có giới hạn và phù hợp idempotency.
- [ ] Không retry rộng khi dependency chung đang lỗi.
- [ ] Có backoff/jitter và circuit breaker ở tầng phù hợp.
- [ ] Streaming có heartbeat, reconnect và session policy.

### Khắc phục và xác minh

- [ ] Sửa nguyên nhân gốc trước khi tăng timeout.
- [ ] Nếu tăng timeout, có SLA/capacity chứng minh.
- [ ] Thêm regression test tái hiện phase timeout.
- [ ] Kiểm thử candidate config trong môi trường cô lập.
- [ ] Theo dõi 502/503/504, latency và upstream timing sau rollout.
- [ ] Đảm bảo log không chứa query token, Authorization, cookie hoặc PII.
- [ ] Có rollback nếu error rate/latency vượt ngưỡng.

## 16. Tổng kết

504 cho biết một gateway/proxy không nhận được phản hồi upstream kịp thời theo timeout đang áp dụng. Nó không tự cho biết backend crash hay database chậm. Trước khi sửa, xác định gateway tạo 504 và phase bị timeout: connect, send request, chờ response header hay đọc response body.

Trong Nginx, proxy_connect_timeout kiểm soát kết nối upstream, proxy_send_timeout kiểm soát khoảng nghỉ giữa các lần ghi request và proxy_read_timeout kiểm soát khoảng nghỉ giữa các lần đọc response. proxy_read_timeout không phải deadline tổng. Nếu response đã bắt đầu gửi tới client, timeout giữa body có thể tạo response bị cắt thay vì một status 504 mới.

Kết hợp upstream_connect_time, upstream_header_time, upstream_response_time, request_time, upstream_status, error log và request ID để khoanh vùng. Dùng curl timing để đo từ client, application trace để phân tách queue/handler/database/dependency và LB logs để kiểm tra các proxy phía trước. Không suy ra nguyên nhân chỉ từ một status hoặc một con số latency.

Biện pháp tốt nhất thường là sửa query, pool, queue, network hoặc dependency. Tăng timeout chỉ phù hợp khi operation hợp lệ cần thời gian dài hơn và mọi lớp có deadline/capacity tương ứng. Retry cần giới hạn và idempotency; nếu tất cả backend cùng chậm vì một dependency, retry có thể làm sự cố nặng hơn. Với tác vụ dài, cân nhắc asynchronous job và endpoint theo dõi trạng thái.

## Tài liệu tham khảo

- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [NGINX — proxy_connect_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_connect_timeout)
- [NGINX — proxy_send_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_send_timeout)
- [NGINX — proxy_read_timeout](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_read_timeout)
- [NGINX — Embedded Variables: upstream timing](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#variables)
- [NGINX — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html)
- [curl — Write-out variables](https://curl.se/docs/manpage.html#-w)
- [RFC 9110 — HTTP Semantics, 504 Gateway Timeout](https://www.rfc-editor.org/rfc/rfc9110.html#name-504-gateway-timeout)
