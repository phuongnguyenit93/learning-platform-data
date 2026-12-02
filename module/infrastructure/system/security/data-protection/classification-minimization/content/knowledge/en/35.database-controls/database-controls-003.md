# Row classification

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **row classification** (phân loại theo bản ghi/hàng) và phân biệt với **column classification**, **table classification**, **row-level security (RLS)**, tenant isolation, sensitivity labels và purpose-based access control.
- Xác định **bản ghi nào cần nhãn riêng**, nhãn phản ánh rủi ro gì, nguồn phân loại có thẩm quyền là ai, version nhãn, thời điểm hiệu lực và cách xem lại khi dữ liệu thay đổi.
- Thiết kế một taxonomy với các mức như `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` và trạng thái `UNCLASSIFIED/REVIEW_REQUIRED`, nhưng không coi thứ tự mức độ là mô hình duy nhất cho mọi rủi ro.
- Kết hợp **tenant, subject, case, compartment, purpose, lawful/approved processing activity, data category, lifecycle/retention, legal hold** và **role/attribute/relationship** khi đọc, sửa, xuất hoặc xóa bản ghi.
- Hiểu vì sao một nhãn `classification=RESTRICTED` không tự tạo chính sách RLS, và một RLS theo tenant không tự ngăn truy cập dữ liệu vượt need-to-know trong cùng tenant.
- Thiết kế **data inventory, row-label provenance, authorization decision, labeling workflow, concurrency, batch updates, CDC, joins, aggregates, views, caches và exports** với cách truyền nhãn có kiểm chứng.
- Xây dựng ví dụ tham khảo **PostgreSQL SQL/RLS, Java/Spring Boot service boundary, policy YAML, JSON Schema, Python synthetic tests và audit evidence**, cùng các điều kiện triển khai thực tế.
- Phân biệt **masking, omission, projection, pseudonymization và record-level filtering** trong API/BI/analytics; không coi masking một field là thay thế cho việc từ chối toàn bộ hàng khi không đúng quyền.
- Xử lý **reclassification, correction, purpose end, retention, deletion, backup restore và dữ liệu dẫn xuất** mà không mở lại quyền truy cập sai.
- Kiểm thử bằng **authorization matrix, negative cases, synthetic canary, concurrency/role/pool tests, cross-tenant checks** và ghi báo cáo `VERIFIED/PENDING/UNKNOWN` đúng phạm vi.

Bài thuộc chương **Database** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mục tiêu mô-đun là thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ; áp dụng masking, hạn chế thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời. **Row classification** chuyển các nguyên tắc đó vào hệ quản trị dữ liệu khi **cùng một bảng chứa các bản ghi có độ nhạy, chủ thể, căn cứ sử dụng hoặc nghĩa vụ giữ khác nhau**. Không thể chỉ đặt nhãn cho cả bảng rồi xem mọi row là như nhau; đồng thời cũng không thể đặt một cột nhãn rồi mặc định mọi đường truy cập đã tuân chính sách.

## 1. Row classification là gì?

**Row classification** là quy trình **gán và quản lý các thuộc tính phân loại cho một record/hàng cụ thể**, dựa trên bản chất nội dung, nguồn, chủ thể, mục đích, độ nhạy, hoàn cảnh xử lý hoặc các ràng buộc bảo vệ. Nhãn được sử dụng để hỗ trợ ra quyết định về đọc, sửa, xử lý, chia sẻ, lưu và xóa theo scope có thẩm quyền.

Ví dụ, bảng `support_cases` cùng lưu:

- Case C1 hỏi về giờ làm việc, không chứa dữ liệu định danh.
- Case C2 có email, số điện thoại và nội dung hỗ trợ khách hàng.
- Case C3 chứa ảnh giấy tờ/OCR hoặc ghi chú nhạy cảm.
- Case C4 thuộc diện giữ làm chứng cứ cho một tình huống cụ thể.
- Case C5 đã hết mục đích hỗ trợ nhưng còn bản lịch sử cần lifecycle review.

Cả năm row có thể dùng một schema, nhưng **không nhất thiết cùng classification, allowed purpose, access rights, retention và trạng thái phục vụ**.

### Mô hình quyết định

Một record nên được hiểu như:

```text
Row = business fields
    + logical identity / tenant / subject scope
    + classification & data categories
    + purpose / compartment / restrictions
    + source & classification provenance
    + lifecycle state / retention / hold
    + policy version / effective time
```

Không bắt buộc mọi thuộc tính là cột cùng bảng; có thể lưu ở registry/policy service. Điều quan trọng là **một quyết định có thể truy vết tới bản ghi chính xác và phiên bản có hiệu lực**.

## 2. Row classification khác gì với các khái niệm gần nhau?

| Khái niệm | Câu hỏi nó trả lời | Điều nó **không** tự giải quyết |
| --- | --- | --- |
| **Database/table classification** | Toàn DB/bảng chứa nhóm dữ liệu nhạy cảm tới mức nào? | Các hàng khác nhau cùng bảng |
| **Column classification** | Cột `email`, `ocr_text`, `risk_score` nhạy cảm ra sao? | Cùng cột nhưng ý nghĩa theo row khác |
| **Row classification** | Record cụ thể mang nhãn/ràng buộc nào? | Chưa thực thi quyền đọc/xóa |
| **Cell/field value classification** | Giá trị trong ô có nội dung nhạy cảm gì? | Chính sách toàn bộ row và những bản copy |
| **Row-Level Security (RLS)** | DB sẽ lọc/từ chối hàng nào theo principal/context? | Không tự phát hiện hay gán classification |
| **RBAC** | Role nào được thao tác gì? | Không đủ cho tenant, case, purpose động |
| **ABAC** | Thuộc tính actor/resource/context quyết định quyền? | Thuộc tính có đúng/đáng tin không? |
| **ReBAC** | Actor có quan hệ gì với resource? | Không tự xét độ nhạy, retention |
| **Masking** | Khi được trả về, giá trị nào bị che? | Không loại row ngoài scope |
| **Data minimization** | Có cần thu/lưu/đọc dữ liệu này không? | Không tự xác định permission |
| **Retention/deletion** | Khi nào được/đang phải giữ hay xử lý? | Không đồng nghĩa row đã bị hạn chế quyền đọc |
| **Encryption** | Data được bảo vệ khi lưu/truyền? | Application hoặc DBA có quyền decrypt sai scope |

**Row classification là metadata/chính sách về độ nhạy và phạm vi; RLS là một cơ chế thực thi có thể dùng metadata đó**. Một hệ có classification tốt nhưng DB/API không enforce vẫn có rủi ro. Một hệ có RLS nhưng nhãn sai hoặc thiếu purpose cũng có thể cấp quyền quá mức.

## 3. Ví dụ cùng bảng, khác mức độ nhạy

| tenant_ref | case_ref | mô tả nghiệp vụ | classification | trạng thái |
| --- | --- | --- | --- | --- |
| TENANT-A | CASE-101 | Hỏi lịch làm việc | INTERNAL | ACTIVE |
| TENANT-A | CASE-102 | Yêu cầu đổi số điện thoại | CONFIDENTIAL | ACTIVE |
| TENANT-A | CASE-103 | Đính kèm giấy tờ xác minh | RESTRICTED | ACTIVE |
| TENANT-B | CASE-201 | Phản hồi giao hàng | CONFIDENTIAL | ACTIVE |
| TENANT-A | CASE-104 | Yêu cầu có hold cụ thể | RESTRICTED | PRESERVATION_HOLD |
| TENANT-A | CASE-105 | Đã kết thúc purpose, chờ cleanup | CONFIDENTIAL | RESTRICTED_PENDING_DELETE |

Bảng chỉ là dữ liệu tổng hợp. Với C3, có thể cần hạn việc đọc raw document nhưng cho nhân viên được phân công thấy `status=VERIFICATION_PENDING`. Đây là **quyết định về action/field/purpose**, không phải cứ có clearance `RESTRICTED` là đọc mọi trường.

### Hai yêu cầu tách biệt

- **Ai được xem thông tin trạng thái xử lý?** Có thể rộng hơn.
- **Ai được xem ảnh giấy tờ và OCR text?** Thường hẹp hơn, yêu cầu purpose/case assignment.

Phân loại cấp row **không loại bỏ nhu cầu phân loại cấp cột/cell và object attachment**. Khi cùng record có các field với risk khác biệt, dùng kết hợp các cấp phân loại hoặc tách bảng/compartment, không để một nhãn chung che mất sự khác nhau.

## 4. Khi nào cần row classification?

Cần cân nhắc khi:

1. Một bảng chia sẻ bởi nhiều tenants hoặc business units.
2. Cùng schema lưu nội dung của nhiều nhóm độ nhạy.
3. Bản ghi có case-specific confidentiality hoặc legal hold.
4. Có nhiều allowed purposes trên cùng loại record.
5. Một row được bổ sung trường nhạy cảm qua thời gian.
6. Dữ liệu được ingest từ nhiều hệ có nhãn nguồn khác nhau.
7. Một user có quyền xem một số cases trong tenant chứ không phải tất cả.
8. Một bản ghi bị hạn chế tạm thời do incident/investigation.
9. Có dữ liệu dẫn xuất/feature liên kết tới từng chủ thể.
10. Một row cần retention/lifecycle khác rows còn lại.
11. Cần xuất dataset chỉ gồm những records được duyệt.
12. Cần chứng minh truy cập vào record theo thời điểm/policy cụ thể.

### Khi nào classification cấp bảng có thể đủ?

Nếu mọi record có cùng purpose, nhãn, chủ thể và access/retention policy trong một bounded dataset, classification cấp bảng có thể là một lớp đủ để quản trị chung. Nhưng vẫn cần **row/tenant authorization** nếu mỗi user chỉ được xem một tập records. Tránh bổ sung một hệ classification chi tiết không cần thiết nếu nó không tạo ra quyết định bảo vệ thực và gây drift; chọn granularity theo threat model và business constraints.

## 5. Đơn vị phân loại: record logic hay hàng vật lý?

Một record logic có thể nằm trong nhiều bảng:

```text
Case C103
  ├─ case_header (tenant/case/status)
  ├─ case_messages (free text)
  ├─ attachments (object refs)
  ├─ identity_documents (restricted)
  ├─ OCR results (derived text)
  ├─ search_index (chunks + metadata)
  └─ audit_events (actor/action/decision)
```

Một row vật lý `case_header` có thể chỉ chứa status và vẫn liên kết tới tài liệu restricted ở bảng khác. Khi nói “row classification” cần định nghĩa rõ:

- Nhãn của **hàng đang lưu** dựa trên nội dung trực tiếp?
- Nhãn của **business aggregate/entity** gồm các tài sản dẫn xuất?
- Nhãn tối thiểu của **response** khi join nhiều bảng?
- Nhãn áp cho **attachment** có thể được truy cập qua row?
- Nhãn được tính ở **source** hay recompute từ downstream?

Không nhất thiết đặt mọi row header thành restricted chỉ vì nó có một attachment restricted, nhưng phải đảm bảo API không trả attachment trái quyền thông qua join hoặc serialization. **Tính nhất quán giữa logical entity và physical rows cần được mô tả trong data contract**.

## 6. Taxonomy phân loại và các chiều rủi ro

Một hệ minh họa có bốn mức:

| Mức | Ý nghĩa tham khảo | Ví dụ |
| --- | --- | --- |
| `PUBLIC` | Được duyệt công khai cho purpose cụ thể | Thông cáo đã xuất bản |
| `INTERNAL` | Chỉ sử dụng trong tổ chức theo phạm vi | Tác vụ nội bộ không chứa raw PII |
| `CONFIDENTIAL` | Giới hạn cho nhiệm vụ được phân công | Hồ sơ có thông tin liên hệ |
| `RESTRICTED` | Kiểm soát cao do nội dung/ảnh hưởng | Giấy tờ, hồ sơ đặc biệt nhạy cảm |

**Đây chỉ là taxonomy minh họa**, không phải chuẩn bắt buộc hoặc nhãn pháp lý phổ quát. Nhiều tổ chức cần bổ sung compartments: `FINANCIAL`, `HEALTH`, `IDENTITY`, `LEGAL_HOLD`, `CROSS_BORDER_RESTRICTED`, `TENANT_PRIVATE`.

### Hai chiều độc lập

- **Sensitivity level:** mức độ nhạy cảm, có thể có thứ tự.
- **Policy attributes/compartments:** nhóm mục đích, pháp lý, dự án, tenant, role, location, retention, có thể **không có thứ tự toàn phần**.

Một nhân viên có clearance `RESTRICTED` nhưng không thuộc case assignment vẫn có thể phải bị từ chối. Một chương trình có entitlement `HEALTH` không tự đọc được `FINANCIAL`.

### Trạng thái không xác định

Không ép `UNCLASSIFIED` thành `PUBLIC`. Dùng `UNCLASSIFIED`/`REVIEW_REQUIRED`/`QUARANTINED` với quy tắc **không phục vụ rộng cho tới khi đánh giá xong**; có owner và deadline để tránh dữ liệu treo vĩnh viễn.

## 7. Chọn rule gán nhãn cho từng row

Các nguồn tín hiệu:

- Data category và field có PII.
- Source system/classification.
- Loại business workflow.
- Tenant/project/organization restrictions.
- Attachments, OCR hoặc free-text content.
- User/processor classification đề xuất (untrusted).
- Inferred sensitive attributes hoặc kết quả model.
- Case/incident/legal preservation status.
- Purpose hoặc recipient restrictions.
- Data residency và transfer constraints.
- Reclassification từ owner/auditor.
- Version và context của nguồn.

### Ví dụ rule giả định

```text
IF contains_approved_public_release == true
   AND authorized_publication_record == true
THEN PUBLIC for approved publication purpose

ELSE IF source_category includes IDENTITY_DOCUMENT
        OR derived_from_restricted_identity == true
THEN RESTRICTED, compartment=IDENTITY

ELSE IF contains_contact_data
        OR contains_sensitive_support_notes
THEN CONFIDENTIAL

ELSE IF business_internal_only
THEN INTERNAL

ELSE REVIEW_REQUIRED / restrict until classified
```

