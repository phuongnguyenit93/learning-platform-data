# Thao tác theo lô, nhiều nguồn và span links

Một thư viện Java có thể nhận nhiều message rồi xử lý chúng trong một batch, tổng hợp kết quả từ nhiều dịch vụ hoặc chạy một tác vụ fan-in dựa trên nhiều sự kiện độc lập. Trong những trường hợp này, một span xử lý thường có nhiều nguồn ngữ cảnh. Mô hình parent–child chỉ cho phép một parent trực tiếp, nên chọn tùy tiện một message làm parent sẽ làm trace thể hiện sai quan hệ nhân quả của phần còn lại.

OpenTelemetry giải quyết tình huống này bằng **span links**. Link cho phép span hiện tại tham chiếu tới một hoặc nhiều `SpanContext` khác mà không biến các span nguồn thành parent của nó. Với instrumentation thư viện, cần xác định khi nào một thao tác có một parent thực sự, khi nào nó tổng hợp nhiều nguồn độc lập, cách extract context từ từng message và cách tạo span có links ngay từ lúc khởi tạo.

## 1. Vì sao batch và fan-in cần span links?

Giả sử `order-worker` nhận một batch gồm ba message. Message thứ nhất được phát sinh từ trace A, message thứ hai từ trace B và message thứ ba từ trace C. Worker xử lý cả ba trong một thao tác batch.

Một span chỉ có một parent span ID. Nếu chọn message thứ nhất làm parent, trace A sẽ chứa span batch như một child, trong khi trace B và C không có quan hệ thể hiện tương đương. Nếu tạo ba span batch giống nhau, mỗi span lại mô tả cùng một lần xử lý và có thể làm tăng số liệu không cần thiết.

Span links biểu diễn quan hệ tham chiếu từ span batch tới cả ba context nguồn:

```mermaid
flowchart TD
    A[Trace A: producer span A] -->|link| D[Batch consumer span]
    B[Trace B: producer span B] -->|link| D
    C[Trace C: producer span C] -->|link| D
    D --> E[Process batch]
```

Các trace vẫn là những trace độc lập. Link chỉ ghi rằng thao tác batch có liên quan hoặc phụ thuộc vào các span nguồn; nó không nối các trace thành một trace duy nhất và không thay đổi `trace_id` của các span nguồn.

## 2. Parent–child và link diễn tả hai quan hệ khác nhau

Parent–child thể hiện một thao tác được thực hiện trong ngữ cảnh của một thao tác cha. Span con kế thừa trace ID của parent và có parent span ID trỏ tới span đó. Link thể hiện một quan hệ tham chiếu giữa các span mà không thay đổi cấu trúc parent–child.

| Tình huống | Mô hình phù hợp |
|---|---|
| Một consumer xử lý một message từ một producer context | Consumer span có thể dùng context đã extract làm parent theo mô hình instrumentation của messaging |
| Một batch chứa message từ nhiều trace độc lập | Một batch span với links tới các context của từng message; không chọn tùy tiện một message làm parent |
| Một request hiện tại gọi thao tác tổng hợp từ nhiều sự kiện trước đó | Span tổng hợp có thể là child của request hiện tại và đồng thời link tới các nguồn sự kiện |
| Job định kỳ tổng hợp dữ liệu từ nhiều workflow đã kết thúc | Root span cho lần chạy job, kèm links tới các span nguồn |
| Một thao tác có một parent nghiệp vụ rõ ràng và thêm dữ liệu tham chiếu | Giữ parent thật, thêm links cho các nguồn phụ thuộc khác |

Không dùng link thay cho parent khi quan hệ cha–con đã rõ ràng. Cũng không ép nhiều nguồn độc lập vào một parent chỉ để trace có một cây duy nhất. Hãy chọn mô hình theo quan hệ nhân quả của thao tác thực tế.

## 3. Context của từng message phải được extract riêng

