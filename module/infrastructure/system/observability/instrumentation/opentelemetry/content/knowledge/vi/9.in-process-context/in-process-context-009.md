# Tách phạm vi kích hoạt khỏi thời gian tồn tại của công việc

Trong OpenTelemetry Java, **Context** mang ngữ cảnh thực thi hiện hành, còn **Scope** xác định khoảng thời gian Context đó được kích hoạt trên luồng đang chạy. Hai khái niệm này liên quan nhưng có vòng đời khác nhau. Một công việc có thể tiếp tục chạy bất đồng bộ sau khi phương thức ban đầu đã trả về; khi đó Scope của thread gọi phải được đóng, còn Context cần được capture và kích hoạt riêng trên thread thực hiện công việc.

Cần tách ba khoảng thời gian:

- **Span lifetime:** từ lúc span được tạo đến khi gọi `span.end()`.
- **Scope lifetime:** khoảng thời gian span hoặc Context được đặt làm current trên một thread.
- **Task lifetime:** từ khi công việc được lên lịch đến khi công việc thực sự hoàn tất hoặc bị hủy.

Trong xử lý đồng bộ, ba khoảng thời gian thường gần nhau. Trong xử lý bất đồng bộ, chúng có thể khác nhau đáng kể. Giữ Scope mở trên thread gọi trong khi chờ task hoàn tất có thể làm rò rỉ Context; đóng span ngay khi phương thức gửi task trả về lại khiến span kết thúc quá sớm.

## 1. Context là gì?

OpenTelemetry Context là một đối tượng bất biến mang dữ liệu ngữ cảnh đi cùng quá trình thực thi. Context thường chứa Span hiện hành và có thể chứa Baggage hoặc các giá trị ngữ cảnh khác do instrumentation sử dụng.

Mã Java truy xuất Context hiện hành bằng:

```java
Context current = Context.current();
Span currentSpan = Span.current();
```

Nếu không có Context được kích hoạt rõ ràng, `Context.current()` trả về Context mặc định của execution context hiện tại. `Span.current()` khi không có span hợp lệ sẽ trả về một span không ghi nhận (invalid/no-op).

Context bất biến: khi thêm một giá trị bằng `with(...)`, API trả về Context mới. Nó không sửa Context cũ.

```java
Context parentContext = Context.current();
Context taskContext = parentContext.with(taskSpan);
```

Ở đây, `taskContext` là snapshot chứa Context trước đó cùng với `taskSpan`. Việc tạo snapshot không tự kích hoạt nó. Muốn mã đang chạy nhìn thấy Context đó qua `Context.current()`, cần kích hoạt bằng `makeCurrent()` hoặc dùng các hàm `wrap(...)`.

## 2. Scope xác định phạm vi kích hoạt Context

`Context.makeCurrent()` đặt Context lên execution context hiện tại và trả về một `Scope`. Khi đóng Scope, Context trước đó được khôi phục.

```java
Context context = Context.current().with(span);

try (Scope scope = context.makeCurrent()) {
    // Context.current() là context trong khối này.
    performSynchronousWork();
}
// Context trước đó được khôi phục tại đây.
```

Scope không tạo span và không kết thúc span. Nó chỉ quản lý Context hiện hành trong một vùng thực thi. Span có thể tồn tại sau khi Scope đóng và có thể được kích hoạt lại trong một Scope khác nếu cần.

Đóng Scope đúng cách rất quan trọng vì các thread pool tái sử dụng worker thread. Nếu Scope bị bỏ quên, tác vụ tiếp theo có thể đọc nhầm Context của tác vụ trước.

### 2.1 Scope có tính chất lồng nhau theo LIFO

Nếu mở nhiều Scope trên cùng thread, cần đóng chúng theo thứ tự ngược lại với thứ tự mở (Last In, First Out).

```java
try (Scope parentScope = parentContext.makeCurrent()) {
    // Parent Context đang current.

    try (Scope childScope = childContext.makeCurrent()) {
        // Child Context đang current.
    }

    // Child Scope đã đóng, Parent Context được khôi phục.
}
// Parent Scope đã đóng, Context ban đầu được khôi phục.
```

Cấu trúc try-with-resources giúp giữ đúng thứ tự và tự đóng Scope khi có exception hoặc return sớm.

### 2.2 Scope gắn với thread thực thi

Scope được mở trên một thread phải được đóng trên chính thread đó. Không chuyển một đối tượng Scope từ thread gọi sang thread worker để đóng ở nơi khác.

Đối tượng Context có thể được capture rồi kích hoạt ở thread khác. Scope được tạo ra khi kích hoạt Context trên thread đích và được đóng tại thread đích.

