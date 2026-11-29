# Mở `StructuredTaskScope` trong try-with-resources

Structured Concurrency tổ chức các tác vụ chạy đồng thời thành một nhóm có vòng đời rõ ràng. Khi một tác vụ cha cần chia công việc cho nhiều tác vụ con, nó mở một scope, tạo các tác vụ bằng `fork()`, chờ kết quả bằng `join()` rồi kết thúc scope. Cấu trúc này giúp các tác vụ con không tiếp tục chạy ngoài thời gian sống của thao tác cha.

Trong Java hiện đại, `StructuredTaskScope` được thiết kế để mở bằng factory method `StructuredTaskScope.open()` ngay trong câu lệnh `try-with-resources`. Khi rời khỏi khối `try`, Java tự động gọi `close()` để hủy những tác vụ còn chạy và chờ các thread con kết thúc. Tuy nhiên, `close()` không thay thế `join()`: nếu đã fork tác vụ, chương trình vẫn phải gọi `join()` để lấy kết quả hoặc xử lý trạng thái hoàn tất.

**Trạng thái hiện tại:** JDK 27 là bản GA mới nhất; Structured Concurrency vẫn là Preview lần thứ bảy theo JEP 533. JEP 543 đã được tích hợp vào JDK 28 Early Access để chuẩn hóa API, giữ nguyên chữ ký từ JDK 27. JDK 28 chưa GA tại thời điểm 29-11-2026; lịch phát hành hiện dự kiến tháng 3-2027. Vì vậy, ví dụ trong bài dùng API JDK 27 và cần bật preview. Khi JDK 28 phát hành chính thức, cùng API này sẽ không còn cần cờ preview.

API hiện hành dùng `StructuredTaskScope.open()`, `Joiner` và `ExecutionException`. Không dùng ví dụ từ các vòng preview cũ có constructor hoặc các lớp như `ShutdownOnFailure` và `ShutdownOnSuccess`; các dạng API đó đã được thay đổi trong quá trình phát triển.

## 1. Vì sao mở scope trong try-with-resources?

Nếu tạo thread hoặc gửi tác vụ mà không quản lý vòng đời, tác vụ có thể tiếp tục chạy sau khi phương thức gọi nó đã trả về. Điều này gây khó khăn khi xử lý lỗi, hủy công việc và theo dõi thread.

`StructuredTaskScope` gắn vòng đời các tác vụ con với một khối mã:

```text
Tác vụ cha
   |
   +-- mở StructuredTaskScope
   |       |
   |       +-- fork tác vụ A
   |       +-- fork tác vụ B
   |       +-- fork tác vụ C
   |       |
   |       +-- join: chờ kết quả hoặc chính sách kết thúc
   |       |
   +-- rời try: close scope tự động
           |
           +-- hủy tác vụ còn chạy
           +-- chờ các thread con kết thúc
   |
   +-- tiếp tục sau scope
```

`StructuredTaskScope` triển khai `AutoCloseable`, vì vậy có thể khai báo làm resource của `try-with-resources`. Thread mở scope là *owner thread*. Chỉ owner thread được gọi `fork()`, `join()` và `close()` trên scope đó.

Mẫu sử dụng cơ bản:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

