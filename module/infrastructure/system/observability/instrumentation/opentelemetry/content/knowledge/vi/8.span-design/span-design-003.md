# Đặt tên ổn định thay vì đưa giá trị thay đổi vào tên

Tên span nên mô tả loại operation đang diễn ra, không mô tả một lần thực thi riêng lẻ. Một tên như `order.load` hoặc `GET /orders/{orderId}` có thể đại diện cho hàng nghìn request; tên như `GET /orders/94821` lại thay đổi theo từng request. Tên ổn định giúp backend nhóm các operation cùng loại, so sánh thời gian xử lý và nhận ra xu hướng lỗi.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, thiết kế span cần giúp người vận hành theo dõi request xuyên các dịch vụ Java/Spring Boot. Bài này tập trung vào cách chọn tên span có ý nghĩa và ổn định, cách dùng route template và Semantic Conventions, chuyển ngữ cảnh thay đổi sang attributes khi cần, và kiểm tra chất lượng tên span trong hệ thống thực tế.

## 1. Tên span đại diện cho operation

Span name là nhãn ngắn mô tả hoạt động được span đo lường. Nó giúp người đọc nhận ra span đang đại diện cho bước nào trong trace và giúp backend nhóm các span cùng loại.

Tên tốt thường có các đặc điểm:

- Mô tả operation bằng từ ngữ ngắn, dễ hiểu.
- Giữ nguyên giữa các request thực hiện cùng một loại operation.
- Không chứa giá trị chỉ có ở một request hoặc một thực thể cụ thể.
- Phù hợp với Semantic Conventions nếu span đại diện cho giao thức hoặc thư viện đã có quy ước.
- Có cấu trúc nhất quán giữa các service và các lần phát hành.

Ví dụ trong một hệ thống thương mại điện tử:

| Operation | Tên span ổn định |
|---|---|
| Kiểm tra đơn hàng | `order.validate` |
| Tải thông tin đơn hàng | `order.load` |
| Giữ hàng trong kho | `inventory.reserve` |
| Xác thực thanh toán | `payment.authorize` |
| Gọi API lấy hồ sơ | `GET /customers/{customerId}` |

Tên span không phải nơi lưu toàn bộ ngữ cảnh. Nếu người vận hành cần biết đơn hàng nào được xử lý, có thể cân nhắc một attribute riêng như `order.id` theo chính sách dữ liệu và cardinality của hệ thống. Không nối ID đó vào span name.

## 2. Vì sao không đưa giá trị thay đổi vào tên?

Giả sử một service nhận request tải đơn hàng. Nếu tên span chứa ID đơn hàng, backend sẽ nhìn thấy nhiều tên khác nhau cho cùng một operation:

```text
order.load.10001
order.load.10002
order.load.10003
order.load.10004
```

Các tên này không cung cấp thêm loại operation mới; chúng chỉ tách cùng một operation thành nhiều nhóm nhỏ. Điều đó làm truy vấn khó hơn, giảm khả năng tổng hợp latency và khiến danh sách operation trong giao diện quan sát trở nên nhiễu.

```mermaid
flowchart TD
    A[Many requests] --> B{Dynamic value in span name?}
    B -->|Yes| C[Many distinct span names]
    C --> D[Fragmented grouping and queries]
    B -->|No| E[One stable operation name]
    E --> F[Group latency and errors]
    E --> G[Compare behavior over time]
```

Các giá trị không nên đưa vào tên span thường gồm:

- ID đơn hàng, người dùng, khách hàng, phiên hoặc tenant.
- UUID, request ID, trace ID hoặc correlation ID.
- URL thực có path parameter, query string hoặc giá trị tìm kiếm.
- Email, username, tên người dùng hoặc dữ liệu nhập từ request.
- Timestamp, số thứ tự, random token hoặc giá trị tăng theo từng lần gọi.
- Nội dung exception, câu SQL có literal hoặc payload.

Tên động còn có thể vô tình làm lộ dữ liệu nhạy cảm trong danh sách operation, dashboard, alert hoặc kết quả truy vấn. Vì tên span thường được hiển thị rộng rãi và dùng để nhóm, hãy coi nó là metadata cần ổn định và an toàn.

## 3. Đưa giá trị thay đổi vào attributes khi thật sự cần

Attributes mô tả ngữ cảnh của một span cụ thể. Chúng phù hợp hơn tên span để biểu diễn các giá trị thay đổi giữa những lần thực thi.

