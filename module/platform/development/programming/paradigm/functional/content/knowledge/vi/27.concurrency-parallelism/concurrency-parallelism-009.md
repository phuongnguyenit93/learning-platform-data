# Lan truyền lỗi, thời hạn chờ và hủy công việc bất đồng bộ

Khi một tác vụ chạy bất đồng bộ, việc gọi hàm có thể kết thúc **trước khi công việc thật sự hoàn tất**. Thay vì nhận ngay một kết quả, bên gọi nhận một đối tượng đại diện cho kết quả trong tương lai như `Future<T>` hoặc `CompletableFuture<T>`. Điều này mở ra khả năng xử lý đồng thời, nhưng cũng đặt ra ba câu hỏi bắt buộc:

1. **Nếu tác vụ thất bại, lỗi đi đâu?** Nó có được truyền cho các bước tiếp theo, được khôi phục, hay bị bỏ quên?
2. **Nếu bên gọi không thể chờ mãi, hết thời hạn nghĩa là gì?** Chỉ ngừng đợi hay thực sự dừng tác vụ?
3. **Nếu người dùng không còn cần kết quả, ai yêu cầu hủy, và ai xác nhận tài nguyên đã được giải phóng?**

Trong chương **Đồng thời và song song** của module **`FUNCTIONAL_PROGRAMMING`**, ta tìm hiểu các câu hỏi này theo mô hình ngôn ngữ Java. Tư duy **hàm thuần**, **dữ liệu bất biến**, **hợp thành các bước** và **tách tác dụng phụ** giúp lỗi dễ lan truyền và dễ suy luận hơn. Nhưng một phép `map` hay `flatMap` bất đồng bộ không tự quản lý vòng đời thread, transaction, socket hoặc tác vụ con. Phần đó vẫn cần một hợp đồng rõ ràng.

Các ví dụ chính dùng **Java 17** với `ExecutorService`, `Future` và `CompletableFuture`. Mã có tính minh họa cho một ứng dụng gọi dịch vụ lấy dữ liệu, không thay thế các cơ chế timeout/cancellation riêng của HTTP client, JDBC hoặc message broker.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **kết quả thành công**, **hoàn tất với lỗi**, **timeout**, **yêu cầu hủy** và **công việc thực tế đã dừng**.
- Hiểu cách `Future.get` và `CompletableFuture.join` biểu diễn và lan truyền ngoại lệ.
- Hợp thành công việc bằng `thenApply`, `thenCompose`, `thenCombine` mà không nuốt lỗi.
- Chọn đúng `exceptionally`, `handle`, `whenComplete` và xử lý lỗi theo ranh giới.
- Dùng `get(timeout, unit)`, `orTimeout`, `completeOnTimeout` và **deadline tổng** mà không nhầm chấm dứt chờ với chấm dứt tác vụ.
- Giải thích giới hạn của `Future.cancel(true)` và `CompletableFuture.cancel(true)`, cũng như vai trò của `Thread.interrupt()`.
- Phân tích `allOf`/`anyOf` khi một nhánh thất bại hoặc chậm, từ đó tổ chức việc dọn dẹp các nhánh còn lại.
- Kiểm thử đường lỗi, deadline và hủy tác vụ mà không dựa quá nhiều vào thời gian ngủ hoặc lịch chạy thread ngẫu nhiên.

## 2. Mô hình trạng thái: tương lai của một phép tính

Một kết quả bất đồng bộ có thể được nhìn dưới dạng trạng thái:

```mermaid
flowchart TD
    A["Đang chờ / đang chạy"] --> B["Hoàn tất bình thường: T"]
    A --> C["Hoàn tất với ngoại lệ"]
    A --> D["Bị đánh dấu hủy"]
    A --> E["Hết thời gian chờ ở bên gọi"]
    E --> F["Tác vụ có thể vẫn chạy"]
    E --> G["Bên gọi yêu cầu hủy"]
    G --> D
```

Sơ đồ nhấn mạnh rằng **timeout của một lời gọi chờ không nhất thiết là trạng thái kết thúc của tác vụ**. Chẳng hạn `Future.get(100, MILLISECONDS)` có thể ném `TimeoutException` trong khi tác vụ vẫn tiếp tục chạy, và sau đó vẫn hoàn tất thành công.

Ba khái niệm cần đặt tên chính xác:

| Khái niệm | Ý nghĩa | Không được suy ra |
| --- | --- | --- |
| **Exceptional completion** | Đại diện kết quả đã hoàn tất bằng ngoại lệ | Không đồng nghĩa mọi tác dụng phụ đã được hoàn tác |
| **Timeout khi chờ** | Người gọi đã chờ quá ngân sách | Không chứng minh worker đã dừng |
| **Cancellation** | Một tín hiệu/đánh dấu không còn cần công việc | Không bảo đảm worker đã thoát hoặc tài nguyên đã đóng |

Một tác vụ còn có thể trả **kết quả dự phòng** khi quá hạn. Khi ấy đối tượng kết quả có thể hoàn tất bình thường, dù công việc nền vẫn đang tiếp tục. Cần quản lý cả hai vòng đời: **kết quả được người gọi quan sát** và **công việc/tài nguyên thực thi bên dưới**.

## 3. `Future` và `CompletableFuture`: giống và khác ở đâu?

`Future<T>` mô tả một phép tính có thể hoàn tất trong tương lai. `ExecutorService.submit` thường trả `Future`:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

ExecutorService executor = Executors.newFixedThreadPool(2);

try {
    Future<Integer> result = executor.submit(() -> 21 * 2);
    System.out.println(result.get()); // 42
} finally {
    executor.shutdownNow();
}
```

`Future.get()` **chặn luồng gọi** cho đến khi kết quả sẵn có, luồng chờ bị ngắt, hoặc phép tính thất bại/hủy. `Future` thuần túy không có bộ phương thức hợp thành thuận tiện để nối các phép biến đổi.

`CompletableFuture<T>` triển khai `Future<T>` và `CompletionStage<T>`, bổ sung các phép hợp thành:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> answer =
        CompletableFuture.completedFuture(21)
                .thenApply(value -> value * 2);

System.out.println(answer.join()); // 42
```

Ở đây `thenApply` nhận một hàm `T → R`. Ta có thể hình dung đây là một phép `map` trên một kết quả tương lai: nếu bước trước thành công, áp dụng hàm và tạo giá trị mới; nếu bước trước thất bại, lỗi tiếp tục lan truyền thay vì gọi phép biến đổi bình thường.

Tuy nhiên, `CompletableFuture` **không phải một tác vụ có thể điều khiển hoàn toàn**. Nó chủ yếu là **đối tượng biểu diễn hoàn tất**. Công việc có thể được gửi vào một executor riêng; việc hoàn tất, timeout hoặc hủy `CompletableFuture` không bảo đảm tác vụ vật lý đã bị dừng.

### 3.1. Kiểu kết quả và tác vụ thực tế là hai thực thể

```text
Thread/Executor chạy công việc  ───► kết quả T hoặc lỗi
          │                              │
          │                              ▼
          │                      CompletableFuture<T>
          │                              │
          │                              ▼
          └─ có thể vẫn chạy         Bên gọi quan sát
             khi future đã             thành công /
             hết hạn hoặc bị hủy       lỗi / fallback
```

Trong hệ thống có I/O, còn có vòng đời **HTTP request**, **database query**, **transaction**, **socket** và các tác vụ phụ. Không thể coi chúng tự chấm dứt chỉ vì một `CompletableFuture` hoàn thành.

## 4. Ngoại lệ xảy ra trong tác vụ bất đồng bộ không tự bay vào nơi gọi

Ví dụ một `Callable` ném lỗi:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;

ExecutorService pool = Executors.newSingleThreadExecutor();

