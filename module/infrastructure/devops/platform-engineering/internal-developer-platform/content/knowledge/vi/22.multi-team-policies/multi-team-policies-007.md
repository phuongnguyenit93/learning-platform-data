# Ngăn một nhóm gây cạn tài nguyên hoặc làm gián đoạn nhóm khác

## 1. Bài toán noisy neighbor trong Internal Developer Platform

**Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp các nhóm lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những **lộ trình chuẩn (golden paths)**. Một IDP thường dùng chung nhiều thành phần: API gateway, service catalog, policy engine, workflow workers, build runners, Kubernetes clusters, database platforms, artifact registries, observability backends và cloud accounts.

Dùng chung giúp giảm chi phí và tăng tốc độ cung cấp năng lực. Tuy nhiên, nếu một tenant hoặc team có thể tiêu thụ tài nguyên không giới hạn, họ có thể làm chậm hoặc ngăn nhóm khác sử dụng cùng nền tảng. Đây là vấn đề **noisy neighbor**.

Hãy hình dung một buổi sáng có ba nhóm cùng triển khai:

- Team checkout chạy một đợt load test, tạo hàng trăm preview environments và tăng số lượng database.
- Team fulfillment cần phát hành bản sửa lỗi production.
- Team analytics chạy một pipeline lớn để nạp dữ liệu.

Nếu mọi request dùng chung một queue, cùng một worker pool và cùng provider account mà không có giới hạn, checkout có thể chiếm hết worker slots; analytics có thể làm đầy storage hoặc băng thông; fulfillment phải chờ dù deployment của họ có mức độ khẩn cấp cao hơn. Một nhóm không cần có ý định xấu để gây ra sự cố này: retry storm, vòng lặp CI, cấu hình sai hoặc workload tăng đột biến cũng đủ tạo ra hiệu ứng tương tự.

Bài **“Ngăn một nhóm gây cạn tài nguyên hoặc làm gián đoạn nhóm khác”** thuộc chương **Chính sách đa nhóm** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Bài học xem isolation và fairness như yêu cầu kiến trúc xuyên suốt control plane, workflow, compute, storage, network, provider APIs và vận hành.

Sau bài học, người đọc có thể:

1. Nhận diện noisy neighbor trong control plane và data plane.
2. Phân biệt quota, rate limit, concurrency limit, capacity reservation và fair scheduling.
3. Thiết kế quota đa cấp theo organization, product, team, service và environment.
4. Chọn cơ chế admission control, queue isolation, weighted fair share, backpressure và bulkheads.
5. Giới hạn tác động của một tenant trên Kubernetes, CI runners, workflow workers, databases, storage và cloud APIs.
6. Thiết kế priority/preemption mà không làm mất fairness hoặc phá workload đang chạy.
7. Đo saturation, queue delay, throttling, starvation và tenant-level SLO.
8. Kiểm thử cạnh tranh tài nguyên, retry storms, dependency outages và phục hồi sau sự cố.

> **Nguyên tắc:** Mỗi tenant phải có một miền sử dụng tài nguyên và một mức dịch vụ được xác định; một tenant có thể tăng tốc trong phần capacity được phép, nhưng không được chiếm toàn bộ năng lực dùng chung hoặc làm suy giảm những tenant khác vượt ngưỡng đã cam kết.

## 2. Noisy neighbor xuất hiện ở đâu?

Không chỉ CPU hay RAM mới gây tranh chấp. Một IDP có nhiều tài nguyên hữu hạn, và một thành phần có thể trở thành điểm nghẽn dù compute vẫn còn.

| Tài nguyên | Hành vi gây nhiễu | Ảnh hưởng tới tenant khác |
| --- | --- | --- |
| API request capacity | Một client retry hoặc poll liên tục | API latency tăng, request hợp lệ bị throttling |
| Workflow worker slots | Một team tạo nhiều provisioning jobs | Deployment hoặc resource requests khác nằm queue |
| Build runners | Pipeline dài giữ runner lâu | CI feedback và release chậm |
| Kubernetes CPU/memory | Pod burst hoặc memory leak | CPU throttling, eviction, node pressure |
| Pod count/IP addresses | Tạo quá nhiều preview workloads | Không thể schedule pod mới hoặc cấp IP |
| Storage/IOPS | Một DB hoặc pipeline đọc ghi quá lớn | Latency tăng, volume/provider throttling |
| Network bandwidth | Egress, artifact transfer hoặc replication lớn | Throughput giảm, packet loss hoặc cost tăng |
| Database connections | Một service mở connection không giới hạn | Connection pool cạn, tenant khác timeout |
| Cloud provider API quota | Nhiều workers cùng gọi provider | HTTP 429, operation chậm trên account dùng chung |
| Queue partitions/visibility | Một tenant phát message dồn dập | Consumer lag, message age tăng |
| Catalog/search backend | Một tenant truy vấn lớn hoặc scan rộng | Search chậm, portal khó dùng |
| Observability ingestion | Log/trace volume tăng bất thường | Ingestion delay, dropped telemetry, cost tăng |
| Secrets/KMS API | Rotation hoặc bootstrap storm | Provisioning và workload startup bị chậm |
| IP, load balancer, DNS quotas | Tạo nhiều endpoint cùng lúc | Không thể tạo endpoint cho service khác |
| Human on-call capacity | Alert noise từ một tenant | Sự cố quan trọng của tenant khác bị bỏ sót |

### 2.1. Control plane và data plane

**Control plane** điều phối request, policy, scheduling, provisioning và trạng thái. Ví dụ API gateway, catalog, workflow engine, controllers và deployment orchestrator.

**Data plane** xử lý traffic hoặc workload thực tế: application pods, database queries, object storage, Kafka topics, network flows và build artifacts.

Một tenant có thể làm cạn control plane mà không sử dụng nhiều CPU data plane: ví dụ tạo hàng nghìn operation nhỏ, poll status liên tục hoặc khiến controller reconcile không ngừng. Ngược lại, một workload data plane có thể dùng hết IOPS nhưng control plane vẫn khỏe.

Vì vậy cần quan sát cả hai miền, với quota và isolation ở các lớp thích hợp.

### 2.2. Tranh chấp trực tiếp và tranh chấp gián tiếp

- **Trực tiếp:** hai tenant cùng dùng một CPU pool, queue hoặc API quota.
- **Gián tiếp:** workload của tenant A làm tăng garbage collection, lock contention, cache eviction hoặc retry ở shared service, khiến tenant B chậm.
- **Theo chuỗi phụ thuộc:** một tenant làm cạn KMS/provider API, dẫn tới workflow workers chờ và giữ slot, sau đó queue chung bị nghẽn.
- **Theo con người:** alert noise hoặc incident workload chiếm thời gian đội platform, kéo dài xử lý sự cố của tenant khác.

Một quota chỉ trên tài nguyên cuối cùng có thể bỏ sót những tác động lan truyền này.

## 3. Fairness không đồng nghĩa chia đều

Nếu ba team cùng chia một pool 100 worker slots, chia đều 33/33/34 có thể dễ hiểu nhưng không phải lúc nào cũng công bằng. Team có workload nền lớn, team có burst ngắn và team chạy production remediation có nhu cầu khác nhau.

**Fairness** cần phản ánh hợp đồng dịch vụ và mức độ ưu tiên được tổ chức chấp thuận, không đơn thuần là mỗi tenant có số tài nguyên bằng nhau.

### 3.1. Các khái niệm cần phân biệt

| Cơ chế | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| Quota | Tenant được sở hữu/sử dụng tối đa bao nhiêu? | Team có tối đa 10 preview active |
| Rate limit | Trong một khoảng thời gian được tạo bao nhiêu request? | 30 create requests/phút |
| Concurrency limit | Có bao nhiêu operation chạy đồng thời? | Tối đa 4 provisioning jobs |
| Reservation | Capacity nào đã được giữ trước cho một tenant? | 20 worker slots dành cho critical releases |
| Fair share | Khi nhiều tenant cạnh tranh, chia capacity khả dụng thế nào? | Weighted share theo tier |
| Priority | Workload nào được phục vụ trước khi capacity thiếu? | Production incident cao hơn preview build |
| Backpressure | Khi hệ thống gần bão hòa, làm sao giảm đầu vào? | Trả 429/Retry-After hoặc queue |
| Bulkhead | Làm sao ngăn lỗi một miền lan sang miền khác? | Worker pool riêng cho production |
| Burst allowance | Tenant được dùng tạm thời vượt mức nền đến đâu? | Token bucket cho spike ngắn |
| Circuit breaker | Khi dependency lỗi, làm sao ngừng gọi gây thêm tải? | Tạm ngừng provider calls khi 5xx tăng |

Một hệ thống thường cần kết hợp nhiều cơ chế. Quota không thay rate limit; rate limit không ngăn một operation dài giữ worker slot; priority không tạo thêm capacity.

