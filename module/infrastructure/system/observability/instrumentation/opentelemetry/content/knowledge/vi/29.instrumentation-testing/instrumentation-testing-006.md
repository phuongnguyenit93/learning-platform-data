# Kiểm tra bất đồng bộ, hủy công việc và rò rỉ Scope

Trong ứng dụng Java/Spring Boot, một request có thể tạo công việc bất đồng bộ bằng Executor, CompletableFuture, Spring @Async hoặc reactive pipeline. OpenTelemetry cần giữ đúng Context khi công việc chuyển thread, tạo span trong đúng execution scope và kết thúc span khi operation thực sự hoàn tất. Nếu truyền context sai, trace bị đứt; nếu quên đóng Scope, context của request trước có thể rò sang task khác trên thread pool.

Kiểm thử cần bao phủ cả ba hành vi: context được truyền qua ranh giới bất đồng bộ, cancellation được xử lý có kiểm soát và Scope luôn được đóng kể cả khi code trả về, ném exception hoặc bị interrupt. Bài này tập trung vào cách kiểm thử các tình huống đó bằng OpenTelemetry API/SDK, JUnit và in-memory exporter mà không phụ thuộc backend telemetry bên ngoài.

## 1. Phân biệt Span, Context và Scope

Ba khái niệm có vòng đời liên quan nhưng không đồng nhất:

- **Span** đại diện cho một operation. Span có start time, end time, attributes, events, status và quan hệ parent/child.
- **Context** mang execution context hiện tại, thường chứa current Span và Baggage. Context có thể được capture ở thread gửi task rồi activate ở thread thực thi.
- **Scope** là handle kích hoạt một Context trong execution hiện tại. Đóng Scope sẽ khôi phục Context trước đó trên thread hiện tại.

Khi tạo span thủ công, mẫu an toàn là bắt đầu span, kích hoạt nó bằng Scope, rồi đóng Scope trước khi kết thúc span:

~~~java
Span span = tracer.spanBuilder("process-order").startSpan();

