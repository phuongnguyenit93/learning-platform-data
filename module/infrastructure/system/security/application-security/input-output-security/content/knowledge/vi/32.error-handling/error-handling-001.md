# Thông báo lỗi an toàn cho client

Trong module SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, thông báo lỗi là dữ liệu đầu ra đi qua một trust boundary. Khi request thất bại, client cần biết điều gì đã xảy ra và có thể làm gì tiếp theo; nhưng response không được tiết lộ stack trace, câu SQL, đường dẫn máy chủ, cấu hình, token, dữ liệu cá nhân hoặc chi tiết giúp attacker suy luận cấu trúc nội bộ.

Thiết kế an toàn tách **lỗi nội bộ** khỏi **thông báo công khai**. Server giữ nguyên nguyên nhân kỹ thuật để chẩn đoán trong hệ thống log có kiểm soát, ánh xạ lỗi sang mã ổn định và nội dung phù hợp với người dùng, sau đó serialize theo đúng response context. Một thông báo hữu ích thường nêu hành động cần sửa, chẳng hạn “Tệp vượt quá dung lượng cho phép”, thay vì tiết lộ parser hoặc filesystem đã phát sinh exception nào.

Thông báo lỗi an toàn không đồng nghĩa với việc mọi lỗi đều phải mơ hồ. Validation error có thể chỉ rõ field nào cần sửa; lỗi quyền có thể hướng dẫn đăng nhập hoặc liên hệ quản trị viên; lỗi hệ thống không dự kiến cần thông báo tổng quát cùng mã tham chiếu. Mức chi tiết phải dựa trên loại lỗi, người nhận, dữ liệu được phép tiết lộ và hợp đồng API.

## 1. Mục tiêu của thông báo lỗi

Một error response cần đáp ứng đồng thời bốn mục tiêu:

1. **Hữu ích:** người dùng hiểu bước tiếp theo hoặc client có mã để xử lý tự động.
2. **Không rò rỉ:** response chỉ chứa thông tin đã được duyệt công khai.
3. **Nhất quán:** cùng một loại lỗi có status, error code và cấu trúc ổn định.
4. **An toàn tại sink:** message được serialize/encode đúng nơi nó xuất hiện như JSON, HTML, header hoặc log.

Ví dụ, khi upload tệp quá lớn, thông báo phù hợp có thể là “Tệp vượt quá giới hạn 20 MB”. Không cần nói rằng middleware UploadLimitFilter đã ném PayloadTooLargeException trong một lớp cụ thể. Nếu database không sẵn sàng, người dùng có thể nhận “Dịch vụ tạm thời không thể xử lý yêu cầu. Vui lòng thử lại sau” cùng mã tham chiếu; đội vận hành tra nguyên nhân từ log nội bộ.

Một error response không nên trở thành kênh dò cấu hình hoặc trạng thái dữ liệu. Không để thông báo tiết lộ tên bảng, số lượng bản ghi, tài khoản có tồn tại, file vật lý nằm ở đâu, thư viện đang dùng phiên bản nào hoặc request đã chạm tới nhánh code nội bộ nào.

## 2. Tách lỗi nội bộ và lỗi công khai

Exception và error object nội bộ thường giàu thông tin hơn những gì client cần. Ví dụ exception có thể chứa:

- Stack trace, tên class và method.
- SQL statement, tên bảng, cột hoặc constraint.
- Đường dẫn tuyệt đối, tên bucket, hostname hoặc private IP.
- Connection string, API key, access token hoặc cookie.
- Request body, query parameter và giá trị field người dùng nhập.
- Tên thư viện, phiên bản runtime hoặc cấu hình môi trường.
- ID nội bộ, tenant identifier hoặc dữ liệu của người dùng khác.

Không đưa nguyên exception message vào response. Thay vào đó, tạo một **public error model** độc lập:

| Thành phần | Dùng để làm gì | Có gửi cho client? |
|---|---|---|
| Internal exception/cause | Giữ nguyên nguyên nhân kỹ thuật | Không |
| Internal error category | Phân loại để vận hành và alert | Chỉ khi đã ánh xạ sang code công khai |
| HTTP status | Mô tả kết quả theo semantics HTTP | Có |
| Public error code | Cho client xử lý ổn định | Có |
| Public message | Hướng dẫn người dùng | Có, sau khi duyệt |
| Safe field errors | Chỉ ra field cần sửa | Có, nếu không lộ dữ liệu |
| Correlation ID | Liên kết response với log | Có, nếu ID không chứa secret |
| Stack trace/diagnostic context | Hỗ trợ điều tra | Không |

