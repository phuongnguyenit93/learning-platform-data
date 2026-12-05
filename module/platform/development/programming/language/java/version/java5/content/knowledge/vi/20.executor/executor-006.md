# Đặc điểm bộ thực thi một luồng và số luồng cố định

## 1. Bối cảnh và mục tiêu

Từ Java 5, gói `java.util.concurrent` cung cấp `Executor`, `ExecutorService`, `Future` và các factory trong `Executors` để tách **việc gửi công việc** khỏi **cách công việc được thực thi**. Các API này vẫn là nền tảng trong Java hiện đại: ứng dụng có thể gửi tác vụ mà không phải tự tạo, quản lý và kết thúc từng `Thread`.

Hai loại executor cơ bản thường được dùng là:

- **Bộ thực thi một luồng** — `Executors.newSingleThreadExecutor()`: xử lý lần lượt, mỗi thời điểm chỉ có tối đa một tác vụ hoạt động.
- **Bộ thực thi số luồng cố định** — `Executors.newFixedThreadPool(n)`: sử dụng tối đa `n` luồng worker; nhiều tác vụ có thể chạy đồng thời.

Điểm khác nhau không chỉ nằm ở số luồng. Hai loại còn có cách xử lý hàng đợi, mức song song, thứ tự hoàn tất, hành vi khi tác vụ lỗi và giới hạn tài nguyên khác nhau.

Sau bài học, bạn có thể:

- Chọn executor một luồng hoặc số luồng cố định theo yêu cầu xử lý.
- Phân biệt thứ tự gửi, thứ tự bắt đầu và thứ tự hoàn tất.
- Hiểu vì sao hàng đợi không giới hạn có thể làm bộ nhớ tăng khi tải vượt năng lực xử lý.
- Quản lý kết quả và ngoại lệ bằng `submit()`, `Future` và `execute()`.
- Đóng executor đúng cách và chọn chiến lược từ chối tác vụ khi cần kiểm soát tải.

## 2. Executor tách nơi gửi việc khỏi nơi chạy việc

Không dùng executor, mã ứng dụng có thể trực tiếp tạo luồng:

~~~java
Thread worker = new Thread(() -> doWork());
worker.start();
~~~

Mỗi lần tạo `Thread` theo cách này, ứng dụng phải tự chịu trách nhiệm quản lý vòng đời, giới hạn số luồng, truyền lỗi và phối hợp kết quả. Khi số tác vụ tăng, tạo luồng không kiểm soát có thể tiêu tốn stack memory, tài nguyên hệ điều hành và thời gian chuyển ngữ cảnh.

Với `ExecutorService`, mã gửi việc mô tả **cần làm gì**:

~~~java
ExecutorService executor = Executors.newSingleThreadExecutor();
executor.execute(() -> doWork());
executor.shutdown();
~~~

Executor quyết định **tác vụ chạy ở luồng nào và khi nào** theo chính sách của nó. `execute(Runnable)` không yêu cầu caller tự tạo một luồng cho từng tác vụ.

| Thành phần | Vai trò |
| --- | --- |
| `Executor` | Hợp đồng cơ bản nhận một `Runnable` để thực thi. |
| `ExecutorService` | Mở rộng `Executor`, quản lý vòng đời, nhận `Callable`/`Runnable` qua `submit`, trả `Future` và hỗ trợ shutdown. |
| `Executors` | Lớp factory tạo các executor phổ biến như single-thread và fixed-thread pool. |
| `Thread` | Luồng thực thi thực tế. Executor quản lý worker thread cho ứng dụng. |
| `Runnable` | Tác vụ không trả kết quả qua kiểu trả về của `run()`. |
| `Callable<V>` | Tác vụ có kết quả kiểu `V` và có thể ném checked exception. |
| `Future<V>` | Đại diện kết quả có thể nhận sau, cho phép đợi, hủy hoặc kiểm tra trạng thái tác vụ. |

## 3. Bộ thực thi một luồng: xử lý tuần tự

Tạo executor một luồng:

~~~java
ExecutorService executor = Executors.newSingleThreadExecutor();
~~~

Executor này sử dụng một worker thread để xử lý các tác vụ qua một hàng đợi dùng chung. Các tác vụ được thực thi **tuần tự**, không có nhiều hơn một tác vụ hoạt động tại cùng thời điểm. Nếu worker kết thúc do lỗi trong lúc chạy một tác vụ trước khi executor shutdown, một worker mới sẽ được tạo để thực thi các tác vụ tiếp theo.

