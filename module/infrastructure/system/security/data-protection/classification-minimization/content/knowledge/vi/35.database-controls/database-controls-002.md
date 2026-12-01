# Column classification

## 1. Tình huống mở đầu: cột `email` được đánh dấu nhạy cảm nhưng vẫn bị xuất

Một nền tảng học tập có bảng PostgreSQL `learner_profile` với `learner_id`, `full_name`, `email`, `birth_date`, `learning_region`, `status` và `created_at`. Bảng `assessment_result` chứa `learner_id`, `course_id`, `score`, `attempt_no` và `grader_comment`. Đội dữ liệu đánh dấu `email` và `birth_date` là PII trong một spreadsheet; sau đó tạo một view cho đối tác để báo cáo tỷ lệ hoàn thành khóa học.

Vấn đề xảy ra khi:

- View sử dụng `SELECT p.*`, do đó trả cả `email` dù đối tác chỉ cần số liệu theo nhóm.
- `grader_comment` chứa tên riêng, thông tin sức khỏe và hoàn cảnh gia đình nhưng chưa được phân loại vì tên cột không có chữ “PII”.
- Bản copy trong warehouse đổi tên `email` thành `contact_key`, làm quy tắc dựa trên tên cột không phát hiện.
- Một cột `email_hash` tưởng là vô danh lại cho phép nối records giữa hai lần export.
- Logs của query chẩn đoán ghi literal và parameters chứa thông tin người học.
- Khi thêm cột `identity_document_ref`, migration không cập nhật catalog và API trả trường mới qua entity serialization.

Điểm sai không phải thiếu một spreadsheet. **Chưa có cơ chế liên kết giữa classification theo cột, chính sách xử lý theo mục đích, các đường truy cập thực tế và vòng đời dữ liệu.**

**Column classification** là quá trình nhận diện, gắn nhãn và quản trị đặc tính nhạy cảm/được phép sử dụng của từng cột hoặc trường dữ liệu trong database, qua schema versions và các bản dẫn xuất. Nhãn phải hỗ trợ kiểm soát: ai có thể đọc/xuất, trong ngữ cảnh và mục đích nào; cần masking, tối thiểu hóa, giữ/xóa hoặc giám sát thế nào. Column classification **không đồng nghĩa** database tự bảo vệ giá trị ngay khi ghi metadata.

Bài thuộc chương **Database**, phục vụ module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Module hướng tới thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn đến kiểm soát mục đích, chia sẻ, masking, hạn chế thu thập, retention, xóa và bảo vệ logs, bản sao, dữ liệu thử trong toàn vòng đời. Vì vậy, trọng tâm của bài là **gắn classification vào vận hành database và các consumers**, không chỉ liệt kê các mức nhãn.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định phạm vi phân loại ở **database/schema/table/column/JSON path/view/derived field** và quan hệ với phân loại ở row, record, asset.
2. Phân biệt direct identifiers, quasi-identifiers, sensitive attributes, secrets, business-confidential và public metadata.
3. Thiết kế taxonomy classification, purpose tags, data owner, policy version, retention và allowed-use metadata.
4. Kết hợp **automated discovery với domain/manual review**, xử lý false positives, false negatives và metadata chưa xác định.
5. Xây data catalog gắn schema identity và lineage; đánh giá propagation sang views, SQL transformations, warehouses, logs và AI features.
6. Hiểu rõ hạn chế của `information_schema`, `pg_catalog`, `COMMENT ON COLUMN`, PostgreSQL roles/GRANT, Row-Level Security và views.
7. Thiết kế query projection, role-specific DTO, masking/tokenization, least privilege, authorization theo tenant/purpose và policy enforcement.
8. Viết ví dụ SQL, YAML, Java/Spring Boot, migration checks, CI guardrails và verification queries.
9. Kiểm soát thay đổi schema, rename/drop/add column, data retention/deletion, backups và môi trường thử.
10. Đánh giá case studies, lập kiểm thử tích cực/tiêu cực, vận hành incident response và triển khai checklist.

## 2. Phân biệt column classification với các lớp bảo vệ khác

### 2.1. Classification là quyết định về tính chất dữ liệu

| Thuật ngữ | Trả lời câu hỏi | Không tự thực hiện |
| --- | --- | --- |
| **Column classification** | Trường này chứa hoặc có thể suy ra loại thông tin gì, nhạy cảm đến đâu? | Không tự hạn quyền đọc |
| **Data inventory** | Dữ liệu ở đâu, ai sở hữu, đi qua hệ thống nào? | Không tự kiểm chứng giá trị từng record |
| **Purpose mapping** | Xử lý trường vì mục đích gì? | Không tự kiểm tra quyền user |
| **Authorization** | Actor được phép thao tác trường/tài sản này trong scope nào? | Không tự làm dữ liệu vô danh |
| **Masking/redaction** | Trả hoặc lưu bao nhiêu chi tiết cho consumer? | Không đồng nghĩa xóa bản gốc |
| **Encryption** | Bảo vệ bytes khỏi actor không có khóa? | Không đổi dữ liệu thành không nhạy cảm |
| **Retention/deletion** | Giữ hoặc loại bỏ bản gốc và bản sao bao lâu? | Không tự xác định ai đang đọc |
| **Audit/DLP** | Phát hiện, ghi lại hoặc chặn sử dụng/chia sẻ không phù hợp? | Không bảo đảm mọi truy vấn đều an toàn |

Một cột có nhãn `RESTRICTED` nhưng service account vẫn có `SELECT` toàn bảng là **metadata chưa được thực thi thành kiểm soát**. Ngược lại, một database view đã bỏ cột email nhưng cột mới `free_text` không được phân loại có thể vẫn gây rò.

### 2.2. Mức độ hạt

```mermaid
flowchart TD
    D["Database / data product"]
    S["Schema"]
    T["Table / view"]
    C["Column / computed field"]
    P["Nested path / JSON key"]
    R["Row / subject instance"]
    V["Cell value / content"]
    D --> S --> T --> C --> P
    T --> R --> V
    C --> V
```

Column-level và row-level là hai chiều khác nhau: `assessment_score` có thể là CONFIDENTIAL cho mọi hàng, nhưng một giảng viên chỉ được đọc những hàng thuộc khóa được phân công. **Column label không thay row-level authorization**, và RLS không thay column-level field minimization.

### 2.3. Nhãn phụ thuộc ngữ cảnh

`course_id` thường không phải direct identifier, nhưng một khóa dành cho một học viên duy nhất, ghép với ngày chứng chỉ, có thể trở thành quasi-identifier mạnh. `created_at` tưởng là thông tin kỹ thuật nhưng có thể mô tả hành vi, lịch sử đăng nhập hoặc hồ sơ điều tra. Vì vậy phân loại cần:

- Đánh giá nghĩa nghiệp vụ, nguồn, phạm vi và recipients.
- Xem tổ hợp cột, không chỉ từng tên.
- Xem giá trị thực và những định danh gián tiếp.
- Bảo tồn metadata về **uncertainty/unknown**.

### 2.4. Label sensitivity khác với allowed purpose

Một cột `learner_email` có thể nhãn `CONFIDENTIAL`, purpose chính `ACCOUNT_NOTIFICATION`; điều đó **không cho phép** dùng email cho quảng cáo, đào tạo AI hoặc xuất cho đối tác chỉ vì cùng mức nhãn. Nên mô hình hóa:

```text
sensitivity + data category + purpose + actor + resource scope
+ operation + audience + retention/hold + policy version
    -> decision
```

### 2.5. Tư duy không gộp “cột không chứa PII” với “cột an toàn để public”

Một cột giá sản phẩm, lợi nhuận, secret rotation timestamp hay risk score có thể không chứa direct personal identifier nhưng vẫn INTERNAL/CONFIDENTIAL/RESTRICTED. Classification nên bao phủ cả **business confidentiality, security secrets, provenance và inferred attributes**.

### 2.6. Metadata phải được quản trị

Một comment `PII` có thể lỗi thời. Mỗi quyết định cần owner, version, reviewer, effective time, evidence và rule. Nhãn không có người chịu trách nhiệm và không có kiểm soát drift sẽ dần trở thành trang trí.

## 3. Các loại dữ liệu cần xét khi phân loại theo cột

### 3.1. Bảng ví dụ cho learning platform

| Table.column | Vai trò | Định hướng phân loại | Tại sao |
| --- | --- | --- | --- |
| `learner_profile.full_name` | Direct identifier | CONFIDENTIAL/PII | Nhận diện cá nhân |
| `learner_profile.email` | Direct identifier | CONFIDENTIAL/PII_CONTACT | Contact và linkable |
| `learner_profile.birth_date` | Quasi/direct theo ngữ cảnh | CONFIDENTIAL/DEMOGRAPHIC | Có thể nhận diện qua tổ hợp |
| `learner_profile.region` | Quasi-identifier | INTERNAL hoặc CONFIDENTIAL tùy độ hạt | Vùng nhỏ dễ tái nhận diện |
| `learner_profile.learner_ref` | Stable reference | CONFIDENTIAL/LINKABLE_ID | Internal ID vẫn liên kết người |
| `assessment_result.score` | Academic outcome | CONFIDENTIAL/ACADEMIC | Có tác động cá nhân |
| `assessment_result.grader_comment` | Free text hỗn hợp | RESTRICTED/UNSTRUCTURED_PENDING_REVIEW | Có thể chứa PII rất nhạy |
| `verification_document.object_ref` | Tài liệu định danh | RESTRICTED/IDENTITY_ASSET_REF | Reference có thể mở nội dung nhạy cảm |
| `auth_session.refresh_token` | Credential | RESTRICTED/SECRET | Không được log/export |
| `support_ticket.description` | Text/complaint | RESTRICTED/CASE_CONTENT | Có thể chứa chi tiết cá nhân |
| `course_catalog.public_title` | Nội dung công khai đã duyệt | PUBLIC_APPROVED | Không tự public mọi metadata của bảng |
| `reporting.aggregate_count` | Statistical output | REVIEW_REQUIRED | Nhóm nhỏ có thể tiết lộ |
| `model_features.dropout_risk` | Derived prediction | CONFIDENTIAL/INFERRED_ATTRIBUTE | Không cần email vẫn nhạy |

Các nhãn ở đây là **ví dụ minh họa**; không phải một hệ thống mức nhạy cảm áp dụng pháp lý cho mọi tổ chức. Xây chính sách theo data owner, domain, mục đích, quy định và threat model.

### 3.2. Direct identifiers

Tên, email, số điện thoại, mã định danh công dân, tài khoản cá nhân, ảnh giấy tờ, một số định danh thiết bị và raw biometric identifiers có thể xác định/định vị chủ thể. Kỹ thuật:

- Không đưa vào projection khi purpose không cần.
- Hạn rights với field-level policies.
- Mã hóa/che/giảm chi tiết khi phù hợp.
- Không ghi vào query logs/traces.
- Không copy vào BI/test/LLM prompts trừ khi được duyệt.

### 3.3. Quasi-identifiers

Ngày sinh, khu vực, thời gian học, khóa hiếm, vị trí, thói quen truy cập, tổ hợp trạng thái đều có thể đóng góp vào nhận diện. Một cột `last_activity_at` có thể nhìn vô hại riêng lẻ nhưng kết hợp hàng loạt logins tạo dấu vân tay hành vi. Cần đánh giá **độ hạt và khả năng liên kết**.

### 3.4. Sensitive attributes

Điểm thi, đánh giá kỷ luật, lý do nghỉ học, thông tin y tế/hỗ trợ, predictions và incident notes có thể gây tác động nếu lộ. Không gắn nhãn thấp chỉ vì không chứa tên; khi join với `learner_ref` chúng có thể lập tức gắn người.

### 3.5. Secrets và auth material

Password hashes, refresh tokens, recovery codes, API keys, private keys và signing secrets phải được đối xử theo chuyên mục secrets. **Không** coi hash mật khẩu là thông tin “đã anonymous”; password hashes vẫn nhạy cảm cao và có nguy cơ bị crack. Mặc định tránh cho các trường này vào analytics hoặc log.

### 3.6. Free text và semi-structured columns

`TEXT`, `JSONB`, XML, comments, metadata, exception payloads, event bodies là những nơi dữ liệu nhạy có thể ẩn trong schema tổng quát. Một trường `metadata` không nên mặc định PUBLIC. Có thể cần path-level schemas hoặc conservatively classify cả cột theo mức cao nhất có thể chứa.

### 3.7. Derived/computed columns

`email_sha256`, `profile_embedding`, `age_band`, `risk_score`, `masked_phone` có thể vẫn linkable hoặc sensitive. Classification phải xét **semantics của biến đổi, khả năng phục hồi, mapping keys, đầu vào và người nhận**, không đơn giản “hàm băm = public”.

### 3.8. Business-confidential không phải PII

`discount_strategy`, `partner_contract_rate` hay `internal_fraud_threshold` có thể là CONFIDENTIAL dù không liên quan cá nhân. Tránh một classifier chỉ tìm email/phone rồi hạ toàn bộ columns còn lại thành PUBLIC.

## 4. Thiết kế taxonomy và quy tắc phân loại

### 4.1. Phân loại theo hai chiều

Nên tách:

- **Sensitivity level:** PUBLIC_APPROVED, INTERNAL, CONFIDENTIAL, RESTRICTED, UNKNOWN.
- **Data category tags:** PII_DIRECT, PII_QUASI, ACADEMIC_RECORD, AUTH_SECRET, SUPPORT_TEXT, FINANCIAL, MODEL_INFERENCE, BUSINESS_CONFIDENTIAL, RETENTION_CONTROLLED, v.v.

Một cột có thể có nhiều category tags; sensitivity phản ánh nhu cầu bảo vệ tổng thể. Cột có category `PII_QUASI` có thể ở mức CONFIDENTIAL trong một dataset nhưng rất rủi ro khi combined release.

### 4.2. Quy tắc mức ví dụ

| Mức | Ý nghĩa khái quát | Quyền điển hình |
| --- | --- | --- |
| PUBLIC_APPROVED | Đã được owner/policy duyệt công bố đúng phiên bản | Public read cho approved artifact |
| INTERNAL | Thông tin vận hành không cho public mặc định | Internal scoped users |
| CONFIDENTIAL | Dữ liệu cá nhân hoặc kinh doanh có nguy cơ tác động | Need-to-know, purpose-bound, restricted exports |
| RESTRICTED | Secrets/identity docs/nhóm dữ liệu rất nhạy, tác động lớn | Strict service identity, additional approval, no routine export |
| UNKNOWN | Chưa đủ thông tin về nội dung/quyền | Conservative handling, REVIEW_REQUIRED |

Không mặc định mọi cơ sở pháp lý dùng cùng tên/định nghĩa. Policy của tổ chức phải rõ rules cho từng mức, và `PUBLIC_APPROVED` nên gắn với **data product/version/audience**, không dùng để tự mở toàn bảng.

### 4.3. Phân loại không đơn điệu theo “cứ hash là hạ”

Một transformation có thể giảm rủi ro; nhưng không có phép suy luận tự động `RESTRICTED → PUBLIC` chỉ vì tên cột đổi hoặc được apply SQL function. Rules nên giữ conservative inheritance đến khi được **privacy + purpose + recipient review** và có evidence.

### 4.4. Unknown bảo vệ được hoạt động review

Đặt `UNKNOWN` không có nghĩa mọi thứ phải ngừng vĩnh viễn. Có workflow owner, triage, deadline, tạm hạn access/export, scanner/human review và reclassification. Không dùng `NULL` classification để suy `PUBLIC` trong policy engine.

### 4.5. Classification reason

Một quyết định nên ghi lý do dạng code:

```yaml
classification_decision:
  asset_ref: learning-db.learner_profile.email
  schema_version_ref: db-schema-v12
  classification: CONFIDENTIAL
  categories:
    - PII_DIRECT
    - CONTACT
  purpose_refs:
    - ACCOUNT_NOTIFICATIONS
  reason_codes:
    - DIRECT_PERSON_IDENTIFIER
    - SOURCE_DOMAIN_VERIFIED
  owner_ref: learner-data-owner
  review_state: APPROVED
  policy_version_ref: column-classification-v3
```

YAML là ví dụ data catalog, không phải cấu hình PostgreSQL tự chạy. Tên `learning-db.learner_profile.email` chỉ là locator minh họa; production nên có **stable identity** và resolution khi schema rename.

### 4.6. Default deny hay fail-safe trong context

Với export/anonymous share, cột UNKNOWN thường phải chặn hoặc require review. Với các hệ thống transaction phục vụ người học, policy có thể cho các thao tác nội bộ đúng thẩm quyền nhưng hạn public egress. Thiết kế failure policy theo rủi ro và service continuity, không âm thầm cho unknown field ra ngoài.

### 4.7. Classification và legal basis

Nhãn `CONFIDENTIAL` không tự chứng minh legal basis, privacy notice, data retention hay consent. Chúng phải là metadata/quyết định được quản trị riêng. Một actor có quyền xem cột cũng chưa tự được phép dùng cho mọi mục đích.

### 4.8. Ưu tiên và conflict resolution

Nếu scanner đánh dấu INTERNAL nhưng owner xác định có PII_RESTRICTED, không được để scanner ghi đè đơn giản. Mô hình conflict cần priority/owner/reviewer và evidence. Trong thời gian chưa giải quyết, xử lý theo bảo vệ thận trọng và trạng thái REVIEW_REQUIRED.

## 5. Tiền đề: database inventory và phạm vi

### 5.1. Inventory không chỉ tables

Lập danh sách:

- Primary relational database, schemas, tables, partitions, views, materialized views.
- Generated columns, computed projections, stored procedures/functions.
- JSONB/XML paths, arrays, blobs/object references, full-text indexes.
- Read replicas, CDC topics, warehouse copies, BI semantic models.
- Database logs, snapshots, backups, test clones, data exports.
- ORM entity fields và DTO/API response paths.
- Feature store, vector index, AI datasets dùng data từ DB.

Column classification trên production table không tự truyền sang các copies. Cần **source-to-target lineage và inventory owner**.

### 5.2. Data asset keys

