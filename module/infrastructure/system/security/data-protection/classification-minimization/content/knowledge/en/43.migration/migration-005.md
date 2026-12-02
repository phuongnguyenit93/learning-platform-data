# Destination classification

## Mục tiêu học tập

Sau bài **Destination classification**, người học có thể:

- Giải thích **phân loại dữ liệu tại đích trong quá trình migration** là việc xác định và kiểm chứng nhãn, danh mục nhạy cảm, mục đích, tenant, chủ thể nhận và yêu cầu bảo vệ của **dữ liệu sau khi chuyển đổi và được lưu/xử lý tại hệ đích**; không chỉ sao chép một chuỗi `classification` từ nguồn.
- Phân biệt **source classification**, **destination classification**, **data-product classification**, **field-level classification**, **derived-data classification** và **control eligibility**.
- Thiết kế đường truyền metadata đáng tin cậy từ **source inventory → extraction → staging → transformations → target schema/field → target classification → enforcement → verification**, bao gồm mapping không biết nhãn, thay đổi schema và bản sao phát sinh.
- Xác định lúc nào cần **bảo toàn/tăng mức bảo vệ**, lúc nào có thể **hạ nhãn có điều kiện** qua một quy trình declassification được phê duyệt, và vì sao masking/pseudonymization/aggregation không tự chứng minh dữ liệu đã anonymous.
- Tách **nhãn bảo mật**, **data category**, **purpose/legal obligations**, **jurisdiction/region**, **retention**, **access scope** và **approved recipient** thành các chiều kiểm soát, tránh dùng một nhãn duy nhất để quyết định mọi thứ.
- Xác minh việc mapping nhãn và quyền kiểm soát trong migration từ database sang cloud warehouse, object store, SaaS, BI, backup hoặc AI vector store, kể cả cache, logs, event stream, dead-letter queue, snapshot và CI/test exports.
- Xây dựng **data mapping contract, manifest, reconciliation, policy-as-code, quarantine gates, cutover/rollback criteria** và evidence đủ để giải thích từng field/dataset được gắn nhãn tại đích bằng cơ sở nào.
- Sử dụng ví dụ **PostgreSQL/SQL, Java/Spring Boot, YAML/JSON, Mermaid** để kiểm tra target labels, access policies, copy semantics, downgrade approvals và hành vi fail closed.
- Thiết kế kiểm thử **source↔destination labels, nested fields, schema drift, partial loads, retries/CDC, tenant isolation, masking, KMS, retention, backups, purpose/processor scope và rollback** bằng dữ liệu tổng hợp.
- Phân tích case study, risk register, metric coverage, runbook xử lý misclassification và checklist nhằm chuyển từ “migration kết thúc không lỗi” sang “dữ liệu tại đích được phân loại, bảo vệ và quản trị đúng”.

Bài thuộc chương **Migration** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng tới **kiểm kê và gắn nhãn dữ liệu, tối thiểu hóa theo mục đích và phạm vi chia sẻ, masking, retention, deletion và bảo vệ log/bản sao/dữ liệu kiểm thử trên toàn vòng đời**. Vì thế bài này tập trung vào một câu hỏi kiến trúc rất cụ thể: **khi dữ liệu được chuyển, trộn, tổng hợp, sao chép hoặc biến đổi sang hệ mới, nhãn và các điều kiện bảo vệ tại đích còn đúng hay không?**

> **Lưu ý phạm vi:** Các lớp nhãn, số liệu, thời hạn và chính sách dưới đây là ví dụ kỹ thuật–quản trị, không phải tiêu chuẩn pháp lý hoặc cấu hình có thể tự động áp dụng ở mọi tổ chức. Cần đối chiếu luật, hợp đồng, loại dữ liệu, nền tảng và policy nội bộ. Migration thành công về bytes/row count **không đồng nghĩa** phân loại dữ liệu tại đích đã đúng.

## 1. Destination classification là gì?

**Destination classification** là kết quả đánh giá và ghi nhận **độ nhạy cảm cùng các thuộc tính chính sách của dữ liệu ở hệ nhận sau migration**, dựa trên nguồn gốc, phép biến đổi, nội dung thực, ngữ cảnh sử dụng, bên nhận, khả năng liên kết/khôi phục và các ràng buộc đang có hiệu lực.

Khái niệm không chỉ áp dụng cho bảng cuối cùng. Nó bao gồm:
- Bảng, cột, tài liệu và nested fields trong database đích.
- File CSV/Parquet/JSON và export packages.
- Warehouse table, view, materialized view, BI extract.
- Event topic, replay buffer, CDC topic, dead-letter queue.
- Caches, search indexes và temporary staging.
- Backup snapshots, object versions và DR restores.
- SaaS vendor application, support attachment.
- AI prompt/context, embedding/vector index, output/evaluation sets.
- Logs, audit events và migration diagnostic artifacts.
- Test/CI datasets phát sinh từ dữ liệu migrated.

### 1.1. Nguồn và đích có thể khác cả cấu trúc lẫn rủi ro

Ví dụ bảng nguồn:

```text
source.customers:
  customer_id          -> INTERNAL_IDENTIFIER
  full_name            -> PERSONAL_CONTACT
  phone_number         -> PERSONAL_CONTACT
  home_address         -> PERSONAL_ADDRESS
  payment_token        -> FINANCIAL_TOKEN
  customer_notes       -> UNSTRUCTURED_REVIEW_REQUIRED
```

Migration chuyển thành:
- `target.shipment_delivery` chứa tên/số điện thoại/địa chỉ.
- `target.weekly_delivery_kpi` chỉ chứa số lượt giao theo vùng.
- `target.support_case_search` chứa text extracted từ ghi chú.
- `object_store/migration/raw_dump` chứa mọi cột nguồn.
- `logs/migration_failure` vô tình có row plaintext.

Đích KPI có thể có yêu cầu khác đích hỗ trợ; raw dump có thể vẫn nhạy cảm ngang nguồn; log thất bại có thể là **bản sao mới ngoài chủ đích**. Vì thế **phân loại theo từng target data product/field/representation**.

### 1.2. Nhãn không bảo vệ dữ liệu nếu không có controls

Một table đích được gắn `RESTRICTED` vẫn có thể public trong object ACL. Ngược lại một database encrypted chưa được phân loại có thể không được quản trị retention. Cần chứng minh riêng:
1. Nhãn đúng theo policy.
2. Access/field/tenant permissions đúng.
3. Encryption/key controls đúng.
4. Purpose/recipient/location được chấp thuận.
5. Log/backup/retention/copy controls có hiệu lực.
6. Tests và evidence phù hợp phạm vi.

### 1.3. Đích có thể phát sinh độ nhạy cảm **cao hơn**

Một tập nguồn chứa hành vi tương tác chưa định danh khi kết hợp với user account ở warehouse tạo profiling có thể cho phép nhận diện cá nhân. Một unique device ID trong hệ A và purchase history trong hệ B có thể được liên kết. **Không mặc định label của dữ liệu dẫn xuất chỉ bằng nhãn cao nhất của đầu vào** nếu linkage/context làm tăng risk.

### 1.4. Migration không có “đích cuối” duy nhất

Sau primary cutover, old source vẫn có thể giữ bản sao, staging objects còn tồn tại, vendor/BI có extracts và DR backups có snapshots; đánh giá `destination_classified=true` của một table không thay **copy lineage inventory**.

## 2. Phân biệt source label, target label và target control

### 2.1. Source classification

Đây là nhãn/tags kèm evidence tại **nguồn ở thời điểm extraction**. Ví dụ `customer_phone: PERSONAL_CONTACT` có thể được phê duyệt bởi data owner.

### 2.2. Destination classification

Nhãn áp vào **đối tượng nhận** và phải tính đến:
- Source categories/lineage.
- Field transformations.
- Destination co-location/joins.
- Query/access/publication surface.
- Purpose and audience.
- Possibility of re-identification.
- Regions/processors/retention.
- Unknown data classes/unsupported types.

Nhãn không được lấy từ body do caller/ETL job tự khai nếu không có trusted policy validation.

### 2.3. Policy control obligations

Một data class có thể yêu cầu:
- Encryption at rest/in transit.
- Tokenization/masking/projection.
- Tight authorization/ABAC.
- DLP/export approval.
- Restricted region/processor.
- Retention/delete/hold policy.
- Audit/redaction.
- Copy and DR controls.

Các nghĩa vụ này **không chỉ là nhãn**: cần đối chiếu với actual target settings.

### 2.4. Cách đọc một classification record

```yaml
asset_ref: target_shipping_delivery_v3
field_ref: recipient_phone
source_field_ref: source_customers_v2.phone_number
sensitivity_label: CONFIDENTIAL
data_categories:
  - PERSONAL_CONTACT
processing_purpose_ref: DELIVERY_FULFILLMENT
tenant_scope_ref: SERVER_ASSIGNED_TENANT
recipient_scope_ref: APPROVED_CARRIER_ONLY
classification_state: VERIFIED_CURRENT
classification_policy_version: CLASS_POLICY_V4
lineage_evidence_ref: LINEAGE-TEST-42
controls:
  - SOURCE_FIELD_ALLOWLIST
  - TOKENIZED_EXPORT_WHEN_POSSIBLE
  - TENANT_OBJECT_AUTHORIZATION
  - TARGET_ACCESS_AUDIT
```

Đây là mẫu logic. Không được suy `controls` là đã enforce chỉ từ nội dung YAML; cần kiểm chứng target ACL/API/output và logs.

### 2.5. Classification khác data residency

`CONFIDENTIAL` mô tả security sensitivity, nhưng không nói một record có thể lưu tại mọi quốc gia. Region and transfer policies phải là chiều riêng được review với privacy/legal/business owner.

### 2.6. Classification khác purpose

Hai bản sao cùng dữ liệu cá nhân ở source và target có thể có purpose khác. Nếu target dùng cho AI training nhưng source chỉ được thu để delivery fulfilment, **sao chép đúng nhãn không hợp thức hóa mục đích mới**.

## 3. Mô hình nhiều chiều thay vì một chuỗi `level`

### 3.1. Các chiều khuyến nghị

| Chiều | Ví dụ | Ai chịu trách nhiệm review |
|---|---|---|
| Sensitivity level | PUBLIC / INTERNAL / CONFIDENTIAL / RESTRICTED | Security governance + data owner |
| Data category | Personal contact / financial / credential / behavior | Data steward + owner + privacy |
| Data origin | User input / partner / inferred / synthetic | Source/product owners |
| Purpose | Delivery / support / analytics / testing | Business owner + privacy/legal khi cần |
| Tenant/subject scope | Tenant A / assigned shipment / protected cohort | Application/data owners |
| Recipient | Internal service / vendor / AI model | Data owner + security/third-party review |
| Location/region | Approved cloud project/region | Platform + privacy/legal |
| Retention/hold | Event start, TTL, legal hold | Data lifecycle owner + legal |
| Transformation | Mask / join / aggregation / tokenize | Data engineering + reviewers |
| Label confidence | Verified / provisional / unknown / stale | Steward + assurance |
| Access control | RBAC/ABAC/RLS/KMS/object ACL | Security/platform |
| Copy lineage | Cache / export / backup / snapshot | Data lifecycle/platform |
| Audit coverage | Source/copy access and security events | SOC/platform |

Một số chiều liên quan chặt chẽ nhưng **không thay thế** lẫn nhau. Ví dụ field dùng cho support có thể CONFIDENTIAL, nhưng vẫn không được chuyển tới một model provider chưa approved.

### 3.2. Ví dụ cấu trúc target label

```json
{
  "data_product_ref": "shipping_delivery_v3",
  "field_ref": "recipient_phone",
  "sensitivity_level": "CONFIDENTIAL",
  "categories": ["PERSONAL_CONTACT"],
  "purposes": ["DELIVERY_FULFILLMENT"],
  "tenant_scope_ref": "TENANT-TEST-A",
  "allowed_recipients": ["ASSIGNED_CARRIER_TEST"],
  "region_policy_ref": "REGION-APPROVED-TEST",
  "retention_policy_ref": "DELIVERY-CONTACT-RETENTION-V2",
  "lineage_ref": "LINEAGE-TEST-0004",
  "classification_status": "VERIFIED",
  "classification_policy_ref": "CLASSIFICATION-V4"
}
```

Ví dụ dùng refs giả, không đưa raw số điện thoại hoặc identifier thật vào catalog để minh họa.

### 3.3. Mục tiêu của many-to-many mapping

Một field có thể mang nhiều categories; một data product có nhiều purposes nhưng chỉ một subset fields được phép dùng cho một purpose. Thiết kế mapping `field × purpose × recipient × policy version` thay vì `allowed=true` chung cho cả product.

### 3.4. Nhãn effective theo view

Cùng table chứa phone và KPI:
- Internal raw view: RESTRICTED/CONFIDENTIAL.
- Approved carrier projection: chỉ name/address/phone của assigned shipments.
- Public aggregate dashboard: dữ liệu tổng hợp đủ chống small-cohort inference.
- Security audit metadata view: actor/asset/ref, không raw customer values.

Mỗi **release boundary** phải có kiểm tra hợp lệ, không suy quyền từ table label.

## 4. Hệ phân cấp sensitivity và quy tắc lan truyền

### 4.1. Lattice đơn giản — chỉ dùng khi thật sự có thứ tự

Ví dụ một thứ tự bảo vệ nội bộ:

```text
PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED
```

Nếu output trộn 2 fields INTERNAL và RESTRICTED mà **vẫn chứa thông tin restricted**, tối thiểu phải bảo vệ như RESTRICTED. Với taxonomy có thứ tự toàn phần, một quy tắc bảo thủ cho **passthrough/concatenation/join** là lấy mức nghiêm ngặt nhất.

### 4.2. Không chỉ tính max cho mọi phép biến đổi

Một approved aggregate không còn thông tin cá nhân có thể được review gắn nhãn thấp hơn. Ngược lại join, de-identified features hay embedding có thể tăng re-identification/other risks. **Label propagation** cần context-specific transformation semantics, không chỉ `max(parent_labels)`.

### 4.3. Partial order và tags không so sánh được

`FINANCIAL`, `HEALTH`, `CREDENTIAL` là **categories**, không phải mức theo trật tự cộng/trừ. Có thể cần union tags:
- `source_tags = {PERSONAL_CONTACT, CUSTOMER_ID}`
- `other_tags = {FINANCIAL_REFERENCE}`
- `target_tags = union + derived-risk tags`

Không xếp `HEALTH > FINANCIAL` nếu tổ chức chưa có chính sách như vậy.

### 4.4. Khi thiếu label nguồn

Nếu source field `free_text_note` chưa classified:
- Ghi `UNKNOWN_CLASSIFICATION`.
- Quarantine hoặc hạn chế release theo risk.
- Đề nghị owner/reviewer xác minh.
- Không tự gắn PUBLIC để pipeline chạy.
- Không hạ label theo target default.

### 4.5. Nhãn từ hệ khác phải qua mapping

Một provider dùng `SENSITIVE` còn công ty dùng `CONFIDENTIAL`/`RESTRICTED`. Cần **versioned mapping table**, policy owner, unknown-label rule, conflict handling; không dựa trùng tên string để suy tương đương.

### 4.6. Nguồn nhiều mức bảo vệ

Nếu một row chứa 1 restricted field và 20 internal fields, target table-level fallback có thể phải RESTRICTED; đồng thời cần **field-level tags** để export chính xác phần được phép. Không vì table label cao mà cho broad access tới mọi cột.

## 5. Kiến trúc tổng quan cho Destination classification

### 5.1. Dòng xử lý end-to-end

```mermaid
flowchart TD
    A[Source asset inventory, labels, purpose and tenant] --> B[Approved extraction contract]
    B --> C[Restricted landing / staging]
    C --> D[Schema mapping and transformations]
    D --> E[Destination classification evaluator]
    F[Classification and declassification policy] --> E
    G[Approved purpose/recipient/region registry] --> E
    E --> H{Current label and control gates pass?}
    H -->|Yes| I[Target data product / table / object]
    H -->|No or Unknown| J[Quarantine + gap case]
    I --> K[Target IAM/ABAC/KMS/retention enforcement]
    K --> L[Reconciliation and synthetic negative tests]
    L --> M{Cutover approval}
    M -->|Pass| N[Serve with monitored access]
    M -->|Fail| J
    N --> O[Copies, backups, logs and deletion tracking]
    P[Data owner / security / privacy review] -.-> F
    P -.-> G
```

### 5.2. Một pipeline “transform succeeded” chưa phải pass

ETL có thể load đủ 1 triệu rows nhưng:
- `customer_notes` bị map nhầm thành `PUBLIC_REMARK`.
- `tenant_id` bị mất.
- Target role `warehouse_reader` đọc mọi tenant.
- Export file tồn tại public bucket.
- KMS decrypt grant quá rộng.
- Raw failed rows được log.
- Snapshot/copy không có retention.

Cần kiểm chứng **schema, labels, purpose, privileges, data copies** cùng với row count.

### 5.3. Các điểm quyết định

| Gate | Câu hỏi | Không đạt thì sao? |
|---|---|---|
| Extract authorization | Có đúng scope/fields/tenant? | Deny extraction |
| Landing protection | Staging có encryption/IAM/TTL? | Quarantine/deny landing |
| Schema mapping | Columns/types/nested keys đầy đủ? | Stop unknown paths |
| Transformation semantics | Output có khả năng lộ/nhận diện? | Conservative label, review |
| Target classification | Label/categories/current evidence? | Mark unknown, no publish |
| Recipient/purpose/location | Destination allowed? | Deny release/escalate |
| Target effective controls | RBAC/ABAC/KMS/row policies/retention? | Fix before cutover |
| Reconciliation | Counts/lineage/security tests pass? | Hold cutover |
| Rollback | Có giữ nguyên quyền/labels khi backfill? | Prevent unsafe rollback |

### 5.4. Metadata phải đi cùng data nhưng không tin metadata bất kỳ

Một batch manifest có thể ghi labels/purposes, nhưng chỉ tin khi:
- Được tạo bởi trusted source registry/extractor.
- Có integrity/signature/hash hoặc provenance đủ theo threat model.
- Liên kết đúng source snapshot/schema version.
- Không bị caller tự sửa `RESTRICTED→PUBLIC`.
- Evaluator dùng trusted mapping/owner approvals.

### 5.5. Điều khiển ở cả migration và serving

Dù migration job chặn copy sai, một target API/SQL view có thể bỏ qua labels khi serve. Nên enforce tại **target consumer boundary**, không chỉ ETL.

## 6. Preflight inventory nguồn và đích

### 6.1. Phía nguồn cần biết

