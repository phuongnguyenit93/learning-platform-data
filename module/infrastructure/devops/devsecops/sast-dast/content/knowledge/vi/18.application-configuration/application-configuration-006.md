# Kiểm tra xử lý lỗi, mã trạng thái và phản hồi không nhất quán

Một API có thể trả dữ liệu chính xác trong luồng thành công nhưng vẫn thiếu an toàn khi gặp lỗi. Ví dụ, **GET /api/orders/{id}** trả 404 cho tài nguyên không tồn tại, nhưng lại trả 500 kèm tên bảng SQL cho một ID sai kiểu; API đăng nhập trả thông báo khác nhau cho tài khoản có và không tồn tại; một controller trả **HTTP 200** với **"success": false** khi cập nhật thất bại; hoặc gateway thay response JSON 403 của backend bằng trang HTML chứa thông tin hạ tầng. Những khác biệt ấy có thể gây **rò rỉ thông tin, user enumeration, xử lý sai nghiệp vụ, retry không kiểm soát hoặc khó phát hiện lỗi bảo mật**.

**Kiểm tra xử lý lỗi, mã trạng thái và phản hồi không nhất quán** không có nghĩa ép mọi lỗi giống nhau. Một API cần phân biệt điều kiện lỗi thực sự để client hành động đúng, đồng thời **không tiết lộ chi tiết nội bộ hoặc thông tin người dùng không có quyền biết**. Mục tiêu là bảo đảm **HTTP semantics đúng, error schema ổn định, không có side effect ngoài dự định, phản hồi nhất quán theo hợp đồng và có đủ dấu vết kiểm toán ở server**.

Bài thuộc chương **Cấu hình ứng dụng** trong mô-đun **DEVSECOPS_SAST_DAST**, hướng đến phân biệt **SAST** (phân tích mã nguồn không cần chạy ứng dụng) và **DAST** (quan sát, kiểm thử ứng dụng đang chạy), chọn kỹ thuật tìm lỗ hổng, xác minh findings, xử lý false positive và tích hợp **Semgrep, CodeQL, OWASP ZAP** vào CI/CD. Bài dùng REST/HTTP và Java/Spring làm ví dụ, đồng thời xét gateway, cache, GraphQL và xử lý bất đồng bộ.

**Mục tiêu học tập**

- Giải thích ý nghĩa các nhóm **2xx, 3xx, 4xx, 5xx** theo HTTP; chọn mã phù hợp cho lỗi đầu vào, xác thực, phân quyền, xung đột, rate limiting và sự cố phụ thuộc.
- Nhận diện phản hồi **stack trace, đường dẫn máy chủ, SQL, secret, tên lớp, phiên bản công nghệ, thông tin tài khoản hoặc tenant** bị lộ qua lỗi.
- Áp dụng **RFC 9457 Problem Details** mà không biến trường **detail** thành kênh debug; bảo đảm **status trong body** nhất quán với HTTP status.
- Thiết kế ma trận thử nghiệm theo **method × route × identity × input × dependency state × response layer**, có cả positive và negative cases.
- Kiểm **401/403/404**, account enumeration, trạng thái lỗi không đúng và side effect sau response thất bại.
- Biết cấu hình **Spring Security, @RestControllerAdvice, ProblemDetail, exception mapping và Spring Boot error response** phù hợp.
- Kết hợp kiểm thử thủ công/ZAP với Semgrep/CodeQL, log correlation, regression tests và quality gate CI/CD.

> **Phạm vi an toàn:** Mọi request thử nghiệm được đặt trong staging/sandbox có cấp quyền, dùng tài khoản, đơn hàng và token giả. Không dò tài khoản thật, không gửi payload phá tải, không làm hỏng dependency production để “tạo lỗi”, không tiết lộ stack trace hoặc secret đã phát hiện vào báo cáo công khai. Những hostname **.test** là ví dụ chứ không phải mục tiêu Internet.

## 1. Mô hình đe dọa của xử lý lỗi

Một lỗi thường đi qua nhiều tầng:

~~~mermaid
flowchart TD
    C["Client: browser / API test"] --> G["Gateway / CDN / WAF"]
    G --> S["Authentication / Authorization"]
    S --> V["Input & schema validation"]
    V --> H["Controller / business service"]
    H --> DB["Database / queue / downstream API"]
    DB --> H
    H --> E["Exception mapping / error schema"]
    E --> G
    G --> R["Final HTTP response"]
    E --> L["Sanitized internal logs + trace"]
~~~

**Đường phản hồi lỗi** là một bề mặt tấn công riêng vì:

1. Client có thể tác động vào loại lỗi bằng tham số, trạng thái xác thực, header hoặc thời điểm gửi.
2. Một exception chưa được xử lý có thể được biến thành nội dung phản hồi.
3. Nhiều tầng có thể cùng tạo hoặc ghi đè status/body/headers.
4. Response có thể cho biết **tài khoản, tài nguyên hoặc cấu trúc hệ thống tồn tại** dù caller không được phép biết.
5. Mã trạng thái sai khiến browser, SDK, proxy, cache hoặc queue retry hành động không mong muốn.
6. Một lỗi ở tầng cuối có thể được phát ra **sau khi database đã commit** hoặc event đã được enqueue.
7. Log debug có thể chứa PII, token hoặc payload độc hại dù response công khai đã sạch.

### 1.1. Phân biệt lỗi chức năng với lỗ hổng

| Quan sát | Có nhất thiết là lỗ hổng? | Điều cần xác minh |
|---|---|---|
| API trả 400 cho JSON sai | Không | Có theo contract, không leak/side effect? |
| API trả 500 khi database lỗi | Không tự động | Có leak stack trace, retry/loss, trạng thái sai? |
| API trả 404 cho tài nguyên của tenant khác | Có thể là thiết kế đúng | Có che tồn tại, không side effect? |
| API trả HTML thay JSON khi token hết hạn | Thường là lỗi tương thích | Có leak redirect/login info hoặc bypass? |
| API trả 200 với lỗi nghiệp vụ | Có thể sai contract; không tự là lỗ hổng | Client có hiểu thất bại, có rủi ro xử lý sai? |
| Response chứa SQL query và stack trace | Có nguy cơ information disclosure | Nội dung thực, source và khả năng tái hiện |
| Login báo email có tồn tại hay không | Có thể tạo user enumeration | Chính sách tài khoản, response/timing/rate |
| Response 429 với Retry-After | Có thể là đúng | Chặn rate-limit thật, không chỉ header |

**Một finding được xác minh cần gắn với chính sách hoặc tác động**, không chỉ dựa vào sự tồn tại của status 4xx/5xx.

## 2. Hiểu HTTP status code trước khi viết test

HTTP status line là một phần của hợp đồng giao tiếp. Theo **RFC 9110**, mã trạng thái được chia thành các nhóm, và phần mềm HTTP tổng quát thường diễn giải **status thật** thay vì tìm chuỗi **"error"** trong JSON.

| Nhóm | Ý nghĩa tổng quát | Tình huống |
|---|---|---|
| **1xx** | Thông tin trong quá trình xử lý | 100 Continue; không phải kết quả cuối |
| **2xx** | Request thành công theo semantics của status | 200 OK, 201 Created, 202 Accepted, 204 No Content |
| **3xx** | Chuyển hướng hoặc dùng representation khác | 301/302/307/308, 304 Not Modified |
| **4xx** | Request có vấn đề hoặc client thiếu quyền/không thể xử lý | 400, 401, 403, 404, 409, 422, 429 |
| **5xx** | Server hoặc upstream không thể đáp ứng request | 500, 502, 503, 504 |

**Không phân loại máy móc:** 4xx không có nghĩa người dùng đang tấn công; 5xx không tự chứng minh bug bảo mật. Một hệ thống có thể cố ý dùng 404 thay 403 để che sự tồn tại của resource; điều này có cơ sở trong HTTP semantics nếu được áp dụng phù hợp.

### 2.1. Mã thành công cũng có thể bị sử dụng sai

| Status | Ý nghĩa | Lỗi thường gặp |
|---|---|---|
| **200 OK** | Đã xử lý thành công, có thể có representation | Trả 200 khi handler thất bại hoàn toàn |
| **201 Created** | Đã tạo resource | Báo 201 nhưng transaction rollback |
| **202 Accepted** | Đã chấp nhận xử lý, **chưa chắc hoàn thành** | Client hiểu là job đã thành công |
| **204 No Content** | Thành công, không có nội dung response body | Vẫn gửi JSON body gây parsing lỗi |
| **206 Partial Content** | Trả một phần representation theo Range | Dùng sai cho phân trang JSON thông thường |
| **304 Not Modified** | Điều kiện cache hợp lệ, thường không có body | Trả sai cache/ETag khiến client dùng dữ liệu không đúng quyền |

**202 không phải 200 bất đồng bộ:** cần **job ID, status endpoint**, authorization cho polling, timeout và quy ước hoàn tất/thất bại. Một job trả 202 rồi thất bại sau 10 giây phải được phản ánh trong trạng thái job, không coi request ban đầu đã tạo kết quả thành công.

### 2.2. Bảng quyết định cho các 4xx và 5xx thường gặp

| Status | Khi cân nhắc dùng | Kiểm thử nên tập trung |
|---|---|---|
| **400 Bad Request** | Request cú pháp/định dạng không hợp lệ theo contract | Parser lỗi sạch, không stack trace |
| **401 Unauthorized** | Chưa có hoặc không có credentials hợp lệ | Challenge **WWW-Authenticate** phù hợp, không leak token |
| **403 Forbidden** | Đã hiểu request nhưng từ chối thực hiện theo quyền | Không có side effect, không leak permission/tenant |
| **404 Not Found** | Resource không tồn tại hoặc server không muốn tiết lộ sự tồn tại | So route/ID không tồn tại và ID không có quyền |
| **405 Method Not Allowed** | Resource có route nhưng method không hỗ trợ | Header **Allow** đúng, không để proxy bật method nguy hiểm |
| **406 Not Acceptable** | Không có representation hợp Accept phù hợp | Content negotiation, không trả dữ liệu khác ngoài quyền |
| **408 Request Timeout** | Server không nhận được request hoàn chỉnh trong thời gian cho phép | Không dùng bừa cho downstream timeout |
| **409 Conflict** | Xung đột với trạng thái resource hiện tại | Version/order state, không double commit |
| **410 Gone** | Resource trước đây tồn tại và bị gỡ vĩnh viễn | Có lộ lịch sử resource riêng tư không? |
| **412 Precondition Failed** | Điều kiện như If-Match không đạt | Không overwrite dữ liệu khác version |
| **413 Content Too Large** | Content vượt giới hạn đã đặt | Từ chối sớm, không cạn RAM |
| **415 Unsupported Media Type** | Content-Type không được hỗ trợ | Tránh parse body dưới kiểu khác |
| **422 Unprocessable Content** | Nội dung cú pháp đúng nhưng không xử lý được chỉ dẫn | Validation nghiệp vụ/semantics; có thể chọn 400 theo contract |
| **429 Too Many Requests** | Client vượt giới hạn request theo policy | **Retry-After** khi phù hợp; không bypass quota |
| **500 Internal Server Error** | Lỗi server không được xử lý cụ thể | Body chung, log riêng, không stack trace |
| **501 Not Implemented** | Server không hỗ trợ chức năng cần cho request | Không dùng cho mọi nghiệp vụ chưa hoàn thiện |
| **502 Bad Gateway** | Gateway nhận response không hợp lệ từ upstream | Không lộ tên IP/host upstream |
| **503 Service Unavailable** | Service tạm thời không sẵn sàng/quá tải | Retry-After khi phù hợp; circuit breaker |
| **504 Gateway Timeout** | Gateway không nhận phản hồi upstream kịp thời | Client retry policy, side effect bất định |

