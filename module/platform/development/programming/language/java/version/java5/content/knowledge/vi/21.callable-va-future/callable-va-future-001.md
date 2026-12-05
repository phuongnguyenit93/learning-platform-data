# Callable<V>, giá trị trả về và ngoại lệ của tác vụ

## 1. Vì sao cần Callable và Future?

Trong ứng dụng đa luồng, một tác vụ thường cần làm nhiều hơn việc thực hiện một hành động rồi kết thúc. Tác vụ có thể phải **trả kết quả**, báo lỗi, bị hủy hoặc cần được chờ trong một khoảng thời gian nhất định.

`Runnable` chỉ có phương thức `run()` trả về `void`. Từ Java 5, `Callable<V>` bổ sung một hợp đồng tác vụ có kiểu kết quả `V` và cho phép khai báo ngoại lệ checked. Khi gửi `Callable` vào `ExecutorService`, phương thức `submit` trả về `Future<V>` để theo dõi kết quả đó.

Ba thành phần có trách nhiệm riêng:

- **`Callable<V>`** mô tả công việc và kiểu dữ liệu kết quả.
- **`ExecutorService`** tiếp nhận và quyết định nơi, thời điểm thực thi công việc.
- **`Future<V>`** đại diện cho kết quả sẽ có, cho phép chờ, kiểm tra trạng thái hoặc yêu cầu hủy.

Ví dụ ngắn:

```java
Callable<Integer> calculate = new Callable<Integer>() {
    @Override
    public Integer call() throws Exception {
        return 20 + 22;
    }
};

ExecutorService executor = Executors.newSingleThreadExecutor();
Future<Integer> future = executor.submit(calculate);

try {
    Integer result = future.get();
    System.out.println(result); // 42
} finally {
    executor.shutdown();
}
```

Trong ví dụ, `submit` không trực tiếp trả về số `42`; nó trả về một `Future<Integer>`. Khi gọi `get()`, chương trình chờ tác vụ hoàn tất và nhận giá trị `Integer`.

Các API này được giới thiệu từ Java 5 và vẫn là nền tảng hữu ích trong Java hiện đại, kể cả khi ứng dụng sử dụng thread pool, virtual threads hoặc các API bất đồng bộ cấp cao hơn.

## 2. Hợp đồng của Callable<V>

`Callable<V>` thuộc `java.util.concurrent` và có một phương thức:

```java
public interface Callable<V> {
    V call() throws Exception;
}
```

Hai điểm khác biệt quan trọng so với `Runnable`:

1. `call()` trả về một giá trị kiểu `V`; `V` có thể là bất kỳ kiểu tham chiếu nào phù hợp với generic.
2. `call()` khai báo `throws Exception`, vì vậy phần triển khai có thể ném ngoại lệ checked như `IOException`, `SQLException` hoặc `InterruptedException`.

Ví dụ tác vụ đọc dữ liệu:

```java
import java.io.IOException;
import java.util.concurrent.Callable;

final class ReadReport implements Callable<String> {
    private final String reportId;

    ReadReport(String reportId) {
        this.reportId = reportId;
    }

    @Override
    public String call() throws IOException {
        if (reportId == null || reportId.length() == 0) {
            throw new IOException("Report ID is missing");
        }

        return "Report: " + reportId;
    }
}
```

`Callable<String>` nghĩa là khi chạy thành công, `call()` trả về một `String`. Nếu có lỗi, phương thức có thể ném ngoại lệ. Kiểu `V` mô tả **kết quả khi thành công**, không phải kiểu ngoại lệ.

### 2.1. Callable không tự tạo luồng

Tạo một đối tượng `Callable` chỉ mới mô tả tác vụ:

```java
Callable<Long> task = new Callable<Long>() {
    @Override
    public Long call() {
        return System.currentTimeMillis();
    }
};
```

Chưa có công việc nào chạy chỉ vì biến `task` được tạo. Muốn thực thi, cần một cơ chế nhận tác vụ, thường là `ExecutorService.submit(task)`, hoặc bọc nó trong `FutureTask` rồi đưa cho một `Executor`.

Cách tách biệt này giúp có thể kiểm thử phần tính toán riêng, đồng thời thay đổi executor theo nhu cầu vận hành.

## 3. Callable so với Runnable

