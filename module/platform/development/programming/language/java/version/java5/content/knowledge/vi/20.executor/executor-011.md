# Tác vụ chưa chạy và tác vụ đang chạy khi dừng bộ thực thi

## 1. Dừng Executor không đồng nghĩa với dừng mọi tác vụ ngay lập tức

Trong Java, `ExecutorService` quản lý việc tiếp nhận và thực thi các tác vụ bất đồng bộ. Khi ứng dụng cần kết thúc, cần phân biệt ít nhất ba nhóm: tác vụ đã hoàn tất, tác vụ đang chạy và tác vụ đã được gửi nhưng còn nằm trong hàng đợi. Hai phương thức `shutdown()` và `shutdownNow()` có hợp đồng khác nhau đối với các nhóm này.

Đây là kiến thức từ hệ API đồng thời được giới thiệu trong Java 5 và vẫn áp dụng trong Java hiện đại. Một quy trình tắt executor đúng cần xác định có cho phép công việc đang chờ hoàn tất hay không, có yêu cầu tác vụ đang chạy dừng sớm hay không, và cần chờ bao lâu trước khi ứng dụng kết thúc.

Sau bài học, bạn có thể:

- Phân biệt `shutdown()`, `shutdownNow()` và `awaitTermination()`.
- Xác định điều gì xảy ra với tác vụ đang chạy và tác vụ chưa bắt đầu.
- Hiểu vì sao interrupt là tín hiệu hợp tác, không phải lệnh cưỡng bức kết thúc luồng.
- Xử lý danh sách tác vụ chưa chạy mà `shutdownNow()` trả về.
- Tránh để `Future` của tác vụ bị lấy khỏi queue nhưng vẫn ở trạng thái chưa hoàn tất.
- Viết quy trình graceful shutdown có thời hạn và fallback sang dừng khẩn cấp.

## 2. Vòng đời của ExecutorService

`ExecutorService` có hai nhóm hành động chính: gửi tác vụ và quản lý vòng đời. Khi bắt đầu tắt, executor không còn nhận công việc mới. Tuy nhiên, cách xử lý công việc đã gửi phụ thuộc phương thức tắt được gọi.

| Trạng thái/khái niệm | Ý nghĩa |
| --- | --- |
| Đang hoạt động | Executor nhận tác vụ mới và thực thi các tác vụ đã nhận |
| Đã gọi `shutdown()` | Không nhận tác vụ mới; các tác vụ đã gửi trước đó vẫn được thực thi |
| Đã gọi `shutdownNow()` | Cố gắng ngắt tác vụ đang chạy, ngừng xử lý tác vụ chờ và trả về danh sách tác vụ chưa bắt đầu |
| Đã kết thúc | Executor không còn tác vụ đang chạy hoặc chờ; `isTerminated()` trả về `true` |

Các phương thức kiểm tra:

- `isShutdown()` trả về `true` sau khi executor bắt đầu quá trình shutdown, kể cả khi một số tác vụ vẫn đang chạy.
- `isTerminated()` chỉ trả về `true` khi quá trình tắt đã hoàn tất và không còn tác vụ nào đang thực thi.
- `awaitTermination(timeout, unit)` chờ executor kết thúc trong thời hạn; trả về `true` nếu đã kết thúc, `false` nếu hết thời hạn trước khi kết thúc. Phương thức có thể ném `InterruptedException`.

`shutdown()` và `shutdownNow()` **không phải** phương thức chờ. Nếu cần biết tác vụ đã hoàn tất trước khi ứng dụng rời khỏi giai đoạn tắt, hãy dùng `awaitTermination()` hoặc chờ từng `Future` theo hợp đồng phù hợp.

## 3. shutdown(): dừng nhận việc mới, hoàn tất việc đã nhận

`shutdown()` bắt đầu **orderly shutdown**:

1. Executor không nhận tác vụ mới nữa.
2. Các tác vụ đã gửi trước đó, kể cả tác vụ còn trong hàng đợi, vẫn được thực thi.
3. Các tác vụ đang chạy được phép tiếp tục cho tới khi hoàn tất.
4. Executor chỉ chuyển sang trạng thái terminated sau khi toàn bộ công việc đã nhận hoàn tất.