Đây là **quy tắc khái niệm**; production cần xử lý xung đột, source trust, false positives/negatives, exceptions, allowed purposes và decision logging. Một `contains_contact_data=false` do detector trả không chứng minh không có PII trong PDF/free text.

### Không downgrade tự động khi một field được mask

Nếu một row có raw identity đã xuất sang log/backup rồi ứng dụng tạo bản masked, **bản mới có thể giảm rủi ro ở output**, nhưng old rows, versions, attachments, exports và index cần xử lý riêng. Không đổi tất cả lịch sử sang `PUBLIC` chỉ vì một DTO được che trường hiển thị.

## 8. Ai là nguồn có thẩm quyền cho row label?

Đặt một cột `classification` và cho mọi writer sửa là lỗ hổng chính sách.

### Vai trò

| Vai trò | Được làm gì? | Điều kiện |
| --- | --- | --- |
| Data owner | Định nghĩa nhãn và review ngoại lệ | Có policy, scope và evidence |
| Classification service | Tính/gắn nhãn theo rules được duyệt | Workload identity hẹp, versioned |
| Application writer | Tạo/sửa business fields | Không tự hạ nhãn trái policy |
| Sensitive reviewer | Review manual escalation/downgrade | Separation of duties nếu cần |
| Data steward | Catalog/lineage và chất lượng nhãn | Không mặc nhiên có quyền đọc raw |
| Analyst | Đọc dataset được duyệt | Không override label để xuất dữ liệu |
| Lifecycle worker | Đánh giá retention/deletion | Không tự xóa hold hoặc thay classification |
| Security/auditor | Kiểm policy và access outcomes | Có scope, không cần full PII by default |

### Nhãn đến từ client không đáng tin

```json
{
  "caseRef": "CASE-103",
  "classification": "PUBLIC",
  "message": "Ảnh giấy tờ..."
}
```

Nếu user gửi `classification=PUBLIC` và backend chấp nhận, một record restricted có thể bị đưa vào dataset public. **Client label chỉ là hint/đề xuất**; authoritative policy phải dựa nguồn và quyền có thể kiểm, với reviewer khi cần.

### Review downgrade

Nâng nhãn có thể thực hiện theo rule khi phát hiện rủi ro cao; hạ nhãn thường cần xem nguồn, old copies, current content, chủ thể, purpose và allowed recipients. Không biến mọi downgrade thành chỉ cần role `editor` có thể đổi một số nguyên.

## 9. Metadata tối thiểu cho row classification

Một row hoặc companion registry có thể có:

| Trường | Vai trò |
| --- | --- |
| `tenant_ref` | Phạm vi tenant |
| `record_ref` | ID logic không chứa PII trực tiếp |
| `classification_level` | Mức nhạy cảm |
| `compartment_refs` | Nhóm quyền/đặc tính không sắp thứ tự |
| `data_category_refs` | PII/contact/identity/sensitive attributes |
| `purpose_refs` | Mục đích được duyệt |
| `classification_source_ref` | Source hay reviewer nào |
| `classification_rule_version` | Bản rule |
| `classification_decision_ref` | Evidence của quyết định nhãn |
| `classification_revision` | Monotonic version |
| `effective_at` | Mốc hiệu lực |
| `source_revision` | Phiên bản business record |
| `lifecycle_state` | ACTIVE/RESTRICTED/DELETION_PENDING... |
| `retention_policy_ref` | Quy tắc giữ/xóa |
| `hold_ref` | Trường hợp giữ có thẩm quyền |
| `owner_ref` | Người chịu trách nhiệm |
| `last_review_at` | Mốc kiểm lại |

Một metadata field có thể thiếu trong bảng chính nhưng được lấy từ registry khi ra quyết định. Tuy nhiên **mất kết nối hoặc cache stale** cần hành vi rõ: với data restricted, không coi label missing là `PUBLIC`.

### Avoid “classification as free text”

Giới hạn enum/code, schema version và transformations; tránh `"secret-ish"`, `"normal-private"` không được định nghĩa khiến workers quyết định khác nhau. Nếu thêm classification mới, phải review compatibility toàn bộ readers/exporters.

## 10. Row classification và column classification phải kết hợp

Một record `customer_profile` có thể chứa:

| Field | Phân loại minh họa | Mục đích |
| --- | --- | --- |
| `subject_ref` | Linkable/pseudonymous | Reference/joins theo quyền |
| `display_name` | Direct identifier | Hỗ trợ theo case |
| `contact_email` | Direct identifier | Gửi thông báo theo purpose |
| `verification_status` | Confidential business attribute | Workflow |
| `identity_number` | Restricted identifier | Xác minh có kiểm soát |
| `identity_image_ref` | Link tới restricted object | Chỉ truy cập qua authorized path |
| `created_at` | Quasi-identifier theo context | Audit/retention |
| `internal_note` | Free text, có thể sensitive | Review/classification |

Nếu cùng record chứa `identity_number`, row-level label có thể là `RESTRICTED` để cảnh báo rủi ro. Nhưng một API cho support agent chỉ cần `verification_status` có thể phục vụ **safe projection** theo permission, không bắt buộc cho đọc raw row.

### Hai lỗi đối xứng

- **Chỉ column masking:** User vẫn thấy những hàng mà họ không được phép biết tồn tại.
- **Chỉ row filtering:** User được xem row nhưng nhận toàn bộ trường restricted qua `SELECT *`.

Cần **row authorization + field projection/masking + purpose + action-specific access**, có thể tách materialized views/serving models để giảm nguy cơ.

## 11. Row classification không phải một “clearance number” toàn năng

Cách đơn giản hóa:

```text
user.clearance >= record.classification
=> ALLOW
```

Quy tắc này thiếu:

- Tenant ownership.
- Case assignment/care team/project membership.
- Allowed processing purpose.
- Subject consent/basis review khi áp dụng.
- Resource lifecycle state, hold và export limits.
- Compartment hoặc residency restrictions.
- Field-level permissions.
- Session trust/MFA, device/region, workload identity khi cần.
- Action cụ thể: `read_summary` khác `read_document`, `train` khác `export`.
- Rate limits/bulk query controls.
- Version của classification và quyền.

### Mô hình đúng hướng

```text
ALLOW(action, actor, record, context)
  khi và chỉ khi các kiểm tra có hiệu lực đều đạt:
  authenticated actor
  AND tenant / relationship scope
  AND purpose approved
  AND allowed action
  AND classification/compartment clearance
  AND lifecycle/retention/hold serving constraints
  AND field/output scope
  AND recipient/egress restrictions
  AND no stronger deny/exception condition
```

**Đây là biểu thức tư duy, không là chính sách có thể copy chạy**. Các ràng buộc khác nhau giữa role và action; ví dụ legal hold có thể cấm xóa nhưng **không cho phép người thường đọc raw**.

## 12. RLS thực thi điều gì, không thực thi điều gì?

**Row-Level Security** trong database (khi hệ quản trị hỗ trợ) áp điều kiện ở mức hàng để giới hạn dữ liệu cho các database roles/contexts hoặc thao tác. Đây là một lớp bảo vệ quan trọng nhưng không bao phủ mọi đường:

- Các DB roles có đặc quyền bypass/owner semantics.
- Backup, replication, data dumps hoặc direct storage access.
- ETL dùng service accounts có quyền rộng.
- Materialized views/caches hoặc exports đã tạo.
- ORM raw SQL, stored procedures/security-definer functions.
- Query results chuyển tới AI, BI, search hoặc processor.
- Dữ liệu đã tải offline trước khi revoke.
- Quyền điều khiển lifecycle/delete/restore ngoài câu SELECT.
- Derived records thiếu nhãn hoặc tenant.
- Cross-tenant data leakage trước khi đưa vào database.

### RLS không phải phân loại tự động

Một DB có thể có policy chỉ lọc `tenant_id` nhưng vẫn không phân biệt `INTERNAL`/`RESTRICTED`. Hoặc có classification column nhưng RLS chỉ đọc flag `is_public` cũ, tạo drift. Thiết kế cần **authoritative classification → policy binding → DB enforcement → API/egress verification**.

## 13. PDP, PEP và classification registry

Có thể thiết kế như sau:

```mermaid
flowchart TD
  REQ["Actor / service / purpose / action"] --> API["API / Data access gateway: PEP"]
  API --> PDP["Policy decision: PDP"]
  REG["Row classification registry + source revision"] --> PDP
  REL["Tenant + case relationship + entitlements"] --> PDP
  LIFE["Lifecycle, retention, hold, revocation"] --> PDP
  PDP --> D{"Decision?"}
  D -- "DENY / UNKNOWN" --> BLOCK["Deny + metadata evidence"]
  D -- "ALLOW with field scope" --> SQL["DB RLS + authorized projection"]
  SQL --> ROW["Approved row & fields"]
  ROW --> OUT["Output DLP / export / recipient policy"]
  OUT --> AUD["Audit decision + execution + verification"]
  SQL -. "No broad raw logs" .-> AUD
```

- **PEP (Policy Enforcement Point):** nơi chặn hoặc giới hạn thao tác, có thể API gateway, DB RLS, data access service, export gateway.
- **PDP (Policy Decision Point):** trả quyết định dựa trên actor/resource/context/policy, có thể là service hoặc logic nội bộ.
- **PIP/attribute sources:** nguồn tenant/case/classification/hold đã xác minh.
- **Registry/lineage:** map record tới nhãn, source version và derived assets.
- **Audit/evidence:** quyết định, execution và scope, tránh raw data.

### Một lựa chọn kiến trúc

Khi DB RLS có thể enforce mạnh phần tenant/classification, đưa những điều kiện đó vào DB để hạn nguy cơ query sai. Những ràng buộc nghiệp vụ động như case assignment/purpose có thể ở policy service/gateway, nhưng cần đánh giá **chúng có bị bypass bởi service account hoặc direct SQL hay không**. Thiết kế defense in depth không tự cho phép một lớp bypass lớp khác.

## 14. Classification theo lifecycle của bản ghi

Một record có thể đi qua:

```mermaid
stateDiagram-v2
  [*] --> CREATED_UNCLASSIFIED
  CREATED_UNCLASSIFIED --> QUARANTINED
  QUARANTINED --> CLASSIFIED_ACTIVE: Authoritative label + policy checks
  QUARANTINED --> REJECTED: Invalid purpose/content
  CLASSIFIED_ACTIVE --> REVIEW_REQUIRED: New content or drift
  REVIEW_REQUIRED --> CLASSIFIED_ACTIVE: Approved reclassification
  CLASSIFIED_ACTIVE --> RESTRICTED: Incident / purpose review
  RESTRICTED --> CLASSIFIED_ACTIVE: Authorized release
  CLASSIFIED_ACTIVE --> RETENTION_EVALUATION: Purpose ended / due
  RESTRICTED --> RETENTION_EVALUATION
  RETENTION_EVALUATION --> HOLD_RETAINED: Obligation / hold
  RETENTION_EVALUATION --> DELETION_PENDING: Eligible
  DELETION_PENDING --> DERIVED_COPY_RECONCILIATION
  DERIVED_COPY_RECONCILIATION --> VERIFIED_WITH_SCOPE
  HOLD_RETAINED --> RETENTION_EVALUATION: Approved hold release
  VERIFIED_WITH_SCOPE --> [*]
```

Nhãn phân loại có thể thay đổi trong khi lifecycle state vẫn `ACTIVE`. Đừng dùng một enum `isSensitive` làm cả classification, access approval và retention state.

### Điểm thời gian phải rõ

- `created_at` là mốc tạo record, không tự là retention start.
- `classified_at` chỉ nói quyết định nhãn xảy ra lúc nào.
- `effective_at` xác định policy áp dụng từ mốc nào.
- `purpose_ended_at` là trigger nghiệp vụ có thể cần cho retention.
- `retention_due_at` là mốc đánh giá, không là bằng chứng đã xóa.
- `hold_released_at` có thể mở lại việc đánh giá eligibility.
- `verified_deleted_at` phải gắn target scope, không là cờ toàn hệ.

## 15. Dữ liệu được phân loại từ nhiều nguồn: xử lý xung đột

Giả sử một row do ba nguồn gửi:

- CRM nói `INTERNAL`.
- OCR service phát hiện số giấy tờ và đề xuất `RESTRICTED`.
- User form gửi `classification=PUBLIC`.

Một hệ thống chỉ chọn “giá trị cập nhật gần nhất” có thể hạ nhãn. Cần định nghĩa **trust precedence và conflict resolution**.

### Một thiết kế tham khảo

1. Data owner duyệt classification taxonomy và rule version.
2. Một số nguồn trusted có thể **nâng** nhãn khi phát hiện sensitive categories.
3. Untrusted client tag không được hạ nhãn.
4. Một dòng chứa restricted raw được quarantine hoặc gắn restricted cho tới review.
5. Muốn downgrade cần review content, old versions/copies và purpose.
6. Ghi cả `source_rule_ref`, `evidence_ref`, `classification_revision`.
7. Khi sources không đồng thuận, chuyển `REVIEW_REQUIRED`, không chọn mức thấp nhất.
8. Quản lý default deny theo action khi chưa có kết luận.
9. Propagate thay đổi tới derived rows/exports đã quản lý.
10. Có kiểm tra regression cho trường hợp dữ liệu thay đổi khi detector đã chạy.

**Thứ tự độ nhạy không thay tính có thẩm quyền của nguồn nhãn**. Không phải mọi người có clearance cao đều được tự sửa classification.

## 16. Aggregation/join làm thay đổi sensitivity

Một truy vấn có thể tạo result với rủi ro lớn hơn từng input:

```sql
-- Ví dụ không khuyến nghị cho analyst chỉ cần KPI
SELECT *
FROM support_cases c
JOIN customer_profiles p
  ON c.tenant_id = p.tenant_id
 AND c.subject_ref = p.subject_ref
JOIN identity_documents d
  ON d.tenant_id = c.tenant_id
 AND d.case_ref = c.case_ref;
```