### 3.2. Fairness theo trọng số

Giả sử pool worker có 100 slots và các tenants được phân bổ trọng số:

- checkout: 5
- fulfillment: 3
- analytics: 2

Trong giai đoạn tất cả đều có backlog, weighted fair share có thể hướng tới 50/30/20 slots. Nếu analytics không dùng hết phần của mình, capacity nhàn rỗi có thể được mượn tạm thời, miễn là tenant khác vẫn giữ được minimum reservation hoặc reclaim rule.

Trọng số là **chính sách phân phối**, không phải bảo đảm tenant luôn được chính xác tỷ lệ đó trong mọi thời điểm. Cần xác định min guarantee, max cap, burst và preemption semantics.

### 3.3. Fairness cần được đánh giá theo thời gian

Một team có thể nhận ít worker slots trong 5 phút nhưng nhiều hơn trong 1 giờ. Nếu một workload liên tục chiếm phần capacity mượn được, tenant khác có thể bị starvation dài hạn. Metrics nên đo **queue wait, service share và starvation windows** theo từng tenant, không chỉ CPU average toàn cluster.

## 4. Xây dựng resource model và tenant attribution

Muốn áp quota/fairness, nền tảng phải biết ai sở hữu resource hoặc operation, và chi phí/usage được ghi cho tenant nào.

### 4.1. Tenant context phải được xác minh

Mỗi operation cần một context có nguồn tin cậy:

- Organization ID.
- Product tenant ID.
- Team ID.
- Service ID.
- Environment.
- Capability/resource class.
- Action và requested profile.
- Actor/workload identity.
- Resource logical ID và provider binding.

Không tin tenantId do frontend tự gửi. Backend phải xác minh quan hệ principal → team → service → tenant từ authority phù hợp. CI bot phải được gắn repo/environment grants rõ ràng.

### 4.2. Gắn ownership ngay khi tạo

Mỗi resource nên có immutable logical identity và metadata owner. Ví dụ:

~~~json
{
  "logicalResourceId": "tnt-checkout/checkout-api/staging/postgres",
  "tenantId": "tnt-checkout",
  "teamId": "team-checkout-backend",
  "serviceId": "checkout/checkout-api",
  "environment": "staging",
  "resourceClass": "managed-postgres",
  "costCenterId": "cc-checkout",
  "createdByOperationId": "op-710"
}
~~~

Metadata là ví dụ. Các labels ở provider cần được áp và xác minh; catalog projection không phải nguồn duy nhất chứng minh ownership. Nếu provider resource không có owner tags, cần registry mapping đáng tin cậy và quy trình reconciliation.

### 4.3. Resource không rõ owner là rủi ro

Nếu một resource được tạo thủ công và không có tenant binding, đừng tự gán vào tenant dựa trên tên hoặc người cuối cùng sửa. Đưa vào inventory/unowned state, yêu cầu xác minh owner trước khi tính quota, xóa hoặc chuyển giao.

### 4.4. Đo usage theo đúng đơn vị

Không thể cộng CPU cores, API calls và GiB thành một quota chung. Mỗi resource class cần unit và semantics:

- CPU: cores hoặc millicores, requested/used/limit.
- Memory: bytes/GiB, request/working set/limit.
- Storage: provisioned GiB, consumed GiB, IOPS, throughput.
- Network: bytes/s, packets/s, egress bytes.
- API: requests/second, requests/minute, concurrent calls.
- Workflow: active jobs, worker-seconds, queue depth.
- Database: connections, transactions/s, IOPS, storage.
- Preview: active environment count, age, cost estimate.
- Cloud provider: API operations per account/region/service.

Usage aggregation phải ghi rõ **window**, sampling, delayed billing và cách xử lý missing data.

## 5. Quota đa cấp: organization, product, team, service và environment

Một quota có thể tồn tại ở nhiều scope. Team không thể dùng vượt giới hạn team, dù product còn capacity; product không thể vượt organization cap, dù provider account còn quota.

### 5.1. Ví dụ quota hierarchy

| Scope | Ví dụ giới hạn | Mục đích |
| --- | --- | --- |
| Organization | 500 vCPU, 2 TiB storage cho pool | Bảo vệ tổng capacity |
| Product checkout | 120 vCPU, 500 GiB database storage | Phân bổ product budget/capacity |
| Team checkout-backend | 40 vCPU, 10 active previews | Ngăn một team chiếm product |
| Service checkout-api | 20 vCPU, 5 preview instances | Giới hạn một service |
| Environment production | Tối đa 8 replicas theo profile | Giới hạn blast radius |
| Provider account | Cloud API/service quota | Tôn trọng giới hạn upstream |

Một request cần pass **tất cả quota scopes**. Một scope có thể có soft threshold, scope khác hard cap. Policy engine phải trả rõ quota nào thiếu và hướng xử lý.

### 5.2. Hard quota và soft quota

- **Hard quota:** không nhận thêm resource/usage vượt mức.
- **Soft quota:** cảnh báo, yêu cầu approval hoặc tăng theo policy.
- **Reserved quota:** capacity đã giữ cho một tenant hoặc workload class.
- **Burst quota:** phần vượt tạm thời có giới hạn và điều kiện thu hồi.
- **Provider quota:** giới hạn do cloud/service provider áp; IDP không thể tự nâng bằng cách sửa local ledger.

Một soft quota không được hiển thị như hard guarantee; hard quota không được áp theo số liệu stale mà không có semantics rõ.

### 5.3. Reservation phải nguyên tử

Một lỗi phổ biến là đọc usage hiện tại, so với limit, rồi tạo resource. Hai request đồng thời có thể cùng nhìn thấy còn một slot và cùng được phép.

Dùng **atomic reserve-if-capacity** trong quota ledger:

~~~sql
-- SQL minh họa: transaction giữ chỗ một đơn vị khi còn capacity.
BEGIN;

UPDATE quota_counters
SET reserved_units = reserved_units + 1,
    version = version + 1
WHERE scope_id = :scope_id
  AND resource_class = :resource_class
  AND active_units + reserved_units + 1 <= hard_limit;

-- Nếu affected_rows = 0 thì scope đã hết quota.
-- Chỉ commit nếu mọi scope bắt buộc đều reserve thành công.

COMMIT;
~~~

Nếu phải reserve ở organization, product và team, cần một transaction nhất quán hoặc protocol reservation/compensation có idempotency. Không giữ reservation ở một scope khi scope khác thất bại mà không có cleanup/reconciliation.

### 5.4. Reservation lifecycle

- **RESERVED:** giữ chỗ cho operation đang chờ.
- **ACTIVE:** resource được xác minh tồn tại và chiếm usage.
- **RELEASING:** đã yêu cầu cleanup, chưa xác minh provider đã xóa.
- **RELEASED:** resource không còn tồn tại theo evidence.
- **UNCERTAIN:** provider timeout/unknown outcome, chưa biết side effect.

Operation FAILED không tự động giải phóng quota. Nếu provider có thể đã tạo resource trước timeout, phải observe-before-retry và đối soát actual state.

### 5.5. Quota theo nhiều chiều

Một team có thể còn 10 vCPU nhưng đã hết số preview environments; một DB nhỏ có thể dùng ít storage nhưng nhiều connections. Hãy đặt quota theo **resource class và bottleneck unit**, tránh chỉ có một quota tổng.

## 6. Rate limit, concurrency và queue admission

Ba cơ chế này bảo vệ những thứ khác nhau.

### 6.1. Rate limit

Rate limit giới hạn số request trong một cửa sổ. Ví dụ token bucket cho phép burst 20 requests, sau đó refill 5 tokens/giây.

- Hợp với API create/delete, catalog search, status polling, webhook delivery.
- Có thể theo principal, tenant, route và resource class.
- Nên trả 429 cùng Retry-After hoặc quota metadata.
- Tránh rate limit toàn cục khiến một tenant gây throttle tất cả.

Rate limit bảo vệ API ingress, nhưng một request hợp lệ vẫn có thể khởi tạo workflow dài giữ capacity. Cần concurrency limit ở phía sau.

### 6.2. Concurrency limit

Giới hạn số operation đang chạy đồng thời:

- Tối đa 4 DB provisioning jobs cho mỗi team.
- Tối đa 20 active builds cho một product.
- Tối đa 2 production changes đồng thời trong một account.
- Tối đa 10 cloud provider calls in-flight cho một service class.

Concurrency nên được reserve atomically, có lease/heartbeat và release khi operation terminal hoặc handoff có bằng chứng. Nếu worker chết, lease timeout và recovery phải tránh cả slot leak lẫn double execution.

### 6.3. Queue admission

Không phải request nào vượt concurrency cũng phải bị từ chối. Có thể nhận operation vào queue nếu:

- Queue có bound và tenant attribution.
- Estimated wait được hiển thị.
- TTL/deadline còn hợp lệ.
- Request chưa gây side effect hoặc giữ resource đắt tiền.
- Cancel và expiry semantics rõ.

Nếu queue đầy, trả 429/503 hoặc trạng thái overload có retry guidance. Không nhận vô hạn rồi để hàng triệu job chờ.

### 6.4. Admission decision

Một admission controller có thể kiểm tra:

1. Identity/tenant/entitlement hợp lệ.
2. Request schema và capability được hỗ trợ.
3. Hard quota/reservation có capacity.
4. Rate/concurrency limits không bị vượt.
5. Queue budget còn chỗ và deadline phù hợp.
6. Priority class được phép.
7. Dependency/circuit breaker đang healthy đủ để nhận việc.
8. Cost/approval/security guardrails đáp ứng.

Kết quả có thể là ACCEPT, QUEUE, THROTTLE hoặc DENY, kèm reason code và thời điểm thử lại.

## 7. Fair scheduling: không để một tenant chiếm queue

Một FIFO queue toàn cục đơn giản nhưng dễ bị một tenant có backlog lớn chiếm đầu queue. Scheduling cần biết tenant, class, priority, deadline và resource cost ước lượng.

### 7.1. Per-tenant queues

Một pattern dễ hiểu:

- Mỗi tenant hoặc tenant class có logical queue riêng.
- Scheduler chọn tenant theo weighted round-robin hoặc deficit round-robin.
- Mỗi tenant có max in-flight jobs và backlog limit.
- Job có priority trong queue của tenant, nhưng không được vượt hard fairness policy.
- Một tenant queue bị lỗi không làm consumer loop của tenants khác dừng.

### 7.2. Weighted fair queuing

Giả sử scheduler có 10 slots và weights checkout=5, fulfillment=3, analytics=2. Trong lúc tất cả có backlog, scheduler phân bổ theo trọng số, có thể gần 5/3/2 slots. Nếu một tenant không dùng hết, phần dư có thể được mượn theo borrowing policy.

**Deficit round-robin** hữu ích khi job có cost khác nhau: job tạo namespace nhỏ không nên bị coi giống job provision database mất 20 phút. Scheduler cấp deficit credits theo vòng; job chỉ được dispatch khi cost estimate phù hợp ngân sách credits.

### 7.3. Ước lượng cost job

| Job | Cost units minh họa |
| --- | ---: |
| Catalog metadata refresh | 1 |
| Create preview namespace | 2 |
| Build container image | 5 |
| Provision managed PostgreSQL | 12 |
| Create production network change | 15 |
| Delete database có retention checks | 10 |

Cost units là heuristic, cần hiệu chỉnh bằng duration/worker consumption thực tế. Nếu ước lượng sai, scheduler có thể unfair; đo prediction error và cập nhật profile.

### 7.4. Queue isolation và poison messages

- Retry của một tenant không nên chặn partition/queue chung vô hạn.
- Dùng retry budgets, exponential backoff, jitter và dead-letter queue.
- Phân loại permanent policy denial khỏi transient provider failure.
- Một message độc hại/không parse được không làm crash consumer liên tục.
- Giới hạn message size và payload expansion.
- Giữ correlation/tenant context qua retries.

### 7.5. Không để polling trở thành workload chính

Portal/CLI có thể poll operation status mỗi giây cho hàng nghìn operations. Dùng long polling, server-sent events/webhooks, backoff, cache và tenant rate limits. Status read path nên tách capacity khỏi provisioning write path.

~~~mermaid
flowchart TD
    Ingress[Incoming tenant jobs] --> Admission[Admission and quota checks]
    Admission --> TenantQueues[Bounded per-tenant queues]
    TenantQueues --> Fair[Weighted fair scheduler]
    Fair --> Reserve{Critical capacity needed?}
    Reserve -->|Yes| Critical[Reserved production pool]
    Reserve -->|No| Shared[Shared worker pool]
    Shared --> Limits[Per-provider concurrency limits]
    Critical --> Limits
    Limits --> Execute[Execute and checkpoint]
    Admission -->|Overload| Pressure[Throttle or queue with retry guidance]
    Pressure --> TenantQueues
    Execute --> Observe[Measure service share and queue wait]
    Observe --> Fair
~~~

## 8. Bulkheads: cô lập failure domains

**Bulkhead pattern** chia hệ thống thành các miền có tài nguyên riêng hoặc giới hạn rõ, để lỗi/burst trong một miền không lan toàn nền tảng.

### 8.1. Những nơi nên đặt bulkhead

- Worker pools riêng cho production changes và preview provisioning.
- Queue partitions hoặc consumer groups theo tenant class.
- Connection pools riêng cho tenant hoặc workload class.
- API thread/connection pools cho interactive portal và background jobs.
- Build runners tách trusted release builds khỏi untrusted pull request builds.
- Storage classes và IOPS limits theo workload.
- Kubernetes namespaces/node pools/priority classes theo criticality.
- Cloud provider adapters có semaphore theo account/service.

### 8.2. Logical isolation và physical isolation

| Mức | Cách làm | Khi phù hợp |
| --- | --- | --- |
| Logical quota | Một pool chung, mỗi tenant có max usage | Workload nhỏ, ít rủi ro |
| Queue isolation | Queue/partition riêng, shared workers | Tránh backlog của tenant khác |
| Pool isolation | Worker/connection pool riêng | Workload có profile khác nhau |
| Node/account isolation | Node pools hoặc provider accounts riêng | Workload critical, security/capacity boundary |
| Dedicated infrastructure | Cluster/database/account riêng | Rủi ro cao hoặc yêu cầu SLA/cost rõ |

Physical isolation tăng chi phí và operational complexity. Chọn theo blast radius, criticality, utilization và khả năng provider, không tách cluster chỉ vì mọi tenant muốn có tài nguyên riêng.

### 8.3. Bulkhead không tự bảo đảm fairness

Một tenant có worker pool riêng nhưng vẫn dùng shared provider account quota; họ có thể gây 429 cho tenant khác. Cần đặt giới hạn ở **mọi shared dependency** và theo dõi upstream capacity.

## 9. Priority, preemption và workload classes

Không phải tất cả operations đều có mức độ quan trọng như nhau. Một production rollback cần ưu tiên hơn một preview build; nhưng nếu mọi tenant gắn nhãn P0, priority sẽ mất ý nghĩa.

### 9.1. Workload classes minh họa

| Class | Ví dụ | Priority | Chính sách |
| --- | --- | --- | --- |
| P0 Emergency | Containment/rollback production được ủy quyền | Cao nhất | Pool/reserve riêng, audit/break-glass |
| P1 Production delivery | Release production đã qua approval | Cao | Bảo đảm capacity tối thiểu |
| P2 Standard provisioning | Tạo DB/service staging | Bình thường | Weighted fair share |
| P3 Preview/ephemeral | Preview environments, test resources | Thấp | Burst khi còn capacity, TTL |
| P4 Batch/analytics | Bulk scans, non-urgent rebuild | Thấp hoặc deadline-based | Off-peak, throttled |

Priority cần được gán từ **trusted policy context**, không nhận tùy ý từ request body. CI bot không được tự gắn P0.

### 9.2. Preemption là lựa chọn có chi phí

Khi capacity thiếu, scheduler có thể preempt workload thấp hơn. Nhưng không phải job nào cũng có thể dừng:

- Preview build có thể cancel/retry.
- Batch job có thể checkpoint.
- Database migration có thể ở giữa bước không an toàn để dừng.
- Production deploy có thể cần rollback thay vì kill worker.
- Resource đã tạo không thể coi là job disposable.

Preemption policy cần chỉ rõ **preemptible class**, checkpoint, grace period, compensation và owner. Không tự xóa resource chỉ để giải phóng slot.

### 9.3. Aging chống starvation

Một job priority thấp chờ quá lâu có thể được tăng scheduling weight dần (aging), nhưng không vượt safety gates hoặc production reservation. Aging cần giới hạn để không làm mất ý nghĩa priority.

### 9.4. Reservation cho critical workloads

Có thể dành trước một phần worker capacity cho production operations. Khi pool production rảnh, phần dư được cho workload khác mượn; khi critical backlog xuất hiện, scheduler reclaim capacity từ jobs preemptible hoặc không cấp thêm slot mới.

Phải xác định:
- Mức reserve.
- Ai được dùng.
- Điều kiện mượn.
- Thời gian reclaim.
- Workload nào có thể bị preempt.
- Cách đo unused reserved capacity.

## 10. Backpressure và overload handling

Khi hệ thống gần bão hòa, tăng tốc độ nhận request làm queue lớn hơn và latency dài hơn. **Backpressure** giúp giới hạn đầu vào để hệ thống có cơ hội phục hồi.

### 10.1. Các tín hiệu overload

