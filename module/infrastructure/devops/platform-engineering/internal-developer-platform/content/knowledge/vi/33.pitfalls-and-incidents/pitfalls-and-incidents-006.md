# Công việc thất bại giữa chừng để lại tài nguyên mồ côi

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) cho phép lập trình viên tự tạo service, cấp môi trường, cấu hình pipeline và triển khai qua các Golden Path. Một journey thường gọi nhiều adapter và provider: tạo repository, cấp namespace, tạo database, cấu hình secret, cấp DNS, tạo dashboard rồi deploy workload. Các bước này thường chạy bất đồng bộ và không nằm trong cùng một transaction. Nếu một bước thất bại sau khi các bước trước đã tạo tài nguyên, workflow có thể dừng nhưng tài nguyên vẫn tồn tại.

Tài nguyên còn tồn tại mà không còn được một service, environment hoặc operation hợp lệ sở hữu được gọi là tài nguyên mồ côi (orphan resource). Ví dụ: database được tạo thành công nhưng bước cấu hình secret thất bại; namespace được cấp nhưng workflow tạo service bị hủy; load balancer tồn tại sau khi deployment rollback; hoặc VM thử nghiệm còn chạy sau khi pipeline timeout. Những resource này có thể tiếp tục tính phí, giữ IP, quota, storage, credential hoặc quyền truy cập. Chúng cũng làm sai lệch inventory, gây nhầm lẫn cho người vận hành và có thể tạo bề mặt tấn công.

Không phải mọi resource còn tồn tại sau lỗi đều là orphan. Một operation có thể đang chờ provider hoàn tất, một retry có thể cần dùng lại resource đã tạo, hoặc resource có thể được chia sẻ bởi nhiều service. Vì vậy, IDP cần theo dõi ownership và lifecycle xuyên suốt workflow, phân biệt trạng thái chưa hoàn tất với orphan thực sự, rồi dọn dẹp theo quy tắc an toàn. Cleanup phải có thể retry, có audit và xác minh kết quả; không thể chỉ dựa vào một lệnh delete trong nhánh lỗi.

## Tài nguyên mồ côi xuất hiện như thế nào?

### Workflow nhiều bước không phải transaction nguyên tử

Giả sử journey tạo một service gồm các bước:

1. Tạo record trong service catalog.
2. Tạo repository và branch protection.
3. Provision namespace.
4. Tạo database.
5. Cấp secret reference và quyền truy cập.
6. Cấu hình pipeline.
7. Deploy workload và xác minh health.

Nếu bước 5 thất bại, repository, namespace và database đã tồn tại. Transaction database cục bộ không thể tự rollback các API call đã gửi đến source control, cloud provider hoặc Kubernetes. Mỗi provider có lifecycle và semantics riêng; thao tác xóa có thể bất đồng bộ hoặc thất bại độc lập.

### Các nguyên nhân thường gặp

| Nguyên nhân | Tình huống | Hệ quả |
| --- | --- | --- |
| Lỗi ở bước sau | Database tạo xong, secret provisioning thất bại | Resource trước đó còn tồn tại |
| Timeout không rõ kết quả | Provider đã tạo VM nhưng response bị mất | Retry có thể tạo VM thứ hai |
| Runner bị terminate | Worker chết trước khi chạy teardown | Nhánh cleanup không được thực thi |
| User hủy journey | Request bị hủy khi provider đang provision | Operation vẫn tiếp tục ở phía provider |
| Callback thất lạc | Provider gửi webhook nhưng receiver không nhận được | IDP không biết resource đã sẵn sàng |
| Retry không idempotent | Retry create dùng request mới | Tạo resource trùng |
| Compensation thiếu | Workflow không định nghĩa hành động hoàn tác | Resource từng bước không được xóa |
| Permission thay đổi | Cleanup identity hết quyền hoặc token hết hạn | Delete thất bại |
| Event sai thứ tự | Event FAILED đến trước event CREATED | Registry có thể ghi trạng thái không nhất quán |
| Manual change | Người vận hành đổi owner hoặc gỡ tag | Sweeper không nhận diện đúng |
| Drift giữa hệ thống | Catalog nói resource đã xóa nhưng provider vẫn còn | Inventory sai lệch |
| Deletion bất đồng bộ | API delete trả accepted nhưng resource còn terminating | Workflow báo xong quá sớm |
| Dependency giữ resource | Load balancer hoặc disk còn được gắn vào resource khác | Xóa bị từ chối hoặc gây mất dịch vụ |

### Failure không đồng nghĩa với orphan

Khi một operation báo FAILED, cần kiểm tra trạng thái resource trước khi quyết định cleanup. Có ít nhất bốn trường hợp:

- **Đang tiến hành:** provider vẫn provision hoặc delete; cần tiếp tục theo dõi operation.
- **Có thể retry:** resource đã tạo và vẫn thuộc operation; retry nên tái sử dụng thay vì tạo mới.
- **Được giữ lại có chủ đích:** resource được giữ để điều tra, phục hồi hoặc chờ approval.
- **Mồ côi:** không có owner hoặc operation hợp lệ, không còn consumer và đã qua grace period.

