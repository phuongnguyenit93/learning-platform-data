# Thiết kế dự phòng cho dữ liệu trạng thái, hàng đợi và dịch vụ điều khiển

Internal Developer Platform (IDP) có thể cung cấp portal, service catalog, API tự phục vụ, provisioning workflow, deployment integration và các controller điều phối tài nguyên. Những thành phần này tạo ra một control plane có trạng thái: nó lưu service ownership, resource references, operation progress, policy decisions và các yêu cầu đang chờ xử lý. Nếu database mất dữ liệu, queue mất message hoặc controller ngừng hoạt động, developer có thể không tạo được dịch vụ, không biết operation đã hoàn tất hay chưa, hoặc vô tình tạo tài nguyên trùng khi thử lại.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Vì vậy, độ tin cậy của nền tảng phụ thuộc vào khả năng duy trì dữ liệu trạng thái, tiếp tục xử lý công việc đang dở và khôi phục control services sau lỗi. Bài viết tập trung vào cách thiết kế dự phòng cho state stores, hàng đợi và dịch vụ điều khiển; cách đặt mục tiêu RPO/RTO, kiểm soát failover, phục hồi dữ liệu và kiểm thử các tình huống lỗi.

## 1. Hiểu control plane và các thành phần cần dự phòng

Control plane là tập hợp các thành phần nhận yêu cầu, lưu ý định, điều phối thao tác và quan sát trạng thái của nền tảng. Data plane là nơi tài nguyên hoặc workload thực sự chạy. Hai phần có liên hệ nhưng có thể có khả năng chịu lỗi khác nhau.

Ví dụ, nếu IDP portal tạm thời không truy cập được, ứng dụng đang chạy trên Kubernetes có thể tiếp tục phục vụ traffic. Nhưng developer có thể không tạo được service mới, không deploy được release hoặc không xem được trạng thái provisioning. Nếu một controller quan trọng bị lỗi, runtime hiện hữu có thể vẫn chạy nhưng các thay đổi mong muốn không được reconcile.

### 1.1. Những thành phần thường có trong control plane

- **API gateway và identity integration:** xác thực request, kiểm tra entitlement và định tuyến API.
- **Service catalog:** lưu service metadata, owner, resource reference và dependency.
- **State database:** lưu operation, provisioning state, configuration metadata và quan hệ tài nguyên.
- **Message broker/queue:** truyền yêu cầu bất đồng bộ giữa API, worker và adapter.
- **Workflow/orchestration service:** quản lý các bước tạo resource, approval, retry và compensation.
- **Controllers/operators:** liên tục so sánh desired state với actual state và reconcile.
- **Scheduler/worker pool:** thực hiện operation, job nền và các tác vụ định kỳ.
- **Policy service:** đánh giá quyền, quota, guardrail và điều kiện phát hành.
- **Secrets/certificate integration:** quản lý reference và policy truy cập tới hệ thống bí mật.
- **Observability/notification:** ghi nhận health, operation status, alert và incident context.

### 1.2. Sự cố control plane ảnh hưởng thế nào?

| Thành phần lỗi | Ảnh hưởng có thể xảy ra | Dữ liệu cần bảo vệ |
|---|---|---|
| State database | Mất catalog update, operation status hoặc resource mapping | Metadata có thẩm quyền, transaction và history |
| Queue/broker | Công việc bị mất, xử lý trùng hoặc backlog tăng | Message chưa ack, ordering key và retry state |
| Workflow engine | Operation bị treo giữa các bước hoặc chạy lại sai | Workflow state, step result và compensation status |
| Controller | Desired state không được áp dụng hoặc drift không được xử lý | Resource ownership, revision và reconcile checkpoint |
| API gateway/identity | Không nhận được request hoặc không xác thực được actor | Policy/configuration và audit events |
| Scheduler/workers | Job không chạy, chạy trùng hoặc thiếu capacity | Job lease, attempt count và idempotency key |
| Policy service | Request không được đánh giá hoặc dùng policy cũ | Policy version, decision và cache freshness |

### 1.3. Phân biệt availability của control plane và data plane

Không phải mọi control plane outage đều làm workload hiện hữu dừng ngay. Tuy nhiên, nếu workload phụ thuộc trực tiếp vào control plane để lấy credential, refresh certificate, resolve configuration hoặc nhận traffic policy, sự cố có thể lan sang data plane. Cần lập dependency map để biết phần nào tiếp tục chạy độc lập và phần nào cần control plane liên tục.

## 2. Phân loại dữ liệu trạng thái trước khi thiết kế dự phòng

Không phải mọi dữ liệu đều cần cùng mức durability hoặc cùng cách replicate. Trước tiên, hãy xác định nguồn có thẩm quyền, mức độ có thể tái tạo và hậu quả khi mất dữ liệu.

### 2.1. Các lớp state

