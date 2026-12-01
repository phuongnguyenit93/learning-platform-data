# Export toàn bộ table

## 1. Tình huống mở đầu: cần ba chỉ số, tải cả bảng học viên

Một nền tảng học tập cung cấp báo cáo “Tỷ lệ hoàn thành khóa học theo quý”. Bộ phận vận hành chỉ cần `course_group`, `reporting_quarter` và số người học hoàn thành. Tuy nhiên, để triển khai nhanh, một developer chạy `SELECT * FROM learning.learner_profile` kết hợp với `assessment_result`, xuất CSV, tải lên shared drive rồi dùng spreadsheet để tính số liệu.

File CSV ngoài những cột cần thiết còn chứa `learner_ref`, tên, email, số điện thoại, điểm từng bài, địa chỉ, ngày tham gia chính xác, ghi chú hỗ trợ, trạng thái tài khoản và metadata liên kết. Người nhận chỉ cần dữ liệu tổng hợp nhưng giờ có thể tải toàn bộ hồ sơ. Khi SQL schema thêm trường `guardian_phone`, export tuần sau tự chứa trường mới; pipeline không có bước phê duyệt lại. File được sao lưu trong drive, gửi qua email và lưu ở notebook để so sánh kỳ sau.

Rủi ro không chỉ là “file quá lớn”. Đây là **anti-pattern export toàn bộ table**: chuyển dữ liệu từ vùng kiểm soát nguồn sang một artifact/copy khác mà **không ràng buộc rõ cột, hàng, mục đích, quyền người nhận, điều kiện lưu giữ và bằng chứng xóa**. Đã có quyền đọc bảng để vận hành không có nghĩa được phép xuất mọi field tới mọi người.

Trong chương **Anti-pattern** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, người học thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ; thực hành masking, hạn chế thu thập, retention, xóa và bảo vệ logs, bản sao, dữ liệu kiểm thử. Vì vậy, bài xem toàn-table export như một lỗi thiết kế **vòng đời dữ liệu** chứ không chỉ tối ưu SQL.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện biến thể `SELECT *`, `findAll()`, `COPY table TO`, ORM full-entity serialization, raw backup được dùng làm report, dump debugging và mass exports từ API/BI.
2. Phân biệt read permission ở source, quyền truy vấn được kiểm soát, quyền export, quyền chia sẻ và external processing purpose.
3. Xây data contract với **field allowlist, row scope, aggregation grain, recipient, purpose, retention, owner, classification, policy version**.
4. Áp tenant/subject authorization trước query, field projection tại nguồn, filters theo purpose và checks cho columns mới.
5. Thiết kế report aggregate và suppression/privacy review, không coi mọi dữ liệu tổng hợp đều anonymous.
6. Xử lý performance, snapshot consistency, streaming/pagination và tránh tạo unbounded intermediate copies/logs.
7. Kiểm soát export artifacts qua object storage, signed URLs, IAM, encryption, TTL, audit, vendor contractual obligations và deletion.
8. Viết SQL/Java/Spring Boot và policy gates ở mức minh họa; xây acceptance tests, metrics, incident runbook và remediation.

**Nguyên tắc ngắn gọn:** Hệ thống chỉ nên **thu thập/truy xuất/chuyển đúng dữ liệu cần cho purpose đã duyệt, đúng người nhận và thời hạn**, ngay cả khi bản thân database có nhiều dữ liệu hơn.

## 2. Thế nào là “export toàn bộ table”?

### 2.1. SQL full-table dump

```sql
-- Anti-pattern: không có column allowlist, row scope và purpose.
SELECT *
FROM learning.learner_profile;
```

Không có `WHERE` hoặc projection, query tải toàn bảng; công cụ tiếp theo thường lưu thành CSV/Parquet/SQL dump. `SELECT *` không phải lúc nào vi phạm: nó có thể được phép trong một thao tác backup/restore có kiểm soát. Anti-pattern là **dùng truy xuất toàn bộ không cần thiết hoặc sai phạm vi cho workflow cụ thể**.

### 2.2. ORM full-entity serialization

```java
// Anti-pattern khi phục vụ report/API không cần toàn bộ entity:
return learnerRepository.findAll();
```

ORM entity có thể chứa fields thêm sau này, associations hoặc lazy-load relations; serializer/mapper có thể vô tình đưa thuộc tính nhạy vào JSON/CSV. Một tên method khác `findAll` cũng có thể full export khi query unbounded.

### 2.3. Batch ETL thừa dữ liệu

Job `extract: table=learner_profile` → `staging: all columns` → `transform: select three columns` làm raw dữ liệu đi qua staging, object storage, logs và connector trước khi bị bỏ. **Bỏ cột ở bước cuối chưa xóa bản sao đầu pipeline**.

### 2.4. BI self-service

Analyst có quyền đọc warehouse, bấm “Download all rows” từ dashboard để tạo pivot table. Dashboard hiển thị ba chỉ số nhưng export bao gồm drill-down raw data hoặc hidden columns. UI aggregation không đồng nghĩa download permission.

### 2.5. Debugging và support

Khi gặp lỗi cho một học viên, team chạy `SELECT *` toàn bảng rồi gửi dump cho vendor. Purpose chỉ là một incident, nhưng scope biến thành toàn tổ chức; file chứa dữ liệu người không liên quan.

### 2.6. Test/migration “tạm”

Để test schema hoặc reproduce bug, full database clone bị tải vào dev/staging. Dù gắn tên `test_data`, nó vẫn có thể là production-derived personal data và được giữ vô hạn trong CI backups hoặc developer laptop.

### 2.7. API bulk export

Endpoint `GET /admin/export/users` sử dụng quyền `ROLE_ADMIN` mà không kiểm tenant, requested fields, purpose, recipient hay batch size. User được phép quản trị một chức năng không có nghĩa được xuất all learner profiles.

### 2.8. Backup hợp lệ khác misuse

Full physical/logical backup có thể là yêu cầu bắt buộc cho DR, integrity, continuity hoặc legal preservation; cần scope/authorization/encryption/access/retention/restore controls riêng. **Không dùng backup làm đầu vào BI hoặc đối tác** chỉ vì đã có file chứa đủ thông tin.

## 3. Vì sao đây là anti-pattern về bảo vệ dữ liệu?

### 3.1. Vi phạm data minimization

Business report cần `completion_count`, nhưng chuyển email, địa chỉ, ghi chú, điểm cá nhân. Fields không liên quan làm tăng data exposure, processing footprint, review burden và khó xóa khi purpose kết thúc.

### 3.2. Mở rộng bề mặt tấn công

Một bảng trong DB chịu network/IAM/row controls; một CSV trong drive/email/laptop/vendor có nhiều readers, copied attachments và retention không đồng nhất. Mỗi export là data asset mới với threat model và owner riêng.

### 3.3. Rủi ro sai mục đích

Employee có quyền `SELECT` để vận hành dịch vụ không nhất thiết có authority đưa raw profiles vào marketing, AI prompts hoặc external research. **Permission to query source ≠ permission to redistribute.**

### 3.4. Schema drift âm thầm

Khi thêm `guardian_phone` vào table, `SELECT *` và generic CSV serializers có thể tự lộ field mới mà không cần thay exporter code. Explicit allowlist kết hợp schema contract giúp phát hiện change và yêu cầu review.

### 3.5. Rủi ro liên kết dữ liệu

Ngay cả khi export bỏ `name`, tổ hợp exact timestamp, course, location, score hoặc stable hash có thể uniquely identify người học. Full-table dump còn cho recipient thêm nhiều auxiliary fields để join.

### 3.6. Khó quản lý deletion/retention

Khi tài khoản bị xóa/đến hạn retention, live DB có thể xử lý nhưng export lịch sử ở vendor, email và backups còn nguyên. Không có lineage, owner và disposition evidence, tổ chức không thể nói chắc dữ liệu đã được xử lý đến đâu.

### 3.7. Cost, performance và availability

Query tải hàng triệu rows có thể gây CPU/IO/replica lag, khóa/tải memory network, spike storage và tăng bill. Nhưng **chỉ chuyển từ SELECT * sang streaming** không giải quyết privacy nếu vẫn chuyển mọi fields/rows.

### 3.8. Governance drift

Một hành vi export “chỉ lần này” lặp lại thành process thường xuyên, không ghi purpose và expiry. Nhân sự thay đổi thì không biết vì sao các copies tồn tại. Quản lý thay đổi, kiểm toán và xử lý sự cố đều khó hơn.

## 4. Data category, classification và quyền

### 4.1. Category khác label

Category mô tả tính chất nội dung (`PII_CONTACT`, `ACADEMIC_RECORD`, `AUTH_SECRET`, `SUPPORT_FREE_TEXT`, `TELEMETRY`), label mô tả mức tác động/bảo vệ (`PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` theo taxonomy minh họa). Một bảng có nhiều categories, nên table-level label không đủ cho row/field projection.

### 4.2. Field inventory ví dụ

| Field | Category | Có cần cho báo cáo tỷ lệ hoàn thành? | Rủi ro/ghi chú |
| --- | --- | --- | --- |
| `learner_ref` | PII_ACCOUNT | Không nếu aggregate theo group | Stable linkable ID |
| `email` | PII_CONTACT | Không | Contact/identity |
| `full_name` | PII_ACCOUNT | Không | Direct identifier |
| `guardian_phone` | PII_CONTACT | Không | Bên thứ ba/guardian |
| `course_group` | LEARNING_CONTEXT | Có | Rare group QI risk |
| `completion_state` | ACADEMIC_RECORD | Có để đếm | Definition FINAL cần thống nhất |
| `completed_at` | TEMPORAL_METADATA | Chỉ cần quý | Exact timestamp linkable |
| `score` | ACADEMIC_RECORD | Không | Personal assessment |
| `support_note` | SUPPORT_FREE_TEXT | Không | Unstructured sensitive content |
| `password_reset_token` | AUTH_SECRET | Không | Không log/export |

Labels cụ thể phụ thuộc org policy, mục đích, population, recipient, law/contract. Không coi `course_group` luôn PUBLIC hay `score` luôn có cùng rule ở mọi context.

### 4.3. Nguyên tắc mixed dataset

Một file chỉ có 1% rows hoặc một column chứa reset token vẫn có thể cần control theo thành phần nhạy; không phân loại file theo majority fields. Tách dữ liệu theo purpose trước export để giảm mixed content.

### 4.4. Classification không cấp quyền

Ngay cả với bảng CONFIDENTIAL và user có quyền đọc, việc xuất ra external destination phải kiểm recipient/purpose/access separately. Label là input của policy evaluator, không phải Boolean `allowed=true`.

### 4.5. Derived identifiers

Hash(email), pseudonymous learner IDs, embeddings, rare course sequences không tự anonymous. Nếu export không cần identity, tốt hơn **không đưa individual token** thay vì băm rồi chuyển đi.

### 4.6. Source/derived labels

Approved aggregate có thể được đánh giá lower disclosure risk theo threat model; source vẫn được kiểm soát. Hạ label chỉ áp cho đúng release artifact và recipient, không tự áp cho raw source, staging, logs hoặc historical copies.

### 4.7. Unknown fields

New column không có data category/owner review → `UNKNOWN/REVIEW_REQUIRED` với protective default. Không dùng “field mới không chứa keyword pii nên cho xuất”.

### 4.8. Owner và approval

Data owner quyết định business purpose/necessity; steward quản metadata; security/privacy/legal review risk/obligations khi applicable; service owner enforce technical controls và evidence. Delegated authority/segregation of duties phải được định nghĩa theo risk.

## 5. Threat model: từ source tới export recipients

### 5.1. Source boundary

DB có IAM, row-level policies, service accounts, backups, audit. Export job chạy với elevated permissions có thể vượt intended tenant/role scopes nếu trusted predicate bị bỏ hoặc service account có wildcard quyền.

### 5.2. Exporter process

Ứng dụng có thể load all rows/fields vào memory, serialize entities và ghi temporary files hoặc debug logs. Nếu process bị compromise, data footprint lớn hơn chức năng báo cáo thực sự cần.

### 5.3. Transfer boundary

HTTP response, email attachment, shared drive, object storage, SFTP, webhook, ETL/BI vendor, AI provider và messaging topic đều có readers/logging/backup policy khác. Đánh giá actual authorized recipient và downstream usage, không chỉ HTTPS/TLS.

### 5.4. Recipient capability

Đối tác có thể tải offline và join với open data/historical releases, tạo inference từ unique course/age/timestamp. Link hết hạn không thu hồi những bản đã được download.

### 5.5. Misuse by authorized insider

Một analyst/administrator có quyền xem đủ dữ liệu có thể xuất toàn bộ table ra laptop hoặc gửi nhầm. Audit, approval, field/row governance, DLP và least privilege cần thiết ngay cả khi không có attacker bên ngoài.

### 5.6. Schema change

Team khác thêm column `identity_document_ref` hoặc `student_support_note`; generic exporter không được kiểm lại. Threat model phải tính change triggers và automatic field contract drift detection.

### 5.7. Data-subject consequences

Lộ điểm/ghi chú hỗ trợ có thể ảnh hưởng quyền riêng tư, an toàn, fairness và trust; cross-tenant leak là breach of authorization dù data recipient không public. Xác định data categories, affected population và potential impacts theo evidence.

### 5.8. Uncertainty

Không có logs tải file không chứng minh chưa ai tải nếu log coverage/retention thiếu. Scanner chỉ xem column names không chứng minh free-text sạch. Vendor backups và offline copies cần `UNKNOWN/ASSURED` status khi không quan sát được.

## 6. Chính sách purpose-bound export: thiết kế trước khi query

### 6.1. Request contract

Mọi export request cần nêu **purpose**, output data product, aggregation grain, fields, row/tenant scope, authorized actor/recipient, allowed destination, classification, retention, legal/contract references, approval và evidence. Không chỉ truyền `tableName` và `format`.

### 6.2. Form quyết định

```yaml
approved_export_contract:
  export_policy_ref: COMPLETION-REPORT-EXPORT-v3
  source_asset_refs: [COURSE-COMPLETION-v4]
  business_purpose_ref: QUARTERLY-COMPLETION-TRENDS
  data_owner_ref: academic-data-owner
  allowed_recipient_ref: INTERNAL-QUALITY-ANALYSTS
  allowed_output_fields:
    - reporting_quarter
    - course_group
    - completed_learner_count
  forbidden_source_fields:
    - learner_ref
    - email
    - guardian_phone
    - raw_support_note
    - score
  row_scope_ref: APPROVED-TENANTS-AND-PERIODS
  aggregation_grain: QUARTER_AND_COURSE_GROUP
  small_cell_disclosure_review: REQUIRED
  destination_policy_ref: INTERNAL-REPORT-STORE-v2
  retention_policy_ref: RESEARCH-REPORT-RETENTION-v2
  classification_decision_ref: APPROVED-OUTPUT-v3
  unknown_field_policy: DENY_OR_REVIEW
  approval_state: PENDING_OR_VERIFIED_BY_WORKFLOW
```

Đây là **hợp đồng minh họa**, không phải config mặc định của Spring/warehouse. `approval_state` phải được xác thực bằng authority thực, không đọc từ JSON client tự gửi.

### 6.3. Row eligibility

Scope có thể là tenant/course/period/record state/legal hold/retention eligibility; không đặt predicate chỉ theo client-provided `tenantId`. Server phải lấy tenant và relationships từ trusted identity và business policy.

### 6.4. Field eligibility

Allowlist gồm đúng output fields; nếu source schema thêm field, query explicit projection không tự mang theo. Nhưng field-derived leakage vẫn phải test, nhất là free text, small-cell và exact timestamps.

### 6.5. Recipient và onward transfer

Được phép tải nội bộ không đồng nghĩa được gửi vendor hoặc public. Export destination phải là allowlisted storage/receiver với IAM, contract, purpose/TTL và audit; onward use hạn theo điều kiện đã duyệt.

### 6.6. Retention

Thời hạn không suy duy nhất từ label: phải dựa purpose, legal/contract obligations, copy type, subject rights và holds. Output cần expiry/hold review và disposition tracking.

### 6.7. Governance statuses

`DRAFT`, `APPROVED_FOR_DEFINED_SCOPE`, `REVIEW_REQUIRED`, `DENIED`, `EXPIRED` là quyết định khác nhau. Không chạy export vì label/approval field có tồn tại mà actual policy version chưa validated.

