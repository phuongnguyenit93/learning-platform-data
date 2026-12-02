# Ngăn screenshot

## 1. Ngăn screenshot là vấn đề gì trong Data Loss Prevention?

**Ngăn screenshot** là tập hợp các biện pháp **giảm khả năng dữ liệu nhạy cảm bị chụp ảnh màn hình, quay màn hình, chia sẻ màn hình hoặc ghi lại từ một giao diện đang hiển thị**. Trong Data Loss Prevention (DLP), mục tiêu không chỉ là chặn một phím tắt, mà là kiểm soát **ai được nhìn thấy nội dung nào, vào thời điểm nào, trong thiết bị/phiên nào và dữ liệu có thể rời hệ thống bằng những đường nào**.

Điểm quan trọng nhất: **không có cơ chế phần mềm thông thường nào bảo đảm tuyệt đối ngăn mọi hình thức chụp lại nội dung đang hiển thị**. Ngay cả khi hệ điều hành hoặc ứng dụng chặn các API screenshot và screen recording đã biết, người xem vẫn có thể dùng **camera hoặc thiết bị thứ hai**, ghi chép bằng tay hay một đường truy cập dữ liệu khác. Vì vậy, “ngăn screenshot” phải được mô tả chính xác là **chống hoặc hạn chế những kênh capture cụ thể trong một threat model**, kết hợp với **giảm thông tin hiển thị, phân quyền, kiểm soát môi trường và khả năng truy vết**.

**Ví dụ:** nhân viên hỗ trợ mở hồ sơ khách hàng có số điện thoại, địa chỉ và ảnh giấy tờ. Một nút **“Cấm chụp màn hình”** trên frontend không ngăn được người dùng gọi API để lấy dữ liệu, chụp bằng camera hoặc dùng máy khác. Giải pháp phải trả lời: nhân viên có cần xem **toàn bộ ảnh gốc** không? Có thể chỉ hiển thị **trạng thái xác minh**, che các trường, yêu cầu quyền xem tạm thời, sử dụng môi trường quản lý và gắn dấu truy vết phù hợp không?

Bài **“Ngăn screenshot”** thuộc chương **Data loss prevention** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng đến thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ. Người học áp dụng **masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời**. Bài này tập trung vào **rủi ro phơi lộ tại lớp hiển thị**, tức thời điểm dữ liệu dù đã mã hóa trên storage và mạng vẫn phải được giải mã để người hoặc ứng dụng nhìn thấy.

### Kết quả học tập

Sau bài học, người học có thể:

1. Mô tả threat model của **screenshot, screen recording, screen sharing, remote capture, camera ngoài và dữ liệu bị sao chép ngoài giao diện**.
2. Phân biệt **khả năng hạn chế capture ở OS/app, phát hiện capture, watermark, masking và kiểm soát quyền truy cập**.
3. Nêu giới hạn đúng của **trình duyệt web, Android, iOS/iPadOS, Windows, macOS/Linux, managed devices và VDI/RBI**.
4. Thiết kế chính sách theo **classification label, data category, actor, record relationship, purpose, device và action**.
5. Xây **sensitive view** ít dữ liệu, reveal theo quyền, có thời hạn và nghĩa vụ bảo vệ tương xứng.
6. Thiết kế watermark truy vết có giới hạn riêng tư và xử lý những trường hợp screen sharing/recording.
7. Viết policy-as-code, mã giả server-side và mẫu cấu hình client minh họa.
8. Tạo negative/positive tests và metrics phân biệt **enforcement coverage** với **khả năng chống rò rỉ thực tế**.
9. Phân tích sự cố và quản lý log, ảnh chụp chứng cứ, bản sao, AI/OCR, retention và xóa dữ liệu.
10. Tránh các phát biểu quá mức như “web không cho screenshot”, “watermark là mã hóa” hay “ảnh chụp bị ngăn thì không còn rò dữ liệu”.

## 2. Threat model: những đường ghi lại nội dung hiển thị

Screenshot là một trong nhiều cách **biến thông tin đang hiển thị thành một bản sao mới**. Một thiết kế DLP cần kiểm kê các đường sau:

| Kênh | Mô tả | Khả năng kiểm soát thực tế |
| --- | --- | --- |
| **OS screenshot** | Chụp màn hình bằng phím tắt hoặc API hệ điều hành | Một số OS/app có cơ chế hạn chế; khác nhau theo phiên bản |
| **Screen recording** | Ghi video màn hình bằng API công cụ hoặc OS | Một số nền tảng cho phát hiện/hạn chế, không tuyệt đối |
| **Screen sharing** | Phát màn hình qua họp trực tuyến, remote support | Có thể giảm/che nội dung hoặc giới hạn chức năng theo platform |
| **Remote desktop capture** | RDP/VDI/remote tool ghi hoặc phản chiếu phiên | Kiểm soát ở server/client/VDI, tùy sản phẩm và endpoint |
| **Browser capture API** | Web app xin quyền capture tab/window/screen | App có thể không cho chính nó capture, nhưng không cấm mọi app khác |
| **Camera ngoài** | Điện thoại chụp màn hình của máy khác | Hầu như không thể chặn tuyệt đối bằng phần mềm trên máy đang hiển thị |
| **Clipboard/copy** | Chọn, copy, paste văn bản/ảnh | Khác screenshot nhưng cùng rủi ro thất thoát |
| **Print/PDF/export** | In hoặc xuất thành file | Cần quyền riêng, không được bỏ qua khi tập trung screenshot |
| **Browser developer tools/API** | Lấy dữ liệu được client nhận từ network/state | Screenshot control không ngăn dữ liệu đã gửi tới client |
| **Video conferencing recording** | Bên thứ ba ghi cuộc họp có chia sẻ nội dung | Cần chính sách trình chiếu/recording và kiểm soát người tham gia |
| **Accessibility/automation** | Công cụ hỗ trợ hoặc tự động hóa đọc nội dung theo quyền | Cần thiết kế quyền và hỗ trợ tiếp cận; không coi tất cả là tấn công |
| **Phản chiếu thiết bị/cast** | Nội dung xuất qua màn hình ngoài, TV, AirPlay/casting | Một số nền tảng có trạng thái capture/external display; cần test |

### 2.1. Xác định attacker capability

Threat model phải mô tả **đối tượng có thể làm gì**:

- **Người dùng vô ý:** chụp ảnh rồi gửi nhầm qua chat.
- **Nhân viên nội bộ có quyền xem:** lưu ảnh phục vụ mục đích khác hoặc gửi ra ngoài.
- **Tài khoản bị chiếm:** attacker dùng phiên hợp lệ để xem dữ liệu và capture.
- **Thiết bị không được quản lý:** ứng dụng khó kiểm soát OS, các công cụ capture và bản lưu.
- **Người nhận hợp lệ nhưng không còn quyền:** đã giữ bản screenshot từ trước khi thu hồi.
- **Bên thứ ba qua screen sharing:** có thể ghi hình trên thiết bị của họ.
- **Đối tượng có camera vật lý:** capture trực tiếp hình ảnh trên màn hình.

Không thiết kế một chính sách chỉ nêu “phải ngăn PrtSc” mà bỏ 6 đường còn lại.

### 2.2. Định nghĩa phạm vi tuyên bố

Ví dụ kết luận đúng: “Trong ứng dụng Android được quản lý, các màn hình thuộc chính sách RESTRICTED sử dụng cơ chế OS-supported hạn chế screen capture, với kiểm thử trên các thiết bị/phiên bản nằm trong danh sách; nguy cơ camera ngoài và các client ngoài phạm vi vẫn tồn tại.”

Ví dụ kết luận sai: “Dữ liệu RESTRICTED không bao giờ bị chụp lại.”

## 3. Ngăn, phát hiện, hạn chế hậu quả và truy vết là bốn mục tiêu khác nhau

| Cách tiếp cận | Mục tiêu | Giới hạn |
| --- | --- | --- |
| **Prevent tại OS/app** | Ngăn một số API/OS screen capture hoặc làm trống frame theo hỗ trợ | Không ngăn mọi thiết bị và camera ngoài |
| **Detect capture state/event** | Biết màn hình đang được ghi/chia sẻ hoặc có sự kiện screenshot | Có thể nhận thông báo **sau khi** capture; không đồng nghĩa đã chặn |
| **Minimize display** | Không hiển thị trường không cần cho nhiệm vụ | Không bảo vệ dữ liệu đã hiển thị, phải thiết kế đúng use case |
| **Mask/reveal** | Che mặc định, chỉ hiện phần đủ quyền khi cần | Khi reveal, người xem có thể ghi lại |
| **Dynamic watermark** | Gắn dấu truy vết/tăng sự cân nhắc khi chụp | Có thể bị crop/chỉnh sửa, không chứng minh danh tính tuyệt đối |
| **Managed device/VDI** | Giảm đường capture/copy trong môi trường được quản trị | Không kiểm soát camera ngoài và mọi client |
| **Disable print/download/copy** | Giảm các kênh xuất dữ liệu khác | Không đồng nghĩa chặn screenshot |
| **Audit/anomaly** | Phát hiện việc xem quá mức, hỗ trợ điều tra | Log không luôn chứng minh có screenshot |
| **Recipient/legal controls** | Xác định nghĩa vụ sử dụng và chia sẻ | Không phải kiểm soát kỹ thuật tuyệt đối |
| **Encryption** | Bảo vệ dữ liệu lưu/truyền trong điều kiện nhất định | Dữ liệu phải xuất hiện ở dạng hiển thị cho người xem |

### 3.1. Tuyên bố tính năng theo “kênh”

Một policy có thể dùng các thuộc tính:
- **OS_CAPTURE_RESTRICTION_SUPPORTED**: ứng dụng đã kích hoạt cơ chế OS mà platform hỗ trợ.
- **CAPTURE_DETECTION_AVAILABLE**: có thể quan sát một số event hoặc trạng thái.
- **DISPLAY_MINIMIZED**: nội dung render có scope hẹp.
- **WATERMARK_VISIBLE**: overlay được xác minh trên view.
- **SCREEN_SHARE_HANDLING**: đã có đường xử lý khi chia sẻ màn hình được nhận biết.
- **EXTERNAL_CAMERA_UNCONTROLLED**: rủi ro ngoài phạm vi kỹ thuật.
- **UNMANAGED_DEVICE_RESTRICTED**: nội dung nhạy cảm không được phép hiện trên thiết bị không đáp ứng điều kiện.

Không gộp các thuộc tính này thành một cờ **screenshot_proof=true**.

## 4. Classification-aware screen protection

Một tài sản có nhãn **PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED hoặc UNKNOWN** có thể cần trải nghiệm hiển thị khác nhau. Tuy nhiên, **label là một thuộc tính**, không phải cơ chế authorization tự động.

| Label/category minh họa | Thiết kế hiển thị thường xem xét | Lưu ý |
| --- | --- | --- |
| **PUBLIC / published** | Không cần hạn screenshot theo confidentiality; có thể cần kiểm soát integrity và quyền xuất bản | Draft/source có thể mang nhãn khác |
| **INTERNAL / operations** | Chỉ user nội bộ đúng scope, watermark nhẹ hoặc cảnh báo share khi cần | Không tự cho phép mọi thiết bị/mọi recipient |
| **CONFIDENTIAL / personal_contact** | Mask mặc định số điện thoại/địa chỉ; reveal theo tác vụ, ít field | Không vì “Support role” mà reveal cả tenant |
| **CONFIDENTIAL / financial_record** | Phạm vi giao dịch, tránh hiển thị trường thừa, hạn export/copy | Chứng từ có thể cần quyền chuyên biệt |
| **RESTRICTED / identity_document** | Preview được giảm, step-up, thiết bị/quy trình được duyệt, capture restriction khi có hỗ trợ | Không hứa ảnh không thể bị chụp |
| **RESTRICTED / authentication_secret** | Ưu tiên secret manager, không hiển thị raw khi không cần; reveal cực hẹp | Screenshot control không bù việc tiết lộ bí mật |
| **Sensitive derived data** | Xem nội dung thực của summary/OCR/AI output để chọn label | Không mặc định summary/embedding là PUBLIC |
| **UNKNOWN/REVIEW_REQUIRED** | Giữ ở vùng an toàn, hạn display/preview đến khi có quyết định | Không coi thiếu nhãn là mức thấp |

**Đây là taxonomy và biện pháp minh họa**, không phải tiêu chuẩn pháp lý bắt buộc cho mọi tổ chức. Quy tắc cuối cùng phải do data owner và Security/Privacy xác lập theo purpose, threat model và điều kiện xử lý.

