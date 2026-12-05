# Các bộ thực thi tạo bởi Executors

## 1. Vì sao cần bộ thực thi?

Khi ứng dụng cần chạy nhiều tác vụ, tự tạo một `Thread` cho mỗi công việc khiến mã phải tự quản lý vòng đời luồng, giới hạn tài nguyên, xử lý lỗi và việc đóng ứng dụng. `Executor` tách **việc mô tả tác vụ** khỏi **cách tác vụ được thực thi**. Lớp tiện ích `Executors` cung cấp các factory để tạo những loại executor phù hợp với các mô hình xử lý thường gặp.

Các API `Executor`, `ExecutorService`, `ScheduledExecutorService` và các factory cơ bản của `Executors` được đưa vào Java 5 và vẫn là nền tảng của lập trình đồng thời Java hiện đại. Những phiên bản JDK mới còn bổ sung executor cho virtual thread, phù hợp với ứng dụng xử lý nhiều tác vụ chờ I/O.

Bài này tập trung vào **các bộ thực thi tạo bởi `Executors`**, cách chọn factory và những giới hạn vận hành cần biết. Mục tiêu là:

- Phân biệt `Executor`, `ExecutorService` và `ScheduledExecutorService`.
- Chọn giữa fixed, single, cached, work-stealing, scheduled và virtual-thread-per-task executor.
- Hiểu cách `submit`, `Future`, shutdown và `ThreadFactory` phối hợp với executor.
- Nhận biết hàng đợi không giới hạn, tăng số luồng, nghẽn tài nguyên và từ chối tác vụ.
- Chọn executor theo đặc tính CPU-bound, I/O-bound, tác vụ định kỳ và nhu cầu backpressure.

## 2. Ba giao diện nền tảng

### 2.1. Executor: giao tác vụ cho nơi thực thi

`Executor` có hợp đồng cốt lõi rất nhỏ:

```java
public interface Executor {
    void execute(Runnable command);
}
```

Caller đưa một `Runnable` cho executor. Executor quyết định tác vụ chạy trên luồng nào, chạy ngay hay được xếp hàng, và có thể dùng một luồng mới, một luồng dùng lại hoặc cơ chế khác.

```java
Executor executor = command -> new Thread(command).start();
executor.execute(() -> System.out.println("Running task"));
```

Đoạn mã trên chỉ minh họa hợp đồng `Executor`, không phải cấu hình pool được khuyến nghị cho ứng dụng lớn: nó tạo luồng mới cho mỗi lần gọi và không cung cấp cơ chế quản lý vòng đời tập trung.

### 2.2. ExecutorService: submit, lấy kết quả và quản lý vòng đời

`ExecutorService` mở rộng `Executor`, bổ sung các thao tác:

- `submit(...)`: gửi `Runnable` hoặc `Callable` và nhận `Future`.
- `invokeAll(...)`, `invokeAny(...)`: thực thi một tập tác vụ.
- `shutdown()`, `shutdownNow()`: kết thúc việc nhận tác vụ và điều khiển quá trình dừng.
- `awaitTermination(...)`: chờ executor kết thúc.

```java
ExecutorService executor = Executors.newFixedThreadPool(4);

Future<Integer> result = executor.submit(() -> 20 + 22);
System.out.println(result.get()); // 42

executor.shutdown();
```

`Future.get()` chờ kết quả nếu tác vụ chưa hoàn tất. Exception do tác vụ ném ra được bọc trong `ExecutionException`; nếu luồng đang chờ bị interrupt, `get()` ném `InterruptedException`.

### 2.3. ScheduledExecutorService: chạy sau một khoảng trễ hoặc lặp lại

`ScheduledExecutorService` mở rộng `ExecutorService`, cung cấp:

- `schedule(...)`: chạy một lần sau thời gian trễ.
- `scheduleAtFixedRate(...)`: chạy theo nhịp thời gian cố định.
- `scheduleWithFixedDelay(...)`: chạy lại sau một khoảng trễ tính từ khi lần trước kết thúc.

Giao diện này phù hợp cho công việc định kỳ, timeout hoặc tác vụ cần trì hoãn. Nó cho phép dùng một nhóm luồng quản lý nhiều lịch thực thi, thay vì tự tạo cơ chế timer và luồng.

## 3. Các factory thường dùng trong Executors

`Executors` là lớp tiện ích có các phương thức static để tạo executor. Mỗi factory thể hiện một chính sách về số luồng, cách xếp hàng hoặc cách phân phối tác vụ.

