# `ShutdownOnSuccess` và cách lấy kết quả thành công đầu tiên

> **Chương:** Structured Concurrency  
> **Module:** `JAVA_VERSION_JAVA24` — khảo sát các khả năng Java 24 có giá trị khi phát triển trên JDK mới, phân biệt API chuẩn với preview, kiểm thử đúng đắn và lựa chọn hướng nâng cấp.  
> **Mốc cập nhật:** 29/11/2026. `StructuredTaskScope.ShutdownOnSuccess` thuộc **Structured Concurrency (Fourth Preview) của JDK 24**, nhưng **không còn là API để viết mã mới** trên JDK 25–27. Kể từ JDK 25, Java chuyển sang mô hình `StructuredTaskScope.open(Joiner...)`. Trên **JDK 27**, chính sách tương ứng là **`Joiner.anySuccessfulOrThrow()`** thuộc **Seventh Preview, JEP 533**. Phần thực hành mới của bài ưu tiên API JDK 27 và có ghi rõ yêu cầu `--enable-preview`.

## 1. Tình huống: có nhiều nguồn, chỉ cần một kết quả hợp lệ

Giả sử dịch vụ nhận truy vấn và có thể đọc dữ liệu từ nhiều bản sao độc lập. Mỗi bản sao có độ trễ và nguy cơ thất bại riêng. Nếu **bất kỳ bản sao nào cung cấp kết quả hợp lệ** thì có thể trả về ngay, không cần đợi tất cả:

- Nguồn A phản hồi lỗi nhanh.
- Nguồn B hoàn tất thành công sau đó.
- Nguồn C vẫn đang thực hiện I/O; kết quả của C không còn cần thiết.

Chính sách **first successful result** có ba mục tiêu: tiếp tục chờ khi **một task thất bại**, chấp nhận **task đầu tiên hoàn tất thành công**, và yêu cầu hủy các task còn lại. Trong Java 24, `ShutdownOnSuccess` thể hiện chính sách này; trong các vòng preview mới, một `Joiner` phụ trách chính sách.

```mermaid
flowchart TD
    R["Request: tìm một kết quả khả dụng"] --> S["StructuredTaskScope (một scope)"]
    S --> A["Subtask A: lỗi"]
    S --> B["Subtask B: thành công"]
    S --> C["Subtask C: còn xử lý"]
    A --> W["Tiếp tục chờ kết quả thành công"]
    B --> J["Joiner ghi nhận thành công"]
    J --> X["Cancel / interrupt C"]
    X --> CL["close(): chờ task của scope kết thúc"]
    CL --> OUT["Trả giá trị của B"]
```

**Điểm dễ nhầm:** “Thành công đầu tiên” không phải “hoàn tất đầu tiên”. Nếu A là task đầu tiên kết thúc **nhưng ném exception**, chính sách chưa được thỏa mãn và tiếp tục chờ B/C. “Thành công” ở đây có nghĩa **Callable hoàn tất bình thường**. Một phản hồi HTTP 500 được trả về dưới dạng đối tượng bình thường vẫn được coi là task thành công **nếu code không đánh dấu nó là thất bại**.

## 2. Vòng đời API: Java 24, 25, 26 và 27 không dùng cùng một cú pháp

Structured Concurrency vẫn là **preview API** đến Java 27, không có bảo đảm ổn định chữ ký giữa các vòng preview. Vì vậy, code đúng ở JDK 24 có thể không biên dịch trên JDK 25+, và code dùng API JDK 25/26 có thể cần sửa khi chuyển sang 27.

