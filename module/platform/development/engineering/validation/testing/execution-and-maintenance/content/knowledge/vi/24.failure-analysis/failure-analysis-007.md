# Đối chiếu log nhiều thành phần theo cùng dấu vết yêu cầu

Một request đi qua API gateway, service nghiệp vụ, database, message broker và worker bất đồng bộ có thể tạo ra hàng chục dòng log ở nhiều process. Khi test thất bại, chỉ đọc log của service đầu tiên thường không đủ để biết lỗi bắt đầu ở đâu: gateway có thể đã trả `202 Accepted`, service đã publish event, nhưng consumer không xử lý; hoặc database commit thành công nhưng read model chưa cập nhật. Nếu mỗi thành phần ghi log bằng một định dạng và một mã định danh khác nhau, việc nối các sự kiện thành một câu chuyện duy nhất sẽ rất chậm.

Muốn phân tích hiệu quả, cần truyền một dấu vết tương quan xuyên suốt request và các tác vụ phát sinh từ request đó. Dấu vết này kết hợp request/correlation ID, distributed trace, span ID, structured log và metadata về service/version. Khi test lưu các ID đó vào report, nhóm có thể tìm đúng log ở mọi thành phần, dựng lại thứ tự xử lý, xác định ranh giới nơi tiến trình dừng và đối chiếu với assertion bị fail.

## 1. Vì sao log của từng service riêng lẻ chưa đủ?

Một luồng nghiệp vụ thường đi qua nhiều ranh giới:

```text
Test runner
   |
   v
API Gateway
   |
   v
Order Service ---------> Database
   |
   +-------------------> Message Broker
                              |
                              v
                         Inventory Worker
                              |
                              v
                         Inventory Service
                              |
                              v
                         Notification Worker
```

Mỗi thành phần có thể chạy trên host/container khác nhau, dùng runtime khác nhau và ghi log ở nơi khác nhau. Một dòng log như `request failed` không nói được nó thuộc request nào, worker nào hoặc lần retry nào.

Các khó khăn thường gặp:

- Nhiều request đồng thời có cùng endpoint và payload tương tự.
- Một request tạo nhiều child operation hoặc fan-out tới nhiều service.
- Retry tạo nhiều lần gọi cho cùng một logical operation.
- Message được xử lý sau khi HTTP request ban đầu đã kết thúc.
- Log được gửi tới hệ thống tập trung với độ trễ và thứ tự nhận khác thứ tự phát sinh.
- Đồng hồ giữa container/máy có thể lệch nhau.
- Một service chỉ log business ID, service khác chỉ log trace ID.
- Sampling có thể giữ một số span nhưng bỏ các span khác.

Không nên dựa vào cách tìm bằng timestamp gần nhau hoặc chuỗi message. Cần một bộ khóa tương quan được định nghĩa và truyền theo hợp đồng.

## 2. Phân biệt các loại định danh

Một hệ thống quan sát thường có nhiều ID, mỗi ID có phạm vi khác nhau. Không dùng một field `request_id` để thay thế tất cả.

| Định danh | Phạm vi | Mục đích |
|---|---|---|
| `request_id` | Một request nhận tại ranh giới cụ thể, thường do gateway/service cấp. | Tìm toàn bộ log của request đó trong một thành phần hoặc một hop. |
| `correlation_id` | Một luồng nghiệp vụ hoặc hành trình có thể kéo dài qua nhiều request/message. | Liên kết các hoạt động thuộc cùng business operation. |
| `trace_id` | Một distributed trace gồm nhiều span có quan hệ nhân quả. | Mở trace và xem luồng xử lý xuyên service. |
| `span_id` | Một operation cụ thể bên trong trace. | Xác định service, DB call, HTTP call hoặc consumer operation. |
| `parent_span_id` | Span cha trực tiếp. | Dựng cây quan hệ giữa các operation. |
| `message_id` | Một message/event cụ thể. | Nhận diện message trong broker và consumer. |
| `event_id` | Một sự kiện nghiệp vụ. | Deduplicate và truy vết event theo contract. |
| `job_id` | Một công việc bất đồng bộ. | Theo dõi trạng thái job qua thời gian. |
| `attempt_id` | Một lần thử thực thi. | Phân biệt retry và lần thực thi ban đầu. |
| `user_id`/`tenant_id` | Chủ thể hoặc phạm vi dữ liệu nghiệp vụ. | Phân tích phân quyền/tenant; phải được bảo vệ theo chính sách dữ liệu. |

`trace_id` không nhất thiết bằng `request_id`. Một request inbound thường khởi tạo hoặc tiếp tục một trace; trong trace đó có nhiều span. Một business operation có thể kéo dài qua nhiều trace khác nhau, chẳng hạn user gửi request tạo đơn rồi vài phút sau gọi endpoint đọc trạng thái. `correlation_id` có thể liên kết các trace này.

### 2.1. Chọn ID theo câu hỏi điều tra

