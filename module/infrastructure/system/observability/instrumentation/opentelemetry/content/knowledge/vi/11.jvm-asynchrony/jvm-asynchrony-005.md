# Luồng ảo (virtual threads) và ranh giới tác vụ

Virtual threads của Java giúp ứng dụng xử lý số lượng lớn tác vụ đồng thời, đặc biệt là công việc thường xuyên chờ I/O như gọi HTTP, truy vấn database hoặc đọc message. Trong ứng dụng Java/Spring Boot có OpenTelemetry, mỗi tác vụ vẫn cần trace context phù hợp và span phải phản ánh đúng vòng đời công việc. Việc một tác vụ chạy trên virtual thread không tự động bảo đảm context từ request nguồn đã được truyền sang đó.

Cần phân biệt hai việc: **lập lịch thực thi** và **truyền ngữ cảnh quan sát**. Virtual thread quyết định tác vụ chạy trên luồng nào; OpenTelemetry Context xác định span và baggage nào đang active trong tác vụ. Khi tạo ranh giới bất đồng bộ, hãy chụp Context ở phía gửi, kích hoạt nó trong tác vụ đích, rồi quản lý span và Scope đến đúng thời điểm hoàn tất.

## 1. Virtual threads trong mô hình đồng thời của JVM

Platform thread thường gắn với một luồng hệ điều hành. Tạo và duy trì số lượng rất lớn platform thread có chi phí đáng kể, vì vậy ứng dụng truyền thống thường dùng thread pool để tái sử dụng một số lượng thread hữu hạn.

Virtual thread là luồng nhẹ do JVM quản lý. JVM có thể tạm dừng virtual thread khi nó chờ một số thao tác blocking được hỗ trợ và sử dụng lại platform thread làm carrier để chạy virtual thread khác. Một tác vụ blocking vì thế không nhất thiết giữ một platform thread trong toàn bộ thời gian chờ.

Có thể hình dung:

~~~text
Ứng dụng
  ├── Virtual thread A ──┐
  ├── Virtual thread B ──┼── JVM scheduler ── Platform thread (carrier)
  ├── Virtual thread C ──┤
  └── Virtual thread D ──┘
~~~

Các điểm quan trọng:

- Virtual thread là đối tượng Thread thực sự trong Java, có stack và trạng thái thực thi riêng.
- JVM lập lịch virtual thread lên các carrier platform thread.
- Một virtual thread có thể tạm dừng và tiếp tục trên carrier khác.
- Virtual thread phù hợp với nhiều tác vụ đồng thời có thời gian chờ I/O.
- Virtual thread không làm CPU nhanh hơn; công việc tính toán nặng vẫn bị giới hạn bởi số lõi CPU.
- Không nên tạo một thread pool lớn các virtual thread chỉ để tái sử dụng chúng; mô hình thông thường là tạo một virtual thread cho mỗi task.

Virtual threads được hoàn thiện trong Java 21. Ứng dụng cần chạy trên JDK hỗ trợ tính năng này và dùng framework tương thích.

## 2. Virtual thread không tự truyền OpenTelemetry Context

OpenTelemetry Java lưu Context hiện tại qua cơ chế context storage, thường gắn với thread thực thi. Trong cùng một virtual thread, việc gọi `Context.current()` và `Span.current()` hoạt động theo cách quen thuộc: khi một Scope được kích hoạt, các thao tác bên trong thread đó nhìn thấy context tương ứng.

Tuy nhiên, một virtual thread mới là một thread thực thi khác. Không nên giả định nó tự nhận OpenTelemetry Context của thread đã tạo hoặc submit công việc. Cần capture context tại ranh giới task và wrap tác vụ.

Ví dụ tình huống:

~~~mermaid
sequenceDiagram
    participant R as Request thread
    participant C as OpenTelemetry Context
    participant E as Executor
    participant V as Virtual thread
    R->>C: Context.current()
    R->>E: Submit task đã wrap
    E->>V: Chạy task trên virtual thread
    V->>C: Kích hoạt Context đã capture
    V->>V: Tạo span con và xử lý
    V->>C: Đóng Scope, khôi phục context
~~~

Nếu task được submit mà không có propagation, span tạo trong virtual thread có thể trở thành root span. Trace khi đó mất quan hệ với request đã khởi phát tác vụ. Với một thread pool dùng platform thread, context còn có nguy cơ rò sang task khác nếu Scope không được đóng đúng cách; với virtual thread, mỗi task có vòng đời thread riêng nhưng vẫn cần truyền context rõ ràng.

