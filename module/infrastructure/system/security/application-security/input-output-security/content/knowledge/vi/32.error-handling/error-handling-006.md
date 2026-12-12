# Exception mapping tập trung và có kiểm thử

## Mục tiêu và phạm vi

Ứng dụng thường phát sinh nhiều loại exception ở các lớp khác nhau: request parser, validation, authentication, authorization, domain service, database, message broker, file processor và dịch vụ bên ngoài. Nếu mỗi controller tự bắt exception rồi tự tạo response, cùng một lỗi có thể trả status và nội dung khác nhau giữa các endpoint. Một handler có thể trả stack trace, handler khác trả SQL message, handler thứ ba lại biến lỗi thành `200 OK`. Những khác biệt này gây khó cho client, làm rò rỉ thông tin nội bộ và tạo ra các đường xử lý bảo mật không nhất quán.

Exception mapping tập trung là thiết kế một điểm tại ranh giới giao thức để chuyển lỗi nội bộ thành response công khai theo hợp đồng API. Lớp mapping quyết định status code, error code, schema, header được phép và mức chi tiết có thể tiết lộ. Chi tiết phục vụ điều tra được ghi vào log nội bộ có kiểm soát, gắn correlation ID với response.

Bài học thuộc chương **Error handling** của miền **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY**. Miền này tập trung thiết kế kiểm soát dữ liệu không tin cậy khi vào và ra khỏi ứng dụng, phân biệt input validation, canonicalization, sanitization và output encoding theo từng ngữ cảnh HTML, JavaScript, URL hay JSON; đồng thời phòng chống injection và rò rỉ dữ liệu qua API, log, shell. Trong phạm vi exception mapping, error message, field path, exception detail và response header đều là output cần được kiểm soát.

Nguyên tắc cốt lõi:

- Map lỗi tại một ranh giới tập trung; controller/service không tự tạo response lỗi tùy tiện.
- Phân loại lỗi bằng kiểu hoặc mã nội bộ ổn định, không phân loại bằng cách tìm chuỗi trong exception message.
- Chỉ expose status, error code và detail đã được cho phép; không trả stack trace, SQL, path, hostname, token hoặc raw input.
- Lỗi không nhận diện phải trở thành lỗi server chung, không được trả nguyên exception cho client.
- Giữ đúng semantics HTTP và API contract; không gộp mọi lỗi thành `400` hoặc `200`.
- Kiểm thử mapping, response schema, header, log redaction và các đường fallback.

## 1. Vì sao cần exception mapping tập trung?

Một ứng dụng nhiều tầng có thể phát sinh lỗi từ các nguồn khác nhau. Mỗi tầng biết chi tiết kỹ thuật của mình nhưng không nên tự quyết định toàn bộ cách công khai lỗi:

| Nguồn lỗi | Ví dụ nội bộ | Cách API nên diễn giải |
| --- | --- | --- |
| HTTP/parser | JSON malformed, multipart lỗi, body vượt giới hạn | Request không hợp lệ hoặc quá lớn. |
| Input validation | Field sai kiểu, thiếu field bắt buộc, giá trị ngoài range | Validation error có mã ổn định. |
| Authentication | Credential thiếu, hết hạn hoặc không hợp lệ | Yêu cầu xác thực hoặc credential không hợp lệ. |
| Authorization | Principal không có quyền trên hành động/tài nguyên | Access denied hoặc 404 nếu policy che giấu existence. |
| Domain | Trạng thái workflow không cho phép, revision conflict | Conflict hoặc lỗi nghiệp vụ đã định nghĩa. |
| Persistence | Unique constraint, database unavailable, timeout | Conflict có kiểm soát hoặc service unavailable tùy nguyên nhân. |
| Upstream | Dịch vụ ngoài trả lỗi hoặc không phản hồi | Bad gateway, service unavailable hoặc gateway timeout. |
| Unexpected | Null dereference, bug, invariant violation | Internal server error chung. |

Central mapping giúp:

- Duy trì cùng một error schema trên toàn API.
- Ngăn exception nội bộ vô tình trở thành response body.
- Đảm bảo status code và header đúng với semantics HTTP.
- Thêm correlation ID để support tìm chi tiết trong log.
- Thay đổi policy bảo mật ở một nơi và kiểm thử có hệ thống.
- Giảm việc lặp lại try/catch và tránh controller xử lý lỗi khác nhau.

Exception mapping không thay thế validation, authorization, transaction hoặc retry policy. Nó chỉ diễn giải một lỗi đã xảy ra tại ranh giới response; nó không làm cho thao tác thất bại trở nên an toàn nếu business logic đã thực hiện side effect một phần.

## 2. Phân biệt exception nội bộ và error contract công khai

Exception là biểu diễn lỗi trong runtime. Nó có thể chứa class name, stack trace, SQL, đường dẫn file, URL upstream, raw input, tên bucket hoặc dữ liệu nhạy cảm. API error contract là một cấu trúc được thiết kế có chủ đích cho client.

Không serialize trực tiếp exception:

```ts
// Không làm: exception có thể chứa thông tin nội bộ hoặc secret.
response.status(500).json(error);

// Không làm: message có thể đến từ driver, thư viện hoặc input.
response.status(400).json({ message: error.message });
```

Thay vào đó, mapping tạo một response DTO chỉ chứa các field allowlist:

```json
{
  "type": "about:blank",
  "title": "Request could not be completed",
  "status": 422,
  "code": "validation_failed",
  "requestId": "req_7f2c9b"
}
```

Ví dụ dùng định dạng Problem Details (`application/problem+json`). API có thể dùng envelope riêng, nhưng schema phải ổn định và không phụ thuộc trực tiếp vào exception object.

### 2.1. Những gì có thể công khai

Thông tin thường phù hợp với response:

- HTTP status và mã lỗi ổn định như `validation_failed`, `access_denied` hoặc `resource_conflict`.
- Thông điệp ngắn, tổng quát và đã được viết cho người dùng API.
- Field path và reason code đã được allowlist đối với lỗi validation.
- Hướng dẫn sửa request nếu không tiết lộ rule nội bộ hoặc dữ liệu nhạy cảm.
- Request/correlation ID để support tra cứu.
- Header chuẩn cần thiết như `WWW-Authenticate`, `Allow` hoặc `Retry-After`.

### 2.2. Những gì không được công khai

- Stack trace, exception class đầy đủ hoặc local variable.
- SQL query, tên bảng/cột nội bộ, constraint name hoặc connection string.
- Đường dẫn tuyệt đối, tên máy, IP nội bộ, bucket name hoặc topology mạng.
- Access token, refresh token, cookie, session ID, password, API key hoặc secret.
- Raw request body, file content, dữ liệu cá nhân hoặc toàn bộ header.
- URL upstream nội bộ, response body của dịch vụ khác hoặc thông tin cloud metadata.
- Framework debug page, dependency version hoặc build path không cần thiết.

Không đưa những chi tiết này vào `detail`, `message`, custom header hoặc response trailer. Việc đổi tên field từ `stackTrace` sang `debugInfo` không làm dữ liệu an toàn hơn.

## 3. Thiết kế taxonomy lỗi nội bộ

Mapping dễ kiểm thử khi ứng dụng có một tập lỗi nội bộ rõ ràng. Dùng class/type hoặc enum error code được định nghĩa trong ứng dụng; không dựa vào nội dung chuỗi exception.

Ví dụ taxonomy:

| Nhóm lỗi nội bộ | Mã nội bộ minh họa | Ý nghĩa |
| --- | --- | --- |
| Request syntax | `MalformedRequest` | Không parse được request theo contract. |
| Request size | `PayloadTooLarge` | Body hoặc file vượt giới hạn. |
| Unsupported format | `UnsupportedMediaType` | Media type hoặc format không được hỗ trợ. |
| Validation | `ValidationFailure` | Dữ liệu parse được nhưng không thỏa schema/rule. |
| Authentication | `Unauthenticated` | Không có credential hợp lệ. |
| Authorization | `AccessDenied` | Principal không được phép thực hiện thao tác. |
| Hidden resource | `ResourceNotVisible` | Policy không cho tiết lộ resource có tồn tại hay không. |
| Domain conflict | `StateConflict` | Thao tác xung đột với trạng thái hiện tại. |
| Rate limit | `RateLimitExceeded` | Vượt quota/tốc độ được phép. |
| Dependency unavailable | `DependencyUnavailable` | Dependency tạm thời không sẵn sàng. |
| Dependency timeout | `DependencyTimeout` | Dependency vượt deadline. |
| Unexpected | Exception không nhận diện | Lỗi không dự kiến, cần điều tra nội bộ. |

Error code công khai không nhất thiết trùng tên class nội bộ. Giữ một mapping riêng để có thể refactor class mà không phá API contract.

### 3.1. Dùng exception có kiểu rõ ràng

Ví dụ TypeScript:

```ts
type AppErrorCode =
  | "VALIDATION_FAILED"
  | "UNAUTHENTICATED"
  | "ACCESS_DENIED"
  | "RESOURCE_NOT_VISIBLE"
  | "STATE_CONFLICT"
  | "PAYLOAD_TOO_LARGE"
  | "UNSUPPORTED_MEDIA_TYPE"
  | "RATE_LIMITED"
  | "DEPENDENCY_UNAVAILABLE";

class AppError extends Error {
  constructor(
    public readonly code: AppErrorCode,
    public readonly safeDetails?: SafeValidationDetail[]
  ) {
    super(code);
    this.name = "AppError";
  }
}
```

`safeDetails` phải là dữ liệu đã được kiểm tra theo schema riêng; không truyền raw input hoặc exception message vào đó. Trong hệ thống lớn, có thể dùng các subclass riêng để buộc mỗi nhóm lỗi khai báo thuộc tính cần thiết.

Không cho tầng thấp tùy ý tạo `AppError` với status code do client cung cấp. Domain layer nên phát ra lỗi nghiệp vụ có kiểu; lớp HTTP mapping chịu trách nhiệm chuyển chúng thành status.

