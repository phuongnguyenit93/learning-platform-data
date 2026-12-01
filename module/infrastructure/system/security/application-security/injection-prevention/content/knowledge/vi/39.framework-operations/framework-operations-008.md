# Error handling defaults — kiểm soát xử lý lỗi mặc định của framework để phòng chống injection

> **Chương:** Framework operations  
> **Bài học:** Error handling defaults  
> **Mô-đun:** SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION  
> **Phạm vi:** Xử lý lỗi an toàn tại framework, middleware, gateway, API, template, browser và tác vụ nền. Trọng tâm là không để dữ liệu chưa tin cậy, exception nội bộ hoặc thông tin thực thi biến thành nội dung có quyền hay thông tin rò rỉ khi xảy ra lỗi.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác biệt giữa **hành vi xử lý lỗi mặc định**, **cấu hình production**, **exception handler tùy chỉnh** và **đường lỗi ở proxy/downstream**.
2. Nhận diện các nguy cơ **debug traceback, exception message, request echo, SQL/NoSQL error, filesystem path, template source và secrets** bị lộ qua lỗi.
3. Thiết kế hợp đồng public error response gồm **HTTP status**, **mã lỗi ổn định**, **correlation ID** và thông báo trung tính.
4. Phân loại lỗi 400/401/403/404/409/413/422/429/500/502/503/504 theo contract, không giấu mọi lỗi thành 200/500.
5. Phân biệt **trả lỗi tới client** với **ghi nhận lỗi nội bộ**, bảo đảm log có cấu trúc, kiểm soát dữ liệu và không gây log injection.
6. Review luồng **throw → handler → serializer → reverse proxy → browser** kể cả lỗi xảy ra trước hoặc sau response headers.
7. Đọc và áp dụng ví dụ trong **Express, Fastify/NestJS, Django/DRF, Flask, FastAPI/Starlette, Spring Boot, ASP.NET Core và Go**.
8. Kiểm tra exception handlers không vô tình biến lỗi SQL, NoSQL, command, LDAP/XPath, template, XSS hoặc prompt/tool thành second-order injection.
9. Viết **integration tests cho cả development/production**, error negotiation, authentication/authorization, logging, middleware order và failure paths.
10. Vận hành cấu hình an toàn với checklist triển khai, giám sát và rollback khi thay phiên bản framework.

## 1. “Error handling defaults” là gì?

Mọi web framework phải quyết định sẽ làm gì khi một handler ném exception, parser gặp input không hợp lệ hoặc một dependency bị lỗi. **Defaults** có thể bao gồm:

- Trả status và body nào.
- Trả HTML page hay JSON/Problem Details.
- Có kèm exception message, traceback, file path hoặc stack không.
- Có log exception tự động không.
- Có ràng buộc Content-Type/Content-Length không.
- Có biến lỗi validate thành 400 hoặc 422 không.
- Middleware/filters nào được chạy khi lỗi xảy ra.
- Có behavior khác nhau theo `development`, `testing` hoặc `production` không.

**Không có một “default error behavior” chung cho tất cả framework, phiên bản, hosting mode và middleware stack.** Bài này trình bày mô hình kiểm soát và ví dụ; khi review sản phẩm thật phải kiểm **phiên bản đang chạy, cấu hình triển khai và đường trả lỗi thực tế**.

## 2. Tại sao error handling liên quan trực tiếp tới injection?

Một tính năng có thể dùng safe API trong luồng bình thường nhưng tạo injection khi xử lý lỗi:

```javascript
// KHÔNG AN TOÀN: error path biến untrusted value thành HTML.
app.get("/search", (req, res) => {
  const sort = req.query.sort;
  if (!["recent", "popular"].includes(sort)) {
    return res.status(400).type("html").send(
      "<p>Invalid sort: " + sort + "</p>"
    );
  }
  res.json({ items: [] });
});
```

Input đã bị **validator từ chối** nhưng vẫn đi vào HTML interpreter của trình duyệt. Những đường khác:

- SQL driver exception chứa query và bind values; API gửi nguyên `err.message`.
- Template compiler error in tên template/đoạn source do user cung cấp.
- Shell subprocess stderr được ghép thành error HTML/log/ticket.
- JSON parser error echo một phần body có token/PII.
- Service khác trả HTML error page rồi frontend đặt vào `innerHTML`.
- Bot xử lý lỗi đọc log có prompt injection và tự thực hiện tool action.

**Một validation exception không tự xóa độ tin cậy của dữ liệu.** Đường lỗi phải được review như một source→sink path độc lập.

## 3. Threat model: những gì attacker có thể ảnh hưởng

Nguồn chưa tin cậy có thể chui vào exception/error:

| Nguồn | Ví dụ | Khu vực rủi ro |
| --- | --- | --- |
| URL/query/path | `sort`, `search`, `next` | Echo, redirect, template |
| JSON/form fields | Username, filter, nested object | Validation error, logs |
| Headers/cookies | User-Agent, Referer, client request ID | Error headers, logs |
| File upload | Filename, MIME, file content | Path, parser, download |
| Webhook/external API | Text/error body từ dịch vụ khác | Retry, log viewer |
| Database | Record do user từng lưu, DB errors | Stored error echo |
| SQL/NoSQL filters | Query values/operator objects | Driver exceptions |
| LDAP/XPath/template | Filter/expression source | Parser errors, SSTI |
| OS process | Arguments/stdout/stderr | Command text, error page |
| AI/retrieved content | External prompt/tool output | Tool and incident workflows |

Attacker không cần kiểm soát toàn bộ exception để tạo vấn đề: **chỉ cần một phần của message, filename, field name hoặc stack context** được đưa đến sink không an toàn.

## 4. Từ input tới framework default handler

```mermaid
flowchart TD
    A[Untrusted request] --> B[Gateway / proxy]
    B --> C[Framework parser and middleware]
    C --> D[AuthN / AuthZ / validation]
    D --> E[Application and downstream]
    C --> F[Framework error path]
    D --> F
    E --> F
    F --> G{Public response serialization}
    G --> H[JSON / Problem Details]
    G --> I[HTML error page]
    G --> J[Proxy-generated error]
    F --> K[Internal logs / traces]
    H --> L[Browser or API consumer]
    I --> L
    J --> L
    K --> M[SIEM / dashboard / ticket]
    N[Safe schema + policy + response headers] --> G
    O[Redaction + ACL + retention] --> K
```

Một cuộc kiểm tra đầy đủ cần xác định **framework có nhận được exception không**, middleware nào được gọi, và liệu proxy có thay response bằng một error page khác hay không.

## 5. Chia lỗi thành hai hợp đồng độc lập

### Public error contract

Người gọi cần biết yêu cầu thất bại thế nào, có thể retry hay sửa input không. Response có thể gồm:

```json
{
  "code": "INVALID_SORT",
  "message": "Tham số sắp xếp không hợp lệ.",
  "requestId": "req-481"
}
```

Public response nên có:

- HTTP status phù hợp.
- Code ổn định do ứng dụng sở hữu.
- Thông báo trung tính, có thể localization.
- Trường field/rule **được chọn từ schema**, không echo raw value.
- Opaque request ID hỗ trợ support.
- Không có traceback, query, internal object state, secrets hay stack.

### Internal diagnostic contract

```json
{
  "event_type": "api.request_rejected",
  "error_code": "INVALID_SORT",
  "route_id": "GET /api/invoices",
  "request_id": "req-481",
  "service_id": "billing-api",
  "outcome": "rejected",
  "field_code": "sort"
}
```

Log nội bộ có thể thêm duration, safe operation ID, dependency/error class; nhưng **không mặc định ghi raw request body, Authorization header, SQL bind values hoặc exception.message**.

**Public minimality và internal observability phải cùng tồn tại**, không dùng một chuỗi `err.toString()` cho cả hai.

## 6. Phân loại status HTTP và ý nghĩa bảo mật

| Status | Một trường hợp thường gặp | Lưu ý |
| --- | --- | --- |
| 400 | JSON sai cú pháp hoặc request malformed | Không echo raw parser fragment |
| 401 | Chưa xác thực hoặc credential không hợp lệ | Không tiết lộ token/password |
| 403 | Đã xác thực nhưng không có quyền | Không leak resource ngoài quyền |
| 404 | Không tìm thấy, hoặc hide existence theo policy | Cẩn trọng khác biệt 403/404 |
| 405 | Method không được hỗ trợ | Tránh stack/debug page |
| 409 | Conflict/duplicate theo business contract | Không leak identity của tenant khác |
| 413 | HTTP body/file quá lớn | Reject trước khi buffer vô hạn |
| 415 | Content-Type không được hỗ trợ | Parser/decoder policy rõ |
| 422 | Body parse được nhưng không thỏa semantic schema | Không echo raw field value |
| 429 | Rate/quota limit | Giới hạn log amplification |
| 500 | Lỗi nội bộ không dự kiến | Public generic; log có schema |
| 502 | Gateway nhận upstream response lỗi | Tránh lộ raw upstream error |
| 503 | Service/dependency unavailable | Có retry policy phù hợp |
| 504 | Upstream timeout | Không đính raw URL/headers |

Các ví dụ không phải một chuẩn ánh xạ bắt buộc. **Chọn theo API contract, framework và gateway thực tế.** Đặc biệt, FastAPI validation lỗi thường trả 422 theo cấu hình phổ biến, framework khác có thể trả 400.

### Anti-pattern: “Mọi lỗi đều là 200”

```json
{"success":false,"error":"Database failed"}
```

với HTTP 200 phá semantics của clients, retry policy, monitoring và caching. Một số giao thức đóng gói lỗi trong 200 theo contract đặc biệt, nhưng không tự áp cách đó cho API REST.

## 7. Phân biệt expected errors và unexpected exceptions

**Expected/domain errors:**

- Validation error theo schema.
- Not found, permission denied.
- Duplicate business key.
- Rate limit, unsupported media type.
- Quota/replay limit.

**Unexpected/internal errors:**

- Bug null pointer hoặc invariant violation.
- DB connection failure, timeout.
- Template compilation lỗi nội bộ.
- Process/tool runner crash.
- Failed dependency hoặc data store corruption.

Thiết kế nên có typed errors với code/status công khai **được sở hữu bởi server**, không cho client tự gửi `status=500`, `code=ADMIN_APPROVED` hoặc `severity=critical`.

Lưu ý: **Không phải mọi lỗi DB unique constraint đều là 409**; chỉ map sang domain conflict nếu đã xác minh constraint/operation cụ thể, không leak trạng thái dữ liệu ngoài quyền.

## 8. Exception messages không phải public API data

`err.message` hoặc `str(exception)` có thể chứa:

- SQL query text và parameter values.
- Table/column names, stack paths, hostnames.
- Internal HTTP URL có credentials.
- Raw JSON/XML/LDAP/XPath snippets.
- File paths/permissions.
- Full command arguments, stdout/stderr.
- Template source expression và helper names.
- Validation input values chứa PII.
- Secrets hoặc request headers do thư viện gắn vào exception.

Vì vậy:

```javascript
// KHÔNG AN TOÀN:
res.status(500).json({ error: err.message, stack: err.stack });
```

Nên:

```javascript
// Khi lỗi nội bộ không được phân loại:
res.status(500).json({
  code: "INTERNAL_ERROR",
  requestId: context.requestId
});
```

**Không gửi nguyên error object** vì serializers ở các thư viện/framework khác nhau có thể cho ra fields không dự đoán được.

## 9. Development vs production: default debug và environment drift

Trong development, framework thường có lựa chọn hiển thị lỗi rất chi tiết để người lập trình debug. Production phải xem **debug pages, traceback endpoints, server headers và log verbosity** như một phần của threat model.

