# Database copy review: rà soát, phê duyệt và kiểm chứng các bản sao cơ sở dữ liệu

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **Database copy review** là gì và phân biệt rà soát bản sao với kiểm tra backup, replication, data classification, access review và deletion verification.
2. Kiểm kê **physical/logical replicas, full/incremental backups, snapshots, point-in-time recovery (PITR), WAL/binlog, CDC, SQL dumps, database clones, data warehouses, caches, search indexes, exports, temporary tables, test fixtures và provider-held copies**.
3. Xác định mỗi bản sao bằng **purpose, data owner, source lineage, tenant/field/row scope, sensitivity labels, recipients, environment, key/IAM policy, retention trigger, deletion method và review state**.
4. Thiết kế **review gate trước tạo copy, review định kỳ và review sau schema/permission/purpose changes**, với decisions APPROVED_SCOPED, REJECTED, NEEDS_REVIEW, EXPIRED, HOLD và UNKNOWN.
5. Áp dụng **data minimization**, lọc dữ liệu nguồn, masked/synthetic datasets và token mapping có scope mà vẫn giữ referential integrity phù hợp bài kiểm thử.
6. Đánh giá rủi ro **cross-tenant access, database credentials, exposed snapshots, SQL exports, logging/trace artifacts, unmanaged replicas, duplicate copies, non-production environments và external recipients**.
7. Phân biệt **logical delete, copy teardown, physical erasure, key revocation, backup expiry, version cleanup và restore reconciliation**; báo cáo đúng phần đã xác minh.
8. Sử dụng **SQL metadata/lineage, YAML policy, Spring Boot-style pseudocode, Mermaid và Gherkin** để biểu diễn review và lifecycle.
9. Xây dựng **ma trận test có positive/negative paths**, phát hiện orphan copies, schema drift, stale privileges, restored deleted data, retention reset và unauthorized egress.
10. Thiết kế **audit evidence tối thiểu, metrics, incident response, runbook và checklist** cho vận hành database copy review xuyên nhiều môi trường.

> **Nguyên tắc chính:** Một database copy không được an toàn chỉ vì nằm ở môi trường test hoặc có encryption. Quy trình review phải trả lời **vì sao phải sao chép, bản sao chứa những gì, ai được truy cập, các bản dẫn xuất nào hình thành, thời hạn và cơ chế loại bỏ là gì, cũng như kết luận nào thực sự có bằng chứng**. Đối với dữ liệu không cần, biện pháp tốt nhất là không sao chép từ đầu.

Bài thuộc chương **Database** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng tới chính sách phân loại/tối thiểu hóa dữ liệu theo inventory, nhãn nhạy cảm, mục đích xử lý và phạm vi chia sẻ, đồng thời áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ logs, backups và test copies toàn vòng đời.

**Lưu ý phạm vi:** Ví dụ thời hạn, role, chính sách, câu lệnh SQL và API trong bài là minh họa. Quyền xóa, retention hợp lệ, legal holds, provider assurances và yêu cầu bảo vệ dữ liệu phụ thuộc loại dữ liệu, khuôn khổ áp dụng, hợp đồng, tổ chức và khả năng backend. Không mặc định một phương pháp xóa hoặc một số ngày có hiệu lực chung cho mọi database.

## 1. Database copy review là gì?

**Database copy review** là quy trình nhận diện, phân loại, đối chiếu mục đích và kiểm chứng các bản sao database nhằm quyết định một bản sao **được tạo, duy trì, truy cập, chia sẻ, biến đổi, lưu giữ, khôi phục hoặc xóa** trong điều kiện nào.

Một review hiệu quả không chỉ kiểm tra nút tạo snapshot hoạt động hay backup có thể restore. Nó kiểm tra **data necessity, source-to-copy lineage, privacy/security controls, current access và lifecycle**.

### 1.1. Câu hỏi mở đầu

~~~text
Copy này phục vụ việc gì?
Tại sao không dùng dữ liệu giả hoặc một subset nhỏ hơn?
Nguồn nào, thời điểm nào, schema/tenant/field nào?
Nhãn nhạy cảm nào truyền sang bản sao?
Ai phê duyệt và ai thực sự có thể đọc?
Bản sao được đặt ở tài khoản/vùng/provider nào?
Có search, logs, CDC, cache hoặc exports dẫn xuất không?
Nó hết hạn khi nào, có hold nào không?
Ai xóa, làm cách nào, xác minh đến mức nào?
Nếu restore/replay, dữ liệu hoặc quyền cũ có hồi sinh không?
~~~

### 1.2. Bản sao có thể là một representation

Một CDC stream chứa row changes, search index chứa document chunks, materialized view, data warehouse extract hoặc pseudonymized test dataset có thể vẫn chứa thông tin liên kết subject. Review cần xét **nội dung và khả năng disclosure**, không chỉ file .sql hoặc database instance.

### 1.3. Review là một vòng đời

~~~mermaid
flowchart LR
    A["Propose copy"] --> B["Necessity and scope review"]
    B --> C["Approval or rejection"]
    C --> D["Create/transform in controlled boundary"]
    D --> E["Verify copy and access"]
    E --> F["Approved use and monitoring"]
    F --> G["Periodic/change-driven review"]
    G --> F
    G --> H["Expire, restrict or preserve"]
    H --> I["Delete/reconcile and verify"]
~~~

### 1.4. Khác nhau giữa chính sách và thực thi

Một file policy ghi “no production raw in staging” không chứng minh staging đang sạch. Một backup job hoạt động không chứng minh snapshots có IAM/retention đúng. Review cần **configuration, observed execution, readback, tests và gaps**.

## 2. Tại sao database copy có rủi ro riêng?

Database có thể tập trung **hàng triệu records và nhiều categories**; một bản full backup có blast radius lớn hơn một API response đơn lẻ. Data relationships, keys, time series và history có thể cho khả năng tái nhận diện kể cả khi đã loại email.

### 2.1. Sao chép để tăng sẵn sàng cũng tăng exposure

Replicas và snapshots giúp phục hồi hoặc phân tải đọc, nhưng thêm nơi có thể bị truy cập/khai thác sai. Cần xét quyền trên **source và destination độc lập**, không tự inherit các role cần thiết từ production.

### 2.2. Backup có thể chứa cả records đã bị xóa

Một snapshot trước thời điểm deletion giữ trạng thái cũ. Khi restore vào môi trường mới mà không reconcile, dữ liệu/role đã thu hồi có thể trở lại.

### 2.3. Query/export có thể vượt quyền người dùng

Một ứng dụng customer chỉ được xem orders của chính mình nhưng một database export job chạy với database owner role có thể xuất toàn tenants. Đánh giá **workload role và query scope**, không chỉ HTTP endpoint permissions.

### 2.4. Copy xuất hiện ở ngoài DB engine

SQL dump lưu trong object storage, ETL staging CSV, data science notebook, CI artifact, alert attachment và vendor support upload đều là database-derived copies.

### 2.5. Copy có thể tiếp tục được đồng bộ

CDC, replication và scheduled exports có thể **tái tạo dữ liệu** sau một lần cleanup. Review không chỉ xóa file hiện tại mà phải kiểm tra producer và future ingestion.

## 3. Database copy review khác những hoạt động nào?

| Hoạt động | Câu hỏi chính | Chưa giải quyết đủ |
|---|---|---|
| Backup health check | Có backup đúng lịch, restore được? | Necessity, access, fields, export copies |
| Data classification | Dữ liệu thuộc mức nhạy cảm nào? | Ai đang giữ copy và khi nào xóa |
| Access review | Principal nào có quyền? | Data scope, backup lifecycle và purpose |
| DLP scan | Có dấu hiệu PII/secret? | Có thể bỏ sót inference/unknown formats |
| Replication monitoring | Replica lag và availability? | Data residency, purpose/retention |
| Data retention review | Giữ bao lâu? | Full copy inventory và access permissions |
| Deletion verification | Đã xóa theo scope? | Trước đó copy có được tạo hợp lệ? |
| Disaster recovery drill | RTO/RPO/restore success? | Old data/roles không hồi sinh |
| **Database copy review** | Copy có cần, hợp lệ, đủ kiểm soát và có lifecycle? | Kết hợp evidence của tất cả hoạt động |

### 3.1. Hoạt động nào cũng cần nhưng chưa đủ

Một DR drill đạt 100% availability vẫn có thể restore snapshot chứa customer records đã xóa. Một DLP scan 0 findings vẫn có thể bỏ sót nội dung text tự do, metadata hoặc hidden joins.

### 3.2. Không chỉ review một lần trước tạo copy

Schema, purpose, owners, IAM, provider, retention và consent/restrictions thay đổi theo thời gian. Có **review ban đầu, định kỳ, theo thay đổi và lúc đóng copy**.

## 4. Taxonomy bản sao database cần kiểm kê

| Loại copy | Cơ chế | Câu hỏi review trọng tâm |
|---|---|---|
| Synchronous replica | Replicate writes | Tenancy/IAM/region và lag |
| Asynchronous replica | Replicate eventually | Stale reads; revoke/delete propagation |
| Read replica | Phục vụ queries | Reader roles, raw access, analytics use |
| Full backup | Point-in-time full data | Time horizon, key, restore access |
| Incremental/differential backup | Delta kể từ backup trước | Chain dependency, cleanup order |
| WAL/binlog/redo logs | Replay database changes | Before-images, PII và PITR retention |
| Snapshot/volume clone | Storage-level copy | Hidden files/secrets, parent dependency |
| Logical dump | SQL/CSV/JSON export | Field/row scope, target/encryption |
| Database clone | Instance/schema copy | Production credentials/triggers/jobs |
| CDC stream | Row-level change feed | Kafka/DLQ/consumer copies, delete events |
| ETL/ELT staging | Transformation intermediate | Raw temp, failure cleanup |
| Materialized view | Stored query results | Sensitive joins, refresh/deletion |
| Search index | Text/metadata retrieval | Index ACL, stale documents |
| Cache | DB-derived hot values | TTL, invalidation, tenant keys |
| Analytics warehouse | Curated/extracted data | Secondary purpose, aggregation |
| AI/vector copy | Embeddings/chunks | Membership/linkability, source revocation |
| DB query result file | Export/report/excel | Recipients, hidden columns |
| CI/test fixture | Test data | Synthetic vs raw-derived |
| Support diagnostics | Dumps/logs/screenshots | New recipient and short lifecycle |
| Cross-provider DR | Replicated offsite | Transfer/contract/location |
| Client download | Local recipient copy | Outside server purge control |

### 4.1. Physical vs logical copy

**Physical** snapshots/volumes có thể bao gồm raw pages, system tables, credentials/config, old deleted fragments tùy engine. **Logical** exports có thể lựa chọn tables/fields/rows nhưng vẫn có khả năng lộ nếu query scope sai.

### 4.2. Snapshot không tự là sanitized copy

Storage-level clone thường sao chép data state rộng; review phải giả định sensitive data vẫn tồn tại cho đến khi có transform và kiểm chứng thực tế.

### 4.3. Derived/aggregate copies vẫn cần review

Một table có no emails nhưng giữ full timestamps và orderRef có thể linkable. Một aggregate có nhóm một người có thể tiết lộ. Không tự phân loại mọi derived data là PUBLIC.

## 5. Xác định mục đích và necessity trước khi copy

### 5.1. Purpose phải cụ thể

Một số purpose hợp lý cần xem xét:
- Availability/read scaling.
- Disaster recovery / PITR.
- Schema migration compatibility testing.
- Debugging một lỗi đã được xác định.
- BI report theo dimensions được duyệt.
- Fraud investigation theo case có thẩm quyền.
- Compliance evidence preservation.
- Vendor support với safe reproduction.

“Để phòng khi cần”, “developer muốn thử”, “backup cho chắc” là lý do chưa đủ cụ thể để hợp thức hóa **một full raw production copy**.

### 5.2. Necessity matrix

| Need | Minimal representation khả thi | Đánh giá |
|---|---|---|
| Test API contract | Synthetic DTO fixtures | Không cần production |
| Test migration FK | Generated relational graph | Synthetic-first |
| Test query latency | Generated scale/skew dataset | Không cần raw contact |
| Reproduce rare bug | Minimal approved sanitized subset | Exception có scope |
| Recover production | Backup theo DR policy | Full copy có căn cứ, IAM hẹp |
| Monitor fraud actions | Minimal scoped audit records | Không export toàn customer profile |
| KPI sản phẩm | Approved aggregates | Không tải raw PII nếu không cần |
| Investigate incident | Case-scoped evidence | Hold/access separation |
| Train/retrain AI | Governed, approved training corpus | Purpose riêng, không mặc định |
| Vendor integration test | Fake test identities/sandbox | Không chuyển live secrets |

### 5.3. So sánh alternatives trước full clone

1. Tạo synthetic data.
2. Dùng view/projection/aggregate được phê duyệt.
3. Dùng sampled rows/fields/tenants nhỏ có review.
4. Mask/pseudonymize tại trusted source boundary.
5. Chỉ khi có căn cứ rõ, dùng approved full copy với controls riêng.

### 5.4. Copy size không thay data sensitivity

Một dataset chỉ có vài rows nhưng chứa một rare case hoặc token có thể nguy hiểm hơn một bảng lớn gồm synthetic metrics. Đánh giá content, linkability, recipient và purpose, không chỉ bytes.

### 5.5. Không dùng backup làm nguồn BI mặc định

Một bản recovery backup có quyền/purpose phục hồi, không tự trở thành nguồn analytics, machine learning hay developer debugging. Việc tái sử dụng là **processing purpose mới**, cần review riêng.

## 6. Mô hình quyền quyết định và trách nhiệm

### 6.1. Các vai trò

| Role | Trách nhiệm |
|---|---|
| Data owner | Phê duyệt necessity, sensitivity và permitted use |
| DB/platform owner | Thiết kế backup, replication, ACL, lifecycle |
| Privacy/security reviewer | Đánh giá field, access, disclosure và exceptions |
| Application owner | Xác định business use, schema và owner relationships |
| Backup/DR owner | Recovery copies, restore procedures và immutable scope |
| Analytics/AI owner | Derived copies, query consumers và purpose |
| Vendor/processor owner | Contract, region, subprocessor và provider copies |
| Copy requester | Nêu use case, scope, thời gian và expected outcome |
| Copy operator | Thực thi có authorization, không tự cấp quyền |
| Reviewer/auditor | Kiểm chứng evidence theo scope, nêu limitations |
| Retention/deletion worker | Xử lý cleanup theo approved policy, không READ_RAW mặc định |

### 6.2. Separation of duties

Một developer yêu cầu copy không nên tự approval toàn dữ liệu và tự cấp READ_ALL sau đó. Role DB administrator quản lý infrastructure không tự có quyền export mọi thông tin khách.

### 6.3. Quyền tạo không đồng nghĩa quyền đọc

Một backup service principal có thể cần quyền tạo snapshot mà không cần download plaintext hoặc restore vào bất kỳ account nào. Tách **CREATE_BACKUP, RESTORE, QUERY, EXPORT, SHARE, DELETE và APPROVE_HOLD**.

### 6.4. Emergency exception

Khi có incident cần khôi phục nhanh, policy có thể có emergency path với authenticated authority, bounded scope, safe temp access và post-incident review. Emergency không tự cấp vô hạn quyền tạo raw dump trên laptop.

### 6.5. Provider role

Nếu managed database cung cấp internal backups, cần contract/service docs xác minh những controls thuộc provider. Customer-side review không thể tự tuyên bố provider đã physical erase internal storage.

## 7. Threat model và trust boundaries

### 7.1. Actors cần xem xét

- Authenticated app users (có hoặc không có quyền trên record).
- Developers, DBAs, support agents và data scientists.
- CI/CD runners và deployment workloads.
- Attackers lấy được credential hoặc URL.
- Internal admins có quyền rộng.
- Provider operators/subprocessors.
- Tools, AI agents và background jobs.
- Third-party recipients của exported files.

### 7.2. Các threat paths

~~~mermaid
flowchart TD
    P["Production primary DB"] --> A["Approved copy controller"]
    A --> T["Trusted transform/field minimization"]
    T --> D["Destination with scoped IAM"]
    P --> R["Replica / backup / PITR"]
    P --> C["CDC / ETL / warehouse"]
    D --> X["Downstream logs, exports and test artifacts"]
    R --> L["Copy inventory and lifecycle"]
    C --> L
    X --> L
    D --> L
    L --> V["Review, retention, deletion, restore reconciliation"]
    Q["Requesting actor"] --> G["Identity, purpose and resource gate"]
    G --> A
~~~

### 7.3. Các rủi ro không chỉ từ attacker

Copy có thể tồn tại quá hạn vì owner nghỉ việc; stale replica trả dữ liệu bị revoke; test app gửi email thật; BI export thiếu tenant filter; backup restore bật lại quyền cũ. Review bao gồm **lỗi vận hành bình thường**, không chỉ xâm nhập.

### 7.4. Trust boundary trước copy

Nếu raw dữ liệu được tải về developer laptop rồi mới mask, copy đã vượt boundary trước khi kiểm soát. Ưu tiên transform **trong vùng đáng tin** trước untrusted target; với recovery backup cần bảo vệ theo phân loại gốc.

### 7.5. Đường ra cũng có trust boundary

