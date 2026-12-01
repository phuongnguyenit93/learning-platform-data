# Giới hạn lỗi lan truyền khi một tích hợp hoặc nhà cung cấp ngừng hoạt động

Một developer yêu cầu IDP cấp database mới. Workflow engine gọi cloud provider, nhưng API của nhà cung cấp bắt đầu trả 503. Worker retry liên tục; hàng đợi tăng nhanh; connection pool của workflow database bị chiếm bởi các request đang chờ; cuối cùng portal, service catalog và những workflow khác cũng phản hồi chậm. Trong khi đó, một lỗi ban đầu chỉ nằm ở tích hợp provisioning đã lan sang toàn bộ nền tảng.

Một tình huống khác xảy ra khi Git provider bị rate limit. Nếu mọi thao tác tạo service, đọc catalog, xem dashboard và deploy đều dùng chung một thread pool hoặc connection pool, các request không liên quan cũng có thể bị chặn. Một dependency hỏng không nhất thiết phải làm toàn bộ IDP ngừng hoạt động. Kiến trúc cần giới hạn **blast radius**, giữ tài nguyên cho những chức năng còn khỏe và trả trạng thái suy giảm có thể hiểu được.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn. IDP kết nối với Git, CI/CD, Kubernetes, cloud providers, identity, policy, secrets, databases, observability và nhiều dịch vụ nội bộ. Mỗi tích hợp là một ranh giới lỗi tiềm tàng. Bài học này trình bày cách phân loại dependency, đặt timeout và deadline, retry có giới hạn, circuit breaker, bulkhead, rate limit, admission control, queue buffering, fallback, tenant isolation, quan sát và diễn tập sự cố nhà cung cấp.

Các con số, ngưỡng và cấu hình trong bài là ví dụ thiết kế. Hãy hiệu chỉnh theo provider contract, traffic, latency baseline, quota, criticality và khả năng phục hồi của từng workflow. Không có một giá trị timeout, retry count hay circuit threshold phù hợp cho mọi tích hợp.

## 1. Failure containment là gì?

Failure containment là thiết kế để lỗi ở một thành phần hoặc dependency không lan rộng vượt quá phạm vi cần thiết. Mục tiêu không phải làm cho mọi dependency luôn khỏe, mà là để hệ thống **suy giảm có kiểm soát**, bảo vệ các chức năng độc lập và phục hồi mà không tạo thêm tải nguy hiểm.

Một thiết kế containment tốt cần:
- Phát hiện dependency đang chậm, lỗi hoặc trả dữ liệu không hợp lệ.
- Giới hạn thời gian mỗi request chờ dependency.
- Giới hạn số lần retry và tổng retry time.
- Cô lập concurrency, connection pool, worker và queue.
- Ngăn request mới làm quá tải dependency đang phục hồi.
- Dùng fallback khi có thể giữ đúng semantics và security.
- Thông báo rõ chức năng nào đang unavailable hoặc degraded.
- Giữ idempotency và state consistency khi thao tác bị gián đoạn.
- Gắn từng failure domain với owner, dashboard và runbook.

### 1.1. Availability của dependency không bằng availability của IDP

Một provider có thể ngừng hoạt động trong khi phần còn lại của IDP vẫn dùng được. Ví dụ:
- Cloud provider provisioning lỗi: developer vẫn xem catalog, đọc docs và mở dashboard.
- Git provider outage: service đã tạo vẫn có thể được quan sát; deployment mới có thể bị tạm dừng.
- Observability backend lỗi: workload đang chạy không nên bị chặn chỉ vì telemetry export.
- Identity provider lỗi: thao tác quản trị có thể bị giới hạn; workload có thể tiếp tục xác minh token hiện hành theo policy.
- Một region của Kubernetes lỗi: workflow ở region khác có thể tiếp tục nếu được cô lập.

Hãy đo và hiển thị trạng thái theo capability/dependency. Một badge tổng thể “IDP down” không cho biết người dùng còn làm được gì.

### 1.2. Containment khác với che giấu lỗi

Fallback không được biến lỗi thành thành công giả. Nếu database provisioning chưa hoàn tất, portal phải hiển thị QUEUED/DEGRADED/FAILED theo đúng state. Nếu catalog dùng snapshot cũ, cần hiển thị freshness. Nếu provider trả lỗi, không đánh dấu resource READY chỉ để tránh báo đỏ.

## 2. Lập dependency inventory và failure domains

Bắt đầu bằng cách liệt kê mọi dependency của từng journey và phân loại mức độ cần thiết.

| Dependency | Journey liên quan | Kiểu phụ thuộc | Failure có thể gây |
|---|---|---|---|
| Git provider | Create service, source update | Đồng bộ/async integration | Không tạo repo hoặc commit |
| CI runner/build service | Build, deploy | Async | Release không tạo được |
| Kubernetes API | Provision namespace, deploy, scale | Control-plane API | Không schedule/reconcile |
| Cloud provider API | Database, network, storage provisioning | Async provider call | Resource mới bị chậm/lỗi |
| Identity provider | Login, token exchange | Sync security dependency | Không xác thực actor mới |
| Policy engine | Authorization, admission | Sync decision | Request hợp lệ bị chặn |
| Secret manager/KMS | Issue/bind/rotate secrets | Sync/async security dependency | Credential không được cấp/rotate |
| Service catalog DB | Register/lookup service | Sync state dependency | Metadata không cập nhật |
| Message broker | Workflow dispatch/events | Async transport | Job backlog hoặc mất khả năng dispatch |
| Observability backend | Logs/metrics/traces query/export | Async hoặc query | Blind spot/dashboard degraded |
| DNS/certificate service | Service discovery/TLS | Runtime/change dependency | Kết nối mới/TLS có thể lỗi |
| Database platform | Runtime provisioning hoặc app dependency | Sync/async | Workflow hoặc workload bị ảnh hưởng |

### 2.1. Phân loại dependency theo criticality