- Queue depth/oldest message age vượt threshold.
- Worker saturation hoặc active slots gần max.
- Provider 429/5xx tăng.
- Database connection pool cạn.
- API p95/p99 latency vượt SLO.
- Memory pressure, event loop lag, CPU throttling.
- Reconciliation lag tăng.
- Error budget burn rate cao.

### 10.2. Các phản ứng

- Trả 429 kèm Retry-After cho tenant vượt rate limit.
- Trả 503/overloaded khi service-wide capacity thiếu.
- Queue có bound và estimated wait.
- Giảm concurrency đối với dependency đang lỗi.
- Pause batch/preview jobs, giữ capacity cho production.
- Dùng circuit breaker khi provider liên tục lỗi.
- Giảm status polling và background refresh.
- Cancel/expire jobs chưa bắt đầu nếu deadline/TTL đã qua.

### 10.3. Retry storm

Khi provider trả 429, nếu mọi worker retry ngay sau một giây, tải tăng thêm. Dùng exponential backoff, full jitter, retry budget và tôn trọng Retry-After. Chỉ retry lỗi transient; policy denial, invalid request và permission error thường cần sửa input/authority chứ không retry.

### 10.4. Không che overload bằng queue vô hạn

Queue vô hạn làm lỗi xuất hiện muộn: người dùng nhận 202 nhưng đợi nhiều giờ, worker slots và storage cho messages cũng bị chiếm. Cần queue bound theo tenant/class, TTL, cancellation và visibility về estimated wait.

## 11. Sơ đồ kiến trúc quota và scheduling

~~~mermaid
flowchart TD
    Client["Portal / CLI / CI / GitOps"] --> API["IDP API gateway"]
    API --> Identity["Verified identity + tenant context"]
    Identity --> Admission["Admission controller"]
    Admission --> Policy["Entitlement / priority / policy"]
    Admission --> Quota["Atomic quota ledger"]
    Admission --> Rate["Tenant rate + concurrency limits"]
    Admission --> Queue["Bounded per-tenant queues"]
    Queue --> Scheduler["Weighted fair scheduler"]
    Scheduler --> Pools["Bulkhead worker pools"]
    Pools --> Adapter["Scoped provider adapters"]
    Adapter --> Shared["Cloud / Kubernetes / DB / Registry"]
    Shared --> Observer["Usage and health observers"]
    Observer --> Ledger["Usage reconciliation"]
    Ledger --> Quota
    Observer --> Metrics["Tenant-level SLO and saturation"]
    Metrics --> Admission
~~~

Sơ đồ minh họa các trách nhiệm. Trong implementation, admission, quota và queue có thể là các service riêng hoặc module trong một control plane. Dù triển khai thế nào, **quota reservation phải nhất quán, queue phải bounded và provider adapters phải có per-dependency limits**.

## 12. Kubernetes: resource requests, limits và isolation

Kubernetes cung cấp nhiều primitive để tránh một workload dùng hết node capacity, nhưng chỉ khai CPU/memory limits chưa đủ để bảo đảm tenant isolation.

### 12.1. Requests và limits

- requests.cpu/requests.memory: lượng scheduler dùng để đặt pod.
- limits.cpu: giới hạn CPU time; pod có thể bị throttling.
- limits.memory: vượt ngưỡng có thể dẫn đến OOM kill.
- ephemeral-storage: giới hạn local ephemeral usage nếu cấu hình.
- Pod count/resource quotas: giới hạn số lượng object và tổng requests theo namespace.

Nếu requests quá thấp, scheduler overcommit; workload thực tế có thể tranh CPU/memory. Nếu limits quá chặt, application latency tăng hoặc OOM. Profile phải dựa trên workload class và telemetry.

### 12.2. Namespace ResourceQuota

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-checkout-quota
  namespace: checkout-staging
spec:
  hard:
    requests.cpu: "20"
    requests.memory: 40Gi
    limits.cpu: "40"
    limits.memory: 80Gi
    pods: "60"
    persistentvolumeclaims: "12"
    requests.storage: 500Gi
~~~

Ví dụ minh họa. ResourceQuota giới hạn namespace, nhưng không thay quota cấp product/organization hoặc provider capacity. Nếu team có nhiều namespaces, cần tổng hợp ở tầng cao hơn.

### 12.3. LimitRange và admission

~~~yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: default-container-limits
  namespace: checkout-staging
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 250m
        memory: 256Mi
      default:
        cpu: "1"
        memory: 1Gi
      max:
        cpu: "4"
        memory: 8Gi
~~~

LimitRange có thể đặt default requests/limits và min/max per container. Admission policy có thể kiểm tra privileged mode, hostPath, image sources, labels, namespace ownership và resource profiles.

### 12.4. Node pools và taints/tolerations

Tách node pools cho production, general workloads và batch có thể giảm noisy neighbor. Taints/tolerations, node affinity và topology spread giúp kiểm soát placement, nhưng cần kiểm tra capacity thực tế. Nếu mọi workload có toleration cho mọi node, isolation chỉ tồn tại trên giấy.

### 12.5. PriorityClass và preemption

PriorityClass cho phép scheduler ưu tiên pod quan trọng. Cần tránh cấp priority cao cho mọi team; policy admission phải kiểm tra ai được dùng class nào. Preemption có thể ảnh hưởng workload đang chạy, nên cần disruption budgets, graceful shutdown và workload-specific safeguards.

### 12.6. Những giới hạn cần nhớ

- Namespace không phải ranh giới bảo mật tuyệt đối.
- CPU limits không giới hạn mọi kernel/network/storage contention.
- ResourceQuota không giới hạn mọi provider API hoặc managed service capacity.
- Pod requests không đo chính xác mọi workload burst.
- Shared node vẫn có thể có noisy neighbor qua cache, disk/network và kernel resources.

## 13. CI runners và workflow workers

IDP thường cấp resource qua asynchronous workflows và build pipelines. Nếu runner/worker pool không có tenant attribution, một nhóm có thể chiếm mọi slot.

### 13.1. Runner pools

- Tách trusted release runner và untrusted pull-request runner.
- Giới hạn concurrent builds theo tenant/repository.
- Có maximum job duration, cancellation và idle timeout.
- Giới hạn CPU/memory/disk/network theo runner class.
- Cache và artifact storage có quota/retention.
- Tách secrets/credentials theo repository/environment.
- Dọn workspace sau job và tránh shared mutable cache.

### 13.2. Workflow workers

Mỗi job cần tenant ID, class, estimated cost, deadline, retry budget và idempotency key. Scheduler không nên chỉ dispatch theo FIFO.

Worker concurrency nên có ít nhất:
- Global cap bảo vệ process.
- Per-provider cap bảo vệ upstream.
- Per-tenant cap bảo vệ fairness.
- Per-action cap cho resource class đắt.
- Critical reserved slots cho recovery/prod operations.

### 13.3. Một tenant tạo job lỗi liên tục

Dùng circuit breaker/quarantine theo tenant hoặc capability khi failure rate vượt ngưỡng. Không pause toàn bộ workflow platform nếu chỉ một tenant có invalid requests. Nhưng trước khi quarantine, phân biệt **tenant misconfiguration** với provider outage ảnh hưởng mọi tenant.

### 13.4. Queue visibility và cancellation

Developer cần biết:
- Job đang queued hay running.
- Queue class/priority.
- Estimated wait (nếu có dữ liệu).
- Tenant concurrency limit đã đạt chưa.
- Có thể cancel không.
- Nếu cancel, resource/quota nào đã được tạo.
- Khi nào nên retry.

Không hiển thị thông tin backlog hoặc operation IDs của tenant khác.

## 14. Shared provider APIs và capacity pools

Nhiều cloud APIs áp quota theo account, region hoặc service, không theo tenant của IDP. IDP cần chia sẻ giới hạn upstream một cách an toàn.

### 14.1. Provider token bucket/semaphore

Adapter có thể dùng:
- Rate token bucket theo account/service/region.
- Semaphore cho concurrent provider calls.
- Per-tenant sub-limits.
- Global safety headroom để không chạm hard provider quota.
- Retry budgets và circuit breakers.
- Queue phân tầng theo operation criticality.

Nếu provider account có 100 calls/second nhưng platform dùng đủ 100 cho một tenant, tenant khác vẫn bị provider throttle. Giữ headroom và phân phối nội bộ trước giới hạn upstream.

### 14.2. Capacity reservation

Với resource hiếm (IP addresses, load balancers, GPU, database instances), có thể cần reserve pool hoặc quota theo product. Reservation phải có owner, expiry, release semantics và reconciliation.

### 14.3. Shared dependency có thể làm nghẽn cả control plane

Nếu KMS hoặc secrets manager chậm, workers chờ và giữ concurrency slots. Có thể tách semaphore theo dependency, timeout budgets, bounded retries và worker pools. Không để mọi job cùng chờ một dependency mà không có bulkhead.

### 14.4. Multi-account partitioning