Đây là lý do cần phân biệt Context snapshot với Scope: Context có thể được truyền qua ranh giới thực thi; Scope quản lý một khoảng kích hoạt cục bộ.

## 3. Ba vòng đời cần quản lý riêng

| Thành phần | Bắt đầu | Kết thúc | Có thể vượt qua thread? |
| --- | --- | --- | --- |
| Context snapshot | Khi lấy hoặc tạo Context | Khi không còn được tham chiếu | Có |
| Scope | Khi gọi `makeCurrent()` | Khi gọi `close()` | Không; đóng trên thread đã mở |
| Span | Khi gọi `startSpan()` | Khi gọi `end()` | Có thể được sử dụng từ nhiều thread theo API |
| Task | Khi được gửi/lên lịch | Khi hoàn tất, lỗi hoặc bị hủy | Thường có |

Ví dụ, một request HTTP nhận được và khởi chạy tác vụ tạo báo cáo:

1. Server instrumentation tạo và kích hoạt span HTTP.
2. Ứng dụng tạo span `report.generate` cho công việc nền.
3. Ứng dụng capture Context chứa span đó.
4. Ứng dụng gửi task cho executor rồi trả response.
5. Scope trên thread request được đóng khi request kết thúc.
6. Worker kích hoạt Context đã capture trong lúc chạy task.
7. Worker đóng Scope khi task kết thúc.
8. Span `report.generate` được kết thúc sau khi công việc hoàn tất.

Span có thể sống lâu hơn Scope của thread request. Điều này là hợp lệ nếu vòng đời span phản ánh đúng công việc mà nó đại diện.

## 4. Xử lý đồng bộ: Scope thường bao quanh lời gọi

Trong xử lý đồng bộ, công việc hoàn tất trước khi phương thức trả về. Mẫu thông thường là tạo span, kích hoạt span, chạy nghiệp vụ, đóng Scope và kết thúc span.

```java
Span span = tracer.spanBuilder("order.validate").startSpan();

try (Scope scope = span.makeCurrent()) {
    validateOrder();
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
```

Ở đây:

- Span lifetime bắt đầu trước Scope.
- Scope lifetime bao trùm phần nghiệp vụ đồng bộ.
- Task lifetime kết thúc khi phương thức nghiệp vụ hoàn tất.
- Scope đóng trước khi `span.end()` được gọi.

Với cách xử lý này, `Span.current()` trong `validateOrder()` trả về span `order.validate`.

## 5. Vì sao không giữ Scope mở cho đến khi Future hoàn tất?

Giả sử một phương thức đang chạy trên request thread gửi công việc cho executor:

```java
Span span = tracer.spanBuilder("report.generate").startSpan();

try (Scope scope = span.makeCurrent()) {
    executor.execute(() -> generateReport());
} finally {
    span.end();
}
```

Đoạn mã trên có hai vấn đề:

- Runnable có thể chạy trên worker thread mà không có Context đã capture, nên span con và log trong task có thể không liên kết với trace mong muốn.
- Span kết thúc ngay sau khi gửi task, dù `generateReport()` vẫn đang chạy.

Một lỗi khác là cố giữ Scope mở trong lúc chờ Future hoàn tất. Scope vẫn gắn với request thread; nó không tự chuyển sang worker. Nếu request thread được trả về pool trong khi Scope chưa đóng, Context có thể rò rỉ sang request tiếp theo.

Cách đúng là capture Context cho task, kích hoạt nó trên worker và kết thúc span khi task hoàn tất.

## 6. Capture Context trước khi gửi task

`Context.current()` lấy Context hiện hành tại thời điểm gọi. Nếu span nghiệp vụ vừa được tạo và cần làm parent cho task, thêm span vào Context trước khi gửi task.

```java
Span taskSpan = tracer.spanBuilder("report.generate").startSpan();
Context taskContext = Context.current().with(taskSpan);
```

Nếu đang ở trong một request đã được instrument, `Context.current()` có thể đã chứa span server. Context mới sẽ giữ ngữ cảnh đó cùng với span task, do đó span task có quan hệ cha-con với span hiện hành tại thời điểm capture.

Capture cần diễn ra khi Context mong muốn đang current. Nếu lấy Context sau khi đã rời khỏi Scope của request, span cha có thể không còn trong Context snapshot.

## 7. Dùng Context.wrap cho Runnable

OpenTelemetry Context cung cấp các hàm `wrap(...)` để kích hoạt Context đã capture trong thời gian callback hoặc task chạy, rồi tự khôi phục Context của thread worker khi task kết thúc.

