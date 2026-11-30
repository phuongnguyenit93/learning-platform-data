# Timeout budget, retry budget và chống retry storm

Một ứng dụng Spring Boot trên Alibaba Cloud thường không xử lý yêu cầu hoàn toàn độc lập. Một request tạo đơn hàng có thể đi qua Application Load Balancer (ALB), API Gateway hoặc ingress, `order-service` trên Container Service for Kubernetes (ACK), `inventory-service`, ApsaraDB RDS, Redis, dịch vụ thanh toán và ApsaraMQ for RocketMQ. Chỉ cần một phụ thuộc chậm, các request có thể dồn ứ, chiếm hết thread/connection và kích hoạt nhiều cơ chế retry ở các lớp khác nhau. Hậu quả là **retry storm**: lưu lượng phục vụ lỗi tăng nhanh hơn lưu lượng người dùng, khiến hệ thống đang suy giảm tiếp tục sụp đổ.

Bài học thuộc chương **Thiết kế độ tin cậy** của module `CLOUD_PROVIDERS_ALIBABA`. Trong bối cảnh thiết kế và vận hành ứng dụng trên Alibaba Cloud với RAM, VPC, ECS/ACK, RDS, OSS, container, serverless, thông điệp sự kiện, observability và kiểm soát chi phí, chúng ta xây dựng ba cơ chế phối hợp:

- **Timeout budget:** thời gian tối đa còn lại để hoàn thành *một hành trình người dùng*; không phải tổng các timeout cấu hình độc lập ở từng service.
- **Retry budget:** số request bổ sung được phép tạo ra khi lỗi transient, tính theo tỷ lệ hoặc token đối với lưu lượng gốc, thay vì mỗi tầng có số lần thử riêng vô hạn.
- **Overload protection:** rate limiting, backpressure, circuit breaker, bulkhead, queue và phân tải để các retry còn hợp lệ không chiếm hết tài nguyên.

Các con số trong bài chỉ là **giả định của hệ thống mẫu**. Chúng không phải thời gian timeout hay QPS mặc định do Alibaba Cloud cam kết. Khi triển khai, cần đo latency thực, đọc giới hạn từng API/dịch vụ và hiệu chỉnh theo SLO của hệ thống.

## Mục tiêu học tập

Sau khi hoàn thành, người học có thể:

1. Phân biệt **deadline end-to-end**, timeout mỗi attempt, connect timeout, idle/read timeout, queue timeout và server-side execution limit.
2. Phân bổ một timeout budget xuyên qua ALB, Spring Boot, service downstream và RDS mà không tạo các timeout mâu thuẫn.
3. Định nghĩa retry policy theo loại lỗi, tính idempotent của thao tác, deadline còn lại và giới hạn tổng số lần thử.
4. Mô tả cơ chế **retry amplification** ở nhiều lớp và xây dựng retry budget để ngăn retry storm.
5. Phối hợp exponential backoff với jitter, circuit breaker, bulkhead, rate limiter và load shedding.
6. Thiết kế metric, trace, alert và bài thử lỗi trên Alibaba Cloud để chứng minh cơ chế bảo vệ thực sự hiệu quả.

## 1. Kiến trúc mẫu và chuỗi thất bại

~~~mermaid
flowchart LR
    U[Client / Mobile] --> A[ALB / Ingress]
    A --> G[gateway trên ACK]
    G --> O[order-service]
    O --> I[inventory-service]
    I --> R[(ApsaraDB RDS)]
    O --> P[payment adapter]
    P --> X[Payment provider]
    O -. sự kiện async .-> M[[RocketMQ]]
    M --> W[fulfillment worker trên ECS / ACK]
    Q[ARMS / SLS / CloudMonitor] -. metrics logs traces .-> O
    Q -. giám sát .-> A
~~~

Giả sử `inventory-service` bắt đầu trả lời chậm do kết nối RDS cạn. Diễn biến nguy hiểm:

1. `order-service` gọi inventory và chờ quá lâu, giữ thread hoặc connection trong pool.
2. HTTP client của order retry vì read timeout; payment adapter cũng retry do không nhận phản hồi kịp.
3. Ingress, gateway và client cuối cùng tự retry request tạo đơn vì thấy 502/504.
4. Nhiều bản sao request đi qua cùng RDS đang quá tải; request queue tăng nhanh, pool chạm giới hạn.
5. Circuit breaker chưa được bật hoặc đặt ngưỡng quá muộn; CPU/connection tăng, latency xấu thêm.
6. Autoscaling chậm hoặc scale thêm các pod gây thêm connection storm; lỗi lan sang toàn bộ luồng thanh toán.

**Bài toán thực tế:** hệ thống cần phân biệt yêu cầu hợp lệ nên chờ/thử lại với yêu cầu đã hết thời gian có ý nghĩa. Một thao tác đã bị client hủy không nên tiếp tục tiêu thụ nhiều phút CPU, thread và kết nối để rồi trả về kết quả không còn ai nhận.

### 1.1. Timeout không đồng nghĩa retry

| Khái niệm | Câu hỏi trả lời | Ví dụ |
|---|---|---|
| **Connect timeout** | Có thể thiết lập kết nối TCP/TLS trong bao lâu? | HTTP client không kết nối được đến inventory endpoint trong 100 ms. |
| **Read/response timeout** | Đợi đọc dữ liệu hoặc nhận response tối đa bao lâu? | Một attempt chờ tối đa 250 ms cho response. |
| **Per-attempt timeout** | Một lần thử riêng lẻ được phép dùng bao lâu? | Mỗi lần truy vấn tồn kho tối đa 250 ms. |
| **Queue/acquire timeout** | Đợi lấy thread, connection pool slot hoặc permit bao lâu? | Từ chối khi không lấy được connection trong 50 ms. |
| **End-to-end deadline** | Từ khi nhận request đến khi hoàn tất phản hồi, tổng thời gian còn lại là bao nhiêu? | Checkout phải hoàn thành trước mốc 1.200 ms. |
| **Retry backoff** | Đợi bao lâu trước lần gọi lại hợp lệ? | Sau 503, đợi một khoảng jitter trong 0–200 ms. |
| **Retry budget** | Cho phép tối đa bao nhiêu *nỗ lực bổ sung* so với lưu lượng gốc? | 1.000 requests gốc/phút được cấp tối đa 50 attempts bổ sung/phút. |
| **Server-side execution timeout** | Server hoặc DB chặn xử lý quá dài bằng cơ chế nào? | SQL statement timeout hoặc request cancellation do service kiểm soát. |

Một `SocketTimeoutException` chỉ cho biết *bên chờ* đã quá hạn. Nó không chứng minh server chưa thực hiện giao dịch. Vì vậy, **không retry thao tác tạo đơn, ghi thanh toán, tạo ECS hoặc gửi tin nhắn** chỉ dựa vào việc client timeout; cần idempotency key, deduplication hoặc khả năng đối soát kết quả.

### 1.2. Vì sao tăng mọi timeout thường làm sự cố tệ hơn?

Giả sử một pod có 100 worker threads, mỗi request đang chờ RDS 30 giây thay vì 300 ms. Khi phụ thuộc chậm, 100 request có thể giữ toàn bộ worker trong 30 giây, tạo hàng chờ dài và khiến các request khác không nhận được service. **Tăng timeout kéo dài thời gian giữ tài nguyên**, không giải quyết nguyên nhân connection saturation.

Trong một ứng dụng non-blocking, các request chờ có thể không giữ thread, nhưng vẫn chiếm bộ nhớ, socket, pool slot, concurrency permit và context; timeout không cần thiết vẫn có thể gây quá tải.

## 2. Thiết kế timeout budget theo end-to-end deadline

### 2.1. Deadline tuyệt đối và remaining budget

Một phương pháp đơn giản là ghi nhận **deadline** ngay tại ingress hoặc ở service điều phối:

\[
D = t_{\mathrm{start}} + T_{\mathrm{end-to-end}}
\]

Trước mỗi bước, phần thời gian còn lại là:

\[
B_{\mathrm{remaining}} = \max(0, D - t_{\mathrm{now}})
\]

Nếu bước kế tiếp cần một phần dự phòng để serialization, gateway overhead và trả response, timeout cục bộ nên thỏa:

\[
T_{\mathrm{attempt}} \leq
\min(T_{\mathrm{configured\ cap}},
     B_{\mathrm{remaining}} - B_{\mathrm{reserve}})
\]

Khi `B_remaining <= B_reserve`, hệ thống nên **dừng sớm** (fail fast), trả lỗi có kiểm soát hoặc chọn fallback hợp lệ, thay vì gửi request mà không còn thời gian trả kết quả.

