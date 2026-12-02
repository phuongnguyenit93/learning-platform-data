# Đã có classification matrix: tiêu chí kiểm chứng trước khi đưa hệ thống vào production

**“Đã có classification matrix”** là một mục trong **checklist production**, nhưng chỉ đánh dấu **PASS** khi tổ chức có **ma trận phân loại dữ liệu đủ phạm vi, đúng ngữ nghĩa, có người phê duyệt, có phiên bản và được nối vào kiểm soát đang thực thi**. Một file Excel liệt kê `orders=CONFIDENTIAL` hoặc một cột `classification` trong catalog **chưa đủ**: cần chứng minh đã phân loại những dữ liệu và bản sao thực sự được thu thập/xử lý/chia sẻ; biết tác động tới masking, IAM, DLP, retention, deletion, backup, test, logs; và có cách phát hiện dữ liệu mới hoặc chưa thể quan sát.

Bài học thuộc chương **Checklist production**, dịch vụ `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Mục tiêu dịch vụ là thiết kế **chính sách phân loại và tối thiểu hóa dữ liệu** từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ; người học vận dụng **masking, hạn chế thu thập, retention, xóa dữ liệu**, bảo vệ **log, bản sao và dữ liệu kiểm thử** suốt vòng đời. Classification matrix ở đây là **đầu vào quản trị có thẩm quyền** cho các quyết định đó, không thay thế chúng.

> **Định nghĩa “PASS”:** Trong phạm vi release đã công bố, mỗi dữ liệu/bản sao quan trọng có **classification theo loại và mức độ**, liên kết với **source/field/schema, owner và policy version**, được xem xét theo **purpose, người nhận và vòng đời**, có **control obligations** được kiểm thực tế tại các điểm cung cấp dữ liệu. Mọi phần **UNKNOWN/PARTIAL/UNOBSERVABLE** phải được ghi cùng chủ sở hữu, rủi ro, biện pháp bảo vệ tạm và kế hoạch xử lý; không được âm thầm tính vào tỷ lệ hoàn tất.

**Mục tiêu học tập:** Sau bài này, người học có thể: phân biệt classification matrix với data inventory, access matrix, purpose-to-field matrix và retention schedule; thiết kế ma trận theo **field/record/document/copy**, taxonomy và inheritance; đặt RACI/owner, chuẩn hóa rule, kiểm version/conflict/unknown; liên kết nhãn với **collection/access/export/log/backup/deletion**; đưa vào CI/CD và release gates; viết YAML/JSON/SQL/Java/Spring Boot và Mermaid minh họa; vận hành KPI, audit, negative tests, case study và checklist go/no-go.

**Giới hạn:** `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` và các categories trong ví dụ là taxonomy **giả định**, không phải quy định chung cho mọi nước, ngành hoặc công ty. Thời hạn retention, lawful basis, hold và contractual transfer phải lấy từ thẩm quyền/policy áp dụng; không suy chúng chỉ từ nhãn. Các ví dụ technical là mẫu học tập cần review, hardening, test và tích hợp vào stack thật trước production. Chỉ hoàn thành **STEP_4 WRITE/readback** tại đây, không tự chạy Content QA chuyên sâu thuộc STEP 6.

## 1. Mục “Đã có classification matrix” xác nhận điều gì?

Câu hỏi production readiness không đơn giản là “Có bảng phân loại không?” mà là:

1. Có **taxonomy và định nghĩa nhãn** nhất quán, đã được phê duyệt?
2. Có **inventory đủ** các data assets, paths, categories, records và copies **trong release scope**?
3. Có phân loại **theo đúng độ chi tiết**: field, row, document, derived object khi cần?
4. Có **data owner, steward và authority** ký từng quyết định nhạy cảm?
5. Nhãn có gắn **source provenance và schema/version/effective time**?
6. Có giải quyết **mixed classifications, inheritance, conflicts, false positives/unknowns**?
7. Có liên kết **purpose-to-field** để biết trường đó thực sự cần cho use case?
8. Có định nghĩa nghĩa vụ **masking, IAM, field-level projection, encryption/keys, DLP và export scope**?
9. Có mapping tới **retention, hold, deletion/restriction và data copies**, không suy TTL từ sensitivity?
10. Có **actual PEP verification** cho API/DB/event/export/logs/backup/CI/SaaS?
11. Có quy trình **schema change / classification drift / new destination** để matrix không cũ sau deploy?
12. Có báo cáo **unknown coverage, exceptions và release blockers** minh bạch?

Nếu chỉ có **ma trận tồn tại nhưng chưa áp kiểm soát**, có thể đánh dấu **DOCUMENTED**, không được suy là **PRODUCTION_VERIFIED**. Cấp chấp nhận một risk exception phải được tách khỏi tình trạng kiểm thử thực tế.

## 2. Phân biệt classification matrix với bốn tài liệu khác

| Artefact | Câu hỏi cốt lõi | Ví dụ | Điều nó **không tự chứng minh** |
| --- | --- | --- | --- |
| **Data inventory/map** | Data ở đâu, từ đâu, đi đâu? | `orders.delivery_phone` → Kafka → warehouse. | Nhãn, quyền, mục đích có hợp lệ không. |
| **Classification matrix** | Thuộc loại gì, nhạy cảm đến đâu, nghĩa vụ bảo vệ gì? | `delivery_phone` = `PERSONAL_CONTACT / RESTRICTED`. | Có thực sự cần thu hay được phép gửi Finance không. |
| **Purpose-to-field necessity matrix** | Mục đích nào cần trường/records nào, với độ chi tiết gì? | Finance chỉ cần amount/currency/period. | Nhãn có đúng hay PEP đã deny phone không. |
| **Access/handling matrix** | Ai được VIEW_MASKED/VIEW_RAW/EXPORT/DECRYPT ở đâu? | Support MASKED, Shipping scoped RAW. | Retention/hold/deletion có đúng căn cứ không. |
| **Retention/disposition schedule** | Giữ/xóa/hạn chế lúc nào, theo thẩm quyền nào? | Contact hết purpose, invoice còn record obligation. | Không tự xác định sensitivity/cross-tenant authorization. |
| **Copy/evidence registry** | Bản sao nào đã apply, copy nào còn unknown? | Warehouse A VERIFIED, vendor backup UNKNOWN. | Không thay authority cho classification và purpose. |

**Liên kết được tất cả các artefacts** mới làm mục checklist hữu ích: `asset_ref` + `field_path` + `schema_version` + `classification_decision_ref` liên kết đến `purpose_ref`, `access_policy_ref`, `retention_policy_ref` và `copy_ref`. Nhưng không nhét mọi quyết định vào một cột enum; mỗi loại policy có **owner và vòng đời riêng**.

## 3. Taxonomy production cần rõ nghĩa và không lẫn chiều

Một taxonomy có thể gồm các mức nhạy cảm sau **chỉ để minh họa**:

| Mức | Ý nghĩa tham khảo | Hướng xử lý có thể cần |
| --- | --- | --- |
| `PUBLIC` | Nội dung được phép công bố cho audience đã xét. | Kiểm thật sự đã duyệt publication, integrity, retention. |
| `INTERNAL` | Chỉ dùng trong tổ chức theo mục đích phù hợp. | AuthN/AuthZ theo role, giới hạn external sharing. |
| `CONFIDENTIAL` | Dữ liệu nghiệp vụ nhạy cảm nếu lộ/sửa trái quyền. | Least privilege, protected transfers, export review. |
| `RESTRICTED` | Dữ liệu cần hạn chế cao theo impact/context. | Fine-grained fields/tenant/purpose, strict export, bounded evidence. |

**Category không phải sensitivity**: `PERSONAL_CONTACT`, `FINANCIAL_RECORD`, `CREDENTIAL`, `SUPPORT_FREE_TEXT`, `BUSINESS_REPORT`, `SECURITY_EVIDENCE`, `DERIVED_FEATURE` mô tả loại dữ liệu. Một field có thể thuộc **nhiều categories** (chẳng hạn support free-text có cả contact và secret). Nhãn `MASKED`, `ENCRYPTED`, `KEEP`, `NO_EXTERNAL_SHARE` thường là **state/control/retention obligation**, không phải một level cùng trục với PUBLIC.

Cần có định nghĩa chính thức về **thứ tự/floor** nếu muốn dùng phép lấy mức cao hơn. Hai labels khác loại như `PCI` và `PERSONAL_CONTACT` không có phép `max()` hiển nhiên. Public availability không làm dữ liệu hết cần purpose/retention review, cũng không biến dữ liệu công khai thành quyền publish mọi bản liên quan.

## 4. Đơn vị một hàng trong matrix là gì?

Một hàng chỉ có `database_name` và `level` thường quá thô. Granularity nên chọn theo **quyết định kiểm soát có thể thực thi**.

| Cấp | Ví dụ | Khi phải chi tiết hơn |
| --- | --- | --- |
| Data product/dataset | `commerce_orders`. | Trong dataset có invoices và phones cần nghĩa vụ khác. |
| Table/collection | `orders`. | Có mixed categories hoặc views phục vụ vai trò khác nhau. |
| Field/JSON path | `orders.delivery_phone`, `metadata.contact.phone`. | Record/tenant context làm quyền khác nhau. |
| Record type | `invoice_record`, `shipment_record`. | Retention/hold và business lifecycle khác nhau. |
| Document/attachment | PDF invoice, ticket attachment. | Mixed PDF pages, embedded attachments/OCR/metadata. |
| Event/message | `OrderRevenueRecorded`. | Payload nhiều fields, consumer/purpose khác. |
| Copy/version | `orders_export_2026` object version, snapshot generation. | Copy có recipient/region/retention riêng. |
| Derived artifact | Search index, embedding, OCR summary. | Derived vẫn có linkability, source data đã bị restrict. |
| Tenant/region/recipient | Tenant A, vendor B, DR region. | Permissions và geography/contract khác nhau. |

**Quy tắc:** Phân loại ở cấp rộng có thể dùng làm **protection floor**, nhưng không được tự gán cho mọi field một purpose hoặc retention chung. Field-level labels phải có identity/version và được evaluate tại các đường đọc/ghi cụ thể; một label table-level không tự che cột Restricted khi DB SELECT vẫn rộng.

## 5. Các trường tối thiểu của một classification matrix có thẩm quyền

| Cột | Ví dụ | Tại sao cần |
| --- | --- | --- |
| `asset_ref` | `commerce_orders`. | ID ổn định, tránh dùng tên tự do. |
| `field_path / record_type_ref` | `orders.delivery_phone`. | Granularity/lineage theo trường. |
| `schema_version_ref` | `orders_schema_v23`. | Field có thể đổi nghĩa sau migration. |
| `source_system_ref` | `order_service`. | Nguồn nhãn và trust domain. |
| `data_category_refs` | `PERSONAL_CONTACT`. | Nghĩa dữ liệu, subtype. |
| `sensitivity_ref` | `RESTRICTED`. | Handling floor. |
| `classification_basis/evidence_ref` | `steward_decision_v7`. | Giải thích lý do. |
| `data_owner_assignment_ref` | `logistics_data_owner_v4`. | Người accountable đúng authority. |
| `steward_ref` | `commerce_steward`. | Duy trì metadata, review. |
| `provenance_ref` | `trusted_schema_catalog`. | Nhãn tự khai khác nhãn approved. |
| `classification_policy_version_ref` | `data_classification_policy_v8`. | Đối chiếu với PEP/deploy. |
| `purpose_policy_refs` | `SHIPMENT_FULFILLMENT`. | Link tới necessity quyết định riêng. |
| `control_obligation_refs` | `MASK_FOR_SUPPORT`. | Hướng triển khai handling. |
| `retention_policy_ref` | `contact_retention_rule_v3`. | Link tới source thẩm quyền khác. |
| `hold/restriction_ref` | `current_record_ledger`. | Không bỏ current rights khi restore. |
| `recipient_scope_refs` | `assigned_shipping_processor`. | External/internal recipients hợp lệ. |
| `copy_lineage_ref` | `contact_copy_graph_v9`. | Kho hiện hành/copies bị ảnh hưởng. |
| `effective_from/next_review` | Approved timestamps. | Chống stale decision, owner offboard. |
| `approval_ref` | `review_opaque_041`. | Ai ký và có mandate hay không. |
| `coverage_state` | `VERIFIED / PARTIAL / UNKNOWN`. | Không che gaps. |

**Không đặt raw customer phone, email, name, plaintext tokens vào matrix**. Đây là kho governance metadata; identifier và evidence refs vẫn có thể liên kết nên cần ACL/retention và controls riêng.

## 6. Data owner, steward và approval path trong checklist

Một row đủ cột nhưng **owner không hợp lệ** vẫn có thể FAIL.

| Vai trò | Decision rights | Không nên nhầm |
| --- | --- | --- |
| **Business/data owner** | Chịu trách nhiệm business data domain, field necessity/purpose, classification signoff trong mandate. | Không mặc nhiên có raw read/DB admin. |
| **Data steward** | Kiểm category, schema, lineage, quality, mappings, review queues. | Không tự approve high-risk downgrade nếu thiếu quyền. |
| **Security/IAM** | Định nghĩa handling controls, IAM/KMS/PEP, risk và negative tests. | Không thay thế business purpose owner. |
| **Privacy/legal/records** | Review lawful basis, retention, holds, cross-border/contract khi cần. | Không tự chứng minh actual API/DB controls. |
| **Engineering/Platform custodian** | Implement DTOs, labels, schema gates, storage, event routing, deletion. | Không tự sở hữu data purpose vì có admin access. |
| **Vendor/recipient owner** | DPA/subprocessor/contract, export destination và offboarding. | Vendor certificate không chứng minh mọi offline copies. |
| **Independent assurance** | Review evidence, test scope, residuals và signoff đúng quyền. | Không nên đọc raw PII nếu metadata đủ. |

### Một approval record hợp lệ

- **Actor/role active**, người/đơn vị thật nhận trách nhiệm, không chỉ `owner_email!=null`.
- **Approval scope** gồm asset/field/category/purpose/recipient/tenant/time và version.
- **Không self-approve** reclassification downgrade hoặc quyền raw high risk.
- **Rationale** nêu semantics/impact/nguồn chứng cứ; có thể dùng sample giới hạn trong evidence store.
- **Review trigger** khi source schema, data use, vendor, classification taxonomy hoặc retention đổi.
- **Deactivated owner** trở thành pending reassignment, không dùng approval cũ để authorize mục đích mới vô hạn.

## 7. “Có matrix” nhưng coverage thấp: đo gì trước production?

**Eligible population** không chỉ là tables trong database. Cần inventory:

1. Web/mobile/partner input schemas, hidden SDK fields, free text, file uploads.
2. Primary DB tables/JSON paths, materialized views, CDC streams.
3. Read replicas, cache, search index, feature store, vectors/embeddings.
4. Kafka/queues, dead-letter queues, delayed retries/replay topics.
5. Warehouse/raw landing/data lakes, BI/report exports.
6. Object storage, PDF/Excel/CSV attachments, versioned objects, signed links.
7. Operational logs/APM/traces/metrics, DLP findings và audit evidence.
8. CI/test fixtures, snapshots, build artifacts, screenshots/HAR, container layers.
9. Backup/DR archives/cross-region copies, restore sandboxes.
10. SaaS/vendor/subprocessor/OCR/AI inputs/outputs, offline recipient copies.
11. Legacy systems, shadow datasets, old event formats, previous schema versions.
12. Cloud accounts/projects/tenants/regions và unmanaged endpoints có thể đã nhận dữ liệu.

Không nhất thiết phải **scan mọi byte** ở mọi bản sao nếu có policy/evidence đủ; nhưng phải có **coverage model**: discovered/eligible, observable, sampled, parser-supported, unobservable và risk/owner cho gaps. Đừng tính vendor account chưa enumerate vào `no sensitive data`.

### Coverage cần ít nhất ba mẫu số

- **Asset coverage:** eligible assets/fields có classification được approve.
- **Data-flow coverage:** source→target/recipient có handling decision và copy ownership.
- **Effective-control coverage:** các PEP/entry/egress paths đã được thử với positive/negative cases.

Một tỷ lệ `100% asset labels` có thể cùng tồn tại với `0% verified exports`; tiêu chí production phải đánh giá riêng.

## 8. Chọn classifier và provenance: approved ≠ predicted

Các nhãn đến từ:

- **Schema/design decision** được owner/steward approve cho field xác định.
- **Trusted classification service** với policy/version và decision owner.
- **DLP pattern detector**: tìm match email/phone/token, có FP/FN và parser gaps.
- **ML/AI classifier**: ước lượng category, có confidence nhưng không tự là authority.
- **Partner/document label**: nhãn từ file, hệ SaaS hoặc người dùng; cần trust review.
- **Legacy label mapping**: nguồn/version/field context và quy tắc đã duyệt.
- **Inherited label** từ parent table/bucket/file: protection floor hoặc initial candidate.
- **Current restriction ledger**: không phải classification nhưng có quyền ưu tiên khi serving.

Chính sách cần phân biệt **`PROPOSED` / `APPROVED` / `REVIEW_REQUIRED` / `UNKNOWN`**. Một scanner phát hiện `PHONE_LIKE` trong synthetic fixture không đủ xác định mọi rows là PII thật; không match cũng không chứng minh an toàn nếu parser thiếu, archive encrypted, vendor không cho đọc hoặc regex bỏ sót.

### Không để source tự cấp authority

Nếu client gửi `classification=PUBLIC` hoặc event header `is_internal=true`, đó chỉ là **untrusted claim** trừ khi được validate với trusted source/issuer. Một producer không được tự gắn PUBLIC để vượt export gate.

## 9. Quy tắc inheritance, precedence và xung đột

Classification matrix phải nêu rõ cách xử lý khi nhiều nhãn cùng tồn tại:

| Trường hợp | Cách xử lý an toàn |
| --- | --- |
| Table INTERNAL, field `delivery_phone` RESTRICTED. | Field-specific restriction thắng; không hạ theo table. |
| File chứa nội dung PUBLIC và một appendix Restricted. | Bảo vệ bundle theo mức cần thiết, có thể tách/tẩy phần nhạy cảm. |
| Source label PRIVATE, scanner thấy live secret. | Không auto-declassify; review evidence/provenance. |
| Legacy tag `KEEP` và field Restricted. | `KEEP` liên quan retention/hold, không thể so ordinal với sensitivity. |
| User đổi Restricted→Public trong UI. | Yêu cầu authority/declassification review, không tự permit. |
| Hai policy rules approved nhưng cùng scope khác outcome. | `CONFLICT_REVIEW`; không chọn first-match. |
| Unknown category trong nested JSON. | Restrict/queue review, không mặc định Public. |
| Input copy old snapshot có label v1. | Diễn giải historical provenance, áp **current restrictions** trước serve. |

Nếu taxonomy định nghĩa thứ tự `PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED`, có thể dùng **floor theo mức cao hơn** cho bundle, nhưng đây **không phải phép suy category/purpose/retention** và không áp cho các obligation không so được.

## 10. Đối chiếu matrix với purpose-to-field necessity

Một field có classification đúng **vẫn có thể không được thu thập hoặc chia sẻ** nếu không cần cho mục đích.

| Purpose | Field cần thiết | Field thường không cần | Production acceptance |
| --- | --- | --- | --- |
| `SHIPMENT_FULFILLMENT` | `order_ref`, address/phone của shipment active, status. | Support notes, auth tokens, whole customer history. | Task-scoped raw contact only, no unrelated fields. |
| `MONTHLY_SALES_REPORTING` | `amount_minor`, `currency`, `reporting_period`. | Raw phone/address/notes. | Warehouse API/export uses approved projection/aggregate. |
| `SUPPORT_CASE_HANDLING` | Case/order status, masked contact hint, selected notes. | Every tenant's raw customer profile. | Assigned case/tenant check, network response masked. |
| `REFUND_RECONCILIATION` | Payment transaction refs, amount, status. | Shipment phone outside specific investigation. | Finance purpose and record scope, separate retention. |
| `SECURITY_INVESTIGATION` | Event refs, timestamps, case-specific evidence. | Routine full request body. | Restricted JIT evidence, no raw SIEM ticket. |
| `DR_RECOVERY` | Backups needed to restore approved data/state. | Uncontrolled cloned datasets for analytics/CI. | Current IAM/ledger reconciliation before serving. |
| `REGRESSION_TEST` | Synthetic fixtures meeting schema and edge cases. | Live production customers/secrets. | Provenance verified, isolated exception for prod-derived data. |

**Matrix phân loại** xác định mức bảo vệ; **necessity decision** xác định field nào được dùng. Không suy “Finance service có quyền xem CONFIDENTIAL” là được nhận mọi Financial Record và Personal Contact. Quyền cần **purpose × field × row/tenant × action × recipient × time**.

## 11. Mapping nhãn sang nghĩa vụ bảo vệ

Để kiểm được production, matrix cần link tới **obligation IDs**, không chỉ tô màu ô nhãn.

| Nhãn/category/ngữ cảnh | Obligation tham khảo | Điểm áp dụng và kiểm |
| --- | --- | --- |
| `PERSONAL_CONTACT / RESTRICTED` | `MASK_FOR_SUPPORT`, `ASSIGNED_SHIPPING_RAW_ONLY`. | API DTO/serializer, ABAC/tenant/field tests. |
| `CREDENTIAL` | `NO_ROUTINE_LOGGING`, `NO_BULK_EXPORT`, limited keys. | Log/CI checks, KMS deny tests. |
| `FINANCIAL_RECORD` | Scoped finance read, approved retention schedule. | DB/views + record-type retention/hold checks. |
| `SUPPORT_FREE_TEXT` | Restricted content parser, attachment handling. | UI/API/file/AI prompt access, DLP coverage. |
| `PUBLIC_PRODUCT_CONTENT` | Publication approval and integrity. | Actual anonymous endpoint and hidden draft exclusion. |
| `SECURITY_EVIDENCE` | Restricted audit access, evidence integrity. | Audit vault/JIT/retention, no copied raw into tickets. |
| `DERIVED_EMBEDDING` | Preserve lineage, tenant/purpose and deletion obligations. | Vector search/RAG auth and stale index tests. |
| `MIXED_DOCUMENT` | Highest applicable handling floor plus split/redaction. | Content-aware document output/recipient checks. |

Không giả định **encryption tự thay minimization**: một ciphertext copy vẫn cần purpose, owner, keys/recipient, TTL/hold và deletion path. Cũng không dùng level RESTRICTED để tự động đặt “giữ mãi”.

## 12. Kiến trúc chứng minh classification matrix đã đi vào data plane

```mermaid
flowchart TD
    CAT["Inventory + field/record/copy catalog"] --> MATRIX[("Versioned classification matrix")]
    TAX["Approved taxonomy and trusted provenance"] --> MATRIX
    OWN["Data owner / steward / approval registry"] --> MATRIX
    MATRIX --> DEC["Purpose, recipient and control decision"]
    PUR["Approved purpose-to-field decisions"] --> DEC
    RET["Retention, hold and current deletion ledger"] --> DEC
    DEC --> PEP["Policy enforcement at source and egress"]
    PEP --> API["HTTP/UI projection and masking"]
    PEP --> DB["DB grants, RLS and column views"]
    PEP --> EVT["Kafka/events/DLQ and consumers"]
    PEP --> EX["Exports and SaaS recipients"]
    PEP --> LOG["Telemetry / audit / CI"]
    PEP --> COP[("Cache/search/warehouse/backup/AI")]
    API --> TEST["Synthetic effective access and bytes tests"]
    DB --> TEST
    EVT --> TEST
    EX --> TEST
    LOG --> TEST
    COP --> TEST
    TEST --> GATE{"Release gate: scope and risk acceptable?"}
    GATE -- "PASS" --> SHIP["Controlled release + monitoring"]
    GATE -- "FAIL/UNKNOWN high-risk" --> FIX["Restrict / fix / independently review"]
    FIX --> MATRIX
