# Quyền sở hữu và trách nhiệm đóng vòng đời ExecutorService

`ExecutorService` quản lý việc tiếp nhận và thực thi các tác vụ bất đồng bộ. Tạo được thread pool và gọi `submit()` mới chỉ là một phần của trách nhiệm vận hành; ứng dụng còn phải quyết định **ai sở hữu executor, khi nào ngừng nhận việc mới, xử lý các tác vụ đã nhận ra sao và chờ tài nguyên kết thúc thế nào**.

Một executor không được đóng đúng lúc có thể giữ worker thread sống sau khi ứng dụng tưởng đã dừng; với thread factory mặc định, các worker là non-daemon nên có thể ngăn tiến trình thoát. Executor cũng có thể giữ tài nguyên lâu hơn cần thiết hoặc tiếp tục thực thi công việc trong lúc các dịch vụ phụ thuộc đã bị đóng. Ngược lại, một thành phần tự ý gọi `shutdown()` trên executor dùng chung có thể làm hỏng các thành phần khác vẫn cần gửi tác vụ.

`ExecutorService`, `shutdown()`, `shutdownNow()` và `awaitTermination()` có từ Java 5. Chúng vẫn là API nền tảng của Java hiện đại. Từ Java 19, `ExecutorService` còn triển khai `AutoCloseable` và có `close()`, giúp dùng try-with-resources cho executor có phạm vi sở hữu rõ ràng.

## 1. Quyền sở hữu executor là gì?

**Chủ sở hữu (owner)** là thành phần chịu trách nhiệm tạo hoặc tiếp nhận quyền quản lý vòng đời của executor, quyết định lúc ngừng nhận tác vụ và thực hiện shutdown khi phạm vi sử dụng kết thúc. Một thành phần chỉ **mượn (borrow)** executor để gửi tác vụ không mặc nhiên có quyền đóng nó.

Một quy tắc thiết kế hữu ích:

- Thành phần tạo executor cho một phạm vi cụ thể thường chịu trách nhiệm đóng nó.
- Thành phần nhận executor từ bên ngoài qua constructor hoặc dependency injection chỉ sử dụng executor theo hợp đồng; không tự ý shutdown nếu không được giao quyền sở hữu.
- Thành phần ở cấp ứng dụng hoặc container thường quản lý executor dùng chung và đóng nó khi ứng dụng dừng.
- Mỗi executor cần có **một chủ sở hữu vòng đời rõ ràng**. Nhiều thành phần cùng nghĩ mình là owner thường dẫn đến shutdown quá sớm hoặc đóng lặp không có chủ đích.

### 1.1. Ví dụ về ranh giới sở hữu

```text
ApplicationRuntime (owner)
  |
  | creates and closes
  v
ExecutorService (shared worker pool)
  |
  +----> OrderService (borrower: submit task)
  |
  +----> ReportService (borrower: submit task)
  |
  +----> NotificationService (borrower: submit task)

Application stops:
  stop accepting requests
       -> stop task producers
       -> shutdown executor once
       -> await / escalate if needed
       -> close dependent resources
```

`OrderService`, `ReportService` và `NotificationService` dùng chung một executor nhưng không sở hữu nó. Nếu `OrderService` gọi `shutdown()` sau khi xử lý xong một yêu cầu, các dịch vụ còn lại có thể nhận `RejectedExecutionException` khi tiếp tục submit.

### 1.2. Tạo và sử dụng executor không đồng nghĩa với sở hữu

Những đoạn mã sau có hai hợp đồng khác nhau:

```java
// Thành phần tự tạo executor và tự chịu trách nhiệm đóng.
ExecutorService owned = Executors.newFixedThreadPool(4);

// Thành phần nhận executor từ nơi quản lý vòng đời.
final class ReportService {
    private final ExecutorService executor;

    ReportService(ExecutorService executor) {
        if (executor == null) {
            throw new NullPointerException("executor");
        }
        this.executor = executor;
    }

    Future<String> generate() {
        return executor.submit(new Callable<String>() {
            public String call() {
                return "report-ready";
            }
        });
    }
}
```

