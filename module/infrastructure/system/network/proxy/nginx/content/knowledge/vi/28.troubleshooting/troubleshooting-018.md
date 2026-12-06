# Độ trễ tăng khi reload, đổi cấu hình hoặc mất một upstream

Trong module **NETWORK_PROXY_NGINX**, Nginx nhận request từ client rồi phân phối tới các upstream. Khi reload Nginx, thay đổi cấu hình hoặc một upstream mất kết nối, dịch vụ có thể vẫn trả HTTP 200 nhưng latency tăng rõ rệt. Người dùng thường thấy trang tải chậm, API tăng p95/p99, request thỉnh thoảng bị retry hoặc một số request nhận 502/504.

Độ trễ sau một thay đổi không nhất thiết do cú pháp cấu hình sai. Reload tạo worker generation mới; các worker mới có thể bắt đầu với connection pool tới upstream còn lạnh. Worker cũ cần thời gian drain các request/connection đang hoạt động. Thay đổi location, proxy_pass, timeout, TLS hoặc cache có thể làm request đi qua một đường xử lý khác. Khi một upstream biến mất, traffic được phân phối lại cho các peer còn sống; nếu capacity không đủ, latency tăng trên toàn pool. Retry có thể giúp vượt qua lỗi đơn lẻ nhưng cũng có thể khuếch đại tải.

Muốn điều tra chính xác, cần so sánh trước và sau thay đổi bằng cùng request profile, đọc access/error log, upstream timing, số connection, retry và metrics backend. Cần xác định thời điểm latency bắt đầu tăng, request nào bị ảnh hưởng, peer nào nhận request, worker generation nào đang xử lý và thay đổi nào đã được áp dụng. **Không nên kết luận reload gây chậm chỉ vì sự cố xảy ra ngay sau reload; cần bằng chứng theo từng chặng.**

Bài học tập trung vào **độ trễ tăng khi reload, đổi cấu hình hoặc mất một upstream**, gồm vòng đời worker khi reload, connection reuse và cache warm-up, tác động của config diff, passive health checks, retry/failover, tải dồn lên peer còn lại, timeout budget, logging/metrics, quy trình chẩn đoán và lab tái hiện reload cùng upstream failure. Nội dung gắn với Nginx reverse proxy, upstream/load balancing, TLS/HTTPS, cache, logging và vận hành production.

Sau bài này, bạn có thể:

- Giải thích điều gì xảy ra khi Nginx reload và worker generation thay đổi.
- Phân biệt latency do reload với latency do config behavior hoặc backend.
- Nhận biết connection pool upstream mới khởi tạo và TLS handshake tăng.
- Hiểu ảnh hưởng của worker cũ drain, keepalive và long-lived connections.
- Đánh giá thay đổi location, proxy_pass, timeout, cache, TLS và load balancing.
- Chẩn đoán khi một upstream mất kết nối và traffic dồn lên các peer còn lại.
- Đọc upstream_addr/status/connect/header/response time để tìm peer chậm.
- Đánh giá retry amplification, passive failure detection và backup server.
- So sánh latency/error rate trước và sau thay đổi bằng baseline phù hợp.
- Thiết kế reload/rollout có kiểm soát và tiêu chí rollback.
- Dựng lab Nginx với backend primary/backup để kiểm tra reload và failover.

## 1. Nhận diện biểu hiện và phạm vi ảnh hưởng

### 1.1. Các biểu hiện thường gặp

Sau một lần reload, deploy config hoặc mất upstream, có thể xuất hiện:

- p95/p99 tăng trong vài phút dù p50 gần như không đổi.
- Tỷ lệ 502/504 tăng trong một khoảng ngắn.
- Upstream connect time tăng do nhiều TCP/TLS connection mới.
- Request đầu tiên tới một peer chậm hơn các request sau.
- Backend còn sống tăng CPU, connection count hoặc queue depth.
- Số lần retry tăng; status cuối vẫn 200 nhưng request_time cao.
- Worker cũ tồn tại lâu vì WebSocket, streaming hoặc request dài.
- Cache MISS tăng sau thay đổi cache zone/key/path.
- Một route chậm trong khi route khác bình thường.
- Latency chỉ tăng ở một replica/availability zone hoặc một hostname.

### 1.2. Phân biệt latency và error rate

Latency tăng không đồng nghĩa request thất bại. Request có thể hoàn tất nhưng chậm do queue, connection setup, retry hoặc backend processing. Ngược lại, một request timeout sớm có thể làm latency trung bình thấp đi dù trải nghiệm tệ hơn.

Theo dõi riêng:

- Request rate.
- p50, p95, p99 latency.
- 2xx/3xx/4xx/5xx theo route.
- 502, 503, 504 và Nginx log status 499.
- Upstream retries và peer selection.
- Active connections và connection reuse.
- Backend CPU, memory, queue và dependency latency.

### 1.3. Khoanh vùng theo route và peer

Hỏi các câu sau:

- Mọi virtual host đều chậm hay chỉ một hostname?
- Mọi location đều chậm hay chỉ API/static/cache route?
- Một upstream peer chậm hay toàn bộ upstream group?
- Chỉ request đầu sau reload chậm hay mọi request đều chậm?
- Chỉ request có TLS tới upstream bị ảnh hưởng?
- Latency tăng theo concurrency hay xuất hiện ngay cả khi tải thấp?
- Một peer mất kết nối đúng thời điểm latency tăng không?
- Config revision có thay URI mapping, timeout, cache key hoặc header không?

Nếu chỉ request đầu tiên tới mỗi worker/peer chậm, nghi ngờ connection pool lạnh, DNS/TLS setup hoặc cache warm-up. Nếu mọi request tới một peer đều chậm, điều tra backend đó. Nếu mọi peer đều chậm, kiểm tra dependency chung hoặc traffic tổng thể.

### 1.4. Timeline là bằng chứng quan trọng

Ghi lại các mốc:

1. Thời điểm bắt đầu reload/deploy.
2. Thời điểm worker mới bắt đầu phục vụ.
3. Thời điểm worker cũ bắt đầu drain và thoát.
4. Thời điểm upstream đầu tiên fail.
5. Thời điểm retry/502/504 tăng.
6. Thời điểm latency trở lại baseline hoặc rollback.

Đồng bộ clock giữa Nginx, load balancer và backend. Nếu timestamp lệch, tương quan log có thể dẫn tới kết luận sai.

## 2. Điều gì xảy ra khi Nginx reload?

### 2.1. Master và worker processes

Nginx sử dụng master process để quản lý worker processes. Master đọc cấu hình, mở log/listener và khởi tạo worker. Worker nhận kết nối và xử lý request.

Khi gửi reload (HUP), master kiểm tra cấu hình mới. Nếu áp dụng thành công, master khởi tạo worker generation mới và yêu cầu worker cũ graceful shutdown. Worker mới nhận kết nối mới; worker cũ ngừng nhận kết nối mới và hoàn tất các connection/request đang xử lý theo cơ chế graceful shutdown.