- “Request HTTP cụ thể này đã đi qua gateway và service nào?”: dùng `trace_id` và `request_id`.
- “Các message và lần polling nào thuộc cùng đơn hàng?”: dùng `correlation_id`, `order_id` đã được phép log và `job_id`.
- “Consumer đã nhận message nào?”: dùng `message_id`/`event_id` cùng trace context.
- “Lỗi xảy ra ở lần retry nào?”: dùng `attempt_id` và `attempt_no`.
- “DB query nào nằm trong request?”: dùng `trace_id`, `span_id` và DB client span.

ID phải có phạm vi rõ, không tái sử dụng cho một operation khác và không chứa thông tin bí mật.

## 3. Distributed trace và span

Distributed trace biểu diễn một operation xuyên nhiều thành phần. Trace gồm các span; mỗi span đại diện cho một công việc có thời điểm bắt đầu/kết thúc, thuộc tính và quan hệ với span khác.

Ví dụ một trace:

```text
Trace: 4bf92f3577b34da6a3ce929d0e0e4736
|
+-- API Gateway: POST /orders                 120 ms
    |
    +-- Order Service: createOrder              95 ms
        |
        +-- DB: INSERT orders                   12 ms
        |
        +-- HTTP: Inventory Service              35 ms
        |
        +-- Broker: publish OrderCreated          8 ms
```

Span cha chứa hoặc liên kết với các span con. Trace viewer có thể hiển thị waterfall để thấy operation nào chạy tuần tự, operation nào song song và thời gian bị tiêu tốn ở đâu.

### 3.1. Trace ID và Span ID

Trong W3C Trace Context, `trace-id` là 16 byte (32 ký tự hex) và `parent-id` là 8 byte (16 ký tự hex). Span ID phải khác toàn số 0; trace ID cũng phải khác toàn số 0. Trace ID nhận diện toàn trace; span ID nhận diện một span trong trace.

Ví dụ một header `traceparent` version `00`:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Cấu trúc là:

```text
version-trace-id-parent-id-trace-flags
```

Trong ví dụ, `01` ở trace flags biểu thị sampled bit được bật. Đây là metadata truyền context, không phải credential. Không tự tạo một `traceparent` giả ở mỗi service nếu request đã có context hợp lệ; instrumentation nên tiếp tục trace hiện có và tạo span ID mới cho operation hiện tại.

### 3.2. Span cần ghi gì?

Một span hữu ích thường có:

- Tên operation rõ ràng, ví dụ `POST /orders` hoặc `db.query orders.insert`.
- `service.name`, service version và deployment environment.
- Start/end timestamp và duration.
- Span kind: server, client, producer, consumer hoặc internal.
- Status và error type khi thất bại.
- Thuộc tính cần thiết như HTTP method/status, DB system, messaging destination.
- Quan hệ parent/child hoặc span link.
- Event tại các mốc quan trọng nếu cần.

Không đưa payload nhạy cảm, password, token hoặc toàn bộ request body vào span attributes. Chọn thuộc tính giúp điều tra mà không làm lộ dữ liệu.

### 3.3. Trace không phải log

Trace trả lời operation nào gọi operation nào và mất bao lâu. Log ghi sự kiện chi tiết tại một thời điểm. Metric tổng hợp số liệu theo thời gian. Ba loại telemetry bổ sung cho nhau:

| Telemetry | Trả lời | Ví dụ |
|---|---|---|
| Log | Điều gì đã xảy ra tại một điểm? | `inventory reservation rejected`. |
| Trace | Request đã đi qua đâu và chậm ở span nào? | `OrderService` gọi `InventoryService` mất 900 ms. |
| Metric | Hiện tượng xảy ra thường xuyên tới mức nào? | Tỷ lệ `inventory.reserve` trả 503 trong 5 phút. |

Không dùng trace thay thế toàn bộ log, và không ghi mỗi log một bản stack trace khổng lồ nếu trace/error event đã có liên kết phù hợp.

## 4. Truyền trace context qua HTTP

Khi service A gọi service B, trace context cần được truyền trong HTTP headers. Với W3C Trace Context, header tiêu chuẩn là `traceparent`; `tracestate` có thể mang thông tin vendor-specific.

```http
POST /v1/inventory/reservations HTTP/1.1
Host: inventory.internal
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
Content-Type: application/json
```

Service nhận request trích context, tạo server span mới làm child của span client gửi request và tiếp tục truyền context tới downstream. Trong môi trường có OpenTelemetry auto-instrumentation, HTTP framework/client instrumentation thường thực hiện phần lớn thao tác này tự động nếu propagator được cấu hình đúng.

### 4.1. Không tự forward header một cách mù quáng

Ở ranh giới tin cậy như public gateway, cần kiểm tra và xử lý incoming trace context theo chính sách. Không để client bên ngoài tùy ý áp đặt sampling flags hoặc tạo dữ liệu trace có thể gây cardinality/cost bất thường. Gateway có thể tiếp tục context hợp lệ, tạo trace mới hoặc liên kết với context nhận vào tùy trust boundary.

Không forward mọi header từ Internet tới service nội bộ. Chỉ propagate header được cho phép và theo chuẩn đã chọn.

