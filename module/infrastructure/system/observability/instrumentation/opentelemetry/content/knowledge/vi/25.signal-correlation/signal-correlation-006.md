# Trace ID, span ID và định danh nghiệp vụ có mục đích khác nhau

Khi điều tra một request Java/Spring Boot đi qua nhiều dịch vụ, đội vận hành thường cần ba loại định danh: **Trace ID**, **Span ID** và **định danh nghiệp vụ** như `order.id`, `payment.id` hoặc `customer.reference`. Chúng có thể cùng xuất hiện trong trace attributes, logs và message metadata, nhưng đại diện cho những khái niệm khác nhau.

Trace ID nhóm tất cả spans thuộc một distributed trace. Span ID xác định một thao tác cụ thể trong trace đó và được dùng để biểu diễn quan hệ cha/con. Định danh nghiệp vụ nhận diện đối tượng hoặc giao dịch theo quy tắc của domain, có thể tồn tại lâu hơn một trace và được dùng trong hệ thống nghiệp vụ. Không dùng các loại ID này thay thế cho nhau: mỗi loại có vòng đời, phạm vi duy nhất, ý nghĩa và yêu cầu bảo mật riêng.

## 1. Phân biệt ba loại ID

| Định danh | Đại diện cho | Phạm vi | Vòng đời điển hình | Ví dụ |
|---|---|---|---|---|
| Trace ID | Một lần thực thi phân tán cần quan sát | Một trace xuyên qua nhiều process/service | Từ span gốc đến khi trace kết thúc | `4bf92f3577b34da6a3ce929d0e0e4736` |
| Span ID | Một thao tác hoặc đoạn công việc trong trace | Một span cụ thể trong trace | Từ lúc span bắt đầu đến lúc kết thúc | `00f067aa0ba902b7` |
| Business ID | Đối tượng/giao dịch theo domain | Theo mô hình dữ liệu nghiệp vụ | Có thể tồn tại qua nhiều request, trace và ngày/tháng | `order.id=ORD-84219` |

Trace ID và Span ID thuộc mô hình tracing của OpenTelemetry. Business ID thuộc hợp đồng dữ liệu của ứng dụng. Ví dụ một đơn hàng có thể được tạo trong trace T1, cập nhật ở trace T2, thanh toán ở trace T3 và giao hàng ở trace T4; `order.id` vẫn chỉ cùng đơn hàng trong khi Trace ID thay đổi theo từng lần thực thi được quan sát.

```mermaid
flowchart TD
    O[Đơn hàng ORD-84219] --> T1[Trace T1: tạo đơn]
    O --> T2[Trace T2: thanh toán]
    O --> T3[Trace T3: giao hàng]
    T1 --> S11[Span: POST /orders]
    T1 --> S12[Span: INSERT order]
    T2 --> S21[Span: POST /payments]
    T2 --> S22[Span: authorize payment]
    T3 --> S31[Span: dispatch shipment]
```

Một business ID có thể liên kết nhiều trace. Ngược lại, một trace có thể chứa nhiều business ID nếu một request xử lý nhiều đơn hàng, nhiều payment hoặc nhiều đối tượng liên quan.

## 2. Trace ID là gì?

Trace ID định danh một trace, tức tập hợp các spans có liên quan về mặt nhân quả trong một luồng xử lý. Theo W3C Trace Context, Trace ID có độ dài 16 byte, thường biểu diễn thành 32 ký tự hexadecimal viết thường. Giá trị toàn số 0 là không hợp lệ.

Trace ID được tạo khi bắt đầu một trace mới, thường tại root span. Các service downstream tiếp tục dùng cùng Trace ID khi extract context từ request hoặc message. Vì thế, khi xem trace trong backend, Trace ID là khóa để truy vấn toàn bộ spans thuộc trace đó.

Trace ID không phải:

- ID của một user, order, payment hay session.
- Khóa chính của bản ghi database.
- Token xác thực hoặc bằng chứng người gửi được tin cậy.
- Bảo đảm rằng trace sẽ được lưu trong backend; sampling hoặc export failure có thể làm trace không xuất hiện đầy đủ.

