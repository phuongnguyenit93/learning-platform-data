# Ngăn tiết lộ dữ liệu cho sai người

## 1. Vì sao xử lý yêu cầu quyền riêng tư lại có thể tạo sự cố lộ dữ liệu?

Khi một cá nhân yêu cầu truy cập, nhận bản sao, chỉnh sửa, xóa, hạn chế xử lý hoặc thực hiện quyền khác, tổ chức thường phải **xác định người yêu cầu, tìm dữ liệu liên quan, đối chiếu nhiều nguồn và gửi phản hồi**. Mỗi bước đều có nguy cơ tiết lộ dữ liệu cá nhân cho **người không có quyền nhận**, dù mục đích ban đầu là hỗ trợ thực hiện quyền.

Ví dụ, một học viên yêu cầu bản sao dữ liệu tiến độ. Nhân viên hỗ trợ tìm theo tên và xuất nhầm hồ sơ của học viên trùng tên. Hệ thống gửi một tệp có điểm học tập, email, lịch sử hỗ trợ và nhãn suy luận cá nhân tới đúng địa chỉ email mà nhân viên đã nhập — nhưng **đó không phải người có dữ liệu**. Tính năng thực hiện quyền, nếu không được bảo vệ, có thể trở thành một kênh rò rỉ quy mô lớn.

Bài **Ngăn tiết lộ dữ liệu cho sai người** nằm trong chương **Tiếp nhận và xử lý yêu cầu**, thuộc học phần **SECURITY_DATA_PROTECTION_PRIVACY**. Chủ đề kết nối trực tiếp với bảo vệ quyền riêng tư trên toàn vòng đời dữ liệu: xác định mục đích và căn cứ, giảm thu thập, minh bạch, Privacy by Design, quyền của chủ thể dữ liệu, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.

**Mục tiêu không phải làm cho người dùng khó thực hiện quyền.** Mục tiêu là tạo một quy trình **xác minh tương xứng, tìm đúng dữ liệu, lọc đúng phạm vi, trao đúng người, đúng kênh, đúng thời điểm**, có thể chứng minh và khắc phục khi xảy ra sai sót.

### Kết quả học tập

Sau bài học, người học có thể:

1. Nhận diện các kiểu tiết lộ dữ liệu sai người trong luồng tiếp nhận và xử lý yêu cầu quyền.
2. Phân biệt **xác định danh tính (identification)**, **xác thực (authentication)**, **xác minh quyền đại diện (authority)** và **ủy quyền truy cập dữ liệu (authorization)**.
3. Chọn mức xác minh người yêu cầu tương xứng với rủi ro, không thu thêm giấy tờ hoặc thông tin cá nhân vô lý.
4. Ngăn liên kết nhầm hồ sơ giữa các tài khoản, thiết bị, tổ chức và người có tên/email gần giống nhau.
5. Thiết kế quy trình truy xuất, rà soát và bàn giao dữ liệu có **kiểm soát truy cập, redaction và xác nhận người nhận cuối**.
6. Áp dụng cách gửi phản hồi an toàn qua cổng web, liên kết tải, thư điện tử hoặc các kênh có điều kiện khác.
7. Quản lý tệp tạm, token, bộ đệm, nhà cung cấp và bản sao phục vụ xử lý yêu cầu.
8. Thiết kế kiểm thử, giám sát, ứng phó sự cố và đánh giá tác động đối với một hệ thống xử lý quyền riêng tư.

> **Lưu ý pháp lý:** GDPR được dùng làm một khung tham khảo có cấu trúc, đặc biệt Điều 12(6) về xác nhận danh tính khi có nghi ngờ hợp lý, Điều 15(4) về quyền và tự do của người khác, Điều 32 về an toàn xử lý và Điều 33–34 về thông báo vi phạm dữ liệu trong điều kiện áp dụng. Pháp luật Việt Nam và các quốc gia khác có quy định, thời hạn, quyền, điều kiện ngoại lệ và nghĩa vụ riêng. Không lấy các điều khoản này làm luật chung cho mọi trường hợp; triển khai phải dựa trên **văn bản hiện hành và bối cảnh cụ thể**.

## 2. “Sai người” không chỉ là gửi nhầm email

Một yêu cầu được tiếp nhận qua cổng người dùng có thể vẫn dẫn tới tiết lộ sai nếu hệ thống tìm nhầm dữ liệu hoặc cấp sai quyền. Có ít nhất bốn lớp cần phân biệt:

| Loại sai lệch | Ví dụ | Hậu quả chính |
| --- | --- | --- |
| **Sai người yêu cầu** | Kẻ mạo danh gửi yêu cầu dưới tên học viên khác | Tổ chức cung cấp dữ liệu cho người không có thẩm quyền |
| **Sai hồ sơ được trích xuất** | Người học A nhận bản xuất của B do mapping email cũ sai | Lộ dữ liệu của người khác dù kênh gửi đúng người yêu cầu |
| **Sai người nhận khi bàn giao** | Nhập sai địa chỉ email hoặc để link công khai | Người ngoài tải được dữ liệu |
| **Sai nội dung trong hồ sơ đúng** | Bài nhóm chứa dữ liệu B, C nhưng tệp DSAR của A không được che | Tiết lộ dữ liệu của bên thứ ba trong gói của A |
| **Sai quyền đại diện** | Người thân, giáo viên hoặc đồng nghiệp yêu cầu thay nhưng không có thẩm quyền phù hợp | Lộ dữ liệu cho người quen nhưng không được ủy quyền |
| **Sai ranh giới tổ chức** | Quản trị viên của trường X tải dữ liệu của trường Y | Vi phạm cách ly nhiều khách hàng/tenant |
| **Sai thời hạn truy cập** | Link tải không hết hạn hoặc vẫn hoạt động sau khi yêu cầu đóng | Người từng có link tiếp tục truy cập |
| **Sai mục đích hoặc phạm vi** | Nhà cung cấp hỗ trợ có thể dùng gói dữ liệu DSAR cho phân tích tiếp thị | Tiết lộ và sử dụng ngoài phạm vi được phép |

Từ “người nhận” trong thiết kế cần hiểu bao gồm **người tải, người xem, tài khoản, tổ chức, dịch vụ, hệ thống và đối tác**. Một liên kết gửi đúng địa chỉ vẫn có thể bị người khác dùng nếu không có kiểm soát.

### 2.1. Vì sao dữ liệu phục vụ quyền có rủi ro đặc biệt cao?

Một gói trả lời quyền truy cập có thể tập hợp nhiều dữ liệu trong một nơi: thông tin tài khoản, tiến độ, nhận xét giáo viên, liên hệ, lịch sử hỗ trợ, log, dữ liệu suy luận, lựa chọn tiếp thị, nguồn và bên nhận. Nếu lộ, mức thiệt hại có thể lớn hơn lộ một bản ghi riêng lẻ.

Rủi ro càng cao khi tệp chứa:

- Dữ liệu của trẻ em hoặc người dễ bị tổn thương.
- Thông tin sức khỏe, hỗ trợ tiếp cận hoặc nội dung đặc biệt nhạy cảm.
- Thông tin tài chính/thanh toán thuộc phạm vi được phép cung cấp.
- Lịch sử vị trí, hành vi hoặc nhãn suy luận.
- Tệp nhóm chứa thông tin người khác.
- ID nội bộ, token hoặc chi tiết kỹ thuật có thể bị lạm dụng.

**Hậu quả đối với con người** cần là trọng tâm của thiết kế, không chỉ là số lượng byte hoặc số tệp đã gửi.

## 3. Bốn nguyên tắc cốt lõi để ngăn tiết lộ sai người

Một luồng xử lý quyền an toàn cần có bốn điểm tựa.

1. **Đúng chủ thể và thẩm quyền:** Biết ai đang yêu cầu và người đó có quyền đại diện cho ai.
2. **Đúng dữ liệu và phạm vi:** Chỉ tìm dữ liệu liên quan tới chủ thể đã xác minh; xem xét quyền của người khác và ngoại lệ hợp lệ.
3. **Đúng người nhận và kênh:** Chỉ giao dữ liệu tới điểm nhận đã được xác thực, bảo vệ, có kiểm soát.
4. **Đúng vòng đời:** Truy cập, link, token, bản sao và tài khoản dịch vụ chỉ tồn tại trong khoảng cần thiết; có bằng chứng và cơ chế xử lý sai sót.

Những nguyên tắc này phải xuất hiện **cả ở giao diện, backend, hệ thống bên nhận và quy trình hỗ trợ**, không chỉ trong checklist của nhân viên.

### 3.1. Sự an toàn không thay thế việc thực hiện quyền

Không được giải quyết nguy cơ lộ dữ liệu bằng cách **tự động từ chối mọi yêu cầu**, yêu cầu ai cũng nộp giấy tờ tùy thân hoặc trì hoãn vô thời hạn. Việc thực hiện quyền và bảo mật dữ liệu là hai nghĩa vụ phải được cân bằng theo luật. Các bước xác minh cần có lý do, tiêu chí và lộ trình thay thế cho trường hợp hợp lệ.

### 3.2. Cần đo cả sai cấp và từ chối sai

Một chương trình chỉ theo dõi “không có lần gửi nhầm nào” có thể bỏ sót hệ quả không mong muốn: người có quyền không thể hoàn tất yêu cầu vì quy trình xác minh quá nặng. Cần đo song song **tiết lộ sai người** và **rào cản đối với người yêu cầu hợp lệ**.

## 4. Mô hình mối đe dọa theo từng giai đoạn yêu cầu

~~~mermaid
flowchart LR
    A[Người gửi yêu cầu] --> B[Tiếp nhận và định danh]
    B --> C[Xác minh danh tính/quyền đại diện]
    C --> D[Ánh xạ đúng hồ sơ/dữ liệu]
    D --> E[Truy xuất đa nguồn]
    E --> F[Rà soát nội dung và người thứ ba]
    F --> G[Đóng gói, kiểm tra người nhận]
    G --> H[Phân phối qua kênh an toàn]
    H --> I[Thu hồi truy cập, xóa tệp tạm]
    I --> J[Hậu kiểm và giải trình]
~~~

| Giai đoạn | Mối đe dọa | Kiểm soát ưu tiên |
| --- | --- | --- |
| Tiếp nhận | Mạo danh, phishing, giả email | Kênh đã xác minh; không dựa vào tên hiển thị |
| Xác minh | Kẻ tấn công biết thông tin dễ đoán | Chọn bằng chứng đủ mạnh theo rủi ro |
| Ánh xạ hồ sơ | Trùng tên, email dùng chung, hợp nhất sai | ID ổn định và liên kết có bằng chứng |
| Truy xuất | Query không giới hạn tenant, join sai | Least privilege, ràng buộc subject/tenant trong truy vấn |
| Rà soát | Tài liệu chứa dữ liệu người khác | Review, redaction và đánh giá ngoại lệ |
| Đóng gói | Trộn kết quả hai case, đặt tên file nhầm | Case ID, kiểm tra manifest, cách ly staging |
| Phân phối | Gửi nhầm, link công khai, token rò rỉ | Kiểm tra người nhận, hạn link, kiểm soát quyền |
| Đóng case | Tệp ở thư mục chia sẻ, quyền chưa thu hồi | TTL, dọn tệp, hết hạn phiên/token |
| Hậu kiểm | Không biết ai tải hoặc bản nào được gửi | Audit tối thiểu, cảnh báo bất thường |

