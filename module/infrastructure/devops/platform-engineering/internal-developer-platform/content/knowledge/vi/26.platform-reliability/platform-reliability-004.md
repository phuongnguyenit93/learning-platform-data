# Thiết kế dự phòng cho dữ liệu trạng thái, hàng đợi và dịch vụ điều khiển

Một developer gửi yêu cầu cấp PostgreSQL qua Internal Developer Platform (IDP). Portal trả về request ID và workflow chuyển sang QUEUED. Cloud provider tạo database thành công, nhưng workflow engine khởi động lại trước khi ghi nhận provider resource ID vào kho trạng thái. Khi worker chạy lại, nó không biết database đã tồn tại nên gửi lệnh tạo lần nữa. Kết quả là hai database được cấp, một database không được catalog quản lý và chi phí bắt đầu tăng. Trong một sự cố khác, portal và API vẫn hoạt động nhưng queue broker mất dữ liệu đã xác nhận, khiến hàng trăm yêu cầu provisioning biến mất khỏi trạng thái theo dõi.

Những tình huống này cho thấy độ sẵn sàng của IDP không chỉ phụ thuộc vào số replica của API. Nền tảng còn phải bảo vệ **dữ liệu trạng thái**, **hàng đợi công việc** và **dịch vụ điều khiển**. Nếu API sống nhưng trạng thái workflow mất, hệ thống có thể tạo tài nguyên trùng hoặc bỏ sót cleanup. Nếu queue còn dữ liệu nhưng không có worker điều phối, backlog có thể không được xử lý. Nếu control service phục hồi nhưng không xác định được thao tác nào đã hoàn tất, retry có thể làm hỏng trạng thái thực tế.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn. Service catalog, workflow orchestrator, policy engine, template registry, provisioning controllers và deployment services đều duy trì trạng thái cần được bảo vệ. Bài học này trình bày cách phân loại dữ liệu, thiết kế high availability (HA) và disaster recovery (DR), bảo vệ queue, tránh split brain, phục hồi control services, xác định RPO/RTO, kiểm thử restore và điều phối recovery an toàn.

Các sơ đồ, cấu hình, số liệu và ngưỡng trong bài là ví dụ học tập. Thiết kế thực tế cần dựa trên datastore/broker cụ thể, topology, consistency model, provider contract, security requirements, chi phí và khả năng vận hành của tổ chức. HA không thay thế backup; replication không tự bảo đảm dữ liệu có thể restore; retry không tự bảo đảm thao tác an toàn.

## 1. Ba lớp cần dự phòng

IDP có thể chia thành ba lớp reliability liên quan chặt chẽ:

1. **State data:** dữ liệu mô tả service, resource, workflow, policy, ownership, deployment và kết quả thực thi.
2. **Queues and event transport:** nơi lưu và chuyển các yêu cầu, sự kiện, retry, reconciliation và notification giữa các thành phần.
3. **Control services:** API, orchestrator, controllers, policy evaluators, catalog services, schedulers và workers điều phối thay đổi.

| Lớp | Ví dụ | Rủi ro khi mất | Kết quả cần bảo vệ |
|---|---|---|---|
| State data | Service catalog, workflow DB, resource inventory | Mất nguồn sự thật hoặc trạng thái tiến trình | Khôi phục được state đúng và có thể đối soát |
| Queue/event | Provisioning queue, deployment events, cleanup jobs | Job biến mất, trùng, sai thứ tự hoặc bị kẹt | Delivery semantics rõ và replay an toàn |
| Control services | IDP API, orchestrator, controllers, policy service | Developer không thể thay đổi hoặc reconcile | Có thể failover, khởi động lại và tiếp tục công việc |
| Runtime dependencies | Database, Kubernetes, secrets, Git/provider APIs | Workflow không thể hoàn tất | Bảo vệ serving và có recovery path |
| Recovery evidence | Backups, snapshots, audit, manifests | Không biết phải khôi phục gì và tới thời điểm nào | Restore có kiểm chứng và có thể giải trình |

### 1.1. Phân biệt HA, backup và DR

- **High availability (HA):** giảm gián đoạn khi một instance, node hoặc zone lỗi; thường dựa trên replica, failover và health detection.
- **Backup:** tạo bản sao có thể khôi phục từ xóa nhầm, corruption, ransomware hoặc lỗi logic.
- **Disaster recovery (DR):** khôi phục dịch vụ và dữ liệu sau sự cố lớn như mất region, tài khoản cloud hoặc control environment.
- **Business continuity:** duy trì các chức năng quan trọng trong khi phục hồi đầy đủ.

Replica có thể sao chép cả thao tác xóa nhầm hoặc dữ liệu bị mã hóa bởi attacker. Vì vậy, HA không thay backup. Snapshot không bảo đảm ứng dụng có thể khởi động từ snapshot; cần restore test. DR không chỉ là có một region dự phòng mà còn cần identity, keys, network, DNS, artifact, secrets và quy trình chuyển đổi.

### 1.2. Xác định điều gì phải tiếp tục

Trong outage, có thể ưu tiên:
- Đọc catalog và trạng thái service.
- Duy trì workflow đã accepted.
- Ngăn tạo resource trùng.
- Tiếp tục cleanup an toàn.
- Cho phép rollback hoặc emergency action đã được kiểm soát.
- Tạm dừng request thay đổi mới nếu state không đủ tin cậy.

Không phải mọi capability đều phải hoạt động đầy đủ trong disaster. Quan trọng là không mất dữ liệu đã cam kết, không tạo side effect không kiểm soát và thông báo rõ phần nào đang degraded.

## 2. Phân loại dữ liệu trạng thái trước khi chọn datastore

Không phải mọi state đều có cùng mức độ quan trọng hoặc cách phục hồi.

| Data class | Ví dụ | Nguồn sự thật | Có thể tái tạo? | Yêu cầu dự phòng |
|---|---|---|---|---|
| Identity/ownership | Service ID, team owner, tenant mapping | Catalog/IAM source | Một phần | Backup, audit, strict access |
| Resource inventory | Provider resource IDs, environment, bindings | Catalog + provider reconciliation | Có thể đối soát nhưng không suy đoán | Durable state và reconciliation |
| Workflow state | Current step, attempts, terminal status | Workflow store | Không luôn tái tạo chính xác | Durable transaction/state history |
| Queue state | Pending commands/events | Broker + outbox/inbox | Có thể tái phát từ source nếu có | Replication, retention, replay |
| Policy/config | Version, approval, policy epoch | Policy/config registry | Có thể lấy từ version control nhưng cần integrity | Signed version, backup, rollback |
| Deployment state | Desired version, artifact digest, rollout | Git/deployment controller/runtime | Một phần | Versioned desired state và actual-state reconciliation |
| Secrets/keys | Credential material, encryption keys | Secret manager/KMS | Không thể tự tái tạo giá trị cũ | Encrypted backup, access separation, rotation |
| Audit history | Actor, action, decision, timestamp | Immutable audit store | Không dễ tái tạo | Retention, integrity, isolated backup |
| Derived view/cache | Search index, dashboard projection | Primary catalog/event source | Thường có | Rebuild procedure và freshness marker |
| Temporary state | Locks, leases, short-lived tokens | Coordination service | Thường tái cấp được | TTL, fencing và safe expiry |

