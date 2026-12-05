# Chờ kết quả bằng get và get có thời hạn

## 1. Vì sao phải chờ Future?

Khi gửi một tác vụ bất đồng bộ bằng `ExecutorService.submit(...)`, chương trình nhận về một đối tượng `Future<V>`. Future đại diện cho kết quả có thể chưa sẵn sàng tại thời điểm gửi. Luồng gọi có thể tiếp tục làm công việc khác, kiểm tra trạng thái hoặc **chờ kết quả** khi thật sự cần.

Hai phương thức chờ quan trọng nhất:

- `get()`: chờ đến khi tác vụ hoàn tất, không đặt giới hạn thời gian chờ.
- `get(timeout, unit)`: chờ tối đa khoảng thời gian chỉ định; nếu chưa có kết quả khi hết hạn, ném `TimeoutException`.

Cả hai đều có thể trả về kết quả kiểu `V`, nhưng cũng có thể báo lỗi hoặc trạng thái hủy. Hiểu rõ sự khác nhau giữa **tác vụ hoàn tất**, **luồng gọi hết thời gian chờ** và **tác vụ bị hủy** là điều cần thiết để xây dựng ứng dụng đồng thời ổn định.

Ví dụ:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

try {
    Future<Integer> future = executor.submit(new Callable<Integer>() {
        @Override
        public Integer call() throws Exception {
            Thread.sleep(300);
            return 42;
        }
    });

    Integer result = future.get();
    System.out.println(result); // 42
} finally {
    executor.shutdown();
}
```

Luồng gọi dừng tại `get()` cho đến khi Callable trả về, ném lỗi hoặc Future bị hủy. Việc chờ này chỉ chặn **luồng đang gọi get**, không có nghĩa toàn bộ chương trình bị dừng.

`Future` và các API liên quan được giới thiệu từ Java 5, vẫn hữu ích trong Java hiện đại khi cần chờ một kết quả tính toán có kiểm soát.

## 2. Hợp đồng của get() và get(timeout, unit)

Hai chữ ký chính:

```java
V get() throws InterruptedException, ExecutionException;

V get(long timeout, TimeUnit unit)
        throws InterruptedException, ExecutionException, TimeoutException;
```

| Phương thức | Hành vi chờ | Khi thành công | Khi chưa có kết quả |
| --- | --- | --- | --- |
| `get()` | Chờ không giới hạn cho đến khi Future hoàn tất | Trả kết quả `V` | Tiếp tục chờ |
| `get(timeout, unit)` | Chờ tối đa thời lượng được chỉ định | Trả kết quả `V` | Ném `TimeoutException` |

Các điểm cần hiểu:

1. `get()` không tự đặt timeout. Nếu task bị kẹt và không hoàn tất, luồng gọi có thể chờ rất lâu.
2. `get(timeout, unit)` giới hạn **thời gian chờ của lần gọi đó**, không tự giới hạn tổng thời gian chạy của task.
3. `TimeoutException` không đồng nghĩa task thất bại hoặc bị hủy.
4. Nếu Future đã hoàn tất trước khi gọi, `get` có thể trả kết quả ngay mà không phải chờ hết thời lượng.
5. Nếu task hoàn tất do lỗi, cả hai dạng `get` đều báo `ExecutionException`; nếu Future đã bị hủy, `get` báo `CancellationException`.

Tham số `unit` là một hằng của `TimeUnit`, ví dụ `MILLISECONDS`, `SECONDS` hoặc `MINUTES`. Không truyền số thời gian mà thiếu đơn vị.

## 3. get() chặn luồng gọi cho đến khi có kết quả

`get()` phù hợp khi kết quả là bắt buộc để thực hiện bước tiếp theo và việc chờ không gây vấn đề cho luồng hiện tại.

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class BlockingGetDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Future<String> future = executor.submit(new Callable<String>() {
                @Override
                public String call() throws Exception {
                    Thread.sleep(500);
                    return "report-ready";
                }
            });

            System.out.println("Đã gửi yêu cầu");

            // Luồng main chờ tại đây đến khi task hoàn tất.
            String report = future.get();

            System.out.println("Nhận kết quả: " + report);
        } finally {
            executor.shutdown();
        }
    }
}
```

Luồng thực thi có thể hình dung:

```text
Luồng main                         Worker
----------                         ------
submit(task) --------------------> bắt đầu call()
in "Đã gửi yêu cầu"                xử lý
get() -- chờ --------------------> hoàn tất, trả "report-ready"
nhận kết quả
in kết quả
```

Trong lúc `main` chờ, worker vẫn có thể tiếp tục thực thi task. Nếu executor có nhiều worker, các task khác vẫn có thể chạy.

**Không nên gọi `get()` chỉ để kiểm tra task đã xong hay chưa.** Dùng `isDone()` nếu chỉ cần quan sát trạng thái mà không muốn chặn luồng.

## 4. get(timeout, unit): giới hạn thời gian chờ

Khi kết quả chỉ có giá trị nếu đến trong một thời hạn, dùng `get(timeout, unit)`:

```java
import java.util.concurrent.*;

public class TimedGetDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Future<String> future = executor.submit(() -> {
                Thread.sleep(200);
                return "completed";
            });

            try {
                String result = future.get(1, TimeUnit.SECONDS);
                System.out.println(result);
            } catch (TimeoutException ex) {
                System.out.println("Hết thời gian chờ");
            } catch (ExecutionException ex) {
                System.out.println("Task lỗi: " + ex.getCause());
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

Lambda trong ví dụ cần Java 8+. Cách viết tương thích Java 5 là tạo một lớp ẩn danh `Callable<String>`; hợp đồng timed get không thay đổi.

Nếu task trả kết quả sau 200 ms, lời gọi chờ tối đa một giây sẽ nhận được kết quả. Nếu task chưa hoàn tất khi thời hạn chờ hết, lời gọi ném `TimeoutException`.

Timeout là giới hạn cho **luồng đang chờ**. Nó không nói rằng task chỉ được phép chạy trong một giây, cũng không có nghĩa executor đã dừng task.

## 5. TimeoutException không tự hủy tác vụ

Đây là điểm rất dễ nhầm:

```java
try {
    String value = future.get(100, TimeUnit.MILLISECONDS);
} catch (TimeoutException ex) {
    // Chỉ biết lần chờ này đã hết hạn.
}
```

Sau khi bắt `TimeoutException`:

- Future thường vẫn đại diện cho cùng một computation.
- Task có thể vẫn đang chạy, đang chờ worker hoặc có thể hoàn tất ngay sau đó.
- Task cũng có thể hoàn tất ngay sát thời điểm timeout được phát hiện; kết quả phụ thuộc thời điểm trạng thái Future được quan sát. Không suy ra rằng task chắc chắn còn đang chạy chỉ từ ngoại lệ timeout.
- Caller có thể tiếp tục chờ bằng một lần `get` khác, kiểm tra `isDone()`, hoặc chủ động gọi `cancel(...)` theo chính sách.
- Nếu không hủy, task vẫn có thể hoàn tất và kết quả có thể lấy được sau này.

Ví dụ minh họa:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

try {
    Future<String> future = executor.submit(() -> {
        Thread.sleep(500);
        return "ready";
    });

    try {
        System.out.println(future.get(50, TimeUnit.MILLISECONDS));
    } catch (TimeoutException ex) {
        System.out.println("Chưa có kết quả trong 50 ms");
    }

    // Task chưa bị hủy; lần get tiếp theo có thể nhận kết quả.
    System.out.println(future.get()); // ready
} finally {
    executor.shutdown();
}
```

Lần `get(50, ...)` hết hạn không thay đổi trạng thái task thành cancelled. Lần `get()` thứ hai tiếp tục chờ cùng Future và có thể nhận kết quả khi task hoàn tất.

Nếu ứng dụng muốn dừng công việc khi không còn cần kết quả, hãy thể hiện rõ bằng `future.cancel(true)` hoặc một cơ chế hủy nghiệp vụ khác. Không gắn hành vi hủy ngầm vào việc bắt `TimeoutException`.

## 6. Những ngoại lệ cần xử lý khi chờ

Các phương thức `get` có thể kết thúc theo nhiều cách:

| Ngoại lệ | Nguyên nhân | Ý nghĩa |
| --- | --- | --- |
| `InterruptedException` | Luồng gọi đang chờ bị interrupt | Lời gọi chờ bị ngắt; không khẳng định task thất bại |
| `ExecutionException` | Task kết thúc do ném ngoại lệ | Lấy nguyên nhân gốc qua `getCause()` |
| `TimeoutException` | Timed get hết thời hạn mà chưa có kết quả | Chỉ lần chờ hiện tại hết hạn |
| `CancellationException` | Future đã bị hủy | Không còn kết quả bình thường để lấy |

