# Post-migration cleanup – Dọn dẹp dữ liệu và quyền truy cập an toàn sau chuyển đổi hệ thống

**Post-migration cleanup** là giai đoạn xác minh và xử lý **những dữ liệu, bản sao, quyền, cấu hình, tác vụ và tài nguyên tạm** không còn cần thiết sau khi một workload đã chuyển sang hệ thống hoặc kiến trúc mới. Trong bảo vệ dữ liệu, cleanup không phải thao tác xóa một database cũ cho tiết kiệm chi phí: nó phải bảo đảm **dữ liệu còn được giữ đúng mục đích, phân loại và record class, không lộ ra đường truy cập cũ, không tạo bản sao thừa, không vi phạm retention/legal hold và không hồi sinh dữ liệu đã xóa khi rollback hoặc restore**.

Ví dụ, nhóm chuyển CRM từ database tự quản sang SaaS. Ứng dụng mới đọc SaaS và hoạt động ổn định nhưng **legacy PostgreSQL, ETL staging bucket, CSV reconciliation exports, CDC retry topic, test snapshot, access token cấp cho migration vendor và full database backup** vẫn tồn tại. Bản CSV có thể chứa cả **contactEmail, customerRef và notes** chưa từng được phê duyệt đưa vào SaaS. Nếu nhóm chỉ tắt VM legacy và ghi “migration complete”, các bản sao, tài khoản và quyền này vẫn có khả năng gây lộ dữ liệu hoặc làm sai lifecycle.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, chương **Migration**, bài học này hướng dẫn xây một **cleanup manifest, decision matrix, runbook, control gates và bằng chứng theo từng data asset/copy**. Chủ đề kết nối **data inventory, classification/label propagation, minimization, purpose binding, masking/redaction, access, retention, deletion, logs, backups, testing và third-party contracts** với thực tế decommission sau cutover.

> **Nguyên tắc:** **Dọn dẹp có kiểm chứng, không xóa mù quáng.** Tài nguyên “không còn phục vụ production” chưa chắc được phép hủy: nó có thể thuộc rollback window, valid hold, regulated record class hoặc cần thiết để chứng minh reconciliation. Ngược lại, một bản được giữ vì backup không tự được phép dùng cho analytics, marketing hoặc test. Mỗi quyết định phải nêu **giữ gì, vì sao, ai được truy cập, đến khi nào, xóa/suppress bằng cách nào và chứng minh được đến đâu**.

## 1. Post-migration cleanup là gì?

Một migration điển hình có **source system**, **target system**, **mapping/transformation**, một thời gian **dual-write/dual-read hoặc CDC**, cùng **backups, temporary exports và rollback procedures**. Cleanup bắt đầu khi hệ thống target đạt các tiêu chí cutover, nhưng chỉ kết thúc khi những **đường dữ liệu/phân quyền không còn hợp lệ** được đóng hoặc quản lý thành retention có kiểm soát.

| Mục tiêu | Câu hỏi bắt buộc | Ví dụ |
| --- | --- | --- |
| **Loại bản sao thừa** | Có còn staging tables, temp files, old exports? | Xóa bucket tạm sau reconciliation và hold check. |
| **Thu hẹp quyền** | Có còn migration service account, shared token, admin role? | Revoke write privileges trên legacy. |
| **Không phát lại dữ liệu cũ** | CDC/replay/restore có đưa old value trở lại? | Fence old producer, apply current deletion ledger. |
| **Giữ đúng nghĩa vụ** | Có record class, valid hold, audit evidence phải giữ? | Restricted invoice archive, không hard-delete cả DB. |
| **Đóng phụ thuộc** | Job, queue, webhook, DNS, SDK có trỏ source? | Remove old connector và chặn outbound egress. |
| **Chứng minh quyết định** | Mỗi copy có owner, disposition và evidence? | Cleanup manifest với status per copy. |

**Cleanup là một workstream có acceptance criteria riêng**, không phải mặc định được hoàn tất cùng lúc deploy target.

## 2. Phân biệt migration, cutover, cleanup và decommission

| Giai đoạn | Mục tiêu | Chưa được suy ra |
| --- | --- | --- |
| **Preparation** | Inventory, classify, map, assess purpose/retention | Data đã được chuyển đầy đủ. |
| **Migration run** | Copy/transform/verify data | Target đã là source of truth. |
| **Cutover** | Chuyển traffic/ownership sang target | Legacy/copies đã được xóa. |
| **Hypercare** | Quan sát tính đúng, performance, support, incidents | Có quyền giữ full datasets vô thời hạn. |
| **Post-migration cleanup** | Quản lý/loại temporary data, permissions, jobs, unneeded copies | Hệ thống luôn có thể hard-delete mọi asset. |
| **Decommission** | Ngừng/hủy asset cũ sau approval, giữ đúng evidence | Backups/vendor copies tự mất khỏi mọi nơi. |
| **Steady-state governance** | Kiểm retention, deletion, restore, drift sau migration | Rủi ro “resurrection” đã biến mất vĩnh viễn. |

### Ba mốc có thể khác nhau

**Traffic moved** không đồng nghĩa **write authority removed**; **write authority removed** không đồng nghĩa **data purged**; **data purged from primary** không đồng nghĩa **all backups disposed**. Báo cáo phải ghi từng mốc và điều kiện.

## 3. Vì sao hậu migration thường để lại dữ liệu khó thấy?

Các công cụ tăng tính an toàn và khả năng khôi phục trong lúc migration thường tạo **nhiều bản sao hơn bình thường**.

~~~mermaid
flowchart TD
    A["Legacy source / SoR"] --> B["Snapshot / full extract"]
    A --> C["CDC and replay topics"]
    B --> D["Staging files / ETL transforms"]
    C --> E["Dual-write bridge"]
    D --> F["Reconciliation reports"]
    D --> G["New target / serving SoR"]
    E --> G
    G --> H["New API, search and analytics"]
    A --> I["Legacy backups / WAL / DR"]
    D --> J["Temporary QA clone / CI artifact"]
    F --> K["Support tickets / vendor exports"]
    L["Migration tools and privileged accounts"] --> A
    L --> G
    M["Deletion, hold, policy and classification registry"] --> G
    M --> N["Cleanup decision ledger"]
    A --> N
    B --> N
    C --> N
    D --> N
    F --> N
    I --> N
    J --> N
    K --> N
~~~

### Dữ liệu “tạm” không tự có thời hạn

Một file tên **migration-temp-final-2.csv** không có semantics tự xóa. Nó có thể được copy vào cloud notebook, developer downloads hoặc vendor support case; mọi bản cần **owner, label, purpose, retention decision, region, access và disposition plan**.

### Điểm mù khác: logs và debug traces

Pipeline có thể log **SQL bind parameters, before/after values, API error bodies hoặc record hashes**; sau migration, log aggregator giữ dữ liệu ngoài data inventory. Đừng chỉ liệt kê database và object storage.

## 4. Định nghĩa phạm vi và đơn vị cleanup

Đơn vị cleanup thực dụng là **asset/copy + cụ thể version/scope + disposition decision**, không đơn giản là tên server.

~~~text
CleanupTarget:
  assetRef, assetVersionRef
  sourceSystemRef, destinationRef
  copyRef / snapshotRef / jobRef
  tenantRef, dataCategoryRefs, recordClassRefs
  originalPurposeRef, currentPurposeRef
  sourceLabelVersion, effectiveClassification
  retentionPolicyRef, holdDecisionRef, deletionDecisionRefs
  currentWriter/reader/consumerRefs
  approvalRef, ownerRef, evidenceRef
  requiredAction = DELETE | RETAIN_RESTRICTED | DISABLE | REVOKE | REVIEW
~~~

**Một database** có thể trộn **CONTACT** đủ điều kiện xóa với **INVOICE** đang valid hold và **SECURITY_LOG** có retention riêng. Không dùng toàn bộ database làm atomic target để xóa nếu decision áp dụng theo record class.

### Provenance của bản copy

Ghi **source snapshot time, transform version, content/classification scope và migration runRef**. Nếu object không xác định nguồn hoặc bị nhập nhầm, đánh dấu **UNKNOWN/REVIEW_REQUIRED** thay vì mặc định internal-public rồi tiếp tục sharing.

## 5. Data inventory phải so sánh trước và sau migration

Để cleanup an toàn, cần so **pre-migration source inventory, migration artifact inventory và post-migration target inventory**.

| Inventory | Cần chứa | Vì sao |
| --- | --- | --- |
| **Before migration** | Source tables/fields/owners, labels, purposes, retention/holds, downstream consumers | Biết phạm vi hợp lệ và ai còn phụ thuộc legacy. |
| **Migration-run** | Extracts, staging, transformations, logs, temp credentials, snapshots, CDC offset, exceptions | Tìm bản sao phát sinh trong quá trình chuyển. |
| **After cutover** | Target fields, consumers, indexes, vendor copies, backup policies, application routes | Đảm bảo dữ liệu không nở rộng hoặc bị nhân bản vô hạn. |
| **Cleanup manifest** | Per-copy action, review, gate, owner, evidence, remaining obligations | Chứng minh closure. |

### Delta inventory hữu ích

Không chỉ đếm số assets: so **fieldset**, **row populations**, **purpose/tenant/recipient**, **sensitivity**, **retention class**, **effective permissions** và **region**. Một target có ít tables nhưng một cột JSON chứa nhiều dữ liệu hơn source vẫn có thể vi phạm minimization.

### Hidden copies

Quét trong phạm vi được phép **ETL spill files, scratch partitions, notebook checkpoints, job stdout, incident screenshots, object versions, staged attachments, signed URLs và CDC DLQs**. Không suy từ “không tìm thấy trong catalog” thành “không tồn tại”.

## 6. Điều kiện tiên quyết trước khi xóa dữ liệu legacy

Trước khi thực hiện bất kỳ xóa/hủy khó đảo ngược, cần chốt các **safety gates**.

| Gate | Bằng chứng mong đợi | Nếu chưa PASS |
| --- | --- | --- |
| **Cutover accepted** | Target ownership, user journeys, event producers/consumers được xác nhận | Tiếp tục restricted state; chưa hủy nguồn. |
| **Completeness and correctness** | Counts, keyed reconciliation, sampled semantics, referential checks | Điều tra mismatches, không lấy aggregate count làm proof duy nhất. |
| **No unknown writers** | Write paths, CDC, jobs, webhook routes, service accounts được discover | Fence/disable từng writer trước decommission. |
| **Rollback/restore decision** | Rollback window kết thúc hoặc plan thay thế có approvals | Giữ recovery copy được phân quyền và có expiry, không xóa mù. |
| **Retention/holds reviewed** | Record-class and subject-level restrictions | Quarantine/restrict nếu uncertain. |
| **Target security ready** | Classification/ACL/masking/tenant isolation, secrets, region checks | Chặn traffic/data exposure ngoài scope. |
| **Deletion/correction sync** | Current lifecycle decisions + restore reconciliation | Không restore hoặc replay dữ liệu đã bị xóa trái quyền. |
| **Ownership/evidence** | Data owner + platform/security approvers và per-copy plan | Không tự tuyên bố cleanup complete. |

**Cutover validation** nên có **positive và negative tests**, nhất là actor từ tenant B không đọc được data A, field không cần không xuất, export ACL và các data subject restrictions.

## 7. Nguồn sự thật sau cutover và quyền ghi hai chiều

Sau migration cần xác định một **authoritative source of record** cho mỗi domain/record class. Nếu cả legacy và target vẫn ghi, các job backfill có thể **hồi sinh email cũ, ghi đè nhãn hoặc phá deletion decision**.

### Trạng thái hệ thống

~~~text
Before:
  legacy = authoritative writer
  target = candidate / shadow reader

During controlled cutover:
  legacy writes fenced or explicitly dual-write under versioned contract
  target becomes authoritative by approved domain

After:
  target = authoritative writer for approved records
  legacy = read-only/restricted recovery asset or planned for decommission
  old CDC producer = disabled / de-scoped
  old data must not republish without current-policy reconciliation
~~~

### Test no-resurrection

1. Tạo synthetic contact ở legacy, migrate sang target.
2. Áp correction/deletion restriction ở target theo decision version mới.
3. Phát thử delayed legacy UPDATE hoặc chạy lại import.
4. Expected: **old value không được phục vụ lại**, old event bị suppress/quarantine hoặc re-evaluate theo policy.
5. Kiểm **conflict resolution/version fencing**, không chỉ row count.

### Gắn generation/version

Một customerRef/record ID tái sử dụng có thể trỏ **new lawful record generation**. Không xóa nhầm bản mới bằng deletion event cũ; test cần **source generation, decision version và exact record-class scope**.

## 8. Classification và label propagation phải đi qua cả cleanup

Dữ liệu được chuyển, đổi format hoặc mask không tự trở thành PUBLIC. Nhãn cần phản ánh **content, linkability, purpose, constraints và copy lifecycle**.

| Transform | Rủi ro | Cleanup/label test |
| --- | --- | --- |
| **CSV extract** | Mất column classification metadata | File bảo vệ theo sensitive fields có thể đọc. |
| **JSON/BLOB mapping** | Nested PII bị bỏ qua | Reclassify theo JSON paths/content. |
| **JOIN/denormalize** | Tăng linkability, tenant mixing | Label effective output, permission checks. |
| **Mask/tokenize** | Mapping vault/identifiable output còn | Preserve provenance, review declassification. |
| **OCR/thumbnail** | Document metadata/text/PII xuất vào preview | Lập bản sao riêng để cleanup. |
| **Aggregate** | Small group inference | Không tự đánh nhãn PUBLIC. |
| **Encryption re-key** | Key/grants/backup cũ còn | Trace keys, encrypted/unencrypted copies. |
| **Schema rename** | Stable fieldRef mất | Mapping/versioned lineage, no unknown downgrade. |

### Label cho staging và backup

Staging chứa raw contacts cần **control tương đương nội dung**, kể cả file nén hoặc snapshot. Backup của database hỗn hợp thường phải bảo vệ đủ cho **record class nhạy cảm nhất có thể restore**, đồng thời giữ retention policy riêng theo từng backup asset.

### Trong closure report

Lưu **source labelRef, target/effective labelRef, transformation decisionRef và copyRef**. Không chỉ ghi “migration completed” khi mục đích hoặc mức nhạy cảm của target đã đổi.

## 9. Purpose limitation và tối thiểu hóa sau migration

Migration không cấp **mục đích xử lý mới**. Việc source từng lưu đầy đủ profile không có nghĩa target cần tất cả trường, hoặc test/staging cần giữ đến vô hạn.

### Ba câu hỏi cho mỗi field/bản sao