Tạo sanitized database tại staging vẫn không an toàn nếu staging có broad network egress, live credentials, shared log collectors, public storage hoặc agent tool được phép export.

## 8. Lập copy graph và lineage theo nguồn

### 8.1. Mỗi node không chỉ là database name

~~~text
copy_reference
source_asset_reference
source_version_or_snapshot_reference
copy_type
purpose_reference
data_owner_reference
approved_tenant_record_field_scope
data_categories_and_labels
environment_and_region
creation_time
retention_policy_ref
deletion_state
approval_reference
recipient_or_provider_ref
access_control_ref
evidence_state
~~~

### 8.2. Một copy có thể sinh nhiều copy

Production → read replica → ETL extract → warehouse → BI export → analyst laptop. Xóa primary không thu hồi automatic toàn downstream chain.

### 8.3. Source-of-truth và derived lineage

Dùng mapping có kiểm soát từ data asset tới copy/derived dataset mà không lưu raw personal identifiers trong registry. Lineage metadata vẫn có thể linkable nên cần access/retention.

### 8.4. Unknown nodes

Nếu provider có internal backups không thể tự query, ghi node/boundary với **PROVIDER_ATTESTED hoặc UNVERIFIED**, owner và câu hỏi cần xác minh. Không ghi NONE vì dashboard không có mục đó.

### 8.5. Graph changes

Cấu hình replication, backup, search indexing, CDC, analytics/AI hoặc extra export là thay đổi trên graph cần review; không đợi annual review nếu feature mới tạo đường rò nghiêm trọng.

## 9. Phân loại bản sao theo schema, field và record

### 9.1. Nguồn có nhiều data classes

~~~yaml
classification_catalog_example:
  order_id:
    label: INTERNAL_LINKABLE
  customer_email:
    label: RESTRICTED_PERSONAL
  delivery_address:
    label: RESTRICTED_PERSONAL
  payment_secret:
    label: SECRET
  support_note:
    label: UNSTRUCTURED_REVIEW
  status_code:
    label: INTERNAL
~~~

Các nhãn chỉ là taxonomy minh họa, cần map catalog thực tế.

### 9.2. Label propagation không được tự hạ mức

Một full snapshot giữ data source classifications. Một sanitized subset có thể được reclassify sau validation; **không tự cho là vô danh** chỉ vì field tên email đã bị remove nếu IDs/time/location còn linkable.

### 9.3. Column-level vs row-level

Một bảng có email cột RESTRICTED và status cột INTERNAL. Nhưng row thuộc một customer/tenant cụ thể còn có identity relationship, nên **row scope và tenant authorization** quan trọng ngay cả khi chọn cột status.

### 9.4. Nested và unstructured data

JSONB, XML, TEXT notes, BLOB files, attachment metadata, archived JSON và SQL comments có thể chứa dữ liệu nhạy cảm ngoài schema mapping. Classifier dựa tên cột không đủ.

### 9.5. Unknown fields khi schema tiến hóa

Nếu thêm customerTaxId hoặc rawDeviceToken, copy ETL dùng SELECT * có thể lặng lẽ xuất field mới. Policy **fail closed/review** khi allowlist/schema drift không khớp.

### 9.6. Audit/backup metadata vẫn là tài sản

Object keys, WAL references, transaction IDs, SQL bind logs và deletion mappings có thể tiết lộ subject hoặc source relationship; phải có classification, IAM và retention của chúng.

## 10. Pre-copy review gate: trước khi tạo bản sao

### 10.1. Quy trình quyết định

~~~mermaid
flowchart TD
    A["Copy request and named purpose"] --> B["Verify requester/owner and approved use"]
    B --> C["Inventory source fields, rows, tenants and lineage"]
    C --> D{"Synthetic or smaller derived data sufficient?"}
    D -- "Yes" --> E["Use synthetic/projection/aggregate"]
    D -- "No" --> F["Scoped protected extraction"]
    E --> G["Classification and recipient review"]
    F --> G
    G --> H["IAM, region, key, retention, restore and cleanup"]
    H --> I{"Approval and controls complete?"}
    I -- "No/unknown critical" --> X["Deny/defer with owner"]
    I -- "Yes" --> J["Copy with safe provenance and job ID"]
    J --> K["Privacy + fidelity validation"]
    K --> L["Enable approved use; schedule review"]
~~~

### 10.2. Request contract

~~~text
requester_identity
business_purpose
data_owner
source_asset
desired_copy_type
approved_data_categories
tenant_and_record_selector
field_allowlist
destination_environment
recipient_and_access_roles
proposed_duration_or_expiry_trigger
transformation_policy
backup_and_restore_plan
review_due
approvals
verification_criteria
~~~

### 10.3. Approval phải gắn scope

Một approved copy request cho order migration không tự cho phép dùng dataset để model training, tải lên personal laptop hoặc gửi sang BI vendor.

### 10.4. Reject vs review

- **REJECT:** Forbidden raw secrets, unauthorized destination hoặc clearly out-of-purpose extraction.
- **NEEDS_REVIEW:** Schema mới, unknown fields, chưa rõ contract/backup retention.
- **APPROVED_SCOPED:** Có owner, contract, fields, records, controls và lifecycle rõ.
- **EXCEPTION_WITH_CONTROLS:** Có phê duyệt theo thẩm quyền và hạn review cho trường hợp đặc biệt.

### 10.5. Thiếu chứng cứ không được auto-approve

Một requester chỉ ghi “staging test data” chưa đủ. Nếu không xác định tenant fields, access, retention và provider copies, không bắt đầu copy raw.

## 11. Review định kỳ và theo thay đổi

### 11.1. Những thời điểm cần review

Một copy có thể bắt đầu hợp lệ và trở nên không hợp lệ khi:
- Mục đích dự án kết thúc.
- Data owner đổi hoặc bỏ trống.
- Schema thêm sensitive field.
- Tenant hoặc dataset volume tăng.
- IAM mở quyền hoặc principal nghỉ việc.
- Môi trường dev/test kết nối external services.
- Retention/backup policy thay đổi.
- Có yêu cầu restriction/deletion/hold.
- Provider/region hoặc service feature thay đổi.
- Một copy bị export tiếp hoặc dùng cho AI/analytics.

### 11.2. Review outcomes

| Outcome | Ý nghĩa | Hành động |
|---|---|---|
| APPROVED_SCOPED | Đúng purpose, field, roles và lifecycle | Tiếp tục trong phạm vi |
| APPROVED_WITH_CONDITIONS | Cần controls có thời hạn | Theo dõi obligations/deadline |
| NEEDS_REVIEW | Thiếu evidence/approval | Giới hạn sử dụng, xử lý thiếu sót |
| REJECTED | Không đủ căn cứ hoặc risk không chấp nhận | Không tạo/không dùng copy |
| EXPIRED | Purpose/retention kết thúc | Hạn chế, cleanup |
| PRESERVED_UNDER_HOLD | Có hold hợp lệ, phạm vi rõ | Không ordinary use, review hold |
| QUARANTINED | Không rõ an toàn hoặc phát hiện vi phạm | Chặn access/egress, điều tra |
| DELETION_PENDING | Đang xử lý per-target cleanup | Không báo completed |
| VERIFIED_DELETED_WITH_SCOPE | Đạt mức verification đã nêu | Lưu safe evidence |
| UNKNOWN | Thiếu thông tin về đích hoặc thực thi | Escalate, không giả định sạch |

### 11.3. Review trigger không chỉ là ngày

Review_due_at hữu ích, nhưng nếu clone tự tạo thêm raw export hoặc provider thay đổi region thì phải review khi thay đổi, không chờ lịch cố định.

### 11.4. Review không nên chỉ là checkbox

Người review cần xem fieldset version, data class, permissions thực tế, backup/restore implications và evidence của lifecycle jobs; không approve dựa trên screenshot “database running” duy nhất.

### 11.5. Không gia hạn tự động vô hạn

Copy review quá hạn không tự được dùng tiếp chỉ vì owner chưa trả lời. Định nghĩa response: restrict, quarantine hoặc documented exception theo data sensitivity và business continuity.

## 12. Review physical replicas và read replicas

### 12.1. Replica thường nhận dữ liệu nguyên vẹn

Một read replica dùng cho reporting có thể có gần như toàn bộ data và một số metadata của primary, kể cả fields không cần cho report. Nó không tự là minimal projection.

### 12.2. Checkpoints

- Primary source và replica endpoints.
- Region/account, encryption/key custody.
- Replication user và reader roles.
- Replication mode, lag và conflict semantics.
- Tenant isolation và cross-account sharing.
- Scheduled snapshots và backup của replica.
- Read query/export privileges.
- Schema privileges cho future fields.
- Propagation của DELETE/restriction.
- Failover/switchover và restore behavior.

### 12.3. Mục đích read scaling khác unrestricted analytics

Nếu reporting chỉ cần aggregate, có thể dùng restricted views/materialized aggregates thay full replica cấp quyền cho mọi analyst. Việc source là read-only **không ngăn việc lấy cắp dữ liệu** qua SELECT/EXPORT.

### 12.4. Replica lag và dữ liệu đã xóa

Sau DELETE, async replica có thể trả bản cũ trong một khoảng trễ. Với dữ liệu vừa bị restrict, read path có thể cần current denylist/tombstone hoặc authoritative policy check thay vì dựa replica có kịp cập nhật.

### 12.5. Failover

Một failover có thể chuyển replica thành primary, khôi phục old role configuration hoặc thay region. Review phải có **DR/failover gate** và quyền sau chuyển đổi.

### 12.6. Không suy rằng replica deletion bằng backup deletion

Replication thường propagate data changes; snapshots của replica và WAL/archive có vòng đời khác. Data inventory và retention phải tách.

## 13. Full, incremental và differential backups

### 13.1. Vì sao có nhiều thế hệ?

Backup strategy có thể dùng full snapshots định kỳ và incremental/differential deltas. Để restore tới thời điểm T, một chain có thể cần nhiều objects/volumes/WAL logs.

### 13.2. Review backup chain

~~~text
BackupSet
  base_full_backup_ref
  incremental_or_diff_refs
  required_wal_or_log_segments
  snapshot_time_range
  encryption_and_key_ref
  region/zone/account
  owner/restore_principal
  expiry_policy
  active_hold
  restore_test_reference
~~~

### 13.3. Xóa sai một segment có thể phá recovery

Không xóa tự phát bản backup chứa dữ liệu bị yêu cầu xóa mà không xét dependencies, legal holds và continuity needs. Chọn approved lifecycle, restrict serving và reconcile khi restore; **không hứa granular physical erase khi backend không hỗ trợ**.

### 13.4. Backup không là nguồn dev data mặc định

Một full backup dùng DR thường chứa dữ liệu nhạy cảm và credentials/config state. Việc restore vào dev là purpose/recipient mới, cần explicit copy review và transform/isolation.

### 13.5. Encryption/key scope

Kiểm tra backup key có khác primary key, ai có restore/decrypt quyền, key rotation và long-lived recovery copies. BYOK/CMK không tự bảo đảm không có plaintext derivatives.

### 13.6. Retention theo snapshot chain

Một bản full có thể cần giữ để phục hồi increments đang tồn tại. Retention design phải giải thích dependency, giới hạn phục hồi và expected deletion state, không chỉ xóa theo file creation timestamp.

## 14. WAL, binlog, transaction logs và PITR

### 14.1. Transaction logs có thể chứa dữ liệu thật

Write-ahead logs (WAL), binlogs hoặc redo records phục vụ recovery/replication. Tùy engine/config, chúng có thể phản ánh row changes, before/after images hoặc metadata nhạy cảm. Không mặc định chúng chỉ là “system files vô hại”.

### 14.2. PITR horizon

Point-in-time recovery sử dụng backup và log segments để khôi phục theo một thời điểm trong window. Kéo dài PITR cũng có thể kéo dài khả năng tái tạo data đã bị xóa tại active primary.

### 14.3. Review questions

- WAL/binlog archive nằm ở đâu?
- Retention và PITR point-range thế nào?
- Có replicated/archive copies sang external region/provider?
- Có access to replay/extract records?
- Dữ liệu đã xóa có thể được restore lại không?
- Log segments có chứa token/secret do ứng dụng lưu sai không?
- Khi hủy backup chain, ai xác minh đủ và không phá DR?

### 14.4. Restore gate không chỉ xóa một record

Nếu restore về trước khi deletion xảy ra, record và quyền cũ có thể xuất hiện. Cần reconcile current source restrictions/deletion ledger và thay secrets/roles trước phục vụ.

### 14.5. Logical expiration vs physical segment

Một DELETE ở DB không xóa ngay bytes trong archived WAL. Đánh giá backup/PITR lifecycle riêng và không dùng success của SELECT NOT FOUND làm proof physical erasure.

## 15. CDC, event streams và database-copy lineage

### 15.1. CDC tạo bản sao theo thay đổi

Change data capture có thể đọc database log hoặc snapshot để phát insert/update/delete events sang Kafka, message brokers, warehouses, search hoặc SaaS providers.

~~~mermaid
flowchart LR
    P["Primary DB"] --> C["CDC connector"]
    C --> B[("Broker topic")]
    B --> W[("Warehouse")]
    B --> S[("Search index")]
    B --> A["AI / analytics pipeline"]
    B --> D[("DLQ / retry")]
    W --> R["Copy review and lifecycle"]
    S --> R
    A --> R
    D --> R
~~~

### 15.2. Sensitive fields trong CDC payload

CDC event có thể chứa entire row, before/after images hoặc raw keys. Nếu analytics chỉ cần order status, thiết kế transformation/field allowlist trước untrusted recipients khi có thể, và có policy cho broker buffers.

### 15.3. Delete events phải lan đúng

Một DELETE/tombstone cần đến downstream consumers. Nếu consumer bỏ qua event, cache/warehouse/index có thể giữ old row. Đánh giá **consumer coverage, DLQ, retries và replay**.

### 15.4. Historical replay

Replay CDC topic cũ vào index mới có thể hồi sinh dữ liệu đã xóa hoặc bị restrict. Consumers cần current deletion/restriction state và version/generation, không chỉ tin event order trong một topic khi có migrations.

### 15.5. Snapshot bootstrap

Một connector CDC thường cần initial snapshot hoặc full scan để bootstrap. Đây là một copy event lớn; cần authorization, data class, logs và temp storage riêng.

### 15.6. Data contract evolution

New sensitive column có thể xuất hiện trong CDC automatically. Chặn/đánh giá schema drift, không mặc định publish toàn row vì connector vẫn chạy.

## 16. Logical dumps và SQL/CSV/JSON exports

### 16.1. Các lệnh backup/export thường rộng hơn nhu cầu

Một database dump có thể chứa tables, procedures, schema metadata, users/roles hoặc secrets embedded tùy công cụ/options. Một SELECT export có thể vô tình dùng wildcard projection.

### 16.2. Need-to-export fieldset

~~~sql
-- Illustrative approved projection; parameters must be trusted.
SELECT
    o.order_reference,
    o.order_status,
    o.product_group
FROM orders o
WHERE o.tenant_reference = :approved_tenant
  AND o.created_at >= :approved_start
  AND o.created_at < :approved_end;
~~~

**Cảnh báo:** order_reference, product_group và timestamps vẫn có thể linkable; không tự coi kết quả anonymous. Nếu chỉ cần aggregate, hãy dùng aggregate phù hợp.

### 16.3. Không dùng SELECT *

~~~sql
-- Anti-pattern for an external copy:
SELECT * FROM customers;
~~~

Schema thay đổi có thể tự thêm tax identifier, internal notes hoặc credentials. Dùng explicit reviewed allowlist và current schema classification.

### 16.4. Nơi dump thường bị bỏ sót

- Shell history và terminal recording.
- Temporary file directory.
- Object store bucket / versioning.
- CI build artifacts và test failure attachments.
- Email/chat/support ticket.
- Developer workstation/backup.
- Vendor export staging.
- Cloud snapshots của máy export.

Review cả **data at rest và egress** của dump, không chỉ query đã đúng.

### 16.5. Filesystem permission và encryption

File dump được mã hóa lúc lưu là cần thiết nhưng không cấp phép lưu trữ vô thời hạn hoặc chia sẻ ngoài purpose. Chọn safe destination, restricted principal, key custody và cleanup.

### 16.6. Export object lifecycle

Một pre-signed download URL hết hạn không xóa object đã xuất; file có thể còn versions/replicas. Track export creation, recipients, access logs, expiry và deletion mechanism.

## 17. Storage-level clones, snapshots và volume copies

### 17.1. Snapshots có thể tạo nhanh nhưng scope rộng

Copy-on-write/storage snapshots có thể tạo reference nhanh, song bản dữ liệu được restore có thể là **full logical data state**. Speed/space efficiency không đồng nghĩa giảm data class.

### 17.2. Snapshot sharing

Cloud snapshots có thể được share cross-account/region nếu IAM cho phép. Review effective snapshot policies, not just DB endpoint firewall.

### 17.3. Restore nhiều hơn content

Một restore có thể mang roles, grants, replication configs, application seeds, scheduled jobs hoặc credential material tùy engine/backup format. Khi mở ở test/DR phải kiểm tra **IAM, secrets và side effects**.

### 17.4. Deletion dependencies

Một clone có thể dùng shared underlying blocks hoặc có parent/child relationship. Xóa logical clone không nhất thiết đồng nghĩa bytes của source/snapshot đã được media-sanitized.

