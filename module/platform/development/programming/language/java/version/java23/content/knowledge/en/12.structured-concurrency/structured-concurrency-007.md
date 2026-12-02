# Joiner và chính sách xử lý kết quả, lỗi của nhóm tác vụ

Structured Concurrency gom các tác vụ con có cùng mục tiêu vào một phạm vi (`StructuredTaskScope`). Phạm vi đó giúp tác vụ cha chờ các tác vụ con, xử lý lỗi và hủy những công việc không còn cần thiết như một đơn vị. `Joiner` là thành phần quyết định kết quả của lần `join()`: trả về kết quả nào, đợi những tác vụ nào, và khi nào cần hủy phần còn lại.

Chủ đề này được giới thiệu dưới dạng preview trong Java 21 và tiếp tục được điều chỉnh qua Java 23 cùng các bản JDK sau đó. Cần chú ý mốc hiện hành: JDK 27 là bản GA mới nhất tại ngày 29/11/2026 và cung cấp Structured Concurrency ở preview lần thứ bảy (JEP 533). JEP 543 đã hoàn tất tính năng và được tích hợp vào JDK 28; bản JDK 28 hiện vẫn là Early Access, chưa phải GA. API JDK 28 được tích hợp giữ nguyên chữ ký của preview JDK 27, nhưng không còn đánh dấu preview. Các ví dụ dưới đây dùng hình dạng API hiện tại từ JDK 27/JDK 28, không dùng API incubator hoặc preview cũ.

## 1. Joiner quyết định điều gì?

Một `StructuredTaskScope` có thể chạy nhiều `Callable` hoặc `Runnable` trong các thread riêng, mặc định là virtual thread. Mỗi lần gọi `fork(...)` tạo một subtask. Thread mở scope là *scope owner*; thread này gọi `fork`, `join` và đóng scope.

Khi gọi `join()`, scope chờ theo chính sách của `Joiner`. Chính sách đó có thể:

- Chờ tất cả subtask thành công và trả danh sách kết quả.
- Trả kết quả thành công bất kỳ rồi hủy các subtask còn lại.
- Chờ tất cả thành công nhưng để ứng dụng tự lấy kết quả từ từng `Subtask`.
- Thu thập trạng thái của tất cả subtask và hủy scope khi một điều kiện tùy chọn đạt được.
- Tự định nghĩa quy tắc thu thập kết quả, xử lý lỗi và timeout bằng cách triển khai `Joiner`.

API hiện hành có ba tham số kiểu:

```java
StructuredTaskScope<T, R, R_X extends Throwable>
StructuredTaskScope.Joiner<T, R, R_X extends Throwable>
```

| Tham số | Ý nghĩa |
| --- | --- |
| `T` | Kiểu kết quả mà các subtask trả về |
| `R` | Kiểu kết quả mà `scope.join()` trả về |
| `R_X` | Kiểu exception mà `scope.join()` có thể ném ra theo chính sách của Joiner |

Tham số `R_X` được bổ sung trong JDK 27. Nó làm rõ hợp đồng lỗi tại thời điểm biên dịch. Các Joiner dựng sẵn thường ném `ExecutionException`; Joiner tùy biến có thể khai báo kiểu exception khác.

## 2. Vòng đời một nhóm tác vụ

Mẫu sử dụng cơ bản là mở scope trong `try-with-resources`, fork các tác vụ con, gọi `join()` đúng một lần để lấy kết quả, rồi xử lý kết quả trước khi scope đóng:

```java
import java.util.concurrent.StructuredTaskScope;

public class StructuredScopeBasic {
    public static void main(String[] args)
            throws InterruptedException, java.util.concurrent.ExecutionException {
        try (var scope = StructuredTaskScope.open()) {
            var first = scope.fork(() -> {
                return loadProfile("user-101");
            });
            var second = scope.fork(() -> {
                return loadPermissions("user-101");
            });

            scope.join();

            System.out.println(first.get());
            System.out.println(second.get());
        }
    }

    static String loadProfile(String id) {
        return "profile:" + id;
    }

    static String loadPermissions(String id) {
        return "read,write";
    }
}
```

`open()` mặc định dùng chính sách `awaitAllSuccessfulOrThrow()`: nếu mọi subtask thành công, `join()` trả `null`; nếu một subtask thất bại, scope bị hủy và `join()` ném `ExecutionException`. Kết quả riêng của từng tác vụ được đọc từ `Subtask.get()` sau khi `join()` thành công.

