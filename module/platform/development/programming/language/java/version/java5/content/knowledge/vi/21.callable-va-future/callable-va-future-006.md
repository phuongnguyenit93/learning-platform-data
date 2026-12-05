# TimeoutException và phân biệt hết hạn chờ với hủy tác vụ

## 1. Hai việc khác nhau: ngừng chờ và ngừng thực thi

Khi gửi một tác vụ bất đồng bộ bằng `ExecutorService.submit(Callable)`, chương trình nhận về một `Future<V>` để theo dõi kết quả. Caller có thể chờ kết quả bằng `get()` hoặc giới hạn thời gian chờ bằng `get(timeout, unit)`.

Điểm rất dễ nhầm: **`TimeoutException` chỉ cho biết lần chờ kết quả này đã hết thời gian cho phép. Nó không tự động hủy tác vụ đang chạy.**

```java
Future<Integer> future = executor.submit(() -> calculate());

try {
    Integer result = future.get(500, TimeUnit.MILLISECONDS);
    System.out.println(result);
} catch (TimeoutException ex) {
    System.out.println("Đã hết thời gian chờ kết quả");
    // Tác vụ có thể vẫn đang chạy.
}
```

Sau khi `get(500, MILLISECONDS)` ném `TimeoutException`:

- `Future` vẫn có thể đang chạy hoặc đang chờ worker.
- Executor vẫn có thể tiếp tục thực thi tác vụ.
- Tác vụ có thể hoàn thành ngay sau khi caller nhận timeout.
- Nếu muốn yêu cầu dừng tác vụ, caller phải chủ động gọi `future.cancel(...)` hoặc dùng một cơ chế hủy riêng.

**Hết hạn chờ là trạng thái của thao tác chờ ở caller; hủy là một yêu cầu thay đổi trạng thái của Future và có thể gửi interrupt tới worker.** Hai hành động có mục đích và kết quả khác nhau.

`Callable`, `Future`, `ExecutorService` và `TimeoutException` là những API nền tảng từ Java 5, vẫn được dùng trong Java hiện đại. Bài tập trung vào semantics của chúng, cách xử lý timeout, cancellation, interruption và cách đặt ngân sách thời gian cho các tác vụ.

## 2. Future.get(timeout, unit) thực sự giới hạn điều gì?

Chữ ký:

```java
V get(long timeout, TimeUnit unit)
        throws InterruptedException,
               ExecutionException,
               TimeoutException;
```

Phương thức chờ tối đa thời lượng chỉ định để tác vụ hoàn thành:

- Nếu task hoàn tất trong thời gian chờ, trả về kết quả.
- Nếu task hoàn tất bằng exception, ném `ExecutionException` và exception gốc là cause.
- Nếu Future đã bị hủy, ném `CancellationException`.
- Nếu hết thời gian mà chưa có kết quả, ném `TimeoutException`.
- Nếu thread caller bị interrupt khi đang chờ, ném `InterruptedException`.

Timeout này giới hạn **thời gian caller chờ trong lời gọi get**, không phải thời gian chạy tối đa của task. Nó cũng không tự động giới hạn thời gian task nằm trong queue nếu caller chỉ bắt đầu tính timeout tại lúc gọi `get`.

```mermaid
sequenceDiagram
    participant C as Caller
    participant E as Executor
    participant T as Task

    C->>E: submit(task)
    E->>T: Chờ worker nhận task
    C->>C: future.get(500 ms)
    Note over C: Hết 500 ms trước khi task xong
    C-->>C: TimeoutException
    Note over E,T: Task vẫn có thể tiếp tục chạy
    T-->>E: Hoàn tất sau đó
```

Nếu caller cần giới hạn **toàn bộ thời gian từ lúc gửi task đến khi có kết quả**, phải bắt đầu đo deadline trước `submit` và chỉ chờ phần thời gian còn lại. Phần này được trình bày ở mục 8.

## 3. Ví dụ hoàn chỉnh: timeout nhưng task vẫn chạy