### 2.1. Source of truth và derived projection

Một service catalog có thể lưu dữ liệu chính trong relational database và đẩy event sang search index. Search index là projection để truy vấn nhanh, không nhất thiết là nguồn sự thật. Khi index bị mất, có thể rebuild từ primary store và event log. Nếu cả primary store lẫn event history đều mất, projection không đủ để phục hồi owner, dependency hoặc resource identity một cách đáng tin cậy.

Mỗi dataset cần ghi rõ:
- Authoritative source.
- Consumer/projection.
- Version/schema.
- Rebuild procedure.
- Retention và backup policy.
- Owner chịu trách nhiệm.
- Cách xác định freshness/completeness.

### 2.2. Phân biệt dữ liệu có thể tái tạo và không thể tái tạo

Ví dụ:
- Dashboard cache có thể rebuild từ metrics backend.
- Catalog search index có thể rebuild từ catalog database.
- Workflow step history có thể cần audit/event store để biết thao tác nào đã chạy.
- Secret plaintext thường không thể suy ra từ hash hoặc reference.
- Provider resource ID cần lưu hoặc có khả năng discover/ reconcile từ provider.
- Approval record cần giữ actor, policy version và thời điểm để audit.

Đừng gọi dữ liệu là “rebuildable” chỉ vì có thể chạy lại một script. Rebuild phải bảo toàn identity, ownership, side effects, audit và security semantics.

## 3. Đặt RPO và RTO theo từng data/service class

**Recovery Point Objective (RPO)** là lượng dữ liệu tối đa có thể chấp nhận mất, biểu diễn bằng thời gian. **Recovery Time Objective (RTO)** là thời gian tối đa mục tiêu để khôi phục capability sau outage. Hai mục tiêu khác nhau và cần gắn với service/data class.

| Capability | RPO ví dụ | RTO ví dụ | Lý do |
|---|---:|---:|---|
| Service catalog primary | 5 phút | 30 phút | Mất owner/resource metadata ảnh hưởng nhiều service |
| Workflow state | 0–1 phút hoặc durable commit | 15 phút | Tránh mất side effect đang chạy |
| Provisioning queue | 0 cho acknowledged durable messages theo contract | 15 phút | Không làm mất request đã accepted |
| Search projection | 1 giờ | 2 giờ | Có thể rebuild từ primary |
| Template registry | 1 giờ | 1 giờ | Có thể khôi phục từ versioned source |
| Audit history | Theo compliance contract, có thể gần 0 | Theo incident process | Cần integrity và truy vết |
| Secret metadata/keys | Theo KMS recovery contract | Theo security tier | Mất key có thể khiến backup không đọc được |
| Dashboard cache | 1 ngày | 4 giờ | Có thể tái tạo từ nguồn khác |

Các giá trị chỉ minh họa. RPO=0 không thể chỉ ghi trong tài liệu; phải xác định durability acknowledgement, replication mode, failure scope và semantics của commit. RTO phải tính cả detection, decision, restore, validation, DNS/traffic switch và reconciliation, không chỉ thời gian database process khởi động.

### 3.1. Chọn mục tiêu theo business impact

Câu hỏi:
- Nếu mất 5 phút workflow events, có thể tạo resource trùng không?
- Nếu catalog mất 30 phút thay đổi gần nhất, service owner hoặc tenant mapping có sai không?
- Nếu queue mất job cleanup, tài nguyên có phát sinh chi phí hoặc rủi ro bảo mật?
- Nếu audit mất event, có vi phạm điều tra hoặc compliance?
- Nếu search index mất, developer có thể truy vấn primary store tạm thời không?

Một RPO/RTO chung cho toàn IDP thường không phản ánh đúng mức criticality.

### 3.2. RTO thực tế là tổng nhiều giai đoạn

\[
T_{\text{recovery}} =
T_{\text{detect}} +
T_{\text{decide}} +
T_{\text{restore}} +
T_{\text{validate}} +
T_{\text{reconcile}} +
T_{\text{switch}}
\]

Nếu restore database mất 10 phút nhưng đối soát provider resource mất 2 giờ, RTO của provisioning capability không phải 10 phút.

## 4. Thiết kế HA cho state stores

Chọn datastore theo consistency, transaction, write pattern, query, durability và operational skills. Không chọn chỉ vì có nút “multi-AZ”.

### 4.1. Các pattern phổ biến

| Pattern | Ưu điểm | Rủi ro/đánh đổi |
|---|---|---|
| Single primary + synchronous standby | Failover với RPO thấp | Write latency, quorum/availability trade-off |
| Multi-node quorum cluster | Chịu lỗi node theo quorum | Cần hiểu majority, split brain và topology |
| Multi-region active-passive | DR rõ, có thể cô lập region | Replication lag và failover complexity |
| Multi-region active-active | Local write/read và geographic availability | Conflict resolution, consistency và fencing khó |
| Managed database HA | Giảm toil vận hành | Phải hiểu provider SLA, failover behavior và export |
| Append-only event store + projection | Replay/rebuild projection | Schema evolution và retention/cost |

### 4.2. Synchronous và asynchronous replication

- **Synchronous replication:** commit thường chờ replica xác nhận theo durability contract. Giảm data loss nhưng có thể tăng latency hoặc mất write availability khi quorum/replica không đủ.
- **Asynchronous replication:** primary có thể commit trước khi replica nhận dữ liệu. Latency thấp hơn, nhưng failover có thể mất các commit gần nhất.

Cần xác minh semantics của datastore: “replica acknowledged” có nghĩa đã flush disk, ghi vào WAL, hay chỉ nhận vào memory? Managed service có thể có nhiều mức durability. Hãy dùng tài liệu và failure test của đúng sản phẩm.

### 4.3. Quorum và failure domains

Trong hệ thống quorum, cần majority để tiến hành một số thao tác. Ba node đặt cùng một rack không bảo vệ trước mất rack. Phân bố node theo AZ/zone và network path; đảm bảo failure domain thực sự độc lập.

Không ép cluster tiếp tục ghi khi không còn quorum bằng cách tạo primary thứ hai. Điều đó có thể dẫn tới split brain và divergent writes.

