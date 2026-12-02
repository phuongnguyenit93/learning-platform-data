# Data minimization during migration

## 1. Data minimization during migration là gì?

**Data minimization during migration** là việc bảo đảm chỉ những **dữ liệu, trường, bản ghi, phiên bản, khoảng thời gian, bản sao và quyền sử dụng thật sự cần thiết cho mục đích chuyển đổi đã được phê duyệt** mới đi từ hệ thống nguồn sang môi trường đích; dữ liệu không còn cần thiết phải được **loại khỏi luồng chuyển, tổng hợp, thay thế, ẩn danh phù hợp hoặc xử lý vòng đời** theo thẩm quyền.

Chương **Migration** trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** tập trung vào chuyển đổi hệ thống mà vẫn giữ nguyên tắc **kiểm kê, phân loại, gắn nhãn nhạy cảm, xác định mục đích và giới hạn chia sẻ, masking, retention, deletion, bảo vệ logs, bản sao và dữ liệu kiểm thử** trong suốt vòng đời. Chủ đề không chỉ là cách tiết kiệm dung lượng khi copy database. Đó là bài toán **mục đích, quyền, chuyển giao, tính đúng, khả năng phục hồi và xác minh**.

Ví dụ: khi chuyển CRM cũ sang nền tảng cloud, doanh nghiệp có thể chỉ cần **khách hàng còn hoạt động, trạng thái hợp đồng, contact đã xác minh và bằng chứng cần bảo tồn theo lịch**. Việc chuyển nguyên những bảng cũ chứa bản scan danh tính, mật khẩu lỗi thời, ghi chú nội bộ, CSV xuất tạm và log payload nhiều năm sẽ làm tăng **attack surface, storage cost, số processor tiếp cận và trách nhiệm xử lý dữ liệu** mà không phục vụ mục tiêu vận hành.

**Nguyên tắc:** migration không mặc nhiên tạo một mục đích xử lý mới cho tất cả dữ liệu đang tồn tại. **Khả năng copy về mặt kỹ thuật khác với quyền và nhu cầu cần copy.** Tài liệu này dùng ví dụ kiến trúc và quy trình để thiết kế kiểm soát; thời hạn và nghĩa vụ thực tế phải được Data Owner, Records/Legal/Privacy xác định theo record class, hợp đồng và luật áp dụng.

### Kết quả học tập

Sau bài, người học có thể:

1. Tách **migration scope** khỏi toàn bộ hệ thống nguồn và xác định **minimum viable data set** theo mục tiêu cụ thể.
2. Lập **source-to-target inventory**, lineage và classification cho các bản sao trung gian, CDC, archive, logs, backups.
3. Thiết kế **field/row/record-class allowlist**, phân biệt dữ liệu cần phục vụ, cần bảo tồn, không đủ thẩm quyền và không rõ nguồn gốc.
4. Bảo toàn **referential integrity, business semantics, auditability và dữ liệu cần giữ hợp lệ** mà không chuyển dữ liệu quá mức.
5. Đặt **masking, tokenization, redaction, pseudonymization, transformation, aggregation và omission** tại đúng trust boundary.
6. Xử lý **change data capture, dual-write, cutover, rollback, data subject requests, legal holds và restore** an toàn.
7. Tránh việc **staging/ETL/logs/CI, đối tác, cloud provider, AI tools** vô tình giữ thêm bản sao raw.
8. Xây **policy-as-code, SQL mẫu, pseudocode, state machine, runbook, kiểm thử và KPI** có thể xác minh.
9. Đánh giá migration thành công dựa cả **business correctness lẫn data minimization/retention/copy disposition**.
10. Báo cáo trung thực những gì **VERIFIED_IN_SCOPE, PRESERVED_AUTHORIZED, PENDING và UNKNOWN**.

## 2. Vì sao migration làm rủi ro dữ liệu tăng?

Migration thường diễn ra qua nhiều đợt chạy thử, snapshot và thay đổi schema. Nếu mặc định copy everything, **một bản dữ liệu nhạy cảm có thể sinh thêm nhiều bản sao**.

| Bước | Nơi có thể tạo thêm dữ liệu | Rủi ro điển hình |
| --- | --- | --- |
| Source profiling | SQL extracts, analyst notebooks | Copy full rows để đếm/schema |
| Initial snapshot | Database dump/object export | Lấy cả dữ liệu hết mục đích |
| Transform | ETL staging/temp tables | Giữ raw input và transformed output |
| Validation | CSV diffs, screenshots, logs | Leak sample records/secret |
| Load | Target tables, replicas, search | Field ít dùng vẫn được phục hồi |
| Change sync | CDC log/queue/DLQ, retry | Before/after full record image |
| Cutover | Dual-read, cache, shadow index | Hai hệ có thể phục vụ dữ liệu khác nhau |
| Rollback | Old DB reactivated, reverse sync | Hồi sinh dữ liệu đã xóa hoặc hạn quyền |
| Backup/DR | Snapshots ở nguồn/đích | Lịch giữ khác nhau |
| Vendor/support | Cloud, consultant, ticket | New recipient, processor và downloads |
| Performance tests | Dataset cloned to test | Raw production PII tới môi trường yếu |

### 2.1. “Chỉ migrate một lần” thường không đúng

Một kế hoạch có thể có **dry run, failed run, corrected run, partial retry, pre-cutover snapshot, post-cutover rollback candidate**. Mỗi lần chạy tạo output khác. Cần **run-scoped copy registry**, idempotency, clear ownership và disposal verification.

### 2.2. Nguy cơ không chỉ là dữ liệu bị lộ

Dữ liệu quá mức còn làm **hệ thống đích giữ quá hạn, process sai mục đích, khôi phục old permissions, trả kết quả không chính xác do duplicate historical states**, gây chi phí xóa sau khi đã distributed.

### 2.3. Giảm dữ liệu không phải xóa tùy tiện

Không được loại một invoice/dispute evidence còn thuộc **retention obligation hoặc legal hold hợp lệ** chỉ vì product team không dùng trong app mới. Có thể giữ ở **restricted archive riêng** thay vì phục vụ toàn bộ trong transactional target.

## 3. Ranh giới và loại migration

Cần xác định **chuyển cái gì, cho ai, phục vụ mục đích nào, trong thời gian nào, và có thể quay lui tới đâu**.

| Migration type | Ví dụ | Kiểm soát nổi bật |
| --- | --- | --- |
| Rehost | VM/database chuyển cloud | Copies, regions, IAM, logs/backups |
| Replatform | RDBMS managed service | Schema/type conversion và SQL dumps |
| Redesign | Monolith sang microservices | Domain boundary và field projection |
| SaaS adoption | CRM sang vendor SaaS | Processor contract, minimum fields |
| Data lake migration | Warehouse/lakehouse | Raw/history partitions, anonymization |
| API/event version migration | Event v1 → v2 | Payload minimization, CDC/upcasters |
| Merger/consolidation | Hai customer catalogs | Identity resolution/duplicates |
| Archive modernization | Historical records sang cold tier | Purpose/retention/hold segmentation |
| AI/RAG corpus migration | Search knowledge index mới | Sensitive chunks, embeddings, lineage |
| Tenant/location move | Region hoặc ownership thay đổi | Access, residency, cross-boundary transfer |

### 3.1. Ranh giới nghiệp vụ

Một chuyển đổi **service giao hàng** không tự cho phép chuyển các ghi chú hỗ trợ liên quan sức khỏe hoặc profile marketing history. Migration contract phải có **data classes và user journeys cụ thể**; không dùng “toàn bộ customers” như một yêu cầu không thể phân giải.

### 3.2. Ranh giới thời gian

Migration có thể cần **active last 24 months** theo business decision trong một trường hợp minh họa, nhưng không thể tự giả định quy tắc ấy là retention hợp lệ. Chọn **trusted anchor như case closure, contract state, invoice status, event time** theo policy, không dùng đơn giản ngày file được tạo hay modified.

### 3.3. Ranh giới kỹ thuật

Source transaction DB, change log, object store, search index và backup không phải cùng một asset. Cần bản đồ **source-of-truth vs derived/copy** để tránh migrate duplicate dữ liệu như các nguồn độc lập.

## 4. Xác định mục tiêu tối thiểu trước khi chạm dữ liệu

Điểm khởi đầu phải là **approved business outcomes**, không phải câu lệnh dump database.

### 4.1. Ví dụ bản mô tả mục đích

Một hệ thống đăng ký khóa học mới cần:
- Xác nhận người học và quyền truy cập khóa học còn hiệu lực.
- Hiển thị enrollment status và tiến độ cần thiết.
- Tiếp tục subscription/entitlement đang có.
- Truy xuất hóa đơn hợp lệ khi có yêu cầu.
- Hỗ trợ support cases đang hoạt động với đúng quyền.
- Bảo tồn evidence thuộc hold ngoài service phục vụ thông thường.

Nó **không cần mặc định** copy mọi transcript chat, raw ID images, marketing clickstream, expired reset tokens, old debugging payload hoặc ETL scratch files.

### 4.2. Câu hỏi quyết định

Với mỗi dữ liệu:
1. **Task cụ thể nào** sẽ thất bại nếu thiếu field/record này?
2. **Ai là người dùng**, quyền và purpose đã duyệt đến đâu?
3. **Nguồn có đáng tin** và record còn đúng/hợp lệ không?
4. **Hệ thống đích có cần raw** hay chỉ cần status/ref/aggregate?
5. Có **obligation, hold hoặc data subject right** thay đổi việc xử lý không?
6. Cần **copy hiện hành hay archive/evidence riêng**?
7. Copy có phải **chuyển cho processor/region mới** không?
8. Làm sao chứng minh **đã không chuyển thông tin ngoài scope**?

### 4.3. Nguyên tắc thiết kế

**Deny by default for transfer**, allowlist theo record class và field. Một owner có thể phê duyệt **archival preservation** nhưng không phê duyệt **normal serving**. Không dùng nút allow all fields để chữa lỗi mapping.

## 5. Data inventory và lineage của toàn bộ đợt migration

Nếu không biết dữ liệu ở đâu, không thể chứng minh đã tối thiểu hóa. Tạo **inventory theo asset/copy**, owner và source version trước extract.

### 5.1. Các trường registry tối thiểu

| Thuộc tính | Công dụng |
| --- | --- |
| Safe source asset ref | Định danh nguồn không chứa raw customer ID |
| Record class | Customer, invoice, support ticket, session, event |
| Category/effective label | Contact, ID document, secrets, health, confidential |
| Purpose/approved consumer | Tại sao app đích cần data |
| Source owner/steward | Ai chịu trách nhiệm chất lượng và quyết định |
| System/region/tenant | Nơi xử lý và ranh giới |
| Trusted lifecycle state | ACTIVE, CLOSED, DELETED, HELD, UNKNOWN |
| Retention rule and anchor | Điều kiện đủ để preserve/expire |
| Source/version/hash provenance | Tránh nhầm bản ghi khi sync |
| Target field mapping | Allowlist, transform và nơi đích |
| External recipient ref | Vendor, SaaS, contractor, cloud processor |
| Copy lineage | Snapshot/staging/DLQ/archive/search/backup |
| Disposition plan | Khi nào xóa/giới hạn bản tạm |
| Evidence ref | Scan, test, load, reconciliation, disposal |

### 5.2. Inventory không chỉ bảng production

Bao gồm **history/audit tables, object versions, legacy exports, analytics dumps, message payloads, backup snapshots, attachments và secrets**. Một hệ thống đã xóa row current có thể vẫn chứa giá trị trong old versions.

### 5.3. Source-to-copy lineage

Phân biệt **business source**, **migration staging copy**, **transformed target row**, **search/cache derivative**, **backup/DR** và **processor copy**. Đây là điều kiện để xử lý **deletion/correction propagation** và incident phạm vi chính xác.

### 5.4. UNKNOWN không là “không có dữ liệu”

Unowned S3 prefix, encrypted archive không inspect được, hệ thống ngoài scope sensor hoặc API không trả schema đều là **UNKNOWN**. Dùng restricted workflow và owner review, không tự cho phép copy full raw để “kiểm thử nhanh”.

## 6. Classification và phạm vi dữ liệu cần bảo vệ

Data minimization bắt đầu từ **verified category + intended purpose**, không chỉ trường có tên email/password.

| Data class | Ví dụ | Cách tiếp cận trong migration |
| --- | --- | --- |
| Contact/PII | Email, phone, address | Giữ chỉ khi user journey cần; role-scoped |
| Official identity | ID scan, government number | Tránh transfer nếu không cần; protected archive |
| Authentication secrets | Password hash, token, private key | Reissue/rotate/migrate identity đúng quy trình |
| Financial records | Invoices/payment refs | Tách operational needs vs restricted evidence |
| HR/special context | Health note, salary, sensitive status | Purpose-specific exclusion/authorization |
| Free text | Tickets/chat/attachments | Context classification, selective redaction |
| Operational telemetry | Error payloads, request metadata | Tránh raw debugging migrations |
| Derived identifiers | Hashed email, embeddings, feature vectors | Vẫn có thể linkable |
| Aggregates | Counts/cohorts | Kiểm small-group inference |
| Public/synthetic | Sample docs | Xác minh provenance và absence of real data |
| Unknown data | Opaque BLOB/ZIP | Review, no silent pass |

### 6.1. Trường nhạy có thể xuất hiện nơi ít ngờ

JSONB nested fields, protobuf unknown fields, message headers, file names, PDF metadata, custom customer attributes, audit descriptions và RAG chunk refs có thể chứa PII dù bảng chính đã được map an toàn.

### 6.2. Nhãn phải được duyệt

Không tin source field tự gắn PUBLIC, đặc biệt khi schema drift hoặc app admin có thể chỉnh. Dùng **verified catalog, classification precedence, owner review, content-safe inspection** cho fields mới.

### 6.3. Transform không tự xóa tính nhạy cảm

Hash email, tokenization, masked identity suffix hoặc embeddings có thể vẫn cho phép liên kết/đoán danh tính. Quyết định bỏ class nhạy cần **reidentification assessment** dựa vào data context, không chỉ gọi một hàm hash.

## 7. Purpose, legal basis, retention và record-specific exceptions

Migration phải phân biệt **mục đích di chuyển và mục đích tiếp tục sử dụng**. Quyền xử lý có thể khác nhau giữa transactional service, archive, forensic evidence, BI và external SaaS.

### 7.1. Ba kết quả quyết định khác nhau

- **MIGRATE_FOR_SERVING:** chuyển minimum fields/rows cần phục vụ và được cho phép.
- **PRESERVE_RESTRICTED:** giữ evidence/raw data đúng nghĩa vụ nhưng không đưa vào normal app; có role/hold/retention độc lập.
- **EXCLUDE_OR_DISPOSE_WITH_AUTHORITY:** không cần chuyển; xử lý tại nguồn/bản sao theo approved policy, không tự hard-delete nếu chưa có quyền.

Ngoài ra có **REVIEW_UNKNOWN** nếu không đủ owner, purpose, provenance, current classification hoặc hold status.

### 7.2. Legal hold không áp tràn

Một dispute invoice có thể chỉ giữ **invoice, payment evidence và communications liên quan case**. Nó không mặc định cho phép chuyển toàn bộ CRM profile hoặc mọi emails từ trước. Hold ledger phải có **scope, authority, issue/release, review và access restrictions**.

### 7.3. Data subject rights trong thời gian migration

Correction, deletion, restriction, access hoặc consent/authorization change có thể đến **trong snapshot/backfill/cutover**. Dùng **current authoritative rights/hold/deletion ledger** trên cả source và target; không chỉ copy snapshot các cờ đã cũ.

### 7.4. Retention clock không reset vì di chuyển

