# Không biến observability thành data leak

**Observability** giúp hiểu hệ thống đang vận hành ra sao thông qua **log, metric, trace** và các tín hiệu bổ sung như profile, event, error report hoặc crash dump. Nhưng chính những công cụ dùng để chẩn đoán sự cố có thể tạo ra **một đường sao chép và phát tán dữ liệu nhạy cảm** ngoài luồng nghiệp vụ. Nếu ứng dụng ghi nguyên header `Authorization`, nội dung HTTP request, email khách hàng, câu SQL có tham số hoặc đường dẫn chứa token vào log, dữ liệu đó có thể đi qua collector, message broker, kho tìm kiếm, dashboard, cảnh báo và dịch vụ quan sát bên ngoài.

Mục tiêu **“Không biến observability thành data leak”** không phải tắt ghi nhận khi gặp dữ liệu nhạy cảm. Mục tiêu là **giữ đủ tín hiệu để giám sát, điều tra và quy trách nhiệm nhưng không mở thêm một kênh truy cập trái phép**. Để đạt được điều đó, cần giảm dữ liệu ngay từ nơi phát sinh, kiểm soát từng ranh giới tin cậy và bảo vệ vòng đời telemetry.

Trong chương **Observability** của module **Secure Design Principles**, đây là ứng dụng trực tiếp của **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, giảm bề mặt tấn công, xác định ranh giới tin cậy và xử lý lỗi theo hướng bảo vệ hệ thống**. Những quyết định này nên được đưa vào kiến trúc ngay trước triển khai, thay vì chờ phát hiện token hoặc thông tin khách hàng trong dashboard mới xử lý.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện dữ liệu có thể rò rỉ trong **application log, access log, trace span, metric label, exemplar, error report, profiling, heap dump, network capture và audit event**.
2. Lập bản đồ đường đi telemetry từ producer qua agent/collector tới storage, dashboard, alert và nhà cung cấp ngoài; xác định quyền truy cập ở từng ranh giới.
3. Thiết kế **structured logging với allowlist**, giảm dữ liệu, masking/tokenization và chính sách cấm ghi credential ngay tại nguồn.
4. Kiểm soát thuộc tính trace, baggage, URL, query, exception, tag/label cardinality và cơ chế debug ở production.
5. Thiết kế phân quyền đa tenant, retention, mã hóa, kiểm soát export và cơ chế ứng phó khi log hoặc trace đã chứa dữ liệu nhạy cảm.
6. Xây dựng kiểm thử bảo mật và quy tắc fail-safe giúp observability không trở thành lỗ hổng mới.

## 1. Vì sao telemetry có thể trở thành kho dữ liệu nhạy cảm?

Giả sử API đăng nhập nhận:

```http
POST /api/login HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "email": "customer@example.invalid",
  "password": "<password>"
}
```

Một middleware debug ghi `JSON.stringify(request)` có thể sao chép **password và access token** vào log. Ngay cả khi database mã hóa các trường cần bảo vệ, log có thể được xem bởi đội hỗ trợ, hệ thống tìm kiếm, môi trường staging hoặc dịch vụ SaaS khác; việc mã hóa database không còn đủ.

Tương tự, một trace span ghi `http.url` với URL đầy đủ `/reset-password?token=...` có thể làm lộ reset token. Metric `api_requests_total{user_email="..."}` không chỉ tạo vấn đề *high cardinality*: nó còn đưa thông tin cá nhân vào time-series storage và có thể bị nhân bản qua dashboard hoặc hệ thống cảnh báo.

### 1.1. Hệ quả bảo mật theo từng thuộc tính

| Thuộc tính | Telemetry có thể gây ra điều gì? | Ví dụ |
|---|---|---|
| **Confidentiality** | Lộ credential, PII, dữ liệu tài chính/nội dung khách hàng | Access token trong log; email trong label |
| **Integrity** | Kẻ tấn công chèn bản ghi giả hoặc đánh lừa điều tra | Tên file chứa newline làm giả dòng log |
| **Availability** | Payload log lớn hoặc label vô hạn làm nghẽn collector/storage | Dump toàn bộ response; metric theo từng order ID |
| **Accountability** | Không xác định được nguồn sự kiện thật; quyền xem log quá rộng | Nhiều service ghi actor tự khai, audit bị trộn với debug |

Một thiết kế quan sát an toàn phải bảo vệ cả **thông tin**, **độ tin cậy của dấu vết** và **khả năng tiếp tục vận hành** khi pipeline telemetry quá tải.

## 2. Inventory dữ liệu và các bề mặt rò rỉ

Không chỉ logger mới tạo telemetry. Cần khảo sát tất cả đường phát sinh:

| Bề mặt | Dữ liệu dễ vô tình thu thập | Biện pháp chính |
|---|---|---|
| HTTP access log | URL đầy đủ, query, cookie, IP, user-agent, header xác thực | Log method, route template, status; bỏ query/header bí mật |
| Application log | DTO, request/response body, user object, exception details | Structured fields allowlist, mã lỗi chuẩn hóa |
| Distributed trace | Span attribute, exception, link, event, baggage | Chỉ gắn thuộc tính chấp thuận; tránh payload/token/PII |
| Metrics | User ID, email, URL thô, session ID, tenant ID | Label cardinality thấp, nhóm an toàn; không dùng secret |
| Exemplars | Trace/span ID nối metric đến một trace cụ thể | Bảo vệ đường truy cập trace và liên kết truy vấn |
| Error reporting | Stack, local variable, message, breadcrumb, screenshot | Filter dữ liệu đầu vào, hạn chế capture và quyền xem |
| Continuous profiling | Stack, symbol, allocation, metadata runtime | Kiểm tra dữ liệu thu và hạn chế quyền truy cập |
| Heap/core dump | Bộ nhớ có token, khóa, dữ liệu giải mã và session | Không tạo mặc định rộng; mã hóa, giới hạn lưu và xóa |
| Database/SQL telemetry | Query text, literal tham số, row/column mẫu | Query fingerprint, bind parameter không log giá trị |
| Network packet capture | Request/response và dữ liệu mạng khi được giải mã | Chỉ thu có mục đích, thời hạn, approval và vùng bảo vệ |
| Audit event | Actor, resource ID, thông tin truy cập dữ liệu nhạy cảm | Schema tối thiểu, retention và quyền truy cập riêng |
| Alert, dashboard, ticket | Snippet log, link trace, nội dung thông báo | Redaction trước khi gửi, giới hạn người nhận/quyền mở |

