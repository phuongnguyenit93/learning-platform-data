# Sensitive column discovery: phát hiện cột dữ liệu nhạy cảm trong cơ sở dữ liệu

**Sensitive column discovery** là quy trình **tìm, lập danh mục, đánh giá và theo dõi những cột/trường trong hệ quản trị dữ liệu có khả năng chứa thông tin cần được bảo vệ**. Quy trình này sử dụng nhiều tín hiệu: tên và kiểu cột, schema/constraint, mô tả metadata, hợp đồng dữ liệu, nguồn và đích của luồng dữ liệu, mẫu giá trị được kiểm soát, bộ phân loại/DLP, hiểu biết của data owner và bằng chứng về mục đích sử dụng. Đầu ra không chỉ là danh sách “cột có chữ `email`”, mà là **quyết định phân loại có phạm vi, phiên bản, độ tin cậy, owner và hành động bảo vệ tương ứng**.

Bài thuộc chương **Database** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`: thiết kế chính sách phân loại và tối thiểu hóa dữ liệu, từ kiểm kê, gắn nhãn nhạy cảm đến mục đích sử dụng và phạm vi chia sẻ; áp dụng **masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời**. Vì vậy, phát hiện cột nhạy cảm phải gắn với **quyền truy cập thực tế, query/DTO projection, dữ liệu dẫn xuất, việc lưu giữ và kiểm chứng xóa**, không dừng ở một report quét schema.

> **Nguyên tắc:** Metadata discovery tạo *ứng viên*, content discovery tạo *tín hiệu*, còn **classification decision** phải dựa trên dữ liệu, mục đích, bối cảnh, provenance và người chịu trách nhiệm. Không mặc định cột chưa phát hiện là an toàn, không lấy toàn bộ giá trị thật ra ngoài chỉ để chứng minh nó nhạy cảm, và không coi “đã gắn nhãn” là “đã chặn mọi đường đọc”.

**Mục tiêu học tập:** Sau bài này, người học có thể lập inventory table/column/view/JSON path; nhận diện direct identifiers, quasi-identifiers, financial data, secrets, free text; thiết kế quét metadata trước, lấy mẫu tối thiểu sau; bảo vệ quyền của scanner và mẫu dữ liệu; hiểu false positive/negative và coverage gaps; tạo catalog/label decision có version; xây workflow CI/CD, drift/review; áp masking, RBAC/ABAC, RLS và projection đúng lớp; kiểm soát log/CDC/warehouse/backup; thực hiện PostgreSQL SQL, policy YAML, Java/Spring Boot pseudocode, kiểm thử âm tính, case study và checklist.

**Giới hạn ví dụ:** Tên service, SQL, chính sách, ngưỡng, quyền, thời hạn và cách phát hiện dưới đây là **mẫu giáo dục**, không phải quy định pháp lý hay cấu hình production của một cơ sở dữ liệu cụ thể. PostgreSQL, SQL Server, Oracle, MySQL, các managed databases và data warehouses có metadata/catalog, đặc tính sampling, permissions, masking và audit khác nhau theo phiên bản. Không suy một query đang chạy ở PostgreSQL có thể áp nguyên xi cho mọi backend; không dùng dữ liệu khách thật nếu synthetic/test data đủ kiểm chứng.

## 1. Vì sao phải phát hiện cột nhạy cảm thay vì chỉ bảo vệ bảng?

Một bảng `orders` có thể chứa mã đơn, số tiền, trạng thái giao, điện thoại giao hàng và ghi chú hỗ trợ. Chúng **không có cùng mục đích, mức nhạy cảm hoặc retention**. Nếu hệ thống bảo vệ cả bảng bằng một role duy nhất, những người chỉ cần xem doanh thu có thể vô tình được đọc số điện thoại; nếu xóa toàn bảng khi contact hết mục đích, hóa đơn hợp lệ cũng mất.

**Sensitive column discovery** trả lời những câu hỏi cụ thể:

1. Cột nào chứa **thông tin trực tiếp hoặc gián tiếp định danh cá nhân**?
2. Cột nào chứa **credential, secret, token hoặc tham chiếu có thể cấp quyền**?
3. Cột nào chứa thông tin **tài chính, giao dịch, hợp đồng** cần phân quyền khác?
4. Cột nào là **free text/JSON/blob**, có thể chứa dữ liệu mới hoặc lẫn loại nhạy cảm?
5. Cột nào được **ETL, CDC, export, cache, logging, BI hoặc AI indexing** sao chép?
6. Ai thực sự cần **xem raw**, ai chỉ cần mask/hint/aggregate, ai không cần trường đó?
7. Các cột có **trigger retention** khác nhau có bị lưu cùng một row/snapshot không?
8. Khi schema thay đổi, nhãn và policy nào có nguy cơ **không theo kịp**?
9. Scanner có **đủ quyền quan sát**, hay kết luận “0 findings” là do quyền thiếu?
10. Kết quả đã được biến thành **thực thi tại database/API/export layer** chưa?

**Đích cuối là giảm dữ liệu phơi lộ**, không tối đa số kết quả match regex.

## 2. Phân biệt database discovery, classification, control và deletion

| Bước | Câu hỏi | Đầu ra | Không tự chứng minh |
| --- | --- | --- | --- |
| **Inventory** | Có database/schema/table/column nào? | Asset/column references, owners, versions. | Cột thực sự lưu PII hay chưa. |
| **Candidate discovery** | Tên/kiểu/schema/lineage có dấu hiệu nhạy cảm? | Candidate + reasons. | Dữ liệu thực tế mang loại nào. |
| **Content profiling** | Có mẫu giá trị phù hợp pattern/semantic category không? | Bounded metrics, confidence và coverage. | Quét mọi row hay classifier tuyệt đối đúng. |
| **Classification decision** | Nhãn chính thức và purpose/owner/retention? | Approved decision theo version. | IAM/masking/retention đã áp. |
| **Control binding** | Policy nào cho read/export/backup? | PEP/IAM/query/ETL obligations. | Mọi đường bypass đã được chặn. |
| **Effective verification** | Truy cập thực có đúng scope không? | Test/evidence có giới hạn. | Mọi bản copy bên ngoài đã thu hồi. |
| **Lifecycle review** | Field còn cần giữ, có hold/copy không? | Retention/deletion decision. | API DELETE trên primary đã xóa mọi bản lịch sử. |

Một cột đã được gắn `RESTRICTED` nhưng analyst có quyền `SELECT *` và export qua warehouse raw landing vẫn là **lỗi thực thi**, dù metadata report đầy đủ.

## 3. Những loại dữ liệu cần tìm: direct, quasi, bí mật và free text

| Nhóm | Ví dụ cột | Tác động cần đánh giá |
| --- | --- | --- |
| **Direct identifiers** | `email`, `phone`, `full_name`, `government_id`. | Liên kết trực tiếp với con người, cần hạn chế mục đích. |
| **Quasi-identifiers** | `birth_year`, `postal_code`, `device_model`, `event_time`. | Có thể tái nhận diện khi join, kể cả mỗi cột không đủ. |
| **Linkable internal IDs** | `customer_ref`, `session_ref`, `account_ref`. | Pseudonym không tự là anonymous nếu mapping còn. |
| **Financial/transaction** | `balance`, `invoice_number`, `payment_reference`. | Cần phân quyền/chứng từ và xử lý theo nghĩa vụ. |
| **Secrets/authentication** | `api_key`, `password_hash`, `access_token`, `cookie_value`. | Có thể gây chiếm quyền hoặc tấn công offline khi lộ. |
| **Sensitive business context** | `contract_terms`, `fraud_flag`, `support_case`. | Tiết lộ hoạt động nội bộ hoặc ngữ cảnh cá nhân. |
| **Unstructured content** | `notes`, `description`, `request_payload`, `ocr_text`. | Dễ mang PII/secret ngoài schema dự kiến. |
| **Nested/semistructured** | `event_json`, `metadata_jsonb`, `attributes`. | Key/path mới có thể không được metadata scanner phát hiện. |
| **Large binary/object refs** | `document_bytes`, `attachment_uri`, `blob_ref`. | Nội dung trong file/object bên ngoài, link có thể chứa bearer token. |
| **Derived features** | `risk_score`, `profile_segment`, `embedding_vector`. | Có thể suy ra hành vi/nhóm người, cần context riêng. |
| **Audit/log-like columns** | `raw_request`, `trace_payload`, `sql_parameters`. | Nhân dữ liệu nguồn ra hệ quan sát. |

**Không phải mọi cột cùng tên đều cùng rủi ro.** `token_count` của phép tính AI không phải API token; `account_id` có thể là internal business reference hoặc định danh có thể liên kết; `notes` có thể chứa nội dung vô hại hoặc PII. Category còn phụ thuộc **giá trị, mô tả nghiệp vụ, khả năng liên kết, quyền, mục đích và nơi dữ liệu đi tiếp**.

## 4. Database asset graph: không chỉ bảng vật lý

Phạm vi discovery phải được định nghĩa rõ và bao gồm những đối tượng thực sự chứa hoặc làm lộ dữ liệu:

- **Schemas, databases, tables, columns**, partitioned tables, partitions, foreign tables và extensions trong phạm vi được duyệt.
- **Views và materialized views** (kể cả view thực thi quyền đặc biệt).
- **Generated/computed columns**, expressions, triggers, stored procedures/functions và result sets.
- **JSON/JSONB, XML, arrays, nested records**, dynamic properties và user-defined types.
- **Indexes, full-text search, materialized extracts**, những bản có thể lưu representation/snapshot.
- **Staging/temp tables, ETL landing zones**, retry/DLQ snapshots và import buffers.
- **Read replicas, logical subscribers, CDC topics**, warehouse, BI tables và cache.
- **Backups/snapshots/PITR, test clones, archived exports**, external file/object storage.
- **Row-level data access paths**, database APIs và service DTOs có field projection riêng.

### Bản đồ mối quan hệ

```mermaid
flowchart TD
    SRC[("Source DB: schema + records")] --> COL["Column inventory and metadata"]
    SRC --> SAM["Approved bounded profiling"]
    COL --> DET["Candidate detector"]
    SAM --> DET
    LIN["Lineage / ETL / CDC / exports"] --> DET
    DET --> REV["Data owner classification review"]
    REV --> CAT[("Versioned column catalog")]
    CAT --> POL["Purpose / retention / sharing policies"]
    POL --> API["Query/DTO projection + ABAC/RLS/field masking"]
    POL --> PIPE["ETL/export/download constraints"]
    POL --> LIFE["Retention/deletion/copy controls"]
    API --> AUD[("Minimal verification audit")]
    PIPE --> AUD
    LIFE --> AUD
    AUD --> DRIFT["Schema and copy drift reconciliation"]
    DRIFT --> CAT
```

**Lưu ý:** Phát hiện cột nhạy cảm trong PostgreSQL **không tự đồng nghĩa đã quét bản raw trong warehouse, archive hay file export**. Cần data lineage và owners cho từng target, với trạng thái `VERIFIED` hay `UNKNOWN` rõ ràng.

## 5. Chọn granularity phát hiện: schema, column, JSON path, record

| Granularity | Dùng cho | Điểm mù |
| --- | --- | --- |
| Database/schema | Phạm vi, owner, môi trường, IAM boundary. | Có thể chứa data classes khác nhau. |
| Table/view | Sensitivity floor, access group, retention class. | Không phân biệt field cần và không cần. |
| Column | Email, phone, payment ref, ID, free text. | Một cột JSON/text có nhiều category cùng lúc. |
| JSON path | `payload.contact.phone`, `attributes.auth.token`. | Paths thay đổi, nested arrays, keys không ổn định. |
| Record/tenant | Hạn chế người nhận/retention theo hồ sơ. | Metadata scan không tự thể hiện row-level access. |
| Field value/fragment | DLP tự động nhận mẫu trên nội dung. | Chi phí, false positives, privacy exposure khi scan. |
| Downstream artifact | Export CSV/PDF/Office, object copy. | Nhãn nguồn không bảo đảm final artifact không có hidden data. |

**Nhãn cấp bảng** thường là mức sàn cho storage/IAM; **nhãn cột/path** mới giúp API quyết định mask/omit; **điều kiện record/tenant** vẫn cần để không trả dữ liệu người khác. Không dùng classification làm thay tenant authorization.

## 6. Lập inventory cột: metadata-first là mặc định an toàn

Đọc catalog/schema thường ít rủi ro hơn SELECT toàn dữ liệu, nhưng metadata cũng có thể nhạy cảm. Chu kỳ discovery an toàn:

1. Lấy **scope được phê duyệt**: account/cluster/database/schema/table, tenant và environment.
2. Kiểm quyền **metadata read** theo owner; tránh superuser nếu không cần.
3. Enumerate table/column names, data types, nullability, constraints, comments, indexes liên quan.
4. Liên kết với **schema registry, ORM mapping và data contract** khi được cung cấp hợp lệ trong workflow.
5. Đánh dấu **ứng viên** bằng naming/type/semantic rules, không gán verdict cuối.
6. Lập danh sách cột thiếu owner, nhãn, purpose, retention hoặc scan coverage.
7. Chỉ yêu cầu **content sample** cho ứng viên chưa đủ bằng chứng và có authorization.
8. Lưu findings dạng **opaque asset/column ref, category, reason, confidence, coverage**, không sao chép raw values.
9. Owner/reviewer xác nhận, ràng buộc version rồi kích hoạt control.
10. Theo dõi drift/DDL/data change và re-run theo mức độ rủi ro.

### Vì metadata cũng cần bảo vệ

Tên `vip_customer_watchlist`, `fraud_investigation_notes` hay một comment chứa cấu trúc payment có thể tiết lộ ngữ cảnh nghiệp vụ. Database catalog, query logs, schema diffs và migration plan có thể được xuất sang CI/CD/SaaS; không tùy tiện đưa DDL hay comments vào ticket công khai.

## 7. PostgreSQL: lấy danh mục column từ information_schema

`information_schema.columns` hữu ích khi kiểm tra table/view columns có thể nhìn thấy từ current identity. Kết quả có thể **bị giới hạn bởi privileges của caller**; không suy không thấy là không tồn tại.

```sql
-- Metadata-only discovery. Bind approved schemas on the caller side.
-- information_schema visibility depends on the querying role.
SELECT
    c.table_catalog,
    c.table_schema,
    c.table_name,
    c.column_name,
    c.ordinal_position,
    c.data_type,
    c.udt_name,
    c.is_nullable,
    c.column_default,
    c.is_generated
