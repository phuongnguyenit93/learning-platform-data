# Không lộ stack trace: xử lý lỗi an toàn mà vẫn đủ thông tin để vận hành

Trong một ứng dụng web hoặc API, lỗi là điều không thể tránh khỏi: dữ liệu nhập sai, bản ghi không tồn tại, quyền truy cập bị từ chối, cơ sở dữ liệu hết kết nối, bộ phân tích XML/JSON gặp cấu trúc lạ hoặc dependency bên ngoài ngừng hoạt động. Một lỗi xử lý không đúng có thể để client nhìn thấy **stack trace**, đường dẫn mã nguồn, tên class, thông tin SQL, cấu trúc database, nội dung header, token hoặc những chi tiết khác vốn chỉ dành cho kỹ sư vận hành.

**Không lộ stack trace** không có nghĩa là nuốt mọi lỗi và che giấu hoàn toàn việc hệ thống hỏng. Đây là nguyên tắc **tách thông tin lỗi công khai khỏi chẩn đoán nội bộ**: người gọi nhận một phản hồi an toàn, ổn định, đủ để sửa request hoặc báo sự cố; hệ thống giám sát nhận dữ liệu phục vụ điều tra theo đúng quyền truy cập; và không một đoạn exception message/stack trace từ lớp hạ tầng được mặc định coi là nội dung đáng công bố.

Bài thuộc chương **Error handling** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Nội dung liên hệ trực tiếp đến injection: lỗi SQL/NoSQL, template, command, LDAP, XPath, deserialization, HTML/DOM hoặc prompt/tool execution có thể tạo ra thông báo chứa cú pháp do người dùng kiểm soát và chi tiết implementation. Nếu ứng dụng phản chiếu thông báo ấy vào response, HTML, log viewer hoặc API debug endpoint không đúng context, lỗ hổng information disclosure, reflected XSS, log injection hoặc nguy cơ hỗ trợ khai thác khác có thể xuất hiện.

> **Nguyên tắc cốt lõi:** Xử lý exception tại ranh giới ứng dụng; không trả stack trace, tên file hệ thống, raw SQL, connection strings, credentials hay nội dung exception từ dependency cho client. Trả **mã lỗi công khai** do ứng dụng kiểm soát, trạng thái HTTP phù hợp và một **correlation/request ID không nhạy cảm**. Lưu chẩn đoán chi tiết trong hệ thống nội bộ có quyền, mã hóa, giới hạn lưu giữ và redaction.

Các ví dụ chỉ là mẫu xây dựng ứng dụng và kiểm thử trong môi trường được phép. Tên miền **example.invalid**, ID và dữ liệu minh họa không phải thông tin thật của người dùng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích stack trace là gì và tại sao response production không nên tiết lộ nó.
- Phân biệt **public error contract** và **internal diagnostic event**.
- Nhận biết các dạng rò rỉ ngoài stack trace: source path, line number, class/package name, raw SQL, table/column names, backend host, URI, stack frame, parser fragment, token, secret và PII.
- Thiết kế quy tắc mapping lỗi 400/401/403/404/409/413/415/422/429/500/502/503/504 phù hợp ý nghĩa, không giấu toàn bộ lỗi vào HTTP 200.
- Dùng **machine-readable error codes**, **request/correlation IDs** và thông báo an toàn.
- Xác định phạm vi exception handler ở HTTP middleware, GraphQL, gRPC, WebSocket, batch/queue, streaming và health endpoints.
- Phân biệt validation error có thể công khai với exception của SQL/NoSQL/OS/template/LDAP/XPath nên được nội bộ hóa.
- Không phản chiếu raw request data hoặc raw exception message vào HTML/JSON/header/log.
- Giải thích vì sao stack trace nội bộ vẫn cần **redaction, RBAC, retention, sampling** và quy định truy cập.
- Thực hành các mẫu handler có kiểm soát trong Express, FastAPI, Spring Boot và ASP.NET Core; biết những chỗ phải tích hợp logger và tracing thật.
- Hiểu đúng quan hệ giữa error handling, injection prevention, least privilege, multi-tenant isolation và phản hồi lỗi không làm lộ sự tồn tại của resource.
- Xây dựng test matrix đo **không rò chi tiết nội bộ** và **không phát sinh side effect** ở mọi error path.

## 2. Stack trace là gì và nó tiết lộ điều gì?

### 2.1. Stack trace mô tả đường gọi hàm khi lỗi xảy ra

Một exception stack trace có thể hiển thị:

- Loại exception: ví dụ **SQLException**, **TypeError**, **ValueError**, **NullReferenceException**.
- Tên package/module/class/function.
- Đường dẫn file mã nguồn hoặc cấu trúc deployment.
- Số dòng, vị trí code và các framework layers liên quan.
- Chuỗi nguyên nhân (**cause chain**, **inner exception**) từ DB driver, network client hoặc parser.
- Một số môi trường còn hiển thị source code snippets, local variables, request details hoặc environment context.

Ví dụ *minh họa*, không dùng thông tin nội bộ thật:

~~~text
InternalError: insert operation failed
  at OrderRepository.createOrder (/srv/app/orders/repository.js:148:12)
  at OrderService.placeOrder (/srv/app/orders/service.js:76:9)
Caused by:
  DriverError: relation "tenant_orders" does not exist
~~~

Một client bình thường không cần biết file **repository.js**, tên bảng **tenant_orders** hoặc vị trí dòng 148 để quyết định có gửi lại request hay không.

### 2.2. Vì sao stack trace là thông tin nhạy cảm?

| Thông tin bị lộ | Giá trị cho người quan sát trái phép | Cách bảo vệ |
| --- | --- | --- |
| Tên class/module/library | Suy ra framework, dependency, kiến trúc | Không đưa stack/internal type vào response |
| Đường dẫn source/deployment | Biết cấu trúc thư mục, hệ điều hành, người dùng hệ thống | Không trả file paths |
| SQL text và error từ DB | Tiết lộ table/column names hoặc query shape | Parameterized SQL và error mapping |
| Connection strings/hostnames | Tiết lộ topology, secrets nếu URI chứa credentials | Secret handling, redaction, generic response |
| Parser exception với raw input | Phản chiếu payload, tạo nguy cơ XSS/log injection | Không echo raw exception/input |
| Stack frame/source snippet | Hỗ trợ suy luận code paths | Chẩn đoán nội bộ theo RBAC |
| Request headers/cookies | Có thể lộ bearer token/session ID | Không capture secrets mặc định |
| Multi-tenant resource data | Có thể tiết lộ resource thuộc tenant khác | Authorization và privacy-safe error mapping |
| Full debug page | Có thể lộ biến môi trường và cấu hình | Tắt debug exposure ở production |

Không phải mọi stack trace đều chứa bí mật trực tiếp. Nhưng **không thể dựa vào việc biết trước từng exception sẽ chứa gì**, và format stack trace phụ thuộc runtime/dependency có thể đổi sau nâng cấp.

### 2.3. Lộ stack trace khác với xử lý lỗi an toàn

Sai:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: text/plain

SQLException: invalid column "role_internal"
    at com.example.orders.OrderDao.update(OrderDao.java:91)
    at com.example.orders.OrderController.save(OrderController.java:43)
~~~

Hướng đúng:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Internal Server Error",
  "status": 500,
  "code": "internal_error",
  "requestId": "req_a1b2c3"
}
~~~

**Lưu ý:** Đây là response contract *minh họa*. Trường **code** và **requestId** là extensions do ứng dụng đặt; **application/problem+json** là media type phổ biến cho Problem Details. Không được lấy requestId ở ví dụ làm minh chứng một ID hiện hành có thật.

### 2.4. Mục tiêu không phải giấu HTTP status

Nếu client gửi JSON sai cú pháp, **400** có thể phù hợp. Nếu không được phép, **403** hoặc một response 404 theo privacy policy có thể phù hợp. Nếu server bị lỗi bất ngờ, **500** phù hợp hơn việc trả **200** với nội dung “unknown error”.

Một error response an toàn vẫn cần đủ semantic để client xử lý và monitoring xác định tình trạng.

## 3. Threat model: thông tin lỗi đi qua những ranh giới nào?

~~~mermaid
flowchart TD
    A["Untrusted request / file / webhook"] --> B["Parser + validation"]
    B --> C["Service + authorization"]
    C --> D["SQL / NoSQL / template / OS / external API"]
    D --> E["Exception + cause chain"]
    E --> F["Central error boundary"]
    F --> G["Public response:<br/>status + public code + requestId"]
    F --> H["Internal observability:<br/>sanitized diagnostics"]
    H --> I["RBAC + retention + alerting"]
    J["Raw exception / stack / payload"] -. "Không vào public channel" .-> G
    K["Secrets / PII / tenant metadata"] -. "Redact/minimize" .-> H
~~~

### 3.1. Client không phải là trusted diagnostic channel

Bất kỳ caller nào cũng có thể cố ý gây:

- JSON/XML validation failure;
- DB constraint exception;
- Query parsing error;
- Invalid sort/filter field;
- File/path processing error;
- OS command failure;
- Template rendering failure;
- Timeout/connection refusal;
- Authentication/authorization denial.

Bởi vậy **exception được tạo ra từ request chưa tin cậy**, không nên được coi là thông báo có thể công bố.

### 3.2. Stack trace không chỉ rò qua HTTP

Các bề mặt thường bị quên:

- REST response body.
- GraphQL **errors** array và **extensions**.
- gRPC status details/trailers.
- WebSocket event payload hoặc close reason.
- Server-Sent Events (SSE) error event.
- HTML error page, đặc biệt debug middleware.
- CDN/reverse proxy/custom error page.
- File import report hoặc background job status.
- Emailed exception notification cho người ngoài tổ chức.
- Object storage file chứa diagnostic dump.
- Log viewer hoặc observability portal mà partner được truy cập.
- Support ticket attachment hoặc screenshot debug page.
- Health/status/debug endpoints không yêu cầu auth.

**Không lộ stack trace** phải được thực thi ở tất cả những kênh có thể đưa thông tin tới người không có quyền, không chỉ ở một Controller.

### 3.3. Internal logging cũng có trust boundary

Một log collector là nơi nhận nhiều messages, đôi khi từ các tenants và services khác nhau. Stack trace có thể chứa dữ liệu nhạy cảm từ message, URI, SQL parameter, request body hoặc inner exception.

Cho phép lưu stack trace nội bộ **không đồng nghĩa ghi toàn bộ exception và request mọi lúc**. Chẩn đoán chi tiết cần:

- Data minimization;
- Redaction và secret filtering;
- Role-based access control;
- Encryption in transit/at rest;
- Retention;
- Log access audit;
- Sampling/rate limiting;
- Tách production/staging;
- Không cho raw payload trở thành log field name hay dashboard markup.

## 4. Công khai những gì, giữ nội bộ những gì?

### 4.1. Public error contract

Một response công khai nên chứa tối thiểu:

| Field | Ví dụ | Vai trò |
| --- | --- | --- |
| **HTTP status** | 400, 403, 500 | Phân loại hành vi ở protocol level |
| **Public code** | invalid_request, internal_error | Máy/client xử lý ổn định |
| **Public title/message** | Request is invalid | Diễn đạt không rò internals |
| **Request ID** | req_a1b2c3 | Liên kết với log/trace nội bộ |
| **Safe field errors** | quantity: must be positive | Hỗ trợ sửa dữ liệu nếu policy cho phép |
| **Retry hint** | Retry-After hợp lệ | Chỉ dùng khi có retry semantics phù hợp |

Không đưa **exception.toString()**, **stack**, **cause**, raw **sql**, **query**, **connectionString**, **filePath**, **headers**, **cookies** hay request body vào những trường này.

### 4.2. Internal diagnostic event

Một bản ghi nội bộ có thể chứa:

~~~json
{
  "eventType": "api.request.failed",
  "requestId": "req_a1b2c3",
  "routeId": "orders.create",
  "statusCode": 500,
  "publicCode": "internal_error",
  "exceptionClass": "DatabaseUnavailable",
  "failureStage": "repository",
  "traceId": "trace-example",
  "tenantScope": "internal-tenant-reference",
  "retryable": true,
  "outcome": "failed"
}
~~~

Nếu thực sự cần stack trace để chẩn đoán, sử dụng exception logging/trace capture của logger trong internal channel đã bảo vệ. **Không copy bản ghi nội bộ ra client**. Quyền truy cập và thời gian lưu giữ phải phù hợp loại dữ liệu được ghi.

### 4.3. Public code do server sở hữu

Nên có registry mã lỗi:

~~~text
invalid_json
request_schema_invalid
validation_failed
authentication_required
permission_denied
resource_not_found
conflict
rate_limited
dependency_unavailable
internal_error
~~~

Không dùng raw exception class name làm public code vì:

- Public API bị phụ thuộc implementation/framework;
- Caller có thể suy ra internal components;
- Nâng dependency thay đổi code ngoài hợp đồng;
- Một số exception types có tên gợi ý dữ liệu nhạy cảm.

### 4.4. Không trả raw message từ dependency

Anti-pattern:

~~~javascript
catch (error) {
  res.status(500).json({
    error: error.message,
    stack: error.stack
  });
}
~~~

Ngay cả khi bỏ **stack**, **error.message** vẫn có thể chứa:

- SQL, table/column names;
- Query values;
- Local file path;
- Upstream hostname;
- Raw request value;
- Credentials embedded trong URI;
- Error diagnostics của template engine.

Thay bằng message do server quyết định cho từng loại lỗi đã được phân loại.

### 4.5. Public details phải dựa trên semantics đã kiểm tra

Một **ValidationError** được tạo bởi validator có kiểm soát có thể cho phép trả:

~~~json
{
  "code": "validation_failed",
  "errors": [
    {
      "field": "quantity",
      "code": "out_of_range",
      "message": "Quantity must be between 1 and 100"
    }
  ]
}
~~~

Nhưng nếu một exception của DB driver có string “invalid table/column”, đó **không phải** lỗi validation công khai chỉ vì có chữ “invalid”.

Chỉ expose những error codes/messages được whitelist tại boundary. **Không phân loại dựa vào một substring từ exception message** nếu thư viện có thể đổi ngôn ngữ hoặc raw input làm lệch nội dung.

## 5. Phân loại lỗi, mapping HTTP status và retry

