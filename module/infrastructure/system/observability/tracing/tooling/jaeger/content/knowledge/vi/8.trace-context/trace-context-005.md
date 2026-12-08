# Giữ ngữ cảnh khi chuyển luồng, dùng executor hoặc xử lý bất đồng bộ

## Mục tiêu và bối cảnh

Một request vào Spring Boot có thể bắt đầu trong HTTP server thread, gọi một dịch vụ khác bằng HTTP client, chuyển công việc sang `ExecutorService`, tạo `CompletableFuture`, chạy `@Async` hoặc đưa message vào queue để worker xử lý sau. Trace chỉ thể hiện đầy đủ hành trình nếu các thao tác tiếp tục giữ đúng trace context.

Trong OpenTelemetry, context chứa thông tin đi kèm thao tác hiện tại, quan trọng nhất với tracing là span hiện hành và trace context. Context thường được lưu theo cơ chế gắn với thread trong Java. Khi code chuyển sang một thread khác, thread pool có thể không mang context của request ban đầu. Kết quả là span bất đồng bộ có thể trở thành root span mới, không có parent, hoặc bị gắn nhầm vào request khác nếu context không được khôi phục đúng cách.

Bài học này tập trung vào việc giữ context trong cùng một tiến trình khi chuyển thread, và truyền context qua ranh giới tiến trình khi dùng messaging. Các ví dụ áp dụng cho Java, Spring Boot và Jaeger v2: ứng dụng dùng OpenTelemetry API/SDK hoặc Micrometer Tracing để tạo span, export OTLP đến Jaeger và kiểm tra trace có quan hệ cha-con đúng.

## Context, Span và Scope trong OpenTelemetry Java

`Context` là đối tượng bất biến mang các giá trị gắn với thao tác hiện tại. Trong tracing, nó thường mang span hiện hành; có thể chứa thêm baggage và dữ liệu context do instrumentation sử dụng. Khi tạo span con, SDK sử dụng span trong context hiện tại làm parent theo quy tắc sampling và span creation.

Ba API cần nắm:

- `Context.current()` trả về context đang active trên luồng thực thi hiện tại.
- `context.with(span)` tạo một context mới có span được chỉ định, không sửa context cũ.
- `context.makeCurrent()` đặt context thành context hiện hành trong phạm vi một `Scope`; đóng Scope sẽ khôi phục context trước đó.

Ví dụ tạo span và đặt nó làm current:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

void validateOrder(Tracer tracer) {
    Span span = tracer.spanBuilder("order.validate").startSpan();
    try (Scope scope = span.makeCurrent()) {
        // Các span được tạo trong phạm vi này có thể lấy span hiện tại làm parent.
        validateItems();
    } catch (RuntimeException error) {
        span.recordException(error);
        throw error;
    } finally {
        span.end();
    }
}
```

`makeCurrent()` không tự tạo span và cũng không truyền context sang thread khác. Nó chỉ đặt context đã có làm current trên thread hiện tại trong một phạm vi có kiểm soát. `try-with-resources` rất quan trọng: khi Scope được đóng, context trước đó được khôi phục kể cả khi code ném exception.

Không giữ `Scope` mở qua nhiều thread hoặc qua một khoảng bất đồng bộ chưa hoàn tất. Scope gắn với thread nơi nó được mở; đóng ở thread khác có thể gây lỗi hoặc làm hỏng trạng thái context của thread. Khi chuyển thread, hãy truyền `Context` và mở Scope mới trong thread đích.

## Vì sao context dễ mất khi dùng thread pool?

Giả sử một request chạy trên thread `http-nio-8080-exec-1`, context hiện tại chứa span `GET /orders`. Ứng dụng submit một task vào pool `order-worker-2`. Thread worker là thread được tái sử dụng; nó không tự động thừa hưởng ThreadLocal của thread gửi task.

```text
HTTP thread                         Worker thread
GET /orders                        order-worker-2
Context = span A                   Context = root / context cũ
       |
       +---- submit(task) --------> chạy task
                                    tạo span B
                                    B có thể không có parent A
```

Nếu task tạo span mà không khôi phục context, span mới có thể bắt đầu trace riêng. Nếu một thư viện tự giữ ThreadLocal và không dọn dẹp, thread pool còn có nguy cơ mang context cũ sang task của request tiếp theo. Vì vậy, propagation phải vừa **capture context ở nơi submit**, vừa **restore context ở nơi thực thi**, rồi khôi phục trạng thái thread sau khi task kết thúc.

## Dùng Context.wrap hoặc Context.taskWrapping cho Executor

OpenTelemetry Java cung cấp các wrapper để truyền context qua task bất đồng bộ. Cách đơn giản nhất là capture context hiện tại rồi bọc `Runnable` hoặc `Callable` trước khi submit.

```java
import io.opentelemetry.context.Context;
import java.util.concurrent.ExecutorService;