### 3.2. Không phân loại bằng exception message

Tránh:

```ts
if (error.message.includes("duplicate key")) {
  return response.status(409).end();
}
```

Message có thể thay đổi theo phiên bản thư viện, locale hoặc dữ liệu đầu vào; attacker đôi khi có thể tác động vào nội dung message. Dùng error type, mã constraint đã allowlist hoặc adapter cụ thể cho driver. Nếu không nhận diện chắc chắn nguyên nhân, map thành lỗi chung và giữ chi tiết trong log nội bộ.

## 4. Bảng mapping lỗi sang HTTP response

Mapping phải phù hợp API contract và semantics HTTP. Một bảng trung tâm giúp review mọi nhánh:

| Lỗi nội bộ | Status gợi ý | Error code công khai | Ghi chú |
| --- | ---: | --- | --- |
| Request malformed | 400 | `invalid_request` | Không parse được cú pháp hoặc cấu trúc request. |
| Payload too large | 413 | `request_too_large` | Dừng đọc/ghi và cleanup resource tạm. |
| Unsupported media type | 415 | `unsupported_media_type` | Có thể nêu media type endpoint hỗ trợ. |
| Validation failure | 400 hoặc 422 | `validation_failed` | Chọn nhất quán theo API contract. |
| Unauthenticated | 401 | `authentication_required` | Phải có `WWW-Authenticate` challenge phù hợp với scheme. |
| Access denied | 403 | `access_denied` | Dùng khi có thể tiết lộ resource tồn tại. |
| Resource not visible | 404 | `resource_not_found` | Dùng khi policy yêu cầu che giấu existence. |
| State conflict | 409 | `resource_conflict` | Ví dụ revision hoặc workflow conflict. |
| Rate limit | 429 | `rate_limited` | Có thể có `Retry-After` nếu phù hợp. |
| Dependency unavailable | 503 | `service_unavailable` | Chỉ retry khi thao tác an toàn. |
| Dependency timeout ở gateway | 504 | `upstream_timeout` | Không nêu hostname/upstream URL. |
| Upstream response không hợp lệ | 502 | `bad_gateway` | Body công khai không chứa response upstream thô. |
| Unexpected exception | 500 | `internal_error` | Response chung cùng request ID. |

Không có một status duy nhất bắt buộc cho mọi domain error. Ví dụ quota nghiệp vụ có thể dùng `409` hoặc `413` theo semantics API; điều quan trọng là tài liệu hóa và dùng nhất quán. Không map mọi lỗi database thành 409 hoặc mọi exception thành 400.

### 4.1. 401, 403 và 404

- `401 Unauthorized`: thiếu hoặc không có credential hợp lệ; response phải có challenge `WWW-Authenticate` phù hợp.
- `403 Forbidden`: principal đã xác thực nhưng policy từ chối thao tác; dùng khi có thể tiết lộ resource tồn tại.
- `404 Not Found`: resource không tồn tại, hoặc server chọn không tiết lộ rằng resource bị cấm tồn tại.

Với resource riêng tư, `ResourceNotVisible` có thể map thành 404 để tránh enumeration. Policy đó phải nhất quán trên GET, update, delete, search, export và download. Không dùng 404 để thay thế authorization; vẫn phải kiểm tra quyền ở server.

### 4.2. 400 hay 422

API cần chọn một quy ước rõ:

- `400` có thể dùng cho request không hợp lệ nói chung, gồm schema validation nếu đó là contract hiện tại.
- `422` thường dùng khi cú pháp/media type đã được hiểu nhưng nội dung không thể xử lý theo quy tắc của API.

Đừng để endpoint này dùng 400, endpoint khác dùng 422 cho cùng loại validation mà không có lý do. Client SDK, monitoring và retry policy cần một contract ổn định.

## 5. Central exception handler tại ranh giới HTTP

Handler tập trung nên chạy sau khi framework đã parse request và trước khi response được gửi. Nó nhận exception, phân loại bằng type/code, tạo public error DTO, ghi log theo policy và trả response đúng media type.

Luồng khái quát:

```text
Controller / route / middleware
            │
            ▼
       Exception thrown
            │
            ▼
Central exception mapper
    ┌───────┼───────────┐
    ▼       ▼           ▼
Classify  Safe DTO   Internal log
    │       │           │
    └───────┴───────────┘
            │
            ▼
HTTP status + headers + serialized body
```

Mapper không nên chứa business logic hoặc truy vấn database. Nó chỉ diễn giải lỗi đã được tạo ở tầng thích hợp. Nếu cần tra cứu thêm để xác định quyền hoặc trạng thái resource, logic đó thuộc service/authorization layer và phải chạy trước khi exception tới mapper.

### 5.1. Ví dụ mapping tập trung bằng TypeScript