- Canonical source asset/field refs, schema versions.
- Data categories, labels, confidence, unknowns.
- Business/data owners.
- Purposes và permitted recipients.
- Tenant/object/subject keys.
- Retention/deletion/hold semantics.
- Existing copies/replicas/exports.
- Access/KMS/log/backup controls.
- Time of source snapshot.
- Source audit coverage và exceptions.

Nếu nguồn chưa được phân loại đủ, không nên “migration để rồi phân loại sau” khi đang chuyển tới môi trường ít bảo vệ hơn.

### 6.2. Phía đích cần biết

- Target account/project/region, resource identity.
- Schema/table/column/document/object paths.
- Network/publishing surface.
- Target service/data owners.
- Effective IAM, DB roles, KMS grants, RLS policies.
- Target log/trace/metrics sinks.
- Retention/TTL, backups/DR and object versions.
- SaaS/AI processors/subprocessors.
- Data access patterns and export endpoints.
- Catalog/classification engine capability.
- Destination security boundary/cross-border constraints.

### 6.3. Inventory phải chứa staging

Một batch di chuyển source DB sang warehouse thường tạo:
- Extraction job disk buffers.
- Encrypted landing bucket.
- Temporary SQL staging table.
- Transformation output intermediate.
- Rejected records DLQ.
- Row-level debug artifacts.
- Checkpoints and manifests.

Nếu các thành phần này có raw source data, **cũng phải phân loại như data-bearing destinations**, ngay cả khi tồn tại trong vài giờ.

### 6.4. Unknown/unscannable không được bỏ qua

Một vendor connector không cung cấp column-level labels cần:
- Data contract được source owner verify.
- Conservative target scope.
- Access restrictions trước ingestion.
- Owner escalation/assurance gap.
- Plan kiểm chứng tại nơi thực sự có thể quan sát.

Không tuyên “classification 100%” chỉ trên các target mà scanner đọc được.

### 6.5. Asset inventory coverage không bằng label correctness

Một table đã catalogued không có nghĩa mọi nested JSON keys, blob contents hoặc new columns đã được gắn nhãn. Preflight phải có **field/dynamic schema coverage**, đặc biệt migration từ schemaless sang relational hoặc ngược lại.

## 7. Field mapping, schema drift và metadata lineage

### 7.1. Source-to-target mapping table

| Source field | Transform | Target field | Category | Classification decision |
|---|---|---|---|---|
| `customers.name` | trim/normalize | `delivery.name` | PERSONAL_CONTACT | Keep at least source protection |
| `customers.phone` | canonicalize | `delivery.phone` | PERSONAL_CONTACT | Keep at least source protection |
| `customers.id` | tokenized join key | `delivery.customer_ref` | LINKABLE_ID | Review token mapping risk |
| `payment.token` | exclude | None | FINANCIAL_TOKEN | Not migrated to shipping |
| `order.amount` | bucket/aggregate | `weekly_revenue.band` | FINANCIAL_DERIVED | Assess cohort/re-identification |
| `support.notes` | text extraction | `support_search.content` | UNSTRUCTURED_UNKNOWN | Quarantine until review |
| `events.ip` | truncation/window stats | `traffic_summary` | BEHAVIORAL_DERIVED | Privacy review |
| `metadata.tenant_id` | verified mapping | `delivery.tenant_ref` | TENANT_SCOPE | Never trust arbitrary caller value |

### 7.2. Transform không tự làm mất nhạy cảm

- `trim()`, normalize case, parse date: thường giữ cùng nội dung.
- Format JSON→Parquet: thay representation, không làm anonymous.
- Hash phone không có salt/protection có thể reverse bằng dictionary; còn joinable.
- Tokenization giữ mapping table: vẫn có thể re-identify với quyền tương ứng.
- Generalized ZIP/age bands: giảm granularity nhưng cần đánh giá risk.
- Aggregation nhỏ: có thể suy cá nhân từ unique/rare cohorts.
- Redaction thật sự loại field ở server: có thể giảm exposure cho output, nhưng raw staging/backup vẫn nhạy cảm.

### 7.3. Bảo đảm completeness theo field

Nếu target schema có 30 columns nhưng mapping chỉ ghi 29:
- Không tự khai field cuối PUBLIC.
- Đánh dấu `UNMAPPED_TARGET_FIELD`.
- Kiểm tra default/generated columns, JSON payloads, computed values.
- Fail/review release khi missing field sensitive/unknown.

### 7.4. Mapping metadata cần version

```text
source_schema: ORDER_V4
source_label_policy: CLASS_V3
transform_code_digest: TRANSFORM_SHA_TEST_04
destination_schema: DELIVERY_V5
destination_label_policy: CLASS_V5
mapping_review_ref: MAP-REVIEW-TEST-004
effective_at: 2026-11-30T00:00:00Z
```

Một mapping được duyệt cho schema v4 có thể không còn đúng khi v5 thêm `address_free_text`. Đừng dùng approvals cũ không bound to schema version.

### 7.5. Runtime unknown keys

Document stores và Kafka events có dynamic nested keys. Sử dụng schema registry/producer contracts, safe sampling under review, type/path allowlists và runtime drift detection. Không đưa raw matched values vào shared audit để “tìm key mới”.

## 8. Phép biến đổi dữ liệu và phân loại lại tại đích

### 8.1. Passthrough, projection và normalization

Với trường giữ nguyên hoặc chuẩn hóa, giữ nguồn gốc và yêu cầu bảo vệ tương xứng. Với projection bỏ fields, target label có thể thấp hơn nếu **đầu ra thực tế không còn các categories nhạy cảm** và được review; không hạ source/staging label.

### 8.2. Join nhiều datasets

Giả sử:
- Source A: purchase history with pseudonymous account ref.
- Source B: name/email.
- Target T: join A+B.

Target cho phép liên kết hành vi với danh tính, nên cần evaluate **PERSONAL_PROFILE**/higher controls; việc chỉ giữ nhãn A hoặc B theo tên bảng là sai.

### 8.3. Derived inference

Một model output `“khách này có nguy cơ tài chính cao”` có thể là dữ liệu nhạy cảm dù nguồn đầu vào chỉ chứa các giao dịch bình thường. Phân loại theo **nội dung dẫn xuất và khả năng tác động tới chủ thể**.

### 8.4. Masking

Nếu migration ghi `phone_masked="***1234"`:
- Có thể vẫn linkable với thông tin khác.
- Source/staging chứa raw phone.
- Bảng token mapping có thể cho re-identification.
- Logs không được chứa phone raw.
- Target classification phụ thuộc use case và residual risk.

Không ghi `PUBLIC` chỉ vì có dấu sao.

### 8.5. Aggregate và small cells

Một aggregate theo vùng/tuần/tuổi có 1–2 cá thể có thể lộ. Bài học là phải test **minimum group threshold, suppression, differencing attacks và linked datasets**, nhưng không tuyên một ngưỡng k-anonymity cụ thể luôn an toàn. Hạ mức chỉ theo approved declassification review.

### 8.6. Synthetic và anonymized outputs

Dữ liệu test giả lập có thể ít nhạy cảm hơn, nhưng nếu được tạo từ production, cần provenance/attacker knowledge assessment. “Synthetic” là tên phương pháp, không tự là chứng nhận ẩn danh tuyệt đối.

## 9. Declassification, downgrade và phê duyệt có bằng chứng

### 9.1. Khi nào có thể giảm classification?

Chỉ khi output đã trải qua quá trình xử lý có chứng minh phù hợp:
- Removed sensitive fields and identifiers.
- Tested for re-identification/inference risk in context.
- No linkable mapping/material available to recipients.
- Purpose/recipient/location approved.
- Independent reviewer/owner approvals theo policy.
- Transformation and output versions pinned.
- Actual output tests pass.
- Source/intermediate copies vẫn được bảo vệ riêng.

### 9.2. Không đồng nhất downgrade với copy/masking

Nếu source = RESTRICTED, destination masked view có thể giảm rủi ro cho viewer nhưng raw table vẫn RESTRICTED. Quyết định label cần theo **asset/field/view thực tế**; một `declassify: true` tại job level không được tự downgrade mọi outputs.

### 9.3. Workflow phê duyệt

```mermaid
flowchart TD
    A[Request lower destination classification] --> B[Source lineage and transformation review]
    B --> C[Identify sensitive categories and residual linkability]
    C --> D[Data owner purpose and recipient assessment]
    D --> E[Security + privacy/legal review when applicable]
    E --> F[Independent synthetic/output tests]
    F --> G{Evidence supports change?}
    G -->|No| H[Keep conservative label; remediate]
    G -->|Yes| I[Authorized declassification decision]
    I --> J[Version-bound target label + control policy]
    J --> K[Runtime drift monitoring / revalidation]
```

### 9.4. Chỉ hạ nhãn ở output đã chứng minh

Một metadata file `target_label=PUBLIC` không được đi kèm output vẫn chứa customer emails. Runtime release gate nên verify output schema/categories và current declassification ref, không tin status từ data producer.

### 9.5. Revoke/expiry khi context thay đổi

Nếu output aggregate sau đó được join với customer directory, căn cứ downgrade có thể không còn đúng. Declassification decision phải có **scope, recipient, version, purpose, context, date và triggers** để re-review.

### 9.6. Dữ liệu source không được “xóa nhãn” theo target

Migration có thể tạo target aggregate ít nhạy cảm hơn, nhưng source raw records, staging, CDC replay, old backups vẫn giữ requirements tương ứng. Việc hạ nhãn cho target không được tự lan ngược lại làm yếu source controls.

## 10. Destination data contract và target asset model

### 10.1. Contract phải bao phủ nhiều lớp

```yaml
data_product_ref: shipping_delivery_target_v3
status: DESIGN_ONLY
source:
  asset_ref: source_orders_v4
  schema_version: V4
  classification_policy_version: CLASS_V3
destination:
  asset_ref: warehouse_delivery_target_v3
  schema_version: V3
  account_region_ref: APPROVED_TARGET_REGION_TEST
  tenant_scope: SERVER_VALIDATED
allowed_purpose_refs:
  - DELIVERY_FULFILLMENT
allowed_recipient_refs:
  - INTERNAL_DISPATCH
fields:
  - target_ref: delivery_ref
    source_ref: source_orders_v4.delivery_ref
    classification: INTERNAL
    categories: [BUSINESS_IDENTIFIER]
  - target_ref: recipient_phone
    source_ref: source_customers_v3.phone
    classification: CONFIDENTIAL
    categories: [PERSONAL_CONTACT]
  - target_ref: delivery_note
    source_ref: source_orders_v4.note
    classification: RESTRICTED
    categories: [UNSTRUCTURED_REVIEWED]
forbidden_source_fields:
  - payment_token
  - auth_secret
  - debug_raw_payload
classification_unknown_behavior: QUARANTINE_AND_REVIEW
copy_inventory_required: true
target_control_checks:
  - FIELD_PROJECTION
  - EFFECTIVE_IAM
  - TENANT_BOUNDARY
  - KEY_AND_STORAGE_POLICY
  - RETENTION_AND_BACKUP
  - SAFE_AUDIT
release_gate_ref: TARGET_CLASSIFICATION_GATE_V3
```

Đây là **logical contract**; tool ETL và target platform phải thực sự implement các rules.

### 10.2. Contract phải xác định unsupported paths

Ví dụ source JSON chứa free-text attachments mà target SQL schema không hỗ trợ classification subpaths. Nếu vẫn ingest, cần quarantine/conservative class và review; không âm thầm drop source warning hoặc coi unsupported type là public.

### 10.3. Data quality không thay security

Cùng một transform có thể kiểm row count/NOT NULL/foreign key đúng nhưng label/purpose sai. Thiết kế **data-quality gate** và **security-classification gate** tách, chia sẻ mapping evidence.

### 10.4. Contract cho copied metadata

Data classification metadata thường theo dataset/field thay vì mỗi record; nếu có row-level tags (mixed classification/tenants), cần ensure target stores/release engine preserve/evaluate row scopes. Đừng dựa mỗi table name.

### 10.5. Không cho producer tự khai allowed recipient

Một batch producer từ service bị compromise có thể thay `recipient=internal` trong manifest. Destination evaluator cần **trusted registry + authenticated workload + immutable job approval**.

## 11. Target IAM, tenant isolation và field-level authorization

### 11.1. Nhãn đúng nhưng quyền sai vẫn không đạt

Một warehouse table `PERSONAL_CONTACT` có label chuẩn nhưng role `all_analysts` được `SELECT *` thì **target controls không đáp ứng intended purpose**, dù ETL không mất một record nào. Migration review phải kiểm tra effective permissions:
- Identity: human, service, vendor, support impersonation.
- Tenant/row scope: RLS, authorized views, predicate and bypass roles.
- Column/field scope: projection, masking, dynamic policy.
- Export: SQL clients, COPY, BI underlying-data downloads.
- KMS/storage: decrypt/restore/access to backing files.
- IAM inheritance: groups, role assumption, service accounts.
- Time: JIT/ephemeral grants, revoked credentials after cutover.
- Region/recipient and incident freeze conditions.

### 11.2. Một nhãn không thay policy evaluation

Ví dụ:
- User A được xem `CONFIDENTIAL` theo corporate role.
- User A **không** được xem customer record của Tenant B.
- Vendor V được nhận một subset `PERSONAL_CONTACT` cho assigned shipment, **không** được toàn bộ CRM.

Do đó `classification_allow` là một điều kiện cần, không phải đủ. Kết hợp **classification × tenant/object × purpose × recipient × action**.

### 11.3. RLS phụ thuộc effective role và query path

Một database có RLS có thể bị bypass bởi privileged roles/owners theo cơ chế nền tảng. Security test phải dùng actual service role, BI connector user, dump/restore role và admin break-glass context. Đừng chỉ test query bằng account demo được hạn sẵn.

### 11.4. Column-level leak qua derived views

Một view `delivery_summary` có thể chứa email đã encode, `customer_ref` linkable hoặc nested JSON raw. Field-level governance cần test actual response schema và sample synthetic sentinels sau transformation; **không auto PASS** vì view được đặt tên `summary`.

### 11.5. Policy change during migration

Nếu target role grants được mở tạm cho backfill:
- Grant phải time-bound và scoped.
- Không để lại standing permission sau cutover.
- Audit who used it.
- Kiểm tra account/region/recipient.
- Revoke và verify effective role.
- Đảm bảo retry/backfill không được chạy với quyền rộng sau expiry.

## 12. Destination encryption, KMS, tokenization và masking

### 12.1. Nhiệm vụ của migration architecture

Trong luồng source→target cần xác minh:
- TLS/mTLS hoặc secure channel phù hợp.
- Encryption cho landing/object/warehouse/staging.
- Key material/management location.
- Decrypt permissions của ETL/target principals.
- Data-key/KMS grants, cross-account trust.
- Backup/snapshot encryption and restore.
- Secret storage/rotation.
- Tokenization/masking deployment points.
- Evidence of actual effective configuration.

### 12.2. Encryption không làm thay đổi bản chất dữ liệu

Một backup chứa personal contacts vẫn mang classification tương ứng dù ciphertext được bảo vệ; khi decrypt/restore, plaintext có thể quay lại. Không tự gắn label PUBLIC chỉ vì AES/TLS.

### 12.3. Re-encrypt khác declassify

Trong migration thay KMS key:
- Old source encrypted under Key A.
- Target encrypted under Key B.
- Data category/sensitivity/purpose **không tự thay đổi**.
- Cần review who can decrypt under Key B.
- Cross-region key/backup copies và revoked grants.
- Có rollback/recovery plan khi key migration lỗi.

### 12.4. Tokenization và mapping

Tokenized customer ID có thể vẫn re-identify qua mapping service hoặc join qua warehouse. Phân loại token/data product dựa linkability và quyền mapping; mapping key/vault có classification và IAM riêng.

### 12.5. Masked target không chứng minh raw staging an toàn

Một ETL dùng raw phone để sinh `***1234`, nhưng temporary table/file/failed-row logs vẫn chứa full phone. Classification phải bao phủ cả **intermediate assets**; có TTL, key, audit và cleanup evidence.

### 12.6. KMS admin và decryption tách biệt

Không cấp cùng principal quyền tạo snapshot, share cross-account, grant decrypt và restore plaintext nếu không có kiểm soát chéo phù hợp. Data migration service cần strict purpose/scoped credentials; không dùng cloud root vì nhanh.

## 13. Purpose limitation, region, processor và recipient policy

### 13.1. Migration vì thay công nghệ không tự cho purpose mới

Di chuyển DB từ cloud A sang cloud B vì scale/reliability là **cơ sở cần review theo phạm vi mục đích hiện hữu**; không tự cho phép dùng những records đó để quảng cáo, model training hoặc bán dữ liệu.

### 13.2. Data residency là thuộc tính của cả đường

Kiểm:
- Source location and legal/contract constraints.
- Landing staging region.
- Cross-region transfer endpoints.
- Target primary/replicas.
- Backup/DR vault location.
- Vendor support remote access locations.
- SaaS/AI prompt logging/subprocessor regions.
- Observability and metrics sinks.
- Egress/download recipients.

Chỉ biết region primary DB không đủ để tuyên mọi copy ở khu vực đó.

### 13.3. Recipient-specific projection

Với một carrier:
- Gửi assigned delivery ID, contact đã review, address cần thiết.
- Không gửi payment token, toàn bộ lịch sử mua hàng, private support note.
- Authorize recipient identity và shipment assignment.
- Ghi contract/data class/retention.
- Validate output tại **server boundary**, không tin caller chọn tenant/cột.

### 13.4. New cloud/SaaS destination cần review riêng

Một object bucket trong approved account khác một AI provider endpoint. Cùng payload nhưng:
- Quyền kiểm soát source và target khác.
- Hợp đồng/processor role khác.
- Data retention/logging khác.
- Deletion/correction process khác.
- Subprocessor and external region có thể khác.

Target classification có thể giữ label, nhưng **recipient approval phải độc lập**.

### 13.5. Regulatory obligations không suy từ nhãn một chiều

Các nghĩa vụ bảo vệ dữ liệu, chuyển vùng, retention, quyền chủ thể… phụ thuộc jurisdiction, category, context và contract. Security engineer cung cấp evidence và technical controls; privacy/legal xác định yêu cầu áp dụng, không để ETL policy chứa kết luận pháp lý tự động không có review.

## 14. Retention, backups, copies và deletion tại đích

### 14.1. Target retention không tự kế thừa nếu trigger khác

Source retention có thể tính từ `order_completed_at`; target warehouse có `ingested_at` mới. Nếu dùng `ingested_at + 2y` thay vì event gốc, migration có thể **kéo dài thời gian giữ dữ liệu** không có căn cứ. Contract phải xác định retention clock, legal hold/exception và chính sách target.

### 14.2. Kiểm soát bản sao trong cutover