Một record được migrated hôm nay không có nghĩa retention của nó bắt đầu hôm nay. Giữ **original trusted business anchor và policy version**, không dùng target insert timestamp làm cớ kéo dài lưu giữ.

### 7.5. Không đưa thời hạn luật phổ quát

Ví dụ “giữ 2 năm” có thể minh họa math hoặc business requirement giả định; không phải luật áp cho mọi customer/invoice. Các nghĩa vụ thực tế cần được **Records/Legal/Privacy/Data owner** duyệt cho đúng jurisdiction, hợp đồng, record class và purpose.

## 8. Threat model cho chuyển đổi dữ liệu

Một dự án migration có các tác nhân, bề mặt và lỗi riêng cần mô hình hóa.

| Threat/failure | Diễn biến | Guardrail |
| --- | --- | --- |
| Overcollection | Dump toàn bảng thay allowlist | Field/row policy, review mapping |
| Unauthorized raw access | Consultant/migration runner quá quyền | Scoped identity, JIT, audit |
| Cross-tenant leakage | Key mapping thiếu tenant | Tenant-scoped queries và tests |
| Shadow copies | CSV/ZIP/SQL dump ngoài catalog | Staging inventory/TTL |
| Transfer to wrong recipient | SaaS tenant/region sai | Approved endpoint/processor checks |
| Raw logs | ETL exception echo records | Metadata-only safe events |
| Unapproved AI analysis | Dán sample data vào model | No raw tool context unless permitted |
| CDC resurrection | Old update sau delete | Version/tombstone/rights fencing |
| Wrong field mapping | ID thành phone, missing classification | Contract/schema tests |
| Broken consistency | Thiếu parent FK, duplicate identity | Referential reconciliation |
| Retention reset | Target created_at=now | Preserve lifecycle anchor |
| Rollback overwrite | Source phục hồi old permissions/rows | Current ledger revalidation |
| Mixed masking quality | Token còn joinable | Re-ID risk and vault controls |
| Premature deletion | Archive/hold bị purge | Review before destructive action |
| False success | Row counts đúng nhưng raw duplicates còn | Data-specific negative proofs |

### 8.1. Risk theo khả năng truy cập

Một 1 MB file chứa live token có thể nguy hiểm hơn 100 GB authorized analytics. Ưu tiên **category/label, sensitivity, recipient, reachability, retention, unknown copies**, không chỉ volume.

### 8.2. Tính đúng và bảo mật phải cùng đạt

Một migration mất invoice hợp lệ không tốt chỉ vì giảm bytes. Một migration giữ nguyên mọi legacy field để “an toàn chức năng” cũng không tốt. Cần kiểm **business correctness và minimization constraints** độc lập.

## 9. Kiến trúc migration privacy-by-design

Thiết kế nhiều control points để **nguồn chỉ cung cấp minimum projected fields**, worker chỉ đọc/sử dụng đúng scope, dữ liệu tạm có hạn và target không tự resurrect historical data.

~~~mermaid
flowchart LR
    A[(Legacy source and versioned records)] --> INV[Verified inventory and labels]
    POLICY[Purpose, retention, holds and rights ledger] --> DEC[Migration selection decision]
    INV --> DEC
    DEC -->|Serving permitted| PROJ[Exact row/field projection]
    DEC -->|Restricted hold| ARCH[Restricted archival handling]
    DEC -->|No need/unknown| REVIEW[Exclude or human review]
    PROJ --> STAGE[Encrypted short-lived staging]
    STAGE --> TRANS[Validated transformation and tokenization]
    TRANS --> TARGET[(Target minimum data model)]
    TARGET --> VERIFY[Functional and negative-privacy reconciliation]
    VERIFY --> CUT[Approved cutover]
    STAGE --> CLEAN[Scoped staging disposal/readback]
    POLICY --> VERIFY
    POLICY --> CUT
    CUT --> BACKUP[DR restore controls and backup lifecycle]
    CUT --> EXT[Approved recipient/copy ledger]
~~~

### 9.1. Architectural separation

**Migration planner** biết policy/owner/scope; **extractor** chỉ có projection read; **transformer** xử lý trusted fields; **loader** chỉ có target write quyền hẹp; **verifier** dùng safe metadata/synthetic assertions; **disposition worker** dọn staging có exact target và hold checks. Không dùng một account superuser cho mọi việc.

### 9.2. Fail-closed và review

Khi classification/authorization thiếu, worker không tự fallback sang **SELECT \*** hoặc full JSON serialize. Chuyển **REVIEW_UNKNOWN**, giữ migration job của record đó ở trạng thái pending, hoặc áp restricted alternatives.

### 9.3. Không dùng telemetry làm raw evidence warehouse

Audit đủ **safe job ref, source partition, counts, policy version, field classes, decision, error code, hash/checksum khi phù hợp**; raw samples chỉ trong authorized restricted test environment với purpose/retention rõ.

## 10. Profiling nguồn mà không tạo raw data lake mới

Dự án thường cần biết **row counts, nullability, distribution, referential dependencies, data age, quality, sensitive-field frequency**. Không phải mọi phép đo đều cần xuất raw records.

### 10.1. Ưu tiên metadata và aggregate

Dùng **schema catalogs, database statistics, counts by approved record class/lifecycle state, metadata classification, bounded sampled validation**. Khi cần inspect content, làm **in-place với least privilege** nếu có thể; không copy toàn bảng lên laptop.

### 10.2. Schema discovery với JSON/free text

Legacy hệ thống có **misc_fields, custom_attributes, attachment_notes, JSON path mới, user-defined tags**, dễ làm lộ category khác name cột. Scan theo **approved scope, sample strategy, format validators, contextual classification**.

### 10.3. Profile không tự là permission to migrate

Một analyst được phép xem tổng phân bố tuổi hóa đơn không tự có quyền xuất full invoice dataset. Quyền **metadata review, content sampling, raw export, target load** phải tách rời.

### 10.4. Sampling biases

Random sample mới nhất có thể bỏ qua dữ liệu sensitive trong archive cũ; top-risk sample có thể làm prevalence inflated. Báo **sample frame, strata, coverage, confidence**, không suy không phát hiện nghĩa là không có dữ liệu nhạy.

## 11. Field-level minimization: hợp đồng allowlist

Mỗi target field phải có **purpose, source field/version, transform, category, target owner, masking/access, retention**. Một schema copy 1:1 thường kéo theo những trường cũ mà app mới không dùng.

### 11.1. Bảng mapping minh họa

| Nguồn legacy | Đích | Cần? | Hành động |
| --- | --- | --- | --- |
| customer_id | customer_safe_ref | Có | Token/safe mapping scoped |
| verified_email | contact_email | Có khi có purpose | Validate, normalize, protect |
| mobile_phone | shipment_contact | Có cho delivery task | Scoped raw flow, hạn recipients |
| full_passport_scan | — | Không cho normal target | Exclude; archive only if authorized |
| internal_agent_notes | active_case_summary | Chỉ active cases | Review, minimize/redact |
| legacy_password_plaintext | — | Không | Never migrate as plaintext, credential redesign |
| expired_reset_token | — | Không | Exclude/revoke |
| raw_debug_payload | — | Không | Do not migrate |
| invoice_ref | billing_ref | Có | Preserve immutable reference |
| invoice_legal_evidence | restricted_archive_ref | Theo rule | Separate restricted preservation |
| marketing_preferences | consent_state | Có khi lawful/current | Current authority and purpose check |
| last_modified | source_version | Có cho concurrency | Không reset retention anchor |
| case_closed_at | retention_anchor | Theo record class | Preserve trusted original |
| old_event_payload_json | minimal_status_event | Khi cần | Project allowed fields only |

### 11.2. Từ khóa “nullable” không phải lý do copy

Một cột target nullable không có nghĩa có thể tự động nạp mọi legacy custom field. Field chưa mapping được nên **exclude/pending review**, không đẩy vào một **extra_json** chung để tránh mất data.

### 11.3. Nested and derived fields

Transformer có thể sinh **full name, address string, identity hash, feature value** từ nhiều trường. Category và recipient controls phải dựa cả **input sensitivity + output inference/linkability**, không tin output column name.

### 11.4. Kiểm sai số do transform

Normalize email Unicode, phone formatting hoặc currency/time zone phải có **functional tests**. Minimization không được làm sai permission/identity resolution; nếu không đủ dữ liệu để bảo toàn nghiệp vụ, cần **review approved limited fields** thay vì bỏ kiểm.

## 12. Row-level selection và các trạng thái record

Ngay cả khi field allowlist đúng, chuyển **toàn bộ rows** có thể vẫn quá mức. Xác định predicates dựa trên **record lifecycle, purpose, retention, holds, deletion ledger và correctness**.

### 12.1. Những tập records khác nhau

| Row class | Ví dụ | Quyết định minh họa |
| --- | --- | --- |
| Active account/contract | Service đang hoạt động | Migrate minimum serving fields |
| In-progress support case | Case chưa kết thúc | Migrate case essentials |
| Closed historical case | Không còn dùng normal app | Evaluate archive/retention |
| Invoice under valid hold | Evidence cho dispute | Restricted preservation, no normal serving |
| Verified deletion pending | Subject yêu cầu xóa hợp lệ | Restrict and follow authoritative resolution |
| Soft-deleted row | Ẩn khỏi normal read | Do not resurrect, evaluate retention |
| Expired session/token | Authentication đã hết | Exclude/revoke |
| Duplicate stale profile | Record sai hoặc duplicate | Identity merge/reconciliation review |
| Unclassified record | Không rõ owner/data category | Quarantine/review, not automatic export |

### 12.2. “Active” phải là nghiệp vụ chứ không chỉ cờ

Một legacy row status ACTIVE có thể không còn purpose thực tế nếu service đã kết thúc. Kiểm **contract state, paid entitlement, effective date, customer relationship, business owner confirmation**, không tin mỗi boolean cũ.

### 12.3. Tombstones và deleted IDs

Đừng chỉ select **WHERE deleted_at IS NULL** nếu migration CDC sẽ phát các updates cũ; cần **deletion ledger, source version, anti-resurrection rules** và tests cho race.

### 12.4. Row filter và truy vấn tenant

Nếu source multi-tenant, mọi selection phải có **trusted tenant scope + record-level authorization**; không nhận tenant ID tùy ý từ source payload hoặc command-line option chưa được xác thực.

## 13. Referential integrity khi loại bỏ dữ liệu

Cắt giảm dữ liệu không được phá **khóa ngoại, tính nhất quán của nghiệp vụ, access scope và khả năng kiểm chứng**. Nếu chỉ migrate orders mà bỏ customer parent một cách tùy tiện, target có thể có orphan records hoặc gây lỗi thanh toán.

### 13.1. Ba phương án giữ quan hệ

1. **Minimum active parent:** chuyển record parent tối thiểu cần cho active child.
2. **Opaque reference:** giữ stable non-identifying reference để link record khi business cho phép, không chuyển cả hồ sơ.
3. **Restricted archive relationship:** đưa evidence và liên kết sang archive riêng, chỉ dùng trong authorized workflow.

Phương án phù hợp tùy **record class, purpose, authorization, retention và domain constraints**. Không dùng một token chung có thể join mọi products mà không kiểm cross-purpose linkage.

### 13.2. Khóa ngoại và composite tenancy

Ở multi-tenant target, khóa ngoại nên bảo toàn **tenant + canonical identity**, không chỉ source integer ID vốn có thể trùng ở hệ khác. Test **cross-tenant FK rejection, duplicate imports, sequence resets và soft-delete state**.

### 13.3. Multi-source identity merge

Hai CRM có cùng email không chắc là cùng một người; ngược lại email thay đổi không chứng minh hai subject khác nhau. Identity-resolution phải có **approved matching purpose, confidence, human review cho trường hợp mơ hồ, provenance**, tránh tạo hồ sơ hợp nhất tiết lộ dữ liệu bên ngoài quan hệ hợp lệ.

### 13.4. Reconcile không bằng row count

Hai hệ có 1.000.000 rows như nhau vẫn có thể sai 10.000 tenant mappings hoặc field leaks. Kiểm **stable business keys, referential invariants, aggregate outcomes, authorization and data minimization negative assertions**, không chỉ COUNT(*).

## 14. Historical data, archives và legal preservation

Một kiến trúc sạch thường tách **minimum serving target** khỏi **restricted archival/evidence store**. Archive không phải thùng rác lưu vô hạn.

### 14.1. Dữ liệu lịch sử nào cần bảo tồn?

Các hồ sơ như **invoice, regulated record, dispute evidence, signed contracts, support case attachments** có thể có retention obligations. Tuy nhiên từng class có **trigger, duration, authority, recipients, access controls và disposition** riêng.

### 14.2. Không chuyển archive sang app chỉ để dễ query

Nếu product mới không cần raw historical document cho daily operations, có thể thiết kế **scoped archive lookup** qua service riêng với case authorization, thay vì import raw docs vào bảng API chính. Archive cần **copy inventory, search restrictions và approved retention**.

### 14.3. Hold và normal access khác nhau

Legal hold yêu cầu bảo tồn đúng scope, **không tự cho nhân viên marketing, BI, AI hay support mọi quyền sử dụng lại**. Metadata quyền hold phải đi cùng **issue authority, review status, release process**, không chỉ boolean legal_hold.

### 14.4. Tuổi giữ dữ liệu phải tiếp nối

Migration date không reset expiry. Lưu **original business anchor/record class/policy version** nếu cần để downstream tính due, hoặc dùng authoritative lifecycle ledger có thể đối chiếu. Không giả rằng target created_at=now là tuổi thực.

### 14.5. Hồ sơ không rõ legal status

Khi archive chứa mixed data không thể phân loại ngay, đưa vào **restricted review** thay vì bulk migrate hoặc tự xóa. Giao owner và deadline review, báo UNKNOWN trong KPI.

## 15. Masking, tokenization, redaction và ẩn danh khi migrate

Chọn biến đổi theo **mục đích và recipient**, không theo tính năng ngẫu nhiên của migration tool.

| Biện pháp | Khi phù hợp | Giới hạn |
| --- | --- | --- |
| **OMIT** | Target không cần field | Không đáp ứng task nếu field cần thiết |
| **REDACT** | Loại nội dung nhạy khỏi bản xuất/log | Cần kiểm hidden metadata/layers |
| **PARTIAL MASK** | View chỉ cần nhận biết một phần | Vẫn có thể linkable |
| **TOKENIZE** | Giữ liên kết trong scope hạn chế | Vault, resolver và joinability risks |
| **PSEUDONYMIZE** | Giảm direct identity exposure | Vẫn có thể là personal data |
| **AGGREGATE** | Chỉ cần chỉ số theo nhóm | Small-cell/multiple-query inference |
| **TRANSFORM/GENERALIZE** | Region thay precise address, date bucket | Mất chi tiết có thể ảnh hưởng nghiệp vụ |
| **SYNTHETIC DATA** | Development/testing | Phải validate không dùng real sample |
| **ENCRYPT** | Bảo vệ dữ liệu trong truyền/lưu | Authorized reader vẫn có plaintext |
| **ANONYMIZE** | Không cần subject-level linkage | Cần đánh giá reidentification thực chất |

### 15.1. Minimize trước rồi mới mask

Nếu service mới không cần birthdate, đừng **chuyển masked birthdate** chỉ vì có sẵn hàm mask. **Bỏ field trước khi extract** thường hiệu quả hơn và giảm copy surfaces.

### 15.2. Mask ở đúng trust boundary

Nếu raw production data được copy vào staging cloud bên thứ ba rồi mới mask, dữ liệu đã qua một **boundary xử lý**. Khi policy không cho phép, phải transform **in-place/at source hoặc trong approved restricted environment**, trước khi chuyển.

