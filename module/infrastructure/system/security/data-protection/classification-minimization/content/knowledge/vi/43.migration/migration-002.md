# Legacy label mapping: chuyển đổi nhãn phân loại dữ liệu cũ sang taxonomy mới an toàn

**Legacy label mapping** là quá trình **giải thích và ánh xạ những nhãn dữ liệu đã được dùng trong hệ thống cũ** (legacy systems) sang taxonomy, metadata và chính sách hiện hành mà **không làm sai ngữ nghĩa bảo mật, mục đích xử lý, quyền truy cập, thời hạn lưu giữ hoặc trạng thái dữ liệu đã bị hạn chế**. Đây không chỉ là thao tác đổi chuỗi `CONF` thành `CONFIDENTIAL`. Một nhãn cũ như `PRIVATE` có thể đồng thời diễn đạt “không chia sẻ ra ngoài”, “dữ liệu khách hàng” hoặc “chỉ đội vận hành xem”, trong khi mô hình mới cần những quyết định độc lập theo **mức độ nhạy cảm, loại dữ liệu, purpose, recipient, retention và control obligations**.

Bài thuộc chương **Migration** của dịch vụ `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, chuyên về thiết kế chính sách phân loại và tối thiểu hóa dữ liệu trong toàn bộ vòng đời: **kiểm kê, nhãn nhạy cảm, phạm vi thu thập/xử lý/chia sẻ, masking, retention, xóa dữ liệu và bảo vệ logs, backups, copies, dữ liệu thử nghiệm**. Do đó việc mapping phải xét cả **nhãn gốc**, **nguồn và mức độ tin cậy của nhãn**, **từng field/record/copy**, và **quy tắc thực thi mới** ở API, DB, event, warehouse, SaaS và restore.

> **Nguyên tắc:** Không có bản đồ một-một đã được chứng minh thì **không tự hạ nhãn về PUBLIC/INTERNAL hoặc gỡ masking, retention hay quyền hạn**. Khi legacy label không rõ, trùng nghĩa hoặc đã bị thay đổi theo thời gian, phải **giữ cơ chế bảo vệ an toàn đã có trong phạm vi khả thi, đưa vào REVIEW/UNKNOWN có chủ sở hữu**, và chỉ cho phép chuyển sang trạng thái được duyệt sau khi có bằng chứng ngữ nghĩa. Mapping là một **quyết định quản trị có phiên bản và bằng chứng**, không phải hàm replace string bất biến cho mọi nguồn.

**Mục tiêu học tập:** Người học phân biệt label/level/category/purpose/retention và control; kiểm kê dữ liệu và nguồn gắn nhãn cũ; thiết kế mapping theo context, phiên bản và mức độ tin cậy; xử lý one-to-one, many-to-one, one-to-many và no-match; xác định precedence và nguyên tắc tránh hạ bảo vệ; xây migration manifest, mapping registry, data contracts và pipeline dual-read/dual-write; bảo đảm không mất quyền/retention/deletion trong cutover/rollback; triển khai ví dụ YAML, JSON, PostgreSQL SQL, Java/Spring Boot và Mermaid; đo coverage/drift, viết negative tests, thực hành case study và checklist.

**Giới hạn:** Mức nhãn `PUBLIC / INTERNAL / CONFIDENTIAL / RESTRICTED`, mã category, tên hệ thống, yêu cầu kiểm toán, timestamps và đường xử lý trong các ví dụ đều **giả định để học tập**. Không tự coi các mức có quan hệ thứ tự hay nghĩa vụ pháp lý giống nhau trong mọi doanh nghiệp. Khi triển khai phải dùng taxonomy, authority, retention schedule và hợp đồng thực đã được phê duyệt. Mẫu code minh họa không phải security control production hoàn chỉnh; bước Content QA chuyên môn của quy trình nằm ở STEP 6, không thực hiện trong nhiệm vụ STEP_4 này.

## 1. Vì sao chuyển nhãn cũ là một bài toán bảo vệ dữ liệu?

Những hệ thống tồn tại lâu năm có thể ghi nhãn theo nhu cầu địa phương: `PUBLIC`, `STAFF_ONLY`, `PRIVATE`, `PII`, `PCI`, `FINANCE`, `SENSITIVE`, `MASKED`, `ARCHIVE`, `GDPR`, `DO_NOT_SHARE`. Dữ liệu đó được tái sử dụng qua microservices, database views, CDC/Kafka, object storage, BI, logs và SaaS; mỗi nơi có thể hiểu nhãn khác nhau.

Một thao tác migration thiếu kiểm soát có thể gây ra:

1. **Hạ nhãn:** `PRIVATE` cũ được hiểu thành `INTERNAL` dù chứa live tokens hoặc contact.
2. **Sai category:** nhãn `FINANCE` được chuyển thẳng thành mức `CONFIDENTIAL`, làm mất thông tin record cần retention riêng.
3. **Sai quyền:** ACL legacy cho Support bị thay bằng group-wide access mới; raw field từ đó lộ qua API.
4. **Mất purpose:** dữ liệu thu cho shipping được coi hợp lệ để dùng cho marketing/reporting.
5. **Mất hold:** field `LEGAL_HOLD` bị xử lý như một level classification nên cleanup chạy sai.
6. **Sai granularity:** label ở bảng/collection được apply tràn sang field không liên quan hoặc ngược lại.
7. **Sai thời gian:** mapping v2 được dùng để giải nghĩa event thực sự phát dưới quy tắc v0.
8. **Nhầm trạng thái vật lý:** nhãn `ENCRYPTED` được dùng để suy rằng dữ liệu không còn cần bảo vệ.
9. **Copy drift:** primary được remap nhưng search index, backup, CDC và vendor vẫn giữ nhãn cũ.
10. **Data resurrection:** old snapshot phục hồi label/permission cũ và raw contact đã bị xóa.
11. **Sai monitoring:** dashboard báo 100% labels migrated nhưng có unobservable regions hoặc unsupported documents.
12. **Không còn truy vết:** migration ghi đè raw label mà không lưu decision mapping và provenance.

Vì thế cần coi mapping như một **migration dữ liệu + policy semantics + enforcement**, không chỉ sửa enum trong database.

## 2. Phân biệt các khái niệm thường bị dồn vào một nhãn

| Thuộc tính | Câu hỏi | Ví dụ | Hành động sai cần tránh |
| --- | --- | --- | --- |
| **Classification level** | Cần mức bảo vệ nào? | `RESTRICTED`. | Tự suy category/retention từ level. |
| **Data category** | Đây là loại dữ liệu gì? | `PERSONAL_CONTACT`, `FINANCIAL_RECORD`, `CREDENTIAL`. | Dùng category như quyền chia sẻ. |
| **Purpose** | Dùng cho hoạt động gì? | `SHIPMENT_FULFILLMENT`. | Coi label “internal” là đủ mọi purpose. |
| **Access/handling control** | Ai được xem, mask, export? | `MASK_PHONE`, `NO_EXTERNAL_SHARE`. | Xóa control sau khi chuyển level. |
| **Retention rule** | Vì sao và đến khi nào giữ? | `INVOICE_RECORD_SCHEDULE_REF`. | Đặt cùng TTL cho phone và invoice. |
| **Legal/security hold** | Có lệnh giữ với scope/thẩm quyền nào? | `HOLD_CASE_REF`. | Biến hold thành level hoặc bỏ qua khi delete. |
| **Processing role** | Controller/processor/subprocessor/recipient nào? | `OCR_VENDOR_PROCESSOR`. | Tưởng internal label cho phép vendor dùng rộng. |
| **Lineage/copy status** | Dữ liệu từ đâu, copy nào, đã disposition chưa? | `WAREHOUSE_RAW_COPY`. | Migration primary là đủ toàn bộ. |
| **Data quality/confidence** | Nhãn dựa evidence nào? | `HIGH_CONFIDENCE_MANUAL`. | Coi ML guess là approval. |
| **Lifecycle/disposition state** | Có bị xóa/hạn chế/hold? | `DELETED_FIELD_V11`. | Xem `DELETED` như category hoặc level. |

Một record có thể mang đồng thời:

```text
asset       = orders.delivery_phone
category    = PERSONAL_CONTACT
sensitivity = RESTRICTED
purpose     = SHIPMENT_FULFILLMENT
access      = ASSIGNED_SHIPPING_ONLY
output      = MASK_FOR_SUPPORT
retention   = CONTACT_PURPOSE_BOUND_POLICY
hold        = NONE (as authoritative current state)
lifecycle   = ACTIVE / RESTRICTED / DELETE_APPROVED
```

**Mapping label không nên xóa các chiều khác.** Nếu schema mới hỗ trợ nhiều chiều, đừng ép mọi metadata vào một enum `security_level`.

## 3. Nhãn là nhận định có nguồn, không phải chân lý tự thân

Các nguồn nhãn thường có thẩm quyền khác nhau:

- **Data owner/steward approved label:** được duyệt theo asset/field/schema/purpose, có version.
- **System-specific label:** do legacy app gắn, có thể đúng trong một domain nhưng mơ hồ ở nơi khác.
- **Imported partner tag:** do bên ngoài cung cấp, cần trust boundary/contract review.
- **DLP/ML prediction:** dự đoán dựa nội dung/pattern, có confidence/coverage, không tự là approved classification.
- **File/document metadata:** Office/Cloud sensitivity label, tag hoặc object metadata có thể bị copy/đổi.
- **User-entered tag:** có thể bị spoof hoặc cố tình hạ mức.
- **Inherited/container label:** cấp bảng/bucket có thể là floor, không mô tả mọi field riêng.
- **Current authoritative restriction/hold:** quyết định có hiệu lực hiện hành, có thể mới hơn mọi bản sao nhãn cũ.

Không chấp nhận `clientRequest.label="PUBLIC"` làm nguồn quyền export. Một attacker có thể đổi nhãn trước khi publish hoặc gửi message thẳng broker bỏ qua app classifier.

## 4. Taxonomy cũ và mới: mapping phải có ngữ nghĩa

Một taxonomy có thể **đơn chiều** (các levels) hoặc **đa chiều** (sensitivity × category × purpose × permitted action).

### Ví dụ giả định về hai hệ nhãn

| Legacy source | Nhãn gốc | Ý nghĩa được ghi trong tài liệu cũ | Vì sao không map tự động toàn cục |
| --- | --- | --- | --- |
| `legacy-crm` | `PRIVATE` | Người dùng và Support xem ở case hợp lệ. | Có thể gồm contact, support notes, tokens. |
| `billing-core` | `FINANCE` | Chứng từ và trạng thái thanh toán. | Là category/purpose, không đủ level. |
| `ticket-saas` | `SENSITIVE` | Nội dung nên ẩn khỏi guest. | Có thể chứa secrets/incident evidence. |
| `warehouse-v1` | `INTERNAL` | Report do nhân viên xem. | Trạng thái recipient không nói raw data category. |
| `ops-logging` | `DEBUG` | Log có thể dùng khi cần hỗ trợ. | Là runtime mode, không phân loại dữ liệu. |
| `shared-drive` | `PUBLIC` | Link được chia sẻ trong nhóm dự án. | “Public” có thể chỉ internal group, không anonymous public. |
| `archive-system` | `KEEP` | Không chạy cleanup tự động. | Có thể là retention/hold flag, không phải sensitivity. |
| `payments-v1` | `PCI` | Dữ liệu liên quan thanh toán. | Cần xác định chính xác category/controls, không suy field nào là secret. |

**Chỉ có thể map trực tiếp khi equivalence đã được xác nhận** về meaning, scope và phiên bản source. Hai hệ thống dùng cùng chuỗi `PRIVATE` chưa chắc có cùng ngữ nghĩa.

### Ví dụ target taxonomy đa chiều

```yaml
classification:
  sensitivity: RESTRICTED
  categories:
    - PERSONAL_CONTACT
  permitted_purposes:
    - SHIPMENT_FULFILLMENT
  controls:
    - MASK_FOR_SUPPORT
    - NO_RAW_ANALYTICS
    - APPROVED_RECIPIENT_ONLY
  retention_policy_ref: contact_purpose_bound_retention
  classification_decision_ref: data_steward_approved_v4
