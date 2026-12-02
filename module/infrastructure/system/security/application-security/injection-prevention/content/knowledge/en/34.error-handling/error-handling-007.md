# Không echo input nguy hiểm: xử lý lỗi không tạo ra injection mới

## 1. Vì sao đường xử lý lỗi là một trust boundary?

Khi ứng dụng từ chối một request, nó thường muốn giải thích **điều gì không hợp lệ**. Một cách viết tiện tay là trả lại nguyên giá trị mà user gửi, ví dụ: “Không tìm thấy đơn hàng có mã XYZ”. Nếu chuỗi đó được đưa thẳng vào HTML, JavaScript, HTTP header, log hoặc một ngữ cảnh có parser, thông báo lỗi có thể trở thành **đường injection** dù nhánh xử lý thành công đã được bảo vệ.

**Echo input** nghĩa là phản chiếu dữ liệu đầu vào vào đầu ra. **Không echo input nguy hiểm** không nhất thiết có nghĩa cấm mọi dữ liệu user hiển thị trong sản phẩm, mà là **không đưa dữ liệu không tin cậy trở lại một sink có thể diễn giải nó thành cú pháp, lệnh hoặc tiết lộ bí mật ngoài mục đích**.

Trong chương **Error handling** thuộc mô-đun **Injection Prevention**, chủ đề này liên hệ với SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. Cùng một nguyên tắc xuất hiện ở mọi ngữ cảnh: **dữ liệu không tin cậy phải giữ vai trò dữ liệu**, không được nâng thành source code, query grammar, lệnh, HTML markup hoặc instruction có quyền lực.

### Ví dụ anti-pattern

```js
// KHÔNG AN TOÀN: req.query.q có thể thành HTML source.
app.get("/search", (req, res) => {
  res.type("html").send(
    "<p>Không tìm thấy: " + String(req.query.q ?? "") + "</p>"
  );
});
```

Nếu input chứa text trông giống markup, browser có thể **parse** nó thay vì hiển thị nguyên văn. Việc server trả mã lỗi không tự làm response an toàn hơn.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **public error code**, **public message** và **internal diagnostic details**.
2. Nhận diện raw input bị echo qua HTML/DOM, JSON, HTTP headers, URL, log, terminal, email hoặc bảng điều khiển quản trị.
3. Trả lỗi có cấu trúc, ổn định và không tiết lộ thông tin ngoài quyền.
4. Mapping validation errors theo danh sách field/code được duyệt, không copy `rejectedValue` hoặc exception message.
5. Dùng output encoding hoặc structured API **đúng context** khi thực sự phải hiển thị một giá trị.
6. Tránh reflected XSS, stored XSS, log forging, header injection và open redirect qua error path.
7. Kiểm soát lỗi của database, GraphQL, background jobs và third-party services.
8. Viết integration tests kiểm tra response, DOM, logs và không có tác động nghiệp vụ trái ý định.

## 2. Mô hình đe dọa: dữ liệu đi từ lỗi đến nơi nào?

```mermaid
flowchart TD
  A["Client/queue/third-party input"] --> B["Parser + schema + authorization"]
  B --> C{"Thao tác thành công?"}
  C -->|"Có"| D["Kết quả qua serializer an toàn"]
  C -->|"Lỗi dự kiến"| E["Error mapping: public code"]
  C -->|"Lỗi nội bộ"| F["Internal diagnosis + redaction"]
  F --> E
  E --> G["Public error response cố định"]
  E --> H["Structured telemetry"]
  G --> I{"Consumer"}
  I --> J["API JSON client"]
  I --> K["Web UI: DOM text"]
  I --> L["Email / support UI"]
  H --> M["SIEM / terminal / CSV export"]
  A -.->|"Không copy raw input"| G
```

Nguồn dữ liệu có thể là query string, path parameter, body, HTTP headers, JSON field names, file names, SQL exception, upstream error body hoặc câu trả lời AI. Khi error handler copy nguyên nó sang một nơi khác, nguồn **vẫn không đáng tin**.

| Đầu ra của lỗi | Nguy cơ điển hình | Cách chọn cơ chế |
| --- | --- | --- |
| HTML page | Reflected XSS/HTML injection | Template text escaping, không ghép HTML source |
| Web component | DOM XSS | `textContent` hoặc framework text binding |
| JSON API | Rò dữ liệu; frontend render sai | JSON serializer + public schema + safe consumer |
| HTTP header | Header injection, redirect, filename issues | Value cố định/allowlist + header API |
| URL trả về | Open redirect, URL scheme nguy hiểm | Route enum hoặc URL parser + origin policy |
| Log/SIEM | Log forging, HTML dashboard XSS, leaks | Structured log, bounded metadata, redaction |
| Email/PDF | Markup injection, URL tracking | Trusted template và context-specific encoding |
| CSV/Excel | Formula injection | CSV serialization + formula policy |
| CLI/terminal | ANSI/control sequences | Không print raw secrets; terminal-safe presentation |
| AI agent | Prompt injection từ error text | Tách dữ liệu khỏi instruction/tool authority |

**Không có hàm `escape` chung an toàn cho tất cả những bối cảnh này.**

## 3. Lỗi công khai và chẩn đoán nội bộ là hai sản phẩm khác nhau

Một response hữu ích có thể rất ngắn:

```json
{
  "error": {
    "code": "INVALID_REQUEST",
    "message": "Dữ liệu gửi lên không hợp lệ.",
    "requestId": "req_7b8c6a"
  }
}
```

Phía server có thể cần biết parser nào lỗi, loại exception, SQLSTATE hoặc call stack để khắc phục; nhưng **không có lý do tự động gửi những chi tiết đó tới client**.

