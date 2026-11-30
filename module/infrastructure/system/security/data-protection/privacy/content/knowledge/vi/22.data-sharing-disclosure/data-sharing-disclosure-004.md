# Giới hạn trường dữ liệu khi chia sẻ

## 1. Chia sẻ đúng người chưa đủ: phải chia sẻ đúng trường dữ liệu

Một nền tảng học trực tuyến cần gửi email nhắc lịch học. Bên cung cấp email có thể cần **địa chỉ email, mã mẫu thư và một số biến nội dung được duyệt**. Họ thường không cần điểm số, ngày sinh, ghi chú sức khỏe, lịch sử chat, định danh thiết bị hay toàn bộ hồ sơ người học. Nếu backend truyền nguyên đối tượng người học rồi mong bên nhận “chỉ dùng phần cần thiết”, tổ chức đã tạo thêm bề mặt tiết lộ dữ liệu không cần thiết.

**Giới hạn trường dữ liệu khi chia sẻ** là nguyên tắc và kỹ thuật chỉ cung cấp cho bên nhận **những thuộc tính có thể chứng minh là cần thiết, phù hợp và được phép** cho mục đích chia sẻ cụ thể. Giới hạn áp dụng không chỉ cho cột trong bảng dữ liệu mà còn cho **thuộc tính lồng nhau, metadata, URL, headers, tệp đính kèm, log, dữ liệu suy diễn và bản sao phát sinh**.

Bài thuộc chương **Chia sẻ và tiết lộ dữ liệu** trong học phần **SECURITY_DATA_PROTECTION_PRIVACY**. Chủ đề kết nối bảo vệ quyền riêng tư theo vòng đời: **mục đích trước khi thu và dùng dữ liệu, tối thiểu hóa, minh bạch về bên nhận, Privacy by Design, quyền của chủ thể, thời hạn lưu/xóa và đánh giá tác động privacy**.

### Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt **chia sẻ, tiết lộ, cấp quyền truy cập, chuyển dữ liệu và công bố** trong những luồng thường gặp.
2. Xác định **tập trường tối thiểu** từ mục đích, tác vụ, người nhận và điều kiện áp dụng.
3. Đọc và phản biện yêu cầu “gửi full profile cho tiện tích hợp”.
4. Thiết kế **field allowlist, server-side projection, DTO, schema/data contract** và giới hạn dữ liệu theo mục đích.
5. Áp dụng **row-level, field-level và action-level controls** cho API, webhook, SDK, file export, dashboard, AI và vendor.
6. Phân biệt **loại trường, chuyển đổi, tổng hợp, giả danh, che dữ liệu và ẩn danh hiệu quả**; hiểu giới hạn của mỗi cách.
7. Kiểm soát **nested objects, ID, timestamps, free text, attachments, HTTP metadata và dữ liệu dẫn xuất**.
8. Giảm nguy cơ thu thêm dữ liệu bởi nhà cung cấp, đồng thời kiểm tra bản sao và retention sau chia sẻ.
9. Thiết kế **review theo rủi ro, hợp đồng dữ liệu, SoD, monitoring và xử lý ngoại lệ**.
10. Kiểm thử payload thực, dữ liệu người thứ ba, suy diễn, cross-tenant và thay đổi phiên bản tích hợp.

> **Giới hạn pháp lý:** Các nguyên tắc GDPR được dùng để minh họa, không mặc định áp dụng cho mọi trường hợp hoặc thay thế quy định tại Việt Nam. Trước khi chia sẻ phải đánh giá **căn cứ/điều kiện xử lý, mục đích, vai trò của bên nhận, nghĩa vụ minh bạch, yêu cầu chuyển dữ liệu và quyền của chủ thể** theo luật, hợp đồng và bối cảnh hiện hành. Việc chỉ gửi ít trường **không tự làm một hoạt động thiếu căn cứ trở nên hợp pháp**.

## 2. “Trường dữ liệu” là gì trong một luồng chia sẻ?

Một trường là thuộc tính có thể gắn với cá nhân hoặc bản ghi: **email, class_id, completion_status, điểm số, mã tài khoản, ghi chú hỗ trợ**, v.v. Nhưng định nghĩa thực tế phải rộng hơn cột SQL.

| Hình thức | Ví dụ | Điểm cần kiểm soát |
| --- | --- | --- |
| Cột có tên rõ | email, birth_date, health_note | Chỉ gửi nếu cần cho purpose |
| Thuộc tính lồng | learner.profile.contact.email | Không tự gửi cả đối tượng cha |
| Trường tính toán | study_risk_score, engagement_segment | Vẫn có thể là dữ liệu cá nhân hoặc nhạy cảm |
| Định danh tham chiếu | account_id, device_id, external_user_id | Khả năng liên kết bên nhận |
| Metadata thời gian | exact_timestamp, timezone | Độ chính xác và khả năng suy diễn |
| Metadata mạng | IP, user agent, referrer | Có thể tới bên nhận dù không ở JSON |
| URL và query | ?email=..., ?student=... | Dễ đi vào log, referrer, analytics |
| Văn bản tự do | support_message, assignment_text | Có thể chứa dữ liệu người thứ ba |
| Tệp đính kèm | PDF, ảnh, audio | EXIF, tác giả, nhận xét, lớp ẩn |
| Biến template | first_name, class_name, course_title | Tiết lộ gián tiếp qua nội dung |
| Header / cookie | authorization, session ID | Bí mật hoặc định danh không được gửi |
| Embedding/feature | vector, prediction, label | Khả năng liên kết hoặc suy diễn cá nhân |
| Trường trong audit | recipient_id, subject_ref | Cần giới hạn cả bằng chứng chia sẻ |

Một nhóm kỹ thuật có thể nói “chỉ truyền ba field” trong body, nhưng request vẫn đi kèm IP, header, cookie, URL và metadata bên nhận quan sát được. **Kiểm thử phải phân biệt payload do ứng dụng tự chọn và metadata phát sinh theo cách truyền.**

## 3. Tối thiểu hóa dữ liệu trong chia sẻ khác tối thiểu hóa khi thu

**Thu thập tối thiểu** hỏi: *Tổ chức có cần nhận dữ liệu này từ cá nhân ngay từ đầu không?*

**Chia sẻ tối thiểu** hỏi: *Trong số dữ liệu đã được xử lý hợp lệ, bên nhận cụ thể cần biết những thuộc tính nào để thực hiện mục đích đã được duyệt?*

Một tổ chức có thể có ngày sinh để thực hiện hoạt động hợp lệ nào đó, nhưng nhà cung cấp chứng chỉ chỉ cần **kết quả kiểm tra điều kiện tuổi ở mức đúng/sai** nếu đáp ứng mục đích. Việc tổ chức có quyền giữ một thuộc tính không đồng nghĩa mọi bên nhận đều cần thuộc tính đó.

### 3.1. Ba lớp tối thiểu hóa

1. **Subject/row minimization:** Chỉ những cá nhân hoặc bản ghi cần chia sẻ.
2. **Field/column minimization:** Chỉ thuộc tính cần cho tác vụ.
3. **Precision, timing và frequency minimization:** Chỉ độ chính xác, thời điểm, thời lượng và số lần cần.

Ví dụ: đối tác chỉ cần tỷ lệ hoàn thành khóa theo tháng. Giới hạn **field** mà vẫn gửi mỗi học viên cùng từng timestamp mili giây có thể chưa tối thiểu. Phương án tốt hơn có thể là **số liệu tổng hợp theo khóa/tháng**, sau khi xem rủi ro suy ngược từ nhóm nhỏ.

### 3.2. Giới hạn phải áp dụng tới dữ liệu được suy ra

Không gửi ngày sinh đầy đủ nhưng gửi **age_group** có thể giảm độ chi tiết; không gửi chẩn đoán nhưng gửi nhãn **needs_extended_exam_time** có thể phù hợp hơn trong một nhiệm vụ cụ thể. Tuy nhiên, cả hai vẫn có thể cho phép suy ra thông tin cá nhân, nên cần đánh giá mức phù hợp và quyền của bên nhận.

## 4. Cơ sở từ mục đích, sự cần thiết và trách nhiệm giải trình

Trong phạm vi GDPR, các nguyên tắc thường gắn với chủ đề gồm:

- **Điều 5(1)(a)**: xử lý hợp pháp, công bằng, minh bạch.
- **Điều 5(1)(b)**: dữ liệu được thu cho mục đích xác định, rõ và hợp pháp; việc xử lý tiếp cần xem điều kiện.
- **Điều 5(1)(c)**: dữ liệu phù hợp, liên quan và giới hạn ở mức cần.
- **Điều 5(1)(e)**: giới hạn lưu giữ.
- **Điều 5(1)(f)**: tính toàn vẹn, bí mật và bảo vệ thích hợp.
- **Điều 5(2)**: trách nhiệm giải trình.
- **Điều 6** và **Điều 9** khi áp dụng: căn cứ và điều kiện xử lý, đặc biệt với các loại dữ liệu được bảo vệ tăng cường.
- **Điều 12–14**: minh bạch và thông tin phù hợp về xử lý khi có điều kiện áp dụng.
- **Điều 15–22**: quyền của chủ thể dữ liệu với điều kiện tương ứng.
- **Điều 25**: data protection by design/default, bao gồm phạm vi xử lý và khả năng tiếp cận.
- **Điều 28**: quan hệ controller–processor khi áp dụng.
- **Điều 32**: biện pháp an toàn phù hợp với rủi ro.
- **Điều 35**: DPIA trong trường hợp xử lý có khả năng dẫn đến rủi ro cao theo luật.

**Không có một “danh sách các trường GDPR cho phép chia sẻ chung cho mọi API”.** Tính cần thiết phải gắn với hoạt động, bên nhận, điều kiện pháp lý và phương án ít xâm phạm hơn.

### 4.1. Chia sẻ ít hơn không bù được thiếu căn cứ

Một đối tác quảng cáo muốn lấy một danh sách **hashed_email** để đối chiếu khách hàng. Dù đã hash và chỉ còn một trường, vẫn phải đánh giá **mục đích đối chiếu, vai trò bên nhận, khả năng liên kết và điều kiện pháp lý**. Không được đánh dấu “minimized” rồi bỏ qua các bước đó.

### 4.2. Một bên nhận có thể phục vụ nhiều mục đích

Cùng một vendor có thể gửi email giao dịch và phân tích hiệu quả chiến dịch. Hai mục đích có thể cần hai **bộ trường, cơ sở/điều kiện, hợp đồng, access token, retention và kiểm thử** khác nhau. Không gom mọi hành động vào quyền “vendor_profile_read”.

## 5. Phân loại bên nhận trước khi chọn tập trường

Trước khi chia sẻ, xác định quan hệ xử lý:

- **Người dùng chính chủ:** truy cập dữ liệu của mình thông qua tài khoản/quyền thích hợp.
- **Người đại diện:** truy cập thay trong phạm vi thẩm quyền đã xác minh.
- **Nhân viên nội bộ:** sử dụng dữ liệu cho nhiệm vụ được giao.
- **Processor/bên xử lý dữ liệu:** xử lý thay mặt controller theo chỉ dẫn và điều kiện.
- **Subprocessor:** xử lý thông qua chuỗi nhà cung cấp khi được phép.
- **Controller độc lập/bên kiểm soát độc lập:** tự có mục đích/phương tiện trong phạm vi hoạt động.
- **Các bên cùng kiểm soát:** cùng quyết định một số mục đích/phương tiện theo luật.
- **Cơ quan/đối tượng có thẩm quyền theo luật:** việc tiết lộ có quy tắc riêng.
- **Công chúng hoặc người ngoài có link:** phạm vi công bố/khả năng nhận có thể rất rộng.

Phân loại dựa vào **thực tế quyết định mục đích và phương tiện**, không chỉ nhãn trên hợp đồng hay DNS. Hai bên có thể giữ vai trò khác nhau với các hoạt động khác nhau.

### 5.1. Câu hỏi trước khi lập field list

1. Bên nhận là pháp nhân/hệ thống/cá nhân nào?
2. Họ cần hoàn thành công việc cụ thể gì?
3. Có thể thực hiện bằng **kết quả, tín hiệu hoặc thống kê** thay dữ liệu gốc không?
4. Họ có mục đích độc lập hoặc quyền xử lý thứ cấp nào?
5. Có subprocessor, khu vực truy cập, log và backup nào?
6. Bên nhận có thể liên kết thuộc tính này với nguồn khác không?
7. Họ hỗ trợ thực hiện quyền/xóa/hạn chế và kiểm toán ra sao?
8. Có thể kiểm tra đầu vào và output thực tế của tích hợp không?

**DPA/hợp đồng không thay thế kiểm thử trường dữ liệu được gửi thực.** Ngược lại, kiểm thử payload không thay thế nghĩa vụ hợp đồng.

## 6. Phương pháp “mục đích → tác vụ → trường tối thiểu”

Không bắt đầu từ full profile rồi hỏi “bên nào không được xem cột nào?”. Hãy bắt đầu **từ kết quả mà bên nhận cần tạo**.

### 6.1. Sáu bước

1. Viết mục đích xử lý đủ cụ thể, có owner.
2. Mô tả kết quả đầu ra phải tạo; phân biệt “cần biết” và “muốn có để phân tích thêm”.
3. Liệt kê từng trường thực sự cần tạo đầu ra.
4. Với mỗi trường, xét **phương án ít chi tiết hơn hoặc chỉ gửi kết quả tính toán**.
5. Xác định điều kiện pháp lý, bên nhận, phạm vi người dùng, thời hạn và retention.
6. Phê duyệt **schema gửi cụ thể**, thực thi và kiểm thử trên luồng thật.

### 6.2. Bảng đánh giá cần thiết theo trường

| Field đề xuất | Kết quả cần đạt | Có bắt buộc? | Thay thế ít dữ liệu hơn | Quyết định |
| --- | --- | --- | --- | --- |
| email | Gửi thư thông báo | Có thể cần khi gửi email | Relay/alias theo bối cảnh | Cho phép nếu điều kiện đạt |
| learner_name | Cá nhân hóa lời chào | Có thực sự cần? | “Chào bạn” | Loại nếu không cần |
| full_date_of_birth | Xác định trên ngưỡng tuổi | Thường quá chi tiết | eligible_age=true/false | Không gửi bản đầy đủ nếu chỉ cần ngưỡng |
| final_grade | Cấp giấy xác nhận hoàn thành | Tùy mẫu chứng nhận | passed=true khi đủ | Xem có cần điểm cụ thể |
| health_note | Gợi ý phòng thi phù hợp | Có thể quá mức | accommodation_code theo nhu cầu | Không gửi chẩn đoán nếu không cần |
| device_id | Gửi email giao dịch | Không phục vụ mục đích | Không có | Loại |
| exact_location | Gửi email giao dịch | Không | Không có | Loại |
| risk_score | Gửi thư nhắc lịch | Không | Không có | Loại |
| tenant_id | Chống nhầm đơn vị | Có thể cần cho routing | Token/định tuyến nội bộ | Đánh giá cách giảm tiết lộ |

