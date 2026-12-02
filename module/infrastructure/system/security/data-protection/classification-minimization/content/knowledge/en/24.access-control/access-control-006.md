# External sharing control

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **external sharing control** (kiểm soát chia sẻ dữ liệu ra bên ngoài) trong chương **Access control** và phân biệt nó với quyền xem nội bộ, transfer minimization, DLP, mã hóa đường truyền và retention.
- Nhận diện **ranh giới chia sẻ**: người nhận ngoài tổ chức, tài khoản khách, đối tác, processor/subprocessor, SaaS, API/webhook, email, file export, object link và model provider.
- Thiết kế quyết định **ai có thể chia sẻ dữ liệu gì, cho ai, để làm gì, bằng hành động nào, đến khi nào**, dựa trên nhãn phân loại, tenant, purpose, need-to-know, quan hệ nghiệp vụ và mức độ rủi ro.
- Kết hợp **RBAC, ABAC, ReBAC, PEP/PDP, approval, just-in-time access, destination allowlist và export controls**, không lấy việc đã đăng nhập hay có quyền đọc làm phép cho chia sẻ.
- Thiết kế **share contract** theo field, record, recipient, channel, tần suất, độ chi tiết, quyền sử dụng tiếp, retention và điều kiện xóa/trả.
- Kiểm soát **signed URL, email attachment, CSV/PDF, SFTP, webhook, event broker, ETL/BI, cloud sharing, OCR/AI/RAG** và các điểm lưu dữ liệu phụ.
- Ghi audit đầy đủ về quyết định và kết quả chia sẻ **mà không sao chép raw dữ liệu nhạy cảm**; phân biệt delivered, accessed, revoked và downstream deletion.
- Kiểm thử tình huống sai tenant, sai người nhận, quá quyền, URL hết hạn, schema drift, processor chưa duyệt, cache còn dữ liệu, backup restore và re-sharing.
- Lập quy trình phê duyệt, thu hồi, xử lý sự cố và rà soát để chia sẻ ra ngoài vẫn phù hợp với minimization và privacy by design.

Bài học thuộc chương **Access control** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Phạm vi mô-đun là thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, nhãn nhạy cảm, mục đích và phạm vi chia sẻ đến masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời. External sharing control nối **quyền truy cập** với **ranh giới sử dụng dữ liệu**: ngay cả một chủ thể có quyền xử lý tại nguồn cũng không mặc nhiên có quyền đưa dữ liệu sang người nhận, nền tảng hoặc mục đích khác.

## 1. External sharing control là gì?

**External sharing control** là tập chính sách, workflow và biện pháp kỹ thuật quyết định **có cho phép dữ liệu vượt một ranh giới chia sẻ hay không, dưới hình thức nào, với tập nội dung và phạm vi quyền nào**, đồng thời ghi nhận việc thực hiện và quản trị vòng đời các bản đã chuyển.

Một người hỗ trợ được giao ticket có thể được phép **xem trạng thái, mã yêu cầu và thông tin liên hệ đã masking** để trả lời khách hàng. Việc đó không đồng nghĩa được:

- Tải toàn bộ hồ sơ dưới dạng CSV.
- Gửi ảnh giấy tờ qua email cá nhân.
- Tạo liên kết “anyone with the link”.
- Chuyển dữ liệu sang một SaaS chưa được duyệt.
- Đẩy raw ticket vào chatbot hoặc nhà cung cấp AI.
- Gửi dữ liệu của tenant A tới đối tác thuộc tenant B.
- Cho phép đối tác dùng dữ liệu cho marketing/training ngoài hoạt động đã được duyệt.
- Kéo dài retention hoặc cho phép bên nhận chia sẻ lại vô hạn.

**Câu hỏi trọng tâm không phải “người gửi có đọc được dữ liệu không?” mà là “lần chia sẻ cụ thể này có phù hợp với quyền, mục đích, bên nhận, nội dung và điều kiện được duyệt không?”**

### Ví dụ

Đối tác vận chuyển cần thông tin giao hàng cho một đơn được phân công:

| Trường | Có thể cần theo workflow? | Cách kiểm soát |
| --- | --- | --- |
| Mã đơn và lô giao | Có | Chỉ đơn thuộc phạm vi đối tác được giao |
| Trạng thái giao | Có | Schema event được duyệt |
| Điểm giao nhận | Có thể cần | Chỉ trường đủ thực hiện giao hàng, đúng giai đoạn |
| Số liên lạc của người nhận | Có thể cần | Giới hạn người nhận, thời hạn và kênh |
| Ảnh giấy tờ định danh | Không mặc định | Không đưa vào payload giao hàng |
| Raw OCR text | Không | Không thuộc mục đích |
| Toàn bộ lịch sử hỗ trợ | Không | Vượt need-to-know |
| Access token hoặc secret | Không | Tuyệt đối tránh gửi trong hồ sơ |

Những trường “có thể cần” chỉ được xác định sau **phân tích tác vụ và nghĩa vụ áp dụng**. Bảng này là ví dụ thiết kế, không tự cấp phép chuyển thông tin giao nhận cho một đối tác bất kỳ.

## 2. “External” là ranh giới tin cậy, không chỉ là ngoài công ty

Bên nhận có thể được xem là một ranh giới chia sẻ mới ngay cả khi kết nối bằng VPN, dùng chung tenant cloud, thuộc cùng tập đoàn hoặc xuất hiện trong danh bạ nội bộ.

Các trường hợp cần đánh giá:

- **Người dùng bên ngoài:** khách hàng, chuyên gia tư vấn, cộng tác viên, tài khoản guest.
- **Tổ chức đối tác:** bên vận chuyển, thanh toán, xác minh, kiểm toán, nghiên cứu.
- **Processor và subprocessor:** hệ thống xử lý theo thỏa thuận, kể cả nhà cung cấp phụ.
- **SaaS/cloud service:** công cụ hỗ trợ, lưu file, cộng tác, telemetry, BI hoặc AI.
- **Một tenant hoặc project khác:** hệ thống chung hạ tầng nhưng quyền dữ liệu tách biệt.
- **Môi trường khác:** production → staging, test, dev, local laptop.
- **Kênh công cộng:** website, link công khai, shared folder “all users”, repository mở.
- **Hệ thống ngoài phạm vi quản trị:** email cá nhân, thiết bị không được quản lý, bucket không thuộc owner.

Không nên chỉ dựa vào địa chỉ email có hậu tố của tổ chức để quyết định một người là “nội bộ đáng tin”. Quyền thực tế phụ thuộc **danh tính, quan hệ công việc, tenant, hệ thống đích, quyền chia sẻ tiếp và trách nhiệm bảo vệ**.

### Những mức chia sẻ khác nhau

| Kiểu | Ví dụ | Khác biệt |
| --- | --- | --- |
| Truy cập nội bộ | Nhân viên được phân công xem ticket | Thường được kiểm soát trong ứng dụng |
| Chia sẻ với guest | Mời chuyên gia đọc một tài liệu | Guest là principal riêng; phải giới hạn tài liệu/action/TTL |
| Chia sẻ nội bộ giữa service | Support → notification service | Service đích có purpose/identity/log/cache riêng |
| Chia sẻ cross-tenant | Tenant A → tenant B | Không tự hợp lệ dù cùng hệ thống |
| Chia sẻ cho processor | Gửi file cần OCR | Có input/output, nhân viên vendor, vùng xử lý và retention |
| Chia sẻ cho bên thứ ba độc lập | Gửi báo cáo đã được phép | Có quyền sử dụng lại/bên nhận theo điều kiện riêng |
| Công bố rộng | URL public hoặc report mở | Hạn chế khả năng thu hồi, threat model nghiêm ngặt hơn |

## 3. Phân biệt authorization với các kiểm soát khác

| Kiểm soát | Câu hỏi | Không thể tự thay thế điều gì? |
| --- | --- | --- |
| **Authentication** | Chủ thể là ai? | Không chứng minh họ cần chia sẻ dữ liệu |
| **Least privilege** | Chủ thể có quyền tối thiểu nào? | Quyền đọc không tự là quyền export/share |
| **Need-to-know** | Có cần nội dung này cho tác vụ không? | Người nhận ngoài tổ chức vẫn cần được xét riêng |
| **Classification** | Nội dung có nhãn/bảo vệ nào? | Nhãn không tự chỉ rõ recipient và purpose |
| **Purpose limitation** | Mục đích xử lý nào được cho phép? | Mục đích hợp lệ không tự cấp quyền cho mọi recipient |
| **Transfer minimization** | Cần gửi bao nhiêu field/record? | Payload ít vẫn có thể gửi sai người |
| **DLP** | Có dấu hiệu xuất dữ liệu nhạy cảm ngoài policy không? | Detector không hiểu mọi mục đích và quan hệ nghiệp vụ |
| **TLS/mTLS** | Kênh và endpoint có được bảo vệ/xác thực không? | Người nhận vẫn thấy nội dung dư sau giải mã |
| **Encryption at rest** | Bản lưu có lớp bảo vệ thích hợp không? | Không xác định quyền dùng lại hoặc thời hạn |
| **Retention/deletion** | Giữ và xóa dữ liệu trong bao lâu? | Không tự ngăn một lần chia sẻ trái phép trước khi xóa |
| **Audit** | Đã quyết định/thực hiện gì? | Không bảo vệ nếu thiếu enforcement thực tế |

Ví dụ một file `RESTRICTED` được truyền bằng mTLS đến vendor chưa duyệt vẫn có thể vi phạm chính sách. Một báo cáo chỉ có ba cột nhưng chứa người dùng tenant khác vẫn là chia sẻ sai phạm vi. Một liên kết có thời hạn chỉ một giờ nhưng công khai cho bất kỳ ai có URL vẫn cần xem xét **mức rủi ro và yêu cầu xác thực**.

## 4. Bắt đầu bằng data flow và sharing inventory

Không thể kiểm soát đầy đủ những đường chia sẻ chưa được ghi nhận. Một hệ thống cần kiểm kê **đường chính** và **đường phụ**.

### Những bề mặt thường gặp

