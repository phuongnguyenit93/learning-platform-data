# Tách tác vụ khỏi cơ chế thực thi bằng Executor

## 1. Executor giải quyết vấn đề gì?

Trong chương trình Java, một tác vụ (task) là phần công việc cần thực hiện, ví dụ gửi email, tính báo cáo, xử lý ảnh hoặc gọi dịch vụ khác. Nếu mã nghiệp vụ tự tạo và quản lý `Thread` cho từng tác vụ, phần logic công việc sẽ bị gắn chặt với cách tạo luồng, khởi chạy, theo dõi và kết thúc luồng.

**Executor** tách hai trách nhiệm đó:

- **Tác vụ** mô tả việc cần làm, thường bằng `Runnable` hoặc `Callable`.
- **Executor** quyết định cách thực thi tác vụ: chạy ngay trên luồng gọi, chạy trên một luồng riêng, dùng nhóm luồng, hoặc áp dụng một chiến lược điều phối khác.

Executor framework được đưa vào Java 5 và vẫn là nền tảng của API đồng thời trong Java hiện đại. `Executor` giúp mã gọi không cần biết tác vụ được thực thi bằng cơ chế nào.

Ví dụ, một dịch vụ chỉ cần gửi công việc đi thực hiện:

```java
import java.util.concurrent.Executor;

final class ReportService {
    private final Executor executor;

    ReportService(Executor executor) {
        this.executor = executor;
    }

    public void requestReport() {
        executor.execute(() -> {
            generateReport();
        });
    }

    private void generateReport() {
        System.out.println("Generating report...");
    }
}
```

`ReportService` chỉ phụ thuộc vào hợp đồng `Executor`. Nó không cần tự quyết định có tạo thread mới, dùng thread pool hay dùng executor do ứng dụng quản lý.

**Lợi ích chính:** tách phần mô tả công việc khỏi chính sách thực thi, giúp thay đổi khả năng mở rộng, giới hạn tài nguyên, kiểm thử và quản lý vòng đời mà không phải viết lại logic nghiệp vụ.

Biểu thức lambda trong ví dụ là cú pháp **Java 8+**; bản thân `Executor`, `Runnable` và `execute` đã có từ Java 5. Nếu cần viết đúng cú pháp Java 5, có thể thay lambda bằng lớp ẩn danh ngay trong `requestReport()`:

```java
executor.execute(new Runnable() {
    @Override
    public void run() {
        generateReport();
    }
});
```

## 2. Hợp đồng tối thiểu của `Executor`

`java.util.concurrent.Executor` là một interface rất nhỏ, chỉ có một phương thức:

```java
public interface Executor {
    void execute(Runnable command);
}
```

Người gọi gửi một `Runnable` cho `execute`; executor chịu trách nhiệm thực hiện nó theo chiến lược của mình.

Một số điều quan trọng trong hợp đồng:

- `execute` không trả về kết quả.
- `execute` không cung cấp một handle chuẩn để hủy hoặc chờ tác vụ hoàn thành.
- `execute` có thể thực hiện tác vụ trên một luồng khác, một luồng worker có sẵn, hoặc ngay trên luồng gọi.
- Hợp đồng `Executor` **không bảo đảm mọi implementation đều chạy bất đồng bộ**.
- Executor có thể từ chối tác vụ, chẳng hạn khi đã đóng hoặc không thể tiếp nhận thêm công việc.

Ví dụ một executor chạy trực tiếp trên luồng gọi:

```java
import java.util.concurrent.Executor;

Executor directExecutor = new Executor() {
    @Override
    public void execute(Runnable command) {
        command.run();
    }
};

directExecutor.execute(() ->
        System.out.println(Thread.currentThread().getName())
);
```

Trong trường hợp này, tác vụ chạy ngay trong luồng gọi `execute`. Đây là một implementation hợp lệ của `Executor`, thường hữu ích khi kiểm thử hoặc khi cần một chiến lược thực thi trực tiếp.

Vì vậy, khi viết API nhận `Executor`, không nên mặc định rằng `execute` luôn trả quyền điều khiển ngay lập tức hoặc luôn chạy trên thread khác. Nếu hợp đồng nghiệp vụ cần bảo đảm bất đồng bộ, cần quy định rõ executor được cung cấp phải đáp ứng điều đó.

