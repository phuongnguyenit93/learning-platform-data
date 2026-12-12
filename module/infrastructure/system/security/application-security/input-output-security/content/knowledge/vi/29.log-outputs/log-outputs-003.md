# Không ghi password, token, secret hoặc dữ liệu nhạy cảm

Log giúp vận hành hệ thống, điều tra sự cố và hiểu hành vi ứng dụng. Nhưng log thường được sao chép qua nhiều nơi: file trên máy chủ, agent thu thập, message queue, hệ thống tìm kiếm, dashboard, cảnh báo, bản export và bản sao lưu. Người có quyền xem log có thể khác với người có quyền truy cập dữ liệu nghiệp vụ. Vì vậy, ghi dữ liệu nhạy cảm vào log có thể tạo thêm một đường rò rỉ mà ứng dụng không dự định.

Nguyên tắc quan trọng là **không ghi password, token, secret hoặc dữ liệu nhạy cảm vào log**. Không ghi nguyên request/response, object người dùng, cookie, header xác thực, tham số SQL hoặc exception có thể chứa credential. Chỉ ghi những trường tối thiểu cần cho mục đích vận hành, theo schema và allowlist rõ ràng. Nếu cần liên kết sự kiện, dùng request ID hoặc correlation ID ngẫu nhiên; không dùng chính secret làm mã tương quan.

Redaction ở collector có thể là lớp phòng thủ bổ sung, nhưng không thay thế việc ngăn dữ liệu nhạy cảm đi vào log ngay từ nguồn. Khi secret đã được ghi, nó có thể tồn tại trong nhiều bản sao, index, export và backup; việc xóa một dòng khỏi dashboard không bảo đảm mọi bản sao đã biến mất.

## Kết quả học tập

Sau bài này, bạn có thể:

- Nhận diện password, token, secret, dữ liệu cá nhân và dữ liệu nghiệp vụ nhạy cảm không được ghi log.
- Áp dụng data minimization và allowlist field cho log có cấu trúc.
- Thiết kế redaction tại nguồn cho request, response, exception, SQL và telemetry.
- Phân biệt masking, hashing, tokenization và pseudonymization; hiểu giới hạn của từng cách.
- Ngăn log injection từ CR/LF, delimiter và dữ liệu không tin cậy.
- Thiết lập quyền truy cập, retention, encryption và audit cho hệ thống log.
- Xử lý sự cố khi credential hoặc dữ liệu nhạy cảm đã lọt vào log.
- Kiểm thử để xác nhận log không chứa secret kể cả trong nhánh lỗi và debug.

## 1. Vì sao log là một nơi rò rỉ dữ liệu

Một request có thể đi qua nhiều thành phần:

~~~text
Browser / Client
      |
      v
API Gateway / Reverse Proxy
      |
      v
Application
   |       \
   |        \--> Error tracker / APM
   v
Logging agent
      |
      v
Queue / Collector
      |
      v
Log index / Search / Dashboard
      |
      +--> Export / Alert / Archive / Backup
~~~

Mỗi thành phần có thể tạo thêm log hoặc sao chép payload. Một trường bị ghi trong ứng dụng có thể tiếp tục xuất hiện trong:

- Access log của proxy và web server.
- Application log và audit log.
- Trace span, metric label hoặc breadcrumb của APM.
- Error tracker và crash report.
- Queue retry, dead-letter queue và event archive.
- Dashboard, alert notification, email và chat integration.
- File export, data lake, backup và snapshot.
- Log debug cục bộ hoặc terminal của developer.

Một secret bị ghi một lần có thể lan sang nhiều hệ thống với thời gian lưu khác nhau. Không nên giả định log chỉ tồn tại trên máy chủ ứng dụng hoặc chỉ người vận hành trực tiếp mới xem được.

### Log cần trả lời câu hỏi vận hành, không cần lưu toàn bộ dữ liệu

Để chẩn đoán request lỗi, thường chỉ cần:

- Thời điểm và request/correlation ID.
- Route template hoặc operation name.
- HTTP method và status code.
- Thời gian xử lý và mã lỗi đã phân loại.
- Actor ID nội bộ hoặc định danh giả danh theo policy.
- Tenant ID nội bộ nếu cần và được phép.
- Kết quả xác thực/authorization ở mức sự kiện, không kèm credential.
- Phiên bản ứng dụng, vùng triển khai và trace ID.

