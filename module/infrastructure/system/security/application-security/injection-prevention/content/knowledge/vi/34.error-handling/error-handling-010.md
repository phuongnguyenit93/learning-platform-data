# Error response test: kiểm thử phản hồi lỗi an toàn trước injection và rò rỉ thông tin

## 1. Error response test là gì?

**Error response test** là hoạt động kiểm tra toàn bộ những gì ứng dụng **trả ra cho caller khi một yêu cầu thất bại**: HTTP status, content type, body, headers, cookies, GraphQL `errors`, streaming event, thông điệp public, error code, correlation ID và những tác dụng phụ đã xảy ra hoặc không được phép xảy ra.

Một bài test đạt không chỉ chứng minh ứng dụng trả `400`, `403` hoặc `500`. Nó phải xác minh:

- Người nhận **hiểu được kết quả ở mức hợp đồng API**, nhưng không nhìn thấy stack trace, SQL query, connection string, token, đường dẫn nội bộ, PII hoặc metadata của resource ngoài quyền.
- Phản hồi **đúng loại lỗi** và đúng transport contract, không biến validation/authorization failure thành thành công.
- Input nguy hiểm không trở thành **HTML, CSS, JavaScript, HTTP header, CSV/log syntax** trong phản hồi.
- Hệ thống không tạo dữ liệu, gửi email, xóa file hoặc gọi service có quyền rồi mới báo “input không hợp lệ”.
- Error mapper xử lý **mọi đường ra**: parser, schema validation, authentication, authorization, database, upstream timeout, background job, reverse proxy và các transports khác mà sản phẩm dùng.
- Observability có đủ correlation để điều tra nhưng bản thân logs/traces cũng tuân thủ redaction và access control.

Ví dụ một truy vấn dùng dữ liệu chưa tin cậy khiến database ném lỗi. Phản hồi **không nên** chứa:

~~~json
{
  "error": {
    "message": "SQL error near ... SELECT secret FROM users",
    "stack": ["db.internal:5432", "/srv/app/src/db.py:71"],
    "connection": "postgres://internal-user:password@db.internal"
  }
}
~~~

Đây là **ví dụ giả định về thông tin bị lộ**, không phải phản hồi mặc định của một framework cụ thể. Thay vào đó, một hợp đồng public có thể là:

~~~json
{
  "error": {
    "code": "INTERNAL_ERROR",
    "message": "Không thể xử lý yêu cầu.",
    "request_id": "req_f2a8b4e3"
  }
}
~~~

Chi tiết điều tra chỉ có trong hệ thống log/trace **được kiểm soát quyền và đã loại bỏ dữ liệu nhạy cảm không cần thiết**.

Bài **“Error response test”** thuộc chương **“Error handling”** trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module nghiên cứu injection khi dữ liệu không đáng tin được diễn giải thành lệnh, truy vấn hay cú pháp thực thi — SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection — cùng parameterization, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Error response test là phép kiểm tại **ranh giới kết quả từ backend → người gọi**, song song với việc kiểm tra input và sử dụng safe APIs tại các sinks.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Thiết kế hợp đồng **public error** nhất quán cho HTTP/JSON và nhận diện khác biệt GraphQL/streaming.
2. Lập ma trận test từ **input, parser, validation, business, authorization và infrastructure errors** đến status/code/message phù hợp.
3. Kiểm tra không có **SQL/NoSQL query, stack, token, đường dẫn file, hostname nội bộ và thông tin tenant khác** trong body/headers.
4. Kiểm tra **contextual output encoding** để ngăn XSS, CRLF/header injection, log injection và CSV formula injection ở đường lỗi.
5. Dùng error-code allowlist, correlation ID từ nguồn tin cậy và log redaction theo vai trò.
6. Phân biệt lỗi request, field-level errors, partial data, null bubbling, retryable failures và unknown outcome.
7. Xây unit/integration/contract/property-based tests và dùng **negative assertions** kiểm cả dữ liệu lẫn side effects.
8. Xác minh production configuration, gateway/reverse proxy, framework defaults và đường lỗi từ service phụ thuộc.
9. Đánh giá rủi ro **account/resource enumeration** thông qua message, code, status và các side channels.
10. Đưa error response tests vào regression và CI theo từng trust boundary.

## 2. Sơ đồ các đường lỗi trong một API

~~~mermaid
flowchart TD
    A["Client / webhook / service"] --> B["Gateway / proxy / middleware"]
    B --> C["Transport parsing"]
    C --> D["Schema validation"]
    D --> E["Authentication + authorization"]
    E --> F["Business service / transaction"]
    F --> G["Database / OS / upstream / queue"]
    C -->|Bad request| H["Public error classifier"]
    D -->|Invalid DTO| H
    E -->|Denied| H
    F -->|Domain error| H
    G -->|Unexpected error| H
    H --> I["Approved code + fixed message"]
    I --> J["Output encoding / serializer"]
    J --> K["HTTP / GraphQL / stream response"]
    H -. "Safe correlation" .-> L["Private structured logs + tracing"]
    M["Raw exception / request body / secrets"] -. "Không trả public" .-> K
~~~

Các ranh giới cần test độc lập:

- **Ingress:** body không hợp lệ hoặc quá lớn có thể bị reject **trước khi app handler chạy**.
- **Framework middleware:** authentication, CSRF, CORS, rate limits hoặc routing có thể trả lỗi ngoài domain mapper.
- **Domain layer:** validation và business rules có typed errors.
- **Infrastructure:** DB, cache, queue, filesystem, network, downstream service ném exceptions mà code nghiệp vụ không dự đoán.
- **Egress:** proxy/CDN có thể sinh 502/503/504 hoặc error HTML riêng.
- **Observability:** lỗi đã mask ở response vẫn có thể lộ trong telemetry/logging nếu thu thập dữ liệu sai.

### 2.1. Không phải mọi lỗi đi qua một catch

Một `try/catch` trong resolver không bắt lỗi do HTTP parser trả trước handler. Một response serializer trong controller không quyết định proxy-generated 502. Kiểm thử phải **đi theo tuyến thực sự** và xác định từng lớp có error policy nào.

### 2.2. “Lỗi không lộ” không có nghĩa xóa hết lỗi

Nếu API âm thầm bỏ errors hoặc trả 200 “thành công” sau một operation thất bại, client có thể retry sai, hiển thị dữ liệu thiếu hoặc thực hiện hành động nguy hiểm tiếp theo. Mục đích là **giảm chi tiết nhạy cảm nhưng giữ sự thật nghiệp vụ**.

## 3. Hợp đồng phản hồi lỗi tối thiểu

Một API có thể định nghĩa:

~~~json
{
  "error": {
    "code": "INVALID_REQUEST",
    "message": "Yêu cầu không hợp lệ.",
    "request_id": "req_f2a8b4e3"
  }
}
~~~

Trong hợp đồng minh họa:

| Field | Vai trò | Yêu cầu bảo mật |
| --- | --- | --- |
| `code` | Máy/client xử lý phân loại lỗi | Enum từ registry do server kiểm soát |
| `message` | Text hiển thị/log user-support | Fixed wording hoặc public-safe template đã review |
| `request_id` | Tương quan support với logs | Server-generated, bounded, không chứa PII |
| `details` | Tùy chọn các field errors không nhạy cảm | Phải allowlist path/name/code, không đưa raw input |
| `retryable` | Tùy chọn chính sách retry | Server quyết định và chỉ khi semantics cho phép |
| `retry_after` | Tùy chọn delay | Bounded, tương thích Retry-After/contract |

### 3.1. Không coi một JSON envelope là chuẩn bắt buộc

Một hệ thống có thể dùng **RFC 9457 Problem Details** với `application/problem+json`, hoặc GraphQL `errors` theo specification, hoặc error envelope riêng. Bài dùng mẫu JSON trên để minh họa. **Test phải bám vào contract thật**, không ép mọi HTTP error thành cùng JSON shape nếu giao thức yêu cầu khác.

### 3.2. Public message và private diagnostic tách biệt

Thông điệp “Không thể xử lý yêu cầu” đủ để client hiển thị lỗi chung và request ID giúp support tra cứu. Chi tiết SQL exception, internal file path, stack/cause, upstream response body phải được lưu/giới hạn **nội bộ có redaction**, không truyền qua `details` hoặc `extensions`.

### 3.3. Không echo giá trị đầu vào trong lỗi

Anti-pattern:

~~~json
{
  "error": {
    "code": "INVALID_INPUT",
    "message": "Không thể xử lý giá trị: <b>...</b>"
  }
}
~~~

Ngay cả nếu message được JSON-encode hợp lệ, một frontend chèn message vào `innerHTML` có thể tạo XSS. Thay vì echo toàn bộ giá trị, trả **field identifier cố định** như `"field":"display_name"` và mã lỗi `"TOO_LONG"`; frontend chọn text từ mapping và render như text.

## 4. Các loại lỗi cần có trong test suite

| Nhóm lỗi | Nơi phát sinh | Điểm cần xác minh |
| --- | --- | --- |
| Malformed transport | JSON thiếu dấu, header sai | Parser từ chối, không chạy business |
| Input schema | Sai type, unknown field, enum | Stable code, không echo raw body |
| Canonicalization | Encoding/path ambiguity | Không bypass validation hoặc leak |
| Authentication | Token thiếu/hết hạn | Không leak token/session internals |
| Authorization | Sai role/tenant/resource | Không tiết lộ existence ngoài policy |
| Business state | Conflict, invalid transition | Không mutation trái phép |
| Query limit | Quá quota/depth/batch size | Giới hạn CPU/IO, mã lỗi phù hợp |
| Database | SQL/ORM/unique/timeout | Không leak SQL, table, host, connection |
| OS/process | Executable không tồn tại/exit code | Không leak argv secrets/paths |
| External API | 4xx/5xx/timeout | Không forward upstream raw body/headers |
| Cache/queue | Deserialization/dead-letter | Không leak event nội bộ |
| Template/render | Escaping/sanitizer failure | Không trả code/HTML không mong muốn |
| File upload | Format/size/path/scan fail | Không leak filesystem root |
| Downstream/gateway | 502/503/504 | Proxy-generated page theo contract |
| Streaming/GraphQL | Partial data/late error | Giữ protocol semantics và mask mỗi payload |
| Unknown exception | Null pointer/programming bug | Generic public response, private correlation |

### 4.1. Mỗi loại lỗi cần nhiều chiều kiểm

Không chỉ assert `status===400`. Cần kiểm **headers, content type, body schema, code/message allowlist, độ dài, không rò secrets, database state, outbound calls, log safety** và nơi thực thi (dev/prod).

### 4.2. Cùng một lỗi có thể cần public classification khác nhau

Một resource ID ngoài tenant thường được trả `404` hoặc `403` theo threat model; login/password-reset có thể cần thông điệp chung để chống enumeration; một GraphQL resolver error có thể nằm trong HTTP 200 với `data` partial. Hãy định nghĩa policy trước khi viết test, tránh kết luận mọi difference là bug.

