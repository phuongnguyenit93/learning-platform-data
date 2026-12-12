# Structured logging với field type rõ ràng

## Mục tiêu

Structured logging ghi mỗi sự kiện dưới dạng các trường có tên và kiểu dữ liệu xác định, thay vì ghép mọi thông tin vào một chuỗi văn bản tự do. Ví dụ, một sự kiện thanh toán có thể có `event.name` là chuỗi, `severity` là enum, `duration_ms` là số, `success` là boolean và `trace_id` là chuỗi định danh. Cấu trúc ổn định giúp hệ thống tìm kiếm, lọc, cảnh báo và tương quan sự kiện chính xác hơn.

Log vẫn là một output sink. Giá trị trong log có thể đến từ request, service khác, database hoặc người dùng cuối. Nếu field không có giới hạn, kiểu dữ liệu thay đổi tùy request, hoặc log được render như HTML mà không encode, hệ thống có thể gặp log injection, rò rỉ bí mật, lỗi truy vấn và chi phí lưu trữ lớn.

Sau bài học này, bạn có thể:

- Thiết kế event schema với tên field ổn định và kiểu dữ liệu rõ ràng.
- Phân biệt structured logging với việc chỉ ghi chuỗi JSON hoặc nối chuỗi thông điệp.
- Chọn kiểu phù hợp cho timestamp, duration, ID, số tiền, severity và trạng thái.
- Xác thực, giới hạn và redact dữ liệu trước khi ghi log.
- Duy trì schema version và tính tương thích giữa producer, collector và log backend.
- Bảo vệ log khỏi injection và xử lý an toàn khi hiển thị hoặc xuất log.

## 1. Structured logging là gì?

Log dạng văn bản tự do thường gộp nhiều giá trị vào một dòng:

```text
2026-12-12 user 108 paid order 9001 in 143ms success=true
```

Máy đọc phải đoán vị trí và ý nghĩa của từng giá trị. Nếu thông điệp thay đổi theo code hoặc chứa dấu cách, dấu phân cách hay xuống dòng, truy vấn và phân tích log trở nên mong manh.

Structured logging biểu diễn cùng sự kiện bằng các field riêng:

```json
{
  "timestamp": "2026-12-12T12:37:00.143Z",
  "severity": "INFO",
  "event_name": "order.payment.completed",
  "service_name": "checkout-api",
  "order_id": "ord_9001",
  "actor_id": "user_108",
  "duration_ms": 143,
  "success": true
}
```

Mỗi field có tên ổn định, giá trị có kiểu và ý nghĩa được định nghĩa. Hệ thống log có thể lọc `severity = INFO`, nhóm theo `event_name`, tính phân vị `duration_ms` hoặc tìm theo `order_id` mà không cần parse lại câu văn.

Structured logging không chỉ là serialize một chuỗi thành JSON. Nếu ứng dụng ghi một field `message` duy nhất chứa mọi giá trị đã nối chuỗi, dữ liệu vẫn thiếu cấu trúc. Mục tiêu là giữ các thuộc tính quan trọng thành field độc lập và có schema.

## 2. Thiết kế event schema trước khi ghi log

Một event schema nên xác định:

- Tên sự kiện và ý nghĩa nghiệp vụ.
- Danh sách field bắt buộc và tùy chọn.
- Kiểu dữ liệu, đơn vị đo, định dạng và giới hạn cho từng field.
- Nguồn dữ liệu và mức độ tin cậy.
- Quy tắc che, loại bỏ hoặc pseudonymize dữ liệu nhạy cảm.
- Version và chính sách tương thích khi schema thay đổi.

Ví dụ schema cho một sự kiện API:

| Field | Kiểu | Ý nghĩa và quy tắc |
| --- | --- | --- |
| `timestamp` | timestamp/string theo RFC 3339 UTC | Thời điểm sự kiện; một định dạng nhất quán |
| `severity` | enum/string | Chỉ nhận `DEBUG`, `INFO`, `WARN`, `ERROR` hoặc tập chuẩn đã chọn |
| `event_name` | string/enum | Tên sự kiện cố định, không lấy tùy ý từ request |
| `service_name` | string | Định danh service theo cấu hình triển khai |
| `schema_version` | integer hoặc string version | Phiên bản hợp đồng event |
| `trace_id` | string | Trace identifier theo định dạng đã quy định |
| `request_id` | string | Correlation ID được tạo hoặc xác thực tại biên tin cậy |
| `actor_id` | string/null | ID đã được giảm thiểu dữ liệu; giữ số 0 đầu nếu có ý nghĩa |
| `duration_ms` | number | Thời gian tính bằng millisecond, không phải chuỗi kèm đơn vị |
| `success` | boolean | Kết quả đúng/sai, không dùng chuỗi `"true"` |
| `http_status_code` | integer | Mã HTTP trong miền hợp lệ |
| `error_code` | string/null | Mã lỗi ổn định, không phải exception text tùy ý |

Tên field nên thống nhất giữa các service. Nếu một nơi dùng `duration`, nơi khác dùng `elapsed`, nơi khác dùng `time_ms`, truy vấn tổng hợp phải xử lý nhiều cách đặt tên. Có thể áp dụng OpenTelemetry semantic conventions hoặc một quy ước nội bộ tương thích, nhưng phải ghi rõ quy ước và mapping.

## 3. Chọn kiểu dữ liệu chính xác

### 3.1. Timestamp và duration

Timestamp thể hiện thời điểm tuyệt đối nên lưu theo UTC và định dạng rõ, ví dụ RFC 3339:

```json
{
  "timestamp": "2026-12-12T12:37:00.143Z",
  "duration_ms": 143
}
```

Không ghi duration thành chuỗi tự do như `"143 milliseconds"` nếu hệ thống cần tính toán. Chọn một đơn vị cố định, đặt tên field thể hiện đơn vị (`duration_ms`, `duration_ns`) và không trộn đơn vị trong cùng field.

### 3.2. ID là string khi cần giữ định danh nguyên vẹn

ID không nhất thiết là số đo. Nếu ID có số 0 ở đầu, ký tự chữ, độ dài lớn hoặc không có phép toán số học, lưu dưới dạng string:

```json
{
  "customer_id": "0001842",
  "order_id": "ord_9001"
}
```

Nếu chuyển `0001842` thành số, các số 0 đầu có thể mất. Số nguyên rất lớn cũng có thể vượt độ chính xác của một số runtime JSON/JavaScript. Chỉ dùng kiểu số cho định lượng có miền giá trị và phép toán được xác định.

### 3.3. Boolean, enum và trạng thái

Giá trị đúng/sai nên là boolean thực, không phải chuỗi. Trạng thái có tập hữu hạn nên dùng enum string ổn định, ví dụ `"approved"`, `"rejected"`, `"pending"`. Không dùng câu mô tả tự do làm trạng thái vì thay đổi ngôn ngữ hoặc câu chữ sẽ làm hỏng truy vấn.

Không tự động coi mọi giá trị khác `false` là `true`. Khi parse dữ liệu đầu vào, phải xác thực kiểu chính xác trước khi ghi event.

### 3.4. Tiền tệ và số thập phân

Tránh dùng floating-point cho số tiền nếu sai số nhị phân có thể làm thay đổi ý nghĩa. Có thể ghi số nguyên theo đơn vị nhỏ nhất cùng currency:

```json
{
  "amount_minor": 125050,
  "currency": "VND"
}
```

Hoặc dùng decimal string theo quy ước schema nếu cần độ chính xác thập phân. Phải ghi rõ đơn vị, scale và currency; không ghi `amount: 1250` mà không nói đó là đồng, xu hay đơn vị khác.

### 3.5. Null, field thiếu và field rỗng

Schema cần phân biệt:

- Field không xuất hiện: không có dữ liệu hoặc không áp dụng.
- Field có giá trị `null`: biết field nhưng giá trị không có.
- String rỗng: có giá trị string nhưng độ dài bằng 0.
- Array rỗng: biết danh sách và hiện không có phần tử.

Không thay tất cả trường hợp bằng chuỗi `"null"`, `"N/A"` hoặc `"unknown"`. Các giá trị này gây khó khăn cho truy vấn và có thể làm sai logic phân tích.

## 4. Dùng field cố định thay vì nối chuỗi

Ví dụ không tốt:

```javascript
logger.info(
  "payment for user " + userId +
  " order " + orderId +
  " took " + duration + "ms"
);
```

Thông tin bị gộp trong một chuỗi; người dùng có thể đưa newline hoặc dấu phân cách vào giá trị, làm log khó đọc hoặc giả mạo dòng.

Ví dụ structured logging:

```javascript
logger.info(
  {
    event_name: "order.payment.completed",
    actor_id: validatedUserId,
    order_id: validatedOrderId,
    duration_ms: elapsedMilliseconds,
    success: true
  },
  "Payment completed"
);
```

Đây là ví dụ theo phong cách logger hỗ trợ object fields. Cú pháp cụ thể tùy thư viện. Các field được giữ riêng; message là mô tả cố định, không chứa dữ liệu request đã nối chuỗi.

Không tạo tên field từ input như `logger.info({ [request.query.field]: value })`. Field name phải đến từ schema hoặc code cố định. Nếu cho phép key tùy ý, người gửi có thể ghi đè field như `severity`, `actor_id`, `event_name` hoặc tạo hàng nghìn field gây khó truy vấn và tốn tài nguyên.

## 5. Ví dụ event hoàn chỉnh có field type rõ ràng

Một event API từ chối request có thể có dạng:

```json
{
  "timestamp": "2026-12-12T12:37:00.143Z",
  "severity": "WARN",
  "event_name": "api.request.rejected",
  "schema_version": 1,
  "service_name": "profile-api",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "request_id": "req_01JEV2Y8QX",
  "http_method": "POST",
  "route_template": "/api/profile",
  "http_status_code": 400,
  "error_code": "invalid_display_name",
  "duration_ms": 12,
  "success": false
}
```

Các giá trị như method, route template, status và error code có miền giá trị được xác định. Không ghi raw URL đầy đủ nếu query có thể chứa token hoặc PII; ưu tiên route template và các tham số đã được phê duyệt.

Không ghi toàn bộ request body để tiện debug. Nếu cần biết trường nào sai, ghi tên field và mã validation ổn định, ví dụ `invalid_field: "display_name"`, sau khi giới hạn giá trị và bảo đảm không chứa dữ liệu nhạy cảm.

## 6. Xác thực dữ liệu trước khi ghi log

Structured logging không có nghĩa là đưa mọi object nhận được vào logger. Hãy tạo event từ một schema allowlist:

1. Chọn event name cố định.
2. Chỉ lấy các field cần thiết cho mục đích vận hành hoặc điều tra.
3. Xác thực kiểu và miền giá trị.
4. Giới hạn độ dài string, số phần tử và kích thước object.
5. Redact hoặc pseudonymize dữ liệu nhạy cảm.
6. Serialize bằng thư viện logging/JSON chuẩn.

Ví dụ pseudocode:

```typescript
type RequestRejectedEvent = {
  event_name: "api.request.rejected";
  severity: "WARN" | "ERROR";
  request_id: string;
  route_template: string;
  http_status_code: number;
  error_code: string;
  duration_ms: number;
};

function buildRejectedEvent(input: UntrustedRequestContext): RequestRejectedEvent {
  return {
    event_name: "api.request.rejected",
    severity: input.isServerFailure ? "ERROR" : "WARN",
    request_id: validateOrCreateRequestId(input.requestId),
    route_template: knownRouteTemplate(input.route),
    http_status_code: validateHttpStatus(input.status),
    error_code: allowedErrorCode(input.errorCode),
    duration_ms: clampDuration(input.durationMs)
  };
}
```

Ví dụ là pseudocode: các hàm validation phải từ chối hoặc thay thế giá trị sai theo policy, không chỉ ép kiểu. `route_template` nên lấy từ router hoặc mapping cố định, không lấy raw path có thể chứa ID hoặc secret.

## 7. Bảo vệ dữ liệu nhạy cảm và riêng tư

Log thường được gửi tới hệ thống tập trung, nơi nhiều nhóm vận hành hoặc nhà cung cấp có thể truy cập. Dữ liệu được ghi log có thể tồn tại lâu hơn response gốc và được sao chép sang nhiều hệ thống.

Không ghi trực tiếp:

- Password, OTP, access token, refresh token, API key hoặc private key.
- Cookie phiên, authorization header hoặc secret cấu hình.
- Toàn bộ số thẻ thanh toán, mã bảo mật hoặc thông tin xác thực tài chính.
- Request/response body có PII hoặc dữ liệu sức khỏe nếu không có nhu cầu và quyền rõ ràng.
- Nội dung file, binary payload hoặc dữ liệu lớn không cần cho điều tra.

Thay vào đó:

- Ghi mã lỗi, loại sự kiện, kết quả và ID tương quan cần thiết.
- Che một phần định danh nếu mục đích điều tra cho phép, ví dụ chỉ lưu vài ký tự cuối.
- Dùng pseudonymous ID hoặc token tham chiếu thay cho dữ liệu trực tiếp.
- Áp dụng retention, access control, encryption và audit cho log backend.
- Tách log bảo mật có quyền truy cập hạn chế khỏi log debug thông thường khi cần.

Hash không tự động biến dữ liệu thành vô danh. Giá trị có không gian nhỏ như email hoặc số điện thoại có thể bị dò ngược bằng dictionary nếu hash không có secret. Chỉ dùng pseudonymization theo thiết kế có kiểm soát, và không ghi secret hoặc dữ liệu nhạy cảm chỉ vì đã hash.

## 8. Log injection và xử lý ký tự không tin cậy

Log injection xảy ra khi dữ liệu không tin cậy làm thay đổi cấu trúc hoặc cách diễn giải bản ghi log. Ví dụ, một username chứa CR/LF có thể tạo dòng giả nếu logger ghi plain text mà không encode; ký tự điều khiển có thể làm sai terminal hoặc log viewer.

Structured logger dùng JSON serializer chuẩn thường escape ký tự điều khiển trong string, giúp một event vẫn nằm trong một record JSON hợp lệ. Tuy nhiên, cần xác minh cách logger, collector và exporter xử lý dữ liệu. Không tự nối chuỗi JSON hoặc tự escape bằng một hàm chung.

Các nguyên tắc:

- Giữ field name cố định; không lấy tên field từ request.
- Giới hạn string và loại bỏ hoặc biểu diễn an toàn ký tự điều khiển theo policy.
- Không để input thay đổi severity, event name hoặc service identity.
- Dùng serializer chuẩn và kiểm tra output record hợp lệ.
- Khi xuất log sang terminal, CSV, HTML hoặc hệ thống khác, encode theo đúng sink đích.
- Không cho phép nội dung log được diễn giải như template, SQL hoặc HTML.

Không cần xóa mọi ký tự đặc biệt khỏi mọi field. Với dữ liệu phục vụ điều tra, có thể giữ giá trị đã được giới hạn và serialize đúng cách; điều quan trọng là ngăn nó phá cấu trúc record hoặc gây thực thi ở nơi hiển thị.

## 9. Field type phải ổn định qua producer và collector

Một schema chỉ có ích nếu tất cả producer dùng nhất quán. Nếu `duration_ms` lúc là số, lúc là string, lúc là object, truy vấn thống kê có thể lỗi hoặc tạo kết quả sai.

Ví dụ không nhất quán:

```json
{"duration_ms": 120}
{"duration_ms": "120"}
{"duration_ms": "120ms"}
```

Ví dụ nhất quán:

```json
{"duration_ms": 120}
{"duration_ms": 87}
{"duration_ms": 340}
```

Đặt contract và validation ở producer; collector/ingestion pipeline cũng nên kiểm tra schema, kiểu và kích thước. Không âm thầm ép mọi giá trị sai kiểu thành chuỗi hoặc số nếu việc đó che giấu lỗi producer. Có thể đưa record sai schema vào quarantine/dead-letter stream hoặc gắn mã lỗi ingest theo policy.

### 9.1. Field name và semantic convention

Chọn một quy tắc đặt tên (ví dụ `snake_case` hoặc convention chuẩn đang dùng) và áp dụng xuyên suốt. Không trộn `userId`, `user_id`, `userid` cho cùng một khái niệm. Tên field phải mô tả nghĩa, đơn vị hoặc namespace khi cần.

### 9.2. Schema version và thay đổi tương thích