Thông thường không cần password, Authorization header, Cookie, request body đầy đủ, response body đầy đủ, token reset mật khẩu hoặc câu SQL kèm toàn bộ parameter.

## 2. Những dữ liệu không được ghi log

Phân loại dữ liệu trước khi thiết kế schema log. Chính sách có thể nghiêm ngặt hơn tùy ngành và tổ chức; các nhóm dưới đây cần được mặc định coi là không ghi.

| Nhóm | Ví dụ | Cách xử lý |
|---|---|---|
| Password và bí mật xác thực | Password, password reset secret, OTP, recovery code, PIN | Không log; không mask một phần |
| Session và bearer credential | Session ID, access token, refresh token, API key, Authorization header | Không log; revoke/rotate nếu bị lộ |
| Secret hệ thống | Private key, signing key, client secret, database password, connection string có credential | Không log; quản lý qua secret manager |
| Cookie | Cookie phiên, CSRF token, cookie chứa trạng thái nhạy cảm | Không log raw Cookie hoặc Set-Cookie |
| Dữ liệu thanh toán | CVV/CVC, dữ liệu thẻ đầy đủ, payment credential | Không log; áp dụng yêu cầu bảo vệ dữ liệu thanh toán |
| Dữ liệu cá nhân | Số định danh, địa chỉ, điện thoại, email cá nhân, ngày sinh | Chỉ ghi khi có mục đích hợp lệ và tối thiểu hóa |
| Dữ liệu nhạy cảm theo ngữ cảnh | Hồ sơ sức khỏe, sinh trắc học, vị trí chính xác, thông tin trẻ em | Tránh ghi; cần policy và quyền riêng biệt nếu thật sự cần |
| Nội dung riêng tư/nghiệp vụ | Nội dung tin nhắn, tài liệu, file upload, câu trả lời bí mật | Không log toàn bộ nội dung |
| Dữ liệu khôi phục/tài khoản | Link reset, invite token, magic link, signed URL | Không log URL hoặc giá trị bí mật |

Không phải mọi email, user ID hay IP đều có cùng mức nhạy cảm trong mọi bối cảnh. Tuy nhiên, chúng có thể là dữ liệu cá nhân hoặc dữ liệu có thể liên kết tới một người. Chỉ ghi khi có mục đích cụ thể, giới hạn người truy cập và retention tương ứng.

### Không có ngoại lệ “chỉ log ở debug”

Debug log thường được bật trong lúc sự cố, khi nhiều người cần chẩn đoán nhanh và log có thể được gửi tới hệ thống bên ngoài. Không ghi secret chỉ vì môi trường development, staging hoặc debug. Dữ liệu thử nghiệm cũng nên là dữ liệu giả.

Nếu cần tái hiện lỗi liên quan tới credential, dùng test credential có phạm vi và thời hạn rất ngắn, được tạo riêng trong môi trường cô lập; không ghi giá trị đó vào log. Tốt hơn là ghi trạng thái như credential_missing, credential_expired hoặc auth_failed.

## 3. Data minimization: ghi ít nhất có thể

Trước khi thêm một field vào log, trả lời:

1. Sự kiện nào cần quan sát?
2. Field này giúp chẩn đoán hoặc phát hiện điều gì?
3. Có thể dùng mã sự kiện, trạng thái hoặc số đếm thay cho giá trị gốc không?
4. Ai cần đọc field này và trong bao lâu?
5. Field có thể kết hợp với field khác để nhận diện một cá nhân không?
6. Nếu log bị export hoặc truy cập sai quyền, tác động là gì?

Nếu không có câu trả lời rõ, không thêm field. Đừng log toàn bộ object rồi trông chờ một bộ lọc xóa các trường nhạy cảm. Schema log nên chỉ định trước các field được phép.

### Allowlist tốt hơn denylist

Một denylist thường bắt đầu bằng việc loại bỏ password, token hoặc secret theo tên field. Nhưng dữ liệu nhạy cảm có thể xuất hiện dưới tên khác, trong object lồng, message lỗi, URL, header tùy chỉnh hoặc chuỗi đã serialize.

Allowlist xác định chính xác những field được phép ghi:

~~~javascript
function buildRequestLog(request, response, durationMs) {
  return {
    event: "http.request.completed",
    requestId: request.serverRequestId,
    route: request.routeTemplate,
    method: request.method,
    statusCode: response.statusCode,
    durationMs: Math.round(durationMs),
    actorRef: request.auditActorRef || null
  };
}

logger.info(buildRequestLog(request, response, durationMs));
~~~

Ví dụ không đọc toàn bộ request object, headers hoặc body. Route template nên là route do framework định nghĩa, không phải raw URL có thể chứa query token. actorRef là mã nội bộ được tạo theo policy; nếu không cần định danh người dùng, bỏ field này.

Không làm kiểu sau:

~~~javascript
// Không an toàn: request có thể chứa credential và nội dung riêng tư
logger.info({ request });
~~~

Ngay cả logger có serializer mặc định cũng không thể biết mọi trường nào nhạy cảm trong domain của ứng dụng.

## 4. Redaction tại nguồn

Redaction là thay thế hoặc loại bỏ giá trị nhạy cảm trước khi log. Nên thực hiện tại nơi tạo log, trước khi dữ liệu được gửi tới stdout, file, agent hoặc collector.

Ví dụ, nếu cần log metadata của request, chỉ lấy các header được phép:

~~~javascript
function safeRequestMetadata(request) {
  return {
    requestId: request.serverRequestId,
    method: request.method,
    route: request.routeTemplate,
    contentType: request.headers["content-type"] || null
  };
}
~~~

Không copy toàn bộ headers rồi cố xóa một vài tên đã biết. Header tùy chỉnh có thể mang token hoặc thông tin riêng tư. Đặc biệt không log:

- Authorization và Proxy-Authorization.
- Cookie và Set-Cookie.
- X-Api-Key hoặc header chứa credential nội bộ.
- Header chứa token reset, invite hoặc signed URL.
- URL query string khi query có thể chứa secret.
- Referer đầy đủ nếu có thể chứa thông tin nhạy cảm.

### Redaction theo schema, không chỉ regex

Regex tìm chuỗi giống token có thể hữu ích như detector bổ sung, nhưng không bảo đảm tìm thấy mọi secret và có thể xóa nhầm dữ liệu bình thường. Nguồn dữ liệu phải biết field nào là secret và loại bỏ nó có chủ đích.

Ví dụ log sự kiện đăng nhập:

~~~javascript
logger.warn({
  event: "auth.login.failed",
  requestId: request.serverRequestId,
  accountRef: safeAccountReference,
  reasonCode: "invalid_credentials",
  sourceNetwork: approvedNetworkCategory
});
~~~

Không ghi password đã nhập, password hash, OTP, session ID, token hoặc toàn bộ body. reasonCode nên là enum do server định nghĩa, không phải error string tùy ý từ provider.

### Masking không phù hợp với secret

Che một phần như chỉ hiển thị vài ký tự cuối có thể phù hợp với một số mã tham chiếu hoặc số tài khoản khi có mục đích hỗ trợ đã được phê duyệt. Nhưng với password, session ID, access token, API key và private key, không log cả giá trị đã mask một phần. Một phần token có thể hỗ trợ dò tìm, liên kết hoặc làm lộ cấu trúc; quan trọng hơn, việc mask thường khiến đội ngũ hiểu nhầm rằng giá trị đó an toàn để lưu.

Đối với credential, lựa chọn mặc định là bỏ hoàn toàn khỏi log.

## 5. Hash, HMAC và pseudonymization

Đôi khi cần liên kết nhiều sự kiện của cùng một đối tượng mà không ghi giá trị gốc. Có thể dùng mã tham chiếu ngẫu nhiên hoặc pseudonymous identifier được tạo theo policy.

### Không dùng hash thường cho secret có entropy thấp

Hash không phải redaction tự động. Nếu log chứa SHA-256 của một password, PIN hoặc giá trị có thể đoán, người có log có thể thử các candidate và so sánh hash. Hash thường cũng tạo một định danh ổn định, cho phép liên kết hành vi qua thời gian.

Với mục đích đối chiếu nội bộ, có thể cân nhắc HMAC bằng khóa riêng được quản lý trong secret manager:

~~~text
pseudonymousRef = HMAC-SHA-256(loggingKey, canonicalInternalId)
~~~

