# Hard delete — Xóa dữ liệu vĩnh viễn theo phạm vi và vòng đời được kiểm soát

## 1. Hard delete là gì?

**Hard delete** là thao tác loại bỏ bản ghi hoặc đối tượng khỏi hệ thống lưu trữ có hiệu lực, thay vì chỉ đánh dấu “đã xóa” hoặc ẩn khỏi giao diện. Trong ứng dụng, thuật ngữ này thường chỉ việc thực thi lệnh `DELETE` trong database hoặc xóa một object ở storage.

Điểm quan trọng: **đã xóa khỏi active database không đồng nghĩa dữ liệu đã biến mất tức thời khỏi mọi bản sao vật lý, log, backup, index hoặc hệ thống nhận khác**. Một lệnh SQL thành công là bằng chứng trong phạm vi transaction và bảng tương ứng, không phải bằng chứng universal physical erasure.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, chương **Data deletion** liên kết hard delete với kiểm kê dữ liệu, phân loại nhãn, purpose limitation, retention, bảo vệ bản sao, dữ liệu thử nghiệm và quyền của chủ thể. Việc xóa phải **đúng điều kiện, đúng chủ thể, đúng nơi lưu và có thể chứng minh bằng evidence** mà không tạo thêm dữ liệu nhạy cảm trong audit.

Ví dụ, xóa `customers` ở DB nhưng bỏ qua `support_tickets`, `search_documents`, `export_files`, `analytics_events` và `backup_snapshots` là xóa chưa hoàn chỉnh theo nghĩa toàn hệ thống. Ngược lại, xóa cả hóa đơn chỉ vì một profile đã được yêu cầu xóa cũng có thể sai nếu hóa đơn phải được giữ hợp lệ.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt soft delete, hard delete, purge, anonymization và crypto-erasure.
2. Xác định scope xóa theo subject, verified aliases, tenant, record, field và data recipients.
3. Kiểm tra retention/hold/authorization trước các thao tác không thể đảo ngược.
4. Xóa row quan hệ có guard, FK/cascade và transaction chính xác.
5. Giải thích PostgreSQL MVCC, WAL, VACUUM và replica không đồng nghĩa secure wipe.
6. Xử lý object versions, index, cache, CDC, warehouse, logs và file exports.
7. Đánh giá vai trò của backups và restore gate khi việc xóa tức thời không khả thi.
8. Thiết kế deletion workflow phân tán, outbox, idempotency và reconciliation.
9. Xây audit và test chứng minh trạng thái từng target một cách trung thực.
10. Thực hành với policy YAML, SQL/giả mã và tình huống multi-tenant.

## 2. So sánh các khái niệm xóa và giảm dữ liệu

| Cơ chế | Hành vi | Không tự chứng minh |
|---|---|---|
| **Soft delete** | Set `deleted_at`/`is_deleted`; dữ liệu còn trong storage | Đã xóa bản ghi vật lý |
| **Hard delete** | Xóa row/object khỏi logical active store | WAL, backups và replicas đã mất hết |
| **Purge** | Thu dọn tập dữ liệu/copies theo retention và scope | Đã bao phủ nơi ngoài inventory |
| **Tombstone** | Dấu tối thiểu ngăn tái nhập/phục hồi | Không còn dữ liệu liên kết cá nhân |
| **Crypto-erasure** | Loại bỏ khóa giải mã theo thiết kế | Không có plaintext/khóa sao lưu khác |
| **Masking/redaction** | Loại/che giá trị ở một đầu ra | Dữ liệu nguồn đã xóa |
| **Pseudonymization** | Thay ID trực tiếp bằng tham chiếu | Đã thực sự ẩn danh |
| **Anonymization** | Biến đổi giảm khả năng nhận dạng theo threat model | Không thể suy luận trong mọi hoàn cảnh |
| **Archive** | Chuyển dữ liệu ít dùng sang vùng khác để giữ hợp lệ | Archive là deletion |
| **Backup expiration** | Xóa snapshot theo lịch DR | Active DB đã xóa record cùng lúc |

### 2.1. Soft delete có thể là một bước, không phải kết quả cuối

~~~sql
UPDATE customer_profiles
SET deleted_at = CURRENT_TIMESTAMP
WHERE tenant_id = :trusted_tenant
  AND profile_id = :authorized_profile;
~~~

Đây vẫn là **soft delete**. Nó có thể giúp tạm ngăn việc phục vụ hồ sơ trong lúc review dependency và legal hold. Nếu record vẫn nằm trong DB, **không đánh dấu `hard_delete_verified`**.

### 2.2. “Xóa vĩnh viễn” phải có ranh giới

Báo cáo thực thi phải chỉ rõ:

- Đã xóa ở storage nào, key/version/record scope nào?
- Đã verify được bằng truy vấn/API nào?
- Những bản sao nào có độ trễ/retention riêng?
- Backup/DR có thể phục hồi bản cũ không và chặn thế nào?
- Vendor nào còn pending?
- Hold hoặc nghĩa vụ nào khiến một phần dữ liệu phải giữ?
- Kết luận cuối áp dụng cho những target nào?

Một câu `DELETE 1` hoặc HTTP `204 No Content` không đủ cho tuyên bố “mọi nơi đã được xóa”.

## 3. Kích hoạt yêu cầu hard delete theo purpose và retention

Các trigger hợp lệ có thể gồm: hết retention, hoàn thành mục đích, yêu cầu của chủ thể được xác minh, dọn dữ liệu thu thập nhầm, xóa bản staging sau ETL, cleanup file export, hủy môi trường thử nghiệm, chấm dứt tích hợp provider hoặc xử lý một bản sao không còn cần thiết.

### 3.1. Câu hỏi trước khi xóa

1. **Ai yêu cầu?** Đã xác minh identity và thẩm quyền xóa chưa?
2. **Xóa gì?** Subject/tenant/records/fields/copies nào?
3. **Vì sao?** Purpose đã hết hay retention đến hạn?
4. **Có ngoại lệ giữ?** Legal hold, tranh chấp, nghĩa vụ, DR?
5. **Dữ liệu nằm đâu?** Source, index, cache, analytics, queue, object versions, recipients?
6. **Có dependency nào?** Foreign keys, records chứa dữ liệu nhiều chủ thể?
7. **Xóa nhầm được không?** Identity matches chưa chắc chắn, tenant scope chưa rõ?
8. **Khi nào hoàn tất?** Evidence và trạng thái của từng đích là gì?

**Classification xác định bảo vệ**, không tự là lịch xóa. Dữ liệu nhãn Restricted vẫn có thể cần giữ đúng phạm vi khi còn nghĩa vụ; dữ liệu Internal cũng không nên giữ mãi khi hết mục đích.

### 3.2. Một yêu cầu không tự xóa mọi field

Ví dụ profile contact có thể đủ điều kiện hard delete nhưng một số thông tin giao dịch thuộc recordkeeping vẫn được giữ. Phải tìm **phần nhỏ nhất** còn cần thiết, hạn chế quyền và không dùng tiếp ngoài purpose, thay vì giữ nguyên toàn hồ sơ hoặc xóa toàn bộ.

## 4. Scope: subject, tenant, record, field và các bản sao

~~~text
verified subject identity
  +-- tenant A / profile / contact / sessions
  |      +-- orders / invoices / payment references
  |      +-- support tickets / messages / attachments
  |      +-- export objects / search / BI / telemetry
  +-- tenant B / independent memberships and rights
  +-- recipients / vendors
  +-- backups / replicas / archives / queue / DLQ
~~~

### 4.1. Định danh phải được xác minh

Một người có thể có nhiều IDs/aliases. Phân biệt:

- **Verified alias:** có căn cứ đáng tin thuộc cùng chủ thể.
- **Candidate alias:** giống tên/email nhưng chưa chắc.
- **Shared ID/contact:** hộ gia đình, phòng ban hoặc tài khoản chung.
- **Business reference:** mã đơn/ticket chứa thông tin nhiều chủ thể.
- **Pseudonymous ID:** vẫn có thể liên kết từ bên ngoài hoặc nội bộ.

Không tự gộp người theo số điện thoại hay cùng tên để xóa nhiều hồ sơ. Xóa nhầm của một người khác là sự cố về integrity.

### 4.2. Tenant isolation

Tài khoản tenant A không tự cấp quyền xóa record ở tenant B, ngay cả khi cùng email. Scoping phải dùng **trusted tenant context**, không lấy `tenant_id` trong request body làm bằng chứng. Nếu dữ liệu dùng chung nhiều tenant, cần quyết định theo quyền từng tenant và shared-resource policy.

