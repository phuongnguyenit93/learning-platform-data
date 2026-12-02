# API error không lộ query

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao **API error response** không được tiết lộ raw SQL/NoSQL query, tên bảng/cột, schema nội bộ, connection strings, stack traces, thông tin tài khoản, bind parameter values hoặc dữ liệu nhạy cảm.
- Nhận biết các ranh giới **untrusted input → query builder/driver → exception → HTTP/JSON serializer → caller**, nơi thông tin chẩn đoán nội bộ có thể vô tình trở thành dữ liệu công khai.
- Thiết kế **public error contract** nhất quán với HTTP status, mã lỗi ổn định, thông báo an toàn, trường hợp lệ, `requestId` hoặc `traceId` và cơ chế hỗ trợ.
- Sử dụng **RFC 9457 Problem Details for HTTP APIs** khi phù hợp, đồng thời phân biệt nó với format lỗi GraphQL, gRPC và các API có envelope riêng.
- Tách **error logs/telemetry nội bộ** khỏi phản hồi cho client; kiểm soát redaction, sampling, thời gian lưu, phân quyền xem logs và trace attributes.
- Triển khai central error handling minh họa bằng Node.js/Express, Python/FastAPI, Java/Spring và GraphQL mà không lộ câu truy vấn từ database driver hoặc ORM.
- Phân biệt **safe validation errors**, **authentication/authorization errors**, **not found**, **conflict**, **rate limit** và **unexpected server failures**; tránh error-based enumeration.
- Kiểm thử JSON response, headers, debug modes, proxy/gateway, nested exception causes, logging và cả đường lỗi của GraphQL/mutation/background jobs.

Bài thuộc chương **API và JSON** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu injection khi dữ liệu không tin cậy bị diễn giải thành truy vấn, lệnh hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; phòng vệ gồm tham số hóa, output encoding, kiểm thử và kiểm soát theo context. Chủ đề này tập trung vào **khả năng tiết lộ thông tin qua API error**, không dạy cách che giấu lỗi để tiếp tục chạy truy vấn không an toàn. `SPECIAL_NOTE` của bài rỗng.

## 1. Tình huống mở đầu: câu query xuất hiện trong JSON error

Giả sử endpoint tra cứu đơn hàng:

~~~http
GET /api/orders/o_123
Authorization: Bearer [token]
~~~

Trong một đường lỗi, application có thể trả về:

~~~json
{
  "error": "DatabaseError",
  "message": "SQL failed: SELECT * FROM orders WHERE tenant_id = 't_1' AND order_id = 'o_123'",
  "stack": "Error: ... at OrderRepository.load (.../src/db/orders.js:42)",
  "databaseHost": "db-primary.internal"
}
~~~

**Đây là anti-pattern.** Dù câu lệnh SQL không chứa dữ liệu riêng trong ví dụ, nó tiết lộ cấu trúc bảng, naming, một phần logic lọc tenant, vị trí source code và topology hạ tầng. Nếu database driver đưa cả bound parameters vào exception, phản hồi có thể lộ PII, access tokens hoặc thông tin tài chính.

Một response an toàn hơn cho lỗi server không mong muốn:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
~~~

~~~json
{
  "type": "about:blank",
  "title": "Internal Server Error",
  "status": 500,
  "detail": "Không thể xử lý yêu cầu vào lúc này.",
  "requestId": "req_8f3c2a"
}
~~~

Server giữ **nội dung lỗi chi tiết trong hệ thống quan sát có quyền hạn phù hợp**, không chuyển nguyên exception object ra public JSON. `requestId` giúp đội vận hành tra cứu sự cố mà không cần công bố query hoặc stack.

**Ghi nhớ:** Khả năng hỗ trợ debug không đòi hỏi client phải được xem SQL/NoSQL query, trace hoặc thông tin kết nối.

## 2. Bản chất của lỗi lộ query

**Query disclosure via API error** xảy ra khi một API gửi về cho caller thông tin nội bộ của quá trình chuẩn bị, thực hiện hoặc xử lý truy vấn mà caller không cần biết hoặc không được phép biết.

Một luồng điển hình:

~~~mermaid
flowchart TD
  A["Request không tin cậy"] --> B["Validation / authorization"]
  B --> C["Repository / ORM / query builder"]
  C --> D["DB driver / datastore"]
  D --> E{"Có lỗi?"}
  E -->|"Không"| F["Response dữ liệu theo quyền"]
  E -->|"Có"| G["Exception + cause + query + parameters"]
  G --> H{"Error handling policy"}
  H -->|"Raw serialization"| I["Public JSON lộ query / secrets"]
  H -->|"Sanitized mapping"| J["Safe HTTP status + error code + requestId"]
  H --> K["Restricted structured telemetry"]
  K --> L["Support/debug theo requestId"]
~~~

Điểm đặc biệt là lỗi có thể phát sinh từ nhiều lớp: parser, resolver, ORM, driver, database, message broker hoặc service downstream. **Không chỉ có SQL syntax errors mới lộ query**; timeout, constraint violation, deadlock, permission denied, connection errors hay serialization failure đều có thể chứa thông tin nội bộ.

## 3. Những thông tin không nên xuất trong public error

| Dữ liệu trong exception/error | Rủi ro khi public | Cách xử lý |
| --- | --- | --- |
| SQL query text | Lộ bảng/cột/điều kiện lọc và backend syntax | Không trả; dùng public error code |
| NoSQL filter/aggregation | Lộ collection names, operators, internal query shape | Không trả raw pipeline |
| Bind parameter values | Có thể chứa PII, secrets, token, tenant ID | Không trả; redact trong logs |
| Connection string/DSN | Có thể chứa hostname, username, password | Không đưa vào response hoặc log không kiểm soát |
| Table/column/index names | Lộ schema nội bộ | Chuyển thành field name nghiệp vụ nếu cần |
| Stack trace/source path | Lộ code structure, versions và đường dẫn | Chỉ internal telemetry có kiểm quyền |
| ORM entity dump | Có thể chứa hidden fields, quan hệ tenant và dữ liệu khác | Không serialize entity/exception |
| Nested exception causes | Thường chứa raw query hoặc secrets ở `cause` | Không expose cause chain |
| Request headers | Authorization/Cookie/API keys | Không copy raw headers ra lỗi |
| Internal host/service address | Lộ topology/network | Dùng mã lỗi công khai |
| Driver/framework version | Hỗ trợ fingerprinting | Không trả debug metadata không cần |
| PII trong user input | Tạo lộ dữ liệu lần hai qua response/log | Redaction và data minimization |

**Nguyên tắc tối thiểu:** Client cần biết **yêu cầu có thành công không, có thể sửa gì và tham chiếu sự cố nào**, không cần xem cách backend xây query hoặc cấu hình hạ tầng.

## 4. API error là một sink thông tin

Trong các bài về injection, thường phân tích:

~~~text
Untrusted input → SQL/NoSQL query → Database
~~~

Nhưng với error disclosure cần xét thêm đường ngược:

~~~text
Untrusted input
   ↓
Query builder / execution
   ↓
Internal exception (SQL + params + stack)
   ↓
Global error handler / serializer
   ↓
HTTP JSON response tới caller
~~~

Thông tin query có thể là **metadata nhạy cảm**, dù câu SQL đã được parameterize an toàn.

Ba ranh giới độc lập:

1. **Query construction:** dữ liệu không tin cậy không được trở thành cú pháp SQL/NoSQL ngoài ý định.
2. **Authorization:** một query hợp lệ không được truy cập dữ liệu vượt quyền.
3. **Error output:** exception nội bộ không được chuyển nguyên vẹn qua HTTP/JSON ra bên ngoài.

Chặn lỗi lộ query **không sửa SQL injection** nếu code vẫn nối string; tham số hóa query **không tự ngăn ORM logger hoặc API handler tiết lộ query**.

## 5. Những lỗi có thể khiến câu query bị ghi vào exception

Các ví dụ phổ biến:

- SQL syntax error khi phát sinh câu truy vấn sai.
- Missing table/column do schema migration chưa đồng bộ.
- Unique constraint/foreign key/check constraint violation.
- Data type mismatch hoặc overflow.
- Timeout, deadlock, lock wait, transaction failure.
- Insufficient DB permissions.
- Malformed NoSQL filter, invalid aggregation stage, bad index.
- Driver/ORM wrapper có trường `sql`, `query`, `parameters`, `original`, `parent` hoặc `cause`.
- GraphQL resolver chuyển exception của repository vào `errors` hoặc `extensions`.
- Logging middleware serialize toàn bộ lỗi rồi dùng lại object đó làm response.

Một exception có thể có **nhiều lớp wrapper**, ví dụ application error → ORM error → driver error. Chỉ xóa `error.message` mà vẫn JSON serialize toàn bộ `error` không đảm bảo không lộ dữ liệu trong các properties lồng nhau.

## 6. Từ exception object đến JSON response: anti-pattern

Node.js/Express:

~~~js
// KHÔNG AN TOÀN: minh họa lỗi cần tránh.
app.get("/api/orders/:id", async (req, res) => {
  try {
    const order = await repo.findById(req.params.id);
    res.json(order);
  } catch (err) {
    res.status(500).json({
      error: err,
      message: err.message,
      stack: err.stack,
      cause: err.cause
    });
  }
});
~~~

Một số exception từ ORM/driver chứa tên câu truy vấn, parameters hoặc connection metadata. Tùy cách serializer xử lý properties, việc gửi `err` trực tiếp có thể lộ nhiều trường hơn dự kiến.

**Không dùng `res.json(err)` hoặc `JSON.stringify(error, Object.getOwnPropertyNames(error))` để debug ngay trong production response.** Cách liệt kê property names còn dễ đưa cả hidden/internal fields ra ngoài.

Giải pháp: một **central error boundary** trả đúng **public error DTO do code tạo**, không lấy arbitrary keys từ exception.

## 7. Safe public error contract gồm gì?

Một response lỗi công khai hữu ích thường có:

~~~json
{
  "code": "INTERNAL_ERROR",
  "message": "Không thể xử lý yêu cầu.",
  "requestId": "req_8f3c2a"
}
~~~

Hoặc dùng Problem Details (mục 12).

Các field có thể cân nhắc:

| Field | Mục đích | Quy tắc |
| --- | --- | --- |
| HTTP status | Phân loại lỗi giao thức | Dùng đúng ý nghĩa 4xx/5xx |
| `code` | Mã lỗi ổn định cho client | Hằng số server, không lấy driver code raw |
| `message`/`detail` | Giải thích an toàn, dễ hiểu | Không chứa query, stack hoặc secrets |
| `requestId` | Liên hệ incident và logs | Opaque, do server tạo |
| `fieldErrors` | Validation lỗi ở input fields | Chỉ field public trong contract |
| `retryAfter` | Hướng dẫn retry nếu thích hợp | Không tiết lộ backend timing/topology |
| `documentationUrl` | Tra tài liệu lỗi | URL đáng tin cậy do server sở hữu |

Tùy API, có thể cần `type`, `title`, `status`, `detail`, `instance` theo RFC 9457. **Không đưa exception class name hoặc error object gốc vào `details`** dưới danh nghĩa giúp debug.

## 8. Phân biệt lỗi client và lỗi server

Ví dụ phân loại:

| Tình huống | HTTP status thường phù hợp | Public message |
| --- | --- | --- |
| JSON syntax sai | `400 Bad Request` | "Nội dung JSON không hợp lệ." |
| Input không đúng schema | `400` hoặc `422` theo contract | "Dữ liệu yêu cầu không hợp lệ." |
| Không xác thực | `401 Unauthorized` | "Cần xác thực." |
| Đã xác thực nhưng không được phép | `403 Forbidden` hoặc `404` theo anti-enumeration policy | "Không có quyền thực hiện." |
| Resource không tồn tại | `404 Not Found` | "Không tìm thấy tài nguyên." |
| Conflict nghiệp vụ | `409 Conflict` | "Tài nguyên đang xung đột." |
| Quá nhiều yêu cầu | `429 Too Many Requests` | "Đã vượt giới hạn yêu cầu." |
| Lỗi nội bộ không mong muốn | `500 Internal Server Error` | "Không thể xử lý yêu cầu." |
| Phụ thuộc bên ngoài tạm lỗi | `502`/`503`/`504` theo kiến trúc | "Dịch vụ tạm thời không sẵn sàng." |

**Không phải mọi lỗi database đều phải trả `500`:** một unique constraint có thể được **chủ động ánh xạ** sang lỗi nghiệp vụ `409` nếu API biết rõ thao tác gì gây conflict, không phải lấy nguyên văn constraint message.

HTTP status phải phản ánh contract và chính sách retry; không cố phân loại bằng cách `message.includes("duplicate")` khi driver có cấu trúc error codes đáng tin hơn.

## 9. Thông báo lỗi không làm lộ query khác với “giấu tất cả”

Không nên trả mọi lỗi đều:

~~~json
{"error": "Something went wrong"}
~~~

kể cả khi user chỉ gửi email sai định dạng. Một error contract quá mơ hồ gây khó cho người dùng/client mà không cần thiết.

Ví dụ input validation an toàn:

~~~json
{
  "code": "VALIDATION_ERROR",
  "message": "Dữ liệu yêu cầu không hợp lệ.",
  "fieldErrors": [
    {"field": "email", "code": "INVALID_FORMAT"}
  ],
  "requestId": "req_8f3c2a"
}
~~~

Các điều kiện:

- `email` là **field công khai của request schema**, không phải tên cột `customers.email_normalized` hay raw ORM property path.
- Field error chỉ tiết lộ những thông tin mà caller được phép biết.
- Không đưa **giá trị input** chứa token/PII vào message theo mặc định.
- Không trả regex validator nội bộ, SQL constraints hoặc raw stack.
- Có thể cung cấp thông tin sửa lỗi chính xác nhưng ngôn ngữ phải phù hợp mức độ nhạy cảm.

**Chẩn đoán lỗi cho client** và **debug chi tiết cho người vận hành** là hai sản phẩm khác nhau.

## 10. Lỗi SQL: trước và sau khi làm sạch

Raw exception mang tính minh họa:

~~~text
DatabaseError:
  SQL: SELECT ... FROM payment_methods WHERE tenant_id = $1
  parameters: ["tenant-42"]
  constraint: payment_methods_owner_fk
  at PaymentRepository...
~~~

Không nên public:

~~~json
{
  "error": "payment_methods_owner_fk",
  "sql": "SELECT ... FROM payment_methods WHERE tenant_id = $1",
  "parameters": ["tenant-42"],
  "stack": "at PaymentRepository..."
}
~~~

Nếu endpoint thực hiện giao dịch mà DB lỗi không mong muốn, response chỉ cần:

~~~json
{
  "code": "INTERNAL_ERROR",
  "message": "Yêu cầu chưa thể hoàn tất. Vui lòng thử lại sau.",
  "requestId": "req_45e21d"
}
~~~

Log/trace nội bộ có thể giữ **error category, operation/repository name, DB vendor code đã allowlist, latency và requestId**, nhưng không cần ghi full SQL hoặc bind values vào mọi log. Khi cần query performance analysis, có thể lưu **query template/fingerprint** và metrics đã được xét duyệt, phân quyền chặt, tránh lộ dữ liệu.

## 11. NoSQL/API query errors cũng phải được xử lý

Ví dụ query MongoDB/Elastic/search backend có thể có:

~~~json
{
  "filter": {
    "tenantId": "t_1",
    "status": {"$in": ["ACTIVE"]}
  },
  "projection": {"internalMemo": 0}
}
~~~

Nếu driver báo malformed aggregation hoặc invalid operator, message/stack có thể chứa **collection names, pipeline stages hoặc query object**. Nếu gửi raw exception sang API, client được xem chính sách lọc nội bộ, indexes hoặc fields chưa công bố.

Phòng vệ:

- Không gửi raw filter, projection, aggregation pipeline hay driver error sang response.
- Dùng **typed filter/sort allowlists** từ code, không để client gửi arbitrary operators.
- Validate giá trị/kiểu và số lượng conditions.
- Ánh xạ known business errors → code nghiệp vụ; unknown errors → generic server error.
- Log operation category và metadata đủ để điều tra, nhưng **không tự dump toàn bộ BSON/JSON filter** chứa PII.
- Tương tự với LDAP/XPath, template, command runner và GraphQL resolver: **nội dung truy vấn của một parser không trở thành public error của parser kế tiếp**.

## 12. RFC 9457 Problem Details: cấu trúc lỗi có hợp đồng

RFC 9457 định nghĩa dạng **Problem Details for HTTP APIs**, thường gửi với media type `application/problem+json` và các member chuẩn:

~~~json
{
  "type": "https://api.example.test/problems/validation-error",
  "title": "Dữ liệu không hợp lệ",
  "status": 422,
  "detail": "Một hoặc nhiều trường cần được sửa.",
  "instance": "/problems/req_8f3c2a"
}
~~~

Các ý quan trọng:

- `type`: định danh **loại vấn đề**, nên là URI ổn định do API định nghĩa; có thể dùng `about:blank` cho problem chung.
- `title`: mô tả ngắn, thường ổn định cho cùng problem type.
- `status`: HTTP status tương ứng; response status line vẫn là nguồn thông tin giao thức.
- `detail`: giải thích phù hợp với caller, **không chứa thông tin triển khai nội bộ**.
- `instance`: tham chiếu đến lần xảy ra cụ thể; không bắt buộc là URL truy cập công khai.
- Có thể có **extension members** do API định nghĩa, ví dụ `requestId`, `code`, `invalidParams`.

**Problem Details không tự sanitize nội dung**. Nếu developer đặt SQL exception vào `detail`, lỗi lộ query vẫn xảy ra dù JSON hợp RFC.

## 13. Ví dụ Problem Details an toàn và không an toàn

An toàn cho lỗi backend không mong muốn:

~~~json
{
  "type": "about:blank",
  "title": "Internal Server Error",
  "status": 500,
  "detail": "Không thể hoàn tất yêu cầu vào lúc này.",
  "requestId": "req_8f3c2a"
}
~~~

Không an toàn:

~~~json
{
  "type": "https://api.example.test/problems/sql-error",
  "title": "SQL Error",
  "status": 500,
  "detail": "SELECT * FROM customers WHERE email = 'person@example.test' failed",
  "sql": "SELECT * FROM customers WHERE email = 'person@example.test'",
  "driver": "postgres",
  "stack": "at .../repositories/customer.js:71"
}
~~~

Dù API có tài liệu công khai cho một loại problem, không nên để **một lỗi 500 nội bộ tiết lộ tenant, email, schema hoặc backend implementation**.

Nếu API đã có error envelope riêng, không bắt buộc phải chuyển mọi thứ sang Problem Details ngay; tính quan trọng là **contract ổn định, mapping rõ và nội dung an toàn**.

## 14. Mã lỗi công khai không được là nguyên văn DB error code

Một database driver có thể trả:

~~~text
code=23505
constraint=users_email_key
detail=Key (email)=(...) already exists
~~~

Một error mapper phù hợp không nên đưa toàn bộ `constraint`, `detail` hoặc query text ra response.

Có thể chuyển một số **known error codes** sang business result:

~~~text
DB unique violation tại thao tác tạo slug
    ↓
Business error: SLUG_ALREADY_IN_USE
    ↓
HTTP 409 + safe message
~~~

Nhưng nếu unique constraint liên quan **email đăng ký**, phản hồi "Email đã tồn tại" có thể hỗ trợ **account enumeration**. Khi đó privacy/authorization policy có thể yêu cầu thông báo chung hoặc luồng xác minh riêng.

**Mã lỗi driver là tín hiệu nội bộ** để phân loại, không phải public API vocabulary mặc định.

## 15. Error mapper: chỉ cho phép các lỗi công khai đã định nghĩa

Ý tưởng:

~~~text
Known public domain errors:
  VALIDATION_ERROR
  AUTH_REQUIRED
  ACCESS_DENIED
  NOT_FOUND
  RESOURCE_CONFLICT
  RATE_LIMITED

Unknown exception:
  INTERNAL_ERROR
~~~

Đừng cố “làm sạch” một chuỗi exception bất kỳ bằng cách thay `SELECT` hoặc xóa từ `SQL`. Nó có thể chứa query theo format khác, params hoặc nested cause chưa được lọc.

Thay vào đó:

1. Tạo **error type/code nghiệp vụ** do application code kiểm soát.
2. Với lỗi biết trước, mapping sang HTTP status, public code, safe title/detail.
3. Với lỗi không biết, trả **generic 500**.
4. Gắn requestId do server tạo.
5. Đưa exception gốc vào **internal observability** với redaction/permissions.
6. Không copy arbitrary properties từ exception sang JSON.

**Allowlist public fields và public error codes** an toàn hơn cách cố chặn một danh sách từ khóa “nguy hiểm” trong raw messages.

## 16. Central error handling: một cửa ra công khai

Một hệ thống có thể có nhiều endpoints:

~~~text
/api/users
/api/orders
/api/payments
/api/reports
/graphql
~~~

Nếu mỗi endpoint tự `catch` rồi trả `error.message`, một route có thể lộ query dù các route khác đã được sửa.

Kiến trúc nên có:

~~~mermaid
flowchart TD
  R["Router / Controller / GraphQL resolver"] --> S["Service / Repository"]
  S --> D["Database / downstream"]
  D --> E["Application exception"]
  E --> M["Error classification"]
  M --> P["Public error DTO factory (allowlist)"]
  M --> L["Restricted telemetry + requestId"]
  P --> O["HTTP/JSON response"]
  E -. "Không serialize nguyên object" .-> X["Raw message / sql / stack / cause"]
~~~

Các nguyên tắc:

- Central handler chỉ nhận **known public error type** hoặc **unknown internal error**.
- Unknown internal error không đưa `err.message` sang response.
- Public fields được **tạo mới** bằng những constants/mappings có kiểm soát.
- Domain exceptions được coi là safe **chỉ khi code tạo bằng template cố định**, không chứa raw data hoặc driver cause trong public message.
- Mọi request path, kể cả background/GraphQL/batch, cần chính sách tương đương.
- RequestId và audit/telemetry cho phép điều tra mà không expose triển khai.

## 17. Node.js/Express: định nghĩa lỗi công khai có kiểm soát

Ví dụ Express:

~~~js
class PublicApiError extends Error {
  constructor(code, status) {
    super(code);
    this.name = "PublicApiError";
    this.code = code;
    this.status = status;
  }
}

const PUBLIC_ERRORS = Object.freeze({
  VALIDATION_ERROR: {
    status: 400,
    detail: "Dữ liệu yêu cầu không hợp lệ."
  },
  ACCESS_DENIED: {
    status: 403,
    detail: "Không có quyền thực hiện yêu cầu."
  },
  NOT_FOUND: {
    status: 404,
    detail: "Không tìm thấy tài nguyên."
  },
  RESOURCE_CONFLICT: {
    status: 409,
    detail: "Tài nguyên đang xung đột."
  }
});

function classifyPublicError(error) {
  if (error instanceof PublicApiError &&
      Object.hasOwn(PUBLIC_ERRORS, error.code) &&
      PUBLIC_ERRORS[error.code].status === error.status) {
    return {
      code: error.code,
      ...PUBLIC_ERRORS[error.code]
    };
  }

  return {
    code: "INTERNAL_ERROR",
    status: 500,
    detail: "Không thể xử lý yêu cầu vào lúc này."
  };
}
~~~

Ở đây `PublicApiError` chỉ mang **mã cố định**, không nhận `sql`, `parameters`, `stack` làm public fields.

Một điểm cần lưu ý: một module nội bộ vẫn có thể tạo `PublicApiError("NOT_FOUND", 404)` không đúng ngữ cảnh. Vì vậy code review phải đảm bảo chỉ các **trường hợp nghiệp vụ chủ động** mới được gán public error type. Không dùng `if (err.message.includes("sql"))` để quyết định mọi lỗi.

