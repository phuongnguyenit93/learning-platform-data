# Tránh đưa mã yêu cầu hoặc mã người dùng vào nhãn số đo

Trong hệ thống Java/Spring Boot được instrument bằng OpenTelemetry, traces, metrics và logs bổ sung thông tin cho nhau. Metrics cho biết xu hướng tổng thể như số request, tỷ lệ lỗi và thời gian xử lý; traces mô tả đường đi của từng request qua nhiều service; logs ghi lại sự kiện chi tiết trong lúc xử lý. Để liên kết ba tín hiệu, cần dùng chung Resource identity và trace context, đồng thời chọn đúng nơi lưu các mã có tính duy nhất như request ID, trace ID và user ID.

Không đưa mã request hoặc mã người dùng vào metric attributes (thường được gọi là labels hoặc dimensions ở backend). Mỗi giá trị duy nhất có thể tạo một time series mới, làm tăng cardinality, bộ nhớ, chi phí ingest và độ khó truy vấn. Hãy giữ metric dimensions ở tập giá trị hữu hạn; đặt mã cần tra cứu vào structured logs hoặc span attributes có kiểm soát, rồi dùng trace ID, span ID và exemplars để chuyển từ metric tổng hợp sang trace cụ thể.

## 1. Ba tín hiệu trả lời ba câu hỏi khác nhau

Một hệ thống observability thường cần trả lời:

- **Metrics:** Dịch vụ có đang chậm hoặc lỗi trên diện rộng không?
- **Traces:** Request cụ thể đi qua những service nào và chậm ở span nào?
- **Logs:** Trong lúc request đó chạy, ứng dụng đã ghi nhận sự kiện hoặc lỗi gì?

Ví dụ, dashboard cho thấy p95 latency của `GET /orders/{orderId}` tăng. Metric giúp xác định vấn đề có ảnh hưởng nhiều request hay không. Trace exemplar có thể dẫn tới một trace đại diện có database span chậm. Logs được gắn `trace_id` và `span_id` giúp tìm thông báo lỗi tương ứng.

```mermaid
flowchart TD
    A[Spring Boot request] --> B[Metrics: tổng hợp số lượng và latency]
    A --> C[Trace: span theo từng request]
    A --> D[Logs: sự kiện có ngữ cảnh]
    B -->|Exemplar / trace ID| C
    C -->|trace_id và span_id| D
    D -->|request.id khi cần tra cứu| C
```

Mỗi tín hiệu giữ một mức chi tiết khác nhau. Metrics tổng hợp trên một tập request; traces và logs có thể giữ chi tiết của từng request theo sampling và retention policy. Đưa ID duy nhất vào metric dimension làm mất lợi ích tổng hợp của metrics và biến metric store thành nơi lưu event theo từng request.

## 2. Metric attribute tạo ra time series như thế nào?

Trong OpenTelemetry, một metric data point có tên metric, Resource, attributes, timestamp, value và các thông tin aggregation liên quan. Backend thường xác định một time series bằng tên metric cùng tập dimensions/labels và các thuộc tính Resource được đưa vào định danh series.

Ví dụ một custom request counter có thể có các dimensions:

```text
app.http.server.request.count{
  service.name="order-service",
  http.request.method="GET",
  http.route="/orders/{orderId}",
  http.response.status_code="200",
  deployment.environment.name="production"
}
```

Tất cả request GET tới route `/orders/{orderId}` trả mã 200 trong cùng service/environment có thể được cộng dồn vào cùng một chuỗi thời gian, thay vì tạo một chuỗi riêng cho từng order hoặc từng người dùng.

Nếu thêm `request.id` vào attributes, mỗi request thường có giá trị khác nhau:

```text
app.http.server.request.count{request.id="req-a1"}
app.http.server.request.count{request.id="req-b2"}
app.http.server.request.count{request.id="req-c3"}
```