### 4.2. Giữ request ID nếu hệ thống đã có

Nhiều hệ thống có `X-Request-ID` hoặc `X-Correlation-ID`. Có thể giữ chúng cùng W3C trace context:

```http
X-Request-ID: req-7f9c1a
X-Correlation-ID: order-flow-1842
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Request ID hữu ích cho log/edge debugging; correlation ID liên kết business flow; traceparent nối span. Không đổi các giá trị này ở mỗi hop nếu ý nghĩa của chúng là end-to-end. Nếu một service tạo request ID mới cho outbound hop, giữ cả inbound ID và outbound ID với tên field khác nhau để tránh mất quan hệ.

## 5. Truyền context qua queue và xử lý bất đồng bộ

HTTP request có thể kết thúc trước khi worker xử lý message. Nếu producer không gắn trace context vào message metadata, trace sẽ bị đứt tại broker.

Ví dụ message headers:

```text
message_id       = msg-912
correlation_id   = order-flow-1842
traceparent      = 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate       = vendor=value
```

Consumer trích context từ message, tạo consumer span và gắn `message_id`, destination và delivery attempt. Nếu consumer retry, mỗi lần xử lý nên có span riêng để phân biệt attempt; không tái sử dụng span ID cũ.

### 5.1. Parent-child và span link

Nếu một message là phần tiếp nối trực tiếp của operation producer, consumer span có thể tiếp tục context producer theo instrumentation và messaging convention. Với batch consumer, một consumer operation có thể nhận nhiều message thuộc nhiều trace khác nhau; lúc đó span link thường phù hợp hơn việc ép tất cả message thành một parent duy nhất.

Với fan-out, một request có thể phát nhiều message. Mỗi consumer operation có thể có quan hệ với producer span; nếu fan-in kết hợp kết quả từ nhiều message, dùng links để thể hiện nhiều nguồn nhân quả.

### 5.2. Correlation ID không thay thế message ID

Một business flow có thể phát nhiều message cùng `correlation_id`. `message_id` nhận diện từng message. Khi broker redeliver cùng message, message ID giữ nguyên nhưng delivery attempt tăng. Nếu consumer tạo event mới sau khi xử lý, event ID mới đại diện sự kiện mới.

### 5.3. Retry và dead-letter queue

Khi message retry hoặc chuyển dead-letter queue, giữ các khóa tương quan gốc và bổ sung metadata:

- `original_message_id` hoặc message ID theo broker semantics.
- `correlation_id` và trace context.
- `delivery_attempt`/`retry_count`.
- `dead_letter_reason`.
- `consumer_group` và destination hiện tại.

Không dùng retry count làm message ID. Khi dead-letter được phát lại thủ công, ghi replay run ID và operator/action metadata; giữ liên kết tới message gốc.

## 6. Structured logging: ghi field, không chỉ ghi câu chữ

Log nhiều thành phần nên có schema thống nhất và ở dạng máy đọc được, thường là JSON. Mỗi dòng log là một event với timestamp, level, service, message và các field tương quan.

Ví dụ:

```json
{
  "timestamp": "2026-12-11T04:10:02.341Z",
  "severity": "ERROR",
  "service.name": "inventory-service",
  "service.version": "2.18.0",
  "deployment.environment": "staging",
  "message": "reservation rejected",
  "event.name": "inventory.reservation.failed",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "b7ad6b7169203331",
  "request_id": "req-7f9c1a",
  "correlation_id": "order-flow-1842",
  "message_id": "msg-912",
  "attempt_no": 2,
  "http.route": "/v1/reservations",
  "http.response.status_code": 409,
  "error.type": "InsufficientInventory"
}
```

Các field phải nhất quán về tên và kiểu dữ liệu giữa service. Nếu service A ghi `traceId`, service B ghi `trace_id`, service C nhúng trace ID trong message text, truy vấn tập trung sẽ phức tạp và dễ bỏ sót.

### 6.1. Các field nền tảng

Nên thống nhất ít nhất:

- `timestamp`: thời điểm event theo UTC/ISO 8601.
- `severity`: DEBUG, INFO, WARN, ERROR hoặc mapping tương ứng.
- `service.name`, `service.version`, `deployment.environment`.
- `event.name` hoặc event code ổn định.
- `trace_id`, `span_id` khi có trace context.
- `request_id`, `correlation_id` nếu có trong luồng.
- `test_run_id`, `test_case_id`, `attempt_id` trong môi trường test.
- `message_id`, `job_id` với xử lý bất đồng bộ.
- `error.type` và exception metadata đã redact.

Không bắt buộc mọi dòng log có tất cả field; nhưng khi event thuộc request/operation, phải gắn context tương ứng nếu có.

### 6.2. Dùng tên event ổn định

Tên event như `order.created`, `inventory.reservation.failed` và `payment.authorization.timeout` dễ lọc hơn việc parse câu chữ tự do. Message có thể thay đổi để dễ đọc; event name và error code nên có contract ổn định.

### 6.3. Không dùng high-cardinality field làm metric label

Trace ID, request ID, user ID và order ID phù hợp để tìm log/trace, nhưng không nên đưa vào metric label có cardinality lớn. Metric label nên là dimension có tập giá trị giới hạn như service, route template, status class và region. Dùng trace ID trong exemplars hoặc liên kết log/trace nếu nền tảng hỗ trợ.

## 7. Tích hợp trace và log trong ứng dụng

OpenTelemetry cung cấp API/SDK và instrumentation để tạo trace, inject/extract context và liên kết log với span. Tùy ngôn ngữ/framework, mức tự động hóa khác nhau.

### 7.1. Instrumentation tự động và thủ công

Ưu tiên auto-instrumentation cho HTTP server/client, database và messaging nếu thư viện được hỗ trợ. Thêm custom span cho bước nghiệp vụ quan trọng như `validateOrder`, `reserveInventory` hoặc `calculatePrice`.

Không tạo span cho từng dòng code nhỏ nếu không giúp chẩn đoán. Span quá dày làm tăng chi phí và khó đọc waterfall.

### 7.2. Gắn log với active span

Khi log trong scope của span, lấy `trace_id` và `span_id` từ current context rồi ghi vào structured log. OpenTelemetry log bridge hoặc logging appender có thể tự thêm field tùy runtime.

Nếu dùng thread pool hoặc async callback, context phải được capture và restore khi task chuyển thread. Nếu không, log trong worker có thể thiếu trace ID hoặc vô tình dùng context của một request khác.

### 7.3. Không tự lưu context vào static mutable field

Không lưu trace ID hiện tại vào static variable dùng chung. Với request đồng thời, một request có thể ghi đè ID của request khác. Dùng context propagation của framework/OpenTelemetry hoặc request-scoped context an toàn theo concurrency model.

### 7.4. Ví dụ tạo span thủ công bằng OpenTelemetry Java API

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

final class OrderService {
    private final Tracer tracer;

    OrderService(Tracer tracer) {
        this.tracer = tracer;
    }

    OrderResult createOrder(CreateOrder command) {
        Span span = tracer.spanBuilder("order.create")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("order.item_count", command.items().size());
            return doCreateOrder(command);
        } catch (RuntimeException error) {
            span.recordException(error);
            span.setStatus(io.opentelemetry.api.trace.StatusCode.ERROR);
            throw error;
        } finally {
            span.end();
        }
    }
}
```