Ví dụ:

```java
Span taskSpan = tracer.spanBuilder("report.generate").startSpan();
Context taskContext = Context.current().with(taskSpan);

try {
    executor.execute(taskContext.wrap(() -> {
        try {
            generateReport();
        } catch (RuntimeException error) {
            taskSpan.recordException(error);
            taskSpan.setStatus(StatusCode.ERROR);
            throw error;
        } finally {
            taskSpan.end();
        }
    }));
} catch (RejectedExecutionException rejected) {
    taskSpan.recordException(rejected);
    taskSpan.setStatus(StatusCode.ERROR);
    taskSpan.end();
    throw rejected;
}
```

Trong ví dụ này:

- `taskContext` được capture trước khi task được gửi.
- `taskContext.wrap(...)` kích hoạt Context đó trên worker trong thời gian Runnable chạy.
- `generateReport()` có thể dùng `Span.current()` để truy xuất span task.
- Wrapper tự đóng Scope khi Runnable hoàn tất.
- Span được kết thúc trong worker sau khi công việc hoàn tất.
- Nếu executor từ chối task trước khi chạy, caller chịu trách nhiệm kết thúc span đã tạo.

Không cần gọi thêm `taskContext.makeCurrent()` bên trong Runnable đã được bọc bởi `taskContext.wrap(...)`. Nếu tự kích hoạt Context thủ công thay cho wrapper, hãy dùng try-with-resources và đóng Scope trên worker.

## 8. Dùng Context.wrap với Executor

Nếu nhiều task cần chạy trong cùng một Context snapshot, có thể bọc executor:

```java
Context taskContext = Context.current().with(taskSpan);
Executor contextualExecutor = taskContext.wrap(executor);

contextualExecutor.execute(() -> {
    // Context.current() là taskContext trong lúc Runnable chạy.
    generateReport();
});
```

Executor được bọc sẽ kích hoạt Context đã capture cho mỗi tác vụ được gửi qua nó. Cần lưu ý Context snapshot được giữ trong wrapper; nếu muốn mỗi task nhận Context khác nhau, tạo wrapper từ Context tương ứng cho từng task.

Không bọc executor nhiều lần một cách không cần thiết. Nếu Java agent hoặc framework đã instrument executor và tự truyền Context, hãy xác minh hành vi hiện tại trước khi thêm wrapper thủ công.

## 9. CompletableFuture và callback

Với `CompletableFuture`, callback có thể chạy trên thread hoàn toàn khác với thread đã tạo future. Nếu callback cần span hiện hành, phải truyền Context qua executor hoặc bọc callback.

Ví dụ dùng `Context.wrap(Supplier)`:

```java
Span taskSpan = tracer.spanBuilder("report.generate").startSpan();
Context taskContext = Context.current().with(taskSpan);

CompletableFuture<Report> future;

try {
    future = CompletableFuture.supplyAsync(
        taskContext.wrapSupplier(() -> generateReport()),
        executor
    );
} catch (RejectedExecutionException rejected) {
    taskSpan.recordException(rejected);
    taskSpan.setStatus(StatusCode.ERROR);
    taskSpan.end();
    throw rejected;
}

future.whenComplete((report, error) -> {
    if (error != null) {
        taskSpan.recordException(error);
        taskSpan.setStatus(StatusCode.ERROR);
    }
    taskSpan.end();
});
```

Ở ví dụ này, Supplier chạy trong Context đã capture. Callback `whenComplete` chỉ quản lý kết quả và kết thúc span; nếu callback cần truy cập `Span.current()`, hãy bọc callback bằng Context phù hợp hoặc dùng API context propagation của framework.

Ví dụ này giả định future hoàn tất khi công việc đã kết thúc. `CompletableFuture.cancel(true)` không bảo đảm tác vụ nền thực sự dừng ngay; nếu task vẫn chạy sau khi future bị hủy, không kết thúc span chỉ dựa trên callback cancellation. Khi đó, hãy kết thúc span từ `finally` của worker hoặc từ tín hiệu xác nhận task thực sự đã dừng.

Trong code production, cần bảo đảm span chỉ được kết thúc đúng một lần. Nếu có nhiều nhánh như timeout, cancellation và completion, hãy thiết kế một điểm sở hữu lifecycle duy nhất để tránh gọi `end()` nhiều lần hoặc bỏ quên span.

## 10. Không nhầm Context activation với task lifetime

Một task có thể chạy trong nhiều đoạn thực thi hoặc nhiều callback. Mỗi đoạn cần kích hoạt Context trong phạm vi của thread thực hiện nó. Không cần một Scope duy nhất kéo dài từ lúc gửi task đến lúc task hoàn tất.