Ví dụ, thay vì tạo tên `order.load.10001`, dùng tên `order.load` và thêm attribute:

```java
Span span = tracer.spanBuilder("order.load")
    .setAttribute("order.id", orderId)
    .setAttribute("order.source", "checkout")
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    return orderRepository.load(orderId);
} finally {
    span.end();
}
```

Tên span mô tả operation; `order.id` mô tả thực thể liên quan đến lần thực thi đó. Tuy vậy, attributes không phải nơi để đưa mọi dữ liệu động vào một cách không giới hạn. Attribute có cardinality cao vẫn có thể làm tăng kích thước telemetry, chi phí lưu trữ và độ phức tạp truy vấn. Chỉ giữ ID khi có nhu cầu điều tra cụ thể, có kiểm soát quyền truy cập và thời hạn lưu.

Nên ưu tiên các thuộc tính có tập giá trị hữu hạn như `order.source`, `payment.method`, `outcome` hoặc `retry.reason` nếu chúng hỗ trợ câu hỏi vận hành. Tránh đưa email, token, số thẻ, request body hoặc dữ liệu cá nhân vào span attributes.

## 4. Dùng route template cho HTTP spans

HTTP server span nên dùng route template thay vì URL thực tế. Route template đại diện cho cấu trúc endpoint và giữ nguyên khi giá trị path parameter thay đổi.

| URL thực tế | Route template | Span name có thể dùng |
|---|---|---|
| `/orders/10001` | `/orders/{orderId}` | `GET /orders/{orderId}` |
| `/orders/10002` | `/orders/{orderId}` | `GET /orders/{orderId}` |
| `/customers/42/profile` | `/customers/{customerId}/profile` | `GET /customers/{customerId}/profile` |
| `/search?q=keyboard` | `/search` | `GET /search` |

Theo HTTP Semantic Conventions, server span name thường kết hợp HTTP method với route đã chuẩn hóa khi route có sẵn. Attribute `http.route` cũng dùng route template. Nếu framework chưa xác định được route, hãy dùng tên fallback ổn định và tránh thay bằng raw path có ID.

Trong Spring MVC, instrumentation tương thích thường có thể lấy route template từ mapping của controller. Ví dụ:

```java
@RestController
@RequestMapping("/orders")
class OrderController {
    @GetMapping("/{orderId}")
    OrderResponse getOrder(@PathVariable String orderId) {
        return orderService.get(orderId);
    }
}
```

Instrumentation HTTP tự động thường tạo server span và gắn các thuộc tính HTTP chuẩn. Không cần tự tạo một server span khác chỉ để đặt tên. Nếu cần span nghiệp vụ, tạo span con với tên ổn định như `order.load`.

Không dùng raw URL hoặc query string làm span name. Query string có thể chứa từ khóa tìm kiếm, token hoặc thông tin cá nhân. Nếu một giá trị query thực sự cần thiết cho chẩn đoán, đánh giá riêng mức nhạy cảm và cardinality trước khi đưa vào attribute.

## 5. Tuân theo Semantic Conventions

Semantic Conventions chuẩn hóa tên span và attributes cho các công nghệ phổ biến. Khi instrumentation đã cung cấp span theo convention, nên giữ cách đặt tên đó để dữ liệu giữa nhiều dịch vụ có thể được so sánh.

Một số ví dụ về tên operation ổn định:

| Loại span | Cách đặt tên |
|---|---|
| HTTP server | HTTP method + route template, ví dụ `GET /orders/{orderId}` |
| HTTP client | HTTP method + đích/route phù hợp với convention và thông tin có sẵn |
| Database | Tên operation hoặc dạng truy vấn ổn định theo convention của database |
| RPC | Tên service/method ổn định, ví dụ `inventory.v1.Inventory/Reserve` |
| Messaging | Tên operation gửi/nhận cùng destination ổn định theo convention |
| Nghiệp vụ nội bộ | Tên operation có namespace, ví dụ `payment.authorize` |

Không tự tạo một kiểu tên riêng cho HTTP hoặc database nếu instrumentation đang dùng đã tuân theo convention. Trước khi đổi tên span tự động, kiểm tra phiên bản instrumentation và quy ước tương ứng để tránh làm dữ liệu giữa các service mất nhất quán.

## 6. Quy tắc đặt tên cho span nghiệp vụ