Bảng sau là khung tham chiếu, không phải quy tắc cứng cho mọi API.

| Tình huống | HTTP thường phù hợp | Nội dung công khai | Chi tiết nội bộ |
| --- | --- | --- | --- |
| JSON syntax sai | **400** | invalid_json | Parser exception, byte offsets khi phù hợp |
| Schema/type/range sai | **400 hoặc 422** | validation_failed | Validator rule, schema version |
| Chưa xác thực | **401** | authentication_required | Auth failure reason đã redacted |
| Thiếu quyền | **403** hoặc privacy-safe **404** | permission_denied/not_found | Authz decision và policy version |
| Resource không tồn tại | **404** | resource_not_found | Scoped lookup context |
| Conflict/business invariant | **409** | conflict | DB constraint/internal cause |
| Body quá lớn | **413** | payload_too_large | Measured size, route |
| Content type không hỗ trợ | **415** | unsupported_media_type | Allowed media types, parser |
| Rate limit | **429** | rate_limited | Quota/rate decision |
| Lỗi bất ngờ trong service | **500** | internal_error | Sanitized exception/trace |
| Gateway/dependency response lỗi | **502** khi gateway phù hợp | upstream_error | Upstream role, timeout type |
| Service tạm không sẵn sàng | **503** | service_unavailable | Health/overload signal |
| Gateway timeout | **504** khi gateway phù hợp | upstream_timeout | Upstream timeout details |

### 5.1. Lựa chọn 400 hay 422

**400 Bad Request** có thể dùng cho malformed JSON. **422 Unprocessable Content** thường dùng khi cú pháp được hiểu nhưng dữ liệu không hợp lệ theo contract. Nhiều APIs chọn **400** cho cả schema violation. Cần nhất quán với tài liệu API, không tạo nhiều mã tùy controller.

### 5.2. 401 và 403 không tương đương

- **401** liên quan đến thiếu/không hợp lệ thông tin xác thực; những cơ chế HTTP auth có thể yêu cầu **WWW-Authenticate** phù hợp.
- **403** là server hiểu request nhưng từ chối cấp quyền.
- **404** có thể được chọn để không tiết lộ sự tồn tại của resource ngoài tenant/ngoài quyền khi privacy policy quy định.

Không trả message kiểu “Order thuộc tenant B” cho người đang ở tenant A.

### 5.3. 500 không phải mọi lỗi dưới ánh mặt trời

Nếu client gửi dữ liệu sai rõ ràng mà API trả 500, client không biết cần sửa gì, error rate bị nhiễu, retry có thể làm tăng tải. Nhưng ngược lại, **không trả 400 cho lỗi nội bộ** chỉ để che sự cố.

### 5.4. Retry phải dựa trên trạng thái và idempotency

Không hướng dẫn client retry vô điều kiện với 500/503. Một số request có thể đã tạo side effect trước khi timeout. Với mutation:

- Có idempotency key hoặc business deduplication khi phù hợp;
- Phân biệt retryable transport failure với business reject;
- Không biến exception thành một thông báo “failed chắc chắn không ghi DB” nếu transaction outcome chưa xác minh;
- Trả **Retry-After** khi có ý nghĩa, không tiết lộ scheduler/internal capacity;
- Có timeout/backoff/jitter và retry budgets.

### 5.5. Không trả HTTP 200 kèm stack trace trong body

Một response:

~~~json
{
  "ok": false,
  "error": "SQLException: ...",
  "stack": "at ..."
}
~~~

với status 200 gây vấn đề cho monitoring/proxies/client. Tốt hơn dùng status/contract thực sự. Nếu một protocol đặc thù bắt buộc status transport khác (ví dụ một số GraphQL deployments), phải thể hiện lỗi ở trường protocol-specific mà **không lộ internals**.

## 6. Public response theo Problem Details

### 6.1. Dùng một cấu trúc có schema ổn định

Một error response có thể dùng **application/problem+json**:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req_a1b2c3

{
  "type": "about:blank",
  "title": "Internal Server Error",
  "status": 500,
  "code": "internal_error",
  "requestId": "req_a1b2c3"
}
~~~

Các trường **type/title/status** có semantics Problem Details; **code/requestId** là extension fields của ứng dụng.

Đối với 404, 409 hoặc 422, có thể dùng một problem type cố định do server quản lý. Không đặt **type** thành URL attacker-supplied hoặc biến **instance** thành raw path chứa secrets. Không đòi client dereference problem type URL để biết cách xử lý.

### 6.2. Tránh thông báo quá cụ thể ở 500

Sai:

~~~json
{
  "title": "Could not connect to db-primary.internal.example.invalid:5432 using user billing_writer"
}
~~~

Đúng:

~~~json
{
  "title": "Internal Server Error",
  "code": "internal_error",
  "requestId": "req_a1b2c3"
}
~~~

Chi tiết upstream endpoint/role có thể nằm trong telemetry nội bộ đã redacted nếu cần, không nằm trong response.

### 6.3. Các fields do user kiểm soát cần bounded encoding

Ngay cả error body được JSON-serialize an toàn về cú pháp JSON, một **field name/path** lấy từ request có thể:

- Cực dài;
- Chứa ký tự điều khiển/newline;
- Chứa markup-like text;
- Mang PII;
- Có dấu slash/tilde ảnh hưởng JSON Pointer.

Nếu phải trả vị trí field, dùng **allowlisted schema path** hoặc bounded/escaped JSON Pointer. Không đưa raw field name vào response header, HTML fragment hoặc log event key.

### 6.4. Tránh cache lỗi nhạy cảm ngoài ý định

Với những error responses chứa request-specific details, **Cache-Control: no-store** có thể phù hợp. Nhưng caching policy tùy endpoint; không mặc định mọi 404 đều không được cache. Điều quan trọng là không để một response theo tenant/session bị proxy chia sẻ cho caller khác do cache key/policy sai.

### 6.5. Trả lỗi đủ rõ cho developer nhưng không quá chi tiết

Client có thể cần biết field nào sai hoặc quyền nào bị thiếu. Trả **public code** và mô tả an toàn thay vì chi tiết implementation. Với lỗi từ DB/OS/dependency, một requestId thường tốt hơn copy toàn bộ stack trace.

## 7. Thiết kế central error boundary

### 7.1. Phân loại exception thay vì trả nguyên văn

Mẫu kiến trúc:

~~~mermaid
flowchart TD
    A["HTTP endpoint / worker"] --> B["Validation + business logic"]
    B --> C{"Result?"}
    C -->|Success| D["Typed success response"]
    C -->|Expected domain error| E["Typed error with public code"]
    C -->|Unexpected exception| F["Internal exception boundary"]
    E --> G["Public mapper<br/>safe status + code + requestId"]
    F --> H["Internal diagnostics<br/>redaction + access controls"]
    F --> G
    G --> I["JSON / HTML / protocol response"]
~~~

**Expected error** ví dụ không có quyền, thiếu resource trong scope, validation sai hoặc business conflict. **Unexpected error** ví dụ null dereference, dependency behavior không dự kiến, database unavailable hoặc runtime failure.

Một domain error có **public code** do lập trình viên định nghĩa có thể được map cụ thể. Một **Exception** chưa biết phải được map sang lỗi tổng quát an toàn, không dùng message và stack của nó làm public response.

### 7.2. Error allowlist

Một lớp error được chủ động thiết kế:

~~~typescript
type PublicErrorCode =
  | "validation_failed"
  | "resource_not_found"
  | "permission_denied"
  | "conflict"
  | "internal_error";

type PublicError = {
  status: number;
  code: PublicErrorCode;
  requestId: string;
};
~~~

Điều này khác với việc tạo code từ class name:

~~~javascript
// KHÔNG NÊN:
const publicCode = exception.constructor.name;
~~~

Một dependency có thể đổi exception class hoặc chứa tên gợi ý internal implementation.

### 7.3. Fallback phải fail safely

Nếu exception không thuộc loại đã công bố:

1. Chọn **500/internal_error** hoặc protocol-specific generic failure.
2. Trả **requestId** đã được server tạo.
3. Ghi diagnostic event nội bộ với requestId.
4. Không gửi exception.message/stack/cause/serialized exception.
5. Không làm hỏng HTTP framing/headers.
6. Không mutate dữ liệu sau khi đã quyết định rollback.
7. Giới hạn lượng lỗi/log trong các sự cố hàng loạt.

Không swallow lỗi rồi trả empty success, vì điều đó làm mất tín hiệu vận hành.

### 7.4. Một handler không xử lý hết mọi lỗi của ứng dụng

Vẫn có những error paths cần xử lý riêng:

- Startup/configuration failure trước khi HTTP server chạy.
- Middleware authentication trước controller.
- Background tasks không có HTTP response.
- Stream đã bắt đầu gửi bytes.
- Unhandled promise rejection/uncaught exception ở process boundary.
- External HTTP gateway/proxy errors.
- Framework-generated 404, 405, 413, 415, 429.
- GraphQL resolver errors.
- gRPC interceptors.
- Template rendering error page tự nó thất bại.
- Panic/fatal errors làm process terminate.

Kiểm tra “mọi lỗi đều đi qua handler” bằng integration tests, không suy từ tên hàm.

## 8. Node.js/Express: error middleware ở cuối pipeline

Trong Express, error-handling middleware có chữ ký **(err, req, res, next)**. Error handler tập trung ở cuối pipeline giúp ngăn từng route tự gửi stack trace.

Ví dụ minh họa sử dụng Express với async route wrapper tương thích cả các cấu hình không tự forward rejected promises:

~~~javascript
import express from "express";
import crypto from "node:crypto";

const app = express();

class PublicAppError extends Error {
  constructor(status, publicCode) {
    super(publicCode);
    this.name = "PublicAppError";
    this.status = status;
    this.publicCode = publicCode;
  }
}

const PUBLIC_MESSAGES = {
  validation_failed: "Request validation failed",
  resource_not_found: "Resource not found",
  permission_denied: "Access denied",
  conflict: "Resource conflict"
};

function asyncHandler(fn) {
  return (req, res, next) => {
    Promise.resolve(fn(req, res, next)).catch(next);
  };
}

app.use((req, res, next) => {
  // Server sinh ID; không tin client tự điền requestId.
  req.requestId = crypto.randomUUID();
  res.setHeader("X-Request-ID", req.requestId);
  next();
});

app.use(express.json({ limit: "16kb" }));

app.post(
  "/orders",
  asyncHandler(async (req, res) => {
    const body = req.body;

    if (
      !body ||
      typeof body.itemCode !== "string" ||
      !Number.isInteger(body.quantity)
    ) {
      throw new PublicAppError(
        400, "validation_failed"
      );
    }

    // Demo: thực tế cần strict schema, authz, DB transaction.
    res.status(201).json({
      status: "created",
      requestId: req.requestId
    });
  })
);

// Public error handler phải được đăng ký sau các routes.
app.use((err, req, res, next) => {
  if (res.headersSent) {
    // Stream/headers đã được gửi; không thể thay status/body nữa.
    return next(err);
  }

  const allowed =
    err instanceof PublicAppError &&
    Object.hasOwn(PUBLIC_MESSAGES, err.publicCode) &&
    Number.isInteger(err.status) &&
    err.status >= 400 &&
    err.status < 500;

  const status = allowed ? err.status : 500;
  const code = allowed ? err.publicCode : "internal_error";
  const title = allowed
    ? PUBLIC_MESSAGES[code]
    : "Internal Server Error";

  if (!allowed) {
    // Internal logger có redaction/RBAC/retention riêng.
    // logUnexpectedException({ requestId: req.requestId, err });
  }

  res
    .status(status)
    .set({
      "Content-Type": "application/problem+json",
      "Cache-Control": "no-store"
    })
    .json({
      type: "about:blank",
      title,
      status,
      code,
      requestId: req.requestId
    });
});
~~~

### 8.1. Tại sao không dùng err.status/err.message tùy ý?

Nhiều dependencies có thuộc tính **status**, **statusCode** hoặc **message**. Nếu tự động public hóa chúng, một exception từ database/parser có thể bị nhầm thành “client error” và làm lộ nội dung nội bộ.

Ví dụ dùng **PublicAppError** được tạo chủ động và **PUBLIC_MESSAGES** allowlist. Tuy vậy, không cho untrusted request body chọn status, code hoặc message của PublicAppError.

### 8.2. JSON body parsing error

**express.json** có thể ném một lỗi parsing được đưa vào error handler. Mẫu trên map nó thành **internal_error** vì chưa phân loại parser errors; production nên có handler riêng được kiểm thử để map malformed JSON sang **400/invalid_json** mà **không phản chiếu raw parser message/body**.

Không có một global exception handler duy nhất mặc định sẽ phân loại mọi lỗi đúng; **error classification là một phần thiết kế API**.

### 8.3. Express 4/5 và async errors

Một số phiên bản Express xử lý rejected promises trong route handlers khác nhau. Mẫu **asyncHandler** tránh phụ thuộc cơ chế tự động trong các cấu hình cũ. Dù vậy, các async tasks chạy ngoài promise được return/await vẫn có thể phát sinh exception ngoài request boundary.

Không khởi tạo fire-and-forget task quan trọng mà không có worker-level error handling và audit.

### 8.4. Logger cũng phải có policy

Có thể ghi exception object vào logger nội bộ nếu hệ thống đã cấu hình redaction và quyền truy cập, nhưng không được mặc định rằng:

~~~javascript
logger.error(err);
~~~

không thể chứa secret. Một thư viện có thể đưa request URI, headers, SQL parameters hoặc response body vào exception. Nên áp:

- Structured error metadata;
- Secret filtering;
- Access controls;
- Bounded stack capture;
- Sampling/rate limiting khi incident lớn;
- Không ghi raw request body/cookie/auth token;
- Không dùng raw message làm metric label.

### 8.5. Headers already sent

Nếu service đã stream một phần response, không thể gửi lại HTTP 500 JSON body hợp lệ như lúc chưa gửi. Error handler phải nhận biết **res.headersSent** và dùng protocol-specific abort/close behavior; đừng nối stack trace vào cuối file CSV/PDF/JSON stream đang gửi.

### 8.6. Debug mode và proxy

Không chạy debug/dev error page trước public clients ở production. Ngoài Express handler, gateway hoặc hosting platform có thể có error page riêng; kiểm tra chúng không hiển thị stack trace hay environment variables khi app fail trước khi middleware xử lý.