**Lưu ý về thời gian:** khi tính deadline nội bộ của một process, nên dùng clock đơn điệu (monotonic clock), ví dụ `System.nanoTime()` trong Java, thay vì dựa vào giờ hệ thống có thể bị điều chỉnh. Khi **truyền deadline qua nhiều service**, không thể lấy thẳng giá trị `nanoTime()` của process A để so sánh trong process B. Cần protocol truyền thời gian còn lại hoặc timestamp tuyệt đối được xác thực và cân nhắc clock skew, giới hạn độ tin cậy của client-supplied headers.

### 2.2. Ví dụ phân bổ ngân sách cho checkout

Giả sử checkout có SLO latency p99 ≤ **1.200 ms** và product team quyết định đặt deadline tương ứng ở lớp API. Một lần tạo đơn có các bước **tuần tự**:

| Thành phần hoặc bước | Ngân sách thiết kế minh họa |
|---|---:|
| Nhận request, authentication, routing, serialization | 90 ms |
| Đọc inventory + dependency RDS | 260 ms |
| Ghi đơn hàng vào RDS | 220 ms |
| Gọi payment adapter/provider | 400 ms |
| Publish event hoặc ghi outbox hợp lệ | 90 ms |
| Dự phòng network, scheduling, serialization và đáp ứng client | 140 ms |
| **Tổng kế hoạch** | **1.200 ms** |

Đây là **budget trên critical path**, không nhất thiết là thời gian chạy thực tế mỗi bước. Một số bước độc lập có thể chạy song song, lúc đó tổng critical path cần tính theo nhánh chậm nhất và overhead join, không phải cộng tất cả nhánh song song.

Ví dụ: inventory hoàn thành trong 180 ms thay vì 260 ms không có nghĩa payment được mặc định dùng thêm 80 ms. Service điều phối phải kiểm tra remaining deadline và cap của payment để quyết định. Nếu DB tốn 500 ms và remaining budget chỉ 250 ms, **không gửi payment attempt 400 ms**.

~~~mermaid
gantt
    title Minh họa critical path trong ngân sách 1.200 ms
    dateFormat X
    axisFormat %s
    section request
    Routing & auth        : 0, 90
    Inventory + RDS       : 90, 350
    Order write           : 350, 570
    Payment               : 570, 970
    Outbox/event          : 970, 1060
    Reserve               : 1060, 1200
~~~

Sơ đồ chỉ biểu diễn **phân bổ thiết kế**, không phải Gantt đo được của hệ thống Alibaba Cloud. Với dữ liệu thực, dùng traces của ARMS/OpenTelemetry và histogram latency để tính p95/p99 theo route, region, giờ cao điểm và dependency.

### 2.3. Căn chỉnh timeout xuyên các lớp

Các thành phần có thể có timeout độc lập: mobile client, DNS/TLS, CDN/WAF, ALB, NGINX ingress, gateway, Spring MVC/Tomcat, WebClient/RestTemplate, SDK Alibaba Cloud, JDBC pool, SQL statement và RDS. Phải lập **timeout inventory** thay vì chỉnh một giá trị rồi đoán các lớp khác đã đồng bộ.

| Lớp | Thiết kế | Điều cần tránh |
|---|---|---|
| Client | Overall timeout có retry policy ở edge khi thao tác an toàn; dùng idempotency key cho request ghi. | Client retry không giới hạn sau 504 khi payment đã charge. |
| ALB / gateway | Timeout kết nối/idle và routing phù hợp đường request; cảnh báo 502/504. | Tăng ALB idle timeout để thay thế timeout ứng dụng. |
| Ingress / ứng dụng | Propagate deadline hoặc remaining budget đã được kiểm soát; áp request deadline. | Mỗi service tự dùng fixed timeout 30 s dù client còn 300 ms. |
| HTTP client | Connect timeout, response timeout, acquire timeout, request cancellation. | Chỉ dùng connect timeout rồi để read vô hạn. |
| DB / cache | Connection acquire timeout và statement/query timeout; pool có upper bound. | Retry mọi SQL transaction sau timeout không xét commit state. |
| Async worker | Deadline hoặc time-to-live của message theo nghiệp vụ, giới hạn retry/backoff/DLQ. | Để message hết hạn ý nghĩa vẫn retry nhiều ngày. |

**Quy tắc thực dụng:** đối với luồng đồng bộ, timeout của một hop và các attempt của nó phải **nằm trong remaining end-to-end budget**. Không đặt các timeout sát nhau mà không còn khoảng dự phòng truyền response, cleanup hoặc cancel. Các timeout ở lớp ngoài và lớp trong cần phối hợp, nhưng không có một bất đẳng thức cố định áp dụng cho mọi sản phẩm vì nhiều timeout là *idle timeout* chứ không phải deadline tổng.

### 2.4. Hành vi khi deadline đã hết

- Ngừng phát sinh các request downstream mới, hủy các tác vụ còn có thể hủy và giải phóng concurrency permits/connections đúng cách.
- Nếu request **chưa có side effect**, trả lỗi timeout/thất bại có kiểm soát, có request ID.
- Nếu request **có thể đã commit**, trả trạng thái kiểu *đang xử lý/không rõ kết quả* và cung cấp đường kiểm tra bằng **idempotency key**, không tự ghi giao dịch lần nữa.
- Với trường hợp có thể xử lý bất đồng bộ, có thể trả `202 Accepted` và cung cấp job/status endpoint thay vì giữ kết nối HTTP cho tác vụ dài — nhưng chỉ khi semantics, lưu job và idempotency được thiết kế đầy đủ.
- Ghi metric `deadline_exhausted` và trace mà không chứa secret; phân biệt kết quả bị hủy với request thật sự thất bại ở server.

## 3. Retry budget: giới hạn tác động từ việc thử lại

### 3.1. Retry amplification ở nhiều tầng

Giả sử client, gateway và `order-service` mỗi tầng cho phép **tối đa ba attempts, gồm lần đầu**. Một request người dùng có thể khiến downstream nhận:

\[
N_{\mathrm{downstream}} = 3 \times 3 \times 3 = 27
\]

lần thử trong tình huống xấu nếu mỗi tầng retry độc lập và các điều kiện lỗi đều được đánh giá có thể retry. Đây là **27 lần lưu lượng ở một hop đích**, không phải lúc nào toàn bộ 27 lần đều xảy ra, nhưng minh họa đúng rủi ro khuếch đại.

| Lớp | Số attempts tối đa | Tác động |
|---|---:|---|
| Client | 3 | Ba yêu cầu đến gateway |
| Gateway | 3 cho mỗi yêu cầu | Có thể thành chín yêu cầu đến order |
| Order → inventory | 3 cho mỗi yêu cầu | Có thể thành 27 calls inventory |
| Inventory → RDS | Không retry hoặc có retry riêng | Nếu bật thêm retry, mức khuếch đại tiếp tục tăng |

Nếu RDS vừa quá tải, việc thêm request dễ làm p99 latency và connection queue tăng, khiến **nhiều request mới tiếp tục timeout và retry**. Một retry có vẻ hợp lý với một người dùng trở thành rủi ro khi hàng nghìn người cùng truy cập.

### 3.2. Retry budget theo tỷ lệ lưu lượng gốc

Thay vì đặt `maxRetries=3` ở mọi service, định nghĩa **retry budget** cho mỗi route/đích hoặc mỗi client pool:

\[
\text{Retry Ratio} =
\frac{\text{retry attempts phát sinh trong cửa sổ}}
     {\text{original attempts trong cửa sổ}}
\]

Ví dụ vận hành: với **1.000 requests gốc mỗi phút**, cho phép tối đa **5% attempts bổ sung**, tương đương **50 retry attempts/phút** cho một dependency. Đây là *budget minh họa*, không phải chính sách mặc định Alibaba Cloud.

- Đếm **attempts thực tế** gửi xuống dependency. Không đếm “số request cuối cùng thành công” vì retry đã tiêu thụ tài nguyên từ trước.
- Tỷ lệ theo cửa sổ ngắn cần chống burst và xử lý lượng request gốc rất nhỏ; dùng token bucket với burst cap và tỷ lệ nạp token từ lưu lượng gốc hoặc success events.
- Có thể đặt **max attempts per logical request** (ví dụ 2) **đồng thời** với budget toàn đội hoặc toàn dependency (ví dụ 5%). Hai giới hạn giải quyết hai nguy cơ khác nhau.
- Khi budget cạn, **không retry**. Trả response có kiểm soát hoặc chuyển sang phương án degraded mode/bất đồng bộ khi nghiệp vụ cho phép.
- Đối với một route có ưu tiên cao, có thể dành retry quota nhỏ riêng; tránh để task batch chiếm budget của checkout.

