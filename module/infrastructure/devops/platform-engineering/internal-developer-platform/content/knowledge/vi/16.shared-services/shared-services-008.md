# Quản lý migration và chuyển giao dữ liệu có phê duyệt

> **Chương:** Dịch vụ phụ trợ  
> **Ngữ cảnh module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM — thiết kế Internal Developer Platform như một sản phẩm nội bộ giúp developer tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn; tích hợp service catalog, software template, self-service API, guardrails, vận hành nền tảng và đo trải nghiệm nhà phát triển.  
> **Trọng tâm:** Quản lý việc di chuyển dữ liệu giữa database, cache, queue/event stream và object storage; chuyển đổi schema/format, đồng bộ dữ liệu, phê duyệt, xác minh, cutover, rollback và chuyển giao quyền vận hành theo quy trình có thể kiểm toán.  
> **Quy ước:** Tên hệ thống, API, số liệu, thời gian và policy trong bài là ví dụ giả định phục vụ học tập; không phải chính sách pháp lý, quy định nội bộ hay cam kết của một provider cụ thể.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **data migration**, **data transfer**, replication, synchronization, restore, archival và application cutover.
2. Xác định nguồn dữ liệu, đích đến, owner, data classification, mục đích xử lý và thẩm quyền phê duyệt trước khi bắt đầu.
3. Xây dựng migration plan có phạm vi, mapping, dependency, consistency model, downtime, RPO/RTO, chi phí và tiêu chí hoàn tất.
4. Chọn phương pháp phù hợp: offline/bulk migration, snapshot/restore, incremental copy, CDC, replication, dual-write hoặc export/import.
5. Thiết kế quy trình chuyển dữ liệu cho database, cache, queue/event stream và object storage với semantics riêng của từng loại.
6. Bảo vệ dữ liệu trong quá trình truyền, lưu tạm và xử lý bằng IAM, encryption, network controls, secrets và audit.
7. Tổ chức approval gates, separation of duties, change record, data-owner sign-off và exception có thời hạn.
8. Kiểm chứng completeness, accuracy, consistency, ordering, referential integrity và quyền truy cập sau migration.
9. Thực hiện cutover, rollback hoặc forward recovery có kiểm soát; nhận diện khi nào rollback không còn an toàn.
10. Quản lý dual-run, delta sync, replication lag, duplicate events, idempotency và xử lý dữ liệu phát sinh trong thời gian chuyển.
11. Chuyển giao ownership, runbooks, alerts, backup/retention, cost allocation và support responsibilities cho đội nhận.
12. Đo migration success, data quality, downtime, operator toil, residual resources và trải nghiệm developer.
13. Xây self-service/assisted workflows trong IDP mà không cho phép người dùng vượt qua policy hoặc chuyển dữ liệu trái thẩm quyền.
14. Lập case study và checklist có thể áp dụng cho một migration thực tế.

## 1. Migration và data transfer là hành trình có rủi ro

Một nhóm ứng dụng có thể cần chuyển PostgreSQL từ shared instance sang dedicated instance, đưa queue sang broker mới, chuyển bucket sang account khác hoặc thay đổi event schema. Các thao tác này thường được gọi chung là migration, nhưng chúng có thể bao gồm nhiều công việc khác nhau:

- Sao chép dữ liệu ban đầu.
- Đồng bộ những thay đổi phát sinh trong khi copy.
- Chuyển đổi schema, encoding, key hoặc object format.
- Cấp identity và quyền cho workload ở đích.
- Thay endpoint, binding, routing hoặc consumer configuration.
- Chuyển traffic/producer/consumer sang hệ thống mới.
- Kiểm chứng dữ liệu và nghiệp vụ.
- Thu hồi quyền và decommission nguồn sau khi được phép.

Một lệnh export/import thành công mới chỉ chứng minh một phần công việc đã chạy. Nếu dữ liệu bị thiếu, sai thứ tự, duplicate, sai quyền hoặc ứng dụng tiếp tục ghi vào nguồn cũ, migration vẫn chưa hoàn tất.

**Migration thành công là một trạng thái được xác minh ở cả dữ liệu, ứng dụng, quyền và trách nhiệm vận hành.**

### 1.1. Những thuật ngữ cần tách biệt

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Data migration** | Di chuyển dữ liệu và/hoặc thay đổi cấu trúc, định dạng hoặc nơi lưu | PostgreSQL 15 sang PostgreSQL 16 |
| **Data transfer** | Truyền dữ liệu từ một vị trí/hệ thống sang nơi khác | Copy object giữa hai bucket |
| **Replication** | Duy trì bản sao thay đổi giữa nguồn và đích | Streaming replication hoặc object replication |
| **Synchronization** | Đưa hai tập trạng thái về quan hệ đồng bộ theo một quy tắc | Delta sync theo watermark |
| **CDC** | Thu nhận thay đổi từ transaction log hoặc change stream | Database change data capture |
| **Restore** | Khôi phục dữ liệu từ bản backup/recovery point | Restore database sang instance mới |
| **Cutover** | Chuyển workload/traffic/ownership sang đích | Đổi application binding |
| **Archival** | Chuyển dữ liệu sang nơi lưu dài hạn theo policy | Object storage archive tier |
| **Decommission** | Ngừng và thu hồi hệ thống nguồn theo quy trình | Xóa instance cũ sau retention review |
| **Handover** | Chuyển trách nhiệm vận hành và hỗ trợ | Đội nhận ký nghiệm thu runbook và alerts |

### 1.2. Migration không nhất thiết chỉ chuyển dữ liệu

Một migration có thể thay đổi đồng thời:

- Data model hoặc schema.
- Engine/provider hoặc storage class.
- Network/account/region.
- Authentication, IAM và encryption keys.
- Backup/restore contract.
- Consumer/producer protocols.
- Owner, cost center và support team.

Càng nhiều chiều thay đổi trong cùng một đợt, càng khó cô lập nguyên nhân khi sự cố. Nên tách các thay đổi độc lập khi điều đó làm giảm rủi ro và vẫn đáp ứng deadline.

### 1.3. Các câu hỏi đầu tiên

Trước khi chọn công cụ, trả lời:

1. Ai sở hữu dữ liệu và có quyền cho phép chuyển?
2. Chuyển dữ liệu nào, từ đâu, tới đâu và vì mục đích gì?
3. Dữ liệu có classification, residency, retention hoặc legal hold nào?
4. Hệ thống nguồn có tiếp tục ghi trong lúc copy không?
5. Cần consistency ở cấp record, transaction, aggregate hay toàn hệ thống?
6. Có thể chấp nhận downtime hoặc mất dữ liệu tối đa bao nhiêu?
7. Ai xác minh kết quả và ai phê duyệt cutover?
8. Nếu migration dừng giữa chừng, trạng thái nguồn/đích ra sao?
9. Có thể quay lại nguồn không, và tới thời điểm nào?
10. Sau khi chuyển, ai chịu trách nhiệm backup, alert, chi phí và incident?

Nếu chưa xác định owner hoặc mục đích hợp lệ, không nên bắt đầu một transfer dữ liệu thật chỉ vì có quyền kỹ thuật để đọc/ghi.

## 2. Phân biệt migration giữa các loại thay đổi

| Loại thay đổi | Mục tiêu | Ví dụ | Điều cần kiểm soát |
| --- | --- | --- | --- |
| Rehost | Chuyển nơi chạy, giữ behavior/data model gần như cũ | DB sang managed instance khác | Engine, network, identity, backup |
| Replatform | Chuyển sang dịch vụ managed hoặc cấu hình khác | Self-managed DB sang managed DB | Provider semantics, operations, limits |
| Refactor | Thay schema/data model hoặc application contract | Tách bảng orders | Mapping, backfill, compatibility |
| Consolidation | Gộp nhiều resource | Nhiều bucket vào một data platform | Tenant isolation, key conflicts, ownership |
| Split | Tách resource dùng chung | Shared DB sang DB riêng | Tenant extraction, dependency |
| Region/account transfer | Đổi boundary hạ tầng | Bucket sang account/region mới | Residency, IAM, keys, egress |
| Format migration | Đổi encoding/serialization | Event JSON v1 sang v2 | Old/new readers, replay |
| Archival | Chuyển dữ liệu ít dùng | Object sang archive | Retrieval, retention, cost |
| Data ownership transfer | Chuyển trách nhiệm dữ liệu | Team A sang team B | Authority, access review, audit |
| Provider exit | Rời provider hoặc nền tảng cũ | Export sang hệ thống khác | Portability, semantics, lock-in |

### 2.1. Data transfer có thể không làm thay đổi owner

Ví dụ backup được copy sang một vault do platform team vận hành. Dữ liệu vẫn thuộc data owner ban đầu; platform team chỉ vận hành bản sao theo hợp đồng.

Ngược lại, chuyển owner không nhất thiết phải copy mọi byte. Một số trường hợp chỉ cần chuyển quyền, metadata và trách nhiệm; nhưng phải kiểm tra identity, billing, retention và support.

### 2.2. Tách data migration và application cutover

Có thể copy dữ liệu trước, kiểm tra đích trong thời gian dài, rồi mới chuyển application. Đây là hai mốc khác nhau:

- **Data-ready:** dữ liệu đã được copy và xác minh trong đích.
- **Application cutover:** workload bắt đầu dùng đích theo kế hoạch.

Không công bố service đã chuyển xong khi chỉ mới hoàn thành data copy.

## 3. Governance: phê duyệt trước khi dữ liệu rời khỏi nguồn

Migration có thể đưa dữ liệu tới một account, region, provider hoặc team có mức truy cập khác. Việc người dùng có thể gọi API export không chứng minh họ có quyền chuyển dữ liệu đó.

### 3.1. Các lớp phê duyệt

| Gate | Câu hỏi | Người/nhóm có thể chịu trách nhiệm |
| --- | --- | --- |
| Business purpose | Mục đích chuyển có hợp lệ? | Data owner/application owner |
| Data classification | Dữ liệu thuộc loại nào? | Data owner/data governance |
| Destination eligibility | Đích có được phép nhận dữ liệu? | Security/compliance/platform |
| Access authorization | Ai được đọc nguồn/ghi đích? | Source/destination owner, IAM |
| Residency/contract | Có giới hạn region, account hoặc provider? | Governance/legal theo policy |
| Change approval | Thời điểm và ảnh hưởng vận hành có được chấp thuận? | Change owner/operations |
| Data validation | Ai xác nhận kết quả chính xác? | Data/application owner |
| Cutover approval | Ai cho phép chuyển traffic/producer? | Application owner/change authority |
| Decommission approval | Nguồn có thể ngừng và xóa chưa? | Source owner/data owner |
| Handover acceptance | Đội nhận có đủ năng lực vận hành? | Receiving owner/platform ops |

