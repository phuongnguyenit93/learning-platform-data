# Thread pool và yêu cầu khôi phục ngữ cảnh sau tác vụ

Thread pool giúp ứng dụng Java tái sử dụng worker thread để xử lý nhiều tác vụ mà không phải tạo thread mới cho từng request. Cách làm này tiết kiệm tài nguyên, nhưng cũng tạo ra một yêu cầu quan trọng đối với OpenTelemetry: ngữ cảnh của tác vụ hiện tại phải được kích hoạt khi tác vụ chạy và phải được khôi phục khi tác vụ kết thúc. Nếu Context của request trước còn sót lại trên worker thread, tác vụ tiếp theo có thể mang nhầm trace ID, span cha hoặc baggage.

OpenTelemetry Java cung cấp Context để mang span hiện tại và các giá trị ngữ cảnh trong tiến trình. Khi gửi Runnable hoặc Callable sang executor, cần capture Context ở phía submit rồi kích hoạt Context đó trong phạm vi thực thi trên worker. Khi tác vụ kết thúc, Context trước đó trên worker phải được khôi phục, kể cả khi tác vụ trả về, ném exception hoặc bị hủy trong lúc chạy.

Bài này giải thích vòng đời Context trong thread pool, cách dùng Context.wrap() và Context.taskWrapping(), cách tích hợp Spring TaskExecutor và CompletableFuture, các trường hợp scheduled task, rejection và cancellation, cùng cách kiểm thử để bảo đảm worker thread không mang Context từ tác vụ trước sang tác vụ sau.

## Vì sao thread pool cần khôi phục Context?

Trong Java, ContextStorage mặc định của OpenTelemetry thường gắn Context hiện tại với thread đang thực thi. Khi một Context được kích hoạt bằng makeCurrent(), các lời gọi bên trong thread có thể đọc nó qua Context.current() hoặc lấy span hiện tại qua Span.current(). Khi Scope đóng, Context trước đó được khôi phục.

Thread pool tái sử dụng worker thread. Một worker có thể lần lượt xử lý request A, request B và một tác vụ nền. Nếu Scope của request A không được đóng, worker có thể tiếp tục mang Context A khi chạy request B. Tác vụ B khi tạo span mà không chỉ định parent tường minh có thể nối nhầm vào trace A; log correlation cũng có thể chứa trace ID không thuộc request B.

~~~mermaid
flowchart TD
    A["Worker thread nhận Task A"] --> B["Kích hoạt Context A"]
    B --> C["Task A hoàn tất"]
    C --> D{"Scope đã được đóng?"}
    D -->|"Có"| E["Khôi phục Context trước Task A"]
    D -->|"Không"| F["Context A còn sót trên worker"]
    E --> G["Worker nhận Task B"]
    F --> G
    G --> H["Task B đọc Context hiện tại"]
    H --> I["Đúng Context hoặc Context A bị rò"]
~~~

Vì vậy, yêu cầu không chỉ là truyền đúng Context sang worker. Mỗi tác vụ còn phải kết thúc trong trạng thái Context sạch như trước khi nó bắt đầu trên worker đó. Hai việc này có liên hệ nhưng khác nhau:

- **Propagation:** worker nhận được Context của tác vụ đã submit.
- **Restoration:** sau khi tác vụ kết thúc, Context được kích hoạt trước tác vụ được khôi phục.

## Vòng đời Context khi submit tác vụ

Một lần truyền Context an toàn thường có bốn giai đoạn:

1. **Capture:** lấy Context.current() ở thread submit, khi Context của request hoặc công việc cha vẫn đang hoạt động.
2. **Submit:** gắn Context đã capture vào Runnable/Callable hoặc executor wrapper.
3. **Activate:** worker kích hoạt Context đã capture trong lúc chạy tác vụ.
4. **Restore:** khi tác vụ hoàn tất, wrapper đóng Scope và khôi phục Context trước đó trên worker.

~~~mermaid
sequenceDiagram
    participant R as Request thread
    participant E as Executor queue
    participant W as Worker thread
    R->>R: Context.current()
    R->>E: submit(Context đã capture + task)
    E->>W: Worker lấy task
    W->>W: Context.makeCurrent()
    W->>W: Chạy task và instrumentation
    W->>W: Scope.close() trong finally
    Note over W: Khôi phục Context trước task
    W-->>E: Task hoàn tất
~~~

