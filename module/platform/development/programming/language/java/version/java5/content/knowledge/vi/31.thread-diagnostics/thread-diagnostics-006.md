# UncaughtExceptionHandler của luồng và bộ xử lý mặc định

`Thread.UncaughtExceptionHandler` là interface dùng để nhận thông báo khi một thread kết thúc vì một exception không được bắt trong luồng thực thi của nó. Ứng dụng có thể gắn handler riêng cho từng thread bằng `setUncaughtExceptionHandler()` hoặc đăng ký handler mặc định cho toàn JVM bằng `Thread.setDefaultUncaughtExceptionHandler()`.

Handler hữu ích để ghi nhận lỗi của background thread, bổ sung thread name và context vào log, phát tín hiệu giám sát hoặc yêu cầu một thành phần quản lý khởi động lại công việc. Nó là điểm quan sát lỗi cuối cùng của thread; handler không khôi phục stack đã hỏng, không làm thread tiếp tục chạy và không thay thế việc xử lý exception tại nơi ứng dụng có thể phục hồi.

Một khác biệt quan trọng khi dùng executor: exception thoát khỏi task chạy qua `execute()` có thể kết thúc worker thread và đi tới uncaught handler; exception của task chạy qua `submit()` thường được `Future` giữ lại để `get()` ném `ExecutionException`. Vì vậy, handler của thread không phải cơ chế duy nhất để quan sát lỗi của mọi task bất đồng bộ.

## 1. Uncaught exception là gì?

Một exception trở thành uncaught khi nó thoát khỏi phương thức `run()` của thread mà không được xử lý bởi một `catch` phù hợp. Thread đó kết thúc; JVM gọi cơ chế xử lý uncaught exception cho thread.

Ví dụ:

```java
Thread worker = new Thread(new Runnable() {
    public void run() {
        loadConfiguration();
        throw new IllegalStateException("Configuration is invalid");
    }
}, "config-worker");

worker.start();
```

Nếu exception thoát khỏi `run()`, thread `config-worker` kết thúc bất thường. Nếu exception được bắt và xử lý bên trong `run()`, uncaught handler không được gọi cho exception đó:

```java
Thread worker = new Thread(new Runnable() {
    public void run() {
        try {
            loadConfiguration();
        } catch (IllegalArgumentException ex) {
            reportInvalidConfiguration(ex);
        }
    }
});
```

Handler chỉ nhận exception đã không được xử lý tới điểm kết thúc thread. Nó không nhận mọi exception được ném trong thread, cũng không tự động nhận lỗi được lưu trong `Future`, callback hoặc cấu trúc kết quả khác.

## 2. Interface Thread.UncaughtExceptionHandler

Interface lồng trong `Thread` có một phương thức:

```java
public interface UncaughtExceptionHandler {
    void uncaughtException(Thread t, Throwable e);
}
```

Hai tham số:

- `t`: thread kết thúc do exception không được bắt.
- `e`: exception hoặc error đã thoát khỏi luồng thực thi.

Handler nhận `Throwable`, không chỉ `Exception`, nên có thể nhận cả `RuntimeException`, `Error` và các kiểu throwable khác. Điều đó không có nghĩa ứng dụng nên cố tiếp tục sau mọi `Error`; nhiều lỗi như `OutOfMemoryError` có thể khiến trạng thái JVM không còn đáng tin cậy.

Ví dụ handler tối giản:

```java
Thread.UncaughtExceptionHandler handler =
        new Thread.UncaughtExceptionHandler() {
    public void uncaughtException(Thread thread, Throwable error) {
        System.err.println(
                "Uncaught in " + thread.getName() + ": " + error);
        error.printStackTrace(System.err);
    }
};
```

Đây là ví dụ minh họa. Ứng dụng thực tế nên dùng logging framework đang được chuẩn hóa trong hệ thống, giữ stack trace và context cần thiết, đồng thời tránh ghi dữ liệu nhạy cảm.

## 3. Handler riêng cho từng thread

Dùng `Thread.setUncaughtExceptionHandler()` để chỉ định handler cho một thread:

```java
Thread worker = new Thread(new Runnable() {
    public void run() {
        performBackgroundWork();
    }
}, "report-worker");

worker.setUncaughtExceptionHandler(
        new Thread.UncaughtExceptionHandler() {
            public void uncaughtException(
                    Thread thread, Throwable error) {
                logThreadFailure(thread.getName(), error);
            }
        });

worker.start();
```

Đăng ký trước `start()` giúp handler sẵn sàng trước khi thread có thể ném exception. Handler riêng có ưu tiên hơn handler mặc định khi thread kết thúc do uncaught exception.

### 3.1. Có thể gỡ handler riêng

Gọi:

```java
worker.setUncaughtExceptionHandler(null);
```

để thread quay về cơ chế handler của `ThreadGroup` thay vì dùng handler riêng. Không có nghĩa thread sẽ không còn xử lý uncaught exception; chuỗi fallback vẫn được áp dụng.

### 3.2. Handler được gọi trên thread đang kết thúc

`uncaughtException()` được gọi bởi thread sắp kết thúc do exception. Vì vậy:

- Handler không nên gọi `join()` trên chính thread đang xử lý handler; việc chờ chính mình kết thúc có thể không bao giờ hoàn tất.
- Không cố gọi `start()` lần nữa trên cùng đối tượng `Thread`; một thread chỉ được start một lần.
- Nếu muốn chạy lại công việc, giao quyết định đó cho supervisor hoặc executor tạo task/thread mới.
- Handler phải an toàn khi nhiều thread cùng gọi đồng thời.

Exception ném ra từ chính `uncaughtException()` bị JVM bỏ qua theo hợp đồng của handler. Do đó handler cần tự bảo vệ các bước logging/notification và không dựa vào việc exception của handler sẽ được xử lý tiếp như một uncaught exception mới.

## 4. Handler mặc định cho toàn JVM

Đăng ký handler mặc định bằng phương thức static:

```java
Thread.setDefaultUncaughtExceptionHandler(
        new Thread.UncaughtExceptionHandler() {
            public void uncaughtException(
                    Thread thread, Throwable error) {
                logUnhandledThreadFailure(thread, error);
            }
        });
```

Handler mặc định là fallback ở cấp JVM cho thread không có handler riêng sau khi cơ chế `ThreadGroup` chuyển tiếp tới nó. Cài đặt này có ảnh hưởng rộng tới các thread trong process, kể cả thread do thư viện hoặc framework tạo ra nếu chúng không đặt handler riêng.

Có thể đọc handler hiện tại bằng:

```java
Thread.UncaughtExceptionHandler current =
        Thread.getDefaultUncaughtExceptionHandler();
```

Truyền `null` cho `setDefaultUncaughtExceptionHandler(null)` để gỡ handler mặc định. Khi không có handler mặc định, `ThreadGroup` mặc định có thể ghi stack trace ra `System.err`.

### 4.1. Thứ tự chọn handler

Khi uncaught exception xảy ra, cơ chế xử lý thông thường đi theo thứ tự:

1. Handler riêng được gắn trực tiếp vào thread, nếu có.
2. Nếu thread không có handler riêng, `ThreadGroup` của thread đóng vai trò handler. `ThreadGroup` mặc định chuyển tiếp lên group cha; ở group gốc, nó gọi default handler nếu có.
3. Nếu không có default handler, hành vi mặc định là ghi thông tin exception ra `System.err`.

Một `ThreadGroup` tùy biến có thể ghi đè cách xử lý và thay đổi đường chuyển tiếp. Trong ứng dụng thông thường, nên cấu hình handler riêng hoặc default handler thay vì tạo custom `ThreadGroup` chỉ để log lỗi.

```text
Uncaught exception
        |
        v
Thread-specific handler?
    | yes                 | no
    v                     v
 invoke handler       ThreadGroup handler
                           |
                           v
                    group chuyển tiếp
                           |
                           v
                    default handler?
                      | yes     | no
                      v         v
                  invoke     ghi System.err
```

## 5. Nên dùng handler riêng hay default handler?