1. Có cần phục vụ **current approved workflow** không?
2. Có cần giữ theo **record class/retention/valid hold** không, nếu không còn dùng trong service?
3. Có alternative **less data/less precision/fewer recipients/shorter duration** không?

| Use case | Lỗi phổ biến | Thiết kế phù hợp hơn |
| --- | --- | --- |
| Customer order status | Migrate full ID document và fraud notes sang status API DB | Project orderRef/status/ETA only. |
| Support SaaS | Copy toàn customer_profile vào workspace | Ticket-scoped contact relay/approved excerpt. |
| Analytics | Đưa raw address và exact timestamps vào warehouse | Region/day bucket sau privacy review. |
| QA migration validation | Nhân đôi production DB trên shared CI | Verified synthetic test fixtures, masked subset khi approved. |
| Temporary reconciliation | Giữ full raw diff CSV lâu hơn cần | Store opaque keys + aggregate mismatch counts, restricted evidence. |

**Cleanup hoàn chỉnh đôi khi yêu cầu sửa target** để loại fields không cần chứ không chỉ xóa staging. Nếu target đã nhận dữ liệu ngoài approved purpose, phải thực hiện **remediation và incident/risk assessment khi cần**, không coi đây là cleanup bình thường.

## 10. Retention và valid hold: không xóa quá tay, không giữ vô hạn

Retention được xác định bởi **record class, purpose, trigger, hợp đồng/nghĩa vụ áp dụng và valid hold**, không đơn giản bởi classification level. Một migration không reset đồng hồ giữ dữ liệu trừ khi chính sách có cơ sở rõ.

| Đối tượng | Xử lý cần quyết định |
| --- | --- |
| **Invoice/financial record** | Có thể cần giữ dù legacy serving DB đã decommission. |
| **Support ticket/contact** | Xóa/suppress khi purpose kết thúc theo policy; kiểm vendor copies. |
| **Identity verification evidence** | Record class/hold cụ thể; không tự copy sang mọi test service. |
| **Migration reconciliation evidence** | Giữ metadata đủ chứng minh, tránh raw personal data nếu không cần. |
| **Legacy full backup** | Bảo vệ, giới hạn restore, expiry/hold-specific disposition. |
| **Security logs** | Retention/audit purpose độc lập; kiểm raw data trong log. |
| **Subject deletion request** | Current deletion decision phải áp lên target, copies và restore. |

### Valid hold không phải giấy phép dùng lại

Một invoice được giữ theo hold vẫn phải **restricted access và no secondary use**. Không vì có hold mà cho analytics team tiếp tục dùng entire legacy customer table. Nếu hold chỉ bao phủ một case/record class, không kéo toàn bộ database vào indefinite hold nếu có thể tách đúng bằng chứng.

### Thời gian minh họa không phải quy định pháp lý

Rollback window, retention period, erasure deadline và review cadence phải dựa **policy/contract/jurisdiction được đánh giá thực tế**; bài học không đặt một số ngày phổ quát cho mọi tổ chức.

## 11. Data subject correction/deletion và migration ledger

Khi một khách hàng được xóa/đính chính thông tin trong khi migration đang chạy, cả source snapshot lẫn target đều có thể **chứa phiên bản cũ**. Cleanup phải đối chiếu **current subject lifecycle decisions** để không phục hồi dữ liệu khi đồng bộ hoặc rollback.

### Các trạng thái cần kiểm

| Tình huống | Expected |
| --- | --- |
| Contact đã bị xóa trước source extract | Không vô tình tái nhập từ snapshot cũ. |
| Deletion decision đến sau extract trước cutover | Chuyển decision/ledger và suppress đúng target. |
| Customer correction khi dual-write | Conflict resolution giữ đúng phiên bản được duyệt. |
| Legal hold phát sinh trong cutover | Không purge held record khi cleanup job cũ chạy. |
| Restore legacy backup sau cutover | Apply current restriction/correction/deletion trước serving. |
| Vendor sync đang chờ trong queue | Không phát old PII ngoài purpose sau current decision. |
| New record generation cùng ID | Old deletion event không xóa nhầm record mới. |

### Ledger tối thiểu

~~~text
subjectRef / tenantRef / recordClassRef
decisionRef / decisionVersion / effectiveAt
purpose/retention/hold policy refs
sourceSystemVersion / targetSystemVersion
copiesAffected / propagationState / reconciliationEvidenceRefs
~~~

**Ledger chứa metadata**, không sao chép raw identity documents để chứng minh xóa. Nó cũng cần được bảo vệ khỏi chỉnh sửa trái phép; request từ user không được tự tạo decision có hiệu lực trên tenant khác.

## 12. Legacy database: tắt quyền trước, purge có điều kiện sau

Một cách an toàn thường là **read-only/restricted → verify no consumers → decide retention/holds → archive/purge từng scope → decommission**, thay vì drop database ngay khi DNS trỏ target.

### Checklist cho database

- **Writers**: jobs, manual scripts, replication service accounts, app connections, triggers, CDC connectors.
- **Readers**: BI, support, fraud, backup, QA, reporting, external vendor credentials.
- **Data**: tables, JSON/BLOB columns, audit/history, triggers, materialized views, temp tables, partitions.
- **Metadata**: schema labels, row/tenant restrictions, owner/record class, legal holds.
- **Snapshots**: local backups, WAL, read replicas, transaction log archives và DR copies.
- **Operations**: connection pools, metrics/debug queries, old maintenance scripts và data repair tools.

### Không dùng DROP DATABASE làm mặc định

Nếu legacy DB có **mixed record classes** hoặc nguồn duy nhất cho held invoices, một DROP toàn bộ có thể là **over-deletion**. Thiết kế **record-class-specific disposition** hoặc chuyển held records vào archive được phê duyệt, kiểm checksum/provenance và quyền trước khi hủy asset cũ.

### Nguyên tắc destructive SQL

Mọi SQL DELETE/TRUNCATE/DROP phải gắn với **approved plan, exact target, trusted scoped parameters, preflight counts, hold exclusions, transaction/isolation behavior, verification và recovery posture**. Không copy lệnh từ tài liệu học và chạy thẳng trên production.

## 13. Migration staging: những bảng tạm, spill và checkpoint

Staging thường chứa dữ liệu **chưa được masking/transform**, vì vậy risk có thể cao hơn target. Một batch tạm có thể có **raw PII, temporary decryption keys, failed rows và retry payloads**.

| Artifact | Rủi ro | Cleanup action/evidence |
| --- | --- | --- |
| **Staging schema/table** | Raw fields, partial tenant scope | Validate ownership, drop/purge theo decision, SQL metadata evidence. |
| **ETL intermediate CSV/Parquet** | Copy raw contact/identity | Object inventory, version-aware purge, reader deny test. |
| **Spark spill/checkpoint** | Data ở local/object storage ngoài catalog | Worker scratch lifecycle và tracked copy removal. |
| **Failed-rows quarantine** | Raw error record được giữ để debug | Quarantine policy, minimal evidence, approved reprocessing. |
| **Migration manifest/diff** | Row identifiers/hash có thể linkable | Restrict, minimize, retain only required audit metadata. |
| **Temporary indices** | Searchable raw data | Remove/index destroy và query absence trong scope. |
| **Notebook outputs** | Screenshots, variable snapshots, download copies | Workspace owner, artifact cleanup và reporting. |
| **Migration VM ephemeral disk** | Unencrypted temp or swap | Asset/volume state, access/key controls và disposal evidence. |

### “Temp” chỉ có nghĩa khi có lifecycle thực

Viết TTL trong README không chứng minh object đã biến mất. Cần kiểm **expiry policy applied, versions, replication, WORM/hold, key access, actual download permissions và success receipts**. Bản khó quan sát phải đánh dấu **PARTIAL/UNKNOWN**.

### Giữ bằng chứng tối thiểu

Sau reconciliation, có thể giữ **migrationRunRef, schema versions, aggregate counts, exception/findingRefs và approved evidence hashes** nếu đủ. Không giữ đầy đủ raw CSV chỉ để tiện debug tương lai nếu không có approved necessity.

## 14. Object storage: original, versions, derived files và signed URLs

Migration hay dùng bucket tạm để vận chuyển file/attachments. Xóa current object có thể không xóa **previous versions, replicated copies, thumbnails, OCR text hoặc browser downloads**.

### Các ca kiểm thử

1. **Object inventory** phát hiện data-category và owner của từng key/prefix.
2. **Versioned storage**: xử lý các versions theo retention/hold policy, không chỉ delete marker.
3. **Multipart/incomplete uploads**: abort hoặc quản lý stale parts theo provider semantics.
4. **Cross-region replica**: xác định residency, access, deletion/expiry status.
5. **Presigned URLs**: revoke/expire capability hoặc disable object access khi cần; không tự coi URL là vô hại.
6. **Derived files**: previews, OCR, thumbnails, compressed archives, content extraction.
7. **External copies**: không thể hứa xóa vật lý file người nhận đã tải về; cần recipient/contract workflow.
8. **Evidence**: request success khác verified effective access/content absence; ghi giới hạn provider.

### Encryption không thay minimization

Một bucket raw data được mã hóa nhưng **migration operator và analytics role** vẫn đọc được không chứng minh bản sao còn hợp lệ. Cleanup nên xét **necessity, reader grants, purpose và retention** trước cả câu hỏi có encryption.

## 15. CDC, event bus, retry và replay: đóng đường dữ liệu cũ

Sau cutover, một CDC connector cũ có thể tiếp tục phát raw before/after images sang topic mà không còn consumer được duyệt. Retry/DLQ có thể giữ cả giá trị đã được sửa/xóa.

### Các bước

| Cạnh dữ liệu | Xác minh |
| --- | --- |
| **Legacy producer** | Tắt/fence khi target đã authoritative; kiểm không có producer alternate. |
| **CDC snapshot** | Không bootstrap lại raw source sau deletion policy change. |
| **Topic retention** | Phân loại theo event content, consumer rights, deadline/hold. |
| **Before-image** | Old PII không bị republish qua replay/debug connector. |
| **Retry/DLQ** | Raw payload redaction/quarantine, copy owner và disposition. |
| **Consumer offset** | Không giữ consumers đang đọc stale topic để phục vụ target. |
| **Tombstone/deletion event** | Current decision version được apply, idempotent. |
| **Schema v1/v2** | Old fields/headers không làm hạ classification hoặc mở egress. |
| **Streaming checkpoints** | Không restart old job và tạo source mới ngoài scope. |

### No-resurrection test

~~~text
1. Migrated synthetic record A v1 exists on target.
2. Target applies contact correction/deletion decision D v5.
3. Replay old legacy CDC update v2 and duplicate create.
4. Assert target serving, cache, search and exports
   never expose v1 beyond any valid hold.
5. Verify replay is rejected/quarantined or reconciled,
   evidence records decision/source versions without raw PII.
~~~

**Broker delivery guarantees** không đảm bảo correctness giữa DB, vendor, cache và backup; cần **version-aware fencing và current policy reconciliation**.

## 16. Cache, search, materialized views và AI artifacts

Ngay cả khi target đã đúng, cache và derived representations có thể tiếp tục trỏ legacy hoặc chứa dữ liệu dư.

| Asset | Hành động |
| --- | --- |
| **Redis/application cache** | Namespace/key/TTL, principal/tenant scope, invalidate old values và stale fill. |
| **CDN/browser/mobile** | Validate headers/cache keys, no-store where required, policy-aware offline sync. |
| **Search index** | Old source documents, aliases, archived indices, field/ACL mappings, reindex scope. |
| **Vector index** | Chunks/embeddings, source ACL/tenant/purpose, deletion/correction reconciliation. |
| **AI summary/prompt cache** | Raw contact in context, generated outputs và telemetry provider. |
| **Materialized view** | Refresh/backfill from current authorized source, remove old fields. |
| **BI/report cache** | Historical CSV and dashboard extracts, recipient restrictions. |

### Không hạ nhãn vì “chỉ là embedding”

Embeddings, previews và summaries có thể còn thông tin suy luận hoặc raw text. Kiểm **actual content/capability và source linkage** trước khi quyết định giữ lâu hoặc xóa. Nếu một index không hỗ trợ deletion granular, cần **restriction và replacement plan**, không tự tuyên bố all-copies-cleared.

### Cache invalidation chưa chắc đủ

Một job old import có thể **fill lại cache** sau invalidation. Test cả **stale writer, authorization current checks, index alias switch và rollback replay**, không chỉ GET sau khi DEL key một lần.

## 17. Logs, telemetry, metrics và security audit sau migration

Trong lúc migration, verbose debug thường được bật để điều tra lỗi. Nếu quên tắt, raw payload/SQL parameters có thể tồn tại trong **application logs, traces, APM SaaS, metrics labels, CI outputs và vendor support tickets**.

### Loại artifact cần xử lý

~~~text
Gateway request/response logs
Database SQL statement and bound parameters
ETL error samples, failed-row dumps
Queue/DLQ body dumps
OpenTelemetry span attributes
Error tracking attachments and session replay
Migration script stdout/stderr
CI HTML/JUnit reports and screenshots
Support ticket snippets and exported diagnostics
~~~

### Hai hành động khác nhau

1. **Stop unnecessary future collection**: rollback verbose flags, disable body capture, narrow metrics labels, update redaction rules.
2. **Disposition existing copies**: quyết định retention/hold per record class, restrict access, delete/expire eligible records và ghi vendor-specific evidence.

### Audit metadata vẫn cần bảo vệ

Giữ **who/what/when/decisionRef/assetRef/verificationRef** có thể cần thiết, nhưng không cần full old customer profile. Opaque refs có thể linkable; audit store vẫn cần IAM/classification/retention và không được công khai.

## 18. Backups, restore points và rollback window

Đây là vùng dễ nhầm: **cần giữ rollback option** trong một thời gian có phê duyệt, nhưng **không dùng lý do dự phòng để kéo dài raw source vô hạn**.

### Ba loại yêu cầu

| Loại | Điều phải kiểm |
| --- | --- |
| **Rollback operational copy** | Thời gian/điều kiện dùng, ai approve restore, labels, access và expiry. |
| **Routine backup/DR chain** | Full/incremental/WAL/PITR, key scope, retention, region, provider. |
| **Valid hold/evidence copy** | Record classes/subjects, restricted access, disposition after hold. |

### Restore-from-before-cutover test

~~~text
T0: Legacy snapshot has contactEmail=synthetic-old@example.invalid.
T1: Migrate target, approve cutover.
T2: Customer correction/deletion decision D removes old contact.
T3: Restore legacy snapshot in isolated, non-public environment.
T4: Load current decision/hold/classification ledger.
T5: Reconcile old records, disable old connectors and vendor egress.
T6: Verify API/search/CDC/export cannot serve old value outside scope.
T7: Record restore-path evidence, version and limitations.
~~~