Thiết kế tốt tạo **nhiều lớp kiểm tra độc lập**. Chỉ dựa vào một lần nhân viên nhìn tên người nhận ở cuối quy trình là chưa đủ.

## 5. Phân biệt identification, authentication, authority và authorization

Bốn khái niệm dễ bị dùng lẫn nhau.

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Identification – xác định danh tính** | Người yêu cầu tự nhận là ai? | “Tôi là học viên có mã L102” |
| **Authentication – xác thực** | Có bằng chứng hợp lý rằng người gửi thật sự kiểm soát danh tính/tài khoản đó? | Đăng nhập bằng cơ chế xác thực được chấp nhận |
| **Authority – thẩm quyền đại diện** | Người này có quyền thay mặt chủ thể khác không? | Ủy quyền hợp lệ hoặc quan hệ đại diện theo luật |
| **Authorization – ủy quyền truy cập** | Người đã xác thực được phép xem dữ liệu nào, hành động nào? | Chỉ tải dữ liệu cá nhân thuộc case đã xác minh |

### 5.1. Biết mã học viên không chứng minh quyền

Mã học viên có thể in trên thẻ, xuất hiện trong tài liệu lớp hoặc email. Một người nhập đúng tên, ngày sinh và mã học viên chưa chắc có quyền xem hồ sơ. Cần đánh giá chất lượng bằng chứng, đặc biệt với dữ liệu nhạy cảm.

### 5.2. Đăng nhập đúng tài khoản không mặc nhiên có quyền của người khác

Giáo viên đăng nhập vào hệ thống và có quyền xem bài nộp để chấm điểm không tự động được yêu cầu/tải **toàn bộ hồ sơ đời tư** của học viên. Thẩm quyền theo nhiệm vụ khác với quyền đại diện thực hiện quyền dữ liệu.

### 5.3. Người có thẩm quyền cũng chỉ cần phạm vi phù hợp

Một người đại diện có thể có thẩm quyền với một số hoạt động nhưng không nhất thiết được xem tất cả thông tin riêng tư ở mọi bối cảnh. Phải xem văn bản/điều kiện đại diện và quyền của chủ thể, nhất là trẻ em hoặc người dễ bị tổn thương.

## 6. Xác minh danh tính tương xứng với rủi ro

**Xác minh càng nhiều dữ liệu không đồng nghĩa càng an toàn.** Việc đòi ảnh giấy tờ, thông tin sinh trắc hoặc địa chỉ cư trú cho mọi yêu cầu có thể tạo rủi ro mới và làm khó người có quyền.

Theo **GDPR Điều 12(6)**, khi controller có nghi ngờ hợp lý về danh tính người đưa ra yêu cầu quyền, controller có thể yêu cầu **thông tin bổ sung cần thiết** để xác nhận danh tính. Đây không phải giấy phép đòi giấy tờ ở mọi trường hợp.

### 6.1. Ma trận mức xác minh gợi ý

| Tình huống | Nguy cơ | Phương án cân nhắc |
| --- | --- | --- |
| Người dùng đang đăng nhập, phiên vừa xác thực, yêu cầu thông tin hồ sơ thông thường | Thấp hơn nếu phiên đáng tin | Tận dụng xác thực hiện tại và giao trong cổng |
| Người dùng yêu cầu qua email không liên kết hoặc chỉ nêu tên | Có thể mạo danh | Xác thực quyền kiểm soát tài khoản/kênh đã biết phù hợp |
| Xuất dữ liệu sức khỏe hoặc hồ sơ nhạy cảm | Hậu quả cao nếu lộ | Xác thực tăng cường tương xứng, kiểm tra kênh nhận |
| Người dùng mất thiết bị hoặc email cũ | Khó chứng minh bằng kênh cũ | Quy trình phục hồi có kiểm soát, nhiều bằng chứng phù hợp |
| Người đại diện yêu cầu thay trẻ em hoặc người khác | Nguy cơ sai thẩm quyền | Kiểm tra danh tính và căn cứ đại diện đúng phạm vi |
| Hệ thống phát hiện nhiều yêu cầu bất thường | Nguy cơ chiếm đoạt tài khoản hoặc lạm dụng | Review bổ sung, giới hạn truy cập và chống tự động hóa khi phù hợp |

Bảng này không đặt một phương pháp xác thực bắt buộc cho mọi luật. Nhóm privacy, an toàn thông tin và chủ sở hữu sản phẩm cần đánh giá **mức nhạy cảm, cách thức gửi, độ tin cậy của phiên và khả năng người dùng hợp lệ thực hiện quyền**.

### 6.2. Xác minh qua email cần thận trọng

Việc một email có vẻ giống địa chỉ trong hồ sơ không đủ khi:

- Tên hiển thị bị giả mạo.
- Email người dùng đã đổi hoặc bị chiếm quyền.
- Địa chỉ là hộp thư dùng chung của gia đình/nhóm.
- Một nhân viên đã gõ nhầm địa chỉ.
- Hệ thống tự điền địa chỉ cũ không còn do người dùng kiểm soát.

Trong trường hợp nhạy cảm, nên gắn việc bàn giao với **kênh đã xác thực**, có xác nhận phù hợp về điểm nhận, thay vì chỉ tin chuỗi ký tự email.

### 6.3. Không yêu cầu mật khẩu hoặc bí mật qua hỗ trợ

Nhân viên không nên xin mật khẩu đăng nhập, mã OTP còn hiệu lực hoặc khóa khôi phục bằng email/chat. Cơ chế xác minh phải được thiết kế để **chứng minh danh tính mà không chuyển bí mật xác thực cho nhân viên**.

## 7. Quyền đại diện, trẻ em và các quan hệ đặc biệt

Không phải người quen, người thân, giáo viên hay người quản lý nào cũng có thẩm quyền xem dữ liệu cá nhân đầy đủ của một người.

### 7.1. Các tình huống cần phân biệt

- **Người giám hộ/người đại diện theo pháp luật** của trẻ trong phạm vi điều kiện áp dụng.
- **Người đại diện theo ủy quyền** với phạm vi và thời hạn cụ thể.
- **Người hỗ trợ kỹ thuật** chỉ có nhiệm vụ khôi phục tài khoản.
- **Giảng viên** được xem dữ liệu học tập để dạy nhưng không mặc nhiên được xem thông tin y tế.
- **Người sử dụng lao động/đối tác đào tạo** có vai trò riêng đối với một phần hồ sơ.
- **Người thân có email liên hệ khẩn cấp** nhưng không mặc định có quyền nhận bản sao toàn bộ dữ liệu.

### 7.2. Quy trình kiểm tra thẩm quyền

1. Xác định **ai là chủ thể dữ liệu** và **ai đang gửi yêu cầu**.
2. Kiểm tra loại quan hệ được viện dẫn và văn bản/điều kiện áp dụng.
3. Xác minh danh tính người gửi theo mức tương xứng.
4. Xác định **phạm vi dữ liệu/quyền** mà người đại diện có thể yêu cầu.
5. Xem quyền riêng tư độc lập của trẻ/người được đại diện và các giới hạn liên quan.
6. Chỉ cung cấp qua kênh an toàn cho người được xác định đúng.
7. Ghi bằng chứng thẩm quyền tối thiểu, có lịch lưu giữ.

### 7.3. Tình huống đại diện hết hiệu lực

Một văn bản ủy quyền có thể hết hạn hoặc bị thu hồi. Hệ thống không nên dựa vào một cờ “representative=true” vĩnh viễn; cần quản lý **thời hạn, phạm vi và hiệu lực** phù hợp. Khi quyền đại diện thay đổi, các liên kết tải dữ liệu đã tạo cũng phải được rà soát hoặc thu hồi nếu không còn hợp lệ.

## 8. Tìm đúng hồ sơ: nguy cơ trùng tên và nhiều định danh

Một số dữ liệu về cùng người có thể gắn với email cũ, tài khoản cũ, ID thiết bị, mã CRM và định danh của đối tác. Trong khi đó, hai người khác nhau có thể **trùng tên, cùng ngày sinh hoặc cùng địa chỉ gia đình**.

### 8.1. Không dùng tên hiển thị làm khóa truy xuất

Ví dụ hệ thống có:

| Học viên | Tên hiển thị | Mã tài khoản | Email |
| --- | --- | --- | --- |
| A | Nguyễn An | learner-102 | an.a@example.invalid |
| B | Nguyễn An | learner-207 | an.b@example.invalid |

Nếu nhân viên tìm tên “Nguyễn An” rồi xuất kết quả đầu tiên, rủi ro cao. **Subject reference đã xác minh** phải là cơ sở tra cứu; nếu nguồn không dùng cùng ID, cần ánh xạ có bằng chứng.

### 8.2. Bằng chứng liên kết dữ liệu

Một hồ sơ liên kết có thể dựa trên:

- Lịch sử thay đổi email đã được xác minh.
- Mapping tài khoản qua quá trình di trú đã kiểm tra.
- Liên kết ID nhà cung cấp được tạo trong quy trình tích hợp tin cậy.
- Bằng chứng quản lý tài khoản, không phải chỉ trùng tên.
- Bước xác minh bổ sung khi cần cho trường hợp mơ hồ.

Một phép join có **khả năng đúng cao** chưa đủ khi hậu quả của việc gộp nhầm có thể nghiêm trọng. Cần quy định ngưỡng tin cậy và đưa các trường hợp mơ hồ tới review, thay vì xuất theo suy đoán.

### 8.3. Không tạo hồ sơ giám sát toàn diện chỉ để dễ trả lời quyền

Identity mapping nên dùng liên kết đã có và cần thiết, bảo vệ quyền truy cập. Xây thêm một “global tracking ID” để nối mọi hành vi người dùng có thể làm tăng rủi ro privacy. Cần thiết kế **khả năng tìm đúng dữ liệu** đồng thời **tránh liên kết dữ liệu ngoài mục đích hợp lệ**.

## 9. Cách ly tenant và quyền truy cập ở hệ thống nhiều tổ chức

Một nền tảng học có thể phục vụ nhiều trường học, doanh nghiệp hoặc tổ chức. Người quản lý của trường A được xử lý hồ sơ học viên thuộc phạm vi thẩm quyền, nhưng không thể tra cứu dữ liệu của trường B chỉ vì các bảng nằm chung cơ sở dữ liệu.

### 9.1. Lỗi phổ biến

Một API xuất dữ liệu nhận đầu vào:

~~~text
GET /privacy/export?learner_id=102
~~~

Nếu backend chỉ kiểm tra rằng người gửi có đăng nhập, không kiểm tra **tài khoản, tenant, quyền đại diện và phạm vi yêu cầu**, người gửi có thể đổi ID để lấy dữ liệu khác. Đây là kiểu rủi ro **Broken Object Level Authorization (BOLA/IDOR)**.

### 9.2. Nguyên tắc truy xuất an toàn

Cần kiểm tra tại backend:

1. Phiên/yêu cầu được xác thực phù hợp.
2. Subject được xác định từ trạng thái đã xác minh, không tin trực tiếp ID do client nhập.
3. Tenant và vai trò của người yêu cầu phù hợp với tài nguyên.
4. Quyền đại diện cụ thể nếu truy cập thay người khác.
5. Phạm vi case cho phép hệ thống truy xuất dữ liệu gì.
6. Mọi truy vấn tới adapter và provider dùng cùng giới hạn subject/tenant.
7. Kết quả được rà soát trước khi phân phối.

### 9.3. Pseudocode kiểm tra quyền