```mermaid
flowchart TD
    M[Master process] --> O[Old worker generation]
    M --> N[New worker generation]
    C[New client connections] --> N
    A[Existing requests and connections] --> O
    O --> D[Drain and exit]
    N --> S[Serve with new config]
```

Reload không phải khởi động lại toàn bộ máy chủ. Tuy nhiên, nó có thể tạo ra giai đoạn hai worker generation cùng tồn tại và có hành vi cấu hình khác nhau trong một khoảng thời gian.

### 2.2. Cấu hình mới không hợp lệ

Nếu Nginx không thể áp dụng cấu hình mới, master thường tiếp tục dùng cấu hình cũ. Worker cũ vẫn phục vụ. Command reload có thể đã được gửi nhưng điều đó không chứng minh config mới đang hoạt động.

Luôn chạy:

```bash
nginx -t -c /etc/nginx/nginx.conf
nginx -s reload -c /etc/nginx/nginx.conf
```

Sau đó kiểm tra error log, process state, config revision và endpoint thực tế. Nếu có nhiều instance/container, xác minh đúng instance đã nhận reload.

### 2.3. Worker cũ drain

Worker cũ có thể tiếp tục giữ request/connection đang hoạt động sau reload. Những trường hợp kéo dài gồm HTTP request chậm, upload/download lớn, long polling, WebSocket, gRPC streaming, SSE hoặc response streaming. Connection keepalive đang idle thường được đóng khi worker graceful shutdown; chính request đang chạy hoặc stream còn mở mới là lý do worker tiếp tục tồn tại.

Worker cũ chưa thoát không nhất thiết là lỗi. Tuy nhiên, nếu reload liên tục, nhiều worker generation có thể cùng tồn tại, giữ memory, file descriptors và connection tới backend.

### 2.4. worker_shutdown_timeout

Directive worker_shutdown_timeout giới hạn thời gian worker graceful shutdown:

```nginx
worker_shutdown_timeout 45s;
```

Directive ở context main. Khi thời hạn hết, Nginx cố đóng các connection còn lại để worker thoát. Chọn giá trị dựa trên request/stream deadline và chính sách reconnect. Giá trị quá ngắn có thể ngắt stream; quá dài có thể giữ worker generation cũ và tài nguyên lâu hơn.

Directive này không phải timeout tổng của API và không bảo đảm transaction nghiệp vụ trong backend đã hoàn tất.

### 2.5. Reload liên tiếp

Nếu automation gửi reload liên tục khi worker cũ chưa drain xong, process list có thể xuất hiện nhiều worker generation. Điều này làm tăng memory/file descriptor sử dụng, số connection upstream cần quản lý, connection churn và áp lực lên backend.

Giới hạn tần suất reload, gộp nhiều thay đổi config thành một release và theo dõi worker cũ trước lần reload kế tiếp.

### 2.6. Reload khác quit và stop

| Lệnh | Hành vi | Mục đích |
|---|---|---|
| nginx -s reload | Nạp config mới, tạo worker generation mới | Thay đổi cấu hình |
| nginx -s quit | Graceful shutdown toàn bộ Nginx | Dừng instance có drain |
| nginx -s stop | Fast shutdown | Dừng nhanh, có thể cắt request |
| nginx -s reopen | Mở lại log file | Log rotation |

Đừng dùng stop để thay reload. Khi thay image/binary, thường cần dựng instance mới, chuyển traffic, drain instance cũ rồi dừng nó.

## 3. Connection reuse và tác động sau reload

### 3.1. Upstream keepalive

Nginx có thể giữ các kết nối nhàn rỗi tới upstream để tái sử dụng:

```nginx
upstream app_backend {
    server 10.20.0.11:8080;
    server 10.20.0.12:8080;
    keepalive 32;
}

location /api/ {
    proxy_http_version 1.1;
    proxy_set_header Connection "";
    proxy_pass http://app_backend;
}
```

Giá trị keepalive là số connection nhàn rỗi tối đa được cache cho mỗi worker process trong upstream group, không phải tổng connection tối đa của cả Nginx. Tổng connection có thể lớn hơn nhiều do worker count và active connections.

### 3.2. Pool mới sau reload

Upstream keepalive connection cache gắn với worker process. Worker generation mới bắt đầu với pool connection nhàn rỗi riêng, thường chưa có kết nối đã warm tới backend. Những request đầu tiên có thể phải thiết lập TCP connection mới; với HTTPS upstream còn có TLS handshake.

Điều này có thể tạo connect time tăng trong giai đoạn warm-up, TLS handshake rate tăng, backend accept queue tăng, CPU tăng do connection setup và p95/p99 cao hơn trong một khoảng ngắn.

Các request sau có thể nhanh hơn khi connection reuse hoạt động. So sánh request đầu và request ổn định sau warm-up để xác định hiệu ứng này.

### 3.3. Keepalive không phải tổng connection limit

keepalive 32 không có nghĩa upstream chỉ nhận 32 connection. Nó chỉ giới hạn số connection nhàn rỗi được giữ trong cache của mỗi worker. Active connection và các connection không nằm trong cache vẫn tồn tại.

Ước lượng số idle connection có thể giữ cần xét worker count, số upstream group và từng peer. Không nhân đơn giản một con số keepalive với replicas mà bỏ qua traffic và connection distribution.

### 3.4. TLS session reuse

Nếu Nginx proxy tới HTTPS upstream, connection mới có thể phát sinh TLS handshake. TLS session cache/resumption có thể giảm chi phí handshake tùy cấu hình và backend support.

Kiểm tra upstream keepalive, TLS session reuse, backend idle connection timeout, TLS version/cipher, certificate validation, CPU và handshake rate ở Nginx/backend.

Không tắt upstream certificate verification để giảm latency. Bảo toàn trust verification và tối ưu connection reuse/session resumption theo policy.

### 3.5. Connection cũ bị peer đóng

Backend hoặc load balancer có thể đóng idle connection trước khi Nginx tái sử dụng. Khi Nginx dùng connection đã stale, request có thể gặp reset và retry. Kiểm tra keepalive timeout ở hai phía, error log và upstream attempts.

Cần tránh đặt thời gian giữ idle connection của Nginx dài hơn giới hạn của intermediary nếu điều đó tạo nhiều stale connection. Cấu hình phù hợp với server-side keepalive timeout và behavior thực tế.

### 3.6. Client keepalive và upstream keepalive khác nhau

Client keepalive giữ connection giữa client và Nginx. Upstream keepalive giữ connection giữa Nginx và backend. Reload có thể ảnh hưởng hai nhóm connection theo cách khác nhau. Đo riêng active/waiting connections và upstream connect timing nếu có metrics.

## 4. Cache và warm-up sau thay đổi

### 4.1. Proxy cache

Nginx proxy cache có shared memory zone và cache files trên filesystem. Nếu reload giữ nguyên zone name/size và cache path, cache metadata có thể tiếp tục được dùng qua worker generation; không nên mặc định mọi reload làm cache mất sạch.

