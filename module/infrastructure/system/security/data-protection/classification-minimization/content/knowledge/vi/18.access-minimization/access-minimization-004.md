# Need-to-know

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích nguyên tắc **need-to-know (chỉ được biết khi cần cho nhiệm vụ)** và vai trò của nó trong **minimization truy cập dữ liệu**.
- Phân biệt need-to-know với **least privilege**, **clearance theo mức phân loại**, **purpose limitation**, quyền theo vai trò (RBAC) và kiểm soát theo thuộc tính/quan hệ (ABAC/ReBAC).
- Xác định **ai cần loại dữ liệu nào, trên tài sản nào, cho hành động nào, trong khoảng thời gian và mục đích nào**; tránh cấp quyền chỉ dựa vào tên chức danh.
- Thiết kế điều kiện kiểm tra quyền ở cấp **tenant, hồ sơ, bản ghi, trường, tệp, bản dẫn xuất, hành động export và bên nhận**.
- Thực thi quyết định quyền tại backend, storage, database, job, event, log, backup và AI/RAG; phân biệt **quyền xem bản masked** với **quyền xem/tải bản gốc**.
- Sử dụng **time-bound/JIT access**, phê duyệt, thu hồi, access review, break-glass có giám sát và phân tách nhiệm vụ để giảm truy cập dư.
- Kết nối need-to-know với phân loại dữ liệu, purpose, data minimization, retention, xóa, log, dữ liệu kiểm thử và processor trong toàn bộ vòng đời.
- Thiết kế test dương/âm và bằng chứng kiểm tra **không lộ nội dung nhạy cảm** trong audit.

Bài thuộc chương **Minimization truy cập** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mô-đun hướng tới việc kiểm kê, gắn nhãn nhạy cảm, xác định mục đích/phạm vi chia sẻ và giảm dữ liệu thu thập, sử dụng, lưu, xóa cùng những bản sao liên quan. Need-to-know trả lời một câu hỏi then chốt: **một chủ thể đã được xác thực có thực sự cần biết nội dung cụ thể này để thực hiện công việc được phép hay không?**

## 1. Need-to-know là gì?

**Need-to-know** là nguyên tắc chỉ cho phép người, tài khoản dịch vụ hoặc bên nhận **tiếp cận thông tin cần thiết cho một nhiệm vụ hoặc mục đích đã được xác định và cho phép**, trong phạm vi chi tiết và thời gian phù hợp.

Ví dụ một nhân viên hỗ trợ được giao xử lý ticket của khách hàng:

- Có thể cần thấy **mã ticket, trạng thái, thông điệp liên quan và kênh liên hệ** để trả lời.
- Có thể chỉ cần thấy **kết quả đã xác minh** thay vì ảnh giấy tờ và toàn bộ OCR text.
- Không mặc nhiên cần đọc **mọi ticket của mọi khách hàng**, kể cả khi thuộc cùng một bộ phận.
- Không tự có quyền **xuất CSV toàn bộ hồ sơ**, **tải ảnh gốc**, gửi dữ liệu sang AI provider hoặc xem bản sao trong backup.
- Khi không còn phụ trách ticket, quyền truy cập theo quan hệ công việc cần được xem xét **thu hồi**.

Need-to-know không có nghĩa “không ai được xem dữ liệu”. Hệ thống cần cho phép những truy cập **thực sự cần cho nghiệp vụ hợp lệ**, đồng thời tránh cung cấp dữ liệu dư.

### Ba câu hỏi để quyết định

1. **Tại sao?** Nhiệm vụ/workflow và mục đích đã được duyệt là gì?
2. **Cần biết gì?** Tài sản, record, field và mức chi tiết nào đủ hoàn thành nhiệm vụ?
3. **Trong phạm vi nào?** Ai, tenant, quan hệ công việc, hành động, bên nhận và thời gian hợp lệ ra sao?

Nếu một trong các điều kiện chưa được xác minh, không nên mặc định cho phép chỉ vì người yêu cầu đã đăng nhập.

## 2. Need-to-know, least privilege và clearance khác nhau thế nào?

Các nguyên tắc bổ trợ nhau nhưng giải quyết những vấn đề khác nhau:

| Nguyên tắc | Câu hỏi trọng tâm | Ví dụ | Giới hạn nếu dùng riêng |
| --- | --- | --- | --- |
| **Authentication** | Chủ thể có đúng là ai/hệ thống nào đã xác minh không? | Nhân viên đăng nhập qua SSO/MFA | Đăng nhập không chứng minh cần xem hồ sơ |
| **Least privilege** | Tài khoản có những quyền tối thiểu nào để thực hiện nhiệm vụ? | Chỉ quyền `read_ticket`, không có `admin_export` | Có quyền `read_ticket` vẫn có thể xem quá nhiều ticket |
| **Need-to-know** | Chủ thể có cần **thông tin cụ thể này** cho nhiệm vụ đang làm không? | Chỉ ticket được phân công, chỉ trường cần | Cần xác định quan hệ và purpose ở thời điểm truy cập |
| **Clearance/classification** | Chủ thể có đáp ứng điều kiện bảo vệ của mức nhãn không? | Người có clearance phù hợp với `RESTRICTED` | Clearance cao không đồng nghĩa có quyền đọc toàn bộ dữ liệu cùng mức |
| **Purpose limitation** | Hoạt động dùng dữ liệu có đúng mục đích được cho phép không? | Email dùng để phản hồi ticket | Mục đích hợp lệ không tự cấp quyền cho mọi người |
| **RBAC** | Vai trò nào được phép thực hiện hành động nào? | `support-agent` có quyền `read_masked` | Vai trò rộng không diễn đạt ticket/tenant/quan hệ cụ thể |
| **ABAC** | Những thuộc tính subject/resource/action/context nào phải thỏa? | Nhãn, tenant, ca trực, purpose, device | Thuộc tính cần nguồn đáng tin và cập nhật |
| **ReBAC** | Chủ thể có quan hệ hợp lệ nào với tài nguyên? | Nhân viên được phân công ticket, người giám sát nhóm | Quan hệ chưa chứng minh nội dung và mức chi tiết cần xem |

Một thiết kế tốt thường **kết hợp** các mô hình. Ví dụ vai trò `support-agent` là điều kiện ban đầu, nhưng access policy còn kiểm tra ticket được giao, tenant, nhãn dữ liệu, mục đích `resolve_ticket`, hành động `read_masked` và khoảng thời gian được phép.

**Không nhầm mức “bí mật” với mức “quan trọng nghiệp vụ”.** Dữ liệu công khai có thể mission-critical về tính toàn vẹn/sẵn sàng; dữ liệu định danh có thể cần bảo vệ cao nhưng chỉ phục vụ một quy trình xác minh giới hạn. Need-to-know điều chỉnh quyền biết nội dung, không thay thế kiểm soát integrity và availability.

## 3. Lấy nhiệm vụ làm điểm xuất phát, không bắt đầu từ quyền có sẵn

Một anti-pattern là hỏi: “Nhân viên hỗ trợ thường xem bảng nào?” rồi cấp quyền rộng cho cả bảng. Cách tiếp cận need-to-know hỏi trước **nhiệm vụ và kết quả cần đạt**, sau đó mới xác định trường dữ liệu.

Ví dụ mục tiêu của người hỗ trợ: “Xác nhận đơn hàng đã được giao hay chưa”.

| Thông tin | Có thật sự cần? | Lý do |
| --- | --- | --- |
| Mã đơn được xác minh thuộc khách hàng/ticket | Có thể cần | Nhận đúng đơn hàng |
| Trạng thái giao hàng | Cần | Trả lời câu hỏi |
| Thời điểm giao hàng ở mức cần thiết | Có thể cần | Giải thích tình trạng |
| Địa chỉ giao hàng đầy đủ | Thường không cần cho câu hỏi trạng thái | Tăng dữ liệu cá nhân hiển thị |
| Ảnh giấy tờ định danh | Không cần trong tác vụ này | Không phục vụ trạng thái giao hàng |
| Thông tin thanh toán gốc | Không cần | Rủi ro ngoài mục đích |
| Tất cả đơn của mọi tenant | Không cần | Vượt quan hệ công việc |
| Token phiên hoặc API key | Không cần | Secret không phục vụ hỗ trợ |

Việc “có thể cần” phải được chứng minh theo workflow thực tế; không phải bảng này quy định chung cho mọi nền tảng.

### Mẫu câu mô tả need-to-know