Không phải mọi migration đều cần một hội đồng phê duyệt. Mức approval phải tương xứng data class, environment, blast radius và policy. Tuy nhiên, các gate bắt buộc phải được enforce, không thể bỏ qua chỉ vì một request được gửi từ portal.

### 3.2. Separation of duties

Đối với dữ liệu nhạy cảm hoặc production, nên tách vai trò:

- Người yêu cầu migration.
- Người sở hữu/cho phép sử dụng dữ liệu.
- Người phê duyệt destination và quyền.
- Người thực thi technical migration.
- Người xác minh dữ liệu.
- Người phê duyệt cutover.
- Người xác nhận source decommission.

Trong môi trường dev/test ít rủi ro, một số vai trò có thể gộp theo policy. Không nên dùng một credential admin để vừa approve, vừa copy, vừa xóa nguồn cho migration production.

### 3.3. Approval không chỉ là một nút bấm

Một approval record nên có:

- Request/change ID và phạm vi.
- Source/destination resource IDs.
- Owner của hai phía.
- Data class, purpose và legal/retention constraints.
- Data volume/transfer route dự kiến.
- Access profiles và encryption requirements.
- Validation/cutover/rollback plan.
- Người phê duyệt, thời điểm và policy version.
- Expiry hoặc điều kiện hủy approval.
- Evidence và kết quả cuối.

Approval cần gắn với **payload/plan đã xem xét**. Nếu người dùng đổi destination hoặc scope sau approval, phải revalidate/reapprove theo policy.

### 3.4. Không suy ra quyền từ metadata do client gửi

Request có thể chứa ownerTeam hoặc dataClassification, nhưng server phải đối chiếu catalog, IAM và nguồn governance đáng tin. Không cho client tự khai data là synthetic để né approval.

## 4. Data inventory và discovery trước migration

Một migration plan tốt bắt đầu bằng inventory đủ chính xác.

### 4.1. Inventory nguồn và đích

| Nhóm | Thông tin cần thu thập |
| --- | --- |
| Identity | Resource ID, provider, account/project, region |
| Ownership | Data owner, source operator, destination owner, contact |
| Scope | Database/schema/table, topic/partition, bucket/prefix, keyspace |
| Size | Rows/bytes/objects/messages, growth rate |
| Activity | Write rate, peak throughput, active consumers |
| Schema | Version, constraints, indexes, serialization formats |
| Dependencies | Applications, jobs, APIs, downstream consumers |
| Security | Data class, encryption, IAM, network, keys |
| Lifecycle | Retention, TTL, backup, legal hold, deletion policy |
| Recovery | Backup/PITR, restore path, RPO/RTO |
| Constraints | Downtime window, rate limits, provider quotas |
| Cost | Egress, storage, temporary capacity, dual-run |

### 4.2. Inventory phải bao gồm workload ít hoạt động

Một batch job cuối tuần, consumer replay mỗi tháng hoặc hệ thống DR không có traffic thường xuyên vẫn có thể phụ thuộc nguồn dữ liệu. Không chỉ dùng HTTP access logs hoặc số kết nối hiện tại để kết luận không còn consumer.

Kết hợp:
- Catalog/service bindings.
- Deployment manifests và scheduled jobs.
- IAM audit/access logs.
- Query/consumer/topic metrics.
- Owner confirmation.
- Data lineage và downstream contracts.
- Backup/restore workflows.
- External integrations có owner.

Nếu inventory chưa đầy đủ, đánh dấu unknown và có action xác minh. Không chuyển sang cutover chỉ vì không tìm thấy dependency trong một nguồn telemetry.

### 4.3. Đo kích thước và tốc độ tăng

Giả sử database có 500 GiB dữ liệu, thay đổi trung bình 4 GiB/giờ trong giờ cao điểm. Thời gian bulk copy ước tính 2 giờ nhưng copy thực tế không thể giả định chỉ có 500 GiB: delta trong quá trình copy có thể thêm nhiều GiB, cộng index, WAL/logs, retries và validation overhead.

Tương tự, object transfer cần tính số lượng object, object size distribution, version count, metadata và request limits; queue/stream cần tính message age, throughput, partitioning và retention.

## 5. Thiết kế migration plan và data contract

### 5.1. Một migration plan nên có

1. Objective và business outcome.
2. Source/destination và ownership.
3. Scope in/out.
4. Data classification và approvals.
5. Source/target schema, mappings và transformations.
6. Consistency model và synchronization strategy.
7. Transfer method, network path và security.
8. Capacity, throughput, rate limits và cost.
9. Downtime/cutover window.
10. Validation criteria và thresholds.
11. Rollback/forward-recovery conditions.
12. Backup/recovery readiness.
13. Communication/support/on-call.
14. Decommission and retention plan.
15. Handover package và acceptance.
16. Audit evidence, sign-offs và lessons learned.

### 5.2. Data contract giữa source và target

Data contract cần xác định:

- Field names/types/nullability/defaults.
- Primary keys, unique constraints và referential integrity.
- Timezone, encoding, collation và decimal precision.
- Ordering/sequence semantics.
- Event schema, version và compatibility.
- Object keys, metadata, checksum và content type.
- Tombstone/deletion semantics.
- Ownership và permitted transformations.
- Data quality rules/invariants.
- Versioning và consumer support window.

Không chỉ mapping cột theo tên. Ví dụ timestamp local không có timezone chuyển sang UTC cần quy tắc rõ; numeric precision thay đổi có thể làm sai tiền tệ; case-sensitive keys có thể collision khi chuyển hệ thống.

### 5.3. Mapping và transformation phải có version

Một mapping nên được quản lý như artifact có owner/version và test:

~~~yaml
# Ví dụ mapping contract cho một lần migration.
apiVersion: platform.example.org/v1
kind: DataMigrationMapping
metadata:
  id: orders-v27-to-v28
  version: "1"
spec:
  source:
    offering: postgresql-15
    schema: orders-v27
  destination:
    offering: postgresql-16
    schema: orders-v28
  fields:
    - source: customer_name
      target: customer_display_name
      transform: trim-and-normalize-unicode
    - source: created_at_local
      target: created_at_utc
      transform: convert-using-approved-source-timezone
  invariants:
    - order_id-unique
    - amount-decimal-precision-preserved
    - every-order-has-customer-reference
  owner: team-orders
~~~

Đây là schema minh họa. Transformation phải deterministic hoặc có cách ghi nhận kết quả; mapping thay đổi sau khi migration bắt đầu cần version mới và đánh giá lại dữ liệu đã xử lý.

## 6. Chọn chiến lược migration

Không có một phương pháp tốt nhất cho mọi datastore. Lựa chọn phụ thuộc data size, write rate, downtime, consistency, provider features, network, budget và khả năng rollback.

### 6.1. Các chiến lược phổ biến

| Chiến lược | Cách làm | Ưu điểm | Rủi ro/điều kiện |
| --- | --- | --- | --- |
| Offline/bulk | Dừng ghi, export/copy/import | Đơn giản hơn về consistency | Downtime phụ thuộc thời gian copy/verify |
| Snapshot/restore | Tạo snapshot rồi phục hồi sang đích | Nhanh với provider hỗ trợ | Granularity/engine compatibility/restore time |
| Full + delta | Copy nền, sau đó copy phần thay đổi | Giảm downtime | Cần change tracking và watermark đúng |
| CDC | Đọc transaction log/change stream | Giữ đích gần nguồn trong khi app vẫn chạy | Ordering, schema changes, lag, retention |
| Replication | Duy trì replica rồi promote/cutover | Có thể giảm downtime | Semantics, provider support, split brain |
| Dual-write | App ghi đồng thời hai nơi | Có thể chuyển dần | Không atomic nếu thiếu coordination; divergence |
| Shadow read | Đọc cả nguồn và đích để so sánh | Phát hiện khác biệt trước cutover | Tăng load, không được trả dữ liệu đích chưa kiểm chứng |
| Export/import theo batch | Chia dữ liệu theo partition/range | Resume và kiểm soát tải | Ordering, checkpoint, duplicates |
| Application replay | Tái tạo từ event/source of truth | Hữu ích khi data rebuild được | Event retention, idempotency, side effects |

### 6.2. Offline migration

Phù hợp khi:
- Dữ liệu nhỏ hoặc cửa sổ downtime đủ dài.
- Có thể dừng writes và xác nhận quiescence.
- Transfer và validation có thời lượng dự đoán được.
- Rollback source còn nguyên và không có split writes.

Luồng:
1. Thông báo và khóa thay đổi schema.
2. Dừng producers/writers theo kế hoạch.
3. Chờ transactions/jobs in-flight hoàn tất.
4. Chụp recovery point.
5. Export/import dữ liệu.
6. Validate counts, constraints và business invariants.
7. Bind ứng dụng vào target.
8. Mở traffic theo phê duyệt.
9. Giám sát và giữ source theo retention.

### 6.3. Full copy + incremental sync

Dùng khi không thể dừng writes trong thời gian bulk transfer:

1. Xác định consistent snapshot/watermark ban đầu.
2. Copy full dataset.
3. Thu nhận changes sau watermark.
4. Apply changes theo thứ tự hoặc semantics đã định nghĩa.
5. Theo dõi lag và lỗi.
6. Đạt điều kiện freeze/cutover.
7. Drain hoặc tạm dừng writes ngắn hạn.
8. Apply delta cuối và verify.
9. Cutover.
10. Giữ nguồn read-only hoặc rollback-eligible theo plan.

Nếu không có cơ chế ghi nhận change chính xác, “copy delta theo updated_at” có thể bỏ sót dữ liệu khi clock skew, timestamp precision hoặc transaction commit order không phù hợp.

### 6.4. CDC và replication

CDC có thể lấy changes từ transaction log, binlog, WAL hoặc change stream tùy hệ thống. Cần hiểu:

- Start position/LSN/offset và cách chụp initial snapshot.
- Ordering trong partition/transaction.
- Schema evolution và DDL handling.
- Duplicate/retry semantics.
- Tombstones/deletes.
- Retention của log và nguy cơ mất vị trí đọc.
- Lag measurement và backpressure.
- Checkpoint persistence và recovery.
- Target apply errors và dead-letter/reconciliation.

CDC không tự tạo distributed transaction giữa source và target. Khi apply lỗi, cần dừng, retry hoặc quarantine theo contract; không bỏ qua event lỗi rồi tuyên bố đồng bộ.