Không dùng chính token/password làm đầu vào để tạo mã tương quan. Nếu cần đối chiếu một tài khoản, dùng internal ID phù hợp hoặc HMAC trên định danh nội bộ đã canonicalize. Khóa HMAC phải được bảo vệ, giới hạn quyền truy cập và có kế hoạch rotation.

Pseudonymization vẫn là dữ liệu có thể liên kết và không đồng nghĩa anonymization. Cần kiểm soát truy cập, mục đích sử dụng và retention như dữ liệu nhạy cảm tương ứng.

### Không tự tạo fingerprint cho mọi secret

Nếu cần phát hiện một credential cụ thể đã bị lộ, ưu tiên hệ thống quản lý secret/token có ID hoặc metadata không nhạy cảm. Không tự log hash của mọi bearer token. Một fingerprint ổn định có thể cho phép liên kết các phiên hoặc người dùng; chỉ triển khai khi có threat model và phê duyệt rõ.

## 6. Không log request body và response body theo mặc định

Request/response body thường chứa nhiều dữ liệu hơn cần thiết: password, token, địa chỉ, nội dung người dùng, file metadata hoặc dữ liệu nghiệp vụ. Logging middleware ghi toàn bộ body có thể vô tình áp dụng cho mọi route, kể cả route xác thực, thanh toán, upload và export.

Cách tiếp cận an toàn:

- Mặc định không log body.
- Nếu một endpoint cần telemetry về nội dung, định nghĩa schema log riêng với field allowlist.
- Ghi kích thước, content type, số phần tử hoặc trạng thái thay cho body.
- Loại trừ route authentication, reset password, payment, upload và endpoint xử lý bí mật khỏi body capture.
- Giới hạn độ dài field được log.
- Không để cấu hình debug tự động bật body capture trên production.
- Kiểm tra middleware, APM agent và error tracker có tự thu request body hay không.

Ví dụ chỉ ghi kích thước và kết quả:

~~~javascript
logger.info({
  event: "document.upload.completed",
  requestId: request.serverRequestId,
  uploadRef: generatedUploadRef,
  byteCount: validatedByteCount,
  mediaType: validatedMediaType,
  result: "accepted"
});
~~~

Không ghi file content, raw filename nếu có thể chứa dữ liệu cá nhân, multipart body hoặc URL có signed query.

## 7. Exception, stack trace và error tracker

Exception có thể chứa input nguyên bản, SQL text, URL, headers hoặc thông tin kết nối. Việc log cả object lỗi có thể làm lộ dữ liệu:

~~~javascript
// Có nguy cơ ghi message, cause, request context hoặc query parameters
logger.error({ err: error }, "Request failed");
~~~

Không phải mọi logger hoặc error SDK đều serialize lỗi giống nhau. Kiểm tra serializer, plugin, breadcrumb, local variable capture và request context của hệ thống đang dùng.

Một mẫu an toàn hơn là log mã lỗi và thông tin đã chọn:

~~~javascript
logger.error({
  event: "payment.authorization.failed",
  requestId: request.serverRequestId,
  errorCode: "provider_timeout",
  errorClass: safeErrorClass(error),
  retryable: true
});
~~~

Nếu cần stack trace để điều tra, lưu trong hệ thống có quyền truy cập hạn chế, retention ngắn và quy trình redaction được kiểm thử. Không gửi exception nguyên bản tới dashboard rộng quyền hoặc notification có nhiều người nhận.

### Error message từ dependency cũng không đáng tin

Provider, database driver hoặc HTTP client có thể đưa request URL, query, response body hoặc credential vào error message. Không giả định lỗi từ thư viện đã được làm sạch. Chọn code, class và metadata an toàn; tránh log raw message nếu chưa kiểm tra.

## 8. SQL query và parameter logging

Parameterized query bảo vệ cấu trúc SQL, nhưng parameter values có thể chứa password, email, token hoặc dữ liệu riêng tư. Một số ORM, driver và APM có chế độ log query kèm bind values.

Không bật bind parameter logging rộng trên production. Nếu cần quan sát query:

- Ghi operation name hoặc query fingerprint do ứng dụng tạo.
- Ghi thời gian, số hàng, database target logic và outcome.
- Redact hoặc bỏ bind values.
- Tránh log raw SQL nếu query chứa literal hoặc tên schema nhạy cảm.
- Giới hạn quyền truy cập database trace.
- Dùng sampling có kiểm soát; sampling không phải lý do để cho phép secret vào log.