```text
Chủ thể [vai trò + quan hệ]
chỉ được [hành động]
trên [tài sản, phạm vi tenant/record/field]
để [mục đích và nhiệm vụ đã duyệt]
trong [điều kiện/thời hạn]
với [mức hiển thị, đích và cơ chế audit].
```

Ví dụ:

> Nhân viên hỗ trợ đang được phân công ticket thuộc đúng tenant chỉ được đọc thông tin trạng thái và trường liên hệ đã giảm dữ liệu để xử lý ticket trong thời gian phân công hợp lệ; quyền tải ảnh định danh gốc và export hàng loạt được kiểm soát riêng.

Câu mô tả này là **quy tắc nghiệp vụ để triển khai và kiểm thử**, chưa phải chính sách IAM hoạt động chỉ vì đã viết ra.

## 4. Những chiều phải kiểm tra trong một quyết định truy cập

Một quyết định có thể được mô tả theo tập điều kiện:

```text
Decision = Policy(
  subject, subject_entitlements,
  resource, data_label, owner, tenant,
  relationship, action, approved_purpose,
  recipient_or_destination, context, time,
  policy_version
)
```

Các chiều quan trọng:

| Chiều | Thuộc tính minh họa | Cách hiểu |
| --- | --- | --- |
| **Subject** | `user_id`, `service_identity`, trạng thái xác thực | Ai yêu cầu, danh tính có đáng tin không |
| **Role/entitlement** | `support_agent`, `identity_reviewer` | Quyền ban đầu theo chức năng |
| **Resource** | `asset_id`, `case_id`, `document_id`, `field_id` | Truy cập chính xác đối tượng nào |
| **Classification** | `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` | Mức bảo vệ theo nội dung/ngữ cảnh |
| **Tenant/scope** | `tenant_id`, project, compartment | Không vượt ranh giới khách hàng, dự án |
| **Relationship** | Assigned-to, case-owner, supervisor-of | Có quan hệ nghiệp vụ thực sự không |
| **Action** | `read_masked`, `read_original`, `export`, `share`, `delete` | Quyền đọc không bao hàm tất cả hành động |
| **Purpose** | `resolve_case`, `verify_identity` | Lý do xử lý đã được phê duyệt |
| **Destination** | UI, partner API, BI, email, model provider | Dữ liệu đi tới ai và qua đâu |
| **Context** | MFA, device posture, nguồn mạng, trạng thái ticket | Điều kiện bổ sung dựa trên rủi ro |
| **Time** | Ngày hết phân công, thời hạn JIT grant | Truy cập phải kết thúc khi hết nhu cầu |
| **Policy version** | `POLICY-V3` | Giải thích quyết định và kiểm tra thay đổi |

Quan trọng nhất là **thuộc tính phải đến từ nguồn có thẩm quyền**. Không để client tự khai `tenant_id`, `assigned=true` hoặc `purpose=approved` rồi được phép đọc. Server phải lấy từ phiên xác thực, hồ sơ phân công và registry hoạt động đã duyệt.

### Quyết định là giao của các điều kiện, không phải phép cộng điểm

Một người đạt clearance, role và MFA vẫn phải bị từ chối nếu truy cập **sai tenant**, **không có quan hệ** hoặc **dùng sai purpose**. Không thể “bù” thiếu quyền trên hồ sơ bằng việc có clearance cao hơn.

Nếu thông tin ràng buộc không xác minh được, hệ thống cần cơ chế **deny/review/fail-safe phù hợp**, đồng thời cho phép workflow khắc phục thông tin lỗi. Không tự chuyển hồ sơ thiếu nhãn hoặc mất mapping thành dữ liệu công khai.

## 5. Mức độ phân quyền: dataset, record, field và action

Need-to-know cần áp dụng ở đúng độ hạt; bảo vệ một bảng nhưng để endpoint trả nguyên object có thể vẫn làm lộ dữ liệu vượt nhu cầu.

| Độ hạt | Ví dụ | Điểm kiểm soát |
| --- | --- | --- |
| **Dataset/table** | Bộ phận BI chỉ đọc dữ liệu tổng hợp | Warehouse/view có quyền thích hợp |
| **Record/row** | Nhân viên chỉ thấy ticket được phân công | Row-level filter và kiểm tra từng resource |
| **Column/field** | Chỉ xem bốn số cuối của kênh liên hệ | Field allowlist, masked projection |
| **Document** | Chỉ người kiểm tra danh tính xem ảnh gốc | Storage authorization, signed URL scope |
| **Document section** | Chỉ một trang/trường cần đối chiếu | Trích xuất hoặc redaction có kiểm chứng |
| **Action** | Xem không đồng nghĩa tải/export | Quyền `read_masked`, `download_original` riêng |
| **Derived asset** | Summary, OCR, report, embedding | Nhãn/ACL/lineage theo nguồn và output |
| **Time window** | Truy cập đến khi ticket hoàn tất | Revoke hoặc grant hết hạn |
| **Recipient** | Provider chỉ nhận trạng thái, không nhận giấy tờ | Egress policy và hợp đồng dữ liệu |

### Ví dụ read vs export

Người hỗ trợ có thể thấy trên UI:

```json
{
  "ticketId": "CASE-EXAMPLE-104",
  "verificationStatus": "VERIFIED",
  "contactMasked": "***-***-1234"
}
```

Nhưng không được gọi endpoint trả:

```json
{
  "ticketId": "CASE-EXAMPLE-104",
  "identityDocumentOriginal": "UNAVAILABLE_TO_THIS_ROLE",
  "identityOcrText": "UNAVAILABLE_TO_THIS_ROLE"
}
```

Các giá trị trong ví dụ là dữ liệu giả để minh họa **sự khác biệt về quyền**; hệ thống thật nên **loại hẳn field không được phép khỏi response** hoặc trả lỗi phù hợp thay vì gửi bản nguyên và hi vọng client tự ẩn.

Masking làm giảm thông tin hiển thị nhưng **không thay thế authorization**. Backend phải biết người xem có quyền trên ticket và hành động ngay cả khi trả chuỗi đã che. Cũng không được để một API “debug/getRaw” đi vòng qua quyền trên giao diện.

## 6. Need-to-know theo vòng đời công việc

Quyền truy cập thường có vòng đời ngắn hơn thời gian một nhân viên làm tại công ty.

Ví dụ:

```mermaid
flowchart TD
  A["Ticket mới"] --> B["Phân công cho nhóm/người có trách nhiệm"]
  B --> C["Kiểm tra role + tenant + relationship + purpose"]
  C --> D{"Đủ điều kiện xem?"}
  D -- "Không" --> X["DENY / yêu cầu phân công hợp lệ"]
  D -- "Có" --> E["Trả field tối thiểu / masked view"]
  E --> F["Audit metadata truy cập"]
  F --> G{"Ticket/quan hệ còn hiệu lực?"}
  G -- "Có" --> C
  G -- "Không" --> H["Thu hồi quyền, invalidate cache / URL"]
  H --> I["Rà soát bản xuất và dữ liệu dẫn xuất"]
```

Đừng để một lần phân công cũ tạo **quyền đọc vĩnh viễn**. Phải xem xét các sự kiện thay đổi:

- Ticket bị chuyển sang nhân viên hoặc nhóm khác.
- Hồ sơ đóng, bị hủy hoặc không còn mục đích cần truy cập.
- Nhân viên đổi bộ phận, nghỉ việc, hết hợp đồng hoặc bị thu hồi vai trò.
- Tenant/project/compartment bị đổi hoặc phân tách.
- Dữ liệu được nâng nhãn sau khi phát hiện thuộc tính nhạy cảm.
- Quyền có thời hạn hết hiệu lực hoặc điều kiện MFA/device thay đổi.
- Dữ liệu nguồn bị xóa hoặc áp hạn chế mới.
- Provider, processor hoặc người nhận không còn được phép nhận dữ liệu.

**Thu hồi ở nguồn chưa đủ** nếu signed URL, cache, search index, file đã export hoặc service account token còn quyền. Cần xác định phạm vi có thể thu hồi và ghi những bản đã chia sẻ nằm ngoài khả năng kiểm soát tức thời.

## 7. Dùng phân loại và nhãn đúng cách

Tổ chức có thể dùng thang `PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED` để minh họa độ bí mật. Nhưng need-to-know không thể rút gọn thành:

```text
if user.clearance >= resource.label:
    allow_all()
```

Một điều kiện về clearance có thể cần thiết, **không bao giờ đủ một mình** với tài nguyên giới hạn theo tenant, purpose hoặc hồ sơ.

