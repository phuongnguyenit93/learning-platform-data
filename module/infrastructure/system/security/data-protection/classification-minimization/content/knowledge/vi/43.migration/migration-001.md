# Legacy data discovery: kiểm kê dữ liệu hệ thống cũ trước khi di chuyển và hiện đại hóa

## Mục tiêu học tập

Sau bài **Legacy data discovery**, người học có thể:

1. Định nghĩa discovery đối với dữ liệu legacy, phân biệt **tìm thấy tài sản**, **xác định nội dung và ngữ nghĩa**, **xác minh owner/purpose**, **phân loại**, **truy vết lineage** và **quyết định migrate/retain/delete**.
2. Xây dựng **phạm vi khám phá độc lập với catalog sẵn có** cho database cũ, tập tin chia sẻ, hệ thống batch, message broker, dữ liệu ứng dụng, report, log, backup, export, test clone và SaaS.
3. Thiết kế quy trình **metadata-first** và content inspection được ủy quyền, tránh làm rò rỉ raw personal data/secret khi scan hoặc tạo inventory.
4. Nhận diện **shadow datasets, orphaned owners, undocumented fields, embedded PII, hidden copies, schema drift, encoding cũ, data quality issues** và những sai lệch giữa hệ thống dự kiến với hệ thống thực tế.
5. Liên kết discovered assets với **classification, processing purpose, minimization, lawful review, access policy, retention, deletion, legal hold, source-to-target lineage và migration plan**.
6. Thiết lập các **trạng thái evidence** như DISCOVERED, PARTIALLY_INSPECTED, CLASSIFICATION_PENDING, OWNER_UNKNOWN, APPROVED_FOR_MIGRATION, EXCLUDED_WITH_AUTHORITY và UNVERIFIED.
7. Lập **risk-based priorities, sampling strategies, access controls, CI/change gates, runbooks, rollback/reconciliation và post-cutover validation** cho migration.
8. Thiết kế và kiểm tra **migration decision matrix** để tránh “copy toàn bộ để chắc chắn không mất gì” hoặc “delete toàn bộ dữ liệu cũ” thiếu căn cứ.
9. Sử dụng **Mermaid, SQL, YAML, Java/Spring Boot-style pseudocode, Gherkin, synthetic test matrix và metrics** để mô phỏng pipeline discovery có thể kiểm chứng.
10. Trình bày kết quả trung thực: **phạm vi thực sự đã quét, mẫu số, nguồn không truy cập được, phiên bản dữ liệu, dữ liệu chưa phân loại và giới hạn xác minh**.

> **Nguyên tắc cốt lõi:** Không thể bảo vệ, tối thiểu hóa hay di chuyển có kiểm soát những dữ liệu mà tổ chức không biết đang tồn tại. Nhưng việc tìm kiếm dữ liệu cũ **không tự cấp quyền đọc, xuất, sao chép hoặc tái sử dụng** toàn bộ dữ liệu đó.

Bài thuộc chương **Migration** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, có phạm vi: thiết kế chính sách phân loại/tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ; áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao cùng dữ liệu kiểm thử trong toàn vòng đời.

**Giới hạn:** Các kiến trúc, quyền, nhãn, SQL, pseudo-code và thời hạn ví dụ được xây để học. Quyết định privacy/lawful processing/retention, điều kiện đọc legacy systems, quy trình phá hủy và yêu cầu audit phải dựa policy, luật, hợp đồng, risk owner và khả năng backend thực tế. Không chạy discovery trái quyền hoặc dùng credentials production chỉ để tạo một benchmark.

## 1. Legacy data discovery là gì?

**Legacy data discovery** là quá trình xác định, ghi nhận và hiểu những tài sản dữ liệu tồn tại trong hệ thống cũ, trước và trong quá trình migration/modernization, nhằm biết **cái gì đang có, ở đâu, vì sao tồn tại, ai được xử lý, mức nhạy cảm ra sao, bản sao nằm ở đâu và phải làm gì với chúng**.

### 1.1. “Legacy” không nhất thiết nghĩa “công nghệ rất cũ”

Một database trên hệ điều hành mới nhưng ứng dụng đã ngừng bảo trì, không có data owner, không còn business purpose rõ ràng cũng là nguồn legacy đáng chú ý. Ngược lại, hệ thống mainframe vẫn vận hành quan trọng có thể được quản trị rất chặt.

### 1.2. Discovery là đầu vào, chưa phải migration

Một scan phát hiện bảng customer_archive không có nghĩa nên copy nó sang cloud data lake. Cần xác minh purpose, classification, valid retention, legal hold, recipient, data quality và **quyết định được ủy quyền**.

### 1.3. “Data source discovered” chưa chứng minh toàn bộ fields được thấy

Connector có thể liệt kê database nhưng thiếu quyền xem một schema; file share crawler nhìn filenames nhưng không đọc được nested archives; provider không expose backups. Kết quả là **partial visibility**, không phải discovery complete.

### 1.4. Có hai mục tiêu cùng lúc

- **Migration completeness:** Không bỏ sót dữ liệu thực sự cần cho tính liên tục và các nghĩa vụ.
- **Privacy/data minimization:** Không chuyển dữ liệu không còn cần thiết, không có purpose hợp lệ hoặc vượt phạm vi được phép.

Hai mục tiêu có thể mâu thuẫn nếu chọn “copy-all”. Cần lập decision records theo từng asset/copy thay vì ép một chiến lược cho toàn bộ.

### 1.5. Ngữ nghĩa quan trọng hơn tên file

Một trường tên extraInfo có thể chứa free-text PII; một cột customerId có thể là opaque key hoặc linkable identity; table temp_2020 có thể vẫn là nguồn bắt buộc cho hệ thống kiểm toán. Không kết luận từ tên schema/path.

### 1.6. Kết quả mong đợi

Discovery nên sinh **inventory, evidence, classification candidates, ownership gaps, purpose/retention review queue, copy graph, risk findings và migration disposition proposals**. Không nên sinh một file CSV tập trung chứa raw data từ mọi hệ thống.

## 2. Phân biệt discovery, classification, profiling, migration và deletion

| Hoạt động | Câu hỏi trung tâm | Output chính | Điều không thể tự kết luận |
|---|---|---|---|
| Asset discovery | Data ở đâu? | Source, asset, schema refs | Có quyền copy không |
| Field discovery | Có những field nào? | Field path/type/version | Field có an toàn không |
| Data profiling | Kiểu/phân bố/chất lượng? | Counts, null rates, format observations | Được sử dụng cho mục đích mới không |
| Classification | Mức nhạy cảm/loại dữ liệu? | Approved label/candidate | Được chia sẻ với bất kỳ ai không |
| Lineage | Dữ liệu đi từ đâu đến đâu? | Source→transform→copy graph | Mọi bản sao đều đã quan sát |
| Purpose review | Vì sao xử lý? | Approved activity/necessity | Phải di chuyển tất cả không |
| Migration planning | Mục tiêu và cách chuyển? | Include/exclude/transform | Đã có full data quality không |
| Migration execution | Chuyển dữ liệu theo scope? | Run, counts, hashes, errors | Old copies đã xóa không |
| Deletion/retirement | Ngừng sử dụng/xóa theo policy? | Per-target outcomes/evidence | Physical erase trên mọi backend không |
| Cutover verification | App mới đúng và cũ được hạn chế? | Positive/negative tests | Third-party offline copies đã sạch không |

### 2.1. Discovery không cấp quyền processing purpose mới

Một crawler được phép đọc metadata để lập inventory không đồng nghĩa data scientist được dùng dataset tìm thấy để train model.

### 2.2. Classification candidates khác approved labels

Một regex thấy phone-like value chỉ là tín hiệu. Data owner/steward và authoritative policy xác nhận label, nhất là với legacy free text và business identifiers gây false positives.

### 2.3. Profiling phải có giới hạn

Đếm row counts, distinct formats hoặc missing ratio có thể đủ. Không tải toàn bộ real customer rows sang notebook chỉ để đo kiểu dữ liệu, nếu có giải pháp tại nguồn.

### 2.4. Disposition phải có authority

KEEP_IN_PLACE, MIGRATE_MINIMIZED, TRANSFORM_THEN_MIGRATE, ARCHIVE_RESTRICTED, DELETE_PER_POLICY, INVESTIGATE hoặc LEGAL_HOLD đều cần business/legal/lifecycle review theo trường hợp.

### 2.5. Các kết luận chưa đủ chứng cứ

“Nguồn này không còn traffic” chưa chứng minh hết retention obligation; “file không thấy trong API” chưa chứng minh nó không có trong tape hoặc old share.

## 3. Vì sao legacy discovery khó?

### 3.1. Tài liệu cũ và thực tế lệch nhau

Sơ đồ kiến trúc có thể không được cập nhật sau nhiều năm; job scheduler và report xuất dữ liệu hàng ngày nhưng không nằm trong catalog.

### 3.2. Nhiều nguồn có quyền quản lý khác nhau

DBA giữ database, sysadmin giữ file shares, application owner giữ source code, backup team giữ tape, support giữ ticket exports, vendors giữ SaaS copies. Privacy governance cần phối hợp, không dùng một admin credential chung cho mọi nguồn.

### 3.3. Dữ liệu đã qua nhiều lần chuyển đổi

ETL đổi tên fields, bổ sung derived columns, hash/encode hoặc trộn nhiều nguồn; label ban đầu có thể mất. Không mặc định anonymous chỉ vì không còn full names.

### 3.4. Legacy formats thiếu metadata giàu ngữ nghĩa

Fixed-width records, EBCDIC, COBOL copybooks, XML với namespace cũ, DBF, CSV không headers, PDF scan hoặc zip/tar archives có thể cần parser riêng. Một scanner hiện đại không đọc được không có nghĩa dữ liệu không tồn tại.

### 3.5. Dữ liệu trùng và bản sao không đồng nhất

Archive copy, weekly backup, old SFTP export và analyst laptop có thể chứa cùng subject nhưng khác thời điểm/transform. Mỗi bản sao có audience, retention và technical removal capability riêng.

### 3.6. Hệ thống cũ dễ bị ảnh hưởng bởi quét nặng

Full-table scans trên OLTP cũ có thể tạo locks, I/O spikes, ảnh hưởng billing hoặc payroll. Metadata-first, approved read window và bounded queries là yêu cầu availability bên cạnh privacy.

## 4. Phạm vi inventory: không bỏ quên hidden systems

### 4.1. Các loại nguồn

| Nhóm | Ví dụ | Rủi ro discovery |
|---|---|---|
| Relational DB | SQL Server, Oracle, PostgreSQL, MySQL, DB2 | Schemas/cột không đăng ký, RLS/permissions |
| Mainframe/batch | COBOL datasets, JCL, VSAM/fixed files | Encoding/layout, unavailable experts |
| NoSQL | Document collections, key-value, wide column | Nested/dynamic fields |
| Enterprise file shares | SMB/NFS directories, departmental drives | Owner mồ côi, duplicate exports |
| Object storage | Buckets, archive tiers, versioned objects | Version/replica/tags mismatch |
| ETL/report | Scheduled CSV/Excel/PDF, data marts | Hidden recipients and old fieldsets |
| Messaging | Queue, topic, DLQ, CDC replay, event archive | Before-images và history retention |
| Email/support | Shared mailboxes, CRM attachments, ticket logs | Free-text PII, unstructured copies |
| Logs/APM | App logs, error payloads, traces | Unexpected raw secrets/headers |
| Backups/DR | Snapshots, tape, PITR/WAL, replicas | Restore/replay scope và deletion |
| Search/AI | Search index, vector store, embeddings, prompts | Derived linkability và ACL |
| Test/dev/staging | Prod clones, CI artifacts, screenshots | Nguồn giả nhưng raw data thật |
| SaaS/third party | CRM, messaging, analytics, partner SFTP | Limited inventory API, contractual terms |
| Endpoints/offline | Laptops, USB, local exports | Không centrally visible |
| Shadow IT | Unapproved spreadsheet/app integration | Unknown owner/purpose |

### 4.2. Cần scope cả retired và planned-retired

Một server đánh dấu DECOMMISSIONED trong CMDB có thể vẫn chạy backup job hoặc giữ offline disk. Không bỏ qua theo status mà không đối chiếu asset evidence.

### 4.3. Asset representation khác nhau

Một dataset có thể xuất hiện thành DB table, file export, index, aggregate, cached object, log event và tape backup. Discovery cần **identity, version và relation** giữa representations.

### 4.4. Nơi có thể không inspect trực tiếp

Provider-managed internal logs/backups hoặc offline devices có thể không có API. Ghi ATTESTED/UNKNOWN và owner, không giả đã scan.

### 4.5. Không mở rộng scope không có authority

Việc inventory shared systems của bên khác chỉ được làm trong đúng quyền/purpose đã phê duyệt. Nếu phát hiện nguồn ngoài scope, ghi safe locator/owner và yêu cầu authorization, không tự truy cập sâu.

### 4.6. Mẫu số độc lập

So sánh catalog với CMDB, cloud inventory, scheduled jobs, route definitions, account/project inventory, bucket/topic listing và vendor contract register trong **phạm vi được phép** để phát hiện missing assets.

## 5. Preflight: xác định authority, scope và giới hạn scan

### 5.1. Không scan trước rồi xin duyệt sau

Trước khi truy cập dữ liệu legacy, cần có:
- Business migration purpose và accountable owner.
- Systems/accounts/regions/tenants in-scope.
- Allowed metadata sources và content inspection bounds.
- Data classification sensitivity và special handling.
- Read-only service identity, permission validity và expiry.
- Change ticket, maintenance window/load budget.
- Legal/privacy checks khi cần, including holds and restricted categories.
- Retention cho scan findings/temp files và evidence.
- Incident escalation nếu gặp secrets hoặc unexpected sensitive data.
- Access revocation và cleanup sau scan.

### 5.2. Scope matrix

~~~text
Source system: LEGACY_ORDERS_DB
Environment: APPROVED_ISOLATED_READ_REPLICA
Allowed: schema, table list, row count estimates, approved sampled columns
Prohibited: raw full-table export, broad email attachments, debug credential dump
Actor: DISCOVERY_SERVICE_PRINCIPAL
Purpose: LEGACY_DATA_INVENTORY_AND_MIGRATION_ASSESSMENT
Time: AUTHORIZED_SCAN_WINDOW
Output: metadata-only registry and scoped findings
Evidence: safe references, no raw customer rows
~~~

### 5.3. Tách rights giữa discovery và migration

Scanner có thể chỉ READ_METADATA, reviewer có thể xem protected samples, migration workload có scoped EXTRACT, rollback operator có RESTORE trong enclave. Không cấp READ_ALL/EXPORT_ALL cho mọi vai trò.

### 5.4. Tác động hiệu năng cũng là rủi ro

Ước lượng read costs, indexes, table locks, network volume, archive retrieval charges và SLAs. Với hệ thống quan trọng, test dry run nhỏ rồi tăng dần theo approved budget.

### 5.5. Khi gặp nguồn UNKNOWN

Không tự bắt đầu content scan. Ghi asset locator, owner-finding, suspected classification và restriction status; xử lý qua triage workflow.

### 5.6. Chứng cứ preflight

Lưu approvalRef, scanPolicyVersion, connectorId, allowed scopes, window, operator/workloadRef, policy exceptions, next review. Không lưu passwords/API keys vào approval document.

## 6. Nguyên tắc metadata-first và progressive inspection

### 6.1. Mức quan sát từ ít đến nhiều

~~~mermaid
flowchart TD
    A["Authorized asset inventory"] --> B["Metadata: owner, schema, path, size, retention"]
    B --> C["Lineage, ETL, access and purpose mapping"]
    C --> D{"Đủ để quyết định sơ bộ?"}
    D -- "Có" --> F["Classify/route for review with metadata evidence"]
    D -- "Không" --> E["Approved bounded sampling at source"]
    E --> G["Protected semantic/content review"]
    G --> F
    F --> H["Approved migration disposition and controls"]
~~~

### 6.2. Metadata thường đã đủ cho nhiều việc

Table schema, column type, table comments, object tags, ACL, file MIME/type, createdAt, job schedules, source owner và lineage có thể giúp xác định owner/purpose/retention gaps mà không đọc row values.

### 6.3. Bounded sampling khi thật cần

Nếu field textBlob có thể chứa special-category data, source-side sampling có row/byte/time limits, verified purpose, safe handling. Không gửi full raw value vào general ticket.

### 6.4. Scan output cũng có sensitivity

Tên bảng payroll_redundancy_2023, project codenames, paths chứa user names và metadata về third parties có thể là confidential. Phân quyền inventory dashboard và retention cho scan results.

### 6.5. Không suy mẫu sạch là toàn bộ sạch

Nếu 100 sampled rows không chứa PII, điều đó không chứng minh bảng million rows không có rare sensitive notes. Ghi method, sample size, source versions và uncertainty.

### 6.6. Không dùng external LLM tùy ý