// Phương thức chứa đoạn mã cần khai báo throws InterruptedException, ExecutionException.
try (var scope = StructuredTaskScope.open()) {
    var taskA = scope.fork(() -> loadProfile(userId));
    var taskB = scope.fork(() -> loadOrders(userId));

    scope.join();

    return new Dashboard(taskA.get(), taskB.get());
}
```

`open()` tạo scope với cấu hình mặc định. Các thread được tạo bởi `fork()` mặc định là virtual thread. Sau khi `join()` hoàn tất thành công, chương trình lấy kết quả từng tác vụ bằng `Subtask.get()`.

## 2. Trình tự đúng: open, fork, join, đọc kết quả, close

Một scope thường được sử dụng theo trình tự sau:

1. **Open:** gọi `StructuredTaskScope.open()` trong phần khai báo resource của `try`.
2. **Fork:** gửi các tác vụ con bằng `scope.fork(Callable)` hoặc `scope.fork(Runnable)`.
3. **Join:** owner gọi `scope.join()` để chờ các tác vụ hoàn tất hoặc scope bị hủy.
4. **Đọc kết quả:** sau khi join thành công, đọc kết quả của các `Subtask` bằng `get()`.
5. **Close:** khi khối `try` kết thúc, Java tự gọi `scope.close()`.

Ví dụ tổng hợp:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

record Profile(String displayName) { }
record OrderSummary(int openOrders) { }
record Dashboard(Profile profile, OrderSummary orders) { }

Dashboard loadDashboard(String userId) throws InterruptedException, ExecutionException {
    try (var scope = StructuredTaskScope.open()) {
        var profileTask = scope.fork(() -> loadProfile(userId));
        var ordersTask = scope.fork(() -> loadOrderSummary(userId));

        scope.join();

        return new Dashboard(profileTask.get(), ordersTask.get());
    }
}
```

Hai truy vấn độc lập được chạy đồng thời. Tác vụ cha chỉ tạo `Dashboard` sau khi cả hai hoàn tất thành công. Biểu thức `return` được tính trước khi resource đóng; sau đó `close()` chạy và phương thức mới thực sự trả kết quả cho caller.

### Vì sao phải gọi `join()` trước `get()`?

`fork()` trả về một `StructuredTaskScope.Subtask`, đại diện cho tác vụ con. Khi `fork()` vừa trả về, tác vụ có thể vẫn đang chạy nên kết quả chưa sẵn sàng.

`join()` đợi các tác vụ theo chính sách của scope. Sau khi join thành công, `Subtask.get()` mới được phép lấy kết quả của tác vụ đã thành công. Gọi `get()` trước khi join là sai thứ tự và API ném `IllegalStateException`.

Không gọi `fork()` sau `join()`. `join()` chỉ được gọi một lần để lấy outcome; ngoại lệ là lần gọi trước bị `InterruptedException`, khi đó API cho phép gọi lại. Nếu cần thêm tác vụ, hãy fork tất cả trước khi join hoặc mở một scope con riêng với vòng đời phù hợp.

## 3. Điều gì xảy ra tự động khi khối try kết thúc?

Khi luồng điều khiển rời khỏi khối `try`, dù do chạy hết câu lệnh, `return` hay ngoại lệ, cơ chế try-with-resources sẽ gọi `close()`.

`close()` thực hiện hai việc quan trọng:

- Nếu scope chưa bị hủy, nó hủy scope. Việc hủy ngăn tác vụ mới bắt đầu và gửi interrupt đến các thread đang chạy tác vụ chưa hoàn tất.
- Nó chờ tất cả thread con trong scope kết thúc trước khi cho phép owner tiếp tục ra ngoài khối `try`.

Nếu owner thread bị interrupt trong lúc `close()` đang chờ, `close()` vẫn tiếp tục đợi đến khi mọi thread con kết thúc rồi mới hoàn tất với trạng thái interrupt được đặt lại. Vì vậy, một tác vụ con không phản hồi interrupt vẫn có thể khiến `close()` chờ vô thời hạn.

Nhờ đó, một phương thức không thể bình thường trả về trong khi các tác vụ con của scope vẫn tiếp tục chạy nền. Đây là bảo đảm vòng đời quan trọng của Structured Concurrency.

Tuy nhiên, `close()` không tự chờ kết quả theo chính sách của `join()`. Nếu chương trình đã fork ít nhất một tác vụ mà rời khối `try` trước khi gọi `join()`, `close()` vẫn đóng scope và chờ các thread kết thúc, sau đó ném `IllegalStateException` để báo rằng owner chưa thực hiện bước join bắt buộc.

