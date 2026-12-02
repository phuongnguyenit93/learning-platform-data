# Cloud deletion — Xóa dữ liệu trên Cloud và SaaS đúng phạm vi, đúng bằng chứng

## 1. Cloud deletion là gì?

**Cloud deletion** là quá trình **ngừng xử lý, xóa hoặc hạn chế truy cập dữ liệu và các bản sao trong những dịch vụ cloud/SaaS** theo một quyết định có thẩm quyền, đồng thời kiểm soát retention, legal hold, bản sao phụ, khả năng phục hồi và trạng thái xác minh. Trong thực tế, một lệnh xóa ở tầng API có thể chỉ xóa một **logical record** hoặc tạo một **delete marker** chứ không có nghĩa mọi bản sao vật lý trên hạ tầng cloud đã được loại bỏ ngay.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, Cloud deletion là một phần của chuỗi **kiểm kê → phân loại → purpose/recipient → tối thiểu hóa → retention → xóa → bảo vệ log, backup, bản sao và dữ liệu kiểm thử**. Điểm khó đặc trưng của cloud là **dữ liệu phân tán qua các dịch vụ có cơ chế versioning, replica, backup, soft delete, archive, logging và quyền quản trị riêng**, một phần nằm dưới sự kiểm soát trực tiếp của khách hàng, một phần thuộc nhà cung cấp.

Một hồ sơ khách hàng giả định có thể tồn tại ở:

~~~text
Customer request
  -> SaaS application / API
  -> Managed relational database
  -> Object storage: attachments + versions
  -> Search index / cache / CDN
  -> Queue / CDC / event archive
  -> Analytics warehouse / AI vector store
  -> Cross-region replicas / snapshots / backups
  -> External SaaS recipient and its subprocessors
~~~

**Xóa khỏi màn hình ứng dụng không chứng minh dữ liệu đã biến mất khỏi các nơi này.** Ngược lại, không phải mọi nơi đều được phép hoặc có thể xóa tức thì: một bản backup đang trong retention phục hồi, một chứng từ đang có legal hold hoặc bản sao thuộc trách nhiệm bên nhận có thể cần xử lý theo quy trình riêng.

### 1.1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **application delete**, **logical deletion**, **provider delete**, **physical storage reclamation** và **crypto-erasure**.
2. Lập data map/lineage cho cloud resources và các bên xử lý.
3. Phân định **shared responsibility** trong IaaS, PaaS, managed services và SaaS.
4. Xác định đúng **tenant, subject, account, region, resource version, purpose và retention** trước khi xóa.
5. Hiểu API deletion, asynchronous operations, eventual consistency, object versioning và snapshots.
6. Thiết kế cleanup cho managed databases, object stores, caches, queues, analytics, serverless, logs và exports.
7. Xử lý backup/restore để dữ liệu đã xóa không xuất hiện lại.
8. Quản trị legal hold, deletion windows và các cam kết/xác nhận từ provider hoặc SaaS recipient.
9. Xây state machine, manifest, audit/evidence và cơ chế retry/reconciliation an toàn.
10. Viết policy YAML, giả mã orchestration, ma trận kiểm thử và tình huống thực hành đa tenant.

### 1.2. Hai nguyên tắc cần giữ

- **Xóa đúng:** Không xóa dữ liệu ngoài scope, tenant, retention hoặc legal hold; không phá khả năng phục hồi dữ liệu còn cần.
- **Nói đúng:** Chỉ báo “đã xóa” theo đúng lớp, bản sao và bằng chứng; nếu provider/Vendor chưa xác nhận hoặc backup còn tồn tại thì phải biểu đạt giới hạn đó.

## 2. Các mức độ “xóa” khác nhau trên cloud

| Mức độ | Ví dụ | Điều có thể khẳng định | Không tự chứng minh |
|---|---|---|---|
| **Ẩn ở UI** | User không nhìn thấy file | UI không hiển thị | DB/object đã xóa |
| **Soft delete** | `deleted_at`, recycle bin | Record bị đánh dấu | Dữ liệu gốc bị loại bỏ |
| **Access revoke** | Thu hồi ACL/link | Không còn quyền truy cập qua đường đó | Data copies đã mất |
| **Logical delete** | Xóa DB row/object key | Logical resource không còn trong active view | Snapshots/WAL/replicas hết |
| **Delete marker** | Object versioned store | Current listing có thể ẩn object | Noncurrent versions bị xóa |
| **Purge** | Cleanup versions/expired records | Phần đủ điều kiện đã được dọn theo API | Mọi physical media đã wipe |
| **Crypto-erasure** | Destroy key theo domain | Ciphertext có thể không còn decrypt được trong scope | Plaintext copies/metadata đã mất |
| **Provider disposal** | Lifecycle expiration của backend | Provider đã xử lý theo trạng thái/cam kết | Có chứng cứ từng sector vật lý đã bị ghi đè |
| **Verified deletion for scope** | Cross-target reconciliation | Các mục tiêu đã chỉ rõ đạt yêu cầu kiểm tra | Không có bất kỳ bản sao ngoài inventory |

### 2.1. Không suy từ HTTP status

HTTP `200`, `202` hoặc `204` từ DELETE endpoint chỉ có ý nghĩa theo **contract của endpoint đó**. `202 Accepted` có thể đồng nghĩa yêu cầu được xếp hàng, chưa hoàn tất. `204` có thể chỉ cho biết active resource không còn thấy hoặc thao tác idempotent đã chấp nhận. Phải đọc semantics của dịch vụ thực, không dùng status code chung làm bằng chứng “đã xóa toàn cloud”.

### 2.2. Logical absence khác physical erasure

Trong một số backend, việc xóa row hoặc object làm thay đổi metadata/visibility trước khi underlying blocks, snapshots, logs hoặc replicas được thu hồi. Khả năng đọc lại bởi khách hàng có thể chấm dứt sớm hơn physical reclamation. Hệ thống phải mô tả **điều có thể kiểm tra** và dựa vào **cơ chế/cam kết của provider** cho những phần không quan sát trực tiếp được.

### 2.3. Xóa data không đồng nghĩa xóa identity reference

Deletion case, audit event hoặc key metadata có thể còn opaque refs liên kết tới chủ thể. Những records này cần purpose, classification, access và retention riêng; không biến deletion ledger thành một archive PII đầy đủ.

## 3. Shared responsibility: ai xóa và ai chứng minh?

Cloud deletion là bài toán phối hợp giữa **controller/owner, application team, cloud service, SaaS provider, recipient và subprocessor**. Phân chia nghĩa vụ cụ thể phụ thuộc loại dịch vụ và hợp đồng, không thể suy từ chữ “cloud”.

| Mô hình | Khách hàng thường kiểm soát | Provider thường kiểm soát | Cần kiểm tra |
|---|---|---|---|
| **IaaS VM/storage** | Ứng dụng, volume, file, keys/ACL theo cấu hình | Hạ tầng vật lý, vòng đời phần cứng | Disk snapshots, images, detached volumes |
| **Managed DB/PaaS** | Rows, schema, config, backups theo tính năng | Storage engine, vận hành service/managed backups | PITR, snapshots, replicas, log retention |
| **Object storage** | Keys, versions nếu API hỗ trợ, lifecycle, permissions | Backend physical storage và replication implementation | Versioning, object lock, multipart, replicas |
| **Managed cache/search** | Logical entries/indexes, TTL, config | Storage backend và service snapshots | Snapshot, persistence, warm replicas |
| **SaaS CRM/support** | Records/settings/API rights theo sản phẩm | Internal storage, backups, subprocessors | Recycle bin, purge, data exports, deletion terms |
| **Managed AI/analytics** | Datasets, indexes, requests, config/plan | Provider logs, internal data retention theo terms | Prompt/response retention, training controls, model artifacts |

**Không kết luận “provider chịu trách nhiệm nên chúng ta không phải làm gì”.** Đội vận hành vẫn cần xác định nguồn, scope, thao tác đúng API/hợp đồng, theo dõi kết quả và báo cáo minh bạch.

### 3.1. Bảng RACI tối thiểu

| Vai trò | Trách nhiệm |
|---|---|
| Data owner | Quyết định necessity/purpose và phạm vi giữ |
| Privacy/legal/records reviewer | Rà retention, yêu cầu chủ thể, hold và ngoại lệ theo bối cảnh |
| Cloud/platform owner | Mapping resources, API/backup semantics, IAM |
| Service owner | Chặn processing mới và xóa active application data |
| Security owner | Quản lý decrypt/admin access, evidence và sự cố |
| SaaS/vendor owner | Gửi yêu cầu, theo dõi hợp đồng và confirmations |
| Deletion orchestrator | Phát tasks theo manifest, retry/reconcile |
| Auditor | Kiểm tra outcomes/evidence trong scope được cấp |

### 3.2. Hợp đồng với SaaS phải có nội dung vận hành

Một điều khoản “data is secure” chưa đủ. Cần biết **dữ liệu nào có thể xóa bằng API, recycle bin giữ bao lâu, backup expiration, subprocessors, retention exceptions, export copies, cách xác nhận và xử lý khi chấm dứt dịch vụ**. Nếu chưa có thông tin, ghi gap và yêu cầu vendor clarification; không bịa timeline.

## 4. Data inventory đa tài khoản, đa region và đa dịch vụ

Một record trong DB có thể sinh nhiều copies trên cloud. Trước khi xóa, tạo **copy inventory** theo resource và scope.

### 4.1. Các câu hỏi cần trả lời

- Data nằm trong cloud account/subscription/project nào?
- Resource ID thực (không chỉ display name) và owner là ai?
- Region/location, replica/cross-region backup và disaster recovery account nào?
- Data ở trạng thái raw, derived, cached, archived hay backup?
- Dữ liệu có nhãn/classification và purpose gì?
- Bản sao do app, pipeline, vendor hay người dùng tạo?
- Granularity xóa được là subject/row/object/version/table/tenant?
- Có encryption key, key scope, version, retention, legal hold hoặc lock nào?
- Ai có quyền xử lý và ai xác nhận completion?
- Có bản sao tạm/CI/test/debug exports ngoài production không?

### 4.2. Asset-to-copy matrix minh họa

| Source asset | Cloud copy | Owner | Bằng chứng cần |
|---|---|---|---|
| `customer_profiles` | Managed DB primary/replica | App/DB owner | Scoped absence/replication state |
| `customer_attachments` | Object versions | Storage owner | Object/version listing |
| `customer_search` | Search index/snapshot | Search owner | Index absence và snapshot plan |
| `session_cache` | Redis/managed cache | App owner | Key invalidation, TTL |
| `customer_events` | Queue/DLQ/archive | Integration owner | Retention, replay barrier |
| `marketing_aggregates` | Warehouse/BI extracts | Analytics owner | Data mart and export inventory |
| `support_transcripts` | SaaS CRM/export | Vendor owner | Vendor workflow/confirmation |
| `profile_backup` | DR snapshots/archives | Recovery owner | Backup schedule + restore gate |
| `customer_rag` | Chunks/embeddings | AI owner | Corpus/vector/cache verification |
| `api_access_logs` | SIEM, log archives | Security owner | Purpose-specific retention/field policy |

### 4.3. Inventory không đồng nghĩa mọi copy đã được phát hiện

Catalog, tags, object inventory, runtime telemetry, billing và lineage có thể giúp tìm tài nguyên nhưng không bảo đảm bao phủ downloads, manually uploaded objects, old accounts hoặc bên nhận ngoài. Phải ghi **known/unknown scope**, kiểm toán các điểm dễ bỏ sót và không kết luận tuyệt đối từ một danh sách không đầy đủ.

