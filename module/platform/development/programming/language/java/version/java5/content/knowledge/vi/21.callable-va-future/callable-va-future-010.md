# invokeAll và chờ một nhóm kết quả

## 1. Khi cần gửi nhiều tác vụ và chờ cả nhóm

Một ứng dụng có thể cần gọi nhiều dịch vụ độc lập, tính nhiều phần dữ liệu hoặc xử lý một nhóm công việc rồi tổng hợp kết quả. Nếu gửi từng tác vụ bằng `submit()` và gọi `Future.get()` ngay sau mỗi lần gửi, luồng gọi có thể chờ tác vụ thứ nhất hoàn tất trước khi gửi tác vụ thứ hai. Cách đó vô tình tuần tự hóa một phần công việc.

`ExecutorService.invokeAll()` giải quyết tình huống **gửi một nhóm `Callable` và chờ cho đến khi toàn bộ nhóm hoàn tất**, hoặc đến khi hết thời hạn nếu dùng overload có timeout. Phương thức trả về danh sách `Future` để caller đọc kết quả, kiểm tra exception hoặc trạng thái hủy.

`invokeAll` là API đồng thời có từ Java 5 và vẫn được dùng trong Java hiện đại. Nó phù hợp khi caller cần kết quả của **tất cả tác vụ**. Nếu chỉ cần một kết quả thành công, `invokeAny` có ngữ nghĩa khác; nếu muốn xử lý kết quả ngay khi từng tác vụ hoàn thành, `ExecutorCompletionService` thường phù hợp hơn.

Sau bài học, bạn có thể:

- Dùng hai overload của `invokeAll` với và không có timeout.
- Hiểu vì sao thứ tự danh sách `Future` khớp thứ tự collection đầu vào, không phải thứ tự hoàn tất.
- Đọc kết quả và xử lý `ExecutionException`, `CancellationException`.
- Phân biệt timeout, cancellation và interruption.
- Chọn giữa `invokeAll`, `invokeAny` và `ExecutorCompletionService`.
- Quản lý executor, tránh deadlock khi chờ nhóm tác vụ trong chính pool đang chạy caller.

## 2. invokeAll hoạt động như thế nào?

`ExecutorService` cung cấp hai overload:

```java
<T> List<Future<T>> invokeAll(
        Collection<? extends Callable<T>> tasks)
        throws InterruptedException;

<T> List<Future<T>> invokeAll(
        Collection<? extends Callable<T>> tasks,
        long timeout,
        TimeUnit unit)
        throws InterruptedException;
```

Quy trình khái quát:

```mermaid
flowchart TD
    A[Caller tạo nhóm Callable] --> B[Gọi invokeAll]
    B --> C[Executor tiếp nhận các tác vụ]
    C --> D[Caller chờ nhóm hoàn tất]
    D --> E{Đã hoàn tất cả nhóm?}
    E -- Có --> F[Trả List Future theo thứ tự đầu vào]
    E -- Chưa, có timeout --> G[Hết thời hạn]
    G --> H[Hủy các tác vụ chưa hoàn tất]
    H --> F
    E -- Chưa, bị interrupt --> I[Hủy tác vụ chưa hoàn tất]
    I --> J[Ném InterruptedException]
```

Với overload không timeout, phương thức chờ cho đến khi tất cả tác vụ hoàn tất. Một tác vụ hoàn tất khi trả về bình thường hoặc kết thúc bằng exception. **Một tác vụ thất bại không khiến `invokeAll` lập tức dừng chờ các tác vụ còn lại**; exception được lưu trong `Future` tương ứng và caller sẽ nhận được khi gọi `get()`.

Với overload có timeout, phương thức chờ cho đến khi toàn bộ tác vụ hoàn tất, hết thời hạn hoặc luồng caller bị interrupt. Khi timeout hết, các tác vụ chưa hoàn tất bị yêu cầu hủy và phương thức trả danh sách `Future`. Những Future đã bị hủy cần được nhận diện trước khi gọi `get()`.