Trace ID thường có tính ngẫu nhiên và xác suất va chạm thấp, nhưng không nên dùng nó làm định danh nghiệp vụ cần tồn tại lâu dài hoặc làm cơ chế bảo mật.

## 3. Span ID là gì?

Span ID định danh một span cụ thể. Theo W3C Trace Context, Span ID có độ dài 8 byte, thường biểu diễn thành 16 ký tự hexadecimal viết thường; giá trị toàn số 0 không hợp lệ.

Một trace thường có nhiều spans:

- Server span đại diện cho request đi vào một service.
- Client span đại diện cho lời gọi đi ra service khác.
- Internal span đại diện cho một thao tác nội bộ đáng quan sát.
- Producer/consumer spans đại diện cho thao tác gửi/nhận message.

Mỗi span trong cùng trace có Span ID riêng. Span con lưu quan hệ với span cha thông qua parent span ID. Span ID giúp trả lời câu hỏi “thao tác nào chậm hoặc lỗi?” trong khi Trace ID trả lời “những thao tác nào thuộc cùng một luồng?”

Span ID không được dùng làm ID của order hay transaction. Một business operation có thể tạo nhiều spans; một span cũng có thể xử lý nhiều business entities.

## 4. Quan hệ cha/con giữa các spans

Giả sử một request đi qua `checkout-api`, gọi `payment-api`, rồi truy vấn database. Trace có thể gồm:

| Service | Span | Trace ID | Span ID | Parent Span ID |
|---|---|---|---|---|
| `checkout-api` | `POST /orders` | T | A1 | Không có (root) |
| `checkout-api` | `POST payment-api` | T | A2 | A1 |
| `payment-api` | `POST /payments` | T | B1 | A2 |
| `payment-api` | `SELECT payment` | T | B2 | B1 |

Trace ID T không đổi trong trace; Span ID đổi theo từng thao tác. Parent Span ID cho biết thao tác nào đã tạo ngữ cảnh cho thao tác tiếp theo.

```mermaid
flowchart TD
    A[checkout-api<br/>POST /orders<br/>Trace T, Span A1] --> B[checkout-api<br/>HTTP client<br/>Trace T, Span A2]
    B --> C[payment-api<br/>POST /payments<br/>Trace T, Span B1]
    C --> D[payment-api<br/>JDBC SELECT<br/>Trace T, Span B2]
```

Nếu một service tự tạo span mới nhưng không dùng current context, trace có thể bị tách thành hai trace độc lập. Nếu đặt parent sai, trace vẫn có thể chứa đủ spans nhưng cây quan hệ không phản ánh đúng luồng thực thi.

## 5. Traceparent truyền Trace ID và Span ID qua HTTP

W3C Trace Context định nghĩa header `traceparent` để truyền ngữ cảnh tracing giữa các process. Dạng phổ biến:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Các phần lần lượt là:

| Phần | Ý nghĩa | Độ dài |
|---|---|---|
| `00` | Version của header | 2 ký tự hex |
| `4bf92f3577b34da6a3ce929d0e0e4736` | Trace ID | 32 ký tự hex |
| `00f067aa0ba902b7` | Parent ID của request outbound, chính là Span ID hiện tại ở phía gửi | 16 ký tự hex |
| `01` | Trace flags; bit sampled được biểu diễn trong byte này | 2 ký tự hex |

Khi `checkout-api` gửi request đến `payment-api`, propagator inject `traceparent` với Trace ID hiện tại và Span ID của client span `checkout-api`. `payment-api` extract header rồi tạo server span mới: Trace ID vẫn giữ nguyên, Span ID mới được sinh, parent span ID là Span ID được truyền từ phía gửi.

`tracestate` là header tùy chọn để mang thông tin vendor-specific theo W3C Trace Context. Nó không thay thế Trace ID hoặc Span ID. Baggage là một cơ chế context propagation riêng để truyền key-value do ứng dụng lựa chọn; không nên dùng baggage như kho chứa secret hoặc business object.