Một resource không nên bị coi là orphan chỉ vì thiếu một event trong hệ thống. Cần kết hợp resource registry, provider state, ownership metadata, dependency và thời gian quan sát.

## Tác động của tài nguyên mồ côi

### Chi phí và capacity

- Compute, database, storage và load balancer tiếp tục tính phí.
- IP, quota, namespace hoặc address pool bị chiếm dụng.
- Snapshot và backup tăng dung lượng lưu trữ.
- Resource trùng do retry làm tăng chi phí mà không tăng giá trị.
- Orphan tồn tại lâu làm sai capacity forecast và cost allocation.

### Bảo mật và vận hành

- Credential, service account hoặc network rule còn hiệu lực dù service đã bị hủy.
- Database hoặc bucket có thể chứa dữ liệu thử nghiệm không còn owner.
- Resource không được vá hoặc giám sát vì không có team chịu trách nhiệm.
- Inventory và service catalog không phản ánh trạng thái thực.
- Incident responder khó xác định resource có đang phục vụ traffic hay không.
- Cleanup thủ công có thể xóa nhầm resource còn được sử dụng.

### Trải nghiệm developer

Developer có thể thấy quota đã cạn dù journey trước đó thất bại. Khi thử lại, họ gặp conflict do tên resource đã tồn tại. Nếu không có operation status và error detail, họ phải mở ticket cho platform team. Vấn đề lặp lại làm giảm niềm tin vào self-service.

## Thiết kế ownership ngay từ lúc tạo resource

Muốn cleanup an toàn, IDP phải biết resource được tạo bởi ai, cho service nào, bởi operation nào và theo policy nào. Ownership cần được ghi trước hoặc đồng thời với provisioning, không chờ đến khi journey hoàn tất.

### Metadata ownership tối thiểu

Mỗi resource do IDP tạo nên có các thuộc tính phù hợp với provider:

- platform-managed: đánh dấu resource do IDP quản lý.
- service-id: service sở hữu resource.
- owner-team: team chịu trách nhiệm.
- environment: dev, test, staging hoặc production.
- journey-id: hành trình đã yêu cầu resource.
- operation-id: operation cụ thể đã tạo resource.
- attempt-id: lần thực thi workflow.
- resource-role: database, namespace, runner, load balancer hoặc loại khác.
- created-at: thời điểm tạo.
- expires-at hoặc ttl: thời điểm hết hạn nếu là resource tạm.
- lifecycle-state: trạng thái quản lý hiện tại.
- protection-class: mức bảo vệ khi cleanup.

Ví dụ tag:

~~~yaml
metadata:
  labels:
    platform-managed: "true"
    service-id: svc-order-api
    owner-team: team-commerce
    environment: preview
    journey-id: journey-20261201-0415
    operation-id: op-82d1
    attempt-id: attempt-02
    resource-role: managed-database
    protection-class: ephemeral
  annotations:
    created-at: "2026-12-01T04:15:00Z"
    expires-at: "2026-12-01T10:15:00Z"
~~~

Đây là metadata minh họa. Cần tuân theo giới hạn tag/label của provider và không đưa secret, dữ liệu cá nhân hoặc thông tin nhạy cảm vào tag.

### Không chỉ dựa vào tên resource

Tên resource thường được tạo từ service name hoặc journey ID nhưng có thể bị thay đổi, rút gọn hoặc trùng. Cleanup cần dùng provider resource ID và kiểm tra ownership metadata. Prefix chỉ là tín hiệu tìm kiếm, không phải bằng chứng đủ để xóa.

Một registry nội bộ nên lưu quan hệ:

~~~yaml
apiVersion: platform.example/v1
kind: ManagedResourceRecord
metadata:
  name: resource-db-01
spec:
  provider: cloud-example
  providerResourceId: db-7f31
  resourceType: managed-database
  serviceId: svc-order-api
  ownerTeam: team-commerce
  environment: preview
  journeyId: journey-20261201-0415
  operationId: op-82d1
  attemptId: attempt-02
  lifecycle: ACTIVE
  protectionClass: EPHEMERAL
  createdAt: "2026-12-01T04:15:00Z"
  expiresAt: "2026-12-01T10:15:00Z"
  dependencies:
    - resource-network-01
~~~

Registry phải được cập nhật ngay khi provider trả resource ID hoặc khi có thể tra cứu resource bằng idempotency key. Không đợi đến khi toàn bộ journey thành công. Nếu provider đã tạo resource nhưng response bị mất, adapter cần dùng operation reference, client token hoặc ownership tag để tìm và ghi nhận resource.

### Resource chia sẻ và resource độc quyền

Cleanup policy cần biết resource thuộc loại nào:

| Loại | Ví dụ | Quy tắc |
| --- | --- | --- |
| Ephemeral exclusive | Preview database, temporary namespace | Có TTL và có thể tự động xóa khi hết hạn |
| Service-owned persistent | Production database, bucket | Chỉ xóa qua decommission workflow có kiểm soát |
| Shared platform | Shared cluster, runner pool, gateway | Không xóa theo lifecycle của một service |
| External/shared dependency | DNS zone, shared network, identity tenant | Cần owner của dependency phê duyệt và kiểm tra consumer |
| Retained for investigation | Snapshot hoặc resource giữ lại sau incident | Có hold owner, lý do và ngày review |

Không áp dụng cùng một TTL hoặc cleanup rule cho mọi resource. Production data store và shared infrastructure cần protection class riêng, deletion guard và quy trình approval phù hợp.

## Theo dõi workflow và resource lifecycle

Một workflow nhiều bước nên có state machine và resource ledger. State machine mô tả tiến trình của journey; ledger ghi từng resource đã được tạo, trạng thái provider và hành động cleanup.

### Trạng thái journey

Ví dụ:

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> VALIDATING
    VALIDATING --> PROVISIONING
    VALIDATING --> FAILED
    PROVISIONING --> VERIFYING
    PROVISIONING --> COMPENSATING
    VERIFYING --> SUCCEEDED
    VERIFYING --> COMPENSATING
    COMPENSATING --> CLEANUP_PENDING
    CLEANUP_PENDING --> FAILED_CLEANED
    CLEANUP_PENDING --> CLEANUP_BLOCKED
    CLEANUP_BLOCKED --> CLEANUP_PENDING
    SUCCEEDED --> [*]
    FAILED --> [*]
    FAILED_CLEANED --> [*]
~~~

Tên trạng thái có thể khác tùy workflow engine. Điểm quan trọng là FAILED không đồng nghĩa đã cleanup. Journey chỉ được đánh dấu FAILED_CLEANED khi các resource thuộc phạm vi compensation đã được xác minh đã xóa hoặc được chuyển sang trạng thái retained có lý do và owner.

### Trạng thái từng resource

Mỗi resource record có lifecycle độc lập:

- REQUESTED: đã ghi nhận ý định tạo.
- CREATING: provider đang xử lý create.
- ACTIVE: resource tồn tại và được owner sử dụng.
- DELETE_REQUESTED: đã yêu cầu xóa.
- DELETING: provider đang xóa.
- DELETED: đã xác minh resource không còn tồn tại.
- ORPHAN_CANDIDATE: có dấu hiệu không còn owner nhưng chưa đủ điều kiện xóa.
- CLEANUP_BLOCKED: cleanup bị chặn bởi dependency, permission hoặc policy.
- RETAINED: giữ lại có chủ đích, có owner và expiry/review date.
- UNKNOWN: chưa thể xác định trạng thái do provider hoặc network lỗi.

Không ghi DELETED chỉ vì API delete trả HTTP 202 hoặc accepted. Cần poll operation hoặc describe resource để xác minh terminal state. Nếu provider có eventual consistency, dùng deadline và backoff; khi hết thời gian, ghi UNKNOWN hoặc DELETING thay vì tự kết luận đã xóa.

### Resource ledger và workflow journal

Resource ledger lưu resource ID, provider, owner, operation, tag, dependencies, state và timestamps. Workflow journal lưu từng bước, request ID, idempotency key, kết quả và compensation status. Hai nguồn này giúp phục hồi khi worker chết, queue bị mất message hoặc control plane restart.

Journal nên được ghi bền vững trước khi gọi mutation bên ngoài hoặc ghi lại intent theo mô hình transactional outbox. Nếu chỉ lưu trạng thái trong memory của worker, restart có thể làm mất thông tin về resource đã tạo.

## Dùng Saga và compensation cho workflow nhiều provider

Vì các bước provisioning không nằm trong một transaction nguyên tử, workflow có thể dùng Saga pattern. Mỗi bước thành công có một hành động bù (compensation) tương ứng nếu bước sau thất bại.

Ví dụ:

| Bước | Hành động | Compensation |
| --- | --- | --- |
| 1 | Tạo repository | Archive hoặc delete repository theo policy |
| 2 | Tạo namespace | Xóa namespace sau khi kiểm tra workload và dependency |
| 3 | Tạo database | Xóa database hoặc chuyển sang retained |
| 4 | Cấp secret lease | Revoke lease và thu hồi access binding |
| 5 | Cấu hình DNS | Xóa record do journey tạo |
| 6 | Deploy workload | Rollback hoặc scale về zero theo policy |

Khi bước 5 thất bại, orchestrator xác định các bước đã hoàn tất và chạy compensation theo thứ tự ngược, thường là từ dependency phía trên xuống resource nền tảng. Thứ tự thực tế phụ thuộc dependency graph; không thể xóa network trước khi database hoặc load balancer còn gắn vào nó.

### Compensation không phải rollback tuyệt đối

