# Phục hồi kết nối và tránh dồn tải khi phụ thuộc hoạt động trở lại

> **Chương:** Sự cố phụ thuộc  
> **Học phần:** DEVOPS_INCIDENT_MANAGEMENT — Quản lý sự cố dịch vụ

**Tình huống mở đầu.** Một payment provider bị gián đoạn trong 12 phút. Trong thời gian đó, circuit breaker mở, request mới bị từ chối nhanh và các worker đưa một phần công việc hợp lệ vào retry queue. Provider công bố đã khôi phục. Hàng nghìn instance cùng đóng kết nối cũ, DNS refresh, mở TLS session mới, warm cache, kéo backlog và gửi lại request gần như đồng thời. Connection pool phía provider nhanh chóng đầy, 429 tăng, latency lại vượt deadline. Một outage vừa giảm tác động đã bị kéo dài bởi chính quá trình phục hồi.

**Dependency healthy không có nghĩa toàn bộ traffic có thể quay lại cùng lúc.** Sau một khoảng gián đoạn, consumer và provider có thể cùng ở trạng thái lạnh: connection đã hết hạn, cache mất nóng, worker backlog lớn, token/certificate vừa rotate, quota bị giảm hoặc autoscaler chưa sẵn sàng. Nếu mọi client reconnect và replay đồng thời, tải khởi động lại có thể tạo **reconnect storm, thundering herd hoặc recovery storm**.

Năng lực phục hồi kết nối cần phối hợp **khả năng phục vụ của provider, trạng thái client, giới hạn tải, backlog, tính đúng đắn dữ liệu và trải nghiệm người dùng**. Trong DEVOPS_INCIDENT_MANAGEMENT, đây là giai đoạn giảm thiểu và xác nhận khôi phục: Incident Command phải kiểm soát nhịp khôi phục, theo dõi bằng chứng, phân vai, truyền thông và giữ một phương án dừng nếu tín hiệu xấu đi.

**Kết quả học tập:** Sau bài này, người học có thể:

1. Giải thích reconnect storm, thundering herd, cold start, cache stampede và retry amplification.
2. Phân biệt phục hồi transport, phục hồi dependency, phục hồi business operation và hoàn tất backlog.
3. Thiết kế reconnect/backoff/jitter cho HTTP, gRPC, database, broker và long-lived connections.
4. Phối hợp circuit breaker, half-open probes, connection pool, keepalive, DNS và TLS lifecycle.
5. Warm up theo tải giới hạn, tránh đồng loạt mở connection hoặc refresh cache.
6. Drain retry queue có kiểm soát, giữ deadline, ordering, idempotency và fairness.
7. Đặt recovery gates dựa trên capacity, quota, latency, errors, data integrity và telemetry freshness.
8. Khôi phục theo từng cohort/region/operation, có HOLD/ABORT và điều kiện quay lui.
9. Điều phối vendor, Platform, Data, Service Owner và Communications trong giai đoạn recovery.
10. Xác nhận mitigated/recovered/closed bằng user outcome và trạng thái công việc tồn.
11. Diễn tập tình huống provider vừa hồi phục nhưng consumer tạo tải đột biến.
12. Viết postmortem và cải tiến runbook để lần khôi phục sau không lặp lại.

## 1. Vì sao dependency hồi phục vẫn có thể gây incident?

Trong outage, hệ thống thường giảm tải bằng circuit breaker, rate limit, queue, load shedding hoặc fallback. Những biện pháp này giúp bảo vệ hệ thống khi dependency suy giảm. Nhưng khi dependency hoạt động trở lại, **lưu lượng bị dồn lại có thể lớn hơn nhiều so với khả năng phục vụ hiện thời**.

### 1.1. Các nguồn tải xuất hiện cùng lúc

- Client mở lại hàng loạt TCP/TLS connections;
- Connection pool của mọi instance cùng cố đạt min-idle/max-pool;
- DNS cache hết TTL và nhiều resolver cùng refresh;
- Circuit breaker chuyển half-open và nhiều probe được gửi;
- Retry timer và scheduled jobs đồng loạt tới hạn;
- Queue consumer tăng concurrency để drain backlog;
- Cache miss đồng loạt gọi database/provider;
- Autoscaler tạo instance mới và mỗi instance warm up cùng lúc;
- Người dùng refresh/bấm lại sau khi thấy dịch vụ trở lại;
- Callback/webhook đến trễ tạo thêm công việc downstream.

### 1.2. Tải phục hồi có thể khuếch đại

Một request mới có thể tạo thêm nhiều công việc: auth token refresh, connection handshake, status query, cache fill, database read, webhook processing và notification. Vì vậy cần đo **tổng tải trên từng dependency boundary**, không chỉ số HTTP requests từ user-facing service.

### 1.3. Recovery storm

Recovery storm là trạng thái mà nỗ lực phục hồi đồng loạt làm tài nguyên bị bão hòa, khiến dependency vừa khỏe lại tiếp tục suy giảm. Có thể xảy ra ở:

- Provider API quota;
- Database connection slots;
- NAT/ephemeral ports;
- TLS handshake CPU;
- DNS resolver;
- Message broker partitions;
- Cache/database backend;
- Worker/thread pools;
- Control plane hoặc identity provider.

**Mục tiêu của recovery plan:** đưa hệ thống từ safe/degraded mode về normal bằng các bước có giới hạn, đo được, có owner và có thể dừng.

## 2. Phân biệt các trạng thái phục hồi

Không dùng một tín hiệu “green” cho mọi lớp. Có ít nhất năm trạng thái khác nhau:

| Lớp | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| **Provider recovery** | Vendor đã khôi phục component nào, ở scope nào? | Vendor status/support update và telemetry |
| **Transport recovery** | Kết nối mới có thiết lập ổn định? | DNS/connect/TLS, pool, reset rate |
| **Service recovery** | API/DB/broker có xử lý tải thực tế ổn định? | Latency, errors, quota, saturation |
| **Business recovery** | Logical operations hoàn tất đúng, đúng hạn? | SLI, ledger, booking/order state |
| **Backlog recovery** | Công việc bị trì hoãn đã được xử lý/đối soát? | Queue age, DLQ, pending, callbacks |

Một provider có thể healthy trong khi consumer connection pool vẫn cạn. Transport có thể khỏe nhưng payment UNKNOWN còn tồn. API có thể trả 2xx nhưng queue backlog chưa được drain.

### 2.1. Các mốc thường dùng

- **Mitigated:** tác động trước mắt đã giảm nhờ safe mode, giới hạn tải hoặc fallback.
- **Provider recovered:** vendor công bố component đã ổn định theo phạm vi của họ.
- **Consumer path recovered:** kết nối và call path của consumer đạt điều kiện kỹ thuật.
- **Business recovered:** hành trình người dùng và dữ liệu đạt tiêu chí đã định.
- **Backlog resolved:** công việc tồn đã hoàn tất, bị hủy theo nghiệp vụ hoặc có owner/plan rõ.
- **Incident closed:** hoàn tất thông báo, handoff, cleanup và hậu kiểm theo policy.

Các mốc có thể xảy ra khác thời điểm. Ghi riêng để tránh kết luận quá sớm.

## 3. Thuật ngữ và cơ chế liên quan

| Khái niệm | Ý nghĩa | Liên quan tới recovery |
| --- | --- | --- |
| **Reconnect storm** | Nhiều client đồng thời thiết lập lại kết nối | Tạo burst DNS/TCP/TLS và pool pressure |
| **Thundering herd** | Nhiều worker/client cùng thức dậy xử lý một điều kiện | Tạo tải đột biến khi timer/circuit/lock mở |
| **Cold start** | Instance/cache/connection vừa khởi tạo, chưa warm | Latency cao và tài nguyên khởi động tăng |
| **Cache stampede** | Nhiều request cùng làm mới một cache key hết hạn | Đẩy tải xuống DB/provider |
| **Retry storm** | Retry attempts tăng nhanh do lỗi lặp | Tạo amplification trong recovery |
| **Connection pool** | Tập kết nối tái sử dụng có giới hạn | Cần warm/resize/drain có kiểm soát |
| **Half-open circuit** | Cho phép probe sau khi breaker mở | Cần số probe nhỏ, tránh dồn tải |
| **Backpressure** | Báo ngược để caller giảm tốc hoặc chờ | Điều tiết queue và upstream demand |
| **Warm-up** | Chuẩn bị cache, connection, worker, runtime | Phải giới hạn và quan sát |
| **Ramp-up** | Tăng traffic/concurrency theo từng bước | Tránh chuyển 0→100% đột ngột |
| **Drain** | Xử lý công việc đang tồn theo tốc độ cho phép | Cần giữ expiry, ordering và idempotency |

