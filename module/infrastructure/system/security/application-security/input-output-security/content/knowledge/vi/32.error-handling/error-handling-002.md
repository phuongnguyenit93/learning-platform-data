# Log chi tiết ở server nhưng đã khử nhạy cảm

Log giúp đội vận hành và phát triển hiểu điều gì đã xảy ra khi request hoặc job thất bại. Một log hữu ích cần đủ chi tiết để truy vết luồng xử lý, xác định component và phân loại lỗi. Nhưng request, response, exception và dữ liệu từ hệ thống ngoài có thể chứa mật khẩu, token, cookie, thông tin cá nhân hoặc nội dung người dùng. Ghi nguyên dữ liệu đó vào log biến hệ thống quan sát thành một nơi lưu trữ bí mật mới, có thể bị truy cập rộng hơn database nghiệp vụ.

Trong phạm vi SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY, bài học thuộc chương **Error handling** và tập trung vào cách ghi log chi tiết ở server sau khi đã loại bỏ hoặc biến đổi dữ liệu nhạy cảm. Nguyên tắc là ghi sự kiện có cấu trúc, chọn field theo allowlist, redaction trước khi dữ liệu rời khỏi process, giới hạn kích thước và thời gian lưu, đồng thời giữ error response gửi client ở mức an toàn. Structured logging không tự động khử nhạy cảm; JSON serialization cũng không thay thế redaction.

## 1. Log cần trả lời câu hỏi vận hành nào?

Trước khi ghi một field, xác định nó giúp trả lời câu hỏi nào:

- Request hoặc job nào thất bại?
- Lỗi xảy ra ở service, route, component hay processing stage nào?
- Lỗi thuộc nhóm validation, authorization, dependency, timeout hay bug nội bộ?
- Phiên bản ứng dụng, schema hoặc dependency nào đang chạy?
- Lỗi xảy ra vào thời điểm nào, kéo dài bao lâu và có được retry không?
- Có bao nhiêu request bị ảnh hưởng và có dấu hiệu tăng bất thường không?
- Có thể liên kết log với trace hoặc event liên quan mà không cần ghi dữ liệu bí mật không?

Một event log thường chỉ cần timestamp, severity, event name, service, environment, version, request/correlation ID, route template, status/error code, duration và một số thuộc tính đã chọn. Phần lớn trường hợp không cần lưu toàn bộ request body, response body, cookie, authorization header hoặc mọi biến trong scope.

Log chi tiết không có nghĩa là ghi càng nhiều dữ liệu càng tốt. Chi tiết có giá trị là metadata giúp phân tích nguyên nhân; payload thô thường làm tăng rủi ro và chi phí mà không cải thiện đáng kể khả năng điều tra.

## 2. Phân loại dữ liệu trước khi ghi

Thiết lập quy tắc phân loại dùng chung cho application log, audit log, trace, metric label và error report:

| Nhóm dữ liệu | Ví dụ | Cách xử lý trong log thông thường |
|---|---|---|
| Bí mật xác thực | Password, access token, refresh token, API key, private key | Không ghi; loại bỏ trước logger. |
| Session/cookie | Cookie header, session ID, CSRF token | Không ghi giá trị; dùng request ID hoặc định danh giả danh riêng nếu thật sự cần tương quan. |
| Thông tin cá nhân | Email, số điện thoại, địa chỉ, tên, ngày sinh | Không ghi nếu không cần; mask hoặc pseudonymize theo mục đích được duyệt. |
| Dữ liệu tài chính | Số thẻ, tài khoản, giao dịch, thông tin thanh toán | Không ghi dữ liệu đầy đủ; chỉ giữ trạng thái, loại lỗi hoặc phần cuối đã được policy cho phép. |
| Dữ liệu nghiệp vụ nhạy cảm | Nội dung tài liệu, comment riêng tư, hồ sơ khách hàng | Ghi object ID và trạng thái; không ghi nội dung thô. |
| Hạ tầng nội bộ | Absolute path, hostname nội bộ, connection string, topology | Chỉ ghi khi cần cho vận hành và giới hạn quyền truy cập. |
| Dữ liệu kỹ thuật ít nhạy cảm | HTTP method, route template, status code, duration, error code | Có thể ghi theo schema và giới hạn rõ. |
| Input không tin cậy | Query, header, filename, message field, user agent | Chọn field cần thiết, giới hạn độ dài, chuẩn hóa và escape theo log sink. |