| Đặc điểm | `Runnable` | `Callable<V>` |
| --- | --- | --- |
| Phương thức | `run()` | `call()` |
| Giá trị trả về | `void` | `V` |
| Khai báo checked exception | Không thể khai báo checked exception trong chữ ký `run()` | Có thể khai báo `throws Exception` |
| Gửi qua `ExecutorService` | `execute` hoặc `submit` | `submit` |
| Future | `submit(Runnable)` trả `Future<?>` | `submit(Callable<V>)` trả `Future<V>` |

Dùng `Runnable` khi tác vụ chủ yếu thực hiện side effect và không cần trả dữ liệu trực tiếp. Dùng `Callable<V>` khi cần kết quả có kiểu, hoặc muốn để lỗi checked đi qua hợp đồng tác vụ.

Ví dụ `Runnable` có thể vẫn được gửi bằng `submit`:

```java
Future<?> completed = executor.submit(new Runnable() {
    @Override
    public void run() {
        System.out.println("Index rebuilt");
    }
});
```

Khi tác vụ `Runnable` hoàn tất bình thường, `completed.get()` trả về `null`. Future vẫn hữu ích để biết tác vụ đã xong, bị hủy hay thất bại.

## 4. Gửi Callable bằng ExecutorService.submit

`ExecutorService` có overload:

```java
<T> Future<T> submit(Callable<T> task);
```

Nó tiếp nhận một `Callable<T>` và trả về `Future<T>` đại diện cho kết quả. Ví dụ đầy đủ:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class CallableSubmitDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(2);

        Callable<Integer> sumTask = new Callable<Integer>() {
            @Override
            public Integer call() {
                int total = 0;
                for (int value = 1; value <= 10; value++) {
                    total += value;
                }
                return total;
            }
        };

        try {
            Future<Integer> result = executor.submit(sumTask);
            System.out.println(result.get()); // 55
        } finally {
            executor.shutdown();
        }
    }
}
```

`submit` thường trả về trước khi tác vụ hoàn tất. Executor có thể bắt đầu task ngay, xếp task vào hàng đợi hoặc chờ worker sẵn sàng; mã gọi không nên dựa vào một thứ tự thực thi cụ thể nếu hợp đồng không quy định.

Nếu executor đã shutdown hoặc không thể nhận thêm task, việc gửi có thể bị từ chối bằng `RejectedExecutionException`. Đây là lỗi **ở bước tiếp nhận task**, khác với ngoại lệ do `call()` ném ra sau khi task đã được nhận.

## 5. Future<V> đại diện cho kết quả chưa sẵn sàng

`Future<V>` là một handle cho kết quả tính toán có thể hoàn tất trong tương lai. Nó không nhất thiết chứa ngay một giá trị; ban đầu tác vụ có thể chưa bắt đầu hoặc vẫn đang chạy.

Các phương thức chính:

| Phương thức | Ý nghĩa |
| --- | --- |
| `get()` | Chờ đến khi có kết quả; trả `V` hoặc ném ngoại lệ |
| `get(timeout, unit)` | Chờ tối đa thời gian chỉ định |
| `isDone()` | Kiểm tra tác vụ đã kết thúc hay chưa |
| `isCancelled()` | Kiểm tra tác vụ đã bị hủy hay chưa |
| `cancel(mayInterruptIfRunning)` | Yêu cầu hủy tác vụ |

`isDone()` trả `true` khi task hoàn tất bình thường, hoàn tất do lỗi hoặc đã bị hủy. Vì vậy, `isDone()` không có nghĩa là kết quả thành công.

`Future` cũng không cung cấp một API chuẩn để đọc phần trăm tiến độ. Nếu cần progress, phải thiết kế kênh trạng thái riêng, chẳng hạn callback, event, counter đồng bộ hoặc một đối tượng tiến độ an toàn luồng.

## 6. get(): nhận kết quả và xử lý ngoại lệ

`Future.get()` có chữ ký về cơ bản:

```java
V get() throws InterruptedException, ExecutionException;
```

Có ba tình huống chính:

- **Thành công:** trả về giá trị `V` do `call()` trả về.
- **Tác vụ thất bại:** ném `ExecutionException`, nguyên nhân gốc có thể lấy bằng `getCause()`.
- **Luồng đang chờ bị interrupt:** ném `InterruptedException`.

Ví dụ:

```java
import java.util.concurrent.*;

