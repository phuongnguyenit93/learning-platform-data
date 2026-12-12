# Xác minh mã lỗi và tránh lộ thông tin qua response

> **Chương:** Xác thực và phân quyền  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Phạm vi:** Học thiết kế kiểm thử tích hợp để xác minh tương tác thật giữa API, service, database, messaging và phụ thuộc bên ngoài. Thực hành JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu nhằm tạo bộ test ổn định trong CI.

## Mục tiêu học tập

Sau khi hoàn thành bài học, bạn có thể:

1. Phân biệt đúng **401 Unauthorized**, **403 Forbidden**, **404 Not Found** và các mã lỗi lân cận theo **authentication**, **authorization**, che giấu sự tồn tại của tài nguyên và hợp đồng nghiệp vụ.
2. Thiết kế **error response an toàn**, có mã lỗi máy đọc được, không rò token, mật khẩu, thông tin người dùng, tên bảng, SQL, exception stack trace hoặc thông tin nội bộ hệ thống.
3. Giải thích vai trò của **WWW-Authenticate**, Bearer token, **OAuth2 Resource Server**, kiểm tra chữ ký, issuer, audience, thời hạn token, scopes và tenant ownership.
4. Thiết kế test phát hiện **user enumeration**, **resource enumeration**, khác biệt response không mong muốn, timing leak và lỗi phân quyền trong truy vấn lồng nhau hoặc tài nguyên đa tenant.
5. Dùng **JUnit Jupiter, Spring Security, Spring TestContext, MockMvc và PostgreSQL Testcontainers** để kiểm tra token thật, filter chain thật, database thật và trạng thái sau các request được cấp quyền hoặc bị từ chối.
6. Phân biệt bài test dùng **@WithMockUser/jwt()** với bài test xác minh **JWT signature/claims**; tránh false positive do bypass lớp xác thực.
7. Xây ma trận test cho các error branches, chuẩn hóa fixture, cleanup, log/trace và chạy CI ổn định mà không hiển thị dữ liệu bí mật.

## 1. Vì sao mã lỗi và nội dung response là một phần của bảo mật?

Xét Inventory Service có API:

~~~http
GET /api/stocks/SKU-42
Authorization: Bearer eyJ...
~~~

Hai tài khoản thuộc **tenant-A** và **tenant-B** cùng có quyền xem kho trong tenant của họ. SKU-42 tồn tại trong tenant-A. Nếu người dùng tenant-B gọi API với SKU đó, server nên trả gì?

Một implementation sơ suất trả:

~~~json
{
  "error": "Access denied",
  "detail": "SKU-42 belongs to tenant-A, owner=user-1883"
}
~~~

Mặc dù hệ thống **không trả số lượng hàng**, response đã làm lộ **sự tồn tại của SKU**, **tenant sở hữu** và **ID người dùng**. Kẻ tấn công có thể dò hàng nghìn SKU để xây danh mục dữ liệu của tenant khác.

Một lỗi khác: token hết hạn và server trả nguyên stack trace:

~~~text
org.springframework.security.oauth2.jwt.JwtValidationException:
JWT expired at 2026-11-15T03:22:11Z
subject=admin@example.internal, kid=prod-key-2
at com.example.inventory.security.JwtVerifier...
~~~

Response này cho biết cấu trúc code, danh tính, thông tin vận hành và có thể vô tình chứa dữ liệu bí mật. **Trả đúng HTTP status là cần thiết nhưng chưa đủ**: cả **body, headers, thời điểm và sự khác biệt giữa các trường hợp lỗi** đều có thể tiết lộ thông tin.

### 1.1. Ba câu hỏi bắt buộc trước khi viết test

- **Ai đang gọi?** Request đã được xác thực chưa, token có hợp lệ không?
- **Người đó được làm gì?** Có scope/role/quyền trên tài nguyên thuộc đúng tenant không?
- **Client được phép biết điều gì qua lỗi?** Có được biết resource tồn tại không? Có được biết tài khoản email đã đăng ký không?

Kiểm thử tích hợp phải xác minh đồng thời **quyết định truy cập**, **response contract** và **việc không có side effect** khi bị từ chối.

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Security filter chain]
    B --> C{Token hợp lệ?}
    C -->|Không| D[401 + thông điệp công khai an toàn]
    C -->|Có| E{Có quyền trên endpoint?}
    E -->|Không| F[403 theo chính sách]
    E -->|Có| G[Controller / Service]
    G --> H{Tài nguyên thuộc tenant?}
    H -->|Không| I[404 chung: không tiết lộ tồn tại]
    H -->|Có| J[(PostgreSQL)]
    J --> K[2xx hoặc lỗi nghiệp vụ đã được chuẩn hóa]
~~~

Sơ đồ là **một policy minh họa**, không phải quy tắc “mọi ứng dụng bắt buộc trả 404 khi resource không thuộc tenant”. Có API được phép thông báo 403 cho resource đã biết; điều quan trọng là policy phải **chủ đích, thống nhất và được kiểm tra**.

## 2. 401, 403, 404: ba ý nghĩa dễ bị đánh tráo

### 2.1. 401 Unauthorized thực chất là yêu cầu xác thực

Mặc dù tên mã là **Unauthorized**, HTTP **401** thường có nghĩa client **chưa cung cấp thông tin xác thực hợp lệ** cho tài nguyên cần được bảo vệ. Ví dụ:

- Không gửi Authorization header khi endpoint bắt buộc Bearer.
- Gửi JWT chữ ký không hợp lệ.
- Gửi JWT đã hết hạn hoặc chưa tới thời điểm hợp lệ.
- Gửi token có issuer/audience không phù hợp với resource server.

Một response minh họa:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="inventory"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Authentication is required",
  "code": "AUTHENTICATION_REQUIRED"
}
~~~

Theo HTTP authentication framework, một response **401** nên chứa **WWW-Authenticate** với challenge phù hợp. Với Bearer theo OAuth2, challenge có thể chứa **realm**, hoặc khi token thực sự không hợp lệ có thể có **error="invalid_token"**; nhưng **không cần gửi lý do kỹ thuật chi tiết**, timestamp nội bộ, claim values hoặc bí mật.

### 2.2. 403 Forbidden: đã xác thực nhưng không được phép

Người dùng có JWT hợp lệ nhưng chỉ có **inventory.read**, rồi gọi endpoint đòi hỏi **inventory.write**:

~~~http
POST /api/stocks/SKU-42/reserve
Authorization: Bearer <valid-read-only-token>
Content-Type: application/json

{"quantity": 2}
~~~

Kết quả minh họa:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Forbidden",
  "status": 403,
  "detail": "You are not allowed to perform this operation",
  "code": "ACCESS_DENIED"
}
~~~

Trong Bearer-token flow, khi quyền scope không đủ, header **WWW-Authenticate** có thể thêm **error="insufficient_scope"** phù hợp RFC 6750. Không nên tự công khai tất cả roles, scopes nhạy cảm hoặc policy internals trong body chỉ để “giúp client sửa lỗi”.

### 2.3. 404 Not Found có thể được dùng để che giấu resource

Trong API đa tenant:

~~~text
Stock SKU-A tồn tại trong tenant-A.
Token của tenant-B có scope inventory.read.
GET /api/stocks/SKU-A
~~~

Nếu policy quy định **không được xác nhận sự tồn tại của tài nguyên tenant khác**, response 404 chung có thể phù hợp:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404,
  "detail": "Resource not found",
  "code": "RESOURCE_NOT_FOUND"
}
~~~

Khi tenant-B truy cập một SKU **thật sự không tồn tại**, response cần **không tiết lộ khác biệt hữu ích** so với trường hợp SKU thuộc tenant-A: cùng status, cùng mã lỗi, cùng thông điệp công khai, không có field **ownerTenant** hay **exists=true**.

**404 không thay thế 401.** Nếu endpoint bắt buộc xác thực, request **không có token** vẫn thường phải nhận 401 trước khi xét tài nguyên. Việc trả 404 cho mọi request vô danh là một policy đặc thù, không thể coi là mặc định chuẩn.

### 2.4. Bảng quyết định truy cập

| Điều kiện | Status thường chọn | Mã công khai minh họa | Có được lộ dữ liệu? |
|---|---:|---|---|
| Thiếu Bearer token | **401** | AUTHENTICATION_REQUIRED | Không lộ resource hoặc claim |
| Token hỏng chữ ký/hết hạn | **401** | AUTHENTICATION_REQUIRED | Không lộ nguyên nhân crypto chi tiết |
| JWT hợp lệ, thiếu scope | **403** | ACCESS_DENIED | Không lộ những scopes/roles bí mật |
| JWT hợp lệ, scope đúng, tenant khác | **404** theo policy ví dụ | RESOURCE_NOT_FOUND | Không lộ tài nguyên thuộc tenant khác |
| JWT hợp lệ, scope đúng, SKU không có | **404** | RESOURCE_NOT_FOUND | Không lộ tenant/ID nội bộ |
| JWT hợp lệ, scope và tenant đúng | **200** | Không có error | Trả đúng các field đã được phép |

**Không chỉ test “403 khác 401”**. Cần kiểm tra **WWW-Authenticate**, body, headers caching, DB state và các trường hợp có thể bị dùng để suy đoán tài nguyên.

## 3. Các mã HTTP khác vẫn quan trọng trong flow xác thực/phân quyền

| Status | Ý nghĩa trong một API ví dụ | Điều cần tránh |
|---|---|---|
| **400 Bad Request** | JSON hỏng, input sai kiểu hoặc validation thất bại | Phản chiếu lại giá trị nhạy cảm đã gửi |
| **401 Unauthorized** | Chưa xác thực hợp lệ | Trả 403 khi chỉ thiếu credential mà không có chủ đích |
| **403 Forbidden** | Không có quyền thao tác | Liệt kê policies/roles bí mật hoặc owner data |
| **404 Not Found** | Không có resource hoặc chủ động che giấu sự tồn tại | Response khác biệt giữa absent/foreign resource |
| **405 Method Not Allowed** | Route không hỗ trợ HTTP method | Trộn lỗi method với quyền truy cập không nhất quán |
| **409 Conflict** | Xung đột trạng thái nghiệp vụ, version/idempotency | Gọi tất cả xung đột là “access denied” |
| **415 Unsupported Media Type** | Content-Type không được hỗ trợ | Trả stack trace của deserializer |
| **422 Unprocessable Content** | Dữ liệu đúng cú pháp nhưng không xử lý được về mặt ngữ nghĩa theo contract | Dùng 400/422 lẫn lộn giữa clients |
| **429 Too Many Requests** | Rate limit / chống brute force khi policy sử dụng | Cho biết chính xác tài khoản nào đã tồn tại qua khác biệt rate limit |
| **500 Internal Server Error** | Lỗi kỹ thuật không dự kiến | Đưa SQLException, JWT secret, stack trace vào response |
| **502/503/504** | Gateway/dependency không sẵn sàng hoặc timeout theo topology | Tự báo “database password sai” cho client |

Không có một mã lỗi toàn cục bắt buộc cho mọi validation nghiệp vụ. Ví dụ **quantity=0** có thể là **400** nếu ứng dụng chọn Bean Validation; **không đủ hàng** có thể là **409**. Quan trọng là **contract nhất quán** và test đúng tầng phát sinh lỗi.

### 3.1. 401 không phải “resource chưa tồn tại”

Với token hợp lệ và SKU không tồn tại, trả **401** chỉ vì database query không tìm được row là sai về semantics. Client dễ hiểu lầm phải đăng nhập lại; retry credential không giải quyết được.

### 3.2. 403 không thay cho tất cả lỗi nghiệp vụ

Stock còn 1 đơn vị nhưng user có quyền reserve và yêu cầu 2 đơn vị: **409 OUT_OF_STOCK** hoặc lỗi nghiệp vụ tương ứng, không phải **403 ACCESS_DENIED**. Nếu ứng dụng trả 403 cho mọi lỗi, frontend không phân biệt được **thiếu quyền** với **xung đột tài nguyên**.

### 3.3. Khi 429 có thể thành kênh dò tài khoản

Nếu login trả 429 chỉ cho email tồn tại, còn email vắng mặt luôn trả 401, attacker có thể suy đoán email đã đăng ký. Policy rate limit nên được thiết kế theo tín hiệu phù hợp (IP, client, account identifier đã chuẩn hóa, risk context), nhưng **không biến HTTP response thành oracle** xác nhận danh tính.

### 3.4. Rate limit không phải authorization

Một request vượt quota có thể nhận **429**, nhưng điều này không chứng minh người gọi có quyền truy cập resource. Nếu hệ thống có cả authentication, authorization và throttling, **thứ tự middleware** quyết định mã nào được trả trước; cần test theo threat model, không giả định mọi 429 phải đi sau 403.

## 4. Chuẩn hóa error response bằng Problem Details

### 4.1. Hợp đồng lỗi cho API HTTP JSON

RFC 9457 định nghĩa định dạng **Problem Details for HTTP APIs**, thường dùng media type **application/problem+json**. Các field chuẩn gồm:

| Field | Vai trò | Ví dụ |
|---|---|---|
| **type** | URI xác định loại problem; mặc định có thể **about:blank** | **about:blank** |
| **title** | Tên ngắn, tương đối ổn định | **Forbidden** |
| **status** | HTTP status tương ứng | **403** |
| **detail** | Diễn giải công khai cho instance này | **You are not allowed to perform this operation** |
| **instance** | Định danh occurrence, có thể bỏ qua | **/api/stocks/SKU-42** (cân nhắc privacy) |
| **code** | Extension riêng của ứng dụng, máy đọc được | **ACCESS_DENIED** |
| **traceId** | Extension phục vụ hỗ trợ/quan sát khi có policy | Correlation ID ngẫu nhiên, không phải session token |

**code** không phải field bắt buộc của RFC 9457; đây là extension contract của ứng dụng. Nếu công bố một tập error codes cho client, nên giữ chúng **ổn định qua thay đổi message** và có schema/documentation rõ.

~~~json
{
  "type": "about:blank",
  "title": "Forbidden",
  "status": 403,
  "detail": "You are not allowed to perform this operation",
  "code": "ACCESS_DENIED"
}
~~~

Không nên đưa **instance** chứa query string có access token, user email hoặc dữ liệu nhạy cảm mà chưa kiểm soát; một vài framework tự lấy request path, cần đánh giá cả URL và cách reverse proxy ghi log.

### 4.2. Body không được là bản sao exception.toString()

Ví dụ không an toàn:

~~~java
@ExceptionHandler(Exception.class)
ResponseEntity<String> unsafe(Exception ex) {
    return ResponseEntity.status(500).body(ex.toString());
}
~~~

Exception có thể chứa:

- SQL statement, tên bảng/cột, JDBC URL.
- Nội dung JWT, username/email, request payload.
- Địa chỉ nội bộ, hostname, port, tên cluster/namespace.
- Tên class/package, stack trace, phiên bản thư viện.
- Chi tiết validation chứa **rejected value** của trường nhạy cảm.

Lỗi kỹ thuật cần được ghi vào **server-side logs** với chính sách redaction và access control, không đưa nguyên văn vào body công khai.

### 4.3. Error code ổn định hơn raw message

Một frontend có thể xử lý:

~~~text
AUTHENTICATION_REQUIRED → yêu cầu xác thực
ACCESS_DENIED           → thông báo không có quyền
RESOURCE_NOT_FOUND      → màn hình không tìm thấy
INVALID_REQUEST         → kiểm tra lại input
OUT_OF_STOCK            → chọn quantity nhỏ hơn
INTERNAL_ERROR          → thông báo thử lại an toàn
~~~

