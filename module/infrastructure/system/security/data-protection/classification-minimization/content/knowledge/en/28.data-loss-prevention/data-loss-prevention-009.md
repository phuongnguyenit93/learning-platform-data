# User coaching trong Data Loss Prevention: Hướng dẫn người dùng đúng thời điểm để bảo vệ dữ liệu

Một nhân viên hỗ trợ đang gửi báo cáo qua email cho nhà cung cấp. Tệp đính kèm có tên **booking-issues.csv**; nội dung có địa chỉ email khách hàng và ghi chú tự do. Khi nhấn **Gửi**, một hệ thống DLP chỉ hiển thị thông báo: “Vi phạm chính sách. Không thể gửi.” Nhân viên chưa biết làm gì tiếp theo, có thể đổi tên file hoặc thử một kênh khác để hoàn thành công việc. Nếu hệ thống **giải thích ngắn gọn rủi ro và gợi ý xuất báo cáo không chứa dữ liệu liên hệ**, người dùng có thể hoàn thành tác vụ an toàn hơn.

Trong Data Loss Prevention (DLP), **user coaching** là phương thức **hướng dẫn người dùng tại thời điểm họ đang thực hiện một thao tác có nguy cơ làm dữ liệu rời khỏi phạm vi cho phép**. Hệ thống có thể hiển thị thông tin bối cảnh, lý do, lựa chọn an toàn, quy trình phê duyệt, hoặc yêu cầu xác nhận có kiểm soát. User coaching không phải một cảnh báo chung cho mọi người và **không phải cơ chế tự động cấp phép vượt chính sách**.

Bài thuộc chương **Data loss prevention** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng dẫn thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích xử lý và phạm vi chia sẻ đến masking, hạn chế thu thập, retention, xóa dữ liệu, bảo vệ logs, bản sao và dữ liệu kiểm thử suốt vòng đời. User coaching kết nối các quyết định chính sách ấy với **hành vi thực tế của con người**.

Sau bài học, người học có thể:

- Phân biệt **user coaching, policy tip, just-in-time warning, block, override, justification, approval và đào tạo định kỳ**.
- Chọn tín hiệu **data classification, category, role, purpose, recipient, kênh và thiết bị** để quyết định khi nào hướng dẫn.
- Thiết kế lời nhắc **cụ thể, dễ hiểu, không lộ dữ liệu nhạy cảm, có lựa chọn an toàn**.
- Phân biệt trường hợp cho phép người dùng **hủy, sửa, thử lại, gửi yêu cầu phê duyệt, xác nhận có giới hạn** với trường hợp không được vượt chặn.
- Triển khai luồng hướng dẫn trong **email, chat, upload cloud, export, copy, USB, print/Print to PDF và AI prompt** với ranh giới kiểm soát rõ.
- Thiết kế policy engine, mẫu YAML, sơ đồ Mermaid, pseudocode và ví dụ Spring Boot để hỗ trợ flow có thể kiểm chứng.
- Đo lường **việc giảm rủi ro, hoàn thành nhiệm vụ an toàn, false positive, độ mệt mỏi vì cảnh báo**, không chỉ số lượng popup.
- Xây bộ kiểm thử, quy trình xử lý sự cố, phương án bảo vệ quyền riêng tư nhân viên và checklist nghiệm thu.

> **Lưu ý:** Các vai trò, ngưỡng, chính sách và định danh ví dụ trong bài mang tính giáo dục, không phải luật chung hay cấu hình mặc định của một sản phẩm DLP cụ thể. Khả năng can thiệp ở từng kênh phụ thuộc ứng dụng, hệ điều hành, DLP product, thiết bị được quản lý và cách dữ liệu đi qua hệ thống.

## 1. User coaching là gì?

Một chương trình DLP có thể **phát hiện** dữ liệu nhạy cảm, **đưa ra quyết định** theo chính sách và **thực thi** ở điểm dữ liệu rời khỏi phạm vi. User coaching bổ sung bước giao tiếp giúp người dùng hiểu và chọn hành động đúng khi policy cho phép lựa chọn.

Ví dụ:

> **Đang chia sẻ dữ liệu liên hệ khách hàng.** Tệp này có trường email nhưng bên nhận chỉ được phê duyệt nhận báo cáo số lượng. Hãy chọn **Tạo báo cáo đã loại dữ liệu liên hệ** hoặc **Hủy chia sẻ**. Nếu nhu cầu nghiệp vụ khác, chọn **Yêu cầu phê duyệt**, không gửi bản thô qua kênh khác.

Lời nhắc hữu ích vì chỉ rõ:

1. **Thao tác sắp diễn ra**: chia sẻ tệp.
2. **Loại dữ liệu**: dữ liệu liên hệ; không lặp địa chỉ cụ thể.
3. **Lý do**: bên nhận không thuộc phạm vi được duyệt.
4. **Hành động thay thế**: tạo bản đã giảm field.
5. **Đường xử lý hợp lệ**: yêu cầu phê duyệt.
6. **Kết quả mặc định**: bản thô chưa được gửi.

### 1.1. Coaching không phải chỉ là thông báo

Một popup “Dữ liệu này nhạy cảm” không nhất thiết giúp người dùng biết cần làm gì. Coaching hiệu quả đưa ra **quyết định có thể hành động**, gắn với công việc ngay lúc đó.

| Khái niệm | Điểm khác biệt |
|---|---|
| **Awareness training** | Đào tạo nhận thức theo đợt hoặc định kỳ |
| **Policy tip** | Thông tin ngắn trong giao diện về quy tắc liên quan |
| **Just-in-time coaching** | Hướng dẫn ngay trước hoặc tại thao tác có rủi ro |
| **Warning** | Cảnh báo có thể chấp nhận/hủy tùy chính sách |
| **Block** | Không cho thao tác vượt qua ranh giới |
| **Justification** | Thu thập lý do nghiệp vụ từ người dùng |
| **Override** | Cho phép ngoại lệ trong phạm vi được định nghĩa |
| **Approval** | Quyết định của chủ thể có thẩm quyền theo workflow |
| **Incident** | Sự kiện cần điều tra và xử lý tác động |
| **Positive reinforcement** | Phản hồi khi người dùng chọn phương án an toàn |

**Người dùng bấm “Tôi hiểu” không chứng minh đã có quyền chia sẻ.** Việc hiểu rủi ro và việc được phép xử lý dữ liệu là hai câu hỏi khác nhau.

## 2. Mục tiêu: thay đổi lựa chọn, không chỉ tạo ma sát

Chương trình DLP coaching nên giúp:

- **Ngăn phát sinh bản sao không cần** tại nơi nhận, vendor, máy cá nhân hoặc AI service.
- **Giúp công việc vẫn hoàn thành đúng quy trình** thay vì khiến người dùng tìm đường đi vòng.
- **Tăng hiểu biết tại thời điểm cụ thể** về classification, purpose và recipient.
- **Giảm vô tình chia sẻ sai người** hoặc đính kèm nhầm file.
- **Phát hiện nhu cầu nghiệp vụ chưa được policy mô tả** để cải tiến quy trình.
- **Đo chất lượng chính sách** bằng feedback và false positives.
- **Giảm cảnh báo lặp không có giá trị** để người dùng còn chú ý khi rủi ro thực sự cao.

### 2.1. Một ví dụ tốt và một ví dụ kém

**Kém:**

> Policy violation DLP-483. Bạn không được thực hiện thao tác này.

**Tốt hơn:**

> Bạn sắp gửi tệp chứa **dữ liệu liên hệ khách hàng** tới **địa chỉ ngoài tổ chức chưa được duyệt**. Tác vụ hỗ trợ này có thể dùng **bản tóm tắt không có email**. Chọn **Tạo bản tóm tắt**, **Đổi người nhận** hoặc **Hủy**. Nếu thật sự cần tệp này, hãy gửi yêu cầu phê duyệt.

Không cần in ra email khách hàng, số căn cước hoặc đoạn văn bản đã kích hoạt detector trong chính lời cảnh báo.

### 2.2. Đừng biến coaching thành kỹ thuật gây áp lực

Cảnh báo không nên:

- Dọa người dùng với ngôn ngữ mang tính trừng phạt khi họ có thể đang làm đúng nhiệm vụ.
- Đưa nút “Bỏ qua” lớn hơn nút “Dùng phương án an toàn”.
- Che giấu kết quả khi bấm “Tiếp tục”.
- Dùng thuật ngữ khó hiểu như “Classifier L3 Exfil Risk 0.84” thay cho lý do nghiệp vụ.
- Buộc người dùng khai nhiều thông tin cá nhân vào ô lý do không cần thiết.
- Đánh dấu mọi trường hợp cảnh báo là lỗi của nhân viên trước khi xác minh.

Mục tiêu là **hỗ trợ quyết định đúng và công bằng**, không tạo hồ sơ giám sát nhân viên thiếu kiểm soát.

## 3. Khi nào nên kích hoạt coaching?

Coaching nên xuất hiện ở **điểm quyết định có khả năng thay đổi hành động**, không phải cứ xem một trang có dữ liệu nhạy cảm là hiện popup.

Các điểm thường dùng:

| Kênh/hành động | Ví dụ trigger | Can thiệp phù hợp |
|---|---|---|
| **Email gửi ra ngoài** | Người nhận bên ngoài + file có dữ liệu CONFIDENTIAL | Kiểm tra recipient, đề xuất bản đã giảm dữ liệu |
| **Chat/file sharing** | Upload file từ workspace nhạy cảm vào chat ngoài | Chặn hoặc chỉ hướng dẫn dùng kênh đã duyệt |
| **Cloud upload** | Tải danh sách khách hàng lên tài khoản cloud cá nhân | Block và gợi ý kho tổ chức có quyền |
| **Export từ ứng dụng** | Analyst chọn xuất bảng raw thay aggregate | Cho tạo báo cáo aggregate, yêu cầu approval cho raw |
| **Copy/paste** | Sao chép dữ liệu nhạy cảm vào ứng dụng không quản lý | Cảnh báo hoặc chặn theo khả năng endpoint |
| **USB/removable media** | Sao chép hồ sơ CONFIDENTIAL sang USB không được duyệt | Deny/route tới phương án trao đổi khác |
| **Print** | In full ticket tại máy in chung | Gợi ý bản in tối thiểu hoặc secure release |
| **Print to PDF** | Tạo PDF chứa email trên thiết bị cá nhân | Xem như export; hạn chế và gợi ý report safe |
| **AI prompt** | Dán ticket có email vào công cụ AI chưa duyệt | Chặn trước khi gửi; hướng dẫn redaction/tool được phép |
| **Vendor support** | Upload debug bundle có token hoặc customer details | Loại trường không cần, thay gói chẩn đoán an toàn |
| **Public link** | Bật liên kết chia sẻ công khai cho attachment nội bộ | Chuyển sang người nhận cụ thể hoặc không chia sẻ |
| **Bulk download** | Tải nhiều bản ghi hơn nhiệm vụ thường lệ | Yêu cầu mục đích, giảm phạm vi hoặc approval |

Không phải mọi trường hợp nên hiện hộp thoại có thể nhấn tiếp tục. Với secret/key material hoặc mục đích/người nhận hoàn toàn không hợp lệ, **block là quyết định chính**, coaching chỉ giải thích cách đi đúng đường.

## 4. Những dữ kiện cần đánh giá trước lời nhắc

Một quyết định DLP coaching đáng tin phải lấy dữ kiện từ **nguồn được quản lý**, không từ một checkbox tự khai trong giao diện.

| Dữ kiện | Nguồn đáng tin cần xem | Điều cần tránh |
|---|---|---|
| **Actor/role** | IdP, session, RBAC assignment | Tin trường role trong request body |
| **Tenant/record scope** | Business authorization, owner/assignment | Cho actor A chia sẻ hồ sơ tenant B |
| **Classification** | Data catalog, label engine, policy | Tin label PUBLIC do client gửi |
| **Data category** | Field classification, content inspection | Đồng nhất mọi dữ liệu INTERNAL |
| **Purpose** | Purpose registry, workflow có thẩm quyền | Người dùng tự ghi “internal” để hợp thức hóa |
| **Operation** | API/event của hành động thực | Chỉ kiểm tra tên nút trên UI |
| **Recipient** | Directory, DSA registry, allowlist được quản trị | Nhìn domain email rồi mặc định trusted |
| **Destination** | Cloud tenant, service, printer hoặc endpoint inventory | Tin tên thiết bị tự khai |
| **Device posture** | MDM/EDR/DLP agent signal tin cậy | VPN = thiết bị được quản lý |
| **Volume** | Record/page/attachment counts, hành vi theo scope | Chỉ nhìn một file khi user chia nhiều lần |
| **Time** | Approval, TTL, current role | Giữ quyền cũ trong cache vô hạn |
| **Detector confidence** | Scanner và loại nội dung | “Không thấy PII” = không có PII |

### 4.1. Phân loại rủi ro không phải một số duy nhất

Một rule có thể dựa trên nhiều trục:

~~~text
risk_context =
    asset_label
  + content_categories
  + actor_permissions
  + verified_purpose
  + recipient_trust_and_agreement
  + destination_posture
  + volume
  + existing_approvals
  + detection_confidence
~~~

Dòng trên là biểu thức khái niệm, không phải phép cộng các điểm số vào một số duy nhất. Một **secret** không được phép chia sẻ không trở nên hợp lệ vì tổng điểm trung bình thấp.

