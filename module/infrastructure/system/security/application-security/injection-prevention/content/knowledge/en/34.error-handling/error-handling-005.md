# Error code nhất quán: Thiết kế phản hồi lỗi an toàn, ổn định và có thể quan sát

## 1. Vì sao error code nhất quán là một kiểm soát bảo mật?

Khi API nhận một request sai hoặc gặp lỗi nội bộ, hệ thống thường trả lại một thông báo. Nếu từng endpoint tự đặt tên lỗi, tự chọn HTTP status và tự đưa exception message ra response, cùng một tình huống có thể được biểu diễn theo nhiều cách:

```json
{"error": "Invalid parameter"}
```

```json
{"message": "SQL syntax error near ..."}
```

```json
{"status": false, "reason": "Something went wrong"}
```

Sự thiếu nhất quán có thể gây ra ba nhóm vấn đề:

1. **Bảo mật:** các thông báo lỗi vô tình tiết lộ tên bảng, SQL query, stack trace, resource existence hoặc sự khác biệt giữa những account được bảo vệ.
2. **Độ tin cậy:** client phải đoán lỗi dựa vào chuỗi message; retry sai loại lỗi hoặc xử lý 401/403/404 không đúng.
3. **Vận hành:** logs, alerts và dashboards không phân loại được lỗi; cùng một vấn đề có hàng trăm biến thể message chứa dữ liệu động.

**Error code nhất quán** là một **mã máy ổn định**, thuộc **bộ mã lỗi công khai có kiểm soát**, có ngữ nghĩa rõ và ánh xạ nhất quán đến HTTP status hoặc transport status. Client căn cứ vào **`code`** để ra quyết định, còn `message`/`detail` là nội dung trình bày an toàn, có thể được bản địa hóa.

Ví dụ một phản hồi đã được chuẩn hóa:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
```

```json
{
  "type": "https://api.example.com/problems/validation-failed",
  "title": "Request validation failed",
  "status": 400,
  "detail": "One or more fields are invalid.",
  "code": "VALIDATION_FAILED",
  "request_id": "req_7f3a2c"
}
```

`req_7f3a2c` là **ví dụ minh họa**, không phải ID cần hard-code. Trong production, request/correlation ID phải do **hệ thống tin cậy sinh hoặc xác thực trước khi sử dụng**, không lấy nguyên input tùy ý rồi đưa vào logs/response.

Bài thuộc chương **Error handling** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module tìm hiểu injection khi dữ liệu không đáng tin bị diễn giải thành truy vấn, lệnh hoặc cú pháp thực thi — SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection — và các biện pháp như tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Đối với các lớp lỗi ấy, **error contract** là ranh giới giữa thông tin nội bộ cần điều tra và thông tin được phép tiết lộ cho người gọi.

> **Nhất quán không phải “mọi lỗi đều trả cùng một câu”.** Mục tiêu là phân loại đúng tình huống, tiết lộ đúng mức cho caller được phép, và không biến lỗi nội bộ thành kênh rò rỉ hoặc oracle cho injection.

### Mục tiêu học tập

Sau bài, người đọc có thể:

1. Phân biệt **HTTP status**, **public error code**, **message/detail**, **internal error classification** và **correlation ID**.
2. Xây một **error catalog** với mã ổn định, tên có ý nghĩa và khả năng versioning.
3. Thiết kế JSON error envelope hoặc `application/problem+json` nhất quán.
4. Ánh xạ validation/authentication/authorization/conflict/rate limit/server failure đúng ngữ nghĩa, không áp một mã duy nhất cho tất cả.
5. Không đưa SQLSTATE, DB error message, stack trace, secrets, filesystem path hoặc raw payload ra public response.
6. Nhận diện **error-based injection**, user/resource enumeration, timing oracle và khác biệt giữa endpoints.
7. Tập trung logic ánh xạ ở middleware/exception handler thay vì để từng controller tự trả lỗi.
8. Triển khai minh họa với Node.js/Express, Python/FastAPI, GraphQL và service boundaries.
9. Thiết kế retry/idempotency và operational alerts dựa trên error codes.
10. Viết contract tests và security regression tests cho lỗi giống nhau ở nhiều đường thực thi.

## 2. Một lỗi có ít nhất năm loại thông tin

| Thành phần | Đối tượng sử dụng | Ví dụ | Nguyên tắc |
| --- | --- | --- | --- |
| **HTTP status** | HTTP clients/proxy/cache | `400`, `401`, `404`, `409`, `429`, `500` | Phản ánh loại lỗi HTTP theo semantics |
| **Public error code** | Client app, SDK, integration | `VALIDATION_FAILED` | Machine-readable, ổn định, có allowlist |
| **Safe message/detail** | Người dùng hoặc developer client | `Request validation failed` | Không chứa chi tiết nội bộ, có thể i18n |
| **Request/trace ID** | Support, logs, tracing | `req_7f3a2c` | Có thể tra cứu nội bộ, không phải credential |
| **Internal diagnostic** | Backend logs/metrics | Exception type, DB SQLSTATE, dependency name | Giới hạn quyền truy cập, redaction/retention policy |

Không gộp cả năm vào một `error.message` do thư viện hoặc database tạo.

### 2.1. Public code là contract, không phải text tự do

Ví dụ:

```text
VALIDATION_FAILED
AUTHENTICATION_REQUIRED
PERMISSION_DENIED
RESOURCE_NOT_FOUND
RESOURCE_CONFLICT
RATE_LIMITED
DEPENDENCY_UNAVAILABLE
INTERNAL_ERROR
```

Public code nên:
- Dùng tên có ý nghĩa **hành động/loại lỗi**, không gắn tên implementation.
- Không chứa request ID, timestamp, email hoặc resource ID.
- Không được tạo bằng cách nối input user.
- Có tài liệu và test tương thích khi thêm/đổi.
- Có phạm vi mà client có thể xử lý ổn định.

Một quy ước ký tự dễ quản lý là chữ hoa ASCII với underscores, ví dụ `^[A-Z][A-Z0-9_]{2,63}$`. **Regex chỉ là quy ước đặt tên**, không thay catalog allowlist. Giá trị code phải xuất phát từ **server-owned constants**, không từ raw user input hoặc exception name.

### 2.2. Message có thể thay đổi theo ngôn ngữ

Client không nên làm:

```javascript
// KHÔNG NÊN: phụ thuộc văn bản hiển thị.
if (error.message === "Permission denied") {
  showLogin();
}
```

Vì message có thể thay do localization, cải thiện từ ngữ hoặc security redaction.

Nên:

```javascript
switch (error.code) {
  case "AUTHENTICATION_REQUIRED":
    startLoginFlow();
    break;
  case "RATE_LIMITED":
    showRateLimitState();
    break;
  default:
    showGenericError();
}
```

**Message dành cho người đọc; code dành cho logic.** Đừng dùng code để đưa raw nội bộ ra response chỉ vì client muốn debugging.

### 2.3. Internal diagnostics phải được tách khỏi public response

Ví dụ log nội bộ có thể cần:

```json
{
  "level": "error",
  "request_id": "req_7f3a2c",
  "public_code": "INTERNAL_ERROR",
  "internal_category": "DB_QUERY_FAILURE",
  "db_sqlstate": "42601",
  "operation": "orders.search",
  "duration_ms": 48
}
```

Nhưng response public tương ứng chỉ nên có `INTERNAL_ERROR` cùng thông điệp an toàn. Đoạn log minh họa không bao gồm SQL text, raw parameters hay secret. Nếu log exception/stack trong kho nội bộ, vẫn phải có **redaction, access control và retention**.

## 3. Error taxonomy: phân loại theo ý nghĩa, không theo exception string

Một ứng dụng có thể chia lỗi theo các nhóm:

1. **Request validation:** HTTP envelope, JSON schema, type/range/format.
2. **Authentication:** thiếu hoặc không hợp lệ credential.
3. **Authorization:** principal không được làm action trên resource.
4. **Resource lifecycle:** không tồn tại, đã bị xóa, chưa sẵn sàng.
5. **Business conflict:** version conflict, duplicate external reference, invalid state transition.
6. **Rate/resource policy:** throttling, quota, size limits.
7. **Dependencies:** DB/queue/cache/third-party unavailable hoặc timeout.
8. **Internal defect:** unhandled exceptions, invariant violation, developer query bug.

Các nhóm không phải lúc nào cũng ánh xạ một-một sang status, nhưng **cùng một loại lỗi công khai phải có chính sách ổn định**.

### 3.1. Catalog ví dụ

| Public code | HTTP status thường dùng | Khi nào phù hợp? | Public detail nên tiết lộ |
| --- | --- | --- | --- |
| `INVALID_REQUEST` | 400 | JSON sai cú pháp hoặc request shape không hợp lệ | Mô tả chung về request |
| `VALIDATION_FAILED` | 400 hoặc 422 theo API contract | Một hay nhiều fields sai format/range | Những field codes đã allowlist |
| `AUTHENTICATION_REQUIRED` | 401 | Cần xác thực hợp lệ | Hướng client thực hiện auth flow |
| `PERMISSION_DENIED` | 403 | Principal đã nhận diện nhưng không có quyền | Không lộ policy internals |
| `RESOURCE_NOT_FOUND` | 404 | Resource không tồn tại hoặc được che theo policy | Thông điệp thống nhất |
| `RESOURCE_CONFLICT` | 409 | Xung đột state/version/duplicate hợp nghiệp vụ | Mô tả business conflict an toàn |
| `PAYLOAD_TOO_LARGE` | 413 | Body lớn hơn giới hạn | Giới hạn public nếu có chủ đích |
| `RATE_LIMITED` | 429 | Vượt rate/quota policy | Hướng retry hợp lệ, không lộ thuật toán |
| `DEPENDENCY_UNAVAILABLE` | 503 | Dịch vụ phụ thuộc tạm không khả dụng | Thông điệp chung, retry theo policy |
| `UPSTREAM_TIMEOUT` | 504 ở gateway tương ứng | Gateway/proxy chờ upstream quá hạn | Không tiết lộ topology nhạy cảm |
| `INTERNAL_ERROR` | 500 | Lỗi backend không được công bố | Câu chung và correlation ID |

**Lưu ý:** 400 so với 422 là lựa chọn nhất quán theo API contract. `504` phù hợp khi thành phần thực sự đóng vai trò gateway/proxy; một backend timeout đơn lẻ không cần tự nhận mình là gateway. Với lỗi dependency khác, chọn 502/503/500 theo kiến trúc thực tế và ghi rõ chính sách.

### 3.2. Đừng ép toàn bộ errors thành HTTP 200

Một REST endpoint trả:

```json
{"success": false, "code": "INTERNAL_ERROR"}
```

với HTTP 200 cho mọi lỗi khiến HTTP tooling, metrics, SDKs và retry policy khó hoạt động đúng. Trừ khi một protocol/legacy contract có lý do riêng, hãy giữ HTTP semantics chính xác.

**Ngoại lệ cần hiểu:** GraphQL và một số RPC protocols có response envelope/status conventions khác REST; không copy máy móc quy tắc HTTP JSON sang mọi transport.

### 3.3. Đừng ép toàn bộ errors thành 500

Nếu client gửi một JSON body sai định dạng, đó thường là 400; nếu bị rate limit, đó thường là 429. Trả 500 cho mọi thứ:
- Khiến client retry những request sẽ luôn fail.
- Làm méo health/availability metrics.
- Gây alert fatigue.
- Che đi bug validation và authorization.

Ngược lại, **đừng trả 400 chỉ vì một SQL parser exception xảy ra**: đó có thể là lỗi xây query của backend, không phải “user input invalid”.

## 4. Một public code không phải một raw exception class

Không nên xuất class name:

```json
{
  "code": "org.postgresql.util.PSQLException",
  "message": "relation internal_tokens does not exist"
}
```

Hoặc:

```json
{
  "code": "TypeError: Cannot read properties of undefined",
  "stack": "..."
}
```

Những dữ liệu này:
- Gắn public API với implementation.
- Tiết lộ công nghệ, cấu trúc hoặc điều kiện DB.
- Tạo một oracle cho những input khác nhau.
- Khó ổn định qua lần nâng version.
- Có thể chứa secrets và raw values.

**Mapping phải có chủ đích** từ exception/domain error đã biết sang catalog công khai; mọi lỗi chưa phân loại cần **fallback fail-closed**, ví dụ `INTERNAL_ERROR`.

### 4.1. Unknown exception phải thuộc nhóm an toàn

Một JavaScript error tự do như:

```javascript
throw new Error("Cannot connect to db.internal:5432 for user ...");
```

không được tự trở thành `detail` của HTTP response. Đưa vào logging nội bộ có redaction (và chỉ khi phù hợp), rồi trả:

```json
{
  "code": "INTERNAL_ERROR",
  "message": "An unexpected error occurred.",
  "request_id": "req_7f3a2c"
}
```

**Không nên “để nhanh” trả `err.message` nếu `NODE_ENV !== "production"`** trong môi trường mà người dùng khác có thể truy cập. Debug output nên nằm trong logs hoặc developer tooling có kiểm soát, không phải một điều kiện môi trường dễ cấu hình sai.

## 5. Tách lỗi công khai và lỗi nội bộ bằng một policy registry

Thay vì từng endpoint tự quyết định HTTP status, có thể tạo catalog:

```javascript
export const PUBLIC_ERRORS = Object.freeze({
  INVALID_REQUEST: {
    status: 400,
    title: "Invalid request",
    retryable: false,
  },
  VALIDATION_FAILED: {
    status: 400,
    title: "Request validation failed",
    retryable: false,
  },
  AUTHENTICATION_REQUIRED: {
    status: 401,
    title: "Authentication required",
    retryable: false,
  },
  PERMISSION_DENIED: {
    status: 403,
    title: "Permission denied",
    retryable: false,
  },
  RESOURCE_NOT_FOUND: {
    status: 404,
    title: "Resource not found",
    retryable: false,
  },
  RESOURCE_CONFLICT: {
    status: 409,
    title: "Resource conflict",
    retryable: false,
  },
  RATE_LIMITED: {
    status: 429,
    title: "Too many requests",
    retryable: true,
  },
  DEPENDENCY_UNAVAILABLE: {
    status: 503,
    title: "Service temporarily unavailable",
    retryable: true,
  },
  INTERNAL_ERROR: {
    status: 500,
    title: "An unexpected error occurred",
    retryable: false,
  },
});
```

**Điều cần review:** `retryable: true` không phải cam kết client được retry **mọi HTTP method ngay lập tức**. Retry còn phụ thuộc idempotency, `Retry-After`, backoff, số lần thử và policy của request. `INTERNAL_ERROR` không nên mặc định retry.

### 5.1. Public code tập trung giúp tránh drift

Nếu một controller trả `"VALIDATION_ERROR"`, controller khác trả `"BAD_INPUT"` và worker trả `"INVALID_PARAMETER"` cho cùng lỗi contract, client phải xử lý ba mã. Một registry giúp:
- Thống nhất naming và status.
- Giới hạn code để không rò message nội bộ.
- Sinh tài liệu SDK/API.
- Kiểm tra backward compatibility.
- Có metric labels cardinality thấp.
- Review privacy/security khi thêm code.

### 5.2. Registry không thay phân loại business

Không nên map mọi `UniqueViolation` thành `RESOURCE_CONFLICT` nếu điều đó có thể **tiết lộ một secret identifier đã tồn tại**. Mapping phải xét context: uniqueness của public order reference có thể công bố; uniqueness của email/account lookup có thể cần phản hồi **không tiết lộ sự tồn tại**.

Một mã lỗi nhất quán cần chính sách **ai được thấy nó** chứ không chỉ status.

## 6. Problem Details: cấu trúc phản hồi REST phù hợp

Chuẩn **Problem Details for HTTP APIs** (RFC 9457) định nghĩa JSON media type `application/problem+json` và các trường phổ biến:

- `type`: URI xác định loại vấn đề; nếu không có type riêng, chuẩn có mặc định tương ứng.
- `title`: mô tả ngắn, thường ổn định theo `type`.
- `status`: HTTP status code mô tả vấn đề.
- `detail`: diễn giải an toàn về occurrence cụ thể.
- `instance`: URI reference xác định occurrence cụ thể nếu muốn.

Ứng dụng có thể có những **extension members** như `code` hoặc `request_id`, miễn hợp đồng rõ.

Ví dụ:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
```