```ts
type PublicError = {
  type: string;
  title: string;
  status: number;
  code: string;
  requestId: string;
  errors?: Array<{ field: string; reason: string }>;
};

function mapError(error: unknown, requestId: string) {
  if (error instanceof AppError) {
    switch (error.code) {
      case "VALIDATION_FAILED":
        return {
          status: 422,
          headers: {},
          body: {
            type: "about:blank",
            title: "Request validation failed",
            status: 422,
            code: "validation_failed",
            requestId,
            errors: mapSafeValidationDetails(error.safeDetails)
          } satisfies PublicError
        };

      case "UNAUTHENTICATED":
        return {
          status: 401,
          headers: { "WWW-Authenticate": 'Bearer realm="api"' },
          body: {
            type: "about:blank",
            title: "Authentication required",
            status: 401,
            code: "authentication_required",
            requestId
          } satisfies PublicError
        };

      case "ACCESS_DENIED":
        return publicProblem(403, "access_denied", requestId);
      case "RESOURCE_NOT_VISIBLE":
        return publicProblem(404, "resource_not_found", requestId);
      case "STATE_CONFLICT":
        return publicProblem(409, "resource_conflict", requestId);
      case "PAYLOAD_TOO_LARGE":
        return publicProblem(413, "request_too_large", requestId);
      case "UNSUPPORTED_MEDIA_TYPE":
        return publicProblem(415, "unsupported_media_type", requestId);
      case "RATE_LIMITED":
        return publicProblem(429, "rate_limited", requestId);
      case "DEPENDENCY_UNAVAILABLE":
        return publicProblem(503, "service_unavailable", requestId);
    }
  }

  return publicProblem(500, "internal_error", requestId);
}

function publicProblem(status: number, code: string, requestId: string) {
  const titles: Record<string, string> = {
    access_denied: "Access denied",
    resource_not_found: "Resource not found",
    resource_conflict: "Resource conflict",
    request_too_large: "Request is too large",
    unsupported_media_type: "Unsupported media type",
    rate_limited: "Too many requests",
    service_unavailable: "Service temporarily unavailable",
    internal_error: "Internal server error"
  };

  return {
    status,
    headers: {},
    body: {
      type: "about:blank",
      title: titles[code] ?? "Request could not be completed",
      status,
      code,
      requestId
    }
  };
}
```

Đây là ví dụ rút gọn; production code cần exhaustive switch để TypeScript báo lỗi khi thêm error code mới mà chưa có mapping. `mapSafeValidationDetails` chỉ nhận field path/reason code đã allowlist và giới hạn số lỗi, độ dài field path. Không đưa raw value hoặc `error.message` vào response.

### 5.2. Handler gửi response và log riêng

```ts
async function centralErrorHandler(error, req, res, next) {
  if (res.headersSent) {
    return next(error);
  }

  const requestId = req.requestId;
  const mapped = mapError(error, requestId);

  logMappedFailure({
    requestId,
    route: req.route?.path ?? "unmatched",
    method: req.method,
    status: mapped.status,
    publicCode: mapped.body.code,
    internalCode: safeInternalCode(error)
  }, error);

  return res
    .status(mapped.status)
    .set("Cache-Control", "no-store")
    .set(mapped.headers)
    .type("application/problem+json")
    .json(mapped.body);
}
```

Đoạn này minh họa middleware kiểu Express. `logMappedFailure` phải dùng schema logger allowlist, redaction và giới hạn độ dài; `safeInternalCode` map sang mã hữu hạn. Không serialize toàn bộ request hoặc exception object không kiểm soát. Nếu response headers đã được gửi, không thể thay bằng error JSON; framework cần đóng stream/connection theo cách an toàn và ghi nhận lỗi.

### 5.3. Mapping phải fail closed

Nếu exception không được nhận diện, mapper phải trả response chung 500. Không fallback về `error.message`, `error.toString()` hoặc object serialization.

Nếu mapper chính nó phát sinh lỗi, cần fallback handler tối giản không phụ thuộc vào mapper hoặc serializer phức tạp. Fallback không được lộ exception thứ hai; nó chỉ trả status 500 và mã lỗi chung nếu response còn có thể gửi.

## 6. Mapping theo framework

Framework cung cấp các điểm mở rộng khác nhau, nhưng các nguyên tắc không đổi: một handler có thẩm quyền, public DTO allowlist, fallback an toàn và test qua HTTP stack thật.

### 6.1. Express/Node.js

- Đăng ký error middleware sau routes.
- Error middleware có đủ tham số `(err, req, res, next)` để framework nhận diện.
- Kiểm tra `res.headersSent`; không gửi body lần thứ hai.
- Dùng `next(err)` khi stream/response đã bắt đầu và để framework/connection policy xử lý.
- Không bật development error handler trên production.
- Parser error từ JSON/multipart cần được map qua adapter có kiểm tra type/code; không trả parser message thô.

### 6.2. Spring Boot

Trong Spring, có thể dùng `@RestControllerAdvice` và `@ExceptionHandler` để tập trung mapping exception sang `ResponseEntity` hoặc Problem Detail. Cần:

- Map exception cụ thể trước exception tổng quát.
- Dùng DTO/Problem Detail tự định nghĩa, không trả `Throwable`.
- Xử lý validation exception bằng field path và mã lỗi đã giới hạn.
- Không đưa `BindingResult` raw hoặc rejected value nhạy cảm vào response.
- Xác minh behavior của security filter chain; một số lỗi authentication/authorization xảy ra trước controller advice và cần entry point/access-denied handler riêng nhưng cùng public error contract.

### 6.3. ASP.NET Core

Trong ASP.NET Core, dùng exception handling middleware tập trung và có thể tạo `ProblemDetails` qua service/configuration tương ứng. Cần:

- Cấu hình exception handler cho production và tắt developer exception page.
- Map exception type/code sang status và error code rõ.
- Không đưa exception detail vào `ProblemDetails.Detail` cho client.
- Validation/model-binding errors có schema ổn định, field path và reason code đã allowlist.
- Authentication/authorization middleware cần cùng quy ước response với exception handler.

### 6.4. Go HTTP handlers

Trong Go, `net/http` không có exception như một số runtime; handler thường trả error hoặc dùng middleware wrapper. Tạo một `writeAPIError` duy nhất và yêu cầu handler chuyển lỗi nội bộ về đó. Không `http.Error(w, err.Error(), 500)` cho mọi error.

Với panic recovery middleware, log chi tiết nội bộ và trả response 500 chung nếu header chưa gửi. Nếu panic xảy ra sau khi response bắt đầu, đóng/abort connection theo khả năng server; không cố viết thêm một JSON document vào giữa body.

## 7. Validation errors và dữ liệu do người dùng kiểm soát

Validation error là trường hợp dễ vô tình phản hồi lại raw input. Ví dụ validator có thể trả `value`, `rejectedValue`, object gốc hoặc message chứa chuỗi người dùng gửi.

Response nên trả:

- Field path từ schema đã định nghĩa.
- Reason code hữu hạn như `required`, `invalid_format`, `out_of_range`.
- Có thể có message tĩnh đã viết cho client.
- Số lỗi tối đa và độ dài field path có giới hạn.

Không trả:

- Raw rejected value.
- Regex nội bộ hoặc toàn bộ validation rule nếu rule đó là thông tin nhạy cảm.
- Exception message từ parser/validator.
- Tên class/property nội bộ hoặc đường dẫn file.
- Danh sách lỗi không giới hạn do request có hàng nghìn field.

Ví dụ response:

```json
{
  "type": "about:blank",
  "title": "Request validation failed",
  "status": 422,
  "code": "validation_failed",
  "requestId": "req_7f2c9b",
  "errors": [
    { "field": "email", "reason": "invalid_format" },
    { "field": "quantity", "reason": "out_of_range" }
  ]
}
```

JSON serializer phải tạo response; không nối chuỗi hoặc HTML-escape toàn bộ JSON. Nếu cùng lỗi được hiển thị trong HTML page, template phải encode field path/message theo HTML context. Error contract JSON không tự an toàn khi được đưa vào DOM bằng `innerHTML`.

## 8. Xử lý lỗi database và dependency

Exception từ database hoặc dịch vụ ngoài thường chứa chi tiết kỹ thuật không phù hợp công khai. Cần adapter ở tầng infrastructure chuyển lỗi đã nhận diện sang lỗi ứng dụng có kiểu.

### 8.1. Database

- Unique constraint: map thành conflict chỉ khi biết constraint tương ứng với quy tắc nghiệp vụ công khai.
- Foreign key hoặc constraint khác: không trả tên bảng/constraint; có thể là validation/conflict hoặc lỗi chung tùy semantics.
- Connection unavailable: map thành dependency unavailable/service unavailable.
- Query timeout: map theo chính sách timeout; không tiết lộ query hoặc database host.
- Permission/configuration error: thường là lỗi vận hành nội bộ, không phải lỗi request của client.

Không map mọi SQL exception thành 409. Không dùng substring trong message driver để đoán loại lỗi; dùng mã lỗi/constraint identifier đã allowlist theo database adapter.

### 8.2. Upstream service

Không trả nguyên response body hoặc header của upstream. Dịch vụ ngoài có thể trả HTML debug page, stack trace, internal URL hoặc dữ liệu cá nhân.

Adapter nên:

- Phân loại timeout, unavailable, invalid response và business rejection.
- Giữ status nội bộ/upstream status trong log đã kiểm soát nếu cần.
- Chọn status công khai theo vai trò gateway và API contract.
- Giới hạn body/header upstream trước khi parse/log.
- Không retry tự động nếu operation không idempotent hoặc chưa có idempotency key.

### 8.3. Retry không thuộc exception mapper

Mapper không nên tự retry. Retry policy thuộc service/client gọi dependency, nơi biết operation có an toàn để thử lại hay không. Nếu đã retry hết mà vẫn lỗi, mapper chỉ diễn giải kết quả cuối cùng. Không biến timeout thành 500 nếu contract cần 503/504, nhưng cũng không hứa client có thể retry khi side effect chưa rõ.