Ví dụ:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class SingleThreadExecutorDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        executor.execute(() ->
                System.out.println("Task A: " + Thread.currentThread().getName()));
        executor.execute(() ->
                System.out.println("Task B: " + Thread.currentThread().getName()));
        executor.execute(() ->
                System.out.println("Task C: " + Thread.currentThread().getName()));

        executor.shutdown();
    }
}
~~~

Ba tác vụ được xếp vào executor theo thứ tự gửi. Chúng chạy lần lượt; tác vụ sau chỉ bắt đầu sau khi tác vụ trước kết thúc. Tên worker mặc định thường có dạng `pool-...-thread-1`, nhưng không nên dùng tên mặc định làm hợp đồng của ứng dụng.

### Khi nào phù hợp?

- Tuần tự hóa các thao tác ghi vào một tài nguyên cần một luồng xử lý.
- Xử lý sự kiện theo thứ tự nhận trong một thành phần.
- Chạy các tác vụ có trạng thái nội bộ không an toàn khi nhiều luồng cùng truy cập, miễn là mọi truy cập liên quan đều đi qua executor này.
- Đơn giản hóa việc phối hợp khi không cần song song hóa.

**Giới hạn:** executor một luồng chỉ tuần tự hóa các tác vụ được gửi qua chính executor đó. Một luồng khác trong ứng dụng vẫn có thể truy cập cùng tài nguyên; nếu có nhiều đường truy cập, vẫn cần một thiết kế đồng bộ thống nhất.

## 4. Bộ thực thi số luồng cố định: xử lý song song có giới hạn

Tạo fixed thread pool:

~~~java
ExecutorService executor = Executors.newFixedThreadPool(4);
~~~

Executor sử dụng một nhóm worker có kích thước cố định là `4`. Tại một thời điểm, tối đa bốn tác vụ có thể được thực thi đồng thời; những tác vụ chưa có worker sẽ chờ trong hàng đợi dùng chung.

Ví dụ:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class FixedThreadPoolDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(3);

        for (int i = 1; i <= 8; i++) {
            int taskId = i;
            executor.execute(() -> {
                System.out.printf(
                        "Task %d chạy trên %s%n",
                        taskId,
                        Thread.currentThread().getName());
            });
        }

        executor.shutdown();
    }
}
~~~

Với ba worker và tám tác vụ, tối đa ba tác vụ chạy cùng lúc. Các tác vụ còn lại chờ đến khi có worker rảnh. Thứ tự dòng log thực tế có thể khác nhau do lịch chạy của hệ điều hành và thời gian mỗi tác vụ.

### Khi nào phù hợp?

- Xử lý nhiều tác vụ độc lập có thể chạy đồng thời.
- Giới hạn số tác vụ cùng sử dụng CPU, kết nối hoặc tài nguyên có giới hạn.
- Chạy nhóm tác vụ nền có khối lượng tương đối ổn định.
- Tăng thông lượng khi công việc có thể chia nhỏ và không cần xử lý tuần tự toàn bộ.

Số worker cần được chọn theo đặc tính công việc và tài nguyên thực tế. Không có một con số cố định phù hợp cho mọi ứng dụng. Tác vụ CPU-bound, I/O-bound, giới hạn kết nối và thời gian chờ có các nhu cầu khác nhau.

## 5. So sánh trực tiếp hai loại executor

| Đặc điểm | `newSingleThreadExecutor()` | `newFixedThreadPool(n)` |
| --- | --- | --- |
| Số worker hoạt động | Một worker tại một thời điểm. | Tối đa `n` worker. |
| Số tác vụ đồng thời | Tối đa một. | Tối đa `n`. |
| Tác vụ được thực thi | Tuần tự. | Có thể song song. |
| Hàng đợi mặc định | Không giới hạn. | Không giới hạn, dùng chung cho các worker. |
| Thứ tự lấy tác vụ | Xử lý tuần tự theo thứ tự gửi vào hàng đợi. | Hàng đợi FIFO; nhiều worker xử lý đồng thời nên thứ tự hoàn tất không được bảo đảm. |
| Tài nguyên | Giới hạn song song ở một tác vụ. | Giới hạn song song ở `n` tác vụ. |
| Phù hợp | Tuần tự hóa công việc. | Tăng thông lượng với công việc độc lập. |
| Rủi ro tải cao | Hàng đợi chờ có thể tăng lớn. | Hàng đợi chờ có thể tăng lớn dù số worker cố định. |