Đây là ví dụ minh họa; tracer phải được cấp từ OpenTelemetry SDK đã cấu hình exporter, resource và propagator. Chỉ thêm thuộc tính không nhạy cảm. Với framework có instrumentation tự động, tránh tạo span thủ công trùng với span đã có cho cùng operation.

## 8. Đồng bộ thời gian và thứ tự sự kiện

Log từ nhiều máy có timestamp nhưng đồng hồ hệ thống có thể lệch. Một event ở service B có thể mang timestamp sớm hơn event A dù B thực tế nhận request sau A.

### 8.1. Dùng UTC và chuẩn hóa format

Ghi timestamp dạng ISO 8601 có offset, ưu tiên UTC (`Z`). Không ghi giờ local không kèm timezone. Ví dụ:

```text
2026-12-11T04:10:02.341Z
```

UTC giúp so sánh và lọc thời gian nhất quán, nhưng không tự loại bỏ clock skew.

### 8.2. Không suy luận quan hệ nhân quả chỉ từ timestamp

Để xác định operation nào gọi operation nào, ưu tiên parent span, trace context, message ID, sequence/version và event relationship. Timestamp giúp định vị cửa sổ điều tra, không thay thế quan hệ nhân quả.

### 8.3. Ghi cả wall-clock timestamp và duration

Timestamp phục vụ đối chiếu log; duration của một operation nên được đo bằng monotonic clock trong process. Không tính duration bằng cách trừ timestamp giữa hai máy nếu clock skew chưa được kiểm soát.

### 8.4. NTP và quan sát clock drift

Hạ tầng nên đồng bộ đồng hồ bằng NTP hoặc cơ chế tương đương. Có thể ghi metadata về host/container và quan sát clock offset nếu môi trường phân tán nhạy với thứ tự thời gian. Tuy vậy, ngay cả khi đồng bộ tốt, không dùng timestamp làm khóa duy nhất để nối log.

## 9. Truy vấn log theo trace và correlation ID

Khi test fail, bắt đầu từ ID có trong test report rồi tìm toàn bộ log theo cùng ID. Truy vấn nên lọc theo exact field, không tìm substring trong message nếu hệ thống log hỗ trợ field query.

Ví dụ truy vấn kiểu Elasticsearch/Kibana (cú pháp cụ thể tùy nền tảng):

```text
trace_id:"4bf92f3577b34da6a3ce929d0e0e4736"
```

Tìm theo business correlation:

```text
correlation_id:"order-flow-1842"
```

Tìm lỗi trong một service:

```text
service.name:"inventory-service" AND severity:ERROR
```

Tìm một attempt trong test run:

```text
test_run_id:"run-1842" AND attempt_id:"attempt-02"
```

Các truy vấn trên là ví dụ logic, không phải cú pháp bắt buộc của mọi log backend. Một số nền tảng dùng `service_name`, `traceId`, `jsonPayload.trace_id` hoặc cú pháp khác. Cần chuẩn hóa schema và viết query theo index thực tế.

### 9.1. Từ test report đi ngược về log

Test reporter nên lưu các trường:

- `run_id`, `test_case_id`, `invocation_id`, `attempt_id`.
- `request_id`, `correlation_id`, `trace_id` thu được từ response/header hoặc test context.
- `job_id`/`message_id` nếu flow bất đồng bộ.
- Environment, service version và thời điểm test.
- Link tới trace viewer hoặc log search có filter sẵn nếu nền tảng hỗ trợ.

Không yêu cầu người phân tích đoán trace ID từ timestamp và endpoint. Hãy ghi ID vào assertion failure hoặc test attachment ngay khi có.

### 9.2. Từ trace đi tới log

Trong trace viewer, chọn span lỗi hoặc span chậm rồi mở log liên kết theo `trace_id`/`span_id`. Log cần chứa cả hai field để có thể lọc đúng span, đặc biệt khi một trace có hàng trăm log.

### 9.3. Từ metric đi tới trace

Khi metric latency/error tăng, tìm exemplar hoặc trace đại diện nếu nền tảng hỗ trợ. Chọn trace có cùng route, status class và thời gian xảy ra. Không giả định một trace đại diện cho toàn bộ population; dùng nhiều trace và metric distribution để xác nhận.

## 10. Quy trình điều tra một request thất bại

Một quy trình lặp lại được giúp tránh nhảy giữa log nhiều service mà không có giả thuyết.

1. **Xác định invocation:** lấy test ID, run ID, attempt ID, environment và source revision.
2. **Lấy dấu vết ban đầu:** lấy request ID, correlation ID, trace ID, job ID hoặc message ID từ report/response.
3. **Mở trace:** xem root span, service map, span lỗi, duration và downstream call.
4. **Tìm log theo trace ID:** lọc các service liên quan, sau đó thu hẹp theo span ID và time window.
5. **Theo dõi message/job:** nếu flow bất đồng bộ, tìm producer event, broker delivery, consumer attempt và trạng thái cuối.
6. **Đối chiếu với assertion:** xác định test fail do response, dữ liệu, timeout, terminal state hay môi trường.
7. **Kiểm tra retry:** so sánh attempt, worker và trace của từng lần chạy; xác định lỗi có ổn định hay chỉ xảy ra một lần.
8. **Ghi kết luận:** nêu component đầu tiên có bằng chứng lỗi, component chỉ quan sát lỗi và phần còn chưa xác định.

Không kết luận service đầu tiên có log ERROR là root cause. Nó có thể chỉ là nơi phát hiện lỗi downstream. Tìm span/operation đầu tiên vi phạm contract hoặc nơi dữ liệu bắt đầu sai.

## 11. Ví dụ thực tế: tạo đơn hàng nhưng tồn kho không được giữ

Giả sử test gửi request tạo đơn và kỳ vọng đơn chuyển `CONFIRMED`. API trả `202`, nhưng condition wait hết 10 giây vì đơn vẫn `PENDING`.

### 11.1. Dấu vết từ test

```text
test_run_id: run-1842
test_case_id: checkout.order.confirmation
attempt_id: attempt-02
request_id: req-7f9c1a
correlation_id: order-flow-1842
trace_id: 4bf92f3577b34da6a3ce929d0e0e4736
job_id: order-job-912
```

### 11.2. Log ở gateway

```json
{
  "service.name": "api-gateway",
  "event.name": "http.server.request.completed",
  "request_id": "req-7f9c1a",
  "correlation_id": "order-flow-1842",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "http.response.status_code": 202,
  "duration_ms": 42
}
```

Gateway đã nhận và trả request bình thường. HTTP 202 chỉ xác nhận đã chấp nhận xử lý.

### 11.3. Log ở order service

```json
{
  "service.name": "order-service",
  "event.name": "order.created",
  "correlation_id": "order-flow-1842",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "order_id": "ord-912",
  "job_id": "order-job-912",
  "status": "PENDING"
}
```

Order service đã tạo record và phát message. Cần tiếp tục tìm message theo ID/correlation.

### 11.4. Log ở inventory consumer

```json
{
  "service.name": "inventory-worker",
  "event.name": "inventory.reservation.failed",
  "correlation_id": "order-flow-1842",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "message_id": "msg-912",
  "job_id": "order-job-912",
  "attempt_no": 1,
  "error.type": "InventoryLockTimeout",
  "error.message": "lock wait exceeded configured deadline"
}
```

Consumer đã nhận message nhưng không giữ được inventory vì lock wait timeout. Đây là bằng chứng gần root cause hơn so với HTTP 202 ở gateway.

### 11.5. Kết luận có thể truy vết

