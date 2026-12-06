# Chụp Context trước khi chuyển công việc sang nơi khác

OpenTelemetry Context mang thông tin gắn với hoạt động đang diễn ra, trong đó có current span và baggage. Trong ứng dụng Java/Spring Boot, context thường được kích hoạt khi xử lý HTTP request hoặc message. Khi công việc chuyển sang thread khác, executor, callback hoặc tác vụ bất đồng bộ, context không tự động đi theo mọi cách thực thi. Nếu không chụp context tại thời điểm chuyển giao, span tạo ở thread đích có thể trở thành root span hoặc gắn nhầm vào trace khác.

Cách làm đúng là lấy context khi hoạt động nguồn còn active, sau đó bọc tác vụ bằng context đó trước khi gửi đi. Khi tác vụ chạy, wrapper kích hoạt context đã chụp và khôi phục context trước đó khi hoàn tất. Điều này giữ đúng quan hệ trace trong cùng tiến trình mà không cần tự truyền trace ID qua biến toàn cục hoặc ThreadLocal.

## 1. Context trong cùng tiến trình là gì?

OpenTelemetry Context là đối tượng bất biến dùng để mang dữ liệu ngữ cảnh giữa các thao tác. Những dữ liệu thường gặp gồm:

- Current span, để span được tạo tiếp theo có thể kế thừa parent context.
- Baggage, gồm các cặp key-value được truyền theo context.
- Các giá trị context khác do instrumentation hoặc thư viện tích hợp đặt vào.

Trong Java, API chính để truy cập context hiện tại là:

~~~java
Context context = Context.current();
Span currentSpan = Span.current();
~~~

`Context.current()` trả về context đang được kích hoạt trên luồng thực thi hiện tại. `Span.current()` lấy span gắn với context đó. Nếu chưa có span active, `Span.current()` trả về một span không hợp lệ theo API.

Context không đồng nghĩa với Span. Span mô tả một hoạt động quan sát; Context là gói ngữ cảnh có thể mang span cùng dữ liệu khác. Một context có thể được chụp, giữ lại và kích hoạt ở thread khác.

## 2. Context.current() và Scope

Khi một span được tạo, nó chưa tự động trở thành current span. Muốn thao tác bên trong scope tạo span con theo đúng parent, cần kích hoạt span:

~~~java
Span span = tracer.spanBuilder("order.calculate").startSpan();

try (Scope scope = span.makeCurrent()) {
    calculateOrder();
    callPricingService();
} finally {
    span.end();
}
~~~

`makeCurrent()` tạo một Scope và đặt context chứa span thành current trên luồng hiện tại. Khi Scope được đóng, context trước đó được khôi phục. Dùng try-with-resources để Scope luôn được đóng, kể cả khi có exception.

Các quy tắc cần nhớ:

- Mở Scope trước khi gọi các thao tác cần kế thừa context.
- Đóng Scope đúng một lần; nếu có scope lồng nhau, đóng theo thứ tự ngược với lúc mở.
- Không giữ Scope để đóng trên thread khác.
- Kết thúc span bằng `end()` sau khi hoạt động mà span đại diện đã hoàn tất.
- Không gọi `makeCurrent()` rồi bỏ quên Scope; context có thể rò sang công việc tiếp theo nếu thread được tái sử dụng.

Context storage mặc định của OpenTelemetry Java thường gắn context với thread hiện tại. Vì vậy, khi code chuyển sang thread khác, cần cơ chế propagation rõ ràng.

## 3. Vì sao phải chụp Context trước khi chuyển công việc?

Giả sử một request được xử lý trong SERVER span. Trong lúc xử lý, ứng dụng gửi một tác vụ sang thread pool để tính toán hoặc tải dữ liệu bổ sung.

~~~mermaid
sequenceDiagram
    participant R as Request thread
    participant C as Context hiện tại
    participant E as Executor
    participant W as Worker thread
    R->>C: Context.current() khi span còn active
    R->>E: Gửi task đã được wrap bằng Context
    E->>W: Chạy task trên thread khác
    W->>C: Kích hoạt context đã chụp
    W->>W: Tạo span con và thực hiện công việc
    W->>C: Đóng Scope, khôi phục context cũ
~~~

Nếu chỉ gửi một `Runnable` thông thường, worker thread có thể không có context của request nguồn. Khi đó, `Span.current()` trên worker có thể là span không hợp lệ. Nếu code tự quản lý ThreadLocal sai, worker còn có thể giữ context từ một task trước đó.