Nên assert **status + code + điều kiện bảo mật**, không dùng so khớp toàn bộ câu tiếng Anh trừ khi message là một phần contract cố ý. Internationalization có thể đổi **detail** theo locale, trong khi **code** giữ nguyên.

### 4.4. Headers cũng có thể tiết lộ hoặc lưu dữ liệu nhạy cảm

Trên các response chứa thông tin nhạy cảm hoặc security errors, cần xem xét:

- **Cache-Control: no-store** để yêu cầu cache không lưu response.
- **WWW-Authenticate** phù hợp cho 401/Bearer challenge.
- **Content-Type: application/problem+json** khi trả Problem Details.
- **Set-Cookie**: không phát token/cookie vô tình trong error response.
- **Access-Control-Allow-Origin/Allow-Credentials**: CORS không được trở thành **\*** cho request có credentials theo cách trái chuẩn.
- **Location/Refresh/redirect target**: không phản chiếu open redirect hoặc token trong URL.
- **X-Request-Id/traceparent**: correlation metadata không mang credential/PII.

**Cache-Control là một lớp bảo vệ bổ sung**, không phải công cụ thay thế authorization. Một CDN/proxy cấu hình sai vẫn có thể rò dữ liệu nếu cache key bỏ qua tenant hoặc Authorization.

## 5. Những kênh rò thông tin phải đưa vào threat model

### 5.1. Resource enumeration qua status và body

Kẻ tấn công đoán SKU theo dãy:

~~~text
SKU-0001 → 404 RESOURCE_NOT_FOUND
SKU-0002 → 403 YOU_ARE_NOT_THE_OWNER
SKU-0003 → 404 RESOURCE_NOT_FOUND
~~~

Sự khác nhau giữa **403** và **404** đã cho biết SKU-0002 tồn tại nhưng không thuộc caller, ngay cả khi body không chứa owner ID. Nếu policy là **conceal existence**, phải làm cho **forbidden resource** và **absent resource** không phân biệt được qua thông tin công khai trong phạm vi có thể kiểm soát.

Với một mô hình nhất quán, không chỉ trả 404 trong controller; **query dữ liệu cũng phải lọc theo tenant**. Nếu code làm **findBySku(sku)** rồi kiểm tra tenant, nó có thể tạo khác biệt ở timing, logs hoặc lỗi xảy ra trong quá trình load entity. Truy vấn **WHERE tenant_id = :tenant AND sku = :sku** thường là ranh giới rõ hơn.

### 5.2. User enumeration qua login/registration/reset-password

Hai response sau là một oracle về danh tính:

~~~json
{"code":"EMAIL_NOT_REGISTERED","detail":"No account for alice@example.com"}
~~~

~~~json
{"code":"WRONG_PASSWORD","detail":"Password does not match for alice@example.com"}
~~~

Nếu attacker thử hàng triệu email, họ có thể xác định danh sách tài khoản thật. Với endpoint login nhạy cảm, thường nên thống nhất thông điệp công khai như **“Invalid credentials”** cho tên đăng nhập và mật khẩu sai; với endpoint yêu cầu khôi phục mật khẩu, có thể trả cùng response kiểu **“If the account exists, instructions will be sent”**.

Không được nhầm **thống nhất response** với cho phép brute force: cần rate limiting, lockout/risk controls phù hợp, audit và giám sát tấn công; đồng thời phải tránh việc các biện pháp này vô tình làm lộ sự tồn tại của account.

### 5.3. Header, redirect, cookie và trace metadata

Đừng chỉ tìm rò rỉ trong JSON body:

- **Location: /users/actual-internal-id** có thể làm lộ danh tính qua redirect.
- **WWW-Authenticate** mang mô tả JWT parser exception quá chi tiết.
- **Set-Cookie** xuất hiện khi authentication thất bại dù không có chủ đích.
- **Retry-After** hoặc rate-limit header khác nhau theo account tồn tại.
- **X-Debug-Error**, **Server**, **X-Powered-By**, stack trace headers tiết lộ framework/môi trường.
- Một lỗi phản chiếu **Authorization: Bearer ...** trong body hoặc logging headers.

Trong integration test, kiểm tra **headers và body**; với hệ thống có proxy/gateway, cần chạy thêm test tại **điểm ingress công khai** thay vì chỉ MockMvc.

### 5.4. Timing và kích thước response

Ngay cả khi status/body giống nhau, **thời gian phản hồi** có thể khác đáng kể nếu nhánh “user tồn tại” kiểm tra mật khẩu bằng thuật toán tốn CPU còn nhánh không tồn tại trả ngay. Tương tự, truy vấn dữ liệu tenant khác có thể đi qua các phép join đắt hơn so với resource vắng mặt.

Không thể chứng minh **không có timing leak** chỉ bằng một JUnit assertion “thời gian chênh nhau dưới 1 ms” trên CI nhiều tải. Cần:

1. Xác định tài nguyên bị dò và mức độ nhạy cảm.
2. Giảm các khác biệt dễ tránh, ví dụ một đường kiểm tra mật khẩu giả tương đương khi user không tồn tại theo thiết kế auth.
3. Đánh giá phân phối latency qua nhiều request trong môi trường đo phù hợp.
4. Kết hợp rate limiting, anti-abuse và logging cảnh báo.
5. Không tạo độ trễ ngẫu nhiên như một cách thay thế thiết kế an toàn; việc thêm **Thread.sleep** có thể gây DoS và vẫn để lại signal.

Kiểm thử tích hợp chức năng nên xác nhận **status/body/headers không phân biệt**, còn đánh giá timing nghiêm túc thuộc suite chuyên biệt, có workload và thống kê phù hợp.

### 5.5. Lỗi validation có thể tiết lộ rejected value

Một response kiểu:

~~~json
{
  "field": "password",
  "rejectedValue": "UserTypedSecret123!",
  "message": "Password is too short"
}
~~~

làm lộ mật khẩu người dùng. Tương tự, client gửi access token, reset token, API key, mã OTP hoặc PII trong JSON có thể bị một thư viện validation tự động phản chiếu.

Nếu cần errors theo field, chỉ đưa **tên field được allowlist** và **mã validation an toàn**; đừng gửi lại rejected value hoặc stack trace.

## 6. Thiết kế ví dụ: API tồn kho đa tenant với JWT Bearer

Để kiểm tra toàn bộ đường tích hợp, ta dùng một ứng dụng Spring Boot gồm:

- HTTP endpoint **GET /api/stocks/{sku}** để đọc tồn kho.
- HTTP endpoint **POST /api/stocks/{sku}/reserve** để giảm tồn kho.
- Spring Security OAuth2 Resource Server xác thực **JWT Bearer** bằng **chữ ký và claim validators**.
- Method security yêu cầu **SCOPE_inventory.read** hoặc **SCOPE_inventory.write**.
- Claim **tenant_id** của JWT đã được xác thực là một input cho policy; mọi truy vấn SQL đều lọc theo tenant.
- PostgreSQL với **PRIMARY KEY (tenant_id, sku)** và **CHECK (available >= 0)**.
- Response lỗi dùng **application/problem+json**, **code** an toàn, không nêu owner tenant.
- JUnit/Spring TestContext/MockMvc gọi qua security filter chain, Testcontainers tạo database thật.

~~~mermaid
flowchart TD
    H[Client Bearer JWT] --> F[SecurityFilterChain]
    F --> V[JwtDecoder: signature / exp / iss / aud]
    V --> A[Scope + tenant policy]
    A --> C[Controller]
    C --> S[Inventory service @Transactional]
    S --> P[(PostgreSQL Testcontainers)]
    F -. 401 / 403 .-> E[Public Problem Details]
    S -. 404 / 409 .-> E
    E --> R[Không lộ tenant, SQL, token, exception]
~~~

### 6.1. Hợp đồng API

| Request | Quyền | Kết quả mong đợi |
|---|---|---|
| GET SKU tồn tại thuộc tenant token | inventory.read | **200** và **sku/available**, không có ownerTenant |
| GET không token | Bất kỳ | **401**, WWW-Authenticate và generic Problem Details |
| GET token chữ ký sai/expired/wrong audience | Bất kỳ | **401**, không nêu chi tiết token |
| GET token hợp lệ thiếu inventory.read | Không có read | **403** |
| GET tenant-B tới SKU thuộc tenant-A | inventory.read | **404**, giống SKU không tồn tại |
| GET SKU thật sự không tồn tại | inventory.read | **404**, cùng public body |
| POST quantity=2 với tenant/scope hợp lệ | inventory.write | **200** và DB giảm đúng 2 |
| POST thiếu inventory.write | Chỉ read | **403**, không có DB mutation |
| POST quantity=0 | inventory.write | **400 INVALID_REQUEST**, không thay DB |
| POST quantity vượt available | inventory.write | **409 OUT_OF_STOCK**, DB không đổi |

Đây là policy ví dụ dùng cho các test tiếp theo. Nếu API thực tế chọn 201/204 cho một command hoặc 422 cho validation, hãy đổi cả contract và test nhất quán, không sao chép mã status vô điều kiện.

### 6.2. Schema PostgreSQL qua migration

~~~sql
CREATE TABLE inventory_stock (
    tenant_id VARCHAR(80) NOT NULL,
    sku VARCHAR(100) NOT NULL,
    available INTEGER NOT NULL
        CONSTRAINT chk_inventory_stock_nonnegative
        CHECK (available >= 0),
    PRIMARY KEY (tenant_id, sku)
);

CREATE INDEX idx_inventory_stock_sku
    ON inventory_stock(sku);
~~~

**PRIMARY KEY (tenant_id, sku)** cho phép nhiều tenant cùng có SKU trùng tên. Nếu một service query chỉ theo sku mà bỏ tenant_id, nó có nguy cơ đọc nhầm dữ liệu. Test cần seed **hai tenant có cùng SKU** để lỗi bỏ tenant filter thật sự bị phát hiện.

**idx_inventory_stock_sku** chỉ là ví dụ index phục vụ các truy vấn theo SKU trên toàn bảng. Trong API tenant-scoped, primary-key index bắt đầu bằng tenant_id đã hỗ trợ các query chính; một index riêng trên sku có chi phí ghi và chỉ nên giữ nếu workload thực cần. Index không thay thế authorization.

### 6.3. DTO công khai không chứa private fields

~~~java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;

record StockResponse(String sku, int available) {}

record ReserveRequest(
    @Min(1) @Max(100) int quantity
) {}

class ResourceNotFoundException extends RuntimeException {
    ResourceNotFoundException() {
        super("Resource not found"); // Không chứa owner/tenant ID.
    }
}

class InsufficientStockException extends RuntimeException {
    InsufficientStockException() {
        super("Insufficient stock");
    }
}
~~~

**Không trả JPA entity hoặc JDBC row nguyên vẹn** nếu chúng chứa tenant ID, cost, audit fields, user IDs hay private metadata. DTO ở ví dụ chỉ công khai **sku** và **available**. Kể cả trường hợp thành công 200, authorization vẫn phải giới hạn nội dung response.

### 6.4. Service thực hiện authorization theo tenant ngay trong SQL

~~~java
import java.util.List;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class InventoryService {
    private final JdbcTemplate jdbc;

    InventoryService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    StockResponse findStock(String tenantId, String sku) {
        List<StockResponse> rows = jdbc.query(
            """
            SELECT sku, available
            FROM inventory_stock
            WHERE tenant_id = ? AND sku = ?
            """,
            (rs, index) -> new StockResponse(
                rs.getString("sku"),
                rs.getInt("available")
            ),
            tenantId, sku
        );
        return rows.stream().findFirst()
            .orElseThrow(ResourceNotFoundException::new);
    }

    @Transactional
    public StockResponse reserve(
            String tenantId, String sku, int quantity) {
        int affected = jdbc.update(
            """
            UPDATE inventory_stock
            SET available = available - ?
            WHERE tenant_id = ?
              AND sku = ?
              AND available >= ?
            """,
            quantity, tenantId, sku, quantity
        );

        if (affected == 1) {
            return findStock(tenantId, sku);
        }

        // Cố ý chỉ kiểm tra trong phạm vi tenant đã xác thực.
        Integer count = jdbc.queryForObject(
            """
            SELECT count(*)
            FROM inventory_stock
            WHERE tenant_id = ? AND sku = ?
            """,
            Integer.class, tenantId, sku
        );
        if (count == null || count == 0) {
            throw new ResourceNotFoundException();
        }
        throw new InsufficientStockException();
    }
}
~~~

**Chú ý về correctness:**

1. **WHERE tenant_id = ? AND sku = ?** chặn truy vấn/ghi vào resource tenant khác ngay tại database statement. Nếu tenant-B đoán đúng SKU của tenant-A, service vẫn xử lý như “không tồn tại”.
2. **UPDATE ... AND available >= quantity** là thao tác có điều kiện trên PostgreSQL thật; không dựa vào cache hoặc check Java tách rời để ngăn giá trị âm.
3. Nếu UPDATE không tác động row nào, câu SELECT tiếp theo phân biệt “SKU không có trong tenant” với “không đủ hàng”. Do concurrency, dữ liệu có thể thay đổi giữa hai statement; nhưng state cuối vẫn được bảo vệ bởi điều kiện UPDATE và CHECK.
4. **@Transactional** áp dụng khi method được gọi thông qua Spring-managed proxy. Không gọi từ một method cùng bean qua self-invocation rồi mặc định có transaction advice.
5. Không ghi tenant_id vào error response. Một thông điệp service-side có nội dung nhạy cảm cũng không được đưa nguyên vào HTTP body.

Ví dụ này chỉ giảm stock, **không tạo reservation record hoặc idempotency key**. Trong nghiệp vụ giữ hàng đầy đủ, cần đặt thêm INSERT reservation, UNIQUE business key và outbox (nếu có) trong cùng transaction; các test authorization vẫn phải xác minh request bị từ chối **không phát sinh bất kỳ side effect** nào.

## 7. Spring Security: filter chain, Bearer token và scope

### 7.1. OAuth2 Resource Server xác minh những gì?

Với **JWT Bearer**, resource server không chỉ đọc JSON từ token rồi tin claim. Nó phải:

1. Xác minh **chữ ký** bằng khóa/thuật toán được tin cậy.
2. Kiểm tra **exp** (hết hạn), **nbf** (chưa có hiệu lực) và các timestamp policy liên quan.
3. Kiểm tra **iss** (issuer) và **aud** (audience) theo resource server contract.
4. Ánh xạ **scope/scp** thành authorities phù hợp, không chỉ dựa vào tên role client tự gửi.
5. Chỉ dùng **tenant_id** và **sub** sau khi token được xác minh; xác định nguồn claim có đáng tin theo quy trình identity provider không.
6. Có chính sách revocation/rotation khi cần; JWT signature hợp lệ không đồng nghĩa token chưa bị thu hồi trong mọi hệ thống.

**Sai lầm phổ biến:** parse Base64URL JWT và lấy **tenant_id** mà không kiểm tra chữ ký. Điều đó cho phép attacker tự sửa claim thành tenant của người khác.

### 7.2. SecurityFilterChain cho REST API stateless Bearer

Ví dụ dùng Spring Boot 3.x/Spring Security 6.x:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.http.HttpServletResponse;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

import java.io.IOException;
import java.util.LinkedHashMap;
import java.util.Map;