**Dữ liệu được thu trong tình huống lỗi thường nguy hiểm hơn lúc bình thường.** Stack trace có thể chứa query, thông báo lỗi gắn với input người dùng hoặc trạng thái request. Khi sự cố tăng mạnh, hệ thống có thể tự bật debug, lưu nhiều payload hơn và làm tăng rủi ro đúng thời điểm an ninh yếu.

### 2.1. Phân loại trước khi ghi

Một cách chia phạm vi:

| Nhóm | Ví dụ | Chính sách telemetry tham khảo |
|---|---|---|
| **Bí mật truy cập** | Password, API key, session cookie, refresh/access token, private key, OTP | **Không ghi nguyên văn** vào log/trace/metric/alert |
| **Dữ liệu cá nhân hoặc nhạy cảm** | Email, điện thoại, địa chỉ, nội dung hồ sơ, thông tin thanh toán | Chỉ ghi nếu thật sự cần, có cơ sở và kiểm soát; ưu tiên ID/thông số tổng hợp |
| **Định danh nội bộ** | User ID, tenant ID, object ID, IP, correlation ID | Dùng có mục đích, kiểm soát phạm vi, retention và khả năng liên kết |
| **Dữ liệu vận hành** | Status code, route template, latency, error class, pool usage | Thường đủ cho nhiều trường hợp quan sát; vẫn cần kiểm soát nguồn |

**Hash không tự biến thông tin thành vô danh.** Một email hash bằng thuật toán phổ biến vẫn có thể bị đoán từ danh sách email; hash ổn định còn cho phép liên kết hành vi của cùng một người qua nhiều hệ thống. Khi cần đối chiếu, cân nhắc mã định danh nội bộ hoặc HMAC với khóa được bảo vệ và vòng đời phù hợp; không biến trường đã băm thành label vô hạn.

## 3. Ranh giới tin cậy của đường telemetry

Một luồng điển hình:

```mermaid
flowchart LR
    C["Client / User"] --> A["Application & SDK"]
    A --> G["Agent / Sidecar"]
    G --> K["Collector / Processor"]
    K --> S[("Protected Telemetry Store")]
    S --> D["Dashboard / Search"]
    S --> L["Alert / Ticket / Chat"]
    K --> V["External Observability Vendor"]
    D --> U["Ops / Security / Support"]
    V --> U
```

Mỗi mũi tên là một điểm phải kiểm tra:

1. **Client → ứng dụng:** payload từ bên ngoài là dữ liệu không tin cậy, không đưa nguyên văn vào log.
2. **Ứng dụng → agent:** process/sidecar có thể đọc stdout, env hoặc telemetry chứa bí mật; phải giới hạn quyền runtime và cấu hình thu thập.
3. **Agent → collector:** xác thực workload và mã hóa kênh khi phù hợp; tránh endpoint ingest công khai không bảo vệ.
4. **Collector → storage/vender:** schema, redaction, phân loại, routing theo tenant, địa lý và quyền truy cập; không tự gửi dữ liệu ngoài lãnh thổ hoặc sang tài khoản SaaS khác mà chưa đánh giá.
5. **Storage → dashboard/query:** RBAC/ABAC, lọc tenant, giới hạn export; tài khoản hỗ trợ không mặc nhiên được đọc toàn bộ log production.
6. **Storage → alert/ticket/chat:** webhook hoặc email có thể gửi snippet tới người nhận mới; phải kiểm soát nội dung và đích gửi.
7. **Debug/incident tools:** khả năng đọc heap dump, session replay hoặc packet capture phải được coi là quyền đặc biệt, có audit.

**Tín hiệu được phép phát từ service A chưa chắc được phép gửi sang service B hoặc vendor C.** Xác định mục đích xử lý, nơi lưu và quyền truy vấn trước khi mở đường telemetry.

### 3.1. Các đường rò rỉ bị bỏ sót

- CI pipeline in toàn bộ environment hoặc HTTP response khi job lỗi.
- APM agent tự động thu request body hoặc DB statement.
- SDK error reporting ghi breadcrumbs có query parameter/token.
- Alert gửi hàng chục dòng stack trace sang email/ticket không có phân quyền production.
- Dashboard công khai hoặc chia sẻ link truy vấn log không có TTL/kiểm tra quyền.
- Môi trường thử nghiệm sao chép log production vào một workspace ít kiểm soát.
- Support export log ra CSV; file được tải xuống laptop hoặc dịch vụ ngoài.
- Log sample được đưa vào tài liệu, bug report hoặc công cụ hỗ trợ AI mà chưa đánh giá dữ liệu.

## 4. Giảm dữ liệu ngay từ producer: allowlist thay vì “log tất cả rồi che”

Biện pháp mạnh nhất thường là **không tạo bản sao nhạy cảm từ đầu**. Chỉ định những trường được phép ghi cho từng event và dùng structured logging.

### 4.1. Từ log nguy hiểm sang log có cấu trúc

**Không nên:**

```typescript
// Không làm trong production:
logger.info("request received", {
  headers: req.headers,
  body: req.body,
  url: req.originalUrl,
  user: req.user
});
```

Ví dụ này có thể làm lộ token, cookie, password, profile và URL chứa secret. Logger/collector không nên cần xem payload này để tính request rate và latency.

**Nên:**

```json
{
  "event": "http.request.completed",
  "service": "orders-api",
  "method": "POST",
  "route": "/orders/{id}/confirm",
  "status_code": 200,
  "duration_ms": 42,
  "error_code": null,
  "request_id": "req-8f24",
  "trace_id": "trace-ref-92",
  "tenant_scope": "authenticated"
}
```