Sau `JOIN`, một hàng có thể kết hợp case summary với email, ảnh giấy tờ, OCR hoặc risk score. Nếu chỉ giữ nhãn của `support_cases`, query result sẽ bị **under-classified**.

### Quy tắc propagation

- Xác định `source_rows/source_fields` đã tham gia và transformation version.
- Tính **output classification** từ inputs và phép biến đổi, không mù quáng copy nhãn của bảng đầu.
- Với raw join hoặc concat, nhiều trường hợp cần nhãn phù hợp **mức nhạy cảm cao nhất và compartments kết hợp**.
- Nhưng aggregation/generalization có thể giảm nguy cơ trong một **output được review**; không tự hạ nhãn chỉ vì SQL có `GROUP BY`.
- Kiểm group nhỏ, differencing, drill-down và side-channel lộ sự tồn tại bản ghi.
- Materialized views, search indexes, caches, BI extracts cần classification và retention riêng.
- Khi input reclassified, output có thể phải invalidate/recompute/restrict.
- Không dùng một số nguyên `MAX(classification_level)` làm chứng cứ đã xét đầy đủ compartments, purpose và recipient.

### Hạn chế của “max label”

Nếu kết hợp `FINANCIAL` và `HEALTH`, cả hai cùng mức `RESTRICTED` nhưng **compartment của output cần thể hiện cả hai**. Không thể chỉ giữ một mức numeric rồi cho mọi analyst có clearance ngang mức đọc dữ liệu hỗn hợp.

## 17. Aggregates và nguy cơ suy luận về một hàng

Một kết quả không chứa raw row vẫn có thể lộ:

- `COUNT(*)=1` trong nhóm hiếm.
- Tổng/doanh thu của một subject.
- Chênh lệch giữa hai queries chỉ thêm một record.
- Pivot/filter theo địa điểm và thời gian cụ thể.
- Thống kê nhiều ngày có thể suy ra event cá nhân.
- Metadata `has_restricted_case=true` trong tenant chỉ một người.

### Biện pháp tham khảo

- Threshold/suppression theo cohort và purpose.
- Generalization của khu vực/thời gian/độ tuổi.
- Giới hạn drill-down và query differencing.
- Tách quyền `view_aggregate` với `view_row`.
- Cân nhắc differential privacy cho thống kê phù hợp và có review.
- Audit bulk/iterative queries, exports.
- Không coi masked identifiers là anonymization.

**Row classification và RLS không tự ngăn inference từ output đã tổng hợp.** Phải review data product và recipient cụ thể.

## 18. Classification không được mặc định kế thừa qua JSON/JSONB

Một cột `payload` kiểu JSON có thể chứa biến động:

```json
{
  "caseRef": "CASE-DEMO-104",
  "contactChannel": "EMAIL",
  "contactEmail": "synthetic@example.test",
  "note": "SYNTHETIC_IDENTITY_CANARY",
  "classification": "INTERNAL"
}
```

Nếu hệ tin giá trị `classification` trong payload, bản ghi restricted bị gắn nhãn thấp. Nếu hệ chỉ kiểm các cột cố định mà không inspect nội dung JSON nested/free text, phát sinh **schema blind spot**.

### Giảm rủi ro

1. Parse và validate theo schema allowlist.
2. Loại keys không có purpose trước khi lưu khi khả thi.
3. Xác định categories và label theo **source context và field classification**.
4. Tránh raw JSON như một “hộp chứa mọi dữ liệu” không có retention.
5. Không log full rejected JSON khi validation fail.
6. Nếu parser/detector fail, giữ trạng thái `REVIEW_REQUIRED` hoặc quarantine.
7. Đăng ký schema/policy versions.
8. Kiểm downstream ETL `SELECT payload` và provider exports.
9. Không dùng client-supplied classification field như nguồn có thẩm quyền.
10. Test nested arrays, encoded values, attachments, OCR/free text.

## 19. Mô hình quan hệ tham khảo cho nhãn cấp row

Tùy quy mô, thông tin classification có thể nằm:

- **Inline cùng row:** đơn giản để lọc, dễ đồng bộ khi transaction sửa business fields.
- **Companion table:** metadata chuẩn hóa và phân quyền sửa nhãn độc lập.
- **External classification registry:** tập trung policy/lineage xuyên nhiều databases, nhưng cần xử lý availability/cache/staleness.
- **Hybrid:** các cột enforcement tối thiểu trong row, registry giữ provenance, compartments, history và decision evidence.

### Schema SQL minh họa

```sql
-- Minh họa PostgreSQL; IDs sử dụng UUID do hệ thống tạo.
CREATE TABLE case_records (
    tenant_id                 UUID NOT NULL,
    record_id                 UUID NOT NULL,
    subject_ref               TEXT NOT NULL,
    case_ref                  TEXT NOT NULL,
    summary                   TEXT NOT NULL,

    classification_level      SMALLINT NOT NULL
        CHECK (classification_level BETWEEN 1 AND 4),
    classification_revision   BIGINT NOT NULL
        CHECK (classification_revision >= 1),
    classification_rule_ref   TEXT NOT NULL,
    classification_policy_ref TEXT NOT NULL,

    purpose_code              TEXT NOT NULL,
    lifecycle_state           TEXT NOT NULL
        CHECK (lifecycle_state IN (
            'QUARANTINED', 'ACTIVE',
            'RESTRICTED', 'DELETION_PENDING',
            'HOLD_RETAINED'
        )),
    source_revision           BIGINT NOT NULL
        CHECK (source_revision >= 1),

    retention_policy_ref      TEXT NOT NULL,
    created_at                TIMESTAMPTZ NOT NULL,
    updated_at                TIMESTAMPTZ NOT NULL,

    PRIMARY KEY (tenant_id, record_id)
);
```

Đây là **schema minh họa**, không đầy đủ các khóa/trigger, compartment relations, hold foreign keys, subject key scoping, encryption, write policies, source integrity và indexes của một hệ thật.

### Quy ước level minh họa

```text
1 = PUBLIC
2 = INTERNAL
3 = CONFIDENTIAL
4 = RESTRICTED
```

Nhãn numeric giúp viết điều kiện đơn giản nhưng **không bảo đảm authorization**. Một bảng mapping taxonomy có version nên ghi nhãn/scope. **Không dùng 0 = UNKNOWN để vô tình cho mọi reader có clearance >= 0 đọc**; record chưa đánh giá nên quarantine hoặc fail closed.

### Metadata table có thể cần thêm

```sql
CREATE TABLE row_classification_decisions (
    tenant_id                 UUID NOT NULL,
    record_id                 UUID NOT NULL,
    classification_revision   BIGINT NOT NULL,
    source_revision           BIGINT NOT NULL,
    rule_ref                  TEXT NOT NULL,
    policy_ref                TEXT NOT NULL,
    decision_ref              TEXT NOT NULL,
    classification_level      SMALLINT NOT NULL,
    decision_reason_code      TEXT NOT NULL,
    effective_at              TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (
        tenant_id,
        record_id,
        classification_revision
    )
);
```

Bảng này là metadata history, không nên chứa raw `summary` hoặc OCR. Nếu labels/case refs linkable, bảng vẫn có classification, access và retention riêng.

## 20. PostgreSQL Row-Level Security: ví dụ đọc theo tenant và nhãn

PostgreSQL hỗ trợ row security policies để lọc rows theo DB role và điều kiện. Ví dụ này **chỉ là lớp ràng buộc bổ sung** cho một application dùng service identity được kiểm soát, không thay business authorization theo case/purpose.

### Cấu hình khái niệm

```sql
-- Vai trò ví dụ; quản GRANT role/login phải làm riêng.
CREATE ROLE app_case_reader NOLOGIN;

ALTER TABLE case_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE case_records FORCE ROW LEVEL SECURITY;

CREATE POLICY case_records_select_tenant_level
ON case_records
FOR SELECT
TO app_case_reader
USING (
    tenant_id =
      NULLIF(current_setting('app.tenant_id', true), '')::UUID
    AND classification_level <=
      COALESCE(
        NULLIF(current_setting('app.clearance_level', true), '')::INT,
        -1
      )
    AND lifecycle_state = 'ACTIVE'
);
```

**Đây không phải policy production hoàn chỉnh**:

- `current_setting('app.tenant_id')` và `app.clearance_level` là **session/transaction settings**. Nếu principal có thể tùy ý thực thi SQL, họ có thể tự đặt các giá trị này; chúng **không là nguồn identity đáng tin độc lập**.
- Application phải lấy tenant/clearance từ authenticated/authorized context, không tin request body/header và **không cấp ad hoc SQL cho end users bằng cùng DB role**.
- Role phải được grant quyền `SELECT` phù hợp và role membership đúng; policy không tự tạo quyền đọc bảng.
- `classification_level <= clearance` chưa kiểm case assignment, purpose, compartments, field sensitivity, export rights và hold.
- `FORCE ROW LEVEL SECURITY` giúp áp RLS cho table owner trong nhiều tình huống, nhưng **superuser/roles có `BYPASSRLS` và một số cơ chế đặc quyền vẫn là ngoại lệ**; phải giới hạn đường dùng.
- Cần kiểm views, functions, partitioning, replication, backup và elevated jobs theo phiên bản PostgreSQL thực.
- `current_setting` với giá trị sai định dạng UUID/int có thể gây lỗi; policy không cấp quyền rộng hơn nhưng cần xử lý lỗi đúng để tránh availability issue.
- Query có quyền table owner hoặc các lối bypass khác không tự bị bảo vệ bởi logic application.

### Tại sao còn cần application-level authorization?

Một người hỗ trợ trong `TENANT-A` có clearance `CONFIDENTIAL` vẫn không được tự xem mọi case confidential của tenant A. Application phải kiểm **assignment/team/approved purpose** trước khi truyền `record_id` hoặc phát query, và DB policies nên được tăng cường với relation-level constraints khi mô hình/chi phí cho phép.

## 21. Connection pooling: truyền tenant context đúng giao dịch

Nếu application dùng connection pool, lỗi lớn là đặt một tenant context ở mức session rồi trả connection về pool. Request tenant B có thể nhận connection còn context tenant A.

### Mẫu tư duy cho transaction-local context

```sql
BEGIN;

-- Values minh họa; production backend phải derive từ
-- authenticated/authorized request và bind vào lệnh an toàn.
SELECT set_config(
    'app.tenant_id',
    '11111111-1111-4111-8111-111111111111',
    true
);
SELECT set_config('app.clearance_level', '3', true);

-- RLS policy được đánh giá trong transaction này.
SELECT record_id, case_ref, summary
FROM case_records;

COMMIT;
```

Tham số `is_local=true` tạo setting cục bộ trong transaction PostgreSQL. **Trong sản phẩm thực**, cần cân nhắc transaction boundaries, framework-managed transactions, datasource routing, error paths, retries, nested operations, async execution và statement/query cache.

### Một bộ kiểm thử bắt buộc

1. Tenant A query trên connection 1 rồi trả pool.
2. Tenant B dùng lại connection 1.
3. Không bị lộ row A.
4. Transaction rollback không để context sai rò sang request sau.
5. Khi không có tenant/clearance context, query deny/return empty.
6. Async task không thừa hưởng security context của request trước.
7. DBA/admin bypass paths không dùng trong API đa tenant.
8. Read replica hoặc analytics connection có policy thích hợp.
9. Không để user chạy arbitrary `SET`/`set_config` trực tiếp bằng DB role.
10. Verify ORM native queries, stored functions và streaming cursors.

**Một RLS policy đúng về SQL vẫn có thể thất bại nếu trust boundary của connection context bị thiết kế sai.**

## 22. PostgreSQL write policies và hạn chế thay nhãn

Đọc, insert và update là các hành động khác nhau. Một service có thể được quyền sửa `summary` nhưng **không được tự hạ `classification_level`**.

### Ví dụ điều kiện update theo tenant/level

```sql
-- Tạo role riêng trong môi trường test; chưa cấp quyền.
CREATE ROLE app_case_editor NOLOGIN;

CREATE POLICY case_records_editor_update
ON case_records
FOR UPDATE
TO app_case_editor
USING (
    tenant_id =
      NULLIF(current_setting('app.tenant_id', true), '')::UUID
    AND classification_level <=
      COALESCE(
        NULLIF(current_setting('app.clearance_level', true), '')::INT,
        -1
      )
    AND lifecycle_state = 'ACTIVE'
)
WITH CHECK (
    tenant_id =
      NULLIF(current_setting('app.tenant_id', true), '')::UUID
    AND classification_level <=
      COALESCE(
        NULLIF(current_setting('app.clearance_level', true), '')::INT,
        -1
      )
    AND lifecycle_state = 'ACTIVE'
);
```

**Chưa đủ để bảo vệ classification integrity**. Vì `WITH CHECK` xét hàng **mới**, một user có quyền update cột nhãn có thể thay `classification_level=4` thành `2` rồi qua rule. Cần:

- Cấp quyền update ở mức **những cột business được phép** khi DB hỗ trợ; tách role classification writer.
- Trigger/constraint hoặc domain service bảo vệ các chuyển trạng thái classification.
- Separation of duties/approval cho downgrade.
- Optimistic locking trên `source_revision` và `classification_revision`.
- Authz theo case/field/action/purpose, không chỉ clearance.
- Kiểm UPDATE/INSERT/DELETE policies và grants theo từng role.
- Không lạm dụng một shared admin role ở application layer.
- Test update bằng role thấp, kể cả câu `UPDATE ... RETURNING` và SQL functions.

### RLS không phải immutable record policy

Một record có legal hold vẫn có thể đọc theo quyền hẹp, nhưng có thể phải cấm delete/alter nội dung. Hành vi đó cần **lifecycle/hold-aware write control**, không tự xảy ra từ RLS `SELECT`.

## 23. Views, functions, owner role và privilege bypass

Một policy đúng trên bảng nguồn có thể bị suy yếu ở đường truy vấn khác.

### Cần kiểm