@Configuration
@EnableMethodSecurity
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(
            HttpSecurity http,
            ObjectMapper objectMapper) throws Exception {

        http
            // Chỉ cho API stateless dùng Authorization: Bearer.
            // Không sao chép vô điều kiện cho website session/cookie.
            .csrf(csrf -> csrf.disable())
            .sessionManagement(session ->
                session.sessionCreationPolicy(
                    SessionCreationPolicy.STATELESS
                )
            )
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers("/api/**").authenticated()
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .jwt(Customizer.withDefaults())
                .authenticationEntryPoint((request, response, cause) -> {
                    response.setHeader(
                        HttpHeaders.WWW_AUTHENTICATE,
                        "Bearer realm=\"inventory\""
                    );
                    writeSecurityProblem(
                        objectMapper, response, 401,
                        "Unauthorized",
                        "Authentication is required",
                        "AUTHENTICATION_REQUIRED"
                    );
                })
                .accessDeniedHandler((request, response, cause) -> {
                    response.setHeader(
                        HttpHeaders.WWW_AUTHENTICATE,
                        "Bearer realm=\"inventory\", error=\"insufficient_scope\""
                    );
                    writeSecurityProblem(
                        objectMapper, response, 403,
                        "Forbidden",
                        "You are not allowed to perform this operation",
                        "ACCESS_DENIED"
                    );
                })
            )
            .exceptionHandling(errors -> errors
                .authenticationEntryPoint((request, response, cause) -> {
                    response.setHeader(
                        HttpHeaders.WWW_AUTHENTICATE,
                        "Bearer realm=\"inventory\""
                    );
                    writeSecurityProblem(
                        objectMapper, response, 401,
                        "Unauthorized",
                        "Authentication is required",
                        "AUTHENTICATION_REQUIRED"
                    );
                })
                .accessDeniedHandler((request, response, cause) -> {
                    writeSecurityProblem(
                        objectMapper, response, 403,
                        "Forbidden",
                        "You are not allowed to perform this operation",
                        "ACCESS_DENIED"
                    );
                })
            );

        return http.build();
    }

    private static void writeSecurityProblem(
            ObjectMapper mapper,
            HttpServletResponse response,
            int status,
            String title,
            String detail,
            String code) throws IOException {

        response.setStatus(status);
        response.setContentType(MediaType.APPLICATION_PROBLEM_JSON_VALUE);
        response.setCharacterEncoding("UTF-8");
        response.setHeader(HttpHeaders.CACHE_CONTROL, "no-store");

        Map<String, Object> body = new LinkedHashMap<>();
        body.put("type", "about:blank");
        body.put("title", title);
        body.put("status", status);
        body.put("detail", detail);
        body.put("code", code);
        mapper.writeValue(response.getOutputStream(), body);
    }
}
~~~

**Chú giải về cấu hình:**

