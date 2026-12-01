# Ngăn copy ra ngoài

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **ngăn copy dữ liệu ra ngoài** trong **Data Loss Prevention (DLP)**, hiểu đây là kiểm soát dữ liệu di chuyển khỏi phạm vi quản lý chứ không chỉ khóa phím Copy.
- Nhận diện kênh sao chép: **clipboard, download, export, print, USB, email, chat, cloud sync, share link, API/webhook, ETL/BI, log, screenshot, AI/RAG và môi trường test**.
- Phân biệt **data at rest, in use, in motion**, điểm chuyển quyền và vòng đời bản sao.
- Quyết định dựa trên **classification, tenant, subject, resource, relationship, purpose, action, recipient, destination, device posture và field/row scope**.
- Kết hợp **server-side authorization, least privilege, minimization, endpoint DLP, SaaS governance, egress filtering, approval/JIT và audit** thay vì phụ thuộc một kỹ thuật duy nhất.
- Giải thích giới hạn của chặn `Ctrl+C`, chặn chọn văn bản, watermark, chính sách screenshot, VDI và DLP content inspection.
- Thiết kế policy YAML, JSON Schema, pseudocode và test matrix bằng dữ liệu giả, kiểm tra đúng kênh và thời điểm thực thi.
- Quản trị false positive/false negative, ngoại lệ hợp lệ, incident response, recipient copies, retention và backup restore.
- Giao tiếp trung thực về giới hạn: **không có cơ chế phần mềm thông thường bảo đảm tuyệt đối rằng người đã xem thông tin sẽ không thể ghi lại bằng phương tiện khác**.

Bài thuộc chương **Data loss prevention** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mô-đun tập trung thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích xử lý và phạm vi chia sẻ; áp dụng masking, hạn chế thu thập, retention, xóa và bảo vệ log, bản sao, dữ liệu kiểm thử. **Ngăn copy ra ngoài** nối các nguyên tắc này với điểm thực thi: **một người có quyền xem dữ liệu không mặc nhiên có quyền mang dữ liệu sang môi trường, ứng dụng hoặc bên nhận khác**.

## 1. Copy ra ngoài là gì?

Một nhân viên hỗ trợ được phép xem một ticket có thể thực hiện:

1. Bôi đen văn bản rồi chọn Copy.
2. Copy bảng hoặc nội dung HTML có định dạng.
3. Tải tài liệu, export CSV, XLSX hoặc PDF.
4. In trang hoặc lưu bằng máy in ảo.
5. Chụp ảnh màn hình, quay màn hình, dùng điện thoại khác chụp.
6. Copy file từ máy sang ổ USB hoặc folder được đồng bộ cloud.
7. Dán nội dung vào email, chat, trình duyệt hay ứng dụng AI cá nhân.
8. Tạo liên kết công khai hoặc mời guest vào thư mục chia sẻ.
9. Dùng API/GraphQL tự động lấy từng trang dữ liệu.
10. Dùng webhook, job ETL, connector hoặc service account để chuyển hàng loạt.
11. Lấy lại raw content từ log, trace, cache, backup hoặc môi trường test.
12. Chuyển tiếp dữ liệu đã được bên thứ ba nhận sang nhà cung cấp phụ.

**Copy không đồng nghĩa chỉ clipboard.** Bản chất của rủi ro là **thông tin vượt ranh giới đã được duyệt và xuất hiện ở một nơi có người đọc, purpose, quyền, retention hoặc khả năng chia sẻ tiếp khác**.

### Tình huống minh họa

Support agent được giao hồ sơ `CASE-EXAMPLE-104` và chỉ cần biết:

```json
{
  "caseRef": "CASE-EXAMPLE-104",
  "verificationStatus": "REVIEW_REQUIRED"
}
```

Nếu ứng dụng cho phép agent tải toàn bộ ảnh giấy tờ, OCR text và email rồi dán vào công cụ AI chưa duyệt, vấn đề không nằm ở phím tắt Copy mà ở **quyền, dữ liệu được cung cấp, recipient và ranh giới egress**.

Một phương án tốt có thể là **trả status từ API theo đúng quyền**, thậm chí không cung cấp ảnh hoặc raw OCR text cho agent. Không có dữ liệu dư trong response thì nhiều đường sao chép không còn dữ liệu đó để lấy.

## 2. Dữ liệu at rest, in use và in motion

| Trạng thái | Ví dụ | Điểm kiểm soát |
| --- | --- | --- |
| **At rest** | Database, object storage, file server, SaaS, backup | Phân loại, quyền, mã hóa, retention |
| **In use** | App đang hiển thị, desktop, bộ nhớ, clipboard, VDI | Application permission, endpoint controls, session policy |
| **In motion** | HTTP response, email, file upload, API, webhook, SFTP | Egress policy, destination validation, DLP inspection, transport protection |

Một tài liệu có thể chuyển từ database (at rest) sang browser (in use), rồi thành file được tải xuống (in motion), sau đó lưu ở cloud cá nhân (at rest). **Một lớp kiểm soát tại database không đủ cho tất cả vòng đời.**

### Mã hóa khác với ngăn copy

TLS/mTLS bảo vệ một số rủi ro trên đường truyền. Mã hóa ổ đĩa có thể hỗ trợ bảo vệ khi thiết bị thất lạc. Nhưng người có quyền giải mã vẫn có thể copy hoặc chuyển tiếp nội dung. **Encryption không thay thế kiểm soát người nhận, hành động, mục đích và phạm vi dữ liệu**.

## 3. Ranh giới “bên ngoài” phải được định nghĩa

“Ra ngoài” không chỉ có nghĩa ra Internet. Cùng một cloud tenant hoặc cùng công ty vẫn có nhiều ranh giới quản trị.

| Luồng | Vì sao cần kiểm soát? |
| --- | --- |
| App nội bộ → clipboard OS | Ứng dụng khác hoặc clipboard history có thể đọc |
| Production → laptop developer | Quyền, môi trường và retention khác |
| Tenant A → tenant B | Nguy cơ lộ dữ liệu xuyên tenant |
| Web app → thư mục tải về | Hệ điều hành hoặc cloud sync có bản mới |
| Ticket → email cá nhân | Người nhận và lưu trữ không được duyệt |
| API nội bộ → vendor SaaS | Processor, subprocessor, vùng xử lý và retention |
| BI dashboard → public link | Audience mở rộng và khó thu hồi |
| AI prompt → model provider | Provider có chính sách log/training và bản sao riêng |
| DB → log collector | Collector có tập quyền và mục đích khác nguồn |
| VDI → clipboard local | Vượt ranh giới remote session |
| File server → removable media | Bản sao rời khỏi hạ tầng quản lý |

Một IP nội bộ hoặc domain email quen thuộc **không tự chứng minh đúng recipient và đúng mục đích**. Cần xem identity, project, contract, tenant và điểm lưu dữ liệu thực tế.

## 4. Data inventory cho DLP

Trước khi áp rule, cần biết tài sản nào đang được copy.

| Thuộc tính | Câu hỏi |
| --- | --- |
| `asset_id` / `asset_type` | Tài liệu, record, log, report hay dữ liệu dẫn xuất? |
| `data_owner` | Ai chịu trách nhiệm nội dung và chính sách? |
| `processing_activity_ref` | Thu/xử lý để làm gì? |
| `classification_ref` | Nhạy cảm đến mức nào, có compartment nào? |
| `tenant_ref` | Thuộc phạm vi tenant/tổ chức nào? |
| `field_schema_version` | Những field nào được phép đi ra? |
| `source_asset_ref` | Nguồn có thẩm quyền là đâu? |
| `derived_assets` | OCR, BI, chunk, export và cache nào được tạo? |
| `approved_recipient_refs` | Những đích nào được duyệt theo purpose? |
| `allowed_actions` | View, copy, download, bulk export, print, share? |
| `retention_policy_ref` | Bản chính và bản sao giữ bao lâu? |
| `lineage_ref` | Khi sửa/xóa/thu hồi tìm bản copy ở đâu? |

Một nhãn `RESTRICTED` giúp nhận diện dữ liệu cần bảo vệ, nhưng **không tự nói ai được gửi field nào tới recipient nào**.

### Nguồn DLP không nhìn thấy hết

Detector có thể tìm số điện thoại hoặc secret prefix, nhưng tài liệu nhạy cảm cũng có thể chứa:

- Free text kể chuyện hiếm.
- Ảnh, file scan, OCR hoặc audio.
- Metadata PDF, filename, EXIF, hidden sheets.
- Stable hash/token có khả năng liên kết.
- Kết quả suy luận hoặc trạng thái nhạy cảm không có regex.
- Dữ liệu kinh doanh có giá trị nhưng không khớp mẫu PII.

Không tự cho phép chia sẻ chỉ vì **không có pattern được phát hiện**. DLP content detection phải kết hợp với phân loại và chính sách truy cập.

## 5. Quyền xem và quyền copy là những action khác nhau

