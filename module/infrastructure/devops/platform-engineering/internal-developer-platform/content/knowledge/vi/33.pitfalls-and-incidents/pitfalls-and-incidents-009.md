# Một tích hợp chậm làm nghẽn toàn bộ hàng đợi công việc

Một Internal Developer Platform (IDP) nhận yêu cầu tạo service mới. Workflow cần tạo repository, cấp database, đăng ký secret, tạo Kubernetes namespace, triển khai workload và cấu hình observability. Trong một buổi sáng, API của cloud provider bắt đầu phản hồi chậm: thời gian tạo database tăng từ vài giây lên vài phút. Worker tiếp tục giữ slot trong lúc chờ provider, hàng đợi provisioning dài dần, retry được phát ra liên tục và các job tạo repository hoặc cập nhật catalog cũng phải chờ vì dùng chung worker pool. Developer nhìn thấy portal quay mãi, request mới không bắt đầu, cleanup preview bị trễ và queue age tăng trên nhiều capability.

Vấn đề không chỉ nằm ở provider chậm. Một dependency có latency cao đã chiếm tài nguyên thực thi dùng chung, tạo head-of-line blocking và làm mất khả năng xử lý các công việc độc lập. Khi retry cùng lúc, tải tăng thêm đúng vào dependency đang quá tải. Nếu không có deadline, concurrency limit, queue isolation và load shedding, một integration chậm có thể biến thành sự cố toàn nền tảng.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn. Nền tảng điều phối nhiều provider và capability khác nhau như Git, cloud, Kubernetes, secrets, CI/CD, catalog và observability. Bài học này giải thích cách một integration chậm gây nghẽn hàng đợi, cách nhận diện bottleneck, thiết kế queue và worker isolation, giới hạn concurrency/rate, đặt timeout/deadline, kiểm soát retry, circuit breaker, load shedding, fairness, dead-letter queue, hiển thị trạng thái cho developer và vận hành incident.

Các ngưỡng, cấu hình và sơ đồ trong bài là ví dụ thiết kế. Cần điều chỉnh theo provider quota, latency distribution, workflow deadline, mức criticality, worker capacity và SLO. Mục tiêu là giữ cho failure domain của một dependency không lan sang những capability độc lập, đồng thời không làm mất request hoặc tạo side effect trùng.

## 1. Vì sao một integration chậm có thể làm nghẽn toàn IDP

Một workflow IDP thường gọi nhiều hệ thống bên ngoài. Mỗi integration có latency, quota, timeout semantics và failure mode khác nhau:
- Git provider tạo repository hoặc branch.
- Cloud API cấp database, network hoặc object storage.
- Kubernetes API tạo namespace, deployment hoặc service.
- Secret manager cấp credential và cập nhật binding.
- CI/CD runner build và deploy artifact.
- Catalog/indexer cập nhật metadata.
- Observability backend tạo dashboard hoặc alert.

Nếu tất cả workflow dùng chung queue, worker pool, connection pool hoặc semaphore, một integration chậm có thể giữ các tài nguyên cần thiết cho những công việc khác.

### 1.1. Head-of-line blocking

Head-of-line blocking xảy ra khi công việc ở đầu hàng đợi hoặc đang giữ một tài nguyên dùng chung làm những công việc phía sau không thể tiến triển, dù chúng không phụ thuộc vào cùng integration.

Ví dụ:
1. Queue có 100 job.
2. 70 job đầu cần cloud API đang chậm.
3. Worker pool có 20 slot và mỗi worker giữ slot khi chờ cloud.
4. Job tạo repository hoặc cập nhật catalog nằm phía sau.
5. Những job độc lập không được xử lý vì không còn worker slot.

Một job chậm không nhất thiết làm toàn bộ hệ thống nghẽn. Nó trở thành sự cố diện rộng khi tài nguyên dùng chung không được phân vùng hoặc giới hạn.

### 1.2. Failure propagation

Một chuỗi thường gặp:

~~~mermaid
flowchart TD
    A["Cloud provider latency tăng"] --> B["Worker chờ lâu hơn"]
    B --> C["Worker slots bị chiếm"]
    C --> D["Queue age và backlog tăng"]
    D --> E["Workflow timeout"]
    E --> F["Retry tăng"]
    F --> G["Provider nhận thêm tải"]
    G --> A
    C --> H["Job độc lập không được chạy"]
    H --> I["Developer thấy nhiều capability bị chậm"]
~~~

Đây là feedback loop: latency làm backlog tăng; backlog và retry làm tải tăng; tải làm latency tăng thêm. Cần phá vòng lặp bằng isolation, bounded concurrency, deadlines và retry budgets.

### 1.3. Queue depth không đủ để kết luận sức khỏe

Queue depth chỉ cho biết số lượng message đang chờ tại một thời điểm. Nó không cho biết:
- Job cũ nhất đã chờ bao lâu.
- Job có đang được worker xử lý không.
- Worker đang bị block ở integration nào.
- Backlog có tăng hay đang drain.
- Có bao nhiêu job đã hết deadline.
- Job có thuộc tenant/capability critical không.

Một queue có 500 job nhưng drain nhanh có thể khỏe hơn queue chỉ có 30 job mà oldest age đã vượt deadline. Luôn xem queue age, enqueue-to-start latency, processing duration và throughput cùng nhau.

## 2. Hiểu queueing, capacity và saturation

Để thiết kế capacity, cần phân biệt arrival rate, service time, concurrency và throughput.

- **Arrival rate:** số job đến mỗi giây.
- **Service time:** thời gian worker cần để xử lý một job.
- **Concurrency:** số job đang được xử lý đồng thời.
- **Throughput:** số job hoàn tất mỗi giây.
- **Queue wait:** thời gian job chờ trước khi được worker nhận.
- **Utilization:** phần năng lực xử lý đang được sử dụng.

### 2.1. Little’s Law

Trong một hệ thống ổn định:

L = λ × W

Trong đó:
- L là số job trung bình trong hệ thống.
- λ là arrival rate trung bình.
- W là thời gian trung bình từ khi job vào đến khi rời hệ thống.

Ví dụ, nếu IDP nhận 5 job mỗi giây và một job ở trong hệ thống trung bình 20 giây, số job trung bình trong hệ thống xấp xỉ 100. Nếu latency tăng lên 60 giây mà arrival rate giữ nguyên, số job trung bình có thể tăng lên khoảng 300.