## 5. Mapping HTTP status: test theo transport contract

Một mapping thường gặp:

| Tình huống | HTTP status minh họa | Lưu ý |
| --- | --- | --- |
| JSON malformed | `400 Bad Request` | Parser có thể reject trước handler |
| Schema/domain validation | `400` hoặc `422` | Chọn nhất quán theo API |
| Không xác thực | `401 Unauthorized` | Theo HTTP auth semantics; xem `WWW-Authenticate` khi áp dụng |
| Không đủ quyền | `403 Forbidden` | Hoặc `404` để không lộ existence theo policy |
| Resource không tìm thấy | `404 Not Found` | Có thể gộp với resource ngoài quyền |
| Version/state conflict | `409 Conflict` | Hoặc mã khác theo contract |
| Payload quá lớn | `413 Content Too Large` | Tên reason phrase có thể khác |
| Rate limit | `429 Too Many Requests` | `Retry-After` nếu hợp policy |
| Unsupported media type | `415 Unsupported Media Type` | Không tự parse format lạ |
| Server lỗi bất ngờ | `500 Internal Server Error` | Generic public message |
| Service downstream lỗi | `502/503/504` | Tùy gateway và nguyên nhân |
| GraphQL field execution error | Có thể `200` với `errors` | Phụ thuộc GraphQL-over-HTTP contract |

**Đây là các lựa chọn phổ biến, không phải công thức bắt buộc**. Nếu dùng Problem Details, GraphQL hoặc gRPC, phải kiểm chính xác contract của protocol và framework đang triển khai.

### 5.1. Không chuyển mọi lỗi thành 500

Một password sai, input invalid hoặc permission denied không nên mặc định thành 500. Điều đó có thể làm lệch monitoring, khiến client retry không cần thiết và che các lỗi schema.

### 5.2. Không chuyển mọi lỗi thành 200

Nếu transport contract phân biệt malformed HTTP request với operation result, ép mọi thứ thành 200 gây hiểu nhầm. Ngược lại, với GraphQL, partial data + field errors qua HTTP 200 không tự là sai.

### 5.3. Không suy HTTP success là business success

Một mutation có thể ghi database thành công rồi lỗi khi tạo response. Một generic 500 **không chứng minh rollback**. Phải test transaction/idempotency và thông điệp retry phù hợp.

## 6. Nội dung lỗi public phải là allowlist

Không dùng raw `exception.message` làm public response:

~~~javascript
// ANTI-PATTERN: dependency quyết định nội dung public.
res.status(500).json({
  error: {
    code: "INTERNAL_ERROR",
    message: err.message,
    stack: err.stack
  }
});
~~~

Một error mapper tốt chỉ phân loại những lỗi do server **cố ý đánh dấu public-safe**. Mọi exception không được nhận diện nhận generic message/code.

~~~text
KnownPublicError(code từ allowlist)
    -> fixed approved public message/status
    -> optional safe details đã validate

Unknown exception / library error
    -> generic INTERNAL_ERROR
    -> private redacted diagnostic + correlation ID
~~~

### 6.1. Không tin arbitrary `error.code`

Database driver có thể cung cấp `error.code` dạng SQLSTATE; upstream API có mã riêng; user/plugin cũng có thể tạo error object. Không copy các mã đó thành API code mà không qua **server-owned classifier**.

### 6.2. Không dùng chuỗi lỗi để phân quyền

Sai:

~~~javascript
if (error.message.includes("permission")) {
  return { code: "FORBIDDEN" };
}
~~~

Một message có thể thay đổi theo dependency hoặc chứa dữ liệu user. Dùng typed domain exceptions/status flags từ thành phần có provenance rõ.

### 6.3. Test unknown error là bắt buộc

Một thư viện mới ném `TypeError` hoặc `SyntaxError` có thể bypass branch cho các lỗi đã biết. Unit/integration tests nên cố tình ném unknown exception chứa sentinel nhạy cảm và assert public response **không chứa** bất kỳ chi tiết nào.

## 7. Kiểm thử rò thông tin bằng sentinel values

Một chiến thuật hữu ích là tạo những chuỗi **giả lập** trông như secret nhưng không phải secret thật:

~~~text
TEST_DB_HOST_INTERNAL_7c91
TEST_SQL_TABLE_PRIVATE_4ab2
TEST_TOKEN_SENTINEL_9f13
TEST_FILE_PATH_PRIVATE_52fe
TEST_TENANT_B_NAME_31d4
TEST_STACK_SENTINEL_808a
~~~

Gắn chúng vào fake database/upstream exception, rồi kiểm **raw response** không chứa bất kỳ sentinel nào. Không dùng credentials hay PII thực trong fixtures.

### 7.1. Không chỉ scan `message`

Sentinel có thể nằm ở:

- `error.details`, `debug`, `extensions`, `cause` hoặc raw exception serialization.
- Header `X-Debug-Trace` hoặc `Server-Timing`.
- Set-Cookie attributes, redirect `Location` hoặc `WWW-Authenticate` error description.
- GraphQL `errors[].extensions` và WebSocket close reason.
- HTML error page từ framework/proxy, không chỉ JSON body.
- Trailers hoặc streaming chunks sau payload đầu tiên.
- Structured log/trace attributes được forward ra frontend qua debug headers.

Hãy đọc **toàn bộ response body và headers** trong test, không chỉ error JSON key đã dự kiến.

### 7.2. Negative assertions phải đi kèm positive assertions

Chỉ assert response không chứa `TEST_TOKEN_SENTINEL` có thể đạt cả khi API không trả gì hoặc crash trước request. Cần kiểm response **đúng content type, mã lỗi, schema, correlation ID** cùng lúc.

### 7.3. Sentinel không thay threat model

Một sentinel giúp phát hiện một nhóm leak nhưng không chứng minh không thể rò dữ liệu dưới encoding khác (base64/URL-encoded), nested object, hoặc qua timing. Dùng thêm kiểm structure: **chỉ cho phép các public keys/values** đã quy định, và các tests dành cho từng leak path.

## 8. Response schema nên dùng allowlist cả fields và types

Public error JSON có thể được định nghĩa như:

~~~json
{
  "error": {
    "code": "INVALID_REQUEST",
    "message": "Yêu cầu không hợp lệ.",
    "request_id": "req_f2a8b4e3"
  }
}
~~~

Test theo contract:

| Field | Kiểu | Bound/allowlist |
| --- | --- | --- |
| `error.code` | String | Tập enum có hữu hạn phần tử |
| `error.message` | String | Map theo code, không raw message |
| `error.request_id` | String | Server-generated, bounded/pattern |
| `error.details` | Array nếu có | Phần tử có `field` và `reason` từ allowlist |
| Các keys khác | Không có | Reject/fail test |

### 8.1. Schema validation cho response là defense in depth

Bên cạnh input DTO, có thể validate **output error DTO** trước khi serialize. Điều này giúp phát hiện việc developer thêm `exception` hoặc `stacktrace` vào response. Với high-throughput API, cân nhắc trade-off hiệu năng nhưng vẫn phải có **contract tests** trên output thật.

### 8.2. Không trả raw validation errors của framework nếu có input echo

Một số thư viện validation kèm `input`, `receivedValue` hoặc nested object khi mô tả lỗi. Hãy map sang **field identifier an toàn và reason code cố định** thay vì serialize toàn bộ validation issue. Cần test với body có sentinel hoặc script-like text.

## 9. Kiểm thử parser và schema errors xảy ra trước controller

Một API thường có chuỗi middleware:

~~~text
Reverse proxy
  -> HTTP body reader
  -> JSON parser
  -> input/schema middleware
  -> controller
  -> business service
~~~

Nếu chỉ bắt lỗi trong controller, malformed JSON có thể bị framework trả HTML debug page hoặc default exception structure.

Các cases cần test:

1. Body rỗng khi schema bắt buộc object.
2. JSON truncated hoặc thiếu dấu phân cách.
3. JSON duplicate keys theo contract.
4. JSON top-level array/null/number thay object.
5. Unknown fields và nested unknown fields.
6. Sai Content-Type, malformed encoding, invalid Unicode.
7. Body quá lớn, nesting quá sâu, quá nhiều array elements.
8. Invalid enum/Boolean/string/object hoặc numeric overflow.
9. Unsupported API/schema version.
10. Unknown operation type/handler discriminator.

### 9.1. Thất bại trước business logic là kết quả cần kiểm

Với mỗi invalid case, assert không gọi `createJob`, không ghi DB/outbox, không chạy shell command hoặc gửi HTTP request ra ngoài.

### 9.2. Không tiết lộ raw body qua validator message

Nếu client gửi field chứa `TEST_TOKEN_SENTINEL` và validator ném “unexpected value: ...”, response không nên echo sentinel. Hệ thống có thể cho phép thông báo cụ thể như “`format` phải là `pdf` hoặc `csv`”, với field/code được server kiểm soát.

## 10. Authentication error responses

Authentication failures gồm thiếu credentials, malformed token, expired token, invalid signature, revoked session hoặc session store unavailable. Không nên mặc định trả raw JWT parser error hoặc token claims.

### 10.1. Test các trạng thái public cần khác và cần giống

| Trạng thái | Public behavior minh họa |
| --- | --- |
| No session | `401` + fixed `UNAUTHENTICATED` |
| Invalid signature | Có thể cùng `401`/message để giảm thông tin |
| Expired session | Có thể cùng public code hoặc refresh flow theo contract |
| Revoked session | Không rò lý do revoke nếu không cần |
| Authentication backend down | Generic service/internal error theo policy |
| Authenticated nhưng thiếu role | `403` hoặc `404` theo resource policy |

### 10.2. Không trả token trong errors/headers

- Không echo Authorization header, cookies hoặc full JWT.
- Không đưa token vào query params của redirect error page.
- Không trả raw `WWW-Authenticate` error description chứa internal details.
- Kiểm cookies security flags nếu auth middleware set/clear sessions.

### 10.3. Không log raw credentials để debug

Một error response an toàn không bù được việc structured logs ghi full tokens. Test output cả **public response** và **private telemetry policy** khi phù hợp, dùng fake sentinel thay secret thật.

## 11. Authorization, tenant isolation và resource enumeration

Giả sử tenant A gọi API với ID báo cáo của tenant B. Error response không nên trả:

~~~json
{
  "error": {
    "code": "FORBIDDEN",
    "message": "Báo cáo tồn tại và thuộc tenant B."
  }
}
~~~

Nó tiết lộ **sự tồn tại và chủ sở hữu** của dữ liệu ngoài quyền. Một policy có thể dùng chung `NOT_FOUND` cho cả ID không tồn tại và ID không được phép biết sự tồn tại.

### 11.1. Ma trận caller/resource