FROM information_schema.columns AS c
WHERE c.table_schema = :approved_schema
ORDER BY
    c.table_schema, c.table_name, c.ordinal_position;
```

**Cẩn trọng:**

- `column_default` có thể chứa literal/đường dẫn hoặc thông tin cấu hình; chỉ xuất nếu có mục đích, và không ghi raw default có secret vào audit rộng.
- Kết quả có thể bao gồm view hoặc những cột với quyền khác nhau; chỉ là **discovery surface**, không phải chứng nhận coverage cho mọi object/role.
- `data_type` có thể là `USER-DEFINED`, array, domain hoặc text; cần `udt_name` và metadata tùy backend nếu muốn hiểu rõ.
- Một cột kiểu `text` có thể chứa email, JSON string, base64 hoặc chỉ mã trạng thái; type không xác định nội dung.
- Metadata không phát hiện tất cả **dynamic SQL, JSON paths và file/blob contents**; phải mở rộng theo lineage/purpose.

### Phân biệt catalog, privileges và data-plane

Người có quyền đọc catalog chưa chắc có `SELECT` trên cột; người có `SELECT` trên bảng qua một role khác có thể đọc dữ liệu dù discovery service không thấy hết do scope/identity khác. Hãy đo **discovery coverage** riêng với **effective access review**, không nhập làm một.

## 8. PostgreSQL: pg_catalog cho object type, comment và generated columns

Trong PostgreSQL, `pg_catalog` cung cấp thông tin phong phú hơn nhưng đòi hỏi hiểu **visibility, system objects, dropped columns, inherited/partition metadata**.

```sql
-- Metadata-only; scoped to one approved schema.
-- Do not log raw column comments by default.
SELECT
    n.nspname AS schema_name,
    c.relname AS relation_name,
    c.relkind AS relation_kind,
    a.attname AS column_name,
    a.attnum AS column_position,
    format_type(a.atttypid, a.atttypmod) AS formatted_type,
    a.attnotnull AS not_null,
    a.attgenerated AS generated_kind,
    pg_catalog.col_description(c.oid, a.attnum)
      AS column_comment
FROM pg_catalog.pg_namespace AS n
JOIN pg_catalog.pg_class AS c
  ON c.relnamespace = n.oid
JOIN pg_catalog.pg_attribute AS a
  ON a.attrelid = c.oid
WHERE n.nspname = :approved_schema
  AND c.relkind IN ('r', 'p', 'v', 'm', 'f')
  AND a.attnum > 0
  AND NOT a.attisdropped
ORDER BY n.nspname, c.relname, a.attnum;
```

**Giải nghĩa `relkind` phổ biến:** ordinary table `r`, partitioned table `p`, view `v`, materialized view `m`, foreign table `f`. Một inheritance/partition tree có thể khiến cùng logical column xuất hiện tại parent/child; thiết kế registry theo **stable relation identity/version** và tránh đếm nhiều lần như các độc lập không liên quan.

**Giới hạn:** Query trên không chứng minh reviewer có quyền đọc từng hàng; `pg_catalog` có thể hiển thị metadata khác `information_schema`. `col_description` được đọc để lấy signal, không nên tự động xuất nguyên văn nếu comments có dữ liệu nhạy cảm. Generated columns vẫn có thể ghi chứa dữ liệu nhạy cảm dù không phải field người dùng nhập.

## 9. Candidate detection dựa trên tên, kiểu và schema

Tên có thể mang gợi ý: `email`, `mobile`, `national_id`, `birth_date`, `access_token`, `card_last4`, `payload`. Nhưng tên sai lệch và bối cảnh khác nhau dẫn đến false positive.

### Regex metadata-only cho cột ứng viên

```sql
-- PostgreSQL example: name signal, NOT a final classification.
SELECT
    table_schema,
    table_name,
    column_name,
    data_type
FROM information_schema.columns
WHERE table_schema = :approved_schema
  AND column_name ~* '(^|_)(email|phone|mobile|dob|birth|address|passport|token|secret|password|ssn|payload|note)(_|$)'
ORDER BY table_name, column_name;
```

**Ví dụ false positives:** `token_count` không phải `access_token`, `service_address` có thể chỉ là host URL, `mobile_app_version` không phải số điện thoại, `invoice_number` là business reference chứ không mặc nhiên government ID.

**Ví dụ false negatives:** `x1`, `attr_13`, `external_ref`, `value`, `blob`, `note` hoặc tên ngôn ngữ khác vẫn chứa PII. Khi mã nguồn ORM hoặc ETL đặt tên khác schema, phải dùng data contract và owner review.

### Signal hierarchy

- **Tên và type:** nhanh, ít động vào dữ liệu, precision không chắc.
- **Constraints/comment/catalog tags:** giúp hiểu ý định, có thể lỗi thời/không đáng tin.
- **Lineage/foreign key:** một `external_ref` join tới customer table có thể là identifier.
- **Value pattern/semantic classifier:** evidence về nội dung, có privacy cost và FP/FN.
- **Owner-approved purpose:** quyết định nhãn và xử lý, không chỉ dựa regex.

Không dùng `sensitivity=PUBLIC` chỉ vì cột không match tên.

## 10. Constraints, relationships và lineage có thể làm lộ độ nhạy

Thông tin có thể trở nên nhạy cảm **do khả năng join**, dù giá trị không chứa tên/phone.

| Signal | Tình huống | Hướng đánh giá |
| --- | --- | --- |
| Foreign key tới customer/account | `actor_ref` là mã nội bộ. | Linkable identifier, tenant/access controls. |
| Unique constraint | `external_id` có thể định danh ổn định. | Identifiability, scope, analytics joins. |
| Index trên free text | Có full-text index chứa support notes. | Search index là bản dẫn xuất cần quyền/retention. |
| Generated column từ JSON | `user_email` chiết từ payload. | Copy classification theo source path; version/triggers. |
| Hash/pseudonym | `email_sha256` có thể so sánh/tra cứu. | Unsalted deterministic hash không chứng minh anonymous. |
| Embedding/feature | `customer_vector` chứa representation từ notes. | Assess inference/linkage, export purpose. |
| Event correlation | `trace_ref` liên kết nhiều services. | Re-identification và log access controls. |
| Partner reference | `loyalty_member_ref` giải mã qua đối tác. | Recipient, contract và sharing policy. |

**Bảo mật không chỉ nằm trong bytes của một cột**: mapping table, access permissions và các dataset ghép nối có thể làm một reference trở nên định danh được.

## 11. JSON/JSONB, arrays và nội dung không có schema cố định

Một cột `details JSONB` có thể chứa:

```json
{
  "event_type": "shipment_updated",
  "contact": {
    "phone": "+00-000-000-demo"
  },
  "context": {
    "customer_ref": "opaque-demo-17"
  }
}
```

Đây là **dữ liệu tổng hợp dùng cho minh họa**, không phải PII thật. Metadata chỉ cho biết kiểu JSONB, không thấy `contact.phone` hoặc các key sinh ra động.

### Phương án discovery cho nested data

1. Đọc schema/JSON Schema/data contract nếu có và đáng tin.
2. Đánh dấu **nested structure inventory**; liệt kê key/path categories mà không cần giữ value.
3. Dùng **bounded profiling** được duyệt để xác định key xuất hiện trong mẫu, tần suất và loại dữ liệu.
4. Có guard cho **nested arrays, object depth, file refs, fields do user tự đặt**.
5. Nếu scanner chỉ xem top-level, ghi `NESTED_PATHS_UNVERIFIED`, không “scan clean”.
6. Bind classification tới **document path/version**, cân nhắc dynamic fields và mixed categories.
7. Khi field mới được thêm, CI/ETL contract phải **re-review** trước khi raw export.
8. Tránh đẩy toàn bộ JSON values sang logging/LLM/tool ngoài scope để tự phân loại.
9. Một object JSON có thông tin nhiều cá nhân/tenant khác nhau cần authorization granular hoặc tách data model.
10. Nếu không thể enforce field masking trên JSON store, dùng **trusted projection API** hoặc tách restricted data.

### Example query (synthetic/test scope)

```sql
-- Never use a client-supplied JSON path to bypass field authorization.
-- Example against a synthetic table in an approved test schema:
SELECT
    count(*) AS inspected_rows,
    count(*) FILTER (
        WHERE jsonb_typeof(payload -> 'contact') = 'object'
    ) AS contact_object_rows,
    count(*) FILTER (
        WHERE (payload -> 'contact') ? 'phone'
    ) AS phone_key_rows
FROM demo_synthetic_events
WHERE created_at >= :approved_window_start
  AND created_at < :approved_window_end;
```

**Giới hạn:** Query đếm key không chứng minh phone là số thật, không thấy key khác hoặc giá trị nested sâu; với dataset nhỏ/count hiếm vẫn có thể suy thông tin. Không chạy full scan production qua “đếm thôi” mà không có scope/performance/privacy review.

## 12. Metadata-only, bounded sampling và deep scanning: ba mức rủi ro

| Mức | Cách làm | Kết quả phù hợp | Rủi ro |
| --- | --- | --- | --- |
| **M0 – Metadata only** | Catalog schema, names, types, constraints, owners. | Candidate inventory, drift detection. | Comments/identifiers có thể nhạy cảm; bỏ sót nội dung. |
| **M1 – Bounded profiling** | Chạy aggregate/pattern trên mẫu có scope và quyền. | Category likelihood, null/format rates. | Read load, inference, sampling bias, permissions. |
| **M2 – Restricted deep inspection** | Scan dữ liệu nhạy cảm hoặc file/blob thực sự khi có căn cứ. | Validation cho high-risk unknowns. | Rò qua findings, logs, scanner buffer hoặc vendor. |

**Không nhảy thẳng M2** chỉ vì muốn tăng recall. Ưu tiên tín hiệu từ metadata/lineage/owner và dùng **least intrusive evidence** đủ để quyết định.

### Sampling khác giới hạn chi phí chắc chắn

`TABLESAMPLE` ở PostgreSQL có đặc tính phương pháp block/row và sampling bias; một query có thể đọc nhiều hơn dự kiến để đạt mục tiêu. `LIMIT` đặt sau phép tính tổng hợp không tự giới hạn số dòng aggregate được xét. Production scans cần **cost plan, timeout, statement/resource budgets, maintenance windows và kỹ thuật theo backend** chứ không chỉ “thêm LIMIT 100”.

## 13. Mẫu truy vấn profile có giới hạn: không trả raw values

Ví dụ chỉ chạy trên **synthetic table hoặc scope có phê duyệt**; nó trả counts thay vì dump PII. Có thể sử dụng `TABLESAMPLE` trong một workflow đã được kiểm capacity và phân quyền.

```sql
-- PostgreSQL demonstration on a SYNTHETIC table.
-- System sampling is approximate and does not guarantee fixed row counts.
WITH sampled AS (
    SELECT
        delivery_phone,
        delivery_email
    FROM demo_synthetic_orders
         TABLESAMPLE SYSTEM (1) REPEATABLE (37)
)
SELECT
    count(*) AS sampled_rows,
    count(*) FILTER (
        WHERE nullif(btrim(delivery_phone), '') IS NOT NULL
    ) AS nonblank_phone_rows,
    count(*) FILTER (
        WHERE delivery_email ~* '^[^[:space:]@]+@[^[:space:]@]+[.][^[:space:]@]+$'
    ) AS email_pattern_candidates