### 4.4. Transaction boundary

Một workflow update có thể cần ghi:
1. Workflow state.
2. Resource operation intent.
3. Outbox event.

Nếu ba thao tác không atomic, process crash có thể tạo state “RUNNING” nhưng không có event để worker xử lý. Dùng transaction phù hợp, outbox pattern hoặc reconciliation để bảo đảm state và event có thể được đối soát.

## 5. Backup: bảo vệ trước corruption và thao tác sai

Một backup tốt cần có:
- Full/incremental snapshot hoặc base backup.
- Transaction log/WAL/binlog archive nếu cần point-in-time recovery.
- Encryption at rest và in transit.
- Key recovery plan độc lập.
- Retention/immutability phù hợp.
- Access tách biệt với production administrator.
- Cross-account hoặc cross-region copy khi cần.
- Backup catalog, timestamps, checksums và restore instructions.

### 5.1. Snapshot không phải restore proof

Một snapshot có thể thành công nhưng:
- Thiếu transaction log để restore tới thời điểm cần.
- Key encryption không còn truy cập.
- Schema/version không tương thích.
- Restore tạo database nhưng application không khởi động.
- Data corruption đã tồn tại trước snapshot.
- Replica đã sao chép nhầm thao tác xóa.
- Backup account có quyền bị compromise cùng production.

Vì vậy, phải kiểm thử restore định kỳ, đo RTO thực tế và xác minh data integrity.

### 5.2. Point-in-time recovery

Với datastore hỗ trợ log-based recovery:
1. Chọn base backup hợp lệ.
2. Xác minh log chain liên tục.
3. Chọn target timestamp trước khi corruption/deletion xảy ra.
4. Restore vào isolated environment.
5. Kiểm tra schema, counts, checksums và referential integrity.
6. Chạy application compatibility checks.
7. Quyết định cutover theo incident plan.

Không restore trực tiếp đè production trước khi hiểu blast radius và có bản bảo toàn hiện trạng để điều tra.

### 5.3. Backup của state không chỉ là database

IDP có thể cần backup:
- Database/catalog/workflow stores.
- Queue/event logs và dead-letter stores.
- Object storage chứa artifacts/config.
- Policy/template registry.
- KMS/secret metadata và recovery materials theo quy trình bảo mật.
- Audit logs.
- DNS/network/identity configuration.
- IaC và deployment manifests.

Không lưu secret plaintext vào cùng backup không bảo vệ; cần encryption, key custody và access separation.

## 6. Disaster recovery: region, account và identity

DR lớn hơn database replication. Một region có thể mất cùng lúc compute, network, KMS endpoint, private DNS và provider API access.

### 6.1. DR topology

| Topology | Mô tả | Phù hợp khi |
|---|---|---|
| Backup/restore | Khôi phục tại region khác sau disaster | RTO dài hơn, chi phí thấp |
| Pilot light | Một phần hạ tầng/identity/network đã sẵn sàng | Muốn giảm thời gian khởi động |
| Warm standby | Control services và datastore replica chạy ở quy mô nhỏ | RTO trung bình/thấp |
| Hot standby | Stack dự phòng sẵn sàng nhận traffic | Critical capability, chi phí cao |
| Active-active | Nhiều region cùng phục vụ | Cần latency/availability cao và có conflict model |

Không chọn topology theo nhãn. Đo thời gian thực tế để phục hồi DNS, secrets, identity, certificates, queue, worker, provider access và data consistency.

### 6.2. Tách blast radius của backup và recovery

- Dùng backup account/project có quyền riêng.
- Hạn chế production workload sửa/xóa backup.
- Bảo vệ encryption keys và recovery credentials.
- Immutable/WORM retention khi phù hợp.
- Alert khi backup bị xóa, policy thay đổi hoặc job không chạy.
- Có break-glass access được diễn tập và audit.
- Kiểm tra khả năng restore khi identity provider chính không sẵn sàng.

### 6.3. Active-active không tự động tốt hơn

Active-active có thể cần xử lý:
- Hai region cùng tạo resource cho một request.
- Catalog write conflict.
- Workflow lease bị cấp đồng thời.
- Sequence/event ordering khác nhau.
- Duplicate provisioning.
- Policy version không đồng bộ.
- Region partition nhưng cả hai phía vẫn nhận write.

Nếu domain không có conflict-resolution semantics rõ, active-passive có thể an toàn hơn.

## 7. Split brain, leader election và fencing

Split brain xảy ra khi hai node/region cùng tin mình là leader và cùng ghi vào state hoặc thực hiện side effects.

### 7.1. Vì sao leader lease thôi chưa đủ?

Một worker có thể mất kết nối tới coordinator, lease hết hạn, worker khác được bầu làm leader. Worker cũ có thể vẫn đang chạy và tiếp tục gọi provider. Nếu không có fencing, cả hai có thể thực hiện cùng một thao tác.

### 7.2. Fencing token

Mỗi lần cấp lease/leadership có một epoch hoặc fencing token tăng đơn điệu. Downstream state store/provider adapter kiểm tra token và từ chối token cũ hơn. Chỉ kiểm tra lease ở client là chưa đủ nếu client cũ bị partition nhưng vẫn gửi side effect.

~~~text
Leader A receives fencing token 41
Leader A pauses / network partition
Lease expires
Leader B receives fencing token 42
Leader B executes operation with token 42
Leader A resumes and sends operation with token 41
State boundary rejects token 41 as stale
~~~

Không phải mọi cloud provider API đều hỗ trợ fencing token. Khi không thể truyền fencing tới downstream, cần dùng idempotency keys, single-writer ownership, provider-side conditional operations và reconciliation.

### 7.3. Lock/lease semantics

- Lease duration lớn hơn heartbeat jitter nhưng đủ ngắn để failover.
- Renewal có timeout và monotonic clock phù hợp.
- Lease owner có identity duy nhất.
- Epoch không bị reset khi failover.
- Side effect kiểm tra fencing/ownership.
- Stale leader không được tự gia hạn sau partition.
- Recovery ghi audit và phát hiện duplicate attempts.

## 8. Dự phòng durable queues

Queue trong IDP có thể chứa provisioning, deployment, cleanup, approval notification, catalog reconciliation và scheduled jobs. Mất queue có thể làm mất intent; duplicate hoặc sai thứ tự có thể tạo side effect nguy hiểm.

### 8.1. Delivery semantics

| Semantics | Ý nghĩa | Hệ quả |
|---|---|---|
| At-most-once | Message tối đa một lần, có thể mất | Không phù hợp cho intent quan trọng nếu không có source khác |
| At-least-once | Có thể delivery nhiều lần | Consumer phải idempotent |
| Effectively-once | Hệ thống phối hợp dedup/idempotency để đạt hiệu ứng một lần | Cần state và key bền vững |
| Exactly-once | Guarantee trong phạm vi được định nghĩa cụ thể | Không suy rộng qua mọi external side effect |