| Loại state | Ví dụ | Đặc tính và yêu cầu |
|---|---|---|
| Authoritative metadata | Service ID, owner, resource binding, policy assignment | Không nên mất; cần backup, audit và consistency rõ |
| Desired state reference | Git revision, IaC module/version, deployment profile | Có thể lấy lại từ nguồn ngoài nhưng cần giữ reference chính xác |
| Operation state | Provisioning step, deployment status, approval result | Phải phục hồi được để tránh chạy lại hoặc bỏ sót bước |
| Queue/work item state | Message chưa xử lý, retry count, schedule | Cần durability, acknowledgement và deduplication |
| Derived/read model | Search index, dashboard projection, cache | Có thể tái tạo từ nguồn có thẩm quyền; cần rebuild path |
| Ephemeral state | Cache, short-lived lock, temporary token metadata | Có thể mất nếu hệ thống có cơ chế refresh/reacquire an toàn |
| Audit/evidence | Ai yêu cầu, ai duyệt, thao tác và kết quả | Cần integrity, retention và khả năng truy vết |

### 2.2. Source of truth và read model

Một service catalog có thể lưu metadata có thẩm quyền trong database, đồng thời đẩy dữ liệu sang search index để tìm kiếm nhanh. Search index là read model; nếu nó mất, hệ thống có thể rebuild từ database. Ngược lại, nếu database có thẩm quyền mất mà không có backup phù hợp, rebuild index không thể phục hồi thông tin đã mất.

Hãy đánh dấu rõ dữ liệu nào là authoritative, dữ liệu nào là projection và cách tái tạo từng projection. Không dùng cache hoặc index làm nguồn quyết định cho provisioning nếu chúng có thể stale.

### 2.3. State phải liên kết với external resource

IDP có thể lưu `operationId`, provider resource ID, service ID và desired revision. Nếu database được restore về thời điểm trước khi resource cloud đã được tạo, provider resource vẫn tồn tại nhưng catalog có thể không biết nó. Đây là lý do recovery cần reconciliation với external systems, không chỉ restore database.

### 2.4. Không nhân bản secret value vào state store

State database nên lưu secret reference, key ID hoặc version metadata theo policy. Secret value và private key cần ở secret manager/HSM/KMS phù hợp. Backup database không nên vô tình tạo thêm một kho secret plaintext.

## 3. Đặt mục tiêu RPO, RTO và service tier

Thiết kế dự phòng phải bắt đầu từ mục tiêu kinh doanh và vận hành. RPO và RTO giúp chuyển kỳ vọng thành tiêu chí có thể kiểm thử.

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường biểu diễn bằng khoảng thời gian.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ sau sự cố.
- **MTTR:** thời gian khôi phục thực tế được đo qua các sự cố; không thay thế RTO.
- **Availability SLO:** tỷ lệ thời gian hoặc request mà capability đáp ứng điều kiện đã định.

### 3.1. Phân loại theo criticality

| Capability | Criticality tham khảo | Điều cần ưu tiên |
|---|---|---|
| Service catalog read | Medium/High | Read availability, metadata integrity và cache freshness |
| Provisioning API | High | Không mất request, idempotency và operation recovery |
| Deployment control | High/Critical | Audit, approval state, safe retry và no duplicate deployment |
| Policy/authorization | Critical | Không fail-open ngoài policy; policy version nhất quán |
| Background reconciliation | High | Tiếp tục reconcile an toàn sau restart/failover |
| Search index | Medium | Có thể rebuild và phục hồi trong thời gian xác định |
| Analytics/reporting | Low/Medium | Có thể chấp nhận lag và rebuild từ event/source data |

### 3.2. Ví dụ mục tiêu phục hồi

Các con số dưới đây chỉ minh họa cách lập mục tiêu; tổ chức cần chọn theo impact, chi phí và khả năng kỹ thuật:

| Data/service | RPO mục tiêu ví dụ | RTO mục tiêu ví dụ |
|---|---:|---:|
| Authoritative catalog metadata | 5 phút | 60 phút |
| Provisioning operation state | 1 phút | 30 phút |
| Durable queue messages | 0-1 phút tùy broker/replication | 30 phút |
| Search/read model | 24 giờ nếu rebuild được | 4 giờ |
| Audit events | Theo retention/compliance policy; ưu tiên không mất | 4 giờ để truy cập lại |

RPO bằng 0 thường đòi hỏi đồng bộ và topology có trade-off về latency, availability và chi phí. Không hứa RPO=0 nếu chưa có cơ chế đảm bảo và kiểm thử.

### 3.3. Xác định failure scope

Mục tiêu có thể khác nhau giữa lỗi process, node, availability zone, region, provider account hoặc mất toàn bộ credential. Một database có HA trong cùng region không bảo vệ được khỏi sự cố region-wide. Cần xác định rõ từng failure domain và chiến lược tương ứng.

## 4. Thiết kế dự phòng cho state database

State database thường là thành phần có thẩm quyền cho service metadata, operation state và resource mapping. Cần kết hợp high availability, backup và recovery; replication đơn thuần không thay thế backup.

### 4.1. High availability trong một region

Một topology phổ biến có primary và replica ở các failure domain khác nhau, kèm health monitoring và failover orchestration. Với database hỗ trợ synchronous replication/quorum, commit có thể chỉ được xác nhận khi đủ replica đã ghi nhận. Điều này giảm nguy cơ mất dữ liệu khi failover nhưng có thể tăng latency hoặc làm write unavailable khi không đủ quorum.