~~~mermaid
sequenceDiagram
    participant S as Source database
    participant L as Change log / CDC
    participant M as Migration worker
    participant T as Target database
    participant V as Validation
    M->>S: Capture consistent snapshot and start position
    S-->>M: Snapshot + checkpoint
    M->>T: Bulk copy initial data
    S->>L: Commit subsequent changes
    L->>M: Ordered changes after checkpoint
    M->>T: Apply idempotently and persist progress
    M->>V: Report lag, errors and checkpoints
    V-->>M: Continue, pause or quarantine
~~~

### 6.5. Dual-write không phải đồng bộ miễn phí

Nếu ứng dụng ghi source và target trong hai request riêng, có thể:
- Source thành công, target thất bại.
- Target thành công, source timeout.
- Một bên commit, response bị mất.
- Retry tạo duplicate.
- Hai bên nhận thứ tự khác nhau.
- App version cũ chỉ ghi một phía.
- Compensation không thể đảo side effect.

Nếu bắt buộc dual-write, cần outbox/CDC, idempotency, reconciliation và source-of-truth rõ. Tránh tự viết dual-write trong application mà không có state machine hoặc khả năng phát hiện divergence.

## 7. Consistency và source of truth

### 7.1. Chọn consistency model có chủ đích

| Mô hình | Ý nghĩa | Rủi ro cần chấp nhận |
| --- | --- | --- |
| Strong/transactional | Quan sát trạng thái theo các ràng buộc transaction đã định | Downtime/coordination/capacity |
| Eventual consistency | Đích có thể trễ so với nguồn | Cutover cần chờ lag và reconcile |
| Read-after-write | Consumer thấy write mới theo contract | Cần hiểu semantics provider |
| At-least-once delivery | Change có thể được apply nhiều lần | Idempotent handlers |
| At-most-once | Có thể mất change nếu không được retry | Không phù hợp mọi dữ liệu |
| Exactly-once scope-limited | Guarantee trong một phạm vi kỹ thuật cụ thể | Không suy ra exactly-once cho mọi side effects |

Không dùng cụm “zero data loss” nếu chưa định nghĩa failure scope, source of truth, commit acknowledgment và cơ chế đo.

### 7.2. Chọn nguồn sự thật trong từng giai đoạn

Một migration cần xác định rõ:

- Trước bulk copy: source là nguồn chính.
- Trong initial copy: source vẫn là nguồn chính; target là bản sao.
- Trong delta sync: source tiếp tục authoritative, target nhận changes.
- Trong freeze/cutover: xác định thời điểm ngừng write, final watermark và ai phê duyệt.
- Sau cutover: target trở thành authoritative theo quyết định.
- Trong rollback window: có thể có một source read-only hoặc reverse sync; phải nêu rõ.
- Sau decommission: source không còn được coi là hệ thống phục vụ nhưng bản sao có thể tồn tại theo retention.

Nếu source và target cùng nhận writes mà không có quy tắc phân giải conflict, không thể biết bản nào là đúng.

### 7.3. Watermark và checkpoint

Mỗi batch/CDC workflow nên lưu checkpoint có thể kiểm toán:

- Source snapshot/LSN/offset/watermark.
- Partition/range đang xử lý.
- Last successfully applied position.
- Target version và mapping version.
- Counts/checksums theo chunk.
- Retry count và error/quarantine records.
- Timestamps và operator/operation ID.

Checkpoint phải được ghi bền vững và cập nhật nhất quán với việc apply dữ liệu. Nếu checkpoint advance trước khi data commit, có thể bỏ sót records khi resume; nếu data commit trước checkpoint, retry cần idempotency để tránh duplicate.

## 8. Approval gates và change control theo rủi ro

### 8.1. Gate theo giai đoạn

~~~mermaid
flowchart TD
    A["Request migration"] --> B["Source owner + data classification"]
    B --> C["Destination eligibility + purpose"]
    C --> D["Plan, mapping, consistency and recovery"]
    D --> E["Security / policy / access review"]
    E --> F{"Approval required and granted?"}
    F -->|No| X["BLOCKED with remediation"]
    F -->|Yes| G["Execute controlled migration"]
    G --> H["Validate data and target"]
    H --> I["Cutover approval"]
    I --> J["Transfer ownership and operate"]
    J --> K["Source retirement approval"]
    K --> L["Retention-aware decommission + audit"]
~~~

### 8.2. Những thay đổi cần re-approval

- Thay đổi destination account/project/region.
- Mở rộng data scope hoặc thêm tables/topics/prefixes.
- Thay data classification hoặc purpose.
- Thay mapping có tác động dữ liệu.
- Đổi encryption/key handling.
- Đổi transfer route hoặc vendor.
- Thay consistency/cutover/rollback plan.
- Tăng quyền đọc/ghi hoặc mở network.
- Bỏ qua validation failure.
- Thay người nhận ownership hoặc cost center.
- Chuyển từ test sang production.

Một approval không phải giấy phép chung cho mọi phiên bản của migration.

### 8.3. Change freeze và thời điểm phù hợp

Migration có thể trùng với:
- Release lớn.
- Billing cycle hoặc batch window.
- Blackout period.
- Peak traffic.
- Provider maintenance.
- Incident đang mở.
- Security event hoặc legal hold.

Change owner cần kiểm tra lịch và dependency; không giả định mọi giờ đều có thể cutover.

### 8.4. Approval và policy-as-code

Có thể tự động kiểm tra:
- Caller có quyền trên source và destination?
- Data class có được phép ở destination region/account?
- Target offering có hỗ trợ recovery/retention yêu cầu?
- Quota/capacity/egress budget đủ?
- Mapping và plan version đã được duyệt?
- Change window và approvals còn hiệu lực?
- Destination encryption/private networking đạt?
- Có data owner và receiving owner?
- Có operation ID, audit destination và support route?

Các kiểm tra có thể tự động, nhưng một số quyết định về mục đích, retention hoặc rủi ro nghiệp vụ cần người có thẩm quyền xác nhận.

## 9. Data validation: chứng minh dữ liệu đúng ở đích

Một transfer tool trả exit code 0 không đủ để chứng minh dữ liệu chính xác.

### 9.1. Các chiều validation

| Chiều | Kiểm tra | Ví dụ |
| --- | --- | --- |
| Completeness | Có đủ entities/objects/messages trong scope? | Row/object counts theo partition |
| Accuracy | Giá trị có đúng sau transformation? | Decimal, timezone, encoding |
| Consistency | Ràng buộc giữa records/datastores còn đúng? | Foreign keys, order-payment mapping |
| Uniqueness | Không mất/nhân bản keys | Primary keys, event IDs |
| Ordering | Thứ tự có giữ theo semantics? | Per-aggregate event order |
| Referential integrity | Links/foreign keys còn hợp lệ? | Order tham chiếu customer tồn tại |
| Schema conformance | Dữ liệu khớp schema đích? | Required fields/type/enum |
| Authorization | Consumer được phép và bị cấm đúng? | Positive/negative access tests |
| Operational readiness | App có hoạt động ở đích? | Smoke test, latency, error |
| Retention/lifecycle | Policy áp đúng? | TTL, versioning, hold, expiry |

### 9.2. Count không đủ

Source và target có thể cùng 1 triệu rows nhưng:
- Một số record bị thay đổi giá trị.
- Duplicate thay thế record bị thiếu.
- Null/default mapping sai.
- Foreign key tham chiếu tới ID không tồn tại.
- Timestamp dịch timezone.
- Một số records ngoài scope bị copy.
- Deleted records/tombstones không được áp dụng.

Dùng count kết hợp aggregate, checksum, key-range comparisons và business invariants.

### 9.3. Checksum và canonicalization

Checksum hữu ích khi byte representation phải giống nhau. Nhưng nếu transformation thay encoding, field order hoặc serialization, byte-level hash khác không có nghĩa dữ liệu nghiệp vụ sai.

Có thể canonicalize record theo contract trước khi hash, hoặc so sánh field/aggregate có ý nghĩa. Ghi rõ thuật toán, version, partitioning và những field cố ý biến đổi.

### 9.4. Validation có thể lấy mẫu hay phải toàn bộ?

- Với critical financial records, có thể cần kiểm tra toàn bộ hoặc đối soát theo chuẩn nghiệp vụ.
- Với dữ liệu lớn, có thể kết hợp full counts/checksums theo partition và sampling sâu.
- Với object storage, cần kiểm tra count, size, checksum, metadata, version và permission.
- Với stream, cần so sánh offsets, event IDs, partition/ordering và consumer state.
- Với cache có thể tái tạo, validation có thể tập trung khả năng rebuild và source load.

Không ghi “sample passed” như thể mọi dữ liệu đã được xác minh đầy đủ.

## 10. Chuyển database có kiểm soát

Database migration thường đòi phối hợp schema, transaction, constraints, roles, extensions, backup và application clients.

### 10.1. Các lựa chọn

| Cách | Khi phù hợp | Hạn chế |
| --- | --- | --- |
| Logical export/import | Chuyển schema/data giữa engines hoặc versions | Duration, locks, object ordering |
| Physical backup/restore | Engine/provider support tương thích | Thường gắn với engine/format và scope |
| Native replication | Giảm downtime nếu source/target hỗ trợ | Version topology, lag, DDL constraints |
| CDC pipeline | Chuyển đổi và sync linh hoạt | Schema changes, ordering, ops complexity |
| Application-level migration | Chuyển domain model hoặc business rules | Cần idempotency, validation, duration |
| Read-only cutover | Source dừng write trước chuyển | Downtime có thể dài |

### 10.2. Preflight database

- Engine/version/extension compatibility.
- Charset, collation, timezone, locale.
- Schema, indexes, constraints, sequences/identity.
- Roles, grants, functions, triggers, jobs.
- Large objects, partitioning, generated columns.
- Transaction isolation và sequence behavior.
- Connection limits, pool settings, prepared statements.
- Backup/PITR và restore test.
- Source write rate, replication lag và target capacity.
- Application driver/ORM compatibility.
- Network/TLS/IAM và secret references.

### 10.3. Sequence/identity cần chú ý

Khi copy rows, sequence ở đích có thể thấp hơn giá trị lớn nhất đã import. Ứng dụng tạo record tiếp theo có thể gặp duplicate key. Phải xác minh và đặt sequence/identity state theo engine semantics, không chỉ copy bảng dữ liệu.

### 10.4. Constraint validation

Có thể tạm trì hoãn một số constraint/index trong quá trình load để tăng tốc, nhưng phải có bước xác minh và bật lại. Không để target phục vụ production với constraint bị bỏ quên.

### 10.5. Connection cutover

Đổi endpoint cần kiểm tra:
- DNS TTL và cache.
- Connection pool cũ.
- In-flight transactions.
- TLS certificate/hostname.
- Workload identity và grants.
- Read/write routing.
- Background jobs và cron.
- Rollback routing nếu còn an toàn.