Test fail vì inventory reservation không hoàn tất; order service và gateway đã thực hiện đúng phần chấp nhận request. Cần điều tra transaction/lock contention ở inventory database, đồng thời kiểm tra retry policy của consumer. Report nên đính kèm trace ID, message ID, job ID, consumer attempt và log/span lỗi. Không kết luận đơn giản rằng “order API timeout” vì request API đã trả response thành công.

## 12. Xử lý trace bị đứt hoặc thiếu log

Không phải lúc nào trace cũng đầy đủ. Một service có thể không được instrument, context bị mất khi chuyển thread, message header không được propagate hoặc sampling bỏ một số span.

### 12.1. Kiểm tra context propagation

Kiểm tra từng ranh giới:

- Gateway nhận `traceparent` và tạo/tiếp tục server span.
- HTTP client inject context vào outbound headers.
- HTTP server extract context từ inbound headers.
- Producer inject context vào message headers.
- Consumer extract context và tạo span.
- Thread pool/async callback giữ context đúng request.
- Log appender lấy trace/span ID từ active context.

Một ranh giới thiếu propagation có thể tạo trace mới hoặc làm span trở thành root ngoài ý muốn.

### 12.2. Dùng correlation ID làm đường dự phòng

Nếu một thành phần chưa hỗ trợ tracing, correlation ID/request ID vẫn có thể nối structured logs. Hãy truyền ID qua header/message metadata và log tại thành phần đó. Tuy nhiên, correlation ID không cung cấp parent-child timing như trace; cần ghi rõ phần trace bị thiếu.

### 12.3. Sampling có thể làm mất span

Head sampling có thể quyết định giữ/bỏ trace ngay đầu request. Tail sampling có thể quyết định sau khi thu thập một phần trace. Khi điều tra lỗi hiếm, cấu hình sampling phù hợp hoặc lưu error logs độc lập. Không giả định trace không tìm thấy nghĩa là request không xảy ra.

### 12.4. Kiểm tra exporter và collector

Span có thể được tạo trong process nhưng không tới backend do exporter queue đầy, collector unavailable, batch timeout hoặc shutdown sớm. Theo dõi telemetry pipeline như một hệ thống riêng: dropped spans, exporter errors, collector queue và ingestion delay.

### 12.5. Không tự tạo trace ID mới ở giữa luồng

Nếu service không nhận được context, cần sửa propagation ở ranh giới. Việc tự tạo ID mới rồi ghi correlation bằng tay có thể tạo hai trace không liên kết. Nếu chủ đích tách trace, dùng span link hoặc business correlation ID để giữ quan hệ.

## 13. Retry, fan-out và nhiều trace liên quan

Một request có thể tạo nhiều downstream call song song. Một logical operation cũng có thể retry nhiều lần. Cần thể hiện quan hệ mà không gộp mọi operation vào một span dài.

### 13.1. Mỗi attempt có span riêng

Khi HTTP client retry một call, tạo span cho mỗi attempt hoặc dùng instrumentation thể hiện retry events theo convention của client. Gắn `retry_count`/`attempt_no` và error type. Giữ logical operation span bao quanh tổng thời gian nếu cần.

### 13.2. Fan-out/fan-in

Một parent span có thể có nhiều child spans chạy song song. Khi tổng hợp kết quả, trace viewer cho thấy child nào chậm hoặc fail. Nếu kết quả đến từ nhiều message/trace, span links giúp thể hiện nhiều nguồn.

### 13.3. Async job kéo dài

Nếu job chạy lâu hơn thời gian lưu trace hoặc trace sampling policy, lưu `correlation_id` và `job_id` trong database/job metadata. Khi worker tiếp tục, có thể tạo trace mới nhưng liên kết bằng correlation ID và span link nếu có context gốc. Đừng phụ thuộc vào một trace duy nhất sống mãi qua nhiều ngày.

### 13.4. Rerun test là một attempt khác

Khi test runner rerun một test, ghi `attempt_id` mới và có thể có trace ID mới. Giữ `test_run_id`, `invocation_id` và `correlation_id` theo policy để so sánh các lần thử. Không tái sử dụng span ID hoặc ghi log của attempt sau vào trace của attempt trước.

## 14. Bảo mật và quyền riêng tư khi ghi dấu vết

Log và trace thường được chia sẻ rộng trong tổ chức. Dữ liệu tương quan không được trở thành kênh rò rỉ thông tin.

Thực hành cần áp dụng:

- Không log access token, refresh token, cookie, password hoặc authorization header.
- Không đưa email, số điện thoại, địa chỉ hoặc payload cá nhân vào baggage/trace attributes nếu không có cơ sở và kiểm soát phù hợp.
- Không dùng dữ liệu nhạy cảm làm request ID, correlation ID hoặc span name.
- Redact query string/body có thể chứa secret trước khi xuất log.
- Giới hạn quyền truy cập trace/log theo environment và role.
- Đặt retention phù hợp, đặc biệt với log chứa dữ liệu test production-like.
- Dùng test data giả và alias ổn định thay cho thông tin người thật.
- Kiểm tra sampling/collector không vô tình xuất telemetry tới backend ngoài phạm vi được phép.