Đây là hệ quả của thời gian xử lý tăng, chưa tính retry hoặc tải mới do backlog tạo ra.

### 2.2. Concurrency không đồng nghĩa throughput

Nếu mỗi worker giữ một slot trong lúc chờ provider 60 giây, 10 worker chỉ có thể hoàn tất khoảng 10 job mỗi phút trong trường hợp mỗi job cần một lần gọi và không có overhead. Tăng worker lên 100 có thể tăng throughput, nhưng cũng có thể vượt provider quota và làm provider chậm hơn.

Không tăng concurrency chỉ dựa trên queue depth. Cần biết:
- Provider rate limit.
- Latency distribution.
- Connection limits.
- CPU/memory worker.
- Downstream database capacity.
- Retry amplification.
- Fairness giữa tenant/workload.

### 2.3. Queue stability

Một hệ thống không thể drain backlog nếu arrival rate dài hạn lớn hơn processing capacity. Khi utilization tiến gần 100%, queue wait có thể tăng rất nhanh do biến động latency và arrival bursts.

Capacity plan cần headroom cho:
- Burst traffic.
- Retry traffic.
- Provider latency variance.
- Worker restart/rebalance.
- Critical recovery jobs.
- Normal traffic trong lúc backlog được drain.

Không thiết kế hệ thống ở mức tải liên tục bằng đúng giới hạn lý thuyết.

## 3. Nhận diện bottleneck và blast radius

Trước khi thay đổi concurrency, xác định chính xác dependency nào đang làm worker giữ slot.

### 3.1. Các dấu hiệu

| Signal | Điều có thể xảy ra | Kiểm tra tiếp |
|---|---|---|
| Queue depth tăng | Arrival vượt throughput hoặc consumer dừng | Queue age, consumer lag |
| Oldest message age tăng | Job bị chờ lâu | Per-queue/per-tenant age |
| Worker utilization cao | Slot bị chiếm hoặc CPU bận | Thread/async task state |
| Provider latency tăng | Dependency chậm | p50/p95/p99, 429/5xx |
| Retry count tăng | Timeout/rate limit | Retry reason và attempt |
| Connection pool cạn | Request chờ connection | Pool wait, leak, max size |
| Các queue độc lập cùng chậm | Shared resource contention | Shared worker/semaphore/DB |
| DLQ tăng | Poison messages hoặc exhausted retries | Error class, payload version |
| Workflow deadline miss | End-to-end queue wait/processing vượt budget | Per-step timing |
| Cleanup backlog tăng | Cleanup dùng chung provider/worker | Priority, TTL, capacity |

### 3.2. Phân biệt provider latency với worker saturation

- Provider latency tăng, worker CPU thấp: worker có thể đang chờ network/provider.
- CPU tăng, provider latency ổn định: worker compute-bound hoặc serialization-bound.
- Queue wait tăng nhưng processing duration ổn định: consumer capacity hoặc scheduling bottleneck.
- Connection pool wait tăng: pool limit hoặc connection leak.
- Nhiều provider cùng chậm sau khi một queue tăng: có thể shared database, thread pool hoặc broker contention.
- Chỉ một tenant bị ảnh hưởng: có thể tenant quota hoặc noisy neighbor.

### 3.3. Xác định blast radius theo dependency graph

Một integration có thể được dùng bởi nhiều workflow. Lập dependency map:

~~~mermaid
flowchart LR
    A["Create service"] --> G["Git provider"]
    A --> C["Cloud API"]
    A --> S["Secret manager"]
    A --> K["Kubernetes"]
    B["Catalog update"] --> D["Catalog DB"]
    E["Deploy"] --> K
    E --> R["CI/CD"]
    F["Preview cleanup"] --> C
    F --> K
    H["Dashboard setup"] --> O["Observability"]
~~~

Nếu cloud API chậm, create-service và preview cleanup có thể bị ảnh hưởng; catalog read/update và Git-only tasks có thể vẫn hoạt động nếu được cô lập. Blast radius phải được mô tả theo capability, queue, tenant và provider.

## 4. Phân loại workload trước khi chia queue

Không phải mọi job đều có cùng priority, deadline hoặc failure semantics.

### 4.1. Workload classes

| Class | Ví dụ | Đặc tính |
|---|---|---|
| Interactive | Create service, request resource | User đang chờ feedback |
| Critical control | Revoke credential, emergency rollback | Cần ưu tiên và capacity dự phòng |
| Standard async | Dashboard setup, catalog enrichment | Có thể chờ trong budget |
| Cleanup | Delete preview, expire temporary resource | Có deadline nhưng cần safety |
| Bulk/background | Inventory scan, backfill, report | Có thể throttle |
| Recovery | Reconcile unknown outcome, replay approved job | Cần isolation và audit |

### 4.2. Priority không chỉ là số

Một job critical cần:
- Eligibility rule.
- Tenant/resource scope.
- Deadline.
- Retry budget.
- Reserved capacity hoặc priority queue.
- Audit.
- Fairness guardrail.

Nếu mọi request được đánh HIGH, priority không còn ý nghĩa. Không cho user tự đặt priority tùy ý.

### 4.3. Deadline theo business outcome

Ví dụ:
- Interactive request cần acknowledgement trong vài giây.
- Provisioning có thể hoàn tất trong vài phút.
- Cleanup preview có thể có TTL vài giờ.
- Bulk inventory có thể chạy trong maintenance window.
- Emergency revoke có deadline ngắn và capacity riêng.

Đặt deadline cho toàn workflow và cho từng step. Deadline step phải nhỏ hơn hoặc bằng budget còn lại của workflow.

## 5. Queue isolation và bulkhead pattern

Bulkhead chia hệ thống thành các vùng tài nguyên độc lập để một dependency chậm không chiếm hết capacity.

### 5.1. Chia queue theo dependency hoặc capability

Có thể tạo:
- queue-git
- queue-cloud-provision
- queue-kubernetes
- queue-secrets
- queue-catalog
- queue-observability
- queue-cleanup
- queue-recovery

Không nhất thiết mỗi provider có một broker riêng. Có thể dùng topic/partition/consumer group riêng, nhưng phải đảm bảo worker pool, semaphore và connection pool cũng được cô lập ở nơi cần thiết.

