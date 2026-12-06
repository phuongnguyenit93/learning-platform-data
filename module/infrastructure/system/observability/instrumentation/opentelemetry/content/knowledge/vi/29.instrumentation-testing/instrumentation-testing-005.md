# Kiểm tra truyền ngữ cảnh qua HTTP, RPC và thông điệp

Trace context giúp các dịch vụ liên kết spans thành một trace xuyên suốt request. Khi ứng dụng Java/Spring Boot gọi HTTP API, thực hiện RPC hoặc gửi message qua broker, context cần được inject vào metadata của giao thức và extract ở phía nhận. Nếu một hop không truyền đúng `traceparent` hoặc context bị mất khi chuyển thread, trace có thể bị tách thành nhiều phần dù mọi service vẫn tạo spans riêng.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, ứng dụng Java/Spring Boot sử dụng OpenTelemetry để theo dõi request xuyên dịch vụ. Bài này hướng dẫn kiểm tra propagation qua HTTP, gRPC/RPC và messaging; xác minh trace parent-child, baggage và sampling flags; kiểm thử asynchronous boundaries, message batches, retry và dead-letter flows; đồng thời phân biệt lỗi propagation với lỗi instrumentation hoặc sampling.

## 1. Context propagation nối các spans như thế nào?

Một trace gồm nhiều spans có chung `trace_id`. Mỗi span có `span_id` riêng và có thể tham chiếu span cha. Khi service A gọi service B, client span ở A thường là parent của server span ở B. Service B tiếp tục tạo child spans cho database, RPC hoặc công việc nội bộ.

```mermaid
flowchart LR
    A[Service A: SERVER span] --> B[Service A: CLIENT span]
    B -->|trace context in headers| C[Service B: SERVER span]
    C --> D[Service B: INTERNAL span]
    C --> E[Service B: CLIENT span]
    E -->|trace context in headers| F[Service C: SERVER span]
```

Propagation không gửi toàn bộ span qua network. Nó truyền thông tin cần để service kế tiếp tiếp tục trace, thường gồm trace ID, span ID của caller, trace flags và tracestate. Service nhận dùng context đó làm parent khi tạo span mới.

Nếu context không được truyền, service nhận thường tạo một trace root mới. Nếu context bị thay bằng một trace khác, backend sẽ hiển thị các trace riêng biệt thay vì một luồng request thống nhất.

## 2. W3C Trace Context và Baggage

W3C Trace Context là định dạng propagation phổ biến. Hai HTTP headers chính:

| Header | Mục đích |
|---|---|
| `traceparent` | Mang version, trace ID, parent span ID và trace flags |
| `tracestate` | Mang vendor-specific tracing state theo định dạng W3C |

Một `traceparent` có dạng khái niệm:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Trong đó:

- `00` là version.
- Phần 32 ký tự tiếp theo là trace ID.
- Phần 16 ký tự tiếp theo là parent span ID.
- `01` trong trace flags biểu thị sampled flag được bật.

Khi service B tạo server span, span ID mới của B trở thành parent span ID được truyền tiếp sang service C. Trace ID được giữ nguyên trong cùng trace.

**Baggage** là tập key/value được propagate cùng context. Nó có thể mang thông tin phân loại như tenant tier hoặc rollout cohort nếu chính sách cho phép. Baggage không thay thế span attributes và không nên chứa password, token, email hoặc dữ liệu cá nhân. Mọi hop nhận baggage đều cần xem nó là dữ liệu đầu vào cần kiểm soát.

## 3. Cấu hình propagators trong OpenTelemetry Java

Java SDK dùng `ContextPropagators` và `TextMapPropagator` để inject/extract context qua carrier của từng giao thức. Với W3C Trace Context và Baggage, có thể cấu hình như sau:

```java
ContextPropagators propagators = ContextPropagators.create(
    TextMapPropagator.composite(
        W3CTraceContextPropagator.getInstance(),
        W3CBaggagePropagator.getInstance()
    )
);

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setMeterProvider(meterProvider)
    .setPropagators(propagators)
    .build();
```

