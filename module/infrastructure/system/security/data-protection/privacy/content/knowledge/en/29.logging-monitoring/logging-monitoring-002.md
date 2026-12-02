# Dữ liệu không nên ghi vào log

> **Chương:** Nhật ký và giám sát  
> **Phạm vi:** Bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích và giảm thu thập đến thông báo minh bạch, giới hạn chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Vì sao log có thể trở thành nguồn rò rỉ dữ liệu cá nhân?

Log (nhật ký hệ thống) giúp đội phát triển và vận hành phát hiện lỗi, theo dõi hiệu năng, điều tra sự cố và xác định các hành vi truy cập bất thường. Tuy nhiên, một câu lệnh ghi log thiếu kiểm soát có thể sao chép thông tin của người dùng từ hệ thống nghiệp vụ sang một hệ thống khác: nền tảng thu thập log, công cụ quan sát (observability), dịch vụ giám sát, kho phân tích hoặc bảng điều khiển cho nhân viên hỗ trợ.

Ví dụ, ứng dụng có thể lưu số thẻ thanh toán trong database theo quy trình được kiểm soát, nhưng một dòng `logger.debug(request.body)` lại đẩy số thẻ và mã xác thực vào hệ thống log, nơi nhiều nhân viên có quyền tra cứu hơn. Dữ liệu lúc này tồn tại ở thêm một nơi, được lưu lâu hơn, khó tìm để xóa và có thể được truyền cho nhà cung cấp khác. Việc database chính được mã hóa không giải quyết được rò rỉ ở log.

**Nguyên tắc cốt lõi:** *Log những sự kiện và chỉ số cần thiết để hiểu hoạt động hệ thống; không ghi nội dung nhạy cảm chỉ vì nó đang có sẵn trong request, response hoặc đối tượng ứng dụng.*

### Mục tiêu học tập

Sau bài này, người học có thể:

- Xác định nhóm dữ liệu tuyệt đối không được đưa vào log vận hành và nhóm dữ liệu cá nhân chỉ nên ghi khi có mục đích, giới hạn và kiểm soát phù hợp.
- Tìm các đường rò rỉ dữ liệu từ HTTP, exception, trace, metric, audit log và công cụ bên thứ ba.
- Áp dụng **allowlist cho trường log**, loại bỏ dữ liệu ở nguồn, masking, pseudonymization và phân quyền.
- Thiết kế cân bằng giữa nhu cầu giám sát, bảo mật và quyền riêng tư trong suốt vòng đời dữ liệu.
- Đề xuất cách kiểm tra, khắc phục khi hệ thống đã ghi log nhầm dữ liệu nhạy cảm.

## 2. Phân loại dữ liệu không nên ghi vào log

Mức độ rủi ro tùy theo loại dữ liệu, ngữ cảnh xử lý, mục đích, người có quyền đọc log và nghĩa vụ liên quan. Dù vậy, có những loại dữ liệu phải được chặn ngay từ nguồn.

### 2.1. Dữ liệu bí mật dùng để xác thực hoặc truy cập

**Không ghi vào log các giá trị sau**, kể cả tại mức DEBUG:

| Nhóm dữ liệu | Ví dụ thường gặp | Vì sao nguy hiểm khi lọt vào log? |
| --- | --- | --- |
| Mật khẩu và yếu tố xác thực | Mật khẩu, PIN, passphrase, câu trả lời khôi phục, mã OTP, mã xác minh email/SMS | Có thể giúp kẻ xấu đăng nhập hoặc chiếm tài khoản. |
| Token và thông tin phiên | Access token, refresh token, session cookie, bearer token, liên kết đặt lại mật khẩu, magic login link | Có thể bị sử dụng lại để chiếm phiên hoặc thực hiện hành động với quyền của người khác. |
| Khóa và bí mật ứng dụng | API key, client secret, private key, khóa mã hóa, connection string chứa mật khẩu, webhook signing secret | Có thể dẫn đến truy cập dữ liệu, dịch vụ hoặc hạ tầng ngoài ý muốn. |
| Header nhạy cảm | `Authorization`, `Cookie`, `Set-Cookie`, `Proxy-Authorization` | Có thể mang trực tiếp credential hoặc thông tin phiên. |
| Mã dùng một lần và liên kết riêng tư | Reset token, invitation token có quyền truy cập, signed URL chứa chữ ký và thời hạn | Liên kết có thể hoạt động như một thông tin xác thực tạm thời. |

Ngay cả khi log được mã hóa và chỉ nhân viên vận hành được đọc, việc lưu các bí mật này vẫn mở thêm đường tấn công. Ưu tiên loại chúng khỏi sự kiện trước khi gọi thư viện log; cơ chế xóa chuỗi nhạy cảm ở cuối pipeline chỉ là biện pháp phòng vệ bổ sung.

### 2.2. Dữ liệu thanh toán, định danh và thông tin riêng tư có độ nhạy cảm cao

Các nhóm dưới đây **không nên xuất hiện dưới dạng giá trị thô** trong log ứng dụng hoặc log quan sát thông thường:

| Nhóm dữ liệu | Ví dụ | Cách ghi thay thế phù hợp |
| --- | --- | --- |
| Dữ liệu thẻ thanh toán | Số thẻ đầy đủ (PAN), CVV/CVC, PIN thanh toán, thông tin dải từ hoặc tương đương | `payment_attempted`, `payment_result`, mã tham chiếu giao dịch không chứa PAN; không log CVV/CVC/PIN. |
| Thông tin tài chính cá nhân | Số tài khoản đầy đủ, số dư chi tiết, sao kê, thông tin thu nhập | Mã sự kiện, mã lỗi, trạng thái nghiệp vụ; chỉ thêm dữ liệu tài chính đã được phê duyệt khi cần thiết. |
| Định danh chính thức | Số căn cước, hộ chiếu, giấy phép lái xe, mã số định danh cá nhân | `verification_result=passed/failed` và mã nguyên nhân không chứa giá trị giấy tờ. |
| Thông tin sức khỏe, sinh trắc | Bệnh án, chẩn đoán, kết quả xét nghiệm, ảnh nhận diện, mẫu vân tay, dữ liệu khuôn mặt | Mã loại tác vụ, trạng thái xử lý, mã lỗi và chỉ số tổng hợp. |
| Nội dung riêng tư | Tin nhắn, email, tài liệu người dùng, nội dung cuộc gọi, tệp đính kèm | Thời điểm, kích thước hoặc kết quả xử lý nếu cần và đã đánh giá rủi ro; tránh lưu nội dung. |
| Địa chỉ và vị trí chính xác | Địa chỉ nhà, GPS chính xác, lộ trình di chuyển | Vùng tổng quát hoặc trạng thái giao hàng nếu đủ phục vụ vận hành; hạn chế tọa độ chính xác. |
| Dữ liệu trẻ em và thông tin cá nhân nhạy cảm khác | Hồ sơ trẻ em, tình trạng gia đình, thuộc tính riêng tư được bảo vệ | Chỉ số tổng hợp, mã trạng thái hoặc mã tham chiếu có kiểm soát. |

Các ví dụ này không thay cho quy định chuyên ngành áp dụng cho từng tổ chức. Trong xử lý thanh toán, một số loại dữ liệu xác thực nhạy cảm còn có quy tắc nghiêm ngặt riêng. Cần phối hợp nhóm bảo mật, pháp chế hoặc phụ trách quyền riêng tư để xác định chính sách cụ thể.

### 2.3. Dữ liệu cá nhân thông thường cũng cần hạn chế

Email, họ tên, số điện thoại, địa chỉ IP, user ID, device ID, cookie ID, user agent, mã đơn hàng và thời điểm hoạt động **có thể trở thành dữ liệu cá nhân** khi liên kết đến một người. Vì thế không mặc định chúng an toàn chỉ vì không phải mật khẩu.

Với mỗi trường, hãy hỏi:

1. Có thật sự cần trường này để điều tra lỗi hoặc đáp ứng mục đích kiểm toán đã xác định không?
2. Có thể thay bằng `request_id` ngẫu nhiên, mã sự kiện, trạng thái hoặc dữ liệu tổng hợp không?
3. Nếu cần liên kết nhiều sự kiện, có thể dùng mã giả danh có kiểm soát mà không để lộ định danh trực tiếp không?
4. Ai được quyền truy cập, log được giữ bao lâu và dữ liệu có được chuyển đến bên thứ ba không?

Ví dụ, để xác định số yêu cầu đăng nhập thất bại, nhóm vận hành thường chỉ cần tổng số lần thất bại, mã lỗi và thời gian. Một hệ thống chống gian lận có thể cần thêm tín hiệu về thiết bị hoặc IP, nhưng cần có mục đích rõ, quyền truy cập riêng và thời hạn lưu thích hợp; không biến nhu cầu đó thành lý do ghi mọi trường vào log.

## 3. Những điểm dữ liệu nhạy cảm thường vô tình lọt vào log

Rò rỉ log không chỉ xảy ra ở `logger.info()`. Bất kỳ thành phần nào quan sát, ghi lại hoặc chuyển tiếp sự kiện đều có thể tạo thêm bản sao dữ liệu.

| Nguồn | Tình huống rò rỉ | Cách phòng tránh |
| --- | --- | --- |
| **HTTP request** | Log nguyên `body`, `headers`, `query` hoặc toàn bộ URL | Chỉ ghi method, route template, status, duration, request ID; loại tham số có giá trị cá nhân. |
| **HTTP response** | Ghi response body chứa thông tin tài khoản, địa chỉ hoặc token | Ghi trạng thái, loại kết quả và mã lỗi; tắt body capture mặc định. |
| **Exception/error** | Thông báo lỗi chứa SQL, dữ liệu biểu mẫu, secret trong URL hoặc tham số | Mã lỗi ổn định, loại lỗi đã kiểm soát; lọc thông điệp và stack khi chuyển đến nơi tập trung. |
| **Database/query log** | Câu SQL kèm giá trị literal hoặc tham số chứa PII | Dùng query template, thời gian chạy, số dòng; hạn chế hoặc tắt log bind parameter. |
| **Proxy/API gateway/CDN** | Ghi URL đầy đủ, cookie, authorization header hoặc IP | Thiết lập trường log an toàn ở từng lớp; không tin rằng ứng dụng đã lọc là đủ. |
| **Queue/event consumer** | Log toàn bộ message khi retry hoặc dead-letter | Event ID, message type, retry count, outcome; kiểm soát payload trong hàng đợi lỗi. |
| **Tracing/APM** | Span attributes, baggage, request capture hoặc breadcrumb chứa dữ liệu người dùng | Allowlist thuộc tính span; vô hiệu hóa tự thu body/header nhạy cảm. |
| **Metrics** | Gắn email/user ID/token làm label; dữ liệu bị xuất lên hệ giám sát | Chỉ dùng label có tập giá trị giới hạn, không định danh người dùng. |
| **Crash reports và mobile SDK** | Tự động thu thông tin biểu mẫu, ảnh màn hình, breadcrumb, thông tin thiết bị | Cấu hình chặn dữ liệu ở SDK, lọc trước khi gửi và kiểm soát quyền truy cập dashboard. |
| **Frontend/browser** | `console.log(formData)` hoặc đưa token vào URL | Không log dữ liệu phiên/người dùng ở console; xóa mã debug trước khi phát hành. |
| **Debug, hỗ trợ và script vận hành** | Copy-paste output, kết xuất JSON hoặc CSV vào ticket và chat | Dùng mã tham chiếu, dữ liệu giả lập hoặc gói chẩn đoán đã làm sạch. |