- **@EnableMethodSecurity** bật xử lý các annotation như **@PreAuthorize**.
- **/api/** yêu cầu authentication; method cụ thể kiểm tra scope.
- **JWT decoder bean** cần được cấu hình bằng issuer/JWK set/khóa tin cậy theo môi trường; test mục 9 dùng khóa RSA thử nghiệm riêng.
- **authenticationEntryPoint** trả 401 an toàn khi authentication không hợp lệ.
- **accessDeniedHandler** trả 403 với nội dung không có thông tin role/tenant.
- **Cache-Control: no-store** được đặt cho security errors trong filter chain.

Ví dụ cấu hình cả callback trong **oauth2ResourceServer** và **exceptionHandling** để mô tả hai đường xử lý security exception thường gặp. Trong sản phẩm thực, nên **gom handler dùng chung thành beans** để tránh lặp code và xác minh filter chain thực sự chọn đúng handler theo security matcher/phiên bản. Trường hợp 403 do scope có thể dùng challenge **insufficient_scope**, còn một AccessDeniedException khác trong filter chain có thể nhận body tương tự nhưng không cùng challenge; nên kiểm tra policy cụ thể qua tests.

**Quan trọng về CSRF:** Disable CSRF ở đây chỉ được chọn cho API dùng Bearer trong Authorization header, không dựa trên cookie session để tự động xác thực. Nếu ứng dụng dùng cookie/session hoặc một kiểu credential browser tự động gửi, **không sao chép csrf.disable()**; phải bảo vệ CSRF và test status/behavior khi thiếu token CSRF theo kiến trúc.

### 7.3. Filter authentication khác method authorization

Đường đi:

~~~text
Bearer JWT invalid
  → Security filter chain trả 401, controller chưa chạy

Bearer JWT valid, thiếu SCOPE_inventory.read
  → @PreAuthorize trả 403

Bearer JWT valid, đủ scope, nhưng SKU chỉ có ở tenant khác
  → Controller → service SQL WHERE tenant_id + sku không tìm thấy
  → ControllerAdvice trả 404 an toàn
~~~

Đây là ba điểm phát sinh lỗi khác nhau. Một **@RestControllerAdvice** không nhất thiết xử lý được exception bị ném trước khi request vào DispatcherServlet; muốn response body nhất quán ở 401/403 cần cấu hình **AuthenticationEntryPoint/AccessDeniedHandler** của Spring Security.

## 8. Controller và ControllerAdvice bảo vệ response

### 8.1. Scope và tenant phải cùng được xác minh

~~~java
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/stocks")
class InventoryController {
    private final InventoryService service;

    InventoryController(InventoryService service) {
        this.service = service;
    }

    @PreAuthorize("hasAuthority('SCOPE_inventory.read')")
    @GetMapping("/{sku}")
    StockResponse get(
            @PathVariable String sku,
            @AuthenticationPrincipal Jwt jwt) {
        return service.findStock(tenantFrom(jwt), sku);
    }

    @PreAuthorize("hasAuthority('SCOPE_inventory.write')")
    @PostMapping("/{sku}/reserve")
    StockResponse reserve(
            @PathVariable String sku,
            @Valid @RequestBody ReserveRequest input,
            @AuthenticationPrincipal Jwt jwt) {
        return service.reserve(
            tenantFrom(jwt), sku, input.quantity()
        );
    }

    private String tenantFrom(Jwt jwt) {
        String tenantId = jwt.getClaimAsString("tenant_id");
        if (tenantId == null || tenantId.isBlank()) {
            // Fail closed. Không lấy tenant từ header/query param do
            // caller tự cung cấp khi JWT thiếu trusted tenant claim.
            throw new AccessDeniedException("Tenant claim required");
        }
        return tenantId;
    }
}
~~~

Tầng controller xác định **tenant từ JWT đã xác minh**, không từ một header kiểu **X-Tenant-Id** do client tự khai báo. Service lọc tenant ngay trong SQL. Một user có **inventory.read** nhưng token không có tenant_id phải được từ chối, không rơi về chế độ “xem tất cả tenants”.

**Không lộ thông điệp của AccessDeniedException:** string nội bộ **Tenant claim required** phục vụ code/log; public error do security handler tạo vẫn là **ACCESS_DENIED** chung.

### 8.2. Xử lý lỗi nghiệp vụ với ProblemDetail

~~~java
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ApiErrorAdvice {

    @ExceptionHandler(ResourceNotFoundException.class)
    ResponseEntity<ProblemDetail> notFound(
            ResourceNotFoundException exception) {
        return problem(
            HttpStatus.NOT_FOUND,
            "Resource not found",
            "RESOURCE_NOT_FOUND"
        );
    }

    @ExceptionHandler(InsufficientStockException.class)
    ResponseEntity<ProblemDetail> outOfStock(
            InsufficientStockException exception) {
        return problem(
            HttpStatus.CONFLICT,
            "Not enough stock",
            "OUT_OF_STOCK"
        );
    }

    @ExceptionHandler({
        MethodArgumentNotValidException.class,
        HttpMessageNotReadableException.class
    })
    ResponseEntity<ProblemDetail> invalidRequest(Exception exception) {
        return problem(
            HttpStatus.BAD_REQUEST,
            "Request is invalid",
            "INVALID_REQUEST"
        );
    }

    private ResponseEntity<ProblemDetail> problem(
            HttpStatus status, String safeDetail, String code) {
        ProblemDetail body =
            ProblemDetail.forStatusAndDetail(status, safeDetail);
        body.setTitle(status.getReasonPhrase());
        body.setProperty("code", code);

        return ResponseEntity
            .status(status)
            .contentType(MediaType.APPLICATION_PROBLEM_JSON)
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}
~~~

Trong ví dụ, advice chỉ xử lý những exception đã công bố. **Không viết một handler catch-all** rồi trả **exception.getMessage()** cho mọi loại exception. Các lỗi không dự kiến phải được ghi server-side và trả **500** an toàn theo cơ chế error handling tập trung của hệ thống; nếu thêm catch-all, phải đặc biệt tránh chặn mất **AccessDeniedException**, lỗi authentication và những exception HTTP chuyên biệt.

**@Valid** trên DTO bảo vệ giới hạn quantity trong **controller**, nhưng không thay SQL constraint hoặc kiểm tra domain/service khi một code path khác gọi service trực tiếp. Test cần xác nhận cả status 400 và **DB không đổi**.

### 8.3. Tại sao không trả trực tiếp tên trường nội bộ?

Một error từ PostgreSQL có thể nói:

~~~text
ERROR: new row for relation "inventory_stock"
violates check constraint "chk_inventory_stock_nonnegative"
Detail: Failing row contains (tenant-A, SKU-42, -1).
~~~

Đây có thể là thông tin hữu ích **trong log nội bộ có kiểm soát**, nhưng không phù hợp để đưa nguyên văn cho client. Client có thể chỉ cần **409 OUT_OF_STOCK** nếu lỗi đã được ánh xạ đúng nghiệp vụ, hoặc **500 INTERNAL_ERROR** nếu đây là lỗi không dự kiến.

**Đừng ánh xạ mọi database exception thành OUT_OF_STOCK.** Một lỗi thiếu bảng, sai JDBC credentials hoặc connection refused không phải hết hàng. Hãy phân loại an toàn, đồng thời giữ nguyên nhân thực trong hệ thống quan sát nội bộ.

### 8.4. ControllerAdvice không thay thế SecurityFilterChain

| Nơi sinh lỗi | Cơ chế phù hợp | Ví dụ |
|---|---|---|
| Chưa xác thực, Bearer token không hợp lệ | **AuthenticationEntryPoint** | 401 |
| Người gọi đã xác thực nhưng thiếu scope | **AccessDeniedHandler** | 403 |
| Service không tìm thấy resource trong tenant | **@RestControllerAdvice** | 404 |
| Bean Validation trong controller | **@RestControllerAdvice** | 400 |
| Không đủ stock ở service | **@RestControllerAdvice** | 409 |
| Hạ tầng/JDBC bất ngờ lỗi | Error handler an toàn + server logs | 500/503 theo phân loại |

Lựa chọn **một định dạng Problem Details nhất quán** có thể cần phối hợp giữa những cơ chế trên, bởi filter chain chạy trước MVC.

## 9. Kiểm thử JWT thật thay vì chỉ dựng Authentication giả

### 9.1. Hai loại test trả lời hai câu hỏi khác nhau

Một test Spring Security thường dùng:

~~~java
mockMvc.perform(
    get("/api/stocks/SKU-42")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_inventory.read")
        ))
);
~~~

**jwt()** ở đây là security request post-processor trong **spring-security-test**. Nó dựng Authentication/Jwt cho request trong test, hữu ích để kiểm tra authorization policies và controller. Nhưng nó **không phải bằng chứng một JWT bị sửa chữ ký sẽ bị decoder từ chối**. Tương tự, **@WithMockUser** không chứng minh thật việc xác minh chữ ký, issuer, audience hoặc TTL của Bearer token.

Để kiểm tra lớp xác thực, hãy tạo **JWT có chữ ký thật** bằng khóa RSA test, gửi chúng qua header **Authorization: Bearer ...** và để Spring Security filter chain cùng **JwtDecoder** thực tế xử lý.

### 9.2. Những điều kiện token tối thiểu cần test

| Case | Chữ ký | Issuer | Audience | Thời hạn | Scope | Kỳ vọng |
|---|---|---|---|---|---|---|
| Token hợp lệ | Đúng | Đúng | Đúng | Còn hạn | inventory.read | Có thể GET trong tenant |
| Không gửi token | Không có | — | — | — | — | 401 |
| Tampered token | Sai | Có thể đúng | Có thể đúng | Có thể đúng | Bất kỳ | 401 |
| Token hết hạn | Đúng | Đúng | Đúng | Quá exp | Bất kỳ | 401 |
| Token chưa hiệu lực | Đúng | Đúng | Đúng | nbf ở tương lai | Bất kỳ | 401 |
| Sai issuer | Đúng | Sai | Đúng | Còn hạn | Bất kỳ | 401 |
| Sai audience | Đúng | Đúng | Sai | Còn hạn | Bất kỳ | 401 |
| Thiếu scope read | Đúng | Đúng | Đúng | Còn hạn | Chỉ write | 403 khi GET |
| Thiếu tenant claim | Đúng | Đúng | Đúng | Còn hạn | read | 403 theo policy |
| Tenant khác | Đúng | Đúng | Đúng | Còn hạn | read | 404 khi resource thuộc tenant khác theo policy |

Nếu resource server chỉ kiểm tra **chữ ký** mà không validate **issuer/audience** theo hợp đồng, một token hợp lệ dành cho hệ thống khác có thể bị chấp nhận không đúng mục đích. Test cần minh bạch có hoặc không có các validators đó.

### 9.3. Test JWT signing keys và decoder thật

Trong test profile, có thể dùng khóa RSA **chỉ tồn tại trong test JVM**. Ví dụ sử dụng Nimbus JOSE + JWT qua Spring Security OAuth2 JWT support:

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.interfaces.RSAPrivateKey;
import java.security.interfaces.RSAPublicKey;

import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.source.ImmutableJWKSet;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2Error;
import org.springframework.security.oauth2.core.OAuth2TokenValidator;
import org.springframework.security.oauth2.core.OAuth2TokenValidatorResult;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusJwtDecoder;
import org.springframework.security.oauth2.jwt.NimbusJwtEncoder;

@TestConfiguration(proxyBeanMethods = false)
class IntegrationJwtKeys {

    @Bean
    KeyPair integrationKeyPair() throws Exception {
        KeyPairGenerator generator =
            KeyPairGenerator.getInstance("RSA");
        generator.initialize(2048);
        return generator.generateKeyPair();
    }

    @Bean
    JwtEncoder jwtEncoder(KeyPair integrationKeyPair) {
        RSAKey rsa = new RSAKey.Builder(
                (RSAPublicKey) integrationKeyPair.getPublic())
            .privateKey(
                (RSAPrivateKey) integrationKeyPair.getPrivate()
            )
            .keyID("integration-key")
            .build();

        return new NimbusJwtEncoder(
            new ImmutableJWKSet<>(new JWKSet(rsa))
        );
    }

    @Bean
    JwtDecoder jwtDecoder(KeyPair integrationKeyPair) {
        NimbusJwtDecoder decoder = NimbusJwtDecoder
            .withPublicKey(
                (RSAPublicKey) integrationKeyPair.getPublic()
            )
            .build();

        OAuth2TokenValidator<Jwt> issuer =
            JwtValidators.createDefaultWithIssuer(
                "https://issuer.test.invalid"
            );

        OAuth2TokenValidator<Jwt> audience = jwt ->
            jwt.getAudience().contains("inventory-api")
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(
                    new OAuth2Error(
                        "invalid_token",
                        "Audience validation failed",
                        null
                    )
                );

        decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(
                issuer, audience
            )
        );
        return decoder;
    }
}
~~~

**Đặc tính của test này:**

- Khóa RSA 2048-bit được sinh trong test, **không phải private key production**.
- Decoder kiểm tra **chữ ký RS256** bằng public key; token bị sửa không còn hợp lệ.
- **JwtValidators.createDefaultWithIssuer(...)** kết hợp kiểm tra thời gian và issuer theo Spring Security version hỗ trợ.
- Validator thứ hai kiểm tra **audience=inventory-api** do ứng dụng này yêu cầu.
- **issuer.test.invalid** là địa chỉ giả định dùng trong test, không gọi một Identity Provider thật.

**Giới hạn:** Bài test này xác minh crypto/claims **tại JwtDecoder**, nhưng không kiểm tra quy trình discovery/JWKS fetch/rotation từ một OpenID Provider thực. Để kiểm tra JWKS rotation hoặc provider behavior, cần thêm integration test với IdP/test issuer có API/JWK set phù hợp. Không dùng khóa test ngoài test environment.

### 9.4. Sinh token hợp lệ cho JUnit test

Ví dụ helper dùng **JwtEncoder** trong class test:

~~~java
import java.time.Instant;
import java.util.List;

import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.JwsHeader;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;

private String token(
        String tenant,
        String scope,
        String issuer,
        String audience,
        Instant expiresAt) {
    Instant now = Instant.now();
    // Giữ issuedAt trước expiresAt cả ở test expired token.
    Instant issued = expiresAt.isBefore(now)
        ? expiresAt.minusSeconds(300)
        : now.minusSeconds(60);

    JwtClaimsSet.Builder claims = JwtClaimsSet.builder()
        .issuer(issuer)
        .subject("integration-user")
        .issuedAt(issued)
        .expiresAt(expiresAt)
        .audience(List.of(audience))
        .claim("scope", scope);

    if (tenant != null) {
        claims.claim("tenant_id", tenant);
    }

    JwsHeader header = JwsHeader.with(SignatureAlgorithm.RS256)
        .keyId("integration-key")
        .build();

    return jwtEncoder.encode(
        JwtEncoderParameters.from(header, claims.build())
    ).getTokenValue();
}
~~~

Đoạn helper dùng một **JwtEncoder** đã inject trong class test. Khi test expired token, đặt **expiresAt đủ xa trong quá khứ** để vượt qua clock skew mặc định của JwtTimestampValidator; nếu chỉ hết hạn 1–2 giây, một decoder có clock skew có thể vẫn chấp nhận. Với **nbf**, thêm claim **notBefore(Instant...)** theo API JwtClaimsSet khi cần kiểm tra token chưa hiệu lực.

### 9.5. Vì sao không dùng JWT của tài khoản thật trong fixtures?

Không lưu production JWT, refresh token, private key, client secret hoặc credential thật vào source code/test resources. CI artifacts, console log hoặc screenshot có thể bị lưu dài hạn và chia sẻ rộng.

Thay thế:

- Token do test ký bằng ephemeral key.
- Secret giả có cấu trúc không trùng secret thật để kiểm tra redaction.
- Test users/tenants tách biệt và dữ liệu hoàn toàn giả.
- CI secrets dùng secret manager khi cần kết nối một provider test bên ngoài.
- Không in JWT đã sinh ra trong assertion message hoặc log.

Một bài test đúng phải **không cần đọc bất kỳ dữ liệu bí mật của người dùng thật**.

## 10. JUnit integration test xuyên SecurityFilterChain → service → PostgreSQL

### 10.1. Test environment và dependency giả định

Ví dụ sử dụng:

- **spring-boot-starter-web**, **spring-boot-starter-security**.
- **spring-boot-starter-oauth2-resource-server** và JWT decoder/JWT encoder support.
- **spring-boot-starter-jdbc**, PostgreSQL JDBC driver.
- **spring-boot-starter-validation** để @Valid/@Min/@Max được thực thi.
- **spring-boot-starter-test**, **spring-security-test**, JUnit Jupiter.
- **Testcontainers PostgreSQL** cùng JUnit extension.
- Flyway/Liquibase hoặc cơ chế migration đã tạo bảng **inventory_stock**.

Không dựa vào H2/mock repository khi muốn chứng minh **phân quyền tenant ngay trong SQL và không có side effects**. Không dùng Spring Security test postprocessor **jwt()** trong test xác thực chữ ký: gửi **Authorization header thật**.

### 10.2. Class test full context

~~~java
import java.time.Instant;
import java.util.List;
import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.JwsHeader;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.startsWith;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
@Import(IntegrationJwtKeys.class)
class InventoryAuthorizationIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );
    }

    private static final String TENANT_A = "tenant-A";
    private static final String TENANT_B = "tenant-B";
    private static final String ISSUER =
        "https://issuer.test.invalid";
    private static final String AUDIENCE = "inventory-api";

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired JwtEncoder jwtEncoder;

    private final String sku =
        "SKU-IT-" + UUID.randomUUID();
    private final String privateSku =
        "PRIVATE-IT-" + UUID.randomUUID();

    @BeforeEach
    void seedIndependentFixtures() {
        // Hai tenants có cùng SKU nhưng giá trị khác nhau.
        jdbc.update(
            """
            INSERT INTO inventory_stock(tenant_id, sku, available)
            VALUES (?, ?, ?)
            """,
            TENANT_A, sku, 3
        );
        jdbc.update(
            """
            INSERT INTO inventory_stock(tenant_id, sku, available)
            VALUES (?, ?, ?)
            """,
            TENANT_B, sku, 7
        );

        // Chỉ tenant-A có privateSku, giúp test enumeration.
        jdbc.update(
            """
            INSERT INTO inventory_stock(tenant_id, sku, available)
            VALUES (?, ?, ?)
            """,
            TENANT_A, privateSku, 4
        );
    }

    @AfterEach
    void cleanOnlyRowsOwnedByThisTest() {
        jdbc.update(
            "DELETE FROM inventory_stock WHERE sku IN (?, ?)",
            sku, privateSku
        );
    }

    private String signedToken(
            String tenant,
            String scope,
            String issuer,
            String audience,
            Instant expiry) {
        Instant now = Instant.now();
        Instant issued = expiry.isBefore(now)
            ? expiry.minusSeconds(300)
            : now.minusSeconds(60);
        JwtClaimsSet.Builder builder = JwtClaimsSet.builder()
            .issuer(issuer)
            .subject("integration-user")
            .audience(List.of(audience))
            .issuedAt(issued)
            .expiresAt(expiry)
            .claim("scope", scope);

        if (tenant != null) {
            builder.claim("tenant_id", tenant);
        }

        JwsHeader header = JwsHeader.with(SignatureAlgorithm.RS256)
            .keyId("integration-key")
            .build();

        return jwtEncoder.encode(
            JwtEncoderParameters.from(header, builder.build())
        ).getTokenValue();
    }

    private String token(String tenant, String scope) {
        return signedToken(
            tenant, scope, ISSUER, AUDIENCE,
            Instant.now().plusSeconds(1800)
        );
    }

    private int available(String tenant, String selectedSku) {
        return jdbc.queryForObject(
            """
            SELECT available
            FROM inventory_stock
            WHERE tenant_id = ? AND sku = ?
            """,
            Integer.class,
            tenant, selectedSku
        );
    }

    private void assertPublicResponseDoesNotLeak(
            String body, String... forbidden) {
        for (String value : forbidden) {
            assertFalse(
                body.contains(value),
                "A public response leaked a forbidden value"
            );
        }
        assertFalse(body.contains("org.postgresql"));
        assertFalse(body.contains("jdbc:postgresql"));
        assertFalse(body.contains("stackTrace"));
        assertFalse(body.contains("SQLException"));
    }

    @Test
    void validReadTokenSeesOnlyOwnTenantStock() throws Exception {
        String a = token(TENANT_A, "inventory.read");

        mvc.perform(
                get("/api/stocks/{sku}", sku)
                    .header(HttpHeaders.AUTHORIZATION, "Bearer " + a)
            )
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.sku").value(sku))
            .andExpect(jsonPath("$.available").value(3))
            .andExpect(jsonPath("$.tenantId").doesNotExist());

        String b = token(TENANT_B, "inventory.read");

        mvc.perform(
                get("/api/stocks/{sku}", sku)
                    .header(HttpHeaders.AUTHORIZATION, "Bearer " + b)
            )
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.sku").value(sku))
            .andExpect(jsonPath("$.available").value(7))
            .andExpect(jsonPath("$.tenantId").doesNotExist());
    }

    @Test
    void missingBearerTokenIs401WithChallengeAndNoSecrets()
            throws Exception {
        MvcResult result = mvc.perform(
                get("/api/stocks/{sku}", privateSku)
            )
            .andExpect(status().isUnauthorized())
            .andExpect(header().string(
                HttpHeaders.WWW_AUTHENTICATE,
                startsWith("Bearer")
            ))
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL,
                containsString("no-store")
            ))
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_PROBLEM_JSON
            ))
            .andExpect(jsonPath("$.status").value(401))
            .andExpect(jsonPath("$.code")
                .value("AUTHENTICATION_REQUIRED"))
            .andReturn();

        assertPublicResponseDoesNotLeak(
            result.getResponse().getContentAsString(),
            TENANT_A, TENANT_B, privateSku,
            "integration-user", "JwtValidationException"
        );
        assertEquals(4, available(TENANT_A, privateSku));
    }

    @Test
    void invalidSignatureIs401NotAParserStackTrace()
            throws Exception {
        String valid = token(TENANT_A, "inventory.read");
        String[] parts = valid.split("\\.");
        // Đổi một ký tự trong chữ ký: payload giữ nguyên,
        // nhưng signature không còn xác minh được.
        char head = parts[2].charAt(0);
        parts[2] = (head == 'A' ? "B" : "A")
            + parts[2].substring(1);
        String forged = String.join(".", parts);

        MvcResult result = mvc.perform(
                get("/api/stocks/{sku}", sku)
                    .header(
                        HttpHeaders.AUTHORIZATION,
                        "Bearer " + forged
                    )
            )
            .andExpect(status().isUnauthorized())
            .andExpect(jsonPath("$.code")
                .value("AUTHENTICATION_REQUIRED"))
            .andReturn();

        assertPublicResponseDoesNotLeak(
            result.getResponse().getContentAsString(),
            forged, "SignatureException", TENANT_A,
            "integration-user"
        );
    }

    @Test
    void expiredJwtIs401WithSafePublicMessage()
            throws Exception {
        // Đặt quá khứ xa hơn clock skew mặc định.
        String expired = signedToken(
            TENANT_A, "inventory.read", ISSUER,
            AUDIENCE, Instant.now().minusSeconds(600)
        );

        MvcResult result = mvc.perform(
                get("/api/stocks/{sku}", sku)
                    .header(
                        HttpHeaders.AUTHORIZATION,
                        "Bearer " + expired
                    )
            )
            .andExpect(status().isUnauthorized())
            .andExpect(jsonPath("$.code")
                .value("AUTHENTICATION_REQUIRED"))
            .andReturn();

        assertPublicResponseDoesNotLeak(
            result.getResponse().getContentAsString(),
            expired, "JwtValidationException", TENANT_A
        );
    }

    @Test
    void wrongIssuerOrAudienceIsRejected() throws Exception {
        String badIssuer = signedToken(
            TENANT_A, "inventory.read",
            "https://other-issuer.test.invalid",
            AUDIENCE,
            Instant.now().plusSeconds(1800)
        );
        String badAudience = signedToken(
            TENANT_A, "inventory.read", ISSUER,
            "another-service",
            Instant.now().plusSeconds(1800)
        );

        for (String candidate : List.of(
                badIssuer, badAudience)) {
            mvc.perform(
                    get("/api/stocks/{sku}", sku)
                        .header(
                            HttpHeaders.AUTHORIZATION,
                            "Bearer " + candidate
                        )
                )
                .andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.code")
                    .value("AUTHENTICATION_REQUIRED"));
        }
    }

    @Test
    void missingReadScopeIs403WithoutResourceDetails()
            throws Exception {
        String writeOnly = token(TENANT_A, "inventory.write");
        MvcResult result = mvc.perform(
                get("/api/stocks/{sku}", privateSku)
                    .header(
                        HttpHeaders.AUTHORIZATION,
                        "Bearer " + writeOnly
                    )
            )
            .andExpect(status().isForbidden())
            .andExpect(jsonPath("$.code").value("ACCESS_DENIED"))
            .andExpect(header().string(
                HttpHeaders.CACHE_CONTROL,
                containsString("no-store")
            ))
            .andReturn();

        assertPublicResponseDoesNotLeak(
            result.getResponse().getContentAsString(),
            privateSku, TENANT_A, writeOnly,
            "SCOPE_inventory.read"
        );
        assertEquals(4, available(TENANT_A, privateSku));
    }
}
~~~

### 10.3. Ý nghĩa của bài test tích hợp

**validReadTokenSeesOnlyOwnTenantStock** tạo cùng SKU ở hai tenant với số lượng khác nhau. Nếu một developer bỏ **tenant_id** khỏi câu SQL, một trong hai assertions có thể thất bại hoặc truy vấn trả quá nhiều rows. Đây là test **row-level authorization thực**, mạnh hơn việc chỉ kiểm tra annotation **@PreAuthorize** tồn tại.

**missingBearerToken...** xác minh lỗi authentication nằm ở **filter chain**, có **WWW-Authenticate** và không leak tenant/resource. **invalidSignature...** xác minh JWT decoder thật kiểm tra chữ ký, không chỉ đọc claims. **expiredJwt...** cần timestamp đủ xa để tránh nhầm do clock-skew validator. **wrongIssuerOrAudience...** giúp tránh nhận token được ký hợp lệ nhưng dành cho hệ thống khác. **missingReadScope...** xác minh authorization 403 và DB vẫn nguyên.

Mỗi test có **fixture riêng**, JWT do test ký, Redis/Kafka không bị giả vờ là đã được kiểm thử. Bộ test này cần ứng dụng Spring Boot thật, SQL migration và dependency đúng; nó **không phải file Java độc lập** nếu tách khỏi các service/controller/security beans ở các mục trước.

## 11. Kiểm tra tài nguyên ẩn, phân quyền ghi và side effects

### 11.1. Các method bổ sung cho InventoryAuthorizationIT

Các test sau được đặt **bên trong class InventoryAuthorizationIT ở mục 10**, sử dụng cùng các trường **mvc**, **jdbc**, **sku**, **privateSku** và helpers **token(...)**, **available(...)**. Chúng không thay thế bộ test JWT đã có.

~~~java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

@Autowired ObjectMapper json;

@Test
void foreignResourceAndMissingResourceHaveSamePublicError()
        throws Exception {
    String tenantB = token(TENANT_B, "inventory.read");
    String absentSku = "ABSENT-IT-" + UUID.randomUUID();

    MvcResult foreign = mvc.perform(
            get("/api/stocks/{sku}", privateSku)
                .header(
                    HttpHeaders.AUTHORIZATION,
                    "Bearer " + tenantB
                )
        )
        .andExpect(status().isNotFound())
        .andExpect(jsonPath("$.code")
            .value("RESOURCE_NOT_FOUND"))
        .andReturn();

    MvcResult absent = mvc.perform(
            get("/api/stocks/{sku}", absentSku)
                .header(
                    HttpHeaders.AUTHORIZATION,
                    "Bearer " + tenantB
                )
        )
        .andExpect(status().isNotFound())
        .andExpect(jsonPath("$.code")
            .value("RESOURCE_NOT_FOUND"))
        .andReturn();

    JsonNode one = json.readTree(
        foreign.getResponse().getContentAsString()
    );
    JsonNode two = json.readTree(
        absent.getResponse().getContentAsString()
    );

    assertEquals(one.path("status"), two.path("status"));
    assertEquals(one.path("title"), two.path("title"));
    assertEquals(one.path("detail"), two.path("detail"));
    assertEquals(one.path("code"), two.path("code"));

    // Không buộc so sánh "instance" khi framework có thể
    // tự gắn request URI vốn khác nhau giữa hai requests.
    assertPublicResponseDoesNotLeak(
        foreign.getResponse().getContentAsString(),
        TENANT_A, TENANT_B, "ownerTenant", "userId"
    );
    assertEquals(4, available(TENANT_A, privateSku));
}

@Test
void tokenWithoutTenantClaimIsDeniedBeforeDataAccess()
        throws Exception {
    String noTenant = token(null, "inventory.read");

    MvcResult result = mvc.perform(
            get("/api/stocks/{sku}", sku)
                .header(
                    HttpHeaders.AUTHORIZATION,
                    "Bearer " + noTenant
                )
        )
        .andExpect(status().isForbidden())
        .andExpect(jsonPath("$.code").value("ACCESS_DENIED"))
        .andReturn();

    assertPublicResponseDoesNotLeak(
        result.getResponse().getContentAsString(),
        "Tenant claim required", noTenant
    );
}

@Test
void readOnlyTokenCannotMutateStock() throws Exception {
    String readOnly = token(TENANT_A, "inventory.read");

    mvc.perform(
            post("/api/stocks/{sku}/reserve", sku)
                .header(
                    HttpHeaders.AUTHORIZATION,
                    "Bearer " + readOnly
                )
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"quantity\":2}")
        )
        .andExpect(status().isForbidden())
        .andExpect(jsonPath("$.code").value("ACCESS_DENIED"));

    assertEquals(3, available(TENANT_A, sku));
    assertEquals(7, available(TENANT_B, sku));
}

@Test
void anonymousPostCannotMutateStock() throws Exception {
    mvc.perform(
            post("/api/stocks/{sku}/reserve", sku)
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"quantity\":2}")
        )
        .andExpect(status().isUnauthorized())
        .andExpect(jsonPath("$.code")
            .value("AUTHENTICATION_REQUIRED"));

    assertEquals(3, available(TENANT_A, sku));
}

@Test
void authorizedPostMutatesOnlyItsOwnTenant() throws Exception {
    String write = token(TENANT_A, "inventory.write");

    mvc.perform(
            post("/api/stocks/{sku}/reserve", sku)
                .header(
                    HttpHeaders.AUTHORIZATION,
                    "Bearer " + write
                )
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"quantity\":2}")
        )
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.sku").value(sku))
        .andExpect(jsonPath("$.available").value(1))
        .andExpect(jsonPath("$.tenantId").doesNotExist());

    assertEquals(1, available(TENANT_A, sku));
    assertEquals(7, available(TENANT_B, sku));
}

@Test
void foreignTenantCannotUseWriteScopeToChangePrivateSku()
        throws Exception {
    String tenantBWrite = token(TENANT_B, "inventory.write");
    MvcResult result = mvc.perform(
            post("/api/stocks/{sku}/reserve", privateSku)
                .header(
                    HttpHeaders.AUTHORIZATION,
                    "Bearer " + tenantBWrite
                )
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"quantity\":1}")
        )
        .andExpect(status().isNotFound())
        .andExpect(jsonPath("$.code")
            .value("RESOURCE_NOT_FOUND"))
        .andReturn();

    assertPublicResponseDoesNotLeak(
        result.getResponse().getContentAsString(),
        TENANT_A, "tenant-A owns", "ownerTenant"
    );
    assertEquals(4, available(TENANT_A, privateSku));
}

@Test
void invalidQuantityReturns400WithoutEchoingInput()
        throws Exception {
    String write = token(TENANT_A, "inventory.write");

    mvc.perform(
            post("/api/stocks/{sku}/reserve", sku)
                .header(
                    HttpHeaders.AUTHORIZATION,
                    "Bearer " + write
                )
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"quantity\":0}")
        )
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.code").value("INVALID_REQUEST"))
        .andExpect(header().string(
            HttpHeaders.CACHE_CONTROL,
            containsString("no-store")
        ));

    assertEquals(3, available(TENANT_A, sku));
}

@Test
void malformedJsonDoesNotEchoSensitiveRejectedValue()
        throws Exception {
    String write = token(TENANT_A, "inventory.write");
    String fakeSecret = "DONOT_ECHO_TEST_SECRET_739";

    MvcResult result = mvc.perform(
            post("/api/stocks/{sku}/reserve", sku)
                .header(
                    HttpHeaders.AUTHORIZATION,
                    "Bearer " + write
                )
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"quantity\":\"" + fakeSecret + "\"}")
        )
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.code").value("INVALID_REQUEST"))
        .andReturn();

    assertPublicResponseDoesNotLeak(
        result.getResponse().getContentAsString(),
        fakeSecret, write, "HttpMessageNotReadableException"
    );
    assertEquals(3, available(TENANT_A, sku));
}

@Test
void outOfStockReturns409AndDoesNotWritePartialState()
        throws Exception {
    String write = token(TENANT_A, "inventory.write");

    mvc.perform(
            post("/api/stocks/{sku}/reserve", sku)
                .header(
                    HttpHeaders.AUTHORIZATION,
                    "Bearer " + write
                )
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"quantity\":9}")
        )
        .andExpect(status().isConflict())
        .andExpect(jsonPath("$.code").value("OUT_OF_STOCK"))
        .andExpect(jsonPath("$.detail")
            .value("Not enough stock"));

    assertEquals(3, available(TENANT_A, sku));
    assertEquals(7, available(TENANT_B, sku));
}
~~~

### 11.2. Vì sao không chỉ assert status?

**readOnlyTokenCannotMutateStock** kiểm tra **403 và PostgreSQL state không đổi**. Nếu controller trả 403 nhưng service đã chạy một thao tác ghi trước khi phát hiện quyền bị từ chối, test status đơn thuần sẽ không thấy lỗi dữ liệu.

**foreignResourceAndMissingResourceHaveSamePublicError** kiểm tra hai nhánh có **status, title, detail, code** giống nhau. Nếu một nhánh trả 403 và nhánh khác 404, một client có thể dò resource. Nếu cả hai trả 404 nhưng detail của nhánh foreign nói “tenant-A owns this row”, vẫn có leak.

**authorizedPostMutatesOnlyItsOwnTenant** chứng minh scope đúng chưa đủ; SQL vẫn cần tenant filter. Nếu service UPDATE chỉ bằng sku, cùng SKU ở tenant-A và B có thể bị sửa sai hàng.

**malformedJsonDoesNotEchoSensitiveRejectedValue** đặt một chuỗi giả dễ nhận diện vào payload sai kiểu rồi kiểm tra response không phản chiếu chuỗi đó. Đây là một **canary test** hữu ích để phát hiện vô tình gửi exception message hoặc rejectedValue ra ngoài.

### 11.3. Không nên bắt buộc body hoàn toàn giống nhau bằng bytes

Nếu framework có **instance** theo request path hoặc **traceId** ngẫu nhiên, hai lỗi cùng semantic có thể khác body bytes mà không nhất thiết làm lộ resource existence. Vì vậy test trên **những field công khai mang ý nghĩa phân biệt** (status/code/title/detail/metadata được công bố), đồng thời kiểm tra không có các field nhạy cảm ngoài hợp đồng.

Nếu threat model yêu cầu chống enumeration nghiêm ngặt hơn, cần đánh giá cả **độ dài response**, **header khác biệt**, **response timing** và cơ chế log/access patterns; một assert JSON subset chưa chứng minh mọi kênh tín hiệu đã được loại bỏ.

### 11.4. Xác minh không có side effect ngoài database

Trong kiến trúc có:

~~~text
HTTP request
  → Spring Security
  → Controller/Service
  → PostgreSQL
  → Outbox → Kafka → Email/notifications
~~~

Một request bị từ chối với **401/403/404 policy** không được phát event nghiệp vụ hay email ngoài ý muốn. Nếu code viết outbox record **trước** khi thực hiện authorization, PostgreSQL có thể còn row dù response 403.

Đối với scope bài này, Testcontainers PostgreSQL là bằng chứng đủ cho database state. Nếu workflow thật có Kafka/email, cần thêm **Kafka integration** hoặc test dependency được kiểm soát theo đúng phạm vi, xác nhận không có message/outbox side effect khi denied. **Không tuyên bố** một MockMvc 403 đã kiểm tra producer/consumer network khi chúng không chạy trong test.

## 12. Các trường hợp JWT/authorization khó mà happy-path không bắt được

### 12.1. JWT bị sửa không chỉ là token sai định dạng

Có ít nhất ba nhóm cần phân biệt:

- **Malformed Bearer header/token**: thiếu phần, ký tự hoặc cấu trúc không parse được.
- **Valid-shaped JWT nhưng chữ ký sai**: header/payload có thể parse, nhưng server phải từ chối khi verify.
- **Chữ ký đúng nhưng claims không hợp lệ**: issuer, audience, thời hạn, nbf hoặc token type sai.

Nếu chỉ test với chuỗi **"not-a-jwt"**, decoder có thể từ chối ở parser nhưng bạn chưa chứng minh được **signature verification**. Nếu chỉ dùng **jwt()** test postprocessor, bạn chưa chứng minh được cả parser lẫn signature validator.

### 12.2. Test nbf (not before)

Một token có chữ ký hợp lệ, **exp** ở tương lai, nhưng **nbf** vượt quá thời điểm hiện tại phải bị từ chối khi validator kiểm tra nbf.

Snippet tạo JWT:

~~~java
Instant now = Instant.now();
JwtClaimsSet claims = JwtClaimsSet.builder()
    .issuer("https://issuer.test.invalid")
    .subject("integration-user")
    .audience(List.of("inventory-api"))
    .issuedAt(now)
    .notBefore(now.plusSeconds(600))
    .expiresAt(now.plusSeconds(3600))
    .claim("tenant_id", "tenant-A")
    .claim("scope", "inventory.read")
    .build();
~~~

Khi ký với test RSA key và gửi Bearer thật, expected status là **401**, không nêu chính xác thời điểm nbf hoặc token claims trong public error. Đừng kiểm tra với nbf chỉ hơn now 1 giây do JWT decoder có thể áp dụng clock skew; dùng khoảng cách đủ lớn so với policy để test ổn định.

### 12.3. Thuật toán JWT và key rotation

JWT header có **alg** và có thể có **kid**. Server không được tùy tiện tin mọi thuật toán do client khai báo hoặc chuyển từ asymmetric signature sang một loại verification yếu hơn vì token tự nói vậy. Key selection phải theo **JWK set/keys được tin cậy**, cùng các thuật toán được cấu hình cho resource server.

Test nên bổ sung tùy threat model:

- Token ký bởi khóa RSA khác nhưng dùng cùng issuer/audience → 401.
- Token ký với private key cũ sau khi public key bị thu hồi theo policy → 401 khi rotation window kết thúc.
- Token có key ID không nhận diện được → 401 theo policy.
- JWT chứa audience khác API này → 401.
- Token thiếu **tenant_id** hoặc scope cần thiết → từ chối quyền theo policy, không fallback về toàn bộ dữ liệu.

Ví dụ ở mục 9 dùng một public key cố định trong test JVM, nên **không tự kiểm tra** JWKS rotation, IdP discovery hoặc các lỗi network khi tải public keys. Muốn chứng minh những điều đó phải có test issuer/JWK endpoint thật hoặc stub HTTP đáng tin với rotation/failure cases.

### 12.4. Scope không giống role, role không giống resource ownership

Một token có:

~~~json
{
  "sub": "user-123",
  "scope": "inventory.read inventory.write",
  "tenant_id": "tenant-B"
}
~~~

chỉ nói rằng người gọi có những scopes nhất định trong bối cảnh mà issuer cho phép. Nó **không** cho phép người đó tự chọn tenant-A bằng request header và truy vấn dữ liệu của A.

Các tầng kiểm tra:

1. **Token validity**: chữ ký, iss, aud, thời hạn.
2. **Endpoint/operation permission**: scope/role.
3. **Resource ownership/attribute**: tenant, chủ sở hữu, trạng thái, quan hệ nghiệp vụ.
4. **Field-level authorization**: những thuộc tính nhạy cảm của entity, kể cả khi xem entity được.

Một test chỉ có **@WithMockUser(roles="ADMIN")** có thể bỏ sót tenant scope, token validator và permission ở DB query. Nó vẫn có ích cho unit/slice authorization nhưng cần bổ sung full integration test đúng tầng.

### 12.5. Header với nhiều credentials mâu thuẫn

Nếu request có **Bearer token** và một cookie/session cũng mang danh tính khác, hệ thống cần chính sách rõ ràng về **cơ chế xác thực nào được chấp nhận cho route đó**. Không để cùng endpoint vô tình chọn một principal ở filter nhưng controller lấy tenant từ header/cookie của người khác.

Trong API stateless của bài này, session policy được cấu hình **STATELESS**. Với ứng dụng hỗn hợp web session và API Bearer, có thể cần **nhiều SecurityFilterChain** theo request matcher để tránh áp dụng CSRF, authentication entry point hoặc response format sai cho từng nhóm endpoint.

### 12.6. Validation xảy ra trước hay sau method security?

Spring MVC có thể **deserialize và validate request body trước khi invocation đi qua method-security proxy**. Vì vậy một JWT hợp lệ nhưng thiếu scope, nếu gửi payload JSON sai, có thể nhận **400** do body parsing/Bean Validation trước khi **@PreAuthorize** ném **403**, tùy cấu hình và flow thực.

Điều này không có nghĩa security filter đã bị bypass; nhưng **nếu policy yêu cầu che giấu toàn bộ validation schema của endpoint với người thiếu quyền**, chỉ đặt **@PreAuthorize** ở method có thể chưa đủ. Có thể đặt authorization phù hợp **trong SecurityFilterChain/request authorization** trước MVC argument binding hoặc thiết kế filter/policy tương ứng.

Test nên có matrix kết hợp:

| Credential | Input body | Mục tiêu kiểm tra |
|---|---|---|
| Không token | Body hợp lệ | 401, controller không ghi DB |
| Không token | Body sai JSON | 401 nếu filter yêu cầu xác thực trước MVC |
| Token hợp lệ, thiếu scope | Body hợp lệ | 403 |
| Token hợp lệ, thiếu scope | Body sai JSON | Kết quả theo **policy thứ tự authorization/validation** đã công bố; kiểm tra không lộ schema/PII ngoài mức cho phép |
| Token đúng scope | Body sai JSON | 400 INVALID_REQUEST |
| Token đúng scope | Body hợp lệ | 2xx hoặc lỗi nghiệp vụ phù hợp |

**Đừng mặc định** 403 luôn thắng 400 trong mọi cấu hình Spring MVC chỉ vì một method được gắn @PreAuthorize.

## 13. Ngăn dò tài khoản qua login, signup và password reset

### 13.1. Error contract của login

Với username/password login, một policy an toàn thường dùng:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Invalid credentials",
  "code": "INVALID_CREDENTIALS"
}
~~~

Cùng public response cho:

- User/email không tồn tại.
- User tồn tại nhưng mật khẩu sai.

Không trả một mã **USER_NOT_FOUND** cho email vắng mặt và **WRONG_PASSWORD** cho email tồn tại trong endpoint public login nếu threat model yêu cầu ngăn user enumeration.

**Cần hiểu RFC/transport:** Với endpoint login tùy biến, challenge header/response status tùy flow và HTTP contract; một lỗi login theo cookie/form có cơ chế khác lỗi Bearer token ở API đã bảo vệ. Không dùng một policy **WWW-Authenticate: Bearer** cho mọi loại login mà không xét authentication scheme.

### 13.2. Password reset: phản hồi giống nhau không có nghĩa gửi email giống nhau

Một endpoint ví dụ:

~~~http
POST /auth/password-reset/request
Content-Type: application/json

{"email":"alice@example.invalid"}
~~~

Response công khai:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store

{"message":"If the account exists, recovery instructions will be sent."}
~~~

Đối với email không tồn tại, API vẫn có thể trả **202** và cùng message. Nhưng **không nên gửi thông điệp reset thật tới email vắng mặt** hoặc cho attacker biết user có tồn tại qua một field/redirect/timing/SMTP error khác.

### 13.3. Một integration test chống user enumeration

Đây là **một ví dụ test cho Identity Service riêng**, không phải method có thể copy vào InventoryAuthorizationIT nếu project chưa có endpoint login/reset. Bài test cần dựng user thật trong **database test**, một email không tồn tại, và chạy qua HTTP/security stack:

~~~java
@Test
void loginDoesNotRevealWhetherAnEmailExists() throws Exception {
    // Fixture: một account test đã được tạo với hash mật khẩu
    // trong DB riêng. Không dùng mật khẩu thật hoặc email thật.
    String known = "known-user@test.invalid";
    String unknown = "absent-user@test.invalid";
    String wrongPassword = "INTENTIONALLY_WRONG_PASSWORD";

    MvcResult knownResult = mvc.perform(
            post("/auth/login")
                .contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsString(Map.of(
                    "email", known,
                    "password", wrongPassword
                )))
        )
        .andExpect(status().isUnauthorized())
        .andReturn();

    MvcResult absentResult = mvc.perform(
            post("/auth/login")
                .contentType(MediaType.APPLICATION_JSON)
                .content(json.writeValueAsString(Map.of(
                    "email", unknown,
                    "password", wrongPassword
                )))
        )
        .andExpect(status().isUnauthorized())
        .andReturn();

    JsonNode a = json.readTree(
        knownResult.getResponse().getContentAsString()
    );
    JsonNode b = json.readTree(
        absentResult.getResponse().getContentAsString()
    );

    assertEquals(a.path("code"), b.path("code"));
    assertEquals(a.path("detail"), b.path("detail"));
    assertFalse(a.toString().contains(known));
    assertFalse(b.toString().contains(unknown));
}
~~~

Test minh họa cần các imports **MockMvc/Jackson/Map/assertions** tương ứng và fixtures thực trong project Identity Service. Không gắn đoạn này vào một service không có **/auth/login** rồi coi kết quả fail là bug.