Một key theo `database.schema.table.column` dễ đọc nhưng dễ mất khi rename/move. Tốt hơn là có canonical assetRef/columnRef nội bộ, schema object identity/version và lịch sử mapping tên. Không dùng `ordinal_position` một mình làm ID bền vững qua migrations.

### 5.3. Scope nhân sự, service identities và environments

Một bảng có thể tồn tại ở prod, staging, dev, temporary restore. Classification nên đi với **content sensitivity** và environment/copy metadata: bản staging lấy production không tự trở thành synthetic hoặc INTERNAL chỉ vì chạy trên dev.

### 5.4. Những cột không nằm trong table schema thông thường

Query:

```sql
SELECT learner_ref,
       score / NULLIF(max_score, 0) AS normalized_score
FROM assessment_result;
```

`normalized_score` không là cột vật lý nhưng vẫn là per-person academic outcome. Không bỏ qua vì `information_schema.columns` không trả computed query alias; catalog cần data product lineage/output schema.

### 5.5. Tài sản bị ẩn bởi quyền

`information_schema` thường hiển thị đối tượng theo quyền actor truy vấn. Một scanner thiếu quyền có thể thấy ít columns và kết luận sai “inventory complete”. Inventory service cần quyền được duyệt đủ coverage, cùng evidence về connections/schemas scanned và những nơi **UNOBSERVABLE**, không tự cấp superuser cho mọi workload.

### 5.6. Database có thể chứa nhiều tenant

`tenant_id`/`tenant_ref` là context để kiểm soát dữ liệu; classification theo cột vẫn chưa giải quyết tenant isolation. Cần đánh giá read roles, DB grants, RLS hoặc application authorization độc lập, bao gồm cross-tenant tests.

### 5.7. Metadata drift

Một data catalog v12 có thể không biết migration v13 thêm `guardian_phone`. Cần phát hiện schema changes, compare inventory, yêu cầu label trước release và chỉ dấu coverage/unknown. Không dựa vào một cuộc inventory thủ công duy nhất.

## 6. Phân loại sơ bộ theo tên, kiểu và nội dung

### 6.1. Ba tín hiệu

| Tín hiệu | Ví dụ | Rủi ro kết luận |
| --- | --- | --- |
| Tên cột | `email`, `national_id`, `api_key` | `contact_hash` hoặc `payload` không rõ |
| Kiểu/schema | `DATE`, `TEXT`, `JSONB`, `BYTEA` | Kiểu không nói nghĩa nghiệp vụ |
| Value profiling | Email pattern, checksum, ID formats | False positives, rare identifiers, privacy exposure khi scan |

Tên/kiểu hỗ trợ discovery; **nội dung và domain review** quyết định classification có căn cứ. Không tự dùng regex phát hiện tất cả PII hoặc scanner confidence thành nhãn đã duyệt.

### 6.2. Profile theo mẫu phải được cấp quyền

Để phát hiện PII trong `support_notes`, scanner có thể cần đọc records. Cần:

- Owner phê duyệt purpose.
- Restricted execution boundary và scoped credentials.
- Không xuất raw matches ra logs/dashboard.
- Giới hạn sampling phù hợp, có thống kê coverage.
- Xử lý dữ liệu có định dạng không đọc được.
- Đánh giá ảnh hưởng hiệu năng/vận hành và retention của sample.

### 6.3. Sampling bias

Scan 1.000 rows đầu tiên có thể bỏ các hàng mới, tenant nhỏ hoặc các giá trị hiếm. Một kết quả “0 matches” chỉ có nghĩa detector không thấy trong phạm vi đã quét, không chứng minh cột clean. Cần ghi sampling strategy, detector limitations, false-negative risks.

### 6.4. Tránh lưu mẫu PII vào catalog

Catalog thường cần tags, metrics/counts, schema references và reviewer notes; **không cần lưu 100 raw sample emails**. Khi reviewer cần xem giá trị thật để phân loại, dùng short-lived protected workflow, audit người xem và không gửi qua email/chat không phù hợp.

### 6.5. Confidence khác authority

Một classifier có thể trả:

```json
{
  "columnRef": "COL-TEST-017",
  "suggestedCategories": ["PII_DIRECT", "CONTACT"],
  "confidence": 0.91,
  "scanCoverage": "SAMPLED",
  "reviewState": "PENDING_DATA_OWNER",
  "confirmedClassification": null
}
```

`confidence=0.91` là output của detector giả lập, không xác suất pháp lý rằng dữ liệu không nhạy 9%, và không cho phép publish tự động.

### 6.6. Manual review không phải tùy ý ghi đè

Reviewer cần business definition, actual data source, sample scope có quyền, intended purpose, release recipients, transformations, risk. Ghi lý do/owner/time/version và có escalation khi expert không thống nhất. Không cho label public chỉ vì bảng không có direct PII.

## 7. Thiết kế metadata catalog cho column classification

### 7.1. Catalog tối thiểu

Một record có thể gồm:

| Metadata | Vai trò |
| --- | --- |
| `columnRef` | Stable identity của field trong catalog |
| `locator` | Engine, connection, database, schema, relation, column/path |
| `schemaVersion` | Phiên bản schema mà review có hiệu lực |
| `type/nullable` | Kiểu và constraints để hiểu trường |
| `businessDescription` | Ý nghĩa và đơn vị dữ liệu |
| `classification` | Level sensitivity/UNKNOWN |
| `categoryTags` | PII, secret, academic, derived, business |
| `dataOwner/steward` | Người ra quyết định và vận hành |
| `purposeRefs` | Các mục đích sử dụng đã được xem xét |
| `allowedUsePolicyRef` | Ràng buộc authorization/export |
| `maskingPolicyRef` | Cách trình bày/biến đổi cho người được phép |
| `retentionPolicyRef` | Vòng đời/hold/exceptions |
| `lineageRefs` | Nguồn và các output field liên quan |
| `method/confidence/coverage` | Bằng chứng phân loại tự động/thủ công |
| `reviewState/approvedBy` | Authority, trạng thái và thời hạn review |
| `effectiveAt/nextReview` | Phạm vi thời gian của quyết định |

Không lưu full sample data hoặc passwords trong catalog để chứng minh metadata.

### 7.2. Bản YAML minh họa

```yaml
column_classification_record:
  column_ref: COL-LEARNER-EMAIL-001
  locator:
    engine: postgres
    database_ref: learning-primary
    schema: learning
    relation: learner_profile
    column: email
  schema_version_ref: db-schema-v17
  data_type: varchar
  classification: CONFIDENTIAL
  categories:
    - PII_DIRECT
    - CONTACT
  owner_ref: learner-data-owner
  steward_ref: learner-schema-steward
  permitted_purposes:
    - ACCOUNT_NOTIFICATION
  masking_policy_ref: email-masked-support-view-v2
  export_policy_ref: deny-raw-contact-to-partners
  retention_policy_ref: account-contact-retention-v3
  lineage_source_refs:
    - approved-registration-form
  review:
    state: APPROVED
    method: MANUAL_PLUS_RULE_SCAN
    evidence_ref: COL-REVIEW-TEST-017
    policy_version_ref: column-classification-v4
```

Đây là schema học tập, **không có tác dụng kỹ thuật nếu enforcement engines không sử dụng**. Cần ràng buộc asset identities, schema migration, authorized editors và valid policy refs.

### 7.3. Dữ liệu nested path

Một cột `profile_metadata JSONB` có thể chứa:

```json
{
  "notification": {
    "contactEmail": "synthetic@example.test"
  },
  "account": {
    "preferredTheme": "dark"
  },
  "verification": {
    "documentRef": "DOCUMENT-OPAQUE-TEST"
  }
}
```

Metadata có thể phân loại:

```yaml
nested_paths:
  - path: "$.notification.contactEmail"
    classification: CONFIDENTIAL
    categories: [PII_DIRECT]
  - path: "$.account.preferredTheme"
    classification: INTERNAL
  - path: "$.verification.documentRef"
    classification: RESTRICTED
    categories: [IDENTITY_ASSET_REFERENCE]
unknown_path_behavior: RESTRICTED_PENDING_REVIEW
whole_column_fallback_classification: RESTRICTED
```

Path notation ví dụ, không phải cú pháp bắt buộc của PostgreSQL JSON operators. Vì key mới có thể xuất hiện không nằm trong schema, enforce toàn cột ở mức conservative hoặc kiểm tra paths trước output; đừng cho JSON “unknown keys” ra ngoài.

### 7.4. Version và effective classification

Một file/bảng có thể được phê duyệt mức INTERNAL ở v2 nhưng schema v3 chứa `guardian_phone`. Phải ràng buộc classification với schema/data product version và cập nhật khi schema drift. Không tự tái sử dụng approval cũ cho cấu trúc mới.

### 7.5. Liên kết với data contracts

Catalog mô tả trường; contract mô tả trường nào **được phép xuất** cho API/report/partner. Cần mapping:

```text
source columnRef
   -> transformation + version
   -> output fieldRef
   -> output category/classification
   -> purpose/audience-specific field allowlist
   -> runtime enforcement and verification
```

### 7.6. Catalog là control-plane nhạy cảm

Tên tài sản, đường DB, categories, key references và mapping info có thể lộ cấu trúc hạ tầng hoặc danh mục dữ liệu nhạy cảm. Bảo vệ read/edit roles, audit changes, integrity/review, không public catalog đầy đủ.

### 7.7. Conflict và ngoại lệ

Khi automated scan = INTERNAL, human review = CONFIDENTIAL, cần record proposed/approved values và resolution, không âm thầm overwrite. Trường bị yêu cầu hạ nhãn phải có reason, owner, authority, expiry/re-review và hiệu lực trên source/output rõ ràng.

## 8. PostgreSQL: introspection và metadata thực tế

### 8.1. Xem cột có thể truy cập qua information_schema

```sql
SELECT
    table_schema,
    table_name,
    column_name,
    ordinal_position,
    data_type,
    is_nullable
FROM information_schema.columns
WHERE table_catalog = current_database()
  AND table_schema = 'learning'
ORDER BY table_schema, table_name, ordinal_position;
```

Query minh họa và cần quyền truy cập catalog tương ứng. `information_schema` là giao diện chuẩn hóa nhưng không hiển thị mọi PostgreSQL-specific metadata, đồng thời có thể **giới hạn theo quyền**. Không suy “không thấy cột” là “cột không tồn tại”.

### 8.2. PostgreSQL-specific catalog

```sql
SELECT
    n.nspname AS schema_name,
    c.relname AS relation_name,
    a.attname AS column_name,
    format_type(a.atttypid, a.atttypmod) AS pg_type,
    a.attnotnull AS is_not_null,
    pg_catalog.col_description(c.oid, a.attnum)
        AS column_comment,
    c.relkind AS relation_kind
FROM pg_catalog.pg_attribute AS a
JOIN pg_catalog.pg_class AS c
  ON c.oid = a.attrelid
JOIN pg_catalog.pg_namespace AS n
  ON n.oid = c.relnamespace
WHERE a.attnum > 0
  AND NOT a.attisdropped
  AND n.nspname = 'learning'
  AND c.relkind IN ('r', 'p', 'v', 'm', 'f')
ORDER BY n.nspname, c.relname, a.attnum;
```

`relkind` biểu thị loại relation, ví dụ ordinary table/partitioned table/view/materialized view/foreign table tùy phiên bản; đây là ví dụ introspection. **Đọc catalog không tương đương đọc content** và không tự phân loại nghĩa của cột.

### 8.3. Sử dụng SQL COMMENT như marker

```sql
COMMENT ON COLUMN learning.learner_profile.email
IS 'classification=CONFIDENTIAL; category=PII_DIRECT; catalogRef=COL-LEARNER-EMAIL-001';
```

Ưu điểm: metadata đi kèm schema dump/migration trong một số workflow và có thể dễ xem. Giới hạn quan trọng:

- PostgreSQL **không tự enforce SELECT masking/GRANT** theo chuỗi comment.
- Comment dễ stale hoặc bị thay bằng privileged schema owner.
- Không mô tả đầy đủ purpose, policy, nested JSON/derived output, approval history.
- Database catalog metadata có thể hiển thị rộng tùy quyền.
- Migration có thể drop/recreate column làm mất comment.

Nên dùng `COMMENT` như một **reference tới catalog/control-plane**, không phải policy source of truth duy nhất nếu hệ thống cần governance phức tạp.

### 8.4. Column privileges

```sql
-- Ví dụ tên roles/schemas giả định.
REVOKE SELECT ON TABLE learning.learner_profile
  FROM analytics_reader;

GRANT SELECT (learner_ref, status, created_at)
ON TABLE learning.learner_profile
TO analytics_reader;
```

PostgreSQL hỗ trợ column-level SELECT grants, nhưng cần kiểm tra **các quyền khác/role inheritance/ownership**: một table-level SELECT grant còn tồn tại có thể cho đọc nhiều hơn; role có thể thuộc các roles khác; superuser/table owner không bị giới hạn giống người dùng thường. Thiết kế quyền và test thực tế từ role đúng, không chỉ xem lệnh GRANT.

### 8.5. Kiểm tra quyền theo PostgreSQL function

```sql
SELECT
    has_table_privilege(
        'analytics_reader',
        'learning.learner_profile',
        'SELECT'
    ) AS table_select_priv,
    has_column_privilege(
        'analytics_reader',
        'learning.learner_profile',
        'email',
        'SELECT'
    ) AS email_select_priv,
    has_column_privilege(
        'analytics_reader',
        'learning.learner_profile',
        'status',
        'SELECT'
    ) AS status_select_priv;
```

`has_table_privilege` không thay `has_column_privilege`; kết quả trả theo role/database state hiện tại, không là chứng nhận toàn policy vì owner/security-definer/view paths hoặc service credentials khác còn tồn tại. Cần test trực tiếp truy vấn với login/SET ROLE hợp lệ.

### 8.6. information_schema.column_privileges

```sql
SELECT table_schema, table_name, column_name,
       grantee, privilege_type
FROM information_schema.column_privileges
WHERE table_schema = 'learning'
  AND table_name = 'learner_profile';
```

Kết quả bị ảnh hưởng quyền/visibility của caller, grant inheritance và database semantics. Không coi danh sách ngắn là toàn bộ privilege graph; check role memberships và object owners trong review.

### 8.7. PostgreSQL không có classification policy engine built-in theo comment

Đừng tin rằng:

```sql
COMMENT ON COLUMN learning.learner_profile.email
IS 'PII';
```

sẽ làm `SELECT email` trả masked value. Enforcement phải được thiết kế riêng qua privileges, views, application/policy layer, extensions hoặc security products được đánh giá. Không tự tuyên bố “PostgreSQL tự động data masking” nếu không có cơ chế cụ thể.

### 8.8. SQL identifiers và migration safety

DDL column/table names phải được xử lý như identifiers, không build từ user-supplied untrusted input. Catalog introspection/migration nên dùng expected schema names và parameterized values khi hỗ trợ. PostgreSQL `COMMENT` giữ string như metadata, không là engine policy parser; tránh mã hóa raw PII trong comment.

## 9. SQL comments, native tags và metadata sidecar

### 9.1. Ba chiến lược

| Chiến lược | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Column COMMENT | Gần schema, review cùng migration | Ít cấu trúc, dễ stale, không enforce |
| External catalog | Rich tags/ownership/lineage/review/retention | Phải đồng bộ với DB version |
| Sidecar classification table | Join với schema discovery và policy engine | Cần quyền chỉnh sửa, lifecycle, migration |

Không có lựa chọn nào tự bảo đảm security. Một thiết kế có thể dùng COMMENT làm pointer và external catalog là authority.

### 9.2. Sidecar SQL schema học tập

```sql
CREATE TABLE governance_column_classification (
    column_ref          VARCHAR(160) PRIMARY KEY,
    database_ref        VARCHAR(160) NOT NULL,
    schema_name         VARCHAR(160) NOT NULL,
    relation_name       VARCHAR(160) NOT NULL,
    column_name         VARCHAR(160) NOT NULL,
    schema_version_ref  VARCHAR(120) NOT NULL,
    classification      VARCHAR(40) NOT NULL,
    category_codes      TEXT[] NOT NULL,
    owner_ref           VARCHAR(160) NOT NULL,
    purpose_policy_ref  VARCHAR(160) NOT NULL,
    retention_policy_ref VARCHAR(160),
    review_state        VARCHAR(40) NOT NULL,
    decision_ref        VARCHAR(160),
    updated_at          TIMESTAMPTZ NOT NULL
);
```

Table chỉ là ví dụ. Trong thực tế cần:

- Unique constraint theo canonical locator + schema version.
- Check constraints/foreign keys với taxonomy và valid policy refs.
- Lưu decision history thay vì update-in-place không audit.
- Phân quyền writer/reviewer theo SoD và tenant.
- Ghi schema drift/rename/drop tombstones.
- Backup/restore/reconciliation cho catalog.

### 9.3. Sidecar metadata không tự là RLS

Một query metadata nói `email=RESTRICTED` nhưng database role vẫn có table-level `SELECT` thì có thể đọc full email. Enforcement cần được **suy ra, triển khai và kiểm chứng** với identity/DB roles/views/DTOs thực tế. Chỉ dashboard hiện badge đỏ không đủ.

### 9.4. Migration thêm cột

```sql
ALTER TABLE learning.learner_profile
ADD COLUMN guardian_phone VARCHAR(40);

COMMENT ON COLUMN learning.learner_profile.guardian_phone
IS 'classification=CONFIDENTIAL; category=PII_CONTACT; catalogRef=COL-GUARDIAN-PHONE-v1';
```

Mẫu minh họa thiếu governance review/approval. CI cần yêu cầu catalog record, purpose/retention decision và kiểm tra mọi API/entity projection, views, backfills, jobs. Đừng coi comment string là complete compliance.

### 9.5. Metadata policy drift

Có thể định kỳ đối chiếu:

```text
physicalColumnsFromTrustedDatabase
    minus approvedCatalogColumns
    -> UNCLASSIFIED_SCHEMA_DRIFT

approvedCatalogColumns
    minus physicalColumnsFromTrustedDatabase
    -> STALE_OR_RENAMED_RECORD
```