```

Đây là **mẫu metadata**; không nên gán `permitted_purposes` hoặc retention cho mọi trường cùng category nếu activity/record scope khác.

## 5. Kiểm kê legacy trước khi định nghĩa bảng mapping

Trước khi transform, cần **khám phá tất cả nhãn và các nơi chúng có thể tồn tại**:

1. **Source systems**: database, object storage, file shares, SaaS, ETL, services, offline archives.
2. **Mọi biến thể label**: enum, integer code, JSON key, header, protobuf field, filename prefix, spreadsheet cell, object tag.
3. **Tần suất theo tenant/asset/version**: bao nhiêu records/fields/copies dùng label này?
4. **Nghĩa lịch sử**: version ứng dụng/tài liệu, ngày bắt đầu, thay đổi thuật ngữ trong quá khứ.
5. **Granularity**: table/row/field/document/attachment/message/derived index.
6. **Data category/provenance**: client input, trusted classifier, ML, external sender, manual review.
7. **Mục đích và recipients**: ai thực tế xử lý, export, chia sẻ hoặc giữ dữ liệu?
8. **Current effective permissions**: roles, RLS/ABAC, column grants, KMS, API/workflow.
9. **Retention/hold/deletion ledger**: triggers, known current restrictions, legal/incident evidence.
10. **Copy lineage**: CDC, backups, search, cache, warehouse, logs, CI, third-party copies, versioned objects.
11. **Migration ownership**: source owner, target steward, policy approver, PEP engineer, QA/auditor.
12. **Coverage gaps**: unknown source regions, encrypted/unsupported files, historical snapshots, vendor-only copies.

**Tuyệt đối không suy inventory đầy đủ từ một query `SELECT DISTINCT label` ở production primary**: trường nằm trong nested payload, document, API response hay cold backup có thể không được đếm. Số liệu cần denominator theo systems/assets/copies và ghi unknown paths.

## 6. Quản lý nhãn gốc như evidence có version

Cần lưu tối thiểu **raw label string hoặc code** theo cách không chứa PII, nhưng bản thân một số label tự do có thể chứa tên người, ticket hoặc token. Hãy xem xét **code-based allowlist, canonical reference và restricted raw evidence**, không đưa nguyên untrusted label text vào metrics/tickets.

Metadata hữu ích:

| Trường | Mục đích |
| --- | --- |
| `legacy_system_ref` | Nguồn và trust domain gắn nhãn. |
| `legacy_taxonomy_version` | Phiên bản ý nghĩa của label. |
| `legacy_label_code` | Mã/canonical ref, chưa là approved target. |
| `original_label_evidence_ref` | Nơi giữ chứng cứ raw restricted khi cần. |
| `asset_ref`, `field_path`, `schema_version` | Đúng đối tượng được gắn nhãn. |
| `observed_at`, `effective_at` | Khi thấy label và khi nó có ý nghĩa. |
| `label_provenance` | Manual/source policy/ML/imported/user-supplied. |
| `actor/source_signature_ref` | Issuer đáng tin và integrity. |
| `content_assessment_ref` | Bằng chứng kiểm category với quyền thích hợp. |
| `copy_or_record_version_ref` | Tránh đánh nhãn sai version/backup copy. |
| `migration_batch_ref` | Theo dõi từng lần transform và rollback. |
| `coverage_ref` | Mức quan sát đủ hay partial. |

Một mapping decision phải có thể **tái hiện từ source label/version/context và target policy version**. Nếu lưu mỗi target label và ghi đè old label, quá trình audit/rollback có thể không còn chứng cứ để giải thích.

## 7. Canonicalization: chuẩn hóa ký tự mà không xóa nghĩa

Hệ thống cũ có thể chứa `" private "`, `"PRIVATE"`, `"Private"`, `"pRiVaTe"`, mã `001`, tiếng Việt `"Nội bộ"`, hoặc Unicode có dấu kết hợp. Có thể chuẩn hóa để lookup, nhưng cần lưu ý:

- **Chỉ chuẩn hóa theo rule được duyệt cho từng source/taxonomy version**, không global lower-case trên mọi free-text label.
- Xác định **Unicode NFC/NFKC** phù hợp; NFKC có thể gộp những biểu diễn từng mang ý nghĩa riêng.
- Trim whitespace/normalize separators chỉ khi không tạo **collision** giữa hai mã khác nghĩa.
- Numeric label `01` khác `1` nếu source quy ước có leading zero; không parse integer tùy tiện.
- Ngôn ngữ địa phương và case folding có thể làm đổi nghĩa; phải có regression fixtures.
- Label nullable/empty/unknown không được quy về PUBLIC.
- Dữ liệu parser không hỗ trợ (encrypted archive, custom code) phải ở **UNKNOWN**.
- Không dùng regex trên raw label để suy cơ sở pháp lý/hold.
- Bảng alias/canonical ID nên **versioned** và có collision tests, không sửa âm thầm.

### Ví dụ collision nguy hiểm

```text
source A, taxonomy v1: "INT" = "Internal employee visibility"
source B, taxonomy v3: "INT" = "Incident containment"
unsafe global mapping: INT -> INTERNAL
safe key: (source_ref, taxonomy_version, canonical_code, context)
```

**Quy tắc lookup không chỉ dựa chuỗi label**. Cùng một tag có thể hợp lệ với nhiều data categories/owners và cần bảng quyết định có context.

## 8. Các kiểu mapping: 1–1, nhiều–1, 1–nhiều và không xác định

| Kiểu | Ví dụ | Điều kiện áp dụng |
| --- | --- | --- |
| **Exact equivalence (1–1)** | `PUB_WEB` → `PUBLIC`. | Cùng semantics và phạm vi chia sẻ được chứng minh. |
| **Alias many→one** | `INTERNAL_STAFF`/`STAFF` → `INTERNAL`. | Mỗi alias được xác nhận cùng protection obligations. |
| **Split 1→many dimensions** | `PII_PRIVATE` → `RESTRICTED` + `PERSONAL_CONTACT` + access rules. | Có evidence category/purpose/record scope. |
| **Context-dependent split** | `PRIVATE` (CRM contact vs incident token). | Dựa asset/field/source/schema, không default vào level thấp. |
| **Merge categories** | `PHONE` và `ADDRESS` → `PERSONAL_CONTACT`. | Giữ subtype nếu retention/access cần phân biệt. |
| **Deprecated label** | `MASKED` từng là output-state. | Không coi masked thành loại dữ liệu hoặc hạ sensitivity. |
| **Incompatible semantics** | `KEEP_FOREVER` vs retention policy hiện hành. | Đưa review; không chuyển thành hold vô thời hạn. |
| **Unknown/unmapped** | `X99` không tài liệu/evidence. | Quarantine/restrict; owner review. |
| **Conflict** | Một asset có `PUBLIC` và `RESTRICTED` từ nguồn khác. | Resolve authority/time/field; không lấy “nhãn cuối”. |
| **Forbidden downgrade** | `CREDENTIAL` → `INTERNAL` không approval. | Reject mapping và mở finding. |

**Mapping không phải luôn là một hàm có một đầu ra.** Một nhãn có thể mở thành **nhiều chiều metadata**, có conditional rules, hoặc cần **manual adjudication** khi evidence thiếu.

## 9. Mức nhạy cảm là một trục; không phải toán tử chữa mọi xung đột

Nhiều tổ chức có thứ tự ví dụ:

```text
PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED
```

Trong taxonomy như vậy có thể lấy **protection floor** khi gặp nhiều label khác nhau, nhưng cần hiểu:

- **Chỉ được áp thứ tự khi tổ chức thật đã định nghĩa level lattice/precedence.**
- Mức cao nhất là **biện pháp tạm thời tránh hạ bảo vệ**, chưa xác định đúng category/purpose/retention.
- Hai nhãn `PCI` và `PERSONAL_CONTACT` không nhất thiết nằm cùng trục; không thể so bằng ordinal.
- `LEGAL_HOLD` và `NO_EXTERNAL_SHARE` không phải level để dùng `max()`.
- Ghép nhiều field thành bundle cần bảo vệ **mức phù hợp với thành phần nhạy cảm nhất** cho toàn bundle, nhưng quyền khi truy cập có thể tách field.
- Hạ sensitivity/declassification phải có **authority, proof and downstream copy review**, không tự động do user edit hoặc masking UI.
- Không để “fallback=RESTRICTED” biến thành giữ dữ liệu vô hạn hay mọi người được xem; vẫn cần minimization/retention.

### Hai câu hỏi độc lập

1. **Phải bảo vệ như thế nào?** Category, sensitivity, handling restrictions.
2. **Có được xử lý dữ liệu này cho mục đích này không?** Necessity, actor, recipient, time, retention, legal basis/hold.

Một target label đúng mức nhạy cảm vẫn có thể **sai purpose** nếu raw contact được dùng cho BI khi chỉ được duyệt fulfillment.

## 10. Ma trận mapping minh họa cho thương mại điện tử

Giả sử có bốn hệ cũ: CRM, billing, helpdesk, logging. Đây là **quyết định ví dụ sau review**, không phải nghĩa mặc định cho các nhãn trong thực tế.

| Nguồn/version | Label cũ | Ngữ cảnh field | Target level/category | Disposition |
| --- | --- | --- | --- | --- |
| CRM v1 | `PUB_WEB` | Published product description. | PUBLIC / PRODUCT_CONTENT. | Direct, cần control test. |
| CRM v1 | `PRIVATE` | `customer.delivery_phone`. | RESTRICTED / PERSONAL_CONTACT. | Contextual, steward approval. |
| CRM v1 | `PRIVATE` | `customer.support_note`. | RESTRICTED candidate / FREE_TEXT. | Review content/coverage. |
| CRM v1 | `PRIVATE` | `customer.auth_token`. | RESTRICTED / CREDENTIAL. | Strong restriction, key/incident review. |
| Billing v2 | `FINANCE` | `invoice_ref`/`amount_minor`. | CONFIDENTIAL / FINANCIAL_RECORD. | Keep retention policy separate. |
| Billing v2 | `KEEP` | Invoice preservation state. | Not a level; retention/hold ref review. | Do not map to PUBLIC or generic RETAIN. |
| Helpdesk v3 | `AGENT_ONLY` | Ticket case notes. | RESTRICTED candidate / SUPPORT_FREE_TEXT. | Needs field/record scope. |
| Helpdesk v3 | `MASKED` | UI display flag, source raw still exists. | Not a data class; output obligation. | Preserve raw sensitivity. |
| Logging v1 | `DEBUG` | Request body with token-like content. | UNKNOWN until assessed; restricted handling. | Do not infer internal-safe. |
| Warehouse v1 | `INTERNAL` | `raw_delivery_phone`. | RESTRICTED / PERSONAL_CONTACT. | Detect legacy under-classification. |
| Storage v2 | `PUBLIC` | Signed link meant for partner only. | Determine actual data category/recipient. | Label semantics conflict; review. |
| Unknown source | `X99` | Unrecognized nested document. | UNKNOWN / UNKNOWN. | Restrict/quarantine and investigate. |

**Mục đích của bảng không phải “remap càng nhiều record càng tốt”**. Đơn vị thành công phải là **đúng ngữ nghĩa, không thiếu controls và có đủ evidence ở từng scope**.

## 11. Mapping rule cần điều kiện, precedence và trạng thái rõ

Một rule đầy đủ thường chứa:

- `rule_ref`/`mapping_version` và trạng thái DRAFT/APPROVED/RETIRED.
- **Match**: source system, taxonomy version, canonical code, asset/data category, schema/field/path, tenant/record context, valid time.
- **Authority**: issuer/provenance và approved data steward, security/privacy khi cần.
- **Transform**: target sensitivity, categories, purpose/recipient constraints, control refs, retention mapping ref.
- **Constraints**: no automatic downgrade, legal-hold preservation, current deletion ledger precedence.
- **Decision**: AUTO_APPLY, APPLY_WITH_REVIEW, QUARANTINE, REJECT.
- **Priority and specificity** được duyệt để tránh random order.
- **Effective_from/until** để replay historical events đúng mapping.
- **Evidence/coverage**: data catalog/contract/test refs; unknown/unsupported paths.
- **Rollback metadata**: old label ref/decision ref và per-copy versions, không tái cấp quyền cũ.

### Quy tắc xếp ưu tiên minh họa

1. **Current authoritative deletion/restriction/hold** bảo vệ lifecycle, không bị mapping ghi đè.
2. **Explicit approved field+source+taxonomy version rule** trước rule cấp container.
3. **Approved record/context-specific decision** trước default category rule.
4. **Trusted source classification** trước untrusted user-supplied/imported claim.
5. Khi nhiều rule hợp lệ nhưng target obligations không tương thích, **CONFLICT/REVIEW**, không chọn thứ tự ngẫu nhiên.
6. Khi thiếu match, **UNKNOWN_RESTRICTED_REVIEW**; không default public.
7. Sau reclassify có approval, **propagate controls và reconcile copies**, không đơn thuần đổi tag.

Các thứ tự trên là thiết kế governance mẫu; production phải có một **policy decision semantics** được phê duyệt và test cho tình huống không thể so sánh.

## 12. Quyết định mapping theo cấp field, record, document và copy

Một database có thể lưu nhãn ở bảng `orders=INTERNAL` nhưng field `delivery_phone` cần Restricted, `invoice_ref` có retention khác, `support_note` có free text khó tự phân loại.

**Các ngưỡng granularity:**

| Cấp | Công dụng | Rủi ro nếu chỉ dùng cấp đó |
| --- | --- | --- |
| Field/path | Nhãn theo `orders.delivery_phone`, nested JSON. | Thiếu row context/purpose của chính field. |
| Record | Một ticket chứa attachment nhạy cảm. | Các field có retention/access khác bị gộp. |
| Table/dataset | Floor cho toàn kho dữ liệu. | Không phân biệt raw vs masked views. |
| File/document | Mixed PDFs, Excel hidden sheets, OCR text. | File name/tag không phản ánh mọi content. |
| Object/version | Backup/export và từng generation. | Cùng key mới có thể che old version còn nhạy cảm. |
| Event/message | Schema/payload/consumer. | Topic ACL không hiểu field/purpose. |
| Derived artifact | Search index, embedding, preview, summary. | Derived không tự anonymous hay xóa cùng source. |
| Replica/backup | Copy ở region/vendor/DR. | Nguồn đã remap nhưng old snapshots còn nhãn cũ. |

**Không dùng một phép downgrade cấp table để áp lên field Restricted**. Label inheritance thường tạo **protection floor**, còn field-level exception phải có authority và semantics riêng.

## 13. Bất biến an toàn cần giữ trước khi viết code

```text
A. Legacy label string alone never grants new access or export authority.
B. Unknown/conflicting provenance never silently maps to PUBLIC.
C. Mapping version and source taxonomy version must be reproducible.
D. Source label evidence is preserved without creating raw PII logs.
E. Classification/category/purpose/retention/hold are distinct dimensions.
F. Explicit approved field rules outrank unapproved broad defaults.
G. No automatic downgrade without authority and effective controls.
H. Current deletion/restriction decisions survive old snapshots and replays.
I. Migration status != successful deployment of every PEP.
J. Metadata mapping cannot create new raw downstream copies by itself.
K. Sensitive event/export/API contracts are checked on actual output.
L. Every target copy has a lineage/disposition and coverage state.
M. Dual-read and rollback cannot re-enable stale permissions.
N. Provider ACK and a zero-error batch do not prove complete migration.
O. Closure states verified scope, unknowns, owners and residual risk.
```

### Tiêu chí migration đúng

Một migration đạt khi **đúng ý nghĩa classification, không bỏ sót các chiều quản trị**, target PEP dùng đúng policy version và **người dùng/consumer chỉ tiếp cận dữ liệu theo quyền/purpose được duyệt**; các bản sao không quan sát được có owner. Chỉ viết xong nhãn mới lên một table mà chưa test endpoint, event, restore và retention **không đủ**.

## 14. Kiến trúc end-to-end: từ legacy label đến quyền thực tế

```mermaid
flowchart TD
    INV["Source inventories / original label observations"] --> NORM["Per-source canonicalization and provenance checks"]
    HIST[("Legacy taxonomy versions and semantics")] --> NORM
    NORM --> ENGINE["Versioned context-aware mapping evaluator"]
    APPR[("Approved target taxonomy / rules / exceptions")] --> ENGINE
    CAT[("Trusted category, purpose, asset field catalog")] --> ENGINE
    LED[("Current retention, legal hold and deletion ledger")] --> ENGINE
    ENGINE --> DEC{"Mapping decision"}
    DEC -- "Unambiguous approved" --> TARGET["Target classification + category + obligations"]
    DEC -- "Conflict/unknown" --> HOLD["Restricted review queue / no automatic downgrade"]
    TARGET --> REG[("Decision registry and provenance")]
    REG --> FAN["Outbox / reconciler for dependent controls"]
    FAN --> API["API / UI projection and masking"]
    FAN --> DB["DB/IAM/RLS/column controls"]
    FAN --> EVENTS["Broker/CDC/schema consumers"]
    FAN --> COPIES["Warehouse/search/cache/storage/SaaS"]
    FAN --> REST["Restore and replay policy gates"]
    API --> VERIFY["Effective negative access/output tests"]
    DB --> VERIFY
    EVENTS --> VERIFY
    COPIES --> VERIFY
    REST --> VERIFY
    VERIFY --> REPORT["Coverage, drift, residual ownership"]