### 13.4. Kiểm tra cả password-reset và registration

Đối với password reset, test:

1. Email test tồn tại và email không tồn tại.
2. Hai response có cùng status/body/error metadata theo hợp đồng.
3. Không phản chiếu email, userId hoặc reset token trong response.
4. Reset token chỉ được gửi qua kênh được phép; logs/CI artifacts không chứa token.
5. Rate-limit/risk rules không làm lộ quá nhiều khác biệt giữa hai trường hợp.
6. Token reset có TTL, one-time-use, audience/purpose và revocation policy phù hợp; việc dùng lại token bị từ chối an toàn.

Với registration, sản phẩm có thể **chủ động** nói “email đã đăng ký” để giúp UX. Đây là một quyết định security/product tradeoff, không phải luôn sai trong mọi ngữ cảnh. Nếu thông tin tài khoản là nhạy cảm, cần lựa chọn response không làm lộ sự tồn tại hoặc có quy trình xác minh quyền sở hữu email.

### 13.5. Timing test phải được phân tầng

Functional integration test có thể khẳng định:

- Status và body thống nhất cho hai trường hợp.
- Không có trường ownerId, email, reset token, internal exception.
- Side effects phù hợp và không bị trùng.

Để đánh giá timing leakage, cần bộ đo riêng trên môi trường có workload và dữ liệu đại diện, đủ số mẫu và cách phân tích thống kê. Không đặt một phép **assertTrue(durationDifference < 5ms)** trên shared CI runner rồi kết luận chống enumeration hoàn toàn.