## 11. Cache migration và warm-up

Cache thường có thể rebuild, nhưng không phải lúc nào cũng mất dữ liệu an toàn. Trước khi chuyển:

- Xác định cache có chứa session, lock hoặc state quan trọng không.
- Key namespace và serialization versions.
- TTL, eviction và memory limits.
- Client/cluster protocol.
- Invalidation events và source of truth.
- Hot keys và request rate.
- Warm-up strategy và source DB capacity.
- Failover/reconnect behavior.

### 11.1. Pattern chuyển cache

1. Tạo cache target với ACL, network, metrics và quota.
2. Deploy reader hỗ trợ source/target theo feature flag khi phù hợp.
3. Warm-up có giới hạn từ source hoặc copy keys nếu semantics cho phép.
4. Chuyển một phần reads và so sánh correctness/latency.
5. Chuyển writes theo một nguồn sự thật rõ ràng.
6. Theo dõi hit rate, eviction, source DB load và errors.
7. Invalidate nguồn theo scope sau khi cutover.
8. Giữ source trong thời gian ngắn được duyệt, sau đó retire.

### 11.2. Không copy cache một cách mù quáng

Copy raw memory hoặc key dump có thể mang theo:
- Expiration semantics khác.
- Serialized payload không tương thích.
- Session/lock đã hết hạn.
- Sensitive values không được phép chuyển.
- Cache keys của tenant khác.
- Data stale so với source.

Nếu cache tái tạo được, rebuild có kiểm soát có thể an toàn hơn raw copy. Nếu cache là state quan trọng, cần thiết kế migration như chuyển datastore stateful.

## 12. Queue và event stream migration

Queue/event stream có messages đang chờ, consumer offsets, retry state, DLQ, schema versions và side effects. Chuyển broker không chỉ là copy topic.

### 12.1. Những thành phần phải inventory

- Producers, consumers và consumer groups.
- Queue/topic names, partitions, replication.
- Message IDs, ordering keys và timestamps.
- Retention, compaction, visibility timeout.
- Retry/backoff và DLQ.
- Offsets/checkpoints và committed positions.
- Schema registry/serialization versions.
- ACL/IAM, encryption và network.
- Consumer lag và processing rate.
- Side effects downstream và idempotency store.

### 12.2. Các chiến lược chuyển

- **Drain and switch:** ngừng producers, chờ queue rỗng/consumer hoàn tất, chuyển endpoint.
- **Mirror/replicate:** copy messages và tiếp tục đồng bộ trong cửa sổ chuyển.
- **Replay from source:** dùng event log/source of truth để phát lại sang target.
- **Dual publish:** producer phát tới hai nơi trong giai đoạn ngắn với dedup/idempotency.
- **Bridge/forwarder:** chuyển messages theo routing có checkpoint.

Mỗi cách có trade-off về duplicate, ordering, retention, lag và consistency. Không khẳng định exactly-once nếu semantics của broker và consumer không hỗ trợ ở phạm vi side effects.

### 12.3. Drain queue trước cutover

Nếu dùng drain:
1. Dừng/redirect producers theo change plan.
2. Theo dõi in-flight messages và consumers.
3. Chờ queue depth và active processing đạt điều kiện.
4. Xử lý retry/DLQ theo owner approval.
5. Ghi checkpoint cuối và audit.
6. Chuyển consumer/producer binding.
7. Chạy synthetic message và business smoke tests.
8. Mở producers và quan sát.
9. Giữ nguồn read-only/retained theo policy trước khi xóa.

Queue không rỗng không nhất thiết là lỗi nếu plan hỗ trợ chuyển backlog; nhưng phải biết message nào đã copy, ack hay replay.

### 12.4. Consumer offsets không thể tùy tiện copy

Offset có ý nghĩa trong một stream/partition cụ thể. Khi target tạo partition layout mới, offset cũ không nhất thiết tương ứng. Cần mapping hoặc replay checkpoint dựa event IDs/timestamps/business keys; không copy con số offset rồi giả định đã tiếp tục đúng.

### 12.5. DLQ và poison messages

Migration có thể làm messages cũ không parse được hoặc không còn tương thích. DLQ cần owner, retention, replay plan và audit. Không tự purge DLQ để làm queue trông sạch.

## 13. Object storage migration

Object transfer có thể bao gồm hàng triệu object, nhiều version, metadata, tags, retention lock, legal hold và cross-account permissions.

### 13.1. Preflight object storage

- Bucket/account/project/region nguồn và đích.
- Data class, residency và allowed destination.
- Object count, total bytes, size distribution.
- Versioning, delete markers, noncurrent versions.
- Multipart uploads chưa hoàn tất.
- Metadata, tags, content type, checksums.
- Storage class và retrieval semantics.
- Encryption key/KMS policy.
- Object lock/retention/legal hold.
- Lifecycle policies và replication rules.
- IAM, presigned URL, public access settings.
- Access logs, inventory và billing.

### 13.2. Bulk + delta object copy

1. Tạo target bucket/prefix private với policy được duyệt.
2. Copy object inventory ban đầu theo partition/prefix.
3. Verify size/checksum/metadata và object version semantics.
4. Theo dõi object được tạo/sửa/xóa trong thời gian copy.
5. Đồng bộ delta hoặc tạm dừng writers.
6. Kiểm tra target lifecycle, retention và access.
7. Chuyển application bindings/presigned URL signer.
8. Theo dõi upload/download errors.
9. Giữ source theo retention và cutover plan.
10. Decommission source sau owner approval.

### 13.3. Presigned URLs và external references

Nếu app phát URL ký trực tiếp tới bucket cũ, đổi SDK config không làm các URL đã phát tự động trỏ sang bucket mới. Cần xem thời hạn URL, external consumers, CDN/cache và database references.

Một chiến lược có thể giữ redirect/proxy hoặc chờ URL cũ hết hạn trước khi retire source, tùy semantics và security. Không public bucket nguồn chỉ để duy trì compatibility.

### 13.4. Versioning và deletion semantics

Copy current object nhưng bỏ old versions có thể làm mất khả năng khôi phục. Copy delete marker hoặc lifecycle rule sai có thể xóa dữ liệu đích. Phải xác định migration scope có gồm noncurrent versions, tags, retention/hold và legal obligations không.

## 14. Bảo vệ dữ liệu trong khi chuyển

Migration tạo thêm một đường truy cập dữ liệu. Bảo mật phải áp dụng cho **source, transport, temporary storage, destination, logs và cleanup**.

### 14.1. Controls theo giai đoạn

| Giai đoạn | Guardrails |
| --- | --- |
| Source read | Identity có quyền đọc đúng scope, time-bound khi phù hợp |
| Export/staging | Mã hóa, private storage, TTL và access review |
| Transfer | TLS/private network, egress policy, integrity |
| Transform | Tool/runtime được duyệt, secrets không hardcode |
| Destination write | Scoped identity và target-specific grants |
| Validation | Data masking/limited access, logs redacted |
| Cutover | Change approval, binding verification |
| Cleanup | Xóa temp files/credentials theo policy |
| Audit | Ai làm, dữ liệu nào, đích nào, kết quả và approvals |

### 14.2. Encryption và key management

- Dùng encryption in transit và at rest theo policy.
- Xác định ai sở hữu source key và destination key.
- Cho phép decrypt source và encrypt destination trong đúng scope.
- Không copy key material vào script/log.
- Xác minh key availability trong DR/restore.
- Xử lý key rotation trong khi transfer kéo dài.
- Đảm bảo temporary exports không nằm ngoài encryption boundary.
- Audit quyền decrypt và export.

### 14.3. Data minimization

Không chuyển toàn bộ production dataset nếu mục tiêu chỉ cần một tập dữ liệu đã phê duyệt. Có thể cần:
- Filter theo tenant, time range hoặc purpose.
- Mask/tokenize dữ liệu nhạy cảm.
- Loại bỏ secrets và fields không cần thiết.
- Giới hạn số lượng record.
- Giữ data lineage và mapping để giải thích transformations.

Việc masking có thể làm thay đổi uniqueness, referential integrity hoặc thống kê; cần test và document.

### 14.4. Không để migration credential tồn tại vô thời hạn

Tạo identity chuyên dụng theo operation, scope, thời hạn và target. Sau khi migration kết thúc:
- Revoke temporary grants.
- Rotate/revoke secrets nếu có nguy cơ exposure.
- Xóa staging credentials và temporary endpoints.
- Kiểm tra IAM roles và service accounts.
- Lưu audit metadata theo retention, không lưu secret value.

## 15. Ownership transfer: chuyển dữ liệu đi cùng trách nhiệm

Một migration có thể kết thúc bằng việc dữ liệu được lưu ở đích nhưng trách nhiệm vận hành vẫn chưa rõ. Ví dụ team-orders chuyển database sang team-commerce, nhưng không ai biết ai phê duyệt restore, ai nhận cảnh báo backup, ai trả chi phí hoặc ai được xóa resource.

**Data transfer và ownership transfer là hai hành động liên quan nhưng không đồng nhất.**

### 15.1. Các dạng ownership

| Loại ownership | Phạm vi quyết định |
| --- | --- |
| Business/data owner | Mục đích dữ liệu, classification, retention, quyền sử dụng và xác minh nghiệp vụ |
| Application owner | Ứng dụng đọc/ghi, schema/API contract và behavior |
| Resource owner | Vòng đời instance, quota, size, TTL và deletion |
| Infrastructure/operator owner | Capacity, patching, backup execution, monitoring và incident |
| Security/key owner | IAM, encryption keys, access review và controls |
| Cost owner | Budget, chargeback, invoice và residual costs |
| Receiving/support owner | Nhận ticket, on-call, runbook và service SLO |

Một nhóm có thể đảm nhận nhiều vai trò, nhưng catalog phải lưu rõ trách nhiệm cho từng loại quyết định.

### 15.2. Handover package

Đội nhận nên có đủ thông tin để vận hành mà không phải suy đoán:

- Resource IDs, source/destination references và offering versions.
- Data scope, schema/format version và mapping.
- Data classification, purpose và retention.
- Workload identities, bindings và quyền được cấp.
- Network, DNS, TLS, endpoint và secret references.
- Backup/restore policy, last verified recovery evidence.
- Monitoring dashboards, alerts, SLO và runbooks.
- Capacity/quota, scaling limits và known constraints.
- Cost center, billing tags và forecast.
- Dependencies, consumers, producers và scheduled jobs.
- Open incidents, known issues, technical debt và exceptions.
- Migration operation ID, approvals, validation reports và sign-offs.
- Support route, escalation contacts và change calendar.

