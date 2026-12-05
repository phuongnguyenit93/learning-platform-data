# ThreadFactory trong bộ luồng tùy chỉnh

## 1. ThreadFactory giải quyết việc gì?

`ThreadPoolExecutor` quản lý số worker, hàng đợi công việc, thời gian sống của worker và chính sách từ chối tác vụ. Nhưng khi cần tạo một worker thread mới, executor cần biết thread đó được tạo với tên, daemon status, priority và cách xử lý lỗi chưa được bắt như thế nào. Giao diện `java.util.concurrent.ThreadFactory` cung cấp điểm mở rộng cho việc đó.

`ThreadFactory` được giới thiệu cùng hệ API đồng thời từ Java 5 và vẫn được dùng trong Java hiện đại. Một factory tùy chỉnh thường đảm nhiệm:

- Đặt tên thread để log và thread dump dễ nhận diện.
- Chọn daemon hay non-daemon theo vòng đời ứng dụng.
- Thiết lập priority trong giới hạn hợp lý.
- Gắn `UncaughtExceptionHandler` để ghi nhận lỗi thoát khỏi `run()`.
- Thiết lập context class loader khi ứng dụng có yêu cầu rõ ràng.
- Áp dụng quy ước tạo thread thống nhất cho một pool hoặc một nhóm dịch vụ.

Điều cần nhớ: **ThreadFactory tạo worker thread, không tạo một thread mới cho từng task trong một thread pool thông thường**. Một worker thường được tái sử dụng để chạy nhiều tác vụ.

## 2. Hợp đồng của ThreadFactory

Giao diện có một phương thức:

```java
public interface ThreadFactory {
    Thread newThread(Runnable r);
}
```

Phương thức nhận một `Runnable` và trả về thread sẽ chạy nó. Đối với executor, `Runnable` được truyền vào thường là đối tượng worker nội bộ của pool; worker đó tiếp tục lấy và thực thi nhiều task từ hàng đợi.

Một factory đúng cần tuân thủ các điểm sau:

1. Trả về một đối tượng `Thread` mới cho mỗi lần tạo worker.
2. Thread được trả về phải **chưa được start**. Executor chịu trách nhiệm gọi `start()`.
3. Không tự gọi `r.run()` bên trong `newThread()`.
4. Không trả lại một thread đã chạy hoặc một thread đang được dùng cho worker khác.
5. Không trả `null`; nếu không tạo được thread, executor không thể khởi chạy worker tương ứng.

Nếu factory trả về `null`, executor có thể không tạo được worker và task trong queue có thể không được thực thi. Nếu factory tự start thread trước khi trả về, executor có thể gọi `start()` lần nữa và gặp `IllegalThreadStateException`. Nếu dùng lại cùng một đối tượng `Thread`, một thread không thể được start lần thứ hai.

## 3. Dùng factory mặc định

`Executors.defaultThreadFactory()` trả về factory mặc định thường được dùng bởi các phương thức tạo executor trong `Executors`. Factory mặc định tạo các thread:

- Có tên theo dạng `pool-N-thread-M`.
- Không phải daemon.
- Có priority chuẩn `Thread.NORM_PRIORITY`.
- Thuộc thread group tương ứng với factory mặc định.

Ví dụ:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;

public class DefaultFactoryDemo {
    public static void main(String[] args) {
        ThreadFactory factory = Executors.defaultThreadFactory();
        ExecutorService executor = Executors.newFixedThreadPool(2, factory);

        try {
            executor.execute(new Runnable() {
                @Override
                public void run() {
                    System.out.println(Thread.currentThread().getName());
                }
            });
        } finally {
            executor.shutdown();
        }
    }
}
```

Với ứng dụng thông thường, factory mặc định thường đã đủ. Chỉ tạo factory riêng khi có yêu cầu vận hành rõ ràng như quy ước tên thread, daemon policy hoặc handler ghi nhận lỗi.

## 4. Tạo NamedThreadFactory

Một factory phổ biến là factory đặt tên thread theo prefix và số thứ tự. Dùng `AtomicInteger` để cấp số an toàn khi nhiều luồng có thể đồng thời yêu cầu tạo worker.

```java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

public final class NamedThreadFactory implements ThreadFactory {
    private final AtomicInteger sequence = new AtomicInteger(1);
    private final String namePrefix;
    private final boolean daemon;

    public NamedThreadFactory(String namePrefix, boolean daemon) {
        if (namePrefix == null) {
            throw new NullPointerException("namePrefix");
        }
        this.namePrefix = namePrefix;
        this.daemon = daemon;
    }