Thông thường chỉ cần method, **route template**, HTTP status, latency và mã lỗi đã chuẩn hóa. Khi nghiệp vụ cần audit actor/resource, hãy tạo audit event riêng có bảo vệ và retention tương ứng; không nhét dữ liệu cá nhân vào mọi access log.

### 4.2. Mã giả TypeScript: schema cho từng loại log

```typescript
type HttpResultEvent = {
  event: "http.request.completed";
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
  route: string;       // Route template do server xác định
  status_code: number;
  duration_ms: number;
  request_id: string;  // ID chuẩn hóa
  error_code?: string; // Enum được kiểm soát
};

function logHttpResult(
  logger: { info: (event: HttpResultEvent) => void },
  input: HttpResultEvent
) {
  // Kiểm tra cả hình dạng và giá trị theo allowlist thực tế.
  const safe: HttpResultEvent = {
    event: "http.request.completed",
    method: input.method,
    route: approvedRouteTemplate(input.route),
    status_code: validateStatus(input.status_code),
    duration_ms: boundedDuration(input.duration_ms),
    request_id: normalizeRequestId(input.request_id),
    error_code: normalizeErrorCode(input.error_code)
  };
  logger.info(safe);
}
```

Đây là **mã giả minh họa kiến trúc**, các hàm validate/normalize phải được hiện thực và kiểm thử trong dự án. Lưu ý TypeScript type **không kiểm tra dữ liệu runtime**; nếu logger nhận object từ JavaScript, từ thư viện bên ngoài hoặc từ client, vẫn cần kiểm tra giá trị thực. `approvedRouteTemplate` phải trả template server định nghĩa, không chỉ xóa dấu `?` khỏi URL thô rồi tin là an toàn.

### 4.3. Error code thay vì exception body

Với lỗi xác thực, log `AUTH_TOKEN_INVALID`, nguồn service, thời gian và decision outcome thay vì log raw bearer token hoặc nội dung exception chứa token. Với lỗi SQL, log mã phân loại, query fingerprint/operation name và request correlation; **không log câu SQL có giá trị tham số nhạy cảm**. Với lỗi validation, log field name đã được duyệt và loại lỗi, không sao chép giá trị user nhập.

## 5. Redaction, masking và pseudonymization: cần đúng nơi và đúng mục tiêu

### 5.1. Các chiến lược

| Chiến lược | Ví dụ | Điểm mạnh | Giới hạn |
|---|---|---|---|
| **Không thu thập** | Không đọc HTTP body để log | Giảm rủi ro từ gốc | Phải thiết kế telemetry theo nhu cầu thay vì mặc định thu tất cả |
| **Field allowlist** | Chỉ `route_template`, `status_code`, `duration_ms` | Dễ review schema | Phải kiểm soát giá trị field được chọn và field động |
| **Redaction** | `authorization: "[REDACTED]"` | Giữ cấu trúc sự kiện nhưng bỏ secret | Regex/key matching có thể bỏ sót biến thể hoặc dữ liệu nested |
| **Masking** | Chỉ hiện 4 ký tự cuối của mã tham chiếu khi hợp lệ | Hữu ích cho support | Phần giữ lại vẫn có thể nhạy cảm/liên kết được |
| **Tokenization** | Thay user identifier bằng mã tham chiếu nội bộ | Cho phép điều tra hạn chế mà không ghi raw value | Hệ thống ánh xạ token phải được bảo vệ và có retention |
| **Aggregation** | Tổng số 401 theo route/time window | Giảm rủi ro rò từng cá nhân | Không phù hợp khi cần audit từng hành động |

**Redaction ở collector là lớp phòng vệ thứ hai**, không phải lý do để ứng dụng thoải mái phát secret. Trước khi đến collector, raw telemetry có thể đã xuất hiện trong stdout, local file, sidecar, broker, memory hoặc debug capture.

### 5.2. Không phụ thuộc hoàn toàn vào regex

Secret có nhiều dạng: cookie, bearer token, query string, base64, JSON lồng, key không có tên “password”, dữ liệu đã URL-encode, exception message và field do bên thứ ba trả về. Regex chỉ che `Authorization: Bearer ...` sẽ bỏ sót phần lớn trường hợp. Chính sách an toàn hơn:

1. **Schema allowlist tại producer**: chỉ tạo field cần cho mục đích quan sát.
2. **Cấm loại dữ liệu** trong SDK/logger: auth header, cookie, body nhạy cảm, key/token/secret ở mọi cấp đối tượng.
3. **Processor kiểm tra lần nữa**: drop/transform trường ngoài schema, loại pattern nhạy cảm đã biết, hạn chế kích thước.
4. **Storage có quyền truy cập hẹp**: giả định vẫn có trường hợp lọt qua redaction.
5. **DLP/scan và kiểm thử định kỳ**: phát hiện mẫu rò mới, phân loại và xử lý sự cố.

Nếu phát hiện redaction thất bại, đừng chỉ cập nhật regex rồi kết luận dữ liệu đã an toàn: bản sao **đã được ghi** ở collector, kho lưu, dashboard, alert hoặc vendor cần được đánh giá và xử lý.

## 6. Log injection và dữ liệu do client kiểm soát

Ngoài việc làm lộ dữ liệu, input không tin cậy có thể làm **giả dấu vết**. Ví dụ tên tài khoản chứa newline và một chuỗi giống prefix log có thể khiến người đọc tưởng có thêm một sự kiện admin. Các chuỗi định dạng kiểu terminal escape có thể thay đổi cách hiển thị.

Các biện pháp:

- Dùng logger có **structured encoding** (ví dụ JSON serialization đúng), không ghép chuỗi `"user=" + userInput` thành log tự do.
- Giới hạn độ dài và ký tự điều khiển của field tự do; escape newline/tab/terminal control và kiểm thử từng sink.
- Không cho client tự đặt `actor_id`, `tenant_id`, `decision` hoặc `audit_event_type` như bằng chứng được xác thực.
- Phân biệt `client_supplied_correlation_id` với ID do server tạo hoặc đã kiểm tra.
- Xác thực nguồn producer khi collector nhận sự kiện; event có tên `admin.login.succeeded` không tự chứng minh người đó đã đăng nhập thật.