| Factory | Mô hình | Điểm mạnh | Rủi ro/giới hạn cần biết |
| --- | --- | --- | --- |
| `newFixedThreadPool(n)` | Pool có số worker cố định | Giới hạn số luồng thực thi đồng thời | Hàng đợi tác vụ dùng chung không giới hạn |
| `newSingleThreadExecutor()` | Một worker tuần tự | Đơn giản hóa xử lý tuần tự | Hàng đợi không giới hạn; tác vụ chậm làm dồn việc phía sau |
| `newCachedThreadPool()` | Tạo thêm worker khi cần và tái sử dụng worker rảnh | Phù hợp tác vụ ngắn, tải đến không đều | Có thể tạo số lượng platform thread rất lớn |
| `newWorkStealingPool(...)` | Pool dựa trên work-stealing | Hữu ích với nhiều tác vụ nhỏ có thể chia nhỏ | Không bảo đảm thứ tự thực thi; không phù hợp mặc định cho tác vụ blocking dài |
| `newScheduledThreadPool(n)` | Pool cho tác vụ trễ/định kỳ | Chạy lịch một lần hoặc lặp | Hàng đợi lịch không giới hạn; tác vụ lâu có thể làm trễ lịch khác |
| `newSingleThreadScheduledExecutor()` | Scheduler một worker | Lịch chạy tuần tự | Một tác vụ chậm ảnh hưởng các tác vụ lịch khác |
| `newVirtualThreadPerTaskExecutor()` | Một virtual thread cho mỗi tác vụ | Phù hợp nhiều tác vụ chờ I/O | Không giới hạn số tác vụ; vẫn phải giới hạn tài nguyên bên ngoài |

Các factory này vẫn là API chuẩn. Điều cần tránh là dùng một factory mà không hiểu chính sách hàng đợi, số luồng và cách đóng executor.

## 4. Fixed thread pool: số worker cố định