Mỗi diff cần resolver xử lý schema rename/view/generated fields/permissions; không auto xóa metadata có audit evidence chỉ vì một scan với quyền thiếu không nhìn thấy cột.

### 9.6. Audit thay classification

Mọi hạ nhãn, thêm purposes, đổi export policy, xóa record catalog cần actor, reason, reviewer, policy version, effective time và event outcome; không log raw column values. Nếu actor có thể đổi classification rồi tự xuất dữ liệu mà không review, metadata trở thành đường vòng qua chính sách.

## 10. JSONB, arrays và trường không có schema cố định

### 10.1. Rủi ro `metadata JSONB`

Ví dụ một cột:

```json
{
  "profile": {"email": "synthetic@example.test"},
  "customFields": {
    "learningPreference": "evening",
    "identityDocument": "opaque-object-ref"
  }
}
```

Chỉ phân loại `profile_metadata` = INTERNAL vì column name không có từ “email” là sai. Path-level classification giúp chính xác hơn nhưng phải biết **unexpected keys/schema drift**, free-text values và nested arrays.

### 10.2. PostgreSQL JSON projection

```sql
-- Ví dụ đọc một path; vẫn cần role/purpose authorization.
SELECT
    profile_metadata #>> '{customFields,learningPreference}'
        AS learning_preference
FROM learning.learner_profile
WHERE tenant_ref = :verified_tenant_ref;
```

Lệnh chỉ trả một path ở output; nhưng query thực thi vẫn tiếp cận container JSONB trong DB, và caller có quyền trực tiếp đọc raw column có thể trích path khác. Đánh giá DB privileges, views, row scope và engine behavior.

### 10.3. Deny unknown paths

Nếu ứng dụng chấp nhận arbitrary JSON keys, schema may grow without migrations. Chính sách có thể:

- Cho một số keys đã định nghĩa/allowlist.
- Phân loại whole column theo mức cao nhất có thể.
- Không echo raw JSON vào API response/logs.
- Dùng versioned JSON Schema và validation.
- Raise review event cho key mới.

Không gắn wildcard path `*` với PUBLIC mặc định rồi mong scanner phát hiện đủ.

### 10.4. Arrays và composite types

Một mảng `guardian_contacts[]` có thể mang nhiều phone/email, hoặc array `assessment_feedback[]` có free text. Khi classification theo column, nested contents cần cùng độ nghiêm ngặt; array length hoặc count cũng có thể tiết lộ quan hệ cá nhân.

### 10.5. JSON path classification không nhất thiết làm quyền DB theo path

PostgreSQL GRANT trên column chứ không phải tự GRANT riêng từng JSON key. Có thể xây role-specific view/projection hoặc application DTO trả một path, trong khi raw JSONB column vẫn restricted. Không quảng bá “DB có path label nên tự ngăn đọc path khác”.

### 10.6. Schema-on-read trong data lake

Warehouse JSON/Parquet readers có thể tạo columns từ dynamic keys. New keys xuất hiện không có catalog record: cần contract enforcement và schema evolution alerts. Raw archives cần nhãn dựa trên highest known possible sensitivity.

## 11. Dữ liệu dẫn xuất: inference, aggregation và lineage

### 11.1. Ví dụ derived columns

| Nguồn | Biến đổi | Output | Đánh giá |
| --- | --- | --- | --- |
| `email` | SHA-256 digest | `email_hash` | Vẫn linkable/dictionary-risk |
| `birth_date` | Extract year | `birth_year` | Quasi-identifier |
| `score` | Divide by max score | `normalized_score` | Academic outcome |
| `support_note` | Embedding model | `note_vector` | May retain linkability/sensitivity |
| `login_at` rows | Time gaps summary | `activity_pattern` | Behavioral fingerprint |
| `learner_ref` + `score` | Aggregate per cohort | `average_score` | Small-group disclosure risk |
| `token` + mapping vault | Scoped token | `pseudonym` | Protected mapping/linkage |
| `case_history` | ML classifier | `support_risk` | Derived sensitive prediction |

Không có quy tắc đơn giản output luôn bằng max(input labels) hay luôn giảm một mức. **Conservative inheritance** là điểm bắt đầu; nếu muốn hạ classification cần review biến đổi và bối cảnh công bố.

### 11.2. Tracking lineage graph

```mermaid
flowchart LR
    E["learner_profile.email (CONFIDENTIAL)"]
    N["support_ticket.note (RESTRICTED)"]
    S["assessment_result.score (CONFIDENTIAL)"]
    H["email_hash (LINKABLE)"]
    V["note_embedding (RESTRICTED)"]
    A["cohort_average_score (REVIEW_REQUIRED)"]
    X["partner_export_v3 (PENDING_APPROVAL)"]
    E --> H --> X
    N --> V
    S --> A --> X
```

Ví dụ cho thấy **lineage theo cột** hỗ trợ nhận ra export chứa `email_hash`, không nên coi được public. Lineage cũng giúp tìm downstream copies khi retention, access hoặc label thay đổi.

### 11.3. SQL transform qua CTE/view không làm giảm nhãn tự động

```sql
WITH normalized AS (
  SELECT learner_ref,
         score / NULLIF(max_score, 0) AS score_ratio
  FROM learning.assessment_result
)
SELECT learner_ref, score_ratio FROM normalized;
```

`score_ratio` vẫn gắn người học và có thể nhạy tương đương điểm thô. CTE thường là cấu trúc logic, không là de-identification boundary.

### 11.4. Aggregates và group size

`AVG(score)` theo lớp có một người là điểm gần như cá nhân. Với nhiều filters/release versions, ngay cả groups lớn có thể bị suy ra qua differencing. Một output group metric phải có classification riêng và disclosure review, không tự Public.

### 11.5. Tokenization and masking derived columns

`LEFT(email,1) || '***'` có thể vẫn xác định được nếu kết hợp các fields khác; output phải được xem như dữ liệu dẫn xuất, không là cách tự động loại PII. Nếu application masking trước khi ghi log thì raw value có thể đã có trong stacktrace/intermediate logging trước đó; cần source minimization.

### 11.6. Model predictions

Đầu ra AI `dropout_risk_score` hoặc `suspected_fraud` có thể mang thuộc tính suy luận nhạy cảm mặc dù không có direct ID. Phân loại dựa trên **inferred content, user impact, attachment to identifier** và purpose; áp chính sách chia sẻ/explainability.

### 11.7. Schema dataflow và model features

Feature store có IDs/vectors/timestamps/online caches, thường là bản sao database. Data lineage nên liên kết columns nguồn tới feature definitions, training snapshots, deployed versions và inference logs. Chỉ xóa source DB row không bảo đảm features/models đã xử lý đúng.

### 11.8. Inheritance rules có thể cần manual override

Cho phép owner hạ nhãn approved aggregate sau assessment, nhưng event phải chứa transformation version, person-count/disclosure check summary, audience, expiry và reviewers. Không cho attacker gọi SQL `COUNT(*)` rồi tự hạ mọi output thành PUBLIC.

## 12. Column classification và kiểm soát theo hàng/tenant

### 12.1. Hai chiều quyền độc lập

Ví dụ giáo viên được xem `score` của học viên thuộc khóa được phân công. Policy:

```text
column_permission:
  score -> INSTRUCTOR_GRADE_READ

row_scope:
  enrollment belongs to assigned course
  and verified tenant

purpose:
  grading / course feedback
```

Nhãn CONFIDENTIAL giúp đánh giá yêu cầu field permission; **row scope** giúp tránh đọc điểm học viên khác.

### 12.2. PostgreSQL Row-Level Security

```sql
ALTER TABLE learning.assessment_result
ENABLE ROW LEVEL SECURITY;

CREATE POLICY result_tenant_scope
ON learning.assessment_result
FOR SELECT
TO instructor_reader
USING (
    tenant_ref = current_setting(
        'app.verified_tenant_ref', true
    )
);
```

Đây là **minh họa một phần**, chưa đủ bảo vệ production. Phải thiết lập `app.verified_tenant_ref` từ trusted server context trong giao dịch/session đúng (không tin giá trị do client tự đặt), đánh giá connection pool state leakage, NULL behavior, role membership, owner/bypass RLS, FORCE ROW LEVEL SECURITY nếu phù hợp, course-assignment scope và cả các write policies.

Một policy chỉ lọc tenant không thay course assignment check; nếu service account có quyền rộng, cần review actual query paths.

### 12.3. RLS không che columns

Ngay khi một instructor chỉ thấy rows của tenant A, `SELECT email` có thể vẫn hoạt động nếu role có column privilege hoặc đọc qua view rộng. Tách:

- **RLS**: Row visibility.
- **Column grants/views/DTOs**: Field visibility.
- **Policy at application**: Purpose, business relationship và workflow.
- **Classification**: Metadata để quản trị lựa chọn trên.

### 12.4. Owner/bypass và service identities

Một connection dùng database owner/superuser thường không chịu giới hạn như role ứng dụng ít quyền. Test bằng identity thực mà server dùng; không chỉ viết policy rồi chạy thử bằng role khác. PostgreSQL có role attributes và owner semantics riêng cho RLS; cần kiểm tra cấu hình cụ thể.

### 12.5. Session state và pool

Nếu đặt `app.verified_tenant_ref` bằng session-level SET rồi trả connection vào pool, request kế tiếp có thể thừa context. Có thể dùng transaction-scoped `SET LOCAL` trong boundary đúng và cleanup đảm bảo, nhưng cần xét ORM, autocommit, proxies và error paths. Không lấy header tenant từ Internet rồi `SET LOCAL` mà bỏ authentication/authorization.

### 12.6. Cross-tenant tests

Test tenant A user:

- Đọc record A được phép.
- Không đọc score/email B.
- Không export B qua views/materialized views.
- Không cache B và trả cho A.
- Không dùng arbitrary JSON filters để bypass.
- Không có leakage trong errors/logs.

Với security-critical data cần test cả read/write, bulk operations, service accounts và migration/admin paths.

### 12.7. Zero-row query không chứng minh xóa

RLS có thể che rows, nên một verifier dùng role user thường thấy `COUNT(*)=0` chưa chứng minh records đã purge. Deletion verification cần riêng principal/scope có authority, backup/replica checks và đúng postcondition.

## 13. Query projection và nguyên tắc chỉ đọc cột cần thiết

### 13.1. `SELECT *` trong endpoint nhạy cảm

```sql
-- Anti-pattern cho API báo cáo đối tác:
SELECT * FROM learning.learner_profile;
```

Nếu table thêm `guardian_phone` hay `verification_metadata`, query/ORM entity có thể kéo theo dữ liệu không thuộc mục đích và xuất ra logs/serialization. Dùng explicit projections theo use case và contract.

### 13.2. SQL projection theo purpose

```sql
SELECT
    course_group,
    date_trunc('quarter', completed_at) AS quarter_start,
    COUNT(DISTINCT learner_ref) AS completed_people
FROM learning.learning_completion
WHERE tenant_ref = :verified_tenant_ref
  AND completion_state = 'FINAL'
  AND completed_at >= :approved_start
  AND completed_at < :approved_end
GROUP BY course_group, date_trunc('quarter', completed_at);
```

`learner_ref` có thể cần ở restricted compute để deduplicate người, nhưng không được đưa vào output khi đối tác chỉ cần counts. Cần kiểm tra group size/differencing và tính đúng denominator, không tự tuyên bố `GROUP BY` là anonymization.

### 13.3. Dependency columns vẫn là data processing

Một query `WHERE email = :email` chỉ trả `status` nhưng vẫn dùng email trong filter; không được ghi bind values vào query logs, và phải có purpose/authorization để truy vấn. Phân loại phải xét **cột được đọc để filter/join/group/sort**, không chỉ select list.

### 13.4. Logical projection vs physical read

Một result chỉ có `status` không bảo đảm database hoặc file engine chưa đọc các pages chứa email; cơ chế lưu trữ row-oriented, column-oriented, indexes và execution plans khác nhau. Đánh giá physical reads khi high-risk ETL/copies, kết hợp IAM và data minimization ở source.

### 13.5. COUNT(*) không phải SELECT *

`COUNT(*)` là phép đếm rows, không trả toàn cột như `SELECT *`, nhưng vẫn có thể tiết lộ nhóm nhỏ hoặc membership. Không dùng heuristic cấm mọi dấu `*` một cách máy móc; hiểu query semantics và output risk.

### 13.6. Kiểm tra actual generated SQL

ORM frameworks có thể eager-load entities, hydrate fields hoặc lazy-load sau đó. Test SQL statements, response DTO, serializers, metrics/logs và exceptions. Không dựa vào controller chỉ trả ba fields để kết luận database có giảm physical reads.

### 13.7. Projection không thay policy

Nếu actor có thể gọi arbitrary query API hoặc dynamic field selections, chỉ tạo một API DTO tối thiểu chưa bảo vệ đường khác. Dùng role/field-level controls và test all entrypoints: admin console, notebooks, BI, scheduled jobs, GraphQL và direct DB access.

## 14. Column-level authorization và least privilege

### 14.1. Quyền theo vai trò và purpose

| Consumer | Cần xem | Không cần xem |
| --- | --- | --- |
| Learner portal | Hồ sơ được xác thực của chính người học | Hồ sơ học viên khác |
| Instructor grading | Điểm/feedback khóa được phân công | Số giấy tờ, credential |
| Support agent | Masked contact, support case liên quan | Raw assessment toàn platform |
| Notification worker | Contact tối thiểu cho thông báo được duyệt | Grade history, support notes |
| Partner reports | Approved aggregate outcomes | Per-person IDs/emails/scores |
| Data science training | Restricted approved feature inputs | Identity documents, auth secrets |
| Security incident reviewer | Case-specific evidence | Bulk student files ngoài case |

Một role name không tự định nghĩa hết quyền; cần actor/resource/tenant/purpose context và review quyền của service accounts có nhiều tasks.

### 14.2. PostgreSQL grants

```sql
-- Tên objects/roles chỉ minh họa.
REVOKE ALL ON TABLE learning.learner_profile
FROM PUBLIC;

REVOKE ALL ON TABLE learning.learner_profile
FROM reporting_worker;

GRANT SELECT (learner_ref, status)
ON TABLE learning.learner_profile
TO reporting_worker;
```

Cần xem role inheritance, table ownership, other privileges, views/functions và các object liên quan. `REVOKE ... FROM PUBLIC` không xóa privileges đã cấp trực tiếp hoặc qua role khác. Kiểm thử actual connections, không suy policy pass từ một migration statement.

### 14.3. Column privilege không tự cho access đúng rows

`reporting_worker` được SELECT `status` của toàn bộ bảng có thể vẫn xem row-level status của mọi tenant nếu RLS/application scope chưa có. Column grants và row restrictions phải phối hợp.

### 14.4. Privileged escape hatches

Security-definer functions, views với quyền owner, owner role và cross-schema foreign data wrappers có thể mở đường đọc không theo trực giác của grants trực tiếp. Review access graph, function privileges, `search_path`, definer trust, parameter validation và deploy configs.

### 14.5. Request-level purpose

User đăng nhập đúng và có `ROLE_SUPPORT` vẫn không mặc định được đọc mọi `email` vì mục đích “điều tra”. Có thể yêu cầu caseRef, assigned ticket, time-bounded access, approval và audit. Có thể enforce ABAC/purpose ở application/policy layer cùng DB guardrails.

### 14.6. Quản trị admin access

DBA hoặc break-glass service có thể cần quyền rộng để phục hồi/hỗ trợ. Giảm bằng just-in-time access, approvals, session audit, protected exports, encryption, SoD và expiry, không trao shared superuser credentials cho every service.

### 14.7. Field-level API authorization

GraphQL `fields` hoặc REST `include=...` có thể cho caller yêu cầu fields trực tiếp. Server phải map field → approved policy và reject unauthorized fields; không chỉ ẩn chúng ở UI. Khi một GraphQL resolver dùng entity đầy đủ, cần kiểm tra data read/logging và DataLoader cache.

### 14.8. Cross-tenant joins

Một join `learner_profile p JOIN result r ON learner_ref` mà thiếu tenant join có thể ghép nhầm records nếu IDs không globally unique. Cần business-key uniqueness/trusted joins, tenant scope ở các bảng, RLS và test collision IDs, không chỉ classification nhãn.

## 15. Views và controlled exposure

### 15.1. View riêng cho support

```sql
CREATE VIEW learning.support_learner_summary AS
SELECT
    learner_ref,
    status,
    CASE
      WHEN email IS NULL THEN NULL
      WHEN position('@' IN email) > 1
      THEN left(email, 1) || '***' || substring(
               email FROM position('@' IN email)
           )
      ELSE '***'
    END AS masked_email
FROM learning.learner_profile;
```

Đây là **masking trình bày đơn giản**, không phải cách ẩn danh an toàn; output `first character + email domain` vẫn linkable, và view không tự giới hạn tenant/subject. Cần separate RLS/authz và test, tránh coi `masked_email` là PUBLIC.

### 15.2. Quyền truy cập view vs base table

Có thể cấp `SELECT` trên view cho support role và không cấp base table SELECT. Nhưng cần xem PostgreSQL semantics của owner vs invoker, `security_invoker` khi khả dụng và phiên bản cụ thể, RLS/permission behavior. Một view creator có quyền rộng có thể làm view đọc được nhiều hơn dự kiến. Chỉ dựa vào việc “view chỉ có 3 cột” là chưa đủ.

### 15.3. `security_barrier` và `security_invoker` khác nhau

PostgreSQL hỗ trợ các thuộc tính view với ngữ nghĩa khác nhau theo phiên bản. `security_barrier` giúp điều khiển một số rủi ro từ planner/predicate reordering đối với security views; nó **không tự tạo authorization policy hay ẩn cột**. `security_invoker` điều chỉnh cách kiểm tra quyền theo user gọi view khi supported. Cần xem tài liệu phiên bản PostgreSQL đang vận hành và kiểm thử thực tế.

### 15.4. View có nguy cơ lỗi inheritance

`CREATE VIEW ... SELECT p.*` có thể vô tình materialize/expose fields hiện thời hoặc gây drift khi schema changes, tùy engine và cách view được tạo. Tránh wildcard trong security projections; định nghĩa rõ output fields và CI tests.

