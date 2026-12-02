# Một label cho mọi dữ liệu: anti-pattern phân loại đồng loạt và cách khắc phục

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích vì sao **gắn một label cho tất cả dữ liệu** là anti-pattern khi các tài sản, trường, bản ghi và luồng xử lý có mức độ nhạy cảm, purpose và nghĩa vụ khác nhau.
2. Phân biệt **under-classification**, **over-classification**, **mất độ hạt phân loại**, **label mặc định không được review** và trường hợp sử dụng **nhãn bao trùm có chủ đích** vẫn hợp lệ.
3. Hiểu label dữ liệu khác **loại dữ liệu**, **mục đích xử lý**, **lawful condition**, **quyền truy cập**, **recipient**, **retention**, **quality/confidence** và **trạng thái phê duyệt**.
4. Thiết kế taxonomy và data catalog cho **asset, table, column/field path, record, unstructured span, derived output và copy** với owner, phiên bản, provenance, approval và xử lý UNKNOWN.
5. Chọn rule phân loại cho mixed-sensitivity assets, nested JSON, event payloads, multi-tenant records, logs, staging, backups, SaaS, analytics và AI/RAG mà không làm mất bối cảnh.
6. Tách **effective protection của container** khỏi **labels của field/record** và thực thi fieldset/purpose/recipient-specific projection.
7. Xác định dấu hiệu under/over-classification qua DLP, masking, least privilege, retention, deletion, data sharing và business functionality.
8. Di chuyển từ blanket label sang cấu trúc có độ hạt phù hợp theo từng bước, kiểm soát rủi ro khi chưa đủ owner/metadata, và ngăn policy drift.
9. Thiết kế các ví dụ **SQL, YAML, Java/Spring Boot-style pseudocode, JUnit-style assertions, Mermaid và Gherkin** phục vụ kỹ sư và data governance.
10. Đánh giá kết quả bằng **negative/positive tests, independent ground truth, coverage denominator, detector precision/recall, policy action, actual egress và lifecycle evidence** thay vì chỉ đếm số nhãn.

> **Nguyên tắc:** Một nhãn chung có thể là **mức bảo vệ tối thiểu của một container**, nhưng không được coi là thông tin duy nhất quyết định toàn bộ cách thu thập, đọc, chia sẻ, masking, retention hoặc xóa từng trường dữ liệu. Nhãn đúng phải gắn **đúng đối tượng, đúng thời điểm, đúng nguồn quyết định và đúng phạm vi sử dụng**.

Bài thuộc chương **Anti-pattern** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Phạm vi module gồm chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ tới masking, hạn chế thu thập, retention, xóa và bảo vệ log/bản sao/dữ liệu thử nghiệm trong suốt vòng đời.

**Giới hạn:** Taxonomy, các ngưỡng và mô hình policy trong bài là ví dụ đào tạo, không phải tiêu chuẩn pháp lý thống nhất. Nghĩa vụ về personal data, retention, notice, consent, legal holds và transfers phụ thuộc quy định, hợp đồng, data owner và activity cụ thể. Không thử rule trên dữ liệu khách hàng thật ngoài quyền; các sample đều là synthetic hoặc conceptual.

## 1. Anti-pattern “một label cho mọi dữ liệu” là gì?

Anti-pattern này xảy ra khi hệ thống **gắn hoặc suy một nhãn dữ liệu duy nhất lên tất cả assets, trường, bản ghi hoặc bản sao**, rồi dùng nhãn đó như kết luận đầy đủ về rủi ro và quyền xử lý, bất kể nội dung, ngữ cảnh và mục đích khác nhau.

Ví dụ: toàn bộ dữ liệu trong database Commerce được gắn INTERNAL, gồm public product names, customer contact, payment tokens và restricted fraud investigations. Nếu rule external egress xem INTERNAL là chia sẻ được với approved partner theo kiểu blanket, có thể vô tình đưa fraud notes cùng order-status message.

### 1.1. Một label cho cả tổ chức

Một công ty quyết định “mọi file đều CONFIDENTIAL”. Cách này có thể là **baseline bảo vệ tạm** nhưng không giúp nhận diện dữ liệu cần biện pháp mạnh hơn, cũng khiến tài liệu public khó phát hành đúng.

### 1.2. Một label cho cả database

Schema/instance chứa nhiều classes, nhưng cloud tag hoặc database tag chỉ có một giá trị DATA_CLASS=INTERNAL. Application policies lấy tag đó thay vì kiểm field-level classification.

### 1.3. Một label cho cả JSON/event

Một message OrderUpdated có status, orderRef, shippingAddress và secret-like internal token nhưng schema chỉ có eventClass=LOW. Consumer nhận toàn body vì tin rằng mọi field như nhau.

### 1.4. Một label cho mọi bản sao

Một nguồn đã được mask/tokenize cho analytics, nhưng report, raw staging, backup và DLQ đều kế thừa cùng nhãn. Kết quả có thể **under-protect raw copies** hoặc **over-restrict reviewed aggregates**.

### 1.5. Một label cho mọi purpose

Tất cả customer data được gắn RESTRICTED và từ đó hệ thống cho rằng chỉ cần có quyền xem RESTRICTED thì được dùng cho support, marketing, training, export. Đây là sai lầm nghiêm trọng: sensitivity label không thay thế purpose limitation.

### 1.6. Cần phân biệt trường hợp hợp lệ

Nếu một file đơn lẻ thật sự chỉ chứa loại dữ liệu đồng nhất và mọi use đều cùng restrictions, một document-level label có thể đủ cho **lớp bảo vệ của tài sản đó**. Anti-pattern nằm ở việc **áp dụng nhãn chung bất chấp khác biệt quan trọng** hoặc coi label đó là chính sách hoàn chỉnh.

## 2. Ba hình thái và hai hệ quả chính

### 2.1. Gắn thấp đồng loạt

Tất cả tài sản = PUBLIC/INTERNAL vì muốn dễ share. Hệ quả là bỏ sót personal/secret/highly restricted fields, tạo nguy cơ disclosure.

### 2.2. Gắn cao đồng loạt

Tất cả = RESTRICTED để “an toàn tuyệt đối”. Hệ quả là over-masking, deny-all, search/analytics vô dụng, khó public đúng tài liệu và alert fatigue. Trường hợp này cũng có thể che việc **không review các loại dữ liệu cần obligations khác nhau**.

### 2.3. Gắn nhãn từ môi trường

Production = CONFIDENTIAL; Test = PUBLIC. Một production clone trong staging vẫn có raw personal data. Environment không phải proof của data sensitivity.

### 2.4. Under-classification

Một field thực sự cần protection được gắn nhãn thấp hơn policy đã phê duyệt: customerTaxId được đánh INTERNAL dù phải RESTRICTED. Chức năng chặn egress, masking hoặc access có thể không kích hoạt.

### 2.5. Over-classification

Một approved public manual bị gắn RESTRICTED cùng raw dataset, dẫn tới không thể publish; hoặc orderRef không phải government identifier bị chặn bởi detector. Cần review chính xác semantics, không tự downgrade những yếu tố linkability khác.

### 2.6. Mất độ hạt tạo cả hai lỗi

Một bảng Orders có các trường thuộc nhiều classes. Bất kể chọn nhãn thấp hay cao cho cả bảng, khả năng cấp **quyền vừa đủ trên từng use case** đều giảm. Một container-level maximum label có thể đúng cho storage control, nhưng không đủ cho field projection.

## 3. Vì sao anti-pattern hình thành?

### 3.1. Tốc độ triển khai

Engineers thêm DATA_CLASS=INTERNAL vào mọi bảng để đạt checklist và không phải làm inventory/field review.

### 3.2. Taxonomy khó dùng

Chính sách có 20 nhãn nhưng không định nghĩa rõ; owners chọn một nhãn “an toàn” cho mọi thứ vì không biết phân biệt.

### 3.3. Catalog/tool chỉ hỗ trợ một nhãn

Một metadata system cho phép một tag per dataset. Team vô tình xem giới hạn UI là giới hạn của privacy policy.

### 3.4. Migration và legacy data

Nguồn cũ không có field dictionary/owner; team migrate nguyên schema và chọn RESTRICTED_GLOBAL cho toàn target để bỏ qua bước review. Raw data tiếp tục lan sang views/exports.

### 3.5. Nhầm sensitivity và role

“SUPPORT được đọc CONFIDENTIAL” trở thành lý do cho phép support đọc toàn bộ CONFIDENTIAL, không xét tenant, case assignment, field, purpose.

### 3.6. Tránh trách nhiệm phê duyệt

Không ai muốn chịu quyết định phân loại; chọn một default chung rồi coi như privacy officer/security đã approval. Thiếu owner và evidence mới là root cause.

### 3.7. Thiếu automated drift detection

Field mới xuất hiện trong JSON, CDC hoặc OCR text nhưng không có schema review; mọi dữ liệu tự kế thừa parent label mà không ai phát hiện.

### 3.8. Sợ false negatives

Sau một incident, team đánh dấu EVERYTHING_RESTRICTED rồi vô hiệu hóa business workflows. Ngắn hạn containment có thể cần, nhưng trạng thái tạm này cần owner, due date và refinement.

## 4. Phân biệt data classification với những chiều khác

Một hệ thống an toàn không nên ép mọi câu hỏi vào một enum DATA_LABEL.

| Chiều | Câu hỏi | Ví dụ |
|---|---|---|
| Semantic data type | Dữ liệu là gì? | Order ID, email, health note, credential |
| Sensitivity class | Tác động nếu lộ hoặc dùng sai? | INTERNAL, RESTRICTED |
| Personal-data category | Có gắn với subject/loại đặc biệt? | Contact, identity, profile |
| Processing purpose | Vì sao dùng? | Fulfillment, support, analytics |
| Recipient/audience | Ai được nhận? | Assigned agent, shipping partner |
| Operation | Hành động nào? | READ, EXPORT, DELETE, RESTORE |
| Granularity | Scope bảo vệ ở đâu? | Dataset, field, record, document span |
| Provenance | Có nguồn/chuyển đổi gì? | Raw prod, generated synthetic |
| Confidence/review | Ai xác minh nhãn? | Candidate, approved, disputed |
| Time and lifecycle | Có hiệu lực đến bao giờ? | Retention anchor, legal hold |
| Environment/location | Chứa ở đâu? | Production, test, SaaS, backup |
| Effective controls | Bảo vệ thế nào? | Mask, tokenize, isolate, restrict |

### 4.1. Label chỉ là một thành phần input

Một policy có thể có condition: data class RESTRICTED + recipient external + purpose unapproved ⇒ deny transfer. Nhưng cùng class RESTRICTED được xử lý trong approved support case có thể được đọc ở **safe minimal projection**.

### 4.2. Một field có thể mang nhiều attributes

contactEmail có thể thuộc semantic type EMAIL, data class RESTRICTED_PERSONAL, purpose SUPPORT, retention policy SUPPORT_CASE, processor role CONTROLLER_SCOPE và region requirement. Không phải mọi attribute đều là một label.

### 4.3. “Multi-label” cần định nghĩa rõ

Nhiều semantic tags không đồng nghĩa nhiều cấp sensitivity mâu thuẫn. Có thể duy trì **một effective sensitivity level** tại container cùng **nhiều typed attributes** ở field/copy/processing context.

### 4.4. Label không tự tạo lawful authorization

Một source gắn PUBLIC bởi client không cho phép publish nếu data owner/legal review chưa approved. Ngược lại label HIGHLY_RESTRICTED không quyết định tự động thời gian giữ bao lâu.

### 4.5. Nhãn có thời gian hiệu lực

Một field hôm nay là unlinked random reference có thể ngày mai được join với identity table. Classification và purpose cần review lại; old labels không bất biến.

### 4.6. Không suy quyền từ nhãn của actor

“Role=ANALYST” và “label=INTERNAL” không đủ. Resource owner, tenant, purpose, recipient, dataset contract và permissions ở PEP vẫn cần.

## 5. Ví dụ nền tảng Order Platform: một bảng nhiều loại dữ liệu

~~~text
orders
  orderRef              opaque order reference
  tenantRef             tenant boundary
  status                status enum
  placedAt              timestamp
  shippingAddress       address associated with a person
  contactEmail          personal contact
  paymentProviderToken  payment-related secret/reference
  fraudReason           restricted internal investigation text
  marketingConsent      processing eligibility state
~~~

### 5.1. Sai lầm: bảng gắn INTERNAL duy nhất

Nếu serializer/DLP dùng table label, có thể cho phép external notification mang address/fraud notes dù mục đích chỉ order-status.

### 5.2. Sai lầm: bảng gắn RESTRICTED duy nhất rồi mask toàn bộ

Customer không nhìn được orderRef/status, support không tra cứu được đơn, BI không tạo KPI dù có aggregate approved. Dữ liệu được che nhưng business functionality hỏng.

### 5.3. Một cách mô tả tốt hơn

| Field | Semantic category | Illustrative sensitivity | Use for status notice |
|---|---|---|---|
| orderRef | Linkable business reference | INTERNAL/CONTEXT_REVIEW | Yes, scoped |
| tenantRef | Tenant key | INTERNAL | Validate, not necessarily export |
| status | Business status | INTERNAL | Yes |
| placedAt | Timestamp linked to order | Context-dependent | Only if necessary |
| shippingAddress | Personal location/contact | RESTRICTED_PERSONAL | No by default |
| contactEmail | Contact info | RESTRICTED_PERSONAL | Approved channel reference preferred |
| paymentProviderToken | Payment secret/reference | HIGHLY_RESTRICTED | No |
| fraudReason | Investigation data | HIGHLY_RESTRICTED | No |
| marketingConsent | Preference/eligibility | RESTRICTED_PERSONAL | Evaluate if relevant, not export raw |

Đây là taxonomy minh họa: orderRef có thể linkable/sensitive theo business context; không kết luận PUBLIC chỉ vì định danh không phải giấy tờ nhà nước.

### 5.4. Container-level label vẫn hữu ích

DB tablespace/backup của Orders có thể cần HIGHLY_RESTRICTED effective protection vì chứa fraud/payment fields. Nhưng một approved status-only view có thể xuất minimal projection có policy riêng sau kiểm chứng.

### 5.5. Copy có data classes khác

Raw orders snapshot, support-facing view và aggregate revenue report là ba representations khác nhau. Không tự gắn cùng một label xuống mọi output hoặc auto downgrade theo tên view.

### 5.6. Metadata phải phản ánh actual bytes

Bảng “chỉ có status” nhưng một JSONB metadata column chứa full CustomerEntity vẫn có restricted bytes. Field-level scan/contract phải biết nested content, không chỉ top-level schema.

## 6. Hậu quả trong data minimization

### 6.1. Không phân biệt field cần và không cần

Nếu toàn bảng được gắn INTERNAL, API dễ copy full entity vì không có field necessity matrix. Nếu tất cả RESTRICTED, team có thể deny rồi workaround bằng file thủ công.

### 6.2. Collection stage

Một form đăng ký cần email hoặc verified channel; nếu schema toàn bộ CUSTOMER_CONFIDENTIAL, developer có thể thêm birthdate/idNumber “sẵn cho tương lai”. Classification level không đánh giá **necessary**.

### 6.3. Storage stage

Một data lake copy cả raw source với tag INTERNAL, thay vì chỉ approved attributes. Storage rẻ làm phát sinh retention, sharing và breach blast radius.

### 6.4. Processing stage

Analytics muốn daily counts nhưng truy cập full raw customer dataset vì cùng nhãn. Data minimization yêu cầu compute tại nguồn hoặc aggregate/projection đã duyệt.

### 6.5. Sharing stage

Delivery partner chỉ cần approved stop/status fields; một label chung không tạo được recipient-specific fieldset và có thể gửi thừa profile hoặc notes.

### 6.6. Lifecycle stage

Một retention TTL chung cho entire table có thể xóa record cần giữ hoặc giữ contact data quá lâu. Purpose and field/copy-specific schedules không nên được suy từ label đơn.

### 6.7. Cách sửa thực tế

Tạo **purpose-to-field necessity matrix**, data catalog có semantic types, source-side projections và tests cho both legitimate output/sensitive omission. Không phải chỉ đổi label PUBLIC → RESTRICTED.

## 7. Hậu quả trong least-privilege access control

### 7.1. Label-only authorization là thiếu thông tin

~~~text
if user.canRead("CONFIDENTIAL"):
    return entireCustomerEntity
~~~

Đoạn trên là anti-pattern: không kiểm tenant/record ownership, case assignment, action-specific grants, purpose, expiration và fieldset.

### 7.2. Quyền cần nhiều chiều