## 6. Business ID có ý nghĩa domain

Business ID là định danh mà hệ thống nghiệp vụ sử dụng để tìm hoặc cập nhật đối tượng. Ví dụ:

- `order.id`: đơn hàng.
- `payment.id`: giao dịch thanh toán.
- `shipment.id`: lô giao hàng.
- `customer.reference`: mã tham chiếu khách hàng đã được phê duyệt để quan sát.
- `request.id`: định danh request do gateway hoặc ứng dụng tạo.
- `correlation.id`: mã tương quan do tổ chức định nghĩa cho một workflow hoặc sự kiện.

Business ID có thể là UUID, số tăng dần, mã có prefix hoặc giá trị được cấp bởi hệ thống bên ngoài. Không có quy tắc độ dài chung như Trace ID/Span ID; semantics được định nghĩa bởi domain.

`request.id` và `correlation.id` cũng không tự động trở thành Trace ID. Một request có thể đi qua nhiều trace do retry, fan-out hoặc async continuation. Một correlation ID có thể liên kết nhiều request trong một workflow. Nếu hệ thống muốn dùng cùng một giá trị cho hai mục đích, cần quy định rõ contract và không làm mất khả năng phân biệt hai khái niệm.

## 7. Business ID nên xuất hiện ở đâu trong OpenTelemetry?

Khi được phép và thực sự hữu ích, business ID có thể được thêm thành span attributes hoặc log attributes. Nó cung cấp ngữ cảnh domain bên cạnh Trace ID/Span ID.

Ví dụ trong Java:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public void authorizeOrder(String orderId) {
    Span span = tracer.spanBuilder("payment.authorize")
            .setSpanKind(SpanKind.INTERNAL)
            .startSpan();

    try (Scope scope = span.makeCurrent()) {
        span.setAttribute("order.id", orderId);
        span.setAttribute("payment.operation", "authorize");
        performAuthorization(orderId);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        throw exception;
    } finally {
        span.end();
    }
}
```

Ở đây:

- `trace_id` và `span_id` đến từ SpanContext do OpenTelemetry quản lý.
- `order.id` là thuộc tính nghiệp vụ do ứng dụng thêm.
- `payment.operation` mô tả thao tác.
- Tên span `payment.authorize` mô tả loại operation, không chứa order ID động.

Tên attribute `order.id` trong ví dụ là thuộc tính do ứng dụng định nghĩa. Hãy dùng semantic conventions chính thức khi đã có convention tương ứng; không tự gán tên custom thành chuẩn OpenTelemetry.

## 8. Liên kết logs với Trace ID và Span ID

Logs thường cần hai lớp ngữ cảnh:

1. Trace ID/Span ID để chuyển từ log sang trace và xác định thao tác phát log.
2. Business ID để tìm log liên quan đến một order, payment hoặc workflow.

OpenTelemetry Logs Data Model có các trường riêng `TraceId`, `SpanId` và `TraceFlags`. Khi log được phát trong context của span hiện hành và logging integration giữ context đó, log record có thể được liên kết với span tương ứng.

Ví dụ dùng OpenTelemetry Logs API:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.logs.Logger;
import io.opentelemetry.api.logs.Severity;
import io.opentelemetry.context.Context;

logger.logRecordBuilder()
        .setContext(Context.current())
        .setSeverity(Severity.INFO)
        .setBody("Order authorization completed")
        .setAttribute(AttributeKey.stringKey("order.id"), orderId)
        .emit();
```

`setContext(Context.current())` gắn log record với context hiện hành để SDK có thể lấy trace/span context. `order.id` vẫn là business attribute riêng. Cấu hình logging bridge/appender và cách export Logs API phụ thuộc SDK/starter/agent đang sử dụng.

Nếu dùng JSON logs qua SLF4J/Logback, có thể đưa `trace_id`, `span_id` và `order.id` thành các trường riêng. Tránh chỉ ghép tất cả vào một chuỗi message nếu backend cần filter theo field. Kiểm tra MDC instrumentation hoặc appender thực tế có inject trace context không; không giả định mọi logging framework tự thêm các trường này.