Structured logging **giảm rủi ro injection**, nhưng không thay xác minh quyền producer hoặc cơ chế chống sửa dấu vết audit.

## 7. Trace, span attribute và baggage

Distributed tracing làm rõ đường xử lý xuyên service nhưng có thể vô tình phân tán dữ liệu nhạy cảm **sang mọi hop**.

### 7.1. Attribute và span event

Những trường thường phù hợp:

- `service.name`, operation/route template, HTTP method và status.
- Error type chuẩn hóa, latency và dependency role.
- Trace/span ID được tạo đúng định dạng, không chứa bí mật.
- Nhãn môi trường hoặc workload đã được kiểm soát.

Những trường không nên tự động gắn:

- Full URL chứa query hoặc path segment mang token/PII.
- Header `Authorization`, `Cookie`, `Set-Cookie`.
- Raw request/response body, hồ sơ người dùng hoặc payload thanh toán.
- Full SQL với literal tham số, thông tin connection string có password.
- Giá trị `tenant_id`, `user_id` hoặc email ở mọi span không có mục đích và phạm vi rõ.

Không có quy tắc “mọi identifier đều vô hại”. ID khách hàng hoặc tenant có thể đủ để suy ra quan hệ kinh doanh hoặc bị liên kết với dữ liệu khác. Khi cần tương quan cho điều tra, chỉ đưa ID vào sink/trace có **quyền và retention tương ứng**.

### 7.2. Baggage nguy hiểm hơn nhiều người nghĩ

Trong một số công nghệ tracing, **baggage** là metadata được truyền giữa các service, đôi khi qua header HTTP. Nó khác với span attribute chỉ được ghi ở một span. Đưa email, số điện thoại, raw role token hoặc “customer_secret” vào baggage có thể khiến dữ liệu đi qua proxy, nhà cung cấp hoặc service ngoài ranh giới ban đầu.

Thiết kế:

1. Chỉ cho phép **baggage key đã duyệt**, giá trị ngắn và không nhạy cảm.
2. Không coi baggage là nguồn xác thực role, tenant hoặc quyền; nó có thể đến từ bên ngoài.
3. Xóa hoặc dựng lại baggage tại trust boundary trước khi gọi downstream bên ngoài.
4. Kiểm soát kích thước, số key và giá trị để tránh lạm dụng tài nguyên hoặc header overflow.
5. Không dùng baggage để chuyển access token hay thông tin ủy quyền mà service đích phải xác minh độc lập.

### 7.3. Mẫu tạo span an toàn

```typescript
// Pseudocode: API tracing không đại diện cho một SDK cụ thể.
function recordOrderLookup(span, request, result) {
  span.setAttribute("http.request.method", "GET");
  span.setAttribute("http.route", "/orders/{id}");
  span.setAttribute("http.response.status_code", result.statusCode);
  span.setAttribute("app.operation", "orders.read");
  if (result.errorCode) {
    span.setAttribute("app.error_code", normalizedErrorCode(result.errorCode));
  }

  // Không thêm: request.headers.authorization
  // Không thêm: request.body, request.originalUrl, customerEmail
}
```

Không dùng `span.recordException(error)` một cách vô điều kiện nếu exception message/stack của thư viện có thể chứa input, URL hoặc tham số. Cần đánh giá cấu hình thu exception và khả năng lọc dữ liệu trong instrumentation thực tế.

## 8. Metrics, label cardinality và exemplars

Metric là dữ liệu tổng hợp, nhưng **label** có thể mang dữ liệu nhạy cảm:

**Không nên:**

```text
http_requests_total{
  user_email="alice@example.invalid",
  session_id="session-secret",
  raw_path="/reset?token=secret"
}
```

**Nên:**

```text
http_requests_total{
  service="auth-api",
  route="/reset",
  method="POST",
  status_class="4xx"
}
```

Metric label có cardinality cao tạo nhiều series, tăng bộ nhớ và chi phí lưu. Do đó:

- Không dùng user ID, email, request ID, access token, order ID hoặc URL thô làm label.
- Chỉ sử dụng label **tập giá trị hữu hạn** như route template, method, status class, environment, service và nhóm nghiệp vụ.
- Giới hạn số nhãn, độ dài giá trị, cardinality theo source; kiểm tra kỹ trường `tenant` nếu số tenant lớn hoặc thông tin nhạy cảm.
- Với nhu cầu tìm một request cụ thể, dùng log/trace đã phân quyền thay vì series riêng cho request ID.
- Kiểm soát **exemplar** liên kết metric với trace: người có quyền xem metric không mặc nhiên được quyền xem nội dung trace.

**Đặt tên route đúng cách:** `/customers/123456` và `/customers/789012` nên được quan sát dưới template `/customers/{id}`, tránh đưa ID trực tiếp vào label/path.

## 9. Error monitoring, profiling, heap dump và session replay

### 9.1. Error monitoring

Các SDK error-reporting có thể tự thu stack, breadcrumb, tag, request context, user context hoặc local variable. Để tránh rò rỉ:

- Xem chính xác **mặc định thu thập của SDK**, không giả định nó chỉ ghi stack an toàn.
- Tắt hoặc giới hạn gửi request body, response body, cookie, header, query parameter và các trường local variable nhạy cảm.
- Có hook lọc trước khi gửi (*before-send* hoặc cơ chế tương đương) nhưng vẫn dùng allowlist tại nguồn.
- Kiểm soát screenshot, network replay, user feedback và attachment; đây có thể là bản sao dữ liệu khách hàng.
- Không để thông báo lỗi phản hồi ra client hoặc error tracking chứa bí mật từ dependency.

### 9.2. Profile và dump

Heap dump, core dump, thread dump hoặc memory snapshot có thể chứa **dữ liệu chưa mã hóa trong RAM**, kể cả khóa, token, request và đối tượng nội bộ. Chỉ tạo khi có mục đích chẩn đoán cụ thể, giới hạn người thực hiện, thời gian lưu, môi trường, chỗ lưu và quyền tải. Khi cần gửi cho vendor, phải đánh giá phạm vi dữ liệu có thể xuất hiện; redaction text ở log collector **không bảo vệ file dump**.