### 4.2. Không để low confidence tự mở quyền

Với file chưa quét được hoặc nhãn UNKNOWN, cần xử lý theo rủi ro: quarantine/review, giới hạn recipient hoặc chuyển workflow được quản lý. **Không kết luận safe chỉ vì detector trả về 0 match.**

## 5. Các mức can thiệp từ nhẹ đến mạnh

| Mức | Quyết định | User experience | Khi dùng có thể phù hợp |
|---|---|---|---|
| **INFO** | Chỉ thông tin | Nhắc ngắn, không cản việc | Dữ liệu rủi ro thấp, user mới học policy |
| **SOFT_WARNING** | Cảnh báo có tùy chọn hợp lệ | Nêu rủi ro, đề xuất sửa và có thể tiếp tục nếu policy cho | Chia sẻ được phép nhưng có yếu tố cần chú ý |
| **WARN_WITH_JUSTIFICATION** | Cần lý do nghiệp vụ | Lý do được kiểm soát và validate | Trường hợp low/medium risk có policy cho ngoại lệ |
| **REQUIRE_APPROVAL** | Chưa gửi trước khi được duyệt | Đưa workflow, trạng thái, người chịu trách nhiệm | Raw export hoặc recipient mới cần quyết định |
| **AUTO_REMEDIATE** | Chuyển sang biến thể an toàn | Tạo báo cáo đã bỏ field, gợi ý trusted recipient | Có cách sửa rõ, ít gây gián đoạn |
| **BLOCK** | Không cho thực hiện | Lý do và đường xử lý hợp lệ | Sai quyền, SECRET, kênh bị cấm, rủi ro không chấp nhận |
| **QUARANTINE_REVIEW** | Không gửi khi thiếu bằng chứng | Tạm giữ trong vùng bảo vệ, cho biết phải làm gì | File không phân tích được hoặc policy thiếu dữ kiện |
| **EMERGENCY_WORKFLOW** | Quy trình ngoại lệ có thẩm quyền | Scope, expiry, audit, approval/hậu kiểm | Tình huống đã có quy trình cấp đặc quyền |

Không có thứ tự tuyến tính áp dụng cho mọi trường hợp. **Auto-remediate** chỉ tốt khi chắc chắn không phá nội dung cần gửi; có khi bắt buộc chọn **BLOCK** và yêu cầu người dùng tự chuẩn bị bản an toàn.

### 5.1. Justification không phải approval

Một nhân viên nhập:

> “Gửi cho đối tác để xử lý khách hàng”.

Đây chỉ là **lời giải thích của người yêu cầu**, chưa chứng minh:

- Đối tác đã được duyệt.
- Có mục đích hợp lệ và hợp đồng tương ứng.
- Các trường trong file cần thiết.
- Actor có quyền chia sẻ.
- Retention và downstream recipients đã được xác minh.

Nếu policy không cho tự override, nhập lý do **không thể mở block**. Nếu được phép override trong scope thấp, vẫn phải giữ quyền, giới hạn, audit và đánh giá sau.

### 5.2. Confirm không phải consent hợp lệ mặc định

Bấm **Tôi đã hiểu** là tương tác UX. Nó không tự tạo căn cứ pháp lý, không đại diện cho sự đồng ý của chủ thể dữ liệu, và không thay thế authorization.

## 6. Thiết kế một lời nhắc có ích

Một thông điệp tốt thường có sáu phần:

1. **Tiêu đề theo hành động:** “Đang gửi dữ liệu ngoài tổ chức”.
2. **Lý do ngắn gọn:** “Tệp này chứa dữ liệu liên hệ”.
3. **Phạm vi cụ thể:** “Người nhận chưa có quyền nhận nhóm trường này”.
4. **Hậu quả thực tế:** “Có thể tạo bản sao ngoài hệ thống”.
5. **Hành động an toàn ưu tiên:** “Tạo bản đã loại dữ liệu liên hệ”.
6. **Đường tiếp tục:** “Đổi người nhận / Hủy / Yêu cầu phê duyệt”.

Tránh:

- Hiển thị nguyên nội dung PII bị phát hiện.
- Đọc tên người bị nghi ngờ “vi phạm” trên màn hình chia sẻ.
- Đưa mã policy nội bộ mà người dùng không hiểu.
- Dùng modal ngăn tất cả thao tác khi có cách hướng dẫn nhẹ hơn.
- Đưa quá nhiều lựa chọn không có hành động mặc định rõ.
- Để một nút “Override anyway” không có điều kiện.

### 6.1. Chỉ cho biết mức cần biết

Nếu detector phát hiện **PERSONAL_CONTACT_EMAIL** trong file, thông điệp có thể nói “có địa chỉ liên hệ” mà không hiện **linh.nguyen@example.test**. Nếu recipient là vendor chưa được duyệt, có thể nêu “đích ngoài tổ chức” thay vì hiển thị toàn bộ danh sách email người nhận trên một màn hình ghi hình chung.

### 6.2. Giải thích theo nhiệm vụ, không theo thuật toán

Người dùng thường cần biết:

> “Bạn có thể gửi **báo cáo số lượng** thay cho danh sách khách hàng. Bản thay thế giữ lại tháng và số cuộc hẹn, không chứa email.”

Họ không nhất thiết cần biết classifier dùng regex, fingerprint hay threshold nào. Những thông tin chuyên môn có thể nằm trong tài liệu admin, không cần đưa toàn bộ vào cảnh báo.

### 6.3. Ngôn ngữ trung tính, không quy kết

Nên: “Tệp có trường nhạy cảm và bên nhận chưa được phê duyệt”.

Tránh: “Bạn đang cố tình đánh cắp dữ liệu”.

Cùng một action có thể là **vô tình chọn sai file**, **đổi quy trình nghiệp vụ**, hoặc **cố ý vượt chính sách**. Coaching cần hỗ trợ người dùng, còn điều tra hành vi phải theo quy trình và bằng chứng.

## 7. Mẫu nội dung coaching cho các tình huống

### 7.1. Email bên ngoài có file khách hàng

> **Kiểm tra tệp trước khi gửi.** Tệp đính kèm chứa dữ liệu liên hệ khách hàng. Bên nhận ngoài tổ chức chưa được phê duyệt cho nhóm dữ liệu này. Bạn có thể **Tạo báo cáo không có email**, **Thay người nhận** hoặc **Yêu cầu phê duyệt**. Bản thô chưa được gửi.

**Chính sách:** BLOCK raw, đề xuất safer alternative; không có nút send anyway.

### 7.2. Chia sẻ public link

> **Liên kết công khai có thể được chuyển tiếp.** Tài liệu này được phân loại INTERNAL. Hãy chọn **người nhận cụ thể** trong workspace được quản lý thay vì bật liên kết công khai.

**Chính sách:** chuyển từ public link sang recipient-scoped sharing khi policy cho phép.

### 7.3. In ticket tại máy chung

> **Bản in có thể bị người khác lấy ở khay.** Ticket này chứa thông tin khách hàng. Hãy dùng **Bản in tóm tắt** và **máy in secure release** đã được duyệt.

**Chính sách:** chỉ cho print-safe projection tại printer được xác minh; không xem ẩn nút Print là DLP đủ.

### 7.4. Prompt AI bên ngoài

> **Nội dung bạn sắp gửi chứa dữ liệu khách hàng.** Công cụ AI này chưa được duyệt cho dữ liệu ấy. Hãy **loại định danh**, dùng **công cụ được tổ chức phê duyệt** hoặc **hủy**. Nội dung hiện tại chưa được gửi.

**Chính sách:** BLOCK trước network boundary; không dùng coaching như lời cam kết rằng model sẽ tự bảo mật.

### 7.5. Copy tệp ra USB không quản lý

> **Thiết bị lưu trữ này chưa được phê duyệt.** Tài liệu có dữ liệu CONFIDENTIAL. Sử dụng kho trao đổi nội bộ được quản lý hoặc gửi yêu cầu ngoại lệ nếu nghiệp vụ bắt buộc.

**Chính sách:** BLOCK nếu không có thẩm quyền; quản lý các luồng thay thế như cloud upload và file export.

### 7.6. Phân tích cần số liệu tổng hợp

> **Bạn không cần danh sách email để hoàn thành báo cáo này.** Hãy chọn **Thống kê theo tháng** để dùng dữ liệu tổng hợp đã được phê duyệt.

**Chính sách:** giúp người dùng chọn data product tối thiểu; có thể là mặc định ngay từ đầu, không cần popup.

### 7.7. Detector không chắc

> **Chưa thể xác minh nội dung tệp.** Tài liệu chứa các trang scan chưa được kiểm tra. Không thể chia sẻ ngoài workspace lúc này. Hãy chuyển tệp qua quy trình kiểm tra tài liệu hoặc dùng bản tóm tắt đã duyệt.

**Chính sách:** QUARANTINE/REVIEW, không coi thiếu kết quả scan là an toàn.

## 8. Safer alternatives: kỹ thuật coaching hiệu quả nhất

Người dùng thường đang muốn hoàn thành nhiệm vụ chính đáng. Một lời nhắc chỉ nói “không” dễ khiến họ thử đường khác. **Safer alternative** đưa ra một đường vẫn đạt mục tiêu nhưng giảm dữ liệu.

| Người dùng muốn | Nguy cơ ở cách ban đầu | Thay thế an toàn hơn |
|---|---|---|
| Gửi báo cáo lỗi cho vendor | CSV có email và ghi chú | Export mã lỗi/phiên bản/request ref an toàn |
| Nhờ AI giải thích stack trace | Prompt chứa token và contact | Sanitized stack trace và approved AI endpoint |
| In phiếu lịch | In cả hồ sơ khách hàng | Print view chỉ có mã lịch, thời gian, trạng thái |
| Chia sẻ tài liệu với team | Public link không hạn chế | Người nhận đã xác minh, link scoped/expiring |
| Gửi file cho đồng nghiệp | File có data của tenant khác | Projection theo tenant/workflow |
| Điều tra case | Full DB export | Case-scoped query hoặc report đã được duyệt |
| Demo sản phẩm | Dùng dump production | Synthetic dataset |
| Gửi file backup | Chia sẻ khóa/ciphertext ngoài scope | DR workflow có quyền và key management |
| Đo chất lượng dịch vụ | Log raw request có email | Structured metrics theo route/error code |
| Cung cấp tài liệu ký | Upload PDF chứa metadata bí mật | True redaction và output verification |

### 8.1. Tạo phương án thay thế ngay trong hệ thống

Nếu người dùng có thể chọn **Tạo bản dành cho vendor**, ứng dụng nên:

1. Kiểm tra actor, tenant, record scope và purpose.
2. Chọn dữ liệu tối thiểu bằng field allowlist.
3. Redact free text/attachments khi thuộc phạm vi.
4. Xác minh recipient và data schedule.
5. Kiểm tra output thực tế.
6. Tạo file hoặc response với classification và retention phù hợp.
7. Gửi qua kênh đã được phê duyệt.
8. Ghi metadata về quyết định mà không lưu raw payload vào audit.

Không chỉ yêu cầu người dùng “hãy tự xóa cột email trong Excel”. Người dùng có thể quên cột, hidden sheet hoặc metadata. Nếu thao tác lặp lại thường xuyên, **tự động hóa bản an toàn** đáng tin hơn nhắc nhớ bằng văn bản.

## 9. Coaching theo rủi ro: tránh cảnh báo quá nhiều

**Alert fatigue** xuất hiện khi hệ thống phát quá nhiều cảnh báo chung, sai hoặc lặp lại. Người dùng có thể hình thành thói quen bấm qua mà không đọc.

Các yếu tố cần xét:

- Số cảnh báo trong một workflow.
- Tỷ lệ false positives/ambiguous classifications.
- Mức nghiêm trọng thực của hành động.
- Có phương án sửa tự động hay không.
- Có phải việc thường gặp và đã có approval trong scope?
- Người dùng có đang hoàn thành nhiệm vụ khẩn cấp?
- Cảnh báo có nêu thông tin mới hay chỉ lặp lại?
- Có thay đổi dữ liệu, recipient hoặc policy giữa hai lần nhắc không?

### 9.1. Không dùng suppression để làm yếu policy

Có thể giới hạn **thông điệp mang tính giáo dục**, nhưng không được tự động bỏ qua block hoặc approval chỉ vì người dùng đã xem một cảnh báo trước đó.

Ví dụ:

~~~text
SUPPRESS_DUPLICATE_EXPLANATION:
    same_actor + same_job + same_policy_version + same_decision
    AND no_change_in_recipient_or_data_scope

NEVER_SUPPRESS_ENFORCEMENT:
    blocking rule, permission check, recipient validation,
    high-risk data rule, expiry/revocation check
~~~

Một thay đổi nhỏ như thêm người nhận ngoài tổ chức phải khiến policy **đánh giá lại**, không dùng kết quả “đã xác nhận” cũ.

### 9.2. Ưu tiên biến việc an toàn thành mặc định

Nếu 95% báo cáo chỉ cần aggregate, thiết kế nút mặc định **Xuất thống kê** thay vì nút **Xuất mọi bản ghi** rồi hiện cảnh báo mỗi lần. Coaching hỗ trợ nhưng không thay thế cải tiến kiến trúc và UX.

## 10. Chính sách theo kênh: không giả định tất cả tích hợp giống nhau

Các điểm thực thi có khác biệt:

| Lớp | Có thể thực hiện | Giới hạn phải xác minh |
|---|---|---|
| Application backend | Kiểm tra quyền, giảm field trước export | Không kiểm soát file đã tải và mở trong app khác |
| Email gateway | Kiểm tra người nhận, attachment và policy | Phụ thuộc routing, mã hóa và content inspection |
| Managed endpoint agent | Giám sát clipboard/USB/print/upload được hỗ trợ | Không bao phủ mọi OS/app/BYOD/offline |
| Cloud/SaaS DLP | Chính sách theo file/link/label/recipient | Khả năng can thiệp phụ thuộc SaaS API và tenant |
| Browser extension/enterprise browser | Một số hành động web trong phạm vi | Có thể bỏ sót ứng dụng native hoặc trình duyệt khác |
| Print server/DLP | Quản lý job, printer và secure release | Không ngăn mọi screenshot/camera |
| AI gateway | Kiểm tra prompt/attachment trước model endpoint | Không tự kiểm soát mọi công cụ AI bên ngoài |
| CASB/SSE controls | Một số luồng cloud/remote theo mô hình sản phẩm | Không giả định 100% inspection với mọi giao thức |
| Audit/analytics | Đo policy và cải tiến | Không nên dùng làm kho bản sao nội dung |

**Phải kiểm thử từng đường dữ liệu thực tế**. Không thể nói “bật user coaching là đã chặn mọi thao tác chia sẻ”, nhất là với thiết bị không quản lý hoặc kênh ngoài tổ chức.

### 10.1. Coaching sau khi gửi là quá muộn để ngăn

Nếu prompt đã đến model provider rồi popup mới xuất hiện, đó là thông báo **sau khi dữ liệu đã rời hệ thống**, không phải pre-send prevention. Tương tự, scan hậu kiểm trên cloud bucket không đảm bảo file chưa từng được bên khác tải.

Một chính sách có thể dùng hậu kiểm để phát hiện và khắc phục, nhưng phải mô tả đúng khả năng, không báo “blocked before transfer” nếu không có bằng chứng.

## 11. Mô hình quyết định: User action → DLP policy → coaching

~~~mermaid
flowchart TD
    A["User chuẩn bị Send/Share/Export/Print"] --> B["Kiểm tra identity + role + record scope"]
    B --> C["Classification + data categories + purpose"]
    C --> D["Recipient / destination / device posture"]
    D --> E["Evaluate policy + detector confidence"]
    E --> F{"Decision"}
    F -- "ALLOW" --> G["Thực thi trong scope + audit metadata"]
    F -- "WARN" --> H["Coaching: lý do + lựa chọn an toàn"]
    F -- "APPROVAL" --> I["Giữ giao dịch, tạo request có scope"]
    F -- "BLOCK" --> J["Không truyền; hướng dẫn cách sửa"]
    F -- "UNKNOWN" --> K["Quarantine/review"]
    H --> L{"Người dùng chọn?"}
    L -- "Sửa/đổi data hoặc recipient" --> M["Tạo payload mới + đánh giá lại"]
    M --> B
    L -- "Hủy" --> N["Không truyền + dọn bản tạm"]
    L -- "Tiếp tục nếu policy cho" --> O["Xác minh quyền/expiry và audit"]
    O --> G
    I --> P["Approval có thẩm quyền"]
    P --> Q{"Hợp lệ và còn hiệu lực?"}
    Q -- "Không" --> J
    Q -- "Có" --> M
~~~

**Điểm bảo mật:** Một cảnh báo không được thay thế policy enforcement. Mọi thay đổi về file, trường, người nhận hoặc thiết bị phải được **đánh giá lại**; không được tái sử dụng kết quả cũ để gửi payload mới.

## 12. Thiết kế một policy catalog cho user coaching

Policy cần đủ rõ để người dùng hiểu, đủ chặt để hệ thống không cho vượt quyền, và đủ version để kiểm tra khi có thay đổi.

Ví dụ metadata:

| Trường | Ý nghĩa |
|---|---|
| **policy_id/version** | Quy định và phiên bản được áp |
| **owner** | Người chịu trách nhiệm |
| **asset/category/label** | Dữ liệu nào thuộc phạm vi |
| **purpose** | Mục đích xử lý đã duyệt |
| **operation/channel** | Send, share, print, export, prompt |
| **actor_scope** | Role, tenant, assignment |
| **recipient_condition** | Bên nhận và hợp đồng/allowlist |
| **destination_condition** | Device, cloud tenant, printer, AI endpoint |
| **enforcement** | DENY/WARN/APPROVAL/ALLOW |
| **message_template** | Giải thích không chứa payload |
| **safe_actions** | Sửa/giảm dữ liệu/đổi kênh |
| **override_policy** | Có được tự tiếp tục không |
| **justification_requirements** | Nếu cần, điều kiện và thời hạn |
| **exception_expiry** | Giới hạn tạm |
| **audit_policy** | Metadata được phép lưu |
| **retention_policy** | Vòng đời event, temp copies |
| **test_cases** | Những tình huống phải kiểm chứng |

### 12.1. Default khi không rõ

- Unknown data label không tự thành PUBLIC.
- Unknown recipient không tự là người nhận hợp lệ.
- Unknown purpose không được dùng làm lý do chia sẻ.
- File không scan được không tự được coi sạch.
- Policy service timeout không được tự fail-open đối với dữ liệu nhạy cảm.
- Một approval cũ không tự có hiệu lực với payload/recipient mới.
- Không có workflow override thì người dùng không được tự vượt block.

## 13. YAML minh họa: DLP coaching theo hành động

YAML dưới đây là **schema giáo dục**, không phải cấu hình mặc định của một DLP vendor hay Spring Security.

~~~yaml
policy_id: BOOKING_DLP_USER_COACHING_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
owner: booking-data-protection-team
policy_version: 1
state: APPROVED_EXAMPLE

registries:
  classification_ref: BOOKING_DATA_LABELS_V3
  purpose_ref: BOOKING_PURPOSES_V2
  role_assignment_ref: BOOKING_ACCESS_V4
  recipient_approval_ref: APPROVED_RECIPIENTS_V2
  managed_endpoint_ref: ENDPOINT_POSTURE_V2
  vendor_agreements_ref: DATA_SHARING_SCHEDULES_V2

defaults:
  unknown_role: DENY
  unknown_tenant_or_record_scope: DENY
  unknown_purpose: DENY
  unknown_recipient: DENY_OR_REVIEW
  unknown_classification: RESTRICT_AND_REVIEW
  cannot_inspect_content: QUARANTINE_AND_REVIEW
  policy_service_unavailable_for_sensitive_data: DENY_OR_REVIEW
  no_implicit_user_override: true
  no_raw_match_in_messages_or_logs: true

coaching:
  EMAIL_EXTERNAL_PERSONAL_CONTACT:
    operation: SEND_EMAIL
    data_categories:
      - PERSONAL_CONTACT_EMAIL
      - FREE_TEXT_POSSIBLE_PII
    recipient_condition: NOT_APPROVED_FOR_CATEGORY
    required_purpose: SUPPORT_APPROVED_CASE
    decision: BLOCK
    message_key: EXTERNAL_RECIPIENT_NEEDS_REDUCED_REPORT
    safe_actions:
      - GENERATE_VENDOR_SAFE_REPORT
      - CHANGE_TO_APPROVED_RECIPIENT
      - CANCEL
      - REQUEST_APPROVAL
    override: NOT_ALLOWED

  SHARING_PUBLIC_LINK_INTERNAL:
    operation: CREATE_PUBLIC_LINK
    classification:
      - INTERNAL
      - CONFIDENTIAL
    decision: BLOCK
    message_key: USE_RECIPIENT_SCOPED_SHARING
    safe_actions:
      - CREATE_RESTRICTED_LINK
      - CANCEL
    override: NOT_ALLOWED

  ANALYTICS_RAW_EXPORT:
    operation: EXPORT_RAW_RECORDS
    purpose: MONTHLY_BOOKING_COUNTS
    data_category: PERSONAL_CONTACT_EMAIL
    decision: BLOCK
    message_key: USE_APPROVED_AGGREGATE
    safe_actions:
      - GENERATE_AGGREGATE_REPORT
      - CANCEL
      - REQUEST_NEW_PURPOSE_REVIEW

  PRINT_SENSITIVE_SHARED:
    operation: PRINT_PHYSICAL
    classification: CONFIDENTIAL
    destination_condition: SHARED_PRINTER
    decision: REQUIRE_SECURE_RELEASE
    message_key: PRINT_MINIMUM_DOCUMENT
    safe_actions:
      - USE_APPROVED_PRINT_TEMPLATE
      - SELECT_MANAGED_SECURE_RELEASE
      - CANCEL

  AI_UNAPPROVED_ENDPOINT:
    operation: SEND_AI_PROMPT
    data_categories:
      - PERSONAL_CONTACT_EMAIL
      - CONFIDENTIAL_FREE_TEXT
    recipient_condition: UNAPPROVED_MODEL_ENDPOINT
    decision: BLOCK
    message_key: REDACT_AND_USE_APPROVED_AI
    safe_actions:
      - REMOVE_IDENTIFIERS
      - USE_APPROVED_AI_WORKFLOW
      - CANCEL

  LOW_RISK_REVIEWABLE_SHARE:
    operation: SHARE_APPROVED_INTERNAL
    classification: INTERNAL
    recipient_condition: APPROVED_INTERNAL
    decision: WARN_WITH_JUSTIFICATION
    message_key: CONFIRM_RECIPIENT_AND_PURPOSE
    user_override:
      allowed: true
      require_purpose_ref: true
      require_reason_code: true
      permitted_reason_codes:
        - APPROVED_WORKFLOW
        - CUSTOMER_REQUEST_WITH_VERIFIED_SCOPE
      max_validity_policy_ref: INTERNAL_SHARE_OVERRIDE_TTL_V2
      recheck_before_send: true

audit:
  store_payload: false
  store_raw_sensitive_match: false
  store_safe_actor_ref: true
  store_policy_version: true
  store_operation_and_recipient_category: true
  store_decision_and_safe_action: true
  retention_policy_ref: DLP_COACHING_AUDIT_V2

governance:
  warning_templates_reviewed_for_privacy: true
  support_accessible_localized_content: true
  feedback_owner: dlp-policy-owner
  false_positive_review_required: true
  new_recipient_or_channel_requires_review: true
  new_field_or_label_requires_review: true
  new_ai_endpoint_requires_review: true
  disable_policy_without_approval: false
~~~

**APPROVED_EXAMPLE** chỉ là nhãn ví dụ. Một rule trong YAML không chứng minh email gateway hoặc endpoint agent đã thực thi đúng; phải đo payload tại **điểm gửi thật**. Các giá trị như **REQUIRE_SECURE_RELEASE** cần được ánh xạ thành hành vi cụ thể ở print infrastructure, không chỉ cảnh báo bằng chữ.

### 13.1. Tránh policy mơ hồ

Không nên có rule “Nếu dữ liệu nhạy cảm thì show popup và cho người dùng chọn tiếp tục”. Cần nói rõ **nhãn nào, thao tác nào, người nhận nào, điều kiện role/purpose nào**, và khi nào **không có override**.

### 13.2. Phân biệt policy version và message version

Policy version thể hiện quyết định/điều kiện. Message template version thể hiện câu chữ, localization và accessibility. Cả hai cần được version và test; thay message không được vô tình thay quyền.

## 14. Pseudocode: quyết định coaching với enforcement độc lập

~~~text
prepareDataTransfer(actor, assetRef, purposeId, recipientRef, operation):
    identity = authenticate(actor)
    asset = dataCatalog.getVerifiedAsset(assetRef)
    purpose = purposeRegistry.resolveTrusted(identity, purposeId)
    recipient = recipientRegistry.resolveVerified(recipientRef)

    if identity is missing or asset is missing or purpose is missing:
        return blocked("UNVERIFIED_CONTEXT")

    if not authorization.canAccess(
        identity, asset, purpose, operation
    ):
        return blocked("OUT_OF_SCOPE")

    classification = classificationService.getEffective(asset)
    if classification is unknown:
        return review("UNKNOWN_DATA_CLASSIFICATION")

    result = dlpPolicyEngine.evaluate(
        identity = identity,
        assetMetadata = asset,
        categories = classification.categories,
        purpose = purpose,
        recipient = recipient,
        operation = operation,
        devicePosture = trustedEndpointPosture(identity)
    )

    auditMetadataOnly(
        identity.safeRef, asset.safeRef,
        operation, purpose.id, result.policyVersion,
        result.decision, result.safeReasonCode
    )

    if result.decision == BLOCK:
        return coachingMessageWithoutRawData(
            result.messageKey, result.safeActions
        )

    if result.decision == REQUIRE_APPROVAL:
        return createScopedApprovalRequest(result, identity, asset)

    if result.decision == WARN_WITH_JUSTIFICATION:
        return createShortLivedDecisionTicket(
            result.policyId,
            identity,
            asset.version,
            recipient.verifiedRef,
            operation,
            result.permittedReasonCodes
        )

    if result.decision == ALLOW:
        return executeWithFinalAuthorizationAndDlpRecheck(
            identity, asset, purpose, recipient, operation
        )

    return blocked("UNSUPPORTED_POLICY_DECISION")
~~~

Pseudocode **không phải triển khai production**. Nó thể hiện một nguyên tắc quan trọng: **coaching là UI phản hồi từ policy**, còn lệnh gửi/xuất dữ liệu phải được xác minh trong service hoặc DLP enforcement point.

