# Attributes và Context khi ghi nhận phép đo

Trong OpenTelemetry Metrics API, một phép đo có thể đi kèm **attributes** và **Context**. Attributes mô tả phép đo để backend phân nhóm và tổng hợp, ví dụ method HTTP, route template hoặc loại operation. Context mang ngữ cảnh thực thi hiện hành, thường gồm span đang hoạt động và Baggage. Hai thành phần này phục vụ hai mục đích khác nhau: attributes định nghĩa chiều dữ liệu của metric, còn Context giúp SDK liên hệ phép đo với execution context, chẳng hạn tạo exemplar có trace/span ID khi pipeline hỗ trợ.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, ứng dụng Java/Spring Boot cần ghi metrics có dimension hữu ích và vẫn giữ được khả năng liên hệ phép đo với trace tương ứng. Bài này trình bày cách chọn attributes, truyền Context khi ghi Counter/Histogram/UpDownCounter, cách Context hiện hành được sử dụng, xử lý ranh giới bất đồng bộ và những lưu ý về cardinality, Baggage và dữ liệu nhạy cảm.

## 1. Phân biệt Attributes, Resource và Context

Ba khái niệm thường xuất hiện cùng một phép đo nhưng có vai trò riêng:

| Thành phần | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Resource attributes | Thực thể nào phát ra telemetry? | `service.name=checkout-api`, `service.version=2.8.0` |
| Measurement attributes | Phép đo thuộc nhóm operation nào? | `http.request.method=GET`, `http.route=/orders/{orderId}` |
| Context | Phép đo được ghi trong execution context nào? | Span hiện hành, Baggage đã được gắn vào Context |

Resource thường ổn định trong vòng đời tiến trình. Measurement attributes có thể thay đổi theo từng operation nhưng nên có tập giá trị được kiểm soát. Context là cấu trúc cross-cutting nội bộ; nó không phải một tập dimension metric và không tự động được chuyển thành attributes.

Ví dụ, `service.name=checkout-api` xác định service phát metric. `http.request.method=GET` và `http.route=/orders/{orderId}` phân loại request. Context có thể chứa server span đang xử lý request đó để SDK có cơ hội gắn exemplar liên quan đến trace.

## 2. Attributes mô tả và phân nhóm phép đo

Attributes là tập cặp key-value có kiểu dữ liệu. Trong OpenTelemetry Java, tạo chúng bằng `Attributes` và các `AttributeKey` tương ứng:

```java
Attributes requestAttributes = Attributes.of(
    AttributeKey.stringKey("http.request.method"), "GET",
    AttributeKey.stringKey("http.route"), "/orders/{orderId}",
    AttributeKey.stringKey("app.request.class"), "interactive"
);
```

Các key nên tuân theo Semantic Conventions khi đã có thuộc tính chuẩn. Ví dụ HTTP method và route template giúp metric được hiểu nhất quán giữa nhiều dịch vụ. Thuộc tính riêng nên có namespace rõ ràng như `app.*` để tránh va chạm với convention hoặc instrumentation khác.

### 2.1. Chọn kiểu dữ liệu phù hợp

| Kiểu | AttributeKey | Ví dụ |
|---|---|---|
| Chuỗi | `AttributeKey.stringKey(...)` | `http.request.method=GET` |
| Số nguyên | `AttributeKey.longKey(...)` | `retry.count=2` |
| Số thực | `AttributeKey.doubleKey(...)` | `cache.hit_ratio=0.95` |
| Boolean | `AttributeKey.booleanKey(...)` | `feature.enabled=true` |

Giữ kiểu dữ liệu nhất quán cho cùng một key. Không ghi lúc là chuỗi `"2"`, lúc là số nguyên `2`; backend có thể xem chúng là hai kiểu dữ liệu khác nhau hoặc từ chối dữ liệu không đúng schema.

### 2.2. Attributes quyết định cardinality

Mỗi tổ hợp attributes có thể tạo một chuỗi thời gian riêng. Nếu metric có các dimension `method`, `route` và `outcome`, số chuỗi thời gian phụ thuộc số tổ hợp giá trị của ba dimension đó. Khi thêm ID gần như duy nhất, số chuỗi có thể tăng theo số request.

Nên ưu tiên:

- HTTP method từ tập giá trị nhỏ.
- Route template thay vì URL thực.
- Operation name ổn định.
- Outcome hoặc status class có tập giá trị hữu hạn.
- Region, worker pool hoặc request class nếu có nhu cầu vận hành rõ ràng.

Tránh `request.id`, `trace.id`, `user.id`, email, order ID, query string và nội dung payload làm metric attributes. Những giá trị này có thể hữu ích trong trace hoặc log theo chính sách riêng, nhưng thường không phù hợp làm dimension metric.

## 3. Context mang ngữ cảnh thực thi