Ví dụ một tác vụ gồm ba bước trên các thread khác nhau:

```mermaid
sequenceDiagram
    participant Request as Request Thread
    participant Worker as Worker Thread
    participant Callback as Callback Thread
    Request->>Request: Capture Context
    Request->>Worker: Submit task with Context
    Note over Request: Request Scope closes
    Worker->>Worker: Activate Context
    Worker->>Worker: Run task segment
    Worker->>Worker: Close worker Scope
    Worker->>Callback: Schedule callback with Context
    Callback->>Callback: Activate Context
    Callback->>Callback: Complete operation
    Callback->>Callback: Close callback Scope
```

Context có thể được capture một lần và kích hoạt ở nhiều đoạn thực thi nếu quan hệ trace yêu cầu. Mỗi lần kích hoạt có Scope riêng và phải được đóng tại đúng thread.

Span lifetime có thể bao trùm toàn bộ task, bao gồm cả thời gian chờ giữa các callback. Tuy nhiên, nếu công việc có thời gian chờ rất dài hoặc không còn thuộc vòng đời của request ban đầu, hãy cân nhắc tạo trace riêng hoặc dùng Span Link để thể hiện quan hệ thay vì giữ span cha của request mở quá lâu.

## 11. Spring @Async và TaskExecutor

Spring thường dùng `TaskExecutor` hoặc `@Async` để chuyển công việc sang thread pool. Context không tự động được đảm bảo truyền qua mọi executor. Có thể tích hợp wrapper Context vào executor được cấu hình cho ứng dụng.

Ví dụ cấu hình executor:

```java
@Configuration
public class AsyncConfiguration {
    @Bean
    public ThreadPoolTaskExecutor taskExecutor(TaskDecorator contextTaskDecorator) {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(16);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("app-async-");
        executor.setTaskDecorator(contextTaskDecorator);
        return executor;
    }
}
```

Spring quản lý vòng đời bean và khởi tạo `ThreadPoolTaskExecutor`. `TaskDecorator` được áp dụng cho từng Runnable trước khi chuyển sang worker, nên Context được capture ở thread gửi task và được kích hoạt trong thời gian Runnable chạy. Trong ứng dụng thực tế, cần chọn loại executor và cách tích hợp phù hợp với task rejection, shutdown và các tính năng của `ThreadPoolTaskExecutor`.

Ví dụ TaskDecorator:

```java
@Bean
public TaskDecorator contextTaskDecorator() {
    return task -> Context.current().wrap(task);
}
```

Gắn decorator vào `ThreadPoolTaskExecutor` trước khi khởi tạo executor. Nếu OpenTelemetry Java agent hoặc instrumentation của Spring đã cung cấp propagation cho executor đang dùng, tránh thêm decorator trùng lặp.

Với `@Async`, cần kiểm tra executor thực tế được Spring chọn. Một method có annotation không đảm bảo rằng Context tự động được truyền nếu executor không có integration tương ứng.

## 12. Reactive pipeline và chuyển thread

Reactive stack như Spring WebFlux có thể chuyển execution qua nhiều scheduler và thread. Không nên giả định Context luôn được giữ chỉ vì mã nằm trong cùng một reactive chain.

OpenTelemetry có instrumentation và integration cho một số reactive framework. Khi dùng Reactor, hãy ưu tiên cơ chế context propagation tương thích với phiên bản Reactor, Spring và OpenTelemetry đang triển khai. Kiểm tra cả Reactor Context lẫn OpenTelemetry Context vì chúng là hai cơ chế ngữ cảnh khác nhau.

Một số nguyên tắc:

- Không lưu Span hoặc Scope vào field dùng chung của singleton.
- Không giả định thread hiện tại giữ nguyên giữa các operator.
- Dùng instrumentation hoặc bridge được hỗ trợ để truyền Context qua scheduler.
- Tránh tự bọc callback nếu agent/starter đã thực hiện propagation.
- Kiểm tra trace bằng một request thực tế có nhiều scheduler transition.

## 13. Context trong tiến trình và propagation xuyên dịch vụ

In-process Context và distributed propagation có liên quan nhưng không giống nhau.

| Khái niệm | Phạm vi | Cách hoạt động |
| --- | --- | --- |
| In-process Context | Thread, executor, callback, reactive task trong cùng JVM | Capture Context và kích hoạt bằng Scope hoặc wrap |
| Distributed propagation | HTTP, messaging hoặc ranh giới tiến trình | Inject/extract Context qua header hoặc message metadata |
| Scope | Một vùng thực thi cục bộ | Đặt Context thành current và khôi phục Context trước đó |