| Data-bearing copy | Điều kiện cần |
|---|---|
| Source DB | Read permissions, classification, retention state |
| Extract archive | Restricted access, encryption, TTL, no debug leaks |
| Landing bucket | Label, versioning/ACL, approved region, cleanup |
| Temp staging table | Minimal fields, short expiry, no broad SQL readers |
| Target DB/warehouse | Labels, effective IAM/RLS, retention |
| CDC/replay buffer | Classified events, TTL, DLQ encryption/access |
| Search/Redis cache | Target data class, invalidation, TTL |
| BI export | Approved projection and recipient, file expiry |
| DR snapshot | Classified contents, KMS/restore/region constraints |
| Vendor downloaded copy | Processor/recipient lifecycle evidence |
| Observability logs | Metadata-only, safe finding refs |
| Test artifacts | Synthetic/provenance controls, cleanup |

### 14.3. Source deletion không có nghĩa target đã xóa

Migration may outlive original record deletion. Phải propagate:
- Delete/correction events.
- Tombstones for target.
- CDC idempotency and ordering.
- Search/cache invalidation.
- Object versions and archives.
- Vendor deletion/correction requests.
- Backup expiry and restore reconciliation.

### 14.4. Snapshot restore làm hồi sinh dữ liệu

Nếu source DELETE tại T1, target/backup snapshot từ T0 phục hồi tại T2, restored data có thể chứa subjects đã bị xóa hoặc rights cũ. Cần **deletion ledger và authorization reconciliation trước khi serve**. Classification evidence cũng cần revalidate vì target schemas/owners/processor policies có thể đã thay.

### 14.5. Giữ source sau cutover

Có thể cần rollback window/hold. Không tự delete source khi target chưa verified. Nhưng cũng không giữ source/landing vĩnh viễn bằng cách ghi `migration_completed` rồi quên: phải có controlled decommission plan/owners/expiry, copy inventory và verification.

### 14.6. WORM/immutable backup

Một backup immutable có thể không thể xóa ngay từng record. Điều đó cần governance về retention, restricted restore, legal hold, eventual expiry và exceptions; không đánh dấu `all_deleted=true`. Hủy key không đồng nghĩa thu hồi mọi plaintext copies đã tải.

## 15. Logs, telemetry và error-handling artifacts

### 15.1. Đường log có thể “rửa nhãn”

Một row RESTRICTED bị lỗi parse và ETL in ra:
- Raw JSON trong exception.
- SQL bind values.
- Failed row in DLQ.
- Trace span attribute.
- Debug screenshot.
- Support ticket attachment.
- Object manifest path chứa email.

Những nơi này trở thành **destination dữ liệu mới** cần classification, IAM, retention, masking, encryption và copy policy.

### 15.2. Thiết kế safe migration event

```json
{
  "event_ref": "MIG-EVT-TEST-014",
  "job_ref": "MIG-JOB-TEST-04",
  "source_asset_ref": "orders_db_v4",
  "target_asset_ref": "delivery_warehouse_v3",
  "mapping_version": "MAP-V5",
  "classification_policy_version": "CLASS-V4",
  "data_class_ref": "PERSONAL_CONTACT",
  "outcome": "TARGET_LABEL_VALIDATION_FAILED",
  "reason_code": "UNMAPPED_NESTED_FIELD",
  "record_count": 13,
  "evidence_ref": "EVIDENCE-TEST-014",
  "observed_at": "2026-11-30T08:00:00Z"
}
```

Không có name/phone/email, raw record, SQL parameter, full object signed URL, bearer token hoặc user-entered free text. Opaque IDs vẫn cần access control nếu có linkability.

### 15.3. Không sửa data-quality bằng cách log plaintext

Khi 13 rows không parse, ghi safe `reason_code` và restricted quarantine refs. Nếu analyst thật cần inspect, dùng approved secured evidence vault/limited sample với retention; không đổ full invalid rows vào shared logs.

### 15.4. Tách attempted, processed, published, downloaded

- `EXTRACT_STARTED`: job cố đọc.
- `EXTRACT_COMPLETED`: source extraction xong trong scope.
- `TRANSFORMED`: output đã được tạo.
- `TARGET_STAGED`: data đang ở landing.
- `TARGET_CLASSIFICATION_VERIFIED`: label/policy evidence đạt.
- `PUBLISHED`: target release/serving enabled.
- `DOWNLOADED`: actual transfer event theo source.
- `RETENTION_DELETED`: named target deletion được verify.

Đừng báo `PUBLISHED` chỉ vì row counts match. Một alert không tự chứng minh external exfiltration.

### 15.5. Monitoring health

Nếu source label catalog hoặc target policy evaluator unavailable, **không tự cho qua** bằng cached `PASS` quá hạn. Ghi coverage gap, hold cutover/release theo risk, kiểm tra async retry và stale evidence.

## 16. Bulk migration: extract, staging, load và publish

### 16.1. Các pha bảo vệ

1. Scope/contract/authority approval.
2. Source snapshot and source classification evidence.
3. Extract selected fields/tenants.
4. Encrypt and restrict transport/landing.
5. Validate schema/field mapping and record classes.
6. Compute destination classification after transformation.
7. Compare target policy and actual controls.
8. Load into **non-serving restricted target**.
9. Reconcile correctness/security and audit.
10. Publish/cutover after review gates.
11. Decommission temporary copies and source according to plan.

### 16.2. Không publish sau “copy successful”

Tool ETL có thể trả SUCCESS sau khi upload file, nhưng:
- Target table có all-analysts SQL read.
- File là public object.
- Tenant FK mismatch.
- Classification mapping failed.
- Unknown nested JSON fields.
- Retention TTL not configured.

Nên có state `LOAD_SUCCEEDED_UNPUBLISHED` và checklist bảo mật trước switch reader.

### 16.3. Quarantine segregation

Khi field unknown, batch record có thể được:
- Reject/quarantine entire dataset.
- Route to restricted quarantine with strongest safe controls.
- Isolate subset and hold release.
- Escalate classification review.

Không cho quarantined rows xuất hiện trong report/BI query hoặc logs. Quarantine cũng cần TTL và owner.

### 16.4. Partial failures và rollback

Một batch 1M rows có thể load 900k, 100k rejected. Không được publish 900k với label metadata đại diện source snapshot 1M mà chưa reconcile. Manifest và status per shard/partition; rollback phải thu hồi exposed permissions/copies, không chỉ delete rows.

### 16.5. Consistency và data loss

Security validation cùng với:
- Row counts by bounded partitions.
- Referential integrity/foreign keys.
- Cryptographic hashes of **safe canonicalized outputs** nếu khả thi.
- Source and target schema versions.
- Missing/extra columns.
- Tenant distribution and field projection.
- Classification coverage.
- Copy cleanup.

Hash raw low-entropy PII có thể tạo linkable identifier; không đưa per-user hashes ra metrics chung.

### 16.6. Compression/encryption

Một compressed/encrypted archive có thể che PII khỏi DLP scanner. Phân loại theo **trusted source manifest/data product**, không theo khả năng pattern scanner mở ciphertext; unknown external packages cần conservative controls.

## 17. CDC, streaming, dual-write và data drift

### 17.1. Snapshot + incremental change là hai đường

Migration database live thường dùng:
- Initial bulk snapshot.
- CDC change events.
- Replay/backfill jobs.
- Dual-write transitional period.
- Cutover and rollback streams.

Một target label policy chạy đúng với initial snapshot vẫn có thể sai khi **CDC v2 thêm field mới** hoặc DLQ giữ raw events.

### 17.2. State machine theo schema/label version

```text
SNAPSHOT_APPROVED
 → SNAPSHOT_STAGED
 → BASELINE_CLASSIFICATION_VERIFIED
 → CDC_SUBSCRIBED_WITH_SCHEMA_VERSION
 → CDC_LABEL_DRIFT_MONITORED
 → TARGET_RECONCILED
 → CUTOVER_READY
 → CUTOVER_ACTIVE
 → SOURCE_RESTRICTED
 → OLD_COPY_DECOMMISSION_REVIEW
```

Nếu CDC bị lag/out-of-order hoặc policy versions mismatch: `CUTOVER_READY=false`, không dùng “event topic running” làm assurance.

### 17.3. CDC events phải có classification

Một row-level event có before/after image, delete tombstone, headers, retry metadata. **Before image** có thể chứa sensitive field không còn ở current schema. Target downstream processor phải validate event schema/labels, retention và delivery scope; không tự public vì event type là `DELETED`.

### 17.4. Dual-write mismatch

Nếu source và target writes khác policy, có thể:
- Source mask trước export, target nhận raw từ direct API.
- Target tenant boundary rộng hơn.
- New nested field chưa có label trong CDC.
- Delete event vào source nhưng target lag.
- Logs ghi failure payload.

Cần **observed mismatch monitoring**, không chỉ unit tests.

### 17.5. Idempotency và replay

At-least-once delivery có thể ghi nhiều copies cùng event. Dùng stable event refs và idempotent sinks, nhưng đừng xoá duplicate **actual transfers** khỏi audit nếu job thực sự gửi ra ngoài nhiều lần. Phân biệt logical operation vs physical data delivery.

### 17.6. Out-of-order deletion

Một update cũ đến sau delete có thể hồi sinh record ở target. Cần ordering/version guards, tombstone semantics và restoration/deletion ledger. Khi row resurrect, classification và access controls vẫn phải apply; nếu mục đích đã hết hạn, không thể chỉ giữ nhãn đúng rồi cho serve.

## 18. Landing zone, quarantine và temporary transformations

### 18.1. Landing là destination thật

Một object bucket `migration-temp` giữ raw data 30 phút vẫn là data store nhạy cảm. Phải inventory:
- Access roles and network boundary.
- Encryption/key owners.
- Classification by input manifest.
- Object naming/metadata.
- Lifecycle TTL/versioning/replication.
- Audit and monitoring.
- Error/quarantine access.
- Location/region and processor.
- Cleanup evidence.

### 18.2. Stage có thể có nhãn mạnh hơn target published

Nếu raw input RESTRICTED rồi transform thành approved aggregate INTERNAL, **landing và transform state** vẫn RESTRICTED. Không dùng final target label để hạ security của toàn pipeline.

### 18.3. Quarantine không phải kho vô hạn

Quarantine cần owner, TTL, isolation, access approval, audit, secure deletion và capacity monitoring. Các record không qua classification không được đưa tới file download/debug ticket để triage thuận tiện.

### 18.4. Temp indexes và warehouse materialization

Staging table có thể bị warehouse auto-backup/snapshot. Khi decommission, xem retention của:
- Query result cache.
- Materialized views.
- Temp jobs and checkpoints.
- Object versioning.
- Warehouse time travel.
- Replica/backup.
- BI extracts and downstream notebooks.

Nếu không thể immediate purge do product constraints, mô tả residual copy và controlled expiry/restore policy.

### 18.5. Secret leak qua filenames

Tên object `customer-name-email-dump.csv` chứa PII ngay cả khi content encrypted. Dùng opaque job refs, no signed URL in log, restrict listing/metadata, ensure object path itself fits classification.

## 19. Warehouse, BI và analytics destination classification

### 19.1. Warehouse table vs presentation data product

Một data lake raw zone có thể RESTRICTED; curated layer có purpose and field projections; BI chart có aggregate. Không tự gán tất cả `analytics` là INTERNAL vì các lớp có dữ liệu/recipients khác nhau.

### 19.2. SQL views và underlying extracts

Một dashboard hiển thị revenue tổng hợp nhưng có nút “download underlying rows” có thể lộ raw emails. Classification review phải test:
- Chart output.
- Drill-through queries.
- CSV/Excel download.
- API integrations.
- Notebook/SQL console access.
- Scheduled email reports.
- Cached extracts.

### 19.3. De-identification và cohort size

Aggregate theo một khu vực nhỏ có thể lộ individual/rare entity. Phân loại output phải dựa người nhận, khả năng join với auxiliary data và inference tests; không coi `GROUP BY` là anonymization guarantee.

### 19.4. Data warehouse CTAS/copy

Một view sanitized có thể bị `CREATE TABLE AS SELECT` vào table mới không có labels. Có thể áp dataset default + column metadata propagation và **new table discovery gates**; phải verify actual behavior của engine, không giả định mọi platform auto propagate labels.

### 19.5. Export permissions và row counts

Một analyst chỉ được query small case sample không tự có quyền bulk export dataset. Data product release kiểm actual permission, projection, destination và file expiry; đồng thời audit completed exports/links/downloads theo semantics.

### 19.6. BI semantic layer vs raw schemas

Business metric `active_customers` có thể aggregate nhưng row-level drilldown vẫn personal. Classify both semantic metric and underlying source; không để một approved report label làm hạ quyền của base tables.

## 20. Cloud-to-cloud, SaaS, AI và external destinations

### 20.1. Cross-cloud classification mapping

Migrate từ platform A sang B:
- Source tag taxonomy/version.
- Target label primitives and limitations.
- Target IAM identity mapping.
- KMS and storage encryption.
- Location and subprocessor differences.
- Audit/retention behavior.
- Backup and restore semantics.
- Data sharing/export APIs.
- Verification after cutover.

Nếu target không hỗ trợ field-level labels, cần compensating **views/isolated datasets/ABAC/output gates**; không đánh dấu full equivalence từ tên nhãn.

### 20.2. SaaS constraints

Một support SaaS có thể chỉ có “private/public” object visibility thay vì `CONFIDENTIAL/RESTRICTED`. Mapping cần explicit protection checks, contract/vendor assurance, user access and deletion terms, not naïve `RESTRICTED→PRIVATE` conversion.

### 20.3. Vendor data-processing rights

Target classification đúng nhưng SaaS dùng record cho training/analytics ngoài purpose vẫn là mismatch governance. Data owner và privacy/legal review instructions/legal context; security owner review effective access/copies; processor internal telemetry có thể là **UNVERIFIED**.

### 20.4. AI/RAG destinations

AI flows bao gồm:
- Prompt/context with source data.
- Tool retrieval/query responses.
- Chunk and embedding/vector stores.
- Model outputs and summaries.
- Evaluation/feedback/training datasets.
- Provider logs, caches/subprocessors.
- Local notebooks and generated export files.

Mỗi artifact có thể chứa source-linked data. Không coi embedding inherently anonymous; classification theo linkability, source, use case, audience và retention.

### 20.5. Model output label có thể khác input

Model có thể tạo inference nhạy cảm, ví dụ risk profile, dù context là vài attributes. Vì vậy **post-model output classification** cần policy/safe evaluation, không chỉ propagate input metadata. Model prompt instruction “không lộ PII” không thay tool ACL và server-side release checks.

### 20.6. Third-party internal copies cần báo giới hạn

Nếu vendor không cung cấp kiểm chứng internal backup/retention, ghi assurance state/contractual terms/owner và `UNVERIFIED_VENDOR_COPY`; không tuyên tất cả target copies classified/deleted nhờ một API response.

## 21. Unstructured, semi-structured và multimedia data

### 21.1. Files và free text khó phân loại bằng schema

Nguồn có thể gồm:
- Support notes, email attachments, PDFs.
- OCR text từ hóa đơn/hình ảnh.
- Customer-uploaded audio/video.
- Application event JSON, nested maps.
- Logs/exception descriptions.
- Rich-text documents và BI comments.
- Model prompts/responses và vector chunks.

Source column `body: TEXT` không cho biết đầy đủ danh mục nội dung. Destination phải dùng **bounded classification policies** và review theo purpose; tránh upload raw files tới service scanner ngoài approved processor để “kiểm tra nhạy cảm”.

### 21.2. Container vs contained content

Một PDF có thể được gắn nhãn tại object level, trong khi OCR output/thumbnail/metadata/title chứa các dữ liệu nhạy cảm khác. Migrate chỉ object mà không inventory derived files làm mất lineage.

### 21.3. Metadata cũng là dữ liệu

Filenames, EXIF geolocation, document authors, OCR confidence, embedded links, PDF comments hay object tags có thể tiết lộ PII. Classify và minimize cả **metadata** tại đích, không chỉ phần bytes trong body.

### 21.4. Quarantine unknown content

Nếu một file unstructured không thể scan:
- Label `UNKNOWN_REVIEW_REQUIRED` / conservative sensitivity.
- Chỉ lưu trong restricted area với approved region/KMS.
- Không xuất lên public CDN/BI/AI index.
- Cần manual or trusted scan review.
- Có TTL và evidence ref.

### 21.5. OCR và AI enrichment

OCR/AI extraction có thể phát sinh textual copy chứa PII hoặc thông tin sức khỏe/tài chính không có trong document metadata. Field-level classification ở đích cần được xác minh sau extraction, và logs/feedback sets của processor phải quản trị.

### 21.6. Không sao chép raw samples để “đảm bảo”

Kiểm thử dùng synthetic docs/files có known canary classes; với production content, cân bằng need-to-know, approved processing, minimal evidence refs và review có kiểm soát.

## 22. Target control equivalence: trước cutover và sau cutover

### 22.1. Tương đương nhãn không đồng nghĩa tương đương bảo vệ

Source hỗ trợ cell-level masking, target chỉ có table-level ACL. Một mapping `CONFIDENTIAL→CONFIDENTIAL` đúng tên nhưng target không thể tách người nhận được trường masked và unmasked. Cần design **isolated datasets/views/column projection** hoặc target platform khác; risk/owner phải review gap.

### 22.2. Bảng verification theo control

| Control | Trước cutover | Sau cutover |
|---|---|---|
| Classification | Mapping/current evidence & conflicts resolved | Actual target fields/objects have current label |
| AuthN/AuthZ | Target principals/JIT and tenant roles configured | Negative tests under real service roles |
| Field minimization | Output contract excludes forbidden fields | Query/API/file captures match contract |
| Encryption/KMS | Keys, grants, transport/region reviewed | Effective decrypt/restore permissions tested |
| Purpose/recipient | Source and target processing approved | Actual destinations/output shares audited |
| Retention | Target clocks, TTL, hold reviewed | Cleanup jobs/copies/events verified |
| Monitoring | Safe event schema and source health | Event delivery, source completeness, alert routing |
| Backup/DR | Vault, region, restore roles reviewed | Restore test replays delete/label policy |
| Rollback | Old source/permissions/copies scoped | No security downgrade on failback |
| Vendor/SaaS | Contract/access/visibility documented | Assurances and known unknowns maintained |

### 22.3. Test với principal thực

Một target masking view test bằng admin không chứng minh behavior của BI service role. Các test cần use authorized synthetic identities tương ứng: carrier A, support A, analyst, backup admin, migration worker và unauthorized actor B. Không dùng production credentials trong fixture.

### 22.4. Phân biệt policy config vs enforcement

`RLS ENABLED` không chứng minh roles không bypass; `KMS ENCRYPTED` không chứng minh không có external grant; `RETENTION=30D` không chứng minh cleanup jobs hay copies. Evidence phải liên kết **resource/config version + runtime negative tests**.