- Table owner và roles có `BYPASSRLS`/superuser privileges.
- `SECURITY DEFINER` functions chạy với đặc quyền người định nghĩa.
- Views có owner/security semantics riêng; với một số phiên bản PostgreSQL có tùy chọn `security_invoker`.
- Stored procedures, triggers, custom operators và external functions.
- Direct BI connection bằng DBA/service role.
- Materialized views được build bởi privileged jobs.
- Database dumps, logical replication và CDC pipelines.
- Row count/existence disclosure qua error, constraints, `RETURNING` hoặc function.
- Connection pool/service-role credential dùng chung.
- Test fixtures chạy dưới admin nên vượt tất cả RLS tests.

### Nguyên tắc test

**Test bằng chính database role và đường truy cập của client thật**, không chỉ chạy query trong psql bằng superuser rồi kết luận RLS có hiệu lực. Kiểm behavior của views/functions trên phiên bản DB đang triển khai; đừng đoán một view sẽ luôn tôn trọng policy theo invoker.

### Một truy vấn chỉ để demo không phải policy

```sql
SELECT *
FROM case_records
WHERE tenant_id = :tenant_id
  AND classification_level <= :clearance;
```

Query này có thể hữu ích nhưng **không đủ làm cơ chế bảo vệ độc lập**, vì developer có thể quên filter, truyền tenant do client quyết định, hoặc dùng đường truy vấn khác. Cân nhắc DB RLS, authorized views/data access service và code/test guardrails cùng nhau.

## 24. Column projection và row-aware masking

Một service có thể cho phép xem **status** của case nhưng không cho xem `identity_number`. Lựa chọn:

1. **Omit** field không cần trong DTO/SQL `SELECT`.
2. **Redact** field hoàn toàn khi output cần biết có field.
3. **Partial mask** chỉ khi có need-to-know và đã đánh giá khả năng suy luận.
4. **Tokenize** nếu cần correlation qua service chuyên trách, không để mapping rộng quyền.
5. **Separate restricted table/object:** giảm data returned mặc định.
6. **Restricted field endpoint:** kiểm quyền riêng khi muốn xem raw.
7. **Per-row dynamic authorization:** field mask phụ thuộc classification, purpose và actor.

### Ví dụ API responses

```json
{
  "caseRef": "CASE-DEMO-103",
  "status": "VERIFICATION_PENDING",
  "documentAvailable": true,
  "documentContents": null
}
```

Đây có thể là response cho support agent không đủ quyền xem document, nhưng `documentAvailable` cũng là một tín hiệu về existence; chỉ cho nếu đáp ứng purpose. **Không đưa toàn customer entity vào serializer rồi rely on annotation mask cuối cùng** nếu raw đã bị log/cache/serialize ở nơi khác.

### Tách data access objects

Một `CaseSummaryView` chỉ có `caseRef/status/reasonCode` giúp giảm rủi ro hơn `CaseEntity` chứa raw OCR và các fields restricted được trả đi rồi mới che. **Projection tại DB/query** giảm volume và downstream copies.

## 25. Authorization theo purpose và relationship

Trong cùng tenant, một nhân viên có thể:

- Xem case được assignment.
- Chỉ xem status đối với case của team liên quan.
- Không đọc document attachments nếu không có verification task.
- Được cập nhật note của case riêng.
- Không xuất hàng loạt records sang CSV.
- Được xử lý deletion workflow theo scope nhưng không có quyền đọc raw.
- Không được dùng cases cho model training ngoài processing activity.

### Decision table ví dụ

| Actor/purpose | Record | Action | Kết quả tham khảo |
| --- | --- | --- | --- |
| Assigned agent, support workflow | CONFIDENTIAL case assigned | Read summary | ALLOW scoped |
| Same agent | RESTRICTED identity image | Read raw document | DENY unless approved verification role/purpose |
| Unassigned agent | CONFIDENTIAL case khác | Read summary | DENY |
| Tenant A actor | Tenant B case | Read any field | DENY |
| Lifecycle worker | Eligible record with no hold | Delete via approved manifest | Controlled workflow |
| Lifecycle worker | Hold-retained record | Delete | DENY/hold review |
| Analyst | Aggregated KPI view | Read approved summary | ALLOW with disclosure checks |
| Analyst | Raw support notes | Export | DENY outside approved purpose |
| Backup restore worker | Old data snapshot | Serve externally | DENY until reconciliation |

Không dùng `sameTenant=true` làm một kết luận cấp quyền tổng quát. **Tenant isolation cần nhưng không đủ**.

## 26. Reclassification: khi một row trở nên nhạy cảm hơn

Ví dụ:

```text
T0: case C103 chỉ có câu hỏi chung -> INTERNAL
T1: user thêm số giấy tờ vào support note
T2: detector phát hiện category IDENTITY
T3: classification đề xuất RESTRICTED
T4: owner/policy workflow xác nhận classification=RESTRICTED
T5: cached summary, search results, BI extracts cũ cần review
```

Nếu chỉ cập nhật cột `classification_level` mà không xử lý các bản khác:

- Query cache có thể phục vụ raw theo policy cũ.
- Search index không có label mới.
- Export CSV đã gửi vẫn tồn tại.
- RAG retriever dùng metadata stale.
- Analytics dataset còn cột restricted.
- Backup vẫn có phiên bản trước/sau.
- Users còn open signed URLs hoặc links.
- Frontend có cached response.

### Workflow đúng hướng

1. Nhận event change có source revision.
2. Re-evaluate classification theo policy version.
3. Nếu tăng rủi ro, restrict sensitive paths kịp thời trước downstream update hoàn tất.
4. Ghi authoritative label + revision atomically theo khả năng.
5. Publish durable reclassification event qua outbox/CDC có kiểm soát.
6. Invalidate/cập nhật search/cache/materialized views/exports có quản lý.
7. Kiểm recipient/processor đang giữ bản theo quyền cũ.
8. Verify từng target; không nói complete khi còn pending.
9. Audit decision/source/rule phiên bản, không log raw PII.
10. Chạy negative test old consumer/replay không hạ nhãn.

## 27. Hạ nhãn (downgrade) phải có điều kiện kiểm chứng

Một record `RESTRICTED` không nên thành `PUBLIC` chỉ vì:

- UI không còn hiển thị field nhạy cảm.
- User xóa text ở một cột nhưng old versions còn.
- Regex DLP không match sau một lần scan.
- Data đã hash email nhưng vẫn linkable.
- Một processor trả masked response, còn raw file source.
- Account holder tự chọn mức thấp hơn.
- Model prediction không chứa tên nên được gọi anonymous.
- Backup encrypted nên classification không cần.
- Một field bị null nhưng row còn identity attachment.

### Điều kiện review

- Xác định **record version, source/derived fields và attachments** được đánh giá.
- Xác nhận purpose và nguồn có thẩm quyền.
- Kiểm vẫn còn quasi-identifiers/linkage và inference rủi ro.
- Xác định old exports/caches/versions/backup đã được xử lý/hạn chế đúng.
- Review ai được phép downgrade và có cần hai người duyệt.
- Ghi policy/rule version, reason code và effective time.
- Cập nhật output/copy classification, không chỉ database column.
- Recheck authorization và regression tests sau thay đổi.

**Downgrade không được vô tình mở quyền truy cập cũ trước khi hệ thống đồng bộ phân loại ở mọi nơi cần kiểm soát.**

## 28. Concurrency: tránh trạng thái business data và label lệch nhau

Tình huống:

1. Transaction A đọc row `INTERNAL`.
2. Transaction B thêm `identity_number` và ghi commit.
3. A vẫn dùng label cũ để export.
4. Classifier chạy asynchronous sau đó mới nâng nhãn.

Khoảng giữa B và classifier là **classification lag**. Với data restricted, khoảng này có thể đủ để lộ.

### Cách thiết kế

- Tính/gắn nhãn đồng bộ trong transaction tạo/sửa sensitive fields khi phù hợp.
- Với content cần OCR/ML detection bất đồng bộ, đặt row/new version ở `QUARANTINED/REVIEW_REQUIRED`, chưa mở serving/export.
- Dùng `source_revision/classification_revision` cho optimistic concurrency.
- Ghi outbox event cùng transaction khi có thể.
- Đảm bảo downstream consumer không xử lý stale event như latest.
- Nếu reclassification và read đồng thời, xây authorization ở **điểm sử dụng**, không chỉ ở bước load request trước đó.
- Khi sự kiện fail, fail safe theo classification/purpose; có retry/owner.
- Định nghĩa SLA monitoring cho label lag và impacted rows.
- Không dùng `updated_at` do nhiều server clock để quyết định event nào mới hơn nếu có revision chuẩn.

### Mẫu state

```text
SOURCE_REV=18, LABEL_REV=18, STATE=ACTIVE
  -> sensitive update requested
SOURCE_REV=19, LABEL_REV=18, STATE=QUARANTINED
  -> classifier verified restricted content
SOURCE_REV=19, LABEL_REV=19, STATE=ACTIVE, LABEL=RESTRICTED
```

Mô hình này dùng đồng bộ version lý tưởng; **không tự ép** mọi pipeline phải dùng cùng số revision, nhưng phải có một cách đáng tin để xác định nhãn có còn phù hợp với source version được phục vụ không.

## 29. Event ordering, CDC và distributed consumers

Một change-data-capture stream có thể có:

- Event tạo row ở revision 7.
- Event nâng nhãn ở revision 8.
- Tombstone/deletion ở revision 9.
- Retry của revision 7 đến **sau** revision 9.

Nếu consumer áp “last arrival wins”, row đã xóa hoặc nhãn đã nâng có thể bị **hồi sinh/hạ nhãn** ở search, feature store hoặc export.

### Chống replay sai

- Dùng monotonic source revision hoặc sequence theo entity/tenant.
- Tách event time khỏi processing/arrival time.
- Dùng idempotency key có event ID/source version.
- Consumer lưu applied revision/tombstone state.
- Reject/ignore stale events, kể cả async repair/rebuild.
- Không cho event cũ ghi đè classification cao hơn mà không có quyết định downgrade hợp lệ.
- Xử lý out-of-order events với reconciliation/compaction theo kiến trúc.
- Quản lý DLQ/poison events và quyền truy cập payload.
- Khi rebuild index từ snapshot, áp current label/deletion ledger.
- Test concurrency, replay, duplicates, packet loss/partition recovery.

### Không log raw CDC records

Một CDC connector có thể gửi nguyên before/after images; đây là bản sao dữ liệu có classification, purpose, recipient và retention riêng. Event audit chỉ nên giữ metadata/refs, không tự dump CDC payload vào SIEM.

## 30. Tenant isolation trong row classification

Một row có thể là `INTERNAL` nhưng vẫn là **chỉ nội bộ của tenant A**, không có nghĩa tenant B đọc được.

### Quy tắc cứng

- Tenant của actor resolve từ trusted auth context.
- Tenant của record resolve từ registry/DB, không từ client assertion.
- Mọi JOIN giữa bảng multi-tenant dùng **đúng tenant key kết hợp với record key**.
- Query/policy không thể bỏ tenant filter khi phân loại thấp.
- Bulk operations phải kiểm scope của mọi row, không chỉ row đầu.
- Service accounts/ETL có quyền đa tenant phải có purpose/authorization riêng.
- Partitioning theo tenant không thay authorization nếu admin có cross-partition access.
- Row-level security ở một DB không tự ràng buộc exports sang lake/BI.
- Negative tests cố tình tráo `tenant_ref` và `record_ref`.
- Log denied attempts không tiết lộ row tồn tại ở tenant khác.

### Ví dụ JOIN sai và đúng hướng

```sql
-- Có thể sai nếu case_ref không unique toàn hệ:
SELECT c.case_ref, m.message_text
FROM support_cases c
JOIN support_messages m ON m.case_ref = c.case_ref;

-- Cần tenant mapping và further row/purpose permissions:
SELECT c.case_ref, m.message_ref
FROM support_cases c
JOIN support_messages m
  ON m.tenant_id = c.tenant_id
 AND m.case_ref = c.case_ref;
```

**JOIN có tenant key chưa chứng minh caller được phép**. Nó chỉ giúp tránh một loại collision; các lớp RLS/ABAC/field restrictions vẫn cần.

## 31. Mixed classifications trong một tenant và một case

Một case có thể gồm các tài sản:

| Asset | Classification minh họa | Allowed usage |
| --- | --- | --- |
| Case header/status | CONFIDENTIAL | Support status |
| User reply free text | REVIEW_REQUIRED/CONFIDENTIAL | Assigned team only |
| Identity document | RESTRICTED + IDENTITY | Verification staff |
| OCR extract | RESTRICTED + IDENTITY | Restricted processing |
| Verification result | CONFIDENTIAL | Approved downstream workflow |
| Security audit event | RESTRICTED_METADATA | Security reviewer |
| Public FAQ article | PUBLIC after approval | Published website |

### Đừng đưa raw restricted vào row summary

Một service có thể lấy `case_header` đã được phép, rồi ORM eager-load `identity_documents` và serialize cả entity graph. Đây là rò dữ liệu dù RLS đã cho đọc case header.

**Giải pháp**: DTO/SQL projection theo action, tách lazy/restricted relationships, enforce quyền ở endpoint phục vụ attachment, kiểm cả ORM mapping/JSON serialization và logs. Nhãn cấp row là một đầu vào để tạo giới hạn, không phải thẻ mở mọi quan hệ.

## 32. ORM/JPA và các đường bypass chính sách

Với Spring Boot/JPA:

- Entity retrieval thường lấy nhiều cột hơn DTO cần.
- Lazy relationships có thể bị serialize khi mapping response.
- Native queries có thể bypass repository specifications nhưng **DB RLS vẫn enforce với role được áp đúng**.
- Service gọi nhiều repositories/transactions có thể dùng connections khác tenant context.
- Batch jobs, scheduled tasks và migration tool có elevated credentials.
- Second-level/query caches có thể trả dữ liệu ngoài tenant nếu key/scope sai.
- Open Session in View có thể gây query không mong muốn sau service authorization.
- Exceptions/traces có thể log SQL bind values hoặc raw entity.
- Auditor/debug console có thể truy cập bằng superuser role.
- Deserialization/client-binding có thể cho sửa `classification_level` trực tiếp.