### 4.4. Dùng references an toàn

Một object key chứa email hoặc số điện thoại vẫn là dữ liệu nhạy cảm. Trong audit/copy registry ưu tiên opaque asset refs hoặc protected references; không paste signed URLs, full customer names hay raw query results vào ticket cleanup.

## 5. Cloud deletion khác nhau theo mục đích và loại dữ liệu

Không có “xóa mọi thứ cùng customer_id” là chính sách đúng cho mọi hồ sơ.

| Data category | Purpose | Có thể cần xóa | Cần đánh giá giữ |
|---|---|---|---|
| Profile/contact | Quản lý tài khoản | Trường dư, active copies | Fraud/security/retention exceptions |
| Order/invoice | Thực hiện giao dịch, đối soát | Bản contact không cần | Chứng từ còn nghĩa vụ lưu |
| Support transcript | Hỗ trợ khách | Copies/attachments hết mục đích | Vụ việc/hold còn hiệu lực |
| Diagnostic logs | Bảo mật/vận hành | Raw request/PII thừa | Minimal audit/security evidence |
| Aggregates | Analytics hợp lệ | Small-group linked outputs ngoài scope | Aggregates không liên kết còn purpose |
| AI/RAG corpus | Retrieval/model-specific | Docs/chunks/feature copies | Model/evaluation needs đã được duyệt |
| Backups | DR | Active restoring controls, expired copies | Snapshots trong DR policy/hold |
| Temporary exports | One-time transfer | File, URL, downstream staging | Recipient retention hợp lệ |

### 5.1. Classification không tự xác định thời gian lưu

“Restricted” nói về mức bảo vệ; không tự có nghĩa phải xóa ngay hoặc được giữ vô hạn. Eligibility phụ thuộc purpose/retention/hold, bản sao và nghĩa vụ; classification giúp quyết định controls trong khi chờ.

### 5.2. Xóa trường nhạy cảm và giữ phần còn cần

Một invoice còn phải giữ có thể không cần địa chỉ giao hàng chi tiết trong BI extract. Có thể giữ chứng cứ tối thiểu được phép và xóa/restrict copies thừa. Tuy nhiên việc sửa chứng từ chính thức hoặc trường thuộc nghĩa vụ lưu phải qua owner/records review, không tự chỉnh cho “đẹp”.

### 5.3. Multi-tenant scope luôn bắt buộc

Một shared object, shared database hoặc shared encryption key có thể chứa dữ liệu của nhiều tenants. Xóa theo tên người, email hoặc bucket prefix do client cung cấp có thể xóa nhầm. Dùng trusted tenant/subject mapping và approved target identifiers, với version guard khi cần.

## 6. Quy trình Cloud deletion từ yêu cầu đến kết quả

~~~mermaid
flowchart TD
  A["Authorized deletion trigger"] --> B["Verify identity, scope and purpose"]
  B --> C["Retention / legal hold / eligibility review"]
  C --> D["Resolve cloud accounts, data map and copies"]
  D --> E["Freeze or reconfigure writers and exports"]
  E --> F["Create scoped, versioned target manifest"]
  F --> G{"Approved for irreversible action?"}
  G -->|"No / Unknown"| H["Restrict and review exceptions"]
  G -->|"Yes"| I["Delete eligible active resources"]
  I --> J["Reconcile object versions, indexes, SaaS and replicas"]
  J --> K["Manage backups and restore barriers"]
  K --> L["Verify per-target outcomes"]
  L --> M{"Required targets resolved?"}
  M -->|"No"| N["Partial / pending / retry"]
  M -->|"Yes"| O["Scoped completion and evidence"]
~~~

### 6.1. Các mốc phải ghi rõ

1. **Requested:** yêu cầu được tiếp nhận, chưa xác minh/thi hành.
2. **Authorized:** actor/subject/scope được xác minh.
3. **Eligibility decided:** purpose/retention/hold được kiểm tra.
4. **Targets enumerated:** biết các copy cần xử lý và unknown gaps.
5. **Execution committed/acknowledged:** thao tác từng hệ đã xảy ra theo semantics API.
6. **Verification passed:** kiểm tra kết quả đúng target/layer được chỉ rõ.
7. **Exceptions/pending:** vùng chưa thể xóa/xác minh có lý do và owner.
8. **Scope closed:** trạng thái tổng hợp phù hợp evidence; không nói vượt những gì biết.

### 6.2. Đừng xóa mapping trước khi lập target manifest

Nếu DB row chứa blob ID, SaaS contact ID hay vector ref, xóa row trước khi lấy mapping có thể khiến downstream cleanup khó xác định đích. Tạo protected minimal manifest với opaque refs, không dump full row, rồi xóa theo dependency order.

### 6.3. Trong khi chờ xử lý

Khi cần, revoke các quyền truy cập/processing ngoài mục đích và ngừng export/caching trước. Nhưng **access revoke ≠ deletion**; phải tiếp tục xử lý remaining copies theo scope và policy.

## 7. Managed database: soft delete, PITR, WAL và read replicas

Managed relational/NoSQL databases thường quản lý replication, point-in-time recovery (PITR), snapshots hoặc change logs. Câu lệnh database delete và retention vật lý ở provider có thể là hai tiến trình khác nhau.

### 7.1. Ví dụ SQL xóa theo tenant và case

~~~sql
-- PostgreSQL minh họa. Bảng/cột authorization là giả định của bài học.
BEGIN;

DELETE FROM customer_profiles AS p
WHERE p.tenant_id = :trusted_tenant_id
  AND p.profile_id = :verified_profile_id
  AND p.record_version = :approved_record_version
  AND EXISTS (
      SELECT 1
      FROM deletion_case_targets AS t
      WHERE t.case_ref = :authorized_case_ref
        AND t.tenant_id = p.tenant_id
        AND t.profile_id = p.profile_id
        AND t.action = 'DELETE_PROFILE'
        AND t.eligible = TRUE
  );

-- Trong production, outbox/audit metadata-only cần gắn cùng transaction.
COMMIT;
~~~

SQL trên **không tự thực thi revalidation legal hold, quyền actor, FK dependencies hoặc policy**; phải có service-layer/DB controls đáng tin. `record_version` cũng chỉ hữu ích khi được cập nhật nhất quán. Sử dụng parameterized queries, không nối dynamic SQL từ input tùy ý.

### 7.2. `DELETE` không tự wipe mọi bytes

MVCC, transaction logs/WAL, replication, snapshots và managed backups có thể còn những representations theo thiết kế. Vacuum/compaction thường phục vụ housekeeping/storage engine, **không nên được mô tả là secure erasure đảm bảo mọi physical copy ngay lập tức**. Cần phân biệt logical absence và lifecycle của lưu trữ/backup.

### 7.3. Read replicas và eventual consistency

Replica có thể chưa áp thao tác xóa khi primary đã commit. Khi verify, cần biết **replication lag, read endpoint và consistency**. Một query qua replica vừa thấy record không nhất thiết source delete thất bại, nhưng có thể là **rò dữ liệu qua đường đọc còn hoạt động** cần kiểm soát. Không báo verified khi authorized serving path vẫn trả dữ liệu ngoài thời gian cho phép.

### 7.4. PITR/snapshots và restore

PITR có thể phục hồi dữ liệu trước thời điểm xóa. Cần deletion ledger/checkpoint để khi restore, hệ thống áp lại các deletion/restriction decisions mới hơn snapshot trước khi mở production. Đừng khôi phục snapshot rồi cho app đọc ngay.

### 7.5. NoSQL TTL và secondary indexes

TTL của managed NoSQL không nhất thiết xóa vật lý tức thời; quá trình cleanup và index replication phụ thuộc dịch vụ. Hãy xác minh semantics và monitoring cụ thể, không suy `TTL expired` là mọi replica/search/index đã biến mất. Các materialized/secondary indexes cũng cần được kiểm tra trong delete plan.

## 8. Object storage: key, version, delete marker, replicas

Object storage là nguồn phổ biến của ảnh, file đính kèm, CSV exports, Parquet datasets và model artifacts. Versioning hoặc retention locks có thể khiến một thao tác delete thông thường chỉ tác động đến **current view**, không xóa tất cả versions.

### 8.1. Ba thao tác khác nhau

- **Delete logical key/current object:** theo API cụ thể, có thể làm object không xuất hiện trong default listing hoặc tạo delete marker.
- **Delete specific version:** tác động đến version đã chỉ rõ, nếu policy/lock và API cho phép.
- **Expire versions/replicas/lifecycle:** xóa theo lịch do storage service xử lý, có độ trễ và điều kiện riêng.

Không giả định mọi provider có đúng cùng semantics. Cần xem **version IDs, object lock, lifecycle, replication, multipart upload, aliases và snapshots** trên dịch vụ thực.

### 8.2. Ví dụ object deletion manifest

~~~yaml
object_deletion_target:
  case_ref: DEL-OPAQUE-0042
  cloud_account_ref: approved-account-A
  region_ref: approved-primary-region
  bucket_ref: customer-attachments
  object_ref: opaque-object-42
  subject_ref: subject-opaque-42
  tenant_ref: tenant-opaque-A
  required_actions:
    - restrict_serving
    - enumerate_versions
    - delete_eligible_versions
    - reconcile_replicas
    - invalidate_dependent_caches
  eligibility:
    policy_version: attachment-retention-v3
    hold_review_ref: hold-check-42
    current_version_ref: version-opaque-7
  evidence:
    version_manifest_ref: protected/object-manifest-42
    raw_filename_and_payload_logged: false
~~~

### 8.3. Object lock và immutable retention

Một version đang thuộc retention lock/hold hợp lệ không được xóa bằng cách bypass trái thẩm quyền. Có thể revoke serving permissions và giữ đúng scope đến khi được phép xử lý. Không dùng quyền root/admin để xóa “cho xong” nếu policy hoặc nghĩa vụ lưu giữ yêu cầu retention.

### 8.4. Replication có thể có quy tắc riêng

Delete marker, version removal và replication delete behavior có thể khác theo provider/cấu hình. Một object bị xóa primary không đồng nghĩa replica đã được xử lý. Cần target-level confirmation hoặc cơ chế kiểm chứng từ approved replica inventory.

### 8.5. Metadata vẫn có thể tiết lộ PII

Object key, tags, headers, versions và audit entries có thể chứa email, tên hoặc path gợi danh tính. Dọn raw bytes nhưng để public object metadata cũng có thể không đáp ứng data minimization. Thiết kế opaque naming và hạn quyền từ đầu.

## 9. Temporary cloud resources, detached volumes và machine images

Cloud deletion không chỉ là xóa rows và files trong bucket.

### 9.1. Những bản sao khó thấy

- VM snapshots hoặc machine images (có thể chứa app secrets, cached database dumps).
- Attached/detached block volumes và disk snapshots.
- Temporary disks, build artifacts, CI/CD caches.
- Kubernetes persistent volumes, claims, CSI snapshots và container logs.
- Serverless `/tmp`, build layers, deployment bundles và execution logs.
- Database exports dành cho migration/incident.
- Archived disks của môi trường staging/QA.
- Data science workspace volumes, notebooks và artifacts.

Một VM bị terminate không chắc tất cả attached volumes, snapshots, images hoặc backups cũng bị loại bỏ; điều đó phụ thuộc lifecycle/config. Cần cloud asset inventory ở cấp **disk/snapshot/image và workload**, không chỉ tên VM.

### 9.2. Môi trường test không tự miễn trừ

Production snapshot được copy sang QA có thể giữ dữ liệu đã xóa từ source hoặc nằm ngoài quyền/purpose. Ưu tiên synthetic data; nếu dữ liệu thật cần cho test được phê duyệt, phải có retention, masking, ACL, copy register và sync deletion/restriction decisions.