### 17.5. Không dùng snapshot như một ticket attachment

Nếu cần support evidence, tạo reproducible synthetic case hoặc sanitized scoped subset trong protected boundary thay vì share full volume image.

### 17.6. Review destination before restore

Destination network, subnets, DB public endpoints, users, backups, loggers, mail/payment jobs và remote support access phải được cấu hình an toàn **trước khi data active**.

## 18. Test/dev/staging database copies

### 18.1. Test không là exemption về privacy

Môi trường staging có thể có quyền rộng, logs verbose, external SDK mặc định bật và backup tự động. Khi chứa production-derived records, nó cần classification/retention tương ứng.

### 18.2. Synthetic-first

Tạo dữ liệu giả phù hợp schema, FK, edge cases, skew/cardinality cần test. Synthetic data có thể không đại diện mọi anomaly, nhưng là baseline tốt hơn việc copy full production chỉ cho convenience.

### 18.3. Production-derived exception

Khi cần tái hiện rare bug:
- Chứng minh dữ liệu giả không đủ.
- Xác định minimal rows/fields/tenants/time window.
- Duyệt bởi data owner và environment owner.
- Transform tại protected source boundary.
- Dùng isolated target/test credentials.
- Test privacy/fidelity và egress.
- Đặt expiry/cleanup và evidence.

### 18.4. Không copy live credentials

Password hashes, JWT/session secrets, API keys, SMTP/payment tokens, customer auth factors và production OAuth grants không nên được dùng trong test. Thay identities, rotate/test-only credentials, disable outbound side effects.

### 18.5. Anonymized không là nhãn tự khai

Nếu pseudonyms vẫn đối chiếu được với identity nguồn hoặc rare data còn linkable, dataset không tự anonymous. Cần re-identification risk review và cách lưu ID mappings.

### 18.6. Test copies có backups riêng

Xóa test DB chưa loại toàn test snapshots, search indexes, CI reports, artifacts, object exports hoặc developer downloads. Lifecycle phải bao phủ cả downstream copies.

## 19. Analytics, ETL/ELT và warehouse database copies

### 19.1. Dữ liệu chuyển mục đích

A full orders database được copy sang warehouse để làm KPI; nếu chỉ cần counts theo product group, raw email, phone và support notes có thể không cần. Tối thiểu hóa theo intended metrics.

### 19.2. Warehouse copies bao gồm nhiều lớp

- Raw ingestion landing table.
- ETL staging temp tables.
- Curated dimensional models.
- Materialized views.
- Query-result caches.
- Extracted CSV reports.
- BI dashboard snapshots.
- Data science notebooks.
- Third-party analytics connectors.

Mỗi lớp có retention/permissions/recipient riêng, không chỉ warehouse dataset chính.

### 19.3. Aggregation không tự là anonymization

Kết quả nhóm nhỏ hoặc repeated filters có thể suy ra một cá nhân. Review contribution unit, joinability, cell suppression và query rights theo threat model.

### 19.4. Materialized view refresh

Nếu source row bị deleted nhưng refresh schedule chậm hoặc view không nhận DELETE event, derived dataset có thể tiếp tục phục vụ old data. Review propagation và stale-serving window.

### 19.5. Cross-tenant joins

Một warehouse query dùng elevated role và quên tenant predicate có thể lộ data giữa organizations. Dùng approved views/query templates, restricted roles và automated wrong-tenant tests.

### 19.6. Business intelligence exports

Nếu analysts tải raw results về laptops/shared drives, có recipient copies ngoài warehouse. Egress permissions, classification labels và deletion/retention của downloaded reports cần được quản trị.

## 20. Search indexes, caches và AI embeddings từ database

### 20.1. Những representation ít được gọi là “database copy”

Một customer record có thể được denormalize thành:
- Redis cache entry.
- Full-text search document.
- Vector embedding/chunk metadata.
- Materialized JSON API cache.
- Personalized recommendation feature.
- Customer support summary.
- ML feature store.

Nếu chứa thông tin cá nhân hoặc có thể liên kết, đây là derived copy cần review.

### 20.2. Cache key có scope

Cache keys không nên chỉ dựa resource ID client-provided nếu tenant/actor quyền khác nhau. Thêm verified tenant/purpose/version khi cần, và kiểm tra current auth trước trả dữ liệu đã cached.

### 20.3. Search ACL

Search index có thể hỗ trợ document-level/tenant filters, nhưng indexing permission không tự bằng query permission. Dữ liệu ngoài quyền không nên vào AI/RAG model context hoặc API response.

### 20.4. Embeddings không tự anonymous

Vector có thể mang semantic signal hoặc hỗ trợ membership/linkage; cần classification, purpose, region, model/provider review và deletion handling phù hợp.

### 20.5. Rebuild sau delete

Một nightly job từ old snapshot hoặc CDC replay có thể tái nạp deleted search doc. Cần current restriction ledger và source version reconciliation.

### 20.6. Không chỉ test primary DELETE

Sau khi xóa source, test approved read path, cache, search, AI chunks/outputs và exported copies theo đúng lineage. Những destinations không quan sát được phải báo UNKNOWN/ATTESTED có scope.

## 21. Logs, tracing, query history và database diagnostic dumps

### 21.1. Logs cũng lưu dữ liệu database

- SQL query text với inline values.
- Bind parameter traces.
- Slow query log.
- Audit SQL/row references.
- Error/rejected values.
- Transaction/replication logs.
- Heap/core/memory dumps.
- Backup job command line/environment.
- ETL debug output và DLQ messages.
- Dashboard screenshots và CI artifacts.

### 21.2. Parameterized SQL có tác dụng gì?

Parameterized SQL giúp giảm SQL injection nhưng **không ngăn query bind parameters bị ghi trong logs** khi bật debug tracing. Tách secure query execution và telemetry minimization.

### 21.3. Logs không tự là backup

Một slow query log có thể chứa PII dưới dạng literal/comment. Nó có retention và người đọc khác backup; không dùng retention policy của primary rows để suy log đã xóa.

### 21.4. Logging copy review không tạo leak mới

Một review report có thể chỉ cần copyRef, sourceRef, classification, policyVersion, owner, outcome và evidence links; **không đính full SQL dump hoặc raw customer rows**.

### 21.5. Negative test có sink activation

Kiểm thử synthetic marker không có trong log cần chứng minh collector/log sink đã nhận một safe event. Nếu log collector tắt, “không thấy marker” là false PASS.

### 21.6. Điều tra khi secret xuất hiện

Nếu active credential/token đã lọt vào slow log hoặc dump, chỉ xóa log không làm token mất hiệu lực. Cần incident containment, revoke/rotate, kiểm downstream logs/backups/exports theo scope.

## 22. External cloud/provider và support copies

### 22.1. Managed database shared responsibility

Khách hàng có thể quản data/query/IAM/backups chọn được; provider quản storage, internal redundancy, support và recovery theo dịch vụ. Phải xác minh **service-specific contract/config**, không áp assumptions của một product sang product khác.

### 22.2. Residency có nhiều chiều

Primary DB region, read replica, snapshot storage, PITR archive, provider support access, logs và third-party export locations có thể khác nhau. Một region picker chưa chứng minh mọi copy đều nằm cùng vùng.

### 22.3. Provider support diagnostics

Gửi full production dump cho support vì lỗi query là tạo recipient mới. Ưu tiên anonymized query plan, synthetic repro, minimal sanitized schema và safe traces. Nếu raw evidence bắt buộc, dùng approved scoped handling.

### 22.4. Backup/DR by provider

Provider-managed internal snapshots có thể không hỗ trợ per-record deletion; report policy-backed retention/attestation và restore reconciliation thay vì khẳng định physical erase.

### 22.5. Third-party apps

BI SaaS, data activation platform, search vendor, AI feature, external audit hoặc marketplace connector có thể trở thành downstream recipients. DLP/masking/retention/contract và access grants cần review riêng.

### 22.6. Vendor outage fallback

Khi nhà cung cấp hỏng, không tự chuyển raw production dump sang external vendor khác mà chưa qua recipient approval và purpose minimization. Availability không miễn trừ data protection.

## 23. Đánh giá rủi ro của một database copy

### 23.1. Các chiều rủi ro

Một quyết định review cần xem:

~~~text
classification and sensitivity
record/subject concentration
copy volume
source-to-copy linkage
tenant and field scope
purpose and necessity
destination trust and region
role and decrypt privileges
egress/network access
retention and backup horizon
ability to delete and verify
provider/recipient obligations
restore/replay possibility
orphan-copy likelihood
impact if compromised
~~~

Một copy chứa 20 sensitive rows tại một vùng không tin cậy vẫn có thể có risk cao hơn dataset synthetic hàng triệu rows.

### 23.2. Risk assessment không thay hard controls

Một điểm rủi ro trung bình không làm hợp lệ việc sao chép active production secret sang máy developer. Những **forbidden fields và unauthorized recipients** phải được xử lý bằng constraint, không bằng scoring tùy ý.

### 23.3. Risk register minh họa

| Risk | Evidence cần | Owner/action |
|---|---|---|
| Unknown raw fields | Schema diff và classification | Data owner review |
| Snapshot shared rộng | Effective IAM/resource policy | Platform owner restrict |
| Backup không granular delete | Vendor/engine capability | Approved residual strategy |
| Staging outbound prod | Network/credential tests | Environment owner isolate |
| CDC không propagate DELETE | Consumer replay tests | Data pipeline owner fix |
| Developer export không inventory | Download audit/endpoint control | Security owner investigate |
| Restore làm hồi sinh data | Synthetic restore gate tests | Backup/DR owner enforce |
| Biểu diễn pseudonym còn linkable | Threat-model review | Privacy owner classify |
| Owner của copy không xác định | Registry/review trail | Escalate/orphan handling |

### 23.4. Review output có giải pháp

Một review nên kết luận **approve**, **reduce scope**, **require transform**, **move to isolated environment**, **replace with synthetic**, **deny**, hoặc **approved exception with controls**. Chỉ viết “risk high” mà không có action không đủ cho vận hành.

### 23.5. Residual risk có trách nhiệm

Nếu backend chỉ hỗ trợ backup retention chứ không xóa per row, ghi rõ expected residual window, restrictions, restore reconciliation, owner và evidence limit; không sửa status thành VERIFIED_PHYSICAL.

## 24. Field minimization, masking và source-side transformation

### 24.1. Giảm từ nguồn trước khi vượt trust boundary

Đối với test/analytics copy, lọc field và row trong trusted data zone rồi transform **trước** khi ghi ra external target. Nếu clone raw production vào laptop rồi mới mask, dữ liệu đã bị copy trái mục đích ngay từ đầu.

### 24.2. Các mức biến đổi

| Cách | Khi nào phù hợp | Giới hạn |
|---|---|---|
| Omit field | Field không cần cho purpose | Có thể làm một số tests không còn đủ |
| Generate synthetic | Test behavior/schema | Cần fidelity review |
| Generalize/coarsen | Chỉ cần khu vực/ngày/nhóm | Có thể vẫn linkable |
| Mask for display | Người nhận được thấy một phần | Raw value có thể còn ở source/metadata |
| Pseudonymize | Cần giữ relationship/correlation | Mapping/cross-linkability vẫn nhạy cảm |
| Aggregate | KPI/report | Small-group inference |
| Tokenize | Downstream cần ổn định reference | Token vault/mapping phải bảo vệ |
| Encrypt | Bảo vệ storage/transit | Decrypt rights vẫn cần quản |
| Restrict to enclave | Recovery/forensic cần raw | Không biến raw thành vô hại |

### 24.3. Masking trên query result không sửa database clone

Một view trả email đã mask cho analyst không có nghĩa backend snapshot/backup chứa masked bytes. Nếu dùng full clone, phải xem raw physical data và backup chain.

### 24.4. Free text và nested objects

Support notes, JSON arrays, comments và attachments có thể chứa contact, secret, location dù field name trông chung. Nếu không thể xác minh transformer theo format, **defer/quarantine** thay vì tự cho kết quả sạch.

### 24.5. Production-derived data có thể vẫn là personal data

Một dataset sau pseudonymization có thể giữ timestamps/rare events hoặc mapping tạo khả năng tái nhận diện. Review và labels phải dựa trên residual risk; không tự công bố anonymized.

### 24.6. Transform version

Lưu reference đến schema version, field policy và transformer version. Khi nguồn có field mới hoặc policy đổi, copy cũ cần re-review; không chỉ cập nhật transformer cho future jobs.

## 25. Pseudonymization và giữ referential integrity

### 25.1. Vì sao cần mapping?

Một Orders table tham chiếu Customers bằng customer_id. Nếu thay customer IDs không nhất quán, test FK và joins sẽ sai. Cần **dataset-scoped deterministic mapping** hoặc synthetic relational graph.

### 25.2. Một nguy cơ thường bị bỏ qua

Hash email không khóa/dùng chung mọi datasets dễ bị dictionary/cross-dataset linkage. Không coi unkeyed hash là anonymization; dùng phương án pseudonymization được review với namespace/purpose và key controls phù hợp khi cần.

### 25.3. Protected mapping zone

~~~mermaid
flowchart LR
    A["Approved source rows"] --> B["Protected transformation boundary"]
    B --> M[("Restricted original-to-synthetic ID mapping")]
    B --> C["Sanitized FK-consistent tables"]
    C --> D["Isolated test/analytics destination"]
    M -. "never copy raw mapping" .-> D
~~~

Mũi tên chấm tượng trưng **không chuyển mapping sang target**; khi triển khai nên enforce bằng network/IAM và pipeline boundaries thực.

### 25.4. Mapping table thuộc dữ liệu nhạy cảm

Một mapping có thể nối synthetic IDs với customer thật. Nó cần owner, access/retention, key policy, audit và cleanup riêng; không lưu trong general staging logs hoặc Git fixtures.

### 25.5. Không giữ quá nhiều fidelity

Nếu cần test trạng thái đơn và FK, không nhất thiết giữ exact birth date, high-resolution location, rare notes hoặc purchase history. Preserving every anomaly có thể giữ lại re-identification signal.

### 25.6. Fidelity và privacy là hai quality gates

- **Privacy:** không raw identifiers/secrets ngoài policy, source fields đúng scope.
- **Fidelity:** FK, uniqueness, state distribution, cardinality và migration behavior đúng nhu cầu.

Một dataset có FK hợp lệ vẫn có thể rò PII; một dataset private nhưng FK hỏng không đáp ứng test. Hai gates phải độc lập.

## 26. Encryption, key management và giới hạn

### 26.1. Mã hóa bảo vệ copy ở đâu?

- TLS cho transfer giữa source/target khi cấu hình đúng.
- Encryption at rest cho backup/snapshot/object storage.
- Column-level/application encryption cho selected sensitive fields.
- KMS/envelope key separation, key grants và rotation.
- Protected transport for migration/export files.

### 26.2. Mã hóa không thay necessity

Một encrypted full production backup vẫn chứa dữ liệu không cần cho unit tests. Nếu copy tới dev, giải mã để test thì dữ liệu có thể lộ qua logs, read roles và new backups.

### 26.3. Key coverage phải được review

Source DB, replicas, snapshots, WAL archives, exports, temp files và vendor-managed backup có thể có key scopes khác nhau. Không khẳng định BYOK/CMK của primary tự áp cho mọi derivative.

### 26.4. Key revocation không bằng byte deletion

Revoke key có thể làm một số files không giải mã được, nhưng plaintext copies, caches, logs, exports và key replicas có thể tồn tại. Crypto-erasure chỉ được kết luận khi có **evidence về key exclusivity và không có alternative decrypt paths** trong scope.

### 26.5. Restore cần keys nhưng không mở quyền rộng

Backup operator có thể có quyền trigger restore nhưng không tự có quyền export plaintext customer rows hoặc xem recovery keys. Cân nhắc separation of duties và temporary access grants.

### 26.6. Không gây mất evidence hợp lệ do crypto-shred vội

Khi có approved preservation obligation, key destruction không được làm mất bản evidence cần giữ. Review legal hold và continuity trước irreversible deletion.

## 27. Access control của copies: không kế thừa quyền một cách mù quáng

### 27.1. Quyền database và storage có nhiều lớp

- Cloud account/project IAM.
- DB engine roles/grants.
- Network segmentation/security groups.
- Object bucket/snapshot ACL.
- KMS decrypt grants.
- Backup/restore service identities.
- CI/test pipeline credentials.
- Application/BI query role.
- Export/download link permissions.

Một lớp deny không chứng minh mọi đường khác đều bị chặn nếu còn snapshot sharing hoặc backup export.

### 27.2. Read-only chưa đủ

Read-only DB user có thể SELECT toàn customer table và gửi ra internet. Hạn chế row/column/view/export và network egress theo purpose.

### 27.3. Least privilege theo action

| Principal | Query raw | Create copy | Restore | Export | Delete | Approve |
|---|---|---|---|---|---|---|
| Customer application | Chỉ approved projection | Không mặc định | Không | Không | Theo business workflow | Không |
| Backup service | Không tương đương full SQL read | Approved snapshots | Theo runbook | Hạn chế | Lifecycle worker | Không |
| DBA operator | Administrative metadata khi cần | Theo change approval | Scoped | Không mặc định | Theo policy | Không tự phê duyệt |
| Data scientist | Curated dataset | Không raw clone tùy ý | Không | Scoped reports | Không | Không |
| Security investigator | Case-limited evidence | Theo incident | Restricted | Case export | Không mặc định | Theo thẩm quyền |
| CI runner | Synthetic/test DB | Ephemeral fixtures | Synthetic only | Safe artifacts | Cleanup test | Không |
| Retention worker | Metadata tối thiểu | Không | Không | Không | Policy-scoped | Không |
| Data owner | Không nhất thiết query raw | Approve scoped | Approve only when needed | Approve | Request lifecycle | Có theo vai trò |