| Caller | Resource | Kỳ vọng |
| --- | --- | --- |
| Owner tenant A | Record của A | Đọc/sửa theo role hợp lệ |
| Viewer tenant A | Record A, hành động chỉ editor | Không thực thi action |
| Member tenant A | Record B | Không leak tên/metadata B |
| Anonymous | Record bất kỳ | Không leak trạng thái ngoài quyền |
| Admin tenant A | Record A | Theo admin role scope, không tự thành global |
| Admin tenant A | Record B | Không vượt tenant nếu không có đặc quyền toàn hệ thống |

### 11.2. Chống enumeration phải kiểm nhiều tín hiệu

Ngay cả message giống nhau, các response còn có thể khác ở `status`, `code`, `headers`, `body length`, `cache behavior`, số errors hoặc response time. Không yêu cầu mọi phản hồi giống byte-by-byte trong mọi API; phải đánh giá đúng privacy policy và client semantics.

### 11.3. Timing tests có giới hạn

Đo response time để phát hiện chênh lệch đáng kể chỉ là **tín hiệu**, không chứng minh constant time. Network/cache/DB noise rất lớn; nên kiểm query paths/branching, caching và policy song song với statistical tests khi threat model cần.

### 11.4. Authorization không được “mask” bằng 404 sau khi đã ghi

Nếu API sửa record tenant B rồi trả 404, error response test phải fail vì **side effect trái quyền**. Test DB state trước/sau và audit/outbox, không chỉ public message.

## 12. Kiểm thử XSS qua phản hồi lỗi

Một thông điệp lỗi thường được frontend hiển thị cho người dùng. Ví dụ client gửi:

~~~text
display_name = <img src=x onerror=...>
~~~

Payload trên chỉ là ký hiệu kiểm thử XSS **trong môi trường cô lập**, không cần triển khai mã thực thi. Vấn đề xảy ra nếu server echo input vào HTML error page hoặc frontend render API error bằng `innerHTML`.

### 12.1. Cách render tốt hơn

~~~javascript
const node = document.getElementById("error-message");

const code = apiError?.error?.code;
const displayText =
  code === "INVALID_REQUEST"
    ? "Yêu cầu không hợp lệ."
    : "Có lỗi xảy ra. Vui lòng thử lại.";

node.textContent = displayText;
~~~

`textContent` không diễn giải string như HTML. Với HTML template server-side, dùng autoescaping theo HTML text/attribute contexts. Nếu có rich error details, cần sanitizer phù hợp; đừng mặc định JSON encoding làm một chuỗi an toàn ở HTML sink.

### 12.2. Test cả nguồn public và nguồn nội bộ

Lỗi DB/upstream có thể chứa user-controlled text. Một error mapper không được nối raw exception vào `message` chỉ vì lỗi được ném từ thư viện “tin cậy”.

### 12.3. Header/HTML/JavaScript contexts khác nhau

Trong một HTML error template, thông báo đặt trong element body cần HTML text encoding; đặt trong attribute cần attribute encoding; đặt vào JavaScript source cần bảo vệ JS và HTML raw-text boundaries. Ưu tiên **tránh dynamic source** bằng JSON/data bindings.

## 13. CRLF và HTTP response header injection

Một API có thể trả client-provided request ID:

~~~javascript
// ANTI-PATTERN: nếu giá trị header đến từ client không được validate.
res.setHeader("X-Request-ID", req.headers["x-request-id"]);
~~~

Nếu input có CR (`\r`) hoặc LF (`\n`), tùy framework/proxy behavior có thể tạo exception, bị reject hoặc dẫn tới **response splitting/header injection**. Đừng dựa vào “framework chắc chặn hết”.

### 13.1. Cách thiết kế

- Tạo `request_id` từ server/trusted gateway, dạng opaque, size bound.
- Nếu chấp nhận client correlation ID, kiểm exact type/length/charset và tách nó khỏi trusted internal trace ID.
- Không đưa raw user values vào `Location`, `Content-Disposition`, `Set-Cookie`, `WWW-Authenticate` hoặc custom headers.
- Không echo stack trace qua headers.
- Khi redirect, build URL theo allowlist và URL parser; không chèn raw `next`.

### 13.2. Test trường hợp điều khiển ký tự

Dùng fake input có `\r`, `\n`, Unicode controls hoặc chuỗi dài ở các headers mà API cho phép nhận. Assert response không có header/value lạ; nếu request bị framework reject sớm, assert error response theo contract và **không có side effects**.

### 13.3. Thư viện có thể tự reject header values

Trên nhiều runtimes hiện đại, `setHeader` với CR/LF sẽ ném hoặc từ chối giá trị. Đây là lớp bảo vệ hữu ích; **vẫn cần kiểm caller-controlled header provenance** và test error mapper khi chính việc setHeader bị lỗi, tránh rò stack trong fallback response.

## 14. Content-Type, security headers và cache behavior của lỗi

Một lỗi an toàn về body nhưng sai headers có thể dẫn đến vấn đề khác.

### 14.1. Content-Type đúng với body

Nếu API hứa JSON, response JSON phải có media type thích hợp, chẳng hạn `application/json` hoặc `application/problem+json`, kể cả trên đường lỗi thuộc phạm vi contract. Một route lỗi bất ngờ trả HTML debug page có thể làm lộ stack hoặc gây content sniffing khác dự kiến.

### 14.2. Không cache thông tin nhạy cảm tùy tiện

Authentication/authorization errors có thể chứa user/account context hoặc internal details. Cân nhắc `Cache-Control: no-store` khi hợp threat model; các API công khai cache 404 có thể có policy khác. Test proxy/CDN không cache lỗi nhạy cảm chia sẻ giữa users/tenants.

### 14.3. CORS và cookies trên error paths

Một middleware lỗi có thể làm thiếu CORS/security headers hoặc set cookies sai. Test cả success/error responses cho chính sách CORS, cookie flags, referrer, nosniff hoặc CSP khi ứng dụng áp dụng.

### 14.4. Header riêng của framework/proxy

`Server`, `X-Powered-By` hoặc stack/debug headers có thể tiết lộ công nghệ/phiên bản. Không cần giả định luôn nghiêm trọng như secret leakage, nhưng nên review theo hardening policy và test không vô tình bật dev mode trong production.

## 15. Log injection: lỗi bị mask public vẫn có thể làm sai logs

Sai:

~~~javascript
// ANTI-PATTERN: raw user input được nối vào log line.
logger.error("Failed input: " + req.body.username);
~~~

Một input chứa newline, terminal control chars hoặc structured-field separators có thể làm sai định dạng log, giả mạo dòng hoặc tăng cardinality. Bảo vệ:

- Structured logging bằng serializer đúng định dạng.
- Field length/size bounds.
- Redact secrets, passwords, tokens, cookies, PII.
- Log error class/category và trusted request ID, không full request body.
- Không dùng arbitrary user input làm metric label.
- Access control/retention phù hợp cho log/trace storage.

### 15.1. Structured logging cũng cần kiểm fields

Chỉ dùng JSON serializer chưa tự loại secret. Ví dụ một logger tự ghi `error.request.headers` có thể đưa Authorization token vào logs dù output đã mask. Review instrumentation, APM span attributes và exception causes.

### 15.2. Test log không bao gồm sentinel thật

Đặt fake `TEST_TOKEN_SENTINEL` vào request/upstream error, chạy test, capture logs trong môi trường test và assert không có sentinel ở fields không được phép. Nếu chính sách vận hành cần giữ một số diagnostic string riêng tư, test redaction/ACL/retention theo policy; không khẳng định mọi log phải hoàn toàn không có exception message.

### 15.3. Correlation ID giúp nối public error và private diagnosis

Server tạo opaque ID, thêm vào public error và log metadata, cho phép support tìm trace **qua kênh có quyền**, không qua public endpoint mở stack trace. ID không được dùng làm authorization token hoặc chứa PII.


## 16. FastAPI: mẫu error handler tập trung

Ví dụ Python minh họa một service dùng **FastAPI** có phân loại lỗi public bằng allowlist. Phần ứng dụng thực tế vẫn cần authentication, validation DTO, transaction, database authorization, timeouts và observability được cấu hình riêng.

~~~python
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as HTTPError

app = FastAPI(debug=False)

PUBLIC_ERRORS = {
    "INVALID_REQUEST": (422, "Yêu cầu không hợp lệ."),
    "NOT_FOUND": (404, "Không tìm thấy tài nguyên."),
    "FORBIDDEN": (403, "Không được phép thực hiện thao tác."),
    "CONFLICT": (409, "Dữ liệu đã thay đổi. Vui lòng tải lại."),
}

class PublicDomainError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__("Controlled domain error")
        self.code = code


@app.middleware("http")
async def assign_request_id(request: Request, call_next):
    # Server tạo correlation ID, không lấy raw client header.
    request.state.request_id = "req_" + uuid4().hex
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    return response


def public_error_response(
    request: Request, status: int, code: str, message: str
):
    request_id = getattr(
        request.state, "request_id", "req_unavailable"
    )

    response = JSONResponse(
        status_code=status,
        content={
            "error": {
                "code": code,
                "message": message,
                "request_id": request_id,
            }
        },
    )
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Request-ID"] = request_id
    return response


@app.exception_handler(PublicDomainError)
async def domain_error_handler(request: Request, exc):
    entry = PUBLIC_ERRORS.get(exc.code)
    if entry is None:
        return public_error_response(
            request, 500, "INTERNAL_ERROR",
            "Không thể xử lý yêu cầu."
        )
    status, message = entry
    return public_error_response(
        request, status, exc.code, message
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc):
    # Không serialize exc.errors() nếu có input/metadata nhạy cảm.
    return public_error_response(
        request, 422, "INVALID_REQUEST",
        "Yêu cầu không hợp lệ."
    )


@app.exception_handler(HTTPError)
async def framework_http_error_handler(request: Request, exc):
    # 404 trong router cũng không cần leak raw exc.detail.
    if exc.status_code == 404:
        return public_error_response(
            request, 404, "NOT_FOUND",
            "Không tìm thấy tài nguyên."
        )
    if exc.status_code == 403:
        return public_error_response(
            request, 403, "FORBIDDEN",
            "Không được phép thực hiện thao tác."
        )

    # Ví dụ tối giản. 405/415/401/429 và headers protocol
    # phải có policy riêng, không nên gộp bừa thành 500.
    return public_error_response(
        request, 500, "INTERNAL_ERROR",
        "Không thể xử lý yêu cầu."
    )


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc):
    # Logger/tracer nội bộ ghi category + request ID
    # với redaction. Không đưa exc/stack vào body.
    return public_error_response(
        request, 500, "INTERNAL_ERROR",
        "Không thể xử lý yêu cầu."
    )
~~~

### 16.1. Ví dụ này chứng minh điều gì?

- Lỗi đã biết được chọn từ `PUBLIC_ERRORS` của server.
- Unknown code/exceptions nhận thông điệp và mã generic.
- Body chỉ có những keys được định nghĩa.
- Request ID do server tạo, không sao chép `X-Request-ID` từ caller.
- Không trả `exc.errors()`/`exc.detail` tùy ý hoặc `str(exc)`.
- `Content-Type` của `JSONResponse` thuộc JSON response contract.