    @Override
    public Thread newThread(Runnable task) {
        if (task == null) {
            throw new NullPointerException("task");
        }

        Thread thread = new Thread(
                task, namePrefix + sequence.getAndIncrement());
        thread.setDaemon(daemon);
        thread.setPriority(Thread.NORM_PRIORITY);
        return thread;
    }
}
```

Ví dụ:

```java
ThreadFactory factory = new NamedThreadFactory("payment-worker-", false);
Thread thread = factory.newThread(new Runnable() {
    @Override
    public void run() {
        System.out.println("Processing on "
                + Thread.currentThread().getName());
    }
});

// Thread chưa chạy; caller sở hữu việc start trong ví dụ độc lập.
thread.start();
```

Kết quả có tên dạng `payment-worker-1`. Khi dùng factory này trong `ThreadPoolExecutor`, không tự gọi `start()` trên thread do factory trả về; executor sẽ start worker.

### 4.1. Vì sao bộ đếm tên cần an toàn luồng?

Pool có thể cần tạo nhiều worker gần như đồng thời. Nếu dùng `int sequence++` không đồng bộ, hai lần gọi `newThread()` có thể nhận cùng một số. `AtomicInteger.getAndIncrement()` thực hiện cấp số nguyên tử, tránh trùng số do race condition.

Tên thread là công cụ quan sát và chẩn đoán. Nó không phải định danh nghiệp vụ của task; một worker có thể xử lý nhiều task khác nhau trong suốt vòng đời của nó.

## 5. Tùy chỉnh UncaughtExceptionHandler

Thread có thể gắn `Thread.UncaughtExceptionHandler` để xử lý một exception thoát khỏi phương thức `run()` mà không được bắt. Factory là nơi thuận tiện để gắn cùng một handler cho các worker mới.

```java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

public final class LoggingThreadFactory implements ThreadFactory {
    private final AtomicInteger sequence = new AtomicInteger();

    @Override
    public Thread newThread(Runnable task) {
        Thread thread = new Thread(
                task, "report-worker-" + sequence.incrementAndGet());

        thread.setUncaughtExceptionHandler(
                new Thread.UncaughtExceptionHandler() {
                    @Override
                    public void uncaughtException(Thread failed, Throwable error) {
                        System.err.println("Uncaught in "
                                + failed.getName() + ": " + error);
                    }
                });

        return thread;
    }
}
```

Handler này chỉ xử lý lỗi thực sự thoát khỏi `run()` của thread. Cần phân biệt cách gửi task:

| Cách gửi | Cách exception thường được xử lý |
| --- | --- |
| `executor.execute(runnable)` | Nếu `run()` ném unchecked exception và không tự bắt, exception có thể thoát khỏi worker; uncaught exception handler của thread được gọi |
| `executor.submit(runnable)` | Executor thường bọc task trong `FutureTask`; exception được lưu trong Future, nên thường không thoát khỏi `run()` của worker |
| `executor.submit(callable)` | Exception của Callable được lưu trong Future; caller nhận qua `Future.get()` dưới dạng `ExecutionException` |

Vì vậy, **gắn UncaughtExceptionHandler không phải cách ghi log đầy đủ mọi lỗi của task submit**. Với task được gửi qua `submit()`, hãy giữ Future và quan sát `get()`, hoặc triển khai chính sách giám sát phù hợp trong tầng executor.

Ví dụ với `submit()`:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

ExecutorService executor = Executors.newSingleThreadExecutor(
        new LoggingThreadFactory());

try {
    Future<?> future = executor.submit(new Runnable() {
        @Override
        public void run() {
            throw new IllegalStateException("report failed");
        }
    });

    try {
        future.get();
    } catch (ExecutionException ex) {
        System.err.println("Task failed: " + ex.getCause());
    }
} finally {
    executor.shutdown();
}
```

Đây là các câu lệnh minh họa đặt trong một phương thức có xử lý `InterruptedException` hoặc khai báo `throws InterruptedException`. Nếu không gọi `get()` hay quan sát Future bằng cách khác, exception đã lưu trong Future có thể không được tầng ứng dụng ghi nhận.

## 6. Kết hợp ThreadFactory với ThreadPoolExecutor