Ví dụ:

- Nhân viên A và B đều có clearance xem `RESTRICTED`.
- A phụ trách ticket `CASE-ALPHA` thuộc tenant X.
- B phụ trách ticket `CASE-BETA` thuộc tenant Y.

A không thể đọc file của CASE-BETA chỉ vì cùng clearance. Một job cross-tenant được phê duyệt để tổng hợp báo cáo có thể cần xử lý dữ liệu ở backend theo cơ chế riêng, nhưng điều đó không cấp cho người vận hành job quyền tải hồ sơ gốc ra máy cá nhân.

### Nhãn không phải quyền chia sẻ hoàn chỉnh

Ngoài level cần xem:

- **Compartment/dự án:** có thuộc phạm vi công việc không?
- **Tenant boundary:** có thuộc khách hàng được phục vụ không?
- **Data category:** identity, financial, business-confidential hay secret?
- **Processing purpose:** có tương ứng activity được duyệt không?
- **Legal/contractual restrictions:** điều kiện áp dụng theo nghiệp vụ và khu vực pháp lý.
- **Entitlement và action:** xem, sửa, xuất, chia sẻ và xóa có kiểm soát riêng không?

Một tài liệu `INTERNAL` có thể không được chia giữa hai dự án hoặc gửi ra đối tác. Một báo cáo `PUBLIC` chỉ có thể công khai nếu **đúng bản/version đã được phê duyệt**, không tự suy mọi bản nháp cùng tên đều public.

## 8. Need-to-know gắn với data minimization

**Access minimization** và **data minimization** có quan hệ trực tiếp:

- **Collection minimization:** không thu thập field nếu không cần.
- **Storage minimization:** không giữ thêm dữ liệu hoặc bản sao không còn mục đích.
- **Access minimization:** chỉ người/công cụ có nhu cầu hợp lệ mới xem được phần dữ liệu cần.
- **Sharing minimization:** chỉ gửi dữ liệu cần cho đúng bên nhận và mục đích.
- **Display minimization:** trả trạng thái, masked value hoặc aggregate thay raw record khi đủ dùng.

Ví dụ, quy trình chăm sóc khách hàng chỉ cần xác minh “người yêu cầu có phải chủ tài khoản không?”. Có thể thiết kế một dịch vụ xác minh được cấp quyền riêng, trả `verification_status` cho nhân viên hỗ trợ. Nhân viên không nhất thiết phải thấy ảnh giấy tờ hoặc dữ liệu OCR để hoàn thành nhiệm vụ.

### Ma trận purpose–field–subject

| Workflow | Chủ thể | Dữ liệu tối thiểu | Không mặc định được cung cấp |
| --- | --- | --- | --- |
| Trả lời tình trạng đơn | Nhân viên được phân công | Trạng thái và mã đơn đúng tenant | Giấy tờ định danh, raw payment data |
| Xác minh danh tính đặc biệt | Reviewer được ủy quyền | Trường/tài liệu cần đối chiếu theo quy trình | Toàn bộ hồ sơ khác, dữ liệu ngoài activity |
| Thông báo giao hàng | Worker gửi thông báo được duyệt | Địa chỉ liên hệ cần thiết, trạng thái | Hồ sơ hỗ trợ hoặc số giấy tờ |
| Phân tích hiệu quả hỗ trợ | Nhóm BI có quyền | Số lượng, tỷ lệ tổng hợp | Danh sách định danh đầy đủ |
| Debug lỗi giao dịch | SRE đang điều tra sự cố | Correlation ID, mã lỗi, trạng thái kỹ thuật | Raw token, password, full request |
| RAG hỗ trợ ticket | Service qua người hỏi có quyền | Chunk đúng ACL, câu hỏi, context tối thiểu | Chunk ngoài ticket, ngoài tenant |
| OCR/AI provider | Processor đã duyệt | Đúng trang/trường cần trích xuất | Tất cả file hoặc thuộc tính không liên quan |
| Kiểm thử | Developer/test runner | Dữ liệu giả với cấu trúc cần kiểm tra | Bản production có định danh thật mặc định |

**Cấp quyền cao hơn không bù được việc thu thập/chia sẻ dư.** Nếu bên nhận chỉ cần trạng thái, không nên gửi cả ảnh định danh rồi dựa vào hợp đồng để yêu cầu “không nhìn phần khác”.

## 9. RBAC + ABAC + ReBAC: tổ hợp thiết kế thực tiễn

Trong ứng dụng thực tế:

- **RBAC** giới hạn chức năng: `support_agent` có thể gọi thao tác `read_case_summary`.
- **ReBAC** giới hạn tài nguyên: người đó được phân công hoặc có quan hệ hợp lệ với ticket.
- **ABAC** xét các thuộc tính còn lại: tenant, label, purpose, status, time, destination, device, MFA.

Đây không phải yêu cầu mọi dự án phải triển khai ba framework. Có thể kết hợp các điều kiện trong một policy engine hoặc middleware đáng tin cậy, miễn quyết định **được cưỡng chế tại nơi dữ liệu rời hệ thống**.

### Bảng quyết định minh họa

| Subject và hành động | Quan hệ/điều kiện | Quyết định |
| --- | --- | --- |
| Nhân viên được phân công, `read_masked` | Đúng tenant, ticket đang xử lý, purpose hợp lệ | `ALLOW_MASKED` |
| Cùng người, `download_original` | Không có entitlement bản gốc | `DENY` |
| Nhân viên khác nhóm, `read_case` | Không có quan hệ được ủy quyền | `DENY` |
| Quản trị viên database, `read_identity_document` | Chỉ có quyền vận hành hạ tầng | Không tự `ALLOW` |
| Reviewer được phân quyền, `read_original` | Đúng hồ sơ, purpose xác minh, điều kiện bảo vệ đã đạt | Có thể `ALLOW` theo policy |
| Job BI, `export_aggregate` | Dataset đã được duyệt, nhóm đủ an toàn | Có thể `ALLOW` bản tổng hợp |
| Job BI, `export_raw_documents` | Mục đích chỉ là thống kê | `DENY` |
| AI service, `retrieve_chunk` | Chunk thiếu metadata ACL hoặc tenant | `DENY/REVIEW` |
| Service account hết hạn, `read` | Không còn workload identity/grant hợp lệ | `DENY` |

Không nên nhầm **operator quyền cao** với **người có quyền xử lý nội dung**. Quyền quản trị hệ thống, backup hoặc database có thể cho khả năng tiếp cận kỹ thuật rộng; kiến trúc nên giảm sự tiếp cận đó khi khả thi (tách vai trò, mã hóa, kiểm soát key, truy cập có giám sát) thay vì xem khả năng kỹ thuật là chấp thuận của chủ dữ liệu.

## 10. Metadata và một chính sách mẫu

Một bản ghi chính sách phải thể hiện **tại sao**, **cho ai**, **với cái gì**, **đến khi nào**, **được làm gì**, không chỉ lưu danh sách role.

```yaml
# Mô hình chính sách giả lập, không phải cấu hình chuẩn của sản phẩm IAM.
policy_id: SUPPORT-CASE-NEED-TO-KNOW-V1
status: DRAFT_FOR_REVIEW
owner_role: support-data-owner
processing_activity_id: ACT-RESOLVE-CUSTOMER-CASE
approved_purpose_ref: PURPOSE-RESOLVE-CASE

resource:
  asset_type: support_case
  classification_scope: [INTERNAL, CONFIDENTIAL, RESTRICTED]
  tenant_isolation: required
  relationship_required: assigned_case_or_approved_supervisor

subject:
  allowed_role_families: [assigned_support_agent, approved_case_supervisor]
  active_employment_or_contract: required
  service_identity_supported: false

actions:
  read_case_status: conditional_allow
  read_masked_contact: conditional_allow
  read_identity_document_original: deny_by_default
  export_bulk_cases: deny_by_default
  share_to_external_vendor: separate_review_required

field_policy:
  status: allow_for_case_workflow
  contact: masked_by_default
  identity_document_image: not_in_default_response
  identity_ocr_text: not_in_default_response
  authentication_secrets: never_in_response

conditions:
  ticket_assignment_current: required
  tenant_match: required
  purpose_from_approved_workflow: required
  classification_approved: required
  policy_version: 1

lifecycle:
  revoke_on_assignment_end: true
  invalidate_scope_dependent_cache: true
  access_review_policy_ref: SUPPORT-ACCESS-REVIEW
  audit_retention_policy_ref: ACCESS-AUDIT-RETENTION

review:
  decision: PENDING
  evidence_ref: null
```