OpenTelemetry `Context` là cấu trúc bất biến mang dữ liệu cross-cutting trong execution path. Khi tracing được bật, Context hiện hành thường chứa span hiện tại. Nó cũng có thể chứa Baggage hoặc giá trị được instrumentation thêm vào.

```java
Context context = Context.current();
Span currentSpan = Span.current();
```

`Context.current()` đọc context hiện hành trên execution path hiện tại. `Span.current()` lấy span gắn với context đó. Các lời gọi này không tạo span mới và không thêm attributes cho metric.

Context có thể được đặt thành current trong một phạm vi bằng `makeCurrent()`:

```java
Span span = tracer.spanBuilder("order.submit").startSpan();
try (Scope scope = span.makeCurrent()) {
    processOrder();
} finally {
    span.end();
}
```

Khi ghi measurement bên trong phạm vi này, API có thể dùng Context hiện hành nếu gọi overload không truyền Context tường minh. Đóng Scope khôi phục Context trước đó.

## 4. Ghi phép đo với Attributes và Context

Các synchronous instruments như Counter, UpDownCounter và Histogram có overload nhận attributes và Context. Ví dụ với `LongCounter`:

```java
LongCounter requests = meter.counterBuilder("app.http.requests")
    .setDescription("Số HTTP request đã xử lý")
    .setUnit("{request}")
    .build();

Context measurementContext = Context.current();
requests.add(1, requestAttributes, measurementContext);
```

Với Histogram, có thể ghi thời lượng và truyền cùng context:

```java
DoubleHistogram duration = meter.histogramBuilder("app.http.request.duration")
    .setDescription("Thời lượng xử lý HTTP request")
    .setUnit("s")
    .build();

duration.record(elapsedSeconds, requestAttributes, measurementContext);
```

Với UpDownCounter:

```java
LongUpDownCounter inFlight = meter
    .upDownCounterBuilder("app.http.requests.in_flight")
    .setDescription("Số HTTP request đang được xử lý")
    .setUnit("{request}")
    .build();

inFlight.add(1, requestAttributes, measurementContext);
```

Context được truyền cùng measurement để SDK có thể sử dụng ngữ cảnh đó trong quá trình xử lý, ví dụ exemplar sampling. Nó không biến `trace_id` hoặc `span_id` thành metric attributes thông thường. Nếu không cần chọn context cụ thể, có thể dùng overload không có tham số Context; API sẽ sử dụng Context hiện hành theo contract của instrument.

## 5. Exemplar liên hệ metrics với traces

Exemplar là một mẫu đại diện của measurement được đính kèm vào dữ liệu metric. Khi exemplar filter và pipeline hỗ trợ, SDK có thể lưu một số thông tin liên kết, thường gồm giá trị đo, thời điểm và trace/span ID từ Context. Backend có thể hiển thị exemplar để người vận hành chuyển từ metric bất thường sang trace cụ thể.

Ví dụ, dashboard hiển thị histogram độ trễ request tăng cao. Một exemplar có trace ID cho phép mở trace của request đại diện để xem service hoặc dependency nào làm chậm operation.

```mermaid
flowchart TD
    A[Request starts] --> B[Current span in Context]
    B --> C[Record histogram with attributes and Context]
    C --> D[SDK aggregation and exemplar filter]
    D --> E[Metric datapoint plus exemplar when selected]
    E --> F[Collector / metrics backend]
    F --> G[Metric chart]
    G --> H[Open linked trace]
```

Exemplar không phải một trace đầy đủ và cũng không bảo đảm mọi measurement đều có trace ID. Việc có exemplar phụ thuộc SDK, exemplar filter, reader/exporter, giao thức và backend. Một số filter chỉ giữ exemplar khi Context có sampled span; nếu span không recording hoặc trace không được sample, exemplar có thể không được tạo.

Để sử dụng trace correlation hiệu quả:

1. Đặt span hiện hành đúng trong thời gian operation.
2. Ghi measurement khi Context tương ứng còn hiệu lực.
3. Truyền Context tường minh nếu measurement được ghi ở nơi không còn Context hiện hành.
4. Kiểm tra exemplar support trong SDK, exporter và backend.
5. Xác nhận backend giữ được trace ID/span ID và có liên kết đến trace store.

Không thêm trace ID làm metric attribute để thay thế exemplar. Làm vậy tạo cardinality rất cao và thường làm metric tốn kém hơn đáng kể.

## 6. Context hiện hành và Context truyền tường minh

Hai cách ghi measurement thường dùng:

```java
// Dùng Context hiện hành.
requests.add(1, requestAttributes);

// Truyền Context đã capture rõ ràng.
requests.add(1, requestAttributes, capturedContext);
```