## 9. Logging, correlation ID và redaction

Response công khai và log nội bộ có mục đích khác nhau. Response cần ít thông tin và ổn định; log cần đủ chi tiết để điều tra nhưng phải được bảo vệ.

Log có cấu trúc nên ghi:

- Request/correlation ID.
- Route template, method và status.
- Public error code và internal reason code đã map.
- Exception class hoặc stack trace ở sink nội bộ được bảo vệ, khi cần.
- Service/dependency identifier từ allowlist.
- Thời gian, retry count và outcome.

Không log password, token, cookie, secret, raw file bytes hoặc toàn bộ request body. Redact trước serialization; giới hạn message/field/stack trace và neutralize control characters. Không đưa raw exception message vào response chỉ vì log cũng đang lưu nó.

### 9.1. Correlation ID

Correlation ID giúp support tra lỗi mà không công khai chi tiết nội bộ. ID cần:

- Do server sinh hoặc được validate theo grammar/độ dài trước khi chấp nhận từ proxy tin cậy.
- Không chứa PII, token hoặc thông tin có ý nghĩa quyền truy cập.
- Được gắn vào log, trace và response theo một quy ước.
- Không được coi như session ID hoặc credential.

Không tin một header `X-Request-ID` tùy ý từ Internet làm identity. Nếu nhận request ID từ edge proxy, chỉ tin khi request đến từ proxy được xác thực và proxy đã ghi đè giá trị client.

### 9.2. Logging failure

Không để lỗi logger làm lộ exception hoặc gây lỗi đệ quy trong error handler. Diagnostic log có thể best-effort nhưng cần metric cho event bị drop. Audit/security event bắt buộc cần durability/failure policy riêng; không âm thầm bỏ chỉ vì logger thường gặp sự cố.

## 10. Content negotiation và output encoding

Exception mapping thường tạo response JSON, nhưng cùng lỗi có thể được trả cho browser, API client hoặc service-to-service consumer. Content negotiation phải có giới hạn:

- Chỉ hỗ trợ media type đã công bố, ví dụ `application/problem+json` cho API.
- Không phản chiếu `Accept` header tùy ý thành `Content-Type`.
- Nếu endpoint HTML, dùng error page/template cố định và encode mọi giá trị động.
- Không trả stack trace hoặc raw exception trong HTML comment, hidden field hoặc script bootstrap.
- Đặt `Cache-Control: no-store` cho response chứa trạng thái xác thực, quyền hoặc dữ liệu nhạy cảm khi phù hợp.

Output encoding phụ thuộc sink. JSON serializer bảo vệ cú pháp JSON; nó không tự bảo vệ nếu client đưa error message vào `innerHTML`. HTML template phải encode theo HTML context. Header value phải được tạo bằng API header và validate CR/LF. Không dùng một hàm escape chung cho mọi response.

### 10.1. Header an toàn

Chỉ mapper/adapter được phép thêm header chuẩn từ danh sách định nghĩa:

| Header | Khi sử dụng | Điều cần kiểm soát |
| --- | --- | --- |
| `WWW-Authenticate` | 401 | Challenge phù hợp với authentication scheme; không nêu secret/config nội bộ. |
| `Allow` | 405 | Danh sách method được phép từ route config. |
| `Retry-After` | 429/503 khi phù hợp | Giá trị số hoặc HTTP date được tạo từ policy server. |
| `Cache-Control` | Error chứa trạng thái cá nhân/xác thực | Tránh cache chia sẻ ngoài ý muốn. |
| `X-Request-ID` hoặc header tương đương | Correlation | ID đã validate/sinh bởi server; không phải credential. |

Không lấy header name/value từ exception message hoặc request input. Tránh CR/LF injection; dùng framework header API thay cho nối chuỗi raw.

## 11. Thứ tự mapping và lỗi chồng lấp

Một exception có thể bọc exception khác. Ví dụ service ném `AppError`, database driver nằm trong `cause`; hoặc middleware bọc parser error thành generic error. Mapping cần quy tắc ưu tiên:

1. Nhận diện các lỗi giao thức/parser có type/code rõ ràng.
2. Nhận diện lỗi ứng dụng/domain đã định nghĩa.
3. Nhận diện lỗi dependency đã được adapter chuyển đổi.
4. Mọi lỗi không nhận diện map thành 500.

Không duyệt `cause` tùy tiện rồi map một lỗi database bên trong thành response công khai nếu outer exception biểu thị một lỗi khác. Chỉ unwrap những wrapper đã được định nghĩa và kiểm tra type cụ thể.

### 11.1. Tránh catch-all làm mất ngữ nghĩa

Tránh:

```ts
try {
  await performOperation();
} catch {
  return response.status(400).json({ code: "invalid_request" });
}
```

Cách này biến lỗi database, bug hoặc dependency outage thành lỗi client. Client có thể không retry, người vận hành mất tín hiệu và status không còn phản ánh nguyên nhân.

Thay vào đó, để lỗi được propagate tới mapper tập trung hoặc chuyển đổi lỗi đã biết thành type cụ thể tại adapter.