### 14.1. Baggage cần được kiểm soát

W3C Baggage có thể truyền key/value qua nhiều service. Chỉ đưa metadata cần thiết và không nhạy cảm; giới hạn số lượng, kích thước và các key được phép. Không đưa user profile, credential hoặc toàn bộ context nghiệp vụ vào baggage.

### 14.2. Cardinality và chi phí

Trace ID và request ID có cardinality cao, phù hợp làm field truy vấn log/trace. Không biến chúng thành label metric. Span attributes cũng cần chọn lọc; ghi toàn bộ payload hoặc danh sách item lớn có thể làm tăng chi phí lưu trữ và làm trace khó đọc.

## 15. Kiểm tra chất lượng instrumentation

Không nên chỉ phát hiện propagation hỏng khi production/test suite gặp lỗi. Có thể tạo integration test cho telemetry contract.

### 15.1. Kiểm tra trace xuyên service

Một test có thể gọi API qua gateway, kích hoạt downstream service và kiểm tra:

- Trace ID có mặt ở các span mong đợi.
- Mỗi span có service name và span ID hợp lệ.
- HTTP client/server span có parent/link phù hợp.
- Message producer/consumer giữ correlation và trace context.
- Log của các service chứa trace ID tương ứng.
- Error span có status/exception metadata.

Không assert chính xác timestamp tuyệt đối hoặc span duration trong test instrumentation vì chúng thay đổi theo môi trường. Assert cấu trúc, quan hệ và field cần thiết.

### 15.2. Kiểm tra mất context khi qua executor

Tạo test submit task vào thread pool và xác minh current trace context trong task được truyền đúng. Nếu dùng framework context propagation, test đúng integration thực tế thay vì tự gán static ID.

### 15.3. Kiểm tra message propagation

Producer gửi message vào test broker; consumer đọc message và xác minh trace context/correlation ID được extract. Kiểm tra cả redelivery để đảm bảo message ID và delivery attempt được phân biệt.

### 15.4. Kiểm tra log schema

Validate JSON log có field bắt buộc và kiểu dữ liệu nhất quán. Có thể kiểm tra bằng log appender test hoặc collector test fixture. Không phụ thuộc vào thứ tự field JSON.

## 16. Tổ chức test report để người phân tích mở đúng dấu vết

Khi một test fail, reporter nên đính kèm context telemetry ngay trong kết quả:

```json
{
  "test_run_id": "run-1842",
  "test_case_id": "checkout.order.confirmation",
  "attempt_id": "attempt-02",
  "execution_status": "TIMEOUT",
  "request_id": "req-7f9c1a",
  "correlation_id": "order-flow-1842",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "job_id": "order-job-912",
  "last_observed_state": "PENDING",
  "evidence": {
    "trace_uri": "https://traces.example.test/trace/4bf92f3577b34da6a3ce929d0e0e4736",
    "log_query_ref": "logs/run-1842/attempt-02"
  }
}
```

URI là ví dụ minh họa; không hard-code link backend vào test nếu môi trường có nhiều endpoint. Có thể lưu trace ID và dựng link theo environment ở report UI.

### 16.1. Thu ID ở đâu?

Tùy cách hệ thống khởi tạo trace:

- Test có thể tạo parent trace và truyền context vào request.
- Gateway có thể trả request ID trong response header.
- Test có thể đọc trace context từ test instrumentation hoặc test collector.
- Async API có thể trả job ID; worker log tiếp tục dùng correlation ID.

Chọn một cơ chế thống nhất. Không tạo correlation ID độc lập trong test rồi giả định nó bằng trace ID nếu ứng dụng không thực sự truyền giá trị đó.

### 16.2. Khi không có trace backend

Report vẫn nên lưu request/correlation/message/job ID và log query metadata. Khi trace backend unavailable, những ID này giúp tìm structured log. Ghi rõ `trace_unavailable` hoặc telemetry gap thay vì để link chết không giải thích.

## 17. Chẩn đoán theo dấu vết xuyên thành phần

| Triệu chứng | Bằng chứng cần tìm | Hướng điều tra |
|---|---|---|
| Gateway trả 5xx, downstream không có span | Gateway error span, DNS/connect logs | Routing, service discovery, network hoặc upstream pool. |
| Gateway trả 202 nhưng job không đổi trạng thái | Producer span, message ID, consumer logs | Broker delivery, consumer lag, poison message hoặc worker failure. |
| Trace dừng tại service A | Outbound span/header và inbound service B | Context propagation, sampling hoặc instrumentation thiếu. |
| Log có request ID nhưng không có trace ID | Logger context và active span | Context bị mất hoặc log bridge chưa cấu hình. |
| Trace có span nhưng không có log liên kết | Log schema/index field | Structured logging thiếu trace/span field hoặc collector mapping sai. |
| Consumer log lặp nhiều lần | Message ID, delivery attempt, retry/DLQ metadata | Redelivery, ACK failure hoặc consumer idempotency. |
| Timestamp không theo thứ tự | Parent span, sequence/version, clock offset | Clock skew hoặc ingestion order khác event order. |
| Trace thiếu một số service | Sampling decision và exporter metrics | Head/tail sampling, dropped spans hoặc collector issue. |
| Test rerun không thể so sánh | Run/attempt/correlation IDs và source revision | Report thiếu identity hoặc gộp hai run khác revision. |

