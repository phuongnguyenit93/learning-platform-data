# Phân loại thông tin được phép ghi nhận và truyền đi

Telemetry giúp chẩn đoán hệ thống, nhưng mỗi span, metric data point và log record cũng là một bản sao dữ liệu được tạo ra trong lúc ứng dụng hoạt động. URL có thể chứa email hoặc mã phiên; HTTP header có thể chứa access token; câu SQL có thể chứa giá trị khách hàng; exception message có thể đưa nội dung request vào log; metric label có thể làm lộ định danh cá nhân và tạo cardinality rất cao. Khi telemetry được gửi từ Java/Spring Boot đến Collector rồi đến nhiều backend, dữ liệu có thể đi qua thêm nhiều vùng mạng, queue, file lưu trữ và nhóm người có quyền truy cập.

Vì vậy, trước khi instrument một operation, cần quyết định **thông tin nào được phép ghi nhận, thông tin nào chỉ được ghi sau khi biến đổi và thông tin nào tuyệt đối không được đưa vào telemetry**. Quyết định này cần áp dụng nhất quán cho traces, metrics, logs, Resource attributes, baggage và mọi đường export. Không nên chờ đến Collector mới xử lý mọi dữ liệu nhạy cảm: ngăn dữ liệu được tạo ra ngay tại nguồn là biện pháp hiệu quả nhất.

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, chương Bảo mật dữ liệu. Nội dung hướng dẫn xây dựng phân loại dữ liệu, allowlist/denylist cho telemetry, nhận diện thông tin cá nhân và bí mật, giảm thiểu dữ liệu ở Java/Spring Boot, che/xóa tại Collector, bảo vệ đường truyền và backend, cùng cách kiểm thử rò rỉ bằng dữ liệu tổng hợp.

## 1. Vì sao telemetry cần chính sách dữ liệu?

Telemetry thường được gửi tự động và xuất hiện ở nhiều nơi hơn dữ liệu nghiệp vụ ban đầu. Một request có thể tạo server span, client span, database span, log records và metric measurements. Các bản ghi có thể được gom batch, retry, lưu trong queue, chuyển qua Collector gateway và sao chép sang nhiều backend.

~~~mermaid
flowchart LR
    A["Java / Spring Boot"] --> B["SDK / Java agent"]
    B --> C["OTLP network"]
    C --> D["Collector receiver"]
    D --> E["Processors / queues"]
    E --> F["Trace backend"]
    E --> G["Metrics backend"]
    E --> H["Log backend"]
    I["Data policy"] -.-> A
    I -.-> B
    I -.-> D
    I -.-> F
~~~

Một trường nhạy cảm được ghi vào span có thể tiếp tục xuất hiện trong:
- Log được tạo trong cùng Context.
- Span event hoặc exception stack trace.
- Collector debug output.
- Persistent sending queue.
- Backend index, search result hoặc alert notification.
- Bản export hoặc archive được giữ lâu hơn dữ liệu gốc.

Chỉ xóa dữ liệu ở dashboard không có nghĩa dữ liệu đã bị xóa khỏi queue, storage hoặc bản sao khác. Chính sách cần xác định điểm thu thập, biến đổi, truyền, lưu trữ, truy cập và thời gian lưu.

### 1.1 Mục tiêu của phân loại

Một chính sách tốt cần cân bằng ba yêu cầu:

1. **Bảo mật và quyền riêng tư:** không thu thập dữ liệu không cần thiết, bí mật hoặc dữ liệu bị hạn chế.
2. **Khả năng chẩn đoán:** giữ các trường đủ để xác định service, operation, lỗi, latency và quan hệ trace.
3. **Khả năng vận hành:** dữ liệu có cấu trúc, cardinality phù hợp, dễ tìm kiếm và không làm backend quá tải.

Không nên coi việc ghi càng nhiều càng tốt là cách cải thiện observability. Telemetry tốt là telemetry có ích cho câu hỏi vận hành và có phạm vi dữ liệu được kiểm soát.

## 2. Phân loại dữ liệu trước khi instrument

Có thể dùng bốn mức phân loại nội bộ làm điểm khởi đầu. Tổ chức cần điều chỉnh tên và tiêu chí theo chính sách bảo mật của mình.