### 4.1. Người có clearance cao vẫn cần purpose và quan hệ nghiệp vụ

Một nhân viên Finance đủ quyền xem phiếu lương theo giao dịch không tự có quyền xem ảnh giấy tờ trong hồ sơ hỗ trợ. Trước khi render bất kỳ nội dung nào, server cần kiểm **actor, action, tenant, record/case relationship, label/category, purpose và approval nếu cần**.

### 4.2. Không tin classification từ browser

Nếu client gửi “classification=PUBLIC” để tắt chế độ chống capture, đó không phải nguồn tin cậy. Backend phải dùng **effective verified label** của đúng record/version; response và policy của client phải được phát từ nguồn có thẩm quyền, được kiểm tra cùng phiên. Trình duyệt bị sửa không được làm thay authorization tại server.

### 4.3. Một màn hình có nhiều loại dữ liệu

Dashboard có thể hiển thị cùng lúc **trạng thái đơn INTERNAL, số điện thoại CONFIDENTIAL và ảnh RESTRICTED**. Không nên suy nhãn của toàn bộ trang từ route “order details”. Có thể dùng **component/field/asset-level protection**, quyết định bản nào được render, phần nào cần reveal và khi nào phải chuyển sang môi trường riêng.

## 5. Nguyên tắc quan trọng nhất: ít dữ liệu được hiển thị nhất

**Ngăn screenshot hiệu quả nhất với trường không cần thiết là không hiển thị trường đó.** Khi không có dữ liệu trên pixel, screenshot không thể lấy dữ liệu ấy từ chính màn hình. Đây là **data minimization tại lớp trình bày** và phải đi cùng minimization của API.

Ví dụ một nhân viên chỉ cần kiểm tra đơn giao:
- Cần: **mã đơn, trạng thái, cửa sổ giao dự kiến**.
- Có thể cần có điều kiện: **một phần số điện thoại** hoặc nút liên hệ qua proxy.
- Không cần: **toàn bộ lịch sử mua, ảnh giấy tờ, phương thức thanh toán và hàng chục trường hồ sơ**.

| Cách hiển thị | Nguy cơ screenshot | Phương án tốt hơn |
| --- | --- | --- |
| Full customer entity trong một table | Một ảnh có toàn bộ PII | Query/serialize những field cần |
| Mọi số điện thoại hiển thị suốt phiên | Dễ bị chụp hàng loạt | Mask và reveal theo task, thời hạn |
| Ảnh giấy tờ full resolution trong list | Rủi ro đặc biệt lớn | Chỉ hiển thị trạng thái; preview kiểm soát khi cần |
| “Ẩn bằng CSS” nhưng API vẫn gửi raw PII | DevTools/network lấy được dữ liệu | Server-side projection; chỉ gửi khi đã authorize |
| Tạo file PDF raw để render preview | Có thể bị download/cached | Render preview hạn trường, bảo vệ object/version |
| Tên tài liệu nhạy cảm trong tab/title | Lộ ngay cả khi body được che | Hạn metadata/tên ở UI và window title |
| Thanh notification có PII | Có thể hiện trong capture hoặc khóa màn hình | Notification chỉ dùng safe reference |

### 5.1. Nút “Hiện thông tin” phải cấp quyền ở server

Một thành phần UI chỉ chuyển CSS từ blur sang normal không ngăn raw data xuất hiện trong DOM. Với trường nhạy cảm, nên **chưa gửi raw value** cho client cho đến khi server xác nhận reveal theo task/purpose. Mỗi reveal cần **scope và TTL hoặc điều kiện kết thúc**, không là entitlement vĩnh viễn.

### 5.2. Mask phải phù hợp mục đích

Hiển thị 4 chữ số cuối có thể phục vụ đối chiếu, nhưng với một số dạng định danh, ngay cả 4 ký tự cộng metadata khác vẫn có thể liên kết tới người. Cần **threat model khả năng tái nhận dạng**. Không mặc định masking làm dữ liệu thành “anonymous”.

## 6. Kiến trúc kiểm soát trước và trong khi render

~~~mermaid
flowchart TD
    A[User/service yêu cầu sensitive view] --> AUTHN[Authenticated identity/session]
    AUTHN --> PEP[Application PEP]
    RESOURCE[Trusted asset label category owner version] --> PDP[Policy decision]
    TASK[Task/tenant/record relationship] --> PDP
    DEVICE[Managed device/capture capabilities] --> PDP
    PURPOSE[Approved purpose and recipient] --> PDP
    PEP --> PDP
    PDP -->|DENY/REVIEW| STOP[Không gửi raw field/asset]
    PDP -->|ALLOW_MINIMIZED| PROJ[Server-side field/record projection]
    PDP -->|ALLOW_REVEAL có điều kiện| REVEAL[Step-up + scoped/expiring reveal]
    PROJ --> UI[Client sensitive view]
    REVEAL --> UI
    UI --> CAPTURE[OS capture restriction nếu supported]
    UI --> MARK[Watermark/overlay phù hợp]
    UI --> EVENT[Capture state or lifecycle signals]
    EVENT --> DECIDE[Hide/pause/review theo policy]
    REVEAL --> AUDIT[Minimal decision/audit metadata]
    CAPTURE --> AUDIT
    DECIDE --> AUDIT
~~~

**PEP (Policy Enforcement Point)** phải tồn tại ở backend/data access; client là lớp **presentation enforcement bổ sung**. **PDP** đưa ra quyết định có điều kiện, còn thông tin thiết bị/capture support có thể đến từ client quản lý và attestation đáng tin khi có. Không coi một header “secureDevice=true” do client tự gửi là chứng nhận thiết bị.

### 6.1. Chính sách phải phân biệt “có thể nhìn” và “được xuất”

Một quyết định **ALLOW_VIEW** không đồng nghĩa **ALLOW_DOWNLOAD_ORIGINAL**, **ALLOW_EXPORT**, **ALLOW_PRINT**, **ALLOW_COPY**, **ALLOW_SCREEN_SHARE** hay **ALLOW_AI_UPLOAD**. Để ngăn rò rỉ, cần kiểm mọi đường raw data rời nguồn, không chỉ screenshot path.

### 6.2. Không yêu cầu máy khách chứng minh điều không thể

Một web server thường không xác minh được “toàn bộ màn hình người dùng không bị camera khác chụp” hay “không có phần mềm capture đang chạy”. Một managed-device signal có thể có ý nghĩa trong giải pháp doanh nghiệp, nhưng vẫn phải ghi **nguồn attestation, độ tin cậy, freshness và loại kiểm soát có thể thực hiện**.

## 7. Masking, reveal và session giới hạn quyền

Một thiết kế hữu ích là **mặc định ẩn thông tin nhạy cảm, chỉ cấp quyền hiển thị khi nhiệm vụ thật sự cần**.

### 7.1. Luồng reveal minh họa

1. User đang ở record/case đã được phân công; API chỉ trả **masked/safe fields**.
2. User chọn **Reveal protected field** và cung cấp mục đích theo workflow đã được duyệt.
3. Server xác minh lại identity, session assurance, role, tenant, record/case, purpose, asset label/version.
4. Với hành động nhạy cảm, policy có thể yêu cầu **MFA/step-up, approval hoặc môi trường được quản lý**.
5. Server trả **trường tối thiểu** trong phiên được phép, không cả entity.
6. UI áp cơ chế hạn capture tương ứng platform nếu có, watermark và chỉ dẫn sử dụng.
7. Sau timeout, chuyển record, mất focus/chuyển app hoặc revoke, **ẩn field và ngừng cấp dữ liệu mới** theo policy.
8. Audit chỉ ghi **ai, trường/category nào, task, decision, timestamp và reason ref**, không raw value.

### 7.2. Clear UI không xóa byte đã gửi

Đổi trạng thái UI về masked không làm browser memory, network cache, screenshot trước đó hoặc thiết bị người dùng tự xóa toàn bộ plaintext. Vì vậy nên **giảm dữ liệu trả về ngay từ server**, dùng cache policy phù hợp và tránh shared response caching cho dữ liệu nhạy cảm. Không hứa đã “thu hồi giá trị” chỉ vì trường trên màn hình bị che.

### 7.3. Tránh dùng thời gian che ngắn đến mức phá nghiệp vụ

Timeout quá ngắn buộc nhân viên liên tục reveal, dễ dẫn đến chụp ảnh để “tiện dùng”. Cần **positive tests** và feedback từ nhiệm vụ hợp lệ; chọn TTL, workflow và số trường hiện theo rủi ro, không theo cảm tính.

## 8. Watermark động: truy vết chứ không phải khóa nội dung

**Visible dynamic watermark** có thể hiển thị **tên tổ chức, mục đích, định danh phiên dạng an toàn, thời gian và cảnh báo nội dung được bảo vệ** trên các vùng quan trọng của sensitive view. Mục đích là **tăng khả năng truy vết và răn đe chia sẻ trái phép**, không phải biến ảnh chụp thành không thể dùng.

### 8.1. Watermark tốt cần tính đến khả năng cắt ảnh

Các lựa chọn thiết kế:
- Dùng **nhiều vị trí**, dấu mờ vừa đủ đọc và không phủ kín nội dung cần thao tác.
- Gắn với **session/case ref an toàn** thay vì raw PII của chính nhân viên/khách hàng.
- Tránh chỉ đặt một chữ ở góc để dễ crop bỏ.
- Xác định watermark cho **bản export/print được phép** riêng với overlay trên UI.
- Kiểm tra **zoom, responsive, dark mode, multi-monitor, screen share và accessibility**.
- Bảo vệ mapping giữa token watermark và identity trong audit với quyền giới hạn.
- Không tự công khai email/số nhân viên/địa chỉ trong watermark vì screenshot có thể phát tán.

### 8.2. Watermark có thể bị sửa hoặc xóa

Ảnh chụp có thể bị crop, edit, OCR và render lại; watermark không chứng minh tuyệt đối **ai là người đã chụp** vì thiết bị/hệ thống có thể bị chia sẻ hoặc tài khoản bị chiếm. Đừng dùng watermark làm **bằng chứng duy nhất** để quy trách nhiệm; phối hợp logs, session evidence và quy trình điều tra công bằng.

### 8.3. Watermark không thay chính sách dữ liệu

Một màn hình hiển thị 200.000 khách với watermark **vẫn tạo cơ hội chụp lượng dữ liệu lớn**. Trước tiên giảm danh sách và field, sau đó watermark nếu có giá trị bổ sung.

## 9. Trình duyệt web: điều gì làm được và không làm được?

Trong trình duyệt web thông thường, **JavaScript của trang không có API chuẩn, phổ quát để cấm OS screenshot** của tab hoặc cửa sổ. Browser không kiểm soát toàn bộ hệ điều hành, phần mềm bên ngoài hoặc camera vật lý.

### 9.1. Biện pháp có thể thực hiện

- Giảm record/field tại server; render **masked view** theo mặc định.
- Chỉ **reveal theo server authorization** khi cần.
- Gắn watermark tại UI; cân nhắc thời gian/phiên/case refs có kiểm soát.
- Dùng **Cache-Control phù hợp** đối với sensitive responses, tránh shared caches.
- Có thể hạn **print/download/copy menu** như defense-in-depth cho đường được phép, nhưng không gọi đó là screenshot prevention.
- Khi trang mất focus/visibility, có thể **che lại nội dung** theo policy (UX trade-offs); không hứa sự kiện luôn đến trước screenshot.
- Kiểm tra **screen sharing do chính web app yêu cầu**: nếu app tích hợp capture, phải có permission/consent và giới hạn nội dung được chia sẻ.
- Kết hợp **managed browser, endpoint DLP, CASB/SWG** khi tổ chức quản trị được thiết bị và kênh.

### 9.2. Những cách không được quảng cáo là “khóa screenshot”

| Kỹ thuật | Lý do không đủ |
| --- | --- |
| Bắt sự kiện bàn phím **PrintScreen** | OS/công cụ khác/shortcut khác không phải đều đi qua trang |
| Chặn chuột phải, chọn văn bản | Không chặn API, screenshot OS, camera ngoài |
| CSS **user-select: none** | Chỉ hạn selection; DOM/network vẫn có thể chứa data |
| Ngăn **Ctrl+P** | Chặn một thao tác in, không ảnh hưởng OS capture |
| Lớp phủ CSS chỉ hiện khi mất focus | Ảnh chụp có thể xảy ra khi trang đang focus |
| Blur/ẩn giá trị nhưng trả raw trong API | DevTools, state, cache có raw data |
| Chặn DevTools bằng JavaScript | Không phải cơ chế bảo mật đáng tin |
| Tuyên bố “screen record detector cho mọi trình duyệt” | Web app thường không biết mọi công cụ ghi màn hình |
| Watermark góc | Có thể crop, chỉnh sửa hoặc không có ở vùng bị chụp |