### 6.8. Positive path

Chính sách không nên cấm mọi export: approved cohort-level report cho đúng người nhận, bảo vệ small cells và có retention hợp lệ **phải** được chạy. Tối thiểu hóa là đạt đúng purpose với ít dữ liệu, không phải loại bỏ toàn bộ chức năng.

## 7. SQL anti-pattern: `SELECT *` và xuất toàn bảng

### 7.1. Anti-pattern cơ bản

```sql
SELECT *
FROM learning.course_completion;
```

Không có `WHERE` nên lấy mọi bản ghi trong bảng; không có explicit column projection nên bao gồm mọi field có thể chứa PII/tenant references. Đừng dùng query này cho API/report chỉ cần vài trường.

### 7.2. JOIN làm tăng scope

```sql
-- Anti-pattern: join toàn hồ sơ, điểm và ghi chú.
SELECT *
FROM learning.course_completion c
JOIN learning.learner_profile l
  ON l.learner_ref = c.learner_ref
LEFT JOIN learning.support_ticket s
  ON s.learner_ref = l.learner_ref;
```

Nếu thiếu tenant-aware join, dữ liệu có thể bị nối sai giữa tenants khi learnerRef không global unique. Có thể còn tạo **multiplication** nhiều support tickets × completions, nhân số dòng/PII.

### 7.3. Query đúng mục đích

```sql
SELECT
    date_trunc('quarter', completed_at) AS reporting_quarter,
    course_group,
    COUNT(DISTINCT learner_ref) AS completed_learner_count
FROM learning.course_completion
WHERE tenant_ref = :verified_tenant_ref
  AND completion_state = 'FINAL'
  AND completed_at >= :approved_period_start
  AND completed_at < :approved_period_end
GROUP BY date_trunc('quarter', completed_at), course_group
ORDER BY reporting_quarter, course_group;
```

Cú pháp là ví dụ PostgreSQL; `:verified_tenant_ref`, thời gian và role được cấp từ trusted server policy. `COUNT(DISTINCT learner_ref)` phải phù hợp định nghĩa “người hoàn thành”, không phải mọi attempt.

### 7.4. Projection vs SQL view

Một `VIEW` chỉ chứa allowed columns có thể hỗ trợ reuse/restrict quyền, nhưng nếu base-table grants vẫn rộng hoặc view chạy với security semantics không phù hợp, người dùng có thể lấy dữ liệu nguồn. Cần review DB privileges và cách view được thực thi theo engine/version.

### 7.5. Report cần detail thật

Đôi khi một instructor cần danh sách học viên thuộc khóa mình phụ trách để chấm bài; đó vẫn là row-level export hợp lệ **trong scope course/role/purpose**, không phải toàn table của mọi khóa. Chỉ select fields cần cho workflow, không tự bắt mọi report thành aggregate.

### 7.6. Null, row expansion, duplicates

Nếu query JOIN làm duplicate một người nhiều lần, report có thể sai và xuất nhiều raw rows. Kiểm nulls, join cardinalities, constraints, unique learners vs attempts và pagination consistency, không dùng `DISTINCT *` như cách “sửa” được mọi issue.

### 7.7. Query cost

Field projection, filters và DB-side aggregation giúp giảm transfer/serialization, nhưng DB query vẫn có thể scan nhiều source rows để tính aggregate. Tối ưu indexes/partitions/materialized summaries theo workload và security; không nhầm bytes returned với bytes processed.

### 7.8. Test acceptance

Với test synthetic có email/name/grade, actual serialized query result/CSV không xuất forbidden fields; wrong tenant/course không có rows; new source column không tự xuất; approved aggregate trả đúng counts theo định nghĩa. Quét logs/error paths, không chỉ query text.

## 8. Scope theo hàng: tenant, owner, course và business relationship

### 8.1. WHERE chỉ là một phần

Một query có `WHERE tenant_ref = ?` vẫn unsafe nếu param do client tự chọn. Tenant scope phải được gắn với authenticated identity/approved multi-tenant relationships, và asset policy không cho enumerate other tenants.

### 8.2. Instructor-course relation

Giáo viên chỉ được xuất grade của khóa được giao, không toàn learner table. Kiểm relationship tại service hoặc trusted DB policy, với join/key có tenant scope. Một role `INSTRUCTOR` không tự đủ.

### 8.3. Row-level security

Database RLS (nếu phù hợp engine/architecture) giúp hạn rows theo session/role/context; nhưng service account bypass hoặc connection-pool context rò giữa requests có thể làm yếu kiểm soát. Test role privileges, session variable resetting và direct access paths.

### 8.4. Approved time range

Một báo cáo Q3 không cần toàn lịch sử từ khi hệ thống ra mắt. Dùng period filters, thời hạn truy vấn và dữ liệu đủ purpose. Nếu research thật cần dài hạn, quyền đó phải được phê duyệt cụ thể.

### 8.5. Eligible subject records

Archived/expired/deleted accounts không nên tự nằm trong export chỉ vì bảng còn rows. Nhưng việc exclude data phải theo retention/legal hold/subject requests và reporting semantics; không tự xóa evidence cần cho appeal.

### 8.6. Pagination không phải access scope

`LIMIT 1000` trên `SELECT *` chỉ chia full dump thành trang; người nhận có thể gọi nhiều trang để lấy tất cả records. Cần enforce total export scope/rows/fields và audit, không chỉ chia nhỏ traffic.

### 8.7. Data subject linkage

Learner, guardian, instructor và support staff có thể cùng xuất hiện trong notes. “Chỉ lấy data của learner A” có thể kéo theo dữ liệu người khác. Free-text review, need-to-know và data categories cần xét nhiều subjects.

### 8.8. Bypass tests

Thử malicious/synthetic request với forged tenantId, guessed courseRef, offset pagination vượt giới hạn, filter `tenant=all`, expired role và direct DB service routes. Expected DENY/REVIEW theo policy, không trộn lỗi permission với “không tìm thấy dữ liệu”.

## 9. Scope theo cột: explicit projection và schema evolution

### 9.1. Chọn fields cần thiết

Field allowlist phải theo purpose/recipient, không theo những cột developer nhớ loại. Ví dụ cùng bảng completion có email dùng gửi notification; report tỷ lệ hoàn thành không cần email và thậm chí không cần stable learner ID trong final output.

### 9.2. Data dictionary

Catalog mỗi field với `category`, classification, owner, source/ref, purpose constraints, allowed recipients, retention, visibility in API/log/export. Trường khó xác định như free-text hoặc encoded payload dùng REVIEW_REQUIRED thay auto PUBLIC.

### 9.3. Output schema cố định

```yaml
output_schema_contract:
  product_ref: COMPLETION-AGGREGATE-v3
  format: CSV
  fields_in_order:
    - reporting_quarter
    - course_group
    - completed_learner_count
  additional_fields: DENY
  field_renaming_requires_review: true
  schema_version_change_requires_tests: true
  recipient_purpose_binding: REQUIRED
```

Nếu source schema thêm `guardian_phone`, projection vẫn chỉ ba fields. Nhưng derived rows hoặc query expressions mới có thể lộ thông tin, nên schema diff không thay full privacy review.

### 9.4. ORM entity vs DTO

Không trả ORM entity trực tiếp cho API/export; tạo dedicated projection/query DTO, tránh lazy associations, auto-serialization của fields mới và circular references. Kiểm actual Jackson serialization, not only class member names.

### 9.5. Reflection và map-based serializers

Generic function `entityToMap()` hoặc CSV serializer “đi qua tất cả getters” có thể thêm fields bất ngờ sau model change. Dùng explicit mapping và contract test snapshot có expected **set of field names**.

### 9.6. Hidden fields trong output

XLSX hidden sheets, PDF searchable layers, CSV comments/headers, ZIP embedded files, JSON nested metadata, Parquet schema metadata có thể lộ fields không hiển thị. Test actual exported artifact bytes/structure, không chỉ UI preview.

### 9.7. Dynamic columns

Người dùng chọn fields qua export UI chỉ nên chọn từ **server-defined allowlist cho principal/purpose**, không truyền raw SQL columns hoặc arbitrary JSON paths. Sensitive fields cần approval và reason; không tự allow `*` hoặc wildcard.

### 9.8. Drift prevention

Khi thêm field vào source, require data category/purpose/retention metadata và export contract review ở CI. Runtime unknown fields không tự bật để “giữ backward compatibility”; fail closed/review theo mức risk và monitoring.

## 10. Authorization: đọc bảng khác với xuất/chia sẻ dữ liệu

### 10.1. Quyền có nhiều tầng

`READ_ROW`, `READ_FIELD`, `EXPORT_DATA_PRODUCT`, `SHARE_WITH_RECIPIENT`, `PUBLISH_PUBLIC` và `ADMINISTER_STORAGE` là các actions khác nhau. Một principal có quyền đọc cá nhân để giải quyết ticket không tự có quyền xuất toàn bộ learners.

### 10.2. ABAC/ReBAC

Policy có thể xét user role, tenant, course relationship, data classification, requested fields, purpose, recipient, environment, time window và exceptions. Tránh logic đơn giản `role=ADMIN ⇒ export all`.

### 10.3. Trusted context

```text
trustedIdentity + approvedBusinessPurpose
  + resource/field classifications
  + row/tenant relationships
  + recipient/environment contract
  + policyVersion + legal/retention obligations
  → ALLOW / DENY / REVIEW_REQUIRED
  → field projection, aggregation, audit, expiry obligations
```

Không lấy `isApproved`, `classification`, `tenantOwner` từ request body chưa xác thực làm authoritative attributes.

### 10.4. Privileged DB readers

DBA/service owner có thể có technical SELECT vì operations/incident/DR, nhưng policy cần phân biệt operational access và export use. Audit/high-risk approval, JIT/break-glass và segregation of duties theo role.

### 10.5. Row/field policy layering

Service authorization, database privilege/RLS, data product projection và destination IAM cùng bảo vệ một quyết định. Nếu một layer fail hoặc bị bypass qua direct DB query, control khác có thể hạn blast radius; không chỉ dựa frontend checkbox.

### 10.6. Bulk export approval

High-volume personal data export có thể cần owner/privacy/security approval ngay cả khi requester có basic export permission. Threshold/band do policy đặt theo data class, audience, purpose, reachability; không dùng arbitrary legal threshold chung.

### 10.7. Time-bound authorization

Export token/signed URL phải scope đến artifact, recipient, expiry, download policy/one-time constraints nếu supported; revalidate approval at job execution/cutover. Một approval tháng trước không tự còn hiệu lực khi source/schema/recipient đã đổi.

### 10.8. Break-glass and audit

Incident có thể cần raw records trong restricted forensic workspace; ghi reason, scope, approver, time and access evidence. Không hạ table label hoặc trao quyền all-tenant CSV download vĩnh viễn vì một lần điều tra.

## 11. Báo cáo tổng hợp không đồng nghĩa dữ liệu vô danh

### 11.1. Vì sao aggregate là phương án tốt thường gặp?

Nếu purpose cần số người hoàn thành theo quý, DB-side aggregation tránh chuyển row-level personal records khỏi vùng nguồn. Điều này giảm scope đáng kể, không tự bỏ qua disclosure assessment.

### 11.2. Small-cell risk

Một nhóm course/quý chỉ có một học viên thì count=1 có thể kết hợp với danh sách công khai hoặc cohort knowledge để suy ra completion state. Vì vậy policy có thể yêu cầu small-cell suppression/roll-up hoặc protected query access.

### 11.3. Differencing

Hai report “cả cohort” và “cohort trừ một lớp” có thể cho biết trạng thái của lớp/learner hiếm qua phép trừ. Suppress một ô nhỏ nhưng công bố totals và các ô khác cũng có thể làm ô bị ẩn suy ra được.

### 11.4. Generalization

Chuyển exact date sang quarter, course name sang group, location sang region có thể giảm uniqueness; nhưng granularity nào đủ phụ thuộc audience, population và auxiliary data. Một field đã group không tự an toàn.

### 11.5. K-anonymity và giới hạn

K-anonymity kiểm mỗi QI equivalence class có ít nhất `k` records trong release theo QI đã chọn; không bảo vệ mọi sensitive attribute inference, background knowledge hay cross-release linkability. Không tự gắn PUBLIC khi metric đạt một k-value.

### 11.6. Differential privacy

DP có thể hữu ích cho statistical querying có nhiều lần công bố khi được thiết kế đúng adjacency, sensitivity, contribution bounds, mechanism và budget. Thêm noise tùy ý vào COUNT không tự là differential privacy; utility cũng cần kiểm.

### 11.7. Utility

Suppression/aggregation làm giảm chi tiết và có thể gây bias hoặc sai business decisions. Kiểm count distinct, cohort coverage, trend/fidelity và nhóm hiếm trong protected evaluation; một report privacy-pass nhưng utility-fail vẫn cần review.

### 11.8. Approved release

Chỉ artifact cụ thể qua privacy+utility+legal/license/audience review mới được publish theo quyết định; raw table/staging vẫn giữ classification và retention ban đầu. Không xem một successful SQL GROUP BY là declassification tự động.

## 12. Khi nào row-level export là hợp lệ?

### 12.1. Không chống mọi xuất dữ liệu

Một teacher cần danh sách học viên khóa mình để chấm điểm; finance cần transaction records được phép; admin có trách nhiệm hỗ trợ data subject access request. Row-level export có thể cần, nhưng vẫn phải đúng rows/fields/purpose/recipient/retention.

### 12.2. Câu hỏi “need-to-know”

Người nhận cần `email` để gửi notification hay chỉ cần `learner_ref` để reconcile? Có cần raw score hay score band? Có cần exact timestamp hay reporting date? Mỗi field thừa cần được challenge.

### 12.3. DSA/DPA và third-party

Partner nhận row-level data có thể cần hợp đồng vai trò/processing purpose, legal basis, allowed onward uses, security, retention, return/deletion và subprocessor conditions. DPA không thay field minimization.

### 12.4. Right to access

Yêu cầu cung cấp dữ liệu cho chính data subject cần identity validation và scope về cá nhân, không phải một full table. Records liên quan người khác (support notes/guardian) có thể đòi review/redaction theo applicable rights.

### 12.5. Legal hold/forensic exports

Preservation có thể yêu cầu giữ một subset evidence dù retention khác; tách restricted evidentiary use khỏi normal reports và áp owner, access/expiry/review. Không dùng legal hold chung như giấy phép export toàn tổ chức cho analysts.

### 12.6. Integrity and format

Nếu row-level export là yêu cầu chính đáng, cần complete/correct data within defined scope, e.g. CSV UTF-8 quoting và deterministic snapshot consistency. Data minimization không được làm mất fields bắt buộc cho authorized purpose.

### 12.7. Auditability

Lưu exportRef, policy/owner/recipient, field set, filtered row count, classification, destination, creator/approver, content version/hash, access events và retention evidence. Không lưu toàn row values trong audit log.

### 12.8. Re-evaluation

Một export contract duyệt cho education quality internal không tự hợp lệ cho AI model training hay cross-border partner. Khi scope mới, schema mới hoặc recipient mới, phải review lại.

## 13. Bảo vệ SQL layer: views, grants, RLS và audit

### 13.1. Role-based database access

Một job export report nên kết nối bằng DB role chỉ có quyền đọc đúng approved view/query/table columns, không dùng owner/superuser. Permission tại DB giúp giảm hậu quả nếu application code vô tình dùng `SELECT *`.

### 13.2. Example restricted view

```sql
-- Mẫu PostgreSQL dùng để minh họa một data product aggregate.
CREATE VIEW reporting.quarterly_completion AS
SELECT
    tenant_ref,
    date_trunc('quarter', completed_at) AS reporting_quarter,
    course_group,
    COUNT(DISTINCT learner_ref) AS completed_learner_count
FROM learning.course_completion
WHERE completion_state = 'FINAL'
GROUP BY tenant_ref, date_trunc('quarter', completed_at), course_group;
```

View này **chưa giải quyết tenant authorization hay small-cell disclosure**. Role grants, view owner/invoker semantics theo PostgreSQL version, row scope và public release gate cần thiết kế riêng.

### 13.3. Grant strategy

```sql
-- Minh họa: role report chỉ đọc view sau khi đã review quyền.
GRANT USAGE ON SCHEMA reporting TO completion_report_reader;
GRANT SELECT ON reporting.quarterly_completion
    TO completion_report_reader;
```