## 9. Metrics nên dùng exemplar thay vì label chứa ID động

Metrics dùng để tổng hợp xu hướng và đo lường ở quy mô lớn. Nếu đưa Trace ID, Span ID, order ID, customer ID hoặc request ID vào metric attributes, mỗi giá trị có thể tạo thêm một time series. Cardinality tăng nhanh, làm tốn bộ nhớ, index và chi phí truy vấn.

Ví dụ metric phù hợp:

```text
http.server.request.duration{
  http.request.method="POST",
  http.route="/orders",
  http.response.status_code="500"
}
```

Ví dụ không phù hợp:

```text
http.server.request.duration{
  order.id="ORD-84219",
  trace_id="4bf92f3577b34da6a3ce929d0e0e4736",
  customer.id="C-10928"
}
```

Khi cần chuyển từ một điểm metric bất thường đến trace mẫu, **exemplar** có thể lưu liên kết đến trace/span context mà không biến Trace ID thành metric label thông thường. Việc thu thập và hiển thị exemplar phụ thuộc SDK, metric reader, exporter và backend. Exemplar không phải nơi lưu mọi request; nó là liên kết lấy mẫu để điều tra sâu.

## 10. Định danh trong xử lý bất đồng bộ và message broker

Khi service gửi message, cần truyền hai nhóm thông tin tách biệt:

- Trace context (`traceparent`, có thể kèm `tracestate`) để nối ngữ cảnh quan sát.
- Business ID như `order.id` để consumer biết message đang nói về đối tượng nghiệp vụ nào.

Ví dụ message headers/body:

```json
{
  "headers": {
    "traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
  },
  "body": {
    "event_type": "OrderCreated",
    "order_id": "ORD-84219"
  }
}
```

Consumer extract trace context và tạo span cho việc nhận/xử lý message. `order_id` vẫn được đọc theo schema nghiệp vụ và có thể được thêm vào span/log attributes nếu chính sách cho phép. Không thay `traceparent` bằng `order_id` trong message headers.

Với một message được xử lý sau thời gian dài, quan hệ trace có thể được biểu diễn bằng parent-child hoặc span link tùy mô hình nhân quả. Khi một consumer xử lý batch gồm nhiều messages thuộc nhiều traces, span links thường phù hợp hơn việc ép tất cả thành một parent duy nhất. Business ID giúp nhận biết entity; span link mô tả quan hệ giữa các hoạt động quan sát.

## 11. Correlation ID và Trace ID: khi nào cần cả hai?

Một số tổ chức đã có `correlation_id` từ trước khi triển khai distributed tracing. Không nhất thiết phải xóa bỏ nó. Hai loại ID có thể phục vụ các truy vấn khác nhau:

| Câu hỏi | ID phù hợp |
|---|---|
| Tất cả spans thuộc một lần thực thi phân tán? | Trace ID |
| Span nào là thao tác gọi payment service? | Span ID |
| Tìm mọi lần xử lý một đơn hàng trong nhiều ngày? | `order.id` |
| Tìm các request thuộc cùng workflow do hệ thống nghiệp vụ định nghĩa? | `correlation.id` |
| Tìm một lần request qua gateway khi trace chưa được export? | `request.id` nếu contract hệ thống cung cấp |

Nếu `correlation.id` thực chất chỉ sao chép Trace ID, điều đó có thể gây trùng nghĩa và khiến người vận hành không biết field nào là nguồn chuẩn. Hãy ghi rõ mục đích của từng field trong schema log, event và API.

## 12. Không dùng ID nghiệp vụ làm tên span

Span name nên mô tả loại thao tác và giữ tính ổn định, ví dụ:

- `POST /orders`
- `payment.authorize`
- `inventory.reserve`
- `SELECT orders`