`CancellationException` là unchecked exception nên không xuất hiện trong khai báo `throws` của `get`, nhưng vẫn cần xử lý nếu ứng dụng cho phép hủy task.

Ví dụ xử lý tách biệt:

```java
try {
    Result result = future.get(2, TimeUnit.SECONDS);
    use(result);
} catch (TimeoutException ex) {
    handleTimeout();
} catch (ExecutionException ex) {
    Throwable cause = ex.getCause();
    handleTaskFailure(cause);
} catch (CancellationException ex) {
    handleCancellation();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
```

Các phương thức `use`, `handleTimeout`, `handleTaskFailure` và `handleCancellation` là các hàm nghiệp vụ giả định. Mục tiêu của ví dụ là phân biệt bốn tình huống, không phải gom tất cả thành một lỗi chung.

## 7. Xử lý InterruptedException đúng cách

Khi luồng đang gọi `get()` bị interrupt, phương thức ném `InterruptedException`. Việc này thường có nghĩa một thành phần khác đang yêu cầu luồng chờ dừng công việc hoặc phản hồi tín hiệu hủy.

Một số lựa chọn hợp lệ:

- **Truyền tiếp ngoại lệ** nếu chữ ký phương thức hiện tại cho phép và tầng trên chịu trách nhiệm xử lý.
- **Khôi phục cờ interrupt** bằng `Thread.currentThread().interrupt()` nếu bắt ngoại lệ nhưng không truyền tiếp.
- **Chuyển thành kết quả hoặc lỗi nghiệp vụ** chỉ khi hợp đồng ứng dụng quy định rõ, đồng thời không nuốt mất tín hiệu interrupt.

Ví dụ:

```java
String awaitResult(Future<String> future)
        throws InterruptedException, ExecutionException {
    return future.get();
}
```

Nếu tầng gọi có trách nhiệm xử lý interrupt, có thể để ngoại lệ truyền lên. Nếu không thể truyền:

```java
String awaitResultSafely(Future<String> future) {
    try {
        return future.get();
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        return null;
    } catch (ExecutionException ex) {
        throw new IllegalStateException("Task failed", ex.getCause());
    }
}
```

Giá trị `null` trong ví dụ chỉ là lựa chọn minh họa và có thể không phù hợp nếu `null` cũng là kết quả hợp lệ. API thực tế nên dùng một kiểu kết quả hoặc ngoại lệ riêng để phân biệt rõ bị interrupt với không có dữ liệu.

Không bắt `InterruptedException` rồi bỏ qua mà vẫn tiếp tục chờ như chưa có gì xảy ra. Làm như vậy có thể khiến quá trình shutdown hoặc hủy tác vụ không hoạt động như thiết kế.

## 8. Kiểm tra trạng thái trước khi chờ: isDone và isCancelled

`Future` cung cấp hai phép kiểm tra không chặn:

- `isDone()`: trả `true` nếu task đã hoàn tất, thất bại hoặc bị hủy.
- `isCancelled()`: trả `true` nếu task đã bị hủy.

Ví dụ:

```java
if (future.isDone()) {
    try {
        Object result = future.get();
        System.out.println("Task hoàn tất: " + result);
    } catch (ExecutionException ex) {
        System.out.println("Task lỗi: " + ex.getCause());
    } catch (CancellationException ex) {
        System.out.println("Task đã bị hủy");
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
    }
} else {
    System.out.println("Task chưa hoàn tất");
}
```

Khi `isDone()` trả `true`, gọi `get()` không còn phải chờ task chạy xong, nhưng vẫn có thể ném `ExecutionException` hoặc `CancellationException`.

Không nên viết logic cần tính nguyên tử theo dạng:

```java
if (!future.isDone()) {
    // Giả định task chắc chắn chưa hoàn tất ở các dòng tiếp theo
}
```

Trạng thái có thể thay đổi ngay sau khi kiểm tra. `isDone()` là một quan sát tại thời điểm gọi, không phải khóa bảo vệ trạng thái tương lai.

## 9. Nhiều lần get và thời hạn tổng thể

Mỗi lần gọi `get(timeout, unit)` có thời lượng chờ riêng. Nếu lặp lại nhiều lần với cùng timeout, tổng thời gian chờ có thể lớn hơn timeout mà ứng dụng mong muốn.