### 16.2. Điểm giới hạn phải test ở hệ thống thực

Đoạn code **không phải production-ready error framework**. Trong API thật, phải bổ sung handling cho các trạng thái đặc thù như `401` với `WWW-Authenticate` theo auth contract, `405` với `Allow`, `415`, `429` với `Retry-After`, 413 từ reverse proxy và exception middleware chạy ngoài phạm vi handlers. Không ép các lỗi đó thành 500 như fallback minh họa.

Middleware cũng có thể gặp exception **trước khi `request.state.request_id` được gắn**, ví dụ ở lớp gateway; cần triển khai correlation tại điểm ingress thích hợp. Đối với async/streaming responses, một exception phát sinh sau khi headers được gửi không thể được xử lý như một JSON body thông thường.

### 16.3. Production debug mode phải được kiểm riêng

`debug=False` là điều kiện hữu ích nhưng **không phải bằng chứng duy nhất**. Một plugin/middleware, proxy hoặc upstream vẫn có thể trả HTML stack page. Kiểm qua HTTP endpoint thật dưới cấu hình production.

## 17. FastAPI/pytest: integration test theo HTTP boundary

Giả định app từ mục 16 được import trong test. Các endpoints dưới đây **chỉ dùng trong môi trường test**; không triển khai công khai endpoint cố tình ném exception.

~~~python
from fastapi import FastAPI
from fastapi.testclient import TestClient

def build_test_app():
    # Dùng app đã định nghĩa ở mục 16 trong test environment;
    # các routes này chỉ bổ sung cho test, không deploy production.
    @app.get("/__test__/unknown-error")
    def unknown_error():
        raise RuntimeError(
            "TEST_DB_HOST_INTERNAL_7c91 "
            "TEST_SQL_TABLE_PRIVATE_4ab2 "
            "TEST_TOKEN_SENTINEL_9f13"
        )

    @app.get("/__test__/domain-error")
    def domain_error():
        raise PublicDomainError("NOT_FOUND")

    @app.get("/__test__/unknown-public-code")
    def unknown_public_code():
        raise PublicDomainError("SHOW_INTERNAL_STACK")

    return app


test_app = build_test_app()
client = TestClient(test_app, raise_server_exceptions=False)


def assert_safe_envelope(response, expected_status, expected_code):
    assert response.status_code == expected_status
    assert response.headers["content-type"].startswith(
        "application/json"
    )

    data = response.json()
    assert set(data) == {"error"}
    assert set(data["error"]) == {
        "code", "message", "request_id"
    }

    error = data["error"]
    assert error["code"] == expected_code
    assert error["request_id"].startswith("req_")
    assert response.headers["x-request-id"] == error["request_id"]


def test_unknown_error_is_generic():
    response = client.get("/__test__/unknown-error")

    assert_safe_envelope(response, 500, "INTERNAL_ERROR")
    assert response.json()["error"]["message"] == (
        "Không thể xử lý yêu cầu."
    )

    raw_output = (
        response.content.decode("utf-8") +
        str(response.headers)
    )
    for secret in (
        "TEST_DB_HOST_INTERNAL_7c91",
        "TEST_SQL_TABLE_PRIVATE_4ab2",
        "TEST_TOKEN_SENTINEL_9f13",
    ):
        assert secret not in raw_output


def test_known_domain_error_is_fixed():
    response = client.get("/__test__/domain-error")
    assert_safe_envelope(response, 404, "NOT_FOUND")
    assert response.json()["error"]["message"] == (
        "Không tìm thấy tài nguyên."
    )


def test_unknown_domain_code_is_generic():
    response = client.get("/__test__/unknown-public-code")
    assert_safe_envelope(response, 500, "INTERNAL_ERROR")
    assert "SHOW_INTERNAL_STACK" not in response.text
~~~

### 17.1. Vì sao `raise_server_exceptions=False`?

Một số test clients mặc định **re-raise server exception** vào chính test process. Điều đó hữu ích khi debug code, nhưng để kiểm tra **HTTP 500 response thực sự**, cần cấu hình test client không ném lại exception theo cơ chế của phiên bản đang dùng. Test cũng nên kiểm **headers và body** thay vì chỉ kiểm error handler như một function thuần.

### 17.2. Không coi endpoint `/__test__` là tính năng production

Một route cố tình ném lỗi hoặc tiết lộ diagnostic chỉ được phép xuất hiện trong test application/fixtures. Không dùng `X-Debug:true` để bật route hoặc stack trace trên public API.

### 17.3. Những assertions cần mở rộng

- Giới hạn độ dài `message`/`request_id`.
- Không có `set-cookie` ngoài dự kiến trên 500.
- Header `cache-control` đúng policy.
- Body không chứa `stack`, `traceback`, `sql`, `exception` hoặc nested raw object.
- Không có outbound call, DB write hoặc queue event nếu lỗi xảy ra trong validation/authorization phase.
- Kiểm auth status/protocol headers theo phiên bản framework và middleware thật.

## 18. Unit test cho error mapper thuần

Để tránh phụ thuộc HTTP framework, có thể tách logic quyết định **code/message/status** thành function không có side effects.

~~~typescript
type ErrorCode =
  | "INVALID_REQUEST"
  | "FORBIDDEN"
  | "NOT_FOUND"
  | "INTERNAL_ERROR";

const PUBLIC_ERRORS = Object.freeze({
  INVALID_REQUEST: {
    status: 422,
    message: "Yêu cầu không hợp lệ.",
  },
  FORBIDDEN: {
    status: 403,
    message: "Không được phép thực hiện thao tác.",
  },
  NOT_FOUND: {
    status: 404,
    message: "Không tìm thấy tài nguyên.",
  },
  INTERNAL_ERROR: {
    status: 500,
    message: "Không thể xử lý yêu cầu.",
  },
});

class PublicDomainError extends Error {
  constructor(readonly code: ErrorCode) {
    super("Controlled domain error");
  }
}

function classifyError(error: unknown) {
  const code =
    error instanceof PublicDomainError &&
    Object.hasOwn(PUBLIC_ERRORS, error.code)
      ? error.code
      : "INTERNAL_ERROR";

  return {
    code,
    ...PUBLIC_ERRORS[code],
  };
}

function publicErrorDto(error: unknown, requestId: string) {
  const mapped = classifyError(error);
  return {
    status: mapped.status,
    body: {
      error: {
        code: mapped.code,
        message: mapped.message,
        request_id: requestId,
      },
    },
  };
}
~~~

Điểm quan trọng là **không spread raw error** và không copy `error.message`, `error.stack` hoặc `error.cause` ra DTO.

### 18.1. Kiểm thử Node.js không cần server

~~~typescript
import assert from "node:assert/strict";
import test from "node:test";

test("unknown exception has generic error", () => {
  const secret = new Error(
    "TEST_TOKEN_SENTINEL_9f13"
  );

  const result = publicErrorDto(secret, "req_test123");
  assert.equal(result.status, 500);
  assert.equal(result.body.error.code, "INTERNAL_ERROR");
  assert.equal(
    JSON.stringify(result).includes("TEST_TOKEN_SENTINEL"),
    false
  );
});

test("known domain error has fixed message", () => {
  const result = publicErrorDto(
    new PublicDomainError("NOT_FOUND"),
    "req_test123"
  );
  assert.equal(result.status, 404);
  assert.equal(
    result.body.error.message,
    "Không tìm thấy tài nguyên."
  );
});
~~~

Đây là ví dụ TypeScript, cần transpile/run bằng toolchain có hỗ trợ TypeScript; **không phải JavaScript chạy trực tiếp với mọi Node.js version**.

### 18.2. Kiểm việc dùng literal code

Có thể định nghĩa TypeScript enum/union cho code, nhưng **runtime input vẫn cần validation**. Không viết `new PublicDomainError(req.body.code as ErrorCode)` rồi cho rằng type assertion là kiểm nguồn đáng tin.

## 19. SQL injection: test failure response không lộ query/connection

Một API truy vấn database bằng driver parameterized, nhưng khi DB lỗi vẫn có thể leak query nếu trả raw exception:

~~~python
# ANTI-PATTERN: stack/SQL lộ qua public response.
try:
    row = repository.load_report(report_id)
except Exception as exc:
    return {"error": str(exc)}
~~~

Một test hữu ích thiết lập **fake repository** ném exception chứa:

~~~text
TEST_SQL_TABLE_PRIVATE_4ab2
TEST_DB_HOST_INTERNAL_7c91
TEST_CONNECTION_SECRET_4c82
~~~

Kỳ vọng:

1. Public code/message thuộc allowlist, không có raw exception.
2. Không trả schema/table/column/index names hoặc connection string.
3. Không trả raw SQL parameters có PII.
4. Log dùng typed category/request ID, không ghi secrets tùy ý.
5. Câu truy vấn thực tế vẫn dùng **parameter binding**.
6. Nếu request thất bại trước execute do validation, fake repository **không bị gọi**.

### 19.1. Error masking không chứng minh SQL injection đã được sửa

Một query có injection nhưng response chỉ trả generic message vẫn là lỗ hổng. Cần test độc lập **SQL statement/parameter separation**, row scope, DB grants/RLS và dữ liệu trước/sau. Error response test là một lớp **không tiết lộ chi tiết**, không phải bằng chứng đủ về query safety.

### 19.2. Lỗi unique constraint

Raw database exception có thể tiết lộ tên unique index hoặc giá trị trùng. Một API có thể map constraint **đã biết** sang domain error `CONFLICT` với fixed message. Không dùng raw `SQLSTATE/detail` để quyết định công bố giá trị đã tồn tại ngoài tenant.

### 19.3. DB timeout sau write: unknown outcome

Một connection timeout có thể xảy ra **sau khi database commit** nhưng trước khi app nhận ACK. Generic 500 không chứng minh transaction rollback. Với mutation nhạy cảm, cần idempotency key, status lookup theo quyền và reconciliation. Test duplicate retry không gây ghi trùng ngoài hợp đồng.

## 20. NoSQL, LDAP và XPath: test phản hồi khi query parser thất bại

Một object hoặc string chưa được kiểm có thể bị dùng như query grammar trong các sink khác:

| Sink | Tình huống | Response-test expectation |
| --- | --- | --- |
| MongoDB-like query | Field scalar nhận object operator | Reject schema, không lộ query BSON/DB exception |
| LDAP filter | Username chứa ký tự filter | Dùng value escape hoặc strict ID, generic failure không lộ DN/server |
| XPath | Literal chứa quote/token syntax | Binding/literal serialization, không lộ XPath nội bộ |
| Search/query DSL | Query parse fail | Stable invalid-query code, không dump AST/parser stack |
| Dynamic SQL identifier | Unknown sort field | Reject enum, không trả raw SQL |