### 4.3. Multi-subject records

Một ticket có thể chứa thông tin của khách, nhân viên, bên thứ ba. Xóa toàn ticket vì một chủ thể có thể làm mất chứng cứ hoặc dữ liệu của người khác. Cần xác định mức xóa: field/đoạn, attachment, derived summary hay toàn record, và ngoại lệ retention phù hợp.

### 4.4. Derived copies vẫn cần đánh giá

Hash, token, search document, embedding, BI aggregate hoặc dữ liệu đã mask có thể còn liên kết tới chủ thể. Không tự coi đã anonymous chỉ vì không có tên. Quyết định scope dựa trên linkability, purpose, lineage và chính sách.

## 5. Legal hold, retention và ngoại lệ

| Điều kiện | Hướng xử lý | Bảo đảm cần |
|---|---|---|
| Hết purpose và không còn căn cứ giữ | Hard delete đúng scope | Verify targets |
| Còn nghĩa vụ giữ một phần | Giữ tối thiểu đúng nghĩa vụ | Hạn quyền/purpose, review |
| Hold được phê duyệt | Ngăn xóa phần bị hold | Owner, scope, hiệu lực, release |
| Identity chưa xác minh | Dừng hoặc review | Không xóa nhầm |
| Record đang xử lý nghiệp vụ hợp lệ | Hoãn theo policy có review | Không giữ vô thời hạn |
| Staging thô hết tác dụng | Dọn sớm | Không archive cho tiện |
| Backup còn trong vòng DR | Retention backup + restore gate | Không báo đã xóa backup ngay |

### 5.1. Hold metadata minh họa

~~~yaml
hold:
  hold_ref: HOLD-TEST-004
  approving_authority: authorized-records-officer
  reason_category: active_case_investigation
  scope:
    asset_ref: commerce.orders
    record_refs: [opaque-order-42]
    evidence_part: approved_subset
  effective_at: 2026-11-30T00:00:00Z
  review_trigger: case_status_review
  release_condition: formal_authorized_release
  access_restriction: case_scoped
  status: active
~~~

Đây là ví dụ chính sách nội bộ, không tự xác định nghĩa vụ của quốc gia nào. Đến hạn review **không làm hold tự mất hiệu lực** nếu quy trình chưa xác nhận release. Khi release phải tính lại disposition, không mặc định xóa hoặc giữ mãi.

### 5.2. Không dùng hold để giữ cả dataset

Nếu chỉ một chứng từ cần bảo toàn, không nhất thiết giữ mọi địa chỉ, token, ảnh hay ghi chú của khách. Tách retention units và giảm field khi pháp lý/nghiệp vụ cho phép; lưu evidence gốc ở vùng hạn quyền, không chia sẻ bản gốc vào hệ thống chung.

## 6. State machine xóa dữ liệu theo từng target

~~~mermaid
flowchart TD
  A["Request / retention milestone"] --> B["Verify identity, scope and authority"]
  B --> C["Check current retention and hold"]
  C --> D{"Eligible?"}
  D -->|"No"| H["Retain/restrict affected scope<br/>with review"]
  D -->|"Yes"| E["Stop new processing and create case"]
  E --> F["Delete active source with guards"]
  F --> G["Propagate to indexes, blobs,<br/>caches, vendors, derived copies"]
  G --> I["Verify each target and reconcile"]
  I --> J{"All required targets verified?"}
  J -->|"No"| K["PARTIAL / PENDING / RETRY"]
  J -->|"Yes"| L["DISPOSITION_VERIFIED<br/>for declared scope"]
  K --> I
~~~

Trạng thái có thể gồm:

~~~text
REQUESTED
IDENTITY_VERIFIED
SCOPE_RESOLVED
RETENTION_HOLD_REVIEW
ELIGIBLE
RESTRICTED_PENDING_DELETE
ACTIVE_DELETED
DOWNSTREAM_PENDING
PARTIALLY_VERIFIED
RETRY_REQUIRED
HOLD_ACTIVE
RETAINED_WITH_REASON
DISPOSITION_VERIFIED
REJECTED_OUT_OF_SCOPE
~~~

`ACTIVE_DELETED` chỉ nói về source; `DISPOSITION_VERIFIED` chỉ áp dụng những đích trong scope đã đối soát. Nếu vendor chưa xác nhận xóa, giữ trạng thái `PENDING_VENDOR_CONFIRMATION`, không tự chuyển completed.

### 6.1. Recheck trước hành động không thể đảo ngược

Trạng thái hold, authorization, record version và deletion restrictions có thể thay đổi sau lần phê duyệt đầu. Nếu thay đổi, dừng/review để tránh xóa ngoài quyền. Không coi một review cách đây nhiều ngày luôn còn hiệu lực.

## 7. SQL hard delete có scope, guard và transaction

### 7.1. Sai lầm: tin ID client gửi

~~~sql
-- Ví dụ nguy hiểm nếu ID do client gửi mà chưa authorize
DELETE FROM customer_profiles
WHERE profile_id = :request_profile_id;
~~~

Một UUID khó đoán **không là quyền**. Phải xác minh actor–tenant–record relationship, purpose và retention.

### 7.2. PostgreSQL SQL minh họa an toàn hơn

~~~sql
BEGIN;

DELETE FROM customer_profiles AS p
WHERE p.tenant_id = :trusted_tenant_id
  AND p.profile_id = :approved_profile_id
  AND p.record_version = :expected_version
  AND EXISTS (
      SELECT 1
      FROM approved_deletion_targets AS t
      WHERE t.tenant_id = p.tenant_id
        AND t.profile_id = p.profile_id
        AND t.deletion_case_id = :authorized_case_id
        AND t.status = 'ELIGIBLE'
  )
RETURNING p.profile_id;

COMMIT;
~~~

`approved_deletion_targets` là bảng minh họa được tạo bởi quy trình đã xác minh quyền, scope, hold và retention. `RETURNING` chỉ nên trả opaque refs cần audit, tránh raw PII. Nếu `DELETE 0`, cần phân biệt idempotent already-deleted, stale version, wrong scope và hold; không tự báo thành công khi chưa đối soát.

### 7.3. Transaction boundary

DB transaction có thể atomic giữa những bảng cùng DB; nó **không tự rollback** việc xóa object ở storage, index hay vendor. Cần outbox và orchestrator phân tán. Hạn quyền service account để tránh bulk deletion nhầm toàn tenant.

### 7.4. API semantics

`DELETE /profiles/{id}` có thể trả `204` theo contract idempotent kể cả record đã xóa, nhưng backend vẫn phải có evidence đúng scope. Không để sự khác biệt lỗi/status vô tình làm lộ việc tồn tại của profile tenant khác nếu threat model yêu cầu.

## 8. Foreign keys, cascade và dependencies

Một sơ đồ:

~~~text
customers
  +-- addresses
  +-- sessions
  +-- notification_preferences
  +-- orders
       +-- order_items
       +-- invoices
  +-- support_tickets
       +-- messages / attachments
~~~

| Quan hệ | Tác dụng | Rủi ro |
|---|---|---|
| `ON DELETE CASCADE` | Xóa con theo cha | Có thể xóa evidence phải giữ |
| `ON DELETE RESTRICT/NO ACTION` | Chặn xóa khi còn tham chiếu | Cần plan xử lý |
| `ON DELETE SET NULL` | Cắt FK | Dòng con có thể vẫn chứa thông tin nhận diện |
| Xóa tường minh các bảng | Kiểm soát scope theo asset | Dễ bỏ sót schema mới |
| Tách evidence có retention | Giữ phần cần | Mapping và quyền phải bảo vệ |
| Pseudonymize relation | Giảm nhận diện ở phần giữ | Không tự là anonymization |

### 8.1. Xóa đúng dependency order

Không dùng `CASCADE` vô điều kiện lên hóa đơn/hồ sơ pháp lý khi chỉ xóa profile. Phải lập deletion plan per asset, phân biệt contact/session có thể xóa với accounting evidence được giữ hợp lệ. Database FK bảo vệ tính toàn vẹn quan hệ, nhưng **không tự hiểu purpose và retention**.

### 8.2. ORM và bulk delete

Trong Spring/JPA, một số bulk operations/native SQL có thể bỏ qua entity callbacks/cascades ở tầng ORM. Vì vậy không đặt toàn bộ cleanup object storage vào callback rồi giả định mọi đường xóa đều gọi nó. `@Transactional` bảo vệ một DB transaction, không đồng bộ tự động với cloud/object/queue. Kiểm thử repository với **schema và driver thực**.