Đây là **mẫu học tập**. Các trường `status: DRAFT_FOR_REVIEW` và `decision: PENDING` cho biết policy chưa được phê duyệt để áp dụng production. Ngay cả khi policy được duyệt, phải có backend, database, storage và API thực sự kiểm tra điều kiện; YAML tự nó không ngăn truy cập.

### Không gộp classification và authorization

Có thể lưu label `RESTRICTED` trên tài liệu, nhưng **quyền** phải ở policy/entitlement riêng. Nếu đổi nhãn, cần rà soát tác động tới policy và bản dẫn xuất; không dùng client-provided label để quyết định trả dữ liệu.

## 11. Kiến trúc thực thi: PEP, PDP và nguồn thuộc tính đáng tin

- **PEP (Policy Enforcement Point):** vị trí chặn hoặc giới hạn truy cập, ví dụ API, object gateway, query layer, job export và retrieval.
- **PDP (Policy Decision Point):** nơi đánh giá các điều kiện và trả quyết định allow/deny/masked/review theo chính sách.
- **PIP (Policy Information Point) hoặc nguồn metadata:** cung cấp thuộc tính đáng tin như role, phân công, tenant, asset label, approval, grant hết hạn.
- **PAP (Policy Administration Point):** nơi quản lý phiên bản policy và việc phê duyệt/thay đổi.

Tên thành phần có thể khác tùy kiến trúc; điểm cần đạt là **không có đường dữ liệu bên ngoài PEP**.

```mermaid
flowchart LR
  USER["Nhân viên / service identity"] --> GATE["API PEP: xác thực"]
  GATE --> PDP{"PDP: subject, resource, action, purpose?"}
  IAM["IAM / role / grant"] --> PDP
  META["Asset label, tenant, case assignment"] --> PDP
  ACT["Processing activity registry"] --> PDP
  PDP -- "DENY / REVIEW" --> STOP["Chặn hoặc yêu cầu quy trình hợp lệ"]
  PDP -- "ALLOW_MASKED" --> MASK["Service projection / masking"]
  PDP -- "ALLOW_ORIGINAL theo điều kiện" --> RAW["Access gateway có kiểm soát"]
  MASK --> RESP["Response tối thiểu"]
  RAW --> RESP
  RESP --> AUDIT["Audit metadata; không raw payload"]
  GATE --> DL["Các đường download/export/event cũng có PEP riêng"]
  DL --> PDP
```

### Policy check phải nằm đúng chỗ

- Không chỉ kiểm tra ở frontend rồi để API raw mở.
- Không chỉ kiểm tra ở controller mà bỏ qua truy vấn SQL, object storage, batch export hoặc event consumer.
- Không gửi nguyên entity rồi chỉ mask tại trình duyệt.
- Không để client tự quyết định field nào là `PUBLIC` hay mục đích có hợp lệ.
- Không cache một kết quả quyền vĩnh viễn: quan hệ, tenant, label và approval có thể thay đổi.
- Khi PDP/source metadata không sẵn sàng, cần chính sách fail-safe tùy hành động/rủi ro; không tự nới quyền thành allow.

## 12. Pseudocode: kiểm tra đúng hồ sơ và trả dữ liệu tối thiểu

Mã giả sau minh họa **thứ tự kiểm tra**, không phải thư viện production.

```python
def read_case_view(authenticated_subject, case_id, requested_view, workflow_ref):
    subject = identity_service.resolve_verified(authenticated_subject)
    if subject is None or not subject.active:
        return deny("UNAUTHENTICATED")

    # Lấy metadata từ nguồn có thẩm quyền, không tin tenant/role do client gửi.
    case = case_repository.load_authoritative_metadata(case_id)
    if case is None:
        return not_found_or_deny()

    if subject.tenant_id != case.tenant_id:
        return deny("TENANT_SCOPE")

    activity = purpose_registry.resolve_approved_workflow(workflow_ref)
    if activity is None or activity.id != case.allowed_activity_id:
        return deny("PURPOSE_NOT_APPROVED")

    if not assignment_service.has_current_case_relationship(
        subject.id, case.id, action="read"
    ):
        return deny("NO_BUSINESS_RELATIONSHIP")

    if case.classification_status != "APPROVED":
        return review("CLASSIFICATION_REQUIRED")

    if requested_view == "masked":
        if not access_policy.permits(
            subject, case, "read_masked", activity.purpose
        ):
            return deny("ACTION_NOT_ALLOWED")
        return case_projection.minimal_masked_view(case.id)

    if requested_view == "original":
        if not access_policy.permits(
            subject, case, "read_original", activity.purpose
        ):
            return deny("ORIGINAL_NOT_ALLOWED")
        return case_gateway.authorized_original_view(case.id)

    return deny("UNKNOWN_VIEW")
```

### Những điều mã giả chưa làm

- Phải bảo đảm kiểm tra quyền và truy vấn dữ liệu tránh **race/TOCTOU** khi phân công hoặc nhãn thay đổi giữa các bước; sử dụng transaction, version/conditional query hoặc tái kiểm tra tại điểm phục vụ khi cần.
- Không để ID dạng tuần tự dẫn đến **IDOR/BOLA**; quyền phải kiểm tra resource cụ thể.
- Hành động export, download, share, bulk read, search và object URL cần chính sách riêng.
- Response cần loại trường không được phép ở **backend**, không chỉ hiện masked trên frontend.
- Xác thực và xử lý lỗi phải tránh tiết lộ resource tồn tại cho người không có quyền, tùy thiết kế API.
- Audit nên ghi `subject_ref`, `resource_ref`, `action`, `decision`, `policy_version`, `time` và lý do không nhạy cảm; không chép raw tài liệu hoặc secret.
- `workflow_ref` do request gửi có thể bị giả: server cần xác minh nó gắn với **hành động/workflow đã được phê duyệt**, không chỉ có trong danh sách chuỗi hợp lệ.

## 13. Database row-level security và field projection

Ngay cả khi API có policy middleware, một query thiếu điều kiện tenant có thể trả hàng nghìn bản ghi sai phạm vi. **Phòng thủ nhiều lớp** là dùng query/row-level security (RLS) phù hợp với database, cộng với projection trường.

### SQL minh họa nhu cầu lọc

```sql
-- Minh họa logic; tham số và chính sách cần lấy từ server đáng tin cậy.
SELECT case_id, status, updated_at
FROM support_cases
WHERE case_id = :requested_case_id
  AND tenant_id = :authorized_tenant_id
  AND assigned_agent_id = :authenticated_agent_id;
```

Query lọc chỉ các trường cần cho trạng thái ticket; không `SELECT *` rồi trả toàn bộ entity. Tuy nhiên, **điều kiện `assigned_agent_id` đơn giản không đủ cho mọi workflow**: supervisor, phân công nhiều người, ủy quyền tạm hoặc chuyển nhóm cần bảng quan hệ/logic rõ ràng. Không tự lấy `authorized_tenant_id` từ query parameter do người dùng gửi.

Trong PostgreSQL hoặc hệ quản trị hỗ trợ RLS, có thể tạo policy theo tenant/subject để phòng thủ khi người viết ứng dụng bỏ điều kiện. **Phải kiểm tra ngữ nghĩa role, owner, bypass RLS, connection pooling, session context và quyền đối với view/function**. RLS không tự giới hạn cột được trả và không thay thế purpose/action checks.

### Ba dạng lỗ hổng cần test

1. **Horizontal access:** người A xem hồ sơ người B cùng vai trò.
2. **Cross-tenant access:** tài khoản tenant A gọi ID của tenant B.
3. **Vertical/action access:** người được xem masked gọi endpoint original/export hoặc đổi nhãn.

Need-to-know không thể được xác nhận chỉ bằng unit test của một policy method; phải test **end-to-end** từ client/API đến truy vấn và các đường file/export.

## 14. Just-in-time và quyền có thời hạn

**Just-in-time (JIT) access** cho phép cấp quyền khi có nhu cầu được xác minh, giới hạn phạm vi và thời gian thay vì cấp quyền rộng vĩnh viễn.

Một yêu cầu JIT có thể gồm:

| Thành phần | Ví dụ |
| --- | --- |
| Chủ thể | Nhân viên hỗ trợ được xác thực |
| Lý do | Xử lý ticket chuyển cấp đang mở |
| Tài sản | `CASE-EXAMPLE-001`, không phải toàn bộ bảng |
| Action | `read_original` cho một chứng cứ cần rà soát |
| Purpose | `verify_case_request` |
| Nhãn | `RESTRICTED` theo policy |
| Người phê duyệt | Owner hoặc reviewer được ủy quyền |
| Thời hạn | Khoảng thời gian ngắn được phê duyệt theo rủi ro |
| Điều kiện bổ sung | MFA/step-up, thiết bị được quản trị, session hợp lệ |
| Audit | Request ID, approval, grant, sử dụng và thời điểm revoke |

### Vòng đời JIT

```mermaid
sequenceDiagram
  participant A as Người yêu cầu
  participant W as Workflow / Approval
  participant I as IAM / Grant service
  participant P as PEP / Data service
  participant L as Audit store

  A->>W: Yêu cầu tài sản/action/purpose/thời hạn
  W->>W: Xác minh nhiệm vụ, owner, nhãn, reviewer
  W->>L: Ghi yêu cầu/quyết định bằng metadata
  W->>I: Cấp grant có scope, TTL khi được duyệt
  I-->>A: Grant/phiên giới hạn
  A->>P: Truy cập tài sản cụ thể
  P->>I: Kiểm tra grant còn hiệu lực và điều kiện
  P-->>A: Dữ liệu đã lọc theo action
  P->>L: Ghi sự kiện truy cập tối thiểu
  W->>I: Thu hồi khi kết thúc nhiệm vụ hoặc hết hạn
  I->>L: Ghi kết quả thu hồi
```

**Grant đã hết hạn không đảm bảo bản dữ liệu người dùng tải trước đó đã bị thu hồi**. Cần thiết kế export riêng, hạn chế số lần tải, đánh giá watermark hoặc biện pháp tương ứng khi thực sự cần, và ghi rõ phạm vi kiểm soát kỹ thuật.

### Không biến JIT thành hình thức

Một nút `Approve for 24 hours` cấp quyền toàn tenant mà không liên kết ticket vẫn có thể vượt need-to-know. Scope nên hẹp theo asset/action/purpose; quyền có thể ngắn hơn thời hạn mặc định hoặc bị thu hồi ngay khi ticket đóng. Người duyệt cần có thông tin và thẩm quyền, không tự coi tất cả yêu cầu MFA đã đủ.

## 15. Truy cập khẩn cấp: break-glass không phải đường vòng thường xuyên

Một số tình huống sự cố có thể cần **truy cập khẩn cấp** để phục hồi dịch vụ hoặc bảo vệ người dùng khi quy trình thông thường chưa đáp ứng. Nếu tổ chức cho phép *break-glass*, phải thiết kế:

1. **Điều kiện kích hoạt rõ**: loại sự cố, phạm vi ảnh hưởng, kênh yêu cầu.
2. **Định danh người thực hiện và xác thực mạnh**, giới hạn chủ thể có khả năng kích hoạt.
3. **Scope/tài sản/action/thời hạn** càng hẹp càng tốt.
4. **Lý do và incident reference** theo quy trình, không chép raw dữ liệu vào ticket.
5. **Audit độc lập**, cảnh báo tới người giám sát và review sau sự kiện.
6. **Cơ chế thu hồi tự động**, kiểm tra cache/token/export còn hiệu lực.
7. **Không dùng lại tài khoản chung không truy trách nhiệm** nếu có cách quản trị danh tính riêng.
8. **Phân biệt quyền vận hành và quyền nội dung**: một sự cố hệ thống không tự cần mở toàn bộ dữ liệu cá nhân.

Ví dụ SRE cần kiểm tra lỗi hàng đợi có thể chỉ cần **message ID, trạng thái và mã lỗi**, không cần nội dung khách hàng. Chỉ khi chứng minh cần bản ghi gốc và đúng thẩm quyền mới xem xét quyền tương ứng.

Break-glass không thay thế quy trình thông thường; lạm dụng là tín hiệu cần rà soát.

## 16. Service account, job nền và processor cũng có need-to-know

Không chỉ con người. Một **service identity** có thể đọc dữ liệu ở quy mô lớn, chạy tự động và ít được quan sát qua UI.

### Service-to-service

- Cấp **workload identity riêng cho từng service/job**, không dùng một token chung cho tất cả microservice.
- Quyền đọc/ghi tách theo **tài nguyên, API operation, environment và purpose**.
- Job xử lý trạng thái không tự có quyền đọc file giấy tờ gốc.
- Giới hạn truy cập data store/secret manager theo tài sản cụ thể và thời hạn credential.
- Kiểm soát event schema, tránh publish raw entity chỉ vì consumer “có thể cần”.
- Đo lường những service account lâu không dùng hoặc có quyền quá rộng.
- Khi một job bị dừng/chuyển chức năng, phải thu hồi grant/secret và xem xét dữ liệu tồn tại.

### Processor/subprocessor

Một nhà cung cấp OCR được duyệt nhận **đúng file/trang/trường cần trích xuất** cho một activity; điều đó không tự cho phép provider sử dụng dữ liệu cho marketing hoặc training. Phải đánh giá **vai trò thực tế, hợp đồng, vùng xử lý, subprocessors, nhân viên hỗ trợ có quyền, retention và xóa/trả** theo điều kiện áp dụng.

### Ma trận quyền minh họa

| Service | Quyền cần | Quyền không tự cần |
| --- | --- | --- |
| `notification-service` | Kênh liên hệ và trạng thái gửi đúng sự kiện | Ảnh định danh, credential |
| `identity-verifier` | Tài liệu cần cho workflow đã duyệt | Trọn kho ticket hoặc dữ liệu marketing |
| `support-api` | Bản case/field theo quyền người dùng | Export raw hàng loạt mặc định |
| `analytics-job` | Dataset/tổng hợp được duyệt | Truy cập không giới hạn bản scan |
| `backup-worker` | Sao lưu/restore có kiểm soát | Quyền giải mã và xem nội dung khi không cần |
| `rag-retrieval-service` | Index/chunk đúng ACL của người hỏi | Mọi chunk của mọi tenant |
| `log-collector` | Event metadata và mã lỗi cần thiết | Raw password, Authorization token, OCR text |

## 17. Need-to-know khi chia sẻ, export và tạo dữ liệu dẫn xuất

Việc cấp quyền đọc ở hệ thống nguồn không tự cho phép **chuyển dữ liệu ra ranh giới mới**.

Ví dụ một người được phân công ticket có thể đọc liên hệ khách hàng để giải quyết yêu cầu nhưng không có quyền gửi toàn bộ hồ sơ sang Google Sheet, email cá nhân, BI warehouse hoặc model provider không được phê duyệt.

### Những câu hỏi trước mỗi egress

- Người/bên nhận nào thật sự cần thông tin?
- Mục đích của bên nhận có được duyệt riêng không?
- Cần bản gốc hay chỉ bản **masked, redacted, tokenized hoặc aggregated**?
- Việc chia sẻ có làm thay đổi tenant, compartment, quốc gia/vùng xử lý hoặc vai trò processor?
- Nơi nhận có giữ bản sao, log, prompt, index, backup hoặc file export không?
- Sau khi kết thúc mục đích, có thể thu hồi hoặc xử lý dữ liệu đã chia sẻ trong phạm vi nào?
- Có bằng chứng phê duyệt bản **output version** thay vì nhãn nguồn không?

### Dữ liệu dẫn xuất không tự ít nhạy cảm hơn

Một bản OCR text có thể chứa toàn bộ số giấy tờ của file gốc; summary có thể trích nguyên tên và chi tiết; JOIN nhiều bảng có thể tăng khả năng định danh; embedding vẫn có thể liên quan tới dữ liệu nhạy cảm. Do đó:

- Gắn `source_asset_id`, `tenant_id`, `classification`, `acl_ref`, `purpose` và version phù hợp cho output.
- Kiểm tra access policy với **đầu ra và nguồn liên quan**, theo loại xử lý.
- Không tự gắn `PUBLIC` sau khi tóm tắt, mã giả hoặc vector hóa.
- Hạ nhãn bản output chỉ sau **kiểm tra nội dung/rủi ro và phê duyệt** theo policy.
- Nếu nguồn đổi nhãn hoặc bị thu hồi quyền, xác định các output cần đánh giá lại/reindex/invalidate.

## 18. Need-to-know trong AI và RAG

Đối với RAG, một sai lầm nguy hiểm là đưa tất cả chunk tìm được vào prompt rồi chỉ ra lệnh cho model **“không tiết lộ tài liệu ngoài quyền”**. Khi đó dữ liệu không được phép đã vượt boundary để tới model hoặc provider.