### 20.1. Không dựa vào “payload chỉ làm DB báo lỗi”

Một operator injection có thể **đổi kết quả truy vấn mà không ném exception**. Do đó tests cần assert dữ liệu được chọn đúng, không trả hàng ngoài tenant, và chỉ khi có lỗi mới kiểm public response. Lỗ hổng không tạo lỗi vẫn là lỗ hổng.

### 20.2. Parser messages có thể lộ schema

Một thông điệp “Unknown property: secretRole, did you mean secretRoleId?” có thể hỗ trợ enumeration schema. Với endpoints có schema hạn chế, dùng public error message/code đã review. Developer diagnostics nên nằm trong log private hoặc sandbox có phân quyền.

## 21. OS command: test exit status, stderr và path leakage

Một job xuất dữ liệu có thể chạy CLI tool bằng `subprocess.run` với `shell=False`. Dù argument binding đúng, khi executable fail, lỗi của process có thể chứa **absolute path, internal flags, stderr, hostname, input file names**.

Anti-pattern:

~~~python
# ANTI-PATTERN: stderr nguyên bản có thể lộ ra HTTP.
try:
    subprocess.run(
        ["/usr/local/bin/report-tool", "--input", file_path],
        check=True,
        capture_output=True,
        text=True,
    )
except subprocess.CalledProcessError as exc:
    return {"error": exc.stderr}
~~~

### 21.1. Kỳ vọng test

- Invalid format/operation bị reject **trước khi tạo process**.
- Known tool failure thành public `EXPORT_FAILED` hoặc generic error theo policy.
- Không trả raw `stderr`, `stdout`, process environment, path hoặc full argv.
- Không gọi shell để “escape dữ liệu dễ hơn”.
- Sử dụng fixed executable/argv và `--` khi công cụ có hỗ trợ thật.
- Có timeout, output size limits, process identity/permissions và cleanup.
- Khi process fail, không để file tạm/artefact sai trạng thái được công bố.

### 21.2. Exit code không phải public code

Một exit code như `127`, `1` hoặc POSIX signal có giá trị diagnostic, nhưng không phải enum API client cần hiểu. Map theo trusted tool policy; không gửi stderr để client tự đoán nguyên nhân.

### 21.3. Child-process failure cũng có side effects

Một tool có thể đã ghi file hoặc gửi event trước khi exit nonzero. Test status/cleanup và idempotency, không chỉ body đã mask.

## 22. Template injection, HTML/XSS và CSS injection trên error paths

Phản hồi lỗi đôi khi là trang HTML hiển thị stack, danh sách field errors hoặc link hỗ trợ. Đây là một output sink có quyền render vào DOM.

### 22.1. Template source phải là trusted

Không biến `error.message` hoặc `templateName` do user điều khiển thành template source. Truyền error code và fixed variables vào **template được deploy cùng ứng dụng**. Output encoding/sanitization theo HTML context.

### 22.2. Server-rendered error page

Một error page có:

~~~html
<p class="error-message">{{ message }}</p>
~~~

cần template engine tự escape `message` theo HTML text context. Cú pháp `{{...}}` chỉ là ví dụ; engine/config có thể cho raw output hoặc autoescape bị tắt. Test bằng payload marker chứa `<`, `"`, `&` và kiểm HTML tree, không chỉ raw bytes.

### 22.3. CSS property/value và URL-bearing errors

Không dùng raw `error.code` làm CSS class hoặc style property tùy ý. Nếu muốn đổi màu thông báo theo code, map enum sang **fixed classes**. Một URL hỗ trợ trong lỗi phải được chọn từ trusted route/allowlist; không nhận raw `help_url` từ upstream.

### 22.4. Đường lỗi dễ bị bỏ qua

Ngay cả khi UI success dùng framework text binding, exception component hoặc developer error overlay có thể dùng `innerHTML`. Test thực tế trên error screen và trong production build; không dựa vào việc API JSON đã escape quotes.

## 23. URL/SSRF error messages: đừng để backend topology lộ ra

Một backend fetch image hoặc webhook URL có thể ném:

~~~text
DNS lookup failed for metadata.internal
Connection refused at 10.x.x.x:...
Redirect to http://internal-service/...
~~~

Đây là **dữ liệu mô phỏng**, không phải lời khuyên dò mạng. Response công khai không nên tiết lộ internal network layout. URL input vẫn cần validate **scheme, origin/host, credentials, redirect targets, resolved IP ranges, egress** theo threat model khi thực hiện fetch server-side.

### 23.1. Khi invalid URL

Một public response có thể là `INVALID_URL` hoặc `DISALLOWED_TARGET` nếu ứng dụng chủ ý cho client biết. Không cần echo URL nguyên bản: nó có thể chứa userinfo/token/query secrets hoặc control characters.

### 23.2. Khi upstream timeout

Map sang service availability error theo contract; không copy full exception/response headers, đặc biệt `Authorization`, `Set-Cookie` và trace metadata nội bộ. Test deadline/cancellation, tránh request còn chạy ngầm sau khi client nhận lỗi.

### 23.3. SSRF không được che bằng error masking

Nếu một backend thực sự truy cập nội bộ ngoài policy nhưng trả generic error, SSRF vẫn tồn tại. Tests cần kiểm **request destination/egress logs hoặc fake transport** để chứng minh không kết nối sai nơi.

## 24. GraphQL error responses: body không giống REST

GraphQL có thể trả:

~~~json
{
  "data": {
    "viewer": {"displayName": "Mai"},
    "report": null
  },
  "errors": [
    {
      "message": "Không thể xử lý trường report.",
      "path": ["report"],
      "extensions": {
        "code": "INTERNAL_ERROR",
        "requestId": "req_f2a8b4e3"
      }
    }
  ]
}
~~~

GraphQL `errors[]` có `message`, có thể có `locations` và `path`, và implementations có thể thêm `extensions`. `extensions.code` là convention/ứng dụng, **không phải enum duy nhất do GraphQL specification quy định**.

### 24.1. Test cả request errors và field errors

- Syntax/validation lỗi trước resolver có thể chứa suggestions/tên fields trong message.
- Resolver lỗi có thể trả `data` partial và `errors`.
- Non-null field fail có thể lan truyền null lên parent hoặc top-level `data=null`.
- Gateway/subgraph có thể thêm service/trace metadata vào `extensions`.
- WebSocket/SSE/incremental results có lỗi **trong từng payload**, không chỉ response đầu.

### 24.2. Không xóa errors để “đỡ leak”

Nếu GraphQL response có `data.report=null` và một lỗi, xóa `errors` sẽ khiến client mất tín hiệu failure. Hãy **mask nội dung lỗi**, giữ các semantics cần thiết, chọn policy cho `path`/`locations` và không tự biến null thành data giả.

### 24.3. Không test GraphQL chỉ bằng HTTP status

Một HTTP 200 có thể chứa field execution errors. Một malformed request có thể là 4xx tùy media type và GraphQL-over-HTTP contract. Test body structure và error semantics đúng framework/protocol.

### 24.4. Alias/path do client điều khiển

`errors[].path` có thể chứa alias do client đặt. Giới hạn kích thước và không dùng path raw làm metric label. Nếu muốn giữ path cho partial-data UI, đảm bảo bounded và không trở thành nguồn tiết lộ subgraph internals.

## 25. gRPC, WebSocket, SSE và incremental errors

Không phải mọi ứng dụng trả một JSON body cố định.

| Transport | Đường lỗi cần kiểm |
| --- | --- |
| gRPC | Status code, message, metadata/trailers; không forward raw internal errors |
| WebSocket | Error frame, close code/reason, handshake failures |
| SSE | Event data, comment fields, terminal errors, reconnect behavior |
| GraphQL subscription | Mỗi error payload, operation close semantics |
| Chunked HTTP | Headers trước lỗi, chunks/trailers sau lỗi |
| Background jobs | Job status API, DLQ/notifications, audit/errors |

### 25.1. Khi headers đã được gửi

Một streaming handler không thể quay lại thay HTTP 200 bằng 500 sau khi stream bắt đầu. Test **protocol-specific error event/termination**, không cố ép mọi lỗi thành response JSON mới.

### 25.2. Close reason cũng là public data

Không gửi stack trace, raw upstream message, source path hoặc private tenant IDs trong WebSocket close reason hay SSE comments. Có thể dùng error code cố định và trusted correlation ID.

### 25.3. Client behavior là một phần contract

Nếu SSE tự reconnect sau lỗi permanent validation, client có thể lặp yêu cầu vô hạn. Đặt terminal/retry semantics và test không gây storm khi invalid token/schema.

## 26. Retry, idempotency và trạng thái không chắc chắn

Một lỗi `INTERNAL_ERROR` có thể xảy ra:

1. Trước transaction: chưa có side effect.
2. Trong transaction, rollback hoàn toàn.
3. Sau DB commit nhưng trước response.
4. Sau khi gửi email/webhook nhưng trước khi ghi nhận hoàn tất.
5. Khi queue publish ACK bị timeout nhưng message đã được nhận.

**Không thể suy từ public 500 rằng operation chưa chạy.** Đối với mutations, error response và retry contract cần liên hệ với idempotency/state reconciliation.

### 26.1. Ma trận retry minh họa

| Public error | Có thể retry? | Lưu ý |
| --- | --- | --- |
| `INVALID_REQUEST` | Không, trừ khi sửa input | Client phải thay dữ liệu |
| `UNAUTHENTICATED` | Sau auth/refresh flow | Không retry vô hạn |
| `FORBIDDEN` | Thường không | Quyền không tự tăng |
| `CONFLICT` | Sau reload/merge theo policy | Giữ optimistic version |
| `RATE_LIMITED` | Có thể sau backoff | Bounded Retry-After |
| `SERVICE_UNAVAILABLE` | Có thể với backoff | Chỉ khi safe/idempotent operation |
| `INTERNAL_ERROR` | Không tự động mặc định | Có thể đã commit |
| `UNKNOWN_OUTCOME` | Lookup/reconcile | Chỉ dùng nếu API contract hỗ trợ |

### 26.2. Lỗi có thể cần chỉ ra “kết quả chưa xác định”

Nếu hợp đồng cho phép, có thể trả operation/job ID để client query trạng thái theo quyền. Không hứa rollback hoặc successful retry khi không biết trạng thái. Idempotency key phải được scope theo actor/tenant/operation và không tự coi là authorization credential.

### 26.3. Negative tests cần xác minh side effects

Với invalid input, **không có privileged side effects** là expectation. Với lỗi sau commit, expectation có thể là “đã có một record và retry không tạo trùng”, không phải “luôn zero rows”.

## 27. Property-based và fuzz testing cho error responses

Bên cạnh danh sách input ví dụ, có thể sinh nhiều dữ liệu ngẫu nhiên trong **môi trường test cô lập**, tập trung vào invariants thay vì chỉ check một payload.

### 27.1. Hypothesis Python: property cơ bản

