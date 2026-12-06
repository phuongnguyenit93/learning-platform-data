# Executor và truyền Context cho Runnable hoặc Callable

Trong ứng dụng Java/Spring Boot, một request có thể bắt đầu trên servlet thread rồi chuyển công việc sang thread pool để xử lý nền. Một service có thể dùng `Executor`, `ExecutorService`, `CompletableFuture` hoặc `@Async` để thực hiện tác vụ mà không chặn luồng gọi. Nếu OpenTelemetry context không được truyền theo task, span được tạo trên worker thread có thể trở thành root span mới; log trong task cũng mất `trace_id` và `span_id` của request ban đầu.

OpenTelemetry Java cung cấp `Context.wrap()` để chụp một context và khôi phục nó khi `Runnable` hoặc `Callable` chạy. Nhờ đó, task chạy trên thread khác vẫn nhìn thấy span hiện tại, baggage và các giá trị OpenTelemetry khác đã có tại thời điểm gửi task. Cần nắm rõ thời điểm capture, phạm vi `Scope`, vòng đời span và cách cấu hình executor để tránh mất context hoặc rò rỉ context giữa các task dùng chung thread.

## 1. Vì sao context bị mất khi chuyển thread?

OpenTelemetry `Context` chứa các giá trị gắn với luồng thực thi, thường gồm span hiện tại và baggage. Trong Java, context hiện hành được truy cập bằng `Context.current()`. Việc đặt một context thành current có hiệu lực trong phạm vi thực thi hiện tại; các thư viện instrumentation có thể đọc context đó để tạo span con hoặc thêm trace correlation vào logs.

Nhiều ứng dụng dùng thread pool để tái sử dụng một số lượng thread cố định. Request A có thể chạy trên thread `http-nio-8080-exec-3`, sau đó submit task vào `pool-1-thread-2`. Worker thread không tự động biết context đang có trên thread gửi. Nó có thể đang mang context khác từ task trước hoặc context gốc không chứa span.

```mermaid
sequenceDiagram
    participant HTTP as HTTP request thread
    participant Pool as Executor queue
    participant Worker as Worker thread
    HTTP->>HTTP: SERVER span current
    HTTP->>Pool: submit(Runnable)
    Pool->>Worker: execute task
    Note over Worker: Không có propagation: Context.current() có thể là root
    Worker->>Worker: Tạo span mới không liên kết request
```

Nếu không truyền context, trace có thể bị tách thành hai phần. Span trong worker không có parent của request; log ghi trong task cũng có thể thiếu trace ID. Vấn đề này không nằm ở exporter hay Collector: dữ liệu đã được tạo với context sai trước khi được xuất.

## 2. Context.wrap() chụp và khôi phục context

`Context.wrap(Runnable)` và `Context.wrap(Callable)` tạo một task wrapper gắn với context hiện tại của đối tượng `Context` được gọi. Khi wrapper chạy, nó đặt context đó thành current trong lúc thực thi task, rồi khôi phục context trước đó khi task kết thúc.

Mẫu sử dụng cơ bản:

```java
Context captured = Context.current();
Runnable wrappedTask = captured.wrap(() -> processOrder(orderId));
executor.execute(wrappedTask);
```

Thứ tự rất quan trọng: lấy `Context.current()` tại nơi submit task, khi request hoặc span cha vẫn đang current. Sau đó bọc task và gửi vào executor. Khi worker chạy, `processOrder()` nhìn thấy context đã chụp dù nó chạy trên thread khác.

`Context` là đối tượng bất biến theo mô hình API OpenTelemetry. `wrap()` không di chuyển task về thread gửi và không giữ worker thread bận trong lúc chờ; nó chỉ thiết lập context phù hợp quanh lần thực thi task. Context trước đó trên worker được khôi phục khi wrapper hoàn tất, kể cả khi task ném exception.

### Phân biệt thời điểm capture và thời điểm execute

`Context.current().wrap(task)` chụp context ngay lúc gọi `wrap()`, không phải lúc worker bắt đầu chạy. Nếu gọi `wrap()` sau khi đã rời khỏi scope của request, context được chụp có thể không còn span mong muốn.

```java
Context requestContext = Context.current(); // Capture khi request span còn current
executor.execute(requestContext.wrap(() -> {
    performBackgroundStep();
}));
```

Không nên trì hoãn việc capture tới bên trong task:

```java
executor.execute(() -> {
    Context capturedTooLate = Context.current();
    performBackgroundStep();
});
```