Dùng Context hiện hành phù hợp với code đồng bộ đang chạy bên trong `Scope`. Cách truyền tường minh phù hợp khi cần bảo đảm measurement gắn với một context cụ thể hoặc khi code được gọi từ một execution path mà Context hiện hành không còn là context của operation gốc.

Context phải được capture đúng thời điểm. Nếu lấy `Context.current()` sau khi request scope đã kết thúc, context đó có thể không còn span mong muốn.

### 6.1. Ví dụ trong service Spring Boot

```java
@Service
class OrderMetrics {
    private final LongCounter submittedOrders;
    private final DoubleHistogram processingDuration;

    OrderMetrics(OpenTelemetry openTelemetry) {
        Meter meter = openTelemetry.getMeter("com.example.orders");
        this.submittedOrders = meter.counterBuilder("app.orders.submitted")
            .setDescription("Số đơn hàng được gửi")
            .setUnit("{order}")
            .build();
        this.processingDuration = meter
            .histogramBuilder("app.orders.processing.duration")
            .setDescription("Thời lượng xử lý đơn hàng")
            .setUnit("s")
            .build();
    }

    void recordSubmission(double elapsedSeconds, String channel) {
        Attributes attributes = Attributes.of(
            AttributeKey.stringKey("order.channel"), channel
        );
        Context context = Context.current();

        submittedOrders.add(1, attributes, context);
        processingDuration.record(elapsedSeconds, attributes, context);
    }
}
```

Ví dụ giả định `channel` đến từ một tập giá trị đã được kiểm soát. Constructor nhận `OpenTelemetry` instance dùng chung do Spring starter hoặc cấu hình SDK cung cấp. Không tạo MeterProvider mới trong bean chỉ để ghi hai phép đo.

Nếu `recordSubmission()` được gọi bên trong span nghiệp vụ đang current, Context đó có thể được dùng cho exemplar. Nếu phương thức được gọi sau khi operation đã rời khỏi span scope, hãy truyền context đã capture từ operation ban đầu hoặc điều chỉnh vị trí ghi measurement.

## 7. Context qua ranh giới bất đồng bộ

Thread-local Context không tự đi theo mọi executor hoặc thread pool. Khi measurement được ghi trong callback chạy trên worker thread, `Context.current()` có thể là root context hoặc context khác với request đã submit task.

Có thể capture Context trước khi submit và bọc task:

```java
Context capturedContext = Context.current();

executor.execute(capturedContext.wrap(() -> {
    requests.add(1, requestAttributes);
}));
```

Wrapper đặt context đã capture thành current trong lúc task chạy rồi khôi phục context của worker thread sau khi task kết thúc. Cũng có thể truyền `capturedContext` trực tiếp vào overload measurement:

```java
executor.execute(() -> {
    requests.add(1, requestAttributes, capturedContext);
});
```

Truyền tường minh giúp SDK nhận đúng context ngay cả khi callback không đặt nó thành current. Tuy nhiên, nếu task tạo span con hoặc instrumentation bên trong cần context hiện hành, vẫn cần dùng `capturedContext.wrap(...)` hoặc mở Scope.

Với `CompletableFuture`, Spring `@Async` và Reactor, cần kiểm tra executor hoặc context bridge đang dùng. Không giả định callback tiếp theo vẫn chạy trong context của request ban đầu chỉ vì bước đầu đã capture đúng.

## 8. Context không tự động trở thành metric attributes

Context có thể chứa Baggage hoặc metadata khác, nhưng Metrics API không tự động chuyển mọi giá trị đó thành attributes. Đây là ranh giới có chủ ý:

- Attributes được chọn rõ ràng khi ghi measurement và trở thành dimension của metric.
- Context mang ngữ cảnh thực thi, có thể được SDK dùng cho exemplar hoặc xử lý liên quan.
- Baggage có thể được truyền qua service boundary nếu propagator bật, nhưng không mặc nhiên trở thành metric dimension.

Nếu cần đưa một giá trị Baggage vào metric, phải quyết định rõ key nào được phép, kiểu dữ liệu nào hợp lệ và cardinality có chấp nhận được không. Không copy toàn bộ Baggage vào Attributes. Một key có thể an toàn để truyền trong một nhóm service nhưng lại không phù hợp làm metric dimension.

Ví dụ, `tenant.tier` với ba giá trị `free`, `standard`, `premium` có thể là dimension hữu ích nếu chính sách cho phép. `tenant.id` có thể có hàng triệu giá trị và thường không phù hợp. Nếu cần phân tích theo tenant cụ thể, cân nhắc traces/logs với quyền truy cập và retention phù hợp.

## 9. Attributes và Context trong các loại metric khác nhau