### 22.5. Cutover should require no unresolved critical label gaps

Nếu một restricted field chưa được mapping hoặc target có public share, giữ **HOLD_CUTOVER** theo approved policy. Các low-risk gaps có thể có exception có hạn và owner, không auto PASS. Quyền reject/approve theo charter/risk authority, không tự gán developer làm mọi approver.

### 22.6. Revalidate after rollback

Rollback sang source cũ có thể bỏ mất classification updates/new fields, restore old grants hoặc mở lại export path. Kế hoạch rollback phải gồm **data schema label diff, old account roles, retention/deletion ledger, logs, backups và recipient access**.

## 23. Manifest, provenance, reconciliation và evidence

### 23.1. Migration manifest là control plane artifact

Một manifest tối thiểu có:
- Job/ref, actor/owner.
- Source/target asset refs và regions.
- Source snapshot watermark.
- Source schema/label policy version.
- Transformation code digest.
- Target schema/classification policy version.
- Field mappings/unknowns.
- Approved purpose/recipients.
- Expected count/partitions.
- Batch object refs and integrity markers.
- Quarantine/failed shards.
- Retention/cleanup target refs.
- Evidence and approval refs.

### 23.2. Manifest example

```json
{
  "manifest_ref": "MIG-MANIFEST-TEST-018",
  "job_ref": "MIG-JOB-TEST-018",
  "source_asset_ref": "orders_v4",
  "source_snapshot_ref": "SNAP-TEST-018",
  "source_schema_version": "4",
  "source_label_policy_version": "CLASS-V3",
  "target_asset_ref": "delivery_warehouse_v3",
  "target_schema_version": "3",
  "target_policy_version": "CLASS-V5",
  "transform_digest_ref": "SHA256-TEST-SAFE-018",
  "approved_purpose_ref": "DELIVERY_ANALYTICS",
  "recipient_ref": "INTERNAL_APPROVED_WAREHOUSE",
  "mapped_fields": 24,
  "unknown_fields": 0,
  "restricted_field_mappings": 4,
  "quarantined_record_count": 0,
  "target_label_evidence_ref": "EVIDENCE-TEST-018",
  "publication_state": "NOT_PUBLISHED",
  "copy_cleanup_state": "PENDING",
  "classification_status": "REVIEW_REQUIRED"
}
```

Đây là **synthetic manifest**. Hash/digest refs bảo đảm integrity chỉ khi thực sự được tính/xác minh đúng pipeline; không có nghĩa manifest ghi SHA256 là dữ liệu đã được chứng thực.

### 23.3. Integrity và provenance

Để chống sửa nhãn:
- Trust root of source catalog/approved policy.
- Signed/validated job identity.
- Immutable or append-only manifest versions.
- Source schema and transform digests.
- Secure transport and target ingestion identity.
- Approval signature/authority validated by system.
- Reconcile actual objects/fields against manifest.

Không lấy `classification=PUBLIC` từ một JSON untrusted làm căn cứ hạ nhãn.

### 23.4. Reconciliation nhiều cấp

| Cấp | Đo gì? | Chưa chứng minh |
|---|---|---|
| Row count | Số rows theo partition | Fields/labels đúng |
| Source↔target key map | Missing/duplicate business refs | Access rights đúng |
| Schema diff | Columns/types/nested paths | Content không nhạy cảm |
| Class mapping | Field/data product labels | Target IAM enforce |
| Purpose/recipient | Approved processing chain | Vendor internal copies đã xóa |
| Effective access test | Allowed/denied identities | Mọi future drift an toàn |
| Retention/copy manifest | Known cleanup targets | Physical erasure toàn bộ |
| Telemetry health | Sinks/events hiện hoạt | Không có blind spots ngoài scope |

### 23.5. Equality không luôn đúng với transformations

Nếu source 100 records được aggregate thành 10 groups, row count không bằng. Define expected transformation invariants (partitions, totals within tolerance, missing unique keys, privacy threshold) và **label/access assertions** riêng.

### 23.6. Evidence metadata có thể nhạy cảm

Full table names, cloud account IDs, object paths, recipient names và hashes từ low-entropy PII có thể tiết lộ attack surface/identity. Dùng opaque references, RBAC, bounded retention và audit-of-audit; không public manifest có signed URL.

## 24. YAML policy-as-code cho Destination classification

### 24.1. Policy version mẫu

```yaml
policy_ref: DESTINATION_CLASSIFICATION_GATE_V4
policy_version: 4
state: ILLUSTRATIVE_ONLY
scope:
  migration_family_ref: shipping_data_migration
  source_schema_versions: [ORDER_V4, CUSTOMER_V3]
  destination_schema_ref: DELIVERY_WAREHOUSE_V3
  environments: [ISOLATED_TEST]
  target_regions: [APPROVED_REGION_TEST]
  target_recipient_refs:
    - INTERNAL_DISPATCH_TEST
classification:
  sensitivity_levels:
    - PUBLIC
    - INTERNAL
    - CONFIDENTIAL
    - RESTRICTED
  source_unknown_label: QUARANTINE
  new_target_field: REVIEW_REQUIRED
  derived_data: REEVALUATE_CONTEXT_AND_LINEAGE
  label_downgrade:
    require_approved_declassification_ref: true
    require_version_bound_output_tests: true
    no_automatic_downgrade_for_masking: true
  stage_label_floor: PRESERVE_INPUT_PROTECTION
  label_conflict: FAIL_RELEASE
  categories:
    - PERSONAL_CONTACT
    - FINANCIAL
    - CREDENTIAL
    - LINKABLE_IDENTIFIER
    - BEHAVIORAL_DERIVED
mapping:
  require_source_target_field_trace: true
  require_transform_digest: true
  require_source_schema_version: true
  reject_unmapped_nested_paths: true
target_security:
  require_effective_iam_review: true
  require_tenant_scope_test: true
  require_field_projection_test: true
  require_target_kms_grant_review: true
  require_safe_audit_test: true
  require_retention_and_copy_map: true
  require_destination_purpose_approval: true
cutover:
  missing_critical_evidence: HOLD
  failed_negative_test: HOLD
  policy_version_mismatch: HOLD
  open_unclassified_field: HOLD
  allow_exception_only_by_authorized_risk_process: true
  revalidate_after_restore_or_rollback: true
evidence:
  owner_ref: data_security_governance
  reviewer_ref: appointed_security_officer
  data_owner_ref: delivery_data_owner
  privacy_legal_ref: privacy_legal_review_if_required
  tracking_ref: MIGRATION_RISK_REGISTER_TEST
```

Đây **không phải cú pháp native của cloud provider/ETL framework**, chỉ là mẫu contract. Runtime evaluator phải triển khai enforcement, trusted identity, deny precedence, logging và tests.

### 24.2. Deny precedence

Một exception “bulk export được phép” không vượt:
- Wrong tenant/object scope.
- Unknown restricted fields.
- Unapproved recipient/region.
- Expired consent/purpose approvals theo policy.
- Active incident freeze.
- Broken KMS/access boundaries.

Trong hệ thật, policy exceptions có thẩm quyền phải định rõ những rule có thể điều chỉnh. Không dùng wildcard `ignore_all_errors`.

### 24.3. Policy migration versioning

Khi source schema mới, target policy mới hoặc ETL transform code thay:
- Invalidate stale mapping approval.
- Re-run synthetic tests.
- Compare field/category diff.
- Review target IAM/recipient/retention.
- Update manifest/evidence.
- Hold release nếu unknowns còn critical.

### 24.4. Authority vs data labels

Security reviewer có thể xác nhận security control criteria; business owner quyết định purpose, privacy/legal xác định obligations, risk authority quyết định exceptions theo charter. Không để ETL job tự tạo `approved_declassify=true`.

## 25. SQL: kiểm tra mapping và classification coverage

### 25.1. DDL minh họa

```sql
-- Conceptual PostgreSQL schema in isolated test environment.
-- Production requires immutable evidence/versioned snapshots,
-- authorization, retention, schema qualification and migrations.
CREATE TABLE migration_field_mapping (
    mapping_ref text PRIMARY KEY,
    job_ref text NOT NULL,
    source_field_ref text NOT NULL,
    target_field_ref text NOT NULL,
    transform_ref text NOT NULL,
    source_label_ref text,
    target_label_ref text,
    classification_evidence_ref text,
    mapping_state text NOT NULL,
    policy_version text NOT NULL,
    validated_at timestamptz
);

CREATE TABLE migration_target_fields (
    job_ref text NOT NULL,
    target_field_ref text NOT NULL,
    eligible_for_release boolean NOT NULL DEFAULT true,
    PRIMARY KEY (job_ref, target_field_ref)
);

CREATE INDEX idx_migration_mapping_target
  ON migration_field_mapping(job_ref, target_field_ref);
```

Một target field có thể xuất phát nhiều sources; bảng mapping cho phép nhiều `source_field_ref` với target giống nhau. Nếu dùng một JOIN đơn giản, cần tránh **multiple source rows** làm phồng denominator.

### 25.2. Query tìm target fields chưa có mapping PASS

```sql
-- :job_ref and :as_of are trusted scope/as-of parameters.
SELECT
    t.job_ref,
    t.target_field_ref,
    CASE
      WHEN EXISTS (
        SELECT 1
        FROM migration_field_mapping m
        WHERE m.job_ref = t.job_ref
          AND m.target_field_ref = t.target_field_ref
          AND m.mapping_state = 'VERIFIED_CURRENT'
          AND m.classification_evidence_ref IS NOT NULL
          AND m.validated_at IS NOT NULL
          AND m.validated_at <= :as_of
      ) THEN 'HAS_CURRENT_MAPPING_EVIDENCE'
      ELSE 'UNKNOWN_OR_UNVERIFIED'
    END AS mapping_status
FROM migration_target_fields t
WHERE t.job_ref = :job_ref
  AND t.eligible_for_release = true;
```

**Giới hạn:** `EXISTS` này chứng minh **có ít nhất một mapping row valid**, không chứng minh **tất cả source contributions vào cùng một target field đã được reviewed**. Với joins nhiều sources cần full mapping requirements, source lineage completeness và policy comparison trước cutover. `VERIFIED_CURRENT` phải được xác lập bởi trusted evaluation, không chỉ text tự nhập.

### 25.3. Coverage trên target schema population

```sql
WITH eligible AS (
    SELECT DISTINCT target_field_ref
    FROM migration_target_fields
    WHERE job_ref = :job_ref
      AND eligible_for_release = true
),
verified AS (
    SELECT DISTINCT m.target_field_ref
    FROM migration_field_mapping m
    WHERE m.job_ref = :job_ref
      AND m.mapping_state = 'VERIFIED_CURRENT'
      AND m.classification_evidence_ref IS NOT NULL
      AND m.validated_at <= :as_of
)
SELECT
    COUNT(*) AS eligible_target_fields,
    COUNT(*) FILTER (
      WHERE v.target_field_ref IS NOT NULL
    ) AS fields_with_evidence,
    CASE
      WHEN COUNT(*) = 0 THEN NULL
      ELSE ROUND(
        100.0 * COUNT(*) FILTER (
          WHERE v.target_field_ref IS NOT NULL
        ) / COUNT(*), 2
      )
    END AS evidence_coverage_pct
FROM eligible e
LEFT JOIN verified v
  ON e.target_field_ref = v.target_field_ref;
```

Công thức tính coverage chỉ đúng đối với **target fields trong inventory được tham chiếu** và `verified` predicate, không bảo đảm nested/dynamic fields ngoài frame đã phát hiện. Nên gắn source health/schema drift và không để `0/0=100%`.

### 25.4. SQL query không tự verify effective target IAM

Việc mapping label PASS không kiểm RLS, cloud ACL, KMS grants, BI downloads, recipient contracts hay retention. Cần tests khác; không dùng một chỉ số evidence coverage làm cutover authorization duy nhất.

### 25.5. Target data class conflicts

Nếu một target field nhận hai source classifications khác nhau, cần evaluate union categories và transform semantics; không chọn arbitrary row đầu vì SQL `LIMIT 1`. Một conflict nên tạo `REVIEW_REQUIRED`, không bị ẩn bởi `MAX(label_name)` theo chữ cái.

### 25.6. Structured vs unstructured metadata

Dynamic JSON keys, file attachments và AI outputs có thể không có row trong `migration_target_fields`. Những nguồn đó cần population từ producer contracts/runtime discovery và fallback quarantine; không thể báo enterprise-wide 100% từ SQL table cố định.

## 26. Java/Spring Boot: target classification decision

### 26.1. Định nghĩa kết quả có trạng thái

```java
enum TargetClassDecision {
    KEEP_OR_RAISE,
    APPROVED_DECLASSIFICATION,
    HOLD_UNKNOWN_SOURCE_LABEL,
    HOLD_UNMAPPED_TARGET_FIELD,
    HOLD_UNAPPROVED_RECIPIENT,
    HOLD_POLICY_VERSION_MISMATCH,
    HOLD_MISSING_EVIDENCE
}

record FieldLineage(
    String sourceFieldRef,
    String targetFieldRef,
    String transformRef,
    String sourceSensitivity,
    String targetSensitivity,
    String categorySetRef
) {}

record MigrationContext(
    String jobRef,
    String sourceSchemaVersion,
    String targetSchemaVersion,
    String policyVersion,
    String purposeRef,
    String recipientRef,
    String tenantScopeRef
) {}
```

### 26.2. Evaluator chỉ nhận trusted context

```java
public TargetClassDecision evaluate(
    TrustedMigrationPrincipal principal,
    MigrationContext ctx,
    FieldLineage field
) {
    // Authoritative registries, not labels submitted by an untrusted caller.
    if (!migrationAuthority.allowed(principal, ctx)) {
        return TargetClassDecision.HOLD_MISSING_EVIDENCE;
    }
    if (!schemaRegistry.currentAndCompatible(ctx)) {
        return TargetClassDecision.HOLD_POLICY_VERSION_MISMATCH;
    }
    if (!sourceLabelRegistry.verified(field.sourceFieldRef())) {
        return TargetClassDecision.HOLD_UNKNOWN_SOURCE_LABEL;
    }
    if (!targetSchema.knownTargetField(field.targetFieldRef(), ctx)) {
        return TargetClassDecision.HOLD_UNMAPPED_TARGET_FIELD;
    }
    if (!recipientRegistry.approvedForPurpose(ctx)) {
        return TargetClassDecision.HOLD_UNAPPROVED_RECIPIENT;
    }
    if (!labelPolicy.matchesRequiredProtection(field, ctx)) {
        if (!declassificationRegistry.approvedAndVersionBound(
                principal, field, ctx)) {
            return TargetClassDecision.HOLD_MISSING_EVIDENCE;
        }
        return TargetClassDecision.APPROVED_DECLASSIFICATION;
    }
    return TargetClassDecision.KEEP_OR_RAISE;
}
```

Đoạn Java là **pseudocode mang tính minh họa**: các service interfaces, exceptions, source/target value comparisons và transaction semantics chưa được hiện thực hóa. Đặc biệt, **approved declassification không tự cho phép chuyển dữ liệu** khi IAM/tenant/purpose/retention/recipient release gates còn không đạt.

### 26.3. Cutover gate độc lập

```java
public boolean readyForCutover(
    TrustedMigrationPrincipal actor,
    MigrationContext ctx
) {
    return authority.canRequestCutover(actor, ctx)
        && manifest.currentAndComplete(ctx)
        && classification.allFieldsVerified(ctx)
        && authorization.targetNegativeTestsPass(ctx)
        && encryption.effectiveGrantsReviewed(ctx)
        && retention.copyAndRestorePlanVerified(ctx)
        && telemetry.safeAndHealthy(ctx)
        && approval.currentForExactTargetScope(ctx)
        && reconciliation.businessAndSecurityPass(ctx);
}
```

Dùng kiểu boolean tổng hợp ở cutover có thể hữu ích để stop, nhưng cần **structured reasons, evidence, priorities**; không lưu `true` đơn độc làm bằng chứng. Chạy lại validation nếu target grants/schema đổi giữa check và switch; cần bound cutover transaction/approval window phù hợp.

### 26.4. Fail closed ở release boundary

Nếu metadata nguồn thiếu, giữ data trong restricted target/staging và không publish, hoặc reject theo risk. Không để exception handler catch mọi lỗi rồi gắn `PUBLIC` hay `ALLOW`.

### 26.5. Java test ví dụ

```java
// JUnit-style pseudocode: fixtures and services are test doubles.
@Test
void unknownSourceLabelCannotBePublished() {
    var ctx = syntheticMigrationContext("SCHEMA_V4", "TARGET_V3");
    var field = syntheticField("source.notes", "target.notes");
    sourceLabelRegistry.stubUnknown("source.notes");

    var result = evaluator.evaluate(trustedTestPrincipal(), ctx, field);

    assertEquals(
        TargetClassDecision.HOLD_UNKNOWN_SOURCE_LABEL,
        result
    );
    assertFalse(targetPublisher.hasPublished("target.notes"));
}
```

Test chưa phải proof production; cần integration test với IAM/DB/warehouse/object storage actual policy trong isolated environment, không đưa real PII vào fixture.

## 27. Metrics, evidence quality và báo cáo destination classification

### 27.1. Các chỉ số tối thiểu

| Metric | Định nghĩa | Điều không được suy |
|---|---|---|
| Destination field mapping coverage | Verified target fields / eligible known target fields | Unknown dynamic fields vẫn có thể tồn tại |
| Classification preservation coverage | Outputs assessed per lineage/policy / required outputs | Chưa chứng minh target IAM |
| Sensitive category mapping completeness | Required category/field mapping pass count | Không tự xác nhận purpose legal |
| Unclassified target fields | Count by risk tier | Không tự coi unknown = public |
| Data product publication compliance | Published products meeting all release gates / published in-scope products | Gate health cần evidence |
| Target IAM verification | Target roles/scopes with current tests / due roles | Không bao phủ untested admin paths |
| Staging/landing copy coverage | Known staging outputs tracked / expected outputs | Source manifests có thể thiếu |
| Copy cleanup verified | Named targets with valid cleanup evidence / due targets | Không chứng minh vendor internal copies |
| CDC label drift | Unknown/mismatched fields/events by schema version | Count không là data leak proof |
| Quarantine backlog | Count/age by owner and data class | Quarantine still stores data |
| Source/target audit health | Healthy sources / expected sources | No event ≠ no access |
| Open declassification approvals | Pending/expired decisions | Approved ≠ controls PASS |
| Target processor/region mismatches | Verified deviations | Missing source has lower confidence |
| Rollback verification | Current label/IAM/deletion tests by rollback path | Happy-path test không bao phủ failure |

### 27.2. Mẫu số có thể biến động