### 5.2. Shared queue với routing có kiểm soát

Nếu vẫn dùng một broker, dispatcher có thể route job sang bounded execution pools. Cần bảo đảm dispatcher không trở thành bottleneck duy nhất và job của một class không giữ slot xử lý của class khác.

### 5.3. Bulkhead theo tenant

Một tenant có thể gửi burst request lớn. Giới hạn:
- Per-tenant queued jobs.
- Per-tenant concurrent jobs.
- Per-tenant request rate.
- Per-tenant resource quota.
- Per-tenant retry budget.

Một tenant không được chiếm hết worker pool chung. Có thể dùng fair scheduling hoặc weighted share.

### 5.4. Bulkhead theo operation

Ngay cả trong cùng provider, operation khác nhau có thể có latency và quota khác nhau:
- Create database.
- Resize database.
- List resources.
- Delete resource.
- Read status.

Tách concurrency/rate limit theo operation nếu provider có quota khác nhau hoặc operation dài/nguy hiểm.

### 5.5. Cấu hình minh họa

~~~yaml
workerPools:
  git:
    concurrency: 20
    queue: idp.git
    maxQueuedPerTenant: 100
  cloudProvision:
    concurrency: 8
    queue: idp.cloud.provision
    maxQueuedPerTenant: 20
  kubernetes:
    concurrency: 12
    queue: idp.kubernetes
    maxQueuedPerTenant: 50
  catalog:
    concurrency: 16
    queue: idp.catalog
    maxQueuedPerTenant: 200
  cleanup:
    concurrency: 4
    queue: idp.cleanup
  recovery:
    concurrency: 4
    queue: idp.recovery
    reservedCapacity: true
~~~

Các con số chỉ minh họa. Concurrency cần được hiệu chỉnh theo quota provider, worker resource, latency và SLO. Reserved capacity không nên cho phép recovery traffic vượt quá giới hạn an toàn của provider.

## 6. Bounded concurrency và semaphore

Concurrency limit ngăn quá nhiều operation cùng lúc đi vào dependency.

### 6.1. Per-provider semaphore

Ví dụ:
- Cloud account A: tối đa 8 provisioning operations.
- Kubernetes cluster B: tối đa 12 mutations.
- Git organization C: tối đa 20 repository operations.
- Secret manager: tối đa 10 rotation/bind calls.

Giới hạn cần áp dụng trên tổng worker instances, không chỉ mỗi process. Nếu mỗi pod cho phép 8 calls và có 10 pod, tổng concurrency là 80.

### 6.2. Distributed limit

Có thể dùng:
- Centralized rate/concurrency coordinator.
- Provider adapter service với shared semaphore.
- Partition ownership theo account/region.
- Token lease có TTL và fencing.
- Provider-side quota enforcement.

Nếu distributed limiter unavailable, chọn fail-safe behavior theo operation. Không tự động mở unlimited concurrency.

### 6.3. Queue capacity và admission

Queue không nên tăng vô hạn. Đặt:
- Max queue depth hoặc bytes.
- Max oldest age.
- Max queued jobs per tenant.
- Max outstanding operations.
- Admission policy khi vượt ngưỡng.
- Retention/expiry.
- DLQ capacity và alert.

Khi capacity đầy, trả response rõ ràng như 429/503 hoặc accepted-with-delay nếu contract hỗ trợ. Không nhận request rồi âm thầm bỏ message.

## 7. Timeout, deadline và cancellation

Timeout giới hạn thời gian một lần chờ. Deadline giới hạn tổng thời gian cho operation. Cancellation biểu thị yêu cầu dừng, nhưng không đảm bảo side effect đã được hoàn tác.

### 7.1. Timeout theo dependency

Đặt timeout riêng cho:
- DNS/connect.
- TLS handshake.
- Connection pool acquisition.
- Request/response.
- Provider operation polling.
- Database transaction.
- Queue publish/ack.

Timeout quá ngắn tạo false failure; quá dài giữ slot và làm queue nghẽn. Dùng latency distribution và provider contract để chọn, không sao chép một con số cho mọi integration.

### 7.2. Deadline propagation

Khi workflow có deadline tổng, mỗi step nhận deadline còn lại. Ví dụ:
- Workflow budget: 10 phút.
- Queue wait đã dùng: 2 phút.
- Git step: 1 phút.
- Còn 7 phút cho cloud, secrets và deploy.

Nếu deadline đã hết, không bắt đầu một side effect mới trừ khi policy xác định operation cần tiếp tục để cleanup/reconcile. Truyền deadline qua headers/context và log correlation.

### 7.3. Cancellation semantics

- Trước dispatch: có thể cancel an toàn.
- Sau provider accept: cancellation có thể chỉ dừng polling; provider operation vẫn chạy.
- Sau resource create: cần compensation/cleanup riêng.
- Khi outcome UNKNOWN: reconcile trước khi tuyên bố cancelled.

UI cần phân biệt CANCEL_REQUESTED, CANCELLING và CANCELLED_VERIFIED.

## 8. Retry có giới hạn, backoff và jitter

Retry có thể khôi phục transient error, nhưng retry không kiểm soát tạo retry storm.

### 8.1. Phân loại lỗi trước retry

| Error class | Retry behavior |
|---|---|
| Network reset trước khi gửi request | Retry có giới hạn |
| Provider 429 | Tôn trọng Retry-After/quota |
| Provider 5xx transient | Backoff và jitter |
| Validation 4xx | Không retry tự động |
| Permission denied | Không retry cho đến khi quyền đổi |
| Quota exhausted | Chờ quota reset hoặc yêu cầu thay đổi |
| Timeout sau side effect có thể xảy ra | UNKNOWN, reconcile trước retry |
| Invalid/poison payload | DLQ/manual repair |
| Dependency circuit open | Không gửi request; schedule lại |

### 8.2. Exponential backoff

Một công thức phổ biến:

delay(n) = min(maxDelay, baseDelay × 2^n) + jitter

Jitter làm các worker không retry đồng loạt. Có thể dùng full jitter bằng cách chọn delay ngẫu nhiên trong khoảng từ 0 đến exponential cap.

### 8.3. Retry budget

Đặt giới hạn:
- Max attempts theo operation.
- Max retry duration.
- Per-tenant retry budget.
- Per-provider retry budget.
- Global retry ratio.
- Deadline.
- Circuit state.