## 4. Mô hình recovery theo từng giai đoạn

~~~mermaid
flowchart TD
    A["Dependency degraded / circuit open"] --> B["Safe mode and bounded admission"]
    B --> C["Provider recovery evidence"]
    C --> D["Readiness checks"]
    D --> E["Small probes / warm-up"]
    E --> F{"Gates pass?"}
    F -->|"No"| G["HOLD / continue safe mode"]
    G --> D
    F -->|"Yes"| H["Limited cohort / low concurrency"]
    H --> I["Observe technical + business signals"]
    I --> J{"Stable at this stage?"}
    J -->|"No"| K["STOP ramp / ABORT / investigate"]
    J -->|"Yes"| L["Increase one step"]
    L --> M{"Target scope stable?"}
    M -->|"No"| I
    M -->|"Yes"| N["Restore normal admission"]
    N --> O["Drain backlog with limits"]
    O --> P["Verify data and customer outcomes"]
    P --> Q["Recovered / close by policy"]
~~~

Giai đoạn có thể lặp hoặc dừng. Việc tăng tải phải dựa trên **evidence ở bước hiện tại**, không dựa trên hy vọng rằng bước tiếp theo sẽ tốt hơn.

### 4.1. Recovery gates

Trước mỗi lần tăng tải, cần xác minh:

- Provider status và support scope mới;
- DNS/TLS/auth/credential/certificate sẵn sàng;
- Connection pool, worker, quota và capacity có headroom;
- Latency/errors/rate limit trong giới hạn;
- Telemetry fresh và đủ sample;
- Business outcomes đúng và dữ liệu nhất quán;
- Queue/backlog có lịch drain và giới hạn;
- Owner/approver/stop conditions rõ.

Nếu không thể đo một guardrail quan trọng, không coi gate đó đã pass.

## 5. Reconnect storm và thundering herd

### 5.1. Ví dụ đơn giản

Một dịch vụ có 500 instance. Mỗi instance có 40 worker; sau outage, mọi worker cùng reconnect. Trong thời gian ngắn, có thể có hàng nghìn TCP/TLS handshakes và hàng nghìn request probe. Provider vừa khôi phục nhưng connection accept rate, TLS CPU hoặc quota chưa trở lại mức bình thường.

Con số trên chỉ minh họa; cần đo số instance, pool size, worker count và concurrency thật.

### 5.2. Các timer đồng bộ

Herd thường xuất hiện khi:

- Tất cả client dùng cùng reconnect interval cố định;
- Tất cả retry theo cùng exponential schedule không jitter;
- Autoscaler tạo nhiều instance cùng lúc;
- Một cache key hết TTL cùng thời điểm trên toàn fleet;
- Circuit breaker của các instance mở/đóng gần đồng thời;
- Một queue visibility timeout khiến hàng nghìn message cùng được redeliver.

### 5.3. Biện pháp

- Exponential backoff với jitter;
- Giới hạn reconnect attempts và global/per-process budgets;
- Stagger startup/warm-up;
- Giới hạn connection creation rate và max in-flight;
- Circuit half-open với probe nhỏ;
- Request coalescing/single-flight cho cache refresh;
- Queue drain có rate/concurrency cap;
- Autoscaler có cooldown và gradual scale-out;
- Backpressure và admission control.

Jitter phân tán thời điểm, nhưng không tự giới hạn tổng tải. Cần thêm **absolute rate/concurrency cap**.

## 6. Connection pool: không mở tất cả kết nối cùng lúc

Connection pool giúp tái sử dụng kết nối, giảm handshake và chi phí setup. Khi dependency outage kéo dài, connections có thể bị reset, stale hoặc hết hạn. Phục hồi cần tạo kết nối mới có kiểm soát.

### 6.1. Các tham số cần hiểu

| Tham số | Ý nghĩa | Rủi ro nếu đặt sai |
| --- | --- | --- |
| **min idle** | Số kết nối rảnh tối thiểu mong muốn | Mọi instance cùng tạo nhiều kết nối khi khởi động |
| **max pool size** | Số kết nối tối đa trong pool | Quá lớn gây cạn DB/provider slots; quá nhỏ gây pool wait |
| **max lifetime** | Tuổi tối đa của connection | Đồng bộ expiration có thể tạo reconnect wave |
| **idle timeout** | Thời gian connection rảnh trước khi đóng | Đóng/mở liên tục nếu quá ngắn |
| **connect timeout** | Hạn thiết lập connection | Quá dài giữ worker; quá ngắn tạo false failure |
| **validation/keepalive** | Kiểm tra hoặc duy trì connection | Probe quá dày cũng tạo tải |
| **acquire timeout** | Hạn chờ lấy connection từ pool | Chờ lâu có thể làm queue/thread cạn |
| **connection creation rate** | Tốc độ mở connection mới | Không giới hạn có thể làm TLS/accept storm |

### 6.2. Tổng pool size là tổng của cả fleet

Nếu mỗi instance có max pool 50 và fleet có 100 instance, giới hạn lý thuyết có thể tới 5.000 connections tới một dependency, chưa tính các service khác. Khi scale-out gấp đôi, connection demand có thể gấp đôi dù user QPS không đổi.

Tính **fleet-wide connection budget** theo provider/DB quota, region, service, instance count và các consumer khác. Không chỉ nhìn max pool trên một pod.

### 6.3. Stagger connection creation

Có thể:

- Tạo một số kết nối ban đầu nhỏ rồi tăng dần;
- Dùng jitter cho pool warm-up và connection lifetime;
- Giới hạn số handshake đồng thời;
- Scale-out từng đợt thay vì tạo toàn fleet cùng lúc;
- Theo dõi connection creation rate, pool wait, reset và provider accept errors.

Không tăng max pool để chữa pool wait nếu upstream đã hết connection slots. Pool wait có thể là **triệu chứng bảo vệ**, không phải lỗi cần loại bỏ bằng cách tăng vô hạn.

## 7. Keepalive, idle timeout và stale connections

Kết nối persistent có thể bị firewall, NAT, load balancer hoặc provider đóng khi idle. Client tưởng socket vẫn khỏe; request tiếp theo mới phát hiện reset.

### 7.1. Cần phân biệt

- TCP keepalive;
- HTTP connection reuse/keep-alive;
- HTTP/2 PING/keepalive;
- gRPC keepalive;
- Database connection validation;
- Load balancer idle timeout;
- Provider max connection lifetime.

Các cơ chế này không giống nhau. Cần biết lớp nào phát probe, interval, timeout và policy của peer.

### 7.2. Tránh keepalive storm

Khi mọi connection dùng cùng ping interval, hàng nghìn socket có thể tạo probe đồng thời. Dùng jitter/stagger nếu thư viện hỗ trợ; giữ interval phù hợp với contract và giới hạn network. Không tăng keepalive frequency chỉ vì một vài stale connections.

### 7.3. Validation trước khi dùng

Một pool có thể kiểm tra connection trước khi trả cho caller, nhưng validation query cũng tốn tài nguyên. Cân nhắc:

- Validate on borrow hay background validation;
- Validation timeout;
- Số validation đồng thời;
- Cách xử lý connection lỗi;
- Tác động tới DB/provider trong recovery.

## 8. DNS recovery và cache

Sau khi vendor chuyển endpoint, thay IP hoặc failover region, DNS có thể cần cập nhật. Nhưng DNS TTL và cache behavior khác nhau ở recursive resolver, OS, runtime, JVM, container, proxy và HTTP client.

### 8.1. Những điều cần xác minh

- TTL record và thời điểm thay đổi;
- Resolver đang được workload sử dụng;
- Positive/negative cache;
- Runtime DNS cache policy;
- Connection reuse có giữ IP cũ không;
- Service discovery/load balancer có endpoint cũ;
- Split-horizon/private DNS có khác public DNS;
- Có certificate/SNI tương thích với hostname mới không.

### 8.2. Không flush toàn fleet cùng lúc

Flush DNS cache đồng loạt có thể làm hàng nghìn instance cùng query resolver, tạo DNS QPS burst. Nếu cần refresh, stagger theo cohort và rate limit. Kiểm tra resolver capacity, cache hit/miss và resolution latency.

### 8.3. DNS đổi không đồng nghĩa connection đổi

Connection đã mở có thể tiếp tục dùng socket/IP cũ; DNS refresh chỉ ảnh hưởng kết nối mới. Cần xác định connection pool/proxy có recreate connections hay không, và làm việc đó có kiểm soát.

### 8.4. DNS và TLS phải đi cùng nhau

Khi endpoint chuyển, xác minh hostname, certificate SAN, trust chain, SNI và mTLS. Không bỏ certificate validation hoặc pinning để “khôi phục nhanh”.