Không hứa “exactly once” cho workflow gọi nhiều provider nếu provider không tham gia transaction. Thực tế thường dùng at-least-once delivery cộng idempotent operations và reconciliation.

### 8.2. Acknowledgement và durability

Một message chỉ nên được ACK khi:
- Consumer đã xử lý và persist outcome phù hợp; hoặc
- Work đã được chuyển an toàn sang durable state khác.

Nếu ACK ngay khi nhận vào memory rồi process crash, message có thể mất. Nếu ACK sau side effect nhưng trước khi persist state, retry có thể tạo duplicate. Cần thiết kế transaction boundary hoặc outbox/inbox.

### 8.3. Queue replication và retention

Xác định:
- Replication factor/quorum.
- Durable publish acknowledgement.
- Message retention/TTL.
- Maximum message size.
- Disk capacity and alert thresholds.
- Consumer offset/checkpoint durability.
- Replication lag and failover semantics.
- Cross-zone/region replication.
- Backup/export và replay window.

Queue replicated vẫn có thể mất message nếu retention hết, operator xóa topic hoặc producer không kiểm tra publish result.

## 9. Outbox, inbox và idempotency để không mất hoặc nhân đôi workflow

### 9.1. Transactional outbox

Khi API nhận request, ghi workflow state và outbox record trong cùng transaction. Một relay đọc outbox và publish message. Nếu relay crash sau publish nhưng trước khi đánh dấu sent, nó có thể publish lại; consumer phải deduplicate.

~~~mermaid
sequenceDiagram
    participant API as IDP API
    participant DB as State DB
    participant Relay as Outbox Relay
    participant Q as Durable Queue
    participant Worker as Workflow Worker
    API->>DB: Transaction: workflow + outbox
    DB-->>API: Commit accepted request
    Relay->>DB: Read unsent outbox rows
    Relay->>Q: Publish event with event ID
    Q-->>Relay: Durable acknowledgement
    Relay->>DB: Mark outbox delivered
    Q->>Worker: Deliver message (at least once)
    Worker->>DB: Inbox/dedup + state transition
    Worker->>Worker: Execute idempotent step
~~~

### 9.2. Consumer inbox/dedup

Consumer có thể lưu event ID đã xử lý cùng transaction với state transition. Nếu event đến lần nữa, consumer nhận ra duplicate và không thực hiện side effect lại. Dedup record cần retention dài hơn maximum replay/retry horizon.

### 9.3. Idempotency key theo logical operation

Một provisioning request nên có stable idempotency key, ví dụ theo tenant + request ID + operation type. Không dùng timestamp ngẫu nhiên mỗi lần retry. Provider resource name/tag có thể mang correlation reference để reconciliation tìm resource đã tạo.

### 9.4. External side effects

Nếu provider không hỗ trợ idempotency:
- Kiểm tra resource tồn tại trước khi tạo.
- Dùng deterministic resource name/tag nếu policy cho phép.
- Lưu provider operation ID.
- Dùng conditional create/update.
- Reconcile trước khi retry.
- Đưa vào NEEDS_ATTENTION nếu không thể xác định kết quả.

## 10. Ordering, partitioning và workflow dependencies

Không phải mọi message cần global ordering. Global order có thể giảm throughput và tăng blast radius. Thường chỉ cần ordering theo logical entity/resource.

| Ordering scope | Ví dụ | Rủi ro nếu sai thứ tự |
|---|---|---|
| Per service | Register → deploy → retire | Deploy trước register hoặc update sau retire |
| Per resource | Create → bind secret → delete | Bind vào resource đã xóa |
| Per environment | Promote version 8 → version 9 | Version cũ ghi đè version mới |
| Per workflow | Step A → Step B → verify | B chạy trước A |
| Global | Ít khi cần | Head-of-line blocking |

Partition key cần chọn để giữ ordering trong scope cần thiết và phân bố tải hợp lý. Một key quá tập trung có thể tạo hot partition; key quá phân tán có thể làm mất ordering.

### 10.1. Version và compare-and-set

State transition nên kiểm tra version/expected state. Ví dụ worker chỉ chuyển workflow từ QUEUED sang RUNNING nếu version còn khớp; stale message không thể ghi đè terminal state. Dùng optimistic concurrency, compare-and-set hoặc transaction tùy datastore.

### 10.2. Delayed và scheduled messages

Một scheduled cleanup job có thể được gửi lại sau khi worker failover. Message nên mang due time, resource lifecycle version và idempotency key. Trước khi xóa, consumer kiểm tra resource còn thuộc preview đã hết TTL hay đã được gia hạn.

## 11. Retry, backpressure, dead-letter và replay

Retry có thể giúp vượt qua lỗi tạm thời, nhưng retry không giới hạn làm queue và provider sụp đổ nặng hơn.

### 11.1. Retry policy

- Phân loại retryable vs terminal errors.
- Exponential backoff với jitter.
- Maximum attempts và total retry duration.
- Deadline theo journey.
- Per-provider concurrency/rate limit.
- Circuit breaker khi dependency degraded.
- Không retry authorization deny hoặc invalid input vô hạn.
- Không retry side effect không idempotent khi outcome chưa rõ.

### 11.2. Backpressure

Khi worker không xử lý kịp:
- Giới hạn producer admission/concurrency.
- Giữ queue bounded theo storage budget.
- Ưu tiên critical recovery/cleanup theo policy.
- Trả trạng thái QUEUED với age/estimate nếu chấp nhận.
- Từ chối sớm request mới nếu không thể bảo đảm deadline.
- Bảo vệ provider rate limit.
- Cảnh báo oldest age, backlog growth và disk usage.

Queue depth không đủ; đo oldest message age và deadline breach.

### 11.3. Dead-letter queue (DLQ)

Đưa message vào DLQ khi:
- Retry budget hết.
- Payload/schema không hợp lệ.
- Consumer gặp lỗi terminal.
- Không thể xử lý an toàn sau nhiều lần.
- Message hết hạn theo contract.

DLQ cần:
- Owner và reason code.
- Original message ID và workflow correlation.
- Timestamp, attempt count và failure context đã được redact.
- Retention và access policy.
- Replay authorization và audit.
- Dashboard về age/volume.
- Quy trình sửa nguyên nhân trước replay.

Không replay hàng loạt DLQ khi chưa hiểu side effect; có thể tạo lại resource, gửi notification trùng hoặc ghi đè state mới.

## 12. Backup và DR cho queue/event data

