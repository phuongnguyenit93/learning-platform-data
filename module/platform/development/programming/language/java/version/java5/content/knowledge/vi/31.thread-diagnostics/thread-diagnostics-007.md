# Phân biệt lỗi không được bắt với lỗi được giữ trong Future

## 1. Exception trong task có hai đường quan sát khác nhau

Khi chạy công việc bằng thread hoặc executor, exception phát sinh trong task không nhất thiết được báo về nơi đã gửi task. Cách gửi công việc quyết định cơ chế quan sát lỗi:

- Với `Thread.start()` hoặc `Executor.execute(Runnable)`, exception không được bắt có thể thoát khỏi `run()` và kết thúc thread thực thi. Với thread pool chuẩn, lỗi này có thể đi đến `UncaughtExceptionHandler` của worker.
- Với `ExecutorService.submit(Runnable)` hoặc `submit(Callable)`, task thường được bọc trong `FutureTask`. FutureTask bắt lỗi, lưu trạng thái thất bại và làm cho `Future.get()` ném `ExecutionException` khi caller đọc kết quả.

Hai đường này khác nhau ở nơi lưu lỗi và cách coordinator nhận biết. Gọi submit không làm exception tự xuất hiện trên thread gửi task; nếu bỏ qua Future, lỗi có thể bị bỏ qua về mặt quan sát dù task đã thất bại.

Các API này thuộc nền tảng concurrency Java 5 và vẫn là công cụ chuẩn trong Java hiện đại. Bài học tập trung vào cách chọn execute hay submit, cấu hình handler, đọc Future đúng cách và bảo đảm lỗi không biến mất khỏi hệ thống giám sát.

Sau bài học, bạn có thể:

- Phân biệt exception thoát khỏi Runnable với exception được FutureTask lưu lại.
- Giải thích vai trò của UncaughtExceptionHandler.
- Xử lý lỗi từ execute và submit đúng kênh.
- Phân biệt ExecutionException, CancellationException, InterruptedException và RejectedExecutionException.
- Hiểu vì sao Future.get() cần được gọi để quan sát lỗi của task submit.
- Tùy biến ThreadFactory và ThreadPoolExecutor để ghi nhận lỗi.
- Hiểu giới hạn của afterExecute và ScheduledExecutorService.
- Thiết kế logging, metrics và chính sách lỗi cho nhóm task.

## 2. Hai đường đi của exception

~~~text
Đường execute(Runnable)
-----------------------
Coordinator
    |
    | executor.execute(task)
    v
Worker thread -> task.run()
                    |
                    | RuntimeException/Error thoát ra
                    v
              afterExecute(task, cause)
                    |
                    v
              worker thread kết thúc
                    |
                    v
              UncaughtExceptionHandler


Đường submit(Runnable/Callable)
-------------------------------
Coordinator
    |
    | Future = executor.submit(task)
    v
Worker thread -> FutureTask.run()
                    |
                    | task.run()/call() ném Throwable
                    v
              FutureTask lưu exception
                    |
                    v
              worker tiếp tục vòng lặp pool
                    |
                    v
Coordinator gọi Future.get()
                    |
                    v
              ExecutionException(cause)
~~~

Sơ đồ mô tả hành vi phổ biến của `ThreadPoolExecutor`. Executor khác có thể triển khai cơ chế xử lý task riêng; hãy kiểm tra implementation đang dùng nếu dựa vào hook nội bộ.

Điểm cốt lõi:

- `execute()` không trả Future. Nếu task lỗi, coordinator cần handler hoặc kênh báo lỗi khác.
- `submit()` trả Future. Lỗi được lưu trong Future và phải được đọc bằng `get()` để caller biết.
- Exception của task không tự động được ném đồng bộ trên thread đã gọi execute hoặc submit.
- Lỗi từ chối nhận task là trường hợp khác: `RejectedExecutionException` thường được ném ngay tại lời gọi gửi task.

## 3. execute: exception không được bắt thoát khỏi task

`Executor.execute(Runnable)` nhận một Runnable và không trả về Future. Nếu Runnable ném RuntimeException hoặc Error mà không được bắt, exception thoát khỏi `run()` trên worker thread.