## 3. Tách mô tả tác vụ bằng `Runnable`

`Runnable` mô tả công việc không trả về kết quả:

```java
Runnable task = () -> {
    System.out.println("Rebuild search index");
};

executor.execute(task);
```

Một `Runnable` có phương thức `run()` không nhận tham số và không khai báo ngoại lệ checked. Nó phù hợp với công việc có tác dụng phụ như gửi thông báo, ghi dữ liệu hoặc cập nhật cache.

Có thể viết lớp riêng nếu công việc cần tái sử dụng hoặc có nhiều trạng thái:

```java
final class SendNotification implements Runnable {
    private final String recipient;
    private final String message;

    SendNotification(String recipient, String message) {
        this.recipient = recipient;
        this.message = message;
    }

    @Override
    public void run() {
        System.out.println("Send to " + recipient + ": " + message);
    }
}
```

Sau đó gửi task:

```java
executor.execute(new SendNotification("user-01", "Your report is ready"));
```

Thiết kế này giúp kiểm thử logic tác vụ độc lập với cơ chế thực thi. Có thể gọi trực tiếp `run()` trong unit test để kiểm tra phần logic đồng bộ, hoặc đưa task vào executor phù hợp trong môi trường tích hợp.

Lưu ý: gọi `task.run()` trực tiếp **không gửi task vào executor**. Nó chỉ là một lời gọi phương thức bình thường trên luồng hiện tại.

## 4. Dùng `Callable` khi cần kết quả hoặc ngoại lệ checked

Khi tác vụ cần trả kết quả, Java cung cấp `Callable<V>`:

```java
public interface Callable<V> {
    V call() throws Exception;
}
```

So với `Runnable`:

| Đặc điểm | `Runnable` | `Callable<V>` |
| --- | --- | --- |
| Phương thức | `run()` | `call()` |
| Giá trị trả về | `void` | Kiểu `V` |
| Khai báo ngoại lệ checked | Không | Có thể khai báo `Exception` |
| Dùng phổ biến với | `Executor.execute` | `ExecutorService.submit` |

Ví dụ:

```java
import java.util.concurrent.Callable;

Callable<Integer> countProducts = () -> {
    int count = 12;
    return count;
};
```

`Callable` chỉ mô tả công việc và kiểu kết quả. Muốn gửi nó đến một executor và nhận handle kết quả, thường sử dụng `ExecutorService.submit` để nhận về `Future<V>`.

## 5. `ExecutorService`: quản lý vòng đời và nhận kết quả

`ExecutorService` mở rộng `Executor`, bổ sung các thao tác quản lý vòng đời, gửi tác vụ có kết quả và chờ hoàn tất.

Các phương thức thường dùng:

| Phương thức | Mục đích |
| --- | --- |
| `execute(Runnable)` | Gửi một tác vụ không yêu cầu kết quả |
| `submit(Runnable)` | Gửi tác vụ và nhận `Future<?>` để theo dõi hoàn tất/hủy |
| `submit(Callable<T>)` | Gửi tác vụ và nhận `Future<T>` chứa kết quả |
| `invokeAll(...)` | Gửi một nhóm tác vụ và chờ tất cả hoàn tất hoặc bị hủy |
| `invokeAny(...)` | Chờ một tác vụ hoàn tất thành công trong nhóm |
| `shutdown()` | Ngừng nhận tác vụ mới, tiếp tục xử lý tác vụ đã nhận |
| `shutdownNow()` | Yêu cầu dừng, thường bằng cách interrupt các tác vụ đang chạy và trả về các tác vụ đang chờ chưa bắt đầu |
| `awaitTermination(...)` | Chờ executor kết thúc trong một khoảng thời gian |

