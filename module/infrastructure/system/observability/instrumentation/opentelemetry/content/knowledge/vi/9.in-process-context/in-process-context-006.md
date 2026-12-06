# Ngữ cảnh gắn với luồng và giới hạn của ThreadLocal

OpenTelemetry dùng `Context` để mang thông tin xuyên suốt một operation trong cùng tiến trình, chẳng hạn span hiện hành và Baggage. Trong ứng dụng Java, context hiện hành thường được lưu bằng cơ chế dựa trên `ThreadLocal`, nhờ đó các hàm lồng nhau có thể lấy span cha mà không phải truyền tham số qua mọi lời gọi. Cách này thuận tiện khi một operation chạy trên cùng thread, nhưng không tự bảo đảm context đi theo công việc được chuyển sang thread khác.

Với ứng dụng Java/Spring Boot thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, hiểu rõ ranh giới của ThreadLocal là điều kiện để traces không bị đứt khi dùng executor, `@Async`, `CompletableFuture`, Reactor hoặc tác vụ nền. Bài này trình bày mô hình Context trong tiến trình, cách mở và đóng Scope, giới hạn của thread-local storage, các cách capture/wrap task và sự khác biệt giữa truyền context nội bộ với propagation qua mạng.

## 1. Context trong OpenTelemetry là gì?

`Context` là một cấu trúc dữ liệu bất biến dùng để mang các giá trị liên quan đến quá trình thực thi. Một context có thể chứa span hiện hành, Baggage và các giá trị cross-cutting khác do instrumentation hoặc ứng dụng tích hợp thêm. Khi thêm một giá trị, API tạo ra context mới; context cũ không bị thay đổi.

Trong tracing, context giúp một span con biết span cha đang hoạt động. Ví dụ, một request HTTP vào `order-api` tạo server span. Khi controller gọi `OrderService`, rồi service gọi `InventoryService`, các span mới có thể lấy context hiện hành để thiết lập quan hệ cha-con.

```mermaid
flowchart TD
    A[HTTP server span] --> B[Current Context]
    B --> C[Controller]
    C --> D[OrderService span]
    D --> E[InventoryService span]
    E --> F[Database client span]
    B -. context follows execution .-> C
    D -. context follows execution .-> E
    E -. context follows execution .-> F
```

Context không phải một object chứa toàn bộ dữ liệu request và cũng không thay thế dependency injection. Nó dành cho thông tin cross-cutting cần có sẵn trong nhiều lớp mà không muốn truyền thủ công qua mọi chữ ký hàm. Không nên dùng Context làm kho lưu trữ dữ liệu nghiệp vụ tùy ý.

### 1.1. Context là bất biến

Phương thức `with(...)` trả về một Context mới chứa giá trị được thêm hoặc thay thế. Context ban đầu vẫn giữ nguyên:

```java
Context base = Context.current();
Context enriched = base.with(REQUEST_CLASS, "interactive");
```

Tính bất biến giúp nhiều tác vụ có thể dùng chung một context an toàn mà không sửa trạng thái của nhau. Khi cần đổi context hiện hành trong một phạm vi thực thi, dùng `makeCurrent()` và giữ `Scope` để khôi phục context trước đó.

### 1.2. Context.current và Span.current

`Context.current()` lấy context đang hoạt động trên execution path hiện tại. `Span.current()` là cách truy cập span gắn với context hiện hành. Nếu không có span hợp lệ, `Span.current()` trả về span không hoạt động (invalid/no-op span).

```java
Context context = Context.current();
Span currentSpan = Span.current();
```

Hai lời gọi này đọc trạng thái hiện hành, không tạo span mới và không khởi tạo SDK. Chúng chỉ hữu ích khi một provider đã được cấu hình và instrumentation đặt context đúng cách.

## 2. ThreadLocal lưu context hiện hành như thế nào?

`ThreadLocal` cung cấp một biến có giá trị riêng cho từng thread. Trong cấu hình Java OpenTelemetry thông dụng, `ContextStorage` mặc định dùng thread-local storage để gắn Context hiện hành với thread đang thực thi.

Điều đó cho phép các hàm gọi lồng nhau truy cập cùng context mà không phải truyền context qua mọi tham số:

```text
Thread A
  Context.current() -> request span A
  Controller.handle()
    OrderService.create()
      InventoryService.reserve()
        Context.current() -> vẫn là request span A hoặc span con hiện hành

Thread B
  Context.current() -> context riêng của Thread B
```