`ReportService` không có phương thức đóng executor vì nó chỉ mượn tài nguyên. Chủ sở hữu ở composition root hoặc application lifecycle sẽ quyết định thời điểm shutdown sau khi các producer đã dừng gửi công việc.

## 2. Các trạng thái vòng đời quan trọng

Có thể nhìn vòng đời `ExecutorService` qua ba trạng thái khái quát:

| Trạng thái | Ý nghĩa | Tác vụ mới |
| --- | --- | --- |
| Đang hoạt động | Chấp nhận tác vụ theo chính sách executor | Có thể được chấp nhận |
| Đã shutdown | Đã ngừng nhận tác vụ mới; tác vụ đã được nhận có thể tiếp tục | Bị từ chối |
| Đã terminated | Tất cả tác vụ đã hoàn tất sau shutdown và executor đã kết thúc | Bị từ chối |

Hai phương thức kiểm tra không giống nhau:

- `isShutdown()` trả `true` sau khi đã gọi `shutdown()` hoặc `shutdownNow()`, kể cả khi tác vụ đang chạy chưa kết thúc.
- `isTerminated()` chỉ trả `true` khi executor đã shutdown **và** mọi tác vụ đã hoàn tất.

Vì vậy, `isShutdown() == true` không chứng minh thread pool đã dừng hoàn toàn.

## 3. Phân biệt shutdown, shutdownNow và awaitTermination

Ba phương thức này có vai trò khác nhau; hiểu đúng chúng là phần cốt lõi của quản lý vòng đời.

| API | Hành vi | Có chờ tác vụ hoàn tất không? | Kết quả |
| --- | --- | --- | --- |
| `shutdown()` | Ngừng nhận tác vụ mới; tiếp tục thực thi các tác vụ đã được chấp nhận | Không | `void` |
| `shutdownNow()` | Cố gắng dừng tác vụ đang chạy bằng interrupt và ngừng xử lý tác vụ đang chờ | Không | Danh sách `Runnable` chưa bắt đầu |
| `awaitTermination(timeout, unit)` | Chờ executor kết thúc sau khi đã shutdown | Có, tối đa thời gian chỉ định | `true` nếu terminated, `false` nếu hết thời gian |

### 3.1. shutdown: đóng tiếp nhận, cho phép drain

`shutdown()` là lựa chọn phù hợp khi ứng dụng cần **graceful shutdown**:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);

executor.submit(new Runnable() {
    public void run() {
        processOrder();
    }
});