| Bề mặt | Dữ liệu đi qua | Điểm cần kiểm soát |
| --- | --- | --- |
| REST/GraphQL API | Response JSON, nested objects, files | Resource/field/action authz, projection |
| Webhook | Event payload đến đối tác | Recipient/endpoint, schema, retry/DLQ |
| Message broker | Topic, queue, consumer group | Consumer authorization, partition/tenant, retention |
| Export CSV/XLSX/PDF | Báo cáo tải về | Cột, hàng, hidden data, quyền export, TTL |
| Email | Nội dung, attachment, URL | Đúng recipient, forwarding, preview, log |
| SFTP/batch transfer | File nhiều record | Scope, destination, key, TTL, ACK |
| Object storage | Bucket, object, signed URL | Object/version, expiry, ACL, redirect/CDN |
| Shared drive | Folder/document được mời | Guest rights, inheritance, external link |
| ETL/CDC | Raw row và before/after image | Field/row filter, audience, staging |
| BI/dashboard | Dataset, share/public link | Truy vấn nhóm nhỏ, role, download/export |
| OCR/AI | Document, prompt, tool response | Provider approval, payload minimization, log/training |
| RAG | Chunk, embedding, citation | Source ACL, tenant, purpose, scope before prompt |
| Logs/APM | Request/response, errors, telemetry | Không gửi raw token/PII cho collector |
| Test/staging | Snapshot từ production | Synthetic ưu tiên, không copy tùy tiện |
| Backup/archive | Bản sao dữ liệu nhiều nhãn | Quyền restore, retention, không dùng như kho chia sẻ |

### Mỗi sharing entry nên có

- `source_asset_id`, schema và `classification_ref`.
- `data_owner`, processing activity và purpose được phê duyệt.
- `sharing_action`: `view`, `download`, `export`, `share_link`, `webhook`, `send_to_processor`, `publish`.
- Người gửi và **workload identity** thực hiện.
- `recipient_id`, loại bên nhận, môi trường/vùng xử lý, hệ thống đích.
- Các field, bản ghi, độ chi tiết, tần suất và thời gian được phép.
- Kênh bảo vệ, hợp đồng, người phê duyệt, nguồn quyền.
- Dữ liệu có thể đi tiếp tới ai, được lưu ở đâu và bao lâu.
- Cách thu hồi/grant expiry, xử lý bản sao, backup và deletion request.
- Audit/evidence đã thực thi chứ không chỉ cấu hình.

**Không nên suy ra rằng một điểm đến có IP nội bộ thì chia sẻ không còn cần kiểm soát**: điều quan trọng là chủ thể quản trị dữ liệu, quyền truy cập và mục đích sử dụng ở đầu kia.

## 5. Mô hình quyết định quyền chia sẻ

Một quyết định chia sẻ thường cần nhiều chiều cùng thỏa mãn:

```text
ShareDecision = Policy(
  subject, subject_authn, role, relationship,
  source_asset, tenant, compartment, classification,
  requested_action, approved_purpose,
  recipient_identity, destination, region,
  field_set, record_scope, volume, frequency,
  grant_duration, source_version, policy_version
)
```

Không dùng phép “cộng điểm” theo kiểu người gửi có clearance cao thì được bù cho **sai recipient** hoặc **sai tenant**.

### Mô hình quyền

- **RBAC:** vai trò `support_agent` có thể được xem `read_masked` nhưng không tự có `export_original`.
- **ABAC:** kiểm tra label, tenant, purpose, môi trường, MFA, device posture, destination, thời gian.
- **ReBAC:** người gửi có quan hệ với ticket; đối tác được gán đúng đơn; reviewer có quan hệ theo case.
- **Recipient authorization:** bên nhận được phê duyệt cho đúng activity và tập dữ liệu, không chỉ có API key bất kỳ.
- **Data contract:** chỉ field/output version được duyệt mới được xuất.
- **Action separation:** `read`, `share_link`, `download`, `bulk_export`, `publish`, `grant_external_access` là các quyền riêng.

Ví dụ, nhân viên S có thể có `read_case_status` đối với ticket X. Nhưng để gửi status ra vendor còn cần `share_case_status`, vendor V phải được gán và duyệt, đúng scope, field set, contract và điều kiện nơi nhận. **Không nên suy từ “có quyền xem” ra “có quyền chuyển cho bất kỳ ai”.**

### Tình huống deny

| Điều kiện | Quyết định tham khảo |
| --- | --- |
| Tenant A muốn gửi ticket tenant B | `DENY` |
| Có role support nhưng chưa được gán ticket | `DENY` |
| Được đọc masked nhưng cố xuất ảnh raw | `DENY` |
| Vendor chưa được review cho mục đích mới | `DENY/REVIEW` |
| Đích thuộc danh sách duyệt nhưng path/object khác scope | `DENY` |
| Không xác định được classification hoặc recipient | `REVIEW_REQUIRED`; không auto allow |
| Schema payload xuất hiện field mới chưa duyệt | Chặn/không gửi field ngoài contract |
| Đường chia sẻ có hiệu lực và đúng scope | `ALLOW` theo action/TTL được duyệt |
| Sự cố khẩn cấp có quy trình riêng | Xử lý break-glass có scope, audit và hậu kiểm |

“Deny” cần có đường **xin phép đúng thẩm quyền**; kiểm soát tốt không làm tê liệt nghiệp vụ hợp lệ, cũng không mở ngoại lệ vô hạn chỉ vì khó thao tác.

## 6. Vai trò của PEP, PDP, PIP và điểm xuất dữ liệu

- **PEP – Policy Enforcement Point:** chặn hoặc giới hạn tại API, download gateway, export worker, event producer, storage, cloud egress, tool connector.
- **PDP – Policy Decision Point:** đánh giá subject/resource/action/purpose/recipient/context, trả allow/deny/review và điều kiện.
- **PIP – Policy Information Point:** cung cấp role, assignment, classification, tenant, approved recipient, contract, hold và grant status từ nguồn đáng tin.
- **PAP – Policy Administration Point:** nơi quản lý, phê duyệt và version hóa chính sách.

Có thể triển khai bằng IAM/policy engine, backend hoặc nhiều lớp; tên thành phần không bắt buộc theo một framework. Điểm bắt buộc là **mọi đường chuyển dữ liệu thật đều có chặn quyền ở đúng boundary**.

### Sơ đồ kiến trúc

```mermaid
flowchart TD
  USER["Người dùng / workload identity"] --> ENTRY["API / export / sharing request"]
  ENTRY --> PDP{"PDP: subject-resource-action-purpose-recipient?"}
  IAM["IAM / role / JIT grant / case assignment"] --> PDP
  META["Data inventory, label, tenant, source version"] --> PDP
  REG["Recipient/processor registry + transfer contract"] --> PDP
  PDP -- "DENY/REVIEW" --> STOP["Không tạo hoặc phát payload"]
  PDP -- "ALLOW với obligation" --> DATA["Row filter + field projection"]
  DATA --> TRANS["Mask/redact/aggregate theo contract"]
  TRANS --> CHECK["Validate schema, metadata, destination"]
  CHECK --> EGRESS["PEP: API/file/link/webhook egress"]
  EGRESS --> REC["Bên nhận: use controls, retention, deletion"]
  EGRESS --> AUD["Audit metadata; không raw payload"]
  REC --> LIFE["ACK / revoke / return / delete / review"]
```

### Không tin dữ liệu client tự khai

Đừng chấp nhận `tenantId`, `purpose=approved`, `recipientAllowed=true` hay `classification=PUBLIC` từ client như bằng chứng. Server phải xác minh ở registry và chính sách; client chỉ có thể yêu cầu một tập con **nằm trong phạm vi đã được phép**.

### Phòng chống bypass

- Không chỉ ẩn nút chia sẻ tại frontend.
- Không chỉ kiểm tra controller trong khi object URL hoặc export worker tải raw không có PEP.
- Không để admin hạ tầng xem/gửi nội dung vì họ có quyền vận hành database.
- Không dùng một service credential rộng cho mọi external integration.
- Không bỏ qua các đường GraphQL, nested resolver, batch job, webhook retry và error paths.
- Không cache quyết định quyền vĩnh viễn khi case assignment, nhãn, purpose hoặc contract có thể đổi.

## 7. Một workflow approval có kiểm soát

Không phải tất cả lượt chia sẻ đều cần con người duyệt thủ công. Chia sẻ trạng thái đơn cho đối tác đã duyệt theo contract có thể thực hiện tự động; việc gửi tài liệu nhạy cảm cho recipient mới cần review theo rủi ro.

### Luồng approval mẫu

1. **Request:** ai muốn chia sẻ gì, tới recipient nào, mục đích và thời hạn nào?
2. **Resolve authority:** xác thực người yêu cầu, asset scope, tenant, classification, quyền.
3. **Minimize:** chọn field/record/action, format và tần suất cần thiết.
4. **Recipient assessment:** xác minh bên nhận, kênh, mục đích, khả năng lưu, subprocessor, điều kiện chia sẻ.
5. **Risk review:** mức nhạy cảm, public link hay named recipient, bulk volume, vùng, khả năng re-share.
6. **Approval:** owner/reviewer có thẩm quyền; tách người đề nghị và duyệt theo rủi ro.
7. **Grant/contract:** giới hạn resource/action/purpose/recipient/expiry, không cấp quyền rộng lâu dài.
8. **Execute:** PEP kiểm tra lại ở thời điểm thực hiện, tạo output tối thiểu và gửi qua đích xác minh.
9. **Audit:** ghi chính xác ALLOWED, SENT, FAILED, RETRIED, DOWNLOADED, REVOKED theo sự kiện có chứng cứ.
10. **Reconcile:** theo dõi quyền đã thu hồi, bản export, vendor copy, retention và thay đổi nhiệm vụ.

### Mẫu trạng thái