| Mức | Ví dụ | Quy tắc telemetry |
|---|---|---|
| Public | Tên service công khai, phiên bản phát hành đã công bố, route template không chứa định danh | Có thể ghi nếu cần cho vận hành |
| Internal | Tên component nội bộ, operation name, environment, trạng thái kỹ thuật | Chỉ gửi đến hệ thống telemetry được phê duyệt |
| Confidential | Email, số điện thoại, user/tenant ID, mã đơn hàng, thông tin khách hàng, dữ liệu nghiệp vụ riêng | Mặc định không ghi; chỉ dùng dạng giảm thiểu/pseudonymized khi có mục đích và phê duyệt |
| Restricted / Secret | Password, access token, refresh token, private key, session cookie, API key, dữ liệu thẻ thanh toán, thông tin xác thực | Không ghi hoặc truyền trong telemetry |

Bảng này là mô hình minh họa. Một trường có thể thuộc mức khác tùy bối cảnh, ngành, hợp đồng và chính sách tổ chức. Ví dụ tên service nội bộ có thể được xem là Internal; địa chỉ IP có thể là dữ liệu cần bảo vệ theo môi trường và quy định áp dụng.

### 2.1 Phân loại theo ngữ cảnh, không chỉ theo tên field

Tên field không luôn cho biết mức nhạy cảm. `customer_reference` có thể là mã nội bộ vô hại trong một hệ thống test, nhưng có thể định danh khách hàng trong production. `url.path` có thể chỉ là route template, nhưng cũng có thể chứa email hoặc số tài khoản nếu ứng dụng nhúng giá trị vào path.

Cần đặt câu hỏi:
- Giá trị có định danh một cá nhân hoặc tổ chức không?
- Có thể dùng giá trị để truy cập tài khoản hoặc thực hiện hành động không?
- Có thể suy ra dữ liệu nghiệp vụ, tài chính, sức khỏe hoặc vị trí không?
- Giá trị có được liên kết với một người khi kết hợp cùng trường khác không?
- Người nhận telemetry có thực sự cần giá trị đầy đủ để chẩn đoán không?

Phân loại dựa trên khả năng nhận diện và tác động khi lộ dữ liệu, không chỉ dựa vào tên thuộc tính.

### 2.2 Phân biệt định danh kỹ thuật và định danh nghiệp vụ

Một số định danh cần thiết cho observability:
- Trace ID và Span ID liên kết operation trong một trace.
- `service.name` nhận diện service.
- `service.instance.id` nhận diện một instance.
- `http.route` mô tả route template.
- Operation name mô tả thao tác kỹ thuật.

Định danh nghiệp vụ như user ID, email, order ID, account number hoặc session ID có thể tạo liên kết đến một cá nhân hoặc giao dịch. Chỉ ghi chúng khi có mục đích rõ, có cơ sở chính sách và đã giảm thiểu phù hợp. Không dùng chúng làm metric labels.

## 3. Dữ liệu thường xuất hiện trong traces, metrics và logs

Cùng một dữ liệu có thể xuất hiện ở nhiều signal. Cần kiểm kê theo vị trí chứ không chỉ theo loại signal.

| Vị trí telemetry | Dữ liệu có thể lộ | Chính sách mặc định nên cân nhắc |
|---|---|---|
| HTTP URL | Query token, email, mã đơn hàng, search term | Ghi route template; bỏ hoặc che query nhạy cảm |
| HTTP headers | Authorization, Cookie, API key, session ID | Không capture các header bí mật |
| Span attributes | User ID, tenant ID, request/response fields | Allowlist các thuộc tính kỹ thuật |
| Span events | Exception, validation details, payload fragments | Chỉ giữ thông tin lỗi đã làm sạch |
| Database spans | SQL literals, bind values, table/tenant names | Ghi operation/summary đã chuẩn hóa |
| Log body | Request body, password, email, token, stack trace | Không ghi payload; sanitize message |
| Log attributes | MDC, correlation IDs, user context | Allowlist và phân loại từng key |
| Resource | Hostname, pod name, cloud/account metadata | Chỉ dùng identity vận hành cần thiết |
| Metric dimensions | User ID, order ID, session ID | Không dùng định danh có cardinality cao |
| Baggage | Giá trị context được truyền qua service boundary | Chỉ truyền key/value được allowlist |
| Exception | Message, SQL, URL, file path, input values | Loại bỏ dữ liệu đầu vào và secret |

### 3.1 URL và route