Metric không còn tổng hợp hiệu quả. Với hàng triệu request, hệ thống có thể tạo hàng triệu series ngắn hạn cho một metric.

## 3. Cardinality là gì?

Cardinality là số tổ hợp giá trị khác nhau của dimensions tạo ra các series riêng. Một metric có cardinality thấp khi các thuộc tính chỉ nhận một số lượng giá trị hữu hạn và được kiểm soát. Cardinality cao khi một hoặc nhiều thuộc tính có thể nhận rất nhiều giá trị khác nhau, đặc biệt là ID duy nhất.

Giả sử metric request có:

- 5 HTTP methods.
- 80 route templates.
- 6 status codes thường gặp.
- 3 deployment regions.

Số tổ hợp tối đa theo các chiều này là:

\[
5 \times 80 \times 6 \times 3 = 7.200
\]

Đây là cận trên lý thuyết; số tổ hợp thực tế có thể thấp hơn vì không phải mọi kết hợp đều xảy ra. Nếu thêm `request.id` với 100.000 giá trị trong cùng khoảng thời gian, cận trên tăng lên 720 triệu tổ hợp. Thêm `user.id` với hàng trăm nghìn hoặc hàng triệu giá trị còn làm số series tăng mạnh hơn.

Cardinality cao gây ra:

- Tăng số series cần lưu và index.
- Tăng RAM và CPU ở Collector, backend và query engine.
- Tăng chi phí ingest, lưu trữ và truy vấn.
- Tăng series churn khi mỗi request tạo series mới rồi series biến mất.
- Dashboard và alert khó tổng hợp vì mỗi series chỉ có ít điểm dữ liệu.
- Có thể chạm giới hạn cardinality của SDK, Collector hoặc backend và làm mất dữ liệu metric.

Metrics được thiết kế để tổng hợp theo chiều có ý nghĩa vận hành, không phải để lưu một bản ghi riêng cho mỗi request.

## 4. Vì sao request ID không phù hợp làm metric dimension?

Request ID thường được tạo mới cho mỗi request hoặc mỗi lần retry. Giá trị gần như duy nhất theo sự kiện, nên mỗi request có thể tạo một series mới nếu ID được dùng làm metric attribute.

Không nên tạo metric như sau:

```text
app.http.server.request.count{
  service.name="order-service",
  request.id="01J..."
}
```

Hãy dùng dimensions có tập giá trị hữu hạn như method, route template, status code và environment:

```text
app.http.server.request.count{
  service.name="order-service",
  http.request.method="GET",
  http.route="/orders/{orderId}",
  http.response.status_code="500"
}
```

Nếu cần tìm request cụ thể, ghi `request.id` trong structured log hoặc span attribute. Khi log/span có trace context, có thể tra cứu request ID rồi mở trace liên quan. Metric vẫn giữ khả năng tổng hợp theo route và kết quả.

## 5. Vì sao user ID không phù hợp làm metric dimension?

User ID thường có tập giá trị lớn và thay đổi theo thời gian. Một hệ thống có thể có hàng trăm nghìn hoặc hàng triệu người dùng; metric theo user ID tạo số series rất lớn ngay cả khi mỗi user chỉ phát sinh vài request.

Không nên dùng:

```text
checkout.failure.count{user.id="user-928374"}
```

Thay vào đó, dùng các nhóm nghiệp vụ có số lượng hữu hạn:

```text
checkout.failure.count{
  customer.tier="premium",
  payment.method="card",
  error.type="payment_declined"
}
```

Nếu cần điều tra một user cụ thể, có thể ghi định danh đã được chính sách dữ liệu cho phép vào log hoặc trace có kiểm soát quyền truy cập và thời gian lưu. Hash user ID không tự động giải quyết vấn đề: giá trị hash vẫn có cardinality gần như user ID ban đầu và có thể bị đối chiếu để tái nhận diện nếu miền giá trị dễ đoán.

## 6. Phân biệt low-cardinality và high-cardinality attributes