Ví dụ gửi tác vụ và lấy kết quả:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class SubmitCallableDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(2);

        try {
            Callable<Integer> calculation = () -> 20 + 22;
            Future<Integer> result = executor.submit(calculation);

            System.out.println(result.get()); // 42
        } finally {
            executor.shutdown();
        }
    }
}
```

`submit` trả về ngay một `Future` đại diện cho kết quả sẽ có trong tương lai. `get()` chờ cho đến khi tác vụ hoàn tất và trả về kết quả, hoặc ném ngoại lệ nếu tác vụ thất bại hay bị hủy.

Đây là ví dụ tối giản; trong ứng dụng thực tế, cần có chính sách timeout, xử lý ngoại lệ và quản lý vòng đời executor rõ ràng.

## 6. `Future`: theo dõi kết quả, timeout và hủy tác vụ

`Future<V>` biểu diễn kết quả của một tác vụ bất đồng bộ. Các thao tác chính:

| Phương thức | Ý nghĩa |
| --- | --- |
| `get()` | Chờ kết quả; có thể ném `InterruptedException` hoặc `ExecutionException` |
| `get(timeout, unit)` | Chờ tối đa thời gian chỉ định; hết hạn thì ném `TimeoutException` |
| `isDone()` | Kiểm tra tác vụ đã hoàn tất hay chưa, bao gồm hoàn tất bình thường, lỗi hoặc hủy |
| `isCancelled()` | Kiểm tra tác vụ đã bị hủy hay chưa |
| `cancel(mayInterruptIfRunning)` | Yêu cầu hủy; nếu cho phép, có thể gửi interrupt tới luồng đang chạy |

Ví dụ có timeout:

```java
import java.util.concurrent.*;