Ví dụ:

~~~javascript
logger.info({
  event: "database.query.completed",
  operation: "documents.search",
  queryId: "documents-search-v3",
  durationMs: elapsedMs,
  rowCount: result.rowCount
});
~~~

queryId là nhãn logic cố định. Không đưa query string hoặc parameter object vào field này.

## 9. URL, query string và header có thể chứa secret

Token thường bị đặt nhầm vào URL query hoặc path: reset link, invite link, magic login link, signed download URL hoặc callback state. URL có thể xuất hiện trong access log, proxy log, browser history, analytics, Referer và error tracker.

Nếu hệ thống phải dùng URL có signed parameter, cấu hình logging để chỉ ghi route template hoặc path đã loại bỏ query; cân nhắc tránh ghi cả path nếu token nằm trong path segment.

Ví dụ:

~~~javascript
logger.info({
  event: "http.request.completed",
  requestId: request.serverRequestId,
  route: request.routeTemplate,
  method: request.method,
  statusCode: response.statusCode
});
~~~

Không log request.originalUrl, full URL, query string hoặc Referer đầy đủ nếu chúng có thể mang token.

Tương tự, không log raw header map. Hãy chọn header không nhạy cảm như Content-Type khi thật sự cần. Header names tùy chỉnh có thể chứa credential và không nên được ghi mặc định.

## 10. Log injection: dữ liệu không tin cậy có thể giả mạo log event

Ngay cả khi không chứa secret, input được ghi vào log có thể chứa CR, LF, tab, delimiter hoặc ký tự điều khiển. Nếu log format là text dòng, dữ liệu có thể tạo dòng giả, làm hỏng parsing hoặc khiến dashboard hiển thị sai.

Ví dụ:

~~~text
username = "guest
level=ERROR event=admin_login"
~~~

Nếu nối trực tiếp vào log message, người xem có thể nhầm dòng do user tạo thành sự kiện thật.

Biện pháp:

- Dùng structured logging với serializer chuẩn, không tự nối chuỗi.
- Giới hạn độ dài các field do người dùng cung cấp.
- Loại bỏ hoặc encode control character theo schema field.
- Đánh dấu rõ field là untrusted data.
- Không dùng input làm log level, event name hoặc tên field.
- Không để input quyết định format string.
- Kiểm thử CR/LF, delimiter, Unicode control và dữ liệu rất dài.

Structured JSON serializer thường escape control character theo JSON, nhưng downstream parser, line splitter hoặc viewer vẫn cần được kiểm tra. Không dùng log encoding như lý do để ghi password/token; dữ liệu bí mật phải được loại bỏ trước.

## 11. Structured logging và schema ổn định

Structured logging ghi event dưới dạng field có kiểu, giúp lọc và truy vấn mà không cần parse câu văn tự do. Tuy nhiên, structured logging không tự làm dữ liệu an toàn; nếu object có token, serializer vẫn có thể ghi token.

Một schema log nên định nghĩa:

- Event name là enum hoặc chuỗi cố định.
- Timestamp do hệ thống tạo.
- Request ID/trace ID có định dạng và nguồn tin cậy.
- Actor reference theo policy.
- Route template hoặc operation name.
- Status/result code.
- Duration, count và size đã giới hạn miền.
- Error code/class đã phân loại.
- Không có raw credential, request body hoặc response body.

Ví dụ:

~~~json
{
  "event": "auth.session.created",
  "timestamp": "2026-12-12T10:15:00Z",
  "requestId": "req_7f2a",
  "actorRef": "usr_ref_31",
  "authMethod": "password",
  "result": "success"
}
~~~

Ví dụ dùng các mã tham chiếu giả. Không ghi session ID, password, token hoặc secret. Nếu actorRef có thể liên kết tới cá nhân, vẫn áp dụng quyền và retention tương ứng.

### Không cho người dùng điều khiển event name

Không dùng input làm event name, log level, logger category hoặc tên field. Một event name cố định như auth.login.failed dễ lọc và không cho dữ liệu người dùng giả mạo event khác.

## 12. Audit log khác application log