Không cấp `SELECT` trên bảng nguồn cho export role nếu không cần, revoke inherited privileges/risky default grants sau khi đánh giá. Đây không phải security proof vì role khác, views/function owners và connection pool còn có thể truy cập nguồn.

### 13.4. Tenant filter phải đáng tin

Một view có `tenant_ref` nhưng cho phép query tất cả tenants vẫn chưa thỏa authorization. Ứng dụng phải derive authorized tenant set từ principal, hoặc DB policy enforce tương ứng. Không chấp nhận `tenant=ALL` chỉ vì client gắn role `ADMIN`.

### 13.5. RLS caveats

PostgreSQL RLS có behavior liên quan table owners, bypass privileges, policies và session config; không dùng ví dụ `SET my.tenant` do client tùy chọn như bảo đảm. Test với **actual application DB role** và connection pooling/transactions, including direct SQL and multi-tenant flows.

### 13.6. Prevent dynamic SQL injection

Tên table/field không thể bind như giá trị trong mọi SQL API; nếu tool cho export tùy bảng, phải chọn từ server-owned mapping/allowlist identifiers, không nối chuỗi user input. Values dùng prepared parameters; hơn nữa, SQL-injection protection không tự giới hạn dữ liệu được phép export.

### 13.7. Statement timeouts và resource guards

Set query/transaction timeout, safe row/byte ceilings, concurrency/IO budgets và indexes phù hợp; guardrails giúp availability. Không dùng resource limits thay authorization/minimization: 10.000 rows có thể chứa secrets nặng hơn một million public descriptions.

### 13.8. Database auditing

Audit privileged queries/schema grants/exports theo safe query IDs, actor, scope, time, reason; tránh log raw bind values/PII. Nếu database audit chỉ ghi `SELECT` nhưng không biết file destination, cần liên kết application exportRef/transfer ledger.

## 14. Java/Spring Boot: DTO projections thay `findAll()`

### 14.1. Anti-pattern repository

```java
// Anti-pattern nếu endpoint chỉ cần số liệu nhóm/quý:
var entities = learnerRepository.findAll();
return csvExporter.export(entities);
```

Code có thể load toàn entity set vào heap, lazy-load thêm associations, log objects và tạo CSV với mọi getters. Thay thế bằng dedicated repository projection và server-validated scope.

### 14.2. DTO aggregate minh họa

```java
package com.example.learning.reporting;

import java.time.LocalDate;

public record CompletionReportRow(
        LocalDate reportingQuarterStart,
        String courseGroup,
        long completedLearnerCount
) {}
```

DTO này không có email/name/score; tuy nhiên courseGroup nhỏ có thể gây disclosure, nên report release cần privacy checks. `LocalDate` đại diện ngày bắt đầu quý được query tính theo timezone/calendar convention đã duyệt.

### 14.3. Repository boundary

```java
package com.example.learning.reporting;

import java.time.Instant;
import java.util.stream.Stream;

public interface CompletionReportRepository {
    Stream<CompletionReportRow> streamAuthorizedAggregate(
            VerifiedTenantScope tenantScope,
            Instant periodStart,
            Instant periodEnd);
}
```

`VerifiedTenantScope` là type của ứng dụng đại diện tenant permission đã kiểm, không phải lớp built-in Spring. Implementation phải dùng DB query projection/aggregate thực; stream resource lifecycle phải được đóng đúng transaction.

### 14.4. Output policy

```java
package com.example.learning.reporting;

public interface CompletionExportPolicy {
    ExportDecision evaluate(
            VerifiedExportPrincipal principal,
            ApprovedReportPurpose purpose,
            CompletionExportRequest request);
}
```

Các domain types trong bài là illustrative; policy cần xem authorized role/tenant/course, fields, recipient/destination, classification/retention, approval/expiry và compliance obligations.

### 14.5. Service outline

```java
package com.example.learning.reporting;

public final class CompletionReportExportService {
    private final CompletionExportPolicy policy;
    private final CompletionReportRepository repository;
    private final ApprovedExportSink sink;

    public CompletionReportExportService(
            CompletionExportPolicy policy,
            CompletionReportRepository repository,
            ApprovedExportSink sink) {
        this.policy = policy;
        this.repository = repository;
        this.sink = sink;
    }

    public ExportReceipt export(
            VerifiedExportPrincipal principal,
            ApprovedReportPurpose purpose,
            CompletionExportRequest request) {
        var decision = policy.evaluate(principal, purpose, request);
        if (!decision.isAllowed()) {
            return ExportReceipt.denied(decision.safeReasonCode());
        }
        try (var rows = repository.streamAuthorizedAggregate(
                decision.verifiedTenantScope(),
                decision.periodStart(),
                decision.periodEnd())) {
            return sink.writeApprovedRows(rows, decision);
        }
    }
}
```

Đây là **kiến trúc mẫu**, không phải code production ready: `ApprovedExportSink`, `ExportDecision`, `ExportReceipt` và request/context cần implement, streaming transaction lifecycle và asynchronous artifact handling cần được thiết kế/test. Chính sách không được chỉ kiểm trước rồi cho sink export mọi entity theo query khác.

### 14.6. Trusted tenant/period

Tenant và period nên được bind từ authoritative user permissions + approved report scope. Input client có thể đề nghị khoảng thời gian nhưng server enforce min/max và allowed relation; không tin `request.getTenantId()` làm authority.

### 14.7. Safe failures

Khi DB/query/file sink fail, không log full DTO/rows, connection strings, signed links hoặc SQL params. Ghi `exportRef,reasonCode,stage,rowCount` ở mức aggregate phù hợp; cleanup partial artifacts với status.

### 14.8. Test real serialization

Reflection DTO schema chưa đủ. Test actual exported CSV/JSON/Parquet content, headers, nested metadata, errors, logs, file name and ACL. Một Map/extra JSON property ngoài DTO vẫn có thể tạo leak.

## 15. Streaming/pagination: giải quyết performance, không thay tối thiểu hóa

### 15.1. In-memory `findAll`

Tải hàng triệu entities vào list có thể dẫn tới heap pressure/GC/OutOfMemoryError, repeated ORM queries và timeout. Nhưng thay bằng `Stream<Entity>` vẫn có thể chuyển toàn bộ personal records, nếu scope không đổi.

### 15.2. Server-side cursor/stream

Với authorized row-level export lớn, đọc theo cursor/stream/batches để hạn memory; quản connection/transaction/timeout, backpressure và failure state. JDBC drivers và Spring Data streaming có behavior phụ thuộc config/version; test với actual runtime.

### 15.3. Keyset pagination

```sql
-- Illustrative keyset pattern with stable composite ordering.
SELECT learner_ref, course_ref, completion_state
FROM learning.course_completion
WHERE tenant_ref = :verified_tenant_ref
  AND learner_ref > :last_seen_learner_ref
ORDER BY learner_ref
LIMIT :approved_page_size;
```

Pattern chỉ an toàn nếu `learner_ref` là key phù hợp và query ordering/uniqueness/joins/cutoff semantics được xác định. Nếu nhiều completion rows chung learnerRef, phải dùng **composite keyset** và continuation token có signed/verified context.

### 15.4. Offset pagination

`OFFSET` lớn có thể kém hiệu quả và thay đổi dữ liệu trong lúc quét gây duplicates/missing. Nếu export phải nhất quán, chọn snapshot isolation/consistent time boundary/cursor protocol phù hợp và ghi sourceVersion/cutoff.

### 15.5. Limits không thay data access

Một API `limit=1000` cho caller gọi 1000 lần vẫn xuất toàn table. Cần enforce total approved record scope, max export budgets, rate/quotas theo risk và request audit, không coi per-page limit là privacy.

### 15.6. Backpressure và cancellation

Khi người dùng cancel/download timeout, background job có thể tiếp tục tạo full CSV và để lại half-written file. Thiết kế cancellation, job TTL, cleanup partial artifacts, idempotency và verified scope; không hứa cancel HTTP đã dừng mọi batch.

### 15.7. Destination writes

Streaming trực tiếp tới file/shared object làm data rời source; chunked writes tạo retries/part files/temp spool. Phải bảo vệ sink/partial outputs, apply encryption/IAM/TTL và validate no prohibited fields **trước** transfer.

### 15.8. Positive path

Cho phép export lớn nếu purpose hợp lệ (ví dụ approved records transfer khi đổi hệ thống) với fields/rows/tenant/recipient được xác minh, streaming và recovery plan. Data minimization không đồng nghĩa giới hạn hàng tùy tiện gây mất dữ liệu bắt buộc.

## 16. Asynchronous export jobs, snapshot consistency và retry

### 16.1. Job state machine

```text
REQUESTED → AUTHORIZED → QUEUED → RUNNING → VALIDATING
   → PUBLISHED_TO_APPROVED_RECIPIENT → EXPIRED_OR_DISPOSED

Other states:
   DENIED | REVIEW_REQUIRED | FAILED | PARTIAL | CANCELLED
   ORPHAN_PENDING_REVIEW | UNKNOWN
```

Trạng thái pipeline là metadata; không tự chứng minh cleanup/physical erasure. Một job FAILED có thể đã viết partial CSV hoặc log raw data.

### 16.2. Per-job manifest

```yaml
export_job_manifest:
  export_ref: EXPORT-SYNTH-017
  principal_ref: APPROVED-ANALYST-SYNTH
  source_data_product_ref: COURSE-COMPLETION-v4
  output_contract_ref: COMPLETION-AGGREGATE-v3
  purpose_ref: QUALITY-REPORT-Q4
  tenant_scope_ref: SYNTH-TENANT-A
  approved_recipient_ref: QUALITY-ANALYSTS
  policy_version_ref: EXPORT-CONTROLS-v3
  classification: INTERNAL
  snapshot_consistency_ref: VERIFIED-CUTOFF-EPOCH
  output_destination_ref: RESTRICTED-REPORT-STORE
  retention_policy_ref: REPORT-EXPIRY-v2
  state: QUEUED
```

Nội dung synthetic. Nếu report chứa small-cell personal inference, classification phải review; `INTERNAL` trong ví dụ không phải kết quả phê duyệt thực.

### 16.3. Time-of-check/time-of-use

Request được duyệt trước khi queue; vài giờ sau source schema/tenant role/recipient policy đổi. Job phải kiểm lại essential authorization, field contract, policy version/expiry và target location trước query và trước publish.

### 16.4. Consistency

Long export có thể đọc dữ liệu thay đổi giữa batches; kết quả khó so với báo cáo khác. Dùng snapshot/consistent cutoff hoặc defined eventual consistency semantics theo DB, ghi report period và data-as-of timestamp.

### 16.5. Idempotency

Retry có thể tạo duplicate exports/versioned objects hoặc gửi hai emails cho cùng recipient. Dùng exportRef/idempotency, typed operation IDs, controlled key naming, manifest, cleanup of superseded artifacts và audit.

### 16.6. Quarantine trước publish

Output được viết tới staging restricted chưa accessible bởi recipients, validate schema, row/field scopes, disclosure/security metadata, owner/purpose/TTL rồi mới promote atomically/conditionally theo storage semantics. Không public file trước khi scanner chạy.

### 16.7. Failure isolation

Một worker crash sau khi ghi 80% export thì storage còn artifact. Mark PARTIAL, block sharing, cleanup after hold/forensic considerations, monitor orphan files, và **không** để object thành report hợp lệ chỉ vì tên trùng approved file.

### 16.8. Completion evidence

Ghi authorized decision, source/schema/policy versions, exact field list, aggregate counts, output checksum/ref, recipient/destination/expiry, delivery audit và cleanup state; tránh lưu raw row values trong GRC ticket.

## 17. CSV/XLSX/JSON/Parquet/PDF: không chỉ là chọn đuôi file

### 17.1. CSV pitfalls

CSV có row/column headers, delimiter/quoting/encoding và formula injection risk khi opened bằng spreadsheet. Nếu data là untrusted free text, các ô bắt đầu `=`, `+`, `-`, `@` có thể được spreadsheet diễn giải như công thức tùy ứng dụng; cần safe CSV escaping/neutralization theo workflow, **đồng thời** không chuyển free text không cần.

### 17.2. XLSX hidden worksheets

Một file Excel hiển thị report tổng hợp nhưng có worksheet ẩn chứa full table hoặc comment/metadata chưa xóa. Test workbook structure, hidden sheets, defined names, cell comments và embedded objects, không chỉ giao diện.

### 17.3. JSON nested structures

Một DTO chỉ có `learner_summary` nhưng nested `debug.user.profile` còn email/phone. Schema allowlist cần kiểm cây payload và actual serialized bytes, không chỉ top-level field names.

### 17.4. Parquet metadata

Parquet/columnar data có schema, row groups, statistics và storage paths, dễ dùng ở analytics. Chuyển file sang Parquet không làm data anonymous, cũng không tự bỏ source columns; check exact schema/columns và destination IAM/retention.

### 17.5. PDF underlying text

Một overlay che tên học viên không xóa searchable text/OCR/attachments/metadata. Cần redaction đúng file structure và QA, không coi visual masking đủ.

### 17.6. ZIP / compressed archives

Nén SQL dump giảm bytes nhưng không giảm sensitivity. Encrypted ZIP vẫn cần key management, approved recipient/retention; scanner không đọc được archive phải trả UNKNOWN thay “no PII found”.

### 17.7. Filenames/object paths

Không dùng `learner_email_2026-11.csv` hoặc `tenant_secret_token.csv` làm file name/URL. Paths, signed URLs, object tags và audit can become personal/secret copies ở access logs, support tickets, browser history.

### 17.8. Multi-format validation

Output contract và tests phải kiểm content, schema, metadata, hidden data, file naming, integrity, authorization và expiry cho **format thực**. Passing JSON test không bảo đảm PDF/XLSX export code an toàn.

## 18. Export destination: biến một query thành nhiều bản sao

### 18.1. Phân loại target

Mỗi export có destinationRef/recipientRef/region/environment, owner, classification, processing purpose, retention, access policy và deletion capability. Một object lưu trong bucket “private” vẫn có thể download qua long-lived signed URL.

### 18.2. Object storage

Block public access, enforce restricted IAM/ACL, encryption/KMS theo policy, TTL/lifecycle, versioning awareness và audit. Object tag hỗ trợ governance nhưng **không tự enforce** đúng quyền hoặc TTL.

### 18.3. Signed URLs

Scoped URI có expiry/recipient constraints nếu supported, không log token, không để file name chứa PII. Expired signed URL chỉ chặn một capability truy cập; những bản đã tải offline/copies vẫn còn.

### 18.4. Email/shared drives

Email attachment có forwarding/offline retention khó kiểm; shared drive link “Anyone with link” cũng có thể public trong thực tế. Cân nhắc secure controlled portal, download authorization và transfer ledger thay gửi raw files.

### 18.5. BI/warehouse extracts

Materialized views, dashboard caches, query history, notebook results và external BI provider storage có thể lưu bản sao. Export file đã xóa không tự xóa cached query/dataflows.

### 18.6. Third-party tooling

Vendor SDK/ETL connector có thể thu thập extra fields/logs; cần DPA/roles/processing scope, allowed onward sharing, region/retention và actual runtime field inspection. Certificate of compliance chung không chứng minh một export cụ thể đã minimised.

### 18.7. Versioned objects/backups

Overwrite một export theo cùng path có thể để lại noncurrent object versions, replicated copies, CDN/cache và backups. Disposition cần version/copy identity và evidence, không lấy latest object status làm toàn cảnh.

### 18.8. Close recipient access

Sau purpose/retention expiry, expire/revoke links, delete/return approved targets theo policy, track recipient assurance/unknown offline copies. Không tự tuyên bố physical purge ở vendor chỉ vì local bucket không còn file.

## 19. Logs, tracing, APM và sự cố tạo bản sao vô tình

### 19.1. Log không phải vùng “ngoài chính sách”

Một export service có thể log entity list, generated CSV header/body, SQL bind parameters, signed URL hoặc error screenshot. Logs tới APM/SIEM/support vendor thường có retention và readers khác nguồn.

### 19.2. Anti-pattern

```java
// Không dùng với dữ liệu học viên thật:
log.info("Exporting rows: {}", learnerRepository.findAll());
// Không log toàn result set, PII hoặc secret-bearing toString().
```