### Luồng đúng về nguyên tắc

```mermaid
flowchart TD
  SOURCE["Nguồn: label + tenant + owner + ACL + purpose"] --> CHUNK["Chunk / embed / index với lineage"]
  ACTOR["Người hỏi + workflow"] --> AUTH["Authentication + resolved purpose"]
  AUTH --> FILTER["Authorized retrieval scope"]
  CHUNK --> FILTER
  FILTER --> VERIFY{"Đối chiếu quyền từng chunk/source"}
  VERIFY -- "Không đủ metadata/quyền" --> DENY["Không đưa chunk vào prompt"]
  VERIFY -- "Đúng quyền" --> MIN["Chọn đoạn và trường tối thiểu"]
  MIN --> MODEL["Model/provider được duyệt"]
  MODEL --> CHECK["Kiểm tra output / citation / quyền nguồn"]
  CHECK --> ANSWER["Trả đúng người nhận và purpose"]
  CHECK --> CACHE["Cache theo tenant/subject/source version"]
  SOURCE --> INVALIDATE["Thu hồi/đổi quyền/xóa nguồn"]
  INVALIDATE --> CHUNK
  INVALIDATE --> CACHE
```

### Những điểm dễ bỏ sót

1. **Metadata không đáng tin**: chunk do ingestion tự gắn `public=true` mà không đối chiếu source.
2. **Shared vector index**: tên collection chung không đủ đảm bảo tenant isolation; filter và xác minh quyền phải đúng.
3. **Search snippet/title**: chỉ tiêu đề hoặc citation cũng có thể tiết lộ dữ liệu không được phép.
4. **Embedding**: không tự được coi anonymous; đánh giá nguy cơ và giới hạn sử dụng theo nguồn.
5. **Context cache**: cùng câu hỏi từ hai user có thể không được dùng chung câu trả lời.
6. **Tool calling**: model có thể gọi tool với ID mà người hỏi không có quyền; tool phải kiểm tra authz như API độc lập.
7. **Output**: model có thể kết hợp dữ liệu từ nhiều nguồn hoặc tạo suy luận mới; cần đánh giá trước khi chia sẻ.
8. **Training/evaluation**: quyền hỗ trợ người dùng không tự cho phép dùng cuộc hội thoại cho training.
9. **External model provider**: cần đánh giá mục đích, input, retention, subprocessor và các điều kiện liên quan.
10. **Xóa/sửa nguồn**: xác định chunk, cache, summary, log, export và bản sao liên quan theo lineage.

Need-to-know trong AI là **phân quyền cho dữ liệu thực sự được đưa vào công cụ và thông tin thực sự được trả lại**, không chỉ thiết kế prompt lịch sự.

## 19. Log, audit, backup và dữ liệu test

Những hệ thống phụ thường có quyền truy cập rộng vì nhu cầu vận hành. Chúng vẫn cần need-to-know.

### 19.1. Log và telemetry

Nhóm vận hành thường cần biết **sự kiện gì xảy ra**, chứ không cần đọc raw hồ sơ khách hàng. Thiết kế log nên ưu tiên:

- `correlation_id`, `asset_ref` có kiểm soát, mã lỗi, hành động, decision, thời gian.
- Không ghi raw Authorization header, session token, mật khẩu, file giấy tờ hay toàn bộ request/response.
- Hạn chế quyền xem nội dung debug nhạy cảm; có review và retention thích hợp nếu được thu theo trường hợp ngoại lệ.
- Không xuất log chứa dữ liệu cá nhân sang monitoring SaaS ngoài mục đích được duyệt.

### 19.2. Backup và restore

Backup có thể chứa dữ liệu ở mọi nhãn. Nhân viên sao lưu hoặc vận hành restore **cần khả năng phục hồi**, không mặc nhiên cần xem nội dung từng hồ sơ. Hạn chế quyền export/download, quản trị khóa, tách vai trò và audit restore.

Sau restore, phải **áp lại trạng thái phân loại, ACL, thu hồi, retention và xóa** đã xảy ra sau snapshot. Một bản snapshot cũ không được trở thành cách truy cập hồ sơ mà người dùng hiện không còn được phép xem.

### 19.3. Test và staging

Developer cần kiểm thử quy tắc quyền và xử lý dữ liệu, không mặc nhiên cần **dữ liệu production thật**. Ưu tiên synthetic data; nếu trường hợp đặc biệt dùng dữ liệu có nguồn thật, phải đánh giá mục đích, biến đổi, đối tượng truy cập, khả năng tái định danh, retention, log và vendor.

### 19.4. Support và DBA access

Nhân viên support hoặc DBA không nên có quyền toàn bộ dữ liệu chỉ để giải quyết lỗi hiếm. Có thể cung cấp **view giảm dữ liệu, query theo incident, JIT grant có thời hạn và audit**, đồng thời tách người quản lý hạ tầng với người có thẩm quyền đọc nội dung khi khả thi.

## 20. Access review và thu hồi quyền dư

Need-to-know là yêu cầu **thay đổi theo công việc**, vì vậy không thể chỉ kiểm tra khi onboard rồi giữ grant vô thời hạn.

### Quy trình rà soát quyền

1. **Inventory quyền hiện hành**: nhóm, role, direct grants, service accounts, API keys, JIT grants, storage ACL và dữ liệu export.
2. **Gắn owner** cho từng loại tài sản và nhóm dữ liệu; xác định ai phê duyệt quyền đọc gốc hoặc export.
3. **Đối chiếu nhiệm vụ**: người dùng còn thuộc dự án, tenant, ca xử lý, ticket hoặc workflow liên quan không?
4. **Đối chiếu hành động**: còn cần `read_original`, `download`, `bulk_export` hay chỉ `read_masked`?
5. **Đánh giá thời hạn**: grant tạm, vendor account, token và quyền người nghỉ việc/đổi vị trí đã được thu hồi chưa?
6. **Rà soát quyền gián tiếp**: nhóm lồng nhau, admin, shared service account, cloud role, database view.
7. **Ghi quyết định**: keep/reduce/revoke/review, người duyệt, lý do, scope, thời điểm và policy version.
8. **Thực hiện và xác minh**: không coi “đã duyệt thu hồi” là hệ thống đã thu hồi thành công.
9. **Xử lý downstream**: cache/session/token, signed URL, copy/export và data processor chịu ảnh hưởng.
10. **Theo dõi drift**: quyền xuất hiện trở lại sau redeploy, sync nhóm, restore hoặc migration.

### Truy cập không dùng có thể là tín hiệu, không phải bằng chứng

Một tài khoản không đọc dữ liệu trong vài tháng có thể còn nhiệm vụ ứng cứu định kỳ. Ngược lại, một quyền được dùng hàng ngày có thể vẫn **vượt mục đích**. Không nên giữ/xóa grant chỉ dựa số lần sử dụng; cần owner xác nhận nhu cầu và mức rủi ro.

### Tài khoản dùng chung và delegated access

Khi nhiều người dùng chung credential, rất khó chứng minh ai cần biết gì. Nên ưu tiên danh tính cá nhân/workload riêng, phân quyền, delegated access có hạn định và audit liên kết người chịu trách nhiệm. Nếu hệ thống cũ bắt buộc dùng tài khoản chung, cần kiểm soát bù đắp và lộ trình giảm phụ thuộc.

## 21. Audit quyết định truy cập nhưng không sao chép dữ liệu

Audit cần đủ để phát hiện sai quyền và chứng minh hoạt động theo chính sách, nhưng chính nó cũng là tài sản phải phân loại, giới hạn truy cập và retention.

### Mẫu event giả lập

```yaml
event_id: ACCESS-DECISION-EXAMPLE-001
occurred_at: "2026-11-30T09:35:00+07:00"
actor_ref: SUPPORT-USER-EXAMPLE-007
actor_type: human
tenant_ref: TENANT-EXAMPLE-A

resource:
  asset_id: CASE-EXAMPLE-104
  asset_type: support_case
  classification_ref: CLASSIFICATION-V2
  resource_version: 12

request:
  action: read_masked
  activity_id: ACT-RESOLVE-CASE
  purpose_ref: approved_case_support
  destination: approved_support_ui

authorization:
  relationship_ref: ASSIGNMENT-EXAMPLE-104
  role_ref: assigned_support_agent
  policy_version: NEED-TO-KNOW-V3
  decision: ALLOW_MASKED
  reason_code: ASSIGNED_CASE_AND_PURPOSE_VALID

audit:
  correlation_id: CORR-EXAMPLE-001
  raw_record_in_audit: false
  raw_identity_document_in_audit: false
  retention_policy_ref: ACCESS-AUDIT-RETENTION
```