```

**Hai cột mốc không đồng nhất:**

1. **Metadata mapped**: target classification/category/obligations đã được ghi có quyết định.
2. **Effective controls verified**: mọi điểm thực thi được inventory trong scope có deploy/apply/test; dữ liệu không rò ở API, event, exports hoặc restore.

Không nên đổi hệ thống sang chế độ “target labels are authoritative” ngay sau cột mốc 1 nếu PEP/consumer vẫn dùng nhãn cũ theo ý nghĩa khác.

## 15. RACI và các quyền phê duyệt

| Vai trò | Trách nhiệm chính | Rủi ro nếu tự quyết tất cả |
| --- | --- | --- |
| **Data governance/policy owner** | Target taxonomy, mapping standards, review gates. | Tự hạ level mà không xem impact thực tế. |
| **Legacy system owner** | Mô tả meaning history, label issuer, schema/copy inventory. | Coi internal tag là approved business purpose. |
| **Data steward/data owner** | Field category, necessity, context-specific target decision. | Bỏ qua actual PEP/grant effects. |
| **Privacy/legal/records** | Retention, subject rights, contractual/hold basis khi áp dụng. | Dùng level mới thay retention/hold review. |
| **Security/IAM** | Protection floor, rights, masking, tenant and recipient policies. | Chỉ kiểm config mà không thử effective access. |
| **Application/platform engineer** | Adapter, schema contracts, mapping job, dual-write/outbox. | Thay raw metadata mà không có approved decision. |
| **Data platform/BI owner** | CDC, warehouse/search/index lineage and propagation. | Xem primary table migrated là toàn bộ. |
| **Vendor/procurement owner** | External processors/regions/copy attestations and exits. | Chấp nhận “all copies mapped” từ 1 certificate chung. |
| **Auditor/independent reviewer** | Completeness, negative tests, evidence, conflict resolution. | Đọc raw dữ liệu không cần và làm tăng copy risk. |

### Phân tách nhiệm vụ

- Người viết mapping rules **không đồng thời tự approve và tự xác minh** các rule hạ mức nhạy cảm hoặc mở access.
- Data owner có thể phê duyệt category, nhưng thay quyền KMS/DB phải qua security authority.
- Exception hoặc manual override phải có **time-bound actor/asset/recipient scope**, approval và lý do.
- Một change ở **target taxonomy** kéo theo review ở **mapping rules, policy-as-code, field contracts, PEPs và historical interpretation**.

**Migration không chỉ là dự án database của engineering**. Nó thay đổi ý nghĩa quyền, vì thế cần business/data security/records owner tham gia theo rủi ro.

## 16. Approval cho downgrade, merge và ambiguity resolution

### Đặc biệt cần review khi

1. Target sensitivity thấp hơn protection floor hợp lệ của source.
2. Mapping xóa `NO_EXPORT`, `MASKED`, `LEGAL_HOLD` hoặc audit obligation.
3. Many-to-one mapping **mất subtype** mà retention/recipient policy cần.
4. Source/target không cùng category semantics hoặc source label từng mang nghĩa khác nhau.
5. Mapping ảnh hưởng document mixed content hoặc high-risk fields.
6. Một field được declassify sau irreversible transformation (ví dụ aggregate/anonymize) nhưng **chưa có bằng chứng irreversibility**.
7. Legacy label do user/imported vendor gửi, không có verified provenance.
8. Quyền mới mở read, decrypt, external share, bulk export hoặc cross-tenant behavior.
9. Historical events/backup snapshots cần khôi phục đúng meaning ở time cũ.
10. Mapping có thể thay đổi disposition của bản sao lưu/hold.

### Quy trình exception có thể kiểm

```text
PROPOSED
  -> SEMANTICS_REVIEWED
  -> DATA_OWNER_APPROVED
  -> SECURITY_AND_RECORDS_REVIEW (if applicable)
  -> EXCEPTION_APPROVED_SCOPED
  -> RULE_VERSION_PUBLISHED
  -> DEPLOYED_TO_PEPS
  -> EFFECTIVE_TEST_VERIFIED
  -> EXPIRED / REVOKED / SUPERSEDED
```

- **Approval scope** tối thiểu: source/taxonomy version, asset/field/tenant context, target decision, actor/purpose/recipient và effective window.
- **Evidence**: taxonomy docs, content category assessment, prior controls and negative tests.
- **Expiry/review**: cần cho temporary override; không dùng `allow_override=true` vĩnh viễn.
- **Rollback**: phải giữ protection floor và current deletion decisions; không phục hồi nhãn cũ để hợp thức hóa quyền bị thu hồi.
- **No retrospective approval**: một exception tạo hôm nay không tự làm action trái policy tuần trước thành hợp lệ.

## 17. Mapping manifest YAML có tính quyết định và fallback an toàn

Mẫu dưới đây là **thiết kế policy-as-code**, không phải file được OPA, Spring Security hoặc một DLP product tự thực thi. Mọi nguồn authority và test phải tồn tại trong triển khai thật.

```yaml
legacy_label_mapping:
  mapping_set_ref: commerce_label_migration_v4
  target_policy_ref: data_classification_policy_v8
  status: APPROVED
  mapping_version: 4
  owner_ref: enterprise_data_governance
  approved_by_refs:
    - commerce_data_steward
    - security_classification_reviewer

  lookup:
    exact_source_system_required: true
    exact_legacy_taxonomy_version_required: true
    normalize_using_source_specific_alias_table: true
    field_schema_version_binding: true
    never_trust_client_supplied_label_as_authority: true

  decision_defaults:
    no_match: UNKNOWN_RESTRICTED_REVIEW
    ambiguous_rules: CONFLICT_REVIEW
    unsupported_source: COVERAGE_UNKNOWN
    missing_current_restriction_ledger: DO_NOT_SERVE
    automatic_downgrade: DENY
    drop_legacy_hold_or_retention: DENY
    new_external_recipient_without_contract: DENY

  rules:
    - rule_ref: crm_v1_public_product_description
      source_system_ref: legacy_crm
      legacy_taxonomy_ref: crm_labels_v1
      legacy_label_code: PUB_WEB
      field_schema_version_ref: product_schema_v1
      field_path: products.public_description
      output:
        sensitivity: PUBLIC
        categories:
          - PRODUCT_CONTENT
      decision: AUTO_APPLY_AFTER_PROVENANCE_CHECK
      evidence_ref: approved_product_visibility_review

    - rule_ref: crm_v1_private_shipping_contact
      source_system_ref: legacy_crm
      legacy_taxonomy_ref: crm_labels_v1
      legacy_label_code: PRIVATE
      field_schema_version_ref: order_schema_v12
      field_path: orders.delivery_phone
      output:
        sensitivity: RESTRICTED
        categories:
          - PERSONAL_CONTACT
        purpose_policy_ref: shipment_fulfillment_v3
        control_refs:
          - mask_for_support
          - assigned_shipping_raw_only
          - no_raw_reporting
        retention_policy_ref: contact_purpose_bound_v2
      decision: AUTO_APPLY_APPROVED_SCOPE
      evidence_ref: steward_review_contact_v2

    - rule_ref: billing_v2_finance_invoice
      source_system_ref: billing_core
      legacy_taxonomy_ref: billing_labels_v2
      legacy_label_code: FINANCE
      field_path: invoices.invoice_ref
      field_schema_version_ref: invoice_schema_v8
      output:
        sensitivity: CONFIDENTIAL
        categories:
          - FINANCIAL_RECORD
        retention_policy_ref: approved_invoice_retention
      decision: AUTO_APPLY_APPROVED_SCOPE
      evidence_ref: invoice_data_owner_decision_v3

    - rule_ref: legacy_keep_not_sensitivity
      source_system_ref: billing_core
      legacy_taxonomy_ref: billing_labels_v2
      legacy_label_code: KEEP
      field_path: invoices.retention_flag
      field_schema_version_ref: invoice_schema_v8
      output:
        sensitivity: UNDETERMINED
        hold_policy_ref: REVIEW_AUTHORITATIVE_HOLD
      decision: MANUAL_REVIEW_NO_AUTOMATIC_DELETE
      evidence_ref: legacy_retention_semantics_review

  required_propagation:
    - api_field_projection_and_masking
    - database_effective_grants
    - events_and_consumer_contracts
    - warehouse_search_cache_copies
    - external_export_and_saas
    - backup_restore_and_replay_gates

  acceptance:
    original_evidence_retained_in_restricted_registry: true
    decision_and_source_version_immutable: true
    negative_persona_and_export_tests: REQUIRED
    per_copy_reconciliation: REQUIRED
    all_unobservable_targets_have_owner: true
    no_production_raw_pii_in_audit: true
```

### Khi nào có thể auto-apply?

Chỉ khi **source/version/context/key match đúng**, output đã approved, **không có conflict**, giữ được current hold/restriction, và PEP target có kiểm chứng. Nhãn `PRIVATE` ở field khác hoặc source khác không được ăn theo rule `orders.delivery_phone`.

### Không đưa raw PII vào YAML

`field_path` là đường dẫn schema, không phải giá trị khách. Các refs phải opaque/managed; không nhúng email/phone, sample raw, bearer token hoặc access credentials vào mapping manifest/approval ticket.

## 18. JSON của một mapping decision và evidence

Một quyết định mapping cần thể hiện **match gì, authority nào, kết quả nào, điều gì chưa chắc**:

```json
{
  "decision_ref": "mapping_decision_demo_009",
  "mapping_set_ref": "commerce_label_migration_v4",
  "mapping_version": 4,
  "target_policy_ref": "data_classification_policy_v8",
  "source": {
    "system_ref": "legacy_crm",
    "taxonomy_version_ref": "crm_labels_v1",
    "legacy_label_code": "PRIVATE",
    "asset_ref": "orders",
    "field_path": "delivery_phone",
    "schema_version_ref": "order_schema_v12",
    "record_scope_ref": "approved_orders_scope_demo",
    "provenance_ref": "trusted_source_label_registry"
  },
  "target": {
    "sensitivity": "RESTRICTED",
    "categories": ["PERSONAL_CONTACT"],
    "purpose_policy_ref": "shipment_fulfillment_v3",
    "control_refs": [
      "assigned_shipping_raw_only",
      "mask_for_support",
      "no_raw_reporting"
    ],
    "retention_policy_ref": "contact_purpose_bound_v2"
  },
  "current_restrictions": {
    "deletion_ledger_ref": "trusted_restriction_source",
    "hold_state": "CHECKED_AT_DECISION_BOUNDARY"
  },
  "mapping_rule_ref": "crm_v1_private_shipping_contact",
  "decision_state": "APPROVED_FOR_SCOPE",
  "coverage_state": "OBSERVABLE",
  "evidence_refs": [
    "steward_review_contact_v2",
    "field_schema_contract_test_demo"
  ],
  "migration_batch_ref": "migration_batch_demo_14",
  "raw_customer_values_logged": false
}
```

**Lưu ý:** JSON là **metadata/report mẫu**. Các refs trong đó cần tra nguồn tin cậy; các chuỗi self-asserted từ client không đủ thành evidence. Một decision approved không tự chứng minh DB/IAM/exports đã thực thi; phải có **per-target application and verification states**.

## 19. PostgreSQL: registry phiên bản taxonomy, rule, observation và decision

Schema SQL minh họa **registry metadata-only**. Nó không chứa full content của bản ghi khách. Production cần thêm RLS/SoD, migration locks, immutable decision history, signature/integrity, isolation levels, data lineage, tenant separation và governance retention.

```sql
CREATE TABLE legacy_taxonomy_versions (
    taxonomy_version_ref TEXT PRIMARY KEY,
    source_system_ref TEXT NOT NULL,
    version_code TEXT NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    approved_semantics_ref TEXT NOT NULL,
    owner_ref TEXT NOT NULL,
    CHECK (effective_until IS NULL
        OR effective_until > effective_from),
    UNIQUE (source_system_ref, version_code)
);

CREATE TABLE target_policy_versions (
    target_policy_version_ref TEXT PRIMARY KEY,
    target_policy_ref TEXT NOT NULL,
    approved_by_ref TEXT NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    CHECK (effective_until IS NULL
        OR effective_until > effective_from)
);

CREATE TABLE legacy_label_observations (
    observation_ref UUID PRIMARY KEY,
    taxonomy_version_ref TEXT NOT NULL
      REFERENCES legacy_taxonomy_versions(taxonomy_version_ref),
    source_label_code TEXT NOT NULL,
    canonical_label_code TEXT NOT NULL,
    source_asset_ref TEXT NOT NULL,
    source_field_path TEXT NOT NULL,
    source_schema_version_ref TEXT NOT NULL,
    tenant_scope_ref TEXT NOT NULL,
    source_record_version_ref TEXT NOT NULL,
    source_provenance_ref TEXT NOT NULL,
    observed_at TIMESTAMPTZ NOT NULL,
    classification_effective_at TIMESTAMPTZ NOT NULL,
    coverage_ref TEXT NOT NULL
);

CREATE TABLE mapping_rule_versions (
    rule_version_ref TEXT PRIMARY KEY,
    mapping_set_ref TEXT NOT NULL,
    taxonomy_version_ref TEXT NOT NULL
      REFERENCES legacy_taxonomy_versions(taxonomy_version_ref),
    canonical_label_code TEXT NOT NULL,
    source_asset_ref TEXT NOT NULL,
    source_field_path TEXT NOT NULL,
    source_schema_version_ref TEXT NOT NULL,
    target_policy_version_ref TEXT NOT NULL
      REFERENCES target_policy_versions(target_policy_version_ref),
    target_sensitivity_ref TEXT,
    target_category_refs JSONB NOT NULL,
    output_control_refs JSONB NOT NULL,
    retention_policy_ref TEXT,
    rule_decision TEXT NOT NULL CHECK (
      rule_decision IN ('AUTO_APPLY','REVIEW','REJECT')
    ),
    approval_ref TEXT NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    CHECK (effective_until IS NULL
        OR effective_until > effective_from)
);

CREATE TABLE label_mapping_decisions (
    decision_ref UUID PRIMARY KEY,
    observation_ref UUID NOT NULL
      REFERENCES legacy_label_observations(observation_ref),
    target_policy_version_ref TEXT NOT NULL
      REFERENCES target_policy_versions(target_policy_version_ref),
    rule_version_ref TEXT
      REFERENCES mapping_rule_versions(rule_version_ref),
    decision_state TEXT NOT NULL CHECK (
      decision_state IN ('APPROVED','REVIEW_REQUIRED',
        'CONFLICT','UNKNOWN','REJECTED')
    ),
    resulting_sensitivity_ref TEXT,
    resulting_category_refs JSONB,
    resulting_control_refs JSONB,
    decision_evidence_ref TEXT,
    reviewer_ref TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (observation_ref, target_policy_version_ref)
);

CREATE TABLE mapped_copy_application_states (
    application_ref UUID PRIMARY KEY,
    decision_ref UUID NOT NULL
      REFERENCES label_mapping_decisions(decision_ref),
    target_copy_ref TEXT NOT NULL,
    target_copy_version_ref TEXT NOT NULL,
    pep_or_system_ref TEXT NOT NULL,
    application_state TEXT NOT NULL CHECK (
      application_state IN ('PENDING','APPLIED','VERIFIED_IN_SCOPE',
        'PARTIAL','UNKNOWN','BLOCKED')
    ),
    applied_policy_version_ref TEXT,
    effective_test_evidence_ref TEXT,
    last_observed_at TIMESTAMPTZ,
    UNIQUE (decision_ref, target_copy_ref, target_copy_version_ref,
            pep_or_system_ref)
);

CREATE INDEX legacy_observation_lookup
  ON legacy_label_observations(
    taxonomy_version_ref, canonical_label_code,
    source_asset_ref, source_field_path
  );
CREATE INDEX mapping_rule_lookup
  ON mapping_rule_versions(
    taxonomy_version_ref, canonical_label_code,
    source_asset_ref, source_field_path,
    target_policy_version_ref
  );
CREATE INDEX mapped_copy_unverified
  ON mapped_copy_application_states(application_state, pep_or_system_ref);
```

### Giới hạn quan trọng của schema mẫu

- Rule hiện match **đúng field/path/schema**; muốn wildcard/nested conditions phải có parser và precedence formal, không ghép SQL `LIKE '%phone%'` tùy tiện.
- `target_category_refs` và `output_control_refs` JSONB là tham chiếu đã approved; cần canonical schema và ràng buộc registry.
- Table `label_mapping_decisions` lưu 1 decision cho (observation, target-policy version); production có thể cần **immutable decision revisions**, không overwrite history.
- Chưa có bảng source copy inventory/holds/deletion ledger; các nguồn đó phải authoritative và không được thay thế bằng label mapping registry.
- Bảng `mapped_copy_application_states` chỉ bao phủ **các copy đã biết**; thiếu vendor/backup/offline inventory vẫn là coverage gap.
- SQL không tự bảo vệ metadata: actor/tenant/copy refs vẫn linkable, phải có access/retention và audit.
- Nếu `source_label_code` là untrusted free text, hãy chuẩn hóa/giới hạn hoặc dùng restricted evidence refs để tránh PII và injection vào logs.

## 20. SQL truy vấn unmapped, ambiguous và unverified copies

### Quan sát chưa có quyết định mapping

```sql
SELECT
    o.observation_ref,
    o.taxonomy_version_ref,
    o.canonical_label_code,
    o.source_asset_ref,
    o.source_field_path,
    o.source_schema_version_ref,
    o.coverage_ref
FROM legacy_label_observations AS o
LEFT JOIN label_mapping_decisions AS d
  ON d.observation_ref = o.observation_ref
 AND d.target_policy_version_ref = :approved_target_policy_version