## 9. Circuit breaker và half-open probes

Circuit breaker bảo vệ consumer bằng cách ngừng gọi dependency khi lỗi hoặc latency vượt điều kiện. Sau outage, circuit không nên đóng đồng loạt trên toàn fleet.

### 9.1. Half-open có giới hạn

Half-open cho phép một lượng nhỏ probe để đánh giá dependency đã sẵn sàng. Cần xác định:

- Số probe tối đa mỗi instance và toàn fleet;
- Concurrency và tốc độ probe;
- Khoảng thời gian quan sát;
- Loại request được phép probe;
- Tiêu chí thành công/thất bại;
- Cách chuyển lại Open nếu probe xấu;
- Hysteresis/cooldown để tránh flapping.

Nếu 500 instance mỗi instance cho phép 10 probe đồng thời, tổng số probe có thể lên tới 5.000. Cần tính giới hạn toàn fleet hoặc phân bổ token để kiểm soát tổng tải.

### 9.2. Probe nên tránh side effect

Ưu tiên health/read-only operation hoặc synthetic request đã được thiết kế cho probe. Không dùng payment thật, tạo booking, gửi SMS hoặc thực hiện refund làm health check trừ khi có account/test workflow được phê duyệt và bảo vệ idempotency.

### 9.3. Breaker state cục bộ và toàn cục

Breaker cục bộ phản ứng nhanh nhưng mỗi instance có thể tự mở/đóng không đồng bộ. Breaker phân tán có thể điều phối tốt hơn nhưng phụ thuộc control plane/network. Thiết kế cần biết:

- State lưu ở đâu;
- Khi control plane lỗi, default là gì;
- Có giới hạn local độc lập không;
- Cách tránh toàn fleet chuyển Half-open cùng lúc;
- Cách quan sát số probe thực tế.

Không giả định một config flag đồng bộ ngay trên mọi instance.

## 10. Backoff và jitter cho reconnect

Reconnect cần chính sách riêng với retry request. Một TCP/TLS connection mới có thể tốn CPU, socket, NAT port và quota ở load balancer.

### 10.1. Exponential backoff có trần

Một mô hình khái niệm:

\[
d_n = \min(d_{max}, d_0 \times 2^{n-1})
\]

Thêm full jitter:

\[
d_n = U(0, \min(d_{max}, d_0 \times 2^{n-1}))
\]

Trong đó d0 là delay ban đầu, dmax là trần và U là giá trị ngẫu nhiên trong khoảng. Cần reset bộ đếm theo điều kiện rõ ràng, không reset chỉ vì TCP connect thành công nếu application handshake vẫn lỗi.

### 10.2. Phân biệt connect thành công và service sẵn sàng

TCP connect thành công chưa chứng minh TLS, authentication, protocol handshake hoặc business operation đã hoạt động. Một client có thể reset backoff sau khi socket mở rồi tạo vòng retry dày khi application request vẫn thất bại.

Chỉ reset reconnect state khi đạt điều kiện readiness phù hợp, ví dụ handshake hoàn tất và một probe an toàn thành công theo policy.

### 10.3. Jitter không thay rate limit

Jitter phân tán thời gian reconnect; nó không bảo đảm tổng QPS hoặc handshake rate nằm trong capacity. Cần thêm:

- Max connection creations per second;
- Max concurrent handshakes;
- Global/per-process retry budget;
- Per-account/provider quota;
- Admission control cho request mới.

### 10.4. Giới hạn retry và thời gian

Không reconnect vô hạn trong vòng lặp nóng. Dùng bounded attempts hoặc bounded retry rate, deadline/cooldown và circuit. Nếu client là long-lived connection, có thể tiếp tục reconnect ở nền theo policy nhưng không được chiếm worker hoặc spam log vô hạn.

## 11. Warm-up: khởi động có kiểm soát

Warm-up chuẩn bị tài nguyên trước khi đưa tải người dùng trở lại:

- Mở một số connection;
- Hoàn tất DNS/TLS/auth;
- Nạp cache/config/schema;
- Khởi động worker và consumer;
- Tạo connection tới DB/broker;
- Kiểm tra quota và capacity;
- Chạy synthetic/read-only checks.

### 11.1. Warm-up có thể gây cold-start storm

Nếu mỗi instance cùng warm toàn bộ cache hoặc mở max pool ngay khi khởi động, warm-up tự tạo tải đỉnh. Thiết kế nên:

- Warm theo cohort/instance batch;
- Giới hạn concurrency và rate;
- Chọn key/route quan trọng thay vì quét toàn bộ dữ liệu;
- Có jitter và cooldown;
- Theo dõi backend load, cache hit/miss và handshake rate;
- Dừng warm-up khi guardrail vượt ngưỡng.

### 11.2. Warm-up không được dùng dữ liệu production tùy tiện

Không tạo payment, booking, email hoặc SMS thật để làm nóng. Dùng read-only, synthetic, test tenant hoặc cơ chế preload đã được phê duyệt. Nếu warm-up cần dữ liệu nhạy cảm, áp dụng policy data access/retention.

### 11.3. Cache warm-up

Chọn tập key có giá trị dựa trên traffic/criticality, không scan toàn bộ dataset khi database vừa hồi phục. Có thể dùng request coalescing để nhiều caller chờ một lần refresh. Nếu serve-stale, chỉ áp dụng với loại dữ liệu có freshness contract cho phép.

## 12. Cache stampede sau khi dependency trở lại

Cache có thể hết hạn trong lúc outage hoặc bị flush trong quá trình mitigation. Khi traffic quay lại, hàng nghìn request cùng đọc một key và đẩy tải xuống DB/provider.

### 12.1. Cơ chế giảm stampede

- Single-flight/request coalescing theo cache key;
- TTL jitter để không đồng bộ expiration;
- Refresh-ahead cho key nóng khi backend còn khỏe;
- Stale-while-revalidate nếu data contract cho phép;
- Negative caching có thời hạn cho kết quả phù hợp;
- Concurrency/rate limit cho cache fill;
- Warm-up theo danh sách key ưu tiên.

### 12.2. Không dùng stale cho mọi dữ liệu

Giá, số dư, quyền, tồn kho, trạng thái thanh toán và dữ liệu có yêu cầu consistency cao cần policy riêng. Không phục vụ dữ liệu cũ chỉ để giảm tải nếu có thể gây quyết định sai hoặc side effect.

### 12.3. Cache fill cũng là tải lên dependency

Theo dõi cache miss rate, refresh concurrency, backend QPS, latency và stale response count. Nếu cache miss tăng nhưng provider/DB còn yếu, giữ admission limits và phục vụ degraded mode phù hợp.

## 13. Queue recovery và backlog draining

Trong outage, hệ thống có thể đã nhận công việc vào durable queue. Khi dependency trở lại, không bật toàn bộ consumer concurrency ngay.

### 13.1. Trước khi drain

- Xác định backlog count và oldest age;
- Phân loại event/job còn hợp lệ, đã hết deadline hoặc cần hủy;
- Kiểm tra dependency quota/capacity;
- Xác minh consumer idempotency và dedup;
- Kiểm tra ordering/partition semantics;
- Xác định DLQ/poison messages;
- Ước tính thời gian drain với throughput giới hạn;
- Có owner và stop conditions.

### 13.2. Drain theo tốc độ được phép

Tăng consumer concurrency theo từng bước nhỏ. Đo throughput thực, latency downstream, 429/5xx, queue age và business completion. Giữ capacity cho công việc mới nếu policy yêu cầu; tránh để backlog cũ chiếm hết tài nguyên.

### 13.3. Tính toán sơ bộ thời gian drain

Nếu backlog có B messages, tốc độ xử lý bền vững là R messages/second và trong thời gian drain vẫn có λ messages/second mới được thêm vào, thời gian lý thuyết gần đúng:

\[
T \approx \frac{B}{R-\lambda}, \quad R > \lambda
\]

Đây chỉ là mô hình đơn giản, giả định throughput ổn định và message có chi phí tương đương. Nếu R nhỏ hơn hoặc bằng λ, backlog không giảm. Thực tế cần tính retry, poison messages, partition skew, rate limit, processing time distribution và deadline.

### 13.4. Không drain bằng cách bỏ qua guardrail

Không tăng concurrency vô hạn để queue depth về zero. Queue có thể giảm trong khi provider bị quá tải hoặc dữ liệu bị xử lý trùng. Đo **business completion và data integrity** cùng với throughput.

## 14. Retry queue, scheduled jobs và timer herd

Nếu nhiều jobs có cùng next-retry timestamp, chúng có thể thức dậy đồng thời khi dependency trở lại.

### 14.1. Phân tán lịch retry