### Một nguyên tắc Spring Boot

Không nhận Entity có field `classification` từ request rồi gọi `save()` vô điều kiện. Dùng request DTO chỉ có fields nghiệp vụ được phép, service resolve record theo tenant/actor, chạy policy, và classification writer làm việc riêng khi cần. **DB RLS là defense in depth**, không thay business validation và entity change controls.

### Cẩn trọng với JPA entity listeners

Gắn nhãn trong callback có thể thiếu thông tin context, không cover bulk SQL/native updates hoặc CDC từ hệ khác. Cần classification enforce tại nguồn dữ liệu/transaction boundary và test tất cả paths, không chỉ một `@PrePersist`.

## 33. Java/Spring Boot: cổng đọc theo record và purpose

Ví dụ interface biểu diễn ranh giới chính sách:

```java
package example.classification;

public record VerifiedActor(
    String actorRef,
    String tenantRef,
    String roleRef
) {}

public record RowPolicyContext(
    String approvedPurposeRef,
    String action,
    String resourceScopeRef
) {}

public record ClassifiedRecordView(
    String recordRef,
    String tenantRef,
    String classificationRef,
    long sourceRevision,
    String lifecycleState
) {}
```

Logic dịch vụ minh họa:

```java
package example.classification;

public final class ClassifiedCaseReader {
    private final ScopedCaseRepository repository;
    private final RowAuthorizationPolicy authorization;
    private final RowAccessAudit audit;

    public ClassifiedCaseReader(
        ScopedCaseRepository repository,
        RowAuthorizationPolicy authorization,
        RowAccessAudit audit
    ) {
        this.repository = repository;
        this.authorization = authorization;
        this.audit = audit;
    }

    public CaseSummaryDto readSummary(
        VerifiedActor actor,
        String caseRef,
        RowPolicyContext context
    ) {
        // Repository được scope bởi trusted tenant và DB role/RLS.
        ClassifiedCase caseRecord = repository.findScoped(
            actor.tenantRef(), caseRef
        ).orElseThrow(
            () -> new SecurityException("CASE_NOT_AVAILABLE")
        );

        if (!authorization.canReadSummary(
                actor, caseRecord, context)) {
            audit.denied(
                actor.actorRef(), caseRef, "ROW_POLICY_DENIED"
            );
            throw new SecurityException("CASE_NOT_AVAILABLE");
        }

        // Projection không đưa raw identity_document hay OCR.
        CaseSummaryDto result = new CaseSummaryDto(
            caseRecord.caseRef(),
            caseRecord.statusCode(),
            caseRecord.safeReasonCode()
        );

        audit.readAllowed(
            actor.actorRef(),
            caseRecord.caseRef(),
            caseRecord.classificationRevision()
        );
        return result;
    }
}
```

Các kiểu `ClassifiedCase`, `ScopedCaseRepository`, `RowAuthorizationPolicy`, `RowAccessAudit`, `CaseSummaryDto` là interfaces/classes minh họa, **chưa phải chương trình biên dịch độc lập**.

### Phần production cần bổ sung

1. Tạo `VerifiedActor` từ authenticated context, không deserialize trực tiếp.
2. Check purpose và assignment từ nguồn trusted, có version/revocation.
3. Chống TOCTOU khi classification/lifecycle state thay đổi giữa load và phục vụ.
4. Chỉ sử dụng trusted DB role và transaction-local RLS context.
5. Dùng query projection, không cần load raw image/text vào memory.
6. Hạn field/log/exception contents khi denied.
7. Có read/export action separation, rate/volume controls.
8. Test native queries và second-level caches.
9. Test source revision/classification version stale.
10. Audit metadata tối thiểu và verify actual response scope nếu cần.

## 34. Policy YAML: kết hợp classification, RLS và vòng đời

Mẫu sau là **tài liệu policy để review**, không phải config tự chạy trên PostgreSQL, Spring Security hoặc bất kỳ provider nào.

```yaml
row_classification_policy:
  policy_id: CASE-ROW-CLASSIFICATION-V1
  state: DRAFT_FOR_REVIEW
  module_scope: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner_role: case-data-owner
  steward_role: data-classification-steward
  processing_activity_ref: ACT-CASE-SUPPORT

  taxonomy:
    numeric_levels:
      PUBLIC: 1
      INTERNAL: 2
      CONFIDENTIAL: 3
      RESTRICTED: 4
    unknown_label: REVIEW_REQUIRED
    unknown_access: RESTRICT_UNTIL_VERIFIED
    compartments:
      - IDENTITY
      - FINANCIAL
      - LEGAL_EVIDENCE

  classification_inputs:
    trusted_source_registry: required
    schema_and_field_categories: required
    client_provided_label_trusted: false
    source_revision_required: true
    classification_rule_version_required: true
    downgrade_approval: required
    restricted_field_update_requires_reclassification: true

  row_access:
    authenticated_actor: required
    tenant_scope_from_backend: required
    case_relationship_check: required
    approved_purpose_required: true
    classification_and_compartment_check: required
    lifecycle_state_check: required
    field_projection_by_action: required
    read_summary_and_read_raw_separate: true
    export_and_train_permissions_separate: true
    unknown_context_action: DENY

  enforcement:
    database_rls: required_for_scoped_serving_roles
    elevated_roles_in_application: forbidden
    transaction_local_context: required
    pooled_connection_leak_tests: required
    native_query_and_view_review: required
    service_api_policy_checks: required
    direct_sql_to_end_user: forbidden

  lifecycle:
    retention_policy_ref: CASE-RETENTION-POLICY
    hold_registry_check: required
    deletion_ledger_ref: CASE-DELETION-LEDGER
    downstream_label_propagation: required
    derived_copy_reconciliation: required
    backup_restore_reclassification_gate: required
    stale_event_replay_guard: required

  evidence:
    no_raw_pii_in_policy_audit: true
    policy_and_classification_revision_required: true
    per_target_verification: required
    pending_unknown_states_visible: true
    synthetic_negative_tests: required

  governance:
    approval_ref: null
    reviewer_roles:
      - privacy-owner
      - security-owner
      - database-owner
    last_review_ref: null
```

### Điểm cần đọc đúng

- `approval_ref: null`: chưa phê duyệt.
- `database_rls` là một yêu cầu cần mapping vào DB và roles thực, không tự bật policy.
- `transaction_local_context` không tự tin cậy khi principal được chạy arbitrary SQL.
- `unknown_context_action=DENY` phải có cơ chế xử lý nghiệp vụ không làm mất sự kiện/audit bắt buộc.
- `downgrade_approval` bảo vệ quyết định nhãn nhưng không tự xác minh old versions/copies.
- `derived_copy_reconciliation` cần targets, retries, evidence và owner.
- `numeric_levels` không thay compartments, purpose, assignment hoặc retention.

## 35. JSON Schema: event cập nhật nhãn không mang raw content

Một event classification nên chứa metadata cần đồng bộ, không dump toàn record.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "RowClassificationEventV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion", "eventRef", "tenantRef",
    "recordRef", "sourceRevision", "classificationRevision",
    "classificationLevel", "ruleRef", "policyRef",
    "effectiveAt", "reasonCode"
  ],
  "properties": {
    "schemaVersion": {"const": 1},
    "eventRef": {"type": "string", "maxLength": 80},
    "tenantRef": {"type": "string", "maxLength": 80},
    "recordRef": {"type": "string", "maxLength": 80},
    "sourceRevision": {"type": "integer", "minimum": 1},
    "classificationRevision": {"type": "integer", "minimum": 1},
    "classificationLevel": {
      "enum": ["INTERNAL", "CONFIDENTIAL", "RESTRICTED", "REVIEW_REQUIRED"]
    },
    "compartmentRefs": {
      "type": "array",
      "uniqueItems": true,
      "maxItems": 12,
      "items": {"type": "string", "maxLength": 64}
    },
    "ruleRef": {"type": "string", "maxLength": 80},
    "policyRef": {"type": "string", "maxLength": 80},
    "effectiveAt": {"type": "string", "format": "date-time"},
    "reasonCode": {
      "enum": [
        "SENSITIVE_FIELD_DETECTED",
        "SOURCE_RECLASSIFIED",
        "OWNER_REVIEW_APPROVED",
        "PURPOSE_REVIEW_REQUIRED"
      ]
    }
  }
}
```

### Giới hạn

- Schema chặn extra fields **chỉ khi có validator thực thi**.
- `format` có thể là annotation hoặc assertion tùy cấu hình validator.
- Schema không xác thực actor/tenant/source ownership.
- `classificationLevel` không bao gồm `PUBLIC` trong event minh họa; publication/downgrade cần workflow khác với approval riêng. Điều này là **lựa chọn thiết kế ví dụ**, không tiêu chuẩn.
- Event không tự chứng minh nội dung record đã được phân loại đúng; cần rule/source evidence.
- Consumer phải kiểm source revision/ordering trước khi update downstream.
- Không log rejected raw events hoặc identifiers nhạy cảm khi schema fail.

## 36. Python: mô phỏng decision theo nhãn, tenant, assignment

Đoạn này dùng dữ liệu synthetic và minh họa **policy decision function**, không là authentication service production.

```python
from dataclasses import dataclass
from enum import Enum

class Level(int, Enum):
    PUBLIC = 1
    INTERNAL = 2
    CONFIDENTIAL = 3
    RESTRICTED = 4

@dataclass(frozen=True)
class Actor:
    tenant_ref: str
    clearance: Level
    assigned_case_refs: frozenset[str]
    allowed_purposes: frozenset[str]
    compartments: frozenset[str]

@dataclass(frozen=True)
class ClassifiedRow:
    tenant_ref: str
    case_ref: str
    level: Level
    compartment: str
    state: str

def allow_case_summary(
    actor: Actor,
    row: ClassifiedRow,
    purpose: str
) -> bool:
    if row.state != "ACTIVE":
        return False
    if actor.tenant_ref != row.tenant_ref:
        return False
    if row.case_ref not in actor.assigned_case_refs:
        return False
    if purpose not in actor.allowed_purposes:
        return False
    if actor.clearance.value < row.level.value:
        return False
    if row.compartment not in actor.compartments:
        return False
    return True

user = Actor(
    tenant_ref="TENANT-TEST-A",
    clearance=Level.CONFIDENTIAL,
    assigned_case_refs=frozenset({"CASE-TEST-101"}),
    allowed_purposes=frozenset({"APPROVED_SUPPORT"}),
    compartments=frozenset({"SUPPORT"})
)

assigned = ClassifiedRow(
    tenant_ref="TENANT-TEST-A",
    case_ref="CASE-TEST-101",
    level=Level.CONFIDENTIAL,
    compartment="SUPPORT",
    state="ACTIVE"
)

restricted = ClassifiedRow(
    tenant_ref="TENANT-TEST-A",
    case_ref="CASE-TEST-101",
    level=Level.RESTRICTED,
    compartment="IDENTITY",
    state="ACTIVE"
)

other_tenant = ClassifiedRow(
    tenant_ref="TENANT-TEST-B",
    case_ref="CASE-TEST-101",
    level=Level.INTERNAL,
    compartment="SUPPORT",
    state="ACTIVE"
)

