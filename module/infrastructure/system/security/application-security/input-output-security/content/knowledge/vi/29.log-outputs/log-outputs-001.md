# Sanitize dữ liệu trước khi ghi log

## Mục tiêu

Log giúp vận hành, giám sát và điều tra sự cố, nhưng nội dung log thường được tạo từ request, header, cookie, dữ liệu nghiệp vụ, lỗi của thư viện và output từ dịch vụ khác. Những giá trị này có thể chứa bí mật, dữ liệu cá nhân, nội dung không tin cậy hoặc ký tự điều khiển. Nếu ghi nguyên văn, log có thể trở thành nơi rò rỉ credential, nơi lưu dữ liệu vượt quá mục đích cần thiết hoặc một kênh log injection khiến người đọc và công cụ phân tích hiểu sai sự kiện.

Sanitize dữ liệu trước khi ghi log là một phần của kiểm soát output. Ứng dụng cần quyết định trường nào thật sự cần ghi, loại bỏ hoặc che dữ liệu nhạy cảm, giới hạn độ dài và cấu trúc, rồi serialize hoặc encode theo định dạng log. Việc escape ký tự chỉ giải quyết cách biểu diễn; nó không làm cho một bí mật trở nên phù hợp để ghi log. Ngược lại, redaction không thay thế việc encode khi dữ liệu được đưa vào log line, JSON, terminal, dashboard hoặc hệ thống tìm kiếm.

Nguyên tắc là log theo allowlist field nghiệp vụ, chỉ giữ dữ liệu tối thiểu cần cho mục đích vận hành, redaction ở ranh giới trước khi dữ liệu rời ứng dụng, và dùng structured logger có serializer chuẩn. Không nối chuỗi không tin cậy vào log line. Không ghi raw request, cookie, token, mật khẩu, private key hoặc payload nhạy cảm chỉ để tiện debug.

Sau bài học, người học có thể:

1. Giải thích rủi ro rò rỉ dữ liệu và log injection khi ghi dữ liệu không tin cậy.
2. Phân biệt data minimization, redaction, pseudonymization, validation, sanitization và output encoding.
3. Xác định dữ liệu nào được phép ghi theo mục đích và phân loại nhạy cảm.
4. Thiết kế structured logging với field allowlist và serializer chuẩn.
5. Xử lý CR, LF, tab, control character, delimiter và giá trị nhiều dòng.
6. Redact header, cookie, query parameter, body, exception và output từ tiến trình.
7. Giới hạn kích thước, cardinality và độ nhạy của log field.
8. Kiểm thử log injection, secret leakage, viewer context và pipeline thu thập log.

## 1. Vì sao dữ liệu log cần được kiểm soát?

### 1.1. Log thường tập hợp dữ liệu từ nhiều nguồn

Một log event có thể chứa:

- Request ID, route, method, status code và thời gian xử lý.
- User ID, tenant ID hoặc service identity.
- Query parameter, header và cookie.
- Tên file, đường dẫn, object ID và metadata upload.
- Thông báo lỗi từ ứng dụng hoặc thư viện.
- stdout, stderr và exit code của tiến trình con.
- Payload từ queue, webhook hoặc dịch vụ tích hợp.
- Dữ liệu nghiệp vụ như email, số điện thoại, địa chỉ hoặc thông tin thanh toán.

Không phải mọi trường đều cần thiết để điều tra. Một số trường có thể chứa secret hoặc dữ liệu cá nhân. Dữ liệu do client gửi vẫn không tin cậy dù request đã qua authentication. Exception và diagnostic của thư viện cũng có thể chứa giá trị đầu vào hoặc đường dẫn nội bộ.

### 1.2. Log là một nơi lưu trữ dữ liệu có vòng đời riêng

Log có thể được gửi qua agent, queue, collector, search cluster, SIEM, dashboard, backup và hệ thống hỗ trợ. Nhiều người hoặc dịch vụ có thể truy cập log hơn hệ thống nghiệp vụ ban đầu. Log thường được sao chép, lưu lâu, index và export.

Vì vậy, ghi một giá trị vào log có thể mở rộng audience và thời gian lưu của dữ liệu. Xóa dữ liệu trong database không tự xóa bản sao đã được gửi tới log platform hoặc backup.

Đánh giá log như một data store:

- Ai được xem và export?
- Log được gửi tới đâu?
- Có mã hóa khi truyền và khi lưu không?
- Thời gian retention là bao lâu?
- Có backup, replica hoặc archive không?
- Có thể xóa hoặc hạn chế dữ liệu theo yêu cầu hợp lệ không?
- Dữ liệu nào được index hoặc hiển thị trên dashboard?
- Nhà cung cấp hoặc service account nào có quyền đọc?

### 1.3. Hai nhóm rủi ro chính

**Rò rỉ dữ liệu:** log lưu token, mật khẩu, cookie, thông tin thanh toán, dữ liệu cá nhân hoặc payload riêng tư. Người có quyền đọc log có thể không có quyền đọc dữ liệu nghiệp vụ tương ứng.

**Log injection:** dữ liệu không tin cậy chứa newline, carriage return, tab, escape sequence hoặc delimiter làm giả thêm log event, thay đổi field, làm hỏng parser hoặc tạo nội dung gây nhầm lẫn trong terminal và dashboard.