### 9.3. Browser app và native wrapper

Một webview chạy bên trong ứng dụng Android/iOS có thể sử dụng **cơ chế native của OS trong cửa sổ chứa webview** nếu được hỗ trợ và triển khai đúng. Nhưng đó là **khả năng của native host/platform**, không phải JavaScript trang web phổ thông. Cần kiểm thử cả quá trình navigation, popup, picture-in-picture, system dialogs và cửa sổ khác.

## 10. Android: FLAG_SECURE và phạm vi thực tế

Trên Android, ứng dụng có thể sử dụng **WindowManager.LayoutParams.FLAG_SECURE** để yêu cầu hệ thống bảo vệ nội dung cửa sổ khỏi **một số hình thức screenshot/screen recording/display không an toàn** theo cơ chế hỗ trợ của thiết bị và phiên bản Android.

### 10.1. Điều nên hiểu đúng

- Flag được áp cho **window** hoặc cấu trúc hiển thị được quản trị, không là nhãn tự động của từng field.
- Cần đặt/cập nhật khi mở **sensitive activity/view**; xem xét dialogs, popups và lifecycle.
- Khi render **RESTRICTED** trong cùng window với các phần khác, có thể phải áp bảo vệ cho **toàn window** hoặc thiết kế screen riêng.
- Việc bật flag không cho phép tự kết luận **camera ngoài không chụp được**, và cũng không thay API authorization.
- Cần test theo **Android version, thiết bị/OEM, screen recorder, task switcher, recent apps, casting và external display** nằm trong scope.
- Các hành vi của hệ điều hành và API có thể thay đổi; đối chiếu **tài liệu chính thức của phiên bản target** trước triển khai.

### 10.2. Cân nhắc UX và chính sách

Ứng dụng ngân hàng hoặc hồ sơ chứng cứ có thể cần flag cho màn hình nhạy cảm; nhưng nếu mọi màn hình đều khóa screenshot, người dùng có thể không thể lưu **biên nhận hợp lệ** hoặc hỗ trợ kỹ thuật. Tách những trường hợp **receipt/statement export được phép** với **raw evidence view**, thay vì bỏ mọi chức năng hợp lệ. Với use case cần cung cấp dữ liệu theo quyền của người dùng, tạo **kênh export được ủy quyền**.

### 10.3. Flag là một phần của chương trình kiểm soát

Mô hình bảo vệ: **API trả dữ liệu tối thiểu + user/case authorization + FLAG_SECURE cho sensitive window + watermark khi phù hợp + session restrictions + audit**. Nếu backend vẫn trả raw hồ sơ ngoài quyền, flag không sửa được lỗi đó.

## 11. iOS/iPadOS: không hứa khả năng chặn screenshot chung

Trên iOS/iPadOS, ứng dụng có một số **tín hiệu về screen capture/recording và notification liên quan screenshot**, nhưng không nên giả định có **một API công khai, phổ quát để ngăn mọi ảnh chụp màn hình của bất kỳ view nào** tương tự một công tắc chung.

### 11.1. Phân biệt detection và prevention

- Một **screenshot event notification** có thể được gửi **sau khi người dùng đã chụp**; phản ứng lúc đó không thể ngăn byte của ảnh chụp trước.
- Với **screen recording, mirroring hoặc capture state**, các API/tín hiệu có thể giúp ứng dụng **che hoặc thay nội dung hiển thị khi nhận thấy điều kiện**, tùy OS version và vùng capture.
- Việc đổi view sau event **không bảo đảm frame đầu tiên chưa bị capture**. Các tình huống timing và lifecycle cần kiểm thử.
- Không dùng các mẹo nhúng arbitrary UI trong thành phần **secure text entry** hoặc private API để khẳng định chặn screenshot; những cách đó có thể không được hỗ trợ, không ổn định và gây lỗi accessibility.
- Screen share qua các kênh ngoài ứng dụng và camera ngoài có thể vẫn thu nội dung.

### 11.2. Thiết kế khả thi

Giảm field trước render, mặc định mask, bật reveal theo task, phát hiện capture state nếu nền tảng hỗ trợ, chuyển sang **safe placeholder** khi policy yêu cầu, dùng watermark và hạn chế thiết bị/kênh được phép. Cần xem lại **API nền tảng đúng phiên bản** và test trên thiết bị thực, nhất là khi thông báo đến muộn.

### 11.3. Ví dụ không nên triển khai

Một ứng dụng thấy screenshot notification rồi thông báo “Ảnh đã bị hủy” sẽ **không có cơ sở kỹ thuật** nếu OS đã lưu ảnh. Cách phản hồi phù hợp hơn là **ghi nhận tín hiệu trong giới hạn được phép, che nội dung cho các khung sau và áp quy trình cảnh báo/hướng dẫn**; không tự kết luận user có hành vi vi phạm khi screenshot có thể phục vụ mục đích hợp lệ.

## 12. Windows desktop: display affinity và giới hạn

Windows có cơ chế **SetWindowDisplayAffinity** với các chế độ như **WDA_EXCLUDEFROMCAPTURE** trên những phiên bản hỗ trợ, có thể yêu cầu hệ thống **loại trừ nội dung một window của ứng dụng khỏi một số luồng capture được hệ điều hành quản lý**.

Điều cần lưu ý:
- Chỉ áp dụng trong những điều kiện cụ thể của API và **cửa sổ mà tiến trình có quyền quản lý**, không phải cấm tất cả screenshot trên cả máy.
- Các phiên bản Windows, thành phần DWM/desktop composition, remote session và loại capture API có thể khác nhau.
- Không bảo đảm ngăn **camera vật lý, phần mềm/thiết bị capture ngoài mô hình hỗ trợ hoặc endpoint bị chiếm sâu**.
- Nếu ứng dụng tự render dữ liệu ra **popup, process, cửa sổ mới hoặc browser** không được bảo vệ, policy có thể có lỗ hổng.
- Cần xử lý **return/error codes** và kiểm tra tác dụng runtime, không chỉ gọi API rồi đánh dấu “secure”.
- Cơ chế này không phải **DRM** hoặc chứng minh khả năng ngăn rò tuyệt đối.

### 12.1. Nên dùng khi nào?

Trong một desktop app được quản lý, có thể dùng như **lớp bổ sung** cho cửa sổ chứa hồ sơ RESTRICTED. Đồng thời vẫn phải giới hạn **truy vấn dữ liệu, khả năng copy/export, tài khoản dịch vụ, local cache và quyền truy cập qua giao diện khác**. Nếu không thể xác minh affinity thực sự được áp, hãy báo **UNKNOWN/UNSUPPORTED** chứ không gán PASS.

## 13. macOS, Linux và các môi trường desktop khác

Khả năng hạn chế screen capture **phụ thuộc môi trường desktop, compositor, API và cơ chế quản trị của hệ điều hành**, không có một lệnh chung đáng tin cho mọi máy.

- **macOS:** hệ điều hành có cơ chế cấp quyền screen recording/screen capture cho ứng dụng và các API quan sát/cửa sổ; hành vi bảo vệ view cụ thể phải kiểm chứng theo phiên bản và loại capture. Không nói rằng chỉ tắt một quyền của chính ứng dụng là **ngăn tất cả app khác chụp**.
- **Linux:** X11 và Wayland có mô hình quyền, compositor và capture path khác nhau. Không đánh đồng sandbox/browser/Wayland với một tính năng DLP bảo đảm cấm mọi screenshot.
- **Remote desktop, virtualization, containerized UI:** phần hiển thị có thể đi qua một tầng render khác; các flag native không chắc áp đúng ngoài phạm vi đã thử.
- **Multi-monitor/cast:** cửa sổ có thể bị di chuyển, phản chiếu hoặc chiếu tới thiết bị khác. Cần test đúng kiến trúc.

### 13.1. Thiết kế dựa vào capability detection và fail-safe

Nếu use case bắt buộc có capture restriction mà thiết bị không hỗ trợ hoặc không có attestation đủ tin cậy, **không gửi raw RESTRICTED content**; thay bằng **masked view, server-side computation, môi trường quản lý hoặc một kênh được duyệt**. Với những use case có rủi ro thấp hơn, policy có thể cho phép hiển thị và ghi rủi ro còn lại. Đừng áp một nhãn **CAPTURE_BLOCKED** trên nền tảng không có bằng chứng.

## 14. MDM/UEM, managed device và endpoint DLP

Các giải pháp quản trị thiết bị như **Mobile Device Management (MDM)** hoặc **Unified Endpoint Management (UEM)** có thể cung cấp ràng buộc cho ứng dụng, thiết bị và một số tính năng capture/chia sẻ theo **OS, enrollment type, policy và edition**. Chúng không biến mọi thiết bị thành không thể chụp ảnh.

| Nhóm kiểm soát | Vai trò | Điểm cần xác minh |
| --- | --- | --- |
| **Enrollment/managed app** | Xác định thiết bị hoặc ứng dụng thuộc quản trị | Trust của attestation và tình trạng thiết bị |
| **OS screen-capture restriction** | Áp restriction nếu OS/management mode hỗ trợ | Chế độ, OS version, giới hạn user override |
| **App protection policy** | Giảm copy/paste, save-as, share qua kênh không được duyệt | Chính xác app/action nào được hỗ trợ |
| **Conditional access** | Hạn RESTRICTED view trên unmanaged device | Client/app/backend có thực thi thật |
| **Endpoint DLP** | Phát hiện hoặc chặn hành vi copy/capture theo product capability | Nền tảng và kênh không được bao phủ |
| **Managed browser** | Kiểm soát truy cập SaaS, download/upload và đôi khi capture behavior | Không mặc định kiểm mọi app khác |
| **Remote wipe** | Xử lý bản lưu do thiết bị/app quản trị khi hỗ trợ | Không xóa bản đã chụp và chuyển sang thiết bị khác |
| **Device posture** | Đánh giá compliance và risk của device | Attestation cũ/giả, trạng thái sau khi mất kết nối |

### 14.1. Dùng managed-device status đúng nghĩa

Quyết định nhạy cảm không nên tin **HTTP header do client tự thêm**, hay chỉ kiểm tra user-agent string. Dùng tín hiệu được bảo vệ và kiểm tra freshness theo công nghệ đã duyệt. Một device “managed” không chứng minh mọi phần mềm capture bị vô hiệu.

### 14.2. Thiết bị cá nhân và ngoại lệ

Những tác vụ yêu cầu RESTRICTED data có thể buộc vào môi trường do tổ chức quản lý. Nhưng khi phải hỗ trợ **BYOD hoặc thiết bị hỗ trợ tiếp cận đặc biệt**, cần có lựa chọn **view giảm dữ liệu, remote protected workflow hoặc cấp quyền theo case**, không tự bỏ qua nhu cầu người dùng hoặc khiến họ dùng kênh không chính thức.

## 15. VDI, remote browser isolation và thin client

**Virtual Desktop Infrastructure (VDI)**, **Remote Browser Isolation (RBI)** và các mô hình remote application có thể giúp **giữ dữ liệu gốc ở môi trường do tổ chức kiểm soát**, giảm download, clipboard, local disk và một số hình thức client-side capture theo sản phẩm.

### 15.1. Tách nội dung và pixel

Một ứng dụng remote có thể render nội dung trên server rồi gửi **pixel/stream** tới endpoint. Điều này có thể giảm việc cấp toàn bộ raw JSON/file hoặc quyền truy cập trực tiếp cho thiết bị, nhưng **pixel vẫn là thông tin**: người xem có thể chụp màn hình, quay phim hoặc dùng camera ngoài nếu endpoint vẫn hiển thị.

### 15.2. Những biện pháp hữu ích

- Không cho phép download/clipboard/print vượt quyền từ session RESTRICTED.
- Giới hạn người dùng, thiết bị, vùng và ứng dụng được phép.
- Áp watermark theo phiên/case ở server-rendered view khi phù hợp.
- Hạn lưu file tạm trên endpoint và session timeout có kiểm soát.
- Audit việc mở record/reveal, không thu cả video phiên nếu không có purpose.
- Kiểm soát screen sharing/recording theo capability thật của VDI và endpoint.
- Test **browser VDI, desktop client, multi-monitor, reconnect, resume và screen share**.
- Đánh giá latency, availability, accessibility và nhu cầu công việc hợp lệ.