Ví dụ nội bộ có thể ghi DatabaseConstraintViolation và tên constraint; public error model chỉ chứa DUPLICATE_RESOURCE cùng thông báo “Thông tin này đã được sử dụng”. Client không cần biết cấu trúc schema database để sửa thao tác.

Không tạo public error bằng cách copy toàn bộ exception rồi xóa vài field nhạy cảm. Cách an toàn hơn là tạo object mới từ allowlist field công khai.

## 3. Phân loại lỗi trước khi tạo message

Message cần được chọn theo error category đã xác định, không theo nội dung exception tùy ý.

Một taxonomy cơ bản:

| Nhóm lỗi | Ví dụ | Nội dung công khai phù hợp |
|---|---|---|
| Request malformed | JSON sai cú pháp, media type không hỗ trợ | “Yêu cầu không đúng định dạng được hỗ trợ.” |
| Validation | Tên quá dài, thiếu field | “Tên hiển thị không được vượt quá 80 ký tự.” |
| Authentication | Session hết hạn, thiếu credential | “Vui lòng đăng nhập để tiếp tục.” |
| Authorization | Không có quyền thực hiện action | “Bạn không có quyền thực hiện thao tác này.” |
| Resource unavailable | Không tìm thấy hoặc không được phép thấy resource | “Không tìm thấy tài nguyên.” |
| Conflict | Trạng thái không còn phù hợp | “Dữ liệu đã thay đổi. Hãy tải lại và thử lại.” |
| Rate limit | Vượt giới hạn request | “Bạn thao tác quá nhanh. Vui lòng thử lại sau.” |
| Dependency unavailable | Service phụ thuộc tạm thời lỗi | “Dịch vụ tạm thời không khả dụng.” |
| Unexpected server error | Exception không dự kiến | “Đã xảy ra lỗi. Vui lòng thử lại hoặc liên hệ hỗ trợ.” |

Mỗi nhóm có thể có nhiều mã chi tiết hơn, nhưng message phải được viết theo mục đích sản phẩm và policy tiết lộ thông tin. Không dùng error.message làm taxonomy vì message từ thư viện có thể thay đổi theo version, ngôn ngữ hoặc dữ liệu đầu vào.

## 4. HTTP status và public error code có vai trò khác nhau

HTTP status mô tả kết quả ở mức giao thức; public error code mô tả loại lỗi theo hợp đồng ứng dụng. Client nên dựa vào cả hai.

| Status | Ý nghĩa thường dùng | Ví dụ public code |
|---:|---|---|
| 400 | Request malformed hoặc không đáp ứng cú pháp | INVALID_REQUEST |
| 401 | Chưa xác thực | AUTHENTICATION_REQUIRED |
| 403 | Đã xác thực nhưng không được phép | FORBIDDEN |
| 404 | Resource không tồn tại hoặc được che theo policy | RESOURCE_NOT_FOUND |
| 405 | HTTP method không được hỗ trợ | METHOD_NOT_ALLOWED |
| 409 | Xung đột với trạng thái hiện tại | RESOURCE_CONFLICT |
| 413 | Request quá lớn | REQUEST_TOO_LARGE |
| 415 | Request media type không hỗ trợ | UNSUPPORTED_MEDIA_TYPE |
| 422 | Nội dung parse được nhưng không hợp lệ theo schema/nghiệp vụ | VALIDATION_FAILED |
| 429 | Vượt rate limit | RATE_LIMITED |
| 500 | Lỗi server không dự kiến | INTERNAL_ERROR |
| 503 | Service tạm thời không sẵn sàng | SERVICE_UNAVAILABLE |

Quy ước 400 hay 422 cho validation cần được ghi trong API contract và áp dụng nhất quán. Không trả status 200 cho thao tác thất bại rồi yêu cầu client đọc một field success=false; điều đó làm monitoring, cache và client xử lý sai semantics HTTP.

Không để public error code thay đổi theo exception class hoặc tên method. Mã công khai cần ổn định qua refactor và update thư viện. Ví dụ INTERNAL_ERROR nên vẫn là mã đó dù nguyên nhân nội bộ thay từ database timeout sang lỗi của một dependency khác.

## 5. Public error contract cho API

Một JSON API có thể dùng Problem Details theo RFC 9457 (application/problem+json) hoặc envelope riêng được mô tả rõ. Dù chọn format nào, các field gửi ra phải được tạo từ public model.