### 15.3. Deterministic tokens có thể tạo cross-purpose joins

Token ổn định toàn công ty có thể link datasets mà business không có quyền kết hợp. Chọn **purpose/tenant-scoped keyed tokens**, resolver permissions, rotation và audit khi phù hợp; token vẫn có risk nếu side information.

### 15.4. Anonymization không phải chỉ hash

Hash(email) dễ bị so với từ điển vì tập email phổ biến; nhóm thống kê nhỏ cũng có thể tái định danh. Chỉ được kết luận anonymous nếu có **assessment**, không chỉ tên transform.

### 15.5. Secrets không nên “migrate rồi mask”

Với refresh tokens, API keys hoặc mật khẩu plaintext từ hệ cũ, thường cần **reissue/rotate/invalidate, credential-store redesign** theo owner-approved plan. Một data migration không phải cơ hội copy live credentials sang test hay logging.

## 16. ETL/ELT pipelines và thực thi transform

ETL pipeline phải **enforce exact schema projection, row selection, transformations và destination constraints**. Một query SELECT * theo toàn bộ bảng rồi drop columns trong target warehouse vẫn đã đưa dữ liệu thừa qua extract/transport/staging.

### 16.1. Lọc càng gần nguồn càng tốt

Ưu tiên:
- **Source query projection:** chọn chỉ approved columns và rows.
- **Source-side policy check:** tenant, purpose, lifecycle state, rights/hold.
- **Destination schema contract:** reject unexpected attributes.
- **Transformation stage:** chỉ xử lý fields được phép; không retain raw sidecars.
- **Target loader:** write scoped/validated DTOs.
- **Post-load readback:** confirm included và excluded fields/rows.

### 16.2. Pipeline event state

~~~mermaid
stateDiagram-v2
    [*] --> INVENTORIED
    INVENTORIED --> POLICY_REVIEWED
    POLICY_REVIEWED --> EXTRACT_ALLOWED: owner and scope verified
    POLICY_REVIEWED --> RESTRICTED_PRESERVATION: valid scoped hold
    POLICY_REVIEWED --> QUARANTINE_REVIEW: unknown rule or source
    EXTRACT_ALLOWED --> EXTRACTED_MINIMUM
    EXTRACTED_MINIMUM --> TRANSFORMED_APPROVED
    TRANSFORMED_APPROVED --> LOADED_STAGED
    LOADED_STAGED --> RECONCILED
    RECONCILED --> CUTOVER_READY
    CUTOVER_READY --> SERVING_AUTHORIZED
    CUTOVER_READY --> ROLLBACK_RESTRICTED: failed gates
    EXTRACTED_MINIMUM --> FAILED_REVIEW
    TRANSFORMED_APPROVED --> FAILED_REVIEW
    FAILED_REVIEW --> DISPOSE_TEMP_COPIES
    SERVING_AUTHORIZED --> DISPOSE_TEMP_COPIES
    DISPOSE_TEMP_COPIES --> VERIFIED_IN_SCOPE
~~~

### 16.3. Transform phải có schema evolution contract

Một nguồn thêm field **identity_document_image** trong JSON thì contract cũ không được tự serialize toàn bộ object. **Reject unknown fields** hoặc isolate/review, tùy requirement; schema registry/column allowlist cần được test qua versions.

### 16.4. Error handling không echo payload

Exception có thể ghi **bad_row, rejected_value, raw SQL, serialized DTO, stack variables** vào logs/DLQ. Ghi **safe job, partition, record ref, error class, policy version**, raw evidence chỉ trong restricted case workflow khi thực sự cần.

### 16.5. Idempotency và partial retry

Một partition thành công nhưng loader timeout có thể chạy lại. Sử dụng **stable migration run ID, source-version bound keys, exactly-once outcome ở mức business bằng idempotency/reconciliation**, tránh nhân copies và làm sai retention.

### 16.6. Không giữ raw sidecar “để debug”

Một file **original.csv** đặt cạnh **clean.csv** thường bị quên. Nếu raw copy bắt buộc cho recovery, phải có **approved purpose, restricted storage, expiry/hold, owner, evidence**; không tự giữ vô thời hạn.

## 17. Staging: nơi dữ liệu thường tồn tại lâu ngoài dự kiến

Staging có thể là **temp tables, database schemas, object buckets, stream topics, Spark shuffle/cache, local worker disk, network transfer cache, multipart upload, batch exports và notebook files**.

### 17.1. Thiết kế staging có giới hạn

Mỗi run cần:
- **Unique run-scoped namespace** và owner.
- **Expected assets và permitted fields**, tenant/region.
- **Minimal access** theo worker identity, no broad analyst reads.
- **Encryption/key policy** và network restriction.
- **Timebox + disposition action**, có handling cho paused/failed jobs.
- **Version and copy inventory**, bao gồm snapshots/multipart temp.
- **Audit metadata** không chứa raw values.
- **Readback completion** sau cleanup.

### 17.2. TTL config không là bằng chứng bytes đã xóa

Bucket lifecycle rule có thể chỉ xử lý current versions, không xử lý **noncurrent versions, replicas, object lock, backups**. Dọn staging phải theo **store semantics và scope evidence**, không gọi DELETE success là global erasure.

### 17.3. Dọn staging thất bại khi job bị kill

Nếu cleanup chỉ chạy trong finally block của process, worker crash hoặc kill có thể bỏ sót files. Cần **independent janitor/reconciliation scheduler**, phát hiện **orphan run namespaces** và hold-aware owner review.

### 17.4. Không dùng shared temp directories

Một shared temp folder có thể làm lộ data giữa tenants/runs hoặc bị xóa sai. Tách **exact path, logical ownership, safe UID, ACL**, tránh cleanup theo wildcard khi có user data không thuộc run.

### 17.5. Staging backup và versioning

Nếu staging nằm trong môi trường tự snapshot, retention của backup có thể khác staging TTL. Inventoried copies cần link **snapshot ID/source scope, DR purpose, retention, deletion/restore controls**.

## 18. CDC, dual-write và incremental synchronization

Giai đoạn đồng bộ thay đổi sau snapshot là nơi dễ **hồi sinh dữ liệu đã xóa**, đưa raw fields trở lại schema mới hoặc reset retention clocks.

### 18.1. Snapshot + change log không bảo đảm thứ tự business

Một thiết kế an toàn cần xác định **consistent snapshot watermark, log position/LSN, source version, event ordering, conflict resolution, retries**. Không apply một update cũ sau delete chỉ vì worker xử lý chậm.

### 18.2. Event projection phải tối thiểu

CDC có thể phát **before/after full row**. Nếu downstream chỉ cần account_status và ID an toàn, producer/connector phải dùng **field allowlist/minimal event contract** hoặc triển khai restricted transform boundary được cho phép. Không dựa consumer bỏ field nếu transport đã đưa raw tới nhiều recipients.

### 18.3. Tombstones và rights

Delete event cần vượt qua các retries và upserts đến muộn. Target phải kiểm **current rights/deletion ledger và monotonic version**, không chỉ “last arrival wins”. Tombstone/compaction ở broker cũng không tự xóa copies trong consumer/backup.

### 18.4. Dual-write phức tạp hơn copy một chiều

Khi source và target cùng nhận writes, mỗi bên có **deletion, correction, owner/access control, classification và retention**. Phải xác định **single authority per entity/state** hoặc safe conflict protocol, không dùng last_updated từ client làm authority.

### 18.5. Các test concurrency bắt buộc

- Delete được xác minh **giữa snapshot và CDC replay**.
- Category chuyển từ INTERNAL sang RESTRICTED.
- Legal hold được cấp hoặc release trong cutover.
- Source record đổi tenant/ownership.
- Update cũ tới sau delete mới.
- Duplicate event/retries và gap log.
- Re-used ID khác subject.
- Target temporarily unavailable, DLQ holds raw payload.
- Rollback restore old snapshot có invalidated grants.

### 18.6. Thay thế full image bằng field changes

Nơi có thể và đúng semantics, publish **minimal change event** thay full record. Nhưng nếu consumers cần reconstruct state, phải có **safely projected state, version and reconciliation**, tránh giả định mọi change can be represented without authorized context.

## 19. Migration logs, metrics, traces và error artifacts

Observability phải đủ để điều tra migration correctness mà không tạo **secondary PII archive**.

### 19.1. Safe event schema

Ví dụ:

~~~json
{
  "event_code": "MIGRATION_PARTITION_VALIDATED",
  "safe_run_ref": "mig-run-opaque-101",
  "source_class": "active_enrollment",
  "source_version_ref": "snapshot-watermark-17",
  "policy_version": "data-min-migration-v3",
  "partition_ref": "partition-opaque-009",
  "selected_row_count": 1000,
  "loaded_row_count": 1000,
  "unexpected_field_count": 0,
  "unverified_copy_count": 0,
  "result": "PASSED_WITH_SCOPED_EVIDENCE",
  "raw_personal_data_included": false
}
~~~

Đây là **synthetic telemetry**. Số đếm và ref có thể vẫn linkable nếu join được, do đó phải **RBAC, retention và safe access**.

### 19.2. Không ghi rejected record vào DLQ theo mặc định

Một parser lỗi vì document có ký tự đặc biệt có thể xuất **toàn bộ JSON** vào DLQ. Dùng **safe error class, schema field path, row safe ref**, hoặc quarantine restricted với TTL/owner nếu buộc phải giữ original để sửa.

### 19.3. Metric labels không là nơi chứa customer IDs

Không gắn email, phone, full path chứa tên người, access token vào **Prometheus-like labels, trace baggage, log URLs hoặc Grafana dashboard**. Chọn **low-cardinality status/category/store/ref-safe labels**.

### 19.4. Audit tính tối thiểu hóa

Theo dõi **fields excluded by rule, rows excluded by reason code, unknowns, PII transport attempts blocked**, không cần lưu raw values. Nếu cần checksum/cryptographic evidence, chọn **keyed, scoped, purpose-limited proof** tránh dictionary lookup đối với low-entropy PII.

### 19.5. Alert rủi ro

Một **sensitive field newly discovered in ETL output**, run tới unapproved region hoặc source-to-target access bypass có thể cần immediate containment. Đừng chỉ alert row count mismatch.

## 20. Object storage, documents, images và metadata

Migration file/object store không chỉ copy file body; tên file, tags, ACL, object versions, OCR text và metadata cũng có thể nhạy.

### 20.1. Tài liệu có nhiều layers

- PDF text layer, scanned image, embedded attachments, form fields.
- EXIF, document properties, authors, GPS/timestamps.
- Object metadata/tags chứa email/case title.
- Filenames và directory structure chứa raw identifiers.
- Noncurrent versions/replicas, archives and multipart uploads.

Một PDF có black rectangle che ID nhưng underlying searchable text còn không phải **proper redaction**. Kiểm **file bytes + extracted text in approved test**, không dựa visual preview.

### 20.2. File-selection allowlist

Khi app mới chỉ cần customer avatar thumbnail, không nên migrate **entire verification dossier**. Tách **object category, link to source record, purpose, effective ACL, last needed event**; thiếu provenance thì REVIEW_UNKNOWN.

### 20.3. Signed URLs và access

Signed URLs, presigned object links có thể nằm trong logs, CSV, tickets. Migration phải giới hạn **expiration, recipient, path/tenant scope**, không copy URL đã cấp quyền truy cập như dữ liệu hiển thị.

### 20.4. Object versioning/lifecycle

Copy một current object không có nghĩa old versions biến mất; delete marker không secure erase. Nếu cần dispose source copies, thực hiện **version-aware operation với legal hold/lock, replication, snapshot và verification constraints**.

### 20.5. File transformation và integrity

Nếu compress, redact, transcode hoặc normalize, giữ **content provenance và semantic tests**; không tự coi content SHA khác là corruption nếu transform có chủ đích, cũng không coi matching byte hash là chứng cứ đúng permission.

## 21. Queues, event buses và dead-letter copies

Các message trong migration có thể chứa sensitive data cả trong **headers, keys, payloads, retries, DLQ và connector spools**.

### 21.1. Hạn chế payload ở producer

Một event kiểu ShipmentStatusChanged chỉ cần **shipment_safe_ref, status_code, occurred_at** nếu consumers không cần contact data. Đưa cả CustomerEntity rồi để consumer bỏ phone vẫn là oversharing trên bus.

### 21.2. Retry không reset due date

Một failed event được requeued với created_at mới không tự gia hạn lawful purpose/retention của payload. Dùng **original event/purpose anchor và first_seen_at**; broker TTL là kỹ thuật, không thay rule của record class.

### 21.3. DLQ có owner và lifecycle

Poison message có thể tồn tại lâu hơn main topic. Dùng **restricted quarantine, owner, record category, bounded retry/redrive, disposal policy và telemetry-safe error codes**; không để DLQ là data warehouse không kiểm soát.

### 21.4. Compaction/replay

Broker tombstone có semantics riêng; old segments, replicas, consumers, local state stores và backup có thể còn. Khi replay vào target phải reapply **current deletion/authorization/retention rules**, không coi archived events là current permissions.

## 22. Development, testing và performance rehearsal

Một trong các đường leak thường gặp là đưa production dump sang môi trường dev/test để thử migration trước khi policy bảo vệ được áp.

### 22.1. Synthetic-first

Tạo **synthetic datasets** có relational constraints, edge cases, Unicode, skewed distributions và data-volume needs; không dùng tên file sample.csv làm bằng chứng fake. Có thể mô hình hóa rare/complex cases mà không sao chép người thật.

### 22.2. Nếu cần production-like, cần approval chặt

Đôi khi integration testing cần **approved limited subset** với source-side static masking/tokenization và quyền xử lý rõ. Bảo đảm **no raw copy leaves restricted source before transform**, mapping vault bảo vệ, linkability và retention.

### 22.3. CI và máy developer là data stores

Inventory **runner workdirs, build artifacts, Docker volumes, local databases, screenshots, test reports, logs, Git history/LFS, cloud sync, ticket attachments**. Dọn container không tự xóa named volumes hoặc remote artifacts.

### 22.4. Performance benchmark không cần raw PII

Tối thiểu hóa không có nghĩa test bỏ qua realistic load/variance. Dùng **synthetic volume, distributions, referential patterns**, và nếu cần sampling statistical shape, đánh giá privacy/small group inference và purpose.

### 22.5. Test cleanup và negative proofs

Sau rehearsal, phải có **staging cleanup readback, no live credentials, no raw personal records outside approved environment, artifact expiry and owner verification**. Khi scan connector unsupported, báo UNKNOWN; không mark PASS từ thiếu sensor.

## 23. Migration sang SaaS/cloud và external processors

Chuyển hệ thống tới vendor hoặc cloud tạo **new processor/recipient/access location**, có thể ảnh hưởng approved purpose, residency, onward transfers và retention.

### 23.1. Ghi recipient chính xác

Không chỉ “cloud provider”: cần **tenant/account, region, storage service, support access scope, backup and monitoring processors, subprocessors** theo contract. Không suy chọn region cho primary DB nghĩa mọi support log/DR ở region ấy.

### 23.2. Minimal transfer contract

Một CRM SaaS chỉ cần **active customer contact và service status** có thể không cần identity scan, payment instrument, incident details hay raw chat archive. Schema export allowlist và provider feature settings phải được duyệt.

### 23.3. Vendor staging/copy return/deletion

Sau cutover, provider có thể giữ **import file, rejected rows, support debugging export, versioned uploads hoặc backup**. Ghi **transferred/acknowledged/processed/disposition requested/provider attested/verified in scope/unknown residual**; HTTP 200 không là chứng cứ mọi copies bị xóa.

### 23.4. Data transfer authorization