```json
{
  "type": "https://api.example.com/problems/resource-conflict",
  "title": "Resource conflict",
  "status": 409,
  "detail": "The resource cannot be updated in its current state.",
  "code": "RESOURCE_CONFLICT",
  "request_id": "req_7f3a2c"
}
```

### 6.1. `type` URL không phải nơi chứa input

URI dùng làm `type` thường là một **identifier ổn định** do server sở hữu, có thể được liên kết tới tài liệu. Đừng xây nó bằng raw exception message, SQLSTATE, table name, user ID hoặc query string.

### 6.2. `instance` có thể vắng mặt

Nếu URL endpoint chứa ID bí mật hoặc full path/query parameters, không nhất thiết phải đưa raw request URL vào `instance`. Có thể dùng một opaque request reference đã được phát hành phù hợp, hoặc **bỏ `instance`** và chỉ đưa `request_id` an toàn làm extension.

### 6.3. `status` trong body phải khớp HTTP status

Một error body có `"status": 400` nhưng HTTP status 500 tạo ambiguity. Nếu API dùng Problem Details, hãy kiểm tra **actual HTTP status** và field `status` khớp nhau khi có field đó.

### 6.4. Một lựa chọn khác: envelope nội bộ API

Không phải dự án nào cũng bắt buộc dùng Problem Details. Một JSON contract như sau cũng có thể ổn định:

```json
{
  "error": {
    "code": "RESOURCE_CONFLICT",
    "message": "The resource cannot be updated.",
    "request_id": "req_7f3a2c"
  }
}
```

**Điểm quan trọng là không trộn nhiều envelope formats tùy controller**. Nếu đang có một API legacy, nên đưa việc chuyển sang Problem Details qua versioning và migration, không tự thay response shape phá clients.

## 7. Authentication, authorization và not-found: ba câu hỏi khác nhau

- **401 Unauthorized** (tên HTTP lịch sử) thường chỉ tình huống yêu cầu xác thực hợp lệ/chưa cung cấp hoặc credential không hợp lệ. Đối với schemes như Bearer, response phải tuân thủ chính sách `WWW-Authenticate` tương ứng.
- **403 Forbidden** thường có nghĩa server hiểu request nhưng **không cho phép action**.
- **404 Not Found** có thể có nghĩa resource không tồn tại, **hoặc server cố ý không xác nhận sự tồn tại với caller** theo chính sách bảo mật.

Đừng đồng nhất ba trường hợp bằng cách dùng chung `AUTH_FAILED` mọi nơi.

### 7.1. Khi nào chủ đích trả 404 thay 403?

Ví dụ một user thuộc tenant A yêu cầu một tài liệu của tenant B. Policy có thể muốn **không để lộ tài liệu ấy tồn tại**:

```json
{"code": "RESOURCE_NOT_FOUND", "message": "Resource not found"}
```

với HTTP 404 cho cả:
- ID không tồn tại.
- ID tồn tại nhưng caller không được phép biết.

Điều đó chỉ có tác dụng nếu **những kênh quan sát khác cũng đủ nhất quán**: HTTP headers, payload shape, response timing, cache behavior, error detail và side effects. Không thể bảo đảm timing hoàn toàn bằng cách đổi status code; cần đo và làm giảm oracle phù hợp.

### 7.2. Authorization phải xảy ra trước khi lộ chi tiết

Một endpoint không nên trả `DOCUMENT_ARCHIVED` cho một user không có quyền xem tài liệu nếu điều đó tiết lộ trạng thái tài liệu. Cần cân nhắc thứ tự:
1. Xác định principal.
2. Kiểm tra permission để tiết lộ resource.
3. Kiểm tra tồn tại/state theo policy.
4. Chỉ sau đó trả domain-specific code nếu caller được phép.

Một số hệ thống query resource trước để đánh giá ACL. Khi đó các **observable responses** vẫn phải tuân chính sách privacy, và lookup phải được thực hiện an toàn.

## 8. Enumeration: error code nhất quán làm giảm một loại oracle

Một chức năng đăng nhập có thể tiết lộ danh sách usernames nếu trả:

```text
UNKNOWN_USERNAME
INVALID_PASSWORD
ACCOUNT_EXISTS_BUT_LOCKED
```

cho những tình huống khác nhau trước khi xác thực principal.

Với flow có yêu cầu chống account enumeration, dùng một phản hồi công khai chung như `AUTHENTICATION_FAILED` trong những trường hợp nên không phân biệt, cùng chính sách timing/rate limiting/side effects tương ứng.

### 8.1. Ví dụ reset password

Với yêu cầu quên mật khẩu, một policy thường là trả **cùng status/body** cho email có hoặc không có account:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
```

```json
{
  "message": "If the account is eligible, further instructions will be sent."
}
```

Đây là **phản hồi thành công ở mức nhận request**, không phải một error code. Cần bảo vệ thêm:
- Rate limit/captcha hoặc chống abuse theo policy.
- Không để timing khác biệt dễ suy đoán.
- Không phát ra link/token trong response.
- Không log email/token không cần.
- Không để queue/SMTP errors biến thành oracle dễ quan sát.

**Không thể khẳng định bảo vệ enumeration chỉ bằng một message giống nhau**; còn timing, headers, request quotas và phụ thuộc phía sau.

### 8.2. Sau khi principal đã được xác minh

Đối với user đã đăng nhập và **có quyền xem trạng thái chính tài khoản của họ**, những code cụ thể hơn có thể phù hợp, ví dụ `MFA_REQUIRED` hoặc `PASSWORD_CHANGE_REQUIRED`. Mức chi tiết phụ thuộc chính sách quyền, không phải vì cần “một code chung cho tất cả”.

## 9. Error-based injection: DB exception là tín hiệu không được tiết lộ

Một lỗi SQL injection có thể tạo ra những phản hồi khác nhau theo cách database parse và execute câu lệnh. Nếu backend trả raw DB errors, attacker có thể biết:
- SQL dialect, query structure, table/column names.
- Kiểu dữ liệu và constraint names.
- Những biểu thức nào được chấp nhận.
- Một điều kiện truy vấn có đúng/sai không qua lỗi hoặc khác biệt response.
- Các loại database function hoặc execution paths.

**Mức lỗi cụ thể có thể trở thành một kênh quan sát cho injection**, đặc biệt khi query source đã có điểm ghép raw input.

### 9.1. Chống mẫu

```javascript
// KHÔNG NÊN: SQL exception message ra HTTP.
try {
  const result = await db.query(sqlBuiltFromRequest);
  res.json(result.rows);
} catch (err) {
  res.status(500).json({
    code: err.code,
    message: err.message,
    stack: err.stack,
  });
}
```

Đây là lỗi kép:
1. `sqlBuiltFromRequest` có thể là SQL concatenation.
2. Response **trả diagnostic nội bộ** thành public error.

### 9.2. Phòng vệ đúng là hai lớp độc lập

**Lớp 1 — ngăn injection:** SQL query phải dùng prepared statements/bind parameters; dynamic identifiers dùng allowlist/trusted builder.

**Lớp 2 — ngăn diagnostic leak:** raw database errors chỉ được phân loại/log nội bộ; public response là một mã ổn định phù hợp.

```text
Untrusted input -> schema/type validation
                -> prepared SQL + tenant authorization
                -> DB exception if any
                -> safe error mapper
                -> public code + request ID
                -> restricted structured internal logs