## 18. Node.js/Express: requestId và middleware lỗi cuối chuỗi

Tiếp nối phần trên:

~~~js
const express = require("express");
const crypto = require("node:crypto");

const app = express();

app.use((req, res, next) => {
  // Tạo ID phía server, không lấy nguyên X-Request-ID không tin cậy.
  req.requestId = crypto.randomUUID();
  res.setHeader("X-Request-ID", req.requestId);
  next();
});

app.use(express.json({limit: "64kb"}));

app.get("/api/orders/:id", async (req, res, next) => {
  try {
    // req.principal/req.tenantId giả định do auth middleware
    // đã xác thực và thiết lập, không từ raw query/body.
    const order = await orderService.findVisible({
      id: req.params.id,
      principal: req.principal,
      tenantId: req.tenantId
    });

    if (!order) {
      throw new PublicApiError("NOT_FOUND", 404);
    }
    res.json(order);
  } catch (error) {
    // Cách này phù hợp cả Express 4.
    next(error);
  }
});

app.use((error, req, res, next) => {
  // Error event tối thiểu để vận hành; xem mục logging.
  logSafeFailure({
    requestId: req.requestId,
    operation: "http.request",
    category: classifyPublicError(error).code,
    exceptionType: error?.constructor?.name ?? "Unknown"
  });

  if (res.headersSent) {
    return next(error);
  }

  const publicError = classifyPublicError(error);

  res.setHeader("Cache-Control", "no-store");
  res.status(publicError.status).json({
    code: publicError.code,
    message: publicError.detail,
    requestId: req.requestId
  });
});
~~~

`orderService`, `logSafeFailure` và authentication middleware là **pseudocode nghiệp vụ**. Trong production, gắn principal/tenant context từ cơ chế xác thực thật, kiểm quyền trước repository query, giới hạn request và cấu hình logs. Error handler phải được đăng ký **sau routes**.

**Không làm điều này:**

~~~js
// Không được gắn vào public response.
res.status(500).json({
  ...error,
  message: error.message,
  cause: error.cause
});
~~~

Nếu headers đã được gửi và lỗi xảy ra trong streaming, **không thể an toàn chuyển thành một JSON error mới**; cần kết thúc/đóng stream theo framework, ghi telemetry nội bộ và thiết kế streaming protocol phù hợp.

## 19. Node.js: lỗi từ ORM/driver cần được cách ly

Một repository có thể bắt lỗi DB:

~~~js
async function createOrder(db, command, context) {
  try {
    return await db.query(
      "INSERT INTO orders (tenant_id, customer_id) VALUES ($1, $2) RETURNING id",
      [context.tenantId, command.customerId]
    );
  } catch (error) {
    // Không đưa error.message/sql/parameters ra public boundary.
    // Nếu không có rule nghiệp vụ an toàn, giữ là unexpected error.
    throw error;
  }
}
~~~

Đoạn này **không che lỗi driver tại repository**; central error middleware sẽ biến unknown error thành generic `500`. Một deployment có thể dùng custom internal error wrapper để gắn safe category:

~~~js
class RepositoryFailure extends Error {
  constructor(operationId, cause) {
    super("Repository operation failed", {cause});
    this.operationId = operationId; // server-defined, không là SQL text.
  }
}
~~~

`cause` chỉ để giữ thông tin trong tiến trình/telemetry kiểm soát, **không xuất JSON**. Không nên có custom `toJSON()` serialize toàn bộ chain.

Nếu muốn chuyển unique constraint sang `409`, chỉ mapping khi driver error code và **operation context** khớp một case nghiệp vụ đã review; không echo tên constraint hoặc giá trị unique. Với trường nhạy cảm, response `409` có thể bị khai thác để dò tồn tại tài khoản.

## 20. Python/FastAPI: public error và unexpected exception

Một ví dụ với FastAPI:

~~~python
from uuid import uuid4
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse

app = FastAPI(debug=False)

@app.middleware("http")
async def attach_request_id(request: Request, call_next):
    request.state.request_id = uuid4().hex
    response = await call_next(request)
    response.headers["X-Request-ID"] = request.state.request_id
    return response

@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception):
    request_id = getattr(request.state, "request_id", "unavailable")

    # Ghi category + requestId vào telemetry đã kiểm soát.
    # Không phản chiếu repr(exc), stack, SQL hoặc bind values ra JSON.
    log_safe_failure(
        request_id=request_id,
        category="INTERNAL_ERROR",
        exception_type=type(exc).__name__
    )

    return JSONResponse(
        status_code=500,
        headers={"Cache-Control": "no-store",
                 "X-Request-ID": request_id},
        content={
            "code": "INTERNAL_ERROR",
            "message": "Không thể xử lý yêu cầu vào lúc này.",
            "requestId": request_id
        }
    )
~~~

`log_safe_failure` là hàm telemetry cần triển khai. Đây không phải application hoàn chỉnh; middleware và exception handler phải được tích hợp đúng thứ tự với framework/ASGI server. Đối với `HTTPException`, request validation errors và lỗi domain đã biết, dùng exception handlers cụ thể để trả thông điệp thích hợp; không biến tất cả thành `500`.

**Quan trọng:** `debug=False` giúp tránh một số debug traceback responses, nhưng **không thay handler** nếu code tự `return {"detail": str(exc)}` ở route.

## 21. FastAPI: validation errors chỉ tiết lộ fields đã khai báo

Với API nhận payload:

~~~python
from pydantic import BaseModel, Field

class CreateReportRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    max_rows: int = Field(ge=1, le=1000)
~~~

Framework có thể trả validation error tự động. Tùy stack/phiên bản, error representation có thể bao gồm **giá trị input**, vị trí, type và message từ validator. Với API chứa bí mật/PII, cần xem xét **custom validation error formatter**.

Một response tối thiểu có thể là:

~~~json
{
  "code": "VALIDATION_ERROR",
  "message": "Dữ liệu yêu cầu không hợp lệ.",
  "fieldErrors": [
    {"field": "name", "code": "REQUIRED"},
    {"field": "max_rows", "code": "OUT_OF_RANGE"}
  ]
}
~~~

Trước khi dùng format tùy chỉnh, xác định:

- `field` phải là **tên trong public DTO**, không là stack hoặc internal DB column path.
- Không trả raw input value với password, token, PIN hoặc secret.
- Không gửi đầy đủ model constraints nếu chúng tiết lộ logic quyền nội bộ.
- API client vẫn có thể sửa lỗi nhờ code ổn định và tài liệu.
- Unit/integration tests xác minh field paths và redaction trên những API dùng thật.

## 22. Java/Spring: RestControllerAdvice cho lỗi chưa biết

Trong Spring MVC, một global error handler có thể chỉ trả safe DTO:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import java.util.Map;

@RestControllerAdvice
public class ApiErrorAdvice {

    @ExceptionHandler(Exception.class)
    public ResponseEntity<Map<String, Object>> unexpected(
        Exception exception, HttpServletRequest request
    ) {
        String requestId = (String) request.getAttribute("requestId");
        if (requestId == null) {
            requestId = "unavailable";
        }

        // Ghi loại lỗi/correlation ID vào telemetry kiểm soát;
        // không gửi exception.getMessage(), rootCause hay SQL.
        safeLog("INTERNAL_ERROR", requestId,
                exception.getClass().getSimpleName());

        return ResponseEntity
            .status(HttpStatus.INTERNAL_SERVER_ERROR)
            .contentType(MediaType.parseMediaType(
                "application/problem+json"
            ))
            .body(Map.of(
                "type", "about:blank",
                "title", "Internal Server Error",
                "status", 500,
                "detail", "Không thể xử lý yêu cầu.",
                "requestId", requestId
            ));
    }

    private void safeLog(
        String category, String requestId, String exceptionType
    ) {
        // Placeholder: gọi structured logger/telemetry.
    }
}
~~~

Yêu cầu triển khai thật:

- `requestId` phải được tạo bởi trusted servlet filter/middleware hoặc tracing infrastructure.
- Định nghĩa handlers riêng cho **known domain errors**, validation và authorization theo contract.
- Cấu hình logging/proxy/error pages nhất quán; không để stack trace lộ ở một route khác.
- Nếu dùng Spring 6+ có thể tạo `ProblemDetail` qua API chính thức thay vì Map, tùy contract.
- `@ExceptionHandler(Exception.class)` không thay được lỗi bị tạo **ngoài controller path**, chẳng hạn filter/security chain hoặc gateway; phải kiểm toàn bộ pipeline.

## 23. Spring Boot: kiểm lỗi framework mặc định

Ngoài custom handlers, cần kiểm các lỗi xảy ra trước khi controller được gọi:

- JSON deserialization failed.
- Missing/invalid query parameter.
- Request body too large.
- Authentication/authorization tại security filter chain.
- Unsupported content type hoặc HTTP method.
- Unhandled exceptions trong controller/service.
- Async requests, streaming responses, downstream calls.
- Error servlet/path của framework và proxy.

Các cấu hình kiểu **include stack trace/message/binding errors** trong default error attributes có thể thay đổi theo version và môi trường. Đừng bật toàn bộ debug error details trên production để hỗ trợ nhóm vận hành rồi quên tắt.

Ưu tiên **integration tests của deployed stack**; cấu hình trên source không chứng minh API gateway hoặc filter responses đã được sanitize.

## 24. GraphQL: lỗi từ resolver có thể xuất hiện trong `errors`

GraphQL thường có response envelope:

~~~json
{
  "data": {
    "product": null
  },
  "errors": [
    {
      "message": "Không thể tải sản phẩm.",
      "path": ["product"],
      "extensions": {
        "code": "INTERNAL_SERVER_ERROR"
      }
    }
  ]
}
~~~

Một số GraphQL servers trả HTTP `200` khi execution gặp field error và `data` bị trả một phần; lỗi parse/validation/transport có thể dùng status khác. **Không áp máy móc quy tắc REST “mọi internal error đều là HTTP 500” lên GraphQL response** mà bỏ qua GraphQL-over-HTTP contract cụ thể.

Rủi ro:

- Resolver ném exception từ ORM/driver có raw SQL trong `.message`.
- GraphQL server tự đưa `.stacktrace`, `.exception`, `.originalError` hoặc debug extensions ra response.
- Field path, error suggestions hoặc internal type names lộ schema ngoài ý định.
- GraphQL field nullable/non-null gây **null bubbling**, nhưng không làm biến mất error details.
- Resolver partial data có thể chứa fields không được kiểm quyền.

Phòng vệ cần **GraphQL error formatter/masking** riêng, đồng thời field-level authorization trong resolvers.

## 25. Apollo Server: formatError tạo public response mới

Với các versions Apollo Server hỗ trợ `formatError`, một policy minh họa:

~~~js
const {ApolloServer} = require("@apollo/server");

const ALLOWED_GRAPHQL_CODES = new Set([
  "BAD_USER_INPUT",
  "UNAUTHENTICATED",
  "FORBIDDEN",
  "NOT_FOUND"
]);

const server = new ApolloServer({
  typeDefs,
  resolvers,
  includeStacktraceInErrorResponses: false,
  formatError(formattedError) {
    const originalCode = formattedError.extensions?.code;
    const code = ALLOWED_GRAPHQL_CODES.has(originalCode)
      ? originalCode
      : "INTERNAL_SERVER_ERROR";

    const message = ({
      BAD_USER_INPUT: "Dữ liệu không hợp lệ.",
      UNAUTHENTICATED: "Cần xác thực.",
      FORBIDDEN: "Không có quyền truy cập.",
      NOT_FOUND: "Không tìm thấy tài nguyên.",
      INTERNAL_SERVER_ERROR: "Không thể xử lý yêu cầu."
    })[code];

    return {
      message,
      extensions: {code}
    };
  }
});
~~~

**Lưu ý về ví dụ:**

- `typeDefs`/`resolvers` và auth context là thành phần ứng dụng phải tự cung cấp.
- Production có thể cần giữ `locations`, `path` hoặc `extensions.requestId` cho client đúng hợp đồng, nhưng **không copy toàn bộ `extensions`** từ lỗi driver.
- Không thể tin `extensions.code` tùy ý nếu untrusted resolver/plugin có thể tự gắn `FORBIDDEN` hoặc `BAD_USER_INPUT` với message raw. Chỉ những lỗi **do code server chủ động định nghĩa** mới được coi là public domain errors; unknown → generic.
- Khi cần bảo toàn những GraphQL validation errors hữu ích, xây mapper riêng và test cú pháp/names theo version.
- `includeStacktraceInErrorResponses: false` giúp hạn chế stacktrace, **không tự đảm bảo các trường `message`/`extensions` khác an toàn**.

Không trả raw `formattedError.message` nếu nó có thể chứa SQL/NoSQL query.

## 26. GraphQL field path và errors có thể gây lộ gián tiếp

Một lỗi GraphQL có thể chứa:

~~~json
{
  "message": "Database failure",
  "path": ["order", "customer", "privateNotes"],
  "locations": [{"line": 7, "column": 5}]
}
~~~

`path` là selection path liên quan lỗi, không nhất thiết là raw SQL. Nhưng nếu schema không nên công bố `privateNotes`, việc error path lộ field name có thể phản ánh **schema exposure/authorization problem**.

Kiểm:

- Field có được phép xuất hiện trong public schema không?
- Auth có chạy **trước khi đọc dữ liệu** không?
- Nếu field lỗi, API có để lộ tên internal resolver hoặc SQL column không?
- Query validation suggestions và GraphQL errors có đúng disclosure policy không?
- Nếu client chọn alias, path có thể dùng response key, không phải backend column name.
- Partial `data` có trả thêm fields mà user không được phép xem không?

**Error masking không sửa field authorization**; cả hai lớp phải tồn tại.

## 27. gRPC và event/API errors cũng phải phân tách metadata

Trong hệ thống microservices, một DB error có thể đi qua:

~~~text
Database → Service A → gRPC/HTTP Service B → API gateway → Client
~~~

Nếu Service A trả raw exception như gRPC status `details`, Service B có thể vô tình chuyển chi tiết đó ra JSON công khai.

Cần contract giữa services:

- Structured error code thuộc một **tập đã định nghĩa**.
- Human-readable public message riêng với internal diagnostic fields.
- Không nhét query text hoặc bind values vào gRPC status `details` dành cho caller không tin cậy.
- Metadata/trailers không chứa secrets, DB credentials hay token.
- Gateway không tự làm `detail = upstreamError.message` khi biến đổi protocol.
- Nội bộ có traceId/spanId và service operation categories để điều tra.

**Một service gọi service khác không làm toàn bộ error chain tự trở thành đáng tin.**

## 28. Correlation ID: giúp debug mà không lộ thông tin nội bộ

Một request có thể sinh:

~~~text
requestId: req_8f3c2a
traceId:   4a45...  (opaque trace identifier)
~~~

Public response:

~~~json
{
  "code": "INTERNAL_ERROR",
  "message": "Không thể hoàn tất yêu cầu.",
  "requestId": "req_8f3c2a"
}
~~~

Telemetry nội bộ:

~~~json
{
  "requestId": "req_8f3c2a",
  "service": "orders-api",
  "operation": "orders.read",
  "errorCategory": "DEPENDENCY_FAILURE",
  "durationMs": 245
}
~~~

Không cần đưa raw SQL/query vào response để người vận hành có thể tra sự cố theo `requestId`.

Chính sách:

1. RequestId do server sinh hoặc **validate/normalize** nếu nhận từ trusted gateway.
2. Không trả lại một chuỗi request-id dài/tùy ý do attacker đặt, tránh log injection và header issues.
3. Có thể trả qua header `X-Request-ID` và trong error body theo contract.
4. Trace IDs không chứa PII, số thẻ, email hoặc nội dung request.
5. Logs/traces được phân quyền, có retention và redaction riêng.
6. Phải phân biệt **ID dùng tra cứu sự cố** với **capability token**: requestId không cấp quyền xem logs.

## 29. Không lộ query qua API nhưng vẫn phải bảo vệ logs

Một response generic an toàn cho client vẫn chưa đủ nếu internal logs chứa:

~~~text
ERROR requestId=req_8f3c2a
sql="SELECT ... WHERE email = 'person@example.test'"
bindParameters="[SECRET-TEST-TOKEN]"
authorization="Bearer [token]"
connectionString="postgres://user:[password]@db-internal/..."
~~~

Nếu logs được chia sẻ rộng, đưa sang SaaS observability ngoài policy, export CSV hoặc lưu quá lâu, dữ liệu vẫn bị lộ.

Phân loại rõ:

- **Public response:** chỉ public error code, message đã review, requestId.
- **Application logs:** ưu tiên operation ID, error category, duration, requestId, dependency category.
- **Restricted diagnostics:** khi thực sự cần, quản lý stack/query template có masking, access control, retention và audit.
- **Metrics:** số đếm lỗi theo mã ổn định; không có raw query hoặc input làm label.
- **Incident evidence:** chỉ thu thập dữ liệu cần thiết theo quy trình kiểm soát.

Không bật ORM parameter logging hay SQL tracing diện rộng trên production chỉ để điều tra một lỗi nhỏ. Nếu cần raw evidence đặc biệt, kiểm duyệt và hạn chế quyền xem; **không bao giờ đổi nó thành response công khai**.

## 30. Operation ID và query fingerprint

Một event có thể chứa:

~~~json
{
  "requestId": "req_8f3c2a",
  "operationId": "orders.findVisibleById.v2",
  "errorCategory": "DB_TIMEOUT",
  "durationMs": 1200
}
~~~

Với hệ thống lớn, query fingerprint hoặc normalized template có thể giúp nhóm lỗi theo vị trí. Nhưng một số công cụ APM tự lưu literal values, stored procedure arguments, comments hoặc câu SQL nguyên bản. **Không mặc định fingerprint do thư viện tạo đã ẩn hết PII**.

Quy tắc:

1. Ưu tiên operation names/IDs do server code định nghĩa.
2. Nếu lưu query template, kiểm hiệu lực scrubbing trên version công cụ thực.
3. Không đưa query text vào metric label có high cardinality.
4. Không lưu bind parameters hoặc full request bodies theo mặc định.
5. Phân quyền xem logs/traces và thiết lập retention/expiry.
6. Không đưa query fingerprint hoặc trace detail vào public error nếu không có nhu cầu hợp lệ.

## 31. Redaction theo cấu trúc thay vì tìm từ khóa

Một biện pháp yếu:

~~~js
// KHÔNG ĐỦ: chỉ cố che một định dạng mật khẩu trong message.
const safe = error.message.replace(
  /password=[^\s]+/i,
  "password=[REDACTED]"
);
~~~

Secrets có thể nằm trong bind arrays, SQL literals, JSON parameters, nested `cause`, ORM `original`, headers, Cookie, connection string, `toJSON` hoặc user-generated exception messages.

Lựa chọn ít rủi ro hơn:

~~~js
const allowedEvent = {
  requestId: trustedRequestId,
  operationId: "orders.read.v2",
  category: "DB_FAILURE",
  durationMs: Math.max(0, durationMs)
};

restrictedLogger.warn(allowedEvent);
~~~

**Không đưa raw error object vào cấu trúc log rồi hy vọng formatter tự bỏ.** Nếu phải đưa stack vào restricted diagnostic channel, cần masking theo dữ liệu thật, hạn độ dài, kiểm nested properties, access control và kiểm thử collector/export pipeline. Redaction chỉ là defense in depth; **không thu thập dữ liệu nhạy cảm ngay từ đầu** thường tốt hơn.

## 32. Error-based enumeration dù không lộ SQL text

Một API có thể không trả câu SQL nhưng vẫn lộ sự tồn tại của user/resource qua sự khác nhau:

~~~text
Input A → 404 NOT_FOUND
Input B → 403 ACCESS_DENIED
Input C → 409 "Email đã tồn tại"
Input D → 500 khác nội dung
~~~

Đây có thể trở thành **account/resource enumeration** hoặc side channel, tùy API.

Kiểm:

- Caller có quyền biết record tồn tại hay không?
- Signup/password-reset có nên công bố email đã đăng ký không?
- Unique constraint liên quan thông tin riêng tư có được map sang thông điệp quá cụ thể không?
- Có khác biệt HTTP status/response size/latency theo dữ liệu nhạy cảm không?
- Tenant/owner có được ràng buộc trong query trước khi trả dữ liệu không?
- Có rate limiting và phát hiện probing nhiều requests không?

Không phải mọi API phải trả cùng một lỗi: ứng dụng quản trị nội bộ có thể cần thông báo conflict cụ thể cho người được phép. Nhưng chính sách **không công bố sự tồn tại của dữ liệu ngoài quyền** cần được xem xét tách biệt với việc ẩn query.

## 33. Timing và error status cũng thuộc bề mặt tiết lộ

Một endpoint có thể trả cùng `404` cho record không tồn tại và record thuộc tenant khác, nhưng một đường xử lý gọi thêm nhiều services, dẫn đến khác biệt thời gian đáng kể.

Các hướng giảm rủi ro:

1. Đưa tenant/owner constraints vào repository query khi phù hợp.
2. Kiểm authorization trước khi tải những dữ liệu không cần thiết.
3. Tránh lỗi khác nhau do convert/cast/schema chỉ xảy ra khi ID thuộc tenant khác.
4. Áp quotas, rate limits và monitoring probing.
5. Không hứa constant-time ở mức HTTP/DB khi kiến trúc không thể chứng minh.

**Một response không chứa SQL không đồng nghĩa không có information disclosure qua trạng thái hoặc thời gian.**

## 34. Gateway, proxy và cache có thể tạo lỗi khác handler

Một hệ thống có thể gồm:

~~~text
Client → CDN → API gateway → service → ORM → DB
~~~

Những tình huống dễ sót:

- Gateway phản chiếu nguyên `upstreamError.message`.
- Reverse proxy trả default error page có version hoặc internal hostname.
- CDN cache lỗi có chứa dữ liệu tenant A rồi phục vụ cho tenant B.
- WAF thêm raw query/body vào error page.
- APM agent đưa SQL statement hoặc internal topology vào tracing headers.
- Framework trả stack trace khi middleware xảy ra lỗi trước controller.
- Streaming response đã gửi headers nên không thể thay bằng JSON error an toàn.

Hãy **test ở cổng public** đúng như client sẽ nhìn thấy: status, headers, body, cache directives, default error pages và mọi nhánh exception. Với response nhạy cảm hoặc có authentication, cân nhắc `Cache-Control: no-store` theo hợp đồng.

## 35. Lỗi trước controller vẫn cần disclosure policy

Các lớp có thể phát sinh exception:

~~~text
HTTP parser
   ↓
Router / auth middleware / JSON parser
   ↓
Schema validation
   ↓
Controller / resolver
   ↓
Repository / driver / downstream
~~~

Bên ngoài controller còn có:

- Malformed JSON, invalid encoding, body quá lớn.
- Invalid JWT, expired sessions, CORS/CSRF denial.
- Route/method not found, upload parser.
- Rate limiting và gateway timeout.
- GraphQL parse/validation errors.
- WebSocket/subscription operations.
- Streaming errors sau khi bắt đầu trả dữ liệu.
- Background task callback hoặc webhook response.

Không cần **mọi** lỗi đều là `500` và một body giống nhau, nhưng mọi public error paths phải tránh lộ raw query/stack/secrets. `debug=false` hữu ích nhưng không thay test và safe error mapping.

## 36. Không echo raw input trong validation error

Ví dụ raw request:

~~~json
{
  "email": "person@example.test",
  "accessToken": "[secret]",
  "filter": "example"
}
~~~

Một validator tự dựng:

~~~text
Invalid request: {"email":"person@example.test","accessToken":"[secret]"}
~~~

có thể làm PII/token xuất hiện trong response hoặc logs. Thay bằng:

~~~json
{
  "code": "VALIDATION_ERROR",
  "message": "Dữ liệu yêu cầu không hợp lệ.",
  "fieldErrors": [
    {"field": "accessToken", "code": "INVALID"}
  ]
}
~~~