Các nghĩa vụ theo privacy law, contract, cross-border restrictions và subject status phải do **Legal/Privacy/vendor owner** xác nhận theo thực tế. Không tự áp một universal TTL hoặc khẳng định mọi transfer cloud đều hợp lệ vì có encryption.

### 23.5. Ngăn backdoor channels

Consultants/engineers không được gửi raw customer CSV qua personal email, shared drive hay generative AI assistant để “nhờ convert”. Cho phép **approved secure transformation environment**, synthetic reproductions và restricted escalation.

## 24. AI, search, embeddings và migration của derived data

Chuyển knowledge base, recommendation features hay AI tutor có thể nhân dữ liệu qua **chunks, embeddings, vector indexes, prompts, retrieval logs, evaluation datasets và model provider caches**.

### 24.1. Chọn corpus theo mục đích hiện tại

Nếu một support knowledge base chỉ cần các bài FAQ, không migrate full customer tickets chứa identity information vào RAG vector index. Xây **approved document class/source version, public/internal/secret boundaries, retention và per-chunk ACL**.

### 24.2. Transform trước embedding

Nếu source chunks chứa PII không cần, **redact/remove hoặc tổng hợp** trước khi gọi embedding provider; không chờ model trả answer rồi mới mask. Vector bản thân có thể liên kết tới source, cần category/lineage.

### 24.3. Provider features và retention

Một model API có thể có prompt/trace caching, file uploads, evaluation tools, function calls và regional processing khác nhau. Xác minh **specific provider/tenant/feature settings và contract**, không suy “không dùng train” nghĩa zero retention.

### 24.4. Reindex và resurrection

Một vector index sạch sau migration có thể bị rebuild từ **old unfiltered snapshot** và hồi sinh deleted subject. Filter theo **current rights, deletion and classification ledger**, kiểm negative assertions khi backfill/replay/restore.

### 24.5. Model training datasets

Nếu migration có model training/evaluation, lịch xử lý của **training data, checkpoints, feature stores, model memorization risk** cần assessment chuyên trách. Xóa source file không tự chứng minh model quên mọi thông tin; tránh kết luận quá mức.

## 25. Bảo vệ đường truyền, khóa và quyền xử lý trong migration

Data minimization không thay **confidentiality, integrity, access control**, nhưng cũng không bị thay bằng encryption. Chuyển ít dữ liệu hơn và bảo vệ mạnh dữ liệu phải chuyển là hai trách nhiệm song hành.

### 25.1. Least-privileged service identities

Tách identities cho **profiling metadata, source extract, transformation, target load, reconciliation, restricted archive, staging cleanup**. Một executor không cần có quyền **read all tenants, modify source, delete target, inspect secrets và list every backup** cùng lúc.

### 25.2. Credential lifecycle

Migration thường tạo **temporary database user, IAM role, TLS client cert, secret mount, signed URL, encryption key grants**. Cần approval, rotation/expiry, scope và **post-migration revoke**. Không embed secret trong YAML, job logs, SQL script hoặc ticket.

### 25.3. Encryption và key boundaries

Sử dụng protection in transit/at rest phù hợp với policy, nhưng cần kiểm **who can decrypt, key region/provider, access logs, source/key revocation, snapshots, staging and processor copies**. Key rotation không tự xóa plaintext đã từng được tải xuống.

### 25.4. Integrity và provenance

Chọn **trusted source versions, bounded checksums, signed manifests** khi phù hợp để xác minh transfer completeness, nhưng tránh lưu unkeyed hashes của low-entropy PII trong logs vì có thể dictionary-match. Một checksum bằng nhau không xác minh authorization hay minimization.

### 25.5. Network and egress allowlist

Chỉ cho phép **approved source→staging→target endpoints** và connector identities. Mọi fallback tới personal cloud, Slack/email, unapproved AI, vendor support upload hoặc region khác phải được xử lý như **new transfer requiring review**, không tự cho phép vì task khẩn.

## 26. Retention, data subject rights, deletion và holds trong khi di chuyển

Migration là giai đoạn trạng thái có thể thay đổi liên tục. Một record đủ điều kiện ở thời điểm snapshot có thể trở nên không được phục vụ tại thời điểm cutover.

### 26.1. Phân biệt bốn loại thời gian

1. **Business anchor:** case close/contract termination/invoice finalization.
2. **Data correction/deletion/restriction event:** quyết định quyền hiện tại.
3. **Migration observation/loaded_at:** phục vụ vận hành, không tự là retention anchor.
4. **Backup/snapshot creation and expiry:** lịch bảo tồn phục vụ DR, riêng với source data subject lifecycle.

Nếu dùng loaded_at làm retention clock cho dữ liệu legacy, một record đã hết purpose có thể được giữ thêm một chu kỳ mới mà không có thẩm quyền.

### 26.2. Deletion ledger là input bắt buộc

Khi có valid erasure/correction/restriction event, migration planner/CDC/rollback phải đọc **current authoritative ledger** theo **source-safe ref, tenant, record version, effective event time, legal hold/exception state và approved action**.

### 26.3. Không tự xóa records đang hold

Với authorized hold, có thể **preserve restricted** trong archive theo scope nhưng không chuyển vào normal serving. Có thể có legal obligations hoặc external copies chưa được xử lý; report **PRESERVED_AUTHORIZED** và review dates, không tự tính là DONE-ERASED.

### 26.4. Hold issued giữa scan và action

Nếu migration cleanup/purge được approve trước rồi hold xuất hiện sau, phải **recheck ngay trước destructive action**, có version fencing/transactional coordination phù hợp. Một dòng if không bảo đảm atomicity trong distributed systems.

### 26.5. Không hứa global deletion

Xóa target row không chứng minh **WAL/MVCC, source backups, staging object versions, CDC segments, vendor downloads** đã biến mất. Báo verified theo **specific store/version/readback**, pending external/backup riêng.

### 26.6. Dữ liệu không còn đúng

Một subject request correction hoặc source entity bị merge trong migration có thể gây **duplicate stale target rows**. Reconciliation cần cập nhật **current identity/ownership/classification/access state**, không blind copy v1 vào target v2.

## 27. Cutover gates: khi nào được phép chuyển sang đích?

Cutover là **quyết định phục vụ người dùng trên hệ thống mới**, không chỉ chuyển DNS. Phải có **business gate** và **security/minimization gate** cùng pass.

### 27.1. Gates đề xuất

| Gate | Yêu cầu |
| --- | --- |
| Source inventory | Sources/record classes có owner và approved scope |
| Classification | Sensitive/unknown fields được xử lý đúng policy |
| Selection | Field/row allowlist tested, no unexpected columns |
| Purpose/rights | Current status/hold/deletion rights applied |
| Tenant and access | Target RLS/authz/role grants tested |
| Referential integrity | No unauthorized orphan/cross-tenant links |
| Data quality | Business invariants/reconciliation trong tolerance được duyệt |
| Copy inventory | Staging/CDC/DLQ/vendor/backup owners và lifecycles |
| Logs/observability | No raw PII/secret leakage in run errors |
| Secret handling | Credentials no longer needed are revoked |
| CDC watermark | Gap/order/replay conflicts resolved |
| Dry-run result | Synthetic/limited authorized test success |
| Rollback readiness | Rollback có current rights and hold revalidation |
| Privacy-negative proofs | Excluded data/fields/tenants absent in target serving |
| Evidence | Versioned report with UNKNOWN/pending explicitly stated |
| Sign-off | Data owner/Engineering/Security/Privacy theo scope |

### 27.2. Không dùng single “all green” flag

Một tỷ lệ row reconciliation 100% không thể override **high-risk raw identity export** hoặc **unverified deletion event**. Có thể chấp nhận một số low-risk pending tasks với documented approval, nhưng **critical rights/authz/secret leakage** cần containment trước phục vụ.

### 27.3. Feature flags và shadow reads

Khi chạy **shadow reads** đối chiếu source/target, đừng gửi raw fields vào comparison logs hoặc external analytics. Dùng **safe semantic checksums, business invariants và metadata aggregates**, full mismatch evidence chỉ restricted theo purpose.

### 27.4. Canary phải là đúng phân khúc

Chọn **authorized tenants/record classes**, bảo đảm tester không thấy PII của users khác; canary output và telemetry tuân same data masking/minimization. Không dùng random real customer screenshots trong release notes.

## 28. Rollback, disaster recovery và chống resurrection

Rollback dễ làm hỏng quyền dữ liệu hiện tại: hệ cũ có thể chưa nhận valid deletion/restriction từ hệ mới, hoặc target rollback từ snapshot cũ có raw fields đã loại bỏ.

### 28.1. Rollback không là phép đảo ngược nhị phân

Quay lại database/source cần revalidate **current deletion, correction, classification, access grants, business changes, tenant ownership và retention/hold ledger**, không lấy permissions từ snapshot làm authority.

### 28.2. Ma trận rollback

| Sự kiện trước rollback | Nguy cơ nếu restore snapshot | Điều kiện an toàn |
| --- | --- | --- |
| Subject đã được xóa hợp lệ | Row hiện lại | Reapply deletion ledger before serving |
| User thay đổi consent/purpose | Old preference active | Current authority checks |
| Legal hold mới được issued | Evidence bị purge | Recheck hold before cleanup |
| Hold được release | Raw record vẫn accessible | Current restriction/disposition |
| Tenant chuyển ownership | Cross-tenant read | Re-evaluate authorizations |
| Sensitive field mới phát hiện | Raw legacy column revived | Current classification/projection |
| Secret được rotate/revoke | Old token lại được chấp nhận | Revalidate credential authority |
| Invoice được cập nhật | Stale financial state | Business reconciliation |
| Source/target dual-write diverged | Conflict/corruption | Approved conflict protocol |

### 28.3. Keep rollback dataset minimal

Không cần giữ full raw production copy trên một generic staging bucket để “đề phòng mọi chuyện” nếu có thể dùng **restricted source backup/transaction log, selective restore hoặc schema reversible migration**. Nếu rollback snapshot cần thiết, phải có **exact purpose, owner, access, expiry/hold, region và tested retrieval controls**.

### 28.4. Restore rehearsal

Thử phục hồi **trong isolated environment** với synthetic/test data hoặc authorized restricted production-like scope. Khẳng định:
- Dữ liệu còn hợp lệ được phục hồi đúng.
- Deleted subjects và revoked grants **không phục vụ**.
- Legal holds được preserved đúng case.
- Target/source classification/retention policy mới được áp.
- Logs/export trong restore không tạo thêm raw copies không cần.

### 28.5. Kết thúc rollback window

Khi hết approved rollback period, dọn **old snapshots, temporary reverse sync state, stage/worker disks và fallback credentials** theo policy; không để “nếu cần trong tương lai” thành retention vô hạn.

## 29. Verification: chứng minh data transferred là minimum cần thiết

Một migration có thể đúng chức năng nhưng vượt scope. Verification phải có **positive assertions (needed data present)** và **negative assertions (unnecessary data absent)**, cộng copy lifecycle.

### 29.1. Five dimensions

1. **Source selection correctness:** only approved row classes/records.
2. **Field projection correctness:** only approved columns/JSON paths.
3. **Transformation correctness:** values/labels/access semantics đúng purpose.
4. **Consumer correctness:** app/API/events/search/AI không nhận raw không cần.
5. **Residual-copy correctness:** staging/backup/vendor/DLQ disposition tracked.

### 29.2. Test negative rules

Ví dụ:
- Không có **expired session tokens** trong target.
- Không có **raw identity_scan bytes** trong transactional customer service.
- Không có **legacy free-text notes** ở ordinary export.
- Không có **deleted subject** xuất hiện sau CDC/replay.
- Không có dữ liệu tenant A ở response/partition tenant B.
- Không có **unknown JSON properties** được passthrough vào API.
- Không có **raw request/row payload** trong ETL logs.
- Không có destination **outside approved region/recipient register**.
- Không có **unowned staging copies** quá disposal window.

### 29.3. Reconciliation với totals có phân lớp

Một bản báo cáo tốt hiển thị **source eligible, selected, excluded by approved rule, held restricted, unknown quarantined, loaded, rejected, corrected, missing, duplicate, tombstoned**. Đảm bảo các counts thuộc **cùng as-of snapshot và một unit**; không cộng file objects với rows.

### 29.4. Hash/checksum không đủ

Có thể dùng **versioned checksums** cho allowed fields/records và data integrity, nhưng đừng băm raw phone rồi đưa hashes public. Hash low-entropy có thể bị đoán; và checksum giống nhau không chứng minh **purpose/ACL/retention/recipient** đúng.

### 29.5. Evidence cấp độ

| Evidence state | Có thể kết luận |
| --- | --- |
| PLANNED | Rule/scope được khai báo |
| EXTRACTED | Trích xuất theo run log, chưa chắc đã tới target |
| LOADED_ACK | Loader báo accepted, chưa xác minh serving |
| RECONCILED_IN_SCOPE | Đã so allowed schema/rows/business invariants |
| NEGATIVE_ASSERTIONS_PASSED | Đã test excluded data trong scope |
| SERVING_VERIFIED | Target actual queries/authz/filters pass |
| TEMP_DISPOSED_VERIFIED | Staging copies đã kiểm xử lý trong scope |
| EXTERNAL_ATTESTED | Vendor xác nhận theo contract/scope |
| PRESERVED_RESTRICTED | Hold/archive hợp lệ, không normal serving |
| PENDING_OR_UNKNOWN | Không đủ quan sát hoặc evidence |

**Không dùng LOADED_ACK hay exit code 0 để tuyên bố global successful minimization.**

## 30. Policy-as-code: hợp đồng migration tối thiểu

YAML dưới đây là **mô hình minh họa nội bộ**, không phải cấu hình mặc định của Spring Batch, Debezium, Airflow, Kafka, PostgreSQL hay cloud provider. Nó cần được **chuyển thành authorization, selectors, schema contracts, state-based approvals, store adapters và kiểm thử runtime**.

~~~yaml
policy_id: data-minimization-migration-v3
policy_version: 3
state: APPROVED_POLICY_EXAMPLE
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Migration
topic: Data minimization during migration

migration_goal:
  id: legacy-crm-to-minimal-service
  owner_ref: customer-data-owner
  business_purpose: service-current-customers-and-active-cases
  destinations:
    - customer-service-target
    - restricted-records-archive
  region_and_processor_register: approved-recipient-register-v3
  unapproved_new_recipient: DENY
  current_actor_authority_required: true

sources_of_truth:
  inventory: verified-source-and-copy-inventory
  classification: category-label-and-source-provenance-catalog
  lifecycle: trusted-business-status-and-anchor-ledger
  retention: versioned-record-class-schedule
  holds: authorized-scoped-holds-register
  deletion: current-deletion-correction-restriction-ledger
  tenant_authorization: approved-service-identity-scopes

defaults:
  unknown_field: REJECT_AND_REVIEW
  missing_purpose: EXCLUDE
  missing_owner: QUARANTINE_METADATA_ONLY
  unsupported_object: REVIEW_NO_RAW_EXPORT
  unverified_legal_hold_candidate: PAUSE_DESTRUCTIVE_ACTION
  deletion_status_unresolved: RESTRICT_AND_RECHECK
  client_classification_override: DENY
  unauthorized_recipient: DENY
  bulk_select_star: DENY
  raw_dump_to_developer_or_external_ai: DENY
  error_logs_with_full_record: DENY
  preserve_original_retention_anchor: true
  target_insert_time_as_retention_anchor: false