Tránh tên như `payment.authorize.ORD-84219` hoặc `order.process.C-10928`. Tên span động làm khó nhóm trace và tăng số lượng tên khác nhau trong giao diện backend. Hãy giữ operation name ổn định và đưa ID cần thiết vào attribute được kiểm soát.

Không đưa ID cá nhân hoặc ID nghiệp vụ vào metric label chỉ để tìm một giao dịch. Dùng logs/traces cho điều tra theo từng đối tượng; metrics nên giữ dimensions có tập giá trị nhỏ.

## 13. Quy tắc bảo mật và quyền riêng tư

Trace ID và Span ID thường là định danh kỹ thuật ngẫu nhiên, nhưng vẫn có thể được dùng để liên kết hoạt động. Business ID có thể trực tiếp tiết lộ thông tin cá nhân hoặc cho phép truy cập dữ liệu nếu bị lộ. Cần áp dụng chính sách phù hợp:

- Không dùng Trace ID/Span ID như credential hoặc authorization token.
- Không ghi password, access token, session cookie hoặc secret vào attributes.
- Đánh giá xem `customer.id`, email, phone hoặc account reference có được phép lưu trong telemetry không.
- Nếu cần liên kết khách hàng, cân nhắc mã giả danh theo policy; hash không tự động biến dữ liệu thành vô danh.
- Giới hạn quyền truy cập backend traces/logs và đặt retention theo mục đích.
- Không đưa business ID vào baggage nếu không cần truyền xuyên service.
- Không gửi ID có thể đoán được đến bên ngoài nếu không có kiểm soát và mục đích rõ.

Trace ID không phải bí mật, nhưng cũng không nên dùng như một giá trị công khai tùy tiện trong URL hoặc tài liệu chia sẻ rộng nếu trace backend có thông tin nhạy cảm. Người có Trace ID có thể truy vấn được dữ liệu nếu hệ thống backend không kiểm soát quyền truy cập đúng cách.

## 14. Kiểm tra liên kết giữa logs, traces và business data

Một quy trình điều tra tốt có thể đi theo hai hướng:

**Từ trace đến nghiệp vụ:**

1. Tìm Trace ID từ request, alert hoặc log.
2. Mở trace và xác định span lỗi/chậm bằng Span ID.
3. Xem các span attributes đã được phép như `order.id` hoặc `payment.id`.
4. Dùng business ID để truy vấn audit/event/database theo quyền truy cập.

**Từ business entity đến trace:**

1. Tìm `order.id` trong logs hoặc audit events.
2. Lấy Trace ID từ log record đã được correlate.
3. Mở trace để xem request và downstream calls.
4. Dùng Span ID để xác định thao tác cụ thể gây lỗi.

Trace sampling, retention và export failures có thể khiến không tìm thấy trace dù log có business ID. Vì vậy, business audit trail quan trọng không nên chỉ phụ thuộc vào trace backend; dùng hệ thống audit/nghiệp vụ có durability phù hợp.

## 15. Ví dụ end-to-end: một đơn hàng qua ba dịch vụ

Giả sử khách hàng tạo đơn hàng `ORD-84219`:

1. `checkout-api` nhận `POST /orders`, tạo root/server span với Trace ID T và Span ID A1.
2. Ứng dụng tạo `order.id=ORD-84219` trong span attributes/log context.
3. `checkout-api` gọi `payment-api`; client span A2 dùng Trace ID T, parent A1.
4. `payment-api` extract `traceparent`, tạo server span B1 với Trace ID T, parent A2.
5. `payment-api` tạo span nội bộ B2 để authorize; business ID vẫn là `ORD-84219` hoặc `payment.id` nếu đã được cấp.
6. `checkout-api` publish `OrderCreated`, inject trace context vào message header và đặt `order_id` trong payload theo schema.
7. `fulfillment-worker` extract trace context hoặc tạo span liên kết, xử lý message và ghi `order.id` vào log/trace attributes theo policy.
8. Logs mang Trace ID/Span ID tương ứng với span hiện hành và business ID để tìm mọi lần xử lý đơn hàng.