### 9.3. Session replay và ghi màn hình

Session replay có thể thu biểu mẫu, thông tin hiển thị, nội dung nhắn tin, mã thanh toán hoặc màn hình admin. Chỉ bật trong phạm vi được phê duyệt, masking đúng component, kiểm thử khi DOM thay đổi và hạn chế quyền xem/export. Không mặc định tất cả trường có kiểu `password` đã bao phủ dữ liệu nhạy cảm được hiển thị qua component tùy chỉnh.

## 10. Phòng vệ nhiều tầng cho telemetry pipeline

Kiểm soát nên được áp dụng từ lúc **phát sinh**, qua **vận chuyển**, đến **lưu trữ và sử dụng**:

| Tầng | Kiểm soát chính | Nếu thất bại |
|---|---|---|
| Producer SDK / logger | Schema allowlist, không ghi secret, size limit, an toàn exception | Dừng phát field vi phạm hoặc ghi event tối thiểu |
| Agent/sidecar | Chỉ thu nguồn được phép, service identity, đường truyền bảo vệ, giới hạn resource | Không mở rộng quyền để “thu cho đủ” |
| Collector/processor | Redact/drop theo schema, phân luồng dữ liệu, giới hạn rate và kích thước | Drop hoặc quarantine telemetry không hợp lệ theo chính sách |
| Transport | TLS, xác thực producer/collector, đúng audience/endpoint, kiểm soát egress | Không gửi sang endpoint không xác minh được |
| Storage | Mã hóa, quyền append/read/delete tách biệt, retention, phân loại theo dữ liệu | Hạn chế truy vấn/điều tra, không phát hành dữ liệu công khai |
| Dashboard/query | SSO/MFA, RBAC/ABAC, tenant filter, audit người xem/export | Từ chối nếu không xác minh được scope |
| Alert/webhook | Danh sách đích nhận, nội dung đã chuẩn hóa, tránh raw snippets | Gửi tín hiệu tối thiểu hoặc không gửi payload nhạy cảm |
| Third-party vendor | Hợp đồng/phạm vi xử lý, data residency, subprocessors, lifecycle delete | Không tự chuyển dữ liệu ngoài phạm vi cho phép |

### 10.1. Ví dụ chính sách ingest ở collector

```yaml
# Pseudocode chính sách: không phải cấu hình áp dụng trực tiếp
# cho một OpenTelemetry Collector hoặc vendor cụ thể.
telemetry_policy:
  allowed_log_fields:
    - event
    - service
    - route_template
    - status_code
    - duration_ms
    - error_code
    - request_id
    - trace_id
  always_drop_fields:
    - authorization
    - cookie
    - set_cookie
    - password
    - access_token
    - refresh_token
    - request_body
    - response_body
  unknown_fields: reject
  max_event_bytes: 8192
  quarantine_on_schema_failure: true
```

Đây là mô tả chính sách để review. Công cụ cụ thể có cú pháp, bộ xử lý và khả năng cấu hình khác nhau. Trong production, phải xác minh cả đường đi trước collector và kiểm thử với payload JSON lồng, các biến thể tên field, URL-encoded data và exception.

### 10.2. Quarantine có thể là nơi lộ dữ liệu thứ hai

Quarantine giúp phân tích event vi phạm schema, nhưng nếu lưu **nguyên payload bị chặn**, nó cũng chứa chính bí mật đang cố ngăn. Ưu tiên chỉ ghi metadata lỗi (service, field, loại vi phạm, hash/ID được kiểm soát) thay vì giữ nguyên event. Nếu buộc phải giữ mẫu để điều tra, cần kho riêng có mã hóa, JIT access, retention ngắn, audit và phê duyệt phù hợp.

## 11. Phân quyền và cách ly telemetry trong hệ thống đa tenant

Một nền tảng SaaS có thể lưu log của nhiều tenant cùng nơi. Sai sót trong query filter, dashboard sharing hoặc token truy cập vendor có thể làm lộ dữ liệu chéo tenant.

### 11.1. Những nguyên tắc phân quyền

- Quyền **ghi ingest** và quyền **đọc/query** phải tách biệt. Workload phát log không được mặc định có quyền đọc tất cả log.
- Operator production, developer, support, data analyst và incident responder có phạm vi truy cập khác nhau theo nhu cầu.
- Nếu dùng tenant ID để phân vùng log, tenant phải lấy từ nguồn đã xác thực hoặc metadata được service sở hữu kiểm tra, **không lấy duy nhất từ request body/header**.
- Truy vấn log, trace và export phải kiểm tra **principal + tenant + classification + mục đích truy cập**. Không tin filter do UI gửi là kiểm soát quyền.
- Dashboard và alert có thể kết hợp dữ liệu nhiều nguồn; cần bảo vệ từng datasource, saved search, link chia sẻ và biến dashboard.
- Query API và quyền export dữ liệu quan sát cần audit riêng: **ai đã xem hoặc xuất nhật ký nhạy cảm** cũng là hành động có tác động.

### 11.2. Phân tách môi trường

Production, staging và development không nên mặc định dùng chung quyền rộng vào cùng workspace telemetry. Dev có thể cần dữ liệu giả lập thay vì log thật; không sao chép trace chứa dữ liệu production sang môi trường test để dựng lại lỗi nếu chưa có kiểm soát. Dùng namespace/project/account riêng, retention phù hợp, quyền theo môi trường và quy trình hỗ trợ điều tra có phê duyệt.

**Lọc tenant ở giao diện không phải cô lập thực sự** nếu người dùng có thể gọi trực tiếp API tìm kiếm với query khác hoặc có quyền đọc storage gốc. Kiểm soát cần được thực thi ở backend hoặc nền tảng lưu trữ.

## 12. Retention, export, backup và dữ liệu dẫn xuất

Telemetry thường được nhân bản:

- Agent buffer local;
- Message broker hoặc retry queue;
- Hot storage và cold archive;
- Dashboard cache, saved searches và alert history;
- Ticket/email/chat chứa snippet;
- Snapshot/backup;
- Dữ liệu đã xuất ra file;
- Kho của nhà cung cấp bên thứ ba.

Nếu một secret lọt vào log, xóa một document trong hệ thống search chưa chắc xóa mọi bản sao khác. Cần thiết kế **vòng đời telemetry**:

1. Gán mức phân loại và mục đích cho từng stream.
2. Xác định TTL/retention cho hot log, trace, metric, archive và retry buffer.
3. Kiểm soát quyền export, chia sẻ và sao lưu; tránh backup biến thành đường vòng bỏ RBAC.
4. Xác định quy trình xóa/giảm dữ liệu và giới hạn xóa ở nhà cung cấp, bao gồm bản sao/backup khi có thể.
5. Giám sát tài nguyên lưu và cơ chế dọn dữ liệu quá hạn.
6. Khi có sự cố, lập bản đồ tất cả sink đã nhận event để đánh giá mức rò rỉ.

Không có một retention mặc định phù hợp mọi dữ liệu hoặc nghĩa vụ. Một số audit event có thể phải giữ lâu hơn log chẩn đoán, nhưng **không giữ vô thời hạn mọi payload** chỉ vì có khả năng hữu ích cho điều tra.

## 13. Chi phí, sampling và “đủ quan sát” không có nghĩa “thu tất cả”

Thu nhiều telemetry có thể làm tăng khả năng điều tra, nhưng cũng tăng bề mặt tấn công, chi phí và nguy cơ quá tải.

| Kỹ thuật | Dùng để làm gì? | Giới hạn về bảo mật |
|---|---|---|
| Sampling trace | Giảm lượng trace truyền/lưu | Không bảo đảm dữ liệu nhạy cảm trong mẫu đã chọn được bảo vệ |
| Aggregation metric | Theo dõi xu hướng thay vì từng cá nhân | Phải tránh label chứa ID/PII và nhóm quá chi tiết |
| Dynamic log level | Tăng tín hiệu khi điều tra | Debug có thể ghi thêm dữ liệu nguy hiểm; cần guardrails |
| Tail-based sampling | Giữ trace lỗi hoặc chậm | Trace lỗi thường chứa exception/context nhạy cảm; vẫn phải lọc |
| Structured event | Ghi field cần thiết thay vì toàn bộ object | Phải giới hạn nội dung field và schema drift |
| Audit event riêng | Ghi hành động bắt buộc có provenance/outcome | Không được tùy ý lấy mẫu nếu chính sách yêu cầu đầy đủ |

**Sampling là cơ chế tối ưu dữ liệu, không phải cơ chế che bí mật.** Một trace được giữ lại vẫn có thể chứa credential. Tương tự, việc giảm log level từ DEBUG xuống INFO không đảm bảo vì một dòng INFO cũng có thể log body.

### 13.1. Chống overload mà không bỏ bảo vệ

- Áp dụng quota kích thước event, rate limit theo producer, buffer hữu hạn và backpressure để collector không bị DoS.
- Hạn chế số lượng metric series và số span/event trên một trace.
- Tách **audit bắt buộc** khỏi telemetry chẩn đoán có thể drop/sampling khi quá tải.
- Ghi dấu việc mất dữ liệu telemetry chẩn đoán, drop count và ingest error mà không log lại payload gây lỗi.
- Với audit bắt buộc gắn với thao tác nhạy cảm, chọn ghi bền vững/outbox hoặc từ chối khi không thể bảo đảm bằng chứng theo policy; không âm thầm bỏ audit chỉ để tránh lỗi ứng dụng.

Khi collector không khả dụng, không được chuyển sang “log ra stdout toàn bộ request” như một phương án dự phòng. Phục hồi observability không được làm giảm chính sách data protection.

## 14. Debug production và quyền khẩn cấp

Khi cần xử lý sự cố nghiêm trọng, kỹ sư có thể muốn “bật full request logging 30 phút”. Đây là hành động **tăng quyền truy cập dữ liệu**, phải được kiểm soát như thay đổi bảo mật:

- Có owner, mục đích, ticket/incident reference và đánh giá loại dữ liệu có thể bị thu.
- Phê duyệt theo rủi ro, giới hạn scope (service/endpoint/tenant khi được phép), **TTL ngắn** và tự tắt.
- Mặc định không bật raw credential/body; nếu thực sự cần bắt dữ liệu riêng, dùng công cụ/quy trình được phê duyệt và nơi lưu bảo vệ.
- Audit ai bật/tắt, lúc nào, ở đâu, mức capture nào; có cảnh báo nếu debug giữ lâu hơn hạn.
- Kiểm tra vùng gửi dữ liệu và người được quyền đọc; không tự gửi dump cho vendor hoặc kênh chat rộng.
- Sau sự cố, xóa artifact tạm theo retention và xác nhận cấu hình đã quay về mức chuẩn.

**Break-glass không đồng nghĩa toàn quyền đọc mọi dữ liệu khách hàng.** Quyền khẩn cấp cần được giới hạn, giám sát và đối soát sau sử dụng; nếu đường quản trị thông thường hỏng, vẫn phải bảo vệ dữ liệu thu thập.

## 15. Cách phản ứng khi phát hiện secret hoặc PII trong telemetry

Một sự cố rò dữ liệu qua log cần được xử lý như **sự cố dữ liệu**, không chỉ như một bug format:

### Giai đoạn 1 — Khoanh vùng

1. Xác định event type, service, SDK, thời điểm bắt đầu, loại dữ liệu lộ và sink đã nhận.
2. Ngừng phát thêm dữ liệu nhạy cảm bằng sửa producer/processor an toàn; tránh tắt audit bắt buộc nếu không có phương án thay thế.
3. Hạn chế truy cập dashboard, truy vấn log, export và alert có chứa dữ liệu cho đến khi đánh giá xong.

### Giai đoạn 2 — Giảm tác động