serving_record_classes:
  - class_ref: active-customer
    source_ref: crm-customers
    owner_ref: customer-data-owner
    approval: APPROVED_FOR_SERVING
    eligible_when:
      - verified-current-active-business-state
      - no-current-authoritative-deletion-or-restriction
      - exact-tenant-authority
    allowed_fields:
      - source-safe-ref
      - verified-current-contact-if-needed
      - customer-service-status
      - current-access-flags
      - original-lifecycle-anchor-ref
    forbidden_fields:
      - legacy-password-or-refresh-token
      - unrestricted-identity-scan
      - old-free-text-debug-payload
      - expired-marketing-tracking
    transform:
      source-safe-ref: approved-tenant-scoped-token-mapping
      verified-current-contact-if-needed: destination-purpose-projection
    target: customer-service-target

  - class_ref: in-progress-support-case
    source_ref: support-cases
    owner_ref: support-records-owner
    approval: APPROVED_FOR_SERVING
    eligible_when:
      - case-currently-assigned-and-active
      - approved-support-purpose
      - no-unresolved-deletion-authority
    allowed_fields:
      - case-safe-ref
      - current-status
      - approved-minimal-summary
      - support-access-scope
      - original-closure-anchor-ref
    free_text_handling: RESTRICTED_CONTEXT_REVIEW
    raw_attachments: NOT_IN_NORMAL_SERVING

restricted_archives:
  - class_ref: invoice-dispute-evidence
    owner_ref: financial-records-owner
    required_authority:
      - verified-retention-obligation-or-scoped-hold
    target: restricted-financial-evidence-store
    normal_api_serving: DENY
    access: CASE_SCOPED_ONLY
    preserve_trusted_original_anchor: true
    hold_review_and_release_required: true

extract_controls:
  required:
    - source-field-allowlist-not-select-star
    - record-class-and-lifecycle-filter
    - trusted-tenant-scope
    - source-version-and-watermark
    - approved-recipient-and-purpose
    - pre-extract-classification-and-rights-check
  maximum_raw_snapshot_scope: EXACT_APPROVED_PARTITIONS
  unknown-json-path: REJECT_OR_QUARANTINE
  no_payload_logging: true

staging:
  namespace_per_run: true
  allowed_regions: approved-migration-regions
  access: least-privileged-run-scoped
  encrypted_in_transit_and_at_rest: true
  raw_dump_outside-approved-boundary: DENY
  snapshot_and-noncurrent-version-inventory: true
  disposal:
    due_rule_ref: approved-staging-lifecycle
    independently_scheduled_janitor: true
    legal_hold_recheck: true
    actual-readback-required: true
    external_unknowns_remain-open: true

cdc_and_dual_write:
  snapshot_watermark_required: true
  source-version-fencing: true
  rights-and-deletion-ledger-before-apply: true
  tombstone_propagation: true
  no-resurrection-on-late-upsert: true
  allowed-event-fields-only: true
  full-before-after-transport: RESTRICT_AND_REVIEW
  dlq_owner_and-lifecycle: required
  retry_does_not-reset-retention-anchor: true

validation:
  positive_checks:
    - business-entity-and-state-integrity
    - tenant-and-record-access-correctness
    - referential-and-aggregate-reconciliation
    - valid-archive-preservation
  negative_checks:
    - no-unapproved-source-fields-in-target
    - no-deleted-subjects-after-replay
    - no-expired-secrets-in-transfer
    - no-raw-identity-scan-in-serving-target
    - no-unapproved-recipient-copy
    - no-raw-values-in-logs-ci-or-ai-tool-calls
    - no-unowned-staging-copy-after-approved-disposal
  evidence_states:
    - PLANNED
    - EXTRACTED
    - LOADED_ACK
    - RECONCILED_IN_SCOPE
    - NEGATIVE_ASSERTIONS_PASSED
    - SERVING_VERIFIED
    - TEMP_DISPOSED_VERIFIED
    - RESTRICTED_PRESERVATION
    - PENDING_EXTERNAL
    - UNKNOWN_RESIDUAL

cutover:
  require_business-owner-approval: true
  require-security-privacy-records-review: true
  no-critical-rights-or-cross-tenant-gaps: true
  no-uncontrolled-secret-exposure: true
  rollback_rechecks-current-policy-and-deletion: true
  pre-serve-authorization-tests: true

metrics:
  source-selected-by-class-and-reason: true
  transferred-vs-excluded-fields: true
  sensitive-copy-count-by-store: true
  stale-or-unknown-asset-count: true
  rights-ledger-reconciliation-lag: true
  post-cutover-privacy-violations: true
  temporary-copy-cleanup-readback: true

change_review_triggers:
  - new-record-class-or-sensitive-field
  - schema-or-tenant-mapping-change
  - new-provider-recipient-region-or-saas-feature
  - retention-hold-or-rights-rule-change
  - cdc-replay-and-dual-write-conflict
  - backup-restore-or-rollback
  - production-test-data-access-request
  - unknown-copy-or-logging-incident
~~~

### 30.1. Policy cần runtime adapters

Một dòng **unknown_field: REJECT_AND_REVIEW** không tự bảo đảm SQL executor không dùng SELECT *. Phải có **parser/query restrictions, code review, output schema validation, test harness và deployment gating**.

### 30.2. Purpose và target không hoán đổi tự do

Một raw invoice được giữ hợp lệ trong restricted archive không có nghĩa BI data lake có thể dùng cùng nội dung; mỗi target/recipient có **approved purpose, actor access, retention riêng**.

### 30.3. Khi rule thay đổi

Migration plan phải pin **policy version, source schema version, source watermark, approved mapping**. Schema hoặc permission drift cần **re-evaluate**, không âm thầm thêm fields.

## 31. SQL minh họa: chọn dữ liệu tối thiểu và phát hiện lệch scope

Ví dụ dùng **PostgreSQL-like SQL** trên schema giả định; không phải script production. Thẩm quyền, hold, deletion, retention và mapping phải được kiểm bằng **trusted source-of-truth services** ở ranh giới công việc. Câu query chỉ thể hiện một phần logic, không thay toàn bộ authorization.

### 31.1. Projection chỉ những fields cần

~~~sql
-- Trusted, bound parameters: tenant, watermark and approved state.
-- Không dùng SELECT * hoặc truyền raw identity documents.
SELECT
    c.tenant_safe_ref,
    c.source_safe_ref,
    c.current_service_status,
    c.verified_contact_ref,
    c.original_lifecycle_anchor,
    c.source_version
FROM legacy_customer_minimal_view AS c
WHERE c.tenant_safe_ref = :trusted_tenant_ref
  AND c.current_service_status = 'ACTIVE'
  AND c.source_version <= :approved_snapshot_watermark
  AND NOT EXISTS (
      SELECT 1
      FROM authoritative_deletion_ledger AS d
      WHERE d.tenant_safe_ref = c.tenant_safe_ref
        AND d.source_safe_ref = c.source_safe_ref
        AND d.current_state IN ('DELETE_REQUIRED', 'RESTRICTED')
        AND d.source_version >= c.source_version
  )
ORDER BY c.source_safe_ref;
~~~

Câu truy vấn **không tự giải quyết** legal holds, consent/purpose, contact validity, record assignment hay version race; ứng dụng cần quyết định đủ trước và recheck lúc load. **verified_contact_ref** có thể vẫn linkable, cần protection riêng.

### 31.2. Negative test cho fields không được phép

~~~sql
-- Target schema contract metadata, không scan raw customer values.
SELECT
    t.table_name,
    t.column_name
FROM target_schema_columns AS t
LEFT JOIN approved_target_field_contract AS a
  ON a.table_name = t.table_name
 AND a.column_name = t.column_name
 AND a.policy_version = :approved_policy_version
WHERE t.destination_ref = :target_ref
  AND a.column_name IS NULL;
~~~

Kết quả nonempty cho biết **unexpected schema columns** cần review. Schema pass chưa chứng minh values/JSON fields không lộ; cần test serialization/content/provenance tiếp.

### 31.3. Reconcile row decisions theo snapshot

~~~sql
SELECT
    decision_code,
    COUNT(DISTINCT source_safe_ref) AS source_records
FROM migration_selection_ledger
WHERE run_safe_ref = :run_ref
  AND source_snapshot_ref = :snapshot_ref
GROUP BY decision_code
ORDER BY decision_code;
~~~

Decision codes có thể là **SERVING_SELECTED, ARCHIVE_PRESERVE, EXCLUDE_NOT_NEEDED, RIGHTS_RESTRICTED, HOLD_REVIEW, UNKNOWN_REVIEW**. Đếm **distinct record identifiers theo tenant/source/version** nếu business identity có thể tái sử dụng; không cộng duplicate attempts.

### 31.4. Query tìm copies chưa có disposition evidence

~~~sql
SELECT
    copy_safe_ref,
    copy_class,
    store_ref,
    owner_safe_ref,
    disposition_due_at,
    last_observed_at,
    disposition_state
FROM migration_copy_registry
WHERE run_safe_ref = :run_ref
  AND disposition_due_at < :trusted_as_of_utc
  AND disposition_state NOT IN ('VERIFIED_IN_SCOPE')
ORDER BY disposition_due_at ASC
LIMIT :approved_review_batch;
~~~

Đây là **candidate review**, không tự lệnh DELETE: có thể là authorized hold, backup dependency hoặc failed sensor. Thiếu observation phải báo UNKNOWN.

### 31.5. Không bỏ qua dữ liệu đã xóa

Một query lọc current active rows không đủ bảo đảm old raw rows không vào target qua **CDC, restore, search reindex hoặc batch import khác**. Negative assertions phải chạy ở **actual serving and egress boundaries** sau cutover.

## 32. Pseudocode: planner/extractor/loader có kiểm soát

Mã giả Python mô tả design interfaces, không phải library có sẵn. Nó dùng **safe metadata, record-scoped authorization, policy/rights snapshots, exact allowlist, idempotent load và negative verification**.

~~~python
def migrate_approved_partition(run_ref, partition_ref, services):
    plan = services.plans.current_approved(run_ref)
    if plan is None:
        return {"state": "DENIED", "reason": "plan_not_approved"}

    if not services.identity.executor_is_authorized(
        run_ref, partition_ref, plan.exact_source, plan.exact_target
    ):
        return {"state": "DENIED", "reason": "executor_scope"}

    source = services.source.current_partition(partition_ref)
    if not services.plans.matches_versions(
        plan, source.schema_version, source.watermark
    ):
        return {"state": "REVIEW", "reason": "schema_or_snapshot_drift"}

    # Resolver trả đúng approved source fields và tenant-scoped rows.
    cursor = services.source.open_minimal_projection(
        partition=partition_ref,
        fields=plan.approved_field_allowlist,
        approved_selection_rule=plan.selection_rule_ref,
        exact_tenant_ref=plan.tenant_ref,
        watermark=plan.snapshot_watermark,
    )

    results = {"loaded": 0, "excluded": 0, "preserved": 0,
               "unknown": 0, "failed": 0}

    for record in cursor:
        meta = services.catalog.current_trusted_metadata(record.safe_ref)
        decision = services.policy.choose_migration_action(
            metadata=meta, plan=plan,
            current_rights=services.rights.current_for(record.safe_ref),
            current_hold=services.holds.current_for(record.safe_ref),
        )

        if decision == "EXCLUDE_NOT_NEEDED":
            results["excluded"] += 1
            continue
        if decision == "PRESERVE_RESTRICTED":
            services.archives.queue_scoped_preservation(record.safe_ref, plan)
            results["preserved"] += 1
            continue
        if decision in ("UNKNOWN_REVIEW", "RESTRICT"):
            services.quarantine.record_safe_metadata_only(
                run_ref, record.safe_ref, decision
            )
            results["unknown"] += 1
            continue
        if decision != "MIGRATE_FOR_SERVING":
            results["failed"] += 1
            continue

        # Source projection is minimal; no raw sidecar or payload logging.
        projected = services.transforms.apply_approved_mapping(
            record, plan.mapping_version, plan.purpose_ref
        )

        if not services.contracts.only_approved_fields(
            projected, plan.target_schema_version
        ):
            services.quarantine.record_safe_metadata_only(
                run_ref, record.safe_ref, "unexpected_field"
            )
            results["failed"] += 1
            continue

        # Fencing trước write để chặn quyền hoặc hold thay đổi.
        if not services.rights.matches_current_authority(
            record.safe_ref, projected.source_version, plan
        ):
            services.quarantine.record_safe_metadata_only(
                run_ref, record.safe_ref, "rights_changed"
            )
            results["unknown"] += 1
            continue

        outcome = services.target.idempotent_upsert_scoped(
            safe_record_ref=projected.safe_ref,
            exact_tenant_ref=plan.tenant_ref,
            expected_source_version=projected.source_version,
            allowed_dto=projected.safe_dto,
            operation_ref=services.ids.stable_op(run_ref, record.safe_ref),
        )

        if outcome.accepted:
            results["loaded"] += 1
        else:
            results["failed"] += 1

    # Không gọi success từ counts đơn độc: phải kiểm target thật.
    verification = services.verifier.reconcile_positive_and_negative(
        run_ref, partition_ref, plan, results
    )
    services.audit.record_safe_summary(run_ref, partition_ref,
                                       plan.version, results,
                                       verification.safe_ref)
    return {
        "state": "RECONCILED_IN_SCOPE" if verification.passed
                 else "PENDING_REVIEW",
        "summary": results,
        "evidence_ref": verification.safe_ref
    }
~~~

### 32.1. Pseudocode không chứng minh atomicity

Các bước **rights recheck → target write** cần transactional/fencing design phù hợp nếu có concurrent subject requests hoặc legal hold. Một if đứng trước write không tự loại race; production phải thiết kế **version-checked upsert, barriers hoặc authoritative events**.

### 32.2. Tính idempotent phải trên business semantics

Một job rerun không được tạo duplicate customer hoặc reset retention anchor. Stable operation ref giúp dedup, nhưng cần **unique constraints, source-version guards, after-write reconciliation**.

### 32.3. Không tự chuyển unknown sang exclude có thể gây mất dữ liệu

UNKNOWN có thể dẫn tới **restricted review và pause**. Nếu plan cần hoàn tất một record class để cutover, unknown backlog là gate blocker; không được bỏ qua âm thầm như “không dùng”.

### 32.4. Stage cleanup là workflow khác

Job trả RECONCILED_IN_SCOPE không có nghĩa staging/backup/processor copies đã được xử lý. Dùng **copy registry + store-specific disposition workers + readback**, báo kết quả riêng.

## 33. Monitoring và KPI của migration tối thiểu hóa

Chỉ số cần thể hiện **scope, minimization, correctness, copy control, uncertainty và business utility**. Một tỷ lệ bytes giảm mạnh không đủ nếu làm mất dữ liệu hợp lệ hoặc lộ một credential.

| KPI | Cách đo | Lưu ý |
| --- | --- | --- |
| Approved field scope | Approved target fields / proposed source fields | Phải ghi class/purpose, không thưởng ít fields mù |
| Excluded field count | Fields intentionally omitted by rule | Chỉ counts, không raw values |
| Row decision coverage | Records có verified disposition decision / in-scope records | UNKNOWN vẫn mẫu số |
| Serving selected share | Selected eligible serving records / eligible evaluated records | Phụ thuộc business definition |
| Restricted archive share | Valid preserved records / scoped evaluated | Không tính normal serving |
| Unknown review share | Missing category/hold/purpose/owner / evaluated | Không tính success |
| Successful load & reconcile | Reconciled in-scope partitions / planned partitions | Loader ACK không đủ |
| Unexpected target fields | Extra fields detected by contract tests | Gắn severity/categories |
| Sensitive-to-unsafe-sink count | Verified leaked sensitive outputs / tested sinks | High-risk incidents visible |
| Source-to-copy lineage coverage | Known migration copies with owner/rule / discovered copies | Discovery completeness caveat |
| Staging disposal completion | Copies verified disposed / copies due | Held/unknown tách |
| CDC consistency lag | Source event → target correct state | Monitor deletion/correction first |
| Resurrection incidents | Previously deleted subjects serving after replay | Target 0, but sensor coverage matters |
| Wrong-tenant access incidents | Verified cross-tenant output | Severe even if one record |
| Processor confirmation lag | Request → vendor attestation/readback | ACK không verified |
| Original anchor preservation | Records with trusted original anchor / relevant migrated records | Target created_at không thay |
| Secret migration prevention | Live secrets found in unapproved sink | Incident response |
| Retention/hold review freshness | Valid reviewed exceptions / active holds | Hold không permanent bypass |
| Rollback readiness | Tests passing current-rights restore / executed scenarios | One drill not universal |
| Authorized workflow correctness | Critical user journeys correct post-migration | No deny-all shortcuts |
| Unknown copy exposure | Copies not observed or unowned / discovered copies | Không ẩn khỏi dashboard |

