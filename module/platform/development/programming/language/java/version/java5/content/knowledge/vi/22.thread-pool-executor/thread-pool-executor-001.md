# Các thành phần của bộ luồng thực thi

## 1. ThreadPoolExecutor gồm những gì?

`ThreadPoolExecutor` là implementation phổ biến của `ExecutorService`, được đưa vào Java 5 trong `java.util.concurrent`. Nó quản lý một nhóm worker thread để thực thi nhiều tác vụ, thay vì tạo một thread mới cho mỗi lần gửi công việc.

Một thread pool được cấu thành từ các thành phần phối hợp với nhau:

- **Core pool size:** số worker lõi mà pool duy trì theo chính sách.
- **Maximum pool size:** giới hạn trên của số worker.
- **Keep-alive time:** thời gian worker dư có thể chờ task mới trước khi bị loại bỏ.
- **Work queue:** nơi lưu task đang chờ worker xử lý.
- **Thread factory:** cách tạo worker thread.
- **Rejected execution handler:** cách xử lý task khi pool không thể tiếp nhận thêm.
- **Lifecycle và hooks:** cách đóng pool, chờ kết thúc và tùy biến các điểm trước/sau khi chạy task.

Có thể hình dung:

```text
Caller
  |
  | execute(task)
  v
ThreadPoolExecutor
  |
  +--> Worker threads ------> chạy task
  |
  +--> Work queue ----------> giữ task đang chờ
  |
  +--> ThreadFactory -------> tạo worker mới
  |
  +--> Rejection handler ---> xử lý task bị từ chối
```

Hiểu các thành phần này giúp cấu hình pool phù hợp với tải, tránh tạo quá nhiều thread, tránh hàng đợi tăng không kiểm soát và xác định rõ hành vi khi hệ thống quá tải.

## 2. Constructor và các tham số cốt lõi

Constructor đầy đủ thường dùng:

```java
ThreadPoolExecutor(
    int corePoolSize,
    int maximumPoolSize,
    long keepAliveTime,
    TimeUnit unit,
    BlockingQueue<Runnable> workQueue,
    ThreadFactory threadFactory,
    RejectedExecutionHandler handler
)
```

Mỗi tham số điều khiển một khía cạnh khác nhau:

| Tham số | Ý nghĩa |
| --- | --- |
| `corePoolSize` | Số worker lõi |
| `maximumPoolSize` | Số worker tối đa |
| `keepAliveTime` | Thời gian chờ của worker dư |
| `unit` | Đơn vị của keep-alive time |
| `workQueue` | Hàng đợi task chờ xử lý |
| `threadFactory` | Tạo thread cho worker |
| `handler` | Xử lý task bị từ chối |

Constructor yêu cầu các giá trị hợp lệ, ví dụ `corePoolSize >= 0`, `maximumPoolSize > 0`, `maximumPoolSize >= corePoolSize`, `keepAliveTime >= 0`, và các đối tượng queue, factory, handler không được null. Cấu hình sai có thể khiến constructor ném `IllegalArgumentException` hoặc `NullPointerException`.

Có constructor overload ngắn hơn bỏ qua `ThreadFactory` và handler; khi đó executor dùng factory mặc định và chính sách từ chối mặc định.

## 3. corePoolSize: số worker lõi

`corePoolSize` xác định số worker mà executor ưu tiên duy trì. Khi task mới đến và số worker đang chạy thấp hơn core size, executor thường tạo worker mới để chạy task đó, ngay cả khi work queue có thể nhận task.

Ví dụ cấu hình:

```java
int corePoolSize = 3;
int maximumPoolSize = 8;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        corePoolSize,
        maximumPoolSize,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<Runnable>(50)
);
```

Với cấu hình trên, pool sẽ tạo worker khi số worker hiện tại nhỏ hơn 3 và có task cần thực thi. Sau khi đạt 3 worker, task mới thường được đưa vào queue nếu queue còn chỗ.

Core size không có nghĩa là luôn có đúng số thread đó ngay khi constructor chạy. Mặc định, core worker được tạo khi có task đến; có thể yêu cầu tạo sẵn bằng `prestartCoreThread()` hoặc `prestartAllCoreThreads()`.

