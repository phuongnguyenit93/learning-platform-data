# Đồng thời có cấu trúc

## Thực hành với API preview Java 27

**Structured Concurrency vẫn là API preview trong Java 27**, lần preview thứ bảy theo [JEP 533](https://openjdk.org/jeps/533). API này chưa phải tính năng ổn định của Java SE. Bài thực hành dưới đây dùng đúng chữ ký API trong Java SE 27: `StructuredTaskScope<T, R, R_X extends Throwable>`, các factory `open(...)`, `Joiner`, `Subtask` và `Configuration`. Không dùng chữ ký cũ của preview Java 23.

**Cập nhật lộ trình đến ngày 29-11-2026:** JDK 27 là bản GA mới nhất và vẫn yêu cầu bật preview cho Structured Concurrency. [JEP 543](https://openjdk.org/jeps/543) đưa tính năng này thành API ổn định trong JDK 28. Tuy nhiên, JDK 28 hiện mới ở giai đoạn Early Access; bản GA được lên lịch vào tháng 03-2027. Vì vậy, phần thực hành bên dưới khóa theo preview Java 27 như đề bài yêu cầu; khi JDK 28 phát hành GA, hãy chuyển sang API đã hoàn tất và bỏ cờ preview theo tài liệu của bản đó.

Structured concurrency gom các tác vụ con có liên quan vào một scope. Tác vụ cha mở scope, fork các tác vụ con, join để nhận kết quả và đóng scope. Vòng đời các tác vụ con được giới hạn trong khối `try` của scope; khi scope đóng, các tác vụ còn chạy bị hủy và thread cha chờ chúng kết thúc. Cách tổ chức này đặc biệt hữu ích khi một request cần gọi nhiều dịch vụ độc lập rồi tổng hợp kết quả, hoặc khi muốn dừng các tác vụ còn lại ngay khi đã có kết quả phù hợp.

### API cần dùng trong Java 27

Trong Java SE 27, `StructuredTaskScope` là một sealed interface có ba tham số kiểu:

```java
public sealed interface StructuredTaskScope<T, R, R_X extends Throwable>
        extends AutoCloseable
```

- `T`: kiểu kết quả của từng subtask.
- `R`: kiểu kết quả do `join()` trả về, phụ thuộc `Joiner` được chọn.
- `R_X`: kiểu exception mà `join()` có thể ném.

Các thao tác chính:

| API | Vai trò |
|---|---|
| `StructuredTaskScope.open(...)` | Tạo và mở scope bằng policy và cấu hình mong muốn. |
| `scope.fork(Callable)` | Chạy một tác vụ con có trả kết quả; trả về `Subtask<U>`. |
| `scope.fork(Runnable)` | Chạy một tác vụ con không cần kết quả. |
| `scope.join()` | Chờ các tác vụ con theo policy của `Joiner`, rồi trả kết quả hoặc ném exception. |
| `subtask.get()` | Lấy kết quả của subtask đã thành công, chỉ sau khi scope owner đã join. |
| `subtask.exception()` | Lấy exception của subtask đã thất bại, sau khi join. |
| `scope.close()` | Hủy các subtask còn chạy và chờ chúng kết thúc. Thường được gọi tự động bởi try-with-resources. |

`fork`, `join` và `close` chỉ được gọi từ thread đã mở scope (scope owner). Không được fork thêm sau khi đã join. Nếu đã fork mà thoát khỏi khối `try` trước khi gọi `join`, `close()` vẫn đóng scope nhưng sau đó ném `IllegalStateException` để báo việc dùng scope sai quy tắc.

Khi gọi `open()` mặc định, mỗi subtask chạy trong một virtual thread không tên. `join()` chờ tất cả subtask thành công; nếu một subtask thất bại, scope bị hủy và `join()` ném `ExecutionException`. Với `open()` mặc định, kiểu scope tương ứng là `StructuredTaskScope<T, Void, ExecutionException>`.

### Chọn policy bằng `Joiner`

`Joiner` quyết định khi nào scope hoàn tất, khi nào cần hủy các subtask còn lại và giá trị mà `join()` trả về. Java 27 cung cấp các policy thường dùng:

| Joiner | Kết quả của `join()` | Hành vi khi lỗi hoặc hoàn tất |
|---|---|---|
| `awaitAllSuccessfulOrThrow()` | `null` | Chờ tất cả thành công; hủy scope và ném exception nếu có subtask thất bại. Phù hợp khi các subtask trả về các kiểu khác nhau và cần giữ `Subtask` để lấy kết quả. |
| `allSuccessfulOrThrow()` | `List<T>` | Trả về danh sách kết quả theo thứ tự fork khi tất cả thành công; hủy scope nếu một subtask thất bại. Dùng khi các subtask có cùng kiểu kết quả. |
| `anySuccessfulOrThrow()` | `T` | Trả kết quả của subtask thành công đầu tiên; hủy các subtask còn lại. Ném exception nếu tất cả đều thất bại. |
| `allUntil(predicate)` | `List<Subtask<T>>` | Trả về các handle subtask khi tất cả hoàn tất hoặc predicate yêu cầu hủy scope. Các subtask chưa có kết quả có thể ở trạng thái `UNAVAILABLE`. |

Ví dụ mở scope để lấy kết quả đầu tiên từ nhiều bản sao dịch vụ:

```java
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

static String queryFirstAvailable(List<Callable<String>> replicas)
        throws InterruptedException, ExecutionException {
    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<String>anySuccessfulOrThrow())) {
        replicas.forEach(scope::fork);
        return scope.join();
    }
}
```

Khi một replica trả kết quả thành công, `join()` trả kết quả đó và policy hủy các subtask còn lại. Kết quả đến từ subtask hoàn tất thành công đầu tiên, không nhất thiết là replica đứng đầu danh sách. Nếu mọi replica đều thất bại, `join()` ném `ExecutionException` với nguyên nhân là lỗi của một subtask.

### Thực hành: tổng hợp dashboard từ hai dịch vụ

Một trang dashboard cần hồ sơ người dùng và số đơn hàng đang mở. Hai truy vấn độc lập, vì vậy có thể chạy đồng thời. Chúng trả về hai kiểu dữ liệu khác nhau; dùng `awaitAllSuccessfulOrThrow()` mặc định của `open(configOperator)` để giữ hai `Subtask` rồi đọc kết quả sau `join()`.

Ví dụ hoàn chỉnh dưới đây cũng đặt tên scope để quan sát và giới hạn thời gian xử lý bằng timeout hai giây:

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Subtask;

record UserProfile(String id, String displayName) { }
record OrderSummary(int openOrders) { }
record Dashboard(UserProfile profile, OrderSummary orders) { }

public class DashboardPractice {

    static UserProfile fetchProfile(String userId) throws InterruptedException {
        // Thay bằng lời gọi đến dịch vụ hồ sơ trong ứng dụng thật.
        Thread.sleep(300);
        return new UserProfile(userId, "Linh");
    }

    static OrderSummary fetchOrderSummary(String userId) throws InterruptedException {
        // Thay bằng lời gọi đến dịch vụ đơn hàng trong ứng dụng thật.
        Thread.sleep(500);
        return new OrderSummary(3);
    }

    static Dashboard loadDashboard(String userId)
            throws InterruptedException, ExecutionException {

        try (var scope = StructuredTaskScope.<Object>open(
                config -> config
                    .withName("dashboard-" + userId)
                    .withTimeout(Duration.ofSeconds(2)))) {

            Subtask<UserProfile> profileTask =
                scope.fork(() -> fetchProfile(userId));

            Subtask<OrderSummary> ordersTask =
                scope.fork(() -> fetchOrderSummary(userId));

            // Chờ cả hai subtask thành công; lỗi ở một subtask sẽ hủy subtask còn lại.
            scope.join();

            // Chỉ đọc kết quả sau khi join và khi cả hai subtask đã thành công.
            return new Dashboard(profileTask.get(), ordersTask.get());
        }
    }

    public static void main(String[] args) {
        try {
            System.out.println(loadDashboard("user-42"));
        } catch (InterruptedException e) {
            // Giữ lại trạng thái interrupt để tầng gọi phía trên xử lý.
            Thread.currentThread().interrupt();
            System.err.println("Yêu cầu dashboard bị ngắt");
        } catch (ExecutionException e) {
            if (e.getCause() instanceof StructuredTaskScope.CancelledByTimeoutException) {
                System.err.println("Hết thời gian tải dashboard");
            } else {
                System.err.println("Một subtask thất bại: " + e.getCause());
            }
        }
    }
}
```

Kết quả khi cả hai lời gọi hoàn tất trong thời hạn:

```text
Dashboard[profile=UserProfile[id=user-42, displayName=Linh], orders=OrderSummary[openOrders=3]]
```

Ở ví dụ này, `StructuredTaskScope.<Object>open(...)` cho phép scope fork các subtask có kiểu kết quả khác nhau. Kiểu `Object` chỉ là giới hạn chung của kết quả subtask; từng biến `profileTask` và `ordersTask` vẫn giữ kiểu cụ thể `UserProfile` và `OrderSummary`. `join()` mặc định trả `null` nếu cả hai thành công, nên chương trình lấy dữ liệu qua `Subtask.get()` sau khi join.

`open(UnaryOperator<Configuration>)` là overload có từ Java 27. `withName(...)` đặt tên scope phục vụ giám sát; `withTimeout(...)` đặt thời hạn tính từ lúc mở scope. Nếu timeout hết trước hoặc trong lúc `join()` chờ, scope bị hủy và `join()` ném `ExecutionException` có `StructuredTaskScope.CancelledByTimeoutException` làm cause.

### Thực hành policy `allSuccessfulOrThrow()`

Nếu nhiều tác vụ cùng trả một kiểu, có thể để `Joiner` thu thập kết quả thay vì giữ từng handle `Subtask`:

```java
import java.util.Collection;
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

static <T> List<T> invokeAll(Collection<Callable<T>> tasks)
        throws InterruptedException, ExecutionException {
    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<T>allSuccessfulOrThrow())) {
        tasks.forEach(scope::fork);
        return scope.join();
    }
}
```

Danh sách kết quả giữ thứ tự các lời gọi `fork`, không phải thứ tự các subtask hoàn tất. Nếu bất kỳ subtask nào thất bại, scope hủy các subtask còn lại và `join()` ném `ExecutionException`.

### Cấu hình scope và quan sát

Java 27 cung cấp `StructuredTaskScope.Configuration` với ba tùy chọn:

- `withName(String)`: đặt tên scope để hỗ trợ giám sát và phân tích thread dump.
- `withTimeout(Duration)`: đặt thời hạn cho scope; hết thời gian sẽ kích hoạt cancellation.
- `withThreadFactory(ThreadFactory)`: chọn cách tạo thread cho subtask. Mặc định là virtual thread không tên; có thể cung cấp factory tạo virtual thread có tên.

Ví dụ đặt tên cho các virtual thread:

```java
var factory = Thread.ofVirtual().name("dashboard-task-", 0).factory();