### 15.5. Materialized view là bản sao dữ liệu

`CREATE MATERIALIZED VIEW` có thể lưu giá trị nhạy cảm vật lý, có quyền/index/backups/refresh lifecycle riêng. Phân loại và retention của materialized view không tự thay đổi khi base source được xóa; review access, refresh và cleanup.

### 15.6. SQL functions có thể trả raw value

Một function chỉ nhận `learner_ref` rồi trả `email` có thể bypass project’s intended UI masking nếu granted rộng. Inventory callable functions, definer privileges, input authorization, query logging và output data contracts.

### 15.7. Row filter trong view

`WHERE tenant_ref = current_setting('app.verified_tenant_ref', true)` chỉ phù hợp khi session context được trusted server đặt và không bị caller trực tiếp giả. Xem direct DB users, connection pooling, RLS owner bypass và NULL semantics; không chọn view filter làm security boundary nếu input không đáng tin.

### 15.8. Test negative/positive cho view

- Support user xem contact masked đúng case.
- Support user không xem raw email qua base table.
- Instructor user không xem support view nếu không cần.
- Other tenant records không lọt.
- Unknown/new column không tự xuất.
- Error path không ghi full query values.
- Roles/owners/functions không bypass.

## 16. Masking, redaction và de-identification tại cột

### 16.1. Masking theo mục đích

| Purpose | Source column | Output phù hợp | Residual risk |
| --- | --- | --- | --- |
| Hiển thị liên hệ cho hỗ trợ | `email` | Masked string cho người có quyền | Domain/initial có thể link |
| Gửi thông báo | `email` | Full value tới authorized notification service | Transfer/log cần bảo vệ |
| Báo cáo số học viên theo nhóm | `email` | Không lấy vào pipeline | Cohort count có thể tiết lộ |
| Training test cases | `phone` | Fake synthetic value | Không lấy production phone |
| Nghiên cứu chuỗi hoạt động | `learner_ref` | Project-scoped token restricted | Mapping/linkage còn |

Không có một phép mask mặc định dùng cho mọi consumer. Mask trong UI không thay table-level privileges và không giúp ngăn raw data vào log ở service.

### 16.2. Dynamic masking

Một cơ chế dynamic masking có thể trả giá trị che dựa role/policy khi query, nhưng semantics phụ thuộc sản phẩm/extension. Không mặc định PostgreSQL bản chuẩn tự cung cấp mọi tính năng dynamic data masking dựa trên SQL comment. Kiểm tra tính năng được cấu hình cụ thể và các đường bypass.

### 16.3. Tokenization

Thay `email` bằng token có mapping vault có thể phù hợp khi cần nối records mà không xuất direct ID. Tuy nhiên token vẫn linkable, vault/keys phải protected, cross-purpose scope và retention review; không coi tokenized table là PUBLIC.

### 16.4. Hash/HMAC

Unsalted hash email có thể bị dictionary attack; HMAC giảm khả năng tính digest khi không có key nhưng output ổn định vẫn linkable. Classification cần xét secret key custody, source/auxiliary data, release history và audience.

### 16.5. Encryption

Column/application encryption bảo vệ giá trị khi lưu/chuyển tùy threat model. Một service có decrypt quyền vẫn có thể xuất plaintext; key usage and output policies cần review. DB transparent encryption không tự thay PII thành dữ liệu không nhạy cảm.

### 16.6. Aggregation/suppression

`AVG(score)` hoặc `COUNT(DISTINCT learner_ref)` có thể là output ít nhận diện hơn, nhưng nhóm nhỏ, overlapping filters và multiple releases có thể suy ra người. Hạ classification sau disclosure review, không chỉ do function name.

### 16.7. PII detector và masking không được lỗi silently

Nếu service không tìm được classification hoặc masking policy ref, xử lý theo safe fallback (restrict/deny/review) và ghi reason code; không trả raw value vì “policy service timeout”.

### 16.8. Redaction có thể làm mất utility

Nếu giảng viên cần điểm thật để chấm, không được trả điểm đã random để “bảo mật”. Cần đúng role và mục đích thay vì biến dữ liệu nghiệp vụ thành sai. Với báo cáo ngoài, aggregation hoặc controlled access là giải pháp khác.

## 17. Java/Spring Boot: DTO, repositories và policy mapping

### 17.1. Entity không phải public API contract

Một JPA entity có trường `email`/`identityDocumentRef` có thể được serialize nếu controller trả entity trực tiếp hoặc auto-mapper copy mọi field. Tạo DTO cho purpose, review fields và test serialization. Annotations như `@JsonIgnore` có tác dụng ở một serializer/path nhưng **không thay data classification, DB authorization hay protection of logs**.

### 17.2. DTO được phép cho reporting

```java
package com.example.learning.reporting;

import java.time.LocalDate;

public record CohortCompletionSummary(
        String courseGroup,
        LocalDate quarterStart,
        long completedPeople,
        long eligiblePeople
) {}
```

DTO không chứa learnerRef hay email, nhưng cohort nhỏ có thể tiết lộ membership/outcome; cần kiểm tra small-cell/aggregate release policy. `eligiblePeople` là mẫu số có nghĩa nghiệp vụ, không tự đồng nghĩa số rows.

### 17.3. Spring Data JPA projection

```java
package com.example.learning.profile;

public interface LearnerStatusProjection {
    String getLearnerRef();
    String getStatus();
}
```

```java
package com.example.learning.profile;

import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface LearnerProfileRepository
        extends JpaRepository<LearnerProfileEntity, Long> {

    @Query("""
        select p.learnerRef as learnerRef,
               p.status as status
          from LearnerProfileEntity p
         where p.tenantRef = :tenant
           and p.status = :status
        """)
    List<LearnerStatusProjection> findStatusInScope(
            @Param("tenant") String verifiedTenant,
            @Param("status") String status);
}
```

Các classes/entities và business fields giả định. Projection giúp tránh trả entity đầy đủ, nhưng phải **test generated SQL, joins, role permissions, tenant scope và cache**. `verifiedTenant` phải lấy từ authenticated server context, không tin query parameter người dùng nhập.

### 17.4. Tránh hard-coded `isSensitive` Boolean

Một field có thể vừa PII_DIRECT, vừa CONTACT, cần purpose ACCOUNT_NOTIFICATION và classification CONFIDENTIAL. Boolean `sensitive=true` không mô tả multi-dimensional rules, unknown state, provenance, approval, data lineage.

### 17.5. Server-side classification contract

```java
package com.example.learning.privacy;

import java.util.Set;

public record ColumnClassification(
        String columnRef,
        String schemaVersionRef,
        ClassificationLevel level,
        Set<String> categories,
        Set<String> permittedPurposes,
        String policyRef,
        String reviewState
) {}

enum ClassificationLevel {
    PUBLIC_APPROVED, INTERNAL, CONFIDENTIAL,
    RESTRICTED, UNKNOWN
}
```

Loại code chỉ minh họa interface nội bộ. Đừng để client tạo `ColumnClassification(PUBLIC_APPROVED)` rồi quyết định quyền export. Server phải đọc trusted catalog/version, đánh giá actor/resource/action/purpose/audience.

### 17.6. Policy không chỉ kiểm tra mức label

```java
package com.example.learning.privacy;

public interface ColumnAccessPolicy {
    Decision evaluate(
            VerifiedActorContext actor,
            ColumnClassification column,
            String resourceScopeRef,
            String action,
            String purposeRef,
            String audienceRef);
}
```

`Decision`, `VerifiedActorContext` và policy implementation là application-specific, không có sẵn trong Spring. Enforcement cần kiểm tra **actual query/API projection** sau decision, không chỉ log ALLOW.

### 17.7. Service role riêng

Một Spring Boot application có nhiều tasks (notification/reporting/admin) không nên dùng một DB role với full table SELECT nếu có thể tách credentials/services. Defense-in-depth: DB grants/views, application authorization, scoped service accounts, protected audit và positive/negative tests.

### 17.8. Spring JPA auditing khác column classification

`@CreatedBy`/`@LastModifiedBy` hỗ trợ actor/time metadata cho entity mutations, không tự nhận diện PII, không quyết định masking, không bao phủ mọi native SQL/CSV exports. Có thể dùng audit metadata bổ sung nhưng không thay catalog/policy/lineage.

## 18. Java/Spring Boot: enforce field allowlist ở export

### 18.1. Request intent không là authority

```java
package com.example.learning.export;

import java.util.Set;

public record DataExportRequest(
        String datasetRef,
        Set<String> requestedFields,
        String purposeRef,
        String audienceRef
) {}
```

Client có thể đề nghị các fields nhưng **không tự quyết định** chúng an toàn. Server cần xác minh identity/resource/tenant, lấy classification policy và allowlisted output contract cho version.

### 18.2. Service skeleton

```java
package com.example.learning.export;

import java.util.Objects;

public final class ColumnAwareExportService {
    private final VerifiedActorProvider actors;
    private final TrustedDataContractCatalog catalog;
    private final FieldPolicyEngine policies;
    private final AuthorizedExportExecutor exporter;
    private final SafeAuditWriter audit;

    public ColumnAwareExportService(
            VerifiedActorProvider actors,
            TrustedDataContractCatalog catalog,
            FieldPolicyEngine policies,
            AuthorizedExportExecutor exporter,
            SafeAuditWriter audit) {
        this.actors = Objects.requireNonNull(actors);
        this.catalog = Objects.requireNonNull(catalog);
        this.policies = Objects.requireNonNull(policies);
        this.exporter = Objects.requireNonNull(exporter);
        this.audit = Objects.requireNonNull(audit);
    }

    public ExportResult run(DataExportRequest request) {
        var actor = actors.requireCurrentVerifiedActor();
        var contract = catalog.requireTrustedContract(
                request.datasetRef(),
                request.purposeRef(),
                request.audienceRef());

        var decision = policies.evaluateRequestedFields(
                actor, contract, request.requestedFields());

        if (!decision.allowed()) {
            audit.recordDecision(actor.auditRef(),
                    contract.assetRef(), "EXPORT",
                    "DENY", decision.reasonCode());
            return ExportResult.DENIED;
        }

        var result = exporter.runVersionBoundProjection(
                actor, contract, decision.approvedFields());
        audit.recordDecision(actor.auditRef(),
                contract.assetRef(), "EXPORT",
                "EXECUTION_RECORDED", result.outcomeCode());
        return result;
    }
}
```

Đây là **skeleton**, các types/interfaces chưa triển khai. Production cần transactional/durable audit hoặc outbox, actual output field validation, privacy disclosure controls, schema-drift checks, retries, storage/recipient permissions, TOCTOU version binding và error handling. Không copy code rồi coi là production-safe.

### 18.3. Không dùng dynamic SQL identifiers chưa duyệt

Không nối `request.requestedFields` trực tiếp vào SQL identifiers, kể cả nếu values được quote thủ công. Cần mapping từ approved field IDs sang **server-owned SQL fragments/typed query builders**, values dùng parameter binding, không để caller chọn arbitrary table, join, raw expression hoặc JSON path.

### 18.4. Atomicity và approval

Nếu classification thay từ INTERNAL thành RESTRICTED giữa lúc policy evaluate và export, approval cũ có thể không còn đúng. Ràng buộc schema/policy/asset version và re-check ở dispatch/publish; không dùng một global `approved=true` không có expiry/version.

### 18.5. Verify actual export

Đừng chỉ kiểm tra request `approvedFields`; kiểm tra output header/schema/actual bytes/metadata và recipient channel. Một helper có thể append `learner_ref` cho debugging, một serializer thêm property từ DTO. Với dữ liệu rất nhạy, cần nội dung kiểm tra trong restricted environment trước khi release.

### 18.6. Errors và telemetry

Nếu output có vấn đề, không log full CSV/JSON body để debug vì sẽ tạo PII copy. Ghi reason code, policyRef, asset/outputRef, method và reviewer; protected evidence riêng nếu có nhu cầu hợp lệ.

## 19. Schema migrations: phân loại là điều kiện trước phát hành

### 19.1. Mọi thay đổi cần review

Các thay đổi:

- ADD COLUMN và ADD JSON key.
- Rename/move một cột hoặc bảng.
- Thay type/nullable/default.
- Derived column, view/materialized view.
- Thay join/source của reporting query.
- Backfill hoặc lấy data từ provider mới.
- Mở API field, BI model, export path.
- Thay masking/retention/purpose rules.

có thể thay đổi sensitivity, allowed use và các bản sao. Không giới hạn kiểm soát classification ở migration thêm `email`.

### 19.2. Migration contract mẫu

```yaml
schema_change_review:
  change_ref: DB-MIGRATION-TEST-018
  database_ref: learning-primary
  schema_version_from: v17
  schema_version_to: v18
  proposed_columns:
    - locator: learning.learner_profile.guardian_phone
      classification: CONFIDENTIAL
      categories: [PII_DIRECT, CONTACT]
      owner_ref: learner-data-owner
      permitted_purpose_refs: [AUTHORIZED_GUARDIAN_CONTACT]
      export_policy_ref: deny-partner-exports
      retention_policy_ref: guardian-contact-retention
  impacted_consumers:
    - learner-api
    - support-view
    - analytics-cdc
  approval_state: REVIEW_REQUIRED
```

Không phải config Flyway/Liquibase thực; hệ thống CI phải triển khai validation và tích hợp vào chính migration pipeline.

### 19.3. CI detection cho cột thiếu metadata

```text
physical_schema = readFromTrustedCatalog(environment)
declared_columns = loadApprovedVersionedColumnCatalog()
unclassified = physical_schema.columns - declared_columns

if unclassified is not empty:
    block sensitive export/release;
    open owner review;

if classification became less restrictive:
    require approved downgrade with purpose/asset version;
```

Đây là pseudo-code. CI chạy với schema snapshot/development DB không thay thế verification trên actual production deployment; test grants, views, API schema và data flows sau deploy.

### 19.4. Rename và catalog identity

Nếu `email` đổi thành `contact_address`, không tự coi đó là cột mới không nhạy. Lưu stable column ref/version và migration mapping để kế thừa category đúng, sau đó review semantics nếu cột đổi nghĩa.

### 19.5. Drop và historical copies

`ALTER TABLE ... DROP COLUMN` không tự xóa giá trị cũ khỏi backup, WAL hoặc external CDC/warehouse. Catalog có thể giữ tombstone/historical lineage để giải trình thời gian tồn tại, retention và deletion/disposition. Đừng xóa catalog history chỉ vì cột biến mất khỏi current schema.

### 19.6. Default values và backfills

Một migration backfill có thể copy email vào `contact_normalized` hoặc tạo `support_summary` từ raw notes. Cần classification trước khi backfill, access control cho migration principal, temp/output/log protection, idempotency và error handling; không log raw rows khi job fail.

### 19.7. Rollback không làm mất nghĩa vụ

Rollback schema từ v18 về v17 có thể để dữ liệu trong snapshot/replica/warehouse. Bản metadata rollback không đồng nghĩa data copy đã được xử lý; cần lineage và cleanup/retention theo policy.

### 19.8. Policy gating theo rủi ro

Một cột INTERNAL không ảnh hưởng external use có thể được review theo quy trình thường. Một cột RESTRICTED hoặc hạ nhãn CONFIDENTIAL→PUBLIC cần thêm phê duyệt/negative tests. Không bắt mọi migration chờ vô hạn nhưng không bỏ qua review cho urgent changes; thiết kế exception có authority/expiry.

## 20. Automated classification: pipeline, confidence và human review

### 20.1. Luồng phát hiện

```mermaid
flowchart LR
    SCHEMA["Trusted DB schema inventory"]
    RULE["Name/type/domain rule engine"]
    SAMPLE["Authorized limited content profiling"]
    SUG["Suggested category + confidence"]
    OWNER["Data owner/steward review"]
    CAT[("Versioned classification catalog")]
    ENF["Policy/enforcement consumers"]
    SCHEMA --> RULE --> SUG
    SCHEMA --> SAMPLE --> SUG
    SUG --> OWNER --> CAT --> ENF
```

Không tự công bố hoặc hạ nhãn theo rule engine chưa có review khi rủi ro cao. Classification engine phải **không tạo thêm PII copies trong logs** khi phát hiện.

### 20.2. Rule-based discovery

Ví dụ patterns `email`, `phone`, `ssn` hoặc PostgreSQL type `BYTEA` có thể cho signal ban đầu; nhiều quốc gia/domain formats khác nhau, và một `VARCHAR` có thể chứa secrets hoặc support notes. Không lấy pattern detection làm truth.

### 20.3. Value inspection

Một sampled value có thể trông như email nhưng là synthetic test address; một field `created_by` là numeric ID nhưng có thể map về người thật. Content scanning nên có contextual/domain evidence, false positives review và phần mẫu chưa quét.

### 20.4. Regex và PII detectors

- PII không chỉ là email/phone.
- IDs có thể nhiều cấu trúc.
- Free-text, nested docs, encrypted fields không thể được detect bằng tên/kiểu.
- Ciphertext không đồng nghĩa không nhạy; metadata và key access matter.
- Detector có thể đánh dấu sai system-generated ids là PII_DIRECT hoặc bỏ sót indirect identifiers.

### 20.5. Sensitivity discovery vs business classification

Một detector báo `PII_CONTACT` không biết purpose của customer notification, ai có quyền liên hệ, retention deadline hay partner contract. Data owner phải bổ sung business meaning và policy; không biến machine confidence thành authorization.

### 20.6. Review queue

```yaml
classification_review_item:
  item_ref: COL-REVIEW-TEST-051
  column_ref: COL-LEARNER-META-019
  scan_ref: SCAN-TEST-041
  observed_category_candidates: [PII_DIRECT, FREE_TEXT]
  evidence_scope: SAMPLE_ONLY
  proposed_level: RESTRICTED
  current_level: UNKNOWN
  owner_ref: data-steward-learner
  state: AWAITING_APPROVAL
  raw_sample_in_ticket: false
```

Không cho reviewer gửi raw samples sang chat/email rộng để giải quyết hàng chờ. Có thể tạo protected read-only session khi thực sự cần, với audit/TTL.

### 20.7. Đo chất lượng detector