Ví dụ minh họa phần cấu hình propagator; `tracerProvider` và `meterProvider` được tạo theo cấu hình SDK của ứng dụng. Với Java agent hoặc Spring Boot starter, propagators thường được cấu hình qua autoconfigure và environment/property. Kiểm tra cấu hình hiệu lực, ví dụ `OTEL_PROPAGATORS`, thay vì tạo thêm một SDK độc lập không được ứng dụng sử dụng.

Không nên tự parse hoặc ghép `traceparent` bằng string trong code nghiệp vụ. Dùng propagator của OpenTelemetry để xử lý validation, version và các quy tắc định dạng.

## 4. HTTP: inject context ở client và extract ở server

HTTP instrumentation tự động thường đảm nhiệm propagation cho các thư viện được hỗ trợ. Nếu ứng dụng dùng HTTP client hoặc transport tùy chỉnh chưa được auto-instrumentation hỗ trợ, cần inject context vào headers trước khi gửi và extract ở server.

### 4.1. Inject context vào HTTP headers

Ví dụ dùng `Map<String, String>` làm carrier:

```java
private static final TextMapSetter<Map<String, String>> HEADER_SETTER =
    (carrier, key, value) -> carrier.put(key, value);

void callRemoteService(HttpRequest request) {
    Map<String, String> headers = new HashMap<>();

    TextMapPropagator propagator =
        openTelemetry.getPropagators().getTextMapPropagator();
    propagator.inject(Context.current(), headers, HEADER_SETTER);

    sendRequest(request, headers);
}
```

Trong ví dụ, `Context.current()` chứa span đang active ở caller. Propagator ghi các header tương ứng vào carrier. HTTP client thật có thể dùng `HttpRequest.Builder.header(...)`, Apache HttpClient interceptor, OkHttp interceptor hoặc Spring `ClientHttpRequestInterceptor` để ghi headers vào request.

### 4.2. Extract context ở server

Server đọc headers rồi tạo span với context đã extract:

```java
private static final TextMapGetter<Map<String, String>> HEADER_GETTER =
    new TextMapGetter<>() {
        @Override
        public Iterable<String> keys(Map<String, String> carrier) {
            return carrier.keySet();
        }

        @Override
        public String get(Map<String, String> carrier, String key) {
            return carrier.get(key);
        }
    };

void handleRequest(Map<String, String> headers) {
    TextMapPropagator propagator =
        openTelemetry.getPropagators().getTextMapPropagator();
    Context parent = propagator.extract(Context.root(), headers, HEADER_GETTER);

    Span span = tracer.spanBuilder("POST /orders/{orderId}")
        .setParent(parent)
        .setSpanKind(SpanKind.SERVER)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        processOrder();
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR);
        throw error;
    } finally {
        span.end();
    }
}
```

Carrier getter cần xử lý key theo quy tắc của giao thức. HTTP header names không phân biệt chữ hoa/thường; nếu dùng một `Map` tự tạo, hãy chuẩn hóa key hoặc dùng map case-insensitive. Với server framework đã được auto-instrument, không tự tạo thêm server span cho cùng request vì có thể tạo spans trùng. Đoạn code trên dành cho transport tùy chỉnh hoặc minh họa nguyên lý.

Nếu không có context hợp lệ, propagator trả context không có remote span parent; server span trở thành root theo cấu hình builder. Không tự gán parent từ một trace ID không được xác thực hoặc từ dữ liệu query parameter.

## 5. Kiểm thử HTTP propagation

Một bài test propagation nên xác minh quan hệ trace/span, không chỉ xác minh header có tồn tại.

Quy trình kiểm thử:

1. Tạo một parent span trong service A và đặt nó làm current.
2. Inject context vào một carrier headers giả lập.
3. Xác nhận carrier có `traceparent` hợp lệ.
4. Extract context từ carrier ở phía service B.
5. Tạo server span với context đã extract.
6. Kết thúc cả hai spans và thu dữ liệu từ in-memory exporter.
7. Xác nhận hai spans có cùng trace ID và server span có parent span ID bằng span ID của client/parent được inject.

Ví dụ phần inject/extract:

```java
Map<String, String> headers = new TreeMap<>(String.CASE_INSENSITIVE_ORDER);
TextMapPropagator propagator = openTelemetry.getPropagators().getTextMapPropagator();

try (Scope ignored = parentSpan.makeCurrent()) {
    propagator.inject(Context.current(), headers, HEADER_SETTER);
}

Context extracted = propagator.extract(Context.root(), headers, HEADER_GETTER);
SpanContext remote = Span.fromContext(extracted).getSpanContext();

assertTrue(remote.isValid());
assertEquals(parentSpan.getSpanContext().getTraceId(), remote.getTraceId());
assertEquals(parentSpan.getSpanContext().getSpanId(), remote.getSpanId());
```

Đây là phần kiểm tra propagator. Integration test đầy đủ còn cần đi qua HTTP client/server thực tế để xác minh interceptor/filter đã gắn đúng carrier. Dùng in-memory exporter hoặc test instrumentation để kiểm tra `SpanData` và parent-child relation.

## 6. HTTP test cases cần có

| Trường hợp | Kết quả mong đợi |
|---|---|
| Có `traceparent` hợp lệ | Server span tiếp tục trace ID và tham chiếu remote parent |
| Không có `traceparent` | Server tạo trace mới theo sampler hiện hành |
| `traceparent` sai định dạng | Không crash request; context không hợp lệ bị bỏ qua theo propagator |
| Có `tracestate` | State hợp lệ được extract và propagate theo W3C rules |
| Có baggage được allowlist | Key/value được truyền đến service nhận |
| Baggage chứa key không được phép | Ingress policy loại hoặc bỏ key đó |
| Proxy chuyển tiếp request | Headers propagation cần thiết vẫn đến upstream |
| Retry HTTP request | Mỗi attempt có behavior span/context rõ ràng; không tạo parent ngẫu nhiên |
| Async HTTP client | Context caller được giữ qua callback/completion stage |

Kiểm tra cả trường hợp header bị proxy strip, đổi casing hoặc giới hạn kích thước. Không giả định mọi gateway đều forward tất cả headers.

## 7. RPC/gRPC: propagation qua metadata

gRPC thường mang context trong request metadata. OpenTelemetry Java instrumentation cho gRPC có thể tự inject/extract context qua client/server interceptors. Với RPC framework tùy chỉnh, dùng `TextMapPropagator` và carrier metadata.

Ví dụ khung dùng gRPC `Metadata`:

```java
private static final TextMapSetter<Metadata> METADATA_SETTER =
    (carrier, key, value) -> {
        Metadata.Key<String> metadataKey = Metadata.Key.of(
            key.toLowerCase(Locale.ROOT),
            Metadata.ASCII_STRING_MARSHALLER
        );
        carrier.put(metadataKey, value);
    };

private static final TextMapGetter<Metadata> METADATA_GETTER =
    new TextMapGetter<>() {
        @Override
        public Iterable<String> keys(Metadata carrier) {
            return carrier.keys();
        }

        @Override
        public String get(Metadata carrier, String key) {
            Metadata.Key<String> metadataKey = Metadata.Key.of(
                key.toLowerCase(Locale.ROOT),
                Metadata.ASCII_STRING_MARSHALLER
            );
            return carrier.get(metadataKey);
        }
    };
```

Client interceptor inject context vào metadata trước khi gọi RPC. Server interceptor extract metadata và đặt context làm parent cho server span. Cần kiểm tra metadata key format, ASCII/binary metadata rules và giới hạn metadata của gRPC. Các header W3C như `traceparent`, `tracestate` và `baggage` là text metadata; không tự chuyển chúng thành binary metadata.

### 7.1. Client và server spans

Với một RPC thông thường:

- Client tạo span `SpanKind.CLIENT` trong service gọi.
- Client inject current context vào RPC metadata.
- Server extract context và tạo span `SpanKind.SERVER`.
- Server span trở thành parent của các internal/database spans phía server.

Nếu cả hai phía đều đã được gRPC auto-instrumentation, không thêm interceptors thủ công lần nữa nếu chúng tạo duplicate spans hoặc inject/extract hai lần. Kiểm tra trace bằng in-memory exporter hoặc backend để xác nhận chỉ có một client/server span tương ứng mỗi RPC.