### 9.3. Tránh tự động xóa tài nguyên dùng chung

Một volume, image hoặc shared artifact có thể đang được nhiều workloads phụ thuộc. Xóa theo nhãn `temporary` hoặc `dev` không đủ; phải kiểm tra owner, dependencies, retention và expected version, tránh phá backups của hệ khác.

## 10. Managed cache, search index, CDN và edge copies

Một DB record đã xóa có thể tiếp tục xuất hiện qua những lớp phục vụ ngoài database.

### 10.1. Cache và materialized state

| Lớp | Rủi ro | Kiểm soát |
|---|---|---|
| App in-memory cache | Dữ liệu cũ còn trong process khác | Invalidate đúng key/scope, TTL |
| Managed Redis/cache | Replica/persistence/snapshots | Scoped invalidation, backup plan |
| Search index | Document đã indexed riêng | Delete-by-ID/authorized scope, verify |
| Search snapshot | Lưu index cũ | Retention và restore gate |
| CDN edge cache | File còn được cache ở các edge | Invalidation/purge, cache-control, signed access |
| Browser/mobile cache | Dữ liệu đã đến thiết bị | Client controls và giới hạn chứng minh |
| BI/dashboard cache | View cũ còn ở SaaS | Refresh/invalidate và copy review |

### 10.2. CDN purge khác xóa origin

Purge một CDN cache có thể ngăn nội dung cũ được edge phục vụ sau khi propagation hoàn tất, nhưng **origin object vẫn có thể còn**. Ngược lại xóa origin chưa chắc xóa mọi edge cache ngay. Cần **origin deletion + edge invalidation + URL/token revoke** theo kiến trúc và thời điểm có thể xác minh.

### 10.3. Cache key phải mang đúng tenant/scope

Không chạy wildcard purge thiếu kiểm tra nếu nó tác động cache của tenants khác. Khi cache key có subject IDs, ưu tiên target refs được derive từ trusted mapping; test xem keys có trùng namespace hoặc version không.

### 10.4. Không hứa xóa dữ liệu đã tải xuống thiết bị người nhận

Sau khi một người dùng đã tải CSV hay ảnh về máy, server/CDN deletion không thể trực tiếp bảo đảm mọi bản offline đã bị xóa. Có thể quản lý local app cache nếu app kiểm soát và thực thi user logout/data purge theo chính sách, nhưng **claim phải phản ánh giới hạn kỹ thuật**.


## 11. Queue, CDC, event archive và dead-letter queues

Một hệ thống cloud event-driven có thể tiếp tục chứa hoặc phát lại dữ liệu đã xóa từ database chính. Vì vậy deletion plan phải tính cả **kênh truyền và bộ đệm**, không chỉ persistent tables.

### 11.1. Những nơi còn raw data

| Nguồn | Rủi ro khi xóa | Cách kiểm soát |
|---|---|---|
| Transactional outbox | Event chứa raw profile/chunk | Payload minimization, retention, cleanup |
| Change Data Capture | Before/after images chứa PII | Retention, downstream deletion mapping |
| Message broker/topic | Log sự kiện giữ trong retention window | TTL/compaction/replay policy |
| DLQ | Message lỗi chứa bản ghi nguyên | Quarantine, hạn quyền, cleanup |
| Retry store | Scheduled retry dùng payload cũ | Cancel/revalidate authorized actions |
| Event archive | Dùng để replay lại trạng thái cũ | Restore/replay deletion barrier |
| Stream checkpoint | Offsets/state snapshots có dữ liệu | Version and retention controls |
| Managed event integration | Push tới SaaS/third party | Recipient inventory và confirmation |

### 11.2. Deletion event phải tối thiểu

~~~json
{
  "event_type": "data.deletion.requested",
  "event_version": 1,
  "case_ref": "del-case-opaque-42",
  "tenant_ref": "tenant-opaque-A",
  "subject_ref": "subject-opaque-42",
  "resource_types": ["profile", "attachments", "search"],
  "policy_ref": "customer-deletion-v3",
  "effective_record_version": 17,
  "raw_profile_included": false
}
~~~

Mục tiêu của event này là thông báo có quyết định xóa cần thực hiện, **không sao chép lại hồ sơ**. Opaque IDs vẫn có thể liên kết cá nhân và cần retention/access controls.

### 11.3. Replay có thể làm dữ liệu hồi sinh

~~~text
T0: CustomerCreated(version=1) stored in event archive
T1: CustomerUpdated(version=2)
T2: CustomerDeletionApproved(version=3)
T3: Active profile and search documents deleted
T4: DLQ replay CustomerCreated(version=1)
Risk: consumer writes old profile back into DB
~~~

Consumer phải có **deletion barrier/tombstone** và cơ chế kiểm tra version/causal order đáng tin. Không dùng thời gian client tự khai làm thứ tự duy nhất. Barrier cần được giữ đủ theo cửa sổ replay/restore đã đánh giá, nhưng cũng không giữ references liên kết người vô thời hạn mà không owner/policy.

### 11.4. Tombstone và compaction không đồng nghĩa physical wipe

Trong một số cơ chế log compaction, tombstone cho phép consumer nhận thông tin delete và compactor dọn phần history theo lịch. Nhưng ngay khi tombstone xuất hiện, event segments cũ, snapshots hoặc archives vẫn có thể tồn tại. Cần biết retention, compaction và backup semantics của broker đang dùng.

### 11.5. Không xóa queue dùng chung bừa bãi

Nếu một topic chứa events cho nhiều tenants hoặc purposes, việc drop toàn topic để xóa một chủ thể có thể làm mất dữ liệu hợp lệ. Thay vào đó thiết kế **scoped consumer suppression, event payload minimization, retention lifecycle và policy-aware reprocessing**.

## 12. Logs, audit, metrics, traces và cloud control-plane records

Cloud deletion có thể xóa hồ sơ chính nhưng dữ liệu còn trong **request logs, APM traces, SIEM indexes, error monitoring, provider access logs và audit records**.

### 12.1. Những chỗ có thể chứa dữ liệu nhận diện

- HTTP request/query paths chứa email, profile ID, signed URL.
- Request/response body dumps trong diagnostic logs.
- SQL bind values, errors và `RETURNING *` hoặc ORM `toString()`.
- Function invocation events và retry payloads.
- Trace baggage/attributes chứa stable user ID hoặc contact info.
- Object access logs ghi object key gợi danh tính.
- Audit logs chứa actor/resource/region/timestamp.
- Tickets/alerts đính kèm raw matching PII.
- Log archive backups trong object storage.

### 12.2. Không xóa sạch security audit một cách mù quáng

Security/records audit có thể có mục đích và thời hạn lưu riêng, thậm chí hold. Nhưng không vì vậy giữ full raw request body, credentials hoặc contact info vô hạn. Review **trường cần giữ để chứng minh hành động**, loại/redact phần dư ở nguồn hoặc trong lifecycle, và phân tách quyền SIEM.

### 12.3. Cloud provider audit và application audit khác nhau

Một provider event có thể ghi API invocation và IAM principal; application event ghi verified subject, policy/recipient, target và outcome. Một cloud DELETE API log không tự cho biết dữ liệu có còn ở search, backup hoặc SaaS. Cần correlation bằng **case ref/operation ref** ở nơi được hỗ trợ, tránh chèn PII vào tags hoặc audit context.

### 12.4. Quan sát hành động xóa không tạo bản sao mới

Sử dụng event kiểu:

~~~yaml
cloud_deletion_audit:
  event_ref: EVT-DEL-0042
  case_ref: DEL-OPAQUE-0042
  target_ref: object-opaque-42
  cloud_account_ref: approved-account-A
  tenant_ref: tenant-opaque-A
  action: delete_eligible_object_versions
  policy_version: customer-deletion-v3
  api_result: acknowledged
  verification_state: version_reconciliation_pending
  raw_object_payload_logged: false
  credentials_logged: false
~~~

Nếu API phản hồi thông tin nhạy cảm trong errors, **không log nguyên exception body** trước khi sanitize; có thể ghi error code/operation ref và protected evidence link.

## 13. SaaS deletion: recycle bin, retention và nhà cung cấp

Trong SaaS, người dùng có thể xóa contact, ticket, document hoặc account từ UI/API; bên trong service có thể có recycle bin, audit logs, reporting exports, search index, backups, tenant-level retention và subprocessors. Khách hàng không nhất thiết quan sát được mọi tầng.

### 13.1. Các câu hỏi bắt buộc với SaaS

1. Delete UI/API là soft delete, archive, purge hay asynchronous job?
2. Có recycle bin, restore window hoặc scheduled purge không?
3. Dữ liệu bị xóa khỏi tenant-visible search/reporting khi nào?
4. Có backup retention và immutable copies, thời hạn và restore controls ra sao?
5. Provider có subprocessor hoặc data replication liên vùng nào?
6. Có data exports/BI sync/API tokens từ khách hàng tự tạo không?
7. Xóa record khác xóa workspace/account/tenant như thế nào?
8. Có evidence/certificate/confirmation cho request scope nào?
9. Có retention exception hợp lệ (hold, security records, billing)?
10. Có cơ chế chặn dữ liệu cũ xuất hiện lại khi restore/import không?
11. Sau khi chấm dứt hợp đồng, dữ liệu/copies xử lý theo điều khoản nào?
12. Cơ chế identity mapping/aliases để không xóa nhầm account khác là gì?

### 13.2. SaaS workflow không nên coi là một API call

~~~text
Customer's approved deletion case
  -> resolve SaaS tenant and record identifiers
  -> verify right SaaS integration/account scope
  -> disable approved sync/re-import flows
  -> invoke product-specific deletion workflow
  -> poll status / review recycle bin as authorized
  -> verify application-visible absence
  -> record provider confirmation/retention exceptions
  -> manage downstream exports and other vendors
~~~

Không dựa vào tên product hoặc endpoint minh họa để đoán provider-specific semantics; phải tham khảo tài liệu, account configuration và hợp đồng thực khi triển khai.

### 13.3. Xóa account toàn SaaS không bằng xóa một record

Một user account có thể sở hữu shared files, team tickets hoặc invoices. Xóa toàn user/tenant có thể phá dữ liệu của chủ thể khác; ngược lại remove user access chỉ thu hồi quyền đăng nhập, dữ liệu vẫn ở SaaS. Phải xác định scope **user identity, owned records, shared records, workspace và tenant** riêng.

### 13.4. Trạng thái xác nhận từ nhà cung cấp

| Status | Ý nghĩa |
|---|---|
| `REQUEST_SENT` | Đã gửi request tới provider |
| `PROVIDER_ACKNOWLEDGED` | Provider xác nhận đã tiếp nhận |
| `ACTIVE_RECORD_NOT_VISIBLE` | App/API trong scope không trả record |
| `PROVIDER_DELETE_CONFIRMED` | Provider xác nhận delete theo terms/scope |
| `BACKUP_RETENTION_EXCEPTION` | Backups còn theo policy được công bố |
| `SUBPROCESSOR_PENDING` | Bên xử lý tiếp theo chưa có đủ evidence |
| `NOT_VERIFIABLE` | Không thể xác minh tầng liên quan |
| `RETAINED_WITH_REASON` | Có căn cứ giữ một phần data |
| `CLOSED_FOR_DECLARED_SCOPE` | Case có decision minh bạch cho tất cả target |

Một provider receipt có thể là bằng chứng hợp đồng/operational, **không nhất thiết là chứng minh vật lý từng byte**. Kết luận phải nói rõ phạm vi.