public class FutureTimeoutDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Future<String> future = executor.submit(() -> {
                Thread.sleep(500);
                return "completed";
            });

            try {
                System.out.println(future.get(100, TimeUnit.MILLISECONDS));
            } catch (TimeoutException ex) {
                System.out.println("Chưa có kết quả trong thời hạn");
                future.cancel(true);
            } catch (ExecutionException ex) {
                System.out.println("Tác vụ thất bại: " + ex.getCause());
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                System.out.println("Luồng chờ bị interrupt");
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

Một số lưu ý:

- Timeout của `get(timeout, unit)` giới hạn **thời gian chờ kết quả**, không tự động giới hạn thời gian chạy của task. Nếu hết thời gian, ứng dụng phải quyết định có gọi `cancel` hay không.
- `cancel(true)` chỉ yêu cầu interrupt nếu task đang chạy; tác vụ phải hợp tác với cơ chế interrupt. Không thể cưỡng bức dừng an toàn mọi đoạn mã.
- `ExecutionException` bọc nguyên nhân lỗi do tác vụ ném ra; đọc `getCause()` để điều tra.
- Nếu luồng gọi `get()` bị interrupt, nên khôi phục trạng thái interrupt khi không xử lý tiếp tín hiệu đó, thường bằng `Thread.currentThread().interrupt()`.

Không nên gọi `get()` ngay sau từng `submit` nếu mục tiêu là chạy song song nhiều tác vụ; làm vậy có thể biến quy trình thành chờ tuần tự. Hãy submit nhóm tác vụ trước, sau đó thu kết quả theo chiến lược phù hợp.

## 7. Executor tách chính sách thực thi khỏi tác vụ như thế nào?

Cùng một `Runnable` có thể được gửi đến các executor khác nhau mà không thay đổi phần logic:

```java
Runnable task = () -> processOrder("order-123");

// Chính sách A: chạy ngay trên luồng gọi
Executor direct = Runnable::run;

// Chính sách B: thực thi bằng nhóm luồng
ExecutorService pool = Executors.newFixedThreadPool(4);

direct.execute(task);
pool.execute(task);

pool.shutdown();
```

Ví dụ này minh họa khả năng thay đổi chiến lược, không có nghĩa nên chạy cùng một tác vụ hai lần trong ứng dụng thật. Nếu task có tác dụng phụ, thực thi hai lần có thể tạo dữ liệu trùng.

Các chính sách thực thi khác nhau:

- **Direct executor:** thực hiện ngay trên luồng gọi; không có chi phí chuyển giao sang worker nhưng cũng không tách thời gian thực thi khỏi caller.
- **Thread-per-task:** tạo một luồng riêng cho mỗi tác vụ; dễ hiểu nhưng có thể tốn tài nguyên nếu số lượng task lớn.
- **Thread pool:** tái sử dụng nhóm worker; giới hạn số luồng và quản lý hàng đợi.
- **Fork/join hoặc work-stealing:** phù hợp với các tác vụ có thể chia nhỏ và hỗ trợ tính toán song song.
- **Virtual-thread-per-task executor (Java 21+):** tạo virtual thread cho từng tác vụ; phù hợp với nhiều tác vụ chờ I/O, nhưng vẫn cần giới hạn tài nguyên bên ngoài như kết nối database hoặc dịch vụ từ xa.

Hợp đồng `Executor` giúp phần gọi task không phải phụ thuộc trực tiếp vào một trong những chiến lược này.

## 8. Tạo executor bằng các factory method

Java cung cấp các factory method trong `Executors` để tạo những cấu hình thường gặp:

| Factory | Đặc điểm | Lưu ý |
| --- | --- | --- |
| `newSingleThreadExecutor()` | Một worker xử lý tuần tự | Hàng đợi công việc chờ là không giới hạn |
| `newFixedThreadPool(n)` | Tối đa `n` worker xử lý đồng thời | Dùng hàng đợi không giới hạn; tải đến nhanh hơn tốc độ xử lý có thể làm backlog tăng |
| `newCachedThreadPool()` | Tạo/reuse worker linh hoạt theo nhu cầu | Có thể tăng số luồng rất lớn khi tải tăng |
| `newScheduledThreadPool(n)` | Chạy task trễ hoặc định kỳ | Dùng `ScheduledExecutorService` |
| `newWorkStealingPool()` (Java 8+) | Executor dựa trên work-stealing | Thứ tự thực thi không được bảo đảm như FIFO |

Ví dụ một executor tuần tự:

```java
ExecutorService serial = Executors.newSingleThreadExecutor();

serial.execute(() -> System.out.println("first"));
serial.execute(() -> System.out.println("second"));

serial.shutdown();
```

Một worker xử lý lần lượt các tác vụ đã được nhận theo hàng đợi. Đây là lựa chọn hữu ích khi cần tuần tự hóa một nhóm công việc trong phạm vi một executor.

**Cảnh báo vận hành:** các factory tiện lợi như `newFixedThreadPool` và `newSingleThreadExecutor` dùng hàng đợi không giới hạn. Nếu tốc độ gửi task lớn hơn tốc độ xử lý trong thời gian dài, hàng đợi có thể tăng liên tục và gây tiêu thụ bộ nhớ quá mức. Không nên chọn pool chỉ dựa trên số worker mà bỏ qua năng lực hàng đợi.

## 9. Cấu hình rõ ràng bằng `ThreadPoolExecutor`

Khi cần kiểm soát số worker, dung lượng queue, thời gian giữ worker và chính sách từ chối, có thể cấu hình trực tiếp `ThreadPoolExecutor`.

Các thành phần quan trọng:

| Tham số | Ý nghĩa |
| --- | --- |
| `corePoolSize` | Số worker lõi mà pool duy trì theo chính sách |
| `maximumPoolSize` | Số worker tối đa |
| `keepAliveTime` | Thời gian worker vượt mức lõi có thể chờ task mới trước khi bị loại bỏ |
| `workQueue` | Hàng đợi lưu task đang chờ |
| `threadFactory` | Tạo worker thread và cấu hình tên/đặc tính luồng |
| `RejectedExecutionHandler` | Quy định xử lý khi task không thể được nhận |

Ví dụ pool có hàng đợi giới hạn:

```java
import java.util.concurrent.*;

public class BoundedPoolDemo {
    public static void main(String[] args) {
        int workers = 4;
        int queueCapacity = 100;

        ThreadPoolExecutor executor = new ThreadPoolExecutor(
                workers,
                workers,
                0L,
                TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(queueCapacity),
                Executors.defaultThreadFactory(),
                new ThreadPoolExecutor.AbortPolicy()
        );

        try {
            executor.execute(() -> System.out.println("Process event"));
        } finally {
            executor.shutdown();
        }
    }
}
```

Với cấu hình trên, pool có tối đa bốn worker và hàng đợi chứa tối đa 100 tác vụ chờ. Khi không thể nhận thêm task, `AbortPolicy` mặc định ném `RejectedExecutionException`.

Đây là một chính sách **bounded resource** rõ ràng hơn việc để hàng đợi tăng vô hạn. Trong ứng dụng thực, dung lượng 100 chỉ là con số minh họa; cần chọn dựa trên tải, thời gian xử lý, bộ nhớ và yêu cầu độ trễ.

## 10. Rejection policy và backpressure

Khi pool đã đạt giới hạn và hàng đợi không thể nhận thêm task, executor cần một chính sách từ chối. Các chính sách có sẵn của `ThreadPoolExecutor`:

| Chính sách | Hành vi |
| --- | --- |
| `AbortPolicy` | Ném `RejectedExecutionException` |
| `CallerRunsPolicy` | Luồng gọi thực hiện task nếu executor chưa shutdown |
| `DiscardPolicy` | Bỏ task mới mà không báo lỗi |
| `DiscardOldestPolicy` | Bỏ task đầu hàng đợi rồi thử gửi lại task mới |

Chọn chính sách phải phù hợp với ý nghĩa nghiệp vụ:

- `AbortPolicy` phù hợp khi không được phép âm thầm mất task và caller cần xử lý lỗi.
- `CallerRunsPolicy` có thể tạo **backpressure** bằng cách khiến caller chậm lại khi pool quá tải. Tuy nhiên, nó có thể làm tăng độ trễ của request, chạy công việc trên luồng không dự kiến hoặc gây vấn đề nếu caller đang giữ lock.
- `DiscardPolicy` và `DiscardOldestPolicy` chỉ phù hợp khi việc bỏ task đã được chấp nhận rõ ràng, ví dụ một số loại cập nhật trạng thái có thể thay thế. Không dùng chúng cho thanh toán, ghi nhận đơn hàng hay tác vụ không được mất nếu chưa có cơ chế bảo đảm khác.

Không nên xem rejection handler là chi tiết phụ. Nó là một phần của **hợp đồng tải và độ tin cậy** của hệ thống.

## 11. Quản lý vòng đời: shutdown và awaitTermination

Executor service thường sở hữu worker thread; nếu không đóng đúng cách, các worker có thể tiếp tục tồn tại và giữ ứng dụng không thoát.

Hai phương thức quan trọng:

- `shutdown()`: ngừng nhận task mới, nhưng cho phép task đã được nhận tiếp tục chạy.
- `shutdownNow()`: yêu cầu dừng, thường interrupt task đang chạy và trả về các task chưa bắt đầu đang nằm trong queue. Nó **không bảo đảm mọi task lập tức kết thúc**.
- `awaitTermination(timeout, unit)`: chờ executor kết thúc trong khoảng thời gian đã định.

Mẫu đóng executor có thời hạn:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

static void stopExecutor(ExecutorService executor) {
    executor.shutdown();

    try {
        if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
            executor.shutdownNow();

            if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
                System.err.println("Executor chưa kết thúc");
            }
        }
    } catch (InterruptedException ex) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