### Hủy physical backup cần khả năng chứng minh

Một provider nói “objects scheduled for expiry” khác “all media wiped”. Đặt trạng thái **RETENTION_ACTIVE, EXPIRED_PENDING_DISPOSITION, PROVIDER_ATTESTED, VERIFIED_RESTORE_SUPPRESSION, UNKNOWN** theo evidence thay vì khẳng định **DELETED_EVERYWHERE**.

### Không restore nguyên production để cứu một file nhỏ

Việc khôi phục toàn hệ thống có thể hồi sinh hàng nghìn dữ liệu subject đã được xóa hợp lệ. Cần **isolated recovery, narrow data extraction, current decision reconciliation và authorization**.

## 19. Third-party vendors, SaaS và subcontractors

Migration có thể dùng vendor chuyên chuyển dữ liệu, SaaS đích, email/SMS gateway hoặc AI document parser. **Revoke integration credentials** chỉ dừng truy cập mới; không tự xử lý dữ liệu provider đã nhận.

| Nội dung | Điều cần kiểm |
| --- | --- |
| **Migration processor** | Staging exports, support cases, diagnostics, contract end, disposal evidence. |
| **Target SaaS** | Approved fields/purposes, tenant, region, subprocessors, retention/deletion controls. |
| **Legacy SaaS** | Offboarding/return/delete, archived workspaces, logs, AI features, backup. |
| **Remote support accounts** | JIT/admin grants, sessions, tokens, vendor workspace membership. |
| **AI/OCR services** | Prompts/docs/extracted text, inference retention/training terms, downstream copies. |
| **Integration connectors** | OAuth scopes, webhook URLs, background sync, API keys, retry queues. |

### Kết quả evidence có mức độ

**REQUEST_ACCEPTED** chưa đồng nghĩa **COMPLETED**; **VENDOR_REPORTED_COMPLETION** chưa đồng nghĩa physical erasure quan sát trực tiếp; **INDEPENDENT_ASSESSMENT** chỉ hỗ trợ những controls/period trong scope. Report phải giữ **provider limitations, unknown backups, outstanding recipients**.

### Hợp đồng không thay kiểm tra luồng thực tế

Vendor có DPA/assurance không tự chứng minh feature mới/AI subprocessor đã nằm trong phạm vi. Cleanup cần **service/feature/recipient/data category mapping** và kiểm actual fieldset.

## 20. QA, development, CI và production-derived fixtures

Migration thường được chạy thử nhiều lần trên **QA clones, dev snapshots, notebook datasets, screenshots, container volumes và artifact stores**. Mỗi copy từ production vẫn có classification/retention tương ứng với content thực, cho đến khi có **approved transformation và proof**.

### Phân loại nguồn fixture

| Loại | Cách xử lý |
| --- | --- |
| **Verified synthetic** | Phù hợp test logic, vẫn kiểm test credentials và side effects. |
| **Production-derived masked subset** | Giữ provenance/review; đánh giá linkability/residual risk. |
| **Production DB clone** | Restricted copy với owner, fields, retention và access; không mặc định được dùng cho mọi CI. |
| **Recorded API/HAR/cURL** | Quarantine/redact headers, tokens, bodies trước publish. |
| **Screenshots/PDF/OCR** | Scan visible/hidden text và metadata, copy locations. |
| **CI/JUnit artifacts** | Logs/diffs/test reports có thể nhân bản raw sensitive data. |

### QA cleanup test

Tạo fixture synthetic ở test DB, chạy migration dry-run, kiểm **cleanup của temp schema, reports, queues, volumes**, đồng thời xác minh **không có production egress**. Không cần dùng dữ liệu khách hàng thật để chứng minh zero leftover temp files.

### Synthetic không tự an toàn nếu kết nối thật

Một email giả nhưng webhook/SMS/payment integration trỏ production vẫn có thể gây side effects. Test môi trường cần **network isolation, credentials riêng và allowlist/deny outbound**.

## 21. IAM, service accounts, API tokens và network egress

Sau migration, **quyền truy cập tạm** thường còn nguy hiểm hơn một máy chủ đã tắt: operator có thể dùng token cũ để đọc cả legacy và target, hoặc vendor connector vẫn có privilege read-all.

### Các loại quyền cần thu hồi hoặc thu hẹp

| Quyền/tài sản | Cleanup/verification |
| --- | --- |
| **Database users/roles** | Revoke grants không cần, kiểm sessions/connection pools, service principals. |
| **Cloud IAM roles/policies** | Narrow/delete migration policies, review wildcard S3/KMS/secret grants. |
| **OAuth grants/app registrations** | Revoke unused refresh tokens/scopes, inspect connected SaaS apps. |
| **API keys/service credentials** | Rotate/revoke source and migration tokens, không chỉ xóa khỏi code. |
| **SSH/bastion/remote access** | Remove temporary users, MFA bypasses, privileged sessions. |
| **Secrets vault grants** | Remove migration job identity access, review old secret versions. |
| **Firewall/private links/VPN** | Close migration egress paths and inbound allowlists. |
| **Storage bucket policies** | Restrict object list/read/export, presigned capabilities. |
| **Temporary break-glass** | Close approved sessions, audit privileged actions, restore baseline. |

### Chặn quyền trước khi xóa hẳn

Nếu vẫn cần **restricted recovery asset**, có thể revoke broad read/write, chuyển quyền sang **break-glass with approvals** trước khi chọn retention expiry. Không tạo **orphan archive** không owner rồi trao access toàn bộ cho nhóm platform.

### Kiểm thử thực tế

Kiểm với **principal đã bị thu hồi** rằng đọc object/DB, invoke SaaS API, export CSV và assume cloud role **đều bị từ chối**. Một screenshot IAM policy sau revoke chưa chứng minh **refresh token/active session** đã hết hiệu lực theo provider semantics.

## 22. Encryption keys, secrets và crypto-erasure

Migration có thể re-encrypt dữ liệu ở target bằng key mới, nhưng **legacy backups, staging files và offsite copies** còn key cũ hoặc các bản plaintext khác. Không thể xóa một key chung rồi tuyên bố đã xóa riêng một subject.

### Decision matrix

| Tình huống | Điều cần quyết định |
| --- | --- |
| **Staging encrypted with migration-only key** | Key đó còn dùng bởi copies phải giữ hay không? |
| **Shared KMS key cho nhiều record classes** | Hủy key có phá valid hold/invoice/DR asset? |
| **Old key versions rotated** | Còn decrypt grants, backups, escrow/recovery keys? |
| **Unencrypted intermediate dumps** | Crypto-erasure của key không xử lý plaintext. |
| **Rewrap target encryption** | Có cần giữ old data key để restore theo approved window? |
| **Vendor-managed key** | Có bằng chứng gì về disable, destruction, scope và alternate copies? |

### Verification khác deletion claim

**Key disabled** có thể chỉ tạm ngăn decrypt; **key scheduled for deletion** khác destroyed; **key destroyed** chỉ hỗ trợ crypto-erasure trong **encryption coverage** đã xác minh. Báo cáo phải phân biệt **KEY_ACCESS_REVOKED, KEY_DESTROY_SCHEDULED, KEY_DESTROY_CONFIRMED, PLAINTEXT_COPIES_UNKNOWN**.

### Secret trong logs/CI

Một migration key/DB password lộ trong CI log phải được **rotate/revoke**, không chỉ xóa text khỏi dashboard. Test synthetic secret canary giúp phát hiện log sinks, nhưng nếu real secret bị phát, xử lý theo incident playbook.

## 23. Analytics, derived datasets và exports

Warehouse có thể giữ **dữ liệu source cũ** dưới dạng raw layer, intermediate views, derived metrics hoặc downloaded CSV. Cleanup cần phân biệt **raw data còn linkable** với **aggregate đã được privacy review**, không dùng nhãn “analytics” để mặc định được giữ lâu.

| Asset | Rủi ro | Phương án |
| --- | --- | --- |
| **Raw landing table** | Full customer export lặp lại | Retention/hold-aware purge hoặc restricted archive. |
| **Curated dimension** | Contact/identity fields không còn cần | Drop unnecessary columns, rematerialize target model. |
| **Fact/aggregate** | Small groups/differencing risk | Reassess disclosure risk, output purpose/recipient. |
| **Materialized view** | Old value persists after source correction | Refresh/recompute with current restrictions. |
| **BI dashboard cache** | Saved filters/exports and snapshots | Invalidate/dispose copies, restrict historical access. |
| **External CSV export** | Recipient can retain downloaded file | Recipient follow-up/contract, record limitations. |
| **Notebook temporary table** | Untracked source data in data scientist workspace | Discovery, approval check và deletion/TTL. |

### Cách nhận diện unneeded columns

So **target consumer queries, API contract, purpose inventory, field classification và actual field usage**. Cột không có consumer được duyệt hoặc chỉ tồn tại “để phòng sau này” nên vào **cleanup review**, nhưng trước khi drop vẫn phải kiểm **valid hold, audit, foreign key và recovery**.

## 24. Ứng dụng cũ, routes, DNS, scheduled jobs và webhook cleanup

Ngay cả khi data đã được di chuyển, endpoint cũ có thể còn **đăng nhập được, đọc legacy data, gửi webhook, tạo sự kiện hoặc nhận upload**.

### Cần đóng

- API routes/service deployments cũ, **admin consoles**, direct database endpoints, port forwards.
- **DNS alias và routing rules**; tránh URL cũ trỏ vào environment yếu.
- Scheduled tasks/backfills/reconciliation jobs không còn được phép.
- CDC connector, queue consumers, webhook endpoints/callback subscriptions.
- Application configs, feature flags, environment variables trỏ vào source.
- OAuth clients, service meshes policies, VPN/private connections.
- Monitoring dashboards, alert rules và on-call runbooks trỏ job cũ.
- Container registry/artifact repositories chứa migration builds và debug outputs cần disposition.

### Không xóa endpoint khiến dữ liệu không còn truy xuất hợp lệ

Nếu audit/records retrieval vẫn phải phục vụ **đúng quyền/purpose**, hãy thiết kế **restricted archive retrieval** có IAM, logging và retention thay vì giữ toàn legacy admin UI với quyền read-all. Cleanup tốt không phá lawful access requirements.

### Dependency test

Chạy **synthetic request** qua routes cũ sau cutover; expected **safe redirect, deny hoặc controlled decommission response** theo contract, không auto-fallback sang stale source. Kiểm cả background retry và webhook callbacks.

## 25. Schema, catalogs, data contracts và documentation sau migration

Data cleanup không dừng ở bytes. Nếu schema/catalog vẫn nói source là authoritative, đội khác có thể vô tình **tạo job mới từ nguồn cũ**.

| Metadata artifact | Việc cần làm |
| --- | --- |
| **Source-of-record registry** | Cập nhật domain ownership và effective cutover version. |
| **Field/label vocabulary** | Preserve stable field refs; review new JSON/derived categories. |
| **Lineage edges** | Mark old producer disabled, target consumers current. |
| **API/event schema registries** | Mark deprecated/removed versions, define safe compatibility. |
| **Data catalog/search** | Remove misleading active availability, preserve audit history. |
| **Retention/hold inventory** | Assign ownership cho archived records và backup copy refs. |
| **Deletion/correction propagation** | Repoint subject/record lookup đến target và copies. |
| **Runbooks and emergency procedures** | Không hướng dẫn restore bằng lệnh cũ bypass current controls. |
| **Vendor register** | Update processors/subprocessors/recipient scope/offboarding evidence. |

### Remove active status không đồng nghĩa xóa audit history

Một catalog cũ có thể cần **lineage evidence** cho historic data disclosure, correction hoặc incident. Đổi **active=false/decommissionedAt** nhưng giữ metadata được phép trong restricted governance store, thay vì xóa luôn provenance rồi không truy vết được backup.

## 26. Cleanup workflow: per-copy state machine và approver gates

Một workflow có thể định nghĩa trạng thái khác nhau cho dữ liệu và hạ tầng:

~~~text
DISCOVERED
  -> CLASSIFIED_AND_OWNED
  -> DEPENDENCY_CHECKED
  -> RETENTION_AND_HOLD_REVIEWED
  -> DISPOSITION_APPROVED
  -> ACCESS_RESTRICTED
  -> ACTION_IN_PROGRESS
  -> ACTION_REPORTED
  -> VERIFIED_IN_SCOPE
  -> CLOSED_WITH_LIMITATIONS_OR_FULL_SCOPE

Exception paths:
  UNKNOWN_COPY / UNKNOWN_OWNER
  ROLLBACK_HOLD
  VALID_LEGAL_HOLD
  RETRY_REQUIRED
  PROVIDER_ATTESTED_ONLY
  DELETION_NOT_SUPPORTED
  MISMATCH_OR_RESURRECTION_FOUND
  FAILED_REQUIRES_REMEDIATION
~~~

### Các cấp chứng minh

- **ACTION_QUEUED**: job đang chờ, chưa chứng minh.
- **ACTION_ACCEPTED**: external API nhận yêu cầu.
- **ACTION_REPORTED_COMPLETED**: job báo xong, chưa độc lập xác minh.
- **VERIFIED_ACCESS_DENIED**: read/export path đã thử không còn phục vụ.
- **VERIFIED_CONTENT_DISPOSITION**: store/content state được quan sát trong scope.
- **PROVIDER_ATTESTED_WITH_LIMITATIONS**: vendor tuyên bố trong phạm vi được nêu.
- **RETAIN_RESTRICTED_UNDER_HOLD**: dữ liệu được giữ hợp lệ nhưng không dùng ngoài purpose.

**Không tự tổng hợp mọi state thành một boolean clean=true.** Một backup có thể **RETAIN_RESTRICTED** và target còn **LIVE_ACTIVE** nhưng legacy staging đã **PURGED**; đó là trạng thái hợp lệ nếu mỗi asset có decision đúng.

## 27. RACI và separation of duties trong cleanup

| Vai trò | Trách nhiệm |
| --- | --- |
| **Migration lead** | Timeline, cutover acceptance, rollback strategy và dependency list. |
| **Data owner** | Field/record necessity, source/target mapping, classification, purpose. |
| **Records/privacy governance** | Retention/hold/deletion/correction scope, decision authority. |
| **Platform/DB owner** | Thực thi restricted access, DB/staging/backup controls và evidence. |
| **Security owner** | IAM/secrets/network, encryption/key impact và runtime negative tests. |
| **Integration/vendor owner** | SaaS/CDC/webhook/subprocessor offboarding và attestation. |
| **Test/reconciliation owner** | Synthetic E2E, checksum/key parity, no-resurrection, rollback/restore tests. |
| **Independent approver/auditor** | Review destructive plan và exceptions/closure evidence theo risk. |

### Không để một nút “Purge all” thay mọi approval