### 11.2. Không gửi response hai lần

Handler phải xử lý trường hợp headers/body đã gửi:

- Với JSON request/response thông thường, mapping xảy ra trước khi gửi body.
- Với streaming/download, lỗi giữa stream có thể không thể đổi thành JSON response; abort stream/connection và ghi log.
- Không gọi `res.json()` sau khi headers đã gửi.
- Không tiếp tục ghi dữ liệu nhạy cảm hoặc stack trace vào response đang mở.

## 12. Kiểm thử exception mapping

Mapping tập trung phải có test tự động ở nhiều lớp. Unit test cho hàm map là cần thiết nhưng chưa đủ; integration test phải chạy qua middleware, authentication filter, controller và serializer thật.

### 12.1. Unit test cho bảng mapping

Tạo một test case cho mỗi error type:

| Input exception | Status mong đợi | Public code |
| --- | ---: | --- |
| `ValidationFailure` | 422 theo contract | `validation_failed` |
| `Unauthenticated` | 401 | `authentication_required` |
| `AccessDenied` | 403 | `access_denied` |
| `ResourceNotVisible` | 404 | `resource_not_found` |
| `StateConflict` | 409 | `resource_conflict` |
| `PayloadTooLarge` | 413 | `request_too_large` |
| `UnsupportedMediaType` | 415 | `unsupported_media_type` |
| `RateLimitExceeded` | 429 | `rate_limited` |
| `DependencyUnavailable` | 503 | `service_unavailable` |
| `DependencyTimeout` ở gateway | 504 | `upstream_timeout` |
| Exception không nhận diện | 500 | `internal_error` |

Kiểm tra cả status, headers, body schema, content type và cache policy. Với 401, xác minh `WWW-Authenticate`; với 405, xác minh `Allow`; với 429/503, kiểm tra `Retry-After` khi được cấu hình.

### 12.2. Test không rò rỉ thông tin

Tạo exception fixture có canary nhạy cảm trong message, stack trace và cause:

```text
CANARY_SECRET_DO_NOT_RETURN
internal-db-host.example
/srv/app/private/config.yml
SELECT * FROM internal_users
```

Assert rằng response không chứa các chuỗi canary, không chứa stack trace, không chứa raw request body và chỉ có public error code đã định nghĩa. Đồng thời xác minh log nội bộ chỉ giữ chi tiết theo policy và đã redacted secret.

Không dùng secret thật trong test; dùng canary giả lập.

### 12.3. Integration test qua HTTP stack

Test qua request thực tới test server:

- Gửi malformed JSON và xác nhận status/error schema.
- Gửi field sai kiểu hoặc vượt range và xác nhận validation response.
- Gọi endpoint không credential, credential sai và credential hợp lệ nhưng thiếu quyền.
- Truy cập resource không tồn tại và resource ngoài quyền theo policy 403/404.
- Gây domain conflict và xác nhận 409.
- Gây dependency timeout/unavailable bằng mock server.
- Gây unexpected exception và xác nhận response 500 chung.
- Kiểm tra `Content-Type`, `Cache-Control`, correlation ID và header chuẩn.
- Xác nhận response không có framework debug page ở production configuration.

### 12.4. Test mapping exhaustive

Khi thêm error type mới, test/build nên buộc cập nhật mapping. Có thể dùng discriminated union và exhaustive switch với `never` trong TypeScript, enum coverage trong Java hoặc table-driven tests trong Go.

Test cần phát hiện:

- Error code mới chưa có mapping.
- Hai error type khác nhau vô tình map cùng public code/status ngoài ý muốn.
- Mapping specific bị che bởi catch-all generic.
- Error response status trong body không khớp status line.
- Handler fallback cũng ném exception.

### 12.5. Test log và side effect

- Logger nhận event có request ID, route template, public code và internal reason code.
- Token/cookie/password/raw body không xuất hiện trong log.
- Field/message/stack trace có byte limit và control characters được neutralize.
- Logger outage không gây response leak hoặc recursion.
- Lỗi sau khi response stream bắt đầu sẽ abort đúng cách, không ghi thêm JSON.
- Retry không xảy ra trong mapper; service retry chỉ khi operation có policy idempotency.

## 13. Ví dụ test table-driven

Ví dụ minh họa cách kiểm tra mapper mà không phụ thuộc framework:

```ts
describe("mapError", () => {
  const cases = [
    [new AppError("UNAUTHENTICATED"), 401, "authentication_required"],
    [new AppError("ACCESS_DENIED"), 403, "access_denied"],
    [new AppError("RESOURCE_NOT_VISIBLE"), 404, "resource_not_found"],
    [new AppError("STATE_CONFLICT"), 409, "resource_conflict"],
    [new Error("private database detail"), 500, "internal_error"]
  ] as const;

  test.each(cases)("maps error safely", (error, status, code) => {
    const mapped = mapError(error, "req_test_1");

    expect(mapped.status).toBe(status);
    expect(mapped.body.status).toBe(status);
    expect(mapped.body.code).toBe(code);
    expect(JSON.stringify(mapped.body)).not.toContain("private database detail");
  });
});
```