| Loại thông tin | Nguồn tin cậy | Public response? |
| --- | --- | --- |
| Code như `INVALID_REQUEST` | Enum do server định nghĩa | Có |
| Message công khai đã duyệt | Bản dịch/chuỗi do ứng dụng quản lý | Có |
| Request ID | Server tạo hoặc validate theo trust model | Có |
| Tên field trong contract | Allowlist từ schema | Có thể |
| Raw rejected value | User/client | Mặc định không |
| Original exception message | Database/runtime/upstream | Không |
| SQL source, parameters, DSN | Backend nội bộ và cả user input | Không |
| Access token, cookie, password | Dữ liệu nhạy cảm | Không |
| Stack trace, code path, configuration | Internal diagnostics | Không |

### Một nguyên tắc đơn giản

**Trả cho client đủ thông tin để hành động, giữ thông tin sâu để điều tra ở kênh được phân quyền.**

Đừng nhầm “không echo” với “nuốt mọi lỗi”: dịch vụ vẫn phải đo, log có kiểm soát, xác định trách nhiệm và bảo toàn transaction state.

## 4. Thiết kế một danh mục lỗi công khai

Mỗi mã lỗi cần có semantics rõ: tình trạng nào tạo ra nó, HTTP status nào phù hợp, có retry được không và UI hiển thị thông điệp gì.

| Public code | Status gợi ý | Message công khai | Client action |
| --- | --- | --- | --- |
| `INVALID_REQUEST` | 400 | Dữ liệu gửi lên không hợp lệ. | Sửa request |
| `VALIDATION_FAILED` | 400/422 | Vui lòng kiểm tra các trường. | Sửa form |
| `UNAUTHENTICATED` | 401 | Vui lòng đăng nhập lại. | Xác thực |
| `FORBIDDEN` | 403 | Bạn không có quyền thực hiện thao tác. | Dừng thao tác |
| `NOT_FOUND` | 404 | Không tìm thấy tài nguyên. | Xem lại điều hướng |
| `CONFLICT` | 409 | Trạng thái dữ liệu đã thay đổi. | Tải lại |
| `RATE_LIMITED` | 429 | Bạn đã gửi quá nhiều yêu cầu. | Retry theo policy |
| `INTERNAL_ERROR` | 500 | Đã xảy ra lỗi hệ thống. | Thử lại có kiểm soát |
| `SERVICE_UNAVAILABLE` | 503 | Dịch vụ tạm thời chưa sẵn sàng. | Thử sau |

Các status là ví dụ; một số API dùng 422 cho lỗi semantic, hoặc trả 404 để **không xác nhận sự tồn tại của tài nguyên ngoài quyền**. Chọn contract thống nhất và test.

Không bao giờ nhận `error.code` hoặc `status` trực tiếp từ request rồi gửi lại. Trường lỗi phải được chọn bởi service policy.

### Khi cần thông tin field-level

```json
{
  "error": {
    "code": "VALIDATION_FAILED",
    "message": "Vui lòng kiểm tra các trường được đánh dấu.",
    "fields": [
      {"field": "quantity", "code": "OUT_OF_RANGE"},
      {"field": "shippingMethod", "code": "UNSUPPORTED_VALUE"}
    ],
    "requestId": "req_7b8c6a"
  }
}
```

Field names ở đây thuộc **schema do server duyệt**. Không gửi `rejectedValue`/`rawInput` vào response và không cho một JSON property lạ do user gửi tự xuất hiện trong danh sách field công khai.

## 5. HTML error page: đừng nối raw input thành markup

### Cách dễ mắc lỗi

```js
// KHÔNG AN TOÀN:
const raw = String(req.query.productId ?? "");
res.send('<h1>Không tìm thấy "' + raw + '"</h1>');
```

Ký tự quote trong code không làm browser xem `raw` là text. Nó vẫn là một phần của **HTML source**.

### Thiết kế tốt

```ejs
<h1>Không tìm thấy tài nguyên</h1>
<p>Vui lòng kiểm tra lại liên kết hoặc liên hệ hỗ trợ.</p>
<p>Mã yêu cầu: <%= requestId %></p>
```

Trong EJS, `<%= ... %>` escape HTML ở text context; `<%- ... %>` render raw HTML, không phù hợp với dữ liệu không tin cậy. `requestId` phải do server quản lý, giới hạn định dạng và không chứa nội dung user.

Nếu không thực sự cần hiển thị ID user đã nhập, **đừng đưa nó vào HTML**. Đây là cách đơn giản hơn việc thử đoán tất cả escape sequences.

### Error page của proxy cũng cần rà soát

Một reverse proxy, WAF, API gateway hoặc framework có thể tự sinh trang 404/500 và phản chiếu URL path. Hãy kiểm thử không chỉ trang do application tự dựng mà cả **lỗi phát sinh trước controller**.

## 6. JSON đúng MIME chưa đủ nếu giao diện dùng sai sink

Trả JSON qua serializer giúp giữ cấu trúc response, nhưng JSON string vẫn có thể bị parse như HTML ở phía browser.

```js
// KHÔNG NÊN:
const payload = await response.json();
errorBox.innerHTML = payload.error.message;
```

Nếu `message` bao gồm dữ liệu từ caller/upstream, DOM có thể xuất hiện element ngoài ý định.

### Dùng mã lỗi công khai và text sink

```js
const ERROR_LABELS = Object.freeze({
  INVALID_REQUEST: "Dữ liệu gửi lên không hợp lệ.",
  NOT_FOUND: "Không tìm thấy tài nguyên.",
  INTERNAL_ERROR: "Đã xảy ra lỗi hệ thống.",
});

function renderError(target, body) {
  const code = body?.error?.code;

  const label =
    typeof code === "string" &&
    Object.hasOwn(ERROR_LABELS, code)
      ? ERROR_LABELS[code]
      : ERROR_LABELS.INTERNAL_ERROR;

  target.textContent = label;
}
```

`textContent` không dùng HTML parser. Không cần HTML-encode label hoặc input trước khi gán `textContent`, vì pre-encoding có thể khiến user nhìn thấy `&lt;` thay vì ký tự `<`.

