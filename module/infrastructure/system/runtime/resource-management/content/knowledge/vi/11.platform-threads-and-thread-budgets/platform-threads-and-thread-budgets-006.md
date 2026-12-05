# Quản lý UncaughtExceptionHandler trong tác vụ nền

Tác vụ nền thường chạy trên thread riêng hoặc trong thread pool để không chặn luồng xử lý request chính. Khi một tác vụ gặp exception mà không có thành phần nào xử lý, thread có thể kết thúc đột ngột. Nếu không quan sát được lỗi này, hệ thống có thể mất một công việc quan trọng, thiếu dữ liệu chẩn đoán hoặc tiếp tục hoạt động với trạng thái không đầy đủ.

Java cung cấp UncaughtExceptionHandler để nhận thông báo khi một thread kết thúc do exception không được bắt. Tuy nhiên, handler này không phải nơi nhận mọi lỗi của mọi tác vụ bất đồng bộ. Executor, Future và CompletableFuture có cơ chế giữ hoặc truyền lỗi riêng. Muốn quan sát đầy đủ lỗi tác vụ nền, cần hiểu đường đi của exception, cấu hình handler đúng thread và bổ sung cơ chế theo dõi ở cấp task.

Trong module **RUNTIME_RESOURCE_MANAGEMENT**, quản lý handler còn liên quan đến ngân sách thread, vòng đời worker, hàng đợi, logging và shutdown. Mục tiêu là phát hiện lỗi đúng nơi, giữ thông tin cần thiết để điều tra và bảo đảm lỗi không làm rò rỉ tài nguyên hoặc khiến pool ngừng phục vụ ngoài dự kiến.

## 1. Uncaught exception là gì?

Uncaught exception là exception thoát khỏi phương thức chạy của thread mà không được xử lý bằng catch phù hợp. Khi điều đó xảy ra, thread kết thúc và JVM gọi UncaughtExceptionHandler được cấu hình cho thread hoặc cơ chế handler mặc định của runtime.

Ví dụ với thread tự tạo:

~~~java
Thread worker = new Thread(() -> {
    performBackgroundWork(); // Có thể ném RuntimeException.
}, "report-worker");

worker.start();
~~~

Nếu performBackgroundWork ném RuntimeException và không có catch xử lý, thread report-worker đi vào quá trình kết thúc. Nếu đã gắn handler, handler nhận được đối tượng Thread và Throwable gây lỗi.

Một handler triển khai interface Thread.UncaughtExceptionHandler có phương thức:

~~~java
void uncaughtException(Thread thread, Throwable error)
~~~

Hai tham số có ý nghĩa:

- **thread:** thread đang kết thúc do lỗi, hữu ích để lấy tên thread và thông tin chẩn đoán.
- **error:** Throwable không được bắt, thường là RuntimeException hoặc Error.

Handler chỉ được gọi cho lỗi thoát khỏi đường chạy của thread. Nó không được gọi cho mọi exception được ném trong quá trình xử lý. Nếu code bắt exception, lưu exception vào Future hoặc chuyển nó thành trạng thái exceptional completion, thread có thể kết thúc bình thường và handler không được gọi.

## 2. Handler không thay thế xử lý lỗi ở cấp tác vụ

Cần tách ba trách nhiệm:

1. **Xử lý lỗi nghiệp vụ:** quyết định retry, đánh dấu tác vụ thất bại, hoàn tác hoặc trả trạng thái cho caller.
2. **Quan sát lỗi:** ghi log, metric, trace và thông tin phục vụ điều tra.
3. **Xử lý thread kết thúc bất thường:** nhận biết một thread chết vì exception không được bắt.

UncaughtExceptionHandler chủ yếu đảm nhiệm trách nhiệm thứ ba và có thể hỗ trợ quan sát. Nó không biết đầy đủ tác vụ nào đang chạy, request nào đã gửi task hoặc tài nguyên nào cần cleanup.

Nếu cần bảo đảm nghiệp vụ, hãy xử lý exception tại task hoặc dùng Future/completion stage để truyền kết quả lỗi về thành phần quản lý. Không dùng handler như một cơ chế retry chung vì khi handler chạy, thread đang kết thúc; task có thể đã thực hiện một phần side effect và việc chạy lại có thể gây trùng lặp.