Audit log ghi lại hành động có ý nghĩa về bảo mật hoặc nghiệp vụ: đăng nhập, thay đổi quyền, tải dữ liệu, tạo API key, thay đổi cấu hình hoặc phê duyệt giao dịch. Audit log có thể cần độ toàn vẹn và retention khác application log.

Audit event vẫn không nên chứa secret. Ghi:

- Actor reference và tenant scope theo policy.
- Action code cố định.
- Resource reference phù hợp.
- Timestamp do server tạo.
- Outcome và reason code.
- Request/correlation ID.
- Context tối thiểu để tái dựng quyết định.

Không ghi password, token, nội dung tài liệu hoặc toàn bộ request để chứng minh một hành động. Nếu cần lưu bằng chứng nghiệp vụ, dùng hệ thống record/evidence có quyền, mã hóa và retention riêng; không biến log thành kho dữ liệu thứ hai.

## 13. Quyền truy cập, bảo vệ và retention của log

Giảm dữ liệu ghi vào log là kiểm soát đầu tiên. Log vẫn cần được bảo vệ như tài sản có thể chứa dữ liệu vận hành và định danh.

### Access control

- Áp dụng role-based access theo nhiệm vụ.
- Tách quyền đọc, tìm kiếm, export, xóa và quản trị pipeline.
- Hạn chế quyền truy cập production log.
- Audit việc truy vấn và export log nhạy cảm.
- Không dùng chung tài khoản dashboard.
- Kiểm soát tích hợp alert, chat và email vì chúng có thể sao chép log ra ngoài.

### Encryption và integrity

- Mã hóa log khi truyền và khi lưu.
- Quản lý khóa tách khỏi hệ thống log.
- Giới hạn quyền thay đổi pipeline và retention policy.
- Dùng immutable/WORM storage cho audit log khi yêu cầu tính toàn vẹn.
- Bảo vệ agent và credential ghi log; không để application tự ý ghi vào index tùy chọn.
- Đồng bộ thời gian để đối chiếu sự kiện, nhưng không dùng timestamp client làm nguồn duy nhất.

### Retention và deletion

Đặt retention theo mục đích, rủi ro và yêu cầu pháp lý/hợp đồng. Không giữ log vô thời hạn vì có thể hữu ích trong tương lai. Kiểm tra retention cho cả index nóng, archive, export, snapshot, backup và dead-letter queue.

Khi cần xóa dữ liệu đã ghi nhầm, xác định mọi bản sao và quy trình xóa/expire tương ứng. Xóa khỏi dashboard có thể chỉ xóa index hiển thị mà không xóa backup hoặc bản export. Cần ghi nhận phạm vi, thời gian và kết quả xử lý.

## 14. Redaction ở collector chỉ là lớp bổ sung

Một pipeline có thể có processor xóa field như password hoặc Authorization trước khi lưu. Đây là defense in depth hữu ích, nhưng có giới hạn:

- Secret đã đi qua application stdout, agent và queue trước khi processor chạy.
- Một field có thể mang secret dưới tên không dự kiến.
- Regex có thể bỏ sót encoding hoặc định dạng mới.
- Collector có thể lỗi hoặc có nhánh bypass.
- Dead-letter queue hoặc debug log có thể giữ bản gốc.
- Một số sink như APM breadcrumb hoặc alert được gửi trước processor.

Vì vậy, hãy ngăn secret tại nguồn, sau đó áp dụng redaction ở collector, index, dashboard và export như lớp kiểm soát bổ sung. Kiểm thử từng đường đi, không chỉ processor chính.

## 15. Xử lý khi secret đã lọt vào log

Coi credential đã ghi vào log là có khả năng bị lộ theo phạm vi người và hệ thống có thể truy cập log. Không chờ chứng minh có người đã đọc mới bắt đầu xử lý.

Quy trình cơ bản:

1. **Xác định loại dữ liệu:** password, session ID, access token, API key, private key, PII hay dữ liệu thanh toán.
2. **Khoanh vùng:** tìm event, service, thời gian, index, queue, archive, export và các tích hợp nhận log.
3. **Ngăn phát sinh thêm:** tắt hoặc sửa field logging, middleware, debug flag hoặc telemetry capture gây rò.
4. **Thu hồi credential:** revoke session/token/API key; rotate secret phía server theo phạm vi ảnh hưởng.
5. **Giới hạn truy cập:** hạn chế quyền đọc/export log liên quan trong lúc điều tra.
6. **Xử lý bản sao:** thực hiện quy trình purge/retention cho index, queue, archive và backup; ghi nhận những nơi không thể xóa ngay.
7. **Đánh giá truy cập:** xem audit trail của log platform để xác định ai đã tìm kiếm/export, nếu dữ liệu audit đủ.
8. **Đánh giá tác động dữ liệu:** xác định dữ liệu cá nhân/nghiệp vụ và nghĩa vụ thông báo theo quy trình tổ chức.
9. **Thêm regression test:** xác minh field bị loại khỏi mọi log path, kể cả exception và debug.
10. **Ghi lại kết quả:** lưu incident reference và action code, không sao chép lại secret vào báo cáo sự cố.

Không paste secret bị lộ vào ticket, chat hoặc báo cáo để minh họa. Dùng loại credential, fingerprint an toàn đã được phê duyệt hoặc reference của secret manager.

## 16. Kiểm thử để chứng minh log không chứa secret

Kiểm thử cần quan sát log ở nhiều tầng, không chỉ kiểm tra logger mock được gọi với object mong muốn.

### Test case

- Password sai và password đúng trong luồng đăng nhập.
- OTP, recovery code, reset token và magic link.
- Authorization header, Cookie, Set-Cookie, API key và refresh token.
- Request body của form, JSON, multipart upload và payment endpoint.
- URL có query hoặc path token.
- Exception từ database, HTTP client và provider.
- SQL query logging, bind parameter tracing và ORM debug mode.
- APM auto-capture, breadcrumbs, crash report và alert payload.
- CR/LF, tab, Unicode control, delimiter và chuỗi dài.
- Object lồng nhau có field nhạy cảm hoặc tên field lạ.
- Debug flag bật/tắt và retry/dead-letter path.

### Tiêu chí PASS

- Không có password, OTP, session ID, bearer token, API key hoặc private key trong bất kỳ log sink nào.
- Không có request/response body đầy đủ ở route nhạy cảm.
- Không có URL query/path chứa token hoặc signed secret.
- Error log chỉ chứa code/class và metadata đã chọn.
- SQL log không chứa bind value nhạy cảm.
- Event name, log level và field name không bị input điều khiển.
- CR/LF không thể tạo log line giả hoặc phá cấu trúc record.
- Actor reference không thể đảo ngược nếu policy yêu cầu pseudonymization.
- Retention, access control và export được áp dụng như thiết kế.
- Regression test chạy qua application logger, collector và các tích hợp telemetry.

### Secret scanning

Có thể dùng secret scanner trên log fixture và artifact test để phát hiện token/key pattern. Scanner là kiểm soát bổ sung; không bảo đảm phát hiện mọi credential và không thay thế allowlist schema. Dùng test secret giả có pattern gần thực tế nhưng không có quyền truy cập hệ thống.

## 17. Ví dụ triển khai: log request an toàn

Một logger nên nhận object đã được xây từ field được phép:

~~~javascript
function logRequestCompleted(request, response, durationMs) {
  const event = {
    event: "http.request.completed",
    timestamp: new Date().toISOString(),
    requestId: request.serverRequestId,
    route: request.routeTemplate,
    method: request.method,
    statusCode: response.statusCode,
    durationMs: Math.max(0, Math.round(durationMs))
  };

  logger.info(event);
}
~~~

Không đưa raw URL, headers, body, cookie, Authorization hoặc exception vào event. Nếu cần actor reference, thêm field đã được policy cho phép và pseudonymize nếu cần. Không dùng JSON.stringify(request) để tiện debug.

### Ví dụ log lỗi xác thực

~~~javascript
function logAuthenticationFailure(request, reasonCode) {
  const allowedReasons = new Set([
    "invalid_credentials",
    "account_locked",
    "mfa_required"
  ]);

  if (!allowedReasons.has(reasonCode)) {
    reasonCode = "other";
  }

  logger.warn({
    event: "auth.login.failed",
    requestId: request.serverRequestId,
    reasonCode,
    sourceCategory: classifyNetworkSource(request)
  });
}
~~~

Không log password, password hash, OTP, account recovery secret hoặc toàn bộ request. Nếu account reference cần thiết, dùng mã nội bộ theo policy và không ghi địa chỉ email đầy đủ mặc định.