### Response headers

Dùng `Content-Type: application/json` khi trả JSON và cân nhắc `X-Content-Type-Options: nosniff` ở browser-facing API. **Đúng content type không thay thế an toàn của DOM sink** khi UI tự dựng HTML từ JSON.

## 7. Validation libraries cũng có thể phản chiếu input

Framework validator có thể cung cấp object lỗi chứa:

- `rejectedValue` hoặc `input`.
- `field` hoặc `property`.
- `instancePath`, `dataPath`.
- Raw enum value, regex pattern hoặc typed values.
- `message` do thư viện tạo, đôi khi có cả value client nhập.

Không serialize nguyên validator error object ra client:

```js
// KHÔNG NÊN:
res.status(400).json({
  errors: validator.errors,
  input: req.body,
});
```

Điều này vừa phản chiếu dữ liệu gây XSS ở consumer, vừa lộ PII/secrets và có thể mở rộng error response theo body size.

### Mapper dùng allowlist

```js
const ALLOWED_FIELDS = new Set([
  "email",
  "quantity",
  "shippingMethod",
]);

const ALLOWED_REASONS = new Set([
  "REQUIRED",
  "INVALID_TYPE",
  "OUT_OF_RANGE",
  "UNSUPPORTED_VALUE",
]);

function publicIssues(internalIssues) {
  const output = [];

  for (const issue of internalIssues.slice(0, 8)) {
    const field =
      typeof issue.field === "string" &&
      ALLOWED_FIELDS.has(issue.field)
        ? issue.field
        : null;

    const code =
      typeof issue.code === "string" &&
      ALLOWED_REASONS.has(issue.code)
        ? issue.code
        : "INVALID_FIELD";

    output.push({ field, code });
  }

  return output;
}
```

**Tên field không luôn là dữ liệu trusted.** Ví dụ validator báo unknown additional property có thể trích **property name do client tự tạo**. Một JSON pointer path có thể chứa key do user điều khiển; nếu dùng như text công khai, phải chọn từ schema registry hoặc trả mã chung.

Giới hạn số lỗi và kích thước response để tránh flood/error amplification.

## 8. Node.js/Express: một error boundary có public contract

Ví dụ này sử dụng Express. Trong ứng dụng thật, cần kiểm tra version middleware, body parser, proxy và các exception xảy ra trước route.

```js
import crypto from "node:crypto";
import express from "express";

const app = express();

const ERROR_POLICY = Object.freeze({
  INVALID_REQUEST: {
    status: 400,
    message: "Dữ liệu gửi lên không hợp lệ.",
  },
  NOT_FOUND: {
    status: 404,
    message: "Không tìm thấy tài nguyên.",
  },
  INTERNAL_ERROR: {
    status: 500,
    message: "Đã xảy ra lỗi hệ thống.",
  },
});

class AppError extends Error {
  constructor(code) {
    super(code);
    this.code = code;
  }
}

app.disable("x-powered-by");

app.use((req, res, next) => {
  const requestId = crypto.randomUUID();
  res.locals.requestId = requestId;
  res.set("X-Request-ID", requestId);
  res.set("X-Content-Type-Options", "nosniff");
  next();
});

app.use(express.json({
  type: "application/json",
  strict: true,
  limit: "16kb",
}));

app.post("/api/search", (req, res, next) => {
  try {
    const query = req.body?.query;
    if (typeof query !== "string" ||
        query.length < 1 ||
        query.length > 120) {
      throw new AppError("INVALID_REQUEST");
    }

    // API thật còn phải kiểm tra quyền,
    // dùng query binding và giới hạn kết quả.
    res.json({ data: [], requestId: res.locals.requestId });
  } catch (error) {
    next(error);
  }
});

app.use((error, req, res, next) => {
  let code = "INTERNAL_ERROR";

  if (error instanceof AppError &&
      Object.hasOwn(ERROR_POLICY, error.code)) {
    code = error.code;
  } else if (
    error?.type === "entity.parse.failed" ||
    error?.type === "entity.too.large"
  ) {
    code = "INVALID_REQUEST";
  }

  const policy = ERROR_POLICY[code];

  // Chỉ metadata có giới hạn; không gửi/log raw body
  // hoặc error.stack trong response này.
  console.warn(JSON.stringify({
    event: "api_error",
    code,
    requestId: res.locals.requestId,
  }));

  if (res.headersSent) {
    return next(error);
  }

  return res.status(policy.status).json({
    error: {
      code,
      message: policy.message,
      requestId: res.locals.requestId,
    },
  });
});

export default app;
```

### Giải thích

1. `X-Request-ID` do server tạo; không echo header tự khai.
2. Error code chỉ lấy từ object do code tạo và allowlist.
3. Body parser error được chuyển thành public message cố định.
4. Response dùng JSON serializer và không chứa raw `error.message`, SQL hoặc stack.
5. `entity.too.large` được đơn giản hóa thành 400; production thường nên map 413 theo contract.
6. `express.json` không giải quyết mọi HTTP framing/encoding/duplicate-key policy; cần bổ sung ở boundary.
7. Mã này xử lý synchronous handler; Express 4 có thể cần async wrapper cho rejected promises, trong khi Express 5 có hỗ trợ tự động tốt hơn.
8. `headersSent` nghĩa response đã gửi một phần; không được cố ghi JSON response thứ hai.
9. Rate limit, authentication, CSRF khi dùng cookie, rollback, timeout và observability vẫn phải được cấu hình riêng.

**Không dùng `err.message` để tạo body** kể cả khi nghĩ exception chỉ do framework phát ra. Message có thể bao gồm input do caller kiểm soát.

## 9. Python/FastAPI: không trả nguyên validation exception

FastAPI/Pydantic có thể sinh thông tin lỗi chi tiết chứa input, field paths và internal values. Dùng exception handler công khai để giữ response contract ổn định.