Ví dụ:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class OrderlyShutdownDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);

        executor.execute(() -> System.out.println("task A"));
        executor.execute(() -> System.out.println("task B"));
        executor.execute(() -> System.out.println("task C"));

        executor.shutdown();

        // Các task A, B, C đã được nhận vẫn được xử lý.
        // Task gửi sau shutdown sẽ bị từ chối.
        System.out.println(executor.isShutdown()); // true
    }
}
```

Thứ tự in ra của ba tác vụ không được bảo đảm theo thứ tự submit vì pool có hai worker. Điều được bảo đảm là các tác vụ đã được executor nhận trước khi shutdown vẫn có cơ hội chạy và hoàn tất theo hợp đồng orderly shutdown.

Gửi thêm tác vụ sau khi đã shutdown thường dẫn tới `RejectedExecutionException` với chính sách từ chối mặc định. Với `ThreadPoolExecutor`, ứng dụng có thể cấu hình `RejectedExecutionHandler`; vì vậy cần hiểu chính sách từ chối thực tế của pool.

### 3.1. Tác vụ đang chạy không bị interrupt bởi shutdown()

`shutdown()` không yêu cầu worker đang thực thi dừng ngay. Nếu một tác vụ chạy lâu, executor có thể ở trạng thái shutdown trong một khoảng thời gian đáng kể:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

executor.execute(() -> {
    try {
        Thread.sleep(2_000);
        System.out.println("Task completed");
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
    }
});

executor.shutdown(); // Không tự interrupt tác vụ đang chạy
```

Đây là các câu lệnh minh họa trong một phương thức. `shutdown()` cho phép tác vụ hoàn tất theo luồng xử lý bình thường. Nếu tác vụ bị interrupt bởi một nguồn khác, nó vẫn cần xử lý interrupt theo hợp đồng riêng.

## 4. shutdownNow(): yêu cầu dừng sớm và thu hồi tác vụ đang chờ

`shutdownNow()` cố gắng dừng executor nhanh hơn:

1. Không nhận tác vụ mới.
2. Cố gắng dừng các tác vụ đang thực thi, thường bằng cách interrupt các worker thread.
3. Ngừng xử lý các tác vụ đang chờ trong queue.
4. Trả về một `List<Runnable>` chứa các tác vụ **chưa bắt đầu thực thi** tại thời điểm được thu hồi khỏi hàng đợi.

Ví dụ:

```java
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ImmediateShutdownDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        executor.execute(() -> {
            try {
                Thread.sleep(10_000);
            } catch (InterruptedException ex) {
                System.out.println("Running task received interrupt");
                Thread.currentThread().interrupt();
            }
        });

        executor.execute(() -> System.out.println("queued task A"));
        executor.execute(() -> System.out.println("queued task B"));

        List<Runnable> neverStarted = executor.shutdownNow();
        System.out.println("Tasks returned: " + neverStarted.size());
    }
}
```

Pool có một worker nên tại thời điểm gọi `shutdownNow()`, một tác vụ có thể đang chạy và các tác vụ còn lại có thể vẫn đang chờ. Tác vụ đang chạy nhận yêu cầu interrupt; những tác vụ chưa bắt đầu và được lấy khỏi queue được trả về trong danh sách. Do lịch chạy đồng thời, ví dụ không nên giả định chính xác một số lượng tác vụ trả về trên mọi lần thực thi.

**Giá trị trả về không phải danh sách các tác vụ đã bị hủy thành công.** Nó là danh sách các tác vụ chưa bắt đầu mà executor không tiếp tục xử lý. Ứng dụng có thể ghi log, đưa chúng sang cơ chế xử lý khác hoặc đánh dấu nghiệp vụ là chưa thực hiện.

### 4.1. shutdownNow() không chờ các worker kết thúc

Tên phương thức có chữ “Now” không có nghĩa mọi worker đã dừng ngay khi phương thức trả về. `shutdownNow()` chỉ thực hiện nỗ lực dừng và trả về danh sách đang chờ. Tác vụ đang chạy có thể vẫn tiếp tục nếu không phản hồi interrupt.

Muốn chờ kết thúc sau yêu cầu dừng, tiếp tục gọi:

```java
executor.shutdownNow();
boolean terminated = executor.awaitTermination(
        5, java.util.concurrent.TimeUnit.SECONDS);
if (!terminated) {
    System.err.println("Executor vẫn chưa kết thúc");
}
```

`awaitTermination()` không tự gửi interrupt. Nó chỉ chờ trạng thái kết thúc trong khoảng thời gian đã cho.

## 5. Bảng so sánh tác vụ đang chạy và chưa chạy