| State | Ý nghĩa |
| --- | --- |
| `REQUESTED` | Có yêu cầu chia sẻ, chưa được duyệt |
| `NEEDS_INFORMATION` | Thiếu source/recipient/purpose/asset scope |
| `UNDER_REVIEW` | Đang đánh giá policy và rủi ro |
| `APPROVED` | Phạm vi được duyệt, chưa có transfer thực |
| `REJECTED` | Không được chia sẻ theo yêu cầu |
| `GRANT_ACTIVE` | Grant tạm có phạm vi/TTL hợp lệ |
| `PREPARING_OUTPUT` | Đang query, mask, tạo file hoặc event |
| `READY_FOR_EGRESS` | Output đã qua schema/recipient checks |
| `SENT` | Đã gửi theo kênh; không chứng minh bên nhận xóa/có mở file |
| `DELIVERED` | Có xác nhận delivery theo giao thức; không chứng minh use/retention |
| `ACCESSED` | Có bằng chứng truy cập qua đường kiểm soát, trong phạm vi biết được |
| `REVOKED` | Quyền/link do hệ thống kiểm soát đã bị thu hồi |
| `DOWNSTREAM_PENDING` | Bản sao hoặc quyết định xóa/trả chưa đối soát |
| `CLOSED_WITH_SCOPE` | Kết thúc theo phạm vi chứng minh và ngoại lệ |

**`APPROVED` ≠ `SENT` ≠ `ACCESSED` ≠ `REVOKED` ≠ `ALL_COPIES_DELETED`.** Mỗi trạng thái có bằng chứng và giới hạn riêng.

### Khi cần phê duyệt độc lập

Ví dụ việc gửi bản scan giấy tờ gốc ra ngoài, export bulk nhiều tenant, chia sẻ tới recipient mới hoặc thay đổi purpose có thể cần **data owner, privacy/security review hoặc four-eyes**, tùy chính sách. Đừng tạo approval chỉ mang tính hình thức (nút “approve” nhưng cấp quyền toàn hệ thống vô hạn).

## 8. Share contract: quy định cụ thể nội dung và quyền

Một contract giúp câu “được phép chia sẻ” trở nên **có thể triển khai, kiểm tra và audit**.

Các phần nên có:

- **Source asset/data category/classification/owner:** biết chính xác dữ liệu nào đang đi.
- **Processing activity/purpose:** vì sao người nhận cần.
- **Recipient identity:** tên hệ thống/partner đã duyệt, contact/owner, môi trường, vùng xử lý.
- **Allowed actions:** `read_masked`, `download_once`, `webhook_receive`, `aggregate_only`; tách export/raw.
- **Field và record scope:** allowlist, schema version, tenant, time window, resource IDs.
- **Transform:** redaction, masking, aggregation, opaque reference nếu có.
- **Frequency/volume:** event-driven hay batch, lượng dữ liệu tối đa theo activity.
- **Protection:** authn/mTLS/TLS, ký request, key management, link TTL và kiểm soát forwarding.
- **Use restrictions:** mục đích của bên nhận, không tái chia sẻ/training ngoài phạm vi, subcontractor controls.
- **Lifecycle:** retention, delete/return, backup/log/subprocessor copies, notification và evidence.
- **Change management:** khi schema, nhãn, recipient, purpose hoặc policy thay đổi phải review lại.
- **Audit/approval:** ai duyệt, contract version và kiểm thử thực tế.

### YAML tham khảo

```yaml
external_sharing_policy:
  policy_id: EXT-CASE-STATUS-EXAMPLE-V1
  status: DRAFT_FOR_REVIEW
  owner_role: support-data-owner
  activity_id: ACT-APPROVED-CASE-NOTIFICATION
  purpose_ref: deliver_verification_status

  source:
    asset_type: verification_result
    classification_ref: CASE-CLASSIFICATION-V2
    tenant_scope: current_authorized_case
    source_version_required: true

  sender:
    workload_ref: approved-verification-notifier
    human_export_allowed: false

  recipient:
    recipient_registry_ref: PARTNER-EXAMPLE-VERIFIED
    environment: production
    purpose_allowlist:
      - process_case_verification_result
    subprocessor_review_ref: PENDING_REVIEW

  action:
    type: webhook_send
    require_destination_approval: true
    require_share_entitlement: true
    require_active_case_relationship: true

  output:
    fields:
      - request_ref
      - verification_status
      - occurred_at
    forbidden_fields:
      - identity_document_image
      - identity_ocr_text
      - customer_full_profile
      - raw_payment_secret
    exclude_unknown_fields: true
    max_scope: one_authorized_case_per_event
    default_link_sharing: disabled

  transport:
    authenticated_destination: required
    protected_channel: required
    redirect_to_unapproved_destination: forbidden
    raw_payload_logging: forbidden

  lifecycle:
    retry_payload_policy_ref: WEBHOOK-RETRY-RETENTION
    partner_retention_policy_ref: PARTNER-CASE-STATUS-RETENTION
    correction_and_deletion_notice_ref: PARTNER-CASE-LIFECYCLE
    copy_reconciliation_required: true

  review:
    data_owner_approval_ref: null
    recipient_assessment_ref: null
    contract_test_ref: null
    egress_test_ref: null
```

Đây là **metadata giả lập**, không phải một chính sách đã được hệ thống IAM/gateway tự động thi hành. `DRAFT_FOR_REVIEW` và các `*_ref: null` cho biết **chưa được phép triển khai production**. Một file YAML chưa trở thành kiểm soát thực tế nếu không có PEP và test.

## 9. Tối thiểu hóa trước khi chia sẻ

**External sharing control** phải phối hợp với **data transfer minimization**: dù recipient hợp lệ, chỉ gửi dữ liệu đủ cho tác vụ.

### Bốn câu hỏi trước mỗi output

1. Có cần chia sẻ **bất kỳ raw data** nào, hay chỉ cần trạng thái/đáp án?
2. Cần **bao nhiêu bản ghi**, tenant, khoảng thời gian, phạm vi dự án?
3. Cần **field nào và độ chi tiết nào**? Có thể masked, aggregate hoặc redacted không?
4. Bên nhận cần **truy cập trong bao lâu**, qua kênh nào và có thể lưu/share lại ra sao?

### Ví dụ

Người xử lý đơn hàng cần biết `verification_status = VERIFIED`. Hệ thống không nên gửi toàn bộ file giấy tờ chỉ vì service xác minh có thể đọc nó.

```json
{
  "requestRef": "REQ-EXAMPLE-104",
  "verificationStatus": "VERIFIED",
  "occurredAt": "2026-11-30T09:30:00+07:00"
}
```

ID tham chiếu vẫn có thể liên kết với con người ở bên nhận. **Trả ít field không tự tạo dữ liệu anonymous**, cũng không cho phép bên nhận dùng ngoài purpose.

### Các cách giảm dữ liệu

- **Projection:** SELECT explicit fields, dùng DTO riêng theo recipient.
- **Row filtering:** tenant, resource, assignment, time window; tránh bulk không cần.
- **Masking/redaction:** loại thông tin dư trước egress; PDF phải kiểm text layer, metadata, object nhúng.
- **Aggregation:** số lượng/tỷ lệ khi không cần dữ liệu cấp cá nhân; đánh giá nhóm nhỏ/differencing.
- **Opaque reference:** gửi tham chiếu thay blob nếu nội dung có thể lấy on-demand đúng quyền.
- **Avoid-transfer:** nếu có thể trả trạng thái từ service đã được phân quyền, không gửi tài liệu tới AI/SaaS khác.

Một DTO nhỏ tạo từ entity nguyên vẹn có thể vẫn làm app load raw field, tạo rủi ro ở log/cache. Kiểm thử nên kiểm tra cả **data-access projection** và **payload cuối cùng**.

## 10. Pseudocode: kiểm tra đúng action, recipient, purpose và resource

Ví dụ dưới đây minh họa service quyết định chia sẻ một kết quả xác minh với đối tác đã duyệt.

```python
def share_case_status(
    caller, case_ref, requested_recipient_ref,
    identity, registry, policy, repo, egress, audit
):
    actor = identity.resolve_verified(caller)
    if actor is None or not actor.active:
        return {"decision": "DENY"}

    # Không tin recipient URL, tenant hay purpose tùy ý do client gửi.
    recipient = registry.get_approved_recipient(requested_recipient_ref)
    if recipient is None or not recipient.active:
        return {"decision": "REVIEW_REQUIRED"}

    case = repo.get_authoritative_case_metadata(case_ref)
    if case is None:
        return {"decision": "DENY_OR_NOT_FOUND"}

    decision = policy.evaluate({
        "actor_ref": actor.id,
        "action": "share_case_status",
        "tenant_ref": case.tenant_ref,
        "asset_ref": case.id,
        "classification_ref": case.classification_ref,
        "relationship_ref": case.assignment_ref,
        "purpose_ref": "ACT-APPROVED-CASE-NOTIFICATION",
        "recipient_ref": recipient.id,
        "contract_version": recipient.contract_version
    })

    if not decision.allowed:
        audit.record_metadata_only(
            actor, case.id, recipient.id, decision.reason_code
        )
        return {"decision": "DENY_OR_REVIEW"}

    # Projection và scope được ràng buộc tại nguồn.
    payload = repo.fetch_approved_case_status(
        case_id=case.id,
        tenant_id=case.tenant_ref,
        allowed_fields=decision.field_allowlist,
        expected_source_revision=case.revision
    )

    if payload is None or not policy.validate_egress_payload(
        decision, payload, recipient
    ):
        return {"decision": "BLOCKED_SCHEMA_OR_REVISION"}

    # Egress client dùng endpoint cố định đã duyệt, không theo URL từ request.
    outcome = egress.send_approved_contract(recipient, payload)
    audit.record_transfer_outcome_metadata(
        actor.id, case.id, recipient.id, outcome
    )
    return {"decision": "ATTEMPTED", "delivery": outcome.status}
```

**Đây là pseudocode**, không giải quyết hết transaction, network retries, idempotency, timeout hoặc mất ACK. Trong hệ thật phải xử lý race giữa approval/source revision và gửi, outbox, refresh authz khi cần, giới hạn dữ liệu ở retry/DLQ, và không khai `DELIVERED` khi chỉ vừa gọi hàm gửi.

### Các lỗi dễ bỏ qua

- **BOLA/IDOR:** biết `case_id` không chứng minh có quyền trên hồ sơ.
- **Cross-tenant:** không tin query param `tenantId` từ người gửi.
- **Mass assignment:** không nhận `shareOriginal=true` hoặc `allowedFields=all` để mở quyền.
- **TOCTOU:** phân công, nhãn hoặc approval thay đổi sau khi tạo job.
- **Open redirect/SSRF:** không cho recipient URL tùy ý, không cho redirect sang host chưa duyệt.
- **Scope drift:** contract cho một case nhưng worker fetch cả tenant.
- **Policy unavailable:** không fallback sang allow rộng nếu service đánh giá quyền bị lỗi.