### 3.3. Chọn lỗi nào đáng retry?

| Trường hợp | Retry? | Điều kiện bắt buộc |
|---|---|---|
| `Connection reset`, một số lỗi kết nối transient | Có thể | Phân biệt liệu request có thể đã đến server; thao tác có side effect phải idempotent. |
| HTTP 429 / API `Throttling` | Có thể | Tuân thủ `Retry-After` khi có và đáng tin; giảm tốc; giới hạn deadline và budget. |
| HTTP 502/503/504 | Có thể | Chỉ khi biết operation idempotent hoặc có idempotency key/dedup; số lần thử ít. |
| HTTP 408 | Có thể | Đánh giá request đã commit chưa, thời gian còn lại và semantics. |
| HTTP 400, 401, 403 | Thường không | Sửa input, credential/permission; không retry vòng lặp khi không thay đổi điều kiện. |
| HTTP 404 | Tùy nghiệp vụ | Có thể là eventual consistency của tài nguyên mới; không retry vô hạn một 404 thực sự. |
| Lỗi validation nghiệp vụ | Không | Trả lỗi rõ ràng; retry không sửa dữ liệu không hợp lệ. |
| SQL deadlock | Có thể, theo phạm vi giao dịch | Rollback transaction, đảm bảo retry toàn giao dịch an toàn và bounded. |
| Timeout sau `payment capture`, tạo ECS hoặc ghi đơn | **Không retry mù quáng** | Idempotency key, transaction/outbox, đối soát kết quả và giới hạn billing. |
| Lỗi bảo mật nghi bị khai thác | Không | Điều phối security response; không tăng tải hoặc thực thi lại thao tác nguy hiểm. |

**Idempotent ≠ miễn phí khi retry.** `GET` có thể lặp lại không tạo side effect nhưng vẫn làm quá tải RDS, gây chi phí API hoặc cạnh tranh thread. Retry cũng chỉ có ý nghĩa khi xác suất hồi phục trong **deadline còn lại** đủ cao.

## 4. Backoff và jitter: retry không đồng loạt

### 4.1. Exponential backoff

Khi lỗi có khả năng phục hồi, retry cần có khoảng nghỉ. Công thức trần delay trước lần retry thứ \(k\), bắt đầu từ 1:

\[
d_k = \min(d_{\max},\ d_{\mathrm{base}} \cdot 2^{k-1})
\]

Với `d_base = 100 ms` và `d_max = 2.000 ms`:

| Lần retry | Trần delay |
|---|---:|
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1.600 ms |
| 6+ | 2.000 ms |

Nếu 2.000 client đều chờ **chính xác 400 ms** rồi gọi lại, server nhận một đợt request đồng thời. **Jitter** phá sự đồng bộ:

- **Full jitter:** delay ngẫu nhiên trong `[0, d_k]`, giảm burst mạnh và dễ cài đặt.
- **Equal jitter:** delay khoảng `d_k/2 + random(0, d_k/2)`, hạn chế delay quá ngắn.
- **Decorrelated jitter:** delay tiếp theo phụ thuộc delay trước với độ ngẫu nhiên có giới hạn; cần đặt cap và đánh giá phân phối.

Không có một thuật toán jitter tối ưu cho mọi hệ thống. Điểm quan trọng là **randomized, bounded, measured** và nằm trong deadline còn lại. Với HTTP 429/503 có header `Retry-After` hợp lệ, nên tôn trọng khoảng nghỉ server yêu cầu nếu còn budget; nếu quá deadline thì **không retry**.

~~~mermaid
sequenceDiagram
    participant C as order-service
    participant D as inventory-service
    C->>D: Attempt #1 (request_id=X)
    D-->>C: 503 Service Unavailable
    Note over C: Kiểm tra idempotency, retry tokens<br/>và deadline còn lại
    Note over C: Backoff có jitter
    C->>D: Attempt #2 (same logical operation)
    D-->>C: 200 OK
    Note over C: Ghi attempts=2, latency và kết quả
~~~

### 4.2. Retry policy nên có nhiều “cổng”

Một retry chỉ được gửi khi **đồng thời**:

1. Operation được phép retry: đọc hoặc ghi có idempotency/dedup đúng phạm vi.
2. Error code thuộc nhóm transient có khả năng hồi phục.
3. Số attempts của logical request chưa quá giới hạn.
4. **Retry budget của dependency còn token**.
5. Deadline còn đủ cho backoff + **ít nhất một attempt có ý nghĩa** + thời gian trả response.
6. Circuit breaker không mở, bulkhead/rate limiter cho phép và service còn capacity.
7. Request chưa bị hủy hoặc đã hoàn thành ở tầng khác.

~~~text
shouldRetry = retryableOperation
           && retryableFailure
           && attemptsRemaining
           && retryTokenAvailable
           && deadlineAllows(backoff + attempt + reserve)
           && dependencyAllowsTraffic
           && !requestCancelled
~~~

Đây là pseudocode. Trong production, khi một điều kiện thất bại, ghi metric với **reason code** (`retry_skipped_deadline`, `retry_budget_exhausted`, `circuit_open`) để hiểu tác động thay vì coi mọi request không retry là lỗi cấu hình.

### 4.3. Không chồng nhiều cơ chế retry

Khi ứng dụng dùng Spring Cloud Gateway, HTTP client, Alibaba Cloud SDK, service mesh và message broker, **mỗi thư viện có thể có retry mặc định hoặc retry được bật riêng**. Trước khi triển khai:

- Lập inventory: component nào retry, trên mã lỗi nào, số attempts, backoff và max duration.
- **Chọn một tầng chủ đạo** chịu trách nhiệm retry cho một đường gọi đồng bộ; các tầng khác giới hạn hoặc tắt retry khi không cần.
- Nếu cần retry tại client edge và bên trong hệ thống, sử dụng **end-to-end deadline + idempotency key** và budget tổng được tính toán; không xem budget cục bộ ở mỗi tầng là budget tổng.
- Với API Alibaba Cloud, dùng cấu hình retry/backoff của **SDK phiên bản thực tế** khi phù hợp, tránh thêm wrapper retry toàn hàm khiến số calls nhân lên.
- Đối với đọc trạng thái quản trị có rate limit, nên có cache, batching và polling hợp lý trước khi tăng retries.

**Ví dụ:** mỗi trong ba tầng (gateway, app, SDK) thử tối đa 3 attempts. Nếu mọi tầng đều thực hiện đầy đủ, downstream chịu đến **27 attempts** cho một yêu cầu gốc; thêm một lớp nữa là 81. Việc giảm ba tầng xuống chỉ một retry có giới hạn tổng có thể bảo vệ cả hệ thống dù từng request có thể thất bại sớm hơn.

## 5. Các lớp chống quá tải bổ sung cho retry budget

### 5.1. Circuit breaker

**Circuit breaker** theo dõi lỗi hoặc slow calls để tạm ngừng gửi tới dependency có khả năng đang hỏng.

- `CLOSED`: cho request theo chính sách, thu số liệu về lỗi/chậm.
- `OPEN`: reject nhanh request mới trong một khoảng, trả lỗi/fallback có kiểm soát; không ném thêm tải xuống dependency.
- `HALF_OPEN`: cho số nhỏ request thử; khi thành công ổn định thì đóng, khi vẫn lỗi thì mở lại.

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: failure / slow-call threshold
    OPEN --> HALF_OPEN: probe window
    HALF_OPEN --> CLOSED: probes thành công
    HALF_OPEN --> OPEN: probes thất bại
~~~

Một circuit breaker **không phải bảo đảm** phía server đã hỏng. Nó chỉ phản ánh trạng thái nhìn từ một caller trong một cửa sổ. Cần giới hạn thời gian open/half-open, số probes, đủ sample size và quan sát SLO để tránh các breaker dao động cùng lúc. Không dùng breaker để tắt vĩnh viễn thanh toán hoặc bảo mật mà không có phương án xử lý nghiệp vụ.

### 5.2. Bulkhead và concurrency limiter

**Bulkhead** cô lập tài nguyên giữa các nhóm request/dependency. Ví dụ `payment-service` được phép tối đa 40 calls in flight tới payment provider, còn `inventory-service` 60 calls, không để inventory timeout chiếm hết thread/connection của payment.

Một semaphore hoặc bounded queue giúp chặn số request đang chờ. Nếu không lấy được permit trong thời gian còn lại, nên **fail fast** với mã trạng thái thích hợp, không chất thêm vào hàng đợi vô hạn.

Little's Law cho hệ thống ổn định:

\[
L = \lambda W
\]