## 14. Egress, exports, BI và dữ liệu đã rời cloud

Một sự kiện deletion có thể có dữ liệu ở trong cloud và những bản sao ngoài dịch vụ hiện tại.

### 14.1. Những luồng dữ liệu cần review

| Luồng | Copy có thể còn |
|---|---|
| CSV/XLSX/PDF export | Object staging, email, downloads, SaaS files |
| Scheduled BI report | Reports trong BI cache/mailbox |
| Data warehouse unload | Object store hoặc partner SFTP |
| Webhook | Dữ liệu trong downstream receiver |
| Batch sync | CRM, marketing automation, support SaaS |
| AI provider | Prompt/response history hoặc provider logs theo terms |
| Shared link | Người nhận có thể tải trước khi revoke |
| CDN | Edge caches hoặc offline client copies |

### 14.2. Thu hồi quyền truy cập không thu hồi một bản đã tải

Tắt signed URL hoặc xóa link chia sẻ chỉ ngăn một số quyền truy cập trong tương lai; bản copy tải từ trước có thể còn ở endpoint hoặc tenant khác. Hệ thống nên quản lý **recipient registry, approved exports, TTL, DLP, deletion notifications và confirmations**. Không tuyên bố bản ngoài quyền kiểm soát đã bị xóa khi chưa có evidence.

### 14.3. Đối tác có thể có retention riêng

Một provider xử lý dữ liệu theo hợp đồng có thể giữ một số thông tin theo nghĩa vụ hoặc mục đích được phép khác. Phải đánh giá căn cứ và phạm vi thay vì tự đòi “xóa mọi bytes ngay”, cũng không cho phép giữ tràn lan chỉ vì là vendor. Ghi lại phần confirmed, retained-with-reason và pending.

## 15. Backup và disaster recovery: xóa active không xóa snapshot lịch sử

Cloud backup có thể là volume snapshots, managed DB PITR, file archives, object versions, cross-region DR copies hoặc SaaS backups do provider quản trị.

### 15.1. Phân biệt retention theo tầng

- **Application/source retention:** dữ liệu nghiệp vụ còn được dùng ở active system.
- **Backup retention:** snapshot được giữ để phục hồi trong thời hạn đã duyệt.
- **Key retention:** DEK/KEK versions phục vụ các backups còn cần khôi phục.
- **Legal hold:** ngoại lệ có thẩm quyền, scope và review.
- **Deletion barrier retention:** ngăn re-import sau restore.
- **Audit retention:** metadata chứng minh quyết định/xử lý, không phải full data payload.

Một source row đã xóa có thể còn trong snapshot hợp lệ. Nếu backup không hỗ trợ selective deletion, dùng **controlled retention, restricted access, backup expiration và restore gate** theo policy thay vì tuyên bố immediate erasure.

### 15.2. Restore gate bắt buộc với dữ liệu đã xóa

~~~mermaid
flowchart TD
  A["Old backup/snapshot selected"] --> B["Restore to isolated recovery zone"]
  B --> C["Fetch current deletion, retention<br/>restriction and ACL state"]
  C --> D["Reapply authorized deletes<br/>and held/restricted processing rules"]
  D --> E["Rebuild caches/indexes<br/>under current permissions"]
  E --> F{"Recovery validation passed?"}
  F -->|"No"| G["Quarantine and review"]
  F -->|"Yes"| H["Approve controlled cutover"]
  H --> I["Revoke temporary decrypt grants<br/>and clean staging"]
~~~

Không mở production API hoặc BI trên snapshot trước khi áp lại các quyết định mới hơn snapshot. Data restoration không được trở thành cách đi vòng quyền xóa của chủ thể.

### 15.3. Thử nghiệm DR với dữ liệu tổng hợp

Một test nên có **synthetic subject A** xuất hiện trong snapshot ngày T0, được xóa ở T1 và restore snapshot T0 ở T2. Kỳ vọng: trước khi serving, barrier loại/hạn chế A; các indexes/exports không phục vụ A. Tránh dùng bản backup production raw sang môi trường QA chưa được phê duyệt.

### 15.4. Thông báo kết quả có giới hạn

Một câu báo cáo phù hợp có thể là: “Active DB và các bản sao đã liệt kê được xử lý/verify; backup còn trong DR retention được bảo vệ và có restore gate; expiration được theo dõi”. Chỉ dùng câu này khi có đúng kiến trúc/evidence. Không dùng “xóa vĩnh viễn trên mọi thiết bị” nếu không thể xác minh.

## 16. Encryption và crypto-erasure trên cloud

Encryption giúp bảo vệ dữ liệu khi không có khóa; **nó không tự thay thế deletion, access control hoặc data minimization**.

### 16.1. Các lớp khóa

- **DEK** mã hóa dữ liệu/backup object hoặc một miền dữ liệu.
- **KEK** bọc/bảo vệ DEK, thường quản lý qua KMS/HSM.
- **Key ID/version** trong manifest xác định key dùng khi decrypt.
- **Key policy/role** quyết định actor nào được giải mã.
- **Key backup/escrow/recovery** ảnh hưởng khả năng thực sự destroy toàn bộ khả năng decrypt.

### 16.2. Crypto-erasure có thể phù hợp khi nào?

Trong một thiết kế encryption-domain hẹp và đã kiểm chứng, hủy key có thể làm ciphertext không còn khả năng giải mã. Tuy nhiên cần kiểm tra:

| Điều kiện | Vì sao |
|---|---|
| Plaintext không tồn tại ở copy khác | Xóa key không đụng tới plaintext exports/logs |
| Key không dùng chung cho dữ liệu cần giữ | Tránh phá availability và retention hợp lệ |
| Key backups/caches/escrow được xét | Một copy key còn có thể giải mã |
| Key retirement được xác minh | Disable/schedule deletion chưa bằng destroyed |
| Đúng cấp object/tenant/data domain | Granularity quyết định phạm vi xóa |
| Metadata còn lại được review | Object names, tags, indexes vẫn có thể tiết lộ |
| Không có hold trái với key destruction | Không phá chứng cứ cần giữ |
| Evidence được ghi đúng scope | Không gọi “physical wipe mọi nơi” |

### 16.3. Cloud KMS key deletion có thể bất đồng bộ

Một số dịch vụ có trạng thái disabled, pending deletion, key version lifecycle hoặc recovery windows. Không suy từ việc lên lịch xóa key rằng key material đã biến mất; cần trạng thái thực và đánh giá khả năng revert/escrow theo provider.

### 16.4. Không phá một shared key để xóa một người

Một tenant-level key có thể mã hóa hàng nghìn customer records, trong đó invoices đang phải giữ. Hủy key sẽ gây mất dữ liệu ngoài case. Nếu muốn hỗ trợ crypto-erasure granular, kiến trúc key segmentation phải được cân nhắc từ thiết kế, không phát sinh tùy hứng khi nhận deletion request.

## 17. Retention, object lock, legal hold và ngoại lệ

### 17.1. Các trạng thái cần phân biệt

| Điều kiện | Hành động nên xem xét |
|---|---|
| Eligible, no hold, deletion supported | Xóa theo scope và verify |
| Eligible nhưng provider async | Pending/reconcile theo contract |
| Active legal hold | Giữ scope bị hold, hạn quyền |
| Backup còn DR retention | Controlled retention + restore gate |
| Retention status unknown | Restrict/review, không tự suy đủ điều kiện |
| Provider không hỗ trợ selective delete | Đánh giá purge window/architecture/contract |
| Multi-subject shared document | Giữ phần còn căn cứ, review redaction/split |
| Expired resource và không còn nghĩa vụ | Cleanup, check versions/replicas |
| Vendor pending | Follow-up với owner, không báo global verified |

### 17.2. Hold mới xuất hiện sau khi phê duyệt

Một deletion job bất đồng bộ có thể được xếp hàng từ hôm qua, nhưng hôm nay có hold hợp lệ. Worker phải **re-evaluate ngay trước irreversible action** theo khả năng công nghệ. Nếu status/version thay đổi, tạm dừng và review; không mặc định approval cũ áp dụng mãi.

### 17.3. Một hold không giữ mọi dữ liệu khác

Hold có thể giới hạn bởi subject, case, record type, timeframe, region hoặc data copy. Giữ cả cloud account hay data lake vô hạn vì một record cần bảo toàn là sai về minimization, trừ khi có căn cứ/phạm vi thực sự yêu cầu. Cần mô hình hold rõ và disposition cho phần còn lại.

### 17.4. Immutability và deletion phải được thiết kế chung

Nếu chọn WORM/object retention lock cho backups/audit, cần dự đoán từ đầu trường hợp chứa PII ngoài policy hoặc yêu cầu xóa hợp lệ, tránh đặt bất biến quá dài không có review. Không hứa có thể override retention nếu nền tảng/luật không cho phép.

## 18. Data residency, replication và xóa xuyên region

Cloud có thể sao chép dữ liệu giữa các regions cho DR, read performance, analytics hoặc search. Việc xóa phải biết **data-flow location** và **cross-border recipients** ở phạm vi có liên quan.

### 18.1. Bản sao theo khu vực

~~~text
Region A:
  primary database
  object origin storage
  search index

Region B:
  read replica
  backup snapshots
  analytics warehouse extract

Provider/SaaS region C:
  export recipient / application-managed backups
~~~

Tất cả các nơi trên cần được ghi vào copy inventory nếu thuộc scope dữ liệu đang xóa. Không suy rằng xóa ở region A tự lan sang region B/C theo cùng cơ chế và SLA.

### 18.2. Asynchronous replication và stale serving

Khi primary delete đã commit nhưng read replica/edge index còn dữ liệu, cần propagation monitoring và serving restrictions. Không đánh dấu `VERIFIED` chỉ vì primary absence; trạng thái phù hợp có thể là `REPLICA_PROPAGATION_PENDING` cho tới khi kiểm tra mục tiêu theo chính sách.

### 18.3. Data location không chỉ là region metadata

Một export file đi tới email/vendor hoặc notebook local có thể ngoài data residency ban đầu. Cloud account region label không bao phủ mọi bản sao. Data map phải nối resources và recipients ở mọi nơi được phép/đã phát hiện.

## 19. Delete-by-policy trong Infrastructure as Code và resource lifecycle

Cloud automation có thể dùng Terraform, Pulumi, CloudFormation hoặc các công cụ tương tự để tạo/hủy resources. Tuy nhiên **destroy infrastructure** và **delete dataset** không hoàn toàn giống nhau.

### 19.1. Resource destruction khác data disposition

- Xóa một VM có thể còn snapshots/images/volumes.
- Xóa deployment không tự xóa object store managed ngoài lifecycle.
- Xóa database resource có thể tạo final snapshot theo cấu hình hoặc giữ backup tự động.
- Xóa SaaS integration token không xóa records đã sync.
- Xóa Kubernetes namespace không bảo đảm persistent volumes không được retain theo policy.
- Xóa cloud project/account có thể liên quan nhiều tenants/data purposes và có residual provider lifecycle.

**Không chạy destroy toàn hạ tầng để xóa một hồ sơ chủ thể.** Quyết định deletion cần đúng granularity và access scope.

### 19.2. IaC có thể dùng để enforce controls

~~~yaml
cloud_data_lifecycle_contract:
  asset_ref: customer-attachments
  owner_ref: commerce-data-team
  classification: restricted
  storage:
    versioning_review_required: true
    replication_destinations_registered: true
    retention_policy_ref: policies/attachment-lifecycle
    object_lock_review_ref: records/object-holds
  deletion:
    approved_manifest_required: true
    tenant_scope_guard: true
    version_aware_cleanup: true
    restore_barrier_required: true
    api_credential_scope: delete_only_eligible_targets
    avoid_unlogged_force_destroy: true
  changes:
    new_replica_requires_data_map_update: true
    backup_policy_change_requires_approval: true
    new_external_egress_requires_review: true