Hai factory đều tạo `ExecutorService`. Khi dùng chúng, mã ứng dụng nên phụ thuộc vào hợp đồng `ExecutorService` thay vì giả định mọi chi tiết triển khai nội bộ của JDK.

Nếu `n = 1`, `newFixedThreadPool(1)` cũng chỉ có tối đa một worker hoạt động và các tác vụ được xử lý tuần tự. Tuy nhiên, `newSingleThreadExecutor()` có một cam kết API riêng: executor trả về **không thể được cấu hình lại để dùng nhiều luồng hơn**. Khi cần tự quyết định queue, giới hạn worker, `ThreadFactory` hoặc chính sách từ chối, hãy tạo `ThreadPoolExecutor` trực tiếp thay vì ép kiểu kết quả factory và phụ thuộc vào lớp triển khai nội bộ.

Tham số `n` của `newFixedThreadPool(n)` phải lớn hơn 0; giá trị không hợp lệ làm factory ném `IllegalArgumentException`.

### Vì sao fixed pool không có nghĩa là giới hạn tổng số tác vụ?

`newFixedThreadPool(n)` giới hạn **số worker**, không giới hạn số tác vụ đang chờ. Factory này dùng hàng đợi không giới hạn. Nếu hệ thống nhận tác vụ nhanh hơn tốc độ các worker xử lý, số phần tử trong hàng đợi có thể tăng liên tục và cuối cùng tiêu thụ hết bộ nhớ.

Ví dụ, nếu mỗi giây có 1.000 tác vụ được gửi nhưng nhóm worker chỉ hoàn thành 600 tác vụ mỗi giây, lượng việc chờ có xu hướng tăng khoảng 400 tác vụ mỗi giây trong giai đoạn tải đó. Tăng số worker có thể giúp trong một số trường hợp, nhưng nếu tài nguyên downstream đã bão hòa, việc tăng worker còn làm tình trạng quá tải nặng hơn.

**Giới hạn số luồng không đồng nghĩa với backpressure.** Khi cần giới hạn cả số tác vụ chờ, phải dùng một cấu hình executor có hàng đợi hữu hạn hoặc một cơ chế điều tiết tải khác.

## 6. Thứ tự gửi, bắt đầu và hoàn tất

Ba khái niệm này không giống nhau:

1. **Thứ tự gửi (submission order):** thứ tự caller gọi `execute` hoặc `submit`.
2. **Thứ tự bắt đầu (start order):** thời điểm mỗi worker thực sự bắt đầu chạy tác vụ.
3. **Thứ tự hoàn tất (completion order):** thứ tự các tác vụ kết thúc.

Với executor một luồng, do chỉ có một tác vụ hoạt động và hàng đợi xử lý tuần tự, các tác vụ được thực thi lần lượt theo thứ tự gửi. Tác vụ thứ hai không thể hoàn tất trước tác vụ thứ nhất nếu chúng nằm trong cùng hàng đợi và không có thao tác hủy làm thay đổi tiến trình.

Với fixed thread pool có nhiều worker, hàng đợi lấy tác vụ theo thứ tự FIFO, nhưng các worker xử lý đồng thời. Tác vụ gửi trước có thể chạy lâu hơn và hoàn tất sau tác vụ gửi sau:

~~~text
Thứ tự gửi:       A --------> B --------> C --------> D

Worker 1:         [----- A chạy lâu -----]
Worker 2:                    [B xong]
Worker 3:                              [C xong]
Hàng đợi:                                      [D chờ worker]

Thứ tự hoàn tất có thể là B, C, A, D.
~~~

Sơ đồ chỉ minh họa khả năng hoàn tất không theo thứ tự gửi. Không được dựa vào thứ tự log của một lần chạy để kết luận rằng executor luôn giữ một thứ tự hoàn tất cố định.

Nếu kết quả cần được xử lý theo thứ tự gửi, hãy lưu từng `Future` theo vị trí ban đầu rồi gọi `get()` theo thứ tự đó, hoặc thiết kế một bước tổng hợp kết quả riêng. Việc chờ theo thứ tự có thể làm caller bị chặn bởi một tác vụ chậm dù các tác vụ phía sau đã hoàn tất.

## 7. `execute()` và `submit()` trong executor