executor.shutdown();
```

Sau `shutdown()`:

- Các lần submit/execute mới bị từ chối bằng `RejectedExecutionException`.
- Những tác vụ đã được chấp nhận trước đó được phép chạy đến khi hoàn tất.
- Lời gọi `shutdown()` trả về mà không đợi toàn bộ tác vụ kết thúc.
- Có thể gọi `awaitTermination()` để chờ executor kết thúc.

`shutdown()` không có nghĩa “hủy tất cả tác vụ”, và cũng không có nghĩa “mọi tác vụ đã xong”.

### 3.2. shutdownNow: yêu cầu dừng sớm, không phải cưỡng chế kết thúc

`shutdownNow()` là yêu cầu dừng mạnh hơn:

- Ngừng nhận tác vụ mới.
- Cố gắng interrupt các thread đang thực thi tác vụ.
- Lấy ra và trả về các tác vụ chưa bắt đầu thực thi.
- Không đợi các thread đang chạy kết thúc.

Interrupt là một **yêu cầu hợp tác**. Nếu tác vụ bỏ qua interrupt hoặc đang chạy đoạn code không phản ứng với interrupt, executor có thể vẫn chưa terminated sau `shutdownNow()`.

Ví dụ tác vụ phản ứng đúng với interrupt:

```java
Runnable worker = new Runnable() {
    public void run() {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                doOneUnitOfWork();
            }
        } finally {
            releaseTaskResources();
        }
    }
};
```

Nếu tác vụ đang chờ trong phương thức ném `InterruptedException`, cần xử lý có chủ đích:

```java
Runnable worker = new Runnable() {
    public void run() {
        try {
            while (hasMoreWork()) {
                String item = queue.take();
                process(item);
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            // Rời tác vụ sau khi khôi phục trạng thái interrupt.
        } finally {
            releaseTaskResources();
        }
    }
};
```

Không nuốt `InterruptedException` rồi tiếp tục vòng lặp như chưa có gì xảy ra. Nếu tầng hiện tại không thể truyền exception lên, thường cần khôi phục trạng thái interrupt bằng `Thread.currentThread().interrupt()` và kết thúc hoặc chuyển trạng thái dừng phù hợp.

### 3.3. awaitTermination: chờ và kiểm tra kết quả

`awaitTermination()` được gọi sau một yêu cầu shutdown để chờ executor kết thúc:

```java
executor.shutdown();

boolean terminated = executor.awaitTermination(
        30,
        TimeUnit.SECONDS
);

if (!terminated) {
    System.out.println("Executor has not terminated yet");
}
```

Phương thức trả `true` khi executor đã terminated trong thời gian chờ; trả `false` khi hết timeout. Nó có thể ném `InterruptedException` nếu thread đang chờ bị interrupt.

`awaitTermination()` không tự gọi `shutdown()` và cũng không tự hủy tác vụ khi hết timeout. Caller phải quyết định bước tiếp theo.

## 4. Quy trình graceful shutdown có giới hạn thời gian

Một quy trình thường dùng:

1. Ngừng nhận request hoặc công việc mới ở tầng ứng dụng.
2. Ngừng các producer đang gửi tác vụ vào executor.
3. Gọi `shutdown()` để từ chối tác vụ mới nhưng cho tác vụ đã nhận chạy hết.
4. Gọi `awaitTermination()` với thời hạn phù hợp.
5. Nếu hết thời hạn, gọi `shutdownNow()` để yêu cầu interrupt và lấy danh sách tác vụ chưa chạy.
6. Chờ thêm một khoảng giới hạn để các tác vụ phản ứng với interrupt.
7. Ghi nhận trường hợp executor vẫn chưa dừng; không giả vờ rằng shutdown đã hoàn tất.

Ví dụ helper có thể dùng từ Java 5:

```java
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public final class ExecutorShutdown {
    private ExecutorShutdown() {
    }

    public static boolean shutdownAndAwaitTermination(
            ExecutorService executor,
            long timeout,
            TimeUnit unit) {
        executor.shutdown();
        try {
            if (executor.awaitTermination(timeout, unit)) {
                return true;
            }

            List<Runnable> neverStarted = executor.shutdownNow();
            if (!neverStarted.isEmpty()) {
                System.err.println(
                        "Tasks never started: " + neverStarted.size());
            }

            return executor.awaitTermination(timeout, unit);
        } catch (InterruptedException ex) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
            return false;
        }
    }
}
```

Giá trị boolean cho biết executor đã terminated trong quy trình chờ hay chưa. Nếu trả `false`, caller cần ghi nhận shutdown chưa hoàn tất và quyết định chính sách vận hành tiếp theo. Không nên tiếp tục đóng các tài nguyên mà tác vụ còn chạy vẫn cần sử dụng.

Danh sách `neverStarted` là các `Runnable` chưa được bắt đầu tại thời điểm `shutdownNow()`. Nếu cần bảo toàn các công việc này, ứng dụng phải có cơ chế lưu bền vững hoặc đưa chúng trở lại một hàng đợi do owner quản lý. Không giả định mọi phần tử trong danh sách luôn có đúng lớp triển khai mà caller đã submit; executor có thể dùng wrapper như `FutureTask`.

### 4.1. Vì sao phải có hai khoảng chờ?

Khoảng chờ đầu cho tác vụ hoàn tất tự nhiên. Nếu không kịp, `shutdownNow()` gửi tín hiệu interrupt để các tác vụ hợp tác dừng. Khoảng chờ thứ hai cho các thread thời gian phản ứng và giải phóng tài nguyên.

Nếu bỏ lần chờ thứ hai, hàm có thể trả về ngay khi vừa gửi interrupt; caller sẽ không biết các worker đã kết thúc hay còn chạy. Nếu bỏ kiểm tra boolean, chương trình có thể đóng database/client mà task vẫn đang sử dụng chúng.

### 4.2. Timeout phải xuất phát từ hợp đồng vận hành

Không có một timeout phù hợp cho mọi ứng dụng. Hãy dựa vào:

- Thời gian tối đa một tác vụ hợp lệ cần để hoàn tất.
- Thời hạn dừng của ứng dụng/container/orchestrator.
- Thời gian dành cho việc flush hoặc xác nhận dữ liệu.
- Khả năng hủy an toàn của tác vụ.
- Tác động nếu tác vụ đang xử lý bị interrupt giữa chừng.

Timeout quá ngắn làm hủy các tác vụ hợp lệ; timeout quá dài có thể làm quá trình deploy hoặc restart kéo dài. Hãy chọn theo SLA và khả năng khôi phục công việc.

## 5. Chỉ owner mới đóng executor dùng chung

Một ví dụ phân tách quyền sở hữu:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

final class EmailService {
    private final ExecutorService executor;

    EmailService(ExecutorService executor) {
        this.executor = executor; // Mượn, không sở hữu.
    }

    Future<?> sendAsync(final String address) {
        return executor.submit(new Runnable() {
            public void run() {
                sendEmail(address);
            }
        });
    }

    private void sendEmail(String address) {
        // Gửi email theo implementation của ứng dụng.
    }
}

final class ApplicationRuntime {
    private final ExecutorService executor =
            Executors.newFixedThreadPool(4);
    private final EmailService emailService =
            new EmailService(executor);

    EmailService emailService() {
        return emailService;
    }

    void stop() {
        boolean terminated = ExecutorShutdown.shutdownAndAwaitTermination(
                executor, 30, java.util.concurrent.TimeUnit.SECONDS);
        if (!terminated) {
            // Ghi nhận shutdown chưa hoàn tất; chưa đóng dependency
            // mà các task còn chạy có thể vẫn cần dùng.
        }
    }
}
```