- **Critical synchronous:** nằm trực tiếp trên request path và không thể hoàn tất nếu thiếu, ví dụ authorization cho thao tác nhạy cảm.
- **Critical asynchronous:** cần cho workflow outcome nhưng có thể queue, ví dụ cloud provisioning.
- **Optional:** tính năng bổ sung có thể tắt tạm, ví dụ recommendation hoặc analytics.
- **Recovery-critical:** cần để rollback, revoke credential hoặc khôi phục service.
- **Runtime-critical:** dependency của workload đang phục vụ; cần SLO và isolation riêng.
- **Control-only:** chỉ cần cho thao tác thay đổi, không nên nằm trên request path của workload hiện tại.

Một dependency có thể thuộc nhiều nhóm tùy journey. Git provider là critical với create-service nhưng không phải dependency của request payment runtime.

### 2.2. Xác định blast radius

Với mỗi dependency, ghi:
- Số service/tenant/region phụ thuộc.
- Pool/thread/worker nào được chia sẻ.
- Những journey nào bị chặn.
- Có fallback hay alternate provider không.
- Quota/rate limit dùng chung hay per tenant.
- Dependency có thể gây lỗi đồng thời cho nhiều region không.
- Owner và escalation path.
- Thời gian chịu đựng trước khi cache/credential/capacity cạn.

Không chỉ nhìn dependency graph tĩnh. Cần đánh dấu shared resource như HTTP client, connection pool, queue partition, DNS resolver và credential cache vì chúng thường là đường lan truyền ẩn.

## 3. Vẽ call graph và xác định ranh giới containment

Một journey tạo service có thể đi qua nhiều tích hợp:

~~~mermaid
flowchart LR
    U["Developer"] --> P["IDP Portal/API"]
    P --> I["Identity / Policy"]
    P --> C["Service Catalog"]
    P --> W["Workflow Orchestrator"]
    W --> Q["Durable Queue"]
    Q --> G["Git Provider"]
    Q --> K["Kubernetes / Cloud API"]
    Q --> S["Secret Manager"]
    W --> O["Observability Onboarding"]
    K --> R["Runtime Workload"]
    R --> D["Runtime Database / Queue"]
~~~

Mỗi mũi tên cần một contract:
- Timeout.
- Retry policy.
- Concurrency limit.
- Circuit breaker/fallback.
- Authentication and authorization.
- Idempotency/correlation.
- Metrics/tracing.
- Owner.

### 3.1. Không để dependency không liên quan dùng chung tài nguyên vô hạn

Nếu Git provider chậm và chiếm hết worker pool, provisioning database hoặc cleanup preview cũng bị chặn. Nếu catalog read và provider calls dùng cùng connection pool, một external outage có thể làm catalog read timeout dù database catalog vẫn khỏe.

Tách pool theo dependency và workload class; dùng bounded queue thay vì để request chờ không giới hạn.

### 3.2. Timeout phải theo toàn bộ call chain

Nếu portal có deadline 5 giây, nhưng mỗi tầng gọi dependency với timeout 10 giây và retry 3 lần, request vẫn có thể chờ rất lâu. Propagate deadline/cancellation context xuống các tầng; mỗi call chỉ được dùng phần budget còn lại.

## 4. Timeout, deadline và cancellation

Timeout giới hạn thời gian một operation chờ; deadline là thời điểm cuối cùng toàn journey cần hoàn tất; cancellation dừng công việc không còn hữu ích.

### 4.1. Đặt timeout theo dependency và operation

| Operation | Timeout minh họa | Lưu ý |
|---|---:|---|
| Catalog read | 300–800 ms | Cache/fallback nếu semantics cho phép |
| Policy decision | 100–500 ms | Fail behavior theo action/security |
| Git metadata API | 1–3 s | Retry có giới hạn nếu an toàn |
| Cloud provisioning API call | 5–15 s mỗi call | Workflow tổng thể có deadline dài hơn |
| Secret binding | 1–3 s | Không log payload/secret |
| Observability metadata lookup | 300–800 ms | Có thể degrade view |
| Runtime database query | Theo endpoint budget | Không dùng timeout IDP chung |
| Queue publish | Theo durability contract | Timeout không chứng minh message chưa được publish |

Các con số chỉ để minh họa cách phân tầng. Dựa trên percentile latency, provider timeout, client deadline và retry budget để chọn giá trị.

### 4.2. Deadline propagation

Ví dụ một API request có tổng budget 2 giây:
- Gateway dùng 100 ms.
- Auth/policy dùng tối đa 300 ms.
- Catalog read dùng tối đa 400 ms.
- Response serialization và network reserve 200 ms.
- Phần còn lại dành cho xử lý nội bộ.

Nếu policy call đã dùng 280 ms, catalog không được nhận timeout mới 400 ms vượt quá deadline tổng. Cần truyền deadline còn lại thay vì timeout độc lập không liên hệ.

### 4.3. Cancellation và side effects

Khi client disconnect hoặc deadline hết:
- Có thể hủy read-only request.
- Có thể hủy job chưa bắt đầu nếu contract cho phép.
- Không tự động hủy provider operation đã commit mà không biết side effect.
- Nếu provider call timeout, kết quả có thể UNKNOWN: provider đã thực hiện nhưng response bị mất.
- Reconcile trước khi retry create/delete.
- Persist cancellation intent và state transition.

Timeout không đồng nghĩa thao tác thất bại. Với side effect, cần idempotency key và lookup/reconciliation.

## 5. Retry có giới hạn

Retry giúp xử lý lỗi transient như connection reset, 429 có retry-after hoặc 503 tạm thời. Retry sai có thể làm outage nặng hơn.

### 5.1. Phân loại lỗi

