# Phản chiếu input vào header hoặc lỗi response

Dữ liệu trong request không trở nên đáng tin chỉ vì server chuẩn bị gửi response. Khi ứng dụng lấy query, path, header, filename hoặc message lỗi từ input rồi đưa trực tiếp vào response header, một giá trị có thể làm thay đổi cấu trúc HTTP response. Nếu đưa dữ liệu vào error body mà không serialize theo context, ứng dụng có thể tạo XSS, làm lộ thông tin nội bộ hoặc cho attacker điều khiển nội dung hiển thị.

Hai nhóm lỗi thường gặp là **response header injection** và **unsafe error reflection**. Header injection xảy ra khi input điều khiển tên hoặc giá trị header, đặc biệt khi có CR/LF hoặc ký tự không hợp lệ. Error reflection xảy ra khi server trả lại raw input, exception, SQL error, filesystem path hoặc stack trace cho client. Cả hai đều xuất phát từ việc coi dữ liệu không tin cậy như cú pháp hoặc thông điệp đã được phê duyệt.

Nguyên tắc an toàn là giữ tên header cố định, tạo giá trị từ policy và dữ liệu đã kiểm tra, dùng API/framework để serialize header, ánh xạ lỗi nội bộ sang response contract ổn định, và không echo raw input hoặc exception. Nếu cần hiển thị dữ liệu do user cung cấp trong response body, phải encode theo đúng context như JSON, HTML hoặc URL.

## Kết quả học tập

Sau bài này, bạn có thể:

- Giải thích response header injection và HTTP response splitting.
- Nhận diện các nguồn input thường bị phản chiếu vào header hoặc error response.
- Giữ header name cố định và validate value theo grammar/policy cụ thể.
- Xử lý an toàn Location, Content-Disposition, Set-Cookie, CORS và request ID.
- Thiết kế error response có mã lỗi ổn định mà không lộ stack trace hoặc dữ liệu nhạy cảm.
- Phân biệt JSON serialization với HTML output encoding.
- Xử lý lỗi validation mà không echo raw value.
- Kiểm thử CR/LF, control character, header duplication, proxy behavior và error disclosure.

## 1. Vì sao phản chiếu input vào response nguy hiểm

HTTP response gồm status line, header fields và body. Header có cấu trúc riêng: mỗi field có tên và giá trị, được phân tách bằng CRLF trong HTTP/1.1. Nếu ứng dụng nối input vào chuỗi header hoặc dùng input chưa kiểm tra làm giá trị, ký tự điều khiển có thể phá vỡ ranh giới dự kiến.

Ví dụ anti-pattern:

~~~javascript
// Không an toàn: request query được phản chiếu vào response header
response.setHeader("X-Search-Term", request.query.q);
~~~

Nếu q chứa ký tự không hợp lệ, ứng dụng có thể phát sinh lỗi header hoặc tạo response khác dự kiến. Một số framework từ chối CR/LF ngay tại API setHeader; một số tầng cũ, custom adapter hoặc proxy có behavior khác. Không dựa vào việc một thư viện hiện tại ném exception để thay thế policy đầu vào.

Một anti-pattern khác:

~~~javascript
// Không an toàn: raw input được ghép vào response text
response.end("Search failed for: " + request.query.q);
~~~

Nếu body là HTML hoặc được render như HTML, input có thể trở thành markup. Ngay cả khi body là JSON, tự nối chuỗi có thể phá JSON syntax hoặc làm thay đổi dữ liệu. Error message còn có thể tiết lộ giá trị nhạy cảm, nội dung query, path nội bộ hoặc thông tin dependency.

### Rủi ro có thể xảy ra

- Response header injection hoặc response splitting.
- Cache poisoning hoặc làm sai cách proxy phân tích response.
- Open redirect khi input điều khiển Location.
- XSS khi raw error/input được render trong HTML.
- Rò rỉ stack trace, SQL, tên bảng/cột, đường dẫn file, hostname hoặc phiên bản.
- Rò password, token, session ID hoặc dữ liệu cá nhân qua error body.
- Log và alert tiếp tục lưu lại chính dữ liệu đã bị phản chiếu.
- Khác biệt parser giữa application server, reverse proxy, CDN và browser.

## 2. Những nguồn input cần xem là không tin cậy

Không chỉ request body mới có thể bị attacker điều khiển. Kiểm tra mọi nguồn có thể đi vào response:

| Nguồn | Ví dụ | Rủi ro khi phản chiếu |
|---|---|---|
| Query parameter | q, returnUrl, lang, filename | Header injection, open redirect, XSS |
| Path parameter | resource ID, slug, filename | Error disclosure, header value sai grammar |
| Request header | User-Agent, Referer, Origin, X-Request-ID | Header injection, CORS reflection, log/error pollution |
| Request body | Display name, filter, field value | Error body injection, HTML/JSON corruption |
| File metadata | Original filename, MIME type | Content-Disposition injection, MIME confusion |
| Dependency exception | Database/HTTP client message | Rò SQL, URL, credential, internal path |
| Host/Forwarded metadata | Host, X-Forwarded-Host, Forwarded | Open redirect, absolute URL sai, cookie/domain confusion |
| Queue hoặc stored data | Message, record đã lưu | Second-order reflection vào response |

Dữ liệu lấy từ database, cache hoặc queue vẫn có thể bắt nguồn từ request trước đó. Không coi dữ liệu đã lưu là an toàn để đưa vào header hoặc error response.

## 3. Header name phải cố định

Tên header là một phần cấu trúc giao thức. Không nhận header name từ client:

~~~javascript
// Không an toàn: client quyết định tên header
response.setHeader(request.query.headerName, safeValue);
~~~

Một tên header động có thể tạo hoặc ghi đè header bảo mật, cache, CORS hoặc cookie. Hãy định nghĩa tên header trong code và chỉ cho phép các giá trị cần thiết.

~~~javascript
response.setHeader("X-Request-ID", serverGeneratedRequestId);
response.setHeader("Cache-Control", "no-store");
~~~

Nếu cần chọn một trong nhiều header behavior, dùng enum hoặc mapping do server định nghĩa. Không biến tên field, event hoặc header thành input tự do.

### Không cho input ghi đè security header

Review các đường code có thể ghi header nhiều lần. Một middleware có thể đặt CSP hoặc Cache-Control an toàn, nhưng handler phía sau lại ghi đè theo query parameter. Tìm cả setHeader, append, writeHead, redirect helper và framework response API.

Header security nên được quản lý ở một lớp policy tập trung; route chỉ chọn policy đã định nghĩa, không tự tạo giá trị từ input.

## 4. Validate header value theo đúng mục đích

HTTP header value có grammar riêng. CR và LF không được xuất hiện như dữ liệu trong một field value vì chúng phân tách dòng/header. Các control character khác cũng cần bị từ chối hoặc xử lý theo grammar của header cụ thể. Đối với header ứng dụng tự định nghĩa, thường nên dùng tập ký tự hẹp hơn nhiều so với grammar tổng quát.

Không có một hàm sanitize header dùng cho mọi loại giá trị. Ví dụ:

- Request ID: tạo ở server hoặc kiểm tra theo grammar ID đã công bố.
- Location: parse URL và kiểm tra destination.
- Content-Disposition: dùng thư viện serialize theo chuẩn, với filename đã kiểm tra.
- Cache-Control: chọn từ các policy cố định.
- Access-Control-Allow-Origin: chọn từ exact origin allowlist.
- Set-Cookie: dùng cookie API và thuộc tính do server quyết định.
- WWW-Authenticate: tạo challenge theo cấu hình authentication cố định.

### Reject thay vì âm thầm xóa ký tự phân cách

Không nên chỉ xóa CR/LF rồi tiếp tục dùng chuỗi. Việc xóa có thể biến input thành giá trị khác với ý nghĩa client gửi, che giấu hành vi tấn công và để sót encoding hoặc control character khác. Với giá trị không hợp lệ, từ chối request hoặc dùng giá trị server-generated theo contract.

Ví dụ validator hẹp cho một custom correlation ID:

~~~javascript
function validateCorrelationId(value) {
  if (
    typeof value !== "string" ||
    value.length < 8 ||
    value.length > 64 ||
    !/^[A-Za-z0-9_-]+$/.test(value)
  ) {
    throw new InvalidRequestError("invalid_correlation_id");
  }

  return value;
}
~~~

Validator này chỉ phù hợp với grammar ID minh họa. Không dùng nó cho URL, filename, cookie hoặc header có grammar khác. Nếu request ID không cần do client chọn, tốt hơn là server tự tạo ID ngẫu nhiên.