Ví dụ, một tác vụ gửi thanh toán hoặc cập nhật dữ liệu cần có trạng thái nghiệp vụ và idempotency key. Ghi log từ handler không chứng minh thao tác đã rollback hoặc có thể retry an toàn.

## 3. Cấu hình handler cho một thread cụ thể

Cách trực tiếp nhất là gọi setUncaughtExceptionHandler trước khi start thread:

~~~java
Thread.UncaughtExceptionHandler handler = (thread, error) -> {
    logger.error(
            "Uncaught exception in thread {}",
            thread.getName(),
            error
    );
};

Thread worker = new Thread(
        () -> performBackgroundWork(),
        "report-worker"
);
worker.setUncaughtExceptionHandler(handler);
worker.start();
~~~

Handler được gắn trực tiếp với thread đó. Các thread khác không bị thay đổi cấu hình.

Nên cấu hình handler trước khi gọi start để không có race giữa lúc thread bắt đầu chạy và lúc cấu hình được gắn. Tên thread nên có ý nghĩa, chẳng hạn report-export-1 hoặc thumbnail-worker-2, để log dễ truy vết.

Nếu tạo thread thủ công, cần xác định ai quản lý vòng đời của nó: ai start, ai yêu cầu dừng, ai chờ kết thúc và ai xử lý lỗi nghiệp vụ. Handler không thay thế những trách nhiệm này.

## 4. Dùng default UncaughtExceptionHandler

Java cho phép cấu hình handler mặc định ở cấp JVM:

~~~java
Thread.setDefaultUncaughtExceptionHandler((thread, error) -> {
    logger.error(
            "Uncaught exception in thread {}",
            thread.getName(),
            error
    );
});
~~~

Handler mặc định là cơ chế dự phòng cho các thread không có handler riêng, theo cơ chế xử lý của ThreadGroup/runtime. Nó có phạm vi ảnh hưởng rộng đến các thread trong tiến trình.

Cần thận trọng khi đặt handler mặc định:

- Thư viện hoặc framework khác có thể tạo thread mà ứng dụng không trực tiếp quản lý.
- Một handler toàn cục có thể thay đổi cách lỗi được báo cáo ở nhiều thành phần.
- Log có thể bị trùng nếu executor hoặc framework đã có cơ chế báo lỗi riêng.
- Handler toàn cục không tự cung cấp thông tin về task, tenant hoặc request.

Trong ứng dụng server, nên ưu tiên handler theo thread factory hoặc thành phần quản lý thread. Chỉ đặt default handler ở tầng bootstrap khi chính sách logging toàn tiến trình đã được thống nhất.

## 5. Tạo ThreadFactory có handler cho thread pool

ThreadPoolExecutor tạo worker thông qua ThreadFactory. Vì vậy, cách thuận tiện để gắn handler cho platform thread trong pool là bọc một ThreadFactory.

~~~java
static ThreadFactory namedThreadFactory(
        String prefix,
        Thread.UncaughtExceptionHandler handler) {

    AtomicInteger sequence = new AtomicInteger();
    ThreadFactory delegate = Executors.defaultThreadFactory();

    return task -> {
        Thread thread = delegate.newThread(task);
        thread.setName(prefix + "-" + sequence.incrementAndGet());
        thread.setUncaughtExceptionHandler(handler);
        return thread;
    };
}
~~~

Sau đó truyền factory vào executor:

~~~java
Thread.UncaughtExceptionHandler handler = (thread, error) -> {
    logger.error(
            "Worker thread {} terminated unexpectedly",
            thread.getName(),
            error
    );
};

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        4,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(200),
        namedThreadFactory("image-worker", handler),
        new ThreadPoolExecutor.AbortPolicy()
);
~~~

Ví dụ này giới hạn pool ở 4 worker và queue ở 200 task. Con số chỉ mang tính minh họa; cần chọn theo CPU quota, chi phí tác vụ, memory budget và thời gian chờ cho phép.

Handler gắn vào worker thread được tạo bởi factory. Khi worker kết thúc do exception thoát khỏi vòng chạy, handler có thể được gọi. ThreadPoolExecutor có thể tạo worker thay thế nếu cấu hình và trạng thái pool cho phép.

Không nên tạo một executor mới cho mỗi request. Pool cần có vòng đời gắn với service hoặc component để giới hạn tổng thread và có thể shutdown có kiểm soát.

## 6. Khác biệt quan trọng giữa execute() và submit()

Đây là điểm dễ gây hiểu nhầm nhất khi quản lý lỗi trong ThreadPoolExecutor.