Nếu luồng caller bị interrupt trong lúc chờ, `invokeAll` ném `InterruptedException`. Theo hợp đồng, các tác vụ chưa hoàn tất bị hủy. Caller cần quyết định có truyền tiếp interruption hay khôi phục cờ interrupt khi xử lý exception.

## 3. Thứ tự Future trả về là thứ tự đầu vào

Một điểm rất quan trọng: danh sách do `invokeAll` trả về **có thứ tự tương ứng với thứ tự duyệt collection tác vụ đầu vào**. Đây không phải thứ tự các tác vụ hoàn tất.

Ví dụ:

```java
List<Callable<String>> tasks = Arrays.asList(
        () -> "task-A",
        () -> "task-B",
        () -> "task-C"
);

List<Future<String>> futures = executor.invokeAll(tasks);
```

`futures.get(0)` tương ứng với `task-A`, `futures.get(1)` tương ứng với `task-B` và `futures.get(2)` tương ứng với `task-C`, bất kể tác vụ nào hoàn tất trước.

Giả sử thứ tự hoàn tất thực tế là:

```text
Thứ tự gửi:       A  -> B  -> C
Thứ tự hoàn tất:  C  -> A  -> B
Thứ tự Future:    A  -> B  -> C
```

Đây là điều hữu ích khi cần ghép kết quả với đầu vào ban đầu. Nhưng nếu muốn xử lý ngay tác vụ nào xong trước, không nên đợi theo thứ tự danh sách Future; xem `ExecutorCompletionService` ở phần sau.

## 4. Ví dụ hoàn chỉnh: gửi nhóm Callable và lấy mọi kết quả

Ví dụ sau dùng `Callable` trả về giá trị, `invokeAll` để gửi cả nhóm và `Future.get()` để lấy kết quả. Mã tương thích Java 8+:

```java
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class InvokeAllDemo {
    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newFixedThreadPool(3);

        List<Callable<Integer>> tasks = Arrays.asList(
                () -> calculate(10),
                () -> calculate(20),
                () -> calculate(30)
        );

        try {
            List<Future<Integer>> futures = executor.invokeAll(tasks);

            // Future giữ đúng vị trí tương ứng với task đầu vào.
            for (int i = 0; i < futures.size(); i++) {
                try {
                    Integer value = futures.get(i).get();
                    System.out.println("Task " + i + " = " + value);
                } catch (ExecutionException e) {
                    System.err.println(
                            "Task " + i + " failed: " + e.getCause());
                }
            }
        } finally {
            executor.shutdown();
        }
    }

    private static int calculate(int input) {
        return input * 2;
    }
}
```

Kết quả:

```text
Task 0 = 20
Task 1 = 40
Task 2 = 60
```

Trong ví dụ này, `invokeAll` đã chờ toàn bộ tác vụ hoàn tất trước khi trả danh sách. Vì vậy, các lần `Future.get()` sau đó thường trả kết quả ngay, không phải chờ tác vụ tiếp tục chạy.

### 4.1. Vì sao dùng Callable thay cho Runnable?

`Runnable.run()` không trả kết quả và không khai báo checked exception. `Callable<V>.call()` trả về giá trị kiểu `V` và có thể ném exception:

```java
Callable<Integer> task = () -> {
    if (System.currentTimeMillis() % 2 == 0) {
        return 42;
    }
    throw new IllegalStateException("Calculation unavailable");
};
```

`invokeAll` nhận collection của `Callable<T>` vì mỗi tác vụ có thể tạo một kết quả để caller thu thập. Khi tác vụ ném exception, `Future` của nó hoàn tất bất thường; exception được quan sát khi gọi `get()`.

## 5. Một tác vụ thất bại không làm invokeAll fail-fast

`invokeAll` chờ toàn bộ nhóm hoàn tất. Nếu một `Callable` ném exception, các tác vụ khác vẫn được tiếp tục thực thi theo chính sách executor; phương thức không tự hủy cả nhóm chỉ vì có một tác vụ thất bại.