**Cần thiết** không có nghĩa “có thể hữu ích cho bên nhận trong tương lai”. Mục đích mơ hồ như “nâng cao trải nghiệm” không đủ để cho phép một schema rộng không giới hạn.

## 7. Minh họa: chia sẻ hồ sơ nguyên khối và chỉ truyền DTO

Giả sử hệ thống có đối tượng nội bộ:

~~~json
{
  "learner_id": "u-041",
  "tenant_id": "school-a",
  "display_name": "Học viên thử",
  "email": "student041@example.invalid",
  "birth_date": "2000-07-18",
  "final_grade": 87,
  "completed": true,
  "support_note": "SYNTHETIC_SENSITIVE_NOTE",
  "device_fingerprint": "synthetic-device-01",
  "access_token": "FAKE_TOKEN_NOT_REAL",
  "marketing_choice": false,
  "internal_risk_segment": "support-needed"
}
~~~

### 7.1. Thiết kế sai

~~~javascript
// Ví dụ sai: dùng chung ORM object cho bên ngoài.
await emailVendor.send({
  template: "course_completed",
  customer: await learnerRepository.findById("u-041")
});
~~~

Tùy serialization và SDK, toàn bộ thuộc tính nội bộ có thể đến bên nhận. Việc vendor “chỉ dùng email” không chứng minh các trường còn lại không được chuyển.

### 7.2. Thiết kế ít dữ liệu hơn

~~~javascript
// Pseudocode: xây payload từ những trường đã được phê duyệt.
const payload = {
  destination: verifiedEmailAddress,
  templateId: "course_completed",
  templateValues: {
    courseLabel: approvedCourseLabel
  }
};

await authorizedEmailGateway.send(payload);
~~~

Giới hạn field tại **nguồn phát đi**; gateway kiểm tra strict schema và bên nhận. Không lấy toàn bộ profile rồi xóa vài cột bằng blacklist ngay trước gửi, vì schema nội bộ có thể đổi mà blacklist không theo kịp.

### 7.3. Điều kiện cần bổ sung

Đối tượng gửi ít dữ liệu không tự đủ. Phải kiểm tra **người nhận có đúng không, email gửi vì mục đích nào, loại thông báo có hợp lệ không, vendor có nhiệm vụ phù hợp và retention ra sao**.

## 8. Field allowlist là mặc định an toàn hơn blacklist

**Allowlist** nêu những trường được phép đi qua ranh giới; field mới không tự được chia sẻ. **Blacklist** chỉ cấm các trường đã biết; schema đổi có thể làm lộ trường mới.

| Thiết kế | Hành vi khi thêm health_note mới |
| --- | --- |
| “Lấy toàn bộ object trừ password” | Có thể gửi health_note |
| “Lấy mọi field bắt đầu bằng profile_” | Có thể gửi profile_health_note |
| Allowlist email, template_id | Field mới không tự vào payload |
| Strict vendor schema + runtime check | Phát hiện/loại hoặc chặn trường chưa duyệt |
| DTO theo mục đích + tests | Đảm bảo mỗi mục đích có projection riêng |

### 8.1. Không nhầm allowlist với kết luận cần thiết

Nếu allowlist chứa toàn bộ trường hồ sơ, nó vẫn hợp lệ về mặt định dạng kỹ thuật nhưng **không tối thiểu**. Field approval phải dựa trên tác vụ và điều kiện.

### 8.2. Không có trường “an toàn trong mọi ngữ cảnh”

Tên lớp, tên khóa học hoặc mã hỗ trợ có thể bộc lộ thông tin nhạy cảm khi ghép với danh tính. Cần xét **ngữ nghĩa và khả năng suy diễn**, không cho phép một field toàn hệ thống chỉ vì thường không nhạy cảm.

### 8.3. Chặn extra fields thay vì lặng lẽ forward

Có thể chọn **reject request có trường lạ** hoặc **strip ở ranh giới** tùy kiến trúc. Với dữ liệu nhạy cảm, chặn rõ và ghi sự kiện **không chứa giá trị** giúp phát hiện sai lệch. Nếu strip, phải xác nhận field bị loại **trước khi vào log, queue hoặc vendor** ở các điểm liên quan.

## 9. Chỉ gửi kết quả cần thiết thay vì dữ liệu nguồn

Một trong những kỹ thuật tốt nhất là **không tiết lộ thuộc tính gốc nếu bên nhận chỉ cần biết một kết luận**.

| Bên nhận muốn biết | Có thể thay cho | Lưu ý |
| --- | --- | --- |
| Người học có đủ tuổi tham gia không? | Ngày sinh đầy đủ | Phải kiểm tra điều kiện pháp lý và độ tin cậy |
| Đã hoàn thành khóa học? | Toàn bộ điểm và lịch học | Có thể chỉ gửi completed |
| Được giảm phí? | Thu nhập và hồ sơ chi tiết | Chỉ gửi eligibility nếu chính sách cho phép |
| Cần bố trí phụ đề? | Chẩn đoán y tế | Chỉ gửi yêu cầu hỗ trợ cần thiết |
| Số học viên hoàn thành | Từng tên/email | Tổng hợp có chống suy ngược nhóm nhỏ |
| Có quyền dùng tài nguyên? | Hồ sơ vai trò đầy đủ | Decision/claim ngắn hạn đúng scope |
| Cần nhắc học? | Toàn bộ hành vi từng click | Tín hiệu “nên nhắc” nếu thật sự phù hợp |

### 9.1. Kết quả tính toán vẫn có thể là dữ liệu cá nhân

Một cờ **eligible=false** hoặc **needs_accommodation=true** có thể tiết lộ đặc điểm, nhất là khi gắn với tên hoặc học viên. Giảm chi tiết **không tự biến dữ liệu thành vô danh**, và kết luận có thể gây tác động nếu bị dùng cho mục đích khác.

### 9.2. Tránh đưa quyết định nhạy cảm ra ngoài chỉ để giảm số cột

Nếu đối tác chỉ cần gửi tin nhắn “có kết quả”, có thể gửi template không chứa trạng thái “trượt kỳ thi”. Việc tối thiểu hóa cần xét **nội dung kết quả** chứ không chỉ số trường.

## 10. Giảm chi tiết, biến đổi, pseudonymization và anonymization

Các phương pháp có giá trị khác nhau:

- **Drop:** không truyền trường không cần thiết.
- **Projection:** chỉ lấy trường được phép từ nguồn.
- **Generalization:** dùng nhóm tuổi thay ngày sinh hoặc vùng thay GPS chính xác khi đủ.
- **Aggregation:** gửi thống kê có bảo vệ thay các bản ghi riêng lẻ.
- **Truncation:** bỏ bớt độ chính xác timestamp, vị trí, mã.
- **Masking:** che một phần dữ liệu cho người xem trong ngữ cảnh phù hợp.
- **Pseudonymization/giả danh:** thay định danh bằng mã nhưng còn khả năng liên kết theo thông tin bổ trợ; thường vẫn là dữ liệu cá nhân theo GDPR.
- **Tokenization:** dùng token hoặc alias giới hạn phạm vi với dịch vụ giải mã/đối chiếu được quản trị.
- **Anonymization:** làm cho dữ liệu không còn xác định hoặc nhận diện cá nhân theo tiêu chí pháp lý/khả năng nhận dạng phù hợp; cần đánh giá thực chất.
- **Selective disclosure/proof:** khi khả thi, chứng minh thuộc tính cần thiết mà không truyền nguồn đầy đủ.

### 10.1. Thứ tự ưu tiên

**Đừng thu/chia sẻ → chỉ gửi kết quả → giảm độ chi tiết → dùng mã thay định danh → hạn chế quyền và thời hạn → bảo vệ khi truyền/lưu**. Các biện pháp không loại trừ nhau; cần chọn theo tác vụ.

### 10.2. Hash email không mặc nhiên vô danh

~~~text
sha256(email) -> giá trị cố định có thể đối chiếu
~~~

Bên nhận có thể hash danh sách email mình có để khớp. Nếu cùng giá trị đi qua nhiều mục đích, nó tạo liên kết dài hạn. Đánh giá **khả năng đảo bằng từ điển, dữ liệu bổ trợ, phạm vi khóa/salt và tính cần thiết** trước khi coi là đã giảm rủi ro.

### 10.3. Mask trên màn hình khác mask trên backend

Nếu API gửi số điện thoại đầy đủ rồi CSS chỉ hiển thị **09******12**, dữ liệu đầy đủ vẫn đến client. Khi bên nhận không cần số đầy đủ, **server-side projection/masking** mới là lớp giảm tiết lộ cần xem.

## 11. Cần đồng thời hạn chế người, bản ghi và trường

Một schema có ba trường nhưng gửi **toàn bộ 100.000 học viên** cho một nhiệm vụ chỉ cần 20 người vẫn là chia sẻ quá mức.

### 11.1. Mô hình nhiều chiều

~~~text
Disclosure scope =
  approved subjects/records
  × approved fields
  × allowed purpose and action
  × authorized recipient
  × necessary precision
  × time window and frequency
  × approved transformations
~~~

Đây là biểu diễn khái niệm, không phải công thức pháp lý hay phép tính số lượng dữ liệu. Một thay đổi ở bất kỳ chiều nào có thể làm tăng hậu quả tiết lộ.

### 11.2. Ví dụ nhà cung cấp chứng chỉ

Chỉ người học đã đạt điều kiện trong đợt cấp; chỉ trường cần in trên chứng chỉ; chỉ kết quả đã xác minh; chỉ endpoint được duyệt; không tự thêm data science IDs hoặc hành vi click.

### 11.3. Batch size không thay giới hạn tổng

Một người có thể chia 50.000 dòng thành 100 lần gửi mỗi lần 500 dòng. Rate limit và số record mỗi request cần được đánh giá cùng **purpose-bound workload, tổng scope, hạn phê duyệt và bất thường theo thời gian**.

## 12. Thiết kế data contract theo từng mục đích và bên nhận

**Data contract** mô tả giao diện dữ liệu được phép: tên field, loại, ngữ nghĩa, mục đích, bên nhận, nguồn, điều kiện, độ chính xác, thời hạn và cách kiểm chứng.

~~~yaml
# Mẫu học tập, không phải cấu hình production đã được duyệt.
contract_id: vendor-email-course-reminder-v1
purpose_id: transactional_course_reminder
accountable_owner: learning_product_owner
recipient:
  role: processor_to_be_verified
  logical_destination: approved_email_service
allowed_subject_scope:
  - learners_due_for_approved_reminder
allowed_fields:
  email_address:
    reason: deliver_message
    source: verified_contact_preference
  template_id:
    reason: select_approved_template
  scheduled_time_label:
    reason: communicate_lesson_time
    precision: human_readable
forbidden_fields:
  - birth_date
  - grades
  - health_note
  - device_id
  - behavior_clickstream
  - authentication_token
  - internal_risk_score
nested_objects: deny_unlisted
unknown_fields: reject
conditions:
  - valid_workflow_and_purpose
  - recipient_verified_and_scoped
  - required_choice_or_other_legal_condition_evaluated
retention_at_recipient: governed_by_reviewed_agreement
rights_and_deletion: supported_by_vendor_process
release_tests:
  - exact_field_set
  - no_sensitive_values_in_url_or_headers
  - subject_scope
  - rejected_extra_fields
  - changed_contract_requires_review
review_triggers:
  - new_purpose
  - new_field
  - new_vendor_or_subprocessor
  - data_source_change
  - notice_or_law_change
~~~

### 12.1. Contract phải có owner và phiên bản

Nếu vendor thay API thêm field tùy chọn, **không tự đưa field mới vào payload** chỉ vì SDK đã hỗ trợ. Data owner và người có thẩm quyền privacy cần xem sự cần thiết và điều kiện trước khi đổi contract.

### 12.2. Contract của một vendor có thể có nhiều schema

**Gửi OTP, gửi biên nhận, gửi bản tin và gửi chứng chỉ** có mục đích và trường cần khác nhau. Dùng một DTO toàn cục cho mọi tình huống thường làm rộng quyền.

### 12.3. Không để contract trở thành “giấy phê duyệt tất cả”

Một contract đầy đủ kỹ thuật vẫn cần **đánh giá mục đích, điều kiện pháp lý, hợp đồng, minh bạch, địa điểm xử lý và rủi ro** theo hoạt động.

## 13. Architecture: giảm dữ liệu ngay trước ranh giới tiết lộ

~~~mermaid
flowchart TD
    A[Nguồn dữ liệu có phân loại] --> B[Use case/purpose đã đánh giá]
    B --> C[Recipient contract + scope]
    C --> D[Policy decision: subject, tenant, action]
    D --> E[Server-side projection/transform]
    E --> F[Strict schema validation]
    F --> G[Destination/credential control]
    G --> H[Bên nhận đã được duyệt]
    F --> I[Minimal evidence và audit]
    H --> J[Retention, rights, vendor follow-up]
    D -->|Không đủ điều kiện| X[Deny/review, không tiết lộ]
~~~

Kiểm soát quan trọng không nên chỉ nằm ở **frontend**, bởi nhân viên, SDK hoặc batch job có thể gọi API trực tiếp. Với các đường chia sẻ khác nhau, cần có **policy enforcement point** tại nơi thực tế gửi dữ liệu và điểm cuối nhận.

### 13.1. Bảo vệ ở cả nguồn và destination

- **Source:** chọn trường, làm giảm độ chính xác, cấm dữ liệu không cần.
- **Gateway:** chặn schema sai, scope/recipient sai, kiểm soát token.
- **Network:** mã hóa, xác thực điểm đến, kiểm soát header/URL.
- **Vendor:** cấu hình không auto-enrich ngoài phạm vi, hạn chế workspace/retention.
- **Audit:** ghi loại field, phiên bản, số lượng, recipient mà không tạo bản sao raw.
- **Lifecycle:** quản lý retention và xóa/hạn chế theo hợp đồng, luật, quyền.

### 13.2. Không dùng mã hóa để thay data minimization

Một trường sức khỏe thừa được truyền qua TLS vẫn là **đã chia sẻ cho endpoint nhận**. TLS bảo vệ khi truyền, không thay câu hỏi **bên nhận có cần biết trường đó không**.

## 14. API DTO: không serialize nguyên đối tượng ORM

Một nguyên tắc kỹ thuật có ích: **đối tượng dữ liệu nội bộ không phải hợp đồng dữ liệu gửi ra ngoài**.

### 14.1. Ví dụ pseudocode