Ví dụ sai:

```java
try (var scope = StructuredTaskScope.open()) {
    scope.fork(() -> loadProfile(userId));
    return cachedDashboard(); // Chưa gọi join().
}
```

`try-with-resources` vẫn gọi `close()`, nhưng việc đóng resource không biến đoạn mã trên thành một lần join hợp lệ. Nếu đã fork tác vụ, hãy thiết kế luồng điều khiển để luôn gọi `join()` và xử lý kết quả hoặc lỗi trước khi thoát scope.

## 4. Chính sách mặc định khi tác vụ thành công hoặc thất bại

`StructuredTaskScope.open()` dùng chính sách mặc định tương đương `Joiner.awaitAllSuccessfulOrThrow()`:

- Nếu mọi tác vụ hoàn tất thành công, `join()` hoàn tất bình thường và trả về `null`.
- Nếu một tác vụ thất bại, scope bị hủy, các tác vụ chưa hoàn tất bị interrupt và `join()` ném `ExecutionException` với ngoại lệ của tác vụ thất bại làm cause.

Ví dụ xử lý lỗi:

```java
import java.io.IOException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

Dashboard loadDashboard(String userId) throws InterruptedException, ExecutionException {
    try (var scope = StructuredTaskScope.open()) {
        var profileTask = scope.fork(() -> loadProfile(userId));
        var ordersTask = scope.fork(() -> loadOrderSummary(userId));

        scope.join();
        return new Dashboard(profileTask.get(), ordersTask.get());

    } catch (ExecutionException e) {
        Throwable cause = e.getCause();
        if (cause instanceof IOException ioe) {
            throw new DashboardLoadException("Không thể tải dữ liệu", ioe);
        }
        throw e;
    }
}
```

`ExecutionException` là ngoại lệ được dùng bởi API JDK 27. Có thể kiểm tra `getCause()` để phân loại lỗi nghiệp vụ hoặc để ngoại lệ lan truyền lên tầng gọi. Nếu một lỗi cụ thể có thể được thay bằng giá trị mặc định, đôi khi xử lý ngay trong callable của tác vụ con sẽ phù hợp hơn.

`join()` cũng có thể ném `InterruptedException` nếu owner bị interrupt khi đang chờ. Phương thức gọi có thể khai báo tiếp `throws InterruptedException` như ví dụ, hoặc bắt ngoại lệ và khôi phục trạng thái interrupt nếu không thể truyền nó lên trên. Không nên âm thầm bỏ qua tín hiệu interrupt.

## 5. Hủy tác vụ và yêu cầu hợp tác với interrupt

Hủy scope không cưỡng chế dừng thread ngay lập tức. Scope gửi interrupt đến các thread đang chạy tác vụ chưa hoàn tất. Tác vụ phải hợp tác bằng cách dùng API có thể bị interrupt hoặc chủ động kiểm tra trạng thái interrupt.

Ví dụ tác vụ có thể dừng đúng cách:

```java
String loadRemoteData() throws InterruptedException {
    while (hasMorePages()) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Tác vụ đã bị hủy");
        }

        loadNextPage();
    }
    return "completed";
}
```

Nếu tác vụ chặn trong một API không phản hồi interrupt hoặc bắt `InterruptedException` rồi tiếp tục chạy, `close()` có thể phải chờ rất lâu, thậm chí vô thời hạn. Vì `close()` không cho owner rời scope trước khi thread con kết thúc, tác vụ con không hợp tác có thể làm tắc toàn bộ luồng gọi.

Khi bắt `InterruptedException` bên trong tác vụ, thường nên truyền ngoại lệ lên để tác vụ kết thúc. Nếu cần xử lý tại chỗ và tiếp tục ném một ngoại lệ khác, hãy cân nhắc khôi phục cờ interrupt bằng `Thread.currentThread().interrupt()` trước khi kết thúc.

## 6. Dùng Joiner khi cần chính sách hoàn tất khác