## 9. Python/FastAPI: exception handlers và debug=False

FastAPI/Starlette cung cấp exception handlers. **RequestValidationError** có thể được map sang response gọn, còn mọi exception không dự kiến cần generic response. Trong production, không bật debug exception page ra public Internet.

~~~python
import logging
import uuid
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

app = FastAPI(debug=False)
logger = logging.getLogger("app.errors")

def public_problem(
    status: int,
    code: str,
    title: str,
    request_id: str,
) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        media_type="application/problem+json",
        headers={"Cache-Control": "no-store"},
        content={
            "type": "about:blank",
            "title": title,
            "status": status,
            "code": code,
            "requestId": request_id,
        },
    )

@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request.state.request_id = uuid.uuid4().hex
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    return response

@app.exception_handler(RequestValidationError)
async def validation_error_handler(
    request: Request,
    exc: RequestValidationError,
):
    request_id = request.state.request_id
    return public_problem(
        422,
        "validation_failed",
        "Request validation failed",
        request_id,
    )

@app.exception_handler(Exception)
async def unexpected_error_handler(
    request: Request,
    exc: Exception,
):
    request_id = request.state.request_id

    # Nội bộ: logger/config phải redact secrets và giới hạn truy cập.
    logger.error(
        "Unhandled request failure: request_id=%s",
        request_id,
        exc_info=(type(exc), exc, exc.__traceback__),
    )

    return public_problem(
        500,
        "internal_error",
        "Internal Server Error",
        request_id,
    )
~~~

### 9.1. Giới hạn của ví dụ FastAPI

- Nó chưa triển khai authentication, resource authorization, persistence, rate limiting hoặc status mapping toàn diện.
- **RequestValidationError** có thể kèm parsed input trong một số context; vì vậy không đưa **exc.errors()** hoặc **exc.body** trực tiếp ra client nếu chưa có policy.
- **logger.error** với traceback là dành cho internal log channel, cần redaction và RBAC thật.
- Một exception phát sinh ở middleware khác hoặc trước khi **request.state.request_id** được đặt cần fallback/outer-boundary handling phù hợp.
- Authentication dependencies và HTTPException cần error contract nếu API muốn thống nhất toàn bộ responses; framework defaults có thể không dùng cùng Problem Details format.
- Streaming responses và background tasks cần xử lý riêng vì response có thể đã được gửi.

### 9.2. HTTPException không phải “mọi detail đều công khai”

Nếu route làm:

~~~python
from fastapi import HTTPException

raise HTTPException(
    status_code=500,
    detail="Database at db-internal:5432 refused connection",
)
~~~

thì thông báo **detail** có thể được đưa ra client bởi handler tương ứng. Do đó route chỉ nên đưa **public messages** vào HTTPException; exception hạ tầng phải được log nội bộ và map sang generic response.

### 9.3. Dùng error types thay vì đổi status theo string

Hạn chế logic kiểu:

~~~python
# KHÔNG NÊN:
# if "not found" in str(exc):
#     return public_problem(404, ...)
~~~

DB/third-party messages có thể thay đổi và có thể chứa user-controlled text. Dùng domain exceptions/typed errors hoặc mapping theo mã lỗi dependency đã được kiểm chứng và không tiết lộ thêm.

### 9.4. Log traceback nhưng không log input

Một traceback có thể cần cho diagnosis, nhưng logging full **exc** vẫn có thể lộ request data nếu exception message chứa raw values. Nên chọn mức chẩn đoán phù hợp, có error grouping bằng internal fingerprint và redaction; với dữ liệu cực nhạy, không ghi stack chứa thông tin ấy ngay cả trong centralized log.

## 10. Java/Spring Boot: @RestControllerAdvice và cấu hình production

Một Spring MVC REST API có thể dùng **@RestControllerAdvice** và **@ExceptionHandler** để map exceptions. Code minh họa theo Spring Framework 6 / Spring Boot 3 với Java 17 trở lên.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import jakarta.servlet.http.HttpServletRequest;

@RestControllerAdvice
public class ApiErrorHandler {
    private static final Logger log =
        LoggerFactory.getLogger(ApiErrorHandler.class);

    @ExceptionHandler(Exception.class)
    public ResponseEntity<ProblemDetail> onUnexpected(
        Exception ex,
        HttpServletRequest request
    ) {
        String requestId = (String)
            request.getAttribute("trustedRequestId");

        if (requestId == null) {
            requestId = "unavailable";
        }

        // Nội bộ, chỉ với logger có redaction và RBAC.
        log.error(
            "Unhandled API error, requestId={}",
            requestId,
            ex
        );

        ProblemDetail problem =
            ProblemDetail.forStatus(HttpStatus.INTERNAL_SERVER_ERROR);

        problem.setTitle("Internal Server Error");
        problem.setDetail("The request could not be completed.");
        problem.setProperty("code", "internal_error");
        problem.setProperty("requestId", requestId);

        return ResponseEntity
            .status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(problem);
    }
}
~~~

### 10.1. RequestId phải được tạo từ trusted filter

Ví dụ handler giả định một servlet filter đã tạo thuộc tính **trustedRequestId**. Nếu không có filter đó, code dùng string **unavailable**, không phải một ID thật. Production cần:

- Tạo ID ở trusted ingress;
- Không tin raw client-provided ID làm authority hoặc injection-free log field;
- Truyền qua request context/tracing;
- Gắn response header;
- Kết hợp telemetry spans theo requestId.

Có thể chấp nhận inbound trace context khi có chính sách xác thực/normalization/length; nhưng không đưa một giá trị do client kiểm soát trực tiếp vào SQL/log/HTML không encode.

### 10.2. Cấu hình framework error disclosure

Trong Spring Boot, cần kiểm tra các options của error endpoint theo phiên bản và cấu hình deploy, ví dụ:

~~~properties
server.error.include-stacktrace=never
server.error.include-message=never
server.error.include-binding-errors=never
~~~

Các property trên là ví dụ cho cấu hình Spring Boot có hỗ trợ chúng; cần verify đúng version, environment overrides và các custom handlers.

**Chỉ đặt server.error.include-stacktrace=never là chưa đủ** nếu một controller tự trả **ex.getStackTrace()** hoặc custom error serializer đưa stack trace ra JSON. Cần review cả code và integration tests.

### 10.3. Spring Security xử lý lỗi trước controller

Một số authentication/authorization failures được xử lý bởi Spring Security filters trước khi MVC advice nhận request. Để error contract nhất quán cần xem:

- AuthenticationEntryPoint;
- AccessDeniedHandler;
- Error dispatch/filter ordering;
- 401/403 semantics;
- Tenant/resource privacy policy.

Không giả định @RestControllerAdvice chắc chắn bắt mọi security exception.

### 10.4. Database exceptions và constraint mapping

Không trả nguyên:

~~~text
org.postgresql.util.PSQLException:
  ERROR: duplicate key value violates unique constraint
  "orders_tenant_external_number_key"
~~~

Nếu đây là domain conflict được biết trước, service có thể map sang **409/conflict** theo constraint identifier/typed error đáng tin và không lộ table/constraint names. Nếu không chắc, fallback generic 500 và điều tra nội bộ.

Không map mọi SQL exception thành 400 để né hiển thị internal error, vì điều đó che sự cố của database.

### 10.5. Safe fallback và lỗi trong error page

Custom error pages/templates cũng có thể ném exception. Tránh render template error phức tạp phụ thuộc DB hoặc user-controlled data khi service đang bị lỗi. Một body JSON đơn giản được xây bằng serializer, không ghép raw HTML/string, thường dễ bảo đảm hơn.

## 11. ASP.NET Core: exception handler ở production

ASP.NET Core cung cấp **Exception Handling Middleware** và **Problem Details**. Trong .NET hiện đại, một cấu hình thường dùng:

~~~csharp
using Microsoft.AspNetCore.Diagnostics;

var builder = WebApplication.CreateBuilder(args);

// Problem Details writer phục vụ error responses.
builder.Services.AddProblemDetails(options =>
{
    options.CustomizeProblem = context =>
    {
        // Không đưa exception.Message/StackTrace vào Detail.
        context.ProblemDetails.Extensions["code"] =
            "internal_error";
        context.ProblemDetails.Extensions["requestId"] =
            context.HttpContext.TraceIdentifier;
    };
});

var app = builder.Build();

if (!app.Environment.IsDevelopment())
{
    app.UseExceptionHandler();
}
else
{
    // Dev page chỉ dùng ở môi trường phát triển được bảo vệ.
    app.UseDeveloperExceptionPage();
}

app.MapGet("/orders", () =>
{
    throw new InvalidOperationException(
        "Internal operation failed"
    );
});

app.Run();
~~~

### 11.1. Lưu ý về ví dụ ASP.NET Core

Ví dụ trên minh họa middleware/Problem Details theo các API của .NET 8+; cần kiểm tra code/thứ tự middleware và framework version đang dùng. Nó chưa thể hiện một **typed domain error registry** đầy đủ.

**CustomizeProblem** chạy với các response problem details khác nhau; việc gán **code=internal_error** cho mọi loại lỗi có thể **sai semantics đối với 4xx**. Production nên map code theo status/domain error type, chẳng hạn chỉ gán **internal_error** khi status từ 500 trở lên, và dùng dedicated mappings cho 400/404/409 nếu cần.

Một phiên bản điều kiện tốt hơn:

~~~csharp
builder.Services.AddProblemDetails(options =>
{
    options.CustomizeProblem = context =>
    {
        int status = context.ProblemDetails.Status ?? 500;

        if (status >= 500)
        {
            context.ProblemDetails.Detail = null;
            context.ProblemDetails.Title = "Internal Server Error";
            context.ProblemDetails.Extensions["code"] =
                "internal_error";
        }

        context.ProblemDetails.Extensions["requestId"] =
            context.HttpContext.TraceIdentifier;
    };
});
~~~

Không cùng lúc đăng ký hai **AddProblemDetails** snippets với cấu hình xung đột; đoạn sau là phương án thay cho khối cấu hình đầu.

### 11.2. Development exception page

**Developer Exception Page** có thể hiển thị stack trace, route/headers và diagnostics để phục vụ phát triển. Nó không nên được expose ở production hoặc staging có client/partner không tin cậy.

Điều quan trọng là **environment configuration và deployment behavior thực tế**, không chỉ if statement trong source. Kiểm tra environment variables, proxy routes, custom exception pages và host-level diagnostics.

### 11.3. Exception.Message và inner exception

Không gửi **ex.ToString()**, **ex.StackTrace**, **ex.InnerException** hoặc những object serialization tự động chứa exception properties vào client. Framework problem-details writer nên lấy **safe mapping** do ứng dụng tạo.

### 11.4. Request ID và trace correlation

**HttpContext.TraceIdentifier** là request identifier hữu ích để liên hệ các telemetry events. Nếu hệ thống dùng distributed tracing, có thể đưa một **opaque trace/request ID** được chuẩn hóa ra client, nhưng không cần công bố stack span details, tracing endpoint hoặc internal hostnames.

## 12. Những giao thức khác HTTP REST

### 12.1. GraphQL: errors và extensions

GraphQL có một cấu trúc **errors** trong response. Tùy server/framework, một error có thể chứa:

~~~json
{
  "errors": [
    {
      "message": "Database operation failed",
      "extensions": {
        "code": "INTERNAL_SERVER_ERROR",
        "stacktrace": [
          "Error: database failed",
          "at OrderResolver ..."
        ]
      }
    }
  ]
}
~~~

Đây là ví dụ **không mong muốn** nếu **stacktrace** bị trả cho public clients.

Hướng an toàn:

~~~json
{
  "errors": [
    {
      "message": "Internal server error",
      "extensions": {
        "code": "INTERNAL_SERVER_ERROR",
        "requestId": "req_a1b2c3"
      }
    }
  ],
  "data": null
}
~~~

Các trường cụ thể của response phụ thuộc schema, server và khả năng thực thi từng field. Không ép mọi GraphQL operation thành **data: null**: GraphQL có thể trả **partial data** kèm errors. Cần review để **partial data không tiết lộ object ngoài quyền**, và mapped error không chứa stack.

Các điểm cần kiểm tra:

- Resolver exceptions;
- **extensions.stacktrace** hoặc thuộc tính tương tự theo framework/version;
- Custom **formatError** / error masking;
- GraphQL validation errors có thể chứa schema details;
- Introspection/schema exposure theo policy;
- Error path có thể tiết lộ field/resource existence;
- Field-level authorization trong resolver;
- Query depth/complexity/resource budget;
- Distributed tracing extensions chỉ dùng trong trusted channel.

**Không chỉ ẩn stack ở top-level GraphQL error formatter** nếu resolver tự trả object có field **debug**, **exception**, **stack** hoặc raw dependency message.

### 12.2. gRPC: status code và status details

gRPC có **status codes** như **INVALID_ARGUMENT**, **UNAUTHENTICATED**, **PERMISSION_DENIED**, **NOT_FOUND**, **FAILED_PRECONDITION**, **RESOURCE_EXHAUSTED**, **INTERNAL**, **UNAVAILABLE**, **DEADLINE_EXCEEDED**.

Trong error handler/interceptor:

- Map expected domain failures sang status code phù hợp;
- Không gửi raw exception.ToString() hay stack vào **status message**;
- Không dùng trailers/metadata để đính kèm internal diagnostics;
- Chỉ gửi typed details đã được public allowlist;
- Đưa request/trace ID có kiểm soát vào response metadata khi cần;
- Log exception theo quyền nội bộ;
- Kiểm tra cả unary, client-streaming, server-streaming và bidirectional-streaming.

Ví dụ ở mức contract:

~~~text
Internal exception:
  PostgreSQL connection failure with source stack

Public gRPC:
  code = INTERNAL
  message = "Request could not be completed"
  metadata = {request-id: opaque-server-id}
~~~

Một gRPC client không phải trusted diagnostic console. Không đưa server hostname, SQL text hoặc stack frames vào **grpc-message**.

### 12.3. WebSocket: event payload và close reason

Một WebSocket connection có thể vẫn mở khi xảy ra lỗi xử lý message. Đừng gửi:

~~~json
{
  "type": "error",
  "stack": "at processMessage (/srv/app/socket.js:...)",
  "message": "raw internal exception"
}
~~~