Queue durability không tự giải quyết mọi disaster. Cần quyết định event nào là nguồn sự thật và event nào chỉ là transport.

- Nếu workflow state + outbox là source of truth, queue có thể được rebuild từ outbox chưa delivered.
- Nếu queue là nơi duy nhất lưu message đã ACK, cần replication/backup phù hợp với RPO.
- Nếu event log là audit source, cần retention/integrity và backup độc lập.
- Nếu consumer offsets mất, replay có thể tạo duplicate; dedup store phải còn.
- Nếu queue được restore từ snapshot, cần biết snapshot thời điểm nào và consumer offset tương ứng.

### 12.1. Recovery sequence cho queue

1. Xác minh broker cluster và storage.
2. Xác định committed/durable offsets.
3. Khôi phục topic/partition metadata.
4. Khôi phục consumer groups/checkpoints nếu phù hợp.
5. Đối soát outbox/inbox và workflow state.
6. Rebuild hoặc replay message theo batch nhỏ.
7. Giới hạn concurrency để tránh provider overload.
8. Theo dõi duplicate, DLQ, oldest age và side effects.
9. Xác minh terminal outcomes và catalog consistency.

Không khôi phục queue và consumer offsets độc lập mà không kiểm tra mối quan hệ; có thể skip hoặc replay message.

## 13. Control services: stateless replicas và stateful coordination

API service nên stateless khi có thể: request state bền vững ở datastore, session/identity được quản lý phù hợp, instance có thể thay thế. Điều này giúp scale và failover dễ hơn.

| Component | Pattern dự phòng | State cần bảo vệ |
|---|---|---|
| Portal/API gateway | Multi-replica, health-based routing | Session/config externalized |
| Catalog API | Multi-replica + HA datastore | Service/resource records |
| Workflow orchestrator | Multiple replicas + leader/partition ownership | Workflow DB, leases, event state |
| Worker pool | Horizontal replicas + durable queue | Attempt/idempotency state |
| Policy service | Replicas + signed policy bundle/cache | Policy version/epoch |
| Template registry | Replicas/read cache | Immutable versioned templates |
| Scheduler | Leader election/partitioned schedule | Schedule cursor/last-run state |
| Reconciliation controller | Multiple workers with leases/fencing | Desired/actual resource inventory |
| Secret broker | HA service + KMS dependency | Key metadata, audit and rotation state |

### 13.1. Stateless không có nghĩa không có state

Một API replica có thể không lưu session local nhưng vẫn cần:
- Request idempotency.
- Workflow state transaction.
- Rate limit/quota counters.
- Authorization context.
- Correlation metadata.

Đưa state ra ngoài chỉ chuyển bài toán reliability sang datastore/queue/cache. Các dependency đó phải có HA, timeout và failure semantics.

### 13.2. Leader election

Các component cần singleton behavior như scheduler hoặc controller có thể dùng leader election. Cần lease, fencing, durable checkpoint và safe takeover. Nhiều replica chạy cùng lúc không nhất thiết xấu nếu operations idempotent và partitioned; một leader duy nhất cũng không tự đảm bảo không split brain.

### 13.3. Health checks và readiness

- Liveness chỉ xác nhận process có thể tiến triển.
- Readiness xác nhận instance có thể nhận loại traffic tương ứng.
- Dependency health được đo riêng.
- Không đánh dấu tất cả replicas unready chỉ vì một optional backend lỗi.
- Không cho replica nhận write nếu chưa xác định ownership/lease.
- Startup cần load state/config và validate schema trước khi nhận traffic.

## 14. Reconciliation: khôi phục desired state và actual state

IDP điều khiển cloud/Kubernetes providers, nhưng provider có thể thực hiện side effect trước khi workflow state được ghi. Reconciliation giúp phát hiện và sửa chênh lệch.

### 14.1. Desired vs actual state

- **Desired state:** catalog/workflow nói resource cần tồn tại với config/version nào.
- **Actual state:** provider đang có resource nào, trạng thái và metadata nào.
- **Observed state:** lần cuối controller đọc provider state.
- **Reconciled state:** kết quả so sánh và action đã được xác minh.

Một controller nên:
1. Đọc desired state/version.
2. Đọc actual state từ provider.
3. Tính diff.
4. Kiểm tra policy và ownership.
5. Thực hiện một action idempotent.
6. Xác minh postcondition.
7. Persist outcome và next reconcile time.

### 14.2. Không tự động xóa orphan khi thiếu bằng chứng

Một resource không có catalog record có thể là orphan, nhưng cũng có thể là resource vừa được tạo và workflow chưa kịp commit. Cleanup phải dùng grace period, owner/tenant tags, audit và safe discovery. Với resource nhạy cảm, chuyển NEEDS_ATTENTION để review thay vì xóa ngay.

### 14.3. Drift và duplicate detection

Phát hiện:
- Provider resource không có catalog mapping.
- Catalog record trỏ tới resource không tồn tại.
- Hai resources cùng idempotency/correlation reference.
- Desired config khác actual config.
- Workflow terminal nhưng provider operation còn pending.
- Secret binding không khớp resource lifecycle.

Reconciliation phải tạo finding có owner và audit, không âm thầm ghi đè dữ liệu nguồn.

## 15. HA cho policy, template, catalog và scheduler

Mỗi control service có pattern dự phòng riêng.

### 15.1. Policy service

- Replicate policy bundle theo version.
- Ký hoặc verify integrity.
- Cache local có TTL và policy epoch.
- Fail behavior theo action/data class.
- Có emergency revocation path.
- Không cho replica stale trở thành authority khi epoch đã bị thu hồi.

### 15.2. Template registry

- Template immutable/versioned.
- Cache read-only ở region/runner.
- Artifact digest/signature.
- Deprecation window.
- Không tải template mutable mới nhất trong lúc create workflow nếu cần reproducibility.
- Giữ bản version dùng khi workflow bắt đầu.

### 15.3. Service catalog

- Primary database HA và backup.
- Read replicas/cache với freshness indicator.
- Transactional outbox cho catalog events.
- Search projection rebuildable.
- Optimistic concurrency cho owner/lifecycle updates.
- Audit cho destructive changes.

### 15.4. Scheduler

- Persist schedule definitions và next-run cursor.
- Leader/partition ownership có fencing.
- Idempotent run IDs theo schedule + scheduled time.
- Misfire policy: skip, catch-up hoặc coalesce.
- Catch-up rate limit sau outage.
- Không chạy hàng nghìn job cũ cùng lúc khi scheduler phục hồi.

## 16. Multi-AZ và multi-region: thiết kế theo failure domain