`Executors.newFixedThreadPool(n)` tạo `ExecutorService` dùng lại tối đa `n` worker thread để thực thi các tác vụ. Khi tất cả worker đang bận, tác vụ mới được đưa vào hàng đợi dùng chung để chờ.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class FixedPoolDemo {
    private static int square(int value) {
        return value * value;
    }

    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newFixedThreadPool(3)) {
            List<Future<Integer>> results = new ArrayList<>();

            for (int value : List.of(2, 3, 4, 5)) {
                results.add(executor.submit(() -> square(value)));
            }

            for (Future<Integer> result : results) {
                System.out.println(result.get());
            }
        }
    }
}
```

Ví dụ dùng cú pháp lambda/`List.of` từ Java 8/9 và `ExecutorService` trong try-with-resources từ Java 19. Khi đóng scope, `close()` yêu cầu shutdown có trật tự và chờ các tác vụ đã gửi hoàn tất.

**Kết quả in theo thứ tự Future trong danh sách**, không phải cam kết rằng các tác vụ đã hoàn thành theo thứ tự gửi. Các tác vụ vẫn có thể chạy đồng thời.

### 4.1. Fixed không đồng nghĩa queue có giới hạn

Factory `newFixedThreadPool` sử dụng một hàng đợi dùng chung không giới hạn. Nếu tốc độ gửi tác vụ lớn hơn tốc độ xử lý trong thời gian dài, số tác vụ chờ có thể tăng liên tục, làm tăng độ trễ và tiêu thụ bộ nhớ.

Ví dụ: một dịch vụ chỉ xử lý được 100 tác vụ mỗi giây nhưng nhận 500 tác vụ mỗi giây. Pool cố định không tự loại bỏ hay từ chối phần dư; hàng đợi có thể tăng dần.

**Nên dùng khi:**

- Cần giới hạn số tác vụ đang thực thi đồng thời.
- Tải có thể dự đoán và lượng tác vụ chờ được kiểm soát ở tầng ứng dụng.
- Muốn tái sử dụng một nhóm worker thay vì tạo luồng cho mỗi tác vụ.

Nếu cần giới hạn cả số worker lẫn số tác vụ chờ, xem phần `ThreadPoolExecutor` với hàng đợi bounded ở dưới.

## 5. Single-thread executor: thực thi tuần tự

`Executors.newSingleThreadExecutor()` tạo một executor dùng một worker, bảo đảm các tác vụ được thực thi tuần tự; tại một thời điểm chỉ có một tác vụ chạy. Nếu worker kết thúc do lỗi, executor có thể tạo worker khác để tiếp tục xử lý các tác vụ đã xếp hàng.

```java
ExecutorService serial = Executors.newSingleThreadExecutor();
try {
    serial.execute(() -> System.out.println("step 1"));
    serial.execute(() -> System.out.println("step 2"));
    serial.execute(() -> System.out.println("step 3"));
} finally {
    serial.shutdown();
}
```

Thứ tự trên được duy trì theo thứ tự executor nhận tác vụ trong ví dụ này. Tuy nhiên, single-thread executor **không làm cho mọi trạng thái dùng chung của ứng dụng tự động an toàn**: mã bên ngoài vẫn có thể truy cập cùng đối tượng từ luồng khác.

### 5.1. Khác biệt với fixed pool có một worker

`newFixedThreadPool(1)` cũng thực thi một tác vụ tại một thời điểm. Nhưng `newSingleThreadExecutor()` được trả về dưới dạng executor được bao bọc để người gọi không thể tùy ý cấu hình lại thành pool nhiều worker thông qua API của `ThreadPoolExecutor`.

Chọn single-thread executor khi hợp đồng của ứng dụng yêu cầu một luồng xử lý tuần tự lâu dài, ví dụ tuần tự hóa cập nhật một trạng thái. Vẫn cần kiểm soát kích thước hàng đợi và thời gian xử lý để tránh tích tụ tác vụ.

## 6. Cached thread pool: tạo worker khi cần

`Executors.newCachedThreadPool()` tái sử dụng các worker đang rảnh; khi không có worker sẵn sàng, nó có thể tạo worker mới để xử lý tác vụ. Worker nhàn rỗi quá thời gian giữ mặc định sẽ bị loại bỏ.

```java
ExecutorService executor = Executors.newCachedThreadPool();
try {
    for (int i = 0; i < 20; i++) {
        int taskId = i;
        executor.execute(() ->
                System.out.println("Task " + taskId
                        + " on " + Thread.currentThread().getName()));
    }
} finally {
    executor.shutdown();
}
```

Cached pool hữu ích với tải ngắn, không đều, khi số tác vụ đồng thời thường nhỏ và worker rảnh có thể tái sử dụng. Tuy nhiên, factory này có giới hạn số worker tối đa rất lớn; nếu một lượng lớn tác vụ blocking cùng đến, nó có thể tạo rất nhiều platform thread, gây áp lực lên bộ nhớ, scheduler và tài nguyên hệ điều hành.

**Không dùng cached pool như một cơ chế giới hạn tải.** Nếu số tác vụ đồng thời phải được kiểm soát, chọn pool có giới hạn hoặc dùng cơ chế semaphore/backpressure phù hợp.

## 7. Work-stealing pool: phân phối tác vụ bằng lấy cắp công việc

`Executors.newWorkStealingPool()` hoặc `newWorkStealingPool(parallelism)` tạo pool dựa trên cơ chế work-stealing, triển khai bằng `ForkJoinPool`.

Trong mô hình này, các worker có thể có hàng đợi công việc riêng. Worker đang rảnh có thể lấy một tác vụ từ hàng đợi của worker khác để cân bằng tải. Cơ chế này hữu ích với nhiều tác vụ nhỏ, có thể chia thành các tác vụ con và không thường xuyên chặn chờ I/O.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Callable;
import java.util.concurrent.RecursiveTask;

public class WorkStealingDemo {
    static final class RangeSum extends RecursiveTask<Long> {
        private final int from;
        private final int to;

        RangeSum(int from, int to) {
            this.from = from;
            this.to = to;
        }

        @Override
        protected Long compute() {
            if (to - from <= 1_000) {
                long sum = 0;
                for (int value = from; value < to; value++) {
                    sum += value;
                }
                return sum;
            }

            int middle = (from + to) >>> 1;
            RangeSum left = new RangeSum(from, middle);
            RangeSum right = new RangeSum(middle, to);
            left.fork();
            long rightResult = right.compute();
            return left.join() + rightResult;
        }
    }

    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newWorkStealingPool()) {
            Callable<Long> sumTask =
                    () -> new RangeSum(1, 100_001).invoke();
            Future<Long> total = executor.submit(sumTask);

            System.out.println(total.get());
        }
    }
}
```

Ví dụ dùng một `RecursiveTask` chia miền tính toán thành các phần nhỏ; worker có thể xử lý phần việc con hoặc lấy việc từ worker khác. Mẫu `fork` một nhánh, tự tính nhánh còn lại rồi `join` là cách tổ chức thường gặp trong fork/join.

### 7.1. Không bảo đảm thứ tự FIFO