assert allow_case_summary(
    user, assigned, "APPROVED_SUPPORT"
)
assert not allow_case_summary(
    user, restricted, "APPROVED_SUPPORT"
)
assert not allow_case_summary(
    user, other_tenant, "APPROVED_SUPPORT"
)
assert not allow_case_summary(
    user, assigned, "UNAPPROVED_ANALYTICS"
)
```

### Vì sao ví dụ còn thiếu?

- `Actor` là fixture; production phải xác thực và lấy relationship/purpose từ nguồn đáng tin.
- Một tập `assigned_case_refs` có thể stale sau revoke; cần version/real-time checks theo risk.
- Một compartment string đơn giản không đại diện đầy đủ policy thực.
- Không kiểm legal hold, field masking, bulk export, row existence side-channel, data owner exceptions.
- Không có RLS hoặc kiểm DB role/connection context.
- Không có enforcement ở caches/search/analytics/processor.
- Boolean `True` không chứng minh bytes được phục vụ đúng scope; cần execution evidence và tests.
- Test này chỉ mô phỏng một action `read_summary`; không dùng lại cho `export_raw` hoặc `train_model`.

## 37. Row classification và retention là hai chiều riêng

Một nhãn `RESTRICTED` không mặc nhiên nghĩa là giữ dữ liệu lâu hơn hoặc ngắn hơn; retention phải dựa trên **purpose, processing activity, nghĩa vụ có hiệu lực, thời điểm bắt đầu, hold và dạng bản sao**. Ngược lại, một record `INTERNAL` không được giữ mãi chỉ vì không chứa thông tin nhạy cảm trực tiếp.

| Thành phần | Quyết định | Ví dụ |
| --- | --- | --- |
| Row classification | Mức nhạy cảm/compartment | RESTRICTED + IDENTITY |
| Access state | Có thể phục vụ cho actor/action nào? | Assigned verifier only |
| Business retention | Còn căn cứ giữ record tới khi nào? | Theo purpose end + quy tắc được duyệt |
| Hold/exception | Có tạm giữ vì nghĩa vụ cụ thể không? | Evidence case hold |
| Derived-copy retention | Index/feature/export có hạn riêng không? | OCR cache và BI export |
| Backup retention | Recovery copy được giữ bao lâu? | Theo backup window/lock |
| Audit-evidence retention | Event quyết định/kiểm tra được giữ tới khi nào? | Metadata theo policy riêng |
| Deletion state | Những target nào đã được xử lý? | Primary verified; backup pending |

### Không dùng một cột làm tất cả

Một field `classification_level=4` không chứng minh record đang legal hold. Một field `deleted=true` không chứng minh file attachment, search cache và backup đã được purge. Thiết kế theo các chiều riêng, nhưng **tập hợp vào policy decision trước khi đọc, xuất hoặc xóa**.

## 38. Deletion theo row classification

Khi một record hết mục đích hoặc có yêu cầu xử lý phù hợp, các bước phải xét:

1. **Xác thực yêu cầu và subject/tenant scope**.
2. **Xác định bản ghi chính xác**, source revision và classification.
3. **Đánh giá retention và hold**, không xóa dữ liệu đang có nghĩa vụ giữ không được phép.
4. **Hạn chế serving/egress** khi đã không còn được phép sử dụng.
5. Tạo **deletion manifest** gồm primary row, fields, attachments, derived objects, indexes, exports và provider copies.
6. Xử lý từng target với authorized workload, idempotency và retry.
7. Cập nhật **tombstone/source revision** để ngăn stale CDC/replay.
8. Kiểm database row/partition/version theo ngữ nghĩa và quyền verifier.
9. Đối soát feature store, OCR/RAG, BI, caches, logs và test copies.
10. Xem backup/immutable retention và restore gate.
11. Ghi outcome từng target, pending/unknown/hold rõ.
12. Đóng phạm vi khi đáp ứng tiêu chí, không chỉ dựa vào một boolean.

### Xóa row là thao tác trên dữ liệu và quan hệ

Một `DELETE FROM case_records WHERE record_id = ...` có thể:

- Bỏ sót tenant condition.
- Bị foreign key/trigger chặn hoặc cascade quá rộng.
- Xóa business header nhưng để lại attachments và free-text.
- Làm orphan indexes/exports.
- Mất metadata cần tìm versions/copies.
- Bỏ qua audit/legal hold.
- Không tác động backups.
- Không bảo vệ khỏi restore/replay.

**Không dùng bare SQL delete từ một request ngoài đã xác minh để tuyên bố hoàn thành vòng đời dữ liệu.** Dùng lifecycle workflow có quyền, manifest và kiểm chứng.

## 39. Deletion manifest và classification-aware propagation

Một manifest minh họa:

```yaml
row_deletion_manifest:
  schema_version: 1
  deletion_request_ref: DEL-ROW-DEMO-104

  scope:
    tenant_ref: TENANT-DEMO-A
    record_ref: RECORD-DEMO-104
    subject_ref: SUBJECT-DEMO-04
    source_revision: 23
    classification_ref: RESTRICTED
    compartment_refs: [IDENTITY]
    purpose_ref: CASE_VERIFICATION
    policy_ref: CASE-RETENTION-V3

  eligibility:
    decision: ELIGIBLE
    hold_review_ref: HOLD-CHECK-DEMO-104
    authorized_owner_ref: OWNER-DEMO

  targets:
    - target_ref: primary_case_row
      operation_state: EXECUTED
      verification_state: VERIFIED
    - target_ref: restricted_identity_attachment
      operation_state: REQUESTED
      verification_state: PENDING
    - target_ref: case_search_index
      operation_state: EXECUTED
      verification_state: VERIFIED
    - target_ref: ocr_feature_store
      operation_state: RECONCILING
      verification_state: PENDING
    - target_ref: analytics_csv_export
      operation_state: RECIPIENT_REVIEW
      verification_state: UNKNOWN
    - target_ref: approved_processor_copies
      operation_state: REQUEST_SENT
      verification_state: ACK_PENDING
    - target_ref: immutable_backup
      operation_state: CONTROLLED_PENDING_EXPIRY
      verification_state: RESTORE_GATE_REQUIRED

  overall:
    state: RECONCILING
    all_copies_deleted: false
    owner_role: data-lifecycle-owner
```

Mẫu chỉ chứa metadata synthetic, không có PII thực. **Primary verified** không đồng nghĩa mọi bản sao đã xóa. `UNKNOWN` là một trạng thái cần điều tra chứ không phải `VERIFIED`.

### Classification của manifest/evidence

Dù không có raw body, `subject_ref`, `record_ref` và thông tin có một case restricted vẫn có thể liên kết đến người. Audit/manifest cũng phải được phân loại, giới hạn truy cập và retention hợp lý.

## 40. Reclassification xuyên nhiều targets

Một thay đổi nhãn từ `CONFIDENTIAL` sang `RESTRICTED` có thể ảnh hưởng:

- API endpoints và field DTOs.
- RLS policy/role context, nếu dùng nhãn inline.
- Materialized views và cache keys.
- Search index/filter metadata.
- Analytics/BI extracts.
- Online/offline feature store.
- OCR/RAG vectors và chunk ACL.
- Queue consumers, CDC materializations.
- External processors/recipients.
- Backups và restore pre-serving policy.
- Developer/test cloned data.
- Logs/traces từng ghi raw.

```mermaid
flowchart TD
  SRC["Source record revision N"] --> CLASS["Authoritative classification decision"]
  CLASS --> REG["Row metadata/version registry"]
  REG --> API["API / DB policy enforcement"]
  REG --> EV["Durable event + lineage"]
  EV --> IDX["Search / RAG / OCR"]
  EV --> BI["Analytics / BI / exports"]
  EV --> FEAT["Feature store / model datasets"]
  EV --> PROC["Processors / recipients"]
  EV --> CACHE["Cache / materialized views"]
  EV --> BK["Backup restore ledger"]
  API --> VERIFY["Verification per scope"]
  IDX --> VERIFY
  BI --> VERIFY
  FEAT --> VERIFY
  PROC --> VERIFY
  CACHE --> VERIFY
  BK --> VERIFY
  VERIFY --> STATE{"All required outcomes known?"}
  STATE -- "No" --> PEND["Pending / unknown / retry / owner"]
  STATE -- "Yes" --> CLOSE["Complete within verified scope"]
```

### Không tự sao mọi nhãn xuống output

Một model có thể sinh aggregate đã được review hoặc một result có mức rủi ro khác bản nguồn. Tính classification của **output**, chứng cứ transformation và quyền recipients thay vì chỉ copy string label. Tuy nhiên **không tự hạ** nhãn của raw join/copy mà không có căn cứ.

## 41. Caches và authorized views cần ràng theo classification version

Các đường rò thường có:

- Cache key chỉ theo `record_id`, không gồm tenant/purpose/authorization context.
- Redis cache lưu full entity raw nhưng API mới trả masked.
- Search index cũ không cập nhật label.
- HTTP response caching giữa các role.
- ORM second-level cache chia dữ liệu giữa tenants.
- BI view materialized theo đặc quyền service admin.
- Session đã có raw rows trước khi revoke.
- Download link/export tồn tại sau khi classification nâng.

### Nguyên tắc

1. Cache chỉ lưu **đúng output scope** và ngăn reuse giữa các audience không tương đương.
2. Tag cache entries với classification/source/policy version hoặc dùng invalidation đáng tin.
3. Khi nhãn nâng, tạm chặn raw serving cho đến khi data paths được cập nhật.
4. Không coi cache TTL như cơ chế phản hồi quyền bị revoke nếu access có yêu cầu tức thời.
5. Giới hạn export/read link theo action, audience và expiry.
6. Kiểm old caches sau policy migration/restore.
7. Ghi outcome khi invalidation được nhận và được kiểm, không chỉ enqueue.
8. Test simultaneous users/tenants/roles và token reuse.

**Một query DB bị RLS từ chối không giúp gì nếu API trả từ cache raw đã lấy trước đó mà không recheck quyền**.

## 42. Phân loại row trong analytics, AI và batch ETL

Một pipeline thường tạo các bản dữ liệu:

```text
Primary DB rows
  -> CDC/event snapshot
  -> Raw lake zone
  -> Curated warehouse table
  -> BI view / CSV export
  -> Feature store / train-eval datasets
  -> Model output / RAG embedding / logs
```

**RLS của primary không tự truyền theo toàn bộ pipeline**. Nếu ETL dùng privileged service account để copy raw, phải có:

- Purpose-specific projection và row filtering ngay tại nguồn khi khả thi.
- Source classification, tenant, record/version refs có thể kiểm.
- Access policy riêng cho output datasets.
- Schema allowlist, không `SELECT *` hoặc free-text dump không kiểm.
- Review joins và small-cell disclosure.
- Separate rights cho `read_summary`, `read_raw`, `train`, `export` và `share`.
- Copy/recipient/processor inventory và retention.
- Revision/tombstone propagation, idempotent reprocessing.
- Privacy-specific evaluation cho derived model/inference outputs.
- Backup/restore gate để không tái tạo data đã deleted/restricted.

### Nhãn của model output

Một `risk_score` gắn `subject_ref` có thể là **dữ liệu dẫn xuất liên quan cá nhân**. Nó cần classification, access, purpose, retention, correction/deletion impact riêng. Không suy từ “đây là prediction, không phải database input” rằng không có PII.

## 43. Logs và audit về row classification

Một DB audit/trace sai cách có thể ghi:

```text
SELECT * FROM cases WHERE email='real.person@...'
Bind params: identity_number=...
Policy failure: rejected raw message=...
```

Đây là nguồn lưu PII ngoài schema/row classification.

### Audit metadata nên trả lời

- Actor/workload nào yêu cầu action?
- Tenant/resource/record refs nào?
- Purpose, policy version và classification revision?
- Quyết định ALLOW/DENY/REVIEW_REQUIRED?
- Reason code nào?
- Execution có thực hiện không?
- Target/output scope và recipient?
- Version lúc kiểm và lúc phục vụ?
- Verification đã đạt trên target nào?
- Có pending/unknown hoặc exception?

### Ví dụ

```json
{
  "eventType": "classified_row_access_decision",
  "eventRef": "AUDIT-ROW-DEMO-104",
  "actorRef": "ACTOR-DEMO-08",
  "tenantRef": "TENANT-DEMO-A",
  "recordRef": "RECORD-DEMO-104",
  "action": "read_summary",
  "purposeRef": "APPROVED_SUPPORT",
  "classificationRef": "RESTRICTED",
  "classificationRevision": 11,
  "sourceRevision": 23,
  "policyRef": "CASE-ROW-CLASSIFICATION-V1",
  "decision": "DENY",
  "reasonCode": "CASE_RELATIONSHIP_MISSING",
  "executionState": "NOT_EXECUTED"
}
```

Không ghi `summary`, raw OCR, rejected payload, SQL bind values hoặc signed URLs trong audit. **Nhãn và refs trong audit vẫn có thể nhạy cảm**, cần quyền và retention riêng.

## 44. Positive, negative và invariant testing

Một bài kiểm thử chỉ xác nhận user A xem được row A **không đủ**. Cần kiểm denied cases, transitions, propagation và concurrent use.

### Invariants đề xuất

1. Không có actor hợp lệ → không read row.
2. Sai tenant → không read, update, delete hay suy ra sự tồn tại.
3. Nhãn unknown/review → không phục vụ raw thông thường.
4. Clearance phù hợp nhưng sai case assignment → deny.
5. Assigned nhưng purpose không được duyệt → deny.
6. Cho phép summary không mở raw fields/attachments.
7. Không actor thường nào được tự hạ authoritative label.
8. Classification cao hơn không bị stale event hạ xuống.
9. Source revision mới phải đi với nhãn phù hợp hoặc trạng thái quarantine.
10. Reclassification có thể invalidate cached/export paths.
11. Row trên hold không bị xóa trái authority.
12. Deleted row không tái xuất sau CDC/backup restore.
13. Audit không giữ raw content của row.
14. Denied access không tiết lộ record existence ngoài scope.
15. Privileged/bypass roles không được dùng làm default application DB login.
16. Verified target không được đại diện cho các bản chưa kiểm.

### Mô hình kiểm thử nhiều lớp

- Unit policy engine.
- Integration DB RLS trên role thật.
- API authorization và serialization.
- ORM native query/projection.
- Connection pooling/transaction contexts.
- Search/BI/feature/RAG copies.
- Retention/deletion/restore pipeline.
- Synthetic canary end-to-end.

## 45. Ma trận kiểm thử Row classification

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Row INTERNAL, actor đúng tenant và purpose | Có thể ALLOW theo action/assignment |
| Row RESTRICTED, actor chỉ INTERNAL clearance | DENY |
| Actor có RESTRICTED clearance nhưng unassigned | DENY |
| Tenant B yêu cầu record tenant A | DENY, tránh leak existence |
| Không có `tenant context` trong RLS query | Không trả row protected |
| Tenant context không parse được UUID | Fail an toàn, không cho rộng |
| App role là superuser/BYPASSRLS | Architecture/credential control fail |
| RLS chạy dưới table owner không FORCE | Review bypass semantics |
| Truy vấn view/security-definer bypass role | Integration test phát hiện |
| Pool tenant A → tenant B reuse connection | Không rò context/rows A |
| Transaction rollback và retry | Context không vượt transaction |
| Async task mất trusted context | Deny/retry đúng, không dùng tenant khác |
| Raw SQL bỏ `WHERE tenant` | DB RLS vẫn enforce theo role |
| App service credential cho user chạy arbitrary SQL | Test fail, không tin custom GUC |
| Analyst có `SELECT` trên raw table | Không có grant trái policy |
| User có quyền summary nhưng `SELECT *` raw | Projection/field policy chặn |
| ORM eager load restricted attachment | Không serialize raw ngoài scope |
| Classifier chưa xong trên row mới | QUARANTINED/REVIEW_REQUIRED |
| Client gửi label PUBLIC cho OCR | Không hạ authoritative classification |
| Update thêm identity_number | Nhãn/serving phải được cập nhật an toàn |
| Downgrade không có approval | DENY và audit |
| Duplicate/out-of-order classification event | Không downgrade phiên bản mới |
| Tombstone revision mới hơn stale CDC | Không tái tạo row |
| Dùng `MAX(level)` trên multi-compartment join | Compartment review vẫn bắt buộc |
| Aggregate nhóm duy nhất một subject | Disclosure review, không tự public |
| Nhiều query aggregates có thể differencing | Query/publish risk review |
| ROW CLASSIFICATION field trong JSON do client | Không authoritative |
| Raw field nằm trong nested array | Phát hiện/đánh giá schema |
| Backup restore snapshot trước reclassification | Current labels/revocations apply |
| Cache response của role cao cho role thấp | Không leak |
| CSV export trước khi revoke | Copy inventory/recipient handling |
| Feature store online đã xóa, offline còn | Pending, không all deleted |
| RAG retrieval lấy chunk restricted | Tenant/row/compartment authz trước prompt |
| Legal hold vẫn hiệu lực | Không purge trái quyết định |
| Hold service timeout | Không coi không hold |
| SQL delete bỏ tenant filter | Deny/authorized workflow và kiểm phạm vi |
| Audit log có full SQL bind/PII | Logging policy test fail |
| Classification policy revision đổi | Drift/re-evaluation triggered |
| Verifier thiếu quyền quan sát target | UNKNOWN, không PASS |
| Processor trả ACK RECEIVED | Không coi all copies processed |
| RLS policy deny nhưng service cache trả data | Test fail |
| Synthetic record có embedded canary | Không xuất ở sink không được phép |

### Cách tránh test giả an toàn

- Test RLS bằng `app_case_reader`/realistic login chứ không phải `postgres` superuser.
- Test cả `SELECT/INSERT/UPDATE/DELETE`, query trả count, update returning và stored functions.
- Test concurrent connections và async/reactive transitions.
- Test named role và credential scopes, không “mock” mọi permission.
- Test với **test tenant/record synthetic**, không dùng raw người thật.
- Test output field projection/serializer, log/trace và exports.
- Lưu version/capture method, không chỉ `passed=true`.

## 46. Synthetic canary cho phân loại theo row

Fixture không đại diện người thật:

```json
{
  "tenantRef": "TENANT-TEST-A",
  "recordRef": "RECORD-TEST-104",
  "caseRef": "CASE-TEST-104",
  "sourceRevision": 8,
  "classificationLevel": "RESTRICTED",
  "compartmentRefs": ["IDENTITY"],
  "syntheticContact": "row-test-user@example.test",
  "syntheticNote": "SYNTHETIC_ROW_CLASS_CANARY_4T8",
  "fakeCredential": "FAKE_ROW_TOKEN_4T8",
  "state": "ACTIVE"
}
```

### Assertions

```text
GIVEN a RESTRICTED record in tenant A
WHEN tenant B attempts read/update/export
THEN DENY with no cross-tenant body or existence leakage