| Instrument | Ghi measurement | Vai trò của Attributes | Vai trò của Context |
|---|---|---|---|
| Counter | `add(value, attributes, context)` | Phân nhóm số sự kiện | Ngữ cảnh cho exemplar nếu pipeline hỗ trợ |
| UpDownCounter | `add(delta, attributes, context)` | Phân nhóm biến thiên tăng/giảm | Liên hệ measurement với execution context |
| Histogram | `record(value, attributes, context)` | Phân nhóm phân bố giá trị | Hỗ trợ exemplar liên hệ điểm đo với trace |
| Observable instrument | Callback ghi observation theo API tương ứng | Dimension của observation | Context phụ thuộc callback/API và cơ chế SDK; không giả định callback tự có context request |

Với observable instruments, callback thường chạy trong chu kỳ collect độc lập với request ban đầu. Không gắn Context của một request đã kết thúc vào callback chỉ để tạo exemplar. Hãy dùng API callback đúng phiên bản và chỉ truyền context nếu semantics của observation thực sự gắn với một execution context còn hợp lệ.

## 10. Bảo mật và chất lượng dữ liệu

Attributes và Context đều có thể mang thông tin nhạy cảm nếu ứng dụng đưa dữ liệu vào không kiểm soát. Metric attributes thường được lưu lâu và có thể được truy cập rộng trong dashboard.

Các nguyên tắc cần tuân thủ:

1. Không dùng token, password, session ID hoặc dữ liệu cá nhân làm metric attributes.
2. Không copy toàn bộ Baggage vào metric dimensions.
3. Chỉ dùng attribute keys cần thiết và có quy ước rõ ràng.
4. Giữ tập giá trị nhỏ cho các dimensions được dùng thường xuyên.
5. Dùng route template thay vì URL thực.
6. Không thêm `trace_id` hoặc `span_id` thành attributes; dùng exemplar cho trace correlation khi được hỗ trợ.
7. Capture Context trước ranh giới async và khôi phục nó đúng vòng đời.
8. Kiểm tra Context không bị rò giữa các request khi thread pool tái sử dụng worker.

## 11. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Metric có quá nhiều chuỗi thời gian | Attributes chứa ID hoặc URL động | Dùng dimension hữu hạn và route template |
| Không có exemplar | Không có span trong Context, trace không sampled hoặc pipeline không hỗ trợ | Kiểm tra Scope, exemplar filter và backend |
| Exemplar trỏ sai trace | Dùng Context của task khác hoặc capture quá muộn | Capture Context tại operation gốc và truyền đúng context |
| Async measurement không có trace correlation | Worker thread không nhận Context | Wrap task hoặc truyền Context tường minh |
| Baggage xuất hiện thành metric dimensions ngoài ý muốn | Tự động copy baggage vào Attributes | Dùng allowlist key và giá trị rõ ràng |
| Cùng key có kiểu dữ liệu khác nhau | AttributeKey hoặc giá trị không nhất quán | Chuẩn hóa schema và kiểu dữ liệu |
| Context của request trước rò sang request sau | Scope không được đóng hoặc wrapper không restore | Dùng try-with-resources và kiểm tra executor integration |

## 12. Quy trình triển khai trong Java/Spring Boot

1. Xác định Resource attributes dùng để định danh service và instance.
2. Chọn measurement attributes theo câu hỏi vận hành; ưu tiên Semantic Conventions.
3. Kiểm tra cardinality và dữ liệu nhạy cảm trước khi thêm từng key.
4. Tạo instrument một lần và tái sử dụng trong bean/service.
5. Ghi measurement trong đúng operation scope bằng Context hiện hành hoặc truyền Context đã capture.
6. Nếu dùng async executor, capture context trước khi submit và wrap task hoặc truyền context tường minh.
7. Kiểm tra SDK/exporter/backend có hỗ trợ exemplar và trace correlation không.
8. Xác nhận metric không chứa trace ID như dimension và Baggage không bị copy tràn lan.
9. Thử request đồng bộ, async, lỗi và nhiều request liên tiếp trên cùng worker thread.
10. Kiểm tra dashboard có thể chuyển từ metric exemplar sang trace phù hợp.

## 13. Những điểm cần ghi nhớ

- Resource attributes định danh nguồn phát; measurement attributes phân nhóm phép đo; Context mang ngữ cảnh thực thi.
- Attributes là dimension của metric và cần cardinality thấp, kiểu dữ liệu nhất quán.
- Context có thể chứa span hiện hành và Baggage; nó không tự động trở thành metric attributes.
- Counter, UpDownCounter và Histogram có thể nhận Context tường minh khi ghi measurement.
- Context giúp SDK tạo exemplar có trace/span ID khi exemplar filter và pipeline hỗ trợ.
- Exemplar liên hệ một phép đo với trace; không thay thế metric attributes và không phải một trace đầy đủ.
- Dùng Context hiện hành trong Scope đồng bộ; capture và truyền tường minh qua executor/async boundaries.
- Không thêm trace ID vào metric dimensions hoặc copy toàn bộ Baggage vào Attributes.