Asynchronous replication giảm độ trễ nhưng có thể mất những transaction chưa kịp replicate khi primary bị lỗi. Cần xác định RPO thực tế và cách xử lý transaction đã được client nhìn thấy nhưng chưa có ở replica promoted.

### 4.2. Split-brain và fencing

Split-brain xảy ra khi hai node cùng tin mình là primary và nhận write. Có thể gây divergence, mất transaction hoặc overwrite state. Cần cơ chế quorum, lease, fencing token hoặc managed failover control để bảo đảm chỉ một writer có thẩm quyền.

Không chỉ dựa vào DNS đổi endpoint để ngăn primary cũ tiếp tục nhận write. Fencing phải chặn writer cũ ở lớp database/network/lease hoặc provider control plane.

### 4.3. Connection pooling và failover behavior

Sau failover, connection pool có thể giữ connection tới primary cũ. Client cần phát hiện connection invalid, reconnect với backoff và xử lý transaction thất bại theo semantics an toàn. Không retry transaction ghi một cách mù quáng nếu chưa biết commit đã xảy ra hay chưa.

### 4.4. Multi-region database

Multi-region có thể dùng primary region với standby region hoặc distributed database. Active-active write cần conflict resolution, consistency model và ownership theo partition/key. Không nên chọn active-active chỉ vì muốn tăng availability; nếu hai region cùng ghi một operation state, cần semantics giải quyết xung đột rõ ràng.

### 4.5. Migration và schema compatibility

Failover/restore có thể đưa database lên version schema khác với application instance. Dùng migration tương thích ngược theo expand-migrate-contract khi cần rolling upgrade. Không để một instance mới ghi schema mà instance cũ không đọc được trong quá trình failover hoặc rollback.

## 5. Backup, point-in-time recovery và kiểm thử restore

HA giúp tiếp tục phục vụ khi node lỗi. Backup bảo vệ trước xóa nhầm, corruption, ransomware hoặc lỗi logic được replicate sang replica. Cần có cả hai.

### 5.1. Các lớp backup

- Full backup theo lịch phù hợp.
- Incremental/differential backup nếu hệ thống hỗ trợ.
- Transaction log/WAL/binlog archive để point-in-time recovery.
- Snapshot nhất quán cho volume hoặc database.
- Backup cấu hình, schema migration metadata và encryption key reference cần thiết.
- Bản sao ở failure domain hoặc account riêng theo threat model.

### 5.2. Immutable và isolated backup

Backup nên có quyền xóa riêng, retention lock hoặc cơ chế immutable phù hợp để tài khoản vận hành thường ngày không thể xóa tất cả bản backup. Credential backup cần tách khỏi credential của production workload. Kiểm tra encryption, key recovery và quyền restore.

### 5.3. Point-in-time recovery

PITR giúp phục hồi database về một thời điểm trước khi dữ liệu bị xóa hoặc hỏng. Cần biết độ trễ log archive, thời gian lưu log, granularity và cách xác định recovery timestamp. PITR có thể khôi phục database nhưng không tự phục hồi external resource đã được tạo hoặc xóa sau thời điểm đó.

### 5.4. Restore test

Backup chưa được restore thử thì chưa có bằng chứng đủ mạnh về khả năng khôi phục. Restore test cần kiểm tra:

- Backup có thể đọc và giải mã.
- Database mở được và schema hợp lệ.
- Record count/consistency checks phù hợp.
- Service ID và resource mapping được giữ.
- Operation state không bị cắt ở trạng thái gây lặp side effect.
- Audit data và policy references có thể truy cập.
- Ứng dụng tương thích schema sau restore.
- Thời gian thực tế đáp ứng RTO.

### 5.5. Backup không thay thế reconciliation

Sau restore, IDP cần đối chiếu resource references với cloud provider, Git provider, Kubernetes và hệ thống ngoài khác. Có thể có resource tồn tại nhưng catalog không ghi nhận, hoặc catalog ghi resource đã bị xóa. Cần quy trình orphan detection và reconciliation trước khi mở lại toàn bộ write operations.

## 6. Thiết kế durability cho message queue

Queue giúp tách request khỏi worker và hấp thụ tải. Nhưng nếu message mất hoặc xử lý trùng, provisioning có thể không hoàn tất hoặc tạo resource lặp.

### 6.1. Durability và replication

Broker cần cấu hình persistence, replication và acknowledgement phù hợp với mức quan trọng của message. Với replicated partition, cần hiểu replica nào được tính là in-sync, khi nào producer được xác nhận và điều gì xảy ra khi quorum thiếu.

Không dùng một queue ephemeral cho các command quan trọng như tạo database, deploy production hoặc revoke identity nếu không có nguồn state khác để khôi phục và phát lại công việc.

### 6.2. Acknowledgement semantics

Với at-least-once delivery, message có thể được giao lại khi consumer chết trước ack hoặc ack bị mất. Handler phải idempotent để một operation được xử lý lặp không tạo side effect trùng.

At-most-once có thể bỏ message nếu lỗi xảy ra ở thời điểm không phù hợp. Exactly-once semantics thường chỉ áp dụng trong phạm vi cụ thể của broker/transaction; không tự động bảo đảm một cloud API side effect chỉ xảy ra đúng một lần. Thiết kế end-to-end vẫn cần idempotency và reconciliation.