Producer thường inject trace context vào message headers. Khi consumer nhận batch, thư viện cần đọc carrier của từng message và extract một context riêng cho message đó. Không extract một lần từ headers của cả batch nếu mỗi message có nguồn trace khác nhau.

Ví dụ dưới đây dùng `Map<String, String>` làm carrier đơn giản:

```java
record IncomingMessage(
    String id,
    Map<String, String> headers,
    byte[] body) {}

TextMapGetter<Map<String, String>> getter =
    new TextMapGetter<Map<String, String>>() {
        @Override
        public Iterable<String> keys(Map<String, String> carrier) {
            return carrier == null
                ? Collections.emptyList()
                : carrier.keySet();
        }

        @Override
        public String get(Map<String, String> carrier, String key) {
            return carrier == null ? null : carrier.get(key);
        }
    };

TextMapPropagator propagator = openTelemetry
    .getPropagators()
    .getTextMapPropagator();

List<SpanContext> sourceContexts = new ArrayList<>();
for (IncomingMessage message : messages) {
    Context extracted = propagator.extract(
        Context.root(), message.headers(), getter);

    SpanContext source = Span.fromContext(extracted).getSpanContext();
    if (source.isValid()) {
        sourceContexts.add(source);
    }
}
```

`Context.root()` tạo context nền sạch cho từng lần extract, tránh vô tình trộn context hiện tại của thread polling vào context nguồn của message. Carrier thực tế có thể là Kafka headers, AMQP properties hoặc metadata của một broker khác; khi đó cần viết `TextMapGetter` tương ứng với API của broker và xử lý đúng encoding cũng như header lặp.

Không tự phân tích `traceparent` bằng thao tác chuỗi. Dùng `TextMapPropagator` đã cấu hình để hỗ trợ chuẩn propagation, xác thực định dạng và khôi phục `SpanContext`. Nếu message không có header hợp lệ, `SpanContext` có thể không hợp lệ; không tạo link giả để lấp chỗ trống.

## 4. Tạo batch span và thêm nhiều links

`SpanBuilder.addLink()` thêm một `SpanContext` vào span đang được xây dựng. Với batch có nhiều nguồn độc lập, thêm tất cả link cần thiết trước khi gọi `startSpan()`:

```java
SpanBuilder builder = tracer.spanBuilder("orders process batch")
    .setSpanKind(SpanKind.CONSUMER)
    .setNoParent()
    .setAttribute("batch.message_count", messages.size());

for (SpanContext source : sourceContexts) {
    builder.addLink(source);
}

Span batchSpan = builder.startSpan();
try (Scope scope = batchSpan.makeCurrent()) {
    processMessages(messages);
} catch (RuntimeException exception) {
    batchSpan.recordException(exception);
    batchSpan.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    batchSpan.end();
}
```

`setNoParent()` thể hiện batch span là root của một trace mới khi batch được xử lý như một công việc độc lập. Các message context được biểu diễn bằng links. Nếu batch thực sự nằm trong một workflow hiện tại có parent rõ ràng, có thể giữ parent đó thay vì gọi `setNoParent()`, rồi thêm links tới các message nguồn.

Điểm quan trọng là gọi `addLink()` trước `startSpan()`. SDK sampler nhận thông tin links trong quá trình quyết định sampling khi span được tạo. Nếu links chỉ được biết sau khi span đã bắt đầu, sampler đầu trace không thể dùng chúng để ra quyết định ban đầu. API `SpanBuilder` là nơi khai báo các links này; `Span` đã tạo không cung cấp cách thêm link tùy ý sau đó.

## 5. Khi batch có parent hiện tại và nhiều nguồn phụ thuộc

Không phải batch nào cũng cần root span. Ví dụ một HTTP request gọi `reportService`, và report service gom dữ liệu từ nhiều message hoặc nhiều workflow trước đó. Request hiện tại là parent thực sự của thao tác tổng hợp; các message nguồn là quan hệ phụ thuộc bổ sung.