| Tiêu chí | Handler riêng | Default handler |
| --- | --- | --- |
| Phạm vi | Một thread hoặc nhóm thread được cấu hình rõ | Fallback rộng trong JVM |
| Dùng khi | Thread có vai trò và chính sách lỗi riêng | Cần một điểm ghi nhận lỗi cuối cùng cho process |
| Ưu tiên | Được chọn trước default handler | Chỉ được dùng qua fallback |
| Tác động đến thư viện khác | Thường giới hạn | Có thể ảnh hưởng toàn process |
| Khả năng phân loại | Dễ gắn với loại worker | Cần phân loại theo thread name/context |

Khuyến nghị thực tế:

- Dùng handler riêng khi tạo thread có trách nhiệm rõ ràng, chẳng hạn worker chuyên biệt.
- Cài default handler một lần ở bootstrap của ứng dụng nếu cần logging fallback cho thread không được cấu hình riêng.
- Thư viện dùng chung không nên âm thầm thay default handler toàn JVM; việc đó thuộc quyền cấu hình của ứng dụng chủ.
- Không đặt hai handler giống nhau ở mọi thread nếu default handler đã đủ; tránh log cùng một lỗi hai lần.

## 6. Tạo thread có handler qua ThreadFactory

Với executor, thread thường được tạo qua `ThreadFactory`. Đây là nơi thích hợp để đặt tên thread và gắn handler cho worker:

```java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

final class ReportingThreadFactory implements ThreadFactory {
    private final AtomicInteger sequence = new AtomicInteger();
    private final Thread.UncaughtExceptionHandler handler;

    ReportingThreadFactory(
            Thread.UncaughtExceptionHandler handler) {
        this.handler = handler;
    }

    public Thread newThread(Runnable task) {
        Thread thread = new Thread(
                task,
                "report-worker-" + sequence.incrementAndGet());
        thread.setUncaughtExceptionHandler(handler);
        return thread;
    }
}
```

Sử dụng:

```java
Thread.UncaughtExceptionHandler handler =
        new Thread.UncaughtExceptionHandler() {
            public void uncaughtException(
                    Thread thread, Throwable error) {
                logThreadFailure(thread.getName(), error);
            }
        };

ExecutorService executor = Executors.newFixedThreadPool(
        4, new ReportingThreadFactory(handler));
```

Handler có thể là một object dùng chung cho nhiều worker. Vì nhiều thread có thể gọi nó cùng lúc, mọi state bên trong handler phải thread-safe; tránh dùng `SimpleDateFormat` dùng chung hoặc một collection mutable không đồng bộ.

## 7. Executor: execute() khác submit()

Đây là điểm rất dễ nhầm khi dùng `UncaughtExceptionHandler` trong ứng dụng hiện đại.

### 7.1. Task chạy qua execute()

Với `ExecutorService.execute(Runnable)`, task chạy trực tiếp trong worker. Nếu exception thoát khỏi `run()`, nó có thể thoát khỏi vòng chạy worker và làm thread kết thúc bất thường. Handler gắn với worker thread có thể nhận exception đó.

```java
executor.execute(new Runnable() {
    public void run() {
        throw new IllegalStateException("execute failed");
    }
});
```

Với `ThreadPoolExecutor`, worker bị kết thúc bất thường có thể được pool thay thế nếu cấu hình và trạng thái pool yêu cầu. Handler được gọi cho thread cũ đang kết thúc; nó không phải callback đảm bảo cho mọi task.

### 7.2. Task chạy qua submit()

`submit()` trả về `Future`. Implementation chuẩn thường bọc task trong `FutureTask`, nơi exception được bắt và lưu làm kết quả thất bại. Do đó exception không thoát khỏi `run()` của worker và uncaught handler của thread thường không được gọi cho lỗi task này.

Phải đọc `Future` để quan sát lỗi:

```java
Future<?> future = executor.submit(new Runnable() {
    public void run() {
        throw new IllegalStateException("submit failed");
    }
});

try {
    future.get();
} catch (ExecutionException ex) {
    Throwable taskFailure = ex.getCause();
    logTaskFailure(taskFailure);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
} catch (CancellationException ex) {
    logTaskCancellation(ex);
}
```

`Future.get()` có thể ném `ExecutionException` khi task hoàn tất bằng exception; exception gốc nằm trong `getCause()`. `InterruptedException` nói thread đang chờ bị interrupt, còn `CancellationException` biểu thị Future đã bị hủy.