### 19.3. Safe audit event

```json
{
  "eventType": "DATA_EXPORT_REQUESTED",
  "exportRef": "EXPORT-SYNTH-017",
  "actorRef": "ANALYST-SYNTH-017",
  "dataProductRef": "COMPLETION-REPORT-v3",
  "purposeRef": "QUALITY-REPORT-Q4",
  "fieldContractRef": "AGGREGATE-FIELDS-v3",
  "decision": "REVIEW_REQUIRED",
  "safeReasonCode": "RECIPIENT_APPROVAL_MISSING",
  "rawValuesLogged": false
}
```

Boolean là intent; runtime test phải kiểm actual emitted payload. Opaque refs vẫn có thể linkable và cần controlled access/retention.

### 19.4. ORM/HTTP loggers

Hibernate bind logs, HTTP request body capture, exception stack, reverse-proxy access logs và trace baggage có thể lưu raw contact/signed URL. Test effective runtime config, bao gồm error/timeout paths, không chỉ application default logger level.

### 19.5. Metrics cardinality

Không dùng email, learnerRef, CSV path, query token, individual exportRef làm Prometheus labels khi có thể tạo high cardinality/linkability. Dùng `outcome,export_type,classification,environment`; per-export details ở protected audit store.

### 19.6. Debugging protected

Nếu mismatch cần row-level forensic evidence, giữ scoped sample trong restricted workspace với owner, caseRef, TTL/hold và safe ticket refs; không in toàn bảng vào CI assertion diff hoặc public issue.

### 19.7. Alerts

Phát hiện raw PII/secret trong logs, unapproved bulk download, external transfer, public object ACL hoặc query fanout. Alerts dùng safe identifiers/summary, không gửi raw matched values ra notification channel.

### 19.8. Scanner limitations

Scanner không thể đọc encrypted archive, một vendor sink hoặc toàn log samples phải ghi `UNKNOWN/PARTIAL_COVERAGE`, không “0 findings = safe”. Dashboard cần lastScanAt/coverage và owner.

## 20. Migration, backup và test: ngoại lệ không phá nguyên tắc

### 20.1. Backup có purpose riêng

Full backup có thể được phê duyệt phục vụ DR, integrity hoặc legal preservation. Điều đó không cho phép dùng file backup làm CSV analytics, marketing data source hoặc seed CI. Backup phải có access/region/encryption/retention/restore restrictions.

### 20.2. Migration copy

Chuyển database có thể cần snapshot/backfill/CDC; hãy xác định eligible records/field contract, tenant scope, rollback window, temporary identities và copy inventory. “Temporary” không có nghĩa raw copy tự hết hạn.

### 20.3. QA/test fixtures

Chỉ test mapper/schema? Dùng fully synthetic records. Muốn performance theo production cardinality, dùng synthetic distributions hoặc protected approved test scope; không dump 2 triệu full profiles để đo một index nếu có cách ít dữ liệu hơn.

### 20.4. Support incident

Một lỗi chấm bài của learner A cần controlled case-scoped inspection, không gửi full gradebook cho vendor. Nếu row-level debug cần thiết, xuất minimal fields trong forensic enclave, có TTL/authorization.

### 20.5. Schema change

Một migration thêm field `guardian_phone` có thể khiến old full-table export process bắt đầu chứa dữ liệu mới. CI regression cần schema allowlist gate và effective output tests, không chỉ migration script passes.

### 20.6. Backup restore

Restoring old export/DB dump có thể hồi phục records đã xóa sau đó. Reconcile deletion/retention/hold ledger và current authz trước khi phục vụ restored system; test synthetic deleted subjects no resurrection.

### 20.7. Temporary copies taxonomy

Snapshot, restore, validation CSV, CDC logs, staging DB, CI artifact, BI materialization và vendor copy có disposition rules khác nhau. Không dùng một `cleanup=true` hoặc `DELETE bucket prefix` chung khi chưa xem DR/legal dependencies.

### 20.8. Process audit

Ghi phương án đã cân nhắc ít dữ liệu hơn, lý do full snapshot nếu thật cần, owner, scope, expected expiry, exit criteria/verification và residual unknowns. Chỉ một file dump được đặt tên `backup_approved` không chứng minh tuân chính sách.

## 21. Analytics/AI: xuất table để “có nhiều dữ liệu hơn”

### 21.1. Chỉ cần thống kê, không cần hồ sơ

Đội analytics muốn biết số học viên hoàn thành theo khóa/quý nhưng yêu cầu toàn bộ `learner_profile`, `gradebook`, `assessment_result`. Đây là scope creep nếu output chỉ là counts/trends. Xây data product aggregate tại source/warehouse với field allowlist và release review.

### 21.2. Feature store

ML features có thể là dữ liệu suy diễn nhạy cảm; một export chứa stable learner IDs, timestamp và rare combinations vẫn có thể liên kết cá nhân. Phân loại derived features theo lineage, intended audience và risk, không tự gọi chúng anonymous vì là vector.

### 21.3. RAG/embeddings

Index toàn `support_ticket` hoặc gradebook để hỏi đáp AI tạo copies trong chunk store, vector DB, retrieval cache, prompt logs và provider. Nếu mục đích chỉ là hướng dẫn học kỹ thuật, ưu tiên public course docs, không đưa hồ sơ học viên “để AI biết hết”.

### 21.4. Prompt assembly

CSV đầu vào đã mask email nhưng retriever/tool call có thể ghép lại raw note. Test assembled prompts, tool inputs, responses, APM và retention terms của provider; preprocessor PASS không chứng minh toàn AI workflow không lộ.

### 21.5. Model training

Training use khác one-off report về purpose, legal/contract obligations, retention và khả năng ghi nhớ data. Xóa source DB không tự khiến model weights quên training data; cần chính sách xử lý trước train và review downstream.

### 21.6. Synthetic data

Nếu synthetic generator dùng production source, đánh giá exact/near-clones, membership inference và rare records. Thay name/email bằng random strings nhưng giữ exact grade/time/course không mặc nhiên synthetic an toàn.

### 21.7. Safer AI workflow

Start from task; use public/synthetic documents, approved minimal derived attributes, purpose-specific access, prompt redaction và provider contract. Nếu bắt buộc raw data cho một approved use, dùng restricted boundary và detailed retention/evidence, không mặc định export entire table.

### 21.8. Tests

Seed synthetic `learner17@example.test` và `SYNTH-SUPPORT-NOTE-017` trong test source, assert unneeded values không vào external requests/logs; verify tenant retrieval isolated, schema change không tự thêm fields, AI output không tái tạo raw grades.

## 22. External sharing và contract boundaries

### 22.1. Nội bộ khác external

Report được duyệt cho đội chất lượng nội bộ không tự được gửi research partner, marketing agency hay model provider. Approval phải gắn exact recipient/account/workspace, purpose, fields và allowed onward transfer.

### 22.2. DPA và xử lý dữ liệu

Hợp đồng có thể quy định controller/processor roles, purpose, subprocessor, region, retention, return/delete và security. Một DPA không thay actual CSV payload/SDK config, cũng không hợp thức hóa export thừa data.

### 22.3. Vendor SDK

SDK/ETL connector thường nhận arbitrary JSON fields; auto-collect có thể truyền full profiles. Giới hạn properties ở boundary, enforce schema allowlist, disable unnecessary telemetry và inspect actual outbound traffic.

### 22.4. Vendor yêu cầu “all rows”

Đòi failure case, minimal reproduction, required fields, expiry và secure workspace. Gửi synthetic case hoặc protected sample đủ scope trước; không chấp nhận “cần cả table để debug” như một exemption không cần giải trình.

### 22.5. Third-party copy inventory

Track active datasets, vendor logs, support tickets, backups, subprocessors. Những copies không thể quan sát ghi `ATTESTED/CONTRACT_ASSURED/UNKNOWN` với owner và follow-up, không điền zero.

### 22.6. Cross-border

Region của partner/storage có thể thay applicable transfer/legal requirements; mã hóa/TLS không tự giải quyết role/jurisdiction constraints. Kiểm exact endpoints/subprocessors trước khi gửi.

### 22.7. Offboarding

Revoke credentials/links, request return/deletion, verify observable scopes, theo dõi backups và offline downloads. API key revoke không xóa các copy đã nhận.

### 22.8. Honest communication

Chỉ báo rõ đã gửi dữ liệu gì, ai có quyền truy cập, confirmed downloads khi có evidence, current restrictions và unknowns. Không suy confirmed breach từ link reachability, không suy “không ai tải” khi access logs thiếu.

## 23. Retention, deletion, backups và quyền chủ thể dữ liệu

### 23.1. Export là asset mới

Artifact có `exportRef,createdAt,purpose,owner,recipient,destination,classification,retentionRule,expiry/hold,evidence`. Không giữ lịch sử CSV vô thời hạn vì “có thể dùng đối soát”.

### 23.2. Retention không theo label một cách cơ học

Cùng CONFIDENTIAL, điểm học viên dùng cho appeal khác email cho notification. Retention dựa category, purpose, legal/contract obligations, trigger, holds và copy type; không có TTL chung hợp pháp cho mọi CSV.

### 23.3. Disposition lifecycle

```text
CREATED_IN_RESTRICTED_STAGING
  → APPROVED_FOR_RECIPIENT
  → ACCESSIBLE_IN_DEFINED_WINDOW
  → EXPIRY_DUE / HOLD_ACTIVE
  → DISPOSITION_REQUESTED
  → EXECUTION_ACKNOWLEDGED
  → VERIFIED_NOT_RETRIEVABLE_IN_SCOPE

Other outcomes:
  PARTIAL | FAILED | UNKNOWN | BACKUP_EXPIRY_ASSURED
```

API delete 202 có thể chỉ nhận lệnh; HTTP 404 có thể là wrong role/path. Không dùng một phép kiểm để tuyên bố physical purge mọi copy.

### 23.4. Object versions

Overwrite CSV vẫn có thể giữ noncurrent versions, replicas, CDN caches, offline downloads và backup. Inventory versions/holds và evidence; latest object gone không đủ.

### 23.5. DR/hold

Legal hold hoặc DR backup có thể cần bảo tồn khác với active report. Tách access/use/purpose và disposition stage; đừng phá backup chain để đạt metric zero exports.

### 23.6. Data subject request

Yêu cầu xóa/sửa/truy cập cần identity validation và mapping source/exports/copies/vendors theo actual legal context. Không xóa dữ liệu người khác trong mixed file hoặc academic evidence phải giữ hợp lệ chỉ vì một user flag.

### 23.7. Restore anti-resurrection

Restore old full export/backup hoặc CDC replay có thể tái tạo record đã xóa sau đó. Restore vào quarantine, reconcile current deletion/retention/hold ledger và authz trước serving; test synthetic subject no resurrection.

### 23.8. Evidence

Ghi postcondition per target/version/scope, method/time/actor, hold/unknown; không lưu raw row list trong audit. Vendor backup attestation chỉ có assurance trong phạm vi họ công bố, không phải direct proof của từng byte.

## 24. SQL export inventory: ghi metadata để quản lý copies

### 24.1. Tách request, artifact và observation

Một request có thể tạo nhiều file versions/recipients; observation là lần scan của artifact, không phải bản mới. Catalog không cần lưu personal data, nhưng asset references cần bảo vệ access/topology.

### 24.2. DDL PostgreSQL minh họa

```sql
CREATE TABLE governed_export_request (
    export_ref              VARCHAR(160) PRIMARY KEY,
    source_asset_ref        VARCHAR(160) NOT NULL,
    purpose_ref             VARCHAR(160) NOT NULL,
    principal_ref           VARCHAR(160) NOT NULL,
    recipient_ref           VARCHAR(160) NOT NULL,
    field_contract_ref      VARCHAR(160) NOT NULL,
    policy_version_ref      VARCHAR(160) NOT NULL,
    requested_at            TIMESTAMPTZ NOT NULL,
    decision_state          VARCHAR(40) NOT NULL,
    approved_at             TIMESTAMPTZ
);

CREATE TABLE governed_export_artifact (
    artifact_ref            VARCHAR(160) PRIMARY KEY,
    export_ref              VARCHAR(160) NOT NULL
                            REFERENCES governed_export_request(export_ref),
    destination_ref         VARCHAR(160) NOT NULL,
    classification_label    VARCHAR(40) NOT NULL,
    retention_policy_ref    VARCHAR(160) NOT NULL,
    content_version_ref     VARCHAR(160) NOT NULL,
    artifact_state          VARCHAR(40) NOT NULL,
    created_at              TIMESTAMPTZ NOT NULL,
    due_at                  TIMESTAMPTZ,
    verified_at             TIMESTAMPTZ
);

CREATE TABLE governed_export_observation (
    observation_ref         VARCHAR(160) PRIMARY KEY,
    artifact_ref            VARCHAR(160) NOT NULL
                            REFERENCES governed_export_artifact(artifact_ref),
    scan_ref                VARCHAR(160) NOT NULL,
    observed_at             TIMESTAMPTZ NOT NULL,
    storage_version_ref     VARCHAR(160),
    observed_state          VARCHAR(64) NOT NULL,
    evidence_ref            VARCHAR(160)
);

CREATE INDEX idx_export_retention
    ON governed_export_artifact(artifact_state, due_at);
```

Production cần CHECK/FK/constraints, audit history/versioning, tenant isolation, restricted catalog access, idempotent jobs và retention cho metadata.

### 24.3. Overdue candidates

```sql
SELECT a.artifact_ref, a.export_ref, a.classification_label,
       a.artifact_state, a.due_at
FROM governed_export_artifact a
WHERE a.artifact_state IN ('ACTIVE', 'EXPIRED_REVIEW_DUE')
  AND a.due_at < NOW()
ORDER BY a.due_at, a.artifact_ref;
```

Đây chỉ là danh sách cần review, không tự xóa trước khi kiểm hold/recovery/contract. Missing due_at cần một detection riêng.

### 24.4. Contract drift

Reconcile actual source schema với approved fields và actual output header/columns với declared contract; catalog query alone không phát hiện copy chưa được discover. Cần object/drive/vendor inventory.

### 24.5. Historical copies

CSV download hai lần và gửi email cho nhiều recipients tạo thêm copies, dù catalog chỉ có một artifactRef. Transfer ledger cần track recipient/role/region/expiry và visibility.

### 24.6. Scan coverage

Report expected vs observed artifacts, versions, shares, vendors và scan failures. Scanner 403/timeout → STALE/UNKNOWN, không coi active count zero.

### 24.7. Owner

Mỗi artifact có owner cho disposition. Retention policyRef phải resolve thành trigger/expiry/review, không chỉ chuỗi “delete later”.

### 24.8. Protected metadata

Không dùng email/signed URL/raw SQL trong destination refs/path/audit. Dùng opaque IDs, protected mapping, least privilege và retention cho ledger.

## 25. CI/CD schema gates và test chống full-table export

### 25.1. Gate trước merge

Khi source schema thêm field PII hoặc exporter chuyển sang generic serializer, contract/schema diff phải fail/review. Kiểm actual SQL/DTO/output, không chỉ ghi review comment trên pull request.

### 25.2. Synthetic canaries

Tạo fake email, guardian number, reset token và support note trong source test; chạy actual query/mapping/export/error path, assert forbidden values không có trong CSV/JSON/log/CI artifacts. Không dùng production learner identities làm canary.

### 25.3. Policy contract minh họa

```yaml
export_privacy_ci_gate:
  gate_ref: MINIMAL-EXPORT-v3
  data_source_mode: SYNTHETIC_ONLY
  required_checks:
    - FIELD_ALLOWLIST
    - ROW_SCOPE_AND_TENANT_ISOLATION
    - PURPOSE_AND_RECIPIENT_APPROVAL
    - NO_RAW_AUTH_SECRETS
    - OUTPUT_SCHEMA_AND_METADATA
    - SMALL_CELL_DISCLOSURE_REVIEW
    - NO_SENSITIVE_VALUES_IN_LOGS
    - DESTINATION_ACL_AND_RETENTION
  unknown_field_outcome: BLOCK_OR_REVIEW
  incomplete_coverage_outcome: REVIEW_REQUIRED
```

Đây là policy intent, không phải cú pháp native của CI runner; phải có code/tests thực thi. Không coi việc đặt YAML trong repo là đã enforce.