```

### 9.3. Đừng dùng generic error handling để che lỗi injection thay vì sửa nó

Ngay cả khi tất cả DB errors đều trở thành `INTERNAL_ERROR`, SQL injection vẫn có thể hoạt động:
- Query trả dữ liệu sai.
- Bool/result count thay đổi.
- Response timing thay đổi.
- Thao tác ghi được thực hiện nếu DB role có quyền.
- Side effects tồn tại dù không có raw SQL error.

**Error code nhất quán làm giảm information disclosure, không tự phòng SQL injection.**

## 10. SQLSTATE và DB error codes: giữ trong internal mapping

Database drivers có thể trả những mã khác với public API codes.

| Tín hiệu nội bộ | Ý nghĩa thường gặp | Public mapping cần cân nhắc |
| --- | --- | --- |
| PostgreSQL `23505` | Unique violation | `RESOURCE_CONFLICT` nếu không làm lộ thông tin nhạy cảm |
| PostgreSQL `23503` | Foreign key violation | `VALIDATION_FAILED`/`RESOURCE_CONFLICT` tùy business contract |
| PostgreSQL `42501` | Insufficient privilege | Thường là `INTERNAL_ERROR` nếu do service misconfiguration |
| PostgreSQL `42601` | SQL syntax error | Thường `INTERNAL_ERROR`, điều tra bug/query injection |
| PostgreSQL `22P02` | Invalid text representation | Input error hoặc internal mapping bug; không tự ép 400 |
| DB connection timeout | Dependency failed | `DEPENDENCY_UNAVAILABLE`/gateway timeout policy |
| Unknown DB exception | Không phân loại được | `INTERNAL_ERROR` |

**Cùng SQLSTATE không nhất thiết có cùng public code** ở mọi business operation.

### 10.1. Tại sao `23505` không luôn là “email đã tồn tại”?

Một unique constraint trên user email có thể xác nhận một account tồn tại. Trong một flow public registration nhạy cảm với enumeration, việc trả `EMAIL_ALREADY_REGISTERED` có thể tạo information leak. Có thể cần một thông báo/mã trung tính hoặc workflow khác tùy yêu cầu sản phẩm.

Trong một API chỉ dành cho admin có quyền quản lý account, một conflict cụ thể hơn có thể hợp lệ. **Public mapping phụ thuộc authorization context và privacy policy.**

### 10.2. `42501` là lỗi hạ tầng hay lỗi quyền người dùng?

Nếu service dùng read-only DB account nhưng code vô tình chạy `UPDATE`, PostgreSQL có thể báo `42501`. Không nên tự biến lỗi đó thành HTTP 403 `PERMISSION_DENIED` với ý nghĩa “caller không có quyền”.

Đây có thể là **lỗi cấu hình/code của server**, cần trả `INTERNAL_ERROR` và alert nội bộ. **Authorization của người dùng** và **quyền của database service account** là hai ranh giới khác nhau.

### 10.3. Không lấy raw SQLSTATE làm public code

SQLSTATE là mã hữu ích cho logs và routing nội bộ, nhưng biến nó thành error public cho mọi query làm:
- Gắn SDK với database vendor.
- Bộc lộ chi tiết implementation.
- Dễ gây sai business semantics.
- Có thể tạo tín hiệu cho attacker phân biệt DB execution paths.

Nếu cần công bố một điều kiện business cụ thể, tạo **public domain code** riêng sau khi qua chính sách mapping.



## 11. Node.js/Express: xây centralized error handler với public allowlist

Một cơ chế phổ biến là tạo **lớp lỗi nghiệp vụ có chủ đích** và **một error middleware** chịu trách nhiệm chuyển mọi exception sang error contract.

Ví dụ (rút gọn để làm rõ cơ chế):

```javascript
// error-policy.mjs
import crypto from "node:crypto";

export const ERROR_POLICY = Object.freeze({
  VALIDATION_FAILED: {
    status: 400,
    title: "Request validation failed",
  },
  AUTHENTICATION_REQUIRED: {
    status: 401,
    title: "Authentication required",
  },
  PERMISSION_DENIED: {
    status: 403,
    title: "Permission denied",
  },
  RESOURCE_NOT_FOUND: {
    status: 404,
    title: "Resource not found",
  },
  RESOURCE_CONFLICT: {
    status: 409,
    title: "Resource conflict",
  },
  RATE_LIMITED: {
    status: 429,
    title: "Too many requests",
  },
  DEPENDENCY_UNAVAILABLE: {
    status: 503,
    title: "Service temporarily unavailable",
  },
  INTERNAL_ERROR: {
    status: 500,
    title: "An unexpected error occurred",
  },
});

export class PublicApiError extends Error {
  constructor(code) {
    if (!Object.hasOwn(ERROR_POLICY, code) ||
        code === "INTERNAL_ERROR") {
      throw new TypeError("Unknown application error code");
    }

    super(code);
    this.name = "PublicApiError";
    this.code = code;
  }
}

export function assignRequestId(req, _res, next) {
  // Server generates the ID. Do not trust arbitrary client header bytes.
  req.requestId = crypto.randomUUID();
  next();
}

export function classifyForClient(err) {
  const code =
    err instanceof PublicApiError &&
    Object.hasOwn(ERROR_POLICY, err.code)
      ? err.code
      : "INTERNAL_ERROR";

  return { code, ...ERROR_POLICY[code] };
}

export function errorHandler(logger) {
  return function handleError(err, req, res, next) {
    if (res.headersSent) {
      return next(err);
    }

    const exposed = classifyForClient(err);

    // Structured internal log: no raw query, credentials or user input.
    logger.error({
      request_id: req.requestId,
      public_code: exposed.code,
      internal_type: err?.constructor?.name,
    }, "request failed");

    const typeSlug =
      exposed.code.toLowerCase().replaceAll("_", "-");

    return res.status(exposed.status)
      .type("application/problem+json")
      .json({
        type: "https://api.example.com/problems/" + typeSlug,
        title: exposed.title,
        status: exposed.status,
        code: exposed.code,
        request_id: req.requestId,
      });
  };
}
```

**Các điểm bảo mật:**

1. Chỉ `PublicApiError` được server tạo có mã thuộc registry mới được trả dưới dạng lỗi cụ thể.
2. Một exception từ driver có property `code` trùng tên mã public **không tự được tin**.
3. Unknown exception rơi về `INTERNAL_ERROR`, không dùng raw `err.message`.
4. HTTP status do registry quyết định, không đọc `err.status` tùy ý.
5. Request ID được server sinh; không phản chiếu raw client header.
6. Public type URI được tạo từ **code allowlisted**, không có input động.
7. Logs chỉ đưa structured metadata tối thiểu. Internal stack có thể được ghi ở secured diagnostic storage nếu đã scrub, không xuất ra client.
8. Nếu headers đã gửi, middleware không cố ghi thêm một JSON response, mà chuyển lỗi cho cơ chế downstream thích hợp.

### 11.1. Cài middleware đúng thứ tự

Ví dụ Express:

```javascript
import express from "express";
import {
  assignRequestId,
  errorHandler,
  PublicApiError,
} from "./error-policy.mjs";

const app = express();

app.use(assignRequestId);
app.use(express.json({ limit: "256kb" }));

app.get("/reports/:id", async (req, res) => {
  const principal = req.authenticatedPrincipal;
  if (!principal) {
    throw new PublicApiError("AUTHENTICATION_REQUIRED");
  }

  const report = await lookupAuthorizedReport(
    principal,
    req.params.id
  );

  if (!report) {
    throw new PublicApiError("RESOURCE_NOT_FOUND");
  }

  res.json(report);
});

// Handler cho error ở cuối routes.
app.use(errorHandler(logger));
```

Đây là **sơ đồ wiring**, không phải một ứng dụng có đầy đủ imports/authn/repository/logger. **Trong Express 5**, rejected promises từ async route handlers được chuyển vào error flow; **trong Express 4**, cần dùng async wrapper hoặc cơ chế khác để chuyển rejected promises tới `next(err)`. Không copy snippet rồi giả định mọi Express version bắt async errors giống nhau.

### 11.2. Parser errors cần mapping riêng

JSON parser có thể phát sinh `SyntaxError` hoặc lỗi request body quá lớn trước khi route chạy. Không nên trả raw parser message; đồng thời không nên quy tất cả parser errors thành 500.

Có thể:
- Tạo adapter chuyển **known JSON syntax failures** thành `INVALID_REQUEST`.
- Chuyển **known request body size failures** thành `PAYLOAD_TOO_LARGE`.
- Để unknown exceptions về `INTERNAL_ERROR`.
- Không dựa vào một `err.message` chứa từ khóa “invalid” hoặc “size” để phân loại.

Nếu registry mẫu ở mục 11 chưa có `INVALID_REQUEST`/`PAYLOAD_TOO_LARGE`, hãy bổ sung chúng với mapping đã review và test status 400/413.

### 11.3. PublicApiError không nhận arbitrary detail

Ở mã trên, class chỉ nhận **code thuộc catalog**. Nếu cần field-level errors, tạo **safe structured details** với một tập field names/rules có allowlist; không nối raw error text vào `detail`.

Trường hợp developer muốn trả một message cụ thể cho user cần một cơ chế review: stable code, known field, non-sensitive value, localization key; không tạo API từ `throw new Error(userInput)`.

## 12. Domain layer: mapper từ lỗi nghiệp vụ sang mã công khai

Một service có thể trả các domain exceptions như:

```text
ReportNotReady
OwnershipDenied
DuplicatePublicReference
InvalidReportDateRange
PaymentProviderUnavailable
```

Không nhất thiết công bố trực tiếp những tên class đó. Mapping ví dụ:

| Internal domain result | Public code | Điều kiện |
| --- | --- | --- |
| Report đang chờ xử lý, caller có quyền xem | `REPORT_NOT_READY` | Code cụ thể có ích cho client |
| Resource không tồn tại hoặc không được phép biết | `RESOURCE_NOT_FOUND` | Không tiết lộ resource existence |
| Principal đã xác thực nhưng thiếu action | `PERMISSION_DENIED` | Caller được phép biết lý do quyền |
| Trùng external reference đã được phép công bố | `RESOURCE_CONFLICT` | Không tạo account/resource enumeration |
| Date range sai schema/range | `VALIDATION_FAILED` | Field codes đã kiểm soát |
| Upstream tạm không khả dụng | `DEPENDENCY_UNAVAILABLE` | Retry policy có giới hạn |
| DB schema mismatch hoặc coding error | `INTERNAL_ERROR` | Internal alert và fix |

### 12.1. Không phải domain errors nào cũng cần public code riêng

Nếu client không có action khác giữa:
- `CUSTOMER_NAME_TOO_LONG`.
- `CUSTOMER_NAME_HAS_INVALID_CONTROL`.

có thể dùng một code `VALIDATION_FAILED`, kèm field-level safe subcode nếu cần hỗ trợ UI.

Ngược lại, khi client thật sự cần:
- Chờ job hoàn thành.
- Yêu cầu user xác thực lại.
- Hiển thị conflict về version.
- Bật bước MFA sau khi đã xác minh principal.

thì một code cụ thể có thể đáng giá. **Phân nhóm theo hành vi client và quyền tiết lộ**, không tạo một public code cho mỗi exception type trong codebase.

### 12.2. Error precedence phải có quy tắc

Một request có thể đồng thời:
- Chứa field không hợp lệ.
- Trỏ tới resource không tồn tại.
- Đến từ principal chưa xác thực.

Nếu mỗi endpoint tự kiểm tra theo thứ tự khác nhau, response có thể tiết lộ state khác nhau. Tài liệu hóa thứ tự kiểm tra, ví dụ:
1. Giới hạn request transport/size và parse cơ bản.
2. Xác thực principal.
3. Kiểm tra quyền thao tác/có thể biết resource.
4. Kiểm tra domain input/state theo chính sách.
5. Thực hiện side effects qua trusted APIs.

**Thứ tự cụ thể tùy endpoint**: một số validation có thể diễn ra trước auth để bảo vệ tài nguyên, nhưng phải đảm bảo không làm lộ resource state hoặc thông tin nội bộ trước khi caller có quyền. Không coi một thứ tự duy nhất là đúng cho mọi API.

## 13. Python/FastAPI: exception handler trả mã ổn định

FastAPI có exception handlers cho request validation và application exceptions. Một mẫu có thể dùng:

```python
from dataclasses import dataclass
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