Work-stealing pool được tối ưu để phân phối công việc, không phải để bảo đảm tác vụ chạy đúng thứ tự gửi. Nếu nghiệp vụ yêu cầu tuần tự hoặc FIFO, hãy chọn cấu trúc phù hợp thay vì dựa vào thứ tự quan sát được trong một lần chạy.

### 7.2. Cân nhắc tác vụ blocking

Work-stealing pool phát huy hiệu quả với tác vụ nhỏ, CPU-bound hoặc mô hình fork/join. Tác vụ chờ mạng, database hoặc khóa trong thời gian dài có thể làm worker bị chiếm dụng và ảnh hưởng tiến độ của công việc khác. Dùng executor phù hợp với workload blocking, hoặc cân nhắc virtual threads cho nhiều tác vụ I/O.

## 8. Scheduled executor: trì hoãn và lặp lại công việc

`Executors.newScheduledThreadPool(n)` tạo `ScheduledExecutorService` với số worker lõi được chỉ định. `newSingleThreadScheduledExecutor()` cung cấp scheduler một worker.

### 8.1. Chạy một lần sau thời gian trễ

```java
ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(2);

ScheduledFuture<String> result = scheduler.schedule(
        () -> "refreshed",
        5,
        TimeUnit.SECONDS);
```

`schedule` trả về `ScheduledFuture`, cho phép lấy kết quả, kiểm tra trạng thái hoặc hủy tác vụ. Thời gian trễ là thời gian tối thiểu trước khi tác vụ đủ điều kiện chạy; nó không phải cam kết thời điểm bắt đầu chính xác nếu worker đang bận hoặc hệ thống chịu tải.

### 8.2. Fixed rate và fixed delay

Hai cách lập lịch định kỳ có ý nghĩa khác nhau:

```java
ScheduledExecutorService scheduler =
        Executors.newScheduledThreadPool(2);

ScheduledFuture<?> fixedRate = scheduler.scheduleAtFixedRate(
        () -> refreshMetrics(),
        0,
        10,
        TimeUnit.SECONDS);

ScheduledFuture<?> fixedDelay = scheduler.scheduleWithFixedDelay(
        () -> cleanTemporaryData(),
        0,
        10,
        TimeUnit.SECONDS);
```

| Phương thức | Cách tính lịch | Khi phù hợp |
| --- | --- | --- |
| `scheduleAtFixedRate` | Các thời điểm bắt đầu được tính theo nhịp cố định kể từ mốc ban đầu | Công việc cần nhịp định kỳ tương đối đều |
| `scheduleWithFixedDelay` | Chờ khoảng delay sau khi lần thực thi trước kết thúc rồi mới lên lịch lần tiếp | Công việc cần nghỉ một khoảng sau mỗi lần chạy |

Nếu tác vụ fixed-rate chạy lâu hơn chu kỳ, lần kế tiếp có thể bắt đầu muộn; các lần thực thi liên tiếp của cùng một periodic task **không chồng lấn nhau**. Scheduler không chạy song song hai lần của chính tác vụ định kỳ đó.

### 8.3. Exception có thể dừng chuỗi thực thi định kỳ

Nếu một lần thực thi của periodic task kết thúc bằng exception, các lần chạy tiếp theo của tác vụ đó bị ngăn. Nếu muốn tác vụ tiếp tục ở chu kỳ sau khi gặp lỗi có thể phục hồi, cần bắt và xử lý exception bên trong tác vụ:

```java
scheduler.scheduleWithFixedDelay(() -> {
    try {
        refreshMetrics();
    } catch (RecoverableRefreshException e) {
        logRefreshFailure(e);
    }
}, 0, 10, TimeUnit.SECONDS);
```

Không bắt mọi `Throwable` một cách tùy tiện để che lỗi nghiêm trọng. Hãy xác định loại lỗi có thể phục hồi và chính sách retry/alert phù hợp.

### 8.4. Hủy và đóng scheduler

```java
fixedRate.cancel(false);
scheduler.shutdown();
```

`cancel(false)` yêu cầu không chạy các lần tiếp theo nếu có thể, nhưng không ngắt lần thực thi đang chạy. `cancel(true)` có thể yêu cầu interrupt tác vụ đang chạy; tác vụ phải hợp tác với cơ chế interrupt. `shutdown()` không nhận thêm tác vụ mới nhưng cho các tác vụ đã gửi tiếp tục hoàn thành.

## 9. ThreadFactory: kiểm soát cách tạo worker

Nhiều factory của `Executors` có overload nhận `ThreadFactory`, ví dụ:

```java
ThreadFactory factory = Executors.defaultThreadFactory();
ExecutorService executor =
        Executors.newFixedThreadPool(4, factory);
```

`ThreadFactory` quyết định cách tạo từng `Thread`, hữu ích để đặt tên luồng, thiết lập uncaught exception handler hoặc áp dụng quy ước vận hành. Factory mặc định tạo worker theo chính sách mặc định của JDK.

Ví dụ đặt tên luồng:

```java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger sequence = new AtomicInteger();

ThreadFactory namedFactory = task -> {
    Thread thread = new Thread(
            task,
            "billing-worker-" + sequence.incrementAndGet());
    thread.setUncaughtExceptionHandler((t, error) ->
            System.err.println(t.getName() + " failed: " + error));
    return thread;
};

ExecutorService executor =
        Executors.newFixedThreadPool(4, namedFactory);
```

Đặt tên luồng giúp log và thread dump dễ đọc. Đừng tự ý biến worker xử lý nghiệp vụ quan trọng thành daemon thread chỉ để ứng dụng thoát nhanh; daemon thread không giữ JVM tiếp tục chạy khi các luồng non-daemon khác đã kết thúc.

## 10. Virtual-thread-per-task executor trong Java hiện đại

Từ Java 21, virtual threads đã trở thành tính năng chính thức. `Executors.newVirtualThreadPerTaskExecutor()` tạo một virtual thread cho mỗi tác vụ:

```java
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class VirtualThreadExecutorDemo {
    static String callRemoteService(int id) {
        // Minh họa một tác vụ có thể chờ I/O.
        return "response-" + id;
    }

    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {
            List<Future<String>> results = List.of(
                    executor.submit(() -> callRemoteService(1)),
                    executor.submit(() -> callRemoteService(2)),
                    executor.submit(() -> callRemoteService(3)));

            for (Future<String> result : results) {
                System.out.println(result.get());
            }
        }
    }
}
```

Virtual thread là thread do JVM quản lý, nhẹ hơn platform thread trong nhiều workload chờ I/O. Mô hình một virtual thread cho mỗi tác vụ cho phép viết code đồng bộ dễ đọc mà vẫn phục vụ được nhiều tác vụ đang chờ.

### 10.1. Virtual thread không phải phép tăng tốc CPU miễn phí

Virtual threads hữu ích nhất khi nhiều tác vụ thường xuyên chờ I/O hoặc chờ tài nguyên. Chúng không làm một phép tính CPU-bound chạy nhanh hơn năng lực xử lý của CPU. Với công việc tính toán nặng, cần giới hạn mức song song phù hợp với số lõi và benchmark workload.

### 10.2. Không dùng số lượng thread để giới hạn kết nối ngoài

`newVirtualThreadPerTaskExecutor()` không giới hạn số tác vụ đang được nhận. Nếu mỗi tác vụ mở kết nối đến database có pool chỉ 50 connection, việc tạo hàng nghìn virtual thread không tạo thêm connection. Cần giới hạn tài nguyên thực bằng semaphore, connection pool hoặc bulkhead:

```java
Semaphore permits = new Semaphore(50);

try (ExecutorService executor =
             Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> response = executor.submit(() -> {
        permits.acquire();
        try {
            return callDatabase();
        } finally {
            permits.release();
        }
    });

    System.out.println(response.get());
}
```

Trong ví dụ, semaphore giới hạn tối đa 50 tác vụ đồng thời đi vào đoạn sử dụng tài nguyên database. Nếu `acquire()` bị interrupt, tác vụ kết thúc và exception được truyền qua `Future`; `finally` chỉ chạy sau khi đã lấy được permit.

Virtual thread không nên được đưa vào một pool cố định chỉ để tái sử dụng như platform thread. Mô hình hiện đại là tạo virtual thread cho từng tác vụ và giới hạn **tài nguyên cần bảo vệ**, không giới hạn số virtual thread bằng một pool nhỏ.

### 10.3. Thread per task với ThreadFactory

`Executors.newThreadPerTaskExecutor(ThreadFactory)` cho phép tạo một thread mới cho mỗi tác vụ theo factory cung cấp. Nếu factory tạo virtual thread, có thể đặt tên cho virtual thread:

```java
ThreadFactory virtualFactory =
        Thread.ofVirtual().name("request-", 0).factory();

try (ExecutorService executor =
             Executors.newThreadPerTaskExecutor(virtualFactory)) {
    executor.submit(() -> handleRequest());
}
```