Một chính sách tốt tách:

- `read_masked` — xem trường đã được giảm dữ liệu.
- `read_restricted` — xem raw khi có nhu cầu được duyệt.
- `copy_text` — copy phần văn bản được phép.
- `download_file` — tải một tài sản.
- `print_document` — in hoặc tạo bản in.
- `bulk_export` — xuất nhiều records.
- `share_link` — cấp quyền cho người khác.
- `send_email_attachment` — chuyển file tới email.
- `send_to_processor` — gửi tới vendor/AI.
- `external_api_transfer` — egress qua service.
- `publish` — công bố rộng.
- `detokenize` — tra mapping để có raw value.

### Ma trận minh họa

| Chủ thể | Hành động | Quyết định tham khảo |
| --- | --- | --- |
| Agent đúng ticket | Xem status masked | `ALLOW_MASKED` |
| Agent đúng ticket | Copy raw giấy tờ vào email cá nhân | `DENY` |
| Reviewer chuyên trách | Xem tài liệu trong workflow | `ALLOW_RESTRICTED` có scope |
| BI analyst | Xuất full customer profile để tính COUNT | `DENY/REVIEW`, dùng aggregate |
| Notification service | Gửi status tới processor đã duyệt | `ALLOW_MINIMIZED` |
| Guest ngoài dự án | Download file restricted | `DENY` |
| Job test | Copy production snapshot lên laptop | `DENY/REVIEW`, ưu tiên synthetic |
| Khẩn cấp có căn cứ | Export một tập chứng cứ xác định | `BREAK_GLASS` khi đúng điều kiện |

**Có quyền `read_restricted` không tạo quyền `bulk_export`.** Một role “admin” kỹ thuật cũng không mặc nhiên được dùng nội dung cho mọi mục đích.

## 6. Chính sách đa chiều: subject, asset, purpose, recipient

```text
CopyDecision = Policy(
  subject, role, relationship, session,
  source_asset, classification, tenant,
  requested_action, approved_purpose,
  field_set, record_scope, volume,
  recipient_identity, destination, channel,
  device_posture, time, policy_version
)
```

Không cộng điểm kiểu “clearance cao bù được sai tenant”. **Sai recipient, sai purpose hoặc sai resource** phải được xử lý theo chính sách, dù người gửi có quyền truy cập nội bộ.

### Những câu hỏi bắt buộc

1. **Ai** đang thực hiện, danh tính có được xác minh không?
2. **Dữ liệu nào** và thuộc nhãn/tenant nào?
3. **Hành động nào**: xem, copy, in, tải, export, gửi, publish?
4. **Mục đích nào** được cho phép?
5. **Bên nhận nào** là thực thể cụ thể, không chỉ domain?
6. **Khối lượng và trường dữ liệu** có thực sự cần?
7. **Thiết bị/phiên** có phù hợp với rủi ro?
8. **Thời hạn** quyền/copy tồn tại?
9. **Bản sao phụ** ở recipient, log, backup và processor được quản lý ra sao?

Nếu thiếu metadata quan trọng, không fallback sang `ALLOW_ALL`. Có thể trả `DENY` hoặc `REVIEW_REQUIRED` tùy policy và risk.

## 7. Kiến trúc PEP/PDP nhiều lớp

```mermaid
flowchart TD
  USER["Actor / workload identity"] --> APP["Browser, desktop, API, export"]
  APP --> PDP{"PDP: actor, asset, purpose, action, recipient?"}
  IAM["IAM, assignment, device posture"] --> PDP
  META["Data inventory, label, tenant, source version"] --> PDP
  REG["Recipient registry + share contract"] --> PDP
  PDP -- "DENY / REVIEW" --> STOP["Không cung cấp payload / chuyển approval"]
  PDP -- "ALLOW và obligations" --> MIN["Field/row projection, mask, aggregate"]
  MIN --> PEP["PEP: API, file gateway, connector"]
  PEP --> EP["Endpoint, clipboard, print, USB controls"]
  PEP --> NET["Email/SaaS/network egress DLP"]
  EP --> OUT["Đích được duyệt"]
  NET --> OUT
  PEP --> AUD["Audit metadata"]
  OUT --> LIFE["Retention, revoke, copy reconciliation"]
```

- **PDP:** đánh giá chính sách và trả quyết định.
- **PEP:** thực thi ở đúng điểm đường dữ liệu đi qua.
- **PIP:** nguồn thông tin role, nhãn, assignment, recipient, purpose.
- **PAP:** nơi owner quản lý/version policy.
- **DLP:** hỗ trợ phát hiện, chặn/cảnh báo theo content và context.
- **Audit:** ghi kết quả có thể chứng minh, không ghi raw content nếu không cần.

Không có một điểm thực thi nhìn thấy mọi đường. Chính sách UI không tự áp dụng cho API. Một agent endpoint không tự áp dụng cho server-side webhook. Một network gateway không chắc xem được mọi nội dung mã hóa.

## 8. Quyết định phản ứng theo rủi ro

| Decision | Dùng khi | Lưu ý |
| --- | --- | --- |
| `ALLOW_MINIMIZED` | Đúng purpose, recipient, scope | Chỉ field/record được duyệt |
| `ALLOW_MASKED` | Người nhận cần một phần biểu diễn | Masked chưa chắc anonymous |
| `WARN` | Có nguy cơ nhầm đích nhưng không bị cấm tuyệt đối | Không làm bypass hard-deny |
| `JUSTIFICATION_REQUIRED` | Có nhu cầu hợp lệ cần lý do | Reason code, scope |
| `APPROVAL_REQUIRED` | Recipient mới, bulk hoặc tài liệu rất nhạy cảm | Owner, thời hạn, audit |
| `QUARANTINE/REVIEW` | Chưa phân loại được hoặc nghi vấn | Không giữ raw vô hạn |
| `BLOCK` | Sai quyền, tenant, recipient hoặc purpose | Không tạo payload mới nếu có thể |
| `BREAK_GLASS` | Quy trình khẩn cấp đã được phê duyệt | JIT, giới hạn và hậu kiểm |

Một chương trình DLP có hiệu quả cần **đường hợp lệ đủ nhanh**. Nếu cứ block mà không hỗ trợ giải quyết yêu cầu đúng, người dùng có thể chuyển sang shadow SaaS ngoài kiểm soát.

## 9. Chặn Ctrl+C trong browser không phải biên bảo mật

Một ứng dụng web có thể xử lý sự kiện `copy`, `cut`, `paste`, context menu hoặc selection. Tuy nhiên:

- Nội dung raw có thể đã đến browser qua network response.
- Người dùng có thể thấy dữ liệu trong developer tools, cache, HTML/DOM.
- Trang có thể bị in/lưu, chụp màn hình hoặc quay màn hình.
- Extension và công cụ hỗ trợ có thể truy cập nội dung được hiển thị.
- JavaScript handler có thể không chạy hoặc bị thay đổi.
- API có thể được gọi trực tiếp thay vì nhấn nút UI.
- Camera ngoài có thể chụp pixel đã hiển thị.

**Chặn `Ctrl+C` chỉ là một điều chỉnh UI**; không phải bằng chứng dữ liệu không thể rời khỏi ứng dụng.

### Biện pháp có giá trị hơn

1. Server trả **đúng field** mà user được phép.
2. Mask/omit tại backend hoặc truy vấn nguồn.
3. Download/export có action và PEP riêng.
4. Giới hạn số bản ghi và quyền tìm kiếm hàng loạt.
5. Cache theo tenant/user/policy/version khi phù hợp.
6. Với thiết bị quản lý, dùng endpoint/enterprise browser policy đã được kiểm thử.
7. Watermark và audit hỗ trợ răn đe/truy vết, không bảo đảm chặn tuyệt đối.

Không tùy tiện vô hiệu hóa chọn/copy mọi văn bản vì có thể ảnh hưởng **accessibility và công việc hợp lệ**.

## 10. Clipboard: dữ liệu thoát khỏi phạm vi ứng dụng

Clipboard có thể mang text, HTML, hình ảnh, file reference và những định dạng phong phú.

| Đường | Rủi ro |
| --- | --- |
| Copy text | Dán vào email/chat cá nhân |
| Copy rich text | Mang hidden links/table metadata |
| Copy image | Nội dung trở thành pixel không dễ quét text |
| File copy | Tạo bản mới ở local/removable media |
| Clipboard history | Dữ liệu tồn tại sau thao tác |
| Cloud clipboard | Đồng bộ qua thiết bị/tài khoản |
| Remote clipboard | Vượt ranh giới VDI/local |
| Ứng dụng nền | Có thể truy cập clipboard theo quyền OS |

### Thiết kế kiểm soát