Những khác biệt cần kiểm:

- `DEBUG=true` hoặc tương đương.
- Developer exception page / traceback overlay.
- Verbose error serializer.
- SQL/ORM debug logging và bind parameters.
- Source maps/public stack frames.
- Web framework development server.
- Hot reload/HMR/debug endpoints.
- Cấu hình environment variables bị đặt sai.
- Proxy/gateway “friendly error page” thay phản hồi backend.
- Lỗi trước app middleware (TLS, body parser, load balancer).

**Không giả định env tên “production” tự bật mọi bảo vệ**. Kiểm thực tế bằng integration test trên deployment configuration đã build.

## 10. Cơ chế fallback khi một error handler lại throw

Lỗi trong chính error handler có thể xảy ra khi:

- Logger/serializer gặp object circular hoặc type bất ngờ.
- Database bị down nhưng handler cố query DB để dịch lỗi.
- Một template error page compile lỗi.
- Correlation context không tồn tại.
- I18n/message formatter lỗi.
- Audit logger unavailable.

**Public fallback response cần thật tối giản và không phụ thuộc cùng tài nguyên đã lỗi**. Tốt hơn dùng literal code/message và request ID đã tạo, không gọi template DB, external service hoặc reflection trên exception object trong fallback.

Nếu lỗi xảy ra sau khi response đã bắt đầu, **không thể an toàn giả lập một response JSON hoàn chỉnh mới**. Middleware phải nhận biết `headersSent`/connection state và để framework xử lý theo contract.

## 11. Ranh giới xử lý lỗi: parser, framework, route, worker, proxy

| Nơi phát sinh | Ví dụ | Ai xử lý? |
| --- | --- | --- |
| Reverse proxy | Body limit, upstream unavailable | Proxy/gateway policy |
| HTTP parser | Invalid headers, malformed request line | HTTP server, có thể trước app |
| Body parser | Invalid JSON, oversized payload | Middleware/framework |
| Auth middleware | Invalid token, missing permission | Auth exception/filter |
| Validation | Wrong type, field too long | Framework validator/route |
| Domain handler | Not found/conflict | Typed domain error mapping |
| SQL/NoSQL | Constraint/timeout/driver error | Service adapter → central handler |
| OS process | Timeout/exit code/stderr | Tool runner with typed result |
| HTML/template | Render exception | Template layer/error fallback |
| Async worker | Queue/job failure | Worker retry/DLQ + audit |
| Streaming response | Exception after headers/chunks | Stream close/error protocol |
| Browser UI | Fetch fails/invalid JSON | Client error boundary |
| AI tool | Tool denied/unavailable | Backend authorization + tool status |

**Chỉ thiết lập một app-level error handler không bảo đảm mọi nguồn lỗi đi qua nó.** Các request bị chặn ngay tại gateway hoặc lỗi container/proxy có thể không tới ứng dụng.

## 12. Content-Type và output context của error response

Một value có thể an toàn khi được serialize JSON nhưng nguy hiểm nếu cùng value được nối vào HTML:

```javascript
res.status(400).json({ code: "INVALID_REQUEST" });
```

Khác với:

```javascript
res.status(400).type("html").send(
  "<p>Invalid: " + req.query.value + "</p>"
);
```

Tập trung:

- Error response media type cố định theo API contract.
- Response headers không được nhận raw untrusted values.
- Error HTML pages dùng trusted templates + autoescaping.
- Client không dùng `innerHTML` để render API error `message`.
- Nếu cung cấp cả HTML và JSON, mỗi renderer bảo vệ đúng context.
- Không phụ thuộc vào `X-Content-Type-Options: nosniff` như sự thay thế cho contextual encoding.
- Với JSON/HTML được nhúng vào `<script>`, cần HTML-aware serialization.

**Encoding chỉ có ý nghĩa khi biết chính xác interpreter cuối cùng**.

## 13. HTTP Problem Details: schema và giới hạn của nó

Một số framework hỗ trợ cấu trúc lỗi theo **Problem Details for HTTP APIs** (RFC 9457), thường dùng `application/problem+json`:

```json
{
  "type": "about:blank",
  "title": "Bad Request",
  "status": 400,
  "detail": "Yêu cầu không hợp lệ.",
  "instance": "/errors/req-481"
}
```

Đây chỉ là **một kiểu hợp đồng**, không bắt buộc dùng Problem Details. `instance` nếu có nên do server kiểm soát và không đưa raw URL/query có token. `detail` là public text, không phải tempat cho `exception.message`.

Cần phân biệt:

- `type` định danh loại vấn đề có ý nghĩa theo policy.
- `title` là câu ngắn, không tiết lộ nội bộ.
- `status` phản ánh HTTP status thực.
- `detail` chỉ chứa thông tin an toàn.
- `instance`/`requestId` dùng để correlation, không phải authorization token.
- Extension fields có schema cố định; không embed raw request hoặc stack.

**Dùng chuẩn JSON đẹp không tự ngăn rò rỉ** nếu fields được điền từ raw exception.

## 14. Đảm bảo hệ thống không phản chiếu identity/tenant sai quyền

Error response đôi khi để lộ sự tồn tại của resource:

```text
GET /tenants/B/invoices/123
→ "Invoice 123 exists but belongs to tenant B"
```

Dù không có XSS, đây có thể là **information disclosure**. Review:

1. Principal/tenant lấy từ AuthN context.
2. Object-level AuthZ chạy trước khi tiết lộ metadata.
3. Lỗi 403/404 theo policy che existence và consistent.
4. Không trả raw SQL constraint message chứa email hoặc username đang tồn tại nếu không cần.
5. Không đưa resource name/owner/scope của tenant khác trong log hiển thị tenant.
6. Không để timing/status/body khác biệt làm lộ dữ liệu nhạy cảm vượt mức contract.

**Trả lỗi đúng là một phần của bảo vệ quyền, không chỉ format JSON**.

## 15. Correlation ID: đủ để điều tra nhưng không là bí mật hay quyền

Một response:

```json
{"code":"INTERNAL_ERROR","requestId":"req-481"}
```

cho phép người dùng cung cấp ID khi báo lỗi. Yêu cầu:

- ID do server/trusted gateway cấp hoặc kiểm tra format/provenance.
- Length/character set bounded.
- Không dùng ID như bearer token để đọc log/raw dữ liệu.
- Không log raw untrusted header `X-Request-ID` làm identity có quyền.
- Tránh một attacker điều khiển ID khiến các logs nhiều requests bị nhập nhằng.
- Correlation qua queue/worker bằng job/event ID đã xác thực.
- Logging có thể ghi ID, nhưng không sao chép raw request body.

Không nhất thiết tự tạo UUID ở mọi service nếu hệ thống có trusted tracing; **chọn một nguồn chuẩn và giữ trust boundary**.

## 16. Express: error handler mặc định và thứ tự middleware

Express nhận lỗi qua `next(err)` hoặc exceptions của route/middleware theo ngữ nghĩa phiên bản. **Express 5 tự chuyển rejected promises từ async handler tới error pipeline; Express 4 không có cùng bảo đảm cho async route Promise**, nên phải dùng `next(err)`/wrapper hoặc thư viện phù hợp.

Một số điểm quan trọng:

1. Error handler có chữ ký **bốn tham số** `(err, req, res, next)`.
2. Đăng ký sau body parser và các routes cần bảo vệ.
3. Error parser có thể xuất hiện **trước khi route được match**.
4. Với `res.headersSent`, không viết status/body mới; chuyển lỗi theo contract.
5. Các lỗi ở gateway hoặc HTTP server có thể xảy ra trước Express.
6. Handler mặc định và output chi tiết phụ thuộc phiên bản/mode; cần test production build, không dựa vào debug experience.
7. Không ghép `err.stack`/`err.message` hoặc raw `req.body` vào error response.

### Mẫu Express có phân loại và public response tối thiểu

```javascript
import express from "express";
import { randomUUID } from "node:crypto";

const app = express();

app.use((req, res, next) => {
  req.requestId = randomUUID();
  res.setHeader("X-Request-Id", req.requestId);
  next();
});

app.use(express.json({ limit: "16kb" }));

app.post("/api/notes", (_req, res) => {
  res.status(201).json({ code: "CREATED" });
});

app.use((err, req, res, next) => {
  if (res.headersSent) return next(err);

  const oversized = err?.type === "entity.too.large";
  const badJson = err?.type === "entity.parse.failed";

  const status = oversized ? 413 : badJson ? 400 : 500;
  const code = oversized ? "BODY_TOO_LARGE"
    : badJson ? "INVALID_JSON" : "INTERNAL_ERROR";

  // Chỉ log metadata do code kiểm soát.
  console.warn(JSON.stringify({
    event_type: "api.request_failed",
    error_code: code,
    status,
    request_id: req.requestId,
    route_id: req.route?.path ?? "unmatched"
  }));

  res.status(status).json({
    code,
    requestId: req.requestId
  });
});
```

**Giới hạn ví dụ:** Đây không phải ứng dụng production hoàn chỉnh; cần AuthN/AuthZ, schema validation, rate limits, structured logger, xử lý 404 riêng, tests và async route error plumbing đúng phiên bản. Logger `console.warn` chỉ để minh họa event schema, không mặc nhiên phù hợp mọi logging pipeline.

### Không log raw parser error

Một error body parser có thể có `body`/`message` chứa input. Không gửi nguyên object `err` sang logger hoặc client theo thói quen.

## 17. Express: lỗi 404 không đồng nghĩa exception 500

Một route không khớp thường là **not found**, không nhất thiết đi qua error handler giống exception.

```javascript
// Đặt sau routes và trước error handler.
app.use((req, res) => {
  res.status(404).json({
    code: "NOT_FOUND",
    requestId: req.requestId
  });
});
```

**Chú ý:** Nếu chép ví dụ này vào app mục 16, phải đặt nó **trước** middleware error handler và **sau** tất cả routes. Không thêm `next()` sau khi đã gửi response.

Một default HTML 404 page hoặc error message có thể phản chiếu URL path. Với API, quyết định JSON schema nhất quán giúp tránh việc client bất ngờ nhận HTML.

Nhưng `404` được phát từ **business AuthZ** có thể cố tình che existence của object; không thay hết bằng `403` trong global handler khi policy yêu cầu không lộ tài nguyên.

## 18. Express async routes: sai lầm về Promise rejection

Ví dụ không ổn nếu deployment vẫn dùng Express 4 mà không có error forwarding:

```javascript
app.get("/api/items", async (_req, res) => {
  const items = await repository.list(); // Có thể reject.
  res.json({ items });
});
```

Ở Express 5, rejected promise được chuyển vào error pipeline; ở Express 4, ứng dụng cần chủ động forwarding/wrapper. Một wrapper minh họa:

```javascript
const asyncHandler = fn => (req, res, next) => {
  Promise.resolve(fn(req, res, next)).catch(next);
};

app.get("/api/items", asyncHandler(async (_req, res) => {
  const items = await repository.list();
  res.json({ items });
}));
```

**Không được bọc mọi Promise rồi tiếp tục ghi response sau `next(err)`**; code phải dừng nhánh sau khi lỗi. Với Express 5 có thể không cần wrapper này, nên xác minh version và middleware stack trước khi áp.

Test lỗi async quan trọng hơn “nhìn thấy try/catch ở route” vì code có thể có callback, timers, worker jobs không thuộc Promise chain đang được framework theo dõi.

## 19. Fastify: error handler, validation và reply serialization

Fastify cung cấp `setErrorHandler`, route schema validation và reply lifecycle theo cấu hình/version. Không nên mặc định client luôn thấy cùng một JSON error object khi thêm plugins.