void scheduleWork(ExecutorService executor) {
    Context parentContext = Context.current();

    executor.submit(parentContext.wrap(() -> {
        // Context của request tại thời điểm submit được đặt làm current ở đây.
        performAsyncWork();
    }));
}
```

`Context.wrap(Runnable)` trả về task khi chạy sẽ đặt context đã capture làm current, thực thi phần thân và khôi phục context cũ sau đó. Cách này phù hợp khi cần bọc một task cụ thể hoặc muốn kiểm soát rõ thời điểm capture.

Nếu muốn mọi task submit qua một executor đều tự động mang context của thread gửi, có thể bọc executor một lần:

```java
import io.opentelemetry.context.Context;
import java.util.concurrent.Executor;

Executor contextAwareExecutor = Context.taskWrapping(rawExecutor);
```

Sau đó submit task như bình thường:

```java
contextAwareExecutor.execute(() -> {
    performAsyncWork();
});
```

Wrapper chụp context ở thời điểm `execute` được gọi và khôi phục nó khi task chạy. Có thể dùng overload tương ứng cho `ExecutorService` hoặc `ScheduledExecutorService` trong OpenTelemetry Context API. Nên tạo wrapper một lần khi khởi tạo executor, tránh bọc lặp nhiều tầng trong mỗi request.

## Giữ context trong CompletableFuture

`CompletableFuture` thường chạy callback trên thread hoàn tất future hoặc trên executor được chỉ định. Khi dùng `supplyAsync`, `runAsync` hay các stage `thenApplyAsync`, cần bảo đảm callback chạy với context của request đã đăng ký công việc.

Ví dụ capture context và bọc `Supplier`:

```java
import io.opentelemetry.context.Context;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

CompletableFuture<Order> loadOrderAsync(Executor executor) {
    Context requestContext = Context.current();

    return CompletableFuture.supplyAsync(
            requestContext.wrapSupplier(() -> loadOrder()),
            executor);
}
```

Với một chuỗi nhiều stage, mỗi callback bất đồng bộ cần chạy trong context mong muốn. Có thể capture một lần và bọc các hàm:

```java
Context requestContext = Context.current();

CompletableFuture.supplyAsync(
        requestContext.wrapSupplier(this::loadOrder), executor)
    .thenApplyAsync(
        requestContext.wrapFunction(this::calculateTotal), executor)
    .thenAcceptAsync(
        requestContext.wrapConsumer(this::publishResult), executor);
```

Không nên mặc định mọi stage của `CompletableFuture` đều dùng cùng một thread. `thenApply` có thể chạy trên thread hoàn tất stage trước; `thenApplyAsync` không chỉ định executor có thể dùng `ForkJoinPool.commonPool()`. Nếu cần kiểm soát propagation và tài nguyên, chỉ định executor phù hợp và bọc callback theo context cần giữ.

Một lựa chọn khác là dùng executor đã được `Context.taskWrapping` bọc. Khi callback được submit qua executor này, context ở thời điểm submit được capture. Với chuỗi future phức tạp, hãy xác định rõ context cần giữ là context tại thời điểm đăng ký callback hay context của stage trước, rồi kiểm tra trace thực tế.

## Tích hợp với Spring `@Async`

`@Async` chuyển phương thức sang `TaskExecutor` khác. Nếu task cần tiếp tục trace của request gọi nó, executor phải có cơ chế truyền context. Có hai hướng phổ biến: dùng OpenTelemetry Context wrapper trực tiếp hoặc dùng Spring/Micrometer Context Propagation.

### TaskDecorator dùng OpenTelemetry Context

Spring `TaskDecorator` cho phép bọc task ngay trước khi executor thực thi. Với ứng dụng sử dụng OpenTelemetry Context, có thể capture context tại thời điểm task được submit:

```java
import io.opentelemetry.context.Context;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskDecorator;

@Configuration
class AsyncTracingConfiguration {

    @Bean
    TaskDecorator tracingTaskDecorator() {
        return task -> Context.current().wrap(task);
    }
}
```

Gắn decorator vào `ThreadPoolTaskExecutor` được dùng bởi `@Async`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class AsyncExecutorConfiguration {

    @Bean(name = "applicationTaskExecutor")
    ThreadPoolTaskExecutor applicationTaskExecutor(TaskDecorator tracingTaskDecorator) {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(500);
        executor.setThreadNamePrefix("application-async-");
        executor.setTaskDecorator(tracingTaskDecorator);
        executor.initialize();
        return executor;
    }
}
```