```java
Context requestContext = Context.current();

SpanBuilder builder = tracer.spanBuilder("report.build")
    .setParent(requestContext)
    .setSpanKind(SpanKind.INTERNAL)
    .setAttribute("report.source_count", sourceContexts.size());

for (SpanContext source : sourceContexts) {
    builder.addLink(source);
}

Span span = builder.startSpan();
```

Ở đây parent thể hiện request đang yêu cầu tạo report; links thể hiện các workflow trước đó cung cấp dữ liệu cho report. Hai loại quan hệ cùng tồn tại mà không cần chọn một message làm parent.

Chỉ đặt parent hiện tại khi nó thực sự sở hữu vòng đời thao tác. Nếu task được chạy từ scheduler hoặc queue poller và thread đang mang context cũ do lỗi cleanup, không dùng `Context.current()` một cách mù quáng. Hãy capture context có chủ đích hoặc dùng `setNoParent()` cho công việc độc lập.

## 6. Một message và một batch nhiều message

Với một message, context producer thường là parent tự nhiên của consumer operation theo mô hình messaging được chọn. Ví dụ:

```java
Context producerContext = propagator.extract(
    Context.root(), message.headers(), getter);

Span consumerSpan = tracer.spanBuilder("orders process")
    .setParent(producerContext)
    .setSpanKind(SpanKind.CONSUMER)
    .startSpan();
```

Với một batch từ nhiều trace, một parent duy nhất không thể đại diện cho tất cả nguồn. Khi đó batch span thường được tạo độc lập và link tới từng message context. Nếu batch chỉ chứa nhiều message nhưng tất cả cùng một workflow, vẫn cần cân nhắc quan hệ thực tế: có thể có một parent nghiệp vụ rõ ràng, hoặc nhiều message có các producer span khác nhau trong cùng trace. Một trace ID chung không đồng nghĩa mọi message có cùng một parent span ID.

Đừng chọn parent theo thứ tự phần tử đầu tiên trong list. Thứ tự message có thể thay đổi giữa các lần polling, retry hoặc partition, khiến trace tree thay đổi ngẫu nhiên dù logic nghiệp vụ không đổi.

## 7. Links có thể mang attributes

`SpanBuilder.addLink()` có overload nhận `SpanContext` cùng `Attributes`. Attributes của link mô tả quan hệ tham chiếu, còn attributes của span mô tả thao tác hiện tại.

```java
AttributeKey<String> sourceTypeKey =
    AttributeKey.stringKey("app.source.type");

builder.addLink(
    sourceContext,
    Attributes.of(sourceTypeKey, "message"));
```

Chỉ thêm thuộc tính cần thiết để hiểu mối liên hệ. Có thể dùng tên nguồn hoặc loại sự kiện có tập giá trị giới hạn. Tránh đưa payload, token, thông tin cá nhân hoặc metadata nhạy cảm vào link attributes.

Message ID có thể hữu ích khi điều tra một batch, nhưng cần đánh giá chính sách dữ liệu, kích thước span và khả năng truy vấn. Không đưa ID duy nhất hoặc dữ liệu có cardinality lớn vào metric attributes; link attributes thuộc trace data chứ không phải metric labels, nhưng chúng vẫn làm tăng kích thước telemetry và có thể chứa thông tin nhạy cảm.

## 8. Giới hạn số lượng links trong batch lớn

Một batch có thể chứa hàng nghìn hoặc hàng triệu message. Thêm một link cho mỗi message có thể làm span rất lớn, tăng bộ nhớ, kích thước OTLP payload và chi phí lưu trữ. SDK có span limits để giới hạn số links được giữ lại; links vượt giới hạn có thể bị loại và số links bị drop được phản ánh trong dữ liệu span theo khả năng SDK.

Hãy thiết kế rõ chính sách cho batch lớn:

- Đặt giới hạn batch size ở tầng tiêu thụ nếu nghiệp vụ cho phép.
- Đặt span link limit phù hợp với ngân sách telemetry và kiểm tra số links bị drop.
- Nếu cần giữ quan hệ của mọi message, cân nhắc tạo span theo partition/chunk nhỏ hơn thay vì một span khổng lồ.
- Nếu mục tiêu chỉ là thể hiện nguồn đại diện, chọn mẫu links có quy tắc xác định và ghi rõ đây là tập đại diện.
- Giữ số lượng nguồn và kích thước batch ở span attributes để biết mức độ đầy đủ của links.
- Không tuyên bố trace thể hiện đầy đủ mọi nguồn nếu SDK đã giới hạn hoặc instrumentation chỉ lấy mẫu links.

Ví dụ cấu hình span limits phụ thuộc phiên bản OpenTelemetry Java SDK. Hãy kiểm tra API `SpanLimits` của BOM đang dùng và cấu hình giới hạn links ở `SdkTracerProvider`; không giả định một con số mặc định áp dụng cho mọi phiên bản hoặc backend.

## 9. Deduplicate context trước khi thêm link

Một batch có thể chứa nhiều message được phát sinh từ cùng một span hoặc cùng context do retry/republish. Nếu thêm cùng `SpanContext` nhiều lần, trace sẽ có links lặp mà không cung cấp thêm quan hệ mới.

Có thể loại trùng bằng cặp trace ID và span ID:

```java
Set<String> seen = new HashSet<>();
List<SpanContext> uniqueSources = new ArrayList<>();

for (SpanContext source : sourceContexts) {
    if (!source.isValid()) {
        continue;
    }

    String key = source.getTraceId() + ":" + source.getSpanId();
    if (seen.add(key)) {
        uniqueSources.add(source);
    }
}
```

Không deduplicate chỉ theo trace ID. Hai span khác nhau trong cùng trace có thể đại diện cho hai nguồn hoặc hai bước nghiệp vụ khác nhau; link tới chúng có thể mang ý nghĩa riêng. Cũng không gộp các context chỉ vì message có cùng ID nếu chúng thực sự được phát sinh bởi các span khác nhau.

Nếu cần giữ số message và số nguồn duy nhất, ghi cả hai giá trị như attributes của batch span, ví dụ `batch.message_count` và `batch.unique_source_count`. Đây là metadata của một span; không dùng message ID làm metric dimension.

## 10. Sampling và thời điểm thêm links

Sampler của OpenTelemetry được hỏi khi span được tạo. Trong Java API, `SpanBuilder.addLink()` phải được gọi trước `startSpan()` để links có thể được đưa vào sampling parameters. Điều này quan trọng khi dùng sampler tùy chỉnh muốn quyết định lấy mẫu dựa trên loại hoặc số lượng nguồn.

Với batch span root, sampler có thể xem links và attributes tại thời điểm quyết định. Với span có parent, parent-based sampler thường kế thừa quyết định từ parent theo cấu hình; links không tự động buộc sampler phải giữ trace nguồn hoặc trace hiện tại.

Một số điểm cần nhớ:

- Link không ép span nguồn được sample.
- Một link tới `SpanContext` hợp lệ nhưng không sampled vẫn có thể được ghi nhận; backend có thể không có span nguồn để mở.
- Root batch span có thể được sample độc lập với các trace nguồn.
- Head sampler không biết kết quả cuối cùng của batch nếu lỗi chỉ xảy ra sau khi xử lý; tail sampling tại Collector có thể phù hợp hơn nếu chính sách phụ thuộc kết quả hoàn tất.
- Nếu sampler dựa trên links, phải thêm links trước `startSpan()` và kiểm tra span link limit cũng như sampling policy.

Không dùng links để cố nối lại trace nguồn đã bị drop. Link lưu quan hệ tham chiếu, không tái tạo telemetry đã không được export.