try (var scope = StructuredTaskScope.<Object>open(
        config -> config
            .withName("dashboard")
            .withThreadFactory(factory))) {
    // fork, join và xử lý kết quả như ví dụ trước
}
```

Tên scope và tên thread giúp nhận diện nhóm công việc khi xem thread dump bằng `jcmd`. Một subtask cũng có thể mở scope riêng, tạo thành cây scope lồng nhau; khi scope cha đóng, toàn bộ các scope con phải hoàn tất theo thứ tự cấu trúc.

### Xử lý lỗi, cancellation và interruption

Structured concurrency làm cho lỗi và cancellation của các tác vụ cùng một đơn vị công việc dễ quản lý hơn:

1. Với policy `awaitAllSuccessfulOrThrow()` hoặc `allSuccessfulOrThrow()`, lỗi đầu tiên làm scope bị hủy; các subtask chưa hoàn tất nhận interrupt.
2. Khi thread owner bị interrupt trong lúc `join()`, `join()` ném `InterruptedException`. Khối try-with-resources sau đó đóng scope, hủy các subtask còn lại và chờ chúng kết thúc.
3. `close()` luôn chờ thread chạy subtask kết thúc, kể cả khi `join()` ném exception. Nếu subtask bỏ qua interrupt hoặc bị chặn trong API không hỗ trợ interrupt, thao tác đóng scope có thể chờ rất lâu.
4. Vì vậy, tác vụ con cần phản hồi interruption: không nuốt `InterruptedException`; nếu bắt exception để dọn dẹp thì khôi phục cờ interrupt bằng `Thread.currentThread().interrupt()` hoặc truyền exception lên. Với lời gọi mạng hay I/O, nên cấu hình timeout ở client bên cạnh timeout của scope.
5. Không gọi `Subtask.get()` trước `join()`. Chỉ đọc `get()` khi trạng thái subtask là `SUCCESS`; chỉ đọc `exception()` khi trạng thái là `FAILED`. `UNAVAILABLE` có nghĩa là subtask chưa có kết quả hoặc đã bị hủy trước khi hoàn tất.

Nếu tự triển khai `Joiner`, cần nhớ `onComplete(Subtask)` có thể được gọi đồng thời từ nhiều thread. Joiner tùy biến phải thread-safe và nên được tạo mới cho từng scope; không chia sẻ một Joiner mutable giữa nhiều scope. Phương thức `timeout()` của Joiner được gọi khi scope đã cấu hình timeout và timeout xảy ra trong lúc join.

### Khác biệt API cần nhớ khi chuyển từ tài liệu Java 23

Structured Concurrency đã trải qua nhiều lần preview và API thay đổi đáng kể. Java 23 dùng JEP 480 (preview lần thứ ba); từ Java 25, JEP 505 giới thiệu thiết kế dựa trên `Joiner` và factory `open(...)`. Java 27 tiếp tục cập nhật API, vì vậy không lấy ví dụ cũ rồi thay mỗi cờ compiler.

| Nội dung | API preview cũ trong tài liệu Java 23 | API preview Java 27 |
|---|---|---|
| Tạo scope | Các lớp con như `ShutdownOnFailure` hoặc `ShutdownOnSuccess` | Gọi `StructuredTaskScope.open(...)` và chọn `Joiner` |
| Chính sách lỗi | Các phương thức như `throwIfFailed(...)` | Policy do `Joiner` định nghĩa; đọc kết quả qua `join()` |
| Kiểu scope | Chữ ký lớp/API cũ | `StructuredTaskScope<T, R, R_X extends Throwable>` |
| Cấu hình | Cách cấu hình của preview cũ | `Configuration` với `withName`, `withTimeout`, `withThreadFactory` |
| Timeout | Không dùng chữ ký timeout cũ | `open(configOperator)` và `CancelledByTimeoutException` trong Java 27 |

Trong mã nhắm đến JDK 27, không dùng `new StructuredTaskScope.ShutdownOnFailure()`, `ShutdownOnSuccess` hay `throwIfFailed(...)`. Hãy kiểm tra Javadoc của đúng bản JDK mục tiêu vì các preview có thể đổi chữ ký, policy và exception giữa các phiên bản.

### Lịch sử preview

| JDK | JEP | Trạng thái |
|---|---|---|
| Java 21 | [JEP 453](https://openjdk.org/jeps/453) | Preview lần đầu. |
| Java 22 | [JEP 462](https://openjdk.org/jeps/462) | Preview lần thứ hai. |
| Java 23 | [JEP 480](https://openjdk.org/jeps/480) | Preview lần thứ ba. |
| Java 24 | [JEP 499](https://openjdk.org/jeps/499) | Preview lần thứ tư. |
| Java 25 | [JEP 505](https://openjdk.org/jeps/505) | Preview lần thứ năm; API được thiết kế lại theo mô hình `Joiner`. |
| Java 26 | [JEP 525](https://openjdk.org/jeps/525) | Preview lần thứ sáu. |
| Java 27 | [JEP 533](https://openjdk.org/jeps/533) | Preview lần thứ bảy; API hiện hành vẫn chưa ổn định. |
| Java 28 (Early Access) | [JEP 543](https://openjdk.org/jeps/543) | Hoàn tất Structured Concurrency thành API ổn định. Tại ngày 29-11-2026, JDK 28 chưa phát hành GA. |

### Biên dịch và chạy trên JDK 27

Structured Concurrency trong Java 27 là preview API nên cần bật preview ở cả compiler và runtime. Dùng `javac` và `java` thuộc cùng JDK 27:

```bash
javac --enable-preview --release 27 -d out DashboardPractice.java
java --enable-preview -cp out DashboardPractice
```

Không bật preview cho JDK khác rồi kỳ vọng chạy được mã preview Java 27. Preview chỉ được đảm bảo trong đúng phiên bản JDK đã định nghĩa nó; mã có thể cần sửa khi nâng cấp JDK hoặc khi API trở thành tính năng ổn định.

### Bài tập tự thực hành

1. Thay hai hàm giả lập `fetchProfile` và `fetchOrderSummary` bằng hai lời gọi dịch vụ độc lập; giữ kiểu kết quả khác nhau.
2. Giảm timeout xuống 100 mili giây để quan sát `CancelledByTimeoutException` trong cause của `ExecutionException`.
3. Làm cho một subtask ném `IOException`; quan sát scope hủy subtask còn lại và xử lý nguyên nhân qua `ExecutionException.getCause()`.
4. Tạo ba tác vụ tìm kiếm cùng trả `String`, dùng `Joiner.anySuccessfulOrThrow()` để lấy kết quả thành công đầu tiên.
5. Thử một tác vụ con bị interrupt trong lúc `Thread.sleep`; xác nhận scope đóng sau khi các thread con đã kết thúc.

### Khi nào nên áp dụng?

- Dùng Structured Concurrency khi một thao tác nghiệp vụ chia thành nhiều subtask có vòng đời gắn với nhau, chẳng hạn gọi nhiều dịch vụ để tạo một response.
- Dùng `Joiner` để diễn đạt rõ policy: cần tất cả kết quả, chỉ cần kết quả thành công đầu tiên, hoặc dừng khi đạt điều kiện.
- Dùng virtual threads mặc định cho các subtask chặn I/O; không cần tự tạo thread pool chỉ để chạy các lời gọi đồng thời nhỏ.
- Giữ timeout ở cả scope và các client mạng; scope timeout yêu cầu subtask phản hồi interrupt để đóng scope kịp thời.
- Với JDK 27, API vẫn là preview lần thứ bảy; chỉ dùng khi dự án chấp nhận khóa JDK và cập nhật mã theo thay đổi preview. JEP 543 đã hoàn tất tính năng cho JDK 28, nhưng tại ngày 29-11-2026 JDK 28 vẫn là Early Access. Với thư viện hoặc ứng dụng cần tương thích dài hạn, ưu tiên API đồng thời ổn định trên JDK GA mà dự án đang hỗ trợ; chuyển sang Structured Concurrency sau khi JDK 28 GA và kiểm tra lại API cuối cùng.

### Tài liệu tham khảo chính thức

- [Structured Concurrency — Java SE 27 Core Libraries Guide](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html)
- [StructuredTaskScope — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html)
- [StructuredTaskScope.Joiner — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html)
- [StructuredTaskScope.Subtask — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html)
- [StructuredTaskScope.Configuration — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Configuration.html)
- [Preview Features — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html)
- [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533)
- [JEP 543: Structured Concurrency](https://openjdk.org/jeps/543)
- [JEP 525: Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525)
- [JEP 505: Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505)
- [JEP 480: Structured Concurrency (Third Preview)](https://openjdk.org/jeps/480)