Ví dụ sau chủ động tạo một task mất khoảng hai giây. Caller chỉ chờ 200 mili giây:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class FutureTimeoutDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Callable<String> task = new Callable<String>() {
                @Override
                public String call() throws Exception {
                    Thread.sleep(2_000);
                    return "report-ready";
                }
            };

            Future<String> future = executor.submit(task);

            try {
                String result = future.get(200, TimeUnit.MILLISECONDS);
                System.out.println(result);
            } catch (TimeoutException ex) {
                System.out.println("Caller hết thời gian chờ");
                System.out.println("isDone = " + future.isDone());
                System.out.println("isCancelled = " + future.isCancelled());
            }

            // Đợi để minh họa task có thể hoàn thành sau timeout.
            String laterResult = future.get(3, TimeUnit.SECONDS);
            System.out.println(laterResult); // report-ready
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        } catch (ExecutionException ex) {
            throw new IllegalStateException("Task thất bại", ex.getCause());
        } catch (TimeoutException ex) {
            throw new IllegalStateException("Task không hoàn tất trong lần chờ thứ hai", ex);
        } finally {
            executor.shutdown();
        }
    }
}
```

Trong ví dụ:

1. Lần `get(200, MILLISECONDS)` đầu tiên có thể ném `TimeoutException`.
2. `future.isDone()` thường vẫn là `false` nếu task chưa hoàn tất tại thời điểm kiểm tra.
3. `future.isCancelled()` vẫn là `false` vì caller chưa hủy task.
4. Task tiếp tục ngủ, rồi trả về `"report-ready"`.
5. Lần `get` thứ hai lấy được kết quả nếu task hoàn tất trong giới hạn chờ mới.

Trạng thái quan sát ở mục 2 có thể thay đổi ngay sau khi đọc vì worker vẫn chạy đồng thời. Đừng dùng một lần gọi `isDone()` để suy ra task sẽ còn chạy bao lâu.

## 4. Bốn trạng thái kết quả thường gặp khi gọi get

Một `Future` có thể kết thúc theo các cách sau:

| Tình huống | `get()` | `isDone()` | `isCancelled()` |
|---|---|---:|---:|
| Hoàn tất bình thường | Trả kết quả | true | false |
| Hoàn tất bằng exception | Ném `ExecutionException` | true | false |
| Bị hủy | Ném `CancellationException` | true | true |
| Chưa hoàn tất và get có timeout | Ném `TimeoutException` cho lần chờ đó | thường false tại thời điểm kiểm tra | false nếu chưa bị hủy |

`TimeoutException` không phải trạng thái hoàn tất của task. Nó là kết quả của **một lần chờ có giới hạn**. Future có thể tiếp tục chuyển sang hoàn tất bình thường, hoàn tất bất thường hoặc bị hủy sau lần chờ đó.

`isDone()` trả `true` nếu computation đã hoàn tất theo bất kỳ cách nào, kể cả bị hủy hoặc kết thúc bằng exception. Vì vậy `isDone()` không đồng nghĩa “có kết quả thành công”.

## 5. cancel(false) và cancel(true) khác nhau thế nào?

`Future.cancel(boolean mayInterruptIfRunning)` yêu cầu hủy computation:

- `cancel(false)` không yêu cầu interrupt thread đang chạy. Nếu task chưa bắt đầu, nó có thể được ngăn không cho chạy; nếu đã chạy, task có thể tiếp tục.
- `cancel(true)` cho phép implementation gửi interrupt tới thread đang thực thi task nếu biết thread đó. Đây là **yêu cầu interrupt**, không phải cơ chế cưỡng bức kết thúc thread.
- Nếu task đã hoàn tất, `cancel` thường trả `false` vì không thể hủy computation đã kết thúc.
- Nếu hủy thành công, `cancel` trả `true` và `Future` chuyển sang trạng thái cancelled.

```java
boolean cancelled = future.cancel(true);