`execute(Runnable)` gửi tác vụ không yêu cầu nhận kết quả qua `Future`:

~~~java
executor.execute(() -> updateCache());
~~~

`submit(...)` gửi `Runnable` hoặc `Callable<V>` và trả về `Future<?>`/`Future<V>`:

~~~java
Future<Integer> future = executor.submit(() -> 40 + 2);
Integer result = future.get(); // 42
~~~

| API | Đầu vào | Kết quả từ lời gọi | Cách nhận lỗi của tác vụ |
| --- | --- | --- | --- |
| `execute(Runnable)` | `Runnable` | Không có `Future`. | Lỗi unchecked có thể thoát khỏi worker khi chạy task. |
| `submit(Runnable)` | `Runnable` | `Future<?>`. | Lỗi được lưu trong `Future`; kiểm tra qua `get()`. |
| `submit(Callable<V>)` | `Callable<V>` | `Future<V>`. | Kết quả hoặc ngoại lệ được lưu; `get()` ném `ExecutionException` nếu task thất bại. |

Ví dụ thu kết quả:

~~~java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class SubmitFutureDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            Callable<Integer> calculate = () -> 21 * 2;
            Future<Integer> future = executor.submit(calculate);

            try {
                System.out.println(future.get()); // 42
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("Luồng chờ bị interrupt", e);
            } catch (ExecutionException e) {
                throw new IllegalStateException("Tác vụ thất bại", e.getCause());
            }
        } finally {
            executor.shutdown();
        }
    }
}
~~~

`Future.get()` chờ kết quả nếu tác vụ chưa hoàn tất. Nếu luồng đang chờ bị interrupt, `get()` ném `InterruptedException`; nên khôi phục trạng thái interrupt bằng `Thread.currentThread().interrupt()` khi không xử lý tiếp tín hiệu đó.

### Ngoại lệ khác nhau giữa `execute` và `submit`

Với `ThreadPoolExecutor` dùng bởi các factory thông dụng:

- Một `Runnable` gửi qua `execute` ném unchecked exception có thể làm worker kết thúc bất thường. Executor thay worker khác khi cần để tiếp tục xử lý công việc.
- Tác vụ gửi qua `submit` được bọc trong cơ chế lưu kết quả của `FutureTask`. Ngoại lệ của tác vụ được giữ trong `Future`; worker thường tiếp tục dùng để xử lý tác vụ sau.

Vì vậy, đừng cho rằng một task lỗi luôn làm executor dừng. Hãy chủ động quan sát `Future.get()` hoặc thiết kế cơ chế ghi nhận lỗi cho các tác vụ fire-and-forget.

## 8. Hàng đợi không giới hạn và kiểm soát tải

Hai factory:

~~~java
Executors.newSingleThreadExecutor();
Executors.newFixedThreadPool(4);
~~~

đều sử dụng hàng đợi không giới hạn theo hợp đồng của các factory này. Nếu tải đầu vào tăng liên tục, executor có thể tiếp nhận nhiều tác vụ hơn khả năng xử lý. Hệ quả gồm:

- Thời gian chờ trong queue tăng.
- Tăng mức sử dụng heap do các task và dữ liệu được giữ trong hàng đợi.
- Tăng độ trễ từ lúc nhận yêu cầu đến lúc bắt đầu xử lý.
- Nguy cơ `OutOfMemoryError` nếu hàng đợi tăng vượt bộ nhớ khả dụng.

### Dùng `ThreadPoolExecutor` khi cần hàng đợi hữu hạn

Khi cần giới hạn backlog, có thể tạo executor trực tiếp với queue hữu hạn:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,                         // corePoolSize
        4,                         // maximumPoolSize
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(200),
        new ThreadPoolExecutor.AbortPolicy());
~~~

Trong ví dụ, tối đa bốn worker hoạt động và hàng đợi giữ tối đa 200 tác vụ chờ. Khi không thể nhận thêm, chính sách `AbortPolicy` ném `RejectedExecutionException`. Ứng dụng phải xử lý tình trạng từ chối theo yêu cầu nghiệp vụ: trả lỗi, thử lại có giới hạn, giảm tốc độ nhận hoặc chuyển sang một kênh khác.

Một số chính sách từ chối chuẩn:

| Chính sách | Hành vi |
| --- | --- |
| `AbortPolicy` | Ném `RejectedExecutionException` cho tác vụ bị từ chối. |
| `CallerRunsPolicy` | Caller tự chạy tác vụ nếu executor chưa shutdown; có thể tạo hiệu ứng giảm tốc độ gửi. |
| `DiscardPolicy` | Bỏ tác vụ bị từ chối mà không báo lỗi. |
| `DiscardOldestPolicy` | Loại tác vụ đầu hàng đợi rồi thử gửi lại tác vụ mới. |

Không chọn chính sách chỉ vì nó giúp ứng dụng không ném lỗi. `DiscardPolicy` và `DiscardOldestPolicy` có thể làm mất công việc; `CallerRunsPolicy` có thể khiến tác vụ chạy ngay trên luồng request, làm thay đổi độ trễ hoặc ngữ cảnh thực thi. Chính sách cần phù hợp với mức độ quan trọng và khả năng thử lại của tác vụ.

## 9. Vòng đời: shutdown, chờ kết thúc và hủy

Executor giữ worker thread và có thể giữ JVM hoạt động sau khi tác vụ hoàn thành. Vì vậy, ứng dụng phải quản lý vòng đời rõ ràng.

| Phương thức | Ý nghĩa |
| --- | --- |
| `shutdown()` | Ngừng nhận tác vụ mới; tác vụ đã gửi vẫn được xử lý. |
| `shutdownNow()` | Cố gắng dừng tác vụ đang chạy bằng interrupt và trả về danh sách tác vụ đang chờ chưa bắt đầu. Không bảo đảm tác vụ đang chạy lập tức dừng. |
| `awaitTermination(timeout, unit)` | Chờ executor kết thúc trong thời hạn; trả `true` nếu đã kết thúc. |
| `isShutdown()` | Kiểm tra đã bắt đầu shutdown hay chưa. |
| `isTerminated()` | Kiểm tra mọi tác vụ đã kết thúc sau shutdown. |

Ví dụ đóng executor có thời hạn:

~~~java
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class ShutdownDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(3);
        try {
            executor.submit(() -> processBatch());
        } finally {
            executor.shutdown();
            try {
                if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                    List<Runnable> notStarted = executor.shutdownNow();
                    System.out.println("Chưa bắt đầu: " + notStarted.size());
                    if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                        System.err.println("Executor chưa dừng hoàn toàn");
                    }
                }
            } catch (InterruptedException e) {
                executor.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }

    private static void processBatch() {
        // Xử lý công việc
    }
}
~~~

`shutdownNow()` thường gửi interrupt tới worker. Tác vụ cần hợp tác bằng cách kiểm tra trạng thái interrupt hoặc xử lý `InterruptedException` đúng cách. Không dùng vòng lặp bỏ qua interrupt, vì điều đó có thể khiến ứng dụng không dừng được.

### `try-with-resources` trong JDK hiện đại

Từ Java 19, `ExecutorService` triển khai `AutoCloseable`, nên có thể quản lý bằng `try-with-resources`:

~~~java
try (ExecutorService executor = Executors.newFixedThreadPool(4)) {
    executor.submit(() -> processBatch());
}
~~~

Đóng executor theo cách này thực hiện shutdown có trật tự và chờ các tác vụ đã gửi hoàn tất. Nếu dự án còn chạy trên JDK cũ hơn Java 19, dùng `shutdown()` và `awaitTermination()` theo mẫu ở trên. Dù dùng cách nào, tác vụ bị treo vô hạn vẫn có thể làm quá trình đóng chờ lâu; cần thiết kế timeout và khả năng interrupt cho công việc dài.

## 10. Tạo worker có tên và cấu hình phù hợp

Hai factory có overload nhận `ThreadFactory`. Dùng nó để đặt tên worker, thiết lập xử lý lỗi chưa bắt hoặc cấu hình thuộc tính luồng phù hợp:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger sequence = new AtomicInteger();
ThreadFactory factory = task -> {
    Thread thread = new Thread(
            task, "report-worker-" + sequence.incrementAndGet());
    thread.setUncaughtExceptionHandler((worker, error) ->
            System.err.println(worker.getName() + ": " + error));
    return thread;
};

ExecutorService executor = Executors.newFixedThreadPool(4, factory);
~~~

Tên luồng giúp log và thread dump dễ đọc hơn. Tuy nhiên, handler của worker không thay thế việc đọc ngoại lệ trong `Future` của các tác vụ gửi qua `submit()`, vì ngoại lệ đó thường được lưu trong `Future` thay vì thoát ra khỏi worker.