Khi ứng dụng gọi một dịch vụ khác, HTTP client instrumentation có thể inject trace context vào header như `traceparent`. Dịch vụ nhận request extract header và tạo Context tương ứng. Đây là distributed propagation.

Khi ứng dụng chuyển công việc sang thread pool trong cùng JVM, không có HTTP header nào được gửi. Cần capture Context trong tiến trình và kích hoạt nó trên thread worker.

## 14. Xử lý cancellation, timeout và task rejection

Một task bất đồng bộ có thể không chạy đến cùng vì executor từ chối, người gọi hủy future, timeout xảy ra hoặc ứng dụng shutdown.

Span phải phản ánh đúng kết quả:

- Nếu task bị executor từ chối trước khi chạy, nơi tạo span cần kết thúc span và ghi nhận lỗi phù hợp.
- Nếu task bị hủy khi đang chạy, task owner cần xử lý cancellation và kết thúc span khi không còn công việc thực tế.
- Nếu timeout chỉ dừng việc chờ của caller nhưng task vẫn chạy, không nên kết thúc span của task trước khi task thật sự kết thúc.
- Nếu ứng dụng shutdown, cần quản lý thời gian chờ task và flush telemetry theo chính sách lifecycle.

Không để hai thành phần cùng chịu trách nhiệm kết thúc một span. Hãy chọn một owner cho lifecycle và bảo đảm mọi đường đi (success, failure, rejection, cancellation) đều đi qua điểm kết thúc đó.

## 15. Lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Span con không có parent | Context không được capture hoặc không được kích hoạt trên worker | Capture trước khi submit và dùng Context.wrap |
| Log trong task không có trace ID | Worker chạy ngoài Context của request/task | Kích hoạt Context trong worker |
| Request tiếp theo gắn nhầm span | Scope không được đóng trên thread pool | Dùng try-with-resources hoặc wrapper tự quản lý Scope |
| Span kết thúc ngay sau khi submit | Gọi end trong thread caller | Kết thúc span tại nơi task hoàn tất |
| Scope bị đóng ở thread khác | Chuyển Scope giữa các thread | Capture Context; tạo Scope mới trên thread đích |
| Scope lồng nhau khôi phục sai Context | Đóng sai thứ tự | Đóng theo LIFO |
| Span kết thúc hai lần | Nhiều callback cùng quản lý lifecycle | Chỉ định một owner và một điểm kết thúc |
| Async callback mất Context | Framework/executor không có propagation integration | Dùng Context.wrap hoặc integration tương ứng |
| Trace kéo dài quá lâu | Span cha của request giữ mở cho task dài hạn | Tách trace hoặc dùng Span Link nếu phù hợp |

Khi debug, kiểm tra trace ID và span ID trước khi submit task và bên trong worker. Nếu hai giá trị không như mong đợi, xem lại thời điểm capture Context và cơ chế wrapper đang dùng.

## 16. Checklist triển khai

- [ ] Phân biệt Span lifetime, Scope lifetime và Task lifetime.
- [ ] Capture Context khi span cha mong muốn đang current.
- [ ] Không chuyển Scope từ thread gọi sang worker.
- [ ] Dùng Context.wrap hoặc Context.makeCurrent trên thread thực hiện task.
- [ ] Đóng Scope trên chính thread đã mở Scope.
- [ ] Đóng Scope theo thứ tự LIFO.
- [ ] Kết thúc span sau khi công việc thực sự hoàn tất.
- [ ] Xử lý task rejection, exception, timeout và cancellation.
- [ ] Không tạo nhiều điểm cùng gọi end cho một span.
- [ ] Kiểm tra propagation trong Spring @Async, TaskExecutor và reactive pipeline.
- [ ] Không thêm wrapper trùng với instrumentation đã có.
- [ ] Phân biệt in-process Context với W3C propagation qua HTTP/message.
- [ ] Kiểm tra trace ID, span ID và parent-child sau khi triển khai.

Tách phạm vi kích hoạt khỏi thời gian tồn tại của công việc giúp OpenTelemetry hoạt động đúng trong ứng dụng Java/Spring Boot có thread pool và xử lý bất đồng bộ. Context snapshot có thể đi theo task; Scope chỉ tồn tại trong vùng thực thi của từng thread; span được kết thúc khi công việc mà nó đại diện thực sự hoàn tất. Khi quản lý riêng ba vòng đời này, ứng dụng tránh được Context leakage, span kết thúc sớm và trace bị đứt khi chuyển thread.