Tách provider accounts/projects theo environment, product hoặc risk class có thể giảm blast radius và tạo quota độc lập. Nhưng cần quản lý network, identity, cost allocation, inventory và operational overhead. Tách account không tự động tạo fairness nếu một service vẫn có global queue/worker pool chung.

## 15. Storage, database và network isolation

### 15.1. Storage

- Quota provisioned capacity và consumed capacity riêng.
- Giới hạn IOPS/throughput nếu provider hỗ trợ.
- Snapshot/backup concurrency limits.
- Lifecycle/retention cho preview artifacts.
- Dùng storage class phù hợp với workload tier.
- Theo dõi capacity fragmentation và volume attach limits.

Một team có thể không vượt GiB nhưng tạo snapshot liên tục khiến API/storage IOPS bị nghẽn. Đo cả **control operations và data throughput**.

### 15.2. Database

- Connection pools có max per service/tenant.
- Statement/query timeouts và workload groups nếu hỗ trợ.
- Per-tenant schemas/roles/quotas theo kiến trúc.
- Giới hạn long-running transactions và connection storms.
- Tách read replicas/analytics workloads khi cần.
- Provisioning/migration concurrency limits.

Một database dùng chung có thể bị một tenant chạy query scan lớn làm tăng lock/IO contention. Chỉ quota số database không giải quyết được; cần workload isolation và query/resource governance.

### 15.3. Network

- Network policies và namespace isolation.
- Egress budgets/rate limits theo workload.
- Load balancer/IP quota theo tenant.
- DNS query/record limits nếu shared service cần bảo vệ.
- Connection tracking, NAT ports và bandwidth metrics.
- Tách bulk data transfer khỏi critical control traffic.

Network bandwidth thường khó chia cứng theo tenant nếu không có CNI/provider support. Khi đó dùng workload classes, traffic shaping, dedicated endpoints hoặc capacity headroom.

## 16. Observability theo tenant: đo saturation và fairness

Một dashboard chỉ hiển thị CPU trung bình của cluster có thể xanh trong khi một tenant cụ thể liên tục bị queue delay hoặc throttling. Cần quan sát theo **tenant, resource class, workload class và dependency**.

### 16.1. Những metrics nền tảng

| Nhóm | Metrics | Câu hỏi |
| --- | --- | --- |
| Capacity | allocatable, reserved, used, free, headroom | Còn bao nhiêu năng lực thực? |
| Queue | depth, oldest age, wait time, dispatch delay | Tenant phải chờ bao lâu? |
| Worker | active slots, saturation, duration, retries | Một job giữ worker bao lâu? |
| Quota | active, reserved, limit, rejection | Tenant đang gần hoặc vượt quota nào? |
| Rate limit | allowed, throttled, retry-after, burst use | Request có bị giới hạn quá thường xuyên? |
| Fairness | service share, weighted share, starvation windows | Tenant có nhận phần capacity công bằng? |
| Provider | 429/5xx, latency, concurrency, account quota | Upstream có đang là bottleneck? |
| Kubernetes | CPU throttling, memory pressure, eviction, pending pods | Workload có tranh chấp node? |
| Storage/DB | IOPS, latency, connections, throughput, volume queue | Một workload có làm chậm data plane? |
| Runtime | readiness, error rate, saturation, SLO burn | Workload có đang làm ảnh hưởng dịch vụ? |
| Cost | spend/forecast theo tenant và resource class | Usage có vượt budget hoặc bất thường? |

### 16.2. Đo fairness thay vì chỉ đo utilization

Một hệ thống có thể đạt CPU utilization 90% rất hiệu quả nhưng một tenant chiếm 80% capacity và các tenant khác bị starvation. Theo dõi:

- Share thực tế của tenant so với weighted fair share.
- Thời gian chờ p50/p95/p99 theo tenant và class.
- Số lần bị preempt/throttle.
- Thời gian liên tục không được dispatch khi có backlog.
- Burst borrowing và thời gian reclaim.
- Minimum reserved capacity được đáp ứng hay không.

Có thể dùng Jain's fairness index để xem phân bổ giữa những tenant có cùng quyền lợi:

\[
J(x_1,\ldots,x_n)=\frac{(\sum_i x_i)^2}{n\sum_i x_i^2}
\]

Chỉ số gần 1 thể hiện mức chia đều hơn, nhưng **không tự nói lên fairness đúng** nếu tenants có weights hoặc workload requirements khác nhau. Hãy chuẩn hóa theo entitlement/weight trước khi so sánh.

### 16.3. Tenant attribution và cardinality

Tenant IDs hữu ích trong logs/traces và dashboards, nhưng đưa operationId/resourceId/userId thành metric labels có thể tạo cardinality rất lớn. Dùng bounded labels như tenant tier, resource class, workload class; dùng traces/logs có correlation ID để điều tra chi tiết.

Dashboard và API hiển thị usage/cost của tenant phải có server-side authorization. Không chỉ ẩn series ở frontend.

### 16.4. Freshness và missing telemetry

Nếu usage observer mất kết nối, không nên coi usage bằng 0. Gắn lastObservedAt, data source, sampling interval và confidence. Khi dữ liệu stale, admission có thể dùng conservative headroom hoặc tạm ngừng tăng usage mới tùy risk tier.

## 17. SLO và error budgets theo workload class

Một IDP cần cung cấp mức dịch vụ khác nhau cho operation classes. Preview creation có thể chờ vài phút; production rollback cần phản hồi nhanh hơn.

### 17.1. SLO dimensions

- API admission latency.
- Time-to-queue và queue wait.
- Submit-to-start.
- Submit-to-ready theo capability.
- Success rate của provisioning.
- Thời gian phục hồi sau provider outage.
- Tỷ lệ operation bị throttled do tenant self-limit.
- Cross-tenant impact incidents.
- Runtime service SLO cho workload đã triển khai.

### 17.2. Ví dụ SLO minh họa

| Workload class | SLO gợi ý | Lưu ý |
| --- | --- | --- |
| P0 recovery | 99% operation được dispatch trong 30 giây khi reserved pool healthy | Không bảo đảm provider hoàn tất trong 30 giây |
| P1 production delivery | 95% được dispatch trong 2 phút | Chỉ tính operation đã qua approval |
| P2 standard provisioning | 90% bắt đầu trong 5 phút | Theo capability/resource class |
| P3 preview | 90% bắt đầu trong 10 phút | Có thể chờ khi capacity bão hòa |
| P4 batch | Hoàn thành trước deadline được khai báo | Ưu tiên off-peak |

Các con số là ví dụ để thiết kế SLO, không phải benchmark phổ quát. Phân biệt **dispatch latency** với **provider completion time**; nếu gộp, IDP có thể bị đánh giá sai vì upstream outage.

### 17.3. Error budget và fairness

Nếu một tenant có workload vượt quota liên tục, throttling của chính tenant đó không nhất thiết là platform SLO failure. Nhưng nếu scheduler hoặc shared dependency làm tenant khác vi phạm SLO, đó là vấn đề platform.

SLO nên có:
- Tenant-level view.
- Platform-wide view.
- Workload class.
- Excluded causes được định nghĩa minh bạch.
- Cách tính degraded/unknown state.

### 17.4. Không tạo SLO giả bằng cách loại request bị throttle

Nếu tính SLO chỉ trên requests đã được dispatch, một tenant có thể bị throttle 99% nhưng platform vẫn báo latency tốt. Theo dõi cả **admission rejection/throttling** và end-to-end request experience.

## 18. Capacity planning, autoscaling và headroom

Autoscaling tăng capacity khi tải tăng, nhưng không thể giải quyết mọi tranh chấp. Nếu tenant A liên tục tạo thêm workload, autoscaling có thể chỉ làm hóa đơn tăng mà không bảo vệ tenant B.

### 18.1. Capacity planning theo resource class

Dự báo:
- Baseline usage và peak/burst.
- Tenant growth và onboarding pipeline.
- Resource request/limit distribution.
- Queue throughput và job duration.
- Provider quotas và lead time tăng quota.
- Failure/retry amplification.
- Reserved production capacity.
- Maintenance, upgrade và failure-domain loss.
- Cost budget và unit economics.

### 18.2. Headroom có mục đích

Không nên chạy shared worker pool sát 100% liên tục. Headroom cần phục vụ:
- Burst hợp lệ.
- Production recovery.
- Node/worker failure.
- Rolling upgrades.
- Provider rate limit fluctuations.
- Reconciliation backlog sau outage.

Headroom có thể được chia theo class/tenant, không chỉ là một phần capacity chung không ai sở hữu.

### 18.3. Autoscaling không thay quota

Một team có thể scale từ 10 lên 100 pods nếu quota không giới hạn, làm tăng cost và tranh node/IP. Áp hard quota/admission trước khi autoscaling; autoscaler chỉ tăng capacity trong phạm vi node pool/account được cấp.