Có thể dùng:

~~~json
{
  "type": "error",
  "code": "message_processing_failed",
  "requestId": "req_a1b2c3"
}
~~~

- Close code/reason phải phù hợp protocol và không chứa sensitive details.
- Không giả định WebSocket channel chỉ có authorized clients; tenant/room membership vẫn cần kiểm tra.
- Giới hạn log/telemetry khi một client gửi message lỗi liên tục.
- Đóng connection hoặc tiếp tục xử lý theo semantics đã công bố, không silently acknowledge failure như thành công.

### 12.4. Server-Sent Events (SSE) và streaming HTTP

Sau khi headers/body đã được gửi một phần, thường không thể thay HTTP status thành 500 hoặc gửi một JSON Problem Details body hợp lệ. Lựa chọn tùy protocol:

- Phát một **safe error event** với code/request ID;
- Kết thúc stream;
- Đánh dấu job/report failed trong status endpoint;
- Sử dụng trailer nếu client/protocol hỗ trợ và chính sách cho phép;
- Log trace nội bộ.

Không nối một exception dump vào giữa file PDF/CSV/download hoặc output stream. Điều đó vừa có thể làm hỏng artifact, vừa đưa internals tới client.

### 12.5. Batch jobs và queue consumers

Một worker không trả HTTP response trực tiếp, nhưng lỗi có thể được lưu ở:

- Job status record;
- Admin dashboard;
- Dead-letter queue;
- Error notification email;
- Object storage report;
- Customer-facing retry UI;
- Incident automation.

Do đó job có thể lưu hai cấp:

~~~json
{
  "jobStatus": "failed",
  "publicCode": "processing_failed",
  "requestId": "req_a1b2c3"
}
~~~

Và event nội bộ chứa trace đã được kiểm soát. Không chuyển nguyên **workerException.stack** thành field của job object được client đọc qua API.

### 12.6. CLI, SDK và developer APIs

Một CLI nội bộ có thể hiển thị verbose diagnostics theo vai trò của người chạy, nhưng SDK public không nên tự in server stack trace trong error message. Nếu hỗ trợ **--verbose**, nó chỉ nên bật client-side debugging được phép, không làm server công khai secrets.

Một public API không được nhận flag kiểu **debug=true** rồi bắt đầu trả server stack trace nếu caller không có authenticated privileged diagnostic scope. Ngay cả với scope đặc quyền, tốt hơn trả **diagnostic reference** truy cập qua công cụ nội bộ đã kiểm soát.

## 13. SQL/NoSQL injection và thông báo lỗi từ database

### 13.1. SQL errors có thể là thông tin giúp suy luận schema

Các dạng thông tin có thể lộ:

- Tên bảng/cột/constraint;
- Kiểu dữ liệu và conversion rules;
- Một đoạn SQL query;
- Driver/library class name;
- Host/port/user của database;
- Giá trị request gây constraint violation;
- Raw parameters trong log/error;
- Stack frame của repository method.

Một SQL query an toàn trước injection vẫn có thể trả lỗi chứa các chi tiết đó nếu controller expose **dbError.message**.

### 13.2. Prepared statements là defense gốc, error masking là lớp bổ sung

Sai:

~~~javascript
// KHÔNG NÊN: dynamic SQL + raw error reflection.
const sql = "SELECT * FROM users WHERE name = '" +
  req.query.name + "'";

try {
  return await db.query(sql);
} catch (e) {
  res.status(500).send(e.message);
}
~~~

Cần sửa **cả hai vấn đề**:

~~~javascript
const sql = "SELECT id, display_name FROM users WHERE name = $1";

try {
  return await db.query(sql, [validatedName]);
} catch (e) {
  // Diagnostic event nội bộ, có redaction.
  // Logger bảo đảm không public SQL/params/credentials.
  throw new Error("DEPENDENCY_FAILURE_INTERNAL");
}
~~~

Đoạn ví dụ cuối chỉ nhằm cho thấy public boundary không được trả e.message; production nên ném **typed internal error** hoặc giữ nguyên **cause** trong internal exception handling có kiểm soát, thay vì dùng generic Error string để làm source of truth. Nếu có transaction, cleanup/rollback vẫn bắt buộc.

### 13.3. Constraint conflict và thông báo an toàn

Giả sử tạo một username bị trùng. Database trả constraint name và value cụ thể. Public response có thể là:

~~~json
{
  "code": "conflict",
  "message": "The requested value is unavailable",
  "requestId": "req_a1b2c3"
}
~~~

Nhưng **không mọi uniqueness violation nên phản hồi “giá trị đã tồn tại”**. Với email/username/password-reset hoặc resource trong tenant khác, thông báo tồn tại có thể gây user enumeration hoặc cross-tenant existence disclosure. Có thể cần thông báo trung tính hơn và rate limit theo threat model.

### 13.4. NoSQL driver errors

NoSQL errors có thể nhắc tới operator, collection name, index, document field hoặc serialized query. Không đẩy raw **MongoDB/Elasticsearch/Redis** errors ra public responses.

Đồng thời:

- Không nhận arbitrary query objects từ client;
- Dùng typed filters/allowlists;
- Giới hạn regex, aggregation, query complexity;
- Không xem error masking là cách chống NoSQL injection;
- Không log full query chứa PII.

### 13.5. Error-based SQL injection và thông tin phản hồi

Một số kiểu tấn công injection dựa vào việc server trả về thông tin lỗi khác nhau để suy luận cấu trúc hoặc dữ liệu. Ẩn stack/error message có thể giảm **tín hiệu phản hồi**, nhưng **không sửa injection ở query construction**.

Nếu query còn ghép string không an toàn, dù trả thông báo generic, attacker vẫn có thể quan sát status, response length hoặc timing. Vì vậy:

**Phòng injection phải bắt đầu bằng parameterization, strict input grammar và least privilege; error handling là defense in depth, không là bản vá chính.**

## 14. Parser, template, OS command và những error sinks khác

| Nguồn lỗi | Nội dung có thể lộ | Hướng xử lý |
| --- | --- | --- |
| **SQL/NoSQL driver** | Query, schema/index names, parameters | Typed mapping, safe generic message |
| **LDAP parser/query** | Filter expression, directory base, server details | Fixed/escaped query grammar, internal diagnostics |
| **XPath/XQuery parser** | Expression source, namespace/selector | Variable binding, không public parser trace |
| **OS process** | Command args, file paths, stderr, environment | No-shell/arg arrays, limit stderr, redaction |
| **Template engine** | Template source, helper names, data context | Trusted templates, safe error boundary |
| **HTML sanitizer** | Raw fragment, rejected URL/attribute | Sanitizer policy, không phản chiếu fragment |
| **JSON/XML parser** | Raw input near error, byte offset, stack | Safe schema message, không echo body |
| **Deserialization** | Class names, known types, gadget-like internals | Known-type allowlist, bounded generic error |
| **Filesystem API** | Absolute path, permissions, username | Logical resource errors, path containment |
| **External HTTP client** | Upstream host, token-bearing URI, response body | Dependency error type, redact URI/auth |
| **Cryptography/KMS** | Key identifiers, provider details | Generic failure, privileged audit |
| **LLM/tool connector** | Tool args, prompts, private documents | Tool boundary, redact traces, access control |

### 14.1. OS process stderr không phải public message

Một process có thể ghi arguments, local paths hoặc input data vào stderr. Dù command được gọi bằng argument array an toàn hơn shell, **stderr vẫn không phải dữ liệu thích hợp để công bố**.

Nếu trả lỗi cho client, dùng **processing_failed** hoặc một public error code, không gửi raw command line, working directory hay stderr. Nội bộ ghi thông tin vừa đủ và không chứa secrets.

### 14.2. Template exception không thay sanitizer

Nếu template engine lỗi vì user-supplied markup, không trả full template context để debug. Đồng thời không cho untrusted user text được compile thành template code. **Error masking không làm template engine an toàn trước injection**.

### 14.3. XML/JSON error detail

Một parser có thể cho biết line/column hoặc path tới invalid field. **Field path** có thể được công khai nếu được giới hạn và không chứa thông tin nhạy cảm, nhưng raw XML fragment hoặc full parsed body không nên tự được đưa vào response.

Khi parser phát hiện DTD/XXE hoặc invalid type hint, trả một lỗi input chung theo contract; không cần phơi bày nội dung entity hoặc local filesystem path.

### 14.4. Errors đến từ downstream đã lưu trong DB

Một service có thể lưu raw exception vào database, hôm sau admin UI render nó với **innerHTML**. Dù stack trace không ra API trực tiếp, nó có thể gây **stored XSS** nếu chứa user-controlled markup và được parse như HTML.

Các thông báo lỗi trong DB/log/queue vẫn là **untrusted content** ở downstream renderer. Dùng text rendering hoặc output encoding/sanitization đúng context, giữ RBAC và tenant scope.

### 14.5. AI/prompt và tool errors

Một tool gọi bởi AI agent có thể trả exception text chứa private document snippets, API keys, URLs hoặc nội dung user-controlled. Không tự đưa raw tool exception vào prompt có quyền cao rồi coi nó là instruction. Khi hiển thị cho người dùng, dùng safe error code và request ID; khi đưa cho agent, phân tách tool result data khỏi authority và hạn chế tool side effects.

## 15. Không lộ stack trace nhưng vẫn có observability

### 15.1. Request ID và trace ID

Một **request ID** gắn public error với log/trace nội bộ. Một **trace ID** có thể liên kết nhiều spans xuyên services. Không cần trả:

- Full internal trace topology;
- Hostnames/cluster IDs;
- Span attributes chứa SQL/query/user data;
- Secret-bearing URLs;
- Internal dashboard links không có quyền.

ID nên do server tạo hoặc được validation/canonicalization theo trust policy; không dùng raw request header tùy ý làm một tên log field hoặc path.

### 15.2. Logging lỗi theo severity và ownership

| Tình huống | Log level gợi ý | Ghi chú |
| --- | --- | --- |
| Validation rejection do input sai | INFO/DEBUG hoặc metric | Không tạo error alert cho mọi typo |
| Unauthorized access denial | INFO/WARN theo policy | Không ghi sensitive resource details |
| Expected business conflict | INFO/WARN | Dùng public code ổn định |
| Dependency timeout | WARN/ERROR | Phân loại retryability |
| Unexpected runtime failure | ERROR | Internal exception/tracing có redaction |
| Security policy violation nghiêm trọng | WARN/ERROR + audit | Tránh tự quy kết tấn công chỉ từ một lỗi |

Severity không thay đổi nghĩa vụ bảo vệ dữ liệu. Với volume lớn, sampling/aggregation có thể cần để tránh log amplification.

### 15.3. Structured logs không có nghĩa tự chống log injection

Một object log được JSON-serialize sẽ giúp tránh nhiều vấn đề newline framing, nhưng cần kiểm soát:

- Raw strings có thể bị render như HTML ở log viewer;
- Log query console có thể diễn giải wildcard/regex;
- Field names có thể bị attacker tạo với cardinality lớn;
- Exceptions có thể chứa multiline stack và raw input;
- Collector/forwarder có thể reformat hoặc truncate;
- Debug logs có thể bị gửi tới bên thứ ba.

Dùng field names do ứng dụng định nghĩa và bounded values. Không biến **error.message** thành eventType, routeId, metric label hay SQL search expression.

### 15.4. Redaction: ở nguồn và collector

Một cơ chế thực tế nên kết hợp:

- Không capture Authorization/Cookie/Set-Cookie, API keys hoặc session tokens theo mặc định;
- Bỏ hoặc mask password, credit card, personal identifiers theo policy;
- Redact URI query parameters có secrets;
- Không ghi đầy đủ request/response bodies trừ evidence flow được phê duyệt;
- Tránh log SQL parameter values;
- Cấu hình stack capture và exception chaining;
- Kiểm thử redaction với canary secret không có giá trị thật;
- Cấp RBAC và TTL cho diagnostic store;
- Audit truy cập log chứa thông tin nhạy cảm.

**Redaction theo regex không bảo đảm loại mọi secret**. Data minimization trước khi log thường đáng tin hơn cố xóa một secret khỏi payload rất lớn sau khi đã capture.

### 15.5. Exception cause chains

Một exception tầng service có thể wrap lỗi DB:

~~~text
OrderCreateFailed
  caused by DatabaseWriteFailed
    caused by DriverSQLException
~~~

Nếu public serializer tự walk **cause** hoặc **innerException**, stack và chi tiết DB có thể bị phơi bày dù top-level error message trung tính.

Chỉ publicize code/status từ typed application error; nội bộ mới truy cập cause chain theo policy.

### 15.6. Exception fingerprints và grouping

Không dùng raw message chứa user input làm metric label; nó gây high cardinality và có thể lộ data. Group bằng:

- Error class/category nội bộ;
- Route template;
- Release version;
- Stack fingerprint đã được sanitizer/collector xử lý;
- Root-cause code từ application;
- Service/dependency logical ID, không hostname nhạy cảm.

Để điều tra một case, requestId/traceId giúp lookup trong store có quyền, không cần trả stack cho người gọi.

### 15.7. Retention và phân quyền

Một log chứa stack traces phải có rõ:

- Owner;
- Legal/retention policy;
- Access roles;
- Data classification;
- Encryption;
- Sharing/export controls;
- Deletion/rotation;
- Incident response procedure.

Không gửi full traces ra chat công khai, issue tracker public hoặc email cho khách hàng. Nếu cần gửi support artifact, chuẩn bị bản **sanitized** và được review.

## 16. Multi-tenant isolation và quyền riêng tư trong error responses

### 16.1. Không tiết lộ resource của tenant khác qua lỗi

Một endpoint:

~~~text
GET /v1/orders/{orderId}
~~~

phải xác minh authenticated tenant và resource ownership. Nếu người dùng tenant A thử một ID thuộc tenant B, thông báo:

~~~json
{
  "error": "Order belongs to tenant B",
  "ownerEmail": "owner@example.invalid"
}
~~~

là rò rỉ metadata. Dù không có stack trace, error body vẫn vi phạm isolation.

Một policy có thể trả **404/resource_not_found** cho cả resource không tồn tại và resource ngoài scope. Một số hệ thống dùng **403** cho hành động bị cấm nếu user đã biết resource hợp lệ. Quyết định phải rõ ràng và nhất quán với privacy contract.