`ApplicationRuntime` tạo executor và là owner, nên có trách nhiệm dừng nó. `EmailService` chỉ submit tác vụ; nó không đóng executor trong một phương thức như `sendAsync()` hoặc `close()` tùy tiện nếu hợp đồng không chuyển quyền sở hữu.

### 5.1. Executor được inject từ container

Trong ứng dụng dùng dependency injection hoặc framework quản lý lifecycle:

- Container có thể tạo executor và cấu hình thread factory, pool size, queue, metrics.
- Bean/service được inject executor chỉ sử dụng nó.
- Lifecycle hook hoặc container shutdown quản lý việc ngừng producer, shutdown và chờ executor.
- Không gọi `shutdown()` từ một request handler hoặc một bean không sở hữu executor.

Nếu API cần cho phép caller truyền executor tự quản lý, hãy thể hiện rõ trong tài liệu và tên/kiểu cấu hình. Tránh một constructor nhận executor nhưng âm thầm giữ quyền shutdown mà caller không biết.

### 5.2. Tránh tạo executor cho từng request

Mẫu dễ gây rò rỉ:

```java
void handleRequest() {
    ExecutorService executor = Executors.newFixedThreadPool(4);
    executor.submit(new Runnable() {
        public void run() {
            processRequest();
        }
    });
    // Không shutdown và không giữ owner để đóng.
}
```