Không đặt worker thành daemon chỉ để né việc quản lý shutdown. Executor vẫn cần được đóng đúng cách; daemon thread có thể bị kết thúc khi JVM thoát và làm mất công việc chưa hoàn tất.

## 11. Bảo đảm bộ nhớ khi submit và nhận kết quả

`ExecutorService` còn định nghĩa một hiệu ứng bộ nhớ hữu ích:

- Các hành động trong một luồng **trước khi submit** một `Runnable` hoặc `Callable` xảy ra-before các hành động của tác vụ đó.
- Các hành động của tác vụ xảy ra-before khi luồng khác lấy kết quả thành công qua `Future.get()`.

Ví dụ:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class FutureVisibilityDemo {
    static final class Request {
        String value;
    }

    public static void main(String[] args) throws Exception {
        Request request = new Request();
        request.value = "ready";

        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Future<String> result = executor.submit(() -> request.value);
            System.out.println(result.get()); // ready
        } finally {
            executor.shutdown();
        }
    }
}
~~~

Phép ghi `request.value = "ready"` xảy ra trước khi gửi tác vụ; tác vụ đọc sau khi được thực thi nên nhìn thấy giá trị đã thiết lập. Khi caller lấy kết quả thành công bằng `get()`, các hành động trong tác vụ cũng được công bố cho caller theo hợp đồng bộ nhớ của `ExecutorService`.

Bảo đảm này không làm mọi thao tác trên một đối tượng chia sẻ trở nên an toàn trong suốt vòng đời. Nếu nhiều tác vụ hoặc nhiều luồng cùng sửa `request.value` sau khi submit, vẫn cần thiết kế đồng bộ thích hợp.

## 12. Chọn số luồng và loại executor

Không nên chọn số worker chỉ dựa vào một công thức duy nhất. Hãy xét:

| Đặc điểm công việc | Hướng cân nhắc |
| --- | --- |
| Tác vụ phải chạy lần lượt để bảo vệ một luồng trạng thái | `newSingleThreadExecutor()`. |
| Nhiều tác vụ độc lập, cần chạy đồng thời với giới hạn worker | `newFixedThreadPool(n)`. |
| Tác vụ CPU-bound | Bắt đầu với số worker gần số lõi xử lý khả dụng rồi đo tải thực tế; tăng quá mức có thể gây tranh chấp CPU. |
| Tác vụ I/O-bound | Có thể cần số worker lớn hơn số lõi, nhưng phải xét giới hạn kết nối, dịch vụ đích và hàng đợi. |
| Lưu lượng đầu vào có thể vượt khả năng xử lý | Dùng queue hữu hạn và chính sách từ chối/backpressure phù hợp thay vì chỉ dùng factory queue không giới hạn. |
| Tác vụ cần kết quả hoặc báo lỗi cho caller | Dùng `submit()` và xử lý `Future`. |
| Tác vụ nền không cần trả kết quả nhưng vẫn phải theo dõi lỗi | Có thể dùng `execute()` cùng cơ chế ghi nhận lỗi rõ ràng, hoặc dùng `submit()` và theo dõi `Future`. |

Nếu tác vụ có trạng thái dùng chung, hãy đánh giá an toàn luồng trước khi tăng số worker. Fixed pool tăng khả năng chạy song song, nhưng không tự làm `ArrayList`, `HashMap` hoặc đối tượng nghiệp vụ mutable trở nên thread-safe.

## 13. Những nhầm lẫn thường gặp

1. **“Fixed pool có số luồng cố định nên số tác vụ chờ cũng bị giới hạn.”** Sai. Factory dùng hàng đợi không giới hạn; số worker cố định không giới hạn backlog.
2. **“Fixed pool hoàn tất theo thứ tự submit.”** Sai. Nhiều worker chạy đồng thời; tác vụ ngắn có thể hoàn tất trước tác vụ gửi sớm hơn.
3. **“Single-thread executor bảo đảm mọi tác vụ luôn chạy trên cùng một đối tượng Thread suốt vòng đời.”** Không nên dựa vào điều đó. Worker có thể được thay thế sau khi kết thúc bất thường.
4. **“Task ném exception thì executor tự shutdown.”** Sai. Executor thường tiếp tục nhận và xử lý tác vụ; hành vi worker tùy cách gửi qua `execute` hay `submit`.
5. **“shutdownNow() chắc chắn dừng mọi tác vụ.”** Sai. Nó cố gắng interrupt; tác vụ phải hợp tác với cơ chế hủy.
6. **“Gọi submit là đã xử lý xong kết quả.”** Sai. `submit()` trả `Future`; caller phải chờ hoặc kiểm tra kết quả khi cần.
7. **“Có executor là không cần đồng bộ dữ liệu chia sẻ.”** Sai. Fixed pool có thể chạy nhiều tác vụ cùng lúc; trạng thái dùng chung vẫn cần bảo vệ.
8. **“ThreadFactory uncaught exception handler bắt được mọi lỗi từ submit.”** Sai. Ngoại lệ của tác vụ gửi qua `submit` thường được lưu trong `Future`; phải kiểm tra `get()`.