Mẫu đơn giản:

```javascript
import Fastify from "fastify";

const app = Fastify({ logger: true });

app.setErrorHandler((error, request, reply) => {
  const validationFailure = Array.isArray(error.validation);
  const knownErrors = new Map([
    [400, "INVALID_REQUEST"],
    [401, "UNAUTHENTICATED"],
    [403, "FORBIDDEN"],
    [404, "NOT_FOUND"],
    [405, "METHOD_NOT_ALLOWED"],
    [409, "CONFLICT"],
    [413, "BODY_TOO_LARGE"],
    [415, "UNSUPPORTED_MEDIA_TYPE"],
    [422, "INVALID_INPUT"],
    [429, "RATE_LIMITED"]
  ]);
  const candidate = error.statusCode;
  const status = validationFailure ? 400
    : knownErrors.has(candidate) ? candidate : 500;
  const code = validationFailure
    ? "INVALID_REQUEST" : knownErrors.get(status) ?? "INTERNAL_ERROR";

  request.log.warn({
    event_type: "api.error_response",
    error_code: code,
    status,
    request_id: request.id
  }, "Request failed");

  reply.code(status).type("application/json").send({
    code,
    requestId: request.id
  });
});

app.setNotFoundHandler((request, reply) => {
  reply.code(404).send({
    code: "NOT_FOUND",
    requestId: request.id
  });
});
```

Mẫu này chỉ chấp nhận một danh sách status HTTP **được phân loại** và fallback 500 cho unknown errors. Trong production vẫn phải map **theo error types/code đáng tin**, không tin `statusCode` từ object do client trực tiếp cung cấp; bổ sung domain codes, request identity và behavior của plugins cho AuthN/AuthZ/body parser.

Fastify có thể dùng serializers và plugins để log request/errors. Review những trường nào được log tự động (headers/body/error cause) và redaction settings. Nếu dùng `request.id` từ header tự khai theo config, phải xác minh provenance.

## 20. NestJS: exception filters và validation messages

NestJS có cơ chế `HttpException` và exception filters. Các lỗi không được xử lý có thể được map sang response nội bộ, còn các exception loại HTTP có thể có body theo dữ liệu developer đưa vào.

Một filter minh họa cho lỗi bất ngờ:

```typescript
import {
  ArgumentsHost,
  Catch,
  ExceptionFilter,
  HttpException,
  HttpStatus,
} from "@nestjs/common";
import { Request, Response } from "express";

@Catch()
export class SafeExceptionFilter implements ExceptionFilter {
  catch(exception: unknown, host: ArgumentsHost) {
    const ctx = host.switchToHttp();
    const request = ctx.getRequest<Request>();
    const response = ctx.getResponse<Response>();

    // Chỉ lấy status từ exception type framework đã biết.
    const isHttp = exception instanceof HttpException;
    const status = isHttp
      ? exception.getStatus()
      : HttpStatus.INTERNAL_SERVER_ERROR;

    const codes: Record<number, string> = {
      400: "INVALID_REQUEST",
      401: "UNAUTHENTICATED",
      403: "FORBIDDEN",
      404: "NOT_FOUND",
      409: "CONFLICT",
      413: "BODY_TOO_LARGE",
      422: "INVALID_INPUT",
      429: "RATE_LIMITED",
    };

    const code = codes[status] ?? "INTERNAL_ERROR";

    // Không trả exception.getResponse() hoặc exception.message
    // nếu chưa có public error schema đã được review.
    const requestId = (
      request as Request & { requestId?: string }
    ).requestId;

    response.status(status).json({ code, requestId: requestId ?? null });
  }
}
```

**Điều kiện triển khai:** `requestId` trong mẫu phải được **middleware/trace provider đáng tin** tạo và gắn vào request; nó không lấy trực tiếp từ raw client header. Ví dụ nhấn mạnh không copy raw `exception.getResponse()`; nó chưa có logging, AuthN/AuthZ và cần xử lý `headersSent`/streaming theo adapter thực tế.

### ValidationPipe và metadata lỗi

`ValidationPipe`/DTO decorators có thể sinh thông báo với field name/constraint hoặc data do developer cung cấp. Review:

- Có đưa `value`/`input` raw vào response không?
- Custom validator có tự nhúng input vào message không?
- Có expose nested schema/internal class name không?
- Transform options/whitelisting có đúng policy không?
- HTTP adapter là Express hay Fastify? Filter tương thích adapter nào?

**Không gán toàn bộ lỗi framework mặc định là “an toàn” chỉ vì response có mã 400.**

## 21. Next.js và SSR: lỗi route/API khác UI error boundary

Với một ứng dụng dùng Next.js:

- Server route handler có thể trả JSON typed errors.
- React error boundary hiển thị fallback UI khi render fail.
- Server rendering, route transitions và client hydration có các đường lỗi khác nhau.
- Development tooling có thể hiển thị stack/overlay khác production.
- Edge/runtime adapter/proxy có thể tạo error responses trước handler.

Một route handler minh họa:

```typescript
import { NextResponse } from "next/server";

export async function GET() {
  try {
    return NextResponse.json({ items: [] });
  } catch (_error) {
    return NextResponse.json(
      { code: "INTERNAL_ERROR" },
      { status: 500 }
    );
  }
}
```

**Ví dụ chủ ý chỉ minh họa response contract**, không có tác vụ throw thực, logging hoặc request ID. Khi production:

1. Kiểm tra error pages và `error.tsx`/boundary thực sự render gì.
2. Không đưa raw API error HTML sang `dangerouslySetInnerHTML`.
3. Không embed `error.message` vào SSR HTML initial state.
4. Không leak stack/source maps/server environment variables.
5. Xử lý errors ở data-fetching, server actions, streaming và client components theo mode/runtime tương ứng.
6. Test error page bằng production build, không suy từ dev overlay.

## 22. Django: `DEBUG` và error templates

Trong Django, `DEBUG` ảnh hưởng cách trình bày exceptions. **Production phải cấu hình `DEBUG=False`** và không expose technical traceback pages. Các cài đặt như `ALLOWED_HOSTS`, logging và error templates cần được review theo deployment thực.

Những điều cần kiểm:

- Custom `handler400`/`handler403`/`handler404`/`handler500` nếu dự án có.
- Nếu fallback HTML error template, có autoescape và không tự đưa raw URL/exception object?
- Error view có truy cập DB/cache đang lỗi không?
- Validation errors trong forms có echo raw values nhạy cảm?
- Exception logging có gửi request headers/body hoặc settings nhạy cảm qua email/reporters không?
- Security middleware/custom filters hoạt động ở error response không?
- `DEBUG_PROPAGATE_EXCEPTIONS`/test settings hoặc ASGI/WSGI server có làm thay output kỳ vọng không?

Một error view tối giản:

```python
# views.py
from django.http import JsonResponse

def api_server_error(request):
    request_id = getattr(request, "request_id", None)
    return JsonResponse(
        {"code": "INTERNAL_ERROR", "requestId": request_id},
        status=500,
    )
```

Đây là hàm để dùng làm handler/route theo URL configuration, không tự động thay mọi lỗi. Nếu gắn thành Django `handler500`, signature và middleware/context phải được kiểm theo framework version. `request_id` phải do middleware đáng tin tạo.

**Không assume custom 500 handler sẽ chạy với `DEBUG=True` trong môi trường development/test**.

## 23. Django REST Framework: exception handler và serialized field errors

Django REST Framework (DRF) có `APIException`, validation exceptions và handler framework. Custom error serializer nên phân loại expected errors, không gửi raw validation values hoặc internal exception details.

```python
# api_errors.py
from rest_framework.views import exception_handler as default_handler

PUBLIC_CODES = {
    400: "INVALID_REQUEST",
    401: "UNAUTHENTICATED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    415: "UNSUPPORTED_MEDIA_TYPE",
    429: "RATE_LIMITED",
}

def safe_exception_handler(exc, context):
    response = default_handler(exc, context)
    if response is None:
        # Để framework/server xử lý unexpected exception
        # theo policy 500 đã cấu hình và kiểm thử.
        return None

    response.data = {
        "code": PUBLIC_CODES.get(
            response.status_code, "REQUEST_ERROR"
        )
    }
    return response
```

### Cần review riêng

- DRF authentication errors có thể là 401 hoặc 403 tùy authentication scheme/challenge.
- Field-level validation errors có thể cần báo trường nào sai; chỉ ghi field names/rule codes từ **server-defined schema**, không raw offending values.
- Custom exception handler không tự chặn lỗi do middleware/gateway phát trước DRF view.
- `None` từ handler có nghĩa exception chưa xử lý theo DRF contract; production settings/server có thể log/hiển thị khác khi development.
- Không dùng response.data của exception không tin cậy như public body nếu không phân loại.

**Mục tiêu không phải xóa mọi field-validation detail**, mà là giữ hợp đồng public an toàn, có tính giải thích và không leak user-specific sensitive content.

## 24. Flask/Werkzeug: HTTPException khác unexpected error

Flask hỗ trợ `@app.errorhandler` cho status/exception types. Một pitfall là bắt mọi `Exception` rồi trả 500, vô tình biến 404, 405, 413 thành 500.

Ví dụ phân biệt:

```python
from flask import Flask, jsonify
from werkzeug.exceptions import HTTPException

app = Flask(__name__)

@app.errorhandler(Exception)
def safe_errors(exc):
    if isinstance(exc, HTTPException):
        status = exc.code or 500
        codes = {
            400: "BAD_REQUEST",
            401: "UNAUTHENTICATED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            405: "METHOD_NOT_ALLOWED",
            413: "BODY_TOO_LARGE",
            415: "UNSUPPORTED_MEDIA_TYPE",
            429: "RATE_LIMITED",
        }
        code = codes.get(status, "REQUEST_ERROR")
        # Bảo toàn các HTTP-specific headers như Allow,
        # WWW-Authenticate, Retry-After khi cần.
        response = exc.get_response()
        public = jsonify({"code": code})
        response.set_data(public.get_data())
        response.content_type = public.content_type
        return response

    # Không expose str(exc) hoặc traceback.
    return jsonify({"code": "INTERNAL_ERROR"}), 500
```

**Lưu ý:** Trong production, cần log nội bộ có kiểm soát, request ID, authentication context và test các headers của `HTTPException` (như `Allow`, `WWW-Authenticate`, `Retry-After`) theo contract. Mẫu dùng `exc.get_response()` nhằm giữ metadata/header framework cấp trước khi thay body công khai; nó vẫn chưa phải kiến trúc error đầy đủ.

Đặc biệt không chạy Werkzeug interactive debugger hoặc development server công khai. Kiểm tra `DEBUG`, `TESTING` và `PROPAGATE_EXCEPTIONS` theo môi trường.

## 25. FastAPI: validation error, HTTPException và exception handler

FastAPI/Starlette có các exception handlers mặc định và phân biệt request validation với HTTPException/500. Tùy framework và model configuration, validation error details có thể có thông tin từ input. **Không gửi `exc.errors()` nguyên xi** khi policy cấm echo raw field values.

Một mẫu cho validation failures:

```python
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

app = FastAPI()

@app.exception_handler(RequestValidationError)
async def invalid_request(
    request: Request, exc: RequestValidationError
):
    # Không gửi exc.errors() hay exc.body vì có thể chứa
    # nội dung user input, PII, identifiers và parser details.
    return JSONResponse(
        status_code=422,
        content={"code": "INVALID_REQUEST"},
    )
```

Ví dụ đối với lỗi không mong đợi:

```python
from fastapi.responses import JSONResponse

@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"code": "INTERNAL_ERROR"},
    )
```

**Điều kiện:** Runtime/server có thể log exception riêng, nhất là debug mode/ASGI server; cần kiểm tra telemetry, không chỉ handler body. `RequestValidationError` được giữ ở 422 theo contract mẫu, nhưng hệ thống có thể chọn 400 nếu thiết kế yêu cầu và có tests. Không làm mất các mã 401/403/404/429 của `HTTPException`.

### Lỗi do request path hoặc dependencies

FastAPI dependencies có thể ném `HTTPException` trước endpoint function. Review dependency chain, global exception handlers, mounted apps và CORS/error middleware behavior. **Không chỉ test endpoint body**, vì một phần errors xuất hiện ở routing/body parsing/dependency resolution.

## 26. Starlette/ASGI: middleware order và rethrow behavior

Trong các stack ASGI, có khác biệt giữa:

- Lỗi đã được phân loại thành HTTP exception.
- Lỗi không mong đợi dẫn tới server error pipeline.
- Middleware chạy trước handler.
- Streaming response đã gửi headers/body.
- Exceptions từ background tasks sau response.

Một custom error middleware đặt sai thứ tự có thể:

- Không bắt được lỗi xảy ra bên ngoài nó.
- Trả response nhưng middleware CORS/security headers không chạy.
- Log lỗi hai lần.
- Bỏ qua cancellation/timeouts.
- Làm mất headers hoặc trả JSON sai content type.

**Không tự nuốt `CancelledError`/cancellation signals rồi coi là 500 bình thường** trong các async systems. Hãy để framework/runtime xử lý cancellation theo contract, giải phóng tài nguyên và tránh retry không kiểm soát.

Cần kiểm với `TestClient` và **môi trường ASGI server gần production**; test client có thể mặc định re-raise server exceptions, nên không nhìn thấy 500 response trừ khi cấu hình phù hợp.

## 27. Python logging: traceback không phải thứ để log mặc định cho mọi 4xx

```python
import logging

logger = logging.getLogger("app")

def log_validation_failure(request_id: str, field_code: str):
    allowed = {"sort", "page", "limit"}
    field = field_code if field_code in allowed else "unknown"
    logger.warning(
        "Request validation rejected",
        extra={
            "event_type": "api.validation_failed",
            "error_code": "INVALID_INPUT",
            "field_code": field,
            "request_id": request_id,
        },
    )
```

**Cấu hình formatter/handler thực quyết định fields nào được xuất**; `logging` standard library không tự serialize `extra` sang JSON. Nếu cần log JSON, dùng formatter/structured logging chuẩn với allowlist.

Tránh:

```python
logger.exception("Validation failed for %s", request.body)
```

`logger.exception` thường kèm traceback và dữ liệu `request.body` có thể chứa PII/secrets. Với expected 4xx, reason code và request ID thường đủ, cùng rate/sampling cho flood.

**Không ghi mọi 4xx như một internal 500**: vừa tăng chi phí vừa gây alert fatigue.

## 28. Python error responses và Unicode/content negotiation

Một handler trả JSON nhưng có thể vô tình:

- Chuyển object lỗi thành `str(exc)` chứa dữ liệu nhạy cảm.
- Chạy HTML template cho browser `Accept: text/html`.
- Trả ASCII-escaped JSON mà frontend lại giải mã rồi chèn vào raw DOM.
- Trả fallback HTML 500 khi JSON serialization fail.
- Đặt Content-Type sai hoặc cache headers không đúng.
- Bỏ correlation ID khi path khác xử lý lỗi.

Kiểm thử với:

```text
Accept: application/json
Accept: text/html
Accept: */*
Content-Type: application/json
Malformed JSON, invalid UTF-8, unsupported content type
```

**Không mặc định mọi biến thể Accept phải nhận JSON** nếu app công khai cả HTML/UI và JSON API. Nhưng phải có **hợp đồng nhất quán theo route/media type**; nội dung lỗi HTML vẫn phải autoescape dữ liệu.

## 29. Java/Spring Boot: Error MVC, BasicErrorController và môi trường

Spring Boot có hệ sinh thái xử lý lỗi như servlet error dispatch, `/error`, `ErrorAttributes` và handler/controller advice. **Các field được trả, status, HTML/JSON view và stack/message exposure thay đổi theo phiên bản, cấu hình và request content negotiation.**

Những việc cần review:

- `server.error.include-message` / `include-stacktrace` / `include-exception` và cấu hình tương ứng theo phiên bản.
- Development error HTML page/Whitelabel Error Page hoặc custom `error.html`.
- `@ControllerAdvice` và `@RestControllerAdvice` có chặn đúng loại exception không?
- `ResponseStatusException`/`@ResponseStatus` có tạo body/description ngoài contract không?
- Security filter chain/AuthZ errors có đi qua `@ExceptionHandler` hay `AuthenticationEntryPoint`/`AccessDeniedHandler` riêng?
- Spring MVC và WebFlux có các exception paths khác nhau.
- Logs/Actuator/tracing có ghi nội dung nhạy cảm không?
- Reverse proxy có override 5xx response không?

**Không sửa lỗi bằng cách chỉ tắt Whitelabel page**. Cần xác minh body công khai, headers, status, stack trace và logs ở production.

## 30. Spring MVC: `@RestControllerAdvice` với public response ổn định

Ví dụ cho unexpected errors:

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

import java.util.Map;

@RestControllerAdvice
public final class ApiErrors {
    @ExceptionHandler(IllegalStateException.class)
    public ResponseEntity<Map<String, String>> onInternalError(
        IllegalStateException ex
    ) {
        // Không đưa ex.getMessage() hoặc stack vào public API.
        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(Map.of("code", "INTERNAL_ERROR"));
    }
}
```

**Ví dụ này chỉ bắt một loại exception**, không phải handler đầy đủ. Trong production:

- Dùng typed domain exceptions thay vì coi mọi `IllegalStateException` là internal.
- Có handlers riêng cho `MethodArgumentNotValidException`, invalid JSON, method errors, constraint/missing resource.
- Giữ status/headers của expected HTTP errors.
- Cấu hình theo Spring/Spring Boot version thật.
- Không trả `BindingResult` nguyên xi nếu có rejected values/PII.
- Server-side structured logging và request ID theo trusted context.

Nên xem xét Problem Details/`ProblemDetail` nếu project đã dùng, nhưng **không đưa raw exception message vào `detail`**.

## 31. Spring Security: 401/403 có thể nằm ngoài controller advice

Một giả định nguy hiểm là `@RestControllerAdvice` bắt **mọi** lỗi authentication/authorization. Với nhiều cấu hình Spring Security, lỗi ở filter chain được xử lý qua `AuthenticationEntryPoint`, `AccessDeniedHandler` và các filter riêng.

Review:

- HTTP status 401/403 đúng scheme và domain contract.
- `WWW-Authenticate` không bị xóa khi giao thức yêu cầu.
- Không trả raw credential, token, session data hoặc debug stack.
- Không leak resource existence/owner ngoài object-level AuthZ.
- CORS/security headers và cache policy nhất quán với public API.
- Error logs không in toàn header `Authorization`.
- Tích hợp đúng MVC/WebFlux và security filter chain thật, không chỉ controller unit tests.

**Integration test phải đi qua authentication/security middleware**, vì controller-only tests có thể bỏ qua đường lỗi thực tế.

## 32. Spring validation: đừng serialize toàn bộ BindingResult

Các object validation có thể chứa field path, rejected values, conversion exception, class names và messages do developer tạo. Vì thế:

```java
// KHÔNG NÊN nếu public body nhận raw BindingResult:
return ResponseEntity.badRequest().body(bindingResult);
```

Một response an toàn chỉ mang fields do schema/server kiểm soát:

```java
return ResponseEntity.badRequest().body(
    Map.of("code", "INVALID_REQUEST", "field", "email")
);
```

`email` ở đây là field schema constant. Với dynamic JSON keys, đừng copy arbitrary field names hoặc rejected values vào response mà thiếu data classification.

Tương tự, lỗi ORM/database cần map **known constraint names** sang business codes mà không lộ underlying query/PII hay sự tồn tại của dữ liệu ngoài quyền.

## 33. ASP.NET Core: DeveloperExceptionPage và ExceptionHandler

ASP.NET Core thường tách development error page và production exception handler theo hosting environment. Một mã minh họa:

```csharp
var builder = WebApplication.CreateBuilder(args);
var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseDeveloperExceptionPage();
}
else
{
    app.UseExceptionHandler(errorApp =>
    {
        errorApp.Run(async context =>
        {
            context.Response.StatusCode = 500;
            context.Response.ContentType = "application/json";
            await context.Response.WriteAsJsonAsync(
                new { code = "INTERNAL_ERROR" }
            );
        });
    });
}

app.MapGet("/health", () => Results.Ok(new { ok = true }));
app.Run();
```

Đây là **blueprint**, không phải middleware stack production hoàn chỉnh. Khi áp dụng:

1. Không expose Developer Exception Page trên public environment.
2. Kiểm `UseExceptionHandler`, `IExceptionHandler`, `UseStatusCodePages` theo **phiên bản** vì chúng có phạm vi và behavior khác nhau.
3. Không gửi `exception.ToString()`/stack hoặc raw request trong response.
4. Không cố ghi JSON sau khi response đã bắt đầu.
5. Đảm bảo authentication, authorization, CORS và security headers theo middleware order thật.
6. Ghi structured error metadata nội bộ với request ID đáng tin.
7. Test `Accept` và Problem Details nếu ứng dụng hỗ trợ.
8. Không dùng `X-Debug: true` hay query flag từ client để bật developer errors.

## 34. ASP.NET Core: Problem Details và validation

Một Problem Details body minh họa:

```json
{
  "type": "https://example.test/problems/invalid-request",
  "title": "Invalid request",
  "status": 400,
  "detail": "Một hoặc nhiều trường không hợp lệ."
}
```

Framework có thể hỗ trợ `AddProblemDetails`/`IProblemDetailsService` tùy phiên bản. Hãy xác minh cấu hình thật.

Public `ProblemDetails`:

- `Type` và `Title` nên được tạo từ registry do code sở hữu.
- `Detail` không được gán `exception.Message` bừa bãi.
- `Instance` không phải full request URL có query secrets.
- `Extensions` dùng schema được review, không chứa raw body hoặc stack.
- Các validation fields là tên từ schema, không là arbitrary user keys.
- Quyền truy cập vẫn được kiểm trước khi tiết lộ thông tin tài nguyên.

**Problem Details chỉ là một chuẩn cấu trúc response, không phải bộ lọc bảo mật.**

## 35. Go net/http: typed errors và response writer

Go `net/http` không có một exception filter mặc định kiểu các web frameworks. Một handler nên phân loại errors trước khi viết response.

```go
package api

import (
    "errors"
    "net/http"
)

var ErrNotFound = errors.New("resource not found")
var ErrNotAllowed = errors.New("access denied")

type AppHandler func(http.ResponseWriter, *http.Request) error

func WithErrors(next AppHandler) http.HandlerFunc {
    return func(w http.ResponseWriter, r *http.Request) {
        err := next(w, r)
        if err == nil {
            return
        }
        switch {
        case errors.Is(err, ErrNotFound):
            http.Error(w, "NOT_FOUND", http.StatusNotFound)
        case errors.Is(err, ErrNotAllowed):
            http.Error(w, "FORBIDDEN", http.StatusForbidden)
        default:
            http.Error(w, "INTERNAL_ERROR",
                http.StatusInternalServerError)
        }
    }
}
```

**Hợp đồng bắt buộc của wrapper:** `next` không được ghi headers/body trước khi trả lỗi. Nếu response đã commit, `http.Error` không thể sửa status; cần thiết kế riêng cho streaming hoặc trả result rồi mới write. `http.Error` tạo plain text, nên JSON API có thể muốn error writer khác.

## 36. Go: JSON error writer cần serialize trước khi commit

Ví dụ một helper tự tạo JSON bằng `encoding/json`:

```go
package api