### 6.1. execute(Runnable)

Khi gọi execute, executor chạy Runnable trực tiếp trong worker. Nếu Runnable ném RuntimeException hoặc Error không được bắt, lỗi có thể thoát khỏi vòng chạy worker.

~~~java
executor.execute(() -> {
    doBackgroundWork();
    throw new IllegalStateException("simulated failure");
});
~~~

Với ThreadPoolExecutor, task ném exception theo đường này có thể làm worker kết thúc bất thường. Phương thức afterExecute của executor nhận Throwable tương ứng; uncaught handler của worker cũng có thể được gọi khi exception thoát khỏi thread.

Hành vi còn phụ thuộc rejection policy. Với CallerRunsPolicy, nếu task bị từ chối trong khi executor vẫn hoạt động, policy có thể chạy task ngay trên thread gọi execute. Khi đó exception thoát ra từ lời gọi execute ở caller; handler của worker pool không nhận lỗi này. Caller phải có đường xử lý phù hợp.

Vì vậy, nếu đồng thời log trong afterExecute và UncaughtExceptionHandler, cùng một lỗi có thể xuất hiện hai lần. Hãy chọn một nơi là nguồn báo cáo task failure chính hoặc dùng correlation ID và cơ chế deduplicate.

### 6.2. submit(Runnable/Callable)

submit thường bọc task trong FutureTask. FutureTask bắt exception trong lúc chạy và lưu nó vào Future. Worker không nhất thiết kết thúc do exception đó.

~~~java
Future<?> future = executor.submit(() -> {
    doBackgroundWork();
    throw new IllegalStateException("simulated failure");
});
~~~

Trong trường hợp này:

- Exception được lưu trong Future.
- Thread pool worker thường tiếp tục sống để nhận task khác.
- UncaughtExceptionHandler của worker không nhận exception được FutureTask giữ lại.
- Caller cần quan sát Future hoặc executor cần có cơ chế kiểm tra kết quả task.

Nếu caller bỏ Future mà không kiểm tra, lỗi có thể không được báo cáo ở nơi mong đợi.

### 6.3. Bảng so sánh

| Cách gửi task | Cách exception được xử lý | UncaughtExceptionHandler có nhận không? |
|---|---|---|
| Thread.start với Runnable ném lỗi không được bắt | Thoát khỏi run của thread | Có |
| ThreadPoolExecutor.execute | Lỗi có thể thoát khỏi worker; afterExecute cũng nhận Throwable | Có thể, khi worker kết thúc do lỗi |
| ThreadPoolExecutor.submit | FutureTask giữ exception trong Future | Thông thường không |
| ScheduledThreadPoolExecutor.schedule | Scheduled Future giữ exception | Thông thường không |
| CompletableFuture async stage | Completion stage giữ exceptional completion | Thông thường không |

Khi chọn API bất đồng bộ, hãy quyết định rõ nơi nhận kết quả lỗi. Đừng dựa vào handler của thread nếu API đã bắt và lưu exception.

## 7. Quan sát exception của task được submit

Cách đơn giản là giữ Future và gọi get khi cần nhận kết quả:

~~~java
Future<Result> future = executor.submit(() -> calculate());

try {
    Result result = future.get();
    consume(result);
} catch (ExecutionException e) {
    Throwable cause = e.getCause();
    reportTaskFailure(cause);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    handleCallerInterrupted();
}
~~~

get() có thể chờ cho đến khi task hoàn tất. Nếu caller không thể chờ đồng bộ, cần một component quản lý Future, callback hoặc completion stage để nhận lỗi khi task hoàn thành.

Không nên gọi get() trên request thread chỉ để log exception nếu điều đó làm request bị chặn ngoài deadline. Hãy thiết kế đường báo lỗi phù hợp với mô hình bất đồng bộ.

Với nhiều task, có thể lưu Future trong một registry hoặc gắn callback hoàn tất. Registry phải được dọn khi task hoàn tất để chính cơ chế theo dõi không trở thành nguồn memory retention.

## 8. Dùng afterExecute để quan sát task trong ThreadPoolExecutor

ThreadPoolExecutor cung cấp hook protected afterExecute(Runnable, Throwable). Hook này được gọi sau khi task hoàn tất. Tham số Throwable có thể là null ngay cả khi task submit bị lỗi, vì FutureTask đã giữ exception bên trong.