### 6.3. Message key và ordering

Nếu các command của cùng một service/resource cần thứ tự, chọn partition key hoặc ordering key phù hợp. Ví dụ, `create database`, `rotate credential` và `delete database` của cùng resource không nên chạy sai thứ tự. Tuy nhiên, giữ ordering toàn cục có thể giảm throughput; chỉ áp dụng thứ tự nơi nghiệp vụ cần.

### 6.4. Retry và dead-letter queue

Retry cần exponential backoff, jitter, giới hạn attempt và phân loại lỗi transient/permanent. Message lỗi do input invalid hoặc permission denied không nên retry vô hạn. Dead-letter queue (DLQ) giữ message không xử lý được để điều tra, sửa lỗi hoặc replay có kiểm soát.

DLQ cần owner, alert, retention và quy trình replay. Replay phải kiểm tra operation state hiện tại để không lặp side effect đã hoàn tất.

### 6.5. Backpressure và queue capacity

Queue hấp thụ burst nhưng không tạo thêm capacity vô hạn. Theo dõi queue depth, oldest message age, consumer lag, processing rate và DLQ count. Khi backlog vượt ngưỡng, IDP có thể throttle request mới, áp dụng quota hoặc ưu tiên operation critical.

## 7. Transactional outbox, inbox và idempotency

Một lỗi phổ biến là API ghi operation vào database rồi publish message riêng. Nếu database commit thành công nhưng publish thất bại, operation tồn tại nhưng không có worker xử lý. Nếu publish thành công nhưng transaction database rollback, worker nhận message không có state tương ứng.

### 7.1. Transactional outbox

Transactional outbox ghi business state và event cần publish trong cùng một database transaction. Một publisher đọc outbox và gửi event đến broker. Nếu publisher gửi thành công nhưng chưa đánh dấu published trước khi chết, event có thể được gửi lại; consumer vẫn cần idempotency.

```mermaid
flowchart TD
    A[API receives provisioning request] --> B[Single DB transaction]
    B --> C[Insert operation state]
    B --> D[Insert outbox event]
    C --> E[Commit]
    D --> E
    E --> F[Outbox publisher]
    F --> G[Durable message broker]
    G --> H[Worker consumes event]
    H --> I[Check idempotency/inbox]
    I --> J[Execute provider operation]
    J --> K[Persist result and acknowledge]
```

### 7.2. Inbox/deduplication

Consumer có thể lưu event ID hoặc idempotency key đã xử lý trong transaction cùng với kết quả nghiệp vụ. Khi message lặp, consumer nhận ra operation đã hoàn tất và trả kết quả đã lưu thay vì gọi provider lần nữa.

### 7.3. Idempotency ở provider boundary

Nếu target API hỗ trợ idempotency key, truyền một key ổn định cho cùng operation. Nếu không hỗ trợ, cần tìm cách reconcile trước khi retry: truy vấn resource theo deterministic name/tag hoặc provider request ID để xác định side effect đã xảy ra chưa.

### 7.4. State machine cho operation

Operation nên có state rõ như `accepted`, `queued`, `running`, `waiting_for_provider`, `succeeded`, `failed`, `compensating` và `cancelled`. Chuyển trạng thái cần điều kiện và version/optimistic lock để hai worker không cùng cập nhật không nhất quán.

### 7.5. Không giả định distributed transaction

Database, broker và cloud provider thường không cùng tham gia một distributed transaction. Outbox giúp đảm bảo database state và event publication được liên kết; idempotency và reconciliation xử lý side effect bên ngoài. Với workflow nhiều bước, cần saga/compensation thay vì giả định có thể rollback mọi hệ thống như một transaction duy nhất.

## 8. Dự phòng cho workflow engine và worker pool

Workflow engine điều phối các bước có thể kéo dài: tạo resource, chờ approval, cấu hình secret, cập nhật catalog và kiểm tra health. Workflow state cần được lưu bền vững để worker có thể tiếp tục sau restart.

### 8.1. Stateless worker, durable state

Worker nên có thể restart hoặc thay thế mà không mất operation progress. Trạng thái bước, attempt count, lease và kết quả provider được lưu ở durable store. Worker lấy việc bằng lease hoặc visibility timeout; khi worker chết, lease hết hạn để worker khác tiếp tục.

### 8.2. Lease và fencing token

Lease cho biết worker nào đang giữ quyền xử lý operation trong một khoảng thời gian. Fencing token tăng theo lần cấp lease; downstream state update chỉ chấp nhận token mới nhất. Điều này ngăn worker cũ tiếp tục ghi sau khi lease đã hết và operation được giao cho worker khác.

### 8.3. Timeout và heartbeat

Operation dài cần heartbeat hoặc progress checkpoint. Timeout phải phân biệt:

- Worker process không phản hồi.
- Target API request đang pending.
- Operation đã tạo resource nhưng response bị mất.
- Approval đang chờ người.
- Dependency outage tạm thời.

Không đánh dấu failed chỉ vì client HTTP timeout nếu provider có thể đã thực hiện side effect. Hãy query provider bằng request ID/resource identity trước khi retry.

### 8.4. Compensation và cleanup