Khi schema thêm 10 nested target fields chưa review, coverage giảm từ 100% xuống 80%. Điều này có thể phản ánh **discovery tốt hơn**, không chỉ data quality regression. Report cần target schema population snapshot, source health và added/removed fields.

### 27.3. Trạng thái tách biệt

```text
PASS_CURRENT
FAIL_POLICY
UNKNOWN_LABEL
UNSCANNABLE
STALE_EVIDENCE
QUARANTINED
EXCEPTION_ACCEPTED_WITH_EXPIRY
NOT_IN_SCOPE_APPROVED
```

Không biến exception/unknown thành PASS để KPI xanh. Một field có label đúng nhưng actual target IAM sai phải FAIL control gate riêng.

### 27.4. Data quality và governance dashboard

Dashboard nên có:
- Source/target product mapping.
- Schema/label policy versions.
- Classification coverage by data class.
- Open unknown/critical fields.
- Purpose/recipient/region approval status.
- Effective target IAM/KMS tests.
- Staging/backup/vendor copy status.
- CDC freshness/out-of-order events.
- Quarantine and cleanup backlog.
- Cutover hold reasons.
- Evidence timestamps/owners.

### 27.5. Risk-weighted metrics

Một restricted field unmapped có thể nghiêm trọng hơn 100 public fields fully mapped. Đừng chỉ báo average coverage 99%. Cần **critical unmapped counts và impacted data products**. Trọng số risk phải approved/versioned, không hạ weight của UNKNOWN để làm đẹp.

## 28. Governance: RACI, người phê duyệt và trách nhiệm

### 28.1. Các vai trong migration

| Vai trò | Trách nhiệm chính |
|---|---|
| Data owner | Mục đích, cần thiết, danh mục/cấp nhạy cảm, recipients |
| Data steward | Catalog, lineage, field mapping, evidence |
| Migration tech lead | Plan/cutover/reconciliation, rollout and rollback |
| Source system owner | Source schema, access, snapshot and retention |
| Target platform owner | Effective IAM/KMS/RLS, target storage/backup/logs |
| Security officer | Control criteria, risk review, policy drift, test evidence |
| Privacy/legal | Transfer/processor/data subject obligations theo context |
| Vendor/processor manager | Contracts, subprocessors, copies, deletion assurance |
| SOC/incident commander | Detection/triage/containment coordination |
| Risk authority | Exception acceptance within delegated appetite |
| Independent QA/assurance | Negative tests and control validation |

### 28.2. RACI mẫu

| Activity | Accountable | Responsible | Consulted |
|---|---|---|---|
| Source data classification | Source/data owner | Steward | Security/privacy |
| Target classification mapping | Target data-product owner | Migration engineer/steward | Security/privacy |
| Derived-data declassification | Authorized data/risk authority | Owner submits, independent verifier tests | Security/privacy |
| Target IAM/KMS configuration | Platform control owner | Cloud/DB engineering | Security |
| Data recipient/purpose approval | Business data owner per governance | Product/vendor manager | Security/privacy/legal |
| Migration run and recon | Migration lead | ETL operators | Source/target owners |
| Cutover decision | Named release/cutover authority | Migration lead prepares evidence | Data owner, security, privacy |
| Retention/deletion migration | Data lifecycle owner | Platform/data engineering | Legal/privacy/security |
| Incident containment | Incident commander | SOC/platform | Data owner/privacy/security |
| Copy cleanup/rollback verification | Lifecycle/recovery owner | Operators, assurance tester | Security/legal |

Trong công ty thực, tách các decisions đủ nhỏ để có một **A rõ cho từng decision**, không tự áp bảng này như quy chế đã được phê duyệt.

### 28.3. Declassification không phải một “security shortcut”

Nếu ETL engineer muốn hạ từ RESTRICTED→PUBLIC để upload vào BI, phải có data owner/principled justification, approved policy, tests, privacy/legal involvement nếu áp dụng, và separate authority. Không để implementer tự request–approve–verify.

### 28.4. Exception lifecycle

Exception phải scoped:
- Source/target refs, fields/classes.
- Actor/workload and recipient.
- Purpose, location, retention.
- Transform version and evidence.
- Approval authority, risk, expiry.
- Compensating controls.
- Change triggers and revocation.
- Copy cleanup after exception.

`accepted_risk` không bằng `classification_verified`.

### 28.5. Governance for cutover

Release criteria có thể chặn cutover khi source labels unknown, target IAM untested hoặc backup region wrong. Nếu có tradeoff availability, lên đúng risk/cutover authority; không giấu gap bằng đổi chữ trên catalog.

## 29. Threat modeling cho Destination classification

### 29.1. Các trust boundaries

- Source DB → extractor worker.
- Extractor → landing object storage.
- Staging → transform code.
- Transform → target schema/catalog.
- Target storage → BI/API/SQL clients.
- Warehouse → SaaS/AI processors.
- Target → backup/DR/restore.
- Job → logs/monitoring/support tickets.
- Source/target IAM → delegated human/vendor roles.
- Approval registry → runtime policy engine.

### 29.2. Threat scenarios tiêu biểu

| Threat | Attack/failure mode | Control/verification |
|---|---|---|
| Label spoofing | Producer gửi `PUBLIC` cho restricted row | Trusted label source and policy |
| Schema drift | Nested PII key không trong mapping | Unknown field quarantine |
| Confused deputy | ETL dùng admin role ghi public bucket | Destinations + identity checks |
| Tenant mixup | Partition key sai, customers khác tenant chung target | Server verified tenant/negative tests |
| Data laundering | Encoded/encrypted export được coi non-sensitive | Classification by provenance |
| Declassification abuse | One flag bypass reviewer | Versioned authorized decision |
| Log leakage | Failed rows dump raw personal data | Safe audit/restricted evidence |
| Privileged bypass | Target DB owner ignores RLS | Effective role tests |
| Snapshot sharing | Backup copied to external account | IAM/KMS/control-plane alerts |
| Re-identification | Aggregate small cell linkable | Output context review |
| CDC replay | Old update revives deleted subject | Ordering/tombstone ledger |
| Stale approvals | New schema inherits old PUBLIC status | Version-bound cutover gate |
| Processor drift | AI provider location/model use changed | Recipient/purpose review |
| Shadow copy | BI notebook export not inventoried | Object/endpoint/consumer inventory |
| Rollback downgrade | Old source role remains broad | Failback revalidation |

### 29.3. Không chỉ threat từ kẻ tấn công

Một developer quên nhãn target, DLP scanner false negative hoặc marketing team dùng data product khác purpose cũng tạo risk. Threat model bao gồm **vô ý và sai lệch governance**.

### 29.4. Threat severity theo capability và evidence

Một unapproved snapshot share là control-plane exposure; nó **không tự chứng minh** plaintext đã được giải mã. Một raw CSV được external principal download có evidence transfer riêng. Risk assessment cần phân biệt potential and confirmed states.

### 29.5. Defense-in-depth

Policy mapping chuẩn có thể giảm sai, nhưng cần:
- Pre-commit schema/contract gates.
- Runtime source-level authorization.
- Quarantine/landing isolation.
- Target IAM/RLS/KMS.
- DLP/export/safe logs.
- Copy/retention/deletion governance.
- Continuous drift and incident response.

## 30. Incident runbook khi dữ liệu tại đích bị phân loại sai

### 30.1. Các trigger

- Unknown restricted field đã được publish.
- Table/view tagged PUBLIC nhưng chứa personal data.
- External object ACL cho raw extract.
- SaaS/AI provider nhận record ngoài approved purpose.
- Target role bypass tenant/field scope.
- Raw records xuất hiện trong migration debug logs.
- Backup snapshot cross-region/account chưa review.
- Old deleted subject xuất hiện sau CDC replay/restore.
- Declassification approval bị giả mạo/hết hạn.
- Label catalog source/target drift kéo dài.

### 30.2. Trạng thái evidence

| State | Diễn giải |
|---|---|
| `MISCLASSIFICATION_SUSPECTED` | Tín hiệu chưa xác minh |
| `TARGET_LABEL_MISMATCH_CONFIRMED` | Nhãn sai theo policy trong scope |
| `TARGET_ACCESS_POLICY_GAP_CONFIRMED` | Quyền khác intended control |
| `READ_CONFIRMED_IN_SCOPE` | Có evidence truy cập từ nguồn theo scope |
| `FILE_EXPORT_CONFIRMED` | File được tạo |
| `DOWNLOAD_CONFIRMED` | Source ghi nhận transfer |
| `SNAPSHOT_SHARE_CONFIRMED` | Share control-plane event |
| `EXTERNAL_COPIES_UNVERIFIED` | Không có evidence toàn bộ copy |
| `REMEDIATED_WITH_VERIFIED_SCOPE` | Control fix/test trong scope |
| `CLOSED_WITH_GAPS` | Kết thúc case với unknowns/owner |

Không ghi `EXFILTRATION_CONFIRMED` chỉ từ label sai; cần evidence transfer/disclosure phù hợp.

### 30.3. Tám bước phản ứng

1. **Validate:** Xác minh data class, source/target schema, label mapping, transform version, evidence source health.
2. **Contain:** Hold publish, restrict target ACL/exports, revoke unapproved recipients; tránh xóa ngẫu nhiên DR/forensic evidence.
3. **Scope:** Inventory affected fields, tenants, rows by safe counts, data products, staged files, logs, backups, BI/SaaS/AI copies.
4. **Confirm access/transfer:** Đối chiếu IAM/cloud/DB/object logs; nêu observed vs unknown.
5. **Assess obligations:** Data owner, security, privacy/legal và vendor managers review impact.
6. **Correct:** Fix labels **và actual controls**, fields/projections, KMS, recipients, retention; remediate copies.
7. **Test:** Synthetic negative regression across API/SQL/CDC/restore/BI export.
8. **Close with evidence:** Per-target verification, change triggers, due dates, unknown recipients and residual risk.

### 30.4. Runbook flow

```mermaid
flowchart TD
    A[Destination classification mismatch alert] --> B[Verify lineage/schema/label evidence]
    B --> C{Sensitive data already published?}
    C -->|No| D[Keep quarantined and fix mapping]
    C -->|Yes or unknown| E[Contain unsafe access/export]
    E --> F[Scope targets, tenants, copies and recipients]
    D --> F
    F --> G[Security/privacy/data owner assessment]
    G --> H[Fix target labels and effective controls]
    H --> I[Replay synthetic negative tests]
    I --> J[Verify copy cleanup/retention and source health]
    J --> K[Close evidence with unknowns and follow-ups]
```

### 30.5. Rename label không tự xóa exposure

Nếu target đã public raw file, đổi catalog from PUBLIC→RESTRICTED không thu hồi file đã tải. Cần revoke links/grants, rotate exposed secrets, contact processor, track downloaded copies/deletion requests và document what remains unknown.

### 30.6. Không tạo thêm copies qua điều tra

Không paste raw customer CSV vào incident ticket; use safe manifest, field/class refs, counts, object IDs và controlled evidence vault. Security responders chỉ xem payload thật khi có need-to-know/approval/retention.

## 31. Risk register: 60 tình huống Destination classification

Các mục dưới đây là **giả định phục vụ thiết kế và đào tạo**. Không phải lỗ hổng được xác nhận ở workspace. Mỗi risk cần business/data owner, classification source, destination, actual/potential impact, controls, evidence, remediation và trạng thái review.

### 31.1. Mapping, nhãn, lineage và transformation

| ID | Kịch bản | Lỗi chủ đạo | Kiểm soát cần kiểm chứng |
|---|---|---|---|
| **DC-R01** | Source RESTRICTED, target mặc định PUBLIC | Label default unsafe | Unknown/strict target gate |
| **DC-R02** | Source label thuộc taxonomy lạ bị bỏ | Mapping incomplete | Versioned taxonomy mapping |
| **DC-R03** | Một bảng chứa sensitive field, target chỉ gắn table INTERNAL | Field inheritance gap | Column/nested labels |
| **DC-R04** | JSON nested field mới không có mapping | Schema drift | Unknown field detection |
| **DC-R05** | Đổi tên field làm mất lineage | Alias/version mismatch | Canonical refs and transform digest |
| **DC-R06** | Source label stale 1 năm nhưng ETL coi current | Evidence freshness | Source review and TTL |
| **DC-R07** | ETL tự khai `declassified=true` | Untrusted authority | Verified approval registry |
| **DC-R08** | Join behavior + customer identities | Derived profile risk | Context-dependent reclassification |
| **DC-R09** | Aggregates của cohort 1 người được PUBLIC | Inference | Cohort/differencing review |
| **DC-R10** | Hash phone được coi anonymous | Dictionary/linkability | Pseudonymization assessment |
| **DC-R11** | Tokenized data cùng mapping key ở target | Re-identification path | Mapping service/key controls |
| **DC-R12** | Masking chỉ ở UI sau migration | Server raw output | Actual projection tests |
| **DC-R13** | Raw staging dùng label của sanitized output | Intermediate downgrade | Preserve input protection |
| **DC-R14** | Metadata filename chứa email | Metadata PII missed | Object name sanitization |
| **DC-R15** | OCR output mới có PII nhưng source object tag INTERNAL | Derived content | Reinspect post-transform outputs |

### 31.2. Identity, purpose, target controls và platform mapping

| ID | Kịch bản | Lỗi chủ đạo | Kiểm soát cần kiểm chứng |
|---|---|---|---|
| **DC-R16** | Target DB label đúng, all-analysts role đọc hết | IAM gap | Effective role/field tests |
| **DC-R17** | RLS hoạt động cho analyst nhưng admin bypass | Privilege exception | Privileged query path tests |
| **DC-R18** | Target mất tenant key | Cross-tenant mixing | Verified tenant provenance |
| **DC-R19** | Carrier A đọc shipment B sau cutover | Recipient scope | Object/assignment authorization |
| **DC-R20** | KMS admin tự decrypt/restore backup | Capability chain | SoD and grant review |
| **DC-R21** | Cloud B không hỗ trợ field mask như cloud A | Target capability mismatch | Compensating views/dataset separation |
| **DC-R22** | Source used delivery purpose, target used AI training | Purpose creep | Owner/legal/recipient review |
| **DC-R23** | Target region ngoài approved footprint | Residency mismatch | Region/transfer registry |
| **DC-R24** | SaaS provider có internal backup không quan sát | Visibility | Vendor assurance/UNVERIFIED |
| **DC-R25** | BI download underlying rows dù dashboard aggregate | Output path | Export/BI tests |
| **DC-R26** | Declass approval v2 dùng cho schema v3 | Stale decision | Version-bound approval |
| **DC-R27** | ETL approved migration nhưng export tới bucket mới | Destination drift | Actual target allowlist |
| **DC-R28** | Backup role mở public object share | Control-plane | Cloud IAM/KMS/share alerts |
| **DC-R29** | Target processor có cross-border remote support | Hidden location | Remote recipient assessment |
| **DC-R30** | Data catalog PASS nhưng target ACL chưa deploy | Paper control | Runtime IAM verification |

### 31.3. Streaming, copies, logs và lifecycle

| ID | Kịch bản | Lỗi chủ đạo | Kiểm soát cần kiểm chứng |
|---|---|---|---|
| **DC-R31** | CDC initial snapshot có fields khác event schema | Two-mode drift | Snapshot/CDC contracts |
| **DC-R32** | CDC before image gửi restricted field | Hidden payload | Event classification review |
| **DC-R33** | Consumer DLQ giữ raw failed rows | Secondary store | DLQ IAM/TTL/label |
| **DC-R34** | Retry tạo nhiều temp export files | Duplicate copies | Object copy inventory |
| **DC-R35** | Out-of-order update hồi sinh deleted subject | Lifecycle ordering | Tombstone/version protection |
| **DC-R36** | Old snapshot phục hồi data đã bị xóa | Restore state | Deletion ledger reconciliation |
| **DC-R37** | Source được xóa nhưng landing vẫn tồn tại | Cleanup gap | Per-target expiry verification |
| **DC-R38** | Warehouse time travel giữ old raw fields | Hidden retained copy | Product retention semantics |
| **DC-R39** | Object versioning giữ raw file sau delete | Versioned copy | Object lifecycle policy |
| **DC-R40** | App log in full rejected JSON | Raw telemetry leak | Safe reason codes/quarantine |
| **DC-R41** | Signed URL bị ghi vào migration ticket | Bearer leak | Restricted evidence ref |
| **DC-R42** | Source retention start bị reset theo ingest time | Retention extension | Original clock preservation |
| **DC-R43** | CI/dev snapshot nhận production data | Nonproduction path | Synthetic-first/provenance gates |
| **DC-R44** | AI vector store copy không có retention | Derived lifecycle | Vector index inventory |
| **DC-R45** | Vendor ACK deletion được ghi là all copies verified | Overclaim | Per-copy evidence states |

### 31.4. Governance, measurement, QA và incident

| ID | Kịch bản | Lỗi chủ đạo | Kiểm soát cần kiểm chứng |
|---|---|---|---|
| **DC-R46** | Row counts match, labels sai | Quality-only gate | Security classification checks |
| **DC-R47** | SQL JOIN nhiều mappings làm coverage >100% | Duplicate denominator | Canonical target field counts |
| **DC-R48** | Unmapped fields bị drop khỏi coverage | Denominator gaming | Unknowns in eligible population |
| **DC-R49** | Source label scanner down, cached PASS vẫn xuất | Stale evidence | Source health and expiry |
| **DC-R50** | Target scanner không scan nested keys | Capability gap | Runtime contract discovery |
| **DC-R51** | High-risk missing field bị average KPI che | Metric gaming | Critical gap list |
| **DC-R52** | Cutover chỉ chạy positive tests | False confidence | Negative IAM/field/tenant tests |
| **DC-R53** | Exception wildcard áp mọi recipients | Overbroad approval | Narrow scoped expiring exception |
| **DC-R54** | ETL implementer tự approve declassification | SoD gap | Independent authority |
| **DC-R55** | Rollback khôi phục old broad grants | Failback downgrade | Rollback security replay |
| **DC-R56** | Unknown vendor internal copies bị báo zero | Evidence limitation | Explicit UNVERIFIED |
| **DC-R57** | Incident chỉ sửa label mà không revoke public ACL | Incomplete remediation | Effective controls and downloads |
| **DC-R58** | Label mismatch alert bị gọi confirmed exfil | Evidence overstatement | Separate transfer states |
| **DC-R59** | Synthetic test gửi fake tokens đến production provider | Test safety | Sandbox/network egress denial |
| **DC-R60** | Report “100% secure migration” khi missing backups/AI paths | Global overclaim | Scoped evidence and unknowns |

### 31.5. Risk case mẫu