```python
import secrets
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

app = FastAPI()

class SearchBody(BaseModel):
    query: str = Field(min_length=1, max_length=120)

@app.middleware("http")
async def request_context(request: Request, call_next):
    request.state.request_id = secrets.token_hex(16)
    response = await call_next(request)
    response.headers["X-Request-ID"] = (
        request.state.request_id
    )
    return response

@app.exception_handler(RequestValidationError)
async def invalid_request(
    request: Request,
    exc: RequestValidationError,
):
    request_id = getattr(
        request.state, "request_id", "unavailable"
    )
    # Không trả exc.errors(), exc.body hoặc repr(exc).
    return JSONResponse(
        status_code=422,
        content={
            "error": {
                "code": "VALIDATION_FAILED",
                "message": "Dữ liệu gửi lên không hợp lệ.",
                "requestId": request_id,
            }
        },
    )

@app.post("/search")
async def search(payload: SearchBody):
    return {"data": []}
```

**Giới hạn:**

- Cần cấu hình Pydantic strict types/extra fields khi contract yêu cầu; một số version có coercion mặc định.
- Những lỗi ngoài `RequestValidationError` cần mapping riêng, ví dụ DB, timeout, auth và unexpected exception.
- Không bật public debug traceback trong production.
- Request ID trong distributed tracing có thể dùng trace context được validate; không in nguyên header user.
- Exception handler chỉ kiểm soát lỗi do app nhận được; gateway/proxy có error pages riêng.
- Khi lỗi request có chứa secret, **cả logs** cũng phải tránh dump `exc.body`.

## 10. Java/Spring: tách rejectedValue và public response

Các exception như `MethodArgumentNotValidException` và `HttpMessageNotReadableException` có thể chứa nhiều details từ request hoặc parser. Không trả toàn bộ exception object.

```java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

record ApiError(
    String code,
    String message,
    String requestId
) {}

record ErrorEnvelope(ApiError error) {}

@RestControllerAdvice
public class ErrorAdvice {
    private String requestId(HttpServletRequest request) {
        Object value = request.getAttribute("requestId");
        return value instanceof String
            ? (String) value : "unavailable";
    }

    @ExceptionHandler({
        MethodArgumentNotValidException.class,
        HttpMessageNotReadableException.class
    })
    public ResponseEntity<ErrorEnvelope> invalid(
            HttpServletRequest request) {
        return ResponseEntity.badRequest().body(
            new ErrorEnvelope(new ApiError(
                "INVALID_REQUEST",
                "Dữ liệu gửi lên không hợp lệ.",
                requestId(request)
            ))
        );
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<ErrorEnvelope> unexpected(
            HttpServletRequest request) {
        // Log nội bộ có redaction ở tầng khác.
        return ResponseEntity.status(
            HttpStatus.INTERNAL_SERVER_ERROR
        ).body(
            new ErrorEnvelope(new ApiError(
                "INTERNAL_ERROR",
                "Đã xảy ra lỗi hệ thống.",
                requestId(request)
            ))
        );
    }
}
```

Các record được để package-private nhằm minh họa cùng file với một public class. Trong dự án thật, có thể tách source files và viết handlers cho authentication/authorization/conflict/rate limit. Request ID phải do trusted filter gán.

**Không trả `getRejectedValue()`, `getBindingResult()`, `getMessage()` hoặc `stackTrace` ra client**. Khi dùng `ProblemDetail`/Spring error attributes, phải kiểm tra các field `detail`, `instance` và các tùy chọn include-message/stacktrace.

## 11. Database errors: tránh echo SQL source, parameters và schema

Một SQL exception có thể chứa SQLSTATE, câu query, bảng/cột và driver-specific detail. Một response như sau không phù hợp:

```js
// KHÔNG AN TOÀN:
catch (error) {
  res.status(500).json({
    message: error.message,
    sql,
    params,
  });
}
```

Nó có thể làm lộ cấu trúc database, tenant IDs, email, token hoặc những giá trị do user gửi. **Che lỗi không sửa SQL injection**: query vẫn phải được parameterize, identifier/operator được allowlist và resource được phân quyền.

### Mapping nội bộ

```js
try {
  return await db.query(
    "SELECT id FROM orders WHERE tenant_id = $1 AND id = $2",
    [trustedTenantId, validatedOrderId]
  );
} catch (error) {
  logger.error({
    event: "db_query_failed",
    operation: "find_order",
    requestId,
    dbCode: normalizedDbCode(error),
  });

  throw new AppError("INTERNAL_ERROR");
}
```

`normalizedDbCode` là helper do ứng dụng định nghĩa để lấy **mã lỗi theo allowlist**; không truyền raw error message vào log/public response. `AppError` là class thuộc policy của ứng dụng, không phải kiểu client có thể tự gửi.

### NoSQL và các backend khác

Tương tự, không gửi raw MongoDB filter/aggregation pipeline, LDAP filter, XPath expression, template source hay command arguments trong error response. Nếu chính input không hợp lệ có cú pháp giống lệnh, echo nó sang UI/log không an toàn có thể tạo **injection thứ cấp**.

## 12. OS process stderr, terminal và tool errors

Một process có thể ghi lỗi vào `stderr`, gồm filename, path, control characters hoặc thông tin cấu hình.

```js
// KHÔNG NÊN:
res.type("html").send("<pre>" + processStderr + "</pre>");
```

Dù được đặt trong `<pre>`, browser **vẫn parse HTML**. Với CLI, terminal còn diễn giải ANSI escape/control sequences. Nếu muốn hiển thị text trong UI, dùng `textContent`/autoescape; nếu cần lưu diagnostics, dùng structured logging với redaction và length limit.

**Đối với OS command injection**, phòng vệ chính là executable cố định, argument array và không dùng shell khi không cần. Không có lý do dùng HTML encoding như “shell sanitizer”.

## 13. HTTP header injection và redirect qua error response