System.out.println("cancel accepted = " + cancelled);
System.out.println("isCancelled = " + future.isCancelled());
System.out.println("isDone = " + future.isDone());
```

Một khi Future đã bị hủy thành công:

```java
try {
    future.get();
} catch (java.util.concurrent.CancellationException ex) {
    System.out.println("Future đã bị hủy");
}
```

`get()` không trả một kết quả “timeout” hoặc giá trị mặc định khi task bị hủy; nó ném `CancellationException`.

**Không gọi `cancel(true)` chỉ vì `get(timeout)` đã hết thời gian nếu nghiệp vụ vẫn muốn task hoàn tất ở nền.** Quyết định hủy phải dựa trên chính sách nghiệp vụ: kết quả còn hữu ích không, task có thể tiếp tục mà không gây tác dụng phụ không, và tài nguyên có cần được giải phóng hay không.

## 6. Hủy tác vụ là cooperative cancellation

Java không cưỡng bức dừng một thread đang chạy tùy ý. `cancel(true)` thường gửi interrupt tới worker, nhưng task phải hợp tác bằng cách:

- Gọi các phương thức blocking có thể ném `InterruptedException`.
- Kiểm tra `Thread.currentThread().isInterrupted()` ở các điểm an toàn.
- Dừng vòng lặp và giải phóng tài nguyên khi nhận tín hiệu hủy.
- Không nuốt interrupt rồi tiếp tục chạy vô hạn.

Ví dụ task hợp tác với interrupt:

```java
import java.util.concurrent.Callable;

Callable<Integer> task = new Callable<Integer>() {
    @Override
    public Integer call() throws InterruptedException {
        int processed = 0;

        while (!Thread.currentThread().isInterrupted()) {
            processOneChunk();
            processed++;
        }

        return processed;
    }

    private void processOneChunk() throws InterruptedException {
        // Minh họa một thao tác có thể bị interrupt khi chờ.
        Thread.sleep(50);
    }
};
```

Nếu caller gọi `future.cancel(true)` trong khi task đang `sleep`, `sleep` có thể ném `InterruptedException`; task thoát khỏi phương thức `call`. Khi `Future` đã chuyển sang cancelled, caller không lấy kết quả cuối qua `get()` nữa; lời gọi `get()` sẽ ném `CancellationException`.

Một cách xử lý khác là dọn tài nguyên trong `finally`:

```java
Callable<Void> task = () -> {
    try {
        performWork();
        return null;
    } finally {
        closeResource();
    }
};
```

Dọn dẹp phải an toàn cả khi task hoàn tất bình thường, thất bại hoặc bị interrupt. Nếu `closeResource()` cũng có thể ném exception, cần định nghĩa rõ cách bảo toàn exception gốc.

## 7. cancel(true) không bảo đảm task đã dừng ngay

Ví dụ task bỏ qua interrupt:

```java
Callable<Void> uncooperativeTask = () -> {
    while (true) {
        // Giả sử không kiểm tra interrupt và không gọi API blocking.
        doCpuWork();
    }
};
```

Sau `cancel(true)`, Future có thể được đánh dấu cancelled và `isDone()` trả `true`, nhưng code đang chạy vẫn có thể tiếp tục tiêu thụ CPU nếu nó bỏ qua interrupt.

Đây là khác biệt giữa:

- **Trạng thái Future:** computation được xem là đã bị hủy; caller không thể lấy kết quả theo hợp đồng Future.
- **Trạng thái thực thi vật lý:** thread có thể vẫn đang chạy nếu task không hợp tác với interrupt hoặc đang mắc trong đoạn code không thể ngắt.

Do đó, không được diễn giải `future.isDone() == true` sau cancellation là bằng chứng worker đã thoát khỏi mọi đoạn code. Nếu cần dừng tác vụ đúng cách, phải thiết kế cancellation point và dọn dẹp tài nguyên ngay từ đầu.

## 8. Timeout tính từ lúc get hay từ lúc submit?

`Future.get(timeout, unit)` bắt đầu giới hạn thời gian chờ tại **thời điểm gọi get**. Thời gian task đã nằm trong queue trước đó không được tự động trừ vào timeout của lời gọi này.

Ví dụ:

```java
Future<Result> future = executor.submit(task);

// Giả sử caller làm việc khác 3 giây.

Result result = future.get(1, TimeUnit.SECONDS);
```

Lời gọi `get` vẫn có thể chờ thêm tối đa khoảng một giây, kể từ lúc bắt đầu gọi `get`, dù task đã được submit ba giây trước.

Nếu hợp đồng yêu cầu “task phải hoàn tất trong tối đa 4 giây tính từ lúc submit”, hãy giữ một deadline chung:

```java
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