Với span do ứng dụng tự tạo, có thể dùng cấu trúc ngắn theo miền nghiệp vụ và động từ operation:

```text
<domain>.<operation>
```

Ví dụ:

```text
order.validate
order.calculate-total
inventory.reserve
inventory.release
payment.authorize
payment.refund
shipment.create-label
```

Nên chọn một quy ước xuyên suốt codebase:

1. Dùng tên miền nghiệp vụ hoặc thành phần làm tiền tố.
2. Dùng động từ thể hiện operation.
3. Giữ chữ thường và dấu phân cách nhất quán.
4. Không thêm ID, timestamp, tên người dùng hoặc dữ liệu đầu vào.
5. Không đưa kết quả thành công/thất bại vào tên; dùng status hoặc attribute như `outcome` khi cần.
6. Không đưa số lần retry vào tên; ghi bằng event hoặc attribute có tập giá trị phù hợp.

Tên `payment.authorize` vẫn giữ nguyên dù lần gọi thành công, bị từ chối hay timeout. Kết quả của từng lần thực thi được thể hiện qua status, exception event và các attributes phù hợp.

## 7. Ví dụ Java/Spring Boot: tên ổn định và thuộc tính riêng

Ví dụ dưới đây tạo span nghiệp vụ cho bước xác thực thanh toán. Tên span luôn là `payment.authorize`; phương thức thanh toán và kết quả được ghi ở attributes:

```java
@Service
class PaymentService {
    private final Tracer tracer;
    private final PaymentGateway gateway;

    PaymentService(OpenTelemetry openTelemetry, PaymentGateway gateway) {
        this.tracer = openTelemetry.getTracer("com.example.payment");
        this.gateway = gateway;
    }

    PaymentResult authorize(PaymentCommand command) {
        Span span = tracer.spanBuilder("payment.authorize")
            .setAttribute("payment.method", command.method())
            .startSpan();

        try (Scope scope = span.makeCurrent()) {
            PaymentResult result = gateway.authorize(command);
            span.setAttribute("payment.outcome", result.outcome());
            return result;
        } catch (PaymentGatewayException error) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR, "Payment authorization failed");
            throw error;
        } finally {
            span.end();
        }
    }
}
```

Constructor nhận `OpenTelemetry` instance dùng chung do Spring Boot starter hoặc cấu hình SDK cung cấp. Không tạo provider mới trong service. Nếu `PaymentGateway` đã được HTTP client instrumentation tạo span, span `payment.authorize` đóng vai trò operation nghiệp vụ cấp cao hơn.

Nếu cần lưu mã tham chiếu giao dịch để điều tra, chỉ thêm attribute sau khi đánh giá chính sách dữ liệu và cardinality. Không đưa số thẻ, access token hoặc dữ liệu thanh toán nhạy cảm vào span name hay attributes.

## 8. Đặt tên span khi chưa biết đầy đủ thông tin lúc bắt đầu

Đôi khi instrumentation chỉ biết operation cụ thể sau khi thực thi một phần. Có thể bắt đầu với tên ổn định, sau đó cập nhật tên nếu cần để làm rõ loại operation, miễn là tên cuối cùng vẫn là template có cardinality thấp.

Ví dụ, một worker xử lý nhiều loại tác vụ đã biết từ message type:

```java
Span span = tracer.spanBuilder("job.process").startSpan();
try (Scope scope = span.makeCurrent()) {
    span.setAttribute("job.type", job.type());
    process(job);
} finally {
    span.end();
}
```

Ở đây `job.process` là tên chung; `job.type` là thuộc tính phân loại. Nếu chỉ có một số ít loại job được định nghĩa ổn định, có thể cân nhắc các tên riêng như `job.reconcile` hoặc `job.cleanup`. Không dùng tên lấy trực tiếp từ nội dung message hoặc dữ liệu do người dùng kiểm soát.

API `Span.updateName(...)` tồn tại trong OpenTelemetry Tracing API để cập nhật tên span đang mở. Tuy nhiên, cập nhật này không nên được dùng để gắn ID hoặc dữ liệu động vào tên. Nếu cần thay đổi tên, giá trị mới vẫn phải đại diện cho operation ổn định và có thể nhóm.

## 9. Tên span, attributes và metric cardinality

Tên span và metric attributes có vai trò khác nhau. Tên span giúp nhận diện operation; metric attributes phân chia measurements thành các chuỗi thời gian. Backend tracing có thể lập chỉ mục span name để nhóm và truy vấn, trong khi metric backend đặc biệt nhạy với số lượng tổ hợp attributes.