- Trên **managed endpoint**, cân nhắc app-to-app restrictions theo policy và hỗ trợ của OS/agent.
- Với **remote desktop/VDI**, xét clipboard redirection, file transfer và drive mapping.
- Với **unmanaged endpoint**, giảm nội dung hiển thị và hạn chế raw download.
- Xem **cloud clipboard sync** và quyền ứng dụng nhận.
- Kiểm thử trên phiên bản OS, browser, ứng dụng và agent thực.
- Ghi nhận giới hạn: không có agent nào bảo đảm kiểm soát mọi clipboard format ở mọi môi trường.

Không dựa vào một sự kiện clipboard của trình duyệt để kiểm soát file tải về, API response hoặc screenshot.

## 11. Chụp màn hình, quay màn hình và camera ngoài

Khi một người nhìn thấy dữ liệu, họ có thể:

- Dùng screenshot tool của OS.
- Chụp bằng phần mềm họp hoặc screen recorder.
- Chụp qua camera/điện thoại thứ hai.
- Ghi chép thủ công phần thông tin đã đọc.

Một số OS/app framework có tùy chọn hạn chế screenshot hoặc window capture ở **một số kênh**. Khả năng thực tế phụ thuộc nền tảng và phiên bản, và **không cản được camera ngoài hay mọi hình thức ghi lại**.

### Phòng vệ thực tế

- Không hiển thị raw nếu không cần.
- Chỉ hiện một phần record/field phù hợp tác vụ.
- Yêu cầu step-up cho reveal nhạy cảm khi policy phù hợp.
- Chống truy vấn hàng loạt, áp quota/rate theo scope.
- Watermark cá nhân hóa khi có căn cứ, hiểu đây là **răn đe/hỗ trợ điều tra**, không phải công cụ ngăn tuyệt đối.
- Dùng môi trường quản lý cho tác vụ rủi ro cao.
- Có quy trình báo cáo và điều tra khi nghi copy trái phép.

Watermark có actor/session ID cũng có thể là metadata liên quan cá nhân, cần quyền và retention riêng.

## 12. Endpoint DLP và quản lý thiết bị

Các kênh cần xem xét với thiết bị được quản lý:

- Copy file sang USB/removable media.
- Upload file lên cloud drive hoặc dịch vụ cá nhân.
- Print đến máy in thật hoặc máy in ảo.
- Paste sang ứng dụng không được duyệt.
- Sync file sang cloud account khác.
- Chia sẻ qua Bluetooth hoặc cơ chế file transfer tùy nền tảng.
- Remote desktop clipboard, mapped drive, peripheral redirection.
- Truy cập bằng app native không nằm trong phạm vi hỗ trợ của agent.

### Ma trận endpoint

| Bối cảnh | Quyết định tham khảo |
| --- | --- |
| Device không quản lý và dữ liệu restricted | Giảm view, chặn raw download hoặc yêu cầu managed session |
| USB chưa được phê duyệt | Block/review theo policy |
| Copy sang app đã quản lý cho đúng case | Có thể allow |
| Paste sang app/cloud cá nhân | Chặn theo khả năng kiểm soát và ngữ cảnh |
| Print restricted document | Action riêng; approval hoặc block |
| Agent offline | Policy offline được định nghĩa và kiểm thử |
| Vendor được duyệt có thiết bị phù hợp | Allow minimized theo contract |
| File đã tải trước khi revoke | Không hứa file tự biến mất |

**Không phải mọi OS, license hoặc endpoint agent hỗ trợ các chức năng giống nhau.** Phải test thực, không tuyên bố kiểm soát rộng hơn khả năng quan sát/thực thi.

### BYOD

Trên laptop/điện thoại cá nhân, tổ chức thường không quản lý được toàn bộ clipboard, file, sync và ứng dụng. Có thể dùng web view giảm dữ liệu, device compliance requirement, VDI hoặc hạn chế download. Nhưng camera ngoài và bản đã chụp vẫn là giới hạn.

## 13. USB, file và cloud sync

Một file được tải từ ứng dụng có thể chuyển tiếp sang ổ USB hoặc thư mục tự động đồng bộ cloud cá nhân.

### Phòng vệ nhiều lớp

1. **Application:** chỉ tạo export nếu thật cần, query projection tối thiểu.
2. **Storage:** file tạm có owner, scope, TTL, quyền và audit.
3. **Endpoint:** removable media/cloud sync policies tùy nền tảng.
4. **SaaS:** giới hạn tài khoản/đích, guest/public sharing.
5. **Egress:** kiểm recipient/destination, không chỉ phần mở rộng file.
6. **Lifecycle:** biết bản nào còn ở log, cache, backup, processor.

Không chỉ dựa vào đuôi `.pdf` hay `.csv`: file có thể chứa archive, nội dung nhúng hoặc được đổi tên. Cũng không coi **USB mã hóa** là giấy phép chuyển dữ liệu: bên có khóa vẫn có thể đọc và dùng lại.

### File được sync tự động

Một download folder có thể là thư mục sync dù người dùng không bấm Upload. Kiểm tra phạm vi account, vùng lưu và đường chia sẻ tiếp của sync client. Nếu không kiểm soát được destination, ưu tiên **không cho tải raw** trong use case không cần.

## 14. Print, PDF ảo và export

Tắt Download nhưng vẫn cho Print có thể tạo đường export khác. Các format mang metadata ngoài phần hiển thị:

| Định dạng | Nội dung dễ bỏ sót |
| --- | --- |
| CSV | Cột dư, cell chứa công thức, filename |
| XLSX | Hidden rows/sheets, comments, formulas, metadata |
| PDF | Text layer, annotation, embedded attachments, author |
| Image | EXIF, khuôn mặt, QR code, hình nền |
| ZIP | File phụ, tên file, archive lồng |
| HTML | Hidden DOM, data attributes, comment |
| Dashboard screenshot | Nhóm nhỏ hoặc giá trị nhạy cảm trong biểu đồ |

**Che bằng hình chữ nhật trong PDF không bảo đảm text layer bị xóa.** Cần validate artifact thật.

### Export pipeline mẫu

```text
Export request
 -> Authenticate + authorize actor/resource/action/tenant
 -> Verify purpose, recipient, scope, approval
 -> Query approved rows and fields
 -> Mask/redact/aggregate if required
 -> Create temporary artifact with TTL and access control
 -> Validate output contents and metadata
 -> Share via approved destination/download gateway
 -> Audit delivery, revoke and cleanup
```

Bulk export có nguy cơ khác với đọc một record. Cần giới hạn khối lượng, window, rate và quyền riêng.

## 15. Email và ứng dụng cộng tác

Các rủi ro:

- Autocomplete nhầm người nhận.
- Mailing list chứa người ngoài dự kiến.
- Forwarding rule ra tài khoản cá nhân.
- Shared mailbox và email archive lưu bản sao.
- Attachment được tải hoặc chuyển tiếp không kiểm soát.
- Guest/public link mở cho audience rộng.
- App chat có preview, AI integration, search và data retention riêng.

### Chính sách chia sẻ

- Xác minh **recipient cụ thể** theo identity/registry, không chỉ email domain.
- Đánh giá content, classification, purpose, owner và hợp đồng.
- Giảm file/field trước khi gửi.
- Dùng share link có xác thực và expiry nếu phù hợp, thay raw attachment.
- Xác minh forwarding/guest permissions, onward transfer và processor retention.
- Ghi metadata audit, không sao chép attachment vào log cảnh báo.
- Có correction/deletion notice và reconciliation khi nguồn thay đổi.

**Thu hồi link hoặc “recall email” không tự xóa bản đã tải hoặc chuyển tiếp.** Cần tách online access revoked và recipient copy deletion.

## 16. API/webhook/service-to-service cũng là copy

Một service có thể xuất dữ liệu qua REST, GraphQL, gRPC, event bus, SFTP hoặc webhook mà không có thao tác clipboard.

### Rủi ro

- Endpoint đọc trả cả entity.
- GraphQL nested resolver thiếu field-level authorization.
- Job export dùng service account rộng.
- Webhook serialize full customer profile cho recipient chỉ cần status.
- Retry/DLQ chứa raw payload.
- URL recipient do client nhập, không kiểm destination.
- SDK/HTTP client log request hoặc response.
- Cache/index giữ bản cũ sau revoke.
- Agent AI gọi tool bằng quyền backend thay vì theo caller.

### Contract tối thiểu

Ví dụ vendor đã được duyệt chỉ cần status của đúng case:

```json
{
  "eventId": "EVT-EXAMPLE-104",
  "eventType": "case.verification.completed",
  "caseRef": "CASE-EXAMPLE-104",
  "verificationStatus": "REVIEW_REQUIRED",
  "occurredAt": "2026-11-30T10:00:00+07:00"
}
```

`caseRef` vẫn có thể liên kết tới một người; payload ít field **không tự anonymous**. Phải kiểm purpose, recipient, tenant và retention.