Trong ví dụ thứ hai, `Context.current()` được đọc trên worker thread. Nó không tự khôi phục context của thread đã submit task.

## 3. Truyền context cho Runnable

`Runnable` phù hợp với tác vụ không trả về giá trị. Dùng context hiện tại để bọc runnable trước khi gọi `execute()` hoặc `submit()`:

```java
public void scheduleOrderProcessing(String orderId) {
    Context context = Context.current();

    executor.execute(context.wrap(() -> {
        processOrder(orderId);
    }));
}
```

Nếu `processOrder()` tạo span thủ công, span mới mặc định lấy current context làm parent:

```java
public void processOrder(String orderId) {
    Span span = tracer.spanBuilder("order.process_background")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        orderRepository.process(orderId);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}
```

Vì runnable đã được bọc, `Context.current()` khi worker bắt đầu chứa context được chụp từ request. Do đó `order.process_background` có thể trở thành span con của span hiện tại lúc submit. `makeCurrent()` lại đặt span mới thành current để các lời gọi con và log bên trong thao tác kế thừa đúng span.

Không cần gọi `setParent(context)` nếu span được tạo khi context đã được wrapper đặt current. Có thể chỉ định `setParent(capturedContext)` tường minh khi code tạo span nằm ngoài phạm vi current context, nhưng cần tránh vô tình đặt parent hai lần hoặc chọn context không đúng.

## 4. Truyền context cho Callable

`Callable<V>` tương tự `Runnable` nhưng trả về một giá trị và có thể ném checked exception. OpenTelemetry cung cấp overload `Context.wrap(Callable)` để giữ context trong lúc callable chạy:

```java
Context context = Context.current();

Callable<Invoice> task = context.wrap(() -> {
    return invoiceService.generate(orderId);
});

Future<Invoice> future = executorService.submit(task);
```

Nếu callable tạo span, span đó cũng nhìn thấy context được chụp:

```java
Callable<Invoice> task = Context.current().wrap(() -> {
    Span span = tracer.spanBuilder("invoice.generate")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        return invoiceService.generate(orderId);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
});

Future<Invoice> future = executorService.submit(task);
```

Wrapper không thay đổi kiểu trả về của `Callable` và không nuốt exception. `Future.get()` vẫn trả kết quả hoặc ném `ExecutionException` khi task thất bại. Cần xử lý exception ở nơi chờ kết quả theo logic ứng dụng.

## 5. Tạo Executor có khả năng truyền context

Nếu nhiều thành phần thường xuyên submit task, có thể tạo một `Executor` adapter để tự bọc mỗi runnable bằng context tại thời điểm gọi `execute()`:

```java
Executor contextAwareExecutor = command -> {
    Context captured = Context.current();
    delegateExecutor.execute(captured.wrap(command));
};
```

Adapter này cần được tạo một lần và dùng như một executor thông thường. Mỗi lần `execute()` được gọi, nó đọc context trên thread submit, bọc command rồi chuyển cho executor thật. Vì vậy, task từ các request khác nhau có thể mang các context khác nhau dù cùng dùng một worker pool.

Với `ExecutorService`, có thể áp dụng cùng nguyên tắc cho từng lệnh submit:

```java
Context captured = Context.current();
Future<?> future = executorService.submit(
    captured.wrap(() -> updateSearchIndex(orderId)));
```

Không tạo một `Context` cố định ở thời điểm ứng dụng khởi động rồi dùng nó cho mọi request. Context cần được capture từ luồng gửi task; nếu không, tất cả task có thể kế thừa root context hoặc một context cũ không liên quan.

### Thread pool và tái sử dụng thread

Một worker thread có thể xử lý task của nhiều request khác nhau theo thời gian. Wrapper đặt context đã chụp vào phạm vi thực thi và khôi phục context trước đó sau khi task kết thúc. Cơ chế khôi phục này ngăn context của request A rò sang task của request B.

Không tự quản lý một `ThreadLocal<Span>` riêng để thay thế OpenTelemetry Context. Cách đó dễ quên xóa giá trị khi exception xảy ra, không truyền baggage hoặc các context values khác và có thể làm lẫn dữ liệu giữa các task. Dùng `Context.wrap()` hoặc `Scope` để quản lý phạm vi.

## 6. Truyền context với CompletableFuture

`CompletableFuture` thường chạy tác vụ bất đồng bộ trên executor được chỉ định hoặc common pool. Nếu không chỉ định executor, các stage async thường dùng `ForkJoinPool.commonPool()`. Context trên thread gọi không tự động được chuyển sang thread thực thi.