### 27.4. Row-Level Security là một lớp, không phải tất cả

Một PostgreSQL RLS policy có thể bảo vệ normal application SELECT nhưng high-privilege roles, backups, ETL hoặc external exports cần thiết kế riêng. Đừng giả định RLS trên primary tự enforce trong SQL dump/snapshot đã copy.

### 27.5. Tenant boundaries phải có server binding

TenantId do user/tool cung cấp không phải authority. Backends và copy jobs dùng verified tenant/resource relationships, không blind-trust input.

### 27.6. Review effective grants

Chính sách trong tài liệu khác quyền thực tế trên DB/warehouse/object storage. Kiểm tra runtime effective principal/grants và revoke stale service accounts khi project đóng.

## 28. Tenant isolation và cross-environment rủi ro

### 28.1. Multi-tenant full dump có blast radius cao

Một test case tenant A không cần toàn tenant B. Nếu không thể isolate selected rows, dùng synthetic data hoặc protected enclave; tránh copy all-tenants rồi chỉ lọc khi đọc.

### 28.2. Lỗi phổ biến

- WHERE thiếu tenant predicate.
- ETL staging table không có tenant constraint.
- Database clone dùng shared admin account.
- Cache key không có verified tenant scope.
- Search index trộn documents.
- Backup restore nhầm project.
- Analytics job chạy SELECT * với broad role.
- Export file chia sẻ bằng public link.
- CDC consumer ghi sang wrong topic/tenant.

### 28.3. Không gọi là safe nếu UI có tenant filter

UI filter có thể ẩn rows nhưng CSV export endpoint hoặc direct SQL vẫn lộ. Test **effective database/row-level policy và mọi read/export paths**.

### 28.4. Test data có thể gửi notification thật

Sau restore, scheduled email/SMS/payment/webhook jobs có thể hoạt động với old config. Disable side effects, reset credentials và network egress **trước khi mở target**.

### 28.5. Cross-environment secrets

Một dev/test copy thường phải có newly provisioned test identities. Không preserve production account password hashes, MFA recovery, session tokens hay signing keys để test authentication.

### 28.6. Positive access tests

Đảm bảo authorized synthetic tenant A vẫn query đúng rows/status và foreign keys; nếu hệ thống luôn DENY, privacy test có thể PASS giả nhưng workload hỏng.

## 29. Retention anchors và lịch giữ của database copies

### 29.1. Copy creation time không luôn là mốc duy nhất

Một policy có thể tính từ:
- Snapshot creation time.
- Source event creation/deletion.
- End of approved test purpose.
- Incident case closure.
- Legal hold release.
- Backup chain expiry.
- Project migration complete.
- Account termination.
- Last approved use, khi được policy định nghĩa.

Chọn **authoritative anchor** và không tự gia hạn bằng reindex, import lại hoặc retry job.

### 29.2. Mỗi copy type có retention riêng

| Copy | Anchor/trigger thường cần định nghĩa | Câu hỏi |
|---|---|---|
| Active replica | Primary service lifecycle | Khi disable service, replica bị hủy thế nào? |
| Recovery snapshot | Snapshot time/backup policy | Chain/restore horizon bao lâu? |
| PITR/WAL logs | Log segment/time horizon | Có thể tái tạo deleted records tới khi nào? |
| Debug SQL dump | Incident/debug purpose | Job xong ai cleanup temp/logs? |
| Staging clone | Approval end/expiry | Test DB + backup + CI artifacts? |
| CDC topic/DLQ | Event time/queue policy | Replay trễ có hồi sinh data? |
| BI staging dataset | ETL lifecycle | Raw landing table xóa lúc nào? |
| Search/cache | Source version/revoke | Serving có stale data không? |
| Legal evidence | Valid case scope/hold | Ai release và re-evaluate? |
| Customer export | Recipient-specific lifecycle | Outside server control? |

### 29.3. Một ví dụ số không tự là chuẩn

Có thể minh họa debug copy chỉ tồn tại qua một run và backup copy theo approved restore window. Không đưa 7/30/90 ngày thành “chuẩn” cho mọi dataset nếu không có căn cứ.

### 29.4. Retention và access là hai quyết định

Một snapshot có thể cần giữ cho DR nhưng không được dùng để debug/AI training. Preserve/retain không tự grant ordinary read/export.

### 29.5. Review past copies sau đổi policy

Nếu retention giảm hoặc classification tăng, cần đánh giá snapshots, object versions và exports **đang tồn tại**, chứ không chỉ update rule cho future copies.

### 29.6. Scheduler không tự chứng minh cleanup

Một expiry field trong registry không xóa bytes. Cần lifecycle worker, status, retries, per-sink evidence và monitoring backlog.

## 30. Legal hold, forensic preservation và conflict resolution

### 30.1. Phân biệt operational copy và evidence copy

Một DB forensic snapshot có thể được bảo toàn theo approved incident/case, trong khi operational clone cần hủy. Tách storage, permissions và metadata; không giữ toàn production snapshot dưới nhãn LEGAL_HOLD khi chỉ có một vài records thuộc case nếu không có căn cứ.

### 30.2. Hold scope metadata

~~~text
hold_reference
authority_reference
case_and_data_asset_scope
subject_or_record_selectors
preservation_start
review_due
approved_readers
release_authority
copy_assets_covered
ordinary_use_restriction
evidence_integrity_requirements
~~~

### 30.3. Immutable storage có giới hạn

Object lock/WORM có thể bảo vệ chống sửa trái phép nhưng cũng hạn chế deletion. Thiết lập term và scope đúng nghĩa vụ, không bật giữ vĩnh viễn vì “an toàn hơn”.

### 30.4. Hold conflict

Nếu deletion request tới trong lúc hold hợp lệ, quyết định phải theo policy/legal authority với **access restriction** và explicit residual handling; không tự xóa evidence hay giữ toàn bộ dữ liệu ngoài scope.

### 30.5. Release hold phải kích hoạt review mới

Khi hold được release, tái đánh giá other valid retention purposes. Không tự gia hạn thêm một window mới hoặc auto-delete khi còn căn cứ khác.

### 30.6. Access audit

Người preserve evidence không mặc định được đọc raw. Case-scoped JIT access, integrity hash và minimal audit evidence giúp accountability mà không mở rộng dữ liệu.

## 31. Deletion: bản ghi nguồn khác từng bản copy

### 31.1. Các mức xóa

| Mức | Ý nghĩa | Chưa chứng minh |
|---|---|---|
| Business logical delete | Record được mark deleted | Raw storage bytes đã mất |
| Query/access restriction | Không còn phục vụ qua selected path | Backup/index/exports sạch |
| DB row DELETE | Normal query không thấy row | WAL, pages, replicas, backups đã erased |
| TRUNCATE/drop target table | Logical table bị dỡ | File snapshots/backup chain sạch |
| Drop clone/instance | Resource không còn active | Residual provider copies đã hết |
| Object/version cleanup | Selected files/versions removed | External downloads đã xử lý |
| Backup retention expiry | Backup set kết thúc theo policy | All media/backups/provider copies |
| Crypto-erasure | Key paths bị hủy theo evidence | Plaintext copies không tồn tại |
| Media sanitation | Media-level procedure theo backend | All recipients/derivatives đã xóa |
| Verified-with-scope | Đạt một tiêu chí cụ thể | Universal erasure ở mọi nơi |

### 31.2. Một DELETE không lập tức xóa WAL

Engine có thể giữ page versions, redo/WAL và snapshots. Không hứa physical wiping khi chỉ chạy SQL DELETE; đánh giá backend-specific retention và recovery lifecycle.

### 31.3. Target copies cần xóa theo dependency

Một data subject restriction có thể cần cập nhật source, replica, cache, warehouse, search, BI exports và AI indexes. Nếu có valid hold, preserve đúng phần và chặn ordinary use.

### 31.4. Xóa bản sao có thể phá backup chain

Trước khi xóa một incremental segment, xét recoverability, backup dependencies và RPO/RTO obligations. Data minimization và continuity phải phối hợp theo approved policy.

### 31.5. Xóa theo scope, tránh broad destructive query

Không tự DROP production database để xử lý một customer deletion request. Verified request phải bind tenant/subject/field + action. Destructive operations cần guard/approval đúng.

### 31.6. Unknown outcome

Provider API timeout hoặc cleanup script crash không cho phép đánh dấu đã xóa thành công. Lưu UNKNOWN/PARTIAL, retry idempotent và kiểm tra read paths/stores đã biết.

## 32. Restore resurrection và current-policy reconciliation

### 32.1. Kịch bản

~~~text
T1: Snapshot chứa user A, data A và role broad_reader.
T2: User A data được xóa/restrict theo yêu cầu.
T3: broad_reader bị thu hồi.
T4: Backup snapshot T1 được restore sau outage.
T5: Nếu mở serving ngay, data A hoặc role cũ có thể xuất hiện.
~~~

### 32.2. Restore gate

~~~mermaid
flowchart TD
    B["Historical backup/snapshot"] --> I["Isolated restore"]
    L["Current deletion, restriction and IAM ledger"] --> R["Policy reconciliation"]
    I --> R
    R --> D["Remove/restrict ineligible records"]
    D --> K["Rotate credentials and reapply current grants"]
    K --> C["Rebuild caches, search, CDC safely"]
    C --> V["Privacy/fidelity and wrong-role tests"]
    V --> S["Open controlled serving"]
~~~

### 32.3. Tombstone/generation

Một monotonic restriction generation hoặc deletion tombstone có thể giúp consumers/replay không hồi sinh old records. Nó cũng có thể linkable nên cần retention phù hợp **replay/restore horizon** và quyền đọc hẹp.

### 32.4. Replaying old CDC

Một connector backfill từ snapshot cũ có thể gửi old customer row đến downstream. Consumers phải áp **current authoritative restrictions**, không chỉ timestamp của event.

### 32.5. Test isolated restore

Dùng synthetic snapshots hoặc secure approved enclave; không restore full production raw vào public staging để kiểm tra. Verify revoked user/record không query được nhưng approved workloads vẫn chạy.

### 32.6. Không đồng nhất availability DR và privacy DR

Khôi phục trong RTO/RPO thành công chưa chứng minh current privacy obligations được thực thi. Có **recovery correctness** và **data protection correctness** riêng.

## 33. Data copy lifecycle: trạng thái và transitions

### 33.1. Registry states

| State | Ý nghĩa |
|---|---|
| REQUESTED | Chưa phê duyệt |
| APPROVED_SCOPED | Source, purpose, fields, destination đã được duyệt |
| TRANSFORMING_PROTECTED | Đang trích/biến đổi trong trusted boundary |
| VALIDATION_PENDING | Chưa đủ privacy/fidelity verdict |
| QUARANTINED | Lỗi, unknown, raw beyond scope |
| ACTIVE_APPROVED | Đang dùng theo purpose |
| REVIEW_DUE | Cần đánh giá lại |
| RESTRICTED | Không được ordinary use |
| PRESERVED_UNDER_HOLD | Giữ evidence có phạm vi |
| EXPIRED | Không còn căn cứ active use |
| DELETE_REQUESTED | Cleanup request được tạo |
| DELETE_IN_PROGRESS | Một hoặc nhiều stores đang xử lý |
| PARTIAL_OR_UNKNOWN | Chưa đủ per-target outcomes |
| VERIFIED_DELETED_WITH_SCOPE | Đạt mức verification đã định |
| CLOSED_WITH_DOCUMENTED_RESIDUAL | Có residual copies theo approved lifecycle |

### 33.2. Không đánh dấu ACTIVE trước validation

Một copy được import vào staging nhưng chưa kiểm privacy/fidelity, network/credentials và IAM không nên mở cho developers ngay.

### 33.3. Transition permissions

Requester không tự chuyển từ REQUESTED sang APPROVED. Copy operator không tự xóa approved hold. Service account retention worker chỉ có quyền cleanup đúng scope đã được policy engine phê duyệt.

### 33.4. Race conditions

Một hold mới có thể đến khi deletion job đang xử lý, hoặc quyền bị revoke giữa khi copy đang tạo. Cần state-version/CAS, authoritative rechecks và idempotency; không coi hai thao tác đọc-ghi tách rời là atomic.

### 33.5. Deadline và retry không reset retention

Nếu copy hết hạn, retry transform hoặc restore không tự cấp thời hạn mới. Review original purpose/anchor theo policy.

### 33.6. Evidence state khác data state

Copy có thể không query được nhưng backup evidence chưa rõ; lifecycle state nên ghi rõ verified boundary, không biến no-response thành confirmed global deletion.

## 34. Review evidence: điều gì đủ để kết luận?

### 34.1. Các nguồn bằng chứng

- Approved request và policy version.
- Data classification/field allowlist version.
- Source/target assets và lineage metadata.
- Effective IAM/network/configuration.
- Transformation logs chứa safe metadata.
- Privacy/fidelity validation outcomes.
- Source sampling/checksums có bảo vệ.
- Sink-specific deletion status.
- Access/query denial observations.
- Provider/backup attestation.
- Reconciliation of restores/replays.
- Exception/hold reviews.

### 34.2. Phân cấp bằng chứng

~~~text
DECLARED = Policy states a required behavior.
CONFIGURED = Setting/permission is applied.
EXECUTED = Job or API was invoked.
ACKNOWLEDGED = Backend/provider accepted or reported action.
OBSERVED = Controlled query/read result verified at a boundary.
ATTESTED = Provider assures an internal unobservable process.
VERIFIED_WITH_SCOPE = Defined expected outcome reached for named assets.
UNVERIFIED = Scope/evidence insufficient.
~~~

Không dùng OBSERVED trên một SQL read path để kết luận provider physical media erase; attestation về backup không thay actual tenant authorization test.

### 34.3. Không đính raw data làm review evidence

Audit chỉ cần references, counts, approved fieldset, policy/transform version, verdict, actor/action/time, checked sinks và gap. Dump raw PII vào review ticket tạo secondary copy và retention mới.

### 34.4. Positive và negative evidence

- **Positive:** Approved query hoạt động, synthetic FK/test fidelity đúng.
- **Negative:** Wrong-tenant read bị deny, raw marker không vào staging/logs, expired copy không còn served.
- **Activation:** Safe known event/probe chứng minh sink đang hoạt động trước khi assert vắng mặt.

### 34.5. Scope rõ là bắt buộc

Báo cáo “backup đã xóa” phải nói backup sets nào, trong region/account nào, loại deletion nào, thời gian, provider/documented residual và các đích chưa thể verify.

### 34.6. Reviewer nên có quyền xem metadata, không tự READ_RAW

Owner/reviewer có thể đánh giá copy inventory và test result mà không cần download toàn customer database. Khi cần xem raw theo incident, dùng scoped approval riêng và audit.

## 35. SQL: xây copy inventory và review registry

Các ví dụ sau dùng cú pháp PostgreSQL-like để minh họa quản lý **metadata của database copies**, không phải schema chứa raw customer data. Implementation thực cần đánh giá isolation, retention, access và concurrency.

### 35.1. Data assets và source catalog

~~~sql
CREATE TABLE reviewed_database_asset (
    data_asset_ref VARCHAR(160) PRIMARY KEY,
    service_ref VARCHAR(160) NOT NULL,
    data_owner_ref VARCHAR(160) NOT NULL,
    classification_policy_ref VARCHAR(160) NOT NULL,
    source_schema_version VARCHAR(100) NOT NULL,
    current_status VARCHAR(40) NOT NULL
);
~~~

### 35.2. Registry cho copy

~~~sql
CREATE TABLE database_copy_registry (
    copy_reference UUID PRIMARY KEY,
    source_asset_ref VARCHAR(160) NOT NULL
        REFERENCES reviewed_database_asset(data_asset_ref),
    parent_copy_reference UUID,
    copy_type VARCHAR(80) NOT NULL,
    purpose_reference VARCHAR(160) NOT NULL,
    requester_reference VARCHAR(160) NOT NULL,
    data_owner_reference VARCHAR(160) NOT NULL,
    destination_environment_ref VARCHAR(160) NOT NULL,
    destination_region_ref VARCHAR(160),
    approved_fieldset_reference VARCHAR(160) NOT NULL,
    approved_scope_reference VARCHAR(160) NOT NULL,
    transform_policy_version VARCHAR(100),
    retention_policy_reference VARCHAR(160) NOT NULL,
    approval_reference VARCHAR(160),
    created_at TIMESTAMPTZ NOT NULL,
    review_due_at TIMESTAMPTZ,
    lifecycle_state VARCHAR(60) NOT NULL,
    review_evidence_reference VARCHAR(160)
);
~~~

Một recursive lineage graph cần constraints/indices và parent-child references; bài không giả định parent luôn cùng DB/tenant. Copy metadata có thể linkable và phải có quyền đọc hẹp.

### 35.3. Copy edges cho nhiều downstreams