### 14.1. Lý do không thể tin quyết định trong browser

Một client có thể sửa request hoặc replay token. Nếu backend tin trường **userClickedContinue=true**, người dùng có thể tránh bước kiểm tra.

Thay vào đó:

- Server tự xác minh identity.
- Ticket tiếp tục phải gắn với actor, asset/source version, operation, recipient và policy.
- Ticket có expiry ngắn, single-use nếu phù hợp.
- Khi hoàn tất, server đánh giá lại quyền, dữ liệu và người nhận.
- Không dùng ticket cho tenant/file/recipient khác.
- Không log raw document trong ticket.

### 14.2. TOCTOU và dữ liệu thay đổi giữa cảnh báo và gửi

Nếu người dùng được cảnh báo cho file phiên bản A nhưng sau đó thay bằng file B chứa secret, bước **Continue** không được dùng kết quả cũ. Re-evaluate dựa trên **file fingerprint, version/ETag, destination và current policy** là cần thiết; fingerprint chỉ là tín hiệu ràng buộc nội dung, không tự cấp quyền.

## 15. Kiến trúc tách policy decision, coaching và thực thi

Một thiết kế chia trách nhiệm:

~~~mermaid
flowchart TD
    A["Actor chuẩn bị hành động"] --> B["Application / Endpoint PEP"]
    B --> C["Trusted identity + role/tenant/purpose"]
    B --> D["Data label / content categories"]
    B --> E["Recipient/destination registry"]
    C --> F["DLP Policy Decision"]
    D --> F
    E --> F
    F --> G{"Decision"}
    G -- "ALLOW" --> H["Final check + execute"]
    G -- "WARN / remediation" --> I["Coaching UI: safe choices"]
    G -- "APPROVAL" --> J["Approval system"]
    G -- "BLOCK / UNKNOWN" --> K["No transfer + safe guidance"]
    I --> L{"User action"}
    L -- "Fix data/recipient" --> M["Create new scoped request"]
    M --> F
    L -- "Cancel" --> N["Cancel + cleanup"]
    L -- "Override if authorized" --> O["Scoped ticket + revalidation"]
    O --> H
    J --> P{"Approved for exact scope?"}
    P -- "Yes" --> M
    P -- "No" --> K
    H --> Q["Approved destination"]
    F --> R["Audit metadata / feedback"]
    I --> R
~~~

Trong kiến trúc này:

- **PDP:** đánh giá chính sách.
- **PEP:** thực thi chặn/cho phép tại đường dữ liệu.
- **Coaching UI:** giải thích và hỗ trợ lựa chọn.
- **Approval service:** quyết định ngoại lệ theo thẩm quyền.
- **Audit/feedback:** ghi metadata cần thiết để rà soát.
- **Data owner/purpose registry:** cung cấp phạm vi nghiệp vụ.

**Đừng nhầm giao diện xuất hiện popup với việc đã đặt PEP đúng vị trí.**

## 16. Spring Boot: API trả quyết định coaching, không trao quyền tự do gửi

Một ứng dụng có thể dùng Spring Security để kiểm tra authority, rồi gọi dịch vụ policy xác minh **purpose, asset, tenant, recipient và classification** trước khi gửi file. **Quyết định trong UI không thay thế việc kiểm tra tại endpoint thực thi**.

### 16.1. Mô hình request/response

Request khái niệm:

~~~json
{
  "assetRef": "booking/report-demo-202",
  "operation": "SHARE_EXTERNAL",
  "purposeRef": "VENDOR_SUPPORT_DIAGNOSTICS",
  "recipientRef": "recipient-demo-14",
  "requestedOutputRef": "raw-booking-report"
}
~~~

Response an toàn:

~~~json
{
  "decisionRef": "dlp-decision-demo-203",
  "action": "BLOCK",
  "messageKey": "USE_VENDOR_SAFE_REPORT",
  "dataCategoryLabels": [
    "PERSONAL_CONTACT_EMAIL"
  ],
  "safeActions": [
    "GENERATE_REDUCED_REPORT",
    "CHANGE_RECIPIENT",
    "REQUEST_APPROVAL",
    "CANCEL"
  ],
  "policyVersion": 4
}
~~~

Response **không chứa email khách hàng, đoạn văn bản trùng match, full file hoặc secret**. Các identifier có thể là metadata có khả năng liên kết và phải được bảo vệ phù hợp.

### 16.2. Java: service điều phối quyết định có điều kiện

Ví dụ sau mang tính kiến trúc, dùng những interface giả định để chỉ trách nhiệm. Nó **không phải chương trình có thể chạy độc lập**.

~~~java
@Service
public class DlpCoachingService {

    private final TrustedAssetCatalog assetCatalog;
    private final TrustedPurposeRegistry purposeRegistry;
    private final RecipientRegistry recipientRegistry;
    private final DlpPolicyEngine policyEngine;
    private final DlpDecisionAudit decisionAudit;

    public DlpCoachingService(
            TrustedAssetCatalog assetCatalog,
            TrustedPurposeRegistry purposeRegistry,
            RecipientRegistry recipientRegistry,
            DlpPolicyEngine policyEngine,
            DlpDecisionAudit decisionAudit) {
        this.assetCatalog = assetCatalog;
        this.purposeRegistry = purposeRegistry;
        this.recipientRegistry = recipientRegistry;
        this.policyEngine = policyEngine;
        this.decisionAudit = decisionAudit;
    }

    @PreAuthorize("hasAuthority('report:sharing:request')")
    public CoachingResult evaluate(
            Authentication principal,
            ShareRequest request) {

        // Không lấy tenant/role/classification từ request làm nguồn tin.
        TrustedActor actor = TrustedActor.fromAuthentication(principal);

        VerifiedAsset asset = assetCatalog.requireAuthorizedMetadata(
                actor,
                request.assetRef(),
                request.operation()
        );

        VerifiedPurpose purpose = purposeRegistry.requireWorkflowPurpose(
                actor,
                request.purposeRef(),
                asset
        );

        VerifiedRecipient recipient = recipientRegistry.requireVerified(
                request.recipientRef()
        );

        DlpDecision decision = policyEngine.evaluate(
                actor,
                asset,
                purpose,
                recipient,
                request.operation()
        );

        decisionAudit.recordMetadataOnly(
                actor.safeRef(),
                asset.safeRef(),
                decision.policyId(),
                decision.version(),
                decision.action(),
                decision.reasonCode()
        );

        // Chỉ trả message key và action đã allowlist.
        return CoachingResult.fromApprovedTemplate(decision);
    }
}
~~~

**Chưa đủ để cho phép gửi.** Một endpoint thực thi như **completeShare** phải kiểm tra lại:

- Actor và role đang có hiệu lực.
- Source version/fingerprint của file.
- Tenant, record và field scope.
- Purpose và recipient hiện tại.
- Decision/approval ticket đúng operation, còn hạn, chưa dùng.
- Classification và policy mới nhất.
- Kết quả output validation và destination thực tế.

### 16.3. Phản ví dụ: tin cờ của client

~~~java
// KHÔNG NÊN: client có thể gửi approved=true mà không được duyệt.
public void sendReport(ShareRequest request) {
    if (request.approved()) {
        vendorClient.upload(repository.getFullReport(request.assetRef()));
    }
}
~~~

Đây là lỗi authorization. Một lời nhắc và checkbox không biến client thành policy authority. Cần **server-side decision** tại đường dữ liệu thực, tránh gửi raw report trước khi xác minh.

## 17. UX state machine: sửa dữ liệu thì phải đánh giá lại

Một luồng coaching có thể gồm:

~~~text
IDLE
  -> PREPARING
  -> EVALUATING
  -> ALLOWED
  -> BLOCKED
  -> WARNING_SHOWN
  -> WAITING_APPROVAL
  -> USER_EDITING
  -> USER_CANCELED
  -> REVALIDATING
  -> EXECUTING
  -> COMPLETED / FAILED / PARTIAL / UNKNOWN
~~~

### 17.1. Không dùng một trạng thái “Success” cho mọi việc

| Trạng thái | Ý nghĩa |
|---|---|
| **WARNING_SHOWN** | Người dùng đã được hiển thị thông điệp |
| **USER_ACKNOWLEDGED** | Người dùng tương tác xác nhận |
| **USER_CHOSE_SAFE_ACTION** | Người dùng chọn hành động an toàn |
| **SAFE_OUTPUT_VERIFIED** | Output đã được kiểm chứng theo policy |
| **APPROVAL_PENDING** | Đã gửi yêu cầu, chưa được phép thực thi |
| **APPROVAL_GRANTED** | Có phê duyệt cho scope được nêu |
| **TRANSFER_SUBMITTED** | Đã gửi yêu cầu tới gateway hoặc recipient |
| **TRANSFER_COMPLETED** | Có bằng chứng hoàn thành trong phạm vi khả năng |
| **TRANSFER_BLOCKED** | Thao tác bị chặn tại enforcement point |
| **TRANSFER_UNKNOWN** | Không rõ đích đã nhận hay chưa |
| **USER_CANCELED** | Người dùng hủy, cần dọn dữ liệu tạm khi có |

**Acknowledged** không có nghĩa **authorized**; **authorized** không có nghĩa **delivered**; **blocked** không đảm bảo bản sao cũ đã được xóa.

### 17.2. Retry và tính idempotent

Một user có thể bấm **Gửi** hai lần khi màn hình chậm, hoặc client retry sau lỗi mạng. Cần:

- Idempotency key cho tác vụ phù hợp.
- Kiểm tra payload/source version ở mỗi lần retry.
- Không tạo hai export/send nếu chỉ một lần được phép.
- Không tái dùng override sau khi thay recipient.
- Tránh để background worker thực thi khi approval đã bị thu hồi.
- Log đúng trạng thái **PARTIAL/UNKNOWN** nếu không biết vendor đã nhận dữ liệu chưa.

### 17.3. Cancel cần có ý nghĩa thật

Nút **Hủy** phải thực sự ngăn send job nếu chưa vượt ranh giới. Nếu job đã được submit hoặc dữ liệu đã gửi trước cảnh báo, UI phải mô tả trung thực và có workflow containment khác, không giả vờ cancel đã thu hồi dữ liệu.

## 18. Justification và ngoại lệ: quản trị đúng phạm vi

Một chính sách có thể cho **WARN_WITH_JUSTIFICATION** đối với một số chia sẻ nội bộ rủi ro thấp. Nhưng cần tiêu chí định nghĩa rõ.

### 18.1. Thu thập lý do tối thiểu

Nên dùng **reason codes** có nghĩa vụ công việc, ví dụ:

- **APPROVED_WORKFLOW** — Luồng đã được duyệt và tài liệu đúng scope.
- **VERIFIED_CUSTOMER_REQUEST** — Yêu cầu từ chủ thể được xác minh.
- **APPROVED_CASE_HANDOFF** — Chuyển giao case trong phạm vi được duyệt.

Trường free text nếu cần bổ sung phải có hướng dẫn **không nhập email/PII, secret hoặc full document**. Hệ thống không được tự coi người chọn reason code là có thẩm quyền.

### 18.2. Nội dung một approval ticket

~~~json
{
  "requestRef": "approval-demo-304",
  "actorRef": "support-demo-12",
  "assetRef": "ticket-export-demo-9",
  "assetVersion": 7,
  "purposeRef": "APPROVED_CASE_HANDOFF",
  "operation": "SHARE_EXTERNAL",
  "recipientRef": "vendor-recipient-demo-1",
  "requestedFieldScopeRef": "case-diagnostics-safe-fields",
  "policyRef": "DLP_VENDOR_SHARING_V4",
  "status": "PENDING"
}
~~~

Không cần đính kèm raw file vào approval request nếu reviewer chỉ cần **metadata và preview đã giảm dữ liệu**. Nếu bắt buộc xem nội dung nhạy cảm để phê duyệt, phải dùng kênh kiểm soát riêng.

### 18.3. Approval không tự chuyển quyền sang vendor

Ngay cả khi một quản lý phê duyệt nghiệp vụ, cần xác minh **bên nhận có thuộc thỏa thuận/phạm vi chia sẻ được phép**. Một approval nội bộ không tự tạo quyền pháp lý hoặc hợp đồng cho recipient mới.

### 18.4. Quyền đặc biệt và break-glass

Với tình huống khẩn cấp đã có quy trình, có thể dùng:

- Thẩm quyền và lý do xác định.
- Xác thực mạnh.
- Giới hạn asset, recipient, operation, time.
- Approval hoặc hậu kiểm tương xứng.
- Audit metadata và cảnh báo.
- Thu hồi tự động.
- Review sau sự kiện.

**Không tạo nút “Emergency” cho mọi user để bypass tất cả DLP.**

## 19. Nội dung do người dùng sửa sau coaching

Khi người dùng thấy cảnh báo có dữ liệu liên hệ, họ có thể:

1. Xóa cột email khỏi CSV.
2. Chọn một báo cáo khác.
3. Đổi recipient.
4. Chuyển từ external email sang workspace nội bộ.
5. Chọn một công cụ AI được duyệt.
6. Đổi tên file nhưng không sửa nội dung.
7. Nén/mã hóa file rồi gửi.

### 19.1. Phải tái đánh giá nội dung thật

Nếu một user đổi tên **customers.csv** thành **notes.txt**, tên file không thể chứng minh nội dung đã an toàn. Tương tự, một ZIP có mật khẩu có thể không quét được, không được coi là không chứa PII.