~~~text
function getPrivacyExport(request, case):
    requester = authenticate(request)

    if not case.isVerifiedFor(requester):
        return DENY

    if not case.hasApprovedSubjectBinding():
        return DENY

    if not case.authorizesRequestedScope(request):
        return DENY

    subject = case.verifiedSubjectReference
    tenant = case.verifiedTenantScope

    data = queryUsingLeastPrivilege(subject, tenant, case.scope)
    return sendToRestrictedReviewWorkspace(data)
~~~

Đây là ví dụ mô tả, chưa phải code production. Ngoài kiểm tra quyền, hệ thống còn cần rà soát dữ liệu người khác, giới hạn hợp lệ và kênh bàn giao.

### 9.4. Không để frontend quyết định quyền

Ẩn nút xuất dữ liệu của học viên B trên giao diện là chưa đủ. Backend, job bất đồng bộ, API download và storage phải kiểm tra lại quyền. Một tài khoản có thể gửi request trực tiếp mà không qua các thao tác frontend.

## 10. Gắn ràng buộc case – subject – scope – recipient

Một lỗi khó phát hiện xảy ra khi các hệ thống xử lý yêu cầu lưu các thuộc tính tách rời:

- Case ID đúng.
- Subject ID đúng ở một bước nhưng bị thay bởi bộ lọc UI.
- File xuất đúng dữ liệu nhưng gắn nhầm tên.
- Email nhận được chỉnh ở bước cuối.
- Link tải chỉ kiểm tra người có link.

Để giảm rủi ro, nên xem **case, người yêu cầu, chủ thể dữ liệu, phạm vi được duyệt, phiên bản phản hồi và kênh nhận** như một tập ràng buộc xuyên suốt quy trình.

### 10.1. Mô hình dữ liệu kiểm soát minh họa

~~~yaml
# Ví dụ học tập, không phải schema bắt buộc.
case_id: dsar-case-example-101
right_type: access
requester_ref: authenticated_requester_101
subject_ref: verified_subject_101
representative:
  status: none
verified_tenant_scope: tenant_example_alpha
approved_scope:
  - account_profile
  - learning_progress
recipient:
  type: authenticated_subject_portal
  subject_ref: verified_subject_101
package:
  manifest_status: pending_review
  third_party_redaction: pending_review
delivery:
  authorization_check: required_at_download
  expiry: policy_controlled
audit:
  purpose: rights_request_fulfilment
  retention: approved_schedule
~~~

Giá trị **pending_review** phải được hoàn thiện trước khi gói được chuyển sang trạng thái có thể phát hành. Trường recipient không nên chỉ là một chuỗi email có thể sửa mà không qua xác nhận.

### 10.2. Kiểm tra chéo trước khi phát hành

Một bước phê duyệt nên so sánh:

- Chủ thể của yêu cầu sau xác minh.
- Chủ thể trong metadata của từng nguồn dữ liệu.
- Tenant và phạm vi.
- ID gói/tệp cùng phiên bản được duyệt.
- Điểm nhận cuối và cơ chế xác thực điểm nhận.
- Tình trạng redaction, kiểm tra nội dung và các ngoại lệ.
- Thời hạn truy cập và cách dọn dữ liệu.

Nếu bất kỳ ràng buộc nào không khớp, **dừng giao** để điều tra thay vì tự chọn “có vẻ gần nhất”.

## 11. Thu thập dữ liệu đa nguồn mà không trộn hai hồ sơ

Một yêu cầu quyền có thể kéo dữ liệu từ CSDL học tập, CRM, ticket hỗ trợ, logs, kho phân tích, nhà cung cấp email và AI. Mỗi nguồn có schema và định danh khác nhau.

~~~mermaid
flowchart TD
    A[Case đã xác minh] --> B[Identity/tenant binding]
    B --> C[DSAR orchestrator giới hạn quyền]
    C --> D[Account adapter]
    C --> E[Learning adapter]
    C --> F[Support/CRM adapter]
    C --> G[Analytics/AI adapter]
    C --> H[Processor adapter]
    D --> I[Staging riêng theo case]
    E --> I
    F --> I
    G --> I
    H --> I
    I --> J[Kiểm tra subject, tenant, nguồn và redaction]
    J --> K[Gói dữ liệu được duyệt]
    K --> L[Bàn giao có xác thực và hết hạn]
~~~

### 11.1. Một adapter phải biết giới hạn của mình

Một adapter không nên trả mọi record có cùng tên hiển thị. Kết quả có thể kèm metadata giúp review:

~~~json
{
  "case_ref": "dsar-case-example-101",
  "source": "learning_progress",
  "verified_subject_ref": "learner_101",
  "tenant_ref": "tenant_example_alpha",
  "record_count": 2,
  "data": [
    {
      "lesson_code": "PRIVACY-INTRO",
      "progress": "completed"
    },
    {
      "lesson_code": "SECURITY-FOUNDATIONS",
      "progress": "in_progress"
    }
  ]
}
~~~

Đây là dữ liệu giả lập. Với hệ thống thật, metadata không thay thế quyền và kiểm chứng nội dung, nhất là khi nguồn có ID lỗi hoặc dữ liệu nhập thủ công.

### 11.2. Giữ ranh giới giữa các case

Một thư mục staging dùng chung cho mọi yêu cầu có thể dẫn đến:

- Tệp kết quả case A bị gộp vào case B.
- File cũ có cùng tên ghi đè file mới.
- Nhân viên tải nhầm một ZIP.
- Job retry lấy nhầm output của phiên trước.

Nên dùng **định danh case bất biến, vùng lưu cách ly, tên gói không mơ hồ, quyền riêng theo case và kiểm tra manifest**. Không chỉ dựa vào việc đặt tên file gồm tên người dùng.

## 12. Không tiết lộ dữ liệu của người khác trong một hồ sơ có nhiều người

Đúng chủ thể được yêu cầu chưa bảo đảm đúng phạm vi thông tin được gửi. Một tệp bài nhóm, ghi chú giảng viên, email hỗ trợ hoặc chat có thể chứa dữ liệu cá nhân của **nhiều người**.

### 12.1. Ví dụ bài nhóm

Người học A xin bản sao dữ liệu đánh giá bài nhóm. Tài liệu chứa:

- Điểm, nhận xét và mức tham gia của A.
- Email và số điện thoại của B.
- Nhận xét riêng về C.
- Thông tin nghiệp vụ của giảng viên.

Nếu gửi nguyên tài liệu, A có thể nhận dữ liệu B/C không cần thiết cho quyền của A. Nếu che toàn bộ, A lại có thể không biết những thông tin liên quan chính mình.

### 12.2. Đánh giá theo từng phần

1. Xác định dữ liệu cá nhân **liên quan A**.
2. Xác định dữ liệu của người khác trong cùng ngữ cảnh.
3. Đánh giá quyền và tự do của người khác, cùng ngoại lệ pháp lý áp dụng.
4. Tìm phương án **trích xuất, che hoặc tách** phù hợp mà vẫn bảo đảm nội dung hữu ích.
5. Kiểm tra bản sau xử lý bằng công cụ và con người khi cần.
6. Ghi nhận lý do giới hạn ở mức có thể giải trình.

Theo **GDPR Điều 15(4)**, quyền nhận bản sao không được ảnh hưởng bất lợi tới quyền và tự do của người khác. Quy định này **không cho phép từ chối toàn bộ một cách tự động** khi tài liệu có dữ liệu hỗn hợp; cần đánh giá các biện pháp phù hợp và luật áp dụng.

### 12.3. Redaction phải thật sự loại được nội dung khỏi bản xuất

Với PDF, ảnh hoặc tài liệu điện tử, đặt một hình chữ nhật đen đè lên chữ đôi khi vẫn để phần văn bản bên dưới có thể **copy, tìm kiếm hoặc trích xuất**. Cần dùng cơ chế redaction thật và kiểm tra lớp văn bản, metadata, ghi chú, lịch sử chỉnh sửa hoặc tệp đính kèm.

Với file CSV/JSON, không chỉ giấu cột trong giao diện khi trường vẫn nằm trong file tải. Với ảnh, kiểm tra metadata và nội dung ở vùng bị che. Đối với bản xuất có nguy cơ cao, cần **kiểm tra lại file thành phẩm** như một người nhận thực sự có thể mở, tìm và trích nội dung.

## 13. Rà soát dữ liệu nhạy cảm và trường kỹ thuật nguy hiểm

Một bản sao dữ liệu cá nhân có thể vô tình chứa token xác thực, cookie phiên, khóa API, mật khẩu trong ghi chú hỗ trợ, đường dẫn lưu trữ nội bộ hoặc dữ liệu đặc biệt nhạy cảm.

### 13.1. Nguyên tắc cân bằng

Không nên tùy tiện xóa nội dung chỉ vì có vẻ bất lợi cho tổ chức, nhưng cũng **không gửi bí mật kỹ thuật còn hiệu lực qua kênh thiếu kiểm soát**. Cần đánh giá dữ liệu có thuộc phạm vi quyền, có giới hạn hợp pháp nào, có thể cung cấp thông tin hữu ích theo phương án an toàn khác không.

### 13.2. Những trường cần kiểm tra đặc biệt

| Loại nội dung | Nguy cơ | Hướng xử lý |
| --- | --- | --- |
| Token phiên hoặc liên kết reset password | Chiếm đoạt tài khoản nếu rò rỉ | Tránh ghi nhận từ đầu; bảo vệ hoặc vô hiệu hóa token, đánh giá phạm vi cung cấp |
| Password hoặc secret trong ticket | Lộ tài khoản/hệ thống | Xử lý sự cố bảo mật; không xuất thô mặc định |
| Thông tin sức khỏe | Tác động riêng tư cao | Xác minh/kênh giao tăng cường theo rủi ro |
| Dữ liệu trẻ em | Tổn hại đáng kể khi lộ | Xác minh quyền đại diện và kênh phù hợp |
| Danh sách email người khác | Tiết lộ trái phạm vi | Redaction hoặc tách dữ liệu |
| Địa chỉ, vị trí, lịch sử hoạt động | Có thể suy ra đời tư | Chỉ giao cho người có quyền và đúng phạm vi |
| Định danh nhà cung cấp | Có thể gây liên kết chéo hoặc tiết lộ bí mật | Đánh giá thông tin cần cung cấp và cách giải nghĩa |
| Ghi chú điều tra | Có thể có thông tin người khác hoặc ngoại lệ | Rà soát điều khoản luật phù hợp; không tự từ chối toàn bộ |

### 13.3. Không đưa dữ liệu thừa vào gói “cho chắc”

Một phản hồi về trạng thái nhận bản tin có thể chỉ cần trạng thái, lịch sử lựa chọn và thông tin xử lý liên quan. Không cần xuất cả hệ thống marketing và danh sách liên hệ khác. **Tối thiểu hóa trong bước bàn giao** giúp giảm hậu quả nếu có lỗi gửi nhầm.

## 14. Cung cấp dữ liệu qua cổng tự phục vụ

Một **cổng tự phục vụ** có thể là kênh an toàn nếu được thiết kế đúng, nhưng tên gọi “portal” không tự chứng minh rằng quyền đã chặt.

### 14.1. Kiểm soát cần xem xét