Constructor của `ThreadPoolExecutor` cho phép truyền factory cùng các thông số pool:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public class CustomPoolDemo {
    public static void main(String[] args) {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                2,                              // corePoolSize
                4,                              // maximumPoolSize
                60L, TimeUnit.SECONDS,          // keepAliveTime
                new ArrayBlockingQueue<Runnable>(100),
                new NamedThreadFactory("invoice-worker-", false),
                new ThreadPoolExecutor.AbortPolicy());

        try {
            executor.execute(new Runnable() {
                @Override
                public void run() {
                    System.out.println("Handled by "
                            + Thread.currentThread().getName());
                }
            });
        } finally {
            executor.shutdown();
        }
    }
}
```

Factory ở vị trí tham số thứ sáu chịu trách nhiệm tạo thread khi pool cần worker mới. Các tham số khác vẫn quyết định số worker, hàng đợi, thời gian nhàn rỗi và chính sách từ chối. **ThreadFactory không quyết định dung lượng queue, số task được nhận hoặc cách backpressure hoạt động.**

### 6.1. Factory được gọi khi nào?

`ThreadPoolExecutor` không nhất thiết tạo đủ mọi worker ngay khi constructor chạy. Worker có thể được tạo khi:

- Có task được gửi và số worker đang chạy thấp hơn `corePoolSize`.
- Queue đã nhận task nhưng pool cần tạo worker đầu tiên để xử lý queue.
- Một worker kết thúc bất thường và pool cần thay thế để tiếp tục xử lý công việc còn lại.
- Ứng dụng chủ động gọi `prestartCoreThread()` hoặc `prestartAllCoreThreads()`.

Do đó, `newThread()` thường không được gọi cho từng task. Một worker thread có thể chạy nhiều `Runnable` liên tiếp.

### 6.2. Không làm công việc nặng trong newThread()

`newThread()` nằm trên đường tạo worker. Tránh thực hiện I/O, gọi mạng, chờ khóa dài, khởi tạo hệ thống nặng hoặc chờ một dịch vụ bên ngoài trong phương thức này. Factory nên tạo và cấu hình thread nhanh chóng; nếu khởi tạo tài nguyên nghiệp vụ cần thời gian, hãy thực hiện trong task hoặc một lifecycle riêng có quản lý lỗi.

## 7. Daemon thread và vòng đời ứng dụng

Thread daemon là thread nền không ngăn JVM kết thúc khi chỉ còn daemon thread. Khi tất cả non-daemon thread kết thúc, JVM có thể thoát dù daemon thread còn đang chạy. Vì vậy:

- Dùng non-daemon cho công việc cần được hoàn tất hoặc dọn dẹp có kiểm soát trước khi ứng dụng thoát.
- Chỉ dùng daemon cho công việc nền có thể bị bỏ dở khi JVM kết thúc.
- Không dựa vào `finally` của daemon thread để bảo đảm ghi dữ liệu hoặc đóng tài nguyên khi JVM thoát.
- Luôn có quy trình shutdown rõ ràng cho executor sở hữu worker non-daemon.

`Executors.defaultThreadFactory()` tạo worker non-daemon. Nếu tự đặt daemon thành `true`, phải hiểu rằng JVM không đợi các worker đó hoàn tất chỉ vì chúng còn chạy.

Ví dụ cấu hình daemon:

```java
ThreadFactory backgroundFactory =
        new NamedThreadFactory("metrics-background-", true);

ThreadPoolExecutor backgroundPool = new ThreadPoolExecutor(
        1, 1, 0L, TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<Runnable>(50),
        backgroundFactory);