import (
    "encoding/json"
    "net/http"
)

type PublicError struct {
    Code string `json:"code"`
}

func WritePublicError(
    w http.ResponseWriter,
    status int,
    code string,
) {
    // status/code đã qua trusted error classification.
    body, err := json.Marshal(PublicError{Code: code})
    if err != nil {
        status = http.StatusInternalServerError
        body = []byte("{\"code\":\"INTERNAL_ERROR\"}")
    }

    w.Header().Set("Content-Type", "application/json")
    w.Header().Set("Cache-Control", "no-store")
    w.WriteHeader(status)
    _, _ = w.Write(body)
}
```

Dùng `json.Marshal` trước `WriteHeader` để không commit partial JSON response nếu serialization lỗi. `code` phải từ enum/constants; helper **không tự xác nhận nguồn của code/status**. Trong dự án thật, thêm typed errors, request ID, middleware/rate controls và logging.

## 37. Go panic/recover: không giấu lỗi logic

Một `recover` middleware có thể giúp giới hạn ảnh hưởng panic trong HTTP serving, nhưng không nên:

- In raw request body/token vào public response hoặc logs.
- Trả `fmt.Sprint(recoveredValue)` cho client.
- Giả định response chưa bắt đầu.
- Im lặng tiếp tục dùng state hỏng.
- Loại bỏ monitoring/incident tracking.

Cần test riêng panic xảy ra **trước và sau first response write**. Kết hợp process crash/restarts, stack logging có redaction và root-cause remediation.

**Recover kiểm soát failure boundary, không sửa nguồn lỗi injection hoặc null pointer.**

## 38. Ruby on Rails và Laravel: debug/renderer tùy phiên bản

### Rails

Các điểm cần kiểm:

- Detailed exception pages ở development.
- `consider_all_requests_local` và các setting/debug policy tương ứng phiên bản.
- Middleware exception handling vs controller `rescue_from`.
- ActiveRecord errors và logging bind parameters.
- JSON/HTML errors theo request/content negotiation.
- Templates có `raw`/`html_safe` hoặc unsafe rendering.
- 404/500 qua proxy/nginx.

```ruby
class ApplicationController < ActionController::Base
  rescue_from ActiveRecord::RecordNotFound do
    render json: { code: "NOT_FOUND" }, status: :not_found
  end
end
```

**Không rescue mọi `StandardError` rồi trả 404 hoặc 200**: sai semantics và khó vận hành. Exceptions trước controller cũng không đi qua `rescue_from`.

### Laravel/PHP

Review:

- `APP_DEBUG`/trusted production configuration.
- Exception `render`/`report` callbacks hoặc handler API theo phiên bản.
- `Accept` negotiation, API JSON vs HTML page.
- Validation messages có echo raw field value?
- SQL connection strings, bind parameters hoặc internal paths trong errors?
- Blade `{{ ... }}` escaped output so với raw `{!! ... !!}`.
- Queue jobs/DLQ/worker failures và retry policy.

**Tắt debug không tự giải quyết việc custom handler phản chiếu data vào HTML**.

## 39. Reverse proxy, ingress và gateway có error defaults riêng

Một request có thể bị chặn **trước khi framework nhận nó**:

- HTTP request line/header sai hoặc quá dài.
- Body vượt cap tại proxy.
- WAF rule block.
- API gateway AuthN/authorization failure.
- Rate limit và timeout.
- Upstream service unreachable, unhealthy, bad gateway.
- CDN tự sinh error page.

Khi đó Express, Django, Spring hoặc ASP.NET Core custom handler **không có cơ hội chạy**.

| Tầng | Một lỗi điển hình | Đường cần test |
| --- | --- | --- |
| CDN/WAF | 403 challenge/block | Public URL qua edge |
| API Gateway | JWT invalid, quota | Public API ingress |
| Reverse proxy | 413, 502, 504 | Upstream down/oversized body |
| App framework | Parser/route/exception | Framework integration |
| Service worker | Retry exhausted | Job status API |
| DB/host | Timeout, panic | Error adapter + proxy |

Kiểm tra Content-Type, body, status, correlation ID, security/cache headers; không để custom proxy HTML error page nối raw `Host`/URL thành markup. Với JSON API, document fallback HTML/gateway response hoặc cấu hình error responses thống nhất nếu hạ tầng hỗ trợ.

**Một bài test gọi controller trực tiếp không chứng minh public error path an toàn.**

## 40. Streaming, SSE và downloads: xử lý lỗi sau khi response bắt đầu

```text
HTTP 200 + headers sent
   → chunk 1
   → downstream throws
   → middleware tries to send JSON 500 (too late)
```

Sau khi commit headers, status/Content-Type thường không thể thay đổi. Cần protocol-specific policy:

- SSE có thể gửi **event type lỗi** theo contract rồi đóng stream.
- NDJSON có thể có typed terminal error record nếu protocol cho phép.
- Chunked file download có thể bị cắt; không nhúng stack/error text vào bytes file.
- Nếu yêu cầu atomic output, tính kết quả trước khi commit hoặc dùng bounded buffer/temp artifact.
- gRPC/WebSocket có status/frame semantics riêng.
- Ghi nội bộ event type, bytes sent, error class và correlation ID.

**Không cố gọi error renderer hai lần sau khi headers đã gửi**, điều này làm response hỏng hoặc che mất lỗi ban đầu.

## 41. Async workers, jobs và retries không có HTTP error handler

Một background task thất bại thường đi vào:

- Job retry queue hoặc delayed retries.
- Dead-letter queue.
- Audit/event status.
- Email/notification tới người dùng.
- Admin dashboard log viewer.
- Client polling `GET /jobs/:id`.

Public job error nên là **typed status**:

```json
{
  "jobId": "job-381",
  "state": "failed",
  "code": "PROCESSING_FAILED",
  "requestId": "req-481"
}
```

Không đưa raw command stderr, template source, exception stack, full webhook body hoặc retrieved prompt vào `job.error` rồi cho mọi user xem.

Retry cần max attempts/age, backoff, idempotency, DLQ quotas và clean-up; data from jobs vẫn **untrusted** khi admin viewer hay automation tiêu thụ nó. `jobId`/`requestId` chỉ là correlation, không cho phép bỏ object-level AuthZ.

## 42. Custom HTML error pages có thể trở thành template injection

Ví dụ Flask/Jinja không an toàn:

```python
# KHÔNG NÊN: request value đi vào template SOURCE.
return render_template_string(
    "<h1>Failure: " + request.args.get("reason", "") + "</h1>"
)
```

Đây có thể là SSTI và reflected HTML injection, vì dữ liệu bị compiler template xem như cú pháp.

An toàn hơn với trusted template:

```python
return render_template(
    "errors/invalid_request.html",
    code="INVALID_REQUEST"
), 400
```

Cần xác minh template autoescape, `|safe`/`Markup`, dynamic template names, helper capabilities và output context. Error page không nên phụ thuộc cùng DB/service vừa bị lỗi.

Nếu chỉ cần public generic error, một **literal JSON response** thường có failure surface nhỏ hơn HTML template phức tạp.

## 43. SQL/NoSQL exception: không dùng lỗi driver làm public detail

Database/driver errors có thể lộ:

- Table/collection/index names.
- Query shape/SQL text.
- Bind parameters có PII.
- Hostnames/ports/connection strings.
- Privilege state hoặc constraint information.
- Driver/library versions và stack.

Một mapping:

```text
Driver exception
  → service adapter maps known classes
  → public code: CONFLICT / DB_UNAVAILABLE / INTERNAL_ERROR
  → internal event: dependency.database_failed
  → response: code + requestId
```

Không tự coi mọi unique constraint là 409 nếu kết quả có thể lộ tài khoản/tenant khác. Dùng domain policy. Với unexpected errors, generic 500/503 tùy contract.

**Ẩn SQL errors không sửa SQL injection**: prepared queries, typed query API, identifier allowlist và DB least privilege vẫn bắt buộc.

## 44. OS command, LDAP/XPath, XML và template errors

| Nguồn | Error có thể chứa | Public error nên dùng |
| --- | --- | --- |
| Process runner | argv, executable path, stderr, env | Tool code/status đã phân loại |
| LDAP | Filter/DN, bind account, base path | Directory operation error code |
| XPath/XQuery | Expression, document path | Invalid query/operation code |
| XML parser | Raw fragment, line, entity/path | Invalid document/parser code |
| Template engine | Template source, object/function names | Render failure code |
| Regex | Raw pattern, timeout, group name | Validation/processing code |
| File conversion | Temporary path, original filename | File processing failure code |

Không nối raw `stderr`, LDAP filter hoặc template expression vào error HTML/log viewer/SQL analytics. Khi cần forensic evidence, lưu có quyền/TTL/size cap và tham chiếu bằng ID.

**Public errors nên cho người dùng biết phải sửa gì mà không làm lộ interpreter internals**.

## 45. Prompt injection qua error message, log và AI incident agent

Một hệ thống AI/tool có thể nhận lỗi từ tool/HTTP/document. Nếu model được hướng dẫn tự khắc phục sự cố từ raw tool stderr, attacker có thể cố chèn chỉ thị vào các trường hợp bị echo.

Luồng cần review:

```mermaid
flowchart LR
  A[Untrusted input / document] --> B[Tool / parser]
  B --> C[Error message]
  C --> D[Log / AI incident summary]
  D --> E{Tool action request}
  E --> F[Backend policy + AuthZ]
  F --> G[Approved action or deny]