### 15.3. Đừng đánh đồng VDI với chống camera

Một báo cáo “không thể screenshot trong VDI” chỉ có giá trị nếu mô tả **chính xác những API/công cụ/thiết bị đã kiểm**. Không có căn cứ để tuyên bố một ảnh từ smartphone không thể lưu các pixel hiện trên màn hình.

## 16. Screen sharing, họp trực tuyến và trình chiếu nội dung nhạy cảm

Rủi ro thường xảy ra do **người có quyền xem hợp lệ chia sẻ nhầm cả màn hình** trong cuộc họp, demo, remote support hoặc training.

| Ngữ cảnh | Biện pháp cần xem xét |
| --- | --- |
| Demo production | Ưu tiên synthetic fixtures, staging đã duyệt, screen chuyên dùng |
| Hỗ trợ từ xa | Chỉ share cửa sổ cần thiết; ẩn notification và trường khách |
| Review chứng cứ | Dùng secure review workflow, hạn attendees/recording, giảm field |
| Họp có ghi hình | Xác định người ghi, nơi lưu video và retention |
| Chia sẻ với nhà cung cấp | Recipient/purpose review, giới hạn nội dung trước share |
| Remote helpdesk | Quyền session cụ thể, audit, không trao toàn quyền file/API |
| Training nội bộ | Không dùng raw production PII khi có thể dùng synthetic |
| Multi-monitor | Phân vùng nội dung nhạy cảm; test chọn màn hình/window |

### 16.1. Chủ động tạo “safe presentation mode”

Ứng dụng có thể có chế độ **presentation/demo** chỉ hiển thị các trường đã giảm dữ liệu, làm mờ identifiers theo policy và hiện cảnh báo trước khi bật screen sharing do ứng dụng quản lý. Đây là kiểm soát ở **đầu phát**, không hứa phát hiện được mọi công cụ chia sẻ màn hình của hệ điều hành.

### 16.2. Khi ứng dụng biết đang bị capture

Nếu nền tảng có tín hiệu tin cậy về trạng thái recording/mirroring, policy có thể yêu cầu **ẩn protected view hoặc hiển thị placeholder**, ghi event metadata và thông báo hướng xử lý. Đừng khẳng định mọi frame đã bị bảo vệ trước sự kiện hoặc mọi recorder đều được phát hiện.

### 16.3. Video cuộc họp là dữ liệu dẫn xuất

Nếu trong cuộc họp có hình ảnh hồ sơ CONFIDENTIAL/RESTRICTED, **recording, transcript, thumbnail và AI meeting notes** có thể chứa cùng nội dung nhạy cảm. Chúng cần classification, quyền, purpose, retention và deletion riêng; không coi video cuộc họp mặc nhiên INTERNAL.

## 17. Accessibility, usability và quyền hợp lệ của người dùng

Một cơ chế “chống screenshot” có thể ảnh hưởng **người cần thiết bị hỗ trợ tiếp cận, công cụ đọc màn hình, kỹ thuật hỗ trợ từ xa hoặc nhu cầu lưu bản sao hợp pháp**. Bảo mật tốt phải giải quyết các tình huống đó theo policy mà không mở quyền đại trà.

### 17.1. Cân bằng theo use case

- **Mặc định không gửi dữ liệu thừa** thay vì che bằng một overlay làm văn bản khó đọc.
- Dùng **contrast, font scaling, focus order, keyboard navigation** phù hợp cho view được phép.
- Watermark không nên che khuất trường quan trọng hoặc tạo nhiễu quá mức với người có khó khăn thị giác.
- Với screen reader/assistive technologies, quyết định bảo vệ phải xem xét **quyền truy cập hợp lệ và dữ liệu mà công cụ tiếp nhận**, không mặc định vô hiệu hóa mọi trợ năng.
- Với nhu cầu biên nhận/chứng cứ hợp lệ, cung cấp **export/attested receipt** theo action/record/purpose thay vì buộc user chụp màn hình.
- Có đường **review/exception có thẩm quyền** cho trường hợp đặc biệt, có phạm vi và thời hạn.
- Đo tác vụ hoàn thành, tỉ lệ phải chụp workaround và phản hồi user, không chỉ tỉ lệ bị chặn.

### 17.2. False sense of security gây tác hại vận hành

Nếu hệ thống tuyên bố “không ai có thể chụp màn hình” nhưng nhân viên dễ dàng dùng điện thoại chụp, họ có thể hiểu nhầm mức bảo vệ. Thông điệp sản phẩm nên **chính xác**: “Màn hình này hạn chế một số phương thức chụp/ghi trên thiết bị được hỗ trợ; vui lòng không chia sẻ dữ liệu ngoài mục đích được phép.”

## 18. Ma trận quyết định hiển thị theo actor, dữ liệu và thiết bị

Ma trận sau là **ví dụ để học**, không phải cấp quyền cho mọi tổ chức.

| Actor và tác vụ | Tài sản | Thiết bị/kênh | Quyết định và nghĩa vụ |
| --- | --- | --- | --- |
| Khách xem FAQ đã công bố | PUBLIC/published | Trình duyệt thông thường | ALLOW_VIEW, không cần chống capture vì confidentiality |
| Support xem trạng thái ticket được giao | INTERNAL/CONFIDENTIAL | Browser đã xác thực | ALLOW_MINIMIZED; chỉ các field cần |
| Support cần liên hệ khách trong ticket | CONFIDENTIAL/personal_contact | Managed browser/desktop | MASK mặc định; reveal có hạn theo task, audit |
| Reviewer mở ảnh định danh | RESTRICTED/identity_document | Native managed app hỗ trợ policy | Step-up, secure view, hạn capture nếu supported, watermark |
| Reviewer mở cùng ảnh trên unmanaged device | RESTRICTED/identity_document | BYOD browser | DENY_RAW, offer safe summary/approved device |
| Finance mở chứng từ theo giao dịch | CONFIDENTIAL/financial_record | Approved workspace | Scope theo record và action; không bulk export |
| Platform admin sửa hạ tầng | RESTRICTED data trong storage | Admin console | Không mặc nhiên decrypt raw content |
| User được quyền nhận bản sao hợp lệ của mình | Data subject record | Kênh đã xác thực | Export có phạm vi, không chặn chỉ vì screen policy |
| AI assistant lấy nội dung RESTRICTED | Sensitive chunk | Tool/RAG | DENY ngoài scope; screenshot flag không liên quan |
| Nhân viên demo sản phẩm | Trước đây dùng production PII | Meeting screen share | Chuyển sang synthetic/presentation-safe data |
| Người dùng có quyền reveal nhưng assignment hết hiệu lực | CONFIDENTIAL | Bất kỳ client | Revalidate, từ chối tiếp tục cấp raw data |
| Unknown label và client tự nói PUBLIC | UNKNOWN | Unmanaged browser | REVIEW_REQUIRED; không tin label client |

### 18.1. Chính sách hỗn hợp

Một hệ thống có thể cho **support agent** xem trạng thái đơn trên mọi thiết bị được xác thực, nhưng chỉ cho xem **ảnh giấy tờ** trên managed desktop với quyền riêng. Đây là lý do không áp một chính sách “mọi màn hình phải cấm chụp” một cách máy móc.

### 18.2. Obligation phải thực thi thật

PDP có thể trả **ALLOW_WITH_MASKING_AND_CAPTURE_RESTRICTION**. Nếu client không hỗ trợ restriction mà policy coi nó là bắt buộc, ứng dụng phải chọn **DENY_RAW hoặc môi trường thay thế**, không tự bỏ obligation rồi tiếp tục gửi dữ liệu.

## 19. Policy-as-code: quy định screenshot protection theo label

Mẫu YAML dưới đây là **cấu hình chính sách minh họa**, không phải cú pháp của một MDM, DLP hay OS cụ thể. Những trường như approved/reviewed phải được gắn với **registry và phê duyệt thực tế** trước khi áp dụng.

~~~yaml
policy_id: classification-aware-screen-protection-v3
version: 3
state: APPROVED_POLICY
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Data loss prevention
topic: Ngăn screenshot
policy_owner: information-security-and-privacy
data_owner_registry_ref: trusted-data-catalog
classification_registry_ref: trusted-effective-labels
purpose_registry_ref: approved-processing-purposes
device_registry_ref: approved-managed-device-posture
user_authorization_ref: trusted-identity-and-relationship-policy

defaults:
  unknown_label: REVIEW_REQUIRED
  missing_purpose: DENY_RAW
  missing_record_relationship: DENY_RAW
  client_claimed_capture_support: NOT_TRUSTED
  unsupported_mandatory_capture_control: DENY_RAW
  policy_engine_unavailable: DENY_RAW_AND_ALERT
  unverified_device: MINIMIZED_ONLY

actions:
  - view_minimized
  - reveal_field
  - view_original_document
  - download_original
  - export_authorized_copy
  - print
  - screen_share
  - use_ai_tool

label_controls:
  - label: PUBLIC
    required:
      - authorized_publication_version
    display: APPROVED_CONTENT_ONLY
    capture_restriction_required: false

  - label: INTERNAL
    required:
      - authenticated_identity
      - tenant_and_task_scope
      - approved_purpose
    display: MINIMIZED_BY_DEFAULT
    watermark: OPTIONAL_BY_RISK
    capture_restriction_required: false

  - label: CONFIDENTIAL
    required:
      - authenticated_identity
      - current_record_relationship
      - approved_purpose
      - field_allowlist
    display: MASKED_BY_DEFAULT
    reveal:
      require_server_authorization: true
      time_bound: true
      audit_metadata_only: true
    watermark: DYNAMIC_WITH_SAFE_SESSION_REF
    capture_restriction: ENABLE_WHERE_SUPPORTED
    unmanaged_device: MINIMIZED_ONLY

  - label: RESTRICTED
    required:
      - authenticated_identity
      - current_record_relationship
      - purpose_and_case_specific_authorization
      - category_specific_controls
      - approved_processing_environment
    display: SAFE_SUMMARY_UNLESS_REVEAL_APPROVED
    original_document:
      require_separate_action: true
      require_step_up_by_risk_policy: true
      no_shared_response_cache: true
    watermark: DYNAMIC_WITH_SAFE_SESSION_REF
    capture_restriction: REQUIRED_WHEN_APPROVED_WORKFLOW_SUPPORTS_IT
    unsupported_client: DENY_ORIGINAL_OFFER_SAFE_ALTERNATIVE

category_overrides:
  - category: authentication_secret
    render_original_by_default: false
    redirect_to_secret_workflow: true
    prohibit_unapproved_prompt_log_and_export: true

  - category: identity_document
    preview_only_when_possible: true
    watermark: DYNAMIC_WITH_SAFE_SESSION_REF
    limit_original_view_to_approved_reviewers: true

  - category: personal_contact
    allowed_fields_source: purpose_specific_field_allowlist
    default_render: MASKED

capture_capabilities:
  browser:
    cannot_guarantee_os_screenshot_block: true
    measures:
      - server_side_minimization
      - reveal_by_authorized_action
      - watermark_if_required
      - sensitive_cache_controls
  android_managed_native:
    request_os_capture_restriction_if_supported: true
    verify_activity_and_window_scope: true
  ios_ipados_native:
    distinguish_capture_detection_from_prevention: true
    on_observable_capture_state: MASK_OR_PAUSE_BY_POLICY
  windows_native:
    use_supported_window_capture_exclusion_if_reviewed: true
    verify_runtime_affinity_result: true
  desktop_other:
    capability_assessment_required: true
    claim_universal_prevention: false

watermark:
  use_opaque_session_reference: true
  do_not_embed_raw_personal_identifiers: true
  test_accessibility_and_visibility: true
  linkage_registry_access: need_to_know
  absolute_proof_of_capturer: false

lifecycle:
  on_label_or_assignment_change:
    - revalidate_access
    - invalidate_authorized_reveal
    - update_client_display_state
  on_session_end:
    - mask_sensitive_fields
    - expire_sensitive_view_capabilities
  on_deletion_or_retention_expiry:
    - stop_new_access
    - process_source_and_derived_copies
  on_restore:
    - reapply_current_acl_label_and_deletion_ledger

audit:
  allowed:
    - safe_actor_and_asset_refs
    - policy_version
    - label_version
    - action
    - decision_and_reason_code
    - device_capability_class
    - time_and_outcome
  prohibited:
    - raw_secret
    - full_customer_record
    - screenshot_image_by_default
    - clipboard_content
    - unredacted_camera_frame
    - full_signed_url