Một kiến trúc có thể có:
- API replicas ở nhiều AZ.
- Database quorum hoặc managed HA across AZ.
- Queue partitions/replicas across AZ.
- Workers phân bố theo zone.
- Object storage có versioning/replication.
- Backup ở account/region độc lập.
- DR control services ở region khác.

~~~mermaid
flowchart TB
    subgraph REGION_A["Primary region"]
      LB["Global / regional routing"]
      subgraph AZ_A["Zone A"]
        API_A["IDP API replica"]
        W_A["Workflow worker"]
        Q_A["Queue replica"]
      end
      subgraph AZ_B["Zone B"]
        API_B["IDP API replica"]
        W_B["Workflow worker"]
        Q_B["Queue replica"]
      end
      DB_A["State DB primary/quorum"]
      LB --> API_A
      LB --> API_B
      API_A --> DB_A
      API_B --> DB_A
      W_A --> Q_A
      W_B --> Q_B
    end
    subgraph REGION_B["Recovery region"]
      API_DR["Warm standby control services"]
      DB_DR["Replicated / restorable state"]
      Q_DR["Queue recovery / replay"]
    end
    DB_A -. "replication / backup" .-> DB_DR
    Q_A -. "replication / event recovery" .-> Q_DR
    API_DR --> DB_DR
~~~

Sơ đồ đơn giản hóa. Thực tế cần thể hiện quorum members, broker replication, KMS, identity, network, DNS, artifact registry và ownership. Không giả định mọi dữ liệu có thể multi-write an toàn giữa hai region.

### 16.1. AZ failover

- Health detection không nên quá nhạy gây flapping.
- Traffic routing cần drain connection và preserve session semantics.
- Datastore failover cần fencing old primary.
- Queue leadership/partition ownership cần chuyển an toàn.
- Workers cần resume từ durable checkpoint.
- Capacity còn lại phải chịu được load sau failover.

### 16.2. Region failover

- Quyết định failover có owner/incident commander.
- Xác định replication lag và RPO thực tế.
- Fence primary region nếu có thể còn hoạt động.
- Promote datastore/broker theo runbook.
- Khôi phục KMS/identity/secrets/network.
- Khởi động control services theo dependency order.
- Reconcile provider resources và workflow state.
- Switch DNS/traffic.
- Monitor duplicate/conflict và serving SLI.
- Không tự động failback ngay khi region cũ trở lại.

## 17. Recovery ordering và dependency map

Một thứ tự khôi phục tham khảo:

1. Network, DNS, time synchronization và emergency identity.
2. KMS/encryption keys, secret access và certificate trust.
3. Primary state stores và schema compatibility.
4. Durable queues/event logs và offsets.
5. Catalog/policy/config services.
6. Workflow orchestrator, scheduler và controller.
7. Worker pools và provider integrations.
8. Portal/API read/write traffic.
9. Search projections, dashboards và convenience services.
10. Queue replay, reconciliation và routine operations.

Thứ tự có thể khác theo kiến trúc. Ví dụ worker không nên khởi động trước khi state store và dedup records sẵn sàng; nếu không, nó có thể replay side effect không an toàn. Secret service có thể phải phục hồi trước control services cần credential. Hãy biểu diễn dependency order bằng runbook và test thực tế.

## 18. Capacity, quota và recovery storm

Sau outage, không chỉ cần phục hồi service mà còn cần xử lý backlog. Nếu 100.000 jobs cùng retry, provider API có thể bị throttled; database connection pool có thể cạn; queue disk có thể đầy.

Cần:
- Capacity headroom cho failover.
- Admission control.
- Per-tenant fairness và priority.
- Queue replay rate limit.
- Worker concurrency caps.
- Provider rate budget.
- Jittered retry schedule.
- Separate capacity cho emergency cleanup/revocation.
- Monitoring disk, replication lag và connection pools.

Không tăng worker replicas vô hạn để drain queue. Xác định bottleneck thực tế: broker throughput, provider quota, state DB, CPU, network hay lock contention.

## 19. Security và integrity của state/queue

State và queue có thể chứa dữ liệu nhạy cảm, tenant IDs, resource references, policy decisions và command payloads.

- Encryption at rest/in transit.
- Least-privilege producer/consumer identity.
- Tenant-scoped authorization.
- Schema validation và payload size limits.
- Secret/PII redaction trong DLQ và logs.
- Immutable audit cho destructive/replay actions.
- Message signature/integrity nếu threat model yêu cầu.
- Backup access separation và key rotation.
- Replay approval cho destructive workflow.
- Retention/deletion theo data class.

Một DLQ thường bị bỏ quên nhưng có thể chứa raw request payload. Áp dụng cùng data classification, access, retention và redaction như nguồn ban đầu.

## 20. SLI/SLO cho state stores, queues và control services

Đo availability riêng cho từng layer và end-to-end outcome.

| Capability | SLI | Diagnostic signals |
|---|---|---|
| State store | Successful durable reads/writes theo contract | Replication lag, quorum, disk, connections |
| Backup | Backup success và restore verification | Backup age, log-chain continuity |
| Queue publish | Durable publish acknowledgement | Broker availability, replication, disk |
| Queue processing | Logical jobs hoàn tất đúng hạn | Oldest age, backlog, retries, DLQ |
| Control API | Good authorized requests và latency | 5xx, p95/p99, saturation |
| Orchestrator | Workflow state transitions đúng | Lease, leader changes, transition conflicts |
| Scheduler | Scheduled runs được tạo đúng hạn | Last evaluation, misfires, duplicate runs |
| Reconciliation | Desired/actual drift xử lý trong deadline | Orphan count, drift age |
| DR | Restore/failover đạt RPO/RTO | Drill results, recovery duration |

Không dùng “database process up” làm SLI duy nhất cho state store. Một database có thể accept connections nhưng write latency quá cao, quorum mất hoặc commit không durable.

### 20.1. SLI cho durable queue

Ví dụ:
- Tỷ lệ publish được broker xác nhận durable.
- Tỷ lệ logical jobs hoàn tất trong deadline.
- Tỷ lệ message không bị mất qua failover test.
- p95 oldest queued age.
- DLQ rate và retry exhaustion.

Publish success không chứng minh job đã hoàn tất. Completion SLI phải nối message với workflow outcome.

### 20.2. SLI cho backup/restore

Đo:
- Backup age.
- Backup job success.
- Log archive continuity.
- Restore test success.
- Restore duration.
- Data validation result.
- RPO/RTO achieved trong drill.

Một backup job xanh nhưng chưa từng restore không đủ bằng chứng về DR readiness.

## 21. Alerting cho state, queue và control plane