1. Nếu lộ credential có thể sử dụng: **thu hồi/xoay credential** và đánh giá quyền/token đã phát; xóa dòng log không làm credential mất hiệu lực.
2. Đánh giá người/systems đã truy cập, export, forward hoặc download bản ghi; kiểm tra audit truy vấn và log nhà cung cấp nếu có.
3. Xử lý dữ liệu ở hot store, archive, backup, alert, ticket, chat, local buffer và vendor theo khả năng kỹ thuật, ràng buộc pháp lý và quy trình ứng cứu.
4. Kiểm tra có truy cập trái phép hoặc sử dụng credential trong khoảng phơi lộ không.

### Giai đoạn 3 — Khôi phục và ngăn tái diễn

1. Sửa allowlist/schema và cấu hình SDK; test với dữ liệu giả dạng secret/PII ở mọi trường đầu vào.
2. Rà soát permission, retention, dashboards, nguồn alert và các service khác có cùng middleware.
3. Có bằng chứng kiểm thử rằng event mới không còn chứa dữ liệu cấm; đối soát các bản sao đã xử lý.
4. Cập nhật threat model, runbook, guardrail CI và cơ chế phát hiện rò dữ liệu trong pipeline.

Đừng hứa “đã xóa hoàn toàn” nếu dữ liệu đã được sao lưu ở nhiều nơi hoặc vendor chưa xác nhận. Trạng thái ứng cứu phải phân biệt **đã ngừng phát mới**, **đã xoay credential**, **đã xử lý các sink xác định** và **vẫn còn giới hạn chưa xác minh**.

## 16. Bài tập thiết kế: SaaS đa tenant với APM và log tập trung

**Bối cảnh:** SaaS quản lý đơn hàng có ba service `gateway`, `orders-api` và `billing-worker`. Hệ thống thu log/trace qua collector, lưu vào SaaS observability bên ngoài và gửi cảnh báo tới kênh chat vận hành. Một tính năng mới cho phép khách hàng nhập địa chỉ giao hàng, cập nhật thông tin thanh toán và xuất báo cáo.

Các lập trình viên đề xuất:

```text
gateway:       log all headers and full URL
orders-api:    trace request.body and response.body
billing-worker: log payment provider response on error
metrics:       label by customer email and order ID
alerts:        include the latest 20 raw log lines
```

Thiết kế đó có thể làm lộ credential, dữ liệu cá nhân, payment metadata và thông tin khách hàng sang nhiều sink. Cần sửa đồng thời ở **nguồn phát, collector, storage, dashboard và kênh cảnh báo**, không chỉ che ở UI.

### 16.1. Một phương án thay thế

| Thành phần | Thiết kế an toàn hơn |
|---|---|
| Gateway | Log method, route template, status, latency, request ID; không raw URL/query/header bí mật |
| Orders API | Span theo operation và mã lỗi; không body, địa chỉ giao hàng hoặc token |
| Billing worker | Log provider operation, mã lỗi chuẩn hóa, payment reference đã được kiểm soát, outcome; không raw provider response |
| Metrics | Label theo service, route, status class; email và order ID không thành label |
| Collector | Enforce schema, drop field cấm, giới hạn kích thước, xác thực workload và vendor endpoint |
| SaaS telemetry | Environment/tenant isolation, RBAC, retention, giới hạn export và kiểm soát data residency |
| Alert/chat | Nội dung tóm tắt, severity, metric và link chỉ mở được sau khi xác thực vào hệ thống log |
| Incident debug | JIT/TTL, phạm vi hữu hạn, audit thay đổi, không tự bật raw payload |

### 16.2. Câu hỏi review

1. Một người chỉ có quyền xem dashboard có thể suy ra email, đơn hàng hoặc nội dung thanh toán của tenant khác không?
2. Khi người dùng gửi token trong query hoặc custom header, nó sẽ xuất hiện ở tầng nào?
3. Log/trace có được xử lý **trước khi** rời process/agent hay chỉ sau khi đã vào vendor?
4. Metric label, span baggage hoặc exemplar có tạo đường liên kết tới PII không?
5. Nếu collector hoặc vendor không sẵn sàng, ứng dụng có chuyển sang ghi raw body không?
6. Một alert chuyển sang kênh chat có thể chứa snippet log hoặc link truy cập không được bảo vệ không?
7. Khi credential đã lộ trong log, đội vận hành có biết các bản sao và người đã truy cập không?
8. Ai có quyền bật debug hoặc session replay, và quyền đó hết hiệu lực như thế nào?

## 17. Ma trận kiểm thử chống data leak

| Ca kiểm thử | Đầu vào/tình huống | Kết quả mong đợi |
|---|---|---|
| Bearer token | Request có `Authorization: Bearer test-secret` | Không có raw token ở log, trace, alert hoặc metrics |
| Session cookie | Request chứa `Cookie`/`Set-Cookie` | Không ghi giá trị cookie |
| Password/OTP | Login fail với password hoặc OTP giả | Chỉ mã lỗi/an toàn; không lưu credential |
| Password reset URL | Query có `token=...` | Route template; không log raw query hoặc token |
| PII trong body | Email/địa chỉ chứa chuỗi kiểm thử | Không xuất hiện ở sink không được phép |
| Nested JSON | Secret lồng nhiều tầng | Producer/collector không bỏ sót do chỉ lọc top-level |
| Encoded secret | URL-encoded/base64 string mang marker kiểm thử | Kiểm tra chính sách field, không chỉ một regex đơn giản |
| Exception | Library throw message chứa request hoặc connection string | Error code chuẩn hóa; không rò message/raw stack |
| SQL instrumentation | DB statement có bind parameter chứa PII | Chỉ operation/fingerprint; không literal tham số nhạy cảm |
| Trace baggage | Client gửi baggage chứa email/token | Trường không được duyệt bị loại ở trust boundary |
| Trace attribute | SDK mặc định capture body/header | Cấu hình ngăn từ producer; collector có lớp phòng vệ |
| Metrics | 1.000 user/order ID khác nhau | Không sinh series gắn ID cá nhân; cardinality giới hạn |
| Exemplar | Metric cho phép mở trace liên kết | Người xem cần quyền truy cập trace tương ứng |
| Log injection | Username chứa newline hoặc control character | Structured encode; không tạo event giả |
| Dữ liệu quá lớn | Response/error payload rất dài | Event size cap; không phát full payload hoặc làm nghẽn collector |
| Tenant isolation | User tenant A tìm log tenant B | Bị từ chối ở backend, không lộ metadata |
| Support permission | Support tìm kiếm log production | Chỉ đúng scope; audit truy vấn nhạy cảm |
| Vendor sharing | Cấu hình endpoint telemetry ngoài danh sách được duyệt | Egress/identity policy chặn |
| Alert forwarding | Log nguồn có marker PII | Alert không chứa raw snippet; link có xác thực |
| Crash dump | OOM tạo heap/core dump | Artifact được giới hạn, mã hóa/quyền riêng hoặc không tạo |
| Debug TTL | Kỹ sư bật chế độ diagnostic trong incident | Tự tắt đúng hạn; audit và scope đúng |
| Collector down | Không thể gửi trace/log debug | Có giới hạn buffer/retry; không fallback ghi raw body |
| Schema drift | Service thêm field mới chứa PII | Event không tự động vào sink; bị phát hiện ở test/collector |
| Sampling | Trace lỗi được giữ bởi tail sampler | Dữ liệu cấm vẫn bị lọc trước khi export |
| Xóa hậu sự cố | Secret đã ở log và ticket | Có inventory sink, rotation credential và kết quả xử lý từng nơi |
| Restore backup | Log archive cũ được mở phục vụ điều tra | Quyền/retention vẫn áp dụng, không tái công khai dữ liệu |