Nếu provisioning tạo database thành công nhưng bước tạo secret policy thất bại, workflow cần quyết định retry bước policy, giữ resource ở trạng thái partial, hoặc chạy compensation để xóa resource. Compensation phải idempotent và cần kiểm tra ownership để không xóa nhầm tài nguyên consumer đã bắt đầu sử dụng.

### 8.5. Worker capacity và isolation

Tách queue/worker pool theo loại operation hoặc criticality khi một loại job có thể chiếm hết capacity. Ví dụ, báo cáo analytics không nên làm nghẽn queue provisioning production. Giới hạn concurrency theo provider để không vượt rate limit hoặc quota.

## 9. Dự phòng cho control services và controllers

Control services nên có nhiều instance stateless phía sau load balancer khi workload cho phép. Nhưng controller có thể cần một leader hoặc cơ chế coordination để tránh nhiều replica cùng reconcile một resource.

### 9.1. Stateless API replicas

API replicas có thể scale ngang nếu session và operation state được lưu bên ngoài process. Tránh giữ state quan trọng chỉ trong memory của một instance. Health check cần phân biệt process sống với dependency sẵn sàng; không để một database outage khiến load balancer liên tục restart tất cả API replicas.

### 9.2. Leader election

Controller có thể dùng leader election để một replica thực hiện một số tác vụ tại một thời điểm. Leader lease cần có expiry, renewal và fencing hoặc cơ chế bảo đảm leader cũ không tiếp tục ghi khi đã mất quyền.

Không phải mọi controller cần một leader toàn cục. Có thể shard theo cluster, namespace, tenant hoặc resource partition để giảm blast radius và tăng throughput.

### 9.3. Reconciliation phải idempotent

Controller có thể nhận cùng event hoặc reconcile một resource nhiều lần. Handler cần so sánh desired/actual state, chỉ thực hiện thay đổi cần thiết và lưu kết quả có thể quan sát. Reconcile lặp không được tạo resource mới mỗi lần.

### 9.4. Controller outage và runtime hiện hữu

Khi controller dừng, workload hiện hữu có thể tiếp tục chạy nhưng drift không được sửa và resource mới không được provision. IDP cần hiển thị trạng thái degraded, queue backlog và khả năng bị trì hoãn. Không nên tự động xóa resource hoặc reset desired state chỉ vì controller không hoạt động.

### 9.5. Admission và policy services

Policy/authorization là control service nhạy cảm. Nếu policy service unavailable, hành vi fail-open có thể cho phép thao tác không được kiểm soát; fail-closed có thể làm provisioning/deployment dừng. Cần phân loại operation và cache policy đã ký/versioned nếu phù hợp, đồng thời quy định rõ freshness tối đa. Không dùng cache stale vô thời hạn cho quyết định quyền nhạy cảm.

## 10. Chọn active-passive, active-active hay warm standby

Topology dự phòng cần phù hợp với consistency model, workload và chi phí. Nhiều replica không tự động có nghĩa hệ thống có thể failover an toàn.

| Mô hình | Đặc điểm | Ưu điểm | Trade-off |
|---|---|---|---|
| Active-passive | Một site/region nhận write; standby chờ failover | Ownership write đơn giản hơn | Failover cần thời gian và có thể mất dữ liệu nếu replication async |
| Warm standby | Standby chạy một phần capacity và state được replicate | RTO thường thấp hơn cold restore | Tốn chi phí duy trì và cần kiểm thử promote |
| Active-active | Nhiều site cùng phục vụ request | Có thể giảm latency và tăng khả năng chịu lỗi | Conflict, consistency, routing và split-brain phức tạp |
| Single region multi-zone | Nhiều instance/replica trong một region | Bảo vệ lỗi zone/node | Không bảo vệ mất region hoặc provider account |

### 10.1. Active-passive cho stateful control plane

Đây thường là lựa chọn dễ quản lý hơn khi state database có một writer. Cần quy trình promote replica, fence primary cũ, chuyển endpoint, kiểm tra replication lag và mở write traffic sau khi xác minh.

### 10.2. Active-active cho stateless API

API stateless có thể chạy active-active ở nhiều zone/region nếu state store và dependency hỗ trợ. Tuy nhiên, cùng một request có thể được retry qua region khác. Idempotency key và shared operation state cần tồn tại ở nơi mà cả hai region có thể kiểm tra nhất quán.

### 10.3. Active-active cho queue và workflow

Queue multi-region cần xác định ownership partition, replication semantics, consumer group và replay behavior. Tránh hai region cùng xử lý một message hoặc cùng khởi tạo side effect nếu không có coordination.

### 10.4. Không quảng bá active-active nếu write vẫn tập trung

Một kiến trúc có API ở hai region nhưng chỉ có một database primary ở region chính vẫn có failure dependency tập trung. Cần mô tả chính xác capability nào active-active và capability nào phụ thuộc primary region.

## 11. Failure domains và dependency mapping

Dự phòng hiệu quả cần tránh các bản sao cùng phụ thuộc một failure domain. Hai database replica ở cùng rack hoặc cùng zone có thể cùng mất khi một sự cố hạ tầng xảy ra.

### 11.1. Các failure domain cần xem xét