Người thực hiện lệnh có thể có technical access nhưng chưa có **authority** để hủy một record class còn hold. Cần **change ticket/ref, exact target inventory, staged operations, approval và post-action verification**; quyền production operator không thay data owner/legal review.

### Ownership của unknown artifacts

Nếu không có owner, **không gán tự động cho “mọi team”** rồi bỏ qua. Assign một accountable owner, quarantine/restrict, dùng discovery để tìm provenance và chỉ finalize khi decision được phê duyệt.

## 28. Cleanup decision matrix: giữ, xóa, cô lập hay đánh giá lại?

| Điều kiện | Hành động khả dĩ | Bằng chứng cần |
| --- | --- | --- |
| Staging file không còn cần, không hold | PURGE đúng store/versions | Owner approval, object/state/read probe. |
| Legacy row thuộc valid hold | RETAIN_RESTRICTED hoặc migrate to governed archive | Hold scope và restricted access. |
| Rollback window còn hiệu lực | QUARANTINE_RESTRICTED_RECOVERY | Approved expiry, break-glass, restore test. |
| Backup đang trong approved retention | RETAIN_CONTROLLED_UNTIL_TRIGGER | Backup policy, key scope, restore reconciliation. |
| Old OAuth token không còn dùng | REVOKE/ROTATE | Token/grant status, failed unauthorized access tests. |
| Unknown staging object có PII | RESTRICT_AND_REVIEW | Classification/provenance, no egress. |
| Vendor đã nhận full export | OFFBOARD/DISPOSITION_REQUEST | Vendor receipt, attestation scope, unknown copies. |
| AI prompt/embedding derived | EVALUATE_AND_PURGE_OR_RESTRICT | Source refs, provider retention/deletion capabilities. |
| Duplicate analytics data không có purpose | DELETE/RECREATE_MINIMAL | Consumer approval and no-serving tests. |
| Security evidence thuộc lawful hold | RETAIN_EVIDENCE_ONLY | Class/hold/owner/review date; no raw broad access. |
| Suspicious exposure during migration | CONTAIN/INCIDENT_REVIEW | Exposure scope, recipients, evidence, safe remediation. |

### Policy quyết định, không phải tên file

Đừng quyết định “DELETE” chỉ vì đường dẫn chứa **tmp**, hoặc “RETAIN” chỉ vì bucket tên archive. Dựa trên **asset content, copy lineage, approved purpose, retention/holds, usage và risk**.

## 29. Policy-as-data YAML cho post-migration cleanup

Ví dụ dưới đây là **mô hình chính sách để dạy và test**, không tự thực thi trong PostgreSQL, Kubernetes, cloud hay SaaS.

~~~yaml
postMigrationCleanupPolicy:
  policyRef: POST_MIGRATION_DATA_CLEANUP
  version: "3.0"
  approvalState: APPROVED
  scope:
    serviceRef: commerce-customer-platform
    migrationRunRef: migration-run-test-2026-11
    sourceRef: legacy-customer-db
    targetRef: customer-sor-v2
    environment: production
  registryRefs:
    dataInventory: DATA_ASSET_AND_COPY_CATALOG
    classifications: FIELD_CLASSIFICATION_REGISTRY
    purposes: PROCESSING_PURPOSE_REGISTRY
    retentionAndHolds: RECORD_LIFECYCLE_AND_HOLD_REGISTRY
    subjectDecisions: CURRENT_DELETION_CORRECTION_LEDGER
    lineage: SOURCE_TO_SINK_DATA_FLOW_GRAPH
    access: IAM_AND_SECRETS_INVENTORY
  preconditions:
    cutoverAccepted: REQUIRED
    reconciliationApproved: REQUIRED
    sourceOfTruthRegistered: REQUIRED
    unknownWritersBlocked: REQUIRED
    rollbackWindowApproved: REQUIRED
    validHoldReviewComplete: REQUIRED
    dataSubjectDecisionReconciliation: REQUIRED
    targetAuthorizationAndClassificationTests: REQUIRED
  discovery:
    include:
      - legacy_tables_views_history_and_partitions
      - database_replicas_and_backups
      - snapshots_extracts_staging_and_spill_files
      - cdc_topics_dlq_retry_and_replay
      - object_versions_previews_and_ocr
      - cache_cdn_search_and_vector_index
      - data_warehouse_exports_and_notebooks
      - logs_apm_incident_and_ci_artifacts
      - vendors_saas_subprocessors_and_ai
      - temporary_credentials_and_network_routes
    unknownCopyAction: RESTRICT_AND_REVIEW
  disposition:
    requireAssetCopyVersionAndOwner: true
    preserveRecordClassRetentionAndValidHolds: true
    prohibitBroadHardDeleteWithoutScopeApproval: true
    requireCopySpecificDecision: true
    preferMinimalAuditMetadataOverRawEvidence: true
    requireCurrentClassificationAndPurposeChecks: true
    requireIdempotentTasksAndStatusReconciliation: true
    requireActualReaderAndWriterDenyTests: true
  rollbackAndRestore:
    keepOnlyApprovedRestrictedRecoveryCopies: true
    requireExactRollbackExpiryOrReviewTrigger: true
    prohibitServingBeforeCurrentDecisionReconciliation: true
    prohibitOldCdcReplayReactivatingDeletedValues: true
    requireIsolatedSyntheticRestoreTest: true
  accessAndSecrets:
    revokeTemporaryServiceAccountsAndTokens: true
    recheckSessionsAndRefreshTokens: true
    restrictLegacyDatabaseAndObjectReaders: true
    closeMigrationNetworkPathsAndWebhooks: true
    reviewKmsKeyScopeAndOldDecryptGrants: true
  thirdParties:
    requireVendorDisposalOrRestrictedRetentionEvidence: true
    includeSubprocessorsAndOptionalAiFeatures: true
    separateAcceptedReportedAndVerifiedOutcomes: true
    doNotClaimPhysicalErasureWithoutAppropriateEvidence: true
  testing:
    useVerifiedSyntheticFixturesByDefault: true
    requireCrossTenantAndOverDeletionNegativeTests: true
    requireNoResurrectionAndStaleWriterTests: true
    requireNoUnapprovedRawFieldInTargetOrExports: true
    requireLogAndArtifactCanaryChecks: true
    requireBackupRestoreCurrentPolicyTests: true
    requirePerCopyEvidenceAndCoverageLimitations: true
  closure:
    requireOwnerApprovalAndEvidenceRefs: true
    allowVerifiedRestrictedRetentionForValidHolds: true
    doNotTreatUnknownCopiesAsDeleted: true
    preserveSourceTargetLineageAndDecisionHistory: true
    reportScopeVersionsAndOutstandingCopies: true
  reOpenTriggers:
    - newly_discovered_copy
    - vendor_subprocessor_or_region_change
    - new_legacy_writer_or_unexpected_cdc_event
    - subject_data_resurrection_on_restore
    - retention_or_hold_policy_change
    - credential_or_key_access_drift
    - audit_evidence_or_classification_gap
~~~

### Chỉ áp chính sách khi có enforcement

Một YAML có requireNoResurrectionAndStaleWriterTests không tự cấm old import. Cần **workflow, IAM, consumer checks, outbox/version fencing và tests được chạy**. Data owner và security cần thấy **actual evidence** trước khi chấp nhận closure.

## 30. Cleanup manifest JSON và bằng chứng per-copy

Một manifest có thể liên kết **cutover, scope, retention/hold, operation và state** cho từng asset, không nhúng raw PII.

~~~json
{
  "cleanupRunRef": "cleanup-run-opaque-35",
  "migrationRunRef": "migration-run-test-2026-11",
  "policyRef": "POST_MIGRATION_DATA_CLEANUP@3.0",
  "sourceRef": "legacy-customer-db",
  "targetRef": "customer-sor-v2",
  "cutoverAcceptanceRef": "cutover-approval-opaque-6",
  "dataInventoryVersionRef": "ASSET_COPY_CATALOG@13",
  "classificationVersionRef": "FIELD_LABELS@6",
  "retentionAndHoldReviewRef": "record-class-review-opaque-12",
  "subjectDecisionLedgerVersion": 25,
  "summary": {
    "knownCopies": 5,
    "verifiedDisposed": 2,
    "retainedRestrictedWithApproval": 1,
    "verifiedAccessDisabled": 1,
    "providerAttestedOnly": 1,
    "unknownCopies": 0
  },
  "perCopy": [
    {
      "copyRef": "legacy-staging-bucket-v3",
      "action": "PURGE_APPROVED_VERSIONS",
      "state": "VERIFIED_DISPOSED_IN_SCOPE",
      "evidenceRef": "object-inventory-probe-opaque-1"
    },
    {
      "copyRef": "old-etl-temp-schema",
      "action": "PURGE_APPROVED_TABLES",
      "state": "VERIFIED_DISPOSED_IN_SCOPE",
      "evidenceRef": "sql-cleanup-probe-opaque-2"
    },
    {
      "copyRef": "legacy-invoice-hold-archive",
      "action": "RETAIN_RESTRICTED",
      "state": "HOLD_APPLIED_AND_ACCESS_VERIFIED",
      "evidenceRef": "hold-and-iam-opaque-3"
    },
    {
      "copyRef": "legacy-service-account",
      "action": "REVOKE",
      "state": "VERIFIED_ACCESS_DISABLED",
      "evidenceRef": "negative-auth-probe-opaque-4"
    },
    {
      "copyRef": "vendor-migration-backup",
      "action": "DISPOSE_OR_RESTRICT_AS_APPROVED",
      "state": "PROVIDER_ATTESTED_WITH_LIMITATIONS",
      "evidenceRef": "provider-letter-opaque-5",
      "limitations": ["NO_DIRECT_PHYSICAL_MEDIA_OBSERVATION"]
    }
  ],
  "overallState": "CLOSED_WITH_EXPLICIT_LIMITATIONS",
  "recordedAt": "2026-11-30T10:00:00Z"
}
~~~

### Các con số phải khớp data model

Manifest minh họa dùng **knownCopies=5** gồm cả một **principal**; trong production nên phân biệt **data copies, credentials, jobs và network routes** thay vì gộp mọi thứ vào cùng copy count. Các nhóm actions trên giúp lập báo cáo, nhưng metric chính phải có grain rõ ràng.

### Đóng có giới hạn

**CLOSED_WITH_EXPLICIT_LIMITATIONS** chỉ hợp lệ nếu governance chấp thuận các outstanding/attested statuses đúng scope; không được diễn giải là tất cả physical bytes đã bị hủy. Nếu có unknown copy có khả năng lộ dữ liệu, cần **REVIEW/CONTAIN** thay vì đóng thủ tục.

## 31. PostgreSQL schema cho cleanup registry, decisions và verification

Schema dưới đây là **mô hình metadata quản trị**. Nó không chứa hồ sơ khách hàng và không tự thực hiện xóa bảng nguồn. Production cần thêm **foreign keys đến registries, immutable audit/event history, row/tenant-level IAM, concurrency/version checks, deletion task leasing** và quy trình phê duyệt riêng.

~~~sql
CREATE SCHEMA IF NOT EXISTS migration_cleanup;

CREATE TABLE migration_cleanup.migration_run (
    run_ref                  text PRIMARY KEY,
    source_asset_ref         text NOT NULL,
    target_asset_ref         text NOT NULL,
    data_inventory_ref       text NOT NULL,
    classification_ref       text NOT NULL,
    cutover_decision_ref     text NOT NULL,
    rollback_policy_ref      text NOT NULL,
    data_owner_ref           text NOT NULL,
    run_state                text NOT NULL,
    accepted_at              timestamptz
);

CREATE TABLE migration_cleanup.cleanup_asset (
    asset_ref                text PRIMARY KEY,
    migration_run_ref        text NOT NULL
        REFERENCES migration_cleanup.migration_run(run_ref),
    asset_type_ref           text NOT NULL,
    source_lineage_ref       text NOT NULL,
    asset_version_ref        text NOT NULL,
    data_category_ref        text NOT NULL,
    effective_label_ref      text NOT NULL,
    record_class_ref         text NOT NULL,
    approved_purpose_ref     text NOT NULL,
    retention_policy_ref     text NOT NULL,
    hold_decision_ref        text,
    owner_ref                text NOT NULL,
    current_state            text NOT NULL,
    last_discovered_at       timestamptz NOT NULL
);

CREATE TABLE migration_cleanup.cleanup_decision (
    decision_ref             text PRIMARY KEY,
    asset_ref                text NOT NULL
        REFERENCES migration_cleanup.cleanup_asset(asset_ref),
    decision_version         bigint NOT NULL,
    disposition_action_ref   text NOT NULL,
    approval_ref             text NOT NULL,
    approval_policy_ref      text NOT NULL,
    rollback_review_ref      text NOT NULL,
    decision_state           text NOT NULL,
    effective_at             timestamptz NOT NULL,
    UNIQUE (asset_ref, decision_version)
);

CREATE TABLE migration_cleanup.cleanup_task (
    task_ref                 text PRIMARY KEY,
    decision_ref             text NOT NULL
        REFERENCES migration_cleanup.cleanup_decision(decision_ref),
    target_ref               text NOT NULL,
    operation_ref            text NOT NULL,
    idempotency_ref          text NOT NULL,
    attempt_count            integer NOT NULL DEFAULT 0,
    task_state               text NOT NULL,
    reason_code              text,
    created_at               timestamptz NOT NULL,
    last_attempt_at          timestamptz,
    completed_at             timestamptz,
    UNIQUE (decision_ref, target_ref, idempotency_ref)
);

CREATE TABLE migration_cleanup.cleanup_verification (
    verification_ref         text PRIMARY KEY,
    task_ref                 text NOT NULL
        REFERENCES migration_cleanup.cleanup_task(task_ref),
    method_ref               text NOT NULL,
    evidence_ref             text NOT NULL,
    assurance_state          text NOT NULL,
    observed_asset_version   text NOT NULL,
    source_policy_version    text NOT NULL,
    verified_at              timestamptz NOT NULL
);

CREATE TABLE migration_cleanup.cleanup_dependency (
    dependency_ref           text PRIMARY KEY,
    migration_run_ref        text NOT NULL
        REFERENCES migration_cleanup.migration_run(run_ref),
    producer_ref             text NOT NULL,
    consumer_ref             text NOT NULL,
    action_ref               text NOT NULL,
    current_access_state     text NOT NULL,
    verified_at              timestamptz
);

CREATE TABLE migration_cleanup.cleanup_exception (
    exception_ref            text PRIMARY KEY,
    asset_ref                text
        REFERENCES migration_cleanup.cleanup_asset(asset_ref),
    exception_type_ref       text NOT NULL,
    authority_ref            text NOT NULL,
    scope_ref                text NOT NULL,
    review_due_at            timestamptz,
    resolution_state         text NOT NULL
);
~~~