Không dùng InheritableThreadLocal hoặc cơ chế tự truyền biến để thay thế OpenTelemetry Context. Hãy dùng API Context và instrumentation được hỗ trợ.

## 3. Chụp Context tại ranh giới gửi task

Cách cơ bản là capture `Context.current()` khi request hoặc operation nguồn còn active, rồi bọc `Runnable` hoặc `Callable`:

~~~java
Context captured = Context.current();

Thread.startVirtualThread(captured.wrap(() -> {
    Span span = tracer.spanBuilder("report.generate")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        generateReport();
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
}));
~~~

Trong ví dụ:

1. `Context.current()` được gọi ở request thread.
2. `captured.wrap(...)` tạo một Runnable gắn với context đó.
3. `Thread.startVirtualThread(...)` chạy Runnable trên virtual thread mới.
4. Khi wrapper chạy, Context đã capture được kích hoạt.
5. Span `report.generate` được tạo bên trong context đó nên có thể trở thành span con của operation nguồn.
6. Scope được đóng và span được kết thúc khi tác vụ hoàn tất.

Hãy capture context trước khi chuyển task. Nếu chỉ gọi `Context.current()` bên trong lambda khi virtual thread đã bắt đầu, code sẽ đọc context của virtual thread mới chứ không phải context request nguồn.

## 4. Dùng ExecutorService tạo virtual thread cho mỗi task

Trong Java 21, `Executors.newVirtualThreadPerTaskExecutor()` tạo một ExecutorService khởi chạy virtual thread mới cho mỗi task được submit. Đây là cách phổ biến để tổ chức các tác vụ blocking đồng thời.

~~~java
@Bean(destroyMethod = "close")
ExecutorService virtualTaskExecutor() {
    return Executors.newVirtualThreadPerTaskExecutor();
}

Quote createQuote(String sku, ExecutorService executor) throws Exception {
    Context captured = Context.current();

    Future<Inventory> inventoryFuture =
        executor.submit(captured.wrap(
            () -> inventoryClient.lookup(sku)
        ));

    Future<Pricing> pricingFuture =
        executor.submit(captured.wrap(
            () -> pricingClient.getPrice(sku)
        ));

    Inventory inventory = inventoryFuture.get();
    Pricing pricing = pricingFuture.get();
    return buildQuote(inventory, pricing);
}
~~~

Cả hai task được capture cùng context nguồn, nên span được tạo bên trong từng task có thể liên kết với operation đã khởi phát chúng. Nếu cần quan sát riêng hai lời gọi, tạo span con cho từng task hoặc dựa vào instrumentation HTTP client đang dùng.

Một số nguyên tắc:

- Tạo executor ở cấp ứng dụng và inject vào service; không tạo executor mới cho mỗi request.
- Đóng ExecutorService khi chủ sở hữu của nó kết thúc. Với Java 21, ExecutorService hỗ trợ AutoCloseable, nên có thể dùng try-with-resources trong ví dụ có phạm vi ngắn.
- Không dùng virtual thread như một cách tạo tài nguyên vô hạn. Số task đồng thời vẫn cần được kiểm soát theo khả năng của database, downstream service và hệ thống.
- Không dùng `Executors.newFixedThreadPool(...)` chỉ để giới hạn số virtual thread. Hãy giới hạn tài nguyên mà task sử dụng bằng semaphore, connection pool, rate limiter hoặc admission control phù hợp.

## 5. Bọc executor để capture context ở mỗi lần submit

Khi executor được dùng chung bởi nhiều request, có thể dùng `Context.taskWrapping(...)`:

~~~java
Executor contextAwareExecutor =
    Context.taskWrapping(virtualTaskExecutor);

contextAwareExecutor.execute(() -> refreshInventoryCache());
~~~

Ở đây `virtualTaskExecutor` là ExecutorService bean được quản lý ở cấp ứng dụng như ví dụ trước. Mỗi lần task được gửi qua executor wrapper, Context hiện tại ở nơi gửi được capture và kích hoạt khi task chạy. Điều này hữu ích khi nhiều request dùng chung một executor; bean gốc vẫn chịu trách nhiệm quản lý shutdown.

Phân biệt với cách capture một Context cụ thể:

| Cách | Context được chọn khi nào? | Trường hợp sử dụng |
|---|---|---|
| `captured.wrap(runnable)` | Khi tạo wrapper cho task | Một task gắn với một operation cụ thể |
| `captured.wrap(callable)` | Khi tạo wrapper cho callable | Task trả về kết quả |
| `Context.taskWrapping(executor)` | Tại mỗi lần submit qua executor đã wrap | Executor dùng chung cho nhiều request |
| `Thread.startVirtualThread(captured.wrap(task))` | Khi tạo wrapper trước lúc start thread | Một virtual thread độc lập cho một task |

Nếu tạo wrapper từ `Context.current()` ở lúc khởi động ứng dụng rồi giữ nó dùng cho mọi request, wrapper có thể giữ context gốc thay vì context của từng request. Với executor dùng chung, hãy capture theo từng lần submit.

## 6. Tạo span cho từng tác vụ và quản lý lifecycle

Virtual thread là đơn vị thực thi; span là đơn vị quan sát. Không phải cứ tạo virtual thread là phải tạo span mới, nhưng các tác vụ cần điều tra độc lập nên có span riêng.

~~~java
Context taskContext = Context.current();

Callable<OrderDetails> task = taskContext.wrap(() -> {
    Span span = tracer.spanBuilder("order.load-details")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        return orderService.loadDetails(orderId);
    } catch (RuntimeException exception) {
        span.recordException(exception);
        span.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        span.end();
    }
});

Future<OrderDetails> result = executor.submit(task);
~~~

Các quy tắc lifecycle:

- Capture Context khi operation nguồn còn active.
- Tạo span khi task thực sự bắt đầu, không tạo span quá sớm cho task có thể nằm lâu trong queue.
- Kích hoạt span bằng `makeCurrent()` trong lúc xử lý.
- Đóng Scope trong cùng thread thực thi.
- Kết thúc span khi phần công việc mà span mô tả thực sự hoàn tất.
- Ghi nhận exception và trạng thái lỗi trước khi kết thúc span.

Nếu instrumentation HTTP client hoặc JDBC đã tạo CLIENT span, không tạo một CLIENT span thủ công trùng cho cùng lời gọi. Có thể tạo INTERNAL span bao quanh logic nghiệp vụ của task nếu cần một đơn vị chẩn đoán riêng.

## 7. Ranh giới task: công việc thuộc request hay công việc nền?

Việc capture Context không quyết định parent span phải sống bao lâu. Cần xác định quan hệ giữa task và request:

- **Task là một phần của request:** request chỉ hoàn tất khi các task cần thiết đã hoàn tất. Parent span nên bao trùm thời gian thực tế của công việc.
- **Task chạy nền sau khi response đã trả về:** task có lifecycle độc lập. Có thể tạo root span riêng và thêm link đến SpanContext của request nguồn.
- **Task được gửi qua broker:** dùng producer/consumer instrumentation và truyền context qua message headers.
- **Task định kỳ:** thường tạo root span cho mỗi lần chạy, không giữ context của request trước.

Ví dụ background task độc lập có link đến span nguồn:

~~~java
SpanContext sourceSpan =
    Span.fromContext(Context.current()).getSpanContext();

executor.submit(() -> {
    SpanBuilder builder = tracer.spanBuilder("order.reconcile")
        .setNoParent();

    if (sourceSpan.isValid()) {
        builder.addLink(sourceSpan);
    }

    Span background = builder.startSpan();
    try (Scope scope = background.makeCurrent()) {
        reconcileOrder();
    } catch (RuntimeException exception) {
        background.recordException(exception);
        background.setStatus(StatusCode.ERROR);
        throw exception;
    } finally {
        background.end();
    }
});
~~~

Trong ví dụ này, task không kế thừa parent-child trực tiếp. Link cho biết tác vụ nền được khởi phát bởi span nguồn mà không kéo dài vòng đời request span.

Không nên kết thúc SERVER span ngay khi trả HTTP response nếu ứng dụng vẫn coi công việc async là một phần của request nhưng chưa hoàn tất. Ngược lại, không giữ SERVER span mở hàng phút chỉ để bao trùm một job nền độc lập.

## 8. Spring Boot và virtual-thread task executor

Spring Framework 6.1 trở lên có hỗ trợ executor dùng virtual threads qua `VirtualThreadTaskExecutor` và `SimpleAsyncTaskExecutor`. Spring Boot 3.2 trở lên hỗ trợ cấu hình virtual threads qua thuộc tính `spring.threads.virtual.enabled` khi chạy trên Java 21 trở lên. Hành vi cụ thể còn phụ thuộc loại executor được auto-configure và bean do ứng dụng tự khai báo.