Ví dụ:

```json
{
  "type": "about:blank",
  "title": "Request validation failed",
  "status": 422,
  "detail": "Một hoặc nhiều trường chưa hợp lệ.",
  "code": "VALIDATION_FAILED",
  "correlationId": "req-7f31",
  "errors": [
    {
      "field": "displayName",
      "code": "TOO_LONG",
      "message": "Tên hiển thị vượt quá độ dài cho phép."
    }
  ]
}
```

Trong ví dụ:

- type, title, status, detail và instance (nếu dùng) tuân theo Problem Details contract.
- code, correlationId và errors là extension do API định nghĩa.
- field phải đến từ schema/path mapping server-side.
- message phải là thông điệp đã duyệt, không phải exception message.
- Không trả raw input, stack trace hoặc internal cause.

Response phải đặt Content-Type chính xác, ví dụ application/problem+json; charset=utf-8. Serialize bằng JSON serializer chuẩn, không tự nối chuỗi JSON. Nếu client hiển thị message trong browser, client phải render như text; JSON serialization không biến string thành HTML-safe.

Không đưa toàn bộ validator error object ra ngoài. Một số validator có thể chứa params, schema fragment, input value hoặc property path dài do attacker kiểm soát. Hãy map keyword nội bộ sang public code và giới hạn số lượng field errors.

## 6. Message cho người dùng: rõ hành động, không tiết lộ cơ chế

Một thông báo tốt nói điều người dùng có thể hiểu hoặc sửa. Nó tránh chi tiết triển khai mà không cần thiết.

| Message không phù hợp | Message công khai tốt hơn |
|---|---|
| SQLSTATE 23505 on users_email_key | “Email này đã được sử dụng.” |
| ENOENT: no such file or directory /srv/app/data/tenant-42/a.pdf | “Không tìm thấy tệp được yêu cầu.” |
| JWT signature verification failed at AuthMiddleware | “Phiên đăng nhập không còn hợp lệ. Vui lòng đăng nhập lại.” |
| NullReferenceException in BillingService.cs:184 | “Không thể hoàn tất yêu cầu thanh toán lúc này.” |
| Parser rejected object at byte offset 4812 | “Tệp không đúng định dạng được hỗ trợ.” |
| Permission denied for bucket private-prod-03 | “Bạn không có quyền truy cập tài nguyên này.” |

Không cần cố tình làm message vô nghĩa. Với lỗi có thể sửa, nêu điều kiện cụ thể: kích thước tối đa, field bắt buộc, định dạng được chấp nhận hoặc cách khôi phục. Với lỗi không dự kiến, dùng thông báo tổng quát và correlation ID.

Không tiết lộ quy tắc bảo vệ nội bộ nếu điều đó giúp attacker suy luận hoặc vượt kiểm soát. Ví dụ, khi đăng nhập thất bại, message không nên xác nhận email có tồn tại hay không. Khi resource nằm trong tenant khác, message không nên nói “tài liệu tồn tại nhưng bạn không có quyền”.

## 7. Validation errors: đủ cụ thể nhưng không phản chiếu input

Validation error thường có thể chỉ rõ field và điều kiện không đạt:

- displayName vượt quá độ dài tối đa.
- email không đúng định dạng được hỗ trợ.
- quantity phải là số nguyên lớn hơn 0.
- file vượt giới hạn kích thước.

Tuy nhiên, không đưa nguyên giá trị người dùng gửi vào message. Ví dụ, tránh “Giá trị <script>... không hợp lệ” vì message có thể được hiển thị trên HTML, log hoặc dashboard và tạo XSS. Cũng tránh trả toàn bộ giá trị password, token, số thẻ, thông tin cá nhân hoặc nội dung file.

Thiết kế validation response:

1. Field key đến từ schema server-side hoặc mapping đã duyệt.
2. Error code thuộc enum ổn định.
3. Message được tạo từ template kiểm soát, không nối raw input.
4. Giới hạn số lỗi, độ dài field path và tổng response size.
5. Không trả field nhạy cảm hoặc internal schema.
6. Không cho request quyết định tên thuộc tính HTML hoặc template fragment.
7. Nếu cần nêu giới hạn, lấy giới hạn từ cấu hình nghiệp vụ đã được phép công khai.

Ví dụ message template:

```text
PUBLIC_CODE: STRING_TOO_LONG
PUBLIC_MESSAGE: "Tên hiển thị không được vượt quá 80 ký tự."
FIELD: "displayName"
```

Không trả một thông điệp dạng “Field [raw-key-from-request] chứa giá trị [raw-value] không hợp lệ” nếu cả key lẫn value có thể do attacker kiểm soát. Với nested path, map schema path sang tên field công khai hoặc rút gọn theo allowlist.

## 8. Authentication và account enumeration

Thông báo liên quan đăng nhập, đăng ký, khôi phục mật khẩu và xác minh tài khoản có thể tạo ra kênh dò tài khoản.

Ví dụ, nếu server trả:

- “Email không tồn tại” khi địa chỉ chưa đăng ký.
- “Sai mật khẩu” khi địa chỉ đã đăng ký.

Attacker có thể kiểm tra danh sách email bằng response. Với các luồng nhạy cảm, dùng message nhất quán như “Nếu thông tin khớp với tài khoản, chúng tôi sẽ gửi hướng dẫn tiếp theo”. Cân nhắc giữ status/body shape và đặc tính thời gian đủ nhất quán để giảm enumeration; không dựa vào message giống nhau nếu status hoặc side effect vẫn tiết lộ khác biệt rõ.

Với API đã xác thực:

- 401 cho credential thiếu/không hợp lệ theo contract.
- 403 cho actor đã xác thực nhưng không có quyền.
- Có thể dùng 404 để che sự tồn tại của resource nếu policy yêu cầu.
- Không trả token, session ID hoặc chi tiết chữ ký.
- Không đưa URL khôi phục chứa token vào log hoặc error response.
- Không tiết lộ tenant, owner hoặc trạng thái resource không thuộc caller.

Thông báo browser có thể hướng người dùng đăng nhập lại. API client nên nhận mã ổn định và status phù hợp để xử lý refresh token/session theo flow đã công bố.

## 9. Authorization và resource hiding

Thông báo lỗi phải tôn trọng chính sách bảo vệ resource. Khi caller yêu cầu một object không tồn tại hoặc không được phép thấy, đôi khi trả cùng một public response 404 để tránh xác nhận sự tồn tại.

Ví dụ, thay vì trả “File tồn tại trong tenant khác nhưng bạn không có quyền”, response có thể là:

```json
{
  "status": 404,
  "code": "RESOURCE_NOT_FOUND",
  "detail": "Không tìm thấy tài nguyên được yêu cầu.",
  "correlationId": "req-7f31"
}
```

Chọn 403 hay 404 phụ thuộc threat model và sản phẩm; không phải mọi endpoint đều phải che resource. Điều quan trọng là policy được áp dụng nhất quán cho read, update, delete, download và pre-signed URL creation.

Không để error response chứa tên người sở hữu, tenant ID, storage key, bucket, trạng thái moderation hoặc metadata nội bộ nếu caller không có quyền xem chúng. Không cho message xác nhận resource có tồn tại chỉ vì lookup xảy ra trước authorization.

## 10. Lỗi hệ thống không dự kiến: thông báo tổng quát

Khi gặp exception không được dự kiến, client không cần nhận nguyên nhân kỹ thuật. Một response công khai có thể là:

```json
{
  "type": "about:blank",
  "title": "Internal Server Error",
  "status": 500,
  "code": "INTERNAL_ERROR",
  "detail": "Đã xảy ra lỗi khi xử lý yêu cầu. Vui lòng thử lại sau.",
  "correlationId": "req-7f31"
}
```

Không đưa các nội dung sau vào response:

- Stack trace, call stack hoặc source code line.
- SQL query, parameter, tên database/schema/constraint.
- Absolute filesystem path, bucket name hoặc internal hostname.
- Connection string, environment variable, key, token, cookie hoặc secret.
- Exception message của framework/thư viện.
- Request body hoặc header nhạy cảm.
- Tên service nội bộ, topology hoặc địa chỉ private.
- Debug flag, phiên bản thư viện hoặc cấu hình không cần thiết.

Không hiển thị trang debug chỉ vì môi trường production gặp exception. Debug page phải bị tắt ở production và error handler cần có fallback an toàn nếu template/renderer chính cũng gặp lỗi.

## 11. Retry, rate limit và dependency errors

Một số lỗi cần hướng dẫn client về thời điểm thử lại:

- 429 có thể kèm Retry-After theo rate-limit policy.
- 503 có thể kèm Retry-After nếu hệ thống có ước lượng hợp lý.
- 500 không nên mặc định khuyến khích retry vô hạn.
- Validation, authentication hoặc authorization failure thường không được retry nguyên request nếu chưa thay đổi điều kiện.
- Conflict có thể yêu cầu client tải lại trạng thái mới trước khi gửi lại.

Message nên nêu hành động cụ thể, ví dụ “Bạn đã gửi quá nhiều yêu cầu. Vui lòng thử lại sau ít phút.” Client machine-readable cần dựa vào status/code/header, không parse câu văn tự nhiên để quyết định retry.

Không tiết lộ dependency name hoặc chi tiết outage cho client nếu không cần. Nội bộ có thể ghi dependency category, timeout duration và circuit-breaker state. Public response chỉ nói dịch vụ tạm thời không khả dụng.

## 12. Output encoding cho error message

Thông báo lỗi thường chứa field name, display name hoặc message được tạo từ dữ liệu đầu vào. Dù public error model đã được duyệt, mỗi output sink vẫn cần encoding riêng.

| Nơi hiển thị | Cách xử lý |
|---|---|
| HTML body text | Template auto-escaping hoặc DOM textContent |
| HTML attribute | Attribute encoding; đặt giá trị trong quoted attribute hoặc dùng DOM API |
| JSON response | JSON serializer chuẩn |
| JavaScript | Tránh nội suy trực tiếp; truyền data bằng JSON serialization an toàn hoặc DOM API |
| URL/query | Dùng URL API để encode từng component và validate scheme/host |
| HTTP header | API/framework header chuyên dụng; từ chối CR/LF/control characters |
| Log | Structured logging, giới hạn độ dài và xử lý control characters |
| Dashboard | Encode lại theo HTML context khi render log |

JSON encoding chỉ bảo vệ cấu trúc JSON. Nó không làm cho string trở thành HTML-safe. Nếu frontend lấy detail rồi gán vào innerHTML, XSS vẫn có thể xảy ra.

Không lưu thông báo đã HTML-encoded trong error catalog rồi tái sử dụng ở JSON, log hoặc header. Error catalog nên lưu message/domain text; encoder được áp dụng tại sink cuối cùng.

## 13. Render lỗi HTML an toàn

Trang lỗi HTML cần dùng template cố định với auto-escaping. Không tạo trang HTML bằng cách nối message vào string.

Ví dụ:

```html
<main>
  <h1>{{ error.title }}</h1>
  <p>{{ error.detail }}</p>
  <p>Mã tham chiếu: {{ error.correlationId }}</p>
</main>
```

Cú pháp minh họa phụ thuộc template engine. Cần bật auto-escaping và không dùng filter safe, raw hoặc unescaped interpolation cho error message. Nếu trang có liên kết hỗ trợ, route đích phải do server cấu hình; không tạo href từ exception hoặc URL do request cung cấp.

Nếu browser form cần hiển thị lỗi từng field, dùng field mapping server-side và render message như text. Không phản chiếu mật khẩu, token hoặc file content. Nếu hiển thị lại một giá trị không nhạy cảm người dùng đã nhập, giới hạn kích thước và để template encode đúng context.

Trang lỗi cũng cần Content-Type text/html; charset=utf-8, security headers và cache policy phù hợp. Không trả HTML dưới Content-Type JSON hoặc dựa vào browser sniff để chọn cách diễn giải.

## 14. JSON error không an toàn khi frontend render sai

JSON serializer đảm bảo body đúng grammar JSON; nó không kiểm soát cách JavaScript client sử dụng field.

An toàn:

```javascript
const message = document.createElement("p");
message.textContent = problem.detail;
errorPanel.replaceChildren(message);
```

Không an toàn:

```javascript
errorPanel.innerHTML = problem.detail;
```

Không đưa public message vào innerHTML, document.write, event handler attribute hoặc script source. Nếu cần rich error presentation, dùng component/template tĩnh với các field text riêng; không cho server gửi HTML fragment tùy ý trong field message.

Framework UI có thể auto-escape text interpolation, nhưng cơ chế này cần được hiểu theo framework và context. Raw HTML directive hoặc dangerouslySetInnerHTML vẫn cần sanitizer chuyên dụng và allowlist markup nếu thật sự cần HTML do người dùng tạo.

## 15. Correlation ID và hướng dẫn hỗ trợ