Không retry vô hạn. Khi budget hết, chuyển sang FAILED_RETRY_EXHAUSTED hoặc NEEDS_ATTENTION tùy outcome certainty.

### 8.4. Idempotency

Retry cùng logical operation cần giữ idempotency key. Nếu provider không hỗ trợ idempotency native, adapter cần lookup/reconciliation bằng correlation tag hoặc deterministic resource identity. Timeout không chứng minh provider chưa tạo resource.

### 8.5. Retry amplification

Nếu 100 job timeout và mỗi job retry 5 lần, provider có thể nhận 500 request bổ sung. Khi provider đang quá tải, retry traffic có thể lớn hơn traffic gốc. Theo dõi retry-to-original ratio và giảm retry budget khi cần.

## 9. Circuit breaker

Circuit breaker ngăn gửi request liên tục tới dependency đang lỗi.

### 9.1. Các trạng thái

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure threshold reached
    OPEN --> HALF_OPEN: Cooldown elapsed
    HALF_OPEN --> CLOSED: Probe succeeds
    HALF_OPEN --> OPEN: Probe fails
~~~

- **CLOSED:** request được gửi bình thường trong concurrency/rate limit.
- **OPEN:** request mới bị chặn hoặc schedule lại mà không gọi provider.
- **HALF_OPEN:** chỉ cho một số probe giới hạn để xác minh recovery.

### 9.2. Circuit scope

Circuit có thể scope theo:
- Provider account/region.
- Endpoint/operation.
- Credential/tenant.
- Resource type.

Một provider API có thể có endpoint list healthy nhưng create degraded. Circuit toàn provider có thể chặn quá rộng; circuit quá nhỏ có thể tạo nhiều state khó vận hành. Chọn scope theo failure domain thực tế.

### 9.3. Những điều circuit breaker không làm

Circuit breaker:
- Không sửa backlog đã tích tụ.
- Không bảo đảm request đã gửi không có side effect.
- Không thay thế timeout.
- Không thay thế rate limit.
- Không nên OPEN chỉ vì một lỗi validation của user.
- Không nên đóng ngay sau một probe đơn lẻ nếu provider vẫn unstable.

## 10. Rate limiting và token bucket

Concurrency giới hạn số request đang chạy; rate limiting giới hạn số request trong một khoảng thời gian. Cần cả hai khi provider có quota.

### 10.1. Token bucket

Token được bổ sung theo tốc độ cố định đến một capacity. Mỗi request tiêu thụ token. Bucket cho phép burst có giới hạn nhưng không vượt sustained rate.

Ví dụ:
- Refill 5 token/giây.
- Capacity 20 token.
- Burst tối đa 20 calls.
- Sau burst, tốc độ trung bình bị giới hạn ở 5 calls/giây.

### 10.2. Multi-dimensional limits

Giới hạn có thể theo:
- Provider global.
- Account/project.
- Region.
- API endpoint.
- Operation type.
- Tenant.
- User/service principal.

Áp dụng giới hạn hẹp nhất có liên quan. Cần tránh một tenant chạm global provider quota và làm các tenant khác bị throttle.

### 10.3. Adaptive concurrency

Có thể giảm concurrency khi p95/p99 latency, 429 hoặc queue age tăng; tăng dần khi dependency ổn định. Thay đổi phải có min/max và hysteresis để tránh dao động. Không để adaptive controller tự tăng vượt quota hoặc không có guardrail.

## 11. Load shedding và admission control

Khi hệ thống gần quá tải, từ chối một phần tải có kiểm soát có thể bảo vệ capability quan trọng.

### 11.1. Admission control

Trước khi nhận request:
- Kiểm tra queue capacity.
- Kiểm tra tenant quota.
- Kiểm tra dependency circuit.
- Kiểm tra estimated deadline feasibility.
- Kiểm tra resource/provider capacity.
- Kiểm tra workflow concurrency.

Nếu không thể xử lý trong budget, trả response có thể retry sau hoặc yêu cầu user thử lại theo guidance rõ.

### 11.2. Load shedding

Ưu tiên giữ:
- Security/revocation actions.
- Critical recovery/reconciliation.
- User-facing operations có deadline ngắn và capacity còn.
- Existing workflow steps cần hoàn tất an toàn.

Có thể giảm hoặc tạm dừng:
- Bulk inventory.
- Dashboard refresh/rebuild không critical.
- Nonurgent preview creation.
- Background enrichment.
- Low-priority backfills.

Không shed cleanup/revocation một cách mù quáng; một số cleanup là safety-critical.

### 11.3. Degraded capability mode

Portal nên hiển thị capability cụ thể:
- Repository creation: AVAILABLE.
- Database provisioning: DEGRADED.
- Catalog read: AVAILABLE.
- Preview creation: PAUSED.
- Secret revocation: AVAILABLE.
- Bulk inventory: THROTTLED.

Không hiển thị một banner chung khiến developer nghĩ toàn bộ IDP ngừng hoạt động.

## 12. Fairness và priority scheduling

Queue có thể bị một tenant hoặc một loại job chiếm hết capacity.

### 12.1. Scheduling strategies

- FIFO: đơn giản nhưng không có fairness theo tenant.
- Priority queue: xử lý critical trước nhưng có thể starve low priority.
- Weighted fair queue: chia capacity theo trọng số.
- Round-robin theo tenant: đảm bảo mỗi tenant có lượt.
- Aging: tăng priority của job chờ lâu.
- Deadline-aware: ưu tiên job gần deadline nếu còn khả thi.

### 12.2. Tránh starvation

Nếu critical queue luôn có job, cleanup hoặc standard provisioning có thể không bao giờ chạy. Dùng reserved capacity, aging hoặc minimum service share. Giới hạn priority escalation để user không tự nâng mọi job thành critical.

### 12.3. Fairness không thay thế quota

Một tenant có thể nhận đúng share nhưng vẫn tạo quá nhiều resource so với quota. Cần kết hợp scheduling fairness với tenant resource quotas và admission control.

## 13. Dead-letter queue và poison messages

Một message có payload invalid, schema không tương thích hoặc gây lỗi lặp có thể được xử lý mãi và chiếm capacity.

### 13.1. DLQ policy