| Cách chạy task | Nơi quan sát exception phù hợp |
| --- | --- |
| `new Thread(task).start()` | Handler riêng hoặc handler fallback |
| `executor.execute(task)` | Có thể tới uncaught handler nếu exception thoát khỏi task |
| `executor.submit(task)` | `Future.get()` và `ExecutionException` |
| `CompletableFuture` stage | `join()`/`get()`, completion handler hoặc stage xử lý lỗi |

Không dựa vào uncaught handler để ghi nhận mọi exception từ executor. Nếu ứng dụng không gọi `Future.get()`, cần một chiến lược quan sát lỗi phù hợp, chẳng hạn wrapper task, `afterExecute()` của `ThreadPoolExecutor` hoặc stage xử lý lỗi rõ ràng.

### 7.3. afterExecute cho ThreadPoolExecutor

Nếu cần một điểm tập trung quan sát task trong pool, có thể mở rộng `ThreadPoolExecutor.afterExecute()`. Với task gửi bằng `submit()`, tham số `Throwable` có thể là `null` vì lỗi đã được giữ trong `Future`; cần kiểm tra Future đã hoàn tất:

```java
protected void afterExecute(Runnable task, Throwable failure) {
    super.afterExecute(task, failure);

    Throwable observed = failure;
    if (observed == null && task instanceof Future<?>) {
        Future<?> future = (Future<?>) task;
        if (future.isDone()) {
            try {
                future.get();
            } catch (CancellationException ex) {
                // Task đã bị hủy.
            } catch (ExecutionException ex) {
                observed = ex.getCause();
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }
    }

    if (observed != null) {
        logTaskFailure(observed);
    }
}
```

Đoạn này là phần thân method để đặt trong subclass `ThreadPoolExecutor`; cần import `Future`, `ExecutionException` và `CancellationException`. Không gọi `get()` khi Future chưa done vì có thể làm worker bị block. Cũng cần tránh ghi cùng lỗi ở `afterExecute()` và một tầng xử lý Future khác nếu không muốn log trùng.

## 8. Thiết kế handler an toàn

Handler thường chạy ở thời điểm thread đã thất bại, vì vậy nên giữ logic ngắn và có khả năng chịu lỗi:

- Ghi thread name, thread ID, loại worker, timestamp, correlation ID nếu có và stack trace.
- Dùng logger thread-safe.
- Tránh gọi dịch vụ từ xa đồng bộ hoặc chờ vô hạn trong handler.
- Không ném exception ra khỏi handler.
- Không giữ lock nghiệp vụ trong khi gọi logger hoặc callback có thể tranh chấp cùng lock.
- Không ghi password, access token, secret hoặc dữ liệu cá nhân nhạy cảm vào log.
- Nếu cần gửi sự kiện đến hệ thống giám sát, cân nhắc queue có giới hạn và một consumer riêng; xác định hành vi khi queue đầy.

Ví dụ:

```java
final class SafeFailureHandler
        implements Thread.UncaughtExceptionHandler {

    public void uncaughtException(Thread thread, Throwable error) {
        try {
            applicationLogger.error(
                    "Uncaught failure in thread "
                            + thread.getName(),
                    error);
        } catch (RuntimeException loggingFailure) {
            // Handler không được để lỗi logging thoát ra ngoài.
            System.err.println(
                    "Unable to log uncaught failure in "
                            + thread.getName());
        }
    }
}
```

Fallback `System.err` ở ví dụ chỉ là minh họa. Trong môi trường production, cần cân nhắc logger đã hỏng, output bị chặn hoặc process sắp kết thúc. Không có handler nào có thể bảo đảm ghi log thành công khi JVM hoặc hệ thống I/O đã ở trạng thái lỗi nghiêm trọng.

## 9. Handler không thay thế recovery hoặc supervision

Khi handler nhận exception, thread đã đi tới điểm kết thúc. Không thể tiếp tục cùng stack frame như chưa có lỗi. Nếu công việc cần retry, restart hoặc failover:

1. Handler ghi nhận lỗi và context tối thiểu.
2. Một supervisor hoặc thành phần quản lý nhận sự kiện.
3. Supervisor đánh giá loại lỗi, số lần retry, backoff và trạng thái tài nguyên.
4. Nếu phù hợp, supervisor tạo task hoặc thread mới.
5. Nếu lỗi không thể phục hồi, ứng dụng chuyển sang trạng thái degraded hoặc dừng có kiểm soát.

