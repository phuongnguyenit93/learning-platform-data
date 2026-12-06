# Thiết kế bài đo tải bằng k6, wrk hoặc công cụ tương đương

Đo tải giúp xác định Nginx và các backend xử lý được bao nhiêu request trong điều kiện đã mô tả, độ trễ tăng ra sao khi lưu lượng tăng và điểm nghẽn xuất hiện ở đâu. Một con số request/second đơn lẻ chưa đủ để kết luận hệ thống nhanh hay có khả năng chịu tải: cần ghi rõ loại request, tỷ lệ cache hit, giao thức, số kết nối đồng thời, thời gian chạy, giới hạn tài nguyên và ngưỡng chất lượng đã thống nhất.

Với Nginx làm web server hoặc reverse proxy, bài đo tải phải quan sát đồng thời client, Nginx, upstream và máy chạy dịch vụ. Công cụ tạo tải như k6 hoặc wrk gửi request và đo trải nghiệm từ phía client; access log, error log, stub_status, metric của container và backend giúp giải thích kết quả. Một phép đo tốt có thể trả lời được cả “hệ thống phục vụ được bao nhiêu?” và “thành phần nào đang giới hạn tốc độ?”.

Bài thuộc chương **Kiểm thử** của module `NETWORK_PROXY_NGINX`. Module thực hành cấu hình Nginx làm web server và reverse proxy với virtual host, `location`, `upstream`, cân bằng tải và TLS/HTTPS; nội dung mở rộng sang cache, WebSocket, gRPC, kiểm soát truy cập, giới hạn lưu lượng, logging và chẩn đoán lỗi trước các backend. Trọng tâm ở đây là **thiết kế bài đo tải bằng k6, wrk hoặc công cụ tương đương**.

Sau khi học, bạn có thể:

- Xác định mục tiêu, phạm vi và tiêu chí đạt của một bài load test.
- Phân biệt throughput, concurrency, latency, error rate và dropped iterations.
- Chọn k6 hoặc wrk theo mô hình tải và giao thức cần kiểm thử.
- Thiết kế ramp-up, steady state, stress, spike và soak test.
- Dùng k6 để tạo tải theo tốc độ request mục tiêu và đặt thresholds.
- Dùng wrk để đo tải HTTP bằng số thread, kết nối và thời lượng.
- Đối chiếu kết quả client với Nginx, upstream và tài nguyên host/container.
- Đo riêng cache warm/cold, TLS, keepalive, load balancing và rate limiting.
- Lưu kết quả có thể so sánh, lặp lại và dùng trong CI/CD.

## 1. Xác định mục tiêu và phạm vi đo tải

Load test là một thử nghiệm có kiểm soát. Trước khi chạy công cụ, cần nêu rõ câu hỏi muốn trả lời, đường đi request và tiêu chí chấp nhận. Nếu mục tiêu mơ hồ, kết quả dễ bị hiểu nhầm hoặc không thể so sánh giữa các lần chạy.

### 1.1. Những câu hỏi một bài đo tải có thể trả lời

- Nginx phục vụ được bao nhiêu request/second ở mức độ trễ p95 đã đặt?
- Khi tăng số client đồng thời, latency và error rate thay đổi thế nào?
- Reverse proxy có thêm bao nhiêu độ trễ so với backend truy cập trực tiếp?
- Upstream nào trở thành điểm nghẽn khi Nginx cân bằng tải qua nhiều backend?
- Cache có giảm thời gian phản hồi và tải backend hay không?
- TLS handshake, HTTP keepalive hoặc upstream keepalive ảnh hưởng ra sao?
- Rate limiter trả 429/503 đúng policy khi tải vượt ngưỡng không?
- Hệ thống có duy trì chất lượng trong một khoảng thời gian dài không?
- Khi một backend chậm hoặc mất kết nối, Nginx retry/failover có làm latency tăng đột biến không?

Mỗi bài nên ưu tiên một mục tiêu chính. Có thể thu thập nhiều metric cùng lúc, nhưng không nên thay đổi nhiều yếu tố độc lập trong một lần thử vì khó xác định nguyên nhân.

### 1.2. Xác định đúng đường đi request

Ví dụ đường đi reverse proxy:

```text
k6 / wrk load generator
          |
          | HTTP / HTTPS
          v
    Nginx virtual host
          |
          | location / proxy_pass
          v
    upstream pool
       |       |
       v       v
   backend A  backend B
       |       |
       +---+---+
           |
           v
       data/cache
```

Nếu mục tiêu là đo Nginx, request phải đi qua listener và cấu hình Nginx thực tế. Truy cập thẳng backend chỉ đo backend, không đo reverse proxy. Nếu có CDN, WAF hoặc load balancer phía trước, cần ghi rõ bài đo đang bao gồm hay bỏ qua các lớp đó.

Để đo Nginx độc lập, có thể trỏ tên miền thử nghiệm thẳng tới Nginx hoặc dùng môi trường cô lập không có CDN. Để đo trải nghiệm người dùng đầu-cuối, giữ nguyên đường đi production-like và ghi lại từng lớp trung gian.

### 1.3. Viết mục tiêu có thể đo được

Một mục tiêu tốt gồm tải, chất lượng và thời lượng:

> Ở mức 300 request/second trong 10 phút, ít nhất 99% request trả status mong đợi, p95 của HTTP request duration dưới 250 ms, p99 dưới 700 ms và không có dropped iteration.

Các con số trên chỉ là ví dụ. Ngưỡng thật phải dựa trên SLA/SLO, đặc tính endpoint, backend và môi trường. Không dùng một ngưỡng latency chung cho mọi API hoặc static asset.

### 1.4. Xác định phạm vi và điều kiện ban đầu

Ghi lại tối thiểu:

| Hạng mục | Thông tin cần ghi |
| --- | --- |
| Nginx | Version, image digest, module, cấu hình và worker settings |
| Môi trường | VM/container/Kubernetes, CPU/RAM quota, số replica |
| Network | Vị trí load generator, RTT, DNS, firewall và bandwidth |
| Request | Method, path, headers, body size và tỷ lệ từng endpoint |
| Protocol | HTTP/1.1, HTTP/2, HTTPS, WebSocket hoặc gRPC |
| Cache | Bật/tắt, key, TTL, warm/cold và expected hit ratio |
| Upstream | Số backend, thuật toán cân bằng tải, keepalive, health |
| Traffic | Target RPS, concurrency, ramp-up, duration |
| Dataset | Dữ liệu thử nghiệm, độ phân tán key, kích thước response |
| Quality gate | p95/p99, error rate, dropped iterations và resource limit |

Nếu một lần đo dùng image, cấu hình, số replica hoặc dataset khác lần trước thì không thể so sánh trực tiếp như một phép benchmark đồng nhất.

## 2. Hiểu các chỉ số tải và độ trễ

Các chỉ số tải có liên quan nhưng không thể thay thế cho nhau. Cần đọc chúng cùng nhau để biết hệ thống đang phục vụ nhiều request, xử lý nhanh hay đang tạo hàng đợi.

### 2.1. Throughput và request rate

- **Request rate (RPS):** số request được gửi hoặc hoàn thành trong một giây.
- **Throughput:** lượng công việc hoặc dữ liệu xử lý trong một khoảng thời gian. Có thể đo request/second, response bytes/second hoặc business transaction/second.
- **Achieved RPS:** tốc độ thực tế công cụ tạo tải đạt được.
- **Target RPS:** tốc độ mong muốn trong kịch bản.

Đối với tải HTTP, cần phân biệt request được bắt đầu với request đã hoàn tất. Nếu backend chậm, số request đang chờ tăng lên; công cụ có thể không đạt target rate nếu thiếu virtual user hoặc connection capacity.

### 2.2. Concurrency và số kết nối

Concurrency là số request/operation đang diễn ra cùng thời điểm. Connection count là số kết nối TCP/HTTP đang mở. Hai khái niệm không giống nhau:

- HTTP keepalive có thể tái sử dụng một connection cho nhiều request tuần tự.
- HTTP/2 có thể multiplex nhiều stream trên một connection.
- Reverse proxy thường có connection từ client tới Nginx và connection khác từ Nginx tới upstream.
- WebSocket giữ connection lâu và có mô hình tải khác request ngắn.

Không suy ra concurrency chỉ từ số connection TCP. Hãy ghi rõ công cụ đang giới hạn số VU, số connection hay tốc độ request.

### 2.3. Latency và percentile

Latency là thời gian từ lúc client bắt đầu thao tác tới khi nhận response theo định nghĩa của công cụ. Các percentile thường dùng:

| Chỉ số | Cách hiểu |
| --- | --- |
| p50 | Một nửa request có latency bằng hoặc thấp hơn giá trị này |
| p90 | 90% request hoàn thành trong hoặc dưới giá trị này |
| p95 | 95% request hoàn thành trong hoặc dưới giá trị này |
| p99 | 99% request hoàn thành trong hoặc dưới giá trị này |
| max | Request chậm nhất quan sát được trong mẫu |

Average latency có thể che giấu tail latency. Ví dụ, hầu hết request rất nhanh nhưng một nhóm nhỏ bị chờ upstream lâu; p95/p99 sẽ thể hiện phần chậm này rõ hơn average.

### 2.4. Error rate và dropped iterations

Các lỗi cần phân biệt:

- HTTP error status do ứng dụng/upstream trả.
- HTTP 429/503 do Nginx rate limiter hoặc upstream.
- HTTP 502/504 do lỗi kết nối hoặc timeout tới backend.
- Connection refused, reset, DNS failure hoặc TLS handshake failure.
- Timeout ở client hoặc generator.
- Request bị bỏ lỡ trong mô hình arrival-rate vì k6 không có đủ VU để bắt đầu iteration đúng lịch.

`http_req_failed` trong k6 phản ánh request được xem là failed theo expected status và transport error semantics. Mặc định, status 200–399 được xem là thành công; status ngoài dải này thường được xem là failed. Nếu endpoint có status hợp lệ khác mặc định, cấu hình expected statuses phù hợp và dùng `check()`/thresholds để kiểm tra điều kiện nghiệp vụ.

### 2.5. Mối quan hệ giữa throughput, latency và concurrency

Trong một hệ thống ổn định, định luật Little mô tả gần đúng:

\[
L = \lambda W
\]

Trong đó:

- \(L\): số request trung bình đang ở trong hệ thống.
- \(\lambda\): throughput trung bình (request/second).
- \(W\): thời gian trung bình trong hệ thống (second).

Ví dụ, nếu hệ thống hoàn thành 200 request/second và thời gian trung bình là 0,1 giây thì số request trung bình đang xử lý xấp xỉ 20. Đây là quan hệ trung bình trong trạng thái ổn định, không phải công thức bảo đảm hiệu năng hay thay thế đo concurrency thực tế.

### 2.6. Các percentile phải gắn với endpoint và workload

Một bài test gồm health check, trang tĩnh và API truy vấn database có thể có latency rất khác nhau. Nếu gộp tất cả vào một p95, kết quả có thể che endpoint chậm. Dùng tag hoặc nhóm metric theo endpoint/transaction để đặt threshold phù hợp.

## 3. Chọn k6, wrk hoặc công cụ tương đương

Công cụ cần phù hợp với giao thức, mô hình tạo tải, khả năng scripting và mức độ báo cáo cần thiết.

### 3.1. So sánh nhanh

| Công cụ | Điểm mạnh | Phù hợp với |
| --- | --- | --- |
| k6 | Kịch bản JavaScript, VU, arrival-rate executors, checks, thresholds, HTTP/WebSocket/gRPC | Load test có workload rõ, quality gate và tích hợp CI |
| wrk | Nhẹ, hiệu năng cao, đa luồng, Lua scripting | Benchmark HTTP/1.x ngắn, đo throughput và latency với concurrency xác định |
| wrk2 | Dựa trên wrk, hỗ trợ constant-throughput rate để giảm coordinated omission | Bài benchmark cần điều khiển request rate cố định |
| ApacheBench (ab) | Lệnh đơn giản, ít phụ thuộc | Smoke/benchmark HTTP cơ bản, tải nhỏ |
| vegeta | Target rate, duration, output/report rõ | Kiểm thử HTTP theo tốc độ request định trước |
| JMeter | GUI, nhiều protocol/plugin, test plan phong phú | Test plan phức tạp và nhóm đã dùng hệ sinh thái JMeter |
| Locust | Python, user behavior tùy biến, distributed workers | Workload mô phỏng hành vi người dùng phức tạp |

Không có công cụ nào tự động làm cho kết quả đáng tin. Cấu hình workload, vị trí generator và cách phân tích kết quả quan trọng hơn tên công cụ.

### 3.2. Khi nào chọn k6?

Chọn k6 khi cần:

- Mô phỏng nhiều endpoint và tỷ lệ request khác nhau.
- Dùng virtual user hoặc tốc độ request mục tiêu.
- Đặt thresholds làm quality gate.
- Kiểm tra response body/status bằng checks.
- Gắn tags cho endpoint hoặc nhóm giao dịch.
- Chạy lại kịch bản trong pipeline CI/CD.
- Kiểm thử HTTP, WebSocket hoặc gRPC bằng API tương ứng của k6.

k6 dùng JavaScript cho kịch bản nhưng runtime và mô hình thực thi riêng; không phải môi trường trình duyệt Node.js đầy đủ. Chỉ dùng API được k6 hỗ trợ.

### 3.3. Khi nào chọn wrk?

Chọn wrk khi cần benchmark HTTP nhanh, ít thành phần, có số thread và số connection rõ ràng. Các tùy chọn thường dùng:

- `-t`: số worker thread của wrk.
- `-c`: số HTTP connection đồng thời.
- `-d`: thời lượng chạy.
- `--latency`: hiển thị thống kê latency.
- `-s`: nạp Lua script để tùy chỉnh request.

wrk phù hợp để đo khả năng phục vụ HTTP ở một mức concurrency nhất định. Nó không phải công cụ đặt request rate cố định trong mọi bản build. Số RPS thực tế phụ thuộc tốc độ server, latency và connection reuse.

### 3.4. Mô hình closed workload và open workload

- **Closed model:** số người dùng/virtual user cố định; mỗi user gửi request, chờ hoàn tất rồi mới tiếp tục. Khi server chậm, tốc độ gửi tự giảm.
- **Open model:** request được lên lịch theo tốc độ đến định trước; nếu server chậm, hệ thống phải xử lý hàng đợi hoặc báo không đủ VU để phát request đúng lịch.

k6 `constant-vus`/`ramping-vus` thường mô phỏng closed model; `constant-arrival-rate`/`ramping-arrival-rate` mô phỏng open model. wrk với số connection cố định thường có hành vi closed-loop. Khi đánh giá API cần đáp ứng RPS mục tiêu, open model giúp quan sát điều gì xảy ra khi arrival rate giữ nguyên trong lúc latency tăng.

### 3.5. Coordinated omission

Với mô hình closed-loop, nếu server chậm, client chờ response rồi mới gửi request kế tiếp. Trong khoảng server đang chậm, ít request mới được gửi; phép đo có thể không phản ánh đầy đủ độ trễ mà một hệ thống nhận request theo tốc độ bên ngoài phải chịu. Hiện tượng này thường được gọi là coordinated omission.

Để đo theo arrival rate cố định, dùng công cụ/mode hỗ trợ open workload như k6 arrival-rate executor hoặc wrk2. Ghi rõ mô hình đã dùng khi báo cáo; không so sánh trực tiếp p99 từ hai mô hình khác nhau mà không giải thích.

### 3.6. Giới hạn giao thức

wrk chủ yếu dành cho HTTP/1.x. Không dùng wrk để kết luận hiệu năng HTTP/2, WebSocket hoặc gRPC. Với các giao thức này, chọn k6 hoặc công cụ có hỗ trợ đúng protocol và mô hình stream/connection. Bài đo HTTP/1.1 không đại diện cho tải HTTP/2 multiplexing hoặc gRPC streaming.