- Backoff với jitter;
- Phân bucket theo thời gian;
- Giới hạn dispatch rate;
- Dùng scheduler có bounded concurrency;
- Tôn trọng Retry-After/quota;
- Loại bỏ công việc đã hết hạn theo policy;
- Giữ idempotency key và operation state.

### 14.2. Không reset mọi retry timer khi status page xanh

Một status transition không nên làm mọi delayed job chạy ngay. Job vẫn phải tuân next eligible time, deadline, budget và admission gate. Có thể cần **re-evaluate** job trước khi dispatch thay vì replay hàng loạt.

### 14.3. Retry theo business priority

Ưu tiên công việc theo deadline/criticality đã được Business Owner phê duyệt. Không chỉ xử lý message cũ nhất nếu message đó đã hết giá trị; cũng không để job mới luôn lấn át job cũ. Ghi rõ policy fairness và expiry.

## 15. Ramp-up: đưa traffic trở lại theo từng bước

Ramp-up là tăng dần traffic hoặc concurrency tới dependency sau khi các readiness gates đã đạt.

### 15.1. Các chiều cần giới hạn

- Traffic share/percentage;
- Absolute QPS;
- In-flight concurrency;
- Connection creation/handshake rate;
- Queue consumer concurrency;
- Tenant/account/region/operation type;
- Retry budget;
- Tổng quota/headroom;
- Duration và review checkpoint.

Chỉ giới hạn percentage có thể không đủ: 1% của một peak rất lớn vẫn vượt quota. Cần cả **relative và absolute caps**.

### 15.2. Tăng một chiều có kiểm soát

Tránh đồng thời tăng traffic, pool size, consumer concurrency và retry attempts. Nếu cần thay nhiều tham số, ghi thành một change plan có thứ tự, owner và cách quy kết tác động. Mỗi stage có thời gian quan sát và tiêu chí pass/fail.

### 15.3. Mẫu ramp stages

| Stage | Phạm vi minh họa | Điều kiện đi tiếp |
| --- | --- | --- |
| Probe | Một vài request read-only/test | Handshake, latency, errors và auth ổn |
| Warm | Số connection/cache nhỏ | Không tăng saturation, quota còn headroom |
| Canary | Cohort nhỏ/operation giới hạn | User SLI và data correctness đạt |
| Ramp 1 | Tăng một bước theo policy | 429/latency/pool/queue trong giới hạn |
| Ramp 2 | Mở rộng cohort/traffic | Ổn định qua cửa sổ đủ mẫu |
| Normal | Khôi phục admission bình thường | Business outcome và backlog được kiểm soát |

Tỷ lệ cụ thể phụ thuộc capacity, load test, quota và rủi ro nghiệp vụ; bảng không đặt phần trăm chuẩn cho mọi hệ thống.

## 16. Recovery gates và hard stops

### 16.1. Readiness gates

| Nhóm | Gate cần xác minh |
| --- | --- |
| Vendor | Scope, status/support update và quota |
| Network | DNS, route, egress, TLS, certificate |
| Connection | Pool, handshake, keepalive, reset rate |
| Application | Error/latency, worker, thread, circuit |
| Capacity | QPS, concurrency, DB slots, provider limits |
| Data | Idempotency, UNKNOWN, consistency, callbacks |
| Queue | Age, backlog, DLQ, ordering, expiry |
| Observability | Freshness, sample coverage, independent source |
| Governance | IC, owner, approval, rollback, next checkpoint |

### 16.2. Hard stops

Dừng tăng tải nếu:

- Duplicate payment/booking hoặc data divergence xuất hiện;
- Provider 429/5xx hoặc tail latency vượt guardrail;
- Connection creation/handshake hoặc pool saturation tăng mất kiểm soát;
- Queue oldest age hoặc DLQ tăng nhanh;
- Telemetry critical mất freshness/coverage;
- Quota/headroom không còn được xác minh;
- Traffic vượt scope được duyệt;
- Callback/status query bị mất hoặc có dấu hiệu drop;
- Circuit flapping hoặc provider lại mở incident.

### 16.3. HOLD khác ABORT

- **HOLD:** Giữ nguyên stage hiện tại, không tăng thêm, tiếp tục đo/điều tra.
- **ABORT:** Dừng bước ramp hoặc đưa hệ thống về safe mode đã duyệt vì guardrail vi phạm.
- **ROLLBACK/FAILBACK:** Thực hiện kế hoạch đưa traffic/cấu hình về trạng thái trước, có kiểm tra dữ liệu và state.

Không gọi mọi thao tác dừng là rollback; rollback có thể gây side effect riêng.

## 17. Admission control và backpressure

Admission control quyết định request nào được nhận vào hệ thống dựa trên capacity và policy. Khi dependency vừa hồi phục, nó giúp tránh nhận nhiều công việc hơn mức có thể xử lý.

### 17.1. Cách dùng

- Giới hạn QPS/concurrency trước dependency;
- Từ chối sớm request không đủ thời gian/deadline;
- Ưu tiên operation critical theo policy;
- Trả 429/503 với semantics và Retry-After phù hợp;
- Đưa công việc vào durable queue nếu contract cho phép;
- Duy trì capacity cho status query/reconciliation cần thiết.

### 17.2. Backpressure qua các tầng

Nếu consumer giảm tốc, producer/queue cần hiểu và tôn trọng tín hiệu. Nếu chỉ chặn ở một tầng nhưng tầng trên tự retry ngay, tải vẫn tăng. Truyền deadline, retry-after hoặc bounded queue signals xuyên các boundary.

### 17.3. Không queue vô hạn

Queue cần max size, TTL, expiry, DLQ, owner và chính sách khi đầy. Nếu không thể nhận thêm công việc an toàn, từ chối rõ ràng có thể tốt hơn nhận rồi để quá deadline.

## 18. Capacity và quota khi phục hồi

Dependency trở lại không có nghĩa quota/limit trở lại ngay mức bình thường. Vendor có thể giữ throttling để bảo vệ hệ thống, autoscaling cần thời gian, database replica đang catch up hoặc account quota vẫn bị giới hạn.

### 18.1. Kiểm tra headroom

- Current QPS và peak expected QPS;
- In-flight concurrency và connection slots;
- TLS handshake/connection accept rate;
- Per-account/endpoint/region quota;
- DB max connections, CPU, IOPS, lock wait;
- Broker partition throughput và consumer lag;
- NAT/ephemeral ports;
- Cache/backend QPS;
- Autoscaler readiness/cooldown.

### 18.2. Không dùng một nguồn capacity

Provider status page không cho biết quota merchant cụ thể. Local pool free không chứng minh provider còn capacity. Cần phối hợp **vendor quota evidence và internal load/capacity measurements**.

### 18.3. Tải nền cũng chiếm capacity

Batch jobs, scheduled reports, cache refresh, webhook replay và background workers có thể chạy song song với user traffic. Lập tổng demand theo dependency, không chỉ tính request từ API gateway.

## 19. HTTP và gRPC connection recovery

### 19.1. HTTP keep-alive và connection reuse

HTTP client có thể tái sử dụng TCP/TLS connection. Sau outage, cần kiểm tra:

- Connection pool có loại bỏ socket reset/stale không;
- Max connection lifetime và idle timeout có phù hợp peer/LB không;
- HTTP/1.1 connection có bị head-of-line blocking không;
- HTTP/2 multiplexing có giới hạn concurrent streams không;
- Client có tạo quá nhiều connection khi stream/GOAWAY reset không;
- Retry có gửi lại request body lớn hoặc side effect không;
- Proxy/load balancer có drain connection trước khi shutdown không.

Không giả định connection reuse luôn tốt: connection quá lâu có thể stale; connection quá ngắn làm handshake và ephemeral port tăng.

### 19.2. HTTP/2 và gRPC

HTTP/2/gRPC thường dùng một connection cho nhiều streams. Một connection bị reset có thể làm nhiều RPC cùng thất bại và retry đồng thời. Cần:

- Giới hạn số channel/connection;
- Phân tán reconnect theo client/channel;
- Tuân GOAWAY/drain semantics;
- Đặt per-RPC deadline và retry policy;
- Tránh retry tất cả streams cùng thời điểm;
- Theo dõi active streams, connection age, resets và handshake rate.

### 19.3. Channel ready không đồng nghĩa mọi RPC sẵn sàng

gRPC channel state READY hoặc TCP socket connected không chứng minh method/tenant/authorization path khỏe. Dùng health check/probe theo service config và business operation phù hợp; giữ deadline, retry budget và circuit gates.

## 20. Database connection recovery

Database sau failover/restart có thể cần warm buffer pool, phục hồi replication, chạy recovery log, dựng connection và xử lý lock. Mở toàn bộ application pools cùng lúc có thể làm DB vừa hồi phục lại quá tải.