~~~javascript
// Mô tả minh họa; policy thực phải được cấu hình và kiểm thử.
async function createVendorPayload(caseContext, learnerRef) {
  const decision = await policyEngine.authorize({
    principal: caseContext.servicePrincipal,
    action: "send_course_reminder",
    purpose: caseContext.purpose,
    recipient: caseContext.recipient,
    subject: learnerRef,
    tenant: caseContext.tenant
  });

  if (!decision.allowed) throw new Error("DISCLOSURE_DENIED");

  const contact = await contactRepository.getMinimalVerifiedContact({
    learnerRef,
    tenant: caseContext.tenant
  });

  const payload = {
    email_address: contact.emailAddress,
    template_id: caseContext.approvedTemplate,
    scheduled_time_label: caseContext.approvedTimeLabel
  };

  validateStrictly(payload, "vendor-email-course-reminder-v1");
  await disclosureAudit.recordMetadataOnly(caseContext, Object.keys(payload));
  return payload;
}
~~~

### 14.2. Vấn đề mass assignment

Trong Node, Java hoặc các framework khác, việc spread object hoặc tự động map tất cả property có thể thêm trường mới khi model nội bộ đổi. Thay vì:

~~~javascript
const payload = { ...learnerProfile, template_id: "reminder" };
~~~

hãy tạo payload từ **danh sách trường tường minh**.

### 14.3. Đừng lấy full record rồi lưu log trước khi lọc

Nếu service fetch toàn bộ hồ sơ, debug logger ghi object rồi projection mới thực hiện sau đó, trường thừa chưa đi tới vendor nhưng đã **tạo bản sao nội bộ**. Cần xem điểm truy xuất và logging, ưu tiên chọn đủ cột ngay từ query khi có thể.

## 15. SQL projection và column-level privileges

Khi use case chỉ cần địa chỉ thư và thời gian học:

~~~sql
-- Ví dụ học tập: chọn những cột cần cho use case.
SELECT
    c.email_address,
    r.approved_template_id,
    r.reminder_time_label
FROM approved_reminders AS r
JOIN learner_contacts AS c
  ON c.learner_ref = r.learner_ref
WHERE r.tenant_ref = :authorized_tenant
  AND r.case_ref = :approved_case
  AND r.status = 'approved';
~~~

### 15.1. Tránh SELECT *

~~~sql
-- Không phù hợp cho payload chia sẻ.
SELECT * FROM learner_profiles WHERE id = :learner_id;
~~~

Khi bảng thêm **support_notes** hoặc **health_information**, query dạng này làm tăng nguy cơ code vô tình xuất trường chưa duyệt.

### 15.2. Projection không đủ nếu thiếu row authorization

Chỉ lấy email vẫn có thể sai nếu lấy **email của học viên trường khác**. Cần binding tenant, subject, action và case/purpose.

### 15.3. Database view có thể hỗ trợ nhưng không thay policy hoàn chỉnh

View chỉ chứa cột tối thiểu giúp giảm quyền truy xuất, nhưng vẫn cần kiểm soát **ai được query, dữ liệu người nào, số bản ghi, lọc theo purpose, export, copy và downstream**.

## 16. Nested JSON, object arrays và thuộc tính khó kiểm tra

Một schema bên ngoài có thể cho phép field **user** hoặc **metadata** dạng object tự do. Đây là nơi các trường nhạy cảm dễ đi lạc.

~~~json
{
  "event": "course_completed",
  "user": {
    "id": "synthetic-user-041",
    "profile": {
      "email": "qa041@example.invalid",
      "health_note": "SYNTHETIC_PRIVATE_NOTE"
    }
  },
  "metadata": {
    "page_url": "/course/health-related-topic",
    "debug_context": {
      "authorization": "FAKE_TOKEN_NOT_REAL"
    }
  }
}
~~~

### 16.1. Không chỉ validate field cấp đầu

Một allowlist **event, user, metadata** nhưng cho phép object bất kỳ bên trong không giới hạn trường thực. Cần **schema đệ quy, giới hạn additionalProperties, array item schema và payload size**.

### 16.2. Unknown field phải có hành vi rõ

Tùy rủi ro và công nghệ, chọn **reject**, **strip-before-forward** hoặc **quarantine for review**; nhưng không gửi cả unknown object sang vendor “để debug”. Quarantine cần quyền hạn/retention và tránh ghi raw dữ liệu thừa.

### 16.3. Field động tạo lỗi governance

Các SDK thường có **custom_properties**. Nếu Product A tùy thêm **email**, Product B thêm **date_of_birth**, schema tổng thể vẫn là một field object nhưng payload ngày càng rộng. Cần registry của **event × purpose × property** với người duyệt và test.

## 17. Metadata, URL, header, cookie và bên nhận gián tiếp

Một request chỉ gửi **{"passed":true}** trong JSON vẫn có thể tiết lộ:

- User ID trong URL path.
- Email ở query string.
- Referrer chứa tên khóa học riêng tư.
- Cookie tracking hoặc visitor ID.
- IP và user agent tại máy chủ bên nhận.
- Authorization token do cấu hình forward header sai.
- X-User-Email/X-School-ID header.
- Trace baggage chứa tên hoặc nhóm học viên.
- File name chứa danh tính.

### 17.1. Tách giới hạn ở layer ứng dụng và mạng

**Payload contract** cần đi cùng **egress policy, URL/template policy, header sanitization, referrer settings và giới hạn cookies**. Những metadata bên nhận tự thấy từ kết nối không thể được loại đơn giản như một cột JSON; cần hiểu vai trò bên nhận và thiết kế đường truyền phù hợp.

### 17.2. Không đưa token vào log/ticket

Một bản HAR hoặc debug request có thể chứa session token thật. Khi kiểm thử, dùng tài khoản giả lập, giảm nhạy cảm, không gửi raw capture sang chat hoặc hệ thống quản trị không được phép.

### 17.3. CDN và embedded content

Một iframe hoặc video bên thứ ba có thể nhận IP, URL, cookie và hành vi mà backend nội bộ không nhìn thấy. Field minimization phải xét **direct-to-vendor data flows**, không chỉ các POST do server tạo.

## 18. Trường tự do, chat, ticket và dữ liệu người thứ ba

**Free text** là loại khó allowlist bằng tên field. Một field **message** có thể chứa số điện thoại, tình trạng sức khỏe, thông tin gia đình, tên bạn cùng lớp hoặc tài khoản bên thứ ba.

### 18.1. Rủi ro “allowlist tên trường nhưng không có nội dung”

Một processor chatbot được phép nhận **message** để trả lời câu hỏi học. Điều đó không tự cho phép gửi thêm **toàn bộ 12 tháng chat, các ticket support trước hoặc lịch sử sức khỏe**.

### 18.2. Thứ tự giảm tiết lộ

1. Xác định nhiệm vụ: cần **câu hỏi hiện tại** hay cả lịch sử?
2. Chọn những đoạn context thật sự liên quan.
3. Giới hạn người và tenant của dữ liệu context.
4. Loại token/secrets hoặc dữ liệu không liên quan khi hợp lý.
5. Đánh giá khả năng redaction nội dung người thứ ba.
6. Có chính sách với prompt, output và logs ở vendor.
7. Kiểm thử trường hợp edge: nội dung nhạy cảm, đa người và tài liệu đính kèm.

### 18.3. Redaction tự động có giới hạn

Regex phát hiện email có thể bỏ sót tên riêng, bối cảnh sức khỏe hoặc dữ liệu suy diễn. Không tuyên bố “đã ẩn danh” chỉ vì một bộ lọc không thấy PII. Với dữ liệu rủi ro cao, có thể cần review hoặc thiết kế không truyền nội dung tự do.

### 18.4. Dữ liệu về nhiều người trong một record

Một cuộc trò chuyện của A có thể nói về B. A yêu cầu export hoặc một giảng viên được xem ticket của A **không mặc nhiên cho quyền tiết lộ toàn bộ dữ liệu của B**. Cần đánh giá quyền và giới hạn hợp lệ theo luật.

## 19. Ảnh, PDF, tệp đính kèm và metadata không nhìn thấy

Một file được duyệt theo tiêu chí “chỉ có giấy chứng nhận” vẫn có thể chứa:

- EXIF GPS trong ảnh.
- Author/creator trong metadata tài liệu.
- Hidden slides/sheets, comments và tracked changes.
- Text layer dưới hình che đen.
- File nhúng hoặc link bên ngoài.
- Tên tệp có học viên/điểm số.
- OCR/preview tạo bản sao nội dung.
- Thumbnail chứa phần tài liệu bị cho là đã xóa.
- Macros/script không liên quan đến nội dung cần chia sẻ.

### 19.1. Không chỉ kiểm tra ảnh hiển thị

**Redaction thật** phải loại bỏ thông tin ở lớp văn bản/metadata/attachment theo khả năng công cụ và mục đích. Che bằng màu đen trên bản hiển thị không chắc loại được dữ liệu gốc.

### 19.2. File export cần contract khác JSON API

Xác định **định dạng, cột, worksheet, metadata, comment, tệp kèm, naming convention và đường giao**. Với dữ liệu nhạy cảm, test bằng file giả có dữ liệu thứ ba rồi kiểm tra bản xuất, không dùng hồ sơ học viên thật để tạo mẫu.

### 19.3. Không mặc định xóa toàn bộ metadata

Một số metadata có thể cần phục vụ tính toàn vẹn, chứng từ hoặc xác minh. Cần giữ **phần cần**, loại phần thừa và ghi rõ quyết định.

## 20. Webhook, event streaming và change data capture (CDC)

Chia sẻ có thể xảy ra **liên tục**, không chỉ một lần export.

### 20.1. Nguy cơ từ event payload mặc định

Một webhook **student.updated** có thể gửi toàn bộ user object mỗi khi một trường bất kỳ thay đổi. Đối tác chỉ cần biết **địa chỉ email đổi**, nhưng lại nhận học lực, ngày sinh và ghi chú hỗ trợ.

### 20.2. Thiết kế event theo mục đích

~~~json
{
  "event_type": "reminder_delivery_contact_changed",
  "contract_version": 2,
  "recipient_reference": "approved-contact-ref-041",
  "change_kind": "address_updated"
}
~~~

Nếu bên nhận thật sự cần email mới để gửi, có thể dùng **kênh riêng với field allowlist và xác thực endpoint**; không gửi toàn bộ profile qua một event dùng chung.

### 20.3. Tần suất chia sẻ cũng quan trọng

Một event chứa ít field nhưng phát mỗi giây trong thời gian dài có thể tạo hồ sơ hành vi chi tiết. Kiểm soát **sampling, trigger hợp lý, batch theo nhu cầu, TTL và tần suất**.

### 20.4. CDC có thể nhân bản mọi cột mới

Dùng **SELECT * CDC** hoặc replicate toàn bảng sang vendor/warehouse có nguy cơ tự đưa trường nhạy cảm mới. Phải xem **table/column selection, transforms, schema change gate, consumer policy và inventory**.

### 20.5. Replay và dead-letter

Event đã chia sẻ có thể nằm ở queue, dead-letter hoặc được phát lại sau khi quyền/purpose thay đổi. Cần quy tắc rõ cho **trạng thái xử lý và retention** theo luật, không mặc định một lần approval cho phép replay mãi mãi.

## 21. SDK analytics và session replay: chia sẻ không đi qua API nội bộ

Một SDK được nhúng trực tiếp trong web/mobile có thể gửi dữ liệu tới nhà cung cấp mà server chính **không nhìn thấy**.

### 21.1. Cần kiểm tra

- SDK auto-collect những thuộc tính nào?
- Có gửi page URL chứa tham số cá nhân không?
- Có gắn user ID/email vào event tùy chọn không?
- Có thu form input, session replay, crash context hay device ID?
- SDK khởi tạo khi nào và theo điều kiện/purpose nào?
- Có gửi event offline/ở background?
- SDK tự thêm metadata gì?
- Có thể tắt auto-enrichment, capture nhạy cảm và destinations không?
- Có processor/subprocessor nào khác?
- Cấu hình production có khác staging không?

### 21.2. Bảo vệ ngay tại event producer

Không gửi raw profile rồi kỳ vọng analytics console đã filter. Dùng **event/property registry, opt-in theo điều kiện khi cần, allowlist từng event, masking thật và test network đa trạng thái**.

### 21.3. Mục đích khác nhau không nên chung event

Event phục vụ **khôi phục tiến độ học** không tự được phát tới SDK marketing. Cùng tên **lesson_completed** có thể đi tới các destination khác nhau; mỗi destination cần contract và điều kiện riêng.

## 22. Giới hạn trường khi xuất báo cáo, CSV, BI và spreadsheet

Một báo cáo được tải bởi trường học hoặc đối tác có thể vô tình có **cột ẩn, tab phụ, raw data sheets, comments hoặc metadata người tạo**.

### 22.1. Workflow xuất dữ liệu

~~~mermaid
flowchart TD
    A[Đề nghị báo cáo] --> B[Purpose/recipient/subject scope]
    B --> C[Đánh giá có thể tổng hợp?]
    C --> D[Field allowlist và row filters]
    D --> E[Server-side export generation]
    E --> F[File schema/metadata scan]
    F --> G[Review theo rủi ro]
    G --> H[Secure delivery + expiry]
    H --> I[Audit tối thiểu + cleanup]
~~~

### 22.2. Các bước kiểm tra CSV

- Header chỉ có cột được duyệt.
- Không có hàng ngoài subject/tenant/khoảng thời gian.
- Không có cột thừa dạng **Unnamed**, debug hoặc internal ID.
- Free-text không chứa dữ liệu người khác ngoài phạm vi.
- Không đưa vào CSV token, query parameter hoặc dữ liệu từ field ẩn.
- Có quy tắc chống **CSV formula injection** khi nội dung người dùng bắt đầu bằng dấu kích hoạt công thức trong công cụ bảng tính.
- Kênh giao và quyền tải phù hợp, link hết hạn và có cleanup.

### 22.3. Các bước kiểm tra XLSX/PDF

- Các sheet ẩn và very hidden.
- Named ranges, comments, hyperlinks, document properties.
- Dữ liệu nguồn cho pivot/cache/embedded charts khi định dạng áp dụng.
- Các object/attachment nhúng.
- Metadata tác giả và đường dẫn nội bộ.
- Text layer dưới redaction, annotations.
- Temporary file trên máy người xuất.

### 22.4. Xuất ít cột nhưng chứa ID định danh vẫn có nguy cơ

Một báo cáo có **learner_id, score** không trực tiếp có tên, nhưng bên nhận là trường học có thể nối với danh sách học viên. Xác định khả năng **liên kết và mục đích**; không tuyên bố đã vô danh chỉ vì bỏ email.

## 23. GraphQL, REST và lỗi trả thừa thuộc tính

Trong REST/GraphQL, frontend có thể chỉ hiển thị một vài field nhưng backend trả cả object.

### 23.1. Server-side projection

Không dùng frontend CSS hoặc component filtering để quyết định quyền. API cần trả **DTO đã được lọc** theo principal, role, purpose, tenant và use case.