## 11. Span links không thay thế context propagation

Context propagation truyền thông tin trace qua ranh giới tiến trình bằng carrier, chẳng hạn HTTP headers hoặc message headers. Span links ghi quan hệ giữa span hiện tại với context đã biết. Hai cơ chế có thể cùng được dùng trong một consumer:

1. Producer inject context vào headers.
2. Consumer extract context từ từng message.
3. Consumer dùng context đã extract làm parent cho một message span hoặc làm links cho batch span.
4. Consumer tạo span và thực hiện xử lý.

Nếu không inject context ở producer hoặc broker làm mất headers, consumer không thể tự suy ra `SpanContext` nguồn chỉ từ message body. Link không thay thế bước inject/extract.

Tương tự, links không chuyển baggage thành attributes và không tự truyền baggage tới downstream. Nếu cần baggage trong quá trình xử lý, dùng context đã extract và chính sách baggage phù hợp; nếu chỉ cần biểu diễn quan hệ nguồn, dùng links.

## 12. Khi nào nên tạo span cho từng message?

Một batch span duy nhất giúp biểu diễn một lần xử lý batch, nhưng có thể che khuất lỗi hoặc latency của từng message. Trong một số trường hợp, có thể tạo một span cha cho batch và span con cho từng message. Tuy nhiên, nếu message đến từ nhiều trace, cần cân nhắc links tới producer contexts trên span batch hoặc từng message span theo semantics của messaging instrumentation.

| Mô hình | Ưu điểm | Chi phí/rủi ro |
|---|---|---|
| Một batch span với links | Ít span, thể hiện nhiều nguồn rõ ràng | Không thấy chi tiết thời gian từng message |
| Một batch span và span con cho từng message | Phân tích từng message, lỗi riêng | Tăng span volume; phải quản lý context và links đúng |
| Một span độc lập cho từng message | Mỗi message có trace xử lý riêng | Batch-level coordination khó thể hiện; số span tăng |

Chọn theo nhu cầu chẩn đoán và chi phí telemetry. Không tạo span cho từng message chỉ để có trace ID riêng nếu metrics và logs đã đủ cho quan sát từng phần tử. Nếu batch size lớn, một batch span với links giới hạn và metrics theo batch có thể cân bằng hơn.

## 13. Instrumentation thư viện nên giữ ranh giới rõ ràng

Thư viện tái sử dụng nên cung cấp instrumentation mà không tự quyết định toàn bộ cấu hình observability của ứng dụng. Một thư viện xử lý batch có thể nhận `OpenTelemetry` hoặc `Tracer` qua constructor, nhưng không nên tự tạo SDK, exporter, sampler hoặc Resource.

```java
public final class BatchProcessor {
    private final Tracer tracer;
    private final TextMapPropagator propagator;

    public BatchProcessor(OpenTelemetry openTelemetry) {
        this.tracer = openTelemetry.getTracer(
            "com.example.batch", "1.0.0");
        this.propagator = openTelemetry.getPropagators()
            .getTextMapPropagator();
    }

    public void process(List<IncomingMessage> messages) {
        // Extract source contexts, create batch span with links,
        // then process the messages.
    }
}
```

Trong ứng dụng Spring Boot, có thể inject bean `OpenTelemetry` do Java Agent adapter hoặc Spring Boot starter cung cấp. Trong thư viện framework-neutral, constructor nhận API giúp ứng dụng kiểm soát SDK và exporter. Tránh gọi `GlobalOpenTelemetry.get()` ở sâu trong code thư viện nếu có thể inject dependency; cách này làm rõ ownership và giúp test dễ hơn.

Không thêm dependency tới `opentelemetry-sdk` nếu thư viện chỉ cần API. Dùng `opentelemetry-api` để tạo tracer/span và để ứng dụng chủ sở hữu SDK quyết định exporter, sampler, Resource, span limits và lifecycle. Nếu thư viện cần instrumentation module cụ thể, tách adapter theo integration thay vì buộc mọi ứng dụng phụ thuộc một framework.