Cache có thể trở nên lạnh hoặc giảm hit ratio nếu thay đổi proxy_cache_path/key zone, cache key, cache path/volume, TTL/validity, bypass/no-cache conditions, Host/path mapping, cache namespace hoặc purge policy.

### 4.2. Cache key thay đổi

Nếu cache key thay đổi, request có thể bắt đầu tạo entry mới dù file cũ vẫn còn. Cache MISS tăng làm nhiều request đi tới backend hơn. Nếu backend không đủ capacity cho cache warm-up, latency và error rate tăng.

Test cache HIT/MISS/BYPASS trước và sau thay đổi. Xác minh cache key phân tách đúng Host, URI, query, Authorization/Cookie theo policy. Không chia sẻ response riêng tư giữa users.

### 4.3. Static file cache và application cache

Phân biệt browser/CDN cache, Nginx proxy cache, Nginx open file cache và cache bên trong application. Một thay đổi config có thể ảnh hưởng một lớp nhưng không ảnh hưởng lớp khác.

Nếu browser cache vẫn trả nội dung cũ, điều đó không chứng minh Nginx proxy cache còn hit. Dùng header/log/metric của đúng cache layer.

### 4.4. Warm-up có kiểm soát

Nếu cần warm cache sau rollout:

1. Chọn route/key đại diện.
2. Gửi request warm-up với rate giới hạn.
3. Tránh tạo đồng thời nhiều request cùng key gây cache stampede.
4. Theo dõi backend request rate và cache status.
5. Chỉ tăng traffic sau khi hit ratio và latency ổn định.

Không chạy warm-up toàn bộ URL catalog cùng lúc nếu backend không đủ capacity.

## 5. Đổi cấu hình có thể thay đổi đường đi của request

### 5.1. Location matching

Thêm hoặc đổi location có thể làm request đi tới handler khác. Một regex location mới có thể được chọn trước prefix location thông thường; prefix ^~ có thể chặn regex. Điều này có thể thay backend, cache, access policy hoặc timeout.

Kiểm thử route overlap và request đại diện trước/sau diff. Không chỉ kiểm tra status 200; backend có thể trả 200 cho route sai.

### 5.2. proxy_pass và URI mapping

Đổi dấu slash cuối của proxy_pass có thể thay URI gửi tới upstream:

```nginx
location /api/ {
    proxy_pass http://api_backend;
}
```

Trong ví dụ này, request /api/v1/items thường giữ prefix /api/ khi tới upstream.

```nginx
location /api/ {
    proxy_pass http://api_backend/;
}
```

Ở ví dụ này, URI prefix khớp location được thay bằng URI / từ proxy_pass. Backend có thể nhận /v1/items.

Nếu route mới gọi backend chậm hơn hoặc truy vấn nặng hơn, latency tăng dù Nginx không có lỗi. Log URI đã chuẩn hóa và backend route để xác nhận.

### 5.3. Forwarded headers và identity

Thay đổi Host, X-Forwarded-For hoặc X-Forwarded-Proto có thể làm backend tạo redirect khác, gọi tenant/config khác, bỏ cache do key thay đổi, thực hiện authentication/routing khác hoặc ghi log/rate limit theo client IP khác.

Test header backend thực nhận. Không tin forwarded header do client tùy ý gửi nếu Nginx chưa xác minh trusted proxy.

### 5.4. Timeout và retry policy

Giảm proxy_read_timeout có thể làm request dài chuyển từ 200 sang 504. Tăng timeout có thể giữ connection lâu hơn, tăng concurrency và queue. Bật retry thêm status có thể làm latency cao do nhiều attempt.

Ghi nhận timeout/retry config diff và kiểm thử cả success, failure, client abort, request idempotent và non-idempotent.

### 5.5. TLS và certificate

Thay certificate, TLS protocol, cipher hoặc upstream verification có thể làm handshake chậm hoặc thất bại. Khi proxy tới HTTPS backend, kiểm tra SNI, trusted CA và connection reuse.

Không hạ proxy_ssl_verify hoặc tắt hostname verification để che lỗi certificate. Xác định nguyên nhân bằng handshake trace và error log.

### 5.6. Logging và instrumentation

Thêm access log field, debug log hoặc synchronous logging pipeline có thể tăng I/O/CPU. Kiểm tra log volume, disk throughput, collector backpressure và buffer behavior. Tránh bật debug log rộng trong giờ cao điểm.

## 6. Mất một upstream: failover và tải dồn

### 6.1. Khi một peer không còn khả dụng

Giả sử upstream group có ba peer với capacity tương đương. Nếu một peer mất, traffic còn lại phải được hai peer xử lý. Nếu hệ thống vốn chạy gần capacity, latency tăng là kết quả dễ xảy ra dù failover thành công.

Nếu mỗi peer có capacity 100 request/s và hệ thống nhận 250 request/s, ba peer có thể đủ với headroom nhỏ. Khi một peer mất, hai peer chỉ có capacity danh nghĩa 200 request/s; queue và latency có thể tăng mạnh. Đây là ví dụ minh họa, không phải mô hình capacity đầy đủ.

### 6.2. Passive failure detection

NGINX Open Source có passive failure handling qua max_fails và fail_timeout:

```nginx
upstream app_backend {
    server 10.20.0.11:8080 max_fails=2 fail_timeout=10s;
    server 10.20.0.12:8080 max_fails=2 fail_timeout=10s;
    server 10.20.0.13:8080 max_fails=2 fail_timeout=10s;
}
```

Nginx quan sát lỗi từ request thật. Sau số lần fail trong khoảng fail_timeout, peer có thể bị coi là unavailable trong khoảng thời gian đó. Điều này không phải active probe định kỳ.

### 6.3. NGINX Plus active health checks

NGINX Plus hỗ trợ active health checks trong các cấu hình phù hợp. Probe chủ động có thể phát hiện backend lỗi trước khi user request gặp lỗi. Tính năng và cú pháp phụ thuộc edition/release.

Không giả định NGINX Open Source có active health check tương tự. Readiness ở orchestrator/load balancer cũng là một lớp health signal khác.

### 6.4. Backup server

```nginx
upstream app_backend {
    server 10.20.0.11:8080 max_fails=1 fail_timeout=10s;
    server 10.20.0.12:8080 max_fails=1 fail_timeout=10s;
    server 10.20.0.13:8080 backup;
}
```

Backup chỉ được chọn khi các peer chính không khả dụng theo trạng thái upstream. Backup cần capacity đủ và được kiểm thử độc lập; nếu không, nó chỉ chuyển sự cố sang một backend nhỏ hơn.

### 6.5. Retry và tail latency

Ví dụ Nginx thử peer đầu tiên, chờ gần hết proxy_read_timeout rồi mới retry peer khác. Request có thể thành công nhưng tổng latency cao gần bằng timeout cộng thời gian xử lý ở peer sau.

proxy_next_upstream_tries và proxy_next_upstream_timeout giới hạn số lần/thời gian retry. Không bật retry vô hạn. Nginx không thể thay response sau khi đã gửi header/body tới client.