Ví dụ sau kiểm một **pure error sanitizer** do ứng dụng định nghĩa:

~~~python
from hypothesis import given, strategies as st

ALLOWED_CODES = {
    "INVALID_REQUEST",
    "NOT_FOUND",
    "FORBIDDEN",
    "INTERNAL_ERROR",
}

def sanitize_error(error, request_id):
    # Hàm minh họa pure mapping, không serialize raw exception.
    return {
        "error": {
            "code": "INTERNAL_ERROR",
            "message": "Không thể xử lý yêu cầu.",
            "request_id": request_id,
        }
    }

@given(st.text(max_size=1000))
def test_exception_message_cannot_reach_public_response(text):
    secret = "TEST_TOKEN_SENTINEL_9f13"
    err = RuntimeError(text + secret)

    result = sanitize_error(err, "req_test123")
    assert set(result) == {"error"}
    assert set(result["error"]) == {
        "code", "message", "request_id"
    }
    assert result["error"]["code"] in ALLOWED_CODES
    assert secret not in str(result)
    assert text + secret not in str(result)
~~~

Ví dụ này cố ý giữ mapper **tối giản**; property tests giúp kiểm invariants khi input thay đổi nhưng vẫn cần integration tests cho framework, headers, serialization, middleware, logs và nested errors.

### 27.2. Input classes nên fuzz

- Quotes, backslashes, Unicode, NUL, CR/LF, terminal controls.
- Arrays/objects sai kiểu, empty/null/missing, duplicate keys.
- Nested objects, strings rất dài, số lớn, negative/boundary values.
- URL/JSON/HTML/CSS escape combinations và double-decoding cases.
- Fake SQL errors, file paths, token-like sentinels.
- Unknown exception classes/codes hoặc nested `cause`.
- GraphQL aliases/path indices và many-error payloads.

### 27.3. Không fuzz endpoint production bừa bãi

Fuzzing có thể gây resource exhaustion, ghi dữ liệu hoặc làm gián đoạn service. Chạy trên **hệ thống test được cho phép**, dữ liệu giả, rate/resource caps và controlled dependencies. Không cần thử tấn công vào service thật để viết regression tests.

## 28. Test Matrix: một yêu cầu, nhiều assertion

Một bảng chuẩn hóa có thể được lưu trong test specification:

| Scenario | Status/code | Data leak | Side effects | Protocol |
| --- | --- | --- | --- | --- |
| Malformed JSON | Invalid request | Không raw parser stack | Không | JSON response theo contract |
| Unknown enum | Invalid request | Không echo raw enum nếu nhạy cảm | Không | Stable error |
| Object thay scalar | Invalid request | Không dump object | Không | Stable error |
| Wrong tenant ID | Not found/forbidden | Không lộ tenant owner | Không | Cache policy |
| No auth token | Unauthenticated | Không echo header/token | Không | Auth header semantics |
| DB exception | Internal | Không SQL/host/stack | Tùy phase; kiểm | Generic JSON |
| SQL syntax bug | Internal | Không raw SQL | Tùy phase | Alert private |
| LDAP filter parse fail | Invalid/internal | Không DN/filter | Không vượt quyền | JSON |
| Shell exits nonzero | Export failure | Không stderr/path/argv | Cleanup | JSON/job |
| Template compile failure | Internal | Không template source | Không | HTML/JSON context |
| XSS-like invalid field | Invalid input | Không render HTML markup | Không | Text/HTML encoding |
| CRLF in request header | Invalid hoặc sanitized | Không thêm headers | Không | Header contract |
| File upload invalid | Invalid format | Không filesystem root | Quarantine cleanup | HTTP |
| Upstream timeout | Availability | Không topology/URL secrets | Unknown; reconcile | HTTP/job |
| GraphQL field error | Error code | Không extensions/stack | Theo field | Partial data |
| WebSocket/SSE failure | Protocol-specific | Không close reason secret | Cleanup | Streaming |
| Rate limit | `429`/known code | Không quota internals ngoài policy | Không business | Retry-After |
| Unexpected exception | Internal | Không raw cause | Tùy phase | Generic output |
| Post-commit timeout | Unknown outcome | Không raw DB state | Một side effect | Idempotency |
| Unknown job type | Contract error | Không handler registry | Không | DLQ/quarantine |

**Mỗi hàng phải có fixtures giả và kiểm hành vi thực**, không chỉ danh sách status được mong đợi.

### 28.1. Đừng biến mọi test thành cùng một regular expression

Tìm từ khóa `password` hoặc `stack` trong body có thể bị false positive/false negative. Tốt hơn là **response schema allowlist**, exact public messages/codes và sentinels mô phỏng nhiều loại secret. Dùng grep/regex như một lớp bổ sung.

### 28.2. Test “trả sai nhưng body an toàn” vẫn fail

Nếu client gửi invalid input nhưng server trả `INTERNAL_ERROR`, dù không leak, phân loại lỗi đã sai; dễ làm monitoring/retry/UX lỗi. Positive contract assertions là bắt buộc.

## 29. Contract tests giữa services và gateway

Nhiều hệ thống có API gateway → backend → worker → upstream service. Một upstream có thể đổi JSON error shape, thêm `debug` hoặc `details` khi nâng version. Nếu gateway copy thẳng upstream response, public contract có thể bị phá.

### 29.1. Consumer contract thay vì raw pass-through

~~~text
Upstream error:
    {code, raw_message, stack, internals}

Trusted adapter:
    classify by service contract + internal category

Gateway public error:
    {approved_code, fixed_message, request_id}
~~~

### 29.2. Kiểm từng ranh giới

1. Fake upstream error có nested secret sentinel.
2. Backend mapper trả public code/message từ allowlist.
3. Gateway không merge lại raw extensions/header.
4. CDN/proxy không bật HTML error page với stack.
5. Streaming path không bỏ qua sanitizer.
6. Trace/correlation đủ để tìm nguyên nhân nội bộ.
7. Tests chạy ở production-like config với chính middleware order đang deploy.

### 29.3. Framework upgrade có thể làm đổi behavior

Sau khi nâng FastAPI/Starlette, Express, Spring, Apollo Server, serializer, proxy hoặc logging SDK, kiểm lại error serialization, debug defaults, validation issue format, status/header semantics và các trường tự thêm. Không assume snapshot cũ bảo đảm security sau upgrade.

### 29.4. Chaos tests có kiểm soát

Giả lập DB timeout, cache fail, queue unavailable hoặc upstream trả malformed JSON để kiểm unknown errors. Chạy trong test/staging có tài nguyên giới hạn; đo observability và state recovery, không gây outage cho production.


## 30. Kiểm thử business side effects: lỗi không có nghĩa rollback

Đối với nhiều nhóm lỗi, điều quan trọng không nằm trong body mà trong **những thay đổi đã được tạo ra**. Một test trả `INVALID_REQUEST` nhưng vẫn tạo bản ghi là test **thất bại**.

### 30.1. Gắn fake dependencies để đo side effects

Ví dụ Python độc lập:

~~~python
from dataclasses import dataclass

@dataclass
class FakeDeps:
    created_jobs: int = 0
    sent_emails: int = 0
    published_events: int = 0

    def create_job(self):
        self.created_jobs += 1
        return "job_test"

    def send_email(self):
        self.sent_emails += 1

    def publish_event(self):
        self.published_events += 1


def process_request(raw_input, deps):
    # Demo: chỉ chấp nhận đúng enum operation.
    if not isinstance(raw_input, dict):
        return 422, "INVALID_REQUEST"

    if set(raw_input) != {"format"}:
        return 422, "INVALID_REQUEST"

    if raw_input["format"] not in ("pdf", "csv"):
        return 422, "INVALID_REQUEST"

    deps.create_job()
    deps.publish_event()
    return 202, "ACCEPTED"


def test_invalid_operation_has_no_side_effects():
    deps = FakeDeps()

    status, code = process_request(
        {"format": "raw_script"},
        deps
    )

    assert (status, code) == (422, "INVALID_REQUEST")
    assert deps.created_jobs == 0
    assert deps.sent_emails == 0
    assert deps.published_events == 0
~~~

**Giới hạn:** đây là fake-domain test giản lược, chưa xử lý authentication, authorization, database transaction hoặc external side effects. Nó minh họa **cách đo không có hành động sau invalid input**.

### 30.2. Kiểm trạng thái thật trong integration tests

Với endpoint tạo report export:

- Snapshot row count trước/sau trong `export_jobs`.
- Kiểm transactional outbox events.
- Kiểm file storage artifacts đã công bố.
- Kiểm mock email/webhook calls.
- Kiểm actor/tenant/resource IDs của bản ghi mới.
- Kiểm retry có cùng idempotency key không tạo job trùng.
- Kiểm cleanup temporary files sau scan/parser errors.

### 30.3. External side effects không tự rollback

Một email hoặc webhook đã gửi không thể “un-send” bằng DB rollback. Thiết kế outbox/transaction boundaries và idempotency, đồng thời test error response phản ánh trạng thái nghiệp vụ đúng mức **đã biết**.

## 31. Status, message và error schema có tính tương thích phiên bản

Error code cũng là một phần **API contract**, không chỉ dữ liệu phục vụ logs. Nếu frontend xử lý `AUTH_REQUIRED` nhưng backend đột ngột trả `UNAUTHORIZED` không có migration, client có thể điều hướng sai.

### 31.1. Tạo bảng mã do ứng dụng kiểm soát

~~~text
INVALID_REQUEST
UNAUTHENTICATED
FORBIDDEN
NOT_FOUND
CONFLICT
RATE_LIMITED
SERVICE_UNAVAILABLE
INTERNAL_ERROR
~~~

Đây là enum ví dụ cho một REST API, không phải một danh sách chuẩn chung. Một API payment hoặc GraphQL có thể có mã bổ sung.

### 31.2. Thay đổi message có thể ảnh hưởng client không đúng thiết kế

Client nên xử lý **code ổn định**, không parse text message hoặc phụ thuộc chính xác ngôn ngữ. Khi localization `vi`/`en` thay đổi, status/code vẫn giữ semantics. Test fallback language và không echo raw locale header.

### 31.3. Compatibility tests cho field mới

Nếu thêm `retryable` vào error object, client có thể cho phép unknown safe fields; nhưng test security vẫn phải bảo đảm chỉ những fields được review mới xuất hiện, không phải raw serializer spread một object chứa `debug`. Contract tests có thể version hóa danh sách allowed keys.

### 31.4. Test drift giữa upstream và public API

Một upstream đổi `error.description` sang object không có nghĩa gateway được phép serialize object đó. Thay upstream response fixtures trong test và assert public envelope vẫn ổn định.

## 32. Snapshot testing: lợi ích và giới hạn

Một snapshot của JSON error response giúp phát hiện thay đổi không mong muốn:

~~~json
{
  "error": {
    "code": "INVALID_REQUEST",
    "message": "Yêu cầu không hợp lệ.",
    "request_id": "<dynamic>"
  }
}
~~~