### 7.2. RPC streaming

Với client/server streaming hoặc bidirectional streaming, context thường được thiết lập ở thời điểm mở RPC stream. Các message bên trong stream không nhất thiết cần tạo một trace mới hoặc inject header cho từng message. Nếu từng message là một đơn vị xử lý độc lập, hãy định nghĩa rõ message-level spans/links và không tạo quá nhiều spans cho từng chunk nhỏ không có giá trị vận hành.

Kiểm tra cancellation, deadline exceeded và stream retry. Span kết thúc khi RPC lifecycle kết thúc, không chỉ khi method khởi tạo stream trả về.

## 8. Kiểm thử RPC propagation

Test RPC nên chạy qua interceptor thật với in-process gRPC server/channel hoặc transport test tương đương:

1. Tạo server và channel trong cùng test process.
2. Gắn client/server tracing interceptors.
3. Tạo parent span trước khi gọi stub.
4. Gọi RPC và để server tạo child span.
5. Thu `SpanData` bằng in-memory exporter.
6. Kiểm tra client/server spans có cùng trace ID.
7. Kiểm tra server span parent ID trỏ đến client span ID.
8. Kiểm tra lỗi, deadline, cancellation và metadata propagation.

Nếu test chỉ gọi propagator với một `Metadata` object, nó mới xác minh serialization/extraction. Nó chưa chứng minh interceptor đã được cài đúng vào channel/server trong ứng dụng.

## 9. Messaging: context đi trong message headers/properties

Message broker như Kafka, RabbitMQ hoặc JMS không truyền context qua HTTP headers. Context được ghi vào metadata/header của message khi producer gửi, sau đó consumer đọc metadata và extract context trước khi xử lý.

```mermaid
flowchart TD
    A[Producer operation span] --> B[Inject trace context into message headers]
    B --> C[Broker stores message]
    C --> D[Consumer extracts context]
    D --> E[Consumer/process span]
    E --> F[Downstream operation]
```

Message body nên chứa dữ liệu nghiệp vụ. Trace context nên ở message headers/properties để không trộn telemetry metadata với schema nghiệp vụ và tránh làm thay đổi contract của payload.

### 9.1. Producer side

Trước khi publish, producer tạo span thích hợp, inject current context vào message headers và gửi message:

```java
Map<String, String> headers = new HashMap<>();
TextMapPropagator propagator = openTelemetry.getPropagators().getTextMapPropagator();

Span producerSpan = tracer.spanBuilder("orders publish")
    .setSpanKind(SpanKind.PRODUCER)
    .startSpan();

try (Scope scope = producerSpan.makeCurrent()) {
    propagator.inject(Context.current(), headers, HEADER_SETTER);
    broker.send(new Message(payload, headers));
} catch (RuntimeException error) {
    producerSpan.recordException(error);
    producerSpan.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    producerSpan.end();
}
```

Đoạn code là ví dụ khái niệm. Trong Kafka, RabbitMQ hoặc JMS, thay `Map` bằng header API tương ứng và bảo đảm inject xảy ra trước khi message được serialize/gửi.

### 9.2. Consumer side

Consumer extract context từ headers và tạo span cho thao tác nhận/xử lý:

```java
Context parent = propagator.extract(
    Context.root(),
    message.headers(),
    HEADER_GETTER
);

Span consumerSpan = tracer.spanBuilder("orders process")
    .setParent(parent)
    .setSpanKind(SpanKind.CONSUMER)
    .startSpan();

try (Scope scope = consumerSpan.makeCurrent()) {
    process(message.body());
} catch (RuntimeException error) {
    consumerSpan.recordException(error);
    consumerSpan.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    consumerSpan.end();
}
```

Nếu broker client đã được auto-instrument, consumer span và context extraction có thể đã được tạo tự động. Không thêm một consumer span thủ công cho cùng một processing operation nếu nó làm trace có hai spans trùng vai trò.

## 10. Message batches và span links