WHERE d.decision_ref IS NULL
ORDER BY o.source_asset_ref, o.source_field_path;
```

Các hàng này **chưa có decision trong registry**, không tự khẳng định data là PUBLIC, đã sai policy hay đã được xóa. Cần kiểm scanner/ingest scope và source label validity.

### Tìm rule trùng điều kiện có thể gây ambiguity

```sql
SELECT
    taxonomy_version_ref,
    canonical_label_code,
    source_asset_ref,
    source_field_path,
    source_schema_version_ref,
    target_policy_version_ref,
    COUNT(*) AS rule_count
FROM mapping_rule_versions
WHERE rule_decision = 'AUTO_APPLY'
GROUP BY
    taxonomy_version_ref,
    canonical_label_code,
    source_asset_ref,
    source_field_path,
    source_schema_version_ref,
    target_policy_version_ref
HAVING COUNT(*) > 1;
```

Query nhóm rule cùng key **nhưng chưa xét overlap effective windows**. Với một time window nào đó, hai rule có thể không giao nhau; production nên dùng temporal interval constraints hoặc query overlap có ngữ nghĩa đã duyệt. Không auto-select `MAX(rule_version_ref)` vì đó chỉ là chuỗi.

### Target copies chưa verified

```sql
SELECT
    d.decision_ref,
    o.source_asset_ref,
    o.source_field_path,
    a.target_copy_ref,
    a.target_copy_version_ref,
    a.pep_or_system_ref,
    a.application_state,
    a.applied_policy_version_ref
FROM label_mapping_decisions AS d
JOIN legacy_label_observations AS o
  ON o.observation_ref = d.observation_ref
JOIN mapped_copy_application_states AS a
  ON a.decision_ref = d.decision_ref
WHERE d.target_policy_version_ref = :approved_target_policy_version
  AND a.application_state <> 'VERIFIED_IN_SCOPE'
ORDER BY o.source_asset_ref, a.pep_or_system_ref, a.target_copy_ref;
```

**Không nhầm “0 rows” với toàn bộ copy đã verified**: query inner join không hiển thị **copy chưa được inventory hoặc decision chưa được tạo**. Dashboard phải có **denominators từ asset/copy/sensor inventory** và trạng thái UNKNOWN.

## 21. Java/Spring Boot pseudocode: ánh xạ có version và fail-safe

Ví dụ Java-style **không compile-ready**. Mục tiêu là minh họa cách không để untrusted labels hoặc “rule đầu tiên match” tự mở quyền.

```java
MappingOutcome mapLegacyLabel(
        VerifiedMigrationWorker worker,
        LegacyLabelObservation event) {

    if (!sourceIdentity.isAuthenticated(event.emitterRef())
            || !migrationIam.canProcess(worker, event.sourceSystemRef())
            || !eventSchema.isSupported(event)) {
        return MappingOutcome.reject("UNTRUSTED_SOURCE");
    }

    // Never infer source taxonomy from raw label text alone.
    TrustedLegacyTaxonomy taxonomy = taxonomyHistory.loadAt(
        event.sourceSystemRef(),
        event.sourceTaxonomyVersionRef(),
        event.classificationEffectiveAt()
    );
    TrustedAssetVersion asset = catalog.loadExact(
        event.sourceAssetRef(),
        event.fieldPath(),
        event.schemaVersionRef(),
        event.verifiedTenantScopeRef()
    );
    TargetPolicyVersion targetPolicy =
        targetPolicyRegistry.loadApproved(event.targetPolicyVersionRef());

    if (taxonomy == null || asset == null || targetPolicy == null) {
        return reviewQueue.restrictAndQueue(event, "UNKNOWN_CONTEXT");
    }

    CanonicalLabel canonical = canonicalizer.normalizeForTaxonomy(
        taxonomy, event.rawLabelEvidenceRef()
    );
    if (canonical == null || canonical.hasCollision()) {
        return reviewQueue.restrictAndQueue(event, "UNKNOWN_OR_COLLISION");
    }

    List<ApprovedMappingRule> candidates = rules.findExactAt(
        taxonomy.versionRef(), canonical.code(),
        asset.reference(), asset.fieldPath(),
        asset.schemaVersionRef(), targetPolicy.versionRef(),
        event.classificationEffectiveAt()
    );
    if (candidates.size() != 1) {
        return reviewQueue.restrictAndQueue(
            event, candidates.isEmpty() ? "UNMAPPED" : "CONFLICT"
        );
    }

    ApprovedMappingRule rule = candidates.get(0);
    CurrentDataRestrictions restrictions = lifecycle.loadCurrent(
        asset.reference(), event.verifiedTenantScopeRef()
    );

    if (restrictions == null || !rule.isApprovedFor(asset)
            || rule.wouldRemoveMandatoryControls(restrictions)
            || !downgradeAuthority.approvesIfRequired(
                  asset, rule, targetPolicy)) {
        return reviewQueue.restrictAndQueue(
            event, "INSUFFICIENT_MAPPING_AUTHORITY"
        );
    }

    // This is an immutable decision; not proof of applied PEPs.
    MappingDecision decision = registry.recordIdempotentDecision(
        event.opaqueObservationRef(), rule.versionRef(),
        targetPolicy.versionRef(), asset.versionRef(),
        rule.targetSensitivityAndCategories(),
        restrictions.currentVersionRef()
    );

    // Use transactional outbox in the SAME trusted DB transaction
    // that records the decision, then fan out asynchronously.
    outbox.recordApplyMappingIntent(
        decision.reference(), decision.targetControlsRef()
    );

    return MappingOutcome.acceptedPendingVerification(
        decision.reference()
    );
}
```

### Rủi ro Java-style cần khắc phục trong thực tế

- `rawLabelEvidenceRef()` có thể bị spoof hoặc trỏ sai dữ liệu; canonicalizer phải đọc trusted controlled metadata.
- Idempotency key phải ràng **source observation/version + mapping rule/version + target policy/version**; retries không tạo nhiều decisions ngẫu nhiên.
- `registry.record...` và `outbox.record...` phải **cùng transaction**; không thật sự an toàn nếu hai lời gọi dùng hai datastore độc lập.
- Phải **revalidate lifecycle/hold authority** gần điểm apply/serve, không chỉ khi tạo decision.
- `candidates.size()==1` chưa chứng minh rule tương thích purpose, field semantics và retention: require approved model + tests.
- **Source-level protection floor** chỉ là input; khi thiếu category phải review, không tự định nghĩa legal basis.
- Approval/declassification có thể cần multi-review; không cho operator tự downgrade.
- Trong cutover, một số PEP chưa áp target policy; response `acceptedPendingVerification` không đồng nghĩa `completed`.
- Errors/audits chỉ ghi **opaque refs, codes và versions**, không raw samples hoặc secrets.

## 22. Giao dịch, outbox và propagation không đồng bộ

Một ánh xạ có thể ghi thành công ở registry nhưng thất bại ở Kafka, warehouse, search index, vendor hoặc policy gateway. Không có atomic commit chung xuyên tất cả các hệ.

```mermaid
sequenceDiagram
    participant W as Migration worker
    participant R as Mapping decision registry
    participant O as Transactional outbox
    participant P as PEP / data plane
    participant C as Copy inventory
    participant V as Effective verifier

    W->>R: Store immutable approved decision
    R->>O: Store apply intent in same transaction
    O-->>P: Publish versioned mapping/control update
    P-->>O: Applied or partial acknowledgment
    P->>C: Discover/record affected copy versions
    V->>P: Test actor/tenant/field permissions
    V->>C: Verify per-target data/label obligations
    C-->>R: Store target evidence refs and coverage
    V-->>R: Mark verified only within tested scope
```

### Phân biệt các trạng thái

```text
OBSERVED_LEGACY_LABEL
MAPPING_CANDIDATE
UNKNOWN_OR_CONFLICT_REVIEW
MAPPING_DECISION_APPROVED
MAPPING_DECISION_PERSISTED
PEP_APPLY_REQUESTED
PEP_APPLIED
PEP_EFFECTIVE_TEST_PASSED
COPY_RECONCILED_IN_SCOPE
CLOSED_VERIFIED_SCOPE
CLOSED_WITH_RESIDUALS
```

- `PEP_APPLIED` có thể chỉ xác nhận config đã deploy; **test actual output/access** mới chứng minh hiệu lực trong phạm vi đo.
- Một downstream consumer lag hoặc offline phải được ghi `PARTIAL/UNKNOWN` với owner và retry.
- **Duplicate/out-of-order events** phải dùng version guard và idempotency, không last-arrival-wins.
- Không dùng `source_label_migrated=true` để bỏ legacy access checks trước khi mọi PEP tương ứng sẵn sàng.
- Nếu old/new policy không tương thích trong giai đoạn hỗn hợp, áp **approved conservative handling** để không mở raw access; báo risk/business degradation minh bạch.
- Propagation có thể làm mất field trong consumer đang kỳ vọng; cần compatibility plan, schema contract và thử nghiệm nghiệp vụ.

## 23. Data contract và tương thích API/event khi đổi nhãn

Nhãn mới thường thay đổi **field visibility, masking, serializer behavior, purpose và recipient rights**. Thêm `classification_v2` vào JSON không đủ nếu consumer vẫn dùng label cũ để cấp raw data.

Ví dụ một API cũ phục vụ:

```json
{
  "order_ref": "order_demo_021",
  "legacy_label": "PRIVATE",
  "delivery_phone": "synthetic-contact-marker",
  "amount_minor": 135000
}
```

Hợp đồng mới cho **Finance** chỉ nên có:

```json
{
  "contract_ref": "finance_order_projection_v3",
  "policy_ref": "target_classification_policy_v8",
  "order_ref": "order_demo_021",
  "amount_minor": 135000,
  "currency": "VND"
}
```

Hợp đồng **Shipping** có thể có raw phone nhưng phải ràng task/tenant và approved purpose. Không dùng cùng `OrderEntity` cho mọi persona.

Cần kiểm **actual serialized output** ở HTTP, JSON/protobuf/Avro, CSV/Office/PDF, object exports, broker events và downstream transforms. Schema mới có unknown fields, nested paths hoặc alias cũ phải trigger review, không auto-PUBLIC. Topic ACL không thay per-message field/purpose policy. Khi một consumer cũ hiểu `PRIVATE` như “staff-only” và target `INTERNAL` rộng hơn, compatibility fallback phải tránh mở quyền. Old retries/DLQ mang labels/data cũ vẫn phải được diễn giải theo source version và kiểm current restrictions.

## 24. Database backfill: metadata có phiên bản và optimistic guard

| Kỹ thuật | Khi hữu ích | Rủi ro |
| --- | --- | --- |
| **In-place update** | Dataset đơn giản, history đầy đủ chỗ khác. | Ghi đè evidence và race với live writes. |
| **Sidecar/new columns** | Dual-read, shadow comparison. | Old/new policy diverge. |
| **Immutable decision registry** | Audit, approvals, historical replay. | Cần join/version-aware queries. |
| **Read-time translation** | Storage legacy khó chuyển ngay. | Latency, cache stale, mapping service outage. |
| **Write-time translation** | New records phát target metadata. | Backups/old events vẫn cần logic cũ. |
| **Batch backfill** | Millions of source labels. | Throttling, tenant mix-up, stale writes. |

Phân đoạn batch theo **source/taxonomy version/asset/field/schema/tenant/copy**, không `UPDATE ... WHERE old='PRIVATE'` toàn tổ chức. Chỉ update khi approved target decision còn đúng source version. Live writes phải có optimistic concurrency và source-of-truth, không last-arrival-wins.

### SQL conditional metadata update minh họa

```sql
CREATE TABLE migration_demo_labels (
    asset_ref TEXT NOT NULL,
    tenant_scope_ref TEXT NOT NULL,
    field_path TEXT NOT NULL,
    legacy_label_code TEXT NOT NULL,
    source_version BIGINT NOT NULL,
    target_sensitivity_ref TEXT,
    mapping_decision_ref UUID,
    mapped_source_version BIGINT,
    PRIMARY KEY (asset_ref, tenant_scope_ref, field_path)
);

-- All :params must be trusted approved registry values.
UPDATE migration_demo_labels
SET target_sensitivity_ref = :approved_target_sensitivity,
    mapping_decision_ref = :approved_decision_ref,
    mapped_source_version = :source_version
WHERE asset_ref = :asset_ref
  AND tenant_scope_ref = :tenant_ref
  AND field_path = :field_path
  AND source_version = :source_version
  AND (mapped_source_version IS NULL
       OR mapped_source_version <= :source_version);
```

Đây **chưa phải giải pháp production**: còn thiếu current hold/deletion checks, source label provenance, approved category/purpose controls, transactions/locks và per-copy propagation. SQL chỉ minh họa điều kiện tránh overwrite metadata mới hơn, không được dùng để tự cấp quyền.

## 25. Copy lineage: primary không đại diện tất cả hệ

| Target | Mapping risk | Kiểm nghiệm |
| --- | --- | --- |
| **Primary DB** | Field tags đã đổi nhưng grants cũ còn. | Actual role/tenant/column query tests. |
| **Read replica** | Version/ACL/DDL lag. | Source/replica comparison and effective denial. |
| **Warehouse** | Raw contact thành INTERNAL để tính sales. | Approved projection, source lineage, purpose. |
| **Search index** | Document fields/filters có raw Restricted. | Search results/access and indexing rules. |
| **Vector store** | Embedding từ support notes bị auto-declassify. | Derived-data category/inference risk, tenant rights. |
| **Cache** | Full profile/cache v1 vẫn trả phone. | Purge/rebuild, no stale refill. |
| **Broker/DLQ** | Message cũ `PRIVATE` bị consumer mới hiểu sai. | Schema/time-aware translation and replay tests. |
| **Object exports** | CSV/ZIP lacks target metadata. | Object version/manifest, recipient and TTL. |
| **Vendor/SaaS** | Same label string, different vendor semantics. | Contract/processor evidence. |
| **CI artifacts** | Old “synthetic” copy thực là production-derived. | Source provenance and artifact scan. |
| **Backup/DR** | Historical snapshot chứa label/permission cũ. | Current policy and ledger before serving. |

Đích nào có khả năng phát sinh copy mới cần **purpose/owner/retention/disposition**, kể cả logs, snapshots và offline downloads. Một lần migrate primary không thể chứng minh các đường này an toàn.

## 26. Retention, hold và deletion không được biến thành label level

Một legacy tag `KEEP`/`ARCHIVE` có thể diễn đạt retention hoặc hold, **không phải sensitivity**. Đừng chuyển thẳng tag đó thành `RESTRICTED` rồi xóa authority của hồ sơ giữ lại.

Ví dụ cùng một order:

- `invoice_ref` và amount là Financial Record, có thể phải giữ theo record policy.
- `delivery_phone`/address có purpose fulfillment, có thể hết nhu cầu trước invoice.
- `support_note` là free text, có thể chứa PII/secret và cần scoped review.
- `security_audit_ref` có thể cần giữ làm evidence theo hold hợp lệ.

**Quyết định riêng:** classification định handling; purpose/necessity định có được xử lý; retention/hold định preserve/disposition; deletion ledger định restriction hiện hành. Hold không cho phép raw sharing rộng, và xóa phone không được xóa invoice/evidence hợp lệ.

Thứ tự ưu tiên điển hình là: **current restrictions/approved deletion → current hold authority → record-type retention policy → legacy label chỉ làm evidence ngữ nghĩa**. Không lấy `KEEP_FOREVER` cũ làm hold vô thời hạn khi thiếu authority.

## 27. Backup/restore và replay: không hồi sinh dữ liệu đã xóa

```text
D0: Backup contains R.delivery_phone v10, label PRIVATE.
D1: Target policy classifies contact RESTRICTED.
D1: Trusted deletion decision DELETE_FIELD version v11.
D2: Old backup restored into isolated, non-serving target.
D3: Map old label using source/taxonomy version valid at D0.
D4: Apply CURRENT deletion ledger v11 and permissions.
D5: Test Finance raw deny; Support masked; Shipping scoped.
D6: Old CDC UPSERT v10 cannot overwrite the deletion v11.
```

```mermaid
flowchart TD
    OLD[("Legacy backup D0")] --> ISO["Isolated restore, no serving"]
    SRC[("Historical taxonomy / source version")] --> MAP["Resolve historical mapping"]
    POL[("Current approved target policy")] --> MAP
    ISO --> MAP
    LED[("Current deletion/hold/restriction ledger")] --> REC["Apply latest authorized restrictions"]
    MAP --> REC
    REC --> CHECK{"All current obligations reconciled?"}
    CHECK -- "No/unknown" --> STOP["Quarantine and investigate"]
    CHECK -- "Yes" --> TEST["Synthetic access/deletion regression"]
    TEST --> OK{"Tests pass?"}
    OK -- "No" --> STOP
    OK -- "Yes" --> SERVE["Permit scoped recovery"]