Phân loại phải xét cả dữ liệu được lồng trong object hoặc xuất hiện trong exception message. Một field có tên innocuous như details, metadata hoặc context vẫn có thể chứa token hay payload nhạy cảm. Không dựa vào tên field để mặc định nó an toàn.

### 2.1. Allowlist tốt hơn denylist

Thiết kế event bằng danh sách field được phép ghi. Ví dụ, event request thất bại có thể gồm request ID, route template, method, status code, duration và error code. Nếu logger nhận cả request object rồi cố xóa một vài field nhạy cảm, một field mới được thêm trong framework có thể lọt vào log mà không ai nhận ra.

Denylist vẫn hữu ích như lớp bảo vệ bổ sung, nhưng không nên là cơ chế duy nhất. Hãy bắt đầu từ object log được tạo có chủ đích:

- Chỉ chọn các field có mục đích vận hành rõ ràng.
- Không serialize toàn bộ request, response, user object hoặc database entity.
- Không trải rộng object bằng toán tử spread nếu object nguồn có thể chứa field bí mật.
- Không ghi toàn bộ exception object từ thư viện ngoài khi chưa biết serializer sẽ lấy field nào.
- Khi schema event thay đổi, review phân loại dữ liệu và cập nhật test.

## 3. Redaction, masking và pseudonymization

Các cách xử lý dữ liệu khác nhau và không nên dùng lẫn tên:

- **Redaction:** loại bỏ hoàn toàn một giá trị khỏi log hoặc thay bằng marker như [REDACTED].
- **Masking:** chỉ hiển thị một phần đã được policy cho phép, ví dụ bốn ký tự cuối của một mã.
- **Pseudonymization:** thay giá trị định danh bằng token hoặc HMAC ổn định để có thể tương quan mà không ghi giá trị gốc.
- **Aggregation:** ghi số lượng, tỷ lệ hoặc nhóm thay vì từng giá trị cá nhân.

Ví dụ, để điều tra lỗi đăng nhập, thường chỉ cần kết quả thành công/thất bại, lý do phân loại, tenant đã được giả danh và request ID. Không cần ghi password, token hoặc toàn bộ email. Nếu cần biết nhiều lần thất bại có liên quan cùng một account, có thể dùng HMAC với secret riêng cho logging, thay vì hash không khóa dễ bị dò từ không gian email nhỏ.

Không dùng masking để hợp thức hóa việc ghi dữ liệu mà policy yêu cầu cấm. Một phần token vẫn có thể nhạy cảm; một số định danh bị mask vẫn có thể nhận diện người dùng khi kết hợp với dữ liệu khác. Xác định mục đích, khả năng tái nhận diện, quyền truy cập và thời gian lưu trước khi dùng pseudonymization.

## 4. Khử nhạy cảm trước khi ghi ra sink

Redaction nên xảy ra trong ứng dụng trước khi log event được chuyển tới stdout, file, collector, message broker hoặc dịch vụ bên ngoài. Nếu chỉ redaction ở dashboard, dữ liệu thô đã tồn tại trong log store hoặc pipeline trung gian.

Một pipeline an toàn:

~~~text
Request / event / exception
          |
          v
  Chọn field theo allowlist
          |
          v
  Phân loại và redaction
          |
          v
  Giới hạn độ dài / chuẩn hóa
          |
          v
  Structured logger + serializer
          |
          v
  Collector / log storage / SIEM
          |
          v
  Kiểm soát quyền, retention và audit