Một hệ thống có thể gặp cả hai rủi ro cùng lúc. Ví dụ, raw Authorization header vừa tiết lộ credential vừa chứa dữ liệu do client kiểm soát có thể làm sai cấu trúc log nếu được nối trực tiếp vào một dòng text.

## 2. Phân biệt các kiểm soát trước khi ghi log

Các thuật ngữ này giải quyết những câu hỏi khác nhau:

| Kiểm soát | Câu hỏi | Ví dụ |
|---|---|---|
| Data minimization | Có cần ghi trường này không? | Chỉ ghi route template thay vì full URL có query |
| Redaction | Có cần che hoặc loại bỏ phần nhạy cảm không? | Bỏ Authorization header và cookie |
| Pseudonymization | Có cần liên kết sự kiện mà không lộ định danh gốc không? | Dùng HMAC của account ID |
| Validation | Giá trị có đúng schema và giới hạn không? | Status code là số nguyên trong miền hợp lệ |
| Sanitization cho log | Giá trị cần được biến đổi thế nào để không phá cấu trúc log? | Loại hoặc biểu diễn control character |
| Serialization/output encoding | Giá trị được biểu diễn an toàn trong format hoặc sink nào? | JSON serializer, terminal-safe encoding |

Không có một hàm sanitize chung có thể thay thế tất cả. Việc che token phải xảy ra trước khi serialize; JSON serializer không tự biết trường nào là bí mật. Ngược lại, redaction không đảm bảo một giá trị còn lại không thể tạo newline hoặc escape sequence trong log format.

### 2.1. Data minimization trước mọi biến đổi

Nếu không cần giá trị thì đừng ghi nó. Đây là cách giảm rủi ro tốt hơn việc cố mask sau khi đã tạo log event.

Ví dụ, để điều tra request chậm, thường cần route template, method, status, duration và request ID. Không cần lưu toàn bộ query string, body, cookie hoặc Authorization header.

Ưu tiên ghi:

- Route template như /api/orders/{id}, thay vì URL chứa identifier và query.
- Loại lỗi và error code, thay vì toàn bộ request body.
- Tenant ID nội bộ hoặc mã tham chiếu đã được phê duyệt, thay vì tên và thông tin cá nhân.
- Kích thước payload, thay vì payload.
- Kết quả validation và mã quy tắc, thay vì giá trị bị từ chối.
- Request ID, thay vì session token.

### 2.2. Redaction không phải encoding

Redaction loại bỏ hoặc thay thế dữ liệu nhạy cảm, ví dụ:

~~~text
Authorization: Bearer [REDACTED]
Cookie: [REDACTED]
password: [REDACTED]
~~~

Sau redaction, phần còn lại vẫn có thể chứa newline, tab, escape sequence hoặc chuỗi dài bất thường. Vẫn cần serializer và encoding phù hợp với log sink.

Không dùng ký tự che như dấu sao để thay một phần token nếu phần còn lại vẫn đủ để tái sử dụng hoặc đoán secret. Với credential, thường nên bỏ toàn bộ value.

### 2.3. Pseudonymization cần được thiết kế

Đôi khi vận hành cần biết nhiều sự kiện có liên quan tới cùng một account mà không ghi định danh gốc. Có thể dùng mã tham chiếu nội bộ hoặc HMAC với key được quản lý riêng.

Không dùng hash không khóa cho identifier có không gian giá trị nhỏ như email hoặc số điện thoại; attacker có thể thử từ điển để suy ra giá trị gốc. Nếu dùng HMAC:

- Dùng key riêng cho mục đích log correlation.
- Không dùng lại key ký token hoặc mã hóa nghiệp vụ.
- Giới hạn ai có quyền truy cập key.
- Có kế hoạch rotation và xử lý việc correlation qua các giai đoạn.
- Không ghi key hoặc input gốc vào log.
- Xác định thời hạn lưu của pseudonymous identifier.

Pseudonymization không đồng nghĩa anonymization. Giá trị vẫn có thể liên kết với một cá nhân nếu có key hoặc dữ liệu bổ trợ.

## 3. Phân loại dữ liệu trước khi thiết kế log schema

### 3.1. Nhóm thường không được ghi

Trừ khi có quy trình được phê duyệt riêng và biện pháp bảo vệ tương ứng, không ghi:

- Password, PIN và câu trả lời xác minh.
- Session ID, access token, refresh token và API key.
- Authorization header, cookie value và CSRF secret.
- Private key, signing key, encryption key và credential.
- Dữ liệu thẻ thanh toán hoặc authentication data.
- Toàn bộ nội dung hồ sơ y tế, giấy tờ hoặc dữ liệu cá nhân nhạy cảm.
- Raw request/response body có thể chứa các dữ liệu trên.
- Nội dung file upload không cần thiết cho chẩn đoán.
- Secret trong environment hoặc command line của tiến trình.

Nếu cần xác nhận credential có được gửi hay không, ghi một boolean hoặc error code, không ghi credential.

### 3.2. Nhóm chỉ ghi khi có mục đích

Một số dữ liệu có thể hữu ích nhưng cần giới hạn:

| Dữ liệu | Cách ghi phù hợp |
|---|---|
| User/account identifier | Mã nội bộ hoặc pseudonymous ID theo policy |
| Email/phone | Bỏ, mask một phần theo mục đích hoặc dùng reference ID |
| IP address | Chỉ ghi khi có mục đích an ninh/vận hành, giới hạn truy cập và retention |
| User-Agent | Giới hạn độ dài, chuẩn hóa và tránh ghi toàn bộ nếu không cần |
| Query parameter | Allowlist tên và giá trị cần thiết; bỏ token và dữ liệu cá nhân |
| File path | Ghi asset ID hoặc path tương đối đã chuẩn hóa, không ghi path nhạy cảm |
| Exception message | Mã lỗi và message đã redaction; stack trace ở kênh có kiểm soát |
| SQL diagnostic | Query template hoặc operation ID, không ghi bind values nhạy cảm |
| Process output | Chỉ ghi mã trạng thái hoặc đoạn output đã giới hạn và redaction |

### 3.3. Allowlist field thay vì log toàn object

Không serialize toàn bộ request, user object, ORM entity hoặc exception context vào log. Object có thể có field mới được thêm về sau như passwordHash, resetToken, internalNote hoặc paymentData. Logging toàn object khiến schema mở rộng ngoài dự kiến.

Tạo log event từ danh sách field được phép:

~~~javascript
logger.info({
  event: "order.update.completed",
  requestId: context.requestId,
  actorRef: context.actorLogRef,
  tenantRef: context.tenantLogRef,
  route: "PATCH /api/orders/{id}",
  statusCode: 200,
  durationMs: 84
});
~~~

Các field actorRef và tenantRef trong ví dụ là giá trị đã được tạo theo logging policy. Không đưa toàn bộ context hoặc object người dùng vào logger.

### 3.4. Schema log cần ổn định và có phiên bản

Định nghĩa event name, field type, độ dài tối đa và sensitivity cho từng field. Ví dụ:

| Field | Kiểu | Giới hạn | Phân loại |
|---|---|---|---|
| event | Enum/string allowlist | 80 ký tự | Nội bộ |
| requestId | ID theo format | 64 ký tự | Nội bộ |
| route | Route template | 200 ký tự | Nội bộ |
| method | Enum | 16 ký tự | Nội bộ |
| statusCode | Integer | 100–599 | Nội bộ |
| durationMs | Number | Không âm, có giới hạn | Nội bộ |
| actorRef | Pseudonymous ID | 128 ký tự | Hạn chế |
| errorCode | Enum | 80 ký tự | Nội bộ |
| message | Template cố định | 500 ký tự | Nội bộ |
| schemaVersion | Integer/string | Theo contract | Nội bộ |

Schema giúp phát hiện field bất thường, giảm cardinality và giữ dashboard ổn định. Không cho client quyết định event name hoặc key tùy ý nếu điều đó làm tăng không kiểm soát số lượng field hoặc index.

## 4. Phòng chống log injection

### 4.1. Newline và delimiter có thể tạo giả event

Một logger text đơn giản có thể ghi mỗi event trên một dòng. Nếu message chứa CR hoặc LF từ input, dữ liệu đó có thể tạo dòng mới giống như một log event riêng.

Mẫu nguy hiểm:

~~~javascript
logger.info("Login failed for user: " + userSuppliedName);
~~~

Nếu userSuppliedName chứa newline và nội dung giống format log, người đọc có thể hiểu nhầm một phần input là sự kiện do hệ thống tạo. Một số parser cũng có thể chia event theo newline và gán sai severity, timestamp hoặc source.

Không nối dữ liệu không tin cậy vào message format. Dùng field có cấu trúc và serializer chuẩn. Nếu buộc ghi text line, phải biểu diễn CR, LF và control character theo quy tắc format đã chọn.

### 4.2. Control character và terminal escape

Ngoài CR/LF, input có thể chứa:

- Tab và ký tự điều khiển ASCII.
- Escape sequence dùng để đổi màu hoặc di chuyển con trỏ terminal.
- Unicode line separator hoặc paragraph separator.
- Byte không hợp lệ theo encoding.
- Ký tự định hướng văn bản hoặc ký tự zero-width có thể làm nội dung hiển thị khác dự kiến.
- Delimiter đặc biệt của CSV, syslog hoặc format riêng.

Không chỉ lọc hai ký tự xuống dòng rồi coi log an toàn. Xác định tập ký tự được phép cho từng field. Với identifier, dùng allowlist ký tự hẹp; với free text, giữ nội dung cần thiết nhưng giới hạn, encode control character và hiển thị an toàn trong viewer.

### 4.3. Structured logging giảm lỗi phân tách

JSON logger có serializer chuẩn sẽ biểu diễn dấu nháy, backslash và newline bên trong string theo cú pháp JSON. Một newline trong field thường được encode thành escape sequence trong JSON text, thay vì tạo một physical line mới trong event.

Ví dụ event:

~~~json
{
  "event": "authentication.failed",
  "requestId": "req-42",
  "userInput": "name with newline\nsecond part"
}
~~~