Một quy tắc thực tế là chỉ đưa vào metrics những thuộc tính có tập giá trị hữu hạn, được chuẩn hóa và có ích cho phân tích tổng hợp.

| Thuộc tính | Thường phù hợp với metrics? | Lý do |
|---|---|---|
| `http.request.method` | Có | Tập method hữu hạn |
| `http.route` | Có, nếu dùng route template | Tập route được kiểm soát theo ứng dụng |
| `http.response.status_code` | Có | Miền mã trạng thái hữu hạn |
| `deployment.environment.name` | Có | Tập môi trường nhỏ |
| `cloud.region` | Có | Tập region triển khai hữu hạn |
| `service.name` | Có | Định danh service được quản lý |
| `error.type` | Có điều kiện | Nên chuẩn hóa thành tập loại lỗi hữu hạn |
| `request.id` | Không | Gần như duy nhất theo request |
| `trace_id` | Không | Mỗi trace có định danh riêng |
| `span_id` | Không | Mỗi span có định danh riêng |
| `user.id` | Không | Tập giá trị lớn, có thể nhạy cảm |
| `session.id` | Không | Nhiều giá trị và thay đổi liên tục |
| `order.id` | Không | Định danh nghiệp vụ riêng từng đơn |
| Raw URL path/query string | Thường không | Có thể chứa ID, token hoặc giá trị tự do |
| Exception message | Không | Nội dung tự do, có thể chứa dữ liệu nhạy cảm |

Low-cardinality không chỉ có nghĩa “hiện tại ít giá trị”. Cần xem xét giá trị có bị mở rộng theo số user, request, order, session hoặc dữ liệu do client kiểm soát hay không. Một thuộc tính có 20 giá trị hôm nay nhưng không có giới hạn về thiết kế vẫn có thể trở thành high-cardinality trong tương lai.

## 7. Dùng route template thay cho raw URL

HTTP instrumentation cần phân biệt route template và đường dẫn thực tế. Route template mô tả cấu trúc endpoint; raw path có thể chứa order ID, user ID hoặc token.

Ví dụ:

| Request thực tế | Route template nên dùng cho metric |
|---|---|
| `/orders/10021` | `/orders/{orderId}` |
| `/orders/10022` | `/orders/{orderId}` |
| `/users/abc-123/profile` | `/users/{userId}/profile` |
| `/users/xyz-987/profile` | `/users/{userId}/profile` |
| `/search?q=alice@example.com` | `/search` |

Hai request tới hai order khác nhau vẫn thuộc cùng một route template. Khi framework cung cấp route template, dùng giá trị đó thay vì `request.getRequestURI()` hoặc URL đầy đủ. Không đưa query string vào metric attributes vì nó có thể chứa từ khóa tìm kiếm, email hoặc dữ liệu người dùng.

Nếu route template không được framework hoặc instrumentation cung cấp, hãy ánh xạ request về một tập route đã đăng ký. Không tự dùng raw path như fallback cho metrics.

## 8. Liên kết metrics với traces bằng exemplars

Exemplar cho phép một metric data point giữ tham chiếu tới một trace sample mà không biến trace ID thành dimension của time series. Backend metrics có thể hiển thị exemplar trên biểu đồ; người vận hành chọn exemplar để mở trace tương ứng.

```mermaid
flowchart LR
    A[Request được xử lý] --> B[Histogram ghi duration]
    A --> C[Active span có trace context]
    B --> D[Metric aggregation]
    C --> E[Exemplar chứa trace/span context]
    D --> F[Metrics backend]
    E --> F
    F -->|Chọn exemplar| G[Trace backend]
```

Exemplar là điểm tham chiếu lấy mẫu gắn với phép đo; nó không tạo một metric series cho từng trace. Cách này giữ metrics ở dạng tổng hợp nhưng vẫn cho phép đi từ một điểm dữ liệu tới trace đại diện.

Để dùng exemplars, cần kiểm tra:

- SDK/metric reader có cấu hình exemplar reservoir/filter phù hợp.
- Measurement được ghi trong context có active span khi muốn exemplar chứa trace context.
- OTLP exporter và Collector giữ lại exemplar khi chuyển tiếp metrics.
- Metrics backend và UI hỗ trợ lưu/hiển thị exemplars.
- Trace backend còn giữ trace được exemplar tham chiếu theo retention policy.

Không phải mọi measurement đều có exemplar và không phải mọi exemplar đều trỏ tới trace còn tồn tại. Sampling và retention của traces có thể khiến một số liên kết không mở được.

## 9. Giữ request ID trong logs và trace context

Request ID hữu ích khi điều tra một request cụ thể. Có thể ghi nó trong structured logs cùng với `trace_id`, `span_id`, service identity và route template.

Ví dụ log có cấu trúc:

```json
{
  "timestamp": "2026-12-05T09:30:00Z",
  "severity": "ERROR",
  "message": "Payment authorization failed",
  "service.name": "order-service",
  "request.id": "req-7f2a91",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "http.route": "/orders/{orderId}",
  "error.type": "payment_declined"
}
```

Trong OTel Logs data model, trace ID và span ID là trường trace context chuyên biệt của log record; ví dụ JSON trên biểu diễn dạng log đã được chuẩn hóa cho mục đích minh họa. Khi dùng Logback/Log4j, logging bridge hoặc Java Agent có thể đưa trace context vào MDC để formatter ghi vào log. Tên MDC key và định dạng output phụ thuộc integration/version.

`request.id` có thể được ghi như log attribute để tìm kiếm. Nếu request ID được nhận từ client, cần giới hạn độ dài, kiểm tra ký tự và không tin nó làm định danh bảo mật. Tránh ghi token, session secret hoặc dữ liệu nhạy cảm vào log.

## 10. Dùng span attributes cho thông tin theo từng request

Span mô tả một thao tác cụ thể, nên có thể chứa một số thuộc tính theo request để điều tra, trong phạm vi chính sách dữ liệu và kích thước telemetry cho phép.

Ví dụ:

```java
Span span = tracer.spanBuilder("order.authorize")
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    span.setAttribute("http.route", "/orders/{orderId}");
    span.setAttribute("request.id", requestId);
    span.setAttribute("customer.tier", customerTier);
    authorizeOrder(order);
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

Ví dụ chỉ minh họa vị trí đặt attributes; cần bảo đảm `tracer`, `requestId`, `customerTier` và `order` được cung cấp hợp lệ. Không ghi raw user ID hoặc dữ liệu cá nhân nếu không có mục đích, cơ sở xử lý và kiểm soát truy cập phù hợp. Nếu chỉ cần nhóm khách hàng, `customer.tier` thường hữu ích hơn một ID duy nhất.

Span attributes cũng có chi phí: chúng làm tăng kích thước telemetry, index và khả năng lộ dữ liệu. High-cardinality attributes có thể phù hợp cho trace search trong một số hệ thống nhưng cần được giới hạn, redaction và retention riêng; không nên sao chép tất cả attributes của span sang metric dimensions.

## 11. Micrometer Observation: low và high cardinality key-values

Spring Boot thường tích hợp Micrometer Observation để tạo observation cho HTTP, database và các thao tác ứng dụng. Observation phân biệt hai nhóm key-value:

- `lowCardinalityKeyValue`: dành cho thuộc tính có tập giá trị hữu hạn và có thể được đưa vào metrics cũng như traces tùy handler.
- `highCardinalityKeyValue`: dành cho thông tin chi tiết hơn, thường chỉ được đưa vào traces, không đưa vào metrics.

Ví dụ:

```java
Observation observation = Observation.createNotStarted(
        "order.authorize", observationRegistry)
    .lowCardinalityKeyValue("http.request.method", "POST")
    .lowCardinalityKeyValue("http.route", "/orders/{orderId}")
    .lowCardinalityKeyValue("outcome", "SUCCESS")
    .highCardinalityKeyValue("request.id", requestId)
    .start();