## 14. Những response và middleware thường bị bỏ sót

### 14.1. CSRF: 403 không phải lúc nào cũng là thiếu quyền

Một ứng dụng web dùng session cookie có thể nhận **403 Forbidden** do thiếu/không hợp lệ CSRF token, ngay cả khi user đã đăng nhập và có role cần thiết. Nếu test chỉ assert 403, nó không biết:

- Người dùng bị **@PreAuthorize** chặn vì thiếu quyền.
- Request bị **CsrfFilter** chặn.
- Security policy trên URL từ chối.
- Controller/service chủ động ném AccessDeniedException.

**Phân biệt bằng test:** với website dựa trên cookie/session, tạo request có authentication hợp lệ nhưng thiếu CSRF, rồi thêm **CSRF token hợp lệ** và xác nhận quyền thực sự được áp dụng. Với API Bearer stateless không dựa vào browser-ambient cookie như ví dụ, CSRF được tắt có chủ đích; không bê nguyên cấu hình đó sang session-authenticated application.

Đối với Spring Security test postprocessor:

~~~java
mockMvc.perform(
    post("/web/settings")
        .with(user("integration-user"))
        .with(csrf())
        .contentType(MediaType.APPLICATION_JSON)
        .content("{\"notifications\":true}")
);
~~~

Đoạn trên minh họa form/session security test, **không phải Bearer JWT test**. **user(...)**, **csrf()** đến từ spring-security-test; khi dùng chúng, bạn không kiểm tra quy trình đăng nhập thực tế.

### 14.2. CORS preflight không phải request nghiệp vụ

Browser có thể gửi:

~~~http
OPTIONS /api/stocks/SKU-42
Origin: https://app.example.invalid
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
~~~

CORS preflight có thể được xử lý trước authentication theo cấu hình. Không tự áp quy tắc “mọi OPTIONS thiếu Bearer đều phải 401” nếu frontend/browser cần preflight hợp lệ.

Test nên kiểm tra:

- Origin được cho phép/không được cho phép theo policy.
- **Access-Control-Allow-Origin** có giá trị đúng, không vô tình phản chiếu mọi origin.
- Không kết hợp **Access-Control-Allow-Credentials: true** với wildcard origin theo cách không hợp lệ.
- Preflight không thực thi service/database mutation.
- Response CORS không lộ credentials hoặc tenant data trong headers.

**CORS không phải authorization.** Một client không phải browser có thể gửi HTTP trực tiếp; chính service/security policy vẫn phải bảo vệ resource.

### 14.3. Cache-Control và shared caches

Ngay cả khi 401/403/404 trả body generic, proxy/CDN có thể gây rò dữ liệu nếu cache key không xét người dùng/tenant:

~~~text
GET /api/stocks/SKU-42 từ tenant-A → response 200 available=3
CDN cache chỉ theo URL
GET cùng URL từ tenant-B → CDN phát lại response của tenant-A
~~~

Đây là lỗi **cache isolation**, không chữa được bằng việc đổi 403 thành 404 ở backend vì request của tenant-B có thể không đến backend.

Chính sách cần đánh giá:

- **Cache-Control: private/no-store** cho những dữ liệu xác thực nhạy cảm.
- Không cache shared response personalized nếu không có cache key/authorization partition chính xác.
- Reverse proxy/CDN không bỏ qua Authorization khi phục vụ nội dung riêng.
- Không cache lỗi có thông tin tài khoản nhạy cảm ngoài policy.
- Cache invalidation/tenant change không tạo quyền đọc dữ liệu cũ.

Integration test với MockMvc chỉ thấy response backend, **không chứng minh behavior CDN**. Để xác minh caching tại edge, phải test qua topology proxy/CDN của môi trường thử nghiệm.

### 14.4. Redirect sau login/logout

Đường login có thể nhận **returnUrl**:

~~~text
/auth/login?returnUrl=https://attacker.example.invalid/
~~~

Nếu sau login server redirect tới URL bất kỳ kèm credential trong query, sẽ có nguy cơ **open redirect/token leakage**. Test phải xác minh redirect target theo allowlist hoặc policy tương đương và không đưa access/refresh tokens vào URL, Referer hoặc fragment theo cách không phù hợp.

Đối với server-rendered session app, cookie auth phải được cấu hình **HttpOnly, Secure, SameSite** phù hợp HTTPS và cross-site flows. Những attributes này cần được test qua **Set-Cookie** với HTTP integration, không chỉ assert login response 302.

### 14.5. HEAD, OPTIONS, method không đúng và error handler chung

Không nên bỏ qua request method khác khi endpoint chứa thông tin nhạy cảm:

- **HEAD** có thể trả headers khác với GET.
- **OPTIONS** liên quan CORS và supported methods.
- **PUT/PATCH/DELETE** có thể bị từ chối ở route nhưng security policy cần thống nhất.
- 404 ở URL không tồn tại, 405 ở method không được hỗ trợ, 401/403 ở authentication layer có thể xuất hiện theo thứ tự filter/mapping khác nhau.

Nên có vài test cho các method ngoài happy path và kiểm tra không có body/headers phản chiếu dữ liệu riêng.

### 14.6. 401 Bearer challenge phải được xây theo protocol

Bearer theo RFC 6750 cho phép **WWW-Authenticate** gồm các parameters như:

~~~http
WWW-Authenticate: Bearer realm="inventory"
~~~

hoặc trong tình huống tương ứng:

~~~http
WWW-Authenticate: Bearer realm="inventory", error="invalid_token"
~~~

hay:

~~~http
WWW-Authenticate: Bearer realm="inventory", error="insufficient_scope"
~~~

Mục đích là giúp client hiểu kiểu lỗi giao thức mà **không tiết lộ dữ liệu nội bộ**. Một server triển khai chặt theo OAuth2 Bearer cần bảo đảm challenge/error attributes phù hợp **trường hợp thiếu token, token hỏng hoặc scope không đủ**. Ví dụ filter ở mục 7 dùng challenge tổng quát để tránh lộ lý do crypto; trong một API có contract RFC 6750 nghiêm ngặt, có thể bổ sung error code chuẩn **invalid_token** và test, nhưng vẫn không đưa exact token, signature error hay key material vào error_description.

## 15. Dependency failure và exception translation không được làm lộ hệ thống

### 15.1. PostgreSQL lỗi không phải lỗi phân quyền

Một database query có thể thất bại vì:

- Connection pool cạn hoặc PostgreSQL unavailable.
- SQL migration chưa chạy, bảng/cột không có.
- Constraint/unique/foreign key bị vi phạm.
- Lock timeout, deadlock hoặc serialization failure.
- Permission trên database user bị cấu hình sai.

Không nên chuyển toàn bộ lỗi JDBC thành **404 RESOURCE_NOT_FOUND** chỉ để “che” hệ thống. Nó sẽ làm client tin rằng resource không tồn tại và khiến monitoring khó phát hiện outage.

Thay vào đó:

- Những nhánh nghiệp vụ **đã hiểu và kiểm soát** được ánh xạ thành 400/409/404 theo contract.
- Lỗi hạ tầng hoặc lập trình **không dự kiến** được chuẩn hóa thành **500** hoặc **503** (khi chính sách phân loại đúng), với message generic.
- Stack trace, SQLException, SQLState, tên bảng/host chỉ xuất hiện ở **server-side telemetry được redacted**.
- Không tự suy đoán transaction đã rollback hay commit sau một network failure; nếu client retry, idempotency phải bảo vệ side effects.

### 15.2. Ví dụ không an toàn và an toàn

Không an toàn:

~~~json
{
  "code": "DATABASE_ERROR",
  "detail": "Connection to jdbc:postgresql://10.0.7.3:5432/inventory failed for user admin",
  "sql": "SELECT * FROM inventory_stock WHERE tenant_id='tenant-A'",
  "stack": "org.postgresql.util.PSQLException..."
}
~~~

Một response công khai an toàn hơn:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Service Unavailable",
  "status": 503,
  "detail": "Service is temporarily unavailable",
  "code": "SERVICE_UNAVAILABLE"
}
~~~

**503** ở đây chỉ phù hợp khi hệ thống xác định một dependency tạm thời unavailable theo phân loại đã chọn. Nếu đó là bug SQL/programming, 500 có thể phản ánh tốt hơn. Không tuyên bố mọi **DataAccessException** đều transient.

### 15.3. Error handling nếu token issuer/JWKS endpoint unavailable

Với JWT resource server lấy JWKs qua mạng, sự cố IdP/JWKS ảnh hưởng:

- **Cached public key** có thể còn đủ để verify một số token.
- Token có keyId mới có thể không verify được khi server không tải được key.
- Issuer discovery hoặc JWK refresh có thể timeout.
- Startup có thể thất bại hoặc request có thể nhận lỗi tùy cấu hình.

Không trả cho client URL internal JWKS, DNS lookup stack trace hay tên pod. Cũng không **bỏ qua signature verification** hoặc tự chấp nhận claims để “giúp hệ thống hoạt động” khi public key không tải được.

Integration test cần dựng **JWKS/test issuer endpoint** với key rotation và failure injection nếu đây là rủi ro chính. Bộ test RSA local mục 9 chứng minh decoder/claims nhưng **không giả vờ đã kiểm tra failure/failover của IdP**.

### 15.4. Kafka, messaging và thông tin rò qua response

Trong hệ thống async:

~~~text
POST /api/reservations
  → authenticate + authorize
  → PostgreSQL transaction: reservation + outbox
  → commit
  → Kafka publish/consume asynchronously
~~~

Một consumer có thể throw exception chứa event body, JWT hoặc customer PII. Không được gửi nguyên exception đó ngược vào HTTP response hoặc status query của user khác. Status query phải được **authorization theo tenant/order ownership**, không chỉ theo correlation/event ID có thể đoán được.

Một test mở rộng cần bảo đảm:

- Denied mutation **không tạo outbox event**.
- Authorized mutation tạo đúng một event intent theo transaction.
- Status query không lộ event payload/tenant khác.
- Retry event không làm lộ error details và không tạo double side effects.
- Logs/monitoring có redaction, nhưng đủ correlation để debug.

Khi cần chứng minh Kafka thật, dùng broker Testcontainers hoặc hệ tương đương, không dựa vào một mock sender rồi tuyên bố toàn bộ luồng đã tích hợp.

### 15.5. External HTTP service có thể tiết lộ token qua error forwarding

Nếu Inventory gọi một supplier API bằng Bearer token riêng, đừng làm:

~~~java
catch (WebClientResponseException ex) {
    throw new RuntimeException(ex.getResponseBodyAsString());
}
~~~

rồi đưa message ra client. Response downstream có thể chứa data người dùng khác, debug headers, token fragments hoặc nội dung không tin cậy. Hãy map sang một error code **thuộc API của mình**, log nội bộ an toàn với correlation, đồng thời bảo vệ timeout/retry/circuit breaker.

**Không mặc định mọi HTTP 401 từ downstream phải trở thành 401 của client.** 401 của supplier service có thể là **credential server-to-server bị hỏng**, không phải client thiếu Bearer token; public response có thể là 502/503/500 theo policy.