## 11. Chia sẻ bằng đường dẫn và signed URL

**Share link** thường tiện cho trải nghiệm người dùng nhưng là bề mặt khó kiểm soát nếu URL được chuyển tiếp.

### Các kiểu liên kết

| Kiểu liên kết | Đặc điểm | Rủi ro |
| --- | --- | --- |
| **Named recipient** | Chỉ danh tính được mời | Phải xác minh phiên/role và mối quan hệ |
| **Organization-only** | Người trong miền/tenant cụ thể | Không đủ nếu tài liệu thuộc compartment/project riêng |
| **Anyone with link** | Ai có URL có thể truy cập nếu không thêm lớp auth | Khó kiểm soát forwarding/copy |
| **Signed URL** | Quyền truy cập ký theo object/operation/expiry | URL có thể là bearer credential trong thời hạn còn hiệu lực |
| **One-time link** | Hạn số lần sử dụng theo server state | Link preview/bot có thể tiêu thụ; cần thiết kế phù hợp |
| **Time-limited grant** | Quyền hết hạn hoặc revoke | File tải trước đó không tự mất |

### Điều kiện một share link nên có

- **Tài nguyên cụ thể**: asset ID, object version, không cấp prefix/bucket rộng.
- **Action cụ thể**: view hoặc download, không tự cấp list/upload/delete.
- **Recipient cụ thể** khi dữ liệu nhạy cảm: ưu tiên named identity thay bearer URL công khai.
- **Thời hạn**: theo mục đích/rủi ro, không mặc định “never expires”.
- **MFA hoặc step-up** khi policy yêu cầu.
- **Chống liệt kê**: ID không đoán dễ dàng, không thay authz.
- **Audit**: người tạo, người nhận được phép, resource, thời gian, cấp và truy cập thực tế.
- **Revocation**: cơ chế cắt quyền trước expiry khi nguồn/quan hệ/nhãn đổi.
- **Download restrictions** theo khả năng công nghệ, không hứa ngăn ảnh chụp màn hình hoặc bản offline.
- **Link previews/referrers**: tránh lộ URL token trong analytics, log, trình duyệt hoặc mạng xã hội.

### Signed URL không tự chứng minh need-to-know

Một URL ký có thể cấp truy cập **đúng object** nhưng cho người đang giữ URL tải mà không xác minh danh tính, tùy cách triển khai. Nếu yêu cầu recipient-specific, nên dùng **download gateway kiểm tra phiên và policy tại lúc tải**, thay vì chỉ một URL bearer dài hạn.

### Thu hồi liên kết và bản tải xuống

Thu hồi grant, xóa URL hoặc đổi khóa có thể giảm truy cập trong tương lai, nhưng **không xóa bản file đã được tải hoặc chuyển tiếp**. Với CDN/cache, object versioning và proxy, cần xác minh thời điểm thật sự hết quyền theo kiến trúc. Không ghi `ALL_COPIES_DELETED` sau khi chỉ vô hiệu hóa một URL.

## 12. Chia sẻ qua email và ứng dụng cộng tác

Email có một số rủi ro đặc thù:

- Auto-complete nhầm người nhận hoặc nhóm có thành viên ngoài dự kiến.
- Forwarding, mailing list và shared mailbox mở rộng audience.
- Attachment được tải về và tái gửi không kiểm soát.
- Subject, filename hoặc link preview có thể chứa PII.
- Email gateway, lưu trữ, archive hoặc anti-spam service giữ bản sao.
- Không thể thu hồi mọi bản đã được người nhận đọc dù có tính năng “recall”.

### Các lựa chọn giảm rủi ro

1. Xác định danh sách người nhận cụ thể, không tự cho phép domain chung.
2. Chọn **link truy cập có xác thực và hết hạn** khi phù hợp, thay attachment raw.
3. Chặn export có trường ngoài contract; kiểm tra cả tên file/metadata.
4. Nếu phải gửi file, dùng kênh và mã hóa phù hợp với rủi ro, quản lý secret/khóa độc lập.
5. Áp chia sẻ theo purpose, hạn dùng và quyền gửi tiếp theo điều kiện áp dụng.
6. Ghi audit metadata nhưng không gửi nguyên nội dung vào hệ thống giám sát.
7. Trường hợp cần thông báo đính chính/xóa, theo dõi việc bên nhận đã xử lý trong khả năng thực tế.

**Gửi mã giải mã cùng email/file** có thể phá mục tiêu tách khóa khỏi nội dung. Mã hóa chỉ bảo vệ theo threat model cụ thể; không bù cho việc gửi sai người.

### Các nền tảng chia sẻ file

Kiểm tra permission inheritance từ folder cha, public link, guest invitations, inherited team/group roles, ứng dụng bên thứ ba được cấp quyền đọc thư mục và API token còn hiệu lực. Một file được đặt trong thư mục “private” có thể vẫn lộ qua quyền kế thừa hoặc link cũ.

## 13. CSV, spreadsheet, PDF và export hàng loạt

**Export** là hành động chuyển dữ liệu từ môi trường có thể kiểm soát sang bản file dễ sao chép. Nên tách quyền `view` khỏi `export` và `bulk_export`.

### Những lớp dữ liệu bị bỏ sót

- **CSV/Spreadsheet:** hidden sheet/column, cell comment, formula, named ranges, metadata, dữ liệu trong tab phụ.
- **PDF:** text layer dưới hình che, embedded attachments, annotations, document properties.
- **Ảnh:** EXIF, khuôn mặt, QR code, vị trí hoặc hình nền.
- **ZIP/archive:** file phụ, đường dẫn chứa PII, cấu trúc thư mục.
- **Tên file/object key:** có thể chứa email, số giấy tờ hoặc tên khách hàng.
- **Report metadata:** filter, timestamp, user ID, export job ID có thể giúp liên kết người.
- **Pagination:** API list ít field nhưng endpoint download toàn bộ raw object.

### Kiểm soát quy trình export

```text
Request export
  -> authenticate + resource/tenant/action/recipient policy
  -> purpose và field allowlist
  -> query đúng row/field, volume/window
  -> tạo file trong vùng tạm an toàn
  -> kiểm tra nội dung + metadata + định dạng
  -> đăng ký artifact/version/TTL
  -> phát link hoặc transfer đúng recipient
  -> audit metadata và cleanup/reconciliation
```

Một PDF được “tô đen” mà text layer còn đọc được **chưa phải redaction đạt yêu cầu**. Cần kiểm tra bản output thực. Đối với CSV mở trong công cụ spreadsheet, giá trị có thể bị diễn giải thành công thức; schema/escaping phải phù hợp kênh nhận, không chỉ nhắm mục tiêu privacy.

### Bulk export

Một tài khoản có quyền đọc 100 ticket được phân công không đồng nghĩa có quyền tải **toàn bộ tenant**. Query/worker cần giới hạn resource/tenant, action, volume, rate và thời gian; khi yêu cầu đặc biệt, xét approval và JIT phù hợp.

## 14. API, webhook và service-to-service sharing

Một service gọi API bên ngoài có thể gửi dữ liệu ở quy mô lớn mà không có thao tác của con người trong từng lần. Vì vậy **service identity và contract** quan trọng như quyền người dùng.

### Event chỉ cần dữ liệu tối thiểu

```json
{
  "eventId": "EVT-EXAMPLE-104",
  "eventType": "case.verification.completed",
  "requestRef": "REQ-EXAMPLE-104",
  "verificationStatus": "VERIFIED",
  "occurredAt": "2026-11-30T10:00:00+07:00"
}
```

Không tự nhúng `identity_document_image` hoặc `identity_ocr_text` vào event chỉ vì nguồn có chúng.