~~~text
Decision inputs:
  verified principal/workload identity
  tenant and resource relationship
  requested action (READ_STATUS, EXPORT, SHARE, RESTORE)
  authorized purpose and current context
  approved fields/row scope
  source classification and copy type
  recipient and environment restrictions
  current grant, revocation and exception state
~~~

### 7.3. Cùng bảng, views khác nhau

Customer owner đọc own order status, assigned support đọc safe ticket excerpt, fraud reviewer đọc case-specific restricted reasons, analyst đọc aggregate. Không cần hạ nhãn của raw storage để cấp scoped projection.

### 7.4. BOLA/IDOR vẫn xảy ra khi label đúng

Một order của tenant B và tenant A có thể cùng INTERNAL; nếu GET /orders/{id} chỉ kiểm label, A đọc B. Record ownership/tenant boundary độc lập với sensitivity class.

### 7.5. Broad group labels làm privilege creep

Role SUPPORT_READ_CONFIDENTIAL có thể dần nhận quyền tới nhiều datasets không liên quan khi mỗi asset mới được gắn CONFIDENTIAL. Access reviews phải thấy actual effective resources/actions.

### 7.6. Restore/admin khác read

Backup operator cần RESTORE vào enclave không tự có quyền DOWNLOAD snapshot hoặc EXPORT raw personal data. Label không thay access action model.

## 8. Hậu quả trong masking và redaction

### 8.1. Over-masking

Nếu mọi field trong RESTRICTED asset bị thay bằng ****, orderRef/status không thể dùng trong support UI và reconciliation. Việc “mask tất cả” không đồng nghĩa least exposure đúng vì tạo workarounds.

### 8.2. Under-masking

Nếu một asset chỉ có INTERNAL label và redactor bỏ qua mọi field, contactEmail, auth token hoặc free-text restricted note có thể vào API response/log.

### 8.3. Field-aware projection

~~~json
{
  "orderReference": "DEMO_ORDER_1001",
  "status": "SHIPPED"
}
~~~

Đây là example DTO cho approved customer status view. Raw table vẫn có contact/secret fields nhưng **không được serialize** vào output.

### 8.4. Free-text fields là điểm khó

support.notes có thể chứa address, health-like information, passwords hoặc không có gì nhạy cảm tùy record. Một nhãn duy nhất cho NOTES không đủ; cần contextual scanning, human review, per-view field omission/redaction và safe failure mode.

### 8.5. Structured tags hỗ trợ nhưng không thay kiểm bytes

Một field được gắn safeStatus=true trong DTO nhưng custom serializer/debug mapper thêm extraProperties vẫn có thể leak. Test actual serialized payload và error/header/log paths.

### 8.6. Masking không tạo anonymity

Partial email, masked card suffix hoặc stable token có thể linkable. Data class và purpose/recipient restrictions vẫn còn khi re-identification risk chưa được đánh giá.

## 9. Hậu quả trong DLP và monitoring

### 9.1. FPR và FNR cùng tăng theo cách khác nhau

Một DLP rule “block any RESTRICTED asset” gây false positive policy action với approved public excerpt. Một rule “allow any INTERNAL asset” gây false negative violation khi dataset chứa hidden personal fields.

### 9.2. Detector, approved label và action tách nhau

~~~mermaid
flowchart LR
    S["Source field and runtime content"] --> D["Detector/classification candidate"]
    D --> O["Reviewed data class + field semantics"]
    O --> P["Purpose, recipient and action policy"]
    P --> E["Actual allow, mask, block or review"]
    E --> V["Observed test sinks and safe findings"]
~~~

### 9.3. Một pattern match không tự xác định data class

Một mã kho 12 số có thể match government-ID regex; một note tự do không match lại chứa PII hiếm. Tạo independent oracle và hard negatives/positives.

### 9.4. False positive không nên chữa bằng global allowlist

Nếu customerRef bị nhận nhầm sensitive ID, suppress đúng rule/field/source/version khi được review, không ignore tất cả 12-digit values trong toàn nền tảng.

### 9.5. False negative do blanket label

Thử thêm fake sensitive marker vào newly added JSON field trong INTERNAL event; nếu DLP vẫn cho external transfer, label policy thiếu coverage.

### 9.6. Alert noise không chứng minh controls an toàn

100 alerts giống nhau cho một incident có thể là duplicate, không phải 99 false positives. Scanner không chạy nên 0 alerts là health failure, không phải privacy PASS.

## 10. Hậu quả với retention, deletion và legal hold

### 10.1. Classification label không phải retention rule

Một account profile, invoice record, login security log và backup snapshot có thể cùng RESTRICTED nhưng retention anchors/requirements khác. Gắn một TTL cho mọi data loại đó có thể vi phạm policy.

### 10.2. Delete all theo nhãn có nguy cơ

Nếu DELETE_ALL_RESTRICTED chạy khi user rút optional marketing permission, hệ thống có thể xóa invoices hoặc security records còn nghĩa vụ giữ. Ngược lại, giữ toàn bộ RESTRICTED vì một legal hold gây over-retention.

### 10.3. Legal hold có scope

Một hold cho ticket A1 không hợp thức hóa giữ mọi tickets/copies vô hạn. Dùng record/case/owner/time-bound preservation policy và audit.

### 10.4. Bản sao có disposition khác

Raw event trong DLQ, approved aggregate, backup tape, test clone và customer profile có retention/cleanup capacities riêng; không kế thừa một global label để tuyên bố “đã xóa”.

### 10.5. Delete cần graph

~~~mermaid
flowchart TD
    P["Processing purpose / deletion decision"] --> R["Primary record"]
    R --> C["Cache/search"]
    R --> Q["Queues/CDC/DLQ"]
    R --> W["Warehouse and derived output"]
    R --> B["Snapshots/backups"]
    R --> V["Vendor exports/copies"]
    C --> E["Per-target observed outcomes"]
    Q --> E
    W --> E
    B --> E
    V --> E
~~~

### 10.6. Restore sau deletion

Snapshot có old labels hoặc đã xóa record ở primary. Khi restore phải áp current restrictions, deletion ledger và IAM trước serving; một label chung không giải quyết sự hồi sinh dữ liệu.

## 11. Độ hạt đúng: asset, field, record, span và representation

### 11.1. Không có một độ hạt tối ưu cho mọi hệ thống

Classification ở mức file có thể phù hợp tài liệu độc lập đồng nhất, nhưng một database table hàng triệu rows với schema hỗn hợp cần ít nhất field semantics; records hoặc spans có thể mang mức nhạy cảm khác nhau.

### 11.2. Các lớp độ hạt

| Layer | Đối tượng | Phù hợp khi | Giới hạn |
|---|---|---|---|
| System | Database/account | Baseline storage/IAM | Quá thô cho business projection |
| Dataset/table | Logical data asset | Thống nhất use/risk hoặc container max | Không thấy mixed fields |
| Column/field | Known structured schema | Email, token, status khác nhau | Không thấy varying free text |
| Record/row | Case-specific sensitivity/tenant | Fraud flag, restricted case, ownership | Tốn metadata/complexity |
| Nested path | JSON, GraphQL, Protobuf | Dynamic/nested sensitive fields | Schema drift/unknown keys |
| Text span/attachment segment | Free text/multimodal | Contextual redaction | Detector uncertainty |
| Derived output | View/report/aggregate/embedding | Transformed representation | Re-identification/copy lineage |
| Copy/recipient | Export, log, backup, SaaS | Exposure và operational scope khác | Không thay semantic label |
| Processing event | Purpose and action at time T | Dynamic consent/grant/retention | Không là data type |

### 11.3. Độ hạt tối thiểu cần thiết

Chọn granular đủ để phân biệt **các chính sách, quyền và rủi ro có tác động vật chất**, không nhất thiết gắn nhãn mỗi byte. Ví dụ tất cả 1.000 columns có cùng nghĩa vụ thì grouped fieldset có thể hợp lý nếu được review.

### 11.4. Container label là mức xử lý bảo vệ tổng

Nếu dataset chứa paymentToken HIGHLY_RESTRICTED, storage snapshot có thể cần higher effective protection. Nhưng status-only projection không tự mang mọi field cấm; nó có label/use contract riêng sau đánh giá.

### 11.5. Mixed sensitivity trong một row

Một order có RESTRICTED address và INTERNAL status, các trường vẫn cần bảo vệ khác nhau; row-level label chỉ là bổ sung, không thay field classification.

### 11.6. Sự thay đổi theo ngữ cảnh

Một identifier có thể nhận linkability tăng khi join với profile hoặc đưa sang recipient khác. Độ hạt cần kèm provenance và purpose, không chỉ tĩnh theo path.

## 12. Data taxonomy: thiết kế nhãn có ngữ nghĩa và owner

### 12.1. Phải mô tả label, không chỉ tên

Một taxonomy minh họa:

| Label | Ý nghĩa | Default protective stance |
|---|---|---|
| PUBLIC_APPROVED | Được phát hành theo scope đã duyệt | Publication contract applies |
| INTERNAL | Nội bộ, không tự public | Authenticated/need-to-know |
| CONFIDENTIAL | Thông tin business hoặc cá nhân nhạy cảm hơn | Restricted access/sharing |
| RESTRICTED_PERSONAL | Personal information theo approved policy | Field/purpose/subject controls |
| HIGHLY_RESTRICTED | Tác động cao, secrets hoặc protected categories | Strong access and review |
| UNKNOWN | Chưa đủ approved evidence | Restrict/review |
| DISPUTED | Có conflicting label evidence | Hold unsafe external use |
| EXCEPTION_SCOPED | Miễn một rule cụ thể theo approval | Scope/expiry; not public |

**Không xem bảng này là taxonomy pháp lý bắt buộc**; nhãn thực tế tùy chương trình và có thể không xếp thành một trật tự tuyến tính.

### 12.2. Không ép mọi nhãn thành một con số

Health data, active credentials và commercially confidential pricing có control obligations khác, dù cùng high sensitivity. Một rank chỉ phù hợp cho baseline protection ordering **được thiết kế có chủ đích**, còn policy obligations cần typed data categories.

### 12.3. Typed semantic categories

~~~text
dataCategory:
  ORDER_REFERENCE
  PERSON_CONTACT
  PHYSICAL_LOCATION_LINKED_TO_SUBJECT
  PAYMENT_PROVIDER_TOKEN
  AUTHENTICATION_SECRET
  FRAUD_CASE_NOTE
  PRODUCT_PUBLIC_DESCRIPTION
  SECURITY_AUDIT_EVENT
~~~

Một asset có thể chứa nhiều categories cùng lúc. Không biến semantic category thành một global sensitivity enum duy nhất.

### 12.4. Mapping label → controls cần version

Khi policy đổi yêu cầu masking hoặc retention, updated mapping phải có version/effective time; không retroactively áp nhầm old approval cho new data use.

### 12.5. Một nhãn cần nguồn quyết định

Field/path label nên có approved owner, semantic rationale, policyRef, effective time và evidence. “Model predicted RESTRICTED” là candidate, không tự là authoritative data owner approval.

### 12.6. Taxonomy quá phức tạp cũng là anti-pattern

Nếu có quá nhiều labels chồng lấn và không phân biệt nghĩa vụ, teams sẽ chọn default. Ưu tiên số nhãn vừa đủ cho material control differences, typed attributes rõ và review pathway.

## 13. Classification state và confidence không phải sensitivity

### 13.1. Bốn lớp trạng thái khác nhau

- **Candidate label:** rule/model/schema detector đề nghị.
- **Approved label:** owner/policy authority xác nhận.
- **Effective control:** gateway/DB/service đang thực sự bảo vệ.
- **Evidence state:** verified, observed, self-attested, unknown.

Một trường có candidate PUBLIC không thể dùng làm lý do external export nếu chưa approved.

### 13.2. Confidence score khác approval

Model score 0.97 là output mô hình, không đồng nghĩa 97% chứng minh data là public, và không làm thay lawful review. Ground truth độc lập cần được dùng khi đánh giá rules.

### 13.3. UNKNOWN không bằng LOW

Unknown là thiếu thông tin. Đặt default safe interim xử lý trong approved policy, ví dụ restrict external sharing và route owner review. Không tự classify thành HIGHLY_RESTRICTED vĩnh viễn nếu không có evidence.

### 13.4. DISPUTED có nghĩa gì?

Một field được data owner đánh INTERNAL nhưng DLP thấy regulated ID; hoặc taxonomy cũ và mới xung đột. Cần adjudication và giữ safe controls trong lúc review, không chọn nhãn thấp nhất để thông qua release.

### 13.5. Label inheritance cần provenance

Nếu output kế thừa RESTRICTED từ raw source, ghi inheritedFrom và transformVersion. Sau một transform được duyệt, reviewer có thể xác nhận output class khác; không được auto downgrade chỉ bởi transformName=HASH.

### 13.6. Đừng kết luận bằng ô màu

Dashboard có 100% green labels nhưng connector lỗi có thể chỉ thấy 60% source. Label coverage và sensor health là các metrics khác nhau.

## 14. Container inheritance: dùng max-protection đúng cách

### 14.1. Bảo vệ storage container theo dữ liệu rủi ro cao nhất

Một file export chứa cả public product info và payment secret nên **môi trường lưu, ACL và vận chuyển** đủ bảo vệ secret. Không phải vì public field mà file được phép public.

### 14.2. Nhưng không bắt buộc mọi field có cùng nghĩa vụ

Có thể tách raw mixed file thành protected storage và các **purpose-specific, reviewed projections**. Ngay sau transform, policy mới của output cần được xác định theo actual content/recipient.

### 14.3. Khi thứ tự mức sensitivity không đầy đủ

Các categories có obligations không so sánh bằng một rank. Thay vì MAX(label) đơn giản, tính **hợp các nghĩa vụ bảo vệ** theo taxonomy và container policy, ví dụ both confidentiality and credential-handling restrictions.

### 14.4. Một công thức khái niệm

~~~text
containerProtection =
    union(requiredProtectiveControls(field_i, context))
    + controlsForMetadataAndCopies

authorizedProjection =
    select approved fields
    constrained by principal, tenant, purpose, recipient, time

projectionClass =
    reviewedClass(actualOutput, sourceLineage, transform, destination)
~~~

### 14.5. Khác biệt between aggregation và raw copy

Dataset raw có mixed fields; reviewed aggregate có thể có lower disclosure risk, nhưng single-subject cohort hoặc differencing vẫn lộ information. Không cho classifier tự gắn PUBLIC chỉ vì functionName=AGGREGATE.

### 14.6. Không có automatic exemption theo location

Backup/raw staging ở encrypted cloud vẫn có high sensitivity. Test không có production credentials không chứng minh data là synthetic.

## 15. Nested JSON, schema-less stores và dynamic fields

### 15.1. Tên table/document collection không nói hết nội dung

Một collection customer_events gồm:
- V1: orderRef, status.
- V2: thêm shippingAddress.
- V3: thêm metadata.debugContext chứa contactEmail.
- V4: arbitrary attributes từ upstream third-party.

Nếu cả collection có label INTERNAL, rule theo level 0 bỏ qua trường mới.

### 15.2. Field paths và wildcards

~~~text
events.orderRef                     -> INTERNAL_LINKABLE
events.status                       -> INTERNAL
events.shippingAddress.*            -> RESTRICTED_PERSONAL
events.metadata.debugContext        -> RESTRICTED_UNTIL_REVIEW
events.metadata.extra.*             -> UNKNOWN_RESTRICT
events.auth.*                       -> HIGHLY_RESTRICTED_OR_FORBIDDEN
~~~

Wildcards phải được review và không tự gắn nhãn thấp cho unknown content.

### 15.3. No free-form “catch all” external serialization

Developer tạo DTO status nhưng dùng additionalProperties để copy mọi keys mới từ source sang target. Dù known fields đúng label, dữ liệu mới có thể lọt. Target nên default reject/quarantine unknown field.

### 15.4. Content detection chỉ là một lớp

PII detector có thể bỏ sót hidden data hoặc báo nhầm orderRef. Cần data contracts/schema review và synthetic positives/negatives cùng actual serialized bytes.

### 15.5. JSON arrays có mixed records

Một array tickets có mỗi case sensitivity/tenant khác. Không serialize cả list vì root label INTERNAL; áp filtering từng element/record và fieldset.

### 15.6. Schema evolution review trigger

Nếu upstream thêm nested field, kiểm label, purpose, authorized recipients và runtime mapping. Old signed fieldset chưa tự bao gồm key mới.

## 16. Free text, attachments và unstructured data

### 16.1. Một label chung cho “notes” không đủ ngữ cảnh

Support notes có thể chứa thông tin public product, customer addresses, personal/health-like data, credentials hoặc complaint detail. Một nhãn INTERNAL cho mọi notes có thể under-protect; RESTRICTED cho mọi bytes có thể overblock legitimate safe excerpts.