long startedAt = System.nanoTime();
long budgetNanos = TimeUnit.SECONDS.toNanos(4);

Future<Result> future = executor.submit(task);

// Các bước xử lý khác có thể diễn ra ở đây.

long elapsed = System.nanoTime() - startedAt;
long remaining = budgetNanos - elapsed;

if (remaining <= 0) {
    throw new TimeoutException("Deadline đã hết trước khi chờ kết quả");
}

Result result = future.get(remaining, TimeUnit.NANOSECONDS);
```

`System.nanoTime()` phù hợp để đo thời lượng vì nó dùng đồng hồ đơn điệu cho mục đích đo elapsed time, không phụ thuộc việc đồng hồ lịch bị chỉnh. Không dùng `System.currentTimeMillis()` để tính khoảng thời gian timeout cần chính xác qua các lần thay đổi clock.

Nếu đã hết deadline trước khi gọi `get`, code trên ném `TimeoutException` do ngân sách đã cạn; nó vẫn **không tự hủy Future**. Nếu chính sách yêu cầu hủy khi deadline hết, gọi `cancel(true)` một cách tường minh và xử lý kết quả cancellation.

### 8.1. Dùng chung một ngân sách cho nhiều Future

Một lỗi thường gặp là chờ từng Future với cùng một timeout:

```java
for (Future<Result> future : futures) {
    future.get(2, TimeUnit.SECONDS);
}
```

Nếu có 10 Future lần lượt chưa hoàn tất, tổng thời gian chờ có thể tiến gần 20 giây. Mỗi lần `get` nhận lại ngân sách hai giây mới.

Nếu yêu cầu tổng thời gian của cả nhóm chỉ là hai giây, tính một ngân sách chung:

```java
long startedAt = System.nanoTime();
long budget = TimeUnit.SECONDS.toNanos(2);