app = FastAPI(debug=False)

PUBLIC = {
    "VALIDATION_FAILED": (400, "Request validation failed"),
    "AUTHENTICATION_REQUIRED": (401, "Authentication required"),
    "PERMISSION_DENIED": (403, "Permission denied"),
    "RESOURCE_NOT_FOUND": (404, "Resource not found"),
    "RESOURCE_CONFLICT": (409, "Resource conflict"),
    "INTERNAL_ERROR": (500, "An unexpected error occurred"),
}

@dataclass(frozen=True)
class DomainFailure(Exception):
    code: str

def make_problem(code: str, request_id: str):
    status, title = PUBLIC[code]
    slug = code.lower().replace("_", "-")

    return JSONResponse(
        status_code=status,
        media_type="application/problem+json",
        content={
            "type": "https://api.example.com/problems/" + slug,
            "title": title,
            "status": status,
            "code": code,
            "request_id": request_id,
        },
    )

def request_id_for(request: Request) -> str:
    # Sản phẩm thật dùng request ID middleware ở trusted boundary.
    return getattr(request.state, "request_id", str(uuid4()))

@app.exception_handler(DomainFailure)
async def handle_domain_error(request: Request, exc: DomainFailure):
    code = (
        exc.code if exc.code in PUBLIC and
        exc.code != "INTERNAL_ERROR"
        else "INTERNAL_ERROR"
    )
    return make_problem(code, request_id_for(request))

@app.exception_handler(RequestValidationError)
async def handle_validation_error(
    request: Request,
    _exc: RequestValidationError,
):
    # Không tự trả raw validation errors nếu chúng chứa user input.
    return make_problem(
        "VALIDATION_FAILED",
        request_id_for(request),
    )

@app.exception_handler(Exception)
async def handle_unexpected_error(request: Request, exc: Exception):
    # Ghi logging/tracing nội bộ với redaction ở production.
    return make_problem(
        "INTERNAL_ERROR",
        request_id_for(request),
    )
```

**Lưu ý triển khai:**
- Đây là **một mẫu error mapping**, chưa có auth middleware, API routes, metrics và exception logging.
- `DomainFailure` nên được tạo từ **server-owned code constants**, không từ raw user `code`.
- Request validation errors của framework có thể chứa input values hoặc model details; public response phải được chọn lọc.
- Default `HTTPException` và lỗi middleware/ASGI khác có cơ chế xử lý riêng. Muốn hợp đồng áp cho **mọi** 400/401/403/404/405/413/429, cần thêm handlers/adapters tương ứng và regression tests.
- `debug=False` quan trọng để tránh debug traceback pages. Không bật debug trên deployment có người dùng không tin cậy.
- Log `exc`/tracebacks ở internal secured sink với redaction; không gửi `str(exc)` tới client.
- Handler cho unknown exceptions không được che các lỗi programming và instrumentation; alert nội bộ vẫn cần.

### 13.1. Tại sao không trả `exc.errors()` trực tiếp?

Một số validation frameworks cung cấp cấu trúc lỗi gồm path, input value và context. Những trường ấy có thể chứa raw secrets, access tokens hoặc payload lớn.

Có thể chọn an toàn hơn:

```json
{
  "code": "VALIDATION_FAILED",
  "field_errors": [
    {"field": "limit", "code": "OUT_OF_RANGE"},
    {"field": "sort", "code": "UNSUPPORTED_VALUE"}
  ]
}
```

Nhưng `field` và `code` phải đến từ **schema/allowlist đã duyệt**, không lấy nguyên arbitrary deeply nested path hoặc error message có dữ liệu client.

## 14. Java/Spring: exception advice và stable public contract

Trong Spring MVC, một `@RestControllerAdvice` có thể tập trung mapping domain exceptions thành HTTP error responses. Pseudocode mô tả kiến trúc:

```java
// PSEUDOCODE kiến trúc - không phải Spring class hoàn chỉnh.
@RestControllerAdvice
class ApiErrorAdvice {

    @ExceptionHandler(DomainFailure.class)
    ResponseEntity<ApiError> handleDomain(DomainFailure failure) {
        PublicErrorPolicy policy = catalog.getOrInternal(
            failure.publicCode()
        );

        return ResponseEntity
            .status(policy.httpStatus())
            .body(new ApiError(
                policy.code(),
                policy.safeTitle(),
                currentRequestId()
            ));
    }

    @ExceptionHandler(Exception.class)
    ResponseEntity<ApiError> handleUnknown(Exception failure) {
        // Log securely; never put failure.getMessage() in response.
        return ResponseEntity.status(500).body(
            new ApiError(
                "INTERNAL_ERROR",
                "An unexpected error occurred",
                currentRequestId()
            )
        );
    }
}
```

`DomainFailure`, `ApiError`, `PublicErrorPolicy`, `catalog` và `currentRequestId()` là các abstraction **minh họa**, cần định nghĩa trong sản phẩm. Trong Spring 6+, `ProblemDetail` và các exception handling utilities có thể giúp xuất Problem Details; kiểm tra API/version và response media type thực tế.

### 14.1. Framework exceptions không nên tự rơi về raw response

Cần kiểm tra:
- Bean validation errors.
- JSON deserialization errors.
- Missing headers/params.
- Authentication/security filter errors.
- Method not allowed.
- Unsupported media type.
- Async timeout.
- Business state conflicts.
- Internal ORM/database exceptions.

Nếu chỉ mapping domain exceptions mà bỏ error responses từ security filters hoặc parser, error contract vẫn sẽ **lệch theo đường thực thi**.

## 15. .NET/ASP.NET Core: thống nhất Problem Details và exception flow

ASP.NET Core có các cơ chế như `ProblemDetails`, `IProblemDetailsService` và exception/status-code middleware tùy phiên bản. Một API cần:
- Cấu hình global exception handling.
- Ánh xạ domain errors bằng một catalog ổn định.
- Trả safe details, không raw `Exception.Message`.
- Đảm bảo validation/authorization/middleware errors cùng contract.
- Gắn request/trace ID do server kiểm soát.
- Không gửi developer exception page ra client.
- Viết integration tests trên đúng framework version và pipeline order.

Ví dụ một mapper thuần minh họa:

```csharp
public sealed record PublicError(
    string Code,
    int Status,
    string Title
);

public static PublicError MapPublicError(
    string? trustedDomainCode)
{
    return trustedDomainCode switch
    {
        "VALIDATION_FAILED" =>
            new("VALIDATION_FAILED", 400, "Request validation failed"),
        "PERMISSION_DENIED" =>
            new("PERMISSION_DENIED", 403, "Permission denied"),
        "RESOURCE_NOT_FOUND" =>
            new("RESOURCE_NOT_FOUND", 404, "Resource not found"),
        "RESOURCE_CONFLICT" =>
            new("RESOURCE_CONFLICT", 409, "Resource conflict"),
        _ =>
            new("INTERNAL_ERROR", 500, "An unexpected error occurred"),
    };
}
```

**Giới hạn:** `trustedDomainCode` phải do application/domain layer phát hành, không lấy trực tiếp từ client request body. Mapper chưa bao phủ HTTP middleware hay Exception types; production dùng appropriate ASP.NET Core APIs và tests.

## 16. GraphQL error codes: HTTP status và field errors là hai lớp

GraphQL responses có thể chứa:

```json
{
  "data": {
    "document": null
  },
  "errors": [
    {
      "message": "Resource not found",
      "path": ["document"],
      "extensions": {
        "code": "RESOURCE_NOT_FOUND",
        "request_id": "req_7f3a2c"
      }
    }
  ]
}
```

Trong GraphQL, `errors[].extensions.code` thường là vị trí lưu machine-readable code theo lựa chọn framework/application; tên và semantics cần được công bố bằng schema/contract/API docs. `extensions` là vùng extension, không có nghĩa bất kỳ framework nào cũng chuẩn hóa sẵn bộ code giống nhau.

### 16.1. Không coi GraphQL HTTP 200 đồng nghĩa thành công hoàn toàn

Một GraphQL operation có thể trả `data` một phần và `errors` cùng lúc theo field resolution và null propagation rules. HTTP status còn phụ thuộc **GraphQL-over-HTTP transport behavior và media type**. Client phải đọc:
- HTTP transport status.
- GraphQL `errors` array nếu có.
- `data` và các fields cụ thể.
- Public `extensions.code` nếu có hợp đồng.

**Không dùng một quy tắc “GraphQL luôn 200 dù lỗi gì”** cho mọi parse/validation/transport conditions.

### 16.2. Format errors tập trung

GraphQL adapter có thể:
- Chuyển known domain errors sang public `extensions.code`.
- Dùng `INTERNAL_ERROR` cho unknown exceptions.
- Không copy raw database error message vào `message`.
- Không trả stack trace trong `extensions`.
- Chỉ giữ safe `path`/`locations` nếu phù hợp privacy policy.
- Xác định behavior với partial data, invalid input và authorization failures.

### 16.3. Nested resolvers và quyền

Một top-level query có thể cho phép xem document nhưng nested `ownerEmail` hoặc `downloadUrl` cần quyền riêng. Khi lỗi xảy ra:
- Không để nested resolver trả private value rồi mới báo lỗi.
- Không tiết lộ tài nguyên bằng domain error code cụ thể trước authorization.
- Test `errors` và `data` để đảm bảo private field không xuất hiện.
- Không để cache/DataLoader phục vụ dữ liệu qua principal khác.

**Error contract không thay authorization ở từng field/resource.**

## 17. gRPC, queues và cross-service mapping

Nội bộ hệ thống có thể gồm HTTP API, gRPC services, queues và background workers. Không nhất thiết mọi transport dùng cùng HTTP status; nhưng **public semantics** có thể giữ ổn định.

Ví dụ:

| Business situation | HTTP REST | gRPC status thường tương ứng | Internal event/workflow |
| --- | --- | --- | --- |
| Invalid input | 400 hoặc 422 | `INVALID_ARGUMENT` | Reject command |
| Thiếu auth | 401 | `UNAUTHENTICATED` | Refuse request |
| Không có quyền | 403 | `PERMISSION_DENIED` | Denied event |
| Resource not found | 404 | `NOT_FOUND` | No matching resource |
| State conflict | 409 | `ABORTED`/`ALREADY_EXISTS` tùy nguyên nhân | Conflict event |
| Quota exceeded | 429 | `RESOURCE_EXHAUSTED` | Rate limit outcome |
| Dependency unavailable | 503 | `UNAVAILABLE` | Retryable failure |
| Internal defect | 500 | `INTERNAL` | Incident/alert |

**Bảng là định hướng, không phải ánh xạ bắt buộc một-một.** Chọn gRPC status theo ngữ nghĩa cụ thể; ví dụ version conflict có thể dùng `ABORTED`, duplicate creation có thể dùng `ALREADY_EXISTS`. Một số RPC frameworks hỗ trợ structured error details như `google.rpc.ErrorInfo` với reason/domain/metadata; chỉ đặt **safe metadata**, không dùng nó làm nơi nhét raw exception hoặc secrets.

### 17.1. Không truyền raw exception qua service boundary

Một gRPC upstream có thể trả internal status, một queue worker có thể báo processing failure. Gateway phải **chọn public mapping theo contract của endpoint**, không chuyển nguyên raw upstream message ra Internet.

Flow minh họa:

```mermaid
flowchart LR
    A["Web/API client"] --> B["Public API gateway"]
    B --> C["Domain service / gRPC"]
    C --> D["Database / external provider"]
    D --> E["Internal diagnostic"]
    E --> F["Internal classification"]
    F --> G["Public error catalog"]
    G --> B
    H["Tracing + restricted logs"] --- E