### 3.1. URL và query string có thể mang bí mật

Ví dụ không an toàn:

```text
GET /reset-password?email=mai@example.test&token=abc123-sample
GET /search?keyword=dia-chi-nha-rieng
```

Nếu web server, reverse proxy, CDN, tracing agent hoặc hệ thống phân tích ghi toàn bộ URL, token và từ khóa riêng tư có thể lan ra nhiều nơi. **Ưu tiên đặt credential ở vị trí được thiết kế cho xác thực**, tránh đưa thông tin nhạy cảm vào query string; đồng thời ghi route template như `/reset-password` hoặc `/search` thay cho URL có giá trị tham số. Một số luồng bắt buộc dùng token trong liên kết; khi đó cần cấu hình đặc biệt để các lớp logging không lưu giá trị token.

### 3.2. Exception có thể làm lộ dữ liệu ngoài ý muốn

Các câu lệnh tưởng vô hại như `logger.error(error)` hoặc `console.error(error.stack)` có thể chứa request URL, câu SQL, tham số hàm, đường dẫn file hoặc phản hồi từ dịch vụ bên thứ ba. Không giả định mọi trường của đối tượng `Error` đều an toàn. Ở môi trường vận hành, có thể ghi loại lỗi và mã nguyên nhân đã được kiểm soát, cùng correlation ID; nếu cần stack trace, phải xem xét nguồn dữ liệu trong thông điệp lỗi và giới hạn người xem.

### 3.3. Log và telemetry tự động cũng phải được kiểm tra

Một SDK có thể tự thu thập thông tin mà mã ứng dụng không chủ động gọi `logger`, như tiêu đề HTTP, thuộc tính span, breadcrumbs, trạng thái màn hình hoặc thông điệp exception. Cần kiểm tra cấu hình **tại điểm tạo telemetry**, collector, bộ chuyển tiếp và nơi lưu. Redaction ở một lớp không bảo đảm các lớp khác đã sạch; cần kiểm tra dữ liệu thực được gửi đi bằng tài khoản kiểm thử và dữ liệu giả lập.

## 4. Phân biệt các loại nhật ký và mục đích xử lý

Không phải loại log nào cũng cần lượng thông tin như nhau:

| Loại nhật ký | Mục đích chính | Trường nên ưu tiên | Cần hạn chế |
| --- | --- | --- | --- |
| **Application log** | Chẩn đoán lỗi xử lý | Event name, service, request ID, status, duration, error code | Request/response body, email, địa chỉ, token. |
| **Access log** | Quan sát lưu lượng và hành vi truy cập | Time, method, route template, status, latency, correlation ID | Full URL, cookie, authorization header; IP chỉ khi có mục đích. |
| **Security log** | Phát hiện lạm dụng hoặc tấn công | Loại hành vi, kết quả kiểm tra, nguyên nhân từ danh mục cố định, nguồn truy cập khi cần | Mật khẩu, OTP, session token, dữ liệu biểu mẫu gốc. |
| **Audit log** | Giải trình ai làm gì với dữ liệu và khi nào | Actor reference, action, resource type/reference, kết quả, thời điểm, căn cứ nghiệp vụ phù hợp | Nội dung tài liệu, dữ liệu được thay đổi theo dạng nguyên văn, secret. |
| **Tracing/APM** | Phân tích độ trễ và phụ thuộc dịch vụ | Trace ID, span name, duration, status, service | Payload, tên người dùng, email và token trong span attribute. |
| **Metrics** | Theo dõi xu hướng và cảnh báo | Tỷ lệ lỗi, độ trễ, số sự kiện theo service/route/status | Nhãn chứa PII hoặc giá trị duy nhất cho từng người dùng. |

**Audit log không nên bị xóa sạch định danh một cách máy móc.** Để điều tra truy cập trái phép, một số hệ thống phải ghi nhận chủ thể hoặc tài nguyên liên quan; điều này cần được thiết kế với mã tham chiếu có kiểm soát, quyền xem hạn chế, thời hạn lưu và khả năng đáp ứng yêu cầu điều tra. Mục tiêu là **ghi tối thiểu nhưng đủ để quy trách nhiệm**, không ghi nguyên nội dung cá nhân bị truy cập.

Ví dụ:

```text
KHÔNG NÊN:
2026-11-30 user=mai@example.test viewed record={
  "name":"Mai", "address":"...", "identityNumber":"...", "medicalNote":"..."
}

CÓ THỂ PHÙ HỢP CHO AUDIT:
time=2026-11-30T03:00:00Z
event=personal_data_access
actor_ref=actor-pseudo-7f3e
resource_type=customer_profile
resource_ref=record-ref-48d9
purpose_code=customer_support
outcome=allowed
request_id=req-8db2
```