## 14. Bài tập tự kiểm tra

**Câu 1.** Gửi năm tác vụ vào `newSingleThreadExecutor()`. Có bao nhiêu tác vụ được thực thi đồng thời tối đa?

**Đáp án:** Một. Các tác vụ được xử lý tuần tự qua một worker tại một thời điểm.

**Câu 2.** Gửi mười tác vụ vào `newFixedThreadPool(3)`. Có bao nhiêu tác vụ chạy đồng thời tối đa?

**Đáp án:** Ba. Những tác vụ còn lại chờ trong hàng đợi dùng chung.

**Câu 3.** Fixed pool có ba worker và ba tác vụ A, B, C được gửi theo thứ tự đó. Có chắc A hoàn tất trước B và C không?

**Đáp án:** Không. Chúng có thể chạy đồng thời; thời gian xử lý khác nhau nên thứ tự hoàn tất có thể khác thứ tự gửi.

**Câu 4.** Vì sao `newFixedThreadPool(4)` vẫn có thể tiêu thụ nhiều bộ nhớ khi tải đầu vào tăng liên tục?

**Đáp án:** Vì hàng đợi mặc định không giới hạn. Số worker bị giới hạn ở bốn nhưng số tác vụ chờ có thể tăng không giới hạn về mặt cấu hình.

**Câu 5.** Khi `Callable<Integer>` ném exception và được gửi bằng `submit`, caller nhận lỗi ở đâu?

**Đáp án:** Khi gọi `Future.get()`, caller nhận `ExecutionException`; nguyên nhân gốc có thể lấy qua `getCause()`.

**Câu 6.** `shutdownNow()` có bảo đảm một tác vụ đang bỏ qua interrupt sẽ dừng không?

**Đáp án:** Không. Đây là yêu cầu dừng best-effort; tác vụ phải hợp tác với interrupt hoặc có cơ chế hủy riêng.

**Câu 7.** Khi cần giới hạn số tác vụ chờ, nên cấu hình điều gì?

**Đáp án:** Tạo `ThreadPoolExecutor` với hàng đợi hữu hạn, ví dụ `ArrayBlockingQueue`, và chọn `RejectedExecutionHandler` phù hợp.

## Ghi nhớ

`newSingleThreadExecutor()` thực thi tuần tự với tối đa một tác vụ hoạt động; `newFixedThreadPool(n)` cho phép tối đa `n` tác vụ chạy đồng thời. Cả hai factory đều dùng hàng đợi không giới hạn, vì vậy **giới hạn worker không phải giới hạn tải chờ**. Executor nhiều luồng không bảo đảm thứ tự hoàn tất và không tự bảo vệ trạng thái dùng chung. Hãy chọn `execute` hoặc `submit` theo nhu cầu kết quả, quan sát lỗi qua `Future`, đóng executor bằng `shutdown`/`awaitTermination` hoặc `try-with-resources` trên JDK 19+, và dùng queue hữu hạn khi cần kiểm soát backlog.

### Tài liệu tham khảo

- [Java SE API — `Executors.newSingleThreadExecutor`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html#newSingleThreadExecutor()): đặc điểm executor một worker và thực thi tuần tự.
- [Java SE API — `Executors.newFixedThreadPool`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html#newFixedThreadPool(int)): fixed worker count và hàng đợi dùng chung.
- [Java SE API — `ExecutorService`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): submit, shutdown, vòng đời và memory consistency effects.
- [Java SE API — `ThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): hàng đợi, thread factory và chính sách từ chối.
- [Java SE API — `Future`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): nhận kết quả, hủy và trạng thái tác vụ.