Một số quy tắc cấu trúc cần giữ:

1. Chỉ thread mở scope mới được gọi `fork`, `join` và `close`.
2. Fork các subtask trước khi gọi `join`; không fork thêm sau khi đã join.
3. Gọi `join()` để lấy outcome trước khi rời scope nếu đã fork subtask.
4. `Subtask.get()` chỉ đọc kết quả thành công sau khi scope owner đã join. Với subtask thất bại, dùng `Subtask.exception()` sau join.
5. `close()` chờ các thread con kết thúc. Khi scope bị hủy, thread đang chạy được interrupt; tác vụ con phải phản hồi interruption để đóng scope kịp thời.

## 3. Các Joiner dựng sẵn

Java SE 27 và API đã tích hợp cho JDK 28 có bốn cách lựa chọn thường dùng: `allSuccessfulOrThrow`, `anySuccessfulOrThrow`, `awaitAllSuccessfulOrThrow` và `allUntil`.

| Joiner | Kết quả của `join()` | Khi subtask thất bại |
| --- | --- | --- |
| `allSuccessfulOrThrow()` | `List<T>` gồm tất cả kết quả, theo thứ tự fork | Hủy scope và ném `ExecutionException` hoặc exception tùy biến |
| `anySuccessfulOrThrow()` | Kết quả của một subtask thành công | Khi có thành công thì hủy phần còn lại; nếu tất cả thất bại thì ném exception |
| `awaitAllSuccessfulOrThrow()` | `null` khi tất cả thành công | Hủy scope và ném exception; dùng `Subtask` đã lưu để lấy kết quả |
| `allUntil(predicate)` | Danh sách `Subtask<T>` theo thứ tự fork | Không tự ném exception do subtask thất bại; predicate quyết định có hủy scope hay không |

### 3.1. `allSuccessfulOrThrow`: cần mọi kết quả cùng kiểu

Dùng Joiner này khi mọi subtask phải thành công và cùng trả về một kiểu dữ liệu. `join()` trả thẳng danh sách kết quả, vì vậy không cần giữ từng `Subtask` chỉ để gọi `get()` sau đó.

```java
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public class JoinerAllSuccessful {
    static List<String> invokeAll(List<Callable<String>> tasks)
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>allSuccessfulOrThrow())) {
            tasks.forEach(scope::fork);
            return scope.join();
        }
    }
}
```

Kết quả được trả theo thứ tự gọi `fork`, không theo thứ tự các thread hoàn tất. Nếu bất kỳ subtask nào thất bại, Joiner hủy các subtask còn chạy và `join()` ném `ExecutionException`; exception do subtask ném ra là `cause` của exception này. Nếu không fork subtask nào, kết quả là danh sách rỗng.

### 3.2. `anySuccessfulOrThrow`: chỉ cần một kết quả thành công

Chính sách này phù hợp khi truy vấn nhiều replica, nhiều nhà cung cấp hoặc nhiều nguồn dự phòng và chỉ cần một kết quả hợp lệ. Khi một subtask thành công, scope hủy các subtask còn lại và `join()` trả kết quả thành công đó.

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public class JoinerAnySuccessful {
    static String loadFromAnyReplica()
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>anySuccessfulOrThrow())) {
            scope.fork(() -> {
                return queryReplica("replica-a");
            });
            scope.fork(() -> {
                return queryReplica("replica-b");
            });
            scope.fork(() -> {
                return queryReplica("replica-c");
            });

            return scope.join();
        }
    }

    static String queryReplica(String name) {
        return "response from " + name;
    }
}
```

Joiner không cam kết replica nào sẽ thắng; kết quả là một subtask thành công theo thời điểm hoàn tất. Nếu tất cả subtask đều thất bại, `join()` ném `ExecutionException` với exception từ một subtask thất bại làm cause. Nếu không fork subtask nào, cause là `NoSuchElementException`.

Không dùng chính sách này nếu cần tổng hợp tất cả phản hồi, so sánh kết quả giữa các replica hoặc xác định một thứ tự ưu tiên cụ thể. Khi cần chọn theo chất lượng dữ liệu, hãy thu đủ trạng thái cần thiết rồi áp dụng quy tắc nghiệp vụ sau `join()`.

### 3.3. `awaitAllSuccessfulOrThrow`: kết quả các subtask có kiểu khác nhau

Khi một subtask trả `User`, subtask khác trả `List<Order>`, không thể gom trực tiếp tất cả vào `List<T>` có một kiểu phần tử cụ thể. Dùng `awaitAllSuccessfulOrThrow()` để chờ tất cả thành công, sau đó đọc kết quả qua các handle `Subtask` đã lưu.

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;
import java.util.concurrent.StructuredTaskScope.Subtask;

record User(String id, String name) {}
record Order(String id, long amount) {}
record Dashboard(User user, List<Order> orders) {}

public class JoinerDifferentTypes {
    static Dashboard loadDashboard(String userId)
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                Joiner.awaitAllSuccessfulOrThrow())) {
            Subtask<User> userTask = scope.fork(() -> loadUser(userId));
            Subtask<List<Order>> orderTask = scope.fork(() -> loadOrders(userId));

            scope.join();

            return new Dashboard(userTask.get(), orderTask.get());
        }
    }

    static User loadUser(String id) {
        return new User(id, "Lan");
    }

    static List<Order> loadOrders(String id) {
        return List.of(new Order("order-1", 250_000));
    }
}
```