try {
    Future<Integer> future = pool.submit(() -> {
        throw new IllegalArgumentException("Invalid input");
    });

    try {
        future.get();
    } catch (ExecutionException failure) {
        System.out.println(failure.getCause().getMessage());
        // Invalid input
    }
} finally {
    pool.shutdownNow();
}
```

Ngoại lệ phát sinh **trên luồng worker** được giữ trong kết quả bất đồng bộ. Bên gọi nhìn thấy nó khi gọi `get()`, thường dưới dạng `ExecutionException`, còn nguyên nhân nằm trong `getCause()`.

Việc đặt `try/catch` quanh **lệnh gửi tác vụ** không đủ để bắt lỗi xảy ra **sau đó**:

```java
try {
    Future<Integer> future = pool.submit(() -> riskyOperation());
    // Nếu không get() hoặc quản lý kết quả, lỗi trong worker
    // không tự bị ném tại chính dòng submit().
} catch (IllegalArgumentException ex) {
    // Không thể giả định bắt lỗi xuất hiện trong worker.
}
```

Đoạn này là mô hình minh họa với `pool` và `riskyOperation` do ứng dụng cung cấp. `submit` vẫn có thể ném lỗi **ngay khi gửi**, ví dụ `RejectedExecutionException` nếu executor từ chối tác vụ. Cần phân biệt **lỗi gửi việc** và **lỗi chạy việc**.

## 5. `get`, `join` và hình dạng ngoại lệ

Java cung cấp nhiều cách quan sát kết quả, với các hợp đồng lỗi khác nhau:

| Phương thức | Chờ kết quả? | Khi tác vụ thất bại | Khi bị hủy | Khi quá hạn |
| --- | --- | --- | --- | --- |
| `Future.get()` | Có, không giới hạn thời gian | `ExecutionException` bọc nguyên nhân | `CancellationException` | Không có timeout |
| `Future.get(timeout, unit)` | Có, tối đa thời gian đã chỉ định | `ExecutionException` | `CancellationException` | `TimeoutException` |
| `CompletableFuture.join()` | Có, không giới hạn | `CompletionException` thường bọc nguyên nhân | `CancellationException` khi chính future đã bị cancel | Không có timeout riêng |
| `CompletableFuture.get()` | Có | `ExecutionException` | `CancellationException` | Không có timeout riêng |

`get()` khai báo checked exceptions như `InterruptedException` và `ExecutionException`. `join()` chủ yếu dùng unchecked `CompletionException`; điều này tiện trong một số pipeline, nhưng **không có nghĩa lỗi đã được xử lý**.

Ví dụ:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

CompletableFuture<Integer> failed =
        CompletableFuture.supplyAsync(() -> {
            throw new NumberFormatException("Not a number");
        });

try {
    failed.join();
} catch (CompletionException error) {
    System.out.println(error.getCause() instanceof NumberFormatException);
    // true
}
```

Điểm cần nhớ:

- `join` **không** tự bỏ qua hoặc biến lỗi thành `Optional.empty()`.
- Với `CompletableFuture` bị `cancel` trực tiếp, `join` có thể ném `CancellationException` trực tiếp, không nhất thiết qua `CompletionException`.
- Một stage **phụ thuộc vào stage đã bị hủy** có thể hoàn tất ngoại lệ với `CompletionException` mang `CancellationException` làm nguyên nhân; không được suy ra `dependent.isCancelled()` chắc chắn là `true`.
- Khi hiển thị lỗi ra HTTP hoặc UI, nên **phân loại nguyên nhân** tại ranh giới thích hợp; không lộ nguyên stack trace hoặc thông tin nhạy cảm cho người dùng.

### 5.1. Gỡ lớp bọc ngoại lệ có chủ đích

Khi cần phân loại lỗi, một hàm trợ giúp có thể gỡ `CompletionException` và `ExecutionException`:

```java
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;

static Throwable unwrap(Throwable error) {
    Throwable current = error;

    while ((current instanceof CompletionException ||
            current instanceof ExecutionException)
            && current.getCause() != null) {
        current = current.getCause();
    }

    return current;
}
```

Đây là một hàm minh họa cần đặt trong class. Không nên **gỡ mọi `Throwable.getCause()` vô điều kiện**, vì có những ngoại lệ nghiệp vụ bao bọc nguyên nhân mà bản thân lớp lỗi ngoài vẫn mang ý nghĩa cần giữ.

## 6. Lan truyền lỗi qua chuỗi `thenApply` và `thenCompose`

Hình dung pipeline:

```java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> number =
        CompletableFuture.supplyAsync(() -> "not-an-int")
                .thenApply(Integer::parseInt)
                .thenApply(value -> value * 2);
```

`Integer.parseInt` ném `NumberFormatException`. Vì stage thứ hai không hoàn tất bình thường, stage `value -> value * 2` **không được chạy**. Kết quả cuối là một future hoàn tất ngoại lệ.

```mermaid
flowchart LR
    A["supplyAsync → String"] --> B["thenApply: parseInt"]
    B -->|Thành công| C["thenApply: × 2"]
    B -->|NumberFormatException| D["Chuỗi kết quả hoàn tất ngoại lệ"]
    C --> E["Kết quả Integer"]
```

Đây là một dạng **lan truyền lỗi mặc định** của `CompletionStage`. Bước tính bình thường không phải tự kiểm tra lỗi của mọi stage trước. Nhưng **khi và ở đâu chuyển lỗi thành phản hồi hay kết quả dự phòng** vẫn là quyết định thiết kế của ứng dụng.

### 6.1. `thenApply` so với `thenCompose`

`thenApply` biến `T` thành `U`:

```java
CompletableFuture<Integer> length =
        CompletableFuture.completedFuture("functional")
                .thenApply(String::length);
```

Nếu hàm biến đổi đã trả một future, `thenApply` tạo **future lồng**:

```java
CompletableFuture<CompletableFuture<Integer>> nested =
        CompletableFuture.completedFuture("functional")
                .thenApply(text ->
                        CompletableFuture.supplyAsync(text::length)
                );
```

`thenCompose` hợp thành thành **một future kết quả**:

```java
CompletableFuture<Integer> flat =
        CompletableFuture.completedFuture("functional")
                .thenCompose(text ->
                        CompletableFuture.supplyAsync(text::length)
                );
```

Tương tự sự khác nhau giữa `map` và `flatMap`, `thenCompose` giúp không mang cấu trúc `CompletableFuture<CompletableFuture<U>>` qua nhiều tầng.

Nhưng đừng đánh đồng hoàn toàn với Monad lý tưởng: callback trong Java có thể ném ngoại lệ, gây side effect, trả `null` ở nơi API đòi một `CompletionStage` hợp lệ, và thời điểm thực thi phụ thuộc executor. Cần tôn trọng hợp đồng Java thực tế khi suy luận bằng quy luật hợp thành.

### 6.2. `thenCombine` khi hai nhánh đều cần thành công

`thenCombine` chỉ áp dụng hàm kết hợp bình thường khi **cả hai nhánh** hoàn tất thành công:

```java
CompletableFuture<Integer> price =
        CompletableFuture.completedFuture(100_000);

CompletableFuture<Integer> shipping =
        CompletableFuture.completedFuture(30_000);

CompletableFuture<Integer> total =
        price.thenCombine(shipping, Integer::sum);

System.out.println(total.join()); // 130000
```

Nếu một nhánh hoàn tất ngoại lệ, kết quả kết hợp cũng hoàn tất ngoại lệ; hàm `Integer::sum` không được gọi như một đường thành công. **Không suy ra** rằng nhánh kia đã được hủy hoặc đã dừng chạy. Việc hủy, retry và cleanup cần được quản lý riêng.

## 7. Quan sát lỗi, khôi phục lỗi hay biến lỗi thành giá trị?

Ba phương thức hay bị nhầm là `whenComplete`, `exceptionally` và `handle`.

| Phương thức | Chạy khi thành công? | Chạy khi lỗi? | Tạo kết quả kiểu gì? | Dùng khi |
| --- | --- | --- | --- | --- |
| `whenComplete((value, error) -> ...)` | Có | Có | Giữ kết quả/lỗi gốc trong trường hợp callback quan sát không lỗi | Ghi nhận metric/log/cleanup nhẹ |
| `exceptionally(error -> fallback)` | Không | Có | Cùng kiểu kết quả, có thể **khôi phục** thành công | Dự phòng có chính sách |
| `handle((value, error) -> result)` | Có | Có | Có thể đổi kiểu, **chuyển** cả kết quả/lỗi | Biên dịch thành kết quả nghiệp vụ |

### 7.1. `whenComplete` quan sát, không mặc nhiên khôi phục