Trong đó \(L\) là số công việc đang nằm trong hệ thống, \(\lambda\) là throughput và \(W\) là thời gian hoàn tất trung bình. Nếu latency \(W\) tăng gấp 10 lần trong khi incoming load không giảm, số request in flight cần để giữ throughput tương ứng cũng tăng gấp 10 lần. **Giới hạn concurrency** là cơ chế bảo vệ khi không có đủ memory, thread hoặc connection để đáp ứng.

### 5.3. Rate limiting và load shedding

- **Rate limiting:** phân bổ tokens theo request/second hoặc concurrency, áp dụng tại API Gateway, ingress hoặc ứng dụng theo phương án thực tế. Có thể ưu tiên luồng thanh toán trên job batch.
- **Load shedding:** từ chối một phần request ít ưu tiên hoặc sớm quá hạn thay vì để mọi request timeout. Chọn HTTP 429 khi có chủ ý áp rate limit; HTTP 503 khi service tạm thời không sẵn sàng, tùy hợp đồng API.
- **Backpressure:** consumer, queue và upstream làm chậm tốc độ sản xuất khi downstream không theo kịp.
- **Admission control:** từ chối trước khi nhận công việc mà hệ thống không đủ capacity thực hiện trong SLO.
- **Autoscaling:** tăng replica có thể giảm tải trong một số trường hợp nhưng có độ trễ, quota/chi phí và có thể làm DB connection storm. Không coi autoscaling là cơ chế thay thế circuit breaker/rate limiter.

**Không khuyến khích retry ngay với 429/503** từ server đang cố giảm tải. Cần truyền tín hiệu backoff rõ ràng, có bounded budget và khi hết capacity trả lỗi hoặc trạng thái pending hợp lệ.

### 5.4. Cache, fallback và degraded mode

Đối với dữ liệu **đọc** có mức stale chấp nhận được, cache có TTL hoặc stale-while-revalidate có thể giảm request vào RDS/OSS khi lỗi tạm thời. Khi checkout gặp lỗi dịch vụ gợi ý sản phẩm, có thể bỏ qua phần gợi ý mà không thất bại giao dịch chính.

Ngược lại, **không fallback giả thành công** cho thanh toán, cập nhật tồn kho hoặc thay đổi dữ liệu tài chính. Trả `SUCCESS` khi thực tế chưa commit làm mất tính đúng đắn và gây hậu quả lớn hơn outage ngắn. Phân biệt rõ:

- **Fail open:** chấp nhận request dù dependency kiểm tra không hoạt động; chỉ phù hợp với một số dữ liệu không trọng yếu và sau risk review.
- **Fail closed:** từ chối hoặc tạm dừng khi không thể xác minh điều kiện an toàn/tiền; thường phù hợp cho authorization và payment commit.
- **Async degradation:** ghi intent vào outbox/job bền vững và trả trạng thái đang xử lý khi hợp đồng API cho phép.

### 5.5. Hedged requests không phải lựa chọn mặc định

Một số hệ thống latency-sensitive gửi request thứ hai khi request thứ nhất chậm (hedging). Điều này **tăng tải có chủ đích**, có thể giúp tail latency của thao tác đọc thuần không có side effect trong môi trường còn dư capacity. Tuy nhiên, khi dependency đã quá tải, hedging có thể biến một sự cố nhỏ thành retry storm.

Chỉ xem xét hedging sau khi đã có **global request budget, cancel loser, idempotency, đo load** và không sử dụng cho payment/write operations nếu chưa có thiết kế đặc biệt. Với hệ thống đang chạm CPU, RDS connections hoặc API throttling, ưu tiên **không hedge**.

## 6. Timeout, retry và idempotency trong tác vụ bất đồng bộ

Một ứng dụng Alibaba Cloud có thể dùng ApsaraMQ for RocketMQ, EventBridge, Function Compute hoặc scheduler để xử lý email, hóa đơn, fulfillment và batch. **Timeout của HTTP request tạo đơn** không nên được dùng làm timeout cho toàn bộ công việc async.

### 6.1. Hai ngân sách khác nhau

- **Ingress/ack budget:** thời gian để xác thực, ghi intent đáng tin cậy và phản hồi `202 Accepted` hoặc kết quả tạm thời.
- **Job processing budget:** giới hạn tổng thời gian xử lý nghiệp vụ ở background, bao gồm retries theo **message delivery time, TTL, số lần attempt và deadline nghiệp vụ**.

Với job trả email xác nhận đơn hàng, việc gửi nhiều lần do message được phát lại có thể gây email trùng. Với thanh toán, nguy cơ nghiêm trọng hơn; cần **idempotency key** và việc dedup/đối soát tại nơi side effect được commit.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant A as order-service
    participant D as RDS / Transactional Outbox
    participant M as RocketMQ
    participant W as fulfillment worker
    U->>A: POST /orders + Idempotency-Key
    A->>D: Transaction: order + outbox intent
    D-->>A: Commit
    A-->>U: 202 + order ID/status
    A->>M: Publish outbox event
    M-->>W: Deliver event
    W->>W: Dedup + process with bounded retries
    W-->>M: Ack only after durable success
~~~

Đây là thiết kế **transactional outbox** khái niệm: outbox row được ghi **cùng transaction** với order, rồi một publisher riêng gửi sự kiện với cơ chế retry và dedup. Đoạn sơ đồ rút gọn không chứng minh việc publish từ service là nguyên tử với database; trong hệ thống thực, phải có outbox relay/journal có khả năng sống qua crash.

### 6.2. Retry queue có DLQ và backpressure

Khi message thất bại:

1. Xác định lỗi **permanent** hay **transient**. Ví dụ payload không hợp lệ không nên retry mãi.
2. Dùng giới hạn attempts và backoff phù hợp với loại message/semantics của phiên bản RocketMQ đang dùng.
3. Phân biệt retry broker-side và **retry trong consumer code**; tránh kết hợp vô điều kiện khiến một message được xử lý quá nhiều lần.
4. Khi vượt budget, chuyển đến **dead-letter queue** hoặc trạng thái nghiệp vụ “cần xử lý” theo tính năng hỗ trợ; không xóa tự động thông điệp chứa giao dịch cần khôi phục.
5. Trước khi replay DLQ, xác nhận idempotency và tác động của batch replay đến RDS/API quota.

Nếu message đến muộn hơn deadline nghiệp vụ, policy phải quyết định **drop có audit, compensate hoặc xử lý thủ công**. Không tự gửi đơn hàng, email hoặc thu tiền sau thời gian hợp lệ chỉ để “xử lý hết backlog”.

## 7. Ví dụ Java 17: deadline + retry token + tối đa hai attempts

Đoạn code dưới đây dùng **Java 17 HttpClient** để minh họa một lời gọi **HTTP GET thuần đọc** tới `inventory-service`. Đặc điểm:

- Một end-to-end deadline được tính bằng `System.nanoTime()` trong process hiện tại.
- Mỗi attempt lấy timeout từ **remaining budget** nhưng có trần riêng.
- Chỉ thử lại khi trạng thái là 408, 429, 502, 503 hoặc 504, hoặc gặp `HttpTimeoutException`; không tự retry mọi exception.
- Tối đa **hai attempts** trong một logical call.
- Budget cho attempts bổ sung bằng **token bucket đơn giản**: một original call nạp 0,05 token, tương ứng mục tiêu tối đa 5% retry khi lưu lượng đủ lớn và không xét burst.
- Retry chỉ được thực hiện khi còn deadline và permit.
- Khi exhausted, fail fast; không phát request cuối cùng chỉ vì đã tới vòng lặp retry.

