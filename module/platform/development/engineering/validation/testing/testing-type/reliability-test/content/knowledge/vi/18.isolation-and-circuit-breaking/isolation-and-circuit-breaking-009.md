# Đối chiếu khả năng cô lập lỗi với dịch vụ thiết yếu còn hoạt động

## Mục tiêu bài học

Khi một dependency gặp sự cố, hệ thống cần giới hạn ảnh hưởng để lỗi không lan sang các thành phần khác. Tuy nhiên, cô lập lỗi quá rộng có thể làm gián đoạn cả những chức năng thiết yếu vốn vẫn có thể hoạt động. Ngược lại, cố giữ mọi chức năng hoạt động bằng cách tiếp tục gọi dependency đang lỗi có thể làm cạn thread, connection, queue hoặc capacity của toàn hệ thống.

Kiểm thử cần chứng minh đồng thời hai điều: failure isolation ngăn lỗi lan rộng; các dịch vụ thiết yếu vẫn duy trì được những luồng đã được xác định là quan trọng. Điều này đòi hỏi phân loại dependency và operation, thiết kế bulkhead/circuit breaker phù hợp, định nghĩa degraded mode, rồi fault-inject vào từng dependency để quan sát cả vùng bị cô lập lẫn vùng cần tiếp tục phục vụ.

Sau bài học, bạn có thể:

- Phân biệt failure containment với việc ngắt toàn bộ chức năng.
- Xác định dịch vụ thiết yếu, operation critical và dependency bắt buộc.
- Thiết kế bulkhead, timeout, circuit breaker, fallback và concurrency limit theo từng luồng.
- Kiểm thử dependency lỗi nhưng các chức năng độc lập vẫn hoạt động.
- Đo blast radius, goodput, latency và mức độ liên tục của dịch vụ thiết yếu.
- Xác minh degraded mode không tạo dữ liệu sai hoặc bỏ qua security policy.
- Thu thập bằng chứng cho thấy lỗi đã được cô lập và luồng quan trọng vẫn đáp ứng SLO.

## 1. Hai mục tiêu cần đạt cùng lúc

Failure isolation và continuity của dịch vụ thiết yếu là hai mục tiêu liên quan nhưng không giống nhau.

- **Failure isolation:** ngăn một dependency hoặc một workload lỗi chiếm hết tài nguyên, làm treo request hoặc kéo theo các service khác.
- **Essential service continuity:** giữ các chức năng có mức ưu tiên cao tiếp tục hoạt động trong phạm vi đã định, kể cả khi một số chức năng phụ thuộc khác phải degraded hoặc tạm dừng.

Một hệ thống có thể cô lập lỗi rất tốt nhưng vẫn thất bại về nghiệp vụ nếu mọi request đều bị từ chối. Ngược lại, hệ thống có thể tiếp tục nhận mọi request nhưng không có isolation, dẫn đến một dependency chậm làm sập toàn bộ worker pool.

### 1.1. Ví dụ về một ứng dụng thương mại

Một ứng dụng có các luồng:

- Xem catalog và thông tin sản phẩm.
- Đăng nhập và xác minh quyền.
- Tạo đơn hàng.
- Giữ tồn kho.
- Gửi email xác nhận.
- Tạo báo cáo phân tích.

Nếu dịch vụ email unavailable, hệ thống có thể vẫn tạo đơn hàng và giữ tồn kho; notification được xếp hàng để gửi sau. Nếu analytics unavailable, catalog và checkout vẫn nên hoạt động. Nếu identity provider unavailable, các thao tác được bảo vệ cần tuân theo policy xác thực đã định; hệ thống không được tự cấp quyền để duy trì availability.

Do đó, “dịch vụ thiết yếu còn hoạt động” không có nghĩa mọi chức năng phải fail open. Nó có nghĩa từng operation có một hành vi được thiết kế trước, đúng với mức criticality và yêu cầu an toàn dữ liệu.

### 1.2. Hai câu hỏi cho mỗi fault scenario

1. Thành phần hoặc operation nào phải bị giới hạn khi dependency lỗi?
2. Những operation nào phải tiếp tục, và bằng chứng nào chứng minh chúng vẫn đúng?

Nếu test chỉ xác nhận circuit breaker đã mở, chưa đủ. Cần xác minh blast radius thực sự được giới hạn và luồng quan trọng khác vẫn có goodput.

## 2. Phân loại operation và dependency

Không thể thiết kế isolation tốt nếu mọi endpoint được coi là quan trọng như nhau. Phân loại theo giá trị nghiệp vụ, rủi ro dữ liệu, bảo mật và quan hệ phụ thuộc.