```

### 17.2. Retry ở queue không đồng nghĩa error code public

Một background job có thể có trạng thái `FAILED_RETRYABLE` và `FAILED_PERMANENT` trong workflow. Đây là **job state**, không nhất thiết là một HTTP public code. API nên công bố trạng thái job/operation theo hợp đồng riêng; không expose raw stack trace của worker.

### 17.3. Lỗi tầng dưới có thể bị đổi theo quyền caller

Một upstream trả `NOT_FOUND` với metadata riêng chưa chắc downstream client được phép biết đúng resource ấy có tồn tại. Public gateway vẫn phải xét **principal và privacy policy** trước khi trả code cụ thể.

## 18. Retry, idempotency và `Retry-After`

Một stable error code nên đi kèm **behavior được tài liệu hóa**, ví dụ:
- `VALIDATION_FAILED`: sửa input trước khi gửi lại.
- `AUTHENTICATION_REQUIRED`: thực hiện auth flow.
- `PERMISSION_DENIED`: không retry nguyên request để hy vọng có quyền.
- `RESOURCE_CONFLICT`: refresh state hoặc giải quyết version conflict.
- `RATE_LIMITED`: backoff theo policy.
- `DEPENDENCY_UNAVAILABLE`: retry có giới hạn khi request idempotent hoặc có idempotency key.

### 18.1. Không retry mọi `5xx` vô điều kiện

Một `POST` có thể đã được downstream thực thi thành công nhưng response bị mất. Retry thiếu idempotency có thể **tạo giao dịch trùng** hoặc gửi email hai lần.

Cần:
- Idempotency key cho những operations cần retry an toàn.
- Retry budget, exponential backoff và jitter.
- Kiểm tra loại operation có thể retry.
- Deadline/cancellation propagation.
- Request deduplication ở server khi cần.
- Không dùng mã public để quyết định retry mà bỏ qua semantics của action.

### 18.2. `Retry-After` chỉ được gửi khi có ý nghĩa

Đối với 429 hoặc 503, có thể công bố `Retry-After` khi policy có thông tin chính xác/hữu ích. Header này dùng syntax của HTTP (delay-seconds hoặc HTTP-date theo chuẩn tương ứng), không phải nơi phản chiếu raw user input.

**Đừng hứa một thời điểm retry chắc chắn nếu backend không biết.** Nếu không có thông tin đáng tin, client có thể áp backoff policy của chính mình.

### 18.3. Không làm lộ quota/tenant internals

Một response có thể nói “rate limited” nhưng không cần tiết lộ database table names, nội bộ shard, rate algorithm hoặc quota của tenant khác. Rate-limit headers nên được công bố theo chính sách nhất quán, có review security.

## 19. Correlation ID, trace ID và privacy

Error code nói **loại lỗi**; correlation/request ID nói **lần xảy ra**. Đây là hai lớp khác nhau.

Một request ID tốt:
- Đủ ngẫu nhiên/khó đoán khi cần.
- Được generate ở trusted entrypoint hoặc xác thực chặt.
- Không chứa username, email, access token hay secret.
- Được propagate có kiểm soát qua services.
- Có thể tìm logs/traces trong hệ thống giám sát nội bộ.
- Không phải một URL tự cấp quyền xem logs.

### 19.1. Không dùng client header thô làm log identity

Nếu backend chấp nhận `X-Request-ID` từ client và ghi nguyên vào logs, attacker có thể chèn ký tự control/line breaks hoặc một ID cố ý giả mạo để làm nhiễu correlation.

Chọn một trong:
- Sinh request ID phía server.
- Hoặc validate, giới hạn độ dài/charset và chuẩn hóa header theo trusted-proxy rules.

Structured logging vẫn cần escape/control-character handling. Không dùng request ID như một credential, và không trả logs nội bộ chỉ vì caller biết ID.

### 19.2. Tracing và quan hệ parent-child

Trong một request đi qua gateway → API → DB service:
- Mỗi span có trace/span context theo hệ tracing.
- Public response có thể chứa một opaque request ID.
- Internal logs liên kết được qua trace ID.
- Sampling/retention không làm rò PII.
- Không phản chiếu raw distributed tracing headers tùy ý thành public error field.

**Một correlation ID giúp điều tra, không thay việc giấu nội dung nhạy cảm.**

## 20. Error logs có thể trở thành sink của injection

Một error message có thể chứa dữ liệu do user kiểm soát. Nếu logger ghi raw strings theo text lines, input chứa CR/LF có thể tạo **log forging/log injection**. Nếu log viewer render HTML không an toàn, output của logger có thể gây XSS trong dashboard.

### 20.1. Structured logging và escaping

Nên:

```javascript
logger.warn({
  request_id: req.requestId,
  code: "VALIDATION_FAILED",
  field: "email",
  input_size: inputLength,
}, "invalid input");
```

Hạn chế:

```javascript
// KHÔNG NÊN: raw user input dễ lộ PII hoặc log forging.
logger.warn("invalid value: " + req.body.email);
```

Ngay cả structured logs vẫn cần:
- Access control.
- PII/secret redaction.
- Retention và storage limits.
- Output encoding trong log viewer.
- Giới hạn event size.
- Cơ chế xử lý control characters của exporter.
- Không đưa raw SQL/GraphQL variables vào logs mặc định.

### 20.2. Error cardinality có thể làm quá tải observability

Một metric label `error_code` phải thuộc **tập mã hữu hạn**, không được set thành `err.message` hoặc resource ID của user. Nếu dùng raw messages làm label, số time series có thể tăng không giới hạn, gây chi phí vận hành và làm mất hiệu quả cảnh báo.

**Error codes nhất quán là một công cụ giảm cardinality**, ngoài việc giúp client quyết định hành động.

## 21. Safe messages và localization

Một error catalog có thể định nghĩa:
- `code` cố định.
- `status` cố định theo endpoint contract.
- `message_key` phục vụ i18n.
- Safe default title/detail.
- Danh sách public fields có thể xuất.
- Client actions/retry hints.
- Privacy class.

Ví dụ metadata nội bộ:

```json
{
  "code": "VALIDATION_FAILED",
  "http_status": 400,
  "message_key": "errors.validation_failed",
  "retryable": false,
  "public_fields": ["field", "rule"]
}
```

Nếu client dùng Tiếng Việt, `message` có thể là “Dữ liệu gửi lên không hợp lệ”; với English có thể là “Request validation failed”. **Code phải giữ nguyên**, không tạo `VALIDATION_FAILED_VI`.

### 21.1. Không xây message bằng raw values từ lỗi

Ví dụ nguy hiểm:

```python
# KHÔNG NÊN: raw field value có thể chứa secret.
detail = f"Invalid email: {request.email}"
```

Có thể thay bằng:
- `"Email address format is invalid."`.
- Field key `"email"` từ schema allowlist.
- Rule code `"INVALID_FORMAT"`.

Nếu UI muốn highlight input sai, **UI đã có giá trị user nhập trong form**; server không cần echo lại nó qua error response.

### 21.2. Field-level validation phải giới hạn path

Một parser có thể trả deeply nested paths, array indices và object keys do client kiểm soát. Không đưa chúng nguyên vẹn ra public error khi có nguy cơ:
- Đưa secret/data structure nội bộ ra ngoài.
- Tạo response rất lớn.
- Gây XSS khi frontend render thông báo sai cách.
- Tạo high-cardinality metrics.

Nên giới hạn số lỗi, độ sâu path, và ánh xạ về những field names đã định trong API schema.

## 22. Business conflict codes: cụ thể vừa đủ và đúng quyền

Một `409 Conflict` có thể xảy ra khi:
- Resource đã ở trạng thái không cho chuyển.
- Optimistic concurrency version không khớp.
- Idempotency key bị dùng lại với payload khác.
- Một external reference trùng.
- Một operation đang xử lý.

Một API có thể định nghĩa:
- `RESOURCE_CONFLICT`: generic.
- `VERSION_CONFLICT`: yêu cầu refresh/version.
- `OPERATION_IN_PROGRESS`: chờ job.
- `IDEMPOTENCY_KEY_REUSED`: điều chỉnh client request.

Nhưng mỗi code cần cân nhắc:
1. Caller có được phép biết trạng thái resource không?
2. Code có giúp client thực hiện một hành động khác không?
3. Có tạo enumeration oracle không?
4. Có ổn định qua migrations và các backends không?
5. Có field/version metadata nào có thể tiết lộ thông tin nhạy cảm?

### 22.1. Internal constraint tên gì không quyết định public code

`users_email_key`, `orders_reference_unique` hoặc `fk_invoice_customer` là tên database constraints. Không phát trực tiếp vào response. Domain service nên ánh xạ **constraint đã biết và phù hợp business** sang một code public tương ứng.

Nếu một constraint mới hoặc không biết xuất hiện, dùng fallback an toàn và alert; không tự biến mọi `IntegrityError` thành `VALIDATION_FAILED`.



## 23. Phân biệt client errors, server errors và lỗi do policy

Một request có thể bị từ chối bởi nhiều nguyên nhân không giống nhau. Việc **chọn public code đúng** cần dựa trên *ai chịu trách nhiệm thay đổi điều kiện để thành công*, không chỉ exception class.

| Tình huống | Ai có thể sửa? | Phản hồi thường phù hợp |
| --- | --- | --- |
| JSON malformed | Client sửa request | `400 INVALID_REQUEST` |
| Field ngoài schema | Client sửa request | `400/422 VALIDATION_FAILED` |
| Thiếu access token | Client xác thực | `401 AUTHENTICATION_REQUIRED` |
| Principal không có quyền | Policy/admin, không retry nguyên request | `403 PERMISSION_DENIED` hoặc `404` để ẩn existence |
| Version optimistic lock sai | Client refresh rồi gửi lại | `409 VERSION_CONFLICT` hoặc `412` với precondition |
| Quota/rate vượt mức | Client backoff | `429 RATE_LIMITED` |
| Query template sinh SQL sai | Server developer | `500 INTERNAL_ERROR` |
| Database credentials mất quyền ngoài dự kiến | Server operator | `500/503` theo failure semantics, không phải 403 của user |
| External provider tạm thời ngừng | Service/operator | `503 DEPENDENCY_UNAVAILABLE` tùy architecture |
| Client muốn truy cập resource không tồn tại | Client sửa resource reference | `404 RESOURCE_NOT_FOUND` |

### 23.1. `412 Precondition Failed` trong optimistic concurrency

Nếu API sử dụng HTTP conditional requests như `If-Match`/ETag, một precondition không còn thỏa có thể được biểu diễn bằng `412 Precondition Failed`. Nếu API không dùng HTTP preconditions và có business version field riêng, `409 Conflict` thường là một lựa chọn.

Không áp `409` cho mọi lỗi version mà không xét contract; tránh để SDK đoán ngữ nghĩa từ một message.

### 23.2. `405` và `415` là transport/protocol errors

- `405 Method Not Allowed` cho HTTP method không được hỗ trợ; cần tuân thủ semantics của header `Allow` khi phù hợp.
- `415 Unsupported Media Type` khi request media type không hỗ trợ.
- `413 Content Too Large`/Payload Too Large cho body vượt giới hạn theo HTTP version/thuật ngữ.
- `406 Not Acceptable` có thể phát sinh từ content negotiation.

Những lỗi này thường được framework/proxy tạo **trước controller**. Nếu muốn error envelope thống nhất, phải cấu hình cả transport middleware và edge/proxy behavior, đồng thời không phá header semantics.

### 23.3. Không biến lỗi network thành lời khẳng định business

Một provider timeout không chứng minh payment **thất bại** hoặc chắc chắn **chưa được xử lý**. Public code nên phản ánh **trạng thái biết được** như `OPERATION_STATUS_UNKNOWN` khi business cần reconciliation, thay vì báo `PAYMENT_DECLINED` sai sự thật. Khi retry, dùng idempotency và status reconciliation.

**Error code nhất quán còn là vấn đề tính chính xác của kết quả nghiệp vụ.**

## 24. Error oracle không chỉ nằm trong `code` hoặc `message`

Một attacker có thể quan sát:
- HTTP status.
- Public code.
- Response body length và field set.
- Headers như `Location`, `WWW-Authenticate`, `ETag`, cache-control.
- Redirect behavior.
- Response timing.
- Rate-limit behavior.
- Side effects như email hoặc webhook.
- Data/null values khác nhau.
- GraphQL partial `data`/`errors`.
- Connection termination hoặc retry pattern.

Nếu ứng dụng chỉ đồng nhất `message` nhưng vẫn khác status/headers/timing giữa “tài liệu tồn tại nhưng không có quyền” và “không tồn tại”, resource enumeration vẫn có thể xảy ra.

### 24.1. Một policy chống enumeration nên xét toàn bộ observable response

Với API tra resource không được phép tiết lộ existence, có thể quy định:
1. `404 RESOURCE_NOT_FOUND` cho cả missing/forbidden-hidden.
2. Response body structure giống nhau.
3. Không có field riêng như `ownerId`, `archivedAt` hoặc `isLocked`.
4. Cache-control nhất quán và an toàn với dữ liệu private.
5. Không khác biệt redirects dễ quan sát.
6. Timing không có chênh lệch lớn có thể bị khai thác theo threat model.
7. Rate limit đồng nhất theo policy.
8. Log nội bộ vẫn ghi lý do thật để vận hành.

**Không nên hứa thời gian phản hồi “constant-time” tuyệt đối cho toàn bộ HTTP request.** Query plans, network và caches làm điều này khó thực hiện; cần đo, giảm khác biệt có thể khai thác và áp rate limits.

### 24.2. Hiding existence không phải luôn là mục tiêu

Trong một API công khai tra catalog, khác biệt giữa item không tồn tại và item tồn tại nhưng không mua được có thể là requirement hợp lệ. Điểm quan trọng là quyết định dựa trên **business/privacy policy**, không để lỗi ngẫu nhiên phát lộ thông tin.

### 24.3. 500 giống nhau không đảm bảo SQL injection hết hiệu lực

Một injectable query có thể trả data hoặc khác timing mà không bao giờ ném exception. **Lỗi injection phải được sửa ở query construction**, còn consistent error response chỉ giảm một vài kênh suy luận.

## 25. Error response là một output sink: tránh XSS, header injection và log injection

Error strings thường được hiển thị ở:
- Browser toasts/dialogs.
- HTML server-rendered error pages.
- Mobile apps.
- Support dashboards.
- Audit/log viewers.
- CLI output.
- HTTP headers hoặc redirect URLs.

### 25.1. JSON serialization chưa chắc an toàn nếu nhúng vào HTML

Một API trả JSON đúng media type và nội dung text sẽ ít có nguy cơ HTML interpretation hơn một server render trực tiếp giá trị vào HTML. Nhưng nếu frontend dùng:

```javascript
// KHÔNG NÊN: raw error text thành HTML markup.
errorPanel.innerHTML = error.message;
```

thì error message do backend trả có thể trở thành một **HTML sink**. Kể cả message hiện tại do server viết, một thay đổi sau này có thể đưa raw input vào.

Nên:

```javascript
errorPanel.textContent =
  safeLocalizedMessageForCode(error.code);