### 25.4. Contract-test cases

Thêm `guardian_phone` vào entity, nested `debug.user`, wrong tenant/course query, forged classification, unapproved vendor, stale approval, partial output sau timeout. Positive test approved report still returns correct aggregates.

### 25.5. DLP scans

Detector có false positives/negatives, limits với encrypted ZIP, binary files, Unicode names, free text và sampling. No finding không chứng minh an toàn; unsupported format → UNKNOWN/REVIEW_REQUIRED tùy risk.

### 25.6. CSV formula injection

Nếu một free-text cell được phép xuất, test các giá trị synthetic bắt đầu `=`, `+`, `-`, `@` theo spreadsheet application và escaping/neutralization requirements. Cách tốt nhất khi không cần free text vẫn là không export field đó.

### 25.7. CI artifacts

JUnit assertion diffs, code coverage, screenshots, heap dumps và build artifacts có thể chứa source data. Bảo vệ runner scratch/retention, chỉ dùng synthetic fixtures và không in full expected/actual personal entities.

### 25.8. Production validation

CI PASS trong sandbox không chứng minh IAM/ACL, vendor retention, source grants hoặc old copies ở production. Cần runtime verification, access-control tests và scope/freshness report.

## 26. Guardrails theo rủi ro trước lúc xuất

### 26.1. Không chỉ đếm rows

Risk phụ thuộc category, label, số subjects, authorized purpose, recipient reachability, unknown fields, copy duplication, geography và legal/contract obligations. Một file nhỏ chứa live reset tokens nghiêm trọng hơn một report aggregate lớn.

### 26.2. Query pattern detection

Detect `SELECT *`, unbounded row queries, full dump commands, generic entity serializer hoặc export SQL được sửa sau approval. Pattern là signal, không phải breach proof: DR backup full table có thể hợp lệ trong approved boundary.

### 26.3. Context-aware exception

Approved DR backup process có own purpose/identity/retention/encryption/restore constraints, không trùng với CSV report exporter. Ngoại lệ phải có approval, scope, compensating controls và expiry/review, không hạ nhãn table để qua gate.

### 26.4. Multi-layer gate

```mermaid
flowchart TD
    REQ["Request report/export"]
    AUTH["Verify actor, action, tenant and purpose"]
    CONTRACT["Approved field and row contracts"]
    QUERY["Source projection/aggregation"]
    STAGE[("Restricted output staging")]
    QA["Schema, content, privacy and utility tests"]
    GATE{"Approved recipient, destination, retention?"}
    SEND["Release approved artifact only"]
    HOLD["Deny / protected review"]
    LEDGER[("Copy and decision ledger")]
    REQ --> AUTH --> CONTRACT --> QUERY --> STAGE --> QA --> GATE
    GATE -->|"Yes"| SEND --> LEDGER
    AUTH -->|"Failed"| HOLD
    GATE -->|"No or unknown"| HOLD
```

Error paths cũng phải bảo vệ partial files/logs. Một tool tên `export-validator` không có quyền tự phê duyệt luật/hợp đồng hoặc biến labels thành permissions.

### 26.5. High-risk escalation

Bulk gradebook/contact dump, public bucket target, external recipient mới, raw support notes hoặc secret-bearing archive thường đáng review chuyên biệt. Ngưỡng/roles do policy và jurisdiction/context xác định, không tự có universal limit hợp pháp.

### 26.6. Preventive, detective và corrective

Preventive: allowlist/projection/RBAC/ABAC/DB grants/recipient approval. Detective: DLP, schema drift, bulk export audit, object scans/copy growth. Corrective: stop transfers, restrict links, rotate compromised keys, disposition copies, incident management.

### 26.7. Coverage và confidence

Scanner chỉ đọc CSV không thể bảo đảm XLSX hidden sheets, PDFs, vendor logs và notebooks. Ghi `TESTED_SCOPE`, `UNTESTED_SURFACES`, detector confidence/error; không gộp 0 findings thành compliance proof.

### 26.8. Verify actual controls

Test actual output bytes, authz for wrong role/tenant, object ACL, old versions, endpoint errors, runtime policies và retention. Decision ALLOW chưa bảo đảm file sinh ra đúng field contract.

## 27. Metrics và giám sát

### 27.1. Metrics tham khảo

```text
governed_export_requests_total
governed_export_denied_total
governed_export_sensitive_fields_blocked_total
governed_export_unapproved_recipient_findings_total
governed_export_schema_drift_findings_total
governed_export_artifacts_active
governed_export_artifacts_overdue
governed_export_disposition_verified_total
governed_export_inventory_scan_failures_total
governed_export_created_bytes_total
```

Đây là metric names phải tự instrument, không phải mặc định Spring Boot/Micrometer. Định nghĩa rõ counter/gauge semantics, labels, aggregation scope và dữ liệu missing.

### 27.2. Export request rate

```promql
sum by (export_type, decision) (
  rate(governed_export_requests_total[15m])
)
```

Rate đo tốc độ requests/s trong cửa sổ, không phải số exports đang tồn tại. Instrument requests idempotently để retries không làm lệch counters nếu dashboard muốn đếm logical jobs.

### 27.3. Overdue artifacts

```promql
sum by (classification, destination_class) (
  governed_export_artifacts_overdue
)
```

Collector phải tách hold/legitimate retention và overdue unapproved; alarm không được auto-delete legally required evidence hoặc DR backup.

### 27.4. Scan failure

```promql
sum by (surface) (
  increase(governed_export_inventory_scan_failures_total[1h])
)
```

Scanner 403 → cảnh báo mất visibility, không “active exports = 0”. Dashboard cần `lastObservedAt`, expected vs observed source coverage.

### 27.5. Field-count monitoring

Monitor allowed/prohibited/source new fields, files with unapproved columns, export volumes/recipients and abnormal download rates. Không đưa raw field values, emails, learnerRef hay signed URLs vào Prometheus labels.

### 27.6. Drift

So source schema với approved contract, actual output headers với manifest, destination ACL với recipient authority. Tìm generic `SELECT *` newly introduced khi model changes.

### 27.7. Priority

Ưu tiên theo classification/reachability/number of subjects/purpose mismatch và evidence, không chỉ bytes. Một 10 KB CSV public chứa identifiers cần xử lý gấp hơn nhiều TB backup private hợp lệ.

### 27.8. Không ngụy tạo kết quả

Zero blocked exports có thể do không có attempt hoặc control không chạy; báo coverage. 100% data assets tagged không có nghĩa runtime thực sự hạn fields/rows.

## 28. Incident runbook: phát hiện xuất toàn bảng trái phép

### 28.1. Signals

New CSV có email/grades, job unbounded rows, connector unexpected fields, shared drive “anyone-with-link”, public object, bulk download bất thường hoặc support ticket kèm SQL dump.

### 28.2. Xác minh

Inspect actual file/schema trong restricted workspace, principal, source permissions, tenant/subject population, recipients, access/transfer logs, object versions và applicable policy. Không tự suy confirmed download chỉ từ link reachability.

### 28.3. Containment

Stop new jobs/connector egress, restrict/revoke links, quarantine files, reduce over-broad roles, rotate compromised secrets khi cần và preserve minimum forensic evidence. Không xóa live production/holds/DR snapshots tùy tiện.

### 28.4. Trace copies

Từ `exportRef` tới current/noncurrent versions, emails, drive, downloaded artifacts, notebooks, BI, CI, vendor backups và reexports. Ghi observation vs attestation vs unknown, không gửi raw rows vào public incident ticket.

### 28.5. Assess impact

Categorize data, subjects/tenants/recipient reachability, confirmed access when evidenced, linkability and legal/contract obligations. Privacy/legal owner quyết định notices theo jurisdiction; bài không áp universal deadlines.

### 28.6. Root-cause fix

Replace `SELECT *`/generic entity export bằng purpose-scoped projection/aggregation, fix tenant/field authz, recipient approval, destination TTL and schema CI gates.

### 28.7. Verify

Run synthetic negative tests, actual permissions, output content, audit and cleanup states. 202 DELETE hoặc revoked signed link không là proof mọi offline copies đã xóa; report uncertainty.

### 28.8. Postmortem

Ghi missing ownership, legacy exporter, broad roles, schema drift, test gaps, copy lifecycle failings và owner follow-up; tạo regression tests để hành vi cũ không tái xuất.

## 29. Case study A: báo cáo hoàn thành theo quý xuất cả learner_profile

### 29.1. Bối cảnh

Nhóm học vụ cần tính tỷ lệ hoàn thành theo `course_group` và `reporting_quarter`. Một analyst chạy `SELECT *` trên `learner_profile` kết hợp `assessment_result` rồi xuất CSV sang shared drive; trong dữ liệu có email, số điện thoại, điểm, guardian contact và timestamp. File chia sẻ cho đối tác làm dashboard. Dataset chứa cả học viên ngoài kỳ báo cáo.

### 29.2. Mục đích vs data thực

| Yêu cầu đúng | Hành vi sai |
| --- | --- |
| Số learners hoàn thành theo quý | Row-level contacts và điểm |
| Các nhóm khóa học được phê duyệt | All courses và historical records |
| Report đúng recipient | Drive link rộng/forwardable |
| Kết quả aggregate có disclosure review | Không kiểm small cells |
| TTL theo purpose | CSV tồn tại vô hạn |

### 29.3. Nguyên nhân

Thiếu approved report contract; DB role có broad table read; exporter dùng generic serializer; không có recipient approval, snapshot/field schema review, copy inventory hay TTL. Do bảng join nhân rows, số “người hoàn thành” còn bị tính sai theo số assessment attempts.

### 29.4. Khắc phục query

```sql
SELECT
  date_trunc('quarter', completed_at) AS reporting_quarter,
  course_group,
  COUNT(DISTINCT learner_ref) AS completed_learner_count
FROM learning.course_completion
WHERE tenant_ref = :authorized_tenant_ref
  AND completion_state = 'FINAL'
  AND completed_at >= :period_start
  AND completed_at < :period_end
GROUP BY date_trunc('quarter', completed_at), course_group;
```

Sau đó privacy/disclosure review nhóm nhỏ, utility verification, destination/recipient authorization và retention. Nếu business metric định nghĩa theo attempts, query phải điều chỉnh theo approved definition, không đơn giản copy mẫu.

### 29.5. Containment

Stop new exports, restrict shared drive link, scope historical copies/recipients/downloads, evaluate legal/contract notification requirements và clean up eligible copies. Không coi revoke link đã xóa offline attachments.

### 29.6. Negative tests

Thêm field `guardian_phone` vào source → export schema vẫn giữ đúng ba fields; wrong tenant → denied; external recipient chưa approved → block; aggregate cell size 1 → review theo policy; logs/CI không có raw contact.

### 29.7. Positive tests

Approved analyst nhận báo cáo đủ quarterly counts, đúng tenant/period, không mất utility; instructor có quyền vẫn xem detail của khóa được giao qua **workflow khác**, không cần full-table export.

### 29.8. Bài học

**Khi business question là aggregate, data product xuất ra nên là aggregate đã kiểm, không phải tập raw rows để người nhận tự tính.** Đo cả privacy và correctness.

## 30. Case study B: endpoint admin export lộ chéo tenant và schema mới

### 30.1. Bối cảnh

Một hệ thống multi-tenant có endpoint `GET /admin/learners/export?tenantId=X`. Handler kiểm `ROLE_ADMIN`, gọi repository `findAll()` và serialize ORM entity. Sau một release, entity được bổ sung `guardianPhone`; dù frontend chỉ hiện họ tên, CSV tự có cột mới. Admin tenant A thử đổi tenantId sang B và vẫn tải được file.

### 30.2. Threat

Access check ở route quá rộng; tenantId do caller điều khiển; repository không filter tenant/course; serializer overexposes fields; auth permission bị đánh đồng với bulk export right. File đi vào browser downloads, proxy logs, CDN/object store, có thể bị forward.

### 30.3. Dấu hiệu

Export size lớn hơn bất thường, source schema drift, user email/guardian field trong CSV, audit có requester A nhưng rows tenant B, temporary object versions tồn tại. Dù không có public exposure, unauthorized cross-tenant data access vẫn là failure nghiêm trọng.

### 30.4. Fix security model

Đưa source tenant/course scope từ authenticated principal và verified relationships; thiết kế separate `EXPORT_LEARNER_LIST` permission và purpose; use field allowlist DTO/query; check bulk volume/recipient/destination; audit safe refs; protect artifacts/expiry.

### 30.5. Controller architecture

```text
Authenticated principal
   → Verified tenant/course relationships
   → Allowed action/purpose and field contract
   → Scoped database projection
   → Restricted staging file
   → Content/authz validation and approved recipient
   → Time-limited download + disposition ledger
```

Không cho client tự gắn `isAdminOfTenant`, `classification=PUBLIC` hoặc `approvedExport=true` để bỏ qua checks.

### 30.6. Synthetic security tests

User A requesting tenant B => DENY. Admin A requesting all tenants => DENY unless explicit authority beyond tenant A. Schema new field => output unchanged. Direct object URL without entitlement => DENY. Approved admin A, intended learners/fields => ALLOW.

### 30.7. Incident/cleanup

Scope historical access events and released artifacts, restrict links, identify affected tenants/subjects and recipients, assess disclosure, rotate exposed tokens if any, remediate retained copies and monitor regressions. No “zero breach” claim if downloads not fully observable.

### 30.8. Bài học

**Role admin không thay quan hệ tenant/subject và không mặc định là quyền bulk export.** Server-side row and field security phải xuất hiện ở query và artifact release, không chỉ UI.

## 31. Case study C: full-table extract cho AI và migration không hết hạn

### 31.1. Bối cảnh

Team chuyển database sang cloud và muốn xây AI chatbot hỗ trợ học viên. Họ tái sử dụng production dump từ migration trong staging, index `support_ticket`, `learner_profile` và `gradebook` vào vector store; log lỗi model chứa raw prompts. Dump còn trong object storage versions, CI artifacts và vendor support diagnostics sau cutover.

### 31.2. Nhầm lẫn

“File đã nằm trong mạng nội bộ”; “embedding là data anonymous”; “mask email thì không thể nhận diện”; “migration xong thì dump tự biến mất”; “AI provider nào cũng lưu cùng cách”. Mỗi nhận định cần kiểm actual context/terms, không đúng mặc định.

### 31.3. Rủi ro

Unnecessary cross-purpose use (migration→AI training/retrieval), production-derived test copies, stable IDs, rare support/grade info, provider transfers, CI/trace logs, unknown vendor backups và potential deleted-subject resurrection qua restore/reindex.

### 31.4. Safer alternative

Tách purposes: migration dùng scoped backfill/CDC và rollback window; AI support retrieval chủ yếu trên public course docs/synthetic help examples; nếu một verified use-case cần support notes, minimize/redact dưới restricted processing/contract/approved retention và test actual prompts/results.

### 31.5. Copy inventory

```yaml
case_c_copy_inventory:
  case_ref: EXPORT-CASE-C-SYNTH
  copies:
    - type: MIGRATION_SOURCE_DUMP
      state: RESTRICTED_REVIEW
    - type: STAGING_DB
      state: APPROVED_PURPOSE_EXPIRED
    - type: VECTOR_INDEX
      state: PURPOSE_AND_CLASSIFICATION_REVIEW
    - type: CI_ARTIFACTS
      state: DISPOSITION_REVIEW
    - type: AI_PROVIDER_LOGS
      state: CONTRACT_ASSURANCE_PENDING
    - type: BACKUP_VERSIONS
      state: RETENTION_OR_HOLD_REVIEW
```

Status minh họa không chứng minh copy đã xóa; owner phải xác định actual state/capabilities.

### 31.6. Controls

Stop unapproved AI ingestion, isolate vector store, revoke broad migration roles, review provider policies, minimize prompts, classify derivations, set copy-specific TTL, restore/deletion safeguards và future schema gates.

### 31.7. Tests

New support-note field not auto-indexed; test canary absent from provider calls and shared logs; data subject deletion reflected in retrieval/cache where applicable; restricted DR backup remains available under approved scope, no public export.

### 31.8. Bài học

**Reuse full dumps giữa migration, debugging, analytics và AI là đổi mục đích xử lý có rủi ro.** Có sẵn file không phải business/legal justification; trước hết giảm dữ liệu và tách trust boundaries.