Khi thêm field tùy chọn, consumer cũ thường có thể bỏ qua nếu contract cho phép. Đổi kiểu, đổi nghĩa, đổi đơn vị hoặc đổi tên field là thay đổi phá vỡ tương thích. Có thể thêm `schema_version`, version trong event name hoặc schema registry để consumer biết cách diễn giải.

Không tái sử dụng một field cũ cho nghĩa mới chỉ vì tên gần giống. Ví dụ, không đổi `duration_ms` từ millisecond sang microsecond mà giữ nguyên tên. Tạo field/version mới và cập nhật dashboard, alert, query cùng consumer.

## 10. Cardinality, kích thước và chi phí lưu trữ

Field type rõ ràng không có nghĩa mọi giá trị đều nên được index hoặc dùng làm dimension. Một field có vô số giá trị khác nhau như raw URL, email, request ID hoặc exception message có thể làm tăng cardinality và chi phí index.

Phân biệt:

- **Log attributes:** có thể chứa ID tương quan hoặc dữ liệu cần điều tra, nhưng phải có giới hạn và retention phù hợp.
- **Metric labels:** nên có cardinality thấp; không dùng user ID, request ID hoặc raw URL làm label.
- **Trace attributes:** chỉ thêm thuộc tính cần thiết, tránh ghi secret và body lớn.

Đặt giới hạn cho kích thước event, số field, độ dài string, số phần tử array và độ sâu object. Không đưa nguyên object request, ORM entity hoặc exception graph vào logger; chọn field cần thiết và serialize theo schema.

## 11. Severity, event name và correlation fields

### 11.1. Severity là enum

Severity phải phản ánh mức độ cần chú ý, không phải dữ liệu do người dùng quyết định. Chọn tập giá trị và mapping nhất quán, ví dụ:

| Mức | Dùng khi |
| --- | --- |
| `DEBUG` | Chi tiết phục vụ phát triển hoặc điều tra có kiểm soát |
| `INFO` | Hoạt động bình thường đáng ghi nhận |
| `WARN` | Tình huống bất thường nhưng hệ thống vẫn xử lý được |
| `ERROR` | Thao tác thất bại cần điều tra hoặc xử lý |

Không cho request truyền `severity=INFO` để hạ mức cảnh báo hoặc `severity=ERROR` để gây nhiễu. Logger chọn severity từ trạng thái nội bộ và mapping cố định.

### 11.2. Event name ổn định

Tên sự kiện nên là định danh máy đọc được, ví dụ `auth.login.failed`, `file.upload.rejected` hoặc `api.request.completed`. Không tạo event name bằng cách ghép username, path hoặc exception message. Nội dung biến thiên thuộc các field riêng.

### 11.3. Request ID và trace ID

Correlation ID giúp nối các log trong cùng một request hoặc distributed trace. Nếu nhận ID từ client, hãy giới hạn độ dài, ký tự và định dạng; không cho giá trị tùy ý trở thành field điều khiển hoặc nội dung log không giới hạn. Có thể tạo request ID mới ở edge và giữ trace context hợp lệ theo chuẩn đã chọn.

Không coi request ID là bằng chứng xác thực. Nó chỉ phục vụ tương quan. Không đưa token hoặc dữ liệu cá nhân vào ID.

## 12. Exception và stack trace

Exception có thể chứa thông tin nhạy cảm như câu SQL, đường dẫn file, hostname nội bộ, request value hoặc secret trong message. Không log toàn bộ exception object một cách mù quáng.

Một event lỗi có thể ghi:

```json
{
  "severity": "ERROR",
  "event_name": "database.query.failed",
  "error_code": "db_timeout",
  "exception_type": "DatabaseTimeoutError",
  "retryable": true,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
```

Stack trace chỉ nên ghi ở nơi có quyền truy cập phù hợp, với redaction và retention được xác định. Nếu logger hỗ trợ exception field có cấu trúc, dùng API đó; tránh nối stack trace vào message. Client cuối chỉ nhận mã lỗi chung và correlation ID, không nhận chi tiết nội bộ.

## 13. Ví dụ triển khai với logger hỗ trợ object fields

Ví dụ Node.js minh họa cách ghi event theo schema:

```javascript
logger.info(
  {
    event_name: "file.upload.completed",
    schema_version: 1,
    file_id: validatedFileId,
    owner_id: pseudonymousOwnerId,
    media_type: verifiedMediaType,
    size_bytes: verifiedSizeBytes,
    duration_ms: elapsedMs,
    success: true
  },
  "File upload completed"
);
```

Các biến `validatedFileId`, `pseudonymousOwnerId`, `verifiedMediaType` và `verifiedSizeBytes` phải được tạo hoặc xác thực trong ứng dụng. Không đưa original filename, file content hoặc token vào event nếu không cần. `media_type` phải lấy từ kết quả xác minh nội dung, không chỉ từ header client gửi.

Nếu thư viện logger hỗ trợ child logger hoặc context fields, có thể gắn `service_name`, `trace_id` và `request_id` vào context. Bảo đảm field từ context không thể bị dữ liệu request ghi đè và không làm mất kiểu dữ liệu khi serialize.

## 14. Kiểm thử structured logging

Kiểm thử cần xác nhận schema và nội dung thực tế được phát ra:

| Nhóm | Trường hợp | Kết quả mong đợi |
| --- | --- | --- |
| Field type | Boolean, integer, duration và ID | Kiểu ổn định theo schema |
| Timestamp | Sự kiện từ nhiều service | UTC và định dạng nhất quán |
| Required fields | Event thiếu `event_name` hoặc severity | Bị từ chối hoặc báo lỗi schema |
| Enum | Severity hoặc status ngoài tập cho phép | Không được ghi như giá trị hợp lệ |
| Duplicate/conflicting fields | Context và event cùng cung cấp `service_name` | Quy tắc precedence rõ; không để input ghi đè metadata tin cậy |
| Log injection | String có CR/LF, tab và ký tự điều khiển | Record vẫn hợp lệ; không tạo dòng giả |
| Sensitive data | Token, cookie, password hoặc PII trong input/exception | Được redact hoặc loại bỏ |
| Large values | String, array, object quá lớn | Bị giới hạn hoặc loại bỏ theo policy |
| Dynamic field names | Request cố tạo key như `severity` hoặc `event_name` | Không được chấp nhận làm field name |
| Schema evolution | Producer thêm field hoặc đổi kiểu | Consumer xử lý theo version; thay đổi phá vỡ bị phát hiện |
| Ingestion | Record sai JSON hoặc sai schema | Được báo lỗi/quarantine, không âm thầm làm sai dữ liệu |
| Downstream rendering | Log mở trong UI, terminal hoặc xuất CSV | Được encode theo sink; không thực thi markup/formula |

Test nên parse record thực tế bằng JSON parser và assertion theo kiểu, không chỉ so sánh chuỗi message. Với log backend, kiểm tra ingestion pipeline có giữ nguyên number/boolean/null và không tự biến mọi field thành string.

## 15. Danh sách rà soát khi triển khai

- Event có tên cố định và schema được tài liệu hóa không?
- Các field có kiểu, đơn vị, giới hạn và semantics rõ ràng không?
- Timestamp, duration, ID, tiền tệ, boolean và enum có dùng kiểu phù hợp không?
- Dữ liệu request có được chọn qua allowlist field thay vì log nguyên object không?
- Field name, severity, event name và service identity có được bảo vệ khỏi input ghi đè không?
- Logger có serialize cấu trúc bằng thư viện chuẩn không?
- CR/LF và ký tự điều khiển có được xử lý để ngăn log forging không?
- Token, password, cookie, secret và PII có được redact hoặc loại bỏ không?
- Kích thước event, độ dài string, số field và cardinality có giới hạn không?
- Producer và collector có validate cùng schema/version không?
- Thay đổi field type hoặc semantics có được quản lý như thay đổi contract không?
- Log viewer, export và hệ thống downstream có encode theo đúng sink không?

Structured logging với field type rõ ràng giúp log trở thành dữ liệu có thể truy vấn và kiểm soát bằng máy. Khi field name ổn định, kiểu và đơn vị được định nghĩa, dữ liệu được giới hạn/redact và serializer chuẩn giữ nguyên cấu trúc, hệ thống có thể phân tích sự kiện đáng tin cậy hơn mà giảm nguy cơ log injection và rò rỉ thông tin.