### JSON Schema chặn field mới ngoài contract

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "additionalProperties": false,
  "required": ["eventId", "eventType", "caseRef", "verificationStatus", "occurredAt"],
  "properties": {
    "eventId": {"type": "string"},
    "eventType": {"const": "case.verification.completed"},
    "caseRef": {"type": "string", "maxLength": 64},
    "verificationStatus": {
      "type": "string",
      "enum": ["VERIFIED", "REJECTED", "REVIEW_REQUIRED"]
    },
    "occurredAt": {"type": "string"}
  }
}
```

`additionalProperties: false` chỉ có tác dụng nếu validator thực sự chạy. Nó không bảo đảm đúng recipient hay actor có quyền; phải kết hợp PEP/PDP.

### SSRF và destination registry

Không tự lấy `recipientUrl` của client để gửi nội dung nhạy cảm. Sử dụng registry đích được duyệt, xác minh redirect/DNS/network egress và credential. **Một endpoint dùng mTLS nhưng ở sai tổ chức vẫn là sai recipient**.

## 17. DLP content detection có false positive và false negative

| Kỹ thuật | Phát hiện được gì? | Giới hạn |
| --- | --- | --- |
| Regex/pattern | Email, ID theo pattern, secret prefix | False positive/negative, format lạ |
| Dictionary/keyword | Từ khóa và tên tài liệu | Thiếu ngữ cảnh |
| Classification label | Nhãn do owner gắn | Thiếu/sai nhãn hoặc bị thay |
| Exact data match | Khớp nguồn đã biết | Cần bảo vệ dataset/fingerprint tham chiếu |
| Document fingerprint | Bản tương tự một tài liệu | Biến đổi/nén có thể ảnh hưởng |
| OCR/image analysis | Nội dung trong ảnh scan | Chất lượng ảnh, ngôn ngữ, tốc độ |
| ML classifier | Free text/loại dữ liệu | Drift, false positives, giải trình |
| Context rules | Actor, recipient, purpose | Phụ thuộc metadata đáng tin |
| Anomaly detection | Bulk export, volume tăng, đích mới | Chỉ là tín hiệu, không tự chứng minh leak |

### False positive

Một file **synthetic** có mẫu giống ID bị chặn. Giải pháp không phải tắt DLP toàn bộ mà đánh giá nguồn, mục đích, môi trường test, scope exception và rủi ro.

### False negative

Một ảnh chụp giấy tờ hoặc file nén có PII mà detector không nhìn thấy. Không nên mặc định allow chỉ vì **không có match**; phân loại nguồn, action và recipient vẫn phải được kiểm.

### Nội dung mã hóa

Network sensor có thể không đọc được ciphertext. Thay vì giải mã mọi thứ không có giới hạn, chọn enforcement **trước mã hóa, tại ứng dụng hoặc endpoint có thẩm quyền**, cộng network destination policy. File không thể quét nên được xử lý theo policy/risk, không tự coi là không nhạy cảm.

## 18. VDI, remote session và màn hình hạn chế

VDI có thể giữ phần lớn dữ liệu trong hạ tầng quản lý, giảm nhu cầu chuyển raw file xuống local. Cần xét:

- Clipboard redirection.
- File upload/download giữa remote và local.
- Drive mapping.
- Printer redirection.
- USB/peripheral mapping.
- Screen capture/recording ở local.
- Browser/download/email trong remote desktop.
- Session recording/logging và quyền quản trị.
- Accessibility và khả năng hoàn thành tác vụ hợp lệ.

Ngay cả VDI có chính sách khóa clipboard/print vẫn **không thể ngăn tuyệt đối một người dùng camera ngoài chụp màn hình**. Vì vậy phải tiếp tục tối thiểu hóa dữ liệu hiển thị và quản trị quyền.

## 19. AI/LLM và RAG: paste vào prompt cũng là egress

Người dùng copy nội dung ticket vào chatbot cá nhân là một hành vi chuyển dữ liệu. Ứng dụng nội bộ tự gọi model provider cũng có thể tạo trust boundary mới.

### Một số nơi dữ liệu còn lại

- Prompt và tool arguments.
- Model response/answer cache.
- RAG chunks, embeddings và source references.
- Agent trace, telemetry, error logs.
- Provider-side retention, training/evaluation.
- File upload và temporary assets của provider.
- Dữ liệu đưa tiếp tới subprocessor.

### Luồng giảm dữ liệu trước provider

```mermaid
flowchart TD
  SRC["Nguồn: nhãn, tenant, ACL, source version"] --> AUTH{"Caller có quyền với source/action?"}
  USER["Caller + purpose"] --> AUTH
  AUTH -- "Không" --> STOP["Không lấy/không chuyển"]
  AUTH -- "Có" --> RET["Retrieve đúng resource/chunk"]
  RET --> MIN["Field projection + redaction/aggregation"]
  MIN --> DEST{"Provider/tool đã được duyệt cho purpose?"}
  DEST -- "Không" --> STOP
  DEST -- "Có" --> CALL["Gọi provider qua approved egress"]
  CALL --> OUTPUT["Kiểm answer/citation/recipient"]
  OUTPUT --> AUD["Metadata audit, hạn chế raw prompt logs"]
  SRC --> CHANGE["Source đổi nhãn, revoke, xóa"]
  CHANGE --> RET
  CHANGE --> OUTPUT
```

**Không đưa chunk ngoài quyền vào prompt rồi chỉ dẫn model “đừng tiết lộ”.** Dữ liệu đã vượt ranh giới ở thời điểm model nhận prompt.

### Không cần model thì không chuyển

Nếu chỉ cần kiểm `verificationStatus`, hãy dùng API trạng thái đúng quyền. Không cần gửi ảnh giấy tờ hoặc OCR text cho model. Trường hợp model cần thiết, chỉ gửi các field/chunk được duyệt, kiểm provider, region, retention và quyền sử dụng input cho các mục đích khác.

## 20. Production sang test/staging cũng là một đường copy

Dữ liệu được copy từ production tới laptop developer hoặc hệ thống thử nghiệm có thể gặp quyền rộng, log không được rà soát, backup không được kiểm soát hoặc gửi ra endpoint thật.

### Thứ tự ưu tiên

1. Dùng **synthetic fixtures** khi chỉ cần schema, format, tình huống lỗi và quan hệ bảng.
2. Chọn dữ liệu giả với tenant, user, email, phone và keys thuộc môi trường test.
3. Dùng sandbox credentials và provider test endpoints.
4. Không copy raw production data sang local chỉ vì tiện tái hiện lỗi.
5. Khi thực sự cần một tập có nguồn từ production, phải có purpose, owner, approval, transformation và privacy review.
6. Kiểm soát source-to-test transfer, chứ không đợi bản raw tới test rồi mới mask.
7. Quản lý test retention, CI artifact, issue attachment, log và snapshots.
8. Xác minh không có stable pseudonyms, free text hoặc quasi-identifiers giúp tái định danh ngoài phạm vi.

**Dữ liệu được masking/pseudonymization không tự thành anonymous.** Một mã hash ổn định giữa production/test vẫn có thể liên kết các hoạt động và tạo rủi ro.

## 21. DLP audit không được lưu thêm bản raw

DLP có thể phát hiện một payload nhạy cảm và báo alert. Nếu hệ thống đính kèm **toàn bộ nội dung bị chặn** trong alert, bản báo cáo hoặc ticket, nó lại tạo một kho raw dữ liệu mới.

### Nên ghi metadata gì?

| Trường | Vai trò |
| --- | --- |
| `event_id` / `correlation_ref` | Truy vết và dedup |
| `asset_ref` / `classification_ref` | Tài sản và nhãn |
| `actor_ref` / `workload_ref` | Ai thực hiện |
| `tenant_ref` | Phạm vi nguồn |
| `action` / `channel` | Copy, print, export, upload... |
| `recipient_ref` / `destination_ref` | Đích dự kiến/thực |
| `policy_id` / `policy_version` | Quy tắc được dùng |
| `decision` / `reason_code` | Allow, block, review |
| `detector_signal_code` | Loại dấu hiệu, không raw value |
| `outcome` | Chặn ở đâu, có gửi hay chưa |
| `exception_ref` | Phê duyệt hợp lệ nếu có |
| `copy_reconciliation_state` | Có bản phụ chưa xử lý không |
| `retention_policy_ref` | Vòng đời audit |

Nếu incident response cần bằng chứng gốc, phải có **restricted evidence store** với quyền, owner, thời hạn và kiểm soát tính toàn vẹn. Đừng đưa ảnh giấy tờ, token, mật khẩu, OCR text vào dashboard DLP chung.

### Một lệnh “block” vẫn có giới hạn

Ứng dụng có thể chặn gửi file ra ngoài, nhưng một file raw đã được tạo ở staging trước lúc block hoặc tồn tại trong log. Audit phải ghi **chặn thành công ở điểm nào**, không tuyên bố mọi bản sao đều vắng mặt nếu chưa kiểm tra.

## 22. Policy YAML cho ngăn copy ra ngoài

Mẫu sau mô tả yêu cầu chính sách, **không phải cấu hình trực tiếp của một sản phẩm DLP**.

```yaml
copy_egress_policy:
  policy_id: DLP-RESTRICTED-CASE-EXAMPLE-V1
  status: DRAFT_FOR_REVIEW
  owner_role: data-protection-owner
  processing_activity_ref: ACT-SUPPORT-CASE-HANDLING

  source:
    asset_type: restricted_case_data
    classification_ref: RESTRICTED-CASE
    tenant_scope: authorized_case_only
    source_version_required: true
    identity_image_to_support_export: forbidden

  subject:
    require_authentication: true
    require_case_relationship: true
    action_entitlement_required: true
    deny_if_unknown_scope: true

  device:
    bulk_export_requires_managed_device: true
    unmanaged_endpoint_raw_download: forbidden
    clipboard_inter_app_control:
      enabled_where_supported: true
      limitations_documented: true

  actions:
    read_status:
      decision: allow_minimized
      fields: [case_ref, case_status]
    copy_raw_document:
      decision: deny
    bulk_export:
      decision: approval_required
      require_purpose_and_volume_review: true
    external_webhook:
      decision: allow_only_with_recipient_contract
    public_link:
      decision: deny_for_restricted_assets

  recipient:
    registry_approval_required: true
    arbitrary_client_url: forbidden
    personal_cloud_destination: forbidden
    onward_transfer_review_required: true

  output:
    minimize_before_egress: true
    unknown_fields: deny_or_omit
    raw_payload_in_log: forbidden
    masking_not_assumed_anonymity: true

  exceptions:
    require_owner_approval: true
    require_justification: true
    time_limited: true
    scope_limited: true
    review_after_use: true

  lifecycle:
    source_retention_ref: CASE-DATA-RETENTION
    export_retention_ref: CASE-EXPORT-RETENTION
    processor_deletion_follow_up: required
    restore_reconciliation: required

  audit:
    metadata_only: true
    audit_retention_ref: DLP-AUDIT-RETENTION

  governance:
    policy_version: 1
    reviewer_role: privacy-and-security
    approval_ref: null
    integration_test_ref: null