| Lỗi | Retry? | Ghi chú |
|---|---|---|
| Connection reset | Có giới hạn | Chỉ khi operation an toàn hoặc idempotent |
| Timeout | Có điều kiện | Outcome có thể unknown sau side effect |
| HTTP 429 | Theo Retry-After/quota | Giảm concurrency |
| HTTP 502/503/504 | Có giới hạn | Backoff và circuit breaker |
| HTTP 400 invalid request | Không | Sửa input |
| HTTP 401/403 | Thường không retry ngay | Kiểm tra credential/permission; refresh có policy |
| Policy deny | Không | Đây là quyết định, không phải transient |
| Schema/version mismatch | Không retry mù quáng | Cần compatibility fix |
| Provider quota exhausted | Có thể chờ lâu/queue | Không retry liên tục |
| DNS temporary failure | Có giới hạn | Phân biệt NXDOMAIN và timeout |
| TLS certificate invalid | Không retry liên tục | Sửa trust/certificate |

### 5.2. Exponential backoff và jitter

Một mô hình:

\[
d_n = \min(d_{\max}, d_0 \times 2^n) + J
\]

Trong đó \(d_0\) là delay đầu, \(d_{\max}\) là giới hạn và \(J\) là jitter ngẫu nhiên trong phạm vi được chọn. Jitter tránh nhiều worker retry cùng thời điểm sau outage.

Nếu provider trả Retry-After, tôn trọng header trong giới hạn deadline/policy. Không retry nhanh hơn quota cho phép.

### 5.3. Retry budget

Giới hạn:
- Số attempts.
- Tổng thời gian retry.
- Số request retry trên mỗi tenant/provider.
- Tổng concurrency.
- Tỷ lệ retry so với request gốc.
- Maximum queue age/deadline.

Một request có 3 retries không nhất thiết tạo 3 logical jobs. Metrics phải phân biệt **operation_total** và **attempt_total**.

### 5.4. Không retry mọi lỗi

Retry invalid input, authorization deny hoặc schema incompatibility chỉ tăng tải và che nguyên nhân. Với timeout sau side effect, cần xác minh provider state trước khi thử lại. Nếu không thể xác định, chuyển NEEDS_ATTENTION để xử lý an toàn.

## 6. Circuit breaker

Circuit breaker ngăn hệ thống tiếp tục gọi dependency đang lỗi ở tốc độ gây hại.

Ba trạng thái phổ biến:
- **CLOSED:** call được phép; đo failure/slow-call rate.
- **OPEN:** call bị chặn nhanh; không tạo thêm tải lên dependency.
- **HALF_OPEN:** cho một số probe/call thử để xác minh dependency đã phục hồi.

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure/slow-call threshold exceeded
    OPEN --> HALF_OPEN: Cooldown expires
    HALF_OPEN --> CLOSED: Probe succeeds
    HALF_OPEN --> OPEN: Probe fails
~~~

### 6.1. Khi nào mở circuit?

Có thể dựa trên:
- Tỷ lệ lỗi trong rolling window.
- Số lượng tối thiểu request.
- Slow-call rate.
- Timeout rate.
- Dependency-specific signals.
- Provider health status có xác minh.

Không mở circuit chỉ vì một request lỗi ở traffic thấp. Dùng minimum sample và hysteresis để tránh flapping.

### 6.2. Circuit scope

Circuit nên được scope theo dependency và failure domain, ví dụ:
- Provider + region + operation class.
- Git API endpoint/tenant quota.
- Cloud provider account/region.
- Secret manager endpoint.

Một circuit toàn cục cho mọi operation có thể chặn quá rộng. Nếu provider chỉ lỗi API tạo database, không nhất thiết chặn API đọc metadata hoặc revoke credential.

### 6.3. Half-open probes

Chỉ cho phép số probe nhỏ, có rate limit. Nếu mọi worker cùng probe khi cooldown hết, có thể tạo traffic spike. Probe phải kiểm tra capability cụ thể và không tạo side effect ngoài ý muốn.

### 6.4. Circuit breaker không thay timeout/retry

- Timeout giới hạn thời gian chờ.
- Retry xử lý lỗi transient có điều kiện.
- Circuit breaker giảm call tới dependency đang unhealthy.
- Bulkhead cô lập tài nguyên.
- Rate limit điều khiển tốc độ.

Các cơ chế bổ sung nhau; không cơ chế nào thay thế tất cả.

## 7. Bulkhead: cô lập tài nguyên và concurrency

Bulkhead chia hệ thống thành các vùng tài nguyên độc lập để lỗi một dependency không chiếm hết năng lực của phần còn lại.

### 7.1. Các loại bulkhead

- Thread pool riêng theo dependency.
- HTTP connection pool riêng.
- Worker pool riêng theo job type.
- Queue/partition riêng cho critical và best-effort workloads.
- Per-tenant concurrency limit.
- Per-provider semaphore.
- CPU/memory/resource quota theo service.
- Database connection pool tách read/write hoặc workload class.

| Không có bulkhead | Có bulkhead |
|---|---|
| Git API chậm chiếm toàn bộ worker | Git worker pool có giới hạn |
| Cloud provisioning làm nghẽn cleanup | Pool riêng cho cleanup/recovery |
| Tenant lớn chiếm hết concurrency | Per-tenant fair share |
| Observability export làm cạn request threads | Async bounded exporter |
| Một provider làm cạn connection pool | Pool riêng cho từng provider |

### 7.2. Kích thước pool và queue

Pool quá nhỏ làm throughput thấp; pool quá lớn làm dependency bị quá tải và tăng memory/thread contention. Cần load test và đo:
- Active/idle connections.
- Queue wait.
- Rejected tasks.
- Pool saturation.
- Provider latency/error.
- Work per task và deadline.

Queue phải bounded. Queue vô hạn chỉ trì hoãn failure đến khi memory/disk cạn.

### 7.3. Isolation theo tenant

Một tenant gửi hàng nghìn provisioning requests không nên chặn tenant khác. Dùng quota, weighted fair queueing hoặc concurrency cap theo tenant. Đảm bảo fairness không làm emergency rollback/revocation bị xếp sau bulk onboarding.

## 8. Rate limiting, quotas và admission control

Rate limit bảo vệ provider và IDP trước traffic vượt năng lực hoặc quota.

### 8.1. Phân biệt rate limit và concurrency limit

- **Rate limit:** số request trong một khoảng thời gian.
- **Concurrency limit:** số operation đang chạy đồng thời.
- **Quota:** tổng lượng tài nguyên/operation được phép trong một kỳ.
- **Admission control:** quyết định nhận, queue hay reject công việc mới dựa trên capacity/deadline/policy.