Có thể tạo subclass để kiểm tra Future đã hoàn tất:

~~~java
class ReportingThreadPoolExecutor extends ThreadPoolExecutor {

    ReportingThreadPoolExecutor(
            int workers,
            int queueCapacity,
            ThreadFactory threadFactory) {

        super(
                workers,
                workers,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(queueCapacity),
                threadFactory,
                new AbortPolicy()
        );
    }

    @Override
    protected void afterExecute(Runnable task, Throwable failure) {
        super.afterExecute(task, failure);

        Throwable cause = failure;

        if (cause == null && task instanceof Future<?>) {
            Future<?> future = (Future<?>) task;

            if (future.isDone()) {
                try {
                    future.get();
                } catch (CancellationException cancelled) {
                    return;
                } catch (ExecutionException e) {
                    cause = e.getCause();
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    return;
                }
            }
        }

        if (cause != null) {
            reportTaskFailure(task, cause);
        }
    }
}
~~~

Điểm cần chú ý:

- Nếu Throwable được truyền vào afterExecute, đó là lỗi thoát khỏi task theo đường execute.
- Nếu task là Future và đã hoàn tất, gọi get() không chặn vì isDone đã đúng.
- ExecutionException chứa nguyên nhân task thất bại.
- CancellationException thể hiện task đã bị hủy, thường cần metric riêng thay vì log như lỗi ứng dụng.
- Nếu thread bị interrupt trong lúc kiểm tra Future, cần khôi phục interrupt flag.

Ví dụ lược bỏ phần khai báo import và reportTaskFailure do ứng dụng tự triển khai. Nếu dùng ScheduledThreadPoolExecutor, cần xem xét riêng các Future định kỳ; khi một lần chạy ném exception, future có thể hoàn tất bất thường và các lần chạy tiếp theo của tác vụ định kỳ bị ngừng.

Không nên log cùng lỗi ở cả afterExecute và handler mà không có quy ước. Có thể dùng afterExecute cho lỗi task và handler cho lỗi thread không gắn với task, hoặc chấp nhận log kép có correlation để phục vụ hai góc nhìn khác nhau.

Phần reportTaskFailure cũng phải ngắn và không được ném exception ra khỏi afterExecute. Nếu hook báo lỗi rồi tự ném lỗi, chính worker có thể kết thúc bất thường và tạo thêm một sự kiện uncaught khác. Hãy bảo vệ đường báo cáo lỗi để không che mất exception gốc.

## 9. ScheduledThreadPoolExecutor và tác vụ định kỳ

ScheduledThreadPoolExecutor cũng dùng Future để quản lý task. Nếu task một lần ném exception, Future lưu lỗi. Với tác vụ định kỳ, exception không được xử lý có thể khiến các lần thực thi tiếp theo bị ngừng theo hợp đồng ScheduledFuture.

Ví dụ:

~~~java
ScheduledFuture<?> future = scheduler.scheduleAtFixedRate(
        this::refreshCache,
        0,
        30,
        TimeUnit.SECONDS
);
~~~

Nếu refreshCache ném exception, task định kỳ có thể không tiếp tục chạy. UncaughtExceptionHandler của worker thường không nhận exception đó vì FutureTask đã lưu nó.

Nếu muốn tác vụ định kỳ tiếp tục sau lỗi có thể phục hồi, cần catch ở trong task và xác định chính sách:

~~~java
Runnable guardedRefresh = () -> {
    try {
        refreshCache();
    } catch (RecoverableRefreshException e) {
        logger.warn("Cache refresh failed; next run remains scheduled", e);
        metrics.increment("cache_refresh_failure");
    }
};

scheduler.scheduleAtFixedRate(
        guardedRefresh,
        0,
        30,
        TimeUnit.SECONDS
);
~~~

Chỉ bắt loại exception mà ứng dụng biết cách xử lý. Không bắt mọi Throwable rồi bỏ qua, vì có thể che giấu lỗi nghiêm trọng như Error hoặc trạng thái JVM không còn an toàn.

Nếu tác vụ định kỳ thất bại, cần cảnh báo theo số lần liên tiếp, thời gian kể từ lần thành công cuối và ảnh hưởng đến dữ liệu. Không để log lặp vô hạn mà không có metric hoặc chính sách giảm tần suất.

## 10. CompletableFuture giữ exception trong completion stage