### 18.4. Scale-out có thể làm nặng dependency

Tăng worker replicas có thể làm tăng provider API concurrency, database connections và KMS calls. Cần **downstream concurrency caps** và per-dependency bulkheads. Autoscaling phải nhìn bottleneck downstream, không chỉ CPU worker.

### 18.5. Capacity theo failure scenarios

Kiểm tra nếu:
- Mất một node pool hoặc availability zone.
- Provider API quota giảm.
- Worker pool production cần tăng đột biến.
- Một region mất kết nối.
- Queue backlog cần drain sau outage.
- Observability/KMS/database dependency chậm.

Không hứa mọi tenant giữ full quota trong mọi failure mode nếu capacity thực không đủ. Định nghĩa degraded service allocation và ưu tiên phục hồi minh bạch.

## 19. API contract cho quota, throttling và operation status

Developer cần biết request bị từ chối, xếp hàng hay được chấp nhận; bao nhiêu capacity còn và khi nào có thể thử lại.

### 19.1. Request ví dụ

~~~http
POST /v1/tenants/tnt-checkout/previews HTTP/1.1
Authorization: Bearer <verified-token>
Idempotency-Key: checkout-pr-482-preview
Content-Type: application/json

{
  "serviceId": "checkout/checkout-api",
  "environment": "preview",
  "profile": "preview-small",
  "ttlHours": 24
}
~~~

Một response accepted có thể là:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-820
Content-Type: application/json

{
  "operationId": "op-820",
  "status": "QUEUED",
  "queueClass": "P3_PREVIEW",
  "quotaReservationRef": "reserve-921",
  "estimatedWaitSeconds": 180
}
~~~

Estimated wait chỉ nên hiển thị nếu có mô hình dự báo đáng tin; nếu không, trả trạng thái queue và cập nhật sau. 202 chứng minh operation đã được ghi bền vững, không phải resource đã sẵn sàng.

### 19.2. Throttle response

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/json

{
  "error": {
    "code": "TENANT_CONCURRENCY_LIMIT",
    "message": "Team đã đạt giới hạn provisioning đồng thời.",
    "scope": "team-checkout-backend",
    "limit": 4,
    "current": 4,
    "retryAfterSeconds": 30,
    "suggestedAction": "wait-or-cancel-an-existing-operation"
  }
}
~~~

Không lộ usage/identity của tenant khác. Với global overload, có thể dùng 503 và retry guidance; phân biệt tenant quota exhaustion với platform-wide saturation.

### 19.3. Quota status API

Có thể cung cấp:
- Scope hiện tại và limit.
- Active/reserved units.
- Remaining capacity nếu số liệu đủ mới.
- Reset/refill window cho rate limit.
- Pending operations.
- Resource class và unit.
- Freshness timestamp và source.
- Cách yêu cầu quota increase nếu được phép.

Không cho client tự set usage counters hoặc release reservation. Những thay đổi ledger cần operation/audit authority.

### 19.4. Polling và event delivery

Ưu tiên event/webhook/long polling có backoff thay vì status polling liên tục. Nếu dùng webhook, cần retry budget, signature, delivery deduplication và tenant isolation. Webhook storm của một tenant không nên chặn queue event của các tenant khác.

## 20. Security: fairness không được làm yếu tenant isolation

Giới hạn tài nguyên không thay authorization và isolation. Một scheduler công bằng nhưng dispatch job bằng credential global có thể tạo lỗi cross-tenant nghiêm trọng.

### 20.1. Các nguyên tắc

- Tenant context lấy từ nguồn đã xác minh.
- Queue message chỉ chứa references; worker load operation từ authoritative store.
- Không tin tenantId, priority, provider account hoặc resource ID từ message chưa được xác thực.
- Workload identity scoped theo tenant/account/environment/action.
- Provider adapters kiểm tra ownership trước destructive operations.
- Secrets, caches và artifacts được phân vùng theo access policy.
- Logs/traces không lộ tenant payload.
- Quota APIs không cho phép tenant đọc usage nhạy cảm của tenant khác.
- Scheduler metadata không cho phép caller tự nâng priority.

### 20.2. Queue poisoning và tenant spoofing

Một attacker có thể gửi message chứa tenant khác hoặc priority P0. Consumer phải xác minh signature/source, operation reference, tenant binding và action. Dead-letter queue cũng cần ACL và retention; không để payload nhạy cảm bị lộ qua tooling.

### 20.3. Noisy neighbor do abuse và do bug

Cùng một control plane cần xử lý:
- Hành vi cố tình tạo tải.
- Vòng lặp CI do cấu hình sai.
- Retry storm từ SDK cũ.
- Workload bình thường tăng đột biến.
- Provider outage tạo queue buildup.

Không nên lập tức khóa tenant mà không phân biệt nguyên nhân. Dùng thresholds, quarantine có scope, owner notification và appeal/escalation path.

## 21. Incident response khi một tenant gây ảnh hưởng các nhóm khác

Một runbook nên giúp operator khống chế blast radius mà vẫn giữ hoạt động quan trọng.

### 21.1. Quy trình phản ứng

1. Xác định shared bottleneck: API, queue, worker, provider, storage, network, DB hay human on-call.
2. Xác định tenants/workload classes có usage, retries và latency bất thường.
3. Xác minh telemetry freshness và tenant attribution.
4. Áp rate/concurrency throttle cho nguồn gây tải nếu đủ bằng chứng.
5. Bảo vệ reserved capacity cho production/recovery.
6. Pause hoặc quarantine jobs preemptible có retry storm.
7. Mở circuit breaker với dependency lỗi.
8. Giữ cleanup/rollback paths có thẩm quyền hoạt động.
9. Thông báo tenant owner và platform on-call bằng kênh incident đã định.
10. Khôi phục từ từ, drain queue theo fair scheduler.
11. Reconcile quota/resource usage sau sự cố.
12. Ghi post-incident actions vào template, policy, SDK hoặc capacity plan.

### 21.2. Không khóa nhầm tenant

Nếu provider account trả 429 cho mọi tenant, tenant có nhiều requests chưa chắc là nguyên nhân gốc; có thể provider giảm quota hoặc một shared workflow retry storm. Kiểm tra **causal chain** trước khi áp tenant quarantine.

### 21.3. Quarantine phải có scope và expiry

Một quarantine có thể áp cho tenant + action + resource class trong một khoảng ngắn. Nó cần reason, owner, start/end, affected operations, allowed recovery actions và review. Không biến incident throttle thành deny vĩnh viễn.

### 21.4. Recovery cần tránh thundering herd

Khi dependency hồi phục, không release toàn bộ backlog cùng lúc. Drain theo tenant fair share, rate ramp-up và provider limits. Nếu không, sự phục hồi có thể tạo một đợt outage thứ hai.

## 22. Cost allocation và chargeback/showback

Một tenant cần nhìn thấy usage/cost để tự điều chỉnh. Nhưng showback sai hoặc trễ có thể tạo tranh chấp và quyết định quota sai.

### 22.1. Gắn chi phí với ownership

Dùng tenant/service/environment/cost center metadata từ registry. Nếu provider billing không có tag chính xác, cần mapping resource ID và allocation rule minh bạch.

### 22.2. Tách actual, forecast và reservation

- **Actual:** dữ liệu billing đã được provider ghi nhận, có kỳ và freshness.
- **Forecast:** ước lượng dựa trên usage/pricing assumptions.
- **Reservation:** capacity/chi phí dự kiến được giữ cho operation.
- **Commitment:** chi phí đã cam kết theo hợp đồng hoặc reserved capacity.

Không cộng lẫn hoặc hiển thị forecast như actual. Billing lag cần có lastUpdatedAt.

### 22.3. Cost không thay fairness

Tenant có budget lớn không tự được chiếm mọi shared worker slots nếu platform có fairness policy. Ngược lại, tenant ít cost nhưng chạy production recovery có thể có priority cao hơn batch workload. **Budget, priority và quota là các policy dimensions khác nhau.**

### 22.4. Showback giúp developer tối ưu

Hiển thị cost theo service, environment và resource class; giải thích drivers như storage, egress, idle preview age và database profile. Có thể đề xuất cleanup hoặc resize, nhưng không tự xóa resource có dữ liệu.

## 23. Multi-tenant data stores và observability backends

Một shared database cho catalog, operations hoặc telemetry cũng có thể trở thành noisy-neighbor hotspot.

### 23.1. Database isolation

- Per-tenant query budgets hoặc workload groups nếu DB hỗ trợ.
- Connection pool limits theo service.
- Query timeout và statement resource governance.
- Indexing/partitioning theo access pattern.
- Pagination và result size caps.
- Background maintenance windows.
- Read/write separation nếu cần.
- Tách tenant hot partitions hoặc shard khi có evidence.

### 23.2. Queue và event stores