Một provider có thể cho 100 request/giây nhưng chỉ xử lý 10 operation provisioning đồng thời. Chỉ rate limit có thể chưa đủ.

### 8.2. Token bucket minh họa

Token bucket có capacity \(B\), refill rate \(r\). Mỗi request tiêu thụ token; nếu không còn token, request được delay/reject theo policy. Dùng bucket theo provider, tenant và operation class khi cần.

~~~text
capacity = 100 tokens
refill = 20 tokens/second
request cost = 1 token
burst allowed = up to 100 requests
sustained rate = 20 requests/second
~~~

Giá trị minh họa. Khi provider có nhiều quota dimension, phải tuân theo quota thực tế thay vì chỉ một bucket đơn giản.

### 8.3. Admission decision

Khi capacity suy giảm:
- Accept và queue nếu deadline còn đủ.
- Reject sớm với retry guidance nếu không thể hoàn tất đúng hạn.
- Ưu tiên critical recovery actions theo policy.
- Giới hạn per-tenant share.
- Không nhận request mà không có durable state.
- Không báo accepted nếu queue publish/durable commit chưa thành công.

### 8.4. Không retry 429 ngay lập tức

429 thường báo quota/rate limit. Tôn trọng Retry-After, giảm concurrency, áp dụng jitter và có thể mở circuit cho operation cụ thể. Retry tức thời làm provider càng khó phục hồi.

## 9. Queue buffering và asynchronous isolation

Một queue bền vững giúp tách tốc độ nhận request khỏi tốc độ provider xử lý. Nhưng queue không làm provider khỏe hơn; nó chỉ hấp thụ burst trong giới hạn dung lượng và deadline.

### 9.1. Khi nào queue?

Phù hợp với:
- Provision database/network/storage.
- Tạo repository và pipeline.
- Deployment/promote.
- Cleanup resource.
- Catalog reconciliation.
- Scheduled scans và inventory sync.

Không queue mọi request đồng bộ cần kết quả ngay, ví dụ authorization quyết định cho một hành động nhạy cảm.

### 9.2. Queue contract

Cần quy định:
- Durable acknowledgement.
- Message schema/version.
- Idempotency key.
- Retry/backoff policy.
- Expiry/deadline.
- Ordering scope.
- Priority/fairness.
- DLQ and replay.
- Consumer ownership.
- Tenant isolation.
- Observability.

### 9.3. Queue age quan trọng hơn depth đơn lẻ

Theo dõi:
- Oldest message age.
- p95 queue wait.
- Arrival/completion rate.
- Retry count.
- Dead-letter count.
- Queue storage pressure.
- Deadline breach prediction.

Queue depth tăng trong một đợt onboarding có thể bình thường nếu worker bắt kịp. Oldest age vượt deadline là tín hiệu tác động trực tiếp.

### 9.4. Backpressure và recovery

Nếu provider phục hồi, không drain queue bằng toàn bộ worker cùng lúc. Ramp concurrency dần, tuân provider quota, ưu tiên workflow còn deadline và kiểm tra duplicate/partial side effects.

## 10. Fallback và degraded mode

Fallback cho phép một journey tiếp tục với khả năng giảm, nhưng chỉ khi dữ liệu hoặc action thay thế vẫn đúng semantics và security.

| Dependency lỗi | Fallback có thể dùng | Điều kiện/giới hạn |
|---|---|---|
| Catalog search | Read-only cache/snapshot | Hiển thị timestamp và freshness |
| Template registry | Cached immutable template version | Chỉ dùng version đã được xác minh |
| Git provider | Queue create/update workflow | Không báo repo đã tạo khi chưa có |
| Cloud provisioning | Durable queue + progress status | Deadline, quota và idempotency |
| Observability query | Cached dashboard hoặc alternate backend | Gắn trạng thái stale/partial |
| Policy engine | Signed policy bundle/cache | TTL, revocation và fail-safe rõ |
| Identity provider | Verify token/JWKS cache | Theo token expiry và revocation policy |
| Secret manager | Existing delivered credential | Không cấp secret mới từ cache cũ nếu không được phép |
| Recommendation service | Ẩn recommendations | Không ảnh hưởng core journey |
| Cost analytics | Hiển thị dữ liệu kỳ gần nhất | Nêu thời điểm cập nhật |

### 10.1. Fallback phải có semantics

Ví dụ catalog snapshot:
- Cho phép đọc service metadata trong phạm vi quyền đã xác minh.
- Không cho phép sửa owner hoặc lifecycle bằng snapshot cũ.
- Hiển thị thời điểm đồng bộ gần nhất.
- Nếu vượt max age, hiển thị STALE/UNKNOWN.
- Không dùng cache để mở rộng quyền tenant.

### 10.2. Fail open hay fail closed?

Quyết định phụ thuộc loại action:
- Public metadata read có thể dùng cache.
- Tenant data access cần giữ isolation.
- Payment/ledger write thường cần fail-safe theo business/security policy.
- Resource provisioning có thể queue hoặc reject.
- Credential revocation cần đường ưu tiên.
- Recommendation có thể tắt.

Không dùng một chiến lược fallback chung cho tất cả.

## 11. Provider adapter và contract boundary

Mỗi tích hợp provider nên có adapter để chuẩn hóa lỗi và hành vi.

### 11.1. Adapter responsibilities

- Authentication và credential lifecycle.
- Request/response schema mapping.
- Timeout và deadline propagation.
- Retryable/terminal error classification.
- Rate limit/quota handling.
- Idempotency/correlation.
- Circuit breaker và concurrency control.
- Provider operation polling.
- Normalized status/reason codes.
- Metrics, traces và audit.
- Version/compatibility management.

### 11.2. Normalized error taxonomy