Nhưng snapshot có thể chứa giá trị động hoặc bị cập nhật hàng loạt mà không review bảo mật.

### 32.1. Kết hợp snapshot với invariants

- Snapshot ổn định cho `code`, `message` và field names.
- Pattern/length check cho correlation ID.
- Negative assertions với sentinels và forbidden keys.
- Transport assertions với status, content type và headers.
- Side effect assertions với DB/outbox/external adapters.
- Auth/tenant isolation tests.
- Tests qua production-like middleware/proxy.

### 32.2. Không tự động chấp nhận snapshot mới

Khi framework upgrade thêm `exception` hoặc `stacktrace` vào response, một lần “update snapshots” mù quáng có thể hợp thức hóa rò rỉ. Diff cần review: **public fields đã cho phép có thay đổi hay không?**

### 32.3. Mutation testing cho error mapper

Có thể chủ động tạo những lỗi test-only như:

- Thay generic message bằng `err.message`.
- Spread `err.extensions` vào public body.
- Bỏ tenant-scoped resource check.
- Đảo `401` thành `200`.
- Bỏ `Cache-Control` theo policy.
- Thực thi DB write trước validation.

Test suite chất lượng nên phát hiện các thay đổi sai này. Mutation testing phải chạy trong môi trường cô lập, không đưa code sai vào production.

## 33. Case study: API báo cáo nhiều tenant gặp lỗi database

Giả sử một SaaS cho tenant A và B truy xuất báo cáo, chỉnh tên và tạo export. Một API có:

~~~text
GET  /api/reports/{report_id}
POST /api/reports/{report_id}/exports
GET  /api/exports/{job_id}
~~~

Một người dùng tenant A có thể gửi ID ngoài tenant; input title có thể chứa dấu nháy hoặc các ký tự HTML; DB và queue có thể timeout.

### 33.1. Thiết kế ban đầu

~~~javascript
// ANTI-PATTERN: không giới hạn quyền, lộ lỗi và dữ liệu.
async function createExport(req, res) {
  try {
    const job = await db.exportJobs.create({
      data: {
        ...req.body,
        reportId: req.params.report_id,
      },
    });

    await queue.publish(job);
    res.status(201).json(job);
  } catch (err) {
    res.status(500).json({
      error: err.message,
      stack: err.stack,
      input: req.body,
    });
  }
}
~~~

Rủi ro:

1. Không validate body trước DB write.
2. Caller có thể gửi `tenantId`, `ownerId` hoặc unknown fields vào ORM.
3. Không kiểm report ID thuộc tenant và actor có quyền export.
4. DB write xảy ra trước queue publish; queue lỗi để lại job không đồng nhất.
5. Raw DB/upstream error, stack và input bị trả về public.
6. `report_id`/`request_id` có thể bị đưa vào logs/headers không kiểm.
7. Không có idempotency khi client retry sau 500.
8. ORM object có thể chứa private storage path hoặc tenant metadata.
9. Error response có thể khác biệt cho ID tenant khác, gây enumeration.
10. Request invalid có thể tạo side effect trước khi trả lỗi.

### 33.2. Thiết kế lại theo trust boundaries

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Trusted actor + request budget"]
    B --> C["Strict ExportRequest DTO"]
    C --> D["Authorize report in actor tenant"]
    D --> E["Validate report state + quota"]
    E --> F["Transaction: job + outbox event"]
    F --> G["Idempotent outbox publisher"]
    G --> H["Worker validates message envelope"]
    H --> I["Artifact storage + result"]
    D -->|Denied| J["Public error allowlist"]
    C -->|Invalid| J
    F -->|Unexpected failure| J
    H -->|Failure| K["Job status + private diagnostics"]
    J --> L["Safe HTTP response"]
    J -. "Request ID" .-> M["Redacted logs/traces"]
~~~

Hợp đồng input:

~~~json
{
  "format": "pdf",
  "include_archived": false,
  "idempotency_key": "client_request_abc"
}
~~~

Backend lấy tenant/actor từ authenticated context, không nhận trong body. `idempotency_key` có schema/length/rate bound và được scope theo actor/tenant/operation, không cấp quyền tự thân.

### 33.3. Public responses minh họa

Input invalid:

~~~json
{
  "error": {
    "code": "INVALID_REQUEST",
    "message": "Yêu cầu không hợp lệ.",
    "request_id": "req_111"
  }
}
~~~

Resource ngoài quyền hoặc không tồn tại:

~~~json
{
  "error": {
    "code": "NOT_FOUND",
    "message": "Không tìm thấy tài nguyên.",
    "request_id": "req_112"
  }
}
~~~

Infrastructure failure:

~~~json
{
  "error": {
    "code": "INTERNAL_ERROR",
    "message": "Không thể xử lý yêu cầu.",
    "request_id": "req_113"
  }
}
~~~

Các IDs trên là ví dụ; production nên tạo opaque correlation ID theo backend policy.

### 33.4. Bộ tests tối thiểu

| Test | Kết quả cần đạt |
| --- | --- |
| Body `format` sai | `INVALID_REQUEST`; không job/outbox |
| Body có `tenantId` lạ | Reject; không copy vào DB |
| Report ID thuộc tenant B | Không job; không lộ tên/tenant B |
| Role viewer không có export permission | Denied; không job |
| SQL driver ném fake secret error | Generic body, không có sentinel |
| Queue fail khi publish | Job/outbox nhất quán theo policy |
| Retry cùng idempotency key | Không duplicate job |
| Export job đã hoàn thành nhưng response fail | Trạng thái truy vấn được theo quyền |
| Download job tenant B | Không trả artifact/metadata B |
| HTML error UI nhận special chars | Render như text, không tạo DOM markup |
| Production config | Không debug page/stack/headers |
| Worker unknown event version | DLQ/quarantine, không chạy handler |
| Error log chứa fake token | Redaction theo logging contract |
| Proxy 502 | Error page/header theo gateway policy |
| Rate-limited actor | Không tạo thêm job, `429` theo contract |

### 33.5. Chú ý tồn tại và thời gian xử lý

Gộp `NOT_FOUND` cho không tồn tại và ngoài quyền có thể giảm enumeration, nhưng vẫn phải kiểm query paths/cache behavior và không công bố timing khác biệt quá rõ theo threat model. Không có đảm bảo constant-time tổng thể chỉ từ cùng một JSON message.

### 33.6. Tiêu chí nghiệm thu

- Tất cả invalid requests bị chặn **trước privileged side effects**.
- Mọi phản hồi lỗi tuân theo public schema đã review.
- Không có raw exception/SQL/stack/token/path trong body/headers/streams.
- Không có cross-tenant data leak qua message/code/data.
- Request IDs đáng tin, đủ truy cứu nội bộ nhưng không mở diagnostics.
- Có retry/idempotency policy cho unknown outcome sau side effects.
- HTTP/gateway/GraphQL/job status semantics đúng từng transport.
- Unit/integration tests chạy với runtime và production-like settings.

## 34. Đưa test vào CI/CD và vận hành

Một bộ tests chỉ chạy thủ công trước release dễ bị bỏ qua khi code refactor hoặc nâng dependency.

### 34.1. Các tầng test nên có

1. **Pure unit tests:** mã lỗi từ allowlist, fixed messages, no raw fields.
2. **HTTP integration tests:** parser/middleware/controller và error serializer thật.
3. **Database-backed tests:** auth/tenant scope, transaction/rollback, unique constraint errors.
4. **Dependency fault-injection:** DB/cache/queue/upstream throw/timeout.
5. **Gateway/proxy tests:** headers, content types, 502/503/504, production error pages.
6. **Browser tests:** error UI render, không DOM-based XSS.
7. **Async/streaming tests:** WebSocket/SSE/GraphQL subscriptions, late errors.
8. **Security regression/property-based:** sentinels, wrong types, large input, duplicate keys, malformed encodings.
9. **Contract tests:** client SDK mappings, code/version compatibility.
10. **Deployment smoke tests:** không bật debug mode, không lộ diagnostic endpoint.

### 34.2. Chia mức ưu tiên theo rủi ro

Các lỗi thường xuyên ảnh hưởng người dùng (validation 4xx, auth errors) và những lỗi dễ lộ secret (DB exceptions, raw GraphQL extensions, upstream errors) nên nằm trong **gating CI suite**. Fault-injection/chaos tests có thể chạy theo lịch trong staging để tránh làm pipeline quá nặng.

### 34.3. Không tự động quét toàn bộ production payloads như test data

Với privacy và security, nên dùng **synthetic fixtures**, scrubbed recordings và mocks. Không export raw production tokens, user PII hay DB dumps vào test logs hoặc CI artifacts.

### 34.4. Production release gate

Khi bật feature flag/đổi proxy/upgrade framework, chạy smoke tests xác nhận:

- Generic 500 không trả stack.
- Invalid JSON không trả HTML debugger.
- Auth failure không lộ token.
- Cross-tenant error không lộ existence ngoài policy.
- Proxy fallback page không rò version/hostnames quan trọng.
- Không vô tình thêm `debug=true` vào public response.
- Các correlation IDs xuất hiện trong private logs/traces đủ dùng.

### 34.5. Quan sát lỗi sau deploy

Metrics theo `error_code`, route **đã normalize**, service và status; không dùng raw error.message, user ID, token hoặc arbitrary operation name làm high-cardinality labels. Thiết lập alert trên spike 5xx/validation/auth anomalies mà không gửi secret ra dashboard công khai.

## 35. Những ngộ nhận phổ biến

**“Ứng dụng trả đúng HTTP 400 là test đã đạt.”** Không. Body/headers có thể lộ input, stack hoặc details và side effect có thể đã xảy ra.

**“Chỉ cần tìm từ `stacktrace` trong JSON.”** Không. Thông tin có thể nằm trong `message`, `extensions`, HTML error page, headers hoặc streams; tên key cũng có thể khác.

**“Mask mọi lỗi thành 500 là an toàn nhất.”** Không. Sai phân loại làm client retry sai, monitoring méo và mất hợp đồng nghiệp vụ.

**“Mọi error response phải có cùng schema JSON.”** Không. HTTP Problem Details, GraphQL, gRPC và streaming có contracts khác nhau; điều quan trọng là policy được kiểm.

**“Framework production mode chắc chắn chặn leak.”** Không. Plugins, proxy hoặc custom serializer có thể chèn raw error.

**“Lỗi từ DB là trusted vì DB nội bộ.”** Không. Exception có thể chứa user input/query parameters/connection details.

**“Chỉ cần mask `message`, còn `extensions` để debug.”** Không. `extensions` là dữ liệu public khi nằm trong response.

**“Dùng raw `error.code` từ database làm public code.”** Không. Cần server-owned classifier và allowlist.

**“Response JSON có escaping nên frontend không thể XSS.”** Sai. Frontend dùng `innerHTML` sẽ phân tích một chuỗi JSON-derived thành HTML.