Khi một span được đặt thành current, các lời gọi đồng bộ tiếp theo trên cùng thread có thể lấy context đó. Khi phạm vi kết thúc, `Scope.close()` khôi phục context trước đó.

### 2.1. Mở và đóng Scope

`Span.makeCurrent()` đặt span vào Context hiện hành và trả về một `Scope`. Đóng Scope sẽ khôi phục context đã có trước khi mở phạm vi mới.

```java
Span span = tracer.spanBuilder("order.create").startSpan();
try (Scope scope = span.makeCurrent()) {
    orderService.create(command);
} finally {
    span.end();
}
```

`try-with-resources` giúp Scope luôn được đóng khi code trả về hoặc ném exception. `span.end()` được đặt trong `finally` để hoàn tất span trong mọi nhánh. Cần đóng Scope trên cùng execution thread đã mở nó; không chuyển Scope sang thread khác để đóng.

Có thể đặt một Context hiện hành trực tiếp:

```java
Context context = Context.current().with(REQUEST_CLASS, "batch");
try (Scope scope = context.makeCurrent()) {
    runBatch();
}
```

Scope có tính chất lồng nhau. Nếu mở Scope B bên trong Scope A, đóng B khôi phục A; đóng A khôi phục context trước A. Không đóng Scope hoặc đóng sai thứ tự có thể khiến context bị rò sang công việc kế tiếp trên cùng thread.

### 2.2. ContextStorage và ContextKey

OpenTelemetry Context API cung cấp `ContextStorage` để quản lý context hiện hành. Ứng dụng thường không cần tự triển khai storage; dùng cơ chế mặc định và API `Context`/`Scope` là đủ.

Nếu thật sự cần một giá trị cross-cutting riêng, có thể tạo `ContextKey` có kiểu dữ liệu:

```java
private static final ContextKey<String> REQUEST_CLASS =
    ContextKey.named("app.request.class");

Context context = Context.current().with(REQUEST_CLASS, "interactive");
String requestClass = context.get(REQUEST_CLASS);
```

ContextKey nên có tên ổn định và phạm vi sở hữu rõ ràng. Chỉ đưa vào Context những giá trị nhỏ, cần truy cập xuyên nhiều lớp và có vòng đời phù hợp. Không lưu object request lớn, entity, transaction, dữ liệu nhạy cảm hoặc mutable state vào Context. Với dữ liệu nghiệp vụ, dùng tham số, object truyền rõ ràng hoặc cơ chế lưu trữ theo request phù hợp.

## 3. Giới hạn căn bản của ThreadLocal

ThreadLocal gắn dữ liệu với thread, không gắn dữ liệu với toàn bộ operation bất kể operation chạy ở đâu. Khi code chuyển sang thread khác, `Context.current()` trên thread mới không tự động trở thành context của thread gửi công việc.

Ví dụ một request đang chạy trên Thread A rồi gửi task vào executor:

```text
Thread A: request span current
    |
    +---- submit task -------------------->
                                          Thread B: worker thread
                                          Context.current() có thể là root/empty
```

Nếu task trên Thread B tạo span mà không được truyền context, span đó có thể trở thành root span hoặc nối vào context không liên quan. Trace vì vậy bị tách dù code gọi task xuất phát từ một request đang có span.

ThreadLocal còn có những giới hạn vận hành khác:

- Thread pool tái sử dụng worker cho nhiều request; trạng thái còn sót lại có thể ảnh hưởng task sau.
- `CompletableFuture` có thể chạy trên executor khác hoặc common ForkJoinPool.
- Scheduler và framework reactive có thể đổi thread nhiều lần trong cùng một pipeline.
- Tác vụ được xếp hàng và chạy sau đó không nhất thiết còn cùng thread hoặc cùng thời điểm với request ban đầu.
- Dùng `InheritableThreadLocal` không phải giải pháp tổng quát cho thread pool; worker có thể được tạo một lần rồi tái sử dụng cho nhiều tác vụ.

Do đó, luôn coi context là dữ liệu cần capture và truyền qua ranh giới thực thi bất đồng bộ. Không dựa vào giả định rằng task sẽ chạy trên thread đã submit nó.

## 4. Truyền Context qua Executor và thread pool