```java
CompletableFuture<Integer> observed = number.whenComplete(
        (value, error) -> {
            if (error != null) {
                System.err.println("Failed: " + unwrap(error));
            }
        }
);

// Nếu number đã lỗi, observed vẫn lỗi.
// observed.join() sẽ không tự trả 0.
```

Callback quan sát này có tác dụng phụ ghi stderr. Nếu chính callback của `whenComplete` ném ngoại lệ, hành vi hoàn tất cũng có thể bị ảnh hưởng theo hợp đồng; không nên coi logging là nơi “không bao giờ lỗi”.

### 7.2. `exceptionally` trả dự phòng và có thể che lỗi

```java
CompletableFuture<Integer> recovered = number.exceptionally(
        error -> 0
);

System.out.println(recovered.join()); // 0
```

Đây là **khôi phục**: consumer phía sau không còn biết phép parse từng thất bại nếu chỉ đọc giá trị `0`. Điều này chỉ phù hợp khi `0` thực sự là giá trị dự phòng được nghiệp vụ chấp nhận.

Ví dụ không nên:

```java
// Nguy hiểm với ứng dụng thanh toán:
// .exceptionally(error -> PaymentResult.success())
```

Cách ấy biến mọi lỗi — gồm timeout, lỗi mạng, lỗi dữ liệu và lỗi lập trình — thành “thành công”. Nếu không có quy tắc nghiệp vụ cho phép, hãy để lỗi lan truyền hoặc chuyển nó thành **một loại kết quả mang lỗi rõ nghĩa**.

### 7.3. `handle` chuyển lỗi thành kết quả miền nghiệp vụ

Java 17 hỗ trợ `sealed interface`, nên có thể biểu diễn trạng thái xử lý:

```java
sealed interface QuoteOutcome
        permits QuoteReady, QuoteUnavailable {}

record QuoteReady(long amountVnd) implements QuoteOutcome {}

record QuoteUnavailable(String reason) implements QuoteOutcome {}
```

Tại ranh giới:

```java
CompletableFuture<QuoteOutcome> outcome =
        fetchQuoteAsync()
                .<QuoteOutcome>handle((quote, error) -> {
                    if (error == null) {
                        return new QuoteReady(quote.amountVnd());
                    }

                    Throwable cause = unwrap(error);

                    if (cause instanceof java.util.concurrent.TimeoutException) {
                        return new QuoteUnavailable("TIMEOUT");
                    }

                    if (cause instanceof java.util.NoSuchElementException) {
                        return new QuoteUnavailable("NOT_FOUND");
                    }

                    throw new java.util.concurrent.CompletionException(cause);
                });
```

Đây là **ví dụ cấu trúc**: `fetchQuoteAsync()` và `quote` cần được định nghĩa bởi ứng dụng, còn `unwrap` là hàm ở mục trước. Nhánh lỗi lạ tiếp tục lan truyền, thay vì vô tình bị biến thành kết quả thành công.

**Tách biệt quan trọng:** `handle` biến **kết quả đại diện** thành một giá trị. Nó không tự retry, hủy HTTP request hay hoàn tác việc đã ghi database.

## 8. Timeout của `Future.get`: ngừng chờ nhưng chưa hủy

Với `Future`:

```java
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

Future<String> pending = executor.submit(() -> remoteCall());

try {
    String value = pending.get(200, TimeUnit.MILLISECONDS);
    use(value);
} catch (TimeoutException timeout) {
    // Người gọi đã chờ quá 200 ms.
    // pending có thể vẫn đang chạy!
}
```

Đây là mã minh họa trong đó `executor`, `remoteCall` và `use` do ứng dụng cung cấp.

`TimeoutException` chỉ nói rằng **phép chờ `get` chưa nhận được kết quả trong thời gian chỉ định**. Sau đó worker vẫn có thể chạy, sử dụng connection hoặc gây side effect. Nếu không còn cần kết quả, ứng dụng phải cân nhắc:

- Gửi **yêu cầu hủy** qua `pending.cancel(true)`.
- Cấu hình timeout ở chính HTTP client, database driver hoặc thao tác I/O bên dưới.
- Thiết kế cleanup/đóng tài nguyên theo hợp đồng của tác vụ.
- Tránh retry ngay mà không biết tác vụ cũ có tiếp tục ghi dữ liệu hay không.

Đặc biệt, `Future.get(timeout)` **chặn luồng đang gọi** trong lúc đợi. Nếu đang ở event-loop hoặc thread xử lý tải lớn, việc dùng chờ đồng bộ có thể đi ngược mục tiêu của kiến trúc bất đồng bộ.

### 8.1. InterruptedException là một tín hiệu khác timeout

`Future.get()` có thể ném `InterruptedException` khi **luồng chờ** bị ngắt. Đây không phải `TimeoutException` và cũng không nhất thiết nghĩa là worker đã hủy.

Trong mã có trách nhiệm cleanup, cách xử lý thường là:

```java
try {
    return pending.get(200, TimeUnit.MILLISECONDS);
} catch (InterruptedException interrupted) {
    pending.cancel(true);
    Thread.currentThread().interrupt(); // Khôi phục cờ ngắt của bên chờ.
    throw interrupted;
}
```

Đoạn này nằm trong một method khai báo `throws InterruptedException`. Khôi phục cờ ngắt giúp tầng cao hơn không mất tín hiệu. Việc gọi `cancel(true)` là một yêu cầu dừng tác vụ, **không phải cam kết đã dừng**.

## 9. `orTimeout` và `completeOnTimeout` trên CompletableFuture

`CompletableFuture` hỗ trợ hai phương thức tiện lợi (Java 9+):

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<String> a = fetchAsync()
        .orTimeout(300, TimeUnit.MILLISECONDS);

CompletableFuture<String> b = fetchAsync()
        .completeOnTimeout("FALLBACK", 300, TimeUnit.MILLISECONDS);
```

Ở đây `fetchAsync()` biểu diễn hàm ứng dụng trả `CompletableFuture<String>`.

| Phương thức | Nếu thời gian hết trước khi hoàn tất | Trạng thái future | Có tự dừng tác vụ nền không? |
| --- | --- | --- | --- |
| `orTimeout(t, unit)` | Hoàn tất ngoại lệ bằng `TimeoutException` | **Exceptional completion** | **Không** |
| `completeOnTimeout(value, t, unit)` | Hoàn tất bình thường với `value` | **Normal completion** | **Không** |

Cả hai phương thức này **thay đổi đối tượng `CompletableFuture` nhận lời gọi và trả về chính đối tượng ấy**; chúng không tạo một bản sao timeout độc lập như khi thêm `thenApply`.

```java
CompletableFuture<String> original = fetchAsync();
CompletableFuture<String> same = original.orTimeout(
        300, TimeUnit.MILLISECONDS
);

System.out.println(original == same); // true
```

Điều này quan trọng nếu `original` được chia sẻ cho nhiều người tiêu thụ. Thêm `orTimeout` trên nó có thể khiến **tất cả bên đang dùng cùng future đó** quan sát kết quả timeout, không chỉ một nhánh đang muốn áp dụng hạn chờ.

### 9.1. Race giữa hoàn tất và timeout

Nếu công việc kịp hoàn tất trước timeout, giá trị/lỗi thật thắng. Nếu timeout hoàn tất future trước, kết quả thực tế được worker tính ra sau đó **không thay thế được trạng thái đã hoàn tất**.

```text
Worker tính xong trước       → future giữ kết quả của worker
Bộ hẹn giờ hoàn tất trước    → future giữ TIMEOUT hoặc FALLBACK
```

Dù future đã hết hạn, **worker vẫn có thể chạy tới lúc kết thúc**. Vì vậy `orTimeout` phù hợp để giới hạn **thời gian bên gọi chờ kết quả**, không thể được xem là cơ chế quản lý thời gian thực thi toàn bộ tài nguyên.

### 9.2. Khi nào fallback là nguy hiểm?

Một kết quả dự phòng có thể hợp lệ cho tính năng không trọng yếu như gợi ý sản phẩm:

```java
CompletableFuture<List<String>> recommendations =
        loadRecommendationsAsync()
                .completeOnTimeout(
                        List.of(),
                        200,
                        TimeUnit.MILLISECONDS
                );