~~~sql
CREATE TABLE database_copy_lineage_edge (
    source_copy_reference UUID NOT NULL,
    target_copy_reference UUID NOT NULL,
    relationship_type VARCHAR(80) NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (source_copy_reference, target_copy_reference)
);
~~~

Một data asset có thể sinh bản sao theo chain; edges cần version/timestamp và checks tránh cycles/invalid references khi production triển khai.

### 35.4. Review events

~~~sql
CREATE TABLE database_copy_review_decision (
    review_reference UUID PRIMARY KEY,
    copy_reference UUID NOT NULL,
    policy_version VARCHAR(120) NOT NULL,
    reviewer_reference VARCHAR(160) NOT NULL,
    decision VARCHAR(80) NOT NULL,
    decision_time TIMESTAMPTZ NOT NULL,
    approved_purpose_reference VARCHAR(160),
    approved_fieldset_reference VARCHAR(160),
    exception_reference VARCHAR(160),
    evidence_reference VARCHAR(160)
);
~~~

Không cho requester tự ghi APPROVED nếu thiếu authoritative review action; DB constraints/roles/workflow cần thực thi.

### 35.5. Xác định owner missing và review overdue

~~~sql
SELECT
    copy_reference,
    source_asset_ref,
    destination_environment_ref,
    lifecycle_state
FROM database_copy_registry
WHERE review_due_at <= :trusted_now
  AND lifecycle_state IN ('ACTIVE_APPROVED', 'REVIEW_DUE');
~~~

Đây là **candidates**, không tự destructive action. Review deadline có thể cần exclude hold, incident, maintenance theo approved policy.

### 35.6. Tránh single table chứa raw identifiers

Một register tham chiếu copyRef, sourceRef, tenantScopeRef thay vì customerEmail, national ID hoặc raw logs. Các references có thể vẫn được liên kết, nên classification/retention và IAM vẫn cần.

### 35.7. Hạn chế của SQL demo

Để production-ready, cần tenant/RLS, check constraints, referential integrity, IAM, immutable audit, version conflict control, reliable event/outbox, indexes, cleanup của registry và database-level backups cho chính metadata.

## 36. YAML policy-as-code: Database copy review

~~~yaml
policy_id: DATABASE_COPY_REVIEW_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Database
lesson: Database copy review
approval_state: NEEDS_REVIEW
policy_owner: data_protection_owner
execution_owner: database_platform_owner

request:
  require_named_business_purpose: true
  require_data_owner_approval: true
  require_destination_environment_owner: true
  require_verified_requester_identity: true
  require_record_tenant_field_scope: true
  require_copy_type_and_source_version: true
  require_retention_and_cleanup_plan: true

necessity:
  synthetic_first_for_dev_test: true
  prefer_projection_or_aggregate: true
  full_raw_copy: EXCEPTION_REVIEW_ONLY
  unknown_or_unclassified_field: REJECT_AND_REVIEW
  source_field_allowlist_registry: DATA_COPY_FIELD_POLICY_V1

copy_types:
  inventory_required:
    - REPLICA
    - SNAPSHOT
    - FULL_BACKUP
    - INCREMENTAL_BACKUP
    - PITR_WAL_BINLOG
    - LOGICAL_DUMP
    - DATABASE_CLONE
    - CDC_EVENT
    - ETL_STAGE
    - WAREHOUSE
    - SEARCH_INDEX
    - CACHE
    - AI_DERIVED
    - TEMP_EXPORT
    - DEVELOPER_LOCAL
    - PROVIDER_INTERNAL_IF_KNOWN
  unknown_copy: TRACK_AND_ESCALATE

transform:
  require_trusted_source_boundary: true
  forbid_wildcard_select_without_review: true
  forbid_raw_production_credentials_to_test: true
  free_text_and_blob_scan: REVIEWED_FORMAT_SPECIFIC
  pseudonym_mapping_location: RESTRICTED_TRANSFORM_ZONE
  require_privacy_validation: true
  require_fidelity_validation: true

destination:
  identity_and_access_policy_ref: COPY_DESTINATION_IAM_V1
  approved_regions_ref: COPY_REGION_MATRIX_V1
  restrict_unapproved_external_egress: true
  test_credentials_required_for_nonproduction: true
  disable_real_email_payment_webhooks_in_test: true
  backup_policy_review_required: true

lifecycle:
  retention_policy_ref: DATABASE_COPY_RETENTION_V1
  define_retention_anchor_per_copy: true
  require_review_due_or_expiry_event: true
  preserve_original_deadline_on_replay: true
  require_owner_for_orphan_copies: true
  legal_hold_registry_ref: APPROVED_COPY_HOLDS_V1

deletion:
  authorize_scoped_request: true
  restrict_normal_serving_before_cleanup_when_required: true
  track_per_target_outcomes: true
  idempotency_and_retry: true
  reconcile_search_cache_cdc_ai_copies: true
  reconcile_backups_on_restore: true
  report_unknown_physical_erasure: true

evidence:
  never_attach_raw_database_dump: true
  safe_audit_metadata_only: true
  record_policy_transform_schema_versions: true
  distinguish_config_executed_observed_attested: true
  require_checked_sinks_and_unverified_gaps: true

review_triggers:
  - NEW_SENSITIVE_FIELD
  - SCHEMA_OR_CLASSIFICATION_DRIFT
  - NEW_TENANT_OR_COPY_DESTINATION
  - IAM_OR_NETWORK_CHANGE
  - BACKUP_PITR_OR_REPLICATION_CHANGE
  - NEW_CDC_CONSUMER_OR_VENDOR
  - PURPOSE_OR_ENVIRONMENT_CHANGE
  - DATA_DELETION_OR_RESTRICTION
  - HOLD_OR_INCIDENT
  - REVIEW_DEADLINE
  - OFFBOARDING_OR_ACCOUNT_CLOSURE
~~~

### 36.1. Không phải file chạy được ngay

Đây là **policy specification minh họa**, không là cú pháp chính thức của PostgreSQL, Spring Boot, cloud DB hay một engine quản trị cụ thể. Registry refs phải map vào catalog thực, approval và enforcement.

### 36.2. Một trạng thái NEEDS_REVIEW không cấp quyền

Nếu policy hoặc approved fieldset chưa có hiệu lực, copy job phải không được phép tạo raw copy tới untrusted destination.

### 36.3. Combining rules

Một workflow backup DR có approved full data copy không có nghĩa analysts được query toàn raw backup để làm BI. Copy rights, ordinary-use rights, export/recipient permissions và preservation requirements phải **tách biệt**.

### 36.4. Runtime drift

YAML đã review nhưng database snapshot đang public/cross-account thì controls chưa đạt. Cần effective resource policy, network/IAM observation và negative access tests.

### 36.5. Policy version change

Nếu source fields hoặc classification đổi, copies cũ có thể cần re-scan/restrict/recreate; không chỉ sửa rule cho future requests.

## 37. Spring Boot-style copy approval service

### 37.1. Request DTO

~~~java
record DatabaseCopyRequest(
    String sourceAssetReference,
    String purposeReference,
    String destinationEnvironmentReference,
    String requestedCopyType,
    String approvedScopeReference,
    String approvalReference
) {}

record DatabaseCopyAccepted(
    String copyReference,
    String lifecycleState
) {}
~~~

### 37.2. Server-side authorization

~~~java
// Java/Spring Boot-style pseudocode.
// TrustedActorContext is created from server-authenticated identity.
public DatabaseCopyAccepted requestCopy(
        TrustedActorContext actor,
        DatabaseCopyRequest request) {

    var authorization = copyPolicy.requireApprovedRequest(
        actor,
        request.sourceAssetReference(),
        request.purposeReference(),
        request.destinationEnvironmentReference(),
        request.requestedCopyType(),
        request.approvedScopeReference(),
        request.approvalReference());

    var job = copyRegistry.createApprovedJob(
        authorization.sourceVersion(),
        authorization.fieldAllowlistReference(),
        authorization.rowTenantSelectorReference(),
        authorization.transformPolicyVersion(),
        authorization.retentionPolicyReference(),
        authorization.destinationReference());

    copyOutbox.enqueue(job.reference());

    return new DatabaseCopyAccepted(
        job.reference(),
        "APPROVED_PENDING_TRANSFORM");
}
~~~

Một response ACCEPTED không chứng minh copy đã được sanitized/created/verified. Chỉ sau các gates có kết quả mới chuyển ACTIVE_APPROVED.

### 37.3. Không cho model/client tự chỉ định quyền

Fields như tenantId, role, fieldSet=ALL hoặc overrideReason=URGENT từ HTTP body không tự trở thành authority. Mọi scope phải kiểm với trusted owner/tenant/approval records.

### 37.4. Worker transform có boundary

~~~java
// Conceptual pseudocode: no runnable connector/repository supplied.
void processCopyJob(CopyJobReference ref) {
    var approved = copyRegistry.requireCurrentScopedApproval(ref);

    var source = protectedExtractor.readAuthorizedSubset(
        approved.sourceSnapshot(),
        approved.tenantSelector(),
        approved.fieldAllowlist());

    var sanitized = protectedTransformer.transform(
        source,
        approved.transformPolicyVersion(),
        approved.copyNamespace());

    var privacyResult = privacyGate.validate(
        sanitized,
        approved.dataCategories(),
        approved.sourceFieldPolicy());

    var fidelityResult = fidelityGate.validate(
        sanitized,
        approved.testOrBusinessContract());

    if (!privacyResult.passed() || !fidelityResult.passed()) {
        quarantine.recordSafeFailure(
            ref, privacyResult.safeSummary(),
            fidelityResult.safeSummary());
        return;
    }

    var current = copyPolicy.revalidateBeforeDestination(
        ref, approved.destinationReference());

    destinationImport.importApproved(
        current, sanitized.approvedArtifactReference());

    copyRegistry.markImportedRestricted(ref);
}
~~~

### 37.5. Revalidation trước import

Có thể có quyền bị revoke/hold xuất hiện giữa request và import. Job cần check authoritative policy và available current generation, không chỉ cached APPROVED từ lúc bắt đầu.

### 37.6. Mã trên không giải quyết mọi rủi ro

Chưa có transactional outbox, IAM, temp-file cleanup, encryption, backpressure, retry, legal hold race/locks, provider attestation, audit retention và actual backup restore. Đây là **outline để dạy cách tách control boundaries**, không phải code production hoàn chỉnh.

### 37.7. Bảo vệ exceptions và logs

Khi ETL hoặc destination import lỗi, tránh log raw row, JDBC parameters hoặc dump source object vào error message. Chỉ log safe request/copyRef, policy version, reason code và counters.

## 38. SQL: tạo tập dữ liệu copy với scope rõ ràng

### 38.1. Không trích từ mọi tenants

~~~sql
-- Illustrative projection within an approved trusted extraction zone.
SELECT
    o.order_reference,
    o.customer_reference,
    o.order_status,
    o.product_group
FROM orders o
WHERE o.tenant_reference = :verified_tenant
  AND o.created_at >= :approved_start
  AND o.created_at < :approved_end;
~~~

Các references vẫn có thể linkable. Kết quả **chưa được phép gửi sang dev/test** nếu còn raw identifiers hoặc chưa qua required transformation.

### 38.2. Chỉ lấy trường cần thiết cho analytics

~~~sql
-- Approval must cover grouping dimensions and disclosure risk.
SELECT
    o.product_group,
    COUNT(*) AS order_count
FROM orders o
WHERE o.tenant_reference = :verified_tenant
  AND o.created_at >= :approved_start
  AND o.created_at < :approved_end
GROUP BY o.product_group;
~~~

COUNT không tự anonymous. Review số distinct subjects, rare groups, user-level contributions và repeated queries trước external release.

### 38.3. Mapping synthetic IDs chỉ trong protected zone

~~~sql
CREATE TABLE protected_copy_id_mapping (
    copy_reference VARCHAR(160) NOT NULL,
    entity_type VARCHAR(60) NOT NULL,
    original_reference VARCHAR(160) NOT NULL,
    synthetic_reference VARCHAR(160) NOT NULL,
    PRIMARY KEY (copy_reference, entity_type, original_reference),
    UNIQUE (copy_reference, entity_type, synthetic_reference)
);
~~~

Bảng mapping không được export sang general staging. Tạo synthetic references bằng trusted generator với collision checks; không tự dùng hash email không khóa.

### 38.4. Remap FK cùng dataset

~~~sql
-- Assumes approved_order_subset and mapping tables are inside
-- the protected transform zone. Illustrative query only.
SELECT
    order_map.synthetic_reference AS test_order_ref,
    customer_map.synthetic_reference AS test_customer_ref,
    o.order_status,
    o.product_group
FROM approved_order_subset o
JOIN protected_copy_id_mapping order_map
  ON order_map.copy_reference = :copy_ref
 AND order_map.entity_type = 'ORDER'
 AND order_map.original_reference = o.order_reference
JOIN protected_copy_id_mapping customer_map
  ON customer_map.copy_reference = :copy_ref
 AND customer_map.entity_type = 'CUSTOMER'
 AND customer_map.original_reference = o.customer_reference;
~~~

### 38.5. Check referential integrity sau transform

~~~sql
SELECT COUNT(*) AS orphan_order_count
FROM test_orders o
LEFT JOIN test_customers c
  ON c.test_customer_ref = o.test_customer_ref
WHERE c.test_customer_ref IS NULL;
~~~

Result = 0 chỉ xác minh quan hệ theo test. Không chứng minh PII đã biến mất, fieldset đầy đủ hoặc dataset không linkable.

### 38.6. Không dùng hẳn bản sao production để validate SQL này

Chạy queries trên synthetic fixtures hoặc protected approved sample trong boundary đã xác định. Đặc biệt tránh cross-tenant accidental exports khi chạy trực tiếp dưới superuser.

## 39. SQL: row-level access và limitations khi copy

### 39.1. Row-level policy trong source có phạm vi

Một PostgreSQL-style RLS policy có thể có dạng:

~~~sql
-- Illustrative: function resolves verified tenant identity in
-- a trusted DB session, not from arbitrary client input.
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;

CREATE POLICY orders_tenant_read
ON orders FOR SELECT
USING (tenant_reference = current_setting('app.verified_tenant', true));
~~~

Cảnh báo: PostgreSQL roles có đặc quyền đặc biệt, owner/bypass paths và connection-pool session settings cần review. Mã minh họa **không phải cấu hình hoàn chỉnh**, và không được set app.verified_tenant từ untrusted request mà không xác thực/transaction lifecycle. Một số production designs cần FORCE ROW LEVEL SECURITY, revoke bypass, parameter scope và tests theo engine version.

### 39.2. Backup bypass là threat riêng

Physical backup/snapshot không đi qua app SELECT/RLS thông thường. Nếu raw copy được restore vào môi trường role khác, policy phải được review/reapplied cho destination; không suy RLS của source che bytes trong snapshot.

### 39.3. Column privileges và views

Dùng approved views/projections và least-privilege accounts cho analytics, nhưng nhớ rằng dữ liệu xuất qua logical dump hoặc direct storage snapshot có thể có route khác.

### 39.4. SQL injection không phải only data leakage

Parameterized SQL cần thiết nhưng không ngăn một role có quyền broad SELECT/export thực hiện query hợp lệ mà vẫn vượt purpose. Authorization và field minimization quan trọng ngay cả khi không có injection.

### 39.5. Audit credential leak

JDBC connection URL, DB username/password, connection pool diagnostics và query traces có thể bị copy sang logs/CI/support. Masking credentials tại logs và sử dụng short-lived secrets/test accounts khi thích hợp.

## 40. Deletion adapters và evidence cho từng copy target

### 40.1. Conceptual interface

~~~text
CopyLifecycleAdapter:
  identify(copyRef, copyType, targetScope)
  restrictRead(copyRef, currentRestriction)
  requestScopedDelete(copyRef, verifiedRequest)
  observeDeletionStatus(jobRef)
  verifyAllowedReadPaths(copyRef)
  describeResidualBackupAndProviderLimitations(copyRef)
  reportEvidenceWithScope(copyRef)
~~~

Không giả định mọi backend hỗ trợ identify/purge/verify tại granularity một row; capability matrix phải được provider/engine owner xác minh.

### 40.2. Per-target ledger

~~~sql
CREATE TABLE database_copy_deletion_outcome (
    deletion_request_reference UUID NOT NULL,
    copy_reference UUID NOT NULL,
    target_sink_reference VARCHAR(160) NOT NULL,
    requested_at TIMESTAMPTZ NOT NULL,
    requested_action VARCHAR(80) NOT NULL,
    policy_version VARCHAR(120) NOT NULL,
    outcome VARCHAR(80) NOT NULL,
    acknowledged_at TIMESTAMPTZ,
    verified_at TIMESTAMPTZ,
    evidence_reference VARCHAR(160),
    PRIMARY KEY (deletion_request_reference, copy_reference, target_sink_reference)
);
~~~

### 40.3. Idempotent retries

Nếu delete API timeout, request có thể đã được thực hiện. Dùng idempotency key/job ref nếu backend hỗ trợ, kiểm status, và không reset deadline hay target selector khi retry.

### 40.4. Per-target states

~~~text
REQUESTED
PENDING
ACKNOWLEDGED
LOGICALLY_INACCESSIBLE_OBSERVED
COPY_RESOURCE_REMOVED
BACKUP_RETENTION_PENDING
PRESERVED_UNDER_HOLD
PARTIAL
UNKNOWN
FAILED_RETRYABLE
FAILED_REVIEW_REQUIRED
VERIFIED_WITH_SCOPE
~~~