| Tình trạng khi gọi | `shutdown()` | `shutdownNow()` |
| --- | --- | --- |
| Tác vụ đã hoàn tất | Giữ nguyên kết quả đã hoàn tất | Giữ nguyên kết quả đã hoàn tất |
| Tác vụ đang chạy | Được phép tiếp tục tới khi hoàn tất | Worker được yêu cầu interrupt; tác vụ có thể dừng hoặc tiếp tục tùy cách xử lý interrupt |
| Tác vụ đã submit nhưng còn trong queue | Tiếp tục được thực thi | Bị thu hồi khỏi queue nếu chưa bắt đầu; xuất hiện trong danh sách trả về |
| Tác vụ gửi sau khi bắt đầu shutdown | Bị từ chối theo chính sách executor | Bị từ chối theo chính sách executor |
| Chờ toàn bộ executor kết thúc | Dùng `awaitTermination()` | Cũng dùng `awaitTermination()` sau yêu cầu dừng |

Có một ranh giới cạnh tranh: worker có thể lấy một tác vụ khỏi queue và bắt đầu chạy đúng lúc luồng khác gọi `shutdownNow()`. Khi đó tác vụ có thể được xem là đang chạy và nhận interrupt thay vì xuất hiện trong danh sách trả về. Không nên dựa vào một lịch chạy chính xác để viết logic nghiệp vụ.

## 6. Interrupt là tín hiệu hợp tác

Java không cung cấp một cách an toàn để cưỡng bức giết một luồng đang chạy tùy ý. `shutdownNow()` thường sử dụng `Thread.interrupt()` để yêu cầu worker dừng. Interrupt không tự kết thúc tác vụ; mã tác vụ phải phản hồi tín hiệu đó.

Một số API chờ có thể ném `InterruptedException`, ví dụ:

- `Thread.sleep(...)`, `Object.wait(...)`, `Thread.join(...)`.
- `BlockingQueue.take()` và các thao tác chờ tương tự.
- `Lock.lockInterruptibly()` và một số API đồng bộ khác.

Khi interrupt xảy ra trong những thao tác này, exception thường được ném và trạng thái interrupt của thread bị xóa. Tác vụ cần quyết định dừng, truyền exception lên hoặc khôi phục trạng thái interrupt khi không thể truyền exception.

### 6.1. Tác vụ phản hồi interrupt đúng cách

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class InterruptibleTaskDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        executor.execute(() -> {
            try {
                while (!Thread.currentThread().isInterrupted()) {
                    doOneUnitOfWork();
                }
            } finally {
                releaseResources();
            }
        });

        executor.shutdownNow();
    }

    static void doOneUnitOfWork() {
        // Một bước xử lý ngắn, có thể kiểm tra trạng thái giữa các bước.
    }

    static void releaseResources() {
        // Đóng tài nguyên do tác vụ sở hữu.
    }
}
```

Tác vụ kiểm tra trạng thái interrupt tại ranh giới công việc và thoát vòng lặp. `finally` giải phóng tài nguyên dù tác vụ kết thúc bình thường hay do interrupt.

Nếu tác vụ chờ bằng API ném `InterruptedException`, có thể xử lý như sau:

```java
try {
    blockingOperation();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return; // Kết thúc tác vụ sau khi khôi phục cờ interrupt
}
```

Nếu phương thức bao quanh có thể khai báo `throws InterruptedException`, lựa chọn tốt thường là truyền exception lên để tầng gọi quyết định. Với một `Runnable` không thể khai báo checked exception, khôi phục cờ interrupt rồi kết thúc là cách phổ biến khi không thể truyền tiếp.

### 6.2. Không nuốt interrupt

Đoạn sau là lỗi thiết kế:

```java
try {
    Thread.sleep(1_000);
} catch (InterruptedException ignored) {
    // Tiếp tục làm việc như chưa có gì xảy ra
}
```

Khi bỏ qua interrupt, tác vụ có thể tiếp tục chạy trong khi executor đang cố kết thúc. Nếu mọi tác vụ đều làm như vậy, `shutdownNow()` không thể bảo đảm executor chấm dứt.

Không dùng `Thread.stop()` để thay thế interrupt. Cách cưỡng bức kết thúc luồng kiểu cũ không an toàn cho invariant và tài nguyên dùng chung, và API này đã bị deprecated từ lâu.

## 7. Xử lý các tác vụ chưa bắt đầu được trả về

Giá trị trả về của `shutdownNow()` có kiểu `List<Runnable>`. Ứng dụng cần quyết định cách xử lý danh sách này:

- Ghi log hoặc đo lường số tác vụ bị bỏ lại.
- Đưa tác vụ sang một executor khác nếu nghiệp vụ cho phép và tác vụ còn hợp lệ.
- Lưu lại thông tin để retry sau khi khởi động lại.
- Đánh dấu yêu cầu nghiệp vụ chưa hoàn thành để tầng trên xử lý.
- Hủy các đối tượng `Future` tương ứng nếu ứng dụng đang quản lý chúng.

Không phải mọi `Runnable` trong danh sách đều là đối tượng tác vụ gốc mà caller đã truyền vào. Khi gọi `submit()`, executor thường bọc `Runnable` hoặc `Callable` trong một đối tượng thực thi như `FutureTask`. Vì vậy, không nên ép kiểu mù quáng về lớp nghiệp vụ.

### 7.1. Lưu ý quan trọng với Future của tác vụ chưa chạy

Với `ThreadPoolExecutor` và cách triển khai `submit()` thông thường của `AbstractExecutorService`, tác vụ submit được bọc thành một `RunnableFuture` (thường là `FutureTask`) rồi đặt vào queue. Nếu `shutdownNow()` thu hồi wrapper đó trước khi nó được chạy, đừng giả định `Future` mà caller giữ tự động chuyển sang trạng thái cancelled hoặc completed. Một `Future` vẫn ở trạng thái chưa hoàn tất có thể khiến `get()` chờ mãi.

Nếu ứng dụng cần quản lý các Future này, phải chủ động hủy những Future tương ứng. Ví dụ dưới đây minh họa khi executor trả về các wrapper có triển khai `Future`:

```java
import java.util.List;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadPoolExecutor;