Chỉ trả **field names trong public DTO** và các error codes được review. Tránh echo raw value, regex và database column names. Nếu UI thật sự cần phản chiếu input để người dùng sửa, thực hiện có chủ đích với schema và contextual output encoding.

## 37. Lỗi từ parser khác vẫn phải được giữ nội bộ

| Backend subsystem | Nội dung exception có thể nhạy cảm |
| --- | --- |
| OS command runner | argv, stderr, file paths, environment |
| LDAP | Filter, DN, bind principal, directory layout |
| XPath/XQuery | Expression và document paths |
| Template engine | Template source, file paths, engine internals |
| GraphQL downstream | Resolver names và service errors |
| Search/index service | Query DSL, internal fields/index names |
| Cloud storage SDK | Bucket names, keys, endpoints |
| Deserializer | Class/type names, source data |
| SQL/NoSQL driver | Query, parameters, table/collection |

Không trả raw `stderr`, parser errors hoặc expression text từ một hệ thống khác cho caller. Nhưng **error boundary không thay phòng vệ ở sink**: vẫn cần parameter binding với SQL, allowlist với NoSQL, escaped LDAP/XPath theo ngữ cảnh, safe CLI APIs và template/data separation.

## 38. Auth, retry và rate-limit errors có contract riêng

Một lỗi authentication không nên kể:

~~~json
{
  "message": "JWT signature failed; expectedAudience=internal-admin; keyId=kid_17"
}
~~~

Thay bằng:

~~~json
{
  "code": "AUTH_REQUIRED",
  "message": "Thông tin xác thực không hợp lệ hoặc đã hết hạn."
}
~~~

Không tiết lộ raw JWT, signing key details, internal identity provider hay username lookup SQL.

Với `429` hoặc lỗi `503` có thể retry, hướng dẫn client qua `Retry-After` khi phù hợp:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 60
Content-Type: application/json
~~~

~~~json
{
  "code": "RATE_LIMITED",
  "message": "Đã vượt giới hạn yêu cầu.",
  "requestId": "req_8f3c2a"
}
~~~

Không công bố internal rate-limiter keys, DB/Redis topology hoặc quota bypass rules. Không khuyến khích retry vô hạn các lỗi validation/authorization không thể thành công nếu không sửa request.

## 39. Logging event tối thiểu có cấu trúc

Một event nội bộ minh họa:

~~~json
{
  "timestamp": "2026-11-30T08:00:00Z",
  "requestId": "req_8f3c2a",
  "operationId": "orders.read.v2",
  "errorCategory": "DB_TIMEOUT",
  "httpStatus": 500,
  "durationMs": 1180,
  "dependency": "orders-database"
}
~~~

Không cần fields như:

~~~text
sql
bindParameters
rawRequestBody
authorizationHeader
cookie
password
connectionString
stackDump
~~~

Để event thực sự an toàn:

- `operationId` và `errorCategory` lấy từ danh sách do code quản lý.
- `requestId` do server sinh hoặc xác minh.
- Không đưa raw query vào metrics label hoặc log attributes mặc định.
- Có giới hạn độ dài, số lượng events và retention.
- Với `dependency`, dùng category hoặc service identifier phù hợp, không cần internal IP.
- Nếu cần stack trace trong điều tra, đưa vào restricted diagnostic channel với masking và quyền.
- Log exporter/collector cũng phải được kiểm, không chỉ hàm log ở application.

**Nếu logger lỗi, API vẫn phải trả safe error.** Không dùng raw exception làm phương án dự phòng đưa ra client.

## 40. Unit test: raw SQL/parameters không xuất hiện trong HTTP JSON

Giả sử application có test seam:

~~~js
const {createApp} = require("./app");
const request = require("supertest");
const test = require("node:test");
const assert = require("node:assert/strict");

test("database error không lộ query hoặc secrets", async () => {
  const error = new Error(
    "Query failed: SELECT * FROM internal_accounts"
  );

  error.sql =
    "SELECT * FROM internal_accounts WHERE api_key = $1";
  error.parameters = ["SECRET-TEST-TOKEN"];
  error.cause = new Error("db-internal.example.test:5432");

  const app = createApp({
    repository: {
      loadOrder: async () => { throw error; }
    },
    logSafeFailure: () => {}
  });

  const response = await request(app)
    .get("/api/orders/o_123");

  assert.equal(response.status, 500);
  assert.equal(response.body.code, "INTERNAL_ERROR");
  assert.ok(response.body.requestId);

  const responseText = JSON.stringify(response.body);
  for (const forbidden of [
    "SELECT",
    "internal_accounts",
    "SECRET-TEST-TOKEN",
    "db-internal.example.test",
    "parameters",
    "stack",
    "cause"
  ]) {
    assert.equal(responseText.includes(forbidden), false);
  }
});
~~~

`createApp` là **test factory giả định**, cần gắn thực tế vào application theo dự án; ví dụ ở mục 18 cũng cần được cấu trúc lại để inject repository và logger. Dùng **canary strings giả**, không dùng credential hoặc email thật.

Test cần kiểm response qua **actual HTTP serialization**, vì `Error` và nested properties có thể được framework chuyển khác với unit mapper. Quét một số từ cấm chỉ bắt regression đã biết; không chứng minh an toàn tuyệt đối cho mọi exception.

## 41. Unit test: mapping known/unknown errors

Với `PublicApiError` và `classifyPublicError` ở mục 17:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("known validation error có code công khai", () => {
  const mapped = classifyPublicError(
    new PublicApiError("VALIDATION_ERROR", 400)
  );

  assert.deepEqual(mapped, {
    code: "VALIDATION_ERROR",
    status: 400,
    detail: "Dữ liệu yêu cầu không hợp lệ."
  });
});

test("unknown driver exception thành generic error", () => {
  const error = new Error(
    "SELECT * FROM accounts WHERE password = '[secret]'"
  );

  assert.deepEqual(classifyPublicError(error), {
    code: "INTERNAL_ERROR",
    status: 500,
    detail: "Không thể xử lý yêu cầu vào lúc này."
  });
});

test("object giả mạo mã lỗi không được tin", () => {
  const fake = {
    code: "VALIDATION_ERROR",
    status: 400,
    message: "raw SQL details"
  };

  assert.equal(
    classifyPublicError(fake).code,
    "INTERNAL_ERROR"
  );
});

test("error code sai status không bypass mapping", () => {
  const error = new PublicApiError("NOT_FOUND", 500);

  assert.equal(
    classifyPublicError(error).status,
    500
  );
});
~~~

Đây là test **default-deny mapping**, không phải tokenizer hoặc regex chỉ tìm dấu hiệu SQL. Ngoài unit tests cần kiểm các đường do framework, gateway, security middleware hoặc stream tự xử lý.

## 42. GraphQL error regression test

Nếu API có GraphQL, sử dụng **resolver giả** ném DB error và chạy thực sự qua GraphQL server formatter. Kiểm:

~~~text
Raw exception:
  message = "SELECT ... FROM internal_table"
  sql = "... WHERE tenant_id = $1"
  parameters = ["SECRET-TEST-TOKEN"]
  cause = "internal-host:5432"

Public GraphQL response:
  data = null/partial, theo nullability contract
  errors[].message = generic hoặc public domain error
  errors[].extensions.code = approved value
  không có sql, parameters, originalError, stacktrace, cause
~~~

Test thêm:

- Lỗi nested resolver và aliases.
- GraphQL validation errors/unknown-field suggestions.
- `path`/`locations` theo disclosure policy.
- GraphQL `extensions` có custom metadata từ plugin hoặc datasource.
- Resolver error trong query vs mutation; side effects/transaction rollback.
- HTTP status semantics của GraphQL-over-HTTP stack thực.
- GraphQL errors đi qua gateway/federation và không phản chiếu raw subgraph exception.

Một error formatter có output generic không thay **field-level authorization**. Kiểm cả partial data được phép trả.

## 43. Ma trận kiểm thử API error không lộ query