Mỗi request tạo một pool mới; nếu không đóng, thread và tài nguyên có thể tồn tại sau khi request kết thúc. Ngay cả khi gọi `shutdown()` ngay sau `submit()`, việc tạo pool riêng cho từng request thường không phải thiết kế quản lý tải tốt. Thông thường, executor được tạo ở phạm vi ứng dụng hoặc thành phần có vòng đời rõ ràng và được tái sử dụng.

## 6. Tác vụ mới bị từ chối sau shutdown

Sau khi executor bắt đầu shutdown, các lệnh `execute()` hoặc `submit()` mới không được nhận:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();
executor.shutdown();

try {
    executor.submit(new Runnable() {
        public void run() {
            process();
        }
    });
} catch (java.util.concurrent.RejectedExecutionException ex) {
    // Executor đã ngừng nhận tác vụ.
}
```

`RejectedExecutionException` là một phần của hợp đồng cần xử lý ở ranh giới submit. Không nên bắt exception rồi bỏ qua nếu caller cần biết công việc chưa được nhận.

Với `ThreadPoolExecutor`, từ chối cũng có thể xảy ra do chính sách giới hạn tài nguyên/queue hoặc rejection handler. Vì vậy, không phải mọi `RejectedExecutionException` đều có nghĩa “ứng dụng đang shutdown”; hãy ghi nhận trạng thái và chính sách rejection cụ thể.

### 6.1. Dừng producer trước khi shutdown

Nếu producer vẫn tiếp tục submit trong khi owner gọi shutdown, một số tác vụ có thể được nhận trước thời điểm shutdown, số khác bị từ chối. Đây là race ở **ranh giới tiếp nhận công việc**.

Quy trình dừng nên chặn request mới trước, đợi producer đang xử lý kết thúc hoặc chuyển trạng thái, rồi mới shutdown executor. Nếu hệ thống chấp nhận từ chối request đang đến trong giai đoạn dừng, hãy trả lỗi hoặc trạng thái retry rõ ràng cho caller.

## 7. Shutdown và Future: đừng nhầm executor đã dừng với mọi kết quả đã được thu thập

`shutdown()` cho phép các tác vụ đã được chấp nhận chạy xong, nhưng không tự động gọi `Future.get()` để lấy kết quả hoặc exception của từng tác vụ.

```java
ExecutorService executor = Executors.newFixedThreadPool(2);
Future<Integer> future = executor.submit(new Callable<Integer>() {
    public Integer call() {
        return 42;
    }
});

executor.shutdown();

try {
    Integer result = future.get();
    System.out.println(result);
} catch (java.util.concurrent.ExecutionException ex) {
    // Task đã chạy nhưng thất bại.
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
}
```

`awaitTermination()` chỉ báo executor đã terminated; nó không tự ném lại exception từ các task đã submit. Nếu cần biết một tác vụ thành công hay thất bại, theo dõi `Future` và gọi `get()` theo chính sách ứng dụng.

### 7.1. cancel không thay thế shutdown

- `Future.cancel(false)` yêu cầu hủy nếu task chưa bắt đầu; không yêu cầu interrupt task đang chạy.
- `Future.cancel(true)` có thể yêu cầu interrupt thread đang chạy task.
- `cancel()` tác động tới một tác vụ cụ thể; `shutdown()` tác động tới việc tiếp nhận và vòng đời toàn executor.
- Task phải hợp tác với interruption nếu cần dừng nhanh và giải phóng tài nguyên đúng cách.

Nếu một tác vụ bị hủy, `Future.get()` có thể ném `CancellationException`. Nếu task thất bại khi thực thi, `get()` ném `ExecutionException`. Các trạng thái này cần được phân biệt khi tổng hợp kết quả shutdown.

### 7.2. Tác vụ submit nhưng bị lấy khỏi queue bởi shutdownNow

`shutdownNow()` trả các tác vụ chưa bắt đầu. Nếu tác vụ được submit qua `submit()`, executor thường xếp một wrapper như `FutureTask` vào work queue. Khi wrapper bị lấy ra và không được chạy, `Future` tương ứng có thể không tự chuyển sang trạng thái cancelled.

Nếu ứng dụng cần chờ hoặc thông báo trạng thái của mọi future, phải quản lý danh sách future và chính sách hủy riêng; không giả định chỉ cần gọi `shutdownNow()` là mọi `Future.get()` đều sẽ kết thúc. Đặc biệt, không chờ vô hạn trên future của tác vụ đã bị lấy khỏi queue nhưng chưa được hoàn tất/hủy.

## 8. try-with-resources với ExecutorService từ Java 19

Từ Java 19, `ExecutorService` mở rộng `AutoCloseable` và cung cấp `close()`. Vì vậy có thể dùng try-with-resources:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

class ScopedExecutor {
    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newFixedThreadPool(2)) {
            Future<Integer> result = executor.submit(() -> 6 * 7);
            System.out.println(result.get()); // 42
        }
        // close() đã thực hiện orderly shutdown và chờ executor kết thúc.
    }
}
```