| Normalized error | Ví dụ provider | Hành động |
|---|---|---|
| TRANSIENT_UNAVAILABLE | 502/503, temporary connection error | Bounded retry/backoff |
| RATE_LIMITED | 429, quota throttling | Retry-After, lower concurrency |
| DEADLINE_EXCEEDED | Call vượt timeout | Reconcile nếu side effect unknown |
| AUTHENTICATION_FAILED | Token/key invalid | Stop retry, rotate/fix credential |
| AUTHORIZATION_DENIED | Scope thiếu | Terminal/policy review |
| INVALID_REQUEST | 400/schema validation | Terminal, sửa payload |
| RESOURCE_CONFLICT | Already exists/version conflict | Read/reconcile then conditional action |
| RESOURCE_NOT_FOUND | 404 | Theo operation semantics |
| PROVIDER_OPERATION_PENDING | Async operation chưa terminal | Poll có backoff |
| UNKNOWN_OUTCOME | Connection lost after submit | Lookup by idempotency/correlation |
| CAPACITY_EXHAUSTED | Quota/region capacity | Queue/reject and alert |

Không để raw provider error string làm metric label. Giữ raw detail trong log có redaction và access controls.

### 11.3. Provider abstraction không được xóa khác biệt quan trọng

Một abstraction tốt chuẩn hóa common interface nhưng vẫn giữ provider-specific capabilities như quota dimension, async operation ID, conditional create, region semantics và Retry-After. Nếu abstraction che mất behavior cần thiết, retry/failover có thể không an toàn.

## 12. Idempotency, compensation và partial failure

Một provider call có thể hoàn tất dù client timeout. Đây là một trong những nguyên nhân phổ biến tạo duplicate resource.

### 12.1. Idempotency contract

Mỗi logical operation cần:
- Stable request ID.
- Idempotency key.
- Provider operation/resource ID.
- Desired state/version.
- Attempt history.
- Terminal outcome.
- Reconciliation query.

Retry phải dùng cùng key cho cùng logical operation. Không tạo key mới cho mỗi attempt.

### 12.2. Unknown outcome

Nếu POST create resource timeout:
1. Không lập tức gửi POST mới.
2. Query provider theo operation ID, tag hoặc deterministic name.
3. Kiểm tra owner/tenant/resource attributes.
4. Nếu resource đã tồn tại và khớp desired state, reconcile workflow.
5. Nếu không có, retry theo budget.
6. Nếu không thể xác minh, chuyển NEEDS_ATTENTION.

### 12.3. Compensation

Nếu repository đã tạo nhưng database provisioning thất bại, có thể:
- Giữ repository và cho developer retry resource step.
- Hoặc xóa repository nếu transaction contract yêu cầu rollback toàn bộ.
- Ghi audit và kiểm tra side effects.
- Không xóa resource đã được developer bắt đầu sử dụng.

Compensation là business decision; không phải mọi partial failure đều nên xóa tất cả.

## 13. Dependency health và circuit scope

Health check cần đo capability cụ thể và không gây thêm tải.

| Check | Mục tiêu | Cẩn trọng |
|---|---|---|
| Lightweight health endpoint | Process/provider endpoint reachable | Không chứng minh operation thành công |
| Synthetic read | Kiểm tra quyền và API read | Dùng identity/test data an toàn |
| Synthetic write | Kiểm tra create/update end-to-end | Có cleanup và quota |
| Latency/error telemetry | Phát hiện slow/failure trends | Cần sample đủ |
| Provider status feed | Biết incident provider | Không thay end-to-end evidence |
| Circuit state | Biết adapter đang open/half-open | Không coi open circuit là root cause |

### 13.1. Health per operation

Provider có thể:
- GET resource vẫn hoạt động.
- CREATE database bị rate limit.
- DELETE resource chậm.
- Secret rotation API bị lỗi.

Một health flag chung cho provider có thể quá thô. Theo dõi capability/operation class, region và account scope.

### 13.2. Probe không tạo outage

Không chạy synthetic create/delete liên tục trên production nếu có thể tạo chi phí hoặc ảnh hưởng tenant. Dùng sandbox hoặc probe có quota, TTL và cleanup xác minh.

## 14. Cô lập theo tenant, region và workload class

Một tenant lớn hoặc một region lỗi không nên ảnh hưởng mọi consumer.

### 14.1. Per-tenant isolation

- Rate limit/quota riêng.
- Concurrency cap.
- Fair queue scheduling.
- Storage partition hoặc logical namespace.
- Per-tenant circuit nếu quota riêng.
- Tenant-scoped credentials.
- Dashboard/alert theo cohort có bounded dimensions.

Tránh tenant noisy-neighbor chiếm worker pool hoặc provider quota chung.

### 14.2. Regional isolation

- Provider endpoint/region có circuit riêng.
- Queue partition hoặc routing theo region.
- Worker pools theo region.
- Không tự động failover sang region khác nếu quota/capacity chưa biết.
- Kiểm tra data residency và tenant constraints.
- Giữ region healthy hoạt động nếu dependency graph cho phép.

### 14.3. Workload priority

Có thể phân lớp:
- Emergency recovery/revocation.
- Production provisioning/deploy.
- Standard onboarding.
- Preview/noncritical cleanup.
- Analytics/best effort.

Priority phải có policy và fairness để tránh starvation. Cleanup security-critical không nên bị bỏ vô hạn chỉ vì onboarding có traffic cao.

## 15. Bulkhead cho control services và worker pools

Một kiến trúc worker có thể chia:
- worker-git: Git operations.
- worker-cloud: provisioning cloud resources.
- worker-k8s: Kubernetes operations.
- worker-secrets: secret/certificate actions.
- worker-cleanup: resource cleanup.
- worker-reconcile: drift and catalog sync.

Mỗi pool có concurrency, queue, timeout và provider quota riêng. Nếu Git provider lỗi, Git worker pool có thể mở circuit và backlog riêng; cloud worker vẫn xử lý database provisioning.

### 15.1. Shared database và connection pool

Ngay cả khi worker pool tách biệt, chúng có thể dùng chung workflow database. Hãy:
- Giới hạn connection theo workload class.
- Bảo vệ pool cho API/read path.
- Giảm transaction duration.
- Không giữ DB transaction trong lúc chờ provider HTTP call.
- Persist step state trước/sau external call.
- Dùng optimistic concurrency để giảm lock.
- Theo dõi connection wait và lock contention.