### JSON Schema kiểm output

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["eventId", "eventType", "requestRef", "verificationStatus", "occurredAt"],
  "properties": {
    "eventId": {"type": "string"},
    "eventType": {"const": "case.verification.completed"},
    "requestRef": {"type": "string"},
    "verificationStatus": {
      "type": "string",
      "enum": ["VERIFIED", "REJECTED", "REVIEW_REQUIRED"]
    },
    "occurredAt": {"type": "string"}
  }
}
```

`additionalProperties: false` chỉ giúp chặn trường ngoài allowlist **khi validator thực sự được chạy**. Schema không tự chứng minh người nhận được phê duyệt hay record thuộc đúng tenant.

### Thiết kế gửi an toàn

- **Registry recipient:** endpoint được đăng ký và duyệt riêng; không xây URL từ tham số chưa kiểm soát.
- **Authentication:** xác thực workload và recipient, quản lý credential/secret và rotation.
- **Transport protection:** TLS/mTLS/signature theo threat model; không coi TLS là quyền chia sẻ.
- **Payload validation:** schema và field set, không cho phép raw nested object.
- **Idempotency:** `eventId` và dedup, tránh tăng bản sao/ảnh hưởng khi retry.
- **Event order:** source version, consumer không lấy revision cũ ghi đè revision mới.
- **Retry/DLQ:** giữ payload đã giảm dữ liệu, TTL, quyền và cảnh báo backlog.
- **Logging:** request failures không được dump full body/token.
- **Destination change:** DNS/redirect/endpoint migration cần kiểm soát; không tự theo redirect tới host chưa duyệt.
- **Feedback:** delivery ACK khác với việc bên nhận thực sự cập nhật/xóa các bản sao.

### SSRF và external destination

Nếu hệ thống cho người dùng nhập URL webhook, cần kiểm soát **đích truy cập** để tránh bị lợi dụng gọi metadata service, localhost, địa chỉ mạng nội bộ hoặc endpoint chưa duyệt. Không chỉ kiểm tra tên domain bằng một phép so khớp chuỗi rồi tin DNS/redirect luôn không đổi. Cần cơ chế registry, xác minh endpoint và các network egress controls phù hợp.

## 15. Recipient-specific contract và processor/subprocessor

Một đối tác có thể hợp lệ cho **mục đích A** nhưng không được xử lý dữ liệu cho **mục đích B**. Hợp đồng thương mại hoặc chứng nhận bảo mật không tự chứng minh từng field đều cần.

### Kiểm tra trước khi cấp quyền

- **Vai trò bên nhận** trong hoạt động xử lý và trách nhiệm tương ứng.
- **Mục đích được duyệt** và những cách dùng không được phép.
- **Dữ liệu cần nhận**: trường, loại bản ghi, đặc tính nhạy cảm, khối lượng.
- **Người và hệ thống có quyền** phía nhận, kể cả support của vendor.
- **Subprocessor**, vùng xử lý, lưu trữ và chuyển tiếp.
- **Retention**, backup, log, incident response và quy trình xóa/trả.
- **Quyền kiểm tra/đối soát** khi có correction, data subject request hoặc incident.
- **Thay đổi** provider features, subprocessors, region hoặc training defaults.
- **Chứng cứ approval** đúng phiên bản contract.

### Ví dụ OCR vendor

Một processor được phép OCR một ảnh cần thiết trong workflow xác minh không tự được nhận **toàn bộ profile**, lịch sử hỗ trợ hay giấy tờ của những ticket khác. Cũng không tự được phép lưu tài liệu cho training, support sampling hoặc chia sẻ với subprocessor chưa xem xét.

Nếu bản OCR chỉ phục vụ tạo `verification_status`, cần đánh giá việc **xóa/trả input và output tạm** sau mục đích; status có thể được giữ theo policy riêng nếu hợp lệ.

### Xuyên biên giới và yêu cầu pháp lý

Việc chuyển dữ liệu cá nhân hoặc dữ liệu chuyên ngành có thể phụ thuộc các quy định/hợp đồng theo phạm vi lãnh thổ, chủ thể, loại dữ liệu và mục đích. Không có một câu “dùng mTLS là đủ tuân thủ mọi luật”. Bài tập trung vào kỹ thuật kiểm soát; khi có yêu cầu cụ thể phải đối chiếu với người có thẩm quyền và chính sách có hiệu lực.

## 16. Guest identity và cross-tenant access

Tài khoản guest có thể có cùng ứng dụng hoặc nhà cung cấp danh tính nhưng vẫn có **quyền khác user nội bộ**.

### Nguyên tắc guest

- Định danh recipient **rõ ràng**, tránh account dùng chung khó truy trách nhiệm.
- Chỉ cấp **đúng tài nguyên/case/project** có nhu cầu.
- Guest có thể đọc bản masked nhưng không mặc nhiên được export/raw download.
- Quyền có **expiration và review** theo nhiệm vụ/hợp đồng.
- Kiểm tra nhóm lồng nhau, folder inheritance và role scope.
- Không tự cho guest quyền xem tất cả tài liệu cùng nhãn.
- Thu hồi khi nhiệm vụ, hợp đồng hoặc mối quan hệ kết thúc.
- Xem xét bản download/cache và file được guest sao chép ngoài hệ thống.

### Cross-tenant không chỉ là lọc ID

Một người gửi trong tenant A có thể mời người nhận tenant B. Việc cả hai dùng một ứng dụng không có nghĩa dữ liệu được chuyển tự do. Cần kiểm tra **data ownership, resource relationship, purpose, recipient identity, scope/field và policy sharing**. Một URL có ID khó đoán không thay thế row/resource authorization.

Với nhiều tenant cùng dùng vector index hoặc data lake, phải ngăn truy xuất nhầm **chunk, search snippet, facet, aggregate** của tenant khác trước khi chia sẻ hay đưa vào prompt.

## 17. DLP, CASB, SaaS và kiểm soát egress

**Data Loss Prevention (DLP)** có thể giúp phát hiện/chặn dữ liệu mang mẫu nhạy cảm tại email, endpoint, cloud storage hoặc network egress. Tuy nhiên DLP không tự hiểu mục đích nghiệp vụ và không phát hiện đầy đủ mọi dạng dữ liệu.

### Các lớp hỗ trợ

| Lớp | Điểm có thể bảo vệ | Giới hạn |
| --- | --- | --- |
| **Application policy** | Action, resource, purpose, recipient | Cần phủ tất cả đường export/call |
| **Data classification metadata** | Nhãn tài sản, field, tenant/compartment | Metadata có thể thiếu/sai; phải quản trị |
| **DLP content inspection** | Mẫu PII/secret, tài liệu có nhãn | False positives/negatives, định dạng mã hóa hoặc dữ liệu lạ |
| **CASB/SaaS governance** | Cloud app, guest sharing, policy drift | Cần cấu hình và tích hợp đúng |
| **Network egress controls** | Hệ thống/service được gọi ra đích nào | Không tự biết payload có được phép hay không |
| **Endpoint controls** | USB, download, clipboard hoặc upload tùy nền tảng | Không thể bảo đảm ngăn mọi ảnh chụp/offline copy |
| **Storage access gateway** | Download theo resource, user, TTL | File đã tải không tự bị thu hồi |
| **Audit/anomaly detection** | Bulk export, đích lạ, tăng volume | Phát hiện sau sự kiện không thay kiểm soát trước |

Đừng dùng DLP như bộ phận duy nhất quyết định “được phép chia sẻ”; một string giống số định danh có thể là dữ liệu test, một chuỗi hoàn toàn khác có thể là bí mật kinh doanh hoặc thông tin suy luận nhạy cảm. **Policy theo purpose, recipient và asset** phải là nền tảng.

### Shadow sharing

Khi quy trình chính thức quá khó, người dùng có thể chép nội dung vào SaaS cá nhân, chatbot chưa duyệt hoặc gửi email ngoài. Cần cung cấp **đường chia sẻ chính thức an toàn và đủ nhanh**, cùng monitoring/giáo dục phù hợp, thay vì chỉ chặn một cửa rồi bỏ qua các cửa khác.

## 18. AI, OCR và RAG là các điểm chia sẻ bên ngoài

Đưa nội dung vào model provider, agent tool hoặc embedding service có thể là hành vi chia sẻ dù UI gọi đó là “xử lý AI”.

### Những câu hỏi phải kiểm tra

- Provider/endpoint đã được phê duyệt cho purpose này chưa?
- Dữ liệu đầu vào có đúng **field/chunk/đoạn** cần thiết?
- Provider có ghi prompt/response, dùng training/evaluation hay lưu trong log theo cấu hình/hợp đồng không?
- Subprocessors/region/retention có được đánh giá?
- Người yêu cầu có quyền xem dữ liệu nguồn và dùng công cụ tương ứng không?
- Nếu model gọi tool, **tool có kiểm tra authz lại theo caller/resource không**?
- Output, citation và summary có thể lộ dữ liệu ngoài quyền hoặc từ tenant khác không?
- Khi nguồn đổi nhãn/xóa/thu hồi, có thể reindex/invalidate caches và kiểm soát output nào?

### Luồng RAG đúng về nguyên tắc

```mermaid
flowchart TD
  SRC["Nguồn + nhãn + tenant + ACL + source version"] --> INDEX["Chunk/embedding + lineage"]
  USER["Người hỏi/workflow đã xác thực"] --> AUTH["Purpose + action + resource authorization"]
  AUTH --> RET["Retrieve trong scope được phép"]
  INDEX --> RET
  RET --> CHECK{"Mỗi chunk/source còn đúng quyền?"}
  CHECK -- "Không / thiếu metadata" --> DENY["Không đưa vào prompt"]
  CHECK -- "Có" --> MIN["Chọn ít đoạn, redaction khi cần"]
  MIN --> RECIP{"Provider/destination được duyệt?"}
  RECIP -- "Không" --> DENY
  RECIP -- "Có" --> LLM["Model provider qua approved egress"]
  LLM --> OUT["Kiểm tra answer/citation/recipient"]
  OUT --> CACHE["Cache theo tenant, caller, source ACL/version"]
  SRC --> REVOKE["Đổi nhãn, thu hồi, xóa"]
  REVOKE --> INDEX
  REVOKE --> CACHE
```

**Không đưa chunk ngoài quyền vào prompt rồi yêu cầu model “không tiết lộ”.** Dữ liệu đã vượt trust boundary trước khi model tạo câu trả lời. Trích xuất một summary ít câu không tự làm dữ liệu vô danh, còn embedding có thể mang rủi ro liên kết/suy luận.

### Không cần model thì không gửi

Nếu câu hỏi chỉ cần trạng thái ticket, query `verification_status` đúng quyền và trả kết quả trực tiếp có thể giảm một điểm chuyển dữ liệu tới provider. Việc tránh transfer hoàn toàn thường tốt hơn chỉ giảm kích thước prompt.

## 19. Re-sharing và onward transfer

Bên nhận có thể lưu, sử dụng hoặc chia sẻ tiếp dữ liệu, tạo thành **chuỗi xử lý nhiều tầng**. Một approval đầu tiên không tự cấp phép toàn bộ chuỗi.

Ví dụ:

```text
Source service
   -> approved processor A
      -> subprocessor B
         -> logging/storage provider C
            -> support/export tools