## 16. Error semantics thay đổi theo giao thức, nguyên tắc không rò thông tin vẫn giữ nguyên

### 16.1. REST/HTTP JSON

Với API được minh họa trong bài:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{
  "type": "about:blank",
  "status": 403,
  "title": "Forbidden",
  "detail": "You are not allowed to perform this operation",
  "code": "ACCESS_DENIED"
}
~~~

Mã HTTP, headers và Problem Details là một phần contract. Không gửi thông tin nhạy cảm qua path, detail hoặc extensions.

### 16.2. GraphQL

GraphQL operation có thể dùng HTTP **200** để chuyên chở execution result chứa **errors**, tùy GraphQL-over-HTTP media type/transport contract. Ví dụ:

~~~json
{
  "data": {
    "stock": null
  },
  "errors": [
    {
      "message": "Resource not found",
      "path": ["stock"],
      "extensions": {"code": "RESOURCE_NOT_FOUND"}
    }
  ]
}
~~~

Nhưng nếu authorization filter từ chối request **trước GraphQL execution**, HTTP có thể trả **401/403** mà không có GraphQL **data/errors** như ở trên.

**Test GraphQL bảo mật** cần:

- Phân biệt transport HTTP status với GraphQL execution error.
- Kiểm tra field-level authorization, nullable/non-null bubbling và error path.
- Không dùng **extensions** để đưa token, ownerTenant hoặc nested exception.
- Đảm bảo data của các field được phép không chứa thuộc tính tenant khác.
- Không coi HTTP 200 là “không có lỗi” nếu **errors** không rỗng.

### 16.3. gRPC

Trong gRPC, các mã tương ứng được biểu diễn bằng **gRPC status codes** chứ không phải lúc nào dùng trực tiếp HTTP status:

| Giao thức HTTP/REST | Gợi ý mã gRPC tương ứng | Cần kiểm tra |
|---|---|---|
| 401 Unauthorized | **UNAUTHENTICATED** | Metadata credential không bị log/trả lại |
| 403 Forbidden | **PERMISSION_DENIED** | Không lộ resource/tenant ownership |
| 404 Not Found | **NOT_FOUND** | Che giấu sự tồn tại nhất quán |
| 400 Bad Request | **INVALID_ARGUMENT** | Không phản chiếu secret/rejectedValue |
| 409 Conflict | **ALREADY_EXISTS** hoặc **ABORTED/FAILED_PRECONDITION** theo semantics | Retry/idempotency và state cuối |
| 503 Service Unavailable | **UNAVAILABLE** | Không lộ hostname/JDBC/credential |

Mapping phụ thuộc nghiệp vụ; đặc biệt gRPC có **ALREADY_EXISTS**, **ABORTED** và **FAILED_PRECONDITION** cho các loại conflict khác nhau. Không chuyển toàn bộ lỗi thành **UNKNOWN** rồi bỏ lỡ thông tin contract an toàn.

Nếu service cung cấp cả HTTP REST và gRPC, nên test **bất biến phân quyền và privacy tương đương** trên hai transport, nhưng không ép mã transport giống từng con số.

### 16.4. WebSocket/subscription

Với WebSocket hoặc GraphQL subscription, authentication có thể nằm ở handshake hoặc connection-init protocol; authorization cần được kiểm tra **cả khi subscribe lẫn khi gửi event cho một tenant**.

Đừng chỉ xác thực connection ban đầu rồi phát mọi sự kiện cho client có cùng topic name:

~~~text
client tenant-A subscribes to stockUpdated(sku="SKU-42")
client tenant-B subscribes to stockUpdated(sku="SKU-42")
~~~

Nếu SKU là định danh tenant-scoped, subscription phải được ràng buộc vào identity/tenant đã xác thực và chỉ phát event được phép. Lỗi subscription không được tiết lộ event payload hoặc danh sách tài nguyên tenant khác.

## 17. Concurrency, TOCTOU và authorization dưới nhiều request

### 17.1. Check ở controller không thay thế check trong câu SQL

Một anti-pattern:

~~~java
Stock stock = repository.findBySku(sku); // Không có tenant filter.
if (!stock.ownerTenant().equals(currentTenant)) {
    throw new AccessDeniedException("Not allowed");
}
repository.updateAvailable(stock, quantity);
~~~

Các vấn đề:

- Đã tải dữ liệu tenant khác vào object, tăng khả năng lộ qua log/error mapping.
- Thao tác update có thể thiếu tenant guard.
- Giữa lúc check và write, state/ownership có thể đổi, gây **time-of-check to time-of-use** (TOCTOU).
- Nếu có caching first-level/Redis, check có thể dựa vào thông tin đã cũ.

Cách tiếp cận an toàn hơn thường là **truy vấn/UPDATE có điều kiện bao gồm tenant/resource policy ngay trong SQL**, cùng DB constraints/transaction. Với policy phức tạp, cần xem xét database row-level security, authorization service hoặc decision engine tương ứng, và test đúng đường dữ liệu thực.

### 17.2. Transaction của request bị từ chối

Giả sử một mutation làm:

~~~text
BEGIN
  INSERT reservation
  UPDATE stock
  CHECK authorization
  ROLLBACK nếu không được phép
~~~

Việc check quyền **sau side effects** làm hệ thống dễ có lỗi nếu transaction không bao trùm hết hoặc một side effect ngoài DB đã xảy ra (Kafka/email/remote API). Nên đưa authorization **trước** thao tác nghiệp vụ trong khả năng thích hợp và lặp lại guard theo data access boundary để tránh TOCTOU.

**Không giả định rollback JDBC xóa được Kafka message đã publish hoặc HTTP call đã gửi.** Nếu workflow cần atomic intent, dùng transactional outbox và thiết kế idempotency; tuyệt đối không cho denied request tạo outbox event.

### 17.3. Hai tenants cùng một SKU là fixture cực kỳ hữu ích

Với:

~~~text
tenant-A, sku="SKU-42", available=3
tenant-B, sku="SKU-42", available=7
~~~

Khi token tenant-A đọc, phải thấy 3; token tenant-B đọc phải thấy 7. Nếu một developer vô tình sửa SQL thành:

~~~sql
SELECT sku, available
FROM inventory_stock
WHERE sku = ?;
~~~

thì không còn authorization theo tenant. Test có thể nhận nhiều rows hoặc trả sai lượng. Một test chỉ seed **một tenant duy nhất** có thể xanh ngay cả khi bỏ toàn bộ tenant filter, nên fixture phải cố ý chứa **dữ liệu đối chứng thuộc tenant khác**.

### 17.4. Thử concurrent request mà không tạo false positive

Tình huống:

1. Tenant-A và tenant-B cùng có SKU-42.
2. Hai requests POST từ hai tokens hợp lệ chạy gần đồng thời.
3. Mỗi request reserve một lượng hợp lệ trong tenant riêng.
4. Cuối cùng, available của A và B được cập nhật độc lập, không ảnh hưởng nhau.

Test dùng **hai HTTP requests/transactions thật** và barrier để bắt đầu gần đồng thời. Kết quả quan trọng là **DB state phân vùng chính xác**, không chỉ cả hai HTTP responses trả 200.

Với request bị từ chối, test có thể chạy đồng thời với một request hợp lệ để tìm lỗi cache authorization hoặc sử dụng identity được lưu trong **ThreadLocal** không được reset. Nếu hệ thống dùng async executor hoặc Reactor context, kiểm tra việc truyền SecurityContext/tenant context đúng cách; không tự tin rằng context của request này sẽ luôn bị xóa trước request kế tiếp.

### 17.5. Phân quyền dựa trên state có thể thay đổi

Một resource được phép sửa khi status **DRAFT**, không được sửa khi **APPROVED**. Hai requests đồng thời:

~~~text
Request A: kiểm tra status=DRAFT
Request B: chuyển status=APPROVED và commit
Request A: vẫn update resource nếu không có guard/version
~~~

Lỗi này không chỉ là authentication/authorization, mà là **business state authorization và concurrency control**. Dùng conditional UPDATE/optimistic version/locking phù hợp; test interleaving cần quan sát database state cuối để xác minh rule không bị vượt qua.

### 17.6. Không dùng Thread.sleep ngẫu nhiên để “chứng minh” race an toàn

Một concurrency test đúng cần:

- Dựng dữ liệu và hai principals/tenants độc lập.
- Dùng **CountDownLatch/CyclicBarrier/Phaser** hoặc hook tại ranh giới transaction phù hợp.
- Có timeout hữu hạn và finally giải phóng workers.
- Quan sát response/error code của cả hai requests.
- Đọc lại DB theo transaction/connection độc lập.
- Không assert một thứ tự cụ thể nếu contract cho phép nhiều lịch hợp lệ.

Nếu chỉ đồng thời submit hai tasks rồi may mắn không xảy ra lỗi, đó là **một thử nghiệm race**, chưa phải bằng chứng hệ thống đúng với mọi lịch. Dùng DB invariant, phân tích transaction và các test interleavings có kiểm soát để tăng độ tin cậy.

## 18. Tổ chức suite, fixture, observability và CI

### 18.1. Test matrix theo tầng chứng minh

| Tầng test | Công cụ | Điều kiểm chứng | Chưa đủ để chứng minh |
|---|---|---|---|
| **Unit/service** | JUnit + mocks | Policy/rule và các nhánh exception | SecurityFilterChain, JWT crypto, SQL |
| **Security slice** | @WebMvcTest + spring-security-test | Routing, method security, 401/403 với principal giả | JWT chữ ký thật và transaction DB |
| **Full HTTP component integration** | @SpringBootTest + MockMvc + PostgreSQL Testcontainers | Filter chain, JWT decoder, service, tenant-scoped SQL, error body, no writes | Reverse proxy/CDN/JWKS network/Kafka |
| **Auth-provider integration** | Test issuer/JWKS endpoint hoặc IdP test | Discovery, rotation, outage behavior | Mọi production identity policies |
| **Messaging integration** | Kafka + DB containers | Denied request không gửi event; permitted flow đúng | Frontend/CDN/browser behavior |
| **End-to-end security** | Client + gateway + IdP + service + DB | CORS/TLS/session/claims theo topology | Mọi timing/failover case |
| **Performance/privacy assessment** | Load generator + metrics + analysis | Enumeration timing, rate limiting, latency | Hoàn toàn không có mọi side-channel |

Không phải test nào cũng cần khởi chạy toàn bộ hệ thống, nhưng các assertion về **JWT signature, SQL tenant filter và dữ liệu bị từ chối** phải chạy trên những thành phần thật mà chúng định bảo vệ.

### 18.2. Fixture độc lập cho authorization tests

Một fixture tốt nên có:

~~~text
tenant-A / SKU-X / available=3
tenant-B / SKU-X / available=7
tenant-A / PRIVATE-X / available=4

token-A-read  : tenant-A, scope inventory.read
token-A-write : tenant-A, scope inventory.write
token-B-read  : tenant-B, scope inventory.read
token-B-write : tenant-B, scope inventory.write
token-invalid : expired / wrong issuer / wrong audience / tampered
~~~

Từ fixture này có thể phân biệt:

- **403** do thiếu scope chứ không do resource không tồn tại.
- **404** do tenant ownership chứ không do token invalid.
- **200** đúng dữ liệu của mỗi tenant dù SKU trùng.
- **404** foreign/private vs absent có cùng public error.
- **POST denied** không đổi DB, còn POST authorized chỉ cập nhật đúng row.

**Dùng ID suffix riêng theo test** để chạy song song mà không dẫm dữ liệu nhau. Cleanup xóa đúng test-owned rows và theo thứ tự foreign keys; không dùng TRUNCATE toàn bộ bảng trên PostgreSQL container dùng chung.

### 18.3. Spring TestContext cache và container lifecycle

**Spring TestContext** có thể tái sử dụng ApplicationContext giữa những test classes có cấu hình giống nhau. Nếu JWT signing key bean/decoder hoặc DataSource gắn với một PostgreSQL Testcontainers instance theo vòng đời của class trước, context cache có thể giữ:

- JWT public key của test khác.
- JDBC URL trỏ tới container đã dừng.
- Connection pool đang trỏ tới schema cũ.
- SecurityFilterChain được cấu hình bằng property khác dự kiến.

Đảm bảo **cùng một context** được ghép đúng với **container/test key lifecycle**, hoặc tạo context độc lập khi cấu hình thực sự thay đổi. **@DirtiesContext** chỉ loại bỏ cached ApplicationContext, không tự dọn database rows, Kafka messages hay user test data.

Tránh đặt khóa/test issuer tĩnh cố định xuyên nhiều CI jobs khi không cần thiết. Với việc ký JWT test, khóa ephemeral là cách an toàn và không cần lưu secret vào source.

### 18.4. Gradle/JUnit trong pipeline

Một project có thể tổ chức:

~~~text
src/test/java/
  .../SecurityPolicyUnitTest.java
  .../InventoryWebSecuritySliceTest.java

src/integrationTest/java/
  .../InventoryAuthorizationIT.java
  .../AuthProviderJwksRotationIT.java
~~~

Sau khi cấu hình Gradle JVM Test Suite hoặc source set/task **integrationTest** phù hợp, một lệnh CI tham khảo:

~~~bash
./gradlew test integrationTest
~~~

Không mặc định task **integrationTest** tồn tại trong mọi project. Nếu dùng task riêng, phải cấu hình CI/build gate gọi đúng task, chạy JUnit Platform và cung cấp Docker/container runtime cho Testcontainers. Không bật **ignoreFailures** cho suite bảo mật cốt lõi.

### 18.5. Không đưa secrets vào test reports hoặc logs

Ngay cả khi error response an toàn, một phép test thất bại có thể in:

~~~text
expected token=eyJ... but response was ...
actual Authorization=Bearer eyJ...
~~~

Điều này làm lộ test tokens trong artifact. Dù token chỉ dùng cho test, vẫn cần vệ sinh logs:

- Không in toàn bộ JWT hoặc HTTP Authorization header.
- Không in cookie session, reset token, API key, OTP, password hoặc private key.
- Nếu cần so sánh token, dùng dấu hiệu boolean/claim an toàn hoặc fingerprint test-only đã được cân nhắc.
- Mask những headers và fields nhạy cảm trong request/response logging middleware.
- Phân quyền đọc CI logs, retention và artifact downloads.

**Không dùng JWT từ tài khoản sản phẩm thật trong test fixtures.**

### 18.6. Cấu hình không lộ message/stack trace ở mức Spring Boot

Một số dự án Spring Boot có thể cấu hình:

~~~yaml
server:
  error:
    include-message: never
    include-stacktrace: never
    include-binding-errors: never
~~~

Đây là **đoạn cấu hình minh họa cho ứng dụng**, không phải file cần tạo trong bài học. Nó giúp giảm dữ liệu kỹ thuật trong default error responses của Spring Boot khi những property này được hỗ trợ ở version đang dùng.

Tuy nhiên:

- Một custom @ExceptionHandler vẫn có thể **tự in exception.getMessage()** và làm lộ dữ liệu.
- Một gateway/service khác có thể trả stack trace riêng.
- Validation errors có thể bị phản chiếu bởi controller code.
- Log level DEBUG/TRACE có thể để lộ Authorization header nếu middleware logging không có redaction.

Vì vậy, **cấu hình default** là bảo vệ phụ trợ; integration tests vẫn phải kiểm tra response và headers thật của những nhánh error quan trọng.