### 15.2. Queue partition và hot key

Một tenant/service có thể tạo hot partition. Dùng partition key phù hợp với ordering scope; không đưa toàn bộ traffic vào một partition chỉ vì dễ quản lý. Theo dõi lag per partition và rebalance effects.

## 16. Error propagation và user-facing status

IDP phải chuyển lỗi kỹ thuật thành trạng thái mà developer có thể hành động.

| Trạng thái nội bộ | Thông điệp user-facing gợi ý | Hành động |
|---|---|---|
| Provider rate limited | Nhà cung cấp đang giới hạn tốc độ; yêu cầu đang chờ | Hiển thị retry/progress, không yêu cầu submit lại |
| Provider unavailable | Tích hợp tạm thời không khả dụng | Queue nếu an toàn, hiển thị owner/status |
| Circuit open | Tạm dừng gọi dependency để tránh lỗi lặp | Thử lại sau thời gian được công bố |
| Quota exhausted | Đã chạm quota của resource/provider | Hướng dẫn quota request/owner |
| Credential invalid | Kết nối provider cần được sửa | Route tới integration owner |
| Unknown outcome | Chưa xác minh thao tác đã hoàn tất hay chưa | Đang đối soát; không submit duplicate |
| Partial success | Một số bước đã hoàn tất, một bước cần xử lý | Hiển thị step state và support path |
| Deadline exceeded | Tác vụ không hoàn tất đúng hạn | Cho xem runbook/status hoặc retry an toàn |

Không hiển thị raw provider stack trace, account IDs, secret details hoặc thông tin nhạy cảm. Cung cấp correlation ID để support tìm evidence.

### 16.1. Retry guidance cho người dùng

Không yêu cầu developer bấm Retry liên tục nếu workflow đã được queue hoặc outcome chưa rõ. Portal nên:
- Hiển thị request ID.
- Cho biết trạng thái hiện tại.
- Nêu lần cập nhật gần nhất.
- Phân biệt retry safe với resubmit new request.
- Cung cấp cancel nếu operation còn có thể hủy an toàn.
- Chỉ mở nút retry khi backend xác nhận điều kiện.

## 17. Observability cho failure containment

Đo cả symptom, mechanism và effect.

### 17.1. Metrics

~~~text
idp_dependency_requests_total{
  dependency,
  operation,
  region,
  outcome
}

idp_dependency_request_duration_seconds_bucket{
  dependency,
  operation,
  region,
  le
}

idp_dependency_retries_total{
  dependency,
  operation,
  reason
}

idp_circuit_state{
  dependency,
  operation,
  region
}

idp_bulkhead_active{
  dependency,
  worker_pool
}

idp_bulkhead_rejected_total{
  dependency,
  worker_pool,
  reason
}

idp_queue_oldest_age_seconds{
  dependency,
  job_type,
  region
}

idp_provider_rate_limited_total{
  provider,
  operation,
  region
}
~~~

Labels phải có cardinality hữu hạn. Không dùng request ID, raw URL, resource name hoặc provider error text.

### 17.2. Trace và correlation

Trace nên cho thấy:
- IDP API request.
- Workflow/job ID.
- Dependency call và timeout.
- Retry attempt.
- Circuit state.
- Queue wait.
- Provider operation ID (được bảo vệ).
- Reconciliation result.

Không ghi token/secret hoặc raw customer payload. Dùng correlation ID trong log/trace để nối operation; không dùng nó làm metric label.

### 17.3. SLI/SLO cho dependency và journey

Theo dõi:
- Dependency call success/latency.
- Circuit open duration.
- Retry amplification ratio.
- Bulkhead rejection.
- Queue age/deadline completion.
- End-to-end journey completion.
- Tenant/region impact.
- Recovery time sau provider outage.

Dependency SLO tốt không đảm bảo journey SLO tốt; ngược lại, journey có thể có fallback và tiếp tục đạt outcome dù dependency phụ bị lỗi. Giữ cả hai góc nhìn.

## 18. Alerting khi dependency suy giảm

| Alert | Trigger gợi ý | Owner |
|---|---|---|
| Provider fast failure | Timeout/5xx rate vượt ngưỡng | Provider integration owner |
| Provider rate limit | 429/Retry-After tăng kéo dài | Integration/capacity owner |
| Circuit open sustained | Circuit mở quá lâu | Dependency owner |
| Retry amplification | Attempts/request vượt budget | Workflow owner |
| Bulkhead saturation | Pool active + queue wait/rejection cao | Platform runtime owner |
| Queue deadline risk | Oldest age gần/vượt deadline | Journey owner |
| Fallback usage spike | Cache/degraded path tăng bất thường | Feature/dependency owner |
| Credential/auth failures | 401/403 integration errors | Identity/secrets owner |
| Regional isolation breach | Request từ region lỗi ảnh hưởng region khỏe | Platform network owner |
| Recovery backlog | Queue drain không bắt kịp | Incident commander/platform |

### 18.1. Page theo tác động và thời gian

Một vài lỗi provider đơn lẻ có thể chỉ cần ticket. Page khi:
- Critical journey SLO burn nhanh.
- Provider outage ảnh hưởng nhiều tenant/region.
- Recovery/rollback/revocation bị chặn.
- Queue deadline sắp vi phạm trên diện rộng.
- Circuit/bulkhead đang chặn chức năng quan trọng.
- Fallback sắp hết TTL hoặc cache/cert/credential sắp hết hạn.

### 18.2. Tránh alert storm

Deduplicate/group theo provider + operation + region; gắn related journeys. Một provider outage có thể tạo hàng nghìn job errors, nhưng cần một incident đại diện kèm affected count thay vì page từng job.

## 19. Runbook: nhà cung cấp ngừng hoạt động