static void cancelReturnedFutures(ThreadPoolExecutor executor) {
    List<Runnable> neverStarted = executor.shutdownNow();

    for (Runnable task : neverStarted) {
        if (task instanceof Future<?>) {
            ((Future<?>) task).cancel(false);
        }
    }
}
```

Đây là cách xử lý phù hợp với những tác vụ được executor biểu diễn bằng `RunnableFuture` có thể kiểm tra. Không áp dụng phép ép kiểu này như một bảo đảm chung cho mọi triển khai `ExecutorService` tùy biến; hãy kiểm tra loại wrapper và giữ một cơ chế ánh xạ task ID/Future nếu ứng dụng cần theo dõi từng tác vụ.

Nếu caller giữ các `Future` riêng, một phương án rõ ràng hơn là quản lý danh sách pending trong tầng điều phối và gọi `cancel(false)` cho các tác vụ đã biết chưa bắt đầu. `cancel(true)` có thể yêu cầu interrupt tác vụ đang chạy; nó không bảo đảm code tác vụ sẽ phản hồi.

### 7.2. Tác vụ được trả về không nên bị chạy lại tùy tiện

Danh sách `Runnable` trả về không có nghĩa tất cả tác vụ có thể an toàn chuyển sang executor khác:

- Tác vụ có thể chứa trạng thái mutable đã thay đổi trước khi được đưa vào queue.
- Tác vụ có thể phụ thuộc vào thứ tự với các tác vụ khác.
- Tác vụ có thể đã hết hạn hoặc đã bị hủy về mặt nghiệp vụ.
- Tác vụ có thể là wrapper nội bộ hoặc FutureTask đã có trạng thái riêng.

Nếu cần retry bền vững, hãy lưu **mô tả công việc nghiệp vụ** (ID, input, trạng thái, số lần thử) tách khỏi đối tượng Runnable tạm thời, rồi tạo tác vụ mới theo chính sách retry có kiểm soát.

## 8. Quy trình graceful shutdown có thời hạn

Trong ứng dụng server hoặc worker, cách thông dụng là:

1. Gọi `shutdown()` để ngừng nhận việc mới và cho việc đã nhận hoàn tất.
2. Gọi `awaitTermination()` trong một khoảng thời gian hữu hạn.
3. Nếu hết thời gian mà executor chưa kết thúc, gọi `shutdownNow()` để yêu cầu dừng sớm.
4. Chờ thêm một khoảng thời gian ngắn để worker phản hồi interrupt.
5. Nếu vẫn chưa kết thúc, ghi nhận tình trạng và điều tra tác vụ không phản hồi; không tuyên bố đã dừng thành công.

Ví dụ helper:

```java
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public final class ExecutorShutdown {
    private ExecutorShutdown() {
    }

    public static void stop(ExecutorService executor) {
        executor.shutdown(); // Graceful: hoàn tất việc đã nhận

        try {
            if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
                List<Runnable> neverStarted = executor.shutdownNow();
                System.err.println("Tasks not started: " + neverStarted.size());

                if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                    System.err.println("Executor did not terminate");
                }
            }
        } catch (InterruptedException ex) {
            List<Runnable> neverStarted = executor.shutdownNow();
            System.err.println("Shutdown interrupted; tasks not started: "
                    + neverStarted.size());
            Thread.currentThread().interrupt();
        }
    }
}
```

Helper trên có chủ đích:

- Không chặn vô thời hạn ở bước chờ đầu tiên.
- Chỉ gọi `shutdownNow()` khi graceful shutdown không hoàn tất trong 30 giây hoặc luồng điều phối bị interrupt.
- Khôi phục trạng thái interrupt của luồng điều phối sau khi xử lý.
- Ghi nhận tác vụ chưa bắt đầu để tầng ứng dụng có thể quyết định bước tiếp theo.

Trong hệ thống thật, thời hạn 30 và 10 giây cần được chọn theo SLA và thời gian dọn dẹp tài nguyên. Không sao chép các con số ví dụ như một mặc định cho mọi dịch vụ.

### 8.1. Dùng trong finally

Một executor do phương thức tạo và sở hữu nên được tắt trong `finally` hoặc cơ chế quản lý tài nguyên tương ứng:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);
try {
    // submit các tác vụ
} finally {
    ExecutorShutdown.stop(executor);
}
```