- Process/container.
- Node/host.
- Rack hoặc availability zone.
- Region.
- Cloud account/project/subscription.
- Network, DNS, load balancer và identity provider.
- External SaaS/vendor.
- Credential, KMS/HSM và certificate authority.
- Operator error hoặc policy rollout lỗi.

### 11.2. Dependency graph

Vẽ dependency graph từ API đến database, queue, identity, secret manager, provider API và notification. Với mỗi dependency, ghi:

- Criticality và failure mode.
- Timeout/retry behavior.
- Fallback hoặc degraded mode.
- RPO/RTO và support owner.
- Cách quan sát và runbook.
- Khả năng restore độc lập.

### 11.3. Tránh common-mode failure

Nếu primary và backup dùng chung một credential admin, cùng account hoặc cùng automation pipeline, một lỗi bảo mật hoặc thao tác nhầm có thể xóa cả hai. Backup, failover control và audit cần có ranh giới quyền độc lập phù hợp.

### 11.4. Capacity của standby

Standby cần đủ capacity để gánh tải cần thiết trong failure mode. Nếu chỉ có 10% capacity, failover có thể thành công về kỹ thuật nhưng API timeout dưới tải. Cần kiểm tra throughput, queue backlog catch-up và database connection limits sau khi chuyển tải.

## 12. Degraded mode và thứ tự ưu tiên khi dependency lỗi

Khi một dependency mất, IDP không nhất thiết phải dừng mọi capability. Cần xác định thao tác nào có thể tiếp tục an toàn và thao tác nào phải tạm dừng.

### 12.1. Ví dụ degraded mode

| Dependency lỗi | Có thể tiếp tục | Nên tạm dừng hoặc giới hạn |
|---|---|---|
| Search index | Xem service detail từ authoritative store nếu còn khả dụng | Tìm kiếm nâng cao hoặc query đắt tiền |
| Notification provider | Lưu operation state và retry notification | Không được giả định user đã nhận approval/page |
| Cloud provider API | Đọc catalog/cache và xem operation history | Provisioning resource mới tới provider đó |
| Queue broker | Read-only catalog nếu database khỏe | Nhận write operation cần async processing, trừ khi có durable fallback |
| Policy service | Dùng policy cache đã xác minh trong giới hạn cho phép | Operation nhạy cảm khi policy freshness không đảm bảo |
| Secrets manager | Xử lý operation không cần secret access | Tạo/deploy workload cần credential mới |

### 12.2. Read-only mode

Read-only mode có thể giữ khả năng xem service metadata, deployment history hoặc tài liệu trong lúc write path được khôi phục. Cần bảo đảm UI và API trả lỗi rõ cho write operations, không âm thầm xếp request vào nơi không bền vững.

### 12.3. Admission control và priority

Khi backlog tăng, IDP có thể giới hạn request mới, áp quota hoặc ưu tiên operation phục hồi/critical. Không nên để retry storm làm tăng tải lên dependency đang lỗi. Thông báo cho developer cần nêu operation nào bị trì hoãn và cách theo dõi.

### 12.4. Cache và stale data

Cache có thể giúp đọc catalog trong thời gian ngắn, nhưng cần hiển thị thời điểm cập nhật và giới hạn freshness. Không dùng cache stale để quyết định owner, entitlement hoặc policy nhạy cảm nếu có nguy cơ cấp quyền sai.

## 13. Quy trình failover và phục hồi

Failover là chuyển workload sang thành phần/replica dự phòng. Recovery bao gồm đưa state và workflow về trạng thái an toàn, xác minh dữ liệu và khôi phục đầy đủ chức năng.

### 13.1. Quy trình failover database

1. Xác nhận primary thực sự lỗi và không thể tiếp tục phục vụ.
2. Xác định replica candidate và replication lag.
3. Fence hoặc ngăn primary cũ nhận write.
4. Promote replica theo cơ chế được hỗ trợ.
5. Chuyển connection endpoint/secret/config nếu cần.
6. Kiểm tra database health, schema và consistency.
7. Mở write traffic theo từng bước.
8. Theo dõi error rate, connection pool và operation state.
9. Ghi nhận transaction có thể mất theo RPO và thực hiện reconciliation.

### 13.2. Khôi phục queue

- Xác minh broker cluster và replica state.
- Kiểm tra message chưa ack, offset/consumer position và retention.
- Khởi động consumer theo concurrency có giới hạn.
- Theo dõi oldest message age, duplicate rate và DLQ.
- Replay DLQ theo batch sau khi xác minh idempotency.
- Đối chiếu operation database với provider side effects.

### 13.3. Khôi phục workflow/controller

Worker mới lấy lease của operation hết hạn, đọc checkpoint và xác minh provider state trước khi tiếp tục. Controller khởi động lại cần load desired revision và reconcile idempotently. Không reset tất cả operation về `pending` vì điều đó có thể tạo side effect trùng.

### 13.4. Restore database từ backup

1. Chọn recovery point phù hợp với incident timeline.
2. Restore vào môi trường cô lập.
3. Kiểm tra schema, record integrity và audit.
4. Xác định transaction/operation sau recovery point.
5. Đối chiếu provider resource và queue event.
6. Rebuild derived indexes/read models.
7. Reconcile catalog với external systems.
8. Chỉ mở write traffic khi consistency và ownership được xác nhận.