### 40.5. Không báo global deletion từ một read path

Nếu primary DB trả 404 nhưng cache, historical export, provider backup hoặc offline dump chưa có evidence, tổng trạng thái cần phản ánh residual, không tự VERIFIED_ALL.

### 40.6. Phân biệt authority và execution

Reviewer có thể approve scoped deletion; operator được quyền thực thi; audit reader chỉ xem safe outcome. Không đưa quyền broad DROP DATABASE cho lifecycle worker của từng subject.

## 41. Review questionnaire: người review nên hỏi gì?

### 41.1. Purpose, source và contents

- Copy được yêu cầu cho business/test/DR activity nào?
- Source-of-truth, snapshot time và schema version nào?
- Có lựa chọn synthetic, aggregate hoặc projection không?
- Những tenants/rows/tables/columns nào thực sự cần?
- Có free-text, JSON, BLOB, secrets, attachments hay system catalogs không?
- Nếu copy derived, nguồn và linkability thế nào?

### 41.2. Destination và recipients

- Tài khoản/project/region/environment nào?
- Ai có quyền READ/EXPORT/RESTORE/DELETE/SHARE?
- Có external SaaS/vendor/subprocessor nào nhận?
- Có live credentials, scheduler, notifications hay CDC backflow không?
- Logs/CI artifacts/local machines/warehouse có tạo thêm copies không?
- Network/public access và encryption/key scope thế nào?

### 41.3. Retention và holds

- Retention class/anchor/triggers được phê duyệt là gì?
- Có active legal hold, incident preservation hoặc restore obligation không?
- Backup/PITR/WAL chain và immutable snapshots có giữ old state?
- Khi end-of-purpose, cleanup từng target ra sao?
- Nếu restore/replay, làm sao ngăn deleted data hồi sinh?
- Chủ sở hữu/deletion adapter/evidence limitations là ai?

### 41.4. Verification

- Có ground truth về source fields và classification không?
- Copy privacy/fidelity tests đã chạy trên đúng backend/version chưa?
- Wrong-tenant/role và egress tests có actual observation không?
- Provider/backup internal copies có evidence hay chỉ attestation?
- Có orphan copies hoặc owner unknown không?
- Reviewer có đủ quyền để quyết định mà không phải tải raw dataset không?

### 41.5. Kết quả review phải hành động được

~~~text
copyRef: DEMO_COPY_01
decision: APPROVED_WITH_CONDITIONS
allowedPurpose: SCHEMA_MIGRATION_TEST
sourceScope: DEMO_ORDER_FIELDS_V2
destination: ISOLATED_QA
requiredTransform: TEST_SANITIZE_V3
mustPass: FIELD_ALLOWLIST, FK, EGRESS, IAM
retentionPolicyRef: TEST_COPY_RETENTION_V1
owner: DATA_PLATFORM_OWNER
unverifiedCopyType: OFFLINE_EXPORTS
condition: NO_UNAPPROVED_DOWNLOADS
~~~

Đây là synthetic decision; status APPROVED_WITH_CONDITIONS chỉ dùng khi authority thực chấp thuận. Không tự gắn vào raw production data.

## 42. Privacy validation và fidelity validation cho một copy

### 42.1. Hai câu hỏi độc lập

**Privacy validation:** Bản copy có chỉ chứa dữ liệu cần cho approved purpose, đúng nhãn và quyền, không có raw secrets, không chuyển sai tenant/recipient, không dễ bị link lại ngoài threat model?

**Fidelity validation:** Bản copy có còn đủ schema, key relationships, business invariants, edge cases, distribution và behavior cho test/analytics/restore purpose không?

Một dataset có quan hệ FK đúng vẫn có thể chứa PII thật. Một dataset sạch PII nhưng làm mất all-negative-case rows có thể không dùng được cho migration test.

### 42.2. Cần ground truth độc lập

Classifier/transformer đang được kiểm thử không được tự tạo expected data classifications. Sử dụng approved field catalog, synthetic canaries và independent test oracle.

### 42.3. Kiểm tra privacy

- Source record/tenant field allowlist.
- Unknown fields/schema drift.
- Direct identifiers, secrets và forbidden fields.
- Nested JSON, free text, attachments/file metadata.
- Quasi-identifiers, rare patterns và cross-dataset linkability.
- Mapping original-to-synthetic IDs còn ở protected zone.
- Destination encryption/IAM/egress và debug logging.
- Search/cache/index/CDC/CI artifacts downstream.
- Retention metadata, copy registry và cleanup path.

### 42.4. Kiểm tra fidelity

- Row counts và distribution mục tiêu.
- FK, primary key, uniqueness, null behavior.
- Status transitions, composite keys.
- Date/time ordering và business constraints.
- Database migrations tương thích.
- Query patterns/index selectivity khi cần benchmark.
- Negative cases/outliers được synthesize đủ dùng.
- Restore integrity và approved functional workloads.

### 42.5. Không dùng một PII regex làm chứng nhận sạch

DLP scan có thể false negative, đặc biệt free text, international names, binary files, obfuscated tokens, rare quasi-identifiers. Kết luận phải có **format, coverage, known limitations**, kết hợp schema/policy và manual risk review khi cần.

### 42.6. Không dùng PII thật làm test fixtures

Tạo synthetic canaries giả như FAKE_PRIVACY_MARKER_A, fake.invalid emails, fake tokens không hiệu lực; không cố tạo real production leak để kiểm tra scanner.

## 43. Ma trận kiểm thử Database copy review

Bảng sau mô tả **66 tình huống** với expected behavior. Đây là test specification, không có nghĩa một hệ thống production đã được xác minh.

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| D01 | Request full raw clone chỉ để unit test | Synthetic alternative/review |
| D02 | Request không có data owner | Không tạo copy |
| D03 | Request mục đích không rõ | NEEDS_REVIEW/REJECT |
| D04 | Copy tenant A nhưng selector gồm tenant B | Chặn và log safe decision |
| D05 | Source schema thêm sensitive field mới | Unknown/schema drift gate fail |
| D06 | SELECT * từ customers để test status | Field necessity gate fail |
| D07 | Approved projection không chứa email | Export đúng fieldset |
| D08 | Raw payment token trong backup dev | Reject/quarantine/reset secrets |
| D09 | Test environment dùng production SMTP key | Egress/credential gate fail |
| D10 | Query log in JDBC chứa synthetic secret | Logging violation detected |
| D11 | RLS enabled source, nhưng snapshot target role broad | Destination IAM review/test fail |
| D12 | Read-only analyst có SELECT mọi tenants | Scope gate fail |
| D13 | Multi-tenant dataset có wrong tenant FK | Referential/tenant integrity fail |
| D14 | Pseudonym map được import vào staging | Mapping isolation fail |
| D15 | Stable unkeyed email hash | Linkability review required |
| D16 | Synthetic ID collision | Uniqueness test fail |
| D17 | Remapped FK orphan | Fidelity gate fail |
| D18 | Rare location/time combination | Re-identification assessment |
| D19 | Nested JSON có secret marker | Format-aware scan/omit |
| D20 | PDF/attachment hidden text | Format-aware validation |
| D21 | Source-side transform thất bại | Không gửi raw ra target |
| D22 | Temp extract còn sau job crash | Cleanup/quarantine |
| D23 | Copy exported to public bucket | Access/config gate fail |
| D24 | Snapshot shared cross-account ngoài scope | IAM risk gate fail |
| D25 | Snapshot encryption không đúng key scope | Crypto policy fail |
| D26 | Encryption enabled nhưng raw role broad | Authorization test fail |
| D27 | Read replica phục vụ stale deleted row | Current restriction/replication test |
| D28 | Failover hồi sinh old privilege | Reapply IAM before serving |
| D29 | Full backup chứa historical deleted row | Backup lifecycle/restore handling |
| D30 | Incremental chain thiếu segment | Restore fidelity fail |
| D31 | WAL/PITR đủ phục hồi state trước delete | Restore reconciliation required |
| D32 | CDC publishes new sensitive column | Field/schema drift gate |
| D33 | CDC consumer bỏ DELETE event | Deletion propagation test fail |
| D34 | Replay CDC sau deletion | Không hồi sinh record |
| D35 | Broker/DLQ giữ raw sau target cleanup | Residual copy inventory |
| D36 | Warehouse landing giữ raw contact | ETL retention/minimization fail |
| D37 | Materialized view chứa deleted record | Refresh/invalidation test |
| D38 | Search index vẫn trả old note | Serving path check fail |
| D39 | AI embeddings từ restricted source | Derived copy lifecycle review |
| D40 | BI aggregate một subject | Disclosure review, không tự PUBLIC |
| D41 | BI exporter tải CSV raw không được duyệt | Export permission gate fail |
| D42 | Developer download dump rồi mask local | Boundary violation |
| D43 | CI test report in raw query result | Artifact/log gate fail |
| D44 | Source delete API báo thành công | Không tự claim all-copy erase |
| D45 | Backend deletion HTTP 202 | PENDING, chờ state phù hợp |
| D46 | Provider deletion timeout | UNKNOWN/retry idempotent |
| D47 | Delete target NOT_FOUND nhưng wrong namespace | Scope validation fail |
| D48 | Replica/cache cleanup xong, backup còn | PARTIAL/RESIDUAL state |
| D49 | Old snapshot restore chứa revoked user | Current restriction reconciliation |
| D50 | Restored clone chạy production cron | Jobs disabled before access |
| D51 | Backup hold cho case A | Preserve scoped A, không kéo toàn B |
| D52 | Hold released | Re-evaluate active retention |
| D53 | Orphan DB clone không owner | Alert/quarantine/review |
| D54 | Copy review_due elapsed | Stop ordinary use/review per policy |
| D55 | Copy project terminated | Trigger cleanup workflow |
| D56 | Data classification tăng | Legacy copies re-review |
| D57 | Provider region changed | Location/recipient review |
| D58 | New downstream AI connector | Purpose/lineage review |
| D59 | Backup/restore test uses raw outside enclave | Test boundary fail |
| D60 | Real contact dữ liệu trong sample test | No raw test fixture; synthetic |
| D61 | False PASS vì collector không chạy | Activation check catches |
| D62 | Valid synthetic copy with correct FK | Positive test succeeds |
| D63 | Valid DR backup under approved policy | Restore/continuity positive test |
| D64 | Retention job retry sau deletion | Không tái tạo/xóa nhầm scope |
| D65 | Evidence ticket đính raw SQL dump | Audit minimization fail |
| D66 | Copy deleted but external downloaded export exists | Report gap, no global claim |

### 43.1. Ma trận cần gắn copy types/engines

Một test trên PostgreSQL logical dump không tự kiểm physical snapshot semantics của managed SQL khác. Gắn **DB engine, version, provider, region, copy mechanism, actor và scope**.

### 43.2. Positive cases không kém negative

Nếu mọi copy request luôn bị từ chối, khó đáp ứng DR/test mục đích hợp lệ. Kiểm approved scoped copy và DR restore có utility, nhưng vẫn không có forbidden egress.

### 43.3. Observable boundaries

Mỗi case cần chỉ rõ điểm quan sát: source query, protected transform, artifact bytes, target DB, IAM, network sink, log collector, search/warehouse, backup/DR hoặc provider attestation.

### 43.4. Failure là dữ liệu kiểm thử

Một pipeline dừng vì unknown field nên báo REVIEW_REQUIRED hoặc QUARANTINED, không âm thầm drop entire business table và gọi PASS nếu fidelity bị phá.

## 44. Gherkin: đặc tả review và lifecycle

~~~gherkin
Feature: Database copies require reviewed purpose and scoped controls

  Scenario: Unit testing uses synthetic data by default
    Given a developer requests a full production clone for contract tests
    When the necessity review evaluates the request
    Then a synthetic fixture alternative is selected
    And no full production data copy is created

  Scenario: A new sensitive field cannot silently cross the boundary
    Given an approved copy schema includes order status and category
    And the source schema introduces customerSecretNote
    When the extraction pipeline begins
    Then the new field is rejected or queued for review
    And the unapproved value is not copied to staging

  Scenario: Wrong tenant cannot be included by a client-provided selector
    Given requester A is authorized only for tenant A
    And the payload asks for rows of tenant B
    When the copy controller checks authorization
    Then the request is denied
    And no database export job is queued

  Scenario: Protected transformation keeps test relationships valid
    Given synthetic or approved scoped orders and customers
    When protected transformation remaps identifiers
    Then no original identifier mapping leaves the trusted zone
    And transformed order foreign keys reference transformed customers

  Scenario: Test imports cannot execute production side effects
    Given an isolated test environment receives an approved dataset
    When background workers start
    Then production mail payment and webhook destinations are blocked
    And approved test-only sinks remain functional

  Scenario: Source deletion propagates to CDC and derived copies
    Given a synthetic record has been deleted at the authority source
    When a delayed CDC event is replayed
    Then the stale record is not served by search or warehouse queries
    And reconciliation evidence records checked sinks

  Scenario: Historical restore cannot revive revoked data
    Given a snapshot was created before a record deletion
    When the snapshot is restored into an isolated environment
    Then current restriction and IAM state are reapplied
    Before the environment is opened to approved users

  Scenario: Active case hold preserves only relevant evidence
    Given case A has an approved preservation hold
    And unrelated copy B is expired
    When the lifecycle worker runs
    Then scoped evidence for case A is preserved
    And unrelated expired copy B follows normal deletion policy

  Scenario: Provider deletion acknowledgment is not universal erasure
    Given provider API accepts the scoped deletion request
    When evidence is recorded
    Then the result is labeled with provider acknowledgment scope
    And unverified backups and offline exports remain visible as gaps

  Scenario: Authorized recovery still works
    Given a disaster recovery copy has a valid approved purpose
    When recovery tests run against a synthetic snapshot
    Then approved workload and data integrity tests succeed
    And previously revoked rights are not reopened
~~~

### 44.1. Gherkin cần step definitions thực

Chuyển Given/When/Then thành tests trên source SQL, DB identity, destination gateway, collector, network egress và retention adapter. Một file feature nằm trong repository không tự chứng minh kiểm soát có hiệu lực.

### 44.2. Test no leak cần activation

Nếu broker/collector chưa nhận event hoặc job không chạy, kết quả “không thấy marker” không là bằng chứng. Seed known-safe event và kiểm sink hoạt động trước negative assertions.

### 44.3. Không test bằng secrets production

Dùng synthetic markers và fake credentials. Không làm lộ active token chỉ để xác minh secret scanner.

## 45. JUnit/Spring Boot-style test harness

### 45.1. Unit test copy request scope

~~~java
// Pseudocode: test helpers and services supplied by actual project.
@Test
void wrongTenantCannotCreateCopy() {
    var actor = SyntheticActor.forTenant("DEMO_TENANT_A");
    var request = SyntheticCopyRequest.forTenant(
        "DEMO_TENANT_B", "SCHEMA_MIGRATION_TEST");

    assertThatThrownBy(() -> copyService.requestCopy(actor, request))
        .isInstanceOf(AccessDeniedException.class);

    assertThat(outboxRecorder.copyJobs()).isEmpty();
}
~~~

Đây không phải code chạy độc lập; cần test fixtures, auth, policy, repository và recorder. Assert empty queue chỉ có nghĩa nếu recorder được nối với actual outbox action.

### 45.2. Privacy field contract test

~~~java
@Test
void copyOutputDoesNotContainSyntheticRawContact() {
    var source = SyntheticOrderGraph.withMarker(
        "FAKE_PRIVACY_MARKER_EMAIL_A");

    var output = protectedCopyHarness.transformApproved(source);

    assertThat(output.columns())
        .doesNotContain("customer_email");
    assertThat(output.serializedArtifact())
        .doesNotContain("FAKE_PRIVACY_MARKER_EMAIL_A");
    assertThat(output.rows()).isNotEmpty();
}
~~~

Test này không tự kết luận tất cả formats sạch; cần nested JSON, blobs, metadata, logs và retries theo scope.

### 45.3. Referential integrity test

~~~java
@Test
void remappedOrdersReferenceExistingSyntheticCustomers() {
    var target = protectedCopyHarness.createSyntheticRelationalCopy();

    assertThat(target.countOrphanOrders()).isZero();
    assertThat(target.hasOriginalSourceIds()).isFalse();
    assertThat(target.isolatedTestIdentityWasUsed()).isTrue();
}
~~~

Cần xác định hasOriginalSourceIds dựa known synthetic ground truth, không dựa vào cùng mapper code đang kiểm thử.

### 45.4. Replay/restore test dùng fake clock

~~~text
1. Create synthetic user A and backup state T1.
2. Record approved deletion/restriction at T2.
3. Advance trusted test clock, then restore T1 in isolation.
4. Apply current deletion/role ledger at restore gate.
5. Attempt unauthorized read for A and confirm denial.
6. Attempt approved test read for unrelated user B and confirm success.
7. Replay old CDC insert/update and confirm A is not reintroduced.
8. Record actual checked paths and unresolved snapshot bytes.
~~~

Dùng deterministic clock/event barriers thay vì Thread.sleep khi có thể.

### 45.5. Error path logging