Khi JSON serializer hoạt động đúng, newline nằm trong string được serialize thành ký tự escape trong representation JSON. Không tự nối JSON string hoặc tự escape thủ công rồi truyền qua serializer, vì có thể tạo double-encoding hoặc JSON sai.

Structured logging vẫn cần redaction, field allowlist, size limit và viewer-safe rendering. Một field có thể hợp lệ về JSON nhưng vẫn chứa secret hoặc dữ liệu gây hại khi được export sang terminal hay HTML dashboard.

### 4.4. Text log cần quy tắc encoding rõ

Nếu hệ thống bắt buộc ghi text line:

- Dùng format có delimiter và quoting được đặc tả.
- Encode CR, LF, tab và control character.
- Giới hạn độ dài field.
- Không cho input quyết định timestamp, severity, logger name hoặc source field.
- Dùng message template cố định.
- Ghi dữ liệu không tin cậy trong field được đánh dấu rõ.
- Kiểm thử parser và viewer với newline, Unicode và escape sequence.

Không tự chế một quy tắc escaping mà collector không hiểu. Producer và consumer phải thống nhất representation.

## 5. Redact dữ liệu nhạy cảm theo nguồn

### 5.1. HTTP headers

Header thường có dữ liệu nhạy cảm. Tạo allowlist các header thực sự cần ghi, ví dụ một số correlation header hoặc content type. Các header xác thực cần loại bỏ:

- Authorization.
- Proxy-Authorization.
- Cookie.
- Set-Cookie.
- Header nội bộ mang token hoặc credential.
- Header chứa chữ ký webhook hoặc secret.

Không log toàn bộ headers object. Header name không bảo đảm value an toàn; custom header có thể mang PII hoặc token.

Nếu cần ghi Content-Type, Content-Length hoặc request ID, lấy đúng field đã parse và giới hạn. Không ghi raw header block.

### 5.2. Query string và URL

Full URL có thể chứa access token, email, reset code, search query hoặc thông tin cá nhân. Ghi route template thay vì URL thực tế khi có thể.

Nếu cần query parameter:

1. Allowlist tên parameter.
2. Bỏ parameter nhạy cảm như token, code, key hoặc session.
3. Chỉ ghi giá trị đã giới hạn và redaction.
4. Không ghi fragment hoặc URL userinfo.
5. Không ghi URL sau redirect nếu nó có thể chứa credential.
6. Không ghi query string nguyên vẹn chỉ vì request tracing cần một URL.

URL cũng cần được encode khi hiển thị trong dashboard; log storage không phải HTML context.

### 5.3. Cookie và session

Không ghi Cookie hoặc Set-Cookie header nguyên văn. Session ID và token có thể cho phép chiếm phiên nếu log bị lộ.

Nếu cần correlation theo session:

- Tạo session reference riêng cho log bằng HMAC hoặc ID không thể dùng làm credential.
- Không dùng chính session ID làm request correlation key.
- Không ghi token đã decode hoặc payload claims nhạy cảm.
- Redact cookie value tại middleware logging trước khi event được tạo.
- Kiểm thử mọi logger của framework, reverse proxy và error handler.

HttpOnly và Secure không bảo vệ cookie khỏi việc ứng dụng tự ghi nó vào log.

### 5.4. Request và response body

Mặc định không log raw body. Nếu cần chẩn đoán:

- Chỉ ghi field allowlist theo endpoint.
- Bỏ password, token, secret, payment data và dữ liệu nhạy cảm.
- Giới hạn kích thước và số field.
- Không log multipart file content hoặc binary body.
- Với JSON, parse theo schema và tạo event riêng từ field cần thiết.
- Với XML, form hoặc message khác, dùng parser tương ứng và schema rõ.
- Tránh ghi body trước validation nếu dữ liệu có thể chứa payload độc hại hoặc rất lớn.

Không dùng regex chung để tìm và xóa secret trong mọi payload. Secret có thể xuất hiện dưới tên field khác hoặc trong nested structure. Schema-aware allowlist an toàn hơn.

### 5.5. Exception và stack trace

Exception message có thể bao gồm SQL, URL, file path, header, token hoặc input gốc. Không log toàn bộ object exception mà không hiểu serializer của framework.

Thiết kế event gồm:

- Error code ổn định.
- Loại exception đã allowlist.
- Request ID.
- Operation hoặc route template.
- Message template đã kiểm soát.
- Stack trace ở nơi có quyền truy cập hạn chế nếu thật sự cần.
- Redacted context và thông tin phiên bản cần thiết.

Không trả stack trace cho client. Không đưa raw exception message vào HTML dashboard. Nếu cần stack trace để debug, giữ ở kênh restricted với retention ngắn hơn và redaction phù hợp.

### 5.6. stdout, stderr và output từ hệ điều hành

Output của process có thể phản chiếu input, đường dẫn nội bộ hoặc dữ liệu file. Không ghi toàn bộ output vô hạn.

- Chỉ ghi mã trạng thái, exit code và loại lỗi cần thiết.
- Nếu cần trích đoạn output, giới hạn byte/character count.
- Redact token, path hoặc dữ liệu nhạy cảm theo schema của tool.
- Encode control character trước khi đưa vào text log.
- Không ghi command line có secret hoặc raw arguments chứa dữ liệu người dùng.
- Không để process output quyết định log level hoặc event name.