- Max delivery attempts.
- Error classification.
- Original message ID.
- First/last failure timestamp.
- Consumer/version.
- Correlation/workflow ID.
- Redacted payload reference.
- Failure reason code.
- Replay authorization.
- Retention.
- Owner.

Không copy secret/token vào DLQ payload hoặc log.

### 13.2. Poison message

Poison message có thể:
- Luôn fail validation.
- Trigger deterministic bug.
- Gây crash worker.
- Chứa schema version không hỗ trợ.
- Gây side effect lặp khi redelivery.

Cách xử lý:
1. Cách ly message.
2. Ghi failure evidence.
3. Xác định lỗi payload hay consumer.
4. Sửa/upgrade consumer hoặc payload migration.
5. Reprocess trong sandbox/canary.
6. Replay có giới hạn và audit.

### 13.3. DLQ không phải thùng rác

Theo dõi DLQ age, count, reason và owner. DLQ không được bỏ qua vô thời hạn; cần SLA xử lý, retention và escalation. Replay bulk từ DLQ cần admission/rate control như traffic mới.

## 14. Queue acknowledgement và delivery semantics

Hiểu ack contract để tránh mất job hoặc chạy lặp.

### 14.1. Persist-before-ack

Nếu worker ACK message trước khi persist workflow checkpoint, crash có thể làm mất job. Nếu persist side effect state rồi crash trước ACK, message có thể redeliver. Vì vậy consumer cần idempotency/inbox và transaction boundary phù hợp.

### 14.2. At-least-once

At-least-once delivery có thể gửi message nhiều lần. Consumer phải deduplicate theo event/operation identity và kiểm tra state version. Không giả định message đến đúng một lần.

### 14.3. Ordering

Ordering có thể được đảm bảo trong partition nhưng không nhất thiết giữa partitions hoặc consumers. Với workflow cùng resource, dùng key/sequence/version để tránh event cũ ghi đè state mới.

### 14.4. Visibility timeout/lease

Nếu processing lâu hơn visibility timeout, broker có thể redeliver khi worker cũ vẫn đang chạy. Cần:
- Extend lease/visibility theo heartbeat.
- Fencing token.
- Bounded processing time.
- Idempotency.
- Reconcile unknown side effects.

## 15. Backpressure xuyên suốt workflow

Backpressure làm producer chậm lại khi consumer hoặc dependency không thể xử lý thêm.

### 15.1. Nơi đặt backpressure

- API admission.
- Workflow scheduler.
- Queue producer.
- Consumer concurrency.
- Provider adapter.
- Connection pool.
- Per-tenant quota.
- Bulk job scheduler.

Nếu chỉ giới hạn consumer nhưng API vẫn nhận vô hạn, queue vẫn phình to. Nếu chỉ trả 429 ở API nhưng worker nội bộ retry liên tục, dependency vẫn quá tải.

### 15.2. Propagate capacity signal

Ví dụ:
- Provider adapter báo remaining quota thấp.
- Queue age vượt warning threshold.
- Worker pool saturated.
- Circuit breaker OPEN.
- Catalog database connection pool exhausted.

Scheduler dùng tín hiệu này để giảm admission hoặc defer job phù hợp. Không propagate một boolean “unhealthy” chung cho tất cả capability.

### 15.3. Backpressure và user experience

Khi từ chối hoặc defer:
- Giải thích capability đang bị giới hạn.
- Nêu retry-after nếu có.
- Giữ draft input.
- Trả operation/request ID nếu đã durable accept.
- Không yêu cầu resubmit khi operation đã được nhận.
- Nêu support path cho critical request.

## 16. Tách worker pool và connection pool

Queue isolation không đủ nếu mọi worker vẫn dùng cùng connection pool hoặc executor.

Kiểm tra:
- Thread pool.
- Async executor/event loop.
- HTTP connection pool.
- Database connection pool.
- DNS resolver capacity.
- CPU/memory.
- File descriptors.
- Rate limiter state store.
- Serialization/deserialization workers.

Một provider call chậm có thể giữ connection hoặc thread. Dùng async I/O có thể giải phóng thread nhưng vẫn tiêu thụ socket, memory và concurrency permit. Async không làm capacity vô hạn.

### 16.1. Avoid unbounded futures/tasks

Không tạo một future/task cho mỗi message trong backlog rồi giữ hết trong memory. Dùng bounded consumer fetch, semaphore và bounded internal queue.

### 16.2. Connection pool isolation

Có thể tách pool:
- Cloud provider.
- Git provider.
- Catalog database.
- Secret manager.
- Kubernetes API.

Một endpoint chậm không được giữ toàn bộ connection pool dùng chung. Cấu hình max connections, idle timeout, acquisition timeout và connection leak detection.

## 17. Priority cho recovery và cleanup

Khi backlog lớn, thứ tự xử lý có thể ảnh hưởng an toàn.

Ưu tiên theo policy:
1. Credential revocation/security containment.
2. Reconcile UNKNOWN side effects.
3. Critical rollback/mitigation.
4. Existing production workflow cần hoàn tất an toàn.
5. Standard provisioning/deployment.
6. Preview cleanup theo TTL/risk.
7. Noncritical enrichment/bulk jobs.

Đây chỉ là thứ tự ví dụ. Cleanup một resource đang hết TTL có thể critical; một deployment mới có thể cần defer. Priority phải xét business impact, data safety, deadline và dependency.

Không để recovery queue vượt quota provider và làm incident nặng thêm.

## 18. Observability cho queue và integration

Dashboard cần thể hiện cả queue, worker và dependency.

### 18.1. Queue metrics

- Queue depth.
- Oldest message age.
- Enqueue rate.
- Dequeue/start rate.
- Completion rate.
- Consumer lag.
- Retry count.
- DLQ count/age.
- Expired jobs.
- Queue wait latency p50/p95/p99.

### 18.2. Worker metrics

- Active workers.
- Busy/idle ratio.
- In-flight operations.
- Slot utilization.
- Processing duration.
- CPU/memory.
- Thread/event-loop saturation.
- Connection pool wait/usage.
- Lease expiration/redelivery.
- Per-tenant concurrency.

### 18.3. Dependency metrics

- Request rate.
- Latency p50/p95/p99.
- 429/5xx/timeout rate.
- Circuit state.
- Retry-after.
- Remaining quota nếu provider cung cấp.
- Connection errors.
- Operation polling duration.
- Provider status.