Các mã tham chiếu trong ví dụ chỉ là **giá trị minh họa**, không phải cơ chế ẩn danh tự động. Nếu hệ thống vẫn có thể ánh xạ chúng về người thật thì log vẫn cần được quản lý như dữ liệu cá nhân.

## 5. Privacy by Design cho hệ thống logging

Trong phạm vi **SECURITY_DATA_PROTECTION_PRIVACY**, logging cần được xem là một hoạt động xử lý dữ liệu riêng có mục đích, đường đi, thời hạn giữ và quyền truy cập của nó. Thiết kế quyền riêng tư phải bắt đầu trước khi phát sinh sự cố.

### 5.1. Xác định mục đích trước khi chọn trường

Với mỗi loại log, nhóm triển khai cần viết rõ:

- **Câu hỏi vận hành hoặc kiểm toán:** Ví dụ “Lỗi xác thực tăng ở endpoint nào?” thay vì “Lưu toàn bộ request để phòng khi cần”.
- **Trường dữ liệu tối thiểu:** Event code, route template, status, latency, correlation ID; thêm mã actor hoặc resource chỉ khi thật sự cần.
- **Đối tượng có quyền truy cập:** Kỹ sư trực hệ thống, đội an ninh, nhóm kiểm toán; tránh cấp quyền đọc rộng chỉ vì thuận tiện.
- **Thời hạn lưu và nơi lưu:** Phân biệt log hoạt động ngắn hạn với log kiểm toán theo nghĩa vụ áp dụng.
- **Điểm chuyển giao:** Collector, nhà cung cấp giám sát, hệ SIEM, bản sao lưu và khu vực lưu dữ liệu.

Đừng thiết kế chính sách bằng cách chọn tất cả các trường sẵn có trong đối tượng request rồi tìm cách che bớt. **Allowlist** (chỉ cho phép trường đã phê duyệt) có thể ngăn dữ liệu mới tự động lọt vào log khi đội phát triển thêm trường nhạy cảm trong API.

### 5.2. Tối thiểu hóa dữ liệu ngay tại nguồn

Ưu tiên theo thứ tự thực hành:

1. **Không thu thập vào log** trường không cần cho mục đích đã xác định.
2. **Ghi metadata thay cho nội dung:** Event code, kết quả xử lý, thời gian, kích thước tổng quát.
3. **Masking hoặc pseudonymization** khi cần hỗ trợ chẩn đoán có khả năng liên kết nhưng không cần giá trị gốc.
4. **Bảo vệ dữ liệu còn lại:** Phân quyền, mã hóa khi truyền/lưu, giám sát người đọc, thời hạn lưu ngắn.

Việc đặt `[REDACTED]` sau khi log đã rời ứng dụng có thể quá muộn nếu bộ đệm, agent hoặc nhà cung cấp đã nhận bản thô. Bộ lọc cuối pipeline hữu ích như một lớp dự phòng, nhưng không thay được thiết kế log an toàn ở nguồn.

### 5.3. Minh bạch, chia sẻ và quyền của chủ thể dữ liệu

Nếu log chứa định danh trực tiếp hoặc gián tiếp, tổ chức cần xem xét nghĩa vụ minh bạch về mục đích, bên xử lý, nơi chia sẻ, thời hạn lưu và quyền của chủ thể dữ liệu theo quy định áp dụng. Không coi log là kho “ngoài phạm vi” của chính sách bảo vệ quyền riêng tư.

Khi người dùng yêu cầu truy cập, sửa hoặc xóa dữ liệu theo quyền áp dụng, quy trình phải biết log nào có thể liên kết đến họ, log nào đang được giữ vì nghĩa vụ kiểm toán/an toàn, và việc xử lý các bản sao, backup hoặc nhà cung cấp được thực hiện như thế nào. **Không hứa xóa ngay mọi bản ghi** khi còn yêu cầu lưu giữ hợp lệ; cũng không giữ log vô thời hạn chỉ vì việc xóa khó triển khai.

## 6. Các kỹ thuật thay thế việc ghi dữ liệu thô

### 6.1. Event code và request ID

Mã sự kiện cố định như `authentication_failed` hoặc `order_validation_failed` giúp nhóm vận hành biết loại lỗi. `request_id` được sinh ngẫu nhiên và truyền qua các dịch vụ giúp nối chuỗi sự kiện mà không phải đưa email, số điện thoại hay token vào log.

Request ID phải do hệ thống kiểm soát hoặc được xác thực/chuẩn hóa nếu tiếp nhận từ bên ngoài; không cho phép người dùng tự nhét nội dung nhạy cảm vào trường này. Đối với tracing, dùng trace ID/span ID theo chuẩn của hệ thống và tránh gắn PII vào thuộc tính của span.

### 6.2. Masking và redaction

**Redaction** loại bỏ hoặc thay giá trị bằng dấu hiệu như `[REDACTED]`. **Masking** chỉ hiển thị một phần, ví dụ `***-***-1234` khi trường hợp sử dụng thực sự yêu cầu đối chiếu vài ký tự cuối.

Không nên mặc định rằng hiển thị bốn ký tự cuối luôn an toàn: kết hợp dữ liệu phụ trợ có thể vẫn cho phép nhận diện người. Riêng mật khẩu, mã OTP, CVV, refresh token và khóa bí mật, cách phù hợp là **không ghi bất kỳ phần nào của giá trị**.

### 6.3. Pseudonymization bằng khóa riêng