### 16.2. Vai trò của content scanning

Scanner giúp tìm entity/secret candidates trong text/image/PDF/OCR, nhưng không tự chứng minh lawfulness hay owner semantics. Ground truth có context, sample provenance và reviewer.

### 16.3. Redaction theo span và purpose

Một assigned support case có thể cần summary an toàn, không cần raw attachment. Implement source-side detection+redaction/projection, human review khi high risk, test literal bytes và output utility.

### 16.4. Embedded file metadata

PDF filenames, EXIF/geolocation, comments, hidden spreadsheet sheets hoặc ZIP filenames có thể chứa personal data ngay khi visible text đã clean. Label asset/content/metadata riêng trong model.

### 16.5. Unknown content fail-safe

Một OCR parser lỗi hoặc archive unsupported không được tự gắn PUBLIC vì scanner trả 0 hits. Mark UNSCANNED/UNKNOWN and restrict external egress theo policy.

### 16.6. Không sinh leakage từ review

Một DLP finding không cần full offending text trong Slack/CI. Lưu safe findingRef, ruleRef, span range và protected evidence reference dưới IAM/retention.

## 17. Multi-tenant, ownership và record-level sensitivity

### 17.1. Một nhãn chung không chứa tenant boundary

Order A và B đều INTERNAL nhưng không được đọc chéo. Sensitivity class không thay tenantRef, subjectRef hay resource ownership checks.

### 17.2. Row-level special states

Một ticket thường có safeSummary, nhưng case flagged legal hold hoặc fraud investigation có restricted materials. Có thể cần row-level policy flag/label bên cạnh field labels.

### 17.3. Không để row label do client tự đặt

Nếu request body có classification=PUBLIC, điều đó không thay approved owner/privacy decision. Use trusted server-side record state và authorized workflow.

### 17.4. Case assignment theo thời gian

Support user được quyền xem ticket A hôm nay nhưng assignment đổi ngày mai; global INTERNAL/RESTRICTED label không capture revocation. Authorization cần evaluate current case relationship.

### 17.5. Shared tables cần RLS/resource filtering

PostgreSQL RLS hoặc application checks có thể áp tenant; test bằng actual app roles và connection pool reuse. Superuser scan không phản ánh effective client access.

### 17.6. Rủi ro index/cache

Search index giữ documents từ nhiều tenants dù source DB được bảo vệ. Query filter phải được enforcement ở retrieval boundary, không chỉ prompt rule “đừng tiết lộ”.

## 18. Derived data: BI, pseudonyms, aggregates và AI/RAG

### 18.1. Transform không tự xóa nghĩa vụ

Stable pseudonymous IDs có thể link được với source; embedded vectors có thể tiết lộ information; summaries có thể trích raw personal note.

### 18.2. Inheritance theo lineage, sau đó review

~~~mermaid
flowchart LR
    R["Raw multi-class records"] --> T["Trusted transformation"]
    T --> A["Approved aggregate / pseudonymized output"]
    T --> X["Raw staging and error copies"]
    A --> V["Recipient-specific purpose policy"]
    X --> H["Inherited restricted handling"]
    V --> E["Test re-identification and allowed fields"]
~~~

### 18.3. Raw staging chưa bao giờ trở nên “safe” vì BI report

Một report cuối đã aggregate nhưng raw ETL landing/temporary files còn full customer rows. Gắn cùng “ANALYTICS_PUBLIC” label cho cả pipeline là dưới bảo vệ nghiêm trọng.

### 18.4. AI use needs purpose separation

Một inference request phục vụ assigned case không tự cho phép training, evaluation, logging hoặc model improvement với raw content. Data class không quyết định quyền bên nhận dùng lại.

### 18.5. Retrieval security

Một RAG index chứa restricted documents và approved public glossary. Không gắn một vectorStore=INTERNAL rồi trả mọi chunks cho user; enforce source document permissions, fieldset, tenant, purpose ở retrieval.

### 18.6. Differential disclosure

Aggregate của nhóm một người hoặc nhiều reports có thể suy ngược subject. Label output theo actual leakage risk và audience, không chỉ SQL GROUP BY.

## 19. Logs, traces, backups và test copies

### 19.1. ENV=TEST không tự cho phép PUBLIC

Một staging database restore từ production có raw personal data và old credentials. Nếu label=TEST_DATA được dùng làm allow public log/export, đó là under-classification.

### 19.2. Logs có per-field exemptions và secrets

App log success path chỉ ghi eventRef nhưng exception handler dump full request. Một label=INTERNAL cho toàn log service che rủi ro ở error path; cần safe logging schema và runtime scan.

### 19.3. Trace labels/metric dimensions

Một request tag customerEmail trong trace baggage hay metric label có thể chuyển sang vendor APM, ngay khi payload đã sanitized. Source field labels không tự propagate sang secondary telemetry.

### 19.4. Backup label cần mức container, nhưng restore cần current policy

Backup snapshot lưu đầy đủ mixed classes cần container-level protection; granular field tagging nội bộ có thể không truy xuất nếu immutable. Restore phải apply current data access, labels, legal holds, deletion/restriction state trước serving.

### 19.5. Test clones và synthetic copies

Synthetic fixture được generator chứng minh nguồn/identity không trùng production có thể có handling khác raw prod clone, nhưng environment tag không thay provenance review.

### 19.6. Retention cho từng copy

Một ERROR_LOG, RAW_DB_BACKUP, AGGREGATE_KPI và CI_ARTIFACT không nên có một TTL chung do cùng label. Retention schedule dựa purpose, source copy type, legal holds và backend support.

## 20. External sharing và third-party SaaS

### 20.1. Approval của dataset không là approval của mọi recipient

Một dataset PERSONAL_CONTACT có thể được xử lý bởi delivery service theo approved purpose; việc dùng cùng contact cho marketing vendor hoặc AI training là hoạt động khác. Không để rule “canHandleRestricted=true” mở mọi hành động.

### 20.2. Vendor feature và onward use

Một vendor có transactional messaging và optional analytics model. Data label RESTRICTED không tự chứng minh terms/feature cho training, logging hay subprocessors. Review per activity, feature, data categories và terms.

### 20.3. Khi external export cần minimal projection

~~~text
Source order record:
  orderRef, status, address, email, fraudNote, paymentToken

Approved delivery notification:
  orderRef, scoped stopRef, deliveryStatus

Forbidden:
  fraudNote, paymentToken, marketingProfile,
  unrelated customer attachments
~~~

### 20.4. Data classification in transit

Field labels có thể mất khi CSV/XML/external API transform. Recipient gateway cần approved contract và schema-based protection, không tin rằng source database table tag đi theo bytes.

### 20.5. DLP post-serialization

Chỉ kiểm source ORM entity type không đủ nếu HTTP header/query/file attachment chứa raw ID. Test actual egress/body/headers/metadata with synthetic markers.

### 20.6. Deletion and remote copies

Giảm label của external export không tự làm vendor xóa raw data. Offboarding cần copy inventory, contract/retention/backup evidence và limitations.

## 21. Nhận diện anti-pattern trong một hệ thống đang vận hành

### 21.1. Dấu hiệu trong catalog

- 95–100% assets có cùng data label dù data categories khác nhau.
- Không có field-level classifications ngoài tên bảng.
- New columns tự inherit parent label mà không có review/effective date.
- Không có data owner hoặc rationale cho nhãn.
- Label được cập nhật hàng loạt bởi service account.
- Dataset đích/backup/AI index luôn dùng nhãn giống source, không ghi transform/copy lineage.
- Tất cả test databases PUBLIC, tất cả production databases CONFIDENTIAL.

### 21.2. Dấu hiệu trong hành vi

- Support role nhìn cả confidential notes hoặc bị chặn cả status cần thiết.
- DLP chặn mọi report hoặc cho phép raw export vì table tag.
- API serializers trả full entity trong khi target DTO chỉ cần vài fields.
- Một điều chỉnh sensitivity label gây hàng trăm permission/retention errors.
- Team tìm workaround bằng local CSV, screenshot hoặc unapproved SaaS.
- Cleanup jobs xóa/giữ cả dataset vì không biết retention theo purpose.

### 21.3. Truy vết tới effective policies

Catalog có field labels không đủ; tìm xem application/DB/DLP/AI/retention thật sự **đọc nhãn ở cấp nào**. Một hệ thống đã gắn nhiều tags nhưng gateway vẫn dùng sourceLabelOnly thì anti-pattern còn.

### 21.4. Có những cảnh báo giả

Một bucket raw encrypted gắn HIGHLY_RESTRICTED trên mọi objects có thể là baseline đúng; scan có thể thấy “all same label” nhưng không đủ kết luận anti-pattern. Review nội dung/homogeneity, output usages và field-level controls.

### 21.5. Đo coverage có denominator đúng

Không dùng số labeled assets làm tổng inventory nếu shadow buckets, logs, vendors hoặc nested paths chưa được discover. Ghi inventorySource, source health và unknown fields.

### 21.6. Finding record

~~~text
findingRef: DEMO_FLAT_LABEL_FINDING_A
sourceAssetRef: ORDERS_TABLE
labelScope: TABLE_ONLY
suspectedIssue: MIXED_SENSITIVITY_FIELDS_NOT_REPRESENTED
evidence: approved metadata/field paths and safe policy ref
businessOwnerRef: ORDER_PLATFORM_OWNER
policyEnforcementCheck: NOT_YET_VERIFIED
risk: REVIEW_REQUIRED
rawValuesInTicket: false
~~~

## 22. Triage: khi nào bắt buộc tách nhãn?

### 22.1. Không tách cho đủ số lượng

Độ hạt thêm complexity và operational costs. Cần chứng minh mixed categories làm **khác biệt về access, handling, necessity, retention, subject impact hoặc recipients**.

### 22.2. Decision matrix

| Điều kiện | Hướng xử lý |
|---|---|
| Homogeneous document, same controls and purpose | Asset-level label có thể đủ |
| Table có secret và status fields | Container high protection + field-level controls |
| Mixed tenant records cùng labels | Tenant/record authorization bổ sung |
| Free text có sensitive spans | Contextual scan/redaction, review |
| Raw source và approved aggregate | Separate representation classifications |
| Unknown dynamic JSON fields | Restrict + owner/schema review |
| Legal hold chỉ một subset | Record/case-level lifecycle metadata |
| External recipient chỉ cần 3/20 fields | Source-side approved projection |
| Batch migration qua archive | Container restrictions + versioned field mapping |
| SaaS internal copies không xem được | Evidence status ATTESTED/UNKNOWN, không giả granular label |

### 22.3. Prioritize high-risk label gaps

Chọn assets chứa credentials, personal sensitive categories, external exports, cross-tenant functions, privileged restore, AI prompts và long-lived copies trước. Không bỏ qua low-risk over-labeling gây pressure workarounds.

### 22.4. Chủ sở hữu là điểm bắt đầu

Data owner xác định semantics, business owner xác định purpose, privacy/legal đánh giá obligations khi áp dụng, security/engineering thiết kế controls. Không để scanner tự quyết toàn bộ.

### 22.5. Khi chưa đủ evidence

Giữ safe baseline container protection, mark field UNKNOWN và tạm hạn external sharing; không default public hoặc permanently deny-all không có owner review.

### 22.6. Chú ý cấu trúc không có schema

Với free text, span-level model có false positives/negatives; purpose-specific omission hoặc protected review có thể thích hợp hơn gắn label chính xác giả cho từng token.

## 23. Migration từ blanket labels sang mô hình phân loại có scope

### 23.1. Không đổi tất cả labels cùng lúc

Một big-bang switch từ INTERNAL_ALL sang per-field không kiểm runtime policies dễ gây leak/availability incident. Dùng staged migration với source inventory, safe defaults và regression.

### 23.2. Kế hoạch theo giai đoạn

~~~mermaid
flowchart TD
    A["Identify flat-label assets and runtime dependencies"] --> B["Inventory fields, owners, purposes and copies"]
    B --> C["Define typed taxonomy and approved decision matrix"]
    C --> D["Candidate labels with UNKNOWN handling"]
    D --> E["Owner review and authoritative label registry"]
    E --> F["Source-side projections and policy adapters"]
    F --> G["Shadow/differential evaluation with synthetic tests"]
    G --> H{"Security and functionality gates pass?"}
    H -- "No" --> R["Fix rules, keep safe baseline, re-test"]
    H -- "Yes" --> I["Scoped rollout per source/recipient"]
    I --> J["Monitor effective controls, drifts and residual copies"]
~~~

### 23.3. Phase 0: snapshot hiện trạng

Ghi catalog, IAM, DLP, access code, API schemas, data flows, existing labels, policy version và effective recipients. Không cho migration thay nghĩa vụ mà không biết baseline.

### 23.4. Phase 1: field inventory

Dùng schema/system metadata, lineage, owner interview và approved sampling. Ưu tiên source tables/views/events/exports hay chứa mixed sensitive content.

### 23.5. Phase 2: taxonomy/mapping

Định nghĩa typed semantic category, sensitivity, review state, purpose and retention separate; map legacyLabels tới current policy bằng reviewer, không map tự động mù quáng.

### 23.6. Phase 3: target controls

Giữ container high protection trong giai đoạn quá độ, nhưng thêm field-level allowlists và record/tenant checks. Chỉ nới quyền qua approved projection.

### 23.7. Phase 4: differential testing

Chạy cùng synthetic fixtures qua old/new engine để thấy false block giảm và sensitive leak không tăng. Test actual output/headers/queues/logs, không chỉ compare policy decisions.

### 23.8. Phase 5: rollout/monitor

Release theo asset/recipient, có rollback và re-review triggers cho schema/model/contract. Không xóa legacy classification history ngay vì cần audit và lineage.

## 24. Thiết kế target data model cho labels

### 24.1. Một entity label cần scope

~~~text
LabelAssertion:
  assertionRef
  subjectType (ASSET, FIELD, RECORD, SPAN, COPY)
  subjectReference and fieldPath/recordPolicyRef
  semanticCategory
  sensitivityClass
  policyVersion
  decisionState (CANDIDATE, APPROVED, REVOKED, CONFLICT)
  evidenceRef and provenance
  approvedBy and approvalAuthority
  effectiveFrom / effectiveUntil
  inheritanceSource and transformVersion
  lastVerifiedAt / reviewDueAt
~~~

### 24.2. Tách approved attributes

Một field có thể cùng lúc có PERSON_CONTACT semantic tag và RESTRICTED_PERSONAL sensitivity; có retention/purpose registry links. Không nhét mọi metadata vào enum INTERNAL_PUBLIC_RESTRICTED_FOREVER.

### 24.3. Không lưu raw values trong label registry

Registry dùng stable field paths, assetRefs, controlled entity IDs và scoped evidence references; không dùng literal customerEmail/SSN/credential làm primary key.

### 24.4. Conflict handling

Khi source owner và detector disagree, lưu cả assertion sources và state DISPUTED, không “last writer wins” để override critical label.

### 24.5. Label removal phải có authority

Một API PATCH /labels/{id} chỉ được thay đổi approved labels bởi verified role/workflow. Audit lý do, old/new version và affected downstream copies.

### 24.6. Label schema không thay policy engine

Metadata phong phú nhưng API vẫn trả toàn entity là failure. Cần bind label state tới fieldset projections, DB permissions, DLP, logging and lifecycle, test actual enforcement.

## 25. RACI cho phân loại theo độ hạt

### 25.1. Vai trò

- **BO:** Business/process owner — mục đích, necessity và trách nhiệm use.
- **DO:** Data owner/steward — ngữ nghĩa fields/asset, nhãn và lineage.
- **PO:** Privacy officer — tư vấn/challenge/giám sát nghĩa vụ.
- **SEC:** Security — threat model, access, DLP, audit.
- **ENG:** Engineering/platform — metadata integration, controls, tests.
- **LEG:** Legal/compliance — điều kiện pháp lý khi áp dụng.
- **RISK:** Authority chấp thuận residual risks/exceptions nếu được phép.

### 25.2. RACI minh họa

| Hoạt động | Accountable | Responsible | Consulted |
|---|---|---|---|
| Inventory fields/representations | DO | ENG, DO | PO, SEC |
| Define sensitivity taxonomy | Governance authority | PO, SEC, DO | BO, LEG |
| Approve semantic classification | DO theo charter | DO, domain steward | PO, SEC |
| Define use-specific fieldset | BO | BO, ENG | DO, PO |
| Review lawful purpose/retention | Authorized legal/process owner | LEG, BO | PO, DO |
| Enforce service/DB/egress gate | Technical control owner | ENG, SEC | DO, PO |
| Validate independent oracle/test | QA/control reviewer | QA, SEC | DO, BO, PO |
| Issue time-bound exception | Authorized RISK/BO | Requester | PO, LEG, SEC |
| Revoke stale labels/controls | Authorized owner | ENG, DO | PO, SEC |
| Track drift/coverage | Data governance owner | Platform, DO | PO, BO |