Một consumer có thể nhận nhiều messages trong một batch. Mỗi message có thể mang context từ một trace khác nhau. Chọn một message làm parent cho cả batch sẽ khiến các message còn lại bị gắn sai quan hệ.

Với batch chứa nhiều trace contexts độc lập, một cách biểu diễn phù hợp là tạo processing span mới và thêm links đến các span contexts nguồn:

```java
SpanBuilder builder = tracer.spanBuilder("orders batch process")
    .setNoParent()
    .setSpanKind(SpanKind.CONSUMER);

for (Message message : batch) {
    Context extracted = propagator.extract(
        Context.root(), message.headers(), HEADER_GETTER
    );
    SpanContext source = Span.fromContext(extracted).getSpanContext();
    if (source.isValid()) {
        builder.addLink(source);
    }
}

Span batchSpan = builder.startSpan();
try (Scope scope = batchSpan.makeCurrent()) {
    processBatch(batch);
} finally {
    batchSpan.end();
}
```

Links thể hiện quan hệ giữa batch operation và các message traces mà không giả vờ rằng toàn bộ batch có cùng một parent. Với một message đơn lẻ, parent-child có thể phù hợp; với batch, fan-in hoặc fan-out, hãy chọn semantics theo mô hình xử lý và semantic conventions đang dùng.

## 11. Kiểm thử messaging propagation

Test cần kiểm tra cả header carrier và lifecycle broker:

1. Producer tạo span và inject context vào message headers.
2. Serialize message theo định dạng thật của broker client.
3. Gửi qua broker test hoặc embedded/in-memory broker phù hợp.
4. Consumer nhận message và extract context từ headers sau deserialize.
5. Consumer tạo processing span hoặc span links.
6. Kiểm tra trace ID, parent ID hoặc links trong `SpanData`.
7. Kiểm tra headers không bị serializer, middleware hoặc broker plugin loại bỏ.

Các trường hợp quan trọng:

- Message có header context hợp lệ.
- Message cũ không có propagation headers.
- Header bị lỗi hoặc có kiểu dữ liệu không hỗ trợ.
- Consumer nhận batch gồm nhiều trace IDs.
- Message retry hoặc redelivery.
- Message chuyển sang dead-letter queue (DLQ).
- Producer và consumer chạy trên hai process riêng.
- Consumer xử lý message bất đồng bộ sau khi callback nhận message kết thúc.

Với retry/redelivery, quyết định tạo span cho mỗi lần attempt hay giữ một operation span dài phải phản ánh đúng semantics của broker và consumer. Không ghi đè context gốc của message bằng context không liên quan khi re-publish.

## 12. Context propagation qua asynchronous boundaries

Ngay cả khi headers được inject/extract đúng, context vẫn có thể mất bên trong một process khi công việc chuyển sang thread khác. Java `Context.current()` gắn với execution context; không nên giả định mọi executor hoặc callback tự truyền context.

Có thể capture context và wrap task:

```java
Context captured = Context.current();

executor.execute(captured.wrap(() -> {
    Span span = tracer.spanBuilder("async task")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();
    try (Scope scope = span.makeCurrent()) {
        performAsyncWork();
    } finally {
        span.end();
    }
}));
```

Với `CompletableFuture`, executor tùy chỉnh, `@Async` hoặc Reactor, dùng instrumentation/context integration tương thích với framework. Đừng tự lưu `Context` của request trong singleton field; request đồng thời có thể ghi đè context của nhau hoặc làm rò rỉ context giữa users.

### 12.1. Kiểm tra context leakage

Test song song hai requests có trace IDs khác nhau. Mỗi async task phải tiếp tục đúng trace của request đã tạo nó. Nếu task A xuất hiện dưới trace B, có thể context bị lưu trong mutable shared state hoặc không được attach/detach đúng cách.

Kiểm tra cả thread reuse trong pool: task kết thúc phải khôi phục context trước đó. Sử dụng `try (Scope scope = context.makeCurrent())` để scope được đóng ngay cả khi có exception.

## 13. Sampling và trace flags qua các giao thức

W3C `traceparent` mang trace flags, trong đó sampled bit là một tín hiệu cho các dịch vụ downstream. Với parent-based sampling, quyết định parent có thể ảnh hưởng đến việc tạo/export spans con.