~~~java
package com.example.shop.reliability;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public final class BoundedInventoryClient {
    private static final int MAX_ATTEMPTS = 2;
    private static final long PER_ATTEMPT_CAP_MS = 350;
    private static final long RESPONSE_RESERVE_MS = 80;

    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(120))
            .build();
    private final RetryBudget budget = new RetryBudget(10, 0.05);

    // Chỉ dành cho GET đọc trạng thái; không tái sử dụng mù quáng cho POST.
    public String getInventory(URI uri, Duration totalBudget)
            throws IOException, InterruptedException {

        if (totalBudget.isNegative() || totalBudget.isZero()
                || totalBudget.compareTo(Duration.ofSeconds(30)) > 0) {
            throw new IllegalArgumentException("Invalid request budget");
        }

        final long deadline = System.nanoTime() + totalBudget.toNanos();
        budget.recordOriginal();

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            long remaining = TimeUnit.NANOSECONDS.toMillis(
                    deadline - System.nanoTime());

            if (remaining <= RESPONSE_RESERVE_MS) {
                throw new HttpTimeoutException("Deadline exhausted");
            }

            long timeoutMs = Math.min(
                    PER_ATTEMPT_CAP_MS,
                    remaining - RESPONSE_RESERVE_MS);

            HttpRequest request = HttpRequest.newBuilder(uri)
                    .timeout(Duration.ofMillis(timeoutMs))
                    .GET()
                    .build();

            try {
                HttpResponse<String> response = client.send(
                        request,
                        HttpResponse.BodyHandlers.ofString());

                int status = response.statusCode();
                if (status >= 200 && status < 300) {
                    return response.body();
                }

                if (!retryableStatus(status)) {
                    throw new IOException("Upstream HTTP status=" + status);
                }
                if (attempt == MAX_ATTEMPTS) {
                    throw new IOException("Upstream retry limit: " + status);
                }

            } catch (HttpTimeoutException e) {
                if (attempt == MAX_ATTEMPTS) {
                    throw e;
                }
                // Chỉ retry vì GET được thiết kế không có side effect.
            }

            if (!budget.consumeRetryToken()) {
                throw new IOException("Retry budget exhausted");
            }

            long jitterMs = ThreadLocalRandom.current()
                    .nextLong(0, 151); // full jitter 0..150 ms

            remaining = TimeUnit.NANOSECONDS.toMillis(
                    deadline - System.nanoTime());

            if (remaining <= jitterMs + RESPONSE_RESERVE_MS + 1) {
                throw new HttpTimeoutException(
                        "Not enough deadline for retry");
            }

            Thread.sleep(jitterMs);
        }

        throw new IllegalStateException("Unreachable");
    }

    private static boolean retryableStatus(int status) {
        return status == 408 || status == 429
                || status == 502 || status == 503 || status == 504;
    }

    private static final class RetryBudget {
        private final double capacity;
        private final double refillPerOriginal;
        private double tokens;

        RetryBudget(double capacity, double refillPerOriginal) {
            this.capacity = capacity;
            this.refillPerOriginal = refillPerOriginal;
        }

        synchronized void recordOriginal() {
            tokens = Math.min(capacity, tokens + refillPerOriginal);
        }

        synchronized boolean consumeRetryToken() {
            if (tokens < 1.0) {
                return false;
            }
            tokens -= 1.0;
            return true;
        }
    }
}
~~~

### 7.1. Phân tích code và giới hạn

Đây là mẫu **giải thích cơ chế**, không phải SDK production hoàn chỉnh:

1. `RetryBudget` nằm **trong một object ở một JVM**. Nếu có 20 pod, mỗi pod giữ budget riêng và có thể tăng tổng burst. Production cần chia quota hợp lý theo pod hoặc sử dụng limiter được đồng bộ theo dependency/route khi cần bảo đảm global cap.
2. Bộ đếm token dựa trên mỗi original request; mô hình này chỉ giới hạn *attempts bổ sung*. **Nó không tự giới hạn lưu lượng gốc**. Cần rate limiter/concurrency limiter riêng cho tổng calls vào inventory.
3. `HttpRequest.timeout` là giới hạn request phía Java client; HTTP cancellation/timeout không đảm bảo phía server chưa xử lý request. Với GET mẫu này giả định endpoint không có side effect.
4. Khi gặp `IOException` không thuộc nhóm được chọn (ví dụ lỗi TLS/certificate), ví dụ để lỗi nổi lên. Retry mọi IOException là không hợp lý.
5. Cấu hình chưa xử lý `Retry-After`, instrumentation, circuit breaker, metrics, pooled connection queue hoặc cancellation propagation từ HTTP request gốc; phải bổ sung theo stack thực tế.
6. Với thư viện client hỗ trợ **deadline/cancellation**, truyền remaining timeout và hủy công việc còn chờ; không dùng một `Thread.sleep` chặn event-loop của Spring WebFlux. Có thể dùng non-blocking scheduler/operator và backpressure thay thế.
7. Trong mạng production, URI phải lấy từ service discovery/cấu hình tin cậy và bảo vệ với mTLS/TLS hoặc chính sách network phù hợp; không cho người dùng tùy ý điều khiển URI gọi outbound (SSRF).
8. Chỉ gửi request nếu còn budget **có ý nghĩa**. Ví dụ trên dự trữ 80 ms nhưng chưa bắt buộc một minimum useful attempt duration; production có thể thêm kiểm tra `timeoutMs >= minAttemptMs` để tránh gửi request 1 ms tạo tải vô ích.
9. Nếu trả response từ HTTP 429/503 với `Retry-After`, cần đọc và xử lý theo quy định giao thức, **không ngủ quá end-to-end deadline**; tránh giả định header luôn có hoặc tính bằng mili giây.
10. Với route critical, nên thử nghiệm hành vi cancellation của HTTP client và server framework thực sự, thay vì giả định timeout luôn dừng SQL hoặc remote side effects.

### 7.2. Deadline ở Spring Boot và JDBC

Trong ứng dụng Spring Boot, có thể thiết lập timeout riêng cho kết nối database bằng HikariCP. Ví dụ:

~~~yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 20
      minimum-idle: 5
      connection-timeout: 500
      validation-timeout: 1000
~~~

Các giá trị trên chỉ minh họa. `connection-timeout` của HikariCP là thời gian **chờ lấy connection từ pool**, không phải timeout của câu SQL hoặc timeout toàn request. `maximum-pool-size` cần tính trên tổng pod:

\[
\text{DB connections tối đa dự kiến}
\approx
\text{số pod} \times \text{max pool size mỗi pod}
\]

Nếu có 30 pod, mỗi pod 20 connections, riêng ứng dụng có thể đòi **600 connections** chưa tính jobs, maintenance và các dịch vụ khác. Khi RDS đã gần ngưỡng connection, autoscaling hoặc retry sẽ làm chậm hệ thống hơn.

Với SQL, xem xét **driver socket timeout, statement/query timeout, transaction timeout và lock wait timeout** theo engine, JDBC driver và framework đang dùng. Không nhập nhằng `Hikari connection-timeout` với query timeout. Khi một transaction timeout, trạng thái commit có thể không rõ do mất kết nối; phải dùng transaction ID/đối soát trước khi replay thao tác ghi.

### 7.3. Chính sách cấu hình thống nhất của service

Một cách triển khai thực tế là định nghĩa **resilience profile** theo route và dependency, sau đó mapping sang HTTP client, Resilience4j, Spring Cloud CircuitBreaker, service mesh hoặc SDK hiện hành:

~~~yaml
# Ví dụ CHÍNH SÁCH THIẾT KẾ; KHÔNG phải cấu hình Spring Boot mặc định.
resilience_profiles:
  checkout:
    end_to_end_deadline_ms: 1200
    response_reserve_ms: 120
    inventory:
      attempt_timeout_cap_ms: 250
      max_attempts: 2
      retryable_statuses: [408, 429, 502, 503, 504]
      retry_budget_ratio: 0.05
      max_inflight: 60
      max_backoff_ms: 200
      circuit_breaker:
        minimum_calls: 40
        evaluation_window_seconds: 30
        open_duration_seconds: 10
    payment:
      attempt_timeout_cap_ms: 400
      max_attempts: 1
      idempotency_key_required: true
      fallback: none
  reports_batch:
    deadline_ms: 60000
    max_attempts: 3
    priority: low
~~~

Nếu dùng **Resilience4j** thực sự, xác nhận phiên bản dependency và quy tắc kết hợp Retry, TimeLimiter, CircuitBreaker, Bulkhead. Thứ tự decorator ảnh hưởng số attempts được đếm, phạm vi timeout và việc release permit. Không copy nguyên policy YAML vào `application.yml` rồi giả định Spring tự kích hoạt.

## 8. Áp dụng trên Alibaba Cloud

### 8.1. ALB, ingress, WAF và API Gateway

ALB và các gateway có thể phát 502/503/504 khi kết nối backend lỗi, backend hết capacity hoặc hết thời gian chờ. Trong runbook cần kiểm tra:

- **ALB access logs** và metric server response, upstream response/status khi trường log tương ứng được bật.
- Backend group healthy/unhealthy và định tuyến theo AZ; không chỉ xem CPU tổng.
- Timeout ở ALB là **idle timeout**, connection timeout hoặc timeout khác theo khả năng dịch vụ; không lấy một cấu hình đó làm SLA tổng request.
- Retry của client và ingress có thể khuếch đại traffic: cần thống nhất ai chịu trách nhiệm retry, nhất là `POST` tạo đơn/thu tiền.
- Không tắt health check hoặc thay mã 5xx thành healthy chỉ để “giảm báo động”.
- Khi backend tạm thời không còn capacity, xác định hành vi 429/503 và `Retry-After` ở **application boundary** phù hợp; không giả định mọi sản phẩm gateway tự tạo header đó.