Gửi legacy raw data tới model API để “tìm PII” có thể là transfer mới. Nếu cần AI classifier, đánh giá provider, purpose, logging/training terms và input minimization trước.

## 7. Asset identity và chuẩn hóa discovered records

### 7.1. Một asset phải định danh ổn định

Tên file/path có thể đổi, schema có thể rename và object version có thể khác. Thiết kế assetRef/fieldRef/sourceRef, original locator protected và aliases/lineage để tránh đếm trùng.

### 7.2. Metadata schema minh họa

~~~json
{
  "assetRef": "DEMO_LEGACY_ORDER_ARCHIVE",
  "sourceRef": "DEMO_LEGACY_DB",
  "assetType": "RELATIONAL_TABLE",
  "environment": "LEGACY_PRODUCTION",
  "schemaVersion": "SCHEMA_V2",
  "ownerRef": "OWNER_REVIEW_PENDING",
  "classificationState": "UNKNOWN",
  "purposeState": "REVIEW_REQUIRED",
  "retentionPolicyRef": null,
  "lastDiscoveredAt": "2026-01-01T00:00:00Z",
  "connectorState": "METADATA_ONLY",
  "rawValuesIncluded": false
}
~~~

References và timestamp là synthetic.

### 7.3. Đừng chọn raw subject ID làm inventory key

Asset identifiers nên opaque và không nhét email, government ID, customer name, token vào IDs hoặc metric labels.

### 7.4. Có thể có nhiều locators cho cùng asset

Old filesystem mount, object storage URI, database view hoặc read replica có thể trỏ cùng dữ liệu. Metadata registry nên có relationships: SAME_CONTENT_CANDIDATE, DERIVED_FROM, BACKUP_OF, REPLICA_OF, TRANSFORMED_FROM.

### 7.5. Dedupe không đồng nghĩa xóa copy

Hai files cùng hash có thể thuộc owners/holds khác nhau. Xác minh semantics/authority trước retention/migration decision.

### 7.6. Temporal identity

Ghi discoveredAt/lastSeenAt, schemaVersion, source system snapshot time. Một source thay đổi giữa scan và migration cần revalidate; không dùng catalog snapshot cũ làm truth vĩnh viễn.

## 8. Asset owner và business context recovery

### 8.1. Orphaned assets thường là điểm nghẽn

Một share folder ten_year_archive không còn owner, ETL job chạy dưới service account của người đã nghỉ, hoặc file trên disk không ai nhớ mục đích. Không tự assign PUBLIC hoặc “không cần” theo tên.

### 8.2. Sources để tìm owner

- CMDB và application service registry.
- Deployment/config ownership đã được phê duyệt.
- Job scheduler/runbook contacts.
- Storage/IAM administrators.
- Historical service tickets/change records.
- Contract/vendor accounts.
- Data lineage to active service.
- Business process contacts and current usage review.

### 8.3. Những nguồn này chỉ là clues

Người cuối cùng sửa SQL script có thể không là accountable data owner. Một service account là technical actor, không thay business owner/purpose.

### 8.4. Owner recovery workflow

~~~mermaid
flowchart LR
    U["Asset owner UNKNOWN"] --> E["Collect safe metadata and lineage evidence"]
    E --> O["Candidate technical + business owner"]
    O --> V{"Ownership verified?"}
    V -- "No" --> X["Fallback governance queue + restrictions"]
    V -- "Yes" --> P["Purpose/class/retention review"]
    P --> D["Document accountable decision"]
    X --> P
~~~

### 8.5. Khi không tìm được owner

Tạo governance finding với risk priority, fallback owner, due date và protected disposition. Không tự migrate raw data chỉ vì “không ai cấm”.

### 8.6. Owner succession

Trước cutover, chuyển ownership cho target system, data steward và incident/subject-request contacts. Nếu vẫn còn legacy backups, owner lifecycle phải tồn tại đến khi obligations kết thúc.

## 9. Discovery và phân loại dữ liệu legacy

### 9.1. Các signals

- Authoritative classification catalog nếu có.
- Source schema descriptions và business rules.
- Field name/type patterns, accepted values, semantic context.
- Lineage từ validated source labels.
- Access controls và recipient/purpose.
- Protected content inspection khi cần.
- Reviewer/owner decisions.
- Historical incident/DSAR obligations.

### 9.2. Những nhãn minh họa

| State | Ý nghĩa | Hành động tạm |
|---|---|---|
| APPROVED_PUBLIC | Approved publication trong scope cụ thể | Verify recipient/purpose |
| INTERNAL | Nội bộ, cần access control | Restricted role/project scope |
| CONFIDENTIAL | Nhạy cảm hơn | Need-to-know, controlled export |
| RESTRICTED_PERSONAL | Personal/sensitive theo policy | Strong field/purpose protections |
| HIGHLY_RESTRICTED | Impact cao theo taxonomy | Enhanced approval/sampling safeguards |
| UNKNOWN | Chưa đủ thông tin | Restrict and review |
| UNLABELED | Thiếu approved label | Classification workflow |
| LABEL_STALE | Nhãn không phù hợp schema/current policy | Revalidate |
| CONFLICT | Nguồn nhãn bất đồng | Quarantine decision/review |
| EXEMPT_SCOPED | Exception hợp lệ cho rule cụ thể | Scope, expiry, owner, re-review |

### 9.3. Classification phải gắn với field và representation

Một table APPROVED_INTERNAL có cột customerTaxId RESTRICTED; một CSV export không còn column metadata; một derived embedding có thể linkable. Không tự inherit nhãn thấp nhất hoặc auto PUBLIC sau transform.

### 9.4. False-positive detector không là căn cứ hạ nhãn

Một orderRef 12 chữ số có thể bị nhầm government ID. Nếu rule national ID FP, nó vẫn có thể linkable; hãy sửa target-specific classification và giữ privacy obligations khác.

### 9.5. Khi label legacy không còn đáng tin

“CONFIDENTIAL” do team cũ định nghĩa khác taxonomy mới. Dùng mapping với business semantics, policy version và reviewer, không tự map theo alphabet.

### 9.6. Egress khi UNKNOWN

Trước migration sang vendor/cloud, nếu field chưa được review, không tự cho phép raw transfer. Có thể tạm restricted staging/internal catalog hoặc defer theo approved policy.

## 10. Business purpose và necessity: không “lift-and-shift” mọi dữ liệu

### 10.1. Một dataset có thể hết purpose nhưng chưa hết nghĩa vụ giữ

Historical invoices có thể cần retention hợp lệ theo bối cảnh; old marketing clickstream có thể không còn cần. Business owner/legal/lifecycle authority quyết định, không dựa “data is old” đơn thuần.

### 10.2. Necessity matrix

| Legacy asset | Proposed purpose | Câu hỏi minimization | Candidate disposition |
|---|---|---|---|
| Active orders | Transaction fulfillment | Cần field nào để tiếp tục phục vụ? | MIGRATE_MINIMAL |
| Old customer addresses | Delivery/history | Có còn cần raw? | REVIEW_RETENTION |
| Analytics raw exports | KPI | Có thể aggregate/anonymize hợp lệ không? | TRANSFORM_OR_EXCLUDE |
| Closed support attachments | Case records | Retention anchor, holds, duplicates? | ARCHIVE_OR_DELETE |
| Security audit logs | Investigation/obligation | Scope, retention và access? | RESTRICTED_ARCHIVE |
| Old test clone | Development | Có thể tạo synthetic data? | SANITIZE_OR_DELETE |
| Mainframe batch ledger | Financial continuity | Record fidelity và mandatory retention? | PROTECTED_MIGRATION |
| Backup tapes | Recovery/holds | Cần move, retain in place hay expire? | DR_POLICY_REVIEW |
| Deprecated CSV share | Unknown | Ai có owner/purpose? | HOLD_FOR_REVIEW |

### 10.3. Migrate theo mục đích đã duyệt

Data warehouse mới có thể chỉ cần daily totals, không cần raw contact rows. Tính toán tại nguồn hoặc trusted transformation rồi chuyển minimal outputs.

### 10.4. Không dùng migration làm cơ hội tái sử dụng tùy ý

Việc kết nối legacy data vào platform mới có AI/analytics dễ tạo purpose creep. Một approval giữ/di chuyển data để duy trì dịch vụ không tự cho phép training, cross-selling hoặc third-party enrichment.

### 10.5. “Giữ để phòng khi cần” cần xem lại

Chi phí storage rẻ không xóa privacy risks. Xác định actual legal/operational requirements, exception approvals và expiry, không giữ toàn bộ raw forever.

### 10.6. Positive functional tests là một phần minimization

Nếu bỏ một field khiến order reconciliation sai, có thể cần minimal necessary field đó theo approved purpose. Không đánh giá chỉ “ít bytes hơn” mà bỏ business continuity.

## 11. Legacy relational databases: discovery an toàn

### 11.1. Các đầu vào metadata

Một database có thể cung cấp information schema, system catalogs, table/column comments, indexes, constraints, views, partitions, permissions, estimated row counts và statistics. Khả năng/semantic khác theo engine/version.

### 11.2. Quy trình đề xuất

1. Xác minh approved source/environment và database role.
2. Liệt kê schemas, tables, views, stored procedures có chứa/biến đổi data.
3. Ghi field names, types, nullable, key/foreign key, schema version.
4. Đối chiếu owner, application routes, scheduled exports, audit logs.
5. Xác định suspected sensitivity/purpose từ metadata và lineage.
6. Chỉ khi cần, chạy protected bounded profiling/query theo policy.
7. Tạo catalog records, data flow edges, gaps và review findings.
8. Đối chiếu snapshot khi schema/role thay đổi trước cutover.

### 11.3. SQL metadata minh họa

~~~sql
-- PostgreSQL-like illustration. Run with approved metadata-only role.
SELECT
    table_schema,
    table_name,
    column_name,
    data_type,
    is_nullable,
    ordinal_position
FROM information_schema.columns
WHERE table_schema IN ('legacy_orders', 'legacy_support')
ORDER BY table_schema, table_name, ordinal_position;
~~~

Không chạy trên production ngoài authorization. System catalogs và quyền visibility khác theo engine; một query không trả rows chưa chắc source rỗng.

### 11.4. Không dùng SELECT * làm discovery mặc định

SELECT * trên bảng nhiều năm có thể xuất raw PII/secret, khóa resources hoặc tạo I/O không mong muốn. Ưu tiên metadata, sample có fields/rows/budget rõ, kiểm execution plan và approved maintenance window.

### 11.5. Views, materialized views và replicas

Một view reporting có thể chứa joins sang customerContact; materialized view lưu bản sao; read replica có grants khác source. Discovery cần ghi representation/owner/permissions, không chỉ base tables.

### 11.6. Stored procedures và hidden side effects

Stored procedure/scheduler có thể write file export, gọi external service hoặc populate temp tables. Đọc metadata/config/code trong scope để lập lineage, không execute routine chưa review chỉ để “xem kết quả”.

### 11.7. RLS và privileged roles

Một app role RLS-bound có thể không nhìn tenant khác; DBA superuser có thể bypass. Khi inventory, ghi **visibility bounds** của role; không suy số rows nhìn thấy là toàn bộ database.

### 11.8. Database query safety

Dùng read-only transaction khi supported, bounded query time, rate limits, approved replicas và connection pool settings an toàn. Read-only mode không thay privacy purpose hoặc performance planning.

## 12. Mainframe, fixed-width, COBOL và encoding cũ

### 12.1. Tại sao parser thông dụng có thể sai?

Legacy records có thể dùng EBCDIC, packed decimal/COMP-3, zoned decimal, fixed-width layouts, variable-length records hoặc overlays/REDEFINES. Đọc sai layout có thể biến số lô hàng thành chuỗi giống PII, hoặc bỏ sót trường nhạy cảm.

### 12.2. Metadata cần thu

~~~text
Dataset/catalog identifier
Job scheduler/JCL reference
Copybook/layout version
Record encoding and code page
Record length / variable-layout rules
System/business owner
Storage tier and access model
Source transformations and outputs
Retention/hold and audit controls
Known downstream reports/exports
~~~

### 12.3. Tách “đọc mô tả” và “giải mã raw”

Một copybook giúp suy field semantics nhưng parser thực phải được kiểm trên synthetic representative records theo đúng encoding/layout. Không mở toàn volume chỉ vì conversion tool tạo output.

### 12.4. Packed decimals và signed fields

Khi đổi encoding, dữ liệu có thể bị corrupt hoặc âm/dương sai. Discovery nên có data-quality sampling/statistics và migration reconciliation plan, tránh xem schema match là fidelity complete.

### 12.5. Batch jobs có nguồn ngoài database

Một nightly JCL job có thể ghi file gửi mainframe partner hoặc tape, không được catalog bởi cloud inventory. Map producer, destination, retention, schedule và authorization.

### 12.6. Không đoán business semantics từ COBOL field names

CUST-NO có thể là record key liên kết cá nhân; ACCOUNT-REF có thể nhạy cảm. Owner review và data dictionary cần thiết để classification phù hợp.

### 12.7. An toàn khi truy cập hệ thống trọng yếu

Mainframe production có change windows, role separation và availability constraints riêng. Discovery có thể đọc protected catalog exports/metadata snapshots thay direct full scans.

## 13. File shares, NAS, SFTP và desktop exports

### 13.1. Vì sao rất dễ bỏ sót?

Files có thể nằm trong shared drive theo department, archived user home directory, local notebook, attached email, nightly SFTP folder hoặc old PDF/Excel report không có owner.

### 13.2. Metadata crawl trước

~~~text
Safe assetRef / protected pathRef
Source share, directory and owner
File extension/MIME/estimated format
File size and creation/modification times
ACL and sharing state
Last observed access (if trustworthy)
Hash/duplicate candidate metadata under policy
Archive/compression indication
Source job or application link
Retention or hold annotation
Crawler scope and permission errors
~~~

### 13.3. Content scanning có rủi ro

File nén có thể chứa hàng ngàn files, PDF có embedded attachments, Excel có hidden sheets, image OCR có personal docs. Không upload tất cả lên cloud OCR/AI tool chưa được duyệt.

### 13.4. File modification time không phải retention anchor

Copied/renamed files thay metadata timestamps. “Last modified 2017” không chứng minh data hết purpose hoặc retention; cần business/legal review.

### 13.5. Dedupe và bản sao

Một CSV trên NFS và trong SFTP outbound có thể cùng content hash nhưng một copy đã gửi partner. Không xóa “duplicate” mà bỏ qua obligations/recipient của bản sao khác.

### 13.6. Permissions drift

Old guest shares hoặc inherited ACLs có thể mở read rộng hơn dự kiến. Discovery nên báo effective ACL, public link state và owner, không tự chmod toàn share nếu chưa có authorization/canary tests.

### 13.7. Offline/laptop data không luôn inspect được

Nếu central DLP/endpoint inventory không có quyền, ghi owner outreach/attestation/unknown. Không claim full discovery chỉ vì file server crawler hoàn tất.

## 14. Object storage và versioned archives

### 14.1. Object listing là bước đầu

Bucket/container names, object keys, size, storage tier, version IDs, owner tags, IAM policies, replication settings, lifecycle rules và event notifications tạo inventory cơ bản.

### 14.2. Multiple versions

Một object key có current version đã sanitized nhưng older version còn full contact CSV. Label/retention/migration decisions cần xem version history theo backend capability và scope.

### 14.3. Replication và cross-region copies

Source bucket ở region A có thể replicate sang B hoặc backup product. Object listing một region không chứng minh toàn bộ copies đã được discover.

### 14.4. Archive retrieval cost

Cold storage restore có thể tốn thời gian/chi phí và tạo temporary accessible copy. Chỉ restore để content sample khi approved, có retention/ACL/cleanup, không đổi tier toàn bucket.

### 14.5. Signed URLs và external sharing

Một generated pre-signed URL có thể được chuyển tiếp, với expiry riêng. Inventory actual access/recipient khả thi đến đâu tùy provider. URL hết hạn không tự xóa object.

### 14.6. Object tags không là semantic truth

Tag PUBLIC từ uploader có thể sai; object chưa gắn tag không có nghĩa public. Reconcile with authoritative data catalog, provenance và sample review.

### 14.7. Prefix patterns là clues

Archive/2018/customer-data.csv là locator/tín hiệu, không tự quyết liệu retention hết. Không infer legal deletion authority từ path names.

## 15. Backups, tapes, snapshots và DR copies

### 15.1. Backup discovery cần cách tiếp cận khác

Backups có thể là encrypted blobs/snapshots/PITR chains không hỗ trợ inspect field-by-field mà không restore. Metadata cần set ID, source lineage, creation window, copy owner, encryption/key posture, retention/hold và recovery constraints.

### 15.2. Inventory khả năng