| Metric | Mục tiêu |
| --- | --- |
| Precision/false-positive rate | Không gắn nhãn nhầm hàng loạt |
| Recall/false-negative rate | Không bỏ sót fields nhạy |
| Coverage per schema/source | Biết nơi nào được scan |
| Unsupported format count | Không coi encrypted JSON/LOB là clean |
| Review backlog/age | Không bỏ unknown mãi |
| Rule version accuracy | Re-test sau update |
| Drift findings | Phát hiện cột/JSON key mới |
| Approved downgrade count | Review các hạ nhãn rủi ro |

Các metrics không thay test actual policy enforcement. Detector recall cao không bảo vệ cột nhạy nếu reporting DB role vẫn có `SELECT *`.

### 20.8. False negative escalation

Nếu phát hiện `support_notes` từng bị phân loại INTERNAL nhưng chứa thông tin nhận diện nhạy cảm, cần đánh giá copies/exports/logs, nâng nhãn và sửa consumers; không chỉ chỉnh catalog rồi đóng ticket.

## 21. Downstream: CDC, warehouse, data lake và BI

### 21.1. Data lineage xuyên hệ thống

```mermaid
flowchart TD
    DB[("PostgreSQL source")]
    CDC["CDC / event stream"]
    WH[("Data warehouse")]
    M["BI semantic model"]
    API["Spring Boot API"]
    EXP[("Exports / reports")]
    FS[("ML feature store")]
    LOG[("Telemetry / audit")]
    DB --> CDC --> WH --> M --> EXP
    DB --> API --> LOG
    WH --> FS
    API --> EXP
```

Cột `learner_profile.email` có thể trở thành `crm_contact` trong warehouse, `recipientAddress` ở notification API, `user_feature_key` trong feature store. Classification cần **semantic mapping**, không chỉ matching names.

### 21.2. CDC event schema

Một CDC connector phát full row image (before/after) có thể đưa email, token, notes sang broker/log/warehouse dù target không cần. Cần đánh giá connector configuration, event field filtering và broker ACL/retention/DLQ.

### 21.3. Warehouse views và semantic layers

Một BI dashboard báo cáo `COUNT(DISTINCT learner_ref)` có thể vẫn dùng connection/service account có full raw table SELECT. Kiểm tra credentials, views, field restrictions, extracts, query cache và export permissions; không chỉ xem hình trên dashboard.

### 21.4. Time travel và snapshots

Warehouse time travel, lakehouse historical versions, object versioning và cold archives có thể giữ cột nhạy sau drop/hạ nhãn. Classification/lifecycle cần áp tới historical copies; một schema hiện thời sạch không chứng minh lịch sử sạch.

### 21.5. Federated query

Truy vấn nối hai databases qua foreign data wrapper/BI connector có thể đưa columns sang compute worker hoặc temp spill. Dù output aggregate, upstream connector role có thể đọc raw. Đánh giá trust boundary, IAM, encryption, temp files và query logging.

### 21.6. Column rename ở ETL

`select sha2(email, 256) as anon_key` chưa chắc “anon”; hệ thống metadata phải ghi transform và linkability, trong khi business/public release cần review QI/cross-dataset. Không hạ nhãn tự động bằng từ khóa `anon` trong alias.

### 21.7. BI extracts có bản sao

Export CSV/XLSX/PDF qua BI tạo artifacts có retention/download history và recipients. Một dataset source RESTRICTED có thể tạo aggregate approved report, nhưng raw BI extracts phải được kiểm kê/kiểm tra để tránh egress ngoài policy.

### 21.8. Dữ liệu thử trong warehouse

Clone production schema và rows sang staging không làm fields ít nhạy cảm hơn. Dùng synthetic fixtures hoặc data đã biến đổi có review, giữ mapping/IDs an toàn và retention có trách nhiệm.

## 22. Logging, database audit và observability theo classification

### 22.1. Query logs không được bỏ qua

Một prepared statement giúp tách parameters khỏi SQL text ở một số chặng, nhưng app/proxy/driver/profiler có thể log bound values khi debug hoặc lỗi. Nếu parameter là email/token, đó là PII/secret copy. Có policy cấm raw parameter logging và protected troubleshooting khi cần.

### 22.2. PostgreSQL statement logging

Tùy cấu hình, PostgreSQL logging/extension/proxy có thể capture statement text, parameters hoặc timing. Điều này hữu ích cho audit/diagnostics nhưng có confidentiality risk. Đánh giá version/config và actual emitted logs thay vì khẳng định mặc định logs có hoặc không có bind values.

### 22.3. Audit events tối thiểu

```json
{
  "eventType": "COLUMN_CLASSIFICATION_CHANGED",
  "actorRef": "STEWARD-TEST-017",
  "columnRef": "COL-LEARNER-EMAIL-001",
  "schemaVersionRef": "db-schema-v18",
  "oldClassification": "INTERNAL",
  "newClassification": "CONFIDENTIAL",
  "reasonCode": "DIRECT_IDENTIFIER_REVIEW",
  "decisionRef": "REVIEW-TEST-041",
  "outcome": "APPLIED",
  "rawColumnValuesLogged": false
}
```

Đây là evidence metadata synthetic; không có ý nghĩa nếu audit sink thiếu durability/integrity. `rawColumnValuesLogged=false` cũng cần verification, không là proof chỉ vì cờ tự khai.

### 22.4. Các event nên audit

- Tạo/sửa/hạ nhãn column.
- Thay purpose policy, masking/export rule.
- Thêm table-level grants/read replica account.
- Thay view hoặc RLS policy.
- Admin/break-glass access.
- Truy cập/exports dữ liệu RESTRICTED khi theo policy.
- Retention override, data deletion, backup restore.
- Data quality/PII discovery findings ảnh hưởng controls.

### 22.5. Tracing và debug

Đừng đưa full SQL result rows vào span attributes, OpenTelemetry baggage, MDC hoặc exception logs. Một traceRef giúp correlation, không cần raw learner details. Bảo vệ telemetry stores, exports và access logs theo classification.

### 22.6. Audit của audit

Security analyst mở trail để điều tra và export case evidence cũng là hoạt động có thể cần metadata audit theo case. Không biến audit pipeline thành nơi lưu infinite raw evidence để tiện forensic; tách protected evidence vault.

### 22.7. Alert từ schema drift

Một column mới `recovery_token` xuất hiện mà không có classification nên trigger review và có thể block external export. Nhưng một alert không chứng minh secret đã bị lộ; cần kiểm tra actual query/access paths và evidence.

## 23. Retention, deletion và những bản sao không hiển thị trong schema

### 23.1. Retention theo field/category

Một bảng `learner_profile` có thể chứa:

- Email còn cần cho account notifications.
- Marketing consent history với retention khác.
- Identity verification reference có thời hạn và quyền khác.
- Activity metrics hoặc audit metadata có hạn riêng.

Một TTL ở table-level khó phản ánh các vòng đời khác nhau; có thể tách bảng/storage, dùng field deletion/redaction hoặc partitioning theo data model khi phù hợp, tránh giữ tất cả vì trường lâu nhất.

### 23.2. Purpose expiry khác account deletion

Một trường `optional_phone` chỉ được thu để hỗ trợ liên hệ ngắn hạn có thể phải loại khi purpose kết thúc dù account vẫn hoạt động. Classification catalog nên liên kết retention policy và trigger/owner review; không đợi user xóa tài khoản.

### 23.3. Hard delete vs physical erasure

`UPDATE table SET phone = NULL` hoặc `DELETE FROM table` làm thay đổi logical database state theo transaction semantics, không bảo đảm bytes biến mất ngay khỏi MVCC dead tuples, WAL, indexes, backups, replicas. Không tuyên bố SQL DELETE là secure physical erase.

### 23.4. Field-level deletion cần dependency review

`learner_email` có thể tồn tại ở:

- Source profile.
- Notification worker cache.
- CDC logs, warehouse and BI extracts.
- Support tickets text.
- Search indexes, RAG chunks/embeddings.
- DB query logs.
- Backups/staging/test clones.

Xóa một cột/field nguồn không tự xóa tất cả derivatives. Dùng column lineage để điều phối per-target disposition và verification.

### 23.5. Backup restore anti-resurrection

Khi restore snapshot trước khi xóa PII, dữ liệu cũ có thể tái xuất hiện. Cần authoritative deletion ledger/reconciliation, restore test trong vùng cô lập, kiểm tra schema/classification version và các copy downstream trước cutover.

### 23.6. Khi classification đổi lên mức cao hơn

Không chỉ sửa metadata hiện thời. Phải tìm recipients/extracts/backup/staging và các quyền đã mở, đánh giá sự cố hoặc exposures, update policies, rerun tests và liên hệ owners. Hạ nhãn cũng cần kiểm tra release/copies/old versions.

### 23.7. Legal hold và nghĩa vụ giữ có căn cứ

Một record có hold hợp lệ có thể phải giữ có giới hạn, nhưng không tự được phép tiếp tục marketing/AI training. Bảo vệ restricted access, purpose, owner, review/expiry; không dùng hold để giữ mọi PII vô hạn.

### 23.8. Deletion verification cũng cần classification

Verifier dùng `COUNT(*)=0` với sai tenant hoặc RLS role có thể báo false success. Phải xác minh scope đúng, store, commit, replica convergence và lifecycle; evidence metadata không cần raw deleted values.

## 24. Test data, restored clones và environments

### 24.1. Production clone vẫn là production-derived data

Copy database vào staging rồi đổi host name không làm dữ liệu chuyển từ CONFIDENTIAL xuống INTERNAL. Cần controls tối thiểu như prod hoặc được biến đổi/synthetic có review, và giảm retention/copies.

### 24.2. Synthetic data ưu tiên

```sql
-- Tạo các row giả chỉ trong test DB được phép.
INSERT INTO learning.learner_profile
    (learner_ref, tenant_ref, full_name, email, status)
VALUES
    ('SYNTH-L-001', 'SYNTH-T-A',
     'Example Learner One', 'student1@example.test', 'ACTIVE'),
    ('SYNTH-L-002', 'SYNTH-T-B',
     'Example Learner Two', 'student2@example.test', 'ACTIVE');
```

Nếu bảng production có constraints/columns khác thì câu lệnh chỉ mang tính giả định. Dùng fixture data độc lập production và không đưa vào production DB.

### 24.3. Test nested PII

Tạo `JSONB` giả với `contactEmail`, `documentRef`, `guardianNotes` và key chưa định nghĩa để xác minh scanner + output allowlist không bỏ sót. Không dùng giấy tờ thật.

### 24.4. Test classification downgrade

Engineer cố đổi `identity_document_ref` sang INTERNAL để xuất; CI/release gate yêu cầu owner approval/version, không cho trực tiếp. Có thể test refusal và safe audit metadata.

### 24.5. Test logs và failure paths

Tạo lỗi SQL hợp lệ từ synthetic input rồi kiểm tra logs không chứa fake email/token value, không in entire entity. Chú ý exception chaining ở Spring, JDBC proxy, APM agents và query slow logs.

### 24.6. Test REST/GraphQL/BI output

Ngay cả test role không có direct SELECT nhưng có SQL SECURITY DEFINER function hoặc view có quyền, negative tests phải tìm các đường bypass. Test actual API responses và recipient permissions, không chỉ query trực tiếp base table.

### 24.7. Dọn dẹp test artifacts

Không quên dumps, snapshots, JUnit reports, screenshots, CI artifacts, notebooks, docker volumes, object versions và shared files. Có TTL, cleanup và access review; anonymized output cũng có thể còn linkable.

## 25. Column classification trong analytics, machine learning và RAG

### 25.1. Input/output features phải có lineage

Một AI pipeline tạo `dropout_risk` từ `last_login_at`, `assessment_score`, `support_intervention` và `course_id`. Dù output không mang email, nó vẫn có thể là sensitive prediction, gắn người nếu đi với learner token. Cần:

- Purpose và các fields thật sự cần.
- Restricted feature computation.
- Field-level lineage và version.
- Derived output category/classification.
- Rights cho train/inference/evaluation.
- Retention của online/offline features và model logs.

### 25.2. Stable IDs trong training datasets

Không đưa `learner_ref` hay `email_hash` vào model chỉ để join nếu có thể hoàn tất join trong restricted ETL rồi loại khỏi features. Nhưng **loại direct ID** không tự loại quasi-identifiers hoặc leakage từ behavioral sequences.

### 25.3. Vector/embedding columns

`note_embedding VECTOR` hoặc `BYTEA` không đồng nghĩa public. Vector có thể giữ thông tin ngữ nghĩa/linkability, trong khi metadata có source document refs. Classify theo source, generated representation, risk assessment và access boundaries; không đánh giá chỉ theo numeric data type.

### 25.4. RAG

Một `support_tickets.description` đã được phân loại RESTRICTED không nên được copy vào public RAG index chỉ vì một job “strip email”. Cần authorized corpus, chunk path/metadata protection, pre-retrieval ACL theo tenant/role, prompt/output minimization và deletion/reindex.

### 25.5. Model outputs

`risk_score` hoặc `academic_ability_estimate` có thể thuộc tính nhạy cảm suy ra. Kiểm soát theo classification của predictions và purpose, không tự public model output khi input source đã được pseudonymized.

### 25.6. Prompt/completion logs

Nếu request prompt chứa raw DB rows, log model context có thể trở thành một database bản sao với retention khác. Dùng safe references/counts/error codes, hạn full prompt capture; nếu cần case evidence, dùng protected time-limited path.

### 25.7. Model training và data deletion

Xóa source `support_note` không tự xóa training set, vector chunks, checkpoints hay khả năng model memorization. Phải xác định lifecycle/model limitations, retraining/unlearning policy khi phù hợp, và nói đúng mức bằng chứng, không tuyên bố “model quên 100%” từ một SQL DELETE.

### 25.8. Classification và de-identification

Một cột `email_hash` là dẫn xuất của PII và có thể linkable; một `course_group_quarter_count` là aggregate nhưng small-cell risk. Để hạ classification có thể cần re-identification threat model, recipient knowledge, cross-release analysis, DP policy nếu dùng, và reviewer. Không dùng “đã biến đổi bằng AI” làm tiêu chí hạ nhãn.

## 26. Chính sách bằng mã và release gates

### 26.1. Tách đề xuất label khỏi quyết định policy

```text
Automated classifier -> suggested sensitivity/category
Data owner/reviewer -> approved classification
Policy engine -> actor/action/field/purpose/tenant/audience decision
Query executor -> approved projection and row scope
Verifier -> actual query/API/export output evidence
```

Không cho scanner hoặc HTTP caller tự nâng quyền xuất dữ liệu.

### 26.2. Policy YAML minh họa

```yaml
column_policy:
  policy_ref: learning-column-access-v4
  default_for_unknown: REQUIRE_REVIEW
  rules:
    - data_category: AUTH_SECRET
      prohibited_operations:
        - EXPORT
        - LOG_VALUE
        - TRAIN_MODEL
    - data_category: PII_DIRECT
      permitted_purposes:
        - ACCOUNT_NOTIFICATION
        - VERIFIED_SUPPORT_CASE
      external_export: DENY_BY_DEFAULT
    - data_category: ACADEMIC_RECORD
      permitted_roles:
        - VERIFIED_LEARNER_SELF
        - ASSIGNED_INSTRUCTOR
      require_row_scope: true
    - data_category: PUBLIC_COURSE_CATALOG
      public_release_requires:
        - APPROVED_ASSET_VERSION
  logging:
    raw_values: DENY
    use_reason_codes: true
```

Mẫu chỉ để học, không phải config trực tiếp của PostgreSQL, Spring Security hoặc OPA. Khi triển khai policy as code phải định nghĩa evaluation order, precedence, source authenticity, validation và tests.

### 26.3. Context-driven rules

Một quyết định field access:

```text
decision = policy(
  verified_actor,
  operation,
  tenant/resource/row_scope,
  approved_purpose,
  column_classification + policy_version,
  intended_audience,
  data_product_version,
  time/hold/retention
)
```

Nếu một thuộc tính quan trọng UNKNOWN thì high-risk export không được “bypass thành ALLOW”; dùng review/defer/deny theo risk/continuity policy.

### 26.4. Release binding

Một báo cáo được duyệt v2 không tự áp cho v3 có thêm cột `learner_ref`. Approval gắn:

- AssetRef/schema version.
- Approved output field set.
- Actual artifact digest/version.
- Purpose, audience và retention.
- Privacy/disclosure assessment nếu có.
- Reviewer authority và expiry.

### 26.5. Phân biệt requested và effective access

Một user được policy engine DENY trực tiếp nhưng còn read-only replica credential hoặc view khác có quyền, tức effective enforcement chưa đúng. Test DB role grants, functions, service accounts, BI connectors và raw object exports. Không báo “policy enforced” chỉ dựa vào code branch.

### 26.6. Fail-safe operation

Nếu catalog unavailable:

- RESTRICTED export/public sharing: deny/defer hoặc dùng durable previously-approved exact artifact theo policy.
- Routine internal feature access: giới hạn theo cached signed/valid policy với expiry nếu được phê duyệt.
- Unknown columns/schema drift: quarantine/review.
- Monitoring: alert và record scope unknown.

Không để catalog timeout khiến system bỏ qua field checks hoặc trả raw entity để “không ảnh hưởng trải nghiệm”.

### 26.7. SoD

Data engineer đề xuất label, data owner/pháp chế/privacy reviewer phê duyệt hạ nhãn khi high-risk, publisher chỉ phát approved version; auditor kiểm tra logs. Tổ chức nhỏ có thể gộp roles nhưng cần compensating controls và audit.

## 27. Kiến trúc đầu-cuối: từ schema discovery tới kiểm soát truy vấn

### 27.1. Luồng tham chiếu