Ví dụ, gọi ba lần `get(2, SECONDS)` sau ba lần timeout có thể chờ tổng cộng gần sáu giây. Nếu yêu cầu nghiệp vụ là **toàn bộ quy trình chỉ được chờ tối đa hai giây**, cần tính một deadline chung và truyền thời gian còn lại vào từng lần chờ.

```java
import java.util.concurrent.*;

static <T> T getBeforeDeadline(
        Future<T> future,
        long timeout,
        TimeUnit unit
) throws InterruptedException, ExecutionException, TimeoutException {
    long timeoutNanos = unit.toNanos(timeout);
    long deadline = System.nanoTime() + timeoutNanos;

    long remaining = deadline - System.nanoTime();
    if (remaining <= 0L) {
        // get(0, unit) vẫn có thể trả ngay nếu Future đã hoàn tất.
        return future.get(0, TimeUnit.NANOSECONDS);
    }

    return future.get(remaining, TimeUnit.NANOSECONDS);
}
```

Đoạn mã dùng `System.nanoTime()` để đo khoảng thời gian trôi qua, không dùng `System.currentTimeMillis()` vốn phản ánh đồng hồ lịch có thể bị điều chỉnh. Cách tính deadline theo hiệu giữa hai giá trị nanoTime phù hợp cho timeout có thời lượng thực tế thông thường, nhỏ hơn khoảng cách tràn số của `long`.

Trong một quy trình gồm nhiều bước chờ, cần tính lại `remaining` từ cùng deadline trước mỗi lần `get`, thay vì đặt lại toàn bộ timeout ở từng bước.

## 10. Chờ nhiều Future mà không kéo dài thời hạn ngoài ý muốn

Giả sử có nhiều tác vụ và ứng dụng muốn thu kết quả của từng Future trong một tổng thời hạn chung. Không nên cấp lại toàn bộ ngân sách thời gian cho mỗi Future.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;

public class SharedDeadlineDemo {
    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newFixedThreadPool(3);
        List<Future<Integer>> futures = new ArrayList<>();