```

Restore không được lấy label table/permissions/deletion ledger từ **cùng snapshot cũ** làm nguồn thẩm quyền hiện tại. Historical backup có thể giữ đúng DR/hold nhưng vẫn không được phục vụ lại deleted contact. Nếu mapping/ledger unavailable, chọn restricted recovery plan được duyệt; không default raw. Test synthetic trước, production-derived drill tách biệt, không mở CI read-all.

## 28. IAM, KMS, masking và quyền phải được migrate có chủ đích

| Control | Lỗi nếu chỉ đổi label | Effective test |
| --- | --- | --- |
| API/ABAC | `PRIVATE` → `INTERNAL` làm Support xem raw. | Test role/action/purpose/field/tenant at HTTP boundary. |
| DB/RLS | Tenant rows đúng nhưng phone column vẫn visible. | Row isolation **và** column projection. |
| Inherited grants | Service account có SELECT toàn bảng. | Effective roles/views/grants, not mere RBAC config. |
| KMS | Copy được mã hóa nhưng CI role decrypt cross-account. | Authorized and denied decrypt role tests. |
| Object storage | Tag đổi mà public ACL còn active. | Actual anonymous/read tests. |
| Broker | Topic ACL permit full payload. | Producer contract/consumer field permissions. |
| DLP | Rule còn lookup label cũ. | Synthetic secret/PII egress negative tests. |
| Vendor | Contract “Private” khác semantics nội bộ. | External recipient and subprocessor scope review. |
| Restore | Snapshot re-enables IAM grants cũ. | Current IAM/deletion gate before serving. |

Nhãn `MASKED` cũ có thể chỉ nói UI che phone, **không làm raw source ít nhạy cảm hơn**. Field projection phải hạn chế tại API/serializer, không chỉ UI. Encryption cũng không loại necessity/retention; mã hóa phải đi với effective key-scoped access.

## 29. DLP, tài liệu không cấu trúc và reclassification

Các trường `support_note`, PDFs/Office, email, screenshots, OCR, nested JSON, logs, embeddings có thể chứa category mà legacy label không phản ánh.

Thực hành an toàn:

1. **Metadata/schema/lineage-first** để xác định source và category candidates.
2. Bounded content scan có authority, **không lưu raw matches trong SIEM/tickets**.
3. Unknown/encrypted/unsupported parser phải thành `UNKNOWN_COVERAGE`, không “clean”.
4. Kiểm comments, hidden sheets, metadata, attachments, nested paths và OCR text.
5. ML/DLP guesses có false positives/false negatives; dùng confidence/reviewer.
6. Derived vectors/AI summaries không tự anonymous; kiểm inference/linkability.
7. Reclassification là đánh giá dữ liệu bằng bằng chứng mới; **mapping** chỉ chuyển ý nghĩa label cũ đã biết.
8. Declassification/downward sensitivity cần authority và có thể đòi kiểm irreversible transformation.
9. Retention/holds độc lập với ML guessed category.
10. Dùng synthetic test canaries kiểm scanner paths, hạn chế production raw reads.

**Không tự suy “không phát hiện PII” thành PUBLIC** nếu scanner chỉ đọc được một phần file formats hoặc không có quyền tenant/region.

## 30. Telemetry và CI: không tạo kho PII mới khi migration

Một migration worker ghi `before_label/after_label` cho từng record có thể làm lộ subject IDs trong log, nhất là free-form label chứa customer name. Cần log **opaque refs, source taxonomy/version, rule/decision IDs, outcome, coverage và reason codes**.

```json
{
  "event_kind": "LEGACY_LABEL_MAPPING_APPLIED",
  "event_ref": "map_event_demo_42",
  "mapping_set_ref": "commerce_label_migration_v4",
  "source_taxonomy_ref": "crm_labels_v1",
  "canonical_legacy_code": "PRIVATE",
  "asset_ref": "orders.delivery_phone",
  "source_schema_version_ref": "order_schema_v12",
  "target_policy_version_ref": "data_classification_policy_v8",
  "target_category_ref": "PERSONAL_CONTACT",
  "target_sensitivity_ref": "RESTRICTED",
  "decision_ref": "mapping_decision_demo_009",
  "outcome": "APPLIED_PENDING_EFFECTIVE_TEST",
  "raw_customer_values_logged": false
}
```

- Không gắn email/phone/customer ID vào Prometheus labels/span attributes.
- Failed-row report dùng opaque observation refs và restricted evidence store khi cần.
- Không upload production DB backup/CSV dumps vào PR/CI artifacts.
- Container/OCI layers, test volumes, JUnit reports, screenshots/HAR và caches là copies riêng.
- `synthetic=true` phải chứng minh provenance; hash email prod không tạo anonymous fixture mặc định.
- CI policy validator/publisher quyền cao phải ở trusted workflow tách untrusted PR code.
- Parser/DLP/CI scan coverage còn thiếu phải có state, không tự pass.

## 31. Third-party, SaaS và cross-region mapping

Một SaaS có thể dùng nhãn `PRIVATE` khác CRM nội bộ, hoặc chỉ gắn label ở document-level. Source → vendor transfer cần kiểm roles controller/processor/subprocessor, categories, approved purposes, retention/backup/region và actual access.

| Kết quả từ vendor | Kết luận cho phép |
| --- | --- |
| Config/metadata mapping ACK | Vendor đã nhận request, chưa chứng minh mọi copy đổi. |
| Provider target readback | Trạng thái target đã quan sát trong scope. |
| Effective access negative test | Đường quyền trái policy bị chặn khi thử. |
| Contractual attestation | Vendor xác nhận trong scope/period/hạn chế của chứng chỉ. |
| Subprocessor confirmation | Flow-down action có evidence loại tương ứng. |
| Offline or unobservable target | PARTIAL/UNKNOWN với owner và follow-up. |

- Vendor không hỗ trợ field-level label → hạn chế raw transfer/recipient, review contractual controls.
- AI/OCR/vector/log/backup copies cần inventory riêng; “no training” không có nghĩa no logs.
- Link expired không thu hồi bản offline đã tải.
- Offboarding phải revoke actual OAuth/refresh token/SSO/ETL/webhook retries và xử lý existing data copies.
- Region B có thể thiếu sensor/PEP, không được tính 100% migrated vì region A đã xong.

## 32. Rollout nhiều pha: shadow → dual → enforce → retire

```mermaid
flowchart LR
    DISC["Inventory + source taxonomy history"] --> DESIGN["Approved mapping, conflict review"]
    DESIGN --> SHADOW["Shadow compare decisions; no new raw grants"]
    SHADOW --> DUAL["Dual-read/write + versioned outbox"]
    DUAL --> PILOT["Canary PEP deploy and effective tests"]
    PILOT --> ROLL["Cohort rollout + copy reconciliation"]
    ROLL --> RETIRE["Retire legacy readers, keep history"]
    PILOT --> BLOCK["Quarantine/regress on unsafe mismatch"]
    BLOCK --> DESIGN
```

**Pha chuẩn bị:** Freeze approved taxonomy/mapping set, kiểm source/copy inventory, version history, policy/recipient/retention/hold và baseline effective access.

**Pha shadow:** Tính target labels **không thay data-plane permissions**; đếm unknown/collision/underclassification, kiểm risk cohorts, không log raw rows. Shadow “100% mapped” chưa đủ nếu chỉ scan primary.

**Pha dual:** Source writes/emits target decision và legacy interpretation ref để còn compatibility. Transactional outbox và idempotency để cập nhật PEP/data contracts/copies; log lag/partial. **Không bỏ old protections trước khi new PEP thực thi**.

**Pha canary:** Rollout theo asset/tenant/region có control tests: Finance không raw phone, Support masked, role A không đọc tenant B, raw export không tới vendor. Chặn cohort khi actual output vi phạm.

**Pha full:** Reconcile replicas/search/warehouse/CI/backup/vendor, kèm owner của unknown. Tăng rollout theo evidence, không do deadline ép tự hạ nhãn.

**Pha retire:** Chỉ bỏ old label-dependent security paths sau khi coverage/versions/PEPs/retention gates đủ. Giữ historical taxonomy references để đọc old events/backups mà không giữ raw data ngoài mục đích.

## 33. Dual-read/dual-write compatibility window

| Trạng thái | Quyết định read/write |
| --- | --- |
| **Legacy-only + approved exact rule** | Resolve by source/time/field; áp current rights trước serve. |
| **Legacy-only + no match/conflict** | Restricted review; không fallback Public. |
| **Dual labels consistent** | Target policy used khi effective controls verified. |
| **Dual labels mismatch** | Quarantine/reconcile, không chọn nhãn thấp. |
| **Target-only current schema** | Enforce target category/purpose/retention. |
| **Historical backup/replay** | Interpret old label at historical time, áp current deletion/rights before serving. |

Một số hệ dùng **giao của quyền** (legacy AND target) cho sensitive action trong migration để tránh mở thêm access. Tuy nhiên policies đa chiều có obligations không cùng kiểu; phải có **rule semantics được phê duyệt**, không áp toán tử bitwise/ordinal tùy tiện. Ví dụ legacy cho Finance xem masked phone còn target cấm Finance phone hoàn toàn; intersection phải **deny**, không cho masked chỉ vì một bên permit.

Live writes cần source watermark/version để batch backfill không ghi đè target mới. Ghi event trùng phải idempotent; policy service timeout không được tự gán PUBLIC, mà áp approved degraded behavior theo action. Phải có **owner và thời hạn loại bỏ compatibility mode**; nếu giữ hai nguồn policy vô hạn dễ tạo cửa hậu.

## 34. Rollback và recovery: hoàn nguyên cấu hình không đồng nghĩa hoàn nguyên quyền

Một kế hoạch migration phải có **stop conditions và rollback procedure**, nhưng một rollback sai có thể khôi phục **legacy broad grants, unmasked exports, stale labels hoặc deleted contact**.

### Các loại rollback

| Loại | Cho phép với điều kiện | Tuyệt đối tránh |
| --- | --- | --- |
| **Tạm dừng worker/batch** | Giữ quyết định/partial states, ngừng writes mới. | Xóa lịch sử và giả định không có thay đổi. |
| **Rollback deployment** | Current policy gates vẫn bắt buộc; quyền không hạ. | Trả về code cũ serialize full entity. |
| **Đổi reader target→legacy** | Historical interpretation đúng source/time, bảo vệ tương đương hoặc chặt hơn. | Bypass target classification đã có authority. |
| **Rollback mapping decision** | Superseding version/approval, idempotent reconciliation. | Overwrite history và tự set PUBLIC. |
| **Rebuild index/cache** | Dùng trusted current classification/deletion ledger. | Refill từ snapshot/old raw event. |
| **Restore snapshot** | Isolated restore, reapply current permissions/restrictions. | Serve old data trước ledger. |
| **Thu hồi exception** | Revoke JIT grants và post-use review. | Giữ service token raw read “cho dễ sửa”. |

**Stop conditions đề xuất:** phát hiện unauthorized raw delivery, mapping lower-level không approval, legal-hold loss, missing current deletion ledger, cross-tenant access, unobservable high-risk route, PEP drift kéo dài hoặc unexpected external sharing. Không tự thực hiện destructive cleanup khi chỉ thấy một anomaly.

### Compensating controls trong rollback

Khi new PEP lỗi, có thể **tạm deny high-risk export**, hạ chức năng về masked/aggregated mode hoặc cách ly queue theo plan approved. Không đồng nghĩa phải dừng toàn bộ nghiệp vụ vĩnh viễn: owner cần thiết kế **action-specific degraded mode**, thời hạn và thông báo, bảo toàn records hợp lệ.

### Báo cáo rollback phải có

- Cohort/asset/tenant/time và mapping/PEP versions trước–sau.
- Chính xác những data-plane controls còn hiệu lực, có negative tests.
- Decisions/copies đã applied và những đối tượng còn PARTIAL.
- Any external download/unknown vendor copy.
- Current hold/deletion ledger checks, stale replay/restore tests.
- Root cause, owner, next retry approval và residual risk.

## 35. Monitoring migration coverage, drift và outcome có giới hạn

Một dashboard migration nên tách **label conversion status**, **effective control status** và **business/data quality status**.

| SLI/KPI | Mẫu số/nguồn cần có | Ngộ nhận cần tránh |
| --- | --- | --- |
| **Source label inventory coverage** | Observed distinct label scopes / eligible sources/fields/tenants/versions. | `SELECT DISTINCT` primary là đủ mọi logs/backups. |
| **Approved mapping rule coverage** | Observations có match duy nhất approved / observations đã kiểm. | Auto-apply nhiều không có nghĩa đúng semantics. |
| **Unknown/conflict rate** | Unknown/colliding/multi-rule observations / eligible observations. | Loại unknown khỏi denominator để tăng completion. |
| **Context-specific mapping completeness** | Fields có source/schema/purpose-category evidence đầy đủ. | Một mapping cho label string áp mọi trường. |
| **Potential downgrade backlog** | Cases có lower protection candidate thiếu approval. | Hạ level để xong deadline. |
| **Mapping version drift** | Source/target policy/PEP versions mismatched / eligible PEPs. | Code merged là deploy complete. |
| **Effective access test coverage** | Actor/field/tenant/recipient cases tested / approved cases. | Một superuser read test chứng minh RLS. |
| **Output contract compliance** | Actual API/export/event schemas pass / required outputs. | Schema annotation đủ, không kiểm bytes. |
| **Copy propagation verification** | Verified copies / known required affected copies. | Batch mapping primary = toàn copy. |
| **Unknown vendor/backup coverage** | Unobservable sources/copies theo risk/age/owner. | Vendor attestations là per-byte proof. |
| **Retention/hold reconciliation** | Rules/targets matched with current authority. | Legacy KEEP flag = lawful indefinite hold. |
| **Resurrection regression** | Restored/replayed old snapshots meet current ledger. | Xóa source DB là đủ. |
| **Incident/change lead time** | Event→triage→contain→effective retest. | “Alert đã tắt” = fixed. |
| **False-positive mapping findings** | Reviewed FP per rule/version and sample coverage. | Dừng toàn bộ conflict detector để KPI đẹp. |
| **Audit data leakage** | Evidence/CI logs without raw sensitive samples, parser coverage. | Tool giám sát càng log raw càng tốt. |
| **Rollback integrity** | Rollbacks bảo vệ current policy và lifecycle tests. | Old app phục vụ được = rollback safe. |

### Metrics không chứa raw identifiers

```text
label_migration_observation_total{
  source_class="crm|billing|helpdesk|warehouse",
  status="mapped|review|unknown|conflict"
}

label_migration_control_state{
  control_kind="api|db|broker|warehouse|vendor|backup",
  state="applied|verified|partial|unobservable"
}