## 4. Thiết kế workload sát hành vi thật

Workload mô tả những gì client làm, bao gồm endpoint, tỷ lệ request, dữ liệu, thời gian chờ và đặc điểm kết nối. Một bài test chỉ lặp lại GET /healthz có thể hữu ích để đo static path, nhưng không đại diện cho API production có authentication, database và response lớn.

### 4.1. Lập request mix

Ví dụ workload minh họa:

| Nhóm request | Tỷ lệ | Đặc điểm |
| --- | ---: | --- |
| GET /catalog | 50% | Response cacheable, payload nhỏ |
| GET /api/items | 25% | Upstream đọc dữ liệu |
| GET /api/profile | 15% | Có kiểm tra identity, response riêng user |
| POST /api/search | 10% | Request body nhỏ, xử lý tốn CPU |

Tỷ lệ phải dựa trên traffic đã tổng hợp và được phép sử dụng, không sao chép dữ liệu cá nhân hoặc token thật. Nếu có nhiều loại client, hãy mô hình hóa tỷ lệ và hành vi của từng loại.

### 4.2. Chọn dữ liệu đại diện

- Dùng dữ liệu thử nghiệm có kích thước và cardinality gần thực tế.
- Tránh một ID duy nhất nếu production có nhiều key; một key duy nhất có thể làm cache hit ratio cao bất thường.
- Dùng payload đúng Content-Type và kích thước.
- Tách GET cacheable khỏi POST/PUT không cacheable.
- Không tái sử dụng một session/token thật cho toàn bộ generator.
- Nếu test authentication, dùng tài khoản thử nghiệm và cơ chế cấp credential riêng.

### 4.3. Connection reuse và keepalive

HTTP keepalive giúp tái sử dụng connection, giảm chi phí TCP/TLS handshake. Cần ghi rõ client có giữ connection hay tạo connection mới cho từng request. Đo hai trường hợp khác nhau nếu muốn biết chi phí handshake và hiệu năng steady-state.

Ở Nginx reverse proxy, client keepalive và upstream keepalive là hai cấu hình khác nhau. Client có thể giữ connection tới Nginx trong khi Nginx tạo/giữ connection riêng tới backend. Kiểm tra cả hai lớp.

### 4.4. Cache warm và cache cold

Tách ít nhất hai kịch bản:

- **Cold cache:** cache rỗng hoặc key chưa được truy cập; request phải đi tới upstream.
- **Warm cache:** cache đã được làm nóng bằng tập key xác định; đo cache hit và giảm tải backend.

Ghi cache status nếu log format có biến phù hợp như `$upstream_cache_status`. Không xóa cache production hoặc làm mất dữ liệu phục vụ người dùng để tạo cold-cache test. Dùng cache zone riêng trong staging/lab.

### 4.5. TLS và giao thức

Ghi rõ TLS có được bật không, phiên bản TLS, certificate chain, SNI, HTTP version và cách tái sử dụng connection. Một bài test HTTPS với connection reuse khác nhiều so với việc tạo handshake mới cho từng request.

Nếu cần đo TLS handshake, tách một scenario chuyên biệt và thu metric thời gian connect/TLS. Không gộp kết quả handshake mới vào cùng nhóm với HTTP keepalive rồi kết luận về server processing.

### 4.6. Tạo dữ liệu tải nhưng không phá dữ liệu

Dùng endpoint đọc hoặc dữ liệu test được reset theo quy trình. Với POST/PUT/DELETE, xác định idempotency, cleanup và giới hạn số bản ghi. Tránh gửi request tạo đơn hàng, thanh toán, gửi email/SMS hoặc kích hoạt tác vụ thật nếu chưa có môi trường giả lập.

### 4.7. Chuẩn hóa request mix theo giai đoạn

Một bài test có thể có giai đoạn warm-up, steady-state và cool-down. Giữ request mix nhất quán trong các giai đoạn so sánh. Nếu thay tỷ lệ endpoint trong khi tăng tải, không thể biết latency tăng do RPS hay do request mix nặng hơn.

## 5. Thiết kế các giai đoạn của bài test

Một lần chạy có ramp-up, steady state và cool-down giúp phân biệt phản ứng lúc tăng tải với khả năng duy trì tải. Tùy mục tiêu, có thể bổ sung stress, spike hoặc soak test.

### 5.1. Smoke test

Mục đích là xác nhận đường đi và script hoạt động:

- Gửi một vài request tới đúng hostname/port.
- Xác nhận TLS, DNS, virtual host và route.
- Kiểm tra status, response body và header cần thiết.
- Xác nhận Nginx có thể kết nối upstream.
- Giữ tải thấp, thời gian ngắn.

Smoke test không đo capacity. Nếu smoke test còn lỗi, không tăng tải.

### 5.2. Baseline test

Chạy ở mức tải thấp, ổn định để lấy mốc ban đầu. Ghi latency, RPS, error rate, CPU/RAM, upstream timing và cache status. Baseline dùng để so sánh sau khi thay cấu hình hoặc image.

### 5.3. Load test

Tăng tải tới mức dự kiến trong vận hành và giữ steady state đủ lâu để quan sát. Ví dụ:

| Giai đoạn | Tải minh họa | Thời lượng |
| --- | ---: | ---: |
| Warm-up | 20 RPS | 1 phút |
| Ramp-up | 20 → 200 RPS | 3 phút |
| Steady state | 200 RPS | 10 phút |
| Cool-down | 200 → 0 RPS | 1 phút |

Tải minh họa phải được hiệu chỉnh theo SLO và sức chứa môi trường. Thời gian quá ngắn có thể chỉ đo cache nóng, chưa phản ánh GC, connection churn, log rotation hoặc backend pool exhaustion.

### 5.4. Stress test

Tăng tải vượt mức dự kiến theo từng bước để tìm điểm chất lượng bắt đầu suy giảm. Quan sát:

- p95/p99 bắt đầu tăng mạnh ở mức nào.
- Error rate và 502/503/504 tăng khi nào.
- CPU, memory, file descriptor, network hoặc connection pool đạt giới hạn nào.
- Hệ thống phục hồi thế nào sau khi giảm tải.

Stress test nhằm hiểu giới hạn và chế độ suy giảm. Không cần làm backend sập hoàn toàn để tìm bottleneck; dừng khi đạt điều kiện dừng đã đặt.

### 5.5. Spike test

Tạo một bước nhảy tải nhanh, ví dụ từ 20 RPS lên 300 RPS, giữ ngắn rồi hạ xuống. Dùng để quan sát queue, autoscaling, DNS, cache miss, upstream connection và khả năng phục hồi sau burst.

### 5.6. Soak test

Giữ tải trung bình hoặc gần tải dự kiến trong thời gian dài hơn. Tìm:

- Memory tăng dần hoặc leak.
- File descriptor/connection không được giải phóng.
- Cache growth hoặc disk usage tăng.
- Log volume và log rotation.
- Timer, timeout hoặc retry tích lũy.
- Latency drift sau thời gian chạy.

Không dùng một soak test ngắn vài chục giây để kết luận về ổn định nhiều giờ.

### 5.7. Capacity test

Tăng target rate theo bậc và ghi lại mức cao nhất vẫn đáp ứng quality gate. Ví dụ tăng 50, 100, 150, 200, 250 RPS, mỗi mức giữ vài phút. Capacity phải luôn gắn với endpoint mix, p95/p99, error rate và cấu hình cụ thể; không phải một con số cố định của Nginx.

### 5.8. Điều kiện dừng

Đặt stop condition trước khi chạy:

- Error rate vượt ngưỡng an toàn trong một khoảng liên tục.
- p99 vượt giới hạn trong nhiều cửa sổ đo.
- CPU/memory/disk/network chạm ngưỡng vận hành.
- Backend health check thất bại hoặc replica mất readiness.
- Tỷ lệ 502/503/504 tăng bất thường.
- Có ảnh hưởng tới dịch vụ dùng chung hoặc traffic ngoài bài test.