Khi cần liên kết các hành động của cùng một chủ thể qua nhiều sự kiện, có thể dùng mã giả danh bằng **HMAC với khóa bí mật riêng cho mục đích log**, thay vì ghi user ID thô. Cần quản lý khóa, phân quyền và vòng đời mã giả danh; không tự động coi kết quả là ẩn danh.

Ví dụ khái niệm:

```text
Input nội bộ:      userId = 832741
Khóa riêng cho log: giữ trong KMS/secret manager
HMAC(userId):       3afc... [ví dụ minh họa]
Log:               subject_ref=3afc...
```

Không dùng hàm hash thường không có khóa như SHA-256(email) để tuyên bố email đã ẩn danh. Không gian giá trị của email, số điện thoại hoặc mã định danh có thể bị dò đoán. HMAC giúp cản dò khi khóa được giữ bí mật, nhưng không xóa hoàn toàn khả năng liên kết, nhận diện hoặc rủi ro lộ qua chuỗi sự kiện. Có thể cần tách khóa theo môi trường, theo mục đích hoặc theo giai đoạn để giảm khả năng ghép dữ liệu giữa các hệ thống.

### 6.4. Tổng hợp và đo lường thay cho dữ liệu từng người

Nếu nhu cầu là biết “bao nhiêu yêu cầu bị từ chối mỗi phút”, hãy dùng bộ đếm có nhãn như `service`, `route_template`, `outcome`. Đừng đặt email, IP, user ID, order ID hoặc token vào label của metric. Ngoài rủi ro privacy, những label này có thể tạo **high cardinality**, làm tăng số chuỗi thời gian và chi phí vận hành.

Tổng hợp vẫn phải được xem xét nguy cơ tái định danh khi nhóm rất nhỏ, đặc biệt ở dữ liệu nhạy cảm. Có thể cần ngưỡng công bố, phân nhóm lớn hơn hoặc các biện pháp hạn chế truy vấn.

## 7. Ví dụ code: thiết kế logging theo allowlist

### 7.1. Cách viết dễ gây rò rỉ

Giả sử API đăng nhập nhận email và mật khẩu:

```ts
// KHÔNG AN TOÀN: minh họa lỗi thường gặp.
app.post("/login", async (req, res) => {
  logger.info({ request: req }, "Login request");

  try {
    await authenticate(req.body.email, req.body.password);
    res.sendStatus(204);
  } catch (err) {
    logger.error({ err, body: req.body }, "Login failed");
    res.sendStatus(401);
  }
});
```

Đối tượng `req` có thể chứa headers, cookie, token và body. `req.body` chứa plaintext password; một đối tượng lỗi có thể chứa thông tin do thư viện hoặc dịch vụ khác trả về. Việc log toàn bộ request thường rất khó kiểm soát khi schema API thay đổi.

### 7.2. Chỉ ghi các trường có chủ đích

Mã TypeScript minh họa sau giới hạn sự kiện ở những trường cụ thể. `requestId` trong ví dụ được tạo bởi middleware tin cậy; `reasonCode` chỉ có giá trị từ danh sách cho phép. Việc ghi log phải xảy ra sau khi đã xác định rõ các trường:

```ts
type LoginOutcome = "success" | "failure";
type LoginReason = "none" | "invalid_credentials" | "locked" | "rate_limited";

type LoginLogEvent = {
  requestId: string;          // ID ngẫu nhiên, không chứa PII
  outcome: LoginOutcome;
  reasonCode: LoginReason;
  durationMs: number;
};

function logLoginEvent(event: LoginLogEvent): void {
  // Tạo object mới theo allowlist; không spread req, body hoặc error.
  logger.info({
    event: "login_attempt",
    request_id: event.requestId,
    outcome: event.outcome,
    reason_code: event.reasonCode,
    duration_ms: event.durationMs,
  });
}

app.post("/login", async (req, res) => {
  const started = Date.now();
  const requestId = res.locals.requestId; // do middleware nội bộ tạo

  try {
    await authenticate(req.body.email, req.body.password);
    logLoginEvent({
      requestId,
      outcome: "success",
      reasonCode: "none",
      durationMs: Date.now() - started,
    });
    res.sendStatus(204);
  } catch (err) {
    // Phân loại lỗi bằng cơ chế nội bộ; không chép err.message vào log.
    const reasonCode = classifyLoginFailure(err);
    logLoginEvent({
      requestId,
      outcome: "failure",
      reasonCode,
      durationMs: Date.now() - started,
    });
    res.sendStatus(401);
  }
});
```

Đây là **mã minh họa**, giả định middleware, logger, hàm xác thực và hàm phân loại lỗi đã được triển khai phù hợp. Việc sử dụng enum hoặc union type giúp giới hạn giá trị của trường, nhưng trong môi trường thực còn phải **xác thực dữ liệu ở runtime**, nhất là khi các giá trị đi từ request bên ngoài. Cần bảo đảm thư viện logger và middleware tự động không bổ sung request body hoặc exception gốc ở lớp khác.

### 7.3. Cấu trúc log an toàn cho HTTP

Mẫu cấu trúc phù hợp trong nhiều API:

```json
{
  "timestamp": "2026-11-30T03:00:00Z",
  "level": "INFO",
  "service": "checkout-api",
  "event": "http_request_finished",
  "request_id": "req-8db2",
  "method": "POST",
  "route_template": "/orders/{orderId}/confirm",
  "status_code": 200,
  "duration_ms": 83
}
```