### 13.5. Failback

Sau khi primary cũ phục hồi, không tự động chuyển traffic về ngay. Cần đồng bộ dữ liệu từ active site hiện tại, kiểm tra fencing, replication và consistency; sau đó lên kế hoạch failback có thể quan sát và có rollback path.

## 14. Ví dụ end-to-end: provisioning database khi queue và control service gặp lỗi

Giả sử developer yêu cầu tạo PostgreSQL cho `orders-api`. API tạo operation record và outbox event, sau đó publisher gửi event vào durable queue. Worker gọi cloud provider, tạo database, lưu resource ID, tạo secret reference và cập nhật catalog.

### 14.1. Trường hợp worker chết sau khi provider tạo database

Provider đã tạo database nhưng worker chết trước khi cập nhật operation state. Khi message được giao lại, worker không được gọi create lần nữa một cách mù quáng. Nó dùng idempotency key hoặc deterministic resource tag để query provider, tìm database đã tạo, sau đó ghi resource ID và tiếp tục bước còn thiếu.

### 14.2. Trường hợp queue broker outage

API có thể ghi request vào database/outbox nếu transaction store còn khỏe, nhưng không nên trả trạng thái `queued` nếu event chưa được publish theo semantics đã định nghĩa. Outbox publisher retry khi broker phục hồi. UI hiển thị `accepted/pending_dispatch` và operation ID để developer theo dõi.

Nếu không có durable outbox hoặc broker fallback, API cần từ chối write operation với lỗi retryable rõ ràng thay vì trả thành công giả.

### 14.3. Trường hợp database primary failover

API replicas có thể tiếp tục phục vụ read nếu routing hỗ trợ, nhưng write operations cần chờ database failover và fencing hoàn tất. Sau khi replica được promote, connection pool reconnect. Publisher đọc lại outbox theo checkpoint; consumer dùng inbox/idempotency để tránh event lặp tạo database trùng.

### 14.4. Trường hợp catalog restore bị lùi thời gian

Nếu database restore về trước thời điểm database cloud được tạo, catalog có thể không có resource mapping. Reconciliation job tìm resource theo operation tag/service ID, xác minh owner và tạo lại mapping. Resource không rõ owner được đưa vào orphan review queue, không tự động xóa.

### 14.5. Điều kiện đóng operation

Operation chỉ `succeeded` khi database tồn tại và đạt health criteria, secret reference/policy được tạo, catalog mapping được lưu và các bước cần thiết hoàn tất. Queue ack sau khi kết quả bền vững được ghi nhận. Nếu một bước chưa hoàn tất, operation phải giữ trạng thái partial/retryable hoặc cần manual intervention.

## 15. Observability cho state, queue và control services

Không thể vận hành dự phòng nếu không biết state đang stale, queue đang backlog hoặc controller không reconcile.

### 15.1. Database indicators

- Replication lag và replica health.
- Primary role, failover event và quorum status.
- Connection pool saturation và transaction latency.
- Error/timeout rate và deadlock.
- Backup age, last successful backup và WAL/binlog archive lag.
- Restore test result và measured recovery duration.
- Storage utilization và growth forecast.

### 15.2. Queue indicators

- Queue depth và oldest message age.
- Consumer lag và processing throughput.
- Retry count, redelivery rate và DLQ size.
- Publish/ack latency và broker replica health.
- Message retention headroom.
- Backpressure/throttle event.

### 15.3. Workflow/controller indicators

- Operation count theo state và age.
- Workflow stuck/expired lease count.
- Reconcile latency và error rate.
- Controller leader changes và lease renewal failures.
- Duplicate operation detection.
- Orphan resource count và reconciliation drift.
- Worker saturation, restart và queue wait time.

### 15.4. SLO theo capability

Đo provisioning API acceptance, operation completion, catalog read availability và deployment control riêng. Một request được `202 Accepted` không có nghĩa operation đã hoàn tất. SLO nên xác định rõ điểm bắt đầu/kết thúc và loại failure được tính.

### 15.5. Alert phải có hành động

Alert như “queue depth cao” nên liên kết dashboard, oldest message age, consumer health, DLQ, runbook throttle/replay và owner. Alert “replication lag cao” cần chỉ rõ primary/replica, RPO risk và runbook failover. Không chỉ page theo CPU khi tín hiệu thực sự là operation backlog hoặc consistency risk.

## 16. Kiểm thử resilience và disaster recovery

Kiểm thử cần xác minh hệ thống phục hồi đúng, không chỉ chứng minh một replica có thể khởi động.

### 16.1. Failure scenarios

- Kill API instance trong lúc nhận request.
- Kill worker sau provider side effect nhưng trước khi persist result.
- Dừng broker leader hoặc làm replica mất quorum.
- Tăng latency và packet loss giữa service và database.
- Failover database primary và kiểm tra fencing.
- Làm policy/identity/secret provider unavailable.
- Restart controller khi đang reconcile resource.
- Restore database về recovery point trước một operation.
- Làm search index mất dữ liệu và rebuild từ source.
- Tạo duplicate/out-of-order message.
- Làm một region mất kết nối với region còn lại.