Có thể tạo executor adapter để capture context tại mỗi lần submit:

```java
Executor contextAwareExecutor = command -> {
    Context captured = Context.current();
    workerPool.execute(captured.wrap(command));
};

CompletableFuture<Order> orderFuture =
    CompletableFuture.supplyAsync(
        () -> orderService.load(orderId),
        contextAwareExecutor);
```

Với chuỗi nhiều stage, cần bảo đảm mỗi callback chạy async được thực thi trên executor có truyền context. Nếu muốn mọi stage tiếp tục context của request ban đầu, capture context một lần khi request còn current và tạo executor gắn với context đó:

```java
Context requestContext = Context.current();
Executor requestContextExecutor = command ->
    workerPool.execute(requestContext.wrap(command));

CompletableFuture<Payment> paymentFuture =
    CompletableFuture.supplyAsync(
        () -> paymentService.authorize(orderId),
        requestContextExecutor);

CompletableFuture<Receipt> receiptFuture = paymentFuture
    .thenApplyAsync(
        payment -> receiptService.create(payment),
        requestContextExecutor);
```

Đoạn mã minh họa cách mọi stage async dùng cùng context đã capture. Nếu stage cần context mới hoặc span con riêng, hãy tạo span trong callback và quản lý scope của span đó. Những stage không có hậu tố `Async` có thể chạy ngay trên thread hoàn thành stage trước; không nên dựa vào giả định chúng luôn chạy trên thread submit ban đầu. Khi cần ranh giới thực thi rõ ràng, dùng stage async với executor đã cấu hình.

Nếu dùng `CompletableFuture` để chạy công việc nền kéo dài sau khi HTTP response đã trả về, cần xem xét vòng đời trace. Nếu công việc vẫn là một phần của request và request chờ kết quả, quan hệ parent–child thông thường phù hợp. Nếu công việc tách thành workflow độc lập, có thể tạo root span riêng và link về span khởi tạo thay vì giữ một trace request mở lâu hơn vòng đời request.

## 7. Tích hợp với Spring @Async qua TaskDecorator

Spring `@Async` chuyển lời gọi method sang executor do Spring quản lý. Nếu executor chạy trên thread pool, context OpenTelemetry cần được capture tại lúc submit và khôi phục khi task thực thi. `TaskDecorator` là extension point của Spring để bọc runnable trước khi đưa vào executor.

Ví dụ cấu hình một `ThreadPoolTaskExecutor`:

```java
@Configuration
@EnableAsync
public class AsyncConfiguration {

    @Bean
    public TaskDecorator openTelemetryTaskDecorator() {
        return task -> Context.current().wrap(task);
    }

    @Bean(name = "applicationTaskExecutor")
    public ThreadPoolTaskExecutor applicationTaskExecutor(
            TaskDecorator openTelemetryTaskDecorator) {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(32);
        executor.setQueueCapacity(500);
        executor.setThreadNamePrefix("app-async-");
        executor.setTaskDecorator(openTelemetryTaskDecorator);
        return executor;
    }
}
```

Một service có thể chỉ định executor:

```java
@Async("applicationTaskExecutor")
public CompletableFuture<Void> refreshOrderProjection(String orderId) {
    projectionService.refresh(orderId);
    return CompletableFuture.completedFuture(null);
}
```

`TaskDecorator` capture `Context.current()` khi Spring trang bị task trước khi gửi vào worker. Khi task chạy, context được đặt current trong phạm vi runnable và được khôi phục sau đó. Cần xác nhận method `@Async` thực sự dùng executor đã cấu hình; Spring có thể chọn executor khác nếu tên bean, qualifier hoặc cấu hình mặc định không khớp.

Nếu Java Agent hoặc Spring instrumentation đang tự truyền context cho executor/framework cụ thể, hãy kiểm tra hành vi trước khi thêm decorator. Hai lớp propagation chồng lên nhau thường vẫn giữ cùng context nhưng có thể làm cấu hình khó hiểu hoặc tạo wrapper không cần thiết. Cần tránh tự instrument span async trùng với span mà agent đã tạo.

## 8. Scope phải được đóng đúng cách

`Context.wrap()` tự đặt context được capture thành current và khôi phục context trước đó khi task hoàn tất. Khi tạo span bên trong task, `Span.makeCurrent()` tạo thêm một scope lồng nhau. Cần đóng scope bằng `try-with-resources` để thứ tự khôi phục chính xác.