### 33.1. Ví dụ số học với những tập không trùng nhau

Giả sử **120.000 unique legacy customer records được đánh giá** trong cùng source snapshot:
- **72.000** được duyệt cho minimum serving target.
- **18.000** thuộc valid restricted archive/hold schedule.
- **24.000** không còn cần cho target và được **exclude** theo policy.
- **6.000** còn **UNKNOWN/review** do thiếu owner/anchor/rights.

Tổng = 72.000 + 18.000 + 24.000 + 6.000 = **120.000**.

Chỉ có **114.000/120.000 = 95%** có decision trong ba nhóm rõ (serving/archive/exclude); **6.000/120.000 = 5%** phải review. Không báo “100% migrated” vì archive/excluded/unknown không được nạp normal target.

### 33.2. Ví dụ field-level minimization

Một record class nguồn có **40 fields**, target approved 12, restricted archive cần 5 fields bổ sung cho nghĩa vụ riêng; **23 fields không cần** trong hai paths giả định các tập không chồng. Báo **12 serving, 5 archive-only, 23 excluded**. Không gộp 17 thành target operational fields.

### 33.3. Bảo toàn nghiệp vụ

Nếu bỏ customer phone trong status-only event, gửi trạng thái đơn vẫn chạy đúng. Nếu bỏ phone khỏi carrier delivery task có quyền hợp lệ, workflow có thể fail. **Minimization effectiveness** phải đo cùng **delivery/business correctness**, không tính bytes giảm như mục tiêu duy nhất.

### 33.4. Acknowledge uncertainty

Một external processor chỉ cung cấp contract attestation mà chưa thể list remote backups: báo **EXTERNAL_ATTESTED và UNKNOWN_RESIDUAL**, không 100% global disposal.

## 34. Ma trận kiểm thử âm/dương cho data minimization migration

Test suite cần bao phủ **phân loại, lựa chọn scope, transform, extract, target load, CDC, access, cutover, rollback, staging disposal và copy propagation**. Tất cả dữ liệu thử nên **synthetic, không có credentials hợp lệ và không được đưa real personal data ra khỏi boundary được duyệt**.

| ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Không có approved migration goal | Không extract |
| T02 | Source class chưa có owner | UNKNOWN/review |
| T03 | Field mới không thuộc allowlist | Reject/quarantine, not passthrough |
| T04 | Developer dùng SELECT * thay projection | Policy/contract test FAIL |
| T05 | Extra JSON path chứa ID scan | Nested classification review |
| T06 | Migrate active customer với minimum fields | Pass and verify serving |
| T07 | Migrate full profile chỉ vì table source có | FAIL overcollection |
| T08 | Inactive record còn business contract hiệu lực | Approved lifecycle evaluation |
| T09 | Legacy ACTIVE flag nhưng contract hết purpose | Exclude/review |
| T10 | Missing trusted anchor | UNKNOWN, no arbitrary due |
| T11 | Target created_at=now thay source retention anchor | FAIL |
| T12 | Valid original anchor + rule version được giữ | PASS |
| T13 | Expired session token nằm trong mapping | Exclude/revoke |
| T14 | Production plaintext password chuẩn bị vào target | Block and credential redesign |
| T15 | Active external API credential trong CI dump | Incident/revoke assessment |
| T16 | Privileged user phê duyệt full history không purpose | Deny/seek exact scope |
| T17 | Valid invoice legal hold | Restricted preservation |
| T18 | Hold chỉ invoice nhưng giữ toàn profile | FAIL overbroad |
| T19 | Hold thiếu approver/review/scope | REVIEW, no destructive action |
| T20 | Hold mới issue trong cleanup | Recheck and fence deletion |
| T21 | Hold release sau cutoff | Recompute applicable state |
| T22 | Subject erasure trong snapshot window | Ledger blocks serving |
| T23 | Old CDC upsert sau new delete | No resurrection |
| T24 | Duplicate CDC event/retry | Idempotent target |
| T25 | CDC out-of-order source versions | Version fencing |
| T26 | CDC log gap | Reconcile/pause cutover |
| T27 | Full before/after CDC event mang ID document | Payload policy review |
| T28 | Status-only event chỉ có required code/ref | Pass producer minimization |
| T29 | Retry làm reset event retention anchor | FAIL |
| T30 | DLQ raw CustomerEntity không owner/TTL | Coverage/retention incident |
| T31 | Kafka tombstone được gửi nhưng vector copy còn | Pending downstream |
| T32 | Source deleted current row, archive table còn | Separate archive state |
| T33 | Source ID trùng ở tenant khác | Tenant-scoped stable keys |
| T34 | Target FK orphan sau row filtering | Fail reconciliation |
| T35 | Target joins orders với wrong customer | Referential/tenant FAIL |
| T36 | Legacy duplicate customer email | Human/approved merge review |
| T37 | Token mapping shared toàn tổ chức | Linkability review |
| T38 | Token resolver vault readable mọi developer | IAM FAIL |
| T39 | Hash email được gắn anonymous mặc định | Classification FAIL |
| T40 | Approved aggregate có small-group inference | Reidentification review |
| T41 | Identity scan body excluded, filename chứa số ID | Metadata leak FAIL |
| T42 | PDF black overlay giữ text OCR | Redaction FAIL |
| T43 | Proper PDF redaction removes hidden layers | Positive when verified |
| T44 | Object current deleted, noncurrent version còn | Separate copy inventory |
| T45 | Object lock hold hợp lệ | Preserve restricted |
| T46 | Object lifecycle configured nhưng job không chạy | Runtime verification FAIL |
| T47 | Multipart upload tạm chưa được aborted | Orphan-copy finding |
| T48 | Source dataset được compress sang ZIP không inspect được | UNKNOWN, no “clean” |
| T49 | ETL logger ghi rejected raw row | Telemetry privacy FAIL |
| T50 | Safe error code + counts only | PASS |
| T51 | SQL bind variables vào trace | FAIL |
| T52 | Metrics label là raw email | FAIL |
| T53 | Signed object URL được paste vào ticket | Review/revoke/scope incident |
| T54 | ETL runner fail, finally cleanup không chạy | Independent janitor check |
| T55 | Cleanup wildcard xóa folders khác | Deny unsafe scope |
| T56 | Stage TTL config tồn tại, versioned copies còn | No VERIFIED global status |
| T57 | Stage restricted IAM owner/key/access verified | Positive staging gate |
| T58 | Raw production database copy sang dev rồi mới mask | FAIL boundary |
| T59 | Synthetic fixtures giữ relationship patterns | Positive test readiness |
| T60 | CI artifacts chứa real screenshot | Misplaced sensitive copy |
| T61 | Docker container xóa nhưng named volume còn | Copy residual |
| T62 | Git working tree clean nhưng LFS/history chứa PII | Residual scope |
| T63 | AI support tool nhận full CustomerEntity | FAIL |
| T64 | AI tool projection chỉ approved status | PASS |
| T65 | RAG vector/source chunk còn deleted subject | Fail current rights |
| T66 | Reindex từ old corpus resurrect data | Filter with deletion ledger |
| T67 | Model gateway fallback sang unapproved provider | Block/review |
| T68 | “No training” được hiểu là no provider retention | Invalid assumption |
| T69 | CRM SaaS có import raw file sau cutover | Vendor disposition follow-up |
| T70 | Vendor HTTP 202 nhận delete request | ACK only |
| T71 | Subprocessor mới mà inventory không có | Recipient review |
| T72 | Cloud region thay giữa retry | Block if unapproved |
| T73 | Backup snapshot chứa old raw profile | Govern DR/retention |
| T74 | DR restore phục hồi deleted subject | FAIL ledger replay |
| T75 | DR restore áp current ACL/deletion before serve | Positive restore |
| T76 | Rollback khôi phục revoked token | FAIL |
| T77 | Rollback giữ valid invoice evidence nhưng deny normal read | Positive restricted preservation |
| T78 | Target loader báo success, actual rows sai tenant | Fail post-load verification |
| T79 | Row counts trùng nhưng field names/values sai | Contract/semantic FAIL |
| T80 | Reconciled business facts và excluded fields absent | Positive scoped proof |
| T81 | Source schema/version drift mid-run | Stop/replan |
| T82 | Data owner thay mục đích giữa plan và action | Re-evaluate authorization |
| T83 | Source deleted_at flag sai với authoritative ledger | Trusted ledger wins |
| T84 | Customer corrected source during dual-write | Current-version conflict handling |
| T85 | Approved serving data thiếu field tối thiểu làm task fail | Business utility FAIL |
| T86 | Migration chuyển thêm field chỉ vì UI trống | Must approve purpose |
| T87 | Scanner không đọc được legacy BLOB | UNKNOWN, not clean |
| T88 | New unowned bucket không tính coverage | Fail inventory completeness |
| T89 | Event audit lưu raw key để prove mismatch | FAIL evidence minimization |
| T90 | Safe metadata evidence với current scope/version | Positive audit |
| T91 | 72k serving +18k held+24k exclude+6k unknown | 120k total, 5% unknown |
| T92 | Archive preserved counted as normal migrated | KPI FAIL |
| T93 | Duplicate run counted as additional selected rows | Dedup |
| T94 | Purge worker tries to delete other tenant staging | Reject scoped identity |
| T95 | Rights check occurs only at snapshot, not cutover | Stale authority FAIL |
| T96 | Policy/PEP records have current version | Positive cutover evidence |
| T97 | 500 error leaks raw row into logs | Fail-safe logging |
| T98 | Partial stream emission raw before redaction | Block at upstream boundary |
| T99 | Approved raw carrier handoff with exact task | Allowed scoped processing |
| T100 | Client supplies classification=PUBLIC override | Ignore/deny |
| T101 | Access to archived raw evidence without case grant | DENY |
| T102 | Old backup copied to public analytics during restore | FAIL |
| T103 | Unknown vendor disposal state changed to VERIFIED by ACK | Evidence FAIL |
| T104 | All selected data correct, unknown copies remain | Report pending; do not claim global done |
| T105 | Monitoring sensor permission denied | UNKNOWN rather than 0 finding |
| T106 | Copy inventory missing noncurrent versions | Coverage FAIL |
| T107 | Plaintext secret in migration configuration | Prevent/rotate |
| T108 | Token vault encryption but resolver too broad | Least-privilege FAIL |
| T109 | Two roles get same full data in target after merge | Authorization matrix FAIL |
| T110 | Shadow read writes raw diff to monitoring | FAIL |
| T111 | Canaries use synthetic/minimal user journeys | Positive |
| T112 | 100% row count but negative privacy tests fail | Cutover blocked |
| T113 | Client offline cache kept raw pre-cutover | Residual-copy limitation |
| T114 | Post-cutover data subject correction reaches both stores | Positive rights propagation |
| T115 | Archive retention clock reset by load date | FAIL |
| T116 | Expired access grant remains after project | Revoke and audit |
| T117 | Valid backup dependency acknowledged and restricted | Authorized preservation |
| T118 | Exception has no owner/end/review date | Governance FAIL |
| T119 | Temporary DB with masked data still linkable | Sensitive lifecycle continues |
| T120 | New cloud analytics feature starts raw logging | Change-trigger policy review |

### 34.1. Tổ chức test cases theo lớp

- **Policy/data contract:** owner, purpose, category, field/row allowlist.
- **Security/permissions:** source/target auth, tenant, recipient, secrets.
- **Correctness:** keys, references, state transitions, version ordering.
- **Privacy and minimization:** unwanted fields/rows absent, transformations, masking.
- **Pipeline and failure modes:** retries, DLQ, staging, logs, unsupported data.
- **Lifecycle:** hold, retention anchors, erasure, archive, backup, restoration.
- **Evidence and governance:** current version, unknown coverage, vendor attestation.

### 34.2. Tập synthetic reference data

Tạo fixtures đa tenant, customer ACTIVE/CLOSED, case under hold, deleted subject, corrected record, old snapshot, invalid secret-shaped string, Unicode names/addresses, PDF with hidden text, nested JSON, OCR/ZIP unsupported, object versions và provider mock ACK. Các credential phải **vô hiệu thật**, không có tokens production.

### 34.3. Negative assertions là bắt buộc

Đừng chỉ kiểm selected rows có trong target. Cần test **records/fields lẽ ra không tồn tại có thật sự vắng mặt** tại source-output, ETL transport, staging, target, logs, exports, AI/BI, restored service và external copies có thể quan sát.

### 34.4. Không claim kiểm đủ estate từ test suite

120 tests pass không có nghĩa **mọi tenant, vendor backup, hidden file version hoặc legacy unknown source** đều sạch. Báo scope, supported formats, effective permissions, test method, untested/unknown paths và evidence age.

## 35. Governance: người quyết định dữ liệu nào được chuyển

Chương trình minimization không thể chỉ do Data Engineering chọn theo độ thuận tiện. Các bên có thể có mục tiêu khác nhau: data owner cần đúng business facts, Privacy muốn đúng purpose, Records có retention/hold, Security cần least privilege, Ops cần rollback.

| Vai trò | Trách nhiệm |
| --- | --- |
| Data Owner | Phê duyệt purpose, minimum viable record classes và fields |
| Data Steward | Inventory, provenance, classification, source-to-copy graph |
| Records/Legal/Privacy | Retention schedules, rights, lawful processing, holds và recipient review |
| Business/Product Owner | Functional requirements, critical workflows, accept business mapping |
| Migration Architect | Source/target schema, pipeline boundaries, CDC/rollback strategy |
| Source System Owner | Data authority, existing access, source consistency, export boundary |
| Target System Owner | Minimal serving schema, IAM, retention, query behavior |
| Data Engineering | ETL/CDC, projection, transformation, reconciliation |
| DB/Storage Administrator | Transactions, backups, object versions, locks, restores |
| IAM/Security | Scoped identities/credentials, logging, incident response |
| Cloud/Platform/SRE | Region/network restrictions, staging cleanup, runtime observability |
| AI/Analytics Owner | Derived datasets, RAG/embeddings, purpose-specific constraints |
| Vendor/Procurement | SaaS processor/subprocessor contracts và deletion evidence |
| QA/Assurance | Independent positive/negative tests, cutover gates |
| Cutover Commander | Decision timeline, rollback trigger, approvals và audit |

### 35.1. Approve trước extract, không sau khi raw đã chuyển

Nếu raw contact được upload vào unapproved cloud account rồi mới hỏi Data Owner “có cần không?”, đã tạo transfer không được kiểm soát. Approval gắn **source class, field/row rule, recipient, account/region và run/version** trước execution.

### 35.2. Exceptions cần owner, deadline và scope

Có thể cần một raw copy để xử lý bug dữ liệu nghiêm trọng. Ngoại lệ phải có **reason, exact records/categories, location, actor, duration, protections, disposal and readback**. Không biến exception một lần thành unlimited production dump access.