### Data model cần có các dimension riêng

Một asset có thể chứa **nhiều data categories/record classes/holds**; ví dụ trên mỗi asset một category/class chỉ để minh họa cấu trúc. Production phải tách **assetField/recordClass** hoặc **bridge tables** và có scoped retention decisions; không dùng bảng mẫu để suy rằng một table chỉ có một loại dữ liệu.

### Tránh lưu dữ liệu nhạy cảm vào registry

Metadata **assetRef/subjectRef** có thể linkable, nên registry phải có controls, nhưng không thêm full email, address, document image, SQL result payload hay access token vào bảng cleanup_task để debug.

## 32. SQL kiểm kê pending assets, missing proofs và live dependencies

Các truy vấn sau **chỉ đọc governance metadata**; chúng là tín hiệu điều tra, không phải proof toàn diện về data deletion.

~~~sql
-- Copy/artifact đang chưa có quyết định disposition hoàn chỉnh.
SELECT
    a.migration_run_ref, a.asset_ref, a.asset_type_ref,
    a.record_class_ref, a.current_state, a.owner_ref
FROM migration_cleanup.cleanup_asset AS a
WHERE a.current_state IN (
    'DISCOVERED', 'UNKNOWN', 'REVIEW_REQUIRED',
    'RETAIN_RESTRICTED', 'PENDING_DISPOSITION'
)
ORDER BY a.migration_run_ref, a.asset_ref;

-- Tasks báo completed nhưng không có verification riêng.
SELECT
    t.task_ref, t.decision_ref, t.target_ref, t.operation_ref
FROM migration_cleanup.cleanup_task AS t
WHERE t.task_state = 'COMPLETED'
  AND NOT EXISTS (
      SELECT 1
      FROM migration_cleanup.cleanup_verification AS v
      WHERE v.task_ref = t.task_ref
  );

-- Legacy dependencies chưa được tắt hoặc chưa kiểm trạng thái.
SELECT
    migration_run_ref, dependency_ref,
    producer_ref, consumer_ref,
    action_ref, current_access_state
FROM migration_cleanup.cleanup_dependency
WHERE current_access_state NOT IN (
    'DISABLED_AND_VERIFIED', 'RESTRICTED_WITH_APPROVAL'
)
   OR verified_at IS NULL;

-- Migration đã cutover nhưng còn assets unknown/pending.
SELECT
    m.run_ref, m.source_asset_ref, m.target_asset_ref,
    COUNT(a.asset_ref) FILTER (
        WHERE a.current_state IN ('UNKNOWN', 'PENDING_DISPOSITION')
    ) AS outstanding_assets
FROM migration_cleanup.migration_run AS m
LEFT JOIN migration_cleanup.cleanup_asset AS a
  ON a.migration_run_ref = m.run_ref
WHERE m.run_state = 'CUTOVER_ACCEPTED'
GROUP BY m.run_ref, m.source_asset_ref, m.target_asset_ref;

-- Exceptions có review còn mở hoặc sắp đến hạn theo business policy.
SELECT
    exception_ref, asset_ref, exception_type_ref,
    scope_ref, resolution_state, review_due_at
FROM migration_cleanup.cleanup_exception
WHERE resolution_state <> 'CLOSED'
ORDER BY review_due_at NULLS FIRST;
~~~

### Khi COUNT = 0 vẫn có thể còn bản sao

Queries chỉ xem những assets **đã nhập vào registry**. Nếu notebook export hoặc SaaS telemetry không có assetRef, kết quả không thể phát hiện. Phải có **independent discovery/diff và coverage denominator**; không dùng 0 outstanding làm chứng nhận all copies destroyed.

## 33. SQL mẫu kiểm tra cleanup theo field mà không xóa quá rộng

Ví dụ dưới đây minh họa **preflight read-only checks** khi contact fields ở legacy dự kiến sẽ được xóa/suppress trong khi invoice thuộc hold được giữ. Giả định parameter là **trusted context**, không lấy tenantRef không kiểm chứng từ user.

~~~sql
-- Đếm những contact fields trong đúng scope cần review.
SELECT
    tenant_ref,
    COUNT(*) AS eligible_contact_rows
FROM legacy_customer_profile
WHERE tenant_ref = :trusted_tenant_ref
  AND record_class_ref = 'CUSTOMER_CONTACT'
  AND lifecycle_state = 'ELIGIBLE_FOR_DISPOSITION'
GROUP BY tenant_ref;

-- Xem số held records phải được exclusion khỏi broad destructive actions.
SELECT
    COUNT(*) AS valid_hold_records
FROM legacy_record_holds
WHERE tenant_ref = :trusted_tenant_ref
  AND hold_state = 'VALID'
  AND subject_scope_ref = :approved_scope_ref;

-- Verify application target fields are minimized after transform.
-- Tránh SELECT * từ bảng hỗn hợp; chỉ chọn approved field paths.
SELECT
    order_ref,
    status,
    updated_at
FROM target_order_status
WHERE tenant_ref = :trusted_tenant_ref
  AND order_ref = :synthetic_test_order_ref;
~~~

### Vì sao không đưa lệnh DELETE FROM trực tiếp?

Một lệnh destructive trên bảng thật phải biết **schema, constraints, triggers, holds, isolation, exact per-row authority và rollback strategy** của môi trường. Tài liệu không thể biết điều đó. Mẫu SQL dừng ở **scope preflight/verification**, còn execution cần **approved migration cleanup service/procedure**, negative tests và per-copy evidence.

### Test over-deletion

Ngoài xác minh eligible contact records không còn được dùng, phải assert **tenant khác và held invoices vẫn nguyên vẹn**, account references cần giữ không bị orphan, và target vẫn đáp ứng approved business workflows.

## 34. Pseudocode: safe cleanup orchestrator và decision gates

Một orchestrator phải **chặn destructive action khi chưa rõ scope/holds/dependencies**; phải **đánh dấu từng copy**, không chỉ commit một boolean migrationClean.

~~~text
function planPostMigrationCleanup(migrationRunRef, actor):
    run = trustedMigrationRegistry.get(migrationRunRef)
    if not trustedAuthorization.canManageCleanup(actor, run):
        return DENY("CLEANUP_ACTION_NOT_AUTHORIZED")

    gates = validateCutoverAndRollbackGates(run)
    if not gates.passed:
        return BLOCK_AND_REVIEW(gates.failedRefs)

    assets = trustedCopyInventory.discoverAndReconcile(run)
    if assets.hasUnknownOwnersOrSensitiveCopies:
        restrictUnknownCopiesAndOpenOwnerFindings(assets)

    for asset in assets:
        classification = trustedClassificationRegistry.current(asset)
        lifecycle = trustedRetentionAndHoldEngine.current(asset)
        subjectDecisions = trustedSubjectDecisionLedger.current(asset)

        if classification.unknown or lifecycle.unknown:
            registerDecision(asset, "RESTRICT_AND_REVIEW")
            continue

        if lifecycle.hasValidHold:
            registerDecision(asset, "RETAIN_RESTRICTED", lifecycle.holdRef)
            continue

        if run.rollbackWindowStillOpen and asset.requiredForRecovery:
            registerDecision(asset, "RESTRICTED_ROLLBACK_COPY", run.rollbackPolicy)
            continue

        if asset.unneededForCurrentApprovedPurpose:
            registerDecision(asset, "PURGE_OR_DISABLE", lifecycle.policyRef)
        else:
            registerDecision(asset, "CONTINUE_CONTROLLED_USE")

    return PLAN_WITH_OWNERS_DECISIONS_AND_EVIDENCE_REQUIREMENTS

function executeAndVerifyCleanup(plan, actor):
    requireApprovedPlanAndExactAssetVersions(plan, actor)
    enforceLegacyWriteAndEgressRestrictions(plan)

    for decision in plan.approvedDecisions:
        if decision.isStaleAgainstCurrentPolicyOrHolds():
            quarantineTaskAndReplan(decision)
            continue
        if decision.action == "RETAIN_RESTRICTED":
            verifyRestrictedAccessAndRecordReviewSchedule(decision)
        else:
            result = runIdempotentScopedAction(decision)
            evidence = verifyWithApprovedMethod(result, decision)
            recordMetadataOnlyEvidence(decision, evidence)

    verifyNoLegacyWritersOrUnexpectedConsumers()
    verifyRestoreWouldApplyCurrentDeletionAndHoldDecisions()
    verifyTenantIsolationAndNoResurrectionWithSyntheticProbes()
    outstanding = discoverNewCopiesAndFindUnverifiedDecisions(plan)
    return reportVerifiedScopeAndOutstandingLimitations(outstanding)
~~~

### Một điểm cần điều chỉnh theo workflow thật

Pseudocode trên ưu tiên hold khi đó là quyết định **đang valid cho đúng scope**. Production phải xét **multi-record-class asset, partial holds, record generation, owner approvals và cross-system races**; không dùng if hold then retain entire database một cách máy móc.

### Không tự cấp quyền từ migrationRunRef

Một actor biết ID của migration không được tự chạy purge. Quyền phải kiểm **operation, asset, environment, tenant, role, approval decision và change window**.

## 35. Java reference model: quyết định cleanup theo hold/rollback/necessity

Để tách **logic quyết định** khỏi thao tác hủy thật, có thể viết pure function. Ví dụ dưới đây sử dụng Java 17 và input đã được **trusted governance services** cung cấp. Nó không trực tiếp kết nối database, vendor hoặc KMS.

~~~java
package com.example.dataprotection.migration;

import java.util.Objects;

enum CleanupAction {
    PURGE_ELIGIBLE,
    RETAIN_RESTRICTED_HOLD,
    RETAIN_RESTRICTED_ROLLBACK,
    CONTINUE_APPROVED_USE,
    RESTRICT_AND_REVIEW
}

record CleanupContext(
    String assetRef,
    String migrationRunRef,
    long decisionVersion,
    boolean classificationVerified,
    boolean lifecyclePolicyVerified,
    boolean validHoldInScope,
    boolean requiredForApprovedRollback,
    boolean rollbackWindowOpen,
    boolean neededForCurrentApprovedPurpose
) {
    CleanupContext {
        Objects.requireNonNull(assetRef);
        Objects.requireNonNull(migrationRunRef);
    }
}

record CleanupDecision(
    String assetRef,
    CleanupAction action,
    long decisionVersion
) {}

final class PostMigrationCleanupPolicy {
    private PostMigrationCleanupPolicy() {}

    static CleanupDecision decide(CleanupContext input) {
        Objects.requireNonNull(input);
        CleanupAction action;
        if (input.decisionVersion() <= 0
            || !input.classificationVerified()
            || !input.lifecyclePolicyVerified()) {
            action = CleanupAction.RESTRICT_AND_REVIEW;
        } else if (input.validHoldInScope()) {
            action = CleanupAction.RETAIN_RESTRICTED_HOLD;
        } else if (input.requiredForApprovedRollback()
                   && input.rollbackWindowOpen()) {
            action = CleanupAction.RETAIN_RESTRICTED_ROLLBACK;
        } else if (input.neededForCurrentApprovedPurpose()) {
            action = CleanupAction.CONTINUE_APPROVED_USE;
        } else {
            action = CleanupAction.PURGE_ELIGIBLE;
        }
        return new CleanupDecision(
            input.assetRef(), action, input.decisionVersion()
        );
    }
}
~~~

### Giới hạn của model

Model nhận **asset-level booleans** và không thể mô tả **partial hold trong một database**, record-class-specific expiry, source-to-sink ownership hoặc backup key hierarchy. Production cần **per-field/record-class decomposition hoặc scoped decisions**; không bao giờ gọi action PURGE_ELIGIBLE chỉ dựa trên boolean từ client.

### Vì sao fallback là RESTRICT_AND_REVIEW?

Nếu classification/lifecycle hoặc decision version không rõ, xóa ngay có thể phá hold; giữ và chia sẻ rộng có thể vi phạm privacy. **Restrict để review** là trạng thái trung gian được quản trị, không phải giữ raw data vô hạn.

## 36. JUnit 5: negative tests không xóa nhầm

Các tests minh họa logic ở mục 35; **chưa được thực thi trong repository** và không phải proof về backup/vendor disposal.

~~~java
package com.example.dataprotection.migration;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class PostMigrationCleanupPolicyTest {
    private static CleanupContext fixture(
        boolean verified,
        boolean hold,
        boolean rollback,
        boolean needed
    ) {
        return new CleanupContext(
            "synthetic-asset-opaque-1",
            "synthetic-migration-run-1",
            3,
            verified, verified,
            hold, rollback, rollback, needed
        );
    }

    @Test
    void noPurposeNoHoldNoRollbackIsEligibleToPurge() {
        CleanupDecision result = PostMigrationCleanupPolicy.decide(
            fixture(true, false, false, false)
        );
        assertEquals(CleanupAction.PURGE_ELIGIBLE, result.action());
    }

    @Test
    void validHoldPreventsAssetPurge() {
        CleanupDecision result = PostMigrationCleanupPolicy.decide(
            fixture(true, true, false, false)
        );
        assertEquals(
            CleanupAction.RETAIN_RESTRICTED_HOLD, result.action()
        );
    }

    @Test
    void authorizedRollbackCopyRemainsRestricted() {
        CleanupDecision result = PostMigrationCleanupPolicy.decide(
            fixture(true, false, true, false)
        );
        assertEquals(
            CleanupAction.RETAIN_RESTRICTED_ROLLBACK, result.action()
        );
    }

    @Test
    void currentApprovedUseIsNotDestroyed() {
        CleanupDecision result = PostMigrationCleanupPolicy.decide(
            fixture(true, false, false, true)
        );
        assertEquals(
            CleanupAction.CONTINUE_APPROVED_USE, result.action()
        );
    }

    @Test
    void unverifiedClassificationFailsSafely() {
        CleanupDecision result = PostMigrationCleanupPolicy.decide(
            fixture(false, false, false, false)
        );
        assertEquals(
            CleanupAction.RESTRICT_AND_REVIEW, result.action()
        );
    }
}
~~~

### Cần test thêm ở integration layer

- Actor A không có quyền purge tài nguyên của tenant B.
- Rollback window đã hết nhưng **hold vẫn còn**: không xóa held records.
- Một database chứa nhiều record classes: chỉ xử lý **eligible subset**.
- Legacy writer xuất hiện lại sau cutover: deny/quarantine.
- Event v2 đến sau deletion v5: **no-resurrection**.
- Vendor API trả accepted nhưng chưa completed: không đóng task.
- Backup restore không được phục vụ data đã bị restricted nếu chưa reconcile.

### Mục đích unit tests