~~~

Mỗi tầng downstream vẫn cần bảo vệ riêng vì log có thể được forward, transform hoặc export sang hệ thống khác. Nhưng đừng gửi dữ liệu nhạy cảm thô ra khỏi process với giả định collector sẽ tự xóa.

### 4.1. Ví dụ Node.js với structured logging

Ví dụ dùng Pino để ghi event được tạo từ allowlist:

~~~js
import pino from "pino";

const logger = pino({
  redact: {
    paths: [
      "req.headers.authorization",
      "req.headers.cookie",
      "password",
      "accessToken",
      "refreshToken",
      "apiKey"
    ],
    censor: "[REDACTED]"
  }
});

function logRequestFailure(req, error, durationMs) {
  logger.error({
    event: "request_failed",
    requestId: req.id,
    method: req.method,
    route: req.route?.path ?? "unmatched",
    statusCode: 500,
    durationMs,
    errorCode: safeErrorCode(error)
  }, "Request failed");
}
~~~

Ví dụ này chủ động chỉ ghi một số field. Cấu hình redact là lớp dự phòng nếu một object có đường dẫn nhạy cảm lọt vào logger; nó không thay thế allowlist và không thể nhận diện mọi secret nằm trong chuỗi tự do. route nên là route template, không phải raw URL có query string. safeErrorCode phải trả mã ổn định do ứng dụng kiểm soát, không lấy nguyên message từ exception.

Không truyền req nguyên vẹn vào logger chỉ vì cấu hình redact có một vài path. Framework có thể bổ sung field mới hoặc body/query có thể nằm ở vị trí khác. Hãy xây event object rõ ràng tại call site.

### 4.2. Python: dùng field được chọn và filter

~~~python
import logging

logger = logging.getLogger("application")

def log_payment_failure(request_id, operation, error_code, duration_ms):
    logger.error(
        "operation_failed",
        extra={
            "event": "payment_operation_failed",
            "request_id": request_id,
            "operation": operation,
            "error_code": error_code,
            "duration_ms": duration_ms,
        },
    )
~~~

Đoạn code chỉ ghi metadata đã chọn; formatter/handler cần serialize các field thành structured event và áp dụng redaction/size limit theo policy. Không dùng logger.exception để tự động ghi exception có thể chứa request data, SQL, token hoặc absolute path nếu chưa kiểm tra serializer và filter. Khi cần stack trace, tạo một representation đã kiểm soát và gửi vào sink có quyền phù hợp.

### 4.3. Không dựa hoàn toàn vào logger redaction

Redaction theo path thường không thể phát hiện secret trong mọi chuỗi tự do. Ví dụ token có thể xuất hiện trong exception message, URL query, SQL diagnostic, body snippet hoặc output từ process. Một secret có thể được mã hóa, đổi tên hoặc lồng sâu ngoài các path đã cấu hình.

Vì vậy:

1. Không đưa dữ liệu bí mật vào object log từ đầu.
2. Dùng event schema allowlist.
3. Redact các field nhạy cảm đã biết như lớp bảo vệ thứ hai.
4. Kiểm tra error serializer và transport formatter.
5. Test cả log phát ra từ framework, middleware, SDK và dependency.

## 5. Ghi exception chi tiết nhưng an toàn

Exception thường là nơi chứa thông tin hữu ích cho debugging, nhưng message có thể bao gồm input, SQL, URL có token, tên file, connection string hoặc dữ liệu từ hệ thống ngoài. Stack trace có thể để lộ đường dẫn nội bộ, tên package, query fragment hoặc giá trị nằm trong call stack.

Một event lỗi nên ưu tiên:

- Error class/type đã được chuẩn hóa.
- Error code ổn định của ứng dụng hoặc dependency.
- Processing stage và operation.
- Retryable hay permanent classification.
- Request/correlation ID.
- Component/service version.
- Stack trace đã được kiểm tra và chỉ gửi đến log store có quyền phù hợp khi thật sự cần.