```mermaid
flowchart TD
    DB[("PostgreSQL / database")]
    DISC["Trusted schema discovery"]
    SCAN["Authorized rule/content profiling"]
    CAT[("Versioned column classification catalog")]
    REVIEW["Owner + privacy/security review"]
    POLICY["Purpose/column/tenant policy engine"]
    API["Spring Boot + scoped DB roles/views"]
    USER["Authenticated request"]
    QUERY["Approved query projection"]
    OUTPUT["Verified API/export data product"]
    AUD[("Protected audit/telemetry")]
    COPY["CDC / warehouse / feature stores"]
    DB --> DISC --> SCAN --> CAT
    REVIEW --> CAT
    CAT --> POLICY
    USER --> API --> POLICY --> QUERY --> DB
    QUERY --> OUTPUT
    DB --> COPY
    COPY --> CAT
    POLICY --> AUD
    OUTPUT --> AUD
```

Sơ đồ khái niệm: loop giữa copy và catalog biểu thị **lineage/metadata synchronization**, không phải cho data warehouse tự sửa classification của nguồn. Phân tách trusted data owners/approvers và runtime actors là bắt buộc.

### 27.2. Layer 1: discovery

Đọc schema/columns/JSON paths trong phạm vi credentials được duyệt, ghi coverage. Nếu một database unreachable, không kết luận “không có PII”; đánh dấu unobserved.

### 27.3. Layer 2: classification and governance

Scanner đề xuất, steward review, owner approve, catalog lưu rules/lineage/retention và effective versions. Review hạ nhãn/unknown fields ưu tiên theo risk.

### 27.4. Layer 3: runtime controls

Application kiểm tra authn/authz/purpose; DB roles/views/RLS hạn phạm vi; serializers chỉ trả output contract; no raw PII logging. Dùng grants/role separation để defense-in-depth, không để mọi service cùng privileged credentials.

### 27.5. Layer 4: egress controls

Exports/BI/partner APIs kiểm output schema/actual artifact bytes, recipient, classification, masking và small-cohort disclosure. Không public temporary candidate.

### 27.6. Layer 5: lineage/retention

Các bản CDC, warehouse, backups, caches, model features và test clones được liên kết đến nguồn; retention/deletion/hold và schema changes propagate theo đúng policy. Bản sao có thể cần review khác với source.

### 27.7. Layer 6: verification

Test negative/positive theo identity và schema version, drift alerts, grants inspection, query output checks, audit integrity và privacy review. Không chỉ kiểm metadata đã tồn tại.

### 27.8. Rollout dần

Một tổ chức chưa có catalog đầy đủ có thể:

1. Inventory các bảng liên quan PII/secrets/records quan trọng.
2. Thiết kế taxonomy + owner.
3. Chặn raw exports và cấp DB roles ít quyền.
4. Version hóa label cùng migrations.
5. Bổ sung JSON paths và derived lineage.
6. Tích hợp CI/tests và monitoring.
7. Mở rộng sang warehouses, AI features, archived data.

Không để phạm vi rollout chưa phủ được mặc định được public.

## 28. Case study A: view báo cáo vô tình xuất thông tin học viên

### 28.1. Bối cảnh

Đối tác đào tạo cần số lượng học viên hoàn thành theo khóa/quý. Data warehouse lấy dữ liệu từ PostgreSQL; một reporting service có SQL view như sau:

```sql
-- Anti-pattern: view dữ liệu cá nhân, không phải report.
CREATE VIEW learning.partner_learner_export AS
SELECT p.*, c.course_group, c.completed_at
FROM learning.learner_profile AS p
JOIN learning.learning_completion AS c
  ON p.learner_ref = c.learner_ref;
```

Nếu `learner_ref` không unique globally hoặc table multi-tenant, join còn thiếu tenant scope. View trả tất cả thông tin profile, không đúng purpose. Đây là lỗi giả lập, không áp dụng câu lệnh này trên production.

### 28.2. Sự cố khi schema thay đổi

Migration thêm `guardian_phone` vào `learner_profile`. Một ETL job mới thực hiện `SELECT *` từ base table hoặc dựng view mới, vô tình export phone; catalog chỉ đánh dấu email, không có approval cho field mới. Ngay cả khi view cũ ở một engine không tự mở rộng, đường export trực tiếp vẫn có rủi ro. Cần test actual output, không suy từ semantics của wildcard một cách đơn giản.

### 28.3. Phân loại đúng

| Field | Classification | Partner report |
| --- | --- | --- |
| `full_name` | CONFIDENTIAL/PII_DIRECT | DENY |
| `email` | CONFIDENTIAL/PII_CONTACT | DENY |
| `guardian_phone` | CONFIDENTIAL/PII_CONTACT | DENY |
| `learner_ref` | CONFIDENTIAL/LINKABLE_ID | Internal computation only |
| `course_group` | INTERNAL or reviewed | Output field allowed |
| `completed_at` | QUASI_IDENTIFIER | Generalize to quarter |
| `completed_people` | REVIEW_REQUIRED aggregate | Release after privacy/business review |

### 28.4. Biến đổi

```sql
WITH per_person_quarter AS (
    SELECT
        c.tenant_ref,
        c.learner_ref,
        c.course_group,
        date_trunc('quarter', c.completed_at) AS quarter_start
    FROM learning.learning_completion AS c
    WHERE c.tenant_ref = :verified_tenant_ref
      AND c.completion_state = 'FINAL'
      AND c.completed_at >= :approved_start
      AND c.completed_at < :approved_end
    GROUP BY c.tenant_ref, c.learner_ref, c.course_group,
             date_trunc('quarter', c.completed_at)
)
SELECT course_group, quarter_start,
       COUNT(*) AS completed_people
FROM per_person_quarter
GROUP BY course_group, quarter_start;
```

Query giả lập chỉ minh họa dedup theo người/khóa/quý; không có denominator, và có thể cần thêm rules khi một người học nhiều khóa. Report cần business quality check và review small groups/cross-releases trước publish.

### 28.5. Chặn bằng nhiều lớp

1. Column catalog gắn `guardian_phone` ngay trong migration.
2. Reporting DB role không có quyền raw profile fields.
3. Partner reporting query chỉ dùng authorized source/fields.
4. Output schema allowlist và actual CSV/JSON inspection.
5. Candidate private tới khi approved version/audience.
6. Audit export decisions và artifact version; không ghi PII vào log.
7. DLP/egress monitoring phát hiện bất thường.

### 28.6. Kiểm thử

```text
Given: reporting role, approved purpose, learner records
When: query partner report / execute export
Then:
  no raw email/phone/identity fields in output
  reporting role cannot SELECT restricted columns
  records outside verified tenant are absent
  small cohorts trigger disclosure review
  correct completed people count is preserved
  new unmapped columns block release
```

### 28.7. Bằng chứng điều tra

Một incident report cần phân biệt:

- Có đường export raw dữ liệu.
- Có artifact được tạo hay chưa.
- Artifact được gửi/đọc bởi ai theo evidence.
- Phạm vi columns/rows/versions.
- Các bản sao trong warehouse/logs/backups.
- Điều gì chưa quan sát được.

Không kết luận “đối tác đã nhận toàn bộ” chỉ vì view có `SELECT *`; phải có dữ kiện giao nhận.

### 28.8. Bài học

**Schema column classification phải kết nối với SQL projections, DB privileges, downstream lineage và release verification**. Một label ở source không ngăn một service privileged copy dữ liệu thừa nếu không có enforcement và drift tests.

## 29. Case study B: JSONB, trường dẫn xuất và dữ liệu AI

### 29.1. Bối cảnh

`learning.user_activity` chứa `event_payload JSONB` từ mobile app. Một consumer tạo features `last_activity_hour`, `preferred_course` và `support_escalation_flag`. Một dự án chatbot nội bộ index support notes cùng stable learner token. Catalog cũ chỉ đánh dấu `email` nhạy cảm và cho `event_payload` là INTERNAL.

Một bản release AI candidate có:

```json
{
  "learnerToken": "HASH-TEST-017",
  "lastActivityHour": 23,
  "course": "RARE-C99",
  "supportEscalation": true,
  "noteEmbeddingRef": "VECTOR-TEST-021"
}
```

Giá trị synthetic. Record không có email nhưng có stable token, rare course và derived sensitive attribute; có thể linkable.

### 29.2. Vì sao classification ban đầu sai?

- Cột JSONB cho phép dynamic paths và nested PII.
- User activity sequences tạo behavioral fingerprints.
- Stable hash không làm anonymous.
- Derived support escalation là sensitive attribute.
- Vector source notes có thể chứa direct/indirect IDs.
- Model inference logs có thể lưu raw inputs.

### 29.3. Policy và lineage cần bổ sung

```yaml
classification_updates:
  - asset_ref: learning.user_activity.event_payload
    classification: RESTRICTED
    categories: [SEMI_STRUCTURED_PERSONAL_DATA]
    review_state: APPROVED
  - asset_ref: feature_store.support_escalation_flag
    classification: CONFIDENTIAL
    categories: [DERIVED_SENSITIVE_ATTRIBUTE]
    source_refs: [learning.support_ticket.description]
  - asset_ref: vector_store.support_note_embedding
    classification: RESTRICTED
    categories: [MODEL_REPRESENTATION, SOURCE_TEXT_LINKABLE]
    source_refs: [learning.support_ticket.description]
  - asset_ref: analytics.public_course_activity
    classification: REVIEW_REQUIRED
    categories: [AGGREGATED_ACTIVITY]
```

Đây là catalog metadata giả lập. Classification của `public_course_activity` chưa approved, không được suy từ tên có chữ public.

### 29.4. Thiết kế lại pipeline

- Parse/validate known JSON paths tại ingestion.
- Restrict unknown keys, log safe reason codes.
- Không thu raw support notes nếu model không cần.
- Trong restricted ETL, dùng scoped tokens và coarse features.
- Hạn quyền feature store, vector store, prompt context.
- Pre-retrieval ACL cho private RAG.
- Model outputs/classification và logging policy riêng.
- Release review cả QI/linkability/multiple versions.

### 29.5. Negative test

```text
Given:
  Tenant A synthetic support note has canary "A-PRIVATE-CANARY"
  Tenant B asks a similar RAG question
When:
  retrieval and prompt construction run
Then:
  A private chunk is absent from B retrieval and model context
  A canary is absent from B answer and telemetry
  field-classification inventory includes vector metadata
  unknown JSON key does not enter public output
```

Chỉ assert final answer không có canary là chưa đủ: private chunk có thể đã vào model context mà chưa được hiển thị. Kiểm tra trust boundary trước generation.

### 29.6. Deletion/restore

Khi support note được xóa hợp lệ, phải xác minh raw source, features, vectors, indexes, prompt logs, snapshots và model artifacts theo disposition thực tế. Không claim xóa một record làm model unlearn tất cả thông tin. Restore phải reconcile deletion ledger và index pipeline.

### 29.7. Phân biệt người nhận

Một risk model nội bộ có thể cần controlled features theo purpose, nhưng public chatbot chỉ nên có approved FAQ/data. Đừng cố xóa tên khỏi toàn support notes rồi đưa vào cùng public index.

### 29.8. Bài học

**Cột động và dữ liệu dẫn xuất đòi classification theo lineage/ngữ nghĩa**, không thể dựa thuần vào tên, kiểu hoặc việc “đã mã hóa thành vector”.

## 30. Metrics, coverage và đánh giá hiệu lực

### 30.1. Không chỉ đếm số cột được dán nhãn

Một công ty có 100% columns gắn nhãn nhưng mọi service đều dùng superuser và export `SELECT *` thì không phải đã triển khai bảo vệ dữ liệu. Đo hai nhóm:

1. **Governance coverage:** inventory/labels/owners/lineage/review.
2. **Effective controls:** DB privileges, query projection, API output, egress, audit/retention và negative tests.

### 30.2. Metrics có ích

| Metric | Ý nghĩa | Không chứng minh |
| --- | --- | --- |
| `classified_columns_ratio` | Số fields có approved label / discovered | Discovery complete |
| `unknown_columns_count` | Fields chưa phân loại | Chắc chắn không chứa PII |
| `unobservable_schema_count` | Sources scanner không nhìn được | Không có data |
| `new_column_review_age` | Thời gian chờ review | Exposure đã được chặn |
| `column_label_drift_count` | Catalog vs schema khác nhau | Có breach thực |
| `unapproved_downgrade_count` | Nhãn hạ không đúng workflow | Cứ hạ nhãn là có leak |
| `overprivileged_db_roles_count` | Roles có effective access thừa | Tất cả paths đã test |
| `restricted_column_export_attempts` | Yêu cầu xuất field RESTRICTED | Dữ liệu đã được giao |
| `actual_export_contract_failures` | Output chứa fields không duyệt | Tổng số người bị ảnh hưởng |
| `unknown_json_path_count` | Dynamic schema chưa mapped | Không thể classify cả cột |
| `derived_lineage_gap_count` | Outputs thiếu source mapping | Không có copy khác |
| `retention_overdue_asset_count` | Bản sao đến hạn xử lý | Physical erasure đã xong |
| `cross_tenant_access_test_failures` | Ranh giới tenant sai | Duy nhất attack path |
| `unmasked_query_param_log_findings` | PII có trong logs | Toàn hệ thống đã xử lý hết |

### 30.3. Định nghĩa mẫu số

`classified_columns_ratio` chỉ có nghĩa khi biết denominator. Nếu scan chỉ thấy một schema trong sáu schema, 100% của 1/6 vẫn thiếu. Báo:

```text
known columns: 480
approved classified: 440
pending review: 30
unknown: 10
unscanned sources: 2 database connections

known-scope approved ratio: 440 / 480
total-system coverage: NOT ESTABLISHED
```

Tất cả số liệu giả lập. Không trình bày ratio theo known scope thành “toàn doanh nghiệp”.

### 30.4. Risk-weighted prioritization

Trước tiên kiểm các cột:

- RESTRICTED/credentials/identity assets.
- PII_DIRECT đang xuất cho đối tác.
- JSONB/free-text dynamic.
- Data products có public/anonymous access.
- Service accounts có full table SELECT.
- CDC/warehouse/test clones không rõ lineage.
- Cột mới/cột vừa downgrade.

Không để các bảng PUBLIC catalog nhỏ chiếm hết công rà soát trong khi raw learner export chưa được bảo vệ.

### 30.5. Monitoring drift

Trigger theo migration, schema registry changes, data catalog updates, new BI data models và periodic reconciliation. Một scanner “PASS” tuần trước không là bằng chứng một service deploy hôm nay không thêm dynamic field.

### 30.6. Phát hiện false-success

Test khi verifier thiếu quyền thấy ít columns; nếu dashboard vẫn báo 100% reviewed, metrics pipeline sai. Cần trạng thái `UNKNOWN_COVERAGE` và alert, không tính unavailable sources thành zero.

### 30.7. Access review

Định kỳ đối chiếu approved policy với effective DB role memberships, view/function privileges, service connection config, platform admin access và emergency grants. Một lần REVOKE chưa chắc đủ nếu quyền vẫn có qua nhóm khác.

### 30.8. Báo cáo review

```yaml
column_control_review:
  review_ref: REVIEW-TEST-Q4-017
  schema_snapshot_ref: learning-primary-v18
  scanned_sources: [learning-primary, reporting-warehouse]
  unobserved_sources: [legacy-replica]
  critical_findings:
    - classification_missing_for_nested_notes
    - reporting_role_has_raw_table_select
  verified_postconditions:
    - new_export_schema_allowlist_passed
    - old_raw_partner_view_access_revoked
  overall_state: PARTIAL_REVIEW
  next_owner_ref: data-security-reviewer
```

Đây là evidence cấu trúc synthetic. Không chứa raw email/grades; trạng thái PARTIAL không được đổi thành COMPLETED nếu legacy replica chưa được kiểm tra.

## 31. Incident response khi column classification hoặc enforcement thất bại

### 31.1. Tín hiệu

- Cột mới có PII nhưng bị default PUBLIC/INTERNAL.
- Một BI report chứa email/điểm từng học viên dù contract chỉ cho aggregates.
- Service account có full table SELECT ngoài purpose.
- RLS query trả rows của tenant khác.
- Query logs/slow logs lưu raw PII hoặc token.
- JSONB dynamic path chứa giấy tờ mà scanner bỏ sót.
- View materialized vẫn giữ cột nhạy đã bị xóa nguồn.
- Hạ nhãn được áp mà không có reviewer authority.
- AI feature/embedding hoặc test clone chứa data ngoài classification.

Một finding có thể là policy violation, potential exposure hoặc confirmed unauthorized disclosure; phân loại theo evidence chứ không tự kết luận mọi lỗ hổng đã bị khai thác.

### 31.2. Quy trình

```mermaid
flowchart TD
    A["Detect missing/incorrect column classification"]
    B["Scope affected data products, versions and consumers"]
    C["Contain inappropriate reads/exports and new copies"]
    D["Preserve minimum protected evidence"]
    E["Inspect effective DB grants, views, RLS, code paths"]
    F["Trace copies through CDC, warehouse, logs, backups"]
    G["Fix classification + enforcement + transformations"]
    H["Verify permitted and forbidden postconditions"]
    I["Review obligations, recipients and retention"]
    J["Update controls, tests, catalog and incident findings"]
    A --> B --> C --> D --> E --> F --> G --> H --> I --> J
```

Containment có thể là revoke export role, disable public endpoint, restrict report link, rotate credential hoặc pause job, tùy tình huống. Không thu thập thêm PII không cần chỉ để điều tra.

### 31.3. Tránh tự tạo bản sao trong điều tra

Không gửi full affected table qua email/chat “để security xem”. Dùng column refs, source/version, count/asset evidence và restricted case access. Nếu phải giữ samples, đặt scope/TTL/owner/integrity theo incident policy.

### 31.4. Kiểm quyền thực

`GRANT` trên base table chỉ là một phần. Rà soát:

- Direct/inherited grants.
- View owner/invoker semantics.
- SECURITY DEFINER functions.
- RLS policies, owner/bypass roles.
- Application service credentials.
- Warehouse/BI connection accounts.
- Object exports/temporary tables.

Nếu fix chỉ sửa UI masking nhưng direct JDBC path còn full SELECT, incident chưa resolved.

### 31.5. Query/SQL logging spill

Khi secret/PII xuất hiện trong logs, đánh giá sink, retention/replicas, alert/ticket copies và rotate secrets nếu phù hợp. Đừng coi việc disable debug từ giờ là đã xử lý historical leaked values.

### 31.6. Cập nhật label có tác động ngược