Error handlers đôi khi gửi:

```js
// KHÔNG NÊN:
res.set("X-Error-Reason", req.query.reason);
res.redirect(req.query.returnTo);
```

Nhiều HTTP frameworks hiện đại chặn newline trong header values, nhưng như vậy **chưa bảo đảm** redirect target, file name, scheme và origin an toàn.

### Chính sách

- Dùng error code ngắn do server chọn thay vì raw error reason trong headers.
- `X-Request-ID` cần giới hạn ký tự/độ dài hoặc do server tạo.
- `Location` chỉ dùng route đích được duyệt; không cho raw URL tùy ý.
- `Content-Disposition` dùng API thư viện có escaping/quoting theo HTTP header standards.
- Không để raw user input quyết định `Set-Cookie`, `WWW-Authenticate` hoặc cache/security headers.
- Kiểm tra proxy/gateway có đồng nhất parsing và không phản chiếu raw URL vào error pages.

### Route enum cho nút quay lại

```js
const RETURN_ROUTES = Object.freeze({
  home: "/",
  products: "/products",
  help: "/help",
});

function approvedReturnPath(choice) {
  return typeof choice === "string" &&
    Object.hasOwn(RETURN_ROUTES, choice)
      ? RETURN_ROUTES[choice]
      : RETURN_ROUTES.home;
}

res.redirect(303, approvedReturnPath(req.query.returnTo));
```

Cách này tốt hơn việc chỉ kiểm tra `rawUrl.startsWith("/")`, vì `//external-host` có thể được browser hiểu là URL có host khác.

## 14. Không biến lỗi xác thực thành account enumeration

Thông điệp lỗi có thể làm lộ **record hoặc account có tồn tại**, dù không hề chứa HTML:

```text
"Email này đã đăng ký nhưng password sai."
"Invoice inv_123 thuộc tenant B."
"API token hợp lệ nhưng thiếu scope để đọc project secret."
```

Một attacker có thể thử nhiều identifiers để suy ra dữ liệu không thuộc quyền.

### Thiết kế tốt hơn

- Login failure dùng thông điệp chung, không phân biệt username không tồn tại với password sai khi threat model yêu cầu.
- Với record ngoài quyền, có thể trả 404 để che giấu tồn tại, tùy API policy.
- Không trả resource owner/tenant ID trong lỗi trái quyền.
- Kiểm soát timing/caching nếu có yêu cầu chống account enumeration cao.
- Giới hạn rate cho các endpoint login/reset/search enumeration.
- **Authorization ở service/data layer** vẫn là ranh giới bắt buộc; giấu message không sửa IDOR/BOLA.

## 15. Structured logging và log injection

Một hệ thống tránh echo ở HTTP nhưng ghi:

```js
// KHÔNG NÊN:
logger.warn("Invalid query: " + rawQuery);
```

Raw query có thể chứa newline/control chars, khiến log file trông như có sự kiện khác; khi đưa vào HTML log dashboard có thể phát sinh stored XSS.

### Dữ liệu nên log

```js
logger.warn({
  event: "request_rejected",
  code: "INVALID_QUERY",
  requestId,
  route: "/search",
  inputLength: typeof rawQuery === "string"
    ? rawQuery.length
    : null,
});
```

Quy tắc:

1. Event, route và code nên đến từ registry trusted.
2. Không dump `req.body`, headers, cookies, tokens hoặc raw query string.
3. Field nội bộ phải có length limits và cơ chế redaction.
4. Rate limit/sampling để tránh log flooding khi nhiều request sai.
5. Nếu log viewer render HTML, mọi field text vẫn phải được **encode theo HTML text context**.
6. Khi export log thành CSV, còn cần formula-injection policy.
7. Đừng dùng raw user data làm metrics labels gây cardinality explosion.

**Structured logging giảm rủi ro, không tự làm mọi downstream viewer an toàn.**

## 16. Stored error data và second-order injection

Một error message có thể được lưu trong database để hỗ trợ điều tra, sau đó xuất hiện trên trang admin:

```text
Input không tin cậy
  -> validation failure
  -> error record trong DB
  -> admin support dashboard
  -> HTML/JS rendering
```

Nếu dashboard dùng `innerHTML` để hiển thị raw payload, vấn đề là **stored XSS** dù API response ban đầu chỉ trả một code an toàn.

### Các bước kiểm tra

- Error records có chứa raw payload, filename, URL, SQL, token hoặc PII không?
- Ai có quyền đọc chúng? Có retention và encryption phù hợp không?
- Admin UI có render text thay vì raw HTML không?
- Search/filter trên log có dùng SQL parameters hoặc typed query API không?
- CSV/PDF/email exports có bảo vệ theo sink riêng không?
- Lỗi có thể bị dùng lại làm template source hoặc prompt instruction không?

**Dữ liệu đọc từ DB không tự trở thành trusted nếu nguồn của nó là user input.**

## 17. Email, CSV, PDF và các bối cảnh thứ cấp

| Consumer | Ví dụ lỗi | Phòng vệ |
| --- | --- | --- |
| HTML email | Tên tệp/user string thành HTML | Template autoescape + URL policy |
| Plain-text email | Secret/PII trong message | Redaction/không echo |
| PDF renderer từ HTML | Raw input thành markup/script/URL | Template trusted, isolation, sanitizer khi cần |
| CSV | Dòng lỗi được xuất thành cell | CSV quoting + formula policy |
| Excel | Chuỗi giống công thức | Typed text cells/escape theo consumer |
| Chat/notification | Input chứa mention/link/markup | Format API và escaping theo nền tảng |
| CLI terminal | ANSI escape/control characters | Neutralize terminal control + bounded output |
| Admin dashboard | Stored raw exception | DOM text binding và authorization |

**HTML escaping không phải CSV escaping**, URL encoding không thay xác minh origin, JSON serialization không ngăn DOM XSS nếu consumer dùng `innerHTML`.