```

Nhưng trong hệ thống xác nhận thanh toán hoặc cập nhật tồn kho, trả `"SUCCESS"` khi timeout sẽ **nói dối trạng thái**: phía server có thể đã thực hiện thao tác, chưa thực hiện, hoặc sẽ hoàn tất muộn. Khi không biết kết quả một hiệu ứng, hãy dùng trạng thái như **UNKNOWN/PENDING**, có tra soát hoặc idempotency, thay vì tự gán thành công/thất bại một cách chắc chắn.

## 10. Hủy công việc: kết quả bị hủy khác worker đã dừng

`Future.cancel(boolean mayInterruptIfRunning)` đưa ra **yêu cầu hủy**:

```java
boolean accepted = pending.cancel(true);
```

- Nếu tác vụ chưa chạy và hủy được, executor có thể ngăn tác vụ bắt đầu.
- Nếu đang chạy, `true` cho phép **ngắt thread đang thực thi** theo cơ chế của Future implementation.
- Nếu tác vụ đã hoàn tất, `cancel` thường không thay đổi kết quả.
- `cancel` trả `true` không chứng minh worker đã thoát khỏi code hay đã đóng mọi tài nguyên.

Task phải **hợp tác với yêu cầu dừng**: một vòng lặp CPU có thể kiểm tra cờ ngắt; lời gọi `sleep` hoặc một số blocking call có thể ném `InterruptedException`; thư viện I/O có thể có cơ chế hủy riêng hoặc bỏ qua ngắt.

### 10.1. InterruptedException và hợp đồng hợp tác

```java
import java.util.concurrent.TimeUnit;

static String slowWork() throws InterruptedException {
    for (int i = 0; i < 50; i++) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Cancellation requested");
        }

        TimeUnit.MILLISECONDS.sleep(20);
    }

    return "done";
}
```

Hàm này có **các điểm dừng**: kiểm tra `isInterrupted()` và gọi `sleep` vốn phản ứng với interrupt. Sau khi `Future.cancel(true)` gửi tín hiệu ngắt, tác vụ có cơ hội thoát.

Nếu bắt `InterruptedException` trong worker để ghi log hoặc cleanup, hãy **truyền tín hiệu lên** theo hợp đồng, hoặc khôi phục cờ bằng `Thread.currentThread().interrupt()` nếu không thể ném lại. Đừng âm thầm bắt và bỏ qua rồi tiếp tục thực hiện side effect.

Một tác vụ không hợp tác:

```java
static long expensiveLoop() {
    long result = 0;

    for (long i = 0; i < 500_000_000L; i++) {
        result += i; // Không kiểm tra tín hiệu hủy.
    }

    return result;
}
```

Nếu đã chạy, tác vụ trên có thể tiếp tục đến cuối dù Future được đánh dấu cancelled. Đừng dùng `cancel(true)` như một biện pháp “buộc giết thread” đáng tin cậy.

### 10.2. `CompletableFuture.cancel(true)` có giới hạn khác

Với `CompletableFuture`, API `cancel(boolean)` tương đương việc hoàn tất ngoại lệ với `CancellationException`. Tham số `mayInterruptIfRunning` **không có tác dụng ngắt công việc** trong implementation này, vì việc interrupt không được dùng để kiểm soát thực thi của `CompletableFuture`.

```java
CompletableFuture<String> future =
        CompletableFuture.supplyAsync(() -> slowBlockingOperation());

future.cancel(true);

// future.isCancelled() có thể là true,
// nhưng supplier chưa chắc đã dừng.
```

Ở đây `slowBlockingOperation()` là tác vụ giả định. Nếu cần điều khiển việc dừng thực thi, phải giữ **handle của tác vụ thực tế**, dùng API cancel của I/O client, hoặc thiết kế một **cancellation token** được worker kiểm tra.

Không dùng câu “đã gọi `CompletableFuture.cancel(true)` nên HTTP request chắc chắn bị hủy”. Kết luận đó không có cơ sở.

## 11. Ví dụ Java 17 chạy độc lập: Future có timeout và yêu cầu hủy

Chương trình dưới đây cho thấy trọn vẹn các trách nhiệm:

- Gửi một tác vụ qua `ExecutorService`.
- Chờ kết quả với ngân sách thời gian.
- Khi timeout, gọi `Future.cancel(true)`.
- Khi luồng chờ bị ngắt, bảo toàn tín hiệu interrupt.
- Cuối chương trình, đóng executor do chương trình **sở hữu**.

Lưu thành `FutureTimeoutCancellationDemo.java`:

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class FutureTimeoutCancellationDemo {

    record Quote(String id, long amountVnd) {}

    static Quote readQuote(String id) throws InterruptedException {
        // Giả lập tác vụ nhiều bước, có điểm hợp tác hủy.
        for (int step = 0; step < 20; step++) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Worker interrupted");
            }

            TimeUnit.MILLISECONDS.sleep(50);
        }

        return new Quote(id, 150_000L);
    }

    static Quote getWithin(
            ExecutorService executor,
            String id,
            Duration timeout
    ) throws InterruptedException, ExecutionException, TimeoutException {
        if (timeout.isNegative() || timeout.isZero()) {
            throw new IllegalArgumentException("timeout must be positive");
        }

        Future<Quote> pending =
                executor.submit(() -> readQuote(id));

        try {
            return pending.get(
                    timeout.toNanos(),
                    TimeUnit.NANOSECONDS
            );
        } catch (TimeoutException timeoutError) {
            pending.cancel(true); // Yêu cầu dừng tác vụ.
            throw timeoutError;
        } catch (InterruptedException interrupted) {
            pending.cancel(true);
            Thread.currentThread().interrupt();
            throw interrupted;
        }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            try {
                Quote quote = getWithin(
                        pool,
                        "O-101",
                        Duration.ofMillis(100)
                );

                System.out.println("Received: " + quote);
            } catch (TimeoutException timeout) {
                System.out.println("Timed out; cancellation requested");
            }
        } finally {
            pool.shutdownNow(); // Không bảo đảm mọi task lập tức dừng.
            pool.awaitTermination(2, TimeUnit.SECONDS);
        }
    }
}
```

Vì task minh họa dự kiến cần khoảng một giây để hoàn tất, lời gọi với 100 ms thường đi theo nhánh timeout. **Không xây kiểm thử tính đúng dựa vào việc thread luôn được scheduler chạy đúng thời điểm**; nếu máy bị tạm dừng hoặc môi trường chạy khác, thứ tự sự kiện có thể thay đổi.

### 11.1. Vì sao ví dụ không tự đóng pool sau mỗi lần gọi getWithin?

`getWithin` **nhận** executor từ bên ngoài. Nó không sở hữu vòng đời của pool nên không gọi `shutdown` trong method. `main` là nơi **tạo** pool và chịu trách nhiệm đóng ở `finally`.

Trong ứng dụng server, một executor có thể được quản lý bởi framework/container. Không được gọi `shutdownNow` một pool dùng chung chỉ vì **một HTTP request** hết hạn. Hãy hủy đúng tác vụ do request đó tạo và để thành phần sở hữu executor quản lý vòng đời executor.

### 11.2. Điều gì xảy ra nếu worker không hợp tác?

Nếu `readQuote` là một thư viện blocking bỏ qua ngắt, `cancel(true)` có thể đánh dấu Future cancelled nhưng thread vẫn chiếm tài nguyên. Khi đó còn cần timeout của chính kết nối, cơ chế đóng tài nguyên hoặc API cancellation mà thư viện hỗ trợ.

Việc thiết kế **ngân sách chờ** phải đi kèm thiết kế **ngân sách sử dụng tài nguyên**, tránh hệ thống bị quá tải vì hàng loạt tác vụ đã hết hạn ở bên gọi nhưng vẫn chạy ở nền.

## 12. Ví dụ Java 17 chạy độc lập: CompletableFuture lan truyền lỗi và timeout

Đây là ví dụ thứ hai, tập trung vào **hợp thành kết quả** và **phân loại lỗi ở ranh giới**. Đoạn mã không kỳ vọng `orTimeout` ngắt supplier.

Lưu thành `CompletableFutureBoundaryDemo.java`:

```java
import java.util.NoSuchElementException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class CompletableFutureBoundaryDemo {

    record Quote(String id, long amountVnd) {}

    sealed interface QuoteResult
            permits QuoteSuccess, QuoteNotFound, QuoteTimedOut {}

    record QuoteSuccess(Quote quote) implements QuoteResult {}

    record QuoteNotFound(String id) implements QuoteResult {}

    record QuoteTimedOut(String id) implements QuoteResult {}

    static Throwable unwrap(Throwable error) {
        Throwable current = error;

        while ((current instanceof CompletionException ||
                current instanceof ExecutionException)
                && current.getCause() != null) {
            current = current.getCause();
        }

        return current;
    }

    static CompletableFuture<Quote> loadQuote(
            ExecutorService executor,
            String id
    ) {
        return CompletableFuture.supplyAsync(() -> {
            if ("MISSING".equals(id)) {
                throw new NoSuchElementException("Unknown order: " + id);
            }

            return new Quote(id, 150_000L);
        }, executor);
    }

    static CompletableFuture<QuoteResult> query(
            ExecutorService executor,
            String id
    ) {
        CompletableFuture<Quote> loaded = loadQuote(executor, id);

        // orTimeout đổi trạng thái của chính 'loaded' nếu quá hạn.
        return loaded
                .orTimeout(500, TimeUnit.MILLISECONDS)
                .<QuoteResult>handle((quote, error) -> {
                    if (error == null) {
                        return new QuoteSuccess(quote);
                    }

                    Throwable cause = unwrap(error);

                    if (cause instanceof NoSuchElementException) {
                        return new QuoteNotFound(id);
                    }

                    if (cause instanceof TimeoutException) {
                        return new QuoteTimedOut(id);
                    }

                    // Không che mọi lỗi thành "không tìm thấy".
                    throw new CompletionException(cause);
                });
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);

        try {
            QuoteResult found = query(executor, "O-101").join();
            QuoteResult missing = query(executor, "MISSING").join();

            System.out.println(found);
            // QuoteSuccess[quote=Quote[id=O-101, amountVnd=150000]]

            System.out.println(missing);
            // QuoteNotFound[id=MISSING]
        } finally {
            executor.shutdownNow();
        }
    }
}
```

Những điểm chính:

1. `loadQuote` mô tả tác vụ do executor thực thi; trong ứng dụng thật, nó có thể là adapter HTTP/database với timeout riêng.
2. `orTimeout` đặt **giới hạn chờ kết quả** của `loaded`. Nếu quá hạn, `TimeoutException` được chuyển thành `QuoteTimedOut` ở `handle`.
3. `NoSuchElementException` được chuyển thành `QuoteNotFound`; đây là **quyết định của ứng dụng**, không phải một quy luật chung rằng mọi `NoSuchElementException` đều có nghĩa là không tìm thấy đơn.
4. Lỗi ngoài hai loại dự kiến vẫn được truyền lên, giúp tránh tình trạng trả giá trị “thành công giả”.
5. `query` trả một `CompletableFuture<QuoteResult>`, giữ API bất đồng bộ cho bên gọi; `main` chỉ dùng `join` tại ranh giới trình diễn.

Ví dụ cố ý không mô phỏng I/O chậm. Nếu task thực sự chạy lâu hơn 500 ms, `QuoteTimedOut` chỉ là trạng thái bên gọi quan sát được; không suy ra supplier đã dừng.

## 13. Deadline tổng khác timeout riêng của từng chặng

Giả sử một HTTP request có ngân sách **800 ms** và cần gọi hai dịch vụ:

```text
Bắt đầu yêu cầu
   ├── gọi A (có thể mất 600 ms)
   └── gọi B (có thể mất 600 ms)
Hạn tổng: 800 ms kể từ khi bắt đầu
```

Nếu xử lý tuần tự và cấp **800 ms cho A**, rồi cấp **800 ms khác cho B**, tổng thời gian có thể vượt ngân sách request. Mỗi đoạn chờ đều đúng timeout cục bộ nhưng sai **deadline tổng**.

Một chiến lược là tính một **deadline cố định** và truyền **thời gian còn lại** cho các bước sau:

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

static long remainingNanos(long deadlineNanos)
        throws TimeoutException {
    long remaining = deadlineNanos - System.nanoTime();

    if (remaining <= 0L) {
        throw new TimeoutException("Overall deadline exceeded");
    }

    return remaining;
}
```

Khi khởi tạo yêu cầu, có thể lưu:

```java
long deadline = System.nanoTime()
        + TimeUnit.MILLISECONDS.toNanos(800);
```

Sau mỗi bước, dùng `remainingNanos(deadline)` để không **được cấp lại toàn bộ 800 ms**.

`System.nanoTime()` phù hợp để đo **khoảng thời gian đã trôi qua** trong một tiến trình, thay vì dùng đồng hồ giờ hệ thống `currentTimeMillis()` có thể bị điều chỉnh. Đoạn ví dụ giả định ngân sách hữu hạn và đủ nhỏ để không gây vấn đề tràn khi cộng mốc nanoTime. Trong thư viện thực tế, nên đóng gói tính deadline và xử lý overflow/đồng hồ theo hợp đồng rõ ràng.

### 13.1. Hai Future cùng một deadline

Ví dụ phác họa cho hai tác vụ `a` và `b` được gửi gần như cùng lúc:

```java
Future<String> a = executor.submit(() -> fetchA());
Future<String> b = executor.submit(() -> fetchB());

long deadline = System.nanoTime()
        + TimeUnit.MILLISECONDS.toNanos(800);

try {
    String first = a.get(
            remainingNanos(deadline),
            TimeUnit.NANOSECONDS
    );

    String second = b.get(
            remainingNanos(deadline),
            TimeUnit.NANOSECONDS
    );

    process(first, second);
} finally {
    if (!a.isDone()) a.cancel(true);
    if (!b.isDone()) b.cancel(true);
}
```

Trong ví dụ này, `executor`, `fetchA`, `fetchB` và `process` do ứng dụng cung cấp; method bao quanh phải khai báo hoặc xử lý những ngoại lệ `get` có thể ném.

**Ý tưởng đúng:** Cả A và B chia sẻ một mốc deadline. Nếu A tiêu tốn gần hết thời gian, B chỉ được chờ phần ngân sách còn lại. `finally` yêu cầu hủy công việc còn dang dở khi không dùng kết quả nữa.

**Giới hạn:** `finally` không đợi worker ngừng hẳn, không tự đóng kết nối I/O và không bảo đảm không có tác dụng phụ hoàn tất muộn.

### 13.2. Timeout tại nhiều tầng

Một request có thể cần ba lớp giới hạn:

- **End-to-end deadline** của use case: thời gian tổng cho một yêu cầu.
- **Timeout từng dependency**: connect timeout, read/response timeout hoặc query timeout.
- **Thời gian cleanup/cancel**: ngân sách quản lý tài nguyên sau khi không cần kết quả.

Không có một cấu hình duy nhất luôn thay thế được cả ba. Một `CompletableFuture.orTimeout` phía ngoài không thay thế được timeout của HTTP client nếu request mạng đã gửi đi còn tiếp tục chiếm connection.

## 14. Nhiều tác vụ: `allOf` và `anyOf` không tự hủy nhánh khác

`CompletableFuture.allOf` tạo một future hoàn tất khi các future đầu vào đều hoàn tất, và thất bại nếu có đầu vào hoàn tất ngoại lệ:

```java
CompletableFuture<Price> price = loadPriceAsync();
CompletableFuture<Stock> stock = loadStockAsync();

CompletableFuture<Void> both =
        CompletableFuture.allOf(price, stock);
```

Đây là dạng minh họa với các kiểu `Price`, `Stock` và hàm tải do ứng dụng định nghĩa. `allOf` trả `CompletableFuture<Void>`, nên muốn lấy các giá trị đã hoàn tất cần truy cập từng future:

```java
CompletableFuture<Offer> offer = both.thenApply(ignored ->
        new Offer(price.join(), stock.join())
);
```

Vì `thenApply` chỉ chạy khi `both` hoàn tất bình thường, các `join` trên nhánh thành công ở đây không cần chờ thêm. Nhưng nếu một nhánh thất bại:

- `both` hoàn tất ngoại lệ theo hợp đồng `allOf` sau khi các đầu vào đã hoàn tất.
- **Không có bảo đảm tự động hủy các nhánh khác**.
- Nếu các nhánh thực hiện I/O không thể chờ hết, ứng dụng cần một **chính sách fail-fast, deadline và hủy ở cấp điều phối** thay vì nghĩ `allOf` tự thực hiện mọi việc đó.

`CompletableFuture.anyOf` hoàn tất khi **một future bất kỳ** hoàn tất:

```java
CompletableFuture<Object> firstCompleted =
        CompletableFuture.anyOf(primary, backup);