URL đầy đủ có thể chứa dữ liệu nhạy cảm trong cả path và query:

~~~text
https://shop.internal/orders/ORD-731?email=person@example.invalid&token=CANARY_SECRET
~~~

Thay vì ghi URL nguyên vẹn, thường nên ghi:
- HTTP method.
- Route template như `/orders/{orderId}`.
- Response status code.
- Server address hoặc peer service nếu cần.
- Query parameters đã được chọn lọc, nếu thực sự cần.

Không giả định route template luôn được framework tự tạo đúng. Nếu ứng dụng tự xây span, dùng route template thay cho path đã thay thế giá trị thực.

### 3.2 HTTP headers

Các header thường không được phép ghi nguyên vẹn:
- `Authorization`
- `Cookie` và `Set-Cookie`
- Header chứa API key hoặc session token.
- Header chứa email, số điện thoại hoặc thông tin nhận dạng.
- Header nội bộ chứa credential hoặc signed request.

Nếu cần chẩn đoán header, ghi một thuộc tính trạng thái như `auth.scheme=Bearer` hoặc `request.has_authorization=true`, không ghi credential. Chỉ capture các header đã được phê duyệt bằng allowlist rõ ràng.

### 3.3 Database statements

Span database giúp xác định hệ quản trị, operation và thời gian thực thi. Câu SQL có thể chứa literal values hoặc thông tin nghiệp vụ:

~~~sql
SELECT * FROM customer
WHERE email = 'person@example.invalid'
  AND account_number = '0000123456'
~~~

Không ghi statement đầy đủ nếu có thể chứa dữ liệu thực. Ưu tiên database system, operation name, query summary hoặc statement đã loại literal values theo khả năng instrumentation. Không đưa bind parameters vào span attributes hoặc log.

### 3.4 Logs và exception

Log body và exception message thường là nơi rò rỉ dữ liệu khó phát hiện vì chúng có thể chứa nội dung tự do. Các ví dụ nguy hiểm gồm:
- "Login failed for person@example.invalid".
- "Invalid password: ...".
- "Request payload: {...}".
- SQL exception kèm query literal.
- Stack trace có URL hoặc file path chứa dữ liệu.
- Validation error phản chiếu nguyên giá trị người dùng nhập.

Thay bằng thông tin có ích nhưng ít nhạy cảm: error category, operation, status code, exception type và thông báo đã chuẩn hóa.

## 4. Xây dựng allowlist và denylist

Allowlist xác định trường nào được phép ghi; denylist xác định trường hoặc pattern phải loại bỏ. Với dữ liệu nhạy cảm, nên kết hợp hai cách:
- Allowlist cho các nguồn có cấu trúc và có thể kiểm soát tốt.
- Denylist để chặn những key nhạy cảm đã biết như token, password, cookie.
- Source-side prevention để không tạo dữ liệu bí mật ngay từ đầu.

Ví dụ allowlist cho span HTTP:

| Thuộc tính | Cho phép? | Điều kiện |
|---|---|---|
| `http.request.method` | Có | Giá trị enum chuẩn |
| `http.route` | Có | Route template, không chứa ID thực |
| `http.response.status_code` | Có | Số status |
| `server.address` | Có điều kiện | Host nội bộ được phép |
| `url.full` | Hạn chế | Chỉ khi query/path đã sanitize |
| `user.email` | Không mặc định | Chỉ khi có phê duyệt và mục đích cụ thể |
| `http.request.header.authorization` | Không | Secret |
| `http.request.header.cookie` | Không | Session credential |
| `db.statement` | Hạn chế | Phải loại literal/bind values |

### 4.1 Không dựa vào denylist đơn lẻ

Denylist có thể bỏ sót tên key mới hoặc dữ liệu được nhúng trong một chuỗi tự do. Ví dụ regex chặn key `password` không phát hiện secret nằm trong `message`, `error.description` hoặc `url.full`.

Vì vậy:
- Kiểm soát đầu vào tại instrumentation.
- Chỉ capture header được cho phép.
- Dùng route template.
- Không ghi request/response body.
- Chuẩn hóa exception message.
- Kiểm tra output bằng canary.
- Dùng Collector làm lớp phòng vệ bổ sung.

### 4.2 Quy tắc cho mỗi trường