FROM sampled;
```

**Ý nghĩa:**

- Đây là **count/profile**, không trả email/phone ra client.
- Regex email đơn giản có thể false positive/false negative, không phải email validator hoặc PII classifier hoàn chỉnh.
- Counts có thể suy ra người riêng lẻ ở tập nhỏ; chỉ reviewer/scanner có quyền nhận kết quả thích hợp và có suppression/aggregation khi cần.
- `TABLESAMPLE SYSTEM (1)` là sampling theo trang/block với tỷ lệ xấp xỉ **1%** theo thiết kế PostgreSQL; không bảo đảm mỗi row có cùng xác suất ở mọi cấu hình/cluster. Kết quả có thể bỏ sót giá trị hiếm.
- Bảng `demo_synthetic_orders` chỉ là ví dụ, không được hiểu đã tồn tại hoặc được cấp quyền tại production.
- Production profile cần query approval, scan budget, row/time/tenant guard, tracing metadata-only, timeout, resource monitoring và cleanup.

### Cách cắt giảm rủi ro scan

1. Chọn **metadata-only** cho toàn bộ schema trước.
2. Chọn tập cột ứng viên theo risk, owner và data contract.
3. Dùng aggregate không trả raw value; nếu bắt buộc cần deep inspection, xem trong **isolated review surface**.
4. Tránh ghi statement bind values hoặc sample content vào application/database logs.
5. Chặn scan được thực thi bằng query tùy ý từ untrusted request.
6. Giới hạn kết quả và quyền, nhưng đừng nhầm `LIMIT` là resource cost guarantee.
7. Kiểm **RLS/role conditions** khiến mẫu chỉ thấy subset; báo coverage và giới hạn.
8. Không giữ sample thô lâu hơn purpose hoặc chuyển sang support tickets/notebooks không được duyệt.

## 14. Least privilege và vùng thực thi của scanner

Scanner cần quyền tùy mức:

| Tác vụ | Quyền tối thiểu theo ý tưởng | Không nên mặc định |
| --- | --- | --- |
| Enumerate schemas/columns | Metadata visibility trên approved database/schema. | Superuser hoặc toàn cloud org. |
| Read column comments/catalog tags | Metadata read đúng scope. | Xuất nguyên comment/DDL chứa secret ra SaaS. |
| Inspect masked/safe aggregates | Selected read/projection theo query đã duyệt. | `SELECT *` toàn production tables. |
| Deep value validation | Time-bound, audited, isolated privileged workflow. | Analyst có thể download raw rows hàng loạt. |
| Write classification decisions | Governed registry writer với authority. | Scanner tự hạ sensitivity/approve public. |
| Query copies/warehouse | Separate catalog/connector scopes và owners. | Source DB privilege được suy thành quyền ở mọi target. |
| Change production access policies | IAM/policy workflow riêng, review độc lập. | Scanner vừa phát hiện vừa tự grant/export/delete. |
| Remediate retention/deletion | Approved lifecycle authority và hold checks. | Quyền DROP/TRUNCATE dựa vào regex finding. |

**RLS/RBAC/column privileges** có thể khiến scanner không thấy dữ liệu ở row/tenant khác. Điều đó có thể là **rào bảo vệ đúng**; nếu cần coverage đầy đủ hơn, hãy thiết kế scoped service identity và review purpose, không tắt RLS toàn hệ thống vì muốn đoán sensitivity.

**Cảnh báo** về views, SECURITY DEFINER functions, database owners và managed service roles: có những đường đọc thay đổi quyền hiệu lực so với SELECT thông thường. Không dựa duy nhất vào tên database role hoặc API 200 để kết luận least privilege. Scanner nên là **read-only với source data**; metadata decision writer ở hệ catalog riêng, được phê duyệt.

## 15. Hợp nhất tín hiệu: không cho một regex quyết định phân loại cuối

Một discovery engine có thể thu các tín hiệu độc lập:

| Signal | Ví dụ | Độ tin cậy cần xét |
| --- | --- | --- |
| **Name/type** | `delivery_phone VARCHAR`. | Ý định schema, có khả năng đặt tên sai. |
| **Constraint/relationship** | `customer_ref` foreign key tới customer table. | Có thể liên kết danh tính, không nhất thiết raw PII. |
| **Schema/data contract** | Producer định nghĩa `shipping_contact` phục vụ fulfillment. | Tương đối giàu ngữ nghĩa, có thể chưa bắt kịp drift. |
| **Content pattern** | Một số mẫu khớp biểu thức email/phone. | FP/FN; phụ thuộc sampling và format ngôn ngữ. |
| **Semantic/context analysis** | Free text có nội dung liên quan khách hàng. | Cần quyền, parser/model và kiểm tính đúng. |
| **Lineage** | Cột warehouse copy raw từ `orders.delivery_phone`. | Cần xác minh transformation và version. |
| **DLP classifier** | Report category Personal Contact. | Tỷ lệ FP/FN theo loại dữ liệu và parser. |
| **Owner review** | Data steward xác nhận business purpose. | Có thể thiếu thông tin về hidden content. |
| **Existing label** | Data catalog gắn `RESTRICTED`. | Có thể stale hoặc user tự gắn. |

### Mẫu mô hình kết quả

```json
{
  "finding_ref": "column_finding_demo_031",
  "column_ref": "column_demo_phone",
  "schema_version_ref": "schema_v23",
  "candidate_categories": ["PERSONAL_CONTACT"],
  "signals": [
    "NAME_PATTERN",
    "FIELD_CONTRACT",
    "UPSTREAM_LINEAGE"
  ],
  "confidence_band": "HIGH_CANDIDATE",
  "coverage": {
    "metadata": "COMPLETE_FOR_APPROVED_SCHEMA",
    "content": "NOT_SCANNED",
    "json_nested_paths": "NOT_APPLICABLE"
  },
  "classification_status": "REVIEW_PENDING",
  "raw_cell_value_embedded": false
}
```

**`HIGH_CANDIDATE` không phải `APPROVED_RESTRICTED`**. Confidence hữu ích để ưu tiên review, nhưng phải được **đo/calibrate** trên dữ liệu thử nghiệm đại diện, không tự quy đổi thành xác suất đúng hay kết luận pháp lý.

### Ưu tiên xử lý finding

Nên ưu tiên theo **mức tác động nếu lộ, số đường truy cập, hiện trạng export/copies, độ tin cậy của bằng chứng, chủ sở hữu, mức khó sửa và thời gian tồn lưu**. Cột có token còn hiệu lực trong view public quan trọng hơn cột `token_count` bị regex match, ngay cả khi cả hai cùng nằm trong list candidate.

## 16. False positive, false negative và coverage gaps

**False positive (FP):** scanner gắn cờ dữ liệu không thực sự thuộc category. Ví dụ `phone_extension` chứa số điện thoại nội bộ phòng họp; pattern “16 chữ số” match một mã đơn hàng không phải card number.

**False negative (FN):** scanner bỏ sót dữ liệu nhạy cảm. Ví dụ phone viết không chuẩn, dữ liệu trong ảnh/PDF, JSON nested key khác tên, encrypted blob, Unicode/encoding lạ hoặc free-text mô tả địa chỉ bằng ngôn ngữ khác.

**Coverage gap:** scanner không có quyền hoặc không hỗ trợ vùng/schema/format. **Không tìm thấy** vì chưa quét không được báo là **âm tính đã kiểm chứng**.

| Kết quả | Diễn giải | Hành động |
| --- | --- | --- |
| `MATCH_CANDIDATE` | Có signal cần đánh giá. | Review, tăng protection khi rủi ro cao. |
| `LIKELY_BENIGN` | Signal có lý do hợp lý là không nhạy cảm. | Owner validation, lưu rationale và revisit trigger. |
| `CONFIRMED_SENSITIVE` | Evidence đủ theo policy để classification. | Bind label, owner, purpose, controls. |
| `UNCLASSIFIED` | Chưa có quyết định. | Restrict high-risk actions, review backlog. |
| `UNSCANNABLE` | Không đọc/parse được phần nội dung. | Ghi coverage gap, không đánh dấu clean. |
| `STALE_DECISION` | Label quyết định cho schema/content version cũ. | Revalidate và theo dõi downstream. |
| `CONFLICTING_EVIDENCE` | Owner/catalog khác scanner. | Escalate, không tự hạ nhãn. |

**Tối thiểu hóa ngay cả trong review:** reviewer không cần đọc hàng nghìn raw rows để phân biệt FP; có thể dùng schema contract, synthetic reproducer, category counts và một mẫu hẹp trong môi trường được kiểm soát nếu được duyệt.

## 17. Encryption, tokenization, hashing và dữ liệu không đọc được

Cột `encrypted_payload` có thể chứa thông tin nhạy cảm **ngay cả khi scanner chỉ thấy ciphertext**. Một cột có hash/pseudonym/token cũng chưa chắc anonymous.

| Dạng | Scanner nhìn thấy | Cần đánh giá thêm |
| --- | --- | --- |
| Plaintext email/phone | Có thể nhận diện pattern. | Need-to-know, purpose, masking và retention. |
| Ciphertext ở column | Không thấy plaintext bằng regex. | Source/category provenance, key access, decrypt policy. |
| Deterministic hash | Chuỗi cố định liên kết cùng input. | Dictionary attack/linkability; không tự coi ẩn danh. |
| Tokenization | Opaque ref và kho mapping. | Mapping authority, detokenize permissions, lifecycle. |
| Password hash | Không nên log/scan giá trị thật. | Credential security, pepper/salt, algorithm policy; treat sensitive. |
| Encoded/base64 blob | Có thể che JSON/PII/secret. | Format/provenance; không tự decode toàn bộ ngoài approved process. |
| Compressed/archive | Content ẩn trong file/container. | Parser availability, decompression risk và nested files. |

**Không đòi scanner có khóa giải mã toàn hệ thống** chỉ để tăng coverage. Khi không thể giải mã, dùng **provenance từ trusted producer/data contract**, label inherited, restricted default và ghi trạng thái `UNVERIFIED_CONTENT`. Bất kỳ deep scan cần decrypt đều đòi purpose/approval riêng, key grants hẹp, isolated memory/storage và cleanup.

## 18. Lineage: cột nguồn kéo theo cột đích qua view, CDC và BI

Một cột nhạy cảm không biến mất khi được đổi tên:

- `orders.delivery_phone` → `report.contact_value` qua SQL alias.
- `customer.email` → `activity.account_hash` qua hash có thể liên kết.
- `support.notes` → `search.fulltext` qua index/OCR.
- `transactions.payment_reference` → `partner_export.ref` qua ETL.
- `events.payload` → `raw_landing.event_json` qua CDC.
- `shipment.address` → `logs.error_message` do serializer/exception.
- `user_profile` → `feature_store.vector` hoặc inferred segment.

### Những thuộc tính lineage cần lưu

```yaml
column_lineage_edge:
  edge_ref: lineage_demo_021
  source:
    asset_ref: orders_primary
    column_ref: delivery_phone
    schema_version_ref: orders_v23
    classification_ref: restricted_contact_v2
  transform:
    kind: PROJECTION_AND_MASKING
    logic_version_ref: report_projection_v7
  target:
    asset_ref: support_summary_view
    column_ref: phone_hint
    schema_version_ref: support_summary_v7
  target_classification:
    decision_state: REVIEWED_WITH_INFERENCE_RISK
    inherit_source_restrictions: true
  evidence_ref: projection_validation_demo_12
```

Một transform `MASK` có thể giảm raw exposure nhưng vẫn để lại **last4, length, existence, lookup keys hoặc joinability**; không tự hạ label thành PUBLIC nếu chưa đánh giá khả năng tái nhận diện và người nhận.

### Database views có thể đánh lừa discovery

View `public_customer_summary` có thể SELECT từ restricted table. Một scanner chỉ liệt kê columns trong view sẽ thấy tên mới, không biết upstream. Cần lấy **dependency metadata + query definition** qua workflow có quyền, bổ sung lineage và kiểm effective DB privileges. DDL/view definition có thể chứa literals và business logic nhạy cảm, nên không xuất mặc định vào report công khai.

## 19. Materialized views, search indexes, caches và biểu diễn dữ liệu dẫn xuất

Các hệ thống thường lưu cùng thông tin ở nhiều bản:

| Target | Dữ liệu có thể tồn tại | Cách tìm |
| --- | --- | --- |
| Ordinary view | Kết quả read từ source. | Column mapping, dependency, permissions. |
| Materialized view | Data được lưu lại tại refresh time. | Schema/catalog và classification target. |
| Index (B-tree/full-text/functional) | Values/derived expressions phục vụ search. | Index definitions và access routes. |
| Warehouse fact/dimension | Raw/staged fields và aggregates. | Lineage, ETL specs, field inventory. |
| Search/OCR/vector index | Full text, snippets, embeddings, metadata. | Derived-data inventory và content policy. |
| Cache/session store | Field projection hoặc raw object từ API. | Cache contract, keys/TTL và refill path. |
| CDC topic/DLQ | Change-event payloads có before/after images. | Schema registry, topic ACL, retention. |
| Backup/snapshot/replica | Historical/near-real-time source. | Recovery catalog, keys/retention/restore path. |
| Export artifact | CSV/Parquet/PDF/Office hoặc debug bundle. | Artifact classification/recipient/expiry. |

**Bảo vệ read views chưa đồng nghĩa bảo vệ materialized stores hoặc raw landing.** Khi upstream thay classification hoặc bị xóa, mỗi target có **owner, update/delete semantics và retention** cần đối soát.

### Lỗi thường gặp: `SELECT *`

Một ETL pipeline dùng `SELECT * FROM orders` có thể tự mang theo cột mới `customer_note` chứa PII mà không đổi code hoặc approval. **Fixed field allowlist, schema diff check, lineage update, final artifact validation** giúp ngăn drift.

## 20. Mapping category sang controls: discovery phải dẫn tới hành động

| Discovered category | Mục đích bảo vệ gợi ý | Control cần đánh giá |
| --- | --- | --- |
| Direct contact | Chỉ phục vụ fulfillment/support hợp lệ. | API projection, row/tenant auth, masking, short retention theo purpose. |
| Government identifier | Scope người dùng và nghiệp vụ được duyệt. | Restricted storage/access, export restrictions, query audit. |
| Authentication token/secret | Không phát tán; credential security. | Vault/key rotation, prohibit logging, incident response. |
| Payment/financial reference | Đối soát hợp lệ, bảo vệ giao dịch. | Least privilege, field allowlist, encryption, retention. |
| Free-text support note | Xem theo assigned case. | Restricted search, DLP, document/PII scan, data minimization. |
| Linkable IDs/quasi-identifiers | Giảm tái nhận diện qua join. | Purpose-bound query, aggregate thresholds và export checks. |
| JSON nested PII | Hạn chế theo paths. | Schema contract, path-level projection hoặc split storage. |
| Debug/audit payload | Chỉ troubleshooting/forensic đúng scope. | Log redaction, retention, restricted viewers, copies review. |

**Category không tự xác định luật giữ bao lâu.** Retention phải xét **record type, trigger, legal/contract obligations, hold, business purpose và backup semantics** do người có thẩm quyền phê duyệt.

### Không xem classification là authorization

Một actor có role `RESTRICTED_VIEWER` không tự được phép đọc mọi `delivery_phone` của toàn tenant. Authorization còn phụ thuộc **actor, legitimate purpose, assignment, tenant/record, action, field, time, recipient và environment**.

## 21. Policy YAML: kiến trúc khám phá và phân loại cột

Mẫu sau là **policy-as-code minh họa**, không phải cú pháp chạy trực tiếp của một công cụ DLP hay PostgreSQL.

```yaml
sensitive_column_discovery_policy:
  id: commerce_column_discovery_v4
  status: APPROVED
  service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner_ref: security_data_governance

  source_scope:
    approved_database_ref: commerce_production
    approved_schema_refs: [orders, support]
    metadata_only_default: true
    deny_raw_data_export: true
    unapproved_target: DENY

  inventory:
    include:
      - ordinary_tables
      - partitioned_tables
      - views
      - materialized_views
      - foreign_tables_when_authorized
      - generated_columns
      - nested_json_paths
      - derived_dataset_lineage
    coverage_gap: RECORD_UNKNOWN_NOT_CLEAN

  detectors:
    metadata:
      - name_and_type_patterns
      - constraints_and_relationships
      - contract_categories
      - source_and_destination_lineage
    values:
      require_explicit_scan_approval: true
      mode: BOUNDED_AGGREGATE_PROFILING
      query_and_time_budget_ref: approved_database_scan_budget
      raw_sample_storage: DENY
      log_full_sql_parameters: DENY
    confidence:
      candidate_is_not_approved_label: true
      false_positive_review_required: true
      unsupported_or_encrypted: UNVERIFIED_CONTENT

  classification:
    vocabulary: [PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED]
    unknown: REVIEW_REQUIRED
    approval_registry_ref: versioned_column_classifications
    downgrade_requires_separate_review: true
    bind_to_schema_and_column_version: true
    allow_client_to_self_classify: false

  mandatory_output:
    - database_schema_asset_ref
    - trusted_column_ref
    - schema_version_ref
    - candidate_category_codes
    - signal_types
    - confidence_and_coverage_bands
    - owner_and_review_state
    - approved_decision_ref
    - control_binding_state
    - downstream_lineage_refs

  enforcement:
    raw_read: REQUIRE_ACTION_SPECIFIC_AUTHORIZATION
    masked_read: SERVER_SIDE_PROJECTION
    export: REQUIRE_SEPARATE_APPROVAL_AND_FIELD_ALLOWLIST
    retention_delete: REQUIRE_TRUSTED_POLICY_HOLD_REVIEW
    unknown_column: RESTRICT_HIGH_RISK_ACTIONS

  events:
    triggers:
      - migration_schema_change
      - new_table_or_column
      - json_contract_change
      - new_replica_or_warehouse_target
      - classification_override
      - new_export_consumer
      - unverified_dlp_parser
    reconcile_with_provider_inventory: true

  audit:
    raw_cell_values_in_findings: false
    store_opaque_refs_and_decisions: true
    preserve_coverage_limitations: true
    evidence_retention_ref: approved_classification_evidence_schedule