```

- Nếu future hoàn tất đầu tiên **thất bại**, `anyOf` cũng có thể thất bại, dù nhánh còn lại sau đó thành công.
- `anyOf` **không** tự diễn đạt “thành công đầu tiên”.
- `anyOf` **không** tự hủy nhánh thua cuộc.

Nếu mục tiêu là **thành công đầu tiên**, phải thiết kế cách bỏ qua lỗi của những nhánh còn cơ hội thành công, điều kiện dừng, tổng deadline và việc hủy/đóng tài nguyên. Với các thao tác có tác dụng phụ, chạy song song “để lấy kết quả nhanh nhất” có thể làm **hai yêu cầu thực hiện cùng một hiệu ứng**.

### 14.1. Hủy tương lai phụ thuộc không bảo đảm hủy nguồn

`CompletableFuture` tạo các stage phụ thuộc bằng `thenApply` hoặc `thenCompose`. Hủy stage cuối không có nghĩa mọi upstream stage, mọi HTTP request hay mọi sibling task đã bị hủy theo cây.

```java
CompletableFuture<String> source = fetchAsync();
CompletableFuture<Integer> transformed =
        source.thenApply(String::length);

transformed.cancel(true);

// Không được suy ra source đã cancel hoặc worker đã dừng.
```

Khi xây workflow có nhiều nhánh, phải xác định **ai sở hữu các task handle**, **nhánh nào còn cần**, và **nhánh nào phải gửi tín hiệu stop** khi điều phối viên dừng.

## 15. Cancellation token và sở hữu vòng đời tác vụ

Khi môi trường không hỗ trợ hủy cưỡng bức an toàn, một **cancellation token** cho phép người điều phối yêu cầu worker tự kiểm tra và dừng ở các điểm phù hợp.

Ví dụ tối giản:

```java
import java.util.concurrent.CancellationException;
import java.util.concurrent.atomic.AtomicBoolean;

final class CancellationToken {
    private final AtomicBoolean cancelled = new AtomicBoolean();

    void cancel() {
        cancelled.set(true);
    }

    void check() {
        if (cancelled.get()) {
            throw new CancellationException("Cancellation requested");
        }
    }

    boolean isCancelled() {
        return cancelled.get();
    }
}
```

Worker kiểm tra ở những điểm giữa các đơn vị công việc:

```java
static long calculateBatch(
        List<Integer> input,
        CancellationToken token
) {
    long sum = 0L;

    for (int value : input) {
        token.check();
        sum = Math.addExact(sum, value);
    }

    return sum;
}
```

`AtomicBoolean` cung cấp tính hiển thị thread-safe của tín hiệu. Nhưng đây mới là **cơ chế yêu cầu hợp tác**:

- Nếu task đang chặn ở I/O không hỗ trợ ngắt, nó không thể kiểm tra token cho tới khi I/O trả về.
- Token không tự dọn socket, transaction hoặc executor.
- Nếu vòng lặp có các đơn vị công việc quá lớn, thời gian phản hồi hủy có thể chậm.
- Nếu việc hủy xuất hiện sau một side effect không thể hoàn tác, token không xóa được side effect ấy.

Khi cần hủy I/O, hãy kết hợp token với **API cancellation thật của thư viện** và **timeout tại nguồn**. Một hệ thống tin cậy cần quy định rõ sự khác nhau giữa “đã gửi yêu cầu hủy”, “đã nhận xác nhận hủy” và “chắc chắn không còn hiệu ứng sẽ xảy ra”.

## 16. Functional core và imperative shell trong tác vụ bất đồng bộ

Tư duy lập trình hàm giúp phân biệt **công việc tạo dữ liệu thuần** với **công việc tương tác thế giới bên ngoài**.

Giả sử cần báo giá:

```text
HTTP/DB adapter ──► Giá đầu vào bất biến
                           │
                           ▼
                  Pure quote calculation
                           │
                           ▼
                   Kết quả bất biến
                           │
                           ▼
               Gửi/ghi/phản hồi (effect)
```

Một hàm thuần:

```java
record PriceLine(long unitPriceVnd, int quantity) {}

static long subtotal(List<PriceLine> lines) {
    return lines.stream()
            .mapToLong(line -> Math.multiplyExact(
                    line.unitPriceVnd(), line.quantity()
            ))
            .reduce(0L, Math::addExact);
}
```

Nếu `lines` chứa giá trị bất biến, hàm không cần biết worker thread nào chạy nó. Có thể test trực tiếp và dễ phân chia xử lý. Nhưng một wrapper:

```java
CompletableFuture<Long> total = loadLinesAsync()
        .thenApply(QuoteFunctions::subtotal);
```

vẫn có **rủi ro I/O** từ `loadLinesAsync`. `QuoteFunctions` và `loadLinesAsync` là các API giả định; ý tưởng là việc bọc phép tính vào CompletableFuture không biến toàn bộ workflow thành thuần.

### 16.1. Lỗi là dữ liệu hay ngoại lệ?

Nếu thiếu dữ liệu là một nhánh hợp lệ, có thể trả `Optional<T>` hoặc một kiểu kết quả bất biến. Nếu lỗi là trạng thái dự kiến cần phân biệt, có thể dùng một `sealed interface`:

```java
sealed interface LoadOutcome
        permits Loaded, NotFound, TimedOut {}

record Loaded(String value) implements LoadOutcome {}
record NotFound(String key) implements LoadOutcome {}
record TimedOut(String key) implements LoadOutcome {}
```

Nhưng **ngoại lệ hạ tầng bất thường** vẫn cần lan truyền hoặc được phân loại riêng. Không nên dùng `exceptionally(error -> new NotFound(...))` cho mọi `Throwable`, vì nó khiến lỗi kết nối, hủy và lỗi lập trình đều bị ngụy trang thành “không tìm thấy”.

Khi dùng kiểu kết quả có lỗi, có thể hợp thành các phép biến đổi nghiệp vụ thuần **sau khi** đã phân loại đúng lỗi ở ranh giới adapter. Đó là nơi tư duy Functor/Monad hoặc các cấu trúc `Result`/`Either` có ích; Java CompletableFuture không tự giải quyết mọi ngữ nghĩa lỗi nghiệp vụ.

## 17. Timeout, hủy và retry khi tác vụ có tác dụng phụ

Trong các thao tác **đọc dữ liệu**, retry có thể hợp lý với lỗi tạm thời. Trong các thao tác **ghi/đặt hàng/thanh toán**, timeout không cho biết tác dụng phụ đã xảy ra hay chưa.

Ví dụ nguy hiểm:

```text
1. Gửi lệnh tạo đơn hàng O-100 tới server.
2. Client chờ 300 ms và timeout.
3. Server đã tạo đơn nhưng phản hồi bị trễ.
4. Client retry bằng lệnh tạo đơn mới.
5. Có thể xuất hiện hai đơn hàng / hai lần trừ tiền.
```

Để retry có thể an toàn, cần xem xét:

- **Idempotency key** hoặc giao thức ghi bảo đảm cùng một yêu cầu không bị thực hiện hai lần.
- **Trạng thái không xác định (UNKNOWN)** khi timeout đối với một side effect.
- **Số lần thử có giới hạn**, chính sách backoff/jitter và kiểm soát tốc độ.
- **Deadline tổng** thay vì cấp lại toàn bộ thời gian cho mỗi attempt.
- **Cancellation/cleanup** của attempt cũ trước khi tạo attempt mới, nếu có thể, nhưng không giả định cancellation bảo đảm không có hiệu ứng muộn.
- **Tra soát kết quả** từ hệ thống đích nếu cần tính chính xác nghiệp vụ.

`CompletableFuture.exceptionally` chỉ giúp trả giá trị dự phòng hoặc đổi loại lỗi; nó **không** tự thực hiện idempotent retry.

### 17.1. Hủy phải có người chịu trách nhiệm

Một lời gọi có thể bị dừng từ nhiều nguyên nhân:

- Người dùng rời trang hoặc client ngắt kết nối.
- API gateway hết hạn chờ.
- Use case nhận lỗi nghiêm trọng và không cần kết quả các nhánh khác.
- Ứng dụng đang shutdown.

Một thiết kế rõ phải xác định **tác vụ nào thuộc một yêu cầu**, nơi gửi tín hiệu hủy, cách ghi nhận lỗi và nơi đóng tài nguyên. Không để các tác vụ con chạy vô hạn rồi “mất dấu” chỉ vì tham chiếu `Future` bị bỏ đi.

Trong Java hiện đại còn có các mô hình đồng thời có cấu trúc ở một số phiên bản JDK; chúng có thể giúp ràng buộc vòng đời tác vụ con với phạm vi cha. Tuy nhiên, **các ví dụ Java 17 của bài này không giả định có StructuredTaskScope ổn định**, nên chủ động quản lý handle và executor.

## 18. Kiểm thử đường lỗi, timeout và cancellation

Kiểm thử đồng thời khó nếu chỉ dùng `Thread.sleep(100)` rồi kỳ vọng scheduler luôn chạy theo một thứ tự. Nên ưu tiên **future điều khiển được**, các đồng bộ cơ bản như `CountDownLatch`, và xác minh hợp đồng cuối cùng.

### 18.1. Kiểm thử lan truyền lỗi không cần thread

`CompletableFuture.failedFuture` (Java 9+) giúp tạo một kết quả lỗi đã hoàn tất:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.atomic.AtomicBoolean;

AtomicBoolean called = new AtomicBoolean(false);

CompletableFuture<Integer> failed =
        CompletableFuture.<String>failedFuture(
                new IllegalArgumentException("bad input")
        ).thenApply(value -> {
            called.set(true);
            return value.length();
        });

try {
    failed.join();
    throw new AssertionError("Expected failure");
} catch (CompletionException error) {
    if (!(error.getCause() instanceof IllegalArgumentException)) {
        throw new AssertionError("Wrong cause", error);
    }
}

if (called.get()) {
    throw new AssertionError("thenApply should not run after failure");
}
```