1. Xác định provider, operation, region/account và thời điểm bắt đầu.
2. Xác nhận lỗi bằng telemetry và synthetic probe an toàn.
3. Xem provider status feed nhưng không dùng nó làm bằng chứng duy nhất.
4. Mở/duy trì circuit phù hợp với operation scope.
5. Giảm concurrency và tôn trọng Retry-After.
6. Dừng retry không an toàn; giữ durable workflow state.
7. Xác định jobs có unknown outcome hoặc partial side effects.
8. Hiển thị degraded status và affected journeys cho developer.
9. Ưu tiên recovery/revocation/cleanup theo policy.
10. Theo dõi queue age, deadline và provider quota.
11. Khi provider phục hồi, half-open probes và ramp traffic từ từ.
12. Reconcile unknown outcomes trước khi replay.
13. Drain queue theo rate limit và priority.
14. Xác minh resource/catalog state và journey SLO.
15. Đóng incident sau verification window và ghi post-incident actions.

## 20. Runbook: circuit breaker mở và backlog tăng

- Kiểm tra circuit scope: dependency/operation/region/tenant.
- Xác minh failure sample và minimum request count.
- Xem provider health, 429, latency và authentication errors.
- Kiểm tra pool/queue có bị exhaustion không.
- Không ép reset circuit liên tục.
- Xác định probe nhỏ và an toàn.
- Điều chỉnh retry/backoff nếu có retry amplification.
- Giảm hoặc pause admission nếu deadline không còn khả thi.
- Khi probe thành công, mở HALF_OPEN có kiểm soát.
- Ramp concurrency theo provider quota.
- Reconcile jobs có unknown outcome.
- Theo dõi oldest age và terminal completion.
- Ghi lại circuit transition và recovery duration.

Không reset circuit chỉ để dashboard xanh. Nếu dependency vẫn lỗi, việc reset có thể tạo thêm traffic và làm hỏng cả hệ thống.

## 21. Kiểm thử failure containment

Kiểm thử phải chứng minh dependency lỗi không chiếm hết tài nguyên và các journey độc lập vẫn hoạt động.

| Test | Fault injection | Kết quả mong đợi |
|---|---|---|
| Git provider 503 | Tạo service mới trong khi Git API lỗi | Git queue/circuit riêng; catalog read vẫn hoạt động |
| Cloud provider timeout | Provision database call timeout | Deadline và idempotency; không tạo duplicate |
| Provider 429 | Rate limit thấp | Retry-After, backoff, concurrency giảm |
| Policy engine latency | Tăng response delay | Request timeout theo budget; không giữ thread vô hạn |
| Secret manager outage | Ngắt secret API | Provisioning degraded; runtime hiện tại không bị block |
| Observability backend outage | Query/export unavailable | Request path vẫn phục vụ; telemetry loss được báo |
| Shared pool exhaustion | Làm Git calls chậm | Bulkhead bảo vệ cloud/cleanup pools |
| Tenant noisy neighbor | Một tenant gửi burst | Tenant khác vẫn có fair share |
| Queue burst | Tăng arrival rate | Bounded queue/admission; oldest age cảnh báo |
| Circuit open | Ép failure threshold | Calls fail fast trong đúng scope |
| Half-open recovery | Provider phục hồi | Probe nhỏ trước khi ramp |
| Retry storm | Worker cùng retry sau outage | Jitter và budget phân tán tải |
| DNS timeout | Giả lập resolver chậm | Timeout/circuit phù hợp; không block pool khác |
| TLS/auth failure | Cert/key không hợp lệ | Không retry vô hạn; alert đúng owner |
| Unknown provider outcome | Timeout sau create side effect | Lookup/reconcile trước retry |
| Partial workflow | Git thành công, cloud thất bại | State partial và resume/compensation đúng |
| Regional provider outage | Một region lỗi | Region khỏe tiếp tục nếu isolation cho phép |
| Provider recovery | Khôi phục sau backlog lớn | Controlled replay, không recovery storm |
| Fallback stale | Cache vượt TTL | UNKNOWN/STALE; không báo healthy giả |
| Critical recovery priority | Queue đầy, có rollback/revoke | Emergency lane còn capacity theo policy |
| DLQ replay | Replay message lỗi sau khi sửa | Approval, dedup và audit |
| Cancellation | User cancel khi provider call đang chạy | Không giả định side effect đã dừng; reconcile |

### 21.1. Tiêu chí pass

- Dependency lỗi được phát hiện trong thời gian mục tiêu.
- Calls không vượt deadline và retry budget.
- Pool/queue bounded, không làm cạn tài nguyên chung.
- Journey không liên quan vẫn đạt SLO.
- Side effects không bị nhân đôi.
- User-facing status trung thực.
- Alert tới đúng owner và runbook có thể thực hiện.
- Khi provider phục hồi, backlog drain không gây outage thứ hai.

### 21.2. Chaos testing có kiểm soát

Bắt đầu ở staging hoặc isolated tenant; đặt duration, blast radius, abort conditions và cleanup. Chỉ mở rộng khi đã hiểu kết quả và có phê duyệt phù hợp. Không gây outage provider production hoặc thao tác destructive trên tenant thật chỉ để tạo demo.