## 18. GraphQL error formatter: không expose originalError

GraphQL response thường có `data` và `errors`:

```json
{
  "data": null,
  "errors": [
    {
      "message": "Không thể xử lý yêu cầu.",
      "extensions": {
        "code": "INTERNAL_ERROR"
      }
    }
  ]
}
```

Một số framework/plug-in có thể thêm `originalError`, stack, exception details, variable values hoặc resolver path. Cần:

- Map error category sang `extensions.code` cố định.
- Không gửi stacktrace, SQL source, connection string hay raw variables.
- Không spread `extensions` lấy từ user/upstream.
- Chỉ expose field/path khi không vi phạm quyền.
- Giới hạn error count và request/query complexity.
- Test cả lỗi validate GraphQL document và lỗi runtime trong nested resolver.

**HTTP status 200 không đồng nghĩa operation không có lỗi**; cả client và monitoring phải đọc GraphQL error contract.

## 19. AI agent và prompt injection qua error message

Nếu một AI agent dùng raw `exception.message` hoặc stderr của tool như **chỉ thị có quyền**, một chuỗi do user/third-party kiểm soát có thể chứa các mệnh lệnh giả.

### Ranh giới đúng

- Trả **structured code, operation và bounded diagnostics**.
- Dữ liệu từ website, log hoặc user **không trở thành system/developer instruction**.
- Không tự thực thi lệnh, sửa quyền hoặc lấy secret chỉ vì một error message bảo như vậy.
- Nếu agent cần trích dẫn nội dung lỗi, coi nó là **evidence** với độ tin cậy thấp.
- Các hành động gây tác động cần authorization, allowlist và approval theo chính sách.

**HTML escaping không giải quyết prompt injection.** Vấn đề là trust level của instruction, không chỉ việc có dấu `<` hay ký tự quote.

## 20. Khi thật sự cần hiển thị giá trị vừa nhập

UX đôi khi cần chỉ rõ giá trị sai. Có ba cách:

### Cách A — Giữ form state

Server chỉ trả `VALIDATION_FAILED`; client giữ giá trị trong form input control và hiển thị error label bằng text binding:

```js
errorNode.textContent = "Mã đơn hàng không hợp lệ.";
orderInput.setAttribute("aria-invalid", "true");
```

Không cần backend gửi rejected value lần hai.

### Cách B — Dùng schema-defined option label

Nếu field là enum như `shippingMethod`, hiển thị tên của các lựa chọn hợp lệ do app quản lý, không phải raw unknown value.

### Cách C — Bản xem trước dạng text và có giới hạn

```js
function showPreview(target, rawValue) {
  if (typeof rawValue !== "string") {
    target.textContent = "Giá trị không hợp lệ.";
    return;
  }

  const preview = Array.from(rawValue)
    .slice(0, 40)
    .join("");

  target.textContent = `Giá trị không hợp lệ: ${preview}`;
}
```

Ví dụ này giữ text không thành HTML, **nhưng không tự giải quyết privacy**. Không dùng cho password/OTP/token/PII hoặc vùng log có quyền truy cập rộng. Unicode bidi/control và nhầm lẫn thị giác có thể cần thêm presentation policy.

## 21. CSP, Trusted Types và cấu hình production

Các biện pháp browser-level có thể giúp giảm tác động khi có sai sót:

- **CSP** hạn chế nguồn script và inline execution theo policy; không sửa việc phản chiếu dữ liệu trái quyền.
- **Trusted Types** có thể giới hạn raw strings ở một số DOM XSS sinks trong browser hỗ trợ.
- **X-Content-Type-Options: nosniff** giảm một số tình huống MIME confusion.
- **Debug disabled** ngăn framework tự trả stacktrace/interactive debugger công khai.
- **Cache-Control** thích hợp giúp tránh cache một số error responses có thông tin nhạy cảm.
- **Rate limit** giảm flood errors và log/resource exhaustion.

**Đừng “sửa” trang lỗi bằng cách thêm `unsafe-inline`/`unsafe-eval` vào CSP** hoặc tạo Trusted Types identity policy trả mọi raw string. Ưu tiên safe sinks và templates cố định.

## 22. Timeout, rollback và retry trong đường lỗi

Một lỗi không chỉ là nội dung response; nó còn ảnh hưởng tính nhất quán dữ liệu.

- Nếu validation thất bại, không thực hiện side effect.
- Nếu query/mutation trong transaction lỗi, rollback theo semantics engine.
- Nếu connection hỏng hoặc transaction state không rõ, không tái sử dụng tùy tiện.
- Nếu timeout xảy ra **sau khi server đã commit**, client có thể không biết chắc outcome.
- Với non-idempotent mutation, dùng idempotency key/status lookup và retry policy có kiểm soát.
- Không để error response nói “chắc chắn không lưu gì” khi chưa xác minh.
- Lỗi deterministic như malformed input thường không nên retry vô hạn ở worker/queue.
- Internal diagnostics vẫn phải được giữ có kiểm soát, không copy sang public message.

“Không echo input” là một phần của **error handling toàn diện**, không phải lý do giấu tình trạng transaction hoặc lỗi vận hành.

## 23. Ma trận kiểm thử theo loại injection và đầu ra

