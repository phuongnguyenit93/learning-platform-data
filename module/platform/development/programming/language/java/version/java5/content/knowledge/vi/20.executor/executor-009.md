# ThreadFactory và việc đặt tên luồng

## 1. Vì sao cần ThreadFactory?

Trong ứng dụng Java dùng đa luồng, một executor có thể tạo và quản lý nhiều worker thread để thực thi các tác vụ. Khi chỉ dùng các factory tiện ích mặc định, thread thường có tên tự sinh theo mẫu của JDK. Trong hệ thống thực tế, tên luồng có ích cho việc đọc thread dump, phân tích log, theo dõi deadlock, phân biệt worker của từng thành phần và chẩn đoán lỗi vận hành.

`java.util.concurrent.ThreadFactory` là interface chuẩn của Java, được đưa vào từ Java 5. Nó định nghĩa một điểm mở rộng nhỏ: **tạo một thread mới cho một Runnable**. Executor dùng factory này khi cần tạo worker. Ứng dụng có thể tùy chỉnh tên, daemon status, priority hoặc `UncaughtExceptionHandler` của thread ngay tại nơi tạo.

Một ThreadFactory tốt giúp trả lời những câu hỏi vận hành:

- Thread này thuộc nhóm chức năng nào: HTTP, database, scheduler, billing hay background?
- Worker nào đang xử lý tác vụ khi xảy ra lỗi?
- Các thread của hai executor khác nhau có bị trùng tên gây khó đọc thread dump không?
- Khi thread chết vì exception không được xử lý, log có cho biết tên thread và nguyên nhân không?
- Thread mới là platform thread hay virtual thread, và ai chịu trách nhiệm vòng đời của nó?

**Phạm vi cần phân biệt:** ThreadFactory quyết định **cách tạo thread**. Executor quyết định **khi nào tạo worker, có bao nhiêu worker, đưa task vào queue ra sao và shutdown thế nào**. Đặt tên thread không tự tạo thêm concurrency, không điều khiển thứ tự ưu tiên của task và không thay thế quản lý vòng đời executor.

Sau bài học, bạn có thể:

1. Giải thích hợp đồng `ThreadFactory.newThread(Runnable)`.
2. Viết factory đặt tên thread có bộ đếm an toàn khi được gọi đồng thời.
3. Gắn factory vào `ExecutorService`, `ThreadPoolExecutor` và `ScheduledExecutorService`.
4. Chọn daemon, priority và exception handler một cách có chủ đích.
5. Phân biệt exception của task chạy bằng `execute()` và `submit()`.
6. Hiểu cách đặt tên platform thread và virtual thread trên Java hiện đại.
7. Thiết kế tên thread hữu ích cho vận hành mà không đưa dữ liệu nhạy cảm vào tên.

## 2. Hợp đồng của ThreadFactory

Interface có dạng rất nhỏ:

```java
@FunctionalInterface
public interface ThreadFactory {
    Thread newThread(Runnable r);
}
```

Mỗi lần executor cần một worker mới, nó có thể gọi `newThread(r)` để yêu cầu factory tạo thread thực thi runnable được cung cấp.

Các điểm quan trọng của hợp đồng:

- Factory tạo một **thread mới**, không tái sử dụng một Thread đã được tạo trước đó.
- Thread được trả về phải ở trạng thái **chưa khởi chạy**. Executor chịu trách nhiệm gọi `start()`.
- Factory có thể trả về `null` nếu yêu cầu tạo thread bị từ chối.
- Factory không nên tự gọi `start()`. Nếu tự khởi chạy thread, executor sẽ không còn kiểm soát đúng vòng đời worker và có thể cố khởi chạy một thread đã chạy.
- ThreadFactory không bắt buộc phải tạo platform thread; factory có thể tạo virtual thread trên JDK hỗ trợ.

Một factory đơn giản:

```java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

final class SimpleNamedThreadFactory implements ThreadFactory {
    private final AtomicInteger sequence = new AtomicInteger(1);
    private final String prefix;

    SimpleNamedThreadFactory(String prefix) {
        this.prefix = prefix;
    }

    @Override
    public Thread newThread(Runnable task) {
        return new Thread(task, prefix + sequence.getAndIncrement());
    }
}
```

Nếu truyền prefix `"payment-worker-"`, các thread được tạo lần lượt có tên `payment-worker-1`, `payment-worker-2`, v.v.

### 2.1. Vì sao dùng AtomicInteger?

Executor có thể yêu cầu tạo worker từ nhiều luồng hoặc nhiều đường thực thi. Nếu dùng biến `int` thông thường:

```java
// Không an toàn nếu nhiều thread cùng gọi newThread():
private int sequence;

// sequence++ có thể mất cập nhật.
```

Hai lời gọi đồng thời có thể cùng đọc một giá trị, cùng tạo ra tên trùng nhau hoặc làm mất một lần tăng. `AtomicInteger.getAndIncrement()` cung cấp thao tác tăng nguyên tử, phù hợp cho bộ đếm đặt tên.

Bộ đếm này chỉ đảm bảo số thứ tự duy nhất trong **một instance factory đang tồn tại**. Hai factory cùng prefix có thể tạo tên trùng; nếu cần phân biệt executor, hãy cấp prefix riêng cho từng factory.

## 3. Thiết kế tên thread hữu ích

Một tên tốt thường gồm:

```text
<application-or-component>-<role>-<sequence>
```

Ví dụ:

| Tên | Ý nghĩa |
| --- | --- |
| `orders-api-worker-1` | Worker của executor xử lý đơn hàng |
| `billing-scheduler-2` | Thread thứ hai của scheduler thanh toán |
| `image-resize-1` | Worker xử lý ảnh |
| `cache-refresh-3` | Worker làm mới cache |
| `report-export-2` | Worker xuất báo cáo |

Tên nên:

- Ngắn, ổn định và mô tả **vai trò của worker**.
- Có prefix riêng cho mỗi executor để dễ phân biệt thread dump.
- Có sequence để nhận diện từng thread trong cùng nhóm.
- Không chứa token, email, số tài khoản, nội dung request hoặc dữ liệu cá nhân.
- Không phụ thuộc tên task nếu worker được tái sử dụng cho nhiều task.

**Thread name thường đại diện cho worker, không phải task hiện tại.** Trong thread pool, một thread có thể lần lượt chạy hàng trăm task. Nếu đổi tên thread theo từng task mà không khôi phục tên ban đầu, log và thread dump về sau sẽ gây hiểu nhầm.

Nếu cần gắn request ID, job ID hoặc tenant ID, ưu tiên logging context (ví dụ MDC của thư viện logging) hoặc thuộc tính trace/span. Không nên biến tên thread thành nơi chứa dữ liệu thay đổi theo từng request.

## 4. Ví dụ hoàn chỉnh: factory đặt tên cho worker pool

Ví dụ dưới đây tạo hai worker xử lý tác vụ thanh toán. Factory đặt prefix, sequence, daemon status, priority và exception handler.