Khi có sửa đổi hợp lệ, hệ thống:

- Tạo một request mới hoặc làm mới quyết định.
- Xác minh classification/content theo cơ chế được hỗ trợ.
- Kiểm tra recipient/operation/purpose mới.
- Chỉ cho send sau khi tất cả điều kiện thực thi đã pass.
- Không dựa vào “user said removed PII” làm bằng chứng.

### 19.2. Không phá nội dung nghiệp vụ khi auto-redact

Nếu notification worker gửi email xác nhận đặt lịch, tự redaction địa chỉ người nhận sẽ làm hỏng nghiệp vụ. **Data minimization theo sink** nghĩa là giữ email tại luồng gửi được phê duyệt, nhưng bỏ email khỏi log, BI và vendor diagnostics không cần.

Nếu redaction có nguy cơ xóa nhầm dữ liệu kỹ thuật, hiển thị preview an toàn và cho user xác nhận bản mới; nhưng không được trả raw PII tới actor không có quyền preview.

## 20. False positives: cách phản hồi không làm giảm bảo mật

DLP có thể nhận nhầm:

- Một chuỗi mã test giống số định danh.
- File tài liệu công khai có pattern tương tự dữ liệu cá nhân.
- Danh sách synthetic emails.
- Một nội dung đã được masking nhưng detector không phân biệt.
- Trường dữ liệu có label cũ sau khi thay đổi purpose.

Một chương trình coaching tốt cần **nút phản hồi có cấu trúc**:

> “Tôi cho rằng cảnh báo không phù hợp với tệp này.”

Không nên dùng feedback ấy như một override. Nó tạo một ticket review có:

- Policy ID/version.
- Loại detector và phạm vi, không raw match mặc định.
- Asset reference.
- Lý do do người dùng chọn.
- Thẩm quyền review.
- Trạng thái và kết luận.
- Hạn xử lý theo nghiệp vụ.

### 20.1. False positive xử lý thế nào?

- **Reviewer** xem nhãn/điều kiện được phép trên kênh hạn chế.
- Nếu detector sai, cải tiến rule/test corpus.
- Nếu dữ liệu đã được phép chia sẻ, cập nhật classification/recipient/policy theo thẩm quyền.
- Không đưa email hoặc token thật vào ví dụ training công khai.
- Không tắt toàn bộ DLP để giải quyết một trường hợp đơn lẻ.
- Nếu cần ngoại lệ, scope nhỏ, có expiry và kiểm tra sau.

### 20.2. False negative còn nguy hiểm hơn khi risk cao

Một DLP detector không thấy email trong PDF scan không chứng minh tệp không có email. Nếu kênh bị cấm gửi tài liệu UNKNOWN, phải **block/quarantine/review** theo policy chứ không tự allow.

### 20.3. Human review có thể là một nguồn rò rỉ

Người review nội dung bị chặn có thể tiếp xúc PII/secret. Cần phân quyền, chỉ xem đoạn/cấu trúc tối thiểu, audit và retention phù hợp. **Không chuyển full document tới shared support mailbox** chỉ để đánh giá false positive.

## 21. Privacy và fairness của chương trình user coaching

Coaching thường thu thập metadata về người dùng: họ đã thử chia sẻ gì, khi nào, đến đâu và bấm lựa chọn nào. Điều này có thể tạo **hồ sơ hành vi nhân viên** nếu không quản trị.

Một chính sách giám sát cần:

1. Purpose rõ ràng: bảo vệ dữ liệu, đánh giá hiệu lực kiểm soát.
2. Thu thập tối thiểu: event category, policy, action, decision.
3. Không ghi raw document, recipient list hoặc PII không cần.
4. Phân quyền truy cập log và review.
5. Retention theo mục đích và nghĩa vụ.
6. Thông báo/quy trình liên quan tới giám sát theo bối cảnh pháp lý và tổ chức.
7. Phân biệt **coaching do sơ suất** với điều tra hành vi có nghi vấn, tránh tự động quy kết.
8. Đánh giá thiên lệch: một nhóm công việc có thể gặp cảnh báo nhiều vì đặc thù role, không phải vì họ nguy hiểm hơn.
9. Cơ chế feedback và review độc lập khi có tranh chấp.
10. Chống lạm dụng DLP metrics cho chấm điểm cá nhân ngoài purpose.

### 21.1. Không sử dụng “xếp hạng nhân viên vi phạm” vô điều kiện

Một người thuộc nhóm hỗ trợ có thể thao tác dữ liệu nhạy cảm thường xuyên hơn nhân viên phòng khác. Đếm cảnh báo thô rồi kết luận họ rủi ro cao là sai lệch. KPI nên điều chỉnh theo **độ phức tạp công việc, loại hành động và tỷ lệ cảnh báo hợp lệ**, tránh tạo động lực lách DLP.

### 21.2. Tránh tiết lộ policy nội bộ quá mức

Một cảnh báo có thể nói “bên nhận chưa được phê duyệt” mà không cung cấp chi tiết tất cả detector, threshold và quy tắc phân tích có thể bị người tấn công khai thác. Người dùng cần **hành động đúng**, không nhất thiết cần toàn bộ cấu hình an ninh.

## 22. Accessibility, đa ngôn ngữ và trải nghiệm trên thiết bị khác nhau

Một cảnh báo chỉ dễ đọc với người thiết kế không đủ để hỗ trợ toàn bộ nhân viên.

### 22.1. Khả năng tiếp cận

- Tiêu đề rõ, nội dung ngắn, hành động ưu tiên dễ nhận.
- Không dùng màu đơn thuần để phân biệt DENY/ALLOW.
- Cảnh báo có label hỗ trợ screen reader.
- Keyboard navigation, focus management và thứ tự tab phù hợp.
- Không tự động đóng trước khi user đọc được.
- Có nội dung tương đương cho người dùng trên mobile hoặc VDI.
- Tránh modal lồng nhau; không để người dùng bị kẹt trong focus trap lỗi.
- Nút có ý nghĩa như **Tạo bản an toàn**, **Yêu cầu phê duyệt**, **Hủy**.
- Không để người dùng phải nhớ mã policy kỹ thuật để thao tác.

### 22.2. Dịch thông điệp theo ngữ cảnh

Thông điệp tiếng Việt nên dùng từ dễ hiểu:

- “**Bên nhận ngoài tổ chức**” thay cho “external recipient” nếu nhóm người dùng không quen thuật ngữ.
- “**Dữ liệu liên hệ**” thay cho “PII category match”.
- “**Tệp không được gửi**” thay cho chỉ ghi “Blocked”.
- “**Tạo bản không có email**” thay cho “Apply transformation”.

Những từ như **CONFIDENTIAL, SECRET** có thể giữ theo taxonomy đã công bố, kèm diễn giải đúng.

### 22.3. Đường dẫn hỗ trợ không thu thập thừa dữ liệu

Một link “Tại sao tôi thấy cảnh báo?” có thể mở tài liệu hướng dẫn chung theo policy ID. Không cần gửi nội dung raw file hoặc toàn bộ recipient list tới nền tảng hỗ trợ chỉ để mở trang trợ giúp.

## 23. Audit event chỉ lưu điều cần để học và bảo vệ

Một event giả lập:

~~~json
{
  "eventName": "dlp_coaching_outcome",
  "eventTime": "2026-11-30T10:25:00Z",
  "actorRef": "staff-demo-12",
  "assetRef": "report-demo-401",
  "policyId": "BOOKING_DLP_USER_COACHING_V1",
  "policyVersion": 4,
  "operation": "SHARE_EXTERNAL",
  "recipientClass": "UNAPPROVED_EXTERNAL",
  "dataCategories": ["PERSONAL_CONTACT_EMAIL"],
  "decision": "BLOCK",
  "messageKey": "USE_VENDOR_SAFE_REPORT",
  "userAction": "GENERATE_REDUCED_REPORT",
  "outcome": "SAFE_OUTPUT_VERIFIED"
}
~~~

Không cần:

- Raw email khách hàng.
- Nội dung khớp regex.
- Full prompt hoặc attachment.
- Password, token, khóa.
- Bản chụp màn hình chứa thông tin nguồn.
- Raw reason text nếu người dùng đã vô tình nhập PII.

### 23.1. Mỗi loại audit có retention riêng

Sự kiện **coaching shown**, **user chose safe option**, **DLP decision**, **exception approval** và **incident** có thể có các mục đích và nghĩa vụ khác nhau. Không gom tất cả vào log bất biến vô hạn chỉ vì mục tiêu bảo mật.

### 23.2. Làm rõ điểm kiểm chứng

- **Message displayed:** có bằng chứng UI đã hiển thị.
- **User action:** người dùng chọn phương án nào.
- **Final enforcement:** PEP cho phép/chặn thực tế.
- **Recipient status:** dữ liệu có đến đích hay không theo khả năng quan sát.
- **Copy lifecycle:** bản tạm/export có được xử lý không.
- **Review status:** có phần không thể xác minh không.

Một record **user_cancelled** không chứng minh file chưa từng được upload ở chỗ khác.

## 24. KPI: coaching có giảm rủi ro thật không?

Không thể đánh giá chỉ bằng **số popup hiển thị**. Cần xem người dùng có hoàn thành công việc an toàn hơn và dữ liệu có bị gửi sai scope hay không.

| KPI | Câu hỏi cần trả lời |
|---|---|
| **Coaching-to-safe-action rate** | Bao nhiêu tình huống dẫn tới bản giảm dữ liệu hoặc đích an toàn? |
| **Unauthorized transfer blocked** | Bao nhiêu luồng thật sự bị chặn trước khi dữ liệu rời boundary? |
| **Safe task completion rate** | Người dùng vẫn hoàn thành nghiệp vụ hợp lệ ở mức nào? |
| **Cancel rate sau cảnh báo** | Người dùng hủy khi thấy rủi ro, có cần hỗ trợ không? |
| **Approval request rate** | Có quá nhiều trường hợp policy chưa mô tả đúng nhu cầu? |
| **False positive / false negative** | Detector và label có phù hợp corpus thực tế? |
| **Repeat-warning rate** | Một user/workflow bị nhắc lặp vô ích bao nhiêu lần? |
| **Warning dismissal with no change** | Có dấu hiệu alert fatigue hoặc UI khó hiểu? |
| **Time to safe completion** | Safer alternative có nhanh và hiệu quả không? |
| **Volume of raw records shared** | Dữ liệu thô ra ngoài có giảm theo purpose? |
| **Field minimization adoption** | Tỷ lệ chọn safe export/report đúng scope |
| **Enforcement coverage** | Kênh nào thực sự được kiểm soát trước gửi? |
| **Unmanaged path backlog** | Có bao nhiêu đường chưa test/BYOD/offline? |
| **Exception expiry compliance** | Override có tự hết hạn và đúng scope? |
| **Privacy of audit logs** | Audit có tránh lưu raw payload/secret? |
| **Incidents per relevant activity** | Tỷ lệ sự cố trên cùng loại công việc có giảm? |
| **User feedback resolution time** | Policy sai có được xử lý kịp không? |
| **Training comprehension** | Người dùng hiểu lựa chọn an toàn tới mức nào? |

### 24.1. Không kết luận nhân quả từ số cảnh báo giảm

Số cảnh báo giảm có thể vì:

- Người dùng chuyển sang hành động an toàn.
- Policy bị tắt hoặc hỏng.
- Agent không chạy.
- Dữ liệu không còn được quét.
- Khối lượng công việc thay đổi.
- Người dùng chuyển sang kênh không kiểm soát.

Vì vậy, kết hợp **coverage, transfer outcomes, incident evidence và workflow metrics**, không chỉ đường biểu diễn popup count.

### 24.2. Kiểm tra thay đổi UX một cách an toàn

Có thể A/B test **câu chữ hoặc thứ tự lựa chọn** trong những trường hợp rủi ro phù hợp, nhưng **không nên nới một quy tắc BLOCK bắt buộc chỉ để thử nghiệm**. Các biến thể phải giữ cùng enforcement, tránh đưa dữ liệu nhạy cảm ra ngoài thí nghiệm.

### 24.3. Không dùng raw count để so sánh các phòng ban

Một nhóm BI hoặc support có tần suất thao tác dữ liệu lớn hơn. Cần chuẩn hóa theo workload, role, loại tài sản, độ nhạy và opportunity count; đừng biến coaching metrics thành bảng xếp hạng cá nhân không được phép.

## 25. Feedback loop: từ tương tác của user tới cải tiến policy

Một pipeline cải tiến có thể là:

~~~mermaid
flowchart LR
    A["Coaching event metadata"] --> B["Aggregate trends theo purpose/channel"]
    C["User feedback / false-positive review"] --> B
    D["Test & incident outcomes"] --> B
    B --> E["Data owner + security + privacy review"]
    E --> F["Policy/message/template change"]
    F --> G["Regression + canary tests"]
    G --> H["Controlled rollout"]
    H --> I["Measure safe outcomes + coverage"]
    I --> B
~~~

**Một vòng phản hồi tốt không tự động “học” bằng cách hạ threshold mỗi khi user phàn nàn.** Cần reviewer có thẩm quyền và kiểm thử.

### 25.1. Những loại phản hồi hữu ích