Với mỗi attribute dự kiến ghi, lập metadata:
- Tên key và signal/context.
- Mục đích vận hành.
- Phân loại dữ liệu.
- Nguồn tạo giá trị.
- Có cần giữ nguyên không.
- Có cần mask/hash/drop không.
- Cardinality dự kiến.
- Backend/tenant được phép nhận.
- Retention và owner chịu trách nhiệm.

Danh mục này giúp review thay đổi instrumentation và tránh một thư viện mới tự thêm trường nhạy cảm.

## 5. Data minimization ngay trong Java/Spring Boot

Nguyên tắc quan trọng nhất là chỉ tạo telemetry chứa thông tin cần thiết. Collector không thể bảo đảm xóa dữ liệu khỏi mọi nơi nếu dữ liệu đã được ghi vào log ứng dụng, debug output hoặc một pipeline khác.

Ví dụ manual instrumentation an toàn hơn:

~~~java
Span span = tracer.spanBuilder("orders.lookup").startSpan();

try (Scope scope = span.makeCurrent()) {
    span.setAttribute("http.request.method", "GET");
    span.setAttribute("http.route", "/orders/{orderId}");
    span.setAttribute("http.response.status_code", 200);
    span.setAttribute("order.lookup.result", "found");

    orderService.lookup(orderId);
} catch (RuntimeException error) {
    span.setAttribute("error.type", error.getClass().getSimpleName());
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
~~~

Ví dụ chỉ ghi operation, route template, status và loại lỗi. Nó không ghi `orderId`, request body, email hoặc exception message. Trong code thật, cần ghi nhận exception theo policy đã làm sạch và quản lý span lifecycle phù hợp.

### 5.1 Không ghi request body để "debug tạm thời"

Ghi toàn bộ request/response body thường tạo rủi ro cao:
- Payload có thể chứa password hoặc payment data.
- Schema thay đổi khiến trường nhạy cảm mới xuất hiện.
- Log có thể được gửi đến nhiều backend.
- Debug mode có thể bị bật lâu hơn dự kiến.
- Payload lớn làm tăng chi phí và cardinality/volume.

Nếu cần hiểu loại request, ghi metadata không nhạy cảm như content type, payload size, operation name và validation result. Nếu cần mẫu payload, dùng synthetic fixture ở test.

### 5.2 Chuẩn hóa lỗi thay vì phản chiếu input

Thay vì:

~~~java
logger.error("Payment failed for card {}", cardNumber, exception);
~~~

Dùng thông điệp đã loại dữ liệu nhạy cảm:

~~~java
logger.error(
    "Payment authorization failed; error.type={}",
    exception.getClass().getSimpleName()
);
~~~

Không đưa PAN, CVV, access token, password hoặc nội dung request vào log. Exception object có thể chứa message nhạy cảm; việc truyền exception trực tiếp vào logger cũng có thể ghi stack trace hoặc message. Chỉ ghi exception đã được đánh giá phù hợp với policy.

## 6. Cấu hình Java agent và capture policy

Java agent có thể tự động instrument HTTP server/client, database, messaging và framework. Tự động hóa giúp tăng coverage nhưng cũng có nghĩa agent có thể capture attributes mà nhóm ứng dụng không tự viết.

Khi bật auto-instrumentation:
- Kiểm tra các thuộc tính được capture theo instrumentation cụ thể.
- Xác định header capture allowlist.
- Không bật capture tất cả request headers.
- Kiểm tra URL/query và database statement.
- Kiểm tra exception events.
- Tắt hoặc giới hạn instrumentation không cần thiết.
- Test theo version Java agent đang dùng.

Một số instrumentation có cấu hình riêng để capture request/response headers. Tên biến và hành vi thay đổi theo instrumentation và agent version; hãy dùng đúng documentation của phiên bản đang triển khai. Chỉ cấu hình allowlist header đã được phê duyệt, ví dụ một header kỹ thuật không chứa credential. Không dùng wildcard để capture mọi header.

### 6.1 Resource attributes

Resource thường nên chứa:
- `service.name`
- `service.namespace`
- `service.version`
- `deployment.environment.name`
- `service.instance.id`

Tránh đưa các giá trị như user ID, account ID, email, request ID hoặc token vào Resource. Resource được gắn với nhiều record và có thể được sao chép rộng trong backend. Hostname, pod name, cloud account và region cũng cần được phân loại theo mức độ nhạy cảm của hạ tầng.

Ví dụ cấu hình service identity:

~~~bash
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,service.version=2.3.0,deployment.environment.name=production
~~~

Không đưa secret vào `OTEL_RESOURCE_ATTRIBUTES`; các giá trị Resource có thể được export trong mọi signal.

## 7. Baggage và trace context: chỉ truyền thông tin cần thiết

W3C Baggage cho phép truyền key/value qua các service boundary cùng trace context. Baggage không phải kho lưu trữ bí mật và có thể được gửi qua HTTP headers đến service downstream.

Không đưa các giá trị sau vào baggage:
- Access/refresh token.
- Password hoặc session cookie.
- Email, phone hoặc user profile.
- Payment/account data.
- Request body hoặc thông tin nghiệp vụ không cần cho tracing.

Chỉ truyền key nhỏ, có mục đích và được allowlist, ví dụ một routing hint không nhạy cảm nếu hệ thống thực sự cần. Kiểm tra propagation và giới hạn kích thước baggage. Không tin tưởng baggage từ nguồn bên ngoài nếu chưa validate.

### 7.1 Trace Context headers không phải credential

W3C Trace Context thường dùng header `traceparent` để mang Trace ID, Parent Span ID và trace flags; `tracestate` có thể chứa state do vendor định nghĩa. Các trường này phục vụ correlation, không phải token xác thực và không được dùng để cấp quyền truy cập. Có thể cho phép propagation theo policy, nhưng cần kiểm soát trust boundary, kích thước header và hành vi khi nhận giá trị không hợp lệ. Không đưa dữ liệu cá nhân hoặc secret tùy biến vào `tracestate`.

Trace ID và Span ID là định danh kỹ thuật, không thay thế authorization. Biết Trace ID không được phép giúp truy cập trace hoặc dữ liệu nghiệp vụ. Backend vẫn cần authentication và access control.

## 8. Metrics: tránh dữ liệu cá nhân trong dimensions

Metric attributes trở thành dimensions/labels để phân nhóm time series. Nếu dùng user ID, email, order ID hoặc Trace ID làm label, hệ thống vừa có nguy cơ lộ dữ liệu vừa tạo cardinality rất lớn.

Không nên:

~~~java
requestCounter.add(
    1,
    Attributes.of(
        AttributeKey.stringKey("user.id"), userId,
        AttributeKey.stringKey("order.id"), orderId
    )
);
~~~

Nên dùng dimensions có tập giá trị kiểm soát:

~~~java
requestCounter.add(
    1,
    Attributes.of(
        AttributeKey.stringKey("http.route"), "/orders/{orderId}",
        AttributeKey.stringKey("http.request.method"), "GET",
        AttributeKey.stringKey("http.response.status_code"), "200"
    )
);
~~~

Các dimensions này vẫn cần review theo semantic conventions và metric design. Không dùng raw URL path chứa ID thay cho route template.

### 8.1 Nếu cần liên kết metric với trace

Dùng exemplars thay vì đưa Trace ID vào metric attributes. Exemplar có thể giữ trace context của một measurement đại diện, tùy SDK filter/reservoir và backend support. Cách này cho phép chuyển từ histogram/metric point đến trace mà không tạo một series cho mỗi Trace ID.

## 9. Pseudonymization, hashing và masking

Khi cần phân biệt các đối tượng mà không lưu định danh gốc, có thể xem xét pseudonymization. Tuy nhiên, pseudonymized data vẫn có thể liên kết lại với một người hoặc đối tượng nếu có key, mapping hoặc dữ liệu phụ trợ.

| Kỹ thuật | Kết quả | Hạn chế |
|---|---|---|
| Delete | Loại trường hoàn toàn | Mất khả năng phân tích theo trường đó |
| Mask | Thay một phần bằng placeholder | Phần còn lại vẫn có thể nhận diện |
| Truncate/generalize | Giảm độ chi tiết, ví dụ nhóm tuổi/region | Có thể vẫn nhạy cảm khi kết hợp |
| Hash | Tạo giá trị băm ổn định | Có thể dò ngược với miền giá trị nhỏ; vẫn linkable |
| HMAC/tokenization | Thay bằng mã giả có secret/mapping bảo vệ | Phải quản lý key/mapping và rotation |
| Aggregation | Chỉ giữ số liệu tổng hợp | Cần tránh nhóm quá nhỏ có thể suy ra cá nhân |

### 9.1 Hash không đồng nghĩa anonymization

Email hoặc số điện thoại có miền giá trị có thể dự đoán. Hash không salt hoặc hash ổn định có thể bị dò bằng dictionary. HMAC với key bí mật giúp kiểm soát tốt hơn nhưng vẫn tạo mã giả có thể liên kết các lần xuất hiện.

Chỉ dùng pseudonymization khi:
- Có mục đích rõ.
- Có kiểm soát key/mapping.
- Có retention và access policy.
- Đánh giá nguy cơ liên kết chéo.
- Không dùng kết quả làm metric dimension nếu cardinality cao.

Nếu không cần liên kết theo cá nhân, xóa hoặc tổng hợp thường an toàn hơn giữ hash.

## 10. Bảo vệ dữ liệu ở Collector

Collector là lớp kiểm soát bổ sung trước khi export. Có thể dùng attributes, transform, redaction hoặc filter processors tùy mục tiêu và component có trong distribution.

Ví dụ xóa các key nhạy cảm đã biết:

~~~yaml
processors:
  attributes/privacy:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: user.email
        action: delete
      - key: session.id
        action: delete

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/privacy, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [attributes/privacy, batch]
      exporters: [otlp/backend]
~~~

Ví dụ chỉ xóa các key đúng tên trong context processor hỗ trợ. Nó không tự quét mọi chuỗi tự do, log body, span event, Resource hoặc nested JSON. Cần kiểm tra phạm vi của component/version và tạo rule riêng cho từng context.

### 10.1 Mask URL query

Ví dụ transform processor minh họa che token trong URL string:

~~~yaml
processors:
  transform/privacy:
    error_mode: propagate
    trace_statements:
      - context: span
        statements:
          - replace_pattern(attributes["url.full"], "([?&]token=)[^&]+", "$1[REDACTED]") where attributes["url.full"] != nil
~~~

Regex trên chỉ xử lý một mẫu query có key `token`. Nó không bao phủ mọi cách encode, chữ hoa/thường, key alias hoặc secret nằm trong path. Test bằng nhiều fixture và không coi một regex là giải pháp tổng quát.

### 10.2 Redaction và allowlist

Nếu distribution có redaction processor, có thể dùng allowlist để chỉ giữ key đã phê duyệt. Cấu hình cụ thể tùy component/version. Allowlist giảm nguy cơ bỏ sót key mới nhưng cần test để không xóa nhầm các trường quan trọng như Resource identity, status, route hoặc trace correlation.

Processor phải được đặt trên mọi pipeline và nhánh export có dữ liệu nhạy cảm. Một nhánh debug/archive khác không được phép bypass chính sách.

### 10.3 Error mode và fail-closed

Nếu transform expression lỗi, một số chế độ có thể bỏ qua lỗi và tiếp tục chuyển record. Với dữ liệu nhạy cảm, tiếp tục export record chưa sanitize có thể vi phạm policy.

Cần xác định:
- Khi rule lỗi, record có được export không?
- Có drop record hoặc dừng pipeline không?
- Lỗi được ghi nhận bằng internal telemetry nào?
- Có ảnh hưởng đến queue và throughput không?
- Có test input sai kiểu/null/missing field không?

Fail-closed có thể làm mất telemetry khi rule lỗi, nhưng giúp tránh gửi dữ liệu chưa được bảo vệ. Chọn semantics theo policy và kiểm thử thực tế; không để mặc định error mode quyết định hành vi bảo mật ngoài ý muốn.

## 11. Bảo vệ transport và endpoint

Sau khi dữ liệu được làm sạch, cần bảo vệ đường truyền:

- Dùng TLS cho OTLP qua mạng không tin cậy.
- Dùng mTLS khi cần xác thực hai chiều.
- Dùng authentication headers hoặc extension phù hợp.
- Giới hạn network access đến Collector receiver.
- Không mở receiver công khai nếu không có kiểm soát.
- Quản lý token/certificate qua secret store.
- Xoay vòng credential và certificate.
- Không tắt certificate validation để xử lý lỗi tạm thời.

Gzip chỉ nén payload, không mã hóa dữ liệu. TLS bảo vệ kênh truyền nhưng không làm dữ liệu an toàn sau khi backend lưu trữ. Cần bảo vệ cả transport và storage.

## 12. Quyền truy cập, retention và lưu trữ

Telemetry thường chứa dữ liệu kỹ thuật nội bộ, vì vậy backend cần access control:
- Authentication cho người dùng và service account.
- RBAC theo team, project, environment hoặc tenant.
- Tách quyền đọc production traces/logs khỏi quyền quản trị.
- Audit truy cập và export.
- Giới hạn chia sẻ dashboard, alert và query link.
- Không đưa log nhạy cảm vào notification công khai.

Retention cần phù hợp mục đích:
- Giữ logs chi tiết trong thời gian cần thiết.
- Giữ traces theo sampling/retention policy.
- Giữ metrics tổng hợp lâu hơn nếu cần phân tích xu hướng.
- Xóa queue/archive khi hết thời hạn.
- Đảm bảo backup và replica tuân thủ retention tương ứng.

Nếu Collector dùng persistent queue, dữ liệu telemetry đang chờ export có thể nằm trên disk. Bảo vệ volume, quyền truy cập file, encryption at rest và dung lượng. Không coi queue là nơi lưu dữ liệu dài hạn.

## 13. Kiểm thử chính sách bằng synthetic canary

Kiểm thử bảo mật nên dùng dữ liệu tổng hợp có thể nhận diện rõ. Tạo canary khác nhau cho từng context:

| Vị trí | Canary |
|---|---|
| Span attribute | `CANARY_SPAN_SECRET_731` |
| URL query | `CANARY_QUERY_SECRET_731` |
| Header | `CANARY_HEADER_SECRET_731` |
| Log body | `CANARY_LOG_SECRET_731` |
| Exception message | `CANARY_EXCEPTION_SECRET_731` |
| Resource attribute | `CANARY_RESOURCE_SECRET_731` |
| Baggage | `CANARY_BAGGAGE_SECRET_731` |
| Metric attribute | `CANARY_METRIC_ID_731` |

Phát telemetry test qua ứng dụng, Java agent, Collector và backend test. Sau đó tìm từng canary trong:
- SDK/exporter debug output.
- Collector receiver/processor/exporter logs.
- Mọi pipeline và nhánh export.
- Backend traces, metrics và logs.
- Persistent queue/test volume nếu được phép kiểm tra.
- Alert, dashboard và notification test.

Kết quả mong đợi là canary bị cấm không xuất hiện ở bất kỳ đích nào. Đồng thời xác nhận các trường kỹ thuật cần giữ vẫn tồn tại.

### 13.1 Kiểm tra cả dạng biến đổi

Một secret có thể xuất hiện ở dạng:
- URL-encoded.
- Base64.
- Chữ hoa/thường khác nhau.
- Trong JSON string.
- Trong exception stack trace nhiều dòng.
- Trong nested attributes hoặc event.

Không tạo fixture chỉ có một key `password` rồi kết luận đã bảo vệ mọi trường. Test phải phản ánh cách dữ liệu thật có thể được serialize và chuyển giữa các signal.

### 13.2 Negative và positive assertions

**Negative assertions:**
- Không có token, password, cookie, email hoặc canary bị cấm.
- Không có request body thô.
- Không có định danh cá nhân trong metric dimensions.
- Không có secret trong Resource hoặc baggage.

**Positive assertions:**
- `service.name`, version và environment vẫn đúng.
- Trace ID/Span ID correlation vẫn còn.
- HTTP route template, status và operation name còn.
- Log severity và error category còn.
- Metric name, unit, value và aggregation không bị thay đổi ngoài dự kiến.

Một processor có thể làm test âm tính đạt bằng cách drop toàn bộ telemetry. Positive assertions giúp phát hiện lỗi đó.

## 14. Kiểm tra mọi đường đi, không chỉ pipeline chính

Collector có thể có nhiều receivers, pipelines, connectors và exporters. Một pipeline đã sanitize không bảo đảm mọi nhánh khác cũng được bảo vệ.

Vẽ graph từ nguồn đến từng backend:
- OTLP traces, metrics và logs.
- Prometheus scrape.
- Filelog hoặc receiver khác.
- Connector chuyển signal.
- Debug/archive exporter.
- Persistent queue và retry storage.

Với mỗi nhánh, xác minh:
1. Processor privacy được áp dụng trước khi export.
2. Không có raw exporter bypass.
3. Endpoint và tenant đúng.
4. TLS/authentication hoạt động.
5. Retention và access policy phù hợp.

Nếu cùng receiver được dùng bởi nhiều pipeline, mỗi pipeline có chuỗi processor riêng. Không giả định processor trong pipeline A tự chạy trên pipeline B.

## 15. Sampling không phải biện pháp bảo vệ dữ liệu

Sampling giảm số lượng telemetry được giữ, nhưng không bảo đảm dữ liệu nhạy cảm không bị ghi hoặc truyền:
- Trace được chọn vẫn có thể chứa secret.
- Tail sampling nhận dữ liệu trước khi quyết định giữ trace.
- Logs và metrics có thể không chịu cùng sampling policy.
- Debug output hoặc receiver logs có thể ghi raw data trước sampling.

Không dùng sampling để thay cho data minimization/redaction. Mọi record được chọn vẫn phải đáp ứng chính sách dữ liệu.

## 16. Xử lý khi phát hiện telemetry chứa dữ liệu không được phép

Khi canary hoặc dữ liệu thật bị phát hiện trong telemetry:

1. Xác định signal, service, environment và thời điểm.
2. Xác định trường và instrumentation tạo dữ liệu.
3. Tạm dừng hoặc giới hạn đường export có nguy cơ theo incident procedure.
4. Chặn dữ liệu ở nguồn và sửa capture policy.
5. Bổ sung processor bảo vệ tại Collector như lớp phòng vệ.
6. Kiểm tra mọi pipeline/backend nhận dữ liệu.
7. Xác định queue, archive, backup và retention liên quan.
8. Phối hợp owner backend để xử lý bản ghi theo quy trình xóa/incident của tổ chức.
9. Xoay vòng credential nếu token/secret đã lộ.
10. Tạo fixture regression để ngăn lỗi tái diễn.
11. Ghi nhận phạm vi, thời gian, dữ liệu và biện pháp xử lý.

Không giả định xóa một trace trong giao diện backend sẽ xóa mọi bản sao ở index, archive, queue, backup hoặc downstream sink. Xử lý theo quy trình incident và retention của nền tảng.

## 17. Checklist trước khi cho phép một trường vào telemetry

### Phân loại và mục đích
- [ ] Đã xác định nguồn và owner của trường.
- [ ] Đã phân loại Public/Internal/Confidential/Restricted theo policy.
- [ ] Có mục đích chẩn đoán cụ thể.
- [ ] Có thể thay bằng route template, category hoặc aggregation không?
- [ ] Đã xác định signal và context nơi trường xuất hiện.

### Thu thập tại nguồn
- [ ] Không capture Authorization/Cookie/API key/session secret.
- [ ] Không ghi password, payment data hoặc request body thô.
- [ ] URL/query và database statements đã được làm sạch.
- [ ] Exception/log message không phản chiếu input nhạy cảm.
- [ ] Resource chỉ chứa identity vận hành được phê duyệt.
- [ ] Baggage chỉ chứa key/value allowlist.
- [ ] Metric dimensions không chứa ID có cardinality cao.

### Xử lý và truyền
- [ ] Collector processor chạy trên mọi nhánh export.
- [ ] Error mode/fail-closed được xác định.
- [ ] TLS/authentication và network policy được cấu hình.
- [ ] Secret không nằm trong source/config/log.
- [ ] Queue/persistent storage được bảo vệ.
- [ ] Backend có RBAC, audit và retention phù hợp.

### Kiểm thử và vận hành
- [ ] Synthetic canary đã được phát qua end-to-end.
- [ ] Negative assertions xác nhận secret không còn.
- [ ] Positive assertions xác nhận telemetry hữu ích vẫn còn.
- [ ] Debug exporter chỉ dùng dữ liệu test.
- [ ] Có owner và quy trình xử lý incident.
- [ ] Thay đổi instrumentation/agent/Collector có regression test.

Phân loại thông tin trước khi ghi nhận và truyền đi giúp OpenTelemetry cung cấp dữ liệu đủ để chẩn đoán mà không biến traces, metrics và logs thành nơi lưu bản sao của dữ liệu nghiệp vụ hoặc bí mật. Hãy ưu tiên ngăn thu thập tại Java/Spring Boot, dùng allowlist và data minimization, bảo vệ mọi pipeline ở Collector, mã hóa đường truyền, kiểm soát backend access/retention và kiểm thử bằng synthetic canary. Sampling, compression hoặc một processor đơn lẻ không thay thế được chính sách dữ liệu xuyên suốt.