- Người dùng phải **được xác thực phù hợp** với dữ liệu nhạy cảm sẽ tải.
- Backend kiểm tra **đúng subject và case** khi yêu cầu tạo gói.
- Backend **kiểm tra lại quyền lúc tải**, không chỉ lúc tạo link.
- Gói được gắn với người yêu cầu và phạm vi đã duyệt.
- Không cho đổi ID case/tệp để truy cập gói của người khác.
- Phiên tải có thời hạn, các cơ chế bảo vệ phiên và chính sách thiết bị phù hợp.
- Link tải không hiện trong trang/công cụ mà bên không có quyền có thể truy cập.
- Gói có thời hạn khả dụng và được xóa khỏi staging theo lịch.
- Có nhật ký hành động ở mức cần cho điều tra/giải trình.

### 14.2. Tách quyền xem trạng thái và quyền tải dữ liệu

Một nhân viên hỗ trợ có thể cần xem **case đang xử lý đến đâu** nhưng không cần xem toàn bộ tệp phản hồi chứa dữ liệu nhạy cảm. Nên tạo quyền khác nhau cho:

- Xem trạng thái case.
- Thực hiện xác minh danh tính.
- Truy vấn/biên soạn dữ liệu.
- Rà soát redaction và ngoại lệ.
- Phê duyệt gói.
- Giao gói cho chủ thể.
- Xem nhật ký và hậu kiểm.

**Least privilege** làm giảm rủi ro nhân viên tò mò, tài khoản bị lộ hoặc thao tác nhầm.

## 15. Liên kết tải, token và thời hạn truy cập

Gửi một đường link có thể tiện lợi, nhưng **link có thể bị chuyển tiếp, chụp màn hình, ghi vào log, lịch sử trình duyệt hoặc hệ thống phân tích**.

### 15.1. Link có phải là “chìa khóa” duy nhất?

Một URL dựa trên token ngẫu nhiên khó đoán có thể giảm rủi ro đoán URL, nhưng nếu **ai có link cũng tải được**, thì link trở thành một dạng **bearer credential**. Tùy mức nhạy cảm, nên cân nhắc ràng buộc link với **người dùng đã xác thực/case, phạm vi, thời hạn, số lượt hoặc cơ chế xác nhận bổ sung**.

### 15.2. Các biện pháp kỹ thuật minh họa

| Biện pháp | Mục đích | Cảnh báo |
| --- | --- | --- |
| HTTPS/TLS | Bảo vệ dữ liệu khi truyền | Không ngăn gửi đúng file tới sai người |
| Token khó đoán | Giảm khả năng đoán link | Không thay thế xác minh và phân quyền |
| Link hết hạn | Giảm cửa sổ lộ | Link hết hạn vẫn có thể lộ trước khi hết |
| Kiểm tra quyền ở backend | Ngăn IDOR/BOLA | Không chỉ kiểm tra ở frontend |
| Link một lần hoặc giới hạn lượt | Hạn chế sử dụng lại khi phù hợp | Cần xử lý download thất bại và trải nghiệm người dùng |
| Thu hồi link | Khóa truy cập khi phát hiện sai sót | Phải hoạt động được trên storage/CDN/cache liên quan |
| Gói mã hóa | Hạn chế rủi ro nếu tệp bị chuyển tiếp | Mật khẩu/khóa phải truyền qua kênh riêng phù hợp |
| Giới hạn thời gian gói tồn tại | Giảm bản sao dữ liệu | Không để bản backup tạm thiếu quản lý |

### 15.3. Không để token lộ trong môi trường quan sát

Tránh gửi URL đầy đủ chứa token vào analytics, hệ thống crash reporting, referrer, log thông thường hoặc ticket mở rộng. Không tự động gắn toàn bộ URL download vào sự kiện “người dùng đã tải”.

### 15.4. Quy trình thu hồi phải được thử trước

Nếu gửi nhầm link, tổ chức cần biết **có thể thu hồi ở đâu**, mất bao lâu để hệ thống thực thi và cache/CDN có tiếp tục phục vụ tệp không. Không nên hứa “đã thu hồi” khi mới tắt một nút trong UI nhưng object trên storage vẫn tải được công khai.

## 16. Gửi dữ liệu qua email và các kênh khác

Email thuận tiện nhưng dễ sai người nhận do autocomplete, forwarding, hộp thư dùng chung, địa chỉ cũ hoặc thiết bị/hộp thư bị chiếm quyền.

### 16.1. Một số mô hình cần cân nhắc

- Gửi **thông báo rằng dữ liệu đã sẵn sàng** và yêu cầu người dùng đăng nhập cổng an toàn để tải.
- Gửi **tệp mã hóa** qua kênh cho phép, truyền thông tin mở tệp qua kênh độc lập phù hợp.
- Dùng dịch vụ trao đổi tài liệu có **xác thực và thời hạn** nếu chức năng cổng không khả thi.
- Gửi trực tiếp trong những tình huống được đánh giá có mức rủi ro chấp nhận được và điều kiện pháp lý/kỹ thuật phù hợp.

**Không có một kênh nào an toàn tuyệt đối.** Cần đánh giá mức nhạy cảm, khả năng người dùng truy cập, khả năng kiểm soát người nhận và rủi ro lộ.

### 16.2. Kiểm tra địa chỉ không chỉ là nhìn chuỗi email

Nếu một email khác địa chỉ đã xác minh, tổ chức không nên tự động dùng nó chỉ vì người yêu cầu gõ trong form. Cần cơ chế xác nhận điểm nhận theo rủi ro.

Kiểm tra:

1. Địa chỉ có liên kết đáng tin với người đã xác minh không?
2. Đây là email cá nhân, email doanh nghiệp có thể bị quản trị bởi tổ chức khác hay hộp thư dùng chung?
3. Người gửi có chủ động chọn kênh này không?
4. Nội dung có dữ liệu của người khác hoặc thông tin đặc biệt nhạy cảm?
5. Có phương án cổng an toàn ít rủi ro hơn không?

### 16.3. Cẩn thận với CC, BCC và nhóm chat

Một yêu cầu hỗ trợ có thể được chuyển trong chuỗi email kèm nhiều người nhận. Gửi file trả lời vào nguyên chuỗi đó có thể tiết lộ dữ liệu cho cả nhóm. Cần **tách kênh liên hệ về trạng thái** khỏi **kênh chuyển dữ liệu cá nhân** và không tự động trả lời tất cả.

Không dùng các kênh chat nhóm rộng hoặc thư mục dùng chung để phát gói DSAR nếu chưa xác định đầy đủ quyền xem và cơ chế thu hồi.

## 17. Gói phản hồi và kiểm tra trước khi giao

Một gói dữ liệu được tạo đúng vẫn có thể gửi nhầm vì **tên file, ID case hoặc bản đính kèm** bị trộn. Cần có quy trình kiểm tra thành phẩm.

### 17.1. Manifest nội bộ

~~~yaml
# Manifest nội bộ minh họa, không gửi nguyên cho người dùng nếu chứa bí mật không cần.
package_id: pkg_example_101_v2
case_id: dsar_case_101
subject_ref: learner_101
requester_ref: requester_101
tenant_ref: school_alpha
version: 2
datasets:
  - account_profile
  - learning_progress
review:
  third_party_content: checked
  sensitive_data_scope: checked
  exceptions: documented_if_any
  intended_recipient: verified_requester_101
  approval: required_before_release
delivery:
  method: authenticated_portal
  authorization_at_download: required
  expiry: defined_by_policy
~~~

**Ý nghĩa:** Mọi nguồn dữ liệu trong gói phải khớp với subject/tenant đã xác minh, và thông tin người nhận được khóa theo kết quả xác minh. Không tự tin rằng tên tệp có chữ “A” nghĩa nội dung chắc chắn của A.

### 17.2. Kiểm tra hai người đối với trường hợp rủi ro cao

Một bước người thứ hai rà soát độc lập có thể hữu ích khi:

- Gói chứa dữ liệu sức khỏe, trẻ em hoặc nội dung đặc biệt nhạy cảm.
- Phải ghép dữ liệu từ nhiều hệ thống có mapping phức tạp.
- Có dữ liệu của người thứ ba cần redaction.
- Có nhiều người cùng tên, email dùng chung hoặc quan hệ đại diện phức tạp.
- Xuất số lượng lớn bản ghi hoặc qua kênh không thường dùng.

**Không nhất thiết** mọi yêu cầu dữ liệu đơn giản phải đợi hai người ký thủ công. Nên chọn kiểm soát theo rủi ro và có thể tự động hóa việc so khớp những ràng buộc có thể kiểm tra máy.

### 17.3. Hạn chế lỗi do thủ công

Một nhân viên tải ba tệp cùng tên “response.zip” vào Downloads rồi đính kèm file đầu tiên có thể gây sự cố. Thiết kế công cụ nên **không cho chọn tệp tùy ý từ máy cá nhân**, mà lấy đúng package ID đã duyệt từ staging và khóa recipient được xác minh.

## 18. Thiết kế quy trình hai giai đoạn: chuẩn bị và phát hành

Không nên để cùng một bước tự động vừa **gom dữ liệu rộng** vừa **gửi ngay tới người dùng** mà không có kiểm tra tương xứng.

### 18.1. Giai đoạn chuẩn bị

- Xác minh chủ thể và phạm vi.
- Truy xuất từ nguồn có quyền giới hạn.
- Gom dữ liệu vào vùng staging riêng theo case.
- Xử lý bản ghi có người khác, bí mật và ngoại lệ.
- Đối chiếu đủ nguồn và tính đúng dữ liệu.
- Tạo manifest và phiên bản phản hồi.

### 18.2. Giai đoạn phát hành

- Kiểm tra sự phê duyệt phù hợp.
- Kiểm tra lại **case – subject – recipient – scope**.
- Tạo đường giao có xác thực và thời hạn.
- Gửi thông báo ít dữ liệu, không đính kèm nội dung nhạy cảm khi không cần.
- Ghi nhận lần bàn giao mà không sao chép toàn bộ dữ liệu vào log.
- Thu hồi và dọn tệp tạm khi hoàn thành.

### 18.3. Khi nào tự động hóa?

Một gói dữ liệu đơn giản từ tài khoản đã đăng nhập có thể xử lý tự động nếu kiểm tra được **đúng chủ thể, đúng dữ liệu, không có người khác, đúng kênh**. Trường hợp phức tạp cần review. Mục tiêu là **an toàn và thực hiện quyền kịp thời**, không phải tối đa số bước thủ công.

## 19. Xử lý yêu cầu bất đồng bộ và trạng thái thay đổi

DSAR có thể mất thời gian truy xuất từ nhiều hệ thống. Trong khoảng đó:

- Người dùng đổi email hoặc tài khoản.
- Người đại diện bị thu hồi quyền.
- Case được gán cho nhân viên khác.
- Gói được tạo nhiều phiên bản.
- Vendor gửi dữ liệu muộn.
- Quyền truy cập hoặc phạm vi yêu cầu thay đổi.
- Job cũ hoàn tất sau khi case đã đóng.

### 19.1. Chống kết quả cũ ghi đè kết quả mới

Mỗi gói nên có **case ID, phiên bản và trạng thái phát hành**. Job trễ với kết quả phiên bản 1 không được tự thay thế gói phiên bản 2 đã rà soát; việc retry không được gửi lại link hoặc email sau khi gói đã thu hồi.

### 19.2. Kiểm tra quyền tại thời điểm giao

Một người được ủy quyền lúc đầu nhưng ủy quyền hết hiệu lực trước khi tải: hệ thống cần đánh giá lại theo điều kiện áp dụng. **Quyền lúc khởi tạo yêu cầu không nhất thiết là quyền vĩnh viễn đối với một link tải**.