Không dùng URL đầy đủ `/orders/12345/confirm?token=...` làm route label. Trong một số mô hình, ngay cả resource ID cũng có thể liên kết đến cá nhân; chỉ ghi khi cần cho mục đích và có kiểm soát tương ứng. Với security event hoặc audit event có mục đích xác định, một schema riêng có thể cho phép thêm `actor_ref` hoặc `resource_ref` đã đánh giá rủi ro.

## 8. Bảo vệ log còn lại trên toàn bộ pipeline

Một hệ thống dù được thiết kế tốt vẫn phải bảo vệ những metadata có khả năng liên kết đến cá nhân hoặc tiết lộ hoạt động nội bộ.

```mermaid
flowchart LR
    A[Ứng dụng/API] -->|Sự kiện theo allowlist| B[Logger / SDK]
    B -->|TLS; lọc bổ sung| C[Collector / Agent]
    C --> D[Kho log / SIEM]
    D --> E[Dashboard và cảnh báo]
    D --> F[Chính sách lưu giữ, xóa và kiểm toán]
    G[Quản lý quyền truy cập] -.-> C
    G -.-> D
    G -.-> E
```

Các biện pháp cần kết hợp:

1. **Phân quyền theo vai trò và mục đích:** Tách quyền xem log vận hành, log bảo mật và log kiểm toán; không cấp quyền rộng cho toàn bộ nhân viên. Có cơ chế cấp quyền tạm thời khi điều tra sự cố nếu phù hợp.
2. **Mã hóa khi truyền và lưu:** Bảo vệ kết nối giữa ứng dụng, agent, collector và kho log; quản lý khóa, bản sao lưu, chính sách truy xuất. Mã hóa không thay thế việc bỏ dữ liệu nhạy cảm khỏi log.
3. **Giới hạn lưu giữ:** Xác định retention theo loại log và nghĩa vụ, tự động hết hạn. Các bản xuất, bản sao, archive, snapshot, hệ thống tìm kiếm và dashboard cần được đưa vào phạm vi quản lý.
4. **Quản lý chia sẻ với nhà cung cấp:** Kiểm tra dữ liệu nào được SDK/agent đưa ra ngoài, nơi lưu, thời hạn, khả năng xóa, kiểm soát truy cập, thỏa thuận xử lý dữ liệu và cấu hình thu thập.
5. **Kiểm toán thao tác nhạy cảm:** Theo dõi ai đã đọc, xuất, chia sẻ hoặc thay đổi cấu hình lưu giữ log; không ghi nội dung bí mật mới vào log kiểm toán.
6. **Bảo vệ tính toàn vẹn:** Với log bảo mật và audit, cần cơ chế hạn chế sửa/xóa trái phép, đồng bộ thời gian và kiểm soát nguồn phát sinh để phục vụ điều tra đáng tin cậy.
7. **Quản trị môi trường:** Dữ liệu production không được tùy tiện chuyển sang môi trường phát triển hoặc test thông qua bản xuất log. Khi gỡ lỗi, ưu tiên dữ liệu giả lập hoặc trường đã làm sạch.

### 8.1. Retention không nên được chọn chỉ vì khả năng lưu trữ

Kho log có thể có khả năng giữ dữ liệu nhiều năm, nhưng điều đó không có nghĩa nên giữ lâu như vậy. Cần phân biệt log vận hành với log bảo mật hoặc log kiểm toán mà chính sách, hợp đồng hay nghĩa vụ cụ thể có thể yêu cầu thời hạn khác nhau. Thời hạn cần được quyết định từ mục đích xử lý, yêu cầu điều tra và nghĩa vụ áp dụng, ghi nhận bằng chính sách rồi tự động thực thi.

### 8.2. Thu thập ở bên thứ ba cũng là hoạt động xử lý

Khi APM, crash reporting hoặc hệ thống SIEM do nhà cung cấp vận hành nhận dữ liệu, tổ chức cần biết trường nào được truyền đi, tài khoản nào có thể xem và việc yêu cầu xóa, ngừng thu hoặc giới hạn lưu được hỗ trợ ra sao. Không nên mặc định chế độ `default` của SDK là phù hợp với chính sách privacy. Cần kiểm tra cả dữ liệu được gửi trong giai đoạn thiết lập SDK và khi xảy ra exception.

## 9. Kiểm thử: làm sao biết log đã sạch?

Một quy tắc “không log mật khẩu” chỉ hữu ích khi được kiểm chứng trong cả luồng xử lý và các lớp quan sát liên quan.

### 9.1. Kiểm tra theo luồng dữ liệu

1. **Kiểm kê điểm phát sinh:** Application logger, HTTP middleware, ORM, database logging, API gateway, reverse proxy, queue, tracing, APM, crash SDK, frontend console.
2. **Định nghĩa schema được phép:** Nêu rõ loại event, trường, kiểu dữ liệu, giá trị được phép, người sử dụng và thời hạn lưu.
3. **Dùng dữ liệu kiểm thử giả lập:** Gửi request chứa các giá trị sentinel dành riêng cho kiểm thử, chẳng hạn `TEST_ONLY_FAKE_PASSWORD_123`. Không dùng credential hay PII thật để thử rò rỉ.
4. **Kiểm tra toàn pipeline:** Tìm sentinel trong output ứng dụng, collector, kho log, tracing, metrics và dashboard liên quan. Lưu ý log có thể bị đẩy lên bất đồng bộ.
5. **Kiểm tra tình huống lỗi:** Timeout, xác thực thất bại, validation error, database error, retry, dead-letter queue, exception, crash và đường code DEBUG.
6. **Tích hợp kiểm tra vào phát hành:** Review điểm logging mới, kiểm tra cấu hình SDK và test theo schema khi thay đổi API hoặc thư viện.