OpenTelemetry Context API có thể bọc task để context hiện hành tại thời điểm capture được đặt lại khi task chạy.

### 4.1. Bọc Runnable tại thời điểm submit

```java
Context captured = Context.current();
executor.execute(captured.wrap(() -> {
    processOrder();
}));
```

`captured.wrap(...)` tạo một Runnable sẽ đặt context đã capture thành current khi thực thi, rồi khôi phục context của worker thread sau khi task kết thúc. Đây là cách rõ ràng khi chỉ cần truyền context cho một task.

Điểm quan trọng là capture đúng thời điểm. Nếu lấy `Context.current()` sau khi đã rời khỏi request scope, context cần truyền có thể đã mất. Hãy capture trước khi submit task.

### 4.2. Bọc Executor

Nếu nhiều task cần được gửi qua cùng một executor và muốn capture context tại mỗi lần `execute`, có thể dùng `Context.taskWrapping(executor)`:

```java
Executor contextAwareExecutor = Context.taskWrapping(executor);

contextAwareExecutor.execute(() -> {
    processOrder();
});
```

Wrapper này lấy context từ thread gọi `execute()` và đặt nó trong lúc task chạy. Nó không biến mọi executor trong ứng dụng thành context-aware; chỉ các tác vụ đi qua wrapper này được xử lý theo cơ chế đó.

### 4.3. Với CompletableFuture

`CompletableFuture` có thể chuyển công việc sang thread khác. Có thể capture Context rồi bọc Runnable hoặc tự mở Scope trong callback:

```java
Context captured = Context.current();

CompletableFuture<Void> future = CompletableFuture.runAsync(
    captured.wrap(() -> orderService.recalculate()),
    executor
);
```

Với callback trả về giá trị, có thể mở Scope rõ ràng bên trong lambda:

```java
Context captured = Context.current();

CompletableFuture<OrderResult> future = CompletableFuture.supplyAsync(() -> {
    try (Scope scope = captured.makeCurrent()) {
        return orderService.recalculate();
    }
}, executor);
```

Không nên chỉ bọc bước đầu rồi giả định mọi callback nối tiếp đều giữ context. Các callback có thể được thực thi bởi executor khác hoặc bởi thread hoàn thành future. Kiểm tra từng ranh giới async và dùng wrapper/context propagation phù hợp cho executor thực sự chạy callback.

## 5. Tích hợp với Spring @Async và TaskExecutor

Trong Spring Boot, `@Async` thường gửi method sang một `TaskExecutor`. Request thread và worker thread là hai execution path khác nhau, vì vậy context cần được truyền qua executor.

Một cách cấu hình là dùng `TaskDecorator` để bọc Runnable khi Spring chuẩn bị task:

```java
@Configuration
@EnableAsync
class AsyncConfiguration {
    @Bean
    TaskDecorator openTelemetryTaskDecorator() {
        return task -> Context.current().wrap(task);
    }

    @Bean
    ThreadPoolTaskExecutor applicationTaskExecutor(
        TaskDecorator openTelemetryTaskDecorator
    ) {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(200);
        executor.setTaskDecorator(openTelemetryTaskDecorator);
        executor.setThreadNamePrefix("app-async-");
        return executor;
    }
}
```

Ví dụ minh họa cách kết nối `TaskDecorator` với executor; ứng dụng cần bảo đảm `@Async` thực sự dùng bean executor này. Nếu Java agent, Spring Boot starter hoặc integration của phiên bản đang dùng đã instrument executor và truyền context, tránh bọc trùng mà không có chủ đích. Kiểm tra trace thực tế để xác nhận span trong async method là span con của request hoặc span đã submit task.

Không dùng một executor chung cho các tác vụ có chính sách bảo mật hoặc vòng đời khác nhau chỉ vì tiện truyền context. Context chỉ mang metadata; nó không thay thế kiểm soát quyền truy cập hoặc quản lý transaction.

## 6. Giới hạn với Reactor và lập trình reactive

Trong Spring WebFlux/Reactor, một pipeline có thể chạy qua nhiều thread. `ThreadLocal` không phải nơi lưu trạng thái chính của một reactive subscription; Reactor có `Context` riêng gắn với subscriber. Vì vậy, `Context.current()` có thể không phản ánh context nghiệp vụ của subscription nếu không có cơ chế bridge phù hợp.