### 19.3. Tránh TOCTOU

**Time-of-check to time-of-use (TOCTOU)** là khoảng cách giữa lúc kiểm tra và lúc thực hiện thao tác. Ví dụ: kiểm tra recipient khi tạo package, sau đó một nhân viên sửa địa chỉ nhận trước khi gửi. Nên ràng buộc phiên bản của các trường quan trọng và kiểm tra lại ngay trước thao tác giao/tải.

## 20. Quản lý file tạm, cache, log và backup

Một sự cố tiết lộ sai người có thể xảy ra trước khi người dùng nhận kết quả: tệp tạm chứa dữ liệu từ nhiều học viên bị đặt trong thư mục chia sẻ, hoặc bản export tự đẩy tới hệ thống log có quyền rộng.

### 20.1. Cần kiểm soát những nơi dữ liệu có thể nằm

| Vị trí | Rủi ro | Biện pháp |
| --- | --- | --- |
| Workspace của nhân viên | File để trong Downloads hoặc ổ dùng chung | Hạn chế tải local, TTL/dọn file, quản lý thiết bị |
| Staging backend | Lỗi phân quyền object hoặc cùng tên file | Cách ly case, quyền hẹp, mã hóa |
| Object storage | Bucket công khai hoặc presigned URL quá rộng | Kiểm soát quyền, thời hạn, xác thực ở lớp phù hợp |
| Hàng đợi xử lý | Payload chứa dữ liệu thô, bản ghi kẹt | Metadata tối thiểu, giới hạn quyền, TTL |
| Email/chat | Gửi nhầm, forwarding, lịch sử rộng | Kênh giao an toàn, không đính kèm thừa |
| Log/APM | Ghi nội dung phản hồi, token hoặc link | Redaction tại nguồn, allowlist metadata |
| CDN/cache | Tệp tiếp tục phục vụ sau thu hồi | Kiểm soát cache, thu hồi và thử lại |
| Backup | Bản xuất tạm được sao lưu ngoài ý muốn | Phạm vi backup/retention riêng, dọn và phục hồi an toàn |
| Nhà cung cấp | File tồn tại trong ticket hay storage của vendor | Hợp đồng, quy trình hỗ trợ, xóa và bằng chứng |

### 20.2. Nguyên tắc lưu bằng chứng tối thiểu

Có thể cần ghi **ai xử lý, case nào, bản nào được giao, khi nào, trạng thái và kết quả xác nhận**, nhưng không cần giữ một bản sao toàn bộ gói DSAR vô thời hạn để “phòng khi kiểm tra”.

Audit log cũng có thể là dữ liệu cá nhân. Nó cần mục đích, quyền, thời hạn và bảo vệ riêng.

### 20.3. Khôi phục backup không được tái công khai link cũ

Khi khôi phục một hệ thống, không được làm sống lại token tải, quyền đã thu hồi hoặc gói đã hết hạn theo trạng thái trước đó. Cần có thử nghiệm restore và logic xác định **nguồn trạng thái hiện hành**.

## 21. Nhà cung cấp, processor và đối tác: ngăn tiết lộ qua chuỗi xử lý

Bộ phận privacy có thể yêu cầu nhà cung cấp email, analytics, hệ thống quản lý học tập hoặc AI truy xuất dữ liệu. Nếu yêu cầu hỗ trợ gửi **toàn bộ hồ sơ người học** cho vendor dù họ chỉ cần một subject reference, tổ chức đã tạo thêm điểm lộ không cần.

### 21.1. Xác định vai trò

- **Controller:** chịu trách nhiệm xác định mục đích/điều kiện xử lý và cơ chế thực hiện quyền theo luật áp dụng.
- **Processor:** xử lý theo chỉ dẫn và nghĩa vụ tương ứng, hỗ trợ cung cấp dữ liệu khi cần.
- **Subprocessor:** bên xử lý phụ được cho phép, có ràng buộc liên quan.
- **Controller độc lập:** tự quyết mục đích/phương tiện trong phạm vi của họ; có nghĩa vụ riêng và cần cơ chế phối hợp/giải thích phù hợp.

Không dựa duy nhất vào nhãn “nhà cung cấp” để kết luận ai được truy cập gì.

### 21.2. Yêu cầu gửi cho nhà cung cấp

Một ticket hỗ trợ tới processor nên chứa **case reference, subject/vendor reference, hệ thống, loại dữ liệu cần truy xuất và kênh hồi đáp an toàn**; không mặc định kèm ảnh hộ chiếu và bản sao toàn bộ hồ sơ.

### 21.3. Hợp đồng và kiểm soát vận hành

Các điều khoản/thực hành cần xem gồm:

- Xác thực người đại diện của controller khi gửi yêu cầu.
- Cơ chế đối chiếu subject ID và tenant.
- Giới hạn nhân viên vendor được xem dữ liệu.
- Kênh trả dữ liệu mã hóa hoặc được xác thực.
- Hạn xử lý nội bộ để controller đáp ứng nghĩa vụ thời hạn.
- Không dùng dữ liệu DSAR cho mục đích riêng không được phép.
- Quản lý subprocessor, bản sao, log và xóa tệp tạm.
- Thông báo/phối hợp khi nhà cung cấp phát hiện gửi nhầm.
- Kết quả thử kiểm soát và bằng chứng đã thực hiện.

Một hợp đồng tốt không thay thế **kiểm thử API, quyền, payload và quy trình nhân viên**.

## 22. Yêu cầu từ nhiều kênh và rủi ro social engineering

Kẻ gian có thể tận dụng tính cấp bách, sự đồng cảm hoặc quy trình hỗ trợ để lấy dữ liệu người khác. Ví dụ họ tự nhận là phụ huynh, luật sư, quản lý trường hoặc “người phụ trách khẩn cấp”.

### 22.1. Những dấu hiệu cần xem

- Yêu cầu gửi dữ liệu tới email khác với tài khoản đã xác minh, kèm lý do gấp.
- Người gửi đòi bỏ qua xác minh hoặc dùng liên kết không kiểm soát.
- Kẻ yêu cầu biết nhiều chi tiết cá nhân nhưng không có bằng chứng kiểm soát tài khoản.
- Thư giả mạo nhân viên cấp cao hoặc cơ quan có thẩm quyền.
- Tài khoản mới thay đổi phương thức khôi phục rồi lập tức yêu cầu xuất dữ liệu.
- Nhiều yêu cầu về nhiều người từ cùng nguồn hoặc kênh bất thường.

Không nên tự kết luận mọi tình huống bất thường là gian lận; người dùng thật có thể mất quyền truy cập tài khoản, chuyển nơi ở hoặc cần hỗ trợ. Hãy dùng **quy trình thay thế an toàn và xem xét con người**.

### 22.2. Mẫu phản hồi hỗ trợ có kiểm soát

> “Để bảo vệ thông tin cá nhân, chúng tôi cần xác minh đúng người hoặc thẩm quyền đại diện trước khi cung cấp bản sao. Bạn có thể sử dụng phương thức xác minh trong kênh hỗ trợ an toàn. Chúng tôi sẽ chỉ yêu cầu thông tin cần thiết cho việc xác minh.”

Không nên trả lời bằng cách tiết lộ thêm dữ liệu để hỏi xác nhận, chẳng hạn “Bạn có đúng là người đang học lớp X và có tình trạng sức khỏe Y không?” qua một kênh chưa xác thực.

### 22.3. Yêu cầu do người có quyền lực gửi

Một chỉ đạo từ cấp quản lý hoặc đối tác lớn không tự cho phép phá vỡ điều kiện xử lý. Cần xác minh thẩm quyền và luật áp dụng; nếu có yêu cầu pháp lý/cơ quan thẩm quyền, xử lý theo quy trình riêng thay vì nhầm với yêu cầu quyền truy cập của chủ thể dữ liệu.

## 23. Thời hạn xử lý quyền và sự an toàn phải cùng được theo dõi

Tổ chức không nên dùng bảo mật làm lý do kéo dài vô hạn. Ngược lại, áp lực thời hạn không được khiến nhân viên gửi gói dữ liệu chưa xác minh.

### 23.1. Ví dụ GDPR

GDPR Điều 12(3) quy định controller phản hồi về hành động đối với yêu cầu quyền **không chậm trễ không cần thiết và trong một tháng từ khi nhận yêu cầu**, với điều kiện gia hạn nhất định khi phức tạp hoặc có nhiều yêu cầu. Điều 12(6) liên quan thông tin bổ sung để xác nhận danh tính khi có nghi ngờ hợp lý.

Những điều khoản trên không nên được giản lược thành: “cứ còn hai ngày tới deadline thì gửi dữ liệu ngay”. Cần quy trình quản lý mốc thời gian, cảnh báo sớm và phân tầng ưu tiên để vừa đúng hạn vừa an toàn. Không mặc định hạn một tháng của GDPR là hạn tại Việt Nam.

### 23.2. Thiết lập SLA nội bộ

Các mốc nội bộ có thể gồm:

- Thời gian nhận và phân loại yêu cầu.
- Thời gian chuyển đầu mối xác minh.
- Thời gian xác định hệ thống chứa dữ liệu.
- Thời gian xử lý redaction và ngoại lệ.
- Thời gian nhà cung cấp phản hồi.
- Thời gian kiểm tra kênh bàn giao.
- Thời gian xử lý lỗi và escalation.

Các mốc phải phục vụ thời hạn pháp lý thực tế; không được tạo cơ chế “đóng ticket đúng SLA” trong khi dữ liệu chưa thực sự được giao an toàn.

## 24. Kiểm thử kỹ thuật: đúng người, đúng dữ liệu, đúng quyền

Các bài kiểm thử cần chứng minh từ backend rằng người không có quyền **không thể** đọc hoặc tải dữ liệu của người khác, ngay cả khi biết ID, URL hoặc tên file.

### 24.1. Bộ tình huống kỹ thuật

| Test case | Thao tác kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| **Cross-user export** | A thử truy xuất case/package của B | Bị từ chối; không lộ dữ liệu hoặc sự tồn tại nhạy cảm |
| **Cross-tenant export** | Admin trường A dùng ID của trường B | Bị chặn ở backend và adapter |
| **Recipient tampering** | Client thay email người nhận trong request cuối | Phải qua xác minh/ủy quyền theo quy trình; không gửi tùy ý |
| **Expired link** | Dùng link sau hạn | Không thể tải |
| **Revoked link** | Dùng link vừa thu hồi | Không thể tải kể cả qua đường cache phải kiểm soát |
| **Logout/session switch** | A đăng xuất rồi B đăng nhập và dùng link của A | Không có quyền tải dữ liệu A |
| **Case version mismatch** | Job cũ phát gói phiên bản trước | Không được phát hành thay bản đã duyệt |
| **Duplicate job** | Retry sự kiện tạo gói | Không tạo và gửi nhầm gói khác |
| **ID collision** | Hai người trùng tên hoặc email dùng chung | Không tự động hợp nhất hồ sơ |
| **Representative expiry** | Ủy quyền hết hiệu lực trước download | Áp dụng quyền hiện hành theo điều kiện |
| **Third-party content** | Bài nhóm có dữ liệu B/C | Không lộ ngoài phạm vi được phép |
| **PDF redaction** | Thử copy/tìm text dưới vùng che | Nội dung cần che không truy xuất được |
| **Vendor return** | Nhà cung cấp gửi dữ liệu khác tenant | Bị phát hiện và cách ly |
| **Link in logs** | Quan sát log và referrer | Không lộ token hoặc URL nhạy cảm |