- Tenant-aware partitions/keys.
- Bounded retention và payload size.
- Consumer group isolation.
- Backpressure và max in-flight messages.
- DLQ quotas và replay controls.
- Partition hot-key monitoring.

Một tenant có thể tạo một hot partition dù tổng throughput chưa cao. Cần xem phân bố theo key, không chỉ tổng message rate.

### 23.3. Observability

Log/trace volume có thể tăng gấp nhiều lần khi incident xảy ra. Dùng per-tenant ingestion budgets, sampling, retention classes và emergency telemetry reserve. Không drop security/audit events bắt buộc chỉ vì tenant khác gửi quá nhiều debug logs.

### 23.4. Cache isolation

Một tenant query nhiều có thể evict cache entries của tenant khác. Cân nhắc per-tenant cache quotas, cache key partitioning, TTL, admission/eviction policy và protection cho hot shared metadata. Cache không phải source of truth cho authorization/quota.

## 24. Kiểm thử fairness và isolation

Unit test cho quota function không đủ để chứng minh một tenant không thể làm gián đoạn tenant khác. Cần test scheduler, provider adapters, queue và observed impact.

### 24.1. Test matrix

| Tình huống | Kỳ vọng |
| --- | --- |
| Tenant A gửi burst create requests | Rate/concurrency limit của A được áp |
| Tenant B có backlog bình thường | B vẫn nhận fair share tối thiểu |
| A queue đầy | A bị backpressure; B không bị block |
| Một tenant có poison messages | Message bị DLQ/quarantine, consumer khác tiếp tục |
| Provider 429 | Adapter backoff và giữ headroom, không retry storm |
| Worker A chết giữa operation | Lease recovery không leak/double consume |
| Hai requests tranh quota slot cuối | Chỉ một atomic reservation |
| Tenant cố giả mạo tenantId | AuthZ/ownership validation deny |
| Caller tự gán priority P0 | Admission policy từ chối/normalize |
| Preview workload burst | Production reserved pool không bị chiếm |
| Shared DB connection storm | Per-tenant pool cap bảo vệ tenant khác |
| Observability debug log burst | Audit/security ingestion vẫn còn capacity |
| Autoscaler scale-out | Downstream provider concurrency vẫn bounded |
| Tenant bị quarantine | Recovery actions và other tenants vẫn hoạt động |
| Provider outage hồi phục | Queue drain fair, không thundering herd |
| Usage observer stale | Không hiển thị quota remaining giả |
| Resource không owner | Không tự gán quota/xóa |
| Cost budget vượt | Cleanup path an toàn vẫn được phép |

### 24.2. Load test cạnh tranh

Chạy ít nhất ba workload đồng thời:
- Tenant A: burst 10x bình thường trong thời gian ngắn.
- Tenant B: steady traffic với SLO bình thường.
- Tenant C: production-like urgent operations.

Đo queue wait, submit-to-start, throughput, throttles, fairness share và provider API usage. Kiểm tra B/C không vượt degradation budget khi A burst.

### 24.3. So sánh với baseline

Không chỉ hỏi test có pass hay không. So sánh:
- Latency p95/p99 trước và trong burst.
- Throughput của tenants không gây tải.
- Queue starvation windows.
- Provider 429 và retry amplification.
- CPU/memory/IOPS saturation.
- Cost tăng do autoscaling.
- Thời gian phục hồi sau burst.

### 24.4. Chaos scenarios

- Kill worker pool.
- Slow provider API.
- Drop queue consumer.
- Fill one tenant DLQ.
- Exhaust one storage class.
- Pause usage observer.
- Simulate node pool loss.
- Trigger retry storm từ SDK.
- Revoke tenant workload identity.
- Fail policy/quota authority.

Từng thử nghiệm cần blast radius, stop conditions và cleanup rõ; không chạy destructive chaos trên production nếu chưa có phê duyệt/runbook.

## 25. Tình huống xuyên suốt: checkout gây queue saturation

### 25.1. Bối cảnh

IDP có ba tenants:

- **checkout:** 10 team services, nhiều preview deployments.
- **fulfillment:** workload production quan trọng, ít operation nhưng deadline ngắn.
- **analytics:** batch pipelines và catalog scans.

Shared provisioning pool có 30 workers và provider account quota 50 calls/second. Ban đầu mọi operation vào một FIFO queue.

Một pull request automation lỗi khiến checkout tạo 400 preview requests trong 3 phút. Mỗi request gọi catalog, reserve quota, tạo namespace, build image, tạo ingress và cập nhật status. Queue tăng nhanh; workers gọi provider song song, chạm 429. Retry không jitter khiến backlog tăng thêm. Fulfillment cần rollback production nhưng operation nằm sau hàng trăm preview jobs.

### 25.2. Điều tra

Metrics cho thấy:
- checkout chiếm phần lớn queue depth và worker active slots.
- Provider 429 tăng sau khi concurrency vượt account limit.
- fulfillment queue wait vượt SLO.
- analytics status polling tăng, nhưng không phải nguyên nhân chính.
- Một số preview requests của checkout đã hết TTL trước khi được dispatch.

### 25.3. Các biện pháp khống chế

1. Giới hạn checkout preview create rate và active concurrency.
2. Pause các preview jobs chưa bắt đầu đã quá deadline/TTL.
3. Mở provider adapter semaphore thấp hơn quota upstream, giữ headroom.
4. Bật retry backoff với jitter và retry budget.
5. Chuyển production recovery vào reserved worker pool.
6. Dùng per-tenant queues và weighted fair scheduler.
7. Giảm status polling, chuyển sang event updates.
8. Quarantine automation lỗi ở repository gây burst, không khóa toàn checkout.
9. Drain backlog theo fair share sau khi provider ổn định.
10. Reconcile quota và cleanup các preview đã tạo dở.

### 25.4. Thiết kế sau sự cố

- Golden path preview có batch/concurrency cap.
- CI bot có per-repository rate limits.
- Queue bounded theo tenant/workload class.
- Provider adapter có per-account rate/semaphore.
- P0/P1 priority được cấp từ policy/approval.
- Production reserved capacity có reclaim rules.
- Metrics cảnh báo queue wait và starvation theo tenant.
- Preview expiry được kiểm tra trước dispatch.
- Retry storm được bảo vệ ở SDK và worker.
- Tenant owner nhận notification và hướng dẫn sửa automation.

### 25.5. Kết quả mong đợi

Checkout vẫn có thể tạo preview theo quota và fair share; fulfillment giữ được đường phục hồi production; analytics không bị status polling làm nghẽn catalog; provider quota được dùng dưới ngưỡng an toàn; backlog sau sự cố giảm có kiểm soát.

## 26. Bài tập kiến trúc: fairness cho một IDP nhiều nhóm

**Bối cảnh:** Organization Northstar Retail có tenants checkout, fulfillment và analytics. IDP dùng một shared Kubernetes staging cluster, hai provider accounts cho production, 30 workflow workers, shared CI runners, artifact registry và observability backend. Các tenant có quota/budget riêng. Checkout có nhiều preview environments; fulfillment cần production deployment nhanh; analytics chạy batch jobs dài.

### 26.1. Yêu cầu

1. Một tenant không được vượt hard quota hoặc làm cạn toàn bộ shared worker pool.
2. Production rollback có reserved capacity và priority.
3. Preview workloads được burst khi có capacity nhưng có TTL và cap.
4. Provider API rate limits không bị một tenant chiếm hết.
5. CI jobs của một repository không thể làm runner pool bão hòa.
6. Database connection storms phải được cô lập.
7. Queue backlog có bound và tenant attribution.
8. Usage/cost được phân bổ theo tenant/service/environment.
9. Resource không owner phải được inventory/reconcile.
10. Portal/CLI hiển thị throttle reason, queue status và next action.
11. Autoscaling không được bỏ qua downstream limits.
12. Tenant quarantine không chặn cleanup hoặc recovery được ủy quyền.

### 26.2. Nhiệm vụ

1. Vẽ resource map của control plane/data plane.
2. Định nghĩa quota hierarchy theo organization/product/team/service/environment.
3. Chọn rate limits, concurrency limits và burst allowance cho từng workload class.
4. Thiết kế weighted fair scheduler và minimum reserved capacity.
5. Xác định job nào preemptible, checkpoint được và không thể dừng an toàn.
6. Thiết kế bulkheads cho workers, CI runners, DB pools và provider adapters.
7. Định nghĩa backpressure/429/503 và retry budgets.
8. Thiết kế Kubernetes ResourceQuota/LimitRange/NodePool/priority classes.
9. Đặt downstream caps cho autoscaling.
10. Thiết kế tenant attribution, quota ledger và reconciliation.
11. Lập tenant-level SLO và fairness metrics.
12. Mô phỏng checkout burst và chứng minh fulfillment không vượt degradation budget.
13. Viết runbook khi provider 429 và retry storm.
14. Đề xuất cách drain queue sau outage mà không tạo thundering herd.