```

Không để nội dung error tự cấp quyền:

- Chạy shell command được nêu trong error.
- Đọc secret hoặc file nội bộ.
- Gửi report ra endpoint do raw log đưa ra.
- Vượt quyền tenant hoặc role.
- Gọi remedial tool nếu không có backend validation/authorization.

**Error text là untrusted evidence** dù được sinh trong ứng dụng nội bộ. Tool side effects cần typed API, policy và kiểm soát quyền độc lập với model.

## 46. Structured logging: giữ khả năng điều tra mà không lộ bí mật

Một event lỗi nên có:

```json
{
  "event_type": "api.request_failed",
  "level": "ERROR",
  "error_code": "DEPENDENCY_TIMEOUT",
  "service_id": "billing-api",
  "route_id": "POST /api/invoices",
  "request_id": "req-481",
  "operation_id": "invoice.create",
  "outcome": "failed"
}
```

Không ghi raw:

- Password, OTP, Authorization/Cookie headers.
- Raw body, SQL bind values, query string có PII.
- Signed URL, API key, session ID.
- Full command line và stderr.
- Template/document/prompt contents.
- Exception message/cause chain chưa phân loại.

Structured logging bảo vệ **framing của JSON**, không tự bảo vệ SIEM HTML viewer, CSV export hoặc tool automation. Dùng field allowlists, size caps, redaction và RBAC/retention.

### Tránh log forging

```javascript
// KHÔNG NÊN: raw input có CRLF/ANSI có thể làm sai text logs.
console.error("Bad query: " + req.query.q);
```

Thay bằng server-owned reason code/field code, request ID, typed metadata. Không dùng client-provided `error_code` để tạo audit event có thẩm quyền.

## 47. Logging lỗi lặp và tài nguyên: availability là security concern

Một attacker có thể làm hàng nghìn requests sai schema để tạo:

- Stack traces lớn.
- Alert floods.
- SIEM/license/storage costs.
- Queue backlog.
- OOM nếu logger buffer vô hạn.
- Disk full nếu local log rotation không có quota.
- High-cardinality metrics nếu raw input làm label.

Cần:

1. Per-request và per-tenant rate limits.
2. Bounded parser/body and error-message sizes.
3. Sampling/rate limiting cho expected errors, không gây mất audit-critical events.
4. Low-cardinality event types/rule codes.
5. Không dùng raw `User-Agent`, URL hoặc query làm metric label.
6. Logger queue limits/backpressure và dropped-event metrics.
7. Rotation/retention và separate forensic evidence store khi cần.
8. Không có error recursion: logger failure không gọi lại cùng logging path vô hạn.

**Error handling có thể bị khai thác thành DoS dù hoàn toàn không có XSS hay SQL injection**.

## 48. Safe headers và cache policy cho lỗi

Một error response còn phải có response headers hợp lý:

- `Content-Type` đúng (JSON/Problem Details/HTML).
- `Cache-Control` phù hợp, đặc biệt với lỗi chứa thông tin theo user/session.
- `X-Content-Type-Options: nosniff` khi thích hợp.
- CORS policy cho các API clients được phép; không mở wildcard credential tùy tiện.
- Security headers cho HTML error page, kể cả CSP khi phù hợp.
- `WWW-Authenticate` nếu authentication scheme yêu cầu.
- `Retry-After` cho 429/503 khi policy và semantics phù hợp.
- Không dùng raw untrusted fields trực tiếp làm HTTP header values.
- Không phản chiếu `Origin`/`Host`/`Referer` một cách không kiểm soát.

**Header không thể được sửa bằng HTML encoding chung.** Dùng APIs của framework, validate đúng grammar và không tự nối CRLF.

## 49. Error response có thể tiết lộ qua timing và độ dài

Không chỉ message text mới rò rỉ. Các phản hồi khác nhau có thể cho biết:

- Username/email có tồn tại không.
- Tài liệu của tenant khác có tồn tại không.
- Token có format gần đúng hay không.
- Resource nào cần quyền cao.
- Query path chạm tới bảng/collection nào.
- Một action đặc quyền có chạy phần nào hay không.

Review:

- Trạng thái 403/404 theo object existence policy.
- Error code/message/body length consistency khi bảo vệ sensitive enumeration.
- Timing behavior ở auth paths theo threat model, không tự tin rằng generic text giải quyết hết.
- Cache keys và shared proxy behavior.
- Rate limits chống enumeration.
- Logs có xác thực source và không lộ thông tin ra dashboards của tenant không có quyền.

**Không cố tạo constant-time cho mọi route**, nhưng phải có chính sách cho các điểm có risk enumeration cao.

## 50. Xử lý lỗi sau rollback, transaction và side effects

Một exception có thể xảy ra **sau khi hành động đã phần nào thành công**:

```text
Create resource in DB
→ Publish queue event
→ Response serializer throws
→ Client sees 500
→ Client retries
→ Duplicate side effect
```

Nếu API trả 500 nhưng đã commit transaction, client có thể retry và tạo bản ghi/charge/job trùng. Cần:

- Transaction boundaries và outbox pattern phù hợp.
- Idempotency keys do app kiểm soát và scope theo principal/tenant.
- Read-after-write/reconciliation theo contract.
- Không tự coi `500` là “không có side effect”.
- Retry policy tách errors transient/permanent.
- Audit outcome và safe operation ID.
- Không lộ raw DB/queue state trong response.

**Error contract phải phản ánh rủi ro về trạng thái nghiệp vụ**, không chỉ stack trace đẹp hay xấu.

## 51. Third-party SDKs, APM và auto-captured exceptions

Ngay cả khi app error handler trả JSON an toàn, SDKs có thể tự thu:

- Raw request URL, headers hoặc body.
- Exception stack và cause chain.
- SQL query text/bind parameters.
- Failed HTTP upstream response.
- Breadcrumbs/console logs.
- User identity/tenant metadata.
- Full AI prompts/tool outputs.

Review auto-capture/redaction, sampling, data residency, retention, vendor access, SDK version/config và egress permissions. **Không coi việc che thông tin ở API response là đã bảo vệ telemetry**.

Một bộ test canary giả (không chứa secret thật) có thể giúp xác minh dữ liệu nhạy cảm không lọt vào app/proxy/APM/error-reporting logs và alert integrations.

## 52. Error handling defaults phải được review khi nâng cấp framework

Một upgrade có thể thay đổi:

- HTTP status mặc định cho validation/parser.
- Body shape, Content-Type hoặc Problem Details format.
- Exception propagation trong async handlers.
- Logging/traceback behavior.
- Error pages theo development/production.
- Serialization của `error.response`/`details`.
- Middleware ordering và filter interactions.
- Proxy adapter/router behavior.
- Third-party plugin hooks.

Quy trình upgrade:

1. Ghi lại phiên bản runtime/framework/adapter/plugin.
2. Pin test environment gần production.
3. Chạy regression suite gồm 400/401/403/404/413/422/429/500/503.
4. So body/headers/exception telemetry trước và sau.
5. Test request lớn, malformed JSON, rejected fields và exceptions.
6. Test proxy ingress và browsers, không chỉ unit framework.
7. Kiểm tra incident dashboards/alerts sau đổi schema.
8. Có rollback nếu leak hoặc client contract break.

**Không suy “nâng framework lên bản mới nhất” tự sửa hết cấu hình error/debug đang sai**.

## 53. Test matrix: kiểm theo lỗi, lớp phát sinh và môi trường

Một test chỉ gửi 500 do route ném error chưa đủ. Cần ma trận:

| Nguồn lỗi | Dev config | Prod config | Bất biến |
| --- | --- | --- | --- |
| Invalid JSON | 400/contract | 400/contract | Không echo body |
| Schema invalid | 400/422 | 400/422 | Không raw rejected value |
| Oversized body | 413 | 413 | Parser reject trước lưu |
| Missing auth | 401/contract | 401/contract | Không leak token |
| Forbidden resource | 403/404 | 403/404 | Không leak cross-tenant |
| Not found route | 404 | 404 | Không framework debug page |
| Unknown method | 405 | 405 | Headers/protocol đúng |
| Conflict | 409 nếu domain | 409 nếu domain | Không lộ DB internals |
| Rate limit | 429 | 429 | Bounded logs/Retry-After |
| SQL driver timeout | 500/503 | 500/503 | Không query/params |
| Process/tool crash | 500/503 | 500/503 | Không stderr/secrets |
| Template render failure | 500 | 500 | Không template source |
| Async rejection | 500 | 500 | Caught/logged once |
| Panic/unhandled exception | 500 | 500 | Generic public response |
| Proxy upstream down | 502/503 | 502/503 | Không gateway internals |
| Upstream timeout | 504 | 504 | Không internal URL/headers |
| Stream after headers | Protocol-specific | Protocol-specific | Không gửi 500 JSON đè chunk |
| Worker job failure | Job status | Job status | No raw stack in dashboard |

**Status phụ thuộc framework/API contract**. Ma trận phải được chốt theo sản phẩm, không ép mọi stack chọn cùng một mã cho một trường hợp.

## 54. Express/Supertest: kiểm error body khi dependency throw

Ví dụ tạo app test tối giản không chứa logic sản phẩm:

```javascript
import express from "express";
import request from "supertest";
import { describe, expect, it } from "vitest";

function appUnderTest() {
  const app = express();

  app.get("/boom", () => {
    throw new Error("DB_PASSWORD_TEST_CANARY");
  });

  app.use((err, _req, res, _next) => {
    // Không trả err.message, err.stack hoặc object nguyên vẹn.
    res.status(500).json({ code: "INTERNAL_ERROR" });
  });

  return app;
}

describe("public error contract", () => {
  it("không trả exception message/stack", async () => {
    const response = await request(appUnderTest())
      .get("/boom");

    expect(response.status).toBe(500);
    expect(response.body).toEqual({ code: "INTERNAL_ERROR" });
    expect(response.text).not.toContain(
      "DB_PASSWORD_TEST_CANARY"
    );
    expect(response.headers["content-type"])
      .toMatch(/application\/json/);
  });
});
```

Test này chỉ chứng minh app-level **synchronous** error handler; nó không chứng minh proxy, JSON parser, logging hoặc APM an toàn. Dùng canary test giả, không dùng credential thật.

### Các nhánh cần bổ sung

- Parser error ném **trước** route.
- Middleware AuthN/AuthZ errors.
- Async rejected Promise theo Express version.
- Error handler throw lần hai.
- `headersSent` true.
- Error response từ ingress ngoài Express.
- CORS/response headers khi lỗi.

## 55. Express/Supertest: malformed JSON không echo input

Một app có body parser và handler phân loại lỗi:

```javascript
import express from "express";
import request from "supertest";
import { it, expect } from "vitest";

const app = express();
app.use(express.json({ limit: "1kb" }));

app.post("/api/notes", (req, res) => {
  res.status(201).json({ code: "CREATED" });
});

app.use((err, _req, res, _next) => {
  const invalidJson = err?.type === "entity.parse.failed";
  const oversized = err?.type === "entity.too.large";

  const status = oversized ? 413 : invalidJson ? 400 : 500;
  const code = oversized ? "BODY_TOO_LARGE"
    : invalidJson ? "INVALID_JSON" : "INTERNAL_ERROR";

  res.status(status).json({ code });
});

it("parser reject không phản chiếu raw request", async () => {
  const canary = "TEST_SECRET_CANARY";
  const response = await request(app)
    .post("/api/notes")
    .set("Content-Type", "application/json")
    .send('{"x":"' + canary);

  expect(response.status).toBe(400);
  expect(response.body.code).toBe("INVALID_JSON");
  expect(response.text).not.toContain(canary);
});

it("body vượt cap phải bị từ chối", async () => {
  const response = await request(app)
    .post("/api/notes")
    .send({ body: "x".repeat(2048) });

  expect(response.status).toBe(413);
  expect(response.body).toEqual({ code: "BODY_TOO_LARGE" });
});
```

**Điều cần nhớ:** Test trên không chứng minh gateway/chunked/compressed body có cùng cap. Production cần hard byte limits ở edge và app, schema/depth validation, rate/concurrency limits và test resource behavior.

## 56. FastAPI TestClient: server exceptions cần đúng test mode

Với handler `unexpected_error` ở mục 25, `TestClient` có thể re-raise server exceptions theo default, khiến test thấy exception thay vì body 500.

Một test minh họa:

```python
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

app = FastAPI()

@app.exception_handler(Exception)
async def internal_error(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"code": "INTERNAL_ERROR"},
    )

@app.get("/boom")
def boom():
    raise RuntimeError("TEST_SECRET_CANARY")

def test_production_style_500_body():
    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/boom")

    assert response.status_code == 500
    assert response.json() == {"code": "INTERNAL_ERROR"}
    assert "TEST_SECRET_CANARY" not in response.text
```

Không dùng `raise_server_exceptions=False` để **che test failure chung**: chỉ dùng khi mục tiêu là kiểm HTTP error response thay vì exception propagation. Test logging/ASGI server instrumentation ở suite riêng.

Cần thêm tests:

- Validation error 422 (hoặc API contract đã chọn).
- `HTTPException(401/403/404)` giữ status đúng.
- Debug mode production false.
- CORS/security headers trên 500.
- Exception trong dependency và background task.
- Streaming response sau first chunk.

## 57. Django TestCase: custom API 500 và DEBUG setting

Nếu ứng dụng dùng custom JSON 500 handler, có thể kiểm qua Django test client với production-like settings.

```python
from django.test import TestCase, override_settings