        try {
            for (int i = 1; i <= 3; i++) {
                final int value = i;
                futures.add(executor.submit(() -> {
                    Thread.sleep(value * 300L);
                    return value * 10;
                }));
            }

            long deadline = System.nanoTime()
                    + TimeUnit.SECONDS.toNanos(1);

            for (Future<Integer> future : futures) {
                long remaining = deadline - System.nanoTime();

                if (remaining <= 0L) {
                    System.out.println("Đã hết ngân sách chờ chung");
                    break;
                }

                try {
                    Integer result = future.get(
                            remaining, TimeUnit.NANOSECONDS
                    );
                    System.out.println(result);
                } catch (TimeoutException ex) {
                    System.out.println("Một kết quả chưa kịp hoàn tất");
                    break;
                } catch (ExecutionException ex) {
                    System.out.println("Task lỗi: " + ex.getCause());
                }
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

Ví dụ minh họa deadline chung một giây cho vòng thu kết quả. Các task đã gửi có thể vẫn tiếp tục chạy sau khi vòng lặp dừng vì timeout; `break` chỉ dừng việc chờ các Future trong luồng main.

Nếu chính sách yêu cầu hủy những task còn lại khi deadline hết, cần chủ động duyệt Future chưa hoàn tất và gọi `cancel(true)`. Nếu không, để chúng hoàn tất trong nền hoặc tiếp tục thu kết quả sau đó theo yêu cầu nghiệp vụ.

## 11. get có thể gây deadlock hoặc cạn worker

Vì `get()` là thao tác chặn, cần thận trọng khi gọi nó **bên trong một worker thuộc cùng executor**.

Ví dụ cấu trúc có nguy cơ deadlock:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

Future<Integer> outer = executor.submit(() -> {
    Future<Integer> inner = executor.submit(() -> 42);
    return inner.get(); // Worker duy nhất đang chờ task inner
});
```

Executor chỉ có một worker. Task `outer` đang chiếm worker và chờ `inner`, trong khi `inner` nằm trong hàng đợi, không có worker rảnh để chạy. `outer.get()` ở luồng khác có thể chờ vô hạn.

Đây là một dạng **thread-starvation deadlock**. Với pool có nhiều worker, tình huống tương tự vẫn có thể xảy ra nếu tất cả worker đều chặn chờ những task đang nằm trong cùng hàng đợi.

Cách tránh:

- Không chặn worker chờ task khác được lên lịch trên chính pool đó nếu có thể làm cạn worker.
- Tách executor hoặc phân bổ tài nguyên phù hợp khi thật sự cần mô hình chờ lồng nhau.
- Dùng composition API như `CompletableFuture` để nối bước bất đồng bộ khi phù hợp.
- Tránh gọi `get()` trên event loop hoặc luồng xử lý UI/request cần tiếp tục phục vụ công việc khác.

Timed get không tự giải quyết deadlock; nó chỉ làm luồng chờ thoát ra sau thời hạn, còn task có thể vẫn nằm trong queue.

## 12. get và bảo đảm hiển thị bộ nhớ

`Future` có bảo đảm memory consistency: **các hành động được thực hiện bởi computation bất đồng bộ happen-before các hành động sau lần lấy kết quả thành công qua `Future.get()` trong một luồng khác**.

Điều này giúp luồng nhận nhìn thấy kết quả và những thay đổi được thực hiện trước khi task hoàn tất theo hợp đồng JMM.

```java
final class ResultBox {
    int value;
}

ResultBox box = new ResultBox();

Future<Integer> future = executor.submit(new Callable<Integer>() {
    @Override
    public Integer call() {
        box.value = 42;
        return box.value;
    }
});

Integer result = future.get();
System.out.println(result);   // 42
System.out.println(box.value); // 42 theo bảo đảm memory consistency của Future.get()
```

Ví dụ giả định `box` không bị một luồng khác sửa đồng thời. Việc `get()` hoàn tất tạo quan hệ công bố các hành động trong task trước khi trả kết quả.

Bảo đảm này không tự bảo vệ các lần ghi mới xảy ra **sau khi task hoàn tất**, cũng không làm đối tượng mutable an toàn nếu nhiều luồng tiếp tục đọc/ghi đồng thời mà không có đồng bộ.

Với timed get, khi phương thức **trả kết quả thành công**, bảo đảm memory consistency tương ứng vẫn áp dụng. Nếu nó ném `TimeoutException`, không có kết quả task được nhận ở lần gọi đó; không được coi timeout là một điểm đồng bộ hoàn tất task.

## 13. Chọn get hay get có thời hạn?

| Nhu cầu | Lựa chọn | Lý do |
| --- | --- | --- |
| Kết quả bắt buộc và luồng hiện tại có thể chờ | `get()` | Đơn giản, không phải tự xử lý timeout |
| Kết quả chỉ hữu ích trong một khoảng thời gian | `get(timeout, unit)` | Cho phép chuyển sang fallback hoặc báo timeout |
| Kiểm tra nhanh task đã hoàn tất chưa | `isDone()` | Không chặn luồng |
| Chờ task trong tổng ngân sách của nhiều bước | Deadline chung + timed get với thời gian còn lại | Không đặt lại timeout ở từng bước |
| Cần dừng task khi không còn cần kết quả | `cancel(true)` sau quyết định timeout/hủy | Yêu cầu task phản hồi interrupt |
| Cần ghép nhiều bước bất đồng bộ mà không block | Cân nhắc `CompletableFuture` (Java 8+) | Nối chuỗi/kết hợp completion thay vì chờ đồng bộ |

Một số tình huống nên tránh `get()` không thời hạn:

- Luồng giao diện người dùng (UI) cần tiếp tục xử lý sự kiện.
- Event loop hoặc luồng phục vụ nhiều request cần duy trì khả năng phản hồi.
- Worker đang chờ một task khác trong cùng pool có nguy cơ cạn worker.
- Kết quả phụ thuộc dịch vụ ngoài có thể treo hoặc phản hồi quá chậm.

Nếu chọn timed get, hãy xác định điều gì xảy ra sau timeout: trả fallback, báo lỗi, tiếp tục chờ, hủy task hay chuyển sang nguồn khác. **Timeout là một quyết định của hợp đồng ứng dụng**, không chỉ là con số đặt trong code.

## 14. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ `get(timeout, unit)` tự hủy task | Task có thể tiếp tục chạy sau timeout | Gọi `cancel` riêng nếu chính sách yêu cầu |
| Dùng `get()` cho task có thể treo vô hạn | Luồng gọi có thể bị chặn không giới hạn | Dùng timeout hoặc cơ chế completion phù hợp |
| Gọi timed get lặp lại với toàn bộ timeout mới | Tổng thời gian chờ vượt deadline nghiệp vụ | Dùng deadline chung và tính thời gian còn lại |
| Xem `TimeoutException` là lỗi do `call()` | Nhầm timeout của caller với lỗi task | Phân biệt TimeoutException và ExecutionException |
| Không xử lý `ExecutionException.getCause()` | Mất nguyên nhân thực tế của task | Phân loại cause |
| Bắt `InterruptedException` rồi bỏ qua | Mất tín hiệu hủy/chấm dứt | Truyền tiếp hoặc khôi phục interrupt |
| Nghĩ `isDone()` nghĩa là thành công | Task có thể đã thất bại hoặc bị hủy | Gọi get và xử lý trạng thái tương ứng |
| Cho rằng `get() == null` nghĩa là chưa hoàn tất | Callable có thể trả null hợp lệ | Dùng isDone và hợp đồng kết quả |
| Chặn worker bằng get chờ task trong cùng pool | Có thể gây thread-starvation deadlock | Tránh chờ lồng nhau hoặc thiết kế executor/composition phù hợp |
| Dừng vòng thu kết quả khi timeout nhưng quên task còn lại | Task nền vẫn tiêu thụ tài nguyên | Xác định rõ tiếp tục, hủy hoặc thu kết quả sau |

## 15. Bài tập thực hành

**Bài tập 1 — get cơ bản.** Viết một `Callable<Integer>` trả về tổng từ 1 đến 100. Gửi qua `ExecutorService`, gọi `get()` và giải thích luồng nào chờ, luồng nào thực thi `call()`.

**Bài tập 2 — timed get.** Tạo task ngủ 500 ms rồi trả kết quả. Gọi `get(100, TimeUnit.MILLISECONDS)`; bắt `TimeoutException`, sau đó gọi `get()` lần nữa. Giải thích vì sao lần hai vẫn có thể nhận kết quả.

**Bài tập 3 — timeout không phải cancellation.** Lặp lại bài tập 2 nhưng gọi `cancel(true)` sau timeout. Sửa task để bắt `InterruptedException` và dừng hợp tác. Quan sát `get()` sau hủy.

**Bài tập 4 — deadline chung.** Gửi ba Callable có thời gian chạy khác nhau. Thu kết quả trong tổng thời hạn một giây bằng `System.nanoTime()` và thời gian còn lại. Giải thích vì sao không dùng lại timeout một giây cho từng Future.

**Bài tập 5 — phân biệt ngoại lệ.** Tạo một task ném `IllegalArgumentException`, một task bị hủy và một task hoàn tất sau timeout. Với từng Future, dự đoán `get` sẽ trả kết quả hoặc ném ngoại lệ nào.

**Bài tập 6 — deadlock.** Dùng single-thread executor, submit một task ngoài rồi submit task trong từ task ngoài và gọi `get()`. Giải thích vì sao worker không thể chạy task trong. Đề xuất cách thiết kế không chặn worker chờ chính pool của nó.

## 16. Ghi nhớ

- **`Future.get()` chờ không giới hạn** cho đến khi computation hoàn tất; **`get(timeout, unit)` chỉ chờ tối đa thời lượng được truyền vào**.
- `TimeoutException` báo hết thời gian chờ của caller, **không tự hủy task**. Muốn hủy cần gọi `cancel` và thiết kế task phản hồi interrupt.
- Phân biệt `ExecutionException` (task lỗi), `InterruptedException` (luồng chờ bị interrupt), `TimeoutException` (hết thời hạn chờ) và `CancellationException` (Future đã bị hủy).
- Nếu cần một deadline chung cho nhiều lần chờ, dùng `System.nanoTime()` và tính thời gian còn lại; không cấp lại toàn bộ timeout cho từng Future.
- `isDone()` không đồng nghĩa thành công; task có thể hoàn tất bình thường, thất bại hoặc bị hủy.
- `get()` là thao tác chặn, có thể gây độ trễ hoặc thread-starvation deadlock nếu dùng trong worker/event loop không phù hợp.
- Khi `get()` trả kết quả thành công, bảo đảm memory consistency của Future công bố các hành động trong computation cho luồng nhận; các thay đổi mutable tiếp theo vẫn cần đồng bộ riêng.