## 9. PostgreSQL MVCC, VACUUM, WAL và giới hạn “physical wipe”

### 9.1. DELETE và MVCC

PostgreSQL dùng **Multi-Version Concurrency Control (MVCC)**. Sau khi transaction `DELETE` commit, row bị xóa không còn hiển thị với các transaction mới theo visibility rules, nhưng tuple cũ có thể vẫn nằm trên các page cho tới khi dọn và tái sử dụng; snapshot còn mở có thể ảnh hưởng việc thu hồi.

### 9.2. VACUUM không phải universal secure erasure

`VACUUM` làm sạch dead tuples/thu hồi dung lượng dùng lại trong DB. `VACUUM FULL` viết lại bảng với chi phí và lock; **không được coi là bằng chứng mọi bytes trong WAL, snapshot, backup, replica hay underlying storage đều bị ghi đè**. Không ép VACUUM bừa bãi làm ảnh hưởng availability chỉ để tuyên bố compliance.

### 9.3. WAL, replication và physical backups

Một row đã xóa có thể có dữ liệu lịch sử trong:

- WAL còn retention.
- Physical backups/base backups, database dumps.
- Replicas chưa bắt kịp hoặc snapshots cũ.
- Replication/CDC sinks đã nhận bản ghi.
- Block storage snapshots hoặc recovery images.
- Audit/logging downstream và analytical tables.

Phải mô tả riêng **logical deletion** và **backup/physical retention**, không đánh đồng chúng.

### 9.4. Partition deletion

`TRUNCATE` hoặc drop partition có thể hiệu quả nếu **toàn bộ dữ liệu của partition** đủ điều kiện và không có hold. Một partition trộn tenants hoặc records có deadline khác nhau sẽ không thể xóa nguyên partition chỉ vì một số record đến hạn. Cần đối soát grain, partition boundaries và retention policy.

### 9.5. Long transactions

Transaction lâu hoặc replica lag có thể ảnh hưởng visibility và cleanup. Theo dõi operational health và SLA, nhưng giữ kết luận về hard delete trong đúng phạm vi có thể kiểm chứng.

## 10. Object storage, attachments và versioned data

### 10.1. Object versions/delete markers

Trong bucket versioned, một lệnh delete object không chỉ định version có thể **chỉ thêm delete marker**; noncurrent versions vẫn tồn tại theo chính sách. Phải biết semantics của storage provider và đối soát từng version hợp lệ.

~~~text
resolve approved object references
  -> evaluate hold/retention per object version
  -> list current + noncurrent versions when supported
  -> delete eligible versions
  -> verify version status and replicas
  -> record result with evidence
~~~

Nếu object lock/WORM còn nghĩa vụ, không được phá lock trái policy; trạng thái phải là `RETAINED_WITH_REASON` hoặc `PENDING_HOLD_RELEASE`.

### 10.2. Object key và metadata

Tên file, object key, tags, URL và properties có thể chứa email/định danh. Xóa payload nhưng giữ metadata trên inventory/search không đồng nghĩa không còn dữ liệu cá nhân. Nên dùng opaque keys, thực hiện metadata cleanup khi có căn cứ và không ghi raw object path nhạy cảm vào audit.

### 10.3. CDN, links, downloaded files

Thu hồi presigned URL hoặc xóa current object không chứng minh file đã biến mất khỏi CDN/browser/device/vendor copies. Có thể cần cache invalidation và recipient reconciliation; bản đã tải xuống ngoài phạm vi quản lý có giới hạn xác minh.

### 10.4. Phân quyền xóa

Tách quyền `list scoped versions`, `delete eligible objects`, `read sensitive contents` và `modify retention lock`. Một worker xóa theo policy không nhất thiết cần đọc tất cả payload, còn admin storage không tự có quyền bỏ legal hold.

## 11. Cache, search index và materialized read models

| Đích | Có thể còn | Biện pháp |
|---|---|---|
| Redis/application cache | JSON profile/session | Targeted invalidation và TTL |
| CDN/browser | File/API response đã tải | Cache policy và link access |
| Search engine | Document fields, snippet, highlights | Delete/update doc theo scope, kiểm tra index |
| Materialized view | Records hoặc aggregate | Refresh/incremental cleanup |
| BI/warehouse | Raw hoặc pseudonymous tables | Delete/limit theo lineage/purpose |
| RAG document store | Extracted text, OCR, chunks | Xóa document/chunks, attachment và cache |
| Vector store | Embedding và metadata liên kết | Xóa vectors/refs theo subject/document scope |
| Export registry | CSV/PDF/XLSX đã phát hành | Retention và recipient reconciliation |

Một index có thể đánh dấu document deleted rồi thực hiện segment merge sau; không tự hứa mọi index bytes bị wipe tức thì. **Không thấy trong search** là một lớp verification, cần kiểm tra cả snapshot/backup của search.

### 11.1. Cache key đúng tenant

Một key `profile:{id}` không đủ nếu cùng ID có thể tồn tại giữa tenants hoặc còn nhiều versions. Invalidation cần scope phù hợp để không bỏ sót hoặc xóa nhầm; key không nên chứa email/phone khi không cần.

### 11.2. Derived aggregates

Một tổng theo tháng có thể không liên kết cá nhân; một nhóm quá nhỏ có thể nhận diện người qua thông tin phụ. Không mặc định mọi aggregate đều có thể giữ mãi hay mọi aggregate đều phải xóa. Đánh giá linkability, purpose và dữ liệu nguồn.

## 12. CDC, message queues, DLQ và dữ liệu sự kiện

Một row bị xóa khỏi DB vẫn có thể tồn tại trong **CDC streams, message brokers, outbox, dead-letter queues, replay logs** hoặc read models của consumer. Một số bản tin chỉ chứa ID, nhưng nhiều hệ thống truyền cả email, phone, JSON payload hoặc attachment metadata.

| Đích | Nơi dữ liệu cũ có thể còn | Kiểm soát |
|---|---|---|
| Outbox table | Event create/update chứa full payload | Giảm payload, TTL và event cleanup |
| CDC snapshot | Snapshot trước khi subject bị xóa | Retention, delete event và consumer gate |
| Kafka/event log | Segments và compacted log | Topic retention, tombstone semantics, backup |
| DLQ | Message lỗi chứa profile raw | Quarantine, hạn quyền, retention |
| ETL staging | File temporary trên object storage | Cleanup và copy inventory |
| Consumer read model | DB riêng của service khác | Propagate deletion và verify |
| Event archive | Lịch sử event dài hạn | Purpose/hold/label và deletion policy riêng |

### 12.1. Deletion event không cần raw entity

~~~json
{
  "eventType": "customer_data.deletion_requested",
  "deletionCaseRef": "DEL-OPAQUE-0042",
  "tenantRef": "TENANT-TEST-A",
  "subjectRef": "OPAQUE-SUBJECT-0042",
  "policyVersion": "2026-11-30-v1",
  "effectiveScope": ["customer_profile", "search_index"],
  "eventVersion": 1
}
~~~

Đây là event minh họa. Opaque refs vẫn có thể liên kết cá nhân và cần retention. Không gửi lại full customer profile chỉ để consumer biết xóa cái gì.

### 12.2. Tombstones không tự xóa mọi lịch sử

Trong stream có log compaction, tombstone có thể báo consumer xóa record theo key. Nhưng compaction diễn ra theo thời gian và không có nghĩa các segments, backups, snapshots hoặc raw event đã biến mất ngay. Cần biết retention của từng topic và consumer có đủ khả năng xử lý deletion events.

### 12.3. Ngăn sự kiện cũ tái tạo dữ liệu

Một DLQ có thể replay event `CustomerCreated` sau khi profile đã được xóa. Consumer phải kiểm tra **deletion barrier và thứ tự/phiên bản đáng tin** trước upsert:

~~~text
onCreateOrUpdate(event):
    if deletionBarrierBlocks(event.subjectRef, event.version):
        ignoreAndAuditMinimalMetadata()
    else:
        applyAuthorizedUpdate(event)
~~~

Không dùng timestamp do client tự khai làm thứ tự duy nhất. Deletion ledger/tombstone cần tồn tại đủ lâu để bảo vệ qua các cửa sổ replay/restore đã đánh giá, nhưng cũng phải có retention/owner để không giữ ID liên kết vô hạn.

## 13. Backups và restore: active hard delete không xóa snapshot quá khứ