Kiểm tra:

- Client và server dùng propagator tương thích.
- Sampled flag được giữ khi inject/extract.
- SDK sampler không vô tình tạo trace mới hoặc bỏ parent.
- Tail sampling ở Collector nhận đủ spans và dùng trace-aware routing.
- Message consumer có xử lý trace đã sampled/unsampled theo policy dự kiến.

Trace flags không phải bằng chứng bảo mật và không bảo đảm backend lưu trace. Nếu SDK head sampling loại trace, span có thể không được export. Nếu Collector tail sampling loại trace sau khi nhận, receiver có thể đã accepted spans nhưng backend vẫn không có trace cuối cùng.

Không ép sampled flag thành `01` chỉ để làm trace xuất hiện. Sampling cần được quản lý bằng sampler/policy, có tính đến throughput và chi phí.

## 14. Baggage propagation và ranh giới tin cậy

Baggage có thể lan truyền qua HTTP, RPC và message headers. Mỗi hop có thể nhận các key/value từ client hoặc service không hoàn toàn đáng tin cậy.

Nguyên tắc:

- Chỉ propagate keys đã allowlist.
- Không đưa password, token, cookie, email hoặc dữ liệu cá nhân vào baggage.
- Giới hạn tổng kích thước baggage và số entries.
- Xóa hoặc chuẩn hóa baggage tại ingress nếu đến từ client bên ngoài.
- Không dùng baggage làm cơ chế authorization hoặc tenant isolation.
- Không tự động chuyển mọi baggage entries thành span/metric attributes.

Nếu một gateway nhận baggage từ Internet, nó nên kiểm tra và lọc trước khi forward đến service nội bộ. Collector redaction không thể ngăn baggage đã đi qua các services trước Collector.

## 15. Kiểm tra propagation trong Java với in-memory exporter

Trong test, dùng `InMemorySpanExporter` để thu spans đã kết thúc và kiểm tra quan hệ. Ví dụ khung setup:

```java
InMemorySpanExporter exporter = InMemorySpanExporter.create();

SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .addSpanProcessor(SimpleSpanProcessor.create(exporter))
    .setSampler(Sampler.alwaysOn())
    .build();

OpenTelemetrySdk openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .setPropagators(ContextPropagators.create(
        TextMapPropagator.composite(
            W3CTraceContextPropagator.getInstance(),
            W3CBaggagePropagator.getInstance()
        )
    ))
    .build();
```

Các class testing exporter thường nằm trong OpenTelemetry SDK testing artifact; chỉ dùng trong test scope. Nếu test metrics đồng thời, tạo MeterProvider/reader test riêng hoặc thêm provider phù hợp vào SDK builder.

Sau khi chạy request, lấy `exporter.getFinishedSpanItems()` và xác minh:

- Parent và child có cùng trace ID.
- Child `parentSpanId` khớp span ID của parent.
- Span kind đúng với client/server/producer/consumer.
- Baggage hoặc attributes cần thiết có mặt nhưng không chứa dữ liệu cấm.
- Không có duplicate spans do auto-instrumentation và manual instrumentation cùng hoạt động.

## 16. Ma trận test theo giao thức

| Giao thức/flow | Điểm inject | Điểm extract | Bằng chứng cần kiểm tra |
|---|---|---|---|
| HTTP client → server | Request headers | Server request headers | Client/server spans cùng trace ID; parent ID đúng |
| gRPC client → server | RPC metadata | Server metadata | Interceptors hoạt động và metadata được giữ |
| Producer → broker → consumer | Message headers/properties | Consumer message headers/properties | Context còn sau serialize/deserialize |
| Batch consumer | Mỗi message header | Extract từng message | Consumer span có links đến từng source context |
| Async task trong process | Capture current Context | Wrap/attach task | Task tiếp tục trace đúng, không leak giữa requests |
| Retry/DLQ | Context gốc trong message | Consumer/re-publisher | Quan hệ attempt/retry được thể hiện rõ |