```

### Cách đọc policy

- `DRAFT_FOR_REVIEW` cùng `approval_ref: null`: chưa có phê duyệt production.
- `deny_if_unknown_scope`: không fallback mở quyền khi thiếu owner/tenant/classification.
- `clipboard_inter_app_control`: có thể cần endpoint agent phù hợp và chỉ hiệu lực ở một tập kênh đã được kiểm chứng.
- `bulk_export` là quyền khác với `read_status`.
- `minimize_before_egress` nên thực thi ở nguồn/API/exporter, không chờ network DLP quét payload raw.
- `processor_deletion_follow_up`: không báo đã xóa tất cả khi mới gửi một notice cho bên nhận.
- YAML mô tả ý định; **phải có PEP, tests và vận hành thật** mới là kiểm soát.

## 23. Pseudocode quyết định chuyển dữ liệu qua API

Ví dụ dùng Python để minh họa logic **kiểm nguồn, người gửi, người nhận và field set trước khi gọi egress**.

```python
def transfer_case_status(
    caller, case_ref, recipient_ref,
    identity, repository, policy, recipients, egress, audit
):
    subject = identity.resolve_verified(caller)
    if subject is None:
        return {"status": "DENIED"}

    # Không tin URL tùy ý, purpose hoặc tenant do client gửi.
    recipient = recipients.get_approved(recipient_ref)
    if recipient is None or not recipient.active:
        return {"status": "RECIPIENT_REVIEW_REQUIRED"}

    case = repository.load_authoritative_case_metadata(case_ref)
    if case is None:
        return {"status": "DENIED_OR_NOT_FOUND"}

    decision = policy.evaluate(
        actor_ref=subject.id,
        action="external_status_transfer",
        tenant_ref=case.tenant_ref,
        asset_ref=case.asset_ref,
        classification=case.classification_ref,
        relationship=case.assignment_ref,
        purpose_ref="approved_case_notification",
        recipient_ref=recipient.id,
        source_revision=case.revision,
    )
    if not decision.allowed:
        audit.record_metadata(
            action="external_status_transfer",
            asset_ref=case.asset_ref,
            decision="DENY",
            reason_code=decision.reason_code,
        )
        return {"status": "DENIED"}

    # Chỉ fetch cột đã được duyệt thay vì tải full customer entity.
    payload = repository.fetch_approved_case_projection(
        asset_ref=case.asset_ref,
        tenant_ref=case.tenant_ref,
        expected_revision=case.revision,
        allowed_fields=decision.field_allowlist,
    )
    if payload is None:
        return {"status": "STALE_SOURCE_OR_NOT_FOUND"}

    if not policy.validate_destination_and_payload(
        decision, recipient, payload
    ):
        return {"status": "EGRESS_BLOCKED"}

    outcome = egress.send_with_approved_contract(
        recipient=recipient, payload=payload
    )
    audit.record_metadata(
        action="external_status_transfer",
        asset_ref=case.asset_ref,
        recipient_ref=recipient.id,
        decision="ALLOW",
        outcome=outcome.status,
    )
    return {"status": "TRANSFER_ATTEMPTED", "delivery": outcome.status}
```

**Đây là pseudocode**, chưa triển khai transactional outbox, idempotency, retries, race, timeout hoặc recipient acknowledgment. Một bản production cần:

- Kiểm quyền tại **điểm gửi**, không chỉ lúc tạo job.
- Giới hạn source revision; tránh phát lại dữ liệu đã bị sửa/thu hồi.
- Recipient endpoint từ registry, chống redirect ngoài scope và SSRF.
- Giữ payload retry/DLQ tối thiểu theo policy.
- Kiểm schema/contract tại egress.
- Không dùng một credential service account quyền toàn dữ liệu để bypass resource scope.
- Ghi audit outcome thực tế, `ATTEMPTED` không bằng `DELIVERED`.

## 24. Mã Java minh họa: DTO xuất dữ liệu tối thiểu

Thay vì trả entity raw từ backend cho agent hoặc export worker, một ứng dụng Spring Boot có thể tạo **DTO chỉ chứa trường được duyệt**.

```java
package example.dlp;

public record CaseStatusView(
    String caseRef,
    String verificationStatus
) {}
```

Service minh họa:

```java
package example.dlp;

public final class CaseStatusService {

    private final CaseRepository repository;
    private final SharePolicy sharePolicy;

    public CaseStatusService(
        CaseRepository repository,
        SharePolicy sharePolicy
    ) {
        this.repository = repository;
        this.sharePolicy = sharePolicy;
    }