### 15.3. Handover acceptance

Đội nhận cần xác nhận:
1. Có quyền truy cập đúng scope và không có quyền thừa.
2. Hiểu schema, data contract và consumer dependencies.
3. Có khả năng deploy/operate theo runbook.
4. Có alerts và dashboard thuộc quyền xem.
5. Biết backup, restore, retention và incident procedures.
6. Có quota/capacity và cost owner.
7. Chấp nhận trách nhiệm và support expectations từ thời điểm cụ thể.

Nếu đội nhận chưa đủ năng lực hoặc chưa chấp nhận ownership, trạng thái nên là **HANDOVER_PENDING**, không đánh dấu hoàn tất chỉ vì record catalog đã đổi owner.

~~~mermaid
flowchart TD
    A["Prepare handover package"] --> B["Review access, backup, alerts and runbooks"]
    B --> C{"Receiving owner accepts?"}
    C -->|No| D["HANDOVER_PENDING + actions"]
    D --> B
    C -->|Yes| E["Transfer support and cost ownership"]
    E --> F["Revoke temporary source permissions"]
    F --> G["Verify alerts, IAM and billing routing"]
    G --> H["HANDED_OVER + audit"]
~~~

### 15.4. Chuyển ownership có thể cần giữ quyền cũ tạm thời

Trong giai đoạn chuyển:
- Team nguồn có thể cần hỗ trợ điều tra dữ liệu.
- Team đích cần quyền đọc/ghi có thời hạn.
- Quyền cũ phải được thu hồi đúng thời điểm, không giữ vô thời hạn.
- Hai bên cần thống nhất ai là authoritative owner trong mỗi giai đoạn.
- Không để hai bên cùng có quyền delete/restore không kiểm soát.

Một ownership transition plan cần có start/end time, quyền tạm thời, owner cuối cùng và trigger thu hồi.

## 16. Network, capacity và logistics của data transfer

Data migration có thể bị giới hạn bởi băng thông, egress, provider API quotas, connection limits, encryption throughput hoặc target write capacity.

### 16.1. Ước lượng transfer duration

Một phép tính thô:

\[
T \approx \frac{D}{B_{\text{effective}}}
\]

Trong đó:
- \(D\) là lượng dữ liệu cần chuyển.
- \(B_{\text{effective}}\) là throughput thực tế sau overhead, throttling, retries và cạnh tranh tài nguyên.

Giả sử cần chuyển 2 TiB và throughput thực đo ổn định là 80 MiB/s. Thời gian lý thuyết xấp xỉ 7,3 giờ. Thực tế cần cộng thời gian scan/inventory, checksum, retry, delta sync, validation và cutover.

Không lấy bandwidth danh nghĩa của network làm throughput thực tế.

### 16.2. Các giới hạn cần đánh giá

- Source CPU, disk IO và connection saturation.
- Target write throughput, index build và transaction log growth.
- Network bandwidth, latency và packet loss.
- Cross-zone/region egress cost.
- Provider API request limits và object listing pagination.
- Database connection limits và replication slots.
- Queue/stream throughput, partition skew và consumer lag.
- Encryption/compression CPU.
- Temporary storage và staging quota.
- Parallelism có thể gây ảnh hưởng workload production.

### 16.3. Rate limiting và backpressure

Migration tool nên hỗ trợ:
- Giới hạn bytes/second hoặc records/second.
- Giới hạn concurrent workers.
- Retry với exponential backoff và jitter.
- Pause/resume có checkpoint.
- Giới hạn source query impact.
- Target apply queue/backpressure.
- Quota riêng cho migration operations.
- Ưu tiên workload production theo policy.

Tăng worker count không phải lúc nào cũng nhanh hơn. Nếu target DB bị saturate, tăng parallelism có thể làm application latency tăng và migration tổng thể chậm hơn.

### 16.4. Transfer route phải được phê duyệt

Nếu dữ liệu đi qua public internet, VPN, private link, agent hay temporary storage, route đó phải phù hợp với data classification và security policy. Cần xác định điểm kết thúc TLS, nơi dữ liệu được decrypt, nơi staging và logs được lưu.

Không tạo một bucket tạm public hoặc mở firewall rộng chỉ để tăng tốc migration.

### 16.5. Egress và temporary cost

Một migration có thể tạo:
- Egress source region/account.
- Storage tạm cho export/snapshot.
- Target capacity chạy song song.
- CDC/replication compute.
- Duplicate object versions.
- Restore/test instances.
- Monitoring/logging tăng.
- License hoặc provider transfer charges.

Plan phải có budget owner và cách dừng transfer nếu cost vượt ngưỡng đã duyệt.

## 17. Migration workflow trong IDP

IDP nên cung cấp workflow có trạng thái bền vững, không chỉ tạo một ticket rồi để người dùng tự phối hợp bằng tay.

### 17.1. Một state machine tham chiếu

~~~mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED
    SUBMITTED --> VALIDATING
    VALIDATING --> WAITING_APPROVAL
    VALIDATING --> REJECTED
    WAITING_APPROVAL --> APPROVED
    WAITING_APPROVAL --> REJECTED
    APPROVED --> PREPARING
    PREPARING --> COPYING
    COPYING --> SYNCING
    SYNCING --> VALIDATING_DATA
    VALIDATING_DATA --> READY_FOR_CUTOVER
    VALIDATING_DATA --> FAILED
    READY_FOR_CUTOVER --> CUTOVER_APPROVAL
    CUTOVER_APPROVAL --> CUTTING_OVER
    CUTOVER_APPROVAL --> REJECTED
    CUTTING_OVER --> VERIFYING
    VERIFYING --> COMPLETED
    VERIFYING --> RECOVERY_REQUIRED
    COPYING --> PAUSED
    SYNCING --> PAUSED
    PAUSED --> COPYING
    PAUSED --> SYNCING
    RECOVERY_REQUIRED --> COMPLETED
    RECOVERY_REQUIRED --> FAILED
    COMPLETED --> HANDOVER_PENDING
    HANDOVER_PENDING --> HANDED_OVER
~~~

Đây là một ví dụ. Workflow thực tế có thể có nhánh cancel, rollback, partial completion, approval expiry và decommission riêng.

### 17.2. Operation state khác resource state

Một migration operation có thể FAILED nhưng source vẫn READY và target chỉ chứa dữ liệu một phần. Hoặc operation COPY_COMPLETE nhưng application vẫn dùng source. Vì vậy nên theo dõi:

- **Operation state:** bước đang chạy, kết quả và lỗi.
- **Source resource state:** writable/read-only/paused/decommissioning.
- **Target resource state:** provisioning/syncing/verified/serving.
- **Data validation state:** pending/pass/fail/partial.
- **Approval state:** pending/approved/expired/revoked.
- **Ownership state:** source-owned/transitioning/target-owned.
- **Cutover state:** not-started/approved/in-progress/verified.
- **Decommission state:** retained/eligible/deleted/blocked.

Không gộp các trạng thái này vào một trường SUCCESS/FAILED duy nhất.

### 17.3. Workflow phải có checkpoint và resume

- Mỗi phase có operation ID và step ID.
- Source/target references được cố định sau approval.
- Mapping/configuration được version hóa.
- Checkpoint ghi bền vững.
- Retry không copy duplicate hoặc advance watermark sai.
- Pause có thể resume mà không bỏ qua validation.
- Nếu plan thay đổi, tạo plan version mới và đánh giá approval.
- Timeout cần reconcile actual state.
- Partial data có thể được quarantine hoặc cleanup theo policy.

## 18. API contract cho yêu cầu migration có phê duyệt

### 18.1. Tạo migration plan

Ví dụ request:

~~~http
POST /v1/data-migrations
Idempotency-Key: orders-db-migration-2026-001
Authorization: Bearer <trusted-user-token>
Content-Type: application/json

{
  "source": {
    "resourceId": "db-orders-shared-01",
    "scope": {
      "database": "orders",
      "schema": "public"
    }
  },
  "destination": {
    "offeringId": "postgresql-production-dedicated",
    "region": "approved-region-a",
    "ownerTeam": "team-orders"
  },
  "purpose": "Move orders workload to dedicated production service",
  "dataClassification": "approved-production",
  "strategy": "FULL_PLUS_CDC",
  "mappingVersion": "orders-v27-to-v28-v1",
  "consistency": "source-authoritative-until-cutover",
  "validationProfile": "orders-production-validation-v2",
  "changeReference": "CHG-2041"
}
~~~

Client không tự quyết định authorization bằng payload. Server phải xác minh caller, source owner, destination eligibility, allowed region, policy, quota và approval requirements.

### 18.2. API nhận yêu cầu

~~~http
HTTP/1.1 202 Accepted
Location: /v1/data-migrations/mig-204
Content-Type: application/json

{
  "migrationId": "mig-204",
  "state": "VALIDATING",
  "planVersion": 1,
  "statusUrl": "/v1/data-migrations/mig-204"
}
~~~

202 chỉ có nghĩa yêu cầu được nhận vào workflow. Chưa có nghĩa approval đã được cấp hoặc dữ liệu đã được copy.

### 18.3. Approval record gắn với plan version

~~~json
{
  "migrationId": "mig-204",
  "planVersion": 1,
  "approvalState": "APPROVED",
  "approvals": [
    {
      "role": "source-data-owner",
      "principal": "team-orders-data-owner",
      "decision": "APPROVED",
      "timestamp": "2026-12-01T10:00:00Z"
    },
    {
      "role": "destination-owner",
      "principal": "platform-data",
      "decision": "APPROVED",
      "timestamp": "2026-12-01T10:05:00Z"
    }
  ],
  "approvedScopeHash": "sha256:example",
  "expiresAt": "2026-12-03T10:00:00Z"
}
~~~

Hash và payload chỉ minh họa. Thực tế cần lưu approval evidence ở audit system đáng tin và kiểm tra plan version không bị thay sau khi phê duyệt.

### 18.4. Status response

~~~json
{
  "migrationId": "mig-204",
  "state": "SYNCING",
  "planVersion": 1,
  "source": {
    "resourceId": "db-orders-shared-01",
    "writeAuthority": "SOURCE"
  },
  "destination": {
    "resourceId": "db-orders-dedicated-02",
    "writeAuthority": "DISABLED"
  },
  "progress": {
    "initialCopy": "COMPLETE",
    "changeSync": "RUNNING",
    "lagSeconds": 4,
    "validation": "PENDING"
  },
  "approvalState": "APPROVED",
  "supportRoute": "platform-data-help"
}
~~~