Không trả stack trace hoặc exception message nguyên văn cho client. Client thường chỉ cần error code, thông điệp chung, request ID và hướng xử lý phù hợp. Chi tiết kỹ thuật được giữ trong server log đã kiểm soát.

### 5.1. Ví dụ chuyển exception thành safe error event

~~~js
function safeErrorCode(error) {
  if (error?.code === "DEPENDENCY_TIMEOUT") {
    return "DEPENDENCY_TIMEOUT";
  }
  if (error?.code === "VALIDATION_FAILED") {
    return "VALIDATION_FAILED";
  }
  return "INTERNAL_ERROR";
}

function toSafeErrorEvent(error) {
  return {
    errorType: allowedErrorTypes.has(error?.name)
      ? error.name
      : "UnknownError",
    errorCode: safeErrorCode(error),
    retryable: isKnownTransientError(error)
  };
}
~~~

Ví dụ chỉ đưa ra metadata có schema. Trong hệ thống thực tế, allowedErrorTypes và các hàm phân loại phải được định nghĩa trong ứng dụng. Không thêm error.message vào event một cách mặc định. Nếu cần stack trace để chẩn đoán, ghi riêng sau khi kiểm tra dữ liệu có thể chứa bí mật, giới hạn kích thước và giới hạn người có quyền xem.

### 5.2. Phân tầng log chi tiết

Có thể tách log theo mức độ nhạy cảm và mục đích:

- **Operational log:** event, component, error code, duration và correlation ID; có thể truy cập bởi đội vận hành theo vai trò.
- **Restricted diagnostic log:** stack trace hoặc diagnostic sâu hơn, chỉ khi cần, có quyền truy cập hẹp, retention ngắn và audit.
- **Audit log:** ghi ai thực hiện hành động nào trên resource nào và kết quả; cần tính toàn vẹn và quyền ghi riêng.

Không ghi một bản raw request/response vào restricted log như một lối tắt. Nếu incident response thật sự cần payload, dùng quy trình evidence capture riêng, có phê duyệt, mã hóa, thời hạn và audit; không biến debug logging thành kho dữ liệu bí mật thường trực.

## 6. Không log toàn bộ request, response hoặc header

Một số middleware có chế độ log request/response tự động. Cấu hình mặc định có thể ghi URL, query, header, body, cookie hoặc response. Review từng plugin và tắt capture mặc định nếu không cần.

Các field cần tránh hoặc xử lý đặc biệt:

| Nguồn | Rủi ro | Thay thế an toàn |
|---|---|---|
| Authorization header | Bearer token, Basic credential hoặc API key | Ghi auth scheme, kết quả xác thực và principal ID đã giả danh nếu cần. |
| Cookie / Set-Cookie | Session ID, refresh token và trạng thái đăng nhập | Ghi session event ID hoặc request ID; không ghi cookie value. |
| Query string | Token reset, email, search term hoặc dữ liệu cá nhân | Ghi route template và tên parameter đã chọn; bỏ value nhạy cảm. |
| Request body | Password, payment data, hồ sơ hoặc file content | Ghi schema version, kích thước, field validation code và object ID. |
| Response body | PII, secret hoặc dữ liệu tenant khác | Ghi status, response size và outcome; không capture body mặc định. |
| URL đầy đủ | Query có thể chứa secret; path có thể chứa ID nhạy cảm | Ghi route template hoặc URL đã loại query/fragment và định danh trực tiếp. |
| User-Agent / Referer | Chuỗi tùy ý, URL có dữ liệu nhạy cảm | Giới hạn độ dài, parse/normalize và chỉ ghi nếu có mục đích. |
| SQL/connection error | Query, bind value, hostname và credential | Ghi operation, database error code và query fingerprint đã kiểm soát. |