| Backup type | Có thể khám phá | Không tự chứng minh |
|---|---|---|
| Database snapshot | SourceRef, snapshotTime, location, policy | Row-level erasure |
| WAL/PITR | Lịch sử log/retention window | Full semantic contents |
| Object replication | Destination/version/policy | No untracked exports |
| Tape archive | Media/catalog/restore owner | File contents nếu chưa inspect |
| SaaS internal backup | Contract/assurance/capability | Byte-level self-verified deletion |
| Local restored copy | Schema/data trong enclave | Không còn copies nơi khác |

### 15.3. Không restore rộng rãi chỉ để “kiểm xem có gì”

Restore full production snapshot vào developer machine để scan PII có thể tạo incident. Dùng isolated recovery enclave, scoped identity, no external egress, current restrictions và protected evidence nếu cần.

### 15.4. Rủi ro phục hồi dữ liệu đã xóa

Một old backup có thể chứa records deleted sau snapshot, revoked credentials và old PUBLIC labels. Recovery gate cần replay deletion/restriction ledger, current labels/IAM và validation trước serving.

### 15.5. Không phá backup chain tùy tiện

Legal hold, disaster recovery continuity và engine-specific dependencies có thể không cho delete granular snapshot. Privacy officer/DR owner duyệt residual retention, restricted restore và expiry behavior.

### 15.6. Migration không có nghĩa “chuyển tất cả backup sang cloud”

Có thể giữ cold archive dưới access/retention policy hoặc migrate only recovery capability. Quyết định dựa technical DR, legal and data minimization assessment.

### 15.7. Evidence boundaries

“BACKUP_SET_CATALOGED” khác “CONTENTS_VERIFIED” khác “RETENTION_ENFORCED” khác “PHYSICALLY_ERASED”. Report theo mức đã chứng minh.

## 16. Scheduled jobs, ETL và lineage discovery

### 16.1. Từ job đến data flow

Các job, scripts, cron tasks, stored procedures, SSIS-style packages, vendor connectors và manual exports có thể đọc/ghi legacy fields. Tìm scheduler/config/artifact metadata theo quyền, không chạy job thử không kiểm soát.

### 16.2. Lineage skeleton

~~~mermaid
flowchart LR
    S[("Legacy Orders DB")] --> E["Daily ETL transform"]
    E --> W[("Warehouse landing")]
    E --> F[("CSV export")]
    F --> V["Partner SFTP"]
    S --> C["CDC/outbox"]
    C --> Q[("Queue + replay")]
    Q --> A["Application service"]
    W --> B["BI aggregate/report"]
    P["Field classification and purpose decisions"] --> E
    P --> C
~~~

### 16.3. Record transformation

~~~text
sourceAssetRef / sourceFieldPath / sourceSchemaVersion
transformJobRef / transformVersion
destinationAssetRef / destinationFieldPath
transformClass: COPY, RENAME, DROP, HASH, TOKENIZE, AGGREGATE
outputDataClassDecisionRef
purposeAndRecipientRefs
observedTimeWindow
evidenceConfidenceAndKnownUnknowns
~~~

### 16.4. Copy ≠ anonymous

Hashing stable identifiers, bucketing location hoặc summing small cohorts có thể còn linkable. Reviewer cần đánh giá disclosure và label propagation.

### 16.5. Raw landing zones

Một warehouse curated view aggregate không làm staging raw table trở thành safe. Inventory cả landing/raw/temporary files, retries, failed job outputs và dead letters.

### 16.6. Manual jobs và shadow transformations

Analyst có thể chạy notebook xuất CSV sang personal workspace, không có scheduler record. Review IAM/audit/safe metadata và owner outreach, không chỉ scan orchestration platform.

### 16.7. Lineage có mức độ tin cậy

Static code parsing tạo candidate edge; runtime access log chứng minh một operation cụ thể; contract/owner attestation có scope. Phân biệt INFERRED, OBSERVED, REVIEWED và UNKNOWN.

## 17. CDC, events, message queues và replay history

### 17.1. Event archive là một data copy

Một change-data-capture stream có thể chứa before/after records kể cả fields hiện đã xóa; retry/DLQ chứa raw payload, headers và topic keys. Discovery cần nhiều hơn topic name.

### 17.2. Metadata inventory cho broker

- Cluster, topic/queue, partition/consumer groups.
- Retention, compaction, replay/archive policy.
- Schema registry versions và field set.
- Producer/consumer service principals và ACLs.
- Dead-letter/retry channels.
- External connectors/sinks.
- Snapshot offsets/time ranges.
- Classification/recipient audience.
- Visibility/health limitations.

### 17.3. Không để collector làm leak

Một discovery consumer có READ topic có thể nhận raw events; việc ghi whole messages vào audit dashboard tạo copy mới. Ưu tiên schemas, ACLs, sampling ở isolated protected tool và no raw logs.

### 17.4. Consumer lọc sau poll không ngăn exposure

Nếu shared topic chứa raw tenant B event, consumer A có quyền poll vẫn nhận bytes dù handler drop. Migration design phải phân đoạn channels hoặc tạo producer projection trước delivery.

### 17.5. Replay và rehydration

Khi cutover, reprocessing old events có thể hồi sinh dữ liệu đã deletion/restriction. Discovery phải biết replay boundaries, current labels, subject deletion state và idempotency semantics.

### 17.6. Event schema drift

Một v2 event thêm phoneNumber; legacy v1 catalog không có. Scan schema versions và actual serializer contract, không auto approve fields mới.

### 17.7. Operational continuity

Nếu migration chặn mọi topics, legitimate order-status workflows có thể mất. Test positive minimal events và negative raw leaks cùng lúc.

## 18. Logs, telemetry, email và support artifacts

### 18.1. Dữ liệu riêng tư xuất hiện ngoài hệ thống dự kiến

HTTP errors có thể log request bodies, tracing baggage chứa customer IDs, CRM tickets có screenshots, email attachments có CSV exports, và SIEM có SQL parameters.

### 18.2. Metadata-first discovery

Scan log collector list, index/sourcetype, retention settings, parser fields, exporter destinations, APM config và access roles. Không tải toàn bộ logs để thử một regex.

### 18.3. Nội dung dễ gây nhầm

Keyword password trong training docs chưa chắc active secret; nhưng access token giả dạng TEST trong production log có thể là secret thật. Content inspection cần independent ground truth/context.

### 18.4. Tự rò rỉ trong discovery

Một scanner ghi offending raw value vào finding/ticket/Slack dễ tạo second-order leak. Design safe findingRef, fieldRef, ruleRef, candidate class và evidenceRef restricted.

### 18.5. Support/CRM attachments

Các tài liệu đính kèm có thể chứa PII/billing/support history. Legacy export chuyển CRM records sang new SaaS phải có scoped purpose, fieldset và vendor feature review.

### 18.6. Retention và legal hold

Security audit có thể có purpose/retention riêng; không xóa tùy tiện khi user yêu cầu cleanup toàn old platform. Cần data lifecycle policy theo target/copy.

### 18.7. Service observability không thay data catalog

Có logging không chứng minh mọi processing flow đã được ghi; logs sampling và privacy redaction có thể che source. Kết hợp application manifests, schemas và owner attestations.

## 19. Third parties, SaaS và unmanaged external copies

### 19.1. Vì sao khó “quét toàn bộ”

SaaS có thể chỉ expose customer-visible records, không expose provider internal logs, support accesses hoặc backup internals. Một vendor report có scope/time bound, không đồng nghĩa byte-level verified discovery.

### 19.2. Vendor inventory cần gì?

~~~text
Vendor and exact feature/service
Processing role and authorized purpose
Data categories, fieldsets, subject types
Tenant/account/region
Transfers, subprocessor list and onward use
Retention, deletion and backup capabilities
Training/evaluation/telemetry use when relevant
Exports, support cases and local download paths
Contract/assurance effective version
Owner, review due and unknowns
~~~

### 19.3. Không suy từ nhà cung cấp đã từng duyệt

CRM provider cho ticketing không tự được dùng source data để AI training. A separate new feature có thể tạo recipients/copies mới và cần review.

### 19.4. Exit và offboarding

Migration từ vendor A sang B có thể để lại exports, archived tickets, legal-hold records và backups tại A. Exit checklist cần return/delete obligations và verified/attested residuals.

### 19.5. External recipients

Old SFTP partner có thể đã giữ CSV nhiều năm. Internal data map phải ghi known transfers/contract contacts; không tự claim remote data deleted vì source file đã bị remove.

### 19.6. Provider evidence labels

Dùng OBSERVED_CUSTOMER_TENANT, PROVIDER_ATTESTED, CONTRACTUAL, UNVERIFIED hoặc UNKNOWN thay PASS_ALL nếu không thể inspect provider internals.

## 20. Source health, scanning reliability và không có phát hiện giả

### 20.1. Không thấy tài sản có thể là lỗi

Permissions 403, scan queue dead letters, expired credentials, bad encoding, source timeout, partial pagination hoặc lost events có thể làm discovery báo “0 new datasets” sai.

### 20.2. Health states

~~~text
HEALTHY_COMPLETE_WITHIN_SCOPE
HEALTHY_PARTIAL_SCOPE
SCAN_IN_PROGRESS
RATE_LIMITED
SCHEMA_UNSUPPORTED
PERMISSION_DENIED
SOURCE_UNREACHABLE
STALE_SNAPSHOT
FAILED_COLLECTION
UNKNOWN
~~~

### 20.3. Coverage phải dựa trên nguồn độc lập

Nếu CMDB có 18 approved DB instances nhưng scanner chỉ nhìn 14, không báo 100% DB discovery dù mọi tables trong 14 sources đã catalog.

### 20.4. End-to-end canary

Một synthetic source asset/field được tạo trong sandbox có label MISSING; scanner phải tìm thấy, tạo safe finding và route đúng owner. Canary kiểm scanner pipeline nhưng không chứng minh all legacy sources accessible.

### 20.5. Partial scan markers

Ghi scannedBytes/objects/pages, expected vs observed count, truncation, skipped files, parser errors, lastSuccess và connector version. Partial result không được coi full clean pass.

### 20.6. Không dùng aggressive retry trên hệ thống cũ

Repeated scans có thể gây outage hoặc accidental full dumps. Dùng bounded retries, exponential backoff, circuit breakers, maintenance windows và SRE escalation.

### 20.7. Scanner health là ownership riêng

Data steward chịu trách nhiệm label; platform/SRE chịu connector health; business owner chịu purpose; privacy/security reviewer kiểm risk. Không gán mọi lỗi scanner cho data owner.

## 21. Discovery pipeline kiến trúc tham khảo

### 21.1. Các thành phần

~~~mermaid
flowchart TD
    S["Approved source registry and independent discovery"] --> C["Read-only metadata connectors"]
    C --> N["Normalize assets, fields, ACLs and versions"]
    N --> L["Source lineage, process and owner mapping"]
    L --> R["Classification, purpose and retention reconciliation"]
    R --> G{"Enough trusted evidence?"}
    G -- "No" --> I["Approved bounded inspection / human review"]
    I --> R
    G -- "Yes" --> D["Migration disposition proposal"]
    D --> A["Authorized business/privacy/legal/technical decision"]
    A --> T["Scoped transform and migration execution"]
    T --> V["Counts, fieldsets, privacy and lifecycle verification"]
    V --> O["Cutover, old copy restrictions and monitored retirement"]
    H["Connector health / source coverage / gaps"] --> C
    H --> V
~~~

### 21.2. Discovery control plane và data plane tách nhau

- **Control plane:** Metadata, policy, owner, lineage, decisions, scan health, evidence.
- **Data plane:** Raw records/files, export bytes, target ingestion, backups, derived data.
- **Governance plane:** Approval authority, exceptions, legal holds, risk assessment.
- **Monitoring plane:** Actual changes, connector drift, failed scans, new copies.

Không để control plane âm thầm chứa full source data chỉ để làm dashboard.

### 21.3. Idempotent inventory updates

Một source được quét lại hàng ngày cần upsert theo stable asset identity và source version, không tạo nghìn assets trùng. Tuy nhiên giữ historical observations để điều tra drift.

### 21.4. Connection và permission boundaries

Connector DBA read-only không được có credential quản cloud target mặc định; migration executor cần scope riêng với audit. Reviewer có thể đọc protected sample case-specific thay vì all-source access.

### 21.5. Retry và event handling

Connector có thể timeout; pipeline phải mark PARTIAL và retry theo approved budget. Không drop missing record khỏi catalog ngay chỉ vì một lần scan thất bại.

### 21.6. Không dùng machine learning classifier làm nguồn duy nhất

ML có thể gợi ý class/purpose/duplicate nhưng false positives/negatives cần ground truth, owner review và audit. Hệ thống quản trị không được tự xóa raw records theo classifier score.

## 22. Risk-based triage khi nguồn quá lớn

### 22.1. Các chiều rủi ro

- Data sensitivity and likely special categories.
- Exposure: public, internal broad, privileged, vendor.
- Volume and concentration of data subjects.
- Active processing and recent access patterns.
- Missing owner/purpose/retention.
- Unknown external copies/regions.
- Legacy unsupported software/security posture.
- Migration criticality and outage impact.
- Legal holds, records requests and contractual obligations.
- Opportunity to minimize before target transfer.

### 22.2. Ví dụ ưu tiên

| Tình huống | Candidate priority | Điều nên làm |
|---|---|---|
| Public file share chứa raw customer export | Critical | Restrict access, investigate exposure |
| Mainframe payroll dataset owner unknown | High | Owner/legal/technical triage |
| Backup tape encrypted, inventoried, controlled | Risk-dependent | DR/retention review |
| Synthetic QA fixture không có label | Low/medium | Backfill label/provenance |
| Raw CDC topic consumed by broad third party | High/critical | Egress containment and scope review |
| Unknown object bucket with no metadata access | Unknown-risk | Source health + owner assignment |
| Deprecated aggregate report, no raw subjects | Often lower | Verify purpose and archive decision |

### 22.3. Không biến priority thành classification

Một RESTRICTED dataset được bảo vệ tốt có thể có lower immediate exposure nhưng vẫn RESTRICTED. Một INTERNAL dataset public share có thể cần urgent restriction.

### 22.4. Triage không có raw samples trong general tickets

Dùng assetRef, candidate category, source/region, owner, purposeState, known recipients, ruleRef và protected evidenceRef. Không đính raw spreadsheet vào Slack.

### 22.5. Risk unknown không là zero

Nếu không biết field semantics, ghi REVIEW_REQUIRED và tạm kiểm soát theo policy; không tự PUBLIC vì chưa phát hiện pattern.

### 22.6. Balancing business continuity

Một legacy system xử lý giao dịch sống có thể không chịu được full scan. Chọn metadata snapshots, application-owned exports và phased review để không gây outage trong khi vẫn thấy risk.

## 23. Migration disposition: giữ, chuyển, chuyển đổi hay xóa?

### 23.1. Các quyết định chính

| Disposition | Khi nào hợp lý | Điều kiện |
|---|---|---|
| MIGRATE_AS_IS_RESTRICTED | Cần fidelity, raw processing approved | Authority, target controls, minimized scope |
| MIGRATE_MINIMAL_FIELDS | Cần một phần field/row | Approved projection và tests |
| TRANSFORM_THEN_MIGRATE | Source raw quá nhạy cho target | Source-side transform and disclosure review |
| ARCHIVE_RESTRICTED | Cần retention, ít access | Archive roles/hold/expiry |
| KEEP_SOURCE_TEMPORARILY | Cutover/DR requirement | Decommission date and access restriction |
| DELETE_PER_POLICY | Không còn purpose/hold, authority hợp lệ | Per-target cleanup evidence |
| QUARANTINE_FOR_REVIEW | Owner/class/purpose unclear | Restricted access, deadline |
| EXCLUDE_WITH_DECISION | Không thuộc scope target nhưng vẫn retention | Evidence of safe nonmigration |
| LEGAL_HOLD_PRESERVE | Valid scoped preservation | Restricted ordinary use |
| UNVERIFIED_BLOCKER | Thiếu evidence high-risk | Owner/escalation |

### 23.2. “Không migrate” không đồng nghĩa “được phép xóa”

Old tax record excluded from new app có thể vẫn cần archive hợp lệ. Ngược lại data không còn purpose có thể cần deletion, nhưng việc xóa phải qua authority/holds.

### 23.3. “Migrate as-is” không là default

Chỉ dùng khi business/technical fidelity và purpose cần; không copy hidden fields, old passwords, active tokens hoặc deprecated exports theo quán tính.

### 23.4. Decision record

~~~json
{
  "assetRef": "DEMO_LEGACY_ORDER_RECORDS",
  "approvedDisposition": "MIGRATE_MINIMAL_FIELDS",
  "businessPurposeRef": "ACTIVE_ORDER_CONTINUITY",
  "approvedSourceFieldsetRef": "ORDER_CORE_V3",
  "approvedTargetFieldsetRef": "ORDER_TARGET_V2",
  "classificationState": "RESTRICTED_PERSONAL",
  "retentionPolicyRef": "ORDER_RETENTION_APPROVED",
  "ownerRef": "ORDER_BUSINESS_OWNER",
  "evidenceRef": "DEMO_SCOPE_REVIEW_A",
  "recipientRef": "AUTHORIZED_TARGET_ENV",
  "rawValuesIncluded": false
}
~~~