exceptions:
  approval_ref: authorized-sensitive-access-review
  require:
    - specific_asset_version
    - action_purpose_and_recipient
    - actor_scope
    - justification
    - expiration
    - compensating_controls
    - minimal_audit_evidence

review_triggers:
  - new_client_os_version_or_capture_api
  - new_data_category_or_classification
  - new_device_management_profile
  - new_screen_sharing_or_ai_integration
  - changed_session_record_or_export_policy
  - observed_capture_bypass_or_data_incident
  - changed_retention_or_backup_workflow
~~~

### 19.1. Policy intent khác khả năng thực thi

Trong YAML, cụm **capture_restriction: REQUIRED** mới là **yêu cầu**, chưa là bằng chứng OS đã thực thi. Cần công cụ hoặc PEP biến nó thành cấu hình thực tế, test kết quả, và nếu không đáp ứng thì **hạn raw display** thay vì tiếp tục gửi dữ liệu rồi đánh dấu PASS.

### 19.2. Conflict precedence

Rule category như **authentication_secret: render_original_by_default=false** phải được xét cùng policy chung của nhãn RESTRICTED. Không tự cho phép viewer có clearance cao mở secrets, hoặc dùng exception không đủ thẩm quyền để vượt điều kiện bắt buộc. Xác định **deny-overrides, exception scope và audit** trong policy engine.

## 20. Pseudocode: server quyết định view và field reveal

Pseudocode dưới đây thể hiện **quyết định bắt đầu từ dữ liệu và nhiệm vụ**, không lấy screenshot flag làm điều kiện duy nhất. Các services là trừu tượng, không phải thư viện production.

~~~python
def evaluate_sensitive_view(actor, asset_ref, task_ref, action, services):
    identity = services.identity.authenticate(actor)
    if not identity.active:
        return {"decision": "DENY", "reason": "identity"}

    asset = services.catalog.current_version(asset_ref)
    if asset is None or asset.deleted or asset.quarantined:
        return {"decision": "DENY", "reason": "asset_unavailable"}

    label = services.classification.verified_effective_label(asset)
    if label is None:
        return {"decision": "REVIEW_REQUIRED", "reason": "label_unknown"}

    task = services.workflow.current_task_for(identity, task_ref)
    if task is None or not services.relationship.assigned_to_asset(
        identity, task, asset
    ):
        return {"decision": "DENY", "reason": "record_scope"}

    purpose = services.workflow.approved_purpose(task, action)
    if purpose is None:
        return {"decision": "DENY", "reason": "purpose"}

    policy = services.policies.active_for(
        asset.record_class, label.name, asset.category_tags, action
    )
    if policy is None or not services.policies.is_trusted(policy):
        return {"decision": "DENY", "reason": "policy_unavailable"}

    device = services.device_trust.current_verified_posture(identity)
    if not services.authorization.allows(
        identity=identity, asset=asset,
        task=task, action=action, purpose=purpose, policy=policy
    ):
        return {"decision": "DENY", "reason": "authorization"}

    if action == "view_original_document":
        if not policy.original_view_permitted(device, identity):
            return {
                "decision": "MINIMIZED_ONLY",
                "reason": "client_or_permission_insufficient",
            }

    fields = policy.allowed_fields(identity, asset, purpose, action)
    if not fields:
        return {"decision": "DENY", "reason": "no_fields"}

    return {
        "decision": "ALLOW",
        "asset_version": asset.version,
        "label_version": label.version,
        "policy_version": policy.version,
        "fields": fields,
        "display_mode": policy.display_mode_for(action, device),
        "required_obligations": policy.obligations_for(device, action),
    }


def deliver_sensitive_view(actor, ref, task_ref, action, services):
    grant = evaluate_sensitive_view(
        actor, ref, task_ref, action, services
    )
    services.audit.metadata_only(actor, ref, action, grant)
    if grant["decision"] != "ALLOW":
        return services.responses.safe_masked_or_denied(grant)

    # Không serialize toàn bộ entity rồi chỉ làm mờ bằng CSS.
    data = services.data_access.project_authorized_fields(
        asset_ref=ref,
        exact_version=grant["asset_version"],
        allowed_fields=grant["fields"],
        enforce_tenant_scope=True,
    )

    if not services.authorization.revalidate_before_delivery(
        actor, ref, task_ref, grant
    ):
        return services.responses.safe_denied()

    return services.responses.apply_display_policy(
        data, display_mode=grant["display_mode"],
        obligations=grant["required_obligations"],
    )
~~~

### 20.1. Điểm cần kiểm chứng khi triển khai

- Không đưa **raw fields** vào response nếu quyết định là MINIMIZED_ONLY hoặc DENY.
- Chỉ **trusted server data** quyết định label, asset version, purpose và record scope.
- Client obligations như screenshot restriction **không thể xác minh tuyệt đối từ web**.
- Một token reveal có thời hạn không tự bảo đảm bên nhận xóa byte đã lấy trước đó.
- Sensitive response cache phải xét **principal/tenant/purpose/asset version** hoặc no-store phù hợp.
- Có kiểm tra lại quyền khi **record chuyển người phụ trách, label tăng, role bị thu hồi**.
- Mọi endpoint list/search/preview/download/export phải có **action policy riêng**.
- Pseudocode là mô hình khái niệm, chưa đủ kiểm soát race, distributed caches và tất cả framework behaviors.

## 21. Ví dụ Android Kotlin: hạn screenshot của sensitive window

Mẫu sau minh họa **bật/tắt FLAG_SECURE** trên một Activity Android được quản lý. Đây là **ví dụ tối giản về API**, không phải một mô-đun bảo mật đủ dùng độc lập; cần xác nhận behavior theo Android SDK và thiết bị mục tiêu.

~~~kotlin
import android.os.Bundle
import android.view.WindowManager
import androidx.appcompat.app.AppCompatActivity

class SensitiveEvidenceActivity : AppCompatActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        // Yêu cầu hệ điều hành hạn chế các cơ chế capture hỗ trợ.
        window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)

        // UI này phải chỉ render dữ liệu server đã cấp theo quyền.
        // Không truyền file gốc vào Activity nếu không thật sự cần.
        setContentView(R.layout.activity_sensitive_evidence)
    }

    override fun onDestroy() {
        // Giữ lifecycle rõ: một window không nhạy cảm không tự
        // được coi là bảo vệ bởi Activity này.
        super.onDestroy()
    }
}
~~~

### 21.1. Những gì mẫu này không làm

- Không kiểm tra danh tính, tenant, case assignment hoặc purpose.
- Không ngăn **camera ngoài**.
- Không đảm bảo mọi **popup, dialog, surface, external display và embedded webview** trong mọi thiết bị đều được bảo vệ theo cùng cách.
- Không xóa plaintext khỏi logs, clipboard, local cache và network responses.
- Không cung cấp export hợp lệ cho người dùng, UX, accessibility hay audit.
- Không chứng minh hệ điều hành đã chặn một capture cụ thể mà chưa **test runtime**.

### 21.2. Thiết kế đúng điểm đặt flag

Đặt flag **trước khi render dữ liệu nhạy cảm**. Nếu màn hình chuyển sang một view khác, quản lý lifecycle/window tương ứng; không vô tình làm mất bảo vệ trong animation, dialog hoặc activity navigation. Với sensitive content có thể xuất hiện trong nhiều window, cần **kiểm kê và kiểm thử từng cửa sổ**. Đừng chuyển flag bằng giá trị client tự khai về label.

### 21.3. Phân biệt kiểm tra API và thực tế

Test phải tạo một session trong môi trường được phép và kiểm tra screenshot/recording bằng **các phương pháp đại diện** trên thiết bị/phiên bản trong scope; nếu không thấy nội dung ở ảnh thì kết luận **đường thử được hạn chế**, không kết luận universal prevention.

## 22. Browser và capture event: ví dụ logic hỗ trợ, không phải chặn OS

Trên web, có thể thiết kế **sensitive content view state** để ẩn khi user không còn chủ động thực hiện tác vụ, nhưng không nên quảng cáo một đoạn JavaScript là bộ chống screenshot.

~~~javascript
// Pseudocode ý tưởng UI, không thay authorization của backend.
// Hành vi visibilitychange khác nhau theo browser/OS.
let revealActive = false;

async function requestReveal(taskRef, assetRef) {
  const result = await requestServerApprovedReveal(taskRef, assetRef);

  if (result.decision !== "ALLOW") {
    renderMaskedView();
    revealActive = false;
    return;
  }

  // Chỉ dùng fields server đã thực sự trả theo quyền.
  renderAuthorizedFields(result.allowedFields);
  revealActive = true;
  enableApprovedWatermark(result.safeSessionRef);
}

function hideSensitiveUi() {
  if (revealActive) {
    renderMaskedView();
    revealActive = false;
  }
}

document.addEventListener("visibilitychange", () => {
  if (document.hidden) {
    hideSensitiveUi();
  }
});

// Không có đoạn JS này bảo đảm ngăn screenshot của OS.
~~~

### 22.1. Rủi ro của ứng dụng web

Đoạn trên không thể “xóa” raw values khỏi network log, browser memory, script state hoặc screenshot đã chụp. Không trả raw JSON trước reveal rồi hy vọng CSS mask đủ. Tình huống **capture khi trang vẫn visible** hoàn toàn có thể xảy ra mà không có visibilitychange.

### 22.2. Cách cải thiện

Phần backend phải trả **projection theo quyền**; client giảm cache/persistence; watermark chỉ dùng safe references; chuyển focus và session timeout được thử nghiệm trên browser mục tiêu. Với RESTRICTED data yêu cầu chặn OS capture, dùng **môi trường native/managed có khả năng đã xác minh hoặc không hiển thị bản gốc trên web thông thường**.

## 23. State machine của sensitive view và capture handling

Một state machine giúp phân biệt **view đã được cấp, view đang hiển thị, phát hiện capture và trạng thái thu hồi**.

~~~mermaid
stateDiagram-v2
    [*] --> MASKED
    MASKED --> AUTHORIZING: Request reveal
    AUTHORIZING --> MASKED: DENY / REVIEW
    AUTHORIZING --> PROTECTED_VIEW: ALLOW + obligations satisfied
    PROTECTED_VIEW --> MASKED: Timeout / task changed
    PROTECTED_VIEW --> CAPTURE_OBSERVED: Capture signal if supported
    CAPTURE_OBSERVED --> MASKED: Policy requires hide/pause
    CAPTURE_OBSERVED --> PROTECTED_VIEW: Reviewed continuation
    PROTECTED_VIEW --> REVOKED: Assignment or label changes
    MASKED --> REVOKED: Session revoked
    REVOKED --> [*]
~~~

**CAPTURE_OBSERVED không đồng nghĩa CAPTURE_PREVENTED.** Một thông báo có thể đến sau screenshot, hoặc chỉ phản ánh recording state mà không cho biết frame nào đã được lưu.

### 23.1. Khi quyền thay đổi giữa phiên

Nếu record được chuyển người phụ trách, label tăng RESTRICTED hoặc thiết bị mất compliance, ứng dụng phải **ngừng cấp raw data mới, invalidate scoped reveal và cập nhật view** trong giới hạn quan sát. Không khẳng định điều này xóa ảnh đã được chụp trước đó. Với long-lived sessions và offline client, cần thiết kế **session expiry, revocation và reconnect check**.

### 23.2. Chống race và TOCTOU

Chỉ kiểm tra quyền lúc user mở tab không đủ khi một request tải tài liệu gốc hoàn tất vài giây sau và quyền đã bị thu hồi. Cần revalidate ở **điểm giao dữ liệu**, sử dụng asset/label/policy versions; với video streaming/remote view, định nghĩa semantics khi quyền mất giữa phiên.

## 24. Các đường bypass không phải screenshot: API, cache, export và AI

Khi thiết kế chống screenshot, phải kiểm tra **điểm dữ liệu rời ứng dụng qua đường khác**. Một cửa sổ bị giới hạn capture nhưng API vẫn cung cấp dữ liệu raw khiến biện pháp trở nên kém hiệu quả.