Trong test thực tế, thêm tất cả error code, header, validation details và fallback cases. Nếu `mapError` là hàm async hoặc nhận framework context, dùng fixture tương ứng. Không chỉ test một phần bảng.

## 14. Lỗi thiết kế thường gặp

| Lỗi | Tác động | Cách khắc phục |
| --- | --- | --- |
| Mỗi controller tự map exception | Status và body không nhất quán; dễ sót leak. | Dùng handler tập trung ở ranh giới HTTP. |
| Trả `error.message` hoặc serialize exception | Lộ SQL, path, stack, raw input và secret. | Public DTO allowlist; lỗi lạ thành 500 chung. |
| Phân loại bằng substring exception message | Mapping phụ thuộc phiên bản/locale và có thể bị input tác động. | Type/code nội bộ hoặc adapter có kiểm soát. |
| Catch mọi lỗi rồi trả 400 | Che bug/dependency failure và làm sai client behavior. | Giữ semantics; unknown exception là 500. |
| Map mọi database error thành 409 | Lộ chi tiết hoặc che lỗi vận hành. | Chỉ map constraint đã nhận diện; lỗi khác theo policy. |
| Để client quyết định status/error code | Có thể giả mạo response semantics hoặc tạo status không hợp lệ. | Status/code do server mapping. |
| Trả raw validation value | Lộ dữ liệu cá nhân/secret và có thể tạo injection trong UI. | Field path/reason code allowlist, không trả rejected value. |
| Không thống nhất 401/403/404 | Resource/account enumeration. | Policy rõ và áp dụng trên mọi endpoint. |
| Quên `WWW-Authenticate` ở 401 | Response không đúng semantics HTTP. | Thêm challenge phù hợp với authentication scheme. |
| Error handler gửi response lần hai | Response hỏng hoặc ghi dữ liệu vào stream đã đóng. | Kiểm tra headersSent và abort stream đúng cách. |
| Logger ghi toàn bộ exception/request | Rò rỉ secrets và log flooding. | Structured logging, redaction và limits. |
| Mapper tự retry dependency | Side effect trùng hoặc request treo lâu. | Retry ở client/service với idempotency policy. |
| Không test fallback/unknown error | Lỗi mới có thể lộ detail qua default handler. | Test exhaustive mapping và generic fallback. |

## 15. Checklist review

- [ ] Có một exception handler có thẩm quyền ở ranh giới HTTP.
- [ ] Error taxonomy nội bộ dùng type/code ổn định; không phân loại bằng chuỗi message.
- [ ] Mapping table xác định status, public code, title và header cho từng nhóm lỗi.
- [ ] Exception không nhận diện luôn map thành response 500 chung.
- [ ] Response dùng DTO allowlist/Problem Details; không serialize exception object.
- [ ] Không trả stack trace, SQL, path, hostname, upstream body, token, cookie hoặc raw input.
- [ ] Validation response chỉ chứa field path/reason code đã kiểm tra và có giới hạn.
- [ ] 401 có `WWW-Authenticate`; 405 có `Allow`; header retry/cache được tạo theo policy.
- [ ] 401/403/404 được chọn theo authentication, authorization và resource visibility policy.
- [ ] Status trong response body khớp status HTTP; content type chính xác.
- [ ] JSON được serialize bằng serializer; HTML error page encode theo context.
- [ ] Correlation ID được validate/sinh bởi server và không được coi là credential.
- [ ] Log nội bộ có redaction, access control, retention và byte limits.
- [ ] Database/upstream errors được chuyển qua adapter; không trả message thô.
- [ ] Handler kiểm tra response đã gửi; streaming failure được abort an toàn.
- [ ] Retry policy nằm ở service/client và có xét idempotency; mapper không retry.
- [ ] Có unit test cho mọi mapping và unknown fallback.
- [ ] Có integration test qua HTTP stack, auth filters, serializer và production configuration.
- [ ] Có security test xác nhận không rò rỉ canary secret, stack, SQL, path hoặc raw request.
- [ ] Có test cho log redaction, logger failure, header semantics và response cache policy.

## Kết luận

Exception mapping tập trung tạo một hợp đồng lỗi nhất quán tại ranh giới HTTP và ngăn chi tiết nội bộ rò rỉ ra API. Hãy phân loại exception bằng type/code ổn định, map từng nhóm sang status và public error code đã định nghĩa, chỉ trả DTO allowlist và dùng response 500 chung cho lỗi không nhận diện. Log nội bộ có thể giữ chi tiết điều tra nhưng phải có redaction, quyền truy cập và giới hạn. Kiểm thử cần bao phủ bảng mapping, header chuẩn, validation detail, unknown fallback, response đã bắt đầu, log và các đường đi authentication/authorization. Khi thêm error type mới, build/test phải buộc cập nhật mapping để không xuất hiện một đường lỗi chưa được kiểm soát.