CompletableFuture biểu diễn kết quả thành công hoặc thất bại. Exception trong supplier hoặc callback thường được lưu thành exceptional completion.

~~~java
CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(
                () -> calculate(),
                executor
        );

result.whenComplete((value, error) -> {
    if (error != null) {
        reportAsyncFailure(error);
    } else {
        consume(value);
    }
});
~~~

Handler của thread chạy executor không phải nơi nhận lỗi thông thường của stage này. Hãy dùng các API như:

- **whenComplete:** quan sát kết quả hoặc lỗi mà không đổi kết quả chính theo cách thông thường.
- **handle:** chuyển cả kết quả và lỗi thành một kết quả mới.
- **exceptionally:** chuyển lỗi thành giá trị thay thế hoặc lỗi khác.

Khi nhiều stage được nối chuỗi, exception có thể lan truyền sang stage sau nếu không được xử lý. Cần đặt điểm xử lý ở ranh giới phù hợp, tránh gắn nhiều callback log cùng một lỗi ở mọi stage rồi tạo log trùng.

Tham số error của whenComplete có thể là CompletionException hoặc CompletionException wrapper khác tùy nơi lỗi phát sinh. Khi ghi log hoặc phân loại, hãy xem cause chain để giữ nguyên nguyên nhân gốc và tránh phân loại mọi lỗi thành cùng một loại.

Nếu cần giữ trạng thái correlation hoặc context của request, hãy truyền context một cách tường minh hoặc dùng cơ chế context propagation của framework. Không giả định callback luôn chạy trên thread đã tạo Future.

## 11. Thiết kế handler an toàn và không chặn

UncaughtExceptionHandler thường chạy trên đường thread đang kết thúc. Handler nên thực hiện công việc ngắn và có độ tin cậy cao.

Nên làm:

- Ghi log có stack trace, tên thread và mã lỗi.
- Tăng metric cho uncaught exception theo nhóm thread hoặc component.
- Gửi tín hiệu tới cơ chế giám sát nếu việc gửi không chặn lâu.
- Ghi lại correlation ID nếu đã được truyền qua context an toàn.
- Giữ handler đơn giản và không phụ thuộc vào component có thể đã shutdown.

Tránh:

- Gọi network hoặc database đồng bộ từ handler.
- Chờ lock có thể đang bị giữ bởi thread lỗi.
- Thực hiện retry nghiệp vụ trực tiếp.
- Khởi tạo nhiều thread mới từ handler mà không có giới hạn.
- Ném thêm exception từ chính handler.
- Ghi toàn bộ payload nhạy cảm vào log.

Ví dụ handler tối giản:

~~~java
Thread.UncaughtExceptionHandler handler = (thread, error) -> {
    try {
        logger.error(
                "Uncaught exception; thread={}",
                thread.getName(),
                error
        );
        metrics.increment("thread_uncaught_exception");
    } catch (RuntimeException reportingFailure) {
        emergencyLogger.error(
                "Failed to report uncaught exception from "
                        + thread.getName(),
                reportingFailure
        );
    }
};
~~~

Trong ví dụ, emergencyLogger cần là một logger hoặc đường ghi dự phòng không phụ thuộc chính component vừa lỗi. Không nên để lỗi trong logging làm mất hoàn toàn thông tin gốc.

Handler không nên cố tiếp tục sử dụng thread đã gặp lỗi. Thread sắp kết thúc; executor hoặc tầng quản lý mới quyết định có tạo worker thay thế hay không.

## 12. Không nhầm lỗi task với lỗi thread

Một task có thể thất bại nhưng worker thread vẫn khỏe và tiếp tục xử lý task khác. Ngược lại, thread có thể chết vì lỗi ngoài phần thân task, chẳng hạn lỗi trong mã wrapper hoặc callback quản lý worker.

Do đó, metric cần phân biệt:

- Task thành công/thất bại.
- Task bị từ chối.
- Task bị hủy.
- Worker kết thúc bất thường.
- Worker được tạo mới sau khi một worker kết thúc.
- Executor đang shutdown hoặc không còn nhận task.

UncaughtExceptionHandler cung cấp tín hiệu thread-level. afterExecute, Future và callback cung cấp tín hiệu task-level. Nếu chỉ theo dõi một loại, dashboard có thể bỏ sót lỗi.