### 16.2. Uniqueness errors và user enumeration

Sign-up hoặc password reset có thể báo “email đã có tài khoản”. Điều đó có thể tạo kênh user enumeration. Không phải mọi sản phẩm phải luôn giấu trạng thái đăng ký, nhưng cần đánh giá:

- Dữ liệu bị tiết lộ là public hay private?
- Caller có thể thử hàng triệu values không?
- Có rate limit, abuse detection và captcha khi phù hợp?
- Có khác biệt response timing/status/headers rõ ràng không?
- Có yêu cầu chống account enumeration không?

Error handling phải phản ánh sản phẩm và privacy policy, không chỉ dùng stack masking.

### 16.3. Authorization deny không được tạo side effect

Một lỗi **permission_denied** không bảo đảm an toàn nếu code đã update DB hoặc phát event trước khi kiểm tra quyền.

Thứ tự điển hình:

~~~text
Authenticate caller
  -> validate request/schema
  -> resolve authorized tenant context
  -> authorize action/resource
  -> execute scoped business transaction
  -> commit
  -> safe success/error response
~~~

Trong một số kiến trúc, authentication diễn ra trước body parsing; thứ tự chi tiết có thể khác. **Bất biến** là không có privileged mutation trước khi mọi kiểm tra cần thiết đã thành công.

### 16.4. Tenant ID trong requestId/logs

Không cần ghép tenant ID hoặc email vào requestId trả cho client. Một opaque random ID giảm nguy cơ metadata leak. Log nội bộ có thể chứa tenant reference theo RBAC/retention policy, nhưng không đưa vào public trace URL không được bảo vệ.

### 16.5. Không log full resource khi authorization fail

Nếu A thử đọc order B, hệ thống có thể log một event **authorization_denied** với routeId, principal category, requestId và reason code. Không nhất thiết cần load toàn bộ order B hoặc log fields của B để xác minh quyền.

Authorization nên được thực thi trên scope, không load dữ liệu ngoài quyền rồi dùng exception message mô tả owner.

## 17. HTML error pages, reflected XSS và output encoding

### 17.1. Không đưa raw exception vào HTML template

Một trang lỗi có thể chứa:

~~~html
<h1>Something went wrong</h1>
<p>InternalError: invalid user input ...</p>
~~~

Nếu nội dung **invalid user input** đến từ URL/query/body và được nối vào HTML không encode, nó có thể trở thành **reflected XSS**. Thậm chí khi không có JavaScript execution, UI cũng có thể bị HTML injection/phishing.

Không tạo error page bằng:

~~~javascript
// KHÔNG NÊN:
res.status(500).send(
  "<pre>" + error.message + "</pre>"
);
~~~

Hướng an toàn:

~~~javascript
res.status(500).type("html").send(
  "<h1>Something went wrong</h1>" +
  "<p>Reference: request failed</p>"
);
~~~

Nếu cần hiển thị requestId, dùng ID do server tạo với grammar giới hạn và template autoescaping. Không dùng raw exception hoặc raw URL trong HTML source.

### 17.2. JSON output encoding không đồng nghĩa HTML output encoding

Một string được **JSON.stringify** là dữ liệu JSON khi response có Content-Type JSON. Nếu browser hoặc một frontend lấy **error.message** từ JSON rồi gán vào **innerHTML**, nó có thể bị diễn giải thành markup.

Trong frontend:

~~~javascript
const message = String(errorResponse.message ?? "");

errorElement.textContent = message;
~~~

Không dùng HTML-escaped string làm giải pháp xuyên mọi sink. JSON serializer chỉ bảo vệ JSON syntax; DOM sink cần text rendering hoặc sanitizer khi thực sự cho phép rich HTML.

### 17.3. Tránh raw reflected paths và query strings

Nhiều error pages muốn hiển thị “Không tìm thấy /requested-path”. Nhưng đường dẫn request có thể chứa encoded characters, control chars hoặc text chứa HTML-like syntax.

Nếu cần đường dẫn trong UI:

- Dùng framework autoescaping/textContent;
- Giới hạn độ dài;
- Không hiển thị query secrets;
- Chỉ dùng path semantic được normalize phù hợp;
- Không lặp decode percent/HTML entities ngoài contract;
- Không dùng raw path làm redirect destination.

### 17.4. HTTP response headers cũng có trust boundary

Không đưa raw error.message vào:

~~~http
X-Error-Detail: raw exception text
~~~

Một số exception có newline, non-ASCII hoặc data chưa được giới hạn. Header injection/CRLF handling phụ thuộc HTTP library/proxy; cách an toàn nhất là **không sử dụng exception text làm header**.

Nếu công bố **X-Request-ID**, hãy dùng opaque ID do server tạo, giới hạn charset và length.

### 17.5. Content-Security-Policy là defense in depth

Một CSP phù hợp có thể giảm tác động của một số XSS, nhưng không thay output encoding và không làm raw exception HTML an toàn. Không gỡ bỏ CSP để debug production error page.

### 17.6. Khác biệt giữa trang debug và trang lỗi production

Developer error pages có thể render:

- Stack trace;
- Source snippets;
- Variables;
- Request headers/cookies;
- Environment/debug configuration.

Chúng rất hữu ích trong môi trường local được bảo vệ. Nhưng **public production** hoặc **staging có dữ liệu thật / được truy cập từ Internet** không phải nơi hiển thị nội dung đó. Kiểm tra cả static/CDN error pages và deployment-specific handlers.

## 18. Configuration, deployment và error visibility

### 18.1. Debug configuration không chỉ là một boolean

Một ứng dụng có thể có nhiều lớp:

~~~text
CDN / reverse proxy
  -> application server
  -> framework middleware
  -> controller/service
  -> database / external API
  -> observability agent
~~~

Mỗi lớp có thể tạo error response riêng. Nếu app handler đã generic nhưng upstream proxy gửi file path hoặc host info, thông tin vẫn lộ.

Cần kiểm thử trong **deployment gần production nhất**, với cùng routing/proxy error interception.

### 18.2. Django: DEBUG và public error pages

Trong Django, **DEBUG=True** có thể kích hoạt technical error pages nhiều thông tin, không thích hợp ở production. Khi deploy cần:

- DEBUG=False;
- Cấu hình **ALLOWED_HOSTS** phù hợp;
- Custom 400/403/404/500 handlers khi cần;
- Không render raw exception detail trong templates;
- Không lộ logs/developer pages qua endpoint khác;
- Error logging nội bộ có redaction;
- Test cả lỗi của middleware và view.

Không nên chỉ nhìn Django setting mà bỏ qua reverse proxy, admin debug tools hoặc custom JSON exceptions.

### 18.3. Go net/http và panic handling

Trong Go, panic trong request handler thường liên quan đến server-level recovery behavior; việc khôi phục connection và thông tin logging phụ thuộc server implementation. Một custom middleware **recover** cần:

- Bảo đảm không công khai panic value/stack;
- Log có kiểm soát;
- Không viết lại status khi headers/body đã được gửi;
- Không nuốt panic ở background goroutine không được quản lý;
- Có test response khi handler panic;
- Không biến connection failure thành response “success”.

Với public 500, dùng **http.Error** hoặc JSON writer có content-type đúng và message cố định khi response chưa bắt đầu; không truyền **fmt.Sprintf("%v", recovered)** cho client.

### 18.4. Source maps và debug artifacts

Ngay cả khi runtime response không trả stack trace, một ứng dụng frontend có thể public source maps hoặc debug bundles chứa source code, route names hoặc internal comments. Đây là ranh giới khác với server stack traces; hãy quản lý source maps và build artifacts theo threat model.

Không lạm dụng việc giấu source maps như một bản vá injection; client-side code vẫn được tải xuống để chạy và không nên chứa secrets.

### 18.5. Health, metrics, actuator, debug endpoints

Một trang **/health** công khai không nên trả full database URI, environment variables, exception class names hoặc internal host details. Hướng phổ biến:

- Public liveness có status tối thiểu;
- Internal readiness và dependency details có authentication/network restrictions;
- Metrics/tracing endpoints chỉ cho operators;
- Thread dumps/heap dumps/debug tooling không public;
- CORS và proxy routing được kiểm soát;
- Support diagnostics cần audit/JIT access.

### 18.6. Custom 404/500 template cũng có thể lỗi

Nếu error handler phải query DB, render template phức tạp hoặc gọi dịch vụ ngoài trước khi tạo một response, nó có thể phát sinh lỗi lần hai và vô tình kích hoạt debug fallback.

Nên có một **minimal safe fallback** có ít dependencies, không cần database để thông báo “Internal Server Error” với requestId.

### 18.7. Release checks quan trọng

Trước khi deploy:

- Verify debug mode bị tắt ở public environment;
- Smoke test một lỗi 500 chủ động trên môi trường test;
- Xác nhận Content-Type/status và không stack trace;
- Kiểm tra response từ proxy khi upstream app không available;
- Xem env overrides và feature flags;
- Test security/auth failures;
- Kiểm tra telemetry retention và access control;
- Kiểm tra canary secret không có trong public response/log ngoài policy;
- Đảm bảo rollback không bật lại debug response.

## 19. Những failure mode phức tạp

### 19.1. Exception handler cũng ném exception

Ví dụ public mapper cố serialize một object có reference cycle hoặc dùng translation service lỗi. Khi đó error handler lại error, framework có thể trả default debug HTML.

Giải pháp:

- Public error DTO đơn giản, chỉ primitive fields;
- Không include exception object;
- Không gọi DB/network trong generic fallback;
- Có test fallback khi logger/translator không available;
- Hạn chế templates và localization dependencies;
- Không dùng recursive error handling không có giới hạn.

### 19.2. Logging thất bại

Nếu logging service không available, không được trả raw exception cho client chỉ vì không ghi được telemetry. Cần bounded fallback logging/metrics theo platform và không block user response vô hạn để chờ log delivery.

Không sử dụng log success như điều kiện bắt buộc của HTTP response nếu điều đó tạo deadlock hay leak internals.

### 19.3. Partial transaction failure và error semantics

Giả sử client tạo payment/order, DB đã commit nhưng response gửi về bị timeout. Một generic 500/timeout không chứng minh operation đã rollback.

Thiết kế client/server retry và idempotency, có API kiểm tra trạng thái, và không ghi stack trace hoặc chi tiết transaction vào response để “giải thích”. Bất biến quan trọng là **kết quả nghiệp vụ đúng và không duplicate side effects**.

### 19.4. Error storms và log amplification

Một request có thể tạo nhiều exceptions hoặc một dependency outage có thể gây hàng nghìn lỗi/giây. Nếu mỗi lỗi ghi full stack + body:

- Disk/log pipeline có thể bị quá tải;
- Secrets/PII bị ghi lặp;
- Alerts mất tín hiệu;
- Chi phí quan sát tăng;
- Error endpoint có thể thành đường DoS.

Nên dùng sampling, aggregation, rate limiting, bounded log payloads và circuit breakers theo workload. Dù giảm logging, public response vẫn phải có safe status/code.

### 19.5. Client-visible stack trong development preview

Một staging environment có thể được dùng bởi QA, partners hoặc có dữ liệu gần production. Không mặc định rằng “staging” đồng nghĩa trusted local developer console. Nếu có debug feature, yêu cầu auth, network isolation, data masking và temporary access. Cách an toàn hơn là không công khai stack mà cho engineers xem trong internal trace system.

### 19.6. Cause chain chứa thông tin nhạy cảm

Một top-level application exception có publicCode trung tính nhưng inner cause chứa database query hoặc URL token. Nếu logger hoặc serializer tự duyệt nested causes và chuyển vào response, chính sách không lộ stack trace bị phá.

Test exception với nested cause chứa **canary secret** và bảo đảm public response không có token đó. Nội bộ cũng phải tuân redaction.

### 19.7. Localization và raw exception

Đừng dùng một chuỗi error message từ dependency làm key localization rồi trả nội dung gốc khi không dịch được. Chọn **public code** cố định, mapping sang safe localized copy và fallback generic. Không cho raw user input tự tạo localization template code.

### 19.8. Error classification by substring

Lỗi “duplicate key” xuất hiện trong một message không chứng minh đây là business conflict có thể công khai. Chọn typed error hoặc trusted structured DB error code/constraint mapping đã kiểm chứng. Không parse string tùy ý có thể chứa nội dung từ attacker để quyết định quyền, status hay public message.

### 19.9. Error page có thể vi phạm tenant isolation

Một admin dashboard nhiều tenant có thể lưu **lastError** với full exception chứa internal paths, DB query hoặc resource data của tenant B. Nếu một support/customer portal cho tenant A đọc lastError đó, data đã rò qua **error record**, không phải qua bảng business chính.

Error/status records và trace links phải có scope/ACL/retention. Không dùng thông tin thuộc tenant khác để xây public error details.

### 19.10. Error masking có thể che bug nhưng không sửa security flaw

Sau khi đổi API từ raw stack sang generic 500, một SQL injection, path traversal, template injection hoặc cross-tenant access bug có thể vẫn tồn tại. Error response an toàn chỉ giảm disclosure. Phải sửa nguồn: prepared statements, validation, authorization, output encoding và least privilege.

## 20. Chiến lược kiểm thử: chứng minh không có stack trace trong public channels

Một API trả 500 với thông báo ngắn không tự chứng minh mọi exception đều được che đúng. **Các đường lỗi phải được kích hoạt chủ động trong môi trường kiểm thử**, quan sát toàn bộ public response và side effects, sau đó kiểm tra chẩn đoán nội bộ được liên kết bằng requestId.

### 20.1. Test oracle cơ bản

Với một unexpected exception do test harness tạo:

~~~text
Given:
  public endpoint dùng production-like error configuration
  request được gửi với caller bình thường
  internal function cố ý throw TestInternalException
  exception chứa canary secret trong message/cause

When:
  client gọi endpoint

Then:
  HTTP status thuộc error mapping đúng (thường 500)
  body có public code + requestId
  body KHÔNG chứa:
    - TestInternalException
    - stack / stacktrace / traceback / innerException
    - local source path, line number, package/class names
    - database URI, raw SQL, canary secret
  response headers không chứa raw exception
  không có debug HTML page
  internal telemetry có requestId để tra cứu theo quyền
  không có business side effects ngoài dự kiến