Ta kiểm tra **hợp đồng lan truyền**: stage phía sau không chạy đường thành công khi nguồn thất bại. Không cần ngủ, không cần đoán worker thread.

### 18.2. Kiểm thử khôi phục lỗi

```java
CompletableFuture<Integer> recovered =
        CompletableFuture.<Integer>failedFuture(
                new IllegalStateException("unavailable")
        ).exceptionally(error -> 42);

if (recovered.join() != 42) {
    throw new AssertionError("Fallback not applied");
}
```

Kiểm thử này chứng minh fallback được áp dụng cho tình huống giả định. Nó **không** chứng minh trả `42` là chính sách nghiệp vụ đúng trong ứng dụng thật.

### 18.3. Kiểm thử timeout mà không cần tác vụ ngủ dài

Dùng future chưa hoàn tất:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

CompletableFuture<String> neverCompleted =
        new CompletableFuture<>();

neverCompleted.orTimeout(20, TimeUnit.MILLISECONDS);

try {
    neverCompleted.join();
    throw new AssertionError("Expected timeout");
} catch (CompletionException error) {
    if (!(error.getCause() instanceof TimeoutException)) {
        throw new AssertionError("Wrong failure", error);
    }
}
```

Đoạn này có thể cần chờ bộ hẹn giờ hoạt động, nhưng **không khởi động một tác vụ worker tùy ý** chỉ để giả lập chậm. Trong test thực tế, nên đặt giới hạn thời gian ở framework test để tránh treo vô hạn nếu môi trường quá tải hoặc có bug.

### 18.4. Kiểm thử yêu cầu hủy và việc task thực sự dừng

Một `Future.isCancelled()` bằng `true` chỉ kiểm chứng **trạng thái Future**, không chứng minh task đã cleanup. Nếu cần kiểm chứng cơ chế ngắt:

1. Dùng `CountDownLatch` để biết task đã bắt đầu.
2. Gọi `Future.cancel(true)`.
3. Để worker bắt `InterruptedException` và đi qua `finally` đánh dấu cleanup.
4. Đợi tín hiệu cleanup với deadline hữu hạn.
5. Nếu worker gọi I/O thật, dùng test adapter hỗ trợ cancellation và kiểm chứng tài nguyên đã đóng.

Tránh viết test khẳng định mọi `CompletableFuture.cancel(true)` đều ngắt supplier; đó **không phải hợp đồng**.

## 19. Bảng quyết định thực dụng

| Nhu cầu | API/kỹ thuật nên cân nhắc | Giới hạn cần nhớ |
| --- | --- | --- |
| Chờ một kết quả có deadline cục bộ | `Future.get(timeout, unit)` | Timeout chỉ ngừng chờ |
| Giới hạn một `CompletableFuture` với lỗi timeout | `orTimeout` | Hoàn tất cùng future, không dừng worker |
| Trả dự phòng khi quá hạn | `completeOnTimeout` | Có thể che việc thực thi nền đang tiếp tục |
| Quan sát lỗi mà không cố tình khôi phục | `whenComplete` | Callback vẫn có thể gây side effect/lỗi |
| Khôi phục bằng một giá trị phù hợp | `exceptionally` | Không nuốt mọi lỗi một cách mù quáng |
| Phân loại thành kết quả nghiệp vụ | `handle` | Không tự retry/hủy công việc |
| Hợp thành hai bước async phụ thuộc | `thenCompose` | Cancellation không tự lan truyền đầy đủ |
| Chờ tất cả nhánh | `allOf` | Không tự hủy nhánh còn lại khi một nhánh lỗi |
| Chọn nhánh hoàn tất đầu tiên | `anyOf` | Đầu tiên có thể là thất bại |
| Yêu cầu dừng task từ `ExecutorService.submit` | `Future.cancel(true)` | Best effort, worker cần hợp tác |
| Đánh dấu `CompletableFuture` cancelled | `CompletableFuture.cancel` | Không interrupt supplier |
| Hủy tác vụ CPU nhiều bước | Interrupt/token kiểm tra theo điểm dừng | Không phải dừng cưỡng bức |
| Hủy tác vụ mạng/DB | Timeout/cancel của chính client/driver | Tùy hợp đồng hạ tầng |
| Giữ hạn tổng xuyên nhiều bước | Deadline + remaining budget | Không cấp lại full timeout mỗi chặng |
| Ghi quan trọng với khả năng retry | Idempotency, outbox/tra soát phù hợp | Timeout không có nghĩa ghi thất bại |
| Giải phóng executor | Thành phần sở hữu pool gọi shutdown | Không tắt pool dùng chung theo request |

## 20. Những hiểu nhầm thường gặp

**“`Future.get(timeout)` ném timeout nghĩa là task đã dừng.”** Sai. `get` chỉ dừng việc chờ; worker có thể tiếp tục.

**“`orTimeout` tự gọi `cancel(true)`.”** Sai. Nó hoàn tất `CompletableFuture` ngoại lệ bằng timeout, không buộc hủy công việc thực thi bên dưới.

**“`completeOnTimeout` trả fallback nên I/O cũ chắc chắn ngừng.”** Sai. Kết quả được đại diện đã hoàn tất, công việc nền có thể vẫn chạy.

**“`CompletableFuture.cancel(true)` interrupt worker như `FutureTask`.”** Sai. Tham số `mayInterruptIfRunning` không có tác dụng trong `CompletableFuture`.

**“`Future.cancel(true)` trả true là chắc chắn không còn side effect.”** Sai. Đó là trạng thái/chấp nhận yêu cầu hủy, không phải xác nhận dừng vật lý hoặc hoàn tác.

**“Lỗi trong `supplyAsync` bị bắt bằng try/catch ở chỗ gọi `supplyAsync`.”** Không nhất thiết. Lỗi do supplier ném được biểu diễn qua exceptional completion; lỗi lúc gửi có thể là trường hợp riêng.

**“`join()` chỉ là `get()` với tên khác.”** Không hoàn toàn. Chúng khác hợp đồng ngoại lệ được bọc và checked/unchecked.

**“`exceptionally` là nơi tốt để trả success cho mọi lỗi.”** Sai. Cách đó có thể che timeout, cancellation, bug và lỗi hạ tầng.

**“`whenComplete` tự xử lý lỗi.”** Sai. Nó chủ yếu quan sát; kết quả vẫn có thể exceptional.

**“`allOf` tự hủy sibling khi một future lỗi.”** Sai. Cần quản lý các nhánh và quyền sở hữu công việc.

**“`anyOf` trả thành công đầu tiên.”** Sai. Future hoàn tất đầu tiên có thể là future lỗi hoặc bị hủy.

**“Hủy stage cuối thì mọi stage trước và request mạng đều bị hủy.”** Sai. Việc lan truyền cancellation phải được thiết kế theo API và các handle của tác vụ thực.

**“Retry sau timeout là an toàn với mọi thao tác.”** Sai. Đối với side effect, timeout có thể để lại trạng thái UNKNOWN; cần idempotency và tra soát.

**“Dùng lambda/future là đã đạt tính thuần.”** Sai. Hàm có thể phụ thuộc trạng thái mutable, I/O hoặc thời gian, và callback có thể chạy trên thread khác.

**“Đổi mọi deadline thành Thread.sleep rồi test được.”** Không đáng tin cậy. Test nên điều khiển completion và xác minh đúng hợp đồng, không khẳng định một lịch chạy ngẫu nhiên.

## 21. Bài tập vận dụng

### Bài 1 — Phân loại trạng thái

Một tác vụ gọi API cần 800 ms, nhưng người gọi dùng `future.get(100, MILLISECONDS)` và gặp `TimeoutException`. Hãy trả lời:

1. Future đã chắc chắn hoàn tất chưa?
2. Worker đã chắc chắn ngừng chưa?
3. Có nên retry thao tác ghi ngay lập tức không?
4. Nếu không còn cần kết quả, những cơ chế hủy/cleanup nào cần được cân nhắc?

**Gợi ý:** Cả hoàn tất của worker lẫn side effect không được suy ra từ timeout khi chờ. Retry thao tác ghi đòi hỏi hợp đồng idempotency.

### Bài 2 — Lan truyền lỗi qua pipeline

```java
CompletableFuture<Integer> result =
        CompletableFuture.completedFuture("invalid")
                .thenApply(Integer::parseInt)
                .thenApply(value -> value + 10);