### 26.3. Gợi ý hướng giải

- Admission xác thực actor/tenant và reserve quota đa cấp trước side effect.
- Per-tenant queues + weighted fair scheduler ngăn FIFO head-of-line blocking.
- Worker pools/priority reservations bảo vệ production recovery.
- Per-provider token buckets/semaphores giữ upstream headroom.
- Preview TTL và cancellation loại bỏ job hết giá trị trước dispatch.
- Kubernetes quotas và node pools giới hạn workload data plane.
- Connection pools/workload groups giới hạn shared DB contention.
- Usage observer đối soát actual state; unknown không được coi bằng zero.
- Quarantine chỉ áp cho tenant/action gây lỗi, có expiry và recovery path.
- SLO đo cả throttle và queue wait, không chỉ latency của jobs đã dispatch.

## 27. Game day: một tenant tạo burst và provider bắt đầu throttle

### 27.1. Giả thuyết

“Khi tenant A tăng tải đột biến, các tenant B/C vẫn nhận minimum fair share và production recovery giữ được SLO; khi provider trả 429, IDP backoff, giới hạn concurrency và drain backlog an toàn.”

### 27.2. Chuẩn bị

- Staging/test tenants A, B, C với identities riêng.
- Workload profiles nhỏ và giới hạn cost.
- Bật tenant-level queue, worker, provider và Kubernetes metrics.
- Thiết lập stop conditions nếu cross-tenant impact vượt ngưỡng.
- Có on-call, rollback và cleanup plan.
- Không dùng dữ liệu khách hàng production.

### 27.3. Các bước

1. Chạy steady baseline cho tenant B/C.
2. Tăng burst preview requests của tenant A lên 10 lần trong thời gian giới hạn.
3. Quan sát admission rate, quota reservations và queue fairness.
4. Tạo provider 429/latency injection ở adapter test.
5. Kiểm tra retry budget, exponential backoff và circuit breaker.
6. Gửi production-like recovery operation của tenant C.
7. Xác minh reserved pool/priority dispatch.
8. Pause một worker và kiểm tra lease recovery.
9. Làm đầy queue/DLQ riêng của tenant A, xác minh B/C vẫn tiến triển.
10. Ngắt usage observer và kiểm tra quota state hiển thị stale/unknown.
11. Khôi phục provider, drain backlog theo fair share và headroom.
12. Reconcile resource/usage, cleanup preview và đối chiếu cost.
13. Ghi post-game-day actions vào limits, scheduler và golden paths.

### 27.4. Tiêu chí đạt

| Điều cần chứng minh | Bằng chứng |
| --- | --- |
| Quota atomic | Không vượt hard cap khi request đồng thời |
| Tenant fairness | B/C nhận minimum share và queue wait trong SLO |
| Production recovery | Reserved dispatch giữ được latency mục tiêu |
| Provider protection | 429/retry không tạo amplification storm |
| Bulkhead | Queue/DLQ của A không chặn B/C |
| Cancellation | Preview hết TTL không được dispatch mù quáng |
| Recovery | Queue drain có rate ramp và không thundering herd |
| Attribution | Usage/cost gắn đúng tenant/resource |
| Stale data | Observer outage không báo remaining quota giả |
| Audit | Admission, scheduling, throttle, provider và cleanup có correlation |

## 28. Những anti-pattern cần tránh

### 28.1. Một FIFO queue cho tất cả tenants

Một tenant có backlog lớn chặn job khác. **Dùng tenant-aware queues và fair scheduling**.

### 28.2. Chỉ có quota tổng

Team còn CPU nhưng hết IP, DB connections hoặc provider API quota. **Đặt quota theo resource class và bottleneck unit**.

### 28.3. Chỉ rate limit ở API

Một request hợp lệ tạo workflow dài giữ worker slots. **Thêm concurrency, queue và provider limits**.

### 28.4. Priority do caller tự khai

Mọi CI job tự gắn P0. **Gán priority từ trusted policy context**.

### 28.5. Preempt mọi workload thấp

Có thể dừng migration giữa chừng hoặc mất state. **Phân loại preemptible, checkpoint và compensation**.

### 28.6. Autoscaling không giới hạn

Tenant burst làm hóa đơn tăng và upstream cạn quota. **Quota/admission và downstream caps phải đi cùng autoscaling**.

### 28.7. Retry ngay sau provider 429

Tạo retry storm. **Exponential backoff, jitter và retry budgets**.

### 28.8. Queue vô hạn

Nhận 202 cho job có thể chờ hàng giờ. **Bound queue, TTL, cancel và estimated wait**.

### 28.9. Quota release khi operation FAILED

Resource có thể đã được tạo. **Dùng reservation lifecycle và provider reconciliation**.

### 28.10. Coi namespace là isolation hoàn chỉnh

Shared nodes, network, storage và provider API vẫn tranh chấp. **Defense in depth theo dependency**.

### 28.11. Dashboard chỉ có cluster average

Tenant bị starvation nhưng utilization trung bình xanh. **Đo fairness và latency theo tenant/class**.

### 28.12. Tenant quarantine không có expiry

Một incident throttle thành deny vĩnh viễn. **Scope, reason, expiry và review**.

### 28.13. Cost budget quyết định mọi priority

Tenant có ngân sách lớn chiếm hết production slots. **Tách budget, quota, priority và service class**.

### 28.14. Observer outage được coi usage bằng zero

Admission nhận thêm resource quá giới hạn. **Freshness, conservative headroom và UNKNOWN**.

## 29. Checklist review chống noisy neighbor

1. Tenant/resource ownership được xác minh ở backend?
2. Control plane và data plane bottlenecks đã được lập inventory?
3. Quota có theo organization/product/team/service/environment?
4. Resource classes và units có định nghĩa rõ?
5. Hard/soft/reserved/burst quotas có semantics riêng?
6. Quota reservation có atomic/idempotent?
7. Usage actual và reserved có được tách?
8. Rate limit theo tenant/route/resource class?
9. Concurrency limit theo tenant/action/provider?
10. Queue bounded và có tenant attribution?
11. Fair scheduler có weights/minimum share?
12. Borrowing/reclaim rules có rõ?
13. Priority được cấp từ trusted policy?
14. Preemption có checkpoint/grace/compensation?
15. Production recovery có reserved capacity?
16. Bulkheads đặt tại workers, runners, DB pools và adapters?
17. Provider API headroom/semaphores/retry budgets?
18. Kubernetes ResourceQuota/LimitRange/NodePool/Admission phù hợp?
19. Storage/IOPS/network/connection pools có isolation?
20. Autoscaling có downstream caps và budget?
21. Status polling/webhooks có backoff/rate limits?
22. Usage observer có freshness và reconciliation?
23. Metrics theo tenant có queue wait, fairness và starvation?
24. SLO có tính cả throttle/admission experience?
25. Incident runbook có quarantine scoped và recovery path?
26. Queue drain sau outage có tránh thundering herd?
27. Cost attribution đúng tenant/resource?
28. Resource không owner được xử lý an toàn?
29. Cross-tenant abuse, retry storm và dependency outage đã test?
30. Có bằng chứng tenant A burst không làm tenant B/C vượt degradation budget?

## 30. Tổng kết

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, ngăn một nhóm làm cạn tài nguyên hoặc gián đoạn nhóm khác đòi hỏi **isolation, fairness và capacity governance xuyên suốt control plane lẫn data plane**. Quota đặt giới hạn sử dụng; rate limit bảo vệ tốc độ request; concurrency limit và queue bounds bảo vệ công việc đang chạy/chờ; fair scheduler chia capacity theo trọng số; bulkheads cô lập failure domains; backpressure và retry budgets giúp hệ thống phục hồi khi quá tải.

Một kiến trúc thực dụng đi theo chuỗi **verified tenant attribution → atomic quota reservation → rate/concurrency admission → bounded per-tenant queues → weighted fair scheduling → workload-specific bulkheads → scoped provider/Kubernetes limits → usage reconciliation → tenant-level SLO and incident response**. Autoscaling, priority và preemption chỉ hữu ích khi có giới hạn, quyền sử dụng và semantics rõ; chúng không thay thế quota hoặc downstream protection.

Mục tiêu không phải giữ mọi pool luôn nhàn rỗi hay chia tài nguyên bằng nhau. Mục tiêu là **tận dụng capacity hiệu quả trong khi bảo vệ mức dịch vụ đã cam kết**, để burst hoặc lỗi của một tenant không lan sang tenant khác, và developer hiểu vì sao request bị queue/throttle cũng như cách phục hồi. Khi fairness được đo theo tenant và kiểm chứng bằng tải cạnh tranh, IDP có thể phục vụ nhiều nhóm trên nền tảng dùng chung mà vẫn giữ được độ tin cậy và trải nghiệm self-service.