Nếu executor được inject từ bên ngoài hoặc được chia sẻ giữa nhiều thành phần, thành phần sử dụng **không tự ý shutdown** nó; quyền sở hữu vòng đời thuộc về nơi tạo/quản lý executor.

Java hiện đại còn cung cấp `ExecutorService.close()` từ Java 19 để dùng với try-with-resources trong các trường hợp phù hợp. API này thực hiện orderly shutdown và chờ hoàn tất theo hợp đồng của nó; nếu ứng dụng cần thời hạn shutdown riêng hoặc chính sách fallback cụ thể, helper với `shutdown()`/`awaitTermination()`/`shutdownNow()` vẫn hữu ích. Không áp dụng `close()` cho mã cần tương thích với Java 5.

## 9. Các tình huống thực tế

### 9.1. Ứng dụng CLI hoàn tất công việc rồi thoát

Nếu chương trình gửi một nhóm tác vụ hữu hạn và muốn chờ kết quả, có thể gọi `shutdown()` sau khi gửi xong, sau đó chờ `Future.get()` hoặc `awaitTermination()`. Không cần `shutdownNow()` nếu không có yêu cầu hủy công việc.

### 9.2. Dịch vụ nhận tín hiệu dừng

Khi nhận tín hiệu dừng từ môi trường chạy, dịch vụ thường ngừng nhận request mới trước, sau đó chờ request đang xử lý hoàn tất trong thời hạn. Nếu quá hạn, yêu cầu interrupt các worker và xử lý request chưa bắt đầu theo chính sách nghiệp vụ. Một request bị bỏ khỏi queue có thể cần được báo lỗi, retry hoặc đưa lại vào hệ thống bền vững.

### 9.3. Tác vụ chạy nền có vòng lặp dài

Một tác vụ chạy vòng lặp vô hạn phải có điểm kiểm tra trạng thái dừng hoặc gọi các API interruptible. Nếu không, `shutdownNow()` có thể gửi interrupt nhưng worker không bao giờ thoát, khiến executor không thể terminated.

### 9.4. Tác vụ có I/O hoặc tài nguyên ngoài

Interrupt không bảo đảm hủy mọi I/O tùy ý. Cần đọc hợp đồng của API đang dùng, đặt timeout, đóng tài nguyên theo đúng quyền sở hữu và thiết kế cancellation riêng nếu thao tác ngoài JVM có thể tiếp tục sau khi thread bị interrupt.

## 10. Những hiểu lầm thường gặp