Chụp context trước khi submit bảo đảm tác vụ nhận ngữ cảnh tại thời điểm được tạo. Không đợi đến khi task bắt đầu mới gọi `Context.current()` rồi kỳ vọng lấy được context của request ban đầu; lúc đó task đã ở thread khác.

## 4. Bọc Runnable, Callable và Executor

OpenTelemetry Context cung cấp các phương thức `wrap(...)` để bọc tác vụ. Wrapper kích hoạt context đã chụp trong lúc chạy và khôi phục context trước đó sau khi tác vụ kết thúc.

### 4.1. Runnable

~~~java
Context capturedContext = Context.current();

executor.execute(capturedContext.wrap(() -> {
    Span child = tracer.spanBuilder("order.load-details").startSpan();
    try (Scope scope = child.makeCurrent()) {
        loadOrderDetails();
    } catch (RuntimeException exception) {
        child.recordException(exception);
        child.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        child.end();
    }
}));
~~~

`capturedContext` được lấy trên request thread khi context nguồn còn active. Khi worker chạy task, wrapper đặt context đó thành current. Vì vậy, span `order.load-details` tạo bên trong task có thể kế thừa parent từ context đã chụp.

### 4.2. Callable và Future

Với `Callable`, cách làm tương tự:

~~~java
Context capturedContext = Context.current();

Callable<OrderDetails> task = capturedContext.wrap(
        () -> orderService.loadOrderDetails(orderId)
);

Future<OrderDetails> future = executorService.submit(task);
~~~

Khi callable chạy, context đã chụp được kích hoạt trong phạm vi lời gọi. Kết quả trả về qua Future không tự mang context; nếu xử lý kết quả trong callback khác, callback đó cũng cần được bọc hoặc chạy trên executor có propagation.

### 4.3. Bọc Executor dùng chung

Nếu muốn mọi task submit qua executor đều nhận context của nơi gửi task, có thể dùng:

~~~java
Executor contextAwareExecutor = Context.taskWrapping(executor);
~~~

`Context.taskWrapping(executor)` tạo executor wrapper chụp context hiện tại tại thời điểm mỗi task được gửi qua executor. Điều này khác với việc tạo wrapper từ `Context.current().wrap(executor)` ở lúc khởi động ứng dụng: cách thứ hai gắn executor với context tại thời điểm wrapper được tạo, thường là context gốc chứ không phải context riêng của từng request.

| Cách | Thời điểm chụp context | Phù hợp khi |
|---|---|---|
| `capturedContext.wrap(runnable)` | Khi tạo wrapper cho task | Mỗi task cần gắn với context cụ thể |
| `capturedContext.wrap(callable)` | Khi tạo wrapper cho callable | Tác vụ trả về kết quả |
| `Context.taskWrapping(executor)` | Mỗi lần task được submit qua executor bọc | Dùng executor chung cho nhiều request |
| `capturedContext.wrap(executor)` | Khi tạo executor wrapper | Wrapper chỉ phục vụ một context đã xác định |

Không tạo thread pool mới cho mỗi request chỉ để truyền context. Hãy dùng executor được quản lý ở cấp ứng dụng và bọc task hoặc executor đúng thời điểm.

## 5. Spring @Async và TaskDecorator

Spring `@Async` chuyển lời gọi sang executor khác. Nếu executor không có context propagation, current span của request có thể không xuất hiện trong phương thức bất đồng bộ.

Spring cung cấp `TaskDecorator` để bọc task trước khi executor chạy:

~~~java
@Bean
TaskDecorator openTelemetryTaskDecorator() {
    return task -> Context.current().wrap(task);
}
~~~

Gắn decorator vào `ThreadPoolTaskExecutor`:

~~~java
@Bean
ThreadPoolTaskExecutor applicationTaskExecutor(
        TaskDecorator openTelemetryTaskDecorator) {

    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(8);
    executor.setMaxPoolSize(32);
    executor.setQueueCapacity(200);
    executor.setTaskDecorator(openTelemetryTaskDecorator);
    executor.setThreadNamePrefix("app-async-");
    executor.initialize();
    return executor;
}
~~~

Khi Spring áp dụng decorator lúc submit task, `Context.current()` được đọc ở ranh giới gửi task. Task đã wrap sẽ kích hoạt context đó khi chạy trên worker thread.

Phương thức bất đồng bộ có thể tạo span nghiệp vụ riêng:

~~~java
@Async("applicationTaskExecutor")
public CompletableFuture<Void> refreshOrderCache(String orderId) {
    Span span = tracer.spanBuilder("order.cache.refresh").startSpan();
    try (Scope scope = span.makeCurrent()) {
        cacheService.refresh(orderId);
        return CompletableFuture.completedFuture(null);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}
~~~

Ví dụ trên chỉ phù hợp khi công việc kết thúc trước khi method trả về. Nếu công việc thật sự tiếp tục sau khi trả về Future, span phải bao quanh phần công việc bất đồng bộ thực sự hoặc được kết thúc trong callback khi Future hoàn tất.

Nếu Java Agent đã instrument Spring `@Async` hoặc executor đang dùng, hãy kiểm tra trước khi thêm TaskDecorator thủ công để tránh nhiều lớp propagation không cần thiết.

## 6. CompletableFuture và callback

`CompletableFuture` có thể chạy continuation trên thread khác, đặc biệt với `thenApplyAsync`, `thenComposeAsync` hoặc executor chung. Không nên giả định context tự đi qua mọi callback.

Có thể chụp context và bọc executor dùng cho chuỗi tác vụ:

~~~java
Context capturedContext = Context.current();
Executor contextAwareExecutor = capturedContext.wrap(executor);

CompletableFuture<Order> orderFuture =
    CompletableFuture.supplyAsync(
        () -> orderService.loadOrder(orderId),
        contextAwareExecutor
    );

return orderFuture.thenApplyAsync(
    order -> enrichOrder(order),
    contextAwareExecutor
);
~~~

Executor wrapper được tạo trong phạm vi context của request. Các task được submit qua wrapper sẽ chạy với context đã chụp. Nếu continuation cần context khác, hãy chụp context phù hợp tại ranh giới submit tương ứng.

Với callback đăng ký trực tiếp:

~~~java
Context callbackContext = Context.current();

future.whenComplete(
    callbackContext.wrapBiConsumer((result, error) -> {
        if (error != null) {
            recordAsyncFailure(error);
        } else {
            processResult(result);
        }
    })
);
~~~

Chữ ký callback có thể yêu cầu `BiConsumer` thay vì `Runnable`. OpenTelemetry Java API có các wrapper tương ứng cho function, consumer, supplier và callback hai tham số ở những phiên bản hỗ trợ. Chọn đúng wrapper theo chữ ký callback và kiểm tra phiên bản API đang dùng.

## 7. Scheduled task, retry và công việc nền

Scheduled task thường chạy lặp lại và có thể không bắt nguồn từ request đang active. Không chụp context của request đầu tiên rồi giữ nó cho mọi lần chạy tiếp theo.

Với tác vụ nền độc lập, mỗi lần chạy có thể tạo root span riêng:

~~~java
scheduler.scheduleAtFixedRate(() -> {
    Span span = tracer.spanBuilder("inventory.reconcile")
        .setNoParent()
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        reconcileInventory();
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}, 0, 5, TimeUnit.MINUTES);
~~~

Nếu tác vụ được lên lịch do một request cụ thể và cần giữ quan hệ nhân quả với request đó, hãy chụp context lúc schedule. Tuy nhiên, nếu tác vụ chạy sau khi request span đã kết thúc hoặc sống độc lập lâu dài, cân nhắc tạo span mới không có parent và thêm link đến span nguồn thay vì kéo dài quan hệ parent-child không phản ánh đúng vòng đời.

Với retry, mỗi lần thử có thể được mô tả bằng INTERNAL span con hoặc event trong span thao tác lớn hơn. Mỗi lần retry phải giữ đúng context của operation gốc; tránh dùng context của request khác do thread pool tái sử dụng.

## 8. Parent span và vòng đời công việc bất đồng bộ

Chụp đúng context không tự giải quyết vòng đời span. Một lỗi thiết kế thường gặp là tạo task con, kết thúc span cha ngay khi HTTP response được trả về, rồi task con tiếp tục chạy lâu hơn span cha.

Điều này có thể tạo trace mà child span bắt đầu hoặc kết thúc sau parent span. Quan hệ parent vẫn hợp lệ về mặt định danh, nhưng thời gian trên trace có thể gây khó hiểu nếu span cha được hiểu là bao trùm toàn bộ công việc.

Chọn mô hình theo ý nghĩa nghiệp vụ:

- **Công việc là một phần của request:** giữ operation cha mở đến khi công việc cần thiết hoàn tất, hoặc dùng cơ chế async request lifecycle phù hợp để span server kết thúc đúng thời điểm.
- **Công việc được tách thành background task:** tạo span mới cho task. Nếu cần biểu diễn quan hệ nhân quả với request gốc, thêm link đến SpanContext đã chụp.
- **Công việc được xếp hàng để xử lý sau:** dùng mô hình producer/consumer và propagation qua message headers thay vì giữ một span HTTP mở trong thời gian chờ queue.

Ví dụ tạo span background độc lập và link với span nguồn:

~~~java
Context sourceContext = Context.current();
SpanContext sourceSpanContext =
    Span.fromContext(sourceContext).getSpanContext();

executor.execute(() -> {
    SpanBuilder builder = tracer.spanBuilder("order.background-reconcile")
        .setNoParent();

    if (sourceSpanContext.isValid()) {
        builder.addLink(sourceSpanContext);
    }

    Span backgroundSpan = builder.startSpan();
    try (Scope scope = backgroundSpan.makeCurrent()) {
        reconcileOrder();
    } catch (RuntimeException exception) {
        backgroundSpan.recordException(exception);
        backgroundSpan.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        backgroundSpan.end();
    }
});
~~~

Ở đây context nguồn chỉ được dùng để lấy SpanContext làm link. Task có trace/span lifecycle riêng, không phụ thuộc vào việc parent request còn active hay không.

## 9. Reactor và Spring WebFlux

Reactor dùng mô hình thực thi reactive, trong đó một pipeline có thể chuyển qua nhiều scheduler và thread. Context của Reactor và OpenTelemetry Context là hai cơ chế khác nhau. Không nên giả định ThreadLocal context luôn đi theo mọi operator hoặc scheduler hop.

Với Spring WebFlux/Reactor:

- Ưu tiên Java Agent hoặc instrumentation tương thích với phiên bản Reactor đang dùng.
- Xác minh context propagation qua `publishOn`, `subscribeOn`, callback và operator bất đồng bộ.
- Nếu tự viết operator hoặc bridge giữa Reactor Context và OpenTelemetry Context, dùng cơ chế tích hợp được tài liệu hóa cho stack đang triển khai.
- Không lấy `Context.current()` ở một thread bất kỳ rồi cho rằng đó là context của subscriber.
- Kiểm thử trace xuyên suốt pipeline, bao gồm nhánh lỗi và retry.

Một số phiên bản Spring/Reactor tích hợp context propagation qua thư viện hoặc cơ chế riêng. Khả năng hỗ trợ phụ thuộc phiên bản và cấu hình. Không bật nhiều hook hoặc bridge cùng lúc khi chưa xác định cơ chế nào đang sở hữu việc truyền context.

## 10. Baggage và dữ liệu ngữ cảnh

Baggage là tập key-value gắn vào OpenTelemetry Context. Baggage có thể được đọc trong tác vụ đã nhận context và được truyền tiếp qua ranh giới dịch vụ khi propagator được cấu hình.

Ví dụ:

~~~java
Baggage baggage = Baggage.current();
String tenantTier = baggage.getEntryValue("tenant.tier");
~~~

Khi chụp Context trước khi submit task, baggage trong context đó cũng đi cùng wrapper. Điều này hữu ích nếu tác vụ cần thông tin phân loại hoặc định tuyến đã được cho phép.

Không đưa password, token, session cookie, email hoặc dữ liệu cá nhân nhạy cảm vào baggage. Baggage có thể được truyền xuyên dịch vụ và xuất hiện ở nhiều thành phần. Chỉ mang dữ liệu tối thiểu, kích thước nhỏ và được kiểm soát bằng allowlist.

Không dùng baggage thay cho Resource attributes hoặc span attributes. Resource nhận diện thực thể tạo telemetry; span attributes mô tả hoạt động; baggage mang dữ liệu ngữ cảnh cần truyền qua các bước xử lý.

## 11. Context và MDC trong logging

Nhiều ứng dụng Java dùng MDC của SLF4J/Logback để gắn trace ID hoặc span ID vào log pattern. MDC thường gắn với thread, vì vậy khi chuyển task sang worker thread, MDC có thể không được truyền cùng OpenTelemetry Context.

Nếu cần log correlation:

- Dùng logging instrumentation hoặc bridge tương thích để đọc current span và đưa trace ID/span ID vào log.
- Nếu ứng dụng tự quản lý MDC, capture và restore MDC riêng ở ranh giới task; không giả định OpenTelemetry Context wrapper tự động sao chép mọi MDC key.
- Xóa hoặc khôi phục MDC trong `finally` để tránh dữ liệu của request trước xuất hiện trong log của task sau.
- Kiểm tra log trong callback bất đồng bộ, không chỉ trên request thread.

OpenTelemetry Context propagation và MDC propagation có liên quan nhưng không phải cùng một cơ chế. Có thể context đã đúng mà MDC chưa đúng, hoặc MDC còn sót lại trong khi current span không hợp lệ.

## 12. Những lỗi thường gặp khi truyền Context trong tiến trình

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| Span trên worker trở thành root | Task được submit mà không wrap context | Chụp Context trước khi submit và wrap task |
| Span gắn nhầm request | ThreadLocal hoặc context tự quản lý bị tái sử dụng sai | Dùng Context/Scope chuẩn và đóng Scope trong mọi nhánh |
| Baggage biến mất trong callback | Callback chạy ở thread khác không có context | Wrap callback hoặc executor tại thời điểm đăng ký/submit |
| Trace ID đúng nhưng log thiếu trace ID | MDC không được truyền cùng OTel Context | Dùng logging bridge hoặc propagate MDC riêng |
| Span cha kết thúc trước công việc con | Parent lifecycle không bao trùm async work | Thiết kế lại vòng đời hoặc dùng span link cho background work |
| Context rò sang task tiếp theo | Scope không được đóng hoặc đóng sai thứ tự | Dùng try-with-resources và không chia sẻ Scope giữa thread |
| Reactive pipeline mất context | Scheduler hop không có bridge phù hợp | Dùng instrumentation/context propagation tương thích Reactor |
| Scheduled job mang baggage cũ | Tác vụ lặp dùng context đã chụp từ request trước | Tạo context riêng cho mỗi lần chạy hoặc root span độc lập |

## 13. Kiểm thử context propagation

Một kiểm thử tốt cần chứng minh context được chụp đúng, khôi phục đúng và không rò rỉ giữa các task.

Có thể kiểm tra theo các bước:

1. Tạo một span cha và kích hoạt bằng `makeCurrent()`.
2. Chụp `Context.current()` ngay trước khi submit một task.
3. Trong task, tạo span con và xác minh parent SpanContext khớp span nguồn.
4. Sau khi task hoàn tất, xác minh thread worker khôi phục context trước đó.
5. Submit task thứ hai không có context và xác minh nó không kế thừa context của task đầu.
6. Thử nhánh exception để xác minh Scope vẫn được đóng.
7. Kiểm tra baggage có mặt trong task đã wrap và không xuất hiện trong task độc lập.
8. Với Reactor/WebFlux, kiểm tra qua các scheduler hop và nhánh lỗi/retry.

Trong unit test, có thể dùng in-memory exporter hoặc test span processor phù hợp với phiên bản SDK. Tránh phụ thuộc vào thứ tự chạy test nếu dùng GlobalOpenTelemetry; mỗi test nên quản lý lifecycle và context isolation rõ ràng.

## 14. Checklist trước khi chuyển công việc sang thread khác

- [ ] Context được chụp khi operation nguồn còn active.
- [ ] Task được wrap trước khi gửi vào executor hoặc đăng ký callback.
- [ ] Không gọi `Context.current()` lần đầu trong worker để tìm context của request nguồn.
- [ ] Scope được mở và đóng trong cùng thread, theo thứ tự phù hợp.
- [ ] Không giữ Scope qua ranh giới async.
- [ ] Executor dùng chung được quản lý ở cấp ứng dụng; không tạo thread pool theo request.
- [ ] Spring `@Async` có TaskDecorator hoặc instrumentation tương thích.
- [ ] CompletableFuture continuation được chạy trên executor có propagation.
- [ ] Reactor/WebFlux dùng cơ chế context propagation phù hợp phiên bản.
- [ ] Parent span có lifecycle phù hợp; background task độc lập cân nhắc dùng link.
- [ ] Baggage chỉ chứa dữ liệu tối thiểu và không có secret.
- [ ] MDC được propagate/restore riêng nếu cần log correlation.
- [ ] Có kiểm thử ngăn context rò giữa các task và request.

## 15. Kết luận

OpenTelemetry Context giúp giữ current span và baggage trong cùng tiến trình. Khi công việc chuyển sang thread, executor, callback hoặc scheduler khác, cần chụp context ở nơi gửi task và bọc tác vụ để context được kích hoạt trong lúc chạy. `Context.current().wrap(...)` phù hợp với task cụ thể; `Context.taskWrapping(executor)` phù hợp khi muốn chụp context tại mỗi lần submit qua executor dùng chung.

Trong ứng dụng Java/Spring Boot, có thể áp dụng propagation cho Runnable, Callable, Spring `@Async`, CompletableFuture và các pipeline reactive theo đúng cơ chế hỗ trợ của phiên bản đang dùng. Luôn quản lý Scope đúng vòng đời, phân biệt context propagation với MDC và propagation qua mạng, đồng thời chọn parent span hoặc link theo vòng đời thực tế của công việc bất đồng bộ.