Backups có thể lưu snapshot cả DB hoặc object storage; xóa từng row từ bản snapshot có thể không được provider hỗ trợ hoặc gây hỏng mục đích phục hồi. Phải phân biệt **active deletion**, **backup expiration** và **restore-time exclusion**.

### 13.1. Những câu hỏi cần có

1. Backup phục vụ DR nào, RPO/RTO và retention bao lâu?
2. Snapshot nào có thể chứa record đã xóa?
3. Có delete chọn lọc hay chỉ backup expiry/crypto-erasure phù hợp?
4. Snapshot có immutable/hold đúng thẩm quyền không?
5. Ai có quyền restore, vào môi trường nào?
6. Có deletion/restriction ledger còn sẵn khi restore không?
7. Làm thế nào không tái phục vụ record cũ khi cutover?
8. Vendor backups/replicas có phạm vi trách nhiệm nào?

### 13.2. Restore gate

~~~mermaid
flowchart TD
  A["Restore backup snapshot"] --> B["Isolated recovery zone<br/>no public serving"]
  B --> C["Load current deletion ledger<br/>and restrictions"]
  C --> D["Reapply eligible deletes,<br/>ACLs, labels and masks"]
  D --> E["Verify indexes, caches, records<br/>and data integrity"]
  E --> F{"Authorized cutover?"}
  F -->|"No"| G["Quarantine and review"]
  F -->|"Yes"| H["Controlled serving"]
~~~

Không phục hồi snapshot cũ vào production rồi mở API trước khi reapply deletion/restriction mới hơn snapshot.

### 13.3. Báo cáo kết quả đúng sự thật

Có thể ghi: “Đã xóa active rows và các downstream targets được liệt kê; backups đang theo lịch DR được duyệt và có restore gate ngăn dữ liệu bị xóa tái phục vụ; việc hết hạn snapshot được đối soát theo kế hoạch.” Nhưng câu này **chỉ hợp lệ khi kiến trúc và evidence đúng như mô tả**; không thay thế đánh giá nghĩa vụ thực tế.

### 13.4. DR tests phải có deletion fixtures

Một restore drill nên kiểm tra hồ sơ giả đã bị xóa sau snapshot không xuất hiện trở lại ở DB, search, API, cache hoặc export. Không đưa raw production backup sang QA không quản trị để làm thử nghiệm.

## 14. Crypto-erasure và các giới hạn

**Crypto-erasure** nhằm khiến ciphertext không thể giải mã bằng cách destroy/invalidate khóa cần thiết theo kiến trúc mã hóa được xác định. Nó có thể phù hợp với một số dữ liệu khó xóa chọn lọc, nhưng **không phải thao tác wipe mọi copy**.

| Kiểm tra | Vì sao quan trọng |
|---|---|
| Payload đã mã hóa trước mọi bước lưu/nhân bản? | Plaintext bên ngoài không chịu ảnh hưởng bởi key deletion |
| Key granularity là per-object hay shared? | Destroy shared key có thể làm mất data khác |
| DEK/KEK hierarchy rõ? | Phải destroy đúng khả năng giải mã |
| Key backups, caches, escrow tồn tại? | Các bản khóa khác có thể tiếp tục giải mã |
| Có bản export đã được giải mã? | Ciphertext không đại diện toàn bộ copies |
| Metadata/index có được mã hóa? | Có thể còn dữ liệu nhận diện |
| Data nằm trong retention hold? | Không được phá chứng cứ phải giữ |
| Có evidence key lifecycle? | Gọi API 2xx chưa chứng minh mọi key copy đã mất |

Không dùng crypto-erasure một tenant key chỉ để xóa một customer nếu key còn dùng cho invoices phải giữ. Cần thiết kế encryption domains phù hợp deletion granularity từ đầu và đánh giá khả năng khôi phục/key escrow.

Một báo cáo đúng nên nói rõ **đã crypto-erasure trong domain X với các giả định đã được kiểm tra**, không nói “đã hard delete mọi bytes” nếu ciphertext, metadata hoặc plaintext copies khác vẫn còn.

## 15. Xóa phân tán: outbox, saga và reconciliation

Một deletion case có thể cần xử lý:

~~~text
case DEL-42
  -> profile DB
  -> sessions DB/cache
  -> search index
  -> object attachments and versions
  -> warehouse/analytics
  -> exports and staging
  -> provider/vendor
  -> backup restore gate
~~~

Mỗi target có action, scope, owner, eligibility, attempt, outcome, retry và verification. Không có transaction atomic xuyên toàn bộ hệ thống.

### 15.1. Transactional outbox

~~~text
DB transaction:
  authorize deletion target
  hard-delete eligible source rows
  write minimal outbox event
COMMIT

outbox relay:
  publish event (may be delivered more than once)

target workers:
  idempotently delete scoped data
  verify target-specific outcome
  write status and evidence reference
  retry/reconcile failures
~~~

Không giả định event delivery “exactly once”. Worker phải xử lý duplicates, lost acknowledgments và out-of-order events. Tránh gọi vendor delete ngay trong DB transaction rồi nghĩ rollback có thể hoàn tác cloud object deletion.

### 15.2. Chuẩn bị target references trước khi mất mapping

Nếu xóa source rows trước khi tìm object refs, file IDs và recipient copies, có thể mất thông tin cần cleanup. Nên xác định **opaque target manifest** tối thiểu trước, nhưng không sao chép full raw entity vào case/audit để tiện debug.

### 15.3. Trạng thái partial failure

| Sự cố | Status | Hướng xử lý |
|---|---|---|
| DB commit, search timeout | `SEARCH_PENDING` | Retry/invalidate search serving |
| Object delete có kết quả không rõ | `OBJECT_UNKNOWN` | Inspect đúng version, reconcile |
| Vendor chưa phản hồi | `VENDOR_PENDING` | Follow-up theo contract |
| Hold mới được ghi nhận | `HOLD_REVIEW_REQUIRED` | Không xóa phần đang hold |
| Replica chậm | `PROPAGATION_PENDING` | Chờ apply/check với SLA |
| Backup còn giữ | `BACKUP_CONTROLLED_RETENTION` | Restore gate và expiration |
| Thấy một copy chưa đăng ký | `INVENTORY_GAP` | Mở lineage review, không đóng completed |

### 15.4. Saga không đồng nghĩa luôn có compensation

Hard delete có thể không thể đảo ngược. Không triển khai mặc định “nếu downstream fail thì restore lại deleted profile”; điều này có thể vi phạm quyết định xóa. Ưu tiên preflight, idempotency, hạn phục vụ, retry và review partial outcomes.

## 16. Idempotency, concurrency và hiệu năng

### 16.1. Operation key

~~~text
delete_operation_key = (
    authorized_case_ref,
    target_system_ref,
    target_entity_ref,
    policy_version
)
~~~

Retry dùng lại cùng operation key cho cùng target; không tạo ID mới mỗi retry và không tái dùng một ID cho scope mới.

### 16.2. Already absent không tự bằng success

Nếu delete trả 0 affected rows, target có thể đã được xóa, ID sai tenant, record version thay đổi hoặc sai scope. Cần phân biệt từ case authorization và target evidence; không nhận arbitrary ID rồi báo completed chỉ vì không tìm thấy.

### 16.3. Version guard

Một record đổi owner/retention/hold trong khi worker chạy phải được re-evaluate. Dùng expected version hoặc khóa phù hợp để chống TOCTOU; nếu mismatch thì review thay vì cố xóa.

### 16.4. Batch deletion

Xóa nhiều triệu rows có thể gây long locks, WAL growth, replica lag và index bloat. Dùng batch size, checkpoint, idempotency, pacing và monitoring. Không dùng `TRUNCATE`/drop partition khi trong vùng đó có records không eligible hoặc thuộc legal hold.

### 16.5. Dry run

Có thể lập target count/opaque manifest và so với ngưỡng approval trước khi xóa. Nhưng count khớp **không chứng minh đúng subject**; vẫn cần tenant/relationship authorization. Không đưa full PII vào dry-run CSV hoặc logs.

## 17. Deletion ledger và tombstone: ngăn hồi sinh nhưng tránh giữ PII mới

Một deletion ledger nên lưu **đủ thông tin để chống replay/restore và đối soát**, không phải archive raw record đã xóa.

~~~yaml
deletion_barrier:
  case_ref: DEL-OPAQUE-0042
  tenant_ref: TENANT-TEST-A
  resource_ref: OPAQUE-SUBJECT-0042
  resource_type: customer_profile
  policy_version: 2026-11-30-v1
  effective_record_version: 21
  decision_ref: AUTHORIZED-DELETE-42
  status: active_deletion_barrier
  processed_at: 2026-11-30T08:15:00Z
  retention_ref: policies/deletion-barrier
  includes_raw_personal_data: false