## 18. Anti-pattern cần tránh

| Anti-pattern | Hệ quả | Cách thay thế |
|---|---|---|
| Tìm log chỉ bằng timestamp gần nhau | Dễ nối nhầm request đồng thời và bị ảnh hưởng clock skew. | Exact trace/request/correlation ID. |
| Tạo request ID mới ở mọi service mà không giữ inbound ID | Mất khả năng nối end-to-end. | Giữ inbound ID và ghi outbound ID riêng nếu cần. |
| Dùng trace ID làm business correlation ID lâu dài | Một business flow nhiều request có thể có nhiều trace. | Dùng correlation ID riêng. |
| Không propagate context qua queue | Trace đứt ở async boundary. | Inject/extract context trong message headers. |
| Lưu trace ID vào static variable | Request đồng thời ghi đè context. | Context propagation theo framework/runtime. |
| Ghi toàn bộ request/response body | Rò rỉ secret và tăng chi phí log. | Structured fields tối thiểu, redaction. |
| Đưa trace ID vào metric labels | Cardinality tăng rất cao. | Dùng log/trace field hoặc exemplar. |
| Coi timestamp là thứ tự nhân quả | Kết luận sai khi clock lệch. | Parent-child, message relation, sequence/version. |
| Coi trace không tìm thấy là request không chạy | Sampling/collector có thể làm mất trace. | Đối chiếu request ID, logs và telemetry pipeline. |
| Chỉ log exception message | Thiếu service/span/context và stack hữu ích. | Error type, trace/span ID, stack đã kiểm soát và event code. |

## 19. Checklist review log correlation

### Định danh và propagation

- [ ] Run, test, attempt, request, correlation, trace và message ID có phạm vi rõ.
- [ ] Gateway tiếp tục hoặc tạo trace theo trust policy.
- [ ] HTTP client/server propagate W3C Trace Context.
- [ ] Producer/consumer propagate context qua message headers.
- [ ] Retry có attempt metadata riêng và không tái sử dụng span ID.
- [ ] Async thread/executor giữ context đúng operation.
- [ ] Fan-out/fan-in dùng parent-child hoặc span link phù hợp.

### Structured log và trace

- [ ] Log có timestamp UTC, severity, service name/version và environment.
- [ ] Log có trace ID/span ID khi active context tồn tại.
- [ ] Event name/error type ổn định và có thể truy vấn.
- [ ] Trace có span kind, status, duration và quan hệ rõ.
- [ ] Request/correlation/message/job ID được giữ theo contract.
- [ ] Sampling/exporter/collector có metrics theo dõi mất telemetry.

### Điều tra và bảo mật

- [ ] Test report lưu ID cần thiết và evidence link.
- [ ] Có quy trình từ test failure → trace → logs → message/job.
- [ ] Timestamp không được dùng làm khóa nhân quả duy nhất.
- [ ] Secret, credential và dữ liệu cá nhân được redact.
- [ ] Trace ID không được dùng làm metric label cardinality cao.
- [ ] Log/trace retention và quyền truy cập phù hợp.
- [ ] Có integration test cho propagation và log schema.

## 20. Duy trì log correlation trong CI/CD

Chuẩn hóa logging schema, trace context propagation và reporter metadata trong thư viện nền tảng dùng chung. Mỗi service cần có `service.name`, version và environment; mỗi request cần trace context; mỗi business flow bất đồng bộ cần correlation/job/message ID phù hợp. CI nên chạy integration test kiểm tra trace qua gateway, service, database và broker ở các luồng quan trọng.

Khi nâng framework, HTTP client, message broker hoặc OpenTelemetry SDK, kiểm tra lại instrumentation và context propagation. Thay đổi thread pool, reactive pipeline hoặc async framework có thể làm mất context dù code nghiệp vụ không đổi. Kiểm tra dropped spans, exporter errors, collector lag và log schema drift.

Khi test fail, reporter cần lưu trace ID và các correlation ID trước khi cleanup job/message. Log/trace query nên có filter theo run, attempt, service và environment. Nếu telemetry không đủ để kết luận, ghi rõ khoảng trống bằng chứng thay vì suy diễn root cause.

Đối chiếu log nhiều thành phần theo cùng dấu vết giúp biến nhiều dòng log rời rạc thành một chuỗi xử lý có thể kiểm chứng. Khi định danh có phạm vi rõ, context được truyền qua HTTP và message, log có cấu trúc và report giữ lại trace ID, nhóm kiểm thử có thể xác định service đầu tiên gặp lỗi, phân biệt nguyên nhân với triệu chứng và lưu bằng chứng truy vết cho defect cũng như regression.
