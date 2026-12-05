# Quản lý vòng đời `ExecutorService`: `shutdown`, `shutdownNow` và `awaitTermination`

`ExecutorService` quản lý việc tiếp nhận và thực thi các task trên những worker thread. Khi ứng dụng không còn cần executor, phải **đóng vòng đời của nó một cách có chủ đích**: ngừng nhận công việc mới, cho các công việc đã gửi cơ hội hoàn tất, và nếu cần thì yêu cầu dừng những công việc đang chạy. Ba phương thức thường dùng là `shutdown()`, `shutdownNow()` và `awaitTermination(...)`.

- `shutdown()` bắt đầu **shutdown có trật tự**: không nhận task mới, nhưng tiếp tục xử lý những task đã được gửi.
- `shutdownNow()` yêu cầu **dừng ngay ở mức best-effort**: cố gắng interrupt task đang chạy và trả về các task chưa bắt đầu.
- `awaitTermination(timeout, unit)` chờ executor kết thúc trong thời hạn đã chỉ định; bản thân phương thức này **không khởi động shutdown**.

Bài thuộc chương **Executor** của module `JAVA_VERSION_JAVA5`. Các API trên là nền tảng của Java Concurrency từ Java 5 và vẫn được dùng trong Java hiện đại. Bài tập trung vào cách phối hợp ba phương thức, xử lý interrupt, tránh rò rỉ worker thread và lựa chọn cách đóng executor theo phiên bản JDK.

## 1. Vì sao phải quản lý vòng đời executor?

Một executor thường sở hữu một nhóm worker thread và có thể giữ hàng đợi task đang chờ. Nếu ứng dụng tạo executor nhưng không đóng khi không còn dùng, các worker có thể tiếp tục tồn tại, giữ tài nguyên và khiến ứng dụng khó kết thúc.

Ví dụ:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);
executor.submit(() -> performWork());
```

Sau khi gửi task, executor vẫn còn khả năng nhận công việc và quản lý worker. Hoàn tất một `Future` không đồng nghĩa executor tự đóng. Thành phần đã tạo và sở hữu executor cần xác định **khi nào ngừng nhận task** và **chờ worker kết thúc ra sao**.

Những tình huống cần đóng executor:

- Ứng dụng hoặc service bắt đầu dừng.
- Một component kết thúc vòng đời và không còn cần pool riêng.
- Một tác vụ batch đã gửi xong toàn bộ công việc.
- Một executor tạm thời được tạo để xử lý một giai đoạn công việc.

Nếu executor được inject từ bên ngoài hoặc được dùng chung bởi nhiều component, component sử dụng **không nên tự ý shutdown**. Vòng đời thuộc về thành phần sở hữu executor; nếu một consumer đóng executor dùng chung, các consumer khác có thể bị `RejectedExecutionException`.

## 2. Các trạng thái vòng đời cần hình dung

Có thể mô hình hóa vòng đời ở mức khái niệm như sau:

```text
                         shutdown()
        RUNNING ----------------------------> SHUTDOWN
          |                                      |
          | shutdownNow()                       | Tất cả task đã nhận
          v                                      | hoàn tất, queue rỗng
      STOP REQUESTED                             v
          |                                  TERMINATED
          | Các task đang chạy thực sự
          | kết thúc sau interrupt/yêu cầu dừng
          +------------------------------------>