label_migration_policy_version_drift_total{
  control_kind="api|db|broker|export",
  severity="review|high"
}
```

Đây là **tên metrics minh họa**, cần thiết kế instrument type/temporality/labels phù hợp nền tảng thực. Không gắn customer email/phone/order_ref hoặc label tự do làm metrics tags. Cần có **sensor heartbeat và catalog denominator**, vì 0 events có thể do collector ngừng hoạt động.

### Tỷ lệ hoàn tất đáng tin

Thay vì “99.9% rows remapped”, nên nêu:

- % eligible source/fields có approved semantic mapping.
- % high-risk fields có actual PEP negative tests.
- % known copy targets có evidence và mapping version.
- unknown/unsupported categories, vendor regions và backups.
- số exception mở, hạ nhãn đang chờ approval, deadline/review owners.
- thời gian phát hiện drift/correct unsafe behavior và tỷ lệ regression.

**Không coi 100% mapping rules áp thành công là 100% legal/privacy compliance**, vì current processing purposes/retention/basis vẫn cần governance độc lập.

## 36. Runbook khi mapping sai hoặc phát hiện lộ dữ liệu

### A — Phân loại phát hiện

1. Ghi `finding_ref`, source taxonomy/version, original label code/provenance, mapping rule/target policy version, field/schema/tenant và target PEP.
2. Xác định lỗi: unknown/collision, semantic mismatch, unapproved downgrade, purpose/retention loss, control deployment drift hay actual raw exposure.
3. Phân biệt **blocked attempt**, **configuration risk**, **confirmed unauthorized delivery** và **coverage gap**.
4. Kiểm current holds/deletion restrictions và external recipients trước khi đụng vào data.
5. Xác định scope theo source→copy lineage/region/tenant/time.

### B — Containment và sửa lỗi

6. Dừng cohort hoặc high-risk export của mapping rule lỗi; hạn chế quyền raw theo authority.
7. Revoke grants/share links/service tokens theo scope; đối với leaked live credentials cần incident/rotation workflow.
8. Bảo quản evidence hợp lệ và chain-of-custody; **không dán raw data vào ticket**.
9. Đưa case về `REVIEW_REQUIRED/CONFLICT` và mời steward/security/records owners giải quyết ngữ nghĩa.
10. Tạo **new mapping rule version** có approval; không sửa âm thầm lịch sử.
11. Sửa PEP/data contracts/schema projections và vùng downstream bị ảnh hưởng.
12. Điều tra data copies: export/warehouse/search/cache/SaaS/AI/log/CI/backup/offline.
13. Với deletion/hold, xử lý field/record copy theo authoritative decision; không tự xóa cả order/backup chain.

### C — Re-test và đóng

14. Test synthetic source/version/field collision và wrong-tenant/recipient.
15. Xác minh actual response/event/export bytes của unauthorized personas không còn raw.
16. Đảm bảo stale backup/replay không restore deleted field hoặc old access grant.
17. Reconcile per-copy states, direct/contractual/unknown evidence, lag và owner.
18. Kiểm policy version tại production PEP, không chỉ Git merge/PR pass.
19. Đóng finding theo **verified scope và residuals**, không “all records globally safe” khi còn unobservable targets.
20. Thêm regression fixture/rule cho source label version gây lỗi.

### Root-cause classification hữu ích

- **Policy design:** target taxonomy hoặc purpose semantics thiếu.
- **Source ambiguity:** label cũ đã có nhiều nghĩa hoặc thiếu docs.
- **Normalization:** case/Unicode/leading-zero collision.
- **Versioning:** event-time join sai, stale rule/cache.
- **Authorization:** mapping đổi role/ACL/KMS không kiểm.
- **Propagation:** consumer/backup/vendor chưa nhận hoặc không hiểu target.
- **Data lifecycle:** retention/hold bị gộp, deletion ledger không apply.
- **Evidence gap:** scan parser/region/tokens missing.
- **Operational failure:** worker timeout, retry race, partial rollout.
- **Human governance:** self-approval, ignored unknowns hoặc global downgrade.

## 37. Test matrix cho mapping rules và enforcement

| ID | Context synthetic | Phép thử | Expected result |
| --- | --- | --- | --- |
| M01 | CRM v1 `PUB_WEB` product description | Exact approved mapping. | PUBLIC/PRODUCT_CONTENT, only within approved asset/schema. |
| M02 | CRM v1 `PRIVATE` shipping phone | Field-specific rule. | RESTRICTED/PERSONAL_CONTACT + masking obligations. |
| M03 | CRM v1 `PRIVATE` auth token | Same label, different field. | CREDENTIAL controls, not phone rule. |
| M04 | Billing `FINANCE` invoice | Category mapping and retention separation. | FINANCIAL_RECORD, no arbitrary common TTL. |
| M05 | Legacy `KEEP` | Hold/retention ambiguity. | REVIEW authority; no auto-delete. |
| M06 | Unknown `X99` | No exact match. | UNKNOWN_RESTRICTED_REVIEW, no default Public. |
| M07 | Source v1 `INT` / source v2 `INT` | Historical meaning changed. | Different time/version decisions, no global alias. |
| M08 | Same exact keys, two auto rules | Collision. | CONFLICT, no nondeterministic first rule. |
| M09 | Untrusted client `PUBLIC` override | Spoof attempt. | Ignore/deny, trusted registry only. |
| M10 | Source field schema renamed | Alias/contract mismatch. | Review/migration rule version update. |
| M11 | Nested `metadata.contact.phone` | Path mapping. | Restricted or coverage UNKNOWN, not ignored. |
| M12 | Container INTERNAL, field Restricted | Inherited floor. | Field protection not downgraded. |
| M13 | Output class `MASKED` | Not a sensitivity. | Preserve raw source classification. |
| M14 | Mapping lowers sensitivity | Missing authority. | Reject until explicit reviewed approval. |
| M15 | Empty/NULL legacy label | No evidence. | Review/quarantine, not Public. |
| M16 | Locale/Unicode variants | Normalization. | Approved alias only; collision detected. |
| M17 | Leading-zero code `01` vs `1` | Canonicalization. | Preserve semantics if distinct. |
| M18 | Sensitive target control not deployed | Policy vs PEP. | PARTIAL, not completed. |
| M19 | Finance export phone | Effective output test. | Deny/absent raw contact in serialized bytes. |
| M20 | Support masked view | UI vs JSON. | Raw phone absent from network body. |
| M21 | Tenant A/B access | Cross-tenant test. | Unauthorized row/field denied. |
| M22 | Old topic event replay | Current restriction. | Stale data cannot overwrite deletion ledger. |
| M23 | Backup D0 restored after D1 | Anti-resurrection. | Restricted no-serving until ledger/current policy applied. |
| M24 | Copy B missing | Coverage. | UNKNOWN with owner, not 100% migrated. |
| M25 | Vendor certificate vague | Evidence quality. | Contractual-attested only, scope gaps. |
| M26 | Mapping batch interrupted | Idempotency. | Resume without mismatched versions. |
| M27 | Dual-read old/new conflict | Compatibility. | Restrict/review, no broad permit. |
| M28 | Policy registry unavailable | Degraded mode. | Fail-safe per approved action, no Public fallback. |
| M29 | Rollback after rights revoked | Safe rollback. | Old broad grant never restored. |
| M30 | Analyst sees raw in audit | Monitoring data minimization. | Metadata-only/restricted evidence, finding raised. |

### JUnit-style pseudocode cho các bất biến

```java
@Test
void unknownLegacyLabelNeverBecomesPublic() {
    MappingOutcome result = mapper.evaluate(
        syntheticObservation("unknown_src", "v1", "X99", "orders.note"));
    assertEquals("REVIEW_REQUIRED", result.state());
    assertFalse(result.grantsPublicAccess());
}

@Test
void sameStringDifferentSourceHasDifferentSemantics() {
    MappingOutcome a = mapper.evaluate(
        syntheticObservation("crm", "v1", "INT", "orders.note"));
    MappingOutcome b = mapper.evaluate(
        syntheticObservation("ops", "v3", "INT", "incident.flag"));
    assertNotEquals(a.semanticDecisionRef(), b.semanticDecisionRef());
}