Correlation ID cho phép người dùng báo lỗi mà không cần nhận thông tin nội bộ. ID nên được sinh bằng nguồn ngẫu nhiên phù hợp hoặc hệ thống tracing có cấu hình an toàn, có giới hạn độ dài và charset đơn giản.

Một response có thể ghi:

```text
Mã tham chiếu: req-7f31
```

Support có thể dùng mã đó để tra log nội bộ, nhưng client không thể suy ra user ID, tenant, timestamp nhạy cảm hoặc secret từ ID. Không dùng session ID, email, access token hoặc số thứ tự dễ đoán làm correlation ID.

Nếu client gửi request ID qua header, server phải kiểm tra format/length và quyết định có tin cậy hay thay bằng ID do server sinh. Không đưa chuỗi tùy ý chứa CR/LF vào log. Với distributed tracing, không công khai toàn bộ trace baggage hoặc internal span metadata.

Message nên hướng dẫn cách liên hệ hỗ trợ và yêu cầu cung cấp correlation ID. Không yêu cầu người dùng gửi password, token, cookie hoặc toàn bộ request body qua email/chat để chẩn đoán.

## 16. Logging nội bộ: giữ chẩn đoán, bảo vệ dữ liệu

Ẩn chi tiết khỏi client không có nghĩa bỏ log nguyên nhân. Log nội bộ cần đủ dữ liệu cho vận hành nhưng phải có kiểm soát quyền truy cập, retention, redaction và integrity.

Ví dụ structured log:

```json
{
  "event": "request_failed",
  "correlationId": "req-7f31",
  "route": "profile.update",
  "status": 500,
  "publicCode": "INTERNAL_ERROR",
  "internalCategory": "DEPENDENCY_FAILURE",
  "exceptionType": "DatabaseTimeoutException",
  "durationMs": 1200
}
```

Stack trace có thể được lưu trong log bảo vệ phù hợp khi cần chẩn đoán. Tránh ghi:

- Password, access token, refresh token, session cookie hoặc API key.
- Authorization header, secret query parameter hoặc signed URL.
- Toàn bộ request/response body nếu có PII hoặc file content.
- Dữ liệu thanh toán hoặc định danh nhạy cảm.
- Raw error message có thể chứa input của attacker.
- CR/LF và control characters không được xử lý.

Dùng structured logger thay vì ghép chuỗi. Giới hạn độ dài field và redact trước khi log. Nếu cần ghi giá trị để điều tra, cân nhắc masking, hashing có mục đích hoặc lưu trong hệ thống forensic có quyền truy cập chặt chẽ. Không đưa raw payload vào metric labels hoặc tracing baggage.

## 17. Error handler tập trung và fallback an toàn

Centralized error handler giúp áp dụng cùng mapping và policy cho mọi route. Một pipeline tham khảo:

```mermaid
flowchart TD
    A[Request thất bại] --> B[Phân loại lỗi nội bộ]
    B --> C[Giữ cause trong log có kiểm soát]
    C --> D[Ánh xạ status và public error code]
    D --> E[Tạo public error model từ allowlist]
    E --> F[Chọn HTML hoặc JSON theo route contract]
    F --> G[Encode/serialize theo sink]
    G --> H[Security headers và cache policy]
    H --> I[Response cho client]
    C --> J[Correlation ID và structured log]
```

Các thành phần nên tách:

- Exception mapper phân loại lỗi kỹ thuật/logic.
- Public error catalog chứa code, status và message đã duyệt.
- Validation mapper chuyển schema error sang field code công khai.
- Representation renderer tạo HTML hoặc JSON theo endpoint.
- Output serializer/encoder xử lý sink.
- Logging layer lưu cause, correlation ID và diagnostic context đã redact.
- Fallback renderer trả nội dung tối giản nếu error handler chính thất bại.

Fallback không được phụ thuộc vào database, cache hoặc localization service có thể đang lỗi. Có thể dùng message tĩnh theo locale mặc định nếu dịch vụ dịch không sẵn sàng. Không serialize exception object trong fallback.

Nếu response headers/body đã được gửi, handler không thể đổi status và gửi một response mới hợp lệ. Framework cần kết thúc stream/connection theo semantics và log lỗi. Với streaming response, định nghĩa error frame/trailer theo protocol nếu hỗ trợ; không ghi thêm một JSON document giữa stream tùy ý.

## 18. Cache, security headers và response metadata

Error response có thể chứa trạng thái tài khoản, thông tin validation hoặc metadata cá nhân. Đặt cache policy theo dữ liệu và endpoint:

- Dùng Cache-Control: no-store cho response lỗi có thông tin nhạy cảm hoặc liên quan authentication.
- Không cho shared cache lưu response theo user nếu cache key không phân biệt identity.
- Nếu representation phụ thuộc Accept, dùng Vary: Accept khi cần.
- Đặt Content-Type chính xác và UTF-8.
- Dùng X-Content-Type-Options: nosniff.
- Áp dụng CSP phù hợp cho HTML error page.
- CORS error response phải tuân policy origin/credentials; không mở rộng origin chỉ để frontend đọc lỗi.
- Không đưa secret vào Location, Referer hoặc custom response header.

Không phải mọi error response đều cần cùng một tập header; middleware phải áp dụng policy theo route/data class. Quan trọng là exception path không được bỏ qua security header middleware hoặc cache control.

## 19. Localization và message catalog

Message công khai nên được quản lý trong catalog theo public error code, không lưu rải rác trong exception handler hoặc controller.

Ví dụ:

```text
VALIDATION_FAILED:
  vi: "Một hoặc nhiều trường chưa hợp lệ."
  en: "One or more fields are invalid."

FILE_TOO_LARGE:
  vi: "Tệp vượt quá dung lượng cho phép."
  en: "The file exceeds the allowed size."

INTERNAL_ERROR:
  vi: "Đã xảy ra lỗi khi xử lý yêu cầu."
  en: "An error occurred while processing the request."
```

Các nguyên tắc:

- Public code ổn định; message có thể dịch theo locale.
- Locale chỉ được chọn từ danh sách được hỗ trợ.
- Không dùng raw locale string để tạo path file hoặc tải catalog tùy ý.
- Placeholder chỉ nhận biến đã được kiểm tra và encode ở sink.
- Không đưa exception message hoặc raw input vào translation placeholder.
- Nếu thiếu bản dịch, dùng fallback catalog đã đóng gói cùng ứng dụng.
- Test message trong cả locale mặc định và locale phụ.

Không dùng một message đã encode HTML trong catalog. Catalog lưu text thuần; renderer encode theo HTML, JSON hoặc sink khác. Điều này tránh double encoding và tái sử dụng sai context.

## 20. Thông tin lỗi trong header và redirect

Không chỉ response body mới có thể rò rỉ dữ liệu. Header và redirect URL cũng là output channel.

- Không đưa exception message vào Location.
- Không nối raw input vào query parameter của redirect.
- Validate return URL bằng allowlist origin/path hoặc chỉ cho phép relative route nội bộ.
- Không đặt token, password reset secret hoặc session data trong error query string.
- Không đưa filename thô vào Content-Disposition; dùng API hỗ trợ filename parameter và từ chối CR/LF/control characters.
- Không đưa stack trace vào custom header.
- Giữ header value ngắn, có charset/grammar rõ và do server tạo.

Với browser login redirect, có thể lưu return target đã được kiểm tra trong server-side session thay vì mang toàn bộ URL tùy ý qua query string. Nếu cần hiển thị thông báo sau redirect, dùng public code hoặc flash message do server lưu, không echo exception.

## 21. Error response từ upstream và gateway

Một API gateway, reverse proxy hoặc service phụ thuộc có thể trả lỗi riêng. Không chuyển nguyên body của upstream ra client nếu chưa kiểm soát contract và thông tin.

Khi nhận upstream error:

1. Giới hạn response size và timeout.
2. Parse theo Content-Type được hỗ trợ.
3. Map status/code upstream sang public error taxonomy của service hiện tại.
4. Chỉ chuyển tiếp field đã allowlist.
5. Không chuyển stack trace, hostname, internal URL hoặc raw body.
6. Ghi correlation/trace ID phù hợp vào log nội bộ.
7. Tránh để upstream tùy ý đặt public message hiển thị trên HTML.

Nếu gateway không thể kết nối service, response nên theo contract của gateway và có correlation ID. Không để trang lỗi mặc định của proxy lộ server banner, upstream hostname hoặc topology. Cần cấu hình cả application error handler và ingress/gateway error pages.

## 22. Kiểm thử thông báo lỗi an toàn

Test cần xác nhận cả thông tin được phép có mặt và thông tin cấm không xuất hiện.

### Contract và semantics

- Mỗi public error code có status và message ổn định.
- Validation, authentication, authorization, conflict, rate limit và server failure được ánh xạ đúng.
- Response có Content-Type và schema đúng.
- API không trả HTML login/error page khi contract yêu cầu JSON.
- Browser route không render JSON thô như HTML.
- Correlation ID có format/length hợp lệ.