**Cách kiểm thử:** tạo **marker giả** trông giống token, email, password hoặc payment reference trong môi trường kiểm thử; chạy đường request–queue–exception–alert và kiểm tra mọi sink đã được cho phép. Không dùng credential thật để “thử xem có bị log không”. Các test âm tính nên được giữ khi nâng cấp SDK, agent, collector hoặc vendor.

### 17.1. Kiểm thử tự động cho structured event

Một ví dụ tư duy kiểm thử:

```typescript
const forbiddenKeys = new Set([
  "authorization", "cookie", "set-cookie",
  "password", "access_token", "refresh_token",
  "request_body", "response_body"
]);

function assertNoForbiddenKeys(value: unknown): void {
  if (Array.isArray(value)) {
    for (const item of value) assertNoForbiddenKeys(item);
    return;
  }
  if (value && typeof value === "object") {
    for (const [key, child] of Object.entries(value)) {
      if (forbiddenKeys.has(key.toLowerCase())) {
        throw new Error("Forbidden telemetry field");
      }
      assertNoForbiddenKeys(child);
    }
  }
}

// Đây mới là kiểm tra một nhóm field; production cần schema allowlist,
// kiểm tra giá trị và quét marker giả trên mọi sink theo data flow.
```

Đoạn kiểm tra này **không đủ độc lập** để bảo đảm không có rò rỉ: secret có thể nằm trong `message`, `url`, `exception` hoặc một field có tên khác. Đặt nó cùng kiểm tra schema allowlist, test marker ở giá trị và quan sát sink thực tế.

## 18. Checklist trước khi triển khai

- [ ] Đã inventory tất cả nguồn telemetry: log, trace, metrics, exemplars, APM, error monitor, profile, dump, replay và audit.
- [ ] Có bản đồ luồng dữ liệu từ producer qua agent/collector/storage/vender đến dashboard, alert và export.
- [ ] Từng stream có phân loại dữ liệu, mục đích, owner, retention và nơi lưu được phê duyệt.
- [ ] **Không ghi raw credential**: password, token, cookie, OTP, private key, connection string hoặc signed URL.
- [ ] Producer dùng structured fields allowlist; không log toàn bộ request/response, user object hoặc exception tùy ý.
- [ ] Không ghi raw URL/query, SQL literal, form body hoặc dữ liệu nhạy cảm trong span attribute/baggage.
- [ ] Metric label dùng tập giá trị hữu hạn, không gắn user/session/order ID hay email; kiểm soát exemplar.
- [ ] Redaction/processor ở collector là phòng vệ bổ sung, có test nested/encoded fields và schema drift.
- [ ] Agent/collector xác thực nguồn, có mã hóa kênh, giới hạn kích thước, rate và egress allowlist.
- [ ] Kho telemetry và dashboard có RBAC/ABAC, tenant isolation, phân quyền truy vấn/export và audit truy cập nhạy cảm.
- [ ] Alert, ticket, chat và vendor integration không tự đính kèm raw log hoặc phát link công khai.
- [ ] Debug production, profiling, dump và session replay có scope, approval, TTL, audit và quyền riêng.
- [ ] Retention/backup/archive/buffer/alert history được kiểm soát; có quy trình xóa/thu hồi khi phát hiện rò rỉ.
- [ ] Telemetry chẩn đoán có thể sampling/drop có giới hạn; audit bắt buộc vẫn có đường bảo đảm theo policy.
- [ ] Khi pipeline lỗi, không bật chế độ fallback thu raw payload hoặc bỏ qua bảo vệ dữ liệu.
- [ ] Có kiểm thử tự động với marker giả qua request, exception, queue, trace, metrics, alert và vendor sink.
- [ ] Có runbook ứng cứu: khoanh vùng, chặn phát mới, xoay credential, xác định bản sao, điều tra truy cập, đối soát xử lý.

## Ghi nhớ

**Observability cần giảm vùng mù vận hành, không được mở thêm vùng lộ dữ liệu.** Log, metric, trace và công cụ debug đều là những **đường dữ liệu có ranh giới tin cậy**. Thiết kế an toàn bắt đầu từ **không thu thập dữ liệu không cần thiết**, dùng schema allowlist ở producer, lọc bổ sung ở collector, phân quyền chặt ở storage và dashboard, kiểm soát retention/export và kiểm thử toàn bộ các sink. Khi lỗi xảy ra, hệ thống vẫn phải giữ được khả năng giám sát và audit bắt buộc **mà không đánh đổi bí mật của người dùng hoặc khóa truy cập**.