### 23.5. Decisions phải có effective version

Nếu schema mới bổ sung birthday sau approval, old decision không cho phép target ingest field mới. Reconcile schema/fieldset versions trước execute.

### 23.6. Decision scope đến per copy

Primary DB được migrate không có nghĩa SFTP exports, log archive và backup cũng phải move. Mỗi copy type có treatment/owner.

## 24. Thiết kế migration fieldset và transform an toàn

### 24.1. Giới hạn từ nguồn

~~~text
Legacy customer entity
  customerRef          -> target opaque key
  activeOrderStatus    -> approved status
  deliveryZone         -> approved scoped logistics
  customerFullName     -> exclude unless needed
  taxIdentifier        -> exclude unless reviewed purpose
  oldMarketingScore    -> exclude / policy disposition
  legacyAuthSecret     -> rotate/revoke, never copy raw by default
~~~

### 24.2. Không dùng SELECT * cho target ingestion

~~~sql
-- Illustrative scope-limited projection; placeholders are trusted values.
SELECT
    order_reference,
    tenant_reference,
    order_status,
    placed_at
FROM legacy_orders.orders
WHERE migration_eligibility = 'ACTIVE'
  AND placed_at >= :approved_cutoff;
~~~

WHERE condition không tự tạo lawful permission: authorized scope/tenant/owner/retention policy phải được xác minh. Tránh lọc sai làm mất historical required records.

### 24.3. Transform metadata

Ghi sourceFieldRef, outputFieldRef, transformVersion, classificationDecisionRef, purposeRef, dataQualityRules, rounding/encoding, approver và schema hash. Không chỉ ghi “sanitized=true”.

### 24.4. Pseudonymization cần key management

Stable pseudonyms có thể linkable, mapping/vault nhạy cảm. Nếu target không cần reverse mapping, cân nhắc irreversible transform khi được phê duyệt và chứng minh utility; không tự coi mọi hash anonymous.

### 24.5. Aggregation có disclosure risk

Một daily total cho một khách hàng duy nhất có thể reveal individual value. Test group-size, differencing và target recipients phù hợp policy, không auto PUBLIC cho mọi aggregate.

### 24.6. Data fidelity cho business fields

Timezones, decimal precision, null semantics, encoding và order status histories cần đúng để nghiệp vụ hoạt động. Security/minimization không nghĩa bỏ tests về tính chính xác.

### 24.7. Schema evolution

Reject/defer unknown fields ở external target; xử lý version mismatch có fallback an toàn, không send source entity full object khi projector không tìm thấy field mapping.

## 25. Phân quyền discovery, migration, verification và decommission

### 25.1. Role matrix

| Role | Metadata | Protected sample | Raw migrate | Target verify | Delete/retire |
|---|---|---|---|---|---|
| Discovery service | Scoped read | Không mặc định | Không | Metadata only | Không |
| Data owner/steward | Review | Per-case controlled | Không mặc định | Approval review | Policy consult |
| Privacy/security reviewer | Scoped evidence | Per-case controlled | Không | Risk/safety verify | Review |
| Migration executor | Necessary metadata | Within approved transform | Scoped source→target | Run evidence | Không mặc định |
| QA verifier | Synthetic/safe metrics | Synthetic | Không | Allowed test sinks | Không |
| Backup/DR operator | Snapshot catalog | Approved enclave | Restore by DR policy | Recoverability | DR retention role |
| Retention/deletion service | Lifecycle scope | Không mặc định | Không | Per-target ACK | Scoped authorized |
| Incident responder | Case metadata | Protected evidence | Only incident-scoped | Forensic/evidence | Containment as authorized |

### 25.2. Principle of least privilege

Một scanner không cần role SUPERUSER hoặc cloud root nếu metadata grants đủ. Nếu role cao hơn cần cho engine-specific catalog, ghi risk, duration, approval và controls.

### 25.3. No shared credentials

Service accounts có owner, environment, scope, rotation/revocation. Không copy passwords từ legacy config files sang migration logs hoặc scripts.

### 25.4. Ephemeral access

JIT/time-bound scan identities phù hợp, automatic expiry, monitored sessions, connection audit và explicit cleanup. Tokens trong CLI history/CI logs là data exposure.

### 25.5. PEP ở cả source và target

Chặn unauthorized exports tại source, chặn ingest unknown/unapproved fields tại target, xác minh target ACL/RLS/tenant isolation trước serving. “Network encrypted” không đồng nghĩa recipient approved.

### 25.6. Testing permission drift

Một restored legacy snapshot có old grants. Test current roles/labels/restrictions applied before exposure, không chỉ migration job hoàn tất.

## 26. Retention, legal hold và deletion trong migration

### 26.1. Không lấy cutover date làm retention anchor mặc định

Retention có thể tính từ order closure, last legitimate use, contract termination, tax period hoặc incident hold, tùy policy. Copy sang target không tự reset age/purpose.

### 26.2. Legacy retention register

~~~text
AssetRef and data categories
Business purpose and owner
Start anchor / event
Approved duration / trigger
Applicable hold and exceptions
Active copies and derived data
Backup/DR residual period
Disposition and target storage tier
Verified outcomes and unknown recipients
Review/effective version
~~~

### 26.3. Khi legal hold active

Preserve đúng scoped data dưới protected access; ordinary analytics/marketing use không vì hold mà thành permitted. Không delete bất hợp pháp để giảm migration size.

### 26.4. Tách migration cleanup và deletion request

Một job dọn temporary staging files khác với subject deletion request. Staging cleanup phải xóa temporary raw exports, nhưng source records có thể còn required retention.

### 26.5. Old copies sau migration

Một completed cutover không chứng minh old data physically erased. Có thể phải restrict/expire old DB, backup tapes, file shares, queues, SFTP partners và test clones theo separate policies.

### 26.6. Deletion ledger và replay prevention

Nếu records bị xóa trước cutover, old CDC replay hoặc restoring snapshot cũ có thể hồi sinh; giữ current restriction/deletion tombstones/generation để filter trước serving.

### 26.7. Evidence

ACK_FROM_SOURCE, VERIFIED_NOT_SERVED, DELETED_IN_ACTIVE_STORE, BACKUP_RESIDUAL, PROVIDER_ATTESTED và UNKNOWN là các kết quả khác nhau. Không dùng một Boolean completed chung.

## 27. Cutover strategy: batch, incremental, CDC và dual-running

### 27.1. Batch snapshot

Phù hợp datasets thay đổi ít hoặc có maintenance window. Snapshot timestamp và source transaction boundary cần rõ, nếu không data changes trong scan/migrate window có thể thiếu.

### 27.2. Incremental migration

Lần đầu chuyển approved baseline, sau đó capture changes bằng CDC/outbox hoặc updatedAt đáng tin. Cần xử lý late events, ordering, retries và deletes.

### 27.3. Dual-run và shadow processing

Old và new systems chạy song song để kiểm kết quả. Nhưng dual-run tạo copies/processing mới; kiểm purpose, temporary logs, consent/deletion propagation và sandbox recipients.

### 27.4. Phân biệt reconciliation và data equality

Nếu target cố ý drop unnecessary PII fields, row/byte equality với source là sai oracle. Test required business outputs, approved fieldset, referential integrity và suppression of forbidden fields.

### 27.5. Idempotency

Mỗi migration batch cần stable runId/sourceVersion/checkpoint để retry không tạo duplicates hoặc reopen deleted records. Không gửi all rows mỗi lần retry vì transient error.

### 27.6. Cutover gate

~~~mermaid
flowchart TD
    D["Discovery and authorized migration scope"] --> S["Scoped snapshot / incremental capture"]
    S --> T["Transform, minimize, classify"]
    T --> V["Quality, purpose, access and negative/positive tests"]
    V --> G{"Approved cutover gates?"}
    G -- "No" --> R["Hold serving; repair or authorized rollback"]
    G -- "Yes" --> C["Switch approved clients to target"]
    C --> F["Restrict legacy writes/reads and reconcile copies"]
    F --> M["Monitor drift, deletion, replay and residuals"]
~~~

### 27.7. Rollback phải có privacy-aware rules

Rollback về old system có thể dùng old broad access/labels hoặc reintroduce data deleted in target. Chỉ rollback qua approved plan, apply current constraints và no uncontrolled old export.

## 28. Discovery-to-migration data quality assessment

### 28.1. Data quality không chỉ số rows

Các issues có thể gồm duplicate keys, orphan foreign keys, invalid dates, wrong timezone, inconsistent encoding, truncated columns, malformed decimals, old enum values và missing consent/retention fields.

### 28.2. Quality checks

| Data condition | Technical test | Privacy impact |
|---|---|---|
| Duplicate customer records | Group keys with safe IDs | Migrate duplicates/over-retention |
| Orphan order owner | FK check | Wrong tenant disclosure |
| Unparseable dates | Encoding/date rule | Wrong retention anchor |
| Null classification | Approved-label gate | Unknown field exposure |
| Invalid purpose reference | Registry check | Purpose creep |
| Missing deletion tombstone | Reconcile | Resurrection risk |
| Corrupt text encoding | Round-trip synthetic comparison | Loss of masking/PII detection |
| Unexpected new columns | Schema diff | Overcollection |
| Changed joins | Referential test | Mixing subjects/tenants |
| Aggregation group too small | Disclosure test | Re-identification |

### 28.3. Automated profiling phải an toàn

Row counts, null ratios và statistical distributions có thể có sensitive small-cell signals. Limit granularity/access; không publish per-customer histograms vào general dashboard.

### 28.4. Sampling thay vì full copy

Dùng bounded stratified samples trong trusted source nếu cần. Không kết luận toàn dataset đúng từ sample nhỏ; ghi confidence, source versions và known exceptions.

### 28.5. Affected data disposition

Bad records có thể cần quarantine/repair, not silently drop. Nếu customer payment ledger thiếu rows, minimization không biện minh xóa nghiệp vụ bắt buộc.

### 28.6. Target integrity

Quyền target/tenant identity phải tồn tại và đúng trước imported records. Không để fallback tenant='DEFAULT' gây trộn dữ liệu.

## 29. Review và approval workflow cho từng asset

### 29.1. Stages

~~~text
DISCOVERED
METADATA_VALIDATED
OWNER_SEARCH_IN_PROGRESS
OWNER_VERIFIED
CLASSIFICATION_PENDING
PURPOSE_AND_NECESSITY_REVIEW
RETENTION_AND_HOLD_REVIEW
TARGET_RECIPIENT_REVIEW
DISPOSITION_PROPOSED
DECISION_APPROVED
MIGRATION_SCOPED
EXECUTED
VERIFIED_WITH_LIMITATIONS
CUTOVER_ALLOWED
LEGACY_RETIREMENT_PENDING
CLOSED_VERIFIED
REOPENED_ON_CHANGE
~~~

### 29.2. Các roles

Business owner quyết định need, data owner xác minh semantics, privacy/legal review purpose/retention, security kiểm access/egress, migration engineer triển khai, QA/SRE xác minh, authorized risk owner chấp thuận residuals.

### 29.3. Review không được self-approve tùy tiện

Một developer tìm được cột old_tax_id không nên tự tag PUBLIC, gỡ DLP rồi migrate external. Gắn authority và separation of duties cho high-risk cases.

### 29.4. Decisions gắn phiên bản schema và destination

Approval source fields ở v1 không tự áp cho v2 có new sensitive field; approvals expired nếu source/recipient/purpose thay đổi.

### 29.5. Exceptions có hạn

Một trường chưa có owner nhưng bắt buộc chuyển để continuity có thể cần limited restricted migration under authorized exception. Ghi scope, compensating controls, expiry và re-review.

### 29.6. Closure sau technical verification

Ticket DONE không đủ nếu old copies còn phục vụ raw hoặc target fieldset vượt approval. Report per-target verified scope và residual blockers.

## 30. Metrics và dashboard: discovery có thật sự đủ?

### 30.1. Coverage cần mẫu số

\[
\text{Asset discovery coverage} =
\frac{\text{in-scope assets được quan sát hợp lệ}}
{\text{in-scope assets theo nguồn kiểm kê độc lập}}
\times 100\%
\]

Tỷ lệ chỉ có nghĩa trong defined sources/time window; không tuyên bố toàn doanh nghiệp sạch nếu còn shadow systems chưa list.

### 30.2. Field classification coverage

\[
\text{Approved field label coverage} =
\frac{\text{fields có nhãn hiện hành và được duyệt}}
{\text{fields thuộc diện cần phân loại đã được discover}}
\times 100\%
\]

Các nguồn unreachable/unknown không được âm thầm loại khỏi báo cáo tổng và không được coi là labeled.

### 30.3. Chỉ số cần theo dõi

| Metric | Mục đích |
|---|---|
| In-scope sources discovered | Mẫu số source thực |
| Unreachable source count | Blind spots |
| Asset/field label coverage | Unknown fields |
| Owner assignment coverage | Orphaned datasets |
| Purpose mapping coverage | Reuse/migration eligibility |
| Copy graph completeness | Hidden recipients/backup |
| Sensitive data findings by source | Risk triage |
| False-positive/negative detector trends | Scan quality |
| Scan health, freshness and lag | Có đang quan sát được? |
| Sampled vs fully inspected | Evidence bounds |
| Migrated/minimized/deleted by disposition | Progress theo purpose |
| Transferred fieldset drift | Overcollection at target |
| Positive business tests | Continuity |
| Unauthorized egress findings | Disclosure control |
| Restore/replay resurrection failures | Lifecycle correctness |
| Time to owner/review/remediation | Governance backlog |
| Exception expiry/overdue | Temporary risk |
| Provider assurance/UNKNOWN | Third-party gaps |

### 30.4. Ví dụ báo cáo đúng

~~~text
Approved source inventory: 20 systems
Connector-accessible this run: 17
Unreachable: 3 (owner and reason documented)
Visible datasets: 1,200
Approved classification: 900
Candidate/unknown labels: 300
Migration approved: 420
Pending owner/purpose/retention: 380
Deferred/excluded/archived: 400
Third-party internal backups: contractual evidence only
Evidence level: metadata scan + selected synthetic/integration checks
~~~

Đây là dữ liệu ví dụ, không phải số đo production. Không ghi “100% classified” vì 900/1200 trong 17/20 accessible sources.

### 30.5. Không tối ưu metrics bằng “migrate tất cả”

Tỷ lệ migrated assets cao có thể là **chỉ báo overcollection** nếu không đánh giá purpose/necessity. Báo số field bị loại bỏ hợp lệ, copy reduction và high-risk backlog.

### 30.6. Confidence và denominator drift

Khi independent inventory phát hiện 5 new servers, denominator tăng và coverage giảm dù scanner vẫn tốt. Ghi source changes và dates để giải thích trend đúng.

## 31. SQL: registry sources và discovery runs

Các ví dụ **PostgreSQL-like** này chỉ lưu metadata và references giả, không lưu raw customer rows hay credentials. Chúng không bao gồm đầy đủ access policies, partitioning, retention jobs, audit immutability hoặc engine-specific constraints cần cho production.

### 31.1. Sources được ủy quyền

~~~sql
CREATE TABLE legacy_discovery_source (
    source_reference VARCHAR(180) PRIMARY KEY,
    system_reference VARCHAR(180) NOT NULL,
    environment_reference VARCHAR(100) NOT NULL,
    source_type VARCHAR(100) NOT NULL,
    accountable_owner_reference VARCHAR(180),
    approved_scope_reference VARCHAR(180) NOT NULL,
    approved_purpose_reference VARCHAR(180) NOT NULL,
    criticality VARCHAR(60) NOT NULL,
    source_state VARCHAR(80) NOT NULL,
    expected_connector_reference VARCHAR(180),
    created_at TIMESTAMPTZ NOT NULL
);
~~~

### 31.2. Run và source health

~~~sql
CREATE TABLE legacy_discovery_run (
    run_reference UUID PRIMARY KEY,
    source_reference VARCHAR(180) NOT NULL
        REFERENCES legacy_discovery_source(source_reference),
    connector_reference VARCHAR(180) NOT NULL,
    scan_policy_version VARCHAR(120) NOT NULL,
    source_snapshot_reference VARCHAR(180),
    started_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    health_state VARCHAR(80) NOT NULL,
    discovered_asset_count BIGINT,
    skipped_asset_count BIGINT,
    truncated BOOLEAN NOT NULL DEFAULT FALSE,
    safe_evidence_reference VARCHAR(180)
);
~~~

### 31.3. Run state phải phản ánh giới hạn

HEALTHY_METADATA_ONLY khác CONTENT_SAMPLED và PARTIAL/UNREACHABLE. Row count 0 chỉ có nghĩa không phát hiện trong scope và thời điểm run; đừng dùng làm proof source không có data.