Cũng cần lưu ý rằng ThreadPoolExecutor có thể thay thế worker đã chết khi còn nhu cầu và executor vẫn hoạt động. Việc handler được gọi không có nghĩa toàn bộ executor đã dừng. Hãy quan sát pool size, active count, completed task count và queue depth để đánh giá trạng thái.

## 13. Context, correlation ID và ThreadLocal

Thread pool tái sử dụng worker giữa nhiều task. Nếu một task đặt thông tin vào ThreadLocal hoặc logging context mà không xóa sau khi chạy, task tiếp theo có thể nhìn thấy dữ liệu cũ. Điều này gây log sai correlation, giữ object trong heap hoặc rò rỉ dữ liệu giữa request.

Một wrapper đơn giản có thể đặt và xóa context:

~~~java
Runnable contextualTask(String requestId, Runnable task) {
    return () -> {
        try {
            MDC.put("requestId", requestId);
            task.run();
        } finally {
            MDC.remove("requestId");
        }
    };
}
~~~

MDC là ví dụ từ logging framework; API cụ thể phụ thuộc thư viện đang dùng. Nếu context có nhiều key, dùng cơ chế lưu/khôi phục toàn bộ context hoặc snapshot/restore thay vì chỉ xóa một key.

UncaughtExceptionHandler của worker thường chỉ biết tên thread và Throwable. Nếu cần biết task nào gây lỗi, hãy đưa task ID hoặc correlation ID vào log trong wrapper hoặc afterExecute. Không cố suy ra request chỉ từ thread name vì một worker có thể xử lý nhiều request khác nhau theo thời gian.

Với virtual thread, context thường gắn với từng tác vụ/thread ngắn hạn hơn, nhưng quy tắc truyền context và cleanup vẫn cần theo framework và API sử dụng. Không dùng ThreadLocal như một kho lưu trạng thái toàn cục.

## 14. Phân loại lỗi và chính sách xử lý

Không phải lỗi nào cũng nên retry, và không phải lỗi nào cũng cần kết thúc thread.

| Loại lỗi | Ví dụ | Cách xử lý thường phù hợp |
|---|---|---|
| Lỗi nghiệp vụ dự kiến | Dữ liệu không hợp lệ, trạng thái không cho phép | Trả kết quả thất bại có kiểu, ghi nhận theo mức phù hợp |
| Lỗi dependency tạm thời | Timeout dịch vụ ngoài, lỗi kết nối tạm | Retry có giới hạn, backoff và jitter nếu thao tác idempotent |
| Lỗi lập trình | NullPointerException, IllegalStateException ngoài dự kiến | Ghi stack trace, đánh dấu task thất bại, điều tra và sửa |
| Lỗi tài nguyên | RejectedExecutionException, hết pool hoặc file descriptor | Áp dụng backpressure, giới hạn tải và cảnh báo |
| Lỗi nghiêm trọng JVM/runtime | Một số Error như OutOfMemoryError | Không giả định có thể tiếp tục an toàn; ưu tiên ghi nhận tối thiểu và để cơ chế vận hành xử lý |

Không bắt Throwable một cách tổng quát trong task chỉ để tránh thread chết. Cách đó có thể che giấu Error và làm hệ thống tiếp tục với trạng thái không đáng tin cậy. Nếu bắt Exception để phục hồi, cần xác định exception nào có thể phục hồi, cleanup nào phải chạy và trạng thái nào được trả cho caller.

Với lỗi nghiêm trọng, handler chỉ là cơ hội ghi nhận cuối cùng. Nó không thể bảo đảm JVM còn đủ heap, thread hoặc I/O để thực hiện logging phức tạp.

## 15. Shutdown và vòng đời executor

Handler không được gọi chỉ vì thread kết thúc bình thường trong lúc executor shutdown. Tương tự, task bị hủy hoặc bị từ chối không tự động tạo uncaught exception.

Một quy trình shutdown thường gồm:

~~~java
executor.shutdown();

try {
    if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
        List<Runnable> pending = executor.shutdownNow();
        recordPendingTasks(pending);
    }
} catch (InterruptedException e) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
~~~

Cần phân biệt:

- **shutdown():** ngừng nhận task mới và cho task đã nhận hoàn tất.
- **shutdownNow():** yêu cầu dừng các task đang chạy và trả về các task chưa bắt đầu theo hợp đồng executor.
- **Cancellation:** task có thể không chạy hoặc bị yêu cầu dừng; không đồng nghĩa với uncaught exception.
- **Rejection:** task mới không được nhận; xử lý bằng rejection policy và trạng thái caller.