Ví dụ cấu hình Spring dùng `SimpleAsyncTaskExecutor`:

~~~java
@Bean
SimpleAsyncTaskExecutor applicationTaskExecutor() {
    SimpleAsyncTaskExecutor executor =
        new SimpleAsyncTaskExecutor("app-vt-");

    executor.setVirtualThreads(true);
    executor.setTaskDecorator(
        task -> Context.current().wrap(task)
    );

    return executor;
}
~~~

Với Spring Boot có hỗ trợ thuộc tính virtual threads, cấu hình có thể bắt đầu từ:

~~~properties
spring.threads.virtual.enabled=true
~~~

Cần kiểm tra executor thực tế mà `@Async`, scheduling và các thành phần khác đang sử dụng. Một custom executor có thể thay thế auto-configuration. Nếu Java Agent đã instrument executor hoặc framework và đã xử lý context propagation, hãy xác minh hành vi trước khi thêm TaskDecorator khác.

Ví dụ dùng `@Async`:

~~~java
@Async("applicationTaskExecutor")
public CompletableFuture<Void> refreshCache(String key) {
    Span span = tracer.spanBuilder("cache.refresh")
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        cacheService.refresh(key);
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

Ví dụ trên minh họa công việc đồng bộ hoàn tất trong lần gọi method. Nếu method trả về Future mà công việc tiếp tục sau khi method trả về, phải kết thúc span trong callback hoàn tất thật sự thay vì trong `finally` của method.

## 9. ThreadLocal, virtual thread và OpenTelemetry Context

Virtual threads hỗ trợ `ThreadLocal`, nên thư viện dựa trên ThreadLocal có thể hoạt động trong một virtual thread. Tuy nhiên, cần chú ý:

- Mỗi virtual thread có trạng thái thread-local riêng; không coi carrier thread là nơi giữ context nghiệp vụ của task.
- Khi một virtual thread kết thúc, trạng thái thread-local của nó cũng kết thúc theo thread đó.
- Việc tạo rất nhiều virtual thread cùng nhiều ThreadLocal có thể làm tăng bộ nhớ.
- Context không tự động đi qua ranh giới sang virtual thread khác chỉ vì task được tạo từ virtual thread hiện tại.
- `InheritableThreadLocal` có semantics riêng của Java; không nên dựa vào nó để thay thế OpenTelemetry Context propagation.

OpenTelemetry Java thường lưu current Context qua thread-local storage. Khi một span được kích hoạt trên virtual thread, code chạy trong virtual thread đó có thể đọc được span hiện tại. Để truyền sang virtual thread mới, hãy dùng `Context.wrap(...)`, `Context.taskWrapping(...)` hoặc instrumentation tương thích.

Không lưu object lớn, request payload hoặc dữ liệu tồn tại lâu trong ThreadLocal. Giữ Scope ngắn và đóng đúng cách để tránh giữ tham chiếu không cần thiết.

## 10. Structured concurrency và nhóm tác vụ con

Một request có thể khởi chạy nhiều tác vụ con cần phối hợp kết quả. Structured concurrency hướng tới việc tổ chức các task con theo phạm vi lexical của task cha: cha khởi chạy, chờ hoặc hủy các task con, rồi kết thúc phạm vi.

API `StructuredTaskScope` đã trải qua các giai đoạn preview và thay đổi giữa các phiên bản JDK. Khi sử dụng, phải kiểm tra trạng thái API và cú pháp của JDK mục tiêu. Dù dùng API nào, nguyên tắc telemetry vẫn giống nhau:

1. Capture Context trước khi fork từng task.
2. Mỗi task con kích hoạt context tương ứng.
3. Tạo span riêng nếu task có ý nghĩa quan sát độc lập.
4. Khi task thất bại hoặc bị hủy, ghi nhận kết quả theo đúng semantics của operation.
5. Chờ hoặc hủy task con trước khi đóng span cha nếu chúng thuộc cùng một operation.

Với fan-out nhiều tác vụ độc lập, mỗi child span có thể cùng parent là span request. Nếu task được tách khỏi vòng đời request, dùng root span và link như phần trước.

## 11. Cancellation, timeout và lỗi

Virtual threads hỗ trợ interruption theo cơ chế Thread của Java. Khi Future bị hủy với `cancel(true)`, tác vụ có thể nhận interrupt. Code cần xử lý interruption đúng cách để dừng công việc và giải phóng tài nguyên.

Một số nguyên tắc quan sát:

- Timeout ở caller không nhất thiết có nghĩa task phía dưới đã dừng.
- Nếu task bị cancel, ghi nhận trạng thái hoặc event phù hợp theo chính sách instrumentation.
- Không bắt `InterruptedException` rồi bỏ qua cờ interrupt; thường cần khôi phục trạng thái bằng `Thread.currentThread().interrupt()` nếu không tiếp tục ném exception.
- Kết thúc span trong `finally` để không bỏ sót khi task bị lỗi hoặc hủy.
- Phân biệt timeout của request, timeout của Future và timeout của downstream call.
- Tránh ghi cùng một lỗi ở nhiều span theo cách tạo ra nhiều bản ghi không có ý nghĩa.

Ví dụ xử lý interruption:

~~~java
try {
    downstreamCall();
} catch (InterruptedException exception) {
    span.addEvent("task.interrupted");
    span.setStatus(StatusCode.ERROR, "Task interrupted");
    Thread.currentThread().interrupt();
    throw new IllegalStateException("Task interrupted", exception);
}
~~~

Nếu ứng dụng dùng exception riêng cho cancellation, cần ánh xạ trạng thái theo semantics của framework và phiên bản OpenTelemetry đang triển khai. Không mặc định mọi cancellation đều là lỗi hệ thống; cancellation có thể là kết quả bình thường của timeout hoặc chính sách điều phối.

## 12. Virtual threads không thay thế backpressure

Virtual threads giúp tạo nhiều tác vụ đồng thời với chi phí thread thấp hơn, nhưng không làm downstream service có thêm năng lực. Nếu mỗi request tạo hàng trăm task và tất cả cùng truy cập database, connection pool hoặc API bên ngoài, hệ thống vẫn có thể quá tải.

Cần kiểm soát tài nguyên bằng:

- Semaphore hoặc bulkhead để giới hạn số lời gọi đồng thời đến một dependency.
- Connection pool có giới hạn và timeout rõ ràng.
- Rate limiter hoặc admission control để từ chối tải vượt khả năng.
- Queue hữu hạn khi cần đệm công việc.
- Timeout và deadline xuyên suốt chuỗi lời gọi.
- Giới hạn kích thước batch và số tác vụ fan-out trên mỗi request.

Không dùng kích thước thread pool làm giới hạn concurrency khi chuyển sang virtual-thread-per-task executor. Hãy giới hạn chính tài nguyên khan hiếm. Metrics về số task đang chạy, thời gian chờ semaphore, connection pool usage, downstream latency và lỗi timeout giúp phát hiện quá tải.

## 13. Pinning và chi phí của virtual threads

Virtual thread thường nhường carrier khi blocking operation được JVM hỗ trợ. Tuy nhiên, một số vùng thực thi có thể giữ carrier trong lúc virtual thread bị block, được gọi là pinning. Điều này làm giảm lợi ích về khả năng mở rộng.

Trên các JDK đầu tiên có virtual threads, blocking bên trong một số vùng `synchronized` hoặc native call có thể gây pinning. Hành vi đã thay đổi qua các phiên bản JDK; ví dụ JDK 24 cải thiện monitor synchronization để virtual threads có thể unmount trong nhiều tình huống trước đây bị pin. Cần kiểm tra JDK mục tiêu và công cụ chẩn đoán tương ứng.

Các lưu ý vận hành:

- Tránh giữ monitor trong lúc thực hiện I/O blocking kéo dài.
- Kiểm tra native library và driver có hành vi blocking đặc biệt.
- Dùng công cụ chẩn đoán JDK để phát hiện pinning và carrier saturation.
- Không tối ưu bằng cách chuyển mọi synchronized sang lock khác nếu chưa đo đạc.
- Đo throughput, latency, CPU, memory và số lượng task đồng thời trên tải đại diện.

Virtual threads phù hợp với workload có nhiều lần chờ. Với tính toán CPU-bound, cần giới hạn song song theo số CPU khả dụng thay vì tạo không giới hạn task.

## 14. Tránh tạo span trùng với auto instrumentation

Java Agent có thể tự động instrument HTTP server, HTTP client, JDBC, messaging và một số executor/framework. Khi chuyển sang virtual threads, hãy kiểm tra instrumentation hiện có trước khi thêm span thủ công.

Một số nguyên tắc:

1. Để agent tạo SERVER span cho request nếu framework đã được hỗ trợ.
2. Để HTTP client instrumentation tạo CLIENT span cho outbound request nếu đã được hỗ trợ.
3. Tạo INTERNAL span cho logic nghiệp vụ riêng có giá trị chẩn đoán.
4. Kiểm tra propagation qua virtual-thread executor trong phiên bản agent đang dùng.
5. Không tạo thêm span chỉ để ghi nhận việc JVM tạo một virtual thread, trừ khi đó là hoạt động cần quan sát riêng.
6. Không instrument cùng một task bằng cả wrapper thủ công và cơ chế tự động mà không hiểu tác động.

Khi nâng cấp JDK hoặc Java Agent, kiểm thử lại context propagation, span parentage và log correlation. Khả năng hỗ trợ framework có thể khác nhau theo phiên bản.

## 15. Ví dụ kiểm thử Context trên virtual thread

Một kiểm thử cần chứng minh span con trên virtual thread có đúng parent và context không rò sang task khác. Trong ví dụ, `executor` là ExecutorService được tạo bằng `Executors.newVirtualThreadPerTaskExecutor()`.

~~~java
Context parentContext = Context.current();
SpanContext expectedParent =
    Span.fromContext(parentContext).getSpanContext();

Future<SpanContext> childContextFuture =
    executor.submit(parentContext.wrap(() -> {
        Span child = tracer.spanBuilder("test.virtual-child").startSpan();
        try (Scope scope = child.makeCurrent()) {
            return child.getSpanContext();
        } finally {
            child.end();
        }
    }));

SpanContext childContext = childContextFuture.get();

assert childContext.isValid();
assert childContext.getTraceId().equals(expectedParent.getTraceId());
assert !childContext.getSpanId().equals(expectedParent.getSpanId());
~~~

Đây là ví dụ minh họa; trong test thực tế nên dùng assertion của framework test thay cho Java `assert`, vì Java assertions có thể bị tắt. Cũng cần bảo đảm `parentContext` đang chứa một span hợp lệ khi test bắt đầu. Xác minh worker không giữ context sau khi wrapper hoàn tất và task độc lập kế tiếp không kế thừa span của task trước.

Các kịch bản nên có:

- Một request tạo nhiều virtual thread con.
- Task thành công và task ném exception.
- Future timeout hoặc bị cancel.
- Một task bị tách thành background span với link.
- Nhiều task đồng thời gọi chung một dependency có semaphore.
- Context và baggage được khôi phục đúng sau khi task hoàn tất.

## 16. Checklist triển khai virtual threads với OpenTelemetry

- [ ] JDK mục tiêu hỗ trợ virtual threads và framework đang dùng tương thích.
- [ ] Đã chọn rõ executor hoặc cơ chế tạo virtual thread.
- [ ] Context được capture trước khi task chuyển sang virtual thread khác.
- [ ] Task được wrap bằng Context hoặc executor có propagation phù hợp.
- [ ] Span được tạo cho hoạt động cần quan sát, không tạo span trùng auto instrumentation.
- [ ] Scope được đóng trong cùng virtual thread.
- [ ] Span kết thúc khi công việc thực sự hoàn tất.
- [ ] Background task tách khỏi request dùng root span và link khi phù hợp.
- [ ] Cancellation, timeout và interruption được xử lý rõ ràng.
- [ ] Tài nguyên downstream được bảo vệ bằng semaphore, pool, rate limit hoặc admission control.
- [ ] Đã đánh giá ThreadLocal usage, pinning, CPU và memory.
- [ ] Có kiểm thử parent context, baggage, lỗi và context leakage.

## 17. Kết luận

Virtual threads giúp Java/Spring Boot xử lý nhiều tác vụ đồng thời, nhất là workload blocking I/O. Chúng thay đổi cách JVM lập lịch thread, nhưng không thay thế OpenTelemetry Context và không tự giải quyết ranh giới quan sát giữa các tác vụ.

Khi tạo virtual thread hoặc submit task qua executor, hãy capture Context ở phía gửi và wrap task trước khi chạy. Tạo span cho công việc cần chẩn đoán, quản lý Scope và lifecycle đúng thời điểm, dùng link cho background task tách khỏi request, đồng thời kiểm soát downstream concurrency bằng backpressure. Khi phối hợp đúng các yếu tố này, trace có thể phản ánh chính xác quan hệ giữa request và các tác vụ chạy trên virtual threads.