| Đường dữ liệu | Ví dụ | Biện pháp |
| --- | --- | --- |
| **GET API** | User đổi object ID để đọc hồ sơ khác | Object-level authorization, tenant/relationship |
| **GraphQL** | Resolver trường nhạy cảm dù UI không hiển thị | Field-level policy ở resolver |
| **Search/list** | Snippet hoặc title chứa PII | Metadata ACL, query scoping |
| **Download endpoint** | Ảnh gốc dù UI chỉ preview | Action riêng, recipient và channel controls |
| **Export/print** | CSV/PDF chứa hàng loạt record | Bulk entitlement, minimization và lifecycle |
| **Clipboard** | Copy raw field khi UI đang reveal | Controlled action, không coi copy disable là screenshot blocking |
| **Browser cache** | Raw response được cache chung user | No-store/scope isolation và TTL |
| **Mobile local store** | SQLite/cache còn plaintext sau logout | Data minimization, secure storage, deletion |
| **CDN/presigned URL** | File gốc truy cập ngoài UI | Link TTL/scope, proxy khi cần, access revalidation |
| **RAG/AI tool** | Agent gọi readAllCustomers thay vì đúng record | Tool gateway theo user/tenant/field/purpose |
| **Logs/APM** | Raw screenshot hoặc request payload bị ghi | Metadata-only observability |
| **Meeting recording** | Screen share vào video lưu ở SaaS | Recording control, recipient/retention |
| **Backup/restore** | Hồi sinh bản đã xóa/quyền cũ | Reapply current label/ACL/deletion ledger |

### 24.1. Không dùng “no screenshot” để che lỗi truy cập

Nếu user có thể đọc toàn bộ dữ liệu qua API, một browser script hoặc network client có thể sao chép dữ liệu **mà không chụp màn hình**. Trọng tâm vẫn là **data classification, need-to-know, least privilege, field projection, purpose và recipient rules**.

### 24.2. Khi user có quyền nhận bản sao

Một cá nhân có thể có quyền hợp lệ được cung cấp hồ sơ của chính họ hoặc biên nhận cần lưu. Không nên dùng screenshot restriction làm lý do tự động ngăn các quyền/quy trình hợp lệ. Thiết kế **kênh xuất bản sao có xác thực, bảo vệ và thời hạn** riêng, có thể phù hợp hơn để họ không phải chụp ảnh màn hình.

## 25. Logs, screenshot evidence và quyền riêng tư

Hệ thống không nên tự động **chụp màn hình toàn bộ phiên** chỉ để kiểm tra người khác có chụp hay không. Một ảnh giám sát thường chứa **nhiều PII, bí mật, thông tin ngoài mục đích** và có thể tạo rủi ro nghiêm trọng hơn bản chụp đang muốn ngăn.

### 25.1. Metadata audit tối thiểu

| Sự kiện | Có thể lưu | Không nên mặc định lưu |
| --- | --- | --- |
| Sensitive view requested | Actor/asset-safe-ref, task/action, label/version, time | Raw hồ sơ |
| Reveal approved | Policy ID/version, purpose, fields category, TTL | Full giá trị đã reveal |
| Capture restriction enabled | Platform, capability class, result, OS version band | Toàn màn hình |
| Capture state observed | Event type, thời điểm, scope/confidence | Ảnh chụp thật hoặc tên file từ thiết bị |
| Reveal ended/revoked | End reason, asset version và kết quả | Snapshot màn hình cuối phiên |
| Export/print permitted | Action, scope, recipient, delivery state | Raw file trong audit log |
| Exception approved | Approver ref, case, purpose, expiry | Bản sao hồ sơ trong ticket chung |
| Suspected leak | Evidence safe ref, incident scope, reviewer | Bản screenshot không bảo vệ ở APM |

### 25.2. Sự kiện screenshot không chứng minh vi phạm

Một user có thể chụp màn hình nội dung không nhạy cảm, cần lưu bằng chứng hỗ trợ hoặc có hành động ngoài ứng dụng. **Capture event không tự chứng minh đã có rò rỉ, người chụp có ý định sai hoặc dữ liệu đã rời thiết bị**. Điều tra phải xét ngữ cảnh, chính sách, quyền và bằng chứng độc lập.

### 25.3. Watermark mapping là tài sản nhạy cảm

Nếu watermark dùng opaque session ID để truy vết, bảng **session ID → identity/case/device** có thể tiết lộ cá nhân và hành vi truy cập. Giới hạn IAM, mục đích, retention và truy vấn bảng; đừng đặt raw email/số nhân viên trên màn hình chỉ để thuận tiện điều tra.

### 25.4. Giám sát người lao động phải có thẩm quyền và giới hạn

Các biện pháp theo dõi màn hình/recording có thể ảnh hưởng quyền riêng tư. Cần xác định **mục đích, phạm vi công việc, phương thức thông báo, dữ liệu lưu, chủ sở hữu và quyền kiểm tra/điều tra** theo quy định áp dụng. Không biến chương trình DLP thành cơ chế thu thập liên tục mọi nội dung cá nhân trên thiết bị.

## 26. Retention, deletion và bản sao từ capture

Khi có screenshot, file recording hoặc transcript, một **bản sao mới** có thể nằm ngoài data map gốc. Chính sách cần quản lý **trong phạm vi khả năng kiểm soát và nghĩa vụ thực tế**.

| Bản sao | Tài sản cần quản lý |
| --- | --- |
| Ảnh screenshot đã được người dùng lưu | Thiết bị, thư mục ảnh, backup/sync cá nhân hoặc doanh nghiệp |
| Recording từ công cụ họp | Video, âm thanh, transcript, AI meeting notes, thumbnails |
| Watermark/audit evidence | Event metadata và session mapping |
| Ticket xử lý sự cố | File đính kèm/chứng cứ có quyền và retention riêng |
| Sensitive-view screenshot do QA tạo | Test fixture tổng hợp, môi trường test, cleanup |
| Browser/mobile cache | Bản raw field cũ, local storage, service worker/SQLite |
| VDI session recording | Data store của giải pháp remote nếu được bật |
| Export được phép | PDF/CSV và người nhận sau delivery |
| Backups của nguồn và dẫn xuất | Versions, access policy và restore ledger |

### 26.1. Không đồng nhất hết hạn quyền với xóa ảnh

Tắt account hoặc thu hồi task **không xóa mọi screenshot đã lưu**. Có thể xử lý những bản nằm trong hệ thống/thiết bị quản trị theo công cụ và nghĩa vụ, yêu cầu đối tác/người nhận xóa theo quy trình, nhưng phải ghi **bản nào đã xác minh và bản nào chưa xác minh**.

### 26.2. Retention theo record class và purpose

Một bản screenshot làm chứng cứ incident, một ảnh biên nhận hợp lệ và một video training có thể có **thời hạn khác nhau**, không suy trực tiếp từ PUBLIC/RESTRICTED. Nếu có legal hold, chỉ áp theo phạm vi và thẩm quyền; không giữ toàn bộ recordings/telemetry vô hạn.

### 26.3. Restore phải áp chính sách hiện hành

Khi phục hồi backup, dữ liệu RESTRICTED từng bị xóa hoặc đổi nhãn không được tự công khai theo ACL cũ. Trước phục vụ phải áp **current classification, access permissions, correction/deletion ledger và trạng thái retention/hold**, bao gồm các recording và bản dẫn xuất có trong scope.

## 27. Governance: ai quyết định và vận hành?

| Vai trò | Trách nhiệm |
| --- | --- |
| **Data owner** | Xác định nhãn/category, phạm vi use case, quyền xem và xuất |
| **Data steward** | Inventory/lineage và quản trị bản dẫn xuất từ màn hình |
| **Product/business owner** | Nhiệm vụ hợp lệ, UX, accessibility và nhu cầu lưu chứng từ |
| **IAM/Authorization owner** | Identity, case/tenant relationship, least privilege và revocation |
| **Security/DLP architect** | Threat model, capture control requirements, testing |
| **Mobile/desktop engineer** | Triển khai OS-supported flags/affinity và lifecycle |
| **Web/frontend engineer** | Masking/reveal, watermark, browser cache và safe view |
| **Backend/API engineer** | Server-side field projection và policy enforcement |
| **UEM/endpoint owner** | Managed devices, posture, restrictions và attestation |
| **VDI/remote access owner** | Session controls, clipboard, download và recording policy |
| **Privacy/Legal/Compliance** | Giám sát, purpose, xử lý chứng cứ, retention và quyền hợp lệ |
| **SRE/Operations** | Monitoring, drift, capture-control failures và availability |
| **Incident response** | Điều tra rò rỉ, evidence, containment và hậu kiểm |
| **User support/accessibility** | Hỗ trợ người dùng hợp lệ không dùng workaround |

### 27.1. Quy trình approval theo loại hành động

Đừng chỉ có một role “admin được tắt bảo vệ”. Các thao tác **view original, screen share, export, break-glass, capture restriction override và declassification** cần mức quyền khác nhau và evidence phù hợp. Một người tạo hồ sơ không mặc nhiên tự phê duyệt hạ nhãn hoặc xuất nguyên bản.

### 27.2. Review triggers

- Thêm **label/category, field PII hoặc sensitive record class**.
- Thêm **OS/platform, browser, managed-device profile, VDI client**.
- Thay **API/schema, export, download, screen sharing, AI tool/meeting service**.
- Thay **watermark design, capture event/OS API version hoặc remote display**.
- Nhãn asset thay, assignment/role bị thu hồi hoặc tenant architecture đổi.
- Phát hiện **screen capture leak, false capture alarm hoặc client bypass**.
- Thay **retention, backup, incident evidence, yêu cầu privacy và accessibility**.

## 28. Incident response khi ảnh chụp nhạy cảm bị phát tán

Một bản ảnh chụp hồ sơ RESTRICTED được gửi ra nhóm chat không được phép có thể là sự cố; cần điều tra theo phạm vi thực và tránh tạo thêm bản sao.

1. **Tiếp nhận tín hiệu** từ người dùng, DLP alert, watermark hoặc báo cáo đối tác.
2. **Xác minh nội dung thực**: dữ liệu/nhãn/category nào và thời điểm nào, không suy từ tên file.
3. **Xác định recipient và scope** của việc chia sẻ, những nhóm hoặc hệ thống đã nhận.
4. **Containment:** ngừng share/link/access mới, yêu cầu hạn tiếp tục phát tán theo thẩm quyền.
5. **Bảo tồn evidence có kiểm soát:** dùng kho/incident case có quyền hẹp, không phát bản ảnh trong chat chung.
6. **Đối chiếu watermark + access logs + session evidence**; không dùng watermark duy nhất để quy trách nhiệm.
7. **Phân biệt dữ liệu đã nhìn thấy và thực sự được gửi**; event screenshot không tự chứng minh delivery.
8. **Đánh giá lỗ hổng gốc:** API trả quá nhiều, raw view không cần, thiết bị ngoài scope, cache, recorder, user workflow.
9. **Xem dữ liệu dẫn xuất**: OCR của ảnh chụp, video, AI caption, các bản lưu ở cloud hoặc chat.
10. **Security/Privacy/Legal đánh giá nghĩa vụ thông báo và hỗ trợ bên liên quan** theo tình huống.
11. **Khắc phục và thử lại:** chính sách view, OS control, user guidance, device scope, monitoring.
12. **Ghi giới hạn:** không tuyên bố “đã xóa hoàn toàn” khi bản đã xuất hiện ngoài hệ thống không thể xác minh.

### 28.1. Nếu screenshot chứa credential

Ngoài việc xử lý bản ảnh, phải đánh giá **revocation/rotation của credential đang có hiệu lực**, scope của token và logs liên quan. Chỉ che ảnh trên UI không bảo vệ một secret đã bị lộ ở bản sao.

### 28.2. Không điều tra bằng cách phát thêm raw PII

Cần người được ủy quyền, access logs và artifact handling riêng. Một bản ảnh chụp được share vào incident chat công khai “để mọi người xem” có thể tạo vòng rò rỉ mới. Ưu tiên metadata/thumbnail đã hạn nội dung và kho evidence được quản lý.

## 29. Negative tests: xác minh từng tuyên bố kỹ thuật