Nếu cả hai thành công, `join()` trả `null` và `get()` lấy kết quả tương ứng. Nếu một subtask thất bại, scope bị hủy và `join()` ném exception; không đọc `get()` như thể mọi subtask đã thành công. Đây là chính sách mặc định của `open()` nếu không truyền Joiner.

### 3.4. `allUntil`: thu trạng thái và áp dụng điều kiện hủy

`allUntil(predicate)` cho phép kiểm tra từng subtask khi nó hoàn tất. Predicate trả `true` sẽ yêu cầu hủy scope. `join()` trả danh sách các `Subtask` theo thứ tự fork, bao gồm các trạng thái:

- `SUCCESS`: subtask đã hoàn tất và có kết quả; đọc bằng `get()`.
- `FAILED`: subtask đã thất bại; đọc nguyên nhân bằng `exception()`.
- `UNAVAILABLE`: subtask chưa chạy hoặc chưa hoàn tất tại thời điểm scope bị hủy/timeout; không gọi `get()` hoặc `exception()` cho trạng thái này.

Ví dụ dừng khi có hai replica thất bại:

```java
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;
import java.util.concurrent.StructuredTaskScope.Subtask;

public class JoinerCancelAfterFailures {
    static List<Subtask<String>> queryReplicas()
            throws InterruptedException {
        var failureCount = new AtomicInteger();
        var joiner = Joiner.<String>allUntil(subtask ->
                subtask.state() == Subtask.State.FAILED
                        && failureCount.incrementAndGet() >= 2);

        try (var scope = StructuredTaskScope.open(joiner)) {
            scope.fork(() -> {
                return queryReplica("replica-a");
            });
            scope.fork(() -> {
                return queryReplica("replica-b");
            });
            scope.fork(() -> {
                return queryReplica("replica-c");
            });
            scope.fork(() -> {
                return queryReplica("replica-d");
            });

            return scope.join();
        }
    }

    static String queryReplica(String name) throws Exception {
        if (name.endsWith("a") || name.endsWith("b")) {
            throw new IllegalStateException(name + " unavailable");
        }
        return "response from " + name;
    }
}
```

Predicate được gọi khi subtask hoàn tất, có thể trên nhiều thread đồng thời. Vì vậy, bộ đếm trong ví dụ dùng `AtomicInteger`. Khi có hai lỗi, scope bị hủy; các subtask còn chạy được interrupt. Danh sách kết quả có thể chứa `UNAVAILABLE` cho các tác vụ chưa hoàn tất. `allUntil` không tự ném `ExecutionException` chỉ vì một subtask thất bại; ứng dụng đọc trạng thái từng subtask và quyết định tiếp tục, trả kết quả một phần hay báo lỗi.

Sau khi `join()` trả danh sách trạng thái, chỉ gọi `get()` hoặc `exception()` đúng với trạng thái tương ứng:

```java
static void reportOutcomes(List<Subtask<String>> outcomes) {
    for (Subtask<String> outcome : outcomes) {
        switch (outcome.state()) {
            case SUCCESS -> System.out.println("OK: " + outcome.get());
            case FAILED -> System.err.println("FAILED: " + outcome.exception());
            case UNAVAILABLE -> System.out.println("NOT COMPLETED");
        }
    }
}
```

Nếu muốn đợi tất cả hoàn tất và thu cả thành công lẫn thất bại, có thể dùng `allUntil(subtask -> false)`. Không có predicate nào yêu cầu hủy sớm, nên scope đợi đến khi các subtask hoàn tất hoặc timeout đã cấu hình hết hạn.