### 6.6. Retry amplification

Nếu nhiều request cùng gặp peer lỗi, chúng có thể đồng loạt retry sang peer còn sống. Peer còn sống nhận traffic gốc cộng traffic retry, làm queue tăng và tạo vòng lặp latency → timeout → retry → quá tải.

Dấu hiệu:

- Upstream attempts/request tăng.
- Backend còn sống tăng CPU/queue.
- p99 tăng nhanh hơn p50.
- Retry rate tăng cùng 502/504.
- Một peer backup nhận tỷ lệ traffic cao bất thường.

Giới hạn retry, dùng backoff/jitter ở client, circuit breaker ở application và capacity headroom. Nginx retry policy không thay thế overload control.

### 6.7. Request không idempotent

Không retry POST/PATCH có side effect một cách tùy tiện. Backend có thể đã commit nhưng response bị mất. Retry sang peer khác có thể tạo thao tác trùng. Dùng idempotency key và transaction logic ở application; không bật tham số non_idempotent nếu chưa có bảo vệ.

### 6.8. Peer phục hồi và slow start

Khi peer trở lại, đưa toàn bộ traffic về nó ngay có thể tạo cold cache hoặc làm backend vừa restart bị quá tải. NGINX Plus có slow start trong cấu hình phù hợp; NGINX Open Source có thể cần điều chỉnh weight hoặc dùng orchestration/load balancer hỗ trợ ramp-up.

Đưa peer trở lại pool sau readiness và smoke test, tăng traffic từng bước và theo dõi latency.

## 7. Tải dồn và capacity của các peer còn lại

### 7.1. Headroom trước khi mất peer

Nếu fleet chạy sát giới hạn, mất một peer có thể khiến phần còn lại không đủ capacity. Đặt headroom theo peak traffic, burst, retry và deployment overlap.

Không chỉ tính CPU trung bình. Kiểm tra worker pool, connection pool, database max connections, memory, network throughput và dependency quota.

### 7.2. Weighted load balancing

Nếu peer có capacity khác nhau, cấu hình weight phù hợp:

```nginx
upstream app_backend {
    server 10.20.0.11:8080 weight=5;
    server 10.20.0.12:8080 weight=3;
    server 10.20.0.13:8080 weight=2;
}
```

Weight là tỷ lệ tương đối của thuật toán phân phối request; không bảo đảm tỷ lệ tuyệt đối trong mẫu nhỏ hoặc khi dùng long-lived connections/affinity.

### 7.3. Keepalive và connection saturation

Khi peer mất, connection nhàn rỗi/active tới peer đó có thể lỗi. Nginx tạo kết nối tới peer còn lại; backend còn lại phải accept thêm connections. Kiểm tra active/idle connections, connection accept rate, file descriptor, listen backlog, upstream keepalive, database pool và per-instance concurrency limit.

### 7.4. Queue và backpressure

Nginx không tự giải quyết mọi queue ở backend. Nếu app server, database pool hoặc message consumer bị bão hòa, request tiếp tục tích lũy. Đặt concurrency limit, queue bound, rate limit và overload response ở đúng lớp.

Với NGINX Plus, upstream queue directive có thể xếp request khi peer quá tải theo giới hạn cấu hình; không giả định directive này có trong NGINX Open Source. Queue quá dài chỉ chuyển latency sang phía trước và có thể làm client deadline hết hạn.

### 7.5. Dependency chung

Nếu các peer cùng phụ thuộc database/cache/external API, mất một peer có thể làm peer còn lại tăng load lên dependency chung. Nếu dependency đã bão hòa, thêm retry hoặc thêm request sẽ làm tình hình tệ hơn. Điều tra dependency latency trước khi tăng số lần retry.

## 8. Đo latency trước và sau thay đổi

### 8.1. Baseline

Trước khi reload hoặc thay đổi config, ghi Nginx version/binary/modules/image digest, config revision/checksum, số worker và worker_connections, upstream peer list/weights/keepalive/health state, request rate/concurrency, p50/p95/p99 theo route, status 2xx/4xx/5xx, upstream timing, active connections, backend CPU/memory/queue, cache hit ratio và TLS handshake rate nếu có.

### 8.2. So sánh cùng workload

So sánh trước/sau bằng cùng route, method, payload, concurrency, cache state và thời lượng. Nếu request mix thay đổi, percentile có thể tăng dù config không gây regression.

Tách request warm-up khỏi steady-state. Ghi thời điểm warm-up kết thúc và không trộn dữ liệu warm-up vào baseline ổn định nếu mục tiêu là đo steady-state.

### 8.3. Percentile thay vì chỉ average

Average có thể che giấu một nhóm request cực chậm. p95/p99 cho thấy tail latency. Theo dõi histogram theo route/upstream để tìm peer hoặc endpoint gây tail.

### 8.4. Window quan sát sau reload

| Thời điểm | Mục tiêu |
|---|---|
| 5–15 phút trước reload | Baseline |
| 0–1 phút sau reload | Connection churn, worker transition, error spike |
| 1–5 phút | Warm-up và steady-state sớm |
| 5–15 phút | Xác nhận latency/error trở về baseline |
| Sau khi mất peer | Failover, capacity và retry impact |
| Sau khi peer phục hồi | Readmission và ramp-up |

Điều chỉnh theo traffic và thời gian sống của connection. Với WebSocket/gRPC, drain có thể lâu hơn nhiều.

### 8.5. Không gộp các replica

Nếu một replica có config khác hoặc upstream peer riêng, aggregate metrics có thể che lỗi. Gắn labels theo instance, config revision, upstream peer và route. Đảm bảo labels không tạo cardinality quá lớn.

## 9. Logging và timing để tìm nguyên nhân

### 9.1. Access log đề xuất

```nginx
log_format latency_diag
    'time="$time_iso8601" '
    'request_id="$request_id" '
    'host="$host" uri="$uri" '
    'status=$status request_time=$request_time '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_header_time="$upstream_header_time" '
    'upstream_response_time="$upstream_response_time" '
    'connection=$connection connection_requests=$connection_requests';

access_log /var/log/nginx/latency-diag.log latency_diag;
```

Dùng $uri để tránh ghi query string có token/PII. Nếu cần request ID ở backend:

```nginx
proxy_set_header X-Request-ID $request_id;
```

### 9.2. Đọc timing

| Biến | Dấu hiệu | Hướng điều tra |
|---|---|---|
| $request_time | Tổng thời gian tại Nginx cao | Xem client upload/download, upstream và buffering |
| $upstream_connect_time | Connect time tăng sau reload | Connection pool lạnh, DNS, network, TLS handshake |
| $upstream_header_time | Header time tăng | Queue/handler/DB/dependency chậm |
| $upstream_response_time | Response time cao hơn header time nhiều | Body streaming, payload, throughput, chunk gap |
| $upstream_addr | Peer cụ thể xuất hiện nhiều trong request chậm | Backend/zone/peer health |
| $upstream_status | Nhiều attempt hoặc status lỗi trước 200 | Retry/failover và peer failure |