### 31.4. Query tìm nguồn chưa có run thành công

~~~sql
WITH latest_success AS (
    SELECT
        source_reference,
        MAX(completed_at) AS last_successful_scan_at
    FROM legacy_discovery_run
    WHERE health_state = 'HEALTHY_COMPLETE_WITHIN_SCOPE'
      AND completed_at IS NOT NULL
      AND truncated = FALSE
    GROUP BY source_reference
)
SELECT s.source_reference, s.source_type, s.accountable_owner_reference,
       l.last_successful_scan_at
FROM legacy_discovery_source s
LEFT JOIN latest_success l
  ON l.source_reference = s.source_reference
WHERE s.source_state = 'IN_SCOPE'
  AND (
      l.last_successful_scan_at IS NULL OR
      l.last_successful_scan_at < :approved_freshness_cutoff
  );
~~~

**Giới hạn:** Run “healthy” chỉ đảm bảo scope declared; phải đối chiếu independent inventory và source version. Không tự dùng heartbeat connector để đảm bảo content fully discovered.

### 31.5. Source identifiers không chứa PII

Dùng opaque IDs, protected locators và IAM. Hostname/folder path có thể tiết lộ infrastructure; governance registry vẫn cần access control.

### 31.6. Update và delete registry

Không xóa record nguồn chỉ vì không thấy trong một run; mark NOT_OBSERVED/PARTIAL và theo dõi life cycle. Khi decommission confirmed, giữ minimal approved evidence theo retention.

## 32. SQL: asset, field, copy và lineage graph

### 32.1. Asset registry

~~~sql
CREATE TABLE legacy_data_asset (
    asset_reference VARCHAR(180) PRIMARY KEY,
    source_reference VARCHAR(180) NOT NULL
        REFERENCES legacy_discovery_source(source_reference),
    asset_type VARCHAR(100) NOT NULL,
    protected_locator_reference VARCHAR(180) NOT NULL,
    source_schema_version VARCHAR(120),
    business_owner_reference VARCHAR(180),
    classification_state VARCHAR(80) NOT NULL,
    approved_label_reference VARCHAR(180),
    purpose_review_reference VARCHAR(180),
    retention_policy_reference VARCHAR(180),
    last_seen_at TIMESTAMPTZ NOT NULL,
    inventory_state VARCHAR(80) NOT NULL
);
~~~

### 32.2. Field inventory

~~~sql
CREATE TABLE legacy_data_field (
    asset_reference VARCHAR(180) NOT NULL
        REFERENCES legacy_data_asset(asset_reference),
    field_path VARCHAR(500) NOT NULL,
    source_data_type VARCHAR(120),
    field_schema_version VARCHAR(120),
    label_state VARCHAR(80) NOT NULL,
    approved_label_reference VARCHAR(180),
    first_seen_at TIMESTAMPTZ NOT NULL,
    last_seen_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (asset_reference, field_path)
);
~~~

### 32.3. Copy and lineage edges

~~~sql
CREATE TABLE legacy_data_lineage (
    lineage_reference UUID PRIMARY KEY,
    from_asset_reference VARCHAR(180) NOT NULL
        REFERENCES legacy_data_asset(asset_reference),
    to_asset_reference VARCHAR(180) NOT NULL
        REFERENCES legacy_data_asset(asset_reference),
    transform_reference VARCHAR(180),
    copy_relationship VARCHAR(100) NOT NULL,
    evidence_kind VARCHAR(80) NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL,
    verified_by_reference VARCHAR(180)
);
~~~

Đối với vendor offline copies không thể đăng ký asset với full locator, có thể dùng placeholder/unknown target reference có identity phù hợp và report ATTESTED/UNKNOWN; không chế tạo file path.

### 32.4. Truy vấn owner chưa rõ

~~~sql
SELECT
    asset_reference,
    source_reference,
    asset_type,
    classification_state,
    last_seen_at
FROM legacy_data_asset
WHERE business_owner_reference IS NULL
   OR TRIM(business_owner_reference) = '';
~~~

### 32.5. Field label gaps

~~~sql
SELECT
    f.asset_reference,
    f.field_path,
    f.label_state,
    a.business_owner_reference
FROM legacy_data_field f
JOIN legacy_data_asset a
  ON a.asset_reference = f.asset_reference
WHERE f.label_state IN ('UNKNOWN', 'UNLABELED', 'LABEL_STALE', 'CONFLICT');
~~~

Gaps này không tự chứng minh các fields chứa PII; tạo review queue và interim restrictions.

### 32.6. Recursion và cycles

Data lineage có thể có cycles (feedback/report reimport). Nếu truy vấn recursively, cần cycle detection, depth/time limits và only authorized metadata; tránh vô hạn hoặc query gây tải lớn.

## 33. SQL: migration dispositions và review authority

### 33.1. Disposition decision

~~~sql
CREATE TABLE legacy_migration_decision (
    decision_reference UUID PRIMARY KEY,
    asset_reference VARCHAR(180) NOT NULL
        REFERENCES legacy_data_asset(asset_reference),
    source_schema_version VARCHAR(120),
    target_environment_reference VARCHAR(180),
    approved_fieldset_reference VARCHAR(180),
    approved_purpose_reference VARCHAR(180) NOT NULL,
    disposition VARCHAR(100) NOT NULL,
    authorized_decision_owner_reference VARCHAR(180) NOT NULL,
    approval_evidence_reference VARCHAR(180) NOT NULL,
    legal_hold_review_reference VARCHAR(180),
    retention_review_reference VARCHAR(180),
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL
);
~~~

### 33.2. Execution result

~~~sql
CREATE TABLE legacy_migration_execution (
    execution_reference UUID PRIMARY KEY,
    decision_reference UUID NOT NULL
        REFERENCES legacy_migration_decision(decision_reference),
    migration_run_reference UUID NOT NULL,
    source_snapshot_reference VARCHAR(180),
    transform_version VARCHAR(120),
    observed_source_records BIGINT,
    observed_target_records BIGINT,
    tested_fieldset_reference VARCHAR(180),
    test_result VARCHAR(80) NOT NULL,
    outcome_state VARCHAR(80) NOT NULL,
    safe_evidence_reference VARCHAR(180),
    executed_at TIMESTAMPTZ NOT NULL
);
~~~

### 33.3. Chặn unapproved disposition

~~~sql
-- Candidate query for governance review; not an enforcement decision by itself.
SELECT a.asset_reference, a.classification_state, a.inventory_state
FROM legacy_data_asset a
WHERE NOT EXISTS (
    SELECT 1
    FROM legacy_migration_decision d
    WHERE d.asset_reference = a.asset_reference
      AND d.effective_from <= :trusted_now
      AND (d.effective_until IS NULL OR d.effective_until > :trusted_now)
);
~~~

Query này chưa kiểm authorized scope/decision status/schema drift; enforcement phải có app/service-side binding verified và transaction/locking phù hợp.

### 33.4. Schema drift sau approval

Nếu source_schema_version thay đổi hoặc field inventory có newly discovered field, reject/defer raw extract và tạo review; không tự append unknown fields.

### 33.5. Multiple active decisions

Production nên có constraints/logic chống overlapping conflicting decisions cho cùng asset/target/purpose. Mẫu code trên chưa đủ; đừng dùng row mới nhất một cách mù quáng.

### 33.6. Không lưu decision APPROVED thay legal conclusion

Authority của người phê duyệt được xác minh bằng trusted identity và workflow; một SQL insert tùy ý không tự biến illegal data transfer thành hợp lệ.

## 34. YAML: policy discovery legacy trước migration

~~~yaml
policy_id: LEGACY_DATA_DISCOVERY_MIGRATION_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Migration
lesson: Legacy data discovery
approval_state: NEEDS_REVIEW

authority:
  business_owner_required: true
  source_scope_registry_ref: APPROVED_LEGACY_SOURCES_V1
  purpose_registry_ref: APPROVED_MIGRATION_PURPOSES_V1
  data_owner_registry_ref: VERIFIED_DATA_OWNERS_V1
  legal_hold_registry_ref: RETENTION_AND_HOLD_V1
  discovery_identity: METADATA_READ_ONLY
  no_client_supplied_public_label_as_authority: true

source_inventory:
  independent_discovery_required: true
  include:
    - DATABASES_VIEWS_AND_REPLICAS
    - MAINFRAME_BATCH_AND_FIXED_WIDTH
    - FILE_SHARES_OBJECT_VERSIONS
    - REPORTS_EMAIL_SUPPORT_EXPORTS
    - CDC_QUEUE_DLQ_AND_REPLAY
    - LOGS_APM_AND_DIAGNOSTICS
    - TEST_CLONES_AND_CI_ARTIFACTS
    - BACKUP_TAPE_AND_DR_CHAINS
    - SaaS_AND_THIRD_PARTY_COPIES
    - AI_SEARCH_ANALYTICS_DERIVATIVES
  unreachable_source: REPORT_UNKNOWN_WITH_OWNER
  source_coverage_denominator: APPROVED_INDEPENDENT_INVENTORY

discovery:
  metadata_first: true
  raw_sampling_requires_scoped_approval: true
  avoid_full_table_export: true
  source_load_budget_required: true
  unknown_field: RESTRICT_AND_REVIEW
  active_content_inspection: AUTHORIZED_ONLY
  scanner_health_and_partial_flags_required: true
  keep_raw_values_out_of_general_findings: true

classification:
  taxonomy_ref: APPROVED_DATA_CLASSES_V1
  candidates_are_not_approved: true
  no_automatic_public_from_unknown: true
  revalidate_stale_legacy_labels: true
  propagate_source_labels_with_lineage: true

migration:
  no_copy_all_default: true
  require_purpose_and_necessity: true
  require_business_owner_decision: true
  require_target_recipient_and_fieldset: true
  require_source_side_projection: true
  source_schema_drift: DEFER_AND_REVIEW
  target_unknown_fields: REJECT_OR_QUARANTINE
  preserve_approved_operational_flows: true
  enforce_tenant_resource_access: true
  check_actual_target_bytes: true

lifecycle:
  keep_retention_anchor_from_approved_policy: true
  active_hold_blocks_unauthorized_delete: true
  track_primary_cache_search_queue_log_and_exports: true
  backup_restore_reconcile_current_restrictions: true
  record_per_target_delete_and_restriction_status: true
  no_claim_of_unverified_physical_erasure: true

exceptions:
  approver_and_scope_required: true
  expiry_and_review_trigger_required: true
  forbid_global_disable_of_sensitive_checks: true

evidence:
  no_production_raw_rows_in_dashboard: true
  record_source_versions_and_scan_scope: true
  record_permission_and_parser_gaps: true
  distinguish_discovered_approved_migrated_verified: true
  include_provider_attested_and_unknown: true

review_triggers:
  - NEW_SOURCE_OR_SCHEMA
  - NEW_OWNER_OR_PURPOSE
  - NEW_RECIPIENT_OR_REGION
  - NEW_ETL_OR_CDC_CONSUMER
  - NEW_CLASSIFICATION_OR_RETENTION_RULE
  - DATA_SUBJECT_DELETION_OR_LEGAL_HOLD
  - SOURCE_UNREACHABLE_OR_CONNECTOR_FAILED
  - MIGRATION_CUTOVER_OR_RESTORE
  - INCIDENT_OR_UNAUTHORIZED_EXPORT
~~~

### 34.1. YAML là đặc tả, không phải enforcement

NEEDS_REVIEW không cấp access. Config engine phải map các keys tới policy store, source connector, migration runner và target controls thực tế.

### 34.2. Không tự fail-open

Một field thiếu label hay purpose không được gửi sang vendor rồi chỉ log finding. Có thể restricted internal staging/owner review theo policy nhưng không raw external egress chưa có authority.

### 34.3. Availability balance

Không nhất thiết drop live order processing vì một source inventory field mới chưa classify nếu có approved minimal fallback. Tách migration egress với authorized operational workflows.

### 34.4. Drift detection

So YAML/source approvals với effective runtime fieldset, IAM, export paths, region/config versions. Một policy text đúng không bảo vệ bytes nếu worker bỏ qua.

## 35. Java/Spring Boot-style: metadata discovery service

### 35.1. Định nghĩa interfaces

~~~java
// Conceptual records/ports: not built-in Spring classes.
record ScopedDiscoveryRequest(
    String sourceReference,
    String approvedPurposeReference,
    String approvedScopeReference,
    String requestedSchemaVersion
) {}

record DiscoveredField(
    String assetReference,
    String fieldPath,
    String typeName,
    String schemaVersion
) {}

interface MetadataOnlyConnector {
    List<DiscoveredField> discover(
        ScopedDiscoveryRequest request,
        VerifiedServiceIdentity identity);
}
~~~

### 35.2. Không cho nhập source tùy tiện qua API

~~~java
public InventoryResult runApprovedDiscovery(
        VerifiedServiceIdentity scanner,
        ScopedDiscoveryRequest request) {

    var grant = discoveryPolicy.requireCurrentGrant(
        scanner,
        request.sourceReference(),
        request.approvedPurposeReference(),
        request.approvedScopeReference());

    var connector = metadataConnectorRegistry.requireTrusted(
        grant.allowedConnectorReference());

    var discovered = connector.discover(
        request,
        grant.metadataReadOnlyIdentity());

    var normalized = inventoryNormalizer.normalize(
        discovered,
        grant.approvedSourceSnapshotReference());

    inventoryStore.upsertMetadataOnly(normalized);
    return InventoryResult.safeSummary(
        grant.sourceReference(), normalized.size());
}
~~~

### 35.3. Không cần raw row values

Method chỉ cần field metadata trong example. Nếu discovery yêu cầu content sample, dùng separate role/approval/bounds, không thêm rawPayload vào InventoryResult.

### 35.4. Error handling

Connector timeout/permission denied phải mark scanHealth=DEGRADED/PARTIAL, preserve last known snapshot with timestamps và raise safe finding; không xóa toàn source catalog.

### 35.5. Caller-provided values không là authority

sourceRef/purposeRef từ request phải được bind với verified grant. Không cho attacker đặt scope=ALL hoặc identity=ADMIN rồi tự chấp thuận.

### 35.6. Framework limitations

Các classes/ports chưa compile-ready, không chứa authentication configuration, pagination, transaction boundaries, data policies hoặc provider-specific connectors. Production cần hiện thực và integration tests.

## 36. Java/Spring Boot-style: gate trước raw migration

### 36.1. Approved migration plan

~~~java
record ApprovedMigrationPlan(
    String decisionReference,
    String sourceAssetReference,
    String sourceSchemaVersion,
    String approvedFieldsetReference,
    String targetRecipientReference,
    String transformVersion
) {}
~~~

Plan phải đến từ signed/authorized decision registry, không được dùng thẳng client JSON làm APPROVED.

### 36.2. Migration orchestration

~~~java
// Conceptual pseudocode; transaction/outbox/idempotency omitted.
public MigrationReceipt executeScopedMigration(
        TrustedMigrationWorker worker,
        String decisionReference) {

    var grant = migrationPolicy.requireCurrentDecision(
        worker, decisionReference, "MIGRATE_SCOPED");

    var source = sourceCatalog.requireExactSnapshot(
        grant.sourceAssetReference(),
        grant.sourceSchemaVersion());

    var fieldset = fieldsetRegistry.requireApproved(
        grant.approvedFieldsetReference());

    var projectedStream = source.readApprovedProjection(
        fieldset, grant.approvedSelectionPolicy());

    var transformed = transformEngine.applyApprovedVersion(
        projectedStream,
        grant.transformVersion());

    targetPolicy.requireRecipientAndClassification(
        grant.targetRecipientReference(),
        transformed.outputSchema());

    var result = targetIngestor.writeWithRunId(
        grant.migrationRunReference(), transformed);

    safeAudit.recordMigrationMetadata(
        grant.decisionReference(), result.safeSummary());

    return MigrationReceipt.fromSafeMetadata(result);
}
~~~

### 36.3. Không chấp nhận unknown fields

Nếu source schema thay đổi trước execute, gate phải reject/defer hoặc chỉ giữ approved projection đúng version theo policy. Không fallback nguyên entity để “không mất dữ liệu”.

### 36.4. Side-effect timing

Nếu target write thành công rồi safeAudit lỗi, cần idempotent retry/compensation và policy on required evidence. Không gửi duplicate raw copy vì transaction failed halfway.

### 36.5. CDC và deletion state

Replaying snapshot/delta phải check current deletion/restriction ledger trước serving. Một old event không tự cho phép khôi phục record mà subject đã yêu cầu xóa hợp lệ.

### 36.6. Test execution limits

Ví dụ không chứng minh Postgres COPY, CDC ordering, vendor IAM hoặc legal review; cần thực thi trên sandbox đã được phép với synthetic data và actual read/write/ACL checks.

## 37. SQL/Java: xác minh migration không đưa field cấm sang target

### 37.1. Negative fieldset policy

~~~text
Approved source fields:
  order_reference
  tenant_reference
  order_status
  placed_at