Có người theo dõi dashboard và quyền dừng generator. Không tiếp tục chỉ để đạt một con số RPS khi hệ thống đã ở trạng thái không an toàn.

## 6. Dùng k6 để đo tải theo kịch bản

k6 phù hợp khi muốn kiểm soát tốc độ request, mô phỏng nhiều VU, xác nhận response và đặt ngưỡng pass/fail. Một script nên có endpoint rõ, tags ổn định, checks và thresholds.

### 6.1. Script k6 tối thiểu

Tạo file `load.js`:

```javascript
import http from 'k6/http';
import { check } from 'k6';

const BASE_URL = __ENV.BASE_URL || 'http://127.0.0.1:18089';

export const options = {
  scenarios: {
    steady_load: {
      executor: 'constant-arrival-rate',
      rate: 100,
      timeUnit: '1s',
      duration: '3m',
      preAllocatedVUs: 40,
      maxVUs: 160,
      gracefulStop: '30s',
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<300', 'p(99)<800'],
    checks: ['rate>0.99'],
    dropped_iterations: ['count==0'],
  },
};

export default function () {
  const response = http.get(BASE_URL + '/', {
    tags: { name: 'home' },
  });

  check(response, {
    'status is 200': (res) => res.status === 200,
  });
}
```

Trong ví dụ, mỗi iteration phát một request. `constant-arrival-rate` cố gắng bắt đầu 100 iteration mỗi giây trong 3 phút. Vì mỗi iteration chỉ có một request, target tương ứng khoảng 100 request/second. Nếu một iteration phát nhiều request, iteration rate không còn bằng request rate.

### 6.2. Hiểu các trường cấu hình

| Trường | Ý nghĩa |
| --- | --- |
| `executor` | Mô hình tạo tải; `constant-arrival-rate` là open model |
| `rate` | Số iteration trong một `timeUnit` |
| `timeUnit` | Khoảng thời gian để tính rate |
| `duration` | Thời gian phát iteration |
| `preAllocatedVUs` | Số VU chuẩn bị sẵn |
| `maxVUs` | Giới hạn VU có thể cấp thêm |
| `gracefulStop` | Thời gian cho iteration đang chạy kết thúc khi scenario dừng |
| `thresholds` | Điều kiện đánh giá metric để xác định pass/fail |

Với arrival-rate executor, cần đủ VU để hoàn thành iteration và tiếp tục nhận lịch mới. Nếu không đủ VU, k6 ghi nhận `dropped_iterations`. Tăng `maxVUs` không phải cách duy nhất để sửa: request có thể chậm do server, generator có thể hết CPU hoặc network đã bão hòa.

### 6.3. Chạy và truyền base URL

Chạy kịch bản:

```bash
k6 run --env BASE_URL=http://127.0.0.1:18089 load.js
```

Có thể trỏ tới staging hoặc hostname test:

```bash
k6 run --env BASE_URL=https://nginx-staging.example.test load.js
```

Chỉ dùng endpoint mà nhóm kiểm thử được phép tạo tải. Không đưa token thật vào command line vì command history và process listing có thể làm lộ giá trị. Nếu test authentication, lấy credential test từ secret store hoặc cơ chế bảo vệ của CI, không in header vào log.

### 6.4. Hiểu metric và thresholds

- `http_req_duration`: thời gian gửi request, chờ response và nhận response body; không bao gồm toàn bộ thời gian blocked, TCP connecting hoặc TLS handshaking.
- `http_req_waiting`: thời gian chờ response đầu tiên từ server (TTFB).
- `http_req_connecting`: thời gian thiết lập TCP connection.
- `http_req_tls_handshaking`: thời gian TLS handshake.
- `http_req_blocked`: thời gian chờ trước khi bắt đầu request, có thể gồm chờ connection slot.
- `http_req_failed`: tỷ lệ request được k6 xem là failed theo expected status/transport error semantics.
- `dropped_iterations`: iteration không thể bắt đầu đúng lịch trong arrival-rate executor.
- `checks`: tỷ lệ assertion trong script thành công.

Theo mặc định, k6 xem status HTTP từ 200 tới 399 là thành công; status ngoài dải này thường làm request failed. Dùng `check()` để xác nhận điều kiện nghiệp vụ cụ thể. `check()` không tự làm bài test thất bại khi assertion sai nếu không có threshold tương ứng; vì vậy, đặt threshold cho `checks` khi đó là quality gate.

### 6.5. Gắn tags để tách endpoint

Nếu script gọi nhiều endpoint, gắn tag `name` ổn định:

```javascript
http.get(BASE_URL + '/catalog', {
  tags: { name: 'catalog' },
});

http.get(BASE_URL + '/api/items', {
  tags: { name: 'items' },
});
```

Tránh dùng URL có ID động làm tên metric vì tạo cardinality lớn. Dùng route name hoặc template để tổng hợp p95/p99 theo endpoint.

### 6.6. Mô phỏng ramping virtual users

Khi muốn mô hình closed workload, có thể dùng `ramping-vus`:

```javascript
export const options = {
  stages: [
    { duration: '1m', target: 20 },
    { duration: '3m', target: 100 },
    { duration: '5m', target: 100 },
    { duration: '1m', target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<400'],
  },
};
```

Số VU không phải số request/second. Mỗi VU chạy vòng lặp theo thời gian response và logic script; khi latency tăng, tốc độ request của closed model thường giảm.

### 6.7. Đặt thresholds theo SLO

Thresholds là quality gate tự động. Ví dụ:

```javascript
thresholds: {
  http_req_failed: ['rate<0.005'],
  http_req_duration: ['p(95)<250', 'p(99)<700'],
  checks: ['rate>0.995'],
  dropped_iterations: ['count==0'],
}
```

Không sao chép ngưỡng ví dụ vào production một cách máy móc. Chọn ngưỡng dựa trên SLO, thời gian đo, request mix và mức độ tin cậy của môi trường. Với endpoint có SLA khác nhau, dùng tags và metric thresholds tương ứng.

### 6.8. Khi nào dropped_iterations là tín hiệu của generator?

Nếu k6 không đủ VU để bắt đầu iteration đúng thời điểm, `dropped_iterations` tăng. Có thể do:

- `preAllocatedVUs`/`maxVUs` thấp so với duration của iteration.
- Endpoint chậm khiến VU bị chiếm lâu.
- Load generator thiếu CPU/RAM/network.
- Script có sleep hoặc xử lý đồng bộ tốn thời gian.
- Server đã quá tải khiến iteration kéo dài.

Theo dõi CPU/RAM của generator. Không tăng VU vô hạn vì generator có thể trở thành bottleneck và kết quả không còn phản ánh Nginx.

## 7. Dùng wrk để benchmark HTTP

wrk là công cụ benchmark HTTP nhẹ, phù hợp khi cần tạo tải bằng một số thread và connection xác định. Nó cho biết throughput đạt được trong mô hình connection cố định, không thay thế open-arrival test.

### 7.1. Lệnh cơ bản

```bash
wrk -t4 -c100 -d60s --latency http://127.0.0.1:18089/
```

Ý nghĩa:

- `-t4`: 4 worker thread của wrk.
- `-c100`: duy trì tối đa 100 connection.
- `-d60s`: chạy trong 60 giây.
- `--latency`: hiển thị latency distribution.

Bắt đầu với concurrency thấp, xác nhận Nginx hoạt động, sau đó tăng dần. Không mặc định 100 connection là tải phù hợp với mọi hệ thống.

### 7.2. Tăng tải theo bậc

Ví dụ:

```bash
wrk -t2 -c20 -d60s --latency http://127.0.0.1:18089/
wrk -t4 -c50 -d60s --latency http://127.0.0.1:18089/
wrk -t4 -c100 -d60s --latency http://127.0.0.1:18089/
wrk -t8 -c200 -d60s --latency http://127.0.0.1:18089/
```