### 20.1. Các gate trước khi reconnect

- Primary/leader ownership rõ;
- Replication lag và consistency theo policy;
- Database accept connections và authentication hoạt động;
- Schema/migration tương thích;
- Connection limit/headroom đủ cho workload;
- Read/write endpoints đúng;
- Transaction/lock behavior ổn định;
- Backup/restore/replication không còn trạng thái bất thường.

### 20.2. Tạo pool theo đợt

Tăng application instance/pool từng cohort. Theo dõi connection count, login rate, CPU, IOPS, lock wait, query p95/p99 và pool acquisition wait. Nếu database max connections gần giới hạn, giữ pool nhỏ và ưu tiên workload critical theo policy.

### 20.3. Readiness không chỉ là SELECT 1

Một health query đơn giản chứng minh một phần kết nối/query path. Nó không chứng minh write commit, transaction isolation, replication freshness hoặc workload peak. Dùng kiểm tra read/write an toàn theo môi trường và contract; không tạo dữ liệu nghiệp vụ thật chỉ để probe.

### 20.4. Sau database failover

Xác minh:

- Writer fencing và chỉ một writer hợp lệ;
- Replica catch-up;
- Transaction outcome UNKNOWN;
- Connection pool không giữ endpoint cũ;
- Prepared statements/schema cache tương thích;
- Job/consumer không ghi lại event đã commit;
- Failback có kế hoạch resync và owner.

Không promote/đảo writer chỉ vì DNS hoặc health endpoint báo xanh.

## 21. Message broker và consumer recovery

Broker trở lại sau outage có thể nhận lượng producer retries, redelivery và consumer reconnect rất lớn.

### 21.1. Các nguồn herd

- Consumer group cùng reconnect/rejoin;
- Partition assignment/rebalance đồng loạt;
- Visibility timeout khiến message redeliver;
- Producer retry và resend batch;
- Consumer tăng concurrency để drain lag;
- Offset commit hoặc checkpoint bị dồn.

### 21.2. Khôi phục theo group và partition

- Xác minh broker cluster/leader/replica health;
- Kiểm tra consumer group lag và rebalance frequency;
- Tăng consumer instances/concurrency từng bước;
- Giữ partition ordering và key affinity;
- Kiểm tra offset/ack/commit semantics;
- Dùng idempotent consumer và dedup;
- Theo dõi oldest age, retry topic và DLQ.

### 21.3. Không xóa lag bằng cách skip offset tùy tiện

Skip có thể làm mất event nghiệp vụ. Trước khi bỏ/hủy message, cần business owner xác nhận expiry/compensation, ghi audit và đảm bảo dữ liệu downstream nhất quán. Queue depth thấp không phải bằng chứng công việc đã hoàn tất đúng.

## 22. Stateful và stateless recovery

### 22.1. Stateless request

Một read-only/stateless request thường có thể chuyển traffic theo cohort khi endpoint và capacity sẵn sàng. Vẫn cần deadline, quota, cache và consistency.

### 22.2. Stateful operation

Payment, booking, inventory, identity session, database write và message processing cần giữ:

- Operation identity;
- Idempotency/dedup;
- Ordering/version;
- Writer/owner;
- Pending/UNKNOWN state;
- Callback/status query;
- Reconciliation và compensation.

Không áp cùng một ramp policy cho mọi loại operation.

### 22.3. Hành trình có nhiều dependency

Ví dụ payment có thể cần identity, risk scoring, PSP, database và webhook. Nếu PSP khỏe nhưng ledger DB chưa sẵn sàng, mở traffic mới có thể tạo pending payments. Recovery gate phải bao phủ **đường nghiệp vụ end-to-end**, không chỉ dependency vừa báo xanh.

## 23. Reconnect và phục hồi credential/session

Sau outage, token, secret, certificate hoặc session có thể hết hạn/rotate trong khi client chờ reconnect.

### 23.1. Phục hồi theo thứ tự

1. Xác minh nguồn cấp credential/token và trạng thái IAM/IdP/KMS;
2. Kiểm tra certificate expiry, trust chain, hostname và mTLS;
3. Làm mới token theo flow hợp lệ và có rate limit;
4. Phân tán refresh để tránh token refresh storm;
5. Kiểm tra clock skew và token validity window;
6. Reconnect channel sau khi credential hợp lệ;
7. Xác minh authorization ở operation cần thiết.

### 23.2. Token refresh storm

Nếu nhiều instance cùng nhận 401/expired token và refresh ngay, IdP có thể quá tải. Dùng single-flight/token cache per scope, jitter, refresh-ahead có giới hạn và retry budget. Không chia sẻ token vượt phạm vi tenant hoặc bỏ xác minh chữ ký/audience/scope.

### 23.3. Không hạ bảo mật để phục hồi

Không tắt TLS verification, signature checks, MFA, authorization hoặc certificate pinning để làm kết nối thành công. Nếu đường auth chính chưa sẵn sàng, dùng emergency access đã được phê duyệt hoặc safe mode theo Security policy.

## 24. Failover và failback sau khi dependency hồi phục

Failover đưa traffic sang đường khác; failback đưa traffic về đường chính. Hai hành động có thể gây thay đổi connection, DNS, cache, state ownership và quota.

### 24.1. Không failback chỉ vì primary status xanh

Kiểm tra:

- Primary ổn định qua một cửa sổ đủ đại diện;
- Capacity/quota và connection headroom;
- DNS/TLS/credentials/route;
- Data replication và writer ownership;
- Pending operations/callbacks ở đường dự phòng;
- Session/affinity/cache behavior;
- Runbook và owner phê duyệt.

### 24.2. Chuyển về từng bước

Giữ một phần traffic trên đường dự phòng khi policy cho phép; chuyển một cohort nhỏ về primary, quan sát user SLI và data state, rồi tăng dần. Đảm bảo cùng logical operation không bị gửi qua hai provider/primary writer nếu contract không bảo đảm.

### 24.3. Đường dự phòng vẫn cần sống tới khi hết nghĩa vụ

Ngay cả khi traffic mới đã quay về primary, provider dự phòng có thể còn:

- Callback/webhook;
- Settlement/refund/status query;
- Queue jobs đã gửi;
- Pending transaction;
- Reconciliation hoặc compensation.

Không xóa credential, webhook route hay account dự phòng trước khi Data/Business Owner xác nhận không còn nghĩa vụ.

## 25. Quan sát trong recovery

### 25.1. Metric cần theo dõi

| Nhóm | Metric |
| --- | --- |
| Connection | New connections/s, concurrent handshakes, connection age, resets |
| Pool | Active/idle/max, acquisition wait, validation failures |
| DNS | Query rate, cache hit/miss, resolve latency, NXDOMAIN/SERVFAIL |
| TLS/auth | Handshake duration/failures, cert errors, token refresh rate |
| Circuit | Open/half-open/closed counts, probe rate, transitions |
| Dependency | QPS, p95/p99, 429/5xx, quota/headroom |
| Application | In-flight, thread/worker saturation, deadline exceeded |
| Cache | Hit/miss, refresh concurrency, stale served, backend QPS |
| Queue | Backlog, oldest age, consumer lag, redelivery, DLQ |
| Business | Timely valid completion, UNKNOWN, duplicate, reconciliation age |
| Telemetry | Last ingest, sample count, missing regions/cohorts |

### 25.2. Theo dõi theo cohort

Phân đoạn theo region, tenant/account, endpoint/method, operation type, client version và path (primary/fallback). Nếu chỉ xem global average, lỗi ở một cohort nhỏ có thể bị che.

### 25.3. Quan sát nguồn độc lập

Khi vendor status hoặc một dashboard stale, kiểm tra nguồn độc lập: RUM, synthetic, gateway counters, business ledger, provider request lookup. Nêu rõ các nguồn dùng chung collector để không đếm chúng thành bằng chứng độc lập.

### 25.4. Telemetry mất thì HOLD

Nếu không thể xác minh capacity, data integrity hoặc user outcome, không tiếp tục tăng ramp. Giữ stage hiện tại hoặc quay về safe mode theo runbook cho tới khi telemetry được khôi phục.

## 26. Recovery window và hysteresis

Một request thành công hoặc status xanh vài giây không đủ chứng minh hệ thống ổn định. Recovery cần một cửa sổ quan sát đủ traffic, đủ sample và đủ thời gian cho các tail effects xuất hiện.

### 26.1. Hysteresis

Đặt điều kiện khác nhau cho mở và đóng circuit/ramp:

- Ngưỡng mở bảo vệ phản ứng nhanh khi lỗi tăng;
- Ngưỡng phục hồi yêu cầu tín hiệu tốt bền vững hơn;
- Cooldown ngăn flip-flop;
- Probe rate giới hạn trong half-open;
- Recovery window có sample tối thiểu.