Đảm bảo bean executor thực sự được Spring dùng cho `@Async`; nếu có nhiều executor, chỉ rõ qualifier trong `@Async("applicationTaskExecutor")`. TaskDecorator này truyền OpenTelemetry `Context` trực tiếp. Nó không tự truyền mọi ThreadLocal tùy chỉnh của ứng dụng.

### TaskDecorator dùng Micrometer Context Propagation

Spring Framework cung cấp `ContextPropagatingTaskDecorator` để capture và restore các giá trị đã đăng ký trong Micrometer Context Propagation. Hướng này hữu ích trong ứng dụng Spring Boot sử dụng Micrometer Observation/Tracing hoặc có nhiều loại context cần truyền.

```java
import org.springframework.core.task.TaskDecorator;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;

@Bean
TaskDecorator contextPropagatingTaskDecorator() {
    return new ContextPropagatingTaskDecorator();
}
```

Decorator chỉ truyền được những giá trị có `ThreadLocalAccessor` được đăng ký trong `ContextRegistry`. Hãy xác nhận bridge/tracing integration của ứng dụng đã đăng ký accessor tương ứng cho context cần truyền. Không giả định mọi ThreadLocal hoặc mọi OpenTelemetry context đều tự động được sao chép chỉ vì đã thêm decorator.

Chọn một cơ chế propagation nhất quán cho executor. Nếu vừa bọc task bằng `Context.current().wrap` vừa áp dụng decorator khác cho cùng context, cần hiểu rõ thứ tự capture/restore để tránh ghi đè hoặc tạo wrapper không cần thiết.

## Giữ context trong Reactor và pipeline reactive

Reactor có thể chạy các operator trên nhiều scheduler và thread khác nhau. Reactor Context là cơ chế context gắn với subscription, không phải ThreadLocal thông thường. Vì vậy, việc gọi `Context.current()` trong một callback bất kỳ không bảo đảm nhận được span của request nếu context chưa được bridge vào thread hiện tại.

Với Spring WebFlux hoặc Reactor:

- Ưu tiên dùng instrumentation tương thích với phiên bản Reactor/Spring đang chạy, chẳng hạn OpenTelemetry Java agent hoặc tích hợp Micrometer Observation/Context Propagation.
- Giữ dữ liệu theo subscription trong Reactor Context; không lưu trace context vào biến static hoặc ThreadLocal tự quản lý.
- Nếu bật chế độ automatic context propagation của Reactor/Micrometer, xác nhận các accessor cần thiết đã được đăng ký và kiểm tra overhead.
- Tránh tự gọi `makeCurrent()` quanh thao tác trả về một `Mono`/`Flux` rồi đóng Scope ngay lập tức. Pipeline thường thực thi sau đó, nên Scope đã đóng trước khi callback chạy.
- Với callback ngoài pipeline hoặc API bất đồng bộ của thư viện, dùng instrumentation hoặc wrapper được hỗ trợ để capture/restore context tại đúng thời điểm thực thi.

Reactor Context và OpenTelemetry Context là hai abstraction khác nhau. Cần có cầu nối giữa chúng; chỉ vì cả hai cùng mang metadata không có nghĩa chúng tự đồng bộ trong mọi scheduler.

## Truyền context qua message broker

Khi producer gửi message và consumer xử lý trên một tiến trình khác, ThreadLocal không thể đi theo message qua mạng. Ứng dụng phải inject trace context vào metadata/header của message. Consumer extract header để khôi phục parent context hoặc tạo quan hệ span link theo mô hình messaging.

OpenTelemetry dùng `TextMapPropagator` để inject/extract context vào một carrier. Ví dụ dưới đây dùng `Map<String, String>` để minh họa; Kafka headers, AMQP properties hoặc metadata của broker có thể được dùng làm carrier thực tế.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.propagation.TextMapPropagator;
import java.util.HashMap;
import java.util.Map;

Map<String, String> headers = new HashMap<>();
TextMapPropagator propagator = openTelemetry.getPropagators().getTextMapPropagator();

propagator.inject(Context.current(), headers,
        (carrier, key, value) -> carrier.put(key, value));
```

Với propagator W3C Trace Context, carrier có thể chứa `traceparent` và `tracestate`; nếu bật baggage, có thể có thêm header `baggage`. Không tự tạo hoặc sửa `traceparent` bằng chuỗi thủ công nếu đã có propagator.

Consumer extract context trước khi xử lý:

```java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapPropagator;
import java.util.Map;