Chúng xác minh **state logic cục bộ**, không có container, dữ liệu thật hay cloud permissions. Test integration mới xác minh **actual SQL/action/recipient/evidence**.

## 37. CI/CD gate và staged execution plan

Cleanup có thể destructive, nên tách **planning** khỏi **execution**. CI kiểm schema/contracts và synthetic scenarios, còn production action chỉ chạy khi có **đúng approved plan và change window**.

~~~mermaid
flowchart TD
    A["Cutover accepted + data inventory diff"] --> B["Discover copies, rights, jobs and vendors"]
    B --> C["Classify purpose, retention, holds and rollback"]
    C --> D{"Unknown asset/owner or critical gate failed?"}
    D -->|Yes| Q["Restrict and open review finding"]
    D -->|No| E["Generate scoped cleanup manifest"]
    E --> F["Dry-run dependency and per-class impact"]
    F --> G["Independent approval for destructive operations"]
    G --> H["Revoke legacy write/egress paths"]
    H --> I["Execute idempotent per-copy actions"]
    I --> J["Verify data, IAM, replay, restore and vendor evidence"]
    J --> K{"Coverage and exceptions acceptable?"}
    K -->|No| Q
    K -->|Yes| L["Close with explicit scope and limitations"]
    L --> M["Continuous discovery and drift alerts"]
    M -->|New copy or writer| B
    Q --> N["Fix gap or obtain scoped decision"]
    N --> C
~~~

### Safety và liveness riêng

**Safety:** trong thời gian cleanup pending, data không được phục vụ ngoài current policy; over-deletion phải bị chặn. **Liveness:** những copies eligible cuối cùng được disposition hoặc có exception/owner/status minh bạch. Không coi liveness chậm là lý do fail-open sensitive egress.

### Dry run không thay verification

Dry run tạo **planned targets/expected impact**, không chứng minh cleanup đã chạy. Khi execution, so actual **asset/version/affected count/evidence** với plan; drift bất ngờ phải **stop/re-review**, không tiếp tục purge dựa trên target wildcard cũ.

## 38. Ma trận kiểm thử end-to-end hậu migration

| Kịch bản | Expected |
| --- | --- |
| Target schema chứa field mới không có classification | RESTRICT/REVIEW; không tự public. |
| Cutover chưa được owner chấp nhận | Không drop legacy DB hoặc backup. |
| Target chỉ khớp row count nhưng thiếu relationships | Reconciliation FAIL; cleanup blocked. |
| Source còn một unknown writer | Fence/restrict, dependency finding. |
| Legacy endpoint vẫn trả raw contact | Deny/decommission/control path. |
| Dual-write cũ tiếp tục ghi email sau cutover | No-resurrection gate detects/fails. |
| Target chuyển contactEmail sang nested JSON | Field label and minimization test. |
| JOIN migration tạo tenant mixing | Cross-tenant negative test DENY. |
| Staging temp CSV chứa identity document refs | Sensitive copy label; restricted purge plan. |
| Object key đã delete nhưng versions còn | Per-version lifecycle/evidence. |
| Multipart orphaned uploads | Stale parts cleanup within approved policy. |
| Staging table chứa invoice có valid hold | Không broad DROP, segregate held records. |
| Analytics raw table giữ fields không cần | Purpose review; minimize/restrict before closure. |
| BI aggregate có group size 1 | Inference review, không auto anonymous. |
| Legacy CDC continues on topic | Producer disabled, topic/copy lifecycle measured. |
| Old UPDATE replay after target deletion | Reject stale data reactivation. |
| DLQ chứa raw before-image | Restricted copy + retention/disposal decision. |
| Retry consumer uses legacy credentials | Revoke + negative auth test. |
| Redis key còn raw customer contact | Invalidate and no stale refill. |
| CDN caches target response for wrong tenant | Tenant-aware negative test. |
| Search index còn old document/preview | Query and object-version probes. |
| Vector chunks derive from deleted ticket | ACL-aware retrieval invalidation. |
| AI summary logs raw support content | Provider/feature/copy lifecycle review. |
| QA clone production còn mở access | Restrict/remove; synthetic replacement. |
| CI logs contain connection password | Secret revoke/rotate and log cleanup. |
| Migration service token still active | Revoke and assert denied grant. |
| OAuth refresh token valid after cutover | Revoke actual token session, not config-only. |
| Vendor API says 202 accepted deletion | Task PENDING, not verified complete. |
| Vendor backup only attested | Explicit assurance limitation. |
| Cloud bucket in unapproved region | Contain region/recipient issue. |
| Old KMS key shared with held records | No unilateral crypto-shred. |
| Target re-keyed but raw CSV plaintext remains | Alternate plaintext copy finding. |
| Backup from before subject deletion restored | Apply current decision before serving. |
| PITR WAL contains historical PII | Controlled retention and restore test, not “deleted all”. |
| Rollback window valid and approved | Restricted recovery copy, timed review. |
| Rollback expired and no other obligation | Eligible purge with scoped approval. |
| Valid hold newly applied during task | Replan/pause based current decision. |
| Subject correction happens during dual-read | Target and indexes reflect approved latest value. |
| Deleted customerRef reused for new generation | Old cleanup event not delete new record. |
| Shared CI report retains synthetic token | Check effective capability and revoke if needed. |
| DNS old endpoint routes to stale database | Safe deny/redirect, no fallback. |
| Cron job restarts old ETL | Job/credential/network gate prevents publish. |
| Source-of-record registry still points legacy | Metadata drift detected, no closure. |
| Data map omits APM logging vendor | Unknown copy discovery opens finding. |
| Copy removed but audit proof stores raw payload | Evidence minimization failure. |
| Migration team deletes valid invoice | Over-deletion test FAIL, incident/recovery review. |
| Another tenant's data changed by cleanup | Cross-tenant containment and negative assertion. |
| One source table used by unregistered consumer | Dependency inventory incomplete; no destructive action. |
| Vendor export downloaded externally | No physical deletion claim outside control; follow-up. |
| Provider says storage expires eventually | Retention/attestation state, not verified purge. |
| Exception record closed while tokens active | Closure validation FAIL. |
| Migration pipeline runs new version after closure | Continuous drift reopens cleanup. |
| Data retention trigger incorrectly reset at migration | Timeline audit; no arbitrary reset. |
| Legacy copy labeled PUBLIC due metadata loss | Effective source content label preserved/reviewed. |
| Registry unavailable during cleanup | Safe restricted fallback and no broad deletion. |
| Source deleted but target missing critical fields | Cutover/reconciliation issue; targeted recovery under policy. |

### Mức test

**Unit** kiểm decision mapping/holds, **integration** kiểm SQL/queues/object store/credentials, **E2E** kiểm serving/exports/tenant scope, **restore** kiểm historical data gating, **governance** kiểm owner/evidence/copy completeness. Dùng **synthetic data**, không đưa production PII vào shared test logs.

## 39. Metrics/KRI để theo dõi cleanup thật sự hoàn thành

Chỉ số **“100% tasks completed”** không đủ nếu có bản sao chưa discover hoặc một task ghi success nhưng old API vẫn đọc được dữ liệu.

| Metric | Đơn vị/ý nghĩa | Điều cần điều tra |
| --- | --- | --- |
| **Discovered assets/copies** | Count per migrationRun/assetType | Inventory chưa bao phủ tất cả sinks. |
| **Unknown owner/lineage count** | Unassigned copies | Bản sao orphan, không thể approved disposal. |
| **Approved disposition coverage** | Copies có current decision per scope | Missing retention/hold decision. |
| **Verified disposed copies** | Copies được chứng minh xử lý theo method | Không đồng nhất accepted với verified. |
| **Retained restricted with valid hold** | Number theo record class | Hold scope và review overdue. |
| **Rollback-restricted copies** | Copies còn trong approved recovery window | Expiry/review gating, IAM restrictions. |
| **Vendor-attested-only copies** | Assurance evidence chưa direct observed | Scope/backups/subprocessors limitations. |
| **Pending cleanup tasks** | Jobs chưa complete hoặc indeterminate | Retries, connector failures. |
| **Overdue disposition** | Copies quá due policy | Retention exposure và owners. |
| **Active legacy writers** | Writers còn gửi dữ liệu | Resurrection/bypass risk. |
| **Legacy readers/grants** | Effective IAM privileges còn mở | Unauthorized data access. |
| **Unexpected egress destinations** | Observed flows not in inventory | Shadow services, logs, SaaS, AI. |
| **Legacy replay attempts** | Old updates blocked/reconciled | Missing version fencing. |
| **Restore suppression pass** | Recovery paths không serve old restricted records | Backup/DR drift. |
| **Raw PII canary in logs/CI** | Forbidden test values in sinks | Logging/telemetry failure. |
| **Target excess field count** | Fields thiếu approved purpose/necessity | Data minimization remediation. |
| **Cross-tenant negative test pass** | Data isolation sau cleanup | Incorrect mappings/permissions. |
| **Migration-specific credentials revoked** | Secrets/roles disabled & tested | Stale tokens and active sessions. |
| **Evidence quality by tier** | Verified/observed/attested/unknown | False completion reporting. |
| **Source-of-truth mapping drift** | Old domain ownership still active | Backfill/consumer confusion. |

### Denominator phải phản ánh inventory

Nếu báo **5/5 copies xử lý** nhưng khám phá thêm 3 unknown exports, tỷ lệ chỉ phản ánh 5 copies được biết. Dashboard cần hiển thị **known, newly discovered, unknown, excluded with approved reason và verification coverage**, không gọi đó là compliance 100%.

### Không làm lộ dữ liệu trong metrics

Dùng **assetRef, copyRef, serviceRef, labelRef, recordClassRef, reasonCode**, không gắn email, identity document, passwords vào metric labels. Nếu tenantRef có thể liên kết, dashboard cần quyền và aggregation phù hợp.

## 40. Runbook vận hành: từ cutover accepted tới closure

Một runbook làm rõ **thứ tự an toàn** để operator không hủy thứ vẫn cần. Mỗi bước sinh **evidence hoặc finding**, không chỉ là checkbox không kiểm chứng.

### Giai đoạn A – Chuẩn bị

1. **Chốt acceptance:** cutover owner xác nhận functional correctness, schema mapping và target security.
2. **Khóa inventory version:** liệt kê source, target, staging, copies, credentials, jobs, vendor recipients.
3. **Đọc current lifecycle:** purpose, record class, retention trigger, valid hold, deletion/correction decision.
4. **Đánh giá rollback:** xác định approved recovery horizon, isolated restore procedure, who can authorize.
5. **Review impact:** preflight row/field/copy counts và consumers, đặc biệt held records/mixed tenants.

### Giai đoạn B – Giảm rủi ro trước destructive action

6. **Fence old writers** và cấm old CDC/backfill tự republish.
7. **Thu hẹp legacy read/export**, service accounts, OAuth tokens, KMS grants, egress.
8. **Đóng verbose logging**, giảm raw payload collection trong gateway/APM/CI.
9. **Quarantine unknown assets** có thể chứa dữ liệu nhạy cảm; mở owner finding.
10. **Kiểm target**: authorized read/write, no cross-tenant exposure, approved fields only.

### Giai đoạn C – Thực thi theo manifest

11. **Generate per-copy disposition tasks** có idempotency/version/owner và expected evidence.
12. **Tiến hành theo canary/sample subset** nếu action hỗ trợ và risk/approval phù hợp.
13. **Thực thi scoped purge/disable/revoke**; không wildcard unknown prefix/table.
14. **Ghi receipts và actual impact**; sai khác với preflight thì stop/re-evaluate.
15. **Xử lý valid hold/backup** bằng restricted retention và review trigger.

### Giai đoạn D – Xác minh và đóng

16. **Verify actual access/content state**, negative actor/tenant và old API routes.
17. **Run no-resurrection/replay tests**, target correct after correction/deletion.
18. **Test isolated restore** qua current decision ledger, không dùng production webhooks.
19. **Đối soát vendor/copy evidence**, không biến attested thành physical proof.
20. **Publish scoped closure report**, assign outstanding exceptions, continuous drift monitoring.

### Tình huống khẩn cấp

Nếu phát hiện **exposure** hoặc old writer hồi sinh data đã xóa, ưu tiên **contain egress và incident triage**. Nếu phát hiện **over-deletion**, dừng job, giữ bằng chứng metadata và đánh giá recovery theo current legal/retention decisions; không restore toàn DB một cách mù quáng.

## 41. Fault injection và khả năng phục hồi sau lỗi cleanup

Cleanup chạy giữa nhiều stores; failure giữa chừng là điều có thể xảy ra. Test nên dùng **synthetic fault injection** để phân biệt **safe partial progress** với việc dữ liệu bị mở lại.

| Lỗi mô phỏng | Expected |
| --- | --- |
| **DB transaction rollback** | Task không báo verified; current access restriction vẫn an toàn. |
| **Vendor DELETE timeout** | INDETERMINATE; query status hoặc idempotent retry. |
| **Object version purge partial** | Unhandled versions được ghi pending/restricted. |
| **KMS unavailable** | Không xóa shared key mù quáng hoặc skip proof. |
| **Registry outage** | Không drop unknown record classes/holds; restricted fallback. |
| **Old CDC producer restarts** | Fencing/credentials ngăn republish. |
| **DLQ replay after cleanup** | Old data không được serve lại trên target. |
| **Redis stale fill race** | Old contact không repopulate accessible cache. |
| **Snapshot restored to QA** | Quarantined network; current deletion/hold ledger applied. |
| **New vendor AI feature enabled** | Reopen scope/recipient review; no implicit approval. |
| **Concurrent subject correction** | Latest authorized data wins, no stale overwrite. |
| **Decision/hold changes during purge** | Stop/recheck/version lock and scoped remediation. |

### Safety và liveness riêng

**Safety**: không bị over-delete hoặc unauthorized serve trong lúc job retry. **Liveness**: eligible copies cuối cùng có thể được disposition hay escalate với owner. Một job chậm không cho phép **temporary external egress bypass**, và một job reported completed chưa chứng minh downstream đã được dọn.

### Data quality của evidence

Failure làm mất response không có nghĩa action không xảy ra. Nếu external delete API timeout, ghi **UNKNOWN/INDETERMINATE** và kiểm status trước retry để tránh xử lý sai đối tượng. Không dùng raw data dumps làm cơ chế reconcile.

## 42. Báo cáo hoàn tất: claim-to-evidence mapping

Báo cáo nên phân biệt những **claims có thể trực tiếp test** với **provider attestation** và **unobservable external copies**.