| Alert | Trigger gợi ý | Owner |
|---|---|---|
| State store quorum degraded | Mất member/quorum margin | Database/platform on-call |
| Replication lag | Vượt RPO budget | Datastore owner |
| Backup stale/failed | Backup age vượt policy | Backup/DR owner |
| Restore drill failed | Integrity hoặc RTO không đạt | Data/platform owner |
| Queue disk pressure | Disk/replica capacity gần đầy | Messaging platform |
| Durable publish failures | Publish ack error tăng | Queue owner |
| Oldest message age | Vượt workflow deadline | Journey/workflow owner |
| DLQ growth | Tăng hoặc có critical job | Consumer owner |
| Consumer lag | Không bắt kịp arrival | Queue/worker owner |
| Leader churn | Election liên tục | Control service owner |
| Stale lease/fencing rejection | Worker cũ vẫn thực hiện action | Orchestrator owner |
| Reconciliation drift | Drift age/volume vượt policy | Resource/catalog owner |
| Scheduler misfire | Scheduled run bị bỏ lỡ | Scheduler owner |
| Recovery backlog | Queue replay vượt capacity budget | Incident commander/platform |
| Key/backup access failure | Không thể giải mã/restore | Security/KMS owner |

Alert cần có severity, primary/fallback owner, runbook, scope, last successful state, RPO/RTO impact và safe first action. Tránh page theo mọi retry nếu retry đang xử lý lỗi transient trong budget.

## 22. Runbook: khôi phục state store và workflow an toàn

Một runbook state recovery nên thực hiện theo thứ tự:

1. Declare incident và xác định datastore/tenant/region bị ảnh hưởng.
2. Stop hoặc pause destructive consumers nếu state consistency chưa rõ.
3. Preserve logs, snapshots và current state để điều tra.
4. Xác định primary/quorum và fence stale writers.
5. Chọn recovery point theo RPO và incident timeline.
6. Restore vào isolated environment hoặc standby.
7. Validate schema, checksums, constraints và encryption keys.
8. Kiểm tra workflow state transitions và provider resource IDs.
9. Đối soát state với actual resources trước khi mở workers.
10. Resume consumers với concurrency thấp và monitor duplicates.
11. Rebuild derived projections.
12. Xác minh catalog, ownership, deployment và audit.
13. Mở lại write traffic theo từng cohort.
14. Ghi lại RPO/RTO thực tế và follow-up.

Không mở worker toàn bộ ngay sau restore; một state store cũ có thể làm worker lặp lại side effects đã xảy ra sau backup time.

## 23. Runbook: queue outage, replay và DLQ

1. Xác định broker/partition/region và last durable offset.
2. Kiểm tra producer acknowledgement, outbox backlog và retention.
3. Fence consumer cũ nếu có failover.
4. Restore broker metadata/replicas/offsets theo đúng procedure.
5. Đối soát queue với outbox/workflow DB.
6. Kiểm tra inbox/dedup retention và provider operation IDs.
7. Phân loại message replayable, expired, duplicate, terminal và needs-review.
8. Replay theo batch nhỏ với rate limit.
9. Monitor provider 429, queue age, DLQ và duplicate resource findings.
10. Xác minh logical jobs đạt terminal outcomes.
11. Resolve/requeue DLQ chỉ sau khi sửa nguyên nhân và có approval.
12. Đóng incident khi queue state và business outcomes đã reconcile.

Không xóa DLQ chỉ để dashboard sạch. Giữ forensic evidence theo retention và privacy policy.

## 24. Kiểm thử HA, backup, DR và consistency

Một kế hoạch test nên bao gồm cả component failover và end-to-end state correctness.

| Test | Kịch bản | Kết quả mong đợi |
|---|---|---|
| DB node failure | Dừng primary/member trong staging | Failover trong RTO, không split brain |
| AZ loss | Mất một zone | Quorum và capacity còn lại đáp ứng mục tiêu |
| Async replication lag | Tăng lag có kiểm soát | Failover decision phản ánh RPO |
| Backup restore | Restore snapshot/log chain | Data validation pass |
| Point-in-time recovery | Khôi phục trước thao tác xóa/corruption | State đúng tại target time |
| Encryption key unavailable | Mô phỏng KMS dependency lỗi | Restore fail rõ, alert đúng owner |
| Queue broker failure | Dừng broker/leader | Durable messages không mất ngoài contract |
| Consumer crash after side effect | Kill worker trước khi ACK | Retry không tạo duplicate |
| Outbox relay crash | Crash sau publish trước mark-sent | Consumer dedup thành công |
| Duplicate message | Replay cùng event ID | Một logical side effect |
| Out-of-order event | Gửi event version cũ sau version mới | State transition từ chối stale update |
| DLQ replay | Replay message sau khi sửa lỗi | Owner approval và audit đầy đủ |
| Leader partition | Stale leader tiếp tục gửi lệnh | Fencing/idempotency chặn side effect |
| Catalog projection loss | Xóa search index | Rebuild từ source of truth |
| Provider partial success | Provider tạo resource, DB commit lỗi | Reconciliation tìm resource, không tạo trùng |
| Scheduler failover | Hai scheduler cùng hoạt động ngắn hạn | Một logical run theo idempotency key |
| Region disaster | Mất primary region | DR đạt RPO/RTO và dependency order |
| Recovery storm | Replay backlog lớn | Admission/concurrency giữ provider ổn định |
| Backup tampering | Giả lập quyền xóa backup | Access separation/immutable policy phát hiện |
| Secret rotation during outage | Secret service gián đoạn | Workload dùng credential trong policy window |
| Restore stale workflow | Restore trước side effect đã xảy ra | Reconcile actual state trước replay |
| Audit integrity | Sửa/xóa record thử nghiệm | Integrity control phát hiện |

### 24.1. Restore drill phải có application validation

Không dừng ở việc database process báo Ready. Chạy:
- Catalog read/write test.
- Workflow state transition test.
- Resource ownership query.
- Outbox/inbox consistency check.
- Queue publish/consume canary.
- Policy evaluation.
- Secret access và signature verification.
- Audit append/read.
- Provider reconciliation sample.
- End-to-end create/cleanup trên sandbox.

### 24.2. Chaos engineering có giới hạn

- Bắt đầu ở staging hoặc isolated environment.
- Chọn blast radius nhỏ và thời lượng giới hạn.
- Có abort condition và rollback.
- Bảo vệ production keys và tenant data.
- Không xóa backup thật hoặc phá quorum production tùy tiện.
- Có owner, incident communication và evidence.
- Chỉ mở rộng test sau khi lần trước đã hiểu kết quả.