### 35.3. Change triggers

- Source hoặc target thêm field/cột/JSON path nhạy cảm.
- Hợp đồng/mục đích dịch vụ thay đổi, data owner đổi.
- Thêm vendor/processor/subprocessor/region/AI model.
- Retention, legal hold hoặc rights status thay đổi.
- CDC dual-write/replay conflict, schema version drift.
- New test copy, import failure, unowned temp files.
- Thay backout/cutover window hoặc backup policy.
- Negative privacy assertion FAIL, incident discovered.
- Legacy source decommission plan thay đổi.

### 35.4. Không che tình trạng UNKNOWN

Một 5% missing owner/rights trong migration population phải có **owner and review/containment plan**. Không xóa những rows này để làm report xanh; có thể trì hoãn chuyển record class hoặc dùng restricted validation theo thẩm quyền.

### 35.5. Evidence retention cũng có chính sách

Cutover reports có thể cần lưu lâu để audit, nhưng không nên lưu full customer rows. Thiết kế **metadata-only evidence, scoped safe refs, versioned rule, signed/controlled access và retention/hold**.

## 36. Kế hoạch triển khai migration theo giai đoạn

### 36.1. Giai đoạn 0 — Khởi tạo governance và phạm vi

1. Đặt business goal, user journeys, service/recipient boundaries.
2. Chỉ định Data Owner, Security, Privacy/Records, Engineering, Ops và approval gates.
3. Xây inventory nguồn/bản sao và classification/category trust.
4. Duyệt minimum viable **record classes, field maps, row selectors, historical archive**.
5. Phân loại **migration-for-serving, restricted preservation, exclude, unknown review**.
6. Đăng ký processor/region, key and credential scopes.
7. Xác định source-of-truth rights/deletion/hold ledger, retention anchors.
8. Ghi rollback/cutover restrictions trước dry run.

### 36.2. Giai đoạn 1 — Profile và dry-run

1. Schema profiling và safe counts/aggregations tại nguồn.
2. Tạo synthetic fixtures đủ functional/edge cases.
3. Build source-side projection, output schema/JSON path allowlist.
4. Test authorization for exact tenants/record classes.
5. Transform/mask/tokenize trong boundary được phê duyệt.
6. Chạy dry-run restricted, scope-limited và idempotent.
7. Kiểm positive business invariants và negative privacy assertions.
8. Ghi staging run IDs, copy inventory/expiry và clean after run.

### 36.3. Giai đoạn 2 — Initial snapshot và CDC

1. Chốt source schema, policy version, selection/retention plan.
2. Thiết lập **consistent snapshot watermark** và approved partitions.
3. Extract minimal fields/rows, encrypt and restrict transit.
4. Load idempotently với source-version/tenant constraints.
5. Bật CDC projection cho đúng fields và consumers.
6. Apply current deletion/restriction ledger trước updates.
7. Monitor lag/DLQ/gaps, no raw payload logs.
8. Reconcile per partition/copy/rights and pause on policy drift.

### 36.4. Giai đoạn 3 — Canary, cutover và rollback readiness

1. Canary theo authorized segments, không broadcast raw samples.
2. Test normal API/export/AI/BI role policies.
3. Verify business record counts, relationships, balances và decisions.
4. Verify excluded sensitive fields/expired records not serving.
5. Verify hold/archive restrictions, current rights and anti-resurrection.
6. Review staging/backup/external copy evidence and gaps.
7. Test restricted restore/replay using current ledgers.
8. Data Owner/Engineering/Security/Privacy sign-off; execute cutover with rollback triggers.

### 36.5. Giai đoạn 4 — Post-cutover assurance và decommission

1. Kiểm live serving/egress một lần nữa, theo source/category/sink.
2. Duy trì rights/hold/deletion propagation cho cả two estates khi cần.
3. Dispose run-specific staging, failed job artifacts và expired credentials.
4. Thu hồi access cho consultants/migration service accounts.
5. Tắt legacy replication/export routes chưa được approved.
6. Giữ approved restricted archives/backups theo schedule; không mass delete.
7. Gửi processor disposal requests và track confirmations/unknown.
8. Decommission legacy sources sau đúng approval/copy/hold gates.
9. Báo closure có **VERIFIED, PRESERVED, PENDING, UNKNOWN**, owner và deadlines.
10. Chuyển continuous monitoring sang service ownership, không bỏ khi project đóng.

### 36.6. Dấu hiệu cần dừng rollout

Phát hiện **unapproved raw transfer, cross-tenant read, deletion resurrection, orphan invoice relationship quan trọng, valid hold threatened, live secrets in logs, unexplained copy to vendor/region** hoặc irreversible cleanup không có scope. Dừng relevant cohort/action, contain và review; không đẩy tiếp rồi đợi hậu kiểm.

## 37. Case study: chuyển CRM và support sang cloud mà không mang theo dữ liệu thừa

### 37.1. Bối cảnh

Một nền tảng bán lẻ chuyển **legacy CRM và support system** sang cloud customer service mới. Hệ nguồn có PostgreSQL, object storage cho ID scans, Kafka event log, logs/SIEM, test database, reporting warehouse, AI customer support và carrier SaaS. Source đã tồn tại nhiều năm, lẫn:
- Current active customer/contract records.
- Closed support cases chứa free text và screenshots.
- Invoice/payment references và disputes có preservation requirements.
- Identity scans từng dùng KYC nhưng không còn cần cho normal user journey.
- Old refresh tokens/password hashes từ identity provider cũ.
- Staging CSV từ các đợt migration rehearsal trước.
- Kafka DLQ payload chứa full CustomerEntity.
- Analytics raw exports, model prompt traces, backups và old object versions.

Product team muốn “copy toàn DB để khỏi mất thông tin”, còn platform dự tính chuyển dữ liệu bằng nightly full dump. Data owner nhận ra phương án đó **mang dữ liệu nhạy đến new cloud, test region và vendor logs** dù app mới chỉ cần một phần.

### 37.2. Số liệu minh họa và quyết định

| Record category | Số records | Quyết định |
| --- | ---: | --- |
| Current active service needs | 72.000 | Migrate minimum serving fields |
| Valid billing/dispute archival scope | 18.000 | Preserve restricted archive |
| No current target purpose | 24.000 | Exclude target; source lifecycle per policy |
| Unknown owner/anchor/rights | 6.000 | Restricted review, do not auto-export |
| **Tổng** | **120.000** | Một as-of snapshot |

Các nhóm được thiết kế **không chồng nhau** để minh họa; trong thực tế có thể một entity có nhiều record classes, nên unit phải chọn rõ. 114.000/120.000 = **95% decision coverage**, 5% pending review. Không báo “95% records migrated”: serving target chỉ có **72.000** selected records, archive **18.000** thuộc path khác.

### 37.3. Migration pipeline đã sửa

~~~mermaid
flowchart TD
    SRC[(Legacy CRM and service records)] --> CAT[Inventory category purpose owner]
    CAT --> RIGHTS[Current rights hold and retention review]
    RIGHTS --> SELECT{Required for serving?}
    SELECT -->|Yes and authorized| PROJ[Minimal fields and active rows]
    SELECT -->|Scoped evidence| ARCH[(Restricted archive)]
    SELECT -->|No purpose| EXCL[Exclude and handle source lifecycle]
    SELECT -->|Unknown| REVIEW[Restricted human review]
    PROJ --> ETL[Encrypted run-scoped ETL staging]
    ETL --> TARGET[(Minimal target DTO and data store)]
    SRC --> CDC[Minimal event and deletion ledger]
    CDC --> TARGET
    TARGET --> VERIFY[Business and privacy negative tests]
    VERIFY --> CUT[Approval and cutover]
    CUT --> DISPOSE[Staging and credential disposition]
    CUT --> DR[DR restore with current rights recheck]
    DISPOSE --> REPORT[Verified pending held unknown]
    DR --> REPORT
~~~

### 37.4. Mapping thực tế

| Source field/copy | Lựa chọn mới | Lý do |
| --- | --- | --- |
| Customer status | Target status | Critical service journey |
| Contact phone | Scoped contact service only | Delivery/support với approval |
| General notes free text | Active minimal case summary | Tránh raw historical PII |
| ID scan | Not in normal target; hold/archive review | Không cần cho service core |
| Old reset token | Exclude/revoke | Không tiếp tục authentication cũ |
| Payment reference | Scoped billing ref | Không cần raw instrument |
| Full Kafka CustomerEntity | Minimal status event + safe ref | Consumer không cần contact |
| SIEM full HTTP body | Safe structured event | Ngăn copy raw lúc migration |
| AI tool full profile | Authorized minimal query/projection | Không gửi dữ liệu thừa model |
| CI production dump | Synthetic fixtures | Không nhân PII sang test |
| Vendor carrier CSV | Field allowlist/expiry/copy ledger | Giới hạn recipient/retention |
| Source snapshot | Restricted backup with approved schedule | DR/legal constraints riêng |

### 37.5. Một lỗi được phát hiện trong dry-run

Nightly migration chạy đúng field projection nhưng **exception handler ghi nguyên rejected JSON** vào cloud APM khi parser gặp Unicode. Thế là sensitive raw contact đã đến **external observability processor**, dù target DTO không chứa. Team sửa bằng **safe error codes/field path, source-side structured logging**, rotate credentials nếu có secrets và xem xét provider copy handling theo contract. Một migration không thể coi đạt chỉ từ schema target.

### 37.6. Race ở CDC

Một customer được xóa hợp lệ sau snapshot nhưng trước cutover; một delayed update từ Kafka đến sau delete. Nếu target “last message wins”, hồ sơ có thể trở lại. Team bổ sung **current deletion ledger, source-version fencing, tombstone propagation và after-replay negative test**. Cutover chỉ pass khi deleted subject không còn đọc qua normal API/search.

### 37.7. Rollback và legal hold

Một invoice dispute có valid hold cần preserved nhưng không nên nằm trong normal customer API. Khi rehearsal restore snapshot, các archived invoices được đưa vào **restricted evidence store**, và runtime giữ current tenant/rights access. Không copy nguyên hold dataset sang analytics để tiện debug.

### 37.8. Báo cáo closure mẫu

“Trong phạm vi 120.000 records của snapshot đã xác minh, 72.000 được chọn phục vụ, 18.000 được bảo tồn theo đúng restricted archive, 24.000 không đưa vào target và 6.000 cần review. Field/row mapping, CDC replay và normal API negative tests đã pass trên các partitions được kiểm; staging hiện có bản sao đã disposed verified và một nhóm provider backups pending confirmation. Các source retention/hold và vendor residuals tiếp tục được theo dõi; project không tuyên bố mọi byte đã được xóa khỏi mọi nơi.”

Báo cáo này **tách business outcomes, privacy negative proofs và unresolved copies**, tránh câu “đã chuyển toàn bộ an toàn” không có bằng chứng.

## 38. Bài tập thực hành và đáp án định hướng

### 38.1. Bối cảnh bài tập

Bạn là kỹ sư bảo mật và Data Platform tham gia chuyển một hệ thống **learning platform** từ monolith Java/Spring Boot với PostgreSQL và file storage sang kiến trúc microservices/cloud. Nguồn có:

- **A — Student profiles:** email, phone, ngày sinh, identity evidence, marketing preferences.
- **B — Enrollments:** course, progress, completion/cancellation status.
- **C — Billing:** invoice, refund, payment method references, dispute evidence.
- **D — Support:** tickets, chat attachments, screenshots, internal notes.
- **E — Identity:** password hashes, refresh tokens, login events, access grants.
- **F — Messaging:** Kafka full-record events, retries, DLQ, CDC snapshots.
- **G — Analytics:** raw activity lake, cohorts, progress features và BI exports.
- **H — AI tutor:** RAG chunks, embeddings, prompt/tool traces, agent memory.
- **I — Development:** local test DB, CI artifacts, synthetic fixtures, old raw dump.
- **J — SaaS/DR:** CRM, observability vendor, external storage, cloud backups.

Mục tiêu hệ mới là **hiển thị khóa học/entitlement đang hiệu lực, phục vụ support cases đang mở và truy xuất hóa đơn theo quyền**. Một **legal hold** chỉ áp cho một invoice dispute có thẩm quyền; một student đã có valid deletion request và old snapshot vẫn chứa profile của họ. Dự án dự kiến full snapshot, CDC catch-up, canary, cutover và rollback window.

### 38.2. Yêu cầu

1. Xác định chính xác các **mục đích nghiệp vụ được phê duyệt** và những mục đích không tự đi theo migration.
2. Lập **source-to-copy graph** A–J, đánh dấu raw, derived, unknown, backups và processors.
3. Gắn **owner, category, label, retention anchor và purpose** cho từng record class.
4. Chọn dữ liệu **MIGRATE_FOR_SERVING, PRESERVE_RESTRICTED, EXCLUDE hoặc REVIEW_UNKNOWN**.
5. Thiết kế minimum viable schema cho StudentProfile, Enrollment và SupportCase.
6. Giải thích tại sao không copy toàn bảng StudentEntity và StudentSupportNote.
7. Viết **field allowlist** cho status-only Kafka event.
8. Thiết kế **row selection** theo active enrollment và trusted lifecycle state.
9. Giữ referential integrity khi không chuyển toàn profile legacy.
10. Phân biệt **static masking, pseudonymization, tokenization và synthetic data** cho test.
11. Đề xuất cách hạn chế linkability của student token across purposes.
12. Chọn trust boundary để **mask/redact trước khi export** sang vendor/test.
13. Thiết kế **source extract → staging → transform → target** không giữ raw sidecars.
14. Tạo registry cho **staging object versions, temp tables, DLQ và CI artifacts**.
15. Thiết kế safe logs/metrics của migration không chứa real email, phone, token.
16. Dùng CDC source-version và deletion ledger chặn late update resurrection.
17. Thiết kế **hold-aware restricted archive** chỉ cho invoice dispute.
18. Bảo toàn **original retention anchor**, không lấy target loaded_at.
19. Lập cutover gates với **positive business và negative privacy assertions**.
20. Thiết kế rollback rehearsal reapply current rights/holds/deletes.
21. Tính các tỷ lệ decision coverage theo bộ số 120.000 records ở phần 33.
22. Phân biệt **transferred, loaded ACK, reconciled và verified serving**.
23. Đề xuất evidence states cho SaaS provider deletion/return workflow.
24. Đưa ra ít nhất **25 negative tests và 10 positive tests** từ ma trận phần 34.
25. Viết báo cáo closure nêu **verified in scope, restricted preservation, pending và unknown**.

### 38.3. Đáp án và phân tích định hướng

**Câu 1–5:** App mới chỉ cần **identities/entitlements đủ dùng, enrollment progress theo approved service purpose, active case summaries và billing refs**. Sensitive identity documents không tự phục vụ core target; invoices/hold evidence có thể ở restricted archive riêng. Target schema cần **tenant-safe IDs, source versions, current authorization, original lifecycle anchors** và controlled contact projection.

**Câu 6–9:** Không copy Customer/StudentEntity vì payload có **old preferences, raw attachments, sensitive categories và unused fields**. Kafka event chỉ cần **enrollment_safe_ref, state_code, occurred_at, source_version** nếu consumers thật sự chỉ cần trạng thái. Parent-child integrity dùng **safe ref và tenant composite constraints**; missing related parent dẫn đến review thay vì copy full profile.

**Câu 10–15:** Synthetic-first trong CI; nếu có approved static masking, thực hiện ở **restricted source/trust boundary trước export**. Tokenization có vault/lookup controls và purpose-scoped mapping. Logs chỉ ghi **run/partition refs, counts, field category, decisions, policy version**, không raw rejected JSON. Staging cần owner, permissions, expiry, independent cleanup và noncurrent-version handling.