### 8.2. ACK/ECS và autoscaling

- Đo CPU, memory, restart, request concurrency, pending requests, GC pauses, connection pool usage và pod readiness; chỉ số CPU đơn lẻ không đủ chỉ ra bottleneck.
- `readinessProbe` nên từ chối traffic tới pod chưa sẵn sàng, nhưng **không phụ thuộc quá chặt vào một dịch vụ ngoài** đến mức một RDS chậm làm toàn bộ pod bị loại và gây fail-open/không còn backend.
- Định nghĩa `startupProbe` và `livenessProbe` theo đúng vòng đời; tránh restart pod khi dependency ngoài lỗi tạm thời nếu restart không giúp phục hồi.
- Scale ACK/HPA theo metric phù hợp nhưng giới hạn số pod tối đa theo RDS/OSS/API quota, ngân sách và thời gian warm-up.
- Nếu mọi pod cùng retry sau khi RDS phục hồi, tăng replicas có thể tạo **thundering herd**; áp jitter cho reconnect/refresh và kiểm soát connection pool.
- Khi ECS worker/ACK pod nhận tín hiệu shutdown, cần ngừng nhận việc mới, drain request/queue và không replay job chưa xác nhận theo cách gây side effect trùng.

### 8.3. RDS, OSS và Alibaba Cloud SDK

- **RDS:** phân biệt lỗi truy vấn chậm, lock contention, connection exhaustion, deadlock và trạng thái commit mơ hồ. Áp connection pool, query timeout, transaction scope và giới hạn concurrency; không retry lại câu lệnh ghi đã commit mà chưa đối soát.
- **OSS:** đọc object có thể retry có điều kiện; upload multipart, xóa object, thay ACL hoặc policy cần đọc đúng semantics của API. Có thể sử dụng request identifiers/checksums/versioning theo tính năng phù hợp; không mặc định mọi thao tác là idempotent.
- **Alibaba Cloud SDK:** nhiều SDK hỗ trợ retry khi gặp lỗi network hoặc throttling, nhưng **hành vi và tham số khác theo ngôn ngữ/phiên bản**. Kiểm tra retry mặc định, `maxAttempts`, backoff và `Retry-After`/rate headers nếu API hỗ trợ, tránh wrapper gây nhân số calls.
- **API quota:** các giới hạn gọi API ECS và dịch vụ khác có thể thay đổi theo operation, account và region. CloudMonitor/Quota Center hoặc documentation từng API giúp xác định tài nguyên cần rate limit; không giả định quota chung cho tất cả service.

**Ví dụ IaC đặc biệt:** `RunInstances` của ECS có cơ chế `ClientToken` ở API được hỗ trợ; khi timeout sau create, dùng **cùng token, cùng tham số** mới có khả năng chống tạo trùng. Không thay token mỗi retry. Đây là bài toán idempotency **của cloud control plane**, khác với yêu cầu nghiệp vụ checkout nhưng dùng chung tư duy deadline + retry budget + reconciliation.

### 8.4. SLO, ARMS, CloudMonitor và SLS

- Dùng **ARMS Application Monitoring** để xem throughput, error rate, p95/p99 latency, call tree và dependency timing; cần kiểm tra cấu hình sampling để tránh suy diễn sai từ trace ít mẫu.
- Dùng **CloudMonitor** cho resource metrics, hệ thống/instance events, network và storage để phân biệt lỗi app với hạ tầng.
- Dùng **SLS** cho log có `trace_id`, `request_id`, `operation_id`, retry metadata và error code; không ghi token xác thực, AccessKey Secret, URL mang credential hoặc payload thanh toán.
- Nếu pipeline monitoring bị lỗi, không coi “không còn alert” là phục hồi; phải có **no-data alert** và synthetic probe độc lập.
- Dùng bảng chỉ số riêng cho từng route và dependency; p99 tổng không cho biết hop nào đang chiếm budget.

## 9. Quan sát hiệu quả: đo attempts, budget và trạng thái quá tải

Một chính sách retry không thể được đánh giá bằng “tỷ lệ request thành công đã tăng”. Nếu success rate tăng nhẹ nhưng RDS QPS tăng gấp ba và p99 latency xấu đi, policy đang đẩy rủi ro sang dependency.

### 9.1. Những metric tối thiểu

| Metric / label gợi ý | Ý nghĩa | Cách sử dụng |
|---|---|---|
| `http_requests_total{route,method,status_class}` | Số logical requests nhận từ client. | Mẫu số cho error rate và traffic gốc. |
| `upstream_attempts_total{dependency,operation,result}` | Tổng attempts thật sự gọi xuống mỗi dependency. | So với original requests để tìm khuếch đại. |
| `retry_attempts_total{dependency,reason}` | Attempts bổ sung, theo lỗi. | Đo retry ratio và nhóm lỗi cần điều chỉnh. |
| `retry_skipped_total{reason}` | Retry bị bỏ vì deadline, budget, breaker, cancellation hoặc lỗi permanent. | Xác minh guardrails có hoạt động. |
| `retry_budget_tokens_available{dependency}` | Token còn lại của một budget. | Phát hiện sắp cạn hoặc lệch giữa các pod. |
| `deadline_remaining_ms` (histogram) | Thời gian còn lại khi bắt đầu hop. | Phát hiện hop thường nhận quá ít budget. |
| `deadline_exhausted_total{route,stage}` | Request không còn đủ thời gian hoàn tất. | Định vị bước làm cạn timeout budget. |
| `upstream_request_duration_seconds` | Latency từng attempt, bao gồm lỗi timeout. | Tính p95/p99, so với timeout cap. |
| `inflight_requests{dependency}` | Concurrency thực tế. | Chẩn đoán overload và đo hiệu quả bulkhead. |
| `queue_wait_duration_seconds` | Thời gian chờ pool/permit/queue. | Phân biệt saturation với thời gian xử lý dependency. |
| `circuit_breaker_state` / `rejections_total` | OPEN/HALF_OPEN/CLOSED và số request bị từ chối nhanh. | Tối ưu threshold và giảm cascade. |
| `http_client_connect_failures_total` | Lỗi kết nối tới downstream. | Phân biệt lỗi mạng với server processing. |
| `db_pool_active` / `db_pool_pending` | Connection và thread đang chờ pool. | Xác định connection storm. |
| `queue_oldest_message_age_seconds` | Tuổi thông điệp tồn đọng. | Đánh giá async RPO-like business delay và DLQ. |

Các tên metric là **đề xuất thiết kế**, không phải tên field mà ARMS, CloudMonitor hoặc thư viện Java chắc chắn xuất sẵn. Đội triển khai phải ánh xạ theo exporter/SLS/ARMS đang dùng; tránh label có cardinality lớn như raw `order_id`, `request_id` hoặc token.

### 9.2. Đo retry amplification và thử nghiệm budget

Giả sử có 2.000 logical requests trong một phút, và một dependency nhận 2.600 attempts. Khi mỗi logical request chỉ cần một lần gọi dependency, tổng retry attempts ước tính:

\[
N_{\mathrm{retry}} = 2600 - 2000 = 600
\]

\[
\mathrm{RetryRatio} = 600 / 2000 = 30\%
\]

Nếu budget mục tiêu chỉ 5%, hệ thống đang vượt quá ngưỡng thiết kế rất lớn; có thể do retry ở nhiều tầng, số original calls bị ước lượng sai hoặc metric labels trộn nhiều endpoint. Không dùng công thức trừ thô nếu một logical request **được phép gọi dependency nhiều lần theo nghiệp vụ** (ví dụ batch gồm ba SKU): khi đó phải đếm original *dependency attempts* chính xác theo operation.

Ví dụ SLO của checkout: **99,9% requests** thành công trong một khoảng đo và **p99 latency dưới một ngưỡng** được product team phê duyệt. Khi lỗi xuất hiện, nên theo dõi cả:

- **Availability:** user-visible success rate, có phân biệt bị client hủy.
- **Latency:** p95/p99 từ ingress, hop-level timing và queue wait.
- **Quality:** double charge, duplicate order, race condition, stale inventory và hiệu quả idempotency.
- **Resource:** CPU, heap, socket, DB connections, queue length và chi phí.
- **Amplification:** attempts per logical request, retry ratio, HTTP 429/503 và mức budget còn lại.

Thành công về reliability phải giữ cả **tính đúng đắn** của giao dịch, không chỉ giảm số lượng 500 bằng cách biến mọi lỗi thành 200.

### 9.3. Dashboard và alert mẫu