```

Khi `result.join()` chạy, điều gì xảy ra? Lambda `value -> value + 10` có được gọi không? Hãy viết `exceptionally` dự phòng bằng `0`, rồi thảo luận khi nào `0` là fallback hợp lệ.

### Bài 3 — So sánh ba bộ xử lý lỗi

Tạo một `CompletableFuture<String>` thất bại bằng `failedFuture`. Dùng `whenComplete` để ghi nhận lỗi, `exceptionally` để trả một giá trị dự phòng, và `handle` để tạo một record có trạng thái `Succeeded/Failed`. Giải thích kiểu trả về và tác dụng của mỗi bước.

### Bài 4 — Hai cách timeout

Một `CompletableFuture<String>` chưa hoàn tất được áp dụng:

```java
future.orTimeout(100, TimeUnit.MILLISECONDS);
```

Trong thử nghiệm khác:

```java
future.completeOnTimeout("STALE", 100, TimeUnit.MILLISECONDS);
```

Hãy nêu kết quả của `join()` khi timeout thắng cuộc đua, liệu future gốc có bị thay đổi không, và tác vụ nền có bắt buộc dừng không. Thực hiện hai thử nghiệm với **hai đối tượng future độc lập**, vì phương thức timeout thay đổi chính đối tượng nhận lời gọi.

### Bài 5 — Future.cancel và interrupt

Một task đang vòng lặp CPU và bỏ qua cờ interrupt. Vì sao `Future.cancel(true)` có thể khiến `get()` ném `CancellationException` nhưng CPU vẫn bận? Hãy thêm kiểm tra `Thread.currentThread().isInterrupted()` tại các điểm an toàn và xác định nơi đóng tài nguyên trong `finally`.

### Bài 6 — Ngân sách tổng

Use case có deadline 600 ms, gọi service A rồi B. Sau A, thời gian còn 150 ms. Nếu B có timeout cấu hình tối đa 500 ms, nên truyền ngân sách chờ nào? Vì sao cấp lại 500 ms hoặc 600 ms là vi phạm hợp đồng end-to-end?

**Đáp án hướng dẫn:** Chờ B tối đa theo **thời gian còn lại**, thường không vượt 150 ms; còn phải trừ ngân sách cho các bước cần thiết khác nếu hệ thống yêu cầu.

### Bài 7 — allOf và anyOf

Hai tác vụ `primary` và `backup` chạy song song. `primary` thất bại nhanh, `backup` thành công sau đó.

1. `anyOf(primary, backup)` có nhất thiết trả kết quả thành công của backup không?
2. `allOf(primary, backup)` có tự hủy backup không?
3. Thiết kế “thành công đầu tiên” cần thêm các chính sách nào về lỗi, deadline, cancellation và side effect?

### Bài 8 — Dùng kết quả lỗi như dữ liệu

Thiết kế một kiểu kết quả có ba trạng thái `Ready(value)`, `TimedOut` và `NotFound` cho một API đọc giá. Viết phép `handle` phân loại `TimeoutException` và lỗi nghiệp vụ không tìm thấy, nhưng để các ngoại lệ không mong đợi tiếp tục lan truyền. Phân biệt rõ **timeout của việc đọc** với **thao tác cập nhật thanh toán có kết quả chưa xác định**.

### Bài 9 — Kiểm thử không lệ thuộc scheduler

Viết test kiểm tra:

- `thenApply` không chạy khi upstream có lỗi.
- `handle` chuyển lỗi dự kiến thành một giá trị miền.
- `orTimeout` báo `TimeoutException` trên future chưa hoàn tất.
- `Future.cancel(true)` gửi interrupt đến một worker có điểm dừng và worker chạy cleanup.

Trong các test, dùng `failedFuture`, `CountDownLatch` và tín hiệu đồng bộ có deadline, tránh khẳng định “task chắc chắn bắt đầu trong 1 ms”.

### Câu hỏi tự kiểm tra

**Nếu `CompletableFuture.orTimeout(200, MILLISECONDS)` khiến bên gọi nhận `TimeoutException`, có thể kết luận supplier, HTTP request hoặc transaction DB đã dừng không?**

**Không.** `orTimeout` chỉ làm future hoàn tất ngoại lệ nếu chưa có kết quả. Việc dừng công việc và đóng tài nguyên phải có cơ chế cancellation/timeout riêng được tác vụ hoặc adapter hỗ trợ; nếu task có side effect, trạng thái bên ngoài sau timeout có thể vẫn chưa được xác định.

## 22. Tổng kết

**Lan truyền lỗi, timeout và cancellation là ba hợp đồng khác nhau.** `CompletableFuture` giúp hợp thành các phép biến đổi và lan truyền exceptional completion; `Future.get(timeout)` giới hạn việc chờ; `orTimeout` giới hạn thời gian future còn chưa hoàn tất; còn `cancel` chỉ là một phần của chính sách hủy cần gắn với worker, tài nguyên và hiệu ứng thực.

Khi thiết kế theo tư duy lập trình hàm, hãy đưa dữ liệu nghiệp vụ vào các hàm thuần, giữ trạng thái đầu ra tường minh và đặt I/O ở ranh giới có quyền sở hữu. Dùng **deadline tổng** cho chuỗi xử lý, phân loại lỗi trước khi trả fallback, và không quên rằng **kết quả của một future đã kết thúc không chứng minh công việc nền đã kết thúc**.

Từ đó, một workflow bất đồng bộ có thể được suy luận rõ hơn: **lỗi nào được truyền, lỗi nào được xử lý, bao lâu được chờ, ai được quyền yêu cầu dừng, ai thực sự dọn dẹp và tác dụng phụ nào có thể xảy ra muộn**. Chính những câu hỏi ấy quyết định độ tin cậy của ứng dụng đồng thời và song song, vượt xa việc chọn một phương thức API cho ngắn gọn.