| Nguồn lỗi | Nội dung nhạy cảm giả trong test | Kỳ vọng ở public API |
| --- | --- | --- |
| SQL syntax | SQL text, table/column | Không trả câu query |
| Bind values | Email, token canary | Không trả values |
| ORM wrapper | `parent`, `original`, `cause` | Không serialize nested exception |
| Constraint violation | Internal constraint/index | Chỉ mapped business code nếu phù hợp |
| NoSQL | MongoDB filter/pipeline | Không trả query object |
| LDAP/XPath | Filter/expression | Không trả backend syntax |
| Shell | argv/stderr/env | Không trả command/secret |
| Deserializer | Class/type names | Không lộ internals |
| Malformed JSON | Raw request có token | Không echo full input |
| Validation | Password/PIN field sai | Chỉ public field name và code |
| Authentication | Invalid JWT/claims | Không lộ token/key details |
| Authorization | Record ngoài tenant | Không tiết lộ trái quyền |
| GraphQL resolver | Driver error | `errors/extensions` được mask |
| GraphQL validation | Type/field suggestions | Disclosure đúng policy |
| Dependency timeout | Internal URL/hostname | Generic retry guidance |
| CDN/proxy/gateway | Upstream stack error | Không phản chiếu nội bộ |
| Caching | Error response của user A | Không lộ sang user B |
| Logging | Raw exception có secrets | Không đẩy vào log công khai |
| APM | DB statement/attributes | Redaction, access control |
| Debug mode | Verbose exception output | Không xuất ở public deployment |
| Streaming | Lỗi sau headers | Không tạo thêm JSON không hợp lệ |
| Batch request | Một item lỗi driver | Không lộ query từ item đó |
| HTTP method | GET/POST/other paths | Consistent disclosure |

Dùng **fake sentinel values** như `SECRET-TEST-TOKEN`, không bao giờ đưa dữ liệu sản xuất vào regression tests.

## 44. Integration test tại public boundary

Một quy trình hoàn chỉnh:

1. Dùng test/staging environment mô phỏng config production.
2. Cho fake repository hoặc DB test phát sinh SQL/NoSQL/timeout errors có nội dung giả.
3. Gửi requests qua **cùng gateway/reverse proxy** mà caller thực sự đi qua.
4. Thu status, response headers, body, content type và cache directives.
5. Kiểm public error schema và requestId.
6. Kiểm absence of raw SQL, parameters, stack, connection string, hostnames và canary secrets.
7. Kiểm malformed JSON, body quá lớn, invalid auth, rate limiting, 404/405/415 paths.
8. Kiểm GraphQL `errors`, nested `extensions` và partial data nếu có.
9. Kiểm stream, WebSocket, batch, async callback nếu ứng dụng hỗ trợ.
10. Kiểm logger và trace data gắn cùng requestId theo quyền đọc phù hợp.
11. Kiểm debug flags, default pages và error mapping trên deployment thực.
12. Chạy lại sau nâng framework, ORM, driver, gateway hoặc error serializer.

**Bài test mapper đúng không chứng minh không có proxy error page hoặc route phụ làm lộ query.** Bắt buộc kiểm tại public HTTP boundary.

## 45. Khi phát hiện lỗi lộ query: xử lý như một sự cố

Nếu một API đã trả raw query/bind values cho người không có quyền:

1. **Xác định phạm vi**: môi trường, endpoints, thời điểm, số responses, dữ liệu có thể đã lộ.
2. **Ngăn phát tán thêm**: dùng safe error boundary, tắt verbose debug, sửa gateway/formatter.
3. **Phân loại dữ liệu**: chỉ schema internals hay có PII, secrets, credentials, token?
4. **Rotate/revoke** secrets theo incident policy nếu có khả năng bị lộ.
5. **Kiểm caches/logs/APM/CDN**: response/error đã được lưu hoặc chia sẻ ngoài ý định chưa?
6. **Điều tra nguyên nhân gốc**: raw exception serialization, debug fallback, ORM/GraphQL/HTTP mapper.
7. **Sửa lỗi query/injection riêng** nếu cùng endpoint còn string concatenation hoặc authorization failure.
8. **Thêm negative regression tests** có canary query, params và nested causes.
9. **Rà soát các endpoints khác** dùng cùng handler/framework config.
10. **Cập nhật runbook** và theo dõi recurrence bằng requestId và error category.

Không đưa raw SQL có dữ liệu thật vào ticket công khai. Chỉ chia sẻ evidence cần thiết cho nhóm có quyền xử lý.

## 46. Checklist cuối bài

- [ ] Có error contract công khai với mã ổn định, message an toàn và requestId.
- [ ] Unknown exceptions mặc định thành generic server error.
- [ ] Không gửi SQL/NoSQL query text, bind values, constraint names hoặc schema internals.
- [ ] Không đưa stack traces, source paths, connection strings hoặc backend topology vào response.
- [ ] Không serialize nguyên exception, `cause`, `original`, `parent` hoặc custom error object.
- [ ] Central handler áp dụng cho mọi routes, framework middleware và gateway error paths.
- [ ] Known domain errors map qua mã/field được phép, không tự copy driver error.
- [ ] Validation errors không phản chiếu raw request body/PII/tokens.
- [ ] Authentication errors không lộ JWT key/claim internals hoặc account enumeration ngoài policy.
- [ ] Authorization được kiểm độc lập, kể cả tenant/resource/field/action.
- [ ] Queries dùng parameterized binding; identifier/NoSQL operator names từ allowlist.
- [ ] HTTP statuses 4xx/5xx phản ánh contract; retry guidance phù hợp.
- [ ] Problem Details `detail` và extension fields được kiểm soát.
- [ ] GraphQL `errors/extensions` không chứa driver message, stack, SQL hoặc params.
- [ ] GraphQL partial `data` không lộ fields ngoài quyền.
- [ ] RequestId được tạo hoặc validate bởi trusted middleware, không lấy raw user strings.
- [ ] Logs/traces dùng allowlisted fields, masking, retention và phân quyền xem.
- [ ] APM không thu thập SQL literals/bind parameters ngoài policy.
- [ ] Không dùng raw query làm metric label hoặc error key.
- [ ] Không log raw Authorization, Cookie, tokens hoặc user-entered secrets.
- [ ] Gateway/CDN/proxy/default error pages được kiểm.
- [ ] Cache policy không phát tán error riêng tư giữa users/tenants.
- [ ] Rate limits, timeout, quotas và abuse monitoring được thiết kế.
- [ ] Có unit tests mapper: known, unknown, nested causes, fake error codes.
- [ ] Có integration tests actual HTTP JSON response, headers và framework defaults.
- [ ] Có test canary fake SQL/secret/hostname/source path.
- [ ] Có test malformed input, auth failures, GraphQL/resolver errors và streaming paths.
- [ ] Có regression tests sau nâng framework, driver, ORM, proxy, SDK và schema.
- [ ] Có runbook ứng phó nếu từng lộ PII/credentials qua error response.

## 47. Ghi nhớ

- **API error không lộ query** nghĩa là **tách thông tin chẩn đoán nội bộ khỏi phản hồi JSON/GraphQL công khai**; không gửi câu SQL/NoSQL, bind values, stack, schema, credentials hoặc topology.
- **Không lọc một vài từ khóa trong `error.message`.** Tạo **public error DTO mới** từ danh sách error codes/fields được phép; unknown exceptions → generic response.
- **RFC 9457 Problem Details** giúp chuẩn hóa HTTP error format nhưng không tự đảm bảo an toàn; `detail` và extension members vẫn phải được kiểm soát.
- **Correlation ID thay raw query trong response** để hỗ trợ điều tra; observability nội bộ phải có data minimization, masking, permissions và retention.
- **Query parameterization, authorization và error masking là ba lớp độc lập.** Ẩn SQL không sửa SQL injection hoặc việc đọc dữ liệu ngoài quyền.
- **Đường lỗi thực nhiều hơn controller:** GraphQL, HTTP parser, security middleware, gateway, cache, streaming và service dependencies đều cần được kiểm.
- Thiết kế tốt trả **thông báo đủ để client sửa lỗi hoặc retry**, nhưng không làm lộ query, dữ liệu riêng hoặc implementation details cho những người không có quyền.