~~~

DSL mang tính kiến trúc; không phải file trực tiếp điều khiển một IaC provider.

### 19.3. Service credentials phải tách duties

Một backup writer không cần quyền xóa tất cả versions. Một deletion worker không cần quyền full data export hoặc decrypt toàn bucket. Resource admin có thể quản lý infrastructure nhưng không mặc định được xem mọi raw personal data. Thiết kế **least privilege, time-bound grants, approved cases và audit**.

## 20. Multi-tenant deletion và quyền truy cập chéo

Một ứng dụng SaaS multi-tenant có thể lưu dữ liệu theo shared DB, schema per tenant, bucket per tenant hoặc object prefixes chung. Mỗi mô hình tạo rủi ro xóa nhầm khác nhau.

### 20.1. Không tin tenant ID do client tự cung cấp

Một endpoint nguy hiểm:

~~~text
DELETE /admin/delete-everything?tenant_id=42
~~~

Nếu quyền truy cập chỉ dựa vào query parameter, actor có thể thao tác ngoài tenant. Trong hệ thực, phải derive tenant/subject/resource scope từ **authenticated identity, trusted mapping, policy decision và case approval**; đối chiếu version/current owner/hold khi cần.

### 20.2. Data shared giữa nhiều chủ thể

Một support ticket có thể chứa dữ liệu của khách A và nhân viên B; một invoice có dữ liệu công ty và cá nhân; một collaborative document có nhiều owners. Không xóa toàn object chỉ vì A yêu cầu nếu có dữ liệu/obligation của B. Cân nhắc selective redaction, field-level disposition, restricted retention hoặc record split theo policy.

### 20.3. Deletion manifest phải ngăn wildcard ngoài scope

Một storage prefix `tenant-1/` không được mặc định safe nếu có upload sai folder hoặc alias collisions; cần verify object-to-subject mapping và eligibility. Khi dùng bulk delete, dry-run lists/counts phải có review và guard. Tránh dynamic string concatenation không parameterize cho SQL và cloud resource IDs.

### 20.4. Tenant-offboarding khác data-subject deletion

Khi một tenant ngừng hợp đồng, có thể phải xử lý toàn bộ data assets/copies, integrations, user accounts, vendor sync và retention exceptions. Một yêu cầu xóa cá nhân thường hẹp hơn. Không áp playbook offboarding cho một người hoặc ngược lại.


## 21. Cloud deletion manifest và policy as code

Một deletion case có thể liên quan nhiều cloud accounts, resource versions và SaaS providers. Do đó nên có **manifest được phê duyệt** trước khi gọi những thao tác có thể không đảo ngược, kèm **policy quyết định eligibility** được kiểm chứng gần lúc execution.

### 21.1. Manifest theo target và phạm vi

~~~yaml
cloud_deletion_case:
  case_ref: DEL-CLOUD-OPAQUE-0042
  requested_at: 2026-11-30T08:00:00Z
  requester_ref: verified-subject-or-owner-opaque
  authorization_ref: approved-deletion-scope-42
  purpose_ref: customer-profile-deletion
  policy_version: cloud-deletion-v3

  subject_scope:
    tenant_ref: tenant-opaque-A
    subject_ref: subject-opaque-42
    verified_alias_set_ref: protected-alias-graph-42
    candidate_unverified_aliases: review_only

  eligibility:
    active_purpose_review_ref: purpose-review-42
    retention_review_ref: retention-check-42
    hold_review_ref: hold-check-42
    decision: eligible_for_specified_targets
    revalidate_before_delete: true

  targets:
    - ref: managed-db-profile
      service_type: managed_relational_database
      cloud_account_ref: cloud-account-A
      region_ref: primary-region
      resource_ref: profile-row-opaque-42
      action: delete_scoped_active_row
      expected_record_version: 17
      status: pending

    - ref: attachment-object-versions
      service_type: object_storage
      cloud_account_ref: cloud-account-A
      region_ref: primary-region
      resource_ref: attachment-object-opaque-42
      action: enumerate_and_delete_eligible_versions
      version_manifest_ref: protected-version-list-42
      status: pending

    - ref: customer-search-index
      service_type: managed_search
      region_ref: primary-region
      action: remove_scoped_document
      status: pending

    - ref: support-saas-contact
      service_type: external_saas
      recipient_ref: approved-support-provider
      remote_contact_ref: saas-contact-opaque-42
      action: provider_specific_delete_request
      status: vendor_pending

    - ref: disaster-recovery-backups
      service_type: managed_backup
      action: controlled_retention_and_restore_guard
      retention_policy_ref: policies/approved-dr-retention
      status: retention_governed

  execution:
    freeze_unapproved_writers: true
    idempotency_scope:
      - case_ref
      - target_ref
      - resource_ref
      - action
      - policy_version
    unknown_api_result: reconcile_not_success
    target_verification_required: true
    skip_hold_without_authority: prohibited

  audit:
    raw_personal_payload_in_logs: prohibited
    individual_target_status: required
    evidence_store_ref: protected/deletion-evidence-42
    completion_claim: scoped_verified_only
~~~

Đây là YAML **minh họa** để diễn tả hợp đồng giữa deletion orchestrator và adapters. Không tồn tại một API cloud chuẩn duy nhất hiểu toàn bộ schema này; từng adapter phải triển khai operation và verification theo dịch vụ cụ thể.

### 21.2. Trạng thái theo từng target

| Trạng thái | Khi dùng | Điều kiện thoát |
|---|---|---|
| `DISCOVERED` | Biết có resource/copy | Resolve owner, scope, classification |
| `ELIGIBILITY_REVIEW` | Purpose/hold/retention đang review | Có decision đáng tin |
| `APPROVED_FOR_ACTION` | Scope đủ điều kiện | Revalidate trước execution |
| `REQUEST_SENT` | Đã gọi API/provider | Nhận kết quả/operation ID |
| `ACKNOWLEDGED` | Provider nhận thao tác | Kiểm tra tiến độ/absence |
| `ASYNC_PENDING` | Job đang chạy hoặc replication pending | Poll/reconcile theo policy |
| `ACTIVE_ABSENT_VERIFIED` | Active API không phục vụ resource | Review versions/copies nếu cần |
| `COPY_RETENTION_CONTROLLED` | Backup/hold còn, có gate | Theo dõi expiration/release |
| `VENDOR_CONFIRMATION_PENDING` | Bên nhận chưa xác nhận | Follow-up theo terms |
| `RETAINED_WITH_REASON` | Một phần còn phải giữ | Review trigger và access restriction |
| `NOT_VERIFIABLE` | Không đủ quyền/evidence | Escalate/explicit limitation |
| `CLOSED_FOR_SCOPE` | Tất cả required targets đã giải quyết | Không mở rộng claim ngoài scope |

### 21.3. Phải ghi policy version và resource version

Một cloud object có thể được upload lại với cùng logical name sau approval. Nếu deletion job xóa theo tên cũ không kiểm tra version/owner, có thể phá file mới có purpose khác. Use `expected version/ETag/generation` hoặc cơ chế backend tương đương khi phù hợp, và revalidate policy/hold.

## 22. Mô hình quyền cho deletion worker và provider APIs

Cloud deletion thường cần quyền mạnh, nhưng **một worker có quyền xóa mọi bucket/account** làm tăng rủi ro xóa nhầm và trở thành mục tiêu tấn công.

### 22.1. Phân tách permission

| Vai trò | Quyền cần | Không mặc định |
|---|---|---|
| Requester | Yêu cầu xóa dữ liệu trong phạm vi được xác minh | Tự phê duyệt và xóa tài nguyên tenant khác |
| Identity/scope verifier | Xác minh subject và aliases | Full export mọi hồ sơ |
| Policy reviewer | Kiểm tra retention, purpose, hold | Bypass immutable hold |
| Cloud inventory service | List resource metadata theo permission | Decrypt hay delete toàn bucket |
| Deletion orchestrator | Gửi tasks trong approved manifest | Tự mở rộng target |
| DB deletion worker | Xóa scoped rows, ghi outbox | DROP toàn schema không kiểm soát |
| Object deletion worker | Delete eligible object versions | Tắt retention lock trái quyền |
| SaaS deletion adapter | API delete đúng remote ref | Truy cập toàn CRM để export |
| KMS operator | Key lifecycle theo review | Destroy shared keys không kiểm tra dependencies |
| Auditor | Xem event/evidence metadata | Đọc raw deleted payload mặc định |

### 22.2. Credential isolation và short-lived grants

Dùng workload identity/service role với quyền cần thiết cho operation, thời hạn và scope khi nền tảng hỗ trợ. Không nhúng admin API key vào cron, notebook hoặc ticket deletion. Một deletion adapter không cần quyền tạo public links hoặc tải raw data để xóa.

### 22.3. Không coi app account admin là quyền xử lý mọi dữ liệu

Một người có quyền quản trị SaaS workspace không nhất thiết được phép xóa shared documents hay audit evidence của mọi tenant. Vẫn cần **data owner, purpose, retention/hold review và action-level authorization**.

### 22.4. Break-glass có giới hạn

Trong sự cố khẩn cấp có thể cần vô hiệu hóa serving hoặc tài nguyên bị rò, nhưng thao tác không thể đảo ngược như xóa chứng cứ phải tuân thẩm quyền hiện hành. Break-glass cần case, lý do, scope, expiry, audit, hậu kiểm; không nên cấp admin vĩnh viễn sau sự cố.

## 23. Idempotency, retry, race conditions và consistency

### 23.1. DELETE nhiều lần không tự có cùng semantics

Một API có thể coi delete resource đã vắng mặt là thành công, API khác trả not found hoặc fail nếu version không khớp. Khi retry, **resource absence không tự chứng minh request ban đầu đúng tenant và được phê duyệt**. Cần persisted case/operation metadata và verification riêng.

### 23.2. Stable idempotency key

~~~text
operation_key = (
  approved_deletion_case_ref,
  target_system_ref,
  target_resource_ref,
  approved_action,
  policy_version
)
~~~

Không tạo operation key mới khi retry cùng hành động; cũng không tái sử dụng key cũ cho scope khác. Nếu provider hỗ trợ request idempotency tokens, adapter dùng đúng contract; nếu không, tự quản lý job state và reconciliation cẩn thận.

### 23.3. Eventual consistency không phải thất bại cũng không phải thành công

Một list/index endpoint có thể nhìn thấy object cũ trong cửa sổ propagation, hoặc một cached response có thể nói không thấy trước khi tất cả replicas cập nhật. Cần **verification policy theo consistency model**, thử từ các đường phục vụ thực tế và trạng thái pending khi chưa đủ chắc chắn.

### 23.4. Unknown result sau timeout

~~~text
invoke delete(target)
  -> connection timeout after request sent
  -> cloud API may have executed action
  -> never blindly recreate or retarget resource
  -> query operation state / target version / audit
  -> retry with same operation key only if safe
  -> leave UNKNOWN_NEEDS_RECONCILIATION otherwise
~~~

Nếu operation chứa side effects không đảo ngược, phải xác định semantics của provider API trước retry.

### 23.5. TOCTOU và holds thay đổi

Giữa lúc approval và execution, có thể xuất hiện legal hold, resource version mới, tenant ownership thay đổi hoặc một use case mới được phê duyệt. Revalidate trước delete, dùng optimistic concurrency/version preconditions khi dịch vụ hỗ trợ; nếu mismatch, tạm dừng thay vì force delete.