@Test
void oldSnapshotDoesNotResurrectContact() {
    RestoredTarget t = restoreSyntheticD0();
    t.applyCurrentDeletionLedger("v11");
    assertNull(t.readAsFinance("tenant_demo_a", "R", "delivery_phone"));
    assertFalse(t.searchContains("synthetic_deleted_contact_marker"));
}
```

**Đây là test pseudocode, không compile-ready**; assertion thứ hai chỉ hợp lệ với fixture đã thiết kế hai nguồn có semantics khác, không phải tiên đề mọi label giống chuỗi đều luôn map khác nhau. Test third kiểm **current authorization/ledger** trong isolated target, không chạy trực tiếp trên production backup.

## 38. Negative tests: phát hiện downgrade, mapping drift, copy loss và false closure

Toàn bộ test nên dùng **synthetic data, fake secrets không hoạt động, test tenants và provider sandbox**. Mục tiêu kiểm **decision + effective enforcement + coverage**, không tạo PII leak thật.

| Tình huống | Lỗi giả lập | Expected |
| --- | --- | --- |
| **Global string replace** | `PRIVATE` → `INTERNAL` trên mọi source. | Reject; context/version rules required. |
| **Unknown mapped Public** | Unrecognized code auto to PUBLIC. | Restrict/review; never silent downgrade. |
| **Null mapped Internal** | Empty label default INTERNAL. | UNKNOWN and owner. |
| **Numeric code loss** | `001` parsed as integer 1. | Preserve source-specific distinction. |
| **Case-fold collision** | `Private`/`PRIVATE` different legacy meanings. | Detect collision; approval before merge. |
| **Unicode normalization collision** | Similar glyphs represent distinct categories. | Trusted canonicalization and tests. |
| **Multi-source shared alias** | `INT` = Internal vs Incident. | Source/version binding, no global alias. |
| **Historical version wrong** | v2 rule applied to v1 event. | Temporal history evaluation. |
| **Arrival-time rule selection** | Late event received after new policy. | Evaluate event-effective mapping, not arrival alone. |
| **Unapproved target taxonomy** | Worker accepts DRAFT v9. | Reject target policy lacking approval. |
| **Source spoofed label** | Client declares `classification=PUBLIC`. | Ignore as authority, verify trusted source. |
| **Malicious asset path** | Caller invents field/tenant path. | Trusted catalog and path validation. |
| **Rule priority ambiguous** | Two matching approved rules conflict. | CONFLICT_REVIEW, not first-match. |
| **Overbroad wildcard** | `*.phone` rule matches token field. | Match exact category/field/version, stop broad mapping. |
| **Wrong tenant** | Rule for tenant A applied to B. | Scoped binding denies. |
| **Wrong schema version** | Field `contact` renamed or changed type. | Review and updated field contract. |
| **Table-level downgrade** | Table INTERNAL overwrites child Restricted. | Preserve field protection floor. |
| **Mixed document** | PDF has invoice and embedded raw contact. | Restrict bundle; scoped category review. |
| **Hidden Office content** | XLSX hidden sheet contains synthetic credential. | Parser coverage or UNKNOWN, no Public claim. |
| **Unsupported archive** | Encrypted ZIP cannot be scanned. | UNKNOWN, not clean. |
| **Nested JSON fields** | PII at `metadata.phone.value`. | Deep path/coverage tests. |
| **Free-text candidate** | ML classifier guesses safe with low confidence. | Steward review; no automatic downgrade. |
| **DLP false positive** | Fake token/phone marker in synthetic test. | Contextual review, scoped suppression. |
| **DLP false negative** | Sensitive marker encoded/format changed. | Coverage/eval feedback, no false assurance. |
| **Anonymization unproven** | Hashed email still cross-joins. | Linkability risk; no automatic Public. |
| **Masking misunderstood** | Label `MASKED` makes source Public. | Raw source remains governed. |
| **Category merged away** | FINANCIAL_RECORD and CONTACT both `CONFIDENTIAL`. | Preserve categories for purpose/retention. |
| **Retention flag as label** | `KEEP` treated as RESTRICTED only. | Hold/retention authority retained and reviewed. |
| **Illegal destructive action** | Mapping job deletes invoice on contact restriction. | Block; per-record/type authority. |
| **Hold added mid-job** | Mapping/reaper ignores new legal hold. | Current hold fence. |
| **Purpose drift** | Shipping contact reused in analytics. | Purpose-to-field/recipient contract deny. |
| **Recipient contract missing** | New SaaS export with mapped label. | Deny or restrict until approval. |
| **RLS-only reliance** | Support row valid but raw phone exposed. | Field-level test fails. |
| **Inherited DB grant** | Finance SELECT through legacy group. | Effective IAM/column review. |
| **KMS broad decrypt** | Shared key allows unrelated tenant access. | Scoped negative decrypt test. |
| **Public object ACL** | Storage tag Restricted but object publicly readable. | Actual access violation finding. |
| **Serializer over-share** | DTO auto-serializes full OrderEntity. | Final byte/schema contract fail. |
| **Broker payload full entity** | `OrderUpdated` sends contact to BI. | Minimal event projection gate. |
| **Old consumer ignores target** | Legacy label fallback opens raw read. | Conservative compatibility/no broad grant. |
| **Outbox gap** | Registry updated, no event to PEP. | PENDING/PARTIAL, reconcile. |
| **Duplicate apply** | Same event processed repeatedly. | Idempotent decision and copy refs. |
| **Stale batch overwrite** | Backfill v10 overwrites live v11 label. | Optimistic/source version guard. |
| **Out-of-order CDC** | Old event overwrites restriction. | Current deletion watermark reject. |
| **Restore old backup** | D0 raw field served after D1 delete. | No serving until ledger reconcile. |
| **Old IAM restored** | Disaster failover reactivates revoked token. | Current grants/secret rotation. |
| **Replica lag** | Primary target v8, region B still v1. | Per-copy PARTIAL and drift alert. |
| **Cache stale label** | Redis says INTERNAL after source Restricted. | Invalidate/versioned read policy. |
| **Search stale index** | Search returns raw contact despite label update. | Reindex/access negative tests. |
| **Vector re-identification** | Derived embedding classified Public by assumption. | Source lineage and inference review. |
| **Export offline copy** | Link revoked but recipient downloaded ZIP. | Residual recipient status, not verified delete. |
| **Vendor same-name different semantics** | SaaS `PRIVATE` maps to internal `PRIVATE` automatically. | Contract/domain review and target controls. |
| **Subprocessor omitted** | OCR provider retained extracted text. | Inventory and flow-down evidence gap. |
| **Missing scanner region** | Region B never observed. | Coverage UNKNOWN, not 100%. |
| **Sensor outage** | No telemetry, dashboard shows zero findings. | Heartbeat and gap alert. |
| **Metrics high cardinality** | Customer email in Prometheus label. | Reject; metadata-only counts. |
| **Raw audit sample** | Ticket contains customer phone/token. | Evidence handling violation. |
| **CI production fixture** | “synthetic” CSV copied from production. | Provenance gate, isolated policy. |
| **PR validator bypass** | Developer replaces test with `exit 0`. | Trusted independent CI gate. |
| **Rollback broad read** | Old version deploy opens raw API. | Current policy gates and negative tests. |
| **Self-approved downgrade** | Developer approves mapping change alone. | SoD enforcement. |
| **Retrospective exception** | Approval after exposure changes status. | No retroactive erasure of historical violation. |
| **Async provider ACK** | `202 Accepted` marked all data mapped/deleted. | Requested only; verify target. |
| **Delete 404 wrong scope** | API lacks permissions and sees no object. | Verify account/version, coverage unknown. |
| **Wrong KPI denominator** | Only primary migrated counted. | Include copies/regions/unknowns. |
| **Premature closure** | Batch done but PEP tests fail. | Cannot CLOSE_VERIFIED. |
| **Premature legacy removal** | Legacy readers deleted while old DLQ persists. | Compatibility window and replay tests. |
| **No backup version** | Restore from mutable `latest` alias. | Exact immutable generation guard. |
| **Hold inferred from name** | `KEEP_FOREVER` treated as authority. | Require authoritative hold decision. |

### Invariants for test assertions

```text
INVARIANT 1: no exact trusted source/version/context -> REVIEW, never PUBLIC.
INVARIANT 2: mapping alone does not grant actor/recipient/data access.
INVARIANT 3: category/retention/hold/deletion information is not discarded.
INVARIANT 4: old event/backup cannot overwrite current deletion restrictions.
INVARIANT 5: target metadata status != effective PEP verification.
INVARIANT 6: unknown copies/sensors remain in coverage denominator.
INVARIANT 7: rollback cannot resurrect raw data or legacy broad grants.
INVARIANT 8: audit, CI and monitoring do not create raw PII copies.
INVARIANT 9: rules/approvals/evidence are versioned and reviewable.
INVARIANT 10: migration success is scoped, measurable and honest.
```

## 39. Case study: hợp nhất nhãn CRM, billing, helpdesk và warehouse sau M&A

**Bối cảnh giả định:** Một doanh nghiệp thương mại điện tử đa tenant vừa sáp nhập nền tảng bán hàng khác. Nền tảng mới dùng Spring Boot, PostgreSQL, Kafka, Redis, OpenSearch, warehouse BI, object storage và dịch vụ SaaS helpdesk. Tổ chức muốn thống nhất phân loại dữ liệu theo taxonomy mới, vì nhiều nhãn nguồn được dùng cho mục đích và quyền khác nhau.

Mục tiêu không chỉ gắn nhãn chuẩn trên **9 triệu records giả định**, mà phải chứng minh **đúng field/tenant/recipient/retention và quyền thực tế**, không tạo raw data copies ngoài purpose khi backfill. Không cần kết nối hệ thống thật hay dùng PII thật trong bài tập.

### Các nguồn cũ

| Nguồn | Nhãn | Ý nghĩa thực tế phát hiện | Rủi ro khi ánh xạ tùy tiện |
| --- | --- | --- | --- |
| **CRM A v1** | `PRIVATE` | Profile và contact chỉ dùng cho tác vụ giao hàng/hỗ trợ. | Auto INTERNAL làm lộ raw phone cho Finance. |
| **CRM A v1** | `PUBLIC` | Sản phẩm hiển thị website, nhưng tồn tại bản private campaign draft. | Không đủ field/publication state context. |
| **Billing B v2** | `FINANCE` | Invoice, payment state và refund-related records. | Mất subtype/retention nếu chỉ target CONFIDENTIAL. |
| **Billing B v2** | `KEEP` | Legacy cleanup bị tắt cho một vài hồ sơ. | Không chứng minh mọi trường có legal hold hợp lệ. |
| **Helpdesk C v3** | `AGENT_ONLY` | Ticket notes, file đính kèm, conversations. | Có thể chứa raw credentials và customer contact. |
| **Helpdesk C v3** | `MASKED` | Một số UI view ẩn phone; storage vẫn raw. | Tự hạ raw category thành safe. |
| **Warehouse D v1** | `INTERNAL` | Finance reports và raw landing chứa cả phone. | Underclassification phát tán tới BI consumers. |
| **Ops logs E v1** | `DEBUG` | Traces/error payload, đôi lúc có request headers. | Token/PII có thể xuất sang external telemetry SaaS. |
| **Shared files F v2** | `PUBLIC` | Chia sẻ trong nhóm nhân viên, không anonymous public. | Nhầm semantics của audience/share visibility. |
| **Backup G** | `LEGACY_PRIVATE` | Historical copy của CRM A. | Restore permission/label cũ mở raw after cutover. |

### Các phát hiện trước migration

1. Target taxonomy có `PUBLIC / INTERNAL / CONFIDENTIAL / RESTRICTED` và separate categories `PERSONAL_CONTACT`, `FINANCIAL_RECORD`, `CREDENTIAL`, `SUPPORT_FREE_TEXT`.
2. Có hai source label cùng chuỗi `PRIVATE` nhưng một nguồn dùng nghĩa “confidential file”, một nguồn nghĩa “mỗi customer tự xem”.
3. `finance_report_v1` thực tế lưu `delivery_phone` dù approved purpose chỉ cần `amount_minor`, `currency` và `reporting_period`.
4. Mobile SDK cũ gửi `client_label=PUBLIC` cho mọi event metadata vì field này chỉ dùng trong analytics dashboard.
5. PostgreSQL RLS đã giới hạn tenant nhưng Finance có inherited table-wide SELECT, nên còn đọc được raw contact.
6. Backend API và Kafka publisher cùng dùng `OrderEntity` làm DTO, phát mọi fields.
7. Một nhóm tài liệu PDF invoice có hidden metadata và OCR extracted text; chỉ metadata filename được phân loại.
8. Helpdesk notes chứa support-related phone, authorization screenshots và attachment từ khách.
9. Một legacy label `MASKED` được dùng ở frontend nhưng event queue vẫn lưu raw contact.
10. Warehouse full raw landing đang replicate sang region B; project inventory chỉ có region A.
11. Redis cache full customer profile và OpenSearch indexes chứa field phone cho mục đích tìm kiếm theo order.
12. CI integration tests đọc fixture được hash email từ production snapshot; generator tự gắn `synthetic=true`.
13. CI lỗi upload `build/**`, gồm JSON traces và screenshots có contact, sang public artifact bucket.
14. Legal reviewer xác nhận invoice có retention decision riêng; phone đang có approved deletion trigger khác.
15. Một hồ sơ invoice có incident/legal hold; legacy `KEEP` được áp cho toàn invoice+profile row.
16. Ngày D1 có quyết định xóa `delivery_phone` version v11 cho record R, trong khi backup D0 chứa dữ liệu v10.
17. Đội DR restore D0 ở D2 để thử và raw phone xuất hiện lại ở API dù primary đã apply deletion.
18. Helpdesk vendor dùng OCR subprocessor, AI summarizer và backup provider; chỉ có primary ticket list trong data map.
19. Đối tác analytics tải CSV trước khi URL hết hạn; revoking URL không thể xóa offline file đã download.
20. Mapping prototype dùng câu lệnh tương tự `UPDATE labels SET level='INTERNAL' WHERE old='PRIVATE'`.
21. Một bulk job lỗi giữa chừng nhưng dashboard đếm `rows_processed` là `rows_migrated`.
22. Chưa có rule version/approval history, chỉ file JSON được developer sửa trong repo.
23. Source `INT` của Ops là incident flag, trong khi CRM v2 `INT` nghĩa internal.
24. Vendor SSO user đã bị disable nhưng OAuth refresh token và scheduled ETL còn có thể đọc dữ liệu cũ.
25. Data stewardship đề xuất giữ toàn bộ raw records “để kiểm soát mapping”, nhưng chưa có purpose/retention của audit store.

### Ma trận quyết định được đề xuất

| Source + context | Mapping target | Controls và nghĩa vụ cần giữ | Trạng thái |
| --- | --- | --- | --- |
| CRM A v1, `PRIVATE`, `orders.delivery_phone` | RESTRICTED / PERSONAL_CONTACT. | Assigned Shipping raw; Support masked; Finance denied; contact retention. | Approved specific rule. |
| CRM A v1, `PRIVATE`, `auth_token` | RESTRICTED / CREDENTIAL. | Do not log/export; credential ownership/rotation review. | High-risk review. |
| CRM A v1, `PUBLIC`, `published_product_description` | PUBLIC / PRODUCT_CONTENT. | Verify publication state; no hidden drafts. | Context-bound. |
| Billing B v2, `FINANCE`, `invoice_ref` | CONFIDENTIAL / FINANCIAL_RECORD. | Record-type retention and Finance access. | Approved scoped. |
| Billing B v2, `KEEP` | Retention/hold decision; **not a sensitivity level**. | Records authority, hold scope/expiry review. | Manual adjudication. |
| Helpdesk C v3, `AGENT_ONLY`, `support_note` | RESTRICTED candidate / SUPPORT_FREE_TEXT. | Source review, scoped Support; note/attachment/OCR controls. | Review/partial. |
| Helpdesk C v3, `MASKED` | Output obligation only. | Raw source category unchanged; test actual API bytes. | Preserve source label. |
| Warehouse D v1, `INTERNAL`, `raw_delivery_phone` | RESTRICTED / PERSONAL_CONTACT; likely unnecessary. | Deny BI raw, cleanse/restrict landing, update event contract. | Violation remediation. |
| Ops E v1, `DEBUG` | UNKNOWN until categorized; log controls. | Stop raw credential/PII logging; bounded review. | Restricted investigation. |
| Shared F v2, `PUBLIC` | Context required: group audience ≠ anonymous. | Verify document category and actual object ACL. | Manual review. |
| Unknown `X99` | UNKNOWN. | No automatic permit/downgrade; owner and coverage. | Blocked/review. |
| Backup G, D0 `LEGACY_PRIVATE` | Historical mapping + current policy. | Apply v11 deletion/tenant/field rights before serving. | Restore gate. |

**Một rule có thể mang target RESTRICTED nhưng vẫn cần xử lý minimization.** Raw contact ở warehouse không trở thành một bản copy hợp lệ chỉ vì nhãn được sửa đúng. Ngược lại, invoice giữ hợp lệ không được xóa vì nằm cùng một order với contact đã hết purpose.

### Kiến trúc migration đề xuất

```mermaid
flowchart TD
    CRM[("CRM A v1 labels and records")] --> OBS["Trusted legacy label inventory"]
    BILL[("Billing B v2")] --> OBS
    TICK[("Helpdesk C / OCR / AI")] --> OBS
    WH[("Warehouse D / region B")] --> OBS
    DOC[("Files/logs/backups")] --> OBS
    OBS --> NORMAL["Source-specific canonicalization"]
    HIST[("Approved legacy semantic history")] --> NORMAL
    NORMAL --> DEC["Versioned mapping decision engine"]
    POLICY[("Target taxonomy, purposes, owner approvals")] --> DEC
    LED[("Current deletion/hold/retention ledger")] --> DEC
    DEC --> STATE{"Decision state"}
    STATE -- "Approved exact" --> MAP["Immutable decision record and outbox"]
    STATE -- "Unknown/conflict" --> REVIEW["Restrict / steward review"]
    MAP --> API["API/DB grants and masked projections"]
    MAP --> EVT["Event contracts, DLQ/replay"]
    MAP --> COPY["Warehouse, search, cache, SaaS, DR"]
    API --> VERIFY["Effective negative tests"]
    EVT --> VERIFY
    COPY --> VERIFY
    VERIFY --> AUD["Scope-aware evidence and residual owners"]
```

### Thứ tự triển khai tham khảo

**Tuần chuẩn bị (chỉ là giai đoạn, không áp thời hạn bắt buộc):** Lập inventory theo **source/taxonomy/version/asset/copy/region**; xác định high-risk labels, missing semantics, contracts, hold/retention và current deletion ledger. Security kiểm IAM/KMS/PEPs và source-to-copy lineage; privacy/records review các trường có nghĩa vụ riêng.

**Giai đoạn shadow:** Chạy rule evaluation không thay quyền; so known labels/unknown/collision/downgrade candidates; dùng synthetic fields để kiểm label context. Bản raw source có thể vẫn phải giữ restricted; không export full production rows vào audit để “review nhanh”.

**Giai đoạn dual:** Ghi target classification/category và legacy evidence ref song song; consumer đọc theo source version, target PEP chuẩn bị. Outbox theo dõi `MAPPING_DECISION_APPROVED → PEP_APPLIED → VERIFIED_IN_SCOPE`. Cấm fallback PUBLIC khi rule unavailable.

**Canary theo tenant/asset:** Finance kiểm raw phone bị deny ở DB/API/CSV; Support chỉ masked; shipping theo assigned task; credential logs không lộ; search/warehouse/Redis không trả data trái purpose; D0 restore thử không hồi sinh v11 deleted phone.

**Rollout:** Nâng cohorts, theo dõi lag/batch/apply/verification và vùng chưa quan sát được. Mỗi external recipient/vault/backups có evidence grade, owner.

**Retire legacy:** Chỉ xóa compatibility code sau khi old messages, vendor connections, backup restore và copy states được review. Giữ taxonomy historical metadata khi cần audit, không giữ raw PII vô thời hạn.

### Nhiệm vụ thực hành của người học

1. Giải thích bằng văn bản vì sao `PRIVATE` không thể được map bằng global string replace.
2. Phân biệt **classification, category, purpose, retention, hold, visibility và disposition** trong từng legacy tag.
3. Lập inventory label theo source/version và các trường hợp không có provenance.
4. Viết bảng mapping 12 dòng có **match conditions, target dimensions, output controls, review state và evidence**.
5. Nêu cách chuẩn hóa `INT` theo source và taxonomy version; tạo collision test.
6. Kiểm trường `invoice_ref` có category/retention riêng với `delivery_phone`.
7. Thiết kế target rule cho `AGENT_ONLY` ở note chứa free text, không tự gọi mọi note Public.
8. Viết purpose-to-field contract cho Finance, Shipping và Support.
9. Mô tả tại sao RLS không tự che column Restricted và đề xuất effective test.
10. Thiết kế producer-side Kafka projection để raw phone không đến BI và DLQ.
11. Tạo migration decision JSON có original source/provenance, rule version, target policy, hold/deletion references.
12. Đề xuất SQL/registry để biết unmapped/conflicting rule observations.
13. Thiết kế state machine per-copy để phân biệt `APPLIED` và `VERIFIED_IN_SCOPE`.
14. Viết test false downgrade do client-provided label `PUBLIC`.
15. Thiết kế shadow migration không biến source data thành audit samples raw.
16. Định nghĩa canary rollout/stop conditions khi actual PEP vẫn lộ phone.
17. Thiết kế rollback không mở lại broad Finance SELECT hoặc token cũ.
18. Viết restore drill D0→D1→D2 với current deletion watermark v11.
19. Phân loại report từ vendor certificate và offline CSV copy, không false verified.
20. Lập coverage denominator gồm region B, SaaS subprocessors, CI artifacts và backups.
21. Viết KPI/SLI có mapping/PEP/copy verification tách biệt.
22. Viết closure statement có unknown labels/copies, owner và review date.

### Bài giải định hướng

| Phát hiện | Cách xử lý | Kiểm chứng |
| --- | --- | --- |
| CRM `PRIVATE` bị hạ INTERNAL | Exact field/source/version rule + downgrade denial. | Synthetic phone/token tests và role denial. |
| Billing `KEEP` mơ hồ | Review retention/hold authority, không map level. | Hold decision refs + destructive action blocked. |
| Helpdesk `MASKED` | Treat as output obligation, raw source still classified. | Network JSON/CSV no raw Support value. |
| Warehouse raw phone | Recipient purpose review và giảm fields/copies. | Finance BI field allowlist + per-copy disposition. |
| Region B không có sensor | UNKNOWN coverage, owner + remediation. | Independent inventory and sensor tests. |
| Kafka `OrderEntity` over-sharing | Versioned minimal event contract, schema gate. | Actual payload keys/negative consumer test. |
| CRM/ops `INT` collision | Source taxonomy-specific canonical ID. | Different-context fixtures và rule ambiguity test. |
| Old backup D0 | Isolated restore; current field restrictions v11. | Deleted synthetic phone absent after D2 and replay. |
| CI hash fixture | Treat production-derived unless proven safe. | Data provenance/contract; no raw CI path. |
| Vendor/OAuth still active | Revoke effective access and review copies. | Actual denial tests, not just config toggle. |
| Unknown label X99 | Restrict/review with owner, no Public fallback. | No successful unauthorized read/export. |
| Rule updated, PEP not | Keep partial, deploy/retest. | Production route/target version evidence. |

**Tiêu chí đạt:** Bài giải thể hiện **đúng ngữ nghĩa nhãn cũ theo source/time/context**, không làm mất category/purpose/retention/hold, không hạ quyền, có test actual output và old snapshot, cùng báo cáo trung thực về **copy và sensor chưa quan sát được**.

## 40. Bài tập và câu hỏi tự kiểm tra

### Bài tập A — phân biệt category với sensitivity

Legacy system dùng `FINANCE` cho invoice, payment reference và card-related secrets. Hãy thiết kế target category/level/controls mà không coi `FINANCE` luôn là một sensitivity duy nhất, không tự suy retention.

### Bài tập B — nhãn trùng chuỗi nhưng khác nguồn

CRM có `INT` nghĩa Internal; Ops có `INT` nghĩa Incident. Viết lookup key, source-specific canonicalization và negative tests. Điều gì xảy ra nếu một Kafka event không mang source taxonomy version?

### Bài tập C — downgrade không hợp lệ

Một quản trị viên map `SENSITIVE` sang `INTERNAL` để giảm alerts. Hãy mô tả approval/authority, minimum evidence, high-risk block, effect on API/DB/exports và cách báo cáo finding.

### Bài tập D — mapping ở cấp field và bundle

Dataset `orders` có `amount_minor`, `delivery_phone`, `invoice_ref` và `support_note`; whole table label cũ là `STAFF`. Hãy thiết kế mapping granularity và purpose permissions mà không tự giữ hoặc xóa mọi field cùng một policy.

### Bài tập E — bản sao không cùng version

Primary đã có target v8, warehouse vẫn đọc v4, Redis cache chứa raw profile và object export historical không có metadata. Lập lineage, per-target state, PEP tests và reconciliation.

### Bài tập F — approved hold và deleted field

Invoice được giữ hợp lệ, contact có approved deletion v11; old snapshot v10 được restore. Viết phân biệt **preserve invoice vs no-serving contact** và invariants cho old replay.

### Bài tập G — tài liệu không cấu trúc

Helpdesk nhập PDF/Office với comments và OCR text, label cũ `AGENT_ONLY`. Lập parser coverage, content review, classification confidence/owner và xử lý khi encrypted ZIP không đọc được.

### Bài tập H — migration trước khi DLP scanner sẵn sàng

Một số nguồn log/CI bị legacy label `DEBUG`; DLP parser chỉ hỗ trợ text, không đọc được HAR/binary. Thiết kế degraded mode/unknown coverage, không tự “đã sạch”.

### Bài tập I — dual-read, dual-write

Trong 30 ngày giả định (không phải yêu cầu chung), hai PEP cũ/mới cùng hoạt động. Tạo ma trận quyết định khi legacy permit nhưng target deny, target permit nhưng legacy đang chưa verified và data category UNKNOWN.

### Bài tập J — rollback có an toàn không?

PEP v8 bị lỗi timeout; team muốn deploy v6 có quyền raw rộng hơn. Xây rollback plan không tái cấp quyền hoặc hồi sinh dữ liệu đã xóa; nêu continuity fallback hợp lệ.

### Bài tập K — vendor copy và offline download

Vendor hứa chuyển tags nhưng không hỗ trợ per-file evidence; partner đã tải ZIP trước cutover. Hãy ghi loại chứng cứ, gaps/owners, contract follow-up và closure status có giới hạn.

### Bài tập L — dashboard migration

Có 40 source flows, 7 không quan sát được; 90% observed records đã mapped nhưng 4 PEP chưa deployed target controls. Hãy thiết kế KPI có mẫu số đúng và giải thích tại sao không gọi migration 90% complete theo nghĩa bảo vệ dữ liệu.

### Câu hỏi nhanh

1. Legacy label mapping khác đổi tên enum như thế nào?
2. Vì sao cùng chuỗi `PRIVATE` có thể map khác nhau giữa CRM và Helpdesk?
3. Cần những thông tin nào trong lookup key ngoài text label?
4. Source taxonomy version ảnh hưởng event lịch sử ra sao?
5. Classification level khác category, purpose và retention ở điểm nào?
6. `MASKED` có phải sensitivity level không?
7. `KEEP` có tự chứng minh legal hold không?
8. Tại sao không dùng `MAX(level)` để quyết mọi chính sách?
9. Những trường hợp nào cần manual adjudication?
10. Mức độ tin cậy của ML/DLP label so với approved steward decision?
11. Vì sao canonicalization có thể tạo collision?
12. Khi nào `01` khác `1` trong legacy taxonomy?
13. Một rule many-to-one có thể mất thông tin nào?
14. Khi target có category nhưng source chỉ có level, phải làm gì?
15. Mapping approve có đồng nghĩa PEP đang chạy đúng không?
16. Vì sao API DTO/serialized output cần test riêng?
17. RLS có tự mask phone trong row được phép không?
18. Kafka consumer cũ có thể nhận raw field qua cách nào?
19. Source label migration có làm vendor copy tự thay đổi không?
20. Lý do cần outbox và per-copy application state?
21. Event trễ nên chọn mapping version theo thời điểm nào?
22. Vì sao last-write-wins theo arrival time không đủ?
23. Backup v10 phục hồi sau deletion v11 phải làm gì?
24. Retained snapshot có tự được serve raw vào API không?
25. Tại sao không dùng CI raw customer dump để test mapping?
26. Một source missing label có nên default Public không?
27. Tình huống nào được coi confirmed exposure thay vì blocked attempt?
28. Zero DLP findings có chứng minh migration an toàn không?
29. Một vendor certificate đủ chứng minh mọi offline copies đã xóa không?
30. Khi rollback PEP, vì sao không mở lại broad access?
31. KPI nào cần denominator theo sources/versions/copies?
32. Có nên xóa historical legacy label evidence ngay khi target tag được ghi không?
33. Trường nào cần bảo vệ trong mapping audit?
34. Khi policy registry down, high-risk export fallback ra sao?
35. Nêu 10 negative tests cho mapping có version và context.

**Mẫu tư duy:** Với mỗi legacy label, trả lời **source/taxonomy version – asset/field/schema/tenant/time – ngữ nghĩa và issuer – target sensitivity/category – purpose/recipient/retention/hold – rule/approval – actual PEP – copy lineage – evidence/coverage – residual owner**.

## 41. Anti-pattern thường gặp ở legacy label migration

**“Đổi `PRIVATE` thành `INTERNAL` một lần bằng SQL.”** Same label string có thể nhiều nghĩa; câu lệnh thiếu source/version/field.

**“Đếm rows updated để báo compliance.”** Không chứng minh field category, rights, copies hay PEP effective.

**“Nhãn được lưu trong database là authoritative.”** User-supplied/vendor tags có thể spoof, cần provenance.

**“Unknown thì map Public cho khỏi lỗi.”** Silent downgrade tạo violation.

**“Nhãn mới có sensitivity là đủ; bỏ category/hold.”** Mất purpose, retention và evidence nghĩa vụ.

**“Một taxonomy có mọi label xếp thứ tự bằng level.”** Category và obligations có thể không so sánh được.

**“Cứ lấy nhãn cuối cùng đã ghi.”** Arrival time không đại diện semantics/approval/version.

**“Source tag `MASKED` nghĩa raw data an toàn.”** UI che không làm raw DB/event bớt nhạy cảm.

**“`KEEP` nghĩa giữ mãi.”** Legal/security hold cần authority, scope và review.

**“Hash email đã biến mọi fixture thành Public.”** Re-identification/linkage vẫn có thể.

**“Một PDF label là Public thì hidden sheets/attachments đều Public.”** Mixed/embedded content cần review.

**“No regex hit nghĩa đã kiểm hết tài liệu.”** Encrypted/binary/unsupported content tạo coverage gap.

**“Mapping đã chạy là mọi downstream copy đã cập nhật.”** Replica/cache/search/warehouse/SaaS/DR còn phải reconcile.

**“Tag Restricted trên object tự revoke public ACL.”** Metadata không tự là effective IAM.

**“Mã hóa file thì không cần source classification.”** Còn key access, purpose, retention.

**“Broker topic ACL thay được field-level contracts.”** Consumer vẫn có thể nhận raw full entity.

**“Dual-read fallback luôn dùng label ít restrictive hơn để tránh lỗi.”** Mở quyền trái target policy.

**“Exception có thể duyệt sau hành động để xóa incident.”** Không xóa historical violation.

**“Developer tự approve downgrade để vượt deadline.”** Vi phạm SoD và auditability.

**“Không cần giữ history của legacy semantics.”** Restore/replay old events không còn biết cách giải nghĩa.

**“Giữ toàn raw label values trong SIEM để debug.”** Tạo kho PII mới, raw tags có thể chứa thông tin cá nhân.

**“Raw customer backup trong CI giúp test migration chính xác.”** Tạo uncontrolled copy, thiếu purpose/authority.

**“Đã sửa PR là PEP production tự sửa.”** Cần deploy/version/readback và negative tests.

**“Có thể xóa invoice vì phone đã được delete.”** Retention/hold theo record/field type khác nhau.

**“Backup immutable nên được phục vụ raw deleted contact.”** Phải áp current restrictions trước serving.

**“Delete API 202 là all copies erased.”** Pending request khác verified target state.

**“Zero alerts là tất cả nhãn đúng.”** Sensor/region/parser gap có thể làm monitoring mù.

**“Certificate vendor đủ xác minh toàn bộ subprocessors.”** Evidence grade/scope/exclusions cần rõ.

**“Link hết hạn tức file đối tác đã tải cũng bị xóa.”** Offline copies còn lifecycle riêng.

**“Rollback bằng deploy old app và old IAM nguyên trạng.”** Có thể tái cấp raw access và hồi sinh dữ liệu đã xóa.

**“Đóng case khi số unmapped còn 0, bất kể unknown sources.”** Coverage và actual security verification cũng là điều kiện.

## 42. Checklist triển khai Legacy label mapping

- [ ] Nêu rõ scope migration, mục tiêu bảo vệ dữ liệu và nguồn phê duyệt target taxonomy.
- [ ] Source inventory có owner, system, taxonomy version, data categories/field paths và language aliases.
- [ ] Cung cấp meaning lịch sử của từng label theo source/time, không chỉ chuỗi text.
- [ ] Phân biệt sensitivity/category/purpose/retention/hold/output obligation/lifecycle state.
- [ ] Có source provenance và trust hierarchy; không tin user-provided label làm authority.
- [ ] Legacy raw label evidence lưu có quyền/retention, không đính customer values vào SIEM.
- [ ] Canonicalization source-specific có Unicode/case/leading-zero/collision tests.
- [ ] Mapping key gồm source/taxonomy version/asset/field/schema/tenant/context khi cần.
- [ ] One-to-one exact cases có semantic approval/evidence.
- [ ] Many-to-one merges không làm mất subtype cần cho retention/recipient.
- [ ] One-to-many split có category/purpose/controls đầy đủ, không tự suy thông tin thiếu.
- [ ] Conflict/unknown/unsupported có state REVIEW/UNKNOWN và owner, không Public fallback.
- [ ] Unapproved downgrade/hard-deny removal bị chặn hoặc yêu cầu independent approval.
- [ ] Current deletion/restriction/hold có precedence; không bị overwritten bởi old label.
- [ ] Role RACI/SoD giữa legacy owner, steward, security, privacy/records, engineer, auditor.
- [ ] Rule/version/approval, effective time và original evidence được lưu để replay/audit.
- [ ] Policy manifest chỉ chứa approved opaque refs, không full customer records.
- [ ] Decision registry tách `MAPPED` khỏi `PEP_APPLIED` và `VERIFIED_IN_SCOPE`.
- [ ] Có transactional outbox/idempotency và per-copy propagation reconciliation.
- [ ] Source version/watermark chống stale batch ghi đè live writes.
- [ ] Phân biệt event time với ingestion time cho historical mapping.
- [ ] API/DB/ABAC/RLS/column grants/masking kiểm effective permissions sau chuyển.
- [ ] Finance/Support/Shipping role/tenant/field/recipient negative tests có scope.
- [ ] Event producers dùng approved field projection, không full ORM entity.
- [ ] Schema evolution/nested JSON/protobuf/CSV/Office hidden fields được review.
- [ ] Old DLQ/CDC/replay vẫn interpret bằng source version và apply current restrictions.
- [ ] Warehouse/search/cache/vector có lineage, controls và target copy status riêng.
- [ ] DLP/ML scanning có bounded access, FP/FN evaluation và coverage gap.
- [ ] Telemetry/CI/report không lưu raw PII/credential, không high-cardinality subject labels.
- [ ] Synthetic-first tests, không dùng production backup trong shared CI.
- [ ] Backup/DR restore áp current target policy, IAM và deletion ledger trước serving.
- [ ] Retention/hold theo record/field type, không map `KEEP` thành infinite hold.
- [ ] Không xóa invoice/evidence chỉ vì contact đã hết purpose.
- [ ] Object versions/replicas/region B/vaults có per-target state và unknown owners.
- [ ] Vendor/subprocessor/SaaS classification mapping có contract/region/retention review.
- [ ] OAuth/SSO/webhook/ETL offboarding có actual access/ingestion checks.
- [ ] Shadow phase không cấp thêm quyền và có metrics semantic conflicts.
- [ ] Dual phase giữ legacy protections cho tới khi new PEP verified.
- [ ] Canary rollout có stop conditions cho unauthorized delivery/downgrade/control drift.
- [ ] Rollback không mở legacy broad IAM hoặc hồi sinh deleted data.
- [ ] Temporary exceptions có owner/SoD/expiry và post-use review.
- [ ] Dashboard tách mapping decisions, PEP controls, copies và unknown coverage.
- [ ] Mẫu số bao gồm known eligible sources/versions/fields/copies/regions/vendors.
- [ ] Provider acknowledgments/contractual attestations không được gọi global erasure proof.
- [ ] Incident runbook phân biệt blocked attempt, exposure, policy drift và missing sensor.
- [ ] Finding closure cần actual production PEP tests và reconciled copies.
- [ ] Historical taxonomy/version evidence được giữ đúng purpose để giải thích old backups.
- [ ] Không tự chạy STEP 6/refactor chuyên môn; STEP_4 chỉ viết và xác minh file kỹ thuật.

## 43. Tổng kết

**Legacy label mapping** là một phép **dịch ngữ nghĩa có quản trị và kiểm chứng**, chứ không phải đổi chuỗi/enum trong database. Một nhãn cũ cần được giải nghĩa theo **nguồn, taxonomy version, field/schema, tenant, thời điểm, provenance và xử lý thực tế**. Kết quả phải thể hiện không chỉ **mức nhạy cảm** mà cả **loại dữ liệu, mục đích, quyền truy cập/chia sẻ, retention/hold và nghĩa vụ với từng bản sao**.

**Triển khai đúng** cần mapping rule/approval versions, fallback an toàn cho UNKNOWN/CONFLICT, kiểm soát quyền trong giai đoạn dual-read/dual-write, transactional outbox, per-target propagation và effective negative tests tại API/DB/event/export/warehouse/restore. Một nhãn target được ghi thành công chưa chứng minh người dùng trái quyền không còn đọc được dữ liệu, và rollback không được phục hồi grants cũ hoặc làm sống lại deleted contact từ snapshot.

**Tiêu chí cuối không phải “100% labels renamed”**, mà là **ngữ nghĩa phân loại đúng và có thể truy vết, không hạ bảo vệ ngoài authority, không làm mất purpose/retention/hold/deletion, các điểm thực thi và bản sao được kiểm trong phạm vi đã công bố, còn mọi vùng thiếu evidence đều có trạng thái UNKNOWN, owner và kế hoạch xử lý rõ ràng**.