Không restart tự động với mọi `Throwable`. `OutOfMemoryError`, lỗi invariant hoặc lỗi cấu hình có thể khiến retry lặp lại cùng sự cố và làm tình hình xấu hơn. Chính sách recovery phải dựa trên loại công việc và khả năng khôi phục trạng thái.

## 10. Kiểm thử UncaughtExceptionHandler

Một kiểm thử đơn giản có thể tạo thread chuyên biệt, gắn handler, cố ý ném exception và đợi thread kết thúc:

```java
final AtomicReference<Throwable> observed =
        new AtomicReference<Throwable>();

Thread worker = new Thread(new Runnable() {
    public void run() {
        throw new IllegalStateException("expected test failure");
    }
}, "handler-test");

worker.setUncaughtExceptionHandler(
        new Thread.UncaughtExceptionHandler() {
            public void uncaughtException(
                    Thread thread, Throwable error) {
                observed.set(error);
            }
        });

worker.start();
worker.join();

if (!(observed.get() instanceof IllegalStateException)) {
    throw new AssertionError("Handler did not observe the failure");
}
```

`join()` bảo đảm thread kiểm thử chỉ đọc kết quả sau khi worker đã kết thúc. Có thể kiểm tra thêm thread name, exception identity và việc handler không được gọi khi exception đã được catch bên trong `run()`.

Khi kiểm thử default handler, đây là state toàn JVM. Lưu handler cũ và khôi phục trong `finally`; tránh chạy test thay đổi default handler song song với test khác:

```java
Thread.UncaughtExceptionHandler previous =
        Thread.getDefaultUncaughtExceptionHandler();
try {
    Thread.setDefaultUncaughtExceptionHandler(testHandler);
    // Tạo thread không có handler riêng và kiểm tra fallback.
} finally {
    Thread.setDefaultUncaughtExceptionHandler(previous);
}
```

## 11. Những giới hạn cần nhớ

| Tình huống | Handler có được gọi? | Cách xử lý phù hợp |
| --- | --- | --- |
| Exception thoát khỏi `Thread.run()` | Có, theo chuỗi handler | Handler riêng hoặc fallback |
| Exception được catch trong `run()` | Không | Xử lý tại catch hoặc ghi nhận rõ |
| Task ném lỗi qua `submit()` | Thường không tới handler thread | Đọc `Future` và xử lý `ExecutionException` |
| Task ném lỗi qua `execute()` | Có thể tới handler nếu thoát khỏi worker | Handler thread và cơ chế giám sát pool |
| Future bị cancel | Không phải uncaught exception | Theo dõi cancellation |
| Exception ném ra từ handler | JVM bỏ qua theo hợp đồng handler | Tự bảo vệ logic handler |
| Nhiều thread lỗi cùng lúc | Handler có thể được gọi đồng thời | Logger và state handler phải thread-safe |
| `Error` nghiêm trọng | Handler có thể nhận nhưng không bảo đảm phục hồi | Chính sách fail-fast/degraded phù hợp |

## 12. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ handler nhận mọi exception trong thread | Exception đã catch không được chuyển tới handler | Xử lý tại nơi catch hoặc để exception thoát có chủ đích |
| Chỉ cài default handler rồi bỏ qua Future | Lỗi từ `submit()` có thể bị giữ trong Future | Đọc `Future.get()` hoặc dùng hook quan sát task |
| Cài default handler trong thư viện | Thay đổi hành vi toàn JVM của ứng dụng chủ | Để ứng dụng bootstrap quản lý cấu hình global |
| Gắn handler sau khi thread đã start | Thread có thể lỗi trước khi handler được gắn | Cấu hình trước `start()` |
| Handler dùng state không thread-safe | Nhiều thread lỗi đồng thời gây race | Dùng logger và cấu trúc thread-safe |
| Handler chờ I/O hoặc lock lâu | Thread lỗi bị giữ ở giai đoạn kết thúc; có thể gây deadlock | Ghi nhận ngắn gọn, chuyển sự kiện sang queue phù hợp |
| Cố restart cùng Thread object | Một Thread chỉ được start một lần | Tạo task/thread mới qua supervisor |
| Coi handler là cơ chế recovery | Thread đã kết thúc, trạng thái công việc có thể dở dang | Thiết kế retry, idempotency và phục hồi riêng |
| Log mọi Throwable không phân loại | Có thể tạo retry loop hoặc che giấu lỗi nghiêm trọng | Phân loại lỗi và có chính sách fail-fast |
| Không khôi phục handler mặc định sau test | Làm ảnh hưởng test khác trong cùng JVM | Lưu và restore trong `finally` |