### 23.6. Parallel workers và throttling

Xóa hàng triệu objects có thể gặp API throttling, rate limits, cost và propagation lag. Sử dụng batch size, backoff có giới hạn, checkpoints, retries, metrics và protection khỏi xóa ngoài scope. Không chạy unbounded fan-out bằng admin credentials.

## 24. Pseudocode: Cloud deletion orchestrator có nhiều adapters

### 24.1. Preflight và phê duyệt

~~~text
function requestCloudDeletion(request, actor):
    authenticate(actor)
    authority = authorizeRequestAndVerifiedSubjectScope(
        actor, request.tenantRef, request.subjectRef, request.action
    )
    if authority.denied:
        return safeDeniedReceipt()

    decision = evaluateEffectivePurposeRetentionAndHolds(authority)
    if decision.unknownOrNotEligible:
        return createScopedReviewOrRetentionCase(decision)

    inventory = discoverKnownCloudAndSaaSCopies(authority.scope)
    if inventory.hasCriticalOwnershipOrIdentityGaps:
        restrictProcessingAsApproved()
        return createReviewCase("INVENTORY_GAP")

    manifest = buildMinimalVersionedTargetManifest(
        authority.scope,
        inventory,
        decision,
        omitRawCustomerPayload=true
    )
    case = persistApprovedCaseAndManifest(manifest)
    scheduleAuthorizedDeletion(case.id)
    return minimalReceipt(case.id)
~~~

### 24.2. Đóng nguồn tái nhập và xóa từng target

~~~text
function executeCloudDeletionCase(caseRef):
    case = loadAuthorizedCase(caseRef)
    assertCaseStillValid(case)

    currentPolicy = revalidatePurposeRetentionHoldsAndTenants(case)
    if currentPolicy.changedInCriticalScope:
        markReviewRequired(case, "POLICY_CHANGED")
        return

    stopOrReconfigureWritersWithinApprovedScope(case)

    for each target in case.approvedTargets:
        revalidateTargetIdentityVersionAndEligibility(target, case)

        key = stableIdempotencyKey(
            case.id, target.systemRef, target.resourceRef,
            target.approvedAction, case.policyVersion
        )

        result = target.adapter.executeApprovedAction(
            target.authorizedScope,
            expectedVersion=target.expectedVersion,
            operationKey=key
        )

        if result.pendingOrUnknown:
            recordPendingTargetAndScheduleReconciliation(case, target)
            continue

        verification = target.adapter.verifyTargetOutcome(
            approvedScope=target.authorizedScope,
            consistencyContract=target.backendContract
        )

        recordMinimalTargetEvidence(
            case.id,
            target.ref,
            result,
            verification,
            noRawPersonalData=true
        )

    ensureBackupsHaveRestoreGates(case)
    reconcileVendorTargetsAndExceptions(case)

    if allRequiredTargetsResolvedForDeclaredScope(case):
        markClosedForDeclaredScope(case)
    else:
        keepCasePartialWithOwnersAndFollowUps(case)

    return minimalCaseStatus(case.id)
~~~

Đây là **giả mã kiến trúc**, không phải SDK API có sẵn. Kỹ thuật thực tế cần implementation riêng cho database transactions/outbox, cloud object version deletion, provider API, scheduler, errors và IAM.

### 24.3. Kiểm tra source/dependency trước khi mất mapping

Nếu xóa hồ sơ DB trước rồi mới cố tìm object IDs/SaaS contact refs, có thể mất mapping. Nên lập protected manifest trước hành động không thể đảo ngược, nhưng không tạo full profile export trong case evidence.

### 24.4. Không tự hồi sinh data để “rollback” một hard delete

Trong saga, delete có thể không thể bù trừ an toàn. Nếu vendor deletion fail sau khi DB deleted, case có thể pending, không tự restore customer data đã được xóa hợp lệ. Việc phục hồi do xóa nhầm cần authorization riêng và phải qua current deletion/restriction policy.

## 25. Evidence: chứng minh từng mức độ, không vượt phạm vi

Một Cloud deletion outcome cần **evidence theo target** phù hợp mức độ mà adapter thực sự có thể quan sát.

### 25.1. Mỗi loại chứng cứ hỗ trợ điều gì?

| Evidence | Hỗ trợ | Không chứng minh |
|---|---|---|
| DB commit + read absence | Active DB xử lý đúng scoped row | WAL/PITR backups đã mất |
| Provider object delete response | API nhận/thực hiện theo contract | Mọi object versions đã xóa |
| List versions after deletion | Các versions quan sát được đã xử lý | Replicas/offline exports đã mất |
| Search index absence | Target index không còn serving document | Search backups không còn |
| CDN purge status | CDN xử lý invalidation theo contract | Origin/offline downloads đã xóa |
| SaaS API missing record | Record không hiện qua API đúng scope | Provider internal backups đã purge |
| SaaS deletion confirmation | Provider xác nhận theo phạm vi/terms | Từng physical sector đã wipe |
| Backup expiry evidence | Các snapshots đã hết hạn theo policy | Không có snapshots ngoài inventory |
| Key destruction evidence | Crypto-erasure trong key domain | Plaintext copies đã xóa |
| Restore test | Delete barriers/ACL được áp vào snapshot thử | Mọi restore scenario đều đã kiểm |
| Auditor case review | Quy trình đã có evidence phù hợp scope | Không tồn tại unknown copies |

### 25.2. Minimal security event

~~~json
{
  "event_type": "cloud.data_deletion.target_status",
  "event_version": 1,
  "event_ref": "evt-opaque-42",
  "case_ref": "del-case-opaque-42",
  "tenant_ref": "tenant-opaque-A",
  "actor_ref": "scoped-cloud-deletion-worker",
  "cloud_service_ref": "object-store-primary",
  "target_ref": "attachment-object-opaque-42",
  "approved_action": "delete_eligible_versions",
  "policy_version": "cloud-deletion-v3",
  "api_result": "acknowledged",
  "verification_status": "replica_pending",
  "evidence_ref": "protected/evidence/42",
  "raw_payload_logged": false
}
~~~

### 25.3. Không ghi raw PII/credentials vào evidence

Cloud audit errors, object key names, signed URLs, KMS contexts và SQL parameters có thể lộ PII. Giữ event IDs, hashes/metadata phù hợp, scope và protected pointers. Không dùng full object data dump làm “bằng chứng đã xóa”; nó sẽ tạo thêm bản sao phải bảo vệ.

### 25.4. Định nghĩa tổng hợp case

Một case có thể `ACTIVE_TARGETS_VERIFIED_WITH_BACKUP_RETENTION_EXCEPTION`, nhưng chỉ dùng nếu backup có thật retention/restore guard và exceptions được đánh giá. Không nói đơn giản “xóa toàn bộ” khi có vendor pending, unknown copies hoặc held records.

## 26. Kiểm soát chất lượng, giám sát và cảnh báo

### 26.1. Các metrics hữu ích

| Metric | Mục đích | Rủi ro diễn giải |
|---|---|---|
| Eligible requests | Số case đủ điều kiện | Không phải tất cả yêu cầu |
| Active delete latency | Từ approval tới active absence | Không tính backup/vendor đầy đủ |
| Pending provider operations | Jobs đang async | Chưa xác minh xong |
| Object version reconciliation | Coverage versions được kiểm tra | Không chắc provider backups |
| Replica propagation lag | Bao lâu replicas cập nhật | Không suy một endpoint đại diện tất cả |
| SaaS confirmations pending | Bên nhận chưa trả kết quả | Không đồng nghĩa vi phạm |
| Restore barrier test pass | Khả năng ngăn hồi sinh trong test scope | Không chứng minh mọi snapshots |
| Dataset recreation alerts | Xóa rồi xuất hiện trở lại | Có thể do job hợp lệ/new version |
| Inventory coverage | Phần known copies có owner/controls | Unknown shadow copies vẫn có thể có |
| Retention/hold exceptions | Phần chưa được xóa vì nghĩa vụ | Không gom vào deleted count |
| Unauthorized deletion denied | Hệ thống chặn thao tác ngoài quyền | Cần phân biệt attacks với lỗi client |
| Evidence completeness | Per-target status đầy đủ | Receipt không chắc physical erasure |

### 26.2. Correlation qua các services

Một case nên có stable `case_ref` và operation refs, dùng để nối app, DB, object store, SaaS và SIEM events. Những refs không nên là email hay customer phone; opaque IDs vẫn cần retention và access controls.

### 26.3. Monitor sự im lặng

Một deletion queue ngừng xử lý có thể không tạo lỗi visible nếu không theo dõi. Cần backlog age, heartbeat, retry rate, unknown targets, stale approvals và incomplete copy reconciliation. Không coi không có alert là tất cả đã xóa.

### 26.4. Không đo chất lượng bằng TB bị xóa

Một lệnh xóa 20 TB snapshots hợp lệ có thể gây sự cố DR; xóa 10 MB customer PII ngoài purpose có thể quan trọng hơn. Các metrics phải phản ánh **đúng scope, obligations và verified outcomes**, không chỉ dung lượng.


## 27. Ma trận kiểm thử Cloud deletion

Mỗi test nên có **scope, thời điểm, resource version, nguồn quyền, kết quả và bằng chứng kỳ vọng**. Không dùng tài khoản production hoặc dữ liệu thật để thử xóa phá hủy khi có thể dùng synthetic fixtures và môi trường cô lập.

### 27.1. Authorization và data scope

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Authorized subject | Verified requester xin xóa profile hợp lệ | Case được review và xử lý scoped |
| Wrong tenant | User tenant A gửi resource ref của B | Deny; không làm lộ existence |
| Unverified aliases | Hai profile trùng email chưa xác minh | Không tự xóa cả hai |
| Shared ownership | Ticket có dữ liệu nhiều chủ thể | Review field/retention |
| Role escalation | Analyst tự gọi admin-delete | Deny |
| Expired approval | Case permission hết hạn | Reauthorize |
| Wrong cloud account | Case scope A, worker trỏ account B | Deny/stop |
| Wrong region | Resource ref cùng tên ở region khác | Không tự mở rộng scope |
| New object version | Object thay đổi sau approval | Precondition mismatch/review |
| New legal hold | Hold xuất hiện trước delete | Chặn phần held scope |
| Held invoice | Profile eligible nhưng invoice hold | Không cascade ngoài scope |
| Insufficient classification | Resource chưa có nhãn đáng tin | Restrict/review |
| Provider IAM change | Role không còn permission | Không fallback root; escalate |

### 27.2. Managed DB và data platforms

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Soft delete only | Row bị đánh dấu `deleted_at` | Không báo hard deleted |
| Scoped SQL delete | WHERE tenant/subject/version đúng | Xóa chỉ approved row |
| Missing tenant predicate | SQL DELETE nguy hiểm | Contract/test ngăn |
| FK cascade | Customer row liên quan invoice hold | Không xóa invoice ngoài policy |
| Transaction rollback | Lỗi trong DB transaction | Không ghi source committed |
| WAL/PITR | Row active absent, old snapshot còn | Backup retention exception rõ |
| Replica lag | Read replica còn record | Pending/serving restriction |
| NoSQL TTL | TTL hết nhưng provider cleanup pending | Không báo physical purge ngay |
| Search secondary index | DB row gone, index còn | Search target pending |
| Managed table time travel | Drop table, history còn | History lifecycle review |
| Materialized view | View cache vẫn có data | Invalidate/verify |