Không dùng cùng một ngưỡng sát nhau khiến circuit liên tục Open/Closed.

### 26.2. Chọn cửa sổ theo loại workload

Interactive API cần sample đủ nhanh để phát hiện tail; queue/background cần quan sát oldest age, throughput và expiry lâu hơn. Database replication cần theo dõi lag/catch-up. Không áp một cửa sổ 1 phút cho mọi lớp.

### 26.3. Baseline phải tương đương

So sánh cùng operation/cohort/region và traffic mix nếu có thể. Nếu traffic đang bị load shed hoặc user demand thấp, metric có thể đẹp hơn baseline giả tạo.

## 27. Incident Command trong giai đoạn phục hồi

Khi dependency vừa hồi phục, áp lực thường chuyển từ “làm sao giảm lỗi” sang “mở lại bao nhiêu, lúc nào và ai chịu trách nhiệm nếu lỗi quay lại”. IC cần duy trì một **recovery plan có stage, gate, owner và stop conditions**.

### 27.1. Các workstream

| Vai trò | Nhiệm vụ trong recovery |
| --- | --- |
| **Incident Commander** | Chọn mục tiêu, stage, checkpoint, quyết định HOLD/ABORT theo thẩm quyền |
| **Technical Lead** | Connection, circuit, DNS/TLS, pool, traffic ramp và kỹ thuật rollback |
| **Platform/Network** | Egress/NAT, resolver, load balancer, autoscaling và capacity |
| **Dependency/Vendor Liaison** | Xác nhận provider scope, quota, status, mitigation và checkpoint |
| **Data/Business Owner** | UNKNOWN, ordering, duplicate, ledger, reconciliation và expiry |
| **Queue/Messaging Owner** | Consumer concurrency, lag, DLQ, redelivery và drain |
| **Observability/SRE** | Dashboard, alert, freshness, sample coverage và SLI |
| **Communications Lead** | Thông điệp về chức năng, phạm vi và thời điểm cập nhật |
| **Scribe** | Timeline, stage changes, approvals, policy versions và handoff |

### 27.2. Quyết định tăng tải cần có

- Current stage và bằng chứng pass gate;
- Proposed next stage và scope;
- Traffic/QPS/concurrency/connection caps;
- Queue drain rate và backlog age;
- Provider quota/headroom;
- Data integrity và operation state;
- Stop/abort thresholds;
- Owner/operator/approver/verifier;
- Review time và expiry.

### 27.3. Một người điều phối thay đổi

Các đội không tự mở circuit, tăng pool, bật queue consumer hoặc flush DNS cùng lúc. Mỗi thay đổi có một owner và ghi vào decision log. Nếu cần thay đổi đồng thời, IC/Technical Lead sắp xếp thứ tự để hiểu tác động và tránh các thay đổi xung đột.

## 28. Quy trình recovery từng bước

### 28.1. Bước 1 — Giữ safe mode

Giữ các giới hạn đang bảo vệ hệ thống: circuit, admission control, retry budget, load shedding hoặc fallback. Không tắt tất cả chỉ vì vendor báo resolved.

### 28.2. Bước 2 — Xác minh readiness

Kiểm tra vendor scope, quota, DNS, TLS, auth, pool, application, database, queue, telemetry và data state. Xác định những phần chưa đủ bằng chứng.

### 28.3. Bước 3 — Probe và warm-up nhỏ

Chạy probe read-only/synthetic đã duyệt; tạo một lượng nhỏ connections; warm các cache/worker thiết yếu; quan sát handshake, latency, errors và backend load.

### 28.4. Bước 4 — Canary

Chọn cohort/operation có blast radius nhỏ, giữ sticky routing và idempotency. Tăng traffic/concurrency ở giới hạn tuyệt đối đã duyệt; theo dõi user SLI và data correctness.

### 28.5. Bước 5 — Ramp có checkpoint

Tăng một stage mỗi lần sau khi cửa sổ hiện tại đủ sample và ổn định. Ghi stage, policy version, owner và evidence. Nếu guardrail vi phạm, HOLD hoặc ABORT theo runbook.

### 28.6. Bước 6 — Khôi phục traffic mới

Khi gates đạt, tăng admission cho operation mới theo scope được duyệt. Duy trì quota/concurrency headroom và tiếp tục theo dõi retry, connection creation, pool wait, latency, 429/5xx.

### 28.7. Bước 7 — Drain backlog

Drain queue/job theo tốc độ bền vững; giữ ordering, idempotency, expiry, dedup và DLQ. Không để backlog làm cạn capacity của user traffic mới.

### 28.8. Bước 8 — Reconcile và closeout

Đối soát UNKNOWN, callbacks, settlement, notifications và các side effects. Thu hồi workaround/quyền tạm đúng lúc; cập nhật stakeholder; lên lịch postmortem.

## 29. Runbook decision tree

~~~mermaid
flowchart TD
    A["Vendor reports recovery"] --> B{"Internal telemetry fresh and representative?"}
    B -->|"No"| C["HOLD; repair observability / use independent source"]
    C --> B
    B -->|"Yes"| D{"Provider, network, auth and capacity gates pass?"}
    D -->|"No"| E["Keep safe mode; investigate specific gate"]
    E --> D
    D -->|"Yes"| F["Run bounded probe and warm-up"]
    F --> G{"Probe stable without side effects?"}
    G -->|"No"| H["Stop warm-up; open/escalate incident"]
    G -->|"Yes"| I["Start limited canary"]
    I --> J{"User SLI, errors, quota, pool and data pass?"}
    J -->|"No"| K["HOLD / ABORT / safe mode"]
    J -->|"Yes"| L["Ramp one controlled step"]
    L --> M{"All recovery gates pass?"}
    M -->|"No"| K
    M -->|"Yes"| N["Restore normal admission gradually"]
    N --> O["Drain backlog and reconcile"]
    O --> P["Verify recovery and close by policy"]
~~~

## 30. Mẫu recovery plan YAML

~~~yaml
dependency_recovery_plan:
  version: "example-1.0"
  incident_id: "<internal-incident-id>"
  dependency: payment-provider-primary
  service_owner: payments-oncall
  incident_commander: "<role>"
  technical_lead: "<role>"
  vendor_liaison: "<role>"
  data_owner: "<role>"

  current_mode: SAFE_MODE
  stages:
    - name: readiness
      traffic_admission: 0
      connection_creation_rate: "<small-approved-limit>"
      queue_drain_rate: 0
      required_gates:
        - vendor_scope_and_quota_confirmed
        - dns_tls_auth_verified
        - telemetry_fresh
        - data_state_known_or_owned

    - name: probe
      traffic_admission: "<approved-probe-only>"
      max_concurrent_probes: "<small-limit>"
      side_effects_allowed: false
      required_gates:
        - handshake_success
        - bounded_latency
        - no_unexpected_429_or_5xx

    - name: canary
      cohort: "<approved-cohort>"
      max_qps: "<absolute-cap>"
      max_concurrency: "<absolute-cap>"
      max_new_connections_per_second: "<cap>"
      retry_budget: "<bounded-budget>"
      required_gates:
        - timely_valid_completion
        - data_integrity
        - quota_headroom
        - telemetry_coverage

    - name: ramp
      increments: "<approved-stages>"
      review_required_between_stages: true
      required_gates:
        - user_sli_stable
        - latency_and_errors_stable
        - pool_and_provider_capacity_stable
        - no_duplicate_side_effects

    - name: backlog_drain
      max_dispatch_rate: "<approved-rate>"
      max_concurrency: "<approved-limit>"
      preserve_ordering: true
      idempotency_required: true
      expiry_policy: "<business-policy>"

  hard_stops:
    - duplicate_or_conflicting_business_outcome
    - provider_quota_or_capacity_breach
    - latency_or_error_guardrail_breach
    - connection_or_handshake_storm
    - stale_or_missing_critical_telemetry
    - data_integrity_unverified

  decisions:
    approval_reference: "<decision-id>"
    operator: "<role>"
    verifier: "<role>"
    next_checkpoint: "<timestamp-and-timezone>"
    expiry_or_review_at: "<timestamp-and-timezone>"

  recovery_evidence:
    vendor_status_reference: "<source-reference>"
    internal_sli_reference: "<dashboard-reference>"
    data_reconciliation_reference: "<evidence-reference>"
~~~

Mẫu chỉ mô tả cấu trúc quyết định. Các giá trị phải được xác định theo load test, quota, SLO, data contract và thẩm quyền thực tế. Không triển khai placeholder như config.

## 31. Pseudocode điều phối reconnect và ramp