try (Observation.Scope scope = observation.openScope()) {
    authorizeOrder(order);
} catch (RuntimeException exception) {
    observation.error(exception);
    throw exception;
} finally {
    observation.stop();
}
```

Ví dụ cho thấy request ID được đặt ở nhóm high-cardinality, trong khi method, route và outcome được đặt ở nhóm low-cardinality. Việc high-cardinality key-value được xuất ở đâu còn phụ thuộc ObservationHandler và tracing bridge đang cấu hình; hãy xác minh handler thực tế. Không dùng high-cardinality key-value để thay thế chính sách bảo vệ dữ liệu nhạy cảm.

Nếu dùng Micrometer metrics trực tiếp, đừng gắn request ID vào `Counter`, `Timer` hoặc `DistributionSummary` tags. Tên hàm `tag()` không tự kiểm soát cardinality; trách nhiệm chọn tag vẫn thuộc về người viết instrumentation.

## 12. Ví dụ OpenTelemetry Metrics API với dimensions hữu hạn

Một custom Counter request có thể dùng method, route template và status code làm attributes. Tên `app.http.server.request.count` trong ví dụ là tên metric do ứng dụng định nghĩa; nếu dùng HTTP metrics theo semantic conventions, hãy dùng metric chuẩn của phiên bản conventions, chẳng hạn `http.server.request.duration` cho thời gian xử lý request.

```java
AttributeKey<String> methodKey =
    AttributeKey.stringKey("http.request.method");
AttributeKey<String> routeKey =
    AttributeKey.stringKey("http.route");
AttributeKey<Long> statusKey =
    AttributeKey.longKey("http.response.status_code");

LongCounter requestCounter = meter.counterBuilder(
        "app.http.server.request.count")
    .setUnit("{request}")
    .build();

Attributes dimensions = Attributes.of(
    methodKey, "POST",
    routeKey, "/orders/{orderId}",
    statusKey, 200L);

requestCounter.add(1, dimensions);
```

Không thêm các key như `request.id`, `user.id`, `order.id`, `trace_id` hoặc `session.id` vào `dimensions`. Nếu cần các ID đó, ghi chúng vào span/log theo chính sách đã chọn.

Khi viết metric instrumentation, hãy xác định schema attributes trước khi triển khai. Dùng cùng tên key, kiểu dữ liệu và tập giá trị giữa các service để dashboard có thể tổng hợp. Tránh tạo nhiều metric gần giống nhau chỉ để mã hóa ID hoặc thông tin request vào tên metric.

## 13. Resource attributes cũng cần được kiểm soát

Resource mô tả nguồn phát telemetry như service, process, host, container và deployment. Các thuộc tính thường dùng gồm:

- `service.name`
- `service.version`
- `service.namespace`
- `service.instance.id`
- `deployment.environment.name`
- `cloud.region`
- `k8s.namespace.name`
- `k8s.pod.name`

Resource attributes có thể được gắn với metric series ở backend. Vì vậy, không đặt `request.id`, `user.id`, `session.id` hoặc `order.id` vào Resource. Resource được tạo ở cấp service/process, không phải nơi lưu ngữ cảnh riêng của từng request.

`service.instance.id` và `k8s.pod.name` có thể làm số series tăng theo số instance/pod. Đây là chiều vận hành có ý nghĩa và thường được kiểm soát theo số replica, nhưng vẫn cần tính tới cardinality khi hệ thống scale lớn hoặc tạo Pod rất thường xuyên. Không biến mỗi request thành một Resource instance mới.

## 14. Chuẩn hóa error type thay vì dùng exception message

`error.type` có thể hữu ích cho metrics nếu được ánh xạ vào tập loại lỗi có giới hạn. Exception message thường chứa dữ liệu tự do như order ID, URL, SQL, email hoặc giá trị đầu vào, vì vậy không nên dùng làm metric attribute.

Ví dụ ánh xạ:

| Exception/đầu vào | Metric dimension được chuẩn hóa |
|---|---|
| `PaymentDeclinedException` | `payment_declined` |
| `InventoryUnavailableException` | `inventory_unavailable` |
| `DatabaseTimeoutException` | `database_timeout` |
| `IllegalArgumentException` do request không hợp lệ | `invalid_request` |

Tránh ghi `exception.message` vào metrics hoặc tạo một dimension từ nội dung lỗi. Nếu cần message để điều tra, ghi vào log/exception event có kiểm soát quyền truy cập và tránh chứa bí mật.

## 15. Giới hạn cardinality như một lớp bảo vệ bổ sung

Thiết kế dimensions hữu hạn là biện pháp chính. Có thể bổ sung giới hạn ở SDK, Micrometer registry, Collector hoặc backend để ngăn lỗi instrumentation làm cardinality tăng không kiểm soát.

Các lớp bảo vệ có thể gồm:

- Micrometer `MeterFilter` giới hạn số tag values cho một meter hoặc từ chối meter vượt ngưỡng.
- OpenTelemetry SDK metric cardinality limit giới hạn số attribute combinations được giữ cho một instrument theo cấu hình SDK.
- Collector attributes/filter/transform processor xóa hoặc chuẩn hóa metric attributes trước khi export.
- Backend cardinality limit hoặc quota ngăn một tenant làm ảnh hưởng toàn hệ thống.

Ví dụ ý tưởng với Micrometer:

```java
registry.config().meterFilter(
    MeterFilter.maximumAllowableTags(
        "http.server.requests",
        "uri",
        100,
        MeterFilter.deny()));