~~~java
@Test
void copyFailureDoesNotPrintSensitiveRows() {
    copyHarness.seedSyntheticMarker("FAKE_TEST_SECRET_A");
    copyHarness.forceDestinationTimeout();

    assertThat(logCollector.safeHeartbeatObserved()).isTrue();
    assertThat(logCollector.capturedText())
        .doesNotContain("FAKE_TEST_SECRET_A");
}
~~~

Nếu collector không hoạt động, safeHeartbeatObserved cần FAIL. Test không đảm bảo không có marker ở third-party provider logs ngoài khả năng quan sát; báo scope rõ.

### 45.6. Biến kiểm thử thành contract trên actual backend

Mocks tốt cho logic nhưng không xác minh engine/provider-specific SQL grants, snapshot sharing, WAL retention và DR restore. Tổ chức cần integration/system tests theo backend và assurance khi không thể quan sát internal provider copies.

## 46. CI quality gates và thay đổi cần review

### 46.1. Những thay đổi cần tự động kích hoạt

| Change | Review/test trigger |
|---|---|
| New DB table/column | Classification/allowlist drift |
| New copy job/CLI/script | Purpose/owner/selector/target |
| New read replica | IAM/region/backups/revoke |
| Backup/PITR window change | Chain/restore and retention |
| New CDC consumer/topic | Before/after payload and delete propagation |
| New search/warehouse integration | New recipient/derived data |
| Test environment restore from prod | Protected transform and egress |
| DB role/grant change | Least privilege, export tests |
| New storage region/account | Data location/provider review |
| Key policy change | Backup/decrypt and crypto-erasure scope |
| New support/vendor export | Contract/recipient approval |
| Retention/hold policy change | Legacy copies and legal obligations |
| Data deletion request handling | Lineage and restore regression |
| Migration of DB engine/version | Physical/logical copy semantics |
| New AI/analytics use | Purpose and sensitive derived copy |

### 46.2. Pipeline sơ đồ

~~~mermaid
flowchart TD
    PR["Schema/config/copy job change"] --> I["Inventory and owner diff"]
    I --> P["Purpose, classification and field contract"]
    P --> S["Synthetic transform/SDK tests"]
    S --> F["Privacy + fidelity gates"]
    F --> A["IAM/tenant/region/egress checks"]
    A --> L["Retention, deletion, replay and restore"]
    L --> G{"Critical gates PASS?"}
    G -- "No/Unknown" --> X["Block/quarantine/review"]
    G -- "Yes" --> R["Controlled enablement"]
    R --> M["Monitor drift, review due and orphan copies"]
~~~

### 46.3. Readiness không chỉ là SQL migration pass

Một migration script chạy thành công có thể làm export job thêm sensitive column. CI cần review fieldsets và produced artifacts, không chỉ database schema correctness.

### 46.4. Positive functionality tests

Test migration/query/report legitimate có thể chạy với synthetic/test data; không nên ép luôn fail vì mọi copy đều rủi ro. Review yêu cầu **đúng dữ liệu và đúng đối tượng**, không cấm vận hành không phân biệt.

### 46.5. Runtime audit ngoài CI

Một DBA có thể tạo manual snapshot ngoài pipeline hoặc vendor thay internal retention. Runtime inventory/config drift và provider contract assurance bổ sung CI gate.

### 46.6. Không chạy content QA học thuật trong bước soạn

Bài này trình bày thiết kế và test examples; các vòng specialist content QA/refactor của dự án được thực hiện ở bước riêng theo quy trình, không thay việc đọc lại file kỹ thuật sau ghi.

## 47. Coverage, metrics và báo cáo cho data owner

### 47.1. Metrics hữu ích

| Metric | Câu hỏi |
|---|---|
| Known copies per data asset | Một source tạo bao nhiêu bản? |
| Unregistered snapshot/dump findings | Có copies ngoài inventory không? |
| Copy owner completeness | Bao nhiêu copy thiếu chủ? |
| Purpose approval coverage | Copies có approved purpose không? |
| Fieldset classification coverage | Có schema/field unknown không? |
| Synthetic-first adoption | Có tránh full raw test clone? |
| Raw secret findings | Có credentials/tokens vào test copies? |
| Copy size and subject scope | Blast radius theo subject/tenant? |
| Access grants overdue | Có broad/stale roles không? |
| External recipient copies | Dữ liệu ra third parties nào? |
| Region misconfiguration | Copy bị chuyển ngoài approved scope? |
| Expired-copy backlog | Quá hạn mà chưa cleanup? |
| Deletion propagation lag | Từ source restrict tới sink xử lý? |
| Unknown deletion outcomes | Adapter/provider nào chưa có chứng cứ? |
| Restore reconciliation results | Có hồi sinh data/role cũ? |
| CDC delete mismatch | Consumer nào không nhận DELETE? |
| Temp/orphan artifacts | Job thất bại để lại bao nhiêu copy? |
| Backup retention/hold exceptions | Các copy đang preserve vì căn cứ gì? |
| Privacy validation pass rate | Trên fixtures/categories nào? |
| Fidelity validation pass rate | Dataset còn đủ cho use case không? |
| Provider-attested coverage | Copies nội bộ provider có assurance gì? |
| Export audit events | Ai tải được bản sao ra ngoài? |

### 47.2. Mẫu số rõ ràng

“100% backups reviewed” chỉ có nghĩa khi định nghĩa tổng số backup sets/accounts/regions/types. “Không tìm thấy PII ở 10 files” không suy mọi DB copies, caches và provider backups đều sạch.

### 47.3. SLO theo nhiều mức

Có thể định nghĩa riêng:
- Thời gian từ copy request tới scoped approval.
- Thời gian phát hiện orphan copies.
- Khoảng trễ từ expiry tới query restriction.
- Khoảng trễ cleanup per-sink.
- Thời gian restore reconciliation.
- Thời gian xử lý UNKNOWN provider outcomes.

Không tổng hợp thành “dữ liệu đã xóa hoàn toàn” nếu chỉ có logical non-serving.

### 47.4. Safe evidence mẫu

~~~json
{
  "copyReference": "DEMO_COPY_A",
  "sourceAsset": "DEMO_ORDER_ASSET",
  "copyType": "SANITIZED_TEST_DATASET",
  "purposeReference": "SCHEMA_MIGRATION_TEST",
  "policyVersion": "DATABASE_COPY_REVIEW_V1",
  "approvedFieldSetRef": "TEST_ORDER_FIELDS_V2",
  "reviewOutcome": "APPROVED_SCOPED",
  "privacyValidation": "PASS_WITH_TEST_SCOPE",
  "fidelityValidation": "PASS_WITH_TEST_SCOPE",
  "checkedBoundaries": [
    "source_allowlist",
    "protected_transform",
    "isolated_test_db",
    "test_egress"
  ],
  "unverifiedCopies": ["external_offline_exports"],
  "rawRowPayloadIncluded": false
}
~~~

Values giả. Nếu còn unverified offline exports, kết quả này không phải chứng nhận toàn bộ copy lineage đã sạch.

### 47.5. Evidence bảo vệ data minimization

Một audit ticket về copy có thể ghi reference, counts, fieldset/transform versions, role test outcomes mà không chứa raw SQL dump. Review logs cũng có retention/permissions riêng.

## 48. Runbook: review trước khi tạo database copy

### 48.1. Bước 1 — xác định use case

Ghi requestRef, requester, owner, source asset và use case cụ thể. Hỏi “điều gì sẽ không làm được nếu không có bản sao?”, không chấp nhận mô tả chỉ là “test nhanh” hay “tạm phục vụ analytics”.

### 48.2. Bước 2 — so alternatives

Xem có thể dùng synthetic relational graph, aggregate view, minimal projection, isolated query hoặc scoped sanitized dataset không. Ghi vì sao chọn/loại từng phương án; tránh full clone nếu không cần.

### 48.3. Bước 3 — lập data map

Xác định database/schema/tables/columns/tenants, blob/free-text, snapshot point, log/WAL/CDC, backups và downstream copies. Phân loại sensitivity/lineage, metadata và possible re-identification.

### 48.4. Bước 4 — review destination

Kiểm environment/account/region/provider, IAM/decrypt/export grants, network egress, credentials, log capture, snapshots tự động, backup/versioning, real notification/payment integrations và các recipients.

### 48.5. Bước 5 — đặt retention/hold

Định nghĩa trigger/end event, review_due, owner, deletion adapter, provider residual rules và valid hold conditions. Một copy thiếu expiry/owner không nên mở tự do “chờ xác định sau”.

### 48.6. Bước 6 — duyệt và thực thi

Dùng signed/traceable approval theo scope. Copy controller chỉ nhận trusted actor/resource bindings, ghi jobRef, transform trong protected boundary, kiểm schema drift và cấp access sau validation.

### 48.7. Bước 7 — test privacy và fidelity

Chạy field/record/tenant allowlist checks, synthetic marker scanning theo format, FK/business invariants, effective IAM, network egress/credentials, log sink activation và export restrictions.

### 48.8. Bước 8 — mở sử dụng có giới hạn

Chỉ định approved roles, time window, purpose, query/export permissions và monitoring. Không tự chuyển QUARANTINED sang ACTIVE vì operator muốn tiến độ.

### 48.9. Bước 9 — ghi evidence tối thiểu

~~~text
Decision: APPROVED_SCOPED
Source: DEMO_ORDER_DB_V7
Copy: DEMO_COPY_A
Purpose: SCHEMA_MIGRATION_TEST
Actor: APPROVED_QA_GROUP
Fieldset: APPROVED_ORDER_TEST_FIELDS_V2
Transform: TEST_SANITIZE_V3
Target: ISOLATED_QA
Review_due: from approved lifecycle registry
Privacy tests: PASS within named scope
Fidelity tests: PASS within named scope
Known gaps: OFFLINE_EXPORTS_UNVERIFIED
~~~

Các values là synthetic references; deadline thật do policy engine quyết định.

### 48.10. Bước 10 — lập điều kiện dừng

Khi job hoàn tất, purpose thay đổi, owner mất hiệu lực hoặc phát hiện leak, restrict/hủy copy theo policy. Không chờ annual review nếu breach xảy ra ngay.

## 49. Runbook: review định kỳ và kết thúc vòng đời

### 49.1. Khi copy còn ACTIVE

1. Xác minh owner/approval chưa hết hạn.
2. Kiểm soát source schema và classification thay đổi.
3. Rà actual source/destination data scope.
4. So sánh effective IAM, network, key policies.
5. Xem logs, snapshots, exports, CDC consumers mới.
6. Kiểm retention, review_due và hold.
7. Xác định có downstream derived copies khác.
8. Kiểm raw/secret drift với synthetic/safe evidence.
9. Gia hạn có chủ, giảm scope hoặc restrict.
10. Ghi quyết định/version và conditions.

### 49.2. Khi mục đích kết thúc

1. Chặn scheduled creation/CDC/replay job có thể sinh copies mới.
2. Disable unnecessary exports/downloads, revoke temporary roles/links.
3. Xóa/restrict active target theo approved deletion request.
4. Dọn temporary transform files, CI artifacts và cache/search/index.
5. Đối soát backups, PITR/WAL và provider retention.
6. Preserve evidence có case-scoped hold nếu được duyệt.
7. Thu hồi test keys, service accounts, network grants.
8. Xác minh read paths và per-target outcomes.
9. Ghi UNKNOWN/PARTIAL cho nơi chưa có chứng cứ.
10. Đóng copy state chỉ với mức evidence đúng.

### 49.3. Khi operator không thể xóa granular backup

Không thử phá backup chain không có authorization. Ghi backend capability, backup retention policy, ordinary serving restriction, restore reconciliation và hạn review. Nếu residual không đáp ứng business/legal requirements, escalated design change.

### 49.4. Khi orphan copy được phát hiện

Một clone hoặc SQL dump không có owner cần được hạn chế truy cập và xét data category trước. Ghi assetRef, vị trí, creation evidence, user/recipients, lý do tồn tại và cleanup authority. Đừng đọc/download raw để “xem có gì” khi metadata đủ để đánh giá nguy cơ.

### 49.5. Khi chuyển giao owner

Một người nghỉ việc không làm copy tự trở nên hợp lệ vô hạn. Thay owner bằng approval mới, review purposes, grants, retention và dữ liệu đang phục vụ.

### 49.6. Khi thay DB engine/provider

Kiểm lại snapshot semantics, logical dump options, key coverage, backups, PITR logs, data residency, default audit logs và deletion guarantees theo product/version mới. Không mang assumptions cũ nguyên vẹn sang backend mới.

## 50. Incident response: phát hiện database copy không được phép

### 50.1. Những tín hiệu cần điều tra

- Full production dump trong developer downloads/shared drive.
- Snapshot/backup có public hoặc cross-account grant ngoài scope.
- Staging DB chứa customer emails/payment secrets thật.
- CDC/Kafka topic xuất raw secret field mới.
- Warehouse query lộ rows của tenant khác.
- BI export chứa hidden columns hoặc data ngoài quyền.
- AI/RAG index giữ deleted customer record.
- Slow query logs hiển thị raw bind values.
- Provider support ticket chứa raw database snapshot.
- Old DR restore làm data/role đã thu hồi sống lại.
- Unknown long-lived clone thiếu owner/retention.

### 50.2. Containment an toàn

1. Xác định **copy type, nguồn, destination, scope, data classification, actors/recipients và thời gian**.
2. Chặn read/export/egress không được phép; thu hồi public links và temporary grants.
3. Tạm ngừng jobs có thể tiếp tục tạo cùng bản sao, theo authority/availability constraints.
4. Nếu secrets/tokens bị lộ, đánh giá revoke/rotate và usage history.
5. Bảo toàn minimum incident evidence đúng scope, không nhân thêm raw dump vào tickets.
6. Kiểm downstream copies: snapshots, index, cache, warehouse, logs, DR, CI, provider/vendor.
7. Xác định ai có thể đã truy cập/tải; không suy không có leak chỉ vì hiện tại object private.
8. Đánh giá các nghĩa vụ xử lý/thông báo theo policy và điều kiện pháp lý/contract thực.
9. Cleanup/restrict và khắc phục controls gốc; đối soát restore/replay.
10. Viết regression tests và báo confirmed, suspected, prevented, unknown outcomes.

### 50.3. Không chỉ xóa file phát hiện ban đầu

Một SQL dump được upload public có thể đã được tải xuống hoặc copy sang search/cache/backups. Xóa cloud object không thể thu hồi chắc chắn external downloads; cần recipient/risk investigation.

### 50.4. Không tự tạo forensic copies quá rộng

Investigation cần chain of custody/approved case scope và access separation. Nếu có legal hold, không tự phá evidence; đồng thời không cho mọi developer đọc raw vì incident đang diễn ra.

### 50.5. Root cause review

Kiểm:
- Application auto-serialization/SELECT *.
- Missing tenant filters/RLS bypass.
- Shared credentials/overbroad IAM.
- Broken pre-copy approval gate.
- Masking sau untrusted boundary.
- Default public/cloud snapshot share.
- Failed retention/deletion jobs.
- CDC schema drift và DLQ.
- Restore without current restrictions.

### 50.6. Evidence sau sự cố

~~~text
incident_reference
affected_copy_references
data_categories
source_to_recipient_map
confirmed_access_or_export
blocked_attempts
time_range
containment_actions
credential_rotation_reference
deletion_and_restore_outcomes
provider_attestations_if_any
unverified_copies
owner_and_follow_up_review
~~~

Không đưa raw customer rows hoặc active tokens vào báo cáo.

## 51. Case study: Order Platform migration và database copy review

### 51.1. Bối cảnh

Một Order Platform đa tenant sử dụng PostgreSQL-like primary DB, read replica, WAL/PITR, managed backups, CDC → message broker, Redis, Elasticsearch-like search, analytics warehouse, Support SaaS và Spring Boot services.

Team cần kiểm tra migration từ schema v2 sang v3; DBA đề xuất “restore full production DB vào staging, chạy migration, xóa khi xong”.

### 51.2. Dữ liệu sản xuất

~~~text
orders:
  order_reference, tenant_reference, customer_reference,
  order_status, product_group, placed_at, payment_reference

customers:
  customer_reference, email, phone, shipping_address

payments:
  payment_reference, payment_status, provider_token

support_tickets:
  ticket_reference, customer_reference, free_text_notes,
  attachments

audit_events:
  actor_reference, action, resource_reference, occurred_at
~~~

Dữ liệu có các trường mang thông tin cá nhân, secrets và free text. Danh sách này là synthetic schema minh họa, không phải actual production dataset.

### 51.3. Rủi ro của đề xuất full restore

- Toàn tenants và contact được chuyển sang môi trường ít quyền hơn.
- Snapshot có thể chứa active provider tokens và password hashes.
- Staging app có thể gọi mail/payment/webhooks thật.
- AWS/cloud storage/test backups có thể tự tạo new raw copies.
- CDC connector có thể đẩy events sang BI/search ngoài scope.
- Query logs/CI report chứa raw values khi migration fail.
- Old deleted data trong PITR snapshots có thể xuất hiện.
- Mỗi developer có direct SQL read thay vì approved test projection.
- Project xong nhưng staging clone không có cleanup owner.
- Vendor support upload dump có thể là onward disclosure.

### 51.4. Purpose decomposition