Lưu trong `NamedExecutorDemo.java`:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class NamedExecutorDemo {

    static ThreadFactory namedThreadFactory(String prefix) {
        AtomicInteger sequence = new AtomicInteger(1);

        return task -> {
            Thread thread = new Thread(
                    task,
                    prefix + sequence.getAndIncrement());

            // Chọn rõ chính sách worker.
            thread.setDaemon(false);
            thread.setPriority(Thread.NORM_PRIORITY);

            thread.setUncaughtExceptionHandler((failedThread, error) -> {
                System.err.printf(
                        "Uncaught in %s: %s%n",
                        failedThread.getName(),
                        error.getClass().getSimpleName());
            });

            return thread; // Chưa start; Executor sẽ quản lý.
        };
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(
                2,
                namedThreadFactory("billing-worker-"));

        try {
            for (int i = 1; i <= 4; i++) {
                int jobId = i;

                executor.execute(() -> {
                    System.out.printf(
                            "%s handles job-%d%n",
                            Thread.currentThread().getName(),
                            jobId);
                });
            }
        } finally {
            shutdown(executor);
        }
    }

    private static void shutdown(ExecutorService executor) {
        executor.shutdown();

        try {
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

Biên dịch và chạy:

```text
javac NamedExecutorDemo.java
java NamedExecutorDemo
```

Đầu ra minh họa (thứ tự task và worker có thể khác nhau):

```text
billing-worker-1 handles job-1
billing-worker-2 handles job-2
billing-worker-1 handles job-3
billing-worker-2 handles job-4
```

Điều cần quan sát:

1. Hai thread được tạo với prefix `billing-worker-`.
2. Thread pool có thể tái sử dụng cùng worker cho task tiếp theo.
3. `sequence` được cấp khi thread được tạo, không phải mỗi lần task được gửi.
4. Executor gọi `start()` và quản lý việc tái sử dụng/shutdown worker.
5. `shutdown()` ngừng nhận task mới nhưng cho task đã nhận cơ hội hoàn tất; `awaitTermination()` chờ trong thời hạn đã chọn.

Ví dụ không đảm bảo mọi task luôn chạy đúng trên hai worker hoặc theo thứ tự gửi. Lập lịch của executor phụ thuộc thời điểm task được nhận, thời gian thực thi và số worker sẵn có.

## 5. Gắn ThreadFactory vào các executor

Nhiều API executor nhận ThreadFactory trong constructor hoặc factory method.

### 5.1. ExecutorService tiện ích

```java
ThreadFactory factory = namedThreadFactory("search-worker-");

ExecutorService pool = Executors.newFixedThreadPool(4, factory);
```

Một số overload tiện ích thường dùng:

| API | Ý nghĩa |
| --- | --- |
| `Executors.newFixedThreadPool(n, factory)` | Pool có số worker lõi cố định, dùng factory được cung cấp |
| `Executors.newSingleThreadExecutor(factory)` | Executor tuần tự dùng factory được cung cấp |
| `Executors.newScheduledThreadPool(n, factory)` | Scheduler với số core thread chỉ định |
| `Executors.newCachedThreadPool(factory)` | Pool có khả năng mở rộng và thu hẹp worker theo nhu cầu |
| `Executors.newThreadPerTaskExecutor(factory)` | Tạo một thread mới cho mỗi task, theo factory |

Các executor khác nhau có chính sách queue, số worker và lifecycle khác nhau. ThreadFactory chỉ thay đổi cách tạo thread; nó không biến `newFixedThreadPool` thành pool có queue giới hạn hoặc biến `newSingleThreadExecutor` thành executor song song.

### 5.2. ThreadPoolExecutor trực tiếp

Khi cần cấu hình chi tiết hơn, truyền factory vào constructor:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        2,                       // corePoolSize
        4,                       // maximumPoolSize
        30,                      // keepAliveTime
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        namedThreadFactory("invoice-worker-"),
        new ThreadPoolExecutor.AbortPolicy()
);
```

Ở đây các trách nhiệm tách biệt:

- `ThreadFactory` đặt cách tạo worker.
- `ArrayBlockingQueue` giới hạn số task chờ.
- `corePoolSize` và `maximumPoolSize` điều khiển số worker theo quy tắc của executor.
- `RejectedExecutionHandler` xác định phản ứng khi executor không thể nhận task.
- `shutdown()/shutdownNow()` quản lý dừng executor.

Nếu chỉ thay ThreadFactory mà không xem queue và rejection policy, ứng dụng vẫn có thể tích tụ backlog hoặc từ chối task theo cấu hình hiện có.

### 5.3. ScheduledThreadPoolExecutor

Scheduler cũng có thể dùng factory tùy chỉnh:

```java
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ScheduledThreadPoolExecutor scheduler =
        new ScheduledThreadPoolExecutor(
                2,
                namedThreadFactory("cleanup-scheduler-"));

scheduler.schedule(
        () -> System.out.println(
                Thread.currentThread().getName() + " runs cleanup"),
        1,
        TimeUnit.MINUTES);
```

Tên worker giúp nhận diện thread chạy tác vụ định kỳ. Tuy nhiên, ThreadFactory không quyết định lịch chạy, thời gian trễ, chính sách xử lý task bị lỗi hoặc việc task định kỳ có tiếp tục sau exception hay không; đó là các hợp đồng riêng của scheduler.

## 6. Các thuộc tính thread thường được cấu hình trong factory

ThreadFactory là nơi thích hợp để thiết lập các thuộc tính ổn định của worker trước khi executor khởi chạy nó.

| Thuộc tính | API | Ý nghĩa và lưu ý |
| --- | --- | --- |
| Tên | `setName(String)` hoặc constructor `Thread(Runnable, String)` | Dùng prefix và sequence ổn định |
| Daemon | `setDaemon(boolean)` | Ảnh hưởng việc thread có giữ JVM sống hay không |
| Priority | `setPriority(int)` | Gợi ý scheduler; không phải chính sách ưu tiên task |
| Uncaught exception handler | `setUncaughtExceptionHandler(...)` | Xử lý lỗi thoát khỏi `run()` không được bắt |
| Context class loader | `setContextClassLoader(...)` | Chỉ thay đổi khi ứng dụng/framework có yêu cầu rõ ràng |

### 6.1. Daemon và non-daemon

Platform thread mới thường kế thừa daemon status từ thread tạo ra nó. Factory có thể đặt rõ:

```java
thread.setDaemon(false);
```

- **Non-daemon thread** có thể giữ JVM tiếp tục chạy khi các thread non-daemon khác đã kết thúc.
- **Daemon thread** không giữ JVM sống; khi JVM kết thúc, công việc còn lại trên daemon thread có thể bị dừng mà không có quá trình hoàn tất như một shutdown bình thường.

Với worker xử lý công việc cần hoàn tất, thường nên để non-daemon và đóng executor đúng cách. Chọn daemon cho tác vụ nền chỉ khi chấp nhận rõ ràng khả năng công việc bị dừng khi JVM thoát. Không dùng daemon để né trách nhiệm shutdown.

Virtual thread là daemon thread theo thiết kế của Java; không thể đổi virtual thread thành non-daemon. Nếu ứng dụng cần đợi công việc hoàn tất, hãy quản lý executor/lifecycle thay vì dựa vào daemon status.

### 6.2. Thread priority không thay thế task priority

`Thread.setPriority(...)` điều chỉnh mức ưu tiên thread theo khả năng runtime/OS. Nó không bảo đảm một task nghiệp vụ được thực hiện trước task khác, cũng không phải cơ chế lập lịch đáng tin cậy cho SLA.

Không nên gán `MAX_PRIORITY` cho worker khẩn cấp rồi kỳ vọng mọi hệ điều hành sẽ xử lý nó trước. Nếu cần ưu tiên công việc, dùng queue/scheduler có comparator hoặc tách worker pool theo chính sách. Thread priority chỉ nên thay đổi khi có lý do kỹ thuật cụ thể và đã đo/kiểm thử trên môi trường triển khai.

### 6.3. UncaughtExceptionHandler

Có thể đặt handler theo từng worker:

```java
thread.setUncaughtExceptionHandler((t, error) -> {
    System.err.printf(
            "Thread %s terminated: %s%n",
            t.getName(),
            error.getMessage());
});
```

Handler nhận exception/error thoát khỏi phương thức `run()` mà không được xử lý. Đây là kênh quan sát hữu ích khi một thread kết thúc bất thường, nhưng **không phải bộ xử lý lỗi tổng quát cho mọi task của executor**.

Phải phân biệt `execute()` và `submit()`.

## 7. Exception của execute() và submit() khác nhau

`ExecutorService.execute(Runnable)` gửi task để chạy mà không tạo `Future` kết quả. Nếu task ném một unchecked exception thoát ra ngoài, executor triển khai bằng `ThreadPoolExecutor` có thể để exception thoát khỏi worker, làm worker kết thúc; `UncaughtExceptionHandler` của thread có thể được gọi. ThreadPoolExecutor có thể tạo worker khác để tiếp tục duy trì pool theo cấu hình.

`submit()` thường bọc task trong một `FutureTask`. `FutureTask` ghi nhận exception vào kết quả tương lai; vì vậy exception thường **không thoát khỏi `Runnable.run()` của worker** và uncaught handler không nhận được exception đó. Caller cần gọi `Future.get()` để nhận `ExecutionException`.

Ví dụ:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

ExecutorService executor = Executors.newSingleThreadExecutor(
        namedThreadFactory("task-worker-"));

try {
    executor.execute(() -> {
        throw new IllegalStateException("execute failed");
    });

    Future<?> future = executor.submit(() -> {
        throw new IllegalArgumentException("submit failed");
    });

    try {
        future.get();
    } catch (ExecutionException failure) {
        System.err.println(
                "Captured by Future: "
                + failure.getCause().getClass().getSimpleName());
    }
} finally {
    executor.shutdown();
}
```

Với task dùng `submit()`, nếu không gọi `get()` hoặc không có cơ chế thu thập lỗi khác, exception có thể nằm trong Future mà không xuất hiện như uncaught exception. Đừng dựa vào ThreadFactory handler để quan sát mọi lỗi nghiệp vụ.

Nếu dùng `ThreadPoolExecutor` và cần tập trung quan sát cả task chạy qua `submit()`, có thể cân nhắc override `afterExecute(Runnable, Throwable)` hoặc bọc task để ghi nhận kết quả. Với `FutureTask`, tham số `Throwable` của `afterExecute` có thể là `null` dù task đã thất bại; implementation cần kiểm tra Future phù hợp và tránh gọi `get()` theo cách gây block ngoài ý muốn.

## 8. ThreadFactory mặc định và khi nào cần thay thế?

`Executors.defaultThreadFactory()` cung cấp một factory mặc định cho các executor tiện ích. Theo hợp đồng API, thread được tạo có cùng ThreadGroup, mức ưu tiên `NORM_PRIORITY`, trạng thái non-daemon và tên theo mẫu `pool-N-thread-M`.

Ví dụ:

```java
ExecutorService pool = Executors.newFixedThreadPool(2);
```

Với ứng dụng nhỏ hoặc nơi tên mặc định đủ rõ, factory mặc định là lựa chọn hợp lý. Không cần tạo custom factory chỉ vì có thể.

Nên dùng factory riêng khi:

- Ứng dụng có nhiều pool và cần phân biệt chức năng trong thread dump.
- Cần chuẩn hóa tên thread theo quy ước vận hành.
- Cần đặt uncaught exception handler cho platform worker.
- Cần lựa chọn daemon/priority rõ ràng.
- Cần tạo virtual thread có naming prefix riêng.
- Cần tích hợp một chính sách tạo thread cụ thể với runtime hoặc container.

Đừng tạo một factory dùng chung cho mọi thành phần nếu prefix không phân biệt được pool. Một tên như `worker-1` xuất hiện ở nhiều executor sẽ không giúp xác định nguồn gốc thread.

## 9. ThreadFactory trong Java hiện đại: platform thread và virtual thread

Java 21 đưa virtual threads thành tính năng chính thức. ThreadFactory vẫn là abstraction dùng để cung cấp thread, nhưng JDK hiện đại cho phép tạo factory từ `Thread.Builder`.

### 9.1. Factory cho platform thread

```java
import java.util.concurrent.ThreadFactory;

ThreadFactory platformFactory =
        Thread.ofPlatform()
                .name("platform-worker-", 1)
                .factory();
```

Factory này tạo platform thread có tên tăng dần theo prefix. Nó hữu ích khi cần tùy chỉnh cách tạo thread cho một executor vẫn dùng platform thread.

### 9.2. Factory cho virtual thread

```java
import java.util.concurrent.ThreadFactory;

ThreadFactory virtualFactory =
        Thread.ofVirtual()
                .name("request-", 0)
                .factory();
```

Có thể kết hợp với executor tạo một virtual thread cho mỗi task:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

try (ExecutorService executor =
        Executors.newThreadPerTaskExecutor(virtualFactory)) {

    executor.submit(() -> {
        System.out.println(Thread.currentThread().getName());
    });
}
```

`Thread.ofVirtual()` và `Executors.newThreadPerTaskExecutor` là API Java hiện đại (Java 21). Mỗi task được giao cho một virtual thread mới; đây **không phải** pool tái sử dụng một nhóm virtual worker cố định.

Virtual threads phù hợp với nhiều tác vụ có thời gian chờ I/O. Tuy nhiên, tạo rất nhiều virtual thread không đồng nghĩa ứng dụng có thể nhận tải vô hạn. Vẫn cần admission control, giới hạn kết nối, giới hạn tài nguyên downstream và quản lý cancellation/timeouts.

### 9.3. Đặt tên không làm thay đổi bản chất thread

Tên `request-42` không cho biết đó là platform hay virtual thread. Khi cần chẩn đoán, có thể dùng `Thread.isVirtual()` trên JDK hỗ trợ:

```java
Thread current = Thread.currentThread();

System.out.println(current.getName());
System.out.println(current.isVirtual());
```

Virtual thread có một số đặc tính khác platform thread:

- Là daemon thread.
- Priority luôn ở mức normal; thay đổi priority không tạo chính sách ưu tiên nghiệp vụ.
- Không nên dùng virtual thread như một tài nguyên khan hiếm cần pool hóa theo kiểu platform worker.
- ThreadFactory chỉ tạo và cấu hình thread; executor vẫn chịu trách nhiệm lifecycle của task.

Nếu module cần tương thích JDK cũ hơn Java 21, phần API `Thread.ofPlatform`/`Thread.ofVirtual` phải được giữ trong mã nguồn dành riêng cho JDK hiện đại hoặc tách thành module phù hợp. Không gọi các API này trong code phải biên dịch trên JDK cũ.

## 10. Thread name và observability

Tên thread hữu ích nhất khi được dùng nhất quán trong nhiều công cụ:

- **Thread dump:** xác định pool nào đang block, chờ lock hoặc chạy một stack trace cụ thể.
- **Log:** mỗi log event có thể đính kèm tên thread để biết thành phần thực thi.
- **Java Flight Recorder (JFR):** tên thread hỗ trợ đọc sự kiện và hoạt động của thread.
- **Metrics:** tên/prefix giúp nhóm số liệu theo worker pool nếu hệ thống instrumentation hỗ trợ.

Một quy ước dễ quản lý:

```text
<service>-<subsystem>-<role>-<number>
orders-payment-worker-1
orders-payment-scheduler-1
orders-index-refresh-2
```

Tránh đưa vào tên:

- Access token, session ID hoặc thông tin xác thực.
- Email, số điện thoại, customer ID hoặc dữ liệu cá nhân.
- URL có query string, SQL hoặc payload.
- Request ID có thể thay đổi liên tục nếu worker được tái sử dụng.

Nếu muốn log biết task nào đang chạy trên worker, hãy gắn task ID vào log context và xóa/khôi phục context sau task. Tên thread nên giữ ổn định theo worker để không làm nhiễu dữ liệu quan sát.

### 10.1. Có nên đổi tên thread trong từng task?

Có thể gọi `Thread.currentThread().setName(...)`, nhưng với thread pool điều này cần kỷ luật:

1. Lưu tên cũ trước khi đổi.
2. Đổi tên chỉ trong phạm vi task nếu thực sự cần.
3. Khôi phục tên cũ trong `finally`.
4. Không đưa thông tin nhạy cảm vào tên.
5. Cân nhắc chi phí và ảnh hưởng tới profiler/monitoring.

Ví dụ:

```java
Runnable task = () -> {
    Thread thread = Thread.currentThread();
    String previousName = thread.getName();

    try {
        thread.setName(previousName + "-job-17");
        process();
    } finally {
        thread.setName(previousName);
    }
};
```

Cách này chỉ là minh họa. Với hệ thống production, log context/tracing thường phù hợp hơn việc thay đổi tên thread theo task. Nếu code không khôi phục tên, task tiếp theo có thể chạy trên worker mang tên của task trước.

## 11. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Gọi `thread.start()` ngay trong `newThread()` | Executor nhận thread đã chạy và không còn kiểm soát đúng lifecycle | Trả về thread mới ở trạng thái chưa start |
| Trả cùng một Thread cho nhiều lần gọi | Thread không thể khởi chạy lại; executor gặp lỗi trạng thái thread | Mỗi lần tạo worker phải trả một Thread mới |
| Dùng `int sequence++` trong factory chia sẻ | Có thể tạo tên trùng khi gọi đồng thời | Dùng `AtomicInteger` hoặc cơ chế cấp số an toàn |
| Mọi pool dùng prefix `worker-` | Khó phân biệt thread dump và log | Dùng prefix theo service/subsystem/role |
| Đặt daemon=true cho task phải hoàn tất | JVM có thể thoát khi công việc chưa xong | Dùng non-daemon và shutdown executor có kiểm soát |
| Dùng thread priority để ưu tiên task | Không bảo đảm thứ tự xử lý nghiệp vụ | Dùng queue/scheduler hoặc worker pool theo chính sách |
| Nghĩ uncaught handler bắt mọi exception từ `submit()` | Exception được lưu trong Future có thể không tới handler | Quan sát `Future.get()`, `afterExecute` hoặc task wrapper |
| Đổi tên worker theo task nhưng không khôi phục | Task sau mang tên task trước | Giữ tên ổn định hoặc khôi phục trong `finally` |
| Factory trả `null` mà không có chính sách | Executor có thể không tạo được worker để xử lý queue | Chỉ từ chối tạo thread có chủ đích và theo dõi hậu quả |
| Dùng ThreadFactory thay cho quản lý shutdown | Worker có thể tiếp tục sống hoặc task bị bỏ dở | Quản lý `ExecutorService` lifecycle riêng |
| Dùng virtual thread rồi giả định tải không giới hạn | Quá tải DB/API hoặc cạn tài nguyên downstream | Admission control, timeout và giới hạn tài nguyên |
| Đưa dữ liệu nhạy cảm vào thread name | Rò rỉ qua log, dump hoặc công cụ giám sát | Chỉ dùng nhãn vai trò ổn định, không dùng dữ liệu người dùng |

## 12. Checklist triển khai

Trước khi đưa ThreadFactory vào một ứng dụng:

1. **Vai trò:** Prefix tên thread có nhận diện được service và pool không?
2. **Tính duy nhất:** Sequence có an toàn khi nhiều thread yêu cầu tạo worker đồng thời không?
3. **Hợp đồng:** Factory có trả thread mới, chưa start và không tái sử dụng thread cũ không?
4. **Daemon:** Công việc có được phép bị dừng khi JVM thoát không?
5. **Priority:** Có lý do cụ thể để đổi priority, hay task priority cần được xử lý ở queue?
6. **Exception:** Task dùng `execute` hay `submit`? Lỗi được quan sát qua handler, Future hay hook nào?
7. **Lifecycle:** Ai shutdown executor, chờ hoàn tất và xử lý interruption?
8. **Queue/rejection:** Queue có giới hạn phù hợp và rejection policy có rõ không?
9. **Observability:** Tên thread có hữu ích trong thread dump, log và JFR không?
10. **Bảo mật:** Tên không chứa token, dữ liệu cá nhân hoặc payload?
11. **Thread model:** Executor dùng platform hay virtual thread? Có chọn đúng API theo JDK mục tiêu?
12. **Kiểm thử:** Có kiểm tra prefix, sequence, cấu hình daemon/priority và hành vi khi factory không tạo được thread không?

## 13. Bài tập tự đánh giá

### Bài 1. Bộ đếm tên thread

Vì sao đoạn sau có thể tạo tên trùng nếu factory được gọi đồng thời?

```java
final class UnsafeFactory implements ThreadFactory {
    private int sequence;

    @Override
    public Thread newThread(Runnable task) {
        return new Thread(task, "worker-" + sequence++);
    }
}
```

**Đáp án:** Phép `sequence++` không atomic. Nhiều lời gọi có thể đọc cùng giá trị trước khi ghi lại, tạo tên trùng hoặc mất lần tăng. Dùng `AtomicInteger.getAndIncrement()`.

### Bài 2. Ai start thread?

Một ThreadFactory tạo thread và gọi `start()` trước khi return. Executor sau đó nhận thread này. Vì sao đây là lỗi thiết kế?

**Đáp án:** Hợp đồng yêu cầu thread mới chưa khởi chạy; executor quản lý việc start và lifecycle worker. Factory tự start sẽ làm executor mất quyền kiểm soát và có thể khiến executor gọi start lần nữa trên thread đã chạy.

### Bài 3. Exception handler

Task ném `IllegalStateException`. Nếu gửi bằng `execute()` và nếu gửi bằng `submit()`, handler có chắc chắn nhận lỗi trong cả hai trường hợp không?

**Đáp án:** Không. Với task qua `execute()`, exception unchecked thoát khỏi worker có thể tới uncaught handler. Với `submit()`, FutureTask thường bắt exception và lưu trong Future; caller cần quan sát `Future.get()` hoặc cơ chế thu thập lỗi khác.

### Bài 4. Thread name hay task name?

Một pool có 4 worker xử lý hàng triệu request. Có nên đặt tên thread thành request ID cho mỗi task không?

**Đáp án:** Không nên làm mặc định. Worker được tái sử dụng, tên thread nên ổn định để nhận diện worker. Dùng log context hoặc tracing để ghi request ID; nếu buộc phải đổi tên, khôi phục tên trong `finally` và tránh dữ liệu nhạy cảm.

### Bài 5. Virtual thread

Một ứng dụng dùng `Thread.ofVirtual().name("request-", 0).factory()`. Factory này tạo một pool virtual thread có kích thước cố định không?

**Đáp án:** Không. Nó là factory tạo virtual thread có tên; số lượng và cách sử dụng do executor quyết định. `newThreadPerTaskExecutor` tạo thread mới cho mỗi task, không tái sử dụng một pool virtual worker cố định.

### Bài 6. Đặt daemon

Một worker xử lý thanh toán quan trọng được đặt `daemon=true` để ứng dụng “dễ thoát”. Rủi ro là gì và nên làm gì?

**Đáp án:** JVM không chờ daemon thread để giữ tiến trình sống; task đang chạy có thể bị dừng khi JVM thoát. Nên dùng lifecycle executor rõ ràng, shutdown có thời hạn, chờ task hoàn tất và xử lý công việc chưa xong theo hợp đồng bền vững.

## 14. Tài liệu tham khảo

- [Java SE 25 API — `java.util.concurrent.ThreadFactory`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadFactory.html): hợp đồng tạo thread mới cho executor.
- [Java SE 25 API — `Executors`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html): các factory method cho executor và thread-per-task executor.
- [Java SE 25 API — `Thread`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): tên thread, daemon, priority, uncaught exception handler và platform/virtual thread builder.
- [Java SE 25 API — `Thread.Builder`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.Builder.html): tạo factory từ builder của platform hoặc virtual thread.
- [Java SE 25 API — `ThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): cách executor sử dụng ThreadFactory, worker lifecycle, queue và rejection policy.
- [Java SE 25 API — `Future`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): lấy kết quả và exception của task được submit.

**Ghi nhớ:** ThreadFactory là điểm mở rộng để **tạo và cấu hình thread**, thường dùng nhất để đặt tên worker nhất quán và hỗ trợ chẩn đoán. Factory phải trả thread mới chưa start; executor sở hữu lifecycle. Hãy dùng bộ đếm an toàn, prefix theo vai trò, chọn daemon/priority có chủ đích và phân biệt lỗi thoát khỏi `execute()` với exception được lưu trong `Future` khi dùng `submit()`.