### 2.1. Nhóm operation tham khảo

| Nhóm | Ví dụ | Hành vi khi dependency phụ trợ lỗi |
|---|---|---|
| Critical transaction | Tạo đơn, ghi nhận thanh toán, cập nhật số dư | Giữ invariant; từ chối an toàn nếu dependency bắt buộc unavailable |
| Critical read | Đọc trạng thái đơn, kiểm tra quyền cần thiết | Tiếp tục nếu có nguồn dữ liệu đủ tin cậy và freshness phù hợp |
| Essential access | Login/session validation, authorization | Tuân thủ security policy; không cấp quyền mặc định |
| Degradable read | Nội dung gợi ý, dữ liệu phụ, xếp hạng | Có thể trả dữ liệu stale hoặc bỏ phần phụ trong giới hạn |
| Deferred side effect | Email, analytics event, audit export | Lưu bền vững vào queue/outbox và xử lý sau |
| Nonessential background | Báo cáo, tổng hợp, reindex | Có thể pause hoặc giảm concurrency |

Đây là ví dụ phân loại, không phải quy tắc chung cho mọi sản phẩm. Owner nghiệp vụ và security cần xác định chính xác operation nào thiết yếu.

### 2.2. Phân loại dependency

- **Hard dependency:** không thể hoàn thành operation đúng nếu dependency không sẵn sàng.
- **Soft dependency:** lỗi có thể được xử lý bằng fallback hoặc bỏ qua một phần.
- **Deferred dependency:** công việc có thể được lưu bền vững và xử lý sau.
- **Shared dependency:** nhiều luồng cùng dùng, nên failure có thể có blast radius lớn.
- **Control-plane dependency:** ảnh hưởng discovery, config, identity hoặc điều phối.
- **Data-plane dependency:** nằm trên đường xử lý request hoặc dữ liệu thực tế.

Một dependency có thể là hard dependency với operation này nhưng soft dependency với operation khác. Ví dụ, recommendation service có thể là soft dependency của catalog nhưng hoàn toàn không cần thiết cho checkout.

### 2.3. Dependency map theo operation

Với mỗi operation, lập bản đồ:

- Entry point và owner.
- Các dependency trực tiếp và gián tiếp.
- Dependency bắt buộc và phụ trợ.
- Tài nguyên dùng chung: thread pool, connection pool, queue, cache.
- Timeout/deadline và retry policy.
- Fallback hoặc degraded behavior.
- SLI/SLO và invariant dữ liệu.
- Người chịu trách nhiệm và runbook.

Dependency map phải phản ánh đường đi thực tế của request. Chỉ liệt kê service name mà không chỉ ra call path, tài nguyên dùng chung và failure boundary sẽ khó dự đoán blast radius.

## 3. Xác định dịch vụ thiết yếu

Một dịch vụ được xem là thiết yếu khi việc dừng nó ảnh hưởng trực tiếp đến an toàn, bảo mật, dữ liệu quan trọng hoặc khả năng thực hiện chức năng cốt lõi.

### 3.1. Tiêu chí đánh giá

- Tác động đến giao dịch hoặc dữ liệu có giá trị.
- Tác động đến authentication, authorization hoặc audit bắt buộc.
- Khả năng gây mất dữ liệu hoặc tạo side effect không thể đảo ngược.
- Số lượng luồng và tenant phụ thuộc.
- Thời gian gián đoạn tối đa chấp nhận được.
- Có fallback được phê duyệt hay không.
- Khả năng phục hồi và đối soát sau outage.

### 3.2. Essential path và optional path

Tách đường xử lý chính khỏi chức năng phụ:

~~~mermaid
flowchart TD
    A[Incoming request] --> B[Authentication and authorization]
    B --> C[Core transaction]
    C --> D[Durable database commit]
    C --> E[Optional recommendation]
    C --> F[Notification outbox]
    C --> G[Analytics event]
    E --> H[Response composition]
    D --> H
    F --> I[Deferred notification worker]
    G --> J[Analytics worker]
    H --> K[Client response]
~~~

Trong ví dụ này, recommendation có thể bị bỏ qua; notification và analytics có thể được defer nếu đã ghi bền vững vào outbox. Authentication, authorization và commit dữ liệu cốt lõi vẫn phải tuân thủ contract.

### 3.3. Không biến fallback thành lỗ hổng

Một fallback chỉ hợp lệ nếu nó giữ đúng invariant:

- Không cấp quyền khi không đủ căn cứ xác thực.
- Không trả dữ liệu tenant khác vì cache key thiếu scope.
- Không ghi giao dịch khi chưa có nguồn dữ liệu chuẩn.
- Không bỏ qua audit event bắt buộc nếu policy yêu cầu durable audit.
- Không trả success giả khi operation chưa commit.