### 23.2. GraphQL field selection không thay authorization

Client có thể tự yêu cầu field khác qua query hoặc nested resolver; phải enforce **field-level policy và object-level scope** cho cả nested relationship.

### 23.3. API version và backward compatibility

Một vendor cũ có thể kỳ vọng field không còn cần; không được giữ trường nhạy cảm chỉ vì “khỏi phá tích hợp” mà không xem phương án contract mới, migration và trách nhiệm. Cần **versioning và lộ trình thay đổi**.

### 23.4. Debug response là đường lộ dữ liệu

Error payload, trace ID kèm full object, stacktrace hoặc verbose diagnostics có thể làm lộ trường ngoài contract ngay cả khi response thành công đúng allowlist. Test cả **đường lỗi, 4xx/5xx, pagination và retries**.

## 24. Giới hạn trường cho AI, chatbot và hệ thống gợi ý

Dùng nhà cung cấp model hoặc hệ thống AI có thể là một hình thức chia sẻ/tham gia xử lý dữ liệu cá nhân tùy luồng và vai trò.

### 24.1. Bắt đầu từ câu hỏi AI cần giải quyết

Ví dụ: người học hỏi **“Bài nào tôi nên học tiếp?”**. Hệ thống có thể chỉ cần **bài vừa hoàn thành, mục tiêu học đã chọn và danh sách bài khả dụng**. Thường không cần gửi cho model **email, số điện thoại, thông tin sức khỏe, tất cả chat hỗ trợ hoặc lịch sử thanh toán**.

### 24.2. Kiến trúc RAG giảm dữ liệu

~~~mermaid
flowchart TD
    A[Người học có danh tính xác thực] --> B[AuthZ: subject/tenant/purpose]
    B --> C[Retrieve tài liệu được phép]
    C --> D[Chọn context cần thiết]
    D --> E[Loại metadata/secret thừa]
    E --> F[Prompt/schema được phê duyệt]
    F --> G[Model provider hoặc model nội bộ]
    G --> H[Kiểm soát output và lưu theo purpose]
    H --> I[Người dùng có quyền]
~~~

### 24.3. Không lọc sau khi dữ liệu đã gửi model

Nếu hệ thống tải tất cả tài liệu riêng tư, gửi vào prompt rồi chỉ che nội dung ở output, việc chia sẻ cho model/provider **đã xảy ra**. Cần **authorization trước retrieval, chọn context trước prompt và giới hạn logging vendor**.

### 24.4. Embedding và feature cũng cần kiểm soát

Một embedding có thể mang thông tin về nội dung nguồn và bị liên kết với người. Một nhãn **dropout_risk** hay **needs_support** có thể ảnh hưởng quyền, phân loại và hậu quả. Không bỏ qua vì “chỉ là vector” hoặc “chỉ có ba số”.

### 24.5. Model training là mục đích riêng cần xem

Gửi câu hỏi để tạo câu trả lời ngay **khác với** dùng nội dung để huấn luyện/cải tiến mô hình. Cần kiểm tra hợp đồng, cấu hình, căn cứ/điều kiện, retention và quyền, không giả định mọi nhà cung cấp có một mô hình xử lý giống nhau.

## 25. Truy cập thay vì chuyển bản sao: có lúc an toàn hơn nhưng không tự động

Có hai cách đáp ứng nhu cầu bên nhận:

1. **Push/export:** tổ chức gửi một bản dữ liệu sang hệ thống bên nhận.
2. **Controlled access:** bên nhận truy vấn một giao diện cho đúng dữ liệu và khoảng thời gian được phép.

Một API có **authorization theo request, field filtering, scope và audit** có thể giảm bản sao tồn tại lâu ở bên nhận. Nhưng API cũng có thể bị gọi liên tục để lấy toàn bộ dữ liệu; do đó cần **quota, giới hạn subject, hành động và purpose**, không coi “không có file xuất” nghĩa là không có tiết lộ.

### 25.1. Khi dùng controlled access

Ví dụ đối tác chỉ cần xác minh “chứng chỉ hợp lệ hay không” tại thời điểm tra cứu. Một API trả **valid=true/false** theo quyền và rate limit có thể phù hợp hơn gửi danh sách đầy đủ tên, email, ngày sinh, điểm số của mọi người học.

### 25.2. Cần bảo vệ chống suy luận qua truy vấn

Nếu API nhận ID bất kỳ và trả valid=false/true, bên gọi có thể quét ID để suy đoán ai đã hoàn thành khóa. Cần **xác minh thẩm quyền hỏi, giới hạn trường và truy vấn, kiểm soát lỗi và tác động từ đáp án**.

### 25.3. API không kiểm soát bản sao đã nhận

Bên nhận có thể lưu response của API. Cần xem **hợp đồng, mục đích, retention, audit và khả năng thực hiện quyền**, không chỉ bảo mật endpoint của bên gửi.

## 26. Nơi nhận và nơi lưu tiếp theo: field minimization xuyên chuỗi

Sơ đồ chia sẻ thường dài hơn một mũi tên.

~~~mermaid
flowchart TD
    A[Nguồn dữ liệu cá nhân] --> B[Projection và policy gate]
    B --> C[Recipient API/SDK]
    C --> D[Recipient operational DB]
    C --> E[Recipient logs/analytics]
    D --> F[Subprocessor]
    D --> G[Backup/archive]
    D --> H[Derived segmentation/AI]
    E --> I[Audit/monitoring]
    F --> J[Downstream retention/rights]
    G --> J
    H --> J
~~~

Một payload tối thiểu ở điểm gửi không tự bảo đảm dữ liệu không bị **bổ sung, kết hợp hoặc dùng cho mục đích mới** bên nhận. Trách nhiệm và khả năng kiểm soát phụ thuộc vai trò pháp lý của các bên và điều kiện xử lý.

### 26.1. Câu hỏi với processor

- Có lưu toàn bộ request body trong log không?
- Có tự bổ sung IP, user agent, ID hoặc dữ liệu từ kho riêng không?
- Có subprocessor nào nhận cùng dữ liệu?
- Dữ liệu có được chuyển ra vùng/khu vực khác không?
- Có dùng dữ liệu cho cải thiện dịch vụ/training ngoài chỉ dẫn không?
- Có cách giới hạn trường ngay trong cấu hình vendor?
- Có cơ chế xóa/hạn chế và hỗ trợ DSAR theo hợp đồng không?
- Bản backup tồn tại và được khôi phục như thế nào?

### 26.2. Với controller độc lập

Không tự coi tổ chức còn quyền ra lệnh xóa mọi bản sao sau khi đã chuyển dữ liệu cho controller độc lập. Cần phân tích mục đích, trách nhiệm, thỏa thuận và nghĩa vụ của từng bên; giới hạn tiết lộ **ngay từ đầu** càng quan trọng.

## 27. Chuyển dữ liệu qua biên giới và trường dữ liệu cần thiết

Trường được gửi có thể ảnh hưởng rủi ro chuyển quốc tế: email/ID có thể cho phép liên kết, trong khi thống kê tổng hợp an toàn hơn có thể giảm tác động. Nhưng vấn đề chuyển dữ liệu không chỉ là danh sách field.

### 27.1. Từng bước cần xem

1. Bên nhận và **vị trí thực tế** của lưu trữ, truy cập, hỗ trợ và subprocessor.
2. Vai trò controller/processor của từng hoạt động.
3. Loại dữ liệu, khả năng nhận dạng và mức nhạy cảm.
4. Điều kiện pháp lý và cơ chế chuyển dữ liệu áp dụng.
5. Phạm vi bên nhận cần cho mục đích.
6. Mã hóa, quản lý khóa, kiểm soát truy cập và audit.
7. Retention, quyền của chủ thể và cách phối hợp.
8. Biện pháp giảm dữ liệu hoặc thay phương thức xử lý.

### 27.2. Không suy vị trí lưu từ hostname

Một endpoint thuộc miền của tổ chức có thể được chuyển qua processor ở khu vực khác, và một domain quốc tế không cho biết toàn bộ nơi lưu. Cần **đối chiếu kiến trúc, hợp đồng, cấu hình thực tế**, không chỉ network tab.

### 27.3. Không coi pseudonymization là phép miễn trừ tự động

Nếu có khóa liên kết hoặc bên nhận có dữ liệu bổ trợ, thông tin vẫn có thể là dữ liệu cá nhân. Những nghĩa vụ về chuyển dữ liệu và bảo vệ có thể tiếp tục áp dụng.

## 28. Đồng ý, phản đối và giới hạn theo mục đích khi chia sẻ

Khi việc chia sẻ dựa trên một điều kiện như **đồng ý hợp lệ** trong trường hợp áp dụng, hệ thống phải kiểm tra điều kiện đó trước hành động tương ứng.

### 28.1. Không dùng một biến consent_all

~~~text
core_transactional_email       -> purpose/condition riêng
optional_marketing             -> purpose/condition riêng
optional_analytics             -> purpose/condition riêng
optional_recommendation        -> purpose/condition riêng
security_incident_operations   -> purpose/condition riêng
~~~

Một người từ chối marketing không mặc nhiên làm gián đoạn thông báo hệ thống cần thiết theo căn cứ khác; ngược lại, quyền gửi thông báo giao dịch **không cho phép** chia sẻ email cho quảng cáo tùy chọn.

### 28.2. Trước khi gửi, hỏi điều kiện của mục đích hiện hành

~~~text
verify(subject, purpose, recipient, action, current_state):
    check_purpose_and_lawful_condition_review()
    check_recipient_scope()
    check_data_fields_approved_for_purpose()
    check_subject_or_category_restrictions()
    check_current_required_choice_when_applicable()
    check_release_version_and_time_constraints()
    return bounded_authorization_or_deny
~~~

Ví dụ minh họa không xác định đâu là căn cứ phù hợp cho tổ chức. **Consent ledger** không thay đánh giá mục đích và tính hợp lệ của sự đồng ý.

### 28.3. Queue trễ và thay đổi lựa chọn

Một webhook đã được xếp hàng nhưng chưa gửi có thể đến lúc người học **rút lựa chọn**, thay đổi mục đích hoặc xóa tài khoản. Cần quy tắc xử lý replay/queued event theo pháp luật và hợp đồng, **kiểm tra điều kiện ở consumer/send time** trong những luồng cần, không tự coi approval tạo event là phép gửi bất kể lúc nào.

### 28.4. Lựa chọn không sửa được dữ liệu đã gửi

Rút đồng ý có thể tác động đến xử lý tương lai theo luật, nhưng bản sao đã được chuyển trước đó cần đánh giá và thực hiện các nghĩa vụ liên quan riêng. Không hứa mọi bản sao trên mọi bên nhận tự động biến mất ngay nếu không có bằng chứng và điều kiện pháp lý.

## 29. Quyền của chủ thể khi dữ liệu đã được chia sẻ

Quy trình quyền riêng tư có thể cần biết **đã chia sẻ trường nào, cho ai, khi nào và dưới mục đích nào** để xử lý quyền truy cập, xóa, sửa hoặc hạn chế theo điều kiện áp dụng.

### 29.1. Disclosure inventory theo mục đích

| Trường quản trị | Vì sao cần |
| --- | --- |
| Purpose ID | Xác định lý do chia sẻ |
| Recipient/entity | Biết ai nhận và vai trò |
| Contract version | Biết tập trường đã được duyệt |
| Data categories | Biết nhóm dữ liệu liên quan |
| Subject scope | Biết cá nhân hoặc nhóm bị ảnh hưởng |
| Timestamp/period | Phân biệt phiên bản và thời kỳ |
| Delivery method | API, batch, webhook, SDK, file |
| Retention/deletion | Theo dõi vòng đời ở bên nhận |
| Rights contact/process | Điều phối yêu cầu theo vai trò |
| Evidence reference | Chứng minh bằng metadata tối thiểu |

### 29.2. Không tạo disclosure inventory chứa toàn bộ payload

Để chứng minh **đã gửi email + template_id** thường không cần lưu cả nội dung hồ sơ người học trong sổ kiểm toán. Có thể lưu **case/contract ID, field names, subject references được bảo vệ, destination và kết quả**, với quyền, retention và mức chính xác phù hợp.

### 29.3. DSAR và dữ liệu của người thứ ba

Một yêu cầu truy cập có thể đòi bản sao dữ liệu liên quan chủ thể, nhưng không mặc nhiên cho phép tiết lộ mọi thông tin người khác trong cùng tài liệu. Cần xem **ngoại lệ hợp lệ, quyền của người khác, redaction và yêu cầu pháp lý**; không tùy tiện từ chối toàn bộ vì có một đoạn của người thứ ba.

### 29.4. Minh bạch về bên nhận

Một privacy notice có thể cần mô tả những nhóm bên nhận/hoạt động xử lý theo luật. Nhưng **đăng thông báo** không thay điều kiện xử lý, và một thông báo đúng năm ngoái có thể không còn phản ánh SDK/vendor mới. Field minimization hỗ trợ duy trì sự phù hợp giữa mô tả và hành vi.

## 30. Retention và xóa sau khi chia sẻ

Một bản sao đã gửi có thể còn tại:

- Hệ thống chính của bên nhận.
- Hàng đợi retry và dead-letter.
- Log API/webhook.
- Kho backup, archive, snapshot.
- Dữ liệu phân tích, mô hình, feature store.
- Export gửi qua email hoặc lưu ở máy nhân viên.
- Cơ chế session replay và error tracking.
- Hệ thống của subprocessor.

### 30.1. Liên kết trường dữ liệu với vòng đời

Không chỉ định nghĩa **allowed_fields**, cần định nghĩa **retention/purpose, cleanup, quyền truy cập, dữ liệu dẫn xuất và quy trình xóa/hạn chế**. Một nhà cung cấp có thể được phép nhận email để gửi thư, nhưng không mặc nhiên cần giữ email vĩnh viễn sau khi hoạt động hoàn tất.

### 30.2. Xử lý khi có nghĩa vụ giữ hợp lệ

Có trường hợp dữ liệu cần được giữ theo nghĩa vụ pháp lý, tranh chấp hoặc ngoại lệ. Khi đó cần giới hạn **mục đích và quyền sử dụng**; không nên vì còn lưu mà tiếp tục dùng cho mọi hoạt động mới.

### 30.3. Kiểm chứng xóa

Một callback **deleted=true** có thể chỉ phản ánh database chính. Cần xác định scope, nơi lưu, nghĩa vụ vendor, bản sao và khả năng phục hồi; không hứa xóa vĩnh viễn mọi bản sao nếu không có điều kiện/bằng chứng.

### 30.4. Tối thiểu hóa ngay từ đầu giúp giảm nợ xóa