```

Một số nguyên tắc:

1. Gọi `shutdown` khi không còn nhu cầu gửi task mới.
2. Chờ task đang chạy hoàn tất trong thời hạn phù hợp.
3. Chỉ gọi `shutdownNow` khi cần yêu cầu dừng sớm.
4. Task nên kiểm tra interrupt và dừng hợp tác; không bỏ qua tín hiệu này vô thời hạn.
5. Khôi phục trạng thái interrupt khi luồng quản lý bị interrupt.

**Quyền sở hữu rất quan trọng:** nếu một thành phần nhận executor do ứng dụng/container quản lý, nó không nên tự ý gọi `shutdown()` khi chưa được giao quyền quản lý vòng đời. Thành phần tạo executor thường là nơi chịu trách nhiệm đóng nó.

Trên Java 19+, `ExecutorService` còn hỗ trợ `AutoCloseable` để dùng với try-with-resources. Khi viết thư viện cần tương thích Java 5 hoặc Java 8, không dùng cú pháp này; sử dụng `shutdown` và `awaitTermination` tường minh.

## 12. Memory consistency: gửi task cũng là một điểm công bố an toàn

Executor không chỉ là bộ điều phối thread. Hợp đồng API còn quy định bảo đảm bộ nhớ:

**Các hành động trong một luồng trước khi gửi một `Runnable` đến `Executor` happens-before việc thực thi task đó bắt đầu.**

Với `ExecutorService`, các hành động trong task happens-before việc lấy kết quả thành công qua `Future.get()`.

Điều này có nghĩa dữ liệu được chuẩn bị trước khi submit có thể được task quan sát theo bảo đảm của API:

```java
import java.util.concurrent.*;