### 18.4. Workflow metrics

- End-to-end duration.
- Step duration.
- Deadline miss.
- Unknown outcomes.
- Partial success.
- Cancellation requested vs verified.
- Task success.
- User-visible status freshness.

### 18.5. Metric cardinality

Dùng bounded labels: provider class, operation type, queue, region group, priority, outcome, tenant tier. Không dùng service name, request ID, resource ID, email hoặc arbitrary error string làm metric label. Dùng trace/log correlation cho từng operation.

## 19. SLI/SLO và alerting

| SLI | Định nghĩa | Tín hiệu |
|---|---|---|
| Queue wait latency | Thời gian enqueue đến worker start | p95/p99 |
| Oldest message age | Tuổi message lâu nhất | Budget/deadline |
| Queue drain rate | Completion so với arrival | Backlog trend |
| Workflow completion | Tỷ lệ workflow đạt postconditions | Theo capability |
| Dependency latency | Provider response/operation time | p95/p99 |
| Retry amplification | Retry requests / original requests | Retry storm |
| DLQ rate | Message vào DLQ / total messages | Poison/failure |
| Deadline success | Workflow hoàn tất trong deadline | User experience |
| Isolation effectiveness | Queue độc lập có còn chậm theo provider lỗi không | Fault drill |
| Fairness | Service share theo tenant/class | Starvation/noisy neighbor |

### 19.1. Alert theo symptom và cause

- Queue age vượt deadline budget: page queue owner.
- Provider p99 và 429 tăng: page integration owner.
- Worker pool saturated nhưng provider latency bình thường: kiểm tra worker/runtime.
- Retry amplification tăng nhanh: giảm retry budget hoặc mở circuit.
- DLQ tăng theo một schema version: điều tra poison payload/consumer.
- Nhiều queue độc lập cùng tăng age: kiểm tra shared dependency.
- Một tenant vượt queue cap: throttle tenant và kiểm tra abuse/noisy neighbor.

Không page chỉ vì queue depth tăng trong một burst nếu age/throughput vẫn trong budget.

### 19.2. Dashboard theo capability

Dashboard nên cho thấy:
- Create service.
- Repository creation.
- Database provisioning.
- Kubernetes deployment.
- Secret binding.
- Catalog update.
- Cleanup.
- Recovery.

Một integration degraded cần được map tới capability bị ảnh hưởng, không chỉ một biểu đồ provider.

## 20. Async status và thông điệp cho developer

Developer cần biết request được nhận chưa, đang chờ gì và có nên làm gì.

| State | Thông điệp | Hành động user |
|---|---|---|
| ACCEPTED | Yêu cầu đã được ghi nhận | Theo dõi request ID |
| QUEUED | Đang chờ capacity của dịch vụ | Chờ; không gửi lại |
| THROTTLED | Tạm hoãn theo giới hạn provider | Thử lại sau thời gian được nêu nếu chưa accepted |
| RUNNING | Đang thực hiện bước hiện tại | Theo dõi |
| DEPENDENCY_DEGRADED | Tích hợp đang phản hồi chậm | Xem affected capability |
| RETRY_WAIT | Sẽ thử lại theo retry policy | Không resubmit |
| CIRCUIT_OPEN | Tạm dừng gọi dependency đang lỗi | Theo dõi hoặc dùng capability độc lập |
| UNKNOWN | Chưa xác minh kết quả side effect | Không tạo request mới |
| NEEDS_ATTENTION | Cần operator xử lý | Mở ticket/status details |
| SUCCEEDED | Hậu điều kiện đã được xác minh | Tiếp tục sử dụng |
| FAILED | Có bằng chứng lỗi terminal | Sửa nguyên nhân trước request mới |

### 20.1. Hiển thị queue wait trung thực

Có thể hiển thị estimated wait nếu có dữ liệu đủ tin cậy và nêu đó là ước tính. Nếu không có, hiển thị queue state và last updated time. Không hiển thị phần trăm tiến độ giả.

### 20.2. Không đổ lỗi cho developer

Thông báo nên giải thích:
- Capability nào bị ảnh hưởng.
- Dependency nào đang degraded ở mức phù hợp.
- Request đã accepted hay chưa.
- User có cần hành động không.
- Khi nào có update tiếp theo.
- Support owner/correlation ID.

Không tiết lộ provider credentials, account IDs hoặc internal stack trace.

## 21. Incident response khi integration chậm và queue backlog tăng

### Phase 1 — Triage

1. Xác định queue/capability bị ảnh hưởng.
2. So sánh queue age, arrival/completion rate và worker saturation.
3. Xác định provider latency, 429/5xx/timeout.
4. Kiểm tra shared worker/executor/connection pool.
5. Xác định tenant/resource scope và blast radius.
6. Mở incident và chỉ định incident commander.

### Phase 2 — Contain

1. Giới hạn admission cho workload bị ảnh hưởng.
2. Giảm concurrency theo provider quota.
3. Mở circuit breaker nếu failure threshold đạt.
4. Tạm dừng bulk/background jobs.
5. Giữ capacity cho security/recovery actions.
6. Cô lập queue/worker pool nếu còn shared contention.
7. Tránh bulk retry hoặc replay.

### Phase 3 — Stabilize

1. Xác nhận provider recovery signal.
2. Chạy probe giới hạn ở HALF_OPEN.
3. Tăng concurrency dần.
4. Drain backlog theo priority/fairness.
5. Tôn trọng Retry-After.
6. Theo dõi queue age và deadline miss.
7. Xử lý DLQ/poison messages riêng.

### Phase 4 — Reconcile and close

1. Tìm workflow UNKNOWN/partial.
2. Đối chiếu provider operations/resources.
3. Ngăn duplicate side effects.
4. Verify terminal postconditions.
5. Cập nhật developer status.
6. Xác nhận queue age và SLO phục hồi.
7. Ghi timeline, root cause và follow-up actions.

## 22. Runbook: một provider chậm làm queue tăng