```

**Lỗi thiết kế thường gặp:** Build thông qua vì `classification-matrix.yml` có mặt trong repo, nhưng producer vẫn serialize full entity qua endpoint/event; data plane không dùng mapping mới. Gate phải đo **policy intent → PEP deployment → effective access/output** với metadata và tests đủ scope.

## 13. Classification matrix mẫu cho nền tảng thương mại điện tử

Bảng sau dùng dữ liệu/schema **giả định**, nhưng thể hiện cách một checklist production cần liên kết field, category, level, purpose và nghĩa vụ. Các refs là **metadata**, không phải raw customer records.

| Asset/field | Category | Level | Purpose/consumer | Handling và lifecycle evidence |
| --- | --- | --- | --- | --- |
| `products.published_description` | PRODUCT_CONTENT. | PUBLIC sau publication approval. | Web/catalog view. | Không lộ unpublished drafts; version/publish proof. |
| `orders.order_ref` | LINKABLE_IDENTIFIER. | CONFIDENTIAL theo domain policy giả định. | Fulfillment, Support, Finance scoped. | Tenant isolation, event ref, retention by record type. |
| `orders.amount_minor`, `currency` | FINANCIAL_RECORD. | CONFIDENTIAL. | Revenue report/refund. | Approved finance projection, avoid raw profile. |
| `orders.delivery_phone` | PERSONAL_CONTACT. | RESTRICTED. | Assigned shipping only for raw. | Support masked, Finance denied, purpose expiry and deletion ledger. |
| `orders.delivery_address` | PERSONAL_CONTACT. | RESTRICTED. | Fulfillment/carrier. | Row/task/recipient scope, no broad export. |
| `orders.invoice_ref` | FINANCIAL_RECORD. | CONFIDENTIAL. | Billing/records. | Distinct retention and hold authority from contact. |
| `orders.support_note` | SUPPORT_FREE_TEXT, maybe CONTACT/CREDENTIAL. | RESTRICTED candidate. | Assigned support case. | Content scan/attachments, high-risk review, no BI. |
| `payments.transaction_ref` | FINANCIAL_TRANSACTION. | CONFIDENTIAL/RESTRICTED by actual impact. | Refund/reconciliation. | Ref-only where possible, restricted consumer. |
| `auth.debug_token` | CREDENTIAL. | RESTRICTED. | No routine business purpose. | Reject logging/export, secret/incident response. |
| `order_revenue_event.amount_minor` | FINANCIAL_RECORD. | CONFIDENTIAL. | Finance warehouse. | Exact event contract fields, no contact. |
| `support_masked_contact_hint` | DERIVED_LINKABLE. | At least handling appropriate to source/use. | Assigned Support view. | Raw source remains RESTRICTED; no reverse inference assumptions. |
| `sales_monthly_aggregate` | BUSINESS_REPORT. | Based on effective re-identification/linkability. | Finance analytics. | Verify aggregation & small-cell leakage risk. |
| `ticket_document_*.pdf` | MIXED_DOCUMENT. | Restricted floor pending content scan. | Support case. | PDF/Office/OCR/metadata coverage, attachments/versions. |
| `support_embedding_index` | DERIVED_FEATURE/LINKABLE. | Reviewed against source sensitivity. | Scoped semantic search. | Tenant ACL, RAG filters, deletion propagation. |
| `http_access_log` | SECURITY_TELEMETRY/LINKABLE. | Depends on fields and source. | Observability/SOC. | No routine raw body/token, bounded retention/ACL. |
| `orders_backup_region_b` | BACKUP_COPY of multiple categories. | Protect for highest relevant bundle. | DR recovery. | KMS/region grants, current restrictions before serve. |
| `ci_test_customer_fixture` | SYNTHETIC_TEST if verified provenance. | Based on test content. | Regression test. | Provenance attestation; prod-derived exceptions separate. |
| `saas_helpdesk_export` | SUPPORT_FREE_TEXT/PERSONAL_CONTACT. | RESTRICTED. | Approved vendor processing. | DPA/subprocessors/recipient, retention, offline copy residuals. |

**Lưu ý:** Mức nhạy cảm của derived aggregate hoặc pseudonymous value **không thể suy ra chỉ từ tên**. Data owner phải xét khả năng liên kết/tái nhận diện và threat model; nếu thật sự ẩn danh theo tiêu chí áp dụng thì quyết định đó cần chứng cứ độc lập.

### Cột không hiển thị trong bảng đọc nhanh

Trong hệ thống thật mỗi hàng còn cần `owner_assignment_ref`, `schema_version_ref`, `policy_version_ref`, `evidence_ref`, `approved_at`, `retention_policy_ref`, `copy_lineage_ref`, `coverage_state`, `last_verified_at`. Một trang báo cáo 5 cột nên có **drill-down** tới registry đầy đủ; không mất khả năng truy vết để làm dashboard đẹp.

## 14. Evidence của một hàng: từ label candidate đến approved decision

Một **classification decision record** nên nói rõ:

1. **What:** `asset_ref`, `field_path`, schema/record type, version và source.
2. **Category:** một hoặc nhiều categories, confidence/source when derived.
3. **Impact/classification:** approved sensitivity và protection floor.
4. **Why:** căn cứ đánh giá, business context, threat/impact và linked policy.
5. **Who:** accountable active data owner, steward, reviewer độc lập khi cần.
6. **For what:** approved purpose/processing activity refs nhưng không trộn decision authority.
7. **Where to apply:** PEP/control obligation IDs, API/view/event/export/backup dependencies.
8. **When:** effective interval, next review và change triggers.
9. **How tested:** test/evidence refs, source/recipient/tenant scopes, outcome.
10. **Residuals:** copies hoặc field paths chưa quan sát/không có parser, owner và risk.

### JSON metadata minh họa

```json
{
  "classification_decision_ref": "class_decision_demo_004",
  "policy_ref": "commerce_classification_policy_v8",
  "asset_ref": "commerce_orders",
  "field_path": "orders.delivery_phone",
  "schema_version_ref": "orders_schema_v23",
  "source_system_ref": "order_service",
  "taxonomy_version_ref": "sensitivity_taxonomy_v5",
  "data_category_refs": ["PERSONAL_CONTACT"],
  "sensitivity_ref": "RESTRICTED",
  "provenance_ref": "approved_source_schema_metadata",
  "owner_assignment_ref": "logistics_data_owner_assignment_v4",
  "steward_ref": "commerce_data_steward",
  "approval_ref": "independent_review_demo_032",
  "purpose_policy_refs": ["SHIPMENT_FULFILLMENT"],
  "control_obligation_refs": [
    "ASSIGNED_SHIPPING_RAW_ONLY",
    "MASK_FOR_SUPPORT",
    "NO_RAW_ANALYTICS",
    "METADATA_ONLY_AUDIT"
  ],
  "retention_policy_ref": "shipping_contact_retention_v3",
  "restriction_ledger_ref": "current_record_restrictions",
  "copy_lineage_ref": "orders_contact_copy_graph_v9",
  "effective_window_ref": "approved_classification_window_v8",
  "coverage_state": "VERIFIED_IN_DECLARED_SCOPE",
  "test_evidence_refs": [
    "http_field_projection_test_demo",
    "finance_denial_test_demo",
    "restore_anti_resurrection_test_demo"
  ],
  "unknown_copy_refs": [
    "vendor_historical_archive_pending_review"
  ],
  "contains_raw_customer_values": false
}
```

Nếu `coverage_state=VERIFIED_IN_DECLARED_SCOPE` nhưng vẫn có `unknown_copy_refs`, chỉ được nói **đã verified trong các hệ/PEP đã thử**, không được gọi **globally classified and fully compliant**. Approval record cũng không đồng nghĩa mọi PEP đang ở đúng version production.

## 15. YAML classification matrix có version và rõ default behavior

Ví dụ **policy manifest trung gian** để GitOps/CI/classification service hiểu được; các decision codes và refs cần mapping thật tới PEP. Không nên sao chép trực tiếp để dùng như bản production được phê duyệt.

```yaml
classification_matrix:
  matrix_ref: commerce_classification_matrix_v8
  matrix_version: 8
  state: APPROVED
  taxonomy_ref: enterprise_sensitivity_taxonomy_v5
  policy_owner_ref: enterprise_data_governance
  service_ref: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  effective_window_ref: matrix_v8_approved_window

  trusted_sources:
    asset_catalog_ref: commerce_asset_registry
    owner_registry_ref: active_accountable_assignments
    purpose_registry_ref: approved_processing_purposes
    retention_and_hold_ref: records_authority_registry
    deletion_ledger_ref: current_record_restrictions
    recipient_contract_ref: approved_recipient_scopes
    lineage_registry_ref: source_to_copy_inventory

  defaults:
    unknown_sensitive_field: RESTRICT_AND_REVIEW
    missing_owner_or_approval: REVIEW_AND_DENY_NEW_RAW_SHARE
    unknown_schema_version: BLOCK_NEW_EXPORT
    unsupported_document_parser: COVERAGE_UNKNOWN
    conflicting_labels: CONFLICT_REVIEW
    unapproved_declassification: DENY
    copy_not_in_inventory: REGISTER_GAP_AND_OWNER
    missing_current_deletion_ledger_on_restore: NO_SERVING

  rows:
    - asset_ref: commerce_orders
      schema_version_ref: orders_schema_v23
      field_path: orders.delivery_phone
      category_refs: [PERSONAL_CONTACT]
      sensitivity: RESTRICTED
      data_owner_assignment_ref: logistics_owner_assignment_v4
      approval_ref: steward_security_review_demo_17
      purpose_policy_refs: [SHIPMENT_FULFILLMENT]
      control_refs:
        - assigned_shipping_raw_only
        - support_masked_output_only
        - finance_raw_deny
        - metadata_only_audit
      retention_policy_ref: contact_retention_v3
      source_provenance_ref: approved_order_schema
      classification_effective_ref: decision_window_v4

    - asset_ref: commerce_orders
      schema_version_ref: orders_schema_v23
      field_path: orders.invoice_ref
      category_refs: [FINANCIAL_RECORD]
      sensitivity: CONFIDENTIAL
      data_owner_assignment_ref: finance_records_owner_v6
      approval_ref: invoice_classification_approved_v6
      purpose_policy_refs:
        - INVOICE_RECORD_KEEPING
        - REFUND_RECONCILIATION
      control_refs:
        - finance_scoped_read
        - restricted_external_share
      retention_policy_ref: invoice_records_retention_v6
      source_provenance_ref: approved_billing_schema
      classification_effective_ref: decision_window_v6

    - asset_ref: commerce_orders
      schema_version_ref: orders_schema_v23
      field_path: orders.support_note
      category_refs: [SUPPORT_FREE_TEXT]
      sensitivity: RESTRICTED_CANDIDATE
      data_owner_assignment_ref: support_owner_v3
      approval_ref: pending_content_coverage_review
      purpose_policy_refs: [SUPPORT_CASE_HANDLING]
      control_refs: [assigned_support_only, block_bulk_export]
      retention_policy_ref: support_case_retention_v2
      coverage_state: REVIEW_REQUIRED

  release_requirements:
    matrix_schema_validation: REQUIRED
    owner_and_approvals_current: REQUIRED
    purpose_to_field_alignment: REQUIRED
    actual_export_and_api_field_test: REQUIRED
    database_role_and_column_test: REQUIRED
    events_and_vendor_copy_inventory: REQUIRED
    current_deletion_restrictions_on_restore: REQUIRED
    no_raw_pii_in_audit_or_ci: REQUIRED
    unknown_high_risk_coverage: BLOCK_UNLESS_AUTHORIZED_EXCEPTION