### 18.7. Phân loại failure trong CI trước khi sửa code

| CI symptom | Nghi ngờ đầu tiên | Kiểm tra |
|---|---|---|
| Không token nhận 403 thay vì 401 | SecurityFilterChain/challenge khác | Request matcher, authentication entry point |
| Token chữ ký giả vẫn được nhận | Test bypass JWT decoder | Có dùng jwt()/@WithMockUser thay vì Bearer thật? |
| Wrong audience vẫn 200 | Decoder thiếu audience validator | Test JwtDecoder validator và security config |
| Scope thiếu nhưng trả 200 | Method security chưa bật/không đi qua proxy | @EnableMethodSecurity, authorities mapping |
| Tenant-B nhận stock của A | SQL không lọc tenant, cache key sai | Query/DTO/cache identity |
| Foreign SKU trả 403 còn absent 404 | Policy resource conceal chưa nhất quán | Error mapping và query ordering |
| Body 500 chứa SQL/JDBC URL | Handler trả raw exception | @ControllerAdvice, error attributes, proxy |
| Test riêng xanh, suite connection refused | Context cache dùng container đã dừng | Testcontainers lifecycle và JDBC URL |
| @Transactional test không thấy DB update | Test-managed transaction/rollback/visibility | Transaction boundaries |
| 403 có body khác khi payload sai JSON | Validation xảy ra trước method-security | Filter vs MVC validation ordering |
| Password reset trả message khác cho email không có | User enumeration | Login/reset response policy |
| CORS preflight bị 401 bất ngờ | CORS chưa cấu hình trước auth | Filter chain/CorsConfiguration |
| CI logs chứa Bearer token | Test failure diagnostics/logging filter | Redaction và artifact retention |

Đừng chữa tất cả bằng việc đổi status expected hoặc thêm **@DirtiesContext**. Trước tiên xác định lỗi phát sinh ở **JWT verification, security filter, MVC binding, method auth, tenant SQL, transaction hay infrastructure**.

### 18.8. Release gate và vận hành

Với một release có thay đổi authentication/authorization, một bộ gate hợp lý:

1. Unit/slice tests cho policy và error mapping.
2. Full integration tests **401/403/404/200**, JWT validity, tenant SQL, no side effects.
3. Contract tests cho public error code/schema.
4. Security tests cho login/password-reset nếu sản phẩm có các flow đó.
5. Với multi-service, test JWKS/IdP và outbox/Kafka nếu rủi ro liên quan.
6. Test qua gateway/CDN/cookie/browser khi thay security/transport config.
7. Lưu reports redacted, correlation IDs an toàn và chặn deploy nếu có dữ liệu cross-tenant hoặc secret leakage.

Không có một test nào chứng minh “ứng dụng không thể rò thông tin trong mọi hoàn cảnh”; mục tiêu là tạo **ma trận bằng chứng có phạm vi rõ**, đủ phát hiện các regression bảo mật thường gặp và giảm rủi ro khi triển khai.

## 19. Bài tập thực hành

### Bài tập A — Lập bảng 401, 403, 404 cho một endpoint

Một API:

~~~http
GET /api/accounts/{accountId}/transactions
Authorization: Bearer <jwt>
~~~

Điều kiện:

- Thiếu hoặc invalid token.
- Token hợp lệ nhưng thiếu scope **transactions.read**.
- Token đủ scope nhưng accountId thuộc người khác.
- Token đủ scope và accountId không tồn tại.
- Token đủ scope, account thuộc caller.

Hãy:

1. Xác định status và **code** cho từng trường hợp.
2. Định nghĩa response nào phải có **WWW-Authenticate** và challenge phù hợp.
3. Giải thích khi nào chọn **404 thay vì 403** để không tiết lộ sự tồn tại tài khoản.
4. Viết hai tests so sánh **forbidden-account** với **missing-account** về public body/headers.
5. Đọc lại database để chứng minh không có tác động ngoài ý muốn nếu endpoint có audit hoặc outbox side effects.

### Bài tập B — Phát hiện lỗ hổng tenant filter

Schema:

~~~sql
CREATE TABLE documents (
    tenant_id VARCHAR(80) NOT NULL,
    document_id VARCHAR(80) NOT NULL,
    title VARCHAR(200) NOT NULL,
    is_private BOOLEAN NOT NULL,
    PRIMARY KEY (tenant_id, document_id)
);
~~~

Developer viết:

~~~java
documentRepository.findByDocumentId(documentId);
~~~

Hãy:

- Seed hai tenants có **cùng documentId** nhưng **title khác nhau**.
- Thiết kế query đúng có tenant filter.
- Viết integration test với JWT thật của tenant-A/tenant-B.
- Xác định field nào không được trả ngoài tenant.
- Test 404 khi document chỉ có ở tenant-A nhưng tenant-B gọi.
- Chỉ ra vì sao unit test chỉ tạo một tenant sẽ bỏ sót bug.

### Bài tập C — Tránh lộ SQL và JWT trong error response

Giả sử một developer trả:

~~~json
{
  "error": "Authorization failed",
  "message": "Expired JWT eyJ....; SQL SELECT * FROM users WHERE email='alice@corp.example'",
  "stack": "com.example.security.JwtValidationException..."
}
~~~

Hãy:

1. Liệt kê tất cả loại dữ liệu nhạy cảm bị lộ.
2. Đề xuất Problem Details an toàn với mã **AUTHENTICATION_REQUIRED**.
3. Tạo JWT test đã hết hạn và một marker bí mật giả; assert chúng không xuất hiện trong body/headers.
4. Giải thích dữ liệu chẩn đoán nào nên ở server logs và cách redaction.
5. Nêu ít nhất một đường rò không nằm trong JSON body (header, redirect, CDN cache hoặc test report).

### Bài tập D — JWT crypto test khác SecurityMockMvc test thế nào?

Hai test cùng xanh:

~~~java
mockMvc.perform(
    get("/api/stocks/SKU-1")
        .with(jwt().authorities(
            new SimpleGrantedAuthority("SCOPE_inventory.read")
        ))
);
~~~

và:

~~~java
mockMvc.perform(
    get("/api/stocks/SKU-1")
        .header(
            HttpHeaders.AUTHORIZATION,
            "Bearer " + signedTestJwt
        )
);
~~~

Hãy giải thích:

- Test nào dùng Authentication do test dựng sẵn?
- Test nào có khả năng đi qua **JwtDecoder** thật?
- Để chứng minh verification, cần thêm **invalid signature**, **expired**, **wrong issuer**, **wrong audience** cases thế nào?
- Khi nào nên dùng @WithMockUser/jwt() cho phép phản hồi nhanh trong CI?
- Vì sao không dùng JWT hoặc private signing key production trong fixtures?

### Bài tập E — Không cho request bị từ chối ghi dữ liệu

Inventory Service có:

~~~http
POST /api/stocks/SKU-1/reserve
Authorization: Bearer <read-only-token>
Content-Type: application/json

{"quantity":2}
~~~

Hãy thiết kế Given–When–Then:

~~~gherkin
Given tenant-A SKU-1 có available=3
And token chỉ có inventory.read
When gửi POST reserve quantity=2
Then response là 403 ACCESS_DENIED
And PostgreSQL available vẫn bằng 3
And không có reservation/outbox event mới
And response không lộ tenant owner hoặc SQL
~~~

Mở rộng cho **token hợp lệ nhưng thiếu tenant_id**, **tenant-B có write scope** và **request không token**. Nếu dùng Kafka, giải thích cần broker thật ở test nào và chỉ mock event sender có giới hạn gì.

### Bài tập F — User enumeration qua login/password-reset

Một hệ thống trả:

~~~text
POST /login với email không tồn tại → 404 USER_NOT_FOUND
POST /login với email tồn tại, password sai → 401 BAD_PASSWORD
POST /password-reset với email không tồn tại → 400 ACCOUNT_UNKNOWN
POST /password-reset với email tồn tại → 202 EMAIL_SENT
~~~

Hãy phân tích:

1. Những response nào có thể được dùng làm oracle về tài khoản?
2. Thiết kế mã lỗi/message an toàn cho login.
3. Thiết kế public response của reset theo policy không lộ user existence.
4. Nêu risk khi rate limit hoặc timing của hai nhánh vẫn khác nhau.
5. Viết JUnit/MockMvc test so sánh public status/body/headers.
6. Giải thích vì sao không dùng **Thread.sleep(100)** trong code login làm chứng cứ đã chặn timing leak.

### Bài tập G — CSRF và thiếu scope đều trả 403

Một ứng dụng hỗn hợp:

~~~text
/web/settings   → session cookie + CSRF
/api/stocks     → Bearer JWT stateless
~~~

Hãy thiết kế hai **SecurityFilterChain** hoặc chính sách routing phù hợp. Test:

- Session-authenticated POST /web/settings không CSRF → bị từ chối.
- Cùng request với CSRF hợp lệ, đủ quyền → thành công.
- Bearer JWT sai issuer GET /api/stocks → 401.
- Bearer JWT thiếu inventory.read → 403.
- Không token nhưng browser gửi CORS preflight hợp lệ → kết quả theo CORS policy, không ghi DB.

Vì sao **csrf.disable()** toàn application có thể nguy hiểm trong hệ thống dùng cookies?

### Bài tập H — Debug một lỗi 500 tiết lộ JDBC URL

CI phát hiện:

~~~http
HTTP/1.1 500 Internal Server Error

{"message":"jdbc:postgresql://db.prod.internal:5432/app: password authentication failed"}
~~~

Hãy:

1. Xác định tầng có thể đã tạo thông điệp.
2. Định nghĩa public response an toàn, không đổi lỗi auth DB thành lỗi client auth 401.
3. Xác định server logs/traces cần giữ gì cho root-cause diagnosis.
4. Đặt canary assertions kiểm tra body/headers không chứa **jdbc:**, **password**, hostname hoặc stack trace.
5. Kiểm tra một request business đã commit hay rollback gì khi lỗi DB xảy ra giữa transaction.
6. Giải thích khi nào **503** phù hợp hơn **500**.

### Bài tập I — Kiểm thử nhiều giao thức

Một service cung cấp:

~~~text
REST GET /api/stocks/{sku}
GraphQL query stock(sku: ID!)
gRPC GetStock(sku)
~~~

Hãy lập bảng mapping khi không có credential, thiếu quyền và tài nguyên thuộc tenant khác. Test cần xác minh điều gì ở:

- REST **WWW-Authenticate / Problem Details**.
- GraphQL **transport error so với errors[] của execution**.
- gRPC **UNAUTHENTICATED / PERMISSION_DENIED / NOT_FOUND**.
- Row-level ownership ở PostgreSQL thật.

Không ép mọi transport trả cùng HTTP status số học, nhưng phải giữ **quyết định authorization và privacy policy nhất quán**.

## 20. Checklist review mã lỗi và chống rò thông tin

- [ ] Phân biệt rõ **authentication** với **authorization**, kiểm tra 401 và 403 ở đúng tầng.
- [ ] 401 Bearer trả **WWW-Authenticate** phù hợp; token lỗi không làm lộ lý do crypto, subject, issuer key hoặc JWT raw.
- [ ] 403 của scope/role thiếu quyền có public message/code an toàn, không liệt kê policy/roles nhạy cảm.
- [ ] Chính sách dùng **404 che giấu resource** được định nghĩa rõ và áp dụng đồng nhất.
- [ ] Foreign-resource và absent-resource trả mã/body/headers công khai không có khác biệt làm lộ sự tồn tại.
- [ ] SQL query/UPDATE có **tenant/owner guard**; không chỉ kiểm tra quyền ở controller rồi query toàn bảng.
- [ ] Fixture có **hai tenants cùng business key** nhưng dữ liệu khác nhau để phát hiện thiếu tenant filter.
- [ ] Token được xác minh **signature, exp, nbf, iss, aud** theo contract.
- [ ] Scope/roles được lấy từ identity đã được xác thực, không từ header do client tùy ý gửi.
- [ ] Tenant ID chỉ được lấy từ claim/security context đáng tin và fail closed nếu thiếu.
- [ ] Test phân biệt **jwt()/@WithMockUser** với Bearer token được ký thật và decode qua SecurityFilterChain.
- [ ] Test invalid signature, expired token, wrong issuer và wrong audience; không chỉ malformed-token parser.
- [ ] OAuth2 resource server không tự tắt validation khi IdP/JWKS unavailable.
- [ ] HTTP status, **application/problem+json**, **code**, header, cache policy và DB state được assert theo contract.
- [ ] Problem Details **status/type/title/detail** rõ ràng; **code** extension ổn định và đã được công bố.
- [ ] Không đưa stack trace, JDBC URL, SQL, tên database, hostname, credential, user ID hoặc JWT vào response.
- [ ] Validation lỗi không phản chiếu **rejectedValue** chứa password, token, OTP, API key hoặc PII.
- [ ] Unexpected errors trả 500/503 generic theo phân loại; không lẫn với 401/403/404/409.
- [ ] 400/409/422/429 được dùng nhất quán theo business và transport contract.
- [ ] Không biến mọi lỗi database thành RESOURCE_NOT_FOUND hoặc OUT_OF_STOCK.
- [ ] Những request 401/403/404 bị từ chối **không làm thay đổi PostgreSQL state**.
- [ ] Nếu có reservation/outbox/Kafka, denied request không tạo event hoặc side effect bên ngoài.
- [ ] Authorization được đánh giá trước hành động nghiệp vụ và được guard tại data access boundary để giảm TOCTOU.
- [ ] Với API web session, CSRF có policy và test; **csrf.disable()** không được sao chép vô điều kiện.
- [ ] CORS preflight/allowed origins/credentials được test riêng; không coi CORS là authorization.
- [ ] Cache-Control và CDN/proxy không làm lộ response theo tenant hoặc Authorization header.
- [ ] Redirect/Set-Cookie/session attributes không lộ access/refresh token hoặc open redirect.
- [ ] Login và password-reset có response policy chống **user enumeration**, cả status/body/headers.
- [ ] Không suy ra timing leak đã biến mất chỉ từ một test timing ngắn trên CI.
- [ ] GraphQL/gRPC/WebSocket có error semantics riêng nhưng cùng identity/tenant/privacy invariants.
- [ ] Spring TestContext cache và Testcontainers lifecycle không giữ JDBC/key configuration lỗi thời.
- [ ] Fixture có ID riêng, cleanup đúng FK và không truncate dữ liệu của test/job khác.
- [ ] Test reports/logs không in JWT, private keys, passwords, API keys hay các secret canaries.
- [ ] CI chạy đúng Gradle/JUnit suites, dùng PostgreSQL thật khi kiểm tra row-level security và transaction.
- [ ] Có ma trận rõ cho unit/slice/full integration/IdP/Kafka/gateway; không báo vượt phạm vi test đã chạy.

**Ghi nhớ:** Một API bảo mật không chỉ **từ chối đúng request**, mà còn phải **trả đúng mã lỗi, công khai đúng lượng thông tin và không tạo side effect khi bị từ chối**. **401** dành cho xác thực chưa hợp lệ; **403** cho thiếu quyền; **404** có thể dùng để che giấu sự tồn tại của tài nguyên theo policy. Kiểm thử tích hợp bằng **JUnit, Spring Security, Spring TestContext, MockMvc và PostgreSQL Testcontainers** phải quan sát đồng thời **status, headers, Problem Details, dữ liệu thực và khả năng rò tenant/token/SQL**, từ đó giữ được hợp đồng an toàn và ổn định trong CI.