for (Future<Result> future : futures) {
    long remaining = budget - (System.nanoTime() - startedAt);

    if (remaining <= 0) {
        throw new TimeoutException("Hết deadline chung");
    }

    Result result = future.get(remaining, TimeUnit.NANOSECONDS);
    consume(result);
}
```

Đây là một ví dụ khung; trong ứng dụng thực, cần quyết định điều gì xảy ra với các Future còn lại khi deadline chung hết: tiếp tục ở nền, hủy tất cả, hoặc chuyển sang trạng thái partial result.

## 9. Phân biệt các exception khi lấy kết quả

Các exception của `Future.get` có ý nghĩa khác nhau:

| Exception | Ý nghĩa | Hướng xử lý |
|---|---|---|
| `TimeoutException` | Lần chờ đã hết thời gian, Future có thể vẫn chạy | Quyết định tiếp tục chờ, trả trạng thái pending hoặc yêu cầu hủy |
| `CancellationException` | Future đã bị hủy | Xử lý như kết quả cancellation |
| `ExecutionException` | Task hoàn tất bằng exception | Kiểm tra `getCause()` để xử lý lỗi gốc |
| `InterruptedException` | Thread caller đang chờ bị interrupt | Truyền exception hoặc khôi phục interrupt status |

Ví dụ phân nhánh:

```java
try {
    Result result = future.get(1, TimeUnit.SECONDS);
    handle(result);
} catch (TimeoutException ex) {
    // Chưa có kết luận task thành công hay thất bại.
    markPending();
} catch (CancellationException ex) {
    markCancelled();
} catch (ExecutionException ex) {
    Throwable cause = ex.getCause();
    reportFailure(cause);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    // Tầng gọi quyết định hủy, trả về hoặc dừng luồng xử lý.
}
```

Không gom tất cả vào một nhánh `catch (Exception)` rồi trả về null. Làm vậy khiến hệ thống không phân biệt được quá hạn chờ, lỗi thật của task, cancellation và tín hiệu interrupt từ caller.

## 10. Timeout và cancel trong một workflow hoàn chỉnh

Một chính sách phổ biến là: chờ trong thời hạn; nếu hết thời hạn, gửi yêu cầu hủy; sau đó ghi nhận rằng cancellation là yêu cầu best-effort.

```java
import java.util.concurrent.Callable;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class TimeoutThenCancel {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        Future<String> future = executor.submit(new Callable<String>() {
            @Override
            public String call() throws Exception {
                while (!Thread.currentThread().isInterrupted()) {
                    doOneStep();
                }
                throw new InterruptedException("Task nhận yêu cầu dừng");
            }

            private void doOneStep() throws InterruptedException {
                Thread.sleep(100);
            }
        });

        try {
            String value = future.get(300, TimeUnit.MILLISECONDS);
            System.out.println(value);
        } catch (TimeoutException ex) {
            boolean accepted = future.cancel(true);
            System.out.println("Cancellation accepted: " + accepted);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            future.cancel(true);
        } catch (ExecutionException ex) {
            System.err.println("Task failed: " + ex.getCause());
        } catch (CancellationException ex) {
            System.out.println("Task cancelled");
        } finally {
            executor.shutdown();
        }
    }
}
```

Điểm cần đọc đúng:

- Timeout là lúc caller quyết định không chờ thêm trong lần `get` này.
- `cancel(true)` là một hành động riêng gửi sau timeout.
- `accepted == true` cho biết Future chấp nhận chuyển sang trạng thái cancelled, **không chứng minh worker đã dừng vật lý**.
- `shutdown()` ngừng nhận task mới và cho task đang chạy tiếp tục; nó không thay thế việc hủy Future cụ thể.
- Nếu task không hợp tác với interrupt, executor có thể vẫn còn worker hoạt động sau khi `shutdown`.

Ví dụ trên minh họa luồng điều khiển. Trong ứng dụng thật, nên đặt chính sách cleanup, metric timeout/cancel và cách xử lý task tiếp tục chạy sau cancellation.

## 11. Executor shutdown không đồng nghĩa Future timeout

Ba API thường bị nhầm:

| API | Tác động |
|---|---|
| `future.get(timeout, unit)` | Giới hạn thời gian caller chờ một kết quả |
| `future.cancel(true)` | Yêu cầu hủy một computation cụ thể và có thể interrupt worker |
| `executor.shutdown()` | Ngừng nhận task mới; cho các task đã nhận tiếp tục hoàn tất |
| `executor.shutdownNow()` | Cố gắng interrupt worker và trả về task đang chờ chưa được bắt đầu |

`shutdownNow()` là best-effort. Task đang chạy có thể bỏ qua interrupt; task đã bắt đầu có thể vẫn tiếp tục tác dụng phụ. Task đang queue được trả về từ shutdownNow chưa được thực thi, nhưng việc xử lý lại danh sách đó là trách nhiệm của ứng dụng.

Nếu chỉ một request bị timeout, thường không nên gọi `shutdownNow()` trên executor dùng chung vì nó ảnh hưởng các request khác. Hãy hủy đúng `Future` hoặc quản lý task theo một đơn vị riêng.

## 12. invokeAll với timeout có semantics khác một loạt get(timeout)

`ExecutorService.invokeAll(tasks, timeout, unit)` thực thi một nhóm task và trả về danh sách Future khi tất cả hoàn tất hoặc timeout. Theo hợp đồng API, các task chưa hoàn tất khi phương thức trả về do hết thời gian sẽ bị hủy.

Đây là điểm khác với việc tự gọi `get(timeout)` trên từng Future: `get(timeout)` không tự hủy task khi hết hạn, còn `invokeAll` có quy tắc hủy các task chưa xong khi timeout tổng của lời gọi kết thúc.

```java
List<Callable<Result>> tasks = buildTasks();