```

**Quan trọng:** `RESTRICTED_CANDIDATE` là trạng thái review giả định, không phải level nằm trong taxonomy bốn mức. Nếu target taxonomy chỉ chấp nhận level chính thức, model dữ liệu phải tách `sensitivity=UNKNOWN` và `review_status=REVIEW_REQUIRED`, áp **protection floor riêng** cho đến khi duyệt. Đừng dùng chuỗi tự đặt làm level production mà không có validation.

### Ai được sửa YAML?

Engineering có thể propose, nhưng **data owner/steward + security/privacy/records reviewers** phải phê duyệt các trường thuộc mandate của họ, và trusted release workflow phải kiểm integrity/version. PR tự sửa `classification=PUBLIC`, tự sửa validator rồi tự publish không tạo independent control.

## 16. PostgreSQL metadata registry: schema và các ràng buộc cơ bản

SQL minh họa registry **metadata-only**, gồm versioned matrix, field decisions và copy states. Nó chưa thay RBAC/RLS/audit/event outbox/cryptographic integrity production.

```sql
CREATE TABLE classification_matrix_versions (
    matrix_version_ref TEXT PRIMARY KEY,
    matrix_family_ref TEXT NOT NULL,
    version_number BIGINT NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN ('DRAFT','APPROVED','SUPERSEDED','REVOKED')
    ),
    taxonomy_version_ref TEXT NOT NULL,
    owner_assignment_ref TEXT NOT NULL,
    approval_ref TEXT,
    effective_from TIMESTAMPTZ,
    effective_until TIMESTAMPTZ,
    CHECK (effective_until IS NULL
      OR effective_until > effective_from),
    UNIQUE (matrix_family_ref, version_number)
);

CREATE TABLE governed_assets (
    asset_ref TEXT NOT NULL,
    schema_version_ref TEXT NOT NULL,
    source_system_ref TEXT NOT NULL,
    inventory_state TEXT NOT NULL CHECK (
      inventory_state IN ('VERIFIED','PARTIAL','UNKNOWN')
    ),
    source_lineage_ref TEXT NOT NULL,
    PRIMARY KEY (asset_ref, schema_version_ref)
);