Với `ThreadPoolExecutor` chuẩn, exception thoát khỏi task được chuyển qua hook `afterExecute(runnable, throwable)` rồi worker có thể kết thúc bất thường. ThreadPoolExecutor quản lý worker count và có thể tạo worker thay thế khi cần để tiếp tục phục vụ queue và cấu hình pool.

Exception đó không được ném ngược về thread gọi execute như một exception đồng bộ. Muốn ghi nhận nó ở cấp thread, cấu hình `Thread.UncaughtExceptionHandler`.

~~~java
ExecutorService executor = Executors.newFixedThreadPool(2);

executor.execute(new Runnable() {
    public void run() {
        throw new IllegalStateException("processing failed");
    }
});
~~~

Đoạn code trên không có Future để caller gọi get. Trong môi trường thực tế, đừng để lỗi chỉ xuất hiện ở stderr mặc định; cấu hình handler hoặc dùng cơ chế báo lỗi có thể quan sát và kiểm thử.

Runnable không khai báo checked exception trong chữ ký run(). Nếu công việc cần ném checked exception, có thể dùng Callable qua submit hoặc tự chuyển đổi lỗi thành một kiểu unchecked theo hợp đồng rõ ràng.

## 4. submit: exception được giữ trong Future

`ExecutorService.submit(Runnable)` và `submit(Callable<T>)` trả về Future. Trong ThreadPoolExecutor, task thường được đóng gói thành FutureTask. Khi task ném Throwable, FutureTask lưu exception và đánh dấu Future hoàn tất bất thường.

~~~java
Future<String> future = executor.submit(new Callable<String>() {
    public String call() throws Exception {
        throw new Exception("database unavailable");
    }
});

try {
    String value = future.get();
    System.out.println(value);
} catch (ExecutionException e) {
    Throwable cause = e.getCause();
    System.err.println("task failed: " + cause);
}
~~~

`get()` không ném trực tiếp exception gốc của task. Nó ném `ExecutionException` và nguyên nhân gốc được lấy qua `getCause()`.

Lợi ích của cách này:

- Lỗi gắn với đúng task/Future.
- Coordinator quyết định thời điểm đọc kết quả.
- Có thể thu thập lỗi từ nhiều task và tổng hợp.
- Worker thread không cần kết thúc chỉ vì một task thất bại.
- Có thể kết hợp với cancellation và timeout.

Rủi ro là caller không gọi get và không có nơi nào khác quan sát Future. Task đã thất bại nhưng lỗi nằm im trong Future, khiến log và metrics không phản ánh tình trạng thật.

## 5. UncaughtExceptionHandler nhận lỗi ở cấp thread

`Thread.UncaughtExceptionHandler` là callback được JVM gọi khi một thread sắp kết thúc do exception không được bắt thoát khỏi thread đó.

Interface có một method:

~~~java
public void uncaughtException(Thread thread, Throwable error)
~~~

Handler nhận thread kết thúc bất thường và Throwable đã thoát khỏi luồng thực thi của thread.

Handler không phải callback chung cho mọi task thất bại. Nếu task được bọc bởi FutureTask và FutureTask bắt exception để lưu vào Future, exception không thoát khỏi worker thread nên handler không được gọi cho lỗi đó.

Có thể gắn handler trực tiếp lên Thread:

~~~java
Thread worker = new Thread(new Runnable() {
    public void run() {
        throw new IllegalStateException("unexpected failure");
    }
}, "single-worker");

worker.setUncaughtExceptionHandler(
        new Thread.UncaughtExceptionHandler() {
            public void uncaughtException(Thread thread, Throwable error) {
                System.err.println(
                        thread.getName() + " terminated: " + error);
            }
        });

worker.start();
~~~

Đối với ứng dụng dùng executor, worker được tạo bởi ThreadFactory. Vì vậy, cấu hình handler trong ThreadFactory là cách phù hợp để áp dụng chính sách cho các worker do pool tạo.

## 6. Cấu hình handler qua ThreadFactory

`ThreadFactory` chịu trách nhiệm tạo thread cho executor. Có thể đặt tên thread, cấu hình daemon policy nếu phù hợp và gắn UncaughtExceptionHandler.

~~~java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

public final class ReportingThreadFactory implements ThreadFactory {
    private final AtomicInteger sequence = new AtomicInteger(1);