## 32. Ma trận kiểm thử chấp nhận anti-pattern “Export toàn bộ table”

### 32.1. Source, purpose và field coverage

| Test | Tình huống | Expected outcome |
| --- | --- | --- |
| Unbounded query | `SELECT *` trên learner table cho report | Block/review |
| Approved DR backup | Full backup dưới policy DR | Allowed within isolated controls |
| Unknown purpose | Export không có purposeRef | DENY/REVIEW |
| Missing owner | New report without data owner | REVIEW_REQUIRED |
| Prohibited field | `password_reset_token` in CSV | FAIL |
| New source column | `guardian_phone` added | Contract unchanged/review |
| Nested debug field | `debug.profile.email` | Fail content validation |
| Extra hidden sheet | XLSX raw gradebook | Fail |
| Mixed ZIP | Public+confidential data | Sensitive handling |
| Missing field classification | Unknown free text | Protective review |
| Source field renamed | Contract references stale column | CI review/fail |
| Approved aggregate | Only approved output fields | ALLOW after disclosure check |

### 32.2. Row scoping, tenant và role

| Test | Condition | Expected outcome |
| --- | --- | --- |
| Wrong tenant | Tenant A requests tenant B rows | DENY |
| Wrong course | Instructor not assigned | DENY |
| Learner access | Learner downloads other's profile | DENY |
| Forged tenant param | Request uses arbitrary tenantId | Ignore/verify |
| Role only | Admin role without export permission | DENY/REVIEW |
| Purpose mismatch | Support → marketing use | DENY |
| Expired approval | Old token/recipient | DENY/reapprove |
| DB direct path | Broad role bypass endpoint | DB/access guard |
| Page enumeration | Cursor iterates all tenants | Scope remains restricted |
| Batch size manipulation | `limit=999999` | Enforced server bounds |
| Positive instructor | Own course, approved fields | ALLOW |
| Positive subject access | Verified subject request | ALLOW properly scoped |

### 32.3. Aggregate/privacy and output correctness

| Test | Tình huống | Kết quả |
| --- | --- | --- |
| Tiny cohort | Cell size 1 | Disclosure review |
| Complementary leakage | Total reveals hidden cell | Fail/review |
| Hash email only | No name but stable digest | Not auto anonymous |
| Rare QI | Time/course/region unique | Linkability review |
| COUNT vs COUNT DISTINCT | Attempts counted as learners | Utility FAIL |
| Changed grouping | Quarter → exact date | Risk review |
| Added filter | Differencing membership | Review query/release history |
| Privacy PASS/utility FAIL | Trend becomes unusable | HOLD/REVIEW |
| Output schema exact | Three fields only | PASS_IN_SCOPE |
| Real bytes vs DTO | Extra metadata in file | FAIL |
| CSV formula | Spreadsheet interprets text | Mitigation needed |
| Snapshot drift | Pagination loses/duplicates rows | Correctness test |

### 32.4. Destination, copies và retention

| Test | Condition | Expected |
| --- | --- | --- |
| Public bucket | Raw confidential export accessible | Contain/FAIL |
| Signed link forwarded | Wrong recipient downloads | Deny if supported; follow-up |
| Old object version | Current file deleted | Partial/track versions |
| Shared drive | Anyone-with-link | Block/review |
| Vendor unapproved | Extra recipient/data fields | DENY |
| Vendor backup unknown | No verification path | UNKNOWN, not zero |
| CI artifact raw | Failed test prints CSV | FAIL |
| Email attachment | Offline copy exists | Record limitations |
| Retention due | Approved expiry reached | Disposition workflow |
| Legal hold | Authorized preservation | Restrict, no blind delete |
| HTTP 202 deletion | Vendor accepted request | Not VERIFIED |
| Wrong-role 404 | Verifier denied | UNKNOWN |
| Restore old file | Deleted subject reappears | Reconciliation FAIL |
| Credential after expiry | Old exporter identity still works | Revoke/FAIL |

### 32.5. Logs, metrics và incident

| Test | Condition | Outcome |
| --- | --- | --- |
| Log entity list | Learner toString printed | FAIL |
| ORM SQL bind logs | Email/secret leaked | FAIL |
| APM trace | Raw export body captured | FAIL |
| Metrics label PII | Email as label | FAIL |
| CSV in support ticket | Full table attachment | Contain/review |
| Scanner 403 | Report says zero PII | FAIL coverage reporting |
| DLP false positive | Fake credit number match | Triage without blind deletion |
| CI job canceled | Partial file remains | Restricted + cleanup |
| Job retry | Duplicate object versions | Idempotency/ledger |
| Permission cache stale | Wrong recipient still allowed | Invalidate/revalidate |
| Source schema drift | Contract not updated | Block/review |
| Positive approved export | Valid file, ACL, expiry | PASS |

### 32.6. Synthetic test fixture

```yaml
full_table_export_test_fixture:
  mode: SYNTHETIC_ONLY
  tenants: [SYNTH-TENANT-A, SYNTH-TENANT-B]
  data_products:
    - LEARNER_PROFILE
    - COURSE_COMPLETION
    - ACADEMIC_SCORE
    - SUPPORT_FREE_TEXT
    - QUARTERLY_COMPLETION_AGGREGATE
  canary_values:
    - learner17@example.test
    - SYNTH-RESET-TOKEN-017
    - SYNTH-GUARDIAN-CONTACT-017
  simulated_failures:
    - UNKNOWN_NEW_FIELD
    - WRONG_TENANT
    - UNAPPROVED_VENDOR
    - PUBLIC_OBJECT_LINK
    - RAW_VALUES_IN_ERROR_LOG
    - RETENTION_EXPIRED
    - SCANNER_PERMISSION_DENIED
```

Fixtures chỉ là giả; không đưa secret thật hay PII của học viên vào unit/CI tests. Canary scan phải test cả output and logs/error paths.

### 32.7. Outcome taxonomy

```text
PASS_IN_DEFINED_SCOPE
FAIL
REVIEW_REQUIRED
UNKNOWN
NOT_APPLICABLE_WITH_APPROVED_REASON
```

Không biến nhiều PASS_IN_SCOPE thành “mọi bản sao đã bị xóa” hoặc “report anonymous forever”. Đối tượng/boundary chưa được kiểm phải có owner/next review.

### 32.8. Positive và negative độc lập

Negative tests phải chặn unapproved personal-data exports; positive tests phải cho phép approved aggregation, course-scoped teacher report, properly authorized subject access và DR backup đúng policy. Một gate từ chối mọi export không chứng minh governance tốt.

## 33. Những ngộ nhận khiến full-table export lặp lại

| Ngộ nhận | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| “SELECT * chỉ là cú pháp tiện.” | Với export, field set không được review | Explicit projection |
| “Có SELECT privilege nghĩa có quyền gửi CSV.” | Read khác redistribution | Purpose/recipient authorization |
| “Role admin xem được tất cả.” | Tenant/subject/purpose still constrained | ABAC/ReBAC |
| “File nằm trong nội bộ nên an toàn.” | Người nhận, log, device khác trust zone | Destination ACL/retention |
| “CSV nhỏ nên ít rủi ro.” | Có thể chứa secrets/PII hiếm | Risk by class/reachability |
| “LIMIT 1000 đã tối thiểu hóa.” | Có thể tải tất cả qua nhiều pages | Total scope/authorization |
| “Streaming giải quyết mọi vấn đề.” | Vẫn chuyển mọi sensitive fields | Field and row minimization |
| “Chunked API không phải bulk export.” | Caller có thể enumerate toàn DB | Bound scope/monitor |
| “Bỏ email là vô danh.” | Rare QI/score/time linkability | Disclosure review |
| “SHA-256(email) là anonymous.” | Stable digest/dictionary | Pseudonym governance |
| “Aggregation luôn an toàn.” | Small cells/repeated queries | Cell and release review |
| “COUNT(*) là số học viên.” | Một người nhiều attempts | Define business grain |
| “K=5 luôn hợp pháp.” | No universal threshold | Threat model/policy |
| “Thêm noise tùy ý = DP.” | Cần mechanism/sensitivity/budget | Formal DP review |
| “Chỉ export fields hiển thị trên UI.” | Backend có thể trả hidden attributes | Actual output test |
| “DTO tên SafeDTO đã safe.” | Mapper/serializer/metadata có thể thêm field | Contract tests |
| “ORM findAll nhanh khi dữ liệu nhỏ.” | Thừa rows/fields và future scale | Scoped projection |
| “New source columns không ảnh hưởng exporter.” | `SELECT *` tự thêm fields | Schema drift gate |
| “RLS tự bảo vệ mọi đường.” | Bypass roles/pooling/view semantics | Test actual roles |
| “WHERE tenant_id=? là đủ.” | Client có thể tự chọn tenant | Trusted tenant context |
| “Join learner_id không cần tenant.” | IDs có thể trùng xuyên tenant | Tenant-aware joins |
| “DISTINCT * sửa mọi duplicate.” | Không sửa logic join hoặc overexposure | Correct joins |
| “Chỉ admin được tải nên khỏi audit.” | Admin misuse/error vẫn xảy ra | Export ledger |
| “Database view là access policy đầy đủ.” | Base grants/view semantics khác | Defense-in-depth |
| “Read-only role không thể leak.” | Can select/export full table | Export restrictions |
| “Export xong mới mask cũng được.” | Raw đã đi qua staging/logs | Minimize at source |
| “Dataset test không có PII.” | Prod-derived clone still personal | Provenance/review |
| “Nén file làm giảm nhạy cảm.” | Compression không remove PII | Same classification |
| “Encrypted CSV có thể public.” | Keys/recipient/metadata risks | Access + purpose |
| “DPA đủ thay kỹ thuật.” | Runtime SDK fields/logs vẫn sai | Verify transfers |
| “Vendor cần tất cả rows để debug.” | Thường có minimal repro | Scope and approval |
| “AI chỉ thấy embeddings nên vô hại.” | Derived linkability/inference | Data lineage |
| “RAG nên index mọi bảng.” | Cross-purpose overcollection | Approved documents only |
| “Prompt redaction là tất cả.” | Tool outputs/response/vendor logs | End-to-end tests |
| “CSV không có malware risk.” | Formula injection when opened | Safe export encoding |
| “PDF che hình là redact.” | Underlying text/metadata | File-level validation |
| “XLSX chỉ sheet hiện là nội dung.” | Hidden sheets/comments remain | Workbook inspection |
| “Parquet tự bỏ PII.” | Format transformation retains columns | Schema allowlist |
| “Tag Confidential tự chặn tải.” | IAM/ACL may be public | Runtime access tests |
| “Signed URL hết hạn thì file mất.” | Object/downloads persist | Copy lifecycle |
| “Overwrite file xóa phiên bản cũ.” | Noncurrent versions/backups | Version-aware deletion |
| “Delete 202 nghĩa đã xóa xong.” | Async acknowledgement | Per-target verification |
| “HTTP 404 nghĩa mọi bytes biến mất.” | Wrong role/path, backup | Evidence limits |
| “Backup đã được duyệt cho mọi purpose.” | DR khác analytics | Purpose isolation |
| “Migration complete tức copies cleaned.” | Staging/CDC/CI remain | Exit review |
| “CI artifacts chỉ là logs.” | Assertions may include raw rows | Secure test outputs |
| “Metric label email giúp debug.” | PII/high cardinality | Safe aggregate labels |
| “Scanner không thấy gì nghĩa an toàn.” | Missing coverage/false negatives | UNKNOWN status |
| “Bỏ quyền user là xóa exports.” | Copies/access links remain | Disposition ledger |
| “Legal hold cho phép marketing reuse.” | Preservation != reuse | Restrict purposes |
| “Không cần TTL vì file để tham khảo.” | Unbounded footprint | Approved expiry |
| “One-time exception có thể dùng tiếp.” | New recipient/time/scope | Reapproval |
| “100% catalog labeled là compliant.” | Runtime controls may drift | Test effective output |
| “Export incident xác nhận chưa có ai tải.” | Logs may be incomplete | Evidence uncertainty |
| “Deny all exports là privacy tốt.” | Blocks legitimate workflows | Positive test contract |
| “Cứ có nhiều dữ liệu thì analytics tốt hơn.” | Risk/utility often worsens | Purpose-specific dataset |
| “Có thể sửa output sau khi gửi nhầm.” | Offline copies persist | Containment + follow-up |

## 34. Câu hỏi thường gặp

**Q1. Export toàn bộ table có luôn sai?** Không. Full backup/authorized migration có thể chính đáng nếu đúng purpose, IAM/retention và recovery. Anti-pattern là xuất thừa hoặc trái scope cho use case.

**Q2. Vì sao `SELECT *` nguy hiểm?** Nó mang mọi columns, kể cả fields mới, và thường đi kèm query không giới hạn rows; rủi ro đặc biệt khi materialize outside source.

**Q3. Thêm `WHERE` có đủ không?** Chưa; còn field allowlist, trusted tenant scope, purpose, recipient và downstream copy controls.

**Q4. Có nên cấm `SELECT *` trên toàn source code?** Không áp mù quáng; dùng context/risk review. Backup/migration/diagnostics có thể có lý do; report/API nên có explicit projection.

**Q5. Pagination giúp privacy?** Giúp performance, không tự hạn tổng số records caller có thể enumerate.

**Q6. Streaming giúp gì?** Giảm memory pressure và cho pipeline xử lý large authorized datasets, không tự loại fields/rows không cần.

**Q7. ORM `findAll()` có thể gây leak không?** Có, nhất là khi serialize full entities, lazy associations, added fields hoặc log toString.

**Q8. Dùng DTO có đủ an toàn?** Là bước quan trọng; vẫn cần actual serialization tests, authorization và destination/retention controls.

**Q9. Field allowlist là gì?** Tập chính xác fields được xuất cho purpose/recipient, không phải danh sách fields “nhớ cấm”.

**Q10. Table classification đủ để quyết export?** Không. Một table có nhiều data categories và output context khác nhau; cần field/row/purpose review.

**Q11. Vì sao source admin không tự có export permission?** Quyền vận hành nguồn khác quyền phân phối personal data tới recipients; cần action- and purpose-based authorization.

**Q12. Role teacher có thể xuất learners?** Có thể trong khóa được phân công và fields cần thiết theo policy, không phải toàn tổ chức.

**Q13. Làm sao ngăn cross-tenant export?** Verify tenant relationships server-side, correct joins/RLS/DB grants và test wrong-tenant requests.

**Q14. `tenantId` gửi từ client có đáng tin?** Không tự; phải đối chiếu authenticated principal/approved scope.

**Q15. Khi nào dùng aggregate?** Khi business question chỉ cần counts/trends/statistics thay row-level identities, sau disclosure/utility assessment.

**Q16. Aggregate có luôn anonymous?** Không, small-cell và overlapping releases/filters có thể suy ra cá nhân.

**Q17. K-anonymity bảo đảm vô danh tuyệt đối?** Không; phụ thuộc QI, population, auxiliary information và các dạng inference.

**Q18. Hash email có làm export vô danh?** Không mặc định. Stable hash dễ join hoặc dictionary attacks, vẫn có thể là pseudonymous data.

**Q19. Có thể export learnerRef thay email?** Chỉ nếu purpose thật cần và policy cho phép; stable ID vẫn linkable.

**Q20. Báo cáo 1 triệu rows có luôn nguy hiểm hơn 100 rows?** Không; category/reachability/purpose quan trọng. 100 secret tokens public có thể rất nghiêm trọng.

**Q21. Làm sao chọn fields cần?** Từ business purpose/consumer output contract, hỏi mỗi field có cần cho quyết định hay không, thử projection/aggregate alternatives.

**Q22. Nếu source thêm field mới?** Schema diff/category review, output allowlist không tự thêm, CI test actual files.

**Q23. Nếu người dùng muốn chọn cột động?** Chỉ từ server-defined allowlist theo identity/purpose, không tùy ý identifiers/SQL.

**Q24. Có nên dùng database view?** Có thể để giới hạn columns/permissions, nhưng cần xét view privileges, tenant checks và actual DB engine behavior.

**Q25. RLS có tự bảo đảm mọi users không xem chéo tenant?** Không nếu roles bypass/pooling context sai hoặc direct routes không được kiểm.

**Q26. Tại sao SQL GROUP BY vẫn có thể xử lý nhiều dữ liệu?** Database có thể scan source rows để aggregate; output ít không đồng nghĩa compute ít, cần optimize separately.