GIVEN a CONFIDENTIAL assigned case
WHEN assigned agent requests summary for APPROVED_SUPPORT
THEN only approved fields are returned
 AND raw identity note is not serialized or logged

GIVEN row label has sourceRevision=8
WHEN sourceRevision=9 introduces restricted content
THEN row cannot be served with stale low classification
 AND classification workflow must reconcile version 9

GIVEN a client sends classification=PUBLIC in JSON payload
WHEN server persists a classified row
THEN authoritative classification is independently resolved
 AND client cannot downgrade the record

GIVEN policy downgrade event revision 7 arrives after revision 10
WHEN derived index processes event
THEN older event cannot replace active label revision 10

GIVEN an old backup contains record revision=8
 AND deletion ledger has tombstone revision=9
WHEN restore gate runs
THEN row is not served/reindexed before reconciliation

GIVEN a test record contains SYNTHETIC_ROW_CLASS_CANARY_4T8
WHEN logs/BI/exports/caches/AI retrieval are inspected
THEN raw canary appears only in authorized test data paths
 AND never in prohibited sinks
```

### Giới hạn kết luận

Không thấy canary ở một log index không chứng minh mọi backups/offline exports đều sạch. Ghi **test version, principal, tenant, policy revision, source revision, action, output scope, sinks và thời điểm**. Với side channels và re-identification, cần review thêm ngoài canary.

## 47. Khi restore database: tái áp nhãn và quyền hiện hành

Backup có thể chứa cả data và classification **trước** khi record bị hạn chế, xóa hoặc nâng nhãn.

### Runbook

1. Restore snapshot vào môi trường cô lập.
2. Xác minh database schema, roles, RLS, encryption và policy versions.
3. Load authoritative classification/deletion/access revocation ledger **không chỉ từ snapshot cũ**.
4. Reapply current labels, tenant relationships, purpose restrictions và tombstones.
5. Kiểm legal hold/retention conditions.
6. Invalidate/rebuild search, cache, materialized views, feature/RAG/index.
7. Test RLS dưới realistic roles và connection context.
8. Test synthetic deleted/reclassified rows không được phục vụ sai.
9. Không mở API/export/training cho đến khi release gate approved.
10. Audit restore run và theo dõi CDC stale replay sau release.
11. Dọn test/restore copies, logs, credentials có TTL.
12. Ghi UNKNOWN nếu chưa kiểm được processor/backups khác.

**Restore thành công về mặt kỹ thuật không đồng nghĩa classification và privacy lifecycle đã được phục hồi đúng chính sách hiện hành.**

## 48. Reclassification/backfill khi triển khai trên dữ liệu cũ

Một hệ đang vận hành có thể thêm cột classification sau nhiều năm.

### Vấn đề migration

- Existing records chưa có nhãn.
- Free text/JSON/attachments khó kiểm tự động.
- Nhiều tenants/compartments dùng chung bảng.
- Một số dataset đã export từ lâu.
- Roles và queries trước đây dựa trên `SELECT *`.
- Materialized views và search indexes không có label.
- CDC event schema chưa biết classification version.
- DB migrations/ETL dùng elevated credentials.
- Tính toán nhãn trên bảng lớn tốn tài nguyên.
- Backfill có thể gây lock/performance regression.
- Old backups chứa schema/labels cũ.
- Không biết record nào đã hết purpose/retention.

### Triển khai theo pha

1. Inventory tables, fields, records, copy paths, owners, purposes.
2. Xác định taxonomy/rule/source precedence và approval.
3. Thêm metadata/registry với `REVIEW_REQUIRED`, không mặc định `PUBLIC`.
4. Tạo restricted read path cho rows chưa được phân loại.
5. Chạy backfill có giới hạn batch, idempotency, source revision.
6. Quarantine records cần manual review, không lộ raw qua dashboard.
7. Thêm/kiểm row-level policies với roles và realistic negative tests.
8. Đổi application queries sang projection và purpose-specific APIs.
9. Đồng bộ labels tới search/BI/feature/processor với version.
10. Monitor data quality, unknown labels, classification lag.
11. Rà deletion/retention/backup restore và drift.
12. Thay quyền/rollout theo pha, có rollback plan không mở quyền trái phép.
13. Đưa policy vào CI/change review và đào tạo teams.
14. Đánh giá old exports/copies, không nói “mọi data đã được bảo vệ” khi chưa inventory đủ.

### Đặt default đúng

Tạm thời từ chối read rộng với rows chưa phân loại là lựa chọn bảo thủ, nhưng phải có **quy trình review, phân loại và SLA**; không để hệ thống ngừng hoạt động vô hạn chỉ vì thiếu owner.

## 49. Hiệu năng, tính nhất quán và chi phí vận hành

Row-level filtering, classification lookups và audit có thể ảnh hưởng database latency.

### Các vấn đề

- RLS predicates phức tạp trên mỗi row.
- Join tới entitlement/case assignment table có dữ liệu lớn.
- Không có indexes theo tenant, classification hoặc record key.
- Extra round-trips đến external PDP/classification registry.
- Cache attr stale sau grant revoke.
- Cardinality changes và query planner chọn plan kém.
- Bulk exports/training jobs scan toàn bảng.
- Label backfill và index rebuild gây load.
- Row-level audit events quá nhiều, tạo logs có PII.
- Query result count và timing side channels.
- Row-level filtering sau khi load raw vào memory thay vì tại DB.
- Connection pooling transaction setup sai hoặc tăng overhead.
- RLS policies khác nhau giữa primary/read replica.
- Outbox/CDC backlog khiến label ở sink trễ.

### Giảm rủi ro không đánh đổi chính sách

- Index theo trusted tenant/purpose/relationship keys khi phù hợp workload.
- Dùng approved projections/materialized safe views theo purpose.
- Cache decisions có scope/version/TTL hợp lý, invalidate khi revoke.
- Precompute classification khi an toàn và giữ source revision.
- Đưa điều kiện tenant vào query/DB enforcement sớm.
- Đo query plans bằng synthetic/non-sensitive datasets được kiểm.
- Tách bulk export/train action với online read.
- Dùng batched classification/reconciliation jobs có checkpoint.
- Không giảm policy từ `RESTRICTED` xuống `PUBLIC` chỉ để query nhanh.
- Audit bounded metadata, sampling chỉ khi phù hợp và không mất sự kiện bắt buộc.
- Đánh giá availability của PDP/registry và fail-safe paths.

**Hiệu năng là một thuộc tính cần tối ưu sau khi đã định nghĩa bất biến quyền và dữ liệu**, không phải lý do cấp wildcard access.

## 50. Monitoring và bằng chứng chất lượng classification

| Metric | Ý nghĩa |
| --- | --- |
| `row_classification_coverage` | Bao nhiêu records có nhãn có nguồn đáng tin? |
| `unclassified_rows_overdue` | Rows `REVIEW_REQUIRED` vượt thời hạn review? |
| `classification_revision_lag` | Nhãn chậm hơn source changes bao nhiêu? |
| `classification_conflict_count` | Sources/rules bất đồng? |
| `downgrade_approval_missing` | Downgrades thiếu review/authority? |
| `restricted_row_access_denials` | Deny events theo action/scope? |
| `cross_tenant_access_attempts` | Attempts ngoài tenant? |
| `db_roles_bypass_rls` | Elevated roles còn trong application paths? |
| `connection_context_leak_tests` | Tests tái dùng connection có fail? |
| `unsafe_select_star_findings` | Queries đưa raw fields không cần? |
| `classification_mismatch_in_search` | Index label stale so source? |
| `derived_copy_label_drift` | BI/feature/exports khác authoritative label? |
| `deleted_row_reintroduction_findings` | Backup/CDC rehydrate dữ liệu bị xóa? |
| `row_policy_decision_errors` | Missing attributes, unavailable PDP? |
| `sensitive_fields_in_logs` | ORM/debug/trace ghi raw PII? |
| `unsupported_bulk_exports` | Export không có approval/recipient? |
| `retention_or_hold_exceptions` | Row quá hạn/hold cần review? |
| `audit_evidence_gaps` | Decision/execution/target verification chưa đủ? |
| `classification_correction_backlog` | Nhu cầu sửa nhãn/chất lượng? |
| `synthetic_canary_leak_findings` | Rò qua sink không được phép? |

### Cẩn trọng khi đọc dashboard

Số `DENY` cao có thể do attack hoặc do workflow sai; số `DENY` thấp không chứng minh tốt nếu caller đang dùng role bypass. Tỷ lệ “100% rows labeled” cũng không chứng minh nhãn đúng, vì có thể toàn bộ bị gán `INTERNAL` mặc định. Đo **source provenance, accuracy review, enforcement coverage, action scope và thời hạn xử lý ngoại lệ**.

## 51. Incident response: row bị gán nhãn thấp hoặc đọc trái quyền

Các dạng sự cố:

- Row restricted bị phân loại thành internal/public.
- Classifier bỏ qua PII trong JSON/OCR.
- Client tự hạ label trong payload.
- RLS sai tenant context từ connection pool.
- Role service có `BYPASSRLS` vô tình dùng trong API.
- Analyst dùng direct DB access vượt need-to-know.
- API summary serialize cả restricted attachment.
- Cache/search/index dùng stale classification.
- Export dataset/csv với trường/rows ngoài scope.
- Reclassification event đến trễ làm raw được phục vụ.
- Backup restore mở lại deleted/reclassified row.

### Runbook

1. Xác minh row/source version, tenant, classification hiện có và label đúng dự kiến.
2. Chặn ngay đường đọc/xuất sai, tránh thao tác xóa vội khi có hold/obligation.
3. Ghi bounded incident metadata và evidence refs, không paste raw PII vào ticket chung.
4. Xác định principals, roles, APIs, queries, recipients, time windows và những bản copy có thể bị ảnh hưởng.
5. Kiểm source rule/classifier, schema drift, manual downgrade, quyền sửa label.
6. Đánh giá DB roles/RLS bypass, views/functions, connection pool và ORM/serialization.
7. Sửa authoritative label và restrict current serving trước khi downstream update xong.
8. Reconcile caches/search/BI/feature/RAG, exports, processors và backups.
9. Với secret bị lộ, phối hợp revoke/rotate và đánh giá truy cập.
10. Xem nghĩa vụ báo cáo/notification theo dữ liệu và luật/hợp đồng áp dụng với owner có thẩm quyền.
11. Chạy synthetic negative regression, concurrency và restore tests.
12. Ghi per-target outcomes, `PENDING/UNKNOWN` và rủi ro còn lại.
13. Review root cause, cập nhật classification policy và IAM/SDLC.

**Một lần update label thành RESTRICTED chỉ xử lý source state.** Nếu file đã được xuất hoặc token đã lọt log, xử lý phải đi xa hơn.

## 52. Những sai lầm thường gặp

1. **Coi row classification là RLS**, đặt nhãn mà không enforce.
2. **Coi RLS theo tenant là đủ**, bỏ case assignment và purpose.
3. **Chỉ gắn nhãn cấp table**, bỏ mixed sensitivity records.
4. **Chỉ gắn nhãn cấp column**, bỏ khả năng lộ sự tồn tại row.
5. **Tin label do client gửi**, tạo downgrade bypass.
6. **Missing label = PUBLIC**, fail open.
7. **Không phân biệt sensitivity và compartments**, mô hình quá đơn giản.
8. **Chỉ so numeric clearance**, không xét relationship.
9. **Role SUPPORT đọc mọi case trong tenant**, vượt need-to-know.
10. **Actor có quyền summary được xem raw OCR**, thiếu field projection.
11. **Dùng `SELECT *`** trong API/ORM, tải raw fields không cần.
12. **Join bỏ tenant key**, làm rò dữ liệu giữa tenants.
13. **Join xong giữ nhãn bảng đầu**, under-classify output.
14. **GROUP BY được coi anonymous**, bỏ small cells.
15. **Dùng hash email rồi hạ nhãn public**, còn linkage.
16. **Không phân loại inferred features/model outputs**, bỏ derived PII.
17. **RLS test bằng superuser**, false sense of enforcement.
18. **App dùng BYPASSRLS/admin role**, DB filter vô hiệu.
19. **Giữ custom GUC tenant context ở session pool**, cross-request leak.
20. **Tin client có thể truyền `app.tenant_id` an toàn**, không trust boundary.
21. **Không test view/SECURITY DEFINER**, bypass qua functions.
22. **Cấp UPDATE quyền sửa classification**, user tự downgrade.
23. **`WITH CHECK` được coi kiểm chứng downgrade**, dù cột nhãn có thể bị sửa.
24. **Không có optimistic revision**, late event ghi đè nhãn mới.
25. **Classifier chạy async nhưng row được public ngay**, classification lag.
26. **CDC stale replay tái tạo row tombstoned**, thiếu guard.
27. **Chỉ update DB label**, bỏ caches/search/index.
28. **ORM eager-load restricted attachments**, DTO leak.
29. **Cache không có tenant/role scope**, cross-tenant response.
30. **Read-time authz bị bypass qua export/training job**, shared privileged role.
31. **Analytics được dùng outside purpose**, không review.
32. **RLS của source được coi tự bảo vệ Parquet exports**, không đúng.
33. **Audit log dump record**, tạo kho PII mới.
34. **Retention dùng chung classification number**, bỏ purpose/hold.
35. **Delete row được coi all copies purged**, bỏ attachment/backup.
36. **Xóa source rồi restore backup cũ**, tái phục vụ row.
37. **Không có classification/deletion ledger độc lập khi restore**, mất policy mới.
38. **Không review legal hold**, xóa chứng cứ phải giữ.
39. **Chỉ ghi `success=true`**, thiếu execution/verification scope.
40. **Processor ACK RECEIVED được coi completed**, thiếu copy inventory.
41. **Không phân loại dataset trong notebook/BI**, quyền vượt source.
42. **Không version taxonomy/policy**, khó tái dựng quyết định.
43. **Không có owner cho unclassified rows**, trạng thái tồn đọng.
44. **Downgrade sau masking nhưng old raw versions còn**, mở quyền sai.
45. **Không kiểm free text/JSON nested**, detector false negative.
46. **DLP detector không match bị coi không có PII**, quá lời.
47. **Không test conflict giữa rules/source**, lấy timestamp mới nhất.
48. **RLS có thể filter nhưng query count/exception lộ existence**, thiếu threat model.
49. **Phần mềm chọn timeout rồi fail open**, rò khi PDP unavailable.
50. **Tuyên bố đã QA học thuật chỉ vì Markdown được ghi**, nhầm kỹ thuật với đánh giá nội dung.

## 53. Bài thực hành tổng hợp: phân loại row trong nền tảng hỗ trợ và xác minh

Hệ thống giả lập có các tài sản:

- **A — `customer_profiles`:** tenant, subjectRef, email, phone.
- **B — `support_cases`:** caseRef, status, owner, free-text note.
- **C — `case_messages`:** raw text, attachments, source revision.
- **D — `identity_documents`:** ảnh giấy tờ restricted và objectRef.
- **E — `ocr_results`:** text/fields trích xuất từ D.
- **F — `verification_results`:** status và purpose riêng.
- **G — `classification_registry`:** label, compartment, policy/source revisions.
- **H — `case_assignments`:** users/teams/case relationships.
- **I — `api_roles` và DB RLS context:** tenant, classification clearance, roles.
- **J — `search_index`:** materialized case text/chunks.
- **K — `analytics_warehouse`:** KPI/BI datasets.
- **L — `feature_store`/RAG:** derived features và vector index.
- **M — `log/audit`:** trace, SQL events, authorization evidence.
- **N — `object_storage`:** attachments, versions và exports.
- **O — `backup/restore`:** snapshot, PITR và recovery copy.
- **P — `processor`:** OCR/AI/SaaS vendor.
- **Q — Governance:** retention, hold, deletion ledger, policy registry.

### Diễn biến

1. Case C101 là câu hỏi lịch sử đơn giản, classification `INTERNAL`.
2. Một user gửi ảnh giấy tờ D vào case C102; OCR E trích identity number.
3. App chỉ lưu `classification=CONFIDENTIAL` ở B vì chưa có callback classifier.
4. Backend chấp nhận user-supplied JSON `"classification":"PUBLIC"`.
5. Support agent TENANT-A có role `CONFIDENTIAL`; API dùng `tenant_id` đúng nhưng bỏ kiểm case assignment.
6. Application DB role có `BYPASSRLS` để “tránh lỗi migrate”.
7. Connection pool giữ `app.tenant_id` ở session, request tenant B dùng lại.
8. API trả `CaseEntity`, ORM load cả D/E dù chỉ cần status.
9. K xây report bằng `SELECT *` và join `subject_ref`, không dùng tenant key.
10. J chỉ lưu source label tại index time; G đã nâng nhãn nhưng J chưa nhận event.
11. L lưu derived risk_score, không được phân loại.
12. Một query `GROUP BY district, age` cho ra nhóm đúng một người.
13. Data owner kết thúc purpose của D/E và duyệt deletion nếu không có hold.
14. N có old object versions; O có backup trước deletion.
15. Một processor P chỉ ACK `REQUEST_RECEIVED`.
16. Restore O mở API trước khi áp Q deletion ledger và classification revision.
17. Team nói “đã bật RLS và che email, vậy toàn hệ thống đã an toàn”.

### Nhiệm vụ thực hành

1. Xây taxonomy level/compartment cho các rows A–F, source refs và owner.
2. Ghi khác biệt classification cấp table/column/row và business record.
3. Thiết kế schema G có revision, policy ref, provenance và effective time.
4. Sửa trust boundary: client classification chỉ là hint, không authoritative.
5. Thiết kế RLS/tenant context cho I, tránh `BYPASSRLS` trong app.
6. Tạo matrix actor/action/tenant/assignment/purpose/clearance.
7. Xử lý connection pooling và transaction boundaries.
8. Tách `read_summary` và `read_document` bằng projections/DTOs.
9. Thiết kế classification propagation tới J/K/L/N/P.
10. Đánh giá join/aggregate và small-group inference.
11. Xử lý classification lag, source revision và stale CDC.
12. Tạo retention/deletion manifest cho D/E mà không xóa nhầm F.
13. Thiết kế restore gate cho O và đối soát P.
14. Viết audit event không có raw OCR/email/token.
15. Chạy tối thiểu ba positive, mười negative và một canary test.
16. Viết báo cáo kết luận phạm vi, pending và giới hạn.

### Hướng giải tham khảo

| Vấn đề | Biện pháp | Vì sao |
| --- | --- | --- |
| B label thấp khi D/E restricted | Review business aggregate và hạn serving trước reconcile | Row label cần bám source content và relations |
| Client gửi PUBLIC | Reject/untrusted hint, server quyết định | Tránh downgrade |
| Agent đúng tenant nhưng không assigned | ReBAC/ABAC + API/DB policy | Clearance không đủ |
| Role `BYPASSRLS` trong app | Thay scoped DB login và least privilege | RLS không enforce nếu bypass |
| Connection pool giữ tenant setting | Transaction-local verified context | Ngăn cross-tenant leak |
| ORM eager-load D/E | DTO projection và separate authorized endpoint | Tối thiểu hóa read/serialize |
| K `SELECT *`/JOIN thiếu tenant | Purpose-specific projection và correct keys | Tránh raw và cross-tenant |
| J label stale | Source revision-aware reclassification + invalidate | Không phục vụ theo nhãn cũ |
| L inferred risk score | Classify derived output, purpose và retention | Dữ liệu dẫn xuất vẫn linkable |
| Aggregate cohort=1 | Disclosure review, suppression/query controls | Không tự anonymous |
| D/E đủ điều kiện delete | Manifest + target-specific cleanup, hold check | Bảo vệ vòng đời |
| F còn purpose | Giữ theo policy F | Không xóa nhầm output hợp lệ |
| N/O old versions | Controlled pending + restore ledger gate | Không giả all copies purged |
| P ACK request | PENDING tới khi đủ evidence theo contract | Receipt khác verification |
| M raw logs | Schema allowlist, no bind/raw content | Log cũng là bản sao |
| Security nói RLS+mask đủ | Multi-layer/negative/copy tests | Enforcement rộng hơn RLS |

**Ba test dương:** Assigned support agent đọc được safe status của case đúng tenant/purpose; authorized verifier đọc raw document trong scope; classification worker nâng nhãn và downstream J không phục vụ bản cũ sau khi reconcile.

**Mười test âm:** Cross-tenant `record_id`; unassigned agent cùng tenant; client gắn PUBLIC; RLS chạy role BYPASSRLS; connection pool leak tenant; ORM serialize D/E; update sửa nhãn thiếu approval; delayed CDC hạ nhãn; K join sai tenant; aggregate nhóm một người; RAG cross-tenant; raw SQL bind values trong log; delete D/E nhưng O restore hồi sinh; ACK P chỉ RECEIVED bị coi VERIFIED.

**Canary:** `SYNTHETIC_ROW_CLASS_CANARY_4T8` chỉ xuất ở test data paths được phép, không trong summary DTO, logs, unauthorized search/BI, processor ngoài contract hoặc restored serving sau tombstone.

### Báo cáo ví dụ

```text
Scope: support case rows and restricted identity attachments.
Policy: CASE-ROW-CLASSIFICATION-V1 (example).
Source revisions: CASE-102 revision 23; label revision 11.