API này dành cho Java 21+. Giống virtual-thread-per-task executor chuyên dụng, thread-per-task executor không phải pool có giới hạn số tác vụ. Với factory tạo platform thread, tải lớn có thể tạo nhiều platform thread và gây áp lực tài nguyên.

## 11. Quản lý vòng đời: shutdown, shutdownNow và awaitTermination

Tạo executor mà không đóng đúng cách có thể giữ worker thread sống sau khi ứng dụng không còn cần chúng. Hãy coi executor là tài nguyên có vòng đời rõ ràng.

| Phương thức | Tác dụng |
| --- | --- |
| `shutdown()` | Ngừng nhận tác vụ mới; tác vụ đã gửi tiếp tục chạy |
| `shutdownNow()` | Cố gắng dừng tác vụ đang chạy bằng interrupt và trả về các tác vụ chưa bắt đầu |
| `awaitTermination(timeout, unit)` | Chờ executor kết thúc trong thời gian giới hạn |
| `isShutdown()` | Kiểm tra đã bắt đầu shutdown chưa |
| `isTerminated()` | Kiểm tra mọi tác vụ đã hoàn tất sau shutdown |

Ví dụ quản lý rõ ràng:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);
try {
    executor.submit(() -> performTask());
    // Gửi các tác vụ cần thiết.
} finally {
    executor.shutdown();
    try {
        if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
            executor.shutdownNow();
        }
    } catch (InterruptedException e) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
```

`shutdownNow()` chỉ yêu cầu các tác vụ đang chạy dừng bằng interrupt; nó không cưỡng chế dừng một tác vụ bỏ qua interrupt hoặc mắc kẹt trong thao tác không thể hủy. Code chạy trong executor cần kiểm tra trạng thái interrupt, dùng API có hỗ trợ interrupt và giải phóng tài nguyên trong `finally`.

### 11.1. Try-with-resources cho ExecutorService

Từ Java 19, `ExecutorService` triển khai `AutoCloseable`, nên có thể dùng try-with-resources:

```java
try (ExecutorService executor = Executors.newFixedThreadPool(4)) {
    executor.submit(() -> performTask());
}
// close() thực hiện shutdown và chờ các tác vụ đã gửi hoàn tất.
```

Đây là cách gọn trong Java hiện đại khi muốn scope của executor trùng với scope xử lý. Với phiên bản Java trước 19, dùng `shutdown()` và `awaitTermination()` theo mẫu tường minh.

## 12. Backpressure: khi factory mặc định chưa đủ

Các factory tiện lợi không phải lúc nào cũng có chính sách giới hạn tải phù hợp:

| Factory | Đặc điểm hàng đợi/số luồng đáng lưu ý |
| --- | --- |
| Fixed pool | Số worker cố định, hàng đợi không giới hạn |
| Single-thread executor | Một worker, hàng đợi không giới hạn |
| Cached pool | Có thể tạo rất nhiều worker khi tải tăng |
| Scheduled pool | Hàng đợi tác vụ trễ không giới hạn |
| Virtual-thread-per-task | Tạo virtual thread cho mỗi tác vụ, không giới hạn số tác vụ |

Nếu hệ thống cần giới hạn số tác vụ chờ, có thể cấu hình trực tiếp `ThreadPoolExecutor` với `BlockingQueue` có dung lượng:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.Executors;

ThreadPoolExecutor bounded = new ThreadPoolExecutor(
        4,
        8,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(200),
        Executors.defaultThreadFactory(),
        new ThreadPoolExecutor.AbortPolicy());
```

Với cấu hình trên:

1. Executor tạo worker đến mức lõi 4.
2. Khi worker lõi bận, tác vụ mới được xếp vào queue có sức chứa 200.
3. Khi queue đầy, executor có thể tăng worker lên tối đa 8.
4. Khi cả 8 worker bận và queue đầy, `AbortPolicy` từ chối tác vụ bằng `RejectedExecutionException`.

Đây là ví dụ cấu hình `ThreadPoolExecutor` trực tiếp, không phải một factory `Executors`. Cách làm này phù hợp khi ứng dụng cần kiểm soát sức chứa, từ chối tác vụ hoặc áp dụng chính sách backpressure.

Một số `RejectedExecutionHandler` có sẵn:

- `AbortPolicy`: ném `RejectedExecutionException`, dễ phát hiện quá tải.
- `CallerRunsPolicy`: chạy tác vụ trên luồng gửi nếu executor chưa shutdown, tạo áp lực ngược lên caller; nếu executor đã shutdown thì handler không chạy tác vụ.
- `DiscardPolicy`: bỏ tác vụ bị từ chối mà không báo lỗi; chỉ dùng khi mất tác vụ là chấp nhận được.
- `DiscardOldestPolicy`: bỏ tác vụ ở đầu queue rồi thử gửi lại; cần cân nhắc vì có thể làm mất công việc cũ.

Chính sách từ chối là một phần hợp đồng của hệ thống. Không chọn handler bỏ tác vụ nếu đó là lệnh thanh toán, cập nhật dữ liệu hoặc công việc không được phép mất.

## 13. Những lỗi vận hành thường gặp

| Vấn đề | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Bộ nhớ tăng dù số worker cố định | Hàng đợi của fixed pool không giới hạn | Dùng queue bounded và chính sách từ chối/backpressure |
| Nhiều platform thread xuất hiện đột biến | Cached pool hoặc thread-per-task nhận quá nhiều tác vụ blocking | Giới hạn đồng thời hoặc dùng virtual threads và giới hạn tài nguyên ngoài |
| Tác vụ định kỳ không chạy tiếp | Một lần chạy ném exception | Xử lý lỗi có thể phục hồi bên trong tác vụ, theo dõi lỗi |
| Tác vụ sau bị trễ lâu | Tác vụ trước chiếm worker lâu hoặc scheduler quá ít worker | Tách workload, tăng worker có kiểm soát, hoặc dùng executor khác |
| Ứng dụng không thoát | Executor chưa shutdown hoặc tác vụ bỏ qua interrupt | Đóng executor và thiết kế tác vụ có thể dừng hợp tác |
| Tác vụ bị từ chối | Executor đã shutdown hoặc queue bounded đã đầy | Xử lý `RejectedExecutionException`, áp dụng backpressure |
| Deadlock trong pool nhỏ | Tác vụ cha chiếm hết worker rồi chờ tác vụ con cùng pool | Tránh chờ đồng bộ tác vụ con trong cùng pool; tách dependency hoặc dùng composition |
| Kết quả in không theo thứ tự hoàn thành | Đọc Future theo thứ tự danh sách gửi | Phân biệt thứ tự lấy kết quả với thứ tự task hoàn tất |
| Dùng work-stealing cho tác vụ chờ I/O lâu | Worker bị chặn, giảm khả năng lấy cắp công việc | Chọn executor phù hợp workload blocking |

### 13.1. Deadlock do tác vụ chờ tác vụ con trong pool nhỏ

Ví dụ một pool chỉ có một worker:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