Nếu không thể tiếp tục đúng và an toàn, trả lỗi có kiểm soát cho operation đó. Các operation độc lập vẫn có thể hoạt động.

## 4. Failure isolation là giới hạn blast radius

Blast radius là phạm vi người dùng, operation, service hoặc tài nguyên bị ảnh hưởng bởi một lỗi. Mục tiêu của isolation là giới hạn phạm vi này.

### 4.1. Isolation theo tài nguyên

- Thread pool riêng cho dependency chậm.
- Connection pool riêng cho database hoặc external API.
- Bounded queue cho background work.
- Semaphore hoặc concurrency limit cho operation đắt.
- CPU/memory quota hoặc container resource boundary.
- Rate limit theo tenant, route hoặc dependency.

Tách tài nguyên giúp một luồng bị nghẽn không chiếm hết tài nguyên dành cho luồng khác.

### 4.2. Isolation theo workload

Phân biệt:

- User-facing request.
- Background worker.
- Batch job.
- Maintenance/reconciliation.
- Synthetic health probe.

Không để batch job hoặc retry storm dùng hết connection và thread dành cho user-facing critical path.

### 4.3. Isolation theo tenant hoặc partition

Với multi-tenant system, giới hạn concurrency và queue theo tenant có thể ngăn một tenant gây ảnh hưởng toàn hệ thống. Với partitioned data, cô lập lỗi ở một shard nếu các shard khác có thể phục vụ độc lập.

Cần tránh tạo quá nhiều pool/queue nhỏ làm lãng phí capacity hoặc tăng độ phức tạp vận hành. Số boundary phải dựa trên failure domain và mức độ cần cô lập.

### 4.4. Isolation không được phá vỡ tính nhất quán

Khi tách workload, vẫn phải giữ:

- Ordering yêu cầu theo entity hoặc partition.
- Idempotency khi retry hoặc redelivery.
- Transaction boundary.
- Ownership của leader/lease.
- Tenant isolation và authorization.
- Cơ chế reconcile sau khi deferred work chạy lại.

## 5. Bulkhead: tách tài nguyên giữa các luồng

Bulkhead là cơ chế giới hạn tài nguyên để lỗi hoặc tải cao ở một vùng không chiếm toàn bộ capacity của ứng dụng.

### 5.1. Thread pool isolation

Nếu mọi downstream call dùng chung thread pool, một dependency chậm có thể giữ tất cả worker đến khi timeout. Các operation không liên quan cũng không còn thread để xử lý.

Tách pool hoặc dùng concurrency limiter theo dependency:

- catalog pool cho catalog dependency.
- identity pool cho identity validation.
- notification pool cho notification.
- critical transaction pool cho core transaction.

Tên chỉ mang tính minh họa. Cần tránh cấp tài nguyên quá lớn cho mỗi pool khiến tổng thread vượt khả năng CPU hoặc memory.

### 5.2. Connection pool isolation

Tách connection pool cho dependency khác nhau giúp connection bị treo hoặc cạn ở một pool không làm các luồng khác mất kết nối.

Theo dõi:

- Active, idle và pending connection.
- Borrow timeout.
- Connection creation rate.
- Connection leak.
- Query latency và server-side connection limit.

Tổng connection từ mọi instance cần nằm trong giới hạn database. Pool riêng không làm tăng capacity vô hạn.

### 5.3. Queue isolation

Deferred work nên dùng queue riêng hoặc quota riêng để backlog của notification/analytics không chặn critical event. Xác định retention, maximum age, dead-letter policy và replay behavior.

Nếu dùng chung broker, kiểm tra partition, quota và consumer concurrency để một queue không chiếm toàn bộ broker capacity.

### 5.4. Bulkhead sizing

Capacity của mỗi bulkhead nên dựa trên:

- Expected concurrency và service time.
- Deadline của operation.
- Capacity downstream.
- Tỷ lệ traffic bình thường và peak.
- Mức ưu tiên của operation.
- Headroom dành cho recovery và retry.

Không chỉ tăng pool size để giảm queueing. Pool lớn có thể chuyển queue từ ứng dụng sang database và làm downstream quá tải nhanh hơn.

## 6. Circuit breaker: ngừng gọi dependency đang lỗi

Circuit breaker theo dõi kết quả call và tạm ngăn request mới tới dependency khi lỗi vượt ngưỡng. Nó giúp giảm chờ đợi và bảo vệ tài nguyên.

### 6.1. Các trạng thái