**Câu 16–20:** Sau valid student deletion, CDC upsert cũ phải **bị từ chối** dựa current deletion/source-version ledger. Legal hold invoice chỉ preservation đúng hồ sơ; không cho AI/marketing. Migration date không reset retention clock. Cutover test cả **correct serving values** và **excluded sensitive fields/subjects không tồn tại hoặc không được phục vụ**; rollback áp rights hiện tại trước bật API.

**Câu 21:** Với **120.000** records: serving 72.000 (**60%**), restricted archive 18.000 (**15%**), exclude 24.000 (**20%**), unknown 6.000 (**5%**). Tỷ lệ có quyết định rõ và policy path = **114.000/120.000 = 95%**; không gọi 95% là rows migrated. Percentages là kết quả ví dụ, không phải target KPI/retention bắt buộc.

**Câu 22–25:** LOADED_ACK chỉ có nghĩa accepted; cần **reconciliation, negative proof, live authorization query, staging cleanup**. Provider receipt/attestation không là global physical erase. Báo outcomes theo **system/copy/region/tenant scope, method, checked_at và known residuals**, không suy mọi nguồn đều sạch.

### 38.4. Gợi ý rubric chấm bài

| Tiêu chí | Trọng tâm |
| --- | --- |
| Mục đích và tính hợp lệ | Có business tasks cụ thể, phân quyền approved |
| Inventory/lineage | Có nguồn, copies, recipients, unknown |
| Field/row minimization | Allowlist có category, original anchor |
| Correctness | Referential/financial/identity invariants được kiểm |
| Security | Tenant, raw secrets, cloud/third-party IAM |
| Lifecycle | Holds, rights, deletion, retention, rollback |
| Verification | Positive/negative proofs, evidence scope |
| Governance | Owners, review, exceptions, transparency |
| Practicality | Vẫn đáp ứng legitimate service workflows |

Học viên không cần dùng số lượng trường/bản ghi càng thấp càng tốt bằng mọi giá; cần chứng minh **trường nào cần, ai có quyền, tại sao đủ dùng và những bản không cần đã được kiểm soát**.

## 39. Các hiểu lầm và anti-pattern trong migration

| Hiểu lầm | Vì sao sai | Cách làm đúng |
| --- | --- | --- |
| “Migrate là copy nguyên rồi tối ưu sau.” | Raw đã tới staging/recipient ngoài scope | Allowlist và source projection trước extract |
| “Đã có encryption nên không cần minimization.” | Bên có key vẫn đọc raw | Separate confidentiality + purpose |
| “Đích có quota lớn nên cứ giữ thêm.” | Storage cost không là legal/purpose justification | Only needed records/copies |
| “Một bảng có 30 fields thì migrate đủ 30.” | Old/unused fields thường nhiều | Field-contract by task |
| “Đặt tên extra_json để giữ mọi thứ.” | Bypass category/schema control | Unknown fields reject/review |
| “Không có PII trong UI là đủ.” | API/log/export/AI vẫn có thể raw | Egress tests |
| “SELECT * nhanh hơn mà vẫn an toàn.” | Transport/staging đã nhận field thừa | Query projection |
| “Chỉ lọc rows tại target.” | Source dump/staging còn bản raw | Filter as close to source as possible |
| “Deleted_at IS NULL bảo đảm quyền hiện tại.” | CDC/replay/rights events khác | Authoritative current ledger |
| “Không còn user trong UI nghĩa đã xóa.” | Archives/backups/derivatives còn | Per-copy lifecycle |
| “Record đã soft-delete không cần quản lý.” | Retention/holds vẫn còn | State-specific policy |
| “Migrate date là retention anchor mới.” | Reset lawful clock sai | Preserve business anchor |
| “Legal hold giữ mọi dữ liệu của subject.” | Có case/record scope | Restricted preservation |
| “Hold cho phép dùng normal app.” | Preservation khác serving | Separate archive and IAM |
| “Unowned dataset thì bỏ khỏi inventory.” | Che blind spot | UNKNOWN with owner follow-up |
| “Encrypted archive không scan được là clean.” | Không đủ visibility | Restricted review |
| “Hash email là anonymous.” | Có thể dictionary-match/linkable | Purpose-scoped protection |
| “Tokenization không cần quản vault.” | Resolver là điểm tái định danh | Least privilege and audit |
| “Mask sau khi copy sang dev là đủ.” | Đã tạo raw production copy | Synthetic or source-side mask |
| “Tên sample.csv nghĩa synthetic.” | Filename không chứng minh dữ liệu | Provenance check |
| “Copy công ty sang personal drive để debug không sao.” | Unauthorized transfer | Approved environment |
| “Lỗi ETL cần log full row.” | Tạo PII copy thứ hai | Safe error metadata |
| “Metric labels có thể chứa email.” | Time series thành identity data store | Minimal low-cardinality labels |
| “Kafka topic mới được encryption nghĩa payload phù hợp.” | Encrypted transport không hạn recipients | Minimal event schema |
| “DLQ chỉ chứa lỗi nên không cần retention.” | Poison events vẫn có raw PII | Owner/TTL/review |
| “Retry được reset ngày giữ.” | Business purpose/clock không đổi | Original anchor |
| “Tombstone xóa tất cả consumers.” | Replicas/state/backup có copies | Reconcile all sinks |
| “Row counts match là migration đúng.” | Sai field, tenant, purpose | Semantic/negative tests |
| “Mọi source id trùng nghĩa cùng người.” | Multi-tenant/duplicate identities | Scoped matching |
| “Missing FK cứ copy full parent để sửa.” | Overcollection | Minimum parent/ref or review |
| “Dùng analytics raw dump để test performance.” | Dev/test privacy risk | Synthetic workloads |
| “OpenAI/model output không lộ PII nghĩa input an toàn.” | Model/tool đã nhận raw | Minimize before provider egress |
| “Embeddings tự vô danh.” | Linkability/source metadata | Classification+lineage |
| “Không dùng provider train nghĩa không retention.” | Provider logs/caches khác training | Verify tenant/feature terms |
| “Object current deleted nghĩa mọi version bị xóa.” | Versions/backups/replicas còn | Store-aware evidence |
| “PDF tô đen là redact hoàn toàn.” | Hidden text layer còn | True redaction and byte checks |
| “Cutover là chỉ đổi route traffic.” | Rights/holds/access/drift chưa được test | Multi-dimensional gates |
| “Rollback khôi phục permissions an toàn.” | Snapshot có old grants/records | Current ledger revalidation |
| “One-time rollback snapshot được giữ vô hạn.” | Extra retention không có purpose | Approved expiration/disposition |
| “Quét được 100% fields nghĩa 100% assets.” | Legacy/processor paths còn | Coverage denominator |
| “Không thấy leak tức không có leak.” | Sensor blind spots | UNKNOWN visibility |
| “HTTP 200 của vendor chứng minh xóa sạch.” | ACK không là physical proof | Evidence level and follow-up |
| “Decommission xong không cần xử lý legacy copy.” | Backups/contractor disks còn | Copy disposition registry |
| “Dùng một service admin key cho mọi job dễ nhất.” | Blast radius và source access lớn | Split least-privileged identities |
| “KPI bytes transferred ít là đủ.” | Có thể mất data hợp lệ, còn secret | Business correctness + risk |
| “UNKNOWN rows có thể bỏ khỏi báo cáo.” | Denominator bị game | Record review backlog |
| “Chỉ cần 100% positive tests.” | Unnecessary data vẫn được copy | Negative privacy assertions |
| “Không cần versioning schema/policy.” | Drift gây raw passthrough | Pinned contracts and review |
| “Delete success là global erasure.” | Historical/external copies | Scoped readback |
| “Một hold release tức mở normal access.” | Purpose/authorization vẫn cần | Re-evaluate policy |
| “Mọi historical invoice phải sang transactional DB.” | Serving khác evidence | Restricted archive |
| “Càng nhiều data migrate, càng chắc chắn.” | Attack surface và obligations lớn hơn | Minimum viable verified data |

### 39.1. Câu hỏi tự kiểm

**Có nên copy toàn customer table rồi mask trong target?** Không mặc định. Nếu raw copy đi qua transport/staging/processor trái scope, masking tại target đến quá muộn. **Có nên xóa invoice bị legal hold để giảm dữ liệu?** Không: bảo tồn có scope, restricted access, review. **Có được dùng old snapshot để rollback sau khi subject đã bị xóa hợp lệ?** Chỉ nếu revalidate current rights/deletion/holds trước khi cho phục vụ; không hồi sinh dữ liệu cũ.

### 39.2. Điểm cân bằng

Data minimization là **giữ đủ dữ liệu có quyền và cần cho nhiệm vụ**, không phải chỉ giảm tỷ lệ phần trăm bytes. Người học nên suy luận theo **purpose, authorized actor, record class, source version, accuracy, retention, copying risk và lifecycle evidence**.

## 40. Checklist triển khai và tổng kết

### 40.1. Checklist trước migration

- [ ] Business goal, downstream tasks và processing purpose đã được owner duyệt.
- [ ] Source/target/recipient/region và processor/subprocessor được ghi đúng.
- [ ] Có inventory **tables, fields, rows, JSON/BLOB, objects, logs, events, backups**.
- [ ] Sensitive categories/labels có provenance; UNKNOWN không mặc định PUBLIC.
- [ ] Có owner/steward cho từng asset/record class và copy.
- [ ] Field allowlist theo purpose, không SELECT *.
- [ ] Row selection theo business lifecycle, tenant và rights.
- [ ] Record class có trusted retention anchor, không dùng load date thay.
- [ ] Legal holds và preservation exceptions có authority/scope/review.
- [ ] Data subject deletion/correction/restriction ledger có current view.
- [ ] Serving target và restricted archive được thiết kế tách khi cần.
- [ ] Derived/linkable data có reidentification assessment.
- [ ] Mọi raw credential/token được xử lý theo current security lifecycle.
- [ ] Token vault/mapping có role-scoped resolver, rotation và audit.
- [ ] Synthetic-first cho testing; production dump không tự vào dev/CI.
- [ ] Schema/target DTO mapping pin source/policy versions.
- [ ] Referential integrity và identity resolution có tenant-safe keys.
- [ ] Staging per-run có region, IAM, encryption, owner, expiry và cleanup.
- [ ] Temporary backup/snapshot/noncurrent versions nằm trong copy registry.
- [ ] Pipeline logging không echo raw records, SQL binds hoặc secrets.
- [ ] CDC projection hạn payload, không full CustomerEntity theo mặc định.
- [ ] DLQ/retries/connector spools có owner, purpose và lifecycle.
- [ ] Model/AI/tool workflows chỉ nhận approved minimal fields.
- [ ] Export to SaaS/vendor có approved contract/recipient/data classes.
- [ ] Network egress không fallback sang personal cloud/unapproved endpoints.
- [ ] Migration identities có least privilege và expiry/revocation plan.

### 40.2. Checklist xác minh trước cutover

- [ ] Snapshot/watermark/source versions có provenance và consistency.
- [ ] Positive business journeys pass theo exact audience/tenant.
- [ ] Target schema không có fields ngoài approved allowlist.
- [ ] Excluded sensitive records/fields không xuất hiện trong normal target.
- [ ] Tenant and record-level authorization được kiểm trực tiếp ở API.
- [ ] Deletion/correction/hold events đã được reapply tới cutoff.
- [ ] Late CDC upserts không hồi sinh deleted subjects.
- [ ] Referential/key/accounting invariants pass trong tolerance được duyệt.
- [ ] Historic archives có restricted access và retention riêng.
- [ ] Error/logs/traces/metrics không chứa raw data từ migrations.
- [ ] CSV/PDF/BI/search/API/AI output được test theo actual egress.
- [ ] Staging versions/DLQ/test copies có owner và disposal due.
- [ ] Vendor import copies có requested/attested/verified/unknown states.
- [ ] Rollback rehearsal dùng current rights, không snapshot grants cũ.
- [ ] No critical raw credential exposure hoặc cross-tenant leakage.
- [ ] UNKNOWN/backlog/unsupported sources được nêu rõ, có owner.
- [ ] Evidence current theo exact schema, policy, run, recipient, target build.
- [ ] Data Owner/Engineering/Security/Privacy sign-off đúng phạm vi.

### 40.3. Checklist sau cutover/decommission

- [ ] Target serving và downstream outputs được quan sát lại sau traffic switch.
- [ ] Tạm thời không còn source-to-target copies ngoài approved pipeline.
- [ ] Staging/temp artifacts được disposition với readback per store.
- [ ] Secrets, temporary IAM grants và migration runner accounts được revoke.
- [ ] Source snapshots/backup/DR giữ đúng schedule/hold, không auto-delete sai.
- [ ] Reindex, restore, replay apply current rights/deletion/label policy.
- [ ] Legacy tables/export jobs được decommission theo owner approval.
- [ ] Vendor/consultant copies được return/delete theo contract và evidence.
- [ ] CI/dev/test artifacts không giữ raw production data ngoài thẩm quyền.
- [ ] Monitoring có KPIs row-decision, minimization, copy coverage, rights lag.
- [ ] Incident/documentation lưu metadata tối thiểu, không full raw sample.
- [ ] Restricted archives/holds có owner, access review và disposition date.
- [ ] Residual UNKNOWN/PENDING không được xóa khỏi báo cáo để thành 100%.
- [ ] Business support/finance/identity workflows vẫn hoạt động hợp lệ.
- [ ] Báo cáo closure ghi rõ verified-in-scope, authorized preservation và omissions.

### 40.4. Tổng kết

**Data minimization during migration** là một nguyên tắc **thiết kế quyết định chuyển dữ liệu**, không chỉ một bước ETL làm sạch file. Mỗi record/field/copy phải được xét **có cần cho user journey được phép hay không, owner nào chịu trách nhiệm, thuộc category nào, có quyền/hold/retention gì và recipient nào sẽ xử lý**. Cần tách các kết quả **MIGRATE_FOR_SERVING, PRESERVE_RESTRICTED, EXCLUDE_OR_DISPOSE_WITH_AUTHORITY và REVIEW_UNKNOWN**.

Ở cấp kiến trúc, ưu tiên **field/row projection tại nguồn, schema contract deny unknown, staging timeboxed, least-privileged identities, safe logs, minimal CDC events, idempotent source-version checks và rights-aware rollback**. Không chỉ kiểm bản ghi cần có đã được chuyển đúng; phải có **negative tests** chứng minh thông tin không cần không vào target, transport, logs, AI, export hoặc môi trường thử nghiệm ngoài scope. Với historical backups và external processors, bằng chứng có thể bị giới hạn; không được suy xóa một row đã xử lý mọi copies.

Một đợt migration thành công đồng thời đạt **tính đúng nghiệp vụ, mục đích sử dụng hợp lệ, hạn chế dữ liệu nhạy, kiểm soát số bản sao, quyền và retention đang có, cùng khả năng xác minh/cứu hộ**. Đo progress theo **trạng thái đã duyệt, readback và rủi ro**, không chỉ số hàng nạp hoặc số GB giảm.

**Ghi nhớ:** **Đừng “copy everything rồi che/xóa sau” nếu có thể loại dữ liệu thừa ngay từ nguồn.** Hãy **phê duyệt đúng mục đích và field/row allowlist, giữ original retention anchor và legal holds, hạn chế staging/CDC/AI/vendor copies, thử cả dữ liệu cần có lẫn dữ liệu tuyệt đối không được chuyển**, rồi chỉ tuyên bố hoàn thành trong **phạm vi đã kiểm bằng business reconciliation và privacy/security evidence thực tế**.