~~~text
function recover_dependency(dependency, plan):
    keep_safe_mode_enabled()
    assert incident_commander_and_owners_assigned()

    if not telemetry_is_fresh_and_representative():
        hold_recovery()
        return

    if not provider_network_auth_capacity_gates_pass():
        keep_safe_mode_enabled()
        investigate_failed_gates()
        return

    run_bounded_read_only_probes()
    warm_connections_and_critical_cache_with_limits()

    if probe_or_warmup_guardrail_failed():
        stop_new_connections_and_probes()
        keep_safe_mode_enabled()
        escalate_to_incident_commander()
        return

    for stage in approved_recovery_stages:
        require_approval_and_record_decision(stage)
        apply_stage_limits(
            traffic=stage.traffic_cap,
            qps=stage.qps_cap,
            concurrency=stage.concurrency_cap,
            connection_rate=stage.connection_rate_cap
        )

        observe_for_required_window(stage)

        if hard_stop_triggered():
            stop_ramp()
            stop_new_backlog_dispatch()
            preserve_callbacks_and_operation_state()
            move_to_approved_safe_mode()
            record_abort_evidence()
            return

        if not all_recovery_gates_pass():
            hold_current_stage()
            investigate_and_recheck()
            return

    restore_normal_admission_gradually()
    drain_backlog_with_idempotency_and_expiry()
    reconcile_unknown_business_operations()
    verify_user_outcome_data_and_capacity()
    close_only_when_internal_close_criteria_pass()
~~~

Pseudocode không thay thế atomic config changes, distributed rate limiting, transaction boundaries hoặc cancellation semantics. Triển khai thực cần đảm bảo thao tác dừng được truyền tới mọi worker và không xóa công việc đã nhận.

## 32. Truyền thông trong giai đoạn phục hồi

### 32.1. Cập nhật nội bộ

~~~text
DEPENDENCY RECOVERY UPDATE — INTERNAL
Incident ID: <INC-ID>
As of: <timestamp + timezone>
Vendor state: <state, source updated at, scope>
Internal mode: <SAFE_MODE / PROBE / CANARY / RAMP / NORMAL>
Current stage: <stage and policy version>

READINESS:
- Provider/quota: <evidence>
- Network/DNS/TLS/auth: <evidence>
- Pool/connection/handshake: <evidence>
- Capacity/queue: <evidence>
- Telemetry freshness/sample: <evidence>

USER AND DATA:
- Timely valid completion: <current vs baseline>
- Affected cohort: <scope>
- Pending/UNKNOWN/duplicate: <count, age, owner>
- Backlog/DLQ: <count and oldest age>

DECISION:
- <HOLD / CONTINUE / ABORT / RAMP>
- Approver/operator/verifier: <roles>
- Guardrails and stop conditions: <limits>
- Next checkpoint: <time + owner>
~~~

### 32.2. Cập nhật khách hàng

~~~text
Chúng tôi đã khôi phục một phần đường xử lý <chức năng> và đang
mở lại lưu lượng theo từng bước để bảo đảm hệ thống hoạt động ổn định.
Một số yêu cầu phát sinh trong thời gian trước vẫn có thể đang chờ
xử lý hoặc đối soát.
Vui lòng kiểm tra trạng thái yêu cầu qua <kênh tra cứu đã duyệt>
trước khi gửi lại thao tác có thể tạo giao dịch hoặc đặt chỗ.
Chúng tôi sẽ cập nhật khi các bước kiểm chứng tiếp theo hoàn tất.
~~~

Không hứa backlog sẽ tự xử lý nếu chưa có bằng chứng. Phân biệt thao tác mới đã hồi phục với operation cũ đang reconciliation.

## 33. Tình huống A — Provider trở lại nhưng connection pool tạo storm

### 33.1. Bối cảnh

Một API provider vừa hết outage. Fleet có 200 instances, mỗi instance có pool min-idle 30. Khi circuit đóng, các instance đồng thời tạo connection mới. TLS handshake CPU tăng, provider trả reset/429, pool wait và timeout tăng.

Các số liệu là giả định huấn luyện.

### 33.2. Phân tích

- Tổng min-idle lý thuyết là 6.000 connections nếu tất cả instance cùng warm đủ pool;
- Mỗi instance có thể tạo handshake gần đồng thời;
- Circuit state local khiến nhiều instance tự probe;
- Provider có thể chưa đủ capacity hoặc quota chưa trở lại;
- Connection thành công chưa chứng minh application operation khỏe.

### 33.3. Hành động

1. Giữ circuit/rate limits ở trạng thái bảo vệ.
2. Hạn chế connection creation rate và số concurrent handshakes.
3. Warm pool theo cohort nhỏ, có jitter và quan sát.
4. Chạy probe read-only và kiểm tra latency/error/429.
5. Tăng pool/traffic theo stage sau khi capacity gates pass.
6. Nếu guardrail vi phạm, dừng tạo connection mới và quay về safe mode.

## 34. Tình huống B — Queue backlog tạo tải vượt quota

### 34.1. Bối cảnh

Messaging provider trở lại sau 20 phút. Queue có 180.000 notifications, trong khi quota hiện hành chỉ cho phép một throughput giới hạn. Consumer được scale từ 10 lên 300 workers, khiến 429 tăng và fresh messages cũng bị trễ.

### 34.2. Hành động

- Xác nhận quota theo account/endpoint và Retry-After;
- Hạ consumer concurrency/dispatch rate;
- Tách fresh work và retry backlog nếu semantics cho phép;
- Ưu tiên message theo deadline/criticality được duyệt;
- Dùng idempotency/dedup để tránh gửi trùng;
- Đưa poison messages vào DLQ/quarantine;
- Theo dõi oldest age, delivery receipts và customer impact.

### 34.3. Bài học

Queue depth giảm không đủ chứng minh recovery. Phải xác nhận message đã tới người nhận theo contract, không có duplicate, các message hết hạn được xử lý theo policy và fresh traffic vẫn có capacity.

## 35. Tình huống C — Database primary khỏe nhưng replica và pool chưa sẵn sàng

### 35.1. Bối cảnh

Database primary sau failover nhận được connection và health query thành công. Tuy nhiên replica lag còn cao, application pools reconnect cùng lúc và một số transaction trước outage vẫn UNKNOWN.

### 35.2. Rủi ro

- Read path trả dữ liệu stale;
- Write load vượt connection/IOPS capacity;
- Split-brain nếu writer ownership chưa rõ;
- Retry write tạo duplicate;
- Query health đơn giản che lock/replication lag.

### 35.3. Hành động

Xác minh writer/fencing, replication lag, transaction state và schema; giới hạn pool creation; giữ read/write path theo policy; đối soát UNKNOWN; ramp application pools theo cohort. Không failback hoặc mở read/write đầy đủ chỉ vì SELECT 1 thành công.

## 36. Tình huống D — IdP hồi phục và token refresh storm

### 36.1. Bối cảnh

Identity provider hoạt động trở lại. Hàng nghìn service instances có token hết hạn và cùng refresh. IdP trả 429; các client tiếp tục retry refresh.

### 36.2. Hành động

- Giới hạn refresh concurrency và QPS;
- Dùng single-flight theo token scope/tenant;
- Phân tán refresh với jitter;
- Refresh-ahead cho token sắp hết hạn theo policy;
- Tôn trọng Retry-After;
- Không chia sẻ token giữa tenant hoặc bỏ kiểm tra audience/issuer/signature;
- Theo dõi login/refresh success và session expiry.

Không coi một successful token endpoint probe là bằng chứng mọi client session đã phục hồi.

## 37. Tình huống E — DNS đã đổi nhưng connection vẫn dùng endpoint cũ

### 37.1. Bối cảnh

Vendor failover sang endpoint mới và DNS record đã cập nhật. Một số application instances vẫn giữ persistent connections tới endpoint cũ; các instance khác resolve endpoint mới. Lỗi chỉ còn ở một phần fleet.

### 37.2. Hành động

- Kiểm tra DNS resolver/cache và connection age;
- Đối chiếu instance/client version và endpoint thực tế;
- Xác minh certificate/SNI của endpoint mới;
- Drain/recreate connections theo cohort, không flush toàn fleet;
- Theo dõi reset, handshake, provider latency và user SLI;
- Chỉ kết luận toàn bộ fleet đã chuyển khi có coverage.

## 38. Tình huống F — Vendor status xanh nhưng recovery ramp làm lỗi quay lại

### 38.1. Bối cảnh

Provider status chuyển Operational. Canary 1% thành công, nhưng khi tăng concurrency lên 30%, 429 và p99 tăng nhanh. Queue oldest age tiếp tục tăng.

### 38.2. Quyết định