Ví dụ:

```java
List<Callable<String>> tasks = Arrays.asList(
        () -> "success-A",
        () -> {
            throw new IllegalArgumentException("bad input");
        },
        () -> "success-C"
);

List<Future<String>> futures = executor.invokeAll(tasks);

for (int i = 0; i < futures.size(); i++) {
    try {
        System.out.println(futures.get(i).get());
    } catch (ExecutionException e) {
        System.out.println("Task " + i + " error: " + e.getCause());
    }
}
```

Kết quả có hai giá trị thành công và một lỗi ở vị trí tác vụ thứ hai. Caller có thể tiếp tục xử lý các kết quả khác thay vì mất cả nhóm.

Các exception quan trọng khi đọc Future:

| Exception | Ý nghĩa |
| --- | --- |
| `ExecutionException` | Tác vụ kết thúc bằng exception; xem nguyên nhân qua `getCause()` |
| `CancellationException` | Future đã bị hủy; không có kết quả bình thường để lấy |
| `InterruptedException` | Luồng gọi `get()` bị interrupt trong khi chờ |

Sau một lần `invokeAll` không timeout trả về thành công, các Future trong danh sách đã hoàn tất, nên `get()` không cần chờ thêm. Tuy vậy, `get()` vẫn có thể ném `ExecutionException` nếu tác vụ thất bại hoặc `CancellationException` nếu Future bị hủy bởi một cơ chế khác sau đó.

## 6. invokeAll có timeout

Overload có timeout phù hợp khi caller chỉ có thể chờ một khoảng thời gian nhất định:

```java
List<Future<String>> futures = executor.invokeAll(
        tasks,
        500,
        TimeUnit.MILLISECONDS
);
```

Khi phương thức trả về vì hết thời hạn:

- Tác vụ đã hoàn tất giữ kết quả hoặc exception trong Future tương ứng.
- Tác vụ chưa hoàn tất bị yêu cầu hủy.
- Danh sách Future vẫn có thứ tự tương ứng với collection đầu vào.
- Caller phải kiểm tra trạng thái hủy trước khi gọi `get()`.

Ví dụ xử lý:

```java
for (int i = 0; i < futures.size(); i++) {
    Future<String> future = futures.get(i);

    if (future.isCancelled()) {
        System.out.println("Task " + i + " timed out or was cancelled");
        continue;
    }

    try {
        System.out.println("Task " + i + ": " + future.get());
    } catch (ExecutionException e) {
        System.err.println("Task " + i + " failed: " + e.getCause());
    }
}
```

`isDone()` trả về `true` cả khi tác vụ hoàn tất bình thường, hoàn tất bằng exception hoặc đã bị hủy. Vì thế, muốn biết có kết quả bình thường hay không, cần xem `isCancelled()` và xử lý `get()`.

### 6.1. Timeout không phải thời gian chạy tối đa tuyệt đối của từng tác vụ

Thời hạn của `invokeAll(tasks, timeout, unit)` áp dụng cho **thời gian chờ toàn nhóm kể từ lúc gọi phương thức**, không phải mỗi tác vụ được cấp riêng một timeout đầy đủ.

Ví dụ nhóm có ba tác vụ chạy đồng thời, mỗi tác vụ có thời gian khác nhau. Khi thời hạn chung kết thúc, những tác vụ chưa hoàn tất bị hủy; tác vụ đã hoàn tất vẫn giữ kết quả. Nếu pool có ít worker hơn số tác vụ, các tác vụ nằm trong queue cũng tiêu thụ thời hạn chung trong lúc chờ đến lượt.

Hủy bằng interrupt là yêu cầu hợp tác. Một tác vụ chặn trong API có hỗ trợ interrupt có thể dừng, nhưng tác vụ bỏ qua interrupt hoặc thực hiện vòng lặp không kiểm tra trạng thái hủy có thể tiếp tục chạy. Không được hiểu timeout của `invokeAll` là cơ chế cưỡng chế dừng mọi code.