~~~

Opaque IDs vẫn có thể liên kết đến người; ledger cần quyền truy cập, retention và owner riêng. Thời hạn tombstone phải xét **max replay/backup restore window**, nhưng không mặc định vĩnh viễn. Khi các nguồn có thể tái nhập đã hết hiệu lực hoặc có cơ chế mới tương đương, có thể review giảm/xóa ledger.

### 17.1. Record absence khác deletion decision

Không thấy row không chứng minh record đã từng tồn tại hoặc đã được phép xóa. Consumer không được dùng absence làm lý do tự re-create từ snapshot cũ. Deletion barrier gắn với phiên bản/thứ tự sự kiện đáng tin.

## 18. Phân quyền hard delete và separation of duties

| Vai trò | Nhiệm vụ | Không mặc định được |
|---|---|---|
| Requestor | Tạo request thuộc scope | Xóa mọi hồ sơ |
| Identity reviewer | Xác minh chủ thể và aliases | Đọc dữ liệu ngoài case |
| Data owner | Review purpose/retention | Bypass hold |
| Records/legal | Review hold và ngoại lệ | Dùng payload ngoài mục đích |
| Orchestrator | Điều phối case được duyệt | Mở rộng danh sách target |
| DB worker | Xóa scoped rows | Unrestricted `TRUNCATE` |
| Blob worker | Xóa eligible object versions | Bỏ storage retention lock |
| Search/BI worker | Invalidate đúng refs | Export toàn raw dataset |
| Auditor | Xem evidence metadata | Xem raw deleted record mặc định |
| Incident responder | Xử lý khẩn cấp theo thẩm quyền | Break-glass vĩnh viễn |

Kiểm tra quyền ở request, execution, retry, scheduler và admin tool. Biết `deletion_case_id` không tự cấp quyền xem/xóa. Break-glass cần lý do, case, scope, expiry, audit và hậu kiểm.

## 19. Audit và evidence: chứng minh đúng phạm vi

~~~yaml
deletion_event:
  event_ref: EVT-DEL-0042
  case_ref: DEL-OPAQUE-0042
  occurred_at: 2026-11-30T08:15:00Z
  actor_ref: authorized-db-deletion-worker
  tenant_ref: TENANT-TEST-A
  target:
    asset_ref: commerce.customer_profiles
    entity_ref: OPAQUE-SUBJECT-0042
    action: hard_delete_row
  policy:
    id: customer-profile-deletion
    version: 2026-11-30-v1
    approval_ref: APPROVED-DELETE-42
    hold_check_ref: HOLD-REVIEW-42
  execution:
    committed: true
    affected_rows: 1
    verification: absent_from_active_source
  downstream:
    search: pending
    blob_versions: pending
    vendor: review_required
    backup: controlled_retention_restore_gate
  evidence:
    raw_deleted_record_logged: false
    protected_manifest_ref: evidence/DEL-0042
  case_status: partially_verified
~~~

### 19.1. Một bằng chứng không chứng minh mọi nơi

| Evidence | Hỗ trợ kết luận | Không chứng minh |
|---|---|---|
| DB transaction commit + row absence | Active DB đã xử lý | Backup/WAL đã mất |
| Object delete/version listing | Những object versions đã xử lý | CDN/vendor copies đã mất |
| Search query/ID check | Index không phục vụ document đó | Search snapshots đã xóa |
| Backup expiry/restore test | DR control hoạt động theo scope | Immediate erasure |
| Vendor confirmation | Vendor xác nhận phạm vi cụ thể | Mọi copy của subprocessor |
| Key destruction evidence | Crypto-erasure theo domain | Plaintext/log ngoài domain đã xóa |

### 19.2. Không audit bằng cách copy full row

Full request/response logs, SQL bind values, `RETURNING *` hoặc exception dumps có thể chép lại dữ liệu phải xóa vào SIEM. Ưu tiên opaque references, counts, outcome và evidence pointers. Nếu cần original evidence có căn cứ, dùng store riêng hạn quyền/retention, không để trong log mặc định.

### 19.3. Status trung thực

Tách `ATTEMPTED`, `ACTIVE_DELETED`, `TARGET_VERIFIED`, `BACKUP_RETENTION_PENDING`, `VENDOR_PENDING`, `RETAINED_WITH_REASON`, `NOT_VERIFIABLE`. Không gom tất cả thành `COMPLETED` chỉ vì HTTP 2xx.

## 20. Export files, QA, logs và AI/RAG

### 20.1. Các bản sao thường bị bỏ quên

- CSV/XLSX/PDF exports đã tạo và gửi cho bên nhận.
- Data mart/raw warehouse tables.
- QA/test snapshots từ production.
- Search snippets, OCR/text extraction, RAG chunks, embeddings, vector metadata.
- Prompt/response logs và evaluation datasets của AI tools.
- APM traces, SIEM, debug logs, email/chat attachments.
- Temporary files, orphan staging, local downloads và vendor backups.

### 20.2. AI “quên dữ liệu” không thể suy từ việc xóa một vector

Xóa document/chunks/embeddings từ retrieval store có thể loại dữ liệu khỏi nguồn RAG đó. Nhưng nếu thông tin đã nằm trong training/fine-tuning/model provider hoặc logs, cần quy trình riêng và xác minh giới hạn thật. Không khẳng định model nền đã “unlearn” dữ liệu chỉ vì vector record bị xóa.

### 20.3. QA/test dùng dữ liệu tổng hợp

Một dump production đã đưa sang QA có thể giữ dữ liệu đã xóa ở production. Nên dùng synthetic fixtures; ngoại lệ dùng dữ liệu thật cần inventory/retention/access và cơ chế đồng bộ deletion decisions. Không đưa production backup vào QA không quản trị để test xóa.

### 20.4. Đối tác và bản sao nhận được

Bên nhận hợp lệ có thể có retention khác. Khi yêu cầu xóa, cần recipient register, contract, confirmation và onward transfer review. Đừng báo đã xóa mọi nơi khi vendor đang pending hoặc có copies ngoài phạm vi có thể xác minh.

### 20.5. Log có thể có nghĩa vụ riêng

Một số audit/security records cần được giữ theo căn cứ, nhưng không vì thế được giữ mọi raw request body/PII vô hạn. Xác định mục đích, retention, redaction/field minimization và dữ liệu liên kết thực tế cho từng loại log.

## 21. Policy as code: khai báo hard deletion theo asset và retention

Một deletion engine cần có policy giải thích **dữ liệu nào xóa, khi nào, loại trừ điều gì, ai phê duyệt, phải xác minh ở đâu**. YAML dưới đây chỉ là **DSL minh họa**, chưa phải cấu hình chạy trực tiếp cho một sản phẩm.

~~~yaml
data_deletion_policy:
  id: customer-profile-hard-delete
  version: 2026-11-30-v1
  owner: privacy-data-governance
  asset_ref: commerce.customer_profiles

  purposes:
    - account_service
    - approved_customer_support

  triggers:
    - verified_data_subject_request
    - approved_retention_milestone
    - authorized_duplicate_cleanup

  authorization:
    require_verified_subject_scope: true
    tenant_isolation: required
    deletion_action: customer_profile.delete_scoped
    required_case_ref: true
    unverified_alias_behavior: withhold_for_review

  eligibility:
    purpose_review: required
    current_retention_check: required
    active_hold_check: required
    unresolved_ownership: review
    hold_effect: retain_affected_scope_only
    recheck_before_irreversible_action: true

  source_action:
    mode: hard_delete
    scoped_where_fields:
      - tenant_id
      - profile_id
    optimistic_version_check: required
    transaction_outbox: required
    raw_row_logging: prohibited

  related_data:
    delete_when_eligible:
      - customer_addresses
      - sessions
      - notification_preferences
    review_separately:
      - orders
      - invoices
      - support_tickets
      - payments

  downstream_targets:
    - target_ref: customer-search-index
      action: delete_scoped_document
      verify: authorized_query_absence
    - target_ref: customer-object-attachments
      action: delete_eligible_versions
      verify: version_inventory
    - target_ref: customer-warehouse-copies
      action: delete_or_restrict_as_applicable
      verify: scoped_row_and_copy_checks
    - target_ref: approved-recipients
      action: request_delete_or_restriction
      verify: recipient_confirmation_if_available

  backup:
    policy_ref: policies/production-dr-retention
    restore_gate: reapply_current_deletion_barrier
    instant_selective_backup_delete_claim: prohibited

  execution:
    idempotency_key_fields:
      - deletion_case_ref
      - target_ref
      - entity_ref
      - policy_version
    retries: controlled
    unknown_result: review_or_reconcile
    partial_failure_status: partially_verified
    batch_limit_ref: policies/scoped-deletion-batch

  audit:
    record_policy_version: true
    record_actor_and_approval_refs: true
    record_per_target_outcomes: true
    record_raw_deleted_payload: false
    ledger_retention_ref: policies/deletion-evidence

  completion:
    definition: all_required_targets_verified_or_explicitly_excepted
    unresolved_target_must_be_reported: true
    reviewer: authorized-data-protection-owner

  review_on:
    - source_schema_changed
    - new_derived_copy
    - new_recipient_or_processor
    - changed_retention_or_hold_policy
    - backup_or_storage_versioning_changed
    - new_search_or_ai_index