## 18. Lỗi thường gặp và cách sửa

| Lỗi | Vì sao không an toàn | Cách xử lý |
|---|---|---|
| Log toàn bộ request/response | Body và header có thể chứa credential, PII và nội dung riêng tư | Allowlist field; mặc định không log body |
| Chỉ xóa field tên password | Secret có thể nằm dưới tên khác hoặc object lồng | Schema allowlist và redaction theo nguồn |
| Log token đã mask vài ký tự | Vẫn tạo bản ghi có thể liên kết hoặc làm lộ cấu trúc | Không log bearer secret |
| Hash password/token rồi log | Hash có thể bị dò hoặc dùng để liên kết | Bỏ secret; dùng reference riêng nếu cần |
| Tin collector sẽ redact | Secret đã đi qua các tầng trước collector | Redact tại nguồn, collector là lớp bổ sung |
| Log exception nguyên bản | Message/cause/context có thể chứa query, URL và credential | Log error code/class và metadata đã chọn |
| Bật ORM bind logging production | Parameter có thể chứa dữ liệu nhạy cảm | Log operation/query ID, không log bind value |
| Log full URL và Referer | Query/path có thể chứa reset hoặc signed token | Log route template, bỏ query và secret path |
| Log CR/LF trong text message | Có thể giả mạo dòng hoặc phá parser | Structured logging, serialize và giới hạn field |
| Dùng user input làm event/level | Có thể giả mạo loại sự kiện hoặc làm nhiễu dashboard | Event name và level cố định |
| Giữ log vô thời hạn | Tăng thời gian và phạm vi rò rỉ | Retention theo mục đích, xóa cả bản sao |
| Xóa một dòng trên dashboard rồi kết luận đã xóa | Index, archive, queue hoặc backup có thể còn | Kiểm tra mọi sink và quy trình purge |
| Dùng log audit để lưu bằng chứng đầy đủ | Audit log có thể trở thành kho dữ liệu nhạy cảm | Lưu reference và dùng evidence store riêng có kiểm soát |

## 19. Checklist thiết kế và code review

- [ ] Có phân loại dữ liệu và danh sách rõ các field không được log.
- [ ] Password, OTP, recovery code, session ID, access/refresh token, API key và private key bị loại hoàn toàn.
- [ ] Cookie, Authorization, request body và response body không được ghi mặc định.
- [ ] Log schema dùng allowlist field; không serialize toàn bộ request, response hoặc domain object.
- [ ] Route template được dùng thay raw URL/query khi phù hợp.
- [ ] Error tracker/APM/breadcrumb/crash reporter được kiểm tra auto-capture.
- [ ] ORM/driver không log bind parameters nhạy cảm trên production.
- [ ] Redaction diễn ra tại nguồn; collector và downstream tiếp tục là lớp bảo vệ bổ sung.
- [ ] Masking/hash chỉ dùng khi có mục đích, threat model và policy rõ; không dùng cho bearer secret.
- [ ] Pseudonymous reference không chứa secret và có kiểm soát khóa nếu dùng HMAC.
- [ ] Structured logger serialize control character; input không điều khiển event name, level hoặc field name.
- [ ] Log field do user cung cấp có giới hạn độ dài và được xử lý log injection.
- [ ] Log access, export, retention, encryption và backup được quản lý.
- [ ] Alert/chat/email integration không sao chép secret hoặc raw payload.
- [ ] Incident response có bước revoke/rotate credential và xử lý mọi bản sao log.
- [ ] Có secret-scanning fixture và regression test qua application, collector, APM và export path.

## Kết luận

Không ghi password, token, secret hoặc dữ liệu nhạy cảm vào log là kiểm soát cần được thực hiện ngay tại nơi tạo log. Hãy xác định dữ liệu được phép ghi bằng allowlist, tối thiểu hóa field, dùng structured logging, không log request/response body hoặc exception nguyên bản, và kiểm tra cả APM, SQL tracing, proxy, alert cùng collector. Redaction downstream, mã hóa, access control và retention là các lớp bổ sung; chúng không làm một secret đã ghi trở nên an toàn. Nếu credential đã lọt vào log, hãy ngăn phát sinh thêm, revoke hoặc rotate credential và xử lý tất cả bản sao theo quy trình sự cố.