`close()` thực hiện orderly shutdown và chờ các tác vụ đã được submit hoàn tất, sau đó executor terminated. Nếu thread gọi `close()` bị interrupt trong lúc chờ, phương thức tiếp tục chờ cho tới khi hoàn tất rồi khôi phục trạng thái interrupt của thread theo hợp đồng API.

Đây là lựa chọn gọn cho executor **được tạo và sở hữu ngay trong một phạm vi lexical ngắn**. Có hai điểm cần nhớ:

- `close()` không nhận timeout. Nếu task không bao giờ kết thúc hoặc không hợp tác với cơ chế dừng, việc rời try-with-resources có thể chờ rất lâu.
- Không dùng try-with-resources để đóng một executor dùng chung do container hoặc thành phần khác sở hữu; đóng tài nguyên mượn sẽ phá vỡ hợp đồng của owner.

Với JDK 5 đến JDK 18, `ExecutorService` chưa có `close()`/`AutoCloseable`; dùng `shutdown()` kết hợp `awaitTermination()` và chính sách escalation như phần 4.

## 9. ExecutorService và các executor chuyên biệt

Quy tắc sở hữu vẫn áp dụng cho các factory method và implementation khác nhau:

| Executor | Cách dùng phổ biến | Trách nhiệm lifecycle |
| --- | --- | --- |
| `newSingleThreadExecutor()` | Tuần tự hóa tác vụ trên một worker | Owner shutdown sau khi producer dừng |
| `newFixedThreadPool(n)` | Giới hạn số worker đồng thời | Owner shutdown; lưu ý queue mặc định không giới hạn logic |
| `newCachedThreadPool()` | Tái sử dụng worker và có thể mở rộng theo tải | Owner shutdown; theo dõi khả năng tạo nhiều thread khi tải tăng |
| `newScheduledThreadPool(n)` | Lập lịch tác vụ định kỳ hoặc trì hoãn | Owner quản lý cả policy của tác vụ đã schedule khi shutdown |
| `ThreadPoolExecutor` tự cấu hình | Kiểm soát worker, queue và rejection policy | Owner quản lý cấu hình và shutdown |

Không chọn executor chỉ dựa trên tên. Ví dụ, `newFixedThreadPool(n)` giới hạn số thread hoạt động nhưng dùng queue không giới hạn logic; nó không tự tạo backpressure khi producer gửi nhanh hơn consumer. Nếu cần giới hạn lượng công việc chờ, cân nhắc `ThreadPoolExecutor` với bounded queue và rejection policy phù hợp.

Với `ScheduledThreadPoolExecutor`, cần xem chính sách shutdown dành cho delayed task và periodic task. Mặc định, delayed task đã được lên lịch có thể tiếp tục sau shutdown, còn periodic task không tiếp tục sau shutdown; các policy này có thể được cấu hình lại. Vì vậy, một delayed task vẫn có thể ảnh hưởng đến thời gian dừng nếu ứng dụng giữ policy mặc định. Cấu hình policy phải phù hợp với yêu cầu vận hành; không giả định mọi executor đều drain công việc theo cùng một cách.