| Test | Kỳ vọng |
| --- | --- |
| Browser thông thường cố dùng OS screenshot | Không tuyên bố chặn nếu chỉ có JS/CSS |
| Web page chặn PrintScreen nhưng dùng OS capture khác | Test cho thấy giới hạn, không coi PASS tuyệt đối |
| User mở DevTools đọc raw field đã ẩn bằng CSS | Fail để sửa API projection |
| Role đúng nhưng case thuộc tenant khác | Server DENY trước gửi raw |
| Label do client khai PUBLIC nhưng catalog RESTRICTED | Dùng effective verified label |
| Record chuyển assignee khi view đang mở | Ngừng cấp raw dữ liệu mới, mask/revalidate |
| RESTRICTED view trên unmanaged browser | Không gửi original nếu policy yêu cầu môi trường protected |
| Android sensitive Activity không bật flag | Test capture phát hiện implementation gap |
| Android flag bật nhưng dialog/popup khác window | Kiểm tra vùng không được bảo vệ |
| Android app chuyển task/recent apps | Kiểm tra preview và capture trên thiết bị trong scope |
| Android casting/external display | Test behavior thật, báo phần ngoài support |
| iOS screenshot notification đến sau capture | Không ghi “prevented”; xử lý đúng sự kiện |
| iOS recording/mirroring signal | Mask/pause nếu support, kiểm tra timing |
| Windows display-affinity API trả lỗi | Không báo capture protection active |
| Windows window khác/process khác | Không suy window ban đầu bảo vệ mọi UI |
| macOS/Linux không có cơ chế đáng tin | Không cấp raw nếu mandatory control không đạt |
| Managed-device attestation quá hạn | Revalidate, không dùng stale compliant status |
| Client header tự khai “capture-blocked=true” | Không được tin để mở raw |
| VDI clipboard/download bị hạn nhưng camera ngoài | Ghi giới hạn, không tuyên bố universal |
| Recording cuộc họp chứa màn hình RESTRICTED | Video/transcript có classification và retention |
| File screenshot từ người có quyền được đưa lên AI | Recipient/purpose/DLP chặn khi không được duyệt |
| Nút reveal không có server check | Fail object/action authorization |
| Reveal trên tab khác session/user | Không cache chung raw response |
| Download-original còn mở khi UI screenshot protected | Test quyền export riêng phát hiện gap |
| Watermark nằm ở góc và crop mất | Test nhận biết giới hạn thiết kế |
| Watermark chứa email/số điện thoại nhân viên | Privacy review FAIL |
| Screen reader không đọc được phần hợp lệ | Accessibility positive test FAIL |
| Chặn toàn bộ biên nhận hợp lệ | Positive workflow test FAIL |
| Chụp camera ngoài | Ghi residual risk, không coi OS control thất bại tuyệt đối |
| Screenshot event ghi toàn ảnh vào APM | Data minimization test FAIL |
| Session revoke nhưng image đã được lưu ngoài thiết bị | Không tuyên bố đã xóa bản sao |
| Restore snapshot làm lộ view cũ | Reapply current ACL/label/deletion trước serve |
| AI tool lấy record ngoài quyền qua API | Tool gateway DENY trước model context |
| User share màn hình khi view đang reveal | Có safe mode/mitigation theo khả năng quan sát |
| Local browser cache giữ raw sau logout | Test cache/storage và hạn dữ liệu |
| False screenshot alert tạo incident tự động | Cần triage và evidence bổ sung |

### 29.1. Test matrix theo platform và capability

Mỗi test cần ghi:
- OS, phiên bản, device/OEM hoặc browser/VDI client.
- Cửa sổ/activity/view và nhãn/category hiện hành.
- Capture path đã thử: shortcut, OS API, recording, sharing, recent apps.
- User role, tenant/case, purpose và policy version.
- Kết quả: **blocked-on-tested-path, detected-after-event, masked, still-visible, unsupported, unknown**.
- Evidence metadata và người test, không cần giữ raw screenshot chứa production PII.
- Regression window khi nâng OS hoặc đổi UI/client.

### 29.2. Positive tests là bắt buộc

Một giải pháp không cho ai xem hồ sơ sẽ “chặn screenshot” nhưng không phục vụ nghiệp vụ. Cần test **người đúng quyền xem đúng field, người cần biên nhận nhận bản hợp lệ, người khuyết tật dùng trợ năng, support xử lý ticket trong thời gian chấp nhận được**. Security control phải khả thi và đo được.

## 30. Metrics: đo mức kiểm soát mà không giả độ an toàn tuyệt đối

| KPI | Cách đo | Bẫy cần tránh |
| --- | --- | --- |
| **Sensitive-view inventory coverage** | Views/routes/windows được kiểm kê / tổng nguồn đã phát hiện | Shadow endpoint/preview còn thiếu |
| **Server-side minimization coverage** | Sensitive fields được bảo vệ bằng projection theo policy | Chỉ đếm UI mask không đủ |
| **Conditional reveal coverage** | Reveals kiểm authz, purpose, scope và TTL | Client-side blur không là reveal control |
| **Platform protection capability** | Views có OS-supported control được xác minh trong scope | Không tính browser JS là OS capture block |
| **Capture-path test pass** | Đường capture đã thử bị hạn/che / tổng đường bắt buộc trong test matrix | Không suy toàn thế giới từ một số thiết bị |
| **Unsupported-platform footprint** | Sessions nhạy cảm ở client thiếu mandatory capability | Không lấy mẫu số chỉ từ thiết bị PASS |
| **Watermark presence & quality** | Views trong scope có watermark phù hợp | Presence không là leak prevention |
| **Unmanaged sensitive exposure** | Số phiên/asset RESTRICTED đã hiển thị ngoài scope | Cần audit/authorization thực |
| **Excessive-field exposure** | Fields raw được render ngoài purpose | Có thể làm tăng rủi ro hơn mọi flag |
| **Revocation propagation latency** | Từ thay quyền/nhãn đến ngừng cấp raw | Đừng hứa thu hồi ảnh cũ |
| **Sensitive export exceptions** | Original/print/download exceptions có review | Không dùng cấp quyền tạm vĩnh viễn |
| **Capture signal incidence** | Event đã quan sát trong phạm vi OS hỗ trợ | Không bằng số vụ rò rỉ |
| **Incident evidence quality** | Cases có scope/recipient/time và evidence hợp lệ | Không thu raw screen liên tục để nâng score |
| **User task completion** | Tác vụ hợp lệ hoàn tất cùng kiểm soát | Deny-all có thể cho chỉ số “rò rỉ bằng 0” |
| **Accessibility impact** | Issues từ screen readers/assistive workflows | Bảo mật làm mất khả năng tiếp cận |
| **Derived-copy disposition** | Video/screenshot/incident artifacts có owner/retention | Không khẳng định kiểm soát thiết bị ngoài scope |

### 30.1. Ví dụ coverage có giới hạn

Giả sử có **40 sensitive views** thuộc chính sách kiểm soát: 30 view đã có server-side minimization, 8 view mới chỉ che bằng CSS, 2 view chưa kiểm tra. **Coverage của kiểm soát minimization ở server = 30/40 = 75%**, không được cộng 8 view CSS như đã đạt. Trong 30 view đó, chỉ 12 nằm trên native client có khả năng hạn capture được test; phải **báo riêng OS-capture coverage theo platform**, không gộp thành “75% ngăn screenshot”.

### 30.2. DLP không đo bằng số screenshot ít

Số sự kiện screenshot giảm có thể do ít người dùng, OS không phát tín hiệu, người ta dùng thiết bị ngoài hoặc policy không còn hiển thị raw content. Không có sự kiện capture được ghi nhận **không chứng minh không ai đã chụp**. Đo **kiểm soát nội dung và đường dữ liệu** cùng outcome được xác minh.

## 31. Case study: Support xem giấy tờ khách qua trình duyệt

**Bối cảnh.** Một nền tảng thương mại có portal Support. User Support được xem mọi ticket cùng tenant nếu có role SUPPORT. API GET /customers trả toàn bộ CustomerEntity gồm địa chỉ, số điện thoại, lịch sử mua và ảnh định danh. Frontend chỉ che số bằng CSS. Quản lý yêu cầu “cấm screenshot” nên nhóm Frontend chặn phím PrintScreen, chuột phải và hiển thị watermark chứa email nhân viên. Nhân viên dùng browser cá nhân hoặc smartphone chụp màn hình. Một công cụ screen share của bộ phận hỗ trợ ghi video vào SaaS, có transcript do AI tạo. Sau một vụ rò rỉ, team điều tra chụp lại ảnh sự cố rồi đưa vào hệ thống ticket chung; logs lưu raw CustomerEntity vì muốn truy vết.

### 31.1. Những ranh giới đang sai

| Ranh giới | Vấn đề | Thiết kế sửa |
| --- | --- | --- |
| Role → record | SUPPORT được xem toàn bộ ticket tenant | Record/case assignment, need-to-know |
| API → frontend | Raw CustomerEntity dù UI mask | Server projection/field allowlist |
| Web screenshot | Chặn phím PrintScreen không chặn OS capture | Không tuyên bố web screenshot prevention; giảm raw display |
| Watermark | Email nhân viên bị đưa vào bản ảnh | Dùng opaque session reference, hạn mapping |
| BYOD/unmanaged | Không thể xác minh mandatory capture restriction | Không hiển thị original RESTRICTED, offer managed workflow |
| Giấy tờ | Full-size raw image hiện không điều kiện | Safe summary/preview có scope và step-up khi cần |
| Screen share | Video SaaS có raw sensitive content | Presentation mode, recipient/recording controls |
| AI transcript | Dẫn xuất chứa dữ liệu cá nhân | Classify, minimize, retention và deletion |
| Incident evidence | Bản ảnh gửi ticket chung | Protected evidence store, access scope |
| Logs | Raw CustomerEntity trong APM | Metadata-only log, incident handling |

### 31.2. Kiến trúc đích

~~~mermaid
flowchart TD
    USER[Support agent có task] --> GATE[Identity + current case assignment]
    GATE --> POLICY[Classification, purpose, action, device]
    POLICY -->|DENY| NO[Không gửi raw asset]
    POLICY -->|MINIMIZED| SAFE[Safe order status/case summary]
    POLICY -->|Approved sensitive review| NATIVE[Managed secure viewer]
    SAFE --> WEB[Web portal chỉ fields cần]
    NATIVE --> CAP[OS capture restriction nếu supported]
    NATIVE --> WM[Opaque session watermark]
    NATIVE --> TEMP[Time-bound reveal / step-up]
    WEB --> AUDIT[Metadata audit]
    NATIVE --> AUDIT
    POLICY --> EXPORT[Separate authorized export path]
    EXPORT --> AUDIT
    AUDIT --> LIFE[Retention/incident evidence controls]
~~~

### 31.3. Kế hoạch triển khai theo mức rủi ro

1. **Chặn API lộ ngoài scope:** thêm record-level/tenant/purpose checks, không trả full entity.
2. **Giảm fields:** status và thông tin đủ hỗ trợ; contact reveal theo nhiệm vụ.
3. **Tách original evidence:** chỉ trong review workflow với authorization/step-up và managed viewer nếu bắt buộc.
4. **Định nghĩa capture claims:** browser không thể ngăn OS screenshot chung; native control chỉ trong tested scope.
5. **Dùng watermark an toàn:** session reference, không đưa raw email hoặc customer name vào watermark.
6. **Giải quyết nhu cầu hợp lệ:** biên nhận/export theo quyền, UX và accessibility.
7. **Kiểm soát screen sharing:** demo bằng synthetic data, hạn recording/review recipient.
8. **Đánh giá derived data:** video, transcript, AI summary, preview và backup.
9. **Sửa logs/evidence:** không ghi raw CustomerEntity; đánh giá các bản tồn lưu.
10. **Test và đo:** cross-tenant, web raw bypass, device capabilities, capture paths, watermark, role revoke.
11. **Incident process:** metadata và secure evidence, xác định bản phát tán, không tạo thêm sao chép.
12. **Reassess khi OS/client đổi** và khi data category mới được thêm vào.

### 31.4. Điều kết luận có thể khẳng định

Sau thay đổi, nhóm có thể báo: “Những màn hình được chọn đã giảm dữ liệu ở server; tài liệu RESTRICTED chỉ mở qua quy trình có quyền trên thiết bị được hỗ trợ, có cơ chế hạn screen capture đã được test; nguy cơ chụp bằng camera và các bản ảnh đã phát tán vẫn tồn tại.”

**Không nên báo:** “Ứng dụng đã chống mọi screenshot, mọi rò rỉ bị loại bỏ.”

## 32. Bài tập thực hành và đáp án định hướng

### 32.1. Đề bài

Một công ty có hệ thống HR và Support cùng dùng một web portal. Tài sản gồm:
- **A:** danh sách số điện thoại nhân viên, CONFIDENTIAL/personal_contact.
- **B:** phiếu lương, CONFIDENTIAL/financial_record.
- **C:** hồ sơ định danh được tải lên, RESTRICTED/identity_document.
- **D:** hướng dẫn onboarding nội bộ, INTERNAL/operations.
- **E:** API token dùng cho một service, RESTRICTED/authentication_secret.