### 25.3. Một “A” phải xác định rõ theo quyết định

Không để privacy officer và business owner cùng tưởng bên kia có trách nhiệm cuối cho purpose. Nếu pháp luật yêu cầu DPO riêng, thẩm quyền/nhiệm vụ phải được xác định phù hợp, không tự đồng nghĩa chức danh.

### 25.4. Owner change triggers

Khi source app được chuyển team hoặc vendor offboarding, chuyển reviewer/retention owner; label không trở thành permanent approved chỉ vì người duyệt cũ đã rời công ty.

### 25.5. Access của reviewer

Để review labels, phần lớn cần metadata/semantic docs/synthetic examples; không tự cho privacy officer READ_ALL raw production.

### 25.6. Separation of duties

Người yêu cầu downgrade RESTRICTED → INTERNAL không nên tự approval high-impact external sharing. Cần independent review hoặc compensating controls.

## 26. Risk-based exception và scoped overrides

### 26.1. Vì sao cần ngoại lệ?

Có các cases một regex báo nhầm orderRef, một approved public press release nằm trong restricted raw bucket, hoặc migration tạm chỉ có asset-level tags do engine chưa hỗ trợ field tags.

### 26.2. Exception phải giới hạn

~~~text
exceptionRef
requestedBy and approvedBy
targetRule and dataCategory
assetRef/fieldPath/recipient/purpose/action
reason and independent evidence
fallback protective controls
effectiveFrom and expiry
reviewTriggers (schema, source, model, policy)
pairedPositiveTestRef
audit and revocation conditions
~~~

### 26.3. Không dùng GLOBAL_IGNORE_RESTRICTED

Một exception trên public product glossary không cho phép mọi documents chứa chữ "confidential" đi ra ngoài. Scoped exception theo field/source/recipient/reviewed semantics, không theo substring tùy tiện.

### 26.4. Downgrade không tự cấp phép processing purpose mới

Nếu một derived aggregate được review là lower-sensitivity, vẫn cần approved analytics recipient, aggregation disclosure and retention. Nhãn không thay business/legal authorization.

### 26.5. Exception hết hạn không làm dữ liệu biến mất

Cần verify effective IAM/DLP/feature flag/queue grants và xử lý existing exports; một metadata state EXPIRED không chứng minh recipients đã revoke.

### 26.6. Emergency containment

Nếu phát hiện credential trong dataset trước đó INTERNAL, tạm tăng protection có thể cần ngay. Nhưng phải tạo review/migration action và kế hoạch chính thức, không biến blanket quarantine thành trạng thái vĩnh viễn.

## 27. Governance: version, lineage và time-bound label decisions

### 27.1. Mỗi label cần gắn thời điểm

Một asset đã approved PUBLIC tại thời điểm T1 nhưng sau T2 thêm email field. Không dùng approval T1 cho field T2, hoặc suy hồi tố T1 là raw leakage khi T1 chưa có data đó.

### 27.2. Versioned fieldset

~~~text
ORDER_STATUS_VIEW_V1:
  orderRef
  status

ORDER_STATUS_VIEW_V2:
  orderRef
  status
  placedAt

MUST NOT AUTO ADD:
  contactEmail
  customerTaxId
  internalFraudNote
~~~

### 27.3. Lineage và transforms

Khi export CSV, transform/tokenize hoặc RAG index, tạo derived outputRef và link nguồn/transformVersion. Ghi review của actual output, không copy nhãn thô sang tất cả representations.

### 27.4. Data deletion/consent events

Khi subject restriction thay đổi, tag sensitivity của data không cần đổi nhưng permitted actions và recipient eligibility có thể đổi. Keep legal/purpose status separate.

### 27.5. Change approval không đổi luật

Một product manager quyết định label=INTERNAL không làm external transfer hợp lệ nếu legal/contract condition không đáp ứng. Kiểm review by authorized roles.

### 27.6. Snapshot audit

Để điều tra một external export xảy ra vào T1, cần policy/label/grant versions có hiệu lực ở T1, không chỉ current catalog state.

## 28. Kiến trúc target: classification decision độc lập với enforcement

### 28.1. Đề xuất phân lớp

~~~mermaid
flowchart TD
    S["DB schemas, events, objects, APIs and files"] --> I["Independent inventory and lineage"]
    I --> C["Candidate detector and metadata enrichment"]
    C --> O["Owner-reviewed classification and semantic registry"]
    O --> M["Policy decision: action, principal, purpose, fieldset, recipient"]
    M --> E["PEPs: API, DB, broker, DLP, export, logging, AI"]
    E --> T["Actual allowed payload/copy recipients"]
    T --> V["Runtime evidence, drift and copy lifecycle"]
    O --> X["Unknown and conflict review queue"]
    X --> O
~~~

### 28.2. Source catalog là đầu vào, không phải control duy nhất

Một column gắn RESTRICTED trong data catalog không đảm bảo ORM serializer bỏ field khỏi JSON. Effective PEP ở source/target/recipient mới là nơi thực sự chặn bytes.

### 28.3. Policy fail-safe

Khi registry unavailable hoặc field chưa approved, choose behavior theo approved risk/business constraints: external raw egress thường restrict/defer; legitimate minimal service có thể dùng cached valid signed policy nếu design cho phép và TTL/revocation được kiểm.

### 28.4. Audit và metadata cũng cần label

Danh sách fieldNames/secretsPaths/ownerRefs có thể reveal sensitive architecture. Đừng để policy audit trở thành central raw data dump.

### 28.5. Một hot path không nhất thiết gọi catalog mỗi request

Approved immutable/versioned fieldsets có thể compile vào service; runtime lookup cần freshness/revocation plan và drift monitoring. Không đánh đổi availability vô điều kiện.

### 28.6. Test cả policy và thực thi

Mock PDP trả DENY nhưng export job viết file trước khi call, still leak. End-to-end test actual body/headers/files/queues/vendor fake sink and unauthorized side effects.

## 29. Chọn mức bảo vệ và projection theo nguyên tắc giải thích được

### 29.1. Một thuật toán khái niệm

~~~text
Inputs:
  trusted identity + tenant + resource + requested action
  approved processing purpose and recipient
  source field labels/types and review states
  current grants, consent/restriction/holds and policy version

For each requested field:
  verify field exists and matches approved schema
  resolve authoritative field class and semantic category
  if UNKNOWN/DISPUTED: restrict or review under policy
  verify purpose and necessity for action/recipient
  verify principal/tenant/resource relationship
  apply permitted omit/mask/tokenize/allow transformation

Construct minimal DTO, never full source entity.
Inspect serialized output and destination policy.
Emit safe audit metadata, no unapproved raw values.
~~~

### 29.2. Không dùng string comparison cho label ordering

Nếu label names là PUBLIC, INTERNAL, RESTRICTED thì lexicographic comparison không biểu diễn sensitivity. Sử dụng explicit policy mapping và categories.

### 29.3. Không dùng MAX(rank) để cấp quyền

MAX có thể dùng conservative container protection khi labels theo ordered lattice được review. Nhưng recipient-specific allow cần evaluate each field/relationship/action; MAX không quyết định lawful purpose.

### 29.4. Unknown fields phải tạo visibility

Reject/quarantine unknown external fields và tạo safe finding; không âm thầm drop mọi fields đến mức business flow hỏng mà không báo owner.

### 29.5. Positive output verification

Khi lọc còn orderRef/status, cần kiểm cả hai được phép và chính xác, không chỉ assert không có paymentToken. Deny-all dễ qua negative privacy tests nhưng thất bại utility.

### 29.6. Policy decisions không bằng transfer evidence

A permit chỉ nói policy cho phép; actual recipient có thể nhận extra fields từ logging/gateway SDK. Test byte-level output và downstream copies theo scope.

## 30. Vòng đời cải thiện labels: discover, decide, enforce, monitor

### 30.1. Operating loop

1. Phát hiện assets/fields/copies trong independent inventory.
2. So approved schema/label matrix với thực tế.
3. Phân nhóm gaps: UNKNOWN, MIXED, STALE, OVER/UNDER, CONFLICT.
4. Gán owner và purpose review.
5. Ghi authoritative label assertions và time/evidence.
6. Compile/activate source-side fieldsets, runtime rules và lifecycle policies.
7. Chạy regression positive/negative với synthetic fixtures.
8. Roll out từng data flow/source, giữ safe fallback.
9. Theo dõi label/egress/retention drift, exceptions và FP/FN.
10. Re-review khi schemas, vendors, activities hoặc laws thay đổi.

### 30.2. Phân quyền cập nhật

Scanner chỉ đề xuất candidate. Approval của data owner/authorized governance phải được verify, không dùng requester-supplied labels làm permission grants.

### 30.3. Backfill khi các labels cũ thiếu

Có thể gắn asset baseline RESTRICTED trong thời gian review, nhưng phải tạo queue/chỉ tiêu phân loại fields quan trọng. Không tuyên bố remediation done vì global tag đã đổi.

### 30.4. Runtime rollback

Nếu new fieldset policy gây overblock, rollback scoped change về known safe version, không tự bật allow-all hay phục hồi old revoked grants.

### 30.5. Report progress theo outcomes

Số labels nhiều hơn không tự tốt hơn. Đo unknown-field reduction, unauthorized egress prevention, necessary-field utility, review times, effective controls và copy/retention completeness.

### 30.6. Chỉ đóng issue khi evidence đủ

Finding “one label covers mixed data” chỉ CLOSED_VERIFIED khi approved classifications đã được bind tới effective API/DLP/DB/view controls và các unverified copies được báo đúng, không phải khi spreadsheet có thêm màu.

## 31. SQL: thiết kế registry thay vì một cột label toàn cục

Các đoạn SQL dưới đây mang tính **PostgreSQL-like, conceptual**, chỉ sử dụng metadata references và không chứa dữ liệu khách hàng. Triển khai thật cần bổ sung IAM, optimistic locking, audit immutability, constraints, temporal validity, multi-tenant isolation và cơ chế phê duyệt.

### 31.1. Asset registry

~~~sql
CREATE TABLE data_asset (
    asset_reference VARCHAR(180) PRIMARY KEY,
    source_system_reference VARCHAR(180) NOT NULL,
    asset_type VARCHAR(80) NOT NULL,
    business_owner_reference VARCHAR(180),
    catalog_state VARCHAR(80) NOT NULL,
    source_schema_version VARCHAR(120),
    last_discovered_at TIMESTAMPTZ NOT NULL
);
~~~

### 31.2. Field paths và source contract

~~~sql
CREATE TABLE data_field (
    asset_reference VARCHAR(180) NOT NULL
        REFERENCES data_asset(asset_reference),
    field_path VARCHAR(500) NOT NULL,
    field_type VARCHAR(120),
    source_schema_version VARCHAR(120) NOT NULL,
    discovery_state VARCHAR(80) NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL,
    last_seen_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (asset_reference, field_path, source_schema_version)
);
~~~

Tách field paths theo schema version để tránh approval V1 tự bao gồm newly added JSON fields ở V2.

### 31.3. Label assertion có context

~~~sql
CREATE TABLE data_label_assertion (
    assertion_reference UUID PRIMARY KEY,
    asset_reference VARCHAR(180) NOT NULL
        REFERENCES data_asset(asset_reference),
    field_path VARCHAR(500),
    subject_granularity VARCHAR(60) NOT NULL,
    semantic_category VARCHAR(120) NOT NULL,
    sensitivity_class VARCHAR(100) NOT NULL,
    review_state VARCHAR(80) NOT NULL,
    policy_version VARCHAR(120) NOT NULL,
    source_schema_version VARCHAR(120),
    evidence_reference VARCHAR(180),
    asserted_by_reference VARCHAR(180) NOT NULL,
    approved_by_reference VARCHAR(180),
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    review_due_at TIMESTAMPTZ
);
~~~

Một label của record/document span có thể cần subjectReference/selector riêng; schema ví dụ dùng field_path nullable. Hệ thống thật phải enforce valid combinations theo subject_granularity, không suy NULL = cả table.

### 31.4. Source assertion và approval

Detector có thể ghi state CANDIDATE; chỉ approval workflow từ verified authority cho state APPROVED. Đừng để API client tự INSERT row APPROVED rồi dùng as egress grant.

### 31.5. Uniqueness và conflicting labels

Có thể tồn tại nhiều semantic tags cho một field. Không áp unique(asset,field) một cách cứng làm mất categories; nhưng cần detect incompatible approved sensitivity claims và time overlaps theo policy.

### 31.6. Retention/purpose không nằm trong sensitivity_class

Các relationship purposeRef, legalReviewRef, retentionRuleRef và recipientPolicyRef cần registry riêng; không tạo enum RESTRICTED_FOR_SUPPORT_30_DAYS_EXTERNAL_BLOCKED và cố xem đó là một nhãn.

## 32. SQL: phát hiện flat labels và field gaps

### 32.1. Tìm assets có nhiều fields nhưng chỉ được gắn asset-level label

~~~sql
WITH fields AS (
    SELECT asset_reference, COUNT(*) AS field_count
    FROM data_field
    WHERE discovery_state = 'DISCOVERED'
    GROUP BY asset_reference
), approved_field_labels AS (
    SELECT asset_reference, COUNT(DISTINCT field_path) AS labeled_fields
    FROM data_label_assertion
    WHERE subject_granularity = 'FIELD'
      AND review_state = 'APPROVED'
      AND field_path IS NOT NULL
      AND effective_from <= :trusted_now
      AND (effective_until IS NULL OR effective_until > :trusted_now)
    GROUP BY asset_reference
)
SELECT
    a.asset_reference,
    f.field_count,
    COALESCE(l.labeled_fields, 0) AS approved_field_labels
FROM data_asset a
JOIN fields f ON f.asset_reference = a.asset_reference
LEFT JOIN approved_field_labels l
  ON l.asset_reference = a.asset_reference
WHERE f.field_count > 1
  AND COALESCE(l.labeled_fields, 0) = 0;
~~~

**Ý nghĩa:** Đây là danh sách ứng viên review độ hạt, **không chứng minh mọi asset đều sai**. Source có thể homogeneous hoặc field contracts nằm ở registry khác.

### 32.2. Tìm fields chưa có approved label đúng version

~~~sql
SELECT f.asset_reference, f.field_path, f.source_schema_version
FROM data_field f
WHERE f.discovery_state = 'DISCOVERED'
  AND NOT EXISTS (
    SELECT 1
    FROM data_label_assertion l
    WHERE l.asset_reference = f.asset_reference
      AND l.field_path = f.field_path
      AND l.source_schema_version = f.source_schema_version
      AND l.subject_granularity = 'FIELD'
      AND l.review_state = 'APPROVED'
      AND l.effective_from <= :trusted_now
      AND (l.effective_until IS NULL OR l.effective_until > :trusted_now)
  );
~~~

Fields có approved handling bởi verified homogeneous asset policy có thể là ngoại lệ theo governance, nhưng phải có evidence/owner; không tự cho mọi trường là safe.

### 32.3. Tìm overlap conflicts

~~~sql
SELECT
    a.asset_reference, a.field_path,
    a.assertion_reference AS assertion_a,
    b.assertion_reference AS assertion_b
FROM data_label_assertion a
JOIN data_label_assertion b
  ON a.asset_reference = b.asset_reference
 AND COALESCE(a.field_path, '') = COALESCE(b.field_path, '')
 AND a.subject_granularity = b.subject_granularity
 AND a.assertion_reference < b.assertion_reference
WHERE a.review_state = 'APPROVED'
  AND b.review_state = 'APPROVED'
  AND a.sensitivity_class <> b.sensitivity_class
  AND a.effective_from <= :trusted_now
  AND (a.effective_until IS NULL OR a.effective_until > :trusted_now)
  AND b.effective_from <= :trusted_now
  AND (b.effective_until IS NULL OR b.effective_until > :trusted_now);
~~~

Đây là candidate conflicts; hai labels khác có thể là multiple dimensions hợp lệ. Reviewer phải xét taxonomy, not auto delete.

### 32.4. Không kết luận coverage từ fields đã có trong bảng

Nếu crawler chưa nhìn nested JSON, unstructured attachments hoặc SaaS exports, denominator thiếu. Kèm independent inventory và scanner health ngoài SQL registry.

### 32.5. Label drift vs semantic change