Không hiển thị credentials, raw customer data hoặc log nhạy cảm trong status response. Thông tin source/destination chỉ hiển thị cho actor có quyền.

### 18.5. Idempotency và concurrency

- Cùng idempotency key và payload không tạo hai migration.
- Dùng key với payload khác phải trả conflict.
- Source resource version được kiểm tra trước khi bắt đầu.
- Không cho hai migration cùng thay đổi một scope source/target nếu semantics xung đột.
- Plan version tăng khi mapping, destination hoặc scope thay đổi.
- Approval cũ hết hiệu lực khi thay đổi phần được duyệt.
- Retry từng step phải kiểm tra actual state/checkpoint.
- Không tự động xóa target khi migration thất bại nếu target chứa dữ liệu cần điều tra.

## 19. Cutover: thời điểm chuyển quyền ghi và phục vụ

Cutover là một quyết định vận hành, không chỉ đổi connection string.

### 19.1. Điều kiện sẵn sàng

Trước cutover, xác minh:

- Approval và change window còn hiệu lực.
- Source/target owner và receiving operator có mặt.
- Initial copy hoàn tất.
- Delta/CDC lag đạt ngưỡng được duyệt.
- Validation bắt buộc đạt.
- Backup/recovery target sẵn sàng.
- IAM/network/TLS/secret bindings đã test.
- Application/client version tương thích.
- Producer/consumer/batch jobs có cutover plan.
- Rollback/forward recovery conditions rõ.
- Monitoring và incident support đã bật.
- Communications gửi đúng stakeholder.

### 19.2. Một quy trình cutover có freeze

1. Thông báo bắt đầu change window.
2. Dừng hoặc điều tiết writes theo plan.
3. Chờ in-flight transactions/jobs.
4. Ghi final source watermark/checkpoint.
5. Apply delta cuối và kiểm tra lag.
6. Chạy validation cuối.
7. Nhận cutover approval.
8. Chuyển bindings/endpoints/routing.
9. Chạy smoke tests và business transactions an toàn.
10. Theo dõi errors, latency, consistency và downstream effects.
11. Xác nhận target authoritative.
12. Giữ source theo rollback/retention policy đã duyệt.

~~~mermaid
sequenceDiagram
    participant Owner as Application owner
    participant IDP as IDP workflow
    participant Source as Source service
    participant Target as Target service
    participant Approver as Change approver
    Owner->>IDP: Request final cutover
    IDP->>Source: Pause writes and drain in-flight work
    Source-->>IDP: Final checkpoint
    IDP->>Target: Apply final delta and validate
    Target-->>IDP: Validation evidence
    IDP->>Approver: Request cutover approval
    Approver-->>IDP: Approve exact plan version
    IDP->>Target: Enable target write authority
    IDP->>Source: Set source read-only
    IDP-->>Owner: Verify application and announce result
~~~

### 19.3. Chuyển write authority

Một nguyên tắc quan trọng là tránh cả source và target cùng nhận writes độc lập trong lúc chưa có cơ chế conflict resolution.

Ví dụ trạng thái:
- Trước cutover: source writable, target apply-only.
- Freeze: source writes dừng, final delta được apply.
- Cutover: target được mở writes, source read-only.
- Sau xác minh: target authoritative, source chỉ giữ phục vụ rollback/retention nếu được phép.

Nếu phải dual-write, phải có protocol để giải quyết partial failure, conflict và idempotency. Không giả định hai database commit cùng lúc chỉ vì ứng dụng gửi hai request.

### 19.4. Canary cutover

Có thể chuyển một phần traffic/read workloads trước, nhưng:
- Không để read/write paths nhìn hai trạng thái dữ liệu không nhất quán.
- Không chia tenant/partition nếu khóa dữ liệu liên quan xuyên nhóm.
- Không canary một endpoint nếu consumer vẫn ghi source.
- Có metric so sánh source/target và business outcomes.
- Có điều kiện dừng rõ.

## 20. Rollback, forward recovery và giới hạn an toàn

### 20.1. Rollback phụ thuộc dữ liệu đã ghi sau cutover

Nếu target đã nhận writes mới, quay về source cũ có thể mất dữ liệu. Cần một trong các khả năng:
- Reverse replication/CDC đã được thiết kế và test.
- Tạm dừng writes và reconcile delta về source.
- Chuyển tiếp bằng forward-fix, không quay về source.
- Restore/repair có kiểm soát theo incident plan.

Không ghi rollback “đổi DNS về nguồn” nếu chưa chứng minh source có mọi writes đã được chấp nhận.

### 20.2. Decision table

| Tình huống | Hành động có thể phù hợp |
| --- | --- |
| Chưa copy, validation chưa chạy | Hủy operation, source giữ nguyên |
| Copy một phần, source vẫn authoritative | Pause/resume hoặc cleanup target theo policy |
| Sync lag cao trước cutover | Không cutover, tiếp tục sync hoặc reschedule |
| Validation fail trước cutover | Giữ source, điều tra mapping/data |
| Cutover chưa mở target writes | Có thể chuyển binding về source theo plan |
| Target đã nhận writes | Đánh giá reverse sync/forward recovery; không rollback mù |
| Data corruption ở target | Cô lập target, giữ evidence, recovery theo backup/log |
| Source bị xóa sau cutover | Dùng recovery path được kiểm chứng; không giả định có thể quay lại |

### 20.3. Rollback criteria

- Error rate vượt threshold.
- Business invariant mismatch.
- Target latency/throughput không đạt.
- Replication/CDC lag không kiểm soát.
- Authorization/data leakage.
- Queue duplicate/loss hoặc ordering failure.
- Target backup/monitoring không hoạt động.
- Receiving owner không thể vận hành theo support contract.

Các ngưỡng phải được ghi trong change plan và phù hợp workload. Khi rollback không an toàn, kích hoạt forward recovery và thông báo rõ.

## 21. Chuyển giao dữ liệu có phê duyệt giữa teams/accounts/providers

Không phải migration nào cũng do cùng một team thực hiện. Có thể chuyển từ team A sang team B, từ shared platform sang managed service hoặc từ provider cũ sang provider mới.

### 21.1. Trước khi chuyển quyền

Xác minh:
- Data owner có quyền chuyển ownership không?
- Team nhận có đủ entitlement, training và support capability?
- Contract/legal/data processing requirements có cho phép?
- Destination có phù hợp classification và residency?
- Cost center và budget đã nhận?
- Access review hoàn tất?
- Retention/backup/restore trách nhiệm chuyển như thế nào?
- Incident mở và nghĩa vụ support đang tồn tại ra sao?

### 21.2. Transfer of ownership checklist

- Chốt danh sách resource/data scope.
- Chốt thời điểm chuyển authoritative owner.
- Chuyển catalog references và metadata.
- Cấp destination roles/bindings theo least privilege.
- Revoke quyền source team theo thời điểm.
- Chuyển alert routing và on-call.
- Chuyển cost tags/billing ownership.
- Chuyển backup policy, restore authority và retention responsibility.
- Chuyển runbooks, dashboards, known issues và exception records.
- Nhận sign-off của receiving owner.
- Ghi audit và effective timestamp.

### 21.3. Provider-to-provider transfer

Ngoài các bước trên, cần:
- Xác định export format và portability limits.
- Kiểm tra schema/protocol differences.
- Tính egress/ingress, throttling và transfer time.
- Key management ở hai bên.
- Data residency và deletion evidence tại provider cũ.
- Support escalation và trách nhiệm khi lỗi giữa ranh giới provider.
- Exit plan để không còn bản sao ngoài hợp đồng.

## 22. Xử lý lỗi một phần và reconciliation

Migration dài thường không atomic. Một phần dữ liệu có thể đã copy trong khi phần khác lỗi.

### 22.1. Những lỗi thường gặp

- Network drop sau khi một batch đã commit.
- Target apply thành công nhưng checkpoint chưa cập nhật.
- Checkpoint advance nhưng target transaction chưa commit.
- CDC log hết retention trước khi sync xong.
- Mapping lỗi ở một subset records.
- Object copy bỏ sót versions hoặc metadata.
- Queue mirror copy message nhưng ack source không đồng bộ.
- Permission hết hạn giữa operation.
- Approval hết hạn trong khi workflow đang pause.
- Provider timeout nhưng resource thực tế đã được tạo.

### 22.2. Reconciliation strategy

1. Đọc operation checkpoint và plan version.
2. Đối chiếu actual source/target state.
3. Xác định batch/partition đã commit thực sự.
4. Dùng idempotency key hoặc stable record/event IDs.
5. Retry phần an toàn; quarantine record lỗi.
6. Không bỏ qua validation failures để tăng progress.
7. Nếu source change log đã hết, đánh giá full resnapshot hoặc resync.
8. Cập nhật approval nếu scope/plan thay đổi.
9. Ghi audit các record/partitions được sửa hoặc bỏ.
10. Chỉ resume cutover khi điều kiện đạt.

### 22.3. Partial success phải hiển thị đúng

Ví dụ 99% objects đã copy nhưng 1% bị lỗi permissions. Không báo migration COMPLETED. Có thể hiển thị PARTIAL, kèm:
- Tổng số/bytes đã copy.
- Failed partitions/objects theo quyền.
- Retryability.
- Owner/remediation.
- Source và target authority.
- Data retention của bản copy một phần.
- Cost/resource cleanup.
- Điều kiện để resume.

## 23. Decommission nguồn sau migration

Nguồn chỉ được retire sau khi target được nghiệm thu và có phê duyệt riêng theo data lifecycle.

### 23.1. Preflight decommission

- Target authoritative và application health đạt.
- Tất cả consumers đã chuyển hoặc exception được duyệt.
- Scheduled jobs và external clients đã được inventory.
- Source không còn writes hoặc bindings ngoài dự kiến.
- Data owner xác nhận dữ liệu cần giữ.
- Backup/retention/legal hold được đánh giá.
- Encryption keys và export copies được quản lý.
- Logs/audit được giữ theo policy.
- Cost residual và resource dependencies được kiểm tra.
- Deletion approval đúng thẩm quyền.

### 23.2. Không xóa nguồn ngay khi target xanh

Có thể cần source read-only trong một rollback window. Nhưng rollback window phải có ngày hết hạn và tiêu chí rõ, tránh để nguồn cũ chạy mãi và tạo hai authoritative copies.

### 23.3. Delete không có nghĩa mọi bản sao biến mất

Sau khi source instance bị xóa, có thể còn:
- Snapshot/backup.
- Export files hoặc staging objects.
- Object versions/replicas.
- Queue DLQ/replay archive.
- Temporary recovery targets.
- Logs/audit evidence.
- Keys và IAM roles.
- Cost reservations hoặc storage.