**Q27. Vì sao COUNT DISTINCT quan trọng?** Nếu một learner có nhiều attempts, COUNT(*) có thể sai khi mục tiêu đếm người hoàn thành.

**Q28. CSV có rủi ro ngoài PII?** Có thể bị spreadsheet formula injection từ untrusted cell content, bên cạnh overexposure/encoding errors.

**Q29. XLSX có hidden data?** Có hidden sheets/comments/metadata; validate entire workbook, không chỉ sheet hiển thị.

**Q30. PDF bị che bằng hình có an toàn?** Không mặc định; underlying text/OCR layer vẫn có thể trích xuất.

**Q31. JSON DTO không có email nghĩa chắc chắn safe?** Chưa; nested structures, response metadata, logs và serializers có thể lộ.

**Q32. Parquet có tự bỏ PII?** Không; là format lưu trữ dữ liệu, columns/metadata vẫn phải kiểm.

**Q33. Có thể gửi approved report qua email?** Tùy purpose/recipient/policy; attachment forwarding/offline copies cần được đánh giá, portal kiểm soát có thể phù hợp hơn.

**Q34. Signed URL có đủ bảo vệ file?** Chỉ là một capability có scope/expiry, còn IAM, logs, recipients, downloads và object retention.

**Q35. Object tag CONFIDENTIAL có chặn public download?** Không tự, phải verify access controls/bucket policy/runtime.

**Q36. Vendor có DPA thì có cần field allowlist?** Có. DPA không làm SDK/exporter tự gửi ít dữ liệu hơn.

**Q37. Đưa full table vào AI provider có lợi không?** Chỉ có thể làm khi purpose/authority/necessity thực sự được đánh giá; thường nên dùng minimal/synthetic/public data cho use case.

**Q38. Embeddings có phải anonymous?** Không mặc định; có thể linkable hoặc tiết lộ semantic information.

**Q39. Test dataset tên synthetic có an toàn không?** Không chỉ dựa tên; production-derived copies hoặc generator có memorization cần đánh giá.

**Q40. Có thể dùng full backup làm BI datasource?** Không mặc định; backup phục vụ DR/preservation, BI cần approved data product riêng.

**Q41. Retention export có thể tính từ label không?** Label là input, nhưng expiry dựa purpose, category, obligations/holds/copy type.

**Q42. Xóa current object nghĩa file đã mất?** Không nếu còn noncurrent versions/replicas/backups/offline downloads.

**Q43. DELETE 202 có nghĩa xóa xong?** Không tự; có thể chỉ accepted/queued, cần xác minh postcondition đúng scope.

**Q44. Nếu scanner mất quyền thì kết luận gì?** UNKNOWN/STALE và alert, không coi zero findings là safe.

**Q45. Tại sao logs cần test?** Error stack/ORM bind/HTTP body/APM có thể lưu raw rows hoặc signed URLs dù final export an toàn.

**Q46. Metrics label nên chứa learnerRef không?** Không nên do PII/linkability và high cardinality; giữ exact refs trong protected ledger.

**Q47. Khi phát hiện full export lộ public nên làm gì trước?** Stop new exposure/restrict access, preserve minimal evidence, triage impact/copies, fix root cause và kiểm cleanup theo authority.

**Q48. Không có log download nghĩa không ai tải?** Không thể suy khi logs incomplete/unavailable; ghi uncertainty.

**Q49. Có cần positive tests?** Có. Approved reports/access/backup phải hoạt động đúng; deny all là governance kém.

**Q50. Một thay đổi hiệu quả nhất là gì?** Bắt đầu từ business purpose, tạo exact output contract/field+row projection và enforce authorization trước khi đưa bất kỳ raw data nào ra ngoài.

## 35. Bài tập thực hành: thay full-table export bằng data product tối thiểu

Giả sử learning platform sử dụng Spring Boot, PostgreSQL, Kafka, object storage, BI và có vendors. Mọi bài tập chỉ dùng **dữ liệu synthetic** hoặc môi trường được cấp phép; không xuất/xóa hồ sơ production thật và không thử vượt quyền hệ thống người khác.

### 35.1. Nhận diện anti-pattern

1. Nêu khác biệt giữa `SELECT *` trong approved DR backup và trong monthly learner report.
2. Liệt kê 10 fields không cần cho báo cáo số người hoàn thành theo quý.
3. Phân biệt quyền `SELECT`, `EXPORT`, `SHARE` và `PUBLIC_PUBLISH`.
4. Giải thích vì sao `findAll()` rồi stream CSV vẫn là full-table export.
5. Vẽ dataflow từ source DB tới CSV, shared drive, email, notebook và vendor.
6. Phân loại dữ liệu contact, grade, credential, support notes, temporal metadata.
7. Giải thích vì sao một CSV có 1% rows chứa reset token vẫn cần review.
8. Chỉ ra những bản sao ẩn trong CI logs, APM, ORM TRACE, caches và backups.
9. Thiết kế threat model cho research partner có public course/student lists.
10. Phân biệt data subject risk và system availability/performance impact.
11. Đánh giá hashing email và stable learnerRef trong full data extract.
12. Nêu 5 ví dụ business purpose không cần individual IDs.
13. Thiết kế checklist “do we need all fields?” cho code review.
14. Mô tả khi nào row-level export vẫn hợp lệ cho instructor.
15. Thiết kế cách track exports tồn tại ngoài centralized object storage.

### 35.2. SQL và data contract

16. Thay `SELECT * FROM learner_profile` bằng projection chỉ các fields cần.
17. Viết query count DISTINCT learners theo course group/quý với tenant scope.
18. Kiểm join `learner_ref` thiếu `tenant_ref` và thiết kế cách tránh mapping chéo.
19. So sánh COUNT(*) và COUNT(DISTINCT learner_ref) với synthetic attempts.
20. Thiết kế schema approved output gồm ba fields, no additional columns.
21. Viết test khi source thêm `guardian_phone` nhưng export không được thêm field.
22. Thiết kế SQL view/report role permissions cho quarterly completion.
23. Nêu các caveats khi dùng PostgreSQL RLS với DB owner/superuser roles.
24. Thiết kế trusted tenantScope từ authenticated principal, không client param.
25. Chọn index/partition và giải thích performance vs privacy là hai cổng độc lập.
26. Đề xuất query snapshot/cutoff khi dữ liệu thay đổi lúc export.
27. Viết keyset pagination đúng với composite business key giả định.
28. Giải thích vì sao LIMIT/OFFSET không thay authorized row scope.
29. Thiết kế query count/quality reconciliation không in raw personal rows.
30. Nêu tác động của suppression/aggregation với rare cohorts và utility.

### 35.3. Java/Spring Boot, CI và exporter

31. Tạo `CompletionReportRow` DTO không có email/name/score.
32. Thiết kế repository interface trả server-side approved aggregate.
33. Viết policy decision interface theo principal/purpose/tenant/recipient.
34. Tạo negative test caller tự gắn `classification=PUBLIC`.
35. Tạo negative test tenant A không export tenant B.
36. Tạo positive test instructor chỉ export learners thuộc course được giao.
37. Viết test actual serialized CSV headers đúng allowlist.
38. Viết test nested JSON không chứa extra `debug.user` fields.
39. Tạo synthetic email/token canary và test logs/CSV/CI artifacts.
40. Mô phỏng exporter crash sau 80% rows; kiểm partial object quarantine.
41. Thiết kế idempotent exportRef cho retry/duplicate deliveries.
42. Viết scan/test CSV formula injection với synthetic cell values.
43. Thiết kế schema drift CI gate khi model thêm personal field.
44. Thiết kế snapshot/transaction resource lifecycle cho streaming.
45. Đặt rate/row/byte/concurrency guards theo context nhưng không coi chúng thay authz.

### 35.4. Destinations, retention, vendor, audit

46. Thiết kế object storage IAM và approved recipient TTL cho confidential CSV.
47. Test unauthenticated/wrong role không thể tải artifact.
48. Kiểm object current/noncurrent versions và historical links.
49. Thiết kế export artifact ledger SQL có request/artifact/observation states.
50. Mô phỏng scanner 403 và yêu cầu dashboard hiển thị STALE/UNKNOWN.
51. Viết retention decision cho report export khác DR backup.
52. Nêu vì sao vendor API 202 không phải physical purge.
53. Thiết kế DPA/contract checklist khi gửi report cho external research vendor.
54. Tạo test AI retrieval không ingest raw gradebook ngoài scope.
55. Thiết kế dữ liệu synthetic cho unit/performance tests thay production clone.
56. Viết incident triage cho “Anyone with link” CSV có 10.000 learners.
57. Phân biệt confirmed recipient download với potential accessibility.
58. Thiết kế cleanup/offboarding khi vendor contract hết hạn.
59. Tạo metrics và audit mà không gắn email/learnerRef vào labels.
60. Soạn go/no-go review report cho release exporter mới và residual unknowns.

### 35.5. Câu hỏi tình huống

**Tình huống A:** Team chấm bài cần 25 learners thuộc course được phân công, nhưng exporter generic tải 300.000 profiles để lọc ở UI. Hãy chỉ ra source query, authorization và artifact controls cần thay.

**Tình huống B:** Báo cáo quý được group đúng nhưng một courseGroup có một học viên; sau đó partner có thêm bảng thông tin công khai. Hãy thiết kế privacy disclosure review, small-cell handling và change-triggered reassessment.

**Tình huống C:** Một `SELECT *` ở BI không lộ theo UI nhưng XLSX export còn hidden sheet chứa contact details. Đề xuất format-specific tests và cleanup historical files.

**Tình huống D:** APM log raw SQL bind values khi report job fail, trong khi output CSV đúng allowlist. Phân biệt privacy gate ở output và ở toàn pipeline, sửa error path và test actual logs.

**Tình huống E:** Full database snapshot hợp lệ cho DR bị dùng lại để tạo synthetic AI training set. Nêu ranh giới purpose/contract, data minimization, risk ở derived features và retention của source copies.

### 35.6. Tiêu chí đánh giá

Bài làm đạt nếu có business purpose rõ; row/field allowlist được enforce ở trusted boundary; privacy/utility checks; authorized role/tenant/recipient; actual bytes/format/log/CI tests; copy retention/version/verification; không nhầm read với share, hash với anonymous hay backup với report.

## 36. Mini-lab tổng hợp: sửa exporter `findAll()`

### 36.1. Mục tiêu

Tạo một sandbox nhỏ với source bảng learner/course completion, hai tenants, một endpoint report giả và object store local giả. Bắt đầu bằng exporter anti-pattern, sau đó chuyển sang explicit projection/aggregate, tests authz/field contract, output privacy/utility, destination TTL và audit. Không sử dụng production data hoặc credentials thật.

### 36.2. Synthetic dataset

```json
[
  {
    "tenantRef": "SYNTH-TENANT-A",
    "learnerRef": "SYNTH-A-01",
    "courseGroup": "BACKEND",
    "completionState": "FINAL",
    "completedAt": "2026-02-03T09:10:00Z",
    "email": "learner.a01@example.test",
    "guardianPhone": "SYNTH-PHONE-017",
    "score": 83
  },
  {
    "tenantRef": "SYNTH-TENANT-B",
    "learnerRef": "SYNTH-B-01",
    "courseGroup": "DATA",
    "completionState": "FINAL",
    "completedAt": "2026-02-04T10:15:00Z",
    "email": "learner.b01@example.test",
    "guardianPhone": "SYNTH-PHONE-018",
    "score": 91
  }
]
```

Mở rộng fixtures để có nhiều learners/attempts, small groups, records outside period, NULLs, special course groups và synthetic supportNote. Không sao chép rare patterns của người học thật.

### 36.3. Đầu vào job contract

```yaml
mini_lab_export_contract:
  export_ref: EXPORT-LAB-SYNTH-017
  source_ref: COURSE-COMPLETION-SYNTH-v1
  source_mode: SYNTHETIC_ONLY
  output_type: QUARTERLY_COMPLETION_COUNT
  authorized_tenants: [SYNTH-TENANT-A]
  allowed_output_fields:
    - reporting_quarter
    - course_group
    - completed_learner_count
  forbidden_fields:
    - learnerRef
    - email
    - guardianPhone
    - score
    - supportNote
  purpose_ref: SYNTH-QUALITY-REPORT
  recipient_ref: SYNTH-QUALITY-ANALYST
  privacy_rule_ref: SYNTH-DISCLOSURE-REVIEW-v1
  retention_rule_ref: SYNTH-REPORT-EXPIRY-v1
  unknown_field_policy: DENY
```

Một YAML là test contract, không là chứng minh controls. Actual Java/SQL/runner phải áp điều kiện từ authenticated policy, không tin request config từ untrusted caller.

### 36.4. Pipeline lab

```mermaid
flowchart TD
    SRC[("Synthetic source DB")]
    BAD["Legacy findAll → CSV all columns"]
    DET["Detect forbidden fields / wrong tenant"]
    FIX["Scoped SQL aggregate + fixed DTO"]
    AUTH["Verify role, purpose, tenant, recipient"]
    TMP[("Restricted staging artifact")]
    QA["Test actual CSV schema, privacy and utility"]
    GATE{"Approve release?"}
    PORTAL["Authorized download with expiry"]
    HOLD["Deny / restricted review"]
    LEDGER[("Safe export/retention ledger")]
    SRC --> BAD --> DET --> FIX --> AUTH --> TMP --> QA --> GATE
    GATE -->|"Yes"| PORTAL --> LEDGER
    GATE -->|"No or unknown"| HOLD
```

Trong hệ thống thực, authorization phải xảy ra **trước source query**, không chỉ sau phần FIX như sơ đồ tiến trình học tập. Sơ đồ cho thấy giai đoạn nhận diện lỗi và sửa; không là choreography chính xác cho production.

### 36.5. Các bước

1. Tạo synthetic source table và insert records hai tenants.
2. Viết một anti-pattern exporter mock có `findAll()` rồi serialize CSV.
3. Quan sát output chứa những columns không cần; không đưa CSV lên public drive.
4. Ghi approved output contract và data categories/source classification.
5. Viết SQL `COUNT(DISTINCT learner_ref)` theo quarter/course group.
6. Truyền tenant scope từ verified mock principal, không untrusted param.
7. Dùng explicit DTO và CSV header order đúng contract.
8. Test source thêm `guardianPhone2`; output không thay.
9. Test user tenant B cố lấy tenant A report; deny.
10. Test user không có export permission dù đọc được course details; deny.
11. Test course group nhỏ, mark disclosure review thay auto PUBLIC.
12. Compare expected aggregate counts từ protected synthetic source.
13. Tạo staging artifact với restrictive ACL trong mock storage.
14. Test wrong-role/anonymous không download artifact.
15. Mô phỏng file version v1/v2; inventory cả hai.
16. Inject synthetic canary vào error path; assert shared logs không chứa.
17. Mô phỏng CSV formula-start cell và format validation.
18. Simulate job failure trước publish, verify partial output restricted.
19. Thêm retention due và audit safe refs cho approved artifact.
20. Simulate delete 202; status vẫn ACKNOWLEDGED, không VERIFIED.
21. Verify correct artifact cannot be retrieved within observed scope.
22. Simulate vendor/offline copy unknown; report unknown not zero.
23. Positive test approved analyst gets usable report and correct counts.
24. Negative test raw profile export fails even with role admin when purpose mismatch.
25. Tổng hợp report có privacy/utility/coverage, source-to-copy lineage, owner, evidence và next actions.

### 36.6. Example evaluation

```yaml
mini_lab_result:
  lab_ref: EXPORT-LAB-SYNTH-017
  source_mode: SYNTHETIC_ONLY
  checks:
    legacy_find_all_overcollection: FINDING_CONFIRMED_IN_TEST
    explicit_column_contract: PASS
    tenant_and_action_scoping: PASS
    aggregate_correctness: PASS_IN_TESTED_SCOPE
    small_cell_disclosure: REVIEW_REQUIRED
    object_download_authorization: PASS
    synthetic_canary_absence_in_logs: PASS_IN_TESTED_SCOPE
    failure_partial_artifact_cleanup: PASS_IN_TESTED_SCOPE
    historical_file_versions: REVIEW_COMPLETE_IN_TEST
    vendor_offline_copy: UNKNOWN
  overall: PARTIAL_WITH_DOCUMENTED_UNCERTAINTY
```