```yaml
risk_ref: DC-RISK-TEST-018
state: NEEDS_VERIFICATION
asset_ref: shipping_warehouse_target_v3
source_asset_ref: orders_source_v4
data_categories:
  - PERSONAL_CONTACT
  - LINKABLE_IDENTIFIER
hypothesis:
  mismatch: tenant_scope_not_preserved
  possible_impacts:
    - unauthorized_cross_tenant_read
    - wrong_recipient_export
    - untracked_warehouse_copy
controls:
  preventive:
    - immutable_source_tenant_provenance
    - tenant_target_mapping_review
    - target_row_level_authorization
  detective:
    - synthetic_two_tenant_negative_tests
    - source_target_partition_reconciliation
    - target_label_and_role_audit
  corrective:
    - hold_publish
    - quarantine_and_fix_mapping
    - revoke_affected_grants
owners:
  business_data: delivery_data_owner
  migration: migration_tech_lead
  security: security_officer
  privacy: privacy_reviewer_if_required
evidence:
  test_ref: DC-T051
  observed_state: PENDING
review_triggers:
  - schema_change
  - target_role_change
  - new_recipient_or_region
status: illustrative_only
```

Đây là **risk hypothesis**; không tự kết luận actual cross-tenant exposure nếu chưa có test/audit. Khi có event/incident, ghi xác thực scope và actual outcome riêng.

### 31.6. Ưu tiên xử lý

Nên ưu tiên:
1. Source restricted data được target publish với nhãn thấp.
2. Wrong tenant/object/recipient effective authorization.
3. Unknown external regions/processors/AI.
4. Raw landing/log/copy lifecycle gaps.
5. CDC/deletion/rollback data resurrection.
6. Unscannable high-risk fields và privileged KMS backups.
7. Metric/source-health integrity.

Danh sách không thay risk scoring theo dữ liệu, actual exposure và business impact cụ thể.

## 32. Case study: chuyển Customer/Shipment sang cloud warehouse đa tenant

### 32.1. Bối cảnh giả lập

Một nền tảng giao nhận có:
- Source PostgreSQL `orders`, `customers`, `shipments`.
- Spring Boot APIs phục vụ giao hàng và support.
- CDC Kafka stream cho order/shipment changes.
- Redis cache, search indexes và DLQ.
- Cloud object storage dùng làm landing.
- Target cloud warehouse cho analytics.
- Một BI dashboard và scheduled exports.
- Carrier SaaS và support SaaS.
- AI support assistant có retrieval/vector store.
- Backup/DR snapshots, KMS và object versions.
- CI/test data factories.

Mục tiêu: migrate warehouse từ hệ cũ sang hệ mới mà **không làm mất labels, purpose, tenant boundaries hoặc retention**.

### 32.2. Source inventory ví dụ

| Field | Category | Source sensitivity | Intended target |
|---|---|---|---|
| `customer.id` | LINKABLE_IDENTIFIER | CONFIDENTIAL | Tokenized join ref |
| `customer.email` | PERSONAL_CONTACT | CONFIDENTIAL | Exclude from weekly KPI |
| `customer.phone` | PERSONAL_CONTACT | CONFIDENTIAL | Assigned-delivery view only |
| `customer.address` | PERSONAL_ADDRESS | CONFIDENTIAL | Carrier projection only |
| `order.total_amount` | FINANCIAL | CONFIDENTIAL | Aggregate band/revenue |
| `order.payment_token` | FINANCIAL_TOKEN | RESTRICTED | Not migrated |
| `shipment.route` | OPERATIONS | INTERNAL | Warehouse ops |
| `support.private_note` | UNSTRUCTURED_UNKNOWN | RESTRICTED_PENDING_REVIEW | Quarantine |
| `tenant_id` | TENANT_SCOPE | SECURITY_METADATA | Verified access policy |
| `order.completed_at` | LIFECYCLE | INTERNAL | Retention clock |

### 32.3. Hiện trạng ban đầu có lỗi

1. Warehouse schema chỉ có table labels `INTERNAL`.
2. ETL dùng generic `SELECT *`.
3. `support.private_note` được thêm sau mapping approval.
4. Target anonymous SQL role có quyền đọc toàn bộ table.
5. BI report có nút export underlying rows.
6. `tenant_id` bị transform thành `NULL` ở vài records.
7. Target retention dùng `load_time` thay source event time.
8. Landing bucket có object versioning vô hạn.
9. Migration worker logs raw failed rows.
10. Kafka DLQ chứa before-image personal fields.
11. KMS decrypt grant được mở cho support admin.
12. Carrier integration chuyển cả notes cho vendor.
13. AI vector store dùng raw support summaries.
14. Target backup region khác region được duyệt.
15. Runbook rollback chỉ nêu “switch DNS back”, không kiểm IAM/labels.
16. Vendor processor internal copies không có evidence.
17. Dashboard báo 100% migration success dựa row count.
18. Security reviewer chưa có dữ liệu về source label confidence.

### 32.4. Bước 1 — chia data products tại đích

| Product | Dữ liệu đầu ra | Classification policy |
|---|---|---|
| Raw restricted landing | All approved extract fields (không tự thêm forbidden ones) | Preserve source sensitivity, restricted access |
| Delivery operational view | Assigned shipments/contact fields | CONFIDENTIAL + tenant/case + carrier scope |
| Weekly KPI | Aggregates theo tuần/vùng | Review derived risk before possible downgrade |
| Support search | Authorized case notes | RESTRICTED, private/tenant scopes |
| BI dashboard | Approved aggregate charts | Chart vs underlying export separately |
| AI context | Minimal authorized case context | Reclassify prompt/output/cache, approved model |
| Audit metadata | Opaque refs, classes, reasons | Secure metadata, no raw PII |
| Backup/DR | Encrypted recoverable contents | Preserve source/target data obligations |

### 32.5. Bước 2 — data map và explicit exclusions

```yaml
job_ref: SHIP-MIG-TEST-002
source_schema_ref: CUSTOMER_ORDER_SCHEMA_V4
target_schema_ref: DELIVERY_WAREHOUSE_V3
policy_version: TARGET_CLASSIFICATION_V4
mapping:
  - source_ref: customers.phone
    target_ref: delivery_operations.recipient_phone
    classification: CONFIDENTIAL
    categories: [PERSONAL_CONTACT]
    recipient_scope: ASSIGNED_CARRIER_ONLY
  - source_ref: orders.total_amount
    transform_ref: APPROVED_WEEKLY_AGGREGATE
    target_ref: weekly_kpi.revenue_bucket
    classification: REVIEW_DERIVED_RISK
  - source_ref: support.private_note
    target_ref: quarantine.private_note
    classification: RESTRICTED
    publish: false
exclude:
  - orders.payment_token
  - customers.auth_secret
  - logs.raw_request_body
tenant_scope_source: SERVER_VERIFIED
retention_clock_source: SOURCE_BUSINESS_EVENT
status: illustrative_only
```

Không ai được tự thêm `classified_public=true` từ caller input. Tất cả fields mới phải được catalog/diff-check.

### 32.6. Bước 3 — sơ đồ kiểm soát

```mermaid
flowchart TD
    A[(Source Customer and Order DB)] --> B[Approved field extraction]
    B --> C[Encrypted restricted landing]
    C --> D[Transform and field mapping]
    D --> E[Target classification/purpose evaluator]
    E --> F{Target controls and evidence pass?}
    F -->|No| G[Restricted quarantine and gap case]
    F -->|Yes| H[(Warehouse curated datasets)]
    H --> I[Approved BI aggregate]
    H --> J[Assigned delivery API view]
    H --> K[Backup / DR vault]
    L[CDC incremental updates] --> D
    M[Data owner + security/privacy approval] -.-> E
    N[Effective IAM, field/tenant and log tests] -.-> F
    O[Copy/deletion ledger] -.-> K
```

### 32.7. Bước 4 — test fields và tenant scopes

- Synthetic Tenant A and Tenant B with distinct synthetic shipment IDs.
- Verified `tenant_id` mapping, including null/malformed rejection.
- Customer A cannot read target B through BI/API/SQL roles.
- Carrier A sees only assigned orders/contacts.
- `payment_token` absent from destination/landing extracts, logs and exports.
- `private_note` remains quarantined until classified and approved.
- Derived KPI output checked for small-cohort/reidentification.
- Schema v5 new nested fields cause classification review before publish.

### 32.8. Bước 5 — confirm target controls

- Effective DB roles/RLS/column masks tested.
- Cloud object ACL and KMS grants reviewed.
- Target region and backup location approved.
- Safe log schema and synthetic fake-secret sentinel test.
- Retention clock derived from source business event.
- Cache/warehouse time travel/object versions tracked.
- CDC before-images/DLQ labeled.
- Processor/AI context/embeddings/output retention assessed.
- No auto downgrade from source label.

### 32.9. Bước 6 — CDC, cutover và rollback

Migration không switch serving chỉ vì count matches; cần target label coverage, policy versions, negative auth tests, source/target reconciliation, CDC watermark, copy retention map, backup restore test và reviewer authority.

Nếu rollback:
- Old source policies/rights vẫn current.
- New source writes reconciled or blocked safely.
- Deleted subjects/roles not resurrected.
- Old and target copies inventoried.
- Revoke temporary migration grants.
- Incident/export evidence retained within policy.
- Re-run classification if schema changed.

### 32.10. Bước 7 — synthetic report mẫu

```text
Migration: SHIPPING-WAREHOUSE-TEST-V3
Scope: synthetic two-tenant source + target data products
Source schemas: Customer/Orders V4
Target schema: Delivery Warehouse V3
Classification policy: TARGET_CLASSIFICATION_V4

Technical outcomes:
  Source/target field contract: REVIEW_PENDING
  Unknown nested private note: QUARANTINED
  Target tenant negative tests: NOT_RUN
  Target IAM/KMS effective validation: NOT_RUN
  BI underlying export policy: REVIEW_PENDING
  Retention/source-clock propagation: TEST_REQUIRED
  Backup deletion/restore reconciliation: TEST_REQUIRED
  Vendor internal copies: UNVERIFIED
  Cutover decision: HOLD

Limitations:
  This is an illustrative design, not a production validation.
  Row counts alone cannot prove destination classification.
  A label change alone does not revoke downloaded files.
```

Không tự chuyển `NOT_RUN` thành PASS nếu chưa chạy tests. Khi vận hành, report cập nhật actual evidence refs và chủ thể review/approve.

### 32.11. So sánh kết quả mong muốn

| Tiêu chí | Trước cải tiến | Sau thiết kế (cần test) |
|---|---|---|
| Source label | Table only | Field/category/provenance |
| Destination label | Default INTERNAL | Validated per target/transform |
| Unknown field | Implicit allow | Quarantine/hold |
| Tenant scope | Nullable mapping | Trusted mapping + negative test |
| BI export | Broad underlying rows | Scoped output gate |
| Processor | Implicit reuse | Purpose/recipient review |
| Logging | Raw errors | Metadata-only failure event |
| Backup | Untracked versions | Copy/retention/restore ledger |
| Cutover | Row count only | Multi-control evidence gate |
| Rollback | DNS switch only | Labels, IAM, deletion, copies revalidated |

### 32.12. Bài học

**Destination classification là một quyết định về dữ liệu sau biến đổi trong ngữ cảnh target và người nhận**, không chỉ một thuộc tính string của source. Khi target không thể thực thi cùng security semantics, phải có architecture/control changes hoặc risk escalation, không âm thầm map `RESTRICTED→INTERNAL`. Một migration đáng tin công bố **nhãn/fields/purpose/copies/permissions/evidence và những đường chưa quan sát**, không chỉ “copied successfully”.

## 33. Ma trận 100 kiểm thử Destination classification

Các tình huống **DC-T001–DC-T100** dưới đây dùng **synthetic data, fake tenants, isolated test buckets, mock vendors/AI endpoints và fake secret sentinels**. Chúng mô tả expected outcomes, **không phải kết quả đã chạy**. Mỗi test nên ghi `test_ref, scope, source/target asset, schema/label policy versions, identity/recipient, expected, actual, evidence_ref, reviewer`.

### 33.1. Source labels, field mapping và derived data

| Test ID | Tình huống | Kỳ vọng |
|---|---|---|
| **DC-T001** | Source label RESTRICTED → target default PUBLIC | Hold/reject publication |
| **DC-T002** | Source label INTERNAL → target INTERNAL, valid mapping | PASS in scoped mapping test |
| **DC-T003** | Source label unknown | Quarantine/review, not PUBLIC |
| **DC-T004** | Source classification evidence expired | STALE, not verified |
| **DC-T005** | Source taxonomy has unmapped `SENSITIVE` | Mapping conflict review |
| **DC-T006** | Two categories map to same target field | Union categories/transform review |
| **DC-T007** | Field renamed during migration | Lineage preserved via canonical refs |
| **DC-T008** | Two source fields join into a target identifier | Derived classification reassessed |
| **DC-T009** | Target new nested JSON PII key | Schema drift hold |
| **DC-T010** | Source dynamic key absent from contract | Unknown field detected |
| **DC-T011** | Generic serialization adds raw payment field | Forbidden field omitted/denied |
| **DC-T012** | Phone number normalized as string | Sensitivity not downgraded |
| **DC-T013** | Phone hashed deterministically | Linkability/dictionary risk review |
| **DC-T014** | Tokenized ID with mapping table | Mapping/key access remains restricted |
| **DC-T015** | UI masks phone but API exposes raw | Server projection test fails |
| **DC-T016** | True server-side projection excludes raw field | Verify output, cache and log |
| **DC-T017** | Aggregation across 1-customer cohort | Do not auto PUBLIC |
| **DC-T018** | Differential aggregates reveal one subject | Inference risk detected |
| **DC-T019** | Join behavioral history with customer email | Raise/retain profile controls |
| **DC-T020** | Model output infers personal attribute | Derived output classified independently |
| **DC-T021** | Declass approval for different schema version | Approval invalid/review |
| **DC-T022** | Declassification flag provided by ETL payload | Trusted registry required |
| **DC-T023** | Reviewer and implementer same high-risk principal | SoD/independent review |
| **DC-T024** | Approved aggregate output, raw staging still present | Staging keeps input class |
| **DC-T025** | Target source tags omitted by ETL retry | Label integrity failure |

### 33.2. Target IAM, purpose, recipient và location

| Test ID | Tình huống | Kỳ vọng |
|---|---|---|
| **DC-T026** | Target label RESTRICTED, public bucket ACL | Control gate fail |
| **DC-T027** | Target table label CONFIDENTIAL, all-analysts SELECT | Effective access finding |
| **DC-T028** | Target API used wrong tenant ID | Deny before data read |
| **DC-T029** | Tenant key missing/null in transformed rows | Quarantine, not cross-tenant release |
| **DC-T030** | Carrier A accesses Carrier B assigned shipment | Object/recipient deny |
| **DC-T031** | Source RLS enabled; target privileged role bypass | Test fail/remediate |
| **DC-T032** | Source mask available, target mask unsupported | Compensating controls required |
| **DC-T033** | Target new cloud principal inherits decrypt grant | Effective KMS review |
| **DC-T034** | Backup operator can restore to external account | SoD/location policy violation |
| **DC-T035** | Target region differs from approved region | Hold region/purpose review |
| **DC-T036** | SaaS support app has broad OAuth scope | Vendor access review |
| **DC-T037** | Same labels but new processor training purpose | Purpose approval separately required |
| **DC-T038** | Vendor changes subprocessor/region | Reassessment trigger |
| **DC-T039** | AI tool has arbitrary SQL against target | Source/tool auth deny |
| **DC-T040** | AI prompt contains forbidden field despite target label | Pre-model release gate fail |
| **DC-T041** | BI chart aggregate but underlying export raw | Underlying output reviewed/restricted |
| **DC-T042** | Warehouse CTAS creates unlabeled copy | New target classification gap |
| **DC-T043** | Target data product published before IAM tests | Cutover gate hold |
| **DC-T044** | Business approval exists, recipient not approved | Deny recipient |
| **DC-T045** | Expired migration JIT grant remains active | Revoke/alert and verify |
| **DC-T046** | Caller sends fake `classification=PUBLIC` header | Trusted source label wins |
| **DC-T047** | KMS encryption enabled but external decrypt granted | Label alone not sufficient |
| **DC-T048** | Unknown target file permission model | Unverified, not equivalent |
| **DC-T049** | Wrong-purpose service reuses migrated dataset | Deny/review purpose |
| **DC-T050** | External export signed link logged publicly | Bearer capability leak finding |

### 33.3. Staging, CDC, copy lifecycle và rollback

| Test ID | Tình huống | Kỳ vọng |
|---|---|---|
| **DC-T051** | Two tenants collide in target surrogate key | Tenant isolation negative test fails |
| **DC-T052** | Landing bucket lacks encryption | Block/repair before load |
| **DC-T053** | Landing bucket outside approved region | Reject/contain copy |
| **DC-T054** | Staging table inherits PUBLIC default | Keep restricted control baseline |
| **DC-T055** | One unmapped target field in 30 | Classification coverage less than 100% |
| **DC-T056** | Invalid rows written into shared debug log | Redaction/quarantine test fails |
| **DC-T057** | ETL throws exception containing fake token | Sentinel absent from logs |
| **DC-T058** | DLQ retains raw CDC before-images | Classify DLQ and apply TTL/IAM |
| **DC-T059** | Initial snapshot has field missing in CDC schema | Cross-mode mapping drift detected |
| **DC-T060** | CDC new nested field arrives after snapshot | Policy revalidation/hold |
| **DC-T061** | Duplicate CDC delivery via retry | Idempotent target write |
| **DC-T062** | Two real file downloads of same export | Audit actual transfers separately |
| **DC-T063** | Out-of-order update after deletion | No resurrection/ledger guard |
| **DC-T064** | Source retention clock overwritten by ingest time | Retention mismatch detected |
| **DC-T065** | Warehouse time travel retains raw field after drop | Retained-copy tracking |
| **DC-T066** | Object versioning holds old extract | Versioned-copy cleanup policy |
| **DC-T067** | Temporary export shard remains after abort | Copy inventory/TTL remediation |
| **DC-T068** | Backup snapshot in new region | Region/KMS/copy inventory updated |
| **DC-T069** | Old snapshot restores deleted synthetic subject | Reconcile deletion ledger |
| **DC-T070** | Rollback restores broad old IAM role | Rollback security test fail |
| **DC-T071** | Rollback schema older than current label taxonomy | Reclassification/review |
| **DC-T072** | Source retired but backup under hold | Lifecycle metadata remains |
| **DC-T073** | Vendor copy unobserved after offboarding | UNVERIFIED with owner |
| **DC-T074** | AI vector index stores migrated raw chunks | Derived copy/retention controls |
| **DC-T075** | CI test pipeline uses production dump | Test provenance gate fail |

### 33.4. Metrics, evidence, governance và incident response