```java
Context parentContext = Context.current();

executor.execute(parentContext.wrap(() -> {
    Span child = tracer.spanBuilder("cache.refresh")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope childScope = child.makeCurrent()) {
        refreshCache();
    } catch (RuntimeException exception) {
        child.recordException(exception);
        child.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        child.end();
    }
}));
```

Khi task thoát, `childScope` khôi phục context của wrapper; sau đó wrapper khôi phục context vốn có trên worker thread. Hai lớp scope có trách nhiệm khác nhau và đều cần được đóng.

Tránh lưu `Scope` rồi đóng ở một thread khác. Scope có phạm vi gắn với luồng thực thi và phải được đóng trên đúng thread đã mở nó. Nếu cần chuyển công việc sang thread khác, capture `Context` và tạo scope mới trong task thay vì chuyển đối tượng scope.

## 9. Exception, cancellation và timeout

Wrapper giữ context trong suốt lần chạy task kể cả khi task ném exception. Tuy vậy, ứng dụng vẫn phải quản lý vòng đời span và kết quả task:

- Dùng `finally` để kết thúc span.
- Ghi exception và đặt status lỗi khi exception thể hiện thất bại cần quan sát.
- Ném lại exception nếu hợp đồng của task yêu cầu caller nhận lỗi.
- Xử lý `CancellationException`, `TimeoutException` hoặc `ExecutionException` ở nơi phù hợp.
- Không giả định task đã chạy chỉ vì đã submit; task có thể bị hủy trước khi bắt đầu.

Ví dụ với `Callable`:

```java
Context context = Context.current();
Callable<String> callable = context.wrap(() -> {
    return remoteLookup();
});

Future<String> future = executorService.submit(callable);
try {
    return future.get(2, TimeUnit.SECONDS);
} catch (TimeoutException exception) {
    future.cancel(true);
    throw exception;
}
```

Context chỉ được đặt current khi callable thực sự chạy. Nếu task bị hủy trước khi worker bắt đầu, phần thân callable không chạy và không có span bên trong task để kết thúc. Nếu task đã chạy và bị interrupt, `finally` trong phần thân task vẫn cần bảo đảm span được đóng.

Không để một span task mở mãi khi task bị kẹt hoặc không nhận interrupt. Dùng timeout và cancellation phù hợp với thư viện đang gọi, đồng thời quan sát trạng thái task và executor queue.

## 10. Context propagation không tự tạo span hoặc truyền dữ liệu qua mạng

Truyền context giữa các thread trong cùng tiến trình và propagation qua mạng là hai cơ chế khác nhau:

| Ranh giới | Cơ chế |
|---|---|
| Thread gửi sang worker thread trong cùng JVM | `Context.wrap(Runnable/Callable)` hoặc executor decorator |
| HTTP request sang dịch vụ khác | `TextMapPropagator` inject/extract qua headers |
| Producer sang message consumer | Inject/extract qua message headers |
| Một tác vụ độc lập liên quan tới nhiều hoạt động nguồn | Span links tới các `SpanContext` nguồn |

`Context.wrap()` không gửi trace ID tới dịch vụ khác và không tự tạo span. Nó chỉ khôi phục context đã có trong cùng tiến trình khi task chạy. Khi worker gọi HTTP client, instrumentation client hoặc propagator cần inject context vào request; dịch vụ nhận phải extract context để tiếp tục trace.

Tương tự, việc inject một `Tracer` hoặc `OpenTelemetry` instance qua dependency injection không bảo đảm context tự truyền qua thread. Dependency injection cung cấp API; `Context.wrap()` truyền trạng thái thực thi hiện tại.

## 11. Những gì được truyền và những gì không được truyền

`Context.wrap()` giữ toàn bộ OpenTelemetry `Context` được capture, không chỉ riêng span. Nếu context chứa baggage hoặc context values do instrumentation đăng ký, các giá trị đó cũng hiện diện trong task khi chạy.

Tuy nhiên, wrapper không sao chép mọi trạng thái thread-local của JVM. Những dữ liệu sau cần được xử lý theo cơ chế riêng nếu ứng dụng cần chúng trong worker:

- Spring Security `SecurityContext`.
- MDC của logging framework nếu không có instrumentation/bridge phù hợp.
- Locale, request attributes hoặc transaction context của framework.
- ThreadLocal tùy chỉnh do ứng dụng tự tạo.