Context extracted = propagator.extract(
        Context.root(),
        headers,
        (carrier, key) -> carrier.get(key));

try (Scope scope = extracted.makeCurrent()) {
    processMessage();
}
```

Trong ứng dụng thực tế, nên tạo consumer span phù hợp với semantic conventions của messaging và đặt extracted context làm parent hoặc link theo mô hình xử lý. Với batch consumer, một batch có thể chứa message từ nhiều trace khác nhau; khi đó span xử lý batch có thể cần links đến các context của message thay vì chọn tùy tiện một message làm parent.

Nếu dùng Java agent hoặc instrumentation thư viện Kafka/RabbitMQ đã hỗ trợ, agent thường tự inject/extract context. Không nên vừa bật auto-instrumentation vừa tự inject/extract cùng header nếu chưa xác định cách tích hợp, vì có thể gây duplicate span hoặc ghi đè context.

## W3C Trace Context và Baggage

W3C Trace Context định nghĩa header truyền định danh trace và span qua HTTP. `traceparent` chứa version, trace ID, parent span ID và trace flags; `tracestate` có thể mang thông tin vendor. OpenTelemetry propagator đọc các header này để tiếp tục trace trong tiến trình nhận.

Ví dụ header minh họa:

```http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
```

Không hardcode giá trị trên trong ứng dụng. Propagator sẽ tạo giá trị tương ứng từ context hiện tại và parse header đến. Khi nhận một trace context hợp lệ, SDK có thể tạo span con mang cùng `trace_id` và parent span ID bằng span đã truyền.

Baggage là metadata key-value được truyền theo context, thường dùng để mang thông tin phân loại xuyên dịch vụ. Baggage không thay thế span attributes và có thể được gửi qua nhiều dịch vụ, vì vậy không đưa password, token, dữ liệu cá nhân hoặc payload nhạy cảm vào baggage. Chỉ truyền các key cần thiết, giới hạn kích thước và kiểm soát việc forward qua ranh giới tin cậy.

## Kiểm tra propagation trong Jaeger

Jaeger không thể tự sửa một trace context đã bị mất ở phía ứng dụng. Khi mở trace, hãy kiểm tra:

- Span gốc có `service.name` đúng và có span con được tạo bởi task bất đồng bộ hay không.
- Span async có cùng `trace_id` với span gọi hay trở thành trace riêng.
- `parent_span_id` của span async có trỏ đến span dự kiến không.
- Lời gọi HTTP downstream có cặp client/server span và cùng trace ID không.
- Message consumer có liên kết với producer context qua parent hoặc span link đúng mô hình không.
- Các span có bị duplicate do agent và instrumentation thủ công cùng hoạt động không.

Một trace mẫu khi context được giữ đúng:

```text
checkout-service  SERVER  POST /checkout
  |
  +-- checkout-service  INTERNAL  reserve-inventory
  |     |
  |     +-- inventory-service  CLIENT  POST /reserve
  |           |
  |           +-- inventory-service  SERVER  POST /reserve
  |
  +-- checkout-service  INTERNAL  async.calculate-total