| Cảnh báo | Điều kiện minh họa | Hành động của on-call |
|---|---|---|
| Retry ratio cao | `retry_attempts/original_attempts > 10%` trong 5 phút và traffic đủ lớn. | Xác định dependency, kiểm tra retry layers, 429/503, queue và downstream capacity. |
| Deadline exhaustion | `deadline_exhausted > 2%` của checkout với sample đủ trong 5 phút. | So sánh hop latencies, RDS pool wait, recent changes. |
| Circuit open kéo dài | Breaker OPEN > 1 phút ở dependency critical. | Kiểm tra health trực tiếp và fallback, không ép breaker đóng liên tục. |
| DB pool pending | Pool waiting tăng, DB latency cao, số connections gần hạn mức. | Giảm concurrency/retries ở caller, xem load và query. |
| Retry storm nghiêm trọng | Upstream attempts tăng mạnh trong khi logical requests không tăng. | Hạn chế retries hoặc load shedding theo runbook; bảo vệ dependency trước. |
| Monitoring gap | Không có trace/metric dự kiến nhưng ALB vẫn nhận traffic. | Khôi phục telemetry; dùng synthetic/ALB khi điều tra. |

Ngưỡng ở bảng **không mặc định áp dụng** cho mọi service. Cần đủ mẫu, có owner, runbook URL và escalation, đồng thời kiểm tra chúng khi không có dữ liệu. Một số ứng dụng ít traffic nhưng critical vẫn cần synthetic checks thay vì chỉ dựa vào tỷ lệ phần trăm.

## 10. Kiểm thử bằng fault injection và load test có kiểm soát

**Không thử “chống retry storm” bằng cách làm quá tải RDS production**. Dùng môi trường lab, dependency stub hoặc chaos test có giới hạn, dữ liệu giả và quyền đủ dùng.

### 10.1. Ma trận kiểm thử

| Kịch bản | Tình huống giả lập | Hậu điều kiện |
|---|---|---|
| Downstream trả 200 nhanh | Inventory latency 50 ms. | Một attempt, không tiêu token retry, deadline còn đủ. |
| Lỗi transient một lần | Inventory trả 503 rồi 200. | Retry tối đa một lần nếu còn token/deadline, có jitter; user flow thành công. |
| Throttling kéo dài | API trả 429 trong nhiều lần liên tục. | Khi hết retry budget hoặc deadline, dừng; không tạo retry storm. |
| Lỗi vĩnh viễn | 400, 401 hoặc 403 từ dependency. | Không retry, trả kết quả lỗi rõ và không tiêu thêm attempts. |
| Retry budget cạn | 100 requests gốc có quota chỉ 5 attempts bổ sung. | Tổng retries không vượt ngân sách được cấu hình trong cửa sổ phù hợp. |
| Deadline sắp hết | Hop nhận remaining budget 40 ms, reserve 80 ms. | Fail fast không gửi request downstream. |
| Gateway + SDK cùng retry | Bật retry tại hai lớp trong môi trường lab. | Phát hiện amplification; điều chỉnh để chỉ một lớp chịu trách nhiệm. |
| Circuit breaker OPEN | Dependency liên tục 503 vượt ngưỡng. | Không tiếp tục gửi request mới trừ probes hạn chế; error/fallback đúng. |
| Bulkhead đầy | 100 requests tranh 20 permits. | Số in-flight không vượt 20, queue/reject có giới hạn. |
| RDS kết nối đầy | Stub DB chậm và pool nhỏ. | Không tạo connection storm, trả lỗi đúng, metrics ghi pending. |
| Lost response sau commit | API thanh toán ghi thành công nhưng response bị mất. | Cùng idempotency key không thu tiền lần hai; có query status/reconciliation. |
| Message bị phát lại | Consumer nhận hai bản của cùng event. | Tác vụ nghiệp vụ chỉ apply một lần; DLQ/retry an toàn. |
| Nhiều pod cùng phục hồi | Sau outage, tất cả callers retry cùng lúc. | Jitter, rate limit và circuit half-open hạn chế thundering herd. |
| Partial region outage | Chỉ một zone/endpoint chậm. | Traffic routing không làm quá tải AZ lành; timeout/retry không kéo dài vô hạn. |

### 10.2. Bài thử áp lực mẫu

Giả sử trong lab có ba service: `gateway` → `order` → `inventory`. Inventory stub trả 503 với tỷ lệ 30% hoặc cố ý sleep 700 ms cho 20% calls. Hệ thống có ngân sách checkout 1.200 ms.

**Bước 1 — Baseline:** chạy một lượng tải ổn định trong giới hạn tài nguyên lab, đo rps, p95/p99, error rate, inventory attempts và DB pool metrics khi chưa gây lỗi.

**Bước 2 — Failure injection:** bật lỗi 503/latency giả lập, không thay số request gốc. Quan sát có bao nhiêu attempts bổ sung, retries có dồn theo chu kỳ hay không.

**Bước 3 — Policy A:** bật retry cố định 3 attempts ở cả gateway và order trong môi trường cô lập. Ghi nhận request amplification (mục tiêu là **quan sát hiện tượng**, không khuyến nghị chạy cấu hình này ở production).

**Bước 4 — Policy B:** tắt retry ngoài tầng chịu trách nhiệm, giới hạn 2 attempts, budget 5%, full jitter, deadline propagation và max inflight. Giữ các tham số tải và giả lập lỗi giống Policy A.

**Bước 5 — So sánh:** đánh giá user-visible success rate, p95/p99, số attempts thực, 503/429, CPU, memory, connection pool, số request quá hạn và tỷ lệ bị từ chối nhanh.

**Bước 6 — Khôi phục:** tắt fault injection, quan sát thời gian phục hồi, circuit breaker đóng lại có kiểm soát và không có lưu lượng retry dư tồn tại sau khi dependency đã khỏe.

### 10.3. Điều kiện pass

- Không còn retry sau khi end-to-end deadline hết.
- Số attempts bổ sung thực tế không vượt **retry budget** đã thống nhất, tính ở scope phù hợp.
- Không có thao tác tạo/ghi bị thực hiện hai lần khi response bị mất.
- Circuit breaker/bulkhead không gây loại bỏ toàn bộ traffic lành mạnh do threshold sai.
- RPS xuống dependency không tăng không kiểm soát khi dependency đang chậm.
- Metrics đủ phân biệt **lỗi backend**, **client timeout**, **budget exhausted** và **admission rejected**.
- Khi ngừng injection, service phục hồi ổn định trong thời gian mục tiêu và không tạo hàng đợi retry tồn dư.

## 11. Runbook khi phát hiện retry storm trong production

**Trigger:** upstream QPS tăng mạnh nhưng user traffic không tăng; RDS connection/CPU, p99 latency, HTTP 503/504, circuit breaker rejections và retries tăng đồng thời. Đây là tình huống cần **bảo vệ khả năng phục hồi của dependency**.

1. **Ack và xác định phạm vi:** service, route, region, account, số lượng requests gốc, attempts, mức ảnh hưởng checkout/thanh toán, các deployment gần nhất.
2. **Xác minh nguồn khuếch đại:** gateway, Spring client, service mesh, SDK hoặc worker queue đang retry? Có cùng lỗi 429/503/timeout? Cần phân biệt traffic xấu với tăng traffic thật.
3. **Chặn vòng lặp thiếu giới hạn:** giảm retries ở tầng ít cần thiết, áp rate limit/concurrency cho callers, tạm dừng batch thấp ưu tiên theo runbook đã duyệt. Không tắt toàn bộ xử lý thanh toán nếu không hiểu ảnh hưởng.
4. **Kiểm tra idempotency:** đặc biệt `POST /orders`, payment capture, ECS/OSS writes. Không khởi động lại các job đã commit một phần mà không có journal/idempotency key.
5. **Bảo vệ dependency:** tăng ưu tiên cho requests hợp lệ đang trong deadline; áp circuit breaker/load shedding và giảm số connections mới. Nếu chọn scale, kiểm tra RDS capacity/quotas và ngân sách trước.
6. **Đo sau mitigation:** original traffic, attempts per request, latency, error rate, queue wait, DB pool pending, circuit state và synthetic checkout. Không xem “CPU giảm” là đã phục hồi nếu người dùng bị từ chối toàn bộ.
7. **Escalate và rollback:** nếu thay đổi gây lỗi mới hoặc tình trạng không ổn sau cửa sổ đánh giá, quay lại bản cấu hình an toàn theo approval; liên hệ service owner/DBA/IC.
8. **Theo dõi và hậu kiểm:** khi hệ thống phục hồi, rà retry mặc định ở mọi tầng, bổ sung test lost-response và retry budget vào CI, phân bổ SLO/deadline lại theo traces.