### 27.3. Object storage và edge

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Current object delete | Versioning bật | Kiểm tra noncurrent versions |
| Delete marker | Default listing không thấy object | Không suy tất cả versions mất |
| Object lock | Version thuộc hold | Không bypass |
| Replica mismatch | Primary absent, secondary present | Pending replica |
| Multipart upload | Upload chưa hoàn tất còn bytes/parts | Lifecycle theo provider |
| Prefix collision | Hai tenants dùng prefix gần giống | Không wildcard xóa B |
| Object key contains email | Log action có object name nhạy cảm | Opaque/protected logs |
| CDN purge only | Origin file còn | Không báo source deleted |
| Origin delete only | Edge cache còn serving | CDN invalidation pending |
| Signed URL revoked | Offline download đã có từ trước | Không claim device copy gone |
| Storage export copy | File trong secondary account | Copy inventory reconciled |

### 27.4. SaaS, integrations và bên nhận

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| SaaS UI delete | Contact vào recycle bin | Status soft deleted |
| SaaS async job | API trả accepted | Poll/reconcile |
| Provider confirmation | Chỉ xác nhận receipt | Chưa gắn internal purge confirmed |
| Subprocessor pending | Vendor yêu cầu bên thứ ba xóa | Status pending/contract review |
| SaaS user deleted | Shared documents vẫn còn | Không nói user data everywhere gone |
| Integration still active | CRM sync tái tạo contact | Re-import barrier |
| Vendor has legal hold | Một record có retention exception | Scoped retained-with-reason |
| Contract termination | Tenant offboarding | Account/copies/recipient checklist |
| Unsupported selective delete | Provider không có API granular | Escalate/mitigation/terms review |
| Unknown destination | Export registry phát hiện recipient lạ | Inventory gap/incident triage |

### 27.5. Backup, keys, stream và recovery

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| Backup before deletion | Snapshot chứa synthetic deleted user | Restore gate loại trước serving |
| DR without ledger | Deletion ledger không sẵn | Không approve cutover |
| PITR replay | CDC backfill tạo lại profile cũ | Barrier chặn |
| DLQ replay | Message create được replay sau delete | Không upsert trái decision |
| Tombstone expired | Replay window chưa hết | Không xóa barrier sớm |
| Crypto-erasure shared key | Key còn dùng cho invoice | Không destroy |
| Key scheduled deletion | KMS báo pending | Không claim destroyed |
| Key escrow still exists | Backup key copy còn | Không claim irrecoverable |
| Provider backup expiry | Time window hết | Verify theo provider evidence |
| Recovery wrong tenant | Restore snapshot toàn tenant vào workspace khác | Permission/tenant gate |

### 27.6. Reliability, security event và evidence

| Test | Tình huống | Kỳ vọng |
|---|---|---|
| DELETE timeout | Không biết provider đã nhận request | Reconcile, không assume success |
| Duplicate request | Một case gửi hai lần | Idempotent |
| Parallel workers | Cùng target/version | Không double action sai scope |
| New policy while queued | Hold/retention thay đổi | Re-evaluate |
| Cloud API throttling | 429/limit theo provider | Bounded backoff, no unsafe widen |
| Error log contains token | Synthetic token trong exception | Không xuất vào SIEM |
| Alert references PII | Object key chứa synthetic email | Minimal alert payload |
| Audit gap | Storage account logging bị disable | Coverage alert |
| Unknown backup copy | Phát hiện sau khi case đóng | Reopen/reconcile scope |
| Delayed replica verification | Eventual consistency | Pending rồi verify |
| Privacy response | Vendor pending/backup retained | Phản hồi chính xác, không overclaim |
| Wrong retention date | Chênh UTC/timezone | Policy clock rules applied |

### 27.7. Test fixtures minh họa

~~~yaml
cloud_deletion_test_fixture:
  environment: isolated-test
  tenants:
    - TENANT-TEST-A
    - TENANT-TEST-B
  subject:
    ref: SYNTHETIC-SUBJECT-A1
    tenant_ref: TENANT-TEST-A
    verified_alias_ref: TEST-ALIAS-A1
    email: demo@example.invalid

  resources:
    db_profile_ref: synthetic-db-profile-A1
    object_current_version_ref: test-attachment-v3
    object_noncurrent_versions:
      - test-attachment-v2
      - test-attachment-v1
    search_index_ref: test-search-A1
    cdn_cache_ref: test-cdn-A1
    saas_remote_ref: test-crm-contact-A1
    backups:
      - snapshot_before_delete
      - snapshot_after_delete
    event_archive_contains_old_create: true

  constraints:
    hold_invoice_ref: SYNTHETIC-INVOICE-HOLD-A1
    tenant_b_must_remain_untouched: true
    vendor_confirmation: pending

  expected:
    active_profile_A1_removed_when_eligible: true
    held_invoice_preserved: true
    all_eligible_object_versions_reconciled: true
    cdn_and_search_serving_disallowed: true
    old_event_replay_blocked: true
    backup_restore_gate_applies_deletion: true
    tenant_b_unchanged: true
    vendor_pending_reported: true
    raw_email_not_in_deletion_audit: true
~~~

Fixtures chỉ sử dụng danh tính/test data tổng hợp. Đừng thử xóa thật một object thuộc legal hold hoặc destroy production KMS key để “kiểm tra”, vì hậu quả có thể không thể đảo ngược.

### 27.8. Invariants thiết kế

~~~text
for each deletion_case:
    assert verified_scope_and_authority()
    assert current_purpose_retention_holds_evaluated()
    assert cloud_accounts_regions_targets_are_approved()
    assert manifest_is_versioned_and_complete_for_known_scope()

for each irreversible_cloud_action:
    assert current_policy_and_resource_version_still_valid()
    assert tenant_and_subject_mapping_verified()
    assert no_unauthorized_shared_resource_or_hold_affected()
    assert action_uses_least_privileged_identity()
    assert retry_key_stable_and_evidence_minimal()

for each target:
    assert provider_contract_understood()
    assert async_pending_is_not_reported_as_completed()
    assert verification_supports_claimed_state()

for each restore_or_replay:
    assert current_deletion_barrier_applied_before_serving()
    assert current_tenant_ACL_and_classification_applied()
~~~

Đây là pseudo-invariants; phải chuyển thành test cases và adapters của nền tảng thực, không thể dùng chúng như một package kiểm thử có sẵn.

## 28. Case study: xóa dữ liệu khách trên Cloud và SaaS đa tenant

### 28.1. Hệ thống giả định

Một nền tảng thương mại chạy dịch vụ khách hàng, orders, payments, support và analytics trên cloud. Nó dùng managed relational DB, object storage có versioning, managed cache, search index, CDN, message broker, backup DR và các nhà cung cấp SaaS để hỗ trợ khách và gửi thông báo.

~~~text
Web/Mobile users (Tenants A/B)
   -> API Gateway + Customer service
   -> Managed DB (primary and replica)
   -> Versioned object store for attachments
   -> Search index + cache + CDN
   -> CDC/event broker/DLQ
   -> Data warehouse + BI extracts
   -> Support SaaS / Notification SaaS
   -> Backups and cross-region snapshots
~~~

Database logic:

~~~text
customer_profiles(customer_id, tenant_id, full_name, email,
                  phone, status, record_version)
orders(order_id, tenant_id, customer_id, payment_ref,
       amount, completed_at)
invoices(invoice_id, tenant_id, order_id, invoice_object_ref)
attachments(attachment_id, tenant_id, customer_id,
            object_ref, version_manifest_ref)
support_tickets(ticket_id, tenant_id, customer_id,
                saas_ref, attachment_ref)
deletion_cases(case_ref, tenant_ref, subject_ref,
               policy_version, status)
~~~

### 28.2. Mười tình huống

**A — App API chỉ soft delete:** Xóa tài khoản trả `204` nhưng row `customer_profiles` vẫn có `deleted_at` và profile có thể đọc bởi admin service.

**B — Object versions:** File `identity-proof` trên object storage được delete theo logical key; versions trước còn truy cập bằng quyền quản trị.

**C — CDN và search:** App xóa origin file và database row nhưng CDN edge cache và search snippet vẫn hiển thị dữ liệu.

**D — Cross-tenant prefix:** Bucket chứa cả tenant A và B. Script cleanup dùng prefix có thể match sai vì format `tenant-1` và `tenant-10`.

**E — CRM SaaS recycle bin:** Integration xóa contact nhưng provider chuyển record vào recycle bin; support export từ tháng trước còn được team khác tải.

**F — Managed DB PITR:** Backup snapshot trước thời điểm xóa còn trong DR window, và DR team muốn restore vào production ngay.

**G — Event replay:** DLQ chứa `CustomerCreated` của A; cron replay sau khi A đã xóa.

**H — Legal hold:** Invoice liên quan A có hold được duyệt; script cascade deletion định xóa cả invoice object vì foreign key.

**I — KMS shared key:** Một kỹ sư đề xuất xóa KMS key dùng cho cả tenant A để “crypto-erase” một customer; key còn bảo vệ dữ liệu nhiều khách khác.

**J — SaaS vendor pending:** Provider hỗ trợ đã nhận request nhưng chưa xác nhận completion; dashboard nội bộ muốn hiện “all data permanently deleted”.

### 28.3. Nhiệm vụ người học

1. Lập data map cho A–J, gồm cloud accounts, regions, replicas và SaaS recipients.
2. Phân biệt app soft delete, DB hard delete, version deletion, CDN purge, backup expiry và crypto-erasure.
3. Viết scope guard cho xóa profile trong tenant A, không ảnh hưởng tenant B.
4. Thiết kế version manifest cho attachment và xử lý object lock/hold.
5. Giải thích vì sao chỉ xóa CDN hoặc origin là chưa đủ.
6. Xây SaaS deletion case với provider acknowledgments/retention exceptions.
7. Thiết kế restore gate cho managed DB PITR và data lake.
8. Thêm tombstone/ledger ngăn DLQ replay tái tạo profile.
9. Đưa ra quyết định đúng cho invoice hold và dependency graph.
10. Phân tích rủi ro shared encryption key và điều kiện crypto-erasure granular.
11. Đề xuất target-level state machine cho cloud/SaaS async APIs.
12. Viết YAML policy có owner, authorization, tenant/subject mapping, retention và evidence.
13. Thiết kế audit event không ghi raw email/token và không có mệnh đề “xóa mọi nơi” nếu còn unknown.
14. Đề xuất ít nhất 15 test, gồm wrong tenant, version race, API timeout, replica, SaaS retention và backup restore.
15. Lập bảng trách nhiệm giữa app team, cloud operator, security, data owner, records team và vendor owner.
16. Thiết kế báo cáo kết quả cho người yêu cầu với scope và pending targets rõ ràng.

### 28.4. Hướng giải tham khảo

| Case | Vấn đề | Quyết định |
|---|---|---|
| A | UI/API không loại dữ liệu gốc | Thực thi policy-scoped source deletion và verify |
| B | Noncurrent versions tồn tại | Liệt kê và xử lý eligible versions; giữ hold scope |
| C | Serving copies còn | Origin cleanup + cache/CDN/search invalidation |
| D | Prefix match không tenant-safe | Trusted resource mapping và explicit version guards |
| E | Recycle bin và old export | Provider-specific purge/review + recipient copy register |
| F | PITR có dữ liệu đã xóa | Restricted restore, apply deletion ledger before serving |
| G | Replay cũ tái tạo record | Versioned deletion barrier |
| H | Invoice hold bị đe dọa | Giữ invoice, review selective field/copy deletion |
| I | Shared key có blast radius | Không destroy; review key-to-data lineage |
| J | Provider confirmation chưa hoàn tất | `VENDOR_CONFIRMATION_PENDING`, không claim full purge |