### 24.2. Dữ liệu kiểm thử phải an toàn

Dùng **dữ liệu tổng hợp/giả lập** để tạo người có tên giống, hai tenant, email cũ và tệp nhóm. Không cần sao chép dữ liệu người dùng thực vào môi trường QA để kiểm tra việc gửi nhầm.

### 24.3. Kiểm thử thuộc tính thay vì chỉ luồng “thành công”

Các bất biến hữu ích:

~~~text
For every delivered package:
    package.subject == verified_case.subject
    package.tenant == verified_case.tenant_scope
    recipient.authorized_for(verified_case, package)
    package.version == approved_version
    package.third_party_review == complete
    download.authorization_check == passed
    download.not_expired == true
~~~

Khi một bất biến không đạt, hành động **không được phát hành** và phải ghi sự kiện đủ để điều tra mà không log nội dung dữ liệu.

## 25. Theo dõi vận hành và chỉ số phát hiện sai lệch

Một hệ thống cần biết có phát sinh hiện tượng bất thường sau triển khai hay không.

| Chỉ số | Tín hiệu cần quan tâm | Lưu ý |
| --- | --- | --- |
| Số lần download bị từ chối do sai subject/tenant | Có thể có tấn công hoặc bug mapping | Không ghi dữ liệu gói vào log |
| Số case cần xác minh bổ sung | Đo rủi ro mạo danh | Không tự đồng nhất với gian lận |
| Tỷ lệ dữ liệu vendor sai định danh | Chất lượng ánh xạ dữ liệu | Cần kiểm tra lỗi do di trú/đổi ID |
| Số gói phải thu hồi | Rủi ro trong quá trình bàn giao | Điều tra nguyên nhân, không chỉ giảm số đếm |
| Số link còn tồn tại sau hạn | Rủi ro truy cập lâu dài | Kiểm tra storage/CDN và cache |
| Số lỗi redaction | Bản sao có dữ liệu người khác | Cần review và công cụ phù hợp |
| Thời gian tệp staging tồn tại | Khả năng có bản sao lưu quá hạn | Có tiêu chí theo chính sách |
| Tỷ lệ phản hồi đúng hạn | Bảo đảm quyền được thực hiện | Đo cùng chất lượng và an toàn |
| Số trường hợp người dùng hợp lệ không xác minh được | Rào cản quyền | Cần cải thiện kênh thay thế |
| Số sự cố gửi nhầm/nhận nhầm | Tác động thực tế | Báo cáo và xử lý theo quy trình |

Không nên xây hệ thống giám sát DSAR bằng cách lưu toàn bộ dữ liệu cá nhân của mọi yêu cầu trong analytics mới. Dùng metadata tối thiểu, tổng hợp và truy cập case theo lý do cần thiết.

## 26. Ứng phó khi đã gửi dữ liệu cho sai người

Dù có kiểm soát, sai sót vẫn có thể xảy ra. Phản ứng phải ưu tiên **giảm tổn hại, bảo toàn bằng chứng cần thiết và tuân thủ nghĩa vụ thông báo**.

### 26.1. Quy trình phản ứng

~~~mermaid
flowchart TD
    A[Phát hiện hoặc nghi ngờ gửi sai] --> B[Chặn tiếp tục phân phối và bảo toàn dấu vết cần thiết]
    B --> C[Thu hồi link, khóa quyền, hạn chế tệp nếu có thể]
    C --> D[Xác định dữ liệu, người bị ảnh hưởng và người đã nhận]
    D --> E[Đánh giá truy cập thực tế, mức nhạy cảm và hậu quả]
    E --> F[Phối hợp privacy, security, pháp lý và bên nhận]
    F --> G[Đánh giá nghĩa vụ thông báo theo luật/hợp đồng]
    G --> H[Khắc phục mapping, quyền, quy trình và công cụ]
    H --> I[Hậu kiểm và kiểm thử chống tái diễn]
~~~

### 26.2. Những câu hỏi đầu tiên

- Gói nào bị gửi và chứa **những loại dữ liệu** nào?
- Người nhận không đúng là ai và có thể đã mở/tải/chuyển tiếp không?
- Link còn hiệu lực, object còn tải qua đường khác không?
- Có dữ liệu trẻ em, sức khỏe, tài chính hoặc thông tin đặc biệt nhạy cảm không?
- Có bao nhiêu cá nhân liên quan?
- Dữ liệu có xuất hiện trong email thread, chat, cache hoặc log không?
- Nhà cung cấp nào có bản sao?
- Có cần liên hệ người nhận sai để yêu cầu ngừng sử dụng/xóa theo cách phù hợp không?
- Nghĩa vụ thông báo cơ quan/cá nhân được kích hoạt theo khuôn khổ nào?
- Cần điều chỉnh quy trình để ngăn lặp thế nào?

### 26.3. Không khẳng định đã thu hồi hết khi chưa có bằng chứng

Thu hồi link có thể ngăn tải **trong tương lai**, nhưng không bảo đảm người nhận sai chưa tải hoặc sao chép tệp trước đó. Cần phân biệt “link đã bị vô hiệu hóa”, “không ghi nhận lượt tải” và “không có khả năng dữ liệu đã bị tiếp cận” — đó là những khẳng định rất khác nhau.

### 26.4. Nghĩa vụ thông báo

GDPR Điều 33 và 34 có các điều kiện và thời hạn riêng về thông báo **personal data breach** cho cơ quan giám sát và chủ thể dữ liệu. Không phải mọi sự cố đều tự động phải báo theo cùng cách, nhưng cũng không được coi gửi nhầm dữ liệu là “lỗi hỗ trợ nhỏ” mà bỏ qua quy trình đánh giá. Pháp luật Việt Nam và những nước khác cần đối chiếu độc lập.

## 27. Dữ liệu của trẻ em, người dễ bị tổn thương và nội dung cực kỳ nhạy cảm

Với dữ liệu học viên trẻ tuổi, hồ sơ hỗ trợ khuyết tật, thông tin sức khỏe, lịch sử bị bạo lực hoặc những nội dung có thể gây tổn thương đáng kể khi lộ, hậu quả gửi nhầm rất khác dữ liệu tiến độ thông thường.

### 27.1. Kiểm soát bổ sung tùy rủi ro

- Thẩm quyền người đại diện được xác minh đúng bối cảnh.
- Không dựa trên giả định “phụ huynh nào cũng được xem toàn bộ dữ liệu”.
- Sàng lọc hồ sơ có người thứ ba, ghi chú nhạy cảm và tài liệu nhóm.
- Giảm nội dung trong thông báo trạng thái để không vô tình tiết lộ chủ đề nhạy cảm.
- Dùng kênh giao có xác thực tăng cường phù hợp.
- Cân nhắc review độc lập trước khi phát hành.
- Kiểm soát thời gian truy cập, bản sao tạm và lịch sử download.
- Có cơ chế hỗ trợ cá nhân không có kỹ năng công nghệ hoặc quyền truy cập tài khoản thông thường.

### 27.2. Quan hệ gia đình và quyền của trẻ

Một phụ huynh có thể có trách nhiệm chăm sóc con nhưng phạm vi quyền nhận thông tin còn phụ thuộc pháp luật, tuổi, bối cảnh dịch vụ và lợi ích của trẻ. Không mặc định hệ thống gửi tất cả dữ liệu tài khoản học viên cho email phụ huynh ở mọi độ tuổi và mọi loại dữ liệu.

### 27.3. Phân tách thông tin chuyên môn

Đơn vị tổ chức lớp có thể cần biết rằng người học cần phụ đề, hỗ trợ tiếp cận hoặc điều chỉnh thời gian thi; không nhất thiết cần bệnh án gốc. Trong quá trình trả lời yêu cầu, cần xác định ai là chủ thể dữ liệu và ai được quyền nhận **chi tiết**.

## 28. Privacy by Design: ngăn lộ ngay từ kiến trúc

Privacy by Design không chỉ nói về mã hóa. Đây là việc thiết kế quy trình thực hiện quyền sao cho **khó gửi nhầm ngay cả khi một nhân viên sơ suất**, nhưng người dùng thật vẫn có thể thực hiện quyền.

### 28.1. Các nguyên tắc triển khai

1. **Minimal collection:** Đừng giữ dữ liệu không cần; càng ít dữ liệu nhạy cảm, hậu quả sai sót càng giảm.
2. **Purpose limitation:** Chỉ dùng dữ liệu trong quy trình quyền theo mục đích có căn cứ.
3. **Strong identity binding:** Case gắn với subject đã xác minh và phạm vi đại diện.
4. **Least privilege:** Mỗi vai trò chỉ xem phần cần thiết cho công việc.
5. **Defense in depth:** Có kiểm tra ở intake, truy xuất, review và download.
6. **Default deny for mismatches:** Khi ràng buộc subject/tenant/recipient không khớp, không gửi gói.
7. **Secure by default delivery:** Không mặc định tải qua link công khai.
8. **Short-lived copies:** Staging, link, bản xuất có thời hạn và được dọn.
9. **Auditability:** Có thể giải trình mà không lưu thêm dữ liệu nhạy cảm quá mức.
10. **Usability:** Người có quyền hợp lệ vẫn có đường xác minh và nhận dữ liệu thực tế.

### 28.2. Cơ chế kiểm soát độc lập

Ví dụ một hệ thống có thể có:

- Kiểm tra quyền theo case trước truy xuất.
- Adapter ràng buộc subject/tenant.
- Manifest so khớp nội dung và metadata.
- Review dữ liệu người khác.
- Kiểm tra recipient và phê duyệt phát hành.
- Kiểm tra lại tại download.
- TTL và revocation.
- Giám sát lỗi và hồi đáp sự cố.

Nếu một lớp bị lỗi, các lớp còn lại có thể ngăn việc tiết lộ. Không nên tạo một “nút override” không kiểm soát cho mọi nhân viên chỉ vì cần thao tác nhanh.

## 29. Đánh giá tác động quyền riêng tư (PIA/DPIA) cho hệ thống xử lý quyền

Một hệ thống DSAR có thể tập trung dữ liệu từ nhiều nguồn, tạo ra **khả năng giám sát và tiết lộ vượt quá hệ thống gốc**. Vì vậy cần sàng lọc PIA/DPIA theo quy trình và luật áp dụng, đặc biệt với dữ liệu nhạy cảm, trẻ em hoặc xử lý quy mô lớn.

### 29.1. Mẫu sổ rủi ro

| Hoạt động | Tổn hại có thể xảy ra | Biện pháp giảm |
| --- | --- | --- |
| Tìm hồ sơ theo tên gần giống | Gửi sai người, gây lộ kết quả/đời tư | Xác minh subject ID và mapping có bằng chứng |
| Hợp nhất dữ liệu tự động nhiều hệ thống | Gộp nhầm dữ liệu cá nhân của hai người | Kiểm tra liên kết, review trường hợp mơ hồ |
| Xuất dữ liệu nhiều tenant bằng admin chung | Lộ dữ liệu tổ chức khác | Tenant isolation và least privilege |
| Gửi qua email tự điền | Sai địa chỉ nhận hoặc hộp thư dùng chung | Cổng xác thực hoặc xác nhận kênh nhận |
| File PDF che bằng hình chữ nhật | Văn bản bị che vẫn trích xuất được | Redaction thật, kiểm thử file thành phẩm |
| Link tải không hết hạn | Người ngoài truy cập dài hạn | Token phù hợp, auth, TTL, thu hồi |
| Vendor dùng gói DSAR cho mục đích riêng | Mở rộng xử lý, khó kiểm soát | DPA, giới hạn payload và điều phối bên nhận |
| Staging tập trung không xóa | Tạo kho nhạy cảm mới | TTL, quyền, mã hóa, giám sát cleanup |
| Xác minh quá mức | Thu thêm giấy tờ sinh trắc không cần | Mô hình xác minh tương xứng và cách khác |
| Trì hoãn quyền do sợ rủi ro | Người dùng hợp lệ không thực thi được quyền | SLA, escalation, phương án an toàn thay thế |