```

Span `async.calculate-total` chạy trên worker thread nhưng vẫn nằm dưới span của checkout. Nếu span đó có `trace_id` khác hoặc không có parent dự kiến, kiểm tra thời điểm capture context và executor wrapper. Nếu span downstream thành trace riêng, kiểm tra propagation header, client instrumentation và server extraction.

## Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| Span async trở thành root span mới | Context không được capture trước khi submit task | Dùng `Context.wrap`, `Context.taskWrapping` hoặc TaskDecorator phù hợp. |
| Span async gắn vào request trước đó | Thread pool giữ ThreadLocal cũ do Scope không được đóng | Dùng `try-with-resources`, bảo đảm wrapper restore context sau task. |
| `@Async` mất parent span | TaskExecutor không có decorator hoặc decorator không áp dụng cho executor thực tế | Kiểm tra bean qualifier và cấu hình `TaskDecorator`. |
| `CompletableFuture` mất context ở một stage | Callback chạy trên common pool hoặc thread hoàn tất future | Chỉ định executor và wrap callback với context đã capture. |
| Reactor trace đứt sau `publishOn`/`subscribeOn` | Nhầm Reactor Context với ThreadLocal current context | Dùng agent/bridge hỗ trợ Reactor và kiểm tra context propagation mode. |
| Producer có trace nhưng consumer tạo trace mới | Không inject header hoặc consumer không extract | Kiểm tra `traceparent`, propagator và instrumentation messaging. |
| Batch consumer gắn mọi message vào một parent sai | Batch có nhiều message thuộc các trace khác nhau | Dùng span links hoặc mô hình parent phù hợp với semantic conventions. |
| Có hai nhánh span cho cùng lời gọi | Auto-instrumentation và instrumentation thủ công cùng chạy | Chọn một cơ chế instrument cho cùng operation. |
| Baggage hoặc attributes chứa dữ liệu nhạy cảm | Truyền metadata không được kiểm soát | Xóa key nhạy cảm, giới hạn baggage và lọc tại ranh giới tin cậy. |

## Quy trình thực hành kiểm chứng

1. Tạo một endpoint Spring Boot bắt đầu span `POST /checkout`.
2. Trong request, submit một `Runnable` qua executor đã bọc bằng `Context.taskWrapping` hoặc `Context.current().wrap`.
3. Trong task, tạo span `checkout.async-work` và kết thúc span trong `finally`.
4. Tạo một lời gọi HTTP downstream qua client đã được instrument, hoặc gửi message có propagation header.
5. Mở Jaeger UI và tìm trace theo service `checkout-service`.
6. Xác nhận async span có cùng trace ID, quan hệ parent-child đúng và downstream span tiếp tục cùng trace.
7. Chạy lại với executor chưa bọc để quan sát sự khác biệt; không dùng kết quả thử nghiệm thiếu propagation làm cấu hình production.
8. Gửi nhiều request đồng thời để phát hiện context bị rò rỉ giữa các task của thread pool.

Khi kiểm tra concurrency, không chỉ xác nhận một trace thành công. Hãy xác nhận span của request A không xuất hiện dưới trace của request B, đặc biệt khi dùng thread pool tái sử dụng. Mỗi Scope phải được đóng và mỗi callback phải capture đúng context của request sở hữu công việc.

## Nguyên tắc vận hành

- Capture context ở thread đang sở hữu request trước khi submit task.
- Restore context trong thread thực thi bằng wrapper hoặc Scope có vòng đời rõ ràng.
- Đóng Scope trong `finally` hoặc try-with-resources để tránh rò context qua thread pool.
- Dùng `Context.taskWrapping` cho executor dùng chung hoặc `Context.wrap` cho từng task cần kiểm soát riêng.
- Với `CompletableFuture`, chỉ định executor và wrap từng callback bất đồng bộ khi cần giữ context cụ thể.
- Với Spring `@Async`, cấu hình đúng TaskExecutor và TaskDecorator; xác nhận accessor/bridge nếu dùng Micrometer Context Propagation.
- Với Reactor, tôn trọng Reactor Context và dùng instrumentation/bridge tương thích thay vì giữ Scope qua ranh giới reactive.
- Với messaging, inject context vào carrier khi publish và extract khi consume; dùng links khi một consumer batch xử lý nhiều trace.
- Dùng W3C Trace Context nhất quán, giới hạn baggage và không truyền dữ liệu nhạy cảm.
- Kiểm tra trace ID, parent span ID và span links trong Jaeger để xác nhận propagation thực tế.

## Ghi nhớ

OpenTelemetry Context trong Java thường gắn với thread hiện hành. Chuyển sang thread pool, `CompletableFuture` hoặc `@Async` không tự bảo đảm context được truyền. Hãy capture context ở nơi submit, khôi phục nó ở thread thực thi và đóng Scope để trả thread về trạng thái trước đó. Với Reactor, context gắn với subscription và cần bridge phù hợp; với message broker, phải inject/extract context qua header hoặc metadata vì ThreadLocal không đi qua mạng.

Jaeger hiển thị kết quả propagation mà ứng dụng gửi lên. Một trace có các span cùng `trace_id`, parent/links hợp lý và service attributes đúng là bằng chứng tốt cho thấy context đã được giữ qua các bước bất đồng bộ.

## Tài liệu tham khảo

- [OpenTelemetry Java – Context](https://opentelemetry.io/docs/languages/java/api/): Context, Scope và API truyền context trong Java.
- [OpenTelemetry Java – Instrumentation](https://opentelemetry.io/docs/languages/java/instrumentation/): tạo span, context và tích hợp instrumentation.
- [OpenTelemetry – Context propagation](https://opentelemetry.io/docs/concepts/context-propagation/): inject/extract context qua ranh giới dịch vụ.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): định dạng `traceparent` và `tracestate`.
- [Spring Framework – Context Propagation](https://docs.spring.io/spring-framework/reference/integration/observability.html): Micrometer Context Propagation và tích hợp observability trong Spring.
- [Spring Framework – Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `TaskExecutor`, `@Async` và `TaskDecorator`.
- [OpenTelemetry – Messaging Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/messaging/): quan hệ trace và span cho producer/consumer messaging.