Giữ nguyên endpoint, payload, host và môi trường khi so sánh các mức concurrency. Mỗi lần chạy nên có warm-up và thời lượng đủ để ổn định.

### 7.3. Dùng Lua script để tạo request mix

Tạo file `requests.lua`:

```lua
local counter = 0

request = function()
    counter = counter + 1

    if counter % 4 == 0 then
        return wrk.format("GET", "/api/items")
    end

    return wrk.format("GET", "/catalog")
end
```

Chạy:

```bash
wrk -t4 -c100 -d90s --latency -s requests.lua http://127.0.0.1:18089
```

Ví dụ này gửi khoảng một request `/api/items` cho mỗi bốn request và phần còn lại tới `/catalog`. Đây là mix xác định theo bộ đếm của mỗi thread, không phải random sampling chính xác theo xác suất toàn cục. Nếu cần phân phối ngẫu nhiên hoặc dữ liệu động, viết Lua script phù hợp và ghi lại seed/dataset để tái lập.

### 7.4. Đọc kết quả wrk

Kết quả thường gồm:

- Requests/sec: tốc độ request hoàn thành quan sát được.
- Transfer/sec: lượng dữ liệu truyền mỗi giây.
- Latency statistics: trung bình, độ lệch và phân vị theo bản wrk.
- Socket errors: connect, read, write hoặc timeout.

RPS cao hơn không nhất thiết tốt hơn nếu latency p99 tăng mạnh hoặc error xuất hiện. Đọc latency và error cùng với achieved RPS.

### 7.5. Giới hạn của wrk

wrk dùng mô hình connection/worker và tốc độ phát request phụ thuộc response time. Không coi `-c100` là 100 RPS; đó là số connection đồng thời. Không dùng wrk cơ bản để đặt target rate cố định, đo WebSocket/gRPC hoặc kết luận hiệu năng HTTP/2 multiplexing.

## 8. Quan sát Nginx, upstream và load generator

Kết quả từ k6/wrk là góc nhìn client. Để tìm bottleneck, cần ghép chúng với metric của Nginx, backend và máy chạy dịch vụ trong cùng khoảng thời gian.

### 8.1. Metric phía client

Thu thập tối thiểu:

- Target và achieved RPS.
- p50, p90, p95, p99 và max latency.
- HTTP failure rate và status distribution.
- Connection/TLS timing.
- Dropped iterations (nếu dùng k6 arrival-rate).
- Response bytes/second và request mix.

Nếu client báo latency cao nhưng Nginx xử lý nhanh, hãy kiểm tra network path, DNS, TLS handshake, load generator và thời gian nhận response body.

### 8.2. Metric Nginx qua access log

Có thể ghi các biến timing/status trong access log:

```nginx
log_format loadtest
    '$time_iso8601 '
    'request_id=$request_id '
    'status=$status '
    'request_time=$request_time '
    'upstream_status=$upstream_status '
    'upstream_connect_time=$upstream_connect_time '
    'upstream_header_time=$upstream_header_time '
    'upstream_response_time=$upstream_response_time '
    'upstream_addr=$upstream_addr '
    'cache=$upstream_cache_status';

access_log /var/log/nginx/loadtest.log loadtest;
```

Các trường hữu ích:

- `$request_time`: thời gian từ khi Nginx đọc byte đầu tiên của request tới khi ghi access log sau khi gửi response.
- `$upstream_connect_time`: thời gian thiết lập kết nối tới upstream.
- `$upstream_header_time`: thời gian nhận response header từ upstream.
- `$upstream_response_time`: thời gian nhận response từ upstream.
- `$upstream_status`: status do upstream trả.
- `$upstream_addr`: địa chỉ upstream được chọn.
- `$upstream_cache_status`: trạng thái cache nếu request đi qua proxy cache.

Khi có retry/failover qua nhiều upstream, một số biến upstream có thể chứa nhiều giá trị theo thứ tự lần thử. Không giả định mọi trường luôn là một số đơn lẻ. Bảo đảm log format không ghi token/cookie/query bí mật; chỉ bật log chi tiết cần thiết trong môi trường test.

### 8.3. Đo trạng thái Nginx

Module `ngx_http_stub_status_module` cung cấp một trang trạng thái cơ bản. Ví dụ:

```nginx
server {
    listen 127.0.0.1:8081;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
```

Các chỉ số cơ bản gồm active connections, accepts, handled, requests, reading, writing và waiting. Endpoint status cần giới hạn mạng truy cập; không phơi bày công khai trên internet.

`stub_status` cần module `ngx_http_stub_status_module` trong binary (kiểm tra bằng `nginx -V`), không thay thế metrics đầy đủ về CPU, memory, latency hoặc upstream. Kết hợp exporter/agent phù hợp với nền tảng nếu cần dashboard chi tiết.

### 8.4. Metric host và container

Theo dõi cùng timestamp:

| Nhóm | Metric |
| --- | --- |
| CPU | utilization, throttling, load average, context switches |
| Memory | RSS/working set, limit, swap, OOM events |
| Network | throughput, packet drops, retransmits, socket errors |
| File descriptor | open FD, limit, accept failures |
| Disk | IOPS, throughput, latency, free space |
| Nginx | active connections, request rate, worker CPU, error log |
| Upstream | request rate, latency, queue, connection pool, saturation |
| Load generator | CPU, RAM, NIC, VU/thread, socket errors |

Nếu generator đã đạt 100% CPU hoặc NIC saturation, RPS quan sát được không đại diện cho capacity Nginx. Có thể cần nhiều generator phân tán và tổng hợp kết quả, đồng thời ghi tổng số worker/instance tạo tải.

### 8.5. Đối chiếu thời gian Nginx và client

`http_req_duration` của k6 đo từ phía client và bao gồm sending, waiting, receiving. `$request_time` của Nginx đo theo vòng đời request phía server. Hai metric không có cùng điểm bắt đầu/kết thúc, nên không trừ trực tiếp để suy ra network latency chính xác.

Nếu client latency tăng cùng `$upstream_response_time`, cần điều tra backend hoặc kết nối upstream. Nếu `$upstream_response_time` ổn định nhưng `$request_time` tăng, kiểm tra thời gian client gửi request, gửi response, buffering hoặc network. Nếu cả Nginx timing ổn định nhưng client latency tăng, xem DNS/TLS/client network/generator.

### 8.6. Phân biệt lỗi của Nginx và lỗi của backend

Đối chiếu `$status`, `$upstream_status` và error log:

- 502: Nginx không nhận được response upstream hợp lệ hoặc kết nối gặp lỗi.
- 503: có thể do Nginx limiter, upstream hoặc ứng dụng; cần kiểm tra nguồn trả.
- 504: Nginx chờ upstream quá thời hạn.
- 429: thường thể hiện rate/quota policy; xác nhận module hoặc ứng dụng đã tạo response.
- 5xx từ upstream: backend trả lỗi, Nginx chuyển tiếp status theo cấu hình.

Một status đơn lẻ không đủ để xác định root cause. Ghép request ID, upstream address, timing và log backend trong cùng khoảng thời gian.

### 8.7. Kiểm tra tải của upstream riêng

Nếu có nhiều backend, thu thập request count, latency, CPU, memory, connection pool và error rate của từng instance. Phân phối không đều có thể do thuật toán cân bằng tải, keepalive, sticky session, endpoint khác nhau hoặc backend readiness.

Khi đánh giá thuật toán, giữ nguyên workload và số replica; thay từng cấu hình một. Xác minh Nginx có thực sự gửi request tới tất cả upstream server mong đợi hay không.

## 9. Các kịch bản kiểm thử chuyên biệt cho Nginx

Một bài đo tải có thể tập trung vào một lớp Nginx. Hãy thiết kế từng scenario riêng để biết tác động của cache, TLS, keepalive, balancing và rate limiting.

### 9.1. Static content và reverse proxy

Đo static file riêng để đánh giá khả năng Nginx phục vụ file trực tiếp. Sau đó đo API qua reverse proxy để đưa upstream vào đường đi.