## 10. Các lỗi lifecycle thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Không gọi shutdown cho executor do ứng dụng tạo | Worker thread có thể giữ tài nguyên và ngăn tiến trình thoát | Gắn executor với owner và lifecycle rõ ràng |
| Gọi shutdown ngay sau từng request | Các request sau bị từ chối | Dùng executor ở phạm vi phù hợp, đóng khi owner dừng |
| Thành phần mượn executor nhưng tự shutdown | Làm gián đoạn các thành phần dùng chung | Tách rõ owner và borrower |
| Nghĩ shutdown đợi tất cả task | Đóng resource khi task vẫn chạy | Gọi awaitTermination hoặc dùng close ở Java 19+ |
| Nghĩ shutdownNow giết thread ngay lập tức | Task không phản ứng interrupt vẫn chạy | Thiết kế task cooperative cancellation và kiểm tra kết quả chờ |
| Bỏ qua danh sách task chưa chạy | Công việc đã nhận có thể bị mất khi cưỡng chế dừng | Ghi nhận, hủy hoặc requeue theo hợp đồng bền vững |
| Nuốt InterruptedException | Mất tín hiệu dừng và có thể kéo dài shutdown | Truyền exception hoặc khôi phục interrupt |
| Không xử lý RejectedExecutionException | Request có thể tưởng đã được nhận nhưng thực tế bị từ chối | Xử lý trạng thái submit và phản hồi caller |
| Chỉ kiểm tra isShutdown | Nhầm executor đã terminated | Dùng awaitTermination/isTerminated |
| Dựa vào awaitTermination để biết task thành công | Không thu exception/result của từng Future | Theo dõi Future và gọi get khi cần |
| Dùng try-with-resources cho executor dùng chung | Đóng tài nguyên của owner khác | Chỉ close executor do scope hiện tại sở hữu |
| Giả định mọi executor có cùng chính sách drain | Scheduled task hoặc queue có thể có hành vi khác | Đọc policy của implementation cụ thể |

## 11. Ví dụ tổng hợp: dừng ứng dụng theo thứ tự

Ứng dụng có một service nhận request, một executor dùng chung và một client mà các task cần sử dụng. Thứ tự dừng an toàn có thể là:

1. Đổi trạng thái ứng dụng sang stopping để từ chối request mới.
2. Dừng nguồn phát task (HTTP listener, scheduler, message consumer hoặc producer).
3. Đợi các handler đang xử lý không còn submit task mới.
4. Gọi `shutdown()` trên executor do application runtime sở hữu.
5. Chờ task đã nhận hoàn tất bằng `awaitTermination()`.
6. Nếu hết hạn, gọi `shutdownNow()`, xử lý danh sách task chưa chạy và chờ thêm.
7. Chỉ sau khi executor đã terminated mới đóng client/database/resource mà task cần dùng.

```text
Stop ingress
    |
    v
Stop producers
    |
    v
Wait for in-flight submissions
    |
    v
ExecutorService.shutdown()
    |
    v
awaitTermination(timeout)
    |
    +---- terminated ----> Close task dependencies
    |
    +---- timeout -------> shutdownNow()
                              |
                              v
                        await again
                              |
                   +----------+----------+
                   |                     |
               terminated          still running
                   |                     |
                   v                     v
             Close resources      Report incomplete stop;
                                  keep dependencies safe
```

Không có một cách đóng executor nào có thể đảm bảo an toàn nếu task giữ tài nguyên vô thời hạn hoặc bỏ qua interruption. Đó là lý do task cần timeout cho I/O, giới hạn thời gian cho thao tác bên ngoài và điểm kiểm tra interrupt phù hợp.

## 12. Bài tập thực hành

### Bài 1 — shutdown có chờ không?