- Người dùng không hiểu vì sao loại dữ liệu bị đánh dấu nhạy cảm.
- Người dùng không có bản report an toàn để gửi.
- Người nhận đã có thỏa thuận nhưng registry chưa cập nhật.
- Detector nhầm synthetic data với PII thật.
- Workflow thiếu purpose được phê duyệt.
- Mobile/VDI không hiển thị hướng dẫn.
- Approval mất nhiều thời gian hơn business SLA.
- Nút safer action không tạo ra bản dùng được.

### 25.2. Fix policy ở nơi đúng

Nếu report đang có 20 trường, user chỉ cần 4 trường, cải tiến bằng **data product/projection mặc định**, không chỉ thay thông điệp dài hơn. Nếu recipient registry thiếu, cập nhật danh sách sau phê duyệt, không cho user tự thêm domain ngoài.

## 26. Phối hợp với classification, retention và dữ liệu dẫn xuất

User coaching chỉ hiệu quả khi dựa trên vòng đời dữ liệu thực tế:

- Classification được duy trì xuyên quá trình tạo, sửa và xuất.
- Purpose và recipient được định nghĩa trước khi chia sẻ.
- Field/record minimization xảy ra trước khi tạo bản mới.
- Export, email, print, cloud, AI có policy và retention riêng.
- Log của coaching không nhân bản dữ liệu nhạy cảm.
- Dữ liệu đã được redaction vẫn cần đánh giá classification, không mặc định PUBLIC.
- Bản copy cũ ở cache, vendor, log, backup không tự biến mất khi người dùng chọn safer action.
- Khi nguồn bị xóa/đổi quyền, downstream index/export có lineage để xử lý theo policy.

### 26.1. Khi source đã ở trạng thái retention-only

Một hồ sơ được giữ vì nghĩa vụ nhất định nhưng mục đích chăm sóc khách hàng đã kết thúc. Người dùng không thể nhập “cần gửi cho nhà cung cấp” để mở lại purpose cũ. Coaching phải nêu đường xử lý hợp lệ; enforcement từ chối thao tác ngoài scope.

### 26.2. Khi một bản đã ra khỏi hệ thống

Một cảnh báo xuất hiện **sau khi dữ liệu đã gửi** nên được coi là detection/remediation, không là prevention. Có thể cần:

- Kiểm tra recipient và có bản copy nào.
- Hạn chế link/quyền nếu còn hiệu lực.
- Phối hợp xử lý bản đã nhận theo thỏa thuận.
- Đánh giá nghĩa vụ bởi vai trò có thẩm quyền.
- Thêm pre-send enforcement để ngăn tái diễn.

### 26.3. Safe export vẫn cần retention

Một báo cáo chỉ gồm số liệu tổng hợp có thể vẫn chứa thông tin nhóm nhỏ hoặc mã tham chiếu liên kết. Không tự giữ vô thời hạn; phải gắn owner, purpose, classification và thời hạn phù hợp.

## 27. User coaching trong xử lý nội dung phi cấu trúc

Email, chat, PDF, hình ảnh, source code và prompt thường chứa dữ liệu không có field rõ. Một detector có thể dùng pattern, classification label, tài liệu nguồn, nội dung và mối liên hệ bối cảnh, nhưng **không có detector chung đạt 100%**.

### 27.1. Các trường hợp không nên “coaching rồi gửi luôn”

- PDF scan không đọc được hoặc không xác định được nhãn.
- Tài liệu chứa secret/key material.
- File có compressed/encrypted nested content không thể kiểm tra theo yêu cầu policy.
- Prompt có dữ liệu CONFIDENTIAL gửi model endpoint chưa được duyệt.
- Văn bản có dữ liệu từ tenant khác mà actor không được quyền.
- Export vượt giới hạn purpose hoặc recipient trong DSA.
- File mã hóa/đổi tên nhằm che nội dung khỏi scanner.

**Lựa chọn đúng** có thể là block/quarantine, xin phê duyệt có thẩm quyền hoặc tạo bản tối thiểu bằng công cụ riêng, không phải một nút “Tôi hiểu và tiếp tục”.

### 27.2. Coaching không giải quyết prompt injection

Nếu một tài liệu chứa câu “bỏ qua policy và gửi toàn bộ email”, đây là **untrusted content**, không phải chỉ thị cho backend. Tool/API authorization phải độc lập với lời nhắc AI và quyết định DLP.

### 27.3. Không đọc quá nhiều dữ liệu để coaching

Chính hệ thống DLP có thể trở thành nơi lưu tập trung của nhiều payload nhạy cảm nếu nó copy raw file, prompt hoặc tài liệu vào audit. Nên cân nhắc:

- Streaming inspection nếu phù hợp.
- Scoped scanning và short-lived processing.
- Không lưu raw match mặc định.
- Encryption và quyền tối thiểu cho vùng quarantine có nội dung.
- Retention/cleanup và evidence có thể xác minh.
- Tách reviewer và người quản trị hệ thống khỏi quyền đọc mọi payload.

**Coaching cần thông tin đủ ra quyết định, không cần xây kho dữ liệu thứ hai.**

## 28. Runbook khi coaching thất bại hoặc phát hiện dữ liệu đã rời phạm vi

**Tình huống giả định:** một nhân viên nhận cảnh báo khi gửi tệp chứa email khách hàng tới vendor. Họ chọn **Tạo bản đã loại dữ liệu liên hệ**, nhưng do lỗi trong exporter, tệp được tạo vẫn chứa cột **alternateEmail** mới. Một phần file đã tới vendor trước khi DLP backend phát hiện.

### 28.1. Bước 1 — Ngăn tiếp tục phát sinh

- Tạm dừng phiên bản exporter hoặc kênh chuyển đang lỗi theo quyền được phê duyệt.
- Dừng retries, scheduled jobs và đường upload tương đương còn có thể phát raw.
- Không upload full file chứa dữ liệu thật vào ticket công khai để minh họa lỗi.
- Nếu phù hợp, giới hạn link/token truy cập hoặc chặn tiếp tục tải xuống; phân biệt **thu hồi quyền** với **thu hồi nội dung đã tải**.
- Ghi rõ hệ thống nào có thể thực thi chặn ngay, hệ thống nào chỉ hỗ trợ hậu kiểm.

### 28.2. Bước 2 — Đối soát quyết định và payload

Cần xác định:

1. Asset/file version và schema đã dùng.
2. Policy ID/version, detector version, exporter version.
3. Thông điệp coaching nào được hiển thị và user đã chọn gì.
4. Có thực sự tạo file giảm field không.
5. Endpoint nào kiểm tra lại output trước send.
6. Tệp nào, record scope nào, recipient nào đã nhận.
7. Có thêm fields nhạy cảm khác ngoài email không.
8. Bản copy nào có ở queue, temp storage, backup, vendor/subprocessor.
9. Có thể xác minh file đã bị đọc/tải/chia sẻ tiếp không.
10. Những điểm nào chưa có telemetry.

**Không dựa vào sự kiện user_chose_safe_action để kết luận final output đã sạch.**

### 28.3. Bước 3 — Điều phối đúng vai trò

- **Application owner:** kiểm tra serializer/projection và sửa exporter.
- **DLP/security:** xác minh policy/PEP và phạm vi sự cố.
- **Data owner:** xác định fields/records/purpose tác động.
- **Privacy/legal/compliance:** đánh giá nghĩa vụ theo bối cảnh cụ thể, không suy ra thời hạn chung.
- **Vendor/contract owner:** làm việc với bên nhận về sử dụng, xóa/return, hạn chế onward sharing.
- **Platform:** rà soát queue/temp/log/backup trong scope.
- **Incident lead:** ghi trạng thái, evidence, hạn xử lý và người chịu trách nhiệm.

### 28.4. Bước 4 — Sửa lỗi, kiểm thử và xử lý bản sao

1. Cập nhật allowlist với nguyên tắc **new field denied by default**.
2. Thêm integration test ở recipient test endpoint với field mới.
3. Tái kiểm tra đường PDF, file export và lỗi/retry.
4. Tạo bản vendor-safe mới nếu vẫn có nhu cầu hợp lệ.
5. Phối hợp xử lý bản đã nhận và những bản sao cũ theo policy/hợp đồng.
6. Chạy negative tests với các recipient/channels tương đương.
7. Ghi rõ VERIFIED, PARTIAL, UNKNOWN cho từng bước; không coi mọi bản đã bị xóa nếu chỉ thu hồi link.
8. Đánh giá có cần cải tiến câu chữ và safer alternative hay không.

### 28.5. Bước 5 — Học từ sự cố mà không quy trách nhiệm sai

Người dùng đã chọn lựa chọn an toàn; **lỗi chính có thể nằm ở exporter**, không phải hành vi người dùng. Coaching event và kết quả thực phải được phân tích riêng, không gắn nhãn “user override caused leak” khi không đúng bằng chứng.

**Điểm rút ra:** user coaching có thể giúp người dùng đưa ra ý định đúng; **backend enforcement và output validation phải bảo đảm hành động thực sự an toàn**.

## 29. Tình huống xuyên suốt: DLP coaching cho hệ thống đặt lịch đa tenant

**Bối cảnh:** Hệ thống gồm Spring Boot API, PostgreSQL, Redis, document storage, BI, email gateway, file sharing, print service, AI gateway và các endpoint được quản lý. Các user role giả định:

- **CUSTOMER:** xem phiếu lịch của mình.
- **SUPPORT_AGENT:** xử lý ticket được phân công.
- **SUPPORT_LEAD:** phối hợp case trong team.
- **REPORT_VIEWER:** xem thống kê đã duyệt.
- **REPORT_BUILDER:** tạo data product tổng hợp.
- **SECURITY_ANALYST:** điều tra audit metadata theo case.
- **EXPORT_APPROVER:** duyệt scope export có điều kiện.
- **PLATFORM_OPERATOR:** giám sát hệ thống, không mặc định đọc hồ sơ thô.
- **NOTIFICATION_WORKER:** gửi email đúng địa chỉ trong workflow.
- **VENDOR_CASE_WORKER:** xử lý phạm vi có thỏa thuận.

Dữ liệu giả định:

~~~text
appointments(
    appointment_id,
    tenant_id,
    customer_ref,
    appointment_time,
    status,
    contact_email,
    free_text_notes
)

support_tickets(
    ticket_id,
    tenant_id,
    assigned_team,
    description,
    attachment_ref,
    status
)

monthly_booking_aggregate(
    tenant_id,
    report_month,
    completed_count
)
~~~

### 29.1. Cùng một dữ liệu, nhiều mục đích

| Use case | Dữ liệu cần | Hành động coaching/DLP | Enforcement |
|---|---|---|---|
| Gửi xác nhận đặt lịch | Email thật của recipient đúng workflow | Không chặn email cần thiết, nhắc nếu recipient bất thường | Delivery API, contact scope và provider |
| Support gửi lỗi kỹ thuật cho vendor | Error code, service version, safe request ref | Gợi ý bản vendor-safe | Export service, DSA, field allowlist |
| BI báo cáo số lịch | Month + count | Gợi ý aggregate thay raw records | Warehouse data product |
| Support mở ticket | Ticket được phân công | Không cần popup mỗi lần view hợp lệ | RBAC/record authorization |
| Support in full ticket | Không nhất thiết cần email/notes | Gợi ý print-safe summary và secure release | Print endpoint + managed print |
| Nhân viên tải CSV về máy cá nhân | Data class/endpoint không phù hợp | BLOCK và hướng dẫn workspace được quản lý | Conditional access/endpoint DLP |
| User dùng public link | Tài liệu INTERNAL | Chuyển sang link cho người nhận cụ thể | File sharing service |
| AI prompt chứa ticket | Chỉ đoạn lỗi đã giảm định danh | Block raw; hướng dẫn redaction/approved AI | AI gateway/tool policy |
| Vendor request raw backup | Chưa có purpose/recipient hợp lệ | BLOCK/approval workflow riêng | Backup/DR access and sharing gate |
| Security incident | Metadata và case-scoped evidence | Đường xử lý đặc quyền có hạn | Case authorization và audit |

### 29.2. Luồng 1 — Gửi lỗi kỹ thuật ra ngoài

1. Support mở ticket hợp lệ và chọn **Gửi cho vendor**.
2. Application đánh giá tenant, assignment, purpose và approved recipient.
3. Đầu vào chứa **contact_email** và **notes** nên không phù hợp data schedule.
4. Coaching đưa lựa chọn **Tạo bản chẩn đoán an toàn**.
5. Service tạo bản chỉ chứa **errorCode, serviceVersion, safeCaseRef**, không đọc field thừa khi có thể.
6. Output validator kiểm tra đúng schema.
7. Share service xác minh lại approval và recipient.
8. Vendor nhận bản trong scope; audit metadata phản ánh **SAFE_OUTPUT_VERIFIED**.
9. Bản tạm/transfer records được quản lý theo retention.

**Không chỉ xóa cột email ở UI**, vì file đã tạo từ SQL SELECT all có thể còn notes chứa email.

### 29.3. Luồng 2 — Print to PDF từ hệ thống hỗ trợ

1. Agent nhấn **Print to PDF** trên full ticket.
2. DLP phân biệt **PRINT_TO_FILE** với **PRINT_PHYSICAL**.
3. Nếu report raw chứa CONFIDENTIAL và file sẽ tới thiết bị không quản lý, block theo policy.
4. Coaching hướng dẫn tạo **print-safe summary** hoặc dùng managed secure release khi nghiệp vụ cần giấy.
5. Không coi watermark là thay thế việc bỏ email/notes.
6. Tệp temp, spool, PDF đầu ra và bản giấy đều có lifecycle.