## 4. Ánh xạ lỗi của subtask sang exception ứng dụng

Các Joiner `allSuccessfulOrThrow` và `anySuccessfulOrThrow` có overload nhận `Function<Throwable, R_X>`. Dùng overload này khi API của ứng dụng cần ném một exception có ý nghĩa miền nghiệp vụ, nhưng vẫn giữ lỗi gốc làm `cause`.

```java
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.CompletionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public class JoinerMapException {
    static List<String> invokeAll(List<Callable<String>> tasks)
            throws InterruptedException, CompletionException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String, CompletionException>allSuccessfulOrThrow(
                        CompletionException::new))) {
            tasks.forEach(scope::fork);
            return scope.join();
        }
    }
}
```

Ở đây, lỗi của subtask được bọc trong `CompletionException`. Có thể thay bằng exception riêng như `ProfileLookupException` hoặc `ReplicaQueryException`. Hàm chuyển đổi nên luôn trả về exception khác `null` và đặt lỗi nhận vào làm cause để giữ thông tin chẩn đoán.

Với lỗi được xem là kết quả nghiệp vụ bình thường, chẳng hạn một dịch vụ tùy chọn không có dữ liệu, cân nhắc trả về `Optional<T>` hoặc một kiểu kết quả có trạng thái thay vì ném exception. Nếu mọi lỗi đều bị ném ra, Joiner fail-fast sẽ hủy các tác vụ còn lại; nếu lỗi có thể được xử lý như một phần của kết quả, mô hình hóa nó trong giá trị trả về giúp chính sách rõ ràng hơn.

## 5. Timeout và hủy tác vụ

Có thể cấu hình timeout, tên scope hoặc `ThreadFactory` qua `Configuration` khi gọi `open(...)`. Timeout bắt đầu tính từ lúc mở scope; nếu hết hạn trước hoặc trong khi `join()` chờ, scope bị hủy và các subtask chưa hoàn tất được interrupt.

```java
import java.time.Duration;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public class JoinerTimeout {
    static List<String> fetchAll()
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>allSuccessfulOrThrow(),
                config -> config
                        .withName("replica-lookup")
                        .withTimeout(Duration.ofSeconds(2)))) {
            scope.fork(() -> {
                return queryReplica("replica-a");
            });
            scope.fork(() -> {
                return queryReplica("replica-b");
            });
            return scope.join();
        }
    }

    static String queryReplica(String name) {
        return "response from " + name;
    }
}
```

Với Joiner ném lỗi mặc định, timeout làm `join()` ném `ExecutionException`; nguyên nhân (`cause`) là `CancelledByTimeoutException`. Có thể phân loại lỗi trong `catch`:

```java
try {
    return fetchAll();
} catch (ExecutionException ex) {
    if (ex.getCause() instanceof StructuredTaskScope.CancelledByTimeoutException) {
        // Xử lý timeout theo chính sách của ứng dụng
    } else {
        // Xử lý lỗi của một subtask
    }
    throw ex;
}
```

Với `allUntil`, timeout có thể tạo ra danh sách subtask có trạng thái `UNAVAILABLE` thay vì ném exception do timeout. Cách xử lý phụ thuộc Joiner được chọn; nếu tự triển khai Joiner, phải định nghĩa rõ `timeout()` trả kết quả một phần hay ném exception.

Hủy trong Structured Concurrency là hủy hợp tác. Scope gửi interrupt đến thread chạy subtask, nhưng không cưỡng bức dừng mã Java tại bất kỳ lệnh nào. Tác vụ con nên dùng API có thể interrupt, kiểm tra interruption trong vòng lặp dài và đóng tài nguyên trong `try-with-resources`. Nếu subtask mắc kẹt trong I/O không thể interrupt hoặc bỏ qua interrupt, `close()` có thể phải chờ rất lâu, thậm chí không kết thúc.

## 6. Tự triển khai Joiner khi chính sách dựng sẵn chưa đủ

`allUntil` phù hợp với nhiều chính sách dừng theo điều kiện. Chỉ triển khai trực tiếp `Joiner<T, R, R_X>` khi cần kiểm soát cách thu thập trạng thái, cách tính kết quả cuối hoặc cách xử lý timeout mà các factory dựng sẵn không diễn đạt được.

Các phương thức của `Joiner` có vòng đời riêng:

| Phương thức | Ai gọi và khi nào | Trách nhiệm |
| --- | --- | --- |
| `onFork(Subtask)` | Scope owner, trước khi tạo thread chạy subtask | Ghi nhận subtask hoặc yêu cầu hủy ngay |
| `onComplete(Subtask)` | Thread chạy subtask khi hoàn tất; hoặc scope owner nếu không tạo được thread | Thu kết quả/lỗi và có thể yêu cầu hủy scope |
| `result()` | `join()` gọi khi đã hoàn tất hoặc scope bị hủy | Tạo kết quả cuối hoặc ném exception đã khai báo bởi `R_X` |
| `timeout()` | `join()` gọi khi timeout cấu hình hết hạn | Tạo kết quả cho trường hợp timeout hoặc ném exception có cause `CancelledByTimeoutException` |

`onComplete` có thể được gọi đồng thời bởi nhiều thread và có thể chạy đồng thời với `onFork`, `result` hoặc `timeout` trên thread sở hữu scope. Vì vậy, mọi trạng thái dùng chung giữa các callback phải thread-safe. Không chia sẻ cùng một đối tượng Joiner cho nhiều scope hoặc tái sử dụng sau khi scope đóng. Joiner nên chứa chính sách điều phối tổng quát; logic nghiệp vụ nên đặt ở nơi xử lý kết quả sau `join()`.

Một số điểm cần quyết định khi viết Joiner riêng:

1. Kết quả được thu theo thứ tự fork, thứ tự hoàn tất hay theo một tiêu chí khác?
2. Một subtask thất bại có làm hủy cả scope không, hay chỉ được ghi nhận để trả kết quả một phần?
3. Điều kiện dừng có thể xảy ra trong `onFork` hoặc `onComplete` không?
4. Nếu timeout xảy ra, kết quả một phần có hợp lệ không? Những subtask chưa xong sẽ được biểu diễn thế nào?
5. Các callback đồng thời được đồng bộ ra sao và Joiner có được tạo riêng cho mỗi scope không?

## 7. Lựa chọn chính sách theo bài toán

| Bài toán | Chính sách phù hợp | Lý do |
| --- | --- | --- |
| Gọi đồng thời hồ sơ và quyền truy cập; cần cả hai | `awaitAllSuccessfulOrThrow()` | Kết quả có kiểu khác nhau, giữ từng `Subtask` rồi lấy bằng `get()` sau join |
| Gọi nhiều dịch vụ độc lập trả cùng kiểu; cần đủ tất cả | `allSuccessfulOrThrow()` | Trả `List<T>` theo thứ tự fork |
| Truy vấn nhiều replica; một phản hồi hợp lệ là đủ | `anySuccessfulOrThrow()` | Có kết quả thành công thì hủy phần còn lại |
| Xử lý batch, cần thu cả kết quả thành công lẫn lỗi | `allUntil(subtask -> false)` | Đợi hết và kiểm tra từng trạng thái `SUCCESS`/`FAILED` |
| Dừng khi đạt số lượng lỗi hoặc số lượng thành công cần thiết | `allUntil(predicate)` | Predicate điều khiển cancellation; kết quả chứa trạng thái của các subtask |
| Chính sách quorum phức tạp hoặc quy tắc timeout riêng | Custom `Joiner` | Có thể tự thu thập trạng thái và định nghĩa `result()`/`timeout()` |

Không có một Joiner tốt nhất cho mọi tình huống. Chọn theo số kết quả cần dùng và cách lỗi của một subtask ảnh hưởng đến giá trị của các subtask còn lại. Nếu kết quả của một tác vụ không còn cần thiết khi tác vụ khác thất bại hoặc thành công, chính sách hủy sớm có thể tiết kiệm tài nguyên và giảm độ trễ.

## 8. Những điểm cần tránh khi đọc ví dụ cũ

API Structured Concurrency đã thay đổi qua nhiều vòng preview. Một số ví dụ cũ không còn đúng với JDK hiện hành:

- Các lớp `ShutdownOnFailure` và `ShutdownOnSuccess`, cùng constructor public của những bản preview trước, không thuộc API hiện hành. Dùng `StructuredTaskScope.open(...)` với `Joiner`.
- `Joiner.anySuccessfulResultOrThrow()` đã được đổi tên thành `anySuccessfulOrThrow()`.
- `allSuccessfulOrThrow()` hiện trả `List<T>` trực tiếp, không trả stream của các `Subtask` để người gọi tự map `Subtask::get`.
- `Joiner.awaitAll()` không còn trong API JDK 27/28. Nếu cần lấy mọi trạng thái thành công/thất bại, dùng `allUntil(subtask -> false)`.
- JDK 27 bổ sung tham số kiểu `R_X`, dùng `ExecutionException` cho các Joiner ném lỗi mặc định và thay callback timeout cũ bằng `timeout()`.