### Dùng framework API nhưng vẫn có policy

Các API setHeader thường kiểm tra ký tự header không hợp lệ và có thể ném lỗi. Điều đó hữu ích như lớp bảo vệ cuối, nhưng ứng dụng vẫn phải:

- Xác định header nào được phép.
- Chọn giá trị từ allowlist hoặc validator phù hợp.
- Bắt và xử lý lỗi tạo header mà không phản chiếu input.
- Không tự nối raw header block hoặc ghi trực tiếp vào socket.
- Kiểm tra behavior qua adapter, proxy và protocol thực tế.

## 5. Location và redirect target

Location là header có thể khiến browser điều hướng. Nếu lấy URL redirect trực tiếp từ query hoặc body, endpoint có thể trở thành open redirect:

~~~javascript
// Không an toàn: URL do caller cung cấp được phản chiếu
response.redirect(request.query.returnUrl);
~~~

Open redirect có thể hỗ trợ phishing, token leakage qua redirect chain hoặc làm người dùng tin rằng họ vẫn ở trong domain hợp lệ.

### Ưu tiên route nội bộ hoặc destination allowlist

Nếu chỉ cần quay lại một trang trong ứng dụng, nhận một route key hoặc path-relative target theo policy:

~~~javascript
const returnRoutes = new Map([
  ["home", "/"],
  ["profile", "/account/profile"],
  ["orders", "/account/orders"]
]);

function getReturnPath(routeKey) {
  const path = returnRoutes.get(routeKey);
  if (!path) {
    throw new InvalidRequestError("invalid_return_target");
  }
  return path;
}

response.redirect(303, getReturnPath(request.query.returnTo));
~~~

Caller chỉ chọn key trong tập đã định nghĩa. Server tự tạo path; không phản chiếu absolute URL.

Nếu sản phẩm cần external redirect, parse URL bằng parser chuẩn, chỉ cho phép scheme và hostname chính xác trong allowlist, từ chối userinfo và port ngoài policy, rồi serialize URL đã kiểm tra. Không dùng startsWith, includes hoặc endsWith lỏng lẻo để so hostname.

### Kiểm tra Host và forwarded metadata

Không tạo absolute redirect bằng cách ghép request Host hoặc X-Forwarded-Host tùy ý. Chỉ tin forwarded metadata từ proxy được cấu hình; edge phải xóa hoặc ghi đè giá trị client tự gửi. Host phải được kiểm tra theo allowlist trước khi dùng để tạo URL tuyệt đối.

## 6. Content-Disposition và filename

Filename do client upload có thể chứa quote, backslash, CR/LF, path segment hoặc Unicode control. Không ghép raw filename vào Content-Disposition:

~~~javascript
// Không an toàn
response.setHeader(
  "Content-Disposition",
  'attachment; filename="' + request.query.filename + '"'
);
~~~

Dùng metadata đã kiểm tra và thư viện header builder hỗ trợ filename/filename*:

~~~javascript
const displayName = validateDisplayName(fileRecord.displayName);
const disposition = contentDisposition(displayName, {
  type: "attachment",
  fallback: buildAsciiFallback(displayName)
});

response.setHeader("Content-Disposition", disposition);
~~~

Tên hàm minh họa cho thư viện phù hợp. Hãy kiểm tra package/version thực tế có xử lý quote, backslash, Unicode và RFC 8187 hay không. Filename chỉ là tên gợi ý cho browser; không phải storage path. Storage key phải do server tạo.

Với file không tin cậy, attachment thường là mặc định. Chỉ dùng inline theo MIME allowlist và isolation phù hợp. Đặt Content-Type do server xác định và X-Content-Type-Options: nosniff khi thích hợp.

## 7. Set-Cookie và authentication header

Không phản chiếu Cookie hoặc Authorization request header vào response. Không copy nguyên Set-Cookie từ input hoặc dependency response nếu chưa có policy.

Cookie session nên được tạo bởi server với:

- Giá trị session ID/token do server tạo, không nhận từ query/body.
- Secure và HttpOnly theo yêu cầu.
- SameSite được chọn theo flow.
- Domain/Path tối thiểu cần thiết, ưu tiên host-only khi phù hợp.
- Max-Age/Expires và rotation/revocation theo policy.
- Prefix __Host- hoặc __Secure- nếu thỏa điều kiện tương ứng.