Một PIA/DPIA tốt cần ghi **mục đích, cơ sở và điều kiện, dữ liệu, các bên liên quan, rủi ro thực tế cho cá nhân, phương án ít xâm nhập hơn, biện pháp, rủi ro còn lại, owner và bằng chứng**. Bảng trên là tài liệu học tập, không thay kết luận đánh giá cụ thể.

## 30. Tình huống xuyên suốt: gửi nhầm gói dữ liệu học tập

### 30.1. Bối cảnh giả định

Nền tảng **EduFlow** phục vụ hai trường học Alpha và Beta. Có hai học viên cùng tên “Trần Minh”:

- **Minh A** thuộc Alpha, mã học viên AL-104, email được xác minh qua tài khoản của Alpha.
- **Minh B** thuộc Beta, mã học viên BE-209, có tên gần giống và cùng học một khóa công khai.

Minh A yêu cầu bản sao dữ liệu. Nhân viên hỗ trợ tìm theo tên, xuất bảng tiến độ và hỗ trợ rồi thấy một kết quả trùng. Một công cụ cũ tự tạo tên tệp “TranMinh_export.zip”. Nhân viên tải file đó về máy cá nhân, sau đó gửi link qua email người dùng A.

Trong gói có một phần điểm của Minh B và tệp nhóm chứa email người học khác. Link được tạo ở object storage và chưa có thời hạn.

### 30.2. Điểm sai phải phát hiện

| Bước | Sai lệch | Vì sao nguy hiểm |
| --- | --- | --- |
| Tìm kiếm | Tìm theo tên thay subject đã xác minh | Hai học viên có thể bị nhầm |
| Truy xuất | Không ràng buộc tenant | Dữ liệu Beta lẫn vào Alpha |
| Đặt tệp | Tên file chung | Dễ đính kèm sai hoặc ghi đè |
| Rà soát | Không kiểm tra dữ liệu người thứ ba | Lộ email người học khác |
| Bàn giao | Link không có xác thực/hạn | Có thể chuyển tiếp/truy cập lâu dài |
| Staging | File lưu trên máy nhân viên | Tạo bản sao ngoài kiểm soát |
| Audit | Chỉ biết “đã gửi email” | Không xác định dữ liệu nào tới ai |

### 30.3. Phương án thiết kế lại

~~~mermaid
flowchart TD
    A[Minh A gửi yêu cầu] --> B[Xác minh tài khoản Alpha]
    B --> C[Khóa case với subject AL-104 và tenant Alpha]
    C --> D[Truy xuất theo adapter giới hạn tenant]
    D --> E[Staging riêng với manifest theo case]
    E --> F[Rà soát dữ liệu của Minh A và người khác]
    F --> G[Kiểm tra gói phiên bản đã duyệt]
    G --> H[Thông báo cho Minh A qua kênh xác minh]
    H --> I[Minh A đăng nhập để tải qua quyền giới hạn]
    I --> J[Link hết hạn, xóa bản tạm và hậu kiểm]
~~~

### 30.4. Hành động nếu sự cố đã xảy ra

- Thu hồi ngay link và kiểm tra object storage có đường truy cập khác không.
- Xác định file/phiên bản được gửi và nội dung của Minh B/những người khác.
- Xem bằng chứng link có được mở/tải hay không; không khẳng định chắc chắn chưa ai tải khi không có dữ liệu.
- Kiểm tra tệp tồn tại trong email, máy cá nhân, backup, CDN hay nhà cung cấp không.
- Phối hợp bộ phận privacy, security và pháp lý đánh giá nghĩa vụ thông báo và các bước bảo vệ người bị ảnh hưởng.
- Thiết kế lại khóa tra cứu, tenant isolation, review, giao qua cổng và TTL.
- Ghi chứng cứ tối thiểu, tạo test regression cho hai người trùng tên và multi-tenant.

### 30.5. Bài học từ tình huống

Một địa chỉ email **đúng** không cứu được gói chứa dữ liệu của **sai chủ thể**. Một gói chứa dữ liệu **đúng** cũng không an toàn nếu đường link cho **người không được phép** tải. Phải kiểm tra **cả dữ liệu lẫn người nhận**.

## 31. Tình huống phụ: cha mẹ muốn nhận toàn bộ hồ sơ của con

Một phụ huynh yêu cầu tải toàn bộ lịch sử trò chuyện, bài học và ghi chú hỗ trợ của trẻ trong một nền tảng giáo dục. Tài khoản phụ huynh đã được liên kết để xem thời khóa biểu nhưng không có cấu hình quyền tải toàn bộ hồ sơ.

### 31.1. Những câu hỏi bắt buộc

- Trẻ ở độ tuổi nào và luật nào áp dụng?
- Quan hệ người giám hộ/đại diện đã được xác minh như thế nào?
- Quyền phụ huynh hiện có chỉ là xem lịch hay bao gồm thực hiện quyền dữ liệu thay trẻ?
- Loại dữ liệu nào có thể có quyền riêng tư độc lập của trẻ?
- Tài liệu có dữ liệu của giáo viên, bạn học hoặc người khác không?
- Có các giới hạn/ngoại lệ phù hợp?
- Kênh gửi và quyền tải nào đáp ứng rủi ro?

### 31.2. Hai sai lầm đối lập

**Sai lầm A:** Cho rằng phụ huynh đã liên kết tài khoản nên mặc nhiên được xem tất cả hồ sơ của trẻ, kể cả nội dung nhạy cảm.

**Sai lầm B:** Từ chối bất kỳ yêu cầu nào từ người giám hộ dù họ có thẩm quyền hợp lệ và luật cho phép.

Cần quy trình **xác minh thẩm quyền, đánh giá phạm vi và bảo vệ quyền theo bối cảnh**. Hệ thống không nên đưa ra quyết định bằng một cờ “parent=true” đơn giản cho mọi loại dữ liệu.

## 32. Tình huống phụ: người dùng đổi email và mất quyền truy cập

Một học viên đã đổi email sau khi tốt nghiệp. Người đó yêu cầu bản sao dữ liệu bằng địa chỉ mới, nhưng thông tin trong CRM và email provider vẫn gắn với địa chỉ cũ.

### 32.1. Nguy cơ

- Gửi link tới email cũ mà người dùng không còn kiểm soát.
- Tin ngay địa chỉ mới mà không xác minh, gây mạo danh.
- Tìm theo email mới rồi bỏ quên dữ liệu cũ.
- Hợp nhất hồ sơ dựa trên họ tên và ngày sinh giống nhau.
- Nhân viên trả lời bằng câu “không có dữ liệu” vì tìm chưa đúng nguồn.

### 32.2. Thiết kế xử lý

- Tạo kênh phục hồi/xác minh danh tính an toàn, tương xứng.
- Xác nhận tài khoản gốc qua những bằng chứng phù hợp.
- Kiểm tra lịch sử email được xác minh và liên kết có căn cứ.
- Gắn subject reference ổn định cho case, không tùy đổi theo email hiện tại.
- Chọn kênh giao mà người dùng hiện kiểm soát sau xác minh.
- Khi không đủ tin cậy để nối một nguồn, tách nguồn đó để rà soát thay vì gửi nhầm.
- Phản hồi trung thực về trạng thái và các bước theo thời hạn luật áp dụng.

Bài học: **truy cập được hộp thư cũ** và **là chủ thể dữ liệu** không phải lúc nào cũng là một điều; quy trình cần giải quyết hai yếu tố mà không tạo rào cản bất hợp lý.

## 33. Checklist trước khi phát hành gói dữ liệu

### A. Yêu cầu và danh tính

- [ ] Yêu cầu đã được phân loại là quyền nào theo luật áp dụng.
- [ ] Người yêu cầu đã được xác minh tương xứng với dữ liệu định cung cấp.
- [ ] Nếu yêu cầu thay người khác, thẩm quyền đại diện được xác minh đúng phạm vi.
- [ ] Không đòi giấy tờ, mật khẩu, OTP hoặc thông tin thừa.
- [ ] Đã xác định subject ID và tenant đáng tin cậy.
- [ ] Không dùng tên hiển thị/email không xác minh làm khóa duy nhất.
- [ ] Case có owner và mốc thời gian xử lý rõ.

### B. Tìm và chuẩn bị dữ liệu

- [ ] Nguồn dữ liệu cần thiết đã được rà soát theo data inventory.
- [ ] Adapter/query kiểm tra subject và tenant ở backend.
- [ ] Kết quả từ vendor được đối chiếu định danh và phạm vi.
- [ ] Không trộn dữ liệu giữa các case hoặc phiên bản job.
- [ ] Có kiểm tra dữ liệu của người thứ ba.
- [ ] Có quy trình xử lý trường nhạy cảm, bí mật và ngoại lệ hợp lệ.
- [ ] Redaction đã được kiểm tra trên bản tệp cuối.
- [ ] Manifest/metadata gói khớp case và chủ thể.
- [ ] Gói nằm ở staging có quyền và thời hạn phù hợp.

### C. Giao cho người nhận

- [ ] Người nhận cuối được xác định bằng cơ chế có bằng chứng.
- [ ] Kênh giao an toàn phù hợp mức rủi ro.
- [ ] Backend kiểm tra quyền ngay tại thời điểm tải.
- [ ] Không dùng link công khai không có giới hạn phù hợp.
- [ ] Token/URL không lộ trong log, referrer, analytics hoặc hỗ trợ.
- [ ] Link có hạn, có thể thu hồi khi cần và thực sự được kiểm thử.
- [ ] Đã xác nhận đúng package version và recipient trước phát hành.
- [ ] Không gửi gói nhạy cảm tới email thread/chat có nhiều người nhận.
- [ ] Có xác nhận trạng thái bàn giao và kênh người dùng hỏi lại.

### D. Sau khi hoàn thành

- [ ] Thu hồi/hết hạn quyền và link theo chính sách.
- [ ] Dọn staging, Downloads, queue và các bản tạm có thể kiểm soát.
- [ ] Lưu audit ở mức cần, không nhân bản dữ liệu đầy đủ quá hạn.
- [ ] Kiểm tra nhà cung cấp và processor có bản sao liên quan.
- [ ] Có phát hiện/cảnh báo truy cập bất thường.
- [ ] Đã sàng lọc nghĩa vụ ứng phó nếu phát sinh tiết lộ sai.
- [ ] Có chủ sở hữu cải tiến và test regression.