```

Đây là sơ đồ khái niệm, không phải tên đầy đủ các trạng thái nội bộ của mọi triển khai `ExecutorService`.

Hai truy vấn thường dùng:

| API | Ý nghĩa |
| --- | --- |
| `isShutdown()` | Trả `true` sau khi đã gọi `shutdown()` hoặc `shutdownNow()` |
| `isTerminated()` | Trả `true` khi executor đã shutdown và mọi task đã hoàn tất |

`isShutdown()` không có nghĩa là worker đã dừng. Ngay sau khi gọi `shutdown()`, executor thường đã ở trạng thái shutdown nhưng vẫn đang chạy những task đã gửi. Chỉ khi `isTerminated()` trả `true` mới có thể kết luận executor đã kết thúc.

## 3. `shutdown()`: ngừng nhận task mới, hoàn tất task đã gửi

`shutdown()` khởi động quá trình shutdown có trật tự:

1. Executor từ chối các task mới gửi sau thời điểm shutdown.
2. Các task đã được chấp nhận trước đó vẫn có cơ hội được thực thi.
3. Executor kết thúc khi các task đã nhận hoàn tất và không còn task đang chạy.

```java
ExecutorService executor = Executors.newFixedThreadPool(2);

executor.submit(() -> System.out.println("Task A"));
executor.submit(() -> System.out.println("Task B"));

executor.shutdown();

System.out.println(executor.isShutdown()); // true
// Hai task đã gửi vẫn được xử lý.
```

`shutdown()` **không chờ** các task hoàn tất. Nó chỉ bắt đầu quá trình đóng. Nếu cần đợi, gọi thêm `awaitTermination(...)`.

Sau shutdown, lời gọi `execute(...)` hoặc `submit(...)` mới thường bị từ chối bằng `RejectedExecutionException`. Vì vậy, cần sắp xếp thứ tự: gửi đủ công việc trước, rồi mới shutdown.

Gọi `shutdown()` nhiều lần là an toàn theo hợp đồng API; lời gọi sau không khởi động lại executor và không làm executor nhận task mới.

## 4. `shutdownNow()`: yêu cầu dừng best-effort

`shutdownNow()` cố gắng dừng hoạt động đang diễn ra:

- Không nhận task mới.
- Cố gắng interrupt các worker thread đang thực thi task.
- Ngừng xử lý các task đang chờ trong hàng đợi.
- Trả về danh sách các task chưa bắt đầu thực thi.

```java
ExecutorService executor = Executors.newFixedThreadPool(2);

executor.submit(() -> {
    while (!Thread.currentThread().isInterrupted()) {
        doOneUnitOfWork();
    }
});

List<Runnable> neverStarted = executor.shutdownNow();
System.out.println("Task chưa chạy: " + neverStarted.size());
```

Tên `shutdownNow` dễ tạo cảm giác rằng mọi task sẽ dừng tức thì, nhưng đó **không phải bảo đảm**. Executor thường gửi interrupt tới worker; task phải hợp tác với interrupt. Một task bỏ qua interrupt, mắc kẹt trong thao tác không hỗ trợ interrupt hoặc chờ tài nguyên bên ngoài có thể tiếp tục chạy.

Giá trị trả về là các `Runnable` chưa bắt đầu. Với task gửi qua `submit`, phần tử trong danh sách có thể là wrapper nội bộ như `FutureTask`, không nhất thiết là object ban đầu mà ứng dụng đã truyền vào.

**Điểm cần nhớ:** `shutdownNow()` không đợi worker thực sự kết thúc. Muốn chờ, vẫn cần `awaitTermination(...)`.

## 5. `awaitTermination(...)`: chờ executor kết thúc có giới hạn

Chữ ký:

```java
boolean awaitTermination(long timeout, TimeUnit unit)
    throws InterruptedException;
```

Phương thức chờ tối đa thời hạn đã cho để executor kết thúc:

- Trả `true` nếu executor đã terminated trước khi hết thời gian.
- Trả `false` nếu hết thời gian mà executor chưa terminated.
- Ném `InterruptedException` nếu luồng đang chờ bị interrupt.

```java
executor.shutdown();

boolean terminated =
    executor.awaitTermination(30, TimeUnit.SECONDS);