Future<Integer> parent = executor.submit(() -> {
    Future<Integer> child = executor.submit(() -> 42);
    return child.get(); // Worker duy nhất đang chờ child.
});
```

Tác vụ cha chiếm worker duy nhất và chờ kết quả con. Tác vụ con nằm trong queue, nhưng không có worker rảnh để chạy. Đây là deadlock do cấu trúc phụ thuộc tác vụ, không phải lỗi riêng của `newSingleThreadExecutor`.

Thiết kế lại bằng cách không chờ đồng bộ tác vụ con trong cùng pool có sức chứa không đủ, hoặc dùng cấu trúc phối hợp bất đồng bộ phù hợp.

## 14. Chọn executor theo workload

| Workload | Lựa chọn khởi đầu | Câu hỏi cần xác minh |
| --- | --- | --- |
| CPU-bound, số tác vụ cần chạy song song có giới hạn | Fixed pool hoặc work-stealing | Số worker phù hợp với lõi CPU và mức cạnh tranh nào? |
| Tác vụ tuần tự trên một trạng thái | Single-thread executor | Queue có thể tăng đến mức nào? |
| Tải ngắn, đến theo đợt, mức đồng thời nhỏ | Cached pool | Có giới hạn thực tế cho số worker platform không? |
| Nhiều tác vụ nhỏ có thể chia nhỏ | Work-stealing pool | Tác vụ có blocking lâu hay phụ thuộc thứ tự không? |
| Lập lịch định kỳ hoặc trễ | Scheduled executor | Task có thể ném exception, chạy quá chu kỳ hoặc chồng tải không? |
| Nhiều request chờ I/O | Virtual-thread-per-task executor | Tài nguyên ngoài như connection, API quota đã được giới hạn chưa? |
| Hàng đợi phải có sức chứa xác định | `ThreadPoolExecutor` với bounded queue | Chính sách từ chối và backpressure là gì? |

Không có một con số worker phù hợp cho mọi ứng dụng. Đo thời gian chờ, thời gian chạy, độ sâu queue, tỷ lệ từ chối và mức sử dụng CPU/I/O trước khi điều chỉnh cấu hình.

## 15. Bài tập tự kiểm tra

### Bài 1: Chọn fixed hay single

Một ứng dụng cần ghi các sự kiện theo thứ tự nhận vào một trạng thái trong bộ nhớ, không cho phép hai cập nhật chạy đồng thời. Factory nào là lựa chọn khởi đầu phù hợp?

**Đáp án:** `newSingleThreadExecutor()` phù hợp nếu muốn một worker tuần tự. Cần nhớ queue không giới hạn, vì vậy phải có chính sách kiểm soát tốc độ gửi và shutdown.

### Bài 2: Fixed pool có giới hạn tổng tác vụ không?

Một pool được tạo bằng `newFixedThreadPool(4)`. Khi cả bốn worker bận và ứng dụng gửi thêm 100.000 tác vụ, factory có tự từ chối tác vụ vì đủ bốn worker không?

**Đáp án:** Không. Factory dùng hàng đợi không giới hạn; các tác vụ mới có thể tiếp tục được xếp hàng. Nếu cần giới hạn, cấu hình `ThreadPoolExecutor` với queue bounded và rejection handler.

### Bài 3: Fixed rate hay fixed delay?

Một tác vụ dọn dữ liệu cần nghỉ ít nhất 30 giây sau khi lần dọn trước hoàn tất. Nên dùng API nào?

**Đáp án:** `scheduleWithFixedDelay`, vì khoảng delay được tính sau khi lần chạy trước kết thúc. `scheduleAtFixedRate` tính theo nhịp từ mốc bắt đầu.

### Bài 4: Tác vụ định kỳ ngừng chạy

Một tác vụ `scheduleAtFixedRate` ném exception ở lần chạy thứ ba. Các lần chạy tiếp theo có được tiếp tục tự động không?

**Đáp án:** Không. Nếu một lần thực thi định kỳ kết thúc bằng exception, các lần thực thi tiếp theo bị ngăn. Cần xử lý lỗi có thể phục hồi trong thân task nếu muốn tiếp tục.

### Bài 5: Virtual thread và connection pool

Một dịch vụ tạo hàng chục nghìn virtual thread, mỗi tác vụ cần một connection từ pool chỉ có 40 connection. Có nên tạo thêm virtual thread để tăng số kết nối đồng thời không?

**Đáp án:** Không. Virtual thread không tăng sức chứa của database connection pool. Giữ mô hình virtual-thread-per-task nếu phù hợp, nhưng giới hạn đoạn sử dụng connection bằng semaphore hoặc connection pool.

### Bài 6: Tác vụ cha chờ tác vụ con

Một tác vụ chạy trong single-thread executor, gửi một tác vụ khác vào chính executor rồi gọi `Future.get()`. Vì sao có thể bị treo?

**Đáp án:** Tác vụ cha giữ worker duy nhất và chờ; tác vụ con nằm trong queue nhưng không có worker để chạy. Cần thay đổi cách phối hợp tác vụ hoặc dùng cấu trúc thực thi phù hợp.

### Bài 7: Chọn chính sách từ chối

Một hệ thống xử lý lệnh quan trọng dùng queue bounded. Khi queue đầy, có nên dùng `DiscardPolicy` để tránh exception không?

**Đáp án:** Không nếu mất lệnh là không chấp nhận được. Chọn chính sách báo lỗi hoặc backpressure phù hợp, ghi nhận từ chối và để tầng gọi quyết định retry/giảm tải.

## 16. Tài liệu đối chiếu

- [Java SE 25 API — Executors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html): các factory tạo executor và thread factory.
- [Java SE 25 API — Executor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executor.html): hợp đồng thực thi `Runnable`.
- [Java SE 25 API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): submit, Future, shutdown, awaitTermination và close.
- [Java SE 25 API — ScheduledExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ScheduledExecutorService.html): schedule, fixed rate và fixed delay.
- [Java SE 25 API — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): worker pool, queue và rejection policy.
- [Java SE 25 API — ForkJoinPool](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): work-stealing và parallelism.
- [Java SE 25 API — Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): platform thread và virtual thread.

**Ghi nhớ:** `Executors` cung cấp factory để chọn chính sách thực thi, nhưng factory không tự giải quyết mọi vấn đề tải và vòng đời. Hãy chọn theo loại công việc, hiểu số worker và hàng đợi, giới hạn tài nguyên thực, xử lý Future/exception, rồi shutdown executor đúng cách.