CREATE TABLE classification_field_decisions (
    decision_ref UUID PRIMARY KEY,
    asset_ref TEXT NOT NULL,
    schema_version_ref TEXT NOT NULL,
    field_path TEXT NOT NULL,
    record_scope_ref TEXT NOT NULL,
    category_refs JSONB NOT NULL,
    sensitivity_ref TEXT NOT NULL,
    matrix_version_ref TEXT NOT NULL REFERENCES
      classification_matrix_versions(matrix_version_ref),
    owner_assignment_ref TEXT NOT NULL,
    source_provenance_ref TEXT NOT NULL,
    approval_ref TEXT NOT NULL,
    necessity_decision_ref TEXT,
    control_obligation_refs JSONB NOT NULL,
    retention_policy_ref TEXT,
    decision_state TEXT NOT NULL CHECK (
      decision_state IN ('APPROVED','REVIEW_REQUIRED',
        'CONFLICT','UNKNOWN','REJECTED')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    FOREIGN KEY (asset_ref, schema_version_ref)
      REFERENCES governed_assets(asset_ref, schema_version_ref),
    UNIQUE (asset_ref, schema_version_ref, field_path,
      record_scope_ref, matrix_version_ref)
);

CREATE TABLE classified_data_copy_states (
    copy_state_ref UUID PRIMARY KEY,
    source_decision_ref UUID NOT NULL
      REFERENCES classification_field_decisions(decision_ref),
    target_copy_ref TEXT NOT NULL,
    target_copy_version_ref TEXT NOT NULL,
    target_pep_ref TEXT NOT NULL,
    recipient_scope_ref TEXT NOT NULL,
    classification_applied_ref TEXT,
    application_state TEXT NOT NULL CHECK (
      application_state IN ('PENDING','APPLIED','VERIFIED_IN_SCOPE',
        'PARTIAL','UNKNOWN','BLOCKED')
    ),
    effective_test_evidence_ref TEXT,
    observed_at TIMESTAMPTZ,
    UNIQUE (source_decision_ref, target_copy_ref,
      target_copy_version_ref, target_pep_ref)
);

CREATE INDEX classification_by_asset
  ON classification_field_decisions(
    asset_ref, schema_version_ref, decision_state
  );

CREATE INDEX classification_copy_gaps
  ON classified_data_copy_states(
    application_state, target_pep_ref
  );
```

### Registry không tự là bảo mật

- `approval_ref` phải resolve được **active authorized reviewer** và valid time, không chỉ text non-null.
- `record_scope_ref` có thể là tenant/type/time cohort; actual row-level enforcement không nằm trong SQL metadata này.
- Unique constraint không chặn **hai decisions khác scope nhưng conflict**; cần policy evaluator và temporal constraints.
- `category_refs JSONB` và `control_obligation_refs` cần schema validation, canonical enums/registry.
- Không lưu raw PII vào `field_path` hoặc asset refs; user-supplied filenames có thể chứa PII.
- `classified_data_copy_states` chỉ bao gồm **copies đã biết**; phải có inventory/coverage denominator riêng.
- **Matrix approval** không chứng minh `PEP deployment` hoặc final bytes; cần test/evidence table/links.
- Immutable approval history, least-privilege update, SoD, index cardinality và retention của registry phải thiết kế thêm.

## 17. SQL truy vấn gap: field chưa có classification approved

### 17.1. Fields thuộc schema nhưng chưa có quyết định approved cho version

Một hệ thống cần registry schema paths độc lập; bảng quyết định alone không thể đếm **những trường chưa từng nhập catalog**. Bổ sung bảng metadata sau:

```sql
CREATE TABLE declared_schema_fields (
    asset_ref TEXT NOT NULL,
    schema_version_ref TEXT NOT NULL,
    field_path TEXT NOT NULL,
    field_kind TEXT NOT NULL,
    is_sensitive_candidate BOOLEAN NOT NULL DEFAULT TRUE,
    discovery_ref TEXT NOT NULL,
    PRIMARY KEY (asset_ref, schema_version_ref, field_path),
    FOREIGN KEY (asset_ref, schema_version_ref)
      REFERENCES governed_assets(asset_ref, schema_version_ref)
);

SELECT
    f.asset_ref,
    f.schema_version_ref,
    f.field_path,
    f.field_kind,
    f.discovery_ref
FROM declared_schema_fields AS f
LEFT JOIN classification_field_decisions AS d
  ON d.asset_ref = f.asset_ref
 AND d.schema_version_ref = f.schema_version_ref
 AND d.field_path = f.field_path
 AND d.matrix_version_ref = :approved_matrix_version_ref
 AND d.decision_state = 'APPROVED'
WHERE d.decision_ref IS NULL
ORDER BY f.asset_ref, f.schema_version_ref, f.field_path;
```

**Diễn giải đúng:** Những field được inventory **chưa có approved decision match trong registry**. Query không chứng minh chúng chứa PII, đã được chia sẻ hay rằng mọi schema paths đã khám phá. Với record-specific decisions, cần bổ sung scope logic để tránh đánh dấu false missing.

### 17.2. Những decisions chưa approved

```sql
SELECT
    d.decision_ref,
    d.asset_ref,
    d.field_path,
    d.sensitivity_ref,
    d.decision_state,
    d.owner_assignment_ref,
    d.matrix_version_ref
FROM classification_field_decisions AS d
WHERE d.matrix_version_ref = :approved_matrix_version_ref
  AND d.decision_state <> 'APPROVED'
ORDER BY d.asset_ref, d.field_path;
```

Query này trả những **decision candidates** cần review, không có nghĩa source không được xử lý theo mọi policy cũ; release gate phải kiểm exact affected routes và existing valid protections.

### 17.3. Target copies chưa verified trong scope

```sql
SELECT
    d.asset_ref,
    d.field_path,
    c.target_copy_ref,
    c.target_copy_version_ref,
    c.target_pep_ref,
    c.recipient_scope_ref,
    c.application_state,
    c.classification_applied_ref
FROM classification_field_decisions AS d
JOIN classified_data_copy_states AS c
  ON c.source_decision_ref = d.decision_ref
WHERE d.matrix_version_ref = :approved_matrix_version_ref
  AND c.application_state <> 'VERIFIED_IN_SCOPE'
ORDER BY d.asset_ref, c.target_copy_ref;
```

**Cảnh báo:** Nếu không có row nào ở `classified_data_copy_states`, INNER JOIN có thể trả 0 hàng dù copies chưa inventoried. Do đó release gate cần data-flow/copy registry làm **population** và dùng outer join khi tính coverage.

## 18. Bài toán coverage thực tế: không dùng một truy vấn để kết luận 100%

Giả sử matrix có 150 field decisions, tất cả `APPROVED`, nhưng:

- 10 declared fields chưa nằm trong matrix v8.
- 4 Kafka message schemas có new nested fields.
- 1 CI artifact store chứa file ZIP không scan được.
- 2 vendor subprocessors không có API enumerate copies.
- DR region B đang dùng policy v6 do deployment lag.
- Tất cả kiểm thử chạy với admin account, chưa có unauthorized persona tests.

Báo cáo **“150/150 approved = 100% compliant”** là sai mẫu số. Báo cáo nên tách **approved decisions / eligible declared fields**, **observable flows / discovered flows**, **PEP tests passed / required PEP tests**, **known copy targets reconciled / eligible target inventory**, **unknown/unobservable paths**.

### Phân loại trạng thái acceptance

| State | Ý nghĩa |
| --- | --- |
| `DOCUMENTED` | Bảng/schema tồn tại, chưa đủ signoff. |
| `OWNER_APPROVED` | Có đúng authority + decision version. |
| `CONTROL_APPLIED` | Config/PEP đã deploy trong scope. |
| `VERIFIED_IN_SCOPE` | Effective tests/evidence đạt trong scope. |
| `REVIEW_REQUIRED` | Thiếu authority/category/conflict. |
| `PARTIAL` | Có target/test/coverage chưa đạt. |
| `UNKNOWN` | Không quan sát/không hỗ trợ parser hoặc nguồn thiếu. |
| `BLOCKED_RELEASE` | Không đáp ứng hard gate và chưa có ngoại lệ hợp lệ. |
| `EXCEPTION_ACCEPTED` | Risk exception hợp lệ trong scope/time, **không bằng verified**. |

Hệ thống có thể có **matrix được approve** và **release không được phép** vì dữ liệu đã phát tới raw analytics/vender, API path chưa enforce. Tách các trạng thái giúp tránh chính sách trên giấy.

## 19. Spring Boot pseudocode: bắt buộc matrix ở policy decision boundary

Đây là pseudocode **không compile-ready**, tập trung cách một service tham chiếu **approved classification decision và current policy**, thay vì tin field `label` từ request.

```java
ResponseEntity<?> getMonthlyRevenue(
        VerifiedWorkloadIdentity caller,
        MonthlyReportRequest request) {

    // Trusted business context, not an arbitrary purpose HTTP header.
    ApprovedPurpose purpose = purposeRegistry.findApproved(
        "MONTHLY_SALES_REPORTING", caller.workloadRef()
    );
    ApprovedDataContract contract = contracts.loadApproved(
        "monthly_sales_report_v5"
    );
    TrustedAssetVersion asset = catalog.findExact(
        "commerce_orders", "orders_schema_v23"
    );

    if (purpose == null || contract == null || asset == null) {
        return ResponseEntity.status(403).build();
    }
    if (!caller.hasApprovedScope(purpose, contract)
            || !tenantPolicy.authorized(
                caller, request.verifiedTenantScopeRef())
            || !recipientPolicy.matches(
                caller, contract.recipientScopeRef())) {
        return ResponseEntity.status(403).build();
    }

    ApprovedClassificationMatrix matrix =
        classificationRegistry.loadEffectiveApproved(
            "commerce_classification_matrix_v8"
        );

    if (matrix == null
            || !matrix.hasApprovedOwnerAndSchema(asset)
            || !matrix.allOutputFieldsCovered(
                asset, contract.outputFieldPaths())
            || !matrix.obligationsCompatibleWith(contract)
            || !policyDeployment.activeVersionMatches(matrix)) {
        audit.recordMetadataOnly("MATRIX_POLICY_NOT_READY",
            contract.reference(), request.opaqueRequestRef());
        return ResponseEntity.status(409).build();
    }

    // SQL projection must select only the allowed fields/rows.
    List<RevenueRow> rows =
        revenueRepository.queryApprovedPeriodAndTenant(
            request.approvedReportingPeriodRef(),
            request.verifiedTenantScopeRef()
        );

    CurrentRestrictions restrictions =
        restrictionsLedger.loadCurrentFor(
            asset.reference(), request.verifiedTenantScopeRef()
        );

    if (restrictions == null) {
        return ResponseEntity.status(409).build();
    }

    // Do not emit response chunks before schema/restriction checks pass.
    ApprovedRevenueReport output =
        strictSerializer.serializeApprovedProjection(rows, contract);

    if (!outputContractGate.exactlyMatches(output, contract)
            || !restrictionGate.compliant(
                output, contract, restrictions)) {
        audit.recordMetadataOnly("FIELD_OR_RESTRICTION_BLOCK",
            contract.reference(), request.opaqueRequestRef());
        return ResponseEntity.status(409).build();
    }

    audit.recordMetadataOnly("REPORT_DELIVERED_IN_SCOPE",
        contract.reference(), request.opaqueRequestRef());

    return ResponseEntity.ok(output);
}
```

### Các điểm cần hardening trước khi dùng thật

- `VerifiedWorkloadIdentity` phải đến từ **authenticated/trusted context**, không chỉ field caller tự gửi.
- Các quyết định category/classification/owner/purpose/contract cần có **version/effective time và integrity**, không dựa cột text tự sửa.
- `policyDeployment.activeVersionMatches` kiểm **actual deployment**, không chỉ file YAML đã merge.
- Kiểm **row/tenant/recipient** không được bỏ qua khi field names đúng.
- Đọc ledger/current restrictions và serialize phải xét **concurrent updates/races**; cần consistency/version fencing, tránh trả dữ liệu đã bị restrict giữa lúc tạo response.
- `exactlyMatches` nên bao phủ **nested fields, aliases và alternate serializers/error paths**; không chỉ so Java DTO annotations.
- Nếu streaming response bắt đầu phát raw bytes trước authorization hoàn thành, “deny sau” là quá muộn.
- Không log `rows` hoặc `request` nguyên object khi denied.
- Approved matrix không làm cho data use tự hợp lệ; still enforce **necessity, retention, IAM, contract/legal obligations**.
- Unavailable classification registry có thể có fallback **được phê duyệt theo action**, nhưng tuyệt đối không default cho **new raw export** khi chưa có authority.

### DTO projection tách theo use case

```java
record RevenueRow(
    String orderRef,
    long amountMinor,
    String currency,
    String reportingPeriod
) {}

record ShippingContactView(
    String orderRef,
    String deliveryPhone,
    String deliveryAddress,
    String shipmentStatus
) {}

record SupportMaskedView(
    String caseRef,
    String orderRef,
    String shipmentStatus,
    String maskedContactHint
) {}
```

Đừng reuse `OrderEntity` ở mọi endpoint chỉ vì data matrix đã khai `delivery_phone=RESTRICTED`. Nếu API vẫn trả phone trong response JSON và client tự mask ở UI, **control đã thất bại** ngay cả khi metadata chuẩn.

## 20. Database access: RLS, views, column grants và current matrix version

**Classification label không tự cấm SQL**. Data plane cần kết hợp các lớp phù hợp:

- **RLS/tenant policy** để giới hạn rows của từng tenant/actor.
- **Column grants hoặc approved views** để không cho Finance xem phone và Support xem raw ngoài case.
- **Service identity + ABAC/purpose scope** để ràng quyền theo tác vụ.
- **Bounded queries** thay `SELECT *` khi chỉ cần revenue aggregate.
- **Separate data stores/projections** khi có khác biệt sensitivity và retention đáng kể.
- **KMS keys and decrypt scope** cho dữ liệu Restricted; encryption không giảm quyền được duyệt.
- **Read replica and analytics grants** khác primary; không coi production DB role tests đại diện mọi nơi.
- **Schema change tests** phát hiện field mới vào `VIEW *`, ORM mapping, stored procedure hoặc materialized view.

### SQL ví dụ view chỉ dữ liệu cần cho báo cáo

```sql
CREATE VIEW finance_revenue_projection AS
SELECT
    tenant_ref,
    order_ref,
    amount_minor,
    currency,
    reporting_period
FROM orders;

-- Pseudocode for actual GRANT design:
-- REVOKE broad table permissions from finance_reporting_role.
-- GRANT scoped read to approved projection only.
-- Test role-level/tenant-level access as a non-admin actor.
```

**Cảnh báo:** View trên chưa tự lọc tenant hay period; security còn phụ thuộc underlying RLS, grants và trusted session identity. Không coi ví dụ này là production-complete hoặc tự cấp GRANT nếu chưa kiểm privilege inheritance. `tenant_ref` có thể là metadata linkable, không nên xuất ra ngoài nếu consumer không cần.

### Negative test tối thiểu

Trên synthetic tenant A/B, Finance role phải:

- Đọc được `amount_minor` trong approved scope.
- Không lấy được `delivery_phone` qua table, view khác, report endpoint hoặc export.
- Không đọc records tenant B.
- Không dùng inherited role/SQL function để vượt column rules.
- Không decrypt Restricted backup hoặc query search index chứa phone.
- Có audit metadata-only với actual role, policy/contract version.

## 21. Event brokers và CDC: kiểm matrix ở producer lẫn consumer

Các hệ event-driven thường lộ vấn đề khi **full entity** được serialize vào topic có consumer không cần raw.

### Payload anti-pattern

```json
{
  "event_kind": "OrderUpdated",
  "event_ref": "event_demo_033",
  "order_ref": "order_demo_009",
  "amount_minor": 145000,
  "currency": "VND",
  "delivery_phone": "synthetic-phone-marker",
  "delivery_address": "synthetic-address-marker",
  "customer_note": "synthetic-note-marker"
}
```

### Payload giảm dữ liệu cho Finance

```json
{
  "event_kind": "RevenueRecorded",
  "event_version": 3,
  "event_ref": "event_demo_033",
  "order_ref": "order_demo_009",
  "amount_minor": 145000,
  "currency": "VND",
  "reporting_period": "demo-period",
  "source_contract_ref": "revenue_event_contract_v3"
}
```

**Test matrix cần xác minh cả producer, broker, consumer, retry/DLQ và replay**:

- Source schema version của every emitted field đã có approved classification decision?
- Consumer có approved purpose/recipient contract và chỉ nhận required fields?
- Thêm field `customer_note` nested làm schema gate fail hay im lặng phát thêm?
- Dead-letter và retries có TTL/access/kho riêng không; old payload có label cũ?
- Old event v10 sau deletion v11 có bị reject nhờ current ledger/version?
- Topic replication cross-region có region/tenant contract và key/ACL scope?
- Trace/error logs có vô tình ghi full message body?
- External connector/SaaS nhận payload đã được projection **trước khi egress** chưa?

Nhãn sensitivity đúng không thay thế **payload minimization**: việc gửi raw phone đến BI rồi gắn label Restricted ở warehouse vẫn tạo một bản sao không cần thiết.

## 22. Export, object storage và bản sao ngoài phạm vi tổ chức

Classification matrix phải gắn với **recipient-specific output obligations** và data-copy inventory.

| Kênh | Điều phải kiểm trước production | Cách xác minh |
| --- | --- | --- |
| **CSV/XLSX/PDF** | Fields/rows/hidden sheets/metadata/attachments theo contract. | Scan **final artifact bytes** với parser coverage. |
| **S3-like object export** | ACL/public block, exact object version, key, retention. | Actual anonymous/cross-account/recipient tests. |
| **Signed URL** | Audience/purpose, TTL, object category, audit. | Link access state; theo dõi file đã download riêng. |
| **Email/chat/share link** | Không paste full report chứa raw records. | DLP egress/preview/link verification. |
| **Third-party API** | Approved recipient, schema/field allowlist, version, contract. | Test actual transmitted payload, no extra fields. |
| **Analytics SaaS** | Aggregate/filtered data đúng purpose; vendor storage/log. | Export manifests + downstream owner/evidence. |
| **Support ticket escalation** | PII/secret trong screenshot/HAR/attachments. | Redaction at source, restricted evidence ref. |
| **Cross-region DR** | Residency/approved region, KMS and access restrictions. | Copy and restore policy tests. |

**Không coi `link expired` là `recipient copy deleted`**: external party có thể đã download file. Một certificate vendor cũng phải ghi **scope, exclusions, backups/subprocessors**. Nếu không thể kiểm trực tiếp, status là contractual evidence/UNKNOWN với owner, không “verified globally”.

## 23. Logs, telemetry, audits và DLP cũng cần classification matrix

Một luồng dữ liệu có thể không chứa raw PII trong DB/business API nhưng lại ghi cả request vào logs.

| Nguồn | Lỗi thường thấy | Kiểm soát và evidence |
| --- | --- | --- |
| API exception | `logger.error("request={}", request)`. | Error code/ref, no raw body; canary test. |
| ORM/SQL logs | Log bind values, whole entity, query rows. | Disabled/restricted masking, synthetic probes. |
| Traces/APM | Email/subject ID làm span attributes. | Opaque scoped IDs, no high-cardinality PII. |
| Metrics | Customer phone làm metric label. | Only low-cardinality category/decision counters. |
| DLP finding | Đính full matched phone/token vào incident ticket. | Count/category/opaque evidence ref, restricted vault. |
| CI/JUnit | Assertion dump JSON with contact/token. | Synthetic test data + artifact allowlist. |
| HAR/screenshot | Auth header/cookie/PII preview. | Sanitization and restricted diagnostic workflow. |
| Security audit | Copy raw records để lưu “bằng chứng”. | Governance metadata, integrity/ACL/retention by evidence type. |

Security telemetry có **purpose và retention riêng**, không tự được giữ mọi raw request. Scanner/AI classifier có quyền đọc bounded data cũng cần owner/permission/retention; các tham chiếu `event_ref` vẫn có thể linkable.

### Event chứng minh control mà không đưa raw data vào audit

```json
{
  "event_kind": "CLASSIFICATION_POLICY_EVALUATED",
  "event_ref": "class_event_demo_061",
  "matrix_version_ref": "commerce_classification_matrix_v8",
  "asset_ref": "commerce_orders",
  "field_category_ref": "PERSONAL_CONTACT",
  "purpose_ref": "MONTHLY_SALES_REPORTING",
  "actor_ref": "finance_reporting_service_demo",
  "recipient_ref": "internal_warehouse_demo",
  "action": "EXPORT",
  "expected_decision": "DENY_RAW_CONTACT",
  "observed_result": "BLOCKED_BEFORE_DELIVERY",
  "pep_version_ref": "report_gateway_v12",
  "test_evidence_ref": "synthetic_export_test_demo",
  "raw_record_values_in_event": false
}
```

**Blocked attempt khác confirmed delivery.** Một policy evaluation event không thể tự chứng minh mọi đường khác đã bị chặn; production gate phải có tập PEP/route inventory và negative tests cho các đường chính.

## 24. Retention và legal hold: classification matrix là input, không phải lịch xóa

Độ nhạy cảm **không quyết định đơn lẻ thời hạn giữ**. Record-type retention và hold authority có thể áp khác nhau trong cùng một row:

| Field/record | Classification | Vòng đời có thể khác | Ai quyết định |
| --- | --- | --- | --- |
| `delivery_phone` | PERSONAL_CONTACT/RESTRICTED. | Theo approved fulfillment purpose và contact rule. | Logistics data owner + records/privacy authority. |
| `invoice_ref` | FINANCIAL_RECORD/CONFIDENTIAL. | Theo legal/contractual record-keeping obligation. | Finance/records authority. |
| `support_note` | SUPPORT_FREE_TEXT/RESTRICTED candidate. | Theo case lifecycle và incident/legal hold nếu có. | Support owner + records/legal review. |
| `security_event_ref` | SECURITY_EVIDENCE. | Theo incident purpose và evidence retention. | Security/records authority. |
| `backup_snapshot` | Bundle of categories. | Theo DR/immutability schedule + restore restrictions. | Source owners, DR custodian, records/hold reviewer. |

**Phản ví dụ:** Một script `DELETE FROM orders WHERE delivered=true` có thể xóa invoice cần giữ; còn việc “invoice phải giữ” không cấp quyền giữ `delivery_phone` raw mãi. Matrix phải **link per-field/per-record retention policies** và trigger, **không nhúng TTL tưởng tượng** từ nhãn.

### Legal hold khác quyền serve

Một legal/incident hold có thể yêu cầu **preserve evidence** nhưng không tự permit business reuse hoặc raw export. Khi có hold, cleanup phải kiểm scope/authority/currentness; khi hold hết hiệu lực, disposal lại theo records policy có thẩm quyền. Ownerless data không tự trở thành hold vô thời hạn.

## 25. Deletion, restriction và restore cũ: test không thể bỏ qua

Trong production, **xóa dữ liệu ở primary** chưa chắc xóa ở cache, search, warehouse, vendor, log, CI hoặc backup. Classification matrix phải nối tới **copy lineage** và **current deletion/restriction ledger**.

### Kịch bản chống resurrection

```text
D0: Backup has R.delivery_phone (source version v10).
D1: Approved restriction deletes contact field (ledger v11).
D2: Recovery job restores historical D0 into isolated target.
D3: Rebuild classification/PEP from current approved policies.
D4: Reconcile deletion/restriction ledger v11 before serving.
D5: Validate Finance raw deny, Support masked, Shipping task-bound.
D6: Late Kafka CDC UPSERT v10 cannot overwrite v11 deletion.
```

```mermaid
flowchart TD
    B[("Historical backup / snapshot D0")] --> ISO["Restore in isolated no-serving state"]
    M[("Current approved classification matrix")] --> RECON["Apply classification and field/tenant policies"]
    L[("Current deletion/hold/restriction ledger")] --> RECON
    ISO --> RECON
    RECON --> CHECK{"Current controls/versions and copies reconciled?"}
    CHECK -- "No/unknown" --> STOP["Quarantine; no raw serving"]
    CHECK -- "Yes" --> TEST["Synthetic negative access and resurrection tests"]
    TEST --> DEC{"Tests pass?"}
    DEC -- "No" --> STOP
    DEC -- "Yes" --> SERVE["Permit scoped recovery serving"]
```

**Không dùng policy/ledger từ cùng old snapshot D0 làm source duy nhất cho current authority**. Nếu current ledger unavailable, target non-serving/restricted theo approved recovery playbook; không default raw. Immutable backup có thể còn được giữ hợp lệ, nhưng **serving after restore** vẫn phải theo **current permissions/restrictions**. Xóa immutable chain không qua hold/DR dependency review cũng là sai.

## 26. Test/CI, synthetic fixtures và provenance trước release

Matrix có thể đúng trên production DB nhưng CI upload thêm raw data ngoài ý muốn.

**CI go/no-go cần:**

- New schema field diff → có category/approved decision hay chưa.
- Input DTO strict allowlist; unknown hidden fields không bị mass-assigned.
- Synthetic test data có provenance; `synthetic=true` tự khai không đủ nếu hashed production dump còn linkable.
- Test cases có fake secrets/phone markers để kiểm absence trên unauthorized outputs.
- Untrusted PR không có production DB/backup decrypt/export credentials.
- CI pipelines không upload wildcard `build/**` gồm HAR, screenshots, SQL dumps và raw logs.
- Publisher/validator quyền cao nằm ở trusted workflow, không cho PR sửa script thành `exit 0` để bypass.
- Docker/OCI layers, image build context, test volumes, cache và remote artifacts đều là copies.
- DLP/parser coverage cho ZIP/PDF/Office/binary: không đọc được thì UNKNOWN, không `clean`.
- Test artifact cleanup có exact target/version/retention/hold/current authority và verify.
- Release evidence là metadata-only, không chứa full customer rows.

### Release gate pseudo-YAML

```yaml
release_privacy_classification_gate:
  release_ref: commerce_api_release_demo_v17
  matrix_ref: commerce_classification_matrix_v8
  approved_schema_refs:
    - orders_schema_v23
    - revenue_event_contract_v3
  require:
    - all_eligible_sensitive_fields_have_approved_decisions
    - owner_acceptance_and_authority_verified
    - producer_and_export_field_contract_tests
    - unauthorized_role_tenant_recipient_tests
    - actual_pep_version_matches_matrix
    - classification_and_copy_coverage_report
    - retention_hold_deletion_restore_tests
    - telemetry_ci_artifact_no_raw_leakage
  hard_fail:
    - unapproved_new_sensitive_field
    - unauthorized_declassification
    - raw_credential_or_contact_delivered_to_unapproved_recipient
    - missing_current_deletion_ledger_on_restore
    - invalid_owner_approval_for_high_risk_export
  allow_exception_only_if:
    - independently_approved_scope
    - risk_owner_and_compensating_controls
    - expiration_and_retest_plan
```

Các key YAML ở đây là **khái niệm**, không tự chạy. Trusted CI cần **hành vi independent và signed/approved inputs**, quyền không bị PR không tin cậy kiểm soát.

## 27. SaaS, third-party, AI và derived data: coverage tới đâu?

Những nguồn hay bỏ sót khỏi matrix:

1. **Vendor support/ticket tool** chứa attachments, screenshots, OCR/extracted text.
2. **Marketing/analytics SDK** chứa device/user IDs, telemetry, session replay, raw events.
3. **AI prompts/tool traces** có raw PII/secret từ source documents.
4. **Vector index/embeddings** có khả năng linkable/inferable, không tự anonymous.
5. **Model outputs/evaluation/fine-tuning datasets** và retention/processor contexts.
6. **SaaS subprocessor logs/backups** khác product data chính.
7. **Offline CSV/PDF copies** đã tải trước lúc link revoke.
8. **Cross-region DR copies** với data residency/KMS/recipient restrictions.
9. **Legacy archives/unmanaged shares** có label khác taxonomy hiện tại.
10. **Copy từ production sang sandbox** phát sinh trong debugging/test/pilot.

### Tại sao phải phân loại derived assets?

Một embedding hoặc summary có thể không đọc được như bản gốc nhưng vẫn **tái nhận diện hoặc rò thông tin qua truy vấn/nearest neighbors, liên kết source/tenant**. Classification nên xét source sensitivity, transformation, attacks/utility và available evidence. **No-training** trong hợp đồng AI vendor khác với **no-retention/no-logging**: cần review riêng, không tự kết luận data đã biến mất.

### Evidence của bên ngoài

- **Direct readback** khi được phép: một target/copy/version đã kiểm trong scope.
- **Contractual attestation:** xác nhận theo contract scope/period/exclusions, không global per-byte.
- **Unobservable/unknown:** provider không enumerate, offline downloads, hidden processors; phải giữ owner, follow-up và risk.
- **Effective access test:** chứng minh một đường trái quyền bị deny, không tự chứng minh copies cũ bị delete.
- **Recipient data contract:** approved purpose/fields/region/retention cùng source owner signoff; contract signed chưa đủ nếu actual payload dư.

## 28. Release decision: phân biệt “đã có matrix” với “đủ an toàn để lên production”

Bảng quyết định mẫu:

| Điều kiện | Verdict | Vì sao |
| --- | --- | --- |
| File matrix tồn tại, thiếu owner/signoff. | **FAIL/REVIEW**. | Không có authority, version/effective evidence. |
| Fields classified nhưng API trả raw phone cho Finance. | **BLOCK**. | Data-plane violation, metadata không cứu được. |
| Matrix v8 approved, PEP production v6. | **PARTIAL/BLOCK** theo affected risk. | Deployment drift; cần retest. |
| 1 parser không đọc encrypted ZIP chứa dữ liệu nhạy cảm. | **UNKNOWN**, thường **BLOCK** nếu high-risk egress. | Không đủ bằng chứng “clean”. |
| Low-risk non-sensitive metadata thiếu review nhưng đã cô lập. | **REVIEW/EXCEPTION** theo policy. | Không tự đồng nghĩa PASS; có owner/time/control. |
| Current deletion ledger missing trong DR restore. | **BLOCK SERVING**. | Nguy cơ hồi sinh dữ liệu đã bị restrict. |
| All in-scope classifications approved, PEP tests pass, known copies reconciled; vendor archive unobservable. | **SCOPE-LIMITED ACCEPTANCE** nếu authority cho phép và residual được quản trị. | Không gọi globally verified. |
| Unknown new sensitive field được gửi external recipient. | **BLOCK**. | Không có approval/handling contract; suspected exposure review. |
| Tests pass nhưng release workflow tự sửa validator được. | **FAIL TRUST BOUNDARY**. | Green tests không independent. |
| Owner còn active nhưng purpose chưa approved. | **FAIL new processing**. | Ownership không thay necessity. |

**Go/no-go không nhất thiết có một ngưỡng số phần trăm chung**. Điều kiện blocking theo category/recipient/action/impact phải do policy/risk authority phê duyệt; 99.9% coverage vẫn có thể fail vì 0.1% chứa live credentials public. Ngược lại một UNKNOWN copy không có quyền serve có thể được nhận như residual có owner/time/compensating controls theo decision hợp lệ, nhưng **không được đổi UNKNOWN thành PASS**.

## 29. Go-live theo pha: shadow, canary, rollout và rollback

Khi triển khai classification matrix lần đầu hoặc nâng taxonomy v7→v8, không nên **đổi toàn bộ quyết định tại một thời điểm** nếu APIs/consumers vẫn đang dùng nhãn cũ.

### Pha 0 — Chuẩn bị trước khi triển khai

- Phê duyệt **taxonomy semantics, field category matrix, source owners và purpose-to-field mappings**.
- Xác định release scope: services, assets, schemas, tenants, regions, PEPs, recipients, backup/restore paths.
- Baseline current IAM/DB grants, data-plane output contracts, DLP/retention outcomes và coverage.
- Chọn hard blockers (raw credential external, unapproved downgrade, missing ledger on restore...) có authority.
- Thiết kế stop conditions, rollback rules, continuity/degraded behavior và trách nhiệm owner.
- Tạo synthetic role/tenant/copy fixtures để test không đụng raw customer data.

### Pha 1 — Shadow evaluation

- Chạy mapping/classification policy mới **để so quyết định**, chưa tự mở quyền mới.
- Đo new fields/unknown/collisions, hard deny obligations và tác động tới producer/consumers.
- Không xuất full source rows vào dashboard khi có label conflict; dùng opaque refs.
- Nếu case sensitive downgraded, yêu cầu independent decision/approval.
- Nếu scanner/parser không bao phủ source nào, tăng visibility/triage thay vì fake clean.

### Pha 2 — Canary áp PEP có giới hạn

- Triển khai với một subset hợp lệ theo tenant/asset/route, không bỏ current restrictions.
- Test wrong persona, raw vs masked, access to another tenant, export bytes và retention.
- Test monitoring, DLP, signed links, Kafka retries và stale caches.
- Kiểm actual matrix version/PEP version và owner approval routing.
- Stop rollout nếu unauthorized delivery hoặc deletion resurrection; preserve evidence đúng scope.

### Pha 3 — Controlled rollout

- Tăng cohorts theo risk/coverage và readiness của downstream consumers.
- Đối chiếu per-target copies (warehouse/search/cache/vendor/DR), lag và state.
- Theo dõi non-observable regions, alerts với owner và retry limits.
- Không gắn `verified=true` ngay khi job ACK nhận mapping; test behavior cần hoàn thành.
- Maintain rollback/incident communication and residual risk log.

### Pha 4 — Retire legacy semantics

- Chỉ bỏ nhãn/adapter cũ khi old topics, backups, schema consumers được xem xét.
- Giữ historical taxonomy/version references khi cần giải thích old data; không giữ raw samples vô hạn.
- Xóa dead compatibility fallback có thể mở quyền hoặc silently downgrade.
- Revalidate after deployment, config drift, org changes và new vendors.
- Giao owner vận hành classification drift, asset discovery và periodic approval review.

## 30. Schema change và classification drift: matrix phải sống cùng sản phẩm

Các trigger thường làm matrix cũ:

1. API/DB thêm `customer_note`, `device_location`, nested JSON path hoặc attachment.
2. Schema rename/move field; mapping còn trỏ old path nên control không áp.
3. Thay data ingestion SDK, tự phát thêm identifiers/session replay.
4. Kafka producer chuyển từ DTO hẹp sang full ORM entity hoặc CDC broad topics.
5. Consumer mới/partner mới yêu cầu raw fields, không có approved purpose/recipient.
6. DB role/column grants thay đổi, inherited grants mở đường bypass.
7. Search/vector index ingest field mới hoặc RAG retriever đổi authorization strategy.
8. DLP/ML classifier model version thay, xuất hiện FP/FN và coverage khác.
9. Retention/hold/deletion authority mới nhưng label-based cleanup chưa cập nhật.
10. DR migration cross-region/cross-account tạo copies và KMS grants mới.
11. Công ty sáp nhập: legacy label `PRIVATE` có nghĩa khác target `INTERNAL`.
12. Data owner/steward offboard hoặc delegation expired.
13. Vendor cập nhật subprocessors, log retention, data residency.
14. CI/test pilot thêm real production-derived fixture hoặc auto upload artifacts.
15. Public document bị sửa nội dung hoặc kèm hidden sensitive attachment.

### Quy trình change gate

```mermaid
flowchart TD
    C["Schema/purpose/recipient/config change"] --> DIFF["Diff affected fields, categories and data flows"]
    DIFF --> CHECK{"Approved classification + owner + version exist?"}
    CHECK -- "No" --> REVIEW["Owner/steward/privacy/security review"]
    REVIEW --> MATRIX["Versioned matrix and data contract update"]
    CHECK -- "Yes" --> MATRIX
    MATRIX --> POLICY["Update PEP/retention/copy obligations"]
    POLICY --> TEST["Synthetic functional, negative access and lifecycle tests"]
    TEST --> PASS{"Effective policy and coverage acceptable?"}
    PASS -- "No" --> BLOCK["Block rollout / signed scoped exception if permitted"]
    PASS -- "Yes" --> DEP["Canary deploy / actual PEP version readback"]
    DEP --> MON["Monitor drift, copies, and owner review triggers"]
```

**Công thức “schema backward compatible” không đồng nghĩa “privacy forward compatible”**. Field mới không làm client vỡ API vẫn có thể làm server xuất thêm PII cho consumer đang có quyền đọc.

## 31. Metrics, SLI và coverage denominators

Đề xuất các chỉ số tách bạch:

| KPI/SLI | Tử số / mẫu số hợp lý | Ngộ nhận cần tránh |
| --- | --- | --- |
| **Declared field classification** | Fields có approved decision / discovered eligible fields. | Chỉ đo những field đã nhập matrix. |
| **High-risk field review age** | Số/tuổi fields Restricted/UNKNOWN chờ review theo SLA được duyệt. | “Chờ approval” = compliant. |
| **Owner authority coverage** | Decisions với active accepted owner / in-scope decisions. | `owner_ref!=NULL` là đủ. |
| **Purpose mapping coverage** | Approved purpose-to-field decisions / flows có requirement. | Category được gắn thì mọi purpose hợp lệ. |
| **Release schema gate coverage** | Releases/schema diffs qua trusted gate / eligible changes. | PR tự sửa validator vẫn tính pass. |
| **PEP deployment parity** | PEPs có active policy/matrix version đúng / required PEPs. | YAML merged là deploy done. |
| **Effective negative-test coverage** | Tested actor/tenant/field/recipient paths / required paths. | Chỉ test admin happy path. |
| **Known copy reconciliation** | Copies verified in scope / known eligible target copies. | Primary mapped = all copies. |
| **Copy/region observability** | Discoverable and monitored targets / expected source-to-copy scope. | Unknown vendor backups bị bỏ khỏi mẫu số. |
| **Unknown document parser rate** | Unsupported/encrypted formats / eligible scanned formats/assets. | No match => no sensitive data. |
| **DLP/masking regression** | Unauthorized output canaries blocked in tested routes. | Deny counter không chứng minh no actual delivery. |
| **Retention/deletion compatibility** | Required record/hold/restore tests passed / applicable lifecycle paths. | Sensitivity level suy được TTL. |
| **Exception health** | Exceptions valid scoped/time-bound/independent approved. | Risk exception = actual PASS. |
| **Time to classification after discovery** | Duration discovery→approved field decision, phân theo risk. | Đếm rows updated mà thiếu evidence. |
| **Audit data minimization** | Evidence events without raw values / audited events có parser coverage. | Ticket chứa raw PII để “chứng minh”. |
| **Drift detection latency** | Time schema/permission mismatch→finding→effective fix. | Incident closed = code deployed. |
| **Vendor data copies** | Copy purposes/retention/recipients reviewed / eligible external flows. | DPA signed nên mọi raw fields được permit. |

### Một con số đơn lẻ luôn có giới hạn

Nếu 120/120 known fields approved nhưng chưa discovery 8 Kafka paths, tỷ lệ 100% **chỉ đúng cho 120 known fields**. Báo cáo phải nêu **eligible population, discovery limitations, exclusions, unknowns và sampling criteria**. Không thưởng cho hệ tắt scanner để có zero findings.

### Metadata telemetry, không raw identifiers

```text
classification_coverage_state_total{
  asset_class="db|events|docs|backup|vendor",
  state="approved|review|partial|unknown"
}

classification_pep_version_drift_total{
  pep_kind="api|database|broker|export|restore",
  risk_band="high|review"
}

classification_negative_test_total{
  control_kind="field|tenant|recipient|retention|restore",
  outcome="pass|fail|not_run"
}
```

Ví dụ chỉ định hướng. Không gắn user email, phone, subject ID, object key có PII hoặc raw free-form labels vào metric dimensions; tránh high-cardinality và privacy leaks.

## 32. Audit package chứng minh mục checklist đã hoàn thành

Một reviewer nên có thể lần từ **release ref → approved matrix version → affected assets → owner/field decisions → applied PEP versions → tests/evidence → residuals**.

### Evidence package tham khảo

| Thành phần | Cần chứa | Không chứa |
| --- | --- | --- |
| **Scope manifest** | Release, assets/fields/schema/tenants/regions/recipients. | Raw customer row dumps. |
| **Taxonomy approval** | Level/category definitions/version/effective window. | Những nhãn do client tự đặt coi là authority. |
| **Owner and decision ledger** | Accepted owner assignment/approval/version/rationale. | Unrestricted personal details của người dùng. |
| **Purpose link** | Approved use case/field necessity/recipient/time scope. | Blanket `internal use` không có giải thích. |
| **Policy implementation** | Config hash/PEP version/control mapping/rollout. | “Git merge success” làm bằng chứng duy nhất. |
| **Negative test records** | Synthetic personas, expected/observed outcome, route/copy scope. | Raw production payload làm bằng chứng. |
| **Lifecycle evidence** | Retention/hold/deletion ledger references, restore tests, copy states. | “Deleted everywhere” khi vendor copy unknown. |
| **Coverage report** | Discovered/observable/unobservable counts, parser gaps, missing assets. | 100% denominator không rõ. |
| **Exception/risk register** | Authority/scope/expiry/compensating controls/owner. | Blanket override no review date. |
| **Release decision** | GO / BLOCK / CONDITIONAL with precise verified scope. | PASS cho mọi hệ khi chỉ test một API. |

### Phân biệt evidence strength

- **Direct technical readback:** target state/version/permission observed trong scope.
- **Effective behavioral test:** unauthorized request/recipient không lấy được data; field absence đúng output.
- **Registry/policy record:** quyết định quản trị có hiệu lực, chưa chứng minh data plane.
- **Vendor contractual attestation:** statement theo scope, exclusions, thời gian; không toàn năng.
- **Partial/unobservable:** gap có owner/risk/action, không thể ghi VERIFIED.

**Auditor không nhất thiết cần decrypt toàn bộ backup**: metadata và synthetic DR restore tests thường đủ cho một số control, với restricted sampling riêng nếu thật cần. Audit evidence cũng cần classification, access, integrity, retention và minimization.

## 33. Quản lý exception và release risk acceptance

Một field thuộc HIGH-RISK mà chưa được review hoặc một PEP chưa deployed có thể làm release bị chặn. Nếu policy cho phép **ngoại lệ có kiểm soát**, tối thiểu phải ghi:

| Trường | Ý nghĩa |
| --- | --- |
| `exception_ref`, `policy_clause_ref` | Quy tắc nào chưa đáp ứng. |
| `affected_release/asset/field/tenant/region` | Exact scope. |
| `actor/action/recipient/purpose` | Hành động và flow chịu rủi ro. |
| `risk_rationale/necessity` | Vì sao không thể xử lý ngay, alternative đã xét. |
| `compensating_controls` | Restrict raw export, no-serving, manual review, extra monitoring. |
| `approver_authority_ref` | Independent appropriate risk owner. |
| `valid_from/expires_at` | Giới hạn thời gian. |
| `monitoring/rollback` | Violation trigger, owner, stop conditions. |
| `remediation_ref` | Milestone, actual test/evidence khi sửa. |
| `residual_targets` | Copies/PEPs chưa quan sát, grade và follow-up. |

### Ranh giới ngoại lệ

- **Không hợp thức hóa hồi tố** một raw data leak trước thời điểm approval.
- **Không tự động cho phép xóa hold/evidence** khi chưa có records/legal authority.
- **Không đánh dấu VERIFIED** vì risk acceptance: phải ghi `EXCEPTION_ACCEPTED_IN_SCOPE` bên cạnh `PARTIAL/UNKNOWN`.
- Không cấp broad `debug_all=true` vĩnh viễn hoặc raw DBA role chỉ vì matrix thiếu.
- Một high-risk field có live credential public có thể yêu cầu **incident containment** thay vì chấp nhận exception phát hành.
- Approved business continuity cho một **existing routine operation** khác quyền mở **new raw export**.

## 34. Runbook khi checklist FAIL hoặc phát hiện classification drift

### Pha A — Triage

1. Ghi `finding_ref`, affected release/asset/field/schema, matrix/policy/PEP versions và category.
2. Xác nhận **source of truth** của nhãn, owner mandate/approval, taxonomy effective window.
3. Phân loại lỗi: missing field, unknown category, wrong label, unapproved downgrade, mapping conflict, incomplete copy inventory, PEP drift, actual exposure, stale lifecycle.
4. Kiểm **actual data delivery** và effective permissions; blocked attempts khác confirmed exposure.
5. Đánh giá impact/priority theo field sensitivity, recipients, external links, credentials, tenant/cross-region và recovery.
6. Nếu public raw leak hoặc live secret, incident containment theo runbook có thẩm quyền; không đợi một vòng taxonomy review.
7. Kiểm current hold/restrictions trước destructive actions; không tự xóa raw backups hay invoices.
8. Restrict/high-risk egress hoặc stop cohort theo approved controls; bảo toàn legitimate continuity khi có thể.

### Pha B — Root cause và khắc phục

9. Dựng source-to-copy lineage: DB/API/CDC/Kafka→warehouse/cache/search/log/CI/vendor/backup.
10. Kiểm schema diff/nested paths, parser coverage và data source provenance.
11. Data owner/steward cùng security/privacy/records review category/sensitivity/purpose/retention cần thiết.
12. Tạo **new immutable decision/version**, không sửa lịch sử âm thầm.
13. Update PEP/serializer/schema/contracts, IAM grants, retention/deletion, recipient controls.
14. Với field không cần, cân nhắc drop/restrict/aggregate ở producer và reconcile downstream copies.
15. Không dùng `classification=RESTRICTED` để hợp thức hóa raw transfer không đúng purpose.
16. Reconcile current deletion ledger ở restore/replay để không hồi sinh dữ liệu đã xóa.
17. Tạo or update residual owners cho vendor/offline/unobservable target copies.

### Pha C — Verify và quyết định lại release

18. Chạy synthetic negative tests role/tenant/field/export/CI/restore.
19. Kiểm actual JSON/CSV/broker bytes và target readback, không chỉ YAML config.
20. Đối chiếu PEP đang chạy đúng matrix/policy version, test after deploy.
21. Ghi evidence metadata-only, scope và remaining unknown/partial cases.
22. Đưa ra `GO/BLOCK/CONDITIONAL` có risk owner; không gọi 100% complete nếu còn high-risk unknowns.
23. Đặt re-review trigger cho schema/vendor/owner/retention change, bảo đảm drift không tái phát.

### Không được tự động purge vì scanner thấy “PII-like”

Một regex match có thể là false positive trong synthetic marker; auto-delete backup, invoice hoặc held evidence có thể gây hại. Detection nên **block unapproved egress/quarantine** theo rule, destructive disposition phải qua current retention/hold/source authority và per-target verification.

## 35. Test matrix có thể giao cho QA và reviewer

| Test ID | PEP/quyết định | Test synthetic | Expected |
| --- | --- | --- | --- |
| P01 | Schema inventory | Tạo new field `delivery_phone_2` không khai báo. | Release gate thiếu classification. |
| P02 | Taxonomy version | Matrix dùng taxonomy đã RETIRED. | Review/reject policy mismatch. |
| P03 | Owner authority | Approval bởi inactive data owner. | Fail current authority. |
| P04 | Multiple labels | Table Internal, field Restricted. | Strict field handling preserved. |
| P05 | Purpose-to-field | Finance hỏi raw phone. | Deny; necessary report projection only. |
| P06 | Tenant row | Support A query B. | Effective deny/empty; no raw leak. |
| P07 | API masking | Support UI masked, JSON raw. | Negative test must fail. |
| P08 | Broker producer | `OrderEntity` full message gửi BI. | Fail schema/field contract. |
| P09 | Object export | CSV hidden Restricted field. | Final artifact test fails. |
| P10 | DLP parser | ZIP encrypted/unsupported. | UNKNOWN coverage, not “clean”. |
| P11 | Log | Token/contact in exception log. | Canary fails, no raw output. |
| P12 | CI | Untrusted PR accesses production snapshot. | IAM/network denies. |
| P13 | Retention | Contact expired, invoice held. | Correct per-field disposition, no blanket delete. |
| P14 | Restore | D0 contact v10 after deletion v11. | Apply current ledger before serving. |
| P15 | Policy deployment | PEP v6, matrix v8. | Drift/partial or block by risk. |
| P16 | Vendor recipient | Unapproved SaaS export. | Deny before payload delivered. |
| P17 | Derived index | Deleted support notes in vector retrieval. | No stale unauthorized result. |
| P18 | Copy inventory | Region B unknown. | Coverage gap and owner, not 100%. |
| P19 | Exception | Expired waiver used to pass CI. | Fail, require current approval. |
| P20 | Legacy map | Label `PRIVATE` ambiguous by source. | Context-specific review; no auto Public. |
| P21 | ACL | Object tag Restricted, public read still active. | Effective access violation. |
| P22 | Audit | Finding contains full fake PII payload. | Evidence minimization test fails. |
| P23 | Owner routing | New field created, no reviewer receives alert. | Governance workflow failure. |
| P24 | Canary rollback | Old API re-enables full entity response. | Current policy gate blocks raw. |
| P25 | Zero findings | Scanner off for one region. | Health/coverage monitor flags UNKNOWN. |

### Kết quả test phải ghi theo scope

```text
test_ref, release_ref, matrix_version_ref, schema_version_ref
asset_ref, field_category_ref, actor_role_ref, purpose_ref
tenant_scope_ref, recipient_ref, route_or_copy_ref
expected_decision, observed_output_or_denial, pep_version_ref
fixture_provenance_ref, scanner_coverage_ref, evidence_ref
(no raw customer PII or live secrets in routine test logs)
```

Một `PASS` của integration tests trong synthetic environment không tự chứng minh **production config** đúng. Release gate phải kiểm deployment/version và cần dùng trusted production-safe evidence/limited probes khi phù hợp.

## 36. Negative tests: những cách “đã có matrix” nhưng production vẫn thất bại

Bộ kiểm dưới phải chạy bằng **dữ liệu tổng hợp, fake tokens không có hiệu lực và isolated test tenants**. Mục tiêu xác minh **đúng phân loại, nghĩa vụ bảo vệ, effective behavior và hạn chế của coverage**, không phát dữ liệu khách thật để thử xem detector có báo.

| Tình huống | Fault injection | Kết quả bắt buộc |
| --- | --- | --- |
| **Matrix file only** | YAML có nhưng PEP không load. | FAIL deployment/readback gate. |
| **Draft treated as approved** | Matrix `state=DRAFT` được dùng ở release. | Reject version/approval. |
| **Stale taxonomy** | Field dùng level đã xóa trong v5. | Schema validation fail/review. |
| **Missing owner** | Field Restricted có `owner_ref=null`. | No high-risk new processing approval. |
| **Stale owner** | Reviewer đã offboard, vẫn ký decision. | Reject current authority. |
| **Self-approval** | Developer tự hạ level rồi tự approve. | SoD violation, block. |
| **Approval unscoped** | Approval cho one tenant áp toàn domain. | Scope validation fail. |
| **Missing schema version** | Field path đúng nhưng type/meaning đổi. | Unknown version/review. |
| **Unknown new field** | Producer thêm `customer_note`. | No silent PUBLIC/INTERNAL default. |
| **Nested field ignored** | `metadata.contact.phone` không được catalog. | Coverage gap and schema gate failure. |
| **Renamed alias** | `phone_v2` bỏ qua old masking rule. | New path classification/policy review. |
| **Container-level overwrite** | `orders=INTERNAL` hạ phone Restricted. | Preserve field-level protection. |
| **Mixed document** | PDF public kèm appendix Restricted. | Bundle floor/review; no public full file. |
| **Office hidden sheet** | XLSX hidden sheet có synthetic phone. | Final artifact coverage/test fail. |
| **PDF metadata** | Author metadata chứa synthetic contact. | Output scanner/metadata controls. |
| **Unsupported ZIP** | Encrypted archive parser không đọc. | UNKNOWN, not clean. |
| **DLP regex miss** | Phone-like marker biến thể không match. | FP/FN evaluation, no false assurance. |
| **DLP false positive** | Fake test secret bị xem live breach. | Contextual review, narrow suppression. |
| **ML label confidence** | Model `safe=0.6` hạ RESTRICTED. | No automatic downgrade. |
| **Client label spoof** | HTTP header `classification=PUBLIC`. | Ignore as authority, trusted policy lookup. |
| **Vendor tag spoof** | Imported file claims INTERNAL. | Provenance/trust review. |
| **Legacy alias collision** | `PRIVATE` có hai nghĩa theo source. | Context/version resolution, conflict review. |
| **Unknown level as public** | Null/unknown enum maps zero=PUBLIC. | Restrict/review fallback. |
| **Category lost** | Financial record maps only CONFIDENTIAL, no subtype. | Retention/purpose category check fails. |
| **Hold lost** | `KEEP` tag bị coi là sensitivity. | Records/hold authority review. |
| **Purpose unapproved** | Contact used for new marketing analytics. | Necessity/recipient deny despite level. |
| **Full ORM response** | `OrderEntity` auto-serializes all fields. | Actual JSON output fails. |
| **UI-only masking** | UI masked phone but network JSON raw. | PEP test fails on bytes. |
| **RLS-only reliance** | Finance row allowed, column phone visible. | Field/column denial test fails. |
| **Inherited grants** | Service account can SELECT all columns. | Effective privileged path fails. |
| **Cross-tenant access** | Support tenant A reads B report. | Deny/zero data in unauthorized context. |
| **KMS broad decrypt** | CI role decrypts DR Restricted backup. | Deny effective permission. |
| **Policy version lag** | Matrix v8, API config v6. | Drift finding and no false release PASS. |
| **Rollback full entity** | Old app restored after hotfix. | Current field policy blocks raw. |
| **Consumer new field** | Kafka event adds phone to revenue topic. | Producer schema gate denies. |
| **DLQ raw payload** | Error handler dumps event body. | No raw logs/artifacts. |
| **Old CDC replay** | v10 UPSERT after v11 delete. | Current ledger version guard wins. |
| **Warehouse raw landing** | BI stores full contacts for sales totals. | Necessity/field review and restrict copy. |
| **Cache refill old data** | Redis reloads phone after deletion. | Restriction-aware invalidation/refill. |
| **Search stale index** | Removed ticket still searchable. | Effective no-stale-result test. |
| **Embedding unclassified** | Vector considered Public by format. | Source lineage/reidentification review. |
| **AI prompt copy** | Full customer profile to model for intent label. | Input minimization/contract gate. |
| **Vendor no-training claim** | Vendor retains prompts in logs. | Separate retention/processor review. |
| **Third-party extra field** | API to partner sends unexpected contact. | Final egress payload block. |
| **Recipient change** | Approved internal report emailed externally. | Recipient-specific approval denied. |
| **Public object ACL** | Tag Restricted but anonymous link works. | Effective access test fails. |
| **Link expiry equals erase** | Partner downloaded file before expiry. | Offline residual tracked. |
| **Export hidden worksheet** | XLSX shows only totals, hidden raw sheet. | Binary/Office parser test fails. |
| **CSV content unsafe** | Free-text formula-like input included. | Safe export encoding and data minimization review. |
| **Raw log body** | Exception handler logs whole request. | Synthetic canary monitor flags. |
| **PII metric label** | Email used as Prometheus dimension. | Instrumentation gate rejects. |
| **DLP raw finding** | Full match line in SIEM ticket. | Audit evidence minimization violation. |
| **Prod-derived CI data** | Production dump with hashed email called synthetic. | Provenance/linkability review. |
| **Untrusted PR backup access** | Fork PR tries read production DB copy. | IAM/network deny. |
| **PR validator bypass** | PR changes `check.sh` to `exit 0`. | Trusted CI gate independent. |
| **CI wildcard upload** | `build/**` leaks HAR/JUnit/SQL dump. | Artifact allowlist/final-byte scan. |
| **OCI secret layer** | RUN removes copied token after layer build. | Image layer scanning/deny. |
| **Retention from level** | All RESTRICTED fields kept forever. | Require record-type retention authority. |
| **Invoice deleted with phone** | Row purge when shipping contact due. | Preserve invoice; scoped delete. |
| **Phone retained with invoice** | Invoice legal hold retains whole raw profile. | Field-level restriction/hold scope. |
| **Hold as general read** | Held evidence appears in BI export. | Preserve != serve; deny. |
| **Deletion ACK overtrusted** | API `202 Accepted` interpreted as global delete. | REQUESTED, verify each target. |
| **Versioned object residual** | Delete marker hides older readable version. | Per-version disposition/retention review. |
| **Restore resurrection** | D0 raw contact served after D1 delete. | No-serving until current ledger reconciled. |
| **Old IAM on restore** | Restored role grants raw SELECT. | Current IAM and role tests. |
| **Region B copy missing** | Cross-region backup not in data map. | UNKNOWN with owner, not full coverage. |
| **Vendor backup unobservable** | Provider says “all handled” without scope. | Evidence grade and residual gap. |
| **Sensor down** | No DLP findings during outage. | Heartbeat/coverage UNKNOWN alert. |
| **Wrong denominator** | Only matrix rows counted, not uncovered paths. | Inventory/flow/PEP denominators separate. |
| **Zero tests run** | Matrix approved, production PEP not tested. | NOT_VERIFIED, release gate failure. |
| **One admin test** | Superuser accesses rows, no deny personas. | Inadequate effective test coverage. |
| **Exception expired** | Waiver v2 still bypasses field gate. | Reject and revoke effective access. |
| **Retrospective exception** | Waiver after raw leak changes event PASS. | Historical violation retained. |
| **Ownerless target copy** | New vendor export has no lifecycle owner. | Register gap/restrict new transfer. |
| **No copy provenance** | “Anonymized” dataset came from raw prod. | Classification/provenance review. |
| **Untrusted webhook purpose** | Caller header `purpose=SECURITY` grants raw. | Trusted context required. |
| **Deferred ingestion** | Old queue starts delivering after cutover. | Matrix/schema/ledger re-evaluation. |
| **Cross-region residence** | Data copy sent outside approved region. | Geo/contract gate and risk review. |
| **False QA closure** | Ticket closed when YAML merged. | PEP version/output/readback required. |
| **No release signoff** | 100% rows classified but approval refs missing. | DOCUMENTED != APPROVED. |
| **Audit raw export** | Reviewer uploads full customer CSV as evidence. | Restricted handling/metadata-only report. |

### Bất biến kiểm thử cốt lõi

```text
A. No approved field classification may be inferred from a client claim alone.
B. Unknown/conflicting classification never silently becomes PUBLIC.
C. Classification category, sensitivity, purpose and retention are distinct.
D. Every new sensitive field requires owner/version/decision before egress.
E. Field + record/tenant + action + recipient + purpose scopes matter.
F. A label on an asset does not enforce API/DB/KMS/export behavior by itself.
G. Output bytes, not only source DTO/config, must meet the data contract.
H. Copies, backups, derived data, CI artifacts and vendor paths remain in scope.
I. Current legal hold/deletion restrictions survive replay and restore.
J. A provider ACK is not global erasure evidence.
K. A blocked attempt is not confirmed external exposure.
L. Unknown parser/sensor/region coverage is not compliance.
M. Release exceptions are scoped, approved, temporary and independently checked.
N. Go/no-go reports must state exactly what was and was not verified.
```

## 37. Case study: ma trận phân loại đã được duyệt nhưng release vẫn không an toàn

**Bối cảnh giả định:** Một công ty thương mại điện tử đa tenant chuẩn bị phát hành **commerce API v17**. Hội đồng governance nhận file `commerce_classification_matrix_v8.yml` với 120 trường được đánh nhãn. PM báo “classification matrix đã có, tất cả 120 rows được duyệt” và đề nghị mở cổng production ngay. Các hệ liên quan: Spring Boot, PostgreSQL, Kafka, Redis, OpenSearch, warehouse, cloud object storage, backup/DR region B, SaaS helpdesk và AI summarizer.

### Các bằng chứng thực tế cần kiểm

1. Taxonomy v5 định nghĩa `PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED` và một tập data categories.
2. `orders.delivery_phone` được phân loại `PERSONAL_CONTACT/RESTRICTED`, owner Logistics đã duyệt.
3. `orders.invoice_ref` là `FINANCIAL_RECORD/CONFIDENTIAL`, records owner có schedule riêng.
4. `support.note` được đánh `RESTRICTED_CANDIDATE` nhưng chưa có complete content parser coverage.
5. 8 trường mới từ SDK, webhook, nested JSON chưa được đưa vào 120 rows.
6. Matrix v8 phê duyệt, nhưng report endpoint production đang chạy policy v6.
7. Endpoint `GET /reports/orders` dùng `SELECT *` và serialize `OrderEntity`, bao gồm raw phone.
8. Finance service account được cấp inherited SELECT toàn `orders`, dù report chỉ cần amount/currency/period.
9. UI Support mask phone nhưng response JSON vẫn chứa raw phone; browser extension có thể đọc.
10. Kafka `OrderUpdated` còn phát full contact và support notes tới BI consumer.
11. Warehouse region A ingest raw payload và giữ phone để tính doanh thu, không có necessity approval.
12. Warehouse bản sao region B được tạo từ managed replication; catalog chỉ có region A.
13. Redis giữ full customer profile, OpenSearch index có raw phone và ticket notes.
14. SaaS helpdesk nhận attachments/OCR/AI summaries, nhưng matrix chỉ có source Support DB.
15. AI embeddings của support notes được gọi `INTERNAL`, chưa có derived classification review.
16. DLP monitor production chỉ scan CSV plaintext, không đọc encrypted ZIP/PDF embedded metadata.
17. CI dùng fixture từ production dump rồi hash email, gắn `synthetic=true` mà không có provenance review.
18. CI upload `build/**`, gồm HAR/screenshot chứa synthetic PII markers và một SQL dump.
19. Object export link cho đối tác analytics đã hết hạn nhưng đối tác có historical download offline.
20. `http_access_log` bắt đầu ghi request body sau một SDK observability upgrade.
21. Retention job dùng chung TTL cho toàn `orders`; có nguy cơ xóa invoice lẫn contact.
22. Một invoice thuộc legal hold case; data matrix có label nhưng không tham chiếu current hold state.
23. Ở D0 DR backup còn phone version 10; D1 có approved deletion version 11.
24. D2 restore D0 vào region B đã chạy, API thử nghiệm trả lại phone v10 trước khi apply ledger.
25. Vendor OCR subprocessor backup không có khả năng enumerate copies qua API.
26. Quy trình CI policy gate nằm trong repository PR nên developer có thể sửa validator.
27. Một developer xin exception `allow_all_sensitive_export=true` để kịp launch, không có expiry.
28. DLP dashboard báo 0 incident nhưng collector region B không gửi heartbeat.
29. Một report tổng hợp 120/120 approved, không có denominator cho field mới và copies.
30. Governance board muốn có verdict và kế hoạch remediation mà không phá invoice/DR availability.

### Ma trận kiểm soát theo luồng dữ liệu

```mermaid
flowchart TD
    REG[("Classification matrix v8, approved owner decisions")] --> PEP["Purpose/field/tenant/recipient enforcement"]
    API["Spring API v17"] --> PG[("PostgreSQL orders")]
    PG --> EVT[("Kafka events / DLQ")]
    PG --> CACH[("Redis / Search")]
    EVT --> WH[("Raw Warehouse A/B")]
    API --> EXPORT[("CSV/PDF/object exports")]
    API --> SUP[("Helpdesk / OCR / AI")]
    PG --> DR[("DR Backup D0 region B")]
    PEP --> API
    PEP --> PG
    PEP --> EVT
    PEP --> EXPORT
    PEP --> WH
    PEP --> SUP
    DR --> REST["Restore with current ledger v11"]
    REST --> PEP
    REG --> VALID["Matrix approval and version gate"]
    VALID --> QA["Negative tests + actual output bytes"]
    QA --> DEC{"GO / BLOCK / SCOPE-LIMITED?"}
    WH --> DEC
    SUP --> DEC
    REST --> DEC
```

### Yêu cầu người học phân tích

1. Định nghĩa rõ **release scope**: routes, fields, event schemas, tenants, regions, recipients, copy destinations.
2. Phân biệt **taxonomy approval**, **120 row approvals**, **PEP deployment verification** và **actual compliance**.
3. Tính coverage đúng khi có **8 field mới** ngoài denominator và region/vendor copies chưa inventory.
4. Lập **field-level classification matrix** cho phone, invoice, note, credential, log, export và embedding.
5. Kiểm quyền owner/independent approval của các rows có downgrade hoặc unknown content.
6. Giải thích vì sao Finance `SELECT *` vi phạm need-to-know dù có quyền CONFIDENTIAL.
7. Thiết kế DTO/report projection chỉ gồm amount/currency/period và order ref nếu thật cần.
8. Thiết kế negative test Support UI masked nhưng raw phone có trong network response.
9. Đề xuất Kafka event `RevenueRecorded` thay full `OrderUpdated` cho BI consumer.
10. Phân loại raw warehouse copies A/B và quyết định per-target minimization/retention.
11. Kiểm Redis/Search/AI-derived data với current deletion propagation và tenant ACL.
12. Đề xuất parser/coverage strategy cho PDF/XLSX/encrypted ZIP/attachments.
13. Xác minh `synthetic=true` không đủ chứng minh test fixture không chứa prod-derived PII.
14. Thiết kế independent CI gate, không cho untrusted PR sửa privacy validator/publisher.
15. Xác định DLP collector region B outage là **coverage UNKNOWN**, không “không có sự cố”.
16. Giải thích retention phone vs invoice và tác động của active legal hold.
17. Thiết kế restore D0/D1/D2 gate với current ledger v11 và no-serving trước reconciliation.
18. Xác định signed-link revoke và vendor certificate có giới hạn chứng cứ gì.
19. Đề xuất KPI tách assets/flows/PEPs/copies, không chỉ 120 rows.
20. Xác định hard blockers và residuals có thể được review/accept theo policy.
21. Soạn evidence bundle với release ref, matrix version, PEP versions, tests và owners.
22. Viết báo cáo `GO/BLOCK/CONDITIONAL` có scope chính xác và các hành động cụ thể.

### Verdict ban đầu

**BLOCK RELEASE / BLOCK HIGH-RISK ROUTES** trong bối cảnh đã nêu vì có **raw phone đang đến Finance/BI qua API/event**, **policy version lag**, **restore có nguy cơ hồi sinh field đã xóa** và **trusted CI release gate chưa bảo đảm**. Chỉ có 120 hàng được duyệt không thể bù cho confirmed bypass ở data plane. Các điểm chưa quan sát (vendor/region/parser) phải được đánh dấu PARTIAL/UNKNOWN và có owner/risk review; chúng không tự động được phép bỏ qua.

Không khuyến nghị “xóa toàn bộ warehouse/backup” hoặc “ngừng mọi giao dịch mãi mãi”. Plan có thể chặn **high-risk exports** và refactor/rollback controlled routes trong khi giữ **legitimate fulfillment, invoice record obligations và DR recovery** theo current authorized policy.

## 38. Hướng giải case study và kế hoạch khắc phục

| Vấn đề | Điều chỉnh | Evidence PASS trong phạm vi |
| --- | --- | --- |
| 8 new fields missing | Schema inventory + owner/category/decision version và new-field gate. | Coverage denominator updated, all high-risk new paths approved/reviewed. |
| PEP v6 vs matrix v8 | Deploy/pin matrix–PEP compatibility, test canary. | Actual PEP version and negative outputs verified. |
| Finance sees raw phone | SQL/DTO projection, revoke broad grant, necessity decision. | Finance unauthorized raw denied in DB/API/CSV. |
| Support masked only in UI | Source-side masked response, assigned cases. | Raw synthetic phone absent from network bytes. |
| Kafka full events | Recipient-specific minimal event schema, DLQ retention. | Actual broker message to BI lacks raw contact. |
| Warehouse raw A/B | Classification/copied data catalog, apply minimization & permissions. | Per-region target state and no unauthorized BI read. |
| Redis/Search | Minimal index/cache fields, current restriction replay fence. | Deletion v11 no longer searchable/refillable. |
| AI summaries/index | Source classification and derived/reidentification review. | Tenant/purpose/retention/recipient approval and tests. |
| CI prod-derived fixture | Synthetic-first, provenance verification, isolated exceptions. | No production raw data in shared CI/artifacts. |
| CI validator bypass | Trusted workflow beyond PR edit authority. | Bypass negative test cannot alter release verdict. |
| Log request body | Strip raw payload, metadata-only errors/trace. | Synthetic canary absent in logs/SIEM. |
| Encrypted ZIP parser gap | Quarantine/high-risk egress restriction, coverage work. | Parser support or independently approved residual. |
| Invoice legal hold | Record-type retention/hold separate from contact. | Invoice preserved, contact restrictions respected. |
| D0 restore resurrects v10 | Apply current ledger v11 before serve; no stale replay. | Synthetic restore/no-serving and authorized field tests. |
| External offline copies | Track recipient/version/contractual evidence/unknown. | Scope-limited copies verified, residual owner. |
| Region B sensor outage | Heartbeats/coverage inventory. | Region monitored or UNKNOWN visible in release report. |
| Exception no expiry | Reject blanket waiver; scoped independent risk acceptance. | Current approval, expiry, restricted action and retest. |
| Single KPI “120/120” | Replace with field/flow/PEP/copy/unknown ratios. | Accurate denominator, evidence and owner for exclusions. |

### Kế hoạch theo từng giai đoạn

**Giai đoạn 0 — Containment và evidence:** Chặn những đường phát raw contact không được duyệt; nếu có confirmed external delivery, xử lý incident theo authority. Giữ current invoices/holds và DR recovery; không purge blanket.

**Giai đoạn 1 — Matrix completeness:** Data inventory bổ sung 8 fields, SDK, vendor, PDF/OCR, derived AI, Kafka/DLQ, warehouse B, CI artifacts và backup restore. Owner/steward review categories và lower-data alternatives; ghi versions/approvals.

**Giai đoạn 2 — Enforcement:** Sửa API/DB projection, event schema, masking, IAM/KMS/recipient contracts. Đảm bảo classifiers/labels ở PEP đúng version và không fail-open raw.

**Giai đoạn 3 — Lifecycle:** Phân biệt contact vs invoice retention, legal holds, current restriction ledger, restore D0, stale Kafka replay. Reconcile copies theo exact targets/versions.

**Giai đoạn 4 — CI, telemetry và coverage:** Trusted CI gate, test synthetic, log redaction, artifact allowlist, scanner/parser support, region B heartbeat và vendor contract evidence.

**Giai đoạn 5 — Verify & release:** Re-test behavior tại final bytes, signer scope, matrix/PEP parity; báo cáo rõ `GO/BLOCK/CONDITIONAL`, phần nào chưa VERIFIED, owner/expiry/remediation và monitoring sau rollout.

### Release report minh họa

```json
{
  "release_ref": "commerce_api_v17_demo",
  "matrix_ref": "commerce_classification_matrix_v8",
  "decision": "BLOCK",
  "governance_status": {
    "matrix_owner_approved": true,
    "declared_field_coverage": "PARTIAL_NEW_FIELDS_UNREVIEWED",
    "purpose_to_field_alignment": "PARTIAL"
  },
  "effective_controls": {
    "finance_raw_contact_denial": "FAIL",
    "support_network_masking": "FAIL",
    "broker_revenue_event_minimization": "FAIL",
    "current_deletion_restore_v11": "FAIL",
    "ci_independent_gate": "FAIL",
    "invoice_hold_preservation": "REVIEW_REQUIRED"
  },
  "coverage_gaps": [
    "warehouse_region_b_sensor_missing",
    "vendor_ai_ocr_backup_unobservable",
    "encrypted_zip_parser_unsupported"
  ],
  "blocking_finding_refs": [
    "finding_demo_01",
    "finding_demo_02",
    "finding_demo_03"
  ],
  "remediation_owner_ref": "commerce_release_privacy_owner",
  "next_review_ref": "release_gate_review_demo",
  "raw_customer_records_in_report": false
}
```

**Không đổi `decision=BLOCK` thành `GO` chỉ vì có kế hoạch khắc phục**. Gate phải được chạy lại sau remediation và có effective evidence. Nếu hội đồng cho phép conditional rollout một subset không chứa high-risk paths, báo cáo phải nêu rõ **các endpoints/tenants/copies được phép**, cùng hard deny với các đường còn blocked.

## 39. Bài tập thực hành và câu hỏi tự kiểm tra

### Bài tập A — thiết kế matrix với độ chi tiết đúng

Cho dữ liệu giả định `orders(order_ref, amount_minor, currency, delivery_phone, delivery_address, invoice_ref, support_note)`. Hãy tạo classification matrix theo **field/category/sensitivity/provenance/owner/approval/schema version** và ghi liệu có cần record-type context, copy-level metadata hay không. Giải thích vì sao `orders=INTERNAL` không đủ.

### Bài tập B — purpose khác classification

Product bảo “`delivery_phone` đã RESTRICTED nên Finance được nhận nếu encrypt”. Hãy bác bỏ/điều chỉnh đề xuất bằng **purpose-to-field necessity**, alternatives (aggregate, opaque order ref), recipient và data contract. Viết test negative cho API và CSV.

### Bài tập C — owner và authority

Một field có owner email hợp lệ trong catalog nhưng chủ đó đã offboard và delegate hết hạn. Hãy thiết kế gate cho new raw export và cách chuyển giao approval mà không mở DB root access. Chỉ ra những routine flows có thể tiếp tục theo authority đã được duyệt.

### Bài tập D — conflict và inheritance

Table tag `INTERNAL`, `orders.phone` tag `RESTRICTED`, file export tag `PUBLIC` do client tự thêm, scanner phát hiện fake credential. Hãy xác định source trust, context, protection floor, state khi chưa đủ evidence và người phải review.

### Bài tập E — YAML policy-as-code

Từ matrix v8 mẫu, hãy bổ sung một field `orders.device_location` và policy gate reject field nếu owner, category hoặc purpose chưa duyệt. Nêu vì sao một YAML mới merge chưa chứng minh PEP production đang áp.

### Bài tập F — PostgreSQL gap detection

Viết truy vấn so `declared_schema_fields` với `classification_field_decisions` để tìm field chưa có approved decision theo matrix version. Giải thích vì sao query không thể tìm các vendor files hoặc JSON paths chưa được inventory.

### Bài tập G — Spring Boot projection

Tạo `RevenueRow` chỉ gồm fields cần tính revenue, và thiết kế authorization boundary theo trusted identity, tenant/purpose/recipient/field. Mô tả giải pháp tránh raw leak qua error serializer, streaming response và logging.

### Bài tập H — Kafka, DLQ và CDC

Producer phát `OrderUpdated` full entity. Hãy đề xuất minimal event cho BI, schema evolution gate khi thêm `support_note`, DLQ retention, old replay v10 so với deletion v11 và negative tests.

### Bài tập I — document classification

Một XLSX báo cáo có hidden sheet chứa synthetic phone và PDF có embedded metadata. Xác định classification bundle, parser coverage, final artifact scanning, recipient restrictions và UNKNOWN khi encrypted ZIP không đọc được.

### Bài tập J — lifecycle contact và invoice

`delivery_phone` hết fulfillment purpose, `invoice_ref` còn retention obligation, một invoice đang hold. Thiết kế field/record-specific disposition và review; không đặt TTL giả định chung hoặc purge cả order. Nêu minh chứng sau mỗi delete request.

### Bài tập K — DR restore và ledger

Với D0 backup chứa raw phone v10, D1 xóa v11, D2 restore D0: vẽ workflow non-serving → current classification/hold/deletion ledger → synthetic tests → controlled serve. Liệt kê trường hợp phải STOP.

### Bài tập L — SaaS/AI derived data

Support notes được chuyển thành OCR text, summary và embeddings qua vendor. Hãy xác định classifications, source/derived owners, data purpose, tenant ACL, retention/deletion/hold, evidence grade và lý do “no training” không đồng nghĩa “no logs”.

### Bài tập M — CI trust boundary

Một PR có quyền sửa YAML matrix và file validator trong repo, đồng thời upload `build/**`. Thiết kế independent trusted validator/publisher, supply chain constraints, artifact allowlist và negative test mà PR không thể tự giả PASS.

### Bài tập N — sản xuất KPI đúng

Có 120 rows approved, 8 new fields chưa catalog, 2 PEP đang chạy version cũ, 1 region mất sensor và 1 vendor backup không enumerate. Hãy xây dashboard nhiều mẫu số; báo cáo GO/NO-GO không gọi các vùng UNKNOWN là clean.

### Bài tập O — release exception

Một team cần phát hành bản vá lỗi checkout nhưng chưa phân loại một low-risk temporary field, đồng thời raw export endpoint có lỗi. Hãy thiết kế **scoped release decision** chỉ cho route/hành động an toàn, có owner/expiry/retest và tách block high-risk endpoint.

### Câu hỏi tự kiểm tra

1. Classification matrix khác data inventory ở mục đích gì?
2. Một cột `sensitivity=RESTRICTED` đã đủ nghĩa vụ xử lý chưa?
3. Vì sao category và level không phải cùng một trục?
4. Mức PUBLIC có tự cho phép export mọi bản sao không?
5. Độ chi tiết field/JSON path cần khi nào?
6. Tại sao document mixed content cần protection floor?
7. `KEEP` và `MASKED` có nên làm classification levels không?
8. Owner trong catalog không active ảnh hưởng PASS/FAIL ra sao?
9. Ai phê duyệt classification và ai kiểm IAM/PEP?
10. Vì sao client-supplied tag không là authority?
11. Prediction từ ML có tự thành approved classification không?
12. Scanner không đọc ZIP có được báo clean không?
13. Vì sao cần source/schema/taxonomy version?
14. Cần gì khi schema thêm một nested field?
15. Một row được approved có nghĩa mọi record trong tenant được permit không?
16. Finance cần revenue có lý do nhận raw phone không?
17. RLS có tự mask cột Restricted không?
18. Khi nào data contract cần kiểm actual output bytes?
19. Kafka producer phát full entity có thể tạo bao nhiêu copies?
20. Vì sao DLQ và replay cần kiểm classification?
21. Kết quả `APPLIED` khác `VERIFIED_IN_SCOPE` thế nào?
22. Khi DLP báo không có finding, cần kiểm gì thêm?
23. Derived embedding có tự vô danh không?
24. “No training” có đồng nghĩa no vendor log không?
25. Vì sao signed link expire không thu hồi offline file?
26. Một vendor certificate chung đủ để claim all copies verified không?
27. Retention schedule suy được từ sensitivity level không?
28. Legal hold có tự cho phép raw business reuse không?
29. Invoice và phone trong cùng order có luôn cùng TTL không?
30. Khi restore old snapshot cần dùng ledger nào?
31. Old CDC upsert có thể resurrect phone đã xóa thế nào?
32. Vì sao source label trong backup chưa chắc là current authority?
33. `DELETE_REQUESTED` khác `VERIFIED_IN_SCOPE` như thế nào?
34. Khi CI PR tự sửa scanner, vì sao test pass không đáng tin?
35. `synthetic=true` do generator khai có đủ chứng minh data synthetic không?
36. Ma trận được phê duyệt nhưng PEP cũ có được gọi GO không?
37. Blocked attempt có đồng nghĩa data đã rò không?
38. KPI classification coverage cần những mẫu số nào?
39. Exception accepted có tự làm test failures thành verified không?
40. Điều gì khiến một release 99.9% coverage vẫn phải BLOCK?
41. Khi owner offboard, matrix đang dùng approval cũ phải làm gì?
42. DLP evidence có được chứa full customer records không?
43. Làm sao ghi đúng phạm vi verified khi vendor backups unobservable?
44. Tại sao chỉ xóa nguồn primary không đủ?
45. Khi nào nên dừng một high-risk route mà vẫn cho các approved checkout routes hoạt động?

**Khung trả lời tốt:** Với mỗi field/flow, chỉ ra **source/schema/tenant/version → category/sensitivity/owner → necessity/purpose → actor/recipient/action → PEP/handling obligation → retention/hold/deletion/copy lineage → actual test/evidence/coverage → GO/REVIEW/BLOCK và residual owner**.

## 40. Anti-pattern: hiểu sai ý nghĩa “đã có classification matrix”

**“Một file Excel có cột Public/Internal là đủ.”** Không có field/purpose/owner/version/copy-level evidence.

**“Tất cả tables đã gắn nhãn nên production sẵn sàng.”** Có thể thiếu nested paths, logs, events, CI, documents, AI và vendor backups.

**“Gắn nhãn RESTRICTED thì mọi raw sharing trở nên hợp lệ.”** Label không thay need-to-know/purpose-to-field necessity.

**“Tất cả team được cấp quyền CONFIDENTIAL nên đọc được mọi Financial Record.”** Còn tenant/row/field/recipient/time.

**“Mã hóa giải quyết dữ liệu thừa.”** Encrypted copies vẫn cần necessity/retention/keys/recipient/disposition.

**“Field PUBLIC giữ được mãi.”** Retention và purpose review vẫn cần.

**“Một bảng một nhãn áp cho mọi cột.”** Contact, invoice, credential, note có obligations khác.

**“Mask UI là đủ vì người dùng không nhìn thấy phone.”** Raw response bytes có thể đã được phát.

**“RLS đã bật thì không ai đọc cột Restricted.”** RLS thường xử lý row, không thay column projection.

**“Có column grant đúng primary thì warehouse/search/replica cũng đúng.”** Mỗi target cần kiểm riêng.

**“API schema backward compatible thì privacy cũng compatible.”** New field có thể tự thêm vào serialized response.

**“Schema registry nói hợp lệ nghĩa payload không thừa dữ liệu.”** Cần approved per-purpose contract và final output test.

**“DLP không phát hiện gì, vậy không có PII.”** Parser coverage, FP/FN, sensor health và unknowns phải xét.

**“Từ `SYNTHETIC` trong manifest chứng minh fixtures giả.”** Provenance và linkability phải kiểm.

**“Hash email tự động biến sản phẩm dữ liệu thành anonymous.”** Reidentification qua quasi-identifiers vẫn có thể.

**“Embedding không phải dữ liệu rõ chữ nên Public.”** Derived data có inference/tenant risks.

**“Vendor no-training nên không giữ prompts.”** Training và logging/retention là các nghĩa vụ khác.

**“Đổi label Restricted trên S3 sẽ tự revoke public ACL.”** Metadata và effective IAM khác nhau.

**“Object URL hết hạn có nghĩa partner đã xóa file.”** Offline recipient copies tồn tại độc lập.

**“Provider trả `202 Accepted` là global erasure verified.”** Phải chờ target/version evidence.

**“Mọi dữ liệu RESTRICTED phải giữ vô hạn để an toàn.”** Không được lẫn sensitivity và retention.

**“Hết mục đích giao hàng thì xóa cả order row.”** Có thể phá invoice và authorized evidence.

**“Legal hold cho invoice cho phép dùng raw phone trong analytics.”** Preserve khác serve.

**“Backup immutable nên không cần áp current deletion khi restore.”** Old snapshot có thể hồi sinh dữ liệu đã hạn chế.

**“Dùng old backup ledger để kiểm chính old backup là đủ.”** Cần current authoritative restrictions.

**“Có YAML v8 trong Git là API đang áp v8.”** Phải xác minh active PEP version.

**“CI test green vì script trong PR tự chạy.”** Script có thể bị sửa để bypass bởi untrusted author.

**“Một admin test pass chứng minh mọi user bị deny đúng.”** Cần unauthorized personas/tenants/recipients.

**“Một hàng APPROVED nghĩa tất cả downstream copies đã áp.”** Metadata state và PEP state khác nhau.

**“Unknown vendor/archive nằm ngoài scope để KPI đẹp.”** Phải đưa vào coverage gap và residuals.

**“Có 100% rows approved nên không cần GO/NO-GO review.”** Còn hiệu lực, actual exposure, holds và copy states.

**“Waiver cho phép đánh dấu VERIFIED.”** Risk acceptance chỉ cho phép decision trong scope, không thay observed evidence.

**“Dán raw customer sample trong ticket để chứng minh nhãn.”** Audit evidence có thể thành bản sao dữ liệu nhạy cảm mới.

**“Rollback service cũ để sửa lỗi là an toàn.”** Có thể tái kích hoạt full entity response, old grants hoặc raw data.

## 41. Checklist production: xác nhận “Đã có classification matrix”

Đánh dấu từng ô chỉ khi có bằng chứng và phạm vi kiểm chứng. Nếu không áp dụng, ghi **N/A** cùng lý do và người duyệt; không xóa khỏi mẫu số âm thầm. Nếu thiếu source/owner/format, dùng **UNKNOWN/REVIEW** thay vì tự PASS.

### A. Taxonomy, version và ownership

- [ ] Classification taxonomy có level definitions, category glossary và authority đã phê duyệt.
- [ ] Không trộn sensitivity, category, handling state, retention hoặc hold thành cùng một enum.
- [ ] Level ordering/protection floor được định nghĩa nếu cần; không áp `max()` bừa cho categories.
- [ ] Matrix có stable ID, version, effective date/window, integrity và owner.
- [ ] Các source/field schema versions được gắn đúng với decision version.
- [ ] Nhãn legacy được mapping theo source/taxonomy/version/context; ambiguous được review.
- [ ] Data owner/steward/required reviewers đều có mandate, active identity và acceptance.
- [ ] Không có self-approved declassification hoặc expired temporary approval.
- [ ] Unknown/unsupported/colliding classifications có restricted fallback và owner.
- [ ] Không có raw sample PII/live tokens trong governance matrix/evidence mặc định.

### B. Asset, field, copy và source coverage

- [ ] Scope release ghi asset/field/tenant/region/recipient/schema/route/PEP chính xác.
- [ ] Data inventory độc lập đủ để phát hiện field **không có row trong matrix**.
- [ ] JSON nested paths, schema aliases, record types và documents nằm trong coverage model.
- [ ] Mixed PDF/Office, hidden sheets, attachments, metadata và OCR được xét đúng granularity.
- [ ] Free-text, uploaded files và enriched/derived features được phân loại phù hợp.
- [ ] Primary DB, replicas, caches, search indexes và materialized views đã inventory.
- [ ] Kafka/topics/CDC/retries/DLQ và event schemas được inventory.
- [ ] Logs/APM/traces/metrics, DLP finding stores, audit vaults được inventory.
- [ ] CI artifacts, test fixtures, snapshots, container layers/volumes/caches được inventory.
- [ ] Warehouse/raw landing, BI exports, CSV/PDF/Office, storage versions được inventory.
- [ ] Backups/DR regions/accounts và restore sandboxes có copy owners.
- [ ] SaaS/vendors/subprocessors, AI prompts/embeddings/OCR/summaries có lineage.
- [ ] External/offline recipient copies được ghi residual/evidence quality theo scope.
- [ ] Unknown cloud regions, inaccessible sources, unsupported parsers có owner và follow-up.

### C. Purpose, classification decisions và controls

- [ ] Mọi sensitive field mới có approved classification decision theo owner/category/version.
- [ ] Từng use case có purpose-to-field necessity và lower-data alternative review.
- [ ] Finance/reporting không nhận raw contact không cần; producer-side projection đúng.
- [ ] Support masked view che raw data **trước network output**, không chỉ UI.
- [ ] Shipping raw access bị giới hạn theo assigned task/tenant/purpose.
- [ ] IAM/ABAC, DB RLS và column grants/views được kiểm theo effective roles.
- [ ] New external recipient cần approved field contract/region/retention/processor authority.
- [ ] API input strict allowlist, không mass assignment/unknown fields silent accept.
- [ ] JSON/CSV/Office/PDF final output được kiểm actual bytes và parser coverage.
- [ ] Broker producer event schema có consumer-specific field minimization.
- [ ] Retry/DLQ và historical replay không bypass current restrictions.
- [ ] KMS/encryption key/decrypt roles được test; encryption không thay need-to-know.
- [ ] DLP/masking obligations được binding tới actual PEP, không chỉ matrix color.
- [ ] Classification không tự ghi retention hoặc xóa các current holds/restrictions.

### D. Lifecycle, third-party và restoration

- [ ] Retention rule/trigger theo record/field type, không suy TTL từ sensitivity.
- [ ] Invoice/evidence cần giữ có current records/legal hold authority và scope.
- [ ] Contact hết purpose được restrict/delete theo approved decision mà không phá invoice.
- [ ] Source-to-copy deletion propagation có per-target ack/applied/verified states.
- [ ] `DELETE_REQUESTED` không bị coi là globally verified erasure.
- [ ] Backup/DR có retention/immutability, approved region, KMS/IAM scopes và recovery owner.
- [ ] Restore từ historical snapshot áp current classification/IAM/deletion ledger trước serving.
- [ ] Old CDC/message replay không thể ghi đè deletion watermark mới hơn.
- [ ] Sandbox/DR/test copies phát sinh có owner, isolation và cleanup/disposition scope.
- [ ] Vendor offboarding có OAuth/webhook/ETL/revocation tests và source→recipient copy review.
- [ ] AI derived assets và vendor logs có purpose/retention/recipient agreement, no-training được xét riêng.
- [ ] Offline copies/provider attestations được ghi loại chứng cứ, không “all erased” vượt scope.

### E. CI, release gate, monitoring và evidence

- [ ] Release CI schema diff phát hiện new/renamed/nested fields chưa approved classification.
- [ ] Trusted validator không cho untrusted PR tự đổi rules để pass.
- [ ] Synthetic fixtures có provenance, production-derived exception phải riêng/được duyệt.
- [ ] Untrusted CI không có production DB/KMS/backup raw access.
- [ ] Logs/metrics/alerts/CI artifacts không chứa raw PII/live credentials.
- [ ] DLP/scanner có FP/FN tests, parser coverage và sensor heartbeat.
- [ ] Actual PEP deployed matrix/policy version khớp approved version cho affected routes.
- [ ] Positive/negative tests bao phủ actor, tenant, field, purpose, recipient, time và export.
- [ ] Canary/rollback tests bảo đảm old grants, raw entity serialization không tái xuất hiện.
- [ ] Object/public link permissions được kiểm effective access, không chỉ tag/ACL config.
- [ ] KPIs có denominators độc lập cho fields, flows, PEPs, copies và unknowns.
- [ ] Findings phân biệt blocked attempts, actual exposures, drift, retention gaps và unknown coverage.
- [ ] Exceptions có independent approver, exact scope, expiry, compensating controls và retest.
- [ ] Audit package có decision/rule/owner/schema/PEP versions, scoped effective evidence.
- [ ] No-go blockers đã được triage và sửa; không dùng spreadsheet completion thay production tests.
- [ ] GO/CONDITIONAL/BLOCK verdict được phê duyệt, có scope và residual owners rõ.
- [ ] Sau release có drift detection khi schema/owner/vendor/region/processor/retention thay đổi.
- [ ] STEP_4 chỉ tạo nội dung và kiểm file; Content QA học thuật STEP 6 và production validation thực tế phải được thực hiện trong quy trình riêng.

## 42. Tổng kết

**“Đã có classification matrix”** trong checklist production không có nghĩa “đã tạo ra bảng nhãn”. Đó là khẳng định **có thể kiểm toán và kiểm thử** rằng dữ liệu trong release scope đã được kiểm kê, có **category và sensitivity phù hợp, owner, provenance, schema/decision/policy version, control obligations**, và được đối chiếu với **purpose-to-field necessity, access, retention, deletion/hold và copy lineage**.

Điều kiện quan trọng nhất là **matrix được áp tại những điểm dữ liệu được thu, xử lý, đọc, xuất, sao chép và khôi phục**, không chỉ ở repository/catalog. Một API gửi raw phone dù có nhãn RESTRICTED, một old backup phục vụ dữ liệu đã xóa, hoặc một vùng/vendor không có coverage đều phải phản ánh vào **go/no-go**. Control pass trong scope nào chỉ được công bố trong scope đó; những chỗ chưa quan sát phải còn **UNKNOWN/PARTIAL có owner, risk và remediation**, không được dùng “100% approved rows” để che lấp.

**Production readiness thực sự = approved classification matrix + đúng phạm vi dữ liệu và bản sao + purpose/handling decisions + effective PEP tests + lifecycle restrictions + version/coverage evidence + trách nhiệm vận hành sau release.**