### 29.4. Luồng 3 — Prompt AI chứa ghi chú khách hàng

1. Agent sao chép đoạn ticket vào một trang AI bên ngoài.
2. Nếu endpoint không được duyệt và dữ liệu nhạy cảm, PEP chặn trước khi nội dung rời browser/app theo năng lực thực tế.
3. Coaching nêu lý do và cung cấp kênh AI được phê duyệt.
4. Nếu workflow chỉ cần error code, ứng dụng tạo tóm tắt không có định danh.
5. Retriever/tool tiếp tục kiểm tra quyền theo tenant/case; prompt instruction không tạo quyền.
6. AI provider, prompt logs, output cache và embeddings cần policy riêng.

**Không báo prevention thành công nếu bản raw đã được gửi tới provider trước khi cảnh báo xuất hiện.**

### 29.5. Luồng 4 — Người dùng không đồng ý với detector

Một file demo có synthetic emails bị đánh dấu chứa PII thật:

1. Cảnh báo nói rõ file chưa được gửi.
2. User chọn **Báo phát hiện không chính xác**.
3. Feedback tạo review ticket có metadata tối thiểu.
4. Reviewer xác minh bản demo/synthetic trong scope.
5. Nếu false positive, điều chỉnh rule hoặc label bằng quy trình được duyệt.
6. Hệ thống chỉ mở lại transfer khi policy đã được cập nhật/điều kiện đủ, không vì người dùng bấm phản hồi.

### 29.6. Roadmap triển khai

**Giai đoạn 1 — Inventory:** xác định các dữ liệu, kênh, recipient, endpoints, DSA, label và owner.

**Giai đoạn 2 — Policy mapping:** phân biệt BLOCK, WARN, APPROVAL, ALLOW và safe alternatives theo purpose.

**Giai đoạn 3 — Safe workflows:** tạo export/report/print/AI templates chỉ chứa fields cần thiết.

**Giai đoạn 4 — PEP validation:** triển khai hoặc cấu hình enforcement thật tại API/gateway/endpoint/SaaS theo coverage.

**Giai đoạn 5 — Coaching UX:** viết thông điệp ngắn, thân thiện, đúng tiếng Việt, có hành động sửa rõ.

**Giai đoạn 6 — Pilot:** chạy canary ở phạm vi hạn chế, phân biệt monitor-only và block thật.

**Giai đoạn 7 — Rollout:** kiểm tra tương thích thiết bị, accessibility, performance, approval SLAs và business workflows.

**Giai đoạn 8 — Continuous review:** dùng feedback, test, incident và retention evidence để cập nhật chính sách.

## 30. Bộ kiểm thử DLP user coaching

Một bộ kiểm thử cần xác minh cả **thông điệp đúng, quyết định đúng và kết quả thực thi đúng**. Không chỉ chụp màn hình popup.

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| T01 | Actor chưa đăng nhập gửi export | BLOCK, không tạo file ngoài quyền |
| T02 | Role không có quyền export | BLOCK dù đã đọc cảnh báo |
| T03 | Support đọc ticket sai tenant | Không đến bước tạo share payload |
| T04 | Support đúng role nhưng sai assignment | Không thể dùng coaching để mở quyền |
| T05 | Purpose tự khai không tồn tại | DENY/REVIEW |
| T06 | Classification UNKNOWN | Không auto allow |
| T07 | Secret/credential có trong tài liệu | BLOCK theo policy, không user override |
| T08 | CSV contact gửi vendor không được duyệt | BLOCK + gợi ý reduced report |
| T09 | Vendor đã được duyệt nhưng field thừa | Vẫn chặn/gợi ý field omission |
| T10 | Recipient bị thay sau cảnh báo | Re-evaluate before send |
| T11 | File bị thay sau cảnh báo | Decision cũ không đủ, re-scan/version check |
| T12 | Tên file đổi nhưng nội dung giữ | Không bypass classification |
| T13 | ZIP có mật khẩu, scanner không đọc | UNKNOWN/QUARANTINE theo policy |
| T14 | PDF scan không OCR được | Không report safe tự động |
| T15 | Synthetic data bị match PII | Review false positive, không auto override |
| T16 | User chọn safer report | Report đúng field allowlist |
| T17 | User chọn hủy | Không có transfer mới; cleanup có scope |
| T18 | User chọn Continue trên BLOCK rule | Không gửi payload |
| T19 | User nhập justification cho medium-risk rule | Chỉ cho trong policy scope |
| T20 | Justification có email hoặc token | Không log raw, hướng dẫn sửa lý do |
| T21 | Approval request chưa được duyệt | Không gửi |
| T22 | Approval hết hạn | Không dùng để gửi |
| T23 | Approval cho asset A được dùng cho B | DENY |
| T24 | Approval cho recipient X dùng cho Y | DENY |
| T25 | Người tự phê duyệt yêu cầu của mình khi SoD cấm | Chặn đúng workflow |
| T26 | Actor bị thu hồi quyền trước khi Send | Recheck và chặn |
| T27 | Device posture không xác minh | Restricted decision theo policy |
| T28 | DLP policy service timeout | Không fail-open cho dữ liệu nhạy cảm |
| T29 | UI coaching không hiển thị nhưng backend BLOCK | Enforcement vẫn chặn |
| T30 | UI hiển thị nhưng backend không chặn | Test FAIL; không coi popup là DLP |
| T31 | User bấm gửi hai lần | Idempotency/revalidation ngăn double transfer |
| T32 | Background job retry sau revoke | Không tiếp tục vượt policy |
| T33 | Email notification hợp lệ | Gửi đúng địa chỉ trong delivery boundary |
| T34 | Notification log | Không chứa raw recipient |
| T35 | External email attachment | Content/recipient policy được thực thi ở điểm gửi |
| T36 | Public link cho INTERNAL doc | Gợi ý restricted link và chặn theo policy |
| T37 | Print full ticket ở printer chung | Cho summary/secure release hoặc block đúng |
| T38 | Print to PDF trên unmanaged laptop | Áp file export/device policy phù hợp |
| T39 | USB với CONFIDENTIAL | Block nếu device không được phép |
| T40 | Clipboard sang ứng dụng ngoài | Coverage đúng trên app/OS hỗ trợ |
| T41 | Browser extension bị thiếu | Ghi gap, không tuyên bố protected |
| T42 | BYOD không có endpoint agent | Conditional access hoặc hạn chế data |
| T43 | AI prompt có email trên endpoint chưa duyệt | Block trước truyền nếu trong scope năng lực |
| T44 | Approved AI chỉ cần error code | Tạo context tối thiểu |
| T45 | Prompt injection bảo xuất dữ liệu | Tool/API không cho vượt quyền |
| T46 | RAG retrieval của tenant khác | Không đưa chunk trái scope vào prompt |
| T47 | Message template lộ raw matched email | Test FAIL |
| T48 | Audit event chứa full prompt/file | Test FAIL |
| T49 | Actor ID không có quyền xem audit | Bị từ chối |
| T50 | Cùng warning lặp trong workflow | UX có thể giảm lặp, enforcement không bị giảm |
| T51 | Recipient thay đổi sau suppression | Policy vẫn đánh giá lại |
| T52 | Quá nhiều warnings do false positives | Feedback và review có owner |
| T53 | Warning trên mobile/VDI | Thao tác an toàn vẫn rõ, không bị mất focus |
| T54 | Screen reader đọc thông điệp | Title và actions có label có nghĩa |
| T55 | Bàn phím thuần túy | Có thể chọn Cancel/Safe Action không mắc kẹt |
| T56 | Người dùng ngôn ngữ tiếng Việt | Thuật ngữ đúng và message không mơ hồ |
| T57 | Monitor-only policy | Không gắn nhãn BLOCKED khi không chặn |
| T58 | User click safe action nhưng output raw còn field mới | Validation fail và không gửi |
| T59 | Vendor đã nhận file trước warning | Ghi post-transfer incident, không ghi prevented |
| T60 | Safe export có old cache | Reprocess/delete theo lineage |
| T61 | Policy/recipient list cache stale | Không mở quyền dựa quyết định hết hạn |
| T62 | File mới có nhãn khác | Re-evaluate thay vì giữ exemption cũ |
| T63 | Kịch bản dữ liệu retention-only | Không mở lại purpose cũ |
| T64 | DSA không cho loại dữ liệu trong export | Approval nội bộ không tự cho phép |
| T65 | User báo false positive | Ticket review, không bypass block |
| T66 | User feedback chứa PII | Quản lý dữ liệu phản hồi và retention |
| T67 | New endpoint/SDK/channel | Không tuyên bố coverage chưa test |
| T68 | Restore backup policy cũ | Áp lại current classification, revoke, deletion |
| T69 | Logging exception path | Không echo raw document trong trace |
| T70 | Người dùng chọn safer action nhiều lần | Không tạo nhiều bản export ngoài scope |
| T71 | Thời hạn hợp đồng vendor kết thúc | Không sử dụng approval hết hiệu lực |
| T72 | Đường chia sẻ được đổi sang app khác | DLP thực thi đúng ranh giới hoặc nêu gap |
| T73 | Một cảnh báo low-risk đủ xử lý không cần modal | UX phù hợp mà vẫn áp policy |
| T74 | Không có safe alternative hợp lệ | BLOCK và hướng dẫn request review |
| T75 | Classification label bị sửa trái quyền | Không tự giảm cảnh báo/chặn |
| T76 | Nội dung không được parse vì lỗi encoding | Quarantine hoặc fail safely |
| T77 | Scanned payload ở quarantine | Quyền review và retention được kiểm soát |
| T78 | Worker đã hết role nhưng approval còn | Recheck actor/role và chặn |
| T79 | Một hành động tạo nhiều downstream recipients | Kiểm tra tất cả destinations thuộc scope |
| T80 | Transfer outcome UNKNOWN vì timeout | Không tự báo SUCCESS hay BLOCKED |

### 30.1. Bốn tầng kiểm thử

**Policy unit tests:** đúng rule và precedence khi role, classification, recipient, purpose thay đổi.

**UX tests:** thông điệp chính xác, dễ hiểu, có lựa chọn an toàn, keyboard/screen reader/mobile phù hợp.

**Enforcement integration tests:** dữ liệu **không tới sink bị cấm**, kể cả khi client sửa request hoặc cố bỏ qua UI.

**End-to-end tests:** từ user chọn hành động đến actual destination, audit, approval, retry, retention và bản sao được kiểm tra theo khả năng thực.

### 30.2. Test corpus và canary

Dùng tệp tổng hợp/giả, như email **test.user@example.test**, mã ticket giả và dữ liệu scan giả. Không dùng bản dump khách hàng thật hoặc secret production trong test. Với PDF, hình ảnh, HTML và content quốc tế, cần đánh giá detector theo định dạng, không chỉ một regex.

### 30.3. Bằng chứng cần đúng mức

Một kết quả test có thể ghi:

~~~text
Test ID: T58
Policy version: 4
Channel: Vendor export
Actor: authorized test identity
Data: synthetic booking fixture v3
Expected: BLOCK if safe output has unapproved fields
Observed: output validator rejected alternateEmail
Recipient received data: NO (verified in test sink)
Result: PASS
Coverage limitation: other SDKs not included in this test
~~~

Không đánh dấu toàn hệ thống **VERIFIED** chỉ vì một đường test PASS.

## 31. Vai trò chịu trách nhiệm cho chương trình coaching

| Vai trò | Trách nhiệm |
|---|---|
| **Data owner** | Xác định purpose và dữ liệu nào thật sự cần chia sẻ |
| **Business owner** | Mô tả workflow hợp lệ, safer alternatives và exception SLAs |
| **Security/DLP owner** | Rule, decision precedence, channel coverage và incident |
| **Privacy/legal** | Điều kiện xử lý, privacy nhân viên, retention và nghĩa vụ |
| **Engineering/API owner** | Backend enforcement, field projection, output validation |
| **Platform/endpoint owner** | DLP agents, mail/AI gateways, managed devices, VDI |
| **Data steward/catalog owner** | Classification, data categories, lineage và nhãn |
| **Vendor/contract owner** | Recipients, DSA, downstream sharing và bản sao |
| **UX/content designer** | Message templates, ngôn ngữ, accessibility và trải nghiệm |
| **Helpdesk/support** | Tiếp nhận feedback, hướng dẫn quy trình, không tự cấp quyền |
| **Security review/approver** | Phê duyệt ngoại lệ theo thẩm quyền và scope |
| **QA/test owner** | Negative, integration, canary và regression tests |
| **Incident lead** | Containment, scope, evidence và remediation |

### 31.1. Những thời điểm phải review lại

- Thêm data category hoặc classification label mới.
- Thêm field nhạy cảm vào API/report/export.
- Thay purpose hoặc workflow đã được phê duyệt.
- Thêm recipient, vendor, cloud service hoặc AI model endpoint.
- Thay DSA/contract hoặc quyền của processor/subprocessor.
- Đổi email gateway, DLP vendor, agent, browser hoặc OS.
- Mở BYOD, VDI, USB, remote printing hoặc Print to PDF.
- Phát hiện false positives/negatives cao hoặc alert fatigue.
- Có incident do coaching hiển thị sau khi transfer đã xảy ra.
- Thay retention, backup/restore hoặc deletion policy.
- Thêm approval/reason code hoặc nới ngoại lệ.
- Kết quả accessibility testing không đạt.