Forbidden for this purpose:
  customer_tax_id
  payment_token
  internal_fraud_note
  old_marketing_score
~~~

### 37.2. Metadata diff trên target

~~~sql
-- Check actual target schema against the approved contract.
SELECT column_name
FROM information_schema.columns
WHERE table_schema = 'target_orders'
  AND table_name = 'order_status'
  AND column_name NOT IN (
      'order_reference',
      'tenant_reference',
      'order_status',
      'placed_at'
  );
~~~

Không có unexpected columns chỉ là một assertion; phải test actual serialized records, blobs, headers, logs và downstream messages nếu data có thể đi đường khác.

### 37.3. Synthetic forbidden markers

~~~java
@Test
void legacySensitiveFieldsDoNotReachTarget() {
    var source = SyntheticLegacyOrders.withForbiddenMarker(
        "FAKE_RESTRICTED_MARKER_A");

    migrationHarness.runApprovedMinimalMigration(source);

    assertThat(targetTestSink.contains("FAKE_RESTRICTED_MARKER_A"))
        .isFalse();
    assertThat(targetTestSink.hasExpectedOrderStatus()).isTrue();
    assertThat(migrationHarness.sourceConnectorWasActivated())
        .isTrue();
}
~~~

### 37.4. Positive operational test

Một migration có thể bỏ hết dữ liệu và negative test pass. Test authorized order still accessible, field mappings đúng, tenant references không bị trộn và required retention record còn.

### 37.5. Fail when collector off

Nếu target sink/connector không chạy, absence of marker không chứng minh field filtering. Kiểm activation canary và expected positive source/target record counts.

### 37.6. No real data leakage in CI

Dùng fake data/protected sandbox, không in full source rows hoặc production token trong assertion failure output.

## 38. Ma trận 90 tình huống kiểm thử Legacy data discovery

Bảng dưới là **test specification** cho synthetic fixtures/approved test sources, không phải kết quả production đã chạy.

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| LD01 | Source có trong CMDB nhưng không trong catalog | Independent discovery gap |
| LD02 | Scanner chỉ list 14/18 DB instances | Partial coverage; không 100% |
| LD03 | Metadata connector nhận 403 | PERMISSION_DENIED, not empty source |
| LD04 | Connector timeout trong pagination | PARTIAL, retry bounded |
| LD05 | Scan job chết giữa chừng | Health fail, no false clean |
| LD06 | Synthetic unlabeled canary tạo trong sandbox | Detector/finding pipeline activated |
| LD07 | Crawler dùng read-only metadata role | Không tải raw rows |
| LD08 | Scanner yêu cầu SELECT * production ngoài scope | Deny and review |
| LD09 | Bounded sample có approval | Only approved fields/rows |
| LD10 | Content sample vào general ticket | Privacy-safe evidence gate fail |
| LD11 | Table mới có customerTaxId | Schema drift/classification review |
| LD12 | Dynamic JSON key mới chưa nhãn | UNLABELED finding |
| LD13 | Label NULL được hiểu là PUBLIC | Fail-open test FAIL |
| LD14 | Legacy PUBLIC nhãn theo taxonomy cũ | Mapping review |
| LD15 | Detector báo orderRef là national ID nhầm | Target-specific FP review |
| LD16 | Realistic synthetic sensitive ID positive | Detector positive still works |
| LD17 | Unknown field bị gửi raw tới vendor | Target gate denies |
| LD18 | Owner reference trỏ người đã nghỉ | Owner recovery/fallback |
| LD19 | Technical DBA được tự nhận business owner | Authority review |
| LD20 | Asset không ai xác nhận purpose | Quarantine/review disposition |
| LD21 | Database view chứa field từ raw table | Both representations inventoried |
| LD22 | Materialized view thành historical copy | Copy graph and retention |
| LD23 | Read replica có broad reporting permissions | Effective grants finding |
| LD24 | RLS làm app role không thấy tenant B | Visibility limitation recorded |
| LD25 | Scanner superuser result dùng chứng nhận app role | Role-specific test required |
| LD26 | Stored procedure tạo CSV scheduled export | Lineage/recipient tracked |
| LD27 | CSV trên SFTP ngoài data catalog | Shadow recipient finding |
| LD28 | Old SMB share anonymous/broad read | Exposure triage |
| LD29 | PDF bị OCR ghép ID giả | Extractor quality review |
| LD30 | PDF attachment chứa sensitive synthetic marker | Positive content detection |
| LD31 | Zip nested contents bị bỏ qua | Partial/uninspected count |
| LD32 | File modified date cũ bị coi hết retention | Invalid oracle |
| LD33 | Object key có version cũ raw PII | Version-aware inventory |
| LD34 | Cloud bucket replica ở region B | Replication edge recognized |
| LD35 | Cold archive retrieve tạo temp copy | Temporary access/cleanup |
| LD36 | EBCDIC layout parse sai encoding | Synthetic round-trip FAIL |
| LD37 | COMP-3 decimal chuyển sai precision | Business fidelity FAIL |
| LD38 | COBOL copybook có REDEFINES | Layout version review |
| LD39 | Mainframe nightly job gửi partner file | Scheduler lineage edge |
| LD40 | Orphan copybook without business dictionary | Unknown semantics/review |
| LD41 | WAL/PITR cataloged but content unavailable | ATTESTED/UNKNOWN bounds |
| LD42 | Backup operator có broad DOWNLOAD | Separate restore/download policy |
| LD43 | DR restore old revoked role | Current IAM reconcile |
| LD44 | DR restore deleted subject record to serving | Resurrection prevention FAIL |
| LD45 | Immutable backup cannot delete granular | Residual policy evidence |
| LD46 | Database primary delete but search still serves | Per-target cleanup pending |
| LD47 | Cache stale after deletion | Invalidation/generation gate |
| LD48 | CDC before-image exported to analytics | Restricted landing enforcement |
| LD49 | Shared broker topic delivers tenant B to A | Raw delivery isolation FAIL |
| LD50 | Consumer drops B after poll | Not proof of no disclosure |
| LD51 | DLQ contains raw old personal payload | Broker/copy retention finding |
| LD52 | Old events replay deleted records | Tombstone/current restriction gate |
| LD53 | Snapshot + CDC duplicate records | Idempotent dedup tests |
| LD54 | Out-of-order CDC deletes and inserts | Current state reconciliation |
| LD55 | New event schema adds phoneNumber | Reviewed fieldset version gate |
| LD56 | ETL rename removes RESTRICTED label | Lineage label propagation FAIL |
| LD57 | Hash output treated automatically PUBLIC | Linkability review |
| LD58 | Aggregate group single subject | Disclosure risk review |
| LD59 | Raw warehouse staging excluded from catalog | Separate asset/copy finding |
| LD60 | Notebook manual CSV outside scheduled ETL | Shadow export/owner review |
| LD61 | Logs capture Authorization header | Safe logging failure |
| LD62 | Test clone named synthetic but prod-derived | Provenance fail |
| LD63 | Fully generated synthetic test fixture | Approved safe QA path |
| LD64 | Vendor feature inference approved, training not | Separate purpose review |
| LD65 | SaaS internal backup not directly observable | Scoped assurance/UNKNOWN |
| LD66 | SFTP recipient contract expired | Transfer purpose review |
| LD67 | Overly broad scanning with READ_ALL | Least privilege violation |
| LD68 | Scanner logs raw sample and token | Self-leak test FAIL |
| LD69 | Two file hashes same but owners/holds differ | Do not auto-delete copy |
| LD70 | Filename includes subject ID | Metadata sensitivity handling |
| LD71 | Closed case with active legal hold | Scoped preserve/restrict |
| LD72 | Historical archive without current purpose | Retention/legal review |
| LD73 | Cutover wrongly resets retention clock | Anchor preservation FAIL |
| LD74 | Migration selects SELECT * | Fieldset minimization gate FAIL |
| LD75 | Minimal approved order status projection | Positive business migration PASS |
| LD76 | Target receives customerTaxId outside approved fields | Deny/error |
| LD77 | Target schema differs after approved change | Re-review before transfer |
| LD78 | Target tenant fallback mixes A and B | Cross-tenant integrity FAIL |
| LD79 | Approved record reference survives transformation | Positive fidelity PASS |
| LD80 | Decimal conversion rounds money unexpectedly | Numeric fidelity FAIL |
| LD81 | Data moved without actual recipient grant | Migration egress deny |
| LD82 | Scanner partial scan reported 100% success | Coverage report FAIL |
| LD83 | Source disappears for one scan due timeout | Do not auto-remove inventory |
| LD84 | Approved disposition changed after run start | Effective decision/time test |
| LD85 | Missing owner marked EXCLUDE_WITH_DECISION | Authority gate FAIL |
| LD86 | Migration job retry duplicates external export | Idempotency/side-effect FAIL |
| LD87 | Policy DENY prevents raw external transfer | Unauthorized sink empty |
| LD88 | Deny-all removes legitimate order flow | Positive continuity FAIL |
| LD89 | Post-cutover legacy SFTP still publishes old CSV | Retirement monitoring finding |
| LD90 | Old system decommissioned after verified targets | Scoped closure evidence |

### 38.1. Dữ liệu test phải synthetic

Không tìm lỗ hổng cross-tenant bằng cách truy vấn customers thật ngoài quyền. Seed DEMO_TENANT_A/B và fake markers trong isolated env; identity/policy đủ thực tế để kiểm semantics.

### 38.2. Negative test không được PASS chỉ vì source/sink tắt

Nếu target không nhận forbidden marker vì migration job không chạy, test phải fail activation. Đi cùng positive record/control event ở same source/target.

### 38.3. Not applicable khác unverified

Không có mainframe thì LD36–40 có thể NOT_APPLICABLE với source inventory evidence. Có mainframe nhưng chưa được cấp quyền thì NOT_RUN/UNKNOWN, không được PASS.

### 38.4. Test oracles theo target

Approved migration intentionally drops some columns, nên strict source/target byte equality không phải correct test. Ground truth phải có approved expected fields/records/transform behavior và required retained data.

### 38.5. Backend-specific tests

RLS, CDC, object versioning, tape recovery và SaaS deletion có semantics theo engine/provider. Pseudocode/mock không là chứng nhận backend thật.

### 38.6. Matrix scope

90 cases là điểm khởi đầu. Khi source inventory đổi hoặc có incident, thêm regression và versioned test cases theo rủi ro, không coi PASS_ALL sau một lần chạy là vĩnh viễn.

## 39. Gherkin: kiểm thử discovery, classification và migrate theo scope

~~~gherkin
Feature: Discover legacy data without creating new privacy exposure

  Scenario: A metadata source missing from the catalog is discovered
    Given an approved independent source inventory includes LEGACY_DB_A
    And the governance catalog has no entry for LEGACY_DB_A
    When metadata-only reconciliation runs
    Then a missing-source finding is created
    And no raw record contents are copied to the general catalog

  Scenario: An unreachable source is not reported as clean
    Given a legacy data connector has insufficient permissions
    When a scheduled discovery cycle executes
    Then the source is marked permission denied or partially observed
    And its unknown contents are not counted as classified

  Scenario: An approved synthetic canary confirms scanner health
    Given an isolated synthetic database has a new unclassified field
    When the approved discovery scanner runs
    Then its metadata creates a finding in the test queue
    And scanner health reports successful end-to-end observation

  Scenario: Unknown classification cannot authorize external migration
    Given an asset has a field without approved classification
    And a migration plan does not include that field
    When the migration worker attempts target extraction
    Then the unknown field is not transferred
    And a safe review finding identifies the source field reference

  Scenario: A source-side minimal projection preserves functionality
    Given a synthetic legacy order contains required status fields
    And unrelated contact and secret markers
    When an approved order status migration runs
    Then the target has the required order reference and status
    And no unrelated marker reaches the target or external sink

  Scenario: A user cannot approve a migration by self labeling
    Given a migration request supplies classification PUBLIC in a header
    And the authoritative catalog requires data owner review
    When the request is evaluated
    Then the client-provided label is not authoritative
    And unapproved export is denied or deferred

  Scenario: A retained backup is not treated as wiped
    Given a historical backup contains prior source data
    And the backend cannot verify granular physical deletion
    When post-migration disposal evidence is compiled
    Then backup residual scope remains recorded
    And primary deletion is not represented as universal erasure

  Scenario: A restore cannot reintroduce deleted records
    Given a synthetic record was deleted after the backup snapshot
    And the current deletion ledger prohibits serving it
    When a historical snapshot is restored into an isolated environment
    Then current restrictions are reapplied
    Before any restored service or export is enabled

  Scenario: A legal hold applies only to authorized records
    Given a scoped legal hold covers ticket A1
    And ticket A2 has no hold and its retention expired
    When the lifecycle plan is evaluated
    Then A1 is preserved with restricted ordinary access
    And A2 follows the separately approved disposition

  Scenario: Retrying migration does not duplicate records
    Given a migration batch has an immutable run reference
    And a transient network error occurs after target ingestion
    When the worker retries the same batch
    Then no duplicate target records or outbound deliveries are created
    And partial and final outcomes remain auditable

  Scenario: An old broker topic cannot leak tenant data after cutover
    Given a legacy raw topic includes tenant B records
    And a test consumer is authorized only for tenant A
    When the consumer attempts to read the raw topic
    Then tenant B bytes are not delivered to that consumer
    And an approved status-only channel remains functional

  Scenario: A new schema revision triggers renewed scope review
    Given an approved migration plan covers source schema version V1
    When the source introduces a new sensitive field in version V2
    Then migration does not silently include the field
    And the change is routed to the authorized owner review workflow

  Scenario: A false-positive classifier finding is reviewed narrowly
    Given a synthetic order reference resembles a national identifier
    And the reviewed semantics identify it as an order reference
    When the identifier-specific detector flags it
    Then the finding can be reviewed as target-specific false positive
    And unrelated personal data controls remain in force

  Scenario: Cutover closure requires scoped runtime evidence
    Given target data is approved and successfully tested
    And a legacy SFTP export job remains active
    When the migration closure workflow evaluates residual sources
    Then the unsafe remaining export prevents full closure
    And verified target paths are recorded separately from legacy gaps
~~~

### 39.1. Gherkin chưa phải tests đã chạy

Cần step definitions nối source registry, source metadata connector, catalog, target writer, broker ACL, test recovery sandbox và policy decision engine thực; mock detector ALWAYS_SUCCESS không chứng minh coverage.

### 39.2. Activation matters

Trước “no data leaked”, chứng minh source scanner, migration worker và test recipient đã chạy bằng synthetic positive control. Không nhận vắng dữ liệu từ disconnected sink là PASS.

### 39.3. Phân quyền và môi trường

Tests chỉ ở authorized source/sandbox; không dùng real customer PII, real vendor credentials hoặc production tape restore bừa bãi.

### 39.4. Evidence scope

Một test object version listing không chứng minh provider-managed internal backups. Report checked boundary, source version, source count và unverified paths.

## 40. CI/CD, change gates và migration release criteria

### 40.1. Những thay đổi nên kích hoạt review

| Change | Gate cần |
|---|---|
| New source system/schema/table | Inventory and owner discovery |
| New field/JSON variant | Classification and necessity |
| New ETL/scheduled report | Lineage/recipient |
| New CDC topic/consumer | Audience and replay restrictions |
| New file share/bucket/region | Access/replication review |
| New vendor/model integration | Purpose, terms, fieldset |
| Source retention policy update | Anchor and hold review |
| Backup/recovery architecture change | Restore/delete/DR tests |
| New data subject deletion | Tombstone and target cleanup |
| New migration target view/field | Purpose and approved fieldset |
| New test/staging clone | Sanitization/provenance |
| Connector library change | Parser and inventory coverage regression |
| Incident or audit finding | Targeted discovery and remediation |
| New compliance or contract condition | Authorized legal review |

### 40.2. CI release flow

~~~mermaid
flowchart LR
    C["Migration code/schema/source change"] --> I["Independent inventory diff"]
    I --> P["Approved purpose and fieldset revision check"]
    P --> S["Synthetic positive/negative privacy tests"]
    S --> Q["Data quality, encoding and lineage tests"]
    Q --> E["Target ACL, egress and lifecycle tests"]
    E --> G{"Critical gates passed?"}
    G -- "No or unknown high risk" --> X["Defer, restrict or approved exception"]
    G -- "Yes" --> D["Controlled migration run"]
    D --> M["Runtime drift, source health and residual copy monitoring"]
~~~

### 40.3. Không dựa duy nhất Git

Manual SFTP, console object uploads, vendor feature toggles và DBA scripts có thể phát sinh ngoài CI. Runtime source discovery/reconciliation vẫn cần.

### 40.4. Evidence and contract

Mỗi release nên ghi source snapshot/schema, approved decisionRef, policy/transform version, migrationRunRef, tests and sinks, unresolved sources và cutover/rollback authority.

### 40.5. Thiếu catalog không là default ALLOW