Khi một cột được nâng CONFIDENTIAL→RESTRICTED, xác định từ khi nào chứa dữ liệu đó và đã tới những recipients nào. Catalog current label không tự sửa historical exports; có thể cần review incident, revocation, contractual response và retention.

### 31.7. Khôi phục dữ liệu bị xóa nhầm

Nếu policy engine/case study khiến xóa nhầm cột/tài sản ngoài scope, đó là integrity/availability incident. Restore theo authority phải bảo đảm **không tái tạo những records đã được xóa hợp lệ**; reconcile deletion ledger và kiểm tra retained rows.

### 31.8. Đóng incident

Chỉ kết luận sau khi known affected stores, permissions và exports đã được kiểm tra trong phạm vi, các remediation test pass và remaining unknown/copies được ghi. Không tuyên bố “không ai từng đọc” khi audit coverage thiếu.

## 32. Ma trận kiểm thử chấp nhận Column classification

### 32.1. Discovery và catalog

| Test | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| Schema discovery | Bảng/cột được cấp quyền | Inventory chính xác |
| Scanner thiếu quyền | Không nhìn thấy một schema | Coverage UNKNOWN, không PASS |
| New column | `guardian_phone` added | REVIEW_REQUIRED trước export |
| Rename | `email` → `contact_address` | Giữ lineage/classification |
| Drop | Column removed | Historical metadata/retention remain |
| JSONB new key | `identityDocument` added | Conservative classification |
| Uninspectable LOB | Encrypted payload | UNKNOWN/RESTRICTED, không PUBLIC |
| Free text | `grader_comment` chứa PII synthetic | Detection/review |
| False positive | Pattern giả email ở comment kỹ thuật | Reviewer xử lý, có evidence |
| False negative | Alias `contact_key` | Domain/lineage review phát hiện |
| Duplicate catalog ref | Hai cột cùng stable ID | Conflict detection |
| Missing owner | RESTRICTED field không owner | Block release/escalate |
| Unknown taxonomy tag | Không có enum tương ứng | Validation failure |
| Label downgrade | Không có reviewer | Reject/alert |
| Label upgrade | New sensitive content | Downstream review trigger |
| Comment only | `COMMENT ... PII` | Không báo policy enforced |
| Catalog missing | Service không đọc được | Safe fallback theo policy |

### 32.2. PostgreSQL permissions và row-level controls

| Test | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| Column SELECT allowed | Role chỉ được status | SELECT status thành công |
| Column SELECT denied | Role thử SELECT email | Permission denied |
| Table-level grant | Role có SELECT toàn bảng | Phát hiện override/lỗi grant |
| Inherited role | Quyền qua parent role | Review actual effective access |
| Owner/superuser | RLS owner/bypass | Không coi RLS test bằng user khác đủ |
| Tenant A queries B | RLS/ABAC | Không có rows B |
| Cross-tenant join | IDs trùng ở hai tenant | Không ghép records sai scope |
| SET context leaked | Pooled connection reused | Request B không thừa tenant A |
| Custom GUC attacker | Direct DB role tự đặt tenant | Không cho capability bypass policy |
| View broader than base | Definer/invoker semantics | Review và negative test |
| Function returns email | Security-definer function | Caller không bypass |
| Materialized view | Store copy nhạy | ACL/label/retention riêng |
| Wrong verifier RLS | Deleted row bị che | Không báo physical deletion VERIFIED |
| Admin break-glass | Privileged access | Approval/TTL/audit theo policy |

### 32.3. Data minimization và masking

| Test | Input | Kết quả |
| --- | --- | --- |
| SQL SELECT * | Source có nhiều PII | Export bị block/rework |
| Required dependency | `learner_ref` dùng COUNT DISTINCT | Internal use allowed, output absent |
| Query binds | Email trong predicate | Không log raw value |
| UI-only mask | Backend trả full email | API test fail |
| Server view mask | Support user thấy masked | Raw base table vẫn restricted |
| Unknown field | New API property | Output allowlist reject |
| CSV extra column | Serializer thêm `learner_ref` | Actual output validation fail |
| Hash email | Digest xuất partner | Linkability review, không PUBLIC tự động |
| Small cohort | Count 1 | Privacy/disclosure review |
| Multiple releases | Report từng quý | Cross-release risk assessed |
| Password hash | Model training input | Prohibited by purpose policy |
| HMAC mapping | Key vault accessible rộng | Security review fail |
| Encryption | Authorized consumer decrypt | Labels/rights vẫn áp |
| Mask policy outage | Service không lấy rule | Fail-safe output |

### 32.4. Change, downstream và lifecycle

| Test | Tình huống | Kỳ vọng |
| --- | --- | --- |
| Migration v17→v18 | New contact column | Contract/review required |
| Backfill | Email được copy sang alias | Classification propagated |
| CDC full row | Connector emits secrets | Field filtering / restricted channel |
| Warehouse rename | `email` → `crm_contact` | Semantic lineage maintained |
| BI CSV | Private raw field lộ | Egress blocked/incident |
| Feature store | Derived `dropout_risk` | Sensitive output label |
| Vector index | Source note embedding | Restricted lineage/ACL |
| Backup clone | Old raw values | Retention/recovery review |
| Dev clone | Production snapshot copied | No automatic declassification |
| Delete field | Source removed | Downstream copies reconciled |
| Restore backup | Deleted values return | Deletion replay before serving |
| Legal hold | Records require preservation | Restricted use and review |
| Audit spill | Logs have raw PII | Test fail, remediation |
| Release v2 approval | v3 adds PII | Version mismatch blocks |
| External recipient | Audience changed | New approval required |
| Expired approval | Old purpose/role | Deny/re-review |

### 32.5. Negative vs positive tests

Negative tests phải chứng minh actor không có quyền **không** đọc được raw column qua DB/API/view/BI/GraphQL/exports; schema mới không tự xuất; UNKNOWN không tính thành PUBLIC; RLS không bypass. Positive tests phải chứng minh các hành động đúng quyền vẫn hoạt động, ví dụ:

- Người học tự xem thông tin tài khoản của mình.
- Giảng viên xem điểm của lớp được phân công.
- Support xem contact masked trong case hợp lệ.
- Notification worker gửi tới email thuộc mục đích.
- Đối tác tải đúng approved aggregate.
- Records cần giữ hợp lệ không bị xóa nhầm.
- Synthetic fixtures và retention workflows vẫn chạy.

### 32.6. Audit evidence không chứa raw PII

```json
{
  "testRunRef": "COL-CONTROL-TEST-041",
  "schemaVersionRef": "db-schema-v18",
  "roleRef": "reporting_worker",
  "testedColumnRef": "COL-LEARNER-EMAIL-001",
  "method": "NEGATIVE_COLUMN_READ_TEST",
  "expectedOutcome": "DENY",
  "observedOutcome": "DENY",
  "evidenceRef": "RESTRICTED-TEST-EVID-017",
  "rawColumnValuesCaptured": false
}
```

Mẫu synthetic. `DENY` trong một test không chứng minh mọi paths bị deny; evidence phải kèm scope, principal, DB/permission version, method và known limitations.

### 32.7. Kết quả kiểm thử theo trạng thái

```text
PASS: expected postcondition observed in tested scope
FAIL: violating behavior observed
UNKNOWN: verifier lacked coverage/access or source unreachable
REVIEW_REQUIRED: risk/utility/legal authority incomplete
NOT_APPLICABLE: test out of scope with documented reason
```

Không đổi UNKNOWN thành PASS để tổng hợp phần trăm. Nếu unaudited path còn truy cập được, không báo toàn bộ controls đã đạt.

## 33. Những nhầm lẫn thường gặp

| Nhầm lẫn | Tại sao sai | Cách tiếp cận |
| --- | --- | --- |
| “Đã gắn nhãn trong Excel là DB bảo vệ rồi.” | Metadata không enforce | Policy + DB/API controls + tests |
| “SQL COMMENT ON COLUMN là tự masking.” | PostgreSQL comment chỉ là metadata | Views/grants/app masking riêng |
| “Cột không tên email thì không phải PII.” | Alias/JSON/free-text/derived IDs | Content/domain/lineage review |
| “Không tìm thấy PII bằng regex nghĩa clean.” | False negatives, sampling, QIs | Coverage và manual review |
| “Một cột INT không thể là PII.” | Numeric stable learner IDs | Semantic classification |
| “UUID là anonymous.” | Stable account/subject mapping | Linkability + access review |
| “Encrypted column không còn sensitive.” | Decryption/ciphertext metadata, keys | Same lifecycle/authorization |
| “Hash email làm cột PUBLIC.” | Dictionary/linkability risk | Restricted pseudonym policy |
| “Embedding float[] chắc chắn public.” | Semantic inference/metadata | Derived classification |
| “Masked phone là anonymized.” | Partial values có thể link | Audience/risk review |
| “Aggregate luôn public.” | Small-group/differencing | Disclosure assessment |
| “Cột đã drop thì không tồn tại ở đâu nữa.” | WAL/backups/CDC/copies | Lineage/retention/deletion |
| “Staging không cần nhãn dữ liệu production.” | Clone giữ dữ liệu thật | Same sensitivity or reviewed transform |
| “Data type TEXT không cần classification.” | Free-text có PII/secret | Conservative label/scan |
| “JSONB column chỉ có trường cấu hình.” | Dynamic paths chứa personal data | Path policies + unknown fallback |
| “Chỉ phân loại source table là đủ.” | Views/warehouse/export/model copies | Propagated lineage |
| “Derived fields luôn ít nhạy hơn input.” | Risk score/hash/rare aggregates | Output semantic review |
| “Classification = authorization.” | Nhãn không biết actor/purpose | ABAC/RBAC/field policy |
| “Row-Level Security che email.” | RLS lọc rows, không fields | Column grants/views/DTO |
| “Column grants giới hạn mọi role tự động.” | Table grants, ownership, inheritance | Effective privilege tests |
| “Chỉ cần GRANT SELECT một số cột.” | Existing table-level SELECT có thể còn | Revoke/review full graph |
| “Không thấy cột qua information_schema là không có.” | Catalog visibility theo quyền | Authorized inventory + coverage |
| “Chỉ có primary DB cần bảo vệ.” | Replicas/backup/CDCs/warehouses | Inventory source and copies |
| “View masking luôn an toàn.” | Role/definer/RLS/other paths | Test actual SQL semantics |
| “security_barrier tự cho phép truy cập đúng.” | Không là authz policy | Permission and resource checks |
| “Một role admin có thể truy cập mọi dữ liệu thường ngày.” | Least privilege violated | JIT/SoD/case-scoped access |
| “API ẩn field thì DB không đọc field đó.” | ORM/entity hydration | Test generated SQL/DTO |
| “SELECT * chỉ nguy hiểm khi gửi response.” | Raw data có thể vào cache/log/temp | Minimize reads at source |
| “COUNT(*) là xuất mọi cột.” | Count rows, không trả all fields | Hiểu SQL semantics và output risk |
| “Cứ xóa learner_ref sẽ không đếm sai.” | Distinct person dependency | Internal scoped key then aggregate |
| “View được duyệt v2 thì v3 tự an toàn.” | Schema drift/new columns | Version-bound approval |
| “Thêm cột ít dùng không cần review.” | Có thể rò qua wildcard/ETL | CI schema and field gates |
| “Rename cột làm mất phân loại cũ.” | Semantics và dữ liệu vẫn thế | Stable column identity |
| “Scanner có confidence 95% là approved.” | Model score không là authority | Owner review & evidence |
| “Có IAM là không cần data minimization.” | Actor có quyền vẫn có thể đọc thừa | Purpose-bound projection |
| “Đã encrypt at rest là có thể log token.” | Log plaintext/credentials vẫn lộ | No raw secrets in logs |
| “Authn thành công nghĩa là được đọc điểm mọi lớp.” | Resource/tenant/purpose access khác | Fine-grained authorization |
| “CI test một controller bao phủ mọi export.” | BI/JDBC/batch/admin paths còn | Entry-point inventory + E2E |
| “Retention chung cả bảng luôn phù hợp.” | Fields có purpose/hold khác | Field/category lifecycle |
| “SQL DELETE chứng minh physical erase.” | MVCC/WAL/backup semantics | Scoped deletion verification |
| “RLS count=0 là đã xóa dữ liệu.” | Row bị lọc quyền | Authorized verifier/context |
| “Một test PASS chứng minh mọi bản sao đã sạch.” | Scope/coverage giới hạn | Per-target evidence/unknown |
| “Tất cả unknown labels có thể để INTERNAL.” | Unreviewed risk | Conservative classification |
| “Hạ nhãn không cần audit.” | Có thể mở public data | Review approvals and events |
| “Dữ liệu không phải PII thì ai cũng xem được.” | Business secrets/academic risk | Multi-category classification |

## 34. Câu hỏi thường gặp

**Q1. Column classification là gì?** Là xác định tính chất, mức nhạy cảm và quy tắc quản trị của từng cột/trường dữ liệu theo schema, purpose và data flows; không chỉ gắn một tag đẹp trên dashboard.

**Q2. Column classification có tự làm PostgreSQL chặn SELECT email?** Không. Cần GRANT/REVOKE, views, RLS cho rows, application policy và kiểm thử; `COMMENT ON COLUMN` không tự mask hay chặn query.

**Q3. Có nên chỉ phân loại PII?** Không. Secrets, business-confidential data, academic outcomes, support notes, inferred attributes, financial data và security metadata cũng quan trọng.

**Q4. UUID learner ID có cần nhãn không?** Có thể vẫn là stable personal reference/linkable identifier, tùy mapping và người nhận. UUID không mặc nhiên anonymous.

**Q5. Quasi-identifier là gì?** Trường như thời gian, vùng, tuổi, khóa hiếm góp phần xác định cá nhân khi kết hợp hoặc nối nguồn ngoài, dù riêng nó không phải tên.

**Q6. Có thể phân loại toàn JSONB một mức duy nhất không?** Có thể là fallback conservative khi không kiểm soát được nested paths; khi cần chính xác hơn, dùng path-level metadata/validation và hạn unknown keys.

**Q7. Nếu scan không thấy PII, gắn PUBLIC được không?** Không tự động. Có false negatives, dữ liệu chưa scan, indirect identifiers, business secrecy; cần review authority/purpose/audience.

**Q8. Tại sao cột `score_ratio` vẫn nhạy?** Vì nó là kết quả học tập gắn học viên dù đã chuẩn hóa; transformation không tự làm mất sensitive semantics.

**Q9. Hash email có đủ để hạ nhãn không?** Không tự động. Digest có thể dò/so khớp và link records; xét thuật toán, key, mapping, QIs, audience và purpose.

**Q10. Role có column-level SELECT thì có tự bị RLS không?** Column privilege quyết định fields có thể query; RLS quyết định rows và có các ngoại lệ owner/bypass. Cả hai cần cấu hình và kiểm tra phù hợp.

**Q11. RLS có che email trong row được phép không?** Không. Nếu role có quyền đọc email của row, RLS không mask value. Cần column restrictions/view/DTO/masking.

**Q12. Tại sao dùng `information_schema` có thể thiếu cột?** Kết quả chịu visibility/privilege của actor, có giới hạn PostgreSQL-specific metadata. Inventory scanner cần authorized scope và báo coverage.

**Q13. `pg_catalog` có giúp nhận diện PII tự động không?** Chỉ cung cấp structural metadata như type, tên, comments; cần content/domain/lineage review để hiểu nhạy cảm.

**Q14. Có thể dùng COMMENT làm source of truth không?** Với use case đơn giản có thể là marker hữu ích, nhưng comments không enforce, dễ stale và không mô tả hết purpose/approval/retention. Governance lớn thường cần catalog versioned.

**Q15. Table-level GRANT có thể override column restriction không?** Nếu một role vẫn có quyền SELECT toàn bảng (trực tiếp hoặc inherited), việc chỉ cấp thêm SELECT vài cột không thu hẹp quyền đó. Review effective privileges/revokes và test.

**Q16. PostgreSQL view có bảo vệ mọi đường dữ liệu không?** Không. Base table privileges, definer/invoker/RLS, function access, aliases và exports khác cần review. View nên là một lớp.

**Q17. View có masked email thì kết quả anonymous chưa?** Chưa chắc; initial/domain hoặc các QIs vẫn có thể liên kết cá nhân. Cần purpose/risk context.

**Q18. Có nên dùng SELECT * trong repository?** Tránh trong sensitive-purpose projections; kiểm soát fields, query plan, serializers và migration drift. Nhưng đánh giá theo use case thay vì lệnh cấm cú pháp mù quáng.

**Q19. Khi analytics cần COUNT DISTINCT, giữ learner_ref thế nào?** Dùng ID nội bộ trong restricted compute theo purpose và tenant scope, aggregate/dedup trước khi xuất, không đưa ID vào output contract.

**Q20. Vì sao output chỉ có aggregate vẫn REVIEW_REQUIRED?** Small cohorts, overlapping filters, differencing và prior releases có thể tiết lộ membership/attribute.

**Q21. JPA projection có đảm bảo DB không đọc cột nhạy?** Không tuyệt đối. Cần test generated SQL, joins, entity hydration, caching và các data paths khác; physical storage reads còn phụ thuộc engine.

**Q22. `@JsonIgnore` có thay column classification không?** Không. Nó có thể loại field khỏi một serialization path, nhưng không giới hạn DB privileges, logging, CSV/JDBC/BI exports và retention.

**Q23. Nếu thêm cột mới trong migration có cần label ngay?** Nên quản trị trước triển khai hoặc trước release có rủi ro; CI phải phát hiện missing classification/owner/purpose và chặn external egress chưa review.

**Q24. Rename cột thì sao?** Giữ stable identity và lineage, kế thừa classification nếu semantics còn đúng, review nếu nghĩa hoặc nội dung thay đổi.

**Q25. Đã drop cột là xóa xong dữ liệu?** Không tự động. Backups, WAL, replicas, CDC, warehouse, logs và versions có lifecycle riêng.

**Q26. Dữ liệu test clone có cần nhãn?** Có nếu chứa production-derived records. Ưu tiên synthetic data; nếu dùng bản đã biến đổi có review thì áp ACL/retention phù hợp.