Capture phải xảy ra ở thread submit. Nếu chỉ gọi Context.current() bên trong Runnable mà chưa truyền Context, lệnh đó đọc Context của worker thread tại thời điểm chạy, không phải Context của request đã gửi tác vụ. Đây là nguyên nhân phổ biến khiến span nền trở thành root hoặc nối nhầm vào một trace khác.

## Dùng Context.wrap(Runnable)

Cách trực tiếp nhất là capture Context rồi wrap Runnable:

~~~java
Context captured = Context.current();

executor.execute(captured.wrap(() -> {
    Span span = tracer.spanBuilder("generate-invoice").startSpan();
    try (Scope scope = span.makeCurrent()) {
        invoiceService.generate();
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR, "Invoice generation failed");
        throw error;
    } finally {
        span.end();
    }
}));
~~~

Context.wrap(Runnable) trả về một Runnable bao quanh tác vụ gốc. Khi worker chạy wrapper, Context đã capture được kích hoạt; khi Runnable kết thúc, wrapper đóng Scope và khôi phục Context trước đó. Scope do wrapper quản lý không cần được ứng dụng tự đóng.

Span được tạo bên trong tác vụ vẫn cần vòng đời riêng. Trong ví dụ, span generate-invoice được kết thúc trong finally; Context.wrap() không tự gọi span.end() và cũng không thay thế quản lý vòng đời span. Nếu span được makeCurrent(), Scope của span phải đóng trước khi span kết thúc.

Có thể dùng cùng cách với Callable:

~~~java
Context captured = Context.current();

Future<Invoice> future = executor.submit(
    captured.wrap(() -> invoiceService.createInvoice())
);
~~~

Callable được wrap sẽ chạy dưới Context đã capture và trả kết quả như Callable gốc. Nếu Callable ném exception, wrapper vẫn khôi phục Context trước khi exception được truyền qua Future.

## Dùng Context.taskWrapping(Executor)

Nếu nhiều nơi trong ứng dụng cần submit tác vụ với Context hiện tại, có thể bọc executor một lần bằng Context.taskWrapping():

~~~java
Executor contextAwareExecutor = Context.taskWrapping(rawExecutor);

public void scheduleInvoice() {
    contextAwareExecutor.execute(() -> invoiceService.generate());
}
~~~

Executor được bọc sẽ lấy Context hiện tại tại thời điểm tác vụ được submit và tự wrap từng tác vụ. Nhờ vậy, mỗi lần submit có thể mang Context của request khác nhau dù cùng dùng một pool worker.

Phân biệt hai cách:

| Cách | Thời điểm capture | Phù hợp khi |
|---|---|---|
| Context.current().wrap(task) | Khi gọi wrap(task) | Chỉ một hoặc một vài tác vụ cần Context được chọn rõ ràng |
| Context.taskWrapping(executor) | Khi submit từng tác vụ qua executor đã bọc | Nhiều thành phần dùng chung executor và cần capture Context riêng cho mỗi lần submit |
| Context.current().wrap(executor) | Khi tạo wrapper executor | Cần mọi tác vụ của wrapper dùng cùng Context đã capture tại thời điểm tạo wrapper |

Không tạo Context.current().wrap(executor) một lần ở lúc khởi động ứng dụng rồi dùng wrapper đó cho mọi request nếu mục tiêu là capture Context của từng request. Wrapper loại này giữ Context tại thời điểm nó được tạo. Với executor dùng chung nhiều request, Context.taskWrapping(executor) thường phù hợp hơn vì capture theo từng lần submit.

Các overload của Context.taskWrapping() và Context.wrap() phụ thuộc phiên bản OpenTelemetry Context API. Kiểm tra version dependency của dự án và dùng API có trong phiên bản đó. Dù chọn API nào, cần xác nhận thời điểm capture đúng với điểm submit và việc khôi phục diễn ra sau mỗi lần chạy.

## Khôi phục Context sau khi tác vụ kết thúc

Context.wrap() thực hiện việc kích hoạt và khôi phục Context theo phạm vi của wrapper. Nếu tự viết wrapper, phải đặt close() trong finally:

~~~java
Context captured = Context.current();

executor.execute(() -> {
    try (Scope scope = captured.makeCurrent()) {
        processBackgroundJob();
    }
});
~~~

try-with-resources bảo đảm Scope đóng khi processBackgroundJob() hoàn tất bình thường, return sớm hoặc ném exception. Khi Scope đóng, Context trước đó trên worker được khôi phục.

Không viết mã chỉ đóng Scope ở nhánh thành công:

~~~java
// Không an toàn: exception có thể khiến Scope không được đóng.
Scope scope = captured.makeCurrent();
processBackgroundJob();
scope.close();
~~~

Không chuyển Scope từ thread submit sang worker để đóng sau. Scope đại diện cho một lần kích hoạt trên thread tạo nó. Truyền Context, sau đó để worker tự gọi makeCurrent() và tự đóng Scope trên chính worker.

Restoration cũng không đồng nghĩa xóa Context về Context.root() sau mỗi tác vụ. Worker có thể đang được một framework hoặc executor quản lý với một Context hợp lệ trước khi task chạy. Đóng Scope đúng cách sẽ khôi phục chính Context trước đó, thay vì áp đặt một Context rỗng.

## Vì sao Context.wrap() không sửa được Scope bị rò từ trước?

Giả sử một tác vụ cũ đã quên đóng Scope, khiến worker còn Context A. Tác vụ mới được wrap với Context B. Khi chạy, wrapper kích hoạt B; khi kết thúc, wrapper khôi phục Context trước wrapper, tức Context A đang bị rò. Wrapper đã làm đúng phần việc của nó nhưng không thể biết A là trạng thái hợp lệ hay là lỗi từ tác vụ trước.

Điều này có nghĩa:

- Wrapper bảo vệ ranh giới của tác vụ được wrap.
- Wrapper không tự phát hiện và xóa mọi Context bị rò đã tồn tại trước đó.
- Mã thủ công bên trong task vẫn phải đóng các Scope do chính nó mở.
- Cần kiểm thử Context trước và sau tác vụ trên cùng worker để phát hiện trạng thái nền bị bẩn.

Không dùng Context.root() như một cách dọn dẹp chung cho worker. Cách đó có thể xóa Context hợp lệ do framework thiết lập và làm đứt trace. Hãy tìm Scope không được đóng hoặc wrapper sai thời điểm để sửa tại nguồn.

## Tích hợp với Spring ThreadPoolTaskExecutor và @Async

Spring cung cấp TaskDecorator để bọc Runnable trước khi executor thực thi. Có thể dùng decorator để capture Context ở thời điểm task được đưa vào executor:

~~~java
@Configuration
public class AsyncConfiguration {

    @Bean
    public ThreadPoolTaskExecutor applicationExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(8);
        executor.setMaxPoolSize(32);
        executor.setQueueCapacity(500);
        executor.setThreadNamePrefix("app-async-");
        executor.setTaskDecorator(task -> Context.current().wrap(task));
        executor.initialize();
        return executor;
    }
}
~~~

TaskDecorator được gọi khi Spring chuẩn bị task cho executor. Việc gọi Context.current() trong decorate() capture Context của thread submit, sau đó wrapper kích hoạt và khôi phục Context khi task chạy trên worker.

Một phương thức @Async có thể sử dụng executor đã cấu hình:

~~~java
@Async("applicationExecutor")
public CompletableFuture<Void> rebuildSearchIndex(String tenantId) {
    searchIndexService.rebuild(tenantId);
    return CompletableFuture.completedFuture(null);
}
~~~

Tên executor trong @Async phải khớp bean được cấu hình hoặc executor mà AsyncConfigurer chọn. Nếu dự án có nhiều executor, cần cấu hình TaskDecorator cho từng executor có yêu cầu truyền Context. Không giả định mọi executor do thư viện hoặc framework tạo ra đều tự dùng decorator này.

Java Agent hoặc Spring Boot instrumentation có thể đã tích hợp context propagation cho một số executor/framework. Trước khi thêm TaskDecorator, xác định cơ chế hiện tại để tránh bọc lặp không cần thiết. Bọc lặp thường làm tăng độ phức tạp và khiến khó xác định Context được capture ở lớp nào; cần kiểm tra hành vi thực tế thay vì thêm nhiều wrapper theo phỏng đoán.

## CompletableFuture và các callback

CompletableFuture có thể chạy callback trên thread hoàn tất future hoặc trên executor được chỉ định. Vì callback không nhất thiết chạy trên thread submit, Context cần được truyền cho từng đoạn xử lý bất đồng bộ.

Với tác vụ đầu tiên:

~~~java
Context captured = Context.current();

CompletableFuture<Void> result = CompletableFuture.runAsync(
    captured.wrap(() -> invoiceService.generate()),
    executor
);
~~~

Với callback tiếp theo, có thể kích hoạt lại Context đã capture:

~~~java
Context captured = Context.current();

CompletableFuture<Order> orderFuture =
    CompletableFuture.supplyAsync(() -> {
        try (Scope scope = captured.makeCurrent()) {
            return orderService.load(orderId);
        }
    }, executor);

CompletableFuture<Invoice> invoiceFuture = orderFuture.thenApplyAsync(order -> {
    try (Scope scope = captured.makeCurrent()) {
        return invoiceService.create(order);
    }
}, executor);
~~~

Đoạn mã thứ hai minh họa việc kích hoạt Context trong callback. Trong ứng dụng thực tế, cũng cần truyền Context vào tác vụ supplyAsync ban đầu nếu thao tác load order phải tiếp tục trace của request. Nên capture một lần tại điểm bắt đầu workflow rồi dùng Context đó cho từng callback có quan hệ với workflow.

Các callback không có hậu tố Async có thể chạy ngay trên thread gọi callback hoặc thread hoàn tất stage. Nếu callback tạo span hoặc ghi log cần Context, hãy wrap callback hoặc mở Scope từ Context đã capture ngay bên trong callback. Không dựa vào việc callback tình cờ chạy trên thread có Context đúng trong một lần thử nghiệm.

Khi future hoàn tất bằng exception, Scope trong wrapper hoặc try-with-resources vẫn phải đóng. Nếu callback chuyển exception thành kết quả dự phòng, span của callback nên phản ánh ý nghĩa thao tác thực tế; không tự động đánh dấu toàn bộ workflow thất bại nếu lỗi đã được phục hồi theo nghiệp vụ.

## ScheduledExecutorService và tác vụ định kỳ

Tác vụ định kỳ thường không thuộc về một request duy nhất. Nếu dùng wrapper capture Context của request khi đăng ký schedule rồi giữ wrapper đó cho mọi lần chạy, mỗi lần chạy có thể kế thừa cùng Context cũ trong suốt vòng đời lịch.

Ví dụ, một tác vụ refresh cache chạy mỗi phút nên thường có Context công việc riêng cho từng lần chạy, hoặc một root span mới cho mỗi lượt:

~~~java
ScheduledExecutorService scheduler =
    Executors.newSingleThreadScheduledExecutor();

scheduler.scheduleAtFixedRate(() -> {
    Span span = tracer.spanBuilder("refresh-cache")
        .setNoParent()
        .startSpan();
    try (Scope scope = span.makeCurrent()) {
        cacheService.refresh();
    } catch (RuntimeException error) {
        span.recordException(error);
        span.setStatus(StatusCode.ERROR, "Cache refresh failed");
        throw error;
    } finally {
        span.end();
    }
}, 0, 1, TimeUnit.MINUTES);
~~~

Đây là ví dụ cho công việc định kỳ độc lập với request. Trong production, cần xử lý exception để một lần chạy thất bại không vô tình làm dừng lịch theo chính sách ScheduledExecutorService, và quản lý shutdown của scheduler. Nếu tác vụ định kỳ có một Context quản trị hoặc tenant cụ thể, hãy tạo Context phù hợp cho từng lần chạy thay vì tái sử dụng Context của request khởi tạo lịch.

Nếu dùng Context.taskWrapping() với ScheduledExecutorService, kiểm tra overload và hành vi của phiên bản API. Với tác vụ periodic, Context thường được capture khi lịch được đăng ký và tái sử dụng cho các lần thực thi; đây có thể không phải điều mong muốn nếu Context ban đầu thuộc request. Hãy chọn rõ Context cho mỗi lần chạy.

## Rejection, cancellation và exception

Context wrapper chỉ kích hoạt Context khi task thực sự bắt đầu chạy. Một số tình huống cần được hiểu riêng:

| Tình huống | Hành vi liên quan đến Context | Việc ứng dụng cần làm |
|---|---|---|
| Task chạy và hoàn tất bình thường | Wrapper kích hoạt Context, sau đó khôi phục khi task kết thúc | Đảm bảo Scope nội bộ và span được đóng |
| Task ném exception | Wrapper vẫn phải khôi phục Context sau khi exception thoát khỏi task | Xử lý exception theo hợp đồng executor/future; ghi lỗi span nếu phù hợp |
| Task bị executor từ chối trước khi chạy | Context của task chưa được kích hoạt trên worker | Xử lý RejectedExecutionException và không giữ Scope mở chỉ để chờ task |
| Task bị hủy trước khi bắt đầu | Wrapper có thể chưa được thực thi | Hoàn tất trạng thái workflow/span theo chính sách cancellation |
| Task bị interrupt khi đang chạy | finally và try-with-resources vẫn chạy trong luồng xử lý thông thường | Bảo đảm cleanup không nuốt interrupt và kết thúc span đúng cách |