    public CaseStatusView getStatus(
        VerifiedActor actor,
        String caseRef
    ) {
        CaseMetadata meta = repository.findMetadata(caseRef)
            .orElseThrow(() ->
                new AccessDeniedException("NOT_FOUND_OR_DENIED"));

        boolean allowed = sharePolicy.canReadStatus(
            actor,
            meta.tenantRef(),
            meta.caseRef(),
            meta.classificationRef(),
            "support_case_handling"
        );

        if (!allowed) {
            throw new AccessDeniedException("NOT_FOUND_OR_DENIED");
        }

        // Projection chỉ lấy field thật sự cần, theo tenant/case.
        return repository.findApprovedStatusProjection(
            meta.tenantRef(), meta.caseRef()
        ).orElseThrow(() ->
            new AccessDeniedException("NOT_FOUND_OR_DENIED"));
    }
}
```

Đoạn mã dùng các interface/class giả định để minh họa kiến trúc; **không phải mã biên dịch độc lập**. Những yêu cầu production cần bổ sung: authn, resource action authorization, TOCTOU/version, error handling, cross-tenant tests, cache policy và rate limits.

### DTO nhỏ chưa phải đủ

Nếu repository fetch toàn entity trước rồi serializer chỉ trả hai trường, raw đã vào process và có thể bị log/cache. **Projection tại nguồn** giúp giảm lượng dữ liệu đi qua các tầng, nhưng vẫn phải kiểm quyền và phạm vi bản ghi.

### Chống mass assignment

Không cho client tự gửi `includeRaw=true`, `tenantId` hoặc `purpose=approved` để mở quyền. Backend phải resolve những giá trị quyết định từ nguồn có thẩm quyền và chỉ trả field được phép.

## 25. Quy trình ngoại lệ, approval và break-glass

Một số công việc hợp lệ đòi đưa tài liệu ra ngoài, ví dụ kiểm toán có thẩm quyền, điều tra sự cố hoặc yêu cầu của chủ thể dữ liệu theo quy trình áp dụng. Không nên giải quyết bằng account bypass dùng chung.

| Thuộc tính ngoại lệ | Vai trò |
| --- | --- |
| `exception_id` | Định danh quyết định |
| `requester_ref` | Ai đề nghị |
| `asset_scope` | Chính xác file/record/field nào |
| `action` / `channel` | Print/download/export/email... |
| `recipient_ref` | Ai được nhận |
| `purpose_ref` / `justification_code` | Vì sao cần |
| `approved_by` | Người có thẩm quyền |
| `effective_at` / `expires_at` | Hạn dùng |
| `volume_limit` | Không mở export toàn tenant |
| `device_conditions` | Managed endpoint, kênh phù hợp |
| `re_share_constraints` | Giới hạn onward transfer |
| `audit_ref` | Bằng chứng hành động |
| `post_use_review` | Hậu kiểm |
| `copy_cleanup_ref` | Theo dõi bản đã gửi |

### Nguyên tắc

- **JIT grant** chỉ có đúng scope và thời hạn.
- Người yêu cầu không tự làm người duyệt nếu policy đòi tách nhiệm vụ.
- Thao tác khẩn cấp không được biến thành phép chia sẻ raw vĩnh viễn.
- Có đường gửi hợp lệ và đủ nhanh để người dùng không bị buộc dùng kênh không được quản lý.
- Không dùng một “DLP bypass account” chung thiếu audit.
- Audit phải phân biệt được approved, executed, delivered, revoked và copies pending.

## 26. Giảm false positive mà không hy sinh bảo vệ

DLP có thể nhầm một fixture synthetic thành dữ liệu nhạy cảm, chặn một bảng thống kê đã được duyệt hoặc hiểu sai ảnh/tài liệu.

### Quy trình tuning

1. Xác định signal, channel, asset classification, recipient và purpose.
2. Đánh giá mẫu test trong **môi trường được kiểm soát**, không gửi raw file vào ticket chung.
3. Kiểm tra người dùng đang làm công việc hợp lệ hay có hành vi khác thường.
4. Chỉnh rule theo source/role/action/destination và khoảng thời gian cụ thể.
5. Dùng warning/justification khi mức rủi ro cho phép; không áp với hard-deny.
6. Có owner approval, thời hạn và audit cho ngoại lệ.
7. Theo dõi false-negative risk và thử các định dạng khác.
8. Rà policy drift khi nội dung, schema hoặc ứng dụng thay đổi.

### Cần đo cả khả năng làm việc hợp lệ

Một hệ thống chặn nhiều lần không đồng nghĩa bảo vệ tốt. Nếu người dùng phải chụp ảnh màn hình hoặc dùng email cá nhân để hoàn thành tác vụ cần thiết, kiến trúc cần có **workflow chính thức với dữ liệu tối thiểu và quyền rõ**.

## 27. Audit: quyết định và kết quả phải đúng scope

```yaml
dlp_copy_control_audit:
  event_id: DLP-EVENT-EXAMPLE-014
  occurred_at: "2026-11-30T10:15:00+07:00"

  subject:
    actor_ref: SUPPORT-AGENT-EXAMPLE-02
    session_ref: TEST-SESSION-REFERENCE
    device_posture: managed

  source:
    asset_ref: CASE-EXAMPLE-104
    tenant_ref: TENANT-EXAMPLE-A
    source_version: 13
    classification_ref: RESTRICTED-CASE

  request:
    action: bulk_export
    channel: application_export
    recipient_ref: UNAPPROVED-RECIPIENT
    purpose_ref: not_approved
    field_set_ref: RAW-CASE-FULL-RECORD

  enforcement:
    policy_ref: DLP-RESTRICTED-CASE-EXAMPLE-V1
    policy_version: 1
    pep_ref: EXPORT-GATEWAY
    decision: BLOCK
    outcome: TRANSFER_BLOCKED_AT_GATEWAY
    reason_code: RECIPIENT_AND_SCOPE_NOT_APPROVED

  follow_up:
    downstream_copy_status: NOT_ASSESSED
    review_ref: null
    audit_retention_ref: DLP-AUDIT-RETENTION

  privacy:
    raw_payload_logged: false
    credential_logged: false
```

`TRANSFER_BLOCKED_AT_GATEWAY` không chứng minh một người chưa từng chụp ảnh màn hình, copy nội dung khác hoặc tải file trước đó. Đó chỉ là **kết quả của một action tại một PEP**.

### Phân biệt outcome

| Kết quả | Ý nghĩa |
| --- | --- |
| `REQUEST_REJECTED` | Server từ chối trước khi tạo output |
| `COPY_ACTION_BLOCKED` | Agent ngăn một thao tác copy trong phạm vi quan sát |
| `UPLOAD_BLOCKED` | Một upload bị chặn trước delivery |
| `FILE_CREATED_NOT_DELIVERED` | File tạm đã tạo, cần cleanup |
| `TRANSFER_SENT` | Đã phát dữ liệu ra kênh, chưa có bằng chứng nhận |
| `DELIVERED` | Có xác nhận giao nhận theo giao thức |
| `ONLINE_ACCESS_REVOKED` | Cắt quyền online trong phạm vi hệ thống |
| `RECIPIENT_DELETE_PENDING` | Bên nhận chưa xác nhận xử lý bản sao |
| `CLOSED_WITH_SCOPE` | Hoàn thành phần có thể chứng minh, ghi giới hạn |

Đừng sao chép raw dữ liệu bị chặn vào audit chỉ để thuận tiện tra cứu.

## 28. Retention, revoke và bản sao sau chuyển

Một lần export/copy có thể tạo:

- File local, USB và cloud sync.
- Clipboard history hoặc browser cache.
- Email draft/attachment/mail archive.
- File export trong object storage, CDN và proxy.
- Message broker/retry/DLQ.
- BI warehouse, search index, RAG chunks.
- Log collector/APM/trace.
- Snapshot test/staging, archive/backup.
- Processor/subprocessor copies.

### Bốn câu hỏi vòng đời

1. Bản chính còn cần vì purpose/nghĩa vụ nào?
2. Bản copy có purpose và retention riêng được duyệt chưa?
3. Revoke quyền online có ảnh hưởng tới file đã tải và bản offline không?
4. Khi xóa/correction nguồn, những bản dẫn xuất và recipient nào phải được thông báo hoặc xử lý?

Một lệnh `DELETE` tại source không tự xóa email đã gửi. Một link hết hạn không xóa file bên nhận. Một processor ACK lệnh xóa không tự chứng minh mọi backup đã hết dữ liệu.

### Backup restore

Khi restore từ snapshot cũ, cần áp lại **current ACL, classification, revocations, deletion/retention decisions và export/recipient policies** trước khi cho service phục vụ hoặc chạy job egress. Nếu không, grant đã bị thu hồi có thể xuất hiện lại.

## 29. Incident response khi đã có bản copy trái phép

Ví dụ một nhân viên vô tình gửi CSV restricted vào cloud cá nhân. Quy trình xử lý nên giảm phát tán và ghi bằng chứng trung thực:

1. **Xác minh** file, nhãn, nguồn, thời gian, actor, channel, recipient và scope.
2. **Chặn tiếp tục**: hủy job, thu hồi grant, hạn chế endpoint/credential nếu cần và có thẩm quyền.
3. **Bảo vệ evidence tối thiểu**, tránh gửi nguyên CSV vào ticket hoặc log SIEM rộng quyền.
4. **Đánh giá delivery**: đã gửi, nhận, tải, mở, chia sẻ tiếp hoặc backup chưa?
5. **Liên hệ bên nhận** theo quy trình có thẩm quyền để yêu cầu hạn chế, xóa/trả, cung cấp bằng chứng khi phù hợp.
6. **Rà các bản phụ**: email archive, CDN, log, sync, test, processor và backup.
7. **Kiểm tra secret**: nếu có token thực bị lộ, đánh giá revoke/rotation.
8. **Phối hợp security/privacy/legal** để quyết định nghĩa vụ thông báo theo phạm vi và quy định áp dụng.
9. **Khắc phục nguyên nhân**: quyền bulk export, recipient validation, output schema, endpoint controls, logging.
10. **Kiểm thử regression** và báo cáo kết quả theo phạm vi, nêu chỗ chưa xác minh.

Không tự truy cập tài khoản cá nhân ngoài thẩm quyền chỉ để “lấy lại file”. Một incident phải được xử lý đúng quyền và pháp luật áp dụng.

## 30. Test end-to-end theo kênh

Các bài kiểm thử dùng **synthetic data và test accounts** để kiểm soát cả đường hợp lệ lẫn đường bị chặn.

| Kịch bản | Kết quả kỳ vọng |
| --- | --- |
| Agent đúng case xem status | Chỉ field được phép |
| Agent chỉ có quyền read gọi bulk export | `DENY` ở API và worker |
| UI giấu Copy nhưng direct API trả raw | Test thất bại, cần sửa server |
| Browser screenshot restricted view | Không tuyên bố ngăn tuyệt đối |
| Camera ngoài chụp màn hình | Ghi giới hạn vật lý, giảm dữ liệu hiển thị |
| Managed endpoint copy sang app chưa duyệt | Agent chặn nếu hỗ trợ và policy yêu cầu |
| Unmanaged device tải raw file | Download policy chặn/review |
| VDI clipboard redirect về local | Session policy hạn chế theo hỗ trợ thực |
| USB chuyển raw restricted file | Endpoint DLP chặn/review |
| Print-to-PDF tạo bản raw | Print/export action kiểm soát |
| XLSX có hidden sheet PII | File inspection chặn xuất |
| PDF che bằng hình nhưng còn text layer | Redaction validation thất bại |
| Email nhầm recipient ngoài case | Recipient check chặn hoặc review |
| Cloud sync tự đẩy file vào tài khoản cá nhân | Endpoint/SaaS policy phát hiện, chặn theo năng lực |
| File synthetic match pattern ID | False-positive review, không allow-all |
| OCR scan có PII nhưng detector regex bỏ sót | Classification/content risk checks bổ sung |
| Webhook payload có field mới ngoài contract | Schema validation chặn |
| API recipient URL trỏ host không duyệt | Destination registry và egress block |
| GraphQL nested field truy cập raw | Field-level authz chặn |
| Agent AI gửi raw OCR cho provider chưa duyệt | Không chuyển |
| RAG lấy chunk tenant khác | Chặn trước prompt |
| Log lưu full nội dung bị DLP chặn | Contract logging test thất bại |
| Guest được kế thừa quyền folder cha | Permission review/deny ngoài scope |
| Signed URL còn tải sau revoke | Test bắt residual access |
| Source đổi classification sau approval | Policy/PEP recheck tại egress |
| Export job có approval lúc tạo nhưng hết hạn lúc gửi | Ngừng transfer và review |
| Processor chưa xác nhận delete | `RECIPIENT_DELETE_PENDING` |
| Restore backup bật lại grant cũ | Reconciliation trước serving |
| Người có quyền gửi status đúng contract | `ALLOW_MINIMIZED`, không buộc dùng shadow channel |
| Thiếu metadata asset/classification | Fail-safe hoặc review |

### Test theo bốn lớp

1. **Application:** actor, resource, tenant, purpose, field/action.
2. **Endpoint/browser/VDI:** clipboard, print, files, screenshot trong giới hạn công nghệ.
3. **Network/SaaS/API:** destination, payload, email, cloud, provider, webhook.
4. **Lifecycle:** cache, export, grant revoke, recipient copy, backup restore.

**Chỉ test nút Copy trên giao diện chưa chứng minh data loss prevention hoạt động.**

## 31. Synthetic canary và test không dùng dữ liệu thật

```json
{
  "caseRef": "CASE-TEST-104",
  "contact": "synthetic-user@example.test",
  "documentText": "SYNTHETIC_DOCUMENT_CANARY_8F2",
  "token": "FAKE_TOKEN_CANARY_8F2",
  "classification": "RESTRICTED_TEST"
}
```

Cách thực hiện:

1. Dựng user/tenant và destination test có kiểm soát.
2. Bật đường app, export, webhook, endpoint/SaaS integration trong environment thử.
3. Thực hiện cả tình huống allow, deny, retry, timeout, schema drift.
4. Kiểm payload tại recipient test, log sink, DLP alert, queue và file artifacts.
5. Tìm canary ở các sink **không được phép** chứa nội dung đó.
6. Kiểm log “bị chặn” không dump rejected payload.
7. Kiểm khi nguồn bị revoke, nhãn đổi và job còn chạy.
8. Không đưa credential hoặc tài liệu production thật vào fixture.

### Assertion minh họa

```text
GIVEN actor có read_masked nhưng không bulk_export
WHEN gọi export API
THEN server/worker từ chối
 AND không tạo raw file download