1. Xác định provider, operation, account/region và capability.
2. So sánh latency p50/p95/p99, 429, 5xx và timeout.
3. Xem queue depth, oldest age, enqueue/start/complete rates.
4. Kiểm tra worker slots, connection pool và semaphore.
5. Xác định các queue khác có dùng chung tài nguyên không.
6. Bật/điều chỉnh circuit breaker theo policy.
7. Hạ concurrency và tôn trọng provider Retry-After.
8. Giới hạn admission cho workload phụ thuộc provider.
9. Giữ queue/capacity cho capability độc lập.
10. Tạm dừng bulk jobs và noncritical retries.
11. Kiểm tra UNKNOWN outcomes trước khi retry.
12. Khi provider hồi phục, chạy probe nhỏ.
13. Drain queue theo cohort/priority và fairness.
14. Theo dõi retry amplification, DLQ và deadline miss.
15. Verify workflow/resource postconditions.
16. Cập nhật status và thông báo incident closure.

## 23. Runbook: backlog sau khi dependency hồi phục

Không mở concurrency tối đa ngay khi provider trả lời thành công.

1. Xác nhận provider status ổn định qua nhiều probe.
2. Kiểm tra quota/rate-limit reset.
3. Xác định backlog theo queue, tenant, age và priority.
4. Loại job expired/superseded theo policy.
5. Reconcile operation outcome còn UNKNOWN.
6. Xử lý poison messages/DLQ riêng.
7. Chọn cohort canary.
8. Tăng worker concurrency theo từng bước.
9. Theo dõi provider p99/429 và queue completion rate.
10. Áp fairness để một tenant không chiếm capacity.
11. Giữ reserved slots cho recovery/critical tasks.
12. Dừng ramp nếu latency/429/queue age xấu đi.
13. Verify terminal state và side effects.
14. Chỉ mở normal admission khi backlog trong budget.

## 24. Kiểm thử resilience cho queue và integration

| Test | Kịch bản | Kết quả mong đợi |
|---|---|---|
| Slow provider | Latency tăng 10 lần | Queue riêng tăng, queue độc lập vẫn tiến triển |
| Provider 429 | Quota throttling | Tôn trọng Retry-After, không retry storm |
| Provider 5xx | Transient failures | Bounded backoff/jitter |
| Timeout-before-send | Request chưa tới provider | Retry cùng operation theo contract |
| Timeout-after-create | Side effect xảy ra, response mất | UNKNOWN rồi reconcile, không duplicate |
| Circuit open | Provider vượt failure threshold | Không gửi thêm call thường |
| Half-open probe | Dependency hồi phục một phần | Probe concurrency giới hạn |
| Worker saturation | Worker pool đầy | Admission/backpressure hoạt động |
| Shared executor | Cloud job giữ shared threads | Bulkhead ngăn Git/catalog queue bị block |
| Connection pool exhaustion | Provider connection bị giữ | Pool isolation/acquisition timeout |
| Queue capacity full | Queue đạt max | Request bị defer/reject rõ ràng |
| Noisy tenant | Một tenant gửi burst lớn | Tenant cap/fairness bảo vệ tenant khác |
| Priority starvation | Critical jobs liên tục | Aging/minimum share cho standard jobs |
| Poison message | Payload luôn fail | DLQ sau số lần hữu hạn |
| DLQ replay | Nhiều message được replay | Admission và rate control được áp dụng |
| Visibility timeout | Job lâu hơn lease | Heartbeat/fencing tránh concurrent duplicate |
| Worker crash after side effect | Crash trước checkpoint | Idempotency/reconciliation |
| Deadline expired | Job quá deadline trong queue | Không bắt đầu side effect không cần thiết |
| Cancellation race | Cancel khi provider đang chạy | State phản ánh cancel requested/verified |
| Retry budget exhausted | Transient failure kéo dài | NEEDS_ATTENTION/terminal theo contract |
| Rate limiter outage | Coordinator không truy cập được | Fail-safe limit, không mở unlimited |
| Recovery capacity | Incident cần revoke/reconcile | Reserved capacity hoạt động |
| Queue ordering | Event cũ tới sau | State version ngăn overwrite |
| Multi-region failover | Consumer cũ còn hoạt động | Fencing ngăn split brain |
| Recovery ramp | Backlog lớn sau provider recovery | Canary và gradual ramp không làm provider quá tải |

### 24.1. Test isolation effectiveness

Một test quan trọng:
1. Gửi nhiều job cloud vào cloud queue.
2. Làm cloud provider chậm có kiểm soát.
3. Đồng thời gửi Git repository, catalog read/update và secret metadata jobs.
4. Đo queue wait, completion và worker utilization từng pool.
5. Xác minh queue độc lập giữ SLO hoặc degradation được giới hạn trong dependency graph.
6. Kiểm tra shared database/executor không trở thành bottleneck thứ hai.

Nếu tất cả queue vẫn chậm, bulkhead chưa đủ; cần tìm shared dependency còn lại.

### 24.2. Kiểm thử fairness

- Tạo burst từ một tenant.
- Gửi request từ tenant khác với priority bình thường.
- Xác minh per-tenant cap và scheduler share.
- Để một queue priority cao có backlog liên tục.
- Kiểm tra aging/minimum service share.
- Xác minh tenant không thể tự nâng priority.

## 25. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Dùng một queue và worker pool cho mọi integration | Head-of-line blocking | Queue/worker bulkheads |
| Tăng concurrency khi provider chậm | Vượt quota, latency tăng | Bounded/adaptive concurrency |
| Queue không giới hạn | Memory/storage growth và backlog vô hạn | Admission và capacity limits |
| Chỉ theo dõi queue depth | Không thấy job bị chờ lâu | Queue age và wait latency |
| Timeout quá dài | Worker slots bị giữ | Per-dependency timeout/deadline |
| Timeout quá ngắn | False failures và retry | Calibrate theo latency/provider contract |
| Retry vô hạn | Retry storm | Retry budget/backoff/jitter |
| Retry sau timeout mù quáng | Duplicate resource | UNKNOWN + reconciliation |
| Circuit breaker scope quá rộng | Chặn capability khỏe | Per-operation/provider failure domain |
| Circuit breaker không có half-open | Không biết khi nào phục hồi | Probe giới hạn |
| Chỉ giới hạn concurrency mỗi pod | Tổng concurrency vượt quota | Distributed/global limit |
| Async được coi là vô hạn | Socket/memory vẫn cạn | Bounded tasks/connections |
| Không có tenant fairness | Noisy neighbor | Per-tenant caps/weighted scheduling |
| Priority không có aging | Job thường bị starvation | Aging/minimum share |
| DLQ không có owner | Message lỗi bị bỏ quên | DLQ SLA/owner/runbook |
| Replay DLQ toàn bộ | Quá tải lặp lại | Batch/rate/admission |
| ACK trước checkpoint | Mất công việc | Persist-before-ack |
| Visibility timeout không đủ | Hai worker cùng xử lý | Heartbeat/fencing/idempotency |
| Load shedding tùy tiện | Bỏ cleanup/revocation critical | Workload classification |
| Portal chỉ hiện spinner | User submit lại | Operation ID và async status |
| Không đo retry amplification | Không thấy tải tự tạo | Retry/original ratio |
| Mở worker tối đa ngay khi provider hồi phục | Recovery storm | Canary/ramp |
| Không có reserved recovery capacity | Không xử lý được revoke/reconcile | Dedicated recovery pool |
| Chỉ fault-test một dependency | Shared bottleneck bị bỏ sót | Test end-to-end isolation |