try {
    List<Future<Result>> futures =
            executor.invokeAll(tasks, 2, TimeUnit.SECONDS);

    for (Future<Result> future : futures) {
        if (future.isCancelled()) {
            recordTimedOutTask();
        } else {
            try {
                consume(future.get());
            } catch (ExecutionException ex) {
                recordFailure(ex.getCause());
            }
        }
    }
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
}
```

`invokeAll` phù hợp khi cần một **deadline chung cho nhóm task** và muốn các task chưa hoàn tất bị hủy theo hợp đồng của API. Tuy vậy, việc hủy vẫn dựa trên semantics của Future và khả năng hợp tác interrupt; không có bảo đảm cưỡng bức dừng code.

## 13. CompletableFuture.orTimeout không phải cơ chế dừng computation

Trong Java hiện đại, `CompletableFuture` có các tiện ích timeout:

- `orTimeout(timeout, unit)` làm CompletableFuture hoàn tất bất thường bằng `TimeoutException` nếu chưa hoàn tất trong thời gian quy định.
- `completeOnTimeout(value, timeout, unit)` hoàn tất bình thường bằng giá trị thay thế nếu chưa hoàn tất.

Ví dụ:

```java
CompletableFuture<String> result =
        CompletableFuture.supplyAsync(this::callRemote);

result.orTimeout(500, TimeUnit.MILLISECONDS);
```

**Đừng hiểu `orTimeout` là tự động interrupt hoặc dừng phương thức `callRemote`.** Nó điều khiển trạng thái hoàn tất của CompletableFuture; computation nguồn có thể vẫn chạy tùy executor và cách triển khai. Nếu cần hủy tài nguyên bên dưới, phải có cơ chế cancellation được nối với API I/O hoặc task nguồn.

Tương tự, `CompletableFuture.cancel(boolean)` không dùng tham số `mayInterruptIfRunning` để interrupt thread thực thi trong implementation CompletableFuture chuẩn; tham số này không có tác dụng interrupt computation. Cần phân biệt cancellation của một future stage với hủy thật sự request mạng, truy vấn database hay tác vụ I/O ở tầng dưới.

`orTimeout` và `completeOnTimeout` có từ Java 9; chúng là API hiện đại, nhưng không thay đổi nguyên tắc cốt lõi: **hết hạn chờ/kết quả không tự chứng minh công việc bên dưới đã dừng**.

## 14. Timeout ở tầng ứng dụng và timeout ở tầng I/O

Một task có thể thực hiện nhiều bước:

```text
Caller
  |
  | Future.get(timeout)
  v
Executor queue
  |
  v
Task bắt đầu
  |
  +--> chờ connection pool
  |
  +--> gọi HTTP
  |
  +--> chờ database
  |
  +--> xử lý kết quả
  |
  v
Future hoàn tất
```

Timeout tại `Future.get` chỉ giới hạn thời gian caller chờ toàn bộ task. Nó không tự đặt timeout cho từng thao tác bên trong.

Nếu task đang chờ connection pool hoặc HTTP client, cần cấu hình timeout tương ứng tại tầng đó:

- Connection acquisition timeout.
- Connect timeout.
- Read/response timeout.
- Database query timeout.
- Deadline cho toàn bộ workflow.

Khi caller timeout nhưng task vẫn chạy, tài nguyên downstream có thể tiếp tục bị giữ. Vì thế, hệ thống cần lan truyền deadline và cancellation xuống từng tầng có khả năng hỗ trợ, thay vì chỉ bọc toàn bộ task bằng `Future.get(timeout)`.

## 15. Truyền deadline thay vì đặt timeout mới ở từng tầng

Giả sử request có ngân sách tổng 2 giây. Nếu mỗi tầng tự chờ 2 giây, chuỗi ba tầng có thể kéo dài gần 6 giây. Hãy truyền **deadline chung** hoặc thời gian còn lại.

Mẫu minh họa:

```java
final class Deadline {
    private final long startedAt;
    private final long budgetNanos;

    Deadline(long timeout, TimeUnit unit) {
        this.startedAt = System.nanoTime();
        this.budgetNanos = unit.toNanos(timeout);
    }

    long remainingNanos() throws TimeoutException {
        long remaining =
                budgetNanos - (System.nanoTime() - startedAt);

        if (remaining <= 0) {
            throw new TimeoutException("Deadline exceeded");
        }
        return remaining;
    }
}
```

Các tầng sử dụng cùng đối tượng:

```java
Deadline deadline = new Deadline(2, TimeUnit.SECONDS);

Future<Connection> connectionFuture =
        executor.submit(this::acquireConnection);