| Scenario | Request | Điều cần quan sát |
| --- | --- | --- |
| Static | GET file nhỏ/lớn | RPS, bytes/sec, disk/cache, CPU |
| Proxy API | GET tới backend | upstream timing, connection reuse, status |
| Mixed | static + API theo request mix | tài nguyên Nginx và backend dưới tải tổng hợp |

Không dùng health endpoint cực nhẹ làm đại diện cho response API có database hoặc payload lớn.

### 9.2. Cache hit và cache miss

Tạo hai bài đo độc lập:

1. Làm nóng cache bằng tập URL/key xác định, rồi chạy tải trên cùng tập key để đo hit.
2. Dùng key chưa có trong cache hoặc cache zone riêng để đo miss.

Ghi `$upstream_cache_status`, upstream request rate và backend CPU. Kiểm tra cache key có vô tình dùng chung response riêng tư giữa user không; không đưa dữ liệu xác thực thật vào bài test.

### 9.3. TLS handshake và keepalive

So sánh:

- HTTPS với connection reuse.
- HTTPS tạo connection mới thường xuyên.
- HTTP nội bộ trong lab để đo baseline không có TLS.

Thu `http_req_connecting` và `http_req_tls_handshaking` ở client. Đảm bảo SNI/hostname/certificate hợp lệ; nếu bỏ verify TLS để chạy test, ghi rõ đó là phép thử không đánh giá certificate validation.

### 9.4. Upstream keepalive

Đo với upstream keepalive tắt và bật, giữ nguyên số backend, request mix và client behavior. Theo dõi connection count tới backend, connect time và CPU backend.

Không chỉ nhìn latency trung bình. Kiểm tra backend có giới hạn connection, worker hoặc file descriptor không; cấu hình keepalive phía Nginx phải phù hợp với khả năng backend.

### 9.5. Load balancing

Với upstream nhiều server, dùng request đủ đa dạng và kiểm tra phân phối:

- Request count trên từng backend.
- p95/p99 của từng backend.
- Tỷ lệ lỗi và connection reset.
- Khác biệt do weight, least_conn hoặc sticky behavior.
- Thời gian phát hiện backend không khỏe và phục hồi.

Không kỳ vọng mọi thuật toán chia đều chính xác từng request trong mọi workload. `least_conn`, weight, keepalive và thời gian xử lý khác nhau có thể làm số lượng request không bằng nhau.

### 9.6. Rate limiting và burst

Tạo test ở ba mức:

- Dưới rate limit: phần lớn request được phục vụ.
- Gần ngưỡng: quan sát delay/burst.
- Vượt ngưỡng: xác nhận request bị reject theo status đã cấu hình.

Ghi `$limit_req_status`, `$limit_conn_status`, `$status` và upstream status nếu có. Hai biến trạng thái limiter có từ Nginx 1.17.6; kiểm tra phiên bản binary trước khi dùng trong log format. Nếu rate limiter trả 429/503 đúng policy, k6 có thể xem response đó là failed theo expected status mặc định; bài test cần phân biệt “policy hoạt động đúng” với “request nghiệp vụ thành công”.

### 9.7. Retry, timeout và backend failure

Trong staging/lab, làm một backend chậm hoặc tạm ngừng theo kịch bản được kiểm soát. Đo:

- Client latency và tỷ lệ 502/504.
- Số lần upstream retry.
- Thời gian Nginx chuyển sang backend khác.
- Request bị gửi lặp và ảnh hưởng idempotency.
- Thời gian hệ thống trở lại bình thường sau khi backend phục hồi.

Không làm backend production mất kết nối để thử failover nếu chưa có kế hoạch được phê duyệt.

### 9.8. WebSocket và gRPC

Dùng công cụ hỗ trợ đúng protocol:

- WebSocket: đo số connection đồng thời, handshake success, message rate, payload size, ping/pong và disconnect.
- gRPC: đo RPC/s, latency theo method, status code, stream duration, message size và số stream đồng thời.

Không dùng wrk HTTP/1.1 để thay thế bài đo WebSocket/gRPC. Với k6, dùng API WebSocket/gRPC tương ứng và xác định rõ một iteration đại diện cho một handshake, một message hay một RPC.

## 10. Lab: đo tải Nginx cục bộ bằng k6 và wrk

Lab dùng Nginx container chỉ bind vào loopback, sau đó chạy k6 hoặc wrk từ máy phát tải. Mục tiêu là luyện quy trình smoke → load → đọc kết quả và kiểm tra generator. Đây là bài thực hành công cụ, không phải benchmark để công bố capacity production.

### 10.1. Điều kiện cần

- Docker Engine đang hoạt động.
- k6 được cài trên máy chạy lệnh; wrk là tùy chọn.
- Port host 18089 chưa được chương trình khác sử dụng.
- Thư mục hiện tại có file load.js đã tạo ở mục 6.

### 10.2. Khởi chạy Nginx lab

Chạy image Nginx trên loopback:

```bash
docker run --rm --detach --name nginx-load-lab --publish 127.0.0.1:18089:80 nginx:stable
```

Kiểm tra response trước khi tạo tải:

```bash
curl -i http://127.0.0.1:18089/
docker logs nginx-load-lab
```

Request phải trả response thành công. Nếu port đã được sử dụng, chọn port khác và truyền URL tương ứng vào k6/wrk.

### 10.3. Chạy k6

```bash
k6 run --env BASE_URL=http://127.0.0.1:18089 load.js
```

Script mẫu gọi trang mặc định của Nginx và phát khoảng 100 iteration/second trong 3 phút. Vì mỗi iteration gửi một request, tốc độ mục tiêu là khoảng 100 request/second. Quan sát:

- http_req_duration và p95/p99.
- http_req_failed và checks.
- dropped_iterations.
- CPU/RAM của máy đang chạy k6 và Docker.

Nếu có dropped iteration hoặc generator đạt giới hạn tài nguyên, giảm target rate hoặc chuyển generator sang máy riêng trước khi đánh giá Nginx.

### 10.4. Chạy wrk

Chạy sau khi k6 đã kết thúc:

```bash
wrk -t4 -c50 -d60s --latency http://127.0.0.1:18089/
```

Lặp lại với các mức connection thấp/cao, giữ nguyên thời lượng và endpoint. Không chạy đồng thời k6 và wrk trên cùng lab khi muốn so sánh vì hai generator sẽ cạnh tranh CPU/network và làm sai kết quả.

### 10.5. So sánh và ghi kết quả

Tạo bảng kết quả:

| Lần chạy | Công cụ/mô hình | Target hoặc concurrency | Achieved RPS | p95 | p99 | Error rate | Ghi chú |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| 1 | k6 constant arrival | 100 iter/s | ... | ... | ... | ... | ... |
| 2 | wrk closed-loop | 50 connections | ... | ... | ... | ... | ... |

Không so sánh trực tiếp hai hàng như hai phép đo cùng mô hình. k6 arrival-rate cố định lịch iteration; wrk với connection cố định tự thay đổi tốc độ theo response time. Bảng giúp lưu lại điều kiện và kết quả để phân tích.

### 10.6. Dừng và dọn lab

```bash
docker stop nginx-load-lab
```

Container được khởi chạy với tùy chọn --rm, vì vậy sẽ bị xóa sau khi dừng. Không chạy lệnh dọn dẹp với tên container production hoặc container không thuộc lab.

## 11. Phân tích kết quả và tìm bottleneck

Kết quả benchmark cần được diễn giải theo chuỗi nguyên nhân. RPS giảm hoặc latency tăng chỉ là triệu chứng; phải đối chiếu metric để xác định điểm nghẽn.

### 11.1. Đọc bảng kết quả theo thứ tự

1. Kiểm tra generator có đạt target rate không.
2. Xem error rate và status distribution.
3. Xem p50/p95/p99 để phát hiện tail latency.
4. Đối chiếu CPU, memory, network và file descriptor của Nginx.
5. Đối chiếu upstream timing, backend resource và connection pool.
6. Kiểm tra cache hit/miss, TLS handshake và keepalive.
7. So sánh với baseline có cùng cấu hình và workload.