if (terminated) {
    System.out.println("Executor đã kết thúc");
} else {
    System.out.println("Executor vẫn còn task");
}
```

`awaitTermination(...)` không tự gọi `shutdown()`. Nếu executor vẫn đang nhận task, nó có thể tiếp tục hoạt động và không có lý do để kết thúc. Mẫu thông thường là **gọi shutdown trước, sau đó mới chờ**.

Nên dùng timeout hữu hạn trong quá trình dừng service để ứng dụng có thể chuyển sang chính sách tiếp theo khi task không hoàn tất đúng hạn. Chờ vô hạn có thể làm quy trình dừng bị treo nếu task không bao giờ kết thúc.

## 6. Mẫu graceful shutdown rồi mới forced shutdown

Mẫu thường dùng trong ứng dụng là:

1. Gọi `shutdown()` để cho task đã nhận hoàn tất.
2. Chờ trong một khoảng thời gian.
3. Nếu chưa kết thúc, gọi `shutdownNow()` để yêu cầu dừng.
4. Chờ thêm một khoảng thời gian để xác nhận trạng thái.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public final class ExecutorShutdown {
    private ExecutorShutdown() {
    }

    public static void shutdownAndAwaitTermination(
            ExecutorService executor) {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
                    System.err.println("Executor chưa kết thúc sau yêu cầu dừng");
                }
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

Đây là mẫu phối hợp hai giai đoạn:

- **Graceful phase:** cho các task đã nhận hoàn tất tự nhiên trong 30 giây.
- **Forced phase:** nếu quá thời hạn, gửi yêu cầu interrupt và chờ thêm tối đa 30 giây.

Nếu lần chờ thứ hai vẫn trả `false`, executor còn task chưa kết thúc. Không nên báo rằng pool đã dừng; cần ghi nhận tình trạng, điều tra task đang chặn và áp dụng chính sách vận hành phù hợp.

Ví dụ trên dùng timeout minh họa. Trong service thật, thời hạn nên đến từ yêu cầu shutdown của ứng dụng, thời gian dừng của nền tảng triển khai và giới hạn của từng loại công việc.

## 7. Xử lý interrupt đúng cách

`awaitTermination(...)` có thể ném `InterruptedException`. Khi exception này được ném, trạng thái interrupt của luồng chờ đã bị xóa. Nếu phương thức không thể truyền exception lên tầng gọi, thường cần **khôi phục cờ interrupt**:

```java
try {
    if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
        executor.shutdownNow();
    }
} catch (InterruptedException e) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
```

Có hai lựa chọn hợp lệ tùy hợp đồng phương thức:

- Khai báo `throws InterruptedException` và để tầng gọi quyết định.
- Bắt exception, thực hiện cleanup cần thiết, sau đó gọi `Thread.currentThread().interrupt()` để không làm mất tín hiệu.

Không nên bắt `InterruptedException` rồi bỏ qua. Interrupt là tín hiệu hợp tác cho biết luồng nên dừng chờ hoặc bắt đầu quá trình kết thúc.

### Task cũng phải hợp tác với interrupt

`shutdownNow()` không thể buộc một task bất kỳ dừng ngay. Task dài hạn nên kiểm tra interrupt hoặc sử dụng API blocking có hỗ trợ interrupt:

```java
Runnable worker = () -> {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            doOneUnitOfWork();
        }
    } catch (RuntimeException e) {
        reportFailure(e);
        throw e;
    } finally {
        releaseResources();
    }
};
```

Nếu task gọi `Thread.sleep`, `BlockingQueue.take` hoặc một thao tác interruptible khác, nó có thể nhận `InterruptedException`. Khi task không thể truyền exception tiếp, có thể khôi phục cờ interrupt rồi thoát:

```java
Runnable pollingWorker = () -> {
    try {
        while (true) {
            String message = queue.take();
            process(message);
        }
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        // Thoát vòng lặp và để finally thực hiện cleanup.
    } finally {
        closeResources();
    }
};
```

Không dùng `Thread.stop()` để ép dừng worker. API này đã bị deprecated vì có thể dừng luồng tại thời điểm tùy ý, làm hỏng bất biến dữ liệu.

## 8. Các task chưa bắt đầu và `Future` tương ứng

`shutdownNow()` trả về danh sách `Runnable` chưa được bắt đầu. Một chi tiết quan trọng là **task chưa chạy không nhất thiết đã có `Future` ở trạng thái hoàn tất hoặc cancelled**.

Ví dụ, task được gửi bằng `submit(Callable)` thường được bọc trong `FutureTask`. Nếu task nằm trong hàng đợi và bị lấy ra bởi `shutdownNow()`, `Future` mà bên gọi đang giữ có thể vẫn chưa hoàn tất. Khi đó, gọi `get()` có thể chờ mãi nếu không có bước xử lý bổ sung.

Nếu ứng dụng cần bảo đảm mọi `Future` đều đi tới trạng thái kết thúc, hãy quản lý các future đã gửi và hủy những future chưa hoàn tất khi chính sách shutdown yêu cầu:

```java
List<Future<?>> futures = new ArrayList<>();