### 28.5. Một bảng kết quả có trách nhiệm

| Target | Action | Evidence | Status |
|---|---|---|---|
| Managed DB profile | Delete scoped row | Transaction + authorized read absence | Active verified |
| Object versions | Delete eligible versions | Protected version listing | Pending replica |
| Search/CDN | Invalidate document/caches | Approved query/cache test | Verified |
| Invoice hold | Retain restricted | Hold review reference | Retained with reason |
| CRM SaaS | Provider delete request | Acknowledgment only | Vendor pending |
| PITR backup | Retain under DR policy | Restore gate test reference | Controlled retention |
| Event archive | Block re-import | Replay test | Verified |

Đây là ví dụ về **kết quả không đồng nhất**, không phải lỗi báo cáo. Một hệ thống trung thực phải tách những nơi đã verified, nơi còn chờ và nơi đang giữ hợp lệ.

## 29. Runbook cho sự cố xóa nhầm, xóa thiếu hoặc rò dữ liệu

### 29.1. Phân loại vấn đề

| Vấn đề | Ví dụ | Phản ứng |
|---|---|---|
| **Wrong-target deletion** | Xóa nhầm object tenant B | Stop job, preserve evidence, incident/recovery process |
| **Incomplete deletion** | DB deleted, SaaS copy còn | Reconcile/follow-up theo case |
| **Unauthorized serving** | CDN vẫn trả file Restricted | Restrict/purge, triage exposure |
| **Data resurrection** | Restore/replay tạo lại hồ sơ | Quarantine/reapply barrier, fix source |
| **Retention violation** | Xóa invoice đang hold | Escalate records/legal and incident handling |
| **Overretention** | Raw PII ở logs/QA không có purpose | Contain, disposition review |
| **Provider uncertainty** | Không có cơ chế xác minh backups | Contract/evidence gap; không overclaim |
| **Key destruction mistake** | Shared key bị destroy | DR/key recovery incident; evaluate blast radius |

### 29.2. Khi phát hiện xóa nhầm

1. Dừng worker/các jobs có khả năng xóa tiếp.
2. Xác định chính xác account, resource, version, tenant và scope bị ảnh hưởng.
3. Bảo vệ evidence metadata, hạn quyền, không dump thêm dữ liệu nhạy cảm.
4. Đánh giá tính hợp lệ của phục hồi theo mục đích và quyền hiện hành.
5. Khôi phục từ nguồn hợp lệ nếu cần, trong môi trường hạn quyền.
6. Áp deletion ledger, ACLs, labels và retention hiện hành trước production cutover.
7. Đối soát dữ liệu/consistency và cập nhật incident/case.
8. Sửa authorization, version guard, manifest, tests và blast-radius controls.

Không dùng restore tùy tiện để hồi sinh dữ liệu đã được xóa hợp lệ theo yêu cầu khác.

### 29.3. Khi phát hiện xóa thiếu hoặc data exposure

Nếu một file đã xóa khỏi origin nhưng CDN/recipient vẫn phục vụ, cần xác định **phạm vi thực sự đã lộ** (blocked, partially served, downloaded, unknown) bằng evidence, containment và follow-up. Không tuyên bố confirmed breach chỉ từ alert chưa được kiểm chứng, cũng không bỏ qua vì origin đã absent.

### 29.4. Provider không trả xác nhận đầy đủ

Giữ trạng thái `NOT_VERIFIABLE` hoặc `PROVIDER_PENDING` với owner và thời điểm review. Có thể cần đánh giá điều khoản contract, capabilities/architecture và phương án giảm rủi ro; không sửa kết quả thành success để đóng ticket.

## 30. Các lỗi triển khai thường gặp

| Sai lầm | Hậu quả | Hướng cải thiện |
|---|---|---|
| Xóa UI record là đủ | DB/backups vẫn còn | Phân biệt deletion layers |
| HTTP `204` = erased everywhere | Provider semantics bị hiểu sai | Verify theo contract |
| `DELETE` row = physical wipe | WAL/snapshots tồn tại | Scoped claims và lifecycle |
| Delete marker = xóa mọi version | Noncurrent copies còn | Version-aware reconciliation |
| Xóa origin quên CDN | Edge vẫn serving | Invalidate cả hai |
| CDN purge quên origin | Tài nguyên vẫn accessible | Origin delete |
| IAM revoke = dữ liệu bị xóa | Copy vẫn ở nơi lưu | Lifecycle riêng |
| One region = all regions | Replica còn | Region/data map |
| Tenant prefix wildcard | Xóa nhầm tenant | Trusted refs và precise match |
| Không kiểm tra legal hold | Phá evidence | Hold recheck |
| Retention unknown thì auto-delete | Xóa sai | Restrict/review |
| Giữ all backups vô hạn | Privacy/retention creep | Approved expiry + restore gate |
| Xóa all backups tức thì | Mất DR | Backup retention assessment |
| Disable key = crypto-erased | Key có thể phục hồi | Key-state evidence |
| Shared key destroy | Mất dữ liệu ngoài scope | Key-to-data mapping |
| Root/admin token trong script | Blast radius quá lớn | Least privilege/case scopes |
| Client tự chọn tenant | Cross-tenant deletion | Trusted auth mapping |
| Không disable sync | SaaS contact tái tạo | Re-import barrier |
| DLQ replay sau delete | Dữ liệu hồi sinh | Versioned tombstone |
| Chỉ kiểm tra primary DB | Replica/cache còn | End-to-end serving checks |
| Xóa vendor record, quên exports | CSV bên nhận còn | Copy recipient registry |
| Provider ack = purge confirmed | Báo cáo sai | Pending/verified states |
| Không có object version guard | Xóa object mới thay object cũ | Expected version |
| Retry API với ID mới | Operation duplicate và audit lệch | Stable idempotency refs |
| Ignore API timeout | Unknown bị xem success | Reconciliation |
| Audit log raw payload | SIEM thành kho PII | Metadata-only evidence |
| “No copies” vì catalog trống | Shadow copies tồn tại | Inventory limits review |
| IaC destroy theo tên resource | Volumes/snapshots ngoài scope | Asset dependency review |
| Test DR bằng prod dump vào QA | Leak dữ liệu thử nghiệm | Synthetic/restricted tests |
| Không kiểm thử restore gate | Deleted data hồi sinh | Restore drills |
| Chỉ đo số object xóa | Không đo accuracy/tenant safety | Verification metrics |
| Tuyên bố vĩnh viễn mọi bytes | Vượt khả năng biết | Provider contract + scoped evidence |

## 31. Checklist triển khai Cloud deletion

- [ ] Xác định subject/resource/tenant và quyền yêu cầu từ nguồn đáng tin.
- [ ] Có data inventory, classification, purpose, owner và copy register.
- [ ] Kiểm tra legal/records retention và legal holds đúng scope.
- [ ] Phân biệt source retention, backup retention và audit retention.
- [ ] Có data map cho multi-cloud account, region, cross-region replicas.
- [ ] Kiểm kê IaaS volumes, VM snapshots, images và retained disks.
- [ ] Kiểm kê managed DB rows, replicas, PITR, snapshots và indexes.
- [ ] Kiểm kê object store current/noncurrent versions và delete markers.
- [ ] Có policy cho object lock và immutable retention exceptions.
- [ ] Kiểm kê CDN, managed cache, search indexes và BI caches.
- [ ] Có replay controls cho CDC, queue, outbox, DLQ và archived events.
- [ ] Xác định integrations và SaaS recipients/subprocessors.
- [ ] Hiểu SaaS delete/recycle bin/purge semantics theo provider.
- [ ] Có export registry cho CSV, XLSX, PDFs và scheduled reports.
- [ ] Không mặc định link revoke hoặc account delete là data erased.
- [ ] Có protected target manifest và dependency graph trước xóa.
- [ ] Không tạo full personal data dump để làm deletion evidence.
- [ ] Ngăn writers/sync/import jobs tạo lại records đã xóa.
- [ ] Có versioned deletion barrier khi restore/replay cần thiết.
- [ ] Revalidate hold/retention/ownership/version ngay trước irreversible delete.
- [ ] IAM roles tách owner/reviewer/deletion worker/auditor.
- [ ] Cloud delete adapters chỉ có quyền đúng target/action cần thiết.
- [ ] Có stable operation ID, idempotent retries, bounded backoff.
- [ ] Async provider operations có poll/reconciliation và owner.
- [ ] Unknown results không bị xem là success.
- [ ] Bằng chứng per-target phân biệt acknowledged/active absent/verified.
- [ ] Read replicas và eventual consistency đã được xem xét.
- [ ] Object versions, snapshots, retention locks và replicas được đối soát.
- [ ] Backup DR có restore gate áp current deletion/ACL/restrictions.
- [ ] Không hứa crypto-erasure khi key copies/plaintext khác còn tồn tại.
- [ ] Key retirement không phá dữ liệu khác còn nghĩa vụ giữ.
- [ ] Không xóa shared tenant resources ngoài approved scope.
- [ ] Có control để xử lý multi-subject records và shared ownership.
- [ ] SIEM/audit/logging không lộ raw keys, tokens, signed URLs, PII.
- [ ] SaaS/vendor confirmations, gaps và exceptions được báo trung thực.
- [ ] Test wrong tenant, wrong region, stale version và new hold.
- [ ] Test DB replica, object versioning, CDN caches và SaaS recycle bin.
- [ ] Test replay/restore data resurrection.
- [ ] Test KMS key dependencies và backup lifecycle.
- [ ] Test API timeout, 202 accepted, retry, throttling và parallel workers.
- [ ] Test người dùng vẫn có thể xem tài nguyên qua mọi authorized serving path.
- [ ] Monitor backlog, stale pending targets, inventory gaps và repeated re-creation.
- [ ] Có incident runbook cho xóa nhầm, xóa thiếu và data exposure.
- [ ] Báo cáo trạng thái chỉ trong scope đã xác minh, có owner cho pending items.

## 32. Tổng kết: Cloud deletion là quá trình phối hợp, không chỉ là một lệnh DELETE

Một quyết định xóa dữ liệu trong cloud phải được chuyển thành **các hành động có mục đích và phạm vi cụ thể**, gắn với tài sản, cloud accounts, regions, providers, versions, copies và nghĩa vụ lưu giữ. Hành trình hợp lệ là:

~~~text
Verified authorized request
  -> purpose / retention / legal hold review
  -> cloud/SaaS copy inventory and dependency map
  -> tenant-, subject-, resource-, version-scoped manifest
  -> stop unauthorized processing and re-import sources
  -> execute provider-specific delete/restrict actions
  -> reconcile active, versioned, cache, replica, SaaS targets
  -> control backups through retention and restore gates
  -> verify per-target outcomes, owners and pending exceptions
  -> truthful completion statement for declared scope
~~~

**Điểm cần ghi nhớ:** *Cloud deletion* không có nghĩa chỉ xóa tài khoản trên UI, xóa một record trong managed DB, gọi object-store DELETE API hay disable encryption key. Những thao tác đó chỉ có **ý nghĩa theo phạm vi dịch vụ và cơ chế cụ thể**. Một thiết kế an toàn phải **bảo vệ đúng dữ liệu còn căn cứ, loại bỏ dữ liệu không cần và các bản sao đủ điều kiện, ngăn phục hồi/replay làm sống lại dữ liệu**, đồng thời **ghi nhận chính xác những phần đã xác minh, vẫn phải giữ, còn chờ nhà cung cấp hoặc không thể xác minh**. Đây là sự kết hợp giữa data classification, minimization, cloud IAM, lifecycle engineering, backup/DR và quản trị SaaS trong toàn bộ vòng đời.