## 34. Những hiểu lầm cần tránh

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Gửi đúng email người yêu cầu là đủ an toàn.” | Gói có thể chứa dữ liệu người khác, hoặc email bị chiếm/quản lý bởi người khác. |
| “Có đăng nhập thì được tải bất kỳ case nào.” | Phải kiểm tra subject, tenant, phạm vi và quyền tại backend. |
| “Biết họ tên và ngày sinh là xác minh xong.” | Thông tin dễ bị biết/đoán, cần đánh giá rủi ro và nguồn tin cậy. |
| “Phụ huynh được xem tất cả dữ liệu của trẻ trong mọi bối cảnh.” | Phải xem tuổi, thẩm quyền và giới hạn quyền theo luật. |
| “Giảng viên có quyền xem điểm nên có quyền nhận toàn bộ DSAR.” | Vai trò công việc khác với quyền đại diện cho chủ thể. |
| “Nếu dữ liệu nằm ở vendor thì không cần kiểm tra.” | Phải điều phối đúng vai trò, truy xuất và bàn giao an toàn. |
| “Đã che chữ bằng hộp đen nên không thể trích xuất.” | Cần redaction thật và kiểm tra lớp dữ liệu còn lại. |
| “Link khó đoán là link an toàn vô thời hạn.” | Link có thể bị chuyển tiếp, cần giới hạn và thu hồi phù hợp. |
| “Kiểm tra một lần ở UI là đủ.” | Backend/adapter/download phải kiểm tra lại. |
| “Muốn chắc chắn thì yêu cầu mọi người nộp ảnh giấy tờ.” | Xác minh quá mức gây rủi ro và có thể cản quyền hợp lệ. |
| “Gói đúng tên file chắc đúng người.” | Tên có thể trùng và nội dung có thể bị ghép nhầm. |
| “Tắt link nghĩa là chưa ai nhận dữ liệu.” | Tệp có thể đã được tải trước khi thu hồi. |
| “Rà soát thủ công luôn an toàn hơn tự động hóa.” | Thủ công có thể copy/paste nhầm; nên kết hợp kiểm soát máy và review theo rủi ro. |
| “Có yêu cầu quyền thì được xuất dữ liệu toàn công ty.” | Chỉ xử lý dữ liệu thuộc phạm vi đã xác minh và cần thiết. |
| “Chỉ cần lo file gửi ra, dữ liệu staging không quan trọng.” | Staging, log, queue và máy nhân viên cũng là điểm lộ. |
| “Bảo mật càng chặt thì có thể từ chối mọi yêu cầu.” | Phải bảo vệ dữ liệu và tạo cách thực hiện quyền khả thi theo luật. |
| “Một sai sót gửi nhầm không phải vi phạm dữ liệu.” | Cần đánh giá bản chất sự cố, hậu quả và nghĩa vụ thông báo theo luật. |
| “Lưu gói xuất vô thời hạn để làm bằng chứng là tốt.” | Bằng chứng phải tối thiểu, có mục đích và retention phù hợp. |

## 35. Câu hỏi tự kiểm tra

**Câu 1.** Hai học viên cùng tên, nhân viên dựa vào kết quả tìm kiếm đầu tiên để xuất dữ liệu. Điểm kiểm soát nào bị thiếu?

**Gợi ý:** Xác minh subject ID và liên kết hồ sơ có bằng chứng; không dùng tên hiển thị làm khóa duy nhất.

**Câu 2.** Một người đã đăng nhập nhưng sửa query parameter để tải gói của người khác. Đây là lỗi nào?

**Gợi ý:** Kiểm tra ủy quyền đối tượng không đầy đủ (IDOR/BOLA); cần ràng buộc quyền tại backend và endpoint download.

**Câu 3.** Vì sao kiểm tra người nhận email ở thời điểm tạo package vẫn chưa đủ?

**Gợi ý:** Người nhận, quyền hoặc phiên bản có thể thay đổi giữa lúc kiểm tra và lúc gửi; cần kiểm tra lại tại thời điểm bàn giao.

**Câu 4.** Theo GDPR Điều 12(6), lúc nào có thể yêu cầu thông tin bổ sung để xác nhận danh tính?

**Gợi ý:** Khi có nghi ngờ hợp lý về danh tính; thông tin bổ sung phải cần thiết. Không mặc định yêu cầu ảnh giấy tờ với mọi trường hợp.

**Câu 5.** Một file PDF được che dữ liệu bạn học bằng hộp đen, nhưng khi bôi đen và copy vẫn đọc được chữ. Đã redaction thành công chưa?

**Gợi ý:** Chưa. Cần loại bỏ nội dung khỏi lớp dữ liệu của file và kiểm thử bản thành phẩm.

**Câu 6.** Nếu một link tải chỉ có token khó đoán, không đăng nhập, không hết hạn, nó có rủi ro gì?

**Gợi ý:** Người có link có thể chuyển tiếp; token có thể lộ qua log/referrer. Cần giới hạn quyền, thời gian và revocation phù hợp.

**Câu 7.** Một phụ huynh có tài khoản liên kết để xem thời khóa biểu của con. Có được mặc nhiên tải mọi hội thoại riêng của trẻ không?

**Gợi ý:** Không. Phải đánh giá quyền đại diện, tuổi, phạm vi và quyền riêng tư của trẻ theo luật áp dụng.

**Câu 8.** Tại sao không nên gửi toàn bộ gói DSAR cho nhà cung cấp chỉ để hỏi họ có dữ liệu của người học hay không?

**Gợi ý:** Gây chia sẻ quá mức; chỉ gửi định danh/thông tin cần cho yêu cầu hỗ trợ, qua kênh có bảo vệ.

**Câu 9.** Sau khi thu hồi link gửi nhầm, tổ chức có thể nói chắc chắn dữ liệu chưa bị lộ không?

**Gợi ý:** Không nếu chưa có bằng chứng. Link có thể đã được mở/tải hoặc sao chép trước khi bị thu hồi.

**Câu 10.** Người dùng mất email cũ và muốn truy cập dữ liệu. Có nên từ chối vì không đăng nhập được không?

**Gợi ý:** Không mặc định. Cần một quy trình phục hồi/xác minh tương xứng và kênh giao an toàn thay thế.

**Câu 11.** Trong hệ thống có nhiều tenant, người quản trị trường A có thể xem tên học viên trường B trong API export. Vấn đề chỉ ở giao diện chứ?

**Gợi ý:** Không. Có nguy cơ rò rỉ tại backend, truy vấn/adapter và phân quyền tenant; phải kiểm tra xuyên suốt.

**Câu 12.** Vì sao việc tạo một kho tập trung mọi gói DSAR trong nhiều năm có thể làm tăng rủi ro?

**Gợi ý:** Tạo tập dữ liệu rất nhạy cảm và nhiều bản sao; cần staging tạm, quyền hạn và lịch lưu giữ thích hợp.

## 36. Bài tập tình huống: thiết kế quy trình “không giao nhầm”

**Bối cảnh:** Nền tảng đào tạo **LearnSafe** phục vụ ba tổ chức, có người học trùng tên, email dùng chung, học viên là trẻ em và dữ liệu hỗ trợ tiếp cận. Dữ liệu nằm trong hệ thống tài khoản, tiến độ, CRM, kho hỗ trợ, phân tích, log, dịch vụ gửi email và backup. Người học có thể yêu cầu bản sao thông tin qua tài khoản, email hoặc người đại diện.

Hiện LearnSafe đang:

- Cho nhân viên tìm kiếm theo tên hoặc email tùy ý.
- Tạo ZIP và lưu vào thư mục Downloads chung trên máy hỗ trợ.
- Đặt tên ZIP theo tên người yêu cầu, không có case ID.
- Gửi link object storage mà không cần đăng nhập và không hết hạn.
- Có tính năng xuất bài nhóm nhưng chưa che dữ liệu của bạn học.
- Có một số dữ liệu vendor trả về theo ID thiết bị không được liên kết chắc chắn với tài khoản.
- Chưa có quy trình khi link đã gửi nhầm.

### Yêu cầu bài làm

1. **Threat model:** liệt kê ít nhất tám cách dữ liệu có thể tới sai người ở các giai đoạn intake, mapping, export và delivery.
2. **Xác minh:** xây phân tầng xác minh cho người đang đăng nhập, người mất email, người đại diện và yêu cầu dữ liệu sức khỏe.
3. **Authority:** xác định cách kiểm tra thẩm quyền phụ huynh/người đại diện mà không mặc định quan hệ gia đình đủ.
4. **Identity mapping:** thiết kế khóa tra cứu ổn định, tenant scope và cách xử lý người trùng tên/email dùng chung.
5. **Backend:** mô tả các kiểm tra quyền cần có trên API tạo gói và API tải.
6. **Adapter:** thiết kế cách yêu cầu vendor trả dữ liệu theo ID đáng tin, cách xử lý dữ liệu không chắc liên kết.
7. **Staging:** đề xuất cách tách case, version, manifest, thời hạn và quyền truy cập.
8. **Redaction:** phân biệt dữ liệu về người yêu cầu và dữ liệu người khác trong bài nhóm, ticket, PDF/JSON.
9. **Delivery:** chọn cơ chế cổng an toàn, token/link, expiration, revocation và log ở mức tối thiểu.
10. **Concurrency:** xử lý recipient thay đổi, ủy quyền hết hạn, job retry và kết quả cũ.
11. **Incident response:** trình bày hành động khi phát hiện link gửi nhầm đã được tải trước khi khóa.
12. **PIA/DPIA:** đánh giá tác động đối với cá nhân và những biện pháp giảm thiểu.
13. **Kiểm thử:** xây ít nhất mười test case, gồm cross-user, cross-tenant, PDF redaction, shared email, expired link, vendor wrong ID và backup restore.
14. **Quyền và trải nghiệm:** giải thích cách tránh biến xác minh thành rào cản khiến người dùng hợp lệ không thực hiện được quyền.

### Tiêu chí đạt

Bản thiết kế phải chứng minh **mỗi gói dữ liệu được khóa vào đúng chủ thể và tenant, chỉ chứa dữ liệu hợp lệ, chỉ được giao cho người có thẩm quyền qua kênh phù hợp**, có cơ chế thu hồi và xử lý sự cố. Cần có bằng chứng kiểm thử các điều kiện trên và kế hoạch cải tiến trải nghiệm người dùng. Không chỉ viết “đào tạo nhân viên cẩn thận” hoặc “mã hóa dữ liệu” mà bỏ qua xác minh, ràng buộc hồ sơ và người nhận cuối.

## 37. Ghi nhớ

**Ngăn tiết lộ dữ liệu cho sai người** là một yêu cầu cốt lõi khi tiếp nhận và xử lý quyền của chủ thể dữ liệu. Rủi ro không chỉ nằm ở địa chỉ email nhập sai: nó còn xuất hiện khi **mạo danh, nhầm hồ sơ, liên kết định danh sai, vượt ranh giới tenant, lẫn dữ liệu người thứ ba, link tải thiếu quyền, bản sao staging hoặc nhà cung cấp**.

Một quy trình đáng tin cậy phải bảo đảm **xác minh danh tính và thẩm quyền tương xứng, tìm đúng dữ liệu, kiểm soát quyền ở backend, rà soát nội dung, bàn giao có xác thực và giới hạn thời gian, thu hồi/dọn bản sao và khả năng giải trình**. Privacy by Design giúp lồng các kiểm soát này ngay vào kiến trúc; PIA/DPIA, kiểm thử và ứng phó sự cố giúp chứng minh hiệu quả. **Chỉ khi dữ liệu đến đúng người có quyền và không làm lộ người khác thì việc thực hiện quyền riêng tư mới thực sự bảo vệ chủ thể dữ liệu.**