Nếu chưa từng gửi ghi chú sức khỏe cho email vendor, tổ chức không cần xử lý một bản sao sức khỏe nằm trong log của vendor đó. **Phòng ngừa chia sẻ thừa thường tốt hơn chạy theo xóa sau sự cố.**

## 31. Phê duyệt theo rủi ro và Separation of Duties

Không cần hai chữ ký cho mọi response API tự phục vụ. Nhưng chia sẻ mới, nhạy cảm, khó thu hồi hoặc quy mô lớn có thể cần **maker–checker và review chuyên môn**.

### 31.1. Ma trận phê duyệt minh họa

| Trường hợp | Rủi ro chính | Kiểm soát gợi ý |
| --- | --- | --- |
| Người học tự xem một số trường hồ sơ của mình | Sai subject/session | Xác thực, backend authorization, field projection |
| API giao dịch theo contract đã duyệt | Schema drift | Contract, tests, monitoring; không duyệt tay từng request |
| Đổi template thêm biến nhạy cảm | Tiết lộ nội dung | Purpose/field review, gate trước phát hành |
| Export nhiều học viên cho trường | Vượt tenant và trường dữ liệu | Người phê duyệt có thẩm quyền, independent verification theo rủi ro |
| Vendor mới nhận dữ liệu nhạy cảm | Khó kiểm soát bản sao | Legal/privacy/security/data owner review và phê duyệt phù hợp |
| Đổi từ thống kê sang danh sách cá nhân | Re-identification, mục đích khác | Đánh giá lại căn cứ, necessity, notice và PIA/DPIA khi cần |
| Khẩn cấp dừng đường chia sẻ bị lộ | Chậm containment | Quyền khẩn cấp giới hạn, audit và hậu kiểm |

### 31.2. Các vai trò cần phân biệt

- **Requester:** nêu mục tiêu chia sẻ.
- **Data/business owner:** xác định phạm vi cần và quyết định trong thẩm quyền.
- **Privacy/legal/DPO phù hợp:** tư vấn/đánh giá căn cứ, quyền, nghĩa vụ và rủi ro.
- **Security/IAM:** kiểm tra kênh, quyền, secrets, audit.
- **Developer/operator:** xây và chạy dữ liệu đúng contract.
- **Independent reviewer/auditor:** kiểm tra bằng chứng và khả năng bypass.

Không tự gán **DPO là người quyết định mọi mục đích/chia sẻ**. Trong bối cảnh GDPR, phải lưu ý vai trò và tính độc lập của DPO, bao gồm tránh xung đột lợi ích theo Điều 38–39 khi áp dụng.

### 31.3. Chống self-approval

Người tạo một yêu cầu xuất dữ liệu nhiều người không nên tự phê duyệt chính yêu cầu bị quy định cần reviewer độc lập, sau đó tự thay recipient và xóa audit. Hệ thống cần ràng buộc **requester, approver, approval version, scope, executor và người nhận**.

## 32. Data sharing approval phải khóa nội dung được duyệt

Một người phê duyệt “gửi email và trạng thái hoàn thành cho vendor A” không có nghĩa một kỹ sư được tự thêm **điểm, ngày sinh và nhãn rủi ro** vào payload.

### 32.1. Những thông số phải gắn với approval

~~~yaml
sharing_case_id: case-example-041
purpose_id: approved_certificate_check
recipient_id: approved_partner_a
action: verify_certificate
tenant_scope: school-a
subject_scope: exact_requested_verified_subject
allowed_output:
  - certificate_valid
  - approved_issue_date_if_needed
forbidden_output:
  - birth_date
  - health_notes
  - complete_grades
  - marketing_profile
approval:
  version: 7
  expires: governed_by_case_policy
execution:
  policy_version_must_match: true
  no_recipient_or_field_extension: true
verification:
  response_schema_and_delivery_channel: required
audit:
  store_metadata_not_raw_profile: true
~~~

Đây là mẫu học tập, chưa phải phiếu phê duyệt thật. Các placeholder phải được hoàn thiện và phản ánh trong backend.

### 32.2. Bất biến thực thi

~~~text
execution.recipient == approval.recipient
execution.purpose == approval.purpose
execution.subject_scope subset_of approval.subject_scope
execution.fields subset_of approval.allowed_fields
execution.tenant == approval.tenant
execution.contract_version == approval.contract_version
execution.valid_at_execution_time == true
~~~

Nếu thiếu một điều kiện bắt buộc, **không được tự mở rộng phạm vi để “hoàn thành công việc”**. Cần báo lỗi hoặc đi qua review phù hợp.

### 32.3. Phê duyệt email không bằng phê duyệt cả tệp đính kèm

Nội dung template, attachment, metadata và link phải nằm trong scope. Một attachment mới có thể làm tăng nhóm dữ liệu dù danh sách JSON variables không đổi.

## 33. Kiểm soát bằng chính sách theo vai trò, thuộc tính và mục đích

Một bộ điều kiện kỹ thuật thường cần xét:

- **Principal:** người/service nào gửi?
- **Action:** share, disclose, export, sync, publish?
- **Subject/tenant:** dữ liệu của ai, tổ chức nào?
- **Purpose:** mục đích xử lý đã được duyệt?
- **Recipient:** bên nhận nào và vai trò gì?
- **Data classification:** ordinary, sensitive, third-party?
- **Field set:** được phép chia sẻ những thuộc tính nào?
- **Context:** case, thời hạn, sự lựa chọn, approval và mức xác thực?
- **Obligations:** redact, aggregate, log, expire, notify hoặc require review?

### 33.1. Không dùng role “vendor_read_all” cho mọi trường hợp

Một service account gửi email chỉ cần **send_reminder**. Một service xác minh chứng chỉ chỉ cần **check_certificate**. Hai API keys nên khác scope, không cùng một quyền xem toàn bộ profile để thuận tiện.

### 33.2. Service account cũng phải có subject/tenant scope

Không chỉ người dùng mới có khả năng truy cập sai. Batch job có tài khoản admin có thể lấy dữ liệu của nhiều tenant rồi gửi chung. Kiểm tra quyền và scope ở **source query, queue, transformation và destination**.

### 33.3. Policy không nên tin purpose tự khai từ client

Header **X-Purpose: research** không đủ để bỏ giới hạn field. Purpose phải gắn vào **chức năng, contract, workflow và nguồn authority** tin cậy.

### 33.4. Fail closed với dữ liệu nhạy cảm

Nếu không tải được contract, classification hoặc approval, một tác vụ chia sẻ rủi ro cao nên **dừng hoặc yêu cầu review**, không tự gửi full object để tránh gián đoạn. Cần cơ chế phục hồi/SLA và đường khẩn cấp có kiểm soát.

## 34. Làm sao chứng minh chỉ những field được duyệt đã tới bên nhận?

Một contract được ký không là bằng chứng đủ. Phải kiểm tra **payload ở mọi điểm có ý nghĩa**:

~~~mermaid
flowchart LR
    A[Data contract] --> B[Producer payload]
    B --> C[Gateway/serializer]
    C --> D[Network egress]
    D --> E[Vendor ingress]
    E --> F[Vendor stored/forwarded representation]
    A --> G[Schema tests]
    G --> B
    C --> H[Policy logs]
    D --> I[Network tests]
    E --> J[Vendor checks]
~~~

### 34.1. Đọc kết quả đúng phạm vi

- **Unit test:** DTO builder chỉ xuất field allowlist.
- **Integration test:** gateway reject additionalProperties.
- **Network test:** request thật không mang field/metadata bị cấm.
- **Vendor test:** workspace thử nhận đúng contract và không auto-capture thừa.
- **Runtime test:** luồng đang chạy trên build/config xác định vẫn khớp.
- **Lifecycle test:** retention và bản sao tuân phạm vi.

### 34.2. Không thấy trong frontend network chưa đủ

Nếu backend gọi vendor server-to-server, DevTools trình duyệt không thấy request đó. Cần xem **server egress, connector logs có kiểm soát, vendor ingress và data-flow thực tế**.

### 34.3. Không nhận “payload được mã hóa” là lý do bỏ qua test

Có thể kiểm tra **trước khi mã hóa hoặc tại endpoint thử được phép** bằng dữ liệu tổng hợp, xác minh schema, không cần giải mã hoặc can thiệp các luồng ngoài quyền.

## 35. Negative testing: cố tình thêm trường bị cấm

Kiểm thử privacy cần chứng minh hệ thống **từ chối những thuộc tính sai**, không chỉ thành công khi payload đúng.

### 35.1. Kịch bản từ chối trường ngoài contract

~~~gherkin
Feature: Strict field allowlist for email vendor

Scenario: A new sensitive property appears in an internal profile
  Given an approved email vendor contract allows only address and template
  And a synthetic learner profile includes health_note
  When the course reminder is sent
  Then health_note is not sent, logged, queued or included in attachments
  And the vendor receives only fields allowed by the approved schema
  And sending ordinary reminders remains functional
~~~

### 35.2. Kịch bản nested field

~~~gherkin
Scenario: Unknown nested property is rejected
  Given the approved event schema has metadata.course_code only
  When the producer adds metadata.debug.personal_email
  Then the producer or egress gate blocks the unapproved property
  And the result is observable without recording its raw value
~~~

### 35.3. Kịch bản recipient bị đổi

~~~gherkin
Scenario: Changing the recipient invalidates bounded approval
  Given export case version 3 approves recipient A and fields X,Y
  When the executor changes recipient to B
  Then the existing approval cannot authorize delivery to B
  And the request follows reassessment or denial according to policy
~~~

### 35.4. Kiểm tra cả lỗi hệ thống

Một endpoint có thể trả lỗi rồi tự đính kèm **full profile trong error diagnostics**. Test **4xx, 5xx, retry, batch partial failure, tracing và dead-letter**.

## 36. Ma trận test mẫu: field-level disclosure

| ID | Tình huống | Vị trí kiểm tra | Kết quả mong đợi |
| --- | --- | --- | --- |
| SHF-01 | Vendor email nhận reminder | DTO/network/vendor | Chỉ trường đã duyệt |
| SHF-02 | Thêm health_note vào ORM | Producer/gateway | Không tự vào payload |
| SHF-03 | Thêm nested debug_data | Schema validator | Bị reject/loại trước egress |
| SHF-04 | Email nằm trong URL query | Network/log | Không gửi ngoài contract |
| SHF-05 | Authorization header bị forward | Gateway/vendor | Không chuyển secret |
| SHF-06 | Session replay trên form nhạy cảm | SDK/network | Không thu trường cấm ngoài điều kiện |
| SHF-07 | Trường mới trong analytics event | CI/network | Kích hoạt review, chặn chưa duyệt |
| SHF-08 | Chia sẻ dữ liệu của tenant khác | API/ETL | DENY, không gửi ngoài scope |
| SHF-09 | Export CSV có cột ẩn | Generated file | Không có cột/vùng ngoài allowlist |
| SHF-10 | XLSX chứa hidden sheet | File inspection | Không có dữ liệu thừa |
| SHF-11 | PDF redaction che nhưng còn text | File content | Loại lớp chứa dữ liệu cấm |
| SHF-12 | Ảnh có EXIF GPS | File metadata | Loại hoặc giảm theo contract |
| SHF-13 | Lệnh BI lấy raw rows khi chỉ cần tổng hợp | Warehouse/export | Truy vấn/scope được giới hạn |
| SHF-14 | Kết quả tổng hợp nhóm một người | Analytics/report | Có đánh giá suy ngược |
| SHF-15 | Dùng hash email thay email | Partner matching | Không tự coi là vô danh/được phép |
| SHF-16 | Queue replay sau purpose change | Consumer/egress | Điều kiện hiện hành được kiểm tra |
| SHF-17 | Vendor SDK auto-enrichment | Network/vendor | Không vượt contract sau review |
| SHF-18 | RAG đưa tài liệu người B vào prompt A | Retrieval/model request | Chặn trước khi chia sẻ |
| SHF-19 | DSAR export có dữ liệu người thứ ba | Export/review | Xử lý theo quyền/ngoại lệ và redaction |
| SHF-20 | Approval hết hạn | Export job | Không dùng approval cũ |
| SHF-21 | Approver đổi field sau khi duyệt | Workflow | Phiên bản cũ mất hiệu lực |
| SHF-22 | Bulk export chia thành yêu cầu nhỏ | Usage monitoring | Phát hiện vượt scope tổng |
| SHF-23 | Service token vượt mục đích | Vendor adapter | DENY |
| SHF-24 | Khi vendor nâng API version | Contract/release | Không tự thêm field |
| SHF-25 | Request body bị ghi vào log | Observability | Không lưu raw dữ liệu bị cấm |
| SHF-26 | Export file tạm hết hạn | Storage/cleanup | Xử lý theo lịch đã duyệt |
| SHF-27 | Backup restore phục hồi record đã xóa | Lifecycle/reconciliation | Không tái hoạt động ngoài điều kiện |
| SHF-28 | Người dùng rút lựa chọn có ảnh hưởng | Event/recipient | Dừng hoạt động theo điều kiện luật |
| SHF-29 | Vendor gửi dữ liệu cho subprocessor mới | Vendor governance | Chỉ theo điều kiện được đánh giá |
| SHF-30 | User tự tải hồ sơ cơ bản | Self-service API | Chỉ dữ liệu đúng subject, không overexpose |

Các test được chạy bằng **tài khoản/dữ liệu giả lập**, trong môi trường và các endpoint được phép. Không thử truy cập dữ liệu người thật của tenant khác để “chứng minh” lỗi.

## 37. Kiểm thử tự động: đối chiếu tập field được duyệt

### 37.1. Pseudocode kiểm tra field paths

~~~javascript
// Logic minh họa, không được dùng trực tiếp mà chưa hoàn thiện parser.
const approved = new Set([
  "email_address",
  "template_id",
  "scheduled_time_label"
]);

function assertApprovedPayload(payload) {
  const observed = collectLeafFieldPathsRecursively(payload);

  const unexpected = observed.filter(path => !approved.has(path));
  if (unexpected.length > 0) {
    throw new Error("FIELD_ALLOWLIST_VIOLATION");
  }
  return true;
}
~~~

Hàm **collectLeafFieldPathsRecursively** phải xử lý array, object lồng, null, dynamic keys và cyclic references theo môi trường. Test ngoài ra phải kiểm tra **đúng giá trị, người nhận, scope, metadata, serialization và nội dung tệp**.

### 37.2. Vì sao so tên field không đủ?

Field **note** có thể chứa dữ liệu sức khỏe. Field **external_user_id** có thể là định danh toàn cục; field **course_title** có thể bộc lộ sở thích nhạy cảm. Cần **semantic review và thử nội dung** với marker giả lập.

### 37.3. Differential test giữa phiên bản

Khi release từ v2 lên v3, ghi:

~~~text
Allowed v2: email_address, template_id
Observed v2: email_address, template_id
Allowed v3: email_address, template_id
Observed v3: email_address, template_id, device_id
Result: FAIL - unexpected device_id introduced in v3
Action: block release; identify SDK/serializer change; retest
~~~