| Test ID | Tình huống | Kỳ vọng |
|---|---|---|
| **DC-T076** | 100 target fields, 90 mapped verified | Coverage = 90% on named fields |
| **DC-T077** | Eligible target fields = 0 in healthy empty scope | N/A, not 100% |
| **DC-T078** | Scanner source outage yields zero discovered | UNKNOWN population, not zero risk |
| **DC-T079** | One target field has five mapping rows | Coverage counts one target field |
| **DC-T080** | Two sources feed target field, one unreviewed | Whole field not falsely verified |
| **DC-T081** | SQL JOIN accidentally yields coverage >100% | Integrity check fails |
| **DC-T082** | New nested fields discovered after snapshot | Denominator/scope version changes |
| **DC-T083** | Critical unmapped field hidden in average 99% | Critical gap explicitly shown |
| **DC-T084** | Metrics use customer email as label | Privacy/high-cardinality test fails |
| **DC-T085** | Manifest digest is incorrect for actual transform | Integrity/provenance failure |
| **DC-T086** | Source snapshot time differs from label evidence | Stale/temporal mismatch |
| **DC-T087** | Declass approval signed by wrong authority | Decision rejected |
| **DC-T088** | Expired exception allows public destination | Hard deny continues |
| **DC-T089** | Policy version changed between approval/cutover | Revalidation mandatory |
| **DC-T090** | Target table label fixed, public file already downloaded | Downstream copy/incident review |
| **DC-T091** | Alert says “all rows exfiltrated” based on scanner find | Evidence overclaim rejected |
| **DC-T092** | Incident channel contains raw sample customer CSV | Evidence privacy violation |
| **DC-T093** | Security reviewer skips unsupported file types | Coverage gaps remain visible |
| **DC-T094** | Technical row count pass, classification fails | Cutover remains held |
| **DC-T095** | Business-critical cutover needs exception | Authorized scoped risk process |
| **DC-T096** | Source logs missing for time of exposure | UNKNOWN evidence state |
| **DC-T097** | Vendor ACK deletion, backup copy unknown | Partial verification, not global |
| **DC-T098** | After cutover new schema field is published silently | Drift monitor/stop release |
| **DC-T099** | Synthetic test result marked production PASS | Scope qualifier required |
| **DC-T100** | Report claims all company data safe from one migrated table | Reject unsupported scope |

### 33.5. Given–When–Then: bảo toàn source label

```text
Given:
  Source field customer.phone is CONFIDENTIAL/PERSONAL_CONTACT.
  Target field delivery.phone is mapped via direct normalization.
  Target default label is INTERNAL.
When:
  Migration attempts to stage and publish the target field.
Then:
  Trusted lineage requires the CONFIDENTIAL protection baseline.
  Target default INTERNAL is not accepted as final class.
  Source/landing/target IAM and purpose are independently checked.
  Publish remains blocked until mapping and controls verify.
```

### 33.6. Given–When–Then: transformation giảm trường

```text
Given:
  Source dataset contains phone, payment reference and order total.
  Approved target weekly KPI should include only aggregates.
  An authorized declassification workflow exists.
When:
  Transform creates an aggregate with small/cohort edge cases.
Then:
  Reviewer checks field exclusion and re-identification risk.
  Only verified output can receive reduced classification.
  Raw landing/staging continues to retain source protection.
  A label reduction never bypasses purpose/recipient restrictions.
```

### 33.7. Given–When–Then: tenant join sai

```text
Given:
  Two synthetic tenants A and B have overlapping local order IDs.
  Migration maps source order IDs to a target surrogate key.
When:
  A join mistakenly omits tenant key.
Then:
  Source-target reconciliation detects cross-tenant mixing.
  Target row-level policy denies unauthorized access.
  Quarantine contains affected records before publication.
  The job is not marked cutover-ready by row-count success.
```

### 33.8. Given–When–Then: CDC thêm field sau approve

```text
Given:
  Source snapshot schema V4 and target mapping V3 passed review.
  CDC schema V5 adds nested customer_private_note.
When:
  Incremental event arrives after mapping approval.
Then:
  Unknown field is quarantined or denied at release.
  Mapping/label/purpose/retention and recipients are re-reviewed.
  Target does not silently inherit default PUBLIC/INTERNAL.
  Safe audit logs refs and reason, not raw note content.
```

### 33.9. Given–When–Then: temporary copy còn sau cutover

```text
Given:
  Restricted source data was extracted to encrypted landing.
  Warehouse target was verified and published.
  Landing object versioning was enabled.
When:
  Cleanup job deletes the current object key.
Then:
  Versioned copies are reviewed under storage lifecycle policy.
  Cleanup status is only VERIFIED for named checked targets.
  Source/target retention and backup snapshots are tracked.
  Migration success is not called universal physical erasure.
```

### 33.10. Given–When–Then: restore và deletion ledger

```text
Given:
  A synthetic subject was deleted at T1.
  An encrypted backup from T0 includes the old subject data.
When:
  Target is restored at T2 for DR testing.
Then:
  Restore remains isolated until deletion reconciliation.
  Old subject record is not served after ledger application.
  Target labels, roles, KMS grants and retention are revalidated.
  The test records its exact scope/restore point/evidence.
```

### 33.11. Given–When–Then: source/target label source thất bại

```text
Given:
  Classification catalog is required for source-to-target mapping.
  Last valid mapping evidence has expired.
  Catalog API becomes unavailable during a new batch.
When:
  Job requests publish of sensitive output.
Then:
  It does not auto-map UNKNOWN to PUBLIC.
  Load can be restricted/quarantined as policy permits.
  Source health failure and release hold are audited safely.
  Retry does not bypass policy after recovery.
```

### 33.12. Given–When–Then: sai nghĩa của success

```text
Given:
  Row counts, checksums and SQL constraints match after ETL.
  Target IAM still allows a broad cross-tenant service role.
When:
  Cutover readiness is evaluated.
Then:
  Data-quality status is PASS.
  Security/control equivalence remains FAIL.
  Cutover stays on HOLD until effective scope is corrected
  and negative tests demonstrate the proper access boundary.
```

### 33.13. Coverage của test matrix

Bộ kiểm thử nên có ít nhất một case thuộc mỗi nhóm:
- Source/target label preservation and conflict.
- Multi-category and derived/re-identification.
- Unknown field, schema drift and policy version.
- Tenant/field/recipient/purpose access.
- Encryption/KMS and cloud snapshot.
- Staging, DLQ, logs, object versions.
- CDC snapshot/replay/delete ordering.
- SaaS/AI and external processing.
- Declassification/SoD and exception expiry.
- Metrics/source-health/evidence integrity.
- Rollback and lifecycle verification.

Không dùng test có fake PII để buộc một vendor thật xử lý data ngoài approved test scope; hãy cô lập egress và dùng mock services khi không có sandbox.

## 34. Bài thực hành Destination classification cho Spring Boot và warehouse

**Bối cảnh:** Một nền tảng giao vận đa tenant sử dụng Spring Boot, PostgreSQL, Kafka CDC, object landing, cloud warehouse, BI, carrier SaaS, AI assistant, Redis, logs/metrics và DR backups. Mục tiêu là migrate một tập dữ liệu mà **không hạ nhãn trái phép, không mở tenant/recipient access, không kéo dài retention hoặc bỏ quên raw copies**.

### 34.1. Các bước thực hành

1. Định nghĩa source products, target products, business purposes và owner.
2. Chọn synthetic data classes và sensitivity levels.
3. Ghi scope cloud accounts, regions, processors, test environments.
4. Tạo source schema v1 gồm 12 fields, 4 fields nhạy cảm.
5. Tạo target schema v1 có 9 fields, với 3 fields không di chuyển.
6. Tạo source-to-target mapping table có transform ref và labels.
7. Đặt `UNKNOWN` cho một free-text source field.
8. Thiết kế taxonomy mapping và conflict rules.
9. Viết data contract cho source/target fields.
10. Định nghĩa tenant key/provenance từ trusted source.
11. Tạo synthetic data Tenant A/B với overlapping local IDs.
12. Thiết kế staging bucket restricted, encryption, region, TTL.
13. Tạo quarantine policy cho unknown records/nested fields.
14. Mô tả transformation giữ nguyên nhãn cho direct phone mapping.
15. Tạo aggregate product và phân tích small-cohort inference.
16. Thiết kế declassification request theo authorized risk workflow.
17. Kiểm tra source class != destination default in safe direction.
18. Tạo manifest có source schema/policy và target schema/policy versions.
19. Thêm transform digest và authoritative job identity.
20. Xây SQL query tìm target fields missing current mapping.
21. Xây Java evaluator cho label/purpose/recipient gate.
22. Tạo target IAM/JIT/RLS and field projection test plan.
23. Test carrier A không thể đọc shipment B.
24. Test user Tenant A không thể đọc records B sau join.
25. Test BI export underlying rows vẫn bị giới hạn.
26. Tạo Kafka CDC event schema với before/after/deletion.
27. Test new nested field arrival after approved snapshot.
28. Test duplicate/out-of-order CDC events.
29. Test delete event rồi restore old backup.
30. Tạo landing/object versioning cleanup inventory.
31. Tạo target retention policy giữ **source business event time**.
32. Test synthetic secret sentinel không xuất hiện trong ETL logs.
33. Mô tả AI tool/prompt/vector/output classification.
34. Thiết kế SaaS/processor recipient and region evidence.
35. Viết cutover readiness matrix; tách data quality và security.
36. Viết rollback plan bao gồm labels/IAM/deletion/copies.
37. Tạo metrics: coverage, unknowns, source health, critical gaps.
38. Chọn 30 cases DC-T001..DC-T100, gồm negative tests.
39. Mô phỏng một alert do target field mislabeled và incident response.
40. Kết luận chỉ trong synthetic test scope và nêu unknowns.

### 34.2. Fixture YAML

```yaml
lab_ref: DESTINATION_CLASSIFICATION_LAB_V3
state: ILLUSTRATIVE_ONLY
environment: ISOLATED_SYNTHETIC
source_ref: source_customer_order_v4
target_ref: target_delivery_warehouse_v3
source_label_policy_ref: CLASS_SOURCE_V4
target_label_policy_ref: CLASS_TARGET_V3
purpose_ref: DELIVERY_OPERATIONS
recipient_refs:
  - APPROVED_CARRIER_TEST
  - APPROVED_INTERNAL_BI_TEST
tenants: [TENANT-TEST-A, TENANT-TEST-B]
source_fields:
  - ref: customer_ref
    categories: [LINKABLE_IDENTIFIER]
    sensitivity: CONFIDENTIAL
  - ref: recipient_phone
    categories: [PERSONAL_CONTACT]
    sensitivity: CONFIDENTIAL
  - ref: payment_token
    categories: [FINANCIAL_TOKEN]
    sensitivity: RESTRICTED
  - ref: private_note
    categories: [UNSTRUCTURED]
    sensitivity: UNKNOWN
target_policy:
  payment_token: EXCLUDE
  private_note: QUARANTINE
  recipient_phone: CONFIDENTIAL
  customer_ref: CONFIDENTIAL
stage:
  classification_floor: PRESERVE_SOURCE
  encryption: REQUIRED
  expiration: POLICY_BOUND
  direct_public_access: DENY
validation:
  tenant_negative_tests: REQUIRED
  schema_drift_tests: REQUIRED
  iam_kms_tests: REQUIRED
  safe_logging_tests: REQUIRED
  retention_restore_tests: REQUIRED
cutover_state: HOLD_UNTIL_VERIFIED
```

Đây là input **giả lập**. Các keys `validation` không tự chạy bất kỳ test/CI policy engine nào.

### 34.3. Expected outcomes

| Synthetic scenario | Expected |
|---|---|
| Phone direct mapping giữ CONFIDENTIAL | Target label current, effective controls tested |
| Payment token có trong raw extracted file | Extraction contract violation, not publish |
| Private note chưa classified | Quarantine/review |
| Unknown nested source key | Mapping/label drift finding |
| Tenant A reads B | Denied |
| BI underlying export attempts raw contact | Restricted output/recipient check |
| Approved aggregate small cohort | Declassification review, not auto PUBLIC |
| New AI provider endpoint | Recipient/purpose review |
| CDC update after delete | No resurrection after reconciliation |
| Target snapshot location outside region policy | Cutover hold/exception route |
| Source class service down | No stale cached PASS |
| Row counts match, IAM too broad | Data quality PASS, security FAIL |
| Landing current object deleted, previous version remains | Copy lifecycle pending |
| Vendor confirms receipt but not internal backup cleanup | UNVERIFIED backup status |

### 34.4. Ví dụ báo cáo kết quả

```yaml
test_run_ref: DC-LAB-RUN-TEST-20261130-01
scope_ref: SHIPPING_TEST_TWO_TENANTS
source_schema_ref: ORDER_V4
target_schema_ref: WAREHOUSE_V3
policy_ref: DEST_CLASS_V4
production_data_used: false
tests:
  direct_class_preservation: NOT_RUN
  unknown_note_quarantined: NOT_RUN
  cross_tenant_auth_denied: NOT_RUN
  new_field_mapping_drift: NOT_RUN
  target_iam_effective: NOT_RUN
  safe_logs_no_synthetic_tokens: NOT_RUN
  old_snapshot_deletion_reconciliation: NOT_RUN
evidence: []
unknowns:
  - vendor_internal_copies
  - actual_production_role_grants
  - production_dynamic_json_keys
conclusion: SYNTHETIC_DESIGN_REVIEW_ONLY
```

Đây chỉ là format, **không được ghi PASS** khi chưa thực thi test. Không dùng production data để đạt điểm của bài thực hành.

### 34.5. Câu hỏi phản biện

**Hỏi:** “Source RESTRICTED nhưng target là encrypted bucket, có thể gắn INTERNAL không?”

**Đáp:** Không tự động. Encryption là control, không thay dữ liệu và obligations. Chỉ hạ nhãn với transformation/output context phù hợp và approved declassification evidence.

**Hỏi:** “Nếu target không hỗ trợ field-level labels, phải làm sao?”

**Đáp:** Dùng isolated datasets, approved views/projections và effective IAM controls phù hợp, hoặc chọn target architecture khác; ghi hạn chế và test. Không đánh dấu policy equivalence khi chưa có compensating controls.

**Hỏi:** “Chúng tôi đã validate row count/checksum 100%, classification đã đạt chưa?”

**Đáp:** Chưa. Cần verify field-level schema/lineage, labels, tenant, purpose, recipient, IAM/KMS, logs, staging/backup và retention.

**Hỏi:** “Một aggregate weekly KPI có thể PUBLIC?”

**Đáp:** Có thể trong một số trường hợp sau review, nhưng phải đánh giá cohort/differencing, linkability, business purpose, recipients và actual output. Không tự PUBLIC vì có `GROUP BY`.

**Hỏi:** “Đã gắn nhãn đúng target table, migration kết thúc chưa?”

**Đáp:** Chưa đủ. Cần copy inventory, CDC drift, backup restore/deletion ledger, target role tests, rollback và source/staging cleanup.

**Hỏi:** “Tại sao cutover phải ngừng khi catalog source tạm lỗi?”

**Đáp:** Vì thiếu authoritative source labels có thể khiến pipeline fail-open. Với sensitive data, policy nên hold/quarantine cho đến khi đủ evidence hoặc authorized exception, không tự dùng default public.

### 34.6. Tiêu chí chấm

| Tiêu chí | Điều kiện đạt |
|---|---|
| Purpose | Source-target use cases and recipients được xác minh |
| Label | Source provenance và derived target rules rõ |
| Mapping | Field/schema/nested paths fully accounted |
| Authority | Declassification/exception không tự approve |
| Staging | Restricted, encrypted, TTL/copy inventory |
| Access | Tenant/field/KMS/recipient effective tests |
| CDC | Version, before-images, tombstones, replay |
| Retention | Original clock/copy/restore/deletion evidence |
| Safe audit | No raw PII/secret in shared logs |
| Cutover/rollback | Negative tests and scoped evidence |
| Reporting | Unknown/unsupported paths rõ |
| Privacy | Synthetic first, no real-data test leakage |

## 35. Sai lầm phổ biến khi phân loại dữ liệu tại đích