### Information disclosure

- Response không chứa stack trace, SQL, filesystem path, hostname, connection string, token hoặc cookie.
- Không xác nhận account/resource thuộc tenant khác.
- Không phản chiếu raw request body hoặc secret.
- Error từ dependency không chuyển nguyên văn ra client.
- Production không hiển thị debug page.

### XSS và output encoding

- Message chứa <, >, &, quote, Unicode và newline vẫn hiển thị như text.
- HTML renderer dùng auto-escaping, không có raw/safe output cho message.
- JSON client hiển thị bằng text API, không dùng innerHTML.
- Field path và message không thể tạo HTML attribute/script/URL tùy ý.
- Header/redirect không nhận CR/LF hoặc URL ngoài policy.

### Logging và fallback

- Log có correlation ID và error category, không có credential/PII không cần thiết.
- CR/LF trong input không thể giả mạo log entry.
- Error handler vẫn trả response tối giản khi template/localization/database lỗi.
- Không ghi response thứ hai sau khi headers đã commit.
- Rate-limit/retry metadata được đặt đúng theo policy.
- Cache policy và security headers có mặt trên error path.

## 23. Lỗi thiết kế thường gặp

- Trả nguyên exception.message hoặc stack trace cho client.
- Dùng cùng một message cho mọi lỗi nhưng status/code không nhất quán.
- Cho client biết email hoặc username có tồn tại trong luồng đăng nhập/khôi phục.
- Trả 403 xác nhận resource thuộc tenant khác khi policy cần che sự tồn tại.
- Phản chiếu raw input vào validation message.
- Đưa raw validator error object hoặc schema nội bộ ra response.
- Dùng JSON serialization rồi frontend gán message vào innerHTML.
- Lưu HTML-encoded message trong catalog rồi tái sử dụng ở JSON/log.
- Ghi token, cookie, signed URL hoặc toàn bộ request body vào log.
- Đưa exception, filename hoặc URL không tin cậy vào header/redirect.
- Dùng correlation ID chứa user ID, email hoặc secret.
- Để debug page, proxy banner hoặc upstream error body lộ thông tin.
- Để fallback error handler phụ thuộc vào database/localization service đang lỗi.
- Chỉ test response body mà bỏ qua status, header, cache và log.

## 24. Checklist triển khai

- [ ] Lỗi nội bộ được tách khỏi public error model.
- [ ] Public error code ổn định, không phụ thuộc exception class hoặc message thư viện.
- [ ] HTTP status phản ánh đúng semantics và được ghi trong API contract.
- [ ] Public message nêu hành động phù hợp, không tiết lộ stack trace, SQL, path hoặc topology.
- [ ] Validation field/code/message được map từ allowlist; không echo raw input.
- [ ] Authentication và recovery flow giảm account enumeration.
- [ ] Authorization/resource hiding tuân policy nhất quán giữa read/write/download.
- [ ] JSON dùng serializer chuẩn và Content-Type đúng; HTML dùng template auto-escaping.
- [ ] Client render JSON message bằng text API, không đưa vào raw HTML sink.
- [ ] Header, redirect và Content-Disposition không chứa raw input/CRLF/secret.
- [ ] Correlation ID không chứa thông tin cá nhân hoặc credential.
- [ ] Log structured, có redaction, access control và retention phù hợp.
- [ ] Error handler có fallback không phụ thuộc dịch vụ dễ lỗi.
- [ ] Cache-Control, nosniff, CSP, CORS và Vary được áp dụng theo policy cho error path.
- [ ] Upstream/gateway error được map, giới hạn và lọc trước khi trả.
- [ ] Localization dùng catalog theo public code, lưu text thuần và encode tại sink.
- [ ] Test contract, information disclosure, XSS, logging, fallback và response headers.

Thông báo lỗi an toàn cho client cần được tạo từ public error model có kiểm soát. Hãy phân loại lỗi, ánh xạ sang HTTP status và mã ổn định, viết message hướng dẫn hành động, rồi render theo đúng JSON/HTML/header context. Giữ exception detail trong log nội bộ có quyền truy cập và redaction; dùng correlation ID để hỗ trợ điều tra. Kiểm thử cả nội dung được phép lẫn dữ liệu không được phép xuất hiện để lỗi không trở thành kênh XSS, account enumeration hoặc information disclosure.