| Hiểu lầm | Hành vi đúng theo API |
| --- | --- |
| `shutdown()` dừng ngay các task đang chạy | Nó ngừng nhận task mới; task đã nhận vẫn được thực thi và hoàn tất |
| `shutdownNow()` giết mọi worker ngay lập tức | Nó chỉ nỗ lực interrupt worker; tác vụ phải hợp tác để dừng |
| `shutdownNow()` chờ tất cả task kết thúc | Nó trả về sau nỗ lực dừng và danh sách task chờ; dùng `awaitTermination()` để chờ |
| Danh sách trả về chứa các task đã chạy xong | Danh sách chứa task chưa bắt đầu thực thi mà executor thu hồi |
| Task chưa chạy chắc chắn có thể retry nguyên trạng | Cần kiểm tra trạng thái nghiệp vụ, wrapper và tính idempotent |
| `isShutdown()` nghĩa là executor đã kết thúc | Chỉ `isTerminated()` xác nhận đã kết thúc |
| `awaitTermination()` tự gọi shutdown | Nó chỉ chờ; caller phải gọi `shutdown()` hoặc `shutdownNow()` |
| Bắt `InterruptedException` rồi bỏ qua là an toàn | Có thể làm task không phản hồi shutdownNow; cần truyền tiếp hoặc khôi phục cờ interrupt |
| Future của task bị lấy khỏi queue chắc chắn đã cancelled | Không nên giả định; quản lý và hủy Future tương ứng nếu cần |
| Thành phần nào dùng executor cũng có quyền shutdown | Chỉ chủ sở hữu vòng đời executor nên quyết định dừng nó |

## 11. Bài tập tự kiểm tra

1. Tạo fixed thread pool có một worker, gửi ba tác vụ. So sánh trạng thái khi gọi `shutdown()` và khi gọi `shutdownNow()`.
2. Viết một task chờ bằng `Thread.sleep()`, gọi `shutdownNow()` và quan sát cách task nhận `InterruptedException`.
3. Viết một task cố ý bỏ qua interrupt. Vì sao `awaitTermination()` có thể trả về `false` sau timeout?
4. Thu thập danh sách `Runnable` trả về từ `shutdownNow()`. Giải thích vì sao đây là task chưa bắt đầu, không phải danh sách mọi task chưa hoàn tất.
5. Submit một `Callable` và giữ `Future`. Với `ThreadPoolExecutor`, xem xét tình huống FutureTask nằm trong queue bị thu hồi trước khi chạy; vì sao cần quản lý trạng thái Future?
6. Viết helper graceful shutdown gồm `shutdown()`, `awaitTermination()`, fallback `shutdownNow()` và khôi phục interrupt.
7. Phân tích quyền sở hữu vòng đời: một service nhận `ExecutorService` qua constructor có nên shutdown executor trong `close()` của chính nó không? Nêu điều kiện cần có.

## 12. Nguyên tắc áp dụng trong Java hiện đại

Khi dừng executor, hãy chọn chính sách theo mục tiêu nghiệp vụ:

- Dùng `shutdown()` nếu muốn hoàn tất mọi tác vụ đã nhận.
- Dùng `shutdownNow()` khi cần yêu cầu dừng sớm và thu hồi các tác vụ chưa bắt đầu.
- Dùng `awaitTermination()` để chờ trong thời hạn và biết executor đã thật sự kết thúc hay chưa.
- Viết task có khả năng phản hồi interrupt, giải phóng tài nguyên và không nuốt tín hiệu dừng.
- Xử lý danh sách tác vụ chưa chạy, đặc biệt khi chúng là wrapper của `Future`.
- Chỉ chủ sở hữu executor mới điều khiển vòng đời của nó.

Một quy trình tắt tốt phân biệt rõ **ngừng nhận việc**, **yêu cầu tác vụ đang chạy dừng**, **thu hồi tác vụ chưa chạy** và **xác nhận executor đã kết thúc**. Bốn việc này có API và thời điểm hoàn tất khác nhau; hiểu đúng từng bước giúp dịch vụ tắt có kiểm soát và tránh bỏ quên công việc.

## Tài liệu tham khảo

- [Java SE 25 API – ExecutorService.shutdown()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html#shutdown()) — orderly shutdown và xử lý các tác vụ đã gửi.
- [Java SE 25 API – ExecutorService.shutdownNow()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html#shutdownNow()) — nỗ lực interrupt tác vụ đang chạy và danh sách tác vụ chưa bắt đầu.
- [Java SE 25 API – ExecutorService.awaitTermination()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html#awaitTermination(long,java.util.concurrent.TimeUnit)) — chờ executor kết thúc trong thời hạn.
- [Java SE 25 API – Thread.interrupt()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html#interrupt()) — cơ chế interrupt hợp tác của Java thread.
- [Java SE 25 API – ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html) — hành vi queue, worker, shutdown và các tác vụ được trả về.
- [Java SE 25 API – Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html) — hủy tác vụ và trạng thái kết quả bất đồng bộ.