Các integration OpenTelemetry, Micrometer Context Propagation hoặc cấu hình context propagation của Reactor có thể kết nối Reactor Context với thread-local context khi operator chạy. Khả năng và cấu hình phụ thuộc phiên bản Spring Boot, Reactor và instrumentation đang dùng.

Nguyên tắc khi làm việc với reactive pipeline:

1. Không giả định một request luôn chạy trên một thread.
2. Không đọc `ThreadLocal` tùy tiện ở một callback rồi cho rằng đó là context của subscriber.
3. Dùng instrumentation tương thích với Reactor/WebFlux hoặc bridge context được framework hỗ trợ.
4. Kiểm tra context tại các điểm `publishOn`, `subscribeOn`, scheduler và callback tùy biến.
5. Không lưu mutable state dùng chung trong Context; mỗi subscription có thể chạy đồng thời.

Khi cần dữ liệu theo subscription, ưu tiên Reactor Context và cơ chế bridge đã được chọn. Với tracing, để instrumentation tương thích quản lý việc gắn span vào reactive execution path; chỉ viết wrapper thủ công khi hiểu rõ điểm capture và restore.

## 7. Virtual threads và các mô hình thực thi mới

Virtual threads vẫn có cơ chế `ThreadLocal` riêng, nhưng việc một tác vụ chạy trên virtual thread không làm cho context tự động đi theo mọi ranh giới async. Khi ứng dụng tạo một task mới hoặc truyền công việc sang executor khác, cần xác định context được capture ở đâu và được restore ở đâu.

Với Java 21+, có thể dùng virtual-thread-per-task executor cho một số workload. Không nên suy luận rằng chỉ vì mỗi task có virtual thread riêng thì propagation đã được xử lý. Vẫn cần dùng instrumentation hoặc Context wrapper tương thích và kiểm tra trace khi task được tạo từ request đang có span.

Nếu dùng structured concurrency hoặc API bất đồng bộ mới, ưu tiên cơ chế truyền context tường minh hoặc integration đã hỗ trợ mô hình đó. Không dựa vào hành vi ngầm định của thread-local inheritance để nối trace.

## 8. Context trong tiến trình khác với propagation qua mạng

`Context` là đối tượng nội bộ trong một tiến trình. Khi gọi sang service khác qua HTTP hoặc gửi message qua broker, Context Java không thể tự đi qua ranh giới tiến trình. Cần một `TextMapPropagator` hoặc propagator tương ứng để chuyển phần ngữ cảnh được phép thành dữ liệu trong carrier.

```mermaid
flowchart LR
    A[Service A Context] --> B[Propagator inject]
    B --> C[HTTP headers / message metadata]
    C --> D[Propagator extract]
    D --> E[Service B Context]
```

Ví dụ, W3C Trace Context chuyển thông tin trace vào header `traceparent`. Service nhận extract header để tạo server span thuộc cùng trace. Baggage có thể truyền các key-value được cho phép qua nhiều service, vì vậy không nên chứa secret hoặc dữ liệu cá nhân.

Phân biệt hai thao tác:

- **In-process context propagation:** giữ context khi code chuyển giữa hàm, executor, thread hoặc scheduler trong cùng JVM.
- **Cross-process context propagation:** inject/extract context qua HTTP headers, message headers hoặc carrier khác.

Một trace có thể được truyền đúng qua HTTP nhưng vẫn bị đứt bên trong service nếu context không theo `@Async` hoặc Reactor. Ngược lại, context trong một JVM có thể hoạt động đúng nhưng trace không nối được service khác nếu propagator không được cấu hình hoặc carrier không được inject/extract.

## 9. Những lưu ý về Context và dữ liệu ứng dụng

Context phù hợp với metadata cross-cutting có vòng đời gắn với operation, ví dụ span hiện hành hoặc Baggage đã được kiểm soát. Không nên đưa dữ liệu lớn, mutable object, entity hoặc toàn bộ request vào Context.

Các nguyên tắc an toàn:

- Không lưu password, access token, session secret hoặc dữ liệu cá nhân nhạy cảm trong Context/Baggage.
- Chỉ tạo ContextKey riêng khi nhiều lớp thật sự cần cùng một metadata.
- Đặt tên key có namespace để tránh va chạm.
- Không dùng Context làm nơi truyền transaction object hoặc thay thế tham số nghiệp vụ.
- Luôn khôi phục context sau phạm vi thực thi.
- Kiểm tra context propagation trên worker thread và reactive callback trước khi đưa vào production.