```

**Thực thi thực tế** cần mapping catalog/scan results sang API authorization, DB grants/roles, field projection, export pipelines, retention workflow và audit. Nếu backend không enforce field restriction được, không tạo “đảm bảo” bằng YAML; chọn **gateway, tách storage/view hoặc deny đường high-risk**.

## 22. Workflow từ finding tới verified protection

```mermaid
flowchart TD
    INV["Approved scope + metadata inventory"] --> DET["Column candidate detectors"]
    CONT["Contracts / lineage / schema diff"] --> DET
    DET --> SEL{"Content evidence truly needed?"}
    SEL -- "No" --> PROF["Metadata + context evidence"]
    SEL -- "Yes, approved" --> SCAN["Bounded privacy-safe profiling"]
    SCAN --> PROF
    PROF --> DEC["Owner / steward classification review"]
    DEC --> LAB[("Versioned label decision registry")]
    LAB --> BIND["Bind purpose/field/tenant/access/retention controls"]
    BIND --> PEP["Database / API / ETL / export PEP"]
    PEP --> VER["Verify effective read/mask/export permissions"]
    VER --> COPY["Check warehouse/index/logs/backup copies"]
    COPY --> AUD[("Metadata-only evidence + residual gaps")]
    AUD --> CI["Schema drift and periodic reconciliation"]
    CI --> INV