`open()` mặc định đòi hỏi tất cả tác vụ thành công. Nếu nghiệp vụ cần chính sách khác, có thể mở scope với `StructuredTaskScope.Joiner`.

Ví dụ chỉ cần kết quả thành công đầu tiên:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

String loadFromFastestReplica() throws InterruptedException, ExecutionException {
    try (var scope = StructuredTaskScope.open(
            Joiner.<String>anySuccessfulOrThrow())) {

        scope.fork(() -> readReplica("replica-a"));
        scope.fork(() -> readReplica("replica-b"));

        return scope.join();
    }
}
```

Khi một tác vụ trả kết quả thành công, Joiner có thể hủy các tác vụ còn lại và `join()` trả về kết quả đó. Nếu tất cả tác vụ đều thất bại, `join()` ném `ExecutionException`. Khi `join()` trả về sớm, `close()` vẫn chờ các thread bị interrupt kết thúc trước khi rời khối `try`.

Một số chính sách có sẵn khác trong `Joiner`:

| Joiner | Kết quả của `join()` |
| --- | --- |
| `awaitAllSuccessfulOrThrow()` | Trả `null` khi tất cả thành công; hủy scope và ném `ExecutionException` nếu có tác vụ thất bại |
| `allSuccessfulOrThrow()` | Trả danh sách kết quả cùng kiểu theo thứ tự fork; hủy scope và ném `ExecutionException` nếu có tác vụ thất bại |
| `anySuccessfulOrThrow()` | Trả kết quả của một tác vụ thành công và hủy các tác vụ còn lại; ném `ExecutionException` nếu tất cả thất bại |
| `allUntil(predicate)` | Trả danh sách `Subtask`; hủy scope khi predicate trả về `true` cho một tác vụ đã hoàn tất |

Trong JDK 27, `Joiner<T, R, R_X extends Throwable>` có ba tham số kiểu: `T` là kiểu kết quả của từng tác vụ con, `R` là kiểu kết quả của `join()`, còn `R_X` là kiểu ngoại lệ mà `join()` có thể ném. Thiết kế này cho phép Joiner tùy chỉnh khai báo một ngoại lệ có kiểu cụ thể. Các phương thức factory không nhận hàm chuyển ngoại lệ dùng `ExecutionException` mặc định.

`allSuccessfulOrThrow()` phù hợp khi mọi tác vụ trả cùng một kiểu và muốn lấy danh sách kết quả. `awaitAllSuccessfulOrThrow()` phù hợp khi các tác vụ trả các kiểu khác nhau và chương trình cần giữ từng `Subtask` để đọc kết quả sau join. `allUntil()` hữu ích khi cần quan sát trạng thái của từng subtask và dừng theo một điều kiện riêng; danh sách trả về có thể chứa subtask chưa hoàn tất ở trạng thái `UNAVAILABLE`. JDK 27 không còn `Joiner.awaitAll()` của preview Java 26.

Nếu tự cài đặt `Joiner`, các callback `onComplete()` có thể được gọi đồng thời từ nhiều thread nên phải an toàn luồng. API JDK 27 cũng yêu cầu triển khai `timeout()` để tạo outcome khi scope hết thời gian chờ.

## 7. Cấu hình timeout và thread factory

Mặc định, scope tạo virtual thread không tên cho mỗi tác vụ con và không có timeout. Có thể dùng `open(configOperator)` để giữ Joiner mặc định, hoặc `open(joiner, configOperator)` nếu cần chính sách Joiner riêng. `configOperator` cho phép cấu hình thread factory, tên scope hoặc thời gian chờ.

Ví dụ đặt timeout:

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

void loadWithTimeout() throws InterruptedException {
    try (var scope = StructuredTaskScope.open(
            config -> config.withTimeout(Duration.ofSeconds(5)))) {

        var primary = scope.fork(() -> queryPrimary());
        var replica = scope.fork(() -> queryReplica());

        scope.join();
        process(primary.get(), replica.get());

    } catch (ExecutionException e) {
        if (e.getCause() instanceof StructuredTaskScope.CancelledByTimeoutException) {
            handleTimeout();
        } else {
            throw e;
        }
    }
}
```