final class Request {
    final String id;
    final int limit;

    Request(String id, int limit) {
        this.id = id;
        this.limit = limit;
    }
}

public class ExecutorVisibilityDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Request request = new Request("R-100", 20);

            Future<String> result = executor.submit(() ->
                    request.id + ":" + request.limit
            );

            System.out.println(result.get()); // R-100:20
        } finally {
            executor.shutdown();
        }
    }
}
```

Trong ví dụ, `request` được khởi tạo trước `submit`; task đọc dữ liệu sau khi bắt đầu theo quan hệ memory consistency của executor.

Điều này **không có nghĩa** mọi lần sửa `request` sau khi submit đều được công bố tự động. Nếu luồng gọi sửa một trường mutable trong khi task đọc trường đó, cần đồng bộ riêng. Tốt nhất là hoàn tất dữ liệu đầu vào trước khi submit, dùng đối tượng bất biến hoặc truyền một snapshot.

## 13. Lỗi trong task: khác nhau giữa execute và submit

Cách gửi task ảnh hưởng đến cách theo dõi ngoại lệ:

- Với `execute(Runnable)`, không có `Future` để lấy kết quả hoặc ngoại lệ. Ngoại lệ unchecked không được task tự xử lý có thể đi tới cơ chế xử lý ngoại lệ của worker thread; hành vi quản lý worker còn tùy executor.
- Với `submit(...)`, executor thường bọc task trong một `Future`; ngoại lệ từ task được lưu trong kết quả và được quan sát khi gọi `Future.get()` thông qua `ExecutionException`.

Ví dụ:

```java
import java.util.concurrent.*;