Connection connection = connectionFuture.get(
        deadline.remainingNanos(), TimeUnit.NANOSECONDS);

Future<Response> responseFuture =
        executor.submit(() -> callRemote(connection));

Response response = responseFuture.get(
        deadline.remainingNanos(), TimeUnit.NANOSECONDS);
```

Mỗi lần chờ dùng **thời gian còn lại**, không đặt lại toàn bộ hai giây. Trong code thật, deadline cần được truyền qua ranh giới module một cách rõ ràng và được ánh xạ sang API timeout của HTTP/database. Nếu một tầng ném timeout, caller phải quyết định có hủy các task đang chạy hay không.

## 16. Các lỗi thiết kế thường gặp

| Cách làm sai | Hậu quả | Cách làm phù hợp |
|---|---|---|
| Bắt `TimeoutException` rồi nghĩ task đã dừng | Task tiếp tục tiêu thụ worker/tài nguyên | Quyết định rõ có gọi cancel hay để chạy nền |
| Gọi `cancel(true)` rồi nghĩ thread chắc chắn thoát | Task có thể bỏ qua interrupt | Thiết kế cancellation cooperative và cleanup |
| Dùng cùng timeout mới cho từng Future | Tổng thời gian nhóm vượt ngân sách | Dùng deadline chung, tính remaining time |
| Dùng `shutdownNow()` khi một request timeout trên pool dùng chung | Ảnh hưởng các task/request khác | Hủy Future cụ thể hoặc tách executor theo workload |
| Nuốt `InterruptedException` | Mất tín hiệu hủy của caller/worker | Truyền exception hoặc khôi phục interrupt |
| Coi `isDone()` là thành công | Task có thể bị hủy hoặc kết thúc bằng lỗi | Phân biệt `isCancelled` và đọc `get` |
| Coi `orTimeout` là interrupt nguồn | I/O hoặc computation bên dưới có thể vẫn chạy | Nối cancellation tới API nguồn |
| Dùng timeout duy nhất ở Future cho toàn bộ workflow | Downstream có thể tiếp tục giữ connection sau timeout | Cấu hình timeout từng tầng và lan truyền deadline |
| Retry ngay vô hạn khi timeout | Tăng tải và tạo nhiều task trùng lặp | Retry có giới hạn, backoff, idempotency và deadline |

## 17. Chọn chính sách theo nghiệp vụ

Không có một phản ứng đúng cho mọi timeout. Hãy phân loại:

| Loại tác vụ | Khi caller hết hạn chờ | Chính sách thường phù hợp |
|---|---|---|
| Tính toán thuần, kết quả không còn cần | Hủy nếu task hợp tác được | `cancel(true)` và kiểm tra interrupt |
| Tạo báo cáo có thể hoàn tất nền | Có thể để task tiếp tục | Lưu trạng thái job và cho client truy vấn sau |
| Gọi dịch vụ ngoài có timeout riêng | Cần dừng request nguồn nếu có thể | Dùng timeout/cancel của HTTP client, giải phóng connection |
| Ghi dữ liệu quan trọng | Không thể tùy tiện bỏ giữa chừng | Thiết kế transaction, idempotency và trạng thái phục hồi |
| Nhóm task phục vụ một request | Có thể hủy các task còn lại khi deadline chung hết | `invokeAll(timeout)` hoặc quản lý Future/deadline riêng |
| Task nền không phụ thuộc request | Caller có thể ngừng chờ nhưng job tiếp tục | Theo dõi job bằng ID và trạng thái hoàn tất |

Cần quyết định từ trước: timeout là **trả lời chậm cho caller**, **hủy công việc**, hay **chuyển công việc sang xử lý nền**. Ba chính sách này dẫn tới kiến trúc và cách đo metric khác nhau.

## 18. Bài thực hành

**Bối cảnh:** Một hệ thống báo cáo gửi tác vụ tạo file vào executor. API HTTP cần phản hồi trong 500 ms, nhưng một số báo cáo có thể mất vài giây.

### Bài A — Chứng minh timeout không hủy

1. Submit một `Callable` ngủ hai giây rồi trả về chuỗi.
2. Gọi `get(500, MILLISECONDS)`.
3. Bắt `TimeoutException` và in `isDone`/`isCancelled`.
4. Chờ thêm và gọi `get` lần nữa.
5. Giải thích vì sao task vẫn trả kết quả.

### Bài B — Hủy có interrupt

1. Tạo một task vòng lặp kiểm tra `Thread.currentThread().isInterrupted()`.
2. Gọi `get(timeout)` và khi timeout thì `cancel(true)`.
3. Ghi log tại điểm task nhận interrupt và trong `finally`.
4. So sánh với một task cố tình bỏ qua interrupt.
5. Giải thích vì sao Future cancelled không chứng minh worker đã thoát.

### Bài C — Deadline chung

1. Submit ba Future.
2. Đặt ngân sách tổng 2 giây từ trước lần submit đầu tiên.
3. Lấy kết quả từng Future với remaining time.
4. So sánh với việc gọi mỗi Future `get(2, SECONDS)`.
5. Quy định điều gì xảy ra với các Future còn lại khi ngân sách chung hết.

### Bài D — invokeAll và get(timeout)

1. Tạo ba Callable có thời gian xử lý khác nhau.
2. Thử `invokeAll(tasks, timeout, unit)`.
3. Kiểm tra các Future đã bị hủy sau khi invokeAll trả về do timeout.
4. So sánh với việc submit từng task rồi chỉ gọi `get(timeout)` trên một Future.
5. Giải thích vì sao hai API có hợp đồng khác nhau.

### Bài E — Timeout ở tầng HTTP

Thiết kế một workflow gồm chờ connection, gọi HTTP và xử lý response. Xác định timeout cho từng tầng, deadline tổng, và cơ chế cancellation để tránh task vẫn giữ connection sau khi caller đã trả timeout.

**Tiêu chí hoàn thành:** phân biệt đúng `TimeoutException` với `CancellationException`, giải thích semantics `cancel(true/false)`, xử lý interrupt, dùng deadline chung và không giả định timeout của Future tự dừng I/O.

## 19. Ghi nhớ trọng tâm

- `Future.get(timeout, unit)` chỉ giới hạn **thời gian caller chờ**; `TimeoutException` không tự động hủy task.
- Sau timeout, Future có thể vẫn đang chạy, đang chờ queue hoặc hoàn tất ngay sau đó.
- `cancel(false)` yêu cầu hủy nhưng không interrupt worker đang chạy; `cancel(true)` có thể gửi interrupt nếu task đang chạy.
- Interrupt là tín hiệu hợp tác. Task phải kiểm tra hoặc dùng API interruptible; Java không cưỡng bức dừng thread an toàn.
- Sau khi Future bị hủy, `get()` ném `CancellationException`; `isDone()` cũng true cho task hoàn tất bình thường, bất thường hoặc cancelled.
- `InterruptedException` nói về thread caller bị ngắt khi chờ; hãy truyền exception hoặc khôi phục interrupt status.
- `ExecutionException` báo task thất bại; xem `getCause()` để xử lý lỗi gốc.
- Timeout của `get` bắt đầu từ lúc gọi `get`. Dùng `System.nanoTime()` và remaining time nếu cần deadline tính từ lúc submit hoặc deadline chung cho nhiều tầng.
- `invokeAll(timeout)` có hợp đồng hủy các task chưa hoàn tất khi hết hạn; khác với gọi `Future.get(timeout)` riêng lẻ.
- `CompletableFuture.orTimeout` thay đổi trạng thái hoàn tất của future nhưng không bảo đảm dừng computation hoặc I/O nguồn.
- Timeout ở caller cần được phối hợp với timeout/cancellation ở HTTP, database, connection pool và các tài nguyên downstream.

### Tài liệu tham khảo chuẩn

- [Java SE API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html)
- [Java SE API — Callable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Callable.html)
- [Java SE API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Java SE API — TimeUnit](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeUnit.html)
- [Java SE API — TimeoutException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/TimeoutException.html)
- [Java SE API — CancellationException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CancellationException.html)
- [Java SE API — CompletableFuture](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [Java Language Specification — mục 17.4.5, Happens-before Order](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4.5)