### 37.4. Bảo vệ test artifacts

Không cần lưu raw payload chứa secret để tính diff. Ưu tiên **field paths, loại dữ liệu, marker giả lập, rule ID, build version và outcome**. Khi cần giữ bản chi tiết phục vụ điều tra, quyền và retention phải được quản trị.

## 38. CI/CD gate và schema evolution

Mọi thay đổi ảnh hưởng dữ liệu gửi ra ngoài nên có **data-sharing impact check**:

- Thêm trường vào DTO/event/schema.
- Thay serializer, SDK, webhook hoặc queue format.
- Cập nhật dependency tự bổ sung metadata.
- Đổi vendor/recipient/subprocessor.
- Bật feature flag hoặc auto-track.
- Đổi cách sinh report, upload hoặc PDF.
- Thêm feature AI, index hay model provider.
- Đổi quan hệ dữ liệu/tenant/subject.
- Đổi mục đích hoặc trạng thái lựa chọn.
- Mở rộng thời gian lưu hoặc tần suất chia sẻ.
- Bổ sung trường nhạy cảm ở nguồn nội bộ.
- Mở điều kiện query/export, thêm GraphQL resolver.

### 38.1. Cổng phát hành gợi ý

~~~text
1. detect_schema_and_destination_changes()
2. compare_against_purpose_recipient_contracts()
3. require_review_for_new_fields_or_purposes()
4. run_strict_projection_and_nested_field_tests()
5. run_authorization_subject_tenant_tests()
6. inspect_synthetic_network_requests_and_headers()
7. inspect_files_and_generated_artifacts()
8. verify_vendor_test_workspace_configuration()
9. confirm_retention_and_rights_dependencies()
10. bind_approval_to_build_and_contract_version()
11. block_release_on_unresolved_high_risk_violation()
~~~

### 38.2. Không dựa chỉ vào unit tests

Unit test có thể xác nhận DTO builder, nhưng SDK **direct-to-vendor**, CDN và server-to-server connector có thể đưa metadata ngoài hợp đồng. Cần E2E và runtime verification theo mức rủi ro.

### 38.3. Không dùng một checkbox “privacy approved”

Review phải xem **field diff, purpose, chủ thể, bên nhận, dữ liệu dẫn xuất, thời hạn và test evidence**. Một cờ được tick tự động không chứng minh kiểm soát hoạt động.

## 39. Runtime monitoring: phát hiện chia sẻ trường ngoài contract

Sau khi triển khai, luồng có thể đổi do cấu hình vendor từ xa, SDK tự cập nhật, feature flags, job mới hoặc parser thay đổi.

### 39.1. Theo dõi gì?

| Chỉ số | Cần quan sát | Không nên lưu |
| --- | --- | --- |
| Số field paths ngoài allowlist | Schema drift | Giá trị raw của field bị cấm |
| Destination mới | Bên nhận chưa duyệt | Nội dung bản ghi |
| Tỷ lệ payload reject | Sai contract hoặc producer | Toàn bộ request body |
| Số record gửi vượt scope | Chia sẻ quá nhiều subject | Full user list khi không cần |
| Trường nhạy cảm trong event | Nguy cơ lộ dữ liệu | Raw text sức khỏe |
| Số vendor config change | Thay auto-enrichment | Token/secret |
| Tỷ lệ job retry/send trễ | Purpose state và duplication | Raw queue payload |
| Retention exception quá hạn | Bản sao còn lâu hơn cần | Bản sao payload |
| Download sau khi thu hồi | Quyền không hết hiệu lực | File được tải |
| Tỷ lệ contract review hoàn thành | Governance | Thông tin cá nhân của reviewer không cần |
| DSAR phối hợp vendor thất bại | Quyền sau chia sẻ | Raw hồ sơ DSAR |

### 39.2. Giám sát không thay phòng ngừa

Phát hiện email đã tới vendor ngoài hợp đồng có thể **đến sau lúc dữ liệu tiết lộ**. Ưu tiên ngăn ở producer/gateway và kiểm tra ở runtime để bắt drift còn lại.

### 39.3. Đo độ bao phủ

Một monitoring chỉ nằm tại first-party API **không thấy SDK gửi thẳng sang bên thứ ba**. Báo cáo phải chỉ ra **những nguồn, destination và môi trường nào đã được quan sát**, không dùng kết quả một lớp suy ra toàn hệ thống.

## 40. Audit chứng minh cái đã gửi, không cần sao chép cái đã gửi

Một disclosure audit hữu ích nên trả lời:

- Ai/service nào khởi tạo?
- Action, case và purpose nào?
- Bên nhận thực là ai?
- Subject/tenant scope nào?
- **Contract/version và danh sách trường** nào?
- Thời điểm, môi trường, phương thức giao?
- Đã phê duyệt và xác minh thế nào?
- Gửi thành công/thất bại/retry bao nhiêu?
- Có bản sao tạm, TTL và yêu cầu xử lý quyền nào?
- Có bất thường/ngoại lệ nào cần review?

### 40.1. Bằng chứng ở mức metadata

~~~json
{
  "disclosure_case_ref": "synthetic-case-041",
  "purpose_id": "transactional_course_reminder",
  "contract_version": "vendor-email-course-reminder-v1",
  "recipient_ref": "approved-email-processor",
  "allowed_field_paths": [
    "email_address",
    "template_id",
    "scheduled_time_label"
  ],
  "record_count": 1,
  "result": "delivered_to_approved_endpoint",
  "raw_payload_stored_in_audit": false
}
~~~

Ví dụ không thay đánh giá về việc **recipient_ref** và **case ID** có thể gián tiếp liên quan cá nhân; audit vẫn cần kiểm soát quyền và retention.

### 40.2. Tamper-evident audit

Người có quyền gửi export không nên tùy ý sửa/xóa dấu vết của chính mình. Cần **phân tách quyền, quản trị phiên bản, retention và khả năng phát hiện thay đổi**, nhất là với dữ liệu rủi ro cao.

## 41. Bên nhận yêu cầu thêm field: quyết định ra sao?

Bên nhận có thể nói: “Chúng tôi cần thêm ngày sinh, giới tính, tên trường và điểm để tăng độ chính xác”. Không tự xem đây là lý do đủ.

### 41.1. Quy trình đánh giá thay đổi

1. **Nêu yêu cầu kết quả:** Bên nhận sẽ tạo điều gì khác biệt?
2. **Chứng minh từng field:** Nó thay đổi kết quả ra sao?
3. **So phương án:** Có thể chỉ gửi nhóm tuổi, eligibility, thống kê hoặc mã ngắn hạn không?
4. **Xem độ nhạy và linkage:** Trường mới có làm nhận dạng hoặc suy diễn mạnh hơn không?
5. **Xem căn cứ/điều kiện và notice:** Mục đích đã bao phủ chưa?
6. **Xem vai trò và bên nhận:** Có subprocessor/vùng xử lý mới không?
7. **Xem retention/quyền:** Bên nhận sẽ giữ/giải quyết DSAR ra sao?
8. **Đánh giá tác động:** PIA/DPIA khi điều kiện áp dụng.
9. **Phê duyệt contract mới:** Với owner/thẩm quyền phù hợp.
10. **Kiểm thử và phát hành:** Không tự forward field mới trước review.

### 41.2. Từ chối là kết quả quản trị hợp lệ

Không phải yêu cầu mới nào cũng cần một phương án kỹ thuật. Nếu bên nhận không chứng minh cần field hoặc mục đích không hợp lệ, câu trả lời phù hợp có thể là **không gửi trường đó** hoặc **không triển khai tích hợp**.

### 41.3. Đừng lấy KPI làm lý do mở rộng vô hạn

“Tăng conversion” hoặc “phân tích tốt hơn” cần cụ thể hóa, đánh giá rủi ro và điều kiện; không mặc nhiên biện minh gửi toàn bộ dữ liệu người học cho mọi đối tác.

## 42. Quản lý ngoại lệ có hạn và truy cập khẩn cấp

Có thể có trường hợp pháp luật yêu cầu cung cấp thông tin, sự cố cần phối hợp khẩn cấp hoặc hệ thống legacy chưa hỗ trợ projection đầy đủ.

### 42.1. Một ngoại lệ cần có

- Điều khoản/policy/contract bị ảnh hưởng.
- Căn cứ, lý do và phạm vi cụ thể.
- Bên nhận, loại dữ liệu và trường bổ sung.
- Thời hạn và điều kiện hết hiệu lực.
- Đánh giá rủi ro và tổn hại tới cá nhân.
- Biện pháp bù trừ (mã hóa, quyền, kênh, logging, hậu kiểm).
- Người có thẩm quyền phê duyệt.
- Trách nhiệm khắc phục/đóng ngoại lệ.
- Bằng chứng và kế hoạch kiểm thử lại.

### 42.2. Không dùng ngoại lệ để hợp thức hóa điều trái luật

Một manager có thể chấp nhận rủi ro trong phạm vi được phép, nhưng không thể phê duyệt một hoạt động bị cấm hoặc bỏ nghĩa vụ pháp lý. Phải **dừng/thay thiết kế hoặc xử lý theo cơ chế pháp lý phù hợp**, không chỉ ký exemption.

### 42.3. Break-glass không là “gửi toàn bộ database”

Nếu cần cung cấp thông tin khẩn cấp theo quy trình có thẩm quyền, vẫn phải giới hạn **đúng người, đúng tác vụ, đúng dữ liệu, đúng kênh**, ghi audit và review sau. Không cấp một tài khoản **export_all_unlimited** không hết hạn.

## 43. Rủi ro suy diễn và kết hợp trường ít tưởng là vô hại

Một số field nhìn riêng lẻ có thể vô hại nhưng ghép lại tạo danh tính hoặc suy đoán nhạy cảm.

### 43.1. Ví dụ

| Những trường được chia sẻ | Khả năng kết hợp/suy diễn |
| --- | --- |
| class_id + rare_course_title + timestamp | Suy người học tham gia lớp rất nhỏ |
| age_band + postcode + institution | Nhận dạng trong nhóm hiếm |
| pseudonymous_id + event stream | Theo dõi cá nhân xuyên phiên |
| support_code + tên người học | Suy nhu cầu hỗ trợ nhạy cảm |
| eligibility=false + category | Suy điều kiện cá nhân mà bên nhận không cần |
| course_progress + payment_status | Dự đoán hoàn cảnh hoặc kết quả riêng |
| approximate_location + exact_time | Suy vị trí cụ thể qua nhiều điểm |
| embedding + source metadata | Liên kết hoặc tiết lộ thông tin nguồn |

### 43.2. Field minimization phải xét **tập hợp**, không từng field riêng

Một reviewer chấp nhận từng trường đơn lẻ không đủ khi **tổ hợp** tạo dữ liệu mới. Xem khả năng bên nhận có nguồn bổ trợ, dữ liệu nhóm nhỏ, suy đoán theo thời gian và mục đích dùng lại.

### 43.3. Tổng hợp vẫn có thể lộ cá nhân

Một bảng nhóm chỉ có một học viên cho lớp hiếm có thể tiết lộ điểm của người đó. Cần xem **kích thước nhóm, khả năng suy ngược, truy vấn lặp và cách trình bày**, không tự gọi aggregate là anonymous.

## 44. Case study: nền tảng LearnPulse tích hợp ba nhà cung cấp

### 44.1. Bối cảnh giả định

Nền tảng **LearnPulse** phục vụ nhiều trường và doanh nghiệp, có:

- Học viên, giáo viên, phụ huynh/đại diện theo điều kiện.
- Hồ sơ tài khoản, tiến độ, bài nộp, điểm.
- Ghi chú hỗ trợ tiếp cận, chat support.
- SDK analytics tùy chọn.
- Nhà cung cấp email, hệ thống cấp chứng chỉ và công cụ AI gợi ý.
- Warehouse, log, cache, backup và cổng DSAR.

Đội phát triển dùng một đối tượng **LearnerProfile** cho tất cả tích hợp, vì vậy bên nhận được những trường mà họ không cần.

### 44.2. Yêu cầu thực của từng bên

| Bên nhận | Kết quả cần tạo | Field nên xem là đủ | Những trường nên loại khỏi payload |
| --- | --- | --- | --- |
| Email provider | Gửi nhắc lịch học | Địa chỉ nhận, template, thời gian đã diễn đạt | Điểm, sức khỏe, lịch sử chat, device ID |
| Certificate checker | Xác nhận chứng chỉ hợp lệ | Token tra cứu giới hạn, valid, thông tin chứng chỉ tối thiểu | Toàn bộ hồ sơ, từng điểm, ngày sinh khi không cần |
| AI recommendation | Gợi ý bài tiếp theo | Mục tiêu học, bài đã hoàn thành và context liên quan | Email, raw support chat, health notes, marketing ID |

Đây là **đề xuất học tập**; trường cụ thể vẫn cần kiểm tra chức năng, luật và bên nhận thật. Đôi khi chứng chỉ cần tên để xác minh hoặc email provider cần tên để cá nhân hóa đã được đánh giá; phải chứng minh nhu cầu từng trường thay vì áp một danh sách chung.

### 44.3. Các sai lệch phát hiện

| Finding | Phát hiện | Rủi ro |
| --- | --- | --- |
| LP-01 | Email vendor nhận learner object đầy đủ | Chia sẻ sức khỏe/điểm không cần |
| LP-02 | Certificate API trả date_of_birth dù chỉ cần valid | Tiết lộ tuổi chính xác |
| LP-03 | AI prompt chứa toàn bộ 40 chat support | Người thứ ba và thông tin nhạy cảm vào model |
| LP-04 | SDK analytics gửi email trong URL | Định danh rơi vào network/log/referrer |
| LP-05 | CSV báo cáo có hidden worksheet chứa raw students | Bên nhận tải dữ liệu nhiều hơn thấy |
| LP-06 | Webhook student.updated gửi full record mọi lần đổi | Thu thập liên tục, data creep |
| LP-07 | Gateway chặn field nhưng log đã giữ request raw | Bản sao ngoài phạm vi |
| LP-08 | Vendor config mới lưu request lâu hơn | Vòng đời dữ liệu vượt đánh giá |
| LP-09 | Export job đọc cả học viên tenant khác | Lộ chéo tổ chức |
| LP-10 | Contract v2 đã ký nhưng job deploy vẫn dùng v1 | Thiếu liên kết bằng chứng và version |

### 44.4. Phương án thiết kế lại

**Tầng 1 – Business/privacy:** Xác định mục đích, vai trò và từng trường cần; đối chiếu luật, hợp đồng, thông báo và quyền; ưu tiên **không chia sẻ** nếu có thể đạt mục đích bằng kết quả nội bộ.

**Tầng 2 – Architecture:** Tạo **một DTO riêng cho mỗi purpose/recipient**, có subject/tenant scope và data classification; chỉ cho field cần.