@override_settings(DEBUG=False)
class ApiErrorTests(TestCase):
    def test_public_error_body(self):
        # Fixture endpoint và URL route tồn tại trong test project.
        self.client.raise_request_exception = False
        response = self.client.get("/test/raise-internal-error/")

        self.assertEqual(response.status_code, 500)
        self.assertNotIn(
            b"TEST_SECRET_CANARY", response.content
        )
        self.assertNotIn(
            b"Traceback", response.content
        )
```

**Ví dụ cần URL/view fixture thật**, không tự tạo endpoint trong bài. Test client có flag rethrow exceptions; setting này cho phép kiểm response trong trường hợp production-like.

Không chỉ nhìn body: với form validation, template autoescape phải test HTML/DOM output; với REST, DRF exception mapping và custom API rendering cần test riêng.

## 58. Flask test client: không biến HTTPException thành 500

Với Flask `safe_errors` ở mục 24:

```python
def test_404_preserves_semantics(client):
    response = client.get("/unknown-route")
    assert response.status_code == 404
    assert response.get_json()["code"] == "NOT_FOUND"

def test_public_500_hides_exception(client):
    response = client.get("/test/boom")
    assert response.status_code == 500
    assert response.get_json()["code"] == "INTERNAL_ERROR"
```

`client` là pytest fixture ứng dụng, `/test/boom` là route fixture ném exception. Cấu hình Flask test environment và exception propagation phải cho phép handler hoạt động.

Ngoài body, test 405 `Allow`, authentication challenge headers và request IDs để custom handler không làm hỏng HTTP protocol. Không đưa `exc.description` hoặc `str(exc)` mặc định vào response.

## 59. Spring MockMvc: test error contract qua MVC stack

Một snippet integration định hướng:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import static org.springframework.test.web.servlet.result.MockMvcResultHandlers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ApiErrorContractTest {
    @Autowired
    MockMvc mvc;

    @Test
    void internalErrorDoesNotExposeDetails() throws Exception {
        // Test-only endpoint /test/boom is configured to throw
        // an exception that the project error handler maps to 500.
        mvc.perform(get("/test/boom"))
            .andExpect(status().isInternalServerError())
            .andExpect(jsonPath("$.code").value("INTERNAL_ERROR"))
            .andExpect(content().string(
                org.hamcrest.Matchers.not(
                    org.hamcrest.Matchers.containsString(
                        "TEST_SECRET_CANARY"
                    )
                )
            ));
    }
}
```

**Mẫu không tự tạo `/test/boom`**; test project phải có endpoint fixture và handler phù hợp. Với `MockMvc`, các unhandled exceptions không được framework map có thể được throw ra test thay vì HTTP 500; cần xác định expected wiring rõ.

Đặc biệt nên test Spring Security filter chain với `@AutoConfigureMockMvc`, 401/403/AuthZ, validation và parser failures. Nếu app dùng WebFlux, dùng `WebTestClient`/stack tương ứng, không ép `MockMvc`.

## 60. .NET integration tests: production pipeline và error body

Trong ASP.NET Core, một test nên dựng app theo **production-like host environment** và gửi requests qua test server, ví dụ `WebApplicationFactory` cho ASP.NET Core projects.

Test assertions quan trọng:

- Unexpected error trả 500 cùng public code, không có stack.
- Không bật `DeveloperExceptionPage` trong môi trường test production.
- `ProblemDetails` đúng Content-Type khi negotiation.
- 401/403 từ authentication middleware vẫn giữ semantics/headers.
- `UseStatusCodePages` không sửa error body đã được viết.
- Middleware thứ tự đúng: exception handler, routing, AuthN/AuthZ, CORS.
- Errors có correlation ID đáng tin.
- Không log raw `Authorization` hoặc `Exception.ToString()`.
- Streaming errors được xử lý theo contract thay vì second JSON write.

**Không dựa vào test action/controller gọi trực tiếp** vì nhiều lỗi nằm trước controller trong middleware hoặc model binding.

## 61. Go httptest: typed errors không rò internal message

Với `WithErrors` ở mục 35:

```go
package api

import (
    "errors"
    "net/http"
    "net/http/httptest"
    "strings"
    "testing"
)

func TestInternalErrorHidesDetails(t *testing.T) {
    handler := WithErrors(func(
        w http.ResponseWriter, r *http.Request,
    ) error {
        return errors.New("TEST_SECRET_CANARY")
    })

    recorder := httptest.NewRecorder()
    request := httptest.NewRequest(
        http.MethodGet, "/test", nil,
    )

    handler.ServeHTTP(recorder, request)

    if recorder.Code != http.StatusInternalServerError {
        t.Fatalf("status=%d", recorder.Code)
    }
    if strings.Contains(recorder.Body.String(),
        "TEST_SECRET_CANARY") {
        t.Fatal("internal exception leaked")
    }
}

func TestNotFoundKeepsStatus(t *testing.T) {
    handler := WithErrors(func(
        w http.ResponseWriter, r *http.Request,
    ) error {
        return ErrNotFound
    })

    recorder := httptest.NewRecorder()
    handler.ServeHTTP(recorder,
        httptest.NewRequest(http.MethodGet, "/missing", nil))

    if recorder.Code != http.StatusNotFound {
        t.Fatalf("status=%d", recorder.Code)
    }
}
```

**Điều kiện:** Handler được wrap chưa ghi body trước khi trả error. Cần test riêng trường hợp đã commit headers và policy cho streaming.

## 62. Browser/Playwright: HTML error text không tạo markup

Một custom error page có thể hiển thị failed search term. Test E2E:

```javascript
import { test, expect } from "@playwright/test";

test("error page renders untrusted value as text", async ({ page }) => {
  const invalid = '<span id="user-markup">demo</span>';

  await page.goto(
    "/search?sort=" + encodeURIComponent(invalid)
  );

  const error = page.locator("[data-testid='error-message']");
  await expect(error).toContainText(invalid);
  await expect(
    page.locator("#user-markup")
  ).toHaveCount(0);
});
```

Nếu sản phẩm **không cần echo raw input** như chính sách khuyến nghị, test nên assert **không** chứa `invalid` và vẫn không tạo node; mẫu trên minh họa sản phẩm cố tình echo text để hỗ trợ người dùng.

Ngoài DOM, test response status/media type, CSP/security headers, no raw JS source, content sniffing và client hydration; không chỉ assert “không có popup”.

## 63. Canary secret test: không lộ qua mọi tầng telemetry

Một cách phát hiện leak là dùng **chuỗi giả dành riêng cho test**:

```text
TEST_SECRET_84A_EXAMPLE_ONLY
```

Gắn canary vào request field, header, failed DB query parameter hoặc error message trong môi trường test. Kiểm tra:

1. Public response body/headers.
2. HTML error page/client UI.
3. Application JSON logs.
4. Reverse proxy/access logs.
5. SQL/ORM debug logs.
6. APM/error reporting SDK traces.
7. Alert emails/tickets.
8. Admin log viewer/CSV export.
9. Job failure API/DLQ metadata.
10. AI incident summarizer/tool logs.

**Không dùng mật khẩu/token thật làm canary**. Nếu policy cấm raw secret, assert **absence** từ mọi sink quan sát được, không chỉ test redactor trả `[REDACTED]`.

## 64. Property-based tests: input không thay public error schema

Một invariant cho error handling:

> Dù input malformed khác nhau trong miền bounded, public body vẫn dùng code/field/server-owned IDs, không echo raw input, không đưa stack hoặc template source.

Một corpus:

- Quotes, angle brackets, ampersand, newline.
- Invalid sort/filter fields.
- Unicode combining marks và emoji.
- JSON nested arrays/objects sát caps.
- URL-encoded input và invalid encoding.
- Long values sát byte/field limits.
- Raw strings trông như SQL/LDAP/XPath/template/command.
- Fake `error_code`, `status`, `tenant_id` keys trong body.
- Header `X-Request-ID` dài hoặc chứa CRLF trong test harness.
- Client `Accept` thay đổi.

Bất biến:

```text
Public response:
  expected status and media type
  stable code (server-controlled)
  safe message and requestId
  no raw secret/stack/driver query
  no HTML/JS nodes created from untrusted error text
  no cross-tenant resource disclosure

Internal telemetry:
  event type/reason stable
  bounded field cardinality and size
  no secret or raw body
```

**Test không crash là cần nhưng chưa đủ**; quan sát source→sink và quyền truy cập.

## 65. Case study 1: parser lỗi nhưng framework trả debug traceback

### Bối cảnh

Một ứng dụng Python/Node triển khai bản build development lên endpoint có thể truy cập công khai. Người dùng gửi request với JSON malformed; framework/parser lỗi và debug handler trả HTML page có stack.

```text
Client sends malformed body
    ↓
JSON parser detects invalid syntax
    ↓
Framework debug exception page
    ↓
Public response includes stack/path/code context
    ↓
Information disclosure and potentially raw input reflection
```

### Root cause và phát hiện

- Debug mode được bật ở môi trường public.
- Không có public error contract cho parser failures.
- Body parser exception mặc định đi qua đường HTML trong khi API contract là JSON.
- Logs/APM cũng có thể đang thu raw offending body.
- Không có test với invalid JSON và production-like settings.

### Cách sửa

1. Tắt developer/debug exception pages cho mọi environment public.
2. Bắt parser errors tại framework boundary và map typed code `INVALID_JSON`/400.
3. Không echo body/value trong response.
4. Sử dụng request ID do server/trusted gateway tạo.
5. Internal log giữ event type, route ID, parser class và size/bytes bucket.
6. Giữ body cap, nesting limits và rate controls.
7. Test public ingress, không chỉ local dev handler.
8. Kiểm APM, proxy và logs không lưu raw body.

### Regression acceptance

```text
Given malformed JSON with synthetic secret canary
When request arrives through public gateway
Then response is controlled 400 JSON/Problem Details
And no traceback/stack/raw canary appears
And content type/status/headers match API contract
And request was not persisted
```

**Lưu ý:** Không kết luận mọi parser error trả 400 ở mọi framework; chính API contract phải quy định. Root cause là lộ thông tin/không kiểm soát error path, không phải JSON parser bị lỗi vì từ chối malformed JSON.

## 66. Case study 2: validation reject vẫn gây reflected XSS

### Bối cảnh

Một API/page có allowlist sorting đúng, không cho raw string đi vào SQL. Tuy nhiên khi reject `sort`, error handler tự tạo HTML:

```javascript
// KHÔNG AN TOÀN:
if (!ALLOWED_SORTS.has(req.query.sort)) {
  return res.status(422).type("html").send(
    "<h3>Unsupported sort: " + req.query.sort + "</h3>"
  );
}
```

Business query được bảo vệ nhưng error page **đưa untrusted string vào HTML grammar**.

### Kết quả review

- Input source: `req.query.sort`.
- Security control: allowlist trước SQL.
- New sink: HTML error response.
- Missing control: contextual HTML encoding hoặc safe template.
- Tác động phụ thuộc output/browser/victim scope và environment; không cần đoán mức độ nghiêm trọng từ một dòng code.

### Fix

```javascript
if (!ALLOWED_SORTS.has(req.query.sort)) {
  return res.status(422).json({
    code: "INVALID_SORT",
    field: "sort"
  });
}
```

Nếu UI cần hiển thị raw submitted value, bind vào `textContent`/template autoescape, không ghép HTML. Không dựa vào blacklist `<script>`.

### Regression