Không giả định rằng OpenTelemetry context propagation cũng truyền thông tin xác thực hoặc quyền truy cập. Nếu task cần danh tính người dùng để kiểm tra quyền, hãy dùng cơ chế truyền security context được framework hỗ trợ và áp dụng nguyên tắc quyền tối thiểu. Không dùng baggage thay cho `SecurityContext`.

## 12. ScheduledExecutorService và tác vụ định kỳ

Với `ScheduledExecutorService`, có thể bọc runnable tại thời điểm đăng ký:

```java
Context scheduleContext = Context.current();
scheduler.scheduleAtFixedRate(
    scheduleContext.wrap(this::refreshStatistics),
    0,
    1,
    TimeUnit.MINUTES);
```

Wrapper giữ context được capture khi task được schedule cho mỗi lần thực thi. Điều này phù hợp nếu tác vụ định kỳ có một context ổn định được chủ đích gắn với nó. Nhưng nếu schedule task từ một request HTTP, task định kỳ có thể vô tình giữ context của request đó cho tất cả lần chạy sau.

Với tác vụ nền định kỳ của ứng dụng, thường nên tạo context gốc hoặc tạo span mới cho từng lần chạy thay vì kế thừa request đã khởi tạo lịch. Ví dụ:

```java
scheduler.scheduleAtFixedRate(() -> {
    Span span = tracer.spanBuilder("statistics.refresh")
        .setNoParent()
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        refreshStatistics();
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}, 0, 1, TimeUnit.MINUTES);
```

Mỗi lần chạy tạo một span độc lập. Nếu cần truy ngược về thao tác đã đăng ký lịch, có thể lưu `SpanContext` của thao tác đó và thêm link vào span lần chạy, thay vì giữ toàn bộ request context vô thời hạn.

## 13. Thread pool, queue và vòng đời request

Context propagation giúp worker nhìn thấy parent context, nhưng không tự quyết định thời điểm kết thúc span cha. Nếu HTTP request submit task rồi trả response ngay, server span có thể kết thúc trước khi child span trong worker bắt đầu hoặc hoàn tất. Trace khi đó vẫn có quan hệ context nhưng thời gian hiển thị có thể cho thấy child nằm ngoài khoảng của parent.

Hãy chọn mô hình theo ý nghĩa công việc:

- Nếu task là một phần của request và response cần kết quả task, chờ task hoàn thành trước khi kết thúc request span.
- Nếu task tiếp tục sau response nhưng vẫn thuộc cùng workflow, xác định rõ việc giữ trace liên tục có phù hợp với thời gian sống và sampling của trace hay không.
- Nếu task là workflow nền độc lập, tạo trace riêng và link tới span đã yêu cầu hoặc lên lịch công việc.

Ngoài ra, queue capacity và thời gian chờ trong queue ảnh hưởng tới độ trễ. Span được tạo trong worker thường đo thời gian xử lý; nếu cần đo cả thời gian chờ, ghi nhận riêng thời điểm enqueue và thời điểm worker bắt đầu. Đừng kéo start timestamp của span xử lý lùi về lúc submit nếu mục tiêu của span là đo thời gian thực thi trên worker.

## 14. Kiểm thử context propagation

Nên kiểm thử propagation ở mức task thay vì chỉ xác nhận executor trả kết quả đúng. Một bài kiểm thử có thể tạo span cha, đặt nó thành current, submit một task đã wrap rồi kiểm tra span con trong worker.

Các điều cần xác nhận:

1. Task được submit khi span cha đang current.
2. `Context.wrap()` capture đúng trace ID và span ID của span cha.
3. Worker nhìn thấy context đã capture dù thread thực thi khác thread submit.
4. Span tạo trong task có cùng trace ID và parent span ID đúng.
5. Baggage trong context cha vẫn đọc được bên trong task.
6. Khi task kết thúc hoặc ném exception, context trước đó trên worker được khôi phục.
7. Task tiếp theo chạy trên cùng worker không nhận nhầm context của task trước.
8. Callable vẫn trả đúng kết quả và truyền exception qua `Future`.
9. Các stage `CompletableFuture` dùng executor có context propagation.
10. Spring `@Async` dùng đúng executor có `TaskDecorator`.

Với SDK kiểm thử, có thể dùng in-memory span exporter để thu các span và kiểm tra trace ID, parent span ID, tên span và status. Dùng thread pool có một worker giúp kiểm tra việc tái sử dụng thread và phát hiện context leakage. Cũng nên chạy test với exception và cancellation để xác nhận scope luôn được đóng.