Nếu task giữ file, buffer hoặc connection, phải có cleanup cho cả task chưa bắt đầu khi shutdownNow trả chúng về. Không trông chờ UncaughtExceptionHandler để giải phóng tài nguyên của task chưa chạy.

Khi ứng dụng shutdown, logger và metrics backend cũng có thể đang đóng. Nên bảo đảm handler có đường ghi nhận tối thiểu còn khả dụng trong giai đoạn shutdown, đồng thời tránh block vô hạn.

## 16. Kiểm thử UncaughtExceptionHandler và đường báo lỗi

Cần kiểm thử riêng từng cách thực thi task vì cơ chế truyền exception khác nhau.

### Kiểm thử thread trực tiếp

Dùng CountDownLatch để chờ handler được gọi thay vì sleep cố định:

~~~java
CountDownLatch observed = new CountDownLatch(1);

Thread.UncaughtExceptionHandler handler = (thread, error) -> {
    observed.countDown();
};

Thread worker = new Thread(
        () -> {
            throw new IllegalStateException("test failure");
        },
        "test-worker"
);
worker.setUncaughtExceptionHandler(handler);
worker.start();

if (!observed.await(5, TimeUnit.SECONDS)) {
    throw new AssertionError("Uncaught handler was not invoked");
}
~~~

Bài kiểm thử xác nhận handler được gọi khi exception thoát khỏi thread. Trong test thực tế, nên ghi nhận cả tên thread và loại exception.

### Kiểm thử execute và submit

Tạo hai test riêng:

- Gửi Runnable ném exception qua execute và xác minh đường báo lỗi worker/task.
- Gửi Callable ném exception qua submit và xác minh Future hoàn tất exceptional; handler của worker không được dùng làm nơi nhận lỗi đó.

Với subclass ThreadPoolExecutor, kiểm thử afterExecute cho cả Throwable trực tiếp và FutureTask có ExecutionException. Kiểm tra cancellation không bị báo nhầm thành lỗi task.

### Kiểm thử scheduled task và CompletableFuture

- Scheduled task một lần ném exception phải làm Future hoàn tất bất thường.
- Scheduled task định kỳ cần xác minh hành vi sau lỗi và chính sách catch/retry.
- CompletableFuture phải truyền lỗi tới whenComplete/handle/exceptionally.
- Kiểm tra log không bị nhân đôi khi có cả afterExecute và handler.

### Kiểm thử tải và shutdown

Chạy nhiều task đồng thời với một số task cố ý thất bại. Theo dõi queue depth, active worker, rejected task, worker replacement và số lần handler được gọi. Sau đó shutdown executor và xác minh task pending, tài nguyên mượn và context thread được dọn đúng.

## 17. Checklist review

- [ ] Thread tự tạo được gắn handler trước khi start.
- [ ] ThreadFactory của pool cấu hình handler cho worker.
- [ ] Phân biệt rõ execute với submit và cách exception được lưu.
- [ ] Future được kiểm tra hoặc có callback quan sát kết quả.
- [ ] CompletableFuture dùng whenComplete/handle/exceptionally cho lỗi stage.
- [ ] Scheduled task có chính sách khi một lần chạy thất bại.
- [ ] afterExecute không chặn khi kiểm tra Future và xử lý cancellation riêng.
- [ ] Tránh log trùng giữa afterExecute và UncaughtExceptionHandler.
- [ ] Handler ngắn, an toàn và không thực hiện retry nghiệp vụ.
- [ ] Log có tên thread, stack trace và task/correlation context khi có.
- [ ] ThreadLocal/MDC được cleanup sau mỗi task.
- [ ] Rejection, cancellation, shutdown và task chưa chạy có đường xử lý riêng.
- [ ] Metric tách task failure khỏi worker termination.
- [ ] Kiểm thử handler, Future, scheduled task, CompletableFuture và shutdown.

UncaughtExceptionHandler là lớp quan sát cuối cùng cho exception thoát khỏi thread. Để quản lý tác vụ nền đầy đủ, cần kết hợp handler với cơ chế lỗi ở cấp task của executor, Future và CompletableFuture. Khi mỗi đường thực thi có nơi nhận lỗi rõ ràng, hệ thống vừa giữ được thông tin chẩn đoán, vừa kiểm soát vòng đời worker, queue và tài nguyên mà task đang sử dụng.