Mỗi giao thức nên có unit test cho propagator carrier và integration test qua transport thật. Unit test chứng minh inject/extract; integration test chứng minh interceptor, middleware, broker headers và runtime configuration đã được nối đúng.

## 17. Troubleshooting khi trace bị đứt

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Mỗi service tạo trace ID khác nhau | Header bị strip hoặc không inject/extract | Kiểm tra `traceparent` qua từng hop |
| Server span là root | Không có context hợp lệ hoặc server không extract | Kiểm tra middleware/interceptor và carrier getter |
| HTTP hoạt động nhưng gRPC bị đứt | Metadata interceptor thiếu hoặc key sai | Kiểm tra client/server interceptors và gRPC metadata |
| Producer và consumer có trace riêng | Context không nằm trong message headers hoặc header mất khi serialize | Kiểm tra message carrier và broker integration |
| Batch trace có parent sai | Chọn một message làm parent cho nhiều nguồn | Dùng links cho nhiều source contexts |
| Async spans không thuộc request | Context không được truyền qua executor/reactive boundary | Dùng Context wrapping/instrumentation tương thích |
| Trace có ID nhưng không thấy backend | Sampling hoặc export pipeline loại trace | Kiểm tra SDK sampler và Collector tail sampling |
| Baggage không đến downstream | Propagator không bật hoặc ingress policy xóa key | Kiểm tra propagators và allowlist |
| Duplicate client/server spans | Auto instrumentation và manual spans cùng tạo một operation | Chọn một cơ chế instrumentation cho mỗi boundary |
| Context lẫn giữa requests | Context lưu trong shared mutable state hoặc scope không đóng | Kiểm tra scope lifecycle và concurrency tests |
| Header có traceparent nhưng parent sai | Inject từ context không phải current request | Kiểm tra thời điểm capture/inject và parent context |

## 18. Quy trình kiểm thử end-to-end

1. Chọn một request HTTP, một RPC call và một message flow có thể tái tạo.
2. Xác nhận `ContextPropagators` chứa W3C Trace Context và baggage theo policy.
3. Tạo parent span và ghi lại trace ID/span ID trong test.
4. Kiểm tra carrier headers/metadata/message properties sau inject.
5. Kiểm tra headers/metadata còn nguyên sau proxy, RPC interceptor hoặc broker serialize/deserialize.
6. Extract context ở service nhận và tạo server/consumer span.
7. Kiểm tra trace ID, parent span ID hoặc span links trong exported `SpanData`.
8. Thử thiếu/sai header, sampled/unsampled context và baggage không được phép.
9. Thử async executor, concurrent requests, retry, batch và DLQ.
10. Xác nhận sampling policy không loại dữ liệu ngoài dự kiến.
11. Chạy integration test với Collector/backend staging để xác minh trace thực sự được export.
12. Kiểm tra không có duplicate spans và không lộ dữ liệu nhạy cảm trong baggage/headers.

## 19. Những điểm cần ghi nhớ

- Propagation truyền trace context qua headers/metadata; nó không gửi toàn bộ span qua network.
- W3C `traceparent` giữ trace ID, caller span ID và trace flags; `tracestate` mang vendor state.
- Dùng `TextMapPropagator` để inject/extract thay vì tự parse `traceparent`.
- HTTP dùng headers, gRPC/RPC dùng metadata, messaging dùng message headers/properties.
- Client/server và producer/consumer spans cần có parent/context đúng; batch nhiều nguồn thường phù hợp với span links.
- Async executor/reactive boundaries cần giữ Context đúng và đóng Scope sau khi xử lý.
- Sampling flags không bảo đảm trace được backend lưu; cần kiểm tra SDK và Collector sampling.
- Baggage cần allowlist, giới hạn kích thước và lọc tại trust boundaries.
- Unit test propagator chưa đủ; cần integration test qua HTTP/RPC/broker thật.
- Dùng in-memory exporter để xác minh trace ID, parent ID, span kind và duplicate spans.
- Kiểm tra retry, redelivery, batch và DLQ vì chúng làm thay đổi quan hệ giữa producer và consumer.
- Không tạo manual spans trùng với auto-instrumentation đã hoạt động.