### 6.2. Ví dụ tác vụ có thể dừng khi bị interrupt

```java
Callable<String> slowTask = () -> {
    try {
        Thread.sleep(5_000);
        return "finished";
    } catch (InterruptedException e) {
        // Giữ ngữ nghĩa interruption cho tầng gọi.
        Thread.currentThread().interrupt();
        throw e;
    }
};
```

Khi executor hủy tác vụ với yêu cầu interrupt, `Thread.sleep` ném `InterruptedException`. Tác vụ kết thúc bằng exception và Future tương ứng có thể ở trạng thái cancelled tùy thời điểm hủy. Với tác vụ dài, nên định kỳ kiểm tra interruption và giải phóng tài nguyên trong `finally`.

## 7. Interruption của luồng gọi invokeAll

Có hai tình huống khác nhau:

1. **Tác vụ bị hủy do timeout:** `invokeAll` trả danh sách Future, trong đó các tác vụ chưa hoàn tất đã được yêu cầu hủy.
2. **Luồng caller bị interrupt:** `invokeAll` ném `InterruptedException`; danh sách Future không được trả về cho caller và các tác vụ chưa hoàn tất bị hủy.

Nếu tầng hiện tại không thể xử lý interruption, cách thường gặp là khôi phục cờ interrupt rồi truyền lỗi lên:

```java
static <T> List<Future<T>> invokeAllPreservingInterrupt(
        ExecutorService executor,
        List<? extends Callable<T>> tasks) {
    try {
        return executor.invokeAll(tasks);
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException("Waiting for tasks was interrupted", e);
    }
}
```

Không nên nuốt exception:

```java
// Không nên:
try {
    futures = executor.invokeAll(tasks);
} catch (InterruptedException ignored) {
    // Tiếp tục như thể toàn bộ nhóm đã hoàn tất.
}
```

Nuốt interruption làm tầng điều phối phía trên mất khả năng yêu cầu dừng một luồng đang chờ. Nếu API hiện tại có thể khai báo `throws InterruptedException`, truyền tiếp exception thường rõ ràng hơn việc bọc nó.

## 8. invokeAll, invokeAny và ExecutorCompletionService

Ba API đều phối hợp nhiều tác vụ nhưng có mục tiêu khác nhau:

| API | Kết quả | Khi trả về |
| --- | --- | --- |
| `invokeAll` | Danh sách `Future` của tất cả tác vụ | Chờ mọi tác vụ hoàn tất, hoặc timeout/interruption |
| `invokeAny` | Giá trị từ một tác vụ hoàn tất thành công | Khi có một kết quả thành công; nếu mọi tác vụ thất bại thì ném `ExecutionException` |
| `ExecutorCompletionService` | Future được lấy theo thứ tự hoàn tất | Caller tự điều khiển việc lấy từng kết quả bằng `take()` hoặc `poll()` |

### 8.1. Khi chỉ cần một kết quả thành công: invokeAny

```java
String firstUsable = executor.invokeAny(Arrays.asList(
        () -> queryReplica("replica-A"),
        () -> queryReplica("replica-B"),
        () -> queryReplica("replica-C")
));
```

`invokeAny` trả về kết quả của một tác vụ hoàn tất thành công. Nó không trả toàn bộ danh sách kết quả. Các tác vụ còn lại được yêu cầu hủy sau khi một kết quả thành công được chọn; việc dừng thực tế vẫn phụ thuộc khả năng hợp tác với interruption.

Dùng `invokeAny` cho truy vấn replica hoặc chiến lược thử nhiều nguồn khi chỉ cần một kết quả hợp lệ. Không dùng nó nếu nghiệp vụ cần tổng hợp mọi kết quả.

### 8.2. Khi muốn xử lý theo thứ tự hoàn tất: ExecutorCompletionService

`ExecutorCompletionService` bọc một `Executor` và đưa Future hoàn tất vào completion queue. Caller có thể lấy Future đã hoàn tất tiếp theo, thay vì chờ theo thứ tự gửi:

```java
import java.util.concurrent.CompletionService;
import java.util.concurrent.ExecutorCompletionService;

CompletionService<String> completion =
        new ExecutorCompletionService<>(executor);

completion.submit(() -> queryReplica("A"));
completion.submit(() -> queryReplica("B"));
completion.submit(() -> queryReplica("C"));

for (int i = 0; i < 3; i++) {
    Future<String> completed = completion.take();
    try {
        System.out.println(completed.get());
    } catch (ExecutionException e) {
        System.err.println("A task failed: " + e.getCause());
    }
}
```

`take()` chờ đến khi có một Future hoàn tất; `poll()` có thể kiểm tra mà không chờ. Completion service phù hợp khi muốn hiển thị kết quả sớm, xử lý luồng dữ liệu hoàn thành không đồng đều hoặc cập nhật tiến độ theo từng tác vụ.

## 9. Ví dụ thực tế: tổng hợp báo giá từ nhiều nguồn

Giả sử ứng dụng cần hỏi ba nhà cung cấp và hiển thị báo giá theo đúng thứ tự nhà cung cấp đã gửi yêu cầu. Mỗi lời gọi có thể thất bại độc lập; caller muốn thu thập kết quả của mọi nguồn trong một thời hạn chung.

```java
import java.math.BigDecimal;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class QuoteAggregationDemo {
    static final class Quote {
        final String provider;
        final BigDecimal price;

        Quote(String provider, BigDecimal price) {
            this.provider = provider;
            this.price = price;
        }
    }

    static Quote requestQuote(String provider) throws Exception {
        // Thay bằng lời gọi HTTP/database có timeout trong ứng dụng thực tế.
        return new Quote(provider, new BigDecimal("125.50"));
    }

    public static void main(String[] args) throws InterruptedException {
        ExecutorService executor = Executors.newFixedThreadPool(3);

        List<Callable<Quote>> tasks = Arrays.asList(
                () -> requestQuote("Provider-A"),
                () -> requestQuote("Provider-B"),
                () -> requestQuote("Provider-C")
        );

        try {
            List<Future<Quote>> futures =
                    executor.invokeAll(tasks, 2, TimeUnit.SECONDS);

            for (int i = 0; i < futures.size(); i++) {
                Future<Quote> future = futures.get(i);

                if (future.isCancelled()) {
                    System.out.println("Provider " + i + ": timed out");
                    continue;
                }

                try {
                    Quote quote = future.get();
                    System.out.println(
                            quote.provider + " = " + quote.price);
                } catch (ExecutionException e) {
                    System.out.println(
                            "Provider " + i + " failed: " + e.getCause());
                }
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

Trong ví dụ, danh sách Future giữ thứ tự A, B, C. Báo giá có thể hoàn tất theo thứ tự khác, nhưng kết quả được hiển thị theo thứ tự đầu vào. Nếu giao diện cần hiển thị báo giá ngay khi từng nhà cung cấp trả lời, đổi sang `ExecutorCompletionService`.

Trong ứng dụng thật, timeout của `invokeAll` không thay thế timeout của HTTP client hoặc database driver. Hủy Future chỉ gửi yêu cầu interrupt; thư viện I/O phải có timeout và cơ chế hủy riêng để giải phóng socket/connection đúng cách.

## 10. Các giới hạn cần cân nhắc khi dùng invokeAll

### 10.1. invokeAll không tạo một giao dịch nguyên tử

Các tác vụ trong nhóm được thực thi độc lập. Nếu tác vụ thứ nhất ghi dữ liệu thành công nhưng tác vụ thứ hai thất bại, `invokeAll` không tự rollback tác dụng phụ của tác vụ thứ nhất.

Nếu nhóm công việc cần tính nhất quán giao dịch, phải dùng transaction ở tầng lưu trữ, cơ chế bù trừ (*compensation*) hoặc thiết kế workflow có trạng thái. Không xem một lần gọi `invokeAll` là một transaction.

### 10.2. Không tự giới hạn số tác vụ hoặc kích thước nhóm

`invokeAll` nhận một collection và giao tác vụ cho executor. Nó không tự áp đặt giới hạn nghiệp vụ về số lượng phần tử. Một nhóm rất lớn có thể tạo nhiều Future, queue entry và áp lực bộ nhớ.

Với đầu vào lớn, hãy chia thành batch có kích thước kiểm soát, giới hạn concurrency và theo dõi thời gian chờ. Cũng cần kiểm soát tốc độ nhận công việc từ upstream để tránh hàng đợi tăng liên tục.

### 10.3. Cẩn thận khi gọi invokeAll bên trong cùng executor

Một tác vụ đang chạy trong pool nhỏ có thể gửi nhóm tác vụ con vào chính pool đó rồi gọi `invokeAll` để chờ. Nếu tất cả worker đang bị các tác vụ cha chiếm giữ, không còn worker chạy tác vụ con; các tác vụ cha chờ nhau và hệ thống có thể deadlock.

Ví dụ pool một worker:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

Future<List<Future<Integer>>> parent = executor.submit(() -> {
    List<Callable<Integer>> children = Arrays.asList(() -> 1, () -> 2);
    return executor.invokeAll(children);
});
```