Mỗi phần phải được giữ/xóa theo data policy và được ghi nhận. Không báo xóa vĩnh viễn khi chỉ xóa resource compute.

## 24. Ownership, support và trách nhiệm vận hành sau chuyển

### 24.1. RACI tham chiếu

| Hoạt động | Source owner | Receiving owner | Platform team | DBA/SRE | Security/Governance |
| --- | --- | --- | --- | --- | --- |
| Khai báo mục đích/phạm vi | A/R | C | C | C | C |
| Chọn destination | C | R | R | C | A/C theo policy |
| Approve data transfer | A | C | C | C | A/C theo data class |
| Chuẩn bị resource | C | C | A/R | R | C |
| Thực thi copy/sync | C | C | R | A/R theo service | C |
| Validate dữ liệu | C | A/R | C | R | C |
| Approve cutover | C | A/R | R | C | C |
| Handover operations | C | A/R | R | R | C |
| Decommission source | A/R | C | R | C | A/C theo policy |

RACI cụ thể phụ thuộc tổ chức; ký hiệu A/R ở một dòng không thay thế việc chỉ định người chịu trách nhiệm cuối cùng. Nên có một accountable owner duy nhất cho từng quyết định.

### 24.2. Support contract sau chuyển

Đội nhận cần biết:
- Service tier và support hours.
- SLO/SLI và alert thresholds.
- On-call route và severity definitions.
- Backup/restore responsibilities.
- Change/maintenance windows.
- Capacity/quota escalation.
- Security/access review.
- Known limitations và technical debt.
- Cost center và billing owner.
- Runbook, dashboard và operational documentation.

### 24.3. Handover không chỉ là chuyển team tag

Nếu catalog đổi owner nhưng alert vẫn gửi team cũ, backup job do account cũ quản lý hoặc secret vẫn thuộc project cũ, ownership chưa thực sự được chuyển.

Cần kiểm tra actual IAM, alert routing, provider account, key policy, billing và support permissions sau khi metadata thay đổi.

## 25. Metrics và SLI cho migration lifecycle

### 25.1. Outcome metrics

| Metric | Ý nghĩa |
| --- | --- |
| Migration completion rate | Tỷ lệ operation đạt terminal state đã xác minh |
| Data validation pass rate | Tỷ lệ scope/partitions đạt validation |
| Cutover success rate | Tỷ lệ chuyển workload không cần recovery |
| Data discrepancy count | Records/objects/events thiếu, thừa hoặc sai |
| CDC/replication lag | Độ trễ giữa source và target |
| Downtime | Thời gian service không phục vụ theo định nghĩa |
| Actual data loss/RPO gap | Khoảng dữ liệu không được chuyển/khôi phục |
| Time to verified target | Từ request đến dữ liệu/app đạt điều kiện |
| Approval lead time | Thời gian từ submit tới approval |
| Manual intervention rate | Mức cần operator thao tác ngoài workflow |
| Rollback/forward-recovery rate | Tỷ lệ migration cần recovery |
| Handover acceptance | Tỷ lệ đội nhận chấp thuận đủ trách nhiệm |
| Residual source count | Resource/copy/permission còn sau migration |
| Cost variance | Chênh chi phí thực tế so với plan |
| Policy violation count | Chuyển dữ liệu sai scope/quyền/region |

### 25.2. Phân khúc metrics

Theo:
- Resource type: database/cache/queue/stream/object storage.
- Migration strategy: offline, snapshot, CDC, dual-write, batch.
- Source/destination provider/account/region.
- Data class và environment.
- Shared/dedicated.
- Data size, write rate và concurrency.
- Team/owner và support tier.
- Approval path: self-service, approved, assisted.
- Schema/mapping version.
- Cutover mode và recovery outcome.

Không dùng một average duration cho mọi migration: chuyển một bucket vài GB khác với database nhiều TB có write traffic liên tục.

### 25.3. Guardrails song song

- Không migration khi thiếu data owner hoặc destination approval.
- Không có unauthorized data export hoặc public staging.
- Không cutover khi required validation chưa đạt.
- Không bỏ qua failed records nếu policy yêu cầu complete transfer.
- Không xóa source khi còn dependency hoặc retention hold.
- Không báo handover khi receiving owner chưa chấp thuận.
- Không để temporary credentials/resources tồn tại quá hạn.
- Không mở dual-write mà thiếu conflict/idempotency strategy.
- Không để CDC lag vượt ngưỡng rồi cutover.
- Không tính operation accepted là completed.

## 26. TCO và chi phí chuyển dữ liệu

### 26.1. Các thành phần

| Nhóm | Ví dụ |
| --- | --- |
| Transfer | Egress, network, API requests |
| Compute | Export workers, CDC, transformation, validation |
| Storage | Staging, target, duplicate copies, snapshots |
| Security | KMS, secrets, private endpoints, audit |
| Downtime | Lost throughput, delayed releases, business impact |
| Dual-run | Source và target cùng tồn tại |
| Operations | DBA/SRE, change management, support |
| Validation | Checksums, reconciliation, test environments |
| Cleanup | Source retirement, residual backups, temporary resources |
| Risk reserve | Contingency cho retries, resync, rollback hoặc forward-fix |

### 26.2. Phép tính minh họa

Giả sử chuyển 4 TiB object data:

- Egress + request cost giả định: 45 đơn vị tiền.
- Transfer worker/compute: 18 đơn vị.
- Staging storage trong 2 ngày: 7 đơn vị.
- Validation và test: 12 đơn vị.
- Dual-run trong cửa sổ cutover: 30 đơn vị.
- Cleanup/retained-copy review: 8 đơn vị.

Tổng chi phí trực tiếp giả định:

\[
45+18+7+12+30+8=120\ \text{đơn vị tiền}
\]

Con số chưa gồm công sức con người, downtime/business impact và chi phí lâu dài của target. Không gọi đây là TCO đầy đủ nếu các khoản đó chưa được ước lượng.

### 26.3. Dự phòng thời gian và ngân sách

Plan nên có:
- Baseline duration.
- Throughput measured.
- Retry/resync allowance.
- CDC lag catch-up.
- Validation window.
- Cutover window.
- Dual-run expiry.
- Temporary resource expiry.
- Budget alert/stop threshold.

Không để migration tự chạy vô hạn khi target capacity hoặc egress cost vượt dự toán.

## 27. Case study: chuyển shared PostgreSQL sang dedicated production

**Bối cảnh giả định:** Công ty Sao Biển có 12 nhóm ứng dụng dùng shared PostgreSQL cluster cho dev/test và một số workload production cũ. Team-orders cần chuyển database orders sang dedicated managed PostgreSQL để có capacity, backup và maintenance contract riêng.

Nguồn:
- Shared instance db-shared-01.
- Database orders, schema v27.
- Consumer: order-api, billing-worker và reporting-job.
- Một CDC stream được dùng bởi analytics.
- Backup policy shared instance có snapshot nhưng restore tenant riêng cần assisted path.

Đích:
- Dedicated instance db-orders-prod-02.
- Engine target được xác nhận tương thích.
- Private network, workload identity, TLS và backup policy production.
- Cost center team-orders.

### 27.1. Preflight và approvals

- Source data owner xác nhận scope database orders.
- Destination owner xác nhận region/account và offering.
- Security review access và key.
- DBA đánh giá engine, extension, schema, size và replication.
- Application owners xác nhận driver/client.
- Reporting-job owner xác nhận lịch chạy.
- Data owner duyệt validation invariants và cutover impact.
- Change owner chốt maintenance window, rollback/forward plan.

### 27.2. Strategy

Chọn **initial snapshot + CDC** để giảm downtime:

1. Tạo dedicated target và cấu hình access/monitoring/backup.
2. Snapshot/initial copy database orders.
3. Bắt đầu CDC từ checkpoint được xác minh.
4. Theo dõi lag, errors và target apply.
5. Chạy validation theo bảng/partition.
6. Rehearse cutover trong staging.
7. Freeze source writes trong change window.
8. Apply final changes và verify.
9. Approve cutover, đổi binding/endpoint.
10. Chạy application smoke tests và đối soát billing/reporting.
11. Theo dõi trong rollback window.
12. Handover operations và sau đó decommission database nguồn theo retention.

### 27.3. Failure scenario

Trong quá trình CDC, một schema change được deploy ở source nhưng mapping chưa hỗ trợ. Một số changes bị quarantine và lag tăng.

Hành động:
- Pause cutover.
- Giữ source authoritative.
- Xác định schema/mapping version.
- Phê duyệt mapping update nếu scope/data transformation đổi.
- Reprocess quarantined changes theo checkpoint.
- Chạy lại validation.
- Không bỏ qua records lỗi để kịp maintenance window.

### 27.4. Sau cutover

- Target là authoritative.
- Source chuyển read-only theo thời gian được duyệt.
- Reporting job và analytics consumer được xác nhận.
- Alerts, backup/restore, billing và on-call chuyển cho team nhận.
- Source retained snapshot/database được theo policy.
- Temporary CDC resources/credentials được revoke.
- Audit migration và handover sign-off được lưu.

## 28. Anti-patterns trong migration và data transfer