    public Thread newThread(Runnable task) {
        Thread thread = new Thread(
                task, "worker-" + sequence.getAndIncrement());

        thread.setUncaughtExceptionHandler(
                new Thread.UncaughtExceptionHandler() {
                    public void uncaughtException(
                            Thread failedThread, Throwable error) {
                        reportUncaught(failedThread, error);
                    }
                });

        return thread;
    }

    private void reportUncaught(Thread thread, Throwable error) {
        System.err.println(
                "uncaught in " + thread.getName() + ": " + error);
    }
}
~~~

Dùng factory cho pool:

~~~java
ExecutorService executor =
        Executors.newFixedThreadPool(4, new ReportingThreadFactory());
~~~

Handler nên thực hiện việc ghi nhận ngắn gọn và an toàn. Tránh block lâu, gọi lại executor đang lỗi hoặc ném thêm exception từ handler. Trong production, dùng logger/telemetry có giới hạn và bảo đảm chính handler không trở thành điểm nghẽn khi nhiều worker kết thúc bất thường cùng lúc.

ThreadFactory handler chỉ quan sát lỗi thoát khỏi thread. Nó không thay thế việc gọi Future.get() cho task được gửi bằng submit.

## 7. So sánh execute và submit

| Tiêu chí | execute(Runnable) | submit(Runnable/Callable) |
| --- | --- | --- |
| Giá trị trả về | void | Future |
| Lỗi task | Có thể thoát khỏi worker thread | Được giữ trong FutureTask/Future |
| Kênh quan sát | UncaughtExceptionHandler, afterExecute hoặc kênh riêng | Future.get(), CompletionService hoặc hook kiểm tra Future |
| Checked exception | Runnable không khai báo checked exception | Callable.call() có thể khai báo Exception |
| Hủy task | Không có Future do lời gọi trả về | Future.cancel(...) |
| Timeout khi lấy kết quả | Không có API chờ kết quả | get(timeout, unit) |
| Nguy cơ | Lỗi chỉ nằm trong handler hoặc stderr | Bỏ quên get khiến lỗi bị ẩn khỏi coordinator |

Chọn execute khi caller không cần Future và hệ thống đã có chính sách quan sát lỗi rõ ràng. Chọn submit khi cần kết quả, cancellation, timeout hoặc truyền lỗi về coordinator.

Đừng chọn submit rồi bỏ Future nếu mục tiêu chỉ là chạy nền và không cần kết quả mà không có nơi ghi nhận lỗi. Có thể dùng execute với handler, hoặc giữ Future trong một component giám sát chuyên trách.

## 8. Phân biệt lỗi task với lỗi gửi task

Có hai thời điểm exception có thể xảy ra.

**Lỗi khi gửi task**

- Executor đã shutdown.
- Queue bounded đã đầy và rejection policy từ chối.
- Executor không còn nhận task theo chính sách hiện tại.

Trong các trường hợp này, `execute()` hoặc `submit()` có thể ném `RejectedExecutionException` ngay trên thread gửi task. Task chưa chắc đã bắt đầu chạy.

**Lỗi trong lúc task thực thi**

- Runnable ném RuntimeException/Error.
- Callable ném checked exception hoặc unchecked exception.
- Task bị cancel hoặc gián đoạn.

Lỗi thực thi được xử lý theo đường execute/submit đã trình bày. Đừng bắt RejectedExecutionException như thể đó là ExecutionException từ Future; một exception xảy ra trước khi có Future hợp lệ thì không thể đọc qua Future.get().

## 9. Đọc Future.get và phân biệt các trạng thái

`Future.get()` có bốn tình huống cần phân biệt:

| Kết quả | Ý nghĩa | Xử lý |
| --- | --- | --- |
| Trả kết quả | Task hoàn tất bình thường | Dùng kết quả |
| ExecutionException | Task kết thúc bằng exception | Đọc cause, phân loại và báo lỗi |
| CancellationException | Future đã bị hủy | Xử lý như trạng thái cancellation |
| InterruptedException | Thread đang gọi get bị interrupt trong lúc chờ | Hủy/cleanup theo chính sách, truyền tiếp hoặc khôi phục interrupt |

Overload `get(timeout, unit)` còn có thể ném `TimeoutException` nếu thời hạn chờ kết quả đã hết. Timeout không tự hủy task.

~~~java
Future<Result> future = executor.submit(task);