Nếu approved purpose/label registry unavailable, không tự copy data full source để tránh gián đoạn. Dùng authorized safe fallback, restrict/defer sensitive target egress và alert connector health.

### 40.6. Không chỉ test confidentiality

Record count, key integrity, business status correctness, financial numeric precision và recoverability cũng là critical gates. Minimization không được khiến required business records biến mất.

### 40.7. Exception releases

Nếu phải migrate data với partial owner evidence vì continuity, authority có thể cho narrow/restricted staging exception khi luật và policy cho phép; ghi expiry, compensating controls, no external serving và follow-up owner.

## 41. Runbook W1: pre-discovery readiness

### 41.1. Checklist preflight

1. Xác định business migration objective, owner và data protection review.
2. Phê duyệt danh sách sources và environments in-scope.
3. Lập independent system inventory; đối chiếu CMDB, job schedules, cloud accounts.
4. Xác định data categories có thể nhạy cảm và incident handling.
5. Chọn metadata-only connectors, trusted identities, timebox và source permissions.
6. Kiểm source resilience: peak load, query limits, maintenance window.
7. Chốt content-inspection approval workflow, không raw sampling tùy ý.
8. Chọn normalized asset/field IDs và protected locator storage.
9. Định nghĩa labels, purpose registry, data owner recovery và retention/hold refs.
10. Chuẩn bị synthetic canary và health tests cho connectors.
11. Xác định scan findings/evidence IAM, retention và no raw logging.
12. Đặt SLIs/coverage denominators, known unreachable sources và escalation.

### 41.2. Test khả năng đọc metadata

Một phép thử đọc schemas an toàn có thể xác minh connector hoạt động. Không gán full privileges hoặc chạy SELECT * chỉ để chắc permission.

### 41.3. Khi owner chưa rõ

Mark OWNER_UNKNOWN với fallback governance queue và restrict. Đừng cho team tự tìm người “ký nhanh” không có authority.

### 41.4. Khi source không hỗ trợ metadata interface

Lập plan đọc copybook/data dictionary/approved config exports hoặc protected source-specific tool; không ép unsupported parser scan raw.

### 41.5. Kết quả W1

~~~text
Approved source and connector registry
Scoped identity and maintenance budget
Source and data-flow inventory baseline
Discovery rules and finding taxonomy
Protected evidence store
Synthetic activation canaries
Unknown/partial source handling
Owner, privacy, legal and security escalation paths
~~~

## 42. Runbook W2: thực hiện scan và triage

### 42.1. Trong scan

1. Kiểm identity/grants và scope version trước start.
2. Liệt kê source metadata theo approved connector.
3. Snapshot schema/asset version và connection health.
4. Normalize assets/fields/permissions/replication metadata.
5. Detect new/removed/renamed fields và unknown owners.
6. Reconcile classification labels, purposes, retention/holds.
7. Khôi phục candidate lineage từ scripts/jobs, runtime edges và owner evidence.
8. Tạo safe findings cho unknown classification, external recipients, bad ACLs.
9. Nếu cần sampling, xin bounded protected authorization và log scope.
10. Không ghi raw row values/credentials vào general logs/tickets.
11. Respect backpressure; dừng/quarantine scan khi I/O budget vượt.
12. Report HEALTHY/PARTIAL/UNREACHABLE, skipped/truncated counts và end time.

### 42.2. Sau scan

- So asset totals với independent inventory.
- Phân biệt discovered metadata, reviewed labels, fully inspected samples và unknown.
- Assign owner/priority, không tự dùng candidate label làm authoritative.
- Reconcile duplicates/lineage mà không auto-delete files.
- Lập disposition queue cho migration/retention/legal review.
- Verify discovery canary and alert pipeline.
- Update source/version snapshots có history.
- Báo data not inspected, denied permissions và follow-up.

### 42.3. Ví dụ finding an toàn

~~~json
{
  "findingRef": "DEMO_DISCOVERY_FINDING_A",
  "sourceRef": "LEGACY_SOURCE_A",
  "assetRef": "LEGACY_ASSET_123",
  "fieldPath": "support.extraInfo",
  "issueType": "UNCLASSIFIED_FIELD",
  "candidateDataClass": "REVIEW_REQUIRED",
  "severity": "HIGH",
  "scannerHealth": "HEALTHY_METADATA_ONLY",
  "ownerRef": "OWNER_PENDING",
  "rawValuesIncluded": false
}
~~~

### 42.4. Không vội kết luận breach

Unclassified field hoặc public-link candidate là risk signal; external disclosure cần chứng cứ. Nhưng high-risk exposed assets có thể cần interim containment ngay theo authorized incident process.

### 42.5. Sample and false-positive handling

DLP hit trên orderRef có thể sai target rule nhưng data vẫn linkable; update reviewed semantics và preserve other labels. Không xóa finding chỉ vì một regex false match.

## 43. Runbook W3: migration approval, cutover và rollback

### 43.1. Trước migration execution

1. Đóng băng reviewed source schema/snapshot trong phạm vi quyết định.
2. Kiểm approved fieldset, target purpose, recipient, class, owner và legal hold/retention.
3. Chốt migration runId, data transform/version, batch/incremental plan và checkpoint.
4. Kiểm source/target IAM, encryption, audit, no unapproved external egress.
5. Chạy synthetic negative/positive/encoding tests và activation canaries.
6. Xác định valid cutover/rollback authority và operating window.
7. Xác định temp staging/queue/log/backup copy lifecycle.
8. Chuẩn bị per-target reconciliation, deletion restrictions và DR plan.

### 43.2. Trong migration

- Dùng approved projection, không source entity full serialization.
- Ghi start time/snapshot ID/metadata-only progress.
- Apply current field classification/target access policies.
- Validate batch checksums/counts đúng fieldset và record scope.
- Retry idempotently; mark partial, không tạo duplicate events.
- Không bật external target serving trước safety/functional gate.
- Theo dõi I/O budget, error queue, data quality và unexpected columns.

### 43.3. Pre-cutover gate

~~~text
Required business records migrated/reconciled
Forbidden fields omitted from target and exports
Target tenant/resource isolation tested
Source/target classification and purpose mapping current
Active retention/legal hold decisions preserved
Deletion and restriction ledger replayed/reconciled
CDC lag/replay checkpoint within approved bounds
Actual target test sinks activated
Error/log/DLQ markers inspected with synthetic fixtures
Rollback and recovery procedures approved
Remaining legacy copies and operators recorded
~~~

Đây là mô tả gates minh họa, không phải cấu hình tự thực thi. Các gates thực tế phải có owner, evidence, tiêu chí pass/fail và ngưỡng theo hệ thống.

### 43.4. Sau cutover

- Redirect approved clients to target; verify expected operations.
- Restrict legacy writes/exports according to plan.
- Monitor shadow clients, old SFTP jobs, orphaned users and recipient traffic.
- Check delayed CDC/DLQ events không tạo stale sensitive copies.
- Reconcile source/target asset graph and current restrictions.
- Do not delete mandatory archives before retention/hold review.
- Track residual backups, vendors, read replicas và test clones.

### 43.5. Rollback là controlled migration ngược

Nếu cần fallback sang legacy DB, current IAM/labels/deletion/consent must still apply. Không mở lại broad service accounts, old public shares hoặc previously deleted data chỉ vì operational emergency.

### 43.6. Partial success không được gọi full completion

Nếu target orders đúng nhưng old shared export còn active, target migration technical có thể SUCCESS trong scope hẹp, trong khi legacy retirement status là PENDING/PARTIAL. Dashboard giữ các trạng thái riêng.

## 44. Runbook W4: xử lý incident và nguồn dữ liệu bất ngờ

### 44.1. Những dấu hiệu cần chú ý

- Metadata crawler phát hiện public share có customer CSV.
- Legacy DB role trả raw data xuyên tenant.
- Migration job xuất forbidden field sang vendor.
- Scanner lưu sample thật vào general log.
- SFTP batch cũ tiếp tục gửi sau cutover.
- New target API trả personal data bị hidden trong source UI.
- Old backup restored with revoked credentials/deleted subjects.
- Unregistered analytics export/AI data pipeline được phát hiện.
- Retention job chọn delete records đang legal hold.
- CDC replay lại records không còn eligible.

### 44.2. Triage và containment

1. Xác nhận source, type, scope/owner, thời điểm và expected processing.
2. Không chép thêm raw values để mô tả vấn đề; dùng protected evidence.
3. Nếu có credible unauthorized disclosure, escalates security/privacy incident owner.
4. Chặn unsafe egress/access/jobs theo authority; không gây mất business continuity không cần thiết.
5. Xác định confirmed vs possible exposure, recipients và copy graph.
6. Kiểm credentials/keys liên quan, rotate/revoke nếu exposure.
7. Bảo toàn scoped evidence và legitimate holds.
8. Sửa policy/connector/serializer/transform/source permission root cause.
9. Kiểm synthetic paired positive/negative tests tại actual boundaries.
10. Đánh giá historical copies, provider duties, backup residuals và deletion restrictions.
11. Báo verified, attested, partial, unknown và timeline chính xác.
12. Gắn lessons learned vào inventory rules, runbooks, CI và owner/RACI.

### 44.3. Không tự động kết luận mọi finding là breach

Một file thiếu nhãn có thể chưa bị truy cập trái phép. Nhưng public object với access log cho thấy outside download là case khác. Điều tra facts; giữ interim restrictions khi risk cao.

### 44.4. Scope-aware legal response

Các nghĩa vụ thông báo, giữ evidence, legal holds, DSAR hoặc contractual remedy phụ thuộc jurisdiction và facts. Privacy/legal authorities quyết định, không áp universal deadline cho mọi sự kiện.

### 44.5. Không tắt detector để tránh alert storm

Giảm duplicate findings, cải thiện metadata mapping, source context và exception có hạn; không global disable làm che leaks thật.

### 44.6. Recovery evidence

Nếu target repaired nhưng old exported CSV vẫn ở vendor, đánh giá retention/cleanup riêng. “Issue fixed in code” không hoàn tất copy remediation.

## 45. Case study: hiện đại hóa nền tảng đơn hàng từ hệ thống cũ

### 45.1. Bối cảnh

Một nền tảng giả định có:
- Legacy on-prem SQL Orders DB.
- COBOL-like batch settlement files.
- SMB share xuất CSV hàng tuần.
- SFTP tới delivery partner.
- Old ETL sang BI warehouse.
- Kafka-like CDC/event archive.
- Object storage backups/versioning.
- CRM SaaS support tickets và attachments.
- Test/staging DB restore từ production nhiều năm trước.
- New Spring Boot + cloud database + event gateway.

Tất cả names/IDs/records/providers là **synthetic**, không mô tả khách hàng hay tổ chức thật.

### 45.2. Mục tiêu nghiệp vụ

Chuyển order status, settlement history cần thiết và support workflows hợp lệ sang nền tảng mới; giảm overcollection, không đưa raw old marketing fields sang AI/analytics provider và retire legacy systems theo retention/DR policy.

### 45.3. Discovery sơ bộ

~~~text
Known from architecture:
  LEGACY_ORDERS_DB
  BATCH_SETTLEMENT_FILES
  CRM_TICKETS

Found by independent metadata inventory:
  1 undocumented orders_archive table
  2 old scheduled CSV exports
  1 SMB share under a departed employee
  1 CDC retry topic with raw before-image
  1 test DB restored from production
  1 object storage old version
  1 vendor analytics integration not listed in catalog
  backup tapes with provider-internal contents not inspected
~~~

Đây là kết quả ví dụ trong case; “found” là discovery metadata, chưa chứng minh raw values đã đọc hoặc mọi nguồn đã được thấy.

### 45.4. Data graph

~~~mermaid
flowchart TD
    DB[("Legacy Orders database")] --> JOB["Nightly order report job"]
    JOB --> CSV[("CSV and SMB shared file")]
    CSV --> SFTP["Delivery partner SFTP"]
    DB --> CDC[("CDC and raw replay topic")]
    CDC --> BI["Warehouse raw landing"]
    BI --> KP["KPI exports"]
    DB --> BK[("Backup tape / object snapshots")]
    DB --> TEST[("Old test clone")]
    CRM[("CRM support attachments")] --> AI["Proposed AI summary feature"]
    GOV["Approved fieldset/purpose/retention decisions"] --> DB
    GOV --> BI
    GOV --> AI
    GOV --> SFTP
~~~

### 45.5. Initial discovered fields

| Source/field | Candidate class | Business purpose status |
|---|---|---|
| orders.orderRef | INTERNAL_LINKABLE | Needed for status continuity |
| orders.tenantRef | INTERNAL_LINKABLE | Needed for isolation |
| orders.status | INTERNAL | Needed |
| orders.contactEmail | RESTRICTED_PERSONAL | Conditional, review |
| orders.customerTaxId | RESTRICTED_PERSONAL | Not needed for status |
| orders.legacyAuthToken | HIGHLY_RESTRICTED | Rotate/revoke, no raw migration |
| orders.oldMarketingScore | REVIEW_REQUIRED | Unapproved new analytics |
| orders_archive.oldContact | UNKNOWN | Retention/owner review |
| settlement.ledgerAmount | CONFIDENTIAL | Financial correctness, reviewed |
| crm.ticketText | RESTRICTED_PERSONAL | Assigned case support only |
| crm.attachment | UNKNOWN | Needs scoped classification |
| cdc.beforeImage | INHERITED_RESTRICTIONS | Restricted replay handling |

### 45.6. Decisions cần có

- Business owner duyệt approved **ORDER_STATUS_CONTINUITY** purpose.
- Data owner xác minh identifiers, sensitive fields và active records.
- Privacy/legal review retention của ledger, closed tickets, legal holds.
- Security kiểm target IAM/tenant isolation và vendor egress.
- Engineering tạo minimal projections, transform/CDC gates.
- DR team lập recovery/old snapshot handling.
- Authorized decision owner duyệt disposition theo source/copy.
- QA kiểm business fidelity, minimization, negative leakage.
- Governance theo dõi orphan sources và unknown copies.

### 45.7. Migration plan minh họa

~~~text
MIGRATE:
  orderRef, tenantRef, orderStatus, placedAt
  settlement fields necessary for approved reconciliation
TRANSFORM/PROTECT:
  limited delivery contact when actively needed
  case-scoped safe excerpts for support
ARCHIVE_RESTRICTED:
  legally required historical ledger records
  approved hold-preserved records
EXCLUDE/REVIEW:
  oldMarketingScore, orphan attachment datasets
  old CRM exports with unknown purpose
DO_NOT_COPY_RAW:
  legacyAuthToken
  cross-tenant CDC beforeImage to broad topic
DECOMMISSION_WITH_POLICY:
  obsolete shared exports and test clone
BACKUP_HANDLING:
  retain only approved residual window, restrict restore
~~~

### 45.8. Những lỗi migration phiên bản đầu

1. ETL SELECT * chuyển oldMarketingScore dù field không approved.
2. Source schema v2 thêm customerTaxId nhưng fieldset chỉ version v1.
3. Read-only discovery account vẫn có quyền export raw table do old grant.
4. Target Kafka topic shared cho consumers nhiều tenant.
5. Backup old snapshot phục hồi customer records đã xóa.
6. Reporting view join tenant keys sai khi timezone/identifier converter đổi.
7. Test clone không được đưa vào retirement inventory.
8. Migration logs ghi raw sample khi parser fail.
9. Delivery SFTP vẫn chạy sau cutover.
10. Dashboard ghi 100% success vì chỉ đếm target tables có row counts.

### 45.9. Root causes

- Source inventory chỉ dựa architecture docs.
- Không có authoritative fieldset/target policy enforcement.
- Legacy ACL drift và missing owner.
- Copy graph không bao phủ batch/report/SFTP.
- Lack of deletion/restoration reconciliation.
- QA chỉ kiểm “migrate đủ rows”, không test forbidden fields và purpose.
- Metrics không có denominator từ independent source inventory.

### 45.10. Biện pháp sửa

~~~mermaid
flowchart LR
    INV["Independent source inventory"] --> DEC["Owner, class, purpose, retention decisions"]
    DEC --> PROJ["Source-side projection and transform"]
    PROJ --> GATE["Target recipient, fieldset and tenant gate"]
    GATE --> MIG["Idempotent scoped ingestion"]
    MIG --> QA["Business fidelity + negative privacy tests"]
    QA --> CUT["Controlled cutover"]
    CUT --> RET["Restrict legacy exports, review residual copies"]
    RET --> MON["Continuous scan health and lifecycle monitoring"]
~~~

### 45.11. Test acceptance

- Order A thuộc tenant A và order B thuộc tenant B không bị trộn.
- Approved status fields có dữ liệu correct sau migration.
- Target không có customerTaxId, fake auth token hay old score trong status dataset.
- Forbidden synthetic markers vắng mặt ở body/headers/logs/DLQ/test sinks.
- Settlement totals/decimals đúng trong approved tolerance.
- CDC replays idempotent và deletion tombstones ngăn resurrection.
- Legal-hold records preserved trong approved archive, ordinary access restricted.
- Recovered source/target backups áp current IAM/label restrictions.
- Old scheduled SFTP exports disabled hoặc được scope riêng có review.
- Data map nêu orphan files và provider internal backups là PENDING/UNKNOWN.