Dùng cookie API/framework để serialize. Không nối chuỗi cookie bằng raw input. Nếu response cần nhiều cookie, giữ từng Set-Cookie field riêng; không gộp bằng dấu phẩy như header list thông thường.

WWW-Authenticate và các header authentication khác cũng phải được tạo từ scheme/challenge đã định nghĩa, không đưa error message hoặc credential vào header.

## 8. CORS và header phụ thuộc request Origin

Không phản chiếu request Origin một cách vô điều kiện vào Access-Control-Allow-Origin:

~~~javascript
// Không an toàn
response.setHeader(
  "Access-Control-Allow-Origin",
  request.headers.origin
);
response.setHeader("Access-Control-Allow-Credentials", "true");
~~~

Hãy parse Origin và so sánh với exact allowlist gồm scheme, host và port. Chỉ trả origin đã được chấp nhận; credentialed CORS không dùng wildcard. Nếu response thay đổi theo Origin, merge Vary: Origin thay vì ghi đè Vary đã có.

CORS không phải authentication, authorization hoặc CSRF protection. Một request có thể được gửi dù browser không cho JavaScript đọc response; API vẫn phải kiểm tra actor và quyền trên resource.

## 9. Error response không được echo raw input

Error response nên mô tả lỗi ở mức client cần để sửa request hoặc xử lý tình huống. Nó không phải bản sao của request hay exception nội bộ.

Không làm:

~~~javascript
// Không an toàn: raw value có thể chứa markup, secret hoặc dữ liệu riêng tư
response.status(400).send(
  "Invalid value: " + request.body.value
);
~~~

Không trả nguyên:

- Password, token, OTP hoặc cookie.
- Request body hoặc header map.
- SQL query, bind values, database error detail.
- Stack trace, source path, hostname nội bộ hoặc connection string.
- Exception message từ dependency chưa được phân loại.
- File path hoặc storage key nội bộ.
- Raw URL có signed query hoặc reset token.

### Dùng error code ổn định

Ánh xạ lỗi nội bộ sang status và error code do server định nghĩa:

~~~javascript
const publicErrors = new Map([
  ["INVALID_EMAIL", {
    status: 400,
    code: "invalid_request",
    detail: "Email không đúng định dạng."
  }],
  ["ORDER_NOT_FOUND", {
    status: 404,
    code: "not_found",
    detail: "Không tìm thấy tài nguyên."
  }],
  ["DEPENDENCY_TIMEOUT", {
    status: 503,
    code: "service_unavailable",
    detail: "Dịch vụ tạm thời không khả dụng."
  }]
]);

function sendPublicError(response, internalCode, requestId) {
  const error = publicErrors.get(internalCode) || {
    status: 500,
    code: "internal_error",
    detail: "Đã xảy ra lỗi. Vui lòng thử lại sau."
  };

  response.status(error.status).type("application/problem+json").json({
    type: "about:blank",
    title: error.code,
    status: error.status,
    detail: error.detail,
    instance: requestId
  });
}
~~~

Đây là ví dụ theo ý tưởng Problem Details (RFC 9457). API có thể dùng contract khác, nhưng field phải được tạo từ mapping đã kiểm soát. requestId nên do server tạo hoặc đã được kiểm tra theo grammar; không dùng raw header của client làm instance.

Không gửi exception.message làm detail chỉ vì nó tiện. Một exception có thể chứa input, URL, SQL hoặc credential.

### Trả validation error an toàn

Client có thể cần biết field nào sai. Trả field path và code được định nghĩa, không trả raw value:

~~~json
{
  "error": "invalid_request",
  "details": [
    {
      "field": "quantity",
      "code": "out_of_range"
    }
  ],
  "requestId": "req_7f31a2c9"
}
~~~

Field name nên đến từ schema hoặc enum do server định nghĩa. Không đưa tên property tùy ý từ payload vào response nếu nó có thể chứa ký tự điều khiển hoặc thông tin nhạy cảm. Không echo giá trị bị từ chối.

## 10. Serialize error body theo context

Error body có thể được gửi dưới dạng JSON, HTML hoặc text. Mỗi representation cần serializer đúng:

| Response context | Cách tạo |
|---|---|
| JSON | Dùng JSON serializer/framework; không nối chuỗi JSON thủ công |
| HTML error page | Template auto-escaping hoặc text API; không render raw exception/input |
| Plain text | Giới hạn độ dài và loại control character theo contract |
| URL/redirect | Parse, validate destination và serialize URL |
| HTTP header | Header builder/API; tên cố định, giá trị theo grammar |

Nếu response là JSON, ký tự như quote và newline phải được serializer xử lý. JSON serialization không làm một string an toàn nếu client sau đó đưa nó vào innerHTML. Context cuối cùng mới quyết định cách sử dụng.

Nếu error page là HTML, encode từng field theo HTML context. Không chèn raw JSON hoặc exception vào script block. Tránh trả stack trace trong production; lưu chi tiết nội bộ trong hệ thống observability đã redacted.

### Content-Type và status

- Đặt Content-Type chính xác với representation.
- Dùng charset UTF-8 khi phù hợp.
- Status code phản ánh loại lỗi mà không tiết lộ implementation detail.
- Không trả 200 với body báo lỗi nếu API contract yêu cầu status lỗi.
- Không gửi body nhạy cảm trong 4xx/5xx.
- Không để framework default error page hiển thị stack trace hoặc environment variable trên production.

## 11. Phân biệt lỗi client, lỗi nghiệp vụ và lỗi hệ thống

Không phải mọi exception đều nên trở thành response 400. Ánh xạ lỗi có chủ đích:

| Nhóm | Ví dụ | Response công khai |
|---|---|---|
| Syntax/schema | JSON malformed, field sai type | 400 hoặc 422 theo API contract |
| Authentication | Session/token không hợp lệ | 401 với challenge phù hợp |
| Authorization | Actor không có quyền | 403 hoặc 404 theo policy |
| Resource | Không tồn tại hoặc đã xóa | 404 |
| Conflict | Trạng thái không cho phép thao tác | 409 |
| Rate/size limit | Quá nhiều request hoặc body quá lớn | 429 hoặc 413 |
| Dependency/internal | Database timeout, unexpected exception | 503 hoặc 500 với thông điệp tổng quát |

Không trả mã lỗi nội bộ, SQLSTATE hoặc tên class exception làm public code. Giữ public error code ổn định để client xử lý, và correlation ID để đội vận hành tra cứu chi tiết nội bộ.

## 12. Logging nội bộ không có nghĩa là log raw error

Server vẫn cần điều tra sự cố, nhưng log nội bộ phải theo allowlist:

~~~javascript
logger.error({
  event: "http.request.failed",
  requestId: serverGeneratedRequestId,
  route: request.routeTemplate,
  errorCode: classifiedError.code,
  errorClass: safeErrorClass(error),
  statusCode: publicStatus
});
~~~

Không log raw request, Authorization, Cookie, password, token, toàn bộ exception hoặc SQL parameters. Nếu cần stack trace, lưu trong hệ thống hạn chế quyền và áp dụng redaction/retention. Không gửi exception nguyên bản qua alert/chat/email rộng quyền.

Không dùng raw user input làm log level, event name hoặc correlation ID. Nếu cần liên kết request, tạo ID ngẫu nhiên phía server; không phản chiếu secret hoặc chuỗi dài do client điều khiển.

## 13. Framework và proxy behavior

Framework thường có API bảo vệ header và serializer, nhưng ứng dụng vẫn có thể bypass bằng cách:

- Ghi trực tiếp raw response bytes/socket.
- Tạo header block bằng nối chuỗi.
- Dùng helper redirect với URL không validate.
- Gọi setHeader nhiều lần theo các nhánh code khác nhau.
- Ghi đè header đã được security middleware đặt.
- Chuyển raw exception sang default error handler.
- Để proxy thêm header từ request hoặc response tùy cấu hình.

Review toàn bộ response path, không chỉ handler chính. Kiểm tra cả 2xx, redirect, validation error, authentication error và 5xx.

### Header duplication và nhiều giá trị

Không phải header nào cũng có thể gộp tùy ý:

- Set-Cookie thường cần nhiều field riêng biệt.
- Vary là list có thể merge token.
- Content-Length, Content-Type và Location cần một giá trị nhất quán theo response.
- CSP/CORS/security header trùng lặp có thể tạo behavior khác nhau giữa browser và proxy.

Dùng API framework phù hợp từng header. Không tự gộp Set-Cookie bằng dấu phẩy. Kiểm tra response cuối sau reverse proxy/CDN, không chỉ object response trong unit test.