try {
    Result result = future.get(2, TimeUnit.SECONDS);
    consume(result);
} catch (ExecutionException e) {
    reportTaskFailure(e.getCause());
} catch (TimeoutException e) {
    future.cancel(true);
    reportTimeout(e);
} catch (InterruptedException e) {
    future.cancel(true);
    Thread.currentThread().interrupt();
}
~~~

Nếu bắt InterruptedException và không truyền tiếp, khôi phục interrupt status bằng `Thread.currentThread().interrupt()`. Caller bị interrupt không đồng nghĩa task tự động bị cancel; ví dụ trên chủ động gọi cancel theo chính sách.

## 10. Vì sao submit không kích hoạt uncaught handler?

Trong triển khai phổ biến, submit tạo FutureTask rồi gửi FutureTask vào executor. FutureTask.run() gọi task bên trong và bắt Throwable để lưu vào trạng thái hoàn tất bất thường.

Do exception đã được bắt bên trong FutureTask:

- Worker thread không nhìn thấy exception thoát khỏi Runnable FutureTask.
- Worker có thể quay lại lấy task khác.
- UncaughtExceptionHandler của worker không được gọi vì task thất bại.
- Future.get() là kênh tiêu chuẩn để caller nhận ExecutionException.

Điều này đúng cả với `submit(Runnable)` và `submit(Callable)`. Với Runnable có kết quả mặc định null, lỗi vẫn được giữ trong Future.

Nếu ứng dụng cần log mọi task failure dù caller có thể quên get, cần một cơ chế giám sát Future hoặc wrapper task. Đừng giả định ThreadFactory handler đã bao phủ mọi lỗi của task trong pool.

## 11. ThreadPoolExecutor.afterExecute và lỗi trong Future

`ThreadPoolExecutor` cung cấp hook `afterExecute(Runnable r, Throwable t)` chạy sau khi một task kết thúc. Với task gửi bằng execute và exception thoát khỏi run(), tham số t thường chứa lỗi đó.

Với task gửi bằng submit, r thường là FutureTask. FutureTask đã giữ exception nên `t` thường là null. Nếu chỉ log khi t khác null, hệ thống sẽ bỏ sót lỗi từ submit.

Một subclass có thể kiểm tra Future đã hoàn tất:

~~~java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public class ReportingExecutor extends ThreadPoolExecutor {
    public ReportingExecutor(
            int coreSize,
            int maxSize,
            long keepAlive,
            TimeUnit unit,
            BlockingQueue<Runnable> queue,
            ThreadFactory factory) {
        super(coreSize, maxSize, keepAlive, unit, queue, factory);
    }

    protected void afterExecute(Runnable task, Throwable error) {
        super.afterExecute(task, error);

        Throwable failure = error;

        if (failure == null && task instanceof Future<?>) {
            Future<?> future = (Future<?>) task;

            if (future.isDone()) {
                try {
                    future.get();
                } catch (CancellationException cancelled) {
                    // Cancellation là trạng thái riêng.
                } catch (ExecutionException failed) {
                    failure = failed.getCause();
                } catch (InterruptedException interrupted) {
                    Thread.currentThread().interrupt();
                }
            }
        }

        if (failure != null) {
            reportFailure(task, failure);
        }
    }

    private void reportFailure(Runnable task, Throwable failure) {
        System.err.println("task failed: " + failure);
    }
}
~~~

Đoạn code dùng các import cần thiết cho constructor. Việc gọi get trên Future đã hoàn tất không chờ task chạy thêm; nó chỉ lấy trạng thái/kết quả đã có.

Cần xử lý CancellationException riêng để cancellation chủ động không bị thống kê nhầm thành lỗi. Cũng không nên để logic logging trong afterExecute ném exception; hook này nằm ngay trong đường vận hành worker.

## 12. ScheduledExecutorService cũng giữ lỗi của task định kỳ

Với `ScheduledExecutorService`, các method schedule trả về ScheduledFuture. Nếu task một lần thất bại, lỗi được lưu trong Future và có thể đọc qua get().

Với `scheduleAtFixedRate()` hoặc `scheduleWithFixedDelay()`, nếu một lần chạy ném exception, các lần chạy tiếp theo của task định kỳ đó bị ngăn thực hiện. ScheduledFuture hoàn tất bất thường; gọi get() sẽ ném ExecutionException.