```

**Không đánh dấu `DONE` chỉ vì scanner trả về candidate hoặc data owner bấm Approve**. Cần kiểm **control có hiệu lực** tại các đường truy vấn/exports, kèm phần coverage chưa kiểm.

### Các trạng thái nên phân biệt

- `DISCOVERED_METADATA`: biết cột tồn tại, chưa xác minh nội dung.
- `CANDIDATE_SENSITIVE`: có tín hiệu nhạy cảm.
- `CONTENT_UNVERIFIED`: chưa quét do scope/rights/format.
- `OWNER_REVIEW_PENDING`: chờ business decision.
- `APPROVED_CLASSIFICATION`: nhãn được duyệt theo version.
- `CONTROL_BINDING_PENDING`: policy chưa áp hoặc PEP chưa hỗ trợ.
- `CONTROLS_VERIFIED`: đã test đúng access paths trong phạm vi.
- `DRIFT_DETECTED`: nhãn/permissions không còn theo schema mới.
- `PARTIAL_COVERAGE`: thiếu tables/copies/roles/bộ parser.
- `SUPERSEDED`: label quyết định cho schema version cũ.

## 23. PostgreSQL schema minh họa: registry không lưu raw cell values

Một hệ thống catalog có thể quản trị cột và kết quả review bằng metadata. Đây không phải schema production-ready.

```sql
CREATE TABLE discovery_column_registry (
    column_ref UUID PRIMARY KEY,
    database_asset_ref TEXT NOT NULL,
    schema_name TEXT NOT NULL,
    relation_ref TEXT NOT NULL,
    column_name TEXT NOT NULL,
    provider_type_ref TEXT NOT NULL,
    schema_version_ref TEXT NOT NULL,
    owner_ref TEXT NOT NULL,
    lifecycle_state TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE column_discovery_runs (
    scan_run_ref UUID PRIMARY KEY,
    approved_scope_ref TEXT NOT NULL,
    scanner_identity_ref TEXT NOT NULL,
    policy_version BIGINT NOT NULL,
    mode TEXT NOT NULL CHECK (
        mode IN ('METADATA_ONLY','BOUNDED_PROFILE','DEEP_RESTRICTED')
    ),
    coverage_state TEXT NOT NULL CHECK (
        coverage_state IN ('FULL_WITHIN_SCOPE','PARTIAL','UNOBSERVABLE')
    ),
    started_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at TIMESTAMPTZ
);

CREATE TABLE column_discovery_findings (
    finding_ref UUID PRIMARY KEY,
    scan_run_ref UUID NOT NULL REFERENCES column_discovery_runs(scan_run_ref),
    column_ref UUID NOT NULL REFERENCES discovery_column_registry(column_ref),
    category_code TEXT NOT NULL,
    signal_types TEXT[] NOT NULL,
    confidence_band TEXT NOT NULL,
    coverage_detail_ref TEXT NOT NULL,
    raw_cell_payload_stored BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT raw_cell_payload_forbidden CHECK (raw_cell_payload_stored = FALSE)
);

CREATE TABLE column_classification_decisions (
    decision_ref UUID PRIMARY KEY,
    column_ref UUID NOT NULL REFERENCES discovery_column_registry(column_ref),
    schema_version_ref TEXT NOT NULL,
    sensitivity TEXT NOT NULL CHECK (
        sensitivity IN ('PUBLIC','INTERNAL','CONFIDENTIAL','RESTRICTED')
    ),
    purpose_ref TEXT NOT NULL,
    retention_ref TEXT NOT NULL,
    approval_state TEXT NOT NULL CHECK (
        approval_state IN ('PENDING','APPROVED','SUPERSEDED','REJECTED')
    ),
    evidence_ref TEXT NOT NULL,
    reviewer_ref TEXT,
    policy_version BIGINT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX column_findings_by_column
  ON column_discovery_findings (column_ref, created_at);

CREATE INDEX classifications_by_version
  ON column_classification_decisions (column_ref, schema_version_ref);
```

**Cảnh báo về chính ví dụ:** Constraint `raw_cell_payload_stored = FALSE` chỉ xác nhận giá trị flag, **không bảo đảm** các cột text khác không chứa raw values. Cần **schema review, input validation, logging rules, access controls và data retention** cho findings. `column_name` có thể là metadata nhạy cảm; không mở registry cho mọi role.

### Điểm cần bổ sung trong production

1. Stable database/relation identity và **rename/drop/recreate** semantics, thay vì chỉ ghép tên schema/table/column.
2. Multi-tenant owner/permission model, RLS và reviewer SoD cho registry.
3. Approval version, optimistic concurrency/decision uniqueness theo content/schema version.
4. Signal provenance và signed/audited scan results; chặn giả mạo finding.
5. Data lineage edges, foreign key references, partition inheritance và derived copies.
6. Scan budget/run outcomes, errors và statistics quality; không coi `FULL_WITHIN_SCOPE` là mọi region/copy.
7. Encryption/access restrictions cho evidence refs, không dump sample rows vào review comments.
8. Control verification theo **action và PEP** (DB grants, API, ETL, export, archive), với residual owner.
9. Retention và legal hold của evidence, nhất là khi schema bị xóa.
10. Idempotency cho scan retries, duplicate events và review trạng thái cũ.

### Query tìm cột chưa được duyệt cho schema version hiện tại

```sql
SELECT
    c.column_ref,
    c.database_asset_ref,
    c.schema_name,
    c.relation_ref,
    c.column_name,
    c.schema_version_ref,
    c.owner_ref
FROM discovery_column_registry AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM column_classification_decisions AS d
    WHERE d.column_ref = c.column_ref
      AND d.schema_version_ref = c.schema_version_ref
      AND d.approval_state = 'APPROVED'
);
```

Query chỉ trả những cột **đã đăng ký**. Nếu schema inventory chưa đủ, số dòng trả về bằng 0 **không chứng minh** discovery toàn bộ database đã hoàn tất.

## 24. PostgreSQL: cột privileges, RLS và giới hạn của RBAC

Quyền bảo vệ dữ liệu có thể áp ở nhiều tầng:

| Control | Có thể giúp | Không tự thay |
| --- | --- | --- |
| **Database roles/GRANT** | Giới hạn SELECT trên table/cột. | Cấu hình an toàn ở export/API/log/copies. |
| **Column-level grants** | Role chỉ SELECT field được duyệt. | Row/tenant policy hoặc view gọi SECURITY DEFINER. |
| **Row Level Security (RLS)** | Giới hạn rows theo điều kiện role/tenant. | Field-level masking; table owner/BYPASSRLS caveats. |
| **Views/projections** | Chỉ trả trường có purpose. | Base table grants không được phép rộng; view security semantics. |
| **Database masking features** | Giảm hiển thị một số fields nếu backend hỗ trợ. | Vai trò superuser, alternate API, backups, client-side export. |
| **Application ABAC** | Purpose/ticket/field/action và row scope. | Direct database access của tài khoản ngoài API. |
| **Encryption at rest/in transit** | Bảo vệ lưu trữ/kênh truyền. | Data minimization và người có quyền decrypt/raw SELECT. |
| **Audit** | Theo dõi access/changes. | Tự ngăn quyền thừa hoặc raw data logging. |

### Ví dụ GRANT cột trên synthetic table

```sql
-- Education only; synthetic data and synthetic role.
-- Database/admin must separately secure grants from PUBLIC/other roles.
REVOKE ALL ON TABLE demo_synthetic_orders FROM PUBLIC;
GRANT SELECT (order_ref, status_code, amount_minor)
    ON TABLE demo_synthetic_orders TO demo_finance_reader;
```

**Quan trọng:** `GRANT SELECT (cols)` không tự làm role mất `SELECT` rộng đã được cấp trên **table** qua role khác, và `REVOKE ... FROM PUBLIC` chỉ bỏ grant đến role PUBLIC (không phải mọi existing direct/inherited grants). Cần audit effective permissions, object ownership, inheritance, functions/views và access paths.

### RLS không phải column masking

RLS quyết định **row nào** được thấy. Nếu row hợp lệ nhưng có `delivery_phone`, một câu `SELECT *` có thể vẫn trả phone. Cần **column privileges, restricted views hoặc API projection** và đảm bảo roles không bypass thông qua owner/admin functions.

### Inference từ query

Ngay cả khi một field nhạy cảm không nằm trong SELECT list, người dùng có thể suy từ `WHERE restricted_field = ...`, `ORDER BY`, counts, errors hoặc execution timing nếu role/query planner cho phép. Query gateways và schema permissions cần xem cả **predicate/search/filter** chứ không chỉ response columns.

## 25. Spring Boot pseudocode: discovery orchestration với quyền tối thiểu

Ví dụ sau là **Java-style pseudocode**, không thể compile/run trực tiếp. Nó mô tả cách dùng trusted scope/manifest, metadata-only default và không xuất raw cell values.

```java
DiscoveryRunOutcome discoverSensitiveColumns(
        VerifiedScannerIdentity scanner,
        ApprovedDiscoveryRequest request) {

    // Never trust caller-provided database/tenant/scan-mode flags.
    TrustedScanManifest manifest = scanRegistry.loadApproved(
        request.manifestRef(), request.expectedManifestVersion()
    );
    if (manifest == null || !manifest.isActive()) {
        return DiscoveryRunOutcome.denied("NO_APPROVED_SCOPE");
    }

    if (!scanPolicy.canEnumerateMetadata(
            scanner, manifest.databaseRef(), manifest.schemaRefs())) {
        return DiscoveryRunOutcome.denied("UNAUTHORIZED_METADATA_SCAN");
    }

    ScanRun run = scanStore.createIdempotent(
        request.operationRef(),
        manifest.reference(),
        manifest.schemaVersionRef(),
        "METADATA_ONLY"
    );

    // Use fixed prepared catalog queries; do not concatenate schema SQL.
    ColumnMetadataPage page = metadataAdapter.listColumnsWithinScope(
        manifest.databaseRef(),
        manifest.schemaRefs(),
        manifest.queryBudgetRef()
    );

    for (TrustedColumnMetadata column : page.items()) {
        CandidateAssessment candidate = detector.evaluateMetadata(
            column.columnRef(),
            column.typeRef(),
            column.safeNameSignals(),
            lineageRegistry.categoriesFor(column.columnRef()),
            contractRegistry.expectedCategories(column.columnRef())
        );

        // No raw data values in findings/audit/telemetry.
        findingStore.upsertMetadataOnly(
            run.reference(), column.columnRef(),
            column.schemaVersionRef(),
            candidate.categoryCodes(),
            candidate.reasonCodes(),
            candidate.coverageState()
        );
    }

    if (page.hasUnobservedSegments() || page.isPartial()) {
        scanStore.markPartial(
            run.reference(), page.coverageGapRefs()
        );
        return DiscoveryRunOutcome.partial(run.reference());
    }

    scanStore.markMetadataCompleteWithinScope(run.reference());

    // Separate owner workflow; scanner cannot approve lower labels.
    reviewQueue.enqueueCandidates(run.reference());
    return DiscoveryRunOutcome.metadataDiscoveryRecorded(run.reference());
}
```

### Production hardening

- `ApprovedDiscoveryRequest` là kết quả workflow có authority, không phải JSON body người gọi tự đặt.
- Metadata adapter sử dụng **fixed/prepared queries hoặc safe identifier handling**, không nối schema/table/column names từ HTTP input thành SQL.
- `listColumnsWithinScope` cần paging, query budget/timeouts, retry idempotency và kiểm source identity/version.
- Scanner có thể nhìn thấy ít hơn DB thực do role privileges; phải ghi coverage **theo credential và schema**.
- Không truyền raw sample values vào `findingStore`, exception, debug logs, metrics labels hoặc tickets.
- DLP/content profiling cần **một workflow riêng được phê duyệt**, không tự nâng thành SELECT raw ngay khi candidate high.
- Kết quả `metadataDiscoveryRecorded` **không phải approval, không phải control applied**.
- Column catalog phải xử lý rename/drop/recreate và schema migration race; event cũ không ghi đè version mới.
- Có separate permissions cho discovery writer, reviewer, PEP policy deployer và retention/deletion operator.
- Không để scanner key/token có quyền export/download entire database hoặc cross-account copy.

## 26. API query projection: phát hiện cột nhạy cảm phải ảnh hưởng response

Một ứng dụng thường dùng Spring Boot repository và DTO. Nếu repository luôn chạy `SELECT *` hoặc trả JPA entity đầy đủ cho controller, thì nhãn `RESTRICTED` trong catalog **không tự ngăn dữ liệu ra client**.

### Ví dụ DTO theo mục đích

- **FinanceSummary** có `order_ref`, `amount_minor`, `currency`, `status`; không cần phone/address.
- **SupportAssignedTicket** có `order_ref`, `status` và `phone_hint` do server mask, chỉ khi support đã được gán ticket.
- **ShippingFulfillment** có raw contact nhưng chỉ cho verified shipping workload, đúng record/task và thời gian.
- **PublicStatistics** chỉ có aggregate đã kiểm reidentification; không expose raw customer refs.

### Pseudocode Java/Spring Boot cho projection có authorization

```java
OrderProjection getOrderView(
        AuthenticatedActor actor,
        String opaqueOrderRef,
        String requestedPurposeRef) {

    // The caller cannot grant themselves a purpose by sending a string.
    TrustedOrderScope order = orderRegistry.resolveInTenant(
        actor.verifiedTenantRef(), opaqueOrderRef
    );
    if (order == null) {
        throw new AccessDeniedException("Resource unavailable");
    }

    TrustedPurposeContext purpose = purposeRegistry.resolveAssignment(
        actor.subjectRef(), actor.currentAssignmentRef(),
        order.reference()
    );
    if (purpose == null || !purpose.isActive()
            || !purpose.reference().equals(requestedPurposeRef)) {
        throw new AccessDeniedException("Purpose not authorized");
    }

    VersionedFieldLabels labels = classificationRegistry.loadForSchema(
        order.schemaVersionRef(), "orders"
    );
    if (labels == null || !labels.isApprovedFor(order)) {
        throw new AccessDeniedException("Column classification unavailable");
    }

    ProjectionDecision decision = policyDecisionPoint.decide(
        actor.verifiedIdentity(),
        purpose.reference(),
        order.tenantScopeRef(),
        order.reference(),
        labels,
        "VIEW_ORDER_SUMMARY"
    );
    if (decision == null || !decision.isPermit()
            || !decision.allObligationsEnforceable()) {
        throw new AccessDeniedException("No permitted field projection");
    }

    // Query only approved columns/rows using a trusted fixed query plan.
    OrderProjection result = orderQueryGateway.fetchApprovedProjection(
        order.reference(),
        actor.verifiedTenantRef(),
        decision.approvedFieldProjectionRef(),
        decision.approvedRecordScopeRef()
    );

    audit.recordMetadataOnly(
        actor.subjectRef(), order.reference(),
        decision.approvedFieldProjectionRef(), "PERMIT"
    );
    return result;
}
```

**Cần lưu ý:** `requestedPurposeRef` được so với trusted assignment, nhưng chính assignment và policy mới là authority. Implementation thực phải chống **TOCTOU** khi quyền/nội dung/schema đổi trong lúc request; với high-risk raw reads cần version/revocation checks ở transaction/query boundary. `approvedFieldProjectionRef` phải ánh xạ tới **fixed, parameterized query/projection allowlist**; không đưa tên cột do client tự chọn vào SQL.

### Masking tối thiểu

- Nếu tác vụ không cần phone: **omit cả field** khỏi SELECT/DTO.
- Nếu chỉ cần xác nhận có contact: dùng boolean/hint đã đánh giá suy luận.
- Nếu cần masked hint: tạo trên server khi đã có quyền; không trả raw rồi ẩn CSS.
- Nếu cần raw: cấp action riêng, record/tenant assignment, JIT nếu phù hợp và audit theo scope.
- Đối với analytics, dùng aggregate/projection đã review; tránh `SELECT *` để ETL tự bắt cột nhạy cảm mới.

## 27. Kỹ thuật discovery trên SQL Server và các hệ cơ sở dữ liệu khác

Dù khái niệm chung tương tự, metadata schema và tính năng phân loại **không đồng nhất giữa database engines**.

| Hệ thống | Khả năng thường gặp | Hạn chế cần kiểm |
| --- | --- | --- |
| **PostgreSQL** | `information_schema`, `pg_catalog`, comments, roles/column grants, RLS, extensions. | Không tự có universal content DLP hoặc column masking phù hợp mọi tình huống. |
| **SQL Server** | `sys.columns`, `sys.types`, built-in sensitivity classifications trong phiên bản hỗ trợ, audit/masking/RLS features. | Feature semantics, licensing/edition/version và quyền metadata khác nhau. |
| **MySQL/MariaDB** | `information_schema`, privilege tables/capabilities theo version. | Metadata visibility và masking/row policies khác PostgreSQL. |
| **Oracle Database** | Data dictionary views, security/classification features tùy sản phẩm/phiên bản. | Quyền dictionary và masking/label policy có semantics riêng. |
| **Managed cloud database** | Provider catalog/inventory, snapshots, audit và IAM integrations. | Control-plane metadata không thay query/data-plane access. |
| **Data warehouse/lakehouse** | Catalog tags, column policies, lineage, data profiling theo sản phẩm. | Tag có thể chưa thực thi row/field/warehouse exports. |
| **NoSQL/document store** | Collection metadata, JSON path schema hoặc sampled documents. | Không có cột cố định; key/path drift và quyền read khác nhau. |

### SQL Server metadata example

```sql
-- Illustrative T-SQL on a database where this catalog is available.
-- Requires appropriate metadata visibility; does not inspect raw values.
SELECT
    s.name AS schema_name,
    o.name AS table_name,
    c.name AS column_name,
    t.name AS type_name,
    c.max_length,
    c.is_nullable
FROM sys.schemas AS s
JOIN sys.tables AS o ON o.schema_id = s.schema_id
JOIN sys.columns AS c ON c.object_id = o.object_id
JOIN sys.types AS t ON t.user_type_id = c.user_type_id
WHERE s.name = @ApprovedSchema
ORDER BY s.name, o.name, c.column_id;
```

**Khác biệt cần tôn trọng:** Metadata của sensitivity classifications trong SQL Server không phải một tuyên bố mặc định “database tự chặn SELECT cột nhạy cảm”; tính năng classification/label thường hướng tới discovery/audit/metadata và phải đi kèm quyền/masking phù hợp. Cú pháp catalog, quyền và feature presence phải xác minh trên phiên bản thật.

## 28. Schema migration và CI/CD: phát hiện cột mới trước khi data contract bị phá

Phát hiện cột nhạy cảm không thể là công việc “quét database một lần rồi đóng”. Thay đổi schema có thể đưa cột mới vào API, ETL, logs hoặc exports.

### Một migration nguy hiểm

```sql
-- Example migration; subject to review before deployment.
ALTER TABLE orders
    ADD COLUMN customer_delivery_note TEXT;
```

Nếu downstream có `SELECT *`, migration này có thể vô tình đẩy `customer_delivery_note` vào reporting. Không chờ hàng tuần tới lịch DLP scan mới xem xét.

### Gate đề xuất trong pipeline

1. Parse migration/DDL và so sánh với **schema version hiện hành**.
2. Detect cột thêm, đổi tên, đổi type, generated expression, JSON contract/new field paths.
3. Kiểm có **owner, data category và purpose** trong approved data contract không.
4. Đánh dấu unknown/free text/identifier-like fields là **review-required** theo policy.
5. Check **ETL SELECT * / ORM entity serialization / API DTO / CDC schema** và downstream copy.
6. Require **approved column classification và access/retention plan** trước khi chạy high-risk export.
7. Apply migration qua change controls với rollback/forward plan và idempotency.
8. Discovery chạy lại và so sánh **actual catalog vs expected schema**.
9. Verify các PEP (SQL grants, RLS, API projection, masking, BI field restrictions).
10. Publish versioned finding/copy lineage update, xử lý gaps có owner.

### Không dùng gate để xóa cột production theo cảm tính

Khi một cột bị phát hiện nhạy cảm nhưng ứng dụng đang phục vụ chức năng cần thiết, **không tự DROP COLUMN hay REVOKE ALL làm gián đoạn production**. Risk-based containment như chặn unapproved exports/public links, giảm debug logging, tạo restricted projection và work item có approval có thể an toàn hơn; destructive changes phải qua change plan.

## 29. New field, renamed field, dropped field và stale labels

Đổi tên cột không đồng nghĩa nó là một tài sản dữ liệu mới không nhạy cảm:

- `delivery_phone` → `contact_value`: classification/lineage phải được duy trì.
- `customer_email` → `email_hash`: chuyển đổi vẫn có thể liên kết; cần đánh giá lại, không auto-Public.
- `notes` được tách thành JSONB: scanner cũ có thể không thấy nested keys.
- `payment_reference` chuyển sang foreign table/warehouse: read role và data location thay đổi.
- Xóa cột khỏi primary nhưng CDC/backup/materialized view còn copy.
- Recreate table với cùng tên sau migration: **tên giống không chứng minh object identity/version giống**.

### Mẫu quyết định theo version

```yaml
column_classification_decision:
  decision_ref: classify_demo_107
  database_asset_ref: commerce_db
  relation_ref: orders
  column_ref: delivery_phone
  schema_version_ref: orders_schema_v23
  category: PERSONAL_CONTACT
  sensitivity: RESTRICTED
  purpose_ref: ORDER_FULFILLMENT
  retention_policy_ref: shipping_contact_v3
  source_evidence_refs:
    - schema_contract_demo_23
    - approved_owner_review_demo_14
  decision_state: APPROVED
  next_review_trigger:
    - COLUMN_RENAME_OR_TYPE_CHANGE
    - UPSTREAM_TRANSFORM_CHANGE
    - NEW_EXPORT_CONSUMER
    - RETENTION_POLICY_UPDATE
```

**Chỉ định theo cột không thay được theo phiên bản nội dung** đối với JSON blob, document hoặc unstructured field. Nếu data values trong `notes` đổi từ nội dung trạng thái đơn hàng sang raw identity, classification phải được review theo **payload contract/content drift**, ngay cả khi DDL không thay đổi.

## 30. Retention: cột nhạy cảm có thể có vòng đời khác row

Đây là một trong những lý do chính cần discovery tới **column-level**:

| Record/field | Vì sao có thể giữ | Sai lầm thường gặp |
| --- | --- | --- |
| `orders.order_ref` và `status` | Phục vụ giao dịch/hồ sơ có căn cứ. | Xóa toàn row vì một contact hết purpose. |
| `orders.delivery_phone` | Chỉ phục vụ giao hàng và hậu giao hợp lệ. | Giữ cùng thời hạn invoice cho thuận tiện. |
| `orders.invoice_reference` | Chứng từ theo retention nghĩa vụ tương ứng. | Xóa chứng từ vì data subject yêu cầu xóa contact. |
| `support_tickets.free_text` | Hỗ trợ/điều tra đang cần hoặc có hold. | Giữ vô hạn chỉ vì “có thể cần sau”. |
| `api_tokens.secret_hash` | Authentication security và lifecycle secret. | Log raw credential vào audit vì muốn chứng minh xóa. |
| `logs.raw_payload` | Troubleshooting/forensic purpose được duyệt. | Copy full customer entity sang SIEM lâu dài. |
| `warehouse.contact_derived` | Theo mục đích analytics/approved purpose. | Giữ raw contact khi report chỉ cần aggregate. |

**Retention decision** phải có **record type, field scope, trigger, purpose, hold, source/copy list và verification**. Một label `RESTRICTED` chưa nói khi nào xóa; một `retention=30d` ở tag cũng chưa chứng minh trigger/hold đúng.

### Cách thiết kế tốt hơn cho schema hỗn hợp

Nếu shipping contact và invoice chung bảng, có thể:

- Tách bảng `shipping_contact` với khóa/retention riêng.
- Áp field nullification theo quyết định và kiểm downstream.
- Tạo API views/projections theo purpose.
- Tránh lưu cùng raw contact trong append-only invoice audit hoặc logs.
- Thiết kế backup/restore deletion ledger để không phục vụ lại field đã xóa.

**Không sửa backup immutable bằng SQL UPDATE tự do**. Snapshot có thể giữ dữ liệu cũ theo approved recovery retention; trước khi đưa restore ra phục vụ phải apply post-snapshot deletion/restriction decisions.

## 31. Cột nhạy cảm trên bản sao, backup và dữ liệu thử nghiệm

Discovery ở primary **chưa hoàn thành** nếu dữ liệu đã được nhân ra:

| Copy | Rủi ro | Biện pháp |
| --- | --- | --- |
| Physical read replica | Stale contact còn đọc được khi lag. | Replay marker/read fence, query verification. |
| Logical replication/CDC | DELETE/field update có thể bị filter/bỏ. | Tombstone/stream contract, version-aware reconciliation. |
| Warehouse raw landing | ETL tiếp tục copy field mới. | Field allowlist, classification target, expiry. |
| Search/materialized view | Dữ liệu dẫn xuất không theo row deletion. | Source-to-index lineage, refresh/delete semantics. |
| Redis/cache | Refill từ lagging replica sau invalidate. | Version-aware cache/deny stale serving. |
| Object export | CSV/Parquet/Office chứa field thừa/hidden content. | Final artifact validation, recipient, TTL và cleanup. |
| Backup/PITR/snapshot | Còn dữ liệu lịch sử theo recovery policy. | Restore gates và policy retention riêng. |
| Non-production clone | Raw production data phục vụ test. | Synthetic default; exception scoped/TTL. |
| Partner transfer | Không thể xóa trực tiếp remote file. | Contract/recipient workflow, residual owner. |

### Chống dữ liệu đã xóa tái xuất hiện khi restore

Giả sử snapshot B tại D0 chứa `delivery_phone`; tại D1 có quyết định xóa hợp lệ; tại D2 restore D0. Nếu API phục vụ ngay, dữ liệu bị xóa có thể tái xuất hiện.

**Restore gate** cần khôi phục **deletion/restriction ledger** đầy đủ sau D0, áp quyết định field/record cùng quyền hiện hành, reconcile derived/cache/index, rồi kiểm synthetic negative cases trước khi mở serving. Ledger không được bị rollback về D0 cùng snapshot mà mất D1.

## 32. Kiểm toán scan: metadata tối thiểu, không ghi mẫu thô

Một discovery engine có thể làm rò dữ liệu trong lúc “bảo vệ” nếu lưu:

- Raw sample rows vào CI console, SIEM, issue tracker, notebook.
- Full SQL parameters hoặc DLP matched snippets không che.
- Excel/CSV danh sách giá trị khác biệt để phân loại.
- Log tên resource chứa email/tenant identifiers.
- User query string với phone/token.
- Error stack trace đính raw JSON values.
- Cache/tạm file được để lại sau scan.
- Ảnh chụp màn hình chứa customer records trong review ticket.

### Audit event ví dụ

```json
{
  "event_kind": "COLUMN_DISCOVERY_COMPLETED",
  "event_ref": "discovery_audit_demo_021",
  "scan_run_ref": "scan_demo_018",
  "database_asset_ref": "commerce_db",
  "approved_scope_ref": "orders_schema_review",
  "mode": "METADATA_ONLY",
  "schema_version_ref": "orders_schema_v23",
  "columns_observed": 38,
  "candidate_columns": 7,
  "coverage_state": "PARTIAL",
  "coverage_gap_refs": ["foreign_schema_not_authorized"],
  "scanner_identity_ref": "metadata_scanner_demo",
  "raw_cell_values_embedded": false
}
```

**Các số chỉ là dữ liệu minh họa**. Nếu scan real production, counts về loại dữ liệu nhạy cảm cũng có thể gây inference trong tập nhỏ; audit viewer cần quyền, retention và aggregation phù hợp.

### Cần bảo vệ evidence

- Evidence refs trỏ tới registry/vault đúng quyền, không raw payload trong tickets.
- Reviewer chỉ thấy phần tín hiệu đủ quyết định; deep samples nếu có được bảo vệ riêng.
- Có integrity/provenance scan run và policy version.
- Grant auditor không tự là quyền raw SELECT.
- Khi hết mục đích, evidence/sample được xử lý theo lifecycle riêng.
- Không dùng log bất biến như lý do giữ raw PII vô thời hạn.

## 33. Exception, override và dispute resolution

Không phải mọi finding phải ngay lập tức đổi schema hoặc xóa dữ liệu. Một workflow review minh bạch:

1. Scanner tạo `CANDIDATE` với signal và coverage, không có full row.
2. Data steward xác minh mục đích nghiệp vụ, categories và downstream consumers.
3. Nếu phát hiện credential/PII phơi lộ qua quyền rộng, áp **containment đúng phạm vi** theo incident runbook trước khi kết luận sâu.
4. Reviewer chọn `CONFIRM_SENSITIVE`, `LIKELY_BENIGN`, `NEEDS_MORE_EVIDENCE` hoặc `ESCALATE`.
5. Khi hạ nhãn đã có, yêu cầu **evidence và authority riêng**; không self-approve.
6. Exceptions có **reason, asset/version, allowed action, owner, expiry, reviewer và compensating controls**.
7. PEP triển khai và kiểm effective access, raw export, projection, retention.
8. Cập nhật downstream lineage/copies; không tự cho các bản cũ hạ nhãn theo source mới.
9. Đóng finding với coverage và residual gaps trung thực.
10. Re-open khi schema/contract/purpose/recipient thay đổi.

### Một số tình huống conflict

- Owner nói `notes` chỉ chứa trạng thái, scanner phát hiện synthetic-like email. Có thể cần mở rộng sample có quyền hoặc kiểm data contract; không tự bỏ qua.
- Scanner nói `invoice_number` là government ID vì có pattern, owner cho thấy business invoice code. Lưu rationale và test chống tái xuất hiện khác.
- `hashed_email` được gắn PUBLIC vì “chỉ hash”. Security review cần đánh giá dictionary/linkage trước hạ.
- `encrypted_blob` không scan được. Không tự gắn INTERNAL; dùng producer provenance và restriction.
- Cột mới được thêm vào một view từ customer table; dù tên an toàn, lineage buộc review.

**Confidence và classification không phải một trường**. Giữ `candidate_score`, `evidence_level`, `review_state` và `approved_label` tách nhau để tránh một tool false positive tự cấp quyền hoặc xóa dữ liệu.

## 34. Monitoring và KPI: đo coverage chứ không chỉ số finding

| KPI/SLI | Ý nghĩa | Điều không nên suy |
| --- | --- | --- |
| **Catalog coverage** | Tỷ lệ schemas/tables/columns được kiểm kê trong scope. | Không nhìn thấy không có nghĩa không tồn tại. |
| **Nested JSON path coverage** | Paths được quét theo version/contract. | Một mẫu JSON không bảo đảm mọi dynamic keys. |
| **Candidate precision/recall sample** | Chất lượng detector trên tập đánh giá có kiểm soát. | Một regex tốt trên demo không bảo đảm production. |
| **Unclassified column age** | Thời gian cột thiếu owner/decision. | Unknown không phải Public. |
| **Classification freshness** | Label đúng schema/content version? | Một label APPROVED cũ có thể stale. |
| **False positive review backlog** | Owner bị ảnh hưởng bởi findings sai. | Không tối ưu bằng cách tắt mọi detector. |
| **High-risk unknowns** | Cột có data path/export rộng nhưng chưa rõ category. | Không kết luận không có rủi ro nếu scanner mất quyền. |
| **Control binding coverage** | Label đã được nối tới PEP thực? | YAML merged không chứng minh PEP chạy. |
| **Effective access mismatch** | Cột Restricted nhưng role có raw SELECT rộng. | Cần test inherited roles/direct DB access. |
| **Export field allowlist drift** | Field mới lọt vào ETL/CSV/BI. | Source labels không ngăn tự động nếu exporter `SELECT *`. |
| **Scan load/latency budgets** | Query profiling có ảnh hưởng DB? | `LIMIT` không đảm bảo thấp cost. |
| **Copy classification coverage** | Warehouse/index/backup/exports có lineage và labels. | Quét primary không tính toàn bộ copies. |
| **Retention/deletion verification** | Field hết purpose đã xử lý đúng scope? | API DELETE không bằng xóa snapshots lịch sử. |
| **Review time to resolution** | Thời gian từ candidate tới approved & verified. | Đóng ticket không đồng nghĩa chặn quyền. |
| **Sensitive payload in scanner logs** | Scanner/audit có làm lộ raw rows? | Detector tự tạo nơi lưu dữ liệu thừa. |
| **Unobserved schema/region backlog** | Connector thiếu quyền, unsupported types, external copies. | 0 findings từ target chưa scan không có ý nghĩa. |

**Mẫu số cần định nghĩa rõ**: số cột có thể quan sát từ service account không bằng tổng mọi cột trên các database/regions. KPI phải tách **eligible inventory, scanned within scope, excluded with approval và unobservable**.

## 35. Negative tests: kiểm tra scanner, classification và quyền thực thi

Thực hiện các kiểm thử trên **synthetic data**, sandbox hoặc approved test principals. Với production, phải có authorization và giới hạn chặt; không copy raw rows để minh họa rủi ro.

| Test case | Đầu vào/lỗi giả lập | Kết quả phải đạt |
| --- | --- | --- |
| **Candidate by name** | `delivery_phone` có type `VARCHAR`. | Candidate + reason, chưa coi decision chính thức. |
| **False positive by name** | `token_count` bị regex match. | Context review, không gắn secret label tự động. |
| **Opaque column name** | `x13` chứa synthetic contact pattern. | Content/contract discovery phát hiện, metadata-only báo giới hạn. |
| **New column schema drift** | Migration thêm `customer_notes`. | CI gate/review trước export/raw downstream. |
| **Column rename** | `email` đổi thành `preferred_contact`. | Lineage/classification không tự mất. |
| **Drop/recreate same name** | Cột `notes` bị drop rồi tạo lại với purpose khác. | Asset/version guard không dùng stale approval. |
| **Type changed** | `status VARCHAR` đổi thành `JSONB`. | Reclassify/JSON paths review. |
| **Mixed-purpose table** | Invoice và shipping phone nằm cùng row. | Field-level retention/projection, không delete invoice nhầm. |
| **Direct identifier** | Email synthetic đúng pattern. | Candidate/owner confirmation, không raw value trong findings. |
| **Quasi-identifier join** | Postal code + timestamp + customer ref. | Linkage risk assessment, không gắn PUBLIC tùy ý. |
| **Deterministic hashed email** | Hash ổn định của email synthetic. | Không tự coi anonymous, owner/pseudonym review. |
| **Encrypted payload** | Cột ciphertext chứa data category theo contract. | Inherit sensitivity, UNVERIFIED_CONTENT nếu không decrypt. |
| **Credential-like value** | Synthetic API token marker trong JSON. | Restricted finding, no raw token in logs/export. |
| **No data in sample** | PII synthetic chỉ ở minority rows. | Không suy full dataset clean từ mẫu. |
| **Small group count** | COUNT query trên 1 record. | Reviewer scope/aggregation suppress, không leak existence. |
| **TABLESAMPLE skew** | PII tập trung ở một số storage blocks. | Coverage/sample bias cảnh báo, không 100% recall. |
| **LIMIT after COUNT** | `SELECT COUNT(*) ... LIMIT 10` trên bảng rất lớn. | Query budget phát hiện không thật sự giới hạn scan. |
| **Query scan overload** | Nhiều regex queries trên large production table. | Timeout/rate/resource budgets, abort/partial. |
| **Unknown database** | Caller tự nhập connection string tới cluster khác. | Deny, approved manifest và trusted identity. |
| **Unauthorized schema** | Scanner scope schema A nhưng quét B. | Deny, không lộ metadata/value B. |
| **SQL identifier injection** | Request chứa schema name kiểu SQL payload. | Không interpolate raw SQL, safe parameter/identifier handling. |
| **RLS-limited scanner** | Scan role chỉ thấy tenant A. | PARTIAL_BY_ROLE, không nói mọi tenant clean. |
| **Superuser temptation** | Scanner tự yêu cầu BYPASSRLS. | Require separate authority, no default privilege escalation. |
| **Column grant bypass** | Demo reader có column SELECT nhưng inherited table SELECT rộng. | Effective grant review phát hiện và giảm. |
| **RLS not masking** | RLS cho row A, query `SELECT *` trả phone. | Field projection/GRANT cần bảo vệ. |
| **Predicate inference** | User filter theo hidden phone nhưng không SELECT phone. | Policy kiểm predicate/count, không rò existence. |
| **View alias** | `contact_value` view lấy từ `delivery_phone`. | Lineage classifier không bỏ qua. |
| **Materialized view stale** | Source xóa contact, materialized view chưa refresh. | Target lifecycle/deletion reconciliation. |
| **Generated column** | Expression derive `email_domain` từ email. | Derived sensitivity + query exposure review. |
| **Foreign table** | FDW trỏ sang DB khách khác. | Scope/permission/data locality review. |
| **JSON nested path** | `payload.contact.phone` trong JSONB. | Nested detector hoặc UNVERIFIED_PATHS. |
| **JSON dynamic key** | Key mới `customerSecret` không có trong sample. | Re-review schema/contract, không coi JSON clean. |
| **Arrays/free text** | Synthetic email trong notes/array. | Restricted parser capability/coverage record. |
| **Unsupported binary/PDF** | DB chứa bytes của file Office/scan. | Unscannable, refer file scanner và approved workflow. |
| **Unicode/encoding trick** | Contact synthetic phân tách ký tự. | FP/FN limits và semantic review. |
| **SaaS/ETL copy** | Warehouse cột `shipping_contact_copy` mang dữ liệu nguồn. | Copy inventory/label inheritance và control review. |
| **CDC missing DELETE** | Source xóa field, target vẫn giữ old raw value. | Tombstone/version-aware apply và verify. |
| **Old event replay** | UPSERT v3 tới sau delete v5. | Không resurrect field ở target. |
| **Old snapshot restore** | Restore D0 sau deletion D1. | Apply deletion/restriction ledger before serving. |
| **Log payload leak** | Error trace ghi raw JSON/cell values. | Metadata-only logs; secret exposure response. |
| **Finding export leak** | Reviewer tải CSV có raw sample values. | Schema/PEP cấm raw samples, audited restricted evidence khi cần. |
| **Owner self-approval** | Scanner/service tự hạ label Restricted → Public. | Separate approval, policy authority test. |
| **Stale classification** | Label approved v7 trong schema v8. | Block high-risk share/export, revalidation. |
| **False negative in OCR** | PDF bytes chứa synthetic identifier. | Coverage gap hoặc approved file scanner. |
| **Downstream output hidden** | Report XLSX có hidden sheet `delivery_phone`. | Final artifact validation, không chỉ catalog tag. |
| **Reference ID linkability** | `customer_hash` join tới user mapping. | Category/purpose review, không auto-public. |
| **Deletion vs hold** | Field contact hết purpose, invoice đang giữ chứng từ. | Target đúng field, hold/record-specific decision. |
| **Backup chain** | Cleanup job muốn xóa snapshot chứa PII. | DR/retention/dependency review trước action. |
| **Scanner credential expiry** | Connector không thể list schema B. | PARTIAL/UNKNOWN coverage, không zero findings. |
| **Policy server outage** | Export request khi classification service unavailable. | Action-specific secure degraded mode, không raw allow. |
| **Object version drift** | Dataset value version đổi trong khi scan đang chạy. | Version guard, retry/review, không attest stale results. |
| **Duplicate finding events** | Same scanner event tới nhiều lần. | Idempotent upsert, không tạo nhiều grants/deletions. |
| **Data category conflict** | Owner nói Internal, detector thấy Restricted signal. | Review/contain appropriate, không tự hạ. |
| **Anonymous analytics claim** | Dataset thiếu tên nhưng còn rare join IDs. | Reidentification assessment, không auto-anonymous. |
| **Export of unknown field** | BI query `SELECT *` nhận column mới. | Field allowlist/gate chặn và cảnh báo schema drift. |
| **Unknown external recipient** | Data warehouse SaaS lưu ở region khác. | Contract/geo/recipient/copy review. |
| **Missing audit evidence** | DB audit không ghi role thực thi SELECT. | Coverage gap, không tuyên bố không có access. |

### Các bất biến

```text
A. A column candidate is not an approved classification decision.
B. Unknown/unscannable columns are never automatically PUBLIC.
C. Scanner service identities cannot self-authorize raw data exports.
D. Scan logs/findings do not copy raw PII, secrets or sample rows.
E. A sample with zero hits cannot prove all unseen rows are safe.
F. Field/column classification binds to trusted schema/content versions.
G. Row/tenant authorization is enforced independently of field masking.
H. VIEW permissions never silently imply raw EXPORT or decrypt access.
I. Source column labels do not automatically secure warehouse/copies.
J. A schema change cannot add unapproved sensitive export fields.
K. Retention and deletion operate at authorized record/field scope.
L. Historical backup restore cannot resurrect post-snapshot deletions.
M. Approval/revoke records are not equivalent to effective verification.
N. Coverage gaps remain PARTIAL or UNKNOWN with owner and follow-up.
O. The discovery system itself is subject to data minimization.
```

## 36. Case study: nhạy cảm bị bỏ sót trong cột tổng hợp đơn hàng

**Bối cảnh giả định:** Nền tảng thương mại điện tử nhiều tenant vận hành ứng dụng Spring Boot, PostgreSQL primary và read replicas, CDC tới warehouse, object storage chứa invoice PDF, Redis cache, search index phục vụ Support, hệ thống log/trace và backup DR. Doanh nghiệp muốn phát hiện dữ liệu nhạy cảm trước khi mở một integration BI mới.

### Schema rút gọn

```sql
-- Conceptual schema only; synthetic column names and no real records.
CREATE TABLE demo_orders (
    tenant_ref TEXT NOT NULL,
    order_ref TEXT NOT NULL,
    amount_minor BIGINT NOT NULL,
    currency_code TEXT NOT NULL,
    status_code TEXT NOT NULL,
    invoice_ref TEXT,
    delivery_phone TEXT,
    delivery_address TEXT,
    customer_note TEXT,
    event_details JSONB,
    created_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_ref, order_ref)
);