```

`safeLocalizedMessageForCode` tra `code` thuộc catalog i18n do client kiểm soát; không nối raw error detail thành HTML.

### 25.2. HTTP response headers có grammar riêng

Không đưa raw exception hoặc user input vào `Location`, `Content-Disposition`, `WWW-Authenticate` hay custom error headers. Dùng HTTP framework APIs và validate header values. Một thông báo đã JSON-escaped hoặc HTML-escaped không phải **HTTP header-safe** representation.

### 25.3. XML error messages cũng cần XML writer

Nếu SOAP/XML API xuất fault:
- Chọn public fault code từ allowlist.
- Đưa safe message vào XML text node qua serializer.
- Không nối raw stack trace vào XML tags/attributes.
- Kiểm soát XML valid characters.
- Không biến Fault detail thành nơi công bố database diagnostics.

### 25.4. Error logging không được chứa raw payload không giới hạn

Một input dài có thể làm log tăng nhanh hoặc gây log forging nếu được concatenate. Thay vì `"Invalid JSON: " + requestBody`, ghi `payload_bytes`, request ID, parser category và field name đã allowlist.

## 26. Unit tests: public mapping phải từ chối exception giả mạo

Dùng `node:test` và `assert/strict` với helper ở mục 11:

```javascript
import test from "node:test";
import assert from "node:assert/strict";
import {
  PublicApiError,
  classifyForClient,
} from "./error-policy.mjs";

test("known domain failure has stable status", () => {
  const result = classifyForClient(
    new PublicApiError("RESOURCE_CONFLICT")
  );

  assert.equal(result.code, "RESOURCE_CONFLICT");
  assert.equal(result.status, 409);
  assert.equal(result.title, "Resource conflict");
});

test("unknown exception becomes INTERNAL_ERROR", () => {
  const result = classifyForClient(
    new Error("DB query references private relation")
  );

  assert.equal(result.code, "INTERNAL_ERROR");
  assert.equal(result.status, 500);
  assert.equal(
    result.title,
    "An unexpected error occurred"
  );
});

test("spoofed code property does not become public code", () => {
  const driverError = new Error("private DB detail");
  driverError.code = "PERMISSION_DENIED";

  const result = classifyForClient(driverError);

  assert.equal(result.code, "INTERNAL_ERROR");
  assert.equal(result.status, 500);
});

test("unknown codes cannot be constructed as public errors", () => {
  assert.throws(
    () => new PublicApiError("DB_INTERNAL_TABLE_NAME")
  );
});
```

Những tests này quan trọng vì một số driver exceptions có property `code`; nếu middleware chỉ đọc `err.code` rồi tin nó là public error code, **thông tin nội bộ có thể lẫn vào contract**.

### 26.1. Kiểm tra catalog invariants

```javascript
import { ERROR_POLICY } from "./error-policy.mjs";

const CODE_PATTERN = /^[A-Z][A-Z0-9_]{2,63}$/u;

test("all public error names are stable identifiers", () => {
  for (const [code, spec] of Object.entries(ERROR_POLICY)) {
    assert.equal(CODE_PATTERN.test(code), true);
    assert.equal(Number.isInteger(spec.status), true);
    assert.ok(spec.status >= 400 && spec.status <= 599);
    assert.equal(typeof spec.title, "string");
    assert.ok(spec.title.length > 0);
  }
});
```

**Lưu ý:** Đoạn kiểm thử này nằm tiếp trong cùng test module với các imports `test` và `assert` ở ví dụ trên; cả hai kiểm thử dùng **chính một registry `ERROR_POLICY`** đã khai báo tại mục 11.

### 26.2. Không test message bằng cách so sánh mọi ký tự cho mọi ngôn ngữ

Nếu cần kiểm tra localization, test message keys và fallback behavior. Phần **machine contract** quan trọng là `code`, status và response shape; message có thể được cải thiện mà không breaking API.

## 27. Integration tests: HTTP status, content type và response shape

Một unit test chỉ kiểm tra `classifyForClient` chưa chứng minh proxy/parser/auth middleware cũng trả error contract đúng. Cần thực hiện test qua HTTP server thực của ứng dụng.

Ví dụ pseudocode kiểm thử HTTP:

```javascript
// PSEUDOCODE: sử dụng HTTP test client của sản phẩm.
const response = await httpClient.post("/orders", {
  json: {
    quantity: "not-a-number",
  },
  auth: validTestUser,
});

assert.equal(response.status, 400);
assert.match(
  response.headers["content-type"],
  /^application\/problem\+json\b/
);

const problem = await response.json();
assert.equal(problem.code, "VALIDATION_FAILED");
assert.equal(problem.status, response.status);
assert.equal(typeof problem.request_id, "string");