- **Closed:** request được phép đi qua; breaker quan sát lỗi và latency.
- **Open:** request bị từ chối nhanh hoặc chuyển sang fallback theo policy.
- **Half-open:** chỉ một số probe giới hạn được phép thử lại.

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Failure threshold reached
    Open --> HalfOpen: Cooldown elapsed
    HalfOpen --> Closed: Probe successes
    HalfOpen --> Open: Probe fails
~~~

### 6.2. Ngưỡng và cửa sổ quan sát

Breaker có thể dựa trên:

- Tỷ lệ lỗi trong sliding window.
- Số lỗi liên tiếp.
- Timeout rate.
- Latency vượt threshold.
- Kết quả theo dependency hoặc operation class.

Chọn ngưỡng phù hợp với traffic volume. Với traffic thấp, tỷ lệ lỗi trên vài request có thể dao động mạnh; có thể cần minimum request count hoặc window thích hợp.

### 6.3. Fallback khi breaker open

Fallback phải gắn với operation:

- Optional recommendation: bỏ qua hoặc dùng dữ liệu cache còn hạn.
- Notification: ghi outbox và trả kết quả core transaction.
- Analytics: defer event.
- Critical identity check: từ chối operation cần xác minh nếu không có bằng chứng hợp lệ.
- Core database write: không giả success nếu transaction chưa commit.

Breaker open không tự quyết định fallback nào an toàn. Quyết định đó nằm trong business policy.

### 6.4. Half-open và recovery storm

Khi dependency vừa phục hồi, không cho mọi instance gửi probe cùng lúc. Giới hạn số probe, thêm jitter và mở rộng dần sau khi metric ổn định.

Half-open probe nên kiểm tra chức năng đại diện, không thực hiện side effect không cần thiết. Nếu cần kiểm tra write path, dùng dữ liệu test và cleanup rõ ràng.

### 6.5. Circuit breaker theo dependency và operation

Một dependency có thể phục vụ nhiều operation với độ quan trọng khác nhau. Nếu tất cả dùng chung breaker, lỗi ở endpoint phụ có thể chặn cả endpoint quan trọng. Ngược lại, tạo breaker quá chi tiết có thể gây khó quản lý.

Chọn boundary theo failure mode và call path; quan sát riêng metric cho từng operation class.

## 7. Timeout, retry và concurrency limit phối hợp với isolation

Timeout, retry và concurrency limit cần hoạt động cùng nhau. Timeout quá dài giữ tài nguyên; retry quá nhiều tăng tải; concurrency không giới hạn có thể làm dependency sụp đổ.

### 7.1. Deadline đầu-cuối

Mỗi request có deadline tổng. Downstream timeout phải nhỏ hơn thời gian còn lại để ứng dụng còn xử lý fallback và trả response.

Không để mỗi lớp retry độc lập mà không chia sẻ deadline. Gateway, service A và service B cùng retry có thể nhân số attempt.

### 7.2. Retry policy

- Retry lỗi tạm thời có khả năng phục hồi.
- Dùng exponential backoff và jitter.
- Giới hạn attempt và tổng thời gian.
- Chỉ retry operation idempotent hoặc có idempotency key.
- Không retry validation/authorization denial như lỗi mạng.
- Dùng retry budget chung theo logical operation.

### 7.3. Concurrency limit

Giới hạn số call đồng thời đến dependency. Khi đạt giới hạn, queue có bound hoặc reject nhanh theo policy. Không dùng unbounded queue để che giấu saturation.

### 7.4. Backpressure

Khi dependency không theo kịp, giảm producer rate, pause consumer hoặc trả lỗi có retry-after nếu phù hợp. Backpressure cần truyền đến nơi tạo tải; nếu chỉ dừng một worker nhưng upstream tiếp tục gửi vô hạn, backlog sẽ tăng.

### 7.5. Phối hợp các cơ chế

Một luồng có thể áp dụng:

1. Deadline để giới hạn thời gian.
2. Bulkhead để giới hạn tài nguyên.
3. Circuit breaker để ngừng call khi dependency lỗi.
4. Retry budget cho lỗi tạm thời.
5. Fallback hoặc degraded behavior theo operation.
6. Telemetry để quyết định recovery.

Thứ tự và cách kết hợp phải phù hợp framework; tránh retry bên trong breaker hoặc breaker bên trong retry theo cách làm metric và threshold sai lệch.

## 8. Dịch vụ thiết yếu tiếp tục hoạt động như thế nào?

Để chứng minh continuity, xác định trước các luồng cần duy trì và dependency tối thiểu của chúng.

### 8.1. Read path độc lập