public class FutureGetDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Future<String> future = executor.submit(() -> "completed");

            try {
                String value = future.get();
                System.out.println(value);
            } catch (ExecutionException ex) {
                Throwable cause = ex.getCause();
                System.err.println("Task failed: " + cause);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                System.err.println("Waiting thread interrupted");
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

Lambda trong ví dụ cần Java 8+. Với cú pháp Java 5, có thể thay bằng lớp ẩn danh:

```java
Callable<String> task = new Callable<String>() {
    @Override
    public String call() {
        return "completed";
    }
};
Future<String> future = executor.submit(task);
```

### 6.1. Vì sao lỗi của call() xuất hiện trong ExecutionException?

`call()` chạy trong worker thread, không chạy trực tiếp trên luồng gọi `get()`. Vì vậy, ngoại lệ do task ném ra được lưu trong trạng thái Future. Khi luồng gọi lấy kết quả, `get()` ném `ExecutionException` để báo rằng phép tính thất bại.

Ví dụ:

```java
Callable<Integer> task = new Callable<Integer>() {
    @Override
    public Integer call() throws Exception {
        throw new java.io.IOException("Cannot read source");
    }
};

Future<Integer> future = executor.submit(task);

try {
    Integer result = future.get();
} catch (ExecutionException ex) {
    Throwable cause = ex.getCause();

    if (cause instanceof java.io.IOException) {
        System.err.println("I/O error: " + cause.getMessage());
    } else {
        System.err.println("Unexpected task error: " + cause);
    }
}
```

Không nên chỉ log `ExecutionException` mà bỏ qua cause nếu cần điều tra lỗi nghiệp vụ. Hãy phân loại nguyên nhân gốc và quyết định retry, báo lỗi hoặc dùng giá trị thay thế theo chính sách ứng dụng.

Ngoại lệ phát sinh khi executor **không nhận task** (ví dụ `RejectedExecutionException`) không phải là lỗi nằm trong kết quả `Future`; nó xảy ra ngay ở lời gọi gửi task.

### 6.2. Callable trả về null vẫn là thành công

`V` có thể là kiểu tham chiếu và `call()` có thể trả về `null`:

```java
Callable<String> noValue = new Callable<String>() {
    @Override
    public String call() {
        return null;
    }
};

Future<String> future = executor.submit(noValue);
String result = future.get(); // null, nhưng task đã hoàn tất bình thường
```

Vì vậy, không dùng `get() == null` để suy ra task chưa xong hoặc thất bại. Dùng `isDone()` để kiểm tra trạng thái, và thiết kế kiểu kết quả/hợp đồng để phân biệt “không có dữ liệu” với “lỗi” nếu nghiệp vụ cần.

## 7. Phân loại các ngoại lệ liên quan đến Future

Các ngoại lệ thường gặp khi làm việc với `Future`:

| Ngoại lệ | Xảy ra khi | Cách xử lý |
| --- | --- | --- |
| `InterruptedException` | Luồng đang chờ `get` hoặc thao tác chờ bị interrupt | Dừng chờ hoặc xử lý theo chính sách; thường khôi phục cờ interrupt nếu không tiếp tục truyền ngoại lệ |
| `ExecutionException` | Task kết thúc do lỗi | Kiểm tra `getCause()`, phân loại nguyên nhân |
| `TimeoutException` | Hết thời gian chờ trong `get(timeout, unit)` | Quyết định tiếp tục chờ, hủy task hoặc trả trạng thái timeout |
| `CancellationException` | Gọi `get()` trên Future đã bị hủy | Xử lý như kết quả không còn khả dụng |
| `RejectedExecutionException` | Executor từ chối nhận task | Xử lý ngay tại bước `submit`/gửi task |

Ví dụ bắt các tình huống của `get`:

```java
try {
    String value = future.get(2, TimeUnit.SECONDS);
    System.out.println(value);
} catch (TimeoutException ex) {
    System.out.println("Task chưa có kết quả trong 2 giây");
} catch (ExecutionException ex) {
    System.err.println("Task failed: " + ex.getCause());
} catch (CancellationException ex) {
    System.out.println("Task đã bị hủy");
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    System.out.println("Luồng chờ bị interrupt");
}
```

`CancellationException` là ngoại lệ unchecked. Nó có thể xảy ra khi Future đã bị hủy trước lúc gọi `get`, nên nếu ứng dụng cho phép hủy task, cần tính đến tình huống này.

## 8. Timeout chỉ giới hạn thời gian chờ

`get(timeout, unit)` cho phép luồng gọi chờ kết quả trong thời hạn. Khi hết hạn, nó ném `TimeoutException`; **task không tự động bị dừng**.

```java
import java.util.concurrent.*;

public class FutureTimeoutDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Future<String> future = executor.submit(() -> {
                Thread.sleep(1000);
                return "done";
            });

            try {
                System.out.println(future.get(100, TimeUnit.MILLISECONDS));
            } catch (TimeoutException ex) {
                System.out.println("Chưa có kết quả đúng hạn");
                future.cancel(true); // Yêu cầu hủy và interrupt nếu đang chạy
            } catch (ExecutionException ex) {
                System.err.println(ex.getCause());
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

Trong ví dụ, timeout sau 100 ms chỉ kết thúc **lần chờ hiện tại**. Lời gọi `cancel(true)` là một quyết định riêng nhằm yêu cầu hủy task.

Nếu không gọi `cancel`, task có thể tiếp tục chạy và hoàn tất sau đó. Nếu gọi `cancel`, task có thể vẫn chạy một thời gian nếu không phản hồi interrupt.

## 9. Hủy tác vụ và cơ chế interrupt

`Future.cancel(boolean mayInterruptIfRunning)` yêu cầu hủy computation:

- Nếu task chưa bắt đầu và hủy thành công, task sẽ không được chạy.
- Nếu task đang chạy, `mayInterruptIfRunning=true` cho phép gửi interrupt đến luồng đang thực thi.
- Nếu task đã hoàn tất hoặc không thể hủy, phương thức trả về `false`.
- Nếu hủy thành công, `get()` sẽ ném `CancellationException`.

**Interrupt là tín hiệu hợp tác, không phải lệnh cưỡng bức kết thúc thread.** Task phải phản hồi tín hiệu này hoặc gọi API có thể bị interrupt.

Ví dụ tác vụ chạy lâu có thể dừng hợp tác:

```java
Callable<Integer> scanTask = new Callable<Integer>() {
    @Override
    public Integer call() throws InterruptedException {
        int processed = 0;

        while (processed < 1_000_000) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Scan cancelled");
            }

            // Xử lý một phần công việc
            processed++;
        }

        return processed;
    }
};
```

Nếu task gọi `Thread.sleep`, `wait` hoặc thao tác interruptible khác, nó có thể nhận `InterruptedException`. Khi đã xử lý xong và muốn truyền tín hiệu lên tầng gọi, có thể ném ngoại lệ đó tiếp vì `Callable.call()` cho phép `throws Exception`.

Nếu bắt `InterruptedException` nhưng không truyền tiếp, hãy cân nhắc khôi phục trạng thái:

```java
try {
    performInterruptibleWork();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
```

Không viết task bỏ qua interrupt trong vòng lặp vô hạn; điều đó làm cho yêu cầu hủy khó có hiệu lực và có thể khiến executor không kết thúc đúng hạn.

## 10. Các overload submit và giá trị Future

`ExecutorService` có ba dạng `submit` thường gặp:

| Chữ ký | Giá trị Future |
| --- | --- |
| `submit(Callable<T> task)` | Kết quả `T` do `call()` trả về |
| `submit(Runnable task)` | `Future<?>`; `get()` trả `null` khi task hoàn tất bình thường |
| `submit(Runnable task, T result)` | `Future<T>`; `get()` trả giá trị `result` đã truyền nếu task hoàn tất bình thường |

Ví dụ overload nhận kết quả định trước:

```java
Runnable writeLog = new Runnable() {
    @Override
    public void run() {
        System.out.println("Log written");
    }
};

Future<String> future = executor.submit(writeLog, "OK");
System.out.println(future.get()); // OK
```

Ở đây `Runnable` không tự trả về `"OK"`. Giá trị Future là đối số `result` do caller cung cấp, được trả về khi Runnable hoàn tất bình thường.

Nếu Runnable thất bại, Future vẫn ghi nhận lỗi và `get()` ném `ExecutionException`, không trả giá trị `result`.

## 11. Future và nhóm tác vụ: invokeAll, invokeAny

Khi cần gửi nhiều `Callable`, `ExecutorService` có thể thực hiện nhóm tác vụ.

### 11.1. invokeAll: chờ tất cả tác vụ

`invokeAll` nhận một collection các Callable và trả danh sách Future tương ứng. Phương thức chỉ trả về khi tất cả task hoàn tất hoặc bị hủy; thứ tự Future trong danh sách tương ứng với thứ tự các task đầu vào.

```java
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.*;

ExecutorService executor = Executors.newFixedThreadPool(3);

List<Callable<Integer>> tasks = Arrays.asList(
        () -> 10,
        () -> 20,
        () -> 30
);

try {
    List<Future<Integer>> results = executor.invokeAll(tasks);

    for (Future<Integer> result : results) {
        System.out.println(result.get());
    }
} finally {
    executor.shutdown();
}
```

Lambda trong ví dụ cần Java 8+. Với Java 5, có thể thay từng lambda bằng một lớp ẩn danh `Callable<Integer>`.

`invokeAll` cũng có overload nhận timeout. Nếu hết thời hạn trước khi mọi task hoàn tất, các task chưa hoàn tất sẽ bị hủy theo hợp đồng API. Nếu luồng gọi bị interrupt, các task chưa hoàn tất cũng được hủy.

### 11.2. invokeAny: lấy kết quả thành công đầu tiên

`invokeAny` trả kết quả của **một task hoàn tất thành công** trong nhóm; các task còn lại chưa hoàn tất sẽ bị hủy khi phương thức trả về.

```java
List<Callable<String>> replicas = Arrays.asList(
        () -> queryReplica("replica-A"),
        () -> queryReplica("replica-B"),
        () -> queryReplica("replica-C")
);

String response = executor.invokeAny(replicas);
```

Đoạn mã là minh họa, giả định `queryReplica` đã được định nghĩa. `invokeAny` hữu ích khi có nhiều nguồn thay thế và chỉ cần một kết quả thành công.

Nếu tất cả task đều thất bại, phương thức ném `ExecutionException`. Overload có timeout có thể ném `TimeoutException`; việc chờ bị interrupt có thể ném `InterruptedException`.

Không dùng `invokeAny` nếu nghiệp vụ cần tổng hợp **mọi kết quả**; khi đó `invokeAll` hoặc một cơ chế tổng hợp phù hợp hơn.

## 12. Memory consistency giữa submit, call và get

Executor và Future không chỉ là API điều phối. Chúng còn có bảo đảm bộ nhớ được quy định trong Java concurrency API:

- Các hành động trong luồng trước khi submit task vào `ExecutorService` happens-before các hành động của task.
- Các hành động trong task happens-before việc lấy kết quả thành công thông qua `Future.get()`.

Có thể hình dung:

```text
Luồng gửi task                         Luồng worker
---------------                        ------------
Tạo Request
Gán request.id
submit(callable)  -------------------> call()
                                       Đọc request.id
                                       Tính kết quả
                                       Hoàn tất task
        <----------------------------- Future.get()
Nhận kết quả
```

Ví dụ:

```java
final class Request {
    final String id;

    Request(String id) {
        this.id = id;
    }
}

Request request = new Request("REQ-100");

Future<String> future = executor.submit(new Callable<String>() {
    @Override
    public String call() {
        return "processed-" + request.id;
    }
});

String result = future.get();
System.out.println(result); // processed-REQ-100
```

Các thao tác khởi tạo `request` trước `submit` được công bố cho task theo hợp đồng ExecutorService. Việc task tạo kết quả trước khi hoàn tất được công bố cho luồng nhận kết quả qua `get()`.

Tuy nhiên, nếu luồng gửi tiếp tục sửa `request` sau `submit` trong khi worker đọc, quan hệ trên không tự đồng bộ các thao tác sửa sau đó. Dùng dữ liệu đầu vào bất biến, snapshot hoặc cơ chế đồng bộ riêng.

## 13. Future có phải là CompletableFuture không?

`Future<V>` là hợp đồng theo dõi một computation và lấy kết quả. Từ Java 8, `CompletableFuture<V>` bổ sung khả năng hoàn tất thủ công, nối chuỗi xử lý và kết hợp nhiều computation thông qua `CompletionStage`.

Ví dụ Java 8+:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> calculation =
        CompletableFuture.supplyAsync(() -> 20 + 22);

CompletableFuture<String> message =
        calculation.thenApply(value -> "Result: " + value);

System.out.println(message.join()); // Result: 42
```

`CompletableFuture` triển khai `Future` và `CompletionStage`, phù hợp khi cần xây dựng pipeline bất đồng bộ. `Callable` vẫn hữu ích khi công việc được mô tả bằng `call()` và được submit vào `ExecutorService`.

Không nên thay thế mọi `Future` bằng `CompletableFuture` chỉ vì API mới hơn. Chọn theo nhu cầu:

- Một task, một kết quả và cách chờ đơn giản: `Callable` + `Future`.
- Nhiều bước xử lý phụ thuộc kết quả trước, kết hợp nhiều nguồn hoặc xử lý hoàn tất theo chuỗi: cân nhắc `CompletableFuture`.
- Cần kiểm soát executor: cả hai mô hình đều có thể nhận executor phù hợp ở các API tương ứng.

## 14. Thiết kế Callable tốt và xử lý ngoại lệ đúng tầng

Một `Callable` nên tập trung vào **một đơn vị công việc có kết quả rõ ràng**. Hãy đưa dữ liệu đầu vào qua constructor hoặc tham số được đóng gói, và tránh phụ thuộc vào trạng thái mutable dùng chung không có đồng bộ.

Các nguyên tắc:

1. **Kiểu kết quả rõ ràng:** dùng `Callable<Report>` nếu kết quả là báo cáo, `Callable<Integer>` nếu là số đếm.
2. **Ngoại lệ có ý nghĩa:** ném ngoại lệ mô tả lỗi thực sự; đừng nuốt lỗi rồi trả về một giá trị giả nếu caller cần phân biệt thất bại.
3. **Xử lý cause ở tầng gọi:** tầng gọi `get()` phân loại `ExecutionException.getCause()` và quyết định retry, báo lỗi hoặc fallback.
4. **Không biến lỗi thành null tùy tiện:** `null` có thể là kết quả hợp lệ; dùng kiểu kết quả hoặc hợp đồng riêng để diễn đạt trường hợp không có dữ liệu.
5. **Tôn trọng interrupt:** task dài hoặc có thao tác chờ nên phản hồi tín hiệu hủy.
6. **Quản lý executor đúng chủ sở hữu:** thành phần tạo executor chịu trách nhiệm shutdown; thành phần chỉ nhận executor được chia sẻ không tự đóng nó nếu không được giao quyền.
7. **Không chờ kết quả trên luồng không phù hợp:** `get()` có thể block; tránh gọi trên event loop hoặc luồng phục vụ request nếu độ trễ không cho phép.

### 14.1. Khi nào retry?

Retry là chính sách nghiệp vụ, không phải tính năng tự động của Future. Nếu `call()` thất bại do lỗi tạm thời, caller có thể tạo task mới và submit lại, nhưng cần:

- Phân biệt lỗi tạm thời với lỗi vĩnh viễn.
- Giới hạn số lần retry và tổng thời gian.
- Dùng backoff phù hợp, tránh retry đồng loạt gây quá tải.
- Bảo đảm thao tác có tính idempotent hoặc có khóa chống thực hiện trùng.
- Không retry `CancellationException` hoặc lỗi cấu hình một cách vô điều kiện.

Mỗi lần `submit` tạo một Future mới đại diện cho lần chạy đó; Future đã thất bại không tự chạy lại.

## 15. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ tạo Callable là task tự chạy | Chỉ tạo mô tả công việc, chưa có executor thực thi | Gửi qua `ExecutorService.submit` |
| Mong `submit(Callable)` trả trực tiếp kết quả | Nhận về `Future<V>`, không phải `V` | Gọi `get()` khi cần kết quả |
| Bắt ngoại lệ nghiệp vụ trực tiếp quanh `submit` | Lỗi trong `call()` thường được lưu vào Future | Bắt `ExecutionException` khi lấy kết quả |
| Bỏ qua `ExecutionException.getCause()` | Mất nguyên nhân gốc | Phân loại và ghi nhận cause |
| Cho rằng timeout tự dừng task | Task có thể tiếp tục chạy | Gọi `cancel` nếu chính sách yêu cầu, viết task phản hồi interrupt |
| Cho rằng `cancel(true)` cưỡng bức kết thúc thread | Interrupt chỉ là tín hiệu hợp tác | Kiểm tra interrupt và thoát đúng cách |
| Dùng `get() == null` để kiểm tra task chưa xong | Callable có thể trả null hợp lệ; Runnable submit cũng trả null khi thành công | Dùng `isDone` và hợp đồng kết quả |
| Không xử lý `InterruptedException` đúng cách | Mất tín hiệu interrupt | Truyền tiếp hoặc khôi phục cờ interrupt |
| Submit rồi get ngay từng task | Làm các tác vụ bị chờ tuần tự | Gửi nhóm task trước, thu kết quả sau |
| Quên shutdown executor | Worker có thể giữ ứng dụng tiếp tục chạy | Đóng executor theo quyền sở hữu |
| Retry mọi lỗi không giới hạn | Gây quá tải hoặc lặp side effect | Phân loại lỗi, giới hạn retry và dùng idempotency |

## 16. Bài tập thực hành

**Bài tập 1 — Callable trả kết quả.** Viết `Callable<Integer>` tính tổng các số từ 1 đến 100. Gửi qua `ExecutorService`, nhận `Future<Integer>` và in kết quả. Giải thích vì sao kiểu Future là `Integer`.

**Bài tập 2 — Ngoại lệ checked.** Viết `Callable<String>` đọc một đường dẫn và ném `IOException` khi đường dẫn rỗng. Khi gọi `get()`, bắt `ExecutionException`, lấy cause và xử lý trường hợp `IOException`.

**Bài tập 3 — Timeout và hủy.** Viết task ngủ trong một khoảng thời gian, gọi `get(100, TimeUnit.MILLISECONDS)`, bắt `TimeoutException`, rồi thử `cancel(true)`. Quan sát task phản hồi interrupt như thế nào.

**Bài tập 4 — Phân biệt lỗi submit và lỗi call.** Cấu hình executor đã shutdown rồi thử submit task để quan sát `RejectedExecutionException`. Sau đó dùng executor hoạt động và gửi Callable ném ngoại lệ để quan sát `ExecutionException` tại `get()`.

**Bài tập 5 — Runnable có Future.** Gửi một `Runnable` bằng `submit`, lấy `Future<?>` và gọi `get()`. Vì sao kết quả bình thường là `null`? Thử overload `submit(Runnable, result)` để nhận một giá trị định trước.

**Bài tập 6 — Nhóm tác vụ.** Tạo ba Callable trả về ba số khác nhau. Dùng `invokeAll` để lấy mọi kết quả; sau đó dùng `invokeAny` để lấy một kết quả thành công. Giải thích khác biệt về mục tiêu và vòng đời các task còn lại.

## 17. Ghi nhớ

- **`Callable<V>`** mô tả một tác vụ có kết quả kiểu `V`; `call()` có thể khai báo `throws Exception`.
- **`ExecutorService.submit(Callable<V>)`** trả `Future<V>`; kết quả chỉ được lấy khi gọi `get()`.
- Nếu `call()` thất bại, `get()` ném `ExecutionException`; dùng `getCause()` để tìm ngoại lệ gốc. `InterruptedException`, `TimeoutException` và `CancellationException` biểu diễn các tình huống khác nhau.
- Timeout giới hạn thời gian chờ; hủy task là thao tác riêng. `cancel(true)` yêu cầu interrupt, không cưỡng bức dừng mã đang chạy.
- `submit(Runnable)` vẫn trả Future để theo dõi hoàn tất/lỗi; kết quả thành công là `null`. Overload nhận `result` trả lại giá trị đã cung cấp.
- Executor/Future có bảo đảm memory consistency cho các hành động trước submit và trước khi lấy kết quả thành công qua `get()`; các lần sửa mutable sau đó vẫn cần đồng bộ riêng.
- Dùng `invokeAll` khi cần kết quả của mọi task, `invokeAny` khi chỉ cần một kết quả thành công; cân nhắc `CompletableFuture` cho pipeline bất đồng bộ phức tạp hơn.