assert.equal(problem.stack, undefined);
assert.equal(problem.sql, undefined);
assert.equal(problem.db_sqlstate, undefined);
```

**Pseudocode này không có `httpClient` implementation sẵn**; sử dụng `supertest`, `fetch` test server hoặc framework test client phù hợp. Không thực hiện trên production.

### 27.1. Kiểm tra mọi lớp lỗi

Một bộ HTTP integration tests nên bao gồm:
- JSON malformed.
- Body vượt giới hạn.
- Unsupported media type.
- Thiếu token.
- Token sai/hết hạn.
- Principal không được phép.
- Resource không tồn tại.
- Resource tồn tại nhưng bị ẩn do quyền.
- Business conflict.
- Rate limit.
- Dependency failure.
- Unknown exception.
- Exception sau response headers sent.
- Query/controller timeout.
- Validation field errors.

**Nếu chỉ test lỗi domain mà quên lỗi từ reverse proxy hoặc auth middleware, hệ thống vẫn trả nhiều kiểu error khác nhau.**

### 27.2. Test các header hợp đồng

- Content-Type.
- Cache-Control cho error responses có dữ liệu riêng.
- `WWW-Authenticate` khi HTTP auth scheme yêu cầu.
- `Retry-After` khi rate/availability policy có giá trị hợp lệ.
- Security headers theo baseline ứng dụng.
- Không có raw header injection từ user input.

Không yêu cầu một header xuất hiện trong mọi error type nếu HTTP semantics của nó không phù hợp.

## 28. Security tests: không lộ diagnostic trong response

Một nhóm tests nên tạo **lỗi mô phỏng có kiểm soát** ở repository/service để xác nhận public mapping. Không cần chạy payload khai thác trên production.

Ví dụ hàm kiểm tra generic:

```javascript
import assert from "node:assert/strict";

function assertNoInternalDiagnostic(body) {
  const encoded = JSON.stringify(body);

  for (const forbidden of [
    "postgres://",
    "jdbc:",
    "SELECT * FROM internal_",
    "private_table",
    "node_modules/",
    "Traceback (most recent call last)",
    "password=",
  ]) {
    assert.equal(
      encoded.includes(forbidden),
      false,
      "Internal diagnostic leaked"
    );
  }
}
```

Đây là **một số sentinel strings trong test**, không phải bảo đảm an toàn nhờ blacklist. Phòng vệ thực sự là server **không copy raw diagnostic** sang public body, và response được tạo từ **allowlisted fields**.

### 28.1. Test unknown error mapping theo từng boundary

Inject các lỗi giả định:
- DB syntax/internal driver exception.
- DB connection failure.
- ORM model error.
- File permission exception.
- External HTTP client exception.
- Template rendering exception.
- XML parsing exception.
- GraphQL resolver exception.

Kỳ vọng: **public contract ổn định và không tiết lộ internal details**, nhưng metrics/logging nội bộ vẫn phân loại được để vận hành.

### 28.2. Test lỗi permission từ database không tự thành HTTP 403

Một thử nghiệm cho service account thiếu quyền UPDATE có thể tạo DB insufficient-privilege error. Đó là **cấu hình hoặc code server sai**, thường cần public `INTERNAL_ERROR`/availability mapping, không thể tự kết luận người dùng cuối thiếu quyền nghiệp vụ.

### 28.3. Test enumeration theo response profile

Trong staging, với các input resource được kiểm soát:
- Một ID không tồn tại.
- Một ID thuộc tenant khác nhưng caller không có quyền biết.

Nếu chính sách yêu cầu ẩn existence:
- HTTP status bằng nhau.
- Code bằng nhau.
- Body/headers không chứa thông tin phân biệt.
- Không có owner/state leaks.
- Response time được đo và đánh giá chênh lệch đáng kể theo threat model.
- Không khác biệt về external side effects.

**Không kết luận “constant time” chỉ từ vài samples**, và không dùng một test timing đơn lẻ như bằng chứng tuyệt đối. Quan sát thống kê và giới hạn request rate mới giảm khả năng khai thác.

## 29. Test GraphQL: code trong `extensions` và partial data

Một GraphQL field có thể thất bại trong khi các fields khác vẫn trả data. Kiểm thử phải xem cả:
- `errors[].extensions.code` theo catalog.
- `errors[].message` không chứa raw internal exception.
- `data` có partial values đúng với nullability.
- Private field không được xuất khi authorization fail.
- `path`/`locations` không lộ thông tin ngoài policy.
- Request ID có thể truy vết nội bộ.
- HTTP transport status phù hợp GraphQL-over-HTTP implementation.

Ví dụ response mong đợi khi một field đã qua authorization trả not-found:

```json
{
  "data": {
    "report": null,
    "viewer": {
      "id": "me"
    }
  },
  "errors": [
    {
      "message": "Resource not found",
      "path": ["report"],
      "extensions": {
        "code": "RESOURCE_NOT_FOUND",
        "request_id": "req_7f3a2c"
      }
    }
  ]
}
```

**Ví dụ là contract minh họa**, không khẳng định mọi runtime GraphQL sẽ có chính xác cùng shape nếu schema/NonNull definitions khác. Client không nên chỉ dựa vào HTTP 200.

### 29.1. Test error masking của resolver

Một resolver cố tình throw exception chứa tên database table trong test fixture. GraphQL error formatter phải thay thành `INTERNAL_ERROR` và safe message. Không dùng `err.originalError.message` làm public GraphQL `message` mặc định trong production.

### 29.2. Error path không phải quyền truy cập data

`path` thường giúp client biết field nào thất bại; nhưng nếu field path hoặc dynamic key chứa ID riêng, cần đánh giá có lộ thêm thông tin không. Error masking chỉ là một phần của data access policy.

## 30. Error codes và API versioning

Public error code là **hợp đồng với client**, nên thay đổi tùy tiện có thể gây breaking changes.

### 30.1. Nguyên tắc thay đổi

- **Thêm mã mới:** review semantics, status, quyền tiết lộ, client fallback.
- **Đổi tên mã:** coi như breaking change trừ khi có alias/migration rõ.
- **Đổi HTTP status:** có thể làm hỏng retry/auth flows.
- **Đổi ý nghĩa của mã cũ:** nên tránh; một mã không được dùng cho hai loại hành động trái nhau.
- **Xóa mã:** deprecate và cung cấp migration path.
- **Thay message:** có thể không breaking nếu client không parse message.
- **Thêm safe fields:** kiểm tra compatibility/privacy và size limits.

### 30.2. Một catalog cần owner và tài liệu

Có thể ghi cho từng code:

```yaml
code: RESOURCE_CONFLICT
http_status: 409
summary: Resource cannot be changed in current state
exposure: public_after_authorization
client_action: refresh_or_resolve_conflict
retry_policy: conditional
owner: order-domain
```

Đây chỉ là **mẫu nội dung catalog trong bài học**, không phải chỉ thị tạo file metadata khác. Giá trị `owner` là team/domain owner giả định; `exposure` và `retry_policy` là policy terms do dự án định nghĩa.

### 30.3. Backward compatibility với client cũ

Client nên có fallback khi gặp **code không biết**:
- Ưu tiên HTTP status class hoặc generic error UX.
- Không assume unknown code là success.
- Không retry vô hạn.
- Không hiện raw code/stack như thông điệp người dùng.
- Có telemetry theo code nhưng giới hạn cardinality.

Server nên document các stable codes trong OpenAPI/SDK documentation hoặc error-catalog contract; có thể tạo tests snapshot **code/status/shape**, không snapshot raw localized message cho mọi ngôn ngữ.

## 31. Case study: API xuất hóa đơn và khả năng rò rỉ qua lỗi

Một hệ thống đa tenant có API:

```http
GET /api/invoices/{invoiceId}/export
Authorization: Bearer ...
Accept: application/pdf
```

Nó thực hiện:
1. Authenticate principal.
2. Validate invoice ID.
3. Load invoice với tenant scope.
4. Authorize action `invoice:export`.
5. Đọc dữ liệu hóa đơn.
6. Render PDF.
7. Trả file hoặc lỗi.

### 31.1. Thiết kế ban đầu có nhiều đường lỗi

```text
Unknown invoice ID       -> 404 "Invoice missing"
Other tenant invoice     -> 403 "Invoice belongs to tenant-X"
Invalid invoice state    -> 400 "SQL query failed: ..."
PDF service unavailable  -> 500 "renderer on host..."
PDF timeout              -> 200 {"error":"timeout"}
Invalid ID syntax        -> 500 stack trace
```

Rủi ro:
- Caller có thể phân biệt tài liệu tồn tại ở tenant khác.
- Tên tenant/DB/render service bị lộ.
- API client retry sai theo status.
- Metrics cho lỗi timeout bị đếm như success.
- Request IDs không đồng nhất nên khó truy vết.
- Lỗi query có thể thành error oracle trong bối cảnh SQL injection.
- Service render có thể xử lý dữ liệu không được cấp quyền trước khi kiểm tra ACL.

### 31.2. Thiết kế sau khi chuẩn hóa

| Tình huống | HTTP status | Public code | Internal category |
| --- | --- | --- | --- |
| ID không đúng format | 400 | `VALIDATION_FAILED` | `INVALID_INVOICE_ID` |
| Không có token | 401 | `AUTHENTICATION_REQUIRED` | `TOKEN_MISSING` |
| ID không tồn tại | 404 | `RESOURCE_NOT_FOUND` | `INVOICE_MISSING` |
| ID thuộc tenant khác và policy ẩn tồn tại | 404 | `RESOURCE_NOT_FOUND` | `INVOICE_HIDDEN` |
| Caller thiếu quyền export và được phép biết resource | 403 | `PERMISSION_DENIED` | `EXPORT_NOT_ALLOWED` |
| Invoice chưa đủ điều kiện export (caller có quyền biết) | 409 | `RESOURCE_CONFLICT` | `INVOICE_NOT_FINALIZED` |
| PDF renderer tạm unavailable | 503 | `DEPENDENCY_UNAVAILABLE` | `RENDERER_UNAVAILABLE` |
| SQL query template lỗi | 500 | `INTERNAL_ERROR` | `DB_QUERY_DEFECT` |
| Unexpected exception | 500 | `INTERNAL_ERROR` | `UNCLASSIFIED_EXCEPTION` |

**Phạm vi cụ thể:** đây là chính sách minh họa; nếu export là một asynchronous job, API có thể trả `202 Accepted` khi job được nhận, rồi công bố status riêng thay vì `503` trong mọi tình huống. Điều quan trọng là hợp đồng nhất quán theo kiến trúc thật.

### 31.3. Flow bảo mật

```mermaid
flowchart TD
    A["GET invoice export + token"] --> B["Body/path limits + basic parse"]
    B --> C["Authenticate principal"]
    C --> D["Validate invoice ID type"]
    D --> E["Scoped lookup + authorization"]
    E --> F{"Được phép export?"}
    F -->|"Không, ẩn existence"| G["404 RESOURCE_NOT_FOUND"]
    F -->|"Có"| H["PDF render bounded job"]
    H --> I{"Renderer success?"}
    I -->|"Có"| J["Authorized PDF response"]
    I -->|"Unavailable"| K["503 DEPENDENCY_UNAVAILABLE"]
    I -->|"Unknown defect"| L["500 INTERNAL_ERROR"]
    M["Safe error mapper + request ID"] --- G
    M --- K
    M --- L
    N["Restricted logs/metrics/traces"] --- M