Tác vụ cha chiếm worker duy nhất rồi chờ `invokeAll`. Hai tác vụ con nằm trong queue nhưng không có worker để chạy. Không gọi đồng bộ nhóm tác vụ con trên cùng một executor có sức chứa đã bị chiếm hết.

Có thể tách executor theo vai trò, tránh chờ lồng nhau hoặc thiết kế phối hợp bất đồng bộ. Work-stealing pool có cơ chế hỗ trợ một số dạng fork/join nhưng cũng không làm mọi phụ thuộc blocking an toàn tự động.

### 10.4. Xử lý exception ở đúng tầng

`invokeAll` không ném trực tiếp exception nghiệp vụ của từng `Callable`. Caller phải gọi `Future.get()` để quan sát `ExecutionException` và quyết định:

- Dừng tổng hợp nếu lỗi làm kết quả không còn ý nghĩa.
- Ghi nhận lỗi của tác vụ và tiếp tục các kết quả khác.
- Thử lại có giới hạn nếu lỗi có thể phục hồi và thao tác an toàn khi retry.
- Phân biệt lỗi tác vụ với timeout/cancellation.

Không retry tự động các tác vụ có side effect không idempotent nếu chưa có khóa idempotency hoặc cơ chế chống thực thi lặp.

## 11. Quan hệ với Future và bộ nhớ dùng chung

Khi tác vụ được gửi vào executor, kết quả của nó được truy cập thông qua `Future`. `Future.get()` không chỉ lấy giá trị trả về mà còn tạo quan hệ bộ nhớ cần thiết: các hành động trong tác vụ xảy ra trước khi kết quả được lấy qua `get()` theo hợp đồng đồng thời của Java.

Điều này giúp caller đọc dữ liệu do tác vụ tính toán và trả về sau khi Future hoàn tất. Tuy nhiên, nếu tác vụ sửa một đối tượng mutable dùng chung rồi trả về một tham chiếu, caller và các luồng khác vẫn cần tuân thủ quy tắc an toàn luồng khi tiếp tục sửa đối tượng đó.

Nên ưu tiên trả về kết quả bất biến hoặc một snapshot rõ ràng:

```java
Callable<List<String>> task = () -> List.of("A", "B", "C");
```

Kết quả bất biến giúp tránh việc một tác vụ khác thay đổi dữ liệu sau khi caller nhận Future.

## 12. Bài tập tự kiểm tra

### Bài 1: Thứ tự danh sách Future

Ba tác vụ A, B, C được đưa vào `invokeAll` theo thứ tự đó. C hoàn tất đầu tiên, B thứ hai, A cuối cùng. `futures.get(0)` tương ứng tác vụ nào?