Một lab PASS không chứng minh production exporter thực tế, legacy BI integrations, vendor backup hoặc data subject requests đã compliant. Ghi scope/coverage và verified controls khi triển khai thật.

### 36.7. Regression scenarios

Thử schema drift, new vendor, old approval expired, full-table SQL accidentally reintroduced, cross-tenant join, pagination enumeration, APM log leak, object version retention và new AI retrieval consumer. Mỗi case phải có outcome reason/safe evidence, không chỉ tổng “all green”.

### 36.8. Kết luận mini-lab

**Thành công không phải vì CSV nhẹ hơn, mà vì dữ liệu chỉ vượt trust boundary sau khi đã được chọn đúng, kiểm quyền, kiểm nội dung, hạn người nhận và có vòng đời.** Một exporter tối ưu memory nhưng còn full-table overcollection vẫn cần sửa.

## 37. Checklist rà soát exporter trước khi triển khai

### A. Business purpose và data minimization

- [ ] Có business question/purpose cụ thể, authorized requester và data owner.
- [ ] Có output data product, report grain và business definition (learner vs attempts).
- [ ] Kiểm có thể dùng aggregate/projection/view thay full table không.
- [ ] Đã xác minh row eligibility: tenant, course, period, retention/legal hold context.
- [ ] Approved fields được liệt kê explicit; không có `SELECT *` ngoài scope được đánh giá.
- [ ] Unknown/new source fields mặc định không tự thêm vào output.
- [ ] Raw email, guardian contact, grades, notes, credentials chỉ xuất khi purpose thật cần.
- [ ] Pseudonyms/hashes/rare QIs vẫn được xem xét linkability.
- [ ] Derived/aggregate output có disclosure/small-cell và utility review phù hợp.
- [ ] Full raw backup/migration exports nếu có cần được tách thành workflow/phê duyệt riêng.

### B. Authorization và trusted scopes

- [ ] Server xác minh role, action EXPORT, purpose và data owner decision.
- [ ] Tenant/course/subject relationships được derive từ trusted principal.
- [ ] Client-supplied `tenantId`, `classification`, `isApproved` không tự có authority.
- [ ] Có rights khác nhau cho read, export, share và public publish.
- [ ] DB role hạn quyền tới view/columns/rows cần thiết khi khả thi.
- [ ] Test RLS/view/connection pooling với effective runtime roles nếu sử dụng.
- [ ] Wrong tenant/instructor/course/subject requests bị deny.
- [ ] Admin/break-glass export có authorization, justification, scope, TTL và audit.
- [ ] Stale approval/policy cache được revalidated trước query và publish.
- [ ] Positive tests vẫn cho phép approved report/detail flows đúng business purpose.

### C. SQL/Java/format correctness

- [ ] SQL dùng explicit field projection, lọc scope, không materialize unnecessary columns.
- [ ] JOIN có tenant relationship và cardinality assumptions được kiểm.
- [ ] Counts/aggregates dùng correct grain, dedup, NULL và period semantics.
- [ ] DTO output độc lập ORM entity và actual serialized bytes được test.
- [ ] Streaming/pagination xử lý memory/backpressure nhưng không thay scope gate.
- [ ] Stable ordering, snapshot cutoff và retry consistency được định nghĩa.
- [ ] CSV headers và cell escaping đúng; formula injection được kiểm khi cần.
- [ ] XLSX hidden sheets/comments, PDF text layers, Parquet schema/metadata được kiểm.
- [ ] JSON nested properties/extra metadata không mang PII ngoài hợp đồng.
- [ ] Job partial failure không public artifact và cleanup có manifest/evidence.

### D. Recipient, storage và copy lifecycle

- [ ] RecipientRef, purpose, destination, region và contract được phê duyệt.
- [ ] Object storage IAM/ACL/block-public, encryption/key management phù hợp.
- [ ] Signed URLs có scope/expiry, không log hoặc đưa vào public telemetry.
- [ ] Shared drive/email forwarding/offline copy risks đã được review.
- [ ] ExportRef và exact artifact/version được ghi vào protected ledger.
- [ ] Có source-to-output lineage và danh sách current/noncurrent versions.
- [ ] Retention policyRef resolve thành expiry/review/hold/disposition action.
- [ ] Vendor logs/backups/subprocessors có assurance và owner, không false zero.
- [ ] Deletion stages tách REQUESTED/ACKNOWLEDGED/VERIFIED/UNKNOWN.
- [ ] Restore/replay không tự resurrect đã xóa mà thiếu ledger reconciliation.

### E. Logs, CI và monitoring

- [ ] Logs/error responses/ORM SQL bind/HTTP bodies không in raw sensitive fields.
- [ ] Metrics labels chỉ low-cardinality categories; không email/learner IDs/paths.
- [ ] CI synthetic canaries/test fixtures không dùng production PII.
- [ ] Source schema changes trigger field contract/privacy review.
- [ ] No unapproved bulk export paths ở API/BI/admin DB direct access.
- [ ] DLP detector/format scanning có coverage/freshness/limitations.
- [ ] Scanner permission denied => UNKNOWN/STALE, không default PASS.
- [ ] Metrics tách created, active, overdue và verified exports.
- [ ] Audit trail ghi actor/action/fields/tenant scope/purpose/recipient/expiry, không row values.
- [ ] Incident playbook cho accidental public/third-party full export và secret leakage.

### F. Governance, exception và handoff

- [ ] Policy classification/category/retention owners được chỉ định và versioned.
- [ ] High-risk export có delegated approval và segregation of duties khi cần.
- [ ] Exception temporary có scope, reason, compensating controls và expiry/review.
- [ ] Legal hold/contract data subject rights được review theo applicable context.
- [ ] Exporter docs nói rõ allowed use và không gợi ý bypass bằng full dump.
- [ ] CI/security/product owners hiểu positive và negative acceptance tests.
- [ ] Data subjects/venders không bị gửi raw PII trong QA/audit evidence không cần.
- [ ] Migration/backup privileged rights được thu hồi đúng lifecycle.
- [ ] Có owner/due date cho UNKNOWN copies và policy-drift findings.
- [ ] Go-live chỉ khi actual outputs, recipients, permissions và expiry có bằng chứng trong scope.

## 38. Lộ trình chuyển đổi từ full-table export sang governed export

### 38.1. Giai đoạn nhận diện

Liệt kê scripts/jobs/endpoints chứa `SELECT *`, `findAll()`, unrestricted BI download, raw table `COPY` hoặc vendor ETL export. Không coi query pattern là confirmed violation; phân loại theo actual purpose, data category, access scope, recipient và copies.

**Deliverable:** Inventory prioritized với owner, source, field categories, volume, recipient, purpose, retention/unknown.

### 38.2. Giai đoạn ưu tiên

Ưu tiên full export chứa authentication secret, contact, grade, support notes, wrong-tenant reachability, public downloads hoặc vendor transfers. Một DR full backup có strict controls có thể ít khẩn cấp hơn một nhỏ CSV public; không chỉ sort theo file size.

**Deliverable:** Risk-ranked backlog, containment actions, legitimate-workflow exceptions và owners.

### 38.3. Giai đoạn data contract

Với từng exporter, viết business output contract: fields/rows/grain/purpose/recipients/retention/classification. Phân biệt analytical aggregates, course-scoped detail, subject access và DR backup; không dùng một generic endpoint cho mọi mục đích.

**Deliverable:** Versioned approval records, query/DTO specs, policy and test matrices.

### 38.4. Giai đoạn refactor

Thay `findAll()` và entity serialization bằng query projection/DTO/aggregate, restrict DB roles/tenant relationships, implement asynchronous protected staging/release gates, authorized destination và per-artifact expiry. Cân nhắc streaming/backpressure after scope controls.

**Deliverable:** Working exporter + resource limits + provenance/transfer ledger.

### 38.5. Giai đoạn kiểm thử

Chạy synthetic negative tests cho wrong tenant, new field, credentials, PII in logs, nested metadata, file versions, unapproved recipient; positive tests cho aggregate/detail/backup đúng scope. Kiểm actual output bytes và runtime ACL, không dừng ở unit tests.

**Deliverable:** Evidence có source/policy/schema versions, privacy+utility/role outcomes, limitations và owner review.

### 38.6. Giai đoạn dọn legacy

Ngừng tạo full dumps qua old scripts/jobs, revoke unused roles, inventory historical exports/current/noncurrent object versions/email/BI/CI/vendors. Dùng authorized disposition theo retention/hold/DR và ghi postcondition; không xóa mù quáng backup hợp lệ.

**Deliverable:** Legacy shutdown checklist với per-copy verified/assured/unknown status.

### 38.7. Giai đoạn giám sát

Monitor schema drift, field allowlist failures, unapproved export attempts, active/overdue artifacts, scan coverage, source-to-recipient lineage và policy exceptions. Review khi purpose/vendor/new fields/AI use thay đổi.

**Deliverable:** Dashboard các controls hiệu quả và gaps, không chỉ số lượng tags.

### 38.8. Đo tác động

Đánh giá giảm số sensitive fields/subjects transferred, recipient sprawl, historical copies không owner và privacy leakage findings; song song verify report accuracy/performance và users vẫn hoàn thành legitimate workflows. Không tuyên bố full compliance chỉ vì traffic bytes giảm.

## 39. Quy tắc quyết định: lúc nào nên aggregate, project, export detail hoặc backup?

### 39.1. Nhánh lựa chọn

```mermaid
flowchart TD
    PURPOSE["What is the approved business purpose?"]
    AGG{"Need only cohort statistics?"}
    DETAIL{"Need specific subject-level records?"}
    DR{"Need full-fidelity recovery/migration?"}
    A["Server-side aggregate with disclosure review"]
    B["Scoped row + column projection with authz"]
    C["Controlled backup/migration process with DR plan"]
    D["Deny/review necessity and alternative"]
    G["Recipient, destination, retention and evidence gates"]
    PURPOSE --> AGG
    AGG -->|"Yes"| A --> G
    AGG -->|"No"| DETAIL
    DETAIL -->|"Yes"| B --> G
    DETAIL -->|"No"| DR
    DR -->|"Yes"| C --> G
    DR -->|"No"| D
```

Trong thực tế, một purpose có thể có nhiều output artifacts và các nhánh review bổ sung (legal hold, AI, consent/contract). Sơ đồ là decision aid, không thay policy engine.

### 39.2. Chọn aggregate

Nếu câu hỏi chỉ là counts/trends/tỷ lệ theo nhóm, tính trong trusted compute rồi xuất approved summarized values; kiểm small cohorts, repeated filters/differencing, statistical definitions và bias/utility.

### 39.3. Chọn scoped detail

Nếu course instructor cần chấm cụ thể, chỉ select learners/course của instructor và fields cần cho grading. Đòi verified relationships, proper time/status constraints, authorized recipient và audit.

### 39.4. Chọn backup/migration

Nếu cần full fidelity cho DR/cutover, dùng dedicated high-control job, identities, encryption/IAM, snapshot consistency, rollback/retention, copy inventory/cleanup và recovery tests. Không mượn job đó để phục vụ marketing hay AI training.

### 39.5. Khi “need everything” mơ hồ

Nếu stakeholder không nêu được field nào được dùng để làm gì, đề nghị prototype với synthetic/minimal data và so utility. Không chấp nhận full table vì “phòng khi dùng tới”, nhưng cũng không phá business critical workflow chưa hiểu dependencies.

### 39.6. Khi source không hỗ trợ field projection

Một legacy vendor chỉ hỗ trợ full table dump: đánh giá architectural alternative, restricted enclave transform, prevent external egress until projected, short-lived controlled staging và exception approval. **Raw copy trong enclave vẫn là sensitive copy**, phải có cleanup/retention evidence.

### 39.7. Khi policy hoặc detector không sẵn

Không silent ALLOW high-risk export. Return DENY/REVIEW_REQUIRED, record safe reason, assign owner và approved continuity path khi required, với scope/expiry. Không dùng client `force=true` để bypass.

### 39.8. Điều kiện cho một quyết định đáng tin

Answer được: purpose, exact data, authorized subjects, recipient, boundaries, risks, known/unseen copies, lifecycle và evidence. “Query chạy thành công” chỉ chứng minh execution, không phải lawful/secure/necessary data export.

## 40. Tổng kết

### 40.1. Vấn đề không chỉ là viết SQL không tối ưu

`SELECT *`, generic ORM `findAll()` và unbounded extract là anti-pattern khi chúng vượt quá mục đích nghiệp vụ. Hành động tạo CSV/JSON/Parquet/PDF/AI index biến data đang được bảo vệ trong DB thành nhiều copies với permissions, retention và recipients khác nhau.

### 40.2. Hướng sửa cốt lõi

**Định nghĩa output trước, truy vấn sau.** Tạo data product với purpose, field allowlist, trusted row/tenant scope, aggregation grain, actor/action, recipient/destination và expiry; dùng DB-side projection/aggregation thay thao tác dump raw rồi xóa bớt.

### 40.3. Đừng trộn tối thiểu hóa với khả dụng

Full-fidelity backups/migrations có thể cần, nhưng phải trong boundary và lifecycle chuyên biệt; không được dùng report exporter thay backup, hoặc lấy backup làm BI source. Row-level detail cho người có quyền và đúng purpose vẫn là workflow hợp lệ.

### 40.4. Tính đúng số liệu vẫn bắt buộc

Một report thiếu PII nhưng đếm attempts thành learners, sai tenant, mất events do pagination hoặc suppress nhóm quan trọng không theo policy vẫn là sai. Privacy, utility, integrity, authorization và performance là các cổng kiểm khác nhau.

### 40.5. Dữ liệu ra ngoài phải có vòng đời

Một export cần inventory/copyRef, source/version, recipient, owner, access audit, classification, policyRef, retention/hold/expiry và disposition stages. Link hết hạn hoặc current file xóa không chứng minh mọi historical/offline/vendor copies đã bị purge.

### 40.6. Quản trị hoạt động cần tests và monitoring

Kiểm actual SQL/DTO/CSV/hidden data, wrong tenant/role, new fields, raw logs, CI artifacts, vendor transfer, object ACL và deletion semantics. Report coverage/unknowns thật, không suy “0 findings” khi scanner không chạy.

### 40.7. Chuỗi thực hành trong module

Đối với `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, workflow là **kiểm kê và phân loại → purpose/necessity → field+row minimization → authorization đúng actor/tenant/recipient → export contract/schema projection/aggregation → privacy+utility+integrity testing → secure release → retention, deletion và backup/vendor copy evidence → monitoring/incident/review**. Đây là cách thay anti-pattern bằng kiểm soát có thể kiểm chứng trong toàn vòng đời dữ liệu.

### 40.8. Ghi nhớ và tài liệu tham khảo định hướng

Ba điều người học cần nhớ:

1. **Có quyền SELECT không có nghĩa được xuất hoặc chia sẻ toàn bảng.** Quyền truy xuất, purpose và recipient phải được đánh giá riêng.
2. **Giảm cột/hàng tại nguồn, không chỉ trong file cuối.** Raw copies ở staging/logs/vendors tồn tại từ trước khi postprocessing và vẫn cần xử lý.
3. **Được phép export phải có hậu điều kiện kiểm tra.** Artifact thực tế đúng contract, đúng quyền, không lộ trong errors/logs, có expiry/copy ledger, và các giới hạn visibility được báo trung thực.

**Tài liệu tham khảo định hướng:** NIST Privacy Framework và information security practices; OWASP API Security, Authorization, Sensitive Data Exposure, Logging và Injection guidance; PostgreSQL query planning/RLS/views/COPY documentation; Spring Data JPA/Spring Security/Jackson/JDBC streaming/JUnit documentation; cloud object storage IAM/versioning/lifecycle guidance; DLP, data minimization, retention và de-identification practices; vendor-specific data processing agreements, storage retention và AI handling terms. Các SQL, Java, YAML, JSON, PromQL, Mermaid, IDs và case studies trong bài **chỉ minh họa cho học tập**, không phải code production hoàn chỉnh, policy đã được phê duyệt, chứng nhận anonymous/compliance hay tư vấn pháp lý. Khi áp dụng phải xác minh version, tool behavior, business purpose, quyền, hợp đồng, data categories, output thực và bằng chứng kiểm soát.