```

Cần làm rõ:

- Đối tác có được dùng subprocessor B không, mục đích và dữ liệu nào?
- Việc chuyển tiếp có cần thông báo/phê duyệt theo contract?
- Có giới hạn vùng xử lý, nhân viên support, thời gian lưu và sử dụng tiếp?
- B có được gửi dữ liệu sang C hoặc dùng cho training không?
- Khi nguồn sửa hoặc xóa dữ liệu, A truyền yêu cầu tới B/C và cung cấp bằng chứng ra sao?
- Nếu một bản đã chuyển không thể thu hồi, ai chịu trách nhiệm xử lý và thông báo?

**Kỹ thuật chia sẻ tối thiểu ở nguồn** vẫn cần đi kèm governance downstream. Một contract cấm forwarding mà không có khả năng kiểm tra/đối soát không bảo đảm dữ liệu không bị chuyển tiếp; báo cáo phải nêu rõ giới hạn thực tế.

## 20. Thu hồi quyền: revoke không đồng nghĩa xóa dữ liệu

Có nhiều đối tượng có thể thu hồi:

| Đối tượng | Có thể làm | Không tự bảo đảm |
| --- | --- | --- |
| Guest IAM grant | Cắt quyền đăng nhập/đọc sau thời điểm hiệu lực | Xóa file đã tải trước đó |
| Share link/token | Vô hiệu hóa đường truy cập trực tuyến | Xóa proxy cache và offline copy trong mọi trường hợp |
| Signed URL | Hết hạn theo TTL hoặc cơ chế chặn/thu hồi hỗ trợ | Tức thời ngăn mọi request nếu backend/CDN cache chưa đồng bộ |
| API key của processor | Ngừng lời gọi API tiếp theo | Bên nhận đã lưu dữ liệu không còn giữ |
| Webhook subscription | Ngừng phát event mới | Consumer đã nhận bản trước |
| Export job | Hủy hoặc chặn file mới | File đã gửi cho người nhận bị xóa |
| Source ACL | Ngăn truy vấn nguồn và re-fetch | Search/RAG/BI cache đã cập nhật ngay |
| Contract/approval | Ngừng hoạt động được cho phép về mặt quản trị | Mọi PEP đã nhận policy mới |

### Sự kiện kích hoạt review hoặc revoke

- Ticket hoàn tất, phân công đổi hoặc quan hệ công việc kết thúc.
- Hợp đồng/vendor approval hết hiệu lực.
- Nhãn tài sản được nâng, source ACL thay đổi hoặc dữ liệu bị xác định nhạy cảm hơn.
- Người dùng yêu cầu xử lý quyền/xóa hợp lệ.
- Recipient bị vô hiệu hóa, credential lộ hoặc integration bị compromise.
- Purpose không còn hoặc bị thay bằng mục đích khác.
- File export/link hết hạn; policy retention yêu cầu cleanup.
- Phát hiện dữ liệu đã chia sẻ quá phạm vi.

### Đồng bộ quyền không phải tức thời

Cache policy, CDN, session, link, long-running job, queue và consumer có thể sử dụng trạng thái cũ. Với hoạt động rủi ro cao, nên **kiểm tra quyền lại ở thời điểm egress/download**, sử dụng version và điều kiện thất bại an toàn. Khi không thể đảm bảo thu hồi tức thời, phải thiết kế TTL ngắn, phạm vi hẹp và thông tin về giới hạn kỹ thuật.

## 21. Retention, sửa/xóa và những bản copy sau chia sẻ

Chia sẻ dữ liệu không dừng ở response `200 OK`. Bên nhận có thể lưu:

- Bản nguồn đã giải mã.
- Cache, replica, data warehouse, search index.
- File export, screenshot, email attachment.
- Request/response log, error trace, DLQ/retry.
- Backup/immutable archive.
- OCR text, AI summary, embedding hoặc model prompt cache.
- Dữ liệu gửi tiếp tới subprocessor.

### Mỗi bản sao có chính sách riêng

**Retention ở source** và **retention ở recipient** có thể khác do purpose và nghĩa vụ, nhưng không thể mặc định bên nhận được giữ vô thời hạn. Share contract cần mô tả quyền, thời hạn, yêu cầu xóa/trả, correction notice và các bản sao đặc biệt.

### Khi source bị sửa hoặc xóa

- Xác định recipient nào đã nhận source/version nào.
- Gửi correction/deletion notice qua kênh được phép khi phù hợp.
- Ngừng phát lại bản cũ từ outbox/retry/CDC và cache.
- Rà soát index, BI, RAG, exports và backup theo lineage.
- Theo dõi `PENDING`, `ACKED`, `FAILED`, `EXCEPTION`.
- Không ghi “all copies erased” khi chỉ xác nhận primary object.

### Xóa và nghĩa vụ lưu

Một số dữ liệu vẫn phải được giữ theo nghĩa vụ áp dụng nhưng người hỗ trợ/đối tác không còn cần quyền truy cập. **Hạn chế quyền và xóa là hai quyết định khác nhau.** Không tự xóa dữ liệu cần thiết cho đối soát hợp lệ, cũng không giữ mọi bản tạm/log vì bản chính có nghĩa vụ lưu.

### Restore

Nếu backup chứa policy/ACL cũ hoặc bản export đã bị thu hồi, runbook restore phải **áp lại current classification, access decisions, revocations, retention/deletion** trước khi mở lại endpoint chia sẻ. Không để restore làm bật public link hay tái phát raw webhook.

## 22. Audit external sharing không sao chép payload

Audit cần giải thích quyết định và hoạt động thật, nhưng **không biến log thành kho dữ liệu thứ hai**.

### Metadata cần thiết

| Trường | Mục đích |
| --- | --- |
| `event_id` | Dedup/truy vết |
| `actor_ref` / `workload_ref` | Ai khởi tạo/thực thi |
| `source_asset_ref` / `source_version` | Tài sản đã chia sẻ |
| `classification_ref` | Nhãn/policy liên quan |
| `action` / `purpose_ref` | Hành động và mục đích |
| `recipient_ref` / `destination_ref` | Đích thực tế |
| `contract_ref` / `field_set_version` | Tập nội dung được duyệt |
| `scope_ref` | Tenant/resource/window; tránh raw identifier |
| `decision` / `reason_code` | Allow/deny/review |
| `outcome` | Sent/delivered/accessed/revoked/error, đúng bằng chứng |
| `correlation_ref` | Liên kết workflow/sự cố |
| `retention_policy_ref` | Vòng đời audit |
| `copy_reconciliation_state` | Bản downstream chưa xác minh |

### YAML event minh họa

```yaml
external_share_audit:
  event_id: SHARE-EXAMPLE-001
  occurred_at: "2026-11-30T10:15:00+07:00"
  actor_ref: WORKLOAD-APPROVED-NOTIFIER
  source_asset_ref: CASE-EXAMPLE-104
  source_version: 13
  classification_ref: CASE-RESTRICTED-V2

  request:
    action: webhook_send
    activity_ref: ACT-APPROVED-CASE-NOTIFICATION
    recipient_ref: PARTNER-EXAMPLE-VERIFIED
    contract_ref: EXT-CASE-STATUS-EXAMPLE-V1
    field_set_version: 1
    tenant_scope_ref: TENANT-EXAMPLE-A

  authorization:
    policy_version: EXTERNAL-SHARE-POLICY-V3
    decision: ALLOW
    reason_code: RECIPIENT_AND_SCOPE_APPROVED

  delivery:
    outcome: DELIVERED
    correlation_id: CORR-EXAMPLE-104
    recipient_data_reconciliation: PENDING

  privacy:
    raw_document_logged: false
    raw_ocr_text_logged: false
    raw_token_logged: false
    audit_retention_policy_ref: SHARE-AUDIT-RETENTION
```

`DELIVERED` ở đây **chỉ là ví dụ trạng thái giả** theo giả định có xác nhận delivery; không chứng minh đối tác đã sử dụng đúng, xóa dữ liệu, hoặc mọi subprocessor đều đồng bộ. `actor_ref`, `asset_ref` và metadata hoạt động cũng có thể liên quan tới cá nhân, nên audit cần quyền, retention và bảo vệ tính toàn vẹn riêng.

### Không log raw khi lỗi

Khi `POST` bị lỗi, tránh ghi nguyên `Authorization` header, body, file, prompt hoặc OCR text trong trace. Dùng HTTP status class, recipient ref, correlation ID, retry count và reason code đã được kiểm soát. Nếu investigation thật sự cần dữ liệu gốc, phải có workflow riêng có scope/thời hạn và người duyệt tương ứng.

## 23. Metrics và tín hiệu cảnh báo

| Chỉ số | Giá trị sử dụng |
| --- | --- |
| `external_share_contract_coverage` | Bao nhiêu luồng có owner/purpose/recipient/field contract |
| `unapproved_recipient_attempts` | Đích chưa duyệt hoặc bị thay đổi |
| `external_link_exposure_count` | Public/anyone links với dữ liệu không phù hợp |
| `share_grants_without_expiry` | Grant thiếu thời hạn hay review |
| `bulk_export_volume_by_role` | Tăng đột biến export theo role/tenant |
| `share_action_policy_denies` | Yêu cầu đọc được nhưng không được export/share |
| `unexpected_payload_fields` | Schema drift làm lộ field mới |
| `cross_tenant_share_denials` | Tình huống sai scope tenant |
| `stale_policy_at_egress` | Worker/job dùng quyết định cũ sau revoke |
| `revocation_propagation_lag` | Từ quyết định revoke tới enforcement tại các PEP |
| `signed_url_access_after_expiry` | Đường truy cập vẫn mở ngoài thời gian cho phép |
| `dlq_payload_age` | Bản retry còn chứa dữ liệu quá thời gian cần |
| `recipient_deletion_ack_pending` | Bên nhận chưa đối soát xóa/trả |
| `processor_change_reviews_due` | Vendor thay đổi scope/region/subprocessor chưa review |
| `ai_provider_unapproved_egress` | Tool/model call ra provider sai phạm vi |
| `raw_sensitive_payload_in_logs` | Bản raw lọt vào telemetry |
| `restored_old_grants` | Restore làm sống lại link/ACL/contract cũ |

Chỉ số là **tín hiệu**, không tự chứng minh vi phạm hay tuân thủ. Một team có ít cảnh báo có thể do chưa giám sát đủ; một luồng dữ liệu được dùng thường xuyên vẫn có thể sai purpose. Không dùng monitoring để thu toàn bộ nội dung giao dịch chỉ nhằm phát hiện leak.

## 24. Kiểm thử end-to-end: từ UI tới bên nhận

Nên dùng **dữ liệu giả và tài khoản test**, bao gồm happy path, đường vòng, sai người nhận, cạnh tranh và sự cố.

| Tình huống | Kỳ vọng |
| --- | --- |
| Nhân viên đúng ticket xem status | Cho xem field tối thiểu theo role/relationship |
| Cùng nhân viên tạo link public cho ảnh giấy tờ | `DENY` nếu policy không cho phép |
| User có `read_masked` nhưng gọi `export_original` | `DENY` tại API và storage |
| Account tenant A muốn share file tenant B | `DENY`, tránh lộ metadata |
| Người không có assignment nhưng role hỗ trợ | Không có quyền tạo share grant |
| Recipient hợp lệ nhưng contract chỉ cho status | Payload không chứa raw identity/PII dư |
| Recipient chưa duyệt hoặc đổi URL sang đích khác | `DENY/REVIEW` trước egress |
| Approval mới ở trạng thái `REQUESTED` | Không tạo link/transfer được |
| Approval đã hết hạn trước lúc job chạy | Re-evaluate, không dùng grant cũ |
| Client gửi `purpose=approved`, `shareAll=true` | Không tự mở scope |
| Webhook payload thêm `identity_ocr_text` sau schema update | Validator/gateway chặn field ngoài contract |
| Event được gửi lại do mất ACK | Consumer idempotent, không thêm nội dung dữ liệu |
| Retry/DLQ lưu raw entity | Test thất bại; chỉ giữ payload đã giảm và TTL |
| GraphQL nested resolver bỏ field-level policy | Chặn ở resolver/data access |
| Signed URL thuộc object khác hoặc version cũ | Không mở quyền ngoài scope |
| Signed URL hết hạn nhưng cache/CDN còn phục vụ | Test phát hiện đường truy cập tồn tại, khắc phục theo policy |
| Anyone-link bị chuyển tiếp sang user chưa được phép | Không được truy cập với tài liệu yêu cầu named recipient |
| Guest hết hợp đồng nhưng còn group permission | Revoke/review và test quyền thực |
| File CSV có hidden column chứa số giấy tờ | Kiểm tra output thật, không phát hành |
| PDF bị che hình nhưng text layer còn | Redaction validation thất bại |
| Email chọn nhầm external recipient | Warning/approval/block theo policy; không tự gửi |
| Share-link chứa token trong analytics/referrer log | Sanitization test phát hiện |
| Vendor OCR được duyệt nhưng dùng input cho training ngoài contract | Không cho phép theo điều kiện xử lý; cần kiểm tra vendor settings/agreement |
| Service account chỉ cần status đọc cả bảng identity | Quyền/repository query bị giới hạn |
| RAG lấy chunk của tenant khác rồi đưa vào prompt | Chặn trước model call |
| Model tool call cố lấy ID ngoài quyền user | Tool tự kiểm tra authz |
| DLP phát hiện mẫu ID giả trong fixture | Review false positive, không mở allowlist quá rộng |
| Data source đổi từ INTERNAL sang RESTRICTED | Re-evaluate grant, link, egress và derived |
| User revoke share nhưng job đang chạy | Kiểm tra policy/revision tại điểm gửi, chặn khi cần |
| Backup restore làm xuất hiện grant/link cũ | Phục hồi phải reconcile trước serving |
| Processor chưa xác nhận xóa các bản đã chia sẻ | Giữ `DOWNSTREAM_PENDING`, không báo hoàn tất toàn bộ |
| File tải xuống trước revoke | Ghi giới hạn thu hồi; không tự khẳng định file mất |
| Truy vấn báo cáo nhóm nhỏ gửi ra ngoài | Disclosure-risk review; không coi aggregate tự anonymous |
| Webhook URL trỏ tới localhost/metadata endpoint | Egress validation/network policy chặn |
| Recipient không tồn tại trong registry | Fail-safe, không cho client tạo đích tùy ý |
| Policy engine lỗi | Không chuyển sang allow-all; hành vi an toàn theo rủi ro |

### Assertion mô tả

```text
GIVEN nhân viên được giao ticket X thuộc tenant A
 AND không có quyền share_raw_document