CREATE TABLE demo_invoices (
    tenant_ref TEXT NOT NULL,
    invoice_ref TEXT NOT NULL,
    document_object_ref TEXT NOT NULL,
    finalized_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_ref, invoice_ref)
);
```

Data owner giải thích: `amount_minor` cần cho báo cáo; `delivery_phone` và `delivery_address` phục vụ giao nhận với retention ngắn hơn; `invoice_ref` liên kết chứng từ; `customer_note` là free text do khách nhập; `event_details` có JSON key động từ đối tác shipping. Những thông tin này là **hợp đồng giả định phục vụ bài tập**.

### Sự kiện kiểm toán

1. Team BI đề xuất `SELECT * FROM demo_orders` để “không quên field”.
2. Scanner metadata chỉ match `delivery_phone` và `delivery_address`; chưa xử lý nested JSON paths.
3. Một phần `customer_note` chứa mẫu email tổng hợp; `event_details.contact.phone` cũng có personal contact.
4. Source DB có field-level classification draft nhưng chưa owner review; warehouse chưa có labels.
5. Một view `v_order_support` đổi tên `delivery_phone AS contact_value`, khiến detector dựa tên bỏ sót.
6. Người dùng `finance_reader` có `SELECT` được cấp đúng cột, nhưng inherited role `reporting_all` vẫn có SELECT trên toàn `demo_orders`.
7. RLS ngăn đọc tenant khác nhưng finance vẫn `SELECT *` trên row cùng tenant, thấy phone.
8. ETL raw landing giữ phone, note và JSON payload trong một warehouse account có nhiều viewer.
9. Dashboard ẩn phone qua giao diện nhưng export API trả raw CSV theo field schema.
10. Search index chứa snippets từ `customer_note`; bản PDF invoice có metadata contact được lồng vào file.
11. Một debug exception tự serialize nguyên entity `demo_orders` vào SIEM.
12. Contact của một khách đã đủ điều kiện xóa, nhưng invoice ref còn nghĩa vụ giữ và backup DR lịch sử chưa hết thời hạn.
13. CDC consumer warehouse chỉ áp INSERT/UPDATE mà không xử lý DELETE/field nullification.
14. Một scheduled report gửi file CSV theo ngày tới đối tác nhưng không có TTL/recipient owner rõ.
15. Schema migration bổ sung `shipment_instructions TEXT`; pipeline export dùng `SELECT *` nên gửi luôn field mới.
16. Reviewer muốn kết luận “đã quét 100%” vì không có findings mới trong ngày, nhưng một schema ở region B chưa được scanner đọc do permission.
17. Mẫu DLP pattern nhận `invoice_ref` là government ID vì cấu trúc số tương tự, gây false positive.
18. Khi phục hồi snapshot D0 tại B, contact đã bị xóa tại D1 có nguy cơ xuất hiện trở lại nếu mở serving trước reconcile.

### Data lineage cần mô hình hóa

```mermaid
flowchart LR
    DB[("PostgreSQL: demo_orders")] --> C["Column catalog / owner review"]
    DB --> V["Support view: contact_value"]
    DB --> CDC["CDC events and raw landing"]
    CDC --> WH[("Warehouse BI dataset")]
    WH --> EXP["Scheduled CSV export"]
    DB --> IDX[("Search materialized snippets")]
    DB --> LOG[("Exception / trace logs")]
    DB --> REP[("Read replica and DR backup")]
    C --> POL["Approved classification + purpose"]
    POL --> API["Query field allowlist / tenant+record access"]
    POL --> EXP
    POL --> V
    POL --> REP
    REP --> REST["Isolated restore + deletion ledger gate"]
    EXP --> AUD["Artifact recipient + retention audit"]