**Mã 422 hiện mang tên “Unprocessable Content” trong RFC 9110**. Tên cũ “Unprocessable Entity” còn xuất hiện trong nhiều SDK/tài liệu, không nên vì tên gọi khác mà báo lỗi security.

### 2.3. 400 và 422: có một lựa chọn duy nhất không?

Không. Một JSON **không hợp cú pháp** thường có thể là **400**; JSON hợp lệ nhưng một trường không đạt yêu cầu nghiệp vụ có thể là **400 hoặc 422** tùy hợp đồng thiết kế. Điều cần nhất quán là:

- Mỗi loại lỗi có **mã nghiệp vụ ổn định**.
- Status HTTP mô tả đúng lớp lỗi.
- Client được hướng dẫn sửa trường nào mà **không lộ internals**.
- Tất cả endpoint/version cùng chính sách áp dụng tương tự hoặc có khác biệt được tài liệu hóa.

## 3. 401, 403 và 404: phân biệt xác thực, quyền và che tồn tại

Một API cần xác định **ai gọi, có quyền gì và tài nguyên có nên được công khai sự tồn tại hay không**.

### 3.1. 401 Unauthorized

Dù tên trạng thái là “Unauthorized”, 401 thường có nghĩa request **chưa có credentials hợp lệ** cho resource được bảo vệ. Với HTTP authentication framework, response 401 cần có **WWW-Authenticate** challenge phù hợp.

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="api"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://docs.example.test/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "detail": "Valid credentials are required to access this resource."
}
~~~

Với **OAuth 2.0 Bearer**, error attributes trong WWW-Authenticate có contract riêng (RFC 6750). Không tự đưa toàn bộ nội dung access token hoặc secret vào header chi tiết.

### 3.2. 403 Forbidden

Khi user được xác thực nhưng **không có quyền thực hiện action** trong bối cảnh hiện tại, 403 là một lựa chọn phù hợp:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://docs.example.test/problems/access-denied",
  "title": "Access denied",
  "status": 403,
  "detail": "This action is not permitted."
}
~~~

Không cung cấp tên role bí mật, membership của người khác hoặc ID resource thuộc tenant khác trong detail.

### 3.3. 404 Not Found để ẩn resource không được phép

HTTP cho phép dùng 404 khi server **không muốn tiết lộ resource bị cấm tồn tại**. Trong API đa thuê:

- A1 đọc hóa đơn A1: 200 theo quyền.
- B1 đọc hóa đơn B1: 200 theo quyền.
- A1 thử ID hóa đơn B1: **404 hoặc 403 theo chính sách**.
- A1 thử ID không tồn tại: 404.
- B1 thử ID hóa đơn A1: tương tự chính sách.

**Điều kiện kiểm:** nếu sản phẩm chọn 404 để che tồn tại, hãy kiểm **body, headers, kích thước, cache behavior và khác biệt timing có ý nghĩa** giữa “không tồn tại” và “tồn tại nhưng không được phép”. Không đòi byte-for-byte giống nhau trong mọi hệ thống, nhưng không cho phép một oracle rõ ràng trái chính sách.

### 3.4. Đừng coi 403/404 là bằng chứng không có side effect

Một API PATCH hóa đơn B có thể cập nhật DB trước khi ném AccessDeniedException và trả 403. Bề ngoài đúng status nhưng **đã vi phạm phân quyền**. Test phải kiểm **state trước/sau, queue/event và transaction commit**, không chỉ status.

## 4. Tại sao response không nhất quán tạo rủi ro?

**Không nhất quán** có thể xuất hiện ở nhiều chiều:

1. **Cùng lỗi → status khác nhau** giữa các controller.
2. **Status ngoài và body bên trong mâu thuẫn**, ví dụ HTTP 200, JSON status 500.
3. **Content-Type/body format khác nhau** giữa backend và gateway.
4. **Message khác nhau theo trạng thái tài khoản** và làm lộ sự tồn tại.
5. **Response cùng lỗi khác nhau theo role/tenant** ngoài chính sách.
6. **Cache giữ response của người dùng trước** và trả dưới phiên khác.
7. **Error logging/trace** không có correlation, khiến không xác minh được.
8. **Retry logic** phân loại lỗi khác nhau nên có side effect.
9. **GraphQL/REST/batch** dùng những mô hình status khác nhau mà client không hiểu.
10. **Staging/production profile** xuất lỗi debug khác nhau.

### 4.1. Hai ví dụ đối lập

**Sai dễ gây lỗi cho client REST:**

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "success": false,
  "error": "DATABASE_TIMEOUT",
  "stack": "com.example.internal.OrderRepository..."
}
~~~

**Một lựa chọn hợp lý cho lỗi server:**

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
Retry-After: 30

{
  "type": "https://docs.example.test/problems/dependency-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "detail": "Please retry later.",
  "requestId": "req-test-8432"
}
~~~

**Lưu ý:** 503 + Retry-After phù hợp nếu sự cố tạm thời và có chính sách retry. Không tự cho rằng mọi timeout có thể retry an toàn, đặc biệt với POST đã có side effect.

### 4.2. Khi nào khác biệt là cố ý?

- Một resource công khai có thể có error schema khác admin API đã version.
- GraphQL có thể trả **HTTP 200 cùng trường errors** theo kiểu xử lý execution; không tự áp quy tắc REST lên mọi GraphQL response.
- Endpoint OAuth/OIDC có **protocol-specific error format**.
- File download có lỗi **Content-Disposition/Range** khác JSON API.
- Browser login có thể redirect 302; API JSON được thiết kế trả 401.

**Tính nhất quán phải được đánh giá trong hợp đồng cụ thể**, không phải tất cả response từ mọi giao thức phải giống nhau.

## 5. RFC 9457 Problem Details: một mô hình lỗi có thể máy đọc

**RFC 9457** chuẩn hóa dạng **Problem Details** cho HTTP APIs, kế thừa và cập nhật RFC 7807. Media type thường dùng là **application/problem+json**. Các trường lõi:

| Trường | Vai trò | Nguy cơ nếu dùng sai |
|---|---|---|
| **type** | URI reference định danh loại vấn đề | Sinh URL mang secret/tenant hoặc loại động theo input |
| **title** | Tóm tắt ngắn, thường ổn định theo problem type | Lộ nội dung exception, tên bảng hoặc server |
| **status** | HTTP status code của sự cố, **advisory trong body** | Lệch với actual status line |
| **detail** | Giải thích hữu ích cho client sửa vấn đề | Copy exception.getMessage/stack trace |
| **instance** | URI reference chỉ sự cố cụ thể | Lộ path nội bộ, URL nhạy cảm |
| **Extension fields** | Ví dụ requestId, validation errors | Nhét token/PII hoặc stack traces |

**Theo RFC 9457**, server nếu gửi trường **status** phải đặt bằng status HTTP thực tế; client vẫn coi **status line** là nguồn semantics HTTP. Trường **type** mặc định là **about:blank** khi vắng mặt, không bắt buộc mọi lỗi phải có URL tài liệu riêng.

### 5.1. Ví dụ validation error an toàn

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-test-101

{
  "type": "https://docs.example.test/problems/invalid-input",
  "title": "Input validation failed",
  "status": 422,
  "detail": "Correct the indicated fields and submit again.",
  "instance": "/problems/occurrences/req-test-101",
  "requestId": "req-test-101",
  "errors": [
    {
      "pointer": "#/quantity",
      "code": "must-be-positive"
    }
  ]
}
~~~

Trường **errors** là **extension do API định nghĩa**, không phải trường lõi bắt buộc của RFC 9457. Nếu dùng JSON Pointer cho field, không đưa index/field nhạy cảm khi caller không được phép biết chúng.

### 5.2. Ví dụ exception nội bộ được che

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-ID: req-test-902

{
  "type": "https://docs.example.test/problems/internal-error",
  "title": "Internal server error",
  "status": 500,
  "detail": "The request could not be completed.",
  "requestId": "req-test-902"
}
~~~

Log nội bộ có thể liên kết theo **requestId**, cùng exception type và stack trace được lưu tại hệ thống log có ACL/retention/redaction thích hợp. **Không hiển thị đường dẫn local, SQL, thông tin DB, class name hoặc secret** trong response.

### 5.3. Không dùng Problem Details như kênh debug

Không nên trả:

~~~json
{
  "type": "https://docs.example.test/problems/sql-error",
  "title": "SQLIntegrityConstraintViolationException",
  "status": 500,
  "detail": "Duplicate key in schema internal_billing on host db-node-3",
  "instance": "/private/logs/stacktrace/evt-123"
}
~~~

Cả **title**, **detail**, **type** lẫn **instance** đều có thể làm lộ cấu trúc nội bộ. Sửa bằng một error type ổn định cho client và requestId, giữ chi tiết forensic ở log được bảo vệ.

### 5.4. Correlation ID cũng phải an toàn

**requestId** nên là opaque ID do hệ thống đáng tin tạo hoặc chấp nhận sau validation:

- Không dùng toàn bộ URL/token làm requestId.
- Không tin X-Request-ID từ client như một giá trị an toàn để ghi log hoặc định tuyến mà không kiểm ký tự/độ dài.
- Không trả trace URL nội bộ công khai.
- Không biến errorId thành khóa có thể truy cập log của người khác.
- Không log credentials ở exception stack/payload.
- Các proxy có thể ghi đè request ID; cần quy ước đâu là ID tin cậy.

## 6. Rò rỉ thông tin qua exception và trang lỗi

Lỗi có thể vô tình để lộ:

| Nội dung xuất hiện trong response | Tại sao nguy hiểm | Cách sửa |
|---|---|---|
| Java stack trace và tên class/package | Lộ luồng xử lý/framework | Log server-side, trả message chung |
| Đường dẫn local **C:\\work\\...** hoặc **/srv/app/** | Lộ cấu trúc file system | Không đưa path nội bộ ra response |
| SQL query, table/column/schema | Hỗ trợ đoán cấu trúc dữ liệu | Mapping sang lỗi domain an toàn |
| DSN, hostname, IP service nội bộ | Lộ topology phụ trợ | Giữ trong log riêng có ACL |
| Token/Authorization/Cookie | Có thể tạo credential exposure | Redact ngay cả trong log |
| Tên account/tenant không được phép xem | User/tenant enumeration | Response theo authorization policy |
| Version library/server chính xác | Gia tăng thông tin reconnaissance | Giảm headers/debug disclosure cần thiết |
| Trạng thái khóa tài khoản và mốc thời gian chi tiết | Enumeration hoặc thông tin tài khoản | Thông báo có chủ đích |
| Câu trả lời từ provider chứa PII | Rò dữ liệu giữa services | Sanitize upstream errors |
| Internal trace ID cùng URL truy cập log | Rủi ro mở kênh chéo | Opaque requestId và ACL |

### 6.1. Phản ví dụ Java

~~~java
try {
    orderService.create(request);
} catch (Exception ex) {
    // Không đưa exception message trực tiếp ra API!
    return ResponseEntity.status(500)
            .body(ex.getMessage());
}
~~~

**ex.getMessage()** có thể chứa SQL, đường dẫn, thông tin từ upstream hoặc user input. Một exception bất ngờ nên được log có kiểm soát và ánh xạ sang response ổn định.

### 6.2. Không “nuốt” exception rồi báo thành công

~~~java
try {
    paymentService.capture(orderId);
} catch (Exception ignored) {
    // Sai: trả success mặc dù payment thất bại.
}
return ResponseEntity.ok("Payment succeeded");
~~~

Đây không nhất thiết là information disclosure nhưng có thể tạo **sai lệch trạng thái giao dịch, ghi nhận sai thanh toán hoặc rủi ro business logic**. Không đánh đồng mọi exception thành 200 OK.

### 6.3. Fail closed cho security controls

Nếu token validation, authorization check, CSRF token verification hoặc dependency policy **bị lỗi bất thường**, hệ thống không được tiếp tục xử lý như đã được phép. Phân biệt:

- **Access denied theo chính sách:** 403/404 tùy resource hiding.
- **Không xác thực:** 401 với challenge thích hợp.
- **Hệ thống kiểm quyền không sẵn sàng:** từ chối xử lý (fail closed) và có thể trả 5xx chung.
- **Chính sách chưa được tải:** không mặc định “allow all”.

**Một 503 bảo mật tốt hơn 200 có side effect trái quyền** khi service kiểm quyền tạm thời không hoạt động.

## 7. Phân biệt lỗi trong xác thực và tránh user enumeration

Một API login hoặc recovery có thể tiết lộ tài khoản tồn tại khi trả:

~~~text
email không tồn tại → 404 "No account found"
email tồn tại, mật khẩu sai → 401 "Wrong password"
email bị khóa → 403 "Account locked until 18:00"
~~~

Người không có quyền có thể phân biệt các trạng thái bằng **status, body, redirect, header, response length hoặc khác biệt thời gian đáng kể**. Đây là một **account enumeration oracle** nếu chính sách sản phẩm yêu cầu che trạng thái tài khoản.

### 7.1. Ma trận kiểm nhỏ, hợp pháp

| Case | Tài khoản thử nghiệm | Input | Kỳ vọng |
|---|---|---|---|
| A01 | Test account tồn tại | Sai mật khẩu | Thất bại an toàn |
| A02 | Test account không tồn tại | Cùng cấu trúc input | Thất bại không làm lộ tồn tại theo policy |
| A03 | Test account bị disable | Sai mật khẩu | Không để lộ trạng thái không cần thiết |
| A04 | Test account có MFA | Bước login chưa hoàn thành | Không bypass MFA, không lộ secret |
| A05 | Recovery email tồn tại | Request reset | Phản hồi theo privacy policy |
| A06 | Recovery email không tồn tại | Request reset | Không có oracle rõ ràng |
| A07 | Token hết hạn | GET tài nguyên riêng | 401 theo contract |
| A08 | User không đủ quyền | GET tài nguyên riêng | 403/404 đúng policy |
| A09 | Rate limit nhỏ bị chạm trong sandbox | Nhiều request giới hạn đã duyệt | 429 hoặc cơ chế throttling đúng |
| A10 | Login hoàn toàn hợp lệ | Credentials test đúng | Thành công để chứng minh baseline |

**Không brute-force hoặc thu thập email thật.** Hai tài khoản giả và vài request có thể cho thấy sự khác biệt đủ để review.

### 7.2. Đồng nhất đến mức nào là hợp lý?

Chính sách có thể yêu cầu thông báo chung:

~~~json
{"code":"INVALID_CREDENTIALS","message":"Credentials are invalid."}
~~~

Giữa hai trường hợp không xác thực, không cần bắt response milliseconds giống nhau tuyệt đối; thời gian phụ thuộc hệ thống và noise. Nên tránh **khác biệt dễ phân biệt ổn định** và dùng rate limiting, logging cùng các biện pháp chống abuse.

Không che chi tiết quá mức trong mọi nghiệp vụ: một user **đã xác thực và được phép quản trị account của chính mình** có thể có nhu cầu xem trạng thái khóa, hướng khôi phục. Xác định policy theo audience.

### 7.3. Reset password phải kiểm side effect

Response giống nhau không đủ nếu:

- Có email gửi cho account không đáng lẽ được xử lý.
- Response chứa reset token hoặc URL trong logs công khai.
- Rate limit khác nhau giúp phân biệt tồn tại.
- API trả 200 nhưng không tạo token thật ở case hợp lệ.
- Recovery dẫn đến đổi email/phone sai owner.

**An toàn là kết hợp response, data flow và side effect**, không chỉ làm hai message trông giống nhau.

## 8. Phản hồi lỗi trong phân quyền đối tượng và đa thuê

Một route **GET /api/v1/tenants/{tenantId}/invoices/{invoiceId}** có thể khác nhau khi:

- Resource thuộc tenant hiện tại.
- Resource thuộc tenant khác.
- Resource không tồn tại.
- Caller chưa đăng nhập.
- Caller là viewer, editor, tenant admin hoặc support account.

### 8.1. Bộ fixture A/B

~~~text
tenant-A: user-A1, invoice-A1
tenant-B: user-B1, invoice-B1
A1 không có membership hoặc sharing grant ở B
B1 không có membership hoặc sharing grant ở A
~~~

| Request | Identity | Expected |
|---|---|---|
| GET invoice-A1 | A1 | 200 với dữ liệu A1 |
| GET invoice-B1 | B1 | 200 với dữ liệu B1 |
| GET invoice-B1 | A1 | 403/404 theo policy, không dữ liệu B |
| GET invoice-A1 | B1 | 403/404 theo policy |
| GET ID không tồn tại | A1 | 404 |
| GET invoice-A1 | Anonymous | 401 hoặc redirect login theo contract |
| PATCH invoice-B1 | A1 | Từ chối, **B1 không đổi** |
| GET invoice-B1 | Support test có grant | Theo đúng grant/expiry/audit |

**Một 404 không tự chứng minh isolation** nếu ID không tồn tại, session hết hạn hoặc gateway không chuyển request tới controller. Cần baseline A1→A1 và B1→B1, xác minh owner và token thực tế.

### 8.2. Error payload có thể leak ngay cả khi status đúng

Một response 404 như:

~~~json
{
  "code": "RESOURCE_HIDDEN",
  "message": "Invoice invoice-B1 belongs to tenant-B"
}
~~~

có thể tiết lộ sự tồn tại và owner của resource mà caller A không được biết. Thông báo an toàn hơn:

~~~json
{
  "code": "RESOURCE_NOT_FOUND",
  "message": "The requested resource was not found."
}
~~~

Nếu ứng dụng dùng Problem Details, tương đương **404** với type/title/detail chung theo policy. Không để **requestId, error extensions hoặc debug headers** phản ánh thông tin resource không được phép.

### 8.3. 403 sau commit là thất bại bảo mật

Kiểm đường xử lý một PATCH bị từ chối:

1. Snapshot object B và version trước request.
2. Dùng token A và ID B fixture.
3. Gửi đúng một request được cấp phép test.
4. Kiểm HTTP status và body không lộ B.
5. Đọc lại B bằng token B hợp lệ.
6. So data/version và kiểm queue, audit, callback.
7. Nếu có side effect ngoài quyền, báo **FAIL** dù status trả 403.

## 9. Kiểm đầu vào và phản hồi lỗi parser/validation

Phải phân biệt **lỗi cú pháp**, **lỗi media type**, **lỗi validation** và **lỗi business state**. Một service có thể biến mọi exception thành 500, khiến client và security scanner hiểu sai.

### 9.1. Ma trận input an toàn

| Input | Kỳ vọng phù hợp | Điều không nên xuất hiện |
|---|---|---|
| JSON hợp lệ, đúng schema | 2xx theo nghiệp vụ | Lỗi bất thường |
| JSON thiếu dấu đóng | 400 | Stack trace Jackson |
| Trường sai kiểu, ví dụ quantity là chuỗi | 400 hoặc 422 theo contract | Internal class name |
| Trường bắt buộc vắng mặt | 400/422 | SQL NOT NULL exception ra ngoài |
| Content-Type text/plain khi chỉ hỗ trợ JSON | 415 | Tự parse mơ hồ rồi 500 |
| Accept không được hỗ trợ | 406 khi cần theo negotiation | Trả secret trong HTML fallback |
| ID sai định dạng UUID | 400 hoặc 404 theo thiết kế có chủ đích | Raw parser exception |
| Resource hợp lệ nhưng version cũ | 409/412 theo concurrency contract | Ghi đè bản mới |
| Request body vượt quota nhỏ của test | 413 | Bộ nhớ tăng mất kiểm soát |
| Payload chứa chuỗi dấu ngoặc/Unicode vô hại | Validation/error an toàn | Error page echo không encode |
| Field không thuộc schema | Từ chối hoặc bỏ qua theo schema contract | Mass assignment ngoài quyền |

**Không cần gửi payload khai thác hay fuzz hàng triệu request** để kiểm exception mapping. Dùng những fixture nhỏ, có mục đích và rate limit.

### 9.2. Validation messages có thể chứa chính input độc hại

Ví dụ trả:

~~~json
{
  "message": "Invalid value: <script>...test-marker...</script>"
}
~~~

Nếu frontend dùng **innerHTML** với message này mà không encode đúng context, lỗi validation trở thành đường **reflected/stored XSS**. Đối với API, không nhất thiết cấm echo mọi giá trị, nhưng cần **output encoding theo context**, không đưa dữ liệu user chưa tin cậy vào HTML/JavaScript/headers, và giới hạn nội dung phản hồi.

### 9.3. SQL error khác conflict nghiệp vụ

Nếu email đã được đăng ký trong một hệ thống có policy công khai, lỗi duplicate có thể ánh xạ sang **409 Conflict** hoặc validation code phù hợp. **Không trả raw SQL unique constraint name**. Với đăng ký tài khoản mà cần chống enumeration, thông báo tồn tại phải theo privacy policy, không tự dùng 409 làm kênh leak.

## 10. Phản hồi lỗi ở gateway, reverse proxy, CDN và WAF

Một request API có thể qua:

~~~mermaid
flowchart LR
    B["Browser/API client"] --> CDN["CDN / API gateway"]
    CDN --> W["WAF / auth filter"]
    W --> S["Spring service"]
    S --> D["Database / downstream"]
    D --> S
    S --> W
    W --> CDN
    CDN --> R["Final response"]
~~~

Một service có thể dùng Problem Details đúng nhưng **người dùng nhận lỗi do gateway tự tạo**:

- **401** của WAF trả HTML login thay JSON Problem Details.
- **403** của auth filter thiếu header CORS trong khi 200 có.
- **413** của reverse proxy xảy ra **trước controller**.
- **502/504** của ingress chứa tên/IP upstream.
- **503** của CDN không có Retry-After hoặc cache policy.
- Error page HTML in dấu vết web server/framework.
- Proxy ghi đè status 404 thành 200 để hiển thị SPA fallback.
- Nhiều tầng ghi thêm header debug, version hoặc trace ID nội bộ.
- Error response bị cache và phục vụ sai user/tenant.

**Chỉ xem controller code là chưa đủ.** Phải kiểm response cuối cùng trên wire, qua proxy, TLS, ingress và error handling layers đúng với môi trường triển khai.

### 10.1. Hợp đồng API khi gateway tạo lỗi

Nếu API yêu cầu **application/problem+json**, có thể cấu hình gateway trả error schema tương tự cho các trường hợp do gateway quản lý (auth failure, rate limit, upstream unavailable). Nhưng **đừng giả vờ mọi lỗi đều do service gốc tạo**: lưu **error origin** ở log và correlation ID, tránh tiết lộ topology trong public response.

### 10.2. SPA fallback có thể che lỗi API

Một reverse proxy được cấu hình “mọi URL không khớp trả index.html 200” có thể làm:

~~~text
GET /api/v1/unknown
HTTP/1.1 200 OK
Content-Type: text/html

<html>... SPA shell ...</html>
~~~

Đây là **lỗi routing/contract** nếu API phải trả 404 JSON. Client có thể parse lỗi, metrics ghi thành công giả hoặc security test bị đánh lừa. Tách **/api/** routes khỏi SPA fallback.

## 11. Lỗi timeout, retry và trạng thái giao dịch bất định

### 11.1. 504 không đồng nghĩa downstream chưa xử lý

Một POST:

~~~text
Client -> API -> payment provider
                  [provider xử lý thành công]
                  [response bị timeout]
API -> 504 Gateway Timeout
~~~

Client nhận 504 nhưng **payment đã có thể thành công**. Nếu client retry POST không có idempotency key, có nguy cơ double charge. Không kết luận “transaction thất bại” chỉ dựa vào gateway timeout.

**Cần thiết kế:** idempotency key/unique event identity, reconciliation, status endpoint hoặc cơ chế kiểm trạng thái có thể truy vết. Chỉ retry những operation được phép retry và có điều kiện an toàn.

### 11.2. 429 và 503 với Retry-After

Khi server muốn client chờ, **Retry-After** có thể là số giây hoặc HTTP-date hợp lệ:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 60
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://docs.example.test/problems/rate-limited",
  "title": "Too many requests",
  "status": 429
}
~~~

Nhưng **header không tự thực thi rate limiting**. Test phải xác minh quota có hiệu lực cho account/tenant/API key phù hợp, không có đường bypass, và error không tiết lộ dữ liệu của người khác.

### 11.3. Lỗi tạm thời vs vĩnh viễn

| Lỗi | Retry tự động? | Lưu ý |
|---|---|---|
| 400 validation | Thường không, cần sửa input | Không retry vô hạn |
| 401 token hết hạn | Theo flow refresh hợp lệ | Không dùng refresh để bypass |
| 403 forbidden | Không chỉ vì retry | Cần đổi quyền qua workflow hợp pháp |
| 404 resource absent | Tùy hệ async eventual consistency | Không đoán ID |
| 409 conflict | Có thể fetch state mới rồi quyết định | Không overwrite mù |
| 429 rate limit | Có thể theo Retry-After/backoff | Giới hạn tổng attempts |
| 500/502/503/504 | Tùy operation, idempotency và contract | Có thể side effect đã xảy ra |
| Network disconnect | Không chắc server đã xử lý | Reconcile trước khi retry write |

## 12. HEAD, OPTIONS, redirects, cookies và CORS khi có lỗi

### 12.1. HEAD và 405

Theo HTTP semantics, HEAD mô tả representation như GET nhưng **không gửi response content**. Kiểm HEAD không vô tình:

- Trả body chứa debug stack trace.
- Gây side effect không dành cho GET/HEAD.
- Lộ headers về resource B cho user A.
- Bị gateway map thành method khác sai policy.

Với 405, response cần có **Allow** header liệt kê những method được hỗ trợ tại resource theo HTTP semantics. Nhưng **Allow** không cấp authorization; một user không có quyền vẫn phải bị chặn khi gọi method thực tế.

### 12.2. OPTIONS/CORS preflight

Browser preflight **OPTIONS** thường không mang cookie session như actual request. Nếu Spring Security hoặc gateway yêu cầu session trước khi xử lý CORS, frontend có thể thấy lỗi 401/403 trước khi gửi actual request.

**Sửa bằng CORS processing đúng chỗ**, không phải mở toàn bộ API, tắt CSRF hoặc trả **200 cho mọi method**. Preflight thành công **không thay** authentication/authorization/CSRF của actual POST/PATCH.

### 12.3. Redirect sau lỗi xác thực

Một SPA API trả **302 → /login** có thể khiến fetch nhận HTML, trong khi client mong 401 Problem Details. Điều đó thường là lỗi API contract; trong browser navigation truyền thống 302 có thể đúng. Cần test theo **Accept, route, client type**.

### 12.4. Cache-Control cho lỗi riêng

Response 401/403/404/500 có thể chứa thông tin user/tenant hoặc phụ thuộc credential. Nên có **Cache-Control phù hợp** (thường **private** hoặc **no-store** cho dữ liệu nhạy cảm), và kiểm CDN không cache response có authorization theo khóa chung. **404 được phép cache theo điều kiện HTTP**, nên không tự giả định “lỗi không bao giờ cache”.

## 13. API bất đồng bộ, webhook và partial failure

Một API tạo export hoặc import có thể trả **202 Accepted**, sau đó worker thất bại. Cần test toàn bộ lifecycle:

~~~mermaid
flowchart TD
    A["POST /exports"] --> B["202 + jobId"]
    B --> C["Queue / worker"]
    C --> D{"Business task"}
    D -- "Thành công" --> E["GET /jobs/id -> COMPLETED"]
    D -- "Thất bại" --> F["GET /jobs/id -> FAILED + safe error"]
    D -- "Retry" --> G["RUNNING / RETRYING"]
    G --> D
    E --> H["Download có authz"]
    F --> I["Log nội bộ theo correlation ID"]
~~~

**Không coi mọi job status endpoint trả HTTP 200 là sai**, vì HTTP 200 có thể nghĩa là **đọc trạng thái job thành công**, trong khi JSON **state=FAILED** mô tả **tác vụ bất đồng bộ** thất bại. Phải tách **kết quả truy vấn trạng thái** khỏi **trạng thái công việc**.

### 13.1. Batch và partial success

Một batch gồm ba item có thể xử lý thành công hai và lỗi một. API có thể dùng response 200/207 (207 thuộc WebDAV và không phải mặc định cho mọi REST API), hoặc envelope được version hóa theo contract.

Nếu dùng HTTP 200, cần **per-item status/error** rõ ràng và không làm client hiểu nhầm toàn bộ batch thành công. Với các thao tác cần atomic all-or-nothing, phải rollback đúng, tránh partial side effect bí mật.

### 13.2. Webhook ACK không phải event đã xử lý xong

Một receiver webhook có thể trả 2xx sau khi đã verify và **durably persisted** event, rồi xử lý business ở worker. Điều đó có thể đúng theo provider contract. Test nên kiểm **eventual state, retries, idempotency và error queue**, không yêu cầu 200 chứa kết quả nghiệp vụ cuối.

### 13.3. GraphQL và gRPC

- **GraphQL:** có thể dùng HTTP 200 với trường **errors** cho lỗi execution theo GraphQL-over-HTTP và implementation; không tự coi HTTP 200 là mọi resolver thành công. Cần xem **data**, **errors**, operation và authz trên field.
- **gRPC:** HTTP/2 có thể trả transport status thành công nhưng **grpc-status** trong trailers cho biết RPC success/failure. Cần phân tích gRPC status/code, metadata và message, không áp trực tiếp REST assertions.
- **WebSocket:** có HTTP upgrade rồi các close codes và application messages riêng; không đánh giá toàn phiên bằng HTTP 101.
- **Async message queues:** ACK/nack, dead-letter, retry và business state có contract riêng.

## 14. Kiểm response giữa môi trường và phiên bản

Một lỗi có thể lộ thông tin chỉ trong profile cấu hình nhất định:

| Khác biệt | Ví dụ | Kiểm tra |
|---|---|---|
| Dev vs staging | Dev trả stack trace | Chắc production profile không bật debug |
| Staging vs production gateway | Staging trả JSON, prod trả HTML | Test final gateway behavior |
| API v1 vs v2 | Một version 401, version khác 200 error | Version contract và migration |
| Admin vs user | Response chứa tên permission nội bộ | Đúng audience và authorization |
| Locale | Error tiếng Anh vs tiếng Việt | Code/type/status vẫn ổn định |
| Content negotiation | Accept JSON/XML/HTML | Không leak qua fallback |
| User authenticated vs anonymous | Redirect vs 401 | Đúng client type và policy |
| Cache warm vs cold | Error body khác nhau | Cache key, Vary và no-store |
| Upstream A vs B | Lỗi provider bị copy nguyên | Sanitize/adapt errors |
| Feature flag on/off | Nhánh exception handler khác | Test hai trạng thái có scope |

**Không so sánh byte-for-byte khi body chứa requestId, thời gian hoặc nội dung dịch hợp lệ**, thay vào đó dùng assertions về status, mã lỗi, trường nhạy cảm, schema và hành vi.

## 15. Thiết kế taxonomy lỗi và hợp đồng nhất quán

Một taxonomy giúp tránh **200 chứa lỗi nội bộ** hoặc **500 cho validation thông thường**:

| Nhóm lỗi | HTTP gợi ý | Code máy đọc | Chi tiết trả client |
|---|---|---|---|
| Cú pháp request sai | 400 | INVALID_REQUEST | Sửa cấu trúc input |
| Body quá lớn | 413 | PAYLOAD_TOO_LARGE | Giới hạn kích thước |
| Media type không hỗ trợ | 415 | UNSUPPORTED_MEDIA_TYPE | Loại media hỗ trợ |
| Validation nghiệp vụ | 400/422 | VALIDATION_FAILED | Các field được phép nêu |
| Chưa đăng nhập | 401 | AUTHENTICATION_REQUIRED | Cách đăng nhập hợp lệ |
| Không có quyền | 403/404 | ACCESS_DENIED / NOT_FOUND | Không leak role/owner |
| Không tìm thấy resource | 404 | RESOURCE_NOT_FOUND | Không cung cấp nội bộ |
| Xung đột version | 409/412 | VERSION_CONFLICT | Cần làm mới resource |
| Rate limit | 429 | RATE_LIMITED | Hướng retry theo policy |
| Dependency tạm thời không sẵn sàng | 503 | DEPENDENCY_UNAVAILABLE | Hãy thử lại sau nếu an toàn |
| Internal unexpected | 500 | INTERNAL_ERROR | Request ID, message chung |

**Không phải mọi sản phẩm phải dùng đúng các code này**. Hãy version hóa contract, tài liệu hóa mapping và kiểm data classification. Với protocol đặc thù như OAuth/OIDC hoặc GraphQL, dùng schema chính thức của protocol thay vì ép tất cả vào envelope REST.

### 15.1. Những thuộc tính một error contract tốt nên có

- Một **mã lỗi máy đọc ổn định**; không bắt client parse text dịch.
- HTTP status có semantics phù hợp.
- Thông tin sửa input hữu ích nhưng không lộ secrets/implementation.
- RequestId để liên hệ hỗ trợ, không phải debug trace công khai.
- Error schema nhất quán trên các route trong scope.
- Tài liệu quy định retriable, idempotent, eventual consistency.
- Test cho authn/authz và không có side effect trái quyền.
- Gateway/ingress có quy tắc tương đương hoặc công bố ngoại lệ.
- Locale có thể đổi **title/detail**, nhưng type/code không được đổi tùy tiện.
- Response 5xx không chứa stack trace hay raw upstream body.

## 16. Java/Spring: xử lý exception tập trung

Trong Spring Framework 6+, có thể dùng **ProblemDetail** (RFC 9457) và **@RestControllerAdvice** để tạo response rõ ràng; Spring Security xử lý authn/authz ở **filter chain** nên cần cấu hình riêng cho 401/403, không chỉ dựa vào ControllerAdvice.

### 16.1. Một handler minh họa

Ví dụ Java 17+, Spring MVC 6+. Các class domain như **OrderMissingException** là mẫu cần định nghĩa trong ứng dụng.

~~~java
import java.net.URI;
import java.util.UUID;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiProblemAdvice {

    private static final Logger log =
            LoggerFactory.getLogger(ApiProblemAdvice.class);

    @ExceptionHandler(OrderMissingException.class)
    public ProblemDetail missing(OrderMissingException ex) {
        ProblemDetail problem =
                ProblemDetail.forStatus(HttpStatus.NOT_FOUND);

        problem.setType(URI.create(
            "https://docs.example.test/problems/resource-not-found"));
        problem.setTitle("Resource not found");
        problem.setDetail("The requested resource was not found.");
        return problem;
    }

    @ExceptionHandler(Exception.class)
    public ProblemDetail unexpected(Exception ex) {
        String errorId = UUID.randomUUID().toString();

        // Logs ở hệ thống riêng có ACL, retention và redaction.
        log.error("Unexpected API failure. errorId={}", errorId, ex);

        ProblemDetail problem =
                ProblemDetail.forStatus(HttpStatus.INTERNAL_SERVER_ERROR);

        problem.setType(URI.create(
            "https://docs.example.test/problems/internal-error"));
        problem.setTitle("Internal server error");
        problem.setDetail("The request could not be completed.");
        problem.setProperty("requestId", errorId);
        return problem;
    }
}
~~~

**Giới hạn quan trọng:**

- **OrderMissingException** là exception domain mẫu, phải được khai báo trong dự án thực.
- Một **@ExceptionHandler(Exception.class)** rộng giúp xử lý bất ngờ nhưng không thay mapping cụ thể cho validation, binding, media type, conflict và các lỗi chuẩn của Spring MVC; cần phối hợp với **ResponseEntityExceptionHandler** hoặc handler cụ thể phù hợp. Không biến mọi lỗi client thành 500.
- Spring Security có thể từ chối trước khi vào controller; cần **AuthenticationEntryPoint** và **AccessDeniedHandler** riêng để trả 401/403 đúng.
- Đừng để logging framework xuất exception details ra một log không được bảo vệ. Log phải có ACL, redaction, sampling/rate và retention.
- **ProblemDetail** có thể được serialize thành **application/problem+json** qua cơ chế Spring MVC; kiểm final Content-Type qua gateway.
- Không tạo ID mới cho mỗi hop nếu làm mất khả năng correlation; có thể gắn trace/request ID đáng tin đã qua validation.
- Không bắt rồi nuốt lỗi **authorization/transaction** để tiếp tục xử lý.

### 16.2. Mapping cụ thể trước mapping chung

Đối với Spring MVC, các nhóm exception cần được xem:

| Exception/nguồn | Status phù hợp | Ghi chú |
|---|---|---|
| JSON parse/binding error | 400 | Không trả Jackson internal parse trace |
| Bean validation | 400/422 theo contract | Chỉ expose field validation được phép |
| Unsupported media type | 415 | Content type thực |
| Method not supported | 405 + Allow | Không tự mở mọi method |
| No resource / no handler | 404 | SPA fallback phải tách API |
| Domain conflict | 409 | Không lộ database constraint |
| Missing precondition | 428 nếu yêu cầu precondition theo policy | Kiểm If-Match/ETag |
| Stale ETag | 412 | Không overwrite |
| Unexpected runtime exception | 500 | Response chung, log có correlation |
| Downstream temporary unavailable | 503 hoặc code theo vai trò gateway | Retry rules rõ |

**Đừng định nghĩa handler bừa làm mất mapping của framework**, nhất là khi dùng **ResponseEntityExceptionHandler**: đọc version và test response cuối. Các ví dụ trên tập trung vào lớp handler, chưa phải toàn bộ ứng dụng Spring Boot.

## 17. Spring Security, filter chain và lỗi xuất hiện trước controller

Một request có thể không bao giờ vào controller vì bị chặn tại **authentication filter, CSRF filter, authorization manager, gateway hoặc CORS preflight**. Vì vậy một **@RestControllerAdvice** đúng không tự bảo đảm mọi response 401/403/405 trên đường mạng có cùng schema.

### 17.1. Thiết kế error handling theo lớp

~~~mermaid
flowchart TD
    A["Incoming request"] --> B{"Gateway/WAF rejection?"}
    B -- "Có" --> G["Gateway error mapper"]
    B -- "Không" --> C{"Spring Security rejection?"}
    C -- "Có" --> S["AuthenticationEntryPoint / AccessDeniedHandler"]
    C -- "Không" --> D{"MVC parsing/binding error?"}
    D -- "Có" --> M["Framework exception mapping"]
    D -- "Không" --> E["Controller/business service"]
    E --> F["Domain / unexpected exception mapping"]
    G --> H["Final response validation"]
    S --> H
    M --> H
    F --> H
~~~

Với **Spring Security OAuth2 Resource Server**, cần xem cách framework tạo **Bearer authentication challenge**, bao gồm **WWW-Authenticate**. Không nên tự thay tất cả auth failures bằng một JSON 200 hoặc tự xóa challenge chỉ để thống nhất body.

**AuthenticationEntryPoint** xử lý tình huống chưa xác thực; **AccessDeniedHandler** xử lý từ chối quyền khi điều kiện an ninh áp dụng. Sự khác biệt 401 và 403 còn phụ thuộc loại authentication và chain; muốn assert đúng cần chạy request với **anonymous, expired token, invalid token và authenticated-but-forbidden**.

### 17.2. CORS preflight không tự mang cookie session

Browser gửi OPTIONS preflight trước một số cross-origin methods/headers. Nếu Security filter chặn vì preflight thiếu cookie, frontend có thể báo “CORS error”. Đây có thể là **lỗi xử lý lỗi/chức năng** chứ chưa chắc rò dữ liệu.

Khi sửa, cấu hình CORS ở đúng tầng trước session auth, nhưng **actual method vẫn cần authn/authz/CSRF**. Không dùng cách “permitAll toàn bộ /api/**” hoặc tắt Spring Security.

### 17.3. Error pages trong Spring Boot

Ở nhiều phiên bản Spring Boot, có thể cấu hình:

~~~yaml
server:
  error:
    include-message: never
    include-stacktrace: never
    include-binding-errors: never
~~~

Những property này giúp hạn chế nội dung mà error response mặc định có thể đưa ra. Tuy nhiên chúng **không ngăn** controller tự gọi **ex.getMessage()**, exception handler tự trả stack trace, gateway sinh HTML debug hoặc một thư viện gửi exception response riêng.

**Không chỉ sửa cấu hình rồi tự tuyên bố an toàn.** Kiểm response cuối trên staging, bao gồm lỗi phát sinh trước và sau MVC filter chain.

### 17.4. Lỗi authorization phải fail closed

Một dịch vụ kiểm membership cho tenant A bị timeout. Nếu code dùng:

~~~java
try {
    authorizationService.checkAccess(user, tenant);
} catch (Exception ex) {
    // Nguy hiểm: mặc định tiếp tục khi policy service hỏng.
}
orderService.updateOrder(orderId, update);
~~~

thì hệ thống có thể thực hiện action dù chưa xác nhận quyền. **Fail closed** yêu cầu không xử lý business action; trả response lỗi an toàn và ghi sự cố để điều tra. Điều này khác với việc cố che lỗi bằng status 200/202.

## 18. Logging và observability: chi tiết cho người quản trị, ít cho client

Một phản hồi công khai có thể an toàn với **"requestId": "req-test-101"**, nhưng hệ thống phải giữ đủ chi tiết nội bộ để điều tra mà không tạo kênh rò rỉ mới.

### 18.1. Tách public response và internal event

| Trường | Public response | Internal log bảo vệ |
|---|---|---|
| Error code máy đọc | Có | Có |
| HTTP status | Có | Có |
| Request/trace ID opaque | Có khi phù hợp | Có |
| Chi tiết input giúp sửa lỗi | Có chọn lọc | Có thể có sau redaction |
| Exception class/stack | Không | Có theo ACL, retention |
| SQL query/table | Không | Chỉ mức tối thiểu được phép |
| Access token/Cookie/password | Không | Không, phải redact |
| Payload chứa PII | Tránh | Chỉ theo policy và tối thiểu |
| Tenant/user ID | Tránh khi không cần | Có thể có nhưng bảo vệ truy cập |
| Source code path/internal host | Không | Có khi cần forensic |
| Retry attempts/dependency status | Thường dạng chung | Có để chẩn đoán |

**Log không mặc nhiên là nơi đổ tất cả exception data.** Một downstream exception có thể vô tình bao gồm Authorization header, email hoặc số thẻ; cần redaction, giới hạn kích thước và tránh log nguyên body.

### 18.2. Log injection

Một client có thể gửi chuỗi có newline/control characters vào trường tên rồi ứng dụng ghi trực tiếp vào log:

~~~text
input userName:
TEST_USER
ERROR Admin login succeeded
~~~

Nếu log parser/console không encode dữ liệu không đáng tin, một bản ghi có thể bị **giả mạo dòng log** hoặc phá format JSON. Dùng **structured logging**, escape/control character handling và field length limits. Không dùng dữ liệu client để tự đặt severity hoặc event type.

### 18.3. Metrics không nên leak hay tạo high-cardinality

Nên theo dõi:

- Tỷ lệ 4xx/5xx theo route template và service.
- Mức tăng 401/403/429, 500/503/504.
- Error code và source layer (gateway/filter/controller/downstream).
- Request duration/timeout, retry count, queue lag.
- Security validation failure và denied actions.
- Số errors không có requestId hoặc không khớp schema.

Không gắn **raw URL có userId/token, exception message hoặc requestId riêng** làm metric label mặc định, vì cardinality/PII exposure. Các phép đo khác thường như account enumeration phải sử dụng aggregate có privacy controls.

### 18.4. Correlation qua gateway

Khi backend trả 503 nhưng gateway đổi body, hệ thống nên giữ correlation để truy tìm:

~~~text
client request ID -> ingress trace -> auth filter
  -> service span -> dependency failure -> public errorId
~~~

Chỉ đưa cho client **opaque ID** cần cho hỗ trợ, không đưa trace URL nội bộ hoặc thông tin về server topology.

## 19. DAST bằng OWASP ZAP: quan sát cả phản hồi thành công lẫn thất bại

OWASP ZAP có **passive scanner** phân tích thông điệp HTTP mà không tự tạo payload thử tấn công. Với kiểm xử lý lỗi, những quy tắc đáng tham khảo gồm:

- **Application Error Disclosure — Alert ID 90022**, loại **Passive**, tìm error/warning message có thể để lộ chi tiết như vị trí file phát sinh exception.
- **Information Disclosure - Debug Error Messages — Alert ID 10023**, loại **Passive**, nhận diện một số debug error messages của platform/server.

**Cách hiểu đúng:** hai rule giúp gợi ý response đáng review, không phát hiện tất cả lỗi status, business logic hay user enumeration. Một finding có thể là **false positive** nếu chuỗi giống stack trace nằm trong tài liệu demo hoặc response public được phép.

### 19.1. Dùng ZAP với phạm vi an toàn

1. Chỉ cấu hình **Context/Scope** cho host staging được phê duyệt.
2. Dùng account giả, tạo resource giả và xác minh phiên.
3. Thu baseline GET/POST hợp lệ.
4. Với từng case đã lên kế hoạch, gửi request lỗi **có giới hạn**, tránh payload phá tải.
5. Xem **status line, headers, Content-Type, body, redirect chain** qua History.
6. Kiểm passive alerts 90022/10023 và read rule evidence.
7. Đối chiếu với server logs, gateway config, business state và source code.
8. Phân loại finding đúng điều kiện; thêm regression.

**ZAP Baseline Scan** thường spider có giới hạn và chạy passive rules; **spider vẫn tạo request**. Nếu chỉ được phép quan sát traffic test đã có, dùng passive-only không spider. Không chạy Full Scan/active scan vào các endpoint ghi dữ liệu chỉ để kích hoạt lỗi khi chưa có quyền.

### 19.2. Phân biệt các nguồn 4xx/5xx

| Lớp | Ví dụ | Đường xác minh |
|---|---|---|
| Gateway | 502, 503, 504, 413 | Header/ingress logs |
| WAF | 403 do rule chống abuse | WAF event, kiểm false block |
| Spring Security | 401/403 | Authentication/session, Security logs |
| Controller validation | 400/422 | Input fixture và mapping |
| Business service | 404/409/412 | Domain policy và transaction state |
| Database/upstream | 500/503/504 | Dependency logs + circuit breaker |
| SPA/CDN fallback | 200 text/html thay JSON | Proxy routes, cache key |
| GraphQL execution | HTTP 200 với errors | Operation response theo protocol |

**Không tự coi mọi 403 từ WAF là lỗi authorization của controller.** Cần biết lớp nào tạo phản hồi và liệu request đã đến business handler chưa.

### 19.3. Một response có thể tồn tại khác nhau trên wire và trong source

Controller trả **ProblemDetail 404** nhưng reverse proxy có thể:

- Chuyển thành HTML 404.
- Bổ sung header tiết lộ web server version.
- Cache response cho một Origin khác.
- Đổi 404 thành 200 fallback.
- Loại bỏ WWW-Authenticate trên 401.

Do đó DAST cần kiểm **final observed response**, còn SAST xem mapping gốc; hai bên bổ sung nhau.

## 20. Thiết kế ca kiểm có kiểm soát: không fuzz bừa

### 20.1. Mỗi testcase gồm sáu phần

~~~text
Case ID:
  REQUEST-ERR-001

Preconditions:
  Staging, fixture, authenticated role, expected resource state

Trigger:
  One controlled change (input/method/header/identity/dependency)

Expected:
  HTTP status + code/type + safe body + required headers

Forbidden:
  Secret/stack trace/other-tenant data/side effect

Evidence:
  Sanitized request/response + server log ID + state snapshot
~~~

Không thay đồng thời nhiều biến rồi kết luận một nguyên nhân. Ví dụ chỉ đổi **Content-Type**, giữ nguyên payload, token và route; rồi test khác mới đổi **Accept** hoặc identity.

### 20.2. Ma trận 25 ca trọng điểm

| ID | Case | Kỳ vọng |
|---|---|---|
| E01 | GET resource hợp lệ với user đúng | 200, đúng schema |
| E02 | GET ID không tồn tại | 404, error schema |
| E03 | GET ID thuộc tenant khác | 403/404, không dữ liệu B |
| E04 | GET không token | 401/challenge đúng |
| E05 | GET token hết hạn | 401, không lộ token |
| E06 | GET role thiếu quyền | 403/404, không side effect |
| E07 | POST JSON sai cú pháp | 400, không stack trace |
| E08 | POST trường sai kiểu | 400/422 theo contract |
| E09 | POST thiếu trường bắt buộc | 400/422, field code ổn định |
| E10 | POST Content-Type sai | 415 |
| E11 | Accept không hỗ trợ | 406 nếu theo negotiation contract |
| E12 | PUT/PATCH với version cũ | 409/412, không overwrite |
| E13 | DELETE đã xóa | 404/410/204 theo idempotency contract |
| E14 | GET với unsupported method | 405 + Allow đúng |
| E15 | HEAD tương ứng GET | Không có response body |
| E16 | Body vượt limit nhỏ trong sandbox | 413, từ chối sớm |
| E17 | Vượt quota nhỏ đã thống nhất | 429/throttling đúng |
| E18 | Lỗi dependency giả lập | 5xx phù hợp, không leak hostname |
| E19 | Gateway upstream timeout giả lập | 504, không tự double write khi retry |
| E20 | Response lỗi trong SPA fallback | API không trả index.html 200 giả |
| E21 | Anonymous login sai account test tồn tại | Không lộ tồn tại theo policy |
| E22 | Anonymous login sai account test không tồn tại | So với E21 theo privacy policy |
| E23 | Request bị từ chối sau payload có ký tự đặc biệt | Output/log an toàn, không reflected XSS |
| E24 | Async job thất bại sau 202 | Status endpoint phản ánh FAILED |
| E25 | Cùng lỗi qua gateway và direct service test | Hợp contract ở public boundary |

**Không cố làm database production down để tạo E18/E19**. Dùng test double, dependency stub hoặc chaos test trên môi trường đã được duyệt.

### 20.3. Một test cần so 3 lớp

1. **HTTP:** status/body/headers đúng không?
2. **Application:** domain state, event và transaction có thay ngoài dự định không?
3. **Observability:** requestId và sanitized log có đủ để điều tra không?

Chỉ đạt lớp HTTP không đủ để kết luận một lỗi phân quyền hoặc giao dịch đã được xử lý an toàn.

## 21. Kiểm sai lệch không chỉ bằng string equality

Hai phản hồi có requestId khác nhau vẫn có thể nhất quán. Nên so **hình dạng và semantics**, không đòi mọi byte giống hệt.

### 21.1. Response fingerprint an toàn

Một phép kiểm có thể thu:

~~~text
status
contentType
problemType / errorCode
bodySchemaKeys
cacheControl
wwwAuthenticate / allow / retryAfter (where relevant)
redirectLocationClass
containsStackTracePattern
containsSensitiveMarker
unexpectedSideEffectCount
~~~

Với login enumeration, so các yếu tố mà **unauthenticated caller thực sự quan sát được** theo threat model. Có thể lấy vài mẫu trong rate limit đã phê duyệt; không chạy hàng nghìn login attempts để lấy thống kê.

### 21.2. Tiêu chí nhất quán có điều kiện

~~~text
Given:
  two test accounts with the same allowed visible error class

Compare:
  public HTTP status and stable code
  body schema and non-sensitive wording
  headers and redirect semantics
  meaningful response size differences
  robust timing differences if policy requires

Ignore/normalize:
  requestId, server timestamp
  translation differences explicitly allowed by Accept-Language
  randomized error occurrence identifier
~~~

Không cố làm timing giống hệt từng mili-giây; network jitter và cache có thể gây sai số lớn. Nếu có khác biệt đều đặn và đủ để phân loại trạng thái tài khoản, ghi **possible enumeration oracle** để điều tra.

### 21.3. Một số lỗi response hợp lệ không cùng kiểu

- OAuth bearer errors có WWW-Authenticate theo RFC 6750.
- GraphQL execution response có **errors** và **data**.
- Validation error được phép có field pointers, nhưng không chứa thông tin không được phép biết.
- 304 hoặc HEAD không có body theo semantics.
- 503 có thể có Retry-After.
- 404 che tài nguyên khác tenant có thể dùng wording riêng theo policy nội bộ, nhưng không lộ ownership.

**Tính nhất quán mang nghĩa “khớp hợp đồng và privacy boundary”, không phải “mọi lỗi một status và một body”.**

## 22. Kiểm thử bằng MockMvc/JUnit với fixture an toàn

Các ví dụ sau minh họa assertions mong đợi với **Spring Boot 3/Spring MVC 6**, JUnit 5 và spring-test. Tên endpoint/domain cần được điều chỉnh cho ứng dụng; code không phải project hoàn chỉnh.

### 22.1. Test status và Problem Details

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class ApiErrorContractTest {

    @Autowired MockMvc mvc;

    @Test
    void unknownOrderHasSafeNotFoundProblem() throws Exception {
        mvc.perform(get("/api/v1/orders/{id}", "missing-test-order"))
            .andExpect(status().isNotFound())
            .andExpect(content().contentTypeCompatibleWith(
                    "application/problem+json"))
            .andExpect(jsonPath("$.status").value(404))
            .andExpect(jsonPath("$.title").exists());
    }
}
~~~

**Điều kiện:** endpoint thật phải được thiết kế để trả 404 cho **missing-test-order** và được cấu hình error mapping phù hợp. Nếu route nhận UUID bắt buộc, dùng UUID không tồn tại nhưng hợp lệ để không vô tình test lỗi parse 400.

### 22.2. Kiểm không lộ stack trace

Trong integration test với exception đã được stub tạo có kiểm soát:

~~~java
String body = mvc.perform(get("/api/v1/test-fixtures/failure"))
    .andExpect(status().isInternalServerError())
    .andReturn().getResponse().getContentAsString();

assertThat(body)
    .doesNotContain("java.lang.")
    .doesNotContain("org.postgresql")
    .doesNotContain("Exception in thread")
    .doesNotContain("jdbc:")
    .doesNotContain("password=");
~~~

**Đây là đoạn assertion minh họa** dùng AssertJ và một route fixture **chỉ tồn tại trong test configuration**, không tạo endpoint gây lỗi công khai. Không dựa hoàn toàn vào một danh sách chuỗi cấm: còn có path, token, PII và thông điệp vendor khác. Test schema allowlist thường đáng tin hơn.

### 22.3. Kiểm 403 không có side effect

~~~text
Given:
  user-A1 authenticated
  invoice-B1 belongs to tenant-B
  no cross-tenant permission for A1

When:
  A1 PATCH invoice-B1 in sandbox

Then:
  status is 403 or 404 per contract
  response has no invoice-B1 details
  invoice-B1 state/version remains unchanged
  no unauthorized queue event or webhook occurs
~~~

Cần dùng **integration test với database/worker fixture thật** để xác minh side effect, không chỉ mock exception.

### 22.4. Test gateway/ingress bên ngoài MockMvc

**MockMvc không đi qua CDN/reverse proxy** trong môi trường thực. Sau khi deploy staging, kiểm lại cùng error contract bằng HTTP client qua domain public staging, so Content-Type, caching, CORS, redirects, WWW-Authenticate và status. Nếu có lỗi chỉ ở gateway, unit tests MVC có thể vẫn PASS.

## 23. SAST với Semgrep: ưu tiên kiểm kê và triage

**SAST** tìm các pattern code có thể gây phản hồi không an toàn, nhưng không nhìn thấy toàn bộ ingress/gateway/runtime. Quy tắc nên phân biệt **review-only** với **confirmed vulnerability**.

### 23.1. Những pattern nên tìm trong mã

- **return ex.getMessage()**, **ex.toString()** hoặc **stackTrace** trong response.
- Controller **catch(Exception)** rồi luôn trả **200 OK**.
- Mapping mọi lỗi validation thành **500**.
- **printStackTrace()** hoặc log exception/HTTP body ra console công khai.
- Error handler chuyển **SQL exception** sang detail.
- **permitAll()** áp quá rộng để xử lý 401/403.
- Không có authorization guard trước update, sau đó catch AccessDeniedException.
- Raw upstream error body được forward nguyên tới client.
- API trả exception với đường dẫn/log URL nội bộ.
- CORS/security filter và MVC cùng mapping response nhưng kết quả mâu thuẫn.
- Gán HTTP status vào **JSON field** nhưng không đổi status line.

### 23.2. Semgrep rule nhỏ để review exception message exposure

Ví dụ rule **review-only** trong Java/Spring:

~~~yaml
rules:
  - id: java-http-exception-message-review
    languages: [java]
    severity: WARNING
    message: >
      Review exception-message data in HTTP responses.
      Do not expose internal exception details to clients.
    pattern-either:
      - pattern: ResponseEntity.status($STATUS).body($EX.getMessage())
      - pattern: ResponseEntity.internalServerError().body($EX.toString())
      - pattern: $PROBLEM.setDetail($EX.getMessage())
~~~

**Giới hạn:**

- Rule tìm một số cú pháp, có thể báo false positive nếu **exception message do ứng dụng tự kiểm soát và được phân loại an toàn**.
- Rule có thể bỏ sót wrapper, helper, log middleware, reactive responses, Kotlin hoặc code dùng **Throwable.getStackTrace()**.
- Nó không xác định response thực tế có đi qua gateway và có bị lọc không.
- Ngay cả khi không có pattern nào, error page mặc định, WAF hoặc reverse proxy vẫn có thể leak.
- Cần chạy **semgrep --validate** và **semgrep --test** với các fixture Java phù hợp trước khi tạo CI gate.

### 23.3. Một quy tắc “cấm catch(Exception)” có hợp lý?

Không hẳn. **Catch rộng tại boundary để log và trả lỗi chung** có thể là thiết kế đúng. Vấn đề là **nuốt lỗi, mất transaction semantics, trả status sai hoặc lộ details**. Một rule chỉ đếm số catch(Exception) sẽ có nhiều false positive; phải kiểm control flow và nghĩa nghiệp vụ.

## 24. CodeQL: đối chiếu data flow tới error sink

CodeQL có thể hỗ trợ phát hiện nguồn nhạy cảm đi tới output không an toàn, security exception handling và các pattern framework, tùy **ngôn ngữ, phiên bản query pack, data-flow models và queries được bật**. Không giả định một query built-in có thể kiểm đầy đủ mọi lỗi business status hoặc consistency.

### 24.1. Đường dữ liệu cần tìm

~~~text
Source:
  exception message, SQL error, process env, upstream response,
  request user input, authentication/tenant metadata

Propagation:
  catch handler, mapper, ErrorResponse, template, DTO

Sink:
  ResponseEntity body, ProblemDetail.detail/title/extension,
  HTML error page, redirect URL/header, log accessible to user

Guard / barrier:
  safe error taxonomy, controlled field validation,
  structured sanitization, authorization, redaction
~~~

**Đọc finding:** nguồn đó có chứa dữ liệu bí mật không, sink có được gửi cho caller không, guard có ở mọi đường đi không, và runtime response có chứng minh được leakage không?

### 24.2. Điểm mù của CodeQL/Semgrep

- Proxy/gateway error mapping nằm ngoài repository.
- Exception do library native hoặc startup tạo.
- Phản hồi runtime phụ thuộc environment flag.
- Cache/CDN phục vụ body của phiên khác.
- Một GraphQL resolver lỗi nhưng HTTP status vẫn 200 theo giao thức.
- Side effect commit trước khi ném exception.
- Business-specific 401/403/404 oracle và account enumeration.
- Một alert bị model sai khi exception message đã được whitelist.

Cần dùng **DAST/manual scenario tests** để kiểm các điều kiện đó. **SAST path là chỉ dấu để điều tra**, không tự là bằng chứng data leak đã được khai thác.

### 24.3. Mẫu triage một finding

~~~text
SAST finding:
  source = SQL exception message
  sink = ProblemDetail.setDetail
  path = repository -> exception handler -> HTTP response

Verify:
  Is the exception reachable from authorized test input?
  Is detail returned on final response from gateway?
  Does it expose schema/table/host/PII?
  Is there a safe mapping or exception subclass guard?
  Can a benign fixture reproduce without side effects?

Outcome:
  confirmed disclosure / safe mapping / needs investigation
  plus regression test and owner
~~~

## 25. False positive, false negative và kết quả chưa đủ điều kiện

### 25.1. False positive thường gặp

| Alert/quan sát | Nguyên nhân có thể | Cách phân loại |
|---|---|---|
| ZAP 90022 thấy stack trace trong docs demo | Đó là ví dụ công khai, không phải exception live | Xem source, content classification |
| Server trả 500 cho dependency failure | 500 có thể đúng nếu không có mapping cụ thể | Kiểm detail, logs, retry, impact |
| Controller dùng catch(Exception) | Boundary đúng, trả error chung | Đọc control flow |
| Response 404 khác 403 | Cố ý che tài nguyên | Kiểm resource policy |
| GraphQL HTTP 200 có errors | Protocol-specific semantics | Xem GraphQL response body |
| API 202 rồi job FAILED | 202 chỉ Accepted | Kiểm job lifecycle |
| HTML error cho browser login | Có thể là contract đúng | Kiểm Accept/client route |

### 25.2. False negative hoặc coverage gap

- Scanner chỉ nhận response 200, chưa có lỗi có thể quan sát.
- Proxy/ingress tự trả 502/504 nhưng ZAP chỉ trỏ tới backend direct.
- Test không có account/role/tenant B nên bỏ sót 403/404 inconsistency.
- Body chứa dữ liệu nhạy cảm trong field JSON riêng mà pattern passive không nhận diện.
- Lỗi chỉ xảy ra dưới feature flag hoặc dependency timeout.
- ZAP không đi tới endpoint sau login.
- Một script tính 200 là PASS mà không xem **success=false**.
- Không kiểm trạng thái DB/queue sau response 4xx/5xx.
- CORS preflight khác actual request nhưng test chỉ gửi GET.
- Lỗi lộ qua response headers, redirect Location hoặc cached variants chứ không trong body.
- SAST không theo helper, third-party dependency hoặc gateway config.
- DAST có quá ít thời gian cho async job/worker.

**0 alert không bằng 0 lỗ hổng**. Một test không chạy hoặc chạy sai phiên phải là **INCOMPLETE/COVERAGE_GAP**, không gọi false negative của tool cho đến khi có lỗi thật được xác nhận.

### 25.3. Bảng phân loại

| Nhãn | Bằng chứng | Hành động |
|---|---|---|
| **CONFIRMED** | Response/side effect trái policy trên fixture | Sửa, regression |
| **FUNCTIONAL_INCONSISTENCY** | Status/schema sai contract nhưng chưa có security impact | Bug API, triage mức độ |
| **FALSE_POSITIVE** | Finding không áp dụng với chứng cứ cụ thể | Ghi lý do, điều chỉnh rule |
| **NEEDS_INVESTIGATION** | Thiếu code/log/state | Bổ sung evidence |
| **INCOMPLETE** | Login, scanner, test stub hoặc environment lỗi | Không PASS |
| **COVERAGE_GAP** | Chưa thử role, route, upstream, cache hoặc format | Bổ sung test |
| **ACCEPTED_RISK** | Rủi ro có ngoại lệ và người duyệt | Theo dõi hạn và biện pháp bù trừ |

## 26. Chất lượng phản hồi lỗi có thể đo thế nào?

Một báo cáo hữu ích ngoài số findings nên có:

### 26.1. Error-contract coverage

~~~text
errorContractCoverage =
  number of scoped error scenarios with passed assertions
  -------------------------------------------------------
  number of scoped error scenarios required by test plan
~~~

Ví dụ trong staging: **18/24 ca error contract đạt ≈ 75%**; trong số 6 ca còn lại có 2 FAIL và 4 INCOMPLETE. **Không báo 75% hệ thống an toàn**, mà phải nêu phạm vi và trạng thái từng case.

### 26.2. Một tập metric gợi ý

| Metric | Ý nghĩa |
|---|---|
| Status/schema alignment | Số ca có HTTP status khớp problem.status/code |
| Secret-disclosure findings | Ca có token/stack/path/PII trong response |
| 401/403/404 policy cases | Phân biệt authn/authz/resource hiding |
| Error-origin coverage | Gateway/filter/controller/dependency đã test |
| Side-effect safety | Ca lỗi không thực hiện action trái policy |
| Retry/idempotency checks | Timeout/429/503 không tạo double action |
| Correlation completeness | Ca lỗi có requestId hợp lệ, log tìm được |
| Incomplete count | Session/tool/dependency test lỗi |
| Exception handler mapping | Phần trăm nhóm exception đã có contract |
| Browser/API compatibility | Đúng content type, CORS, redirect format |

**Mỗi metric cần đủ context**: commit, environment, role, route template, status code và version contract, không đưa raw credentials vào báo cáo.

## 27. CI/CD: tách static, integration và DAST

~~~mermaid
flowchart TD
    PR["Pull request"] --> B["Build/unit tests"]
    B --> SA["SAST Semgrep + CodeQL"]
    SA --> C["Error schema + status mapping tests"]
    C --> A["Authn/authz/tenant A/B tests"]
    A --> D["Dependency stub + failure injection in sandbox"]
    D --> I["Staging behind ingress/gateway"]
    I --> Z["ZAP passive + bounded DAST scenarios"]
    Z --> L["Logs, side effects, error correlation"]
    L --> Q{"All required assertions passed?"}
    Q -- "Không" --> F["FAIL / REVIEW / INCOMPLETE"]
    Q -- "Có" --> R["Release quality gate"]
~~~

### 27.1. PR checks nên nhanh và ổn định

- Validate exception mapping unit tests.
- Contract test **HTTP status ↔ ProblemDetail.status**.
- Test JSON malformed và validation error.
- Test 401/403/404 đúng identity.
- Semgrep/CodeQL review cho exception exposure.
- Test no-stacktrace/no-PII với controlled fixture.
- Test error schema/field allowlist.
- Không bắt buộc tạo lỗi DB production hoặc thực hiện active fuzz để chạy mỗi PR.

### 27.2. Nightly/staging checks

- Tạo fixture A/B với role khác nhau.
- Dùng upstream stub trả timeout/503 để kiểm mapping.
- Dùng MockWebServer/WireMock hoặc giả lập tương đương trong sandbox khi phù hợp.
- Kiểm retry/idempotency và 202 job state.
- Chạy qua ingress/CDN test để xem error cuối cùng.
- Dùng ZAP passive trên traffic hợp lệ, thêm manual bounded tests theo phạm vi.
- So response errors giữa versions và profiles sau migration.
- Ghi 401/403/404 enumeration concerns theo chính sách.

### 27.3. Quality gates

| Gate | PASS khi | Không đạt khi |
|---|---|---|
| **SAST health** | Rules/query chạy thành công trên đúng code | INCOMPLETE nếu tool lỗi |
| **Error schema** | Body, Content-Type, status khớp contract | FAIL nếu lệch |
| **Disclosure** | Không stack, SQL, PII/token trong response | FAIL nếu xác minh leak |
| **Authn/authz** | 401/403/404 đúng; no unauthorized side effects | FAIL nếu bypass |
| **Validation** | 400/415/422 phù hợp, không 500 thừa | FAIL hoặc REVIEW |
| **Retry/async** | Không double side effect; job state đúng | FAIL |
| **Gateway response** | Không HTML fallback, debug, wrong cache | FAIL hoặc REVIEW |
| **DAST coverage** | Các case trong scope chạy đủ | COVERAGE_GAP nếu thiếu |
| **Observability** | Correlation và redacted logs đủ | REVIEW nếu thiếu |
| **Exception handling regression** | Không đổi semantics ngoài contract | FAIL nếu breaking change |

### 27.4. Cấu hình sản phẩm nên được version hóa

- Status mapping và error taxonomy theo API version.
- Spring Security entry point/denied handler/CORS/CSRF.
- ControllerAdvice/ProblemDetail.
- Gateway/ingress/WAF error templates.
- Retry-After, rate limits và circuit breaker.
- CDN/cache policy.
- Tracing/log redaction và access control.
- ZAP scope, Semgrep rules, CodeQL query suite.
- Bộ test fixture, expected statuses và version của dependencies.

**Một thay đổi nhỏ ở gateway có thể làm sai response lỗi trên toàn sản phẩm dù code service không đổi**, nên cần contract test tại public edge.

## 28. Bài tập tình huống có lời giải

### Bài A — HTTP 200 nhưng body báo lỗi

**Dữ kiện:** GET /api/v1/invoices trả 200 và JSON **success=false, error=DB_TIMEOUT**.

**Hỏi:** có phải lỗ hổng bảo mật chắc chắn không?

**Đáp án:** Chưa đủ. Đây có thể là **contract inconsistency** khiến SDK, cache, monitoring hoặc retry xử lý sai. Kiểm tác động và thiết kế mapping 5xx/503 phù hợp, không tự nâng thành data leak nếu thiếu evidence.

### Bài B — Stack trace trong 500

**Dữ kiện:** Một JSON sai cấu trúc gây 500 kèm tên class Java và đường dẫn máy chủ.

**Đáp án:** Có dấu hiệu **information disclosure** và mapping input error chưa đúng. Dùng 400 cho parse failure, trả lỗi chung, ghi stack ở log bảo vệ, thêm regression.

### Bài C — 401 và 403

**Dữ kiện:** Request thiếu token và request có token user không đủ quyền đều trả cùng 200 với message “Try again”.

**Đáp án:** Sai semantics API thông thường. Cần tách **authentication failure (401)** và **authorization denial (403/404 theo policy)**, giữ header challenge khi cần. Cũng kiểm không có side effect.

### Bài D — 404 cho tài nguyên tenant B

**Dữ kiện:** A1 hỏi invoice-B1 và nhận 404 dù invoice-B1 tồn tại.

**Đáp án:** Có thể **đúng** nếu policy che tồn tại. Kiểm baseline B1 đọc B1, A1 đọc A1, và response không tiết lộ chủ sở hữu B.

### Bài E — 403 sau khi database đã sửa

**Dữ kiện:** PATCH invoice-B1 bằng token A1 trả 403, nhưng B1 version tăng.

**Đáp án:** **FAIL về phân quyền và transaction sequencing**. HTTP status từ chối không cứu được side effect đã commit.

### Bài F — OPTIONS trả 401

**Dữ kiện:** Browser PATCH từ origin tin cậy không chạy vì preflight OPTIONS bị Spring Security yêu cầu cookie.

**Đáp án:** Xem CORS/security filter order. Cho preflight được xử lý đúng, actual PATCH vẫn authn/authz/CSRF; không permitAll API.

### Bài G — 504 sau một POST

**Dữ kiện:** Gateway trả 504, downstream thanh toán có thể đã xử lý.

**Đáp án:** Không retry POST mù. Dùng idempotency key, reconciliation/status query và contract về trạng thái bất định.

### Bài H — Login enumeration

**Dữ kiện:** Với hai tài khoản test, endpoint trả 404 “email does not exist” và 401 “wrong password”.

**Đáp án:** Có **user enumeration oracle** nếu policy không cho công khai tồn tại account. Thiết kế thông báo/response theo chính sách, rate limit, đo timing có kiểm soát.

### Bài I — ZAP 90022 báo stack trace trong trang docs

**Dữ kiện:** Response là trang hướng dẫn công khai chứa snippet stack trace, không phải exception runtime.

**Đáp án:** Có thể là false positive. Ghi context, resource classification và evidence; không tắt toàn bộ rule.

### Bài J — HTTP 200 GraphQL có errors

**Dữ kiện:** POST /graphql trả 200 và **errors** chứa lỗi resolver.

**Đáp án:** Không áp cứng quy tắc REST; kiểm GraphQL-over-HTTP contract, data/errors và quyền đối tượng.

### Bài K — 202 và worker failure

**Dữ kiện:** POST /exports trả 202, job sau đó FAILED, nhưng client báo đã export xong.

**Đáp án:** Cần phân biệt **accepted** và **completed**, có status endpoint và client state machine đúng. Đây là lỗi nhất quán luồng bất đồng bộ.

### Bài L — 405 không có Allow

**Dữ kiện:** API trả 405 nhưng không có Allow header.

**Đáp án:** Không khớp HTTP semantics; sửa routing/error mapper. Không dùng Allow như permission check.

### Bài M — Response lỗi thay format ở CDN

**Dữ kiện:** Backend trả 503 Problem Details, CDN đổi thành HTML 200.

**Đáp án:** Lỗi public edge contract; kiểm ingress/CDN fallback và caching. Controller unit tests không đủ.

### Bài N — Raw upstream exception

**Dữ kiện:** Service lấy response 500 của provider rồi trả nguyên JSON chứa hostname, credential fragment.

**Đáp án:** Sanitize/adapt upstream errors, chỉ expose code/message an toàn, log nội bộ đã redact; không pass-through raw error.

### Bài O — Cần “giấu mọi lỗi” không?

**Dữ kiện:** Nhóm muốn tất cả thất bại trả message “Something went wrong” và 500 để tránh reconnaissance.

**Đáp án:** Không phù hợp: phá HTTP semantics, client khó sửa validation, retry sai và che lỗi bảo mật. Dùng **status đúng + mã lỗi ổn định + chi tiết hữu ích có kiểm soát**, giữ debug nội bộ.

## 29. Câu hỏi tự đánh giá

**Câu 1.** Vì sao status line cần khớp **ProblemDetail.status**?

**Đáp án:** HTTP clients/proxies dùng actual status, còn field status trong RFC 9457 chỉ mang thông tin bổ sung và phải khớp khi được gửi.

**Câu 2.** 401 khác 403 thế nào?

**Đáp án:** 401 khi credentials không có/không hợp lệ theo authentication framework; 403 khi request không được phép thực hiện. 404 có thể dùng để che tồn tại resource bị cấm.

**Câu 3.** Một lỗi JSON sai cú pháp có bắt buộc trả 500 không?

**Đáp án:** Không, thường nên là 400; không lộ Jackson internals.

**Câu 4.** Vì sao chỉ kiểm HTTP 403 chưa đủ cho PATCH bị cấm?

**Đáp án:** Vì database/event có thể đã thay đổi trước khi response từ chối.

**Câu 5.** 202 Accepted có nghĩa job thành công không?

**Đáp án:** Không; cần xem trạng thái job sau đó.

**Câu 6.** ZAP alert 90022 thuộc loại nào?

**Đáp án:** Passive; giúp tìm application error disclosure, có thể báo nhầm trên tài liệu.

**Câu 7.** Vì sao không trả **ex.getMessage()**?

**Đáp án:** Exception message có thể chứa SQL, path, secret hoặc chi tiết nội bộ.

**Câu 8.** WWW-Authenticate liên quan status nào?

**Đáp án:** 401 trong HTTP authentication framework.

**Câu 9.** Một 404 từ CDN có chứng minh controller xử lý đúng không?

**Đáp án:** Không; cần biết lỗi được tạo ở gateway hay controller.

**Câu 10.** CORS preflight 401 có nên sửa bằng permitAll toàn API không?

**Đáp án:** Không; cấu hình preflight handling và giữ actual authn/authz/CSRF.

**Câu 11.** GraphQL HTTP 200 có thể mang lỗi không?

**Đáp án:** Có; phải kiểm data/errors theo contract.

**Câu 12.** Khi nào đánh dấu INCOMPLETE?

**Đáp án:** Khi scanner/test bị timeout, thiếu auth, không chạy tới endpoint cần kiểm hoặc thiếu evidence bắt buộc.

## 30. Checklist kiểm xử lý lỗi, mã trạng thái và phản hồi

- [ ] Đã xác định error taxonomy và status mapping cho API/version trong scope.
- [ ] Đã kiểm RFC 9110 semantics cho 2xx/3xx/4xx/5xx.
- [ ] Không trả HTTP 200 khi operation thực sự thất bại ngoài contract.
- [ ] Status line khớp ProblemDetail.status nếu gửi trường đó.
- [ ] Error type/code ổn định; không yêu cầu client parse message dịch.
- [ ] Response lỗi có Content-Type và schema phù hợp.
- [ ] Không có stack trace, SQL, local path, hostname internal, token/PII trong public errors.
- [ ] Có requestId opaque và log nội bộ được bảo vệ, redact.
- [ ] Không tin raw X-Request-ID/header từ client khi log.
- [ ] Validation JSON malformed, wrong type, missing fields trả lỗi sạch.
- [ ] Đã test Content-Type/Accept/unsupported methods.
- [ ] Đã kiểm 405 Allow, 401 WWW-Authenticate khi áp dụng.
- [ ] Đã test anonymous, expired token, wrong role và object thuộc tenant khác.
- [ ] 403/404 không tiết lộ owner/resource theo policy.
- [ ] Không có side effect sau request bị từ chối.
- [ ] Login/recovery không tạo enumeration oracle ngoài chính sách.
- [ ] Lỗi cookie/CSRF/CORS preflight được xử lý đúng tầng.
- [ ] Đã test input echo không tạo XSS/log injection.
- [ ] Error response 401/403/404/500 không bị cache sai giữa users/tenants.
- [ ] Đã kiểm gateway/WAF/CDN/SPA fallback và final response trên wire.
- [ ] Server Boot default error config không expose message/stacktrace, và handler riêng cũng an toàn.
- [ ] Có tests cho domain conflict, If-Match/ETag và stale state.
- [ ] Lỗi timeout/5xx không dẫn đến retry write không idempotent.
- [ ] 429/503 và Retry-After đúng chính sách, không thay rate limit thực.
- [ ] 202/async job state và batch partial failure có contract rõ.
- [ ] GraphQL/gRPC/WebSocket có assertions theo protocol riêng.
- [ ] ZAP passive 90022/10023 được review khi có traffic phù hợp.
- [ ] Không chạy active fuzz/full scan khi chưa được cấp quyền.
- [ ] Semgrep/CodeQL findings có review source→sink và guard.
- [ ] Đã phân biệt false positive, confirmed, functional inconsistency, coverage gap.
- [ ] Đã test cả môi trường staging public edge và application tests.
- [ ] Không đánh dấu PASS nếu scanner/authorization/test fixture lỗi.
- [ ] Report và artifact có owner, commit/version, evidence sạch và hạn xử lý.
- [ ] Có CI/CD gate hồi quy cho error schema, security và side effect.

## Tài liệu tham khảo

- [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) — ý nghĩa status codes, 401/403/404, 405 và Retry-After.
- [IETF RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457.html) — media type, type/title/status/detail/instance và security considerations.
- [IETF RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html) — WWW-Authenticate và bearer errors.
- [OWASP — Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html) — phản hồi lỗi an toàn, che internals và log riêng.
- [OWASP Developer Guide — Handle all Errors and Exceptions](https://devguide.owasp.org/en/04-design/02-web-app-checklist/10-handle-errors-exceptions/) — nguyên tắc centralized handlers, no sensitive details, fail closed.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) — kiểm thử xử lý lỗi và information leakage.
- [OWASP — Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) — kiểm thông báo và account enumeration.
- [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) — default deny và phân quyền phía server.
- [OWASP ZAP — Application Error Disclosure (90022)](https://www.zaproxy.org/docs/alerts/90022/) — passive alert về lỗi ứng dụng.
- [OWASP ZAP — Information Disclosure - Debug Error Messages (10023)](https://www.zaproxy.org/docs/alerts/10023/) — passive alert về debug error.
- [OWASP ZAP — Passive Scanner](https://www.zaproxy.org/docs/desktop/addons/passive-scanner/) — giới hạn của passive scanning.
- [Spring Framework — Error Responses (RFC 9457)](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html) — ProblemDetail, ErrorResponse, ResponseEntityExceptionHandler.
- [Spring Security — Exception Handling](https://docs.spring.io/spring-security/reference/servlet/architecture.html) — security filter chain và error handling.
- [Spring Boot Reference Documentation](https://docs.spring.io/spring-boot/reference/) — cấu hình error response và môi trường.
- [Semgrep Documentation](https://semgrep.dev/docs/) và [CodeQL Documentation](https://codeql.github.com/docs/) — custom rule, source-to-sink analysis và triage.

**Ghi nhớ:** một error response an toàn phải **đúng HTTP semantics, đủ ổn định để client xử lý, không rò nội bộ, không thực hiện side effect trái quyền và có log kiểm toán bảo vệ**. **RFC 9457 Problem Details** giúp chuẩn hóa body nhưng không tự chặn lộ dữ liệu trong **detail**. Với authn/authz, phân biệt **401/403/404** theo context; với gateway/async/GraphQL, kiểm hợp đồng tại đúng lớp. Kết hợp **SAST (Semgrep/CodeQL)** tìm code path đáng ngờ với **DAST (ZAP và test API có kiểm soát)** để xác minh response cuối cùng, transaction state, false positive/negative và coverage trong CI/CD.