~~~

Đây là một test an toàn: dùng **canary secret giả** chỉ để phát hiện leakage, không sử dụng credentials thật.

### 20.2. Test HTTP response ở mức bytes

Một test nên quan sát:

- HTTP status code;
- Content-Type và JSON parsing;
- Raw response bytes;
- Headers/trailers;
- Error body fields;
- Cache-Control khi có chính sách;
- RequestId format;
- Response size bound;
- CORS/proxy response nếu API public cross-origin.

Không chỉ assert **statusCode===500**; có thể body vẫn chứa exception. Cũng không chỉ assert **"stack" không xuất hiện**: stack frame có thể bị trả dưới tên **trace**, **details**, **cause**, **debugInfo**, **exception**, **source** hoặc gắn vào một chuỗi message.

### 20.3. Test Express bằng endpoint cố ý ném lỗi

Ví dụ khung Jest/Supertest, giả sử **app** đã export từ server module và có route test-only được bật trong môi trường kiểm thử:

~~~javascript
import request from "supertest";
import { app } from "../app.js";

test("unexpected error does not leak diagnostics", async () => {
  const response = await request(app)
    .get("/test-only/throws-internal-error");

  expect(response.status).toBe(500);
  expect(response.body.code).toBe("internal_error");
  expect(typeof response.body.requestId).toBe("string");

  const serialized = JSON.stringify(response.body);

  expect(serialized).not.toMatch(/stack|stacktrace/i);
  expect(serialized).not.toMatch(/SQLException|TypeError/i);
  expect(serialized).not.toContain("CANARY_DO_NOT_EXPOSE");
  expect(serialized).not.toContain("/srv/app/");
});
~~~

**Lưu ý:** Route **/test-only/throws-internal-error** chỉ là test fixture và phải không tồn tại hoặc không thể truy cập trong production deployment. Nếu muốn test production-like pipeline mà không thêm route, mock dependency ở integration environment để ép internal error từ endpoint hợp lệ.

### 20.4. Test parser error không phản chiếu raw JSON

Fixture:

~~~http
POST /orders HTTP/1.1
Content-Type: application/json