Verified in scoped tests:
- Client label cannot downgrade source classification.
- RLS with scoped application role denies tenant B.
- Case summary projection omits identity document content.
- Current label event is applied to selected search index.

Pending / limited visibility:
- Historical BI exports and model feature snapshots.
- Old attachment versions and immutable backup copies.
- Processor deletion/reclassification acknowledgment.
- Full restore regression and stale-event replay validation.
- All other cross-tenant consumers not yet tested.

Conclusion: CLASSIFICATION_CONTROL_RECONCILING.
No basis to claim ALL_COPIES_PROTECTED_OR_DELETED.
```

Đây là **tình huống và kết quả giả lập**, không phải bằng chứng hệ thống production đã được audit.

## 54. Câu hỏi tự kiểm tra

1. Row classification và RLS có phải cùng một cơ chế không?
2. Một row INTERNAL ở tenant A có được tenant B đọc không vì level thấp?
3. Actor có clearance RESTRICTED có được đọc mọi RESTRICTED rows mà không cần assignment/purpose?
4. Cần phân loại cả free text/JSON nested và derived fields trong một record không?
5. User tự gửi `classification=PUBLIC` có nên được tin ngay không?
6. Row không có label có nên mặc định public không?
7. RLS theo tenant có thể làm lớp defense in depth cho API không?
8. PostgreSQL role có `BYPASSRLS` có thể vượt RLS policies không?
9. Connection pool giữ tenant context ở session có thể gây rò giữa requests không?
10. `WITH CHECK` tự ngăn mọi classification downgrade khi user có quyền sửa label không?
11. DTO summary có nên tránh load raw restricted fields khi không cần không?
12. Một `JOIN` có thể làm output nhạy cảm hơn các bảng riêng lẻ không?
13. Bảng aggregate nhóm có một người có thể tiết lộ thuộc tính riêng tư không?
14. Mask email có tự làm một row anonymous không?
15. Nâng nhãn source có cần xem cache/search/BI/export đã tồn tại không?
16. Row classification level có tự định nghĩa business retention không?
17. Source revision/tombstone giúp chống stale CDC replay không?
18. Xóa primary row có đồng nghĩa backup/processor copies đã xóa không?
19. Restore có cần tái áp nhãn và deletion ledger hiện hành trước serving không?
20. Khi verifier thiếu quyền xem target, có nên báo VERIFIED không?
21. Audit metadata vẫn có thể liên kết tới người và cần retention không?
22. SQL policy viết đúng có bảo đảm mọi app/service/admin path đều an toàn không?
23. Không có kết quả canary ở một sink có bảo đảm mọi đường data đều không rò không?
24. Row/field authorization, purpose và tenant isolation có cần kết hợp không?
25. Có thể kết luận đã đạt QA chuyên môn chỉ vì Markdown ghi đủ nội dung không?

**Đáp án:** Câu 1–3, 5, 6, 10, 14, 16, 18, 20, 22, 23 và 25 là **không**. Các câu 4, 7–9, 11–13, 15, 17, 19, 21 và 24 là **có**. Điểm chính là xem **classification là metadata được quản lý**, còn quyền là kết quả của **nhiều điều kiện và enforcement paths**, với bằng chứng theo từng bản/target.

## Ghi nhớ

**Row classification là phân loại ở mức bản ghi, không phải Row-Level Security.** Nhãn giúp mô tả mức nhạy cảm, compartments, nguồn, purpose và các ràng buộc của một record cụ thể; **RLS, IAM, application authorization, field projection, masking, export policies và lifecycle controls** mới quyết định và thực thi những thao tác được phép. Một bảng có thể chứa records `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` và `REVIEW_REQUIRED`, nhưng **tenant, assignment, purpose, action, field scope, hold/retention và classification version** vẫn phải được kiểm. Gán nhãn từ **nguồn có thẩm quyền**, không tin client; dùng source/classification revisions, quarantine và optimistic concurrency để tránh label stale hoặc downgrade trái phép. Với PostgreSQL, kiểm DB roles, `BYPASSRLS`/owner, connection pooling, views/functions và transaction-local context; **đừng coi policy đúng về SQL là bảo vệ toàn pipeline**. Khi JOIN, aggregate, OCR, BI, feature store, RAG hoặc export tạo dữ liệu mới, hãy đánh giá **classification/lineage/quyền/retention của bản dẫn xuất**. Khi reclassify, revoke, expire hoặc delete, đối soát **caches, indexes, processors, versions, backups và restore gate**; ghi `VERIFIED/PENDING/UNKNOWN` đúng phạm vi, không tự tuyên bố mọi bản đã được xử lý. Mục tiêu cuối cùng là **phục vụ đúng bản ghi và đúng trường cho đúng người, đúng mục đích, đúng thời hạn, với mức bảo vệ tương ứng và bằng chứng có thể kiểm chứng**.