Một số hành động không thể hoàn tác hoàn toàn:

- Email hoặc webhook đã gửi ra ngoài.
- Repository đã được clone hoặc fork.
- Artifact đã được tải xuống.
- Database đã nhận dữ liệu.
- DNS record đã được cache.
- External system đã xử lý event.

Với các trường hợp này, compensation có thể là revoke access, disable endpoint, archive, tombstone hoặc tạo follow-up task. Workflow cần ghi rõ hành động bù nào là destructive, hành động nào chỉ giảm tác động.

### Compensation phải idempotent

Nếu worker chạy lại compensation sau timeout, hành động không được làm hỏng thêm trạng thái. Delete resource đã xóa có thể được coi là thành công nếu provider trả not found và resource ID đã được xác minh. Tuy nhiên, lỗi not found không được áp dụng mù quáng cho mọi loại API; cần phân biệt resource không tồn tại với endpoint sai hoặc permission bị che giấu.

Mỗi compensation nên:

- Có idempotency key hoặc operation reference riêng.
- Ghi trạng thái trước/sau.
- Kiểm tra ownership và dependency.
- Retry theo backoff có giới hạn.
- Có timeout và terminal condition.
- Phát cảnh báo khi bị block.

## Xử lý timeout và retry để không tạo resource trùng

Một trường hợp nguy hiểm là provider đã thực hiện create nhưng response bị mất. Adapter không biết request thành công hay chưa. Nếu retry bằng request mới, có thể tạo resource thứ hai.

Quy trình phù hợp:

1. Sinh idempotency key ổn định cho operation logic.
2. Gửi create request cùng key nếu provider hỗ trợ.
3. Nếu timeout, giữ operation ở trạng thái UNKNOWN/RECONCILING.
4. Tra cứu operation hoặc resource bằng client token, request ID hoặc ownership tag.
5. Nếu resource đã tồn tại, ghi provider ID vào ledger và tiếp tục workflow.
6. Nếu chắc chắn chưa tạo, retry cùng idempotency key.
7. Nếu không thể xác định, không tạo thêm resource; đưa vào reconciliation queue.

Không tạo idempotency key mới cho mỗi lần retry cùng một operation. Attempt ID có thể thay đổi, nhưng logical operation key cần giữ ổn định.

### Ví dụ request context

~~~json
{
  "journeyId": "journey-20261201-0415",
  "operationId": "op-database-create-01",
  "attemptId": "attempt-02",
  "idempotencyKey": "svc-order-api-preview-db-create-v1",
  "owner": {
    "serviceId": "svc-order-api",
    "team": "team-commerce"
  },
  "resource": {
    "type": "managed-database",
    "environment": "preview",
    "expiresAt": "2026-12-01T10:15:00Z"
  }
}
~~~

Đây là request context minh họa. Idempotency key phải duy nhất trong phạm vi provider API và operation semantics; không đưa secret vào key.

## Thiết kế cleanup controller và reconciliation loop

Cleanup không nên chỉ chạy trong finally block của worker. Process có thể bị terminate, node có thể mất kết nối, queue có thể bị lỗi hoặc người dùng hủy workflow. Một cleanup controller độc lập cần tiếp tục làm việc sau khi workflow kết thúc.

### Reconciliation loop

Controller định kỳ so sánh desired state trong registry với actual state từ provider:

1. Lấy các resource record ở trạng thái cleanup pending, orphan candidate hoặc hết TTL.
2. Query provider để xác định resource còn tồn tại và trạng thái thực.
3. Kiểm tra owner, operation, service, protection class và dependency.
4. Đối chiếu consumer/reference còn hoạt động.
5. Chờ grace period nếu mới phát hiện orphan candidate.
6. Đưa ra cleanup plan và áp dụng policy.
7. Gọi delete/revoke theo dependency order.
8. Poll đến terminal state và xác minh resource đã biến mất.
9. Cập nhật ledger, audit event và cost record.
10. Retry hoặc chuyển CLEANUP_BLOCKED khi gặp lỗi cần can thiệp.

~~~mermaid
flowchart TD
    A[Workflow failure or TTL expiry] --> B[Mark cleanup pending]
    B --> C[Cleanup controller reads resource ledger]
    C --> D[Query provider actual state]
    D --> E{Owner and dependency checks pass?}
    E -->|No| F[Retain or cleanup blocked]
    E -->|Yes| G[Wait grace period and build plan]
    G --> H[Delete in dependency order]
    H --> I[Verify provider terminal state]
    I --> J{All owned resources removed?}
    J -->|Yes| K[Mark cleaned and emit audit]
    J -->|No| L[Retry with backoff or escalate]
    L --> C
~~~

### Vì sao cần reconciliation?

Registry có thể không phản ánh đúng provider nếu event bị mất hoặc một thao tác thủ công xảy ra. Reconciliation giúp phát hiện:

- Resource tồn tại ở provider nhưng không có record hợp lệ.
- Record ở ACTIVE nhưng provider đã xóa.
- Resource đã hết TTL nhưng vẫn chạy.
- Tag ownership bị thiếu hoặc sai.
- Dependency đã biến mất nhưng resource con còn tồn tại.
- Delete operation đã hoàn tất nhưng registry vẫn ở DELETING.

Reconciliation phải có chế độ report-only/dry-run trước khi cho phép delete tự động. Những resource không có ownership evidence rõ cần được đưa vào quarantine hoặc manual review, không tự xóa theo tên.

## TTL và garbage collection

TTL phù hợp với resource tạm như preview environment, test database, temporary namespace, ephemeral runner hoặc demo deployment. TTL cần được gắn ngay khi tạo và được thực thi bởi controller hoặc provider lifecycle policy.

### TTL policy

Một TTL policy nên xác định:

- Resource type nào được áp dụng.
- Default TTL và maximum TTL.
- Ai có quyền gia hạn.
- Điều kiện gia hạn và giới hạn số lần.
- Grace period trước khi xóa.
- Notification trước khi hết hạn.
- Cách xử lý resource có active consumer.
- Exception/hold cho incident hoặc investigation.
- Owner chịu trách nhiệm nếu cleanup thất bại.

Ví dụ:

~~~yaml
apiVersion: platform.example/v1
kind: ResourceTTLPolicy
metadata:
  name: preview-environment-default
spec:
  selector:
    environment: preview
    protectionClass: EPHEMERAL
  ttl: 24h
  maxTtl: 7d
  gracePeriod: 2h
  notifyBeforeExpiry: 1h
  extension:
    allowed: true
    maxExtensions: 2
  cleanup:
    requireOwnershipMatch: true
    requireDependencyCheck: true
    verifyDeletion: true
    maxRetries: 5
~~~

Đây là policy ví dụ. Production, persistent data và shared resources không nên kế thừa TTL preview. TTL metadata cũng không tự xóa resource nếu không có controller hoặc provider lifecycle mechanism thực sự thực thi.

### Garbage collection an toàn

Garbage collector nên phân loại theo nhiều tín hiệu:

- Resource có tag platform-managed hay không.
- Resource ID có trong registry không.
- Journey/operation có trạng thái terminal không.
- Owner/service còn active không.
- TTL đã hết và grace period đã qua chưa.
- Resource có consumer hoặc dependency đang hoạt động không.
- Có hold/exception/incident reference không.
- Protection class có cho phép auto-delete không.

Chỉ khi tất cả điều kiện bắt buộc đạt, resource mới đủ điều kiện cleanup tự động. Các trường hợp mơ hồ cần được báo cáo cho owner.

## Guardrail chống xóa nhầm

Cleanup là thao tác destructive. Controller cần bảo vệ cả khi logic sai, metadata thiếu hoặc provider trả dữ liệu không nhất quán.

### Điều kiện bắt buộc trước khi xóa

- Resource ID lấy từ registry đáng tin cậy.
- Ownership tag và provider/account/project khớp.
- Service owner và operation context đã được xác minh.
- Resource thuộc protection class được phép xóa tự động.
- Không có consumer hoặc dependency đang active.
- TTL/grace period hoặc compensation condition đã đạt.
- Không có legal hold, incident hold hoặc manual retention.
- Delete plan được audit và có correlation ID.

### Giới hạn blast radius

- Chỉ cho phép cleanup các resource type trong allowlist.
- Không cho sweeper xóa cluster, account, network hoặc production database.
- Giới hạn số resource và số request trong mỗi batch.
- Dùng concurrency limit và rate limit theo provider.
- Có circuit breaker khi tỷ lệ delete failure tăng bất thường.
- Có dry-run và báo cáo candidate trước khi bật auto-delete.
- Yêu cầu approval cho resource giá trị cao hoặc không thể phục hồi.
- Dừng cleanup khi phát hiện owner mismatch hoặc tag bất thường.

Không dùng prefix matching đơn thuần làm điều kiện delete. Không xóa toàn bộ namespace hoặc project chỉ vì workflow có cùng journey ID nếu ledger không chứng minh tất cả resource trong đó thuộc operation.

### Resource finalizer và dependency

Một resource có thể cần cleanup các dependency trước khi xóa. Với Kubernetes, finalizer có thể giữ object ở trạng thái terminating cho đến khi controller hoàn tất cleanup bên ngoài. Controller cần:

- Xác định finalizer nào đang giữ resource.
- Ghi rõ controller/owner chịu trách nhiệm.
- Có timeout và cảnh báo cho finalizer bị kẹt.
- Không xóa finalizer thủ công nếu chưa xử lý external resource.
- Không để finalizer tồn tại vô hạn mà không có escalation.

Finalizer bị xóa cưỡng bức có thể làm Kubernetes object biến mất trong khi cloud resource vẫn tồn tại. Điều đó che giấu orphan thay vì dọn nó.

## Quản lý resource dependency và thứ tự cleanup