**Q27. Có cần audit thay label?** Có với những thay đổi có tác động quyền/sử dụng; ghi actor, old/new classification, reason, reviewer/version/outcome, không copy raw values.

**Q28. Khi classifier mâu thuẫn với data owner thì sao?** Dùng review/conflict policy với evidence và owner; không cho scanner ghi đè nhãn nhạy hoặc mở public tự động.

**Q29. Metadata catalog có thể chứa dữ liệu nhạy không?** Có, asset names, paths, mapping refs và labels tiết lộ hệ thống/dữ liệu; bảo vệ access/edit/retention/audit.

**Q30. Có nên áp cùng retention cho mọi cột trong bảng?** Không mặc định; mục đích và nghĩa vụ có thể khác. Cân nhắc tách lưu trữ/cấu trúc hoặc field-level disposition.

**Q31. Deletion verifier thấy count=0 có chứng minh xóa?** Chỉ trong đúng table/tenant/role/snapshot được kiểm tra; RLS, replica lag, backups và copies có thể làm kết luận rộng hơn không đúng.

**Q32. Vì sao model feature cần classification?** Một derived risk score/embedding vẫn có thể linkable hoặc tiết lộ thuộc tính, kể cả không có email.

**Q33. Khi label được nâng lên RESTRICTED, làm gì với warehouse?** Propagate review, kiểm effective grants/exports, đánh giá historical copies và lifecycle; không chỉ đổi current catalog row.

**Q34. Unknown schema có thể phát hành nội bộ không?** Tùy risk/purpose/authority và fallback policy. Với high-risk external sharing nên require review; không coi UNKNOWN=PUBLIC.

**Q35. Classification coverage 100% đã đủ chưa?** Chỉ có ý nghĩa trong known inventory; còn quyền thực/exports/logs/copies/unknown sources. Đo effective enforcement và coverage song song.

**Q36. Có phải mọi admin đều được đọc toàn bộ restricted columns?** Không mặc định. Dùng least privilege, privileged access workflow, JIT/case approval và audit khi cần.

**Q37. Khi nào cần re-review?** Khi source/schema/JSON paths/transform/recipient, service roles, threat model, retention hoặc model outputs thay đổi; đặc biệt khi hạ nhãn và xuất ra ngoài.

**Q38. Vì sao output contract phải gắn version?** Để tránh approval cũ áp cho file/view/schema mới có thêm field, và để kiểm tra actual artifact đúng thứ đã duyệt.

**Q39. Chỉ có SQL comments và dashboard hiện nhãn màu đã được coi là hoàn thành?** Chưa. Cần mapping tới runtime controls, negative tests, audit và lifecycle.

**Q40. Có thể chứng minh chắc chắn mọi cột nhạy không từng lộ qua database không?** Không có kết luận tuyệt đối từ một scan/test. Phải ghi rõ scope, time, principal, paths, hiệu lực controls, evidence và unknown gaps.

## 35. Bài tập thực hành

Giả sử một learning platform dùng PostgreSQL/Spring Boot, CDC → warehouse/BI, object store, feature store và internal RAG. Data products gồm `learner_profile`, `assessment_result`, `support_ticket`, `auth_session`, `completion_summary`. Sử dụng **dữ liệu synthetic** và môi trường đã được cấp quyền.

### 35.1. Khái niệm, taxonomy và inventory

1. Giải thích column classification khác authorization, masking, retention và RLS thế nào.
2. Thiết kế sensitivity taxonomy với UNKNOWN và các category tags.
3. Phân loại `email`, `password_hash`, `score`, `grader_comment` và `created_at`.
4. Mô tả vì sao `learner_ref UUID` vẫn có thể thuộc PII/linkable ID.
5. Nêu các trường không phải PII nhưng business-confidential.
6. Tạo bảng inventory cho PostgreSQL, views, JSONB, warehouse và test clones.
7. Xác định các trường QI khi kết hợp birth year + course + completion date.
8. Thiết kế column catalog gồm owner, version, classification, purpose, retention.
9. Giải thích vì sao cột UNKNOWN không nên tự xem là PUBLIC.
10. Thiết kế workflow xử lý xung đột giữa scanner và reviewer.
11. Lập review notes cho một cột `support_notes TEXT` không lưu raw PII.
12. Giải thích hạn chế của việc dùng field name pattern để tìm PII.
13. Thiết kế sampling coverage cho nhiều tenant có dữ liệu thưa.
14. Đặt giả thuyết về false negatives của scanner và kiểm tra bằng synthetic data.
15. Tạo một JSONB path policy với unknown-key fallback conservative.

### 35.2. PostgreSQL và query semantics

16. Viết SQL qua `information_schema.columns` để inventory một schema.
17. Viết SQL qua `pg_catalog` để lấy type và column comment.
18. Giải thích vì sao information_schema thiếu cột với scanner role thiếu quyền.
19. Gắn `COMMENT ON COLUMN` chứa catalogRef/classification đúng dạng metadata.
20. Giải thích vì sao COMMENT không làm `SELECT email` trả masked.
21. Cấp chỉ quyền `SELECT(status)` cho một role báo cáo và thu hồi table-level SELECT.
22. Kiểm tra `has_column_privilege` và effective role membership.
23. Viết negative test khi role được đọc bảng qua inherited SELECT.
24. Thiết kế RLS tenant scope và mô tả rủi ro custom session GUC.
25. Giải thích row visibility vs column visibility bằng một truy vấn cụ thể.
26. Kiểm thử role owner/BYPASSRLS không vượt chính sách mục đích.
27. Viết view support chỉ trả fields cần và masked email.
28. So sánh `security_barrier` với `security_invoker` theo tài liệu phiên bản đang dùng.
29. Kiểm thử một SECURITY DEFINER function có thể trả raw email.
30. Phân biệt `SELECT *` và `COUNT(*)` theo semantics/output risk.
31. Viết query aggregate dùng internal `learner_ref` nhưng không xuất ID.
32. Kiểm tra query plan/ORM hydration của một DTO không có email.
33. Đề xuất kiểm soát direct DB/BI access bên ngoài controller.

### 35.3. Application và data contracts

34. Thiết kế Spring Data projection chỉ có `learner_ref/status`.
35. Thiết kế REST response DTO không serialize entity chứa secrets.
36. Viết mô tả policy field access theo actor/tenant/purpose/audience.
37. Giả lập client yêu cầu arbitrary `requestedFields` và test reject unknown fields.
38. Giải thích vì sao dynamic SQL column names không được nối trực tiếp từ request.
39. Viết contract export gồm approvedFields, dataProductVersion và recipient.
40. Thiết kế kiểm tra actual CSV header/output khi helper tự thêm cột.
41. Phân biệt approved v2 và schema v3 có field mới.
42. Thiết kế safe audit khi classification đổi CONFIDENTIAL → RESTRICTED.
43. Kiểm tra logs không ghi raw email, SQL bind values hoặc auth tokens.
44. Thiết kế fallback policy khi classification catalog timeout.
45. Thiết kế separation of duties cho classification downgrade và public release.

### 35.4. Migrations, lineage và lifecycle

46. Lập migration checklist khi thêm `guardian_phone`.
47. Đề xuất cách ổn định columnRef khi rename table.column.
48. Viết pseudo-code CI diff giữa DB schema và approved catalog.
49. Giải thích vì sao drop column chưa xử lý các bản sao CDC/warehouse.
50. Thiết kế lineage cho `email → email_hash → partner_export`.
51. Phân loại `dropout_risk` và `note_embedding` theo inferred sensitivity.
52. Thiết kế retention khác nhau cho contact, academic result và audit metadata.
53. Vẽ backup restore workflow không làm PII đã xóa xuất hiện lại.
54. Thiết kế test production clone được copy vào staging một cách không an toàn.
55. Xác định các exports, temp files, query caches và backups cần inventory.
56. Thiết kế response khi nâng nhãn cột đã từng được public.
57. Giải thích limits của DELETE/UPDATE NULL đối với physical storage.
58. Thiết kế case-scoped deletion verifier không bị RLS che dữ liệu.
59. Giải thích vì sao một model feature không có tên/email vẫn cần classification.
60. Thiết kế consent/purpose review khi chia sẻ cột dữ liệu với partner AI.

### 35.5. Mini-lab tổng hợp

Thực hiện một kịch bản có control evidence rõ ràng:

1. Tạo synthetic PostgreSQL tables `learner_profile` và `assessment_result` trong test DB.
2. Ghi catalog YAML cho toàn bộ columns, kể cả classification UNKNOWN có owner.
3. Thêm column comments dạng reference để so sánh metadata readback.
4. Tạo DB roles `instructor_reader`, `reporting_worker`, `support_reader` với scoped privileges.
5. Tạo view support/email masked và query aggregate completion.
6. Kiểm tra positive cases cho authorized users trong đúng tenant.
7. Kiểm tra negative cases: raw email direct SELECT, other-tenant grades và arbitrary export fields.
8. Thêm `guardian_phone` qua migration; xác minh CI phát hiện unclassified column.
9. Giả lập source mới `profile_metadata JSONB` có synthetic nested PII.
10. Viết/kiểm thử JSON path policies, unknown-key blocking.
11. Tạo derived fields `email_hash` và `dropout_risk`; kiểm tra không tự PUBLIC.
12. Mô phỏng CDC/warehouse copies với lineage references, không dùng production raw.
13. Thử log error path, xác nhận không in synthetic token/email ngoài policy.
14. Đưa một export candidate có extra column vào release gate; kết quả phải DENY.
15. Tạo safe evidence refs cho mọi test và ghi rõ role/schema/policy version.
16. Giả lập restore snapshot trong vùng isolated, reconcile deletion tombstones nếu cần.
17. Đánh giá privacy/utility của aggregate report, nhất là cohort một người.
18. Tổng hợp những gì PASS/FAIL/UNKNOWN, không tuyên bố hệ thống an toàn tuyệt đối.

### 35.6. Tiêu chí đánh giá

Một bài làm đạt khi:

- Catalog có identity, version, owner, categories, purpose, retention.
- Đã xét cả direct/quasi identifiers, secrets, free text, JSON paths và derived fields.
- Có DB grants/RLS/views và service authorization phân biệt row/column/purpose.
- Dùng minimal projections và contracts, kiểm tra actual output.
- Metadata changes được review, audit và kiểm drift cùng migration.
- Có lineage vào warehouse/CDC/model/backup/test copies.
- Có positive/negative tests từ actual principal và env.
- Không dùng status PASS cho unobservable hoặc unknown scope.
- Không ghi raw PII trong audit, CI hoặc tài liệu kiểm thử.
- Không làm sai business semantics hoặc xóa nhầm dữ liệu phải giữ.

## 36. Checklist triển khai Column classification

### A. Phạm vi và thiết kế nhãn

- [ ] Đã định nghĩa sensitivity taxonomy và category tags, gồm UNKNOWN.
- [ ] Đã định nghĩa owner, steward, reviewer, effective schema version.
- [ ] Đã inventory tables, views, materialized views, functions, nested paths.
- [ ] Đã inventory CDC, warehouse/BI, caches, backups, test clones và AI assets.
- [ ] Đã phân biệt PII_DIRECT, PII_QUASI, secrets, derived sensitive và business data.
- [ ] Đã review multi-column combinations, rare groups và linkability.
- [ ] Đã gắn purpose/action/audience/retention refs với classification.
- [ ] Không xem detector confidence là approved label.
- [ ] Có conflict resolution và reasons/evidence cho manual overrides.
- [ ] Có policy bảo vệ khi classification UNKNOWN hoặc catalog offline.

### B. PostgreSQL metadata và privileges

- [ ] Introspection dùng đủ quyền để biết scope, ghi rõ unobservable sources.
- [ ] Không dựa vào name/type/COMMENT làm bảo đảm content sạch.
- [ ] Có mapping catalog ổn định qua rename/migration.
- [ ] Có inventory direct/inherited table/column grants và role membership.
- [ ] Đã kiểm thử column SELECT bằng actual DB user/connection.
- [ ] Đã xem views, function privileges, owner/definer semantics.
- [ ] Đã xem RLS policies, bypass/owner behavior và write policies khi liên quan.
- [ ] Custom tenant/session context được xác minh từ server, không client.
- [ ] Pooled connections không giữ tenant/security context cũ.
- [ ] Không khẳng định RLS tự masking columns.
- [ ] Không khẳng định COMMENT tự tạo access policy.
- [ ] Có privileged break-glass path được audit và giới hạn.

### C. Source minimization và runtime

- [ ] API/report không dùng raw entity/SELECT * nếu không cần.
- [ ] Query projection theo approved output contract và kiểm actual SQL.
- [ ] Join/filter/group dependencies được xử lý trong trusted boundary.
- [ ] Không đưa raw IDs/scores/email vào partner reports nếu không cần.
- [ ] DTO/serializers/GraphQL fields được authorize và tested.
- [ ] Các dynamic field names được map từ trusted allowlist.
- [ ] Masking áp tại boundary phù hợp, không chỉ UI.
- [ ] Tokenization/HMAC không bị coi tự động anonymous.
- [ ] Secrets bị loại khỏi logs/metrics/traces/exports.
- [ ] Với aggregates, đã đánh giá small-cell/differencing.
- [ ] Có các quyền riêng cho notification, support, reporting và grading.
- [ ] Có negative tests cross-tenant và unauthorized field access.

### D. Schema change và lineage

- [ ] Migration thêm trường bắt buộc classification/owner/purpose review.
- [ ] Rename giữ lineage và effective classification.
- [ ] Hạ nhãn nhạy cần authority/reason/audit/reassessment.
- [ ] CI phát hiện unknown physical columns và unmapped JSON keys.
- [ ] Schema drift không được biến thành PUBLIC default.
- [ ] Backfills/ETL có policy và không log raw copied values.
- [ ] Classification propagated tới derived/view/warehouse/AI assets.
- [ ] Model predictions/embeddings được đánh giá theo inferred content.
- [ ] Release approval gắn schema/output fields/artifact version/audience.
- [ ] Có rollback/recovery khi migration hoặc policy change thất bại.

### E. Retention, deletion, audit và test data

- [ ] Mỗi data category có retention/hold decision phù hợp.
- [ ] Source deletion có downstream copies/backup reconciliation.
- [ ] Không coi SQL DELETE là physical media sanitization guarantee.
- [ ] Audit classification, grants, exports và policy overrides bằng safe metadata.
- [ ] Không ghi SQL bind PII, raw error values hoặc credential trong logs.
- [ ] Staging/QA clones dùng synthetic ưu tiên hoặc reviewed transformation.
- [ ] Test artifacts có owner, access, TTL và cleanup.
- [ ] Deletion verifier đủ quyền và không bị RLS tạo false zero.
- [ ] Restore test không tái tạo dữ liệu đã xóa hợp lệ.
- [ ] BI extracts/exports có đúng recipient, permissions và retention.

### F. Kiểm chứng và vận hành

- [ ] Có schema/catalog coverage metrics với mẫu số rõ ràng.
- [ ] Có trạng thái UNKNOWN khi scanner/DB/source không quan sát được.
- [ ] Test direct DB, view, API, GraphQL, BI, batch và CDC paths.
- [ ] Test actual output schema/bytes, không chỉ policy decisions.
- [ ] Test table-level grants không vượt column restrictions.
- [ ] Test RLS, role inheritance, definer paths và tenant switching.
- [ ] Test unknown fields, JSON paths, migrations và schema drift.
- [ ] Test masking, logging, trace/error paths và sensitive vectors.
- [ ] Test positive business flows (self-service/instructor/support/reporting).
- [ ] Có alerts/risk reviews cho field mới, hạ nhãn, overprivilege và leakage.
- [ ] Có case-scoped incident playbook và protected evidence.
- [ ] Báo cáo cuối cùng nêu rõ **đã kiểm tra gì, trong phiên bản/đường truy cập nào, có gì chưa thể xác minh**.

## 37. Ghi nhớ

**Column classification là bản đồ về tính nhạy cảm, mục đích và vòng đời của trường dữ liệu; nó không tự biến thành quyền truy cập, masking hay xóa vật lý chỉ vì được gắn vào cột.** Một mô hình đủ mạnh phải nhận diện cả direct identifiers, quasi-identifiers, secrets, free-text/JSONB, các kết quả học tập, trường dẫn xuất, views, warehouse/BI và features/embeddings dùng cho AI.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, chuỗi thực hành cốt lõi là **kiểm kê schema và data flows → phân loại theo nghĩa của từng cột/path với owner/version/evidence → gắn purpose/retention/lineage → kiểm soát DB grants, RLS và role-specific views/DTOs → chỉ đọc/xuất những fields cần thiết → bảo vệ metadata và logs → review schema changes, copies và derived outputs → kiểm thử effective privileges và actual output → xử lý retention/deletion/restore → giám sát drift, incident và re-review**.

Những nguyên tắc quan trọng nhất: **UNKNOWN không phải PUBLIC; hash/token không tự vô danh; RLS không thay column restrictions; COMMENT không tự enforce policy; source table không phải bản sao duy nhất; và “đã pass kiểm tra” chỉ có nghĩa trong phạm vi thực sự được kiểm chứng**. Khi người học giữ được các ranh giới này, column classification sẽ trở thành một phần hữu ích của data protection thay vì một bảng nhãn không được thực thi.

**Tài liệu tham khảo định hướng:** PostgreSQL documentation về `information_schema`, `pg_catalog`, comments, GRANT/REVOKE, Row-Level Security, views và transaction/backup semantics; Spring Security, Spring Data JPA projections và Spring Boot logging; OWASP Authorization, Logging và Data Protection Cheat Sheets; NIST Privacy Framework cùng các hướng dẫn data classification/minimization/retention; tài liệu chính thức của CDC/warehouse/BI/vector store/AI provider đang sử dụng. SQL, Java, YAML, JSON, Mermaid, IDs và policies trong bài là **ví dụ minh họa dùng cho học tập**, không phải cấu hình production, bằng chứng tuân thủ hay ý kiến pháp lý. Trước khi triển khai, cần xác minh phiên bản công nghệ, actual grants, trust boundaries, dữ liệu thật, requirements và quyền của người dùng.
