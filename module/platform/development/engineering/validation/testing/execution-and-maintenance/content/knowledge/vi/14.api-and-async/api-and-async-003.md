# Theo dõi request ID qua các dịch vụ để điều tra thất bại

Một request đi qua nhiều thành phần có thể tạo ra nhiều log và lỗi ở những thời điểm khác nhau. API gateway nhận request, service A gọi service B, B ghi database rồi phát message, một worker xử lý message và gọi tiếp service C. Khi kết quả cuối cùng sai, chỉ nhìn log của một service thường không đủ để biết request bắt đầu ở đâu, đã đi qua những thành phần nào và thất bại tại bước nào.

Request ID, correlation ID và trace context giúp nối các sự kiện đó thành một dòng xử lý có thể truy vết. Tuy nhiên, các định danh này có mục đích khác nhau. Cần thống nhất ý nghĩa, cách tạo, cách truyền qua HTTP và message broker, cách đưa vào log/trace và cách bảo vệ chúng. Mục tiêu là để một người điều tra có thể bắt đầu từ một ID trong defect report rồi tìm được các log, span và message liên quan mà không nhầm các request độc lập hoặc làm lộ dữ liệu nhạy cảm.

## 1. Vì sao cần định danh xuyên dịch vụ?

Trong hệ thống đơn khối, một request thường được xử lý trong một tiến trình nên log theo thời gian có thể đã đủ để theo dõi. Trong hệ thống phân tán, nhiều request chạy đồng thời trên nhiều instance, thread và queue. Đồng hồ giữa các máy có thể lệch; log có thể được gom từ nhiều nơi và sắp xếp lại. Một lỗi ở service cuối có thể bắt nguồn từ request ban đầu hoặc một message được phát ra từ trước đó.

Định danh xuyên dịch vụ giúp:

- Ghép log của cùng một request qua gateway và nhiều service.
- Tìm request gốc tạo ra một message hoặc background job.
- Phân biệt các lần retry và các request độc lập.
- Liên kết log với distributed trace và span cụ thể.
- Điều tra timeout, lỗi HTTP, lỗi xử lý message hoặc dữ liệu sai.
- Tìm toàn bộ artifact của một lần thực thi test thủ công hoặc tự động.
- Đối chiếu thời điểm và thứ tự các bước khi có bất đồng bộ.

ID không tự giải thích nguyên nhân. Nó là khóa tra cứu giúp tìm đúng bằng chứng. Muốn chẩn đoán được lỗi, các service phải ghi ID nhất quán và lưu log/trace có đủ ngữ cảnh.

## 2. Phân biệt request ID, correlation ID, trace ID và span ID

Các tên gọi này thường bị dùng thay thế cho nhau, nhưng phạm vi và mục đích không giống nhau.

| Định danh | Phạm vi | Mục đích | Ví dụ sử dụng |
| --- | --- | --- | --- |
| Request ID | Một lần nhận request tại một ranh giới HTTP/API | Nhận diện request để tra log và phản hồi cho client | `X-Request-ID` |
| Correlation ID | Một luồng nghiệp vụ hoặc chuỗi xử lý liên quan, có thể kéo dài qua nhiều request/message | Liên kết các thao tác thuộc cùng một nghiệp vụ | Một yêu cầu đặt hàng và các bước thanh toán, giao hàng |
| Trace ID | Một distributed trace | Liên kết các span thuộc cùng một lần truy vết | Trace qua gateway, order service và payment service |
| Span ID | Một operation trong trace | Nhận diện một bước cụ thể và quan hệ cha/con | HTTP client call hoặc database operation |
| Message/Event ID | Một message hoặc event cụ thể | Nhận diện message để deduplicate, retry và audit | `event_id` trong message envelope |
| Idempotency Key | Một ý định thao tác có thể được gửi lại | Ngăn side effect bị thực hiện lặp | Khóa cho yêu cầu tạo payment |

Ví dụ một lần người dùng tạo đơn có thể có một correlation ID cho toàn bộ hành trình nghiệp vụ. Request tạo đơn có request ID riêng và trace ID riêng. Khi Order service phát event, message có event ID; worker xử lý event tạo span mới nhưng giữ correlation ID của nghiệp vụ. Nếu worker gọi API khác, request mới có thể có request ID mới trong khi vẫn thuộc cùng correlation ID.