Baggage có thể được inject sang dịch vụ khác, trong khi một ContextKey tùy chỉnh thường chỉ có ý nghĩa nội bộ trừ khi được chuyển đổi rõ ràng qua propagator. Không giả định giá trị tự thêm vào Context sẽ tự xuất hiện trong request HTTP hoặc message.

## 10. Các lỗi thường gặp và cách kiểm tra

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Span trong async task thành root span | Context không được capture khi submit task | Dùng Context wrapper hoặc executor integration và kiểm tra parent span |
| Request sau nhận context của request trước | Scope không được đóng hoặc task wrapper không restore đúng | Dùng try-with-resources; kiểm tra worker thread reuse |
| Context có ở MVC nhưng mất trong WebFlux | Chỉ dựa vào ThreadLocal khi pipeline đổi thread | Kiểm tra Reactor Context và bridge propagation |
| CompletableFuture callback có lúc nối trace, có lúc không | Callback chạy trên executor/thread khác nhau | Kiểm tra từng callback và executor thực tế |
| Context không xuất hiện ở service khác | Chưa inject/extract carrier hoặc propagator chưa cấu hình | Kiểm tra `traceparent`, propagator và HTTP/message instrumentation |
| Giá trị ContextKey bị thiếu | Đọc từ Context khác hoặc key khác instance/name | Kiểm tra nơi tạo key, capture context và scope |
| Scope gây lỗi khi đóng | Đóng trên thread khác hoặc đóng sai thứ tự | Mở/đóng Scope trong cùng execution path bằng try-with-resources |

Một bài kiểm tra end-to-end nên gửi request HTTP tạo một span gốc, gọi một service async qua executor, rồi gọi tiếp một service khác. Xác nhận span của async task có parent đúng, `trace_id` không đổi, context được khôi phục sau task và request kế tiếp trên cùng worker không thừa context của request trước.

## 11. Quy trình triển khai trong Spring Boot

Khi ứng dụng dùng thread pool, `@Async`, Reactor hoặc callback bất đồng bộ:

1. Xác định SDK/instrumentation nào đang sở hữu ContextStorage và tracing provider.
2. Với code đồng bộ, dùng `Span.makeCurrent()` hoặc `Context.makeCurrent()` và đóng Scope trong try-with-resources.
3. Với executor, capture Context tại thời điểm submit và bọc Runnable/Callable hoặc dùng executor context-aware.
4. Với Spring `@Async`, xác nhận executor thực tế và dùng TaskDecorator nếu integration hiện tại chưa truyền context.
5. Với Reactor/WebFlux, dùng Reactor Context và bridge/instrumentation tương thích thay vì phụ thuộc ThreadLocal đơn thuần.
6. Với virtual threads hoặc mô hình thực thi mới, kiểm tra rõ điểm capture/restore.
7. Phân biệt propagation nội bộ JVM với inject/extract qua HTTP hoặc message carrier.
8. Kiểm tra parent-child, trace ID, Scope restoration và request kế tiếp trên worker thread.
9. Không đưa secret, dữ liệu lớn hoặc mutable business state vào Context/Baggage.

## 12. Những điểm cần ghi nhớ

- OpenTelemetry `Context` là cấu trúc bất biến mang metadata cross-cutting trong quá trình thực thi.
- Context hiện hành trong Java thường được lưu bằng ThreadLocal thông qua ContextStorage.
- `makeCurrent()` trả về Scope; đóng Scope khôi phục context trước đó.
- ThreadLocal gắn dữ liệu với thread, không tự truyền context qua executor, thread pool, CompletableFuture hoặc reactive scheduler.
- Capture Context trước khi submit task và dùng `Context.wrap(...)` hoặc executor wrapper để truyền context.
- Reactor có Context riêng; WebFlux cần integration/bridge phù hợp khi pipeline đổi thread.
- Virtual threads không loại bỏ nhu cầu capture/restore context qua ranh giới task.
- Context trong JVM khác với propagation qua mạng; HTTP/message cần propagator inject/extract.
- Chỉ đưa metadata nhỏ, cần thiết và an toàn vào Context; không dùng nó làm kho dữ liệu nghiệp vụ.