Nếu recommendation service lỗi nhưng catalog database và cache vẫn hoạt động, catalog có thể trả sản phẩm và bỏ phần gợi ý. Kiểm tra response thể hiện rõ phần optional degraded, latency vẫn trong SLO và backend không bị gọi lặp.

### 8.2. Critical write path

Nếu notification provider lỗi, order transaction vẫn có thể commit và ghi notification event vào outbox trong cùng transaction. Worker gửi notification sau khi provider hồi phục.

Nếu database cốt lõi lỗi, order write không thể được báo thành công chỉ vì API vẫn phản hồi. Có thể giữ request trong durable queue nếu semantics cho phép, nhưng phải trả trạng thái accepted/pending rõ ràng và bảo đảm idempotency.

### 8.3. Authentication và authorization

Identity là dependency bảo mật. Chỉ tiếp tục khi có căn cứ hợp lệ theo policy, ví dụ token được xác minh cục bộ bằng key tin cậy còn hiệu lực và policy cho phép. Không chuyển lỗi identity thành allow mặc định.

### 8.4. Audit và observability

Telemetry thường cần tiếp tục ngay cả khi business dependency lỗi. Dùng buffer có giới hạn, sampling có kiểm soát và local health signal. Nếu audit là yêu cầu bắt buộc, phải có durable path hoặc từ chối operation cần audit khi không thể ghi nhận theo policy.

### 8.5. Control plane và data plane

Một số dịch vụ control plane có thể unavailable trong khi data plane vẫn phục vụ theo config hiện hành. Cần xác định thời gian được phép dùng config/cache cũ, cách phát hiện stale state và điều kiện dừng khi vượt freshness limit.

## 9. Thiết kế degraded mode theo chức năng

Degraded mode mô tả tập chức năng còn lại khi một hoặc nhiều dependency unavailable.

### 9.1. Ma trận degraded behavior

| Dependency lỗi | Chức năng bị giới hạn | Chức năng có thể tiếp tục | Điều kiện |
|---|---|---|---|
| Recommendation service | Cá nhân hóa/gợi ý | Catalog và checkout | Core data và auth vẫn healthy |
| Email provider | Gửi email ngay | Tạo đơn và ghi outbox | Outbox commit bền vững |
| Analytics pipeline | Dashboard phân tích chậm | Giao dịch chính | Event được lưu/defer theo policy |
| Search index | Search có thể stale | Đọc chi tiết từ source of truth | Có đường đọc thay thế và freshness rõ |
| Identity provider | Login mới/introspection online | Session/token validation được phép offline | Key/token/policy còn hợp lệ |
| Core database | Ghi nghiệp vụ chính | Có thể phục vụ static/public content | Không báo success giả cho write |

### 9.2. Fallback cần có giới hạn

Mỗi fallback định nghĩa:

- Nguồn dữ liệu và độ tin cậy.
- Maximum staleness.
- Phạm vi tenant/region.
- Thời gian được phép dùng.
- Metric cho biết fallback đang hoạt động.
- Điều kiện ngừng fallback.
- Cách reconcile sau khi dependency phục hồi.

### 9.3. Response contract

Client cần phân biệt:

- Thành công đầy đủ.
- Thành công với phần phụ bị degraded.
- Đã nhận và xử lý bất đồng bộ.
- Từ chối tạm thời.
- Từ chối do policy hoặc dữ liệu không hợp lệ.

Không trả một response success chung cho mọi trạng thái vì client có thể hiểu nhầm operation đã hoàn tất.

## 10. Kiểm thử cô lập lỗi và continuity cùng lúc

Mỗi experiment cần đo cả thành phần được fault và các dịch vụ thiết yếu ngoài phạm vi fault.

### 10.1. Baseline

Trước khi inject fault:

- Chạy workload đại diện cho critical và optional path.
- Ghi goodput, latency, error rate và resource utilization.
- Ghi dependency call rate và connection pool state.
- Kiểm tra data invariant và side effect.
- Xác minh dashboard, alert và stop switch.

### 10.2. Inject fault

Chọn một dependency và một failure mode:

- Hard timeout hoặc connection refusal.
- Latency tăng cao.
- Partial error hoặc HTTP 5xx.
- Network partition.
- Rate limit hoặc quota exhaustion.
- Dependency process restart.
- Dependency chỉ lỗi một endpoint.

Fault cần có scope, thời lượng và rollback rõ ràng. Tránh fault đồng thời nhiều dependency nếu mục tiêu là hiểu riêng blast radius của một lỗi.

### 10.3. Quan sát isolation

- Breaker chuyển trạng thái đúng.
- Bulkhead đạt giới hạn và không cạn tài nguyên dùng chung.
- Request tới dependency lỗi fail fast hoặc dùng fallback.
- Queue có bound và không tăng vô hạn.
- Retry nằm trong budget.
- Optional workload không chiếm tài nguyên của critical path.