## 26. Checklist thiết kế và vận hành queue resilience

Trước khi đưa một integration vào IDP, hãy xác nhận:

1. **Dependency map:** workflow/capability nào gọi integration?
2. **Workload class:** interactive, critical, cleanup, bulk hay recovery?
3. **Queue isolation:** queue/topic/partition và worker pool có tách phù hợp?
4. **Bulkhead:** per-provider/account/region/operation limits?
5. **Tenant fairness:** queue cap, concurrency, rate và quota?
6. **Capacity:** arrival rate, service time, throughput và headroom?
7. **Admission:** queue capacity, overload response và deadline feasibility?
8. **Timeout:** connect/request/poll/connection acquisition timeout?
9. **Deadline:** budget được propagate qua workflow steps?
10. **Cancellation:** phân biệt request cancel với side effect cancelled?
11. **Retry:** error classification, max attempts, duration, budget, backoff/jitter?
12. **Idempotency:** stable key và reconciliation cho unknown outcome?
13. **Circuit breaker:** scope, threshold, OPEN/HALF_OPEN và probe?
14. **Rate limiting:** token bucket/provider quota và distributed enforcement?
15. **Load shedding:** ưu tiên security/recovery và defer workload phù hợp?
16. **Fairness:** tránh starvation/noisy neighbor?
17. **DLQ:** poison handling, owner, retention và replay controls?
18. **Ack/lease:** persist-before-ack, visibility timeout, heartbeat/fencing?
19. **Shared resources:** executor, connection pool, DB và event loop có bulkhead?
20. **Observability:** queue age, worker saturation, provider latency, retry, DLQ?
21. **Developer UX:** ACCEPTED/QUEUED/UNKNOWN/DEGRADED và next action?
22. **Incident runbook:** contain, stabilize, drain, reconcile và close?
23. **Resilience tests:** slow provider, 429, timeout-after-side-effect, noisy tenant?
24. **Recovery:** backlog ramp và reserved capacity đã diễn tập?

### Bài tập thực hành: cloud provider chậm làm nghẽn provisioning queue

Một IDP phục vụ 40 đội phát triển với workflow tạo service gồm:
- Tạo repository qua Git provider.
- Provision PostgreSQL qua cloud API.
- Bind credential qua secret manager.
- Deploy workload lên Kubernetes.
- Cập nhật service catalog và observability.

Một sáng, cloud API p95 tăng từ 2 giây lên 90 giây, 429 tăng mạnh và một phần request timeout sau khi provider có thể đã tạo database. Queue provisioning tăng từ 50 lên 8.000 job trong 15 phút. Worker pool có 40 slot, trong đó 35 slot đang chờ cloud API. Queue catalog và Git cũng chậm do dùng chung executor. Retry rate tăng 6 lần. Một số developer nhấn Submit nhiều lần vì portal chỉ hiển thị spinner. Preview cleanup và credential revocation cũng đang chờ trong cùng worker pool.

Hãy thiết kế:

**A — Diagnosis:** xác định queue age, arrival/completion rate, worker saturation, provider p95/p99/429, connection pool và shared executor bottleneck.

**B — Blast radius:** lập dependency graph và phân loại capability/tenant/workload bị ảnh hưởng.

**C — Isolation:** thiết kế queue/worker pools cho Git, cloud provisioning, Kubernetes, secrets, catalog, cleanup và recovery; xác định shared resource cần tách.

**D — Capacity:** đặt bounded concurrency theo provider/account/region/operation, per-tenant cap, queue capacity và reserved recovery slots.

**E — Timeout/deadline:** chọn timeout cho connect/request/poll, propagate workflow deadline và quy định cancellation semantics.

**F — Retry/circuit:** phân loại lỗi, retry budget, exponential backoff/jitter, Retry-After, circuit breaker thresholds và half-open probes.

**G — Admission/load shedding:** quyết định job nào reject/defer, job nào ưu tiên, cách giữ security/recovery và cleanup critical.

**H — Fairness/DLQ:** thiết kế weighted scheduling/aging, poison message handling, DLQ owner và replay policy.

**I — Developer UX/observability:** định nghĩa async states, thông điệp không resubmit, queue/dependency dashboards, alerts và SLI.

**J — Incident/test:** viết runbook contain/stabilize/drain/reconcile và ít nhất 20 fault-injection tests cho slow provider, 429, timeout-after-create, worker crash, shared executor, noisy tenant, starvation, circuit, DLQ và recovery ramp.

Đầu ra cần có dependency map, queue topology, worker/concurrency matrix, timeout/deadline policy, retry/circuit/rate-limit configuration, load-shedding policy, fairness model, DLQ contract, dashboard/alert specification, incident runbook và resilience test matrix. Đánh giá thành công khi cloud provider vẫn có thể chậm nhưng **Git/catalog và capability độc lập tiếp tục tiến triển, security/recovery actions còn capacity, backlog không tăng vô hạn, retry không khuếch đại tải và không tạo database trùng**.

**Một integration chậm chỉ nên làm chậm những workflow thực sự phụ thuộc vào nó.** Khi IDP dùng queue isolation, bounded concurrency, deadline, retry budget, circuit breaker, admission control, fairness và observability theo capability, nền tảng có thể hấp thụ sự cố dependency mà không biến một điểm nghẽn cục bộ thành outage toàn hệ thống.