**Quy ước phải được ghi rõ trong hệ thống.** Nếu `X-Request-ID` được giữ nguyên qua nhiều service, nó đang đóng vai trò correlation ID cho chuỗi request đó. Nếu mỗi service sinh một request ID mới, cần có trường riêng để giữ correlation ID hoặc trace context nối các span.

## 3. Chọn định danh nào cho từng mục tiêu?

Không nên tạo nhiều ID có ý nghĩa trùng nhau mà không có quy ước. Một thiết kế thường dùng:

- Dùng `trace_id` và `span_id` từ distributed tracing để thể hiện quan hệ thời gian và cha/con giữa các operation.
- Dùng `request_id` để nhận diện request tại API boundary, trả lại trong response header và ghi vào log.
- Dùng `correlation_id` cho một workflow nghiệp vụ dài hoặc bất đồng bộ, nếu workflow đó vượt qua nhiều request/trace.
- Dùng `event_id` hoặc `message_id` để nhận diện từng message riêng biệt.
- Dùng `idempotency_key` để bảo vệ thao tác có side effect khỏi việc gửi lại.

Không dùng request ID làm idempotency key trừ khi contract quy định rõ điều đó. Một client có thể gửi lại cùng thao tác với request ID khác; ngược lại, cùng một request ID không nhất thiết có nghĩa là cùng một ý định nghiệp vụ. Cũng không dùng trace ID làm khóa nghiệp vụ hoặc khóa bảo mật.

## 4. Tạo và xác thực request ID ở ranh giới đầu vào

Request ID thường được tạo ở API gateway hoặc service đầu tiên nhận request. Có hai cách chính:

1. Gateway tạo ID mới cho mọi request và truyền ID đó vào downstream.
2. Gateway chấp nhận một ID từ caller đáng tin cậy sau khi kiểm tra định dạng, hoặc tạo ID mới nếu header thiếu/không hợp lệ.

Nếu chấp nhận ID do client cung cấp, cần coi header là dữ liệu đầu vào không đáng tin cậy. Một caller có thể gửi chuỗi quá dài, ký tự điều khiển, dữ liệu chứa newline hoặc cố tình dùng lại ID để gây nhầm lẫn trong log. Hãy giới hạn độ dài và tập ký tự, loại bỏ giá trị không hợp lệ và không cho ID ảnh hưởng tới quyết định xác thực/phân quyền.

Ví dụ quy ước nội bộ:

```text
Header: X-Request-ID
Allowed length: 1..64 characters
Allowed characters: A-Z a-z 0-9 . _ -
Missing or invalid: generate a new random ID
Response: return the effective request ID in X-Request-ID
```

Định dạng trên chỉ là một quy ước minh họa. Tổ chức có thể chọn UUID hoặc một định dạng khác, miễn là được thống nhất giữa gateway, service, client và công cụ log.

### Không tin tưởng ID từ internet một cách mặc định

Nếu hệ thống có gateway được quản lý, thường nên để gateway chuẩn hóa hoặc tạo request ID trước khi chuyển request vào mạng nội bộ. Service phía sau chỉ nhận header từ gateway tin cậy hoặc xác thực nguồn request theo kiến trúc. Không cho phép một caller bên ngoài giả mạo ID của request nội bộ đang điều tra.

Request ID không phải secret và không chứng minh danh tính người gọi. Không dùng nó làm access token, session token hoặc bằng chứng authorization.

## 5. Truyền request ID qua HTTP

Khi service A gọi service B, request ID hoặc correlation ID cần được truyền trong header theo contract chung. Service B ghi nhận ID nhận được và sử dụng nó trong log của request xử lý.

Ví dụ:

```http
POST /payments HTTP/1.1
Host: payment-service.internal
Content-Type: application/json
X-Request-ID: req-7f31a2
X-Correlation-ID: order-flow-91d4
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

`X-Request-ID` và `X-Correlation-ID` trong ví dụ là header do hệ thống quy định. `traceparent` thuộc chuẩn W3C Trace Context. Không tự đặt format `traceparent` tùy ý; dùng OpenTelemetry SDK hoặc thư viện tương thích để inject/extract context.

### Quy tắc ở service nhận request

Service B nên:

1. Đọc request ID/correlation ID theo contract.
2. Kiểm tra định dạng và độ dài nếu header được phép đến từ caller không tin cậy.
3. Gắn ID vào request context hoặc logging context.
4. Tạo span server mới trong trace hiện tại theo trace context hợp lệ.
5. Truyền các ID cần thiết vào outbound HTTP call và message được phát ra.
6. Ghi ID vào response/log để người điều tra tra cứu.

Nếu request ID bị thiếu hoặc không hợp lệ, service cần áp dụng policy thống nhất: tạo ID mới hoặc từ chối request theo contract. Không nên để một số service tự động nhận chuỗi bất kỳ còn service khác tự tạo ID mới mà không ghi nhận thay đổi đó.

## 6. Phân biệt X-Request-ID với W3C Trace Context

`X-Request-ID` là header ứng dụng tự định nghĩa; không có một quy tắc toàn cầu bắt buộc cho giá trị của nó. W3C Trace Context định nghĩa cách truyền thông tin trace qua các hệ thống tương thích.

Header `traceparent` có cấu trúc:

```text
version-trace-id-parent-id-trace-flags
```

Ví dụ:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Trong ví dụ này:

- `00` là version.
- `4bf92f3577b34da6a3ce929d0e0e4736` là trace ID dạng 32 ký tự hex.
- `00f067aa0ba902b7` là parent/span ID dạng 16 ký tự hex.
- `01` là trace flags, trong đó bit sampled được bật.

Mỗi service tạo span riêng trong cùng trace; trace ID giữ nguyên, span ID thay đổi. `tracestate` có thể mang thông tin vendor-specific theo chuẩn. `baggage` có thể mang các key/value cần truyền thêm, nhưng phải giới hạn và tránh đưa secret hoặc dữ liệu cá nhân vào đó.

Không tự tạo trace ID bằng cách sao chép `X-Request-ID`. Hãy để tracing SDK quản lý trace context, sampling, span ID và quan hệ parent/child. Request ID có thể được thêm làm span attribute hoặc log field để tra cứu chéo.

## 7. Tích hợp OpenTelemetry với log và trace

OpenTelemetry cung cấp API, SDK và instrumentation để tạo trace, span, metric và truyền context. Với HTTP server/client và một số message broker, instrumentation có thể tự động tạo span và inject/extract W3C Trace Context.

Một span thường chứa:

- Tên operation và service name.
- Trace ID và Span ID.
- Parent span hoặc link tới span khác.
- Start/end time và duration.
- Attributes như HTTP method, route, status code hoặc messaging operation.
- Events và exception theo cấu hình.
- Status của span nếu operation thất bại.

Log có cấu trúc nên chứa `trace_id` và `span_id` của context hiện tại, cùng `request_id` hoặc `correlation_id` nếu có. Nhiều logging integration hỗ trợ tự thêm trace context vào log record. Nếu tự triển khai, cần lấy context đang hoạt động tại thời điểm ghi log, không lưu ID vào biến static dùng chung.

### Ví dụ log có cấu trúc

```json
{
  "timestamp": "2026-12-11T03:14:22.450Z",
  "level": "ERROR",
  "service": "payment-service",
  "environment": "staging",
  "request_id": "req-7f31a2",
  "correlation_id": "order-flow-91d4",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "operation": "authorize_payment",
  "order_id": "order-test-842",
  "error_code": "PAYMENT_PROVIDER_TIMEOUT",
  "duration_ms": 3000
}
```

Đây là ví dụ dùng dữ liệu test. Trong log thật, chỉ ghi business identifier cần thiết và được phép; không ghi token, password, card data hoặc payload nhạy cảm.

### Dùng ID để tìm trace

Khi log có `trace_id`, người điều tra có thể mở trace trong hệ thống quan sát để xem các span theo quan hệ cha/con, duration và lỗi. Nếu chỉ có request ID, có thể tìm log theo request ID trước, sau đó lấy trace ID từ một log record để mở trace. Vì vậy, log và trace cần có khóa liên kết nhất quán.

## 8. Truyền context qua message broker và xử lý bất đồng bộ

HTTP request có thể kết thúc trước khi một message được xử lý. Nếu message không mang context cần thiết, worker sẽ không thể nối log của nó với thao tác đã phát message.

Khi publish message, producer nên:

- Inject trace context vào message headers/properties bằng propagator tương thích.
- Gắn correlation ID nếu workflow nghiệp vụ cần được nối qua thời gian dài.
- Gắn event/message ID riêng cho message.
- Ghi nhận destination/topic, partition hoặc routing key nếu phù hợp.
- Tránh nhúng secret hoặc dữ liệu nhạy cảm vào baggage/header.

Consumer nên:

1. Đọc message headers và extract trace context.
2. Tạo consumer/process span theo instrumentation hoặc SDK.
3. Ghi event ID, correlation ID, trace ID và message metadata cần thiết.
4. Xử lý message và truyền context sang downstream call hoặc message tiếp theo.
5. Ghi nhận retry, dead-letter hoặc ack/nack cùng định danh message.

Ví dụ message envelope:

```json
{
  "event_id": "evt-2081",
  "event_type": "OrderPaid",
  "correlation_id": "order-flow-91d4",
  "occurred_at": "2026-12-11T03:14:20.000Z",
  "data": {
    "order_id": "order-test-842",
    "payment_id": "pay-test-113"
  }
}
```

Trace context nên được truyền trong message headers theo chuẩn/SDK, không nhất thiết đặt trực tiếp trong business payload. Tách metadata vận chuyển khỏi dữ liệu nghiệp vụ giúp schema event ổn định và dễ kiểm soát.

### Message fan-out và fan-in

Một event có thể được xử lý bởi nhiều consumer. Mỗi consumer có thể tạo span riêng, nhưng tất cả cần giữ liên kết với context gốc. Khi nhiều message được gom vào một batch, một span duy nhất có thể có nhiều nguồn cha; OpenTelemetry span links thường phù hợp hơn việc giả định chỉ có một parent. Thiết kế trace phải phản ánh quan hệ thật của công việc.

## 9. Retry, redelivery và idempotency

Retry là nguồn gây nhầm lẫn phổ biến khi truy vết. Một thao tác logic có thể có nhiều lần thực thi kỹ thuật. Mỗi attempt nên có span riêng để đo duration và kết quả; correlation ID hoặc message ID giữ mối liên hệ giữa các attempt.

Quy ước tham khảo:

- Giữ nguyên `correlation_id` cho cùng workflow nghiệp vụ.
- Giữ nguyên `event_id` khi broker redeliver cùng một message, nếu đó là cùng event.
- Tạo span mới cho mỗi lần xử lý/retry.
- Ghi `attempt` hoặc retry count trong log/trace attribute.
- Dùng idempotency key cho thao tác có side effect cần chống lặp.
- Phân biệt retry của client, retry của service và redelivery của broker.

Không nên dùng cùng một request ID cho mọi retry nếu ID đó được định nghĩa là duy nhất cho mỗi lần nhận request. Có thể giữ correlation ID để nối các lần retry và tạo request ID/span mới cho từng attempt theo contract của hệ thống.

Nếu một worker xử lý message thất bại rồi đưa vào dead-letter queue, giữ event ID và correlation ID để truy vết. Dead-letter record cần có lý do, số lần thử và thông tin consumer/source queue theo policy.

## 10. Dùng logging context an toàn trong ứng dụng đa luồng

Nhiều ứng dụng Java dùng MDC (Mapped Diagnostic Context) để tự động đưa request ID và trace context vào log. Cần bảo đảm context được đặt trước khi xử lý và được xóa sau khi request hoàn tất.

Ví dụ filter đơn giản với Servlet:

```java
public final class RequestIdFilter extends OncePerRequestFilter {
    private static final String HEADER = "X-Request-ID";
    private static final String ATTRIBUTE = "effectiveRequestId";
    private static final Pattern SAFE_ID =
        Pattern.compile("[A-Za-z0-9._-]{1,64}");

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        String supplied = request.getHeader(HEADER);
        String requestId = supplied != null && SAFE_ID.matcher(supplied).matches()
            ? supplied
            : UUID.randomUUID().toString();