Resource thường tạo thành dependency graph. Ví dụ:

~~~mermaid
flowchart TD
    NET[Network and subnet] --> DB[Database]
    NET --> LB[Load balancer]
    SEC[Secret and access binding] --> APP[Application workload]
    DB --> APP
    LB --> APP
    DNS[DNS record] --> LB
    APP --> OBS[Service dashboard and alerts]
~~~

Khi cleanup, thường cần xóa các consumer hoặc binding trước rồi mới xóa resource nền tảng. Ví dụ:

1. Ngừng traffic hoặc disable route.
2. Scale workload về zero hoặc rollback deployment.
3. Xóa DNS record và load balancer listener do journey sở hữu.
4. Revoke secret lease và access binding.
5. Backup/retain dữ liệu nếu policy yêu cầu.
6. Xóa database hoặc namespace theo approval.
7. Xóa network attachment sau khi không còn dependency.
8. Cập nhật catalog và registry.

Thứ tự thực tế cần lấy từ dependency graph và provider semantics. Không áp dụng một thứ tự cố định cho mọi resource. Nếu dependency không rõ, chuyển cleanup sang BLOCKED để owner xác minh.

## Xử lý resource mồ côi khi provider không phản hồi

Provider có thể không khả dụng đúng lúc cleanup. Delete request có thể timeout, token hết hạn hoặc API rate limit. Không nên đánh dấu resource đã xóa chỉ vì đã gửi request.

Quy trình:

- Giữ record ở DELETE_REQUESTED hoặc CLEANUP_PENDING.
- Lưu provider request ID và thời điểm gọi.
- Retry theo exponential backoff có jitter, tôn trọng Retry-After.
- Query trạng thái bằng provider resource ID hoặc operation ID.
- Nếu provider trả 404, xác minh account/region và semantics trước khi kết luận đã xóa.
- Nếu quyền bị từ chối, tạo alert cho owner credential/platform integration.
- Nếu resource vẫn tồn tại quá cleanup deadline, chuyển CLEANUP_BLOCKED và escalation.
- Tiếp tục reconciliation sau khi provider phục hồi.

Cleanup controller cần có queue bền vững và retry policy. Tránh retry vô hạn với tần suất cao vì có thể làm tăng rate limit và ảnh hưởng workload khác.

## Quy trình xử lý incident do orphan resource

Khi phát hiện tài nguyên mồ côi có chi phí cao, chiếm quota hoặc tạo rủi ro bảo mật, xử lý như một incident có scope và owner.

### Triage

1. Ghi nhận resource ID, provider, account/project, region và resource type.
2. Xác định service/team owner từ registry, tag và audit history.
3. Xác định journey/operation/attempt đã tạo resource.
4. Kiểm tra resource có đang nhận traffic hoặc có consumer không.
5. Đánh giá data sensitivity, network exposure và credential liên quan.
6. Ước lượng cost run-rate và quota impact.
7. Xác định protection class, TTL, hold và dependency.

### Containment

- Với resource có rủi ro bảo mật, revoke credential hoặc hạn chế network theo incident policy.
- Với compute không cần thiết, có thể stop/scale down sau khi xác minh owner và impact.
- Với database/storage, xác minh backup, retention và consumer trước khi delete.
- Đánh dấu resource ở trạng thái quarantine/hold để ngăn cleanup tự động khác can thiệp.
- Giữ lại audit và provider request ID để điều tra.

### Eradication và recovery

- Tạo cleanup plan theo dependency graph.
- Xác nhận owner hoặc approver nếu resource nhạy cảm.
- Xóa/revoke từng resource bằng identity được cấp quyền tối thiểu.
- Xác minh provider state sau mỗi hành động.
- Reconcile registry, catalog, billing và actual provider inventory.
- Khôi phục workflow bằng idempotent retry hoặc tạo journey mới sau khi xác nhận trạng thái.

### Post-incident review

Ghi lại:

- Trigger và failure point.
- Resource nào được tạo, resource nào bị bỏ lại.
- Vì sao compensation không chạy hoặc không hoàn tất.
- Có timeout, duplicate event, retry hoặc manual action nào không.
- Chi phí và thời gian tồn tại của orphan.
- Tác động tới quota, security và developer.
- Detection nào đã có và detection nào còn thiếu.
- Action item, owner và due date.

Incident review nên tạo cải tiến ở workflow, adapter, ledger, cleanup controller hoặc policy. Chỉ dọn resource một lần không giải quyết nguyên nhân tái diễn.

## Ví dụ end-to-end: database được tạo nhưng workflow thất bại

Một developer yêu cầu môi trường preview cho service order-api. Workflow tạo namespace và database thành công. Khi cấp secret reference, identity provider trả lỗi. Journey chuyển sang FAILED nhưng database vẫn chạy và tính phí.

### Diễn biến đúng