## 14. Xử lý lỗi và kết thúc batch span

Batch span cần bao quanh phần công việc mà nó mô tả. Ghi nhận exception và status khi toàn bộ batch thất bại; nếu xử lý từng phần tử có thể thành công/thất bại độc lập, hãy xác định rõ status batch phản ánh kết quả tổng thể như thế nào.

```java
Span span = builder.startSpan();
try (Scope scope = span.makeCurrent()) {
    BatchResult result = processMessages(messages);
    span.setAttribute("batch.success_count", result.successCount());
    span.setAttribute("batch.failure_count", result.failureCount());

    if (result.failureCount() > 0) {
        span.setStatus(StatusCode.ERROR);
    }
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
```

Ví dụ coi batch có một phần tử thất bại là kết quả batch lỗi. Ứng dụng khác có thể coi partial success là trạng thái riêng và ghi attributes/event mà không đánh dấu toàn bộ span lỗi. Hãy dùng một quy ước nhất quán và tránh đưa nội dung message nhạy cảm vào exception event hoặc attributes.

Nếu tạo span con cho từng message, mỗi span con phải có scope riêng và được kết thúc trong `finally`. Không chia sẻ một `Scope` giữa nhiều thread hoặc đóng scope trên thread khác.

## 15. Kiểm thử span links cho batch nhiều nguồn

Unit test nên kiểm tra cấu trúc span và links, không chỉ xác nhận batch handler trả kết quả đúng. Có thể dùng in-memory span exporter của OpenTelemetry SDK testing để thu `SpanData`.

Một kịch bản test:

1. Tạo ba producer span có trace ID khác nhau.
2. Inject context của từng producer vào headers riêng của ba message.
3. Gửi cả ba message vào một batch handler.
4. Extract context của từng message bằng propagator.
5. Tạo batch span với `setNoParent()` và thêm links trước `startSpan()`.
6. Thu span data và xác nhận batch span có kind `CONSUMER`.
7. Xác nhận batch span là root theo thiết kế và không chọn ngẫu nhiên một producer làm parent.
8. Xác nhận links tham chiếu đúng ba trace ID/span ID nguồn.
9. Thêm một message không có header hoặc có header không hợp lệ; xác nhận không tạo link giả.
10. Thêm message lặp cùng context; xác nhận chính sách deduplication hoạt động.
11. Ném exception trong xử lý; xác nhận span được kết thúc và status/event phản ánh lỗi.
12. Thử batch vượt link limit; xác nhận hành vi drop/coarsen theo cấu hình SDK.

Với test sampling tùy chỉnh, xác nhận sampler nhận links đã thêm trước `startSpan()`. Nếu sampler quyết định dựa trên nguồn, kiểm tra cả trường hợp link sampled và unsampled.

## 16. Kiểm thử tích hợp với broker

Unit test trên Map không chứng minh broker thật giữ đúng headers. Cần integration test với client/broker đang triển khai:

- Producer instrumentation hoặc code inject ghi `traceparent`/`tracestate` vào đúng message.
- Broker giữ nguyên metadata theo quy tắc header của nó.
- Consumer đọc đúng message headers, kể cả encoding và header lặp.
- Batch nhận message từ nhiều producer trace khác nhau.
- Consumer span có links tới đúng context nguồn.
- Retry, redelivery và dead-letter path không làm mất hoặc gắn nhầm context.
- Các message thiếu context vẫn được xử lý theo chính sách và không làm batch thất bại ngoài ý muốn.

Nếu Java Agent hoặc messaging instrumentation đã tự inject/extract, không thêm một lớp thủ công ghi cùng headers nếu không có yêu cầu. Kiểm tra trace thực tế để tránh duplicate spans hoặc metadata bị ghi đè.