for (Callable<Result> task : tasks) {
    futures.add(executor.submit(task));
}

// Khi cần dừng:
List<Runnable> neverStarted = executor.shutdownNow();

for (Future<?> future : futures) {
    if (!future.isDone()) {
        future.cancel(false);
    }
}
```

Đoạn trên minh họa việc kết thúc trạng thái của các future còn chờ. `cancel(false)` không interrupt task đang chạy; nếu chính sách yêu cầu interrupt, có thể dùng `cancel(true)`. Cần cân nhắc race giữa task đang hoàn tất và thao tác cancel, cũng như tác dụng phụ của task đã bắt đầu.

Không nên mặc định danh sách do `shutdownNow()` trả về là đủ để xác định mọi công việc còn dang dở. Ứng dụng nên giữ registry hoặc cơ chế theo dõi task nếu cần báo cáo chính xác trạng thái nghiệp vụ.

## 9. Phân biệt shutdown executor và hủy một task

Đóng executor và hủy `Future` là hai phạm vi khác nhau:

| Thao tác | Phạm vi | Ý nghĩa |
| --- | --- | --- |
| `executor.shutdown()` | Toàn executor | Không nhận task mới; tiếp tục task đã nhận |
| `executor.shutdownNow()` | Toàn executor | Yêu cầu dừng worker và trả task chưa bắt đầu |
| `future.cancel(false)` | Một task đại diện bởi Future | Yêu cầu hủy task; không yêu cầu interrupt luồng đang chạy |
| `future.cancel(true)` | Một task đại diện bởi Future | Yêu cầu hủy task và có thể interrupt luồng đang chạy |
| `executor.awaitTermination(...)` | Toàn executor | Chờ executor kết thúc |
| `future.get()` | Một task | Chờ kết quả của task |

Nếu chỉ không cần một task cụ thể, có thể hủy `Future` của task đó mà không đóng executor dùng chung. Nếu toàn bộ component kết thúc và executor thuộc quyền sở hữu của component, mới thực hiện shutdown executor.

## 10. `ExecutorService.close()` trong Java hiện đại

Từ **Java 19**, `ExecutorService` triển khai `AutoCloseable`, nên có thể dùng try-with-resources:

```java
try (ExecutorService executor = Executors.newFixedThreadPool(2)) {
    Future<Integer> future = executor.submit(() -> 20 + 22);
    System.out.println(future.get()); // 42
}
```

Khi rời khỏi khối `try`, `close()` khởi động shutdown có trật tự và **chờ các task đã gửi hoàn tất**. Nếu luồng đóng bị interrupt trong lúc chờ, cơ chế đóng sẽ yêu cầu dừng mạnh hơn, tiếp tục chờ và khôi phục trạng thái interrupt theo hợp đồng của API.

Try-with-resources giúp tránh quên đóng executor trong đường đi bình thường hoặc khi có exception. Tuy nhiên:

- Chỉ dùng được với JDK 19 trở lên; dự án hỗ trợ JDK cũ hơn cần dùng `shutdown()` và `awaitTermination(...)`.
- `close()` có thể chờ lâu nếu task không kết thúc. Task phải có thời hạn, hỗ trợ interrupt hoặc có cách giải phóng tài nguyên.
- Nếu cần chính sách timeout và thông báo khi executor chưa dừng, cách đóng tường minh bằng `shutdown/awaitTermination/shutdownNow` giúp kiểm soát rõ hơn.
- Không đóng executor dùng chung mà component hiện tại không sở hữu.

`close()` không thay đổi hợp đồng của `Runnable`, `Callable` hay `Future`; nó là cách quản lý vòng đời executor thuận tiện hơn trong JDK hiện đại.

## 11. Chọn timeout và chính sách dừng theo loại công việc

Không nên dùng một timeout tùy ý cho mọi executor. Hãy dựa vào loại công việc:

| Loại task | Chính sách thường phù hợp |
| --- | --- |
| Task ngắn, CPU-bound | Graceful shutdown với timeout vừa đủ; task nên kiểm tra interrupt tại các ranh giới công việc |
| I/O có timeout | Đặt timeout ở API I/O; khi shutdown có thể interrupt và chờ phần cleanup |
| Worker đọc `BlockingQueue` | Interrupt hoặc tín hiệu kết thúc rõ ràng để thoát khỏi `take()` |
| Task giao dịch cần hoàn tất | Cho phép giai đoạn graceful đủ dài để hoàn tất hoặc rollback theo hợp đồng |
| Task có thể treo do dịch vụ ngoài | Timeout ở client/network và forced shutdown có giới hạn |
| Task định kỳ dài hạn | Hủy lịch chạy, ngừng nhận công việc mới và giải phóng tài nguyên theo chính sách scheduler |

`awaitTermination` chỉ đo thời gian chờ executor kết thúc; nó không áp đặt timeout lên từng task. Nếu một task gọi HTTP mà không có timeout, executor có thể không kết thúc dù đã gọi `shutdownNow()`. Timeout cần được đặt ở chính thao tác có thể chờ lâu.

## 12. Các lỗi thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| Chỉ gọi `shutdown()` rồi giả định worker đã dừng | `shutdown()` không chờ task hoàn tất | Gọi `awaitTermination(...)` khi cần xác nhận |
| Gọi `awaitTermination()` mà chưa shutdown | Executor vẫn có thể nhận task và tiếp tục sống | Gọi `shutdown()` trước |
| Dùng `shutdownNow()` như một lệnh ép dừng tức thì | Interrupt là cơ chế hợp tác | Thiết kế task hỗ trợ interrupt và timeout |
| Không kiểm tra kết quả `awaitTermination` | Executor có thể vẫn chưa terminated khi timeout | Xử lý nhánh `false`, thường yêu cầu `shutdownNow()` |
| Nuốt `InterruptedException` | Làm mất tín hiệu dừng của luồng hiện tại | Truyền tiếp hoặc khôi phục interrupt |
| Không quản lý task đang chờ sau `shutdownNow()` | `Future` tương ứng có thể vẫn chưa hoàn tất | Theo dõi và cancel future theo chính sách |
| Mỗi component tự shutdown pool dùng chung | Làm các component khác không gửi được task | Xác định rõ owner của executor |
| Chờ vô hạn trong lúc dừng service | Task treo có thể giữ ứng dụng không kết thúc | Dùng timeout và chính sách forced shutdown |
| Cho rằng `shutdownNow()` đã giải phóng mọi tài nguyên | Task có thể bỏ qua interrupt hoặc chờ I/O | Đặt timeout ở I/O, cleanup và theo dõi worker |
| Dùng API dừng luồng cưỡng bức đã deprecated | Có thể để trạng thái dùng chung không nhất quán | Dùng cooperative cancellation và interrupt |

## 13. Bài thực hành

### Bài 1: Dự đoán trạng thái

```java
ExecutorService executor = Executors.newSingleThreadExecutor();
executor.submit(() -> performWork());
executor.shutdown();