| Kịch bản | Điều cần assert |
| --- | --- |
| Query string chứa text giống HTML tag | Không thành HTML source ở error page |
| Request JSON sai cú pháp | Không phản chiếu raw body hoặc parser stack |
| Field JSON thừa với tên lạ | Không echo property name không được duyệt |
| Rejected value chứa dấu quote/newline | Không làm hỏng HTML/header/log structure |
| Form input chứa `<` hoặc `&` hợp lệ | Không bị từ chối oan nếu contract cho phép |
| API trả JSON rồi UI render | DOM không có tag/handler mới |
| Raw `returnTo` là URL ngoài | Redirect dùng trusted route |
| Client gửi request ID quá dài | Server tạo/validate ID, không echo raw |
| DB query lỗi | Không có SQL/params/DSN trong response |
| NoSQL filter error | Không trả raw operator object |
| OS command stderr | Không phản chiếu file path/control |
| 401 login khác account | Không xác nhận account có tồn tại |
| 403/404 cross-tenant | Không lộ owner/record identifiers |
| GraphQL nested error | Không có originalError/stack/secret |
| Email báo lỗi | HTML template escape đúng context |
| CSV log export | Formula policy hoạt động |
| Log newline injection | Viewer không hiển thị bản ghi giả |
| Support dashboard | Stored error là text, không là HTML |
| Timeout/mutation | Response không khẳng định sai về commit |
| Prompt injection trong raw error | AI agent không nhận làm chỉ thị có quyền |
| Flood malformed input | Bounded error size/log/rate |
| Version upgrade | Serializer/error formatter không đổi policy |

Một test chỉ assert HTTP status `400` là **chưa đủ**. Phải kiểm tra response body, headers, DOM consumer, logging và side effects theo use case.

## 24. Vitest + Supertest: response không echo input

Với Express app ở mục 8:

```js
import { describe, expect, it } from "vitest";
import request from "supertest";
import app from "./app.js";

describe("error response contract", () => {
  it("không phản chiếu input sai", async () => {
    const raw = "<img src=x onerror=example()>";
    const response = await request(app)
      .post("/api/search")
      .send({ query: raw.repeat(10) })
      .expect(400);

    expect(response.headers["content-type"])
      .toMatch(/application\/json/);
    expect(response.body.error.code)
      .toBe("INVALID_REQUEST");
    expect(JSON.stringify(response.body))
      .not.toContain(raw);
    expect(JSON.stringify(response.body))
      .not.toContain("onerror");
    expect(response.body.error.requestId)
      .toMatch(/^[0-9a-f-]{36}$/);
  });

  it("không echo JSON parser diagnostic", async () => {
    const response = await request(app)
      .post("/api/search")
      .set("Content-Type", "application/json")
      .send('{"query":')
      .expect(400);

    expect(response.body.error.code)
      .toBe("INVALID_REQUEST");
    expect(JSON.stringify(response.body))
      .not.toContain("SyntaxError");
    expect(JSON.stringify(response.body))
      .not.toContain('{"query":');
  });

  it("tạo requestId phía server", async () => {
    const clientId = "caller-chosen-id";
    const response = await request(app)
      .post("/api/search")
      .set("X-Request-ID", clientId)
      .send({ query: "" })
      .expect(400);

    expect(response.headers["x-request-id"])
      .not.toBe(clientId);
    expect(response.body.error.requestId)
      .not.toBe(clientId);
  });
});
```

Test này chỉ bao phủ một vài đường lỗi của Express. Phải bổ sung 404, auth, timeout, GraphQL, gateway, storage và mọi error mapping thực tế. **Chưa chạy tests trong Step 4**.

## 25. Vitest + DOM: kiểm tra sink cuối

Khi UI nhận error message từ API, kiểm tra DOM structure thay vì chỉ gọi một hàm escape và so kết quả.

```js
import { describe, expect, it } from "vitest";

describe("safe error renderer", () => {
  it("không tạo element từ raw text", () => {
    const target = document.createElement("div");
    const raw = "<img src=x onerror=example()>";

    target.textContent = raw;

    expect(target.querySelector("img")).toBeNull();
    expect(target.textContent).toBe(raw);
  });

  it("không tin error code từ response", () => {
    const target = document.createElement("div");

    renderError(target, {
      error: {
        code: "<strong>unknown</strong>",
        message: "<img src=x>",
      },
    });

    expect(target.querySelector("img")).toBeNull();
    expect(target.querySelector("strong")).toBeNull();
    expect(target.textContent)
      .toBe("Đã xảy ra lỗi hệ thống.");
  });
});
```

Ví dụ giả định `renderError` được export từ module UI, và Vitest có môi trường DOM như `jsdom`. Một browser E2E test còn phải xác minh server-side rendering, hydration, error pages của reverse proxy, navigation và CSP behavior.

## 26. Regression tests liên tầng và vận hành

Một luồng test đầy đủ nên gửi cùng fixture qua:

1. **API gateway/proxy**: lỗi body/header/path không được phản chiếu raw.
2. **Backend**: validation errors, DB errors và unexpected exceptions được map đúng.
3. **Frontend**: text binding không tạo HTML/JS nodes.
4. **Admin UI**: stored error details vẫn là untrusted data.
5. **Logs/SIEM/CSV**: redaction, control-char handling và formula policy.
6. **Queues/workers**: malformed events không retry vô hạn hoặc tạo side effects sai.
7. **GraphQL**: error formatter không lộ `originalError`.
8. **Auth**: login/IDOR tests không leak record existence.
9. **Version upgrade**: exception serialization không tự mở trường mới.
10. **Monitoring**: metrics theo error code, request ID và bounded cardinality.

### Telemetry nên theo dõi

- Rejection rate theo operation/code.
- Số unexpected exceptions và tỉ lệ response 500.
- Error response size bất thường.
- Log volume và lỗi redaction.
- Query/tenant scope của những lỗi quyền.
- CSP violations có thể liên quan DOM sink.
- Retry amplification và DLQ growth.
- Các trường hợp error response chứa pattern nghi ngờ **trong test fixtures**, không lưu raw production secrets.

Đừng tự log tất cả malformed request bodies để tìm dấu hiệu tấn công; việc đó có thể tạo một kho payload chứa bí mật và rủi ro second-order injection.

## 27. Xử lý sự cố khi đã phát hiện echo nguy hiểm