~~~

### 21.1. Không biến policy thành “xóa mọi thứ có cùng customer ID”

Tài sản `orders` và `invoices` có thể có retention khác profile. Rule liên quan phải được đánh giá riêng; dùng `review_separately` không phải trì hoãn vô thời hạn mà phải dẫn tới một quyết định có owner và deadline.

### 21.2. Không có một thời hạn xóa chung cho mọi quốc gia/ngành

Các chính sách retention, DSAR/subject-rights và nghĩa vụ chứng cứ phụ thuộc hệ thống/pháp lý áp dụng. Không bịa con số “mọi khách phải hard delete trong X ngày” nếu chưa có nguồn chính sách chính thức; YAML nên tham chiếu tới registry policy đã được phê duyệt.

### 21.3. Unknown/error không đồng nghĩa đủ điều kiện

Nếu hold registry offline, identity mapping không rõ hoặc một target không thể xác minh, engine không nên fallback “delete all” hoặc báo full success. Có thể hạn phục vụ dữ liệu và review, tùy nghĩa vụ/cấp độ rủi ro.

## 22. Giả mã hard-delete orchestrator

### 22.1. Bước request và xác minh

~~~text
function requestDeletion(request, authenticatedActor):
    assertAuthenticated(authenticatedActor)

    authority = authorizeDeletionRequest(
        actor=authenticatedActor,
        subjectOrAsset=request.targetRef,
        requestedAction=request.action,
        purpose=request.purpose
    )
    if authority.denied:
        return safeDeniedReceipt()

    subject = resolveVerifiedSubjectAndAliases(
        request.targetRef,
        trustedScope=authority.scope
    )
    if subject.hasUnverifiedCriticalMatches:
        return reviewRequiredReceipt()

    policy = loadEffectiveDeletionPolicy(subject.assetTypes)
    retention = evaluateCurrentRetention(subject, policy)
    holds = evaluateCurrentLegalHolds(subject, policy)

    case = createDeletionCase(
        actorRef=authenticatedActor.opaqueRef,
        subjectRef=subject.opaqueRef,
        approvedScope=authority.scope,
        policyVersion=policy.version,
        retentionDecision=retention,
        holdDecision=holds
    )

    if not eligibleForDeletion(case):
        markRetainedOrRestrictedWithReason(case)
        return minimalCaseStatus(case.id)

    manifest = enumerateKnownTargetsAndOwners(
        subject,
        approvedScope=case.scope,
        withoutCopyingFullSensitivePayload=true
    )

    attachProtectedTargetManifest(case, manifest)
    restrictNewProcessingAsApproved(case)
    enqueueDeletionOrchestration(case.id)
    return minimalCaseStatus(case.id)
~~~

Trên đây là **giả mã kiến trúc**, không phải hàm của Spring Boot/JPA. `resolveVerifiedSubjectAndAliases` phải dựa trên identity evidence phù hợp, không gộp candidate tùy tiện. `enumerateKnownTargetsAndOwners` cần data map/copy register được duy trì.

### 22.2. Xóa source có revalidation và outbox

~~~text
function deleteActiveSource(caseId):
    case = loadAuthorizedCase(caseId)

    revalidateCaseAuthorityAndScope(case)
    revalidateRetentionAndHold(case)

    with databaseTransaction():
        targets = lockApprovedEligibleTargets(case)
        assertRecordVersionsUnchanged(targets)

        result = deleteOnlyScopedRows(targets)

        writeMinimalOutboxEvent(
            caseRef=case.id,
            policyVersion=case.policyVersion,
            affectedResourceRefs=result.opaqueRefs
        )

        recordSourceOutcomeWithinTransaction(
            caseId,
            affectedCount=result.count,
            status="ACTIVE_DELETION_COMMITTED"
        )

    return sourceOutcomeReceipt(caseId)
~~~

Không gửi full deleted entities vào outbox/log. Worker hoặc relay xử lý downstream sau transaction, với semantics và idempotency rõ.

### 22.3. Xóa downstream theo target

~~~text
function runTargetDeletion(caseId, targetRef):
    case = loadDeletionCase(caseId)
    target = loadTargetManifestEntry(case, targetRef)

    assertTargetStillWithinApprovedCaseScope(case, target)
    revalidateHoldBeforeIrreversibleAction(case, target)

    operationKey = stableIdempotencyKey(
        case.id, target.ref, target.entityRef, case.policyVersion
    )

    outcome = targetAdapter.deleteEligibleData(
        targetRef=target.ref,
        resourceRef=target.entityRef,
        operationKey=operationKey,
        expectedVersion=target.expectedVersion
    )

    if outcome.unknownOrRetryable:
        markPendingAndScheduleReconciliation(case, target)
        return

    verified = targetAdapter.verifyDeletion(
        targetRef=target.ref,
        scope=target.authorizedScope
    )

    recordTargetOutcome(
        caseRef=case.id,
        targetRef=target.ref,
        outcome=outcome,
        verification=verified,
        rawPayloadExcluded=true
    )

    if verified:
        maybeAdvanceCaseStatus(case.id)
    else:
        markTargetPending(case.id, target.ref)
~~~

### 22.4. Kết thúc case đúng điều kiện

~~~text
function finalizeDeletionCase(caseId):
    case = loadDeletionCase(caseId)
    all = fetchTargetOutcomes(case.id)

    if all.requiredTargetsVerified
       and all.retentionExceptionsExplicitlyRecorded
       and all.restoreGuardsActive
       and all.unknownTargetInvestigationsClosed:
        markVerifiedForDeclaredScope(case.id)
    else:
        keepPartialOrPendingState(case.id)

    return minimalScopedStatusReceipt(case.id)
~~~

Lưu ý: backup retention exception, vendor pending và unknown copies có thể khiến case chưa thể xác nhận **xóa toàn bộ**. Nếu nghiệp vụ cho phép đóng phần active với các exceptions được mô tả, tên trạng thái phải phản ánh rõ sự khác biệt này, tránh dùng một status chung gây hiểu lầm.

## 23. Kiểm thử hard delete từ source đến bản sao