| Claim | Bằng chứng chấp nhận | Cách diễn đạt |
| --- | --- | --- |
| **Legacy write disabled** | Identity/service/connector negative tests | Writers đã chặn ở các paths được kiểm. |
| **Staging removed** | Object version inventory + authorized read probes | Verified scope của bucket/prefix/versions. |
| **QA clone disposed** | Environment/volume deletion receipts and access tests | Verified in controlled QA scope. |
| **Old token revoked** | Auth token/refresh/session deny tests | Principal cannot perform tested operations. |
| **Target field minimization** | Exact serializer/API/warehouse query tests | Approved fieldset under tested actor/purpose. |
| **No old-data resurrection** | Old CDC and isolated restore replay tests | No-resurrection verified on tested paths. |
| **Valid hold retained** | Hold decision + restricted IAM tests | Restricted archive, not general-purpose use. |
| **Vendor processed data disposition** | API result/provider attestation, scope | Vendor-reported/attested with limitations. |
| **All physical copies destroyed** | Only with relevant complete evidence | Không tuyên bố khi unknown/third-party/backup gaps. |

### Closure states nên rõ ràng

**CLOSED_VERIFIED_IN_SCOPE, CLOSED_WITH_APPROVED_RESTRICTED_RETENTION, CLOSED_WITH_ATTESTED_LIMITATIONS, PARTIALLY_VERIFIED, BLOCKED_BY_CRITICAL_UNKNOWN, FAILED_REQUIRES_REMEDIATION**. Trạng thái CLOSED không nên che **outstanding liability** hoặc tự cho rằng privacy/legal compliance trên mọi jurisdiction.

### Version và thời gian

Ghi **migrationRunRef, as-of, source/target schema versions, data inventory version, policy/label versions, current subject-decision ledger version, tested environments, vendor assurance period**. Một PASS ở connector v2 không chứng minh v3 mới mở telemetry đã sạch.

## 43. Bài tập tình huống: chuyển CRM sang SaaS nhưng dữ liệu cũ chưa được dọn

Một doanh nghiệp chuyển **CRM tự quản** sang **support SaaS** và phân tích customer interactions ở **warehouse**. Hệ thống cũ dùng **Spring Boot + PostgreSQL**, với CDC qua Kafka. Nhóm migration đã chuyển cutover traffic sang SaaS, xác minh cơ bản các tính năng đọc/cập nhật ticket nhưng chưa lập cleanup manifest.

### Inventory nguồn và nhu cầu target

~~~text
Legacy CRM:
  customer_profile:
    tenantRef
    customerRef
    contactEmail
    contactPhone
    birthDate
    identityDocumentRef
    marketingPreferences

  support_ticket:
    tenantRef
    ticketRef
    customerRef
    message
    attachmentRefs
    assignedAgentRef

  invoice:
    tenantRef
    invoiceRef
    customerRef
    financialEvidence

Approved target support SaaS fields:
  ticketRef, topic, status, restricted contact relay,
  assigned team and approved minimal excerpt

Separate warehouse approved output:
  dayBucket, regionBucket, approved ticket counts
  no raw contact/identity documents

Retention and hold facts:
  expired marketing contact is eligible for deletion
  invoice evidence for a specific case has valid scoped hold
  temporary migration recovery copy has approved rollback review window
  other raw legacy exports have no approved ongoing purpose
~~~

### Tác vụ migration đã thực hiện

~~~text
M1: full extraction of customer_profile and support_ticket to CSV
M2: transform fields into SaaS connector payloads
M3: CDC backfill source -> Kafka -> SaaS
M4: support SaaS is now serving agents
M5: warehouse receives daily aggregates
M6: temporary migration VM / operator credentials remain
M7: nightly backups from legacy database still run
M8: QA snapshot and HTTP capture were used for testing
M9: vendor migration partner retained diagnostic package
~~~

### Các phát hiện trong ngày review

1. **Data minimization:** target SaaS raw import vẫn chứa **birthDate** và **identityDocumentRef** mặc dù không có use case hỗ trợ được duyệt.
2. **Staging:** bucket tên **crm-migration-tmp** chứa CSV full profile, object versions và failed-records archive; chưa có expiry enforcement.
3. **Legacy database:** application traffic đã đổi nhưng user **legacy_read_all** và hai support scripts vẫn truy cập.
4. **CDC:** một connector cũ tiếp tục đẩy **full before/after images** vào Kafka topic; DLQ giữ raw ticket messages.
5. **Logs:** migration VM log ghi **SQL bind values**, CI artifact có screenshot real ticket, APM SaaS nhận raw HTTP body.
6. **Backups:** business yêu cầu khả năng rollback còn hợp lệ trong một window được phê duyệt; backup ngoài window và read replicas chưa được review.
7. **Hold:** một nhóm invoice đang valid hold; nhóm platform đề xuất DROP legacy database để tiết kiệm chi phí.
8. **Subject deletion:** subject A đã có **approved contact deletion decision version 7**, nhưng snapshot trước đó còn old email; old CDC job có thể import trở lại.
9. **Vendor:** migration partner báo “all files deleted” nhưng chỉ có email không chỉ rõ service/buckets/subprocessors; SaaS AI support summary feature mới được bật.
10. **Keys:** migration KMS key dùng chung với archive chứa invoice đang hold; token vendor chưa được revoke.
11. **Target labels:** một nested JSON path chứa phone và birthDate chưa nằm trong field classification registry.
12. **QA:** test restore có network access tới production webhook, dù fixture chứa real contact sample.
13. **Catalog:** source-of-record register vẫn gắn legacy as primary; analytics notebook vẫn query old table.
14. **Manager report:** dashboard hiển thị “Migration completed 100%, old assets removed” vì tất cả application health checks đều xanh.

### Nhiệm vụ dành cho người học

1. Vẽ **source-to-sink data-flow graph** bao gồm staging/CDC/backup/logs/QA/vendor/AI/copies.
2. Phân biệt **cutover accepted, rollback retained, cleanup in progress và decommission verified**.
3. Tạo **copy inventory** ghi data category, record class, owner, classification, purpose, hold, current state và expected action.
4. Xác định dữ liệu **birthDate/identityDocumentRef** tại target có đáp ứng minimization không; đề xuất sửa fieldset và downstream copies.
5. Đề xuất **điều kiện trước khi xóa legacy DB** và cách xử lý invoice under hold.
6. Viết **IAM/network cleanup** cho legacy_read_all, support scripts, vendor tokens và debug endpoints.
7. Thiết kế **CDC/replay no-resurrection test** cho subject A decision version 7.
8. Chỉ ra **bucket object versions, multipart uploads, DLQ và QA clone** phải xử lý như thế nào.
9. Phân loại **legacy backup** còn trong rollback window và backup ngoài window; không chọn expiry tùy ý.
10. Đánh giá **KMS key dùng chung** và lý do không nên xóa key ngay.
11. Xác định vendor evidence thiếu gì để chấp nhận disposition, đặc biệt SaaS AI feature mới.
12. Thiết kế kiểm **OCR/preview/AI summaries** nếu ticket attachments có thông tin identity.
13. Thay **CI screenshot thật và QA restore side effects** bằng test fixtures an toàn.
14. Viết **SQL metadata queries** để tìm missing proofs/live dependencies và các test negative tenant.
15. Thiết kế per-copy **cleanup manifest JSON**, status/evidence/limits.
16. Xác định **sự cố thực tế** nào cần incident/privacy assessment thay vì xử lý như cleanup thường.
17. Đề xuất **metrics** và báo cáo không tuyên bố mọi physical copies đã xóa khi vendor chưa xác minh.
18. Xác định event-driven **reopen triggers** nếu vendor mở subprocessor mới hoặc old CDC producer khởi động lại.

## 44. Hướng giải tham khảo cho tình huống

### Bước 1 – Không chấp nhận dashboard 100% làm closure proof

Application health checks chỉ chứng minh **target hoạt động theo paths được kiểm**. Báo cáo cần tách **cutover accepted** khỏi **data copy cleanup, access revocation, lifecycle reconciliation và vendor evidence**. Trạng thái hiện tại hợp lý là **CLEANUP_IN_PROGRESS / BLOCKED_BY_CRITICAL_GAPS** cho các assets liên quan.

### Bước 2 – Khôi phục đúng data map và source-of-record ownership

Cập nhật **source-of-record registry** cho domain đã chuyển, ghi **effective cutover version**, consumer dependencies, legacy write prohibition. Lập **copy graph** gồm legacy DB/replica/WAL, bucket/versions, failed rows, Kafka+DLQ, warehouse/notebooks, SaaS/core AI, migration partner artifacts, logs/APM, CI screenshot, QA snapshot và target cache/index.

### Bước 3 – Giảm data target dư thừa trước khi đóng migration

**birthDate** và **identityDocumentRef** không có approved support purpose. Review target source and derived copies; **ngừng ingest/expose fields**, remediate stored copies theo current retention/hold policy, bảo đảm ticket API/AI model tool không nhận raw data ngoài scope. Gắn label cho nested JSON phone/birthDate, test **actual output paths**. Việc data đã được migrate không hợp thức hóa purpose mới.

### Bước 4 – Đóng writers và thu hẹp quyền

Fence source CDC connector, disable support scripts, revoke legacy_read_all nếu không còn purpose, rotate/revoke vendor token, review sessions/OAuth refresh, KMS grants, network routes và source DB reader/export permissions. Có thể duy trì **break-glass restricted rollback principal** theo approved window, nhưng không giữ permanent broad IAM.

### Bước 5 – Staging và logging phải xử lý theo từng copy

Bucket chứa full CSV, object versions, archive failed rows phải có **copyRefs/data categories/approved disposition**; không xóa một prefix mù quáng nếu lẫn valid hold. Ngừng SQL bind logging và raw HTTP tracing, điều tra APM/vendor logs theo retention policy, xóa hoặc cô lập eligible old artifacts. CI screenshot chứa real ticket cần **data exposure assessment** và thay bằng **synthetic screenshot**; không dán ảnh thật vào change ticket.

### Bước 6 – Không DROP cả legacy database vì invoice hold

Invoice under valid hold được **giữ restricted** hoặc chuyển sang governed archive với chain-of-custody/ACL/label/retention phù hợp. Các contact rows eligible được disposition theo quyết định và mục đích riêng. Chỉ sau segregation, review các record classes khác và rollback posture mới có thể hủy phần asset legacy không còn cần.

### Bước 7 – Rollback và KMS

Giữ **tối thiểu recovery copies** trong approved window với restricted access/expiry, không lưu full DB ở nhiều QA/vendor nơi ngoài scope. Key dùng chung với invoice archive không thể bị hủy để xóa một tập contact riêng; cần **key/data dependency mapping, re-encryption/segregation** nếu muốn crypto-erasure scoped. Trong thời gian phục hồi, source snapshots phải **reconcile deletion/correction decision version 7** trước khi serve.

### Bước 8 – No-resurrection và restore tests

Seed synthetic subject A ở legacy, migrate, áp decision D(v7) xóa contact ở target, replay old CDC UPDATE và thử restore snapshot vào isolated QA. Verify **không API/search/warehouse/SaaS/AI nào phục vụ old contact ngoài valid scope**, còn invoice held đúng restricted. QA restore không có credentials hoặc network route tới production webhook; audit metadata-only.

### Bước 9 – Vendor và AI

Yêu cầu migration partner cung cấp **deletion scope, asset/service/feature, subcontractors, backup retention/disposition, timestamps, responsible owner, exceptions/limitations và attestation**. Nếu chỉ có email chung, ghi **PROVIDER_ATTESTED_WITH_LIMITATIONS / INCOMPLETE_SCOPE**, không ALL_COPIES_DELETED. SaaS AI summary feature mới cần **independent recipient/purpose/data flow review**, chặn raw sensitive input nếu chưa approved.

### Bước 10 – Xác minh tài nguyên cũ thực sự không hoạt động

Kiểm old UI/API/DNS, scheduled jobs, CDC producer, warehouse notebook và tokens bằng **negative calls/config observation**. Nếu notebook còn query legacy hoặc script có quyền read-all, dependency vẫn active; chưa decommission. Cập nhật catalog/schema registry và chuyển audit history sang governed metadata store.

### Bước 11 – Kết luận per-copy

| Asset | Target state | Evidence |
| --- | --- | --- |
| Target SaaS excess fields | MINIMIZED_AND_VERIFIED | Actual API/connector/AI fieldset test. |
| Legacy source contact eligible | DISPOSED_IN_SCOPE | Record-class decision + SQL/access probes. |
| Invoice hold records | RETAIN_RESTRICTED | Hold approval, archive integrity and IAM. |
| Staging bucket and versions | VERIFIED_DISPOSED | Object inventory + permissions/content probes. |
| Kafka old producer/replay | DISABLED_AND_NO_RESURRECTION | Negative writer test + D(v7) replay. |
| Old tokens/scripts | REVOKED_AND_VERIFIED | Auth rejection, scheduler/integration state. |
| Debug logs/APM/CI screenshot | CLEANED_OR_RESTRICTED_WITH_FINDINGS | Sink scan, retention/incident decisions. |
| Rollback backup in window | RESTRICTED_RECOVERY | Window approval, restore reconciliation test. |
| Vendor backup/saaS AI | ATTESTED_OR_PENDING | Specific provider evidence/limitations. |
| QA clone | DISPOSED_OR_RESTRICTED_TEST_ASSET | Synthetic fixture/volume/network test. |
| Catalog and lineage | CURRENT_WITH_HISTORY | Authoritative source/version and closed edges. |

### Bước 12 – Final owner review và ongoing monitoring

Chỉ cho **CLOSED_VERIFIED_IN_SCOPE** những assets có required gates và evidence đạt; giữ **PARTIALLY_VERIFIED, PROVIDER_ATTESTED hoặc HOLD_APPLIED** khi đúng thực trạng. Owner chấp nhận limitations nếu policy cho phép, không che unknown sensitive copies. Bật monitoring cho **old writer/CDC reactivation, new vendor subprocessor, stale privileges, restored old data và new untracked artifacts**.

**Ý nghĩa bài tập:** một migration chỉ đạt mục tiêu bảo vệ dữ liệu khi **data target đủ và tối thiểu, những nơi khác đã được xử lý theo purpose/record class, không tạo quyền mới ngoài scope, không hủy nhầm valid hold và không hồi sinh data đã restricted**.

## 45. Anti-pattern và sai lầm phổ biến