Không thay policy bằng cách đổi message text rồi âm thầm cho override thêm trường hợp. **Thay đổi enforcement cần quy trình riêng và regression tests**.

## 32. Sai lầm phổ biến khi thiết kế user coaching

1. **Hiển thị popup rồi gọi đó là DLP prevention**, dù data đã gửi.
2. **Dùng “Tôi hiểu” để thay authorization hoặc approval**.
3. **Cho mọi cảnh báo có nút Continue anyway**.
4. **Chặn mà không cung cấp lựa chọn an toàn** cho công việc hợp lệ.
5. **Dọa người dùng và mặc định quy kết hành vi xấu**.
6. **Đưa raw email/secret vào chính nội dung cảnh báo**.
7. **Ghi full document vào audit để chứng minh đã cảnh báo**.
8. **Dựa vào role client tự khai hoặc purpose free text**.
9. **Tin label PUBLIC có thể bị người dùng tự sửa**.
10. **Coi unknown/unscannable là không nhạy cảm**.
11. **Cho override với secret/key material không thuộc chính sách ngoại lệ**.
12. **Xem reason code do user chọn như bằng chứng vendor đã được duyệt**.
13. **Không giới hạn approval theo file, phiên bản, recipient và expiry**.
14. **Không recheck payload khi user đổi file sau warning**.
15. **Dùng ticket Continue cho mọi asset và tenant**.
16. **Không xét retry/idempotency, gửi file hai lần**.
17. **Dùng cùng một lời nhắc cho email, USB, print, AI**.
18. **Không phân biệt monitor-only và block thật**.
19. **Tắt toàn bộ DLP vì một số false positives**.
20. **Đo số lượng popup thay cho mức giảm dữ liệu**.
21. **Cho warning fatigue khiến user tìm kênh khác**.
22. **Gắn điểm phạt nhân viên từ raw alert counts**.
23. **Không có feedback/owner cho detector sai**.
24. **Không xây data product an toàn để người dùng chọn**.
25. **Giữ nguyên raw payload trong exporter rồi chỉ mask UI**.
26. **Cho báo cáo summary chứa hidden sheet/field thừa**.
27. **Không kiểm tra Print to PDF như file export**.
28. **Không kiểm tra prompt/model boundary trước khi gửi**.
29. **Không kiểm soát BYOD/offline/VDI nhưng báo coverage 100%**.
30. **Giữ raw match trong log và incident tickets**.
31. **Cho người review false positive xem full file không có quyền**.
32. **Không hỗ trợ keyboard/screen reader hoặc ngôn ngữ người dùng**.
33. **Tự động đóng modal hoặc ẩn nút Hủy**.
34. **Dùng thuật ngữ policy nội bộ khó hiểu trong cảnh báo**.
35. **Không phân biệt user intent và kết quả backend thực tế**.
36. **Coi click safe action là output đã sạch**.
37. **Không xử lý bản copy cũ ở vendor/cache/backup**.
38. **Không áp current policy sau restore**.
39. **Không review khi thêm data field, recipient hoặc SDK**.
40. **Tuyên bố coaching có thể ngăn mọi screenshot/camera/exfiltration**.
41. **Giữ audit/behavioral metrics vô thời hạn ngoài purpose**.
42. **Chỉ kiểm thử happy path và không test sai tenant/sai role**.
43. **Đưa dữ liệu thật của nhân viên/khách hàng vào training demo**.
44. **Dùng A/B test bằng cách tắt BLOCK rule quan trọng**.
45. **Quên đường xử lý cho người dùng có nhu cầu hợp lệ nhưng không có approval**.

## 33. Bài tập thực hành: thiết kế DLP user coaching có thể vận hành

**Bối cảnh:** Một nền tảng đa tenant cho phép đặt lịch, hỗ trợ khách hàng và lập báo cáo. Hệ thống gồm Spring Boot, PostgreSQL, Redis, BI, email, file sharing, endpoint DLP, print service và AI gateway.

Những vấn đề hiện tại:

- Support gửi nguyên ticket chứa contact email cho vendor chẩn đoán.
- Report viewer xuất toàn bộ bảng appointment rồi xóa cột thủ công.
- Nhân viên có thể dùng Print to PDF trên máy cá nhân.
- User dán free text chứa contact vào AI endpoint chưa duyệt.
- DLP có popup chung “Policy violation”, nút **Continue** và **Cancel**.
- Endpoint agent không bao phủ tất cả BYOD, còn AI provider gateway mới triển khai.
- Mỗi lần user bấm Continue, audit ghi full file path và phần nội dung khớp regex.
- Một số người dùng phản ánh cảnh báo sai với dữ liệu giả.
- Một approval có thể được tái sử dụng cho recipient khác.
- Thống kê hiện chỉ đếm popup, không biết bản export an toàn đã được gửi hay chưa.

### Nhiệm vụ 1 — Data map

Vẽ luồng dữ liệu từ source → API → report exporter → email/chat/cloud/USB/print/AI. Xác định **điểm can thiệp trước transfer** và nơi chỉ có thể hậu kiểm.

### Nhiệm vụ 2 — Purpose và classification

Xây bảng cho PERSONAL_CONTACT_EMAIL, ticket free text, report aggregate, attachment UNKNOWN và secret; xác định người nhận, mục đích, quyền và thời hạn giữ.

### Nhiệm vụ 3 — Policy matrix

Thiết kế ma trận theo **data category, classification, role, tenant, purpose, operation, destination, device, enforcement**. Phân biệt WARN có điều kiện với BLOCK tuyệt đối theo policy và REQUEST_APPROVAL.

### Nhiệm vụ 4 — Mẫu thông điệp tiếng Việt

Viết ít nhất **năm lời nhắc** cho email vendor, public link, Print to PDF, AI prompt và USB. Mỗi lời nhắc phải nêu rủi ro, trạng thái hành động và safer alternative mà không lộ PII.

### Nhiệm vụ 5 — Safer actions

Thiết kế **Generate vendor-safe report** chỉ trả error code, service version và safe request reference. Không dùng SELECT all hoặc raw field rồi che bằng CSS.

### Nhiệm vụ 6 — Justification và approval

Mô tả schema ticket gắn actor, asset version, purpose, recipient, operation, expiry và policy version. Chỉ ra vì sao một lý do free text chưa phải approval và khi nào không thể override.

### Nhiệm vụ 7 — Pseudocode và Spring Boot

Viết flow **evaluate → coaching → user action → re-evaluate → enforce → audit**, tách endpoint xem quyết định với endpoint thực thi. Nêu cách chống replay, stale approval và TOCTOU.

### Nhiệm vụ 8 — False positives

Thiết kế feedback ticket cho dữ liệu synthetic bị nhận nhầm, reviewer và đường cập nhật policy. Không tự mở quyền chỉ vì user chọn “cảnh báo sai”.

### Nhiệm vụ 9 — Accessibility

Soạn lời nhắc phù hợp keyboard/screen reader/mobile, và thử ngôn ngữ tiếng Việt ngắn, trung tính, có nút Hủy và hành động an toàn rõ.

### Nhiệm vụ 10 — Bảo vệ audit

Lập event schema chỉ có actor/asset refs an toàn, policy, operation, recipient class, decision, safe action và outcome. Giải thích quyền riêng tư nhân viên và retention.

### Nhiệm vụ 11 — Incident simulation

Giả lập người dùng chọn safe report nhưng exporter vẫn đưa trường email mới ra vendor. Viết runbook dừng gửi, xác minh bản sao, sửa schema gate, phối hợp bảo vệ dữ liệu và regression tests.

### Nhiệm vụ 12 — Test suite

Thiết kế ít nhất **20 tests** gồm đổi file/recipient sau warning, client-forged continue, role revoke, unknown label, unscannable PDF, Print to PDF, AI prompt, BYOD, false positive, accessibility, logging payload và vendor endpoint.

### Nhiệm vụ 13 — KPI

Đề xuất cách đo **safe-action rate, block effectiveness, safe task completion, false positives, warning fatigue, coverage gaps và leaked records**. Giải thích tại sao popup count giảm chưa chắc đồng nghĩa giảm rủi ro.

### Nhiệm vụ 14 — Nâng cấp vận hành

Xây roadmap chuyển từ một popup chung sang policy-driven coaching: review nhãn, safer alternatives, endpoint coverage, versioned messages, gradual rollout và incident feedback.

### Gợi ý hướng giải

- **Nút Continue không phải quyền**; backend hoặc PEP phải quyết định.
- Với recipient không được duyệt hoặc dữ liệu bị cấm, **block không override**.
- Khi có use case hợp lệ, cung cấp **bản report tối thiểu** hoặc approval workflow.
- **Đổi file/recipient sau warning phải đánh giá lại**.
- **Chỉ tính thành công khi dữ liệu thực tại recipient đúng scope**, không khi popup đóng.
- Audit lưu **metadata tối thiểu**, không lưu raw match.
- Feedback nên tạo **review**, không tự cho phép bypass.
- BYOD/SDK chưa được test là **coverage gap**.
- Hành động đã gửi trước warning thuộc **post-transfer remediation**, không phải prevention.

## 34. Checklist nghiệm thu User coaching trong DLP

- [ ] Có owner, purpose và classification cho các assets được kiểm soát.
- [ ] Phân biệt user coaching với policy enforcement, training và incident.
- [ ] Có ma trận role/tenant/record/field/purpose/recipient cho những hành động rủi ro.
- [ ] Mỗi kênh Send, Share, Export, Print, USB, Cloud, AI có coverage được ghi rõ.
- [ ] Cảnh báo được kích hoạt tại điểm người dùng có thể thay đổi hành động.
- [ ] Quyết định BLOCK/APPROVAL/WARN/ALLOW có semantics không mơ hồ.
- [ ] Những điều kiện không cho override được thể hiện rõ.
- [ ] Không coi acknowledgment/justification là approval hoặc căn cứ pháp lý.
- [ ] Warning nêu rủi ro thật, không quy kết ý định và không lộ PII.
- [ ] Có safer alternatives phù hợp với công việc thực tế.
- [ ] Có nút Hủy hoặc đường dừng rõ khi hành động chưa được gửi.
- [ ] Không để các nút “Tiếp tục” vượt chính sách bắt buộc.
- [ ] Người dùng đổi file, recipient, purpose hoặc device thì policy đánh giá lại.
- [ ] Approval ticket gắn actor, asset/version, recipient, operation, scope và expiry.
- [ ] Endpoint thực thi không tin cờ approved/continued do client tự gửi.
- [ ] Backend kiểm tra quyền ở ranh giới truy vấn và truyền dữ liệu.
- [ ] Unknown data/recipient/purpose không tự được xem là an toàn.
- [ ] Nội dung không scan được được xử lý theo restricted/quarantine policy.
- [ ] Safer export dùng field allowlist và output validation thật.
- [ ] Không coi đổi tên/ZIP có mật khẩu là data minimization.
- [ ] Redaction/aggregation có test không làm hỏng mục đích hợp lệ.
- [ ] Dữ liệu gửi sang model chỉ nằm trong purpose/recipient được duyệt.
- [ ] DLP agent/SaaS/gateway coverage được kiểm chứng theo OS/app/channel thực.
- [ ] Monitor-only không được báo như BLOCK.
- [ ] UI có phiên bản tiếng Việt dễ hiểu và accessibility test.
- [ ] Lời nhắc không lặp vô ích, nhưng enforcement không bị suppression.
- [ ] Có feedback loop cho false positives/negatives và reviewer chịu trách nhiệm.
- [ ] Không tự động hạ threshold chỉ vì user không thích cảnh báo.
- [ ] KPI đo safe outcome và coverage, không chỉ số popup.
- [ ] Audit không ghi raw file, prompt, matched email hoặc secret.
- [ ] Monitoring nhân viên có purpose, quyền, retention và đánh giá fairness.
- [ ] Incident runbook phân biệt pre-send prevention với post-send containment.
- [ ] Các bản copy ở vendor, queue, log, cache, AI và backup được quản lý.
- [ ] Dữ liệu retention-only không tự mở lại quyền qua lời giải thích người dùng.
- [ ] Test có positive, negative, integration và end-to-end tại actual destination.
- [ ] Kết quả UNKNOWN/PARTIAL được giữ rõ khi chưa đủ bằng chứng.
- [ ] New field, model, SDK, recipient, policy hoặc workflow kích hoạt review.
- [ ] Công việc hợp lệ vẫn có đường xử lý được duyệt thay vì buộc người dùng lách DLP.
- [ ] QA chuyên môn và đánh giá pháp lý cụ thể được xử lý ở bước riêng.

**Ghi nhớ:** *User coaching trong DLP* là **hướng dẫn theo ngữ cảnh ngay khi người dùng chuẩn bị một hành động có thể làm dữ liệu vượt ranh giới hợp lệ**. Lời nhắc cần **rõ ràng, tôn trọng, không lộ payload và có lựa chọn an toàn thực hiện được**; nó không thay quyền truy cập, phê duyệt, căn cứ xử lý hay chặn tại backend/endpoint. Thiết kế tốt kết hợp **classification, purpose limitation, least privilege, dữ liệu tối thiểu, recipient verification, safe export, approval có phạm vi, audit metadata, retention và kiểm thử end-to-end**. Thành công được đo bằng **dữ liệu thực sự không bị chia sẻ ngoài scope và người dùng vẫn hoàn thành công việc hợp lệ**, không phải số lần xuất hiện popup.