Vì vậy, không sao chép nguyên ví dụ Structured Concurrency viết cho Java 21–26 vào dự án JDK 27/28. Hãy kiểm tra chữ ký `StructuredTaskScope`, `Joiner` và `Subtask` của JDK mục tiêu trước khi áp dụng.

## 9. Trạng thái phiên bản và cách biên dịch

| JDK | JEP | Trạng thái |
| --- | --- | --- |
| Java 21 | JEP 453 | Preview lần đầu |
| Java 22 | JEP 462 | Preview lần hai |
| Java 23 | JEP 480 | Preview lần ba |
| Java 24 | JEP 499 | Preview lần bốn |
| Java 25 | JEP 505 | Preview lần năm; API được thiết kế lại quanh `open()` và `Joiner` |
| Java 26 | JEP 525 | Preview lần sáu |
| Java 27 | JEP 533 | Preview lần bảy; đây là trạng thái của bản GA mới nhất ngày 29/11/2026 |
| Java 28 | JEP 543 | Tính năng đã được hoàn tất và tích hợp; JDK 28 vẫn là Early Access tại ngày 29/11/2026 |

Trên JDK 27, phải bật preview khi biên dịch và chạy:

```bash
javac --enable-preview --release 27 JoinerAllSuccessful.java
java --enable-preview JoinerAllSuccessful
```

Trên JDK 28 Early Access có JEP 543, API đã ra khỏi preview nên không cần `--enable-preview`:

```bash
javac JoinerAllSuccessful.java
java JoinerAllSuccessful
```

JEP 543 không thay đổi chữ ký API so với JEP 533 của JDK 27; khi chuyển từ JDK 27 sang JDK 28, phần mã sử dụng API có thể giữ nguyên và chỉ cần bỏ cờ preview. Theo lịch phát hành được công bố, JDK 28 dự kiến GA vào tháng 3/2027. Vì JDK 28 chưa GA tại ngày 29/11/2026, chỉ dùng bản Early Access cho thử nghiệm và chuẩn bị tương thích; kiểm tra lại phiên bản phát hành chính thức trước khi đặt JDK 28 làm baseline production.

## 10. Tài liệu tham khảo

- [JEP 480: Structured Concurrency (Third Preview)](https://openjdk.org/jeps/480) — trạng thái của tính năng trong Java 23.
- [JEP 505: Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505) — lần thiết kế lại API với `open()` và `Joiner` trong Java 25.
- [JEP 525: Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525) — các điều chỉnh của Java 26.
- [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533) — API preview trong JDK 27.
- [JEP 543: Structured Concurrency](https://openjdk.org/jeps/543) — hoàn tất tính năng trong JDK 28, không thay đổi API so với preview thứ bảy.
- [StructuredTaskScope — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — scope, fork, join, close, cấu hình và exception.
- [StructuredTaskScope.Joiner — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html) — các Joiner dựng sẵn, `allUntil`, callback và yêu cầu thread safety.
- [Structured Concurrency — Java SE 27 Core Libraries Guide](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html) — hướng dẫn sử dụng, xử lý lỗi và timeout.
- [StructuredTaskScope.Joiner — JDK 28 Early Access API](https://download.java.net/java/early_access/jdk28/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html) — chữ ký và trạng thái API sau khi JEP 543 được tích hợp.
- [StructuredTaskScope.Subtask — JDK 28 Early Access API](https://download.java.net/java/early_access/jdk28/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html) — `state()`, `get()` và `exception()`.
- [JEP 543 finalizes Structured Concurrency in JDK 28 — InfoQ, 19/10/2026](https://www.infoq.com/news/2026/10/jep-543-jdk-28/) — xác nhận JDK 28 tích hợp bản hoàn tất, không đổi API từ JDK 27.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — lịch GA dự kiến cho JDK 28.

Khi thiết kế xử lý đồng thời trong ứng dụng Java hiện đại, hãy xem Joiner như hợp đồng cho cả nhóm tác vụ: nó định nghĩa điều kiện hoàn tất, kết quả mà tác vụ cha nhận được và thời điểm hủy các công việc còn lại. Chọn Joiner theo yêu cầu dữ liệu và lỗi của nghiệp vụ, sau đó xử lý kết quả sau `join()` ở thread sở hữu scope.