**Điều kiện dừng:** nếu phát hiện dữ liệu có thể bị ghi trùng, giao dịch tài chính có thể bị charge hai lần, thiếu bằng chứng để phân biệt response timeout với commit thành công, hoặc thay đổi sẽ làm mất dữ liệu, phải chuyển người chịu trách nhiệm dữ liệu và incident commander trước thao tác tiếp theo.

## 12. Bài thực hành: thiết kế chính sách cho checkout Spring Boot

**Đề bài:** hệ thống trên Alibaba Cloud có `gateway`, `order-service`, `inventory-service` trên ACK, RDS MySQL, ApsaraMQ for RocketMQ và ARMS. Team yêu cầu checkout đạt deadline 1.200 ms theo UX, không tạo đơn/trừ tiền trùng và không vượt ngân sách retry 5% đối với inventory.

### Nhiệm vụ

1. **Vẽ call graph:** đánh dấu service/hop, thứ tự tuần tự hay song song, đường gọi đồng bộ và async; xác định bước nào cần commit và có side effect.
2. **Tính budget:** dùng bảng ở mục 2, điều chỉnh theo số liệu latency giả lập; xác định `response_reserve`, `attempt_timeout_cap` và khi nào fail fast.
3. **Chọn policy:** cho inventory GET tối đa 2 attempts với full jitter; cho payment write chỉ 1 attempt nếu chưa có idempotency, rồi mô tả cách thiết kế idempotency key để có thể reconcile.
4. **Triển khai retry budget:** thiết kế token bucket nạp tối đa 5 tokens/100 original calls, có burst cap; giải thích làm sao áp dụng budget khi có 10 pods và autoscaling.
5. **Giới hạn quá tải:** bulkhead cho payment/inventory, connection pool RDS và circuit breaker có sample-size đủ lớn; xác định fallback nào an toàn.
6. **Tạo test:** mô phỏng 503, 429, 700 ms latency, read timeout, lost response after commit, message replay và 2 tầng retry cùng bật.
7. **Quan sát:** lập dashboard ARMS/SLS/CloudMonitor với original requests, attempts, retry ratio, deadline exhaustion, 429/503, p95/p99, DB pool và queue lag.
8. **Báo cáo:** so sánh Policy A và Policy B trên cùng tải; ghi chi phí request/CPU, SLO, tính đúng đắn dữ liệu và các giả định chưa chứng minh.

### Câu hỏi tự đánh giá

1. Tại sao timeout 500 ms ở ba service liên tiếp **không đảm bảo** deadline 1.200 ms?
2. Vì sao 3 tầng mỗi tầng retry tối đa 3 lần có thể tạo tới 27 attempts ở dependency?
3. Khi inventory trả 503 và còn 50 ms trước deadline, vì sao không nên gửi retry mới?
4. Với một payment request đã commit nhưng response bị mất, vì sao timeout **không chứng minh** cần charge lại?
5. Vì sao circuit breaker và retry budget giải quyết **hai lớp rủi ro khác nhau**?
6. Khi scale từ 5 lên 20 ACK pods, cần xem gì ở RDS và global rate limit?
7. Tại sao Kafka/RocketMQ message retry khác request HTTP retry trong việc quyết định TTL và success?
8. Khi ARMS không còn trace, vì sao không thể kết luận dependency đã khỏe?

## 13. Các sai lầm thường gặp

**“Tăng timeout sẽ tăng độ tin cậy.”** Timeout quá dài có thể giữ tài nguyên và làm cascade lớn hơn. Cần deadline có ý nghĩa và sự phối hợp nhiều tầng.

**“Mỗi lớp chỉ retry hai lần nên không nguy hiểm.”** Số attempts **nhân nhau** qua các lớp. Cần inventory retry, một chủ thể retry rõ ràng và budget chung.

**“Backoff có jitter thì không cần rate limiter.”** Jitter phân tán thời điểm retry, nhưng vẫn có thể vượt capacity nếu lưu lượng gốc quá cao; rate limit/admission control vẫn cần thiết.

**“Circuit breaker đóng lại là sự cố đã khắc phục.”** Breaker có thể chỉ cho probe qua; đo user-visible errors, throughput và dependency health trước khi xác nhận phục hồi.

**“HTTP 504 nghĩa là giao dịch chưa thực hiện.”** Side effect có thể đã commit; cần idempotency key/đối soát.

**“Autoscaling giải quyết mọi thắt cổ chai.”** Pod mới có thể tăng số connections và retries xuống RDS, làm quá tải nghiêm trọng hơn.

**“Chỉ cần tỷ lệ lỗi 5xx thấp.”** Thành công giả, thanh toán trùng hoặc việc từ chối toàn bộ request không thể được coi là độ tin cậy cao.

**“Đọc toàn bộ request log mới chẩn đoán được timeout.”** Nên ghi trace IDs, operation IDs và mã lỗi chuẩn hóa; không cần AccessKey Secret, bearer token hoặc dữ liệu thanh toán trong log.

## 14. Checklist triển khai production

- [ ] Có SLO/critical user journey, timeout budget và deadline end-to-end được phê duyệt.
- [ ] Đã lập inventory timeout của client, ALB/gateway, ingress, Spring, HTTP client, JDBC, RDS và worker.
- [ ] Per-attempt timeout luôn xét remaining deadline và reserve.
- [ ] Có chính sách rõ khi deadline hết hoặc request đã bị cancel.
- [ ] Mỗi operation được phân loại retryable theo **semantics và idempotency**, không chỉ HTTP method/status.
- [ ] Write operations có idempotency key, transaction/outbox hoặc khả năng đối soát kết quả khi cần.
- [ ] Mọi retry có max attempts, deadline, exponential backoff/jitter và xử lý `Retry-After` phù hợp.
- [ ] Có retry budget theo dependency/route và metric đo số attempts bổ sung.
- [ ] Không có retry lồng tầng SDK, gateway, application, service mesh và client thiếu kiểm soát.
- [ ] Có circuit breaker, bulkhead, rate limiter/admission control và fallback được phê duyệt.
- [ ] Connection pool và số pod/worker được giới hạn theo capacity RDS, API quota và chi phí.
- [ ] Có ARMS/SLS/CloudMonitor dashboards theo dõi p95/p99, retries, inflight, errors, queue, deadline exhaustion.
- [ ] Đã test timeout, lost response after commit, 429/503, concurrency storm, cancellation và message replay.
- [ ] Có runbook khi dependency quá tải và kế hoạch rollout/rollback chính sách resiliency.
- [ ] Định kỳ đo lại các ngưỡng sau khi thay đổi SLA, tải, topology, SDK và dịch vụ Alibaba Cloud.

## Tài liệu tham khảo

Các nguồn giúp đối chiếu ý tưởng và đặc tính hệ thống; khi cấu hình thực tế cần xem phiên bản ứng dụng, SDK và region Alibaba Cloud đang sử dụng:

1. [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/): load shedding, queueing và bảo vệ server khi quá tải.
2. [Google SRE Workbook — Addressing Cascading Failures](https://sre.google/workbook/handling-overload/): load shedding và kiểm soát failure amplification.
3. [AWS Builders' Library — Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/): deadline, retry/token bucket và jitter trong hệ thống phân tán (khái niệm áp dụng đa nền tảng).
4. [Alibaba Cloud ECS — API throttling](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-throttling): API rate limits theo operation, region/account và chiến lược giảm tải.
5. [Alibaba Cloud SDK — Retry mechanism](https://www.alibabacloud.com/help/en/sdk/developer-reference/configuration-for-retries): cấu hình retry SDK và sự khác nhau theo phiên bản.
6. [Alibaba Cloud ECS — How to ensure idempotence](https://www.alibabacloud.com/help/en/ecs/developer-reference/how-to-ensure-idempotence): `ClientToken` cho các API hỗ trợ.
7. [Alibaba Cloud ARMS — Application Monitoring](https://www.alibabacloud.com/help/en/arms/application-monitoring/product-overview/what-is-application-monitoring): traces, dependency latency, error analysis.
8. [Alibaba Cloud ALB — Configure and manage health checks](https://www.alibabacloud.com/help/en/slb/application-load-balancer/alb-health-check): trạng thái backend và ảnh hưởng định tuyến.
9. [OpenTelemetry — Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/): truyền trace context xuyên dịch vụ.
10. [Resilience4j — Retry](https://resilience4j.readme.io/docs/retry): retry configuration và tích hợp các thành phần resilience.
11. [Resilience4j — CircuitBreaker](https://resilience4j.readme.io/docs/circuitbreaker): trạng thái và ngưỡng của circuit breaker.
12. [Spring Boot — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html): Micrometer và quan sát metric ứng dụng Java.