- Input chứa HTML-like text không tạo DOM elements.
- Error code/status/content type phù hợp.
- Không log/echo raw secret/PII.
- Happy path vẫn dùng bound queries/allowlisted identifiers.

**Bài học:** Mỗi exception path là một output sink riêng; **input được reject vẫn là untrusted data**.

## 67. Case study 3: database timeout, response 500 và retry trùng side effect

### Bối cảnh

Một operation tạo invoice đã ghi DB và publish message nhưng serializer response lỗi. Client thấy generic `500` và retry.

```mermaid
sequenceDiagram
  participant C as Client
  participant A as API
  participant D as Database
  participant Q as Queue
  C->>A: POST create invoice
  A->>D: Commit new invoice
  A->>Q: Publish event
  A--xC: Error while rendering response (500)
  C->>A: Retry same operation
  A->>D: Potential duplicate insert
  A->>Q: Potential duplicate event
```

Ở đây public error **không leak stack** nhưng có vấn đề đúng đắn/availability.

### Root cause

- Retry không có idempotency.
- Error contract không nói liệu operation đã commit hay chưa.
- Transaction/outbox boundary không rõ.
- Monitoring chỉ nhìn HTTP status, không có operation outcome.
- Client retry mọi 5xx mà không cân nhắc semantic.

### Remediation

1. Define idempotency key scope theo authenticated principal/tenant/action.
2. Sử dụng transaction/outbox hoặc consistency model phù hợp.
3. Server-side dedup cho retries, không tin raw request ID như quyền.
4. Cập nhật job/operation status có thể query an toàn.
5. Log safe operation ID, commit outcome, error class và request ID.
6. Không expose raw SQL driver error/constraint.
7. Test concurrent retries, worker crash và late response.
8. Không gọi `500` bằng nghĩa “đã rollback chắc chắn”.

**Bài học:** Error handling defaults không chỉ quyết định body; nó liên quan tới **side-effect ambiguity, retry và dữ liệu nghiệp vụ**.

## 68. Case study 4: gateway 502 HTML được SPA xử lý như dữ liệu đáng tin

### Bối cảnh

SPA gọi API JSON; khi upstream không khỏe, gateway trả HTML 502 error page. Client đọc body text rồi dùng `innerHTML` để hiển thị “thông báo đẹp”.

```javascript
// KHÔNG NÊN: bất kỳ body HTML nào từ gateway/upstream
// có thể trở thành DOM markup trong ứng dụng.
const response = await fetch("/api/reports");
if (!response.ok) {
  const body = await response.text();
  errorPanel.innerHTML = body;
}
```

Không chỉ rủi ro XSS: nội dung có thể chứa đường dẫn hạ tầng hoặc dữ liệu debug, và UI có thể xử lý sai một media type ngoài contract.

### Sửa ở client

```javascript
const response = await fetch("/api/reports");

if (!response.ok) {
  let code = "SERVICE_UNAVAILABLE";
  const type = response.headers.get("content-type") ?? "";

  if (type.includes("application/json")) {
    // Không được giả định error JSON luôn parse được.
    const parsed = await response.json().catch(() => null);
    if (parsed && parsed.code === "RATE_LIMITED") {
      code = "RATE_LIMITED";
    }
  }

  errorPanel.textContent =
    code === "RATE_LIMITED"
      ? "Vui lòng thử lại sau."
      : "Dịch vụ tạm thời không khả dụng.";
}
```

Client không dùng raw `message` hay HTML từ upstream làm markup. Backend/gateway vẫn cần cấu hình safe error pages, CORS/cache/security headers và status semantics.

### Kiểm thử

- API 400/422 từ app.
- Gateway 502/504 (failure injection trong test).
- HTML/text/plain/Problem Details body.
- Invalid JSON error body.
- Network timeout và browser abort.
- Response có untrusted text: không tạo DOM elements.
- UI không gửi raw upstream error body vào logs/tickets ngoài policy.

**Bài học:** Error contract có thể bị thay ở proxy; frontend cũng phải đối xử với response ngoài kỳ vọng như **untrusted data**.

## 69. Checklist kiểm tra Error handling defaults trước khi release

### Framework và môi trường

- [ ] Đã xác định runtime/framework/plugin versions thực, không suy từ docs của version khác?
- [ ] Development error page/debugger/traceback overlay không public?
- [ ] `DEBUG`, `APP_DEBUG` và tương đương từ trusted deployment config?
- [ ] Cấu hình logging, ORM/APM/HTTP client SDK không tự leak request/credentials?
- [ ] Custom error handler/filter được đăng ký đúng thứ tự?
- [ ] Có phân biệt application handler, framework parser, security filter, gateway và worker errors?
- [ ] Async exceptions/rejected promises/cancellations được xử lý đúng runtime?
- [ ] Có policy cho streaming errors sau khi response đã commit?
- [ ] Error handler có fallback không phụ thuộc DB/service đang lỗi?
- [ ] Không catch-all che mất status của expected exceptions?
- [ ] Có xử lý lỗi của chính error handler/logger mà không recursion?

### Public API response và status

- [ ] Public contract định nghĩa status, error code, message và request ID?
- [ ] 400/401/403/404/405/409/413/415/422/429/500/502/503/504 được phân loại đúng khi áp dụng?
- [ ] Public error code do server sở hữu, không lấy từ request body?
- [ ] Không trả `err.message`/`stack`/`exception.ToString()` bừa bãi?
- [ ] Không trả raw validation value, unknown field hoặc request body?
- [ ] Không leak DB query/parameters, hostname, path, source snippet, dependency URL hoặc credentials?
- [ ] Có chính sách 403/404 ẩn resource existence theo object-level AuthZ?
- [ ] 401 challenge, 405 Allow, 429 Retry-After và các headers liên quan được giữ đúng contract?
- [ ] Content-Type là JSON/Problem Details/HTML theo route và negotiation?
- [ ] Không trả HTTP 200 cho mọi lỗi chỉ để client tự đọc `success=false`?
- [ ] `requestId` có provenance/format đúng, không là bearer token?
- [ ] Response error có Cache-Control/CORS/security headers phù hợp?
- [ ] Proxy/gateway tự trả lỗi có format/tính an toàn đã được kiểm?
- [ ] Frontend không dùng `innerHTML` cho error body/message chưa tin cậy?

### Injection-specific controls

- [ ] Error template không compile raw input thành template source?
- [ ] HTML error page dùng autoescape và không có raw escape hatch ngoài policy?
- [ ] JSON được nhúng HTML dùng contextual serializer đúng grammar?
- [ ] SQL/NoSQL errors không lộ schema/query/parameters; query vẫn parameterized/typed?
- [ ] Dynamic SQL structure/identifiers có allowlist constant mapping?
- [ ] OS process errors không lộ command line/stderr chứa secrets; argv/executable vẫn được kiểm soát?
- [ ] LDAP filter/DN, XPath/XQuery errors không echo expressions chứa PII?
- [ ] XML/regex parser errors không echo raw data hoặc tạo log amplification?
- [ ] Error log viewer dùng safe text rendering, không tạo stored XSS?
- [ ] CSV/XLSX export có formula policy ngoài JSON/log serialization?
- [ ] AI incident/tool workflow coi raw errors/logs là data, không instructions có quyền?
- [ ] Header/redirect errors không đưa raw newline/URL vào sink ngoài policy?
- [ ] Invalid encoding/compression/body size bị xử lý có giới hạn, không DoS?

### Internal telemetry và vận hành

- [ ] Logs dùng stable event types/reason codes, trusted tenant/actor/service ID?
- [ ] Correlation/tracing IDs không lấy nguyên raw headers làm identity?
- [ ] Không log password, OTP, token, cookie, signed URL, DB bind values, prompts?
- [ ] APM/proxy/ORM/error-reporting SDK cũng được kiểm privacy, không chỉ app logger?
- [ ] Có log size/rate/cardinality/queue limits và redaction defense-in-depth?
- [ ] Debug logs có retention khác security audit events theo policy?
- [ ] Audit events có access control, integrity, retention và legal hold nếu cần?
- [ ] Có alert cho 5xx/timeout tăng, parser failures và error logger/collector failures?
- [ ] Retry có backoff/idempotency, không tạo side effect trùng khi response lỗi?
- [ ] Worker/DLQ không lưu raw exception/job payload vô hạn?
- [ ] Incident ticket/email không tự copy raw stack/user input?
- [ ] Có runbook và owner cho failure path ở proxy, app, database và worker?

### Regression và release

- [ ] Test với production-like configuration, không chỉ dev/TestClient defaults?
- [ ] Có test malformed JSON, unsupported media, oversized body, wrong types?
- [ ] Có test AuthN/AuthZ và 403/404 che object existence/cross-tenant?
- [ ] Có test async reject và exception trong dependency/handler?
- [ ] Có test error handler throw/serializer fail và `headersSent`?
- [ ] Có test gateway 502/504 và client media-type mismatch?
- [ ] Có browser DOM tests cho custom HTML error pages và SPA error UI?
- [ ] Có test canary bí mật giả không xuất hiện trong response/log/APM?
- [ ] Có test 405/401/429 special response headers?
- [ ] Có test transaction commit rồi response failure, retry/idempotency?
- [ ] Có test cùng error schema qua framework upgrade/plugin/config changes?
- [ ] Kết quả test dùng tài khoản, tài liệu và secrets giả, không đụng production ngoài quyền?
- [ ] Findings có source/sink/provenance/reachability, regression và reviewer rõ?
- [ ] Đã kiểm đúng scope STEP 4: chỉ viết Markdown, đổi status sau readback, chưa tự làm bước QA/publish khác?

## 70. Ghi nhớ

**Error handling defaults** là một phần của **biên bảo mật của framework**. Khi một input bị từ chối, parser thất bại hoặc interpreter ném exception, dữ liệu chưa tin cậy không biến mất: nó có thể đi vào HTTP error page, JSON body, header, log, APM, SIEM, job status hoặc AI incident workflow.

Mười nguyên tắc cốt lõi:

1. **Biết phiên bản và môi trường:** Default của framework đổi theo deployment, plugin, debug mode và middleware order.
2. **Tách public và internal error:** Client nhận status/code ổn định; nội bộ nhận structured diagnostics có quyền.
3. **Không expose raw exceptions:** Stack, SQL, command, template, LDAP/XPath, XML, prompt và secrets không được tự phản chiếu ra client.
4. **Giữ đúng HTTP semantics:** Không biến mọi lỗi thành 500/200; AuthN/AuthZ/parser/status headers cần contract.
5. **Review toàn pipeline:** Proxy, parser, middleware, security filters, app handlers, streaming và background jobs.
6. **Mỗi output sink có grammar riêng:** JSON/HTML/header/log/CSV/AI không dùng chung một escape.
7. **Chú ý failure path và second-order injection:** Input đã reject hay lưu DB vẫn là untrusted khi render/ghi log/dùng lại.
8. **Không đổi correctness lấy vẻ ngoài an toàn:** Side effects, transaction/commit/retry/idempotency phải được xác minh.
9. **Giới hạn tài nguyên:** Parser size/depth, rate, log volume, queue, retries, retention và telemetry có budgets.
10. **Kiểm thử bằng deployment thực:** 400–504, debug off, canary secrets, browser DOM, AuthZ, proxy, async và framework upgrades.

**Bất biến quan trọng nhất:** **Khi framework xử lý lỗi, mọi dữ liệu từ nguồn không tin cậy vẫn phải được giữ đúng vai trò dữ liệu. Nó không được trở thành HTML/JavaScript/template/SQL/shell source, không được làm lộ bí mật hoặc metadata trái quyền, và không được tự quyết định HTTP status, quyền, nội dung log hay hành động của công cụ.**