## 6. Không phá hủy giá trị điều tra khi sanitize log

### 6.1. Giữ evidence ở mức cần thiết

Sanitize không có nghĩa xóa hết dữ liệu hữu ích. Nếu một request chứa identifier sai định dạng, log có thể cần ghi loại lỗi, độ dài, format class hoặc hash có khóa để phát hiện pattern. Nhưng không nhất thiết ghi raw value.

Ví dụ, thay vì log một token sai định dạng, có thể ghi:

~~~json
{
  "event": "token.validation.failed",
  "requestId": "req-42",
  "reason": "invalid_encoding",
  "inputLength": 173,
  "tokenFingerprint": "hmac:v2:..."
}
~~~

Fingerprint phải được tạo bằng key dành riêng cho logging và không thể dùng thay token. Không dùng hash không khóa cho giá trị có entropy thấp.

### 6.2. Redaction phải nhất quán và có thể kiểm thử

Nếu cùng một field được redact ở middleware nhưng không redact trong exception handler, dữ liệu vẫn có thể rò rỉ. Tạo logging policy chung hoặc helper theo schema, nhưng tránh một regex tổng quát được áp dụng tùy tiện.

Quy định rõ:

- Field nào luôn bỏ.
- Field nào được mask một phần.
- Field nào được pseudonymize.
- Field nào được ghi nguyên vẹn vì đã được phân loại không nhạy cảm.
- Trường hợp nào cần escalation hoặc audit riêng.
- Cách kiểm thử khi schema thay đổi.

Không tự động giữ vài ký tự cuối của mọi secret. Với một số credential, cả prefix hoặc suffix cũng có thể giúp suy đoán hoặc xác nhận giá trị.

### 6.3. Không dùng raw log thay cho audit record

Audit event và diagnostic log có mục đích khác nhau. Audit cần ghi ai thực hiện hành động nào, trên tài nguyên nào, thời điểm và kết quả theo schema được phê duyệt. Diagnostic log phục vụ debug và vận hành.

Không dùng việc ghi raw request làm audit. Tạo audit event từ field nghiệp vụ đã xác minh, có access control, integrity protection và retention theo yêu cầu. Tránh đưa secret hoặc payload đầy đủ vào audit record.

## 7. Encoding theo log format và điểm hiển thị

### 7.1. JSON log

Dùng JSON serializer của thư viện. Không tự ghép dấu ngoặc, dấu nháy hoặc escape string. Đặt dữ liệu trong field string/number/boolean có schema rõ.

Khi collector parse JSON rồi hiển thị trong dashboard, dashboard vẫn cần encode theo HTML context. Một string hợp lệ trong JSON không tự động an toàn khi render thành HTML.

### 7.2. Syslog và format text

Syslog, journald, Windows Event Log và các log transport khác có quy tắc framing và metadata riêng. Dùng integration chính thức thay vì tự tạo một dòng text có vẻ giống format của hệ thống.

Không để input quyết định facility, severity, hostname hoặc timestamp. Dùng API của logger và trường metadata được phép.

### 7.3. CSV export

CSV có rủi ro formula injection khi một field bắt đầu bằng ký tự mà spreadsheet có thể diễn giải thành công thức, ví dụ dấu bằng hoặc các ký tự mở đầu công thức tương tự. Log export cho người vận hành không nên đưa raw field không tin cậy vào CSV rồi giả định đó chỉ là text.

Nếu xuất CSV:

- Dùng CSV serializer để quote delimiter và quote character.
- Áp dụng policy chống formula injection cho field không tin cậy.
- Phân biệt giá trị gốc với representation đã an toàn để mở bằng spreadsheet.
- Không làm thay đổi dữ liệu nguồn dùng cho điều tra.
- Ghi rõ export đã áp dụng transform nào.

### 7.4. Terminal và dashboard

Terminal có thể diễn giải ANSI escape sequence; dashboard có thể render HTML hoặc Markdown. Một log field an toàn trong JSON có thể gây hành vi khác khi được copy hoặc hiển thị ở sink khác.

- Dùng text rendering thay vì raw HTML.
- Encode control character khi hiển thị.
- Không tự động render Markdown từ log message không tin cậy.
- Giới hạn độ dài và cho phép xem raw representation có kiểm soát nếu cần điều tra.
- Không để log value điều khiển CSS, link destination hoặc component behavior.

### 7.5. Một dữ liệu, nhiều sink

Không tạo một chuỗi đã “sanitize cho mọi nơi”. Giữ event có cấu trúc và áp dụng serializer/encoding ở từng boundary:

~~~text
Untrusted source
      |
      v
Classification and field allowlist
      |
      v
Redaction / pseudonymization / size limits
      |
      v
Structured event
      |
      +----> JSON serializer ---> log collector
      |
      +----> HTML text encoding ---> dashboard
      |
      +----> CSV serializer + formula policy ---> export
      |
      +----> terminal-safe rendering ---> console
~~~

Mỗi sink có quy tắc riêng. Không dùng HTML entity encoding rồi lưu nó như dữ liệu log chuẩn, vì khi export sang JSON hoặc terminal có thể tạo double-encoding và làm sai nội dung.