**Tầng 3 – Enforcement:** Strict schema tại producer/gateway; vendor token giới hạn; API kiểm tra recipient và contract; cấm fallback full-profile.

**Tầng 4 – Verification:** Test network, serializer, file metadata, queue, vendor test workspace và log bằng dữ liệu tổng hợp.

**Tầng 5 – Lifecycle:** Ghi audit tối thiểu, dọn tệp tạm, retention cho vendor, hỗ trợ DSAR/xóa/hạn chế.

**Tầng 6 – Governance:** CI review khi thêm field, SDK, AI hoặc vendor; có owner và kiểm tra định kỳ.

### 44.5. So sánh trước/sau

~~~text
TRƯỚC
profile = getFullLearnerProfile()
vendor.send(profile)

SAU
case = verifyApprovedPurposeAndRecipient()
source = getOnlyNeededData(case.subject, case.tenant)
payload = projectCaseSpecificApprovedFields(source, case.contract)
strictValidate(payload, case.contract)
sendToBoundRecipient(payload)
recordMinimalDisclosureEvidence()
~~~

### 44.6. Kết quả cần chứng minh

- Email provider không nhận health_note hay grade qua request, log, event, attachment.
- Certificate checker không được lấy toàn bộ hồ sơ thông qua tham số API.
- AI retrieval loại data ngoài subject/tenant trước khi tạo prompt.
- Webhook/SDK không tự bổ sung trường mới.
- Export CSV/XLSX/PDF không chứa cột/tab/metadata không được phép.
- Có kết quả kiểm tra quyền, retention và các bản sao liên quan.
- Người học vẫn nhận thông báo/chứng chỉ và gợi ý hợp lệ.
- Mỗi bên nhận có **contract version, owner, test evidence và review trigger**.

## 45. Case phụ: trường “course_name” tưởng vô hại

Một trường học gửi tên học viên và **course_name** cho nhà cung cấp nhắc lịch. Phần lớn khóa học có tên bình thường, nhưng có một khóa học nhạy cảm chỉ gồm ba học viên.

### 45.1. Đánh giá

- Tên khóa học có thể tiết lộ lĩnh vực nhạy cảm?
- Cần cung cấp **tên chính xác** hay chỉ “buổi học tiếp theo”?
- Vendor có biết danh tính người học và tên trường không?
- Nội dung được đưa vào email, log hoặc analytics của vendor không?
- Những người khác có thể nhận email hoặc xem màn hình khóa không?
- Có thể gửi thông báo chung với link người học tự đăng nhập để xem chi tiết?

### 45.2. Giảm tiết lộ ngay cả khi field hợp lệ

Có thể sử dụng template **“Bạn có lịch học mới; vui lòng mở ứng dụng”**, không đặt tên khóa nhạy cảm trong push/email nếu không cần. Việc giảm dữ liệu không chỉ bảo vệ bên nhận vendor mà còn **người có thể nhìn thấy thông báo**.

## 46. Case phụ: báo cáo tổng hợp có thể suy ra một người

Một đối tác nhận bảng:

~~~text
Trường A, Lớp chuyên đề X, 1 học viên, tỷ lệ hoàn thành 0%
~~~

Dù không có tên hoặc email, lớp chỉ có một người nên bên nhận biết ai đang học và trạng thái của họ. Một bảng **aggregate** vẫn có thể làm lộ dữ liệu nếu nhóm quá nhỏ hoặc có nguồn bổ trợ.

### 46.1. Những biện pháp cần cân nhắc

- Gộp nhóm đủ lớn khi phù hợp.
- Ẩn/không công bố thống kê của nhóm quá nhỏ.
- Giảm độ chi tiết tên lớp hoặc khoảng thời gian.
- Hạn chế truy vấn chồng lấn cho phép suy ngược.
- Xem bên nhận có dữ liệu danh sách lớp không.
- Đánh giá liệu đối tác có cần báo cáo theo nhóm đó không.

Không có một **ngưỡng nhóm** phù hợp mọi bối cảnh. Quyết định tùy rủi ro, phương pháp và yêu cầu hiện hành.

## 47. Khi phát hiện gửi thừa field: xử lý ngay cả những bản đã gửi

Một đội QA phát hiện event marketing đã gửi **email và ghi chú hỗ trợ** trong vài tuần, dù contract chỉ cho phép event loại khóa học.

### 47.1. Luồng phản ứng

~~~mermaid
flowchart TD
    A[Phát hiện field ngoài contract] --> B[Chặn/suspend đường gửi khi phù hợp]
    B --> C[Bảo vệ evidence tối thiểu]
    C --> D[Định phạm vi, loại dữ liệu, subject, thời kỳ]
    D --> E[Đánh giá vendor, subprocessor và bản sao]
    E --> F[Privacy/legal/security đánh giá nghĩa vụ/tác động]
    F --> G[Khắc phục producer, gateway, queue, log]
    G --> H[Xử lý dữ liệu đã nhận theo luật/hợp đồng]
    H --> I[Retest end-to-end và rà soát notice/PIA]
    I --> J[Đóng issue với evidence, owner và monitoring]
~~~

### 47.2. Không chỉ xóa một field khỏi code

Bản sao đã tới vendor có thể còn ở **database, logs, backup, analytics hoặc subprocessor**. Cần đánh giá trách nhiệm và khả năng khắc phục theo vai trò bên nhận. Rollback là bước ngăn tiếp tục, không chứng minh các bản trước đã biến mất.

### 47.3. Không xóa chứng cứ bừa bãi

Khi có nghĩa vụ bảo toàn chứng cứ hoặc xử lý sự cố, cần giữ thông tin ở mức phù hợp trong hệ thống được bảo vệ. Không tạo thêm bản sao dữ liệu nhạy cảm để báo cáo rộng, cũng không xóa mọi log trước khi phân tích nghĩa vụ.

### 47.4. Không tự đồng nhất mọi lỗi là data breach

Một field thừa bị gateway chặn trước khi tới bên nhận có thể là **vi phạm control** nhưng chưa chắc dữ liệu cá nhân đã bị tiết lộ. Ngược lại, field thừa đã nhận bởi đối tác có thể cần đánh giá sự cố và nghĩa vụ thông báo tùy luật. Phải dựa vào **đường đi và tác động thực tế**.

## 48. PIA/DPIA cho mở rộng dữ liệu chia sẻ

Khi một tích hợp yêu cầu thêm dữ liệu cá nhân hoặc mở rộng bên nhận, cần sàng lọc **Privacy Impact Assessment (PIA)** hoặc **DPIA khi pháp luật đặt điều kiện**.

### 48.1. Dấu hiệu cần đánh giá sâu

- Dữ liệu sức khỏe, trẻ em hoặc nhóm dễ bị tổn thương.
- Số lượng cá nhân rất lớn.
- Liên kết dữ liệu từ nhiều nguồn, định danh bền vững.
- Dữ liệu về hành vi nhạy cảm hoặc di chuyển liên tục.
- AI suy diễn và ra quyết định có tác động đáng kể.
- Dữ liệu được gửi cho nhiều processor/subprocessor.
- Chuyển quốc tế hoặc truy cập từ nhiều khu vực với rủi ro đáng kể.
- Không thể thực thi quyền/hạn chế/xóa ở các bên nhận.
- Bên nhận có mục đích thứ cấp hoặc khả năng tái định danh cao.
- Những trường mới làm tăng rủi ro phân biệt đối xử hay công bố ngoài ý muốn.

### 48.2. Phân tích tổn hại, không chỉ số field

Một field **medical_assistance_required** có thể gây hậu quả lớn hơn 20 field metadata kỹ thuật ít nhạy cảm. Đánh giá **ai biết điều gì, có thể làm gì với thông tin, khả năng lan truyền, thời hạn và hậu quả với con người**.

### 48.3. So sánh phương án

Trong PIA/DPIA, ghi rõ phương án:

1. Không chia sẻ; xử lý nội bộ.
2. Chia sẻ kết quả hoặc eligibility.
3. Chia sẻ dữ liệu tổng hợp với kiểm soát suy ngược.
4. Chia sẻ giả danh với hạn/khóa riêng.
5. Chia sẻ trường định danh trực tiếp nếu thật sự cần và đủ điều kiện.

Lựa chọn cần nêu **vì sao phương án ít dữ liệu hơn không đủ** nếu chọn phương án tiết lộ rộng hơn.

## 49. Các chỉ số điều hành field minimization

| KPI/control metric | Mục tiêu quản trị | Giới hạn diễn giải |
| --- | --- | --- |
| Tỷ lệ tích hợp có contract theo purpose/recipient | Độ bao phủ | Contract có thể sai necessity |
| Tỷ lệ field được gắn lý do cần thiết | Accountability | Lý do chung chung chưa đủ |
| Số unapproved fields bị chặn | Hiệu lực phòng ngừa | Phải kiểm tra có lộ trước chặn không |
| Số field được loại sau review | Giảm data creep | Ít field không luôn đồng nghĩa ít rủi ro |
| Tỷ lệ strict-schema tests PASS | Enforcement | Không đo direct-to-vendor nếu chưa test |
| Số destination/vùng xử lý chưa duyệt | Rủi ro bên nhận | Cần xem vai trò và dữ liệu thực |
| Số payload vượt recipient scope | Data sharing incident | Quan trọng hơn chỉ số tổng trường |
| Tỷ lệ schema drift có owner | Khả năng phản ứng | Thời gian xử lý và mức rủi ro cũng quan trọng |
| Số export bulk có phê duyệt đúng | Governance | Review hình thức có thể vô hiệu |
| Tỷ lệ file export kiểm tra metadata | Giảm tiết lộ ẩn | Còn nhiều đường khác ngoài file |
| Tỷ lệ vendor hỗ trợ quyền/xóa phù hợp | Lifecycle | Cần bằng chứng, không chỉ ticket closed |
| Số ngoại lệ quá hạn | Rủi ro tồn đọng | Có thể gồm ngoại lệ rủi ro cao |
| Tỷ lệ phát hành có contract-version binding | Kiểm soát thay đổi | Runtime vẫn có thể drift |
| Mức ảnh hưởng thực tế tới người học | Tác động | Không thể thay bằng dashboard KPI kỹ thuật |

### 49.1. Không tối ưu cho “càng ít field càng tốt” một cách mù quáng

Có trường cần để **tránh gửi nhầm, xác minh người nhận hoặc thực hiện quyền**, không nên loại nếu làm hỏng mục đích và tạo hại lớn hơn. Mục tiêu là **tập trường tối thiểu đủ đáp ứng hoạt động hợp lệ và an toàn**, không phải biến mọi payload thành rỗng.

## 50. Checklist: phê duyệt một hoạt động chia sẻ dữ liệu

### A. Mục đích, pháp lý và vai trò

- [ ] Mục đích cụ thể đã có owner và đánh giá căn cứ/điều kiện.
- [ ] Đã xem liệu có thể hoàn thành mà **không chia sẻ dữ liệu cá nhân**.
- [ ] Bên nhận và vai trò pháp lý được xác định theo hoạt động.
- [ ] Có hợp đồng/thoả thuận và trách nhiệm cần thiết khi áp dụng.
- [ ] Subprocessor, khu vực xử lý và điều kiện chuyển đã được xem.
- [ ] Notice/minh bạch và lựa chọn người dùng được xem xét.
- [ ] Đã sàng lọc rủi ro cao/PIA/DPIA khi liên quan.

### B. Data contract và trường

- [ ] Mỗi field có lý do cần thiết cho tác vụ.
- [ ] Đã xét phương án output, alias, generalization hoặc aggregation.
- [ ] Có **subject/row scope**, field scope và time/frequency scope.
- [ ] Có contract riêng theo purpose/recipient và version.
- [ ] Nested JSON, arrays và dynamic fields có strict policy.
- [ ] Metadata URL, headers, cookies và file names đã được xem.
- [ ] Free text, attachment và dữ liệu người khác đã được đánh giá.
- [ ] Dữ liệu suy diễn/AI/embedding không bị bỏ qua.
- [ ] Đã đánh giá khả năng bên nhận liên kết/tái định danh.
- [ ] Không có truyền full ORM object/SELECT * ngoài lý do phù hợp.

### C. Thực thi và quyền

- [ ] Backend/source query chọn đúng trường và đúng tenant.
- [ ] API/gateway chặn field chưa duyệt trước egress.
- [ ] Service account/vendor token có action và destination giới hạn.
- [ ] Approval gắn scope, recipient, version và expiry.
- [ ] SoD và reviewer độc lập áp dụng theo mức rủi ro.
- [ ] SDK/webhook/ETL/GraphQL/report/AI có enforcement phù hợp.
- [ ] Không có đường bypass trực tiếp tới vendor.
- [ ] Dữ liệu không được ghi thêm vào log/debug ngoài mục đích.
- [ ] Có kiểm soát link, kênh giao và người nhận.

### D. Kiểm thử và vòng đời

- [ ] Đã thử payload thật bằng dữ liệu giả lập.
- [ ] Đã thử extra fields, nested objects, error path, retry.
- [ ] Đã thử wrong subject, cross-tenant và recipient change.
- [ ] File export được kiểm tra hidden content/metadata.
- [ ] Đã test vendor SDK tự thu/enrich nếu liên quan.
- [ ] Có bằng chứng gắn contract, build, môi trường và điểm đo.
- [ ] Có runtime monitoring schema drift/destination.
- [ ] Có retention, cleanup, rights/deletion và vendor follow-up.
- [ ] Có quy trình ứng phó khi field đã được gửi thừa.
- [ ] Có owner, trigger review và lịch xem lại.