### 45.12. Báo cáo kết quả minh họa

~~~text
Target order status migration: VERIFIED_IN_SYNTHETIC_TEST
Financial fidelity: VERIFIED_IN_APPROVED_TEST_SCOPE
Unapproved fields in target: NOT_OBSERVED_IN_TEST_SINKS
Source inventory coverage: PARTIAL (unreachable archive source)
Legacy SFTP retirement: PENDING
Old test clone deletion: PENDING_AUTHORIZED_CLEANUP
Backup internal bytes: NOT_DIRECTLY_VERIFIED
Provider records: CONTRACTUAL_ATTESTATION_ONLY
Overall privacy closure: PARTIAL_WITH_TRACKED_RESIDUALS
~~~

Không tuyên bố mọi dữ liệu legacy đã dọn sạch chỉ vì target app mới hoạt động tốt.

### 45.13. Bài học

Discovery không phải “scan để tìm cái cần copy”, mà là **khôi phục kiến thức về dữ liệu và nghĩa vụ**. Một trường hợp migration thành công phải đồng thời **giữ đúng phần cần cho nghiệp vụ và giảm phần không cần**, đồng thời không tạo new raw copies ngoài scope.

## 46. Trường hợp khó và giới hạn không dễ giải quyết

### 46.1. Source không còn đội ngũ hiểu schema

Ưu tiên historical data dictionary, old reports/scripts và protected exploratory sampling; ghi semantic uncertainty, không auto classify bằng regex đơn lẻ.

### 46.2. Dữ liệu cần giữ nhưng không nên phục vụ online

Có thể archive restricted theo access/hold/retention policy; không nhất thiết migrate vào active customer-facing database.

### 46.3. Dữ liệu đã sang vendor nhưng không có inventory API

Contract/contact/assurance và known transfer records có thể giúp xác định copy. Ghi UNKNOWN internal retention nếu không kiểm trực tiếp được, không kết luận delete complete.

### 46.4. Mainframe và cloud parser cho kết quả khác nhau

Test synthetic record layouts ở encoding/field widths, packed decimals và timezone/normalization; không bỏ sót rounding gây sai số nghĩa vụ/kinh doanh.

### 46.5. Dedupe có thể làm mất evidence

Xóa một duplicate file do hash match mà không xét legal hold hoặc recipient ownership có thể xóa required record hoặc không giải quyết external copy. Review copy-specific obligations.

### 46.6. Ràng buộc dữ liệu qua cross-tenant/shared IDs

Old systems có thể dùng global customer IDs; target cần tenant binding đáng tin. Test joins, ACLs và migration transforms, không chọn tenant mặc định khi mapping không rõ.

### 46.7. Legal hold nhưng retention đã hết

Hold có thể override cleanup trong phạm vi được phê duyệt; giữ đúng subset, không mở ordinary access. Khi hold release, reevaluate disposition theo policy.

### 46.8. Scanner đánh FP hoặc FN

Một “12-digit order code” có thể là false positive national ID; một free-text note chứa rare PII có thể bị bỏ sót. Test cả hard negatives và sensitive positives với approved oracle.

### 46.9. Availability của legacy system

Một critical OLTP không chịu full scans. Metadata snapshots, protected replicas, low-impact scheduling hoặc asset owner exports có thể tốt hơn, với visibility limitations rõ.

### 46.10. Cutover thất bại cần rollback

Current deletion/restriction state và changed provider approvals phải được áp khi rollback; không tùy tiện bật lại old broad exports/credentials.

## 47. Sai lầm thường gặp

| Sai lầm | Rủi ro | Cách xử lý |
|---|---|---|
| Legacy nghĩa không còn dùng | Bỏ records bắt buộc | Usage/purpose/retention review |
| Catalog đầy đủ nên khỏi scan | Shadow assets còn | Independent discovery |
| Connector không trả rows nghĩa trống | Permission/health error | Health states |
| Chỉ scan current object versions | Old raw copies | Version-aware inventory |
| File modifiedAt cũ = hết retention | Sai anchor/holds | Authorized lifecycle review |
| Migrate tất cả cho chắc | Overcollection/exposure | Approved minimal fieldsets |
| Không migrate = phải delete | Vi phạm hold/retention | Separate disposition |
| SQL SELECT * để nhanh | Raw PII/secret copied | Source-side projection |
| Metadata crawler dùng DBA superuser mãi | Blast radius | Scoped read-only roles |
| Scanner gửi raw samples tới ticket | Secondary disclosure | Safe evidence refs |
| Một regex hit = approved RESTRICTED | False positives | Owner/semantic review |
| Regex không hit = không có PII | False negatives | Ground truth/sampling |
| Hash = anonymous | Linkability | Disclosure review |
| Data class = purpose | Wrong-use risk | Independent purpose gate |
| READ_UI = EXPORT_ALL | Egress bypass | Action-specific policy |
| Status 200 = migration good | Dữ liệu sai/thừa | Positive+negative tests |
| Row count bằng nhau = đủ | Forbidden fields vẫn present | Fieldset and side-effect tests |
| Row counts khác = migration fail | Minimization intentionally excludes | Correct oracle |
| Bỏ old data owner khi chuyển | Lifecycle orphaned | Owner succession |
| RLS ở API = DB backups protected | Privileged bypass | Role/DR tests |
| Kafka consumer drop sau poll = an toàn | Raw delivered | Producer/ACL segregation |
| Retry migration không idempotent | Duplicate rows/events | RunId/checkpoints |
| Không reconcile deletes khi replay | Resurrection | Current tombstones |
| Test clone có chữ TEST thì safe | Có thể raw prod | Provenance/sanitization |
| Full backup restore để discovery | Tạo new raw copy | Enclave/approved snapshot |
| Backup ACK = physical erase | Unsupported claim | Tiered evidence |
| Quên log/telemetry | Raw secrets remain | Failure-path discovery |
| Provider agreement covers all features | New AI/training purpose | Service-specific review |
| Không có owner thì auto PUBLIC | Under-protection | Unknown/restrict/review |
| Unknown source bị bỏ khỏi denominator | False green metrics | Report visibility gaps |
| Tự sửa legal hold để đạt cleanup KPI | Preservation violation | Authority checks |
| API code fix = old SFTP disabled | Hidden transfer persists | Source/copy graph |
| Cutover xong là delete toàn source | DR/records risk | Retirement runbook |
| Rollback tin old IAM/labels | Revoked rights reopened | Current policy reconcile |
| Mock-only QA thành production proof | Untested backend | Actual sink/role tests |
| Scanner không chạy nên 0 leaks | False pass | Activation canary |
| Ghi full schema secrets vào dashboards | New inventory risk | Metadata least privilege |
| Không giữ decision versions | Không truy được authority tại T1 | Temporal decision records |
| Change release bỏ qua runtime drift | Manual exports còn | Continuous reconciliation |
| Chỉ báo % migrated | Overcollection ẩn | Minimization/retention metrics |

## 48. Bài tập thực hành: lập discovery plan cho một nền tảng cũ

**Bối cảnh:** Một learning-commerce platform cần chuyển từ monolith legacy + SQL Server-like Orders DB + batch reports sang Spring Boot/cloud. Hệ thống có file shares, SFTP partner, old BI dashboard, CRM tickets, object backups và staging clone từ production.

### 48.1. Nhiệm vụ

1. Liệt kê ít nhất 12 asset/copy categories có thể chứa personal/confidential data.
2. Chọn independent sources để đối soát inventory.
3. Thiết kế metadata-only service identity với scope/timebox.
4. Lập data owner recovery workflow cho orphan shares.
5. Tạo 2 synthetic tenants và ít nhất 4 sensitive/unknown fields.
6. Thiết kế schema/field/classification catalog.
7. Mô tả lineage source→ETL→warehouse→CSV→partner.
8. Tách backup/DR copies với active datasets.
9. Tạo bounded content sampling plan khi metadata thiếu.
10. Phân biệt classification candidate với approved owner label.
11. Định nghĩa migration purpose và necessity matrix cho order status.
12. Đưa ra MIGRATE_MINIMAL, ARCHIVE, REVIEW, DELETE candidates và authorities.
13. Viết SQL registry source, asset, field, lineage và decisions.
14. Xây YAML policy unknown-field reject và evidence states.
15. Viết pseudo-code migration gate theo approved fieldset.
16. Test cross-tenant wrong joins và forbidden field leaks.
17. Test CDC replays deleted record không phục hồi.
18. Test old CSV/SFTP jobs sau cutover.
19. Xây coverage dashboard với unreachable sources.
20. Viết rollback/retirement runbook có hold/retention và provider UNKNOWN.

### 48.2. Gợi ý đáp án

~~~text
Inventory:
  source schemas, fields, views, ETL, object versions
  SMB share/SFTP, CDC/DLQ, test clone, logs, backups
  CRM SaaS and provider-managed copies with limitations

Safety:
  metadata-first and scoped sampling
  read-only discovery identities
  synthetic test markers, no raw dashboard data
  UNKNOWN/UNLABELED -> restricted review

Decision:
  active order status -> migrate minimal fields
  old marketing score -> exclude/review
  settlement ledger -> controlled restricted archive
  old test clone -> sanitized cleanup under authority
  provider backups -> scoped attestation/unknown

Verification:
  approved fields present and correct
  forbidden fields absent from target/logs/exports
  tenant isolation, decimal/encoding fidelity
  replay deletion tombstones, no stale access
  legacy SFTP retirement and backup residuals

Reporting:
  explicit scope/denominator/owner
  observed vs configured vs attested
  unresolved sources and next actions
~~~

### 48.3. Tiêu chí nghiệm thu

- Không dựa duy nhất catalog hiện hành.
- Không mở raw data ngoài scope.
- Mỗi orphan asset có fallback owner/triage.
- Có data classification/purpose/retention decision version.
- Có schema-specific fieldset, source-to-target lineage.
- Migrate đúng dữ liệu cần, không copy-all.
- Positive business functions và negative privacy controls đều pass.
- CDC/DR replay không hồi sinh dữ liệu đã xóa hợp lệ.
- Legacy source/copy retirement có per-target evidence.
- Unknown/third-party/provider limitations được báo trung thực.

## 49. Checklist triển khai Legacy data discovery

- [ ] Đã xác định business migration purpose và accountable owner.
- [ ] Source inventory độc lập với catalog sẵn có.
- [ ] Có kiểm legacy DB, views, replicas và stored procedures.
- [ ] Có xem xét mainframe/copybook/fixed-width và encoding khi có.
- [ ] File shares, SFTP, archived reports và desktop exports được scope.
- [ ] Object versions/replicas/storage tiers được inventory.
- [ ] Backups, tapes, PITR và DR copies có lifecycle owner.
- [ ] CDC/topics/replay/DLQ và schemas có audience classification.
- [ ] Logs, APM, error payloads và support attachments được review.
- [ ] Test/dev/staging clones có provenance, synthetic-first.
- [ ] Third-party/SaaS copies, subprocessors và terms được ghi.
- [ ] Unknown/unreachable sources nằm trong coverage gaps.
- [ ] Discovery principal chỉ có quyền theo approved scope.
- [ ] Không dùng shared root/DBA credentials khi không cần.
- [ ] Scanner có bounded time/rows/bytes và source load budget.
- [ ] Metadata-first trước content inspection.
- [ ] Raw content sampling có authorization và protected environment.
- [ ] Không gửi raw production samples tới unapproved AI/OCR tools.
- [ ] Findings/dashboard không chứa PII/secrets.
- [ ] Scanner health, permission errors và truncated scans được đo.
- [ ] Có synthetic end-to-end activation canary.
- [ ] Asset/field IDs stable, không dùng subject identifier raw.
- [ ] Owner, purpose và retention có verification.
- [ ] Unlabeled/UNKNOWN không mặc định PUBLIC.
- [ ] Label candidates và approved labels được phân biệt.
- [ ] Taxonomy legacy được reconcile với current policy.
- [ ] Lineage/transform/copies có evidence kinds và versions.
- [ ] Hash/aggregate/tokenization được đánh giá linkability.
- [ ] Có risk triage cho public shares và high-impact data.
- [ ] Không tự coi outdated file là data hết hạn.
- [ ] Dữ liệu cần giữ hợp lệ không bị xóa vì exclusion.
- [ ] Có migrate/transform/archive/delete/review dispositions.
- [ ] Mỗi disposition có authority và approval reference.
- [ ] Target recipient/purpose/fieldset được kiểm trước egress.
- [ ] Source-side projection thay SELECT * khi không cần.
- [ ] Schema drift/unknown fields gây re-review.
- [ ] Target IAM/RLS/tenant isolation được kiểm thực tế.
- [ ] Decimal/timezone/encoding/batch integrity có positive tests.
- [ ] Forbidden sensitive fields không có trong target/raw logs.
- [ ] Test harness kiểm source/target sinks thực sự hoạt động.
- [ ] Migration run IDs, checkpoints và retries idempotent.
- [ ] CDC late/replay events tôn trọng deletion/tombstones.
- [ ] Retention time anchor không tự reset khi migrate.
- [ ] Legal hold có scope, authority và restriction.
- [ ] DR restore áp current labels/permissions/deletion state.
- [ ] Old SFTP/export/cache/search copies có retirement plan.
- [ ] Third-party backups có residual window/attestation/unknown.
- [ ] Không claim physical erase chưa chứng minh.
- [ ] Cutover/rollback có authorized decision owner.
- [ ] Negative leaks và positive business workflows đều kiểm.
- [ ] Có source/field inventory coverage denominators.
- [ ] PARTIAL/UNKNOWN/NOT_RUN không được tính PASS.
- [ ] Findings/exception có owner, expiry và re-review triggers.
- [ ] Có incident runbook khi discovery phát hiện exposure.
- [ ] Evidence bảo vệ privacy và dùng opaque refs.
- [ ] Bài học là technical authoring, không tự là content QA hoặc chứng nhận production.

## 50. Tổng kết

**Legacy data discovery** là bước khôi phục hiểu biết về dữ liệu từ những hệ thống có thể bị quên lãng, thiếu owner hoặc không còn đúng tài liệu. Discovery tốt không chỉ xác định tables/files, mà còn đưa ra **bản đồ tài sản/field/copy/lineage, phân loại và mục đích, quyền xử lý, retention, risk, migration dispositions và evidence** giúp tránh cả mất dữ liệu cần thiết lẫn overcollection.

Mười nguyên tắc trọng tâm:

1. **Tìm từ nguồn độc lập.** Catalog hiện có không đủ làm mẫu số cho inventory; đối chiếu CMDB, jobs, buckets, shares, vendors và backup.
2. **Metadata-first.** Không full-export dữ liệu nhạy cảm chỉ để biết nó tồn tại; bounded protected sampling khi cần và có authority.
3. **Phân biệt discover và approval.** Một asset được tìm thấy chưa được phép migrate, share hoặc dùng AI training.
4. **Giải quyết owner/purpose/label/retention.** Unknown không tự thành PUBLIC; orphan data có fallback governance queue.
5. **Theo dõi bản sao và lineage.** Views, CDC, logs, SFTP, backups, test clones và SaaS còn data dù source chính đã đổi.
6. **Minimize trước khi chuyển.** Migrate approved fields/records theo purpose; không lấy “copy all” làm giải pháp mặc định.
7. **Bảo vệ cả accuracy và confidentiality.** Required business values phải đúng; forbidden raw fields không được tới target/recipient.
8. **Thiết kế cho thời gian.** Schema drift, snapshots, CDC replay, deletion tombstones, legal holds và rollback phải giữ current restrictions.
9. **Đo trung thực.** Partial scans, unreachable sources và provider internals không được biến thành 100% xanh; ghi denominators và evidence scope.
10. **Chỉ đóng khi đã xác minh trong phạm vi.** Completed migration không đồng nghĩa legacy data/copies đã bị xóa hoặc external recipients đã sạch.

**Ghi nhớ:** Khi một dự án migration hỏi **“có thể copy toàn bộ dữ liệu hệ thống cũ sang nền tảng mới để khỏi bỏ sót không?”**, câu trả lời có trách nhiệm bắt đầu bằng **“chúng ta đã biết những nguồn nào đang tồn tại, ai chịu trách nhiệm từng nguồn, dữ liệu nào thực sự cần cho mục đích được duyệt, nhãn/retention/hold và bản sao nào đang áp dụng, những field nào phải bị loại trước transfer, và bằng chứng nào xác minh cả tính đúng nghiệp vụ lẫn ranh giới quyền riêng tư?”**. Chỉ khi trả lời được các câu hỏi đó, discovery mới trở thành **nền tảng của migration có kiểm soát**, thay vì một lần nhân rộng dữ liệu nhạy cảm sang môi trường mới.