### 16.2. Chaos engineering có phạm vi

Thử nghiệm cần có hypothesis, blast radius, stop condition, owner và rollback. Bắt đầu ở staging hoặc một nhóm consumer nhỏ. Không gây lỗi production diện rộng chỉ để xác nhận dashboard có alert.

### 16.3. Disaster recovery exercise

Định kỳ thực hiện bài tập restore database, promote standby, replay queue, rebuild index và reconcile external resources. Ghi thời gian thực tế, dữ liệu mất/khôi phục, bước thủ công và điểm chưa đạt RPO/RTO.

### 16.4. Kiểm thử sau thay đổi kiến trúc

Thay đổi broker topology, database version, queue retention, workflow schema hoặc controller leader election có thể làm thay đổi semantics recovery. Cần chạy lại test liên quan sau các thay đổi này.

## 17. Những sai lầm thường gặp

- **Coi replica là backup:** thao tác xóa nhầm hoặc corruption được replicate sang replica. Cần backup độc lập và PITR.
- **Không phân biệt authoritative state với cache:** restore sai nguồn hoặc dùng stale projection để cấp resource. Gắn ownership và rebuild path.
- **Retry mọi message vô hạn:** tạo retry storm và làm provider quá tải. Phân loại lỗi, backoff, giới hạn attempt và DLQ.
- **Giả định exactly-once end-to-end:** external API có thể thực hiện side effect trước khi response mất. Dùng idempotency và reconciliation.
- **Ghi database rồi publish queue riêng:** crash ở giữa làm mất event. Dùng transactional outbox.
- **Không fencing primary cũ:** split-brain và hai writer cùng hoạt động. Dùng quorum/lease/fencing phù hợp.
- **Reset workflow về pending sau restart:** operation đã tạo resource có thể chạy lại. Lưu checkpoint và query provider state.
- **Scale mọi worker chung một pool:** job không critical chiếm hết capacity. Tách queue/pool theo capability và priority.
- **Fail-open khi policy service lỗi:** thao tác không được authorize có thể đi qua. Định nghĩa degraded policy behavior rõ.
- **Restore database mà không reconcile provider:** resource tồn tại nhưng catalog không biết hoặc ngược lại. Reconcile trước khi mở write path.
- **Chọn active-active mà không có conflict model:** state divergence và duplicate operation. Xác định writer/partition/consistency trước.
- **Không kiểm thử restore:** backup có thể hỏng hoặc thiếu key/config. Restore định kỳ và đo RTO thực tế.
- **Chỉ theo dõi CPU và memory:** bỏ qua queue age, replication lag và operation stuck. Dùng chỉ số theo capability.

## 18. Checklist thiết kế dự phòng cho IDP control plane

Trước khi đưa một control-plane capability vào production, hãy xác nhận:

- [ ] Đã lập bản đồ API, database, queue, workflow, controller, identity và external dependencies.
- [ ] State được phân loại thành authoritative, derived, ephemeral, operation, queue và audit data.
- [ ] Có source of truth và rebuild path rõ cho từng read model/cache.
- [ ] RPO/RTO/SLO được xác định theo capability và criticality.
- [ ] Database có HA topology, quorum/fencing và connection failover behavior.
- [ ] Có backup độc lập, PITR, immutable/isolated copy và restore test.
- [ ] Backup/restore có quyền và key recovery được kiểm soát.
- [ ] Queue có durability, replication, ack semantics, retention và capacity headroom.
- [ ] Consumer idempotent; có retry/backoff, DLQ và replay procedure.
- [ ] Transactional outbox/inbox được dùng khi cần đảm bảo state-event consistency.
- [ ] Operation state machine có checkpoint, lease, timeout và compensation.
- [ ] Worker restart không tạo side effect trùng; provider state được reconcile trước retry.
- [ ] Controller có leader/fencing hoặc sharding strategy phù hợp.
- [ ] Reconcile loop idempotent và không reset desired state khi lỗi tạm thời.
- [ ] Degraded mode/read-only behavior được định nghĩa theo dependency failure.
- [ ] Failover có quy trình fence, promote, verify, traffic switch và failback.
- [ ] External resource reconciliation được thực hiện sau database restore.
- [ ] Metrics theo dõi replication lag, backup age, queue age, DLQ, stuck operation và reconcile latency.
- [ ] Có failure injection, chaos test và disaster recovery exercise định kỳ.
- [ ] Runbook, owner, escalation và communication path được duy trì.

Thiết kế dự phòng cho dữ liệu trạng thái, hàng đợi và dịch vụ điều khiển giúp IDP tiếp tục điều phối an toàn khi một thành phần bị lỗi. Database HA bảo vệ khả năng phục vụ nhưng cần backup và restore test để chống mất dữ liệu; queue bền vững cần idempotency và reconciliation để xử lý message lặp hoặc side effect không rõ; controller và worker cần state machine, lease và fencing để tiếp tục công việc mà không tạo thay đổi trùng. Khi RPO/RTO, failure domains, degraded mode và recovery runbook được xác định theo từng capability, đội nền tảng có thể khôi phục control plane có kiểm chứng và giữ cho tài nguyên thực tế nhất quán với trạng thái mà IDP quản lý.