## 8. Giới hạn độ dài, cấu trúc và cardinality

### 8.1. Giới hạn từng field

Một input rất dài có thể làm tăng chi phí storage, index và truy vấn, hoặc gây từ chối dịch vụ ở log pipeline. Đặt giới hạn cho từng field và tổng event.

Ví dụ:

- Event name và route template có giới hạn cố định.
- Identifier có độ dài theo schema.
- Error message có giới hạn và dùng template.
- User-Agent hoặc external label được cắt theo policy.
- stdout/stderr có byte limit riêng.
- Request body không được ghi raw.

Nếu cắt chuỗi, tránh cắt giữa một byte UTF-8 hoặc giữa representation đã encode khiến consumer parse sai. Dùng thư viện cắt theo code point hoặc byte boundary hợp lệ. Ghi cờ truncated và original length nếu cần.

### 8.2. Tránh high-cardinality field

Không đưa raw URL, query, email hoặc user input vào metric label hoặc index field có cardinality cao. Điều đó có thể làm tăng chi phí, giảm hiệu năng và khiến dữ liệu cá nhân xuất hiện trong hệ thống metric.

Dùng route template, event type, error code và các enum hữu hạn. Nếu cần identifier để truy vết, đặt trong log event có kiểm soát, không dùng làm label metric.

### 8.3. Kiểm soát nested object và array

Một object lồng sâu hoặc array rất lớn có thể gây tiêu tốn CPU và bộ nhớ khi serialize. Không log toàn object request. Chọn field cụ thể, giới hạn số phần tử, độ sâu và kích thước. Nếu cần ghi cấu trúc con, dùng schema rõ và serializer có giới hạn.

## 9. Ví dụ triển khai

### 9.1. Mẫu nguy hiểm: nối chuỗi và ghi raw header

~~~javascript
logger.info(
  "Request failed: user=" + userName +
  " authorization=" + request.headers.authorization +
  " path=" + request.url
);
~~~

Mẫu này có thể ghi credential, query string nhạy cảm và input chứa newline. Nó cũng làm message phụ thuộc vào format text và dễ tạo log injection.

### 9.2. Mẫu tốt hơn: event có cấu trúc và field allowlist

~~~javascript
logger.warn({
  event: "request.validation.failed",
  requestId: context.requestId,
  route: "POST /api/profile",
  method: "POST",
  statusCode: 400,
  actorRef: context.actorLogRef,
  reasonCode: "invalid_display_name",
  inputLength: boundedLength
});
~~~

Ví dụ này không ghi raw display name hoặc toàn bộ request. actorLogRef là reference được tạo theo policy; reasonCode là enum do server quyết định. Logger dùng JSON serializer thay vì nối chuỗi.

### 9.3. Redact header theo allowlist

~~~javascript
const safeHeaders = {
  "content-type": getBoundedHeader(request, "content-type"),
  "x-request-id": validateRequestId(request.headers["x-request-id"])
};

logger.info({
  event: "request.received",
  requestId: context.requestId,
  headers: safeHeaders
});
~~~

Không copy toàn bộ headers object rồi cố xóa một vài key nhạy cảm. Allowlist giúp header mới không tự động xuất hiện trong log khi hệ thống được nâng cấp.

### 9.4. Redact exception

~~~javascript
try {
  await processRequest();
} catch (error) {
  logger.error({
    event: "request.processing.failed",
    requestId: context.requestId,
    errorCode: mapToStableErrorCode(error),
    errorType: allowlistedErrorType(error),
    route: context.routeTemplate
  });

  throw mapToPublicError(error);
}
~~~

Nếu cần stack trace, gửi nó tới diagnostic sink riêng có quyền truy cập hạn chế và policy redaction. Không serialize nguyên object error vào mọi log level.

### 9.5. Xử lý text field có control character

Với một field text cần giữ để điều tra, tạo một representation riêng cho log:

~~~javascript
function toSafeLogText(value, maxLength) {
  const text = String(value);
  const bounded = truncateByCodePoint(text, maxLength);

  return bounded.replace(
    /[\u0000-\u001F\u007F]/g,
    (character) => visibleEscape(character)
  );
}
~~~

Đây là ví dụ khái niệm. Hàm visibleEscape phải có quy tắc xác định cho từng control character và sink. Với structured JSON logger, ưu tiên serializer chuẩn để escape cú pháp JSON; helper này chỉ dành cho field text có policy cần hiển thị control character dưới dạng nhìn thấy được. Không dùng nó thay redaction hoặc field allowlist.

## 10. Quy trình logging an toàn

Một pipeline có thể áp dụng:

1. **Xác định mục đích event:** authentication, authorization, validation, process execution hay vận hành.
2. **Chọn schema:** event name và field allowlist do ứng dụng định nghĩa.
3. **Phân loại nguồn:** user input, secret, PII, internal identifier, diagnostic hoặc trusted metadata.
4. **Loại dữ liệu không cần:** không đưa raw body, cookie, token hoặc toàn object vào event.
5. **Redact hoặc pseudonymize:** áp dụng policy cho từng field trước khi serialize.
6. **Validate và giới hạn:** kiểm tra kiểu, độ dài, số phần tử, cardinality và control character.
7. **Tạo structured event:** không nối chuỗi input vào message hoặc key.
8. **Serialize:** dùng JSON/syslog/event API phù hợp.
9. **Gửi tới collector:** dùng transport có xác thực và mã hóa theo hạ tầng.
10. **Hiển thị và export:** encode theo HTML, terminal, CSV hoặc sink đích.
11. **Retention và access:** giới hạn ai đọc, thời gian lưu và quy trình xóa.
12. **Kiểm thử và giám sát:** phát hiện secret leakage, injection và thay đổi schema.

### 10.1. Ranh giới redaction

Redaction nên diễn ra càng gần nguồn càng tốt, trước khi event đi vào logger hoặc queue. Nếu chỉ redact ở dashboard, raw secret vẫn tồn tại trong log storage và có thể bị truy cập qua API hoặc export khác.

Cần kiểm tra các đường logging tự động của framework, proxy, WAF, APM agent, tracing SDK và exception middleware. Một ứng dụng có thể không tự log cookie nhưng reverse proxy hoặc debug middleware lại ghi toàn bộ header.

### 10.2. Không để log failure làm hỏng request

Logger có thể lỗi do disk đầy, collector unavailable hoặc event quá lớn. Xác định chính sách khi logging failure: không làm lộ dữ liệu khi retry, không fallback sang raw console output, không retry vô hạn và không để request nhạy cảm bị ghi ra kênh khác không kiểm soát.

Với security audit bắt buộc, có thể cần durable queue hoặc audit service riêng. Không đánh đồng diagnostic log best-effort với audit record bắt buộc.

## 11. Retention, quyền truy cập và bảo vệ log pipeline

### 11.1. Access control

Áp dụng role-based access hoặc policy theo mục đích:

- Nhân viên hỗ trợ chỉ xem field cần cho hỗ trợ.
- SRE xem metric và diagnostic không chứa secret.
- Security team truy cập sự kiện an ninh theo quy trình.
- Export và bulk search cần quyền riêng.
- Service account chỉ đọc index cần thiết.

Không dùng một tài khoản chia sẻ cho mọi người. Ghi audit cho thao tác truy vấn/export log nhạy cảm.

### 11.2. Retention và deletion

Chọn thời gian retention theo mục đích, yêu cầu pháp lý và khả năng điều tra. Không giữ mọi log vô thời hạn. Phân biệt diagnostic, security event và audit record vì nhu cầu lưu có thể khác nhau.

Khi cần xóa hoặc hạn chế dữ liệu, xem xét primary index, replica, backup, archive và bản export. Không hứa xóa ngay nếu hệ thống backup có lifecycle riêng; policy cần nói rõ.

### 11.3. Integrity và transport

Dùng transport xác thực, mã hóa khi truyền và phân quyền collector. Với audit event quan trọng, cân nhắc cơ chế bảo vệ integrity, sequence hoặc immutable storage theo threat model.

Không để ứng dụng client tự gửi log event có thể giả mạo actor hoặc severity mà không có xác thực. Collector cần xác định nguồn, service identity và metadata do platform cấp.

## 12. Kiểm thử và tiêu chí chấp nhận

### 12.1. Ma trận dữ liệu

| Dữ liệu đầu vào | Kiểm tra mong đợi |
|---|---|
| Authorization header | Không xuất hiện trong log |
| Cookie/session token | Không xuất hiện; chỉ dùng reference không thể tái sử dụng nếu cần |
| Password/reset token | Bị loại bỏ hoàn toàn |
| Email/phone | Bỏ hoặc pseudonymize/mask theo policy |
| Query chứa token | Route template được ghi; secret parameter bị bỏ |
| Body có nested secret | Schema allowlist không ghi field nhạy cảm |
| Exception chứa URL/path | Message redacted; raw diagnostic chỉ ở sink restricted |
| stdout/stderr có credential | Redaction và size limit trước log |
| User text có CR/LF | Không tạo log event giả |
| ANSI/terminal escape | Không điều khiển terminal viewer |
| Unicode separator/control | Được xử lý theo field policy |
| Object lồng sâu/array lớn | Bị giới hạn độ sâu và số phần tử |

### 12.2. Kiểm thử format và sink

- Parse lại JSON log để xác nhận event hợp lệ.
- Gửi text có newline và delimiter, xác nhận chỉ tạo một event.
- Kiểm tra dashboard hiển thị log như text, không render HTML.
- Kiểm tra terminal không thực thi ANSI escape từ input.
- Kiểm tra CSV export không tạo formula ngoài ý muốn.
- Kiểm tra collector không tách hoặc gộp event sai.
- Kiểm tra truncation giữ encoding hợp lệ và có cờ báo.
- Kiểm tra field không nằm schema bị từ chối hoặc loại bỏ.
- Kiểm tra log pipeline không tự thêm raw header/body.

### 12.3. Kiểm thử secret leakage

Tạo fixture chứa giá trị giả lập cho password, token, cookie, API key, email và thông tin thanh toán. Chạy qua mọi đường lỗi:

- Authentication failure.
- Authorization denial.
- Validation error.
- Exception từ database hoặc HTTP client.
- Upload/parser failure.
- Process timeout và stderr.
- Retry, circuit breaker và fallback.
- Proxy, APM và tracing middleware.

Sau đó tìm các fixture marker trong log collector và export. Không dùng secret thật trong test. Mỗi lỗi rò rỉ phải có regression test tại đúng logger hoặc middleware tạo event.

### 12.4. Tiêu chí chấp nhận

Có thể phát hành khi:

- Event schema và field allowlist được định nghĩa.
- Không log raw credential, token, cookie, password hoặc private key.
- Dữ liệu cá nhân chỉ được ghi khi có mục đích và policy rõ.
- Redaction/pseudonymization diễn ra trước khi event rời ứng dụng.
- Structured logger dùng serializer chuẩn.
- Control character và newline không thể tạo giả event.
- Field có giới hạn độ dài, kích thước và cardinality.
- Exception, request body và process output có policy riêng.
- Dashboard, terminal và CSV export encode theo sink.
- Access control, retention, transport và audit của log platform được cấu hình.
- Có test qua mọi đường lỗi và logging middleware.

## 13. Sai lầm thường gặp

- **Log toàn bộ request:** có thể lưu password, token, cookie và PII.
- **Log toàn bộ object:** field nhạy cảm mới có thể tự động xuất hiện khi schema thay đổi.
- **Chỉ mask ở dashboard:** raw secret vẫn nằm trong storage và export.
- **Nghĩ JSON serializer tự redact:** serializer chỉ biểu diễn dữ liệu, không phân loại bí mật.
- **Nối input vào log line:** newline và delimiter có thể giả mạo event.
- **Chỉ xóa CR/LF:** tab, escape và Unicode control vẫn có thể gây nhầm lẫn.
- **Dùng regex chung để tìm secret:** nested field hoặc tên khác có thể bị bỏ sót.
- **Hash identifier không khóa:** giá trị có entropy thấp có thể bị dò từ điển.
- **Ghi raw exception:** message có thể chứa query, path, token hoặc input.
- **Ghi stdout/stderr vô hạn:** có thể lộ dữ liệu và làm cạn log pipeline.
- **Encode một lần cho mọi sink:** JSON, HTML, terminal và CSV có quy tắc khác nhau.
- **HTML-encode trước khi lưu log:** có thể tạo double-encoding khi hiển thị hoặc export nơi khác.
- **Cắt chuỗi tùy tiện:** có thể phá UTF-8 hoặc cấu trúc event.
- **Dùng identifier làm metric label:** tạo cardinality cao và tăng chi phí.
- **Coi diagnostic log là audit:** không bảo đảm schema, integrity hoặc retention phù hợp.
- **Bỏ qua proxy/APM:** middleware bên ngoài có thể ghi raw header hoặc body.
- **Không kiểm soát retention và export:** log có thể lưu lâu và lan sang nhiều hệ thống.

## 14. Checklist review

Trước khi phát hành hoặc thay đổi logging, hãy xác nhận:

- [ ] Mục đích của từng event và schema field được xác định.
- [ ] Chỉ ghi field cần thiết theo allowlist; không serialize toàn bộ request hoặc object.
- [ ] Password, token, cookie, API key, private key và credential bị loại bỏ.
- [ ] PII được bỏ, mask hoặc pseudonymize theo policy đã duyệt.
- [ ] Redaction diễn ra trước logger/queue/collector, không chỉ ở dashboard.
- [ ] Pseudonymous ID dùng HMAC/key riêng khi cần correlation; không dùng hash không khóa cho identifier ít entropy.
- [ ] CR, LF, tab, control character và Unicode separator được xử lý theo format.
- [ ] Structured logging dùng serializer chuẩn, không tự ghép JSON.
- [ ] Text log có quoting/escaping và framing được đặc tả.
- [ ] Field length, event size, nesting depth và cardinality có giới hạn.
- [ ] Header, query, cookie, body, exception và process output có policy riêng.
- [ ] stdout/stderr và lỗi từ dịch vụ ngoài được redaction, giới hạn và encode.
- [ ] Dashboard render log như text; terminal và CSV có policy riêng.
- [ ] Log transport được xác thực và mã hóa; collector có access control.
- [ ] Retention, backup, replica, export và deletion có lifecycle rõ.
- [ ] Security/audit event được phân biệt với diagnostic log.
- [ ] Có test log injection, secret leakage, malformed Unicode và mọi đường lỗi.
- [ ] Proxy, WAF, APM, tracing và framework middleware không ghi dữ liệu thô ngoài policy.

Sanitize dữ liệu trước khi ghi log bắt đầu bằng quyết định không ghi những gì không cần thiết. Sau đó, redaction hoặc pseudonymization bảo vệ dữ liệu nhạy cảm; validation và giới hạn kiểm soát cấu trúc; serializer cùng encoding bảo vệ từng log format và sink. Hãy dùng event có schema và field allowlist, tránh nối input vào log line, kiểm soát cả exception lẫn middleware tự động, rồi kiểm thử từ ứng dụng tới collector và dashboard. Như vậy log vẫn hữu ích cho vận hành và điều tra mà không trở thành nơi lưu secret hoặc kênh giả mạo sự kiện.