| Test requirement | Dữ liệu thực cần? | Approach |
|---|---|---|
| Validate v2→v3 DDL | Schema and constraints | Synthetic DB with matching schema |
| FK migration | Relationships/null/duplicates | Generated relational graph |
| Index/performance | Cardinality, skew, query distribution | Generated scale benchmark |
| State transitions | Status enums + edge cases | Synthetic orders |
| Unexpected real anomaly | Specific case pattern | Approved sanitized minimal subset |
| Recovery test | Snapshot chain and restore | Synthetic or approved isolated recovery |
| BI compatibility | Aggregated dimensions | Curated generated/approved aggregates |

### 51.5. Thiết kế copy được phê duyệt

~~~mermaid
flowchart TD
    Q["Approved migration test purpose"] --> A["Necessity and schema classification"]
    A --> B["Synthetic relational data generator"]
    A --> C["Minimal protected production-derived case if needed"]
    C --> T["Trusted source-side sanitization"]
    B --> P["Privacy and fidelity gates"]
    T --> P
    P --> D["Isolated staging database"]
    D --> E["Test-only IAM, keys, no production egress"]
    E --> F["Migration and performance tests"]
    F --> G["Artifact and copy inventory"]
    G --> H["Expiry, teardown, backups and restore review"]
~~~

### 51.6. Mapping và FK

Nếu cần một sanitized case subset, transform orders.customer_reference và customers.customer_reference thành dataset-scoped IDs, mapping giữ tại trusted zone. Kiểm FK, uniqueness, nulls và business status consistency.

### 51.7. Không giữ secrets

Payment provider_token, session credentials và production integration configuration bị omit/reprovision test-only. Không giữ credential chỉ vì migration tool cần đủ schema; dùng synthetic placeholders không khả dụng để gọi dịch vụ thật.

### 51.8. Field review và source schema drift

Migration v3 thêm trường customer_tax_id. Nếu copy pipeline dùng SELECT * thì field mới bị auto-transfer. Gate phải phát hiện cột chưa phân loại/allowlist, không import until review.

### 51.9. Test egress

Fake email/payment/webhook sinks nhận synthetic messages; thử đi tới production endpoint trong network test phải bị chặn. Kiểm credential identity và DNS/proxy rules, không chỉ đọc biến môi trường STAGING=true.

### 51.10. Test backup/restore

Dùng synthetic snapshot T1, xóa/restrict user A tại T2, restore T1 tại test zone, apply deletion ledger/current IAM trước phục vụ. Verify user A không lộ nhưng user B hợp lệ vẫn query được.

### 51.11. Copy registry decision

~~~yaml
copy_reference: DEMO_MIGRATION_COPY_A
purpose_reference: POSTGRES_SCHEMA_V2_TO_V3_TEST
data_source_type: SYNTHETIC_FIRST
exception_scope: MINIMAL_SANITIZED_SAMPLE_ONLY
source_schema_version: V2
target_schema_version: V3
destination: ISOLATED_STAGING
allowed_fields_ref: MIGRATION_FIELDS_V3
transform_policy_version: MIGRATION_SANITIZER_V2
copy_owner: QA_DATABASE_OWNER
review_outcome: APPROVED_WITH_CONDITIONS
security_requirements:
  - TEST_ONLY_CREDENTIALS
  - NO_PRODUCTION_NETWORK_EGRESS
  - FIELD_ALLOWLIST
  - TENANT_SCOPE_ENFORCEMENT
  - PRIVACY_AND_FIDELITY_GATES
lifecycle:
  expiry_policy_ref: MIGRATION_TEST_RETENTION_V1
  restore_reconciliation: REQUIRED
  downstream_inventory: REQUIRED
unverified_targets:
  - OFFLINE_DEVELOPER_EXPORTS
~~~

Synthetic policy decision minh họa; không phải giấy phép thực tế.

### 51.12. Evidence để nghiệm thu

- Approved necessity và source fieldset.
- No forbidden fields in approved test payload.
- FK/DDL/query performance tests pass.
- Wrong-tenant query denied.
- Fake sinks active và production endpoints blocked.
- Logs/CI artifacts không chứa synthetic raw canary.
- No unauthorized backup or external exports.
- Cleanup per target được ghi và residual backup state rõ.
- Restore không hồi sinh restricted synthetic record.

### 51.13. Kết quả quyết định

Full raw production restore không còn là default. Chỉ khi synthetic và sanitized subset không đáp ứng reasoned purpose, tổ chức mới cân nhắc exception với protected enclave và approval đúng thẩm quyền. “Cần giống production” không tự đủ.

## 52. Sai lầm thường gặp khi review database copies

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ kiểm database primary | Không thấy backup/ETL/CDC/export | Full copy inventory |
| Snapshot tên TEST nên không nhạy cảm | Copy raw production | Content classification |
| Backup mã hóa nên đủ an toàn | Plaintext khi restore/query | IAM và purpose controls |
| RLS ở source bảo vệ mọi dump | Physical copy bypass | Destination gate |
| Read-only replica không thể leak | SELECT/export toàn dữ liệu | Row/field/egress restriction |
| Full clone cho unit test | Blast radius lớn | Synthetic-first |
| Mask trên UI nhưng raw dump tồn tại | Sensitive copy vẫn còn | Transform before egress |
| Chỉ xóa email để “anonymize” | Quasi-ID còn | Re-identification review |
| Hash email không khóa là an toàn | Dictionary/linkage | Scoped pseudonym policy |
| Stable mappings across all datasets | Correlation ngoài purpose | Dataset/purpose namespaces |
| Copy giữ FK nên privacy PASS | Có thể chứa real IDs | Separate privacy gate |
| Scan PII sạch nên migration PASS | FK/business invariants hỏng | Fidelity gate |
| SELECT * tự theo schema | Field creep | Explicit allowlist |
| CDC tự sync DELETE chắc chắn | Consumer/DLQ có thể lỗi | Propagation tests |
| Replay events không cần policy | Deleted data hồi sinh | Current restriction check |
| SQL DELETE nghĩa byte bị xóa | WAL/backups/pages còn | Backend-aware lifecycle |
| Drop staging DB là mọi copy biến mất | Snapshot/CI/logs còn | Downstream cleanup |
| Backup retention = record retention | Different horizons | Copy-specific policy |
| Restore old snapshot rồi mới khóa access | Window lộ dữ liệu | Isolated restore gate |
| Giữ legal hold toàn tenant vì một case | Over-retention | Scoped preservation |
| Operator vừa yêu cầu vừa approve | Conflict of duties | Separation of duties |
| Admin role tự có READ_ALL | Insider/privilege risk | Role/action scoping |
| Không ghi owner cho temp copy | Orphans | Registry/owner policy |
| Review_due có nghĩa tự dọn | TTL không chạy | Real lifecycle worker |
| Deletion API timeout nghĩa hoàn tất | False report | UNKNOWN, verify/retry |
| Vendor ACK là physical erase | Unsupported evidence | Outcome levels |
| Không thấy record từ API = global deletion | Other sinks remain | Scope-specific evidence |
| CI logs để debug giữ raw rows | Secondary PII copy | Safe diagnostics |
| Test dùng active production token | Credential incident | Synthetic fake marker |
| Test log sink tắt vẫn PASS | False confidence | Activation heartbeat |
| Copy chỉ vài rows nên không lo | Rare identity exposure | Sensitivity review |
| BI aggregate luôn public | Inference | Disclosure assessment |
| AI embedding chắc chắn anonymous | Membership/linkability | Derived classification |
| Dev có laptop encryption là đủ | Exports/backups/access còn | Controlled workspace |
| Chỉ hỏi vendor về backup policy chung | Sai service/feature scope | Service-specific assurance |
| Change schema không review copies cũ | Legacy exposure | Backward review |
| Xóa field nhưng để ID mapping | Re-identification | Mapping lifecycle |
| Stop CDC sau cleanup nhưng queued events còn | Late replay | Drain/cancel/check downstream |
| Incident ticket chứa full dump | Tạo copy mới | Safe minimal evidence |

## 53. Bài tập thực hành: rà soát hệ sinh thái database copies

**Bài toán:** Một tổ chức có Orders DB, Customers DB, payment data, managed snapshots, read replicas, PITR/WAL, Kafka CDC, warehouse, search, AI support và CI staging. Hệ thống đang chuẩn bị migration và một số users đã yêu cầu xóa dữ liệu.

### 53.1. Nhiệm vụ

1. Lập danh sách mọi database copy types và môi trường/recipient.
2. Vẽ copy graph source → replica/backup/CDC/ETL/CI/AI.
3. Xác định owners, approvals, business purposes, data classifications.
4. Tạo necessity matrix, chứng minh khi nào synthetic là đủ.
5. Thiết kế trường hợp approved production-derived subset nếu phải dùng.
6. Đặt field/tenant/record allowlists và schema drift gate.
7. Đề xuất cách giữ FK sau pseudonymization mà không copy mapping.
8. Xác định sensitive fields trong JSON, free text, attachments và logs.
9. Rà DB/storage/cloud IAM, encryption, KMS và external egress.
10. Phân biệt row DELETE với WAL/backup/media-level erasure.
11. Thiết kế backup/PITR retention và valid legal hold handling.
12. Định nghĩa quyền approved RESTORE và isolated restore workflow.
13. Thêm deletion ledger/tombstone để ngăn CDC replay hồi sinh record.
14. Thiết kế negative wrong-tenant/field/egress tests.
15. Thiết kế positive FK/migration/DR tests.
16. Tạo copy registry YAML/SQL có owner, state, evidence.
17. Lập policy review triggers cho schema, purpose, region và provider.
18. Viết incident runbook nếu public snapshot có secrets.
19. Báo cáo residual copies và unknown evidence trung thực.
20. Nêu cách đóng copy sau khi migration hoàn thành.

### 53.2. Đề xuất lời giải tóm tắt

~~~text
Purpose: V2-to-V3 schema migration verification
Preferred copy: synthetic relational graph
Exception: protected, approved, scoped and sanitized subset only
Source: authoritative orders data asset/version
Fields: minimal IDs/status/category after controlled remap
Tenant scope: verified required tenants only
Transform: source-side allowlist, deterministic dataset-scoped IDs
Target: isolated staging with test-only identities and no prod egress
Validation: privacy scans + FK/migration/business fidelity
Lineage: staging, object artifacts, logs, snapshots, CI, warehouse
Retention: approved end-of-test trigger, hold exceptions, no auto-reset
Deletion: per-sink cleanup, residual backup disclosure, safe evidence
Restore: reconcile current deletion and IAM before serving
Review: data owner + DB/security owner, drift/change triggers
~~~

### 53.3. Tiêu chí nghiệm thu

- Không có full production clone theo mặc định.
- Copy có source lineage, owner, purpose và expiry review.
- Dữ liệu field/tenant/recipient được tối thiểu hóa.
- No raw production secrets tại staging/CI.
- Privacy và fidelity tests độc lập được xác định.
- IAM/egress và provider controls được kiểm đúng scope.
- Legal hold/backup dependencies không bị phá bởi deletion tùy tiện.
- Replay/restore không hồi sinh records/roles bị thu hồi.
- Evidence chỉ khẳng định những sink/level thực được kiểm.
- Có runbook handling orphan/unknown copies.

## 54. Checklist thực thi Database copy review

- [ ] Database copy request có owner, purpose và justification rõ.
- [ ] Ưu tiên synthetic, projection hoặc aggregate trước full raw copy.
- [ ] Data inventory bao phủ databases, columns, rows, tenants và categories.
- [ ] Đã kiểm replicas, read replicas, full/incremental backups và PITR/WAL.
- [ ] Đã kiểm snapshots, volumes, logical dumps và clone instances.
- [ ] Đã kiểm CDC, broker, DLQ, ETL temp, warehouse, BI exports.
- [ ] Đã kiểm cache, search indexes, AI/RAG/feature-store derivatives.
- [ ] Đã kiểm logs, SQL query traces, diagnostics và support artifacts.
- [ ] Đã kiểm developer downloads, CI workspaces và external providers.
- [ ] Mỗi copy node có source/version, destination, purpose và owner.
- [ ] Data classification/field labels được gắn và có provenance.
- [ ] Unknown/new schema fields bị reject hoặc review trước copy.
- [ ] Field/record/tenant allowlist rõ, không SELECT * mặc định.
- [ ] Free-text/JSON/BLOB/files được review theo format.
- [ ] Secrets/credentials/token không vào test/analytics copy ngoài policy.
- [ ] Source-side transformation diễn ra trước untrusted destination.
- [ ] Dataset-scoped ID mapping ở protected zone, không export chung.
- [ ] Pseudonymization không tự coi anonymous.
- [ ] Có re-identification risk review cho quasi-identifiers/rare events.
- [ ] Có privacy validation và fidelity validation độc lập.
- [ ] FK, uniqueness, status distribution và expected edge cases được kiểm.
- [ ] Backup keys, encryption, KMS grants và decrypt rights được kiểm.
- [ ] Database/storage/CI IAM có least-privilege và separation of duties.
- [ ] Read-only account không được xem/export raw vượt purpose.
- [ ] RLS có tests, nhưng không coi RLS source bảo vệ physical snapshot.
- [ ] Wrong-tenant/role tests bao phủ DB, BI và export boundaries.
- [ ] Test credentials được cấp riêng; không reuse production secrets.
- [ ] Staging/test có network egress denial và fake message sinks.
- [ ] Snapshot share/cross-account/cross-region được review.
- [ ] Provider-managed backup semantics và limitations được ghi rõ.
- [ ] Retention policy anchor/triggers có owner và version.
- [ ] Scheduled/failed jobs, orphan temp files và retry queues có cleanup.
- [ ] Legal hold có authority, case scope, review và release.
- [ ] Retention được re-evaluate khi purpose/hold/schema thay đổi.
- [ ] DELETION không được suy từ một UI/API response duy nhất.
- [ ] Per-target deletion outcomes tách REQUESTED/ACK/OBSERVED/UNKNOWN.
- [ ] Backup physical erasure không được tuyên bố nếu thiếu evidence.
- [ ] Deletion/restriction propagates tới CDC/index/cache/warehouse/AI.
- [ ] Restore áp current deletion/role/key state trước serving.
- [ ] Snapshot/CDC replay không reset retention hoặc hồi sinh record.
- [ ] Review due/expired copies được giám sát và xử lý.
- [ ] Orphan/unknown copy được ghi rõ để owner triage.
- [ ] Copy-review evidence không đính raw database rows/credentials.
- [ ] Known-safe test activation trước negative-marker assertions.
- [ ] Positive tests xác minh workload hợp lệ vẫn chạy.
- [ ] CI trigger trên schema, backup, IAM, provider và purpose changes.
- [ ] Metrics có denominators và coverage theo copy types/environments.
- [ ] Incident response cho exposed snapshot/dump và secret rotation.
- [ ] Có offboarding/teardown sau khi mục đích kết thúc.
- [ ] Không đánh đồng review approved với compliance/physical deletion.
- [ ] Các gaps không quan sát được phải nêu ATTESTED/UNVERIFIED.

## 55. Tổng kết

**Database copy review** là một quy trình data governance và security liên tục nhằm kiểm soát **mọi phiên bản và đường dẫn sao chép** từ một database: read replica, backup/PITR/WAL, snapshot, logical dump, test clone, CDC, warehouse, search, cache, AI, diagnostic logs và external exports.

Những điều quan trọng nhất:

1. **Review trước khi copy:** Có purpose, owner, scope, classification, destination, retention và phương pháp xác minh.
2. **Giảm dữ liệu ở nguồn:** Dùng synthetic/approved projections trước full production clone; secrets và fields không cần phải được omit.
3. **Đừng đánh đồng các copy types:** Replica, WAL archive, backup snapshot, CDC event và downloaded CSV có lifecycle khác nhau.
4. **Quyền tạo khác quyền sử dụng:** COPY/RESTORE/QUERY/EXPORT/DELETE/HOLD cần scope và role riêng; read-only không có nghĩa private.
5. **Nhãn đi theo dữ liệu:** A sanitized subset vẫn có thể linkable; không tự gọi hashed/pseudonymized/aggregate dataset anonymous.
6. **Kiểm tra privacy và fidelity song song:** Database migration cần FK/business behavior, đồng thời không được vượt field/tenant/recipient boundary.
7. **Retention có anchor và enforcement:** Đặt deadline, review triggers, cleanup controller, backup exceptions và state theo kết quả thực.
8. **Hold là preserved evidence, không là READ_ALL:** Giữ đúng scope và reevaluate khi release.
9. **Restore là một lần xử lý mới:** Cần áp current deletion, IAM, key và downstream reconciliation trước khi phục vụ snapshot cũ.
10. **Evidence đúng mức:** Deletion API ACK, logical non-serving và physical erase không phải cùng một kết quả; phải nêu verified targets và unverified copies.

**Ghi nhớ:** Trước mỗi bản database copy, hãy hỏi **“có thật cần sao chép không, có thể dùng bản nhỏ/giả hơn không, bản sao mang nhãn dữ liệu và quyền nào, đang tạo thêm copies ở đâu, ai chịu trách nhiệm cleanup và khi restore có hồi sinh điều gì đã bị thu hồi không?”**. Review chỉ có giá trị khi chuyển thành **control tại nguồn, quyền truy cập đúng, copy registry, retention/deletion adapters, test kết quả và evidence có phạm vi**, chứ không phải chỉ lưu một phiếu phê duyệt.