### 23.1. Ma trận kiểm thử

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Đúng quyền | Subject verified, profile đủ điều kiện | Xóa đúng active row |
| Không có quyền | Actor xin xóa hồ sơ khác | Deny, không lộ metadata |
| Cross-tenant | User tenant A gửi ID tenant B | Không xóa tenant B |
| Shared contact | Hai người dùng cùng số điện thoại | Không xóa nhầm |
| Candidate alias | Match tên/email chưa chắc chắn | Review, không tự merge |
| Record nhiều chủ thể | Ticket liên quan nhiều người | Quyết định theo scope và retention |
| Active hold | Một invoice bị hold | Không xóa phần hold |
| Hold vừa thay đổi | Worker chạy sau review cũ | Revalidate, dừng nếu cần |
| Hold release | Hold được giải tỏa | Tính lại disposition theo policy |
| Retention chưa đến hạn | Record còn nghĩa vụ giữ | Restrict/retain, không hard delete |
| Không còn mục đích | Staging data hết TTL | Cleanup và verify |
| Soft vs hard | Đã set `deleted_at` nhưng row vẫn còn | Không báo hard delete verified |
| WHERE thiếu tenant | Test SQL scope | Test phải chặn/sửa |
| Optimistic version mismatch | Record đổi giữa request và delete | Không xóa record phiên bản khác |
| FK cascade | Invoice child có retention | Không bị xóa ngoài quyền |
| FK restrict | Xóa cha bị FK chặn | Case pending/review, không falsify success |
| SQL transaction rollback | Lỗi giữa giao dịch | Không mark source committed |
| ORM bulk operation | Native/bulk delete bypass callback | Downstream cleanup vẫn nhận event/outbox |
| DB row absence | Xóa thành công | Row không phục vụ ở active source |
| PostgreSQL WAL | DELETE commit | Không tuyên bố WAL bytes đã wipe |
| Replica lag | Replica chưa áp event | Trạng thái propagation pending |
| Partition mixed scopes | Partition có record hold | Không drop cả partition |
| Object current version | Storage versioning on | Noncurrent versions được review |
| Object lock | File trong retention lock | Không bypass hold |
| Object deletion timeout | Không rõ kết quả | Reconcile đúng object/version |
| Cache key | Nhiều tenants/versions | Invalidation đúng scope |
| Search index | Document đã xóa ở DB | Không còn hiện trong authorized search |
| Search snapshot | Index backup còn chứa bản cũ | Restore gate/retention riêng |
| CDC replay | Event cũ đến sau xóa | Deletion barrier ngăn recreate |
| DLQ | Message raw có thể replay | Cleanup và replay authorization |
| Warehouse | Raw tables còn subject | Delete/restrict theo lineage |
| Analytics aggregate | Nhóm nhỏ suy luận được | Review output linkability |
| Vector store | Document chunks + embeddings | Xóa các thành phần thuộc scope |
| AI model training | Dữ liệu từng đi provider | Không khẳng định unlearning chỉ từ xóa vector |
| Production copy ở QA | Test snapshot cũ | QA có deletion/lifecycle controls |
| Backup restore | Snapshot trước deletion | Reapply barrier trước production serving |
| Backup expiry | Snapshot còn hạn DR | Báo chính xác trạng thái |
| Crypto-erasure shared key | Khóa dùng cho nhiều records | Không phá dữ liệu ngoài case |
| Crypto-erasure key copies | Key backup còn | Không báo irrevocably erased |
| Vendor pending | Chưa xác nhận bên nhận | Không báo disposed everywhere |
| Concurrent deletion | Hai workers cùng target | Idempotent, không sai scope |
| Failed outbox publish | DB commit, event chưa phát | Relay/reconciliation hoàn tất |
| Audit raw content | Lỗi khi xóa PII giả | Log không chứa synthetic secret |
| Deletion after restore | Old snapshot tái nhập record | Gate chặn trước serving |
| Tombstone expiry | Event retention đã được xét | Không xóa barrier quá sớm |
| Performance | Xóa batch lớn | Không khóa hệ thống ngoài ngưỡng |
| Case closure | Có target unknown | Không xác nhận full verified |

### 23.2. Test bất biến (invariants)

~~~text
for each deletion_case:
    assert requester_and_scope_were_verified()
    assert current_retention_and_holds_checked()
    assert target_manifest_is_scoped_and_versioned()

for each deleted_source_row:
    assert tenant_and_record_guard_were_enforced()
    assert transaction_outcome_is_recorded()
    assert no_full_deleted_payload_in_audit()

for each downstream_target:
    assert target_has_explicit_state()
    assert absence_is_verified_for_claimed_scope()
    assert unknown_or_pending_is_not_marked_verified()

for each backup_restore:
    assert current_deletion_barriers_applied_before_serving()
    assert current_acl_classification_restored()

for each deletion_response:
    assert claimed_completion_matches_evidence()
~~~

Đây là bất biến mong muốn, **không phải code chạy trực tiếp**. Không thể chứng minh mọi bản sao trên internet bằng một integration test; phạm vi xác minh và giới hạn phải được ghi rõ.

### 23.3. Test synthetic fixtures, không dùng production PII

~~~yaml
fixture:
  tenant_a:
    subject_ref: SYNTHETIC-SUBJECT-A
    profile_ref: PROFILE-A-001
    orders:
      - ORDER-A-001
    attachment_ref: synthetic-attachment-a
  tenant_b:
    subject_ref: SYNTHETIC-SUBJECT-B
    profile_ref: PROFILE-B-001
  test_conditions:
    - active_hold_on_order_a
    - old_backup_contains_profile_a
    - dlq_contains_old_create_event_a
    - search_document_for_profile_a_exists
    - vendor_response_pending
  expected:
    - tenant_b_untouched
    - profile_a_deleted_when_eligible
    - held_order_a_preserved_restricted
    - delete_barrier_blocks_old_event
    - backup_restore_gate_excludes_profile_a
    - vendor_pending_reported_truthfully
~~~

Fixtures chỉ là dữ liệu giả. Nếu một test cần thông tin thực theo nghiệp vụ, phải có phê duyệt và bảo vệ riêng; không đưa production dump thô vào repository/CI.

### 23.4. Test concurrency và idempotency

Chạy hai deletion workers trên cùng case; chỉ một kết quả logic có hiệu lực, không phát sinh xóa ngoài scope, outbox/retries không tạo target khác. Kiểm tra transaction isolation, expected version và idempotency store thực, không chỉ mock một process.

### 23.5. Test mốc thời gian

Đánh giá timezone/UTC, hạn retention, legal hold review, late-arriving events, backup windows, periodic cleanup và duplicate requests. Không để các worker tính “hết hạn” theo local clock khác nhau rồi xóa record sớm.

## 24. Case study: xóa tài khoản trong nền tảng thương mại nhiều tenant

Một nền tảng thương mại có:

~~~text
customers(
  customer_id, tenant_id, full_name, email,
  phone, address, profile_status
)

orders(
  order_id, tenant_id, customer_id,
  status, completed_at, order_total,
  payment_reference
)

invoices(
  invoice_id, tenant_id, order_id, issued_at,
  invoice_payload_ref
)

support_tickets(
  ticket_id, tenant_id, customer_id,
  description, attachment_ref, assigned_agent_id
)

search_documents(
  document_ref, tenant_id, customer_ref,
  extracted_text, vector_ref
)

export_registry(
  export_ref, tenant_id, purpose_ref,
  recipient_ref, file_object_ref
)
~~~

Nền tảng còn có Redis cache, Kafka/DLQ, object storage có versioning, warehouse, backups DR và đối tác vận chuyển. Một khách có hai verified aliases trong tenant A và một candidate cùng email ở tenant B chưa xác minh.

### 24.1. Tám tình huống

**A — Xóa profile:** Chủ thể xác minh yêu cầu xóa profile tenant A. Service chỉ chạy `UPDATE deleted_at` rồi báo đã hard delete.

**B — Invoice cần giữ:** Có một hóa đơn thuộc retention được duyệt, còn địa chỉ giao hàng không cần lưu nữa.

**C — Cross-tenant alias:** Hệ thống lấy email làm khóa và dự định xóa mọi profile trùng email ở tenant B.

**D — Object versions:** File đính kèm hiện hành đã delete nhưng noncurrent version còn chứa ảnh giấy tờ.

**E — Queue replay:** Một message create-profile trong DLQ được replay sau khi active row đã xóa.

**F — Backup restore:** DR khôi phục snapshot trước khi profile bị xóa và ngay lập tức phục vụ API.

**G — Warehouse/AI:** Search index và RAG document store còn extracted text, chunks/embeddings liên kết profile; warehouse cũng có raw contact rows.

**H — Vendor copy:** Một report cũ đã gửi đối tác; bên nhận chưa xác nhận xóa, nhưng nội bộ định đóng deletion case với nhãn “xóa mọi nơi”.

### 24.2. Nhiệm vụ người học

1. Với A–H, xác định **data category, subject, tenant, purpose, retention/hold, target và hành động**.
2. Phân biệt kết quả soft/hard delete và phạm vi có thể xác minh.
3. Viết SQL xóa profile có trusted tenant và approved case guard.
4. Xây dependency graph profile–orders–invoices–tickets–attachments.
5. Đề xuất phần phải giữ của invoice và phần contact có thể xóa/hạn chế theo policy.
6. Giải thích vì sao không xóa candidate alias ở tenant B.
7. Thiết kế logic object-version deletion, hold review và evidence.
8. Thiết kế deletion barrier chống CDC/DLQ replay.
9. Mô tả restore gate cho backup cũ.
10. Xây target manifests cho search, RAG, warehouse, export và vendor.
11. Viết policy YAML gồm hold/retention, idempotency và per-target verification.
12. Đề xuất 12 test, tối thiểu có wrong tenant, CASCADE, object version, retry, backup và vendor pending.
13. Thiết kế audit metadata và status API không chứa raw PII.
14. Viết một ADR ngắn so sánh xóa row, crypto-erasure và backup expiry cho từng data store.
15. Đề xuất metrics cho backlog, verified targets, pending copies và restores có deletion gates.