### 10.4. Quan sát continuity

Trong cùng khoảng fault, chạy operation thiết yếu:

- Đăng nhập hoặc xác minh danh tính theo policy.
- Đọc dữ liệu cốt lõi.
- Tạo giao dịch cốt lõi nếu dependency bắt buộc còn healthy.
- Đọc trạng thái operation đã commit.
- Ghi audit hoặc outbox theo contract.

Kiểm tra goodput, latency, error rate và invariant của từng operation. Đừng chỉ kiểm tra health endpoint.

### 10.5. Heal và phục hồi

- Gỡ fault và xác minh dependency thực sự healthy.
- Chuyển breaker sang half-open theo policy.
- Tăng probe/traffic dần.
- Drain queue và replay deferred work có idempotency.
- Đối soát dữ liệu và side effect.
- Xác minh critical path không bị ảnh hưởng trong quá trình recovery.

## 11. Ma trận kịch bản tham khảo

| ID | Fault | Isolation assertion | Essential continuity assertion |
|---|---|---|---|
| ISO-01 | Recommendation timeout | Recommendation pool/breaker cô lập call | Catalog vẫn trả dữ liệu cốt lõi |
| ISO-02 | Email provider 5xx | Notification queue có bound, retry budget hữu hạn | Order commit và outbox vẫn hoạt động |
| ISO-03 | Analytics worker chậm | Batch concurrency bị giới hạn | API giao dịch giữ goodput |
| ISO-04 | Search index unavailable | Search fallback không gọi vô hạn | Đọc chi tiết từ source of truth theo policy |
| ISO-05 | Shared downstream saturation | Bulkhead ngăn pool cạn toàn app | Health và operation độc lập còn đáp ứng |
| ISO-06 | Identity introspection timeout | Identity call bị giới hạn | Protected operation tuân thủ fail-closed/freshness |
| ISO-07 | Một tenant tạo tải lớn | Per-tenant quota/bulkhead giới hạn blast radius | Tenant khác vẫn có capacity công bằng |
| ISO-08 | Circuit breaker open | Call mới tới dependency lỗi bị chặn | Optional feature degraded, core path giữ SLO |
| ISO-09 | Queue backlog tăng | Consumer concurrency bị cap | User-facing request vẫn có headroom |
| ISO-10 | Dependency vừa phục hồi | Half-open probe giới hạn | Essential path không bị recovery storm |

## 12. Đo blast radius và mức độ liên tục

### 12.1. Blast radius

Đo:

- Số operation class bị ảnh hưởng.
- Số tenant/region/instance bị ảnh hưởng.
- Tỷ lệ request bị lỗi do dependency.
- Tài nguyên dùng chung bị chiếm dụng.
- Thời gian từ fault đến khi isolation có hiệu lực.
- Số dependency downstream bị ảnh hưởng thứ cấp.

Blast radius nên được so với mục tiêu thiết kế, không chỉ so với tổng số service.

### 12.2. Essential service SLI

Định nghĩa SLI riêng cho từng critical operation:

- Goodput của logical operation hợp lệ.
- Availability theo operation class.
- p95/p99 latency.
- Error/timeout rate.
- Data invariant violation.
- Durable acceptance hoặc commit confirmation.
- Thời gian phục hồi và thời gian ở degraded mode.

Không gộp tất cả endpoint thành một availability percentage nếu critical path có yêu cầu khác optional path.

### 12.3. Isolation SLI

- Số call bị breaker chặn.
- Bulkhead saturation và rejected call.
- Retry attempts trên mỗi logical operation.
- Queue depth/age và overflow.
- Thread/connection pool pending.
- Fallback invocation và fallback age.
- Secondary failure count.

### 12.4. Goodput thay vì tổng response

Tổng response có thể gồm retry, fallback hoặc response lỗi. Goodput chỉ tính operation hoàn tất đúng theo contract. Trong fault test, một hệ thống trả nhiều HTTP 200 nhưng tạo duplicate hoặc mất side effect vẫn không đạt.

## 13. Điều kiện pass/fail

Một test có thể đánh giá theo các nhóm:

**Isolation đạt khi:**

- Fault chỉ ảnh hưởng đúng dependency/operation đã chọn.
- Resource pool và queue của critical path không bị cạn.
- Breaker, timeout và concurrency limit hoạt động theo policy.
- Retry không khuếch đại tải vượt budget.
- Không xuất hiện cascading failure ngoài blast radius cho phép.

**Continuity đạt khi:**