### 9.2. Mẫu kịch bản xác minh

| Kịch bản | Dữ liệu giả lập gửi vào | Kết quả cần có |
| --- | --- | --- |
| Đăng nhập thất bại | Email và mật khẩu giả | Có event `login_attempt`, kết quả và request ID; không chứa email/password. |
| Đặt lại mật khẩu | Token giả trong liên kết | Không thấy token trong URL log, trace, analytics hoặc error report. |
| Lỗi database | Chuỗi query có giá trị định danh giả | Chỉ có loại lỗi, query template hoặc mã truy vấn; không thấy bind parameter nhạy cảm. |
| Upload hồ sơ | Tệp mẫu chứa trường nhạy cảm giả | Log chỉ ghi mã thao tác, kích thước cần thiết và kết quả; không ghi nội dung tệp. |
| Lỗi thanh toán | Số thẻ giả theo quy trình test và mã lỗi giả | Không có PAN/CVV/PIN trong log; chỉ có kết quả và tham chiếu an toàn. |
| Cảnh báo hiệu năng | Nhiều user ID giả | Không xuất hiện user ID hoặc email ở label của metric. |

**Kiểm thử không thay thế review thiết kế:** Một bộ lọc chỉ nhận diện trường có tên `password` có thể bỏ sót `pwd`, `passcode`, `credential` hoặc trường dữ liệu nhạy cảm nằm sâu trong JSON. Do đó, allowlist tại nguồn hiệu quả hơn việc dựa toàn bộ vào danh sách từ khóa bị cấm.

## 10. Phải làm gì nếu dữ liệu nhạy cảm đã bị ghi vào log?

Khi phát hiện việc đưa dữ liệu nhạy cảm vào log, cần vừa ngăn phát sinh tiếp vừa đánh giá dữ liệu đã lan truyền đến đâu. Quy trình xử lý nên phối hợp nhóm vận hành, bảo mật và phụ trách quyền riêng tư theo mức nghiêm trọng thực tế.

1. **Ngăn phát sinh tiếp:** Vô hiệu hóa log gây rò rỉ, chuyển sang schema an toàn hoặc cập nhật cấu hình SDK; kiểm tra cả gateway, tracing và bản sao.
2. **Khoanh vùng:** Xác định loại dữ liệu, khoảng thời gian, dịch vụ, collector, kho lưu, bên nhận, số bản ghi, tài khoản có quyền truy cập và khả năng xuất ra ngoài.
3. **Bảo vệ quyền truy cập:** Hạn chế người xem, bảo vệ hiện trường phục vụ điều tra khi cần; tránh tạo thêm bản sao dữ liệu nhạy cảm trong ticket hay chat điều phối.
4. **Xử lý bí mật có thể bị lộ:** Nếu token, mật khẩu hệ thống, API key hoặc khóa bị lộ, cân nhắc thu hồi, luân chuyển hoặc vô hiệu hóa theo loại credential và phạm vi sự cố. Xóa log không làm credential bị lộ trở nên an toàn.
5. **Xóa hoặc cách ly dữ liệu theo quy trình:** Thực hiện với kho log, bản xuất, lưu trữ dài hạn, cache và bên cung cấp; cân nhắc nghĩa vụ bảo toàn bằng chứng, pháp lý hoặc an toàn khi áp dụng.
6. **Đánh giá tác động:** Xem xét nguy cơ đối với chủ thể dữ liệu, yêu cầu thông báo hoặc báo cáo theo quy định áp dụng, cũng như các biện pháp giảm thiểu phù hợp.
7. **Phòng tái diễn:** Điều chỉnh schema allowlist, cấu hình thu thập, quy trình review, quyền truy cập và bài kiểm tra sentinel.

Không nên dán toàn bộ dòng log nhạy cảm vào báo cáo sự cố để “cung cấp bằng chứng”. Hãy dùng mã sự kiện, ID tham chiếu, mô tả loại trường và một cách truy xuất bằng chứng có kiểm soát khi thật sự cần.

## 11. Đánh giá tác động quyền riêng tư đối với logging và monitoring

Trong Privacy by Design, cần xem xét rủi ro trước khi đưa công cụ logging/monitoring mới vào hệ thống hoặc mở rộng phạm vi dữ liệu thu thập. Các câu hỏi gợi ý cho đánh giá tác động quyền riêng tư:

| Câu hỏi | Ví dụ bằng chứng cần kiểm tra |
| --- | --- |
| Vì sao cần từng loại log? | Danh mục mục đích, loại event và nhóm sử dụng. |
| Có trường nào có thể bỏ đi? | Schema allowlist, cấu hình request/response capture và lý do giữ trường. |
| Log có tạo hồ sơ hành vi người dùng không? | Khả năng liên kết actor ID, IP, thời gian, route, device ID qua nhiều sự kiện. |
| Ai có thể xem hoặc xuất log? | Vai trò IAM/RBAC, quyền trên dashboard, lịch sử truy cập và xuất dữ liệu. |
| Log có ra bên thứ ba hoặc khu vực khác không? | Cấu hình agent/collector, hợp đồng, vị trí xử lý và dữ liệu được chuyển. |
| Dữ liệu được giữ bao lâu? | Retention theo loại log, cấu hình xóa, backup, archive và bản xuất. |
| Có thể đáp ứng quyền của chủ thể dữ liệu không? | Cách tìm dữ liệu liên quan, quy trình truy cập/xóa/hạn chế theo nghĩa vụ áp dụng. |
| Nếu log bị lộ thì hậu quả gì? | Phân loại dữ liệu, kịch bản rủi ro, phạm vi ảnh hưởng và biện pháp ứng phó. |