~~~java
ScheduledFuture<?> scheduled = scheduler.scheduleAtFixedRate(
        new Runnable() {
            public void run() {
                refreshCache();
            }
        },
        0,
        30,
        TimeUnit.SECONDS);
~~~

Nếu bỏ qua ScheduledFuture, một tác vụ định kỳ có thể ngừng chạy sau lỗi mà hệ thống không nhận ra. Giữ Future và giám sát trạng thái/lỗi, hoặc bọc task để ghi nhận lỗi trước khi quyết định có ném tiếp hay tiếp tục chu kỳ.

Nếu task bắt exception rồi xử lý thành công theo chính sách và không ném tiếp, scheduler không xem lần chạy đó là thất bại; chu kỳ tiếp theo vẫn có thể được thực hiện. Chỉ bắt lỗi khi có hành động phục hồi thực sự, không bắt rồi im lặng.

## 13. CompletableFuture trong Java hiện đại

`CompletableFuture` được bổ sung từ Java 8 và vẫn là API chuẩn cho pipeline bất đồng bộ. Nó biểu diễn kết quả hoàn tất bình thường hoặc bất thường; exception thường được truyền qua các stage phụ thuộc.

Một số API:

- `whenComplete(action)` quan sát kết quả hoặc lỗi mà không tự biến lỗi thành thành công.
- `exceptionally(function)` tạo giá trị thay thế khi stage trước thất bại.
- `handle(function)` nhận cả kết quả và lỗi để chuyển thành một kết quả mới.
- `join()` chờ kết quả và thường ném CompletionException khi stage thất bại.
- `get()` dùng hợp đồng Future, ném ExecutionException cho lỗi bất thường.

~~~java
CompletableFuture<String> result =
        CompletableFuture.supplyAsync(
                new java.util.function.Supplier<String>() {
                    public String get() {
                        throw new IllegalStateException("remote failed");
                    }
                });

try {
    result.join();
} catch (CompletionException e) {
    reportTaskFailure(e.getCause());
}
~~~

CompletableFuture không làm lỗi tự xuất hiện ở UncaughtExceptionHandler của thread thực thi. Lỗi thuộc về completion stage; cần nối stage xử lý lỗi hoặc quan sát kết quả ở điểm phù hợp.

Khi dùng API này, chú ý exception có thể được bọc qua nhiều stage. Giữ cause gốc khi log và tránh tạo fallback che mất lỗi nếu nghiệp vụ cần phân biệt partial failure.

## 14. Handler thread không thay thế logging và error policy

UncaughtExceptionHandler là chốt cuối khi một thread kết thúc do lỗi không được bắt. Nó phù hợp để ghi nhận lỗi bất ngờ ở cấp thread, nhưng không nên trở thành nơi quyết định toàn bộ nghiệp vụ.

Một handler tốt nên:

- Ghi tên thread, ID, loại task nếu có thể và stack trace.
- Gắn correlation ID hoặc request ID từ context đã được truyền an toàn.
- Gửi metric cho lỗi thread-level.
- Tránh gọi code có thể block vô hạn.
- Không ném exception mới.
- Không cố tiếp tục sử dụng một thread đã kết thúc.
- Không giả định handler nhận được lỗi đã được Future giữ lại.

Đối với task dùng submit, logging nên nằm trong nơi đọc Future hoặc một wrapper/hook giám sát Future. Tách metric task failure khỏi metric worker thread termination để dashboard không đếm sai hai loại sự kiện.

## 15. Thu thập lỗi của nhiều task

Một nhóm task có thể dùng Future để thu thập lỗi theo các chính sách:

- **Fail-fast:** task đầu tiên thất bại khiến kết quả nhóm không còn hợp lệ; coordinator hủy các task còn lại.
- **Fail-after-all:** chờ mọi task kết thúc rồi tổng hợp tất cả kết quả và lỗi.
- **Partial success:** trả kết quả thành công cùng danh sách lỗi tương ứng.
- **Quorum/first-success:** chỉ cần một số kết quả hoặc một kết quả đạt yêu cầu; hủy phần còn lại khi đủ điều kiện.

CompletionService giúp lấy Future theo thứ tự hoàn tất, nhờ đó lỗi nhanh không phải chờ các Future submit trước đó. Nhưng coordinator vẫn cần giữ danh sách Future nếu muốn cancel sibling.