## 15. Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Span trong worker thành root span | Task được submit mà không wrap context | Capture `Context.current()` trước khi submit và dùng `wrap()` |
| Context trong task không có span cha | Capture sau khi request scope đã đóng | Capture tại nơi gửi khi span cha còn current |
| Task B nhận context của task A | Scope thủ công không được đóng hoặc ThreadLocal tùy chỉnh bị rò | Dùng `Context.wrap()` và try-with-resources cho span scope |
| `CompletableFuture` mất trace ở stage sau | Stage async dùng executor khác hoặc common pool | Dùng executor có capture context cho từng stage cần propagation |
| `@Async` không có trace | Method dùng executor không có TaskDecorator hoặc agent không instrument executor đó | Xác nhận bean executor thực tế và cấu hình decorator |
| Trace request có child kéo dài sau parent | Task tiếp tục sau khi request span kết thúc | Xác định lại ranh giới workflow; cân nhắc trace riêng với link |
| Scheduled job giữ trace của request cũ | Context được capture khi đăng ký lịch từ request | Dùng context gốc/span mới cho mỗi lần chạy định kỳ |
| Logs thiếu trace ID dù span đã truyền | Logging bridge/MDC không được cấu hình hoặc log chạy ngoài scope span | Kiểm tra logging instrumentation và span current tại thời điểm ghi |
| Security context không có trong worker | OpenTelemetry Context không truyền mọi ThreadLocal | Dùng cơ chế propagation riêng của Spring Security |

Một lỗi tinh vi là chỉ wrap phần thân task nhưng tạo span trước khi context được đặt current. Khi đó span mới vẫn có thể lấy parent sai. Hãy đặt toàn bộ logic cần kế thừa context bên trong runnable/callable đã wrap, bao gồm thao tác tạo span con.

## 16. Quy trình chẩn đoán trong ứng dụng Spring Boot

Khi trace bị đứt sau khi chuyển sang executor, kiểm tra theo trình tự:

1. Xác định thread đang xử lý request và xác nhận span cha current tại thời điểm submit.
2. Kiểm tra task có được bọc bằng `Context.current().wrap(...)` trước khi submit không.
3. Xác nhận executor thực tế là bean nào, có phải `ThreadPoolTaskExecutor` khác với bean được cấu hình hay không.
4. Với `@Async`, kiểm tra tên executor, `TaskDecorator` và cấu hình async của Spring.
5. Với `CompletableFuture`, kiểm tra từng stage async và executor được truyền vào.
6. Trong worker, kiểm tra `Span.current().getSpanContext()` trước khi tạo span nghiệp vụ.
7. Xác nhận scope của span con được đóng và context worker được khôi phục sau task.
8. Nếu task gọi dịch vụ khác, kiểm tra HTTP/message instrumentation có inject context qua giao thức không.
9. Nếu task sống lâu hơn request, đánh giá lại mô hình parent–child hay root span có link.

Nếu worker đã nhìn thấy đúng context nhưng backend không có span, kiểm tra sampler, span lifecycle, processor và exporter. Nếu span có mặt nhưng không liên kết log, kiểm tra logging instrumentation. Nếu trace chỉ đứt khi gọi dịch vụ downstream, kiểm tra propagation qua HTTP/message headers; `Context.wrap()` chỉ giải quyết ranh giới thread trong JVM.

## 17. Nguyên tắc thiết kế

Capture OpenTelemetry `Context` trên thread gửi khi context mong muốn còn current, sau đó bọc `Runnable` hoặc `Callable` bằng `Context.wrap()` trước khi submit. Để wrapper đặt context thành current và khôi phục context cũ khi task kết thúc; dùng `Scope` trong try-with-resources cho từng span được tạo bên trong task. Với thread pool, áp dụng cùng nguyên tắc cho từng lần submit; với `CompletableFuture` và Spring `@Async`, bảo đảm mọi executor thực tế đều có propagation.

`Context.wrap()` giữ context trong cùng JVM, còn HTTP/message propagators xử lý ranh giới tiến trình. Nó không tự tạo span, không truyền mọi ThreadLocal và không quyết định vòng đời workflow. Khi phân biệt rõ các trách nhiệm này, ứng dụng Java/Spring Boot có thể chuyển công việc qua executor mà vẫn giữ trace, baggage và log correlation chính xác, đồng thời tránh rò rỉ context giữa các task dùng chung thread.