### 3.1. Khởi tạo worker lõi trước khi có task

```java
executor.prestartCoreThread();      // Khởi động tối đa một core worker nếu cần
executor.prestartAllCoreThreads();  // Khởi động tất cả core worker còn thiếu
```

Các phương thức này hữu ích khi muốn giảm độ trễ khởi động của task đầu tiên. Không nhất thiết phải prestart nếu ứng dụng muốn pool chỉ tiêu thụ tài nguyên khi thực sự có việc.

### 3.2. Cho phép core worker timeout

Mặc định, worker lõi không bị loại bỏ chỉ vì rảnh quá thời gian keep-alive. Có thể bật:

```java
executor.setKeepAliveTime(30, TimeUnit.SECONDS);
executor.allowCoreThreadTimeOut(true);
```

Khi bật, core worker cũng có thể kết thúc nếu rảnh đủ lâu; keep-alive time phải lớn hơn 0. Tính năng này hữu ích cho pool ít hoạt động theo chu kỳ, giúp giảm tài nguyên nhàn rỗi.

## 4. maximumPoolSize: giới hạn số worker

`maximumPoolSize` là số worker tối đa executor có thể duy trì. Tuy nhiên, nó **không có nghĩa pool sẽ luôn tăng đến con số này** khi task đến.

Với một work queue có khả năng lưu task, thứ tự xử lý của `execute` về cơ bản là:

1. Nếu worker count nhỏ hơn core size, cố tạo worker mới chạy task.
2. Nếu đã đạt core size, thử đưa task vào queue.
3. Nếu queue không nhận được task, thử tạo worker mới cho đến maximum size.
4. Nếu không thể thêm worker, từ chối task theo rejection handler.

Vì vậy, maximum size chỉ phát huy khi queue không thể nhận task. Nếu dùng hàng đợi không giới hạn, pool thường không tăng quá core size chỉ vì backlog tăng.

Ví dụ:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        2,                       // core
        6,                       // maximum
        20, TimeUnit.SECONDS,
        new ArrayBlockingQueue<Runnable>(3)
);
```

Khi hai worker đang bận:

- Ba task tiếp theo có thể nằm trong queue.
- Khi queue đầy và task mới đến, pool có thể tạo thêm worker thứ ba đến thứ sáu.
- Khi đã có sáu worker và queue vẫn đầy, task tiếp theo bị từ chối.

Đây là mô hình **workers + bounded queue + rejection**. Số worker và dung lượng queue cần được chọn cùng nhau; chỉ tăng maximum size không bảo đảm hệ thống xử lý nhanh hơn nếu CPU hoặc dịch vụ downstream đã bão hòa.

## 5. keepAliveTime và TimeUnit

`keepAliveTime` quy định thời gian một worker vượt core size có thể chờ task mới trước khi kết thúc do nhàn rỗi. Tham số `unit` cho biết đơn vị thời gian:

```java
new ThreadPoolExecutor(
        2,
        10,
        45,
        TimeUnit.SECONDS,
        new LinkedBlockingQueue<Runnable>(100)
);
```

Ở đây worker dư có thể chờ 45 giây trước khi bị loại bỏ nếu không có task mới và pool vẫn cần giảm về mức core.

Các điểm cần nhớ:

- Mặc định, keep-alive áp dụng cho worker vượt core size.
- Nếu bật `allowCoreThreadTimeOut(true)`, nó cũng áp dụng cho worker lõi.
- Thay đổi thời gian bằng `setKeepAliveTime(...)` khi pool đang chạy sẽ ảnh hưởng chính sách chờ worker.
- `keepAliveTime` không phải timeout của task; task đang chạy lâu không bị tự dừng chỉ vì vượt thời gian này.

## 6. Work queue: nơi giữ task đang chờ

Work queue có ảnh hưởng lớn đến cách pool mở rộng, độ trễ và khả năng kiểm soát tải. `ThreadPoolExecutor` nhận một `BlockingQueue<Runnable>`.

Ba chiến lược thường gặp:

| Chiến lược | Queue điển hình | Đặc điểm |
| --- | --- | --- |
| Direct handoff | `SynchronousQueue` | Không lưu task; cần worker nhận ngay hoặc tạo worker |
| Unbounded queue | `LinkedBlockingQueue` không giới hạn dung lượng | Có thể tích lũy backlog lớn; maximum pool size thường ít tác dụng |
| Bounded queue | `ArrayBlockingQueue` hoặc `LinkedBlockingQueue(capacity)` | Giới hạn backlog; khi đầy, pool tăng worker hoặc từ chối task |

### 6.1. SynchronousQueue: chuyển giao trực tiếp

`SynchronousQueue` không có sức chứa lưu trữ thông thường. Một lần `offer` chỉ thành công khi có consumer sẵn sàng nhận; nếu không, ThreadPoolExecutor có thể tạo thêm worker (trong giới hạn maximum) hoặc từ chối.

```java
BlockingQueue<Runnable> handoff = new SynchronousQueue<Runnable>();
```

Chiến lược này phù hợp khi muốn chuyển task trực tiếp cho worker và có thể mở rộng worker theo nhu cầu trong giới hạn cấu hình. Nếu maximum quá cao hoặc không có giới hạn phù hợp, tải đột biến có thể tạo rất nhiều thread.

### 6.2. Unbounded queue: dễ tích lũy backlog

```java
BlockingQueue<Runnable> queue = new LinkedBlockingQueue<Runnable>();
```

Nếu không truyền capacity, `LinkedBlockingQueue` có dung lượng lý thuyết rất lớn. Khi core worker bận, task mới có thể tiếp tục xếp hàng thay vì khiến pool tạo worker đến maximum size.

Hệ quả:

- `maximumPoolSize` gần như không điều khiển việc mở rộng trong cấu hình này.
- Backlog có thể tăng nhanh khi tốc độ gửi vượt tốc độ xử lý.
- Bộ nhớ có thể tăng theo số task chờ.
- Độ trễ từ lúc gửi đến lúc bắt đầu chạy có thể tăng đáng kể.

Không chọn queue không giới hạn chỉ vì muốn tránh `RejectedExecutionException`; việc trì hoãn từ chối có thể biến quá tải thành backlog và cạn bộ nhớ.

### 6.3. Bounded queue: giới hạn số task chờ

```java
BlockingQueue<Runnable> queue =
        new ArrayBlockingQueue<Runnable>(200);