## 13. Bài tập thực hành

### Bài 1 — Handler riêng và default handler

Một thread có handler riêng và JVM cũng có default handler. Khi exception thoát khỏi `run()`, handler nào được gọi trước?

**Đáp án:** handler riêng của thread được gọi. Default handler là fallback nếu đường xử lý qua `ThreadGroup` đi tới nó.

### Bài 2 — Exception đã được catch

Một `Runnable` bắt `IllegalArgumentException` bên trong `run()` rồi ghi log. Uncaught handler có được gọi cho exception đó không?

**Đáp án:** không. Exception đã được xử lý trong `run()` và không thoát tới điểm kết thúc thread.

### Bài 3 — execute và submit

Một task ném `RuntimeException`. Task chạy bằng `submit()` và caller không gọi `Future.get()`. Có thể dựa vào uncaught handler của worker để thấy lỗi không?

**Đáp án:** không. `FutureTask` thường giữ exception trong Future; caller phải đọc Future hoặc dùng cơ chế quan sát task như `afterExecute()`.

### Bài 4 — Handler chạy trên thread nào?

`uncaughtException(thread, error)` được gọi trên thread quản lý hay thread bị lỗi?

**Đáp án:** được gọi bởi thread đang kết thúc vì uncaught exception. Handler phải an toàn khi chạy trong chính thread đó.

### Bài 5 — Có nên restart thread trong handler?

Handler nhận lỗi của worker và gọi `thread.start()` trên cùng đối tượng để chạy lại. Cách này hợp lệ không?

**Đáp án:** không. Một đối tượng Thread chỉ được start một lần. Supervisor cần tạo thread/task mới và đánh giá khả năng phục hồi.

### Bài 6 — Default handler trong thư viện

Một thư viện cài default handler để ghi log theo format riêng khi được khởi tạo. Đây có phải hành vi tốt không?

**Đáp án:** không nên. Default handler có phạm vi toàn JVM và ảnh hưởng ứng dụng chủ. Thư viện nên cung cấp callback hoặc cấu hình riêng; ứng dụng bootstrap quyết định handler global.

### Bài 7 — Handler và Error

Handler nhận `OutOfMemoryError`. Có thể mặc định JVM vẫn an toàn nếu handler ghi log xong không?

**Đáp án:** không. Handler chỉ quan sát lỗi; không bảo đảm khôi phục heap hoặc invariant. Cần chính sách fail-fast/degraded phù hợp và giữ handler càng nhẹ càng tốt.

## Ghi nhớ

- `Thread.UncaughtExceptionHandler` nhận exception thoát khỏi `run()` và kết thúc thread.
- Handler riêng của thread được ưu tiên; `ThreadGroup` là tầng fallback trước default handler trong cơ chế chuẩn.
- `Thread.setDefaultUncaughtExceptionHandler()` cấu hình fallback rộng cho JVM; ứng dụng chủ nên quản lý cấu hình global.
- Đăng ký handler trước `Thread.start()`; handler có thể được gọi đồng thời từ nhiều thread.
- Handler chạy trên thread đang kết thúc; không restart cùng Thread object và không chờ chính thread đó.
- Exception đã catch không tới uncaught handler; task dùng `submit()` thường lưu lỗi trong `Future`, cần quan sát qua `get()` hoặc hook phù hợp.
- Handler là điểm ghi nhận cuối cùng, không phải recovery engine; retry và restart cần supervisor cùng chính sách idempotency/backoff.
- Giữ handler ngắn, thread-safe, không để exception của handler thoát ra và tránh phụ thuộc I/O hoặc dịch vụ từ xa đang lỗi.