System.out.println(executor.isShutdown());
System.out.println(executor.isTerminated());
```

**Câu hỏi:** Có thể khẳng định cả hai dòng đều là `true` ngay sau `shutdown()` không?

**Đáp án:** Không. `isShutdown()` là `true` sau khi bắt đầu shutdown. `isTerminated()` chỉ là `true` khi task đã hoàn tất và executor đã kết thúc; ngay sau shutdown task có thể vẫn đang chạy.

### Bài 2: Chọn phương thức

Một service cần ngừng nhận task mới, nhưng cho các task đang xử lý hoàn tất trong 20 giây. Nên bắt đầu bằng API nào?

**Đáp án:** `shutdown()`, sau đó gọi `awaitTermination(20, TimeUnit.SECONDS)`. Nếu trả `false`, áp dụng chính sách tiếp theo, thường là `shutdownNow()` và chờ thêm có giới hạn.

### Bài 3: Vì sao task không dừng?

Một worker chạy vòng lặp vô hạn và không kiểm tra interrupt. Ứng dụng gọi `shutdownNow()` nhưng `awaitTermination` vẫn trả `false`.

**Đáp án:** `shutdownNow()` chỉ cố gắng interrupt worker; task phải hợp tác. Bổ sung kiểm tra `Thread.currentThread().isInterrupted()`, dùng thao tác interruptible phù hợp và đảm bảo cleanup.

### Bài 4: Ai được quyền shutdown?

Một executor được tạo ở tầng ứng dụng rồi inject vào ba service. Một service kết thúc một request và gọi `shutdown()`.

**Đáp án:** Sai quyền sở hữu. Service chỉ sử dụng executor dùng chung không nên đóng nó. Tầng tạo và quản lý vòng đời executor chịu trách nhiệm shutdown khi toàn bộ ứng dụng hoặc scope sở hữu kết thúc.

### Bài 5: `Future` của task chưa chạy

Một task gửi bằng `submit()` đang nằm trong queue. `shutdownNow()` trả task đó về danh sách chưa bắt đầu. Có thể mặc định `Future.get()` sẽ ném `CancellationException` không?

**Đáp án:** Không. Task bị lấy khỏi queue không nhất thiết đã chuyển `Future` sang trạng thái cancelled. Nếu cần mọi future kết thúc, ứng dụng phải quản lý và hủy các future còn pending theo chính sách của mình.

## 14. Quy tắc áp dụng trong Java hiện đại

1. Gọi `shutdown()` khi muốn **ngừng nhận task mới nhưng hoàn tất task đã gửi**.
2. Dùng `awaitTermination(timeout, unit)` để chờ có giới hạn và kiểm tra kết quả `true/false`; phương thức này không tự shutdown.
3. Dùng `shutdownNow()` như yêu cầu dừng best-effort; task cần hỗ trợ interrupt và giải phóng tài nguyên.
4. Khi bị interrupt trong quá trình chờ, thực hiện cleanup cần thiết rồi truyền tiếp hoặc khôi phục cờ interrupt.
5. Theo dõi task và `Future` nếu cần bảo đảm các công việc chưa bắt đầu cũng có trạng thái kết thúc rõ ràng.
6. Chỉ thành phần sở hữu executor mới quyết định đóng nó; consumer của pool dùng chung không tự ý shutdown.
7. Với JDK 19+, có thể dùng `ExecutorService` trong try-with-resources; với JDK cũ hơn, dùng shutdown và await termination tường minh.
8. Đặt timeout ở các thao tác I/O hoặc tài nguyên có thể treo; timeout của `awaitTermination` không tự dừng một task bị kẹt.

Quản lý executor đúng cách là một phần của thiết kế concurrency, không chỉ là thao tác dọn dẹp. Phối hợp **graceful shutdown**, **forced shutdown có giới hạn** và **chờ xác nhận termination** giúp ứng dụng ngừng nhận công việc mới, xử lý các task đang tồn tại theo chính sách rõ ràng và tránh để worker thread sống ngoài vòng đời mong muốn.