```

Đây chỉ phù hợp nếu tác vụ đo lường có thể bị bỏ dở theo chính sách ứng dụng. Không áp dụng daemon cho giao dịch thanh toán, ghi dữ liệu quan trọng hoặc tác vụ cần bảo đảm hoàn tất.

## 8. Priority và các thuộc tính thread

`ThreadFactory` có thể đặt priority, nhưng priority chỉ là gợi ý lập lịch phụ thuộc JVM và hệ điều hành. Không dùng priority để bảo đảm thứ tự xử lý, fairness hoặc SLA.

Trong phần lớn thread pool ứng dụng:

- Giữ `Thread.NORM_PRIORITY` trừ khi có lý do đo lường rõ ràng.
- Không đặt priority tối đa để “làm task quan trọng chạy trước”; dùng hàng đợi ưu tiên hoặc tách pool theo lớp công việc nếu cần chính sách ưu tiên.
- Không dựa vào priority để thay thế đồng bộ hoặc giới hạn tài nguyên.

Factory cũng có thể thiết lập context class loader. Thread mới thường kế thừa context class loader, daemon status, priority và một số ngữ cảnh từ thread tạo ra nó. Với pool tái sử dụng worker, ngữ cảnh được kế thừa khi worker được tạo **không tự cập nhật theo từng task**.

Trong ứng dụng plugin, container hoặc máy chủ ứng dụng, context class loader cần được đặt theo hợp đồng của nền tảng. Nếu cần context riêng theo từng request/task, hãy bọc task để thiết lập và khôi phục context trong `try/finally`; không kỳ vọng ThreadFactory xử lý riêng từng task.

`InheritableThreadLocal` cũng có thể được kế thừa lúc worker thread được tạo. Vì worker được tái sử dụng, giá trị kế thừa không tự thay đổi theo thread gửi từng task. Không dùng cơ chế kế thừa này như một giải pháp truyền request context tổng quát cho thread pool.

## 9. Giới hạn và lỗi thường gặp

| Lỗi hoặc giả định | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Trả về `null` từ `newThread()` | Executor không tạo được worker; task có thể không tiến triển | Luôn trả thread hợp lệ hoặc báo lỗi tạo thread rõ ràng |
| Gọi `thread.start()` bên trong factory | Executor có thể start lần nữa và ném `IllegalThreadStateException` | Trả thread ở trạng thái NEW |
| Trả lại cùng một Thread cho nhiều lần gọi | Thread không thể được start lại; worker mới không khởi chạy | Tạo Thread mới mỗi lần |
| Gọi `r.run()` thay vì tạo Thread | Task chạy ngay trên luồng gọi factory, phá vỡ mô hình worker | Đưa `r` vào constructor Thread |
| Nghĩ factory được gọi cho mỗi task | Sai giả định về số lượng thread và vòng đời | Factory được gọi khi pool cần worker |
| Đặt daemon cho mọi pool | JVM có thể thoát khi công việc quan trọng còn chạy | Chọn daemon theo vòng đời và shutdown policy |
| Nghĩ UncaughtExceptionHandler bắt lỗi từ mọi submit | Exception của FutureTask thường được giữ trong Future | Quan sát Future hoặc thiết kế hook giám sát |
| Dùng priority để sắp thứ tự nghiệp vụ | Không có bảo đảm thứ tự mong muốn | Dùng queue/pool và chính sách điều phối phù hợp |
| Kế thừa request context từ thread tạo worker | Worker tái sử dụng có thể giữ context cũ | Truyền context rõ ràng và khôi phục sau task |
| Thực hiện I/O trong newThread() | Làm chậm quá trình tạo worker, có thể gây nghẽn submit | Giữ factory nhanh và ít side effect |

## 10. Lưu ý khi dùng ThreadFactory trong Java hiện đại

`ThreadFactory` vẫn là giao diện hữu ích cho các executor dùng platform thread, đặc biệt khi cần đặt tên, daemon policy và handler thống nhất. Tuy nhiên, Java hiện đại còn có virtual thread từ Java 21:

- Có thể tạo virtual thread factory bằng `Thread.ofVirtual().factory()`.
- Có thể dùng `Executors.newThreadPerTaskExecutor(ThreadFactory)` để tạo executor chạy mỗi task trên một thread được factory cung cấp.
- Với nhiều workload blocking, virtual thread thường được dùng theo mô hình một thread cho mỗi task thay vì gom virtual thread vào một pool cố định để tái sử dụng.

Đây là lựa chọn kiến trúc khác với `ThreadPoolExecutor` quản lý một số lượng platform worker cố định. Khi sử dụng virtual thread, cần đọc đúng hợp đồng API của executor và factory; không mang nguyên các giả định về daemon, priority hoặc pool sizing của platform thread sang mọi loại thread.

Đối với bài toán cần `ThreadPoolExecutor` và platform worker, custom `ThreadFactory` vẫn là điểm cấu hình phù hợp. Nếu chỉ cần tên thread hoặc handler cơ bản, hãy giữ factory đơn giản; nếu cần truyền context theo task, hãy triển khai ở lớp bọc task thay vì nhồi toàn bộ logic vào factory.

## 11. Ví dụ tổng hợp: pool có tên thread và ghi nhận lỗi

Ví dụ sau dùng factory tùy chỉnh, hàng đợi giới hạn và chính sách từ chối rõ ràng:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class ReportingPool {
    static final class ReportingThreadFactory implements ThreadFactory {
        private final AtomicInteger sequence = new AtomicInteger(1);

        @Override
        public Thread newThread(Runnable task) {
            Thread thread = new Thread(
                    task, "reporting-" + sequence.getAndIncrement());
            thread.setDaemon(false);
            thread.setPriority(Thread.NORM_PRIORITY);
            thread.setUncaughtExceptionHandler(
                    new Thread.UncaughtExceptionHandler() {
                        @Override
                        public void uncaughtException(
                                Thread failed, Throwable error) {
                            System.err.println("Worker terminated: "
                                    + failed.getName() + ", cause=" + error);
                        }
                    });
            return thread;
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                2,
                4,
                30L,
                TimeUnit.SECONDS,
                new ArrayBlockingQueue<Runnable>(100),
                new ReportingThreadFactory(),
                new ThreadPoolExecutor.AbortPolicy());

        try {
            executor.execute(new Runnable() {
                @Override
                public void run() {
                    System.out.println("Running on "
                            + Thread.currentThread().getName());
                }
            });
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
```