Khi retry, upstream fields có thể chứa nhiều giá trị. Một request cuối cùng trả 200 vẫn có thể đã timeout ở peer đầu tiên.

### 9.3. Correlate với application trace

Gửi request ID qua Nginx tới backend và dùng cùng ID để tìm queue wait, handler duration, database pool wait/query, external dependency duration, retry count ở application và response generation/streaming.

Nginx không thể tự xác định database query chậm nếu backend không ghi trace/metrics.

### 9.4. Error log theo thời điểm

Tìm thông báo connect() failed/connection refused, upstream timed out while connecting, while sending request, while reading response header, upstream prematurely closed connection và no live upstreams.

Không bật debug log rộng trong production chỉ để thu nhiều dữ liệu. Bắt đầu bằng access/error log hiện có và tăng log level có kiểm soát nếu cần.

### 9.5. Worker/process metrics

Quan sát master/worker process count, memory, file descriptor, active connections và worker cũ còn tồn tại. stub_status có thể cung cấp active/reading/writing/waiting connections ở mức Nginx; NGINX Plus có thêm metrics/API chi tiết hơn tùy phiên bản.

Không suy ra worker generation chỉ từ số PID. Kết hợp process start time, deployment/config revision, reload timestamp và log.

## 10. Quy trình chẩn đoán sau reload hoặc mất upstream

1. **Xác định thay đổi:** ghi config revision, diff, Nginx version, reload timestamp và upstream peer state; xác minh reload có thực sự thành công.
2. **Xác định phạm vi latency:** chia theo route, host, method, instance, upstream peer và client region; tìm xem latency tăng ở tất cả request hay chỉ request đầu sau reload.
3. **Đọc access log:** lấy request_time, upstream_addr/status/connect/header/response time, connection và request ID; chọn request chậm và request baseline cùng route.
4. **Đọc error log:** tìm connect refusal/reset, timeout phase, invalid response hoặc no live upstreams; đối chiếu timestamp và peer.
5. **Kiểm tra worker generation:** xem worker cũ còn sống không, reload có bị lặp không, worker_shutdown_timeout có quá dài/ngắn không, long-lived connections có giữ worker không.
6. **Kiểm tra connection reuse:** so sánh connect time và TLS handshake rate trước/sau reload; kiểm tra upstream keepalive, idle timeout backend và connection churn.
7. **Kiểm tra config diff:** review server/location/proxy_pass, forwarded headers, cache key/zone, timeout/retry, TLS verify, logging và load balancing.
8. **Kiểm tra upstream health/capacity:** xác định peer mất, passive failure state, retry attempts, traffic dồn và capacity còn lại; kiểm tra CPU, queue, connection pool, database và dependency chung.
9. **Tái hiện có kiểm soát:** dùng staging/lab với cùng Nginx version, config và request profile; tái hiện reload hoặc dừng một peer.
10. **Khắc phục và xác minh:** sửa nguyên nhân gốc, chạy config test/regression, rollout theo canary/staged plan và so sánh metrics với baseline; rollback nếu mandatory SLO/security gates fail.

## 11. Chọn biện pháp khắc phục theo nguyên nhân

### 11.1. Nếu worker generation cũ tồn tại lâu

- Xác định connection nào giữ worker: WebSocket, gRPC, upload, long polling.
- Đặt deadline/session policy và reconnect behavior.
- Chọn worker_shutdown_timeout theo SLA.
- Giảm reload không cần thiết và gộp config changes.
- Drain instance ở load balancer trước khi dừng hẳn nếu thay image.

Không kill worker cũ chỉ vì process còn tồn tại; xác định connection đang hoạt động và tác động tới client trước.

### 11.2. Nếu upstream keepalive pool lạnh

- Dùng upstream keepalive đúng cách.
- Kiểm tra HTTP version và Connection header.
- Giữ TLS session reuse nếu policy hỗ trợ.
- Warm-up có rate limit.
- Theo dõi connect time và handshake rate sau reload.
- Đảm bảo backend có capacity accept connection mới.

Không tăng keepalive vô hạn. Số idle connection tăng có thể tiêu thụ file descriptor và backend resources.

### 11.3. Nếu cache MISS tăng

- So sánh cache key/zone/path trước và sau.
- Xác minh shared memory zone còn được giữ đúng.
- Warm cache theo route/key đại diện với rate giới hạn.
- Ngăn cache stampede bằng request coalescing/cache lock khi phù hợp.
- Đảm bảo Authorization/Cookie không làm lộ dữ liệu.

### 11.4. Nếu config đổi route hoặc URI

- Khôi phục URI mapping đúng.
- Test exact/prefix/regex location.
- Test trailing slash và query.
- Kiểm tra forwarded headers và backend route.
- Chạy regression suite trước reload tiếp theo.

### 11.5. Nếu upstream mất và traffic dồn

- Xác nhận peer lỗi và loại khỏi traffic theo health policy.
- Tính lại capacity của pool còn lại.
- Scale hoặc giảm tải nếu cần.
- Giới hạn retry và concurrency.
- Phục hồi peer chỉ sau readiness/smoke test.
- Ramp-up traffic thay vì đưa toàn bộ traffic về ngay.

### 11.6. Nếu backend/dependency chậm

- Sửa query, lock, pool, queue hoặc external API.
- Dùng deadline propagation.
- Đặt concurrency/queue bound.
- Chuyển tác vụ dài sang asynchronous job.
- Tránh tăng Nginx timeout nếu chỉ làm giữ request lâu hơn mà không sửa bottleneck.

## 12. Kiểm soát rollout và rollback

### 12.1. Trước reload

- Lưu config revision đang chạy.
- Review diff và include files.
- Chạy nginx -t bằng đúng binary/config.
- Xác nhận upstream healthy và đủ capacity.
- Ghi baseline metrics.
- Chuẩn bị rollback config.
- Xác định cửa sổ quan sát và rollback threshold.

### 12.2. Sau reload

- Xác minh config revision mới đang hoạt động.
- Kiểm tra worker generation và worker cũ drain.
- Theo dõi connect/header/response timing.
- Theo dõi 502/503/504/499 và retry rate.
- Kiểm tra backend CPU/queue/connections.
- Xác minh route/TLS/cache behavior.
- Không reload lần nữa khi chưa hiểu nguyên nhân worker cũ chưa thoát.

### 12.3. Rollback

Nếu config mới làm tăng latency/error ngoài ngưỡng:

1. Chuyển về config revision đã biết tốt.
2. Chạy nginx -t.
3. Reload đúng Nginx instance.
4. Xác minh request mới dùng config cũ.
5. Theo dõi worker generation, upstream timing và error rate.
6. Giữ bản config lỗi để điều tra sau khi đã rút khỏi production.

Rollback config không tự khôi phục database/application state. Nếu deployment thay cả app và Nginx, cần rollback từng thành phần theo dependency và data compatibility.