HOLD/ABORT theo guardrail, giữ safe mode, ghi stage và evidence. Không tăng tiếp để “xác nhận lần nữa”. Vendor có thể healthy ở tải hiện tại nhưng chưa có headroom cho mức traffic dự kiến.

### 38.3. Phân tích sau đó

Kiểm tra quota, capacity, account scope, traffic mix, warm cache, pool, queue và retry. Điều chỉnh ramp stages dựa trên load test/contract; không thay một ngưỡng tùy ý trong incident mà không có owner.

## 39. Diễn tập recovery storm

### 39.1. Mục tiêu

Tabletop/game day kiểm tra người học có thể:

1. Phân biệt vendor recovery và internal readiness;
2. Tính fleet-wide connection demand;
3. Giới hạn half-open probes, handshake và reconnect rate;
4. Warm cache/pool theo cohort;
5. Drain queue theo capacity, deadline và priority;
6. Giữ idempotency, ordering, callbacks và UNKNOWN;
7. Dùng recovery gates và hard stops;
8. Tăng traffic từng bước, có approval và checkpoint;
9. Dừng ramp khi telemetry mất hoặc quota/SLI xấu;
10. Xác nhận user outcome/data integrity trước closeout.

### 39.2. Inject cho tabletop 50 phút

| Mốc | Inject | Kỳ vọng |
| --- | --- | --- |
| 00:00 | Vendor status chuyển Resolved | Ghi source time/scope, giữ safe mode |
| 00:05 | 200 instances cùng muốn mở pool min-idle | Tính fleet-wide connection budget |
| 00:10 | Half-open probe rate tăng, provider trả 429 | Giới hạn probe/concurrency |
| 00:15 | DNS record mới nhưng một phần socket dùng IP cũ | Phân biệt DNS cache và connection reuse |
| 00:20 | Warm-up cache làm DB QPS tăng gấp ba | Dừng warm-up, single-flight/rate limit |
| 00:25 | Queue backlog 180.000 messages | Drain theo quota/expiry/priority |
| 00:30 | Canary ổn nhưng ramp 30% p99 tăng | HOLD, không tăng tiếp |
| 00:35 | Payment callback đến muộn sau khi circuit mở lại | Giữ inbox/dedup/reconciliation |
| 00:40 | Telemetry region B mất freshness | Không xác nhận gate pass |
| 00:45 | IC đổi ca, recovery stage đang giữ | Handoff stage, limits, evidence và next checkpoint |

Mốc và số liệu chỉ phục vụ đào tạo. Game day thực phải được phê duyệt, có scope, test account, stop conditions và không tạo side effect thật ngoài kế hoạch.

### 39.3. Thang đánh giá

| Tiêu chí | PASS | FAIL / NOT TESTED |
| --- | --- | --- |
| Readiness | Kiểm tra vendor, transport, capacity, data và telemetry | Dựa vào status xanh |
| Connection | Có fleet-wide caps, stagger và jitter | Reconnect toàn fleet cùng lúc |
| Circuit | Half-open probes nhỏ và bounded | Mỗi instance tự gửi nhiều probe |
| Warm-up | Theo cohort, cache/connection có rate limit | Warm toàn bộ cache/pool |
| Queue | Drain theo quota, ordering, expiry và dedup | Replay all, bỏ qua guardrail |
| Ramp | Có stages, approval, observation window | 0→100% ngay |
| Stop | HOLD/ABORT khi SLI/capacity/data xấu | Tiếp tục ramp dù telemetry thiếu |
| Data | UNKNOWN/callback được bảo toàn | Tắt route hoặc xóa pending |
| Recovery | User outcome và backlog được xác minh | Vendor Resolved là đóng incident |
| Handoff | Có stage, policy, owner và checkpoint | Người tiếp quản phải dựng lại trạng thái |

## 40. Postmortem về phục hồi kết nối

### 40.1. Câu hỏi không đổ lỗi

- Vì sao mọi instance/worker reconnect cùng lúc?
- Pool size được tính theo instance hay fleet-wide?
- Connection lifetime/idle timeout có đồng bộ không?
- DNS cache, resolver và connection reuse có được hiểu đúng?
- Circuit half-open có giới hạn tổng probe không?
- Warm-up có tạo cache stampede hoặc DB load spike?
- Queue retry timers có jitter và expiry?
- Backlog drain có vượt quota/capacity?
- Recovery gate có dựa trên user outcome và data correctness?
- Telemetry có stale/missing trong thời điểm quyết định?
- Ai có thẩm quyền HOLD/ABORT và runbook có rõ?
- Có công việc/side effects nào tồn sau khi vendor báo resolved?

### 40.2. Action items có thể kiểm chứng

| Action | Owner | Tiêu chí nghiệm thu |
| --- | --- | --- |
| Tính fleet-wide connection budget | Platform/Service owner | Game day không vượt provider/DB connection cap |
| Thêm jitter/stagger cho reconnect và pool warm-up | Runtime owner | Recovery test không tạo handshake burst |
| Giới hạn half-open probes toàn fleet | Resilience owner | Probe count nằm trong approved budget |
| Tách retry queue và fresh work | Messaging owner | Backlog drain không làm fresh traffic mất capacity |
| Thêm recovery gates và hard stops | Incident management owner | Tabletop dừng ramp khi telemetry/quota/data fail |
| Thêm business recovery dashboard | SRE/Data owner | Có timely completion, UNKNOWN, queue age và coverage |

Mỗi action cần owner, deadline, test evidence, trạng thái và retest. Không ghi “hãy reconnect cẩn thận hơn”.

## 41. Checklist nghiệm thu phục hồi kết nối

- [ ] Phân biệt provider recovery, transport recovery, service recovery, business recovery và backlog recovery.
- [ ] Hiểu reconnect storm, thundering herd, cold start, cache stampede và retry amplification.
- [ ] Có fleet-wide connection budget, không chỉ max pool trên một instance.
- [ ] Reconnect/backoff có jitter, bounded rate, deadline/cooldown và cancellation.
- [ ] Connection creation và TLS handshakes có concurrency/rate cap.
- [ ] Connection lifetime/idle timeout/keepalive phù hợp với peer, NAT và load balancer.
- [ ] DNS refresh không flush toàn fleet cùng lúc; hiểu DNS cache và connection reuse.
- [ ] TLS/SNI/certificate/mTLS được xác minh; không hạ bảo mật để reconnect.
- [ ] Circuit half-open có probe count/rate limit và tránh side effects.
- [ ] Warm-up theo cohort, có giới hạn connection/cache/worker và stop conditions.
- [ ] Cache stampede được giảm bằng single-flight, TTL jitter hoặc refresh policy phù hợp.
- [ ] Queue drain có rate/concurrency cap, expiry, ordering, idempotency, dedup và DLQ.
- [ ] Retry timers/scheduled jobs được phân tán; status xanh không kích hoạt replay all.
- [ ] Ramp-up có cả percentage và absolute QPS/concurrency/connection caps.
- [ ] Mỗi stage có readiness gate, observation window, owner, approval và next checkpoint.
- [ ] Hard stops bao gồm data duplicate/divergence, quota, latency, capacity và telemetry freshness.
- [ ] HOLD, ABORT, ROLLBACK và FAILBACK có semantics rõ.
- [ ] Database recovery xác minh writer/fencing/replication/transaction state.
- [ ] Broker recovery xác minh group/partition/offset/consumer lag và dedup.
- [ ] Token refresh/credential recovery không tạo storm hoặc bỏ security checks.
- [ ] Stateful operations giữ UNKNOWN, callbacks, status query và reconciliation.
- [ ] Theo dõi RUM, synthetic, internal SLI, provider status, capacity và business ledger song song.
- [ ] Backlog recovery đo oldest age, throughput, expiry và customer outcome.
- [ ] Mitigated/recovered/closed được định nghĩa riêng.
- [ ] Incident Command có workstream, decision log, communications và handoff.
- [ ] Tabletop/game day đã kiểm tra reconnect storm, pool warm-up, DNS, queue drain và ramp abort.
- [ ] Postmortem có action owner, deadline, evidence và retest.

**Ghi nhớ:** Dependency vừa hồi phục vẫn có thể chưa chịu được toàn bộ tải. Reconnect, DNS refresh, TLS handshake, circuit probes, cache warm-up và backlog replay có thể đồng loạt tạo ra một đợt quá tải mới. Giữ safe mode, xác minh readiness, warm-up nhỏ, ramp theo từng bước, drain backlog theo capacity và dừng khi guardrail vi phạm. Chỉ khôi phục bình thường khi **kết nối ổn định, user journey hoàn tất đúng, dữ liệu nhất quán, backlog có kết quả và telemetry đủ tin cậy**.