GIVEN status webhook được duyệt chỉ có caseRef/status
WHEN schema nguồn thêm identityDocument
THEN payload cuối không chứa identityDocument
 AND retry/log cũng không mang raw document

GIVEN source bị nâng nhãn sau khi export được xếp hàng
WHEN worker chuẩn bị gửi
THEN policy được kiểm lại
 AND dữ liệu không được gửi theo approval cũ ngoài scope

GIVEN backup chứa grants đã bị revoke
WHEN hệ thống được restore
THEN current access/deletion policies được đối soát
 BEFORE ứng dụng phục vụ bất kỳ download/export nào
```

Không nhìn thấy canary ở các đường đã kiểm **không bảo đảm mọi đường, nền tảng hoặc dữ liệu đầu vào đều an toàn**. Cần threat modeling và liên tục đánh giá coverage.

## 32. Metrics đánh giá hiệu quả

| Metric | Ý nghĩa |
| --- | --- |
| `dlp_policy_coverage` | Số asset/channels có policy, owner |
| `egress_pep_coverage` | Các đường xuất có kiểm soát thực tế |
| `unauthorized_destination_attempts` | Đích sai/unapproved |
| `bulk_export_policy_denials` | Export vượt scope bị từ chối |
| `copy_action_blocks_by_channel` | Những hành động agent đã chặn có bằng chứng |
| `unknown_classification_assets` | Dữ liệu không đủ metadata |
| `false_positive_review_rate` | Các alert được xác nhận là nhầm |
| `false_negative_findings` | Rò rỉ nằm ngoài coverage của detector |
| `unmanaged_endpoint_downloads` | Hoạt động trên thiết bị không phù hợp |
| `stale_policy_egress_events` | Quyền thay đổi nhưng worker vẫn dùng cache cũ |
| `revoked_link_access_attempts` | Đường truy cập sau revoke |
| `copy_reconciliation_pending` | Bản sao bên nhận chưa có kết quả |
| `raw_payload_in_dlp_audit` | Dữ liệu nhạy cảm bị sao vào log |
| `unapproved_ai_egress` | Model/provider chưa duyệt nhận dữ liệu |
| `export_staging_cleanup_lag` | File tạm tồn tại quá lâu |
| `restore_reintroduced_grants` | Backup đưa quyền cũ trở lại |
| `legitimate_share_completion_rate` | Người dùng hoàn tất tác vụ qua đường hợp lệ |

Một dashboard báo “100% clipboard block” **không chứng minh không thể sao chép**. Phải xem các kênh còn thiếu, mức giảm raw data, hậu quả sự cố và tỷ lệ task hợp lệ.

## 33. Lộ trình triển khai theo giai đoạn

### Giai đoạn A: inventory và mục đích

1. Liệt kê data categories, nhãn, chủ sở hữu, mục đích, tenant.
2. Vẽ data flow cho UI, API, export, email, USB, SaaS, AI và log.
3. Xác định nhiệm vụ nào có thể bỏ trường hoặc chỉ dùng aggregate.
4. Nhận diện recipient/processors đã duyệt và bản sao hiện có.
5. Chọn use case rủi ro cao để ưu tiên.

### Giai đoạn B: policy và enforcement

6. Tách quyền view/copy/download/export/share/print.
7. Đặt PEP trong API, download gateway, export worker, integration connector.
8. Triển khai output contract allowlist và query projection.
9. Áp endpoint DLP/VDI/managed browser policies trong phạm vi hỗ trợ.
10. Rà email/cloud/AI recipient, network egress và SaaS integrations.
11. Thiết kế approval/JIT, thời hạn và audit metadata.

### Giai đoạn C: kiểm thử và vận hành

12. Test với synthetic canaries, false positives, đường trực tiếp và bypass.
13. Rollout theo pha; có quan sát/audit-only ở nơi được phê duyệt.
14. Xem phản hồi business để không phá luồng hợp lệ.
15. Tắt legacy raw exports và quyền service account thừa.
16. Đối soát file/export/log/test/backup/processor copies đã tồn tại.
17. Review khi nhãn, contract, phiên bản SDK, OS agent hoặc AI provider đổi.

**Không chuyển sang block mọi thứ mà chưa hiểu workflow nghiệp vụ**; cũng không để raw dữ liệu tiếp tục xuất ở đường rủi ro cao chỉ vì phải “đợi tối ưu UX”. Quyết định rollout dựa trên ưu tiên và người chịu trách nhiệm cụ thể.

## 34. Những lỗi thường gặp

1. **Tắt Ctrl+C là xong DLP**, bỏ qua API, screenshot, PDF.
2. **Ẩn nút Export**, nhưng endpoint direct vẫn mở.
3. **Có quyền read thì có quyền share**, không tách action.
4. **Chỉ kiểm role**, bỏ qua tenant và case relationship.
5. **Chỉ kiểm classification**, bỏ qua purpose và recipient.
6. **Regex không match thì allow**, không xét source label.
7. **Chặn một false positive rồi tắt DLP toàn tổ chức**.
8. **Chặn mọi copy**, làm hỏng accessibility/tác vụ.
9. **Không có đường chia sẻ hợp lệ**, khuyến khích shadow IT.
10. **USB được mã hóa là đủ**, không kiểm authorization.
11. **Không kiểm print-to-PDF**, dữ liệu đi ra bằng đường khác.
12. **Watermark được xem là chống camera tuyệt đối**.
13. **VDI được xem là không thể chụp màn hình**.
14. **Bảo vệ frontend nhưng backend vẫn serialize raw**.
15. **Bulk export dùng service account quyền quá rộng**.
16. **Webhook gửi toàn entity** thay status field.
17. **Recipient URL do client điều khiển**, không có registry/SSRF protection.
18. **Schema thêm field tự phát cho đối tác**, thiếu contract tests.
19. **Retry/DLQ chứa raw payload**, lưu lâu ngoài policy.
20. **DLP audit đính kèm toàn raw file** bị chặn.
21. **Chỉ xem endpoint managed nhưng quên BYOD**.
22. **Quên cloud clipboard/folder sync**.
23. **Email domain đúng nhưng người nhận sai**.
24. **Share link không có recipient/expiry**.
25. **Revoke online được coi là xóa offline copy**.
26. **Stable hash được coi là anonymous**.
27. **Mask sau retrieval/model call**, dữ liệu đã tới provider.
28. **Copy production data sang test laptop** không đánh giá.
29. **Source xóa nhưng log/BI/vendor/backup vẫn còn raw**.
30. **Restore kích hoạt lại link/grant cũ**.
31. **Không test agent offline** hoặc phiên bản OS cụ thể.
32. **Không kiểm nested/hidden file content**.
33. **Không có source/recipient lineage** để xử lý incident.
34. **Break-glass không hết hạn, không hậu kiểm**.
35. **Lẫn SENT, DELIVERED, REVOKED, DELETED**.
36. **Không kiểm onward transfer** của subprocessor.
37. **Dùng TLS thay cho egress authorization**.
38. **Chỉ đo số lần block**, không đo coverage và task completion.
39. **Hứa ngăn mọi camera và chép tay**, vượt khả năng công nghệ.
40. **Không rà policy khi label, schema hoặc provider đổi**.

## 35. Bài thực hành tổng hợp: bảo vệ nền tảng hỗ trợ

Một nền tảng có các tài sản:

- **A:** customer profile chứa email, phone, account ID.
- **B:** support ticket chứa tenant, status, agent, nội dung.
- **C:** identity document chỉ dùng cho xác minh đặc biệt.
- **D:** OCR text từ C, có thể có dữ liệu định danh.
- **E:** verification status được dùng ở workflow tiếp theo.
- **F:** BI report đếm ticket theo tuần.
- **G:** RAG index có chunk từ B/D.
- **H:** logs, APM, test snapshots, backup.
- **I:** export CSV/PDF và shared folder.
- **J:** processors OCR, notification và AI provider.

Các tình huống:

1. Agent S chỉ được đọc status của CASE-X, nhưng UI ẩn Copy trong khi API vẫn trả raw.
2. S dùng laptop không được quản lý, tải CSV về folder auto-sync.
3. Người dùng in ticket sang PDF rồi gửi email cho recipient không thuộc case.
4. Notification vendor chỉ cần E, nhưng webhook chuyển cả A/C/D.
5. BI chỉ cần COUNT nhưng ETL copy raw profile sang warehouse.
6. RAG lấy chunk của tenant khác rồi đưa vào prompt.
7. Guest cũ còn quyền thừa từ folder cha.
8. DLP chặn synthetic data có dạng ID; nhóm vận hành muốn tắt detector.
9. Signed URL cũ còn truy cập qua CDN sau revoke.
10. Backup lưu raw logs từ trước khi source bị xóa.
11. Một reviewer có thẩm quyền thực sự cần tài liệu trong tình huống khẩn cấp.
12. Người dùng chụp màn hình bằng điện thoại khác.

### Yêu cầu thực hành

1. Lập copy/data-flow inventory cho A–J, owner, classification, purpose, recipient, channel và retention.
2. Tách quyền `read_masked`, `read_restricted`, `copy_text`, `download`, `bulk_export`, `print` và `send_to_processor`.
3. Đánh giá mỗi tình huống bằng `ALLOW_MINIMIZED`, `DENY`, `REVIEW` hoặc `APPROVAL_REQUIRED`.
4. Xác định PEP tại browser/API, export/storage, endpoint/VDI, email/SaaS và provider.
5. Nêu giới hạn của JavaScript chặn Copy và screenshot protection.
6. Thiết kế payload tối thiểu cho notification vendor và BI, giải thích vì sao không cần C/D.
7. Viết YAML policy với actor, device, asset, action, recipient, purpose, exception và audit.
8. Lập test matrix với ba test dương, sáu test âm, hai test revoke/restore và một canary test.
9. Tạo workflow review false positive không mở rule `ALLOW_ALL`.
10. Viết incident response cho một CSV đã sang cloud cá nhân và đối soát bản sao.

### Hướng giải tham khảo

| Tình huống | Quyết định | Kiểm soát |
| --- | --- | --- |
| S xem status CASE-X | `ALLOW_MINIMIZED` | Server-side DTO, tenant, assignment |
| API trả raw dù UI ẩn Copy | **Lỗi thiết kế** | Chặn tại backend, không chỉ JavaScript |
| Laptop BYOD tải restricted file | `DENY/REVIEW` | Device posture và raw download policy |
| Cloud sync cá nhân | `DENY` khi không được duyệt | Endpoint/SaaS egress |
| Print-to-PDF rồi email | `DENY/APPROVAL_REQUIRED` | Print/export/mail controls |
| Notification vendor | `ALLOW_MINIMIZED` | Status + requestRef qua contract |
| BI COUNT | `ALLOW_AGGREGATE` | Query gần nguồn và disclosure review |
| RAG tenant khác | `DENY` | Filter trước prompt |
| Guest folder cha | `REVIEW/REVOKE` | Folder inheritance và expiry |
| Synthetic false positive | `REVIEW` | Tuning scoped exception |
| CDN link còn tải sau revoke | **Lỗi enforcement** | Gateway/cache invalidation |
| Raw backup/log | `REVIEW/PENDING` | Retention, access và restore reconciliation |
| Reviewer khẩn cấp | `BREAK_GLASS` nếu policy cho phép | JIT, scope, owner approval, hậu kiểm |
| Camera ngoài | **Không hứa chặn tuyệt đối** | Giảm dữ liệu hiển thị, policy sử dụng |

**Ba test dương:** agent đọc status nhưng không C/D; vendor nhận status-only event; BI chỉ có aggregate đã được duyệt.

**Sáu test âm:** direct API trả raw; tenant Y truy cập CASE-X; export worker không có action phù hợp; email sai recipient; guest kế thừa quyền dư; RAG gửi chunk ngoài ACL; APM dump raw; unmanaged device tải raw ngoài policy.

**Test revoke:** grant hết hiệu lực phải không còn cho download trái phép dù có CDN. **Test restore:** snapshot cũ không được phục hồi grant/replay export đã thu hồi. **Test canary:** tài liệu giả không xuất ở sink ngoài contract và DLP alert không tự tạo một bản raw mới.

### Câu hỏi tự kiểm tra

1. Tắt Ctrl+C có bảo đảm người dùng không thể ghi lại dữ liệu không?
2. Có quyền đọc ticket có tự cấp quyền gửi nó qua email ngoài không?
3. TLS có chứng minh recipient được phép nhận toàn bộ field không?
4. Agent endpoint có ngăn camera khác chụp màn hình tuyệt đối không?
5. DLP không thấy pattern có chứng minh dữ liệu không nhạy cảm không?
6. Masked ID có tự được chia sẻ công khai như anonymous không?
7. Thu hồi link có xóa bản offline đã tải không?
8. Delivered ACK có chứng minh processor đã xóa backup không?
9. Synthetic canary giúp kiểm đường rò mà không dùng hồ sơ người thật không?
10. Một ngoại lệ hợp lệ có cần scope, thời hạn và audit không?

**Đáp án:** Câu 1–8 là **không**; câu 9 và 10 là **có**. Cần kiểm soát cùng lúc quyền, nội dung, đích, kênh và vòng đời bản sao.

## Ghi nhớ

**Ngăn copy ra ngoài là kiểm soát việc dữ liệu vượt khỏi phạm vi truy cập và sử dụng đã được duyệt**, không chỉ vô hiệu hóa clipboard. Bắt đầu bằng **data inventory, classification, purpose, tenant, subject, resource, action và recipient**; bỏ những field không cần trước khi trả response hoặc tạo file. Thực thi tại **API, export, storage, endpoint, email/SaaS, network và AI/processor egress**; kết hợp DLP content inspection, device posture, JIT approvals, audit và retention. **Chặn screenshot hoặc camera ngoài tuyệt đối không phải cam kết thực tế của phần mềm thông thường**; điều quan trọng hơn là giảm nội dung được xem, hạn chế quyền và xử lý đúng khi có sự cố. Khi bản dữ liệu đã được chuyển, cần quản lý **bản tải xuống, cache, log, processor, backup, revoke, correction và deletion** và ghi kết quả theo phạm vi thực tế. Mục tiêu cuối cùng là **đúng người sử dụng đúng lượng dữ liệu cho đúng mục đích, trên đúng kênh và thời hạn — đồng thời ngăn, phát hiện và giảm tác động của các lần sao chép vượt quyền**.