```

Queue có capacity 200 chỉ nhận tối đa 200 task đang chờ. Khi đầy, executor có cơ hội tăng worker vượt core đến maximum. Nếu đã hết worker capacity, rejection handler được gọi.

Bounded queue giúp xác định rõ giới hạn backlog, nhưng capacity không tự tạo ra backpressure nếu rejection policy chỉ bỏ task hoặc ném lỗi mà caller không xử lý.

## 7. ThreadFactory: kiểm soát cách tạo worker

`ThreadFactory` là interface dùng để tạo thread mới. ThreadPoolExecutor gọi factory khi cần worker. Factory mặc định tạo thread với cấu hình cơ bản; ứng dụng có thể cung cấp factory riêng để đặt tên, nhóm, daemon status hoặc xử lý ngoại lệ uncaught theo chính sách.

Ví dụ đặt tên worker:

```java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

final class NamedThreadFactory implements ThreadFactory {
    private final AtomicInteger sequence = new AtomicInteger();
    private final String prefix;

    NamedThreadFactory(String prefix) {
        this.prefix = prefix;
    }

    @Override
    public Thread newThread(Runnable task) {
        return new Thread(task, prefix + "-" + sequence.incrementAndGet());
    }
}
```

Dùng factory:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        2, 4,
        30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<Runnable>(50),
        new NamedThreadFactory("report-worker"),
        new ThreadPoolExecutor.AbortPolicy()
);
```

Tên thread có ý nghĩa trong log, thread dump và công cụ quan sát hệ thống. Khi có nhiều pool, prefix riêng giúp xác định worker thuộc thành phần nào.

Lưu ý:

- ThreadFactory nên trả về thread mới phù hợp với task, không dùng lại cùng một Thread cho nhiều worker.
- Nếu factory trả về `null`, executor không thể tạo worker theo yêu cầu; task có thể không được thực thi như mong đợi.
- Chỉ đặt daemon status khi hiểu tác động tới vòng đời ứng dụng. Daemon thread không giữ JVM sống khi các non-daemon thread đã kết thúc, vì vậy task chưa xong có thể bị bỏ dở khi JVM thoát.
- Tránh đặt priority cao tùy tiện; thread priority không phải cơ chế lập lịch đảm bảo thứ tự nghiệp vụ.

## 8. RejectedExecutionHandler: xử lý khi không nhận thêm task

Khi executor đã shutdown hoặc không thể tiếp nhận task mới do giới hạn worker và queue, nó gọi `RejectedExecutionHandler`.

Bốn policy có sẵn:

| Policy | Hành vi |
| --- | --- |
| `AbortPolicy` | Ném `RejectedExecutionException`; đây là mặc định |
| `CallerRunsPolicy` | Nếu executor chưa shutdown, chạy task trên luồng gọi |
| `DiscardPolicy` | Bỏ task mới, không báo lỗi |
| `DiscardOldestPolicy` | Bỏ task đầu queue rồi thử gửi lại task mới |

Ví dụ policy tùy chỉnh:

```java
RejectedExecutionHandler handler =
        new RejectedExecutionHandler() {
            @Override
            public void rejectedExecution(
                    Runnable task,
                    ThreadPoolExecutor executor) {
                System.err.println("Rejected: " + task);
                throw new RejectedExecutionException("Pool is full");
            }
        };
```

Chính sách cần dựa vào ý nghĩa nghiệp vụ:

- Task thanh toán hoặc ghi nhận dữ liệu quan trọng thường không được phép âm thầm mất; cần báo lỗi, retry có giới hạn hoặc lưu vào hệ thống bền vững.
- Task cập nhật có thể thay thế hoặc dữ liệu telemetry có thể chấp nhận mất có thể cân nhắc policy bỏ task, nhưng phải ghi rõ trong hợp đồng.
- `CallerRunsPolicy` tạo một dạng backpressure vì caller phải tự chạy task; nhưng nó làm thay đổi độ trễ của luồng gửi và có thể gây vấn đề nếu caller đang giữ lock.
- Khi executor đã shutdown, `CallerRunsPolicy` không chạy task; nó bỏ qua task theo hành vi của policy. Vì vậy không dựa vào policy này để bảo đảm mọi task luôn được chạy.

## 9. Thuật toán execute: queue quyết định lúc nào pool tăng worker

Để cấu hình đúng, cần hiểu tương tác giữa core, queue và maximum. Quy trình khái quát của `execute(command)`:

```text
Task mới đến
    |
    v
workerCount < corePoolSize?
    | Có
    v
Tạo worker chạy task đầu tiên
    |
    +------------------------------> Kết thúc nhánh
    |
    Không
    v
Thử offer task vào workQueue
    |
    +-- Thành công --> Kiểm tra trạng thái pool và bảo đảm có worker
    |
    +-- Thất bại
          |
          v
      workerCount < maximumPoolSize?
          | Có
          v
      Tạo worker chạy task
          |
          Không
          v
      RejectedExecutionHandler
```

Sơ đồ là mô hình khái niệm. Implementation thực tế còn kiểm tra trạng thái shutdown và race giữa thao tác đưa vào queue với quá trình đóng pool; nếu task được queue sau khi pool đã shutdown, executor có thể gỡ task và từ chối.

Điều quan trọng nhất: **queue không chỉ là nơi chờ**; loại queue và capacity quyết định pool ưu tiên xếp hàng hay tạo worker mới.

Ví dụ:

| Cấu hình | Khi core worker bận và có task mới |
| --- | --- |
| `LinkedBlockingQueue()` | Thường queue nhận task; pool ít khi tăng quá core |
| `ArrayBlockingQueue(10)` | Queue nhận tối đa 10 task; sau đó pool có thể tăng worker đến maximum |
| `SynchronousQueue()` | Không giữ task; cần worker nhận trực tiếp hoặc tạo worker mới |

## 10. Hook methods: mở rộng hành vi worker

`ThreadPoolExecutor` cung cấp các hook để subclass tùy biến:

- `beforeExecute(Thread t, Runnable r)`: chạy trước mỗi task trên worker.
- `afterExecute(Runnable r, Throwable t)`: chạy sau mỗi task.
- `terminated()`: chạy khi executor đã kết thúc hoàn toàn.

Ví dụ đo thời gian task:

```java
import java.util.concurrent.*;

class MeasuringExecutor extends ThreadPoolExecutor {
    private final ThreadLocal<Long> startTime = new ThreadLocal<Long>();

    MeasuringExecutor() {
        super(
            2, 4,
            30, TimeUnit.SECONDS,
            new ArrayBlockingQueue<Runnable>(100)
        );
    }

    @Override
    protected void beforeExecute(Thread thread, Runnable task) {
        super.beforeExecute(thread, task);
        startTime.set(System.nanoTime());
    }

    @Override
    protected void afterExecute(Runnable task, Throwable error) {
        try {
            long elapsed = System.nanoTime() - startTime.get();
            System.out.println("Task took " + elapsed + " ns");
        } finally {
            startTime.remove();
            super.afterExecute(task, error);
        }
    }

    @Override
    protected void terminated() {
        try {
            System.out.println("Executor terminated");
        } finally {
            super.terminated();
        }
    }
}
```

Đây là ví dụ minh họa hook, không phải hệ thống metrics hoàn chỉnh. Cần xử lý trường hợp task lỗi và dọn ThreadLocal trong mọi đường thực thi. Với task gửi bằng `submit`, ngoại lệ thường được lưu trong FutureTask nên tham số `Throwable` của `afterExecute` có thể là `null`; muốn quan sát lỗi đó cần kiểm tra FutureTask theo cách an toàn.

Không ném ngoại lệ tùy tiện từ hook vì có thể ảnh hưởng worker và các task tiếp theo. Hook nên ngắn, không block lâu và không thực hiện I/O nặng trên worker.

## 11. Theo dõi trạng thái và metrics

`ThreadPoolExecutor` cung cấp các phương thức quan sát:

| Phương thức | Thông tin |
| --- | --- |
| `getPoolSize()` | Số worker hiện tại theo trạng thái pool |
| `getActiveCount()` | Ước lượng số worker đang thực thi task |
| `getCorePoolSize()` | Core size hiện tại |
| `getMaximumPoolSize()` | Maximum size hiện tại |
| `getLargestPoolSize()` | Số worker lớn nhất từng đạt |
| `getTaskCount()` | Ước lượng tổng task đã được lên lịch thực thi |
| `getCompletedTaskCount()` | Ước lượng task đã hoàn tất |
| `getQueue().size()` | Số task đang chờ trong queue |

Các số liệu này chủ yếu phục vụ giám sát và chẩn đoán. Một số là **ước lượng** hoặc có thể thay đổi ngay sau khi đọc; không dùng chúng như cơ chế đồng bộ hay điều kiện đúng/sai tuyệt đối.

Nên quan sát cùng nhau:

- Số worker active và tổng worker.
- Độ dài queue và xu hướng tăng backlog.
- Số task hoàn tất, thời gian chờ trước khi chạy và thời gian xử lý.
- Số task bị từ chối.
- Tỷ lệ lỗi và timeout.
- Mức sử dụng CPU, bộ nhớ và tài nguyên downstream.

Chỉ nhìn `getActiveCount()` không đủ để kết luận pool quá tải. Một pool có active count thấp nhưng queue tăng liên tục có thể đang bị nghẽn ở cách cấu hình hoặc worker không lấy được task.

## 12. Ví dụ cấu hình một pool có giới hạn