**Không ghi raw hồ sơ, số giấy tờ, password, token hoặc prompt** chỉ để chứng minh đã cho phép hay từ chối. `asset_id` hoặc `actor_ref` cũng có thể liên kết con người trong môi trường thực; giới hạn quyền và retention cho audit theo chính sách/ nghĩa vụ.

### Event allow không chứng minh toàn bộ chuỗi an toàn

Một quyết định `ALLOW_MASKED` trong API không có nghĩa object storage đã chặn direct download, job BI không xuất dữ liệu hoặc cache không chứa raw. Cần test và giám sát ở **các PEP thực tế**, nhất là đường bypass.

Khi access bị từ chối, có thể ghi security decision (resource ref, reason code, actor, time) theo nhu cầu điều tra, nhưng không tiết lộ thêm chi tiết tài nguyên cho người gọi nếu chính sách không cho phép.

## 22. Kết nối need-to-know với retention và xóa

**Quyền được đọc** và **quyền giữ dữ liệu** không phải một quyết định.

Một file có thể cần lưu vì nghĩa vụ đối soát nhưng nhân viên hỗ trợ không còn cần truy cập sau khi đóng ticket. Khi đó có thể:

- Thu hồi quyền tác nghiệp và giới hạn file trong vùng lưu có quyền chặt.
- Không sử dụng file cho purpose mới ngoài phạm vi được duyệt.
- Xác định ngày/sự kiện kết thúc retention theo chính sách riêng.
- Xóa/hạn chế bản tạm, cache, OCR, index, export và processor copies khi hết nhu cầu tương ứng.
- Audit trạng thái xóa và những ngoại lệ, không chép nội dung file.
- Khi backup restore, không phục hồi quyền cũ sai phạm vi.

Ngược lại, một người được phép đọc dữ liệu không có quyền quyết định **xóa bản chứng cứ còn nghĩa vụ lưu** nếu không có thẩm quyền. Các hành động `delete`, `restore` và `change_retention` cần quyền riêng; không suy ra từ `read`.

### Khi thu hồi quyền nhưng bản sao còn tồn tại

Thu hồi quyền đối với người A nên tác động ngay tới **API, download gateway, search và cache theo A** trong khả năng hệ thống. Nhưng bản CSV đã tải hoặc tài liệu đã gửi cho bên ngoài có thể không thu hồi được như quyền online. Cần quản lý việc export từ đầu, giới hạn bên nhận, retention và các quy trình xử lý sau chia sẻ; không hứa “revoke access” đồng nghĩa tất cả bản sao đã biến mất.

## 23. Kiểm thử need-to-know từ đầu tới cuối

Bộ kiểm thử nên sử dụng **hồ sơ, người dùng và token giả trong môi trường cô lập**, bao gồm tình huống được phép và không được phép.

| Kịch bản | Kỳ vọng |
| --- | --- |
| Nhân viên được phân công xem trạng thái đúng ticket/tenant | `ALLOW`, chỉ những field cần |
| Nhân viên đó xem bản liên hệ masked theo policy | `ALLOW_MASKED`, response không chứa raw field |
| Nhân viên đó tải ảnh giấy tờ gốc khi thiếu quyền | `DENY` cả ở API và object gateway |
| Nhân viên cùng vai trò nhưng không được phân công | `DENY` theo relationship |
| Nhân viên tenant A gọi ID hồ sơ tenant B | `DENY`; không lộ nội dung hoặc metadata nhạy cảm |
| Người có clearance cao nhưng khác compartment | `DENY` khi scope không thỏa |
| Reviewer có quyền bản gốc đúng hồ sơ, purpose và điều kiện | `ALLOW` theo policy, có audit tối thiểu |
| Request tự khai `purpose=approved` trong khi workflow không hợp lệ | `DENY`; mục đích do server xác minh |
| Client sửa `tenant_id` hoặc `assigned_agent_id` | Không thay nguồn quyền; `DENY` khi sai |
| API trả entity đầy đủ rồi frontend mới ẩn | Contract test thất bại, backend chỉ trả allowlisted fields |
| Endpoint search/filter cho phép phân trang mọi ticket | Phải áp row/resource scope cả ở count, list, facet và export |
| Signed URL tiếp tục tải raw sau khi quyền bị thu hồi | URL/đường gateway phải xử lý theo giới hạn hệ thống và policy |
| Cache câu trả lời của tenant A được dùng cho tenant B | Không có nội dung rò rỉ qua shared cache |
| RAG trả chunk của ticket ngoài quan hệ | Chặn trước prompt, kể cả snippet và citation |
| Model tool được truyền ID ngoài quyền của người hỏi | Tool tự kiểm tra authz và từ chối |
| Nhãn nguồn nâng nhưng index chưa reindex | Không dùng ACL cũ để phục vụ, cảnh báo pending |
| Service account BI muốn xuất raw identity document | `DENY` do ngoài purpose và action |
| Processor OCR mới nhận ảnh chưa có phê duyệt | `DENY/REVIEW` egress |
| Operator backup đọc content mà không có quyền nội dung | Không tự `ALLOW` chỉ vì quyền vận hành |
| Dev dùng bản production khách hàng để test | Không mặc định; review, ưu tiên synthetic data |
| Người chuyển bộ phận hoặc ticket chuyển người xử lý | Thu hồi/recompute grant và cache liên quan |
| JIT grant hết hạn khi người dùng còn session | `DENY` sau expiry, không tin UI state |
| Break-glass được kích hoạt không có incident/owner | Chặn hoặc cảnh báo theo policy khẩn cấp |
| PDP hoặc assignment registry lỗi | Không tự mở quyền; áp hành vi an toàn đã định |
| File hết retention nhưng vẫn giữ vì role có quyền xem | Retention/xóa thực thi theo policy riêng |
| Yêu cầu xóa có tài sản phải lưu theo nghĩa vụ | Không xóa sai; chuyển đúng quy trình với bằng chứng |

### Test chống IDOR/BOLA và bypass

Không chỉ thử UI. Hãy kiểm tra direct API, URL tải file, nested GraphQL resolver, query filter, cursor pagination, batch endpoint, search index, webhook và export. Một quy tắc `hasRole("support")` không bảo vệ đầy đủ nếu endpoint vẫn nhận ID của bất kỳ hồ sơ nào.

### Test thay đổi giữa chừng

- Ticket được chuyển cho người B trong khi A đang tải file.
- Label từ `INTERNAL` nâng lên `RESTRICTED` khi cache còn bản cũ.
- Người dùng bị thu hồi grant nhưng session/token vẫn còn hạn kỹ thuật.
- Approval có hiệu lực tại lúc yêu cầu nhưng hết hạn trước lúc export.
- Kết quả query phân trang xuất hiện record mới không thuộc scope.

Những race yêu cầu thiết kế **version, conditional access, giới hạn URL/cache và tái kiểm tra** phù hợp với từng mức rủi ro; không hứa có thể thu hồi ngay nội dung người dùng đã tải hoàn tất.

## 24. Các lỗi thiết kế thường gặp