| Dữ liệu | Nên chứa | Tránh chứa |
|---|---|---|
| Span name | Tên operation/route template ổn định | ID, URL thực, query, timestamp, dữ liệu nhập |
| Span attributes | Ngữ cảnh cần cho điều tra, đã được kiểm soát | Secret, PII, payload; ID không cần thiết |
| Metric attributes | Dimension có tập giá trị nhỏ | User ID, order ID, request ID, URL động |
| Log body | Sự kiện dễ hiểu và thông tin cần thiết | Token, password, payload nhạy cảm |

Chuyển ID từ tên span sang attribute giúp giữ tên ổn định, nhưng không tự động làm attribute đó an toàn hoặc miễn phí. Cần xem xét số lượng giá trị khác nhau, tần suất truy vấn, quyền truy cập và thời hạn lưu. Với metric, ưu tiên dimension có tập giá trị hữu hạn; với traces, chỉ giữ ID khi có lý do điều tra rõ ràng.

## 10. Kiểm tra chất lượng tên span

Có thể rà soát tên span qua một tập request đại diện và dữ liệu nhận được ở backend:

1. Gửi nhiều request cùng route nhưng khác ID và query parameter.
2. Xác nhận các request cùng operation có cùng span name.
3. Kiểm tra route template không chứa path parameter thực.
4. Tìm tên span có UUID, số dài, email, timestamp hoặc query string.
5. So sánh tên span giữa các replica và các phiên bản release.
6. Xác nhận attributes cần thiết được gắn ở vị trí phù hợp và không chứa secret/PII.
7. Kiểm tra dashboard có thể nhóm latency, error rate và throughput theo operation.

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Có hàng nghìn tên span gần giống nhau | ID hoặc path parameter được nối vào tên | Thay bằng operation name hoặc route template |
| Tên span chứa query string | Dùng raw URL làm tên | Dùng method + route template |
| Tên span đổi sau mỗi release dù operation không đổi | Gắn build number hoặc version vào tên | Đưa version vào Resource `service.version` |
| Không phân biệt được bước nghiệp vụ | Tất cả span đều có tên chung như `process` | Dùng namespace và động từ ổn định |
| Dashboard khó nhóm kết quả | Nhiều cách viết tên cho cùng operation | Thống nhất quy ước và cập nhật instrumentation |
| Tên span làm lộ dữ liệu | Chèn input hoặc thông tin nhận dạng vào tên | Xóa dữ liệu nhạy cảm và kiểm tra pipeline lưu trữ |

## 11. Quy trình áp dụng trong module

Khi thiết kế span cho ứng dụng Java/Spring Boot:

1. Liệt kê các operation có ý nghĩa trong luồng request, chẳng hạn `order.validate`, `inventory.reserve` và `payment.authorize`.
2. Với HTTP/RPC/database/messaging, kiểm tra Semantic Conventions và instrumentation tự động đang sử dụng.
3. Chọn tên ổn định, không phụ thuộc ID hoặc dữ liệu của từng request.
4. Dùng route template thay cho raw URL trong HTTP server spans.
5. Chuyển ngữ cảnh thay đổi cần thiết sang attributes có kiểm soát.
6. Đánh giá cardinality, quyền truy cập và dữ liệu nhạy cảm trước khi xuất.
7. Kiểm tra nhiều request có giá trị đầu vào khác nhau để xác nhận tên span vẫn ổn định.
8. Dùng cùng quy ước giữa các service để trace và dashboard dễ đọc.

## 12. Những điểm cần ghi nhớ

- Span name đại diện cho loại operation, không phải một lần thực thi cụ thể.
- Không đưa ID, UUID, raw URL, query string, timestamp hoặc dữ liệu người dùng vào tên.
- Dùng route template và Semantic Conventions cho HTTP, RPC, database và messaging spans.
- Dùng attributes cho ngữ cảnh thay đổi khi thật sự cần, đồng thời kiểm soát cardinality và dữ liệu nhạy cảm.
- Giữ tên nghiệp vụ ngắn, ổn định và nhất quán giữa các service.
- Đưa phiên bản ứng dụng vào Resource `service.version`, không nối build number vào span name.
- Kiểm tra nhiều request khác nhau để xác nhận cùng operation vẫn có cùng tên span.