Trong ví dụ:

- Mỗi worker có tên `reporting-N`.
- Worker là non-daemon để vòng đời ứng dụng phải quản lý shutdown rõ ràng.
- Priority giữ ở mức chuẩn.
- Uncaught handler ghi nhận exception thoát khỏi `run()` của worker.
- Queue có giới hạn để tránh tích lũy công việc vô hạn.
- `AbortPolicy` báo từ chối bằng `RejectedExecutionException` khi pool không thể nhận task theo cấu hình.

Nếu đổi `execute()` thành `submit()`, exception của tác vụ thường được giữ trong Future. Khi đó cần giữ Future và gọi `get()` để quan sát lỗi; handler không tự nhận tất cả lỗi nghiệp vụ.

## 12. Bài tập tự kiểm tra

1. Viết một `ThreadFactory` đặt tên `search-worker-1`, `search-worker-2`, ... bằng `AtomicInteger`. Giải thích vì sao không nên dùng `int++` không đồng bộ.
2. Dùng factory đó với `ThreadPoolExecutor`. Gửi nhiều task và quan sát một worker xử lý nhiều task khác nhau.
3. Tạo một task ném `RuntimeException`, chạy bằng `execute()`, rồi chạy bằng `submit()`. So sánh hành vi của `UncaughtExceptionHandler` và `Future.get()`.
4. Thử factory trả `null` và giải thích vì sao executor không tạo được worker để xử lý queue.
5. Thử gọi `start()` trước khi trả thread từ factory. Quan sát vì sao executor không thể khởi động cùng thread lần thứ hai.
6. So sánh daemon và non-daemon. Vì sao tác vụ ghi dữ liệu quan trọng không nên phụ thuộc vào daemon thread?
7. Một ứng dụng cần truyền request ID theo từng task. Vì sao chỉ thiết lập `InheritableThreadLocal` trong ThreadFactory không đủ khi worker được tái sử dụng?
8. Nêu trường hợp nên dùng virtual-thread-per-task executor thay cho pool platform thread cố định; giải thích vai trò của ThreadFactory trong lựa chọn đó.

## 13. Nguyên tắc áp dụng

- Dùng `Executors.defaultThreadFactory()` khi không có yêu cầu cấu hình riêng.
- Dùng custom factory để chuẩn hóa tên, daemon status, priority hợp lý và uncaught exception handler.
- Trả về một Thread mới, chưa start; để executor quản lý việc start và vòng đời worker.
- Giữ `newThread()` nhanh, không thực hiện công việc nghiệp vụ hoặc I/O dài.
- Phân biệt exception thoát khỏi worker với exception được giữ trong Future khi dùng `submit()`.
- Không xem daemon, priority hoặc tên thread là cơ chế đồng bộ hay chính sách ưu tiên task.
- Truyền request context theo task một cách tường minh, không dựa vào ngữ cảnh kế thừa khi worker được tạo.
- Quản lý shutdown của executor theo quyền sở hữu vòng đời; ThreadFactory không thay thế quy trình dừng pool.

`ThreadFactory` là một điểm mở rộng nhỏ nhưng có ảnh hưởng trực tiếp đến khả năng quan sát và vận hành thread pool. Một factory đơn giản, tuân thủ hợp đồng tạo thread và thống nhất chính sách vòng đời sẽ giúp worker dễ theo dõi, lỗi dễ chẩn đoán và cấu hình pool dễ bảo trì.

## Tài liệu tham khảo

- [Java SE 25 API – ThreadFactory](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadFactory.html) — hợp đồng tạo thread mới cho executor.
- [Java SE 25 API – ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html) — constructor nhận ThreadFactory, quản lý worker và chính sách từ chối.
- [Java SE 25 API – Executors.defaultThreadFactory()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html#defaultThreadFactory()) — cấu hình factory mặc định.
- [Java SE 25 API – Thread.UncaughtExceptionHandler](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.UncaughtExceptionHandler.html) — xử lý exception không được bắt khi thread kết thúc.
- [Java SE 25 API – Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html) — daemon, priority, context class loader và virtual thread.
- [Java SE 25 API – Executors.newThreadPerTaskExecutor(ThreadFactory)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html#newThreadPerTaskExecutor(java.util.concurrent.ThreadFactory)) — executor tạo thread riêng cho từng task.