| JDK | JEP / trạng thái | Cách lấy kết quả thành công đầu tiên | Điều quan trọng |
|---|---|---|---|
| **24** | [JEP 499](https://openjdk.org/jeps/499) — **Fourth Preview** | `new StructuredTaskScope.ShutdownOnSuccess<T>()` → `fork(...)` → `join()` → `result()` | Scope là class có subclass chính sách; kết quả đọc bằng lời gọi **riêng** `result()`. |
| **25** | [JEP 505](https://openjdk.org/jeps/505) — **Fifth Preview** | `StructuredTaskScope.open(Joiner.<T>anySuccessfulResultOrThrow())` → `fork(...)` → `join()` | API chuyển sang scope interface và Joiner; `join()` trả kết quả. Tên factory chứa **Result**. Khi thất bại có `StructuredTaskScope.FailedException`. |
| **26** | [JEP 525](https://openjdk.org/jeps/525) — **Sixth Preview** | `StructuredTaskScope.open(Joiner.<T>anySuccessfulOrThrow())` → `join()` | Tên factory bỏ từ **Result**. `join()` thất bại thường bọc trong `StructuredTaskScope.FailedException`. |
| **27** | [JEP 533](https://openjdk.org/jeps/533) — **Seventh Preview** | `StructuredTaskScope.open(Joiner.<T>anySuccessfulOrThrow())` → `join()` | Scope thêm tham số kiểu exception, `join()` có thể ném **`ExecutionException`**; hỗ trợ Joiner overload để chọn loại exception. Vẫn **preview**. |

**Không sao chép tên factory qua các phiên bản.** Đặc biệt, `ShutdownOnSuccess` là khái niệm lịch sử cần hiểu để nâng cấp Java 24, **không phải lớp nên dùng trên JDK 27**. Tương tự, câu lệnh `Joiner.anySuccessfulResultOrThrow()` của Java 25 không phải tên factory hiện hành của JDK 27.

Các thay đổi trên thuộc **API thư viện preview**. Virtual threads (JDK 21+, JEP 444) đã chuẩn, nhưng việc chạy mỗi subtask trên virtual thread **không tự làm StructuredTaskScope thành API chuẩn**.

## 3. Cách `ShutdownOnSuccess` hoạt động trong JDK 24

Đây là **đoạn mã lịch sử chỉ dành cho đúng JDK 24**; nó được đưa vào để nhận diện/chuyển đổi hệ thống Java 24 cũ, không phải mẫu khuyến nghị cho sản phẩm mới.

File `LegacyShutdownOnSuccess24.java`:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

public final class LegacyShutdownOnSuccess24 {
    static String fetch(String source) throws InterruptedException {
        if (source.equals("A")) {
            throw new IllegalStateException("A không khả dụng");
        }
        Thread.sleep(100);
        return "Kết quả từ " + source;
    }

    static String firstSuccess()
            throws InterruptedException, ExecutionException {
        try (var scope =
                     new StructuredTaskScope.ShutdownOnSuccess<String>()) {
            scope.fork(() -> fetch("A"));
            scope.fork(() -> fetch("B"));
            scope.fork(() -> fetch("C"));

            scope.join();
            return scope.result();
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(firstSuccess());
    }
}
```

Trong mô hình JDK 24:

1. `ShutdownOnSuccess<String>` mở scope, mặc định tạo **virtual thread** cho từng subtask.
2. `fork(...)` tạo những subtask cùng loại kết quả `String`.
3. `join()` dừng chờ khi một subtask thành công **hoặc tất cả subtasks đã hoàn tất**; không phải chỉ khi mọi subtask thành công.
4. `result()` trả kết quả thành công đã ghi nhận. Nếu tất cả subtasks **thất bại**, phương thức ném `ExecutionException` với nguyên nhân từ **một trong** các thất bại; không hứa chứa đủ mọi lỗi.
5. Khi có thành công, scope được **shutdown**: các luồng chưa hoàn tất bị gửi tín hiệu ngắt, và owner thread có thể thoát khỏi `join()`. Tuy nhiên `close()` trong `try-with-resources` vẫn chờ các subtask thực sự kết thúc.

Chạy bài thực hành này **bằng JDK 24**:

```bash
# Chỉ với javac và java thuộc JDK 24
javac --enable-preview --release 24 LegacyShutdownOnSuccess24.java
java --enable-preview LegacyShutdownOnSuccess24
```

Vì B và C đều có thể thành công sau một thời gian ngắn, tên nguồn được chọn **không cố định**; kết quả là của subtask thành công được ghi nhận trước trong lần chạy đó. Không lấy log có thứ tự nhất định làm bằng chứng về thứ tự scheduling. Không dùng `--enable-preview --release 24` trên `javac` JDK 27 để kích hoạt “preview cũ”: cờ preview chỉ được hỗ trợ với **release của compiler đang chạy**.

## 4. Mẫu hiện hành trên JDK 27: `Joiner.anySuccessfulOrThrow()`

Java 27 định nghĩa `StructuredTaskScope<T, R, R_X extends Throwable>` là interface preview. `Joiner.anySuccessfulOrThrow()` chọn kết quả từ **bất kỳ subtask thành công nào** và hủy scope ngay khi có một subtask thành công. `join()` trả trực tiếp `T` hoặc ném `ExecutionException` nếu tất cả thất bại.

File `FirstSuccess27.java` — ví dụ hoàn chỉnh **dành cho JDK 27**:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public final class FirstSuccess27 {
    static String failedReplica() {
        throw new IllegalStateException("Replica A lỗi");
    }

    static String successfulReplica() throws InterruptedException {
        Thread.sleep(80);
        return "Replica B: dữ liệu hợp lệ";
    }

    static String slowReplica() throws InterruptedException {
        // Thread.sleep phản ứng với interrupt khi scope bị cancel.
        Thread.sleep(5_000);
        return "Replica C: kết quả chậm";
    }

    static String firstSuccess()
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>anySuccessfulOrThrow())) {
            scope.fork(FirstSuccess27::failedReplica);
            scope.fork(FirstSuccess27::successfulReplica);
            scope.fork(FirstSuccess27::slowReplica);

            return scope.join();
        } // close() đợi các subtask còn chạy kết thúc.
    }

    public static void main(String[] args) throws Exception {
        System.out.println(firstSuccess());
    }
}
```

Kết quả kỳ vọng khi runtime hoạt động bình thường:

```text
Replica B: dữ liệu hợp lệ
```

Ở ví dụ này chỉ B trả về thành công trước khi C hết thời gian sleep, nên giá trị chọn là của B. A ném exception trước nhưng **không** khiến scope dừng. Khi B thành công, Joiner yêu cầu cancel C; nếu C đang `sleep` thì nó nhận `InterruptedException` và kết thúc. Nếu C chưa được khởi chạy do scope bị cancel rất sớm, nó cũng không có kết quả cần chờ.

**Các bước chính:**

- `StructuredTaskScope.open(Joiner.<String>anySuccessfulOrThrow())` chọn chính sách **any-success**, không cần tạo subclass `ShutdownOnSuccess`.
- `scope.fork(...)` tạo các subtask; mặc định dùng virtual threads. Các công việc có thể chạy đồng thời và không có thứ tự hoàn tất cố định.
- `scope.join()` trả kết quả ngay khi có thành công, nếu không phải chờ **tất cả** các subtask thất bại mới ném `ExecutionException`.
- `try-with-resources` đóng scope trên mọi đường đi, nhưng **đóng không có nghĩa chỉ gửi interrupt rồi bỏ mặc task**: nó chờ các luồng của scope kết thúc thật.

### 4.1. Cách biên dịch và chạy trên JDK 27

```bash
java --version
javac --version
javac --enable-preview --release 27 -Xlint:preview FirstSuccess27.java
java --enable-preview FirstSuccess27
```

Điều kiện: cả `java` và `javac` thực tế phải thuộc **JDK 27**, không chỉ cài JDK 27 ở đâu đó trong máy. `-Xlint:preview` giúp hiển thị những chỗ dùng preview, **không thay thế** `--enable-preview`. Mã dùng API preview có thể cần biên dịch lại và điều chỉnh source khi nâng sang JDK mới; không dùng class file preview một release với JVM của release khác.

## 5. Một thành công, một thất bại hoặc không task nào: bảng ngữ nghĩa

| Tình huống | Kết quả trên JDK 24 với `ShutdownOnSuccess` | Kết quả trên JDK 27 với `Joiner.anySuccessfulOrThrow()` |
|---|---|---|
| A thành công, B còn chạy | `join()` dừng; `result()` trả A. Scope shutdown B. | `join()` trả A; Joiner cancel B. |
| A thất bại, B tiếp tục và thành công | Vẫn đợi B; `result()` trả B. | Vẫn đợi B; `join()` trả B. |
| A và B đều thất bại | `result()` ném `ExecutionException` sau `join()`. | `join()` ném `ExecutionException`. |
| Không có subtask nào | `result()` báo trạng thái không có kết quả; không nên xây logic dựa vào trường hợp rỗng. | `join()` ném `ExecutionException` với `NoSuchElementException` là cause. |
| Một subtask thành công với giá trị `null` | Callable hoàn tất bình thường vẫn được coi là thành công. | Tương tự, kết quả `null` vẫn có thể được coi là thành công; nếu nghiệp vụ yêu cầu khác `null`, phải validate trong subtask. |
| Một subtask không đáp ứng `interrupt` | `close()` có thể đợi lâu dù `join()` đã có kết quả. | **Vẫn vậy**; cấu trúc scope không biến hủy task thành cưỡng bức dừng. |
| Owner thread bị interrupt khi chờ | `join()` có thể ném `InterruptedException`; scope vẫn phải đóng. | `join()` có thể ném `InterruptedException`; `try-with-resources` tiếp tục đóng scope. |

**Không được suy ra “first-success” là “first acceptable business response”.** Trong bài toán hai dịch vụ HTTP, muốn bỏ qua response rỗng, status 500, checksum sai hoặc quá hạn dữ liệu, cần **tạo failure** từ chúng ở *bên trong callable* thay vì trả một giá trị không hợp lệ như kết quả thành công.

## 6. Kiểm soát điều kiện thành công theo nghiệp vụ

Mặc định policy chỉ nhìn thấy kết quả **thành công/thất bại của task** chứ không hiểu mã trạng thái HTTP, độ tin cậy hay phiên bản dữ liệu. Cách làm đúng là định nghĩa một **hợp đồng hợp lệ** cho mỗi subtask:

```java
// Các kiểu/method minh họa độc lập, không phải một ví dụ file hoàn chỉnh.
record Candidate(String source, String payload, boolean verified) {}

static Candidate requireUsable(Candidate candidate) {
    if (candidate == null
            || !candidate.verified()
            || candidate.payload() == null
            || candidate.payload().isBlank()) {
        throw new IllegalArgumentException("Kết quả không đạt yêu cầu");
    }
    return candidate;
}
```

Sau đó tạo subtask:

```java
scope.fork(() -> requireUsable(fetchFrom("primary")));
scope.fork(() -> requireUsable(fetchFrom("replica")));
```

Hai dòng này minh họa việc **bọc** hàm lấy dữ liệu `fetchFrom` trong logic validation; chúng cần được đặt trong một scope đã khai báo kiểu `Candidate` và một hàm `fetchFrom` do ứng dụng cung cấp. Một bản sao trả dữ liệu sai sẽ ném exception và **không thể thắng** cuộc đua chỉ vì phản hồi nhanh.

Phân biệt hai chính sách:

| Chính sách | Câu hỏi | Cách phù hợp |
|---|---|---|
| **First completed** | Ai kết thúc sớm nhất, bất kể thành công hay lỗi? | Ví dụ `CompletableFuture.anyOf`; có thể hoàn tất **exceptionally** nếu future đầu tiên thất bại. |
| **First successful** | Ai là người đầu tiên cung cấp **một kết quả được callable coi là thành công**? | `ShutdownOnSuccess` trong JDK 24 (lịch sử), `Joiner.anySuccessfulOrThrow()` trong JDK 26–27, hoặc `ExecutorService.invokeAny` nếu không muốn preview. |
| **All successful** | Có cần kết quả của **mọi** subtask không? | Chọn chính sách all-successful/await-all tương ứng; không dùng any-success. |

Trong giao dịch tài chính, cập nhật nhiều kho hoặc bất kỳ thao tác nào có side effect không dễ đảo ngược, **không nên đua nhiều lệnh ghi** chỉ để lấy phản hồi nhanh. Cancel không hủy ngược những giao dịch đã commit.

## 7. Khi mọi subtask đều thất bại: ném lỗi nào?

Trên JDK 27, `Joiner.anySuccessfulOrThrow()` không bỏ cuộc sau **lỗi đầu tiên**. Nó chỉ ném `ExecutionException` khi **không có kết quả thành công** sau khi các task có thể chạy hoàn tất hoặc khi xảy ra tình huống khác như timeout.

File `AllFailed27.java`:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public final class AllFailed27 {
    public static void main(String[] args) throws InterruptedException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>anySuccessfulOrThrow())) {
            scope.fork(() -> {
                throw new IllegalStateException("A mất kết nối");
            });
            scope.fork(() -> {
                throw new IllegalArgumentException("B trả sai dữ liệu");
            });

            System.out.println(scope.join()); // Không chạy thành công.
        } catch (ExecutionException failure) {
            System.err.println("Không nguồn nào thành công");
            System.err.println("Một nguyên nhân: " + failure.getCause());
        }
    }
}
```

Đây là ví dụ giải thích **cấu trúc exception**, không ấn định một cause cụ thể: nếu cả A và B thất bại, Joiner có thể chọn **một trong các lỗi** làm cause. Không dựa vào thứ tự thông báo lỗi để suy ra nguồn nào hỏng trước trong mọi lần chạy.

Lưu ý triển khai:

- Khi muốn lưu **tất cả** nguyên nhân thất bại, không đủ để chỉ đọc `ExecutionException.getCause()`; phải tự thiết kế cách thu thập có giới hạn, logging/telemetry hoặc một Joiner tùy chỉnh. Với Joiner tùy chỉnh trên JDK 27, đọc chính xác Javadoc về thread-safety và các callback `onComplete`.
- Khi muốn chuyển thành exception miền nghiệp vụ, JDK 27 hỗ trợ `Joiner.<T, X>anySuccessfulOrThrow(Function<Throwable, X>)`; factory có tham số nhận nguyên nhân và sinh exception kiểu tùy chọn, chẳng hạn `CompletionException::new`. Không nuốt mất `cause` trong mapper.
- Đối với request có danh sách candidate rỗng, nên **validate đầu vào trước khi tạo scope** và trả thông báo nghiệp vụ rõ ràng; JDK 27 mặc định ném `ExecutionException` chứa `NoSuchElementException` khi không có subtask nào.

## 8. Timeout và hủy: điều kiện kết thúc phải được kiểm soát

Chờ “cho đến khi có một thành công” có thể treo rất lâu nếu mọi nguồn chậm hoặc không kết thúc. **Đặt timeout là yêu cầu vận hành quan trọng**, không phải một tối ưu phụ.

### 8.1. Ví dụ timeout trên JDK 27

File `TimedFirstSuccess27.java`:

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public final class TimedFirstSuccess27 {
    static String slow(String source) throws InterruptedException {
        Thread.sleep(5_000);
        return source;
    }

    static String query() throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>anySuccessfulOrThrow(),
                configuration ->
                        configuration.withTimeout(Duration.ofMillis(250)))) {
            scope.fork(() -> slow("A"));
            scope.fork(() -> slow("B"));
            return scope.join();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        try {
            System.out.println(query());
        } catch (ExecutionException failure) {
            if (failure.getCause()
                    instanceof StructuredTaskScope.CancelledByTimeoutException) {
                System.err.println("Hết thời gian chờ");
            } else {
                System.err.println("Không có thành công: " + failure.getCause());
            }
        }
    }
}
```

**Trong JDK 27:** `withTimeout(Duration)` bắt đầu đếm từ khi **scope được mở**, không phải từ lúc gọi `join()`. Khi timeout hết trước khi có thành công, scope bị cancel và policy mặc định `anySuccessfulOrThrow()` làm `join()` ném `ExecutionException` với cause `CancelledByTimeoutException`. Hai task trên đang chờ bằng `Thread.sleep` nên phản ứng với interrupt và scope có thể đóng sớm.

Không dùng biến thể `joinUntil(Instant)` của JDK 24 như cú pháp chính trên JDK 27. Hãy dùng các overload `StructuredTaskScope.open(Joiner, configuration)` và `withTimeout` của **đúng bản API preview** đang chạy.

### 8.2. Những gì cancellation **không** bảo đảm

| Điều được mong đợi | Điều API thực sự có thể bảo đảm |
|---|---|
| Joiner cancel scope khi có thành công. | Gửi yêu cầu hủy/interrupt các subtask chưa hoàn tất, ngăn khởi chạy thêm task khi scope đã bị cancel. |
| `join()` có thể trả kết quả trước khi tất cả task kết thúc. | Chính sách có thể short-circuit để owner có được outcome, nhưng **`close()` vẫn chờ tất cả luồng subtask kết thúc**. |
| Một subtask bị cancel “chắc chắn không làm gì thêm”. | **Sai.** Interrupt là cơ chế hợp tác; task có thể không phản ứng hoặc đã thực hiện side effect trước đó. |
| Timeout 250ms đồng nghĩa toàn bộ method kết thúc trong 250ms. | **Sai.** Deadline chọn lúc scope bị cancel; thời gian thực tế gồm setup, scheduling, cleanup và thời gian chờ `close()`. |
| Lệnh HTTP đã gửi có thể được hoàn tác. | **Không tự động.** Network request, ghi DB, external APIs cần timeout/cancel/rollback hoặc idempotency riêng. |

Nếu một task bỏ qua interrupt và block vô hạn ở I/O không thể hủy, `close()` có thể chờ vô thời hạn dù `join()` đã chọn được một kết quả. Khi tích hợp HTTP client hoặc JDBC driver, phải kiểm tra khả năng ngắt/timeout của **chính thư viện I/O**, thay vì chỉ dựa vào cờ timeout của scope.

## 9. Viết subtask thân thiện với interruption

Đoạn dưới minh họa một task hợp tác hủy khi chờ:

```java
static String interruptibleWork() throws InterruptedException {
    try {
        while (true) {
            // Mô phỏng I/O hoặc bước xử lý có điểm kiểm tra ngắt.
            Thread.sleep(200);
        }
    } finally {
        // Đóng tài nguyên được sở hữu, ghi metric nếu cần.
        // Không nuốt InterruptedException để tiếp tục chạy vô hạn.
    }
}
```

Trong code thực tế:

1. **Cho `InterruptedException` lan truyền** nếu callable cho phép; không dùng `catch (InterruptedException ignored) { }` để tiếp tục vòng lặp vô tận.
2. Nếu buộc chuyển interruption thành ngoại lệ unchecked hoặc ghi log, gọi `Thread.currentThread().interrupt()` để khôi phục trạng thái interrupt theo chính sách của tầng trên.
3. Dùng `try-with-resources` cho connection/stream/response; cleanup phải nhanh, hữu hạn và không tự tạo deadlock.
4. Đặt timeout riêng cho DNS, connect, read, RPC và thao tác lưu trữ. Một scope timeout không thay thế các timeout thấp hơn.
5. Giới hạn nguồn/subtask được fork để tránh tạo hàng nghìn request đồng thời. Virtual threads tiết kiệm chi phí chờ, **không loại bỏ giới hạn kết nối, rate limit hay memory**.

**Thiết kế hedged request:** chỉ nên tạo nhiều bản sao truy vấn khi chúng là read-only hoặc idempotent, backend có quyền nhận tải bổ sung, và hệ thống đo được latency/failure của từng nhánh. Nếu một nguồn luôn thất bại do sai credential, việc đua thêm request chưa sửa được nguyên nhân.

## 10. So sánh với lựa chọn chuẩn để tránh phụ thuộc preview

Một số dịch vụ production cần hỗ trợ JDK 21 hoặc chỉ chấp nhận API đã chuẩn. Java 21 đã chuẩn hóa **virtual threads**, đồng thời `ExecutorService.invokeAny` là API lâu đời và vẫn sử dụng được. Chính sách của `invokeAny` cũng là trả về **một kết quả task hoàn tất thành công**, và cố gắng hủy các task còn lại.

File `FirstSuccessStable21.java` (không cần preview):

```java
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;

public final class FirstSuccessStable21 {
    static String request(String endpoint) throws InterruptedException {
        if (endpoint.equals("A")) {
            throw new IllegalStateException("A lỗi");
        }
        Thread.sleep(endpoint.equals("B") ? 100 : 900);
        return "Kết quả từ " + endpoint;
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        List<Callable<String>> tasks = List.of(
                () -> request("A"),
                () -> request("B"),
                () -> request("C"));

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            String result = executor.invokeAny(tasks);
            System.out.println(result);
        }
    }
}
```

Lệnh:

```bash
javac --release 21 FirstSuccessStable21.java
java FirstSuccessStable21
```

`ExecutorService.invokeAny` cố gắng hủy những task không cần thiết sau khi chọn được một kết quả. `ExecutorService.close()` chờ các task còn sống kết thúc theo quy tắc executor; cancellation vẫn là hợp tác. Chương trình này minh họa một đường ổn định cho Java 21+, không cho phép dùng API preview trên runtime cũ.

| Tiêu chí | `ShutdownOnSuccess` Java 24 | `Joiner.anySuccessfulOrThrow` Java 27 | `ExecutorService.invokeAny` Java 21+ |
|---|---|---|---|
| Tình trạng tính năng | **Preview lịch sử**, không nên dùng cho source mới. | **Preview hiện hành**, JEP 533. | **API chuẩn**, vẫn được hỗ trợ. |
| Cách tổ chức | Scope có subclass chính sách; `result()` sau `join()`. | Scope có Joiner; `join()` trả trực tiếp kết quả. | Executor quản lý tasks; `invokeAny` trả kết quả. |
| Kết quả cần thiết | Một task thành công. | Một task thành công. | Một task thành công. |
| Chịu lỗi một task | Chờ các task còn lại. | Chờ các task còn lại. | Chờ các task còn lại. |
| Cancel task không cần thiết | Có, yêu cầu interrupt/shutdown. | Có, yêu cầu cancel/interrupt. | Có, cố gắng hủy futures còn lại. |
| Quan hệ vòng đời subtask–scope | Ràng buộc từ vựng với `try-with-resources`; owner chịu trách nhiệm `join/close`. | Tương tự, rõ ràng trong structured concurrency. | Executor cần được đóng/quản lý vòng đời; ít ràng buộc cấu trúc hơn. |
| Timeout | `joinUntil(Instant)` của JDK 24. | `withTimeout(Duration)` khi mở scope. | `invokeAny(tasks, timeout, unit)`. |
| Mức tương thích | Bản preview JDK 24, không áp dụng sang JDK mới. | Cần JDK 27 và preview flag. | Không cần preview, phù hợp với baseline Java 21+. |

**Không nhầm với `CompletableFuture.anyOf`:** API đó hoàn tất theo future **đầu tiên hoàn tất**, có thể là kết quả thất bại. Nếu cần “ít nhất một thành công”, phải tự xây dựng chính sách bỏ qua lỗi; `invokeAny` hoặc Joiner any-success phản ánh bài toán này trực tiếp hơn.

## 11. Phạm vi dùng hợp lý trong ứng dụng

### 11.1. Trường hợp nên cân nhắc any-success

- Đọc dữ liệu có thể thay thế từ nhiều replica có cùng hợp đồng dữ liệu.
- Lấy từ nhiều dịch vụ tra cứu độc lập, chỉ cần một kết quả qua validation.
- Thử nhiều phương án tính toán **không làm thay đổi dữ liệu bên ngoài**, chọn kết quả đầu tiên đạt điều kiện.
- Kết hợp hedged reads với timeout thấp hơn từng request và deadline cấp tổng.

### 11.2. Trường hợp nên tránh

- Giao dịch ghi dữ liệu tới nhiều backend mà không có idempotency/rollback.
- Cần tổng hợp tất cả nguồn để đưa ra quyết định chính xác; hãy dùng chính sách all-success thay vì any-success.
- Một nguồn nhanh nhưng chất lượng khác biệt; kết quả “đầu tiên” có thể không phải “tốt nhất”.
- Phụ thuộc task không thể cancel hoặc thư viện thường block vô hạn; scope close có thể trì hoãn request tổng.
- Triển khai trên Java 21 hoặc phiên bản không cho phép preview; chọn API chuẩn và test dưới baseline đó.

### 11.3. Kiểm thử cần thực hiện

| Test case | Kỳ vọng |
|---|---|
| **Một success, một failure** | Không thất bại chỉ vì lỗi đến sớm; trả kết quả của task thành công. |
| **Hai successes** | Trả **một** kết quả thành công; không cứng hóa thứ tự vào test nếu scheduler không được kiểm soát. |
| **Tất cả fail** | Ném exception cho owner; lưu được thông tin lỗi cần thiết; không đợi vĩnh viễn. |
| **Input rỗng** | Được validate trước; JDK 27 default policy có `ExecutionException`/`NoSuchElementException` nếu để danh sách trống. |
| **Success chứa giá trị nghiệp vụ không hợp lệ** | Callable coi đó là thất bại, cho phép nguồn khác được chọn. |
| **Timeout** | Phân biệt timeout từ Joiner và lỗi nghiệp vụ; không tuyên bố method trả đúng tại deadline. |
| **Interrupt** | Task phản ứng hợp tác, `close()` hoàn tất hữu hạn và tài nguyên được giải phóng. |
| **Đua với nhiều task** | Rate limit, connection pool và memory vẫn trong giới hạn; không tăng tải không kiểm soát. |
| **Nâng JDK** | Biên dịch lại với API/flag của JDK đích; test binary và lỗi compiler, nhất là 24→25→26→27. |
| **Quan sát vận hành** | Có request ID/correlation, metrics cho winner/loser, lỗi và timeout; không phụ thuộc vào thứ tự log. |

Để giảm tính bất định của test concurrency, dùng `CountDownLatch`, `Phaser` hoặc mock transport kiểm soát luồng thực thi thay vì chỉ dùng `Thread.sleep(n)` rồi khẳng định chắc chắn task nào thắng. Các ví dụ sleep trong bài dùng để minh họa, không phải SLA hoặc bằng chứng scheduling.

## 12. Bài tập tự đánh giá

**Bài 1 — Đọc đúng chính sách.** A thất bại sau 10 ms, B thành công sau 50 ms, C thành công sau 200 ms. Hỏi `ShutdownOnSuccess` JDK 24 và `Joiner.anySuccessfulOrThrow` JDK 27 có trả lỗi A ngay không? **Gợi ý:** Không; cả hai tiếp tục tìm một thành công, B có cơ hội thắng nếu hoàn tất thực sự trước C.

**Bài 2 — Sửa migration.** Cho đoạn Java 24 `new StructuredTaskScope.ShutdownOnSuccess<String>()` → `join()` → `result()`. Hãy viết phiên bản JDK 27 dùng `StructuredTaskScope.open(Joiner.<String>anySuccessfulOrThrow())` → `join()`, và sửa phần xử lý `ExecutionException` tương ứng. **Gợi ý:** Không giữ lời gọi `result()` trong source mới.

**Bài 3 — Lỗi nghiệp vụ.** Một HTTP client nhận `Response(status=503, body="unavailable")` qua một callable hoàn tất bình thường. Vì sao policy vẫn có thể chọn response đó? **Gợi ý:** Nó chỉ thấy **kết quả callable**, không tự hiểu HTTP status. Đổi task để throw nếu status không thành công.

**Bài 4 — Cancellation.** Một subtask bắt `InterruptedException` rồi tiếp tục vòng lặp vô hạn. Hỏi kết quả `join()` và thời gian `close()` có thể khác thế nào? **Gợi ý:** Có thể đã chọn được winner nhưng không thoát khỏi `try-with-resources` do loser không chịu dừng.

**Bài 5 — Timeout.** Tạo scope JDK 27 có `withTimeout(Duration.ofMillis(100))` và hai task chờ 5 giây. Dự đoán cause của `ExecutionException`. **Gợi ý:** `StructuredTaskScope.CancelledByTimeoutException` nếu chưa có thành công khi hết thời gian; còn phải chờ task phản ứng interruption khi close.

**Bài 6 — API chuẩn.** Chuyển ví dụ any-success sang `Executors.newVirtualThreadPerTaskExecutor().invokeAny(tasks)` cho ứng dụng cần chạy JDK 21. **Gợi ý:** Giữ timeout, validation, interruption handling và tài nguyên; không cần `--enable-preview`.

## 13. Các lỗi phổ biến và hướng chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `ShutdownOnSuccess cannot be resolved` trên JDK 27 | Đang dùng API preview JDK 24 đã thay đổi. | Đổi sang `StructuredTaskScope.open(Joiner.anySuccessfulOrThrow())`. |
| `anySuccessfulResultOrThrow()` không tìm thấy trên JDK 27 | Sao chép tên factory Java 25. | Dùng `anySuccessfulOrThrow()` theo Javadoc JDK 27. |
| `FailedException` không tồn tại trên JDK 27 | Exception type đã đổi so với preview JDK 25/26. | Xử lý `ExecutionException` của Joiner mặc định hoặc dùng factory có exception mapper. |
| Compiler báo API là preview | Thiếu `--enable-preview` hoặc không dùng compiler đúng release. | Trên JDK 27: `javac --enable-preview --release 27`; chạy với `java --enable-preview`. |
| Task A fail trước, kết quả vẫn đến từ B | **Đúng** theo first-success. | Chỉ coi scope thất bại khi không còn task nào có thể thành công. |
| Trả về một response lỗi HTTP 500 | Callable hoàn tất bình thường, không đánh dấu response là thất bại. | Validate response **trong callable** và ném exception khi dữ liệu không đạt yêu cầu. |
| Tất cả task fail nhưng không thấy đủ nguyên nhân | Joiner mặc định đưa một cause vào `ExecutionException`. | Lưu telemetry trên từng task hoặc dùng chính sách thu thập lỗi có kiểm soát. |
| `join()` trả nhanh nhưng method trả chậm | `close()` đang đợi task không dừng sau interrupt. | Kiểm tra I/O interruption, timeout dưới scope, deadlocks và cleanup. |
| Timeout nhưng không thoát khỏi scope | Một task không hợp tác hủy hoặc cleanup block. | Tránh thao tác vô hạn, đặt timeouts riêng, sửa code nuốt interrupt. |
| Kết quả winner thay đổi giữa các lần chạy | Thứ tự hoàn tất phụ thuộc scheduling/latency. | Không viết test yêu cầu một winner cố định nếu không kiểm soát đầu vào. |
| Future “đầu tiên” thất bại khi dùng `anyOf` | `CompletableFuture.anyOf` dùng first-completion. | Dùng `invokeAny` hoặc first-success Joiner; không đánh đồng hai chính sách. |

## 14. Kết luận áp dụng đến Java 27

Trong **JDK 24**, `StructuredTaskScope.ShutdownOnSuccess<T>` là lời giải preview cho bài toán “nhiều task, chỉ cần **một kết quả thành công**”. Nó khác với race lấy task **đầu tiên hoàn tất**, vì những task thất bại trước không khiến cuộc đua kết thúc. Khi có một thành công, scope yêu cầu ngắt các task còn lại; nhưng đóng scope vẫn chờ chúng thực sự kết thúc.

Trên **JDK 27**, chức năng tương đương đã chuyển sang **`Joiner.anySuccessfulOrThrow()`** với `StructuredTaskScope.open(...)`, và `join()` trả kết quả hoặc ném `ExecutionException`. Đây vẫn là **preview**, nên phải bật cờ cho đúng phiên bản và sẵn sàng điều chỉnh source khi JDK tiếp tục thay đổi API. Với phần mềm cần API chuẩn và hỗ trợ Java 21+, `ExecutorService.invokeAny` cùng virtual-thread executor là lựa chọn vẫn còn áp dụng. Trong cả hai hướng, tính đúng đắn nằm ở **định nghĩa thành công, xử lý timeout, hợp tác interruption, quản lý side effects và kiểm thử trên runtime đích**.

## 15. Tài liệu chính thức

1. [Oracle JDK 24 — `StructuredTaskScope.ShutdownOnSuccess<T>`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.ShutdownOnSuccess.html) — chính sách first-success lịch sử, `join()`, `result()` và interrupt.
2. [Oracle JDK 24 — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — vòng đời, owner, shutdown, close, lỗi và timeout ở Fourth Preview.
3. [OpenJDK — JEP 499: Structured Concurrency (Fourth Preview)](https://openjdk.org/jeps/499) — trạng thái Java 24.
4. [OpenJDK — JEP 505: Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505) — thay đổi API sang `Joiner` ở JDK 25.
5. [Oracle JDK 25 — `StructuredTaskScope.Joiner`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html) — factory `anySuccessfulResultOrThrow()` của JDK 25.
6. [OpenJDK — JEP 525: Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525) và [Oracle JDK 26 — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — `anySuccessfulOrThrow()`, `FailedException`.
7. [OpenJDK — JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533) — trạng thái JDK 27.
8. [Oracle JDK 27 — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — `open`, `fork`, `join`, `close`, virtual threads và timeout.
9. [Oracle JDK 27 — `StructuredTaskScope.Joiner`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html) — `anySuccessfulOrThrow`, lỗi khi mọi task fail/không fork task, timeout và exception mapper.
10. [Oracle JDK 27 — `ExecutorService`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html) — `invokeAny` và quản lý vòng đời executor (lựa chọn API chuẩn).
11. [Oracle JDK 27 — `Executors`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html) — `newVirtualThreadPerTaskExecutor()` chuẩn.
12. [Oracle JDK 27 — Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html) — cách kích hoạt preview đúng release.

> **Giới hạn kiểm thử:** Mọi ví dụ StructuredTaskScope gắn nhãn JDK 24 hoặc JDK 27 cần chạy bằng chính JDK tương ứng; chúng không phải một source có thể dùng nguyên xi xuyên tất cả các bản preview. Các lệnh được giải thích để xây dựng bài học STEP 4, không thay thế vòng QA học thuật và kiểm thử tích hợp trên hệ thống thực tế.