**Đáp án:** Tác vụ A. Danh sách Future giữ thứ tự duyệt collection đầu vào, không sắp xếp theo thứ tự hoàn tất.

### Bài 2: Một Callable thất bại

Trong nhóm có năm Callable, một tác vụ ném `IllegalArgumentException`. Overload không timeout có dừng chờ ngay khi tác vụ đó thất bại không?

**Đáp án:** Không. `invokeAll` vẫn chờ tất cả tác vụ hoàn tất. Future của tác vụ lỗi lưu exception; khi gọi `get()`, caller nhận `ExecutionException` và có thể xem nguyên nhân qua `getCause()`.

### Bài 3: Hết thời hạn

Một nhóm có bốn tác vụ, hai tác vụ hoàn tất trước timeout và hai tác vụ còn chạy. Sau khi overload timeout trả về, cần kiểm tra gì trước khi gọi `get()`?

**Đáp án:** Kiểm tra `isCancelled()`. Các tác vụ chưa hoàn tất đã được yêu cầu hủy; gọi `get()` trên Future bị hủy sẽ ném `CancellationException`. Các Future hoàn tất vẫn có thể chứa kết quả hoặc exception.

### Bài 4: Caller bị interrupt

Luồng đang gọi `invokeAll(tasks)` bị interrupt. Phương thức trả danh sách Future hay ném exception?

**Đáp án:** Ném `InterruptedException`; các tác vụ chưa hoàn tất bị hủy. Caller nên truyền tiếp exception hoặc khôi phục cờ interrupt khi xử lý.

### Bài 5: Chọn API đúng

Ứng dụng cần hiển thị kết quả ngay khi từng truy vấn hoàn tất, không cần chờ tác vụ đầu tiên trong danh sách. Nên chọn `invokeAll` hay `ExecutorCompletionService`?

**Đáp án:** `ExecutorCompletionService` phù hợp hơn vì caller lấy Future theo thứ tự hoàn tất bằng `take()` hoặc `poll()`. `invokeAll` trả một nhóm Future theo thứ tự đầu vào sau khi cả nhóm hoàn tất.

### Bài 6: Chỉ cần một kết quả thành công

Ba replica được truy vấn song song; chỉ cần một replica trả kết quả thành công. Nên dùng API nào?

**Đáp án:** `invokeAny`. Nó trả giá trị từ một tác vụ hoàn tất thành công và yêu cầu hủy các tác vụ còn lại. Nếu cần kết quả của mọi replica, dùng `invokeAll`.

### Bài 7: Deadlock trong pool nhỏ

Một tác vụ chạy trên single-thread executor, bên trong gọi `invokeAll` trên chính executor đó. Vì sao có thể bị treo?

**Đáp án:** Tác vụ cha chiếm worker duy nhất và chờ; các tác vụ con nằm trong queue không có worker để chạy. Tránh chờ lồng nhau trên pool đã hết worker hoặc tách executor theo vai trò.

## 13. Tài liệu đối chiếu

- [Java SE 25 API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): hợp đồng hai overload `invokeAll`, `invokeAny` và quản lý executor.
- [Java SE 25 API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): `get`, `cancel`, `isDone` và `isCancelled`.
- [Java SE 25 API — Callable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Callable.html): tác vụ có giá trị trả về và exception.
- [Java SE 25 API — ExecutorCompletionService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorCompletionService.html): thu thập Future theo thứ tự hoàn tất.
- [Java SE 25 API — Executors](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executors.html): các factory tạo executor.
- [Java Language Specification — `17.4 Memory Model](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4): quan hệ bộ nhớ trong chương trình đồng thời.

**Ghi nhớ:** `invokeAll` dành cho trường hợp cần chờ một nhóm Callable và thu thập tất cả Future. Danh sách Future theo thứ tự đầu vào; tác vụ có thể hoàn tất theo thứ tự khác. Hãy xử lý riêng exception, cancellation và interruption, đặt timeout phù hợp, giới hạn kích thước nhóm và đóng executor đúng vòng đời.