### 12.4. Ngưỡng rollback

Định nghĩa ngưỡng theo SLO/service: p95/p99 vượt baseline trong nhiều cửa sổ liên tiếp, 502/504 vượt error budget, retry attempts/request tăng bất thường, backend còn sống vượt CPU/connection/queue capacity, route quan trọng trả sai status/body hoặc security/access control regression.

Không dùng ngưỡng ví dụ chung làm policy production. Chọn ngưỡng trước rollout và chỉ rõ ai quyết định.

## 13. Lab: reload Nginx và failover khi mất một upstream

Lab chạy hai Python backend (primary và backup) phía sau một Nginx riêng. Ta kiểm tra request bình thường, request chậm đang chạy qua worker cũ khi reload, request mới qua config revision mới và failover sau khi primary dừng.

**Yêu cầu:** Linux lab có Nginx với HTTP proxy module, Python 3 và curl. Dùng primary port 19093, backup port 19094, Nginx port 18086. File nằm trong /tmp/nginx-reload-upstream-lab. Mọi listener chỉ bind loopback; không dùng PID/config/log path của Nginx production.

### 13.1. Tạo thư mục

```bash
mkdir -p /tmp/nginx-reload-upstream-lab/logs
```

### 13.2. Tạo backend Python

Lưu file /tmp/nginx-reload-upstream-lab/backend.py:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit, parse_qs
import json
import sys
import time

ROLE = sys.argv[1]
PORT = int(sys.argv[2])

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        path = urlsplit(self.path).path
        print("role=%s method=%s path=%s" %
              (ROLE, self.command, path), flush=True)

    def do_GET(self):
        parsed = urlsplit(self.path)
        query = parse_qs(parsed.query)

        if parsed.path == "/health":
            self.send_json(200, {"role": ROLE, "status": "ready"})
            return

        if parsed.path == "/delay":
            try:
                seconds = float(query.get("seconds", ["5"])[0])
            except ValueError:
                seconds = 5.0
            seconds = max(0.0, min(seconds, 20.0))
            time.sleep(seconds)
            self.send_json(200, {
                "role": ROLE,
                "result": "completed",
                "seconds": seconds
            })
            return

        self.send_json(200, {
            "role": ROLE,
            "path": parsed.path,
            "query": parsed.query
        })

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

server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
server.daemon_threads = True
print("role=%s listening=127.0.0.1:%s" % (ROLE, PORT), flush=True)
server.serve_forever()
```

### 13.3. Chạy primary và backup

Mở terminal A:

```bash
python3 /tmp/nginx-reload-upstream-lab/backend.py primary 19093
```

Mở terminal B:

```bash
python3 /tmp/nginx-reload-upstream-lab/backend.py backup 19094
```

Giữ cả hai terminal mở trong phần reload. Sau đó ta sẽ dừng primary để kiểm tra failover.

### 13.4. Tạo Nginx config revision 1

Lưu /tmp/nginx-reload-upstream-lab/nginx.conf:

```nginx
worker_processes 1;
pid /tmp/nginx-reload-upstream-lab/nginx.pid;
error_log /tmp/nginx-reload-upstream-lab/logs/error.log info;
worker_shutdown_timeout 20s;

events {
    worker_connections 256;
}

http {
    log_format reload_lab
        'time="$time_iso8601" request="$request" '
        'status=$status request_time=$request_time '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect_time="$upstream_connect_time" '
        'upstream_header_time="$upstream_header_time" '
        'upstream_response_time="$upstream_response_time"';

    access_log /tmp/nginx-reload-upstream-lab/logs/access.log reload_lab;

    upstream app_backend {
        server 127.0.0.1:19093 max_fails=1 fail_timeout=5s;
        server 127.0.0.1:19094 backup;
        keepalive 16;
    }

    server {
        listen 127.0.0.1:18086;
        server_name reload-lab.test;

        add_header X-Config-Revision "rev1" always;

        location / {
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_connect_timeout 1s;
            proxy_read_timeout 15s;
            proxy_next_upstream error timeout http_502 http_503 http_504;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 3s;
            proxy_pass http://app_backend;
        }
    }
}
```

Primary được chọn bình thường; backup chỉ được dùng khi primary không khả dụng theo trạng thái upstream. Keepalive cache là per worker.

### 13.5. Kiểm tra và khởi động Nginx lab

```bash
nginx -t \
  -c /tmp/nginx-reload-upstream-lab/nginx.conf \
  -p /tmp/nginx-reload-upstream-lab/
```

Chỉ tiếp tục nếu config test PASS:

```bash
nginx \
  -c /tmp/nginx-reload-upstream-lab/nginx.conf \
  -p /tmp/nginx-reload-upstream-lab/
```

### 13.6. Kiểm tra revision 1

```bash
curl -i http://127.0.0.1:18086/health
```

Kết quả mong đợi: HTTP 200, header X-Config-Revision: rev1 và JSON role primary.

### 13.7. Bắt đầu request đang chạy

Mở terminal C:

```bash
curl -sS \
  'http://127.0.0.1:18086/delay?seconds=8' \
  -o /tmp/nginx-reload-upstream-lab/inflight.json &
```

Đợi request đã tới primary (quan sát terminal A) trước khi reload.

### 13.8. Tạo config revision 2

Trong nginx.conf, đổi header revision thành:

```nginx
add_header X-Config-Revision "rev2" always;
```

Không thay upstream ở bước này. Chạy config test:

```bash
nginx -t \
  -c /tmp/nginx-reload-upstream-lab/nginx.conf \
  -p /tmp/nginx-reload-upstream-lab/
```

### 13.9. Reload Nginx lab

```bash
nginx -s reload \
  -c /tmp/nginx-reload-upstream-lab/nginx.conf \
  -p /tmp/nginx-reload-upstream-lab/
```

Request mới:

```bash
curl -i http://127.0.0.1:18086/health
```

Kết quả mong đợi: header revision 2 và role primary. Request đang chạy trước reload vẫn thuộc worker cũ; worker cũ được drain để hoàn tất request đó.

### 13.10. Xác minh request in-flight

Chờ request 8 giây hoàn tất:

```bash
cat /tmp/nginx-reload-upstream-lab/inflight.json
```

Kết quả mong đợi là role primary và result completed. Đọc process list/error log để quan sát worker cũ thoát sau khi drain. Nếu worker cũ vẫn còn, xem có request/connection khác đang mở không.

### 13.11. Mô phỏng mất primary upstream

Dừng terminal A bằng Ctrl+C. Giữ backup đang chạy ở terminal B.

Gửi request:

```bash
curl -i http://127.0.0.1:18086/after-primary-loss
```

Nginx thử primary, gặp connection failure rồi có thể retry sang backup theo policy. Kết quả mong đợi là HTTP 200 với role backup. Access log có thể thể hiện nhiều upstream attempts; error log ghi lỗi kết nối primary.

Gửi request tiếp theo trong khoảng fail_timeout để quan sát passive failure state:

```bash
curl -i http://127.0.0.1:18086/after-primary-loss-again
```

Kết quả mong đợi là backup tiếp tục phục vụ khi primary đang được coi là unavailable.

### 13.12. Quan sát timing và logs

```bash
tail -n 50 /tmp/nginx-reload-upstream-lab/logs/access.log
tail -n 50 /tmp/nginx-reload-upstream-lab/logs/error.log
```

So sánh request trước reload và sau reload, request in-flight và request mới, upstream connect/header/response timing, peer primary failure và backup attempt, status cuối cùng so với upstream_status của từng attempt.

### 13.13. Phục hồi primary và dừng lab

Khởi động lại primary trong terminal A:

```bash
python3 /tmp/nginx-reload-upstream-lab/backend.py primary 19093
```

Chờ backend health sẵn sàng. Passive failure state sẽ hết theo fail_timeout; test request lại và xác nhận primary có thể được chọn theo upstream state.

Dừng Nginx lab graceful:

```bash
nginx -s quit \
  -c /tmp/nginx-reload-upstream-lab/nginx.conf \
  -p /tmp/nginx-reload-upstream-lab/