Ví dụ sau kết hợp core/max, queue hữu hạn, thread factory đặt tên và rejection policy:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public class ConfiguredPoolDemo {
    static final class NamedFactory implements ThreadFactory {
        private final AtomicInteger sequence = new AtomicInteger();

        @Override
        public Thread newThread(Runnable task) {
            return new Thread(
                    task,
                    "invoice-worker-" + sequence.incrementAndGet()
            );
        }
    }

    public static void main(String[] args) {
        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                2,
                5,
                30,
                TimeUnit.SECONDS,
                new ArrayBlockingQueue<Runnable>(20),
                new NamedFactory(),
                new ThreadPoolExecutor.AbortPolicy()
        );

        try {
            for (int i = 1; i <= 10; i++) {
                final int id = i;
                executor.execute(new Runnable() {
                    @Override
                    public void run() {
                        System.out.println(
                                Thread.currentThread().getName()
                                + " processing invoice-" + id
                        );
                    }
                });
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

Cấu hình:

- Duy trì tối thiểu theo chính sách 2 worker lõi.
- Cho phép mở rộng tối đa 5 worker nếu queue đầy.
- Lưu tối đa 20 task chờ trong queue.
- Worker được đặt tên theo prefix `invoice-worker`.
- Khi pool không thể nhận thêm task, `AbortPolicy` báo `RejectedExecutionException`.

Ví dụ gửi 10 task có thể chưa làm queue đầy; do đó không nhất thiết tạo đủ 5 worker. Số worker thực tế phụ thuộc tốc độ gửi, tốc độ xử lý và trạng thái queue tại từng thời điểm.

## 13. Chọn cấu hình theo loại tải

Không có bộ giá trị core/max/queue phù hợp mọi hệ thống. Hãy bắt đầu từ loại công việc và giới hạn tài nguyên:

| Loại tải | Hướng cấu hình | Điều cần quan sát |
| --- | --- | --- |
| CPU-bound | Số worker gần số CPU khả dụng, queue hữu hạn | CPU saturation, context switching |
| I/O-bound | Có thể cần nhiều worker hơn CPU, nhưng giới hạn theo downstream | Kết nối DB, HTTP connection, thời gian chờ |
| Tác vụ ngắn, tải đều | Pool ổn định, queue vừa phải | Throughput và latency |
| Tác vụ dài, tải đột biến | Bounded queue, maximum rõ ràng, rejection policy | Backlog, rejection rate, thời gian chờ |
| Tác vụ có thể bỏ hoặc thay thế | Policy bỏ task chỉ khi nghiệp vụ cho phép | Số task bị bỏ và tính nhất quán dữ liệu |

Một cách ước lượng sơ bộ cho CPU-bound là bắt đầu quanh số processor khả dụng và đo thực tế. Với I/O-bound, số worker có thể cao hơn vì worker thường chờ I/O, nhưng cần tránh tạo quá nhiều yêu cầu đồng thời đến dịch vụ downstream.

Không dùng một công thức cố định thay cho benchmark và quan sát production. Thời gian xử lý, phân phối tải, độ trễ phụ thuộc, memory footprint và SLA đều ảnh hưởng lựa chọn.

## 14. Các API hiện đại liên quan: virtual threads không phải ThreadPoolExecutor

Từ Java 21, `Executors.newVirtualThreadPerTaskExecutor()` cung cấp executor tạo một virtual thread cho mỗi task. Đây là chiến lược thực thi khác với mô hình pool worker platform thread của `ThreadPoolExecutor`.

```java
try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> future = executor.submit(() -> "done");
    System.out.println(future.get());
}
```

Ví dụ dùng cú pháp Java 21: `ExecutorService` hỗ trợ `AutoCloseable`, nên có thể đóng bằng try-with-resources. Không dùng cú pháp này nếu dự án còn mục tiêu tương thích Java 5/8.

Virtual threads phù hợp với nhiều tác vụ chờ I/O, nhưng không tự giới hạn số kết nối database, request downstream hay tài nguyên khác. Nếu cần giới hạn concurrency đến dịch vụ bên ngoài, hãy dùng semaphore, connection pool hoặc cơ chế giới hạn chuyên biệt.

Không nên cố áp dụng `corePoolSize` và `maximumPoolSize` của `ThreadPoolExecutor` cho virtual-thread-per-task executor; hai mô hình có chính sách quản lý thread khác nhau.

## 15. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Tăng maximumPoolSize nhưng dùng queue không giới hạn | Pool thường xếp hàng thay vì tăng worker vượt core | Chọn bounded queue hoặc direct handoff nếu phù hợp |
| Dùng queue quá lớn để tránh rejection | Backlog và độ trễ tăng, có thể thiếu bộ nhớ | Đặt capacity theo ngân sách và SLA |
| Dùng SynchronousQueue nhưng maximum quá cao | Có thể tạo nhiều worker khi tải đột biến | Giới hạn maximum và theo dõi rejection |
| Chọn DiscardPolicy cho task quan trọng | Task có thể mất âm thầm | Dùng AbortPolicy hoặc cơ chế lưu/retry bền vững |
| Nghĩ CallerRunsPolicy luôn chạy task | Khi executor shutdown, policy không chạy task | Kiểm tra vòng đời và xử lý rejection rõ ràng |
| Cho rằng keepAliveTime giới hạn thời gian chạy task | Task đang chạy không tự bị dừng | Dùng timeout/cancellation ở cấp task |
| Dùng ThreadFactory tạo thread daemon mà không cân nhắc | JVM có thể thoát khi task chưa hoàn tất | Chọn daemon status theo vòng đời ứng dụng |
| Hook thực hiện I/O nặng hoặc ném lỗi | Worker bị chậm hoặc gián đoạn | Giữ hook ngắn, an toàn và có xử lý lỗi |
| Dùng metrics ước lượng làm điều kiện đồng bộ | Trạng thái thay đổi giữa lần đọc và hành động | Dùng API đồng bộ đúng mục đích |
| Quên shutdown executor | Worker giữ tài nguyên và có thể giữ JVM hoạt động | Quản lý vòng đời ở thành phần sở hữu pool |

## 16. Bài tập thực hành

**Bài tập 1 — Quan sát core và maximum.** Tạo pool core 2, maximum 4, queue capacity 2. Gửi nhiều task có thời gian xử lý đủ lâu để queue đầy. Quan sát số worker tăng và thời điểm task bị từ chối.

**Bài tập 2 — So sánh ba loại queue.** Thử `LinkedBlockingQueue` không giới hạn, `ArrayBlockingQueue(5)` và `SynchronousQueue` với cùng core/max. Ghi nhận khác biệt về số worker và số task chờ.

**Bài tập 3 — Tùy chỉnh ThreadFactory.** Tạo factory đặt tên worker theo prefix và số thứ tự. Quan sát tên thread trong log hoặc thread dump. Giải thích vì sao tên dễ đọc giúp chẩn đoán.

**Bài tập 4 — Rejection policy.** Làm pool nhỏ để tạo tình trạng quá tải. So sánh `AbortPolicy` và `CallerRunsPolicy`; đo xem luồng gửi task bị chậm thế nào. Không dùng policy bỏ task với công việc không được phép mất.

**Bài tập 5 — Theo dõi metrics.** In `getPoolSize()`, `getActiveCount()`, `getQueue().size()` và `getCompletedTaskCount()` trong khi pool chạy. Giải thích vì sao đây là các giá trị quan sát, không phải khóa đồng bộ.

**Bài tập 6 — Chọn cấu hình.** Với tác vụ tính toán CPU-bound và tác vụ gọi dịch vụ HTTP I/O-bound, đề xuất core size, maximum size, queue và rejection policy. Nêu dữ liệu cần đo trước khi chốt cấu hình.

## 17. Ghi nhớ

- `ThreadPoolExecutor` phối hợp **worker, work queue, ThreadFactory và rejection handler** để thực thi task có kiểm soát.
- `corePoolSize` điều khiển ngưỡng tạo worker ban đầu; `maximumPoolSize` chỉ phát huy khi queue không nhận được task.
- `keepAliveTime` điều khiển worker nhàn rỗi vượt core; `allowCoreThreadTimeOut(true)` cho phép worker lõi cũng timeout.
- **Loại queue và capacity quyết định cách pool mở rộng**: direct handoff, unbounded queue và bounded queue tạo hành vi khác nhau.
- `ThreadFactory` giúp kiểm soát việc tạo worker; `RejectedExecutionHandler` xác định hành vi khi quá tải hoặc pool đã shutdown.
- `beforeExecute`, `afterExecute`, `terminated` và các metrics hỗ trợ tùy biến/quan sát, nhưng hook cần ngắn và metrics chỉ mang tính quan sát.
- Cấu hình pool phải tính cả tải, queue, tài nguyên downstream, latency và chính sách từ chối; không chọn chỉ dựa vào số CPU hoặc maximum size.