1. Orchestrator tạo journey ID, operation ID và idempotency key.
2. Namespace và database được tạo; provider resource ID được ghi ngay vào registry.
3. Secret step thất bại do identity provider tạm thời không khả dụng.
4. Orchestrator đánh dấu workflow COMPENSATING và lưu step failure.
5. Compensation kiểm tra database và namespace chỉ thuộc preview journey, không có consumer.
6. Controller revoke mọi binding đã tạo, sau đó xóa database rồi namespace theo dependency order.
7. Delete operation được poll đến terminal state; provider xác nhận resource không còn tồn tại.
8. Registry ghi DELETED và journey chuyển FAILED_CLEANED.
9. Catalog ghi lại journey thất bại và lý do đã được làm sạch.
10. Developer có thể retry journey với cùng logical request sau khi dependency phục hồi; idempotency đảm bảo không tạo resource trùng.

~~~mermaid
sequenceDiagram
    participant DEV as Developer
    participant IDP as IDP Orchestrator
    participant DB as Cloud Provider
    participant SEC as Identity/Secrets
    participant REG as Resource Registry
    participant GC as Cleanup Controller
    DEV->>IDP: Request preview environment
    IDP->>DB: Create database with idempotency key
    DB-->>IDP: Database resource ID
    IDP->>REG: Persist database ownership
    IDP->>SEC: Create secret binding
    SEC-->>IDP: Temporary failure
    IDP->>REG: Mark journey compensation pending
    IDP->>GC: Enqueue cleanup plan
    GC->>REG: Read owned resources
    GC->>DB: Delete database
    DB-->>GC: Delete operation accepted
    GC->>DB: Poll and verify deletion
    DB-->>GC: Resource absent
    GC->>REG: Mark resource DELETED
    GC-->>IDP: Cleanup complete
    IDP-->>DEV: Journey failed; resources cleaned
~~~

### Nếu runner chết trước khi enqueue cleanup

Cleanup controller vẫn có thể phát hiện resource qua registry và trạng thái operation. Nếu registry cũng chưa có resource ID vì response bị mất, reconciler tìm theo idempotency key hoặc ownership tag trong provider. Nếu không đủ bằng chứng ownership, resource được đưa vào ORPHAN_CANDIDATE để review, không xóa tự động.

## Runbook kiểm tra và dọn resource mồ côi

Một runbook có thể triển khai theo các bước:

1. Xác định alert: orphan candidate count, TTL expired hoặc cleanup failure.
2. Lấy resource ID, provider, account, region, owner, service ID và operation ID.
3. Kiểm tra provider state bằng read-only query.
4. Kiểm tra registry, journey state, dependency graph và audit event.
5. Xác minh resource không có active consumer.
6. Xác minh protection class và retention/hold.
7. Tính chi phí và đánh giá security exposure.
8. Tạo dry-run cleanup plan.
9. Review/approve nếu resource nhạy cảm hoặc destructive.
10. Chạy cleanup theo dependency order.
11. Poll và xác minh resource đã xóa/revoke.
12. Reconcile provider inventory với registry và catalog.
13. Ghi audit, cost impact và owner action.
14. Tạo issue để sửa nguyên nhân workflow nếu cần.

Không thực hiện lệnh xóa hàng loạt dựa trên một truy vấn tên resource. Runbook phải luôn xác minh resource ID, account/project và ownership.

## Metrics và cảnh báo

Để biết cleanup có hiệu quả, theo dõi:

| Metric | Ý nghĩa |
| --- | --- |
| orphan_candidate_count | Số resource được phát hiện có dấu hiệu mồ côi |
| confirmed_orphan_count | Số resource đã xác minh không còn owner/consumer |
| orphan_age_seconds | Thời gian resource tồn tại sau khi mất owner |
| orphan_cost_estimate | Chi phí ước tính của resource mồ côi |
| cleanup_success_rate | Tỷ lệ cleanup hoàn tất và được xác minh |
| cleanup_failure_count | Số cleanup bị lỗi hoặc bị block |
| cleanup_duration_seconds | Thời gian từ lúc enqueue đến khi xác minh xong |
| expired_ttl_resource_count | Số resource vượt TTL và grace period |
| duplicate_resource_count | Số resource trùng do retry hoặc race |
| registry_provider_drift | Số khác biệt giữa registry và provider inventory |
| manual_cleanup_minutes | Công sức xử lý orphan thủ công |
| deletion_safety_block_count | Số lần cleanup bị chặn bởi ownership/dependency guard |

Alert nên dựa trên severity và cost/risk. Một preview namespace hết TTL trong vài phút có thể được xử lý theo batch; một database production không rõ owner hoặc một public IP đang mở quyền truy cập cần escalation ngay.

Không đặt ngưỡng duy nhất cho mọi resource. Cần phân đoạn theo protection class, provider, environment, cost rate và security exposure.

## Anti-pattern cần tránh