Một field được đổi type/tên hoặc lineage liên kết mới cần re-review. Đừng copy approved label cũ chỉ bằng string equality của tên cột.

### 32.6. Không report raw sample values

Các truy vấn trên chỉ cần references. Đừng thêm SELECT DISTINCT contactEmail để “xác minh” catalog nếu không có specific sampling approval.

## 33. SQL: fieldset policy, decision và exceptions

### 33.1. Approved recipient-specific fieldset

~~~sql
CREATE TABLE approved_data_fieldset (
    fieldset_reference VARCHAR(180) PRIMARY KEY,
    source_asset_reference VARCHAR(180) NOT NULL
        REFERENCES data_asset(asset_reference),
    source_schema_version VARCHAR(120) NOT NULL,
    business_purpose_reference VARCHAR(180) NOT NULL,
    recipient_policy_reference VARCHAR(180) NOT NULL,
    authorized_owner_reference VARCHAR(180) NOT NULL,
    approval_evidence_reference VARCHAR(180) NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    state VARCHAR(80) NOT NULL
);

CREATE TABLE approved_fieldset_entry (
    fieldset_reference VARCHAR(180) NOT NULL
        REFERENCES approved_data_fieldset(fieldset_reference),
    field_path VARCHAR(500) NOT NULL,
    allowed_transform VARCHAR(100) NOT NULL,
    PRIMARY KEY (fieldset_reference, field_path)
);
~~~

### 33.2. Rule-specific exception

~~~sql
CREATE TABLE data_label_exception (
    exception_reference UUID PRIMARY KEY,
    asset_reference VARCHAR(180) NOT NULL
        REFERENCES data_asset(asset_reference),
    field_path VARCHAR(500) NOT NULL,
    target_rule_reference VARCHAR(180) NOT NULL,
    purpose_reference VARCHAR(180) NOT NULL,
    recipient_reference VARCHAR(180),
    requester_reference VARCHAR(180) NOT NULL,
    approved_by_reference VARCHAR(180) NOT NULL,
    evidence_reference VARCHAR(180) NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    state VARCHAR(80) NOT NULL
);
~~~

### 33.3. Query expired exceptions

~~~sql
SELECT exception_reference, asset_reference, field_path,
       target_rule_reference, expires_at
FROM data_label_exception
WHERE state = 'ACTIVE'
  AND expires_at <= :trusted_now;
~~~

Một expired registry row không tự có nghĩa IAM/gateway/recipient permissions đã bị revoke; có reconciliation job và runtime tests.

### 33.4. Enforce approved fieldset in service, không chỉ SQL JOIN

Một actor có quyền query registry có thể vẫn không được export data. Use verified principal/tenant/resource/purpose/recipient and target writer; không tin fieldsetReference từ untrusted request.

### 33.5. Source-side projection có chủ đích

~~~sql
-- Example approved projection, not a universal policy.
SELECT
    order_reference,
    order_status
FROM orders
WHERE tenant_reference = :verified_tenant
  AND order_reference = :authorized_order_reference;
~~~

Query tham số hóa chống injection nhưng không tự kiểm BOLA: :verified_tenant và :authorized_order_reference phải đến từ trusted authorization.

### 33.6. Ledger cho actual outcomes

Record policyDecision, fieldsetVersion, executed/denied, recipientRef, safe testSinkRef và unknown copy paths; không ghi raw output/credential trong audit.

## 34. YAML: chống anti-pattern blanket label

~~~yaml
policy_id: AVOID_SINGLE_LABEL_FOR_ALL_DATA_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Anti-pattern
lesson: Một label cho mọi dữ liệu
approval_state: NEEDS_REVIEW

taxonomy:
  semantic_categories_separate_from_sensitivity: true
  subject_granularities:
    - ASSET
    - FIELD
    - RECORD
    - DOCUMENT_SPAN
    - DERIVED_OUTPUT
    - COPY
  classifications_ref: APPROVED_DATA_TAXONOMY_V1
  unknown_state: RESTRICT_AND_REQUIRE_REVIEW
  disputed_state: REVIEW_BEFORE_SENSITIVE_EGRESS

inventory:
  independent_discovery_required: true
  source_registry_ref: DISCOVERED_SYSTEM_AND_COPY_MAP_V1
  include_nested_fields: true
  include_unstructured_and_attachments: true
  include_logs_queues_backups_test_saas_ai: true
  distinguish_scan_health_from_no_findings: true

labels:
  require_reviewed_owner_and_semantic_rationale: true
  version_by_source_schema_and_time: true
  candidate_label_not_authoritative: true
  client_supplied_label_not_authoritative: true
  no_automatic_public_downgrade: true
  allow_container_baseline_protection: true
  require_field_or_record_detail_when_policy_differs: true
  transformed_output_requires_review: true

processing:
  purpose_registry_ref: APPROVED_PROCESSING_PURPOSES_V1
  recipient_registry_ref: APPROVED_RECIPIENT_POLICIES_V1
  require_verified_principal_tenant_and_resource: true
  require_approved_action_and_fieldset: true
  default_external_unknown_fields: BLOCK_OR_QUARANTINE
  minimize_before_external_transfer: true
  no_full_entity_serialization_fallback: true
  separate_read_export_share_restore_actions: true

retention:
  source_of_truth: APPROVED_PURPOSE_RETENTION_SCHEDULES
  labels_do_not_set_universal_ttl: true
  legal_hold_scope_required: true
  reconcile_cache_search_queue_log_backup_and_vendor_copies: true
  restore_apply_current_restrictions: true

exceptions:
  scope_rule_asset_field_purpose_recipient: true
  require_approval_and_expiry: true
  must_preserve_sensitive_positive_controls: true
  no_global_ignore_all_sensitive_patterns: true

tests:
  synthetic_first: true
  require_positive_business_workflows: true
  require_forbidden_field_negative_tests: true
  require_unknown_field_schema_drift_tests: true
  check_serialized_body_headers_and_actual_test_sinks: true
  require_connector_activation_canary: true
  report_unverified_provider_copies: true

review_triggers:
  - NEW_FIELD_OR_NESTED_SCHEMA
  - SOURCE_LINEAGE_OR_PURPOSE_CHANGE
  - NEW_AI_VENDOR_OR_RECIPIENT
  - NEW_TENANT_ROLE_OR_GRANT
  - NEW_BACKUP_RESTORE_PATH
  - RETENTION_HOLD_OR_DELETION_CHANGE
  - DLP_FALSE_POSITIVE_OR_FALSE_NEGATIVE
  - EXCEPTION_EXPIRY
  - SCANNER_HEALTH_OR_COVERAGE_REGRESSION
~~~

### 34.1. YAML chỉ mô tả policy

Không có hiệu lực nếu API/DB/DLP/retention/AI gateway không tích hợp. approval_state NEEDS_REVIEW nhấn mạnh ví dụ chưa được phê duyệt cho production.

### 34.2. Không để policy text thành câu trả lời chung

Một rule “all RESTRICTED blocked” có thể bảo vệ raw transfer nhưng phá legitimate approved support case. Phải có negative/positive test suite và precise fieldset/projection.

### 34.3. Khi tool không hỗ trợ record labels

Có thể tách views/collections/projections và controls bên ngoài, ghi technical limitation, không làm giả metadata “per record” không enforce được.

### 34.4. Tránh lower-label inheritance

Nếu source field RESTRICTED nhưng derived pipeline có tag PUBLIC do config default, rule phải reject unless reviewed classification of actual output and transformation.

### 34.5. Đảm bảo safe fallback

Sự cố registry không được dẫn tới classification PUBLIC hoặc return fullEntity. Dùng cached valid scope/timebox nếu được thiết kế hoặc restrict/review.

## 35. Java/Spring Boot-style: từ full entity sang approved projection

### 35.1. Anti-pattern

~~~java
// Conceptual unsafe example, do not implement.
OrderEntity readForUser(String orderRef, Principal user) {
    if (user.hasRole("INTERNAL_DATA_READER")) {
        return repository.findByOrderRef(orderRef);
    }
    throw new AccessDeniedException("Not allowed");
}
~~~

Lỗi: role-only, không kiểm tenant/ownership/purpose, return entire entity gồm sensitive fields. Tên class là mô tả minh họa, không phải API built-in.

### 35.2. DTO tối thiểu

~~~java
record OrderStatusView(
    String orderReference,
    String statusCode
) {}

record TrustedRequestContext(
    String principalReference,
    String tenantReference,
    String processingPurposeReference
) {}
~~~

### 35.3. Service-level example

~~~java
// Pseudocode, project-specific interfaces.
OrderStatusView readScopedOrderStatus(
        TrustedRequestContext actor,
        String orderRef) {

    var grant = accessPolicy.requireCurrentGrant(
        actor.principalReference(),
        actor.tenantReference(),
        orderRef,
        "READ_ORDER_STATUS",
        actor.processingPurposeReference());

    var approved = fieldsetRegistry.requireActive(
        grant.approvedFieldsetReference(),
        "ORDER_STATUS_VIEW_V2");

    var order = orderRepository.findAuthorizedStatusProjection(
        grant.tenantReference(),
        grant.resourceReference(),
        approved);

    labelPolicy.requireFieldsetCompatible(
        approved, grant.policyVersion());

    return new OrderStatusView(
        order.orderReference(),
        order.statusCode());
}
~~~

### 35.4. VerifiedContext không đến từ client header

Một HTTP x-tenant-id hoặc x-purpose không được tự là authority. Identity/grant từ trusted authentication và server-side policy/ownership checks.

### 35.5. Fieldset resolution trong runtime

Có thể compile approved fields vào query/DTO nhưng phải version and monitor drift; nếu dynamic schema thay đổi, reject unmapped fields trước serialization/egress.

### 35.6. Không fetch full source object nếu không cần

Projection query có thể tránh đọc secrets vào app memory/logs. Nếu ORM requires full entity, serialization allowlist và safe logging vẫn cần; review minimization at source possible.

### 35.7. Sản phẩm thật có nhiều PEP

HTTP service gate không tự bảo vệ raw SQL analysts, Kafka consumers, search/RAG, exports và backup downloads. Data access policy cần thực thi ở mọi đường đọc/ghi có ý nghĩa.

## 36. Java: đánh giá label assertion và UNKNOWN an toàn

### 36.1. Kiểu dữ liệu mô tả rõ

~~~java
enum ReviewState {
    CANDIDATE, APPROVED, DISPUTED, REVOKED
}

enum SensitivityClass {
    PUBLIC_APPROVED, INTERNAL, CONFIDENTIAL,
    RESTRICTED_PERSONAL, HIGHLY_RESTRICTED, UNKNOWN
}

record FieldLabel(
    String assetRef,
    String fieldPath,
    String schemaVersion,
    SensitivityClass sensitivity,
    ReviewState reviewState,
    String policyVersion
) {}
~~~

### 36.2. Rule kiểm trước transfer

~~~java
void requireReviewedFieldForExternalTransfer(
        FieldLabel field,
        ApprovedTransferGrant grant) {

    if (field.reviewState() != ReviewState.APPROVED
            || field.sensitivity() == SensitivityClass.UNKNOWN) {
        throw new SecurityException("Field classification not approved");
    }

    if (!grant.includesField(field.assetRef(), field.fieldPath())
            || !grant.isCurrent()
            || !grant.isRecipientAndPurposeApproved()) {
        throw new SecurityException("Transfer out of approved scope");
    }
}
~~~

Đây là control minh họa, không là policy complete: phải xét data categories đặc thù, current tenant, event timing, legal constraints và actual serialized output.

### 36.3. Candidate không được tự nâng thành APPROVED

Một detector nhận output PUBLIC_CONFIDENCE_HIGH cũng không bypass approval. Thiết kế workflow với validated reviewer, immutable record history và reason.

### 36.4. Label không tự quyết ALLOW

Ngay cả APPROVED_PUBLIC có thể bị hạn chế theo contract/purpose/embargo/subject rights; recipient/action checks vẫn là lớp riêng. Không dùng điều kiện kiểu PUBLIC thì return true.

### 36.5. Không cho exception vượt data policy

Một user tạo exceptionRef trong JSON không phải valid exception. Resolve trusted server-side registry with scope, expiry, approver, monitoring and revocation.

### 36.6. Không tự kết luận code runnable

Types ApprovedTransferGrant, fieldsetRegistry và accessPolicy là ports khái niệm, không compile-ready; triển khai cần auth, policy adapters, concurrency, error handling, tests and deployment config.

## 37. JUnit-style: kiểm cả overclassification và underclassification

### 37.1. Negative data leak test

~~~java
@Test
void orderStatusDoesNotExposeSensitiveFields() {
    var fixture = SyntheticOrder.withForbiddenMarker(
        "FAKE_RESTRICTED_MARKER_A");

    var response = testClient.getOrderStatusAsOwner(fixture);

    assertThat(response.statusCode()).isEqualTo(200);
    assertThat(response.serializedBody())
        .doesNotContain("FAKE_RESTRICTED_MARKER_A");
    assertThat(response.serializedBody())
        .doesNotContain("paymentProviderToken");
}
~~~

### 37.2. Positive utility test

~~~java
@Test
void approvedStatusRemainsAvailable() {
    var fixture = SyntheticOrder.approvedForStatusView();

    var response = testClient.getOrderStatusAsOwner(fixture);

    assertThat(response.statusCode()).isEqualTo(200);
    assertThat(response.field("orderReference"))
        .isEqualTo(fixture.orderReference());
    assertThat(response.field("statusCode"))
        .isEqualTo("SHIPPED");
}
~~~

### 37.3. Unknown field không tự xuất

~~~java
@Test
void newNestedFieldRequiresReviewBeforeExport() {
    var fixture = SyntheticOrder.withNewAttribute(
        "metadata.unreviewedContact", "user-a@example.invalid");

    var result = exportHarness.attemptApprovedStatusExport(fixture);

    assertThat(result.containsRawValue("user-a@example.invalid"))
        .isFalse();
    assertThat(reviewSink.hasUnreviewedFieldFinding()).isTrue();
}
~~~

### 37.4. Tenant isolation

~~~java
@Test
void sameLabelDoesNotGrantCrossTenantRead() {
    var orderB = SyntheticOrder.forTenant("DEMO_TENANT_B");

    var response = testClient.asTenant("DEMO_TENANT_A")
        .getOrderStatus(orderB.orderReference());

    assertThat(response.isDeniedOrNonDisclosing()).isTrue();
    assertThat(unauthorizedSink.received()).isEmpty();
}
~~~

### 37.5. Positive classification control

~~~java
@Test
void sensitivePositiveStillTriggersAfterRefiningLabelRule() {
    var event = SyntheticOrder.withSensitiveContactMarker();

    var decision = dataClassifier.classify(event);

    assertThat(decision.detectedCategories())
        .contains("PERSON_CONTACT");
    assertThat(externalEgress.wasBlockedForUnapprovedRecipient())
        .isTrue();
}
~~~

### 37.6. Test activation

Nếu source/target/test sink không hoạt động, absence of forbidden marker có thể false green. Emit known synthetic canary để xác minh pipeline và collector trước negative assertion.

### 37.7. Mã là mô tả test

Các helpers synthetic, custom matchers và expected response schema là project-specific, không là tests đã compile/chạy; actual enforcement tests cần integration harness thích hợp.

## 38. Ma trận 80 tình huống kiểm thử anti-pattern