## 17. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Batch span chỉ có một parent dù nhận nhiều trace | Chọn message đầu tiên làm parent | Dùng root/current parent đúng ngữ nghĩa và links tới các nguồn |
| Không có links | Chưa extract context, context không hợp lệ hoặc không gọi `addLink()` | Kiểm tra headers, getter và `SpanContext.isValid()` |
| Sampler không thấy links | Thêm links sau khi span đã được tạo | Gọi `SpanBuilder.addLink()` trước `startSpan()` |
| Link trỏ sai trace | Dùng context hiện tại cho mọi message thay vì extract từng carrier | Extract riêng từng message với context nền sạch |
| Links bị lặp | Nhiều message mang cùng producer context | Deduplicate theo trace ID và span ID nếu phù hợp |
| Một batch span quá lớn | Link cho mọi message trong batch không giới hạn | Giới hạn batch/link count hoặc chia batch thành chunk |
| Trace UI không hiển thị liên kết | Backend/UI chưa hỗ trợ hiển thị span links hoặc query chưa mở link | Kiểm tra dữ liệu OTLP và khả năng backend |
| Link có nhưng không mở được trace nguồn | Trace nguồn không được sample/export hoặc đã hết retention | Kiểm tra sampling và retention; link không tạo lại span nguồn |
| Consumer span có parent không liên quan | Worker thread còn context cũ hoặc parent được chọn tùy tiện | Dùng `setNoParent()` cho batch độc lập hoặc parent được capture rõ ràng |
| Batch lỗi nhưng span vẫn OK | Không cập nhật status/event theo chính sách lỗi | Ghi exception/status hoặc attributes partial result phù hợp |

## 18. Quy trình thiết kế cho thư viện xử lý batch

Khi thêm tracing vào một thư viện Java nhận nhiều nguồn, thực hiện theo trình tự:

1. Xác định đơn vị thao tác: một message, một batch, một lần tổng hợp hay một workflow.
2. Xác định quan hệ nhân quả: có một parent thật hay nhiều nguồn độc lập?
3. Xác định carrier và propagator; extract context riêng cho từng message.
4. Lọc context không hợp lệ và deduplicate nguồn theo trace ID/span ID khi có ý nghĩa.
5. Chọn parent: producer context cho một message, current parent cho workflow sở hữu thao tác, hoặc root span cho batch độc lập.
6. Thêm links tới các nguồn phụ thuộc trước `startSpan()`.
7. Đặt span kind và attributes mô tả batch; không đưa payload hoặc ID nhạy cảm vào telemetry.
8. Chọn link limit và batch size phù hợp với ngân sách dữ liệu.
9. Xác định sampling strategy; cân nhắc tail sampling nếu quyết định phụ thuộc kết quả batch.
10. Kiểm thử trace tree, links, lỗi, retry, duplicate context và broker headers.

## 19. Nguyên tắc thiết kế

Parent–child dành cho quan hệ có một parent thực sự; span links dành cho quan hệ tham chiếu tới một hoặc nhiều nguồn mà không làm thay đổi cấu trúc trace. Với batch hoặc fan-in từ nhiều trace, extract context riêng từ từng message, tạo span có parent đúng ngữ nghĩa hoặc root span cho thao tác độc lập, rồi thêm links bằng `SpanBuilder.addLink()` trước `startSpan()`.

Giới hạn số links theo kích thước batch và span limits, loại bỏ context không hợp lệ, cân nhắc deduplicate, bảo vệ dữ liệu trong link attributes và kiểm tra sampling cũng như khả năng hiển thị của backend. Thư viện nên dùng OpenTelemetry API được inject và để ứng dụng sở hữu SDK/exporter. Cách thiết kế này giúp batch processing trong Java/Spring Boot thể hiện đầy đủ các nguồn liên quan mà không bóp méo quan hệ parent–child hoặc tạo nhiều span trùng cho cùng một thao tác.