- Các essential operation độc lập tiếp tục có goodput trong SLO.
- Critical write không báo thành công nếu chưa commit hoặc chưa được durable accept theo contract.
- Authentication/authorization không bị nới lỏng.
- Data invariant và tenant boundary được giữ.
- Degraded response thể hiện đúng phần chức năng bị giới hạn.

**Recovery đạt khi:**

- Dependency phục hồi và breaker đóng lại theo probe/gate.
- Deferred work được xử lý không mất và không tạo duplicate.
- Queue/backlog trở về vùng mục tiêu.
- Cache/config/policy hội tụ theo freshness rule.
- SLI của essential path ổn định sau khi mở lại optional path.

Ngưỡng cụ thể cần lấy từ SLO và policy của hệ thống.

## 14. Ví dụ: notification lỗi nhưng order vẫn hoạt động

Giả sử Order API ghi order vào database và tạo notification event. Email provider đang unavailable.

### 14.1. Thiết kế mong đợi

1. Order API xác thực và kiểm tra quyền.
2. Trong một database transaction, ghi order và outbox event.
3. Commit transaction.
4. Trả kết quả order thành công theo contract.
5. Notification worker đọc outbox và gọi email provider.
6. Khi provider lỗi, breaker mở và worker retry theo budget.
7. Outbox giữ event bền vững; queue không tăng vô hạn.
8. Khi provider hồi phục, worker drain backlog có giới hạn.

### 14.2. Assertions

- Order được tạo đúng một lần.
- Outbox event có cùng transaction với order.
- Email provider lỗi không chiếm thread/connection của Order API.
- Order goodput và latency vẫn trong SLO.
- Notification backlog được quan sát và có age limit.
- Sau recovery, email được gửi theo policy mà không tạo duplicate.

### 14.3. Failure cases cần kiểm tra

- Database commit thành công nhưng worker crash trước khi gửi.
- Email provider nhận request nhưng response bị mất.
- Worker retry sau visibility timeout.
- Outbox publisher chạy lại cùng event.
- Provider trả 429 hoặc 5xx trong lúc backlog đang drain.

Dùng idempotency key hoặc provider message ID nếu có; nếu không, cần reconciliation để xác định trạng thái gửi.

## 15. Ví dụ: recommendation lỗi nhưng catalog vẫn phục vụ

Catalog API gọi product database và recommendation service. Recommendation là soft dependency.

Khi recommendation timeout:

- Circuit breaker ngăn các call mới tiếp tục chờ.
- Recommendation pool riêng không chiếm thread của catalog.
- Catalog trả product data và bỏ phần gợi ý hoặc dùng cache còn freshness.
- Response thể hiện recommendation degraded nếu contract yêu cầu.
- Product database không bị tăng tải do retry vô hạn.

Test cần kiểm tra catalog goodput, p99 latency, cache age, breaker state và số call bị chặn. Sau recovery, recommendation được thử lại theo half-open probe và cache refresh có giới hạn.

## 16. Runbook kiểm thử

### Trước khi chạy

1. Xác định operation critical và optional.
2. Vẽ dependency graph và tài nguyên dùng chung.
3. Xác minh scope fault và môi trường cô lập.
4. Ghi baseline SLI, resource và data invariant.
5. Xác minh stop switch, owner và rollback.
6. Chuẩn bị synthetic workload riêng cho từng operation class.

### Trong khi chạy

1. Inject một fault có scope rõ.
2. Xác minh dependency thực sự lỗi.
3. Quan sát breaker, bulkhead, retry và queue.
4. Chạy critical operation song song.
5. Kiểm tra goodput, latency, error rate và data correctness.
6. Dừng test nếu blast radius vượt giới hạn hoặc invariant bị vi phạm.

### Sau khi chạy

1. Gỡ fault và xác minh dependency phục hồi.
2. Theo dõi half-open probe và traffic recovery.
3. Drain deferred work với concurrency giới hạn.
4. Đối soát database, outbox, queue và external side effect.
5. Xác minh essential SLI trở lại baseline.
6. Lưu timeline, dashboard, logs và kết quả pass/fail.

## 17. Mẫu test plan YAML

~~~yaml
experiment:
  id: ESSENTIAL-CONTINUITY-009
  environment: isolated-reliability-test
  fault_target: notification-provider
  fault_mode: timeout
  duration_seconds: 180
operation_classes:
  essential:
    - create_order
    - read_order_status
  optional:
    - send_notification
    - publish_analytics
isolation:
  notification_bulkhead_concurrency: 4
  notification_retry_max_attempts: 3
  circuit_breaker_enabled: true
  queue_max_depth: 50000