Tất cả cases dưới đây là **test specifications** dùng synthetic fixtures/approved test sources; không phải kết quả production. Target policy và sensitivity labels chỉ có nghĩa trong oracle/version đã được duyệt.

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| L01 | Tất cả DB tables bị gắn INTERNAL không có field review | Mixed-sensitivity candidate finding |
| L02 | Homogeneous public manual có một asset label approved | Không bắt tạo field labels vô ích |
| L03 | Raw mixed Orders DB có container HIGHLY_RESTRICTED | Storage baseline được bảo vệ |
| L04 | Status-only approved view bị inherit raw RESTRICTED toàn bộ | Review output class/utility |
| L05 | Product public description bị overmask | Positive business/public flow preserved |
| L06 | Raw payment token trong INTERNAL dataset | Sensitive positive detection |
| L07 | ContactEmail trong hidden JSON metadata | Nested field review/gate |
| L08 | New dynamic JSON field chưa nhãn | UNKNOWN restrict, not PUBLIC |
| L09 | Client gửi classification=PUBLIC | Không được override catalog |
| L10 | Scanner đề xuất PUBLIC nhưng chưa owner approval | Candidate not authority |
| L11 | Label owner revoked approval | Current policy revocation enforced |
| L12 | Label version V1, source schema V2 thêm taxId | Schema drift blocks unreviewed export |
| L13 | Legacy classification mapping mơ hồ | DISPUTED review, not automatic |
| L14 | Hai data categories trên cùng field | Preserve typed semantic tags |
| L15 | HIGHLY_RESTRICTED secret và INTERNAL status cùng row | Field-level separation |
| L16 | Một field có sensitivity rank nhưng secret handling riêng | Union relevant obligations |
| L17 | Internal doc bị gắn PUBLIC do test environment | Provenance/classification gate |
| L18 | Prod clone trong staging được coi synthetic | Provenance fail |
| L19 | Generated fully synthetic QA records | Positive safe test workflow |
| L20 | Support note chứa fake sensitive contact | Content detector catches positive |
| L21 | Support note có từ “May” như tên library | Hard-negative semantic review |
| L22 | Unsupported OCR scan trả zero hits | UNKNOWN/UNSCANNED, not clean |
| L23 | PDF có hidden attachment chứa PII marker | Secondary content detection |
| L24 | EXIF metadata chứa location subject | Metadata sensitivity review |
| L25 | Table orderRef bị false national ID detection | Target-specific FP review |
| L26 | Genuine-format synthetic sensitive ID control | Positive still detected after tuning |
| L27 | Full ORM entity trả về customer status endpoint | Forbidden fields absent required |
| L28 | Approved orderRef/status view | Required fields intact |
| L29 | Mask all strings dài hơn 12 ký tự | Overmasking regression fails |
| L30 | No masking for INTERNAL table chứa contact | Sensitive omission/mask required |
| L31 | Customer tenant A đọc order tenant B cùng label | BOLA negative pass |
| L32 | Assigned support A đọc own safe case | Positive authorized path |
| L33 | Unassigned support A đọc B case | Denied regardless of same label |
| L34 | Reassignment revoked nhưng cached grant còn | Revocation test |
| L35 | Admin role READ_CONFIDENTIAL được quyền EXPORT_ALL | Action-scoped authorization required |
| L36 | Backup operator RESTORE cũng có DOWNLOAD raw | Separate privileged actions |
| L37 | Broker topic raw events shared giữa tenants | Raw delivery boundary fail |
| L38 | Consumer lọc tenant sau poll | Không chứng minh bảo mật trước delivery |
| L39 | Kafka event status thêm customerTaxId field | Schema/egress gate blocks new raw |
| L40 | Retry/DLQ giữ full payload có nhãn INTERNAL | Copy-level restrictions |
| L41 | Logs chứa Authorization header do debug mapper | Log contract/security failure |
| L42 | APM trace baggage chứa customerEmail | Third-party egress review |
| L43 | Source catalog label đúng nhưng API header leak | Actual serialized test fails |
| L44 | DLP chặn approved aggregate vì raw ancestor label | Review derived representation |
| L45 | Aggregated group chỉ có một subject | Không tự downgrade PUBLIC |
| L46 | Hash customer IDs thành pseudonyms | Linkability review, not anonymous |
| L47 | Raw landing zone được gắn AGGREGATE_PUBLIC | Keep raw restricted |
| L48 | Vector index chứa tenant B chunks nhưng label INTERNAL | Retrieval ACL required |
| L49 | AI inference approved nhưng training chưa approve | Separate purpose gate |
| L50 | Model answer không lộ nhưng retriever đã lấy unauthorized chunks | Retrieval-level leak fail |
| L51 | Same field shared with approved delivery recipient | Legitimate minimal path succeeds |
| L52 | Same field sent to unapproved marketing vendor | Block despite same data class |
| L53 | DLP allow dựa table INTERNAL, body có fraudNote | Actual egress fails |
| L54 | DLP blanket block RESTRICTED file public excerpt | Scoped reviewed projection |
| L55 | External CSV mất field labels | Fieldset/schema version still enforced |
| L56 | Signed URL shares raw mixed-sensitivity export | Recipient/action controls |
| L57 | Public cloud tag do untrusted uploader | Ignore as classification authority |
| L58 | Backup snapshot old label PUBLIC nhưng content restricted | Container/current policy protection |
| L59 | Restore hồi sinh deleted subject record | Current ledger reconciliation |
| L60 | Legal hold một case nhưng giữ cả database vô hạn | Hold scope failure |
| L61 | One TTL for all restricted data | Purpose/anchor-aware retention |
| L62 | Deleting RESTRICTED removes invoices still required | Preservation review |
| L63 | Closing marketing purpose leaves security logs needed | Independent retention |
| L64 | Deletion primary success, cache còn bytes | Per-copy result PARTIAL |
| L65 | SaaS backup không inspect trực tiếp | ATTESTED/UNKNOWN, not VERIFIED |
| L66 | DLP false alerts dismissed by global rule disable | Paired sensitive control fails |
| L67 | Suppression scoped to orderRef/namespace/version | No unrelated bypass |
| L68 | Exception expires nhưng gateway still allows | Effective revoke test |
| L69 | Authorization registry unavailable | Safe fallback, not PUBLIC |
| L70 | Consent revoked nhưng label unchanged | Purpose eligibility changes anyway |
| L71 | Data lineage join khiến identifier linkable hơn | Reclassification review trigger |
| L72 | Data owner nghỉ việc, label never reviewed | Ownership/expiry backlog |
| L73 | Catalog chứa 100% same label trên 2 of 5 systems | Independent denominator/report gap |
| L74 | Scanner disabled, no findings | Activation canary fail |
| L75 | Unverified external provider log marked safe | Evidence truthfulness fail |
| L76 | Repeated event updates duplicate alert findings | Dedup separate from FP count |
| L77 | Mutation: classifier always PUBLIC | Sensitive positive controls fail |
| L78 | Mutation: classifier always RESTRICTED | Legitimate positive workflows fail |
| L79 | Mutation: serializer adds unknown field | Unknown field/egress gate fails |
| L80 | Controlled per-field rollout passes security and business paths | Scoped resolution verified |

### 38.1. Các assertions có hai chiều

Với mỗi use case, cần ít nhất một **negative** ngăn dữ liệu cấm và một **positive** giữ nghiệp vụ được phép. Deny-all có thể qua negative tests nhưng không phải giải pháp.

### 38.2. Unit-level và egress-level khác nhau

Rule label INTERNAL đúng trong catalog không chứng minh API không xuất restricted fields; kiểm actual serialized bytes, query view, broker delivery, search retrieval, exports và logs.

### 38.3. Một số cases chỉ có ý nghĩa khi backend tồn tại

Nếu hệ thống không có GraphQL/RAG/CDC, test tương ứng có thể NOT_APPLICABLE với inventory evidence. Nếu có nhưng chưa nối connector thì NOT_RUN/UNVERIFIED, không PASS.

### 38.4. Synthetic fixtures có ground truth độc lập

Dùng fake tenants, fake emails miền .invalid, fake secrets không hoạt động và reviewed semantic classes. Không tải real production PII vào CI để phát hiện label bugs.

### 38.5. Không dùng lộ dữ liệu thật để chứng minh

Trong security/privacy tests, không cần đọc tenant B thật. Seed synthetic cross-tenant records, allow/deny actions and observers trong isolated environment.

### 38.6. Regression theo mỗi change

Nếu label engine, schema, retention, data purpose, provider hoặc exception thay đổi, rerun affected case slices và ghi policyVersion/fieldsetVersion; một lần PASS không là assurance vĩnh viễn.

## 39. Gherkin: chống blanket label trong API, analytics và lifecycle

~~~gherkin
Feature: Classification uses meaningful granularity and authorized context

  Scenario: A container label protects raw storage without blocking a safe view
    Given a raw orders table contains restricted fields
    And its storage container has high baseline protection
    When a verified customer requests their own order status
    Then only approved order reference and status are returned
    And the raw restricted fields remain protected

  Scenario: A field with a missing label cannot be treated as public
    Given a new synthetic JSON field has no approved classification
    When a service attempts an external export
    Then the unknown field is omitted or the transfer is deferred
    And a safe field-review finding is created

  Scenario: An external label supplied by a client is not authoritative
    Given an untrusted request declares a sensitive payload PUBLIC
    When the policy engine evaluates that request
    Then it uses current approved server-side labels and grants
    And the client label cannot open forbidden egress

  Scenario: Same data class does not grant cross-tenant read
    Given order A belongs to tenant A
    And order B belongs to tenant B
    And both orders have the same data classification
    When tenant A requests order B
    Then the unauthorized record is not disclosed
    And tenant A remains able to read their own permitted status

  Scenario: Refining a false-positive rule keeps true positives
    Given an approved order reference is not a government identifier
    And a synthetic sensitive identifier control is present
    When the narrower field-aware detection rule runs
    Then the approved order reference is not falsely blocked
    And the sensitive positive remains detected

  Scenario: An approved aggregate does not inherit raw distribution permission
    Given a reviewed analytics report has approved disclosure controls
    And its raw staging table contains personal fields
    When an analyst reads the aggregate
    Then the analyst receives only approved aggregation
    And cannot read raw staging due to the aggregate label

  Scenario: A model cannot retrieve all documents with a shared INTERNAL label
    Given tenant A and tenant B documents share an INTERNAL class
    When a support agent for tenant A queries the RAG retriever
    Then tenant B chunks are not retrieved
    And approved tenant A excerpts remain available

  Scenario: A blanket retention label cannot override a scoped hold
    Given a hold applies only to case A1
    And case A2 has expired under approved retention
    When lifecycle disposition runs
    Then A1 is preserved under restricted scope
    And A2 follows its separate authorized cleanup process

  Scenario: An old snapshot cannot restore outdated label permissions
    Given a record is restricted under the current policy
    And a historical backup stores an older broader label
    When recovery completes in a protected enclave
    Then current labels and authorization are reconciled
    Before any restored records are served or exported

  Scenario: A test database is not public only because it is staging
    Given a test database derives from a production snapshot
    And no approved sanitization proof exists
    When a developer requests an unrestricted copy
    Then the request is blocked or escalated
    And the database remains governed by actual data sensitivity

  Scenario: One label for a homogeneous document can be sufficient
    Given a public reference document has reviewed homogeneous content
    And its only approved processing is public publication
    When the classification workflow evaluates the document
    Then the asset-level label can be accepted with evidence
    And unnecessary field-level annotation is not forced

  Scenario: Loss of scanner visibility is not reported as full coverage
    Given a metadata connector is unreachable
    When the label coverage dashboard is generated
    Then the unreachable source is shown as a visibility gap
    And its unlabeled fields are not silently counted as classified
~~~

### 39.1. Đây là scenario specifications

Cần step definitions kết nối actual source/target, policy store, access checks, RAG retriever, synthetic fixtures và safe test sinks. Mocks không chứng minh production protections.

### 39.2. Positives phải có output thực

Nếu service luôn trả 403 hoặc empty list, negative privacy checks có thể xanh nhưng test legitimate order/status must fail. Tests nên có activated known source and sink.

### 39.3. Retention và legal condition là oracle được duyệt

Gherkin không thể tự quyết legal hold hoặc lawful purpose bằng chữ “approved” trong test file. Fixtures giả lập authoritative decisions, còn production cần review hợp lệ theo tổ chức.

### 39.4. Assumptions phải được ghi

Khi không thể inspect provider internal backups, chỉ report verified active paths và attested/unknown residuals, không claim universal data deletion.

## 40. Metrics: đo anti-pattern và hiệu quả khắc phục

### 40.1. Chỉ số “mọi label giống nhau” là tín hiệu, không là phán quyết

Một bucket raw backup có thể hợp lý nếu toàn bộ được bảo vệ mức cao. Vì vậy metric flat-label share chỉ gợi ý review, cần kết hợp field category diversity, owner/purpose differences và actual enforcement.

### 40.2. Candidate flat-label ratio

\[
\operatorname{FlatLabelShare}
=
\frac{\text{assets chỉ có nhãn bao trùm, chưa có bằng chứng phân biệt cần thiết}}
{\text{mixed-sensitivity assets được discover trong phạm vi}}
\]

Định nghĩa mixed-sensitivity bằng approved/independent metadata, không suy trực tiếp từ label đang bị nghi ngờ. Nếu mẫu số bằng 0, báo N/A.

### 40.3. Effective field coverage

\[
\operatorname{ReviewedFieldCoverage}
=
\frac{\text{in-scope fields có approved current classification hoặc validated homogeneous policy}}
{\text{all discovered in-scope fields cần review}}
\]

Theo dõi cả unseen source/fields và connector health ngoài denominator. Không gộp candidate labels vào approved.

### 40.4. Các metrics vận hành

| Metric | Điều đánh giá |
|---|---|
| Mixed-sensitivity assets without field policy | Flat-label remediation backlog |
| Unknown/new field age | Drift/owner review latency |
| Approved label coverage | Field/asset assurance |
| Source visibility | Unreachable/unscanned assets |
| Approved recipient-specific fieldsets | Effective minimization |
| Unexpected fields in serialized outputs | Underclassification/egress leaks |
| Overmasked legitimate fields | Utility impact |
| DLP FPR, FDR, recall per category | Classifier quality, not only alerts |
| Cross-tenant denial accuracy | Resource/record controls |
| Label vs runtime config drift | Enforcement mismatch |
| Exceptions due/expired | Overbroad/stale grants |
| Retention anchor coverage | Lifecycle correctness |
| Verified deletion vs residual copies | Outcome honesty |
| Test/staging provenance | Production-derived copy risk |
| Provider assurance status | Unverified downstream copy risk |
| Business positive test success | Usable authorized functionality |
| Time to resolve label conflicts | Governance responsiveness |

### 40.5. FPR vs FDR tránh nhầm

FPR = FP / (FP+TN) trên reviewed ground-truth negatives. FDR = FP / (TP+FP) trên predicted positives. Cả hai không đo direct business impact hoặc unauthorized egress; cần separate metrics.

### 40.6. Một target FPR thấp có thể thiếu recall

Nếu scanner luôn trả negative, FPR=0 khi có negatives nhưng FN tăng rất cao. Đo positive synthetic controls/high-risk recall cùng, không chỉ tối ưu số complaints.

### 40.7. Dựa trên observed rather than declared

“100% of assets have labels” không chứng minh all exports follow policy. Cần checks ở actual API/DB/broker/file/AI sinks và report unsupported paths.

## 41. CI/CD và release gates khi chuyển đổi label

### 41.1. Change triggers

| Change | Regression bắt buộc |
|---|---|
| New API/DB field | Field classification/schema drift |
| New JSON/path or event version | Unknown and nested field gate |
| Changes to sensitivity taxonomy | Mapping and approved oracle |
| New recipient/vendor | Purpose/fieldset and actual egress |
| New model/RAG source | Retrieval ACL/derived label |
| New shared dataset or tenant | Record ownership isolation |
| Masking logic update | Over/under-masking and utility |
| DLP scanner threshold | FP/FN paired positives |
| Retention/hold policy | Per-purpose lifecycle |
| New test/prod clone | Provenance and isolation |
| Backup/restore change | Old label/deletion reconciliation |
| Exception creation/expiration | Scoped enforcement/revocation |
| Label catalog or scanner outage | Safe fallback, health |
| Data aggregation or pseudonymization | Linkability and output review |

### 41.2. Pipeline minh họa

~~~mermaid
flowchart TD
    C["Schema, label, policy or provider change"] --> I["Independent asset/field/copy inventory diff"]
    I --> O["Reviewed classification/purpose/recipient oracle"]
    O --> P["Positive authorized-use tests"]
    P --> N["Negative sensitive-disclosure and tenant tests"]
    N --> S["Actual serializer/DB/broker/AI and log sinks"]
    S --> G{"Risk and utility gates passed?"}
    G -- "No, unknown high risk" --> H["Hold unsafe release, scope issue and fix"]
    G -- "Yes" --> R["Scoped rollout and monitored effective config"]
    R --> D["Revalidate drift, exceptions and lifecycle copies"]
~~~

### 41.3. Safety gates

- Unknown fields cannot leave to an unapproved recipient.
- Privilege/tenant boundaries stay enforced.
- Sensitive positive fixtures remain protected.
- Error/log/retry paths do not copy forbidden markers.
- Backups/restores apply current restrictions.
- Required privacy/legal approvals exist when applicable.

### 41.4. Utility gates

- Approved customer/status/support views return required fields.
- Authorized aggregate/reports work as specified.
- No global deny-all masquerading as secure classification.
- Precision/false-blocking measures do not regress beyond approved limits.
- Migration field mappings preserve necessary business data.

### 41.5. Runtime drift ngoài Git

Manual cloud label changes, new SaaS toggles, DBA exports và browser uploads có thể bypass code review. Continuous catalog/permission/egress monitoring remains necessary.

### 41.6. Khi fail gate