| Anti-pattern | Vì sao nguy hiểm hoặc chưa đủ | Cách cải thiện |
| --- | --- | --- |
| Application traffic đã cutover nên cleanup xong | Staging/backups/tokens/vendor vẫn còn | Per-copy/permission lifecycle manifest. |
| Tắt legacy VM coi như xóa dữ liệu | Disk/snapshots/backups còn readable | Asset/version disposition evidence. |
| DROP DATABASE ngay khi smoke tests PASS | Có hold, missing consumer hoặc rollback need | Record-class/hold/recovery gates. |
| Đếm row bằng nhau là chứng minh migration đúng | Có thể sai mapping/owner/semantic links | Keyed reconciliation và user journeys. |
| Copy mọi fields “để an toàn” | Nở dữ liệu/purpose/recipient không cần | Source-side field necessity/allowlist. |
| Target field không có label thì PUBLIC | Schema drift/unknown không làm content ít nhạy | RESTRICT_AND_REVIEW, stable fieldRef. |
| Mask email thì mọi derived outputs anonymous | Token/hash/linkability vẫn có | Residual risk + independent review. |
| JSON blob không cần classification | Nested PII bị bỏ qua | JSON path/content scanning. |
| Old write path vẫn hoạt động để rollback dễ | Có thể hồi sinh deleted data | Fence writes, isolated approved recovery. |
| Reimport source snapshot sau subject deletion | Old value quay về target | Current decision reconciliation. |
| Kafka tombstone nghĩa mọi history biến mất | DLQ/before-image/replay còn bytes | Broker copy lifecycle and consumer tests. |
| CDC connector dừng nhưng topic mở cho mọi consumer | Existing sensitive payloads vẫn accessible | Topic ACL/retention/disposition. |
| Truncate staging schema với mixed record classes | Có thể xóa held records | Scoped decomposition and approvals. |
| Folder tmp tự xóa sau job | Có thể có object versions/spills | TTL enforcement + actual scan. |
| Xóa current S3 object là không còn bytes | Versioned/replicated backups còn | Version-aware inventory/provider evidence. |
| Không kiểm multipart uploads | Raw incomplete parts còn | Provider-specific abort/disposition. |
| Logs chỉ là technical data | Request/SQL binds có PII/secrets | Content-based classification and minimization. |
| Giữ debug forever cho troubleshooting | Tích lũy raw copies ngoài purpose | Approved restricted evidence and expiry. |
| QA copy production mặc định T0 | Không tự biến raw PII thành synthetic | Provenance, masking/approval, test isolation. |
| Screenshot không phải data record | Có thể có identity/contact trong pixels/metadata | Scan and restrict CI artifacts. |
| Disabled account đủ, token vẫn valid | Refresh sessions và external grants còn | Revoke/rotate and negative auth tests. |
| Xóa key migration cho tất cả dữ liệu | Shared key có thể bảo vệ held invoice | Key-to-asset dependency graph. |
| Key disable = crypto-erasure completed | Alternate decrypt/plaintext copies | Verify key state and coverage limits. |
| Vendor email “done” là proof all copies | Scope/backup/subprocessors chưa rõ | Scoped attestation and outstanding status. |
| Revoke OAuth xong vendor hết data | Data đã ingest vẫn còn | Data disposition/offboarding process. |
| SaaS AI add-on được mặc định covered | New recipient/purpose/copy path | Independent feature review. |
| Search index đã đổi alias nên old index sạch | Old docs/segments remain | Alias, old index and access probes. |
| Embedding chỉ là vector nên không sensitive | Linkability/semantic leakage possible | Source-based controls and lifecycle. |
| CDN invalidate xong xóa mọi offline copy | Mobile/browser/download không điều khiển được | Limit claims and recipient workflow. |
| Warehouse aggregates đều không có PII | Small groups/repeated queries có thể suy ra | Inference review, controlled releases. |
| Một hold thì giữ cả database mãi | Hold scope creep/excess retention | Per-record class segregation. |
| Copy sang hệ mới làm reset retention timer | Không có cơ sở lifecycle | Preserve trigger/provenance. |
| Rollback window không có ngày kết thúc | Recovery copy thành permanent shadow DB | Approved horizon and re-review gate. |
| Restore backup vào production để test nhanh | Old data/webhooks có thể gây incident | Isolated restore and current ledger. |
| Chỉ xem success status của cleanup task | Job reported xong chưa có independent proof | Per-copy verification/read deny. |
| Retried task ghi raw payload vào DLQ | Tạo bản sao/PII leak mới | Opaque identifiers and safe logs. |
| Đếm 5/5 tasks là 100% all copies | Inventory có thể thiếu SDK/cloud files | Discovery denominator and unknowns. |
| Không có asset owner nhưng vẫn purge | Không ai xác định hold/purpose đúng | Quarantine/assign accountable owner. |
| Decommission xóa luôn data catalog history | Mất provenance kiểm chứng | Inactive metadata + restricted audit retention. |
| Giao tiếp để trạng thái CLOSED che vendor unknown | False assurance | Closure with explicit limitations. |
| Exception approval cho user X được áp tenant B | Vi phạm isolation/authorization | Scope and negative tenant tests. |
| Một test old event không hồi sinh là đủ mãi | New schema/connector/feature drift | Versioned ongoing regression tests. |
| Checklist ghi dấu tick mà thiếu evidence | Không thể audit behavior | EvidenceRef/method/time/owner/limitations. |
| Dùng real PII làm canary kiểm logs | Sinh thêm data leak vào observability | Inert synthetic fixtures. |
| Chỉ tiết kiệm hạ tầng, bỏ retention/legal | Over-delete/under-delete và compliance risk | Data/lifecycle decision trước cost reduction. |

## 46. Checklist thực hành dành cho team migration

### Trước khi lập kế hoạch cleanup

- Tôi đã xác nhận **source/target, migrationRunRef, cutover acceptance và domain ownership**?
- Tôi phân biệt **cutover, hypercare, cleanup, decommission và steady-state governance**?
- Tôi có data inventory **trước/giữa/sau migration** và delta theo field/purpose/category?
- Tôi biết **mỗi table/file/object chứa record classes nào**; không dùng mức classification duy nhất khi dữ liệu hỗn hợp?
- Tôi có **trusted retention/hold/deletion/correction decisions** còn hiệu lực?
- Tôi đã phân loại **staging, snapshot, backup, DLQ, search index, logs, exports, QA và SaaS**?
- Tôi đã tìm **unknown consumers, writers, service accounts, tokens, keys và network paths**?
- Tôi kiểm nguồn dữ liệu nào là **SoR sau cutover**, không để dual-write không được kiểm soát?
- Tôi biết **rollback window và approval** cho recovery copies, không giữ vĩnh viễn?
- Tôi xác định **target field allowlist và purpose**; không chuyển thêm PII “dự phòng”?
- Tôi có **owner, approvalRef, decisionVersion** trước thao tác destructive?

### Thực thi theo scope an toàn

- Old writes/CDC/replay được **fence hoặc hạn quyền** trước khi purge?
- Legacy DB được **restrict readers/export** trong khi vẫn cần retained hold/archive?
- Dữ liệu subject đã xóa/correct không được **reimport qua old snapshot**?
- Tôi không DROP/TRUNCATE một asset chứa valid hold/mixed classes không phân biệt?
- Staging files, spill, failed rows và object versions có **copyRef/disposition owner**?
- OAuth, DB accounts, SSH, cloud roles, secrets/vault grants đã được rà?
- Tôi đã **revoke/rotate** tokens và kiểm sessions/refresh grants thực tế?
- KMS keys được map tới **backup/held data/plaintext alternate paths**?
- Tôi đã ngừng **unnecessary logging/telemetry** và xử lý existing logs theo policy?
- Tôi đã tách **security audit metadata** khỏi raw payload không còn cần?
- Vendor migration processor và SaaS có **offboarding, subcontractor scope và evidence**?
- QA/CI test assets dùng synthetic data, không có production egress?
- API/DNS/cron/webhooks cũ không còn phục vụ data ngoài current policy?
- Tôi lưu **per-copy action, status, evidence type và limits**, không chỉ completed flag?

### Kiểm thử kết quả và failure

- Tôi có test **source vs target field-level reconciliation và business semantics**?
- Có negative tests **actor/tenant isolation** và over-deletion trên held records?
- API/search/cache/BI/AI không trả raw field không approved?
- CDC replay v2 sau deletion v5 không hồi sinh dữ liệu?
- Cache stale fill sau invalidation có bị chặn?
- Restore snapshot cũ trong môi trường isolated có **current lifecycle reconciliation**?
- Có kiểm **backup/DR/PITR, object versions, replicas** theo policy hiện hành?
- Task timeout/retry/duplicate có **idempotent và no leak**?
- Ngay khi registry unavailable, hệ thống **restrict/review**, không fail-open hoặc purge mù?
- Có phát hiện **new copy/vendor feature** sau closure và reopen review?
- Có phân biệt **verified in scope, provider-attested, retained-restricted và unknown**?
- Dashboard có **known copies/unknown coverage/evidence freshness** thay vì 100% chung chung?
- Có thể truy lại **decision, approval, version, method, observedAt** của từng result?
- Tôi biết giới hạn trong việc xóa file **đã download ra ngoài quyền kiểm soát**?

### Bốn nhóm artifact bắt buộc để bàn giao

1. **Inventory và decision basis:** asset/copy graph, source/target schemas, data labels, purposes, retention/holds, subject decisions, owner và cutover/rollback approvals.
2. **Cleanup execution plan:** ordered tasks, IAM/secrets/network gates, staged operations, per-copy disposition và emergency stop/recovery strategy.
3. **Executable verification:** synthetic tests, SQL preflight/queries, no-resurrection, negative tenant/hold, vendor API and isolated restore checks.
4. **Closure and monitoring evidence:** manifest, receipts, attestation limits, unknown copies, metrics, incident runbook và drift/reopen triggers.

Nếu thiếu **(1)**, không biết cái gì được xóa/giữ; thiếu **(2)** dễ xóa nhầm hoặc giữ đường truy cập nguy hiểm; thiếu **(3)** policy chỉ ở dạng giấy; thiếu **(4)** closure thiếu căn cứ và không phát hiện dữ liệu hồi sinh sau migration.

## 47. Bài tập mở rộng và tiêu chí chấm

Để củng cố bài, người học có thể thực hiện một **migration mini-lab** với dữ liệu synthetic gồm hai tenants và ba record classes:

~~~text
tenant-A:
  contact-1: CONTACT (eligible cleanup after purpose ends)
  order-1: ORDER_STATUS (target active)
  invoice-1: FINANCIAL_RECORD (valid hold)

tenant-B:
  contact-2: CONTACT (no deletion decision)

copy surfaces:
  legacy_db, staging_csv, test_object_versions,
  kafka_retry_topic, target_db, redis_cache,
  search_index, mock_vendor, isolated_backup

events:
  cutover approved
  contact-1 deletion D(version 5)
  stale legacy update event version 2
  valid invoice hold maintained
  vendor delete API returns accepted before completed
~~~

### Yêu cầu triển khai

- Vẽ graph và định nghĩa **assetRef/copyRef** không chứa PII thật.
- Tạo **YAML per-asset lifecycle rules** và **JSON manifest**.
- Viết SQL kiểm metadata pending/known dependencies (không chạy destructive trên production).
- Tạo Java/JUnit tests cho **hold, rollback, missing classification và eligible purge**.
- Thử event replay cũ và isolated restore để chứng minh **no resurrection**.
- Đảm bảo tenant B không bị ảnh hưởng khi contact tenant A cleanup.
- Mock vendor **ACCEPTED→REPORTED_DONE→VERIFIED** để phân biệt các mức proof.
- Đo **known/unknown/verified/retained/restricted copies** theo denominator rõ.

### Tiêu chí đánh giá

| Nhóm | Điều kiện đạt |
| --- | --- |
| **Correctness** | Target giữ workflow/fields approved, identities và relationships đúng. |
| **Safety** | No cross-tenant deletion/read; no valid hold destruction; no data resurrection. |
| **Minimization** | Unneeded PII không còn ở API/target/copies đủ điều kiện. |
| **Security** | Legacy credentials/egress disabled; remaining archive restricted. |
| **Lifecycle** | Retention/hold/rollback per asset, backup restore reconciles current decisions. |
| **Evidence** | Distinguish observed, reported, attested, unknown; per-copy refs/time. |
| **Operations** | Idempotency, retries, fault handling và re-open triggers. |

### Câu hỏi phản biện

Nếu team đạt **zero legacy VMs** nhưng **warehouse raw export và vendor diagnostic package vẫn tồn tại**, cleanup đã hoàn tất chưa? Vì sao? Nếu **legal hold áp một invoice**, có cần giữ toàn CRM DB không, hay có thể chuyển đúng record vào governed archive? Nếu **SaaS delete API trả 202**, có thể báo “data erased” chưa? Câu trả lời phải dựa vào **evidence, current policy, purpose/recipient và khả năng quan sát**, không dựa vào tên state.

## 48. Tóm tắt phương pháp và kết quả học tập

Post-migration cleanup có thể được thực hiện theo chuỗi tư duy:

~~~text
Inventory sources, targets and every copy
  -> Classify content, owner, purpose, retention and holds
  -> Validate cutover and define rollback horizon
  -> Fence legacy writers, restrict readers and revoke temporary rights
  -> Approve per-copy disposition with exact versions
  -> Execute safe, idempotent scoped actions
  -> Verify actual contents, negative access, replays and isolated restore
  -> Preserve necessary evidence and governed retained records
  -> Report scope, confidence, limitations and outstanding copies
  -> Monitor drift, unexpected egress and no-resurrection continuously
~~~

### Những điều người học phải giải thích được

1. Vì sao **cutover success không đồng nghĩa cleanup success**.
2. Phải lập những **asset/copy inventories** nào để tránh quên staging, logs, backups, vendor, QA.
3. Làm thế nào **classification, minimization, purpose/recipient và record class** quyết định cleanup.
4. Vì sao **valid hold và rollback window** ngăn blanket delete nhưng không cho phép dùng dữ liệu ngoài scope.
5. Cách thu hồi **old writers, IAM, tokens, keys và network paths** mà không phá required archives.
6. Cách test **correction/deletion no-resurrection** khi CDC/replay/restore tạo data cũ.
7. Cách phân biệt **provider attestation, access-denied verification và physical disposition proof**.
8. Cách dùng **policy YAML, manifest JSON, SQL governance queries, Java/JUnit, Mermaid, metrics, E2E matrix và incident runbook** để xây workflow thực tế.

**Kết luận:** Dọn dẹp sau migration không phải bước xóa file cuối cùng hoặc tắt máy chủ cũ. Đó là quá trình **quản trị vòng đời dữ liệu có kiểm chứng**: chuyển hệ thống đúng, giữ **đúng dữ liệu cần giữ theo mục đích/retention/hold**, loại **những bản sao và quyền thừa**, bảo vệ evidence, kiểm vendor/backup và **ngăn dữ liệu bị hồi sinh** qua old writers, replay hoặc restore. Chỉ có thể tuyên bố **cleanup hoàn tất trong phạm vi đã xác minh** khi từng asset có **decision có thẩm quyền, hành động được kiểm chứng và giới hạn còn lại được công khai trong báo cáo**.