### 24.3. Hướng giải tham khảo

| Case | Phát hiện | Quyết định |
|---|---|---|
| **A** | Soft delete không bằng hard delete | Khi eligible, xóa row thật và verify; báo đúng source scope |
| **B** | Giữ invoice không đồng nghĩa giữ contact dư | Giữ evidence tối thiểu, hạn quyền, xóa field/copy không cần |
| **C** | Email không xác minh identity giữa tenants | Không xóa tenant B; identity review |
| **D** | Delete marker không xóa noncurrent versions | Quản lý tất cả eligible versions và object hold |
| **E** | Dữ liệu có thể hồi sinh khi replay | Versioned deletion barrier/tombstone |
| **F** | Backup chứa dữ liệu đã xóa | Restricted restore + reapply deletion before serving |
| **G** | Derived copies vẫn liên kết subject | Target-level cleanup và verify theo scope |
| **H** | Vendor pending, claim quá mức | Giữ pending, follow-up và không báo xóa toàn bộ |

### 24.4. Kết quả bài nộp đề xuất

Một bài làm tốt gồm deletion scope matrix, schema dependency graph, SQL guarded delete, workflow/outbox, backup restore diagram, YAML policy, ma trận test, audit event và **bảng target-level completion** với trạng thái trung thực.

## 25. Sai lầm thường gặp khi triển khai hard delete

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Đổi `is_deleted=true` rồi gọi hard delete | Bản gốc vẫn trong DB | Định nghĩa rõ soft/hard |
| Chỉ xóa từ UI | API/index vẫn phục vụ | Source + downstream reconciliation |
| DELETE theo ID client | Cross-tenant/object unauthorized deletion | Trusted authorization, tenant guard |
| Gộp aliases theo email | Xóa nhầm người khác | Verified identity graph |
| Dùng CASCADE không review | Xóa hóa đơn/records còn phải giữ | Dependency + retention review |
| Chỉ kiểm tra hold lúc request | Hold mới giữa job bị bỏ qua | Revalidate trước irreversible action |
| Hold một record giữ cả tenant | Retention quá mức | Hold scope chính xác |
| Xóa profile rồi mất blob refs | Attachment tồn tại mồ côi | Tạo opaque target manifest trước |
| DB transaction = global deletion | Search, blob, vendor còn | Outbox/saga và verification |
| `DELETE n` = physical wipe | WAL/MVCC/backups còn | Ghi đúng phạm vi, quản lý retention |
| VACUUM là secure erasure | Sai giới hạn kỹ thuật | Hiểu physical storage threat model |
| Chỉ xóa object current | Noncurrent versions tồn tại | Version-aware deletion |
| Bỏ object lock tùy tiện | Có thể xóa evidence còn nghĩa vụ | Hold/retention controls |
| Tắt cache chỉ trên frontend | Server/cache/index còn | Scoped invalidation |
| Xóa vector nhưng quên raw chunk | AI/RAG còn extracted text | Data lineage đầy đủ |
| Xóa active rồi replay message cũ | Profile hồi sinh | Deletion barrier |
| Tombstone chứa full PII | Tạo kho nhạy cảm mới | Opaque refs và retention |
| Tombstone không có expiry | Giữ định danh vô hạn | Lifecycle review |
| Xóa backups DR tùy tiện | Mất khả năng phục hồi | Backup policy và restore gate |
| Restore mở API trước khi reapply delete | Dữ liệu đã xóa xuất hiện trở lại | Restricted recovery zone |
| Crypto-erasure khóa chung | Mất dữ liệu không thuộc case | Granular key architecture |
| Xóa key nhưng quên plaintext copy | Tuyên bố sai trạng thái | Crypto threat model và copy inventory |
| Retry non-idempotent | Xóa trùng/sai và audit lệch | Stable operation key |
| Không kiểm tra record version | Xóa dữ liệu vừa đổi policy | Version/hold recheck |
| Trả full deleted entity trong logs | SIEM chứa lại PII | Metadata-only audit |
| QA dùng snapshot production | Bản sao không theo deletion | Synthetic data/copy controls |
| Đóng case khi vendor pending | Báo hoàn tất sai | Per-target evidence |
| Chỉ test API trả 404 | Không xác minh storage/copies | Multi-layer tests |
| TRUNCATE vì xóa nhanh | Xóa ngoài scope | Preflight partition/cohort |
| Bỏ qua scheduled exports | Dữ liệu cũ lại được tạo bản mới | Cancel/revalidate jobs |
| Dùng encryption thay minimization | Dữ liệu không cần vẫn tồn tại | Deletion đúng scope |
| Báo “xóa tất cả” không có inventory | Vượt khả năng chứng minh | Scope-aware completion statements |

## 26. Checklist triển khai Hard delete

- [ ] Định nghĩa mục tiêu xóa và phân biệt soft/hard, purge và crypto-erasure.
- [ ] Có asset inventory, data map, recipients và lineage liên quan.
- [ ] Xác minh requester, actor authority, tenant/record scope và subject identity.
- [ ] Phân biệt verified aliases với candidate chưa xác minh.
- [ ] Có retention/purpose/hold review trước khi xác nhận eligibility.
- [ ] Hold có authority, scope, review trigger và release workflow.
- [ ] Không giữ mọi field chỉ vì một phần evidence còn nghĩa vụ.
- [ ] Tạo target manifest tối thiểu trước khi xóa mất các references.
- [ ] Tách xóa profile, order/invoice, attachment và session theo dependency.
- [ ] SQL có trusted tenant, approved case guard và expected version khi cần.
- [ ] Review FK cascade/restrict và ORM bulk operations.
- [ ] Transaction DB không bị hiểu là atomic xuyên storage/vendor.
- [ ] Có outbox và downstream workers idempotent/reconciliation.
- [ ] Mỗi target có owner, action, status, evidence và retry.
- [ ] Xử lý PostgreSQL MVCC/WAL/VACUUM đúng phạm vi; không hứa secure wipe tức thì.
- [ ] Có version-aware object deletion và không phá immutable retention.
- [ ] Cache/search index/materialized view được invalidate và verify.
- [ ] CDC, queues/DLQ, event store có deletion barrier tránh replay.
- [ ] Warehouse, analytics và dữ liệu phái sinh được review linkability/purpose.
- [ ] AI/RAG raw docs, chunks, OCR, embeddings và prompt logs được kiểm kê.
- [ ] File exports/staging và production copies ở QA có lifecycle.
- [ ] Vendor/recipient copies có workflow follow-up và trạng thái trung thực.
- [ ] Backup giữ theo DR policy có restore gate và test.
- [ ] Crypto-erasure chỉ được chọn sau khi đánh giá domain/key copies/plaintext.
- [ ] Batching, long transaction, WAL growth, replica lag có monitoring.
- [ ] Xóa không được mở rộng bằng ID/tenant client tự khai.
- [ ] Worker thiếu context/hold policy phải dừng/review, không auto-delete.
- [ ] Tombstone/ledger lưu metadata tối thiểu và có retention.
- [ ] Audit không chứa full deleted rows, credentials hoặc PII raw.
- [ ] Không dùng 404/204 hoặc DELETE count làm bằng chứng toàn hệ thống.
- [ ] Test cross-tenant, FK, hold, idempotency, retry, versions và backup restore.
- [ ] Test downstream search/BI/AI/cache/vendor trong phạm vi được phép.
- [ ] Có statuses tách active deletion, pending, retained và verified.
- [ ] Không đóng full deletion case khi target bắt buộc còn unknown/pending.
- [ ] Có owner review khi policy, schema, recipient, backup và storage thay đổi.

**Điểm cần ghi nhớ:** *Hard delete* là **một kết quả xóa theo phạm vi kỹ thuật và chính sách đã xác định**, không phải chỉ một câu lệnh `DELETE` hoặc nút “Delete account”. Một thiết kế an toàn phải **xác minh chủ thể và quyền, xét retention/legal hold, xóa đúng record/field/copy, ngăn replay/restore làm sống lại dữ liệu, và đối soát từng target**. Đặc biệt, **logical deletion trong database khác physical erasure ở WAL/backup**, crypto-erasure có điều kiện, và dữ liệu ở vendor hoặc bản tải cũ có giới hạn xác minh. Trách nhiệm của hệ thống là **bảo vệ đúng phạm vi, báo trạng thái trung thực và không tạo thêm bản sao nhạy cảm trong quá trình chứng minh đã xóa**.