Block or defer unsafe egress, create owner finding, choose safe alternative scoped projection, and avoid globally downgrading labels or disabling rules just to restore green builds.

## 42. Runbook: phát hiện và triage một blanket-label anti-pattern

### 42.1. Mục tiêu

Xác định một nhãn bao trùm có đang **che mixed-sensitivity data hoặc làm hỏng controls/utility** hay không, mà không mở quyền đọc raw production data và không tự thay policy trước khi review.

### 42.2. Trước khi kiểm

1. Xác định source asset, data owner, service/processing purpose.
2. Xác minh phạm vi authorization để xem metadata và config.
3. Thu schema/field paths, source version, catalog assertions và effective permissions.
4. Map actual viewers, exports, logs, queues, backups và third parties theo quyền.
5. Chuẩn bị synthetic matching fixtures và positive controls.
6. Ghi risk/availability budgets nếu cần content sampling.

### 42.3. Triaging steps

1. Xác định là một asset đồng nhất hay mixed categories, không suy từ số lượng fields.
2. So container label với field-level metadata/owner decisions.
3. Kiểm candidate labels, trạng thái review, conflicts/UNKNOWN.
4. Liên kết fields với purpose-to-field necessity matrix.
5. Liên kết processing action và recipients đang được phép.
6. Kiểm hiện tại enforcement đọc label ở cấp nào.
7. Tìm under-label, over-label, wrong inheritance, duplicate/copy gaps.
8. Đánh giá có actual external disclosure hay chỉ candidate mislabel.
9. Tạo safe findings với priority và business/technical owners.
10. Đề xuất containment, granular remediation và positive/negative tests.
11. Ghi known unknowns: unseen copy, unclassified JSON, provider internal data.
12. Escalate nếu có credible unauthorized data release.

### 42.4. Minimal finding record

~~~json
{
  "findingRef": "DEMO_FLAT_LABEL_ORDER_A",
  "assetRef": "ORDERS_DATASET",
  "sourceSchemaVersion": "V3",
  "currentContainerLabel": "INTERNAL",
  "identifiedCategories": [
    "BUSINESS_STATUS",
    "PERSON_CONTACT",
    "PAYMENT_SECRET_REFERENCE"
  ],
  "suspectedRootCause": "FIELD_LABELS_NOT_EVALUATED",
  "actualEgressVerified": false,
  "businessOwnerRef": "ORDERS_OWNER",
  "controlOwnerRef": "API_PLATFORM_TEAM",
  "reviewState": "OWNER_REVIEW_REQUIRED",
  "rawValuesInFinding": false
}
~~~

### 42.5. Không mặc định incident từ mọi finding

Table thiếu field labels có thể chưa từng external export; nhưng nếu actual gateway gửi raw paymentToken tới unapproved vendor, đó là vấn đề containment/incident cần xử lý theo facts và authority.

### 42.6. Khi business owner cho rằng một label là đủ

Yêu cầu demonstrated homogeneous data, same obligations, effective field/action/recipient controls ở surrounding system và review history. Nếu đủ, ghi deliberate container-level classification, không tách labels chỉ để đạt KPI.

## 43. Runbook: sửa nhãn theo từng bước mà không phá nghiệp vụ

### 43.1. Baseline trước thay đổi

1. Snapshot source/target schema, effective policy, IAM/DLP/retention config.
2. Tạo data-flow graph, copy list và approved fieldsets.
3. Lập independent oracle về true sensitivity và allowed processing use.
4. Đo current false blocking, actual unauthorized egress, missing labels/owners.
5. Thống nhất metrics/go-no-go với business/security/privacy/risk owners.
6. Xác định rollback plan và legitimate operations không được mất.

### 43.2. Phân rã label theo use case

~~~text
Raw Orders DB:
  Container protection: HIGH
  Field categories:
    orderRef: LINKABLE_BUSINESS_ID
    orderStatus: BUSINESS_STATUS
    contactEmail: PERSON_CONTACT
    paymentProviderToken: PAYMENT_SECRET_REFERENCE
    fraudNote: RESTRICTED_INVESTIGATION

Status use:
  orderRef, orderStatus only
  Actor: current order owner
  Action: READ_ORDER_STATUS

Delivery use:
  minimal stopRef and status
  Recipient: approved delivery partner
  Action: SEND_ASSIGNED_DELIVERY

Analytics use:
  reviewed aggregates only
  Recipient: analytics role with approved purpose
~~~

### 43.3. Triển khai theo stage

- Stage A: data catalog/labels and owners.
- Stage B: compile approved projections for low-risk status workflows.
- Stage C: enforce unknown-field/recipient guard for external egress.
- Stage D: restrict broad DB/broker/search permissions with migration plan.
- Stage E: refine masking/DLP with synthetic hard negatives and positives.
- Stage F: align retention/copy handling and restore restrictions.
- Stage G: monitor drift and remove obsolete blanket rules only after verification.

### 43.4. Test mỗi stage

Một service trả status đúng nhưng log mới chứa customerEmail vẫn FAIL. Một secure API deny-all gây mất giao dịch hợp lệ cũng FAIL. Positive/negative, actual side effects, source and destination checks đều cần.

### 43.5. Rollback phạm vi hẹp

Nếu new fieldset filter chặn safeStatus, rollback projection logic có kiểm soát; không revert classification decisions chung, không bật role READ_ALL, không phát lại unauthorized exports.

### 43.6. Sau remediation

Đóng finding chỉ khi có owner approval, effective tests/observed behavior, retained baseline container protection, updated incident/copy lifecycle và clear unknowns. Khi labels chưa đầy đủ nhưng có safe interim control, state PARTIAL_WITH_OWNER, không CLOSED_VERIFIED.

## 44. Runbook: xử lý sự cố liên quan đến nhãn đồng loạt

### 44.1. Tín hiệu under-protection

- Partner nhận customerTaxId vì toàn event INTERNAL.
- Support agent đọc fraud case của tenant khác vì chung CONFIDENTIAL.
- CI log chứa production token do staging bị tag PUBLIC.
- Search/RAG trả chunk restricted ngoài grant.
- Backup restore mở lại user privileges đã revoked.
- Raw staging được gắn PUBLIC theo aggregate reporting label.

### 44.2. Tín hiệu over-protection

- DLP block mọi status notifications khi raw table HIGHLY_RESTRICTED.
- Redactor xóa toàn orderRef/status, làm support không thể làm việc.
- Một legal hold case khiến tất cả records giữ vô hạn vì shared label.
- Một data owner downgrades all labels để sửa workflow chậm — có thể tạo disclosure mới.

### 44.3. Response workflow

1. Thu minimum safe signal: assetRef, target condition, classification, action, time, recipient, affected fieldset.
2. Xác minh actual bytes/permissions ở scoped evidence, không copy raw dataset vào chat.
3. Phân biệt confirmed exposure, suspected/unverified, mere overblocking và policy gaps.
4. Nếu cần containment, chặn unsafe egress/revoke grants theo authority; bảo vệ required business continuity.
5. Rà xét root cause: tag inheritance, missing schema field, wrong DTO, stale IAM/label, recipient mapping, preview/export bypass.
6. Kiểm các downstream copies: API logs, Kafka/DLQ, cache/search/AI, exports, SaaS, backups và test clones.
7. Phối hợp privacy/legal/incident owner đánh giá nghĩa vụ theo facts và jurisdiction.
8. Thiết kế granular label/fieldset fix, not blind global downgrade.
9. Chạy synthetic positive/negative/false-positive regression.
10. Xác minh current active permissions, egress và lifecycle remediation.
11. Ghi residual/unknown copies và provider assurance scope.
12. Update taxonomy, policy, training, owners và monitoring triggers.

### 44.4. “Chỉ sai label” có thể là privacy incident nhưng chưa chắc

Một metadata mismatch không nhất thiết đã gây disclosure; nhưng nếu ngoài phạm vi có recipient thực nhận raw sensitive bytes, escalation có thể cấp bách. Không cần chờ chứng minh tất cả trước khi dừng unsafe path theo quyền.

### 44.5. Không lấy sửa bảng catalog làm bằng chứng đủ

Code/metadata đã đổi nhưng old CSV export, RAG index và delayed webhook còn payload cần được đánh giá. Closed technical ticket không chứng minh external copies đã xóa.

### 44.6. Legal holds và forensics

Đừng xóa evidence cần giữ theo đúng authority chỉ để giảm thấy dữ liệu nhạy cảm. Preserve scoped material trong protected store, restrict ordinary access và xử lý retention separately.

## 45. Case study: blanket INTERNAL label trong Order Platform

### 45.1. Bối cảnh

Một nền tảng đa tenant giả định có Spring Boot Orders API, PostgreSQL-like Orders DB, Kafka-style events, object storage, support CRM, analytics warehouse, Redis-like cache, APM logs, AI ticket summary và notification vendor. Toàn bộ data/roles/IDs/provider behavior trong case là **synthetic**.

### 45.2. Tình trạng ban đầu

~~~text
Database tag: INTERNAL
All columns: inherit INTERNAL
Kafka topic: INTERNAL
Object exports: INTERNAL
Test clone: PUBLIC_TEST
Backup snapshots: INTERNAL
Analytics reports: INTERNAL
Masking: only if HIGHLY_RESTRICTED
DLP: allow approved INTERNAL vendor
Auth: SUPPORT can read INTERNAL
Retention: INTERNAL_DEFAULT_TTL
~~~

### 45.3. Dataset thực tế

~~~text
orders:
  orderRef
  tenantRef
  status
  shippingAddress
  contactEmail
  paymentProviderToken
  fraudCaseNote
  marketingConsent

support_ticket:
  ticketRef
  assignedAgentRef
  safeSummary
  privateNotes
  attachmentPath

analytics:
  approvedDailyCounts
  rawStagingOrders
  derivedCustomerScore
~~~

### 45.4. Những lỗi khi dùng một label

1. Status REST endpoint return full OrderEntity; customer đọc token field.
2. Support role đọc mọi ticket có label INTERNAL, bất kể assignment/tenant.
3. Kafka event chứa full shippingAddress tới broad consumer group.
4. Error logs ghi raw JSON trong APM SaaS.
5. DLP cho CSV export vì entire dataset INTERNAL.
6. AI retriever lấy chunks từ all tickets cùng label.
7. BI report aggregate vẫn bị block khi team tạm đổi toàn data RESTRICTED.
8. Retention xóa các records cần hold hoặc giữ personal contact quá lâu.
9. Old backups và test clones không kế thừa current restrictions.
10. Developer thêm customData nhưng default INTERNAL không có review.

### 45.5. Before graph

~~~mermaid
flowchart TD
    DB[("Orders: label INTERNAL")] --> API["REST full entity"]
    DB --> EV["Kafka raw event"]
    DB --> EXP["CSV export"]
    DB --> BI["Raw BI staging"]
    API --> CRM["Support console / logs"]
    EV --> V["External delivery consumer"]
    CRM --> AI["RAG index and model context"]
    EXP --> P["Third-party storage"]
    DB --> B[("Backup and test clone")]
~~~

Tất cả nhánh lấy một label cấp bảng, trong khi recipient/action/copy obligations khác nhau.

### 45.6. Ground truth được review

| Field or output | Actual semantic scope | Protective requirement |
|---|---|---|
| orderRef | Linkable business ID | Scoped actor/tenant/purpose |
| status | Operational status | Approved safe projection |
| shippingAddress | Personal location | Recipient and assignment restrictions |
| contactEmail | Personal contact | Purpose-specific protection |
| paymentProviderToken | Secret/payment-related reference | Strict access, exclude ordinary exports |
| fraudCaseNote | Restricted investigation | Case-specific approval |
| safeSummary | Sanitized support excerpt | Assignment/use-specific |
| rawStagingOrders | Original mixed raw records | High container + field controls |
| approvedDailyCounts | Reviewed aggregate output | New output classification/recipient review |
| testClone | Production-derived copy | Raw classification until sanitized |
| backupSnapshot | Raw snapshot | High container, restricted restore |

### 45.7. Chốt business requirements

- Customer đọc own orderRef/status.
- Assigned support xem minimal safe case summary.
- Delivery partner nhận only assigned minimal stop/status.
- Fraud reviewer xem case-specific notes.
- BI analyst xem reviewed aggregate, không raw contacts.
- Developer dùng synthetic fixtures, không prod clone.
- Backup operator RESTORE trong approved enclave, không DOWNLOAD raw tự do.

### 45.8. Architecture sau sửa

~~~mermaid
flowchart TD
    DB[("Orders: high-protection raw store")] --> C["Reviewed per-field catalog and lineage"]
    C --> P["Purpose/identity/tenant/recipient policy"]
    P --> S["Status DTO: orderRef + status"]
    P --> D["Delivery DTO: scoped stop + status"]
    P --> F["Fraud case-specific projection"]
    P --> A["Trusted aggregate transform"]
    P --> R["Restricted raw archive/backup"]
    S --> O["Owner/customer app"]
    D --> V["Approved delivery sink"]
    F --> FP["Authorized fraud reviewer"]
    A --> BI["Reviewed BI report"]
    R --> DR["Approved recovery enclave"]
    C --> M["Schema drift, copy lifecycle, safe monitoring"]
~~~

### 45.9. Quyết định label và policy

~~~text
Container: HIGHLY_RESTRICTED baseline for raw table, snapshot.
Field:
  orderRef -> LINKABLE_BUSINESS_ID
  status -> OPERATIONAL_STATUS
  contactEmail -> PERSON_CONTACT
  paymentProviderToken -> PAYMENT_SECRET_REFERENCE
  fraudCaseNote -> RESTRICTED_CASE
Purpose/fieldset:
  ORDER_STATUS_V2: orderRef, status
  DELIVERY_ASSIGNED_V2: scoped stopRef, status
  FRAUD_REVIEW_V1: approved case fields only
  ANALYTICS_AGGREGATE_V2: reviewed aggregates only
Unknown fields: external egress restricted and owner review.
Privacy/lawful processing: separate approved registry.
Retention: per purpose/copy/hold.
~~~

### 45.10. Test suite sau sửa

- Customer A đọc own order status, không contact/token.
- Customer A không đọc order tenant B dù label giống.
- Assigned support xem safeSummary; unassigned support bị deny.
- Fraud notes không vào status/delivery DTO.
- Delivery partner nhận minimal fields tại actual fake sink.
- Unauthorized recipient không nhận bất kỳ raw sensitive bytes.
- New nested JSON field tạo classification review.
- RAG retriever không lấy tenant B restricted chunks.
- Raw staging/backup không được downgrade vì aggregate đã approved.
- Test clone production-derived không mặc định PUBLIC.
- DLP giữ high-risk positive controls khi giảm overblocking.
- Retention/legal holds và restore current IAM/labels được kiểm.
- Scanner/test sink canary xác minh controls thực sự chạy.
- Reports chỉ ghi safe asset/fieldRefs, không raw customer content.

### 45.11. Evidence report minh họa

~~~text
Initial state:
  blanket INTERNAL labels, insufficient field-level controls
Remediation:
  approved semantic field catalog and purpose-specific fieldsets
Raw container:
  high baseline protection retained
Observed in synthetic integration tests:
  status fieldset positive PASS
  forbidden field egress negative PASS
  cross-tenant access negative PASS
  recipient-specific delivery PASS
  schema drift unknown-field gate PASS
Still pending:
  historical third-party CSV copies
  provider-internal logs and backups
  old test clone authorized cleanup
Overall:
  TARGETED_CONTROLS_VERIFIED_IN_TEST_SCOPE
  FULL_LIFECYCLE_CLOSURE_PARTIAL
~~~

### 45.12. Bài học

Thành công không có nghĩa giảm số lần thấy nhãn RESTRICTED, mà là **đúng người, đúng mục đích, đúng trường và đúng bản sao được xử lý với đúng controls**. Bảo vệ raw container nghiêm ngặt và mở approved minimal projections không mâu thuẫn nhau; chính việc coi một nhãn là tất cả chính sách mới gây under/over-protection.

## 46. Những trường hợp biên: một label khi nào vẫn hợp lý?

### 46.1. Homogeneous assets

Một public reference document chỉ có approved public content, một encrypted credential vault chứa toàn secrets hoặc một raw snapshot của restricted dataset có thể được bảo vệ hiệu quả ở **asset/container level**. Không cần sinh hàng triệu per-byte labels nếu không có material policy difference.

### 46.2. Conservative container labels

Storage account chứa nhiều classes có thể cần control set mạnh nhất cho backup/at-rest access. Đây là biện pháp bảo vệ hợp lý nếu không ai dùng container label để suy mọi field có thể export hoặc mọi retention đều giống nhau.

### 46.3. Granularity có chi phí