### HTTP/1.1 và HTTP/2/3

HTTP/2 và HTTP/3 không dùng cùng wire framing như HTTP/1.1, nhưng ứng dụng vẫn phải ngăn control character và giá trị header không hợp lệ. Gateway có thể chuyển đổi giữa protocol; lỗi ở tầng app hoặc adapter vẫn có thể tạo vấn đề ở tầng chuyển đổi. Test trên protocol và edge thực tế mà sản phẩm hỗ trợ.

## 14. Kiểm thử header injection và error reflection

Test cần quan sát response cuối, không chỉ kiểm tra helper đã được gọi.

### Test input/header

- CR và LF trong query, path, filename và request header.
- NUL và control character khác.
- Quote, backslash, delimiter và Unicode control.
- Giá trị rỗng, rất dài và vượt giới hạn.
- Duplicate header hoặc header value malformed.
- Origin không nằm trong CORS allowlist.
- Host và X-Forwarded-Host giả.
- Redirect target protocol-relative, userinfo hoặc host gần giống domain tin cậy.
- Filename chứa path separator hoặc dot segment.

### Test error body

- Validation failure không echo raw value.
- Exception từ database/HTTP client không lộ message, SQL hoặc URL.
- 500 response không có stack trace, source path hoặc environment variable.
- HTML error page không tạo element/script từ input.
- JSON error body parse được và không có dữ liệu nhạy cảm.
- Error code/status mapping ổn định.
- Request ID do server tạo và không chứa token.
- Log nội bộ không ghi secret hoặc raw payload.

### Tiêu chí PASS

- Header name luôn do server định nghĩa.
- Không có CR/LF/control character ngoài policy trong header value.
- Input không thể tạo header mới hoặc ghi đè security header.
- Location chỉ trỏ tới destination đã được phép.
- Content-Disposition dùng filename đã kiểm tra và serializer chuẩn.
- CORS chỉ phản hồi exact allowlist origin.
- Error body chỉ chứa public error code/detail đã định nghĩa.
- Không có stack trace, SQL, path nội bộ, credential hoặc raw payload trong response production.
- Proxy/CDN/browser nhận cùng policy dự kiến.
- Error logging có redaction và correlation ID an toàn.

### Kiểm tra response thô

Trong môi trường test, capture status line, response headers và body sau proxy. Xác minh không có field header bất ngờ, duplicate gây mâu thuẫn hoặc response body chứa raw input. Với browser E2E, kiểm tra DOM, navigation và console/network behavior. Curl có thể hỗ trợ xem header nhưng không thay thế browser test cho XSS hoặc redirect behavior.

## 15. Ví dụ error handler tổng hợp

~~~javascript
function mapError(error) {
  if (error instanceof InvalidRequestError) {
    return {
      status: 400,
      code: "invalid_request",
      detail: "Request không hợp lệ."
    };
  }

  if (error instanceof AuthenticationError) {
    return {
      status: 401,
      code: "unauthorized",
      detail: "Cần xác thực để thực hiện yêu cầu."
    };
  }

  if (error instanceof AuthorizationError) {
    return {
      status: 403,
      code: "forbidden",
      detail: "Bạn không có quyền thực hiện thao tác này."
    };
  }

  return {
    status: 500,
    code: "internal_error",
    detail: "Đã xảy ra lỗi. Vui lòng thử lại sau."
  };
}

function errorHandler(error, request, response) {
  const requestId = createServerRequestId();
  const publicError = mapError(error);

  logger.error({
    event: "http.request.failed",
    requestId,
    route: request.routeTemplate,
    errorCode: publicError.code,
    errorClass: safeErrorClass(error)
  });

  response
    .status(publicError.status)
    .type("application/problem+json")
    .json({
      type: "about:blank",
      title: publicError.code,
      status: publicError.status,
      detail: publicError.detail,
      instance: requestId
    });
}
~~~

Đây là pseudocode. Trong framework thực tế, middleware error handler phải tránh gửi response hai lần, không chạy sau khi headers đã commit và không làm lộ exception nếu serialization lỗi. Nếu stream đã bắt đầu, đóng stream an toàn và ghi error metadata đã redacted; không cố ghi thêm một error response vào body đang truyền.

## 16. Lỗi thường gặp và cách sửa