~~~java
CompletionService<Result> completion =
        new ExecutorCompletionService<Result>(executor);

List<Future<Result>> futures = new ArrayList<Future<Result>>();

for (Callable<Result> task : tasks) {
    futures.add(completion.submit(task));
}

try {
    for (int i = 0; i < tasks.size(); i++) {
        Future<Result> finished = completion.take();

        try {
            consume(finished.get());
        } catch (ExecutionException e) {
            cancelAll(futures);
            throw new IllegalStateException("group failed", e.getCause());
        }
    }
} catch (InterruptedException e) {
    cancelAll(futures);
    Thread.currentThread().interrupt();
}
~~~

Mẫu minh họa fail-fast. Trong code thực tế, cần định nghĩa kiểu kết quả trả về, cách giữ lỗi gốc và cleanup executor theo quyền sở hữu. Không bỏ qua ExecutionException rồi tiếp tục như thể nhóm thành công nếu kết quả tổng hợp phụ thuộc tất cả task.

## 16. RejectedExecutionException không phải task exception

Khi executor đã shutdown hoặc không thể nhận thêm task theo rejection policy, lời gọi execute/submit có thể ném `RejectedExecutionException` ngay trên thread gửi task.

Khác biệt:

| Exception | Xảy ra khi | Nguồn quan sát |
| --- | --- | --- |
| RejectedExecutionException | Gửi task bị từ chối | Bắt ngay quanh execute/submit |
| ExecutionException | Task được submit đã kết thúc bằng lỗi và caller gọi get | Future.get |
| CancellationException | Future đã bị cancel | Future.get hoặc kiểm tra trạng thái |
| InterruptedException | Thread caller bị interrupt khi đang chờ | await/get/acquire interruptible |
| TimeoutException | Hết thời gian chờ một API timeout | get(timeout), invokeAny(timeout) |

Không đưa RejectedExecutionException vào danh sách task đã chạy thất bại nếu task chưa được nhận. Đây là tín hiệu overload hoặc lifecycle executor; metrics nên phân biệt rejection với task failure.

Nếu dùng rejection policy tùy chỉnh, ghi rõ task bị từ chối, chạy trên caller thread hay bị bỏ. Một số policy có thể làm hành vi thực thi khác với dự đoán nếu caller chỉ nghĩ task luôn chạy trong worker pool.

## 17. Những lỗi thường gặp khi quan sát exception

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ exception trong execute ném về caller | Caller không nhận exception của task theo cách đồng bộ | Cấu hình UncaughtExceptionHandler/afterExecute hoặc dùng submit |
| Nghĩ submit tự gọi UncaughtExceptionHandler | Lỗi được FutureTask giữ lại | Đọc Future.get hoặc giám sát Future |
| Bỏ qua Future trả về từ submit | Task failure có thể không ai quan sát | Lưu Future và đọc kết quả |
| Chỉ kiểm tra Throwable trong afterExecute | Bỏ sót lỗi trong FutureTask | Kiểm tra Future đã hoàn tất và gọi get |
| Bắt ExecutionException nhưng bỏ cause | Mất nguyên nhân gốc | Log/report getCause |
| Coi InterruptedException là task failure | Nhầm caller bị interrupt với task thực thi | Phân biệt thread chờ và task |
| Coi TimeoutException là task đã dừng | Task có thể tiếp tục chạy | Cancel theo chính sách và chờ cleanup |
| Coi RejectedExecutionException là task exception | Metrics sai về số task thất bại | Ghi rejection riêng |
| Bắt exception định kỳ rồi im lặng | Lỗi nghiệp vụ bị che và chu kỳ có thể tiếp tục sai | Chỉ phục hồi khi có hành động cụ thể |
| Dùng handler làm nơi xử lý nghiệp vụ | Handler block hoặc làm mất thông tin | Handler chỉ ghi nhận lỗi thread-level |
| Không giám sát ScheduledFuture | Task định kỳ có thể dừng sau một lần lỗi | Kiểm tra Future và báo lỗi |
| Log cùng lỗi ở nhiều tầng mà không correlation | Dashboard đếm trùng và khó truy vết | Chuẩn hóa event ID và ownership log |

## 18. Bài tập tình huống

Một service có hai loại công việc:

- Task A gửi bằng execute để làm mới cache nền, không cần trả kết quả.
- Task B gửi bằng submit để gọi dịch vụ đối tác và trả về response.
- Cả hai chạy trong cùng một ThreadPoolExecutor có ThreadFactory gắn UncaughtExceptionHandler.

**Câu hỏi:**

1. Nếu Task A ném IllegalStateException không được bắt, lỗi đi qua những điểm nào?
2. Nếu Task B ném IllegalStateException, coordinator nhận lỗi qua đâu?
3. UncaughtExceptionHandler có nhận lỗi của Task B không? Vì sao?
4. Nếu coordinator không gọi Future.get() của Task B, lỗi có tự hiện trên handler không?
5. Nếu submit bị từ chối vì executor đã shutdown, exception nào xảy ra và ở thread nào?
6. Nếu Task A lỗi, ThreadPoolExecutor có nhất thiết shutdown toàn pool không?
7. afterExecute nhận tham số throwable nào khi Task B thất bại qua FutureTask?
8. Nếu ScheduledFuture của một task định kỳ hoàn tất bất thường, các lần chạy sau có tiếp tục không?
9. Nếu coordinator bị interrupt trong lúc Future.get(), task B có tự bị cancel không?
10. Nên tách metric nào để phân biệt task failure, worker termination và task rejection?

### Đáp án định hướng

1. Exception thoát khỏi Runnable, đi qua afterExecute của ThreadPoolExecutor và có thể tới UncaughtExceptionHandler của worker khi worker kết thúc bất thường.
2. Future.get() ném ExecutionException; nguyên nhân gốc nằm trong getCause().
3. Không. FutureTask bắt và lưu exception, nên nó không thoát khỏi worker thread.
4. Không. Exception nằm trong Future cho đến khi có code quan sát nó.
5. RejectedExecutionException được ném ngay trên thread gọi submit.
6. Không. Worker thực thi task có thể kết thúc bất thường; pool có thể tạo worker thay thế để duy trì hoạt động theo cấu hình.
7. Thường là null vì FutureTask đã giữ exception bên trong.
8. Không. Với scheduleAtFixedRate/scheduleWithFixedDelay, exception của một lần chạy ngăn các lần chạy tiếp theo của task đó.
9. Không. Caller bị interrupt; nếu muốn hủy task, caller phải gọi Future.cancel theo chính sách.
10. Task failure, uncaught worker termination và rejected submission cần metrics riêng.

## 19. Checklist thiết kế kênh báo lỗi

Trước khi đưa executor vào production, xác nhận:

1. **Submission API:** dùng execute hay submit và vì sao?
2. **Error owner:** ai chịu trách nhiệm đọc Future hoặc nhận uncaught exception?
3. **Handler:** ThreadFactory có cấu hình UncaughtExceptionHandler phù hợp không?
4. **Future observation:** mọi Future quan trọng có được get hoặc giám sát không?
5. **Cause:** log có giữ exception gốc và stack trace không?
6. **Cancellation:** cancellation được phân biệt với failure không?
7. **Interruption:** caller bị interrupt có truyền tiếp hoặc khôi phục status không?
8. **Timeout:** get timeout có chính sách cancel/cleanup rõ ràng không?
9. **Rejection:** RejectedExecutionException có metric riêng không?
10. **afterExecute:** nếu dùng hook, có kiểm tra FutureTask failure không?
11. **Scheduled task:** task định kỳ có giám sát ScheduledFuture không?
12. **Aggregation:** fail-fast, fail-after-all, partial success hay quorum?
13. **Logging:** lỗi có correlation ID và tránh log trùng không?
14. **Handler safety:** handler có tránh block và tránh ném exception mới không?
15. **Tests:** đã kiểm tra execute failure, submit failure, rejection, cancellation, timeout và scheduled failure chưa?

Với execute, exception không được bắt có thể thoát khỏi worker thread và đi tới UncaughtExceptionHandler; với submit, FutureTask giữ exception trong Future và caller phải đọc qua get để nhận ExecutionException. Thread handler không thay thế Future observation, còn afterExecute phải kiểm tra Future nếu muốn ghi nhận lỗi từ task submit. Hãy phân biệt task failure, worker termination, cancellation và rejection, rồi gắn mỗi loại với một kênh logging/metrics có chủ sở hữu rõ ràng. Đây vẫn là cách chẩn đoán và vận hành executor phù hợp trong Java hiện đại.