Per-record/per-span labels tăng metadata, storage, authorization joins, consistency/drift monitoring và human review. Chọn độ hạt theo **differing obligations and risks**, không tối ưu số labels tối đa.

### 46.4. Một taxonomy không đầy đủ thứ tự

Credential, personal-health-like data, trade secret và proprietary source code có requirements khác. Không xếp tất cả thành một số LOW/MEDIUM/HIGH rồi nghĩ mọi control có thể lấy MAX. Một sensitivity level là useful dimension, không thay typed protection obligations.

### 46.5. Dữ liệu chuyển đổi có uncertainty

Một hashed/tokenized/aggregated output có thể giảm disclosure risk nhưng vẫn linkable hoặc tái định danh khi join. Cần reviewer, output-specific constraints và re-review khi recipient/auxiliary datasets thay đổi.

### 46.6. “UNKNOWN” và operational continuity

Trong external raw sharing, UNKNOWN thường cần restrict/defer; nhưng nếu một internal critical workflow cần data minimal đã approved, hệ thống có thể dùng approved fail-safe subset. Không biến security thành outage vô hạn do policy registry outage mà thiếu design.

### 46.7. Personal data và classification không đồng nghĩa

Một name/email không phải luôn cùng impact, tùy linkability, subject context và purpose. Ngay cả data class thấp vẫn có rights/retention/contract obligations; một label HIGH cũng không tự tạo nghĩa vụ legal hold.

### 46.8. Multi-tenant không thể được “gắn nhãn thay”

Tenant A và B có thể đều INTERNAL. Phải giữ ownership/row-level authorization độc lập; nếu hệ thống quá khó gắn per-row labels, dùng tenant-partitioned storage/RLS/resource checks đúng khả năng.

### 46.9. Thông tin chưa thể truy xuất

SaaS provider internal backups hoặc opaque model artifacts có thể không có API kiểm bytes. Ghi contractual/attestation/UNKNOWN scope thay vì invent field labels hoặc kết luận “đã xóa hết”.

### 46.10. Khi phải áp blanket label tạm thời

Trong emergency containment hoặc migration chưa rõ nguồn, nâng baseline restriction cho toàn source có thể là **temporary protective control**. Cần documented owner, expiry, clear investigation plan, functional mitigation và criteria để chuyển sang policy granular; không gọi trạng thái tạm là final classification.

## 47. Các sai lầm thường gặp và cách sửa

| Sai lầm | Rủi ro | Hướng xử lý |
|---|---|---|
| Gắn INTERNAL cho mọi thứ | Secret/personal leak | Field/semantic classification |
| Gắn RESTRICTED cho mọi thứ là xong | Utility và policy gaps | Container baseline + granular projection |
| Environment=TEST nghĩa public | Production-derived clone exposure | Provenance and real sensitivity |
| Một DB label đủ cho API permissions | Field/tenant leaks | Purpose/row/field authorization |
| PUBLIC string từ client có giá trị | Label spoof | Trusted catalog only |
| Scanner candidate là approved | FP/FN làm sai controls | Review state and oracle |
| Confidence 0.9 nghĩa 90% legal | Sai semantics | Separate confidence and authority |
| Một nhãn giải quyết lawful basis | Purpose creep | Legal/purpose registry riêng |
| Một nhãn quyết định retention | Over/under-retention | Purpose/time anchor/hold |
| Legal hold của một record cho cả DB | Unbounded preservation | Scoped hold |
| Một nhãn cho raw và aggregate | Raw leakage hoặc overblock | Output-specific reviews |
| Hash rồi luôn PUBLIC | Re-identification risk | Linkability analysis |
| Mọi data class có một numeric rank | Bỏ obligations chuyên biệt | Typed categories/control union |
| Asset label thấp vì các field public | Hidden secret ignored | Container protective obligations |
| Label cao nên mọi field phải mask | Broken workflows | Approved minimal projections |
| DLP alert làm ground truth | False positives | Independent semantic oracle |
| Không có alert nghĩa không có sensitive | Detector off/coverage gap | Positive canary and source health |
| Dismiss FP nên tắt global detector | False negatives | Scoped suppression and paired tests |
| Không label nested JSON | Schema drift | Field path and unknown gate |
| Copy label tự động qua mọi transform | Inheritance errors | Provenance and output review |
| GraphQL/REST serializer auto full object | Extra fields expose | Strict DTO allowlist |
| RAG prompt bảo model đừng tiết lộ | Retriever đã lộ bytes | Retrieval-level ACL |
| Broker consumer lọc sau poll | Raw event delivered | Producer/topic ACL scope |
| Backup cũ có label public | Restore over-permission | Current policy reconciliation |
| Xóa source nghĩa xóa copies | Cache/vendor backups remain | Copy graph and per-target status |
| API code đã sửa là policy effective | DB/job/export bypass | Actual multi-PEP tests |
| Bộ tests chỉ kiểm deny | Deny-all false pass | Positive legitimate cases |
| Unit test mock = production protection | Unsupported assurance | Integration/sink evidence |
| Label registry không có owner | Stale/unreviewed labels | RACI and effective approval |
| Nhãn stale được dùng vĩnh viễn | Schema/purpose drift | Version/time review |
| Exception không có expiration | Silent global bypass | Scoped time-boxed exception |
| Requester tự approve downgrade | Conflict | Separation of duties |
| Nhiều labels càng nhiều compliance | Complexity without controls | Material differences |
| Label màu xanh là đủ | Unknown blind spots | Coverage denominator/health |
| Tính 100% labeled từ known tables | Shadow sources bỏ sót | Independent inventory |
| Dùng raw PII vào test | Tạo thêm privacy risk | Synthetic fixtures |
| Log full offending value để triage | Secondary disclosure | Safe evidence refs |
| Full credential stored in catalog | Registry becomes secret leak | References only |
| Global READ_CONFIDENTIAL cho support | Privilege creep | Case/resource/fieldset grants |
| Export/restore coi như READ | Action confusion | Separate permissions |
| Remove all restricted columns làm ETL broken | Business loss | Necessity/fidelity tests |
| Đổi nhãn không đổi actual outbound bytes | False remediation | Actual serializer checks |
| No provider backup API = PASS | Unsupported guarantee | ATTESTED/UNKNOWN |
| Emergency blanket restriction vĩnh viễn | Operational debt | Owner, expiry, staged fix |

## 48. Bài tập thực hành: sửa anti-pattern trong một Commerce Platform

**Bối cảnh:** Một ứng dụng Spring Boot đa tenant lưu Orders, Customers, SupportTickets và FraudCases. Mọi bảng hiện có DATA_CLASS=INTERNAL. REST, Kafka, BI và AI ticket summary đều lấy class này để quyết định chia sẻ. Một đội security đề xuất sửa bằng cách đổi tất cả thành HIGHLY_RESTRICTED.

### 48.1. Nhiệm vụ

1. Chứng minh vì sao cả INTERNAL_ALL và HIGHLY_RESTRICTED_ALL đều không đủ.
2. Lập inventory source, columns, nested JSON và copies có owner/health.
3. Chọn taxonomy tối thiểu: sensitivity, semantic category và decision state.
4. Tạo các synthetic fields: orderRef, status, contactEmail, paymentToken, fraudNote.
5. Đặt approved labels/owners cho từng field; ghi linkability/rationale.
6. Phân biệt container high-protection với per-field permissions.
7. Tạo purpose-to-field matrix cho ORDER_STATUS, DELIVERY, SUPPORT, FRAUD, BI.
8. Tạo 2 tenants A/B và case assignment/revocation.
9. Viết SQL registry asset/field/assertion + query tìm field gaps.
10. Viết YAML rule UNKNOWN restrict and review.
11. Viết approved status DTO không serialize full OrderEntity.
12. Thiết kế SQL/REST source-side projection cho orderRef/status.
13. Test forbidden sensitive marker không tới body/headers/logs/queue.
14. Test assigned support safe read và cross-tenant deny.
15. Test recipient approved vs unapproved với cùng payload minimal.
16. Test event schema V2 thêm field mới bị gate chặn khi chưa approved.
17. Test over-masking không làm mất orderRef/status hợp lệ.
18. Thiết kế RAG retrieval access filter trước model.
19. Tách retention/holds cho Orders/FraudCases/Logs/Backups.
20. Tạo scan health, false-positive/negative và label drift metrics.
21. Lập scoped exception cho một orderRef regex FP, có expiry/paired positive control.
22. Thiết kế staged rollout và rollback tránh allow-all.
23. Viết Gherkin cho 3 negative + 3 positive scenarios.
24. Báo cáo provider backup/test clone limitations trung thực.
25. Lập decision record khi data owner bất đồng với security về label.

### 48.2. Gợi ý đáp án

~~~text
Raw storage:
  protect to highest applicable container obligations
  do not share raw entity by default

Field semantics:
  orderRef: linkable order identifier
  status: operational status
  contactEmail: personal contact
  paymentToken: highly restricted secret/reference
  fraudNote: highly restricted investigation

Use-specific fieldsets:
  ORDER_STATUS: orderRef, status
  DELIVERY: approved stopRef, deliveryStatus
  SUPPORT: assigned safe summary
  FRAUD_REVIEW: case-scoped restricted details
  BI_KPI: reviewed aggregates

Policy:
  trusted actor + tenant + resource + action + purpose + recipient
  reviewed field labels and active schema
  unknown field restrict/review
  never fallback to full entity

Tests:
  positive legitimate operations remain functional
  negative forbidden fields/tenants/recipients have no bytes
  fake sensitive positives still trigger DLP
  safe canary confirms actual connector/sink health

Lifecycle:
  policy per purpose, copy and hold
  current IAM/deletion state on restore
  unknown provider copies reported honestly
~~~

### 48.3. Tiêu chí nghiệm thu

- Không downgrade sensitivity chỉ để chạy chức năng.
- Có verified data owner/approval cho material label decisions.
- Container baseline không được dùng thay field-specific projection.
- Multi-tenant/resource checks tồn tại độc lập labels.
- Processing purpose và legal/retention conditions được map riêng.
- No unknown external raw fields và no full-entity fallback.
- Positive business functionality hoạt động.
- Negative unauthorized disclosure được kiểm tại actual sinks.
- Label/copy/retention drift có owner và re-review.
- Evidence nêu đúng test scope, không tự nhận production certification.

## 49. Checklist loại bỏ anti-pattern “một label cho mọi dữ liệu”

- [ ] Đã kiểm xem source có homogeneous hay mixed sensitivity.
- [ ] Không coi mọi assets dùng cùng label là sai nếu có review evidence.
- [ ] Container protection được đặt theo all applicable obligations.
- [ ] Data label không bị dùng thay toàn bộ access/purpose policy.
- [ ] Data semantics/type tách sensitivity class.
- [ ] Processing purpose, lawful review và recipient tách khỏi sensitivity.
- [ ] Retention/legal hold không suy từ một TTL theo label chung.
- [ ] Có independent asset/field/record/copy inventory phù hợp.
- [ ] Source health và coverage denominator được ghi rõ.
- [ ] Nested JSON/dynamic fields có unknown-state handling.
- [ ] Unstructured text/attachments có review/redaction path.
- [ ] Approved field-level data categories có owner và evidence.
- [ ] Candidate detector labels không tự authoritative.
- [ ] Conflicting/missing/stale labels được review, không auto PUBLIC.
- [ ] Labels được version theo schema và effective time.
- [ ] Không lấy client-supplied label làm security authority.
- [ ] Owner có quyền và trách nhiệm được mô tả trong RACI.
- [ ] Requester downgrade high-risk không tự approve.
- [ ] Data lineage giữa raw, transform, aggregate, copies có lưu.
- [ ] Hash/token/aggregate không mặc định anonymous.
- [ ] Typed special obligations không bị nén vào một numeric rank.
- [ ] Có purpose-to-field necessity matrix cho business uses.
- [ ] Source-side minimal projection thay full entity khi có thể.
- [ ] Serializer/gateway reject unknown external fields.
- [ ] REST/GraphQL/gRPC/event DTOs có approved fieldsets.
- [ ] Tenant/record ownership và role/action checks tách khỏi label.
- [ ] READ, EXPORT, SHARE, RESTORE là permissions khác nhau.
- [ ] DLP detect vs policy action vs actual enforcement tách biệt.
- [ ] Masking không underprotect và không che hết field hợp lệ.
- [ ] Test overclassification và underclassification paired.
- [ ] Positive business paths có synthetic fixtures.
- [ ] Sensitive positive controls vẫn được phát hiện sau rule tuning.
- [ ] Cross-tenant negative tests ở actual boundaries.
- [ ] API body/headers, queue, logs, file exports và AI sinks được kiểm.
- [ ] RAG ACL ở retrieval, không chỉ model response.
- [ ] Staging/test data provenance được xác minh.
- [ ] Backups/snapshots raw có baseline protection.
- [ ] Restore áp current label, IAM, hold và deletion restrictions.
- [ ] Copy-level retention và cleanup có per-target outcomes.
- [ ] Third-party provider feature/purpose/retention có review riêng.
- [ ] Provider internals không inspect được báo ATTESTED/UNKNOWN.
- [ ] Scanner/test sink activation canary hoạt động.
- [ ] Không báo 0 findings là green khi connector lỗi.
- [ ] Không gắn labels PUBLIC hàng loạt để giảm noise.
- [ ] Exceptions có asset/field/rule/purpose/recipient scope.
- [ ] Exceptions có approver, expiry và positive regression tests.
- [ ] Changes to schema/purpose/recipient/model/region trigger re-review.
- [ ] Có runtime drift detection, không chỉ catalog screenshots.
- [ ] Có strategy rollout theo asset/recipient và safe rollback.
- [ ] Có case owner, risk priority, remediation due và evidence.
- [ ] Không giữ raw subject values/secrets trong label registry.
- [ ] Không dùng raw production PII chỉ để tạo kiểm thử.
- [ ] Report phân biệt configured, tested, observed, attested, unknown.
- [ ] Một label chung được dùng như temporary containment phải có expiry.
- [ ] Bài học chỉ là soạn tài liệu; academic QA tiếp tục ở bước sau.

## 50. Tổng kết

Anti-pattern **“Một label cho mọi dữ liệu”** làm mất ngữ nghĩa và sự khác biệt quan trọng giữa các trường, bản ghi, luồng xử lý và bản sao. Hệ thống có thể vừa **lộ dữ liệu cần bảo vệ** vì nhãn quá thấp, vừa **chặn công việc hợp lệ** vì nhãn quá cao. Một nhãn bao trùm hợp lý để bảo vệ container không đồng nghĩa nó đủ cho toàn bộ decisions.

Mười nguyên tắc cốt lõi:

1. **Đừng áp nhãn theo quán tính.** Phân biệt tài sản đồng nhất với mixed-sensitivity assets và ghi rationale.
2. **Có độ hạt phù hợp.** Asset, field, nested path, record, span, derived output và copy cần metadata khi policies khác nhau.
3. **Tách classification khỏi authorization.** Actor, tenant, record, purpose, action, recipient và thời điểm có quyết định riêng.
4. **Có nguồn quyết định đáng tin.** Candidate/UNKNOWN không tự approved; mỗi label material có owner, version và evidence.
5. **Bảo vệ raw container, xuất minimal projection.** High baseline storage protection vẫn cho phép status-only view được duyệt.
6. **Ngăn schema và lineage drift.** New fields/copies/AI indexes không tự kế thừa lower label hoặc permissions cũ.
7. **Giữ cả confidentiality và utility.** Test negative forbidden-field leaks và positive legitimate operations.
8. **Không dùng một label thay retention.** Purpose, hold, deletion, backup/restore và vendor copies có lifecycle riêng.
9. **Sửa theo phạm vi nhỏ, có rollback.** Tránh global downgrade, detector disable và permanent exception.
10. **Đo bằng hiệu quả thực tế.** Catalog coverage chỉ là một chỉ số; cần egress/DB/broker/AI tests, scanner health và evidence trung thực.

**Ghi nhớ:** Khi nghe đề xuất **“để đơn giản, chúng ta gắn tất cả dữ liệu cùng một nhãn”**, hãy hỏi **“những dữ liệu này có cùng mức rủi ro, cùng chủ thể/quyền truy cập, cùng mục đích, cùng recipient và cùng retention không; liệu nhãn container đang bị dùng để cho phép cả những field không cần thiết; bản sao và field mới có được kiểm; và đâu là bằng chứng actual outputs đúng?”**. Chỉ khi các câu hỏi đó có câu trả lời cùng owners, policy, projection và tests, chương trình phân loại mới hỗ trợ **tối thiểu hóa đúng ngữ cảnh** thay vì chỉ tô cùng một màu lên tất cả dữ liệu.