```

Dừng Python primary/backup bằng Ctrl+C. Xác nhận process lab đã thoát trước khi dọn thư mục. Không dùng lệnh này với Nginx production.

## 14. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| p95 tăng ngay sau reload, sau đó giảm | Upstream keepalive pool mới lạnh hoặc cache warm-up | Connect time, handshake rate, cache HIT/MISS |
| p95 tăng kéo dài sau reload | Config đổi route/timeout/cache hoặc backend quá tải | Config diff, URI/backend, application trace |
| Nhiều worker cũ còn sống | Long-lived connections hoặc reload quá thường xuyên | Process start time, WebSocket/gRPC, worker_shutdown_timeout |
| Connect time tăng | TCP/TLS connection churn, DNS/network hoặc backend accept queue | upstream_connect_time, packet/network metrics |
| Header time tăng | Backend queue/handler/DB/dependency chậm | upstream_header_time, trace, pool wait |
| Response time tăng nhưng header time thấp | Body streaming/payload/network throughput | Chunk interval, response size, upstream_response_time |
| 502 tăng sau mất peer | Connection refused/reset và retry không thành công | Error log, upstream_addr/status, peer health |
| 504 tăng sau mất peer | Peer còn sống bị quá tải hoặc backend chậm | Capacity, queue, read timeout, dependency |
| Status cuối 200 nhưng latency cao | Retry đã thành công sau attempt chậm/lỗi | Upstream fields có nhiều attempt |
| Backup nhận gần toàn bộ traffic | Primary unavailable hoặc fail_timeout chưa hết | Passive failure state, primary logs |
| Peer phục hồi rồi latency tăng | Cold cache/connection pool hoặc ramp-up quá nhanh | Readiness, connect rate, warm-up |
| Cache MISS tăng sau deploy | Cache key/zone/path thay đổi | Config diff, cache status, hit ratio |
| Một route chậm | Location/proxy_pass đổi hoặc backend handler khác | Location match, backend URI, route trace |
| Mọi route chậm | Dependency chung, worker/resource hoặc traffic dồn | DB/cache/network, CPU, active connections |
| 499 tăng | Client timeout trước Nginx hoặc user abort | Client deadline, request_time, LB logs |
| Reload command thành công nhưng behavior cũ | Reload nhầm instance hoặc config mới không áp dụng | PID/config path, error log, config revision |
| Worker mới dùng config mới nhưng backend cũ | Worker cũ còn xử lý request đã nhận | Request timing, worker lifecycle, upstream logs |
| TLS handshake tăng | Connection reuse/session resumption giảm | TLS metrics, upstream keepalive, session cache |
| Error log tăng nhưng status 200 | Retry che lỗi peer ban đầu | upstream_status/addr và retry attempts |
| Latency chỉ ở một zone | Network path, DNS hoặc backend capacity theo zone | Metrics/trace theo zone và peer |

### 14.1. 504 và 502 sau upstream loss

502 thường gợi ý connect/reset/response failure. 504 thường gợi ý timeout. Khi một peer mất, request đầu tiên có thể thử peer lỗi rồi retry; request có thể trả 200 từ backup nhưng latency cao. Nếu backup cũng quá tải, request có thể 504.

### 14.2. Worker cũ không thoát

Kiểm tra process start time và long-lived connection. Nếu WebSocket/gRPC session không có deadline, worker có thể giữ lâu. Đặt reconnect policy và worker shutdown timeout phù hợp; không kill worker khi chưa hiểu ảnh hưởng.

### 14.3. Retry che mất lỗi gốc

Status cuối 200 không có nghĩa tất cả peer khỏe. Xem upstream_status và upstream_addr để phát hiện primary lỗi rồi backup trả thành công. Alert nên theo dõi peer failure/retry, không chỉ status cuối.

### 14.4. Không tăng timeout theo phản xạ

Nếu backend đang queue vì mất một peer, tăng proxy_read_timeout chỉ giữ request lâu hơn và tiêu thụ connection. Khôi phục capacity, giảm load hoặc sửa dependency trước; timeout chỉ thay đổi khi SLA yêu cầu.

## 15. Bài tập vận dụng có đáp án

### Bài 1. Reload có dừng toàn bộ Nginx không?

**Đáp án:** Không. Master tạo worker generation mới; worker cũ graceful shutdown sau khi hoàn tất các connection đang xử lý.

### Bài 2. Vì sao request đầu sau reload có thể chậm?

**Đáp án:** Worker mới có upstream keepalive pool riêng chưa warm, nên phải tạo TCP/TLS connection mới; cache hoặc backend state cũng có thể cần warm-up.

### Bài 3. worker_shutdown_timeout giải quyết gì?

**Đáp án:** Giới hạn thời gian worker cũ graceful shutdown. Hết hạn, Nginx cố đóng connection còn lại để worker thoát.

### Bài 4. keepalive 32 có giới hạn tổng upstream connection là 32 không?

**Đáp án:** Không. Đây là số connection idle được cache tối đa cho mỗi worker trong upstream group; active connection và tổng giữa nhiều worker có thể lớn hơn.

### Bài 5. Vì sao reload liên tiếp gây vấn đề?

**Đáp án:** Worker generation cũ có thể chưa drain xong, dẫn tới nhiều process cùng tồn tại, giữ memory/file descriptors/connections và tăng connection churn.

### Bài 6. Cache luôn bị xóa khi reload?

**Đáp án:** Không. Shared cache zone/path có thể được giữ qua reload nếu cấu hình tương thích; cache key/zone/path/TTL thay đổi mới có thể làm hit ratio giảm hoặc tạo namespace mới.

### Bài 7. Một upstream mất, tại sao peer còn lại chậm?

**Đáp án:** Traffic dồn sang peer còn sống, có thể vượt capacity, tăng queue, CPU, connection pool và dependency load.

### Bài 8. max_fails/fail_timeout là active health check?

**Đáp án:** Không. Đây là passive failure handling dựa trên request thật trong NGINX Open Source.

### Bài 9. Retry có thể làm p99 tăng dù status cuối 200?

**Đáp án:** Có. Request có thể chờ peer đầu timeout/fail rồi mới thành công ở peer sau.

### Bài 10. Có nên bật retry cho mọi POST?

**Đáp án:** Không. Backend có thể đã commit side effect trước khi response bị mất. Cần idempotency key/transaction protection.

### Bài 11. Connect time tăng sau reload gợi ý gì?

**Đáp án:** Connection pool lạnh, TCP/TLS handshake tăng, DNS/network hoặc backend accept queue. Cần so sánh với header time và handshake metrics.

### Bài 12. Header time tăng nhưng connect time ổn định?

**Đáp án:** Nginx kết nối được backend nhưng backend trả header chậm; điều tra queue, handler, database và dependency.

### Bài 13. Response time cao nhưng header time thấp?

**Đáp án:** Backend có thể stream body chậm, payload lớn hoặc network throughput thấp; kiểm tra chunk interval và buffering.

### Bài 14. Vì sao backup cần readiness và capacity test?

**Đáp án:** Backup chỉ giúp failover nếu thực sự healthy và đủ capacity. Nếu không, nó trở thành điểm quá tải thứ hai.

### Bài 15. Status cuối 200 có chứng minh primary khỏe không?

**Đáp án:** Không. Nginx có thể retry primary thất bại rồi nhận 200 từ backup. Kiểm tra upstream_addr/status từng attempt.

### Bài 16. Nên warm cache bằng cách gửi mọi URL đồng thời?

**Đáp án:** Không. Có thể gây cache stampede và làm backend quá tải. Warm-up theo key/route với rate giới hạn.

### Bài 17. Khi nào nên rollback config?

**Đáp án:** Khi mandatory latency/error/security gates fail, route sai, TLS/access policy sai hoặc behavior không xác định được; rollback theo revision đã biết tốt và xác minh endpoint.

### Bài 18. Dữ liệu nào giúp xác định chặng chậm?

**Đáp án:** Request ID, access/error log, upstream connect/header/response timing, client/LB timing, backend trace, peer health và resource metrics.

## 16. Checklist điều tra và phòng ngừa

### Trước reload/config change

- [ ] Lưu config revision và diff.
- [ ] Chạy nginx -t bằng đúng binary/config/prefix.
- [ ] Ghi baseline p50/p95/p99 và error rate theo route.
- [ ] Ghi upstream peer health, weights và keepalive settings.
- [ ] Ghi active connections, worker count và backend capacity.
- [ ] Xác định timeout/retry/cache/TLS/location thay đổi.
- [ ] Chuẩn bị rollback config và tiêu chí dừng.

### Sau reload

- [ ] Xác minh config revision mới đang hoạt động trên đúng instance.
- [ ] Theo dõi worker generation cũ và thời gian drain.
- [ ] Theo dõi connect/header/response timing.
- [ ] Theo dõi TCP/TLS connection churn và upstream keepalive reuse.
- [ ] Theo dõi cache HIT/MISS nếu có thay đổi cache.
- [ ] Theo dõi 502/503/504/499 và retry attempts.
- [ ] Theo dõi CPU, memory, file descriptors và active connections.
- [ ] So sánh warm-up với steady-state baseline.
- [ ] Không reload liên tiếp khi chưa rõ worker cũ chưa thoát.

### Khi upstream mất

- [ ] Xác định peer lỗi bằng upstream_addr/status và error log.
- [ ] Phân biệt passive failure với active health check.
- [ ] Kiểm tra retry count và retry window.
- [ ] Tính capacity còn lại sau khi mất peer.
- [ ] Kiểm tra traffic dồn, queue, CPU và connection pool.
- [ ] Xác minh backup healthy và đủ capacity.
- [ ] Không retry thao tác non-idempotent thiếu bảo vệ.
- [ ] Chỉ đưa peer trở lại sau readiness/smoke test.
- [ ] Ramp-up traffic và warm-up có giới hạn.

### Xác minh và rollback

- [ ] So sánh cùng workload trước/sau.
- [ ] Kiểm tra p95/p99 và error budget.
- [ ] Kiểm tra status cuối cùng cùng toàn bộ upstream attempts.
- [ ] Correlate request ID với backend trace.
- [ ] Xác nhận latency trở lại baseline.
- [ ] Rollback nếu mandatory gate fail.
- [ ] Xác minh mọi replica/instance đã nhận config revision đúng.
- [ ] Lưu evidence nhưng redact token/cookie/PII.

## 17. Tổng kết

Độ trễ tăng sau reload, đổi cấu hình hoặc mất upstream có thể đến từ nhiều nguyên nhân cùng lúc. Reload tạo worker generation mới; worker cũ drain, worker mới khởi tạo connection pool riêng và có thể phát sinh TCP/TLS connection churn. Cache không nhất thiết bị xóa khi reload, nhưng thay đổi zone/key/path/TTL có thể làm hit ratio giảm. Thay đổi location/proxy_pass/headers có thể khiến request đi tới route hoặc backend khác.

Khi một upstream mất, Nginx có thể retry sang peer khác, nhưng traffic dồn và retry amplification làm peer còn sống quá tải. Request cuối cùng vẫn có thể trả 200 trong khi latency cao vì đã chờ attempt đầu. NGINX Open Source dùng passive failure handling; active health checks và một số cơ chế slow start thuộc NGINX Plus hoặc cần load balancer/orchestrator khác.

Điều tra cần kết hợp baseline trước/sau, config diff, worker lifecycle, upstream timing, error log, peer health, backend trace và capacity metrics. Connect time cao gợi ý connection/network/TLS; header time cao gợi ý backend processing/queue/dependency; response time cao sau header gợi ý body streaming/throughput. Không dùng status cuối làm bằng chứng duy nhất và không tăng timeout theo phản xạ.

Một quy trình vận hành tốt kiểm tra config trước reload, xác minh revision sau reload, quan sát warm-up/steady-state, giới hạn retry, bảo đảm capacity khi mất peer và có rollback gate rõ. Khi peer phục hồi, đưa trở lại pool sau readiness/smoke test và ramp-up có kiểm soát.

## Tài liệu tham khảo

- [NGINX — Controlling nginx](https://nginx.org/en/docs/control.html)
- [NGINX — Core functionality: worker_shutdown_timeout](https://nginx.org/en/docs/ngx_core_module.html#worker_shutdown_timeout)
- [NGINX — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
- [NGINX — Upstream keepalive](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive)
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html)
- [NGINX — NGINX Plus health checks](https://docs.nginx.com/nginx/admin-guide/load-balancer/http-health-check/)
- [NGINX — NGINX Plus slow start](https://docs.nginx.com/nginx/admin-guide/load-balancer/http-load-balancer/)
- [NGINX — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html)
- [NGINX — ngx_http_stub_status_module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html)
- [Kubernetes — Pod Lifecycle and termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