```mermaid
sequenceDiagram
    participant C as Client
    participant O as checkout-api
    participant P as payment-api
    participant K as Message broker
    participant F as fulfillment-worker
    C->>O: POST /orders
    Note over O: Trace T / Span A1<br/>order.id=ORD-84219
    O->>P: POST /payments + traceparent(parent=A2)
    Note over P: Trace T / Span B1<br/>payment.id=PAY-551
    P-->>O: Payment authorized
    O->>K: OrderCreated + trace context + order_id
    K->>F: Deliver message
    Note over F: Continue/link trace context<br/>order.id=ORD-84219
```

Ở ví dụ này, Trace ID phục vụ điều tra một lần thực thi phân tán; Span ID xác định từng thao tác; `order.id` và `payment.id` liên kết hoạt động với entity nghiệp vụ. Không loại nào thay thế loại còn lại.

## 16. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng order ID làm Trace ID | Một đơn hàng qua nhiều request có thể tạo trace sai hoặc gộp không đúng | Để tracing SDK sinh Trace ID; ghi `order.id` thành attribute |
| Dùng Trace ID làm khóa chính database | ID quan sát bị phụ thuộc sampling/trace lifecycle và không đại diện entity | Dùng business primary key riêng |
| Dùng Span ID để tìm toàn bộ request | Chỉ tìm được một thao tác, bỏ sót spans cùng trace | Dùng Trace ID để mở toàn bộ trace |
| Mỗi service tạo Trace ID mới | Distributed trace bị tách | Propagate `traceparent` và extract context đúng cách |
| Dùng correlation ID như Trace ID mà không định nghĩa contract | Nhầm lẫn giữa workflow và một lần thực thi | Đặt tên field rõ và ghi mục đích từng ID |
| Đưa ID vào span name | Tên span có cardinality cao và khó nhóm | Dùng operation name ổn định, đặt ID ở attribute khi được phép |
| Đưa trace/business IDs vào metric labels | Cardinality bùng nổ và tăng chi phí | Dùng exemplar và logs/traces để điều tra chi tiết |
| Log business ID nhưng không có trace context | Khó chuyển từ log đến trace | Gắn current context vào log record và xác minh logging integration |
| Dùng business ID làm baggage | Truyền dữ liệu rộng hơn phạm vi cần thiết | Chỉ truyền baggage tối thiểu, không chứa PII/secret |
| Coi Trace ID là bằng chứng xác thực | Có thể dẫn đến lỗ hổng authorization | Dùng authentication/authorization độc lập |

## Checklist thiết kế correlation

- [ ] Dùng Trace ID để nhóm spans của một distributed trace.
- [ ] Dùng Span ID để xác định từng thao tác và quan hệ cha/con.
- [ ] Dùng business ID để nhận diện entity/giao dịch theo domain.
- [ ] Propagate `traceparent` qua HTTP và message headers.
- [ ] Giữ business ID trong payload/schema nghiệp vụ và chỉ thêm vào telemetry khi cần, được phép.
- [ ] Đặt tên span ổn định; không nhúng ID động vào span name.
- [ ] Liên kết logs với current trace/span context và giữ business ID thành field riêng.
- [ ] Dùng exemplar thay vì Trace ID/Span ID làm metric dimensions.
- [ ] Dùng span links khi quan hệ async/batch không phù hợp parent-child đơn giản.
- [ ] Không dùng trace context như credential hoặc thay thế authorization.
- [ ] Kiểm soát PII, baggage, retention và quyền truy cập telemetry.
- [ ] Duy trì audit trail nghiệp vụ độc lập nếu cần lịch sử đầy đủ qua sampling hoặc outage.

Trace ID trả lời “đây là trace nào”, Span ID trả lời “đây là thao tác nào trong trace”, còn business ID trả lời “đối tượng nghiệp vụ nào đang được xử lý”. Khi giữ ba vai trò tách biệt, ứng dụng Java/Spring Boot có thể nối logs với traces, truy vấn workflow theo business entity và phân tích metrics mà không làm sai semantics hoặc tạo cardinality không cần thiết.