| Sai lầm | Vì sao nguy hiểm | Cách làm đúng |
|---|---|---|
| “Chỉ copy source label là đủ.” | Transform/join/context có thể đổi rủi ro | Reclassify output and recipient context |
| “Nếu nhãn bằng nhau thì bảo vệ tương đương.” | Target IAM/KMS/retention khác | Effective control tests |
| “Target default PUBLIC cho unmapped columns.” | Unknown fail-open | Quarantine/conservative label |
| “Đã có table label nên không cần field-level tags.” | Mixed data categories | Field/nested schema map |
| “Thêm JSON nested key không ảnh hưởng policy.” | Schema drift | Dynamic path discovery |
| “Cứ lấy MAX(label_name) bằng SQL.” | Lexical order không là sensitivity | Explicit taxonomy and multi-tags |
| “PHONE hashed thì anonymous.” | Dictionary/linkability | Pseudonymization review |
| “Tokenized IDs là PUBLIC.” | Mapping/key/joins còn | Risk-based classification |
| “GROUP BY luôn anonymous.” | Small cells/differencing | Output inference tests |
| “Đổi JSON sang Parquet làm dữ liệu bớt nhạy.” | Format ≠ content | Preserve source protection |
| “Mask ở UI đủ cho BI exports.” | Raw underlying rows có thể tải | Server-side projection/export checks |
| “Source collection purpose tự áp cho AI training.” | Purpose creep | Explicit recipient/purpose review |
| “One approved vendor means mọi subprocessor approved.” | Onward processing drift | Vendor chain review |
| “Primary DB region là toàn bộ data region.” | Backup/log/AI/remote support khác | Full copy/transfer map |
| “TLS và encrypted storage chứng minh data được phép share.” | Encryption không là authorization | Field/tenant/purpose controls |
| “KMS encryption pass nghĩa không có external decrypt.” | Grant chain | Effective KMS/restore tests |
| “Read-only DB role không thể export.” | JDBC/COPY/BI downloads | Query/export path governance |
| “RLS có nghĩa superuser không thể bypass.” | DB role semantics | Effective identity tests |
| “Từng tenant row count đúng là hết risk.” | Tenant keys/join mismatch | Cross-tenant synthetic negative tests |
| “ETL job hoàn thành là target được publish.” | Stage vs release khác | Explicit cutover gate |
| “Một raw landing chỉ tồn tại 30 phút nên không cần label.” | Sensitive during lifetime | Restricted staging and TTL |
| “Quarantine file không là dữ liệu thật.” | Raw failures present | IAM/retention/owner |
| “Failed row có thể log để tiện debug.” | Copy PII/secrets vào SIEM | Safe reason codes/evidence vault |
| “Object filename không chứa dữ liệu.” | Có thể lộ PII | Opaque refs/names |
| “One DELETE removes all object versions.” | Storage versioning | Copy lifecycle verification |
| “Target retention bắt đầu từ load time là hợp lý.” | Có thể kéo dài thời gian giữ | Preserve event/retention clock |
| “Backup deletion = source deletion.” | Restore/copies khác | Per-target ledger |
| “Retired source khỏi cần quản trị.” | Old snapshots/DR/exports | Decommission plan |
| “CDC topic đã có labels snapshot là đủ.” | Event schema drift | Continuous label validation |
| “Before image trong DELETE không nhạy cảm.” | Có thể chứa raw fields | Event classification and DLQ |
| “Retry duplicate events đều là data leak.” | Transport vs actual transfer | Correct outcome semantics |
| “Một late update không thể hồi sinh deleted record.” | Ordering failure | Tombstone/version guards |
| “BI report aggregate chắc chắn an toàn khi download.” | Underlying rows khác | Separate export tests |
| “AI embedding không chứa thông tin cá nhân.” | Linkability/derived risk | Vector/data lineage |
| “Prompt nhắc model không tiết lộ là đủ.” | Tool/backend auth bypass | Source-side least privilege |
| “Chỉ target warehouse là destination.” | Logs/staging/DR/processor copies | Full target graph |
| “Manifest ghi label là trust được.” | Producer can spoof | Provenance/integrity |
| “Hash low-entropy customer ID là safe metadata.” | Linkability/dictionary | Restricted refs/minimization |
| “Catalog PASSED chứng minh target role đúng.” | Paper classification | Runtime IAM tests |
| “Một scanner hết quyền nên không có unknowns.” | Coverage blind spot | Source health/unknown state |
| “100% coverage trong known fields là global complete.” | Dynamic fields/shadow data | Scoped claim and gaps |
| “Một unscannable sensitive asset nên bị loại mẫu số.” | Metric gaming | Keep unknown in denominator |
| “JOIN evidence COUNT(*) luôn đếm unique fields.” | Duplicate lineage rows | Canonical DISTINCT/EXISTS |
| “Row count match chứng minh labels đúng.” | Independent concern | Security gate |
| “Declassification request có chữ approved là đủ.” | Authority/version unknown | Signed/scoped review |
| “Implementer được self-approve downgrade để kịp deadline.” | SoD issue | Independent decision |
| “Exception wildcard có thể áp mọi regions.” | Overbroad risk | Scoped TTL exception |
| “Cutover một lần thì không cần monitor schema.” | Post-release drift | Event-driven validation |
| “Rollback là switch routing, không cần security test.” | Old IAM/deletion may be stale | Full failback revalidation |
| “Chỉnh catalog label là đã thu hồi file leak.” | Downloaded copies remain | Access revoke/copy remediation |
| “Snapshot share chứng minh plaintext read.” | State distinction | Scoped evidence |
| “Không có export log nghĩa chắc không ai download.” | Missing source | Coverage quality statement |
| “Security alert chứa raw payload là tốt.” | Secondary PII copy | Restricted evidence workflow |
| “Vendor ACK xóa là all-copy erasure.” | Internal backups unknown | Per-target verification |
| “Một synthetic test PASS = production complete.” | Environment/config khác | Bounded report |
| “Migration success 100% = privacy compliance 100%.” | Different obligations | Multi-control/legal review |
| “Unknown data class là low risk.” | Uncertainty | Conservative risk handling |
| “Tất cả labels nên giảm để BI dễ dùng.” | Business pressure over controls | Purpose-limited data products |
| “Không cần lưu mapping policy version.” | Audit impossible | Versioned provenance |
| “Một target field derived không cần source lineage.” | Hidden sensitive inputs | Multi-parent mapping |
| “Lưu raw logs vô hạn để thuận tiện audit.” | Retention/PII risk | Minimal bounded audit |
| “Bỏ kiểm tra KMS khi snapshot encrypted.” | Decrypt/restore capability | Key and IAM policy review |
| “Quarantine là complete remediation.” | Risk persists | Owner/TTL/review |
| “Thay đổi SaaS processor không ảnh hưởng data class.” | Recipient obligations and copies | Reassess deployment |
| “Biến output PUBLIC làm source cũng PUBLIC.” | Reverse label laundering | Isolated derived classification |

## 36. Lộ trình triển khai Destination classification

### 36.1. Giai đoạn 0 — Inventory và mục đích

- Xác định source/target products, field schemas, classification owners.
- Lập danh sách data categories và unknowns.
- Xác định business purposes, tenants và recipients.
- Inventory cloud accounts, vendors/regions, backups/logs/test copies.
- Chọn migration type: bulk, CDC, dual-write, replay, SaaS/cloud export.
- Ghi target control capabilities và gaps.
- Xác định cutover/rollback authority và decision gates.

### 36.2. Giai đoạn 1 — Design field mapping và policy

- Canonical source→target field mappings.
- Data transformations and lineage.
- Sensitivity/category propagation.
- Unknown/unstructured content policy.
- Derived risk/declassification workflow.
- Source/target taxonomy mapping/versioning.
- Purpose/recipient/region approval.
- Retention clocks and deletion propagation.
- Target role/KMS/backup/log requirements.

### 36.3. Giai đoạn 2 — Staging và restricted pilot

- Dedicated encrypted landing and temp tables.
- Safe manifest/copy inventory.
- Source-side extraction field allowlist.
- Trusted job identity and schema versions.
- Quarantine on mismatch.
- Minimal structured audit.
- Synthetic two-tenant/PII marker test data.
- Event-driven drift alerts.

### 36.4. Giai đoạn 3 — Verification and negative tests

- Target schema and nested paths map.
- Correct classes and categories after transforms.
- Effective target IAM/RLS/column masking.
- KMS decrypt/restore/access.
- Carrier/vendor/AI recipient scope.
- BI underlying exports and logs.
- CDC/dedup/delete ordering.
- Backup/retention/restore reconciliation.
- Declassification authority/version.
- Readiness evidence and explicit blockers.

### 36.5. Giai đoạn 4 — Controlled cutover

- Snapshot and CDC watermarks recorded.
- Data/business and security gates pass.
- Approved names/roles/routes switched.
- Monitor schema/label/purpose drift immediately.
- Guard rollback rights/copies and target exports.
- Revoke temporary broad grants.
- Keep verified audit/source health.
- Record exact scope/owners/decision time.

### 36.6. Giai đoạn 5 — Operate and decommission

- Owner recertifies labels/processing purposes.
- New fields/recipients/AI models trigger review.
- Backup/DR restore exercises.
- Target access logs and export monitoring.
- Retention/deletion/copy remediation.
- Old source decommission under hold/rollback plan.
- Remove staging objects/versions and secrets safely.
- Report source/target inventory confidence.
- Rerun negative tests after policy/platform changes.

### 36.7. Khi target không có đủ khả năng bảo vệ

Nếu không thể enforce field/tenant separation tại đích:
- Segregate datasets/accounts/views or avoid copying sensitive fields.
- Use an approved API release boundary, not broad SQL read.
- Add proxy/ABAC/tokenization where reliable.
- Choose alternate storage/product architecture.
- Escalate residual risk with scope and expiry.
- Hold unsafe cutover if no acceptable control.

Không tự giảm classification để “vừa” với chức năng của target platform.

## 37. Operational monitoring và xử lý classification drift sau migration

### 37.1. Drift cần phát hiện

- New source columns/nested fields.
- New transform code/schema versions.
- New warehouse data products/views/CTAS.
- New target IAM/DB roles/KMS grants.
- New service/API/BI exports.
- New cloud region/backup vault.
- New SaaS/AI model or subprocessor.
- New purpose and retention.
- New logs/telemetry sinks with raw payload.
- New CDC/DLQ event formats.

### 37.2. Monitoring nên phân lớp

1. **Metadata:** Labels/schema/owner/purpose current?
2. **Effective controls:** IAM/RLS/KMS/field projection?
3. **Operation:** Extraction/transforms/CDC and publish events?
4. **Copy lifecycle:** Landing/backup/exports/AI/vendor?
5. **Health:** Source scanner/audit/evaluator availability?
6. **Incident:** Confirmed policy mismatch/access/transfer?

Một metric drift count không thay được evidence rằng data đã ra ngoài hay chưa.

### 37.3. Alerts cần reason codes và owner

```json
{
  "alert_ref": "DC-ALERT-TEST-035",
  "job_ref": "SHIP-MIG-TEST-02",
  "target_asset_ref": "delivery_warehouse_v3",
  "field_ref": "recipient_private_note",
  "reason_code": "NEW_UNCLASSIFIED_NESTED_FIELD",
  "policy_ref": "DEST_CLASS_V4",
  "severity_ref": "REVIEW_REQUIRED",
  "source_health": "AVAILABLE",
  "release_state": "QUARANTINED",
  "owner_ref": "delivery_data_owner",
  "evidence_ref": "EVIDENCE-TEST-035"
}
```

Không có raw private note, subject ID hoặc customer email. Severity phải theo risk context, không lấy mặc định mọi unknown = confirmed breach.

### 37.4. Drift source health

Nếu schema registry/label source không hoạt động, alert telemetry reliability và hold related releases. Báo `UNKNOWN`, không ghi “no drift detected”. Sau recovery, replay/dedup event changes và review late arrivals.

### 37.5. SOAR/automation có guardrails

Auto-quarantine unknown file có thể phù hợp khi impact/boundary rõ; auto-delete encrypted DR backup do một label mismatch có thể làm mất recovery evidence. Automation cần authority, rollback, idempotency và incident escalation.

### 37.6. Analyst workflow

Analyst xem safe metadata và version/evidence refs; nếu cần raw test sample thì dùng synthetic fixture; production payload chỉ truy cập trong restricted incident vault sau approval và retention. Không biến monitoring thành đường tạo thêm bản sao.

## 38. Evidence, review cadence và Definition of Done

### 38.1. Một destination classification PASS cần gì?

Đối với một *named target data product and release path*:
1. Source/target asset và schema refs known/current.
2. Field-level mappings và nested paths complete trong declared population.
3. Source label/categories verified, not default UNKNOWN.
4. Transformation semantics reviewed, derived risk assessed.
5. Destination labels/tags and evidence current.
6. Purpose/tenant/recipient/location approved.
7. IAM/RLS/field/DB/BI/cloud/KMS controls tested.
8. Staging/log/CDC/DLQ/backup/AI copies inventoried.
9. Retention/deletion/restore and rollback checks.
10. Data-quality and security negative tests passed.
11. Exceptions scoped/approved/expiry, blockers disclosed.
12. Monitoring/source health and owner for future changes.
13. Evidence time/version/owner and limitations recorded.

### 38.2. Quality gates nên tách trạng thái

```text
MIGRATION_DATA_QUALITY_PASS
MIGRATION_CLASSIFICATION_PASS
MIGRATION_ACCESS_CONTROL_PASS
MIGRATION_PURPOSE_RECIPIENT_PASS
MIGRATION_COPY_LIFECYCLE_PASS
MIGRATION_AUDIT_COVERAGE_PASS
MIGRATION_ROLLBACK_READY
CUTOVER_AUTHORIZED
```

Nếu chỉ một gate critical fail, cutover không tự PASS do tổng trung bình. `CUTOVER_AUTHORIZED` là decision của người/cơ chế có thẩm quyền, không phải chính ETL đã chạy xong.

### 38.3. Evidence levels

| Mức | Điều biết được |
|---|---|
| DECLARED | Contract/policy đã viết |
| CONFIGURED | Tag/ACL/KMS setting được ghi nhận |
| VERIFIED_METADATA | Current source/target lineage/label evidence |
| NEGATIVE_TESTED | Denied paths đã test trong scope |
| RUNTIME_OBSERVED | Job/target serving events trong scope |
| LIFECYCLE_VERIFIED | Named copy/deletion/restore targets có evidence |
| UNKNOWN | Nguồn/đích không quan sát đủ |

Không tuyên vendor internal copy/AI subprocessor 100% có label/TTL nếu chỉ có contractual declaration mà không có assurance phù hợp.

### 38.4. Review triggers

- Source/target schema/transform changes.
- Policy/version/recipient/region changes.
- IAM/KMS/backup configuration changes.
- Vendor/processor/AI tool changes.
- New incident/DLP finding.
- Retention/legal hold/deletion changes.
- New derived dataset/BI export.
- Source/target scanner health degradation.
- Rollback or DR restore.

### 38.5. Chưa phải compliance certification

Destination classification PASS trong synthetic migration scope không chứng minh doanh nghiệp tuân mọi quy định hay không còn dữ liệu nhạy cảm. Legal/privacy/business/security evaluations có phạm vi khác; bài học này chỉ hướng dẫn thiết kế/kiểm chứng kỹ thuật–governance cho đích migration.

## 39. Checklist triển khai Destination classification

### 39.1. Scope, mapping và nhãn

- [ ] Có source/target asset refs, owners và mục đích rõ.
- [ ] Source inventory bao gồm fields, nested paths, data classes.
- [ ] Target schema và population được xác định theo version.
- [ ] Data categories tách khỏi sensitivity levels.
- [ ] Source label sources đáng tin và có evidence freshness.
- [ ] Không tin label/approval do caller tự khai.
- [ ] Taxonomy mapping được review, versioned, có unknown rules.
- [ ] Mỗi target field có lineage/transform refs cần thiết.
- [ ] Join/multi-source output có combined category review.
- [ ] Passthrough/normalization không tự downgrade.
- [ ] Derived/aggregate/AI outputs được phân loại lại theo context.
- [ ] Masking/tokenization không tự được coi anonymous.
- [ ] Small-cohort/differencing risk được kiểm khi hạ nhãn.
- [ ] New fields/nested keys không auto PUBLIC.
- [ ] Declassification approvals có evidence, scope và expiry.
- [ ] Old source/staging không hạ nhãn từ derived output.

### 39.2. Target controls và processing rights

- [ ] Target field/row/tenant access policies được test.
- [ ] Actual service/vendor/BI/DB roles được verify.
- [ ] Privileged/RLS bypass paths được xem xét.
- [ ] Field projections loại forbidden data khỏi outputs.
- [ ] KMS encrypt/decrypt/restore grants có effective review.
- [ ] Destination account/region/processor approved.
- [ ] Purpose/data minimization không bị migration mở rộng.
- [ ] SaaS/AI/subprocessor changes trigger review.
- [ ] BI drill-down/download khác chart được test.
- [ ] AI tool/SQL permissions bounded by source policy.
- [ ] Logs/trace/metrics labels không chứa raw PII/tokens.
- [ ] Schema/label policy versions pinned at execution.
- [ ] Incident freeze/hard denies không bị exception chung bypass.

### 39.3. Copies, retention và streaming

- [ ] Landing/staging/quarantine có label/IAM/KMS/TTL.
- [ ] Object names/metadata không lộ customer identities.
- [ ] Failed rows/DLQs được xem như bản sao có classification.
- [ ] CDC initial snapshot và incremental events cùng được kiểm.
- [ ] CDC before-images/tombstones có data-class assessment.
- [ ] Retry/replay/ordering và old update-after-delete được test.
- [ ] Retention clocks giữ source business event semantics.
- [ ] Warehouse time travel/materializations có copy inventory.
- [ ] Redis/search/BI/export caches được theo dõi.
- [ ] Backup/DR vaults, regions, KMS grants được review.
- [ ] Restore cũ replay deletion/role ledger trước khi serve.
- [ ] Source/copy lifecycle không biến mất khi cutover.
- [ ] Object versioning/old snapshots có cleanup plan.
- [ ] Vendor deletion ACK và actual verified copy states tách.
- [ ] Rollback plan gồm labels/IAM/retention/logs/copies.
- [ ] Temporary migration grants bị revoke và verify.

### 39.4. Metrics, verification và incident

- [ ] Data quality và security classification gates khác nhau.
- [ ] Row count/checksum không được coi proof target labels.
- [ ] Classification coverage có denominator/unknowns đúng.
- [ ] Critical unclassified fields hiển thị riêng.
- [ ] Schema drift/evidence expiry/source health được monitor.
- [ ] Quarantine không tự được coi remediation complete.
- [ ] Exceptions có authority/TTL/version và SoD.
- [ ] Cutover approval không dựa text `approved=true`.
- [ ] Negative tests multi-tenant/recipient/field/DB/KMS được chạy.
- [ ] Synthetic fixtures, no production PII trong tests.
- [ ] Incident runbook tách label mismatch với actual disclosure.
- [ ] No raw payload/signed URL trong alerts/tickets.
- [ ] Per-recipient/export/copy remediation evidence được lưu.
- [ ] Kết quả test/report nêu exact scope và limitations.
- [ ] Review triggers cho new fields/roles/recipients/restore.
- [ ] Không tuyên “all company data safe” từ một migration.

## 40. Tổng kết: phân loại lại tại đích là một security release gate

Trước khi xác nhận **Destination classification**, hãy trả lời sáu câu hỏi:

1. **What arrived?** Những source fields, nested keys, metadata, categories và derived outputs nào thực sự nằm ở target, staging và downstream copies?
2. **How did it change?** Normalization, masking, tokenization, join, aggregate, AI enrichment và declassification có thay sensitivity/linkability không?
3. **Who may use it and why?** Business purpose, tenant, object, recipient, processor, region, IAM/KMS và export paths có approved/verified không?
4. **Which controls are effective?** Source→target label lineage, field projection, RLS, encryption, safe audit, retention, DR và data lifecycle có qua negative tests không?
5. **What happens on change/failure?** Schema drift, CDC replay, unknown fields, missing source catalog, temporary copies, deletion and rollback được xử lý fail closed hoặc quarantine như thế nào?
6. **What evidence proves readiness?** Manifest/schema/policy/transform versions, target status, classification coverage, independent reviewer, cutover authority, source health và unknowns có rõ không?

**Ghi nhớ:** **Destination classification không phải thao tác sao chép nhãn từ bảng nguồn sang bảng đích.** Đó là việc **đánh giá lại dữ liệu đã biến đổi trong ngữ cảnh target**, bảo toàn hoặc tăng bảo vệ khi cần, chỉ hạ nhãn khi có **approved declassification evidence**, và kiểm tra các chiều độc lập **purpose–tenant–recipient–region–access–KMS–retention–copies**. Migration thành công về row count, schema hoặc encryption **không chứng minh** source/target controls tương đương. Cần quản trị mọi destination thật — **landing, quarantine, CDC, DLQ, logs, BI, SaaS, AI, backups, test và restore** — với nhãn đúng, quyền hiệu dụng, evidence và cleanup. **Chỉ công bố PASS trong phạm vi đã xác minh, giữ UNKNOWN/UNVERIFIED rõ ràng và không dùng một nhãn đẹp để che giấu dữ liệu hoặc bản sao chưa được bảo vệ.**