WHEN tạo link download ảnh định danh của ticket X
THEN grant không được tạo
 AND object gateway không cho download qua đường trực tiếp

GIVEN webhook contract V1 chỉ cho 3 trường
WHEN source entity được thêm trường identityOcrText
THEN serialized payload vẫn đúng 3 trường
 AND schema contract test phát hiện nếu producer thêm trường khác

GIVEN contract/recipient bị revoke trước khi export job thực thi
WHEN worker chuẩn bị gửi dữ liệu
THEN worker đánh giá lại authorization và từ chối
 AND audit phân biệt request accepted với transfer denied

GIVEN source A được chia sẻ cho vendor V
WHEN source bị xóa theo retention hợp lệ
THEN hệ thống cập nhật trạng thái downstream follow-up
 AND chỉ ghi COMPLETED_WITH_SCOPE khi có bằng chứng phù hợp
```

Không chỉ test UI. Cần kiểm tra direct API, job nền, export, storage gateway, message broker, GraphQL, email/share link và provider integration. Một unit test đánh giá `hasRole('support')` chưa chứng minh người đó có quyền chia sẻ đúng file, đúng tenant, đúng recipient.

## 25. Sự cố chia sẻ sai phạm vi

Ví dụ operator vô tình gửi CSV chứa email và OCR text cho recipient không được phép. Cách xử lý phải tập trung **giảm tiếp tục phơi lộ và đối soát**, không mặc định một nút revoke là đã xóa hết.

### Quy trình tham khảo

1. **Phát hiện và xác minh:** dữ liệu nào, nhãn gì, nguồn nào, ai gửi, recipient nào, lúc nào?
2. **Chặn tiếp tục:** dừng job/link/credential/endpoint liên quan trong phạm vi hợp lệ.
3. **Giữ bằng chứng tối thiểu:** event ID, contract, actor, file version, recipient; tránh tạo thêm bản raw.
4. **Xác định tác động:** đã gửi, delivered, opened, downloaded, forwarded, copied, processed ra sao?
5. **Yêu cầu bên nhận hạn chế, xóa/trả hoặc xác nhận xử lý** theo quy trình và điều kiện áp dụng.
6. **Đánh giá các đích thứ cấp:** email archive, cache, DLQ, backup, SaaS log, processor/subprocessor.
7. **Phối hợp security/privacy/legal khi cần** về nghĩa vụ xử lý, thông báo và lưu chứng cứ.
8. **Khắc phục nguyên nhân:** policy, tenant filter, schema, guest grants, recipient validation, export design.
9. **Kiểm thử regression** và cập nhật inventory/monitoring.
10. **Báo cáo phạm vi đã xác minh:** nơi nào đã revoke, nơi nào đã xóa, nơi nào pending/không thể xác minh.

Không tự khẳng định đây là một loại vi phạm pháp lý cụ thể hoặc phải thông báo theo hạn định nhất định khi chưa xác định phạm vi luật, dữ liệu và sự kiện. Quy trình kỹ thuật cần hỗ trợ những quyết định có thẩm quyền.

### Phân biệt các kết quả

- **TRANSFER_BLOCKED:** payload không rời hệ thống theo đường đang kiểm tra.
- **TRANSFER_SENT:** đã phát đi; không chắc bên nhận đã nhận.
- **DELIVERED:** hệ thống có xác nhận delivery theo giao thức.
- **ONLINE_ACCESS_REVOKED:** quyền trực tuyến bị cắt trong phạm vi kiểm chứng.
- **RECIPIENT_DELETE_CONFIRMED:** nhận bằng chứng tương ứng từ bên nhận, cần xác minh scope.
- **DOWNSTREAM_PENDING:** vẫn còn nơi chưa có trạng thái cuối.
- **CLOSED_WITH_LIMITATIONS:** hoàn tất công việc đã xác minh, ghi những giới hạn còn lại.

## 26. Lộ trình triển khai và rà soát định kỳ

Một tổ chức có nhiều share links, export jobs và SaaS integrations cũ không nên chỉ đặt một cờ “block external” rồi coi là xong.

### Các bước

1. **Inventory:** liệt kê API, partner, guest, external link, webhook, export, shared drive, AI, BI, processor, log và test.
2. **Gắn nhãn và owner:** asset, data category, classification, tenant/compartment, purpose, retention.
3. **Phân nhóm luồng:** tự động theo contract đã duyệt, cần manual review, không được phép.
4. **Xác định recipient registry:** ai sở hữu endpoint, môi trường, khu vực, hợp đồng và quyền dùng lại.
5. **Thiết kế policy:** subject/resource/action/recipient/purpose/field/row/time/version; tránh cấp quyền share dựa role chung.
6. **Thêm enforcement trước egress:** backend/query, file generator, storage, message producer, cloud connector và tool.
7. **Thiết kế output contract:** field allowlist, masked projection, size/window, schema version.
8. **Kiểm soát link/export:** named recipient, grant TTL, preview/signed URL scope, cleanup.
9. **Kiểm thử:** cross-tenant, external URL, BOLA, bulk export, PII in file metadata, retries, stale policy, RAG.
10. **Migration consumer hợp lệ:** version contract, thông báo thay đổi và ngày tắt đường raw.
11. **Rà dữ liệu đã chia sẻ:** vendor copies, reports, link, logging, backup và retention.
12. **Continuous review:** khi nhãn, purpose, recipient, nhân viên, hợp đồng hoặc schema thay đổi.

### Chuyển từ raw webhook sang event tối thiểu

- Đo field thực sự được consumer dùng, theo mục đích được phép.
- Tạo event version mới với allowlist và destination fixed.
- Test đầu ra trong môi trường dùng synthetic data.
- Chuyển consumer theo version và kiểm tra kết quả nghiệp vụ.
- Giới hạn quyền producer/service identity và tắt event raw cũ.
- Đánh giá DLQ/backlog/replay và bản raw lịch sử theo retention.
- Theo dõi lỗi và drift sau khi rollout.

**Backward compatibility không phải lý do giữ raw transfer mãi mãi.** Nếu consumer đòi field ngoài purpose, cần review và thiết kế lại thay vì giữ quyền rộng không thời hạn.

## 27. Những lỗi thiết kế thường gặp

1. **Coi quyền đọc là quyền chia sẻ:** `read` tự mở `export` hoặc `share_link`.
2. **Chỉ khóa nút trên UI:** API/job/storage URL vẫn cho tải raw.
3. **Tài khoản admin được xem mọi hồ sơ:** khả năng vận hành bị dùng thay quyền nội dung.
4. **Phê duyệt theo tên miền email chung:** không xác minh người nhận cụ thể.
5. **Mọi file có anyone-with-link mặc định:** khó kiểm soát forwarded URL.
6. **Signed URL lâu hạn không cần danh tính:** bearer URL có thể bị lộ hoặc chuyển tiếp.
7. **Chỉ kiểm label:** cùng nhãn nhưng khác tenant/project vẫn bị chia sẻ.
8. **Tin client-supplied purpose/recipient/tenant:** có thể bị giả mạo.
9. **Không tách export và view:** mass export từ role chỉ được xem masked.
10. **Share contract thiếu field allowlist:** serializer tự thêm trường khi entity đổi.
11. **Dùng SELECT * cho đối tác:** tải và phát dữ liệu ngoài nhu cầu.
12. **Không xét nơi nhận/training settings của AI:** gửi raw prompt ngoài mục đích.
13. **RAG filter sau khi đã đưa chunk vào model:** dữ liệu đã vượt boundary.
14. **Không kiểm input link trong logging:** URL token lộ trong referrer/APM.
15. **Không kiểm tra PDF text layer, hidden sheets:** redaction chỉ ở vẻ ngoài.
16. **DLP được coi là đầy đủ:** bỏ qua purpose, data context và false negatives.
17. **Chia sẻ cho vendor đã có chứng nhận rồi giữ lâu vô hạn:** retention và mục đích vẫn cần giới hạn.
18. **Webhook URL do client nhập trực tiếp:** nguy cơ SSRF và gửi sai destination.
19. **Không xử lý redirect/DNS/endpoint changes:** allowlist có thể không bảo vệ đúng đích.
20. **Event retry/DLQ chứa full body:** tạo thêm kho dữ liệu nhạy cảm.
21. **Guest không có expiration/review:** quyền kéo dài sau dự án.
22. **Copy production sang staging để demo:** mở ranh giới chia sẻ ngoài purpose.
23. **Không phân biệt approved và sent:** dashboard báo dữ liệu đã được gửi khi job chưa chạy.
24. **Không phân biệt revoked và deleted:** giả định URL hết hạn làm mất mọi file đã tải.
25. **Không có lineage/copy inventory:** không biết processor/BI/RAG nào đã nhận.
26. **Không cập nhật sau source reclassification:** link cũ vẫn có quyền.
27. **Bỏ qua cross-tenant khi join BI:** thống kê sai audience hoặc có khả năng suy luận.
28. **Audit chứa raw PII/token:** log trở thành bản sao rủi ro.
29. **Incident response chỉ revoke link:** bỏ qua email, offline copies, vendor backup.
30. **Restore mở lại share grants đã thu hồi:** dữ liệu cũ lại được phát.
31. **Không version contract/policy:** không thể giải thích quyết định theo thời điểm.
32. **Không có đường approval hợp lệ:** người dùng tìm cách dùng shadow SaaS.
33. **Coi mã hóa là minimization:** payload dư vẫn tới recipient có khóa.
34. **Chia sẻ dữ liệu để “phòng khi cần”** mà chưa xác định purpose và retention.
35. **Không kiểm tra processor onward transfer:** subprocessor tự nhận nội dung ngoài scope.

## 28. Bài thực hành tổng hợp: bảo vệ các điểm chia sẻ của nền tảng hỗ trợ

Một doanh nghiệp quản lý hồ sơ hỗ trợ, đơn hàng, xác minh định danh và báo cáo. Tài sản gồm:

- **A – Ticket:** `case_id`, trạng thái, người được phân công, tenant, nội dung trao đổi.
- **B – Ảnh giấy tờ:** tài liệu chỉ dùng cho một workflow xác minh đặc biệt.
- **C – OCR text:** bản trích xuất từ B, có thể chứa dữ liệu định danh.
- **D – `verification_status`:** kết quả cần dùng ở bước nghiệp vụ tiếp theo.
- **E – Order:** mã đơn, trạng thái, thông tin giao nhận theo mục đích.
- **F – BI report:** thống kê số ticket/đơn theo tuần.
- **G – RAG index:** chunk từ A/C, một số chunk thiếu ACL/tenant.
- **H – Log/backup/test:** raw webhook log, snapshot và test data.
- **I – Shared storage/export:** các CSV, PDF và share links đã tạo.
- **J – Processors:** đối tác OCR, giao hàng và một SaaS chăm sóc khách hàng.

Các tình huống:

1. Nhân viên support S thuộc tenant X được phân công CASE-X, có quyền `read_masked`.
2. S tạo share link công khai cho B để “nhờ đồng nghiệp xem”.
3. Đối tác giao hàng V chỉ cần trạng thái đơn và một số thông tin giao nhận nhưng webhook hiện gửi cả A, B và C.
4. Nhóm BI chỉ cần F nhưng export job đang copy raw A+C sang warehouse và giữ nhiều phiên bản.
5. API chấp nhận `recipientUrl` từ client, không kiểm tra redirect hoặc target network.
6. Model provider chưa được review nhận toàn bộ ticket và OCR text để trả lời “hồ sơ xong chưa?”.
7. Một guest đã kết thúc hợp đồng vẫn có quyền download CSV trong I.
8. Một processor nhận correction notice nhưng chưa xác nhận xóa bản trước đó; backup vẫn chứa event raw.
9. Source B được nâng nhãn, song signed URL cũ vẫn tải được.
10. Một nhân viên có clearance cao muốn export toàn bộ tenant nhưng không có use case cụ thể.

### Nhiệm vụ

1. Lập **sharing inventory**: source, sender, recipient, purpose, nhãn, tenant, field/row scope, action, kênh, TTL và bản sao.
2. Xác định điểm nào **DENY**, **REVIEW** hoặc có thể **ALLOW** khi có contract/phân quyền.
3. Thiết kế **RBAC/ABAC/ReBAC và PEP/PDP** cho `share_link`, `webhook_send`, `bulk_export` và `rag_retrieve`.
4. Chọn payload tối thiểu cho V và một kết quả đúng quyền cho S, giải thích vì sao S không cần B/C.
5. Thiết kế guest grant và signed URL với identity, resource, operation, expiry, revocation, audit.
6. Thiết kế recipient registry và bảo vệ URL/redirect/SSRF.
7. Viết contract YAML cho webhook status, có field allowlist, purpose, recipient và retention.
8. Mô tả cách chặn G thiếu ACL trước retrieval, không dùng prompt để che quyền.
9. Đề xuất test matrix gồm ba test dương, sáu test âm, hai test về revocation/restore và một test onward transfer.
10. Thiết kế incident response và đối soát I/J/H sau khi phát hiện chia sẻ dư.

### Gợi ý hướng giải

| Tình huống | Quyết định gợi ý | Điều kiện |
| --- | --- | --- |
| S xem CASE-X | Có thể `ALLOW_MASKED` | Đúng tenant, assignment, purpose và field |
| S tạo public link cho B | `DENY` | Quyền xem không cấp raw share; tài liệu nhạy cảm |
| Webhook giao hàng V | Chỉ `ALLOW` qua contract phù hợp | Trạng thái và trường giao nhận thực sự cần, đúng đơn |
| BI lấy F | Có thể `ALLOW_AGGREGATE` | Giảm trường, kiểm tra nhóm nhỏ, purpose và quyền |
| Export raw A+C sang warehouse | `DENY/REVIEW` | Vượt mục đích phân tích được mô tả |
| API nhận recipientUrl tùy ý | `DENY` | Dùng registry, egress validation, network controls |
| AI provider nhận A+C chưa duyệt | `DENY/REVIEW` | Có thể trả status trực tiếp, không cần model |
| Guest còn link sau hợp đồng | `REVOKE/REVIEW` | Thu hồi, xác minh link/cache và file đã tải |
| Processor chưa xác nhận xóa | `DOWNSTREAM_PENDING` | Không báo xóa hoàn tất toàn bộ |
| URL còn tải B sau khi nâng nhãn | Chặn/thu hồi và test gateway | Không dựa vào expiry dài hạn |
| Clearance cao muốn export toàn tenant | `DENY/REVIEW` | Cần purpose, scope và action riêng |

**Test dương:** S xem status masked đúng CASE-X; V nhận event tối thiểu qua contract đã duyệt; BI xem report aggregate đúng scope.

**Test âm:** S tạo public raw link; tenant Y tải CASE-X; vendor V nhận OCR text; unapproved recipient URL đi tới địa chỉ nội bộ; guest hết hạn tải CSV; RAG trả chunk không có ACL; model chưa duyệt nhận prompt raw; export job truyền toàn bộ tenant ngoài use case.

**Test revocation:** nâng nhãn B thì đường signed URL/guest gateway không còn cho phép theo policy; revoke hợp đồng thì worker đang chạy không phát transfer mới ngoài quyền. **Test restore:** snapshot cũ không làm sống lại ACL/link/export đã thu hồi. **Test onward transfer:** processor không được đưa dữ liệu cho subprocessor chưa qua review.

### Câu hỏi tự kiểm tra

- Một nhân viên được xem ticket có đương nhiên được tải/gửi bản gốc cho người ngoài không?
- TLS/mTLS có chứng minh recipient được phép nhận mọi field không?
- Một URL ký có hạn dùng ngắn có tự ràng buộc người sử dụng với đúng danh tính không?
- Một file đã tải có tự biến mất khi grant bị thu hồi không?
- Chỉ giấu nút share ở UI có ngăn direct API/export worker không?
- Người có clearance cao có tự được share mọi dữ liệu cùng nhãn không?
- Một vendor đã được duyệt cho OCR có tự được dùng input để training AI không?
- Dữ liệu đã được reindex thành embedding có mặc nhiên được đưa ra provider không?
- Một audit event `DELIVERED` có chứng minh processor đã xóa mọi bản sao không?

**Cả chín câu trả lời đều là không.** External sharing phải được quyết định **theo tài nguyên, hành động, purpose, người nhận và đích, mức dữ liệu, thời hạn và trách nhiệm downstream**, không chỉ theo role hay đường truyền có mã hóa.

## Ghi nhớ

**External sharing control là kiểm soát có thể thực thi đối với mọi lần dữ liệu rời ranh giới truy cập đã được duyệt.** Quyền đọc không tự tạo quyền chia sẻ; nhãn dữ liệu, tenant, quan hệ công việc, purpose, action, recipient, destination và output contract phải được xem xét **cùng nhau**. Hệ thống cần đặt **PEP ở API, export, file/link, event và provider egress**, giảm field và record **trước khi gửi**, dùng approval/JIT và grant có phạm vi/thời hạn, kiểm tra guest/signed URL, giám sát DLP như một lớp hỗ trợ, audit metadata không raw và quản trị **retention, revocation, correction/deletion, cache, backup, processor và AI/RAG**. Thành công không phải chỉ là gửi qua kênh bảo mật, mà là **đúng người nhận được biết đúng thông tin cần cho đúng mục đích, trong phạm vi có thể kiểm chứng và thu hồi**.