```

Tên meter và tag phụ thuộc phiên bản Spring Boot/Micrometer và instrumentation đang dùng. Bộ lọc này là hàng rào an toàn khi có tag ngoài dự kiến; nó không thay thế việc dùng route template. Nếu mọi request tạo một URI riêng, hệ thống vẫn có thể liên tục chạm giới hạn và mất metric hữu ích.

Collector có thể xóa một attribute trước khi backend nhận, nhưng khi đó dữ liệu high-cardinality đã đi qua network và được xử lý ở tầng trước. Do đó, không nên để Collector làm nơi duy nhất ngăn request ID hoặc user ID đi vào metric attributes.

## 16. Những trường không nên dùng làm metric dimensions

Tránh các giá trị sau trừ khi đã được chuẩn hóa thành tập hữu hạn có chủ đích:

- Request ID, correlation ID hoặc trace ID.
- Span ID.
- User ID, email, username hoặc customer ID.
- Session ID, token, API key hoặc authentication subject.
- Order ID, payment ID, transaction ID hoặc message ID.
- Raw URL path, query string hoặc giá trị route parameter.
- SQL query có literal values hoặc database parameter.
- Exception message, stack trace hoặc nội dung payload.
- IP address hoặc user-agent đầy đủ nếu có thể biến thành tập giá trị lớn.

Một số giá trị như IP, user-agent hoặc tenant ID có thể cần cho điều tra bảo mật. Hãy lưu ở logs/traces hoặc hệ thống sự kiện phù hợp, với quyền truy cập và retention riêng. Nếu cần metrics, hãy ánh xạ về nhóm có ý nghĩa như `client.type`, `region`, `tenant.tier` hoặc `error.category` với tập giá trị được kiểm soát.

## 17. Liên kết logs, traces và metrics trong một workflow điều tra

Một quy trình điều tra điển hình:

1. Dashboard cho thấy `http.server.request.duration` p95 tăng ở route `/orders/{orderId}`.
2. Chọn một exemplar trên histogram để mở trace có trace ID tương ứng.
3. Trong trace, xác định span downstream chậm hoặc có status ERROR.
4. Dùng `trace_id` và `span_id` để tìm logs liên quan.
5. Nếu cần một request cụ thể do khách hàng báo, tìm `request.id` trong log theo quyền truy cập cho phép.
6. Từ log, mở trace liên quan và so sánh với các trace khác cùng route/status.

Metrics không cần biết request ID để chỉ ra route đang có vấn đề. Exemplar và trace context tạo đường dẫn từ số liệu tổng hợp tới một request mẫu; logs cung cấp chi tiết theo request.

Nếu trace bị head-sample hoặc tail-sample loại bỏ, exemplar có thể không còn trace để mở. Hãy điều chỉnh sampling và retention theo yêu cầu điều tra; không giải quyết bằng cách thêm trace ID vào metric labels.

## 18. Bảo vệ dữ liệu và quyền riêng tư

High-cardinality thường đi cùng dữ liệu định danh, nhưng cardinality và privacy là hai rủi ro khác nhau. Một giá trị có thể có cardinality thấp nhưng vẫn nhạy cảm; một ID đã hash vẫn có thể nhận diện người dùng hoặc liên kết được qua nhiều hệ thống.

Trước khi ghi request/user ID vào log hoặc span:

- Xác định mục đích điều tra cụ thể.
- Chỉ ghi trường cần thiết; ưu tiên ID nội bộ hoặc pseudonymous identifier khi phù hợp.
- Không ghi password, access token, cookie, API key hoặc nội dung thanh toán.
- Kiểm soát quyền truy cập trace/log backend.
- Đặt retention theo nhu cầu vận hành và chính sách dữ liệu.
- Redact hoặc xóa thuộc tính nhạy cảm trước khi export nếu cần.
- Không dùng ID nhận từ client làm bằng chứng xác thực danh tính.

Không đưa dữ liệu cá nhân vào metric labels với lý do “metrics chỉ là số liệu”. Attributes vẫn được lưu, index và truy vấn như dữ liệu telemetry.

## 19. Kiểm thử cardinality trong ứng dụng

Unit test instrumentation nên kiểm tra schema attributes của metric, không chỉ kiểm tra giá trị Counter tăng đúng.

Một kịch bản kiểm thử:

1. Tạo nhiều request có `request.id` khác nhau.
2. Tạo nhiều request có `user.id` khác nhau.
3. Giữ method, route template, status và environment cố định.
4. Thu metric bằng in-memory reader hoặc test registry phù hợp.
5. Xác nhận các metric points chỉ có dimensions trong allowlist.
6. Xác nhận số series không tăng theo số request/user ID.
7. Kiểm tra request ID xuất hiện ở log/span theo chính sách đã định.
8. Xác nhận trace ID/span ID không xuất hiện trong metric attributes.
9. Chạy test với raw URL path chứa order ID để bảo đảm route template được dùng.

Trong integration test, có thể gửi hàng chục nghìn request với ID khác nhau và theo dõi số active series ở backend thử nghiệm. Mục tiêu là số series tăng theo số route/status/service dimensions được kiểm soát, không tăng tuyến tính theo số request hoặc user.

## 20. Theo dõi cardinality trong production

Theo dõi các dấu hiệu:

- Active series và series mới được tạo theo thời gian.
- Series churn hoặc số series ngừng cập nhật.
- Số metric points bị drop do cardinality limit.
- Cardinality theo metric name, Resource và từng attribute key.
- Ingest volume, index size, query latency và chi phí lưu trữ.
- Số lượng giá trị khác nhau của `http.route`, `user.id`, `request.id` hoặc các key không mong muốn nếu backend hỗ trợ phân tích.

Tên internal metric và tính năng cardinality explorer phụ thuộc backend. Dùng công cụ của hệ thống đang vận hành để xác định metric nào tạo nhiều series nhất. Khi cardinality tăng đột biến, tìm attribute mới được thêm vào instrumentation, route không chuẩn hóa hoặc giá trị do client kiểm soát.

Alert nên phát hiện series growth bất thường và dropped metric points. Không chỉ đặt một ngưỡng tổng toàn hệ thống; cần xác định service/metric/attribute gây tăng để xử lý đúng nguồn.

## 21. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Active series tăng theo request rate | `request.id` hoặc trace ID được thêm vào metric attributes | Loại ID khỏi metrics; giữ trong logs/traces |
| Cardinality tăng theo số user | `user.id`, email hoặc customer ID được dùng làm tag | Dùng `customer.tier` hoặc nhóm nghiệp vụ hữu hạn |
| HTTP metrics có hàng nghìn URI | Dùng raw path thay cho route template | Chuẩn hóa thành `http.route` |
| Metric points bị drop | SDK/backend cardinality limit bị chạm | Xác định attribute gây tăng và sửa instrumentation |
| Dashboard không thể tổng hợp theo route | Route/tag values không thống nhất | Dùng route template và semantic conventions chung |
| Không tìm được trace từ metric | Chưa có exemplars hoặc backend không hỗ trợ | Kiểm tra exemplar pipeline và trace retention |
| Log không liên kết với trace | Logging bridge chưa đưa trace context vào log record/MDC | Kiểm tra Java agent, bridge và formatter |
| User ID bị lộ trong metric backend | Attribute đã được export trước khi redaction | Loại tại instrumentation; thêm filter như lớp phòng vệ |
| Cardinality vẫn cao sau Collector filter | SDK và Collector vẫn nhận dữ liệu high-cardinality trước khi lọc | Sửa nguồn tạo metric attributes ở ứng dụng |
| Hash ID vẫn tạo nhiều series | Hash không giảm số giá trị khác nhau | Không dùng hash ID làm metric dimension |

## 22. Checklist thiết kế metric attributes

- [ ] Mỗi metric có mục tiêu tổng hợp rõ ràng.
- [ ] Attributes được khai báo theo allowlist và semantic conventions.
- [ ] HTTP metrics dùng method, route template và status code đã chuẩn hóa.
- [ ] Không có request ID, trace ID, span ID hoặc correlation ID trong metric attributes.
- [ ] Không có user ID, session ID, email, order ID hoặc transaction ID trong metric attributes.
- [ ] Không dùng raw URL path, query string, exception message hoặc payload làm dimension.
- [ ] Resource chỉ mô tả service/process/deployment, không chứa request context.
- [ ] Request/user identifiers cần điều tra được lưu trong logs/traces theo chính sách dữ liệu.
- [ ] Trace context được đưa vào logs để correlation.
- [ ] Exemplars được cấu hình nếu cần điều hướng từ metric tới trace.
- [ ] Có cardinality limits như lớp bảo vệ bổ sung.
- [ ] Unit/integration tests xác nhận số series không tăng theo ID duy nhất.
- [ ] Có dashboard/alert cho active series, churn và dropped metric points.

## 23. Nguyên tắc thiết kế

Metrics cần dimensions có tập giá trị hữu hạn để tổng hợp hiệu quả. Request ID, trace ID, span ID và user ID có tính duy nhất hoặc cardinality cao nên không được dùng làm metric attributes. Hãy dùng method, route template, status code, service, environment và các nhóm nghiệp vụ đã chuẩn hóa làm metric dimensions.

Khi cần điều tra một request hoặc người dùng cụ thể, đặt ID cần thiết trong structured logs hoặc span attributes có kiểm soát quyền truy cập, retention và redaction. Dùng trace context để liên kết logs với spans và dùng exemplars để đi từ metric tổng hợp tới trace mẫu. Với OpenTelemetry trong Java/Spring Boot, phân biệt low-cardinality và high-cardinality key-values, kiểm thử số series bằng nhiều ID khác nhau và theo dõi cardinality trong production. Cách phân vai này giữ metrics gọn, traces/logs đủ ngữ cảnh và đường điều tra xuyên tín hiệu rõ ràng.