Không mở Scope ở thread submit rồi giữ nó cho đến khi Future hoàn tất. Nếu submit bị từ chối hoặc future bị hủy trước khi chạy, Scope đó có thể không bao giờ được đóng đúng vị trí. Hãy capture Context như dữ liệu bất biến; wrapper sẽ chỉ mở Scope khi task bắt đầu thực thi.

Nếu task đang chạy bị interrupt, không được bỏ qua trạng thái interrupt một cách tùy tiện. Cleanup Context và kết thúc span, sau đó giữ nguyên hoặc khôi phục interrupt flag theo chính sách của ứng dụng. Context propagation không thay thế cơ chế cancellation của Java.

## Kiểm thử khôi phục Context với một worker thread

Kiểm thử với single-thread executor giúp bảo đảm các tác vụ lần lượt chạy trên cùng một worker. Có thể tạo một ContextKey tùy chỉnh để quan sát giá trị trước, trong và sau mỗi tác vụ:

~~~java
private static final ContextKey<String> JOB_ID =
    ContextKey.named("app.job_id");

ExecutorService executor = Executors.newSingleThreadExecutor();

try {
    String initial = executor.submit(
        () -> Context.current().get(JOB_ID)
    ).get();

    Context jobA = Context.current().with(JOB_ID, "job-A");
    String seenByA = executor.submit(
        jobA.wrap(() -> Context.current().get(JOB_ID))
    ).get();

    String afterA = executor.submit(
        () -> Context.current().get(JOB_ID)
    ).get();

    Context jobB = Context.current().with(JOB_ID, "job-B");
    String seenByB = executor.submit(
        jobB.wrap(() -> Context.current().get(JOB_ID))
    ).get();

    String afterB = executor.submit(
        () -> Context.current().get(JOB_ID)
    ).get();

    // Kỳ vọng:
    // initial == null
    // seenByA == "job-A"
    // afterA == initial
    // seenByB == "job-B"
    // afterB == initial
} finally {
    executor.shutdown();
}
~~~

Test này kiểm tra cả propagation lẫn restoration. Nếu chỉ kiểm tra seenByA, test có thể PASS dù Context vẫn bị rò sau task. Các phép đọc afterA và afterB xác minh worker trở về trạng thái ban đầu trước khi nhận task tiếp theo.

Nên bổ sung test khi task ném exception:

~~~java
ExecutorService failureExecutor = Executors.newSingleThreadExecutor();
try {
    String baseline = failureExecutor.submit(
        () -> Context.current().get(JOB_ID)
    ).get();

    Context job = Context.current().with(JOB_ID, "job-failure");
    Future<?> failed = failureExecutor.submit(job.wrap(() -> {
        throw new IllegalStateException("expected failure");
    }));

    try {
        failed.get();
    } catch (ExecutionException expected) {
        // Xác nhận nguyên nhân là IllegalStateException.
    }

    String afterFailure = failureExecutor.submit(
        () -> Context.current().get(JOB_ID)
    ).get();

    // afterFailure phải bằng baseline.
} finally {
    failureExecutor.shutdown();
}
~~~

Test cần dùng cùng executor để bảo đảm lần đọc sau chạy trên worker đã thực hiện task thất bại. Trong bộ test đầy đủ, hãy xác minh exception không ngăn wrapper khôi phục Context và executor vẫn xử lý được task tiếp theo.

## Chẩn đoán Context bị rò trong production

Khi nghi ngờ Context của request trước xuất hiện trong tác vụ sau, hãy kiểm tra:

1. **Worker thread:** ghi thread name cùng trace ID/span ID tại đầu và cuối tác vụ; không dump toàn bộ Context hoặc baggage.
2. **Điểm capture:** xác minh Context.current() được đọc trên thread submit khi request Context còn đúng.
3. **Điểm activate:** xác minh wrapper hoặc Scope được tạo trên worker cho đúng Context của task.
4. **Điểm restore:** kiểm tra mọi đường thoát đều đi qua finally hoặc wrapper cleanup.
5. **Scope thủ công:** tìm makeCurrent() bên trong task nhưng thiếu close(), đóng sai thứ tự hoặc đóng trên thread khác.
6. **Executor wrapper:** xác định wrapper capture một lần khi khởi tạo hay capture riêng cho từng lần submit.
7. **Framework integration:** kiểm tra Java Agent, Spring TaskDecorator, @Async, Reactor hoặc instrumentation khác đã truyền Context chưa.
8. **Task tiếp theo:** trên cùng worker, đọc Context.current() trước khi kích hoạt Context mới để phát hiện baseline bị bẩn.