Nếu target RPS không đạt, không được kết luận server đã đạt capacity ở mức achieved RPS mà không tìm hiểu lý do. Generator có thể không phát đủ request hoặc server đã quá tải.

### 11.2. Một số dấu hiệu bottleneck

| Quan sát | Khả năng cần điều tra |
| --- | --- |
| Nginx CPU cao, upstream timing thấp | TLS, compression, logging, regex/location, worker/process hoặc CPU quota |
| Nginx CPU thấp, upstream response time cao | Backend CPU/DB, queue, connection pool hoặc downstream dependency |
| upstream_connect_time cao | DNS, TCP connect, backend accept queue, network hoặc connection churn |
| upstream_header_time cao | Backend xử lý trước khi gửi header chậm |
| request_time cao nhưng upstream time thấp | Client upload/download, response body lớn, buffering hoặc network |
| p99 tăng, p50 ổn định | Một nhóm request bị chậm, retry, queue hoặc backend không đồng đều |
| 502/504 tăng | Upstream reset/refused, timeout, backend restart hoặc network |
| 429/503 tăng ở ngưỡng nhất định | Rate/connection limit hoặc capacity policy |
| Cache hit cao nhưng backend vẫn quá tải | Cache key/method mismatch, request không cacheable hoặc workload miss khác |
| Nginx chậm và generator CPU cao | Generator là bottleneck; kết quả chưa cô lập được server |

Các dấu hiệu là giả thuyết ban đầu, không phải kết luận. Cần kiểm tra log, metric và cấu hình thực tế.

### 11.3. Kiểm tra status và error log

Phân nhóm response:

- 2xx/3xx: response theo luồng thành công dự kiến.
- 4xx: request/client/policy; 401/403/404 có thể là lỗi test nếu endpoint yêu cầu status khác.
- 429: rate/quota policy.
- 5xx: Nginx, upstream hoặc ứng dụng; tách 500/502/503/504.
- Transport error: không có HTTP response hoặc TLS/connection thất bại.

Đối chiếu access log với error log và backend log bằng request ID hoặc timestamp. Không bật debug log kéo dài chỉ để lấy thêm chi tiết trong một bài tải lớn; debug có thể tạo thêm overhead và log volume.

### 11.4. Kiểm tra độ ổn định giữa các lần chạy

Chạy cùng một kịch bản ít nhất vài lần sau warm-up và so sánh phân phối, không chỉ so sánh một điểm. Nếu kết quả biến động mạnh, tìm nguyên nhân như noisy neighbor, autoscaling, cache state, background job, CPU throttling hoặc network jitter.

Ghi median của nhiều lần chạy khi phù hợp và lưu từng lần riêng để thấy độ phân tán. Không xóa lần chạy thất bại khỏi báo cáo nếu chưa giải thích được nguyên nhân.

### 11.5. Phân biệt capacity với saturation

Capacity là mức tải đáp ứng quality gate đã chọn. Saturation là lúc một tài nguyên/queue chạm giới hạn và hiệu năng bắt đầu suy giảm. Một server có thể đạt throughput cao nhưng p99 vượt SLO; mức đó không phải capacity hữu ích cho dịch vụ.

Báo cáo nên nêu rõ mức tải tối đa còn đạt p95/p99 và error rate, cùng tài nguyên đã gần bão hòa.

### 11.6. Lỗi phổ biến khi thiết kế bài đo

- Chạy test trên generator cùng máy với Nginx rồi coi kết quả là server capacity.
- Chỉ đo GET /healthz và suy rộng sang API/database.
- Không làm rõ cache warm/cold.
- So sánh wrk closed-loop với k6 arrival-rate mà không nêu mô hình.
- Tăng connection mà không đo CPU/RAM/file descriptor generator.
- Chạy quá ngắn, bỏ qua warm-up hoặc không giữ steady state.
- Không ghi phiên bản image, config, replica và dataset.
- Đặt threshold không liên quan tới SLO.
- Không xác nhận request thực sự đi qua Nginx cần đo.
- Chạy tải quá mức trên dịch vụ dùng chung mà không có điều kiện dừng.

## 12. Vận hành load test trong CI/CD và báo cáo

Load test cần được tích hợp theo mức độ phù hợp. Không phải commit nào cũng cần stress/soak test kéo dài; có thể phân tầng kiểm thử để giữ feedback nhanh và giảm chi phí.

### 12.1. Phân tầng trong pipeline

| Giai đoạn | Loại test | Mục tiêu |
| --- | --- | --- |
| Pull request | Config test + smoke | Phát hiện syntax, route và upstream cơ bản |
| Build/release candidate | Baseline/load ngắn | Phát hiện regression rõ rệt |
| Nightly | Load/capacity theo profile | Theo dõi thay đổi hiệu năng theo ngày |
| Trước release lớn | Stress/spike/soak có kiểm soát | Xác nhận khả năng chịu tải và phục hồi |
| Sau deploy | Smoke/synthetic nhỏ | Xác nhận đường đi thực tế sau rollout |

Dùng runner riêng hoặc môi trường có tài nguyên ổn định cho bài đo hiệu năng. Shared CI runner thường có biến động CPU/network khiến benchmark khó tái lập.

### 12.2. Giữ artifact và metadata

Lưu:

- Script k6/Lua và version công cụ.
- Image digest và Nginx config revision.
- Môi trường, số replica, CPU/RAM quota.
- Target RPS/concurrency, ramp, duration.
- Dataset/request mix và cache state.
- Kết quả summary, raw metrics nếu cần.
- Dashboard snapshot hoặc metric export.
- Ghi chú thay đổi và lý do rerun.

Không lưu token, cookie, password, private key hoặc dữ liệu cá nhân trong script/artifact. Dùng credential thử nghiệm được cấp qua secret store và xóa/rotate theo chính sách.

### 12.3. Đặt quality gate hợp lý

Quality gate có thể kiểm tra:

- Error rate dưới ngưỡng.
- p95/p99 không vượt SLO.
- Dropped iterations bằng 0 khi dùng arrival-rate.
- Achieved RPS đạt target trong steady state.
- Không có 502/503/504 bất thường.
- CPU/memory không vượt giới hạn vận hành.

Đặt threshold cho một cửa sổ steady-state; tránh đánh giá chung cả warm-up/cool-down nếu mục tiêu là latency ổn định. Có thể dùng tags để áp dụng threshold khác nhau cho endpoint khác nhau.

### 12.4. Tránh benchmark gây nhiễu production

- Ưu tiên staging có cấu hình gần production.
- Nếu cần production load test, phải có lịch, phạm vi, rate cap, người theo dõi và quyền dừng rõ ràng.
- Dùng hostname/endpoint allowlist và chỉ target tài nguyên đã được phê duyệt.
- Không chạy spike/stress tùy tiện qua CDN hoặc hạ tầng dùng chung.
- Tách test data và không kích hoạt side effect thật.
- Theo dõi alert để phát hiện ảnh hưởng ngoài dự kiến.
- Dừng ngay khi có dấu hiệu ảnh hưởng khách hàng hoặc dịch vụ khác.

### 12.5. Mẫu báo cáo ngắn

```text
Test ID:
Date/time:
Target environment:
Nginx image/version/config:
Upstream topology:
Generator/tool/version:
Protocol:
Request mix:
Cache state:
Target RPS / concurrency:
Ramp-up / steady duration / cool-down:
Achieved RPS:
p50 / p95 / p99:
HTTP error rate and status distribution:
Dropped iterations:
Nginx CPU/RAM/connections:
Upstream CPU/RAM/latency:
Generator CPU/RAM/network:
Quality gate:
Result: PASS / FAIL / INCONCLUSIVE
Bottleneck / observations:
Follow-up action:
```

Nếu generator hoặc môi trường không đủ ổn định, kết luận nên là INCONCLUSIVE thay vì PASS. Báo cáo cần nêu giới hạn của phép đo và các yếu tố chưa được kiểm thử.