## 25. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Coi replica là backup | Xóa nhầm/corruption được replicate | Backup immutable và restore test |
| Chỉ backup database chính | Queue, audit, keys, artifacts không khôi phục được | Inventory toàn bộ state |
| RPO/RTO chỉ là con số trên tài liệu | Không đạt khi disaster thật | Drill và đo thực tế |
| ACK message trước durable state | Message mất khi consumer crash | Transaction/outbox/inbox |
| Retry không idempotent | Tạo resource trùng | Stable key và reconciliation |
| Hứa exactly-once xuyên provider | Guarantee không thực tế | At-least-once + idempotent effect |
| Không lưu provider operation ID | Không biết side effect đã xảy ra | Persist IDs và discover tags |
| Leader election không fencing | Stale leader vẫn thực hiện write | Epoch/fencing downstream |
| Multi-region active-active không conflict model | Split brain và divergent state | Single-writer hoặc conflict semantics |
| Restore queue và offset độc lập | Skip/replay sai | Restore/reconcile as a unit |
| Replay DLQ hàng loạt | Duplicate/unsafe operations | Triage, approval, rate limit |
| Drain queue không giới hạn | Recovery storm | Controlled replay |
| Derived index được coi là source of truth | Rebuild không chính xác | Authoritative source rõ ràng |
| Orphan cleanup quá sớm | Xóa resource vừa tạo | Grace period và reconciliation |
| Secret backup không có key recovery | Backup không giải mã được | KMS/escrow recovery plan |
| Scheduler failover không dedup | Chạy job hai lần | Logical run ID và idempotency |
| Chỉ test failover, không test restore | Không biết dữ liệu có dùng được | Restore drill định kỳ |
| Workers chạy trước state recovery | Side effects lặp | Recovery ordering |
| Không theo dõi replication lag | Failover mất nhiều dữ liệu hơn RPO | Alert theo RPO budget |
| Backup access chung production admin | Attacker xóa cả production và backup | Separate account/role/immutability |

## 26. Checklist thiết kế dự phòng cho IDP

Trước khi đưa stateful capability vào production, hãy xác nhận:

1. **State inventory:** dataset nào là source of truth, projection, cache, secret, audit hoặc temporary state?
2. **Ownership:** mỗi dataset, queue, controller và recovery procedure có owner?
3. **RPO/RTO:** mục tiêu riêng theo data/service class và đã đo qua drill?
4. **HA topology:** node/AZ/region failure domains có thực sự độc lập?
5. **Consistency:** synchronous/asynchronous replication và quorum semantics rõ?
6. **Backup:** immutable/encrypted, log chain, retention, key recovery và access separation?
7. **Restore:** có point-in-time restore, checksum, schema và application validation?
8. **Queue durability:** publish ack, replication, retention, offsets và replay semantics?
9. **Delivery:** at-least-once/at-most-once semantics được công bố; idempotency/inbox/outbox có?
10. **Ordering:** partition key và state version bảo vệ thứ tự cần thiết?
11. **Leader/fencing:** stale leader có bị chặn tại state/side-effect boundary?
12. **Retry/DLQ:** retry budget, backpressure, DLQ owner, replay approval?
13. **Control services:** replicas stateless, readiness, leader election và dependency health?
14. **Reconciliation:** desired/actual state, orphan/duplicate/drift được phát hiện an toàn?
15. **DR:** identity, KMS, network, DNS, artifacts, secrets và provider access có recovery plan?
16. **Capacity:** failover headroom, replay rate và provider quotas đủ?
17. **Security:** tenant isolation, encryption, audit, backup access và payload redaction?
18. **Observability:** replication lag, backup age, queue age, DLQ, leader churn và recovery progress có dashboard/alert?
19. **Testing:** failover, restore, replay, duplicate, split brain và region loss được diễn tập?
20. **Evidence:** RPO/RTO thực tế, restore proof và action items được ghi nhận?

### Bài tập thực hành: phục hồi workflow provisioning sau khi mất broker và state database

IDP có các thành phần:
- Service Catalog dùng PostgreSQL HA.
- Workflow orchestrator ghi trạng thái provisioning.
- Message broker lưu các job provision database, bind secret và cleanup preview.
- Worker gọi cloud provider và Kubernetes API.
- Search index là projection từ catalog.
- Audit store lưu actor và approval.
- Backup database mỗi giờ, WAL archive mỗi 5 phút; broker replicate across AZ.
- Region DR là warm standby.

Lúc 14:00, primary region mất kết nối. Broker đã ACK một số message nhưng consumer offset bị lỗi; PostgreSQL replica có replication lag 90 giây. Một worker có thể đã tạo database nhưng chưa commit provider resource ID vào workflow DB. Một batch cleanup preview đang chạy. Portal báo request accepted nhưng trạng thái workflow không cập nhật.

Hãy thiết kế:

**A — State inventory:** xác định source of truth, derived projection, queue transport, audit, secret và temporary state; chọn RPO/RTO cho từng loại.

**B — Recovery decision:** xác định khi nào promote PostgreSQL replica, cách xử lý 90 giây lag và ai phê duyệt RPO trade-off.

**C — Queue recovery:** xác định durable offsets, outbox/inbox, replay range, dedup retention và cách tránh skip/duplicate message.

**D — Partial side effect:** tìm database có thể đã tạo nhưng chưa commit ID; dùng provider tags/idempotency/reconciliation trước khi retry.

**E — Leader safety:** fencing orchestrator/worker cũ và ngăn stale leader tiếp tục provisioning hoặc cleanup.

**F — Recovery ordering:** khôi phục KMS/identity, state store, broker, catalog, orchestrator, worker, search projection và portal theo dependency.

**G — Backpressure:** giới hạn replay concurrency, provider rate, queue drain và ưu tiên cleanup/recovery.

**H — Validation:** lập ít nhất mười lăm test cho DB failover, PITR, queue ack, consumer crash, duplicate, out-of-order, DLQ, split brain, scheduler failover, orphan detection, search rebuild, audit integrity, key recovery, region DR và restore stale workflow.

Đầu ra cần có data inventory, RPO/RTO matrix, HA/DR diagram, queue delivery contract, outbox/inbox flow, fencing model, recovery runbook, alert matrix và test plan. Đánh giá thành công khi IDP khôi phục được **trạng thái có thể tin cậy**, biết side effect nào đã xảy ra, không tạo tài nguyên trùng, không làm mất audit và có thể tiếp tục xử lý backlog trong giới hạn provider.

**Dự phòng cho dữ liệu trạng thái, hàng đợi và dịch vụ điều khiển là nền tảng để IDP phục hồi an toàn sau sự cố.** State store phải có consistency, backup và restore proof; queue phải có durability, idempotency, ordering và replay policy; control services phải có HA, fencing, reconciliation và recovery ordering. Khi ba lớp này được thiết kế cùng nhau, nền tảng có thể khôi phục không chỉ tiến trình đang chạy mà cả sự thật về những thay đổi đã và chưa xảy ra.