Timeout bắt đầu khi scope được mở. Nếu hết thời gian trước hoặc trong lúc `join()` đang chờ, scope bị hủy và các thread đang chạy bị interrupt. Với Joiner mặc định, `join()` ném `ExecutionException` có cause là `StructuredTaskScope.CancelledByTimeoutException`. Nếu tự cài đặt Joiner, phương thức `timeout()` của Joiner quyết định outcome trong trường hợp này; ngoại lệ được ném cần mang `CancelledByTimeoutException` làm cause khi biểu diễn timeout bằng lỗi.

Timeout không thay thế việc viết tác vụ có khả năng phản hồi interrupt; `close()` vẫn phải chờ thread con thực sự kết thúc.

## 8. Kết hợp với Scoped Values

Khi scope được mở, nó ghi nhận các binding `ScopedValue` hiện có trên owner thread. Các tác vụ được fork trong scope kế thừa những binding này. Điều đó giúp truyền request context, tenant hoặc thông tin tracing đến các tác vụ con mà không cần thêm tham số vào mọi callable.

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

String loadConcurrently(String requestId) throws Exception {
    return ScopedValue.where(REQUEST_ID, requestId).call(() -> {
        try (var scope = StructuredTaskScope.open()) {
            var first = scope.fork(() -> readFirstSource(REQUEST_ID.get()));
            var second = scope.fork(() -> readSecondSource(REQUEST_ID.get()));

            scope.join();
            return first.get() + second.get();
        }
    });
}
```

Điểm quan trọng là mở scope bên trong phạm vi `ScopedValue.where(...).call(...)`. Scope chụp binding khi được tạo; khi fork, binding hiện tại phải khớp với binding đã chụp. Nếu mở scope trước rồi thay đổi binding mới trước khi fork, API có thể ném `StructureViolationException`.

Giá trị được chia sẻ qua nhiều thread nên bất biến hoặc mọi truy cập đến nó phải được đồng bộ. `ScopedValue` truyền binding; nó không tự làm cho object được bind trở thành bất biến.

## 9. Các quy tắc cần nhớ khi dùng try-with-resources

| Quy tắc | Ý nghĩa |
| --- | --- |
| Mở scope trong khai báo resource | Bảo đảm `close()` được gọi tự động |
| Chỉ owner thread gọi `fork`, `join`, `close` | Giữ quyền điều phối scope ở một thread |
| Fork trước, join sau | Không được thêm tác vụ sau khi đã join |
| Gọi join sau khi fork | `close()` không thay thế bước lấy outcome |
| Chỉ gọi `Subtask.get()` sau join thành công | Bảo đảm kết quả đã sẵn sàng |
| Tác vụ phải phản hồi interrupt | Giúp scope đóng đúng lúc khi có lỗi hoặc hủy |
| Để close hoàn tất trước khi rời phương thức | Không để tác vụ con chạy vượt vòng đời của tác vụ cha |
| Mở scope trong phạm vi Scoped Value cần kế thừa | Đảm bảo binding được chụp và truyền đúng |

Structured Concurrency phù hợp khi một thao tác nghiệp vụ chia thành các tác vụ con có quan hệ vòng đời rõ ràng, chẳng hạn tải đồng thời nhiều phần của một trang tổng hợp. Với tác vụ độc lập cần chạy lâu hơn thao tác gọi hoặc được lên lịch nền, cần một cơ chế quản lý vòng đời khác; không nên ép chúng vào một scope chỉ để tạo thread.

## 10. Trạng thái API và cách bật Preview

Structured Concurrency đã trải qua nhiều giai đoạn phát triển:

| Phiên bản | JEP | Trạng thái |
| --- | --- | --- |
| Java 19 | JEP 428 | Incubator lần đầu |
| Java 20 | JEP 437 | Incubator lần thứ hai |
| Java 21 | JEP 453 | Preview lần đầu |
| Java 22 | JEP 462 | Preview lần thứ hai |
| Java 23 | JEP 480 | Preview lần thứ ba |
| Java 24 | JEP 499 | Preview lần thứ tư |
| Java 25 | JEP 505 | Preview lần thứ năm |
| Java 26 | JEP 525 | Preview lần thứ sáu |
| Java 27 | JEP 533 | Preview lần thứ bảy; bổ sung kiểu ngoại lệ `R_X` và dùng `ExecutionException` mặc định |
| Java 28 | JEP 543 | Đã tích hợp để trở thành API chính thức; JDK 28 vẫn Early Access tại thời điểm 29-11-2026 |

Trên bản GA mới nhất là JDK 27, API vẫn là Preview. Cần bật preview khi biên dịch và chạy:

```shell
javac --enable-preview --release 27 -d out Main.java
java --enable-preview -cp out Main
```

Preview bị tắt mặc định. Class file phụ thuộc vào preview của một release cụ thể, vì vậy không thể biên dịch bằng preview của JDK 27 rồi kỳ vọng chạy trên một JDK khác mà không có cùng preview đó.

JDK 28 Early Access đã tích hợp JEP 543 để chuẩn hóa Structured Concurrency với API không thay đổi so với JDK 27. Trong JDK 28 EA, có thể biên dịch và chạy mà không bật preview:

```shell
javac --release 28 -d out Main.java
java -cp out Main
```

Tuy nhiên, JDK 28 chưa GA; lịch phát hành hiện dự kiến tháng 3-2027. Với ứng dụng cần bản phát hành chính thức, hãy dùng JDK GA phù hợp với yêu cầu hỗ trợ của dự án. Khi chuyển từ JDK 26 trở xuống, lưu ý các thay đổi đã xuất hiện trong JDK 27: `FailedException` được thay bằng `ExecutionException`, `StructuredTaskScope` và `Joiner` có thêm tham số kiểu `R_X`, `StructuredTaskScope.TimeoutException` được thay bằng `CancelledByTimeoutException` làm cause của outcome lỗi, `Joiner.awaitAll()` không còn, và callback timeout của Joiner là `timeout()` thay cho `onTimeout()`.

Nếu dự án cần API ổn định và không thể bật preview, hãy dùng các API đồng thời đã final như `ExecutorService`, `Future` và virtual threads theo nhu cầu. Không nên đưa `StructuredTaskScope` vào một thư viện công khai hoặc nền tảng sản xuất mà không tính đến rủi ro thay đổi của preview API.

## Tài liệu tham khảo

- [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533) — trạng thái Preview trong Java 27 và các thay đổi về kiểu ngoại lệ.
- [JEP 543: Structured Concurrency](https://openjdk.org/jeps/543) — chuẩn hóa API trong JDK 28, không đổi chữ ký so với bản preview thứ bảy.
- [StructuredTaskScope (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — API hiện hành, `open`, `fork`, `join`, `close`, `ExecutionException`, timeout và quy tắc owner thread.
- [StructuredTaskScope.Joiner (Java SE 27 API)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html) — các chính sách Joiner, kiểu `R_X`, `result()` và `timeout()`.
- [Structured Concurrency — Java 27 Core Libraries Guide](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html) — quy trình sử dụng scope trong try-with-resources, chính sách Joiner và ví dụ thực tế.
- [JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html) — xác nhận JEP 533 là Preview lần thứ bảy.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — lịch GA dự kiến của JDK 28.
- [The `javac` Command (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html) — cách bật preview khi biên dịch.
- [The `java` Command (Java SE 27)](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — cách bật preview khi chạy chương trình.