| Anti-pattern | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Copy trước rồi xin approval sau | Dữ liệu đã rời khỏi boundary trái phép | Approval trước khi đọc/transfer |
| Client tự khai data class | Bypass policy | Server-side classification lookup |
| Chỉ kiểm tra row count | Có thể thiếu/sai dữ liệu | Checksums, invariants, referential integrity |
| Dùng timestamp delta không kiểm soát | Bỏ sót commit do clock/order | CDC/checkpoint semantics |
| Dual-write hai DB bằng hai request | Divergence và duplicate | Outbox/CDC/idempotency/reconcile |
| Cutover khi CDC lag còn cao | Mất changes cuối | Catch-up threshold và final freeze |
| Coi provider 202 là copy complete | Operation chưa xong | Durable status và verified terminal state |
| Cùng một admin credential cho mọi bước | Blast radius và khó audit | Scoped identities, separation of duties |
| Chuyển production data xuống dev | Rò dữ liệu | Masking/approved recovery environment |
| Không inventory scheduled jobs | Consumer cũ bị bỏ quên | Dependency discovery và owner confirmation |
| Copy object current versions nhưng bỏ old versions | Mất recovery/history | Version/retention scope rõ |
| Copy queue offsets như số nguyên | Consumer đọc sai vị trí | Mapping theo event IDs/checkpoints |
| Không xử lý DLQ | Message lỗi bị bỏ hoặc replay sai | DLQ owner, replay plan, audit |
| Warm cache bằng cách tải toàn bộ source | Database nguồn quá tải | Throttle, prioritization, backpressure |
| Không kiểm tra sequence/identity DB | Duplicate key sau import | Verify sequence state |
| Không giữ source sau cutover | Không có đường recovery đã định | Rollback window/retention policy |
| Rollback bằng DNS dù target đã nhận writes | Mất dữ liệu | Reverse sync hoặc forward recovery |
| Xóa source ngay khi target xanh | Có thể còn dependency/hold | Separate decommission approval |
| Handover chỉ đổi catalog owner | Alert/keys/billing còn ở đội cũ | Acceptance checklist và verification |
| Staging export không có TTL | Dữ liệu nhạy cảm tồn tại lâu | Expiry, encryption, cleanup |
| Bỏ qua key lifecycle | Backup/target không đọc được | Key access/rotation validation |
| Transfer parallelism không giới hạn | Noisy neighbor và incident | Rate limit, concurrency quota |
| Chỉ đo transfer bytes | Không biết data correctness | Validation and business outcomes |
| Không lưu mapping version | Không tái lập được kết quả | Versioned mapping/checkpoint |
| Resume bằng cách chạy lại toàn bộ | Duplicate và chi phí | Durable checkpoint/idempotency |
| Coi transfer success là ownership accepted | Không ai chịu support | Receiving owner sign-off |
| Xóa dữ liệu source theo yêu cầu người gọi | Vi phạm retention/hold | Data owner/deletion approval |
| Không đối soát residual cost | Backup/staging vẫn phát sinh phí | Resource/copy inventory |
| Approval không gắn plan version | Scope thay đổi sau khi duyệt | Approved plan hash/version |

## 29. Bài tập thực hành: chuyển database, event và object data có phê duyệt

**Bối cảnh giả định:** Một công ty có 15 nhóm ứng dụng. IDP hỗ trợ PostgreSQL shared, PostgreSQL dedicated, shared event broker, private object storage, workload identity, secret manager, service catalog, audit và self-service API. Một nhóm muốn tách dữ liệu khỏi shared platform sang một account do business unit quản lý.

Nhu cầu:
- Database orders có 900 GiB dữ liệu và write rate biến động.
- Một event stream giữ message 45 ngày, có 6 consumers.
- Bucket invoices có 2,5 triệu objects, versioning và retention policy.
- Một batch job chạy mỗi đêm.
- Source owner muốn giữ read-only 14 ngày sau cutover.
- Destination owner chưa xác nhận key policy và backup/restore support.
- Data owner yêu cầu validation trước khi chuyển traffic.
- Team ứng dụng đề xuất dual-write để giảm downtime.

Trong pilot có 80 yêu cầu migration độc lập:
- 60 nằm trong offering/policy scope.
- 45 gửi qua IDP.
- 36 đạt verified completion mà không cần operator thao tác thay.
- 9 chưa hoàn tất: 3 thiếu approval, 2 lỗi mapping, 2 CDC lag cao, 1 key access, 1 validation mismatch.
- 20 ngoài scope vì destination chưa được phê duyệt.

### 29.1. Nhiệm vụ

1. Phân biệt data transfer, migration, replication, CDC, restore, cutover và ownership handover.
2. Xây inventory cho database, event stream, bucket, batch job và consumers.
3. Xác định data owner, source owner, destination owner và các approval gates.
4. Đánh giá dual-write đề xuất; nêu các tình huống divergence và phương án thay thế.
5. Chọn chiến lược migration cho database 900 GiB và ước lượng thời gian/throughput cần đo.
6. Thiết kế CDC checkpoint, lag threshold, retry và quarantine.
7. Xây mapping/schema compatibility plan.
8. Đề xuất event stream migration có xử lý offsets, replay window và 6 consumers.
9. Thiết kế object transfer bao gồm versions, metadata, retention, checksums và delete markers.
10. Xây validation matrix gồm counts, checksums, business invariants và negative access tests.
11. Viết state machine và API request/approval/status.
12. Định nghĩa cutover freeze, final delta, write authority và rollback criteria.
13. Nêu điều kiện decommission source sau 14 ngày read-only.
14. Viết receiving handover package và RACI.
15. Tính coverage, adoption, self-service completion trong starts, trong scope và overall.
16. Đề xuất metrics, budget controls và residual-resource alerts.
17. Nêu lý do chưa thể chạy migration khi destination owner chưa xác nhận key policy và backup support.

### 29.2. Gợi ý tính toán

\[
Coverage=\frac{60}{80}=75\%
\]

\[
Adoption_{\text{scope}}=\frac{45}{60}=75\%
\]

\[
Completion_{\text{IDP starts}}=\frac{36}{45}=80\%
\]

\[
SelfService_{\text{scope}}=\frac{36}{60}=60\%
\]

\[
SelfService_{\text{overall}}=\frac{36}{80}=45\%
\]

Ba yêu cầu thiếu approval là kết quả bị chặn đúng nếu approval bắt buộc chưa có. Hai CDC lag cao và hai mapping errors là các vấn đề kỹ thuật/plan cần remediation. Không gộp mọi trường hợp thành một technical failure rate.

### 29.3. Gợi ý lời giải

- **Destination chưa được duyệt:** chưa chuyển dữ liệu thật; xác minh region/account, key, backup, retention và owner trước.
- **Database:** full snapshot + CDC là ứng viên nếu source/target hỗ trợ và schema changes được quản lý; final freeze/catch-up trước cutover.
- **Dual-write:** chỉ dùng nếu có outbox/idempotency/consistency strategy; nếu không, tránh tạo hai nguồn sự thật.
- **Event stream:** inventory 6 consumers, offsets, schema versions, retention 45 ngày, DLQ và replay semantics.
- **Object:** copy version/metadata/retention đúng scope, kiểm tra checksum và permissions; không chỉ copy current object.
- **Validation:** data owner ký kết quả và business invariants trước cutover.
- **Source retention 14 ngày:** cần xác định read-only, không còn consumer/writer, backup/hold và ngày decommission riêng.
- **Handover:** destination owner nhận IAM, alert, runbook, backup/restore, cost và on-call trước khi đánh dấu transferred.

## 30. Checklist trước khi bắt đầu và đóng một migration

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Source và destination đã xác định? | Resource IDs, account/region, scope |
| Data owner và purpose rõ? | Ownership và business justification |
| Classification/residency đã kiểm tra? | Policy decision |
| Destination có đủ điều kiện? | Offering, key, backup, network, support |
| Approval gắn với plan version? | Actor, approver, timestamp, scope |
| Source/destination inventory đầy đủ? | Schema, volume, consumers, dependencies |
| Mapping/version đã review? | Contract, transformation tests |
| Consistency model đã rõ? | Source of truth, CDC/watermark, ordering |
| Strategy phù hợp? | Offline/snapshot/CDC/replication/batch |
| Throughput và capacity đã đo? | Load test, quota, rate limits |
| Transfer route an toàn? | TLS/private network, encryption |
| Temporary data có TTL? | Staging policy và cleanup owner |
| Credentials có scope và expiry? | Migration identity, secret refs |
| Backup/recovery có sẵn? | Restore evidence và rollback assumptions |
| Validation criteria cụ thể? | Counts, checksums, invariants, access tests |
| Batch/checkpoint có thể resume? | Durable state, idempotency |
| CDC/replication lag có ngưỡng? | Monitoring và cutover gate |
| Queue/stream semantics đã kiểm tra? | Offsets, DLQ, ordering, replay |
| Object versions/metadata có trong scope? | Inventory, retention, checksum |
| Cutover window và freeze plan? | Change approval, communications |
| Write authority rõ ở từng giai đoạn? | Source/target state |
| Rollback có thật sự khả thi? | Reverse sync hoặc forward-recovery decision |
| Owner nghiệm thu dữ liệu? | Signed validation report |
| Receiving owner đã chấp nhận? | Handover acceptance |
| IAM/alerts/keys/billing đã chuyển? | Post-handover verification |
| Source decommission có approval? | Dependency, retention, hold review |
| Residual copies được inventory? | Backups, exports, versions, staging |
| Temporary access đã revoke? | IAM audit |
| Cost được đối soát? | Egress, dual-run, backup, residual |
| Audit evidence đầy đủ? | Request, approval, operations, validation |
| Có post-migration review? | Lessons, incidents, follow-up owners |

## 31. Ghi nhớ

- **Migration là một hành trình có phê duyệt**, không chỉ là copy dữ liệu từ nguồn sang đích. Cần mục đích hợp lệ, owner, destination, data scope và quyền trước khi transfer.
- Phân biệt data migration, data transfer, replication, CDC, restore, cutover, archival, ownership transfer và decommission.
- Một plan tốt ghi rõ source/target, schema mapping, consistency, downtime, RPO/RTO, capacity, cost, validation, rollback/forward recovery và handover.
- Chọn offline, snapshot, bulk-plus-delta, CDC, replication, dual-write hay replay theo semantics và workload; **không có phương pháp nào tự bảo đảm zero data loss**.
- Database cần quan tâm transaction/schema/sequence/constraints; cache cần key/TTL/warm-up; queue/stream cần messages, offsets, ordering, DLQ và idempotency; object storage cần versions, metadata, retention và checksum.
- Approval phải gắn với **plan version và data scope**. Thay destination, purpose, data class, mapping hoặc quyền có thể đòi re-approval.
- Validation không chỉ là row count hoặc bytes copied; cần completeness, accuracy, consistency, referential integrity, ordering, permissions và business invariants.
- **Cutover chuyển write authority**; phải xác định source of truth ở từng giai đoạn, final delta, freeze, rollback criteria và khi nào chỉ còn forward recovery.
- Ownership transfer cần receiving owner chấp nhận runbooks, alerts, IAM, backup/restore, support và chi phí. Đổi team tag không phải handover.
- Source chỉ được decommission sau validation, cutover, handover, dependency review, retention/hold và approval riêng.
- Migration phải có checkpoint, idempotency, retry/reconcile và trạng thái partial để tránh duplicate, bỏ sót hoặc báo thành công sai.
- Đo thời gian đến verified target, data discrepancies, lag, downtime, approval lead time, manual toil, cost variance và residual resources.
- IDP trưởng thành cung cấp golden path để developer **lập kế hoạch, xin duyệt, chuyển dữ liệu, kiểm chứng, cutover và bàn giao** với quyền và bằng chứng rõ ràng.

**Câu hỏi tự kiểm tra:** Một database đã copy xong và row counts trùng khớp, nhưng CDC vẫn có lag, destination owner chưa nhận backup/restore responsibility và một scheduled job chưa được inventory. Bạn sẽ giữ trạng thái migration nào, cần thêm bằng chứng/approval gì và điều kiện nào mới cho phép cutover?