## 13. Checklist, bài tập và ghi nhớ

### 13.1. Checklist trước khi chạy

1. **Authorization:** xác nhận target, thời gian, rate cap và người chịu trách nhiệm.
2. **Objective:** ghi câu hỏi cần trả lời và SLO/quality gate.
3. **Path:** xác nhận request đi qua Nginx, CDN/WAF và upstream nào.
4. **Environment:** ghi image, config, version, replica và resource limit.
5. **Generator:** kiểm tra CPU/RAM/NIC và vị trí network.
6. **Workload:** định nghĩa endpoint mix, payload, data set và cache state.
7. **Protocol:** ghi HTTP version, TLS, SNI, WebSocket/gRPC nếu có.
8. **Model:** chọn open/closed và giải thích vì sao.
9. **Phases:** đặt warm-up, ramp, steady, cool-down và duration.
10. **Thresholds:** đặt p95/p99, error rate, checks và dropped iterations.
11. **Observability:** đồng bộ thời gian, access log, error log và upstream metrics.
12. **Safety:** đặt stop condition, alert và quyền dừng generator.
13. **Execution:** chạy smoke trước, sau đó tăng tải theo bậc.
14. **Analysis:** đối chiếu client, Nginx, upstream, host và generator.
15. **Repeatability:** lặp lại và ghi lại biến động giữa các lần.
16. **Artifacts:** lưu script, version, config revision và summary.
17. **Privacy:** không dùng token/cookie/dữ liệu người dùng thật trong log hoặc artifact.
18. **Cleanup:** dừng generator, xóa container/test data theo kế hoạch.
19. **Comparison:** chỉ so sánh các lần chạy có điều kiện tương đương.
20. **Conclusion:** ghi PASS/FAIL/INCONCLUSIVE và giới hạn phép đo.

### 13.2. Bài tập vận dụng có đáp án

**Câu 1.** RPS và concurrency khác nhau thế nào?

**Đáp án:** RPS là tốc độ request; concurrency là số request/operation đang diễn ra đồng thời. Số connection không luôn bằng concurrency, nhất là với keepalive và HTTP/2.

**Câu 2.** p95 latency có nghĩa gì?

**Đáp án:** 95% request có latency bằng hoặc thấp hơn giá trị p95; 5% còn lại chậm hơn.

**Câu 3.** Vì sao average latency chưa đủ?

**Đáp án:** Average có thể che tail latency; p95/p99 cho thấy nhóm request chậm.

**Câu 4.** k6 constant-arrival-rate thuộc mô hình nào?

**Đáp án:** Open workload; nó lên lịch iteration theo tốc độ đến định trước.

**Câu 5.** k6 ramping-vus thường mô phỏng mô hình nào?

**Đáp án:** Closed workload với số virtual user thay đổi theo các stage.

**Câu 6.** dropped_iterations tăng có thể chỉ ra điều gì?

**Đáp án:** k6 không có đủ VU để bắt đầu iteration đúng lịch; nguyên nhân có thể từ VU allocation, server chậm hoặc generator thiếu tài nguyên.

**Câu 7.** wrk -c100 có nghĩa là 100 RPS không?

**Đáp án:** Không. Đây là 100 connection đồng thời; achieved RPS phụ thuộc latency và tốc độ xử lý.

**Câu 8.** Vì sao không dùng wrk cơ bản để benchmark gRPC?

**Đáp án:** wrk chủ yếu tạo tải HTTP/1.x; gRPC dùng HTTP/2 và RPC/stream semantics cần công cụ hỗ trợ đúng protocol.

**Câu 9.** Vì sao cần ghi cache warm/cold?

**Đáp án:** Cache hit và miss tạo tải upstream khác nhau; không ghi trạng thái cache sẽ làm hai kết quả khó so sánh.

**Câu 10.** Metric nào của Nginx thể hiện thời gian upstream trả response?

**Đáp án:** $upstream_response_time; nên đối chiếu với $upstream_connect_time, $upstream_header_time và $request_time.

**Câu 11.** Vì sao $request_time không bằng latency client?

**Đáp án:** Hai metric có điểm bắt đầu/kết thúc khác nhau; client còn có DNS, TCP/TLS, network và thời gian nhận dữ liệu.

**Câu 12.** Khi p99 tăng nhưng p50 ổn định, nên kiểm tra gì?

**Đáp án:** Tail latency, queue, retry, backend không đồng đều, connection pool, network và request mix.

**Câu 13.** Vì sao phải theo dõi load generator?

**Đáp án:** Nếu generator hết CPU/RAM/network, nó không phát đủ tải và trở thành bottleneck của phép đo.

**Câu 14.** Khi rate limiter trả 429 đúng policy, k6 có thể báo request failed không?

**Đáp án:** Có. Theo expected status mặc định, 429 nằm ngoài dải thành công 200–399; cần đánh giá riêng policy test và request success.

**Câu 15.** Có nên chạy stress test tùy ý trên production không?

**Đáp án:** Không. Cần phạm vi được phê duyệt, lịch, rate cap, người theo dõi, stop condition và kế hoạch bảo vệ traffic thật.

**Câu 16.** Khi nào kết luận INCONCLUSIVE phù hợp hơn PASS?

**Đáp án:** Khi generator hoặc môi trường không ổn định, target không đạt, observability thiếu hoặc điều kiện test không đủ để xác nhận quality gate.

### 13.3. Ghi nhớ khi vận hành

```text
Define objective and SLO
          |
          v
Describe request path and workload
          |
          v
Choose tool and load model
          |
          v
Smoke test -> Baseline -> Ramp-up
          |
          v
Steady load + collect metrics
          |
          +--> Client: RPS, p95/p99, errors
          +--> Nginx: status, request/upstream time
          +--> Backend: CPU, queue, connection pool
          +--> Generator: CPU, RAM, network, dropped iterations
          |
          v
Compare with quality gates
          |
     +----+-----+
     |          |
    PASS       FAIL / INCONCLUSIVE
     |          |
     v          v
Record result  Find bottleneck / fix test conditions
     |          |
     +----<-----+
          |
          v
Repeat under controlled conditions
```

Ba điều cần giữ rõ:

- **Đo đúng mô hình:** target RPS, VU và connection là các khái niệm khác nhau; ghi rõ open/closed workload.
- **Đọc cả hệ thống:** client latency, Nginx timing, upstream health và generator resource phải được đối chiếu trong cùng khoảng thời gian.
- **Kết luận theo SLO:** capacity có ý nghĩa khi đạt throughput cùng p95/p99 và error rate mục tiêu, trong điều kiện test có thể tái lập.

**Kết luận:** Một bài đo tải đáng tin bắt đầu từ mục tiêu và workload rõ ràng, chọn công cụ đúng mô hình, tăng tải có kiểm soát và quan sát đồng thời client, Nginx, upstream cùng load generator. k6 phù hợp với kịch bản có target arrival rate, checks và thresholds; wrk phù hợp benchmark HTTP theo thread/connection. Hãy lưu điều kiện đo, lặp lại phép thử và chỉ kết luận capacity khi chất lượng vẫn đạt SLO ở mức tải đã ghi nhận.

## Tài liệu tham khảo

- [Grafana k6 — Scenarios and executors](https://grafana.com/docs/k6/latest/using-k6/scenarios/)
- [Grafana k6 — Constant arrival rate executor](https://grafana.com/docs/k6/latest/using-k6/scenarios/executors/constant-arrival-rate/)
- [Grafana k6 — Thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/)
- [Grafana k6 — Built-in metrics](https://grafana.com/docs/k6/latest/using-k6/metrics/reference/)
- [Grafana k6 — Checks](https://grafana.com/docs/k6/latest/using-k6/checks/)
- [wrk — HTTP benchmarking tool](https://github.com/wg/wrk)
- [wrk2 — Constant throughput benchmarking](https://github.com/giltene/wrk2)
- [Nginx — ngx_http_stub_status_module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html)
- [Nginx — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html)
- [Nginx — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html)