public class TaskFailureDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Callable<Integer> failingTask = () -> {
                throw new IllegalStateException("Invalid state");
            };
            Future<Integer> future = executor.submit(failingTask);

            try {
                future.get();
            } catch (ExecutionException ex) {
                System.out.println(ex.getCause().getMessage());
                // Invalid state
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

Một lỗi phổ biến là gọi `submit` nhưng không bao giờ kiểm tra `Future`. Khi đó, task có thể thất bại mà luồng gọi không quan sát được lỗi. Nếu kết quả hoặc lỗi quan trọng, phải lưu và xử lý Future, hoặc dùng cơ chế báo lỗi phù hợp.

Với tác vụ `Runnable` chỉ có side effect, hãy quyết định rõ lỗi sẽ được ghi nhận ở đâu: log, metric, callback hay hệ thống retry. Không để ngoại lệ biến mất mà không có chính sách.

## 14. Chọn executor phù hợp với loại công việc

Không có cấu hình pool duy nhất phù hợp mọi ứng dụng. Một số nguyên tắc định hướng:

| Loại tác vụ | Cân nhắc | Lưu ý |
| --- | --- | --- |
| Công việc CPU-bound, tính toán độc lập | Pool có số worker gần số CPU khả dụng, hoặc ForkJoinPool cho tác vụ chia nhỏ phù hợp | Quá nhiều worker có thể tăng context switching |
| Công việc I/O-bound, chờ mạng/đĩa | Thread pool được giới hạn hợp lý hoặc virtual threads trên Java 21+ | Phải giới hạn tài nguyên downstream như connection pool |
| Công việc tuần tự theo một tài nguyên | Single-thread executor hoặc hàng đợi tuần tự riêng | Một task chậm làm các task sau chờ |
| Công việc chạy theo lịch | ScheduledExecutorService | Không dùng sleep lặp lại để mô phỏng scheduler |
| Tác vụ có độ trễ và dung lượng backlog giới hạn | ThreadPoolExecutor với bounded queue | Chọn rejection/backpressure policy rõ ràng |
| Tác vụ nhỏ có thể chia nhỏ và kết hợp | ForkJoinPool hoặc parallel stream khi phù hợp | Tránh blocking lâu trong worker nếu không thiết kế cho nó |

### 14.1. Virtual threads trong Java hiện đại

Từ Java 21, có thể dùng:

```java
ExecutorService executor =
        Executors.newVirtualThreadPerTaskExecutor();
```

Executor này tạo virtual thread cho từng task, thay vì tái sử dụng một nhóm platform thread cố định. Nó phù hợp với nhiều tác vụ có thời gian chờ I/O, nhưng **không phải lý do để bỏ giới hạn tài nguyên**. Ví dụ, số kết nối database vẫn cần được giới hạn bằng connection pool hoặc semaphore.

Virtual threads không thay đổi mục tiêu của `Executor`: mã nghiệp vụ vẫn gửi task thông qua một hợp đồng thực thi. Chúng chỉ bổ sung một chiến lược thực thi hiện đại.

Không dùng virtual thread như cách tăng tốc tác vụ CPU-bound thuần túy; số tác vụ tính toán song song vẫn bị giới hạn bởi năng lực CPU.

## 15. Thiết kế API nhận Executor và kiểm thử

Một lớp nghiệp vụ nên nhận `Executor` qua constructor hoặc phương thức cấu hình khi cần tách chính sách thực thi:

```java
import java.util.concurrent.Executor;

final class ImageService {
    private final Executor executor;

    ImageService(Executor executor) {
        this.executor = executor;
    }

    public void resizeAsync(String imageId) {
        executor.execute(() -> resize(imageId));
    }

    private void resize(String imageId) {
        System.out.println("Resize " + imageId);
    }
}
```

Lợi ích:

- **Kiểm thử đơn giản:** truyền direct executor để chạy task ngay trên luồng test, không cần chờ thread.
- **Triển khai linh hoạt:** ứng dụng thật truyền executor có thread pool hoặc virtual thread.
- **Quản lý tài nguyên tập trung:** nơi tạo executor chịu trách nhiệm cấu hình và shutdown.
- **Giảm coupling:** lớp nghiệp vụ không phụ thuộc vào `ThreadPoolExecutor`, `Executors` hoặc cách tạo thread cụ thể.

Tuy nhiên, direct executor làm task chạy đồng bộ. Nếu test dựa vào hành vi bất đồng bộ, cần dùng executor test phù hợp và chờ kết quả bằng Future hoặc latch; không nên mặc định kết quả của direct executor phản ánh đầy đủ mọi đặc tính concurrency của production.

Cũng cần quy định rõ executor có được chia sẻ giữa nhiều thành phần, ai sở hữu vòng đời và chính sách từ chối task. Đừng để mỗi dịch vụ tự tạo một pool không giới hạn mà không có ngân sách tài nguyên chung.

## 16. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Tạo một `Thread` cho mọi yêu cầu mà không giới hạn | Tăng số luồng, bộ nhớ và chi phí lập lịch | Dùng executor với giới hạn phù hợp |
| Nghĩ `Executor.execute` luôn bất đồng bộ | Direct executor có thể chạy task trên caller | Quy định rõ hợp đồng thực thi |
| Gọi `run()` thay vì `execute(task)` | Task chạy ngay trên luồng hiện tại, không qua executor | Gửi task qua executor nếu cần chính sách thực thi |
| Dùng `submit` nhưng bỏ Future | Có thể bỏ sót kết quả hoặc lỗi của task | Lưu và xử lý Future khi kết quả/lỗi quan trọng |
| Gọi `Future.get()` ngay sau từng submit | Làm giảm khả năng chạy song song | Submit nhóm task trước, thu kết quả sau |
| Dùng fixed pool với queue không giới hạn cho tải không kiểm soát | Backlog có thể tăng đến mức thiếu bộ nhớ | Cân nhắc ThreadPoolExecutor với bounded queue và rejection policy |
| Gọi `shutdownNow()` và nghĩ task chắc chắn dừng | Interrupt chỉ là yêu cầu; task có thể không hợp tác | Viết task phản hồi interrupt và chờ termination |
| Thành phần dùng executor tự shutdown executor do nơi khác sở hữu | Làm hỏng các thành phần đang dùng chung | Xác định rõ bên sở hữu vòng đời |
| Sửa dữ liệu dùng chung sau submit mà không đồng bộ | Race condition hoặc visibility issue | Hoàn tất dữ liệu trước submit, dùng immutable snapshot hoặc đồng bộ |
| Dùng virtual threads mà không giới hạn database/network | Quá nhiều yêu cầu đồng thời đến downstream | Giới hạn tài nguyên bên ngoài bằng semaphore/pool |
| Chọn rejection policy bỏ task mà không xét nghiệp vụ | Mất công việc quan trọng | Chọn chính sách lỗi, retry hoặc backpressure rõ ràng |

## 17. Bài tập thực hành

**Bài tập 1 — Tách task khỏi thread.** Viết một lớp `InvoiceService` nhận `Executor` qua constructor và có phương thức `generate(invoiceId)`. Không tạo `Thread` trong lớp. Thử truyền direct executor rồi truyền single-thread executor; quan sát khác biệt về luồng thực thi.

**Bài tập 2 — Runnable và Callable.** Viết một `Runnable` ghi log và một `Callable<Integer>` tính tổng giá trị đơn hàng. Gửi cả hai qua `ExecutorService`, lấy kết quả của Callable bằng Future.

**Bài tập 3 — Xử lý lỗi và timeout.** Tạo Callable có thể ném ngoại lệ. Dùng `Future.get(timeout, unit)`, xử lý `TimeoutException`, `ExecutionException` và `InterruptedException`. Giải thích vì sao timeout không tự dừng task.

**Bài tập 4 — Giới hạn queue.** Cấu hình `ThreadPoolExecutor` với hai worker và queue có sức chứa nhỏ. Gửi nhiều tác vụ hơn năng lực tiếp nhận, quan sát `RejectedExecutionException`. Thử `CallerRunsPolicy` và giải thích ảnh hưởng tới caller.

**Bài tập 5 — Vòng đời.** Viết hàm đóng executor với `shutdown`, `awaitTermination`, `shutdownNow` và khôi phục interrupt. Tạo một task phản hồi interrupt bằng cách thoát khỏi vòng lặp khi `Thread.currentThread().isInterrupted()` trả về true.

**Bài tập 6 — Chọn chiến lược.** Với ba tình huống: xử lý ảnh CPU-bound, gọi nhiều dịch vụ I/O-bound và chạy một tác vụ định kỳ, hãy chọn loại executor phù hợp. Nêu giới hạn tài nguyên và cách xử lý khi tải vượt khả năng tiếp nhận.

## 18. Ghi nhớ

- **`Executor` tách task khỏi cơ chế thực thi**: caller gửi `Runnable`, executor quyết định cách chạy.
- `Executor.execute` không bảo đảm bất đồng bộ; task có thể chạy trên caller, worker sẵn có hoặc một thread khác.
- Dùng `Runnable` cho tác vụ không trả kết quả; dùng `Callable<V>` và `Future<V>` khi cần kết quả, timeout hoặc hủy.
- `ExecutorService` quản lý vòng đời và nhóm tác vụ; phải đóng executor theo quyền sở hữu bằng `shutdown`, chờ kết thúc và chỉ yêu cầu dừng mạnh hơn khi cần.
- Cấu hình pool phải tính cả **số worker, hàng đợi, rejection policy và backpressure**; fixed pool với queue không giới hạn có thể tích lũy backlog.
- Executor có bảo đảm memory consistency khi submit/execute; điều đó không thay thế đồng bộ cho các lần sửa trạng thái mutable sau khi task bắt đầu.
- Java hiện đại có virtual-thread-per-task executor, nhưng vẫn cần giới hạn tài nguyên downstream và thiết kế vòng đời rõ ràng.