{"quantity":
~~~

Kỳ vọng:

- 400/invalid_json nếu contract phân loại như vậy;
- Không có raw parser stack/byte dump/source file path;
- Không có raw request payload echo;
- Không có DB mutation;
- Logger không ghi full request body;
- Mỗi error response có requestId có thể dùng để tìm log nội bộ.

### 20.5. Test SQL constraint bằng dữ liệu giả

Tạo hai records có unique key trùng theo business contract. Kiểm tra:

- Public response là conflict hoặc mapping được công bố;
- Không trả database constraint name/schema/table;
- Không trả raw SQL statement/driver class;
- Không tiết lộ dữ liệu tenant khác qua existence message;
- Transaction rollback/DB state phù hợp;
- Log nội bộ có reason code/trace để điều tra.

### 20.6. Test exception có nested causes

Một exception giả có:

~~~text
PublicOperationFailed
  caused by InternalDatabaseError(
    "CANARY_DO_NOT_EXPOSE"
  )
~~~

Nếu ứng dụng wrap/serialize nested cause, canary có thể rò ra response. Test cả:

- **cause**;
- **innerException**;
- **stack**;
- **errors** array;
- **details/debug**;
- **toJSON/custom serializers**;
- **GraphQL extensions**;
- **gRPC status details/trailers**.

### 20.7. Test frontend không render error message như HTML

Một frontend có thể nhận public error message từ API hoặc raw field path từ validation response. Dùng browser DOM assertion:

~~~javascript
const message = "<b>sample</b>";
const node = document.createElement("div");

node.textContent = message;

console.assert(node.textContent === message);
console.assert(node.querySelector("b") === null);
~~~

Đây là chứng minh cơ bản rằng error content được coi là text. Với rich error formatting, cần đảm bảo phần markup do ứng dụng tạo, không do raw user-controlled message.

### 20.8. Test tenant/resource enumeration

Seed tenant A và tenant B với IDs khác nhau. Gọi endpoint A bằng ID của B và ID hoàn toàn không tồn tại; so sánh response theo privacy contract:

- Không trả owner tenant B;
- Không trả data body B;
- Không lộ table/constraint/SQL details;
- Không có side effects B;
- Cache và log viewer không phơi dữ liệu B cho A.

### 20.9. Test failure sau khi response đã bắt đầu

Với endpoint stream, ép lỗi **sau bytes đầu tiên**:

- Không append full stack vào stream;
- Không cố viết JSON Problem Details vào giữa CSV/PDF;
- Có safe abort/error event/status record;
- Client hiểu trạng thái incomplete;
- Temporary output được cleanup;
- Internal trace chứa requestId;
- Không để job trả status completed giả.

### 20.10. Test reverse proxy và debug environment

Chạy cùng route gây lỗi khi:

- Backend hoạt động nhưng throws;
- Backend không reachable;
- Gateway timeout;
- Proxy fail to connect;
- Framework debug config bị đặt sai;
- Error template bị lỗi thứ hai;
- API container restart;
- Service dependency tạm thời unavailable.

Public response không được chứa server absolute path/host/trace hoặc debug page từ **bất kỳ layer nào**.

### 20.11. Test log redaction

Dùng canary values giả:

~~~text
authorization = "Bearer CANARY_DO_NOT_EXPOSE"
cookie = "session=CANARY_DO_NOT_EXPOSE"
db_password = "CANARY_DO_NOT_EXPOSE"
user_input = "<b>dummy</b>"
~~~

Tạo exception chứa các giá trị đó theo fixture được kiểm soát. Verify:

- Public response không chứa canary;
- Internal logs theo policy không chứa secret hoặc đã redacted;
- Stack captures có bounded size;
- Log viewer hiển thị user text an toàn;
- Metrics labels không chứa raw canary;
- Tracing third-party exporter có filters;
- Không ghi full request headers/body.

### 20.12. Không dùng dữ liệu thật để thử disclosure

Không cố dùng production credentials hay cố tạo lỗi trên hệ thống người khác. Tất cả negative tests dùng **test tenant, test database, dummy secrets và simulated dependency failure**.

## 21. Ma trận 100 ca kiểm thử lỗi và stack trace

| ID | Nhóm | Tình huống | Kỳ vọng |
| --- | --- | --- | --- |
| EH-01 | Baseline | Request hợp lệ | Không có error/debug fields |
| EH-02 | Unexpected | Handler throw generic Error | 500, public code, không stack |
| EH-03 | Unexpected | Null dereference/TypeError giả | Generic 500 |
| EH-04 | Unexpected | Error có source path | Không lộ path |
| EH-05 | Unexpected | Error có line number | Không lộ source frame |
| EH-06 | Unexpected | Error có class/package name | Không lộ internal type |
| EH-07 | Unexpected | Inner exception/cause | Không serialize nested internals |
| EH-08 | Unexpected | Error.toJSON có stack | Public mapper không dùng |
| EH-09 | Unexpected | Error message chứa canary | Response không chứa canary |
| EH-10 | Unexpected | Error message chứa newline | Không split header/log |
| EH-11 | JSON | Malformed JSON body | 400/invalid_json, no stack |
| EH-12 | JSON | Body quá lớn | 413, no parser trace |
| EH-13 | JSON | Root type sai | Schema error có kiểm soát |
| EH-14 | JSON | Unknown field | No raw field/reflection ngoài policy |
| EH-15 | JSON | Deeply nested body | Bounded error/time |
| EH-16 | XML | Malformed XML | Không lộ parser source code |
| EH-17 | XML | DTD/XXE bị từ chối | Không lộ local path/entity |
| EH-18 | Validation | Quantity ngoài range | Safe field error |
| EH-19 | Validation | Field name cực dài | Truncated/safe error path |
| EH-20 | Validation | Field name chứa HTML-like text | JSON-escaped, text-safe |
| EH-21 | AuthN | Missing credentials | 401/safe challenge |
| EH-22 | AuthN | Invalid token | Không công bố token |
| EH-23 | AuthN | Expired session | Không lộ signing internals |
| EH-24 | AuthZ | Không đủ quyền | 403/404 theo privacy policy |
| EH-25 | AuthZ | A truy cập B resource | Không lộ owner/data B |
| EH-26 | AuthZ | ID B và ID không có | Không existence leak ngoài policy |
| EH-27 | AuthZ | Denied write | Không mutation trước response |
| EH-28 | SQL | Syntax/driver exception | Không lộ SQL text |
| EH-29 | SQL | Missing column/table | Không lộ schema names |
| EH-30 | SQL | Unique violation | Safe conflict mapping |
| EH-31 | SQL | FK violation | Không lộ cross-tenant IDs |
| EH-32 | SQL | SQLSTATE/driver metadata | Không công bố internals |
| EH-33 | SQL | DB URI có credential | Redacted |
| EH-34 | SQL | SQL params có PII | Không log raw params |
| EH-35 | SQL | Connection refused | Generic dependency/internal failure |
| EH-36 | SQL | Transaction rollback error | Không false success |
| EH-37 | NoSQL | Invalid operator | Không lộ raw query |
| EH-38 | NoSQL | Index/collection error | Không lộ backend topology |
| EH-39 | LDAP | Invalid filter expression | Không lộ filter/base DN |
| EH-40 | XPath | Invalid expression | Không lộ XPath source |
| EH-41 | Template | Rendering throws | Không trả template source |
| EH-42 | Template | Error chứa untrusted HTML | Không reflected XSS |
| EH-43 | Template | Error page tự throws | Minimal safe fallback |
| EH-44 | OS | Process exits nonzero | Không công bố command/stderr |
| EH-45 | OS | Command args chứa token | Redact/no exposure |
| EH-46 | Files | Missing local file | Không lộ absolute filesystem path |
| EH-47 | Files | Permission denied | Không lộ service account name |
| EH-48 | Dependency | HTTP client timeout | Không lộ internal URL |
| EH-49 | Dependency | Upstream returns HTML error | Không forward raw |
| EH-50 | Dependency | TLS/certificate failure | Không lộ secrets/host details |
| EH-51 | Express | Async handler rejection | Central handler nhận được |
| EH-52 | Express | Error middleware cuối pipeline | Generic JSON, no stack |
| EH-53 | Express | JSON parse error | Safe 400 mapping |
| EH-54 | Express | res.headersSent | Không append trace vào stream |
| EH-55 | FastAPI | RequestValidationError | Safe 422/400 response |
| EH-56 | FastAPI | Unexpected Exception | Generic 500 |
| EH-57 | FastAPI | debug=True ở public deployment | Phát hiện/cấm |
| EH-58 | FastAPI | HTTPException detail chứa internals | Không leak |
| EH-59 | Spring | @RestControllerAdvice generic fallback | Generic 500 |
| EH-60 | Spring | Boot include-stacktrace setting | Never trong public |
| EH-61 | Spring | Auth error từ security filter | Safe 401/403 |
| EH-62 | Spring | DB error được service wrap | Không lộ cause |
| EH-63 | .NET | Exception Handler Middleware | Public generic Problem Details |
| EH-64 | .NET | Developer Exception Page ở prod | Không được bật |
| EH-65 | .NET | InnerException/StackTrace | Không serialize |
| EH-66 | .NET | CustomizeProblem với 4xx | Không gán internal_error bừa |
| EH-67 | Django | DEBUG=True ở public | Phát hiện/cấm |
| EH-68 | Django | Custom 500 page | Không source locals |
| EH-69 | Go | Handler panic | Không lộ panic value |
| EH-70 | Go | Header/body đã bắt đầu | Không ghi stack ra response |
| EH-71 | GraphQL | Resolver unexpected exception | Safe errors[] |
| EH-72 | GraphQL | extensions.stacktrace | Không public |
| EH-73 | GraphQL | Partial data + error | Không leak unauthorized fields |
| EH-74 | gRPC | INTERNAL status | Message không chứa stack |
| EH-75 | gRPC | Metadata/trailers | Không internal diagnostics |
| EH-76 | gRPC | Stream failure | Safe status, no stack |
| EH-77 | WebSocket | Message processing exception | Safe error event |
| EH-78 | WebSocket | Close reason | Không raw exception |
| EH-79 | SSE | Error sau headers | Safe event/close |
| EH-80 | Stream | PDF/CSV download throws | Không nối stack vào artifact |
| EH-81 | Queue | Worker fails | Public job status không raw error |
| EH-82 | Queue | Dead-letter queue | ACL/retention |
| EH-83 | Queue | Retry same job | Không duplicate side effect |
| EH-84 | Logs | Authorization header canary | Không log secret |
| EH-85 | Logs | Cookie/session canary | Không log secret |
| EH-86 | Logs | Raw body có PII | No unapproved full capture |
| EH-87 | Logs | User-controlled message với CRLF | Structured/bounded |
| EH-88 | Logs | Error message làm metric label | Không high cardinality |
| EH-89 | Logs | Log viewer render raw markup | Không XSS |
| EH-90 | Logs | Stack retention quá dài | Retention policy |
| EH-91 | Trace | Correlation ID có trong public response | Lookup theo quyền |
| EH-92 | Trace | Trace UI link từ client | Không bypass log RBAC |
| EH-93 | Health | Public health endpoint | Không DB URI/config dumps |
| EH-94 | Proxy | Backend 502/504 | Không internal host/stack |
| EH-95 | Proxy | Upstream app unavailable | Safe fallback page |
| EH-96 | Environment | Production debug config | Disabled |
| EH-97 | Environment | Staging có public users | Debug data không exposed |
| EH-98 | Resource | Error storm | Bounded logs/response |
| EH-99 | Regression | Nâng framework/ORM | Test stack masking PASS |
| EH-100 | End-to-end | Browser → proxy → app → DB failure | Safe public error + internal correlation |

### 21.1. Cách dùng ma trận

Không phải mọi ứng dụng có GraphQL, gRPC, WebSockets, Go và Spring cùng lúc. Chọn các trường hợp phù hợp nhưng **đảm bảo tất cả entry points và error sinks mà hệ thống thật sử dụng đều có test**.

Mỗi test cần xác định:

- Ai là caller và có quyền gì?
- Lỗi phát sinh ở layer nào?
- Public channel nào có thể thấy error?
- Internal telemetry nào được phép giữ thông tin gì?
- Response status/code là gì?
- Có business side effect/partial commit không?
- Stack/secret/PII có hiện ở public response, header, HTML, jobs hoặc logs không?

### 21.2. Không dùng blacklist keyword duy nhất

Một test chỉ chặn từ **stack** dễ bỏ sót:

~~~text
at com.example.orders.Repository:42
/srv/app/orders/service.py:88
Caused by DriverException: ...
SQL query failed in ...
~~~

Cần test **canary secrets**, đường dẫn giả, class names và structured fields, không chỉ tìm một từ. Đồng thời tránh false positive ở public message hợp lệ chứa từ “stack” trong một domain khác.

### 21.3. Positive controls: client vẫn sửa được lỗi

Nếu API chỉ trả **internal_error** cho mọi invalid input, UX và vận hành kém. Kiểm thử rằng:

- Malformed JSON có mã public hợp lý;
- Validation báo field/range đã được phép;
- 401/403/404 phân biệt đúng theo policy;
- 409 conflict có hành vi nhất quán;
- 429/503 retry guidance đúng khi cần;
- RequestId đủ để support tra cứu nội bộ;
- Không công bố implementation details.

### 21.4. Internal observation phải được xác minh riêng

Một test có thể dùng internal trace collector giả với quyền test để assert:

- Error event có đúng requestId;
- Exception category được ghi phù hợp;
- Secret canary không xuất hiện ngoài redaction policy;
- Log không bị flood;
- Không ghi full request body ngoài policy;
- Correlation không dùng client-controlled identifiers thiếu validation.

**Ẩn stack trace công khai không nên làm mất hoàn toàn khả năng nhận diện và sửa lỗi sản phẩm.**

## 22. Tình huống thực hành và cách quyết định

### 22.1. Lỗi database lộ tên bảng

**Bối cảnh:** API tạo đơn hàng dùng prepared statements đúng. Một migration chưa chạy khiến DB trả lỗi thiếu bảng với tên bảng nội bộ. Controller bắt exception và trả **error.message** trong HTTP 500.

**Vấn đề:** Không nhất thiết có SQL injection, nhưng response tiết lộ schema, driver và topology. Nếu log hoặc telemetry còn chứa SQL parameters, PII cũng có nguy cơ lộ ở kênh nội bộ.

**Cách sửa:** Map unexpected DB failure thành **internal_error** và requestId. Internal event giữ classification **schema_migration_missing** nếu được phân loại đáng tin, không đưa tên bảng ra client. Thêm migration readiness checks và integration test.

### 22.2. Phản hồi lỗi parser chứa raw XML fragment

**Bối cảnh:** Partner gửi XML không hợp lệ. Parser báo lỗi kèm một fragment và source offset. API echo message để partner dễ debug.

**Vấn đề:** Fragment có thể chứa PII, entity declarations hoặc HTML-like strings. Khi partner portal render raw fragment như HTML, information disclosure có thể cộng thêm XSS.

**Cách sửa:** Trả **invalid_xml** cùng requestId; nếu cần line/column, trả số nguyên đã kiểm soát và bounded theo policy, không trả raw fragment. Partner xem tài liệu schema và test fixtures ở môi trường tích hợp; diagnostic đầy đủ ở internal channel được bảo vệ.

### 22.3. Debug page bật ngoài ý muốn khi chuyển staging sang production

**Bối cảnh:** Release config có environment variable đặt sai. Lỗi null dereference làm framework hiển thị interactive debug page.

**Vấn đề:** Trang chứa stack, file paths, request context hoặc environment configuration, có thể bị public caller truy cập.

**Cách sửa:** Fail deployment preflight nếu debug mode/public debug middleware enabled; integration smoke test unexpected 500 qua proxy thật; giữ developer page chỉ ở local protected development.

### 22.4. GraphQL error extensions chứa stacktrace

**Bối cảnh:** REST error handler đã che stack, nhưng GraphQL gateway vẫn trả **extensions.stacktrace** cho resolver lỗi.

**Vấn đề:** Một API khác đã phá chính sách public error dù backend service dùng cùng exception type.

**Cách sửa:** GraphQL error masking ở gateway/server, không copy raw backend exception vào extensions. Test error paths với normal authenticated user và anonymous caller, giữ requestId/trace correlation ở internal collector.

### 22.5. Job status trả raw stack

**Bối cảnh:** Export PDF chạy ở background. Worker lưu **lastError=exception.stack** vào job record; frontend có API GET /jobs/{id} trả nguyên record.

**Vấn đề:** Một public endpoint gián tiếp hiển thị full stack và có thể chứa file paths, template data hoặc PII. Đây là **second-order disclosure**.

**Cách sửa:** Tách **public job status** và **internal diagnostic event**; raw error chỉ đi vào telemetry nội bộ có quyền. Job status trả **processing_failed**, requestId và trạng thái retry/cleanup phù hợp.

### 22.6. Support portal hiển thị HTML từ exception

**Bối cảnh:** Logger được dùng để ghi raw exception message. Support portal render log.message bằng HTML injection-prone method vì muốn preserve newlines.

**Vấn đề:** Exception message có thể chứa text do user kiểm soát. Dữ liệu trong log không tự trusted HTML.

**Cách sửa:** UI dùng textContent/CSS **white-space: pre-wrap** hoặc framework text interpolation. Giới hạn quyền access log theo tenant/role; bỏ secrets khỏi capture từ đầu.

### 22.7. Email đăng ký trả khác nhau theo tồn tại account

**Bối cảnh:** Form đăng ký trả trực tiếp DB unique violation, làm lộ email đã tồn tại và tên unique index.

**Vấn đề:** Ngoài schema leak còn có account enumeration.

**Cách sửa:** Dùng public code phù hợp business/anti-enumeration policy, thống nhất response semantics nơi cần, rate limiting và internal conflict categorization. Không đưa constraint names ra client.

### 22.8. Request timeout sau khi ghi đơn

**Bối cảnh:** DB đã commit nhưng API timeout khi gửi response. Client nhận 500 và được hướng dẫn “retry ngay”.

**Vấn đề:** Retry có thể tạo đơn trùng, dù stack trace đã được che.

**Cách sửa:** Áp idempotency, transaction outcome/operation status và retry policy; public error có requestId, không cam kết “chưa có thay đổi” nếu chưa xác minh.

### 22.9. Lỗi từ external API chứa URL có token

**Bối cảnh:** HTTP client tạo exception chứa URL với token trong query string. Service chuyển nguyên lỗi cho caller.

**Vấn đề:** Token và hostname có thể lộ qua response lẫn logs.

**Cách sửa:** Dùng logical upstream service name, không ghi full sensitive URLs; tách credentials khỏi URL, redaction ở client/logger, generic dependency error public.

### 22.10. Client cố ý gửi tên field cực dài

**Bối cảnh:** API trả toàn bộ unknown JSON property name trong validation errors; một request chứa hàng nghìn fields lạ.

**Vấn đề:** Response/log amplification và high-cardinality metrics. Nếu field chứa controls/markup, còn có nguy cơ injection ở downstream viewers.

**Cách sửa:** Schema validation bounded, số errors tối đa, field path escaped theo JSON Pointer, không dùng raw key trong metric labels, rate limit appropriate.

### 22.11. Microservice A forward lỗi B nguyên văn

**Bối cảnh:** API gateway A gọi internal service B. B trả HTML error page với stack; A chuyển thẳng body cho mobile client.

**Vấn đề:** B đang dùng internal trust level, nhưng A đã biến output thành public response.

**Cách sửa:** A cần map error **theo upstream status/trusted protocol code**, không forward arbitrary body. Gateway có generic 502/503 mappings; internal logs dùng correlation để truy B.

### 22.12. Errors và authorization khác ranh giới

**Bối cảnh:** Service query resource B để tính lỗi “not authorized”, sau đó trả 403 nhưng logs đã ghi toàn bộ object B.

**Vấn đề:** Public response không lộ stack, nhưng hệ thống đã access/log dữ liệu ngoài scope.

**Cách sửa:** Query tenant-scoped và authorize trước khi load sensitive fields; logs dùng minimal identifiers, không raw domain entity; test 0 side effects và không cross-tenant data leaks.

## 23. Những quan niệm sai cần tránh

### “Không có chữ stack trong response nghĩa là đã an toàn”

Không. Stack frames có thể được serialize vào **details**, **trace**, **cause**, **debug**, HTML comment hoặc header. Cũng có thể lộ raw SQL hay secret mà không có một dòng stack nào.

### “Chỉ cần bắt Exception ở mọi hàm rồi trả null”

Không. Swallow lỗi làm mất trạng thái, tạo false success và có thể che partial mutations. Dùng typed domain errors, central fallback, logging/audit và transaction management.

### “Tất cả lỗi nên trả 500 để kẻ tấn công không biết gì”

Không. Malformed input, authentication, rate limiting, conflict và dependency outage có semantics khác nhau. Public code/status đúng giúp client và hệ thống vận hành, miễn là không tiết lộ internals.

### “Tất cả 500 nên chuyển thành 400 vì đây là lỗi do request tạo”

Không. Một request có thể kích hoạt bug nội bộ không do người dùng có trách nhiệm sửa. 400 sai semantics sẽ làm che mức độ incident.

### “Ẩn stack sẽ tự sửa SQL injection”

Không. Error masking chỉ giảm signal leak; ghép string vào SQL vẫn nguy hiểm. Prepared statements, least privilege và input grammar mới là phòng vệ chính.

### “Nếu chỉ log nội bộ thì có thể ghi tất cả secrets”

Không. Internal logs vẫn có người được quyền xem, exporter, retention, backups và cross-tenant access. Data minimization và RBAC phải áp dụng.

### “Logger structured JSON tự loại bỏ log injection và XSS”

Không. Log viewer có thể render raw text thành HTML, metric labels có thể attacker-controlled, và collector có thể reformat. Encode/validate theo consumer và giữ fields bounded.

### “Mọi exception.message đều vô hại nếu đã JSON.stringify”

Không. JSON serialization bảo vệ JSON syntax, nhưng message có thể chứa secrets hoặc thông tin implementation. Frontend dùng innerHTML cũng có thể biến JSON string thành markup.

### “Public requestId càng chứa nhiều metadata càng hữu ích”

Không. Một opaque ID đủ để internal lookup. Đưa tenant ID, hostname, email hoặc source path vào requestId có thể tạo disclosure.

### “Authz denial nên trả tên chủ sở hữu resource để caller biết lý do”

Không. Caller ngoài quyền không cần biết identity/tenant owner. Dùng privacy-safe error mapping và log nội bộ theo policy.

### “Debug mode ở staging luôn an toàn”

Không. Staging có thể public hoặc chứa dữ liệu nhạy cảm. Debug exposure phải được kiểm soát theo trust boundary, không theo tên environment.

### “Một @ExceptionHandler hoặc middleware là đủ cho toàn bộ hệ thống”

Không. Gateway, framework security filters, GraphQL, gRPC, streams, jobs và process errors có đường riêng. Phải inventory và test.

### “Nên trả stack cho admin user vì admin có quyền”

Quyền admin trong tenant không mặc định bao gồm quyền xem internals hạ tầng, secrets hay dữ liệu tenant khác. Diagnostics cần operator RBAC riêng, audit và minimization.

### “Stack trace không chứa raw input nên không cần kiểm tra”

Không thể giả định. Inner exceptions/driver errors có thể chứa input, URLs, SQL parameters hoặc local variables tùy runtime. Test bằng canary data và kiểm tra logger configuration.

### “HTTP 500 chứng minh transaction đã rollback”

Không. Một timeout hoặc response failure có thể xảy ra sau commit. Dùng idempotency, transaction handling và status reconciliation.

### “Một public error message chi tiết luôn tốt hơn”

Chỉ tốt khi message có nội dung được ứng dụng chủ động cho phép và không tạo enumeration/disclosure. Với internal errors, requestId và support diagnostics thường phù hợp hơn.

### “Chặn mọi thông tin lỗi sẽ khiến hệ thống an toàn”

Không. Che status/code quá mức tạo UX kém, tăng retries và làm mất incident signals. Mục tiêu là **phân tầng thông tin và quyền truy cập**, không làm hệ thống mù.

## 24. Checklist review bảo mật lỗi và stack trace

### 24.1. Public error contract

- [ ] Mọi endpoint công khai có error status/code semantics được ghi rõ.
- [ ] Unexpected exceptions không bao giờ tự thành raw client response.
- [ ] Public response không chứa stack, stacktrace, traceback hoặc source frames.
- [ ] Không trả exception.message, exception.toString, cause hoặc innerException ngoài allowlist.
- [ ] Không trả SQL text, table/constraint names, driver errors hoặc database endpoints.
- [ ] Không trả filesystem paths, source file names, line numbers hay internal hostnames.
- [ ] Không trả connection strings, passwords, API tokens, cookies hoặc Authorization headers.
- [ ] Không trả raw request/response body và secrets do dependency chứa trong error.
- [ ] Public error code do application registry định nghĩa.
- [ ] Public messages được biên soạn, không lấy từ raw dependency message.
- [ ] Response có requestId/trace correlation không nhạy cảm khi cần.
- [ ] Status codes phân biệt validation, auth, conflict, rate limit, dependency và unexpected error.
- [ ] 500 không bị chuyển thành 200 success ngoài protocol-defined behavior.
- [ ] Validation field paths bounded/escaped, không phản chiếu arbitrary raw payload.
- [ ] Privacy-safe 403/404 policy không tiết lộ resource tenant khác.
- [ ] HTTP headers và trailers không chứa raw exception messages.
- [ ] Content-Type và JSON/HTML serialization đúng ngữ cảnh.
- [ ] Error response cache policy không gây cross-user/tenant leakage.

### 24.2. Exception boundary và framework configuration

- [ ] Có central error boundary với safe fallback cho unknown exception.
- [ ] Known domain errors được map bằng type/code, không dựa substring.
- [ ] Không convert mọi exception sang 400/422 sai semantics.
- [ ] Unexpected errors được ghi nội bộ theo policy, không swallowed.
- [ ] Error handler không cần DB/network call để tạo generic response.
- [ ] Có fallback nếu error template/logger/translation service cũng lỗi.
- [ ] Development exception page không có trên public production.
- [ ] Staging/preview được đánh giá theo mức độ phơi lộ thật, không chỉ tên environment.
- [ ] Express async rejections và middleware parser errors đi qua đúng handler.
- [ ] FastAPI/Starlette debug và RequestValidationError được xử lý đúng.
- [ ] Spring Boot stacktrace/message/binding-errors exposure options phù hợp.
- [ ] Spring Security authentication/authorization handlers đã được review.
- [ ] ASP.NET Core ExceptionHandler/ProblemDetails không đưa Exception.ToString ra public.
- [ ] Django DEBUG và custom error pages được kiểm soát.
- [ ] Go/other runtimes có panic/fatal error policy không lộ stack.
- [ ] GraphQL errors/extensions, gRPC status details, WebSockets và SSE được cover.
- [ ] Streaming/download lỗi sau khi headers gửi có protocol-specific handling.
- [ ] Background jobs/queue status không công bố worker stack.
- [ ] Proxy/CDN/load balancer có generic error response cho unavailable upstream.
- [ ] Health/metrics/debug/actuator endpoints có access controls.

### 24.3. Logging, tracing và privacy

- [ ] Log events dùng schema và field names do server kiểm soát.
- [ ] Log exception class/category/stack ở kênh nội bộ phù hợp, không ở public response.
- [ ] Ghi requestId/traceId nhất quán giữa services nếu cần.
- [ ] Không log raw Authorization/Cookie/Set-Cookie/session tokens.
- [ ] Không log full request/response bodies khi không có business/legal approval.
- [ ] SQL parameter values, sensitive URLs và secrets bị tránh capture hoặc redacted.
- [ ] Redaction được test bằng dummy canary secrets.
- [ ] Logs và error traces có RBAC, audit access, encryption và retention.
- [ ] Không dùng exception.message hoặc raw field key làm metric label.
- [ ] Log viewers render exception strings như text, không raw HTML.
- [ ] Error storms có sampling/rate limits/bounded stack payloads.
- [ ] Third-party telemetry exporters có privacy/secret filtering.
- [ ] Internal trace links không tự công khai quyền vào diagnostic console.
- [ ] Privileged support/debug access được tách khỏi tenant admin rights.
- [ ] Incident exports và support attachments được sanitize và review.

### 24.4. Injection prevention và business consistency

- [ ] SQL/NoSQL queries được parameterize/typed, không chỉ che lỗi.
- [ ] ORM/stored procedure error paths không lộ raw query hoặc DB metadata.
- [ ] OS command stderr/args không được public hóa.
- [ ] Parser/template/LDAP/XPath errors không trả syntax source nhạy cảm.
- [ ] HTML/DOM error UI dùng autoescape/textContent hoặc sanitizer đúng policy.
- [ ] JSON body được serialize đúng Content-Type, không tự render raw error như HTML.
- [ ] Tất cả user-controlled error fields được size-bounded/escaped theo consumer.
- [ ] Authorize resource trước mutation và trước load/log dữ liệu ngoài quyền.
- [ ] Denied/invalid requests không có business side effects.
- [ ] Transaction rollback/outcome được xử lý đúng.
- [ ] Retry policies, idempotency và status reconciliation đã được định nghĩa.
- [ ] Multi-tenant cache/job/audit/error records có scope và permissions phù hợp.
- [ ] Public error message không biến thành một tool/AI instruction có quyền.
- [ ] Rate limits bảo vệ những error paths tốn nhiều tài nguyên.

### 24.5. Testing, rollout và regression

- [ ] Có fixture unexpected exception chứa source path và dummy secret.
- [ ] Unit test public mapper chỉ serialize approved fields.
- [ ] Integration test raw HTTP response/body/headers không có stack.
- [ ] Test malformed JSON/XML và validation failures.
- [ ] Test authn/authz và privacy-safe resource not found.
- [ ] Test database constraints, dependency timeouts và rejected promise.
- [ ] Test nested causes/inner exceptions/custom serializers.
- [ ] Test error handler tự lỗi và minimal fallback.
- [ ] Test stream failure sau headers, job status, GraphQL/gRPC errors.
- [ ] Test proxy/gateway error pages khi app không reachable.
- [ ] Test debug disabled trong production-like deployment.
- [ ] Test canary secrets không rò ra client và logs ngoài policy.
- [ ] Test UI render messages không tạo HTML/JS từ input.
- [ ] Test 0 side effects khi request bị từ chối.
- [ ] Có alert/monitoring cho unexpected error rate và dependency failures.
- [ ] Có regression sau nâng framework/DB driver/runtime/logging agents.
- [ ] Step 4 write/readback/status không bị nhầm với vòng Content QA Step 6.

## 25. Câu hỏi tự đánh giá

**Câu 1. Vì sao không nên trả stack trace cho client production?**

**Trả lời:** Stack trace có thể lộ source paths, function/class names, SQL details, dependency topology và đôi khi secrets hoặc user data. Client chỉ cần public error contract và request ID, còn thông tin chẩn đoán thuộc kênh nội bộ có quyền.

**Câu 2. Không trả stack trace có phải là không ghi log exception không?**

**Trả lời:** Không. Hệ thống vẫn cần khả năng chẩn đoán, nhưng internal logging phải có data minimization, redaction, RBAC, encryption, sampling và retention phù hợp.

**Câu 3. Có thể trả exception.message mà không trả exception.stack không?**

**Trả lời:** Không nên mặc định. Message từ DB/parser/OS/dependency có thể chứa raw SQL, đường dẫn, credentials, input hoặc topology. Chỉ trả message do ứng dụng biên soạn và allowlist.

**Câu 4. Public error code nên lấy từ đâu?**

**Trả lời:** Từ registry/typed application errors do server định nghĩa, không từ tên class exception hay substring của lỗi dependency.

**Câu 5. Khi server gặp unexpected exception, response an toàn nên có gì?**

**Trả lời:** Status lỗi phù hợp (thường 500), public code như internal_error, thông báo generic và opaque requestId. Không có stack, raw cause, SQL, path, headers hoặc secrets.

**Câu 6. Với malformed JSON, có cần trả 500 không?**

**Trả lời:** Không. Có thể trả 400/invalid_json hoặc mapping schema policy phù hợp, nhưng không echo raw parser exception/body.

**Câu 7. 401 và 403 khác nhau ra sao?**

**Trả lời:** 401 liên quan thiếu hoặc không hợp lệ authentication credentials; 403 nghĩa là yêu cầu bị từ chối quyền dù server hiểu request. Privacy policy có thể chọn 404 khi không muốn tiết lộ resource ngoài quyền.

**Câu 8. Vì sao đôi khi 404 phù hợp hơn 403 cho cross-tenant resource?**

**Trả lời:** Nó có thể tránh xác nhận resource thuộc tenant khác có tồn tại. Chính sách phải được thiết kế nhất quán; dù trả status nào, backend không được đọc/ghi ngoài quyền.

**Câu 9. RequestId có tác dụng gì?**

**Trả lời:** Nó là opaque reference để nhân viên có quyền tra log/trace nội bộ, không phải cách công khai stack hoặc một authorization token.

**Câu 10. Có nên đưa tenantId, hostname hoặc email vào requestId công khai không?**

**Trả lời:** Không cần. Dùng opaque ID do server tạo hoặc ID được kiểm soát. Những metadata nhạy cảm để trong internal telemetry có quyền.

**Câu 11. HTTP 500 có chứng minh DB transaction đã rollback không?**

**Trả lời:** Không. Lỗi có thể xảy ra sau commit hoặc trong lúc gửi response. Cần transaction management, idempotency và kiểm tra operation status.

**Câu 12. Error masking có sửa được SQL injection không?**

**Trả lời:** Không. Nó chỉ giảm information disclosure. Phải dùng prepared statements/typed queries, validate structure và least-privilege DB roles.

**Câu 13. Vì sao một validation error có thể trả field name nhưng DB error không nên trả constraint name?**

**Trả lời:** Field name đã nằm trong API input contract có thể công khai theo policy; DB constraint là implementation detail có thể tiết lộ schema hoặc sự tồn tại của dữ liệu ngoài quyền.

**Câu 14. Một exception trong GraphQL có thể rò ở đâu?**

**Trả lời:** Trong errors[].message, errors[].extensions, stacktrace, error path, custom resolver response hoặc tracing extensions. Cần masking và permission checks riêng.

**Câu 15. gRPC error message/trailers có được chứa server stack trace không?**

**Trả lời:** Không với public clients. Chúng là public protocol channel; dùng status code/typed details an toàn và requestId, giữ stack trong internal diagnostics.

**Câu 16. Nếu response stream đã bắt đầu, handler có thể thay body thành Problem Details 500 không?**

**Trả lời:** Thông thường không. Headers/body có thể đã được gửi; cần abort stream, safe error event hoặc job status theo protocol, không append stack hay một JSON khác vào giữa file.

**Câu 17. Tại sao job status không nên chứa workerException.stack?**

**Trả lời:** Job record có thể được đọc qua public API hoặc customer portal. Việc lưu stack vào đó biến internal exception thành second-order disclosure.

**Câu 18. Vì sao log viewer dùng innerHTML cho raw error message là nguy hiểm?**

**Trả lời:** Exception message có thể chứa user-controlled text. Nếu được parse như HTML, nó có thể tạo stored/reflected XSS. Nên dùng textContent/framework text encoding.

**Câu 19. Structured logging có loại trừ hoàn toàn log injection không?**

**Trả lời:** Không. Collector và UI có thể diễn giải text khác nhau; raw fields có thể gây high-cardinality/HTML rendering problems. Cần bounded values, fixed keys và safe log viewer.

**Câu 20. Debug=True có chấp nhận được ở staging không?**

**Trả lời:** Chỉ khi môi trường được bảo vệ phù hợp; staging có public users hoặc production-like secrets không nên lộ technical error pages. Production phải không bật debug public.

**Câu 21. Một @RestControllerAdvice có bắt mọi authentication error của Spring không?**

**Trả lời:** Không nhất thiết. Security filters có thể xử lý trước MVC controller advice; cần review AuthenticationEntryPoint/AccessDeniedHandler và integration test.

**Câu 22. Có nên trả message từ HTTPException(detail) trong FastAPI không?**

**Trả lời:** Chỉ khi detail là nội dung công khai do ứng dụng chủ động cho phép. Không đặt raw DB/dependency exception vào detail.

**Câu 23. Exception handler trong Express làm gì khi res.headersSent?**

**Trả lời:** Không thể ghi đè response sạch sẽ; thường cần chuyển cho error/connection handling phù hợp, không gửi stack hoặc JSON body thứ hai.

**Câu 24. Tại sao cần redaction cả ở nguồn và telemetry pipeline?**

**Trả lời:** Nếu secret đã bị capture, các copies/exporters/backups có thể giữ nó dù một collector đã mask. Data minimization từ nguồn cộng với redaction/ACL downstream đáng tin hơn.

**Câu 25. Một lỗi 409 từ unique constraint có thể lộ thông tin gì?**

**Trả lời:** Có thể xác nhận email, username hoặc tài nguyên thuộc tenant khác đã tồn tại. Business/anti-enumeration policy cần quyết định thông báo và giới hạn rate.

**Câu 26. Chỉ assert response không có từ “stack” đã đủ chưa?**

**Trả lời:** Chưa. Cần kiểm tra class/path/line number, raw SQL, canary secret, nested cause, headers, HTML pages, GraphQL extensions và job status.

**Câu 27. Vì sao không nên dùng raw exception message làm metrics label?**

**Trả lời:** Nó có thể chứa PII/secrets và thay đổi theo input, tạo high cardinality/cost và làm metrics thiếu ổn định. Dùng fixed error category/route template.

**Câu 28. Một unexpected exception sau khi đã phát event có thể xử lý thế nào?**

**Trả lời:** Không khẳng định “thao tác thất bại hoàn toàn” nếu side effect đã xảy ra. Cần transaction/outbox/idempotency/reconciliation theo nghiệp vụ, trả public status an toàn và trace nội bộ.

**Câu 29. Tại sao Error Handling thuộc chiến lược Injection Prevention?**

**Trả lời:** Lỗi từ SQL/NoSQL/OS/LDAP/XPath/template/HTML và các interpreter có thể chứa dữ liệu chưa tin lẫn implementation details. Error masking giảm disclosure và unsafe reflection nhưng phải kết hợp parameterization, output encoding, validation và authorization.

**Câu 30. Nguyên tắc tổng quát khi một dependency bất ngờ ném lỗi là gì?**

**Trả lời:** Không công khai message/stack/cause; chọn generic public response với requestId; ghi diagnostic event có kiểm soát; đảm bảo transaction/side effects đúng; review protocol boundary; và sửa root cause thay vì coi masking là toàn bộ phòng vệ.

## Kết luận

**Không lộ stack trace** là một chính sách thiết kế response và quyền truy cập thông tin, không phải chỉ là một cờ **debug=false**. Các stack frames, class names, source paths, SQL statements, parser fragments và dependency errors có thể giúp lập trình viên chẩn đoán, nhưng không thuộc hợp đồng với public API caller. Một ứng dụng cần **public error codes ổn định**, status chính xác và **opaque requestId**, đồng thời phải giữ chi tiết kỹ thuật trong observability nội bộ có redaction, RBAC, retention và audit.

Giải pháp bền vững là xây **central exception boundary**, phân loại expected và unexpected errors, kiểm soát mọi kênh REST/GraphQL/gRPC/WebSocket/stream/queue, tắt public developer pages tại deployment và kiểm thử failure paths trên toàn chuỗi từ proxy đến database. Lỗi từ dữ liệu chưa tin cậy phải không được phản chiếu thành HTML, log commands, headers hoặc protocol metadata ngoài kiểm soát.

Cuối cùng, **error masking không thay thế injection prevention**. SQL/NoSQL vẫn cần parameterization và typed grammar; OS/template/XPath/LDAP cần phòng vệ theo interpreter; dữ liệu trước mutation cần validation và authorization; HTML/DOM cần output encoding; và worker, cache, export, support tools vẫn phải cô lập tenant. Một error flow được coi là an toàn khi **người gọi nhận đủ thông tin để hành động, kỹ sư có đủ thông tin để xử lý sự cố theo quyền, và không bên nào nhận thêm stack trace hay dữ liệu ngoài phạm vi được phép**.