```

### 31.4. Không sửa response mà bỏ qua business controls

Ngay cả khi cùng `404` cho các tài liệu trái tenant, một lỗi ở DB query vẫn có thể trả PDF của tenant khác nếu query không scope. Cần:
- SQL parameter binding.
- Tenant/resource authorization trước export.
- PDF render không xử lý document trái quyền.
- Output file response không chứa nhạy cảm của resource khác.
- Resource quotas/timeout.
- Error response masking.
- Tracing và logs có phân quyền.

**Error consistency giảm một số kênh thông tin; nó không thể thay data access controls.**

### 31.5. Kiểm thử case study

1. Không token → 401 + stable code.
2. Malformed ID → 400 hoặc policy đã định, không DB exception leak.
3. Missing và hidden invoice → cùng public code/status/shape theo chính sách.
4. Authorized invoice → PDF đúng content type, không rò document khác.
5. Export chưa sẵn sàng → 409 + code phù hợp, không lộ private state cho người trái quyền.
6. Renderer unavailable → 503 + retry semantics phù hợp.
7. Renderer unknown exception → 500 + generic public message.
8. DB error nội bộ → 500, không gửi raw SQL/SQLSTATE/table name.
9. Request ID trong response khớp event trace nội bộ.
10. Concurrent retries dùng idempotency nếu export tạo side effects.
11. Status/headers/body đồng nhất giữa controller, middleware và gateway.
12. Metrics phân loại đúng error code, không high-cardinality labels.

## 32. Anti-pattern thường gặp

| Anti-pattern | Vấn đề | Thay thế |
| --- | --- | --- |
| Trả raw `err.message` | Lộ SQL/stack/secrets | Safe public catalog |
| Dùng exception class làm public code | Gắn API với implementation | Explicit domain/public mapping |
| Mỗi controller có response shape riêng | Client phải đoán | Centralized error handler |
| `code` sinh từ input/SQLSTATE | Injection/oracle/high cardinality | Allowlisted constants |
| Trả HTTP 200 cho mọi REST errors | Monitoring/retry sai | HTTP semantics đúng |
| Trả 500 cho mọi invalid input | Client retry không cần thiết | 400/422 theo contract |
| Trả 403 cho DB permission error | Nhầm DB grant với user ACL | Server error/alert phù hợp |
| Trả `EMAIL_ALREADY_REGISTERED` ở flow ẩn account | Account enumeration | Policy-neutral response |
| Khác 403/404 theo resource existence khi cần ẩn | BOLA oracle | Same observable error policy |
| Message giống nhau nhưng timing/headers khác | Oracle vẫn tồn tại | Review full response profile |
| `Retry-After` tự bịa | Client retry sai | Hints đúng theo policy |
| Auto-retry POST không idempotency | Duplicate side effects | Idempotency and backoff |
| Dùng raw request ID header | Log forging/correlation spoofing | Generate/validate trusted ID |
| Echo raw invalid field value | Lộ PII/token | Safe field code |
| `field_errors` không giới hạn | Oversized response/leak | Field allowlist + cap |
| Error message thành HTML via `innerHTML` | XSS ở UI | i18n catalog + `textContent` |
| Log toàn bộ request body khi lỗi | Lộ secrets/PII | Structured redacted logs |
| Metric label bằng `err.message` | High cardinality | Fixed public/internal categories |
| GraphQL formatter copy `originalError` | Leak resolver internals | Safe masking |
| Gateway forward raw gRPC message | Leak topology/internals | Transport-specific mapping |
| Lỗi 500 được che nên không sửa SQL concat | Injection vẫn tồn tại | Prepared statements |
| Map mọi unique violation thành duplicate-email | Enumeration | Contextual privacy mapping |
| Đổi tên public code không versioning | Breaking SDK | Deprecation/migration tests |

## 33. Checklist code review: Error code nhất quán

1. Có error catalog public với owner, tên và semantics rõ?
2. Có quy ước mã ổn định, không chứa input hoặc nội bộ?
3. HTTP status và body code có mapping nhất quán?
4. Response dùng Problem Details hoặc một envelope cố định?
5. `application/problem+json`/`application/json` có đúng media type?
6. Unknown exceptions có fail-closed sang generic internal error?
7. Có chặn raw `err.message`, SQLSTATE, SQL text, stack trace trong public response?
8. Mỗi known exception được map **theo business context** hay mù quáng theo class?
9. Lỗi DB permissions có bị nhầm với quyền của end user?
10. 400/401/403/404/409/422/429/500/503 có dùng đúng semantics?
11. 405/413/415 và proxy/parser errors có cùng contract không?
12. `WWW-Authenticate`/`Retry-After`/`Allow` có được dùng đúng khi cần?
13. Validation field errors có giới hạn số lượng và field allowlist?
14. Error details có echo raw email/token/PII không?
15. Có phân biệt unknown resource và unauthorized-hidden theo privacy policy?
16. Cả body, status, headers, redirects, timing có tạo oracle không?
17. Login/reset flows có chống enumeration theo policy?
18. SQL queries có parameter binding để ngăn nguyên nhân injection?
19. Error formatter có che resolver/GraphQL internals?
20. Partial GraphQL data có thể lộ private fields trước authz không?
21. gRPC/queue/dependency errors có bị chuyển nguyên ra public không?
22. Business conflicts có ổn định và chỉ tiết lộ sau quyền kiểm tra?
23. Mã `retryable` có đi kèm idempotency/backoff/deadline policy?
24. `Retry-After` có grounded value hay tự bịa?
25. Correlation ID do trusted boundary sinh/validate?
26. Logs structured, redacted, có retention/access controls?
27. Có log injection/HTML log viewer risk không?
28. Metric label `error_code` có bounded cardinality?
29. Global middleware/exception handler có nằm đúng order và catch async errors?
30. Headers-sent/streaming failures có được xử lý phù hợp?
31. Client logic dựa vào `code` chứ không parse localized message?
32. Unknown client error codes có safe fallback?
33. Public codes có lifecycle/versioning và documentation?
34. Contract tests có bao gồm middleware/proxy/auth/parser errors?
35. Security tests có mô phỏng DB exceptions và kiểm tra không lộ diagnostic?
36. Có test khác tenant/nonexistent resource theo full response profile?
37. Tests có xác minh trace ID và internal log correlation?
38. Incident alerts có phân loại 5xx/dependency/permission failures?
39. Có đảm bảo masking không che mất server-side error reporting?
40. Nội dung riêng tư trong lỗi có được xét authorization trước khi công bố?

**Không kết luận “an toàn” chỉ vì mọi response đều có một trường `code`.** Cần kiểm tra **mã đó được chọn như thế nào, nó tiết lộ điều gì, có giữ đúng HTTP/transport semantics không và root cause injection đã được xử lý chưa**.

## 34. Câu hỏi tự đánh giá

1. Vì sao một public error code nên ổn định khi message được dịch?
2. HTTP status khác `error.code` ra sao?
3. Vì sao SQLSTATE không nên được chuyển trực tiếp thành public code?
4. Tại sao một driver error có property `code` không được tin như domain error?
5. `INTERNAL_ERROR` nên chứa những trường dữ liệu gì?
6. Một error registry giúp giới hạn metrics cardinality thế nào?
7. `application/problem+json` là media type dùng cho mục đích gì?
8. `type` và `instance` trong Problem Details khác nhau ra sao?
9. Vì sao field `status` trong problem body phải khớp HTTP response?
10. Khi nào 401 khác 403 về ngữ nghĩa?
11. Khi nào server có thể dùng 404 để ẩn resource existence?
12. Vì sao response code giống nhau chưa đủ ngăn user enumeration?
13. Quên mật khẩu có thể cần response 202 giống nhau ở những trường hợp nào?
14. Một `23505` database error có luôn nên biến thành “email đã tồn tại” không?
15. `42501` từ DB role thiếu quyền có tương đương end-user 403 không?
16. Một SQL syntax exception thường thuộc lỗi server hay client?
17. Vì sao che raw SQL error không thay prepared statements?
18. Error-based injection có thể học được điều gì từ response?
19. Node.js error middleware cần làm gì với exception chưa biết?
20. Trong Express 4 và 5, async error propagation có điểm nào cần kiểm tra?
21. RequestValidationError có thể chứa dữ liệu nhạy cảm nào?
22. FastAPI global handlers có tự bao phủ mọi lỗi proxy chưa?
23. GraphQL `errors[].extensions.code` là hợp đồng gì?
24. Vì sao GraphQL có thể trả partial `data` cùng `errors`?
25. Vì sao nested GraphQL resolver cần authorization riêng?
26. gRPC status có luôn ánh xạ một-một với HTTP status không?
27. Tại sao không retry mọi POST nhận 503 ngay lập tức?
28. `Retry-After` được phép gửi với giá trị như thế nào?
29. Request ID có được dùng làm credential truy xuất logs không?
30. Vì sao client `X-Request-ID` thô có thể tạo log forging?
31. Tại sao error text không được đưa trực tiếp vào `innerHTML`?
32. Vì sao metric label không nên là raw exception message?
33. Khi nào `409` khác `412` trong optimistic concurrency?
34. Có thể test security leak mà không chạy payload tấn công trên production không?
35. Làm sao test một error từ DB không bị map thành 403 của caller?
36. Nếu 404 cho unknown và unauthorized-hidden có timing khác nhau, rủi ro gì còn?
37. Khi đổi tên public code, cần xem xét backward compatibility ra sao?
38. Nếu một request thất bại sau khi đã thực hiện side effect, error code nên phản ánh điều gì?
39. Như thế nào là một **contract test** cho error handling thay vì chỉ unit test helper?
40. Những lớp phòng vệ nào phải còn sau khi error code đã được chuẩn hóa?

## 35. Tổng kết

**Error code nhất quán** là một hợp đồng công khai giúp client hành động đúng, giúp backend quan sát đúng và hạn chế **rò rỉ thông tin qua phản hồi lỗi**. Một hệ thống tốt tách:
- **HTTP/transport status** theo semantics của protocol.
- **Public machine code** ổn định từ allowlist.
- **Safe title/detail** dành cho con người và có thể bản địa hóa.
- **Request/trace ID** để tra cứu sự cố.
- **Internal diagnostic** trong logs/metrics/traces có quyền truy cập và redaction.

Không đưa raw database error, SQLSTATE, stack trace, filesystem path, query text, token hoặc user input vào response. Mapping phải **có chủ đích theo business context và privacy policy**, với fallback `INTERNAL_ERROR` cho ngoại lệ chưa phân loại. Đặc biệt, 401/403/404 và trạng thái account/resource phải được xử lý sao cho **không tạo enumeration oracle** ngoài phạm vi caller được phép biết; ngoài code/message còn cần review headers, timing và side effects.

Với REST, có thể dùng `application/problem+json` hoặc envelope ổn định. Với GraphQL, cần xử lý `errors` và `extensions.code` cùng partial data; với gRPC, mapping phải tuân transport semantics. Middleware, parsers, auth filters, gateways và background services phải cùng một **catalog hành vi**, nhưng không bắt buộc cùng HTTP status ở mọi transport. Retry cần dựa vào idempotency và resource policy, không phải chỉ 5xx.

Cuối cùng, **consistent error handling không sửa SQL/NoSQL/XPath/template injection**: cần prepared statements, typed filters, variable binding, output encoding, authorization, least privilege và resource limits ở các ranh giới tương ứng. Tương tự, một error response an toàn không thể thay log/trace nội bộ để phát hiện, điều tra và sửa root cause.

**Câu hỏi code review quan trọng:** “Khi một request thất bại, người gọi nhìn thấy **đúng loại lỗi được phép biết** với mã ổn định, hay có thể suy ra cấu trúc hệ thống, dữ liệu không được phép và trạng thái bí mật từ sự khác biệt của response — và lỗi gốc đã được xử lý ở đúng parser hoặc permission boundary chưa?”