**Rủi ro còn lại** phải được ghi nhận rõ. Ví dụ, thay email bằng mã giả danh giúp giảm lộ định danh trực tiếp, nhưng log vẫn có thể tái tạo hành vi truy cập theo thời gian. Mã hóa kho log bảo vệ dữ liệu khi lưu, song nhân viên có quyền mở dashboard vẫn có thể đọc các trường cá nhân đã được thu thập.

## 12. Checklist triển khai logging an toàn cho privacy

- [ ] Mỗi loại log có mục đích cụ thể; schema xác định rõ trường được phép và mức log.
- [ ] Không ghi mật khẩu, OTP, token, session cookie, API key, private key, secret, CVV/PIN hoặc các giá trị xác thực thô.
- [ ] Không log nguyên request, response, header, body, cookie, query string, đối tượng người dùng hoặc lỗi chưa kiểm soát.
- [ ] URL được ghi ở dạng route template; header và query parameter được chọn theo allowlist.
- [ ] Thông tin cá nhân như email, IP, user ID, địa chỉ, vị trí và device ID chỉ được thu khi có mục đích được đánh giá; ưu tiên request ID hoặc mã giả danh.
- [ ] Metric và trace không gắn dữ liệu cá nhân vào label, baggage hoặc thuộc tính span.
- [ ] Ứng dụng, proxy, database, collector, APM, crash SDK và hệ thống hỗ trợ được kiểm tra nhất quán.
- [ ] Có phân quyền truy cập và xuất log, kiểm toán người xem, bảo vệ đường truyền và nơi lưu.
- [ ] Retention, backup, bản xuất, chia sẻ bên thứ ba và quy trình xóa được xác định trước.
- [ ] Có thử nghiệm sentinel với dữ liệu giả cho cả đường xử lý thành công và lỗi.
- [ ] Có quy trình xử lý rò rỉ log, thu hồi credential, đánh giá tác động và ngăn tái diễn.
- [ ] Chính sách log hỗ trợ minh bạch và quyền của chủ thể dữ liệu theo nghĩa vụ áp dụng.

## 13. Bài tập tình huống

Một ứng dụng đặt lịch khám bệnh triển khai các đoạn logging sau:

```ts
logger.info({ body: req.body }, "appointment request");
logger.debug({ url: req.originalUrl, headers: req.headers }, "incoming");
logger.error({ error: err, patient: patientRecord }, "booking failed");
metrics.increment("booking_failure", { email: req.body.email });
```

Ngoài ra, APM được cấu hình tự động thu request/response body và logs được giữ 18 tháng theo thiết lập mặc định. Nhóm vận hành cần biết số lượt đặt lịch thất bại, nguyên nhân lỗi và thời gian phản hồi.

**Yêu cầu:** Xác định ít nhất năm điểm có nguy cơ làm lộ dữ liệu cá nhân; đề xuất một schema log đủ để giám sát; nêu ba việc cần làm với hạ tầng và vòng đời log.

**Gợi ý đáp án:**

1. `req.body` có thể chứa thông tin liên hệ, lý do khám hoặc dữ liệu sức khỏe. `req.originalUrl` có thể chứa query nhạy cảm. `req.headers` có thể có cookie hoặc authorization token. `err` có thể mang dữ liệu trong thông báo lỗi. `patientRecord` chứa hồ sơ cá nhân. Email trong metric label vừa liên kết người dùng vừa làm tăng cardinality. APM đang tự thu body có thể tạo thêm bản sao. Thời hạn 18 tháng cần được đánh giá theo mục đích thực tế.
2. Một schema có thể gồm `event=appointment_booking_failed`, `request_id`, `service`, `route_template`, `error_code` thuộc danh sách cố định, `duration_ms`, `timestamp`; có thể thêm mã actor/resource có kiểm soát riêng nếu mục đích audit thực sự yêu cầu.
3. Tắt thu body/header nhạy cảm ở APM và các lớp liên quan; áp dụng allowlist từ nguồn cùng kiểm thử dữ liệu giả; thiết lập retention theo mục đích, kiểm soát quyền xem/xuất, bảo vệ kênh truyền và kho lưu, rà soát nhà cung cấp và quy trình xóa.

## 14. Ghi nhớ

**Log là một luồng dữ liệu có vòng đời riêng.** Bất cứ trường nào được ghi lại đều có thể bị sao chép sang hệ thống giám sát, kho phân tích, bản sao lưu và bảng điều khiển với phạm vi truy cập rộng hơn hệ thống ban đầu. Vì thế, bảo vệ privacy đòi hỏi thiết kế log từ mục đích cần quan sát: ưu tiên mã sự kiện, trạng thái, thời lượng, request ID; tuyệt đối loại bí mật xác thực và hạn chế tối đa nội dung cá nhân. Allowlist, lọc tại nguồn, kiểm soát truy cập, lưu giữ có thời hạn, minh bạch và đánh giá tác động quyền riêng tư phải phối hợp trong toàn bộ quy trình logging và monitoring.