## 51. Những hiểu lầm cần tránh

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “Bên nhận có hợp đồng nên gửi cả hồ sơ cũng được.” | Hợp đồng không thay necessity, field minimization và thực thi. |
| “API bảo mật bằng TLS thì gửi bao nhiêu trường cũng an toàn.” | TLS bảo vệ đường truyền, không chứng minh bên nhận cần từng field. |
| “Bỏ email là ẩn danh.” | ID, điểm hiếm, timestamp và hash vẫn có thể nhận dạng qua liên kết. |
| “Chỉ gửi một hash thì không còn dữ liệu cá nhân.” | Hash có thể là định danh bền vững và dễ đối chiếu. |
| “Backend lọc sau khi nhận là chưa thu dữ liệu thừa.” | Dữ liệu có thể đã tới gateway, log hoặc vendor proxy. |
| “Gửi full object giúp đỡ phải cập nhật API.” | Dễ lộ field mới khi schema nội bộ thay đổi. |
| “Blacklist vài cột nhạy cảm là đủ.” | Field mới hoặc nested property có thể lọt qua. |
| “GraphQL chỉ trả field client hỏi nên khỏi cần AuthZ.” | Client có thể hỏi field khác; resolver cần quyền. |
| “Metadata không phải dữ liệu cá nhân.” | URL, IP, cookie, timestamp có thể liên kết đến cá nhân. |
| “Chỉ cần giảm số cột.” | Còn số người, tần suất, precision, bên nhận và retention. |
| “Aggregate thì chắc chắn không suy ra người.” | Nhóm nhỏ hoặc truy vấn chồng lấn có thể nhận dạng. |
| “Mã hỗ trợ không nhạy cảm vì không ghi chẩn đoán.” | Mã có thể tiết lộ nhu cầu hoặc đặc điểm nhạy cảm. |
| “Bên nhận không dùng trường đó thì không có tiết lộ.” | Nhận và lưu trường đã là một luồng xử lý cần đánh giá. |
| “Một lần duyệt cho phép mọi API version sau.” | Field/recipient/purpose change cần review phù hợp. |
| “Consent một mục đích áp dụng mọi chia sẻ.” | Các mục đích/điều kiện và recipient cần xem riêng. |
| “Tắt tracking UI là vendor không còn dữ liệu.” | Queue, background, logs và bản sao có thể còn. |
| “Chỉ kiểm tra JSON body là đủ.” | URL, header, file, logs, direct SDK cũng có thể tiết lộ. |
| “Một link tải ngắn hạn bảo đảm đúng người.” | Link có thể chuyển tiếp; cần authorization/recipient binding theo rủi ro. |
| “Gói PDF đã che tên nên không còn dữ liệu.” | Text layer, metadata và attachment có thể vẫn tồn tại. |
| “Một processor tự xử lý retention hoàn toàn.” | Controller cần đánh giá trách nhiệm/hợp đồng và bằng chứng phù hợp. |
| “Chia sẻ tối thiểu sẽ luôn làm hệ thống tốt hơn nếu xóa mọi ID.” | Đôi khi ID giới hạn cần để tránh sai người và hỗ trợ quyền. |
| “DLP báo không có PII nên đã compliant.” | Phân loại/dữ liệu suy diễn/field purpose và luật còn phải đánh giá. |
| “Báo cáo PASS năm trước đủ cho release mới.” | SDK, code, vendor và mục đích có thể thay đổi. |
| “Rollback đã thu hồi dữ liệu từ bên nhận.” | Bản sao đã giao cần được xử lý riêng theo nghĩa vụ và khả năng. |
| “DPO ký là miễn trách nhiệm cho người quyết định.” | Vai trò tư vấn/giám sát không mặc nhiên thay trách nhiệm pháp lý. |

## 52. Câu hỏi tự kiểm tra

**Câu 1.** Tại sao một nhà cung cấp email không nên nhận toàn bộ hồ sơ người học chỉ để gửi lịch học?

**Gợi ý:** Chỉ cần địa chỉ/biến nội dung thiết yếu; các trường khác tăng nguy cơ tiết lộ, log, lưu và mục đích thứ cấp.

**Câu 2.** Một API có allowlist email nhưng gửi email của tất cả 100.000 người cho yêu cầu liên quan một lớp. Có tối thiểu không?

**Gợi ý:** Không. Cần row/subject scope, không chỉ field scope.

**Câu 3.** Vì sao chia sẻ chỉ một hashed_email vẫn có thể là chia sẻ dữ liệu cá nhân?

**Gợi ý:** Có thể đối chiếu hash với danh sách email khác và liên kết xuyên nguồn.

**Câu 4.** Một vendor chỉ cần biết học viên đủ tuổi. Truyền ngày sinh đầy đủ có cần không?

**Gợi ý:** Xem phương án eligibility boolean hoặc chứng minh thuộc tính, điều kiện và quyền hợp lệ.

**Câu 5.** Một GraphQL endpoint cho phép client chọn field health_note. Tại sao frontend không hiển thị field đó vẫn thiếu bảo vệ?

**Gợi ý:** Client khác có thể query trực tiếp; phải có server-side field authorization.

**Câu 6.** Tại sao strict schema cần kiểm tra object lồng và dynamic properties?

**Gợi ý:** Thông tin nhạy cảm có thể lọt vào metadata.debug hoặc custom_properties dù field cấp đầu được duyệt.

**Câu 7.** Một export XLSX chỉ có ba cột hiển thị nhưng sheet ẩn còn dữ liệu. Kết luận gì?

**Gợi ý:** File đã chia sẻ thêm thông tin; phải kiểm tra toàn bộ sheet/metadata/cache theo định dạng.

**Câu 8.** Nếu email không có trong JSON body nhưng URL query và referrer có email, có đạt field contract không?

**Gợi ý:** Không nếu đó là dữ liệu ngoài phạm vi; kiểm tra metadata mạng và bên nhận thực.

**Câu 9.** Một webhook nhận full profile khi trường điểm thay đổi. Cách thiết kế nào giảm tiết lộ?

**Gợi ý:** Event theo mục đích, chỉ field cần, contract, strict schema, rate/scope, không full ORM object.

**Câu 10.** Bên nhận yêu cầu thêm nhãn nguy cơ bỏ học để cá nhân hóa email. Có thể tự thêm field vì “chỉ là một string” không?

**Gợi ý:** Không. Nhãn suy diễn có thể nhạy cảm/ảnh hưởng cá nhân; phải chứng minh necessity, căn cứ, recipient và rủi ro.

**Câu 11.** Tại sao không thể chỉ kiểm tra Network tab của trình duyệt để kết luận không chia sẻ server-to-server?

**Gợi ý:** Browser không quan sát trực tiếp backend egress, queue và vendor ingestion.

**Câu 12.** Khi rút consent tùy chọn, vì sao cần xem các webhook đang nằm trong queue?

**Gợi ý:** Replay có thể tiếp tục xử lý theo mục đích bị ngừng nếu consumer không xét điều kiện hiện hành theo luật.

**Câu 13.** Một file PDF được che tên bằng hình đen. Điều gì phải kiểm tra thêm?

**Gợi ý:** Text layer, metadata, comments, tệp đính kèm và bản xuất cuối.

**Câu 14.** Ai có thể chịu trách nhiệm việc phê duyệt field mới, và DPO có phải người duyệt cuối mặc định?

**Gợi ý:** Data/business owner quyết định trong thẩm quyền, privacy/legal/DPO tư vấn/giám sát phù hợp; không tự gán DPO quyết định mọi mục đích.

**Câu 15.** Một policy có 30 field được phê duyệt nhưng một mục đích chỉ cần 2. Test đúng policy 30 field có đủ không?

**Gợi ý:** Không. Contract có thể sai necessity; review thiết kế mục đích và trường phải làm trước.

**Câu 16.** Một lỗi schema bị chặn ở gateway nhưng request raw đã được ghi log. Có thể coi toàn bộ control PASS không?

**Gợi ý:** Chưa. Có bản sao ngoài phạm vi trong log; phải xem các điểm xử lý.

**Câu 17.** Khi phát hiện vendor đã nhận dữ liệu thừa trong một tháng, chỉ sửa DTO có đủ không?

**Gợi ý:** Không. Cần đánh giá dữ liệu/bản sao đã gửi, bên nhận, nghĩa vụ, khắc phục và kiểm thử lại.

**Câu 18.** Tại sao field minimization có thể giảm gánh nặng DSAR và retention?

**Gợi ý:** Bớt nơi có bản sao và dữ liệu liên quan cá nhân phải tìm, truy cập, xóa hoặc hạn chế theo điều kiện.

## 53. Bài tập tổng hợp: chọn trường tối thiểu khi chia sẻ tại AcademyConnect

**Bối cảnh:** Nền tảng giả định **AcademyConnect** phục vụ 20 tổ chức học tập. Hệ thống có tài khoản, tiến độ, điểm, chứng chỉ, hỗ trợ tiếp cận, chat, AI gợi ý, analytics, log, data warehouse và backup. Có bốn bên nhận:

1. **EmailFlow** gửi thông báo lịch học.
2. **CertVerify** xác minh kết quả chứng chỉ.
3. **LearnInsights** cung cấp báo cáo tổng hợp về hoàn thành khóa.
4. **StudyAssist AI** gợi ý bài học dựa trên context.

Nền tảng hiện gửi một đối tượng **StudentProfile** chứa:

~~~json
{
  "student_ref": "synthetic-student-041",
  "tenant_ref": "synthetic-school-a",
  "email": "student041@example.invalid",
  "display_name": "Học viên thử",
  "birth_date": "2000-07-18",
  "phone": "000000000",
  "course_id": "COURSE-01",
  "course_name": "Khóa học mẫu",
  "progress_events": [
    {"lesson": "L1", "position": 0.8, "timestamp": "2026-01-01T10:00:00Z"}
  ],
  "final_grade": 85,
  "certificate_valid": true,
  "accessibility_note": "SYNTHETIC_PRIVATE_NOTE",
  "support_messages": ["SYNTHETIC_CHAT_TEXT"],
  "device_id": "synthetic-device",
  "marketing_choice": false,
  "ai_risk_segment": "needs_support"
}
~~~

### Các phát hiện hiện trạng

- EmailFlow được cấp read_all_student_profiles để dựng template.
- CertVerify thấy full ngày sinh và điểm khi chỉ trả trạng thái hợp lệ.
- LearnInsights nhận raw event từng học viên rồi tự tổng hợp; vài lớp chỉ có một người.
- StudyAssist AI nhận toàn bộ chat support và nội dung hồ sơ.
- Một SDK direct-to-vendor gửi email ở URL khi app mở.
- Webhook cập nhật học viên gửi full object khi bất kỳ field thay đổi.
- Dữ liệu xuất XLSX có một tab ẩn chứa thông tin hỗ trợ tiếp cận.
- Hệ thống log lưu full request body.
- Người duyệt chia sẻ cũng có quyền chạy export và xóa audit.
- Một vendor tăng thời hạn lưu mặc định sau cập nhật cấu hình.
- Cổng quyền DSAR không ghi nhận dữ liệu đã chuyển cho ba bên nhận.
- Một kỹ sư cho rằng dùng hash email đủ để miễn mọi nghĩa vụ về dữ liệu cá nhân.

### Nhiệm vụ thực hành

1. **Phân loại dữ liệu:** Liệt kê từng field, loại dữ liệu, mức nhạy cảm và khả năng suy diễn/kết hợp.
2. **Xác định mục đích:** Viết đầu ra thực tế của mỗi bên nhận, tránh mục tiêu chung chung.
3. **Đánh giá vai trò:** Xác định trách nhiệm controller/processor/independent controller cho từng hoạt động theo giả định cần được xác minh.
4. **Field necessity matrix:** Với từng bên, ghi field cần/không cần và lý do.
5. **Đề xuất không chia sẻ:** Tìm ít nhất hai việc có thể thực hiện bằng kết quả/tổng hợp hoặc xử lý nội bộ.
6. **DTO riêng:** Viết bốn schema payload độc lập theo mục đích.
7. **Row scope:** Xác định học viên, tenant, thời gian hoặc case nào thuộc từng luồng.
8. **Precision/time:** Giới hạn timestamp, event frequency và khoảng dữ liệu nếu có.
9. **Nested data:** Cấm object tự do và các thuộc tính không trong contract.
10. **API/SDK:** Thiết kế cổng chặn extra fields, URL/query và header nhạy cảm.
11. **Webhook:** Thay full-profile event bằng event theo use case, có kiểm soát replay.
12. **File export:** Kiểm tra CSV/XLSX/PDF, hidden content, metadata, redaction và tên file.
13. **AI:** Thiết kế RAG filtering, context selection và logging tối thiểu trước model.
14. **Aggregation:** Đánh giá lớp có một học viên và phương án chống suy ngược.
15. **Consent/purpose:** Phân biệt email giao dịch và analytics/marketing tùy chọn.
16. **Thẩm quyền và SoD:** Định nghĩa requester, reviewer, approver, operator, auditor và điểm xung đột.
17. **Contract governance:** Đặt version, owner, trigger review và điều kiện blocking.
18. **Testing:** Viết tối thiểu 20 test gồm nested field, SDK direct-to-vendor, log, wrong tenant, stale approval, vendor change.
19. **Retention/vendor:** Lập bảng bản sao, thời hạn xử lý, hỗ trợ quyền và bằng chứng.
20. **PIA/DPIA:** Nêu tối thiểu năm tác động tới cá nhân; đánh giá nhóm trẻ em/nhạy cảm nếu có.
21. **Monitoring:** Xây chỉ số về unapproved fields, destination drift, export, vendor follow-up và thời gian xử lý.
22. **Incident drill:** Mô tả xử lý khi accessibility_note đã tới EmailFlow ngoài contract.
23. **Go/no-go:** Nêu trường hợp phải hoãn tích hợp dù end-to-end email gửi thành công.
24. **Evidence:** Soạn báo cáo chứng minh schema/payload đúng mà không lưu raw hồ sơ cá nhân không cần.

### Tiêu chí đạt

Bản thiết kế phải chứng minh **mỗi bên nhận chỉ có những trường thực sự cần**, trong đúng tập bản ghi và điều kiện đã được đánh giá, với **điểm thực thi, test và bằng chứng** cụ thể. Không được giải bằng việc gửi full profile rồi yêu cầu vendor “không dùng các trường còn lại”. Cần nhận diện **metadata, free text, nhãn suy diễn, bản sao và dữ liệu người thứ ba**. Phương án tốt nhất có thể là **không truyền dữ liệu cá nhân** nếu mục đích đạt được mà không cần.

## 54. Ghi nhớ

**Giới hạn trường dữ liệu khi chia sẻ** là một biểu hiện thiết thực của **Privacy by Design, data minimization và purpose limitation**. Câu hỏi không phải “tổ chức có cột dữ liệu nào?” mà là **“bên nhận này cần thuộc tính nào, cho tác vụ nào, của những người nào, ở mức chi tiết nào, trong thời gian nào, với những điều kiện nào?”**

Hãy bắt đầu bằng mục đích và sự cần thiết; ưu tiên **không chia sẻ, dùng kết quả/tổng hợp hoặc giảm chi tiết** khi phù hợp. Khi phải tiết lộ dữ liệu cá nhân, áp dụng **per-recipient/per-purpose field allowlist, server-side projection, strict data contracts, subject/tenant scope, quyền truy cập, kiểm thử payload và audit tối thiểu**. Không bỏ qua nested objects, URL/header metadata, SDK, free text, file export, AI context, log, queue, backup và processor. Mọi lần mở rộng field, bên nhận hoặc mục đích cần được đánh giá lại.

Mục tiêu cuối cùng không chỉ là **payload nhỏ hơn**, mà là **ít tiết lộ hơn, ít bản sao hơn, ít nguy cơ bị liên kết/sử dụng sai hơn và quyền của cá nhân được bảo vệ rõ ràng hơn** — với bằng chứng cho thấy hệ thống thật sự thực hiện đúng giới hạn đã được phê duyệt.