Strict context checking của OpenTelemetry Java có thể giúp phát hiện một số lỗi Scope như không đóng, đóng sai thứ tự hoặc đóng trên thread khác. Có thể bật trong test hoặc môi trường phát triển nếu phiên bản đang dùng hỗ trợ. Đây là công cụ phát hiện lỗi vòng đời Scope; nó không thay thế kiểm thử propagation và restoration giữa nhiều tác vụ trên cùng worker.

## Các lỗi thiết kế thường gặp

| Cách làm | Hậu quả | Cách sửa |
|---|---|---|
| Đọc Context.current() bên trong Runnable mà không capture ở thread submit | Lấy Context của worker, không phải request đã gửi task | Capture trước submit rồi wrap task |
| Tạo Context.current().wrap(executor) một lần khi khởi động | Mọi task có thể dùng Context lúc khởi động | Dùng Context.taskWrapping(executor) hoặc wrap từng task |
| Quên đóng Scope trong task | Context rò sang tác vụ tiếp theo trên worker | try-with-resources hoặc finally |
| Truyền Scope sang thread khác để đóng | Không khôi phục đúng ContextStorage của thread mở | Truyền Context và mở Scope trên thread nhận |
| Giữ Scope của request mở trong lúc chờ Future | Thread submit bị giữ Context quá lâu hoặc rò sang việc khác | Đóng Scope sau submit; callback tự kích hoạt Context đã capture |
| Dùng Context của request cho tác vụ định kỳ | Tác vụ nền kế thừa trace cũ qua nhiều lần chạy | Tạo Context/span riêng cho mỗi lượt |
| Chỉ kiểm tra task thấy đúng Context | Không phát hiện Context bị rò sau task | Kiểm tra baseline trên cùng worker sau khi task hoàn tất |
| Bọc executor nhiều lớp không có chủ đích | Khó xác định thời điểm capture và lớp nào restore | Chọn một cơ chế propagation rõ ràng |

## Checklist triển khai thread pool có Context propagation

- Capture Context trên thread submit, trước khi rời khỏi phạm vi request hoặc workflow.
- Chọn Context.wrap(task) hoặc Context.taskWrapping(executor) theo phạm vi dùng.
- Không tạo wrapper executor cố định từ Context của request rồi chia sẻ cho mọi request.
- Mỗi worker task kích hoạt đúng Context và khôi phục Context trước đó khi kết thúc.
- Dùng try-with-resources cho mọi Scope do mã ứng dụng tự mở.
- Không truyền Scope qua executor, Future, scheduler hoặc callback.
- Span do task tạo có vòng đời riêng và được end trong finally.
- Với @Async, cấu hình TaskDecorator cho đúng executor và kiểm tra integration đã có.
- Với CompletableFuture, truyền Context cho từng callback có yêu cầu tương quan.
- Với periodic task, chọn Context riêng cho từng lần chạy; không giữ Context request lúc đăng ký lịch.
- Xử lý rejection, exception, cancellation và interrupt mà vẫn bảo đảm cleanup.
- Test trên single-thread executor, bao gồm kiểm tra Context baseline sau success và failure.
- Theo dõi trace ID, span ID và thread name mà không ghi lộ dữ liệu nhạy cảm.

Thread pool chỉ tái sử dụng thread, không tự hiểu ranh giới request hay ranh giới trace. Ứng dụng phải capture Context khi submit, kích hoạt Context đó trong lúc worker chạy và khôi phục trạng thái trước đó sau khi task kết thúc. Context.wrap() và Context.taskWrapping() giúp tự động hóa phần kích hoạt/khôi phục; Scope thủ công vẫn cần được đóng đúng phạm vi. Khi kiểm thử trên cùng một worker thread cả giá trị trong task lẫn Context sau task, nhóm phát triển có thể xác nhận hai yêu cầu cốt lõi: tác vụ nhận đúng ngữ cảnh của mình và không để ngữ cảnh đó rò sang tác vụ kế tiếp.