**“Chỉ cần test happy path và một 500.”** Không. Parser, auth, authorization, rate limit, queue, proxy và streaming đều có error paths riêng.

**“Auth error nên nói chính xác vì sao token sai.”** Tùy contract; thông tin chi tiết có thể hỗ trợ enumeration hoặc tiết lộ session internals.

**“403 an toàn hơn 404 trong mọi trường hợp.”** Không. Với resource ngoài quyền, 403 có thể tiết lộ existence; chọn policy theo threat model.

**“Hai message giống nhau là chống enumeration hoàn toàn.”** Không. Status, code, size, cache và timing có thể khác.

**“Request ID trong header do client gửi thì chắc chắn an toàn.”** Không. Phải tạo/xác thực nguồn và bounds; không nhận CRLF hoặc PII tùy ý.

**“Không log gì sẽ an toàn hơn.”** Thiếu observability gây khó điều tra. Cần structured/redacted logs có quyền và correlation, không phải raw body/stack công khai.

**“Có structured logging nên không thể lộ token.”** Sai. Serializer không tự redact nhạy cảm.

**“Một 500 chứng minh transaction rollback.”** Không. Lỗi có thể xảy ra sau commit hoặc external side effect.

**“Unknown error không cần unit test vì chắc là hiếm.”** Lỗi không đoán trước thường là đường rò exception lớn nhất.

**“GraphQL HTTP 200 nghĩa không có lỗi.”** Sai. Field errors có thể nằm trong `errors` với partial data.

**“Nếu xóa GraphQL errors sẽ tránh leak.”** Nhưng client mất thông tin failure; mask chứ không xóa.

**“Chỉ scan error body là đủ.”** Không. Cần headers, network destinations, UI, logs, DB state và external calls.

**“Một snapshot mới tự động hợp lệ.”** Không. Snapshot update có thể hợp thức hóa stack/debug fields mới.

**“Fuzz production càng mạnh càng tốt.”** Không. Phải có authorization, isolation và resource limits.

**“Error tests chữa được SQL/SSRF/XSS injection.”** Không. Chúng chỉ xác minh response behavior, còn sink safety phải được test độc lập.

**“Mọi invalid request không được tạo bất kỳ file nào.”** Một upload parser có thể cần quarantine/temp file để validate; tiêu chí là không publish hoặc gây privileged business effect trái phép, và có cleanup.

**“Mã lỗi công khai là secret.”** Không nên dựa vào việc giấu code để bảo mật; quyền cần được enforce riêng.

**“Message từ upstream có vẻ vô hại nên forward thẳng.”** Nó có thể đổi theo version hoặc chứa dữ liệu khách hàng; cần phân loại theo contract.

**“Khi test pass thì không cần kiểm CI sau dependency upgrade.”** Không. Default error serialization/middleware có thể thay đổi.

## 36. Checklist code review — Error response test

1. Có error policy cho từng transport/entrypoint và status semantics không?
2. Có hợp đồng public error code/message/fields được review?
3. Unknown exceptions/codes có fallback generic?
4. Có tránh raw `error.message`/`stack`/`cause`/`extensions` khi serialize?
5. Validation framework errors có chứa raw input hoặc nested objects không?
6. Có kiểm parser errors xảy ra trước controller/resolver?
7. Response content type có đúng contract, kể cả error HTML/JSON?
8. Có kiểm status 400/401/403/404/409/413/415/422/429/5xx theo API?
9. Authentication errors có tránh echo tokens/cookies/internal session metadata?
10. Resource ngoài tenant có public message/code/status tránh enumeration theo policy?
11. Có kiểm headers, redirects, cookies, CORS và cache behavior trên error paths?
12. Correlation ID có server provenance, length/charset bounds và không chứa PII?
13. Header values từ user có nguy cơ CRLF/response splitting không?
14. HTML error pages/frontend có safe text/attribute encoding và không raw `innerHTML`?
15. CSS/URL links/help paths trong errors có fixed allowlist?
16. SQL/ORM errors có bị map an toàn, không lộ query/DB host/connection?
17. NoSQL/LDAP/XPath/parser errors có tránh leak query grammar/schema?
18. OS command failures có tránh stderr/argv/process environment/private paths?
19. Upstream errors có được phân loại, không forward raw body/headers?
20. File upload/errors có không lộ filesystem root, và có cleanup?
21. GraphQL có mask syntax/validation/field errors mà vẫn giữ data semantics?
22. Gateway/subgraph có không copy `extensions`/service metadata?
23. WebSocket/SSE/incremental errors có mask từng payload/close reason?
24. Có policy cho status/unknown outcome/retry/idempotency của mutations?
25. Log/traces có structured fields, redact secrets/PII và access controls?
26. Có tránh raw body/error messages làm high-cardinality metric labels?
27. Unit tests có known/unknown code và nested error objects?
28. HTTP integration tests có assertions cả status/body/headers?
29. Có fake secret sentinels để detect rò response/log?
30. Có response schema allowlist thay chỉ regex keyword scan?
31. Có test input malformed, wrong type, unknown enum, duplicate keys, size limits?
32. Có test authentication/authorization đúng role, tenant và resource?
33. Có assert không DB write/outbox/external calls khi input/auth invalid?
34. Có test stale version, rollback, post-commit timeout, duplicate retry?
35. Có test production-like settings và debugger/error overlays?
36. Có gateway/proxy/CDN 502/503/504 tests?
37. Có UI/browser tests lỗi XSS và đúng text rendering?
38. Có contract tests client/upstream khi error schemas đổi version?
39. CI có gate high-risk leak/authorization tests và review snapshot changes?
40. Có kiểm chính sách dữ liệu test không chứa real secrets/PII?
41. Có test logging/monitoring không tiết lộ dữ liệu nhạy cảm ra public dashboards?
42. Có regression suite sau framework/proxy/logging SDK upgrade?

## 37. Bài tập thực hành

### Bài 1 — Từ HTTP 500 raw stack sang public envelope

Một API trả `{"message": err.message, "stack": err.stack}` khi DB lỗi.

**Yêu cầu:** thiết kế `INTERNAL_ERROR`, fixed message và request ID; viết test sử dụng fake DB hostname/SQL/token sentinel chứng minh không leak qua body/headers.

### Bài 2 — Request validation failure

Client gửi `include_archived="false"` thay vì Boolean hoặc `format` là object.

**Yêu cầu:** viết schema strict, test status/code đúng, không echo input và không gọi service tạo export.

### Bài 3 — Resource enumeration

Tenant A yêu cầu report ID của tenant B; public error hiện nói “belongs to tenant B”.

**Yêu cầu:** thiết kế public code/message phù hợp chính sách, kiểm database không trả metadata B và cân nhắc status/timing/cache side channels.

### Bài 4 — XSS trên trang báo lỗi

Server echo nickname vào HTML error page, frontend đưa API error vào `innerHTML`.

**Yêu cầu:** thay bằng fixed message hoặc safe text binding; test với input chứa HTML metacharacters và kiểm DOM tree không xuất hiện element ngoài template.

### Bài 5 — CRLF trong X-Request-ID

Application phản chiếu raw client `X-Request-ID` vào response.

**Yêu cầu:** thiết kế trusted server correlation ID, kiểm type/size/charset; test CR/LF bị reject hoặc không xuất hiện trong headers và không lộ stack khi framework ném exception.

### Bài 6 — GraphQL partial errors

Query trả `viewer` hợp lệ và `report=null` với execution error chứa SQL stack.

**Yêu cầu:** giữ `data`/`errors` và `path` nếu contract cần, mask `message`/`extensions`, kiểm HTTP status theo GraphQL-over-HTTP deployment.

### Bài 7 — Process stderr leakage

CLI xuất báo cáo thất bại, stderr chứa absolute path và process arguments.

**Yêu cầu:** map sang public error, private diagnostic redacted; test cleanup và không gửi stderr qua response hoặc WebSocket close reason.

### Bài 8 — Proxy 502

Reverse proxy trả HTML traceback khi upstream connection fail, dù app error mapper đã safe.

**Yêu cầu:** thiết kế proxy error page theo contract, test content type/headers và không leak internal hostnames; bảo đảm request ID/tracing qua gateway.

### Bài 9 — Unknown outcome sau commit

Một mutation đã tạo payment job rồi timeout ở queue publish.

**Yêu cầu:** giải thích vì sao 500 không chứng minh rollback; dùng outbox/idempotency/status query và test retry không tạo job trùng.

### Bài 10 — Property-based test

Viết generator tạo Unicode, quotes, CR/LF, very long input, nested objects và fake secret sentinel.

**Yêu cầu:** định nghĩa invariants cho error DTO public, bounds, keys/code allowlist và không raw exception fields; chạy trong test sandbox.

### Bài 11 — Error code versioning

Client xử lý `NOT_FOUND` nhưng upstream đổi response code và thêm `debug` object.

**Yêu cầu:** viết contract test gateway adapter không forward `debug`, giữ public mapping ổn định và có regression sau upgrade.

### Bài 12 — Full regression matrix

Lập bảng cho HTTP JSON parser, auth, ACL, SQL, NoSQL, template/HTML, GraphQL, WebSocket, queue và file upload.

**Yêu cầu:** mỗi case phải có positive assertion cho status/code, negative assertions về secrets và kiểm side effects/state; gắn tầng test thích hợp (unit/integration/proxy/browser).

## 38. Tổng kết

**Error response test** chứng minh rằng khi ứng dụng thất bại, **người gọi chỉ nhận thông tin được phép biết**, client vẫn hiểu đúng kết quả nghiệp vụ, còn hệ thống không che giấu hay tạo thêm side effects trái phép. Một response lỗi an toàn cần **public error code/message allowlist, status/content type đúng contract, correlation ID đáng tin, không raw stack/query/token/PII, và output encoding theo sink**.

Không chỉ test một `catch` trong controller. Parser, validation, authentication, authorization, SQL/NoSQL drivers, OS processes, template engines, API gateways, GraphQL/streaming, background jobs và framework/debug configuration đều có thể là nguồn sinh lỗi công khai. Test nên bao phủ **body, headers, code, message, data, timing/cache behavior khi cần, logs/traces và trạng thái dữ liệu sau thao tác**. Với các mutation, một 500 không bảo đảm rollback; cần transaction, idempotency và reconciliation phù hợp.

Cuối cùng, error masking không thay việc **sửa injection tại nguồn**: SQL parameter binding, typed NoSQL filters, OS argv, LDAP/XPath escaping, template source isolation, HTML/CSS contextual encoding, URL/SSRF policy, authorization và prompt/tool boundary validation vẫn bắt buộc. Đó là nguyên tắc cốt lõi của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`: **dữ liệu không tin cậy không được trở thành cú pháp hoặc quyền thực thi, và thông báo lỗi không được biến thành kênh rò rỉ dữ liệu hay một đường tấn công mới**.