        request.setAttribute(ATTRIBUTE, requestId);
        response.setHeader(HEADER, requestId);
        MDC.put("request_id", requestId);

        try {
            chain.doFilter(request, response);
        } finally {
            MDC.remove("request_id");
        }
    }
}
```

Đây là ví dụ minh họa cho request ID trong ứng dụng Servlet. Production cần bổ sung policy về trusted proxy, header forwarding, logging integration và cách lấy ID trong outbound HTTP client. `MDC` dựa trên thread context; nó không tự động đi theo mọi async executor, callback hoặc reactive pipeline.

### Tránh context rò rỉ giữa các request

Thread pool tái sử dụng thread. Nếu không xóa MDC trong `finally`, request tiếp theo có thể ghi log với ID của request trước. Khi chuyển công việc sang executor, cần dùng context propagation phù hợp hoặc truyền context tường minh. Với reactive framework, dùng cơ chế context của framework và OpenTelemetry instrumentation thay vì giả định `ThreadLocal` luôn đúng.

## 11. Truyền ID qua outbound HTTP client

Service gọi downstream cần truyền trace context qua propagator và request/correlation ID theo contract nội bộ. Nếu dùng OpenTelemetry auto-instrumentation, HTTP client instrumentation thường đảm nhiệm trace propagation. Không nên tự thêm một `traceparent` khác khi SDK đã inject, vì có thể tạo trace đứt đoạn hoặc sai parent.

Với request ID ứng dụng, outbound interceptor có thể đọc ID từ request context và thêm header. Cần kiểm tra:

- Header được thêm đúng một lần.
- ID không bị lấy từ request khác trong thread pool.
- Header không được ghi đè bởi giá trị không tin cậy từ code gọi.
- Downstream service nhận và ghi cùng ID theo contract.
- Retry có quy tắc riêng về request ID và correlation ID.
- Nếu không có context, service tạo ID hoặc xử lý theo policy thay vì gửi chuỗi rỗng.

Không truyền toàn bộ inbound header sang downstream một cách mù quáng. Chỉ forward header được cho phép; các header xác thực, cookie hoặc thông tin nội bộ cần được xử lý theo chính sách riêng.

## 12. Correlation ID cho workflow dài hạn

Distributed trace thường mô tả một lần xử lý có thời gian sống hữu hạn. Một workflow nghiệp vụ có thể kéo dài nhiều phút, nhiều giờ hoặc nhiều ngày, vượt qua nhiều trace và nhiều request. Correlation ID giúp liên kết các bước đó.

Ví dụ quy trình đặt hàng:

1. API nhận yêu cầu tạo đơn và sinh correlation ID.
2. Order service tạo đơn và phát `OrderCreated`.
3. Inventory worker giữ hàng.
4. Payment worker thực hiện thanh toán.
5. Shipping service tạo vận đơn.
6. Notification worker gửi thông báo hoàn tất.

Mỗi bước có thể có trace riêng hoặc span mới theo cơ chế bất đồng bộ, nhưng cùng giữ correlation ID nghiệp vụ. Khi khách hàng báo lỗi bằng mã đơn hàng, nhóm có thể tìm correlation ID rồi tra các event và trace liên quan.

Correlation ID không thay thế order ID. Order ID nhận diện thực thể nghiệp vụ; correlation ID nhận diện chuỗi hoạt động hoặc workflow. Có thể lưu cả hai nếu chúng phục vụ mục đích khác nhau.

## 13. Dùng ID trong log có cấu trúc và hệ thống tìm kiếm

Log nên được ghi theo cấu trúc, chẳng hạn JSON, để hệ thống log có thể lọc theo field thay vì tìm chuỗi tự do.

Các field thường hữu ích:

| Field | Mục đích |
| --- | --- |
| `timestamp` | Thời điểm sự kiện, ưu tiên ISO 8601 UTC hoặc có offset |
| `service.name` | Tên service |
| `service.version` | Phiên bản/build |
| `deployment.environment` | Local, test, staging hoặc production |
| `request_id` | Request tại API boundary |
| `correlation_id` | Workflow nghiệp vụ liên quan |
| `trace_id` | Liên kết distributed trace |
| `span_id` | Operation hiện tại |
| `event_id`/`message_id` | Message/event cụ thể |
| `operation` | Tên operation hoặc route đã chuẩn hóa |
| `status`/`error_code` | Kết quả hoặc mã lỗi |
| `duration_ms` | Thời gian xử lý |
| `attempt` | Số lần retry/attempt nếu có |

Tránh dùng ID làm label của metric có cardinality cao. Metric label nên dùng các giá trị giới hạn như service, route template, status class hoặc error category. Request ID, trace ID và order ID phù hợp hơn với log/trace hoặc exemplar liên kết.

## 14. Truy vấn log để tìm một request

Khi nhận defect có request ID, quy trình tìm kiếm nên bắt đầu từ ID đó và mở rộng dần.

Ví dụ truy vấn dạng giả lập:

```text
request_id = "req-7f31a2"
```

Từ kết quả đầu tiên, ghi lại:

- Trace ID và span ID.
- Correlation ID hoặc business ID liên quan.
- Service và instance đã xử lý.
- Thời điểm bắt đầu/kết thúc.
- Status/error code và exception.
- Downstream request hoặc message ID.

Sau đó tìm theo trace ID trong tracing backend, hoặc tìm correlation ID trong log của worker và message consumer. Nếu service tạo request ID mới, tìm mối liên kết qua trace context, correlation ID hoặc outbound log ghi cả ID cha và ID mới.

### Không dựa duy nhất vào timestamp

Log từ nhiều máy có thể lệch đồng hồ và được ingest không đúng thứ tự. Timestamp giúp khoanh vùng, nhưng ID và quan hệ span/parent thường đáng tin cậy hơn để nối sự kiện. Với workflow bất đồng bộ, thời gian xử lý có thể cách xa thời gian request ban đầu; correlation ID hoặc event ID mới là chìa khóa.

## 15. Sampling và giới hạn quan sát

Distributed tracing có thể dùng sampling để giới hạn chi phí lưu trace. Do đó, không phải request nào cũng có full trace trong backend. Tuy nhiên, log có cấu trúc vẫn nên ghi trace ID nếu context tồn tại, kể cả khi trace không được export do sampling policy.

Khi điều tra:

- Nếu có trace, dùng span tree để xác định service/operation chậm hoặc lỗi.
- Nếu không có trace, tìm log theo request/correlation ID và kiểm tra sampling decision.
- Với lỗi hiếm hoặc quan trọng, xem xét tail-based sampling hoặc policy tăng khả năng giữ trace lỗi nếu hạ tầng hỗ trợ.
- Không tăng sampling toàn hệ thống mà không đánh giá chi phí và dữ liệu thu thập.
- Ghi nhận trường hợp trace bị thiếu do instrumentation hoặc context propagation lỗi, phân biệt với trace bị loại do sampling.

Sampling là một giới hạn quan sát, không phải bằng chứng request không đi qua service. Cần kiểm tra log và message metadata khi trace không có.

## 16. Bảo mật và quyền riêng tư của ID/context

ID thường không phải secret, nhưng metadata đi kèm có thể tiết lộ cấu trúc hệ thống hoặc liên kết hoạt động của người dùng. Baggage đặc biệt cần thận trọng vì có thể được truyền qua nhiều service.

Nguyên tắc:

- Không đặt password, access token, cookie, OTP hoặc thông tin thẻ vào request ID, correlation ID hay baggage.
- Không nhúng email, số điện thoại hoặc dữ liệu cá nhân vào ID nếu không cần thiết.
- Kiểm tra độ dài và ký tự của ID nhận từ bên ngoài để tránh log injection.
- Không dùng ID làm cơ chế xác thực hoặc cấp quyền.
- Giới hạn field baggage và header được forward qua trust boundary.
- Redact payload, query parameter hoặc header nhạy cảm trong log/trace.
- Giới hạn quyền truy cập log và trace theo môi trường, vai trò và retention policy.
- Tránh trả stack trace hoặc metadata nội bộ không cần thiết cho client.

Request ID có thể được trả về trong response để người dùng cung cấp khi báo lỗi. Hãy bảo đảm giá trị đó không chứa thông tin nội bộ hoặc dữ liệu do caller kiểm soát chưa được xác thực.

## 17. Kiểm thử khả năng truyền context

Context propagation cần được kiểm thử như một phần của API và asynchronous workflow. Một test chỉ xác minh business response có thể không phát hiện việc request ID bị mất giữa service hoặc thread.

Các test nên có:

1. Request không có `X-Request-ID`: service tạo ID hợp lệ và trả lại trong response.
2. Request có ID hợp lệ: ID được ghi vào log/context và downstream theo policy.
3. Header sai định dạng hoặc quá dài: bị từ chối hoặc thay bằng ID mới theo contract.
4. Hai request chạy song song: log của request A không chứa ID của request B.
5. Async executor: context được truyền sang task nền và được dọn sau khi hoàn tất.
6. HTTP downstream: trace context được inject đúng; request/correlation ID ứng dụng được forward đúng.
7. Message producer/consumer: trace context và correlation ID được truyền qua headers/envelope.
8. Retry/redelivery: attempt mới được nhận diện riêng nhưng vẫn liên kết đúng workflow/message.
9. Exception path: log lỗi và response vẫn có request ID để tra cứu.
10. Security: secret và dữ liệu cá nhân không xuất hiện trong header/log/baggage.

### Test context leakage trong thread pool

Một test quan trọng gửi hai request đồng thời với hai ID khác nhau, buộc chúng dùng chung executor/thread pool và xác minh mỗi log record chỉ chứa ID của request tương ứng. Sau khi request kết thúc, chạy thêm một task không có context để xác nhận MDC không giữ lại giá trị cũ.

### Test message propagation

Publish message trong một trace, sau đó consumer extract context và tạo span xử lý. Kiểm tra trace ID được nối theo policy, event ID không đổi khi redelivery cùng message và correlation ID được giữ cho workflow. Với batch consumer, xác minh span links nếu có nhiều message nguồn.

## 18. Quy trình điều tra lỗi xuyên dịch vụ

Khi nhận defect có request ID hoặc correlation ID, có thể thực hiện theo trình tự:

1. Xác minh ID và run context: environment, build, thời điểm, API/route và dữ liệu test.
2. Tìm log tại gateway hoặc service đầu tiên nhận request.
3. Lấy trace ID, correlation ID, downstream request ID và message/event ID từ log.
4. Mở distributed trace nếu có; kiểm tra span lỗi, duration và service boundary.
5. Tìm log của từng service theo trace ID hoặc request/correlation ID tương ứng.
6. Với bất đồng bộ, tìm producer log, message headers, consumer log, attempt và dead-letter record.
7. Đối chiếu status code, error code, exception và timestamp có timezone.
8. Xác định service đầu tiên có kết quả khác expected behavior; không mặc định service trả lỗi cuối là nơi phát sinh lỗi gốc.
9. Thu thập request/response đã redacted, log và trace liên quan vào defect.
10. Ghi lại ID và truy vấn đã dùng để người khác có thể lặp lại việc điều tra.

Nếu không tìm thấy ID ở một service, kiểm tra context propagation, instrumentation, sampling, log field mapping và trust boundary. Việc ID mất giữa hai service có thể là một defect quan sát độc lập, ngay cả khi lỗi nghiệp vụ vẫn tái hiện được.

## 19. Ví dụ xuyên suốt: thanh toán bất đồng bộ bị treo trạng thái

Giả sử người dùng tạo đơn và thanh toán. Order API nhận request, Payment service gọi provider, provider gửi callback, một message được phát để cập nhật trạng thái đơn. Giao diện vẫn hiển thị `PENDING` dù callback thành công.

Các định danh có thể được tổ chức như sau:

| Bước | Định danh cần ghi |
| --- | --- |
| Client gọi Order API | Request ID của request tạo đơn, trace ID |
| Order service tạo order | Correlation ID của workflow, order ID |
| Order service gọi Payment | Downstream request ID nếu có, trace/span context |
| Payment service gọi provider | Payment operation ID, trace/span context |
| Provider callback | Callback request ID mới, payment reference và correlation ID đã lưu |
| Payment service phát event | Event ID, correlation ID và trace context trong message headers |
| Order worker xử lý event | Consumer span, event ID, correlation ID, attempt |
| Order service cập nhật trạng thái | Order ID, trace/span ID và kết quả transaction |

Người điều tra bắt đầu từ request ID trên defect, tìm correlation ID và order ID. Sau đó tìm callback request, event ID và consumer log. Nếu callback được nhận nhưng worker không xử lý, kiểm tra queue, retry và dead-letter. Nếu worker xử lý thành công nhưng database không cập nhật, kiểm tra transaction và log của Order service. Nếu event không có trace context, cần xem producer/consumer propagation và vẫn có thể liên kết bằng event ID/correlation ID.

## 20. Các sai lệch thường gặp

| Sai lệch | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Dùng request ID, trace ID và correlation ID như một khái niệm | Không rõ phạm vi và khó nối workflow dài | Định nghĩa riêng từng ID và contract truyền |
| Mỗi service tự sinh ID mà không giữ ID cha | Mất liên kết giữa các log | Propagate correlation ID/trace context và ghi ID mới nếu có |
| Dùng request ID làm idempotency key | Retry có thể tạo side effect trùng | Dùng idempotency key theo contract nghiệp vụ |
| Tin mọi header từ client | Log injection hoặc giả mạo ID | Validate, giới hạn và chỉ tin proxy/service được phép |
| Dùng ThreadLocal mà không cleanup | ID của request trước rò sang request sau | Xóa MDC trong `finally` và dùng context propagation |
| Không truyền context qua queue | Worker không nối được với request gốc | Inject/extract trace context và giữ correlation/event ID |
| Tạo span mới nhưng không có parent/link | Trace bị đứt đoạn | Dùng OpenTelemetry propagator và span links đúng mô hình |
| Ghi ID làm metric label | Cardinality tăng mạnh và chi phí cao | Đưa ID vào log/trace, dùng metric label có tập giá trị giới hạn |
| Ghi token hoặc PII trong baggage/log | Rò rỉ thông tin nhạy cảm | Chỉ truyền metadata tối thiểu và redaction |
| Chỉ tìm theo timestamp | Bỏ sót log do clock skew hoặc xử lý async | Ưu tiên ID và quan hệ span, dùng thời gian để hỗ trợ |

## 21. Checklist triển khai và vận hành

Trước khi đưa propagation vào production hoặc CI, hãy xác nhận:

- [ ] Request ID, correlation ID, trace ID, span ID và event ID có định nghĩa riêng.
- [ ] Có quy ước tạo, validate, forward và trả request ID ở API boundary.
- [ ] ID từ caller không tin cậy được kiểm tra độ dài và ký tự.
- [ ] HTTP client/server dùng W3C Trace Context/OpenTelemetry đúng cách.
- [ ] Message producer/consumer inject/extract trace context và giữ correlation/event ID.
- [ ] Retry và redelivery có attempt metadata, idempotency và ID semantics rõ.
- [ ] Log có cấu trúc chứa service, environment, request/correlation/trace ID phù hợp.
- [ ] MDC hoặc logging context được dọn sau request và truyền đúng qua async boundary.
- [ ] Log/trace có thể liên kết với test run, build và defect.
- [ ] Không dùng ID làm metric label có cardinality cao.
- [ ] Không ghi secret, token hoặc PII vào header/baggage/log không phù hợp.
- [ ] Có test cho header thiếu/sai, downstream propagation, thread leakage và message propagation.
- [ ] Sampling policy và trường hợp không có trace được hiểu rõ.
- [ ] Quy trình điều tra ghi lại ID, truy vấn và artifact để người khác tái lập.

Theo dõi request ID hiệu quả cần một quy ước thống nhất từ API boundary tới service, message broker và worker. Request ID giúp định vị một lần nhận request, correlation ID nối workflow dài hạn, còn trace ID/span ID mô tả quan hệ xử lý phân tán. Khi các ID được truyền đúng, log có cấu trúc được liên kết với trace, async context được giữ qua queue và dữ liệu nhạy cảm được kiểm soát, nhóm có thể lần theo một defect xuyên nhiều dịch vụ và xác định chính xác bước đầu tiên làm sai lệch kết quả.