## 22. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Timeout quá dài | Thread/connection bị giữ, pool cạn | Deadline ngắn theo call chain |
| Retry không giới hạn | Retry storm và provider overload | Retry budget, backoff, jitter |
| Retry 4xx/permission errors | Tăng tải, che lỗi cấu hình | Error taxonomy |
| Circuit breaker toàn cục | Một operation lỗi chặn mọi capability | Scope theo dependency/operation/region |
| Không có bulkhead | Một provider chiếm hết worker | Pool/queue riêng |
| Queue vô hạn | Memory/disk cạn và latency không giới hạn | Bounded queue/admission |
| Chỉ rate limit, không concurrency limit | Quá nhiều operation đang chạy | Cả rate và concurrency control |
| 429 retry ngay | Vi phạm quota nhiều hơn | Retry-After và giảm concurrency |
| Fallback không có TTL | Dữ liệu cũ được coi là current | Freshness state và expiry |
| Fail-open mọi policy | Mất isolation/security | Per-action fail semantics |
| Timeout được coi là side effect chưa xảy ra | Tạo resource trùng | Unknown outcome reconciliation |
| Queue depth là alert duy nhất | False positives/negatives | Oldest age/deadline/service rate |
| Dùng pool chung cho mọi provider | Lỗi lan giữa dependency | Bulkhead theo integration |
| Provider status page là bằng chứng duy nhất | Bỏ sót tenant/region-specific issue | Synthetic + end-to-end telemetry |
| Replay toàn bộ backlog cùng lúc | Recovery storm | Ramp có giới hạn |
| Raw provider error làm metric label | Cardinality bùng nổ | Normalized reason codes |
| Không có owner/fallback routing | Alert không ai xử lý | Catalog ownership và fallback |
| Retry user-facing không idempotent | Submit trùng và side effect lặp | Stable idempotency key |
| Probe tạo resource production liên tục | Chi phí và side effect | Sandbox/TTL/cleanup |
| Không kiểm tra chức năng độc lập | Một lỗi provider làm outage toàn IDP | Failure containment E2E tests |

## 23. Checklist thiết kế containment cho từng tích hợp

Trước khi đưa một provider integration vào production, hãy xác nhận:

1. **Dependency owner:** team, on-call, escalation và support contract?
2. **Criticality:** journey nào phụ thuộc, operation nào critical/optional/recovery-critical?
3. **Failure domain:** provider, region, account, tenant, endpoint và quota scope?
4. **Timeout:** connect/read/operation timeout và propagated deadline?
5. **Cancellation:** khi client hết deadline, side effect được xử lý thế nào?
6. **Retry:** retryable/terminal errors, attempts, backoff, jitter, Retry-After?
7. **Idempotency:** logical operation key, provider operation ID và unknown outcome lookup?
8. **Circuit breaker:** scope, thresholds, minimum sample, cooldown và half-open probes?
9. **Bulkhead:** pool, queue, concurrency, connection và per-tenant limit?
10. **Rate limit:** request rate, concurrency, quota và admission behavior?
11. **Queue:** durability, age, expiry, priority, DLQ và replay?
12. **Fallback:** semantics, TTL, freshness, security và user-facing status?
13. **Provider adapter:** normalized errors, schema/version và capability differences?
14. **Observability:** request/attempt metrics, trace, circuit, pool, queue và journey SLI?
15. **Alerting:** symptom, diagnostic, severity, owner, fallback và runbook?
16. **Recovery:** half-open, ramp-up, reconciliation, replay và verification?
17. **Isolation:** tenant, region, workload class và shared resource boundaries?
18. **Testing:** timeout, 429, 5xx, partial side effect, retry storm, circuit và recovery?
19. **Security:** credentials, logs, tenant scope, emergency actions và audit?
20. **Developer experience:** thông báo trạng thái, ETA/age, safe retry và support path?

### Bài tập thực hành: cô lập sự cố cloud provider trong workflow provisioning

IDP phục vụ 40 đội phát triển và tích hợp:
- Git provider để tạo repository.
- Cloud provider để cấp PostgreSQL và object storage.
- Kubernetes API để tạo namespace và deploy.
- Secret manager để bind credentials.
- Service catalog để ghi owner/resource mapping.
- Message broker và workflow workers để thực thi bất đồng bộ.

Trong 20 phút, cloud provider trả 503/429 ở API tạo database. Git provider vẫn khỏe. Queue provisioning tăng; worker pool hiện tại dùng chung cho Git, cloud, cleanup và reconciliation. Một số cloud requests timeout sau khi provider đã tạo resource nhưng response không tới IDP. Đồng thời có một yêu cầu rollback production cần ưu tiên.

Hãy thiết kế:

**A — Dependency map:** phân loại từng provider theo journey, operation, region, tenant quota, failure domain và owner.

**B — Timeout/retry:** đặt deadline cho create database; phân biệt 503, 429, timeout, auth failure và unknown outcome; quy định backoff/jitter/Retry-After.

**C — Containment:** thiết kế circuit breaker theo cloud create operation, bulkhead worker pools, per-provider concurrency và tenant fairness.

**D — Admission/queue:** quyết định accept, queue hay reject request mới; đặt max queue age, priority, DLQ và recovery ramp.

**E — Idempotency/reconciliation:** xử lý database có thể đã tạo nhưng workflow chưa ghi resource ID; dùng correlation tags, provider lookup và safe compensation.

**F — Fallback:** giữ Git/catalog/observability capabilities hoạt động; hiển thị provisioning degraded; bảo vệ secret và policy semantics.

**G — Emergency lane:** bảo đảm rollback production không bị cloud provisioning backlog chiếm hết worker; nêu owner, authorization và audit.

**H — SLI/SLO:** chọn dependency availability/latency, provisioning completion/deadline, queue age, retry amplification và journey SLO.

**I — Runbook/testing:** lập ít nhất mười lăm test cho 503, 429, timeout-after-create, pool exhaustion, circuit open/half-open, tenant burst, queue deadline, DLQ replay, provider recovery và rollback priority.

Đầu ra cần có dependency inventory, call graph, timeout/retry contract, circuit/bulkhead policy, queue/admission rules, normalized error taxonomy, SLI/SLO, alert routing, runbook và test matrix. Đánh giá thành công khi **cloud provider có thể ngừng hoạt động mà không kéo theo Git, catalog, cleanup, observability và các journey độc lập; workflow bị ảnh hưởng có trạng thái rõ, không tạo tài nguyên trùng và phục hồi theo tốc độ provider cho phép**.

**Giới hạn lỗi lan truyền là một thuộc tính kiến trúc của IDP, không phải một thao tác chữa cháy sau khi provider outage.** Khi mỗi tích hợp có timeout, retry budget, circuit, bulkhead, rate limit, queue và fallback phù hợp; khi tenant và region được cô lập; và khi unknown side effects được reconcile trước khi replay, một dependency ngừng hoạt động có thể làm suy giảm đúng phạm vi liên quan mà không biến thành outage toàn nền tảng.