Nếu cần debug payload, tạo một cơ chế tạm thời có scope hẹp: chọn tenant/request cụ thể, loại bỏ field nhạy cảm theo schema, giới hạn bytes, có thời hạn tự hết hiệu lực và audit người bật/tắt. Không bật body logging toàn hệ thống trong production để tìm một lỗi cục bộ.

## 7. Chống log injection và giữ cấu trúc event

Input không tin cậy có thể chứa CR, LF, tab, control character hoặc chuỗi giả mạo severity/timestamp. Nếu nối input vào log line dạng text, attacker có thể tạo dòng giả, làm sai lệch công cụ phân tích hoặc che giấu dấu vết.

Biện pháp:

- Ưu tiên structured logging với serializer JSON chuẩn.
- Không nối trực tiếp input vào log template hoặc tên field.
- Giới hạn độ dài mọi field do người dùng kiểm soát.
- Chuẩn hóa hoặc escape CR/LF và control character theo format log.
- Dùng event name và severity cố định từ code; không để client chọn level.
- Tránh ghi raw multiline payload; nếu cần, lưu dưới dạng artifact riêng có quyền hạn chế.
- Kiểm tra downstream parser, terminal, SIEM, CSV export và dashboard.

JSON serialization sẽ escape ký tự cần thiết để giữ JSON hợp lệ, nhưng không tự redaction và không đảm bảo mọi hệ thống downstream hiển thị an toàn. Nếu log được export sang HTML, encode theo HTML context; nếu export CSV/Excel, xử lý formula injection; nếu đưa vào terminal, escape control sequence. Mỗi sink có quy tắc riêng.

### 7.1. Giới hạn và chuẩn hóa input log

Với một field như external reference hoặc filename, chỉ ghi khi cần, giới hạn byte/độ dài và chuyển control character thành dạng biểu diễn an toàn. Không trim hoặc xóa tùy tiện nếu điều đó làm mất bằng chứng điều tra; có thể giữ hash hoặc reference đến evidence được lưu riêng.

Không dùng input làm log key hoặc metric label không giới hạn. Một attacker có thể gửi hàng triệu giá trị khác nhau, làm tăng cardinality, chi phí lưu trữ và khiến dashboard khó sử dụng. Dùng tên field cố định và phân loại giá trị thành nhóm đã định nghĩa.

## 8. Correlation ID và trace context

Correlation ID giúp liên kết log giữa gateway, service, queue và worker mà không cần ghi payload. Tốt nhất server tạo request ID ngẫu nhiên cho mỗi request hoặc xác minh định dạng ID từ hệ thống tin cậy trước khi dùng. Không coi một ID do client gửi là bằng chứng danh tính hoặc quyền.

Với distributed tracing:

- Parse traceparent theo định dạng chuẩn và từ chối giá trị malformed.
- Không ghi toàn bộ baggage nếu nó có thể chứa PII hoặc secret.
- Chỉ propagate baggage field đã allowlist và giới hạn kích thước.
- Không dùng trace ID làm authorization key.
- Không đưa user ID/email vào span name hoặc metric label.
- Giữ cùng correlation ID qua message metadata nếu contract và policy cho phép.

Trace attribute cũng là telemetry output và cần cùng data classification với log. Việc dùng OpenTelemetry hoặc tracing SDK không tự động bảo đảm dữ liệu được khử nhạy cảm.

## 9. Redaction trong log pipeline

Redaction tại ứng dụng là lớp đầu tiên. Collector, processor và SIEM có thể áp dụng thêm policy để giảm rủi ro nếu event đến từ service chưa cập nhật. Tuy nhiên, collector chỉ nhận được dữ liệu sau khi nó đã rời process; dữ liệu thô vẫn có thể nằm trong network buffer, spool file hoặc queue.

Thiết kế pipeline:

1. **Application:** allowlist event fields, redact secrets, giới hạn kích thước.
2. **Transport:** TLS, authentication service-to-service và queue/topic riêng.
3. **Collector:** kiểm tra schema, drop field không được phép, áp dụng redaction bổ sung.
4. **Storage:** encryption at rest, phân quyền theo index/tenant và retention.
5. **Search/export:** audit truy vấn, giới hạn export và encode theo output context.
6. **Deletion:** xử lý hết hạn, xóa bản sao, snapshot và archive theo policy.

Không để log collector nhận quyền truy cập database nghiệp vụ chỉ để bổ sung metadata. Không gửi log có secret tới vendor hoặc SaaS telemetry trước khi đánh giá data residency, retention, access và subprocessors.

## 10. Quyền truy cập, retention và integrity

Log có thể chứa thông tin nhạy cảm ngay cả khi đã redaction. Áp dụng:

- Role-based access control theo nhiệm vụ; không cho mọi developer hoặc operator xem mọi index.
- Tách quyền đọc, export, quản trị pipeline và xóa log.
- Audit truy vấn/export đối với log nhạy cảm hoặc restricted diagnostic.
- Mã hóa khi truyền và khi lưu; quản lý key riêng.
- Retention theo mục đích và yêu cầu pháp lý; không lưu vô thời hạn.
- Giới hạn bản sao trong cache, backup, archive và máy cá nhân.
- Bảo vệ tính toàn vẹn của audit/security log bằng quyền ghi append-only hoặc cơ chế chống sửa phù hợp.
- Đồng bộ thời gian và giữ timestamp/timezone rõ ràng.

Không dùng retention dài để bù cho việc thiếu correlation ID hoặc thiếu metadata. Hãy ghi đúng thông tin cần thiết để điều tra và xóa khi hết mục đích lưu.

## 11. Log application, audit log và security event

Ba loại log có thể dùng chung hạ tầng nhưng khác mục đích:

| Loại | Ví dụ | Đặc tính |
|---|---|---|
| Application/operational log | Request thất bại, timeout, job hoàn tất | Hỗ trợ debugging và vận hành; thường có sampling/retention theo volume. |
| Audit log | Ai thay đổi quyền, tải xuống tài liệu hoặc cập nhật cấu hình | Cần actor, action, target, outcome, timestamp và tính toàn vẹn; không phụ thuộc debug level. |
| Security event | Login failure, policy violation, suspicious input hoặc rate limit trigger | Cần phân loại, correlation, cảnh báo và quy trình xử lý. |

Không ghi audit event chỉ bằng cách thêm một dòng debug log có thể bị sampling hoặc tắt theo environment. Những hành động cần audit phải đi qua cơ chế bền vững và có quyền ghi riêng. Ngược lại, không biến application log thành audit trail chính thức nếu thiếu integrity, retention và access control phù hợp.

## 12. Ví dụ event an toàn cho lỗi validation

Một event có cấu trúc có thể trông như sau:

~~~json
{
  "timestamp": "2026-12-12T10:15:30.000Z",
  "severity": "WARN",
  "event": "api_validation_failed",
  "service": "orders-api",
  "environment": "production",
  "request_id": "req_7f2a...",
  "route": "/api/v2/orders",
  "method": "POST",
  "schema_version": "v2",
  "error_code": "INVALID_FIELD",
  "field_path": "items[2].quantity",
  "duration_ms": 14
}
~~~

Event này cho biết endpoint, version, field path và lỗi mà không lưu request body hoặc giá trị người dùng gửi. Trong triển khai, timestamp, service và environment được tạo từ runtime/config tin cậy; request ID phải được xác minh hoặc do server tạo. field_path cần giới hạn và không chứa giá trị field.

Nếu cần phân tích lỗi theo giá trị, cân nhắc ghi nhóm đã phân loại như below_minimum hoặc invalid_format thay vì raw value. Không ghi toàn bộ giá trị chỉ vì nó giúp tái hiện lỗi dễ hơn.

## 13. Ví dụ xử lý exception và phản hồi client

Server có thể ghi diagnostic event đã kiểm soát, đồng thời trả lỗi chung:

~~~js
function handleUnexpectedError(error, req, res, logger) {
  const requestId = req.id;

  logger.error({
    event: "unhandled_request_error",
    requestId,
    route: req.route?.path ?? "unmatched",
    method: req.method,
    errorType: allowedErrorTypes.has(error?.name)
      ? error.name
      : "UnknownError",
    errorCode: safeErrorCode(error)
  }, "Request failed");

  res.status(500).json({
    error: {
      code: "INTERNAL_ERROR",
      message: "Đã xảy ra lỗi. Vui lòng thử lại sau.",
      requestId
    }
  });
}
~~~

Ví dụ không ghi error.message hoặc stack trace vào operational log. Nếu cần stack trace, thêm nó qua một diagnostic path riêng sau khi đã kiểm tra và redaction; chỉ người có quyền mới được xem. Không gửi error.message, SQL, absolute path hoặc dependency response cho client. Request ID giúp người dùng cung cấp thông tin để đội hỗ trợ tìm log tương ứng.

Không để lỗi xảy ra trong chính logger làm che mất lỗi gốc hoặc làm request crash theo cách không kiểm soát. Logging failure cần metric/fallback tối thiểu; fallback không được ghi raw secret ra console.

## 14. Sampling và giới hạn log volume

Sampling có thể giảm chi phí cho event lặp lại hoặc trace thành công, nhưng không được làm mất audit/security event bắt buộc. Quy định:

- Có thể sample request success có volume lớn nếu vẫn giữ metric aggregate.
- Giữ log error theo policy nhưng giới hạn duplicate storm và payload size.
- Không sample ngẫu nhiên audit event bắt buộc.
- Không để attacker tạo log flood bằng cách gửi input lỗi lặp lại.
- Rate limit log theo event class/actor/tenant và có metric cho số event bị drop.
- Khi sampling trace, giữ trace liên quan lỗi hoặc latency cao theo policy.

Không âm thầm drop mọi log khi hệ thống quá tải. Ghi metric về log drop, collector backlog và disk pressure; có fallback vận hành để biết hệ thống quan sát đang suy giảm.

## 15. Kiểm thử redaction và log output

Redaction phải được kiểm thử như một security control. Test cần dùng giá trị giả có dạng token, cookie, password, email, URL query và exception chứa secret marker; xác minh marker không xuất hiện trong bất kỳ output log nào.

| Nhóm | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| Secret fields | Authorization, cookie, password, API key | Không xuất hiện trong log; bị loại bỏ hoặc thay marker. |
| Nested objects | Secret trong object lồng, array hoặc metadata | Redaction đúng; event allowlist không vô tình serialize object thô. |
| Exception | Message/stack chứa token, SQL bind hoặc URL query | Không rò rỉ qua error serializer hoặc fallback logger. |
| URL | Query chứa reset token hoặc email | Chỉ route template hoặc URL đã loại dữ liệu nhạy cảm được ghi. |
| CR/LF | Input chứa newline, tab và control character | Không thể giả mạo event hoặc phá cấu trúc log. |
| Long input | Field rất dài hoặc nhiều field | Bị giới hạn; không tạo log amplification. |
| Unicode | Ký tự điều khiển, bidi và chuỗi bất thường | Hiển thị an toàn trong collector/dashboard/export. |
| Unknown fields | Request có field mới chứa secret | Không tự động xuất hiện nếu schema log dùng allowlist. |
| Trace baggage | Attribute có PII hoặc token | Bị loại bỏ hoặc allowlist theo policy. |
| CSV/HTML export | Log chứa dấu bằng, formula prefix hoặc markup | Output được encode/neutralize theo sink đích. |
| Access control | User không có quyền tìm kiếm restricted log | Bị từ chối và thao tác truy cập được audit. |
| Retention | Event hết hạn trong index, archive và backup theo policy | Dữ liệu được xóa hoặc hết khả năng truy cập đúng lịch. |
| Log outage | Collector unavailable hoặc disk gần đầy | Có metric/alert; fallback không ghi raw secret. |