try (Scope scope = span.makeCurrent()) {
    processOrder();
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
~~~

Scope nên được đóng bằng try-with-resources để bảo đảm cleanup trên mọi đường thoát. Span phải được end trong finally để không còn span mở khi operation đã kết thúc.

Đóng Scope không tự kết thúc Span. Ngược lại, gọi span.end() cũng không thay thế việc đóng Scope. Hai thao tác có trách nhiệm khác nhau và cần được kiểm thử riêng.

## 2. Vì sao bất đồng bộ dễ làm mất trace context?

Thread pool tái sử dụng worker thread. Thread xử lý request A có thể khác thread chạy task nền. Context hiện tại không tự động xuất hiện ở thread khác nếu không có cơ chế propagation.

~~~mermaid
flowchart LR
    A["Request thread"] --> B["Capture Context"]
    B --> C["Submit task"]
    C --> D["Worker thread"]
    D --> E["Activate captured Context"]
    E --> F["Create child span"]
    F --> G["Close Scope"]
    G --> H["Restore worker Context"]
~~~

Nếu không capture Context, span được tạo trong worker có thể trở thành root span hoặc gắn nhầm parent. Khi đó trace không thể hiện đầy đủ quan hệ giữa request và công việc nền.

Một lỗi khác xảy ra khi Context được activate nhưng Scope không được đóng. Worker thread được tái sử dụng và task tiếp theo có thể nhìn thấy span của task trước. Đây là context leak, có thể làm log, span và baggage gắn nhầm request.

## 3. Capture Context tại thời điểm submit task

Với OpenTelemetry API, lấy Context hiện tại trước khi chuyển task sang executor rồi dùng wrap để kích hoạt nó trong lúc task chạy.

~~~java
Context captured = Context.current();

executor.execute(captured.wrap(() -> {
    Span child = tracer.spanBuilder("background-work").startSpan();

    try (Scope scope = child.makeCurrent()) {
        performBackgroundWork();
    } finally {
        child.end();
    }
}));
~~~

Context được capture ở thread submit. Khi Runnable chạy, wrapper kích hoạt Context đó và khôi phục Context trước đó sau khi Runnable kết thúc.

Nếu tạo child span trong task, span builder lấy parent từ Context đang active. Vì vậy, span mới có cùng Trace ID với parent và Parent Span ID bằng Span ID của span đang active tại thời điểm tạo.

Không gọi Context.current() lần đầu ở worker rồi mong nó tự biết request nào đã submit task. Khi đó bạn chỉ lấy Context hiện tại của worker, không phải Context của request ban đầu.

## 4. Không chia sẻ Scope giữa các thread

Scope gắn với execution hiện tại và phải được đóng trong đúng thread đã kích hoạt nó. Không tạo Scope trên request thread rồi truyền object Scope sang worker để đóng ở đó.

Mẫu sai về mặt vòng đời:

~~~java
Scope scope = parent.makeCurrent();

executor.execute(() -> {
    try {
        doWork();
    } finally {
        scope.close();
    }
});
~~~

Scope được tạo trên thread gửi task nhưng lại đóng trên worker thread. Điều này phá vỡ nguyên tắc quản lý Context theo execution và có thể làm trạng thái thread không nhất quán.

Mẫu đúng là capture Context, rồi tạo Scope riêng trong worker thông qua wrapper hoặc makeCurrent:

~~~java
Context captured = Context.current();

executor.execute(captured.wrap(() -> {
    doWork();
}));
~~~

Ví dụ này dùng captured.wrap để activate và khôi phục Context. Một cách khác là submit Runnable thông thường rồi mở Scope bằng captured.makeCurrent() bên trong worker. Chọn một trong hai cách; không cần activate lặp cùng một Context.

## 5. Kiểm thử Scope lồng nhau

Scope có thể được lồng để một span con trở thành current trong một đoạn code, rồi khi Scope con đóng, Context của span cha được khôi phục.

~~~java
Span outer = tracer.spanBuilder("outer").startSpan();

try (Scope outerScope = outer.makeCurrent()) {
    Span child = tracer.spanBuilder("child").startSpan();

    try {
        try (Scope childScope = child.makeCurrent()) {
            assertEquals(
                child.getSpanContext().getSpanId(),
                Span.current().getSpanContext().getSpanId()
            );
        }

        assertEquals(
            outer.getSpanContext().getSpanId(),
            Span.current().getSpanContext().getSpanId()
        );
    } finally {
        child.end();
    }
} finally {
    outer.end();
}
~~~

Trong ví dụ, child span được tạo khi outer Scope đang active nên span builder tự lấy outer làm parent. Nếu assertion ném lỗi, finally vẫn kết thúc child span.

Kỳ vọng cần kiểm tra:

- Trong outer Scope, current span là outer.
- Trong child Scope, current span là child.
- Sau khi child Scope đóng, current span trở lại outer.
- Sau khi outer Scope đóng, Context ban đầu được khôi phục.
- Span được end đúng một lần sau khi operation kết thúc.

## 6. Kiểm tra Scope được đóng khi có exception

Cleanup phải xảy ra cả khi logic nghiệp vụ ném exception. Dùng try-with-resources và kiểm tra current span sau khi exception thoát khỏi Scope.

~~~java
Span parent = tracer.spanBuilder("request").startSpan();

try (Scope parentScope = parent.makeCurrent()) {
    assertThrows(
        IllegalStateException.class,
        () -> runInstrumentedOperation()
    );

    assertEquals(
        parent.getSpanContext().getSpanId(),
        Span.current().getSpanContext().getSpanId()
    );
} finally {
    parent.end();
}
~~~

Trong runInstrumentedOperation, nếu tạo span riêng thì Scope của span đó phải được đóng trong finally hoặc try-with-resources. Khi method ném exception, Scope con đóng và Context parent được khôi phục.

Không chỉ kiểm tra exception được ném. Cần xác nhận span con đã kết thúc, status/error event được ghi theo policy và current span không còn là span con sau khi method trả về.

## 7. Kiểm thử Context qua Executor

Có thể dùng InMemorySpanExporter để kiểm tra trace relationship mà không cần Collector hoặc backend.

Dependency test thường dùng cùng phiên bản OpenTelemetry SDK:

~~~kotlin
dependencies {
    testImplementation("io.opentelemetry:opentelemetry-sdk-testing")
}
~~~

Nếu dự án dùng OpenTelemetry BOM, hãy quản lý phiên bản nhất quán qua BOM thay vì đặt version khác nhau cho API, SDK và SDK testing.

Ví dụ thiết lập test fixture:

~~~java
class AsyncInstrumentationTest {
    private InMemorySpanExporter exporter;
    private SdkTracerProvider tracerProvider;
    private Tracer tracer;

    @BeforeEach
    void setUp() {
        exporter = InMemorySpanExporter.create();

        tracerProvider = SdkTracerProvider.builder()
            .addSpanProcessor(SimpleSpanProcessor.create(exporter))
            .build();

        OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
            .setTracerProvider(tracerProvider)
            .build();

        tracer = openTelemetry.getTracer("instrumentation-test");
    }

    @AfterEach
    void tearDown() {
        tracerProvider.shutdown().join(10, TimeUnit.SECONDS);
    }
}
~~~

SimpleSpanProcessor phù hợp cho test nhỏ vì export span ngay khi span kết thúc. Với test batching, có thể dùng processor tương ứng và gọi forceFlush trước khi đọc exporter.

## 8. Kiểm tra parent-child relationship qua worker thread

Bài test sau xác minh child span chạy trên worker thread vẫn giữ Trace ID của request và Parent Span ID đúng.

~~~java
@Test
void propagatesContextToExecutorTask() throws Exception {
    ExecutorService executor = Executors.newSingleThreadExecutor();
    Span parent = tracer.spanBuilder("request").startSpan();
    String parentTraceId = parent.getSpanContext().getTraceId();
    String parentSpanId = parent.getSpanContext().getSpanId();

    try (Scope parentScope = parent.makeCurrent()) {
        Context captured = Context.current();

        Future<?> task = executor.submit(captured.wrap(() -> {
            Span child = tracer.spanBuilder("background-work").startSpan();

            try (Scope childScope = child.makeCurrent()) {
                assertEquals(
                    parentTraceId,
                    Span.current().getSpanContext().getTraceId()
                );
            } finally {
                child.end();
            }
        }));

        task.get(5, TimeUnit.SECONDS);
    } finally {
        parent.end();
        executor.shutdown();
        assertTrue(executor.awaitTermination(5, TimeUnit.SECONDS));
    }

    List<SpanData> spans = exporter.getFinishedSpanItems();

    assertEquals(2, spans.size());

    SpanData child = spans.stream()
        .filter(span -> span.getName().equals("background-work"))
        .findFirst()
        .orElseThrow();

    assertEquals(
        parentTraceId,
        child.getTraceId()
    );
    assertEquals(
        parentSpanId,
        child.getParentSpanId()
    );
}
~~~

Đây là ví dụ cấu trúc; trong test thực tế nên lưu parent Trace ID và Span ID vào biến trước khi end parent, để assertion không phụ thuộc việc đọc state từ Span object sau khi kết thúc. Có thể assert trực tiếp từ SpanData của parent và child trong exporter.

Dùng timeout ở Future.get và awaitTermination để test không treo vô hạn khi worker bị lỗi hoặc task không kết thúc.

## 9. Kiểm tra worker thread không bị rò Context

Thread pool tái sử dụng cùng worker cho nhiều task. Sau khi task có Context hoàn tất, task tiếp theo không có parent riêng phải thấy Context ban đầu của worker, thường là không có current span.

~~~java
@Test
void restoresWorkerContextAfterWrappedTask() throws Exception {
    ExecutorService executor = Executors.newSingleThreadExecutor();
    Span parent = tracer.spanBuilder("request").startSpan();

    try (Scope parentScope = parent.makeCurrent()) {
        Context captured = Context.current();

        executor.submit(captured.wrap(() -> {
            Span child = tracer.spanBuilder("background-work").startSpan();
            try (Scope childScope = child.makeCurrent()) {
                doWork();
            } finally {
                child.end();
            }
        })).get(5, TimeUnit.SECONDS);
    } finally {
        parent.end();
    }

    SpanContext workerContext = executor.submit(
        () -> Span.current().getSpanContext()
    ).get(5, TimeUnit.SECONDS);

    assertFalse(workerContext.isValid());

    executor.shutdown();
    assertTrue(executor.awaitTermination(5, TimeUnit.SECONDS));
}
~~~

Dùng single-thread executor để chắc chắn task kiểm tra chạy trên cùng worker vừa xử lý task có trace context. Nếu dùng pool nhiều thread, task tiếp theo có thể chạy trên worker khác và test không phát hiện leak ở worker cũ.

Nếu ứng dụng có Context nền hợp lệ, thay assertion invalid bằng assertion so sánh với Context nền đã biết. Mục tiêu là xác nhận worker được khôi phục đúng trạng thái trước task, không nhất thiết luôn là root Context.

## 10. Kiểm thử cancellation với Future

Cancellation là tín hiệu yêu cầu công việc dừng; nó không tự đóng Span hoặc Scope. Code thực thi phải phản ứng với interruption và chạy cleanup.

Với Future do ExecutorService.submit trả về, cancel(true) thường yêu cầu interrupt thread đang chạy. Task phải hợp tác bằng cách kiểm tra interrupt hoặc dùng API blocking có hỗ trợ interruption.

~~~java
@Test
void cancellationClosesSpanAndScope() throws Exception {
    ExecutorService executor = Executors.newSingleThreadExecutor();
    CountDownLatch started = new CountDownLatch(1);
    AtomicBoolean scopeRestored = new AtomicBoolean(false);
    Span parent = tracer.spanBuilder("request").startSpan();

    try (Scope parentScope = parent.makeCurrent()) {
        Context captured = Context.current();

        Future<?> future = executor.submit(captured.wrap(() -> {
            Span child = tracer.spanBuilder("cancellable-work").startSpan();

            try (Scope childScope = child.makeCurrent()) {
                started.countDown();
                new CountDownLatch(1).await();
            } catch (InterruptedException interrupted) {
                child.addEvent("task.cancelled");
                Thread.currentThread().interrupt();
            } finally {
                child.end();
                scopeRestored.set(
                    Span.current().getSpanContext().getSpanId()
                        .equals(parent.getSpanContext().getSpanId())
                );
            }
        }));

        assertTrue(started.await(5, TimeUnit.SECONDS));
        assertTrue(future.cancel(true));
        executor.shutdown();
        assertTrue(executor.awaitTermination(5, TimeUnit.SECONDS));
    } finally {
        parent.end();
    }

    assertTrue(scopeRestored.get());

    SpanData cancelled = exporter.getFinishedSpanItems().stream()
        .filter(span -> span.getName().equals("cancellable-work"))
        .findFirst()
        .orElseThrow();

    assertTrue(cancelled.getEvents().stream()
        .anyMatch(event -> event.getName().equals("task.cancelled")));
}
~~~

Trong test thực tế, cần bảo đảm executor đã terminate trước khi đọc exporter. Future có thể chuyển sang trạng thái cancelled ngay khi cancel được chấp nhận, trong khi code finally của worker vẫn đang chạy. Vì vậy, chỉ gọi future.isCancelled() không chứng minh Scope đã đóng hoặc span đã end.

## 11. Cancellation không đồng nghĩa với interruption thành công

Một số tác vụ không phản ứng với interrupt, ví dụ vòng lặp không kiểm tra trạng thái interrupt hoặc thư viện blocking không hỗ trợ interruption. Khi đó Future có thể đã báo cancelled nhưng worker vẫn tiếp tục chạy.

Mẫu xử lý hợp tác:

~~~java
while (!Thread.currentThread().isInterrupted()) {
    processNextChunk();
}
~~~

Với blocking operation ném InterruptedException:

~~~java
try {
    waitForNextItem();
} catch (InterruptedException exception) {
    Thread.currentThread().interrupt();
    return;
}
~~~

InterruptedException thường xóa interrupt flag khi được ném. Nếu không chuyển trạng thái interruption cho tầng gọi, hãy khôi phục flag bằng Thread.currentThread().interrupt() trước khi thoát.

Không bắt InterruptedException rồi bỏ qua. Điều đó khiến executor khó dừng và có thể làm task chạy lâu hơn thời hạn shutdown.

## 12. CompletableFuture có semantics cancellation khác

CompletableFuture.cancel(boolean mayInterruptIfRunning) hoàn tất future bằng CancellationException. Tham số mayInterruptIfRunning không được dùng để điều khiển thread đang chạy; cancellation của CompletableFuture không bảo đảm interrupt underlying computation.

Ví dụ propagation Context cho supplier:

~~~java
Context captured = Context.current();

CompletableFuture<Result> future =
    CompletableFuture.supplyAsync(
        captured.wrapSupplier(() -> performWork()),
        executor
    );
~~~

Nếu cần khả năng interrupt computation, giữ tham chiếu tới Future hoặc cancellation token mà executor/task thực sự hỗ trợ. Đừng dựa vào CompletableFuture.cancel(true) để kết thúc một tác vụ blocking.

Khi future bị cancel, span của computation chỉ kết thúc khi code thực thi thật sự dừng và finally chạy. Nếu task tiếp tục chạy, span vẫn cần phản ánh thời gian operation còn hoạt động.

## 13. Kiểm tra task bị hủy trước khi bắt đầu

Task có thể bị cancel khi vẫn còn trong executor queue. Nếu Runnable chưa chạy, code tạo span bên trong Runnable chưa được thực thi và không có span task nào cần end.

Bài test nên phân biệt hai trường hợp:

- **Cancelled before start:** task không chạy, không tạo child span và không có Scope để đóng.
- **Cancelled while running:** task đã tạo span; cancellation phải dẫn đến cleanup và end span sau khi worker thoát.

Có thể dùng CountDownLatch để điều khiển thời điểm task bắt đầu. Tránh dùng Thread.sleep để đoán lịch thực thi vì nó tạo test flaky.

Nếu nghiệp vụ cần ghi nhận cả công việc bị hủy trước khi bắt đầu, tạo một span hoặc event ở tầng submit/cancellation coordinator; không tạo span trong task chưa từng chạy rồi kỳ vọng nó tự xuất hiện.

## 14. Quy tắc kết thúc Span khi task bị hủy

Cancellation không phải lúc nào cũng là lỗi. Ví dụ người dùng rời trang hoặc request timeout khiến tác vụ nền không còn cần thiết; đây có thể là một kết quả điều khiển bình thường.

Chọn cách ghi nhận theo semantics của operation:

- Dùng event hoặc attribute phù hợp để ghi nhận cancellation nếu cần chẩn đoán.
- Chỉ đặt status ERROR khi operation thực sự thất bại theo định nghĩa của hệ thống.
- Ghi exception nếu có exception đại diện cho lỗi.
- Không giữ span mở sau khi task đã kết thúc.
- Không gọi end nhiều lần ở nhiều nhánh cancellation và normal completion.

Nếu cancellation là lỗi nghiệp vụ hoặc làm operation không hoàn thành theo hợp đồng, có thể ghi status ERROR theo policy. Nếu cancellation là luồng điều khiển bình thường, status có thể giữ UNSET. Tránh dùng một quy tắc chung cho mọi loại task.

## 15. Spring @Async và TaskDecorator

Spring @Async chạy method trên executor được cấu hình. Để truyền OpenTelemetry Context, có thể dùng TaskDecorator capture Context tại thời điểm task được submit.

~~~java
@Bean
TaskDecorator openTelemetryContextDecorator() {
    return task -> Context.current().wrap(task);
}

@Bean(name = "applicationTaskExecutor")
ThreadPoolTaskExecutor applicationTaskExecutor(
        TaskDecorator openTelemetryContextDecorator) {

    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(16);
    executor.setQueueCapacity(100);
    executor.setTaskDecorator(openTelemetryContextDecorator);
    executor.setThreadNamePrefix("app-async-");
    executor.initialize();
    return executor;
}
~~~

Kiểm thử bằng cách gọi method @Async từ một span đang active, chờ task hoàn thành bằng latch/future rồi xác minh span con có Trace ID và parent phù hợp.

Nếu Java Agent hoặc instrumentation Spring/Executor đã tự truyền Context, không thêm decorator thứ hai khi chưa xác định cơ chế hiện tại. Test nên xác minh hành vi quan sát được thay vì giả định cần một cách triển khai cụ thể.

TaskDecorator chỉ đảm bảo Context được wrap cho task. Custom MDC values cần propagation riêng nếu logging integration không tự xử lý; không đồng nhất MDC map với OpenTelemetry Context.

## 16. Kiểm thử exception trong async task

Một task bất đồng bộ có thể ném exception sau khi request thread đã trả về. Cần kiểm tra:

- Child span ghi exception nếu policy yêu cầu.
- Span status phản ánh lỗi.
- Scope được đóng trong finally.
- Parent Context được khôi phục sau task.
- Exception được chuyển tới Future hoặc error handler phù hợp.
- Không có span bị bỏ quên vì exception không quay về caller thread.

Ví dụ:

~~~java
Context captured = Context.current();

Future<?> future = executor.submit(captured.wrap(() -> {
    Span span = tracer.spanBuilder("async-operation").startSpan();

    try (Scope scope = span.makeCurrent()) {
        performWork();
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}));
~~~

Caller cần quan sát kết quả Future hoặc error handler. Nếu exception chỉ bị nuốt trong worker, telemetry có thể ghi lỗi nhưng ứng dụng không xử lý failure đúng cách.

## 17. Công việc nền sống lâu hơn request

Không phải mọi task được submit trong request đều nên giữ parent span của request làm parent mãi mãi. Nếu công việc tách khỏi request và tiếp tục sau khi request kết thúc, cần chọn mô hình trace phù hợp.

Hai lựa chọn thường gặp:

- **Child span:** phù hợp khi task là phần tiếp nối trực tiếp của operation request và vòng đời task nằm trong mô hình parent-child dự kiến.
- **New trace with link:** phù hợp khi task là operation độc lập, được xếp hàng hoặc chạy lâu sau khi request kết thúc; span mới có thể liên kết đến SpanContext đã khởi tạo công việc.

Span Link giúp giữ quan hệ nhân quả mà không giả vờ rằng request span vẫn đang hoạt động. Quyết định phụ thuộc semantics nghiệp vụ và cách hệ thống xử lý background job.

Không giữ Scope của request mở qua thời gian chờ queue. Capture Context để tạo child hoặc link theo thiết kế; không giữ một Scope sống xuyên qua thread boundary.

## 18. Kiểm thử rò MDC riêng với rò OpenTelemetry Context

MDC và OpenTelemetry Context là hai cơ chế khác nhau. Một task có thể không rò current span nhưng vẫn rò MDC key như request.id hoặc tenant.id; ngược lại, MDC có thể được dọn nhưng OpenTelemetry Scope chưa đóng.

Vì vậy, test cần kiểm tra riêng:

- Span.current() sau khi task kết thúc.
- Context.current() sau khi wrapper trả về.
- MDC.getCopyOfContextMap() trên worker được tái sử dụng.
- Các custom context values cần propagation.
- Cleanup khi task ném exception hoặc bị cancel.

Nếu logging instrumentation tự đồng bộ trace ID/span ID từ current span vào MDC, hãy xác minh hành vi theo version agent và logging framework. Không dùng MDC assertion thay cho SpanContext assertion.

## 19. Test reactive cancellation

Với Reactor/WebFlux, cancellation có thể xảy ra khi subscriber hủy subscription hoặc downstream không còn yêu cầu dữ liệu. Thread có thể thay đổi theo scheduler; không dựa vào ThreadLocal đơn thuần để giữ Context.

Các điểm cần kiểm thử:

- Trace context được giữ qua publishOn/subscribeOn và flatMap theo instrumentation đang dùng.
- Cancellation signal đi đến upstream và cleanup được gọi.
- Span kết thúc khi publisher kết thúc, lỗi hoặc bị cancel theo instrumentation.
- Context không rò giữa hai subscriber chạy trên cùng scheduler.
- Custom MDC được khôi phục sau signal nếu logging bridge sử dụng ThreadLocal.

Dùng StepVerifier để điều khiển subscription và cancellation trong test reactive. Tránh dùng delay thực dài; dùng virtual time khi operator có timer và test cần kiểm soát thời gian.

## 20. Dùng InMemorySpanExporter để kiểm tra SpanData

InMemorySpanExporter cho phép test đọc các span đã kết thúc. Nó giúp xác minh:

- Span name.
- Trace ID và Span ID.
- Parent Span ID.
- Start/end timestamps.
- Attributes và events.
- Status code.
- Span kind.

Ví dụ assertion:

~~~java
List<SpanData> spans = exporter.getFinishedSpanItems();

SpanData asyncSpan = spans.stream()
    .filter(span -> span.getName().equals("background-work"))
    .findFirst()
    .orElseThrow();

assertEquals(SpanKind.INTERNAL, asyncSpan.getKind());
assertEquals(StatusCode.UNSET, asyncSpan.getStatus().getStatusCode());
assertTrue(asyncSpan.getEndEpochNanos() >= asyncSpan.getStartEpochNanos());
~~~

Exporter chỉ nhận span đã được end và processor đã export. Nếu test dùng BatchSpanProcessor, gọi forceFlush với timeout trước khi đọc. Sau mỗi test, reset exporter hoặc tạo exporter mới để tránh dữ liệu từ test trước ảnh hưởng kết quả.

Không kiểm tra ID cụ thể được sinh ngẫu nhiên. Hãy so sánh quan hệ giữa Trace ID, Span ID và Parent Span ID của các SpanData trong cùng test.

## 21. Test Scope cleanup bằng trạng thái trước và sau

Một test tốt lưu lại Context trước khi activate Scope, sau đó xác nhận trạng thái được khôi phục:

~~~java
Context before = Context.current();
Span span = tracer.spanBuilder("scope-test").startSpan();

try (Scope scope = span.makeCurrent()) {
    assertEquals(
        span.getSpanContext().getSpanId(),
        Span.current().getSpanContext().getSpanId()
    );
} finally {
    span.end();
}

assertSame(before, Context.current());
~~~

Tùy implementation, Context object có thể được wrap hoặc tương đương theo giá trị; nếu identity assertion không phù hợp với test setup, so sánh SpanContext hoặc giá trị Context cần thiết thay vì phụ thuộc object identity.

Để kiểm tra leak trên executor, chạy task kiểm tra tiếp theo trên cùng worker thread. Test đó phải thấy Context nền như trước khi task đầu tiên chạy.

## 22. Tránh test bất đồng bộ flaky

Các nguyên nhân thường làm test async không ổn định:

- Dùng Thread.sleep để đoán task đã chạy.
- Không đặt timeout cho Future.get hoặc latch.await.
- Đọc exporter trước khi span được end hoặc batch được flush.
- Dùng cached thread pool khiến test không chắc cùng worker.
- Không shutdown executor sau test.
- Không chờ executor terminate trước khi kiểm tra cleanup.
- Chia sẻ exporter giữa test chạy song song mà không reset.
- Dựa vào thứ tự span hoàn tất thay vì tìm theo tên/attribute.
- Kiểm tra timestamp tuyệt đối thay vì quan hệ thời gian.

Dùng CountDownLatch, Future, barrier và single-thread executor khi cần điều khiển thứ tự. Timeout phải đủ để CI chậm vẫn chạy được nhưng ngắn để lỗi không treo cả test suite.

## 23. Ma trận kiểm thử đề xuất

| Kịch bản | Điều kiện | Kết quả cần xác minh |
|---|---|---|
| Context propagation bình thường | Task chạy trên worker khác | Child giữ Trace ID và parent ID đúng |
| Scope lồng nhau | Activate parent rồi child | Đóng child khôi phục parent |
| Exception | Task ném runtime exception | Scope đóng, span end, exception được ghi theo policy |
| Cancel trước start | Task còn trong queue | Task body không chạy và không tạo span nội bộ |
| Cancel khi đang chạy | Worker nhận interruption | Task cleanup và span kết thúc |
| Task bỏ qua interrupt | Code không hợp tác | Test phát hiện worker vẫn chạy, không giả định cancel đã dừng |
| Thread reuse | Cùng worker chạy task kế tiếp | Context của task trước không còn |
| CompletableFuture cancel | Future bị cancel | Không giả định underlying computation đã interrupt |
| Spring @Async | TaskDecorator/instrumentation hoạt động | Context được truyền và cleanup |
| Reactor cancel | Subscription bị cancel | Cleanup và span lifecycle đúng |
| MDC cleanup | Worker được tái sử dụng | Custom MDC không rò giữa task |
| Batch export | Dùng BatchSpanProcessor | forceFlush trước khi assert exporter |

## 24. Checklist trước khi merge instrumentation async

- [ ] Capture OpenTelemetry Context ở nơi submit task.
- [ ] Activate Context trong đúng worker thread.
- [ ] Không chia sẻ Scope giữa các thread.
- [ ] Mọi Scope được đóng bằng try-with-resources hoặc finally.
- [ ] Mọi span được end khi operation kết thúc.
- [ ] Parent-child relationship được xác minh bằng SpanData.
- [ ] Exception path được kiểm thử.
- [ ] Cancellation trước start và trong lúc chạy được phân biệt.
- [ ] Future cancellation và CompletableFuture cancellation được hiểu đúng.
- [ ] Task xử lý interruption hợp tác.
- [ ] Thread pool reuse không làm rò Context.
- [ ] MDC cleanup được kiểm tra riêng.
- [ ] Executor được shutdown và await termination trong test.
- [ ] InMemorySpanExporter được flush/reset đúng cách.
- [ ] Reactive cancellation được kiểm thử nếu ứng dụng dùng Reactor/WebFlux.
- [ ] Detached background work dùng parent hoặc link phù hợp semantics.

## 25. Kết luận

Kiểm thử bất đồng bộ của OpenTelemetry cần xác minh Context được capture ở thread gửi task, activate trong worker và khôi phục sau khi task kết thúc. Scope phải được đóng trên đúng thread đã mở nó; span phải được end trong mọi đường thoát, kể cả exception và cancellation. Cancellation là tín hiệu điều khiển, không bảo đảm computation đã dừng và cũng không tự kết thúc span.

Dùng JUnit, Executor có kiểm soát, CountDownLatch, Future và InMemorySpanExporter để kiểm tra trace ID, parent span, event, status và span lifecycle mà không phụ thuộc Collector hoặc backend. Kiểm tra worker thread được tái sử dụng để phát hiện Context leak; kiểm tra MDC riêng để phát hiện log metadata rò giữa task. Khi test bao phủ cả normal completion, exception, cancel-before-start, cancel-while-running và reactive cancellation, nhóm phát triển có bằng chứng rằng instrumentation giữ đúng quan hệ trace mà không làm nhiễm context giữa các request.