Bộ phận bảo mật muốn “cấm screenshot tất cả màn hình”. Nhân viên sử dụng **Chrome trên Windows, Android native app, iPhone cá nhân, một số VDI client và thiết bị hỗ trợ tiếp cận**. Ứng dụng hiện trả raw API JSON cho mọi user có role HR, che vài trường bằng CSS và dùng watermark là email. Kết quả screen recording của cuộc họp được đưa vào SaaS và AI tóm tắt. Quản lý HR cần gửi phiếu lương cho chính nhân viên theo quy trình hợp lệ; đội Support cần xác minh giấy tờ trong các ticket đã được phân công.

**Yêu cầu:**
1. Lập ma trận asset–label/category–actor/action–purpose–device–người nhận.
2. Chỉ ra những tình huống nên **không hiển thị raw data** thay vì cố ngăn screenshot.
3. Nêu chính xác khả năng và giới hạn của **browser, Android FLAG_SECURE, iOS và Windows display affinity**.
4. Thiết kế **masked-by-default + reveal có hạn + server authorization** cho A/B/C.
5. Xử lý E như thế nào để raw secret không xuất hiện trong screenshot?
6. Chọn watermark không lộ PII và phân tích vì sao watermark không chứng minh người chụp.
7. Thiết kế path cho người dùng nhận **phiếu lương/biên nhận hợp lệ**.
8. Vẽ state machine cho sensitive view khi session/assignment đổi hoặc capture signal xuất hiện.
9. Đề xuất ít nhất 12 negative tests và positive tests về accessibility.
10. Đề xuất log/incident/retention cho screen recordings, meeting transcripts và ảnh chứng cứ.
11. Định nghĩa metrics phân biệt **sensitive view protection** với việc “không có screenshot”.
12. Giải thích nguy cơ của một browser CSS-only solution.

### 32.2. Đáp án định hướng

**Câu 1–2:** HR chỉ được xem hồ sơ thuộc nhiệm vụ; Support chỉ được xem case được giao; người nhận lương có quyền nhận đúng phiếu lương của mình qua kênh hợp lệ; A có thể mask số và dùng proxy contact; B có thể có download/export theo quyền, không mặc định raw ở dashboard; C chỉ dùng controlled review; D ít nhạy cảm hơn nhưng vẫn cần scope; E không nên hiện raw token trong giao diện bình thường, dùng secret manager.

**Câu 3:** browser JavaScript không có API chung để cấm OS screenshot; Android hỗ trợ hạn capture ở một số đường qua FLAG_SECURE; iOS có detection/capture-state signals tùy phiên bản nhưng không công tắc chung ngăn mọi screenshot; Windows display affinity có điều kiện và không là DRM. Mọi cơ chế đều **không chặn camera ngoài**.

**Câu 4:** server trả các trường đã giảm dữ liệu; khi reveal, kiểm actor, record, purpose, label/version, device requirements và TTL; client mask khi timeout/capture state nếu hỗ trợ. Khi raw đã được gửi thì không thể bảo đảm “xóa mọi bản”.

**Câu 5:** dùng workload-secret manager, không log/render raw token; nếu phải rotate/reveal theo ngoại lệ thì identity/approval/TTL/copy restrictions phù hợp. Screenshot control không thay quản trị credential.

**Câu 6:** dùng opaque session ref hoặc case ref được xem xét, không dùng email, số điện thoại hoặc định danh người thật trong watermark. Nó có thể bị crop và người dùng/tài khoản có thể bị mượn.

**Câu 7:** export đúng phiếu lương của người nhận, có xác thực, quyền, file protection và retention phù hợp. Không bắt user phải chụp ảnh vì sản phẩm chặn export hợp pháp.

**Câu 8:** MASKED → AUTHORIZING → PROTECTED_VIEW → MASKED/REVOKED; capture event chỉ có thể dẫn tới trạng thái che tiếp theo, không chứng minh capture trước đó đã bị chặn.

**Câu 9:** test object-level/tenant, raw JSON, browser, Android OEM/window/dialog, iOS timing, Windows OS/affinity results, VDI camera residual risk, capture/recording, cache/backup, watermark và accessible workflows.

**Câu 10–11:** video/transcript/AI notes là dữ liệu dẫn xuất, cần category, ACL, purpose và retention; incident evidence dùng kho hạn quyền; metrics server-side minimization, tested capture-path coverage, unsupported device footprint, user task completion và residual risk.

**Câu 12:** CSS chỉ che presentation; nếu raw data đã trong DOM/API thì người dùng có thể lấy dữ liệu qua đường khác. Cần **backend projection và authorization** trước.

## 33. Những sai lầm thường gặp

| Hiểu lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “Tắt PrintScreen là ngăn screenshot.” | OS/công cụ khác/camera vẫn chụp | Mô tả phạm vi kỹ thuật, giảm raw display |
| “Web JavaScript có API chặn mọi screenshot.” | Không có API chuẩn phổ quát | Server minimization, managed/native workflow khi cần |
| “FLAG_SECURE ngăn cả camera ngoài.” | Camera đọc pixel vật lý | Không tuyên bố tuyệt đối |
| “iOS báo screenshot là đã chặn ảnh.” | Notification có thể đến sau event | Phân biệt detect/prevent, hạn display |
| “Windows affinity là DRM tuyệt đối.” | Chỉ áp theo điều kiện window/OS/capture | Runtime test và caveat |
| “Chặn screenshot trên UI là đủ.” | API, download, export, cache vẫn lộ | End-to-end authorization |
| “Blur bằng CSS làm dữ liệu không có ở client.” | DOM/network có thể giữ raw | Server-side projection |
| “Mọi RESTRICTED luôn phải ẩn không ngoại lệ.” | Có nghiệp vụ/quyền hợp lệ cần bản gốc | Approved controlled review/export |
| “Watermark chứng minh người chụp.” | Có thể crop/chỉnh, account dùng chung | Evidence bổ sung và điều tra |
| “Watermark dùng email là vô hại.” | Email thành dữ liệu phát tán mới | Safe opaque refs |
| “Có screen share thì toàn bộ frame bị phát hiện.” | Platform/app không nhìn mọi capture | Capability-specific claims |
| “VDI không thể bị chụp ảnh.” | Endpoint hiển thị pixel/camera ngoài | Data minimization và residual risk |
| “MDM quản trị tức là mọi app bị cấm capture.” | Tùy mode, OS, phiên bản, enrollment | Capability/integration testing |
| “Một screenshot event là một vụ rò rỉ.” | Có thể là hành vi hợp lệ, thiếu chứng cứ delivery | Triaging theo context |
| “Số screenshot event bằng 0 = an toàn.” | Có thể không quan sát được | Coverage và access/exposure metrics |
| “Ẩn sau timeout thì ảnh cũ bị xóa.” | Bản sao vẫn tồn tại | Lifecycle/recipient actions có giới hạn |
| “Đã mã hóa storage nên ảnh hiển thị an toàn.” | Plaintext render để đọc | View policy và access control |
| “Cấm screenshot thay quyền nhận bản sao.” | Có thể cản nghĩa vụ/quyền hợp lệ | Separate authorized export path |
| “Thu cả video user để điều tra tốt hơn.” | Tạo kho PII/surveillance lớn | Metadata-first evidence |
| “OS API được gọi là kiểm soát đã PASS.” | Có thể lỗi/không hỗ trợ theo window/OS | Runtime verification |
| “DLP screenshot giải quyết retention.” | Recording/screenshot có vòng đời riêng | Record class/purpose lifecycle |
| “Mọi accessibility tool đều nguy hiểm.” | Có nhu cầu truy cập hợp lệ | Thiết kế tiếp cận và policy theo rủi ro |

## 34. Checklist triển khai Ngăn screenshot

- [ ] Threat model liệt kê OS screenshot, recording, screen share, remote display và camera ngoài.
- [ ] Tuyên bố kỹ thuật theo **platform/capture path**, không dùng ngôn ngữ tuyệt đối.
- [ ] Có data inventory cho sensitive views, fields, files, preview, exports và recordings.
- [ ] Nhãn/category được lấy từ **verified effective classification**, không tin client tự khai.
- [ ] Authorization kiểm subject/action/resource/tenant/purpose và record relationship trước raw render.
- [ ] API chỉ trả field cần thiết; không chỉ mask bằng CSS.
- [ ] CONFIDENTIAL/RESTRICTED views có masked/minimized default phù hợp policy.
- [ ] Reveal có server authorization, scope, TTL và audit metadata.
- [ ] Raw secret ưu tiên được quản lý tại secret manager, không render nếu không cần.
- [ ] Download/print/copy/export/screen_share có quyền và điều kiện riêng.
- [ ] Web không được tuyên bố có khả năng chung chặn OS screenshot.
- [ ] Browser UI có cache controls, hide state và watermark nếu cần, nêu giới hạn.
- [ ] Android FLAG_SECURE được áp đúng sensitive window và kiểm thử theo thiết bị/OS.
- [ ] iOS detection và prevention được phân biệt; test timing/lifecycle.
- [ ] Windows display affinity được kiểm tra return/runtime trên version hỗ trợ.
- [ ] macOS/Linux/desktop remote được đánh giá theo compositor/platform thật.
- [ ] Managed-device attestations có nguồn đáng tin và freshness.
- [ ] Unsupported client không được nhận raw asset nếu mandatory control không đạt.
- [ ] VDI/RBI không được coi ngăn được camera ngoài.
- [ ] Watermark dùng safe session refs, không phát tán email/số định danh.
- [ ] Watermark có kiểm thử crop, zoom, responsiveness, accessibility và multi-monitor.
- [ ] Screen sharing/demo có safe presentation mode và synthetic data khi phù hợp.
- [ ] Recording/transcript/AI notes được phân loại và có retention/deletion riêng.
- [ ] API, GraphQL, search, cache, CDN, signed URL và AI tools không bypass policy.
- [ ] Session/case/label change kích hoạt revalidation và ngừng cấp raw mới.
- [ ] Không hứa xóa ảnh chụp đã rời khỏi thiết bị hoặc tổ chức.
- [ ] Audit không chứa raw screen/PII/secret theo mặc định.
- [ ] Capture event được triage, không tự kết luận user vi phạm.
- [ ] Incident evidence ở kho có quyền hẹp và thời hạn phù hợp.
- [ ] Backup/restore áp current label/ACL/deletion ledger trước phục vụ.
- [ ] Có UX/export hợp lệ cho biên nhận và quyền của người dùng.
- [ ] Accessibility được kiểm thử với các workflow có quyền.
- [ ] Negative tests bao phủ OS capture, cross-tenant, stale policy, raw API, watermark, logs.
- [ ] Positive tests bảo đảm người đúng nhiệm vụ hoàn thành công việc.
- [ ] Metrics phân biệt minimization coverage, capture capability và actual incidents.
- [ ] Đã ghi residual risk: physical camera, unmanaged device, copies already delivered.
- [ ] Có owner và review triggers khi OS, client, data category hoặc policy thay đổi.

## 35. Tổng kết: điều gì thực sự làm giảm rò rỉ qua screenshot?

Khi một nội dung nhạy cảm đã được hiển thị, người xem hoặc thiết bị xung quanh có thể tạo bản sao bằng nhiều cách. Vì vậy, cách làm bền vững là **giảm nội dung được hiển thị từ đầu, chỉ cho những người đúng quyền thấy đúng trường, hạn thời gian và kênh truy cập, rồi bổ sung OS-supported capture restrictions, watermark, managed environment và audit theo rủi ro**. Thiết kế tốt luôn giữ đường hợp lệ cho người cần bản sao, báo cáo giới hạn kỹ thuật và đo hiệu quả dựa trên bằng chứng thật.

**Ghi nhớ:** **“Ngăn screenshot” không phải một nút bật/tắt phổ quát.** Trên một số nền tảng native, ứng dụng có thể hạn một số đường capture; trong web thông thường không thể bảo đảm cấm OS screenshot; camera ngoài vẫn có thể chụp pixel được hiển thị. Biện pháp nền tảng là **trusted classification, least privilege, purpose limitation, server-side data minimization, masking/reveal có quyền, quản lý thiết bị, watermark thận trọng và kiểm soát bản sao/retention**. Chỉ tuyên bố thành công cho **đúng đường capture, phiên bản nền tảng và điều kiện đã được kiểm chứng**, không hứa loại bỏ hoàn toàn rò rỉ dữ liệu.