1. Xác định sink: HTML response, JSON→`innerHTML`, header, URL, log, email hay AI prompt.
2. Dùng **public error code/message cố định** để chặn phản chiếu ngay.
3. Tìm các error paths tương tự: 400, 401, 403, 404, 422, 500, proxy, framework debug.
4. Kiểm tra đã lưu payload trong support tools/logs/admin dashboard chưa.
5. Đánh giá rò token/credentials/PII/SQL và rotation/revoke theo quy trình nếu có.
6. Kiểm tra authorization/resource enumeration, không chỉ output encoding.
7. Thêm integration tests với dữ liệu giả chứa markup-looking text/newline/headers.
8. Kiểm tra content type, CSP, Trusted Types và lỗi do browser parser.
9. Giới hạn error logs và response sizes để tránh DoS.
10. Đối chiếu framework version/proxy behavior sau vá lỗi.

Không cần đưa raw payload chứa secret vào issue tracker. Dùng request ID và test fixture giả lập trong môi trường được phép.

## 28. Những hiểu lầm thường gặp

- **“Trang lỗi HTTP 400 không thể có XSS.”** Browser vẫn parse response HTML.
- **“JSON serializer chống mọi XSS.”** UI có thể đưa JSON string vào `innerHTML`.
- **“Một hàm HTML escape là đủ.”** URL, JS, CSS, header, log và CSV khác grammar.
- **“Mọi error.message do server sinh nên trusted.”** Message có thể chứa user input, SQL hoặc upstream data.
- **“Validation library đã escape lỗi.”** `rejectedValue`/property names có thể do client tạo.
- **“Ẩn stack trace là đủ.”** Raw value/headers/PII vẫn có thể leak.
- **“CSP hoặc Trusted Types thay output encoding.”** Chúng chỉ bổ sung, không thay safe sinks.
- **“textContent cần HTML escape trước.”** Pre-escape thường làm sai dữ liệu hiển thị.
- **“HTTP header framework chặn newline nên raw URL an toàn.”** Open redirect và semantics vẫn cần policy.
- **“Request ID từ client luôn có thể echo.”** Phải validate nguồn/format hoặc tạo từ server.
- **“Error page của proxy không thuộc trách nhiệm ứng dụng.”** Vẫn là user-facing response.
- **“Stored error từ DB là trusted.”** Có thể tạo stored XSS ở admin dashboard.
- **“GraphQL HTTP 200 nghĩa là không có lỗi.”** `errors` vẫn có thể tồn tại.
- **“Read-only error logging không thể gây injection.”** Log viewer và export có thể diễn giải markup/formulas.
- **“Không echo nghĩa không có diagnostics.”** Internal telemetry vẫn cần, có redaction.
- **“Chỉ test HTTP status là đủ.”** Phải test body, headers, DOM, log và side effects.
- **“Giấu lỗi SQL nghĩa đã chặn SQL injection.”** Query binding/authorization vẫn cần riêng.
- **“Timeout nghĩa mutation chưa commit.”** Outcome có thể không chắc.
- **“Prompt injection là lỗi HTML escaping.”** Đó là vấn đề data/instruction boundary.

## 29. Checklist code review: Không echo input nguy hiểm

1. Mọi error endpoint có **public code/message cố định** không?
2. Có tránh gửi raw query/path/body/header, parser message và exception stack không?
3. Validation errors có được map theo schema field/reason allowlist không?
4. Có giới hạn số errors và kích thước response không?
5. HTML error templates có autoescape và không dùng raw helper cho user input không?
6. JSON API có serializer và `Content-Type` phù hợp không?
7. Frontend có dùng `textContent`/text binding thay `innerHTML` cho error messages không?
8. Error UI có tránh eval, inline event handlers và dynamic template source không?
9. Request ID có trusted source và format/length policy không?
10. Redirect/returnTo có route/URL allowlist không?
11. HTTP headers/download filenames có serialization đúng grammar, không ghép raw string không?
12. DB errors có tránh lộ SQL source/params/credentials/schema không?
13. Process stderr, upstream response và NoSQL diagnostics có được phân loại trước khi public không?
14. Lỗi xác thực có tránh account/resource enumeration không?
15. Authorization theo user/tenant/object có độc lập với error message không?
16. GraphQL `errors/extensions` có mask originalError/stack/variables không?
17. Structured logs có redaction secrets/PII và bounded fields không?
18. Log viewer/email/PDF/CSV/CLI có bảo vệ theo **context riêng** không?
19. Stored error data có được coi là untrusted tại mọi lần hiển thị lại không?
20. Error text đi vào AI agents có giữ vai trò data, không là instruction/tool command không?
21. Mutations có rollback, cleanup, idempotency và retry policy không?
22. Framework debug/error overlays có tắt hoặc kiểm soát ở production không?
23. CSP, Trusted Types, MIME/no-sniff, cache policy có được dùng như lớp bổ sung không?
24. Negative tests có input giống HTML, quotes, Unicode, newline, long values và secret markers không?
25. Tests có assert không echo raw data/SQL/stack/token, không chỉ mã HTTP không?
26. Browser integration có kiểm tra DOM tree, navigation và error rendering không?
27. Multi-tenant tests có kiểm tra không lộ owner/existence ngoài quyền không?
28. Sau upgrade framework/validator/proxy, có regression về public error contract không?
29. Có quy trình xử lý sự cố nếu error response hoặc logs đã lộ payload nhạy cảm không?

**Nguyên tắc cốt lõi:** **error handling cũng là một trust boundary**. Đừng phản chiếu input không tin cậy chỉ để có thông báo lỗi chi tiết. Hãy dùng **error code và public message được kiểm soát, field names từ schema allowlist, request ID đáng tin và chẩn đoán nội bộ có redaction**. Nếu thật sự cần hiển thị một giá trị, hãy xử lý bằng **API/encoding đúng sink**, và kiểm thử từ HTTP qua UI, logs, headers đến những nơi dữ liệu được sử dụng lại để bảo đảm không tạo thêm injection hoặc rò rỉ.