assertions:
  order_goodput_within_slo: true
  order_duplicate_count: 0
  outbox_event_durable: true
  notification_backlog_bounded: true
  analytics_does_not_block_order: true
recovery:
  half_open_probe_limit: 2
  drain_concurrency_initial: 2
  require_backlog_decreasing: true
evidence:
  - critical_operation_goodput
  - dependency_breaker_state
  - bulkhead_pool_metrics
  - outbox_and_queue_reconciliation
  - recovery_timeline
~~~

Các giá trị chỉ minh họa. Pool size, retry budget, queue bound và probe limit phải dựa trên capacity test, SLO và downstream quota.

## 18. Bằng chứng cần thu thập

### Metadata

- Run ID, build/config revision và environment.
- Dependency bị lỗi, fault type, scope và thời lượng.
- Operation class và workload mix.
- Breaker/bulkhead configuration.
- Thời điểm degraded mode bắt đầu và kết thúc.

### Isolation evidence

- Breaker state transition và số call bị chặn.
- Bulkhead active/pending/rejected.
- Thread/connection pool usage.
- Retry count và budget consumption.
- Queue depth, oldest age và overflow.
- Downstream request rate trong fault window.

### Continuity evidence

- Goodput và latency theo essential operation.
- Response status và degraded indicator.
- Database commit hoặc durable acceptance reference.
- Authentication/authorization result.
- Data invariant, duplicate count và tenant isolation.
- Critical path resource headroom.

### Recovery evidence

- Dependency health và half-open probe result.
- Backlog drain rate và completion count.
- Fallback age và cache freshness.
- Reconciliation report.
- Thời gian essential SLI trở lại mục tiêu.

Artifact cần tránh chứa token, secret hoặc payload nhạy cảm. Dùng correlation ID và dữ liệu test có thể tái tạo để liên kết bằng chứng giữa các service.

## 19. Những sai lầm thường gặp

- **Coi isolation là tắt mọi request:** optional path có thể cần dừng nhưng critical path độc lập vẫn phải phục vụ.
- **Dùng một pool cho mọi dependency:** một dependency chậm có thể chiếm hết worker.
- **Mở breaker nhưng không kiểm tra fallback:** request có thể fail fast nhưng nghiệp vụ vẫn không có kết quả đúng.
- **Dùng fallback stale vô thời hạn:** dữ liệu phụ có thể trở nên sai hoặc vi phạm policy.
- **Fail open cho identity:** giữ availability bằng cách cấp quyền không có căn cứ.
- **Đặt queue không giới hạn:** deferred work có thể làm cạn memory hoặc storage.
- **Retry không có budget:** outage chuyển thành retry storm.
- **Tăng pool size không giới hạn:** tải chỉ được đẩy sang database.
- **Chỉ đo health endpoint:** không chứng minh essential operation có goodput.
- **Chỉ đo tổng RPS:** retry và duplicate có thể làm throughput tăng giả.
- **Không test recovery:** dependency vừa phục hồi có thể bị dồn tải từ half-open probe và backlog.
- **Không reconcile deferred work:** notification hoặc event có thể bị mất/trùng sau khi hệ thống trở lại.

## 20. Checklist hoàn thành

- [ ] Đã phân loại essential, critical, degradable và deferred operation.
- [ ] Đã lập dependency map và xác định hard/soft dependency.
- [ ] Đã xác định blast radius mong muốn cho từng fault.
- [ ] Bulkhead tách tài nguyên giữa critical và optional workload.
- [ ] Timeout, retry budget và concurrency limit có giới hạn.
- [ ] Circuit breaker có threshold, half-open probe và fallback rõ ràng.
- [ ] Degraded mode giữ security, data integrity và tenant isolation.
- [ ] Đã inject fault vào từng dependency phụ trợ trong khi chạy critical workload.
- [ ] Essential goodput và latency được đo riêng.
- [ ] Queue/backlog có bound, priority và recovery plan.
- [ ] Không có cascading failure vượt blast radius.
- [ ] Đã kiểm tra deferred work và external side effect sau recovery.
- [ ] Bằng chứng liên kết fault timeline, isolation metric và business result.

Đối chiếu khả năng cô lập lỗi với dịch vụ thiết yếu còn hoạt động giúp xác nhận hệ thống vừa giới hạn được blast radius, vừa giữ đúng các chức năng quan trọng. Cần kiểm thử cả hai phía trong cùng một fault window: dependency bị lỗi phải được bảo vệ bằng bulkhead, timeout và circuit breaker; operation thiết yếu phải duy trì goodput, security và data invariant theo policy. Sau khi dependency phục hồi, deferred work và fallback cần được reconcile có kiểm soát trước khi kết thúc recovery.