1. **“Đã đăng nhập nên được xem”**: authentication không chứng minh nhu cầu.
2. **“Cùng role nên xem mọi record”**: thiếu tenant/resource/relationship.
3. **“Clearance cao thì tự được đọc”**: nhãn và nhu cầu cụ thể là hai điều kiện khác nhau.
4. **“Chỉ ẩn nút export”**: endpoint hoặc object URL trực tiếp vẫn mở.
5. **“Masking trên frontend là đủ”**: dữ liệu raw đã đi qua API và có thể vào log/cache.
6. **“Purpose là chuỗi client gửi”**: client có thể tự khai mục đích hợp lệ.
7. **“Admin hạ tầng có toàn quyền đọc nội dung”**: cần tách quyền vận hành và quyền dữ liệu khi khả thi.
8. **“Được xem tức được tải/chia sẻ”**: action phải kiểm tra riêng.
9. **“Chỉ kiểm tra ở controller”**: query layer, job, export, file service và RAG có thể bypass.
10. **“Chỉ kiểm tra tenant”**: cùng tenant vẫn cần phân công ticket, purpose và field scope.
11. **“JIT có thời hạn là đủ”**: grant toàn kho trong thời gian ngắn vẫn vượt need-to-know.
12. **“Break-glass cho tiện debug”**: không có điều kiện, hậu kiểm và thu hồi.
13. **“Service account không cần review”**: workload identity thường có quy mô truy cập lớn.
14. **“Dữ liệu đã vector hóa là vô danh”**: chunk, embedding, summary có lineage và rủi ro nguồn.
15. **“Đã thu hồi quyền ở IAM là xong”**: signed URL, cache, copy và token có thể còn hiệu lực.
16. **“Quyền xem quyết định retention”**: có thể giữ theo nghĩa vụ nhưng không còn quyền tác nghiệp.
17. **“Log/audit cần full payload”**: tạo thêm bản sao nhạy cảm không cần thiết.
18. **“Đã được phép đọc nên được phép dùng để train AI”**: training là hoạt động/purpose riêng.
19. **“Xóa nguồn làm mọi bản sao biến mất”**: backup, processor, BI, cache và export cần quản trị riêng.
20. **“Policy metadata = policy đã thực thi”**: phải có PEP và test quyền end-to-end.
21. **“Cấp quyền theo lần đăng nhập và không xem lại”**: nhiệm vụ, team, phân công và nhãn có thể thay đổi.
22. **“Deny mọi thứ để an toàn”**: làm gián đoạn nhiệm vụ hợp lệ; cần quyền tối thiểu nhưng đủ dùng và đường phê duyệt rõ.
23. **“Không quan tâm direct API/BOLA”**: một ID dự đoán được hoặc header giả có thể lách UI.
24. **“Cho phép khi thuộc tính lỗi”**: thiếu label/assignment metadata không tự đồng nghĩa được truy cập.

## 25. Bài thực hành tổng hợp

Một doanh nghiệp vận hành hệ thống bán hàng và hỗ trợ khách hàng. Các tài sản:

- **A — Ticket:** gồm trạng thái, tin nhắn, người được phân công, tenant và thời điểm.
- **B — Ảnh giấy tờ định danh:** được gửi chỉ cho những yêu cầu cần xác minh đặc biệt.
- **C — OCR text:** dữ liệu dẫn xuất từ B có thể chứa số định danh.
- **D — `verification_status`:** trạng thái đã xác minh từ workflow chuyên biệt.
- **E — Báo cáo tuần:** chỉ cần số ticket theo nhóm/tuần nhưng pipeline hiện có raw dữ liệu khách hàng.
- **F — RAG index:** tạo từ ticket và OCR text, thiếu ACL/tenant ở một số chunk.
- **G — Log, backup, test và processor OCR:** có thể giữ bản sao của B/C.
- **H — Service account BI:** có quyền đọc database production khá rộng.

Ba chủ thể:

1. **Nhân viên hỗ trợ S:** được phân công ticket `CASE-A` thuộc tenant X.
2. **Reviewer R:** được ủy quyền xác minh danh tính cho ticket `CASE-A` trong thời gian và mục đích cụ thể.
3. **Nhân viên hỗ trợ T:** cùng role với S nhưng chỉ phụ trách `CASE-B` của tenant Y.

Một đối tác giao dịch chỉ cần biết D. Nhóm BI cần E. Nhóm phát triển muốn dùng toàn bộ F để tạo chatbot nội bộ; đội vận hành muốn quyền đọc mọi tài liệu “để debug nhanh”.

### Nhiệm vụ

1. Lập ma trận **subject–resource–action–purpose–scope–duration** cho S, R, T, BI, processor và chatbot.
2. Xác định những trường tối thiểu S cần từ A/D, trường R cần từ B/C; phân biệt `read_masked` với `read_original` và `export`.
3. Thiết kế policy check cho đúng ticket, tenant, classification, purpose và quan hệ phân công; không tin client-supplied tenant/role.
4. Đề xuất API projection cho view trạng thái, luồng egress tối thiểu cho đối tác và dataset tổng hợp E cho BI.
5. Thiết kế cách xử lý F thiếu metadata quyền; nêu điều kiện để RAG được truy xuất chunk và cache.
6. Giải thích khi nào JIT cần thiết, ai duyệt, thời gian/scope và cách thu hồi.
7. Chỉ ra ít nhất tám test dương/âm, gồm cross-tenant, BOLA, export, provider, service account, revoked grant và source reclassification.
8. Mô tả vòng đời quyền sau đóng ticket và mối quan hệ với retention/xóa B/C/G.

### Gợi ý đáp án

| Chủ thể | Quyền tối thiểu gợi ý | Quyền không tự có |
| --- | --- | --- |
| **S** | Xem trạng thái và bản liên hệ đã giảm dữ liệu của CASE-A; đúng tenant/purpose | Tải B gốc, xem toàn bộ ticket tenant X hoặc Y |
| **R** | Xem tài liệu/trường thực sự cần đối chiếu trên CASE-A khi có entitlement và điều kiện hợp lệ | Dùng giấy tờ cho marketing, training hoặc export hàng loạt |
| **T** | Chỉ truy cập ticket được phân công ở tenant Y | Đọc CASE-A hoặc dữ liệu tenant X |
| **Đối tác** | Mã yêu cầu và trạng thái D cần cho hoạt động được duyệt | Ảnh B, OCR C, toàn bộ hồ sơ |
| **BI** | Dataset E được giảm dữ liệu và đánh giá khả năng suy luận | B/C hoặc raw customer profiles |
| **Chatbot/RAG** | Chỉ chunk được phép theo người hỏi, tenant, hồ sơ, purpose | F toàn kho thiếu ACL; retrieval không kiểm soát |
| **Processor OCR** | Input tối thiểu cho activity xác minh đã duyệt | Mục đích riêng hoặc dữ liệu của ticket khác |
| **SRE/DBA** | Metadata phục vụ vận hành, JIT có kiểm soát nếu thật sự cần hơn | Quyền đọc nội dung tất cả bản scan thường trực |

**Test dương:** S xem trạng thái CASE-A; R xem bản gốc B khi có quyền JIT đúng thời hạn; BI nhận thống kê E sau khi đã kiểm tra và duyệt; đối tác nhận đúng D tối thiểu.

**Test âm:** T gọi API CASE-A; S tải B gốc từ object URL; một client sửa tenant ID; service BI export C; chatbot tìm chunk từ CASE-B rồi đưa vào prompt; người dùng đọc lại cache sau thu hồi; processor nhận file khi chưa được duyệt; break-glass không có incident/approval phù hợp.

**Quyền và xóa:** Khi CASE-A đóng, rà soát thu hồi quyền tác nghiệp của S/R, invalidate URL và cache, xử lý bản tạm theo policy. B, C và G có thể có những điều kiện retention riêng; không tùy tiện xóa phần phải giữ hợp lệ, cũng không tiếp tục cho truy cập chỉ vì dữ liệu vẫn còn lưu. Những bản dẫn xuất F và bản sao processor cần theo dõi qua lineage.

### Câu hỏi tự kiểm tra

- Người có clearance `RESTRICTED` có được đọc mọi bản scan cùng nhãn không?
- Cấp role `support-agent` có đủ để người đó đọc bất kỳ ticket nào không?
- Một bản masked có thể thay thế mọi kiểm tra quyền đối với ticket không?
- Grant JIT đã hết hạn có tự xóa bản CSV người dùng đã tải trước đó không?
- RAG retrieval có được cho model xem chunk rồi nhờ prompt từ chối tiết lộ không?
- Giữ dữ liệu theo retention có đồng nghĩa mọi nhân viên vẫn cần được quyền đọc không?

Cả sáu câu trả lời đều là **không**. Need-to-know đòi hỏi quyết định theo **tài sản, nhiệm vụ, quan hệ, hành động, mục đích, phạm vi và thời gian**, với enforcement và kiểm thử ở từng điểm dữ liệu đi qua.

## Ghi nhớ

**Need-to-know là nguyên tắc chỉ cho chủ thể được biết đúng thông tin cần để hoàn thành nhiệm vụ được phép, đúng lúc và đúng phạm vi.** Nó bổ sung cho least privilege và classification: **đúng role hoặc clearance chưa đủ** nếu thiếu quan hệ nghiệp vụ, tenant, purpose và quyền cho hành động cụ thể. Hệ thống nên kết hợp RBAC/ABAC/ReBAC, field projection và masking có kiểm chứng, phân quyền tại API, database, storage, export, service và AI/RAG; dùng JIT, access review và thu hồi khi hết nhu cầu. Mọi dữ liệu nguồn và dẫn xuất, log, backup, môi trường test và processor phải được quản lý theo mục đích, nhãn, retention và xóa riêng để việc giới hạn quyền không dừng ở một nút trên giao diện.