Test nên kiểm tra output thực tế sau formatter, transport và collector, không chỉ gọi một hàm redact riêng. Với từng framework/SDK, thêm regression test khi nâng phiên bản vì serializer có thể thay đổi field được xuất ra.

## 16. Những lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Log toàn bộ request/response | Lộ token, PII và payload nghiệp vụ. | Tạo event từ allowlist field. |
| Chỉ redact ở dashboard | Dữ liệu thô đã được gửi và lưu trong pipeline. | Redact trong application trước sink đầu tiên. |
| Tin JSON logging tự khử secret | JSON chỉ serialize; không xóa dữ liệu nhạy cảm. | Kết hợp allowlist và redaction. |
| Ghi exception object nguyên vẹn | Message/stack có thể chứa input, SQL hoặc credential. | Chuyển thành safe error event; stack riêng có kiểm soát. |
| Dùng regex chung để tìm mọi token | Có thể bỏ sót format mới hoặc xóa nhầm dữ liệu hữu ích. | Không đưa secret vào event; schema và allowlist là lớp chính. |
| Ghi raw URL | Query/fragment có thể chứa token hoặc PII. | Ghi route template và parameter metadata đã chọn. |
| Nối input vào log text | CR/LF có thể tạo log injection. | Structured logging, giới hạn và escape theo sink. |
| Dùng user input làm metric label | Cardinality và chi phí tăng không giới hạn. | Dùng label enum có tập giá trị hữu hạn. |
| Lưu log vô thời hạn | Tăng rủi ro truy cập trái phép và vi phạm retention. | Đặt retention theo mục đích, xóa bản sao và archive. |
| Bật debug log rộng trong production | Thu thập payload/secret trên diện rộng. | Debug có scope, thời hạn, audit và redaction. |
| Dùng application log thay audit log | Event có thể bị sample, drop hoặc sửa. | Dùng audit pipeline riêng với integrity controls. |

## 17. Checklist thiết kế và review

1. Mỗi event log có mục đích vận hành rõ và schema field allowlist không?
2. Có tránh serialize toàn bộ request, response, user, database entity và exception object không?
3. Password, token, cookie, API key, connection string và dữ liệu cá nhân có bị loại bỏ trước sink đầu tiên không?
4. Redaction có bao phủ field lồng, error serializer, middleware, SDK và fallback logger không?
5. Stack trace có cần thiết, đã được kiểm tra, giới hạn và bảo vệ bằng quyền truy cập riêng chưa?
6. URL có bỏ query/fragment nhạy cảm; header có loại bỏ Authorization/Cookie không?
7. Input không tin cậy có bị giới hạn độ dài và escape để chống log injection không?
8. Structured JSON có được parse đúng ở collector và encode lại theo HTML/CSV/terminal sink không?
9. Correlation ID/trace context có được xác minh và không chứa PII/secret không?
10. Log store có RBAC, encryption, audit search/export và retention/deletion không?
11. Audit event và security event có pipeline phù hợp, không bị debug sampling làm mất không?
12. Có metric/alert cho log drop, log flood, collector outage và DLQ/backlog không?
13. Regression test có kiểm tra secret marker sau formatter, transport và collector không?
14. Có quy trình debug tạm thời với scope, owner, expiry và audit không?

Log chi tiết ở server cần giữ lại thông tin giúp xác định request, component, version, error category và processing stage, đồng thời loại bỏ dữ liệu bí mật trước khi ghi. Hãy tạo event từ allowlist, redaction ở application, giới hạn input và output, bảo vệ log store bằng quyền truy cập/retention phù hợp, và trả lỗi chung cho client kèm request ID. Structured logging giữ event có cấu trúc; nó không tự làm dữ liệu an toàn. Kiểm thử toàn pipeline để chắc chắn secret không lọt qua formatter, collector, export hoặc fallback logger.