```java
ExecutorService executor = Executors.newFixedThreadPool(2);
executor.submit(new Runnable() {
    public void run() {
        performSlowWork();
    }
});
executor.shutdown();
System.out.println(executor.isShutdown());
System.out.println(executor.isTerminated());
```

**Câu hỏi:** `isShutdown()` có thể là `true` trong khi `isTerminated()` là `false` không?

**Đáp án:** có. `shutdown()` ngừng nhận tác vụ mới nhưng không chờ tác vụ đang chạy. `isTerminated()` chỉ thành `true` khi mọi tác vụ đã hoàn tất và executor đã kết thúc.

### Bài 2 — Ai có quyền shutdown?

`OrderService` và `EmailService` được inject cùng một `ExecutorService` từ `ApplicationRuntime`. Sau khi gửi một email, `EmailService` gọi `executor.shutdown()`.

**Câu hỏi:** thiết kế này có vấn đề gì?

**Đáp án:** `EmailService` chỉ mượn executor dùng chung, không sở hữu lifecycle. Shutdown ở đây làm `OrderService` không thể submit tác vụ tiếp theo. `ApplicationRuntime` phải là owner và shutdown khi ứng dụng dừng.

### Bài 3 — shutdownNow có đảm bảo task dừng?

Một task chạy vòng lặp vô hạn và không kiểm tra interrupt. Owner gọi `shutdownNow()` rồi thấy `isShutdown() == true`.

**Câu hỏi:** có thể kết luận executor đã terminated không?

**Đáp án:** không. `shutdownNow()` chỉ cố gắng interrupt worker; task bỏ qua interrupt có thể tiếp tục chạy. Cần chờ `awaitTermination()`, thiết kế task hợp tác dừng và kiểm tra `isTerminated()`.

### Bài 4 — Future nào có thể không hoàn tất?

Một tác vụ được submit vào queue nhưng chưa bắt đầu. Owner gọi `shutdownNow()` và nhận tác vụ đó trong danh sách trả về.

**Câu hỏi:** có nên mặc định `Future.get()` tương ứng sẽ tự kết thúc không?

**Đáp án:** không. Tác vụ chưa được chạy có thể đã bị lấy khỏi queue mà future chưa được hoàn tất/cancel. Nếu cần trạng thái cho caller, owner phải quản lý future và chính sách cancel/requeue rõ ràng.

### Bài 5 — Chọn cách đóng

Một chương trình ngắn tự tạo một executor, submit vài tác vụ rồi cần đợi chúng hoàn tất. Một service dài hạn lại nhận executor dùng chung từ container.

**Đáp án:** chương trình ngắn có thể dùng try-with-resources với `ExecutorService` từ Java 19+, hoặc `shutdown()`/`awaitTermination()` trên JDK cũ. Service dài hạn chỉ mượn executor; container/application owner chịu trách nhiệm đóng nó.

## Ghi nhớ

- Mỗi `ExecutorService` cần có **owner** rõ ràng. Thành phần chỉ mượn executor không tự ý shutdown tài nguyên dùng chung.
- `shutdown()` ngừng nhận task mới nhưng để task đã nhận tiếp tục; nó không chờ task hoàn tất.
- `shutdownNow()` yêu cầu interrupt worker và trả các task chưa bắt đầu; nó không cưỡng chế giết thread.
- `awaitTermination()` chờ executor terminated sau shutdown và trả boolean theo timeout; `isShutdown()` khác `isTerminated()`.
- Dừng ứng dụng theo thứ tự: stop ingress/producers, shutdown, await, escalation khi cần, rồi mới đóng dependency mà task sử dụng.
- Xử lý interruption, rejection, task chưa chạy và trạng thái Future theo hợp đồng; không giả định shutdown tự thu kết quả hoặc exception.
- Từ Java 19, `ExecutorService` hỗ trợ `AutoCloseable`/try-with-resources cho executor có ownership cục bộ. Không close executor được chia sẻ hoặc quản lý bởi container.