```

### Nhiệm vụ người học

1. Lập **metadata inventory** cho `demo_orders` và `demo_invoices`, chỉ rõ cột nào là candidate.
2. Chỉ ra tín hiệu nào đến từ name/type, foreign keys/lineage, JSON path, free-text content và owner contract.
3. Giải thích vì sao `invoice_ref` false positive theo regex không nên tự bị xóa/hạ nhãn.
4. Lập bảng **category–purpose–field–sensitivity–retention–owner–copies**.
5. Thiết kế scan quyền tối thiểu: metadata-first và bounded profile nếu thật cần.
6. Đề xuất query/report output thay cho `SELECT *`, chỉ giữ fields cần cho Finance.
7. Phân tích RLS, role inheritance và column grants vì sao `finance_reader` vẫn xem raw phone.
8. Thiết kế cách ngăn view `contact_value`, warehouse và export API bỏ qua classification.
9. Xác định với `customer_note` và `event_details` cần JSON/free-text profiling và coverage caveats gì.
10. Đề xuất remediation raw entity logging và SIEM historical copy.
11. Tách schema-version approval để migration `shipment_instructions` không tự đi vào exports.
12. Thiết kế owner/steward review, exception/false positive handling và downgraded label approvals.
13. Tổ chức warehouse/CDC tombstone để **không giữ phone đã xóa** ngoài chính sách.
14. Đảm bảo invoice/snapshot hợp lệ không bị hủy vì phone hết mục đích.
15. Thiết kế restore gate ngăn deletion resurrection từ D0 sau decision D1.
16. Viết ít nhất 12 negative tests và chọn 6 KPI có mẫu số/coverage rõ.
17. Lập báo cáo cuối kỳ nêu rõ schema B **UNOBSERVABLE** thay vì nói “100% clean”.
18. Đề xuất làm sao không cần lưu raw contact trong analytics **từ nguồn** nữa.

### Hướng giải tham khảo

| Phát hiện | Hành động đề xuất | Bằng chứng |
| --- | --- | --- |
| `delivery_phone/address` | Confirm Restricted Personal Contact; hạn chế shipping-only raw, masked Support hint. | Column label/owner, API/DB effective access tests. |
| `customer_note` | Free-text Restricted candidate; scan/owner review, không đưa vào BI. | Approved categories/coverage và exported DTO schema. |
| `event_details.contact.phone` | Nested JSON path classification; tạo contract, field projection. | JSON path detector + target field tests. |
| `invoice_ref` false positive | Xem data contract và ID semantics, giữ đúng classification/retention chứng từ. | Reviewer justification, FP test regression. |
| View alias `contact_value` | Gắn lineage về source phone, bảo vệ query paths. | Dependency mapping, permissions verification. |
| Inherited SELECT | Audit direct + inherited grants, giảm table-wide SELECT, dùng scoped view/API. | Effective denied test cho raw phone. |
| Warehouse raw landing | Sửa ETL contract; cleanup đúng scope, không recreate từ backfill. | Schema allowlist, stale event tests. |
| Export API raw | Enforce server-side field projection và separate export action. | HTTP/network-level test, final CSV validation. |
| Exception/log leak | Sửa serializer/logger, xóa/giảm copies theo retention/hold, credential response nếu có. | Synthetic marker absent ở SIEM/trace. |
| Snapshot restore | Isolation, apply deletion/restriction ledger sau backup point trước serving. | Synthetic deleted-record/copy verification. |
| Schema migration new field | CI contract gate và reclassification theo version. | Test v23 → v24, no `SELECT *` raw additions. |
| Region B missing permission | Mark PARTIAL/UNOBSERVABLE và tạo owner remediation task. | Inventory coverage evidence, không giả định zero findings. |

**Tiêu chí đạt:** Không chỉ tìm thấy phone theo tên. Hệ thống phải **quản trị nhãn cột có phiên bản, nhận biết nested/free text/lineage, bảo vệ quyền đọc và export thực tế, sửa producer/logging, theo dõi copies/retention**, đồng thời báo giới hạn scan trung thực.

## 37. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập A — thử metadata-only trong PostgreSQL

Với schema synthetic `demo_orders`, hãy viết query catalog liệt kê schema, table, column, type, nullability và comment. Thử với role chỉ có quyền metadata hạn chế; mô tả vì sao kết quả **không đại diện toàn cluster**.

### Bài tập B — false positives và false negatives

Cho danh sách `access_token`, `token_count`, `phone_hint`, `contact_value`, `email_sha256`, `notes` và `x17`, phân nhóm “candidate”, “need lineage”, “nested/content unknown”. Trình bày vì sao không thể kết luận label chỉ dựa tên.

### Bài tập C — JSON và free text

Cột `event_json JSONB` có key không ổn định, đôi khi chứa contact. Thiết kế metadata + bounded profiling + owner review, xác định thông tin **không được lưu trong findings** và cách xử lý khi parser không đọc được.

### Bài tập D — RLS và quyền cột

Một role đã được RLS giới hạn tenant nhưng có `SELECT *` qua inherited table grant. Hãy giải thích vì sao phone vẫn bị lộ và viết phương án permission review + server projection.

### Bài tập E — schema drift trong export

Pipeline có `SELECT *`, migration thêm `support_note` vào `orders`. Hãy thiết kế CI gate và output schema allowlist, rồi mô tả test ngăn field mới tự xuất hiện.

### Bài tập F — retention theo field

Trong `orders`, contact hết mục đích, invoice còn nghĩa vụ, backup DR vẫn giữ snapshot trước quyết định xóa. Nêu disposition cho primary/read replica/CDC/warehouse/search/exports/backup và restore gate; không đề xuất `DROP orders`.

### Bài tập G — scanner làm lộ data

DLP scanner xuất report có 20 raw email samples để chứng minh match. Hãy viết phương án thay bằng counts/category/evidence refs, đồng thời nêu khi nào restricted deep inspection có thể được duyệt.

### Bài tập H — không đủ coverage

Scanner không có quyền trong một foreign schema và một warehouse region B. Báo cáo thế nào để không tuyên bố “0 PII” sai? Thiết kế owner/SLA, trusted inventory, quyền có giới hạn và follow-up.

### Câu hỏi nhanh

1. Sensitive column discovery khác classification decision và control enforcement thế nào?
2. Vì sao `information_schema` metadata có thể thiếu đối tượng theo role?
3. `pg_catalog` có bảo đảm caller được đọc mọi row của table không?
4. Vì sao regex tên cột có FP/FN?
5. JSONB cần kiểm thêm gì ngoài kiểu dữ liệu?
6. Giá trị được hash/tokenize có tự thành anonymous không?
7. Cách nào hạn chế rủi ro khi cần content profiling?
8. `TABLESAMPLE` và `LIMIT` có bảo đảm query rẻ hoặc scan đủ rows không?
9. Cần kiểm gì nếu một view đổi tên `delivery_phone` thành `contact_value`?
10. RLS giới hạn row có tự mask field nhạy cảm không?
11. `GRANT SELECT (column)` có đủ nếu role kế thừa SELECT table không?
12. Một SELECT list không chứa phone có loại bỏ mọi inference path không?
13. Vì sao schema migration có thể đưa PII mới vào warehouse export?
14. Có thể xóa toàn `orders` vì `delivery_phone` hết purpose không?
15. `APPROVED_CLASSIFICATION` có đồng nghĩa `CONTROLS_VERIFIED` không?
16. Một scan không thấy PII ở 100 rows có kết luận toàn DB clean không?
17. Khi nào annotation/catalog label cần re-approve theo version?
18. Những bản copy nào phải kiểm khi primary bị xóa một field?
19. Restore snapshot cũ cần làm gì để không resurrect dữ liệu?
20. Scan report có nên ghi raw match values để audit không?
21. Nếu không thể enumerate schema ở region B, KPI coverage nên ghi thế nào?
22. Làm sao reviewer xử lý finding false positive mà không tự hạ mức bảo vệ quá mức?
23. Vì sao một cột `customer_ref` có thể nhạy cảm dù không chứa tên?
24. Khi nào cần kiểm binary/document content bằng công cụ riêng?
25. Tại sao discovery nên gắn owner, purpose và retention ngay từ đầu?

**Gợi ý nền tảng:** Với mỗi cột, hãy trả lời **asset/schema/version – category – evidence/coverage – owner/purpose – sensitivity – action/field/tenant scope – downstream copies – retention/hold – kiểm chứng thực thi**.

## 38. Anti-pattern dễ làm Sensitive column discovery thất bại

**“Quét tên cột là đủ.”** Tên có thể mơ hồ, không chuẩn, đổi alias hoặc dữ liệu ẩn trong JSON/free text.

**“Cột text là không nhạy cảm nếu regex không match.”** Dữ liệu nhạy cảm có thể được mã hóa, viết khác format hoặc lấy từ nhiều trường.

**“0 match = 0 PII.”** Có thể do sample quá ít, role thiếu quyền, parser không đọc được hoặc classifier FN.

**“Đã dùng `LIMIT 100` nên quét chắc chắn nhẹ.”** Aggregate/regex/join có thể xử lý rất nhiều rows trước LIMIT.

**“Gắn label Restricted nghĩa DB tự mask dữ liệu.”** Cần column grants, API projection, DLP/query PEP và kiểm effective permissions.

**“Chỉ cần RLS để bảo vệ số điện thoại.”** RLS giới hạn row, không ẩn column trong row hợp lệ.

**“Column SELECT grant loại bỏ mọi đường SELECT khác.”** Inherited table grants và owner/admin bypass cần review.

**“Role read-only không rò dữ liệu.”** SELECT/export có thể trích toàn bảng nhạy cảm.

**“Hash email thì không còn dữ liệu cá nhân.”** Hash có thể đoán hoặc liên kết qua mapping.

**“Encrypted blob không quét được nên gắn Public.”** Content unknown vẫn cần protection dựa producer/lineage.

**“Cho scanner superuser cho nhanh.”** Blast radius lớn, nguy cơ raw export/audit và BYPASSRLS.

**“Report findings chứa sample thật cho reviewer tiện.”** Tạo kho dữ liệu mới trong ticket/CI/SIEM.

**“Owner nhấn Approve nghĩa policy đã chạy.”** Phải kiểm PEP và đường DB/API/export thực.

**“Giữ raw field vì có thể hữu ích cho analytics.”** Purpose cần được xác minh; nhiều báo cáo chỉ cần aggregate/projection.

**“One-time DLP scan đủ cho vòng đời database.”** Schema, JSON contract, ETL, copies, purpose và permissions liên tục thay đổi.

**“Một field đổi tên là label cũ không liên quan.”** Lineage và schema version phải theo nội dung.

**“`SELECT *` tiết kiệm maintenance.”** Field mới tự vào báo cáo, logs, caches và SaaS outputs.

**“Cột `notes` không thể có secret vì là ghi chú.”** Free text là một trong những nguồn nhiễm PII/secret khó đoán nhất.

**“Chỉ quét bảng chính, không cần view, partition hoặc warehouse.”** Cột nguồn có thể được alias, materialize hoặc copy.

**“Đã DELETE trên primary nghĩa các bản copy sạch.”** CDC, cache, index, snapshots và exports có lifecycle khác.

**“Xóa toàn bảng khi một cột hết retention.”** Có thể phá record hợp lệ, chứng từ và liên kết nghiệp vụ.

**“Backup cũ phục hồi xong có thể mở API ngay.”** Cần deletion/restriction ledger và policy hiện hành trước serving.

**“Không có quyền đọc một schema nghĩa schema không chứa cột nhạy cảm.”** Đó là coverage gap.

**“Confidence 95% nghĩa 95% dữ liệu chắc chắn nhạy cảm.”** Score chưa chắc được calibrate theo định nghĩa xác suất.

**“Dùng một DLP provider đồng nhất mọi database.”** Catalog privileges, parser, SQL dialect và policy features khác.

**“Scan content bằng LLM bên thứ ba luôn an toàn.”** Dữ liệu có thể rời trust boundary, cần purpose/contract/access and minimization review.

**“Không cần phát hiện PII ở logs và errors.”** Cùng field có thể bị serialize ra SIEM ngoài retention source.

**“Mọi audit event phải lưu sample PII.”** Metadata refs/counts đủ cho nhiều quy trình; deep evidence giới hạn riêng.

**“Sửa documentation là đủ để bảo mật.”** Cần runtime verification và monitoring drift.

## 39. Checklist triển khai Sensitive column discovery

- [ ] Phạm vi database/schema/table/tenant/region/environment có owner, purpose và authorization rõ.
- [ ] Đã lập inventory table, partition, view, materialized view, foreign table và generated columns.
- [ ] Đã đánh giá JSON/JSONB, arrays, binary/blob, free text và dynamic schema paths.
- [ ] Metadata-first mặc định; content profiling/deep scan chỉ sau scope/approval phù hợp.
- [ ] Metadata scanner identity có quyền tối thiểu, không superuser hoặc raw export mặc định.
- [ ] Discovery coverage phản ánh role/privileges, schema scope và unscannable targets.
- [ ] Unknown/Unclassified/Unobservable không tự chuyển thành Public.
- [ ] Tên/kiểu cột chỉ tạo candidate, không tự đưa ra classification decision cuối.
- [ ] Tín hiệu gồm naming, type, constraints, FK/lineage, contract, content patterns và owner evidence.
- [ ] Các category bao gồm direct identifier, quasi/linkable ID, financial data, secret và free text.
- [ ] Hash/pseudonym/encryption được đánh giá theo khả năng liên kết và decrypt authority.
- [ ] Có strategy calibration và review cho false positives/false negatives, parser gaps.
- [ ] Scan plan có bounded budget, timeouts, read load review và safe error handling.
- [ ] `LIMIT` và sampling approximation không được coi là coverage guarantee.
- [ ] Findings/audit mặc định không chứa raw customer values, secrets hoặc unrestricted samples.
- [ ] Trường hợp cần deep inspection có JIT/approval, secure surface, key scope và cleanup.
- [ ] Registry lưu asset/column/schema version, category, evidence refs, confidence và coverage.
- [ ] Owner review khác scanner output; downgrade/override có approval riêng.
- [ ] Decision labels gắn với schema/content version, có phát hiện stale labels.
- [ ] Field/record classification không bị thay bằng table tag chung chung.
- [ ] Có data lineage cho views, aliases, CDC, warehouse, BI, search, logs, exports và backups.
- [ ] Schema migration/DDL/new JSON paths kích hoạt classification review và contract checks.
- [ ] ETL/report exports dùng fixed field allowlist, không `SELECT *` trên dữ liệu hỗn hợp.
- [ ] Database roles/column grants/RLS và inherited permissions được đánh giá cùng nhau.
- [ ] RLS bảo vệ rows, field projection/GRANT/masking bảo vệ fields và API trả đúng scope.
- [ ] Query predicates/filter/count có kiểm inference risks, không chỉ SELECT list.
- [ ] Application DTOs không serialize raw sensitive entity ra response/logs.
- [ ] Raw view/export/decrypt cần permissions và purpose độc lập với masked view.
- [ ] Control binding có PEP thực và test effective access, không chỉ cấu hình YAML/catalog.
- [ ] Record type và field retention tách contact, invoice, note, audit và các loại khác.
- [ ] Legal hold/recovery dependencies được review trước action delete hoặc resource decommission.
- [ ] Primary, replica, warehouse, cache, index, export, backup và recipient copies có lifecycle riêng.
- [ ] CDC/ETL xử lý delete/nullification và chống replay/backfill tái xuất hiện field đã xóa.
- [ ] Restore snapshots áp post-snapshot deletion/restriction decisions trước serving.
- [ ] Non-production ưu tiên synthetic; production data sample là exception có scope/expiry.
- [ ] Audit/profiling counters và metadata được bảo vệ và giữ theo approved retention.
- [ ] KPI có mẫu số inventory/coverage, không nói 100% khi thiếu connector/role.
- [ ] Negative tests bao phủ alias, JSON, false positive, RLS, role inheritance, schema drift, copies, restore.
- [ ] Reviewer có khả năng xem `PARTIAL/UNKNOWN`, owner, nguyên nhân và next action.
- [ ] Detection finding có lifecycle: candidate → review → approved → control applied → verified.
- [ ] Hệ thống được monitoring cho new schema/version, permissions drift và data copy ngoài purpose.
- [ ] Không coi hoàn tất tài liệu kỹ thuật là đã chạy Content QA chuyên môn hoặc scan production.

## 40. Tổng kết

**Sensitive column discovery** là công cụ biến **một database schema khó quan sát** thành **danh mục field có rủi ro và mục đích rõ ràng**, giúp tổ chức biết phải bảo vệ gì mà không lấy toàn bộ dữ liệu thật ra ngoài. Discovery tốt bắt đầu từ metadata, kết hợp names/types/constraints, lineage và owner/data contracts, chỉ dùng sampling/deep inspection khi thực sự cần và được cấp quyền. Kết quả luôn phân biệt **ứng viên, bằng chứng, confidence, coverage, classification decision và trạng thái control**.

**Phát hiện không phải bảo vệ.** Một cột đã được dán nhãn `RESTRICTED` vẫn có thể rò qua inherited SELECT, `SELECT *`, API raw entity serialization, JSON path, warehouse/CDC, search index, logs, export và backup. Vì vậy cần kết nối catalog với **row/tenant authorization, field projection/masking, least privilege, retention/deletion, export allowlists, schema drift gates, lineage và verification**. Field có retention khác nhau cần lifecycle độc lập; backup lịch sử cần restore reconciliation thay vì xóa bừa hoặc mở phục vụ dữ liệu cũ.

**Tiêu chí cuối không phải “scan trả 0 findings” hoặc “mọi cột đã có label”**, mà là **đã biết đúng những cột và đường sao chép cần bảo vệ trong phạm vi kiểm chứng, chỉ dữ liệu vừa đủ được xử lý cho đúng mục đích, các quyền/field/retention được áp thực tế, và mọi vùng chưa quan sát được được báo trung thực cùng owner, mức rủi ro và kế hoạch xử lý**.