| Lỗi | Vì sao nguy hiểm | Cách xử lý |
|---|---|---|
| Phản chiếu query vào custom header | Input có thể phá header grammar hoặc tạo kênh rò dữ liệu | Header cố định; value server-generated/allowlist |
| Dùng request ID do client gửi trực tiếp | Có thể chứa control character hoặc secret | Tạo ID phía server hoặc validate grammar hẹp |
| Nối filename vào Content-Disposition | CR/LF/quote có thể phá header | Validate display name và dùng RFC-aware builder |
| Redirect theo raw returnUrl | Open redirect và phishing | Route key/path nội bộ hoặc exact URL allowlist |
| Echo exception.message | Lộ SQL, URL, path, credential và implementation detail | Map lỗi nội bộ sang public error code |
| Trả stack trace trong production | Lộ source path, dependency và cấu hình | Generic error response; log nội bộ redacted |
| Nối raw input vào HTML error page | XSS hoặc markup injection | Template auto-escape/text API |
| Tự nối JSON string | Quote/newline có thể phá JSON | Dùng JSON serializer |
| Dùng JSON encoding rồi đưa vào innerHTML | JSON không phải HTML sanitizer | Encode theo sink cuối cùng |
| Tin framework tự chặn mọi lỗi header | Adapter/proxy hoặc raw socket path có thể bypass | Policy validation và test response cuối |
| Ghi đè CSP/CORS/Cache-Control ở handler | Mất security policy đã đặt | Centralized header policy và review call sites |
| Gộp nhiều Set-Cookie bằng dấu phẩy | Làm sai semantics cookie | Dùng API hỗ trợ nhiều Set-Cookie field |
| Log raw exception để debug | Tạo thêm nơi lưu secret/payload | Structured allowlist log và restricted trace |

## 17. Checklist thiết kế và code review

- [ ] Không dùng raw request input làm header name.
- [ ] Header name và security policy được định nghĩa cố định ở server.
- [ ] Header value được tạo/validate theo grammar cụ thể; CR/LF và control character bị từ chối.
- [ ] Không tự nối raw header block hoặc ghi trực tiếp vào socket.
- [ ] Request ID/correlation ID do server tạo hoặc được validate theo grammar hẹp.
- [ ] Location chỉ nhận route key/path nội bộ hoặc URL qua exact allowlist.
- [ ] Host và forwarded metadata chỉ được tin từ proxy đã cấu hình.
- [ ] Content-Disposition dùng filename đã kiểm tra và header builder hỗ trợ Unicode/RFC 8187.
- [ ] Set-Cookie được tạo bằng cookie API; không phản chiếu Cookie/Authorization và không gộp sai nhiều cookie.
- [ ] Access-Control-Allow-Origin chỉ phản hồi exact allowlist; không echo Origin tùy ý.
- [ ] Error handler ánh xạ exception sang status/error code/detail công khai ổn định.
- [ ] Không trả raw input, exception.message, stack trace, SQL, path nội bộ hoặc secret.
- [ ] JSON error dùng serializer; HTML error dùng auto-escaping/text API.
- [ ] Field validation error lấy từ schema/enum, không echo raw rejected value.
- [ ] Content-Type, charset và cache policy đúng với error representation.
- [ ] Logging nội bộ dùng allowlist, redaction và request ID an toàn.
- [ ] Test CR/LF, control, long value, duplicate header, redirect, filename và error disclosure.
- [ ] Capture response sau proxy/CDN và chạy browser test cho DOM/navigation.
- [ ] Header policy không bị route/middleware khác ghi đè.
- [ ] Có regression test cho mọi lỗi header/error reflection đã phát hiện.

## Kết luận

Không phản chiếu input vào response header hoặc error body một cách tùy tiện. Giữ header name cố định, tạo value từ allowlist hoặc validator theo đúng grammar, dùng framework/header builder để serialize và kiểm tra response sau proxy. Với lỗi, ánh xạ exception nội bộ sang status và error code công khai; không trả raw input, stack trace, SQL, path hoặc secret. Nếu cần hiển thị dữ liệu, serialize theo context cuối cùng: JSON bằng JSON serializer, HTML bằng auto-escaping, URL bằng parser/policy và header bằng API chuyên dụng. Kết hợp regression test cho CR/LF, redirect, filename, error body và browser behavior để giữ ranh giới dữ liệu trong mọi response.