- **Cleanup chỉ trong finally:** runner chết là teardown không chạy.
- **Đợi workflow hoàn tất mới ghi resource ID:** timeout có thể làm mất dấu resource đã tạo.
- **Dùng tên/prefix để xóa:** dễ xóa nhầm resource khác.
- **Đánh dấu DELETED ngay sau HTTP 202:** provider có thể chưa hoàn tất.
- **Retry create bằng idempotency key mới:** tạo duplicate resource.
- **Không có compensation map:** workflow fail nhưng không biết cần hoàn tác bước nào.
- **Compensation không idempotent:** retry cleanup tạo thêm lỗi.
- **Không có registry:** không biết ai sở hữu resource hoặc operation nào đã tạo.
- **TTL chỉ là tag:** không có controller thực sự xóa resource hết hạn.
- **Sweeper xóa resource không owner:** tag thiếu không có nghĩa resource vô chủ.
- **Xóa finalizer để hết trạng thái terminating:** external resource có thể bị bỏ lại.
- **Xóa resource shared theo lifecycle một service:** ảnh hưởng nhiều consumer.
- **Không có grace period:** xóa resource đang được retry hoặc điều tra.
- **Không reconcile với provider:** catalog và billing tiếp tục sai lệch.
- **Không có owner cho cleanup failure:** orphan tồn tại vô thời hạn.
- **Không đo cost và age:** không biết tác động và ưu tiên xử lý.

## Lộ trình triển khai

1. **Inventory resource:** liệt kê resource type do từng adapter tạo, owner và deletion semantics.
2. **Chuẩn hóa metadata:** thêm service ID, owner, journey/operation ID, protection class và TTL.
3. **Xây resource registry:** ghi provider ID và state ngay khi create được xác nhận.
4. **Ghi workflow journal:** lưu step result, idempotency key, compensation và request ID.
5. **Định nghĩa Saga:** ánh xạ mỗi bước provision với compensation phù hợp.
6. **Chuẩn hóa retry:** idempotency, timeout classification và reconciliation sau mutation không rõ kết quả.
7. **Xây cleanup controller:** queue bền vững, retry, backoff, provider verification và audit.
8. **Bổ sung TTL sweeper:** bắt đầu với ephemeral resource và dry-run.
9. **Thiết lập deletion guard:** allowlist, ownership, dependency, grace period và approval.
10. **Tạo reconciliation report:** so sánh registry với provider inventory.
11. **Xây runbook và alert:** orphan age, cleanup blocked, cost và security exposure.
12. **Pilot và mở rộng:** thử trên preview environment trước, sau đó mới xét các resource có protection cao hơn.

Nên bắt đầu từ một loại resource có vòng đời đơn giản và chi phí dễ quan sát, ví dụ preview namespace hoặc temporary database. Khi registry, ownership và cleanup controller hoạt động ổn định, mở rộng dần sang resource có nhiều dependency.

## Checklist trước khi bật auto-cleanup

1. Resource có provider ID và owner record đáng tin cậy không?
2. Metadata có service ID, owner team, environment và operation ID không?
3. Resource có protection class xác định rõ không?
4. Resource có phải ephemeral exclusive hay đang được chia sẻ không?
5. Workflow journal ghi lại các bước đã chạy và compensation chưa?
6. Create operation có idempotency key ổn định không?
7. Timeout sau mutation có được reconcile trước khi retry không?
8. Cleanup plan có kiểm tra active consumer và dependency không?
9. Delete order có tuân theo dependency graph không?
10. Có grace period và cơ chế hold cho investigation không?
11. Controller có retry, backoff, rate limit và circuit breaker không?
12. Delete accepted có được poll đến terminal state không?
13. Resource không rõ owner có được đưa vào review thay vì tự xóa không?
14. Shared và production resource có deletion guard/approval phù hợp không?
15. TTL có controller thực thi, notification và extension policy không?
16. Finalizer có owner, timeout và escalation không?
17. Reconciliation có so sánh registry với provider inventory không?
18. Cleanup success/failure và orphan age/cost có được đo không?
19. Có runbook, audit event và escalation owner cho cleanup blocked không?
20. Có pilot dry-run chứng minh không xóa nhầm trước khi bật auto-delete không?

## Kết luận

Công việc thất bại giữa chừng có thể để lại resource vì workflow IDP phối hợp nhiều hệ thống không có transaction nguyên tử. Cách xử lý bền vững là ghi ownership và provider resource ID ngay khi tạo, lưu workflow journal, dùng Saga compensation cho các bước đã hoàn tất và duy trì cleanup controller độc lập để reconciliation tiếp tục sau khi worker dừng.

TTL, garbage collection và auto-cleanup chỉ an toàn khi có registry, dependency check, grace period, protection class và xác minh trạng thái provider. Retry phải idempotent; resource không rõ owner cần được giữ lại để điều tra; delete chỉ hoàn tất sau khi provider xác nhận. Khi IDP đo orphan age, cleanup success, cost và drift, đội platform có thể giảm chi phí và rủi ro mà không làm gián đoạn resource còn được sử dụng.
