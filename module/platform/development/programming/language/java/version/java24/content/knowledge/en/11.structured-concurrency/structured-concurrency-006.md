# `joinUntil`, deadline, interruption và hủy tác vụ phối hợp trong Structured Concurrency

## 1. Bối cảnh: một request có nhiều tác vụ con và một thời hạn chung

Giả sử một API cần gọi hai dịch vụ: lấy hồ sơ khách hàng và lấy hạn mức giao dịch. Hai tác vụ độc lập có thể chạy đồng thời, nhưng request chỉ thành công khi **cả hai** có kết quả. Nếu một dịch vụ lỗi hoặc thời gian xử lý vượt quá hạn mức, các tác vụ con còn lại **không nên tiếp tục chạy vô ích**.

**Structured Concurrency** xem những tác vụ cùng phục vụ một đơn vị công việc là một nhóm có vòng đời được giới hạn bởi một khối lệnh. Thread chủ sở hữu (*scope owner*) mở scope, `fork` các tác vụ, `join` theo một chính sách, xử lý kết quả và đóng scope trước khi thoát khỏi khối. Mục tiêu là làm cho xử lý lỗi, hủy bỏ và quan sát tác vụ nhất quán hơn so với tạo các thread hoặc future tách rời.

Trong module `JAVA_VERSION_JAVA24`, Java 24 giới thiệu **Structured Concurrency (Fourth Preview)** với `StructuredTaskScope.joinUntil(Instant)`. Tuy nhiên, **đó không còn là hình dạng API hiện hành**: từ JDK 25, cách mở scope và định cấu hình timeout thay đổi đáng kể. Bài này giải thích `joinUntil` để đọc/duy trì mã JDK 24, đồng thời ưu tiên cách thiết kế và code **còn đúng trên JDK 27**.

### Trạng thái theo JDK (cập nhật 29/11/2026)

| Phiên bản | JEP | Trạng thái và API cần nhớ |
| --- | --- | --- |
| **JDK 24** | [JEP 499](https://openjdk.org/jeps/499) | **Fourth Preview**. `new StructuredTaskScope.ShutdownOnFailure()`, `fork`, `joinUntil(Instant)`, `throwIfFailed()`, `shutdown()`. |
| **JDK 25 LTS** | [JEP 505](https://openjdk.org/jeps/505) | **Fifth Preview**. API chuyển sang `StructuredTaskScope.open(...)`, `Joiner` và cấu hình timeout khi mở scope; **không bê nguyên cách dùng `joinUntil` của JDK 24**. |
| **JDK 26** | [JEP 525](https://openjdk.org/jeps/525) | **Sixth Preview**, tiếp tục điều chỉnh thiết kế scope, joiner và timeout. |
| **JDK 27** | [JEP 533](https://openjdk.org/jeps/533) | **Seventh Preview**. Dùng `StructuredTaskScope.open(...)`, `join()`, `Configuration.withTimeout(Duration)`, `Joiner`. **Vẫn chưa final**. |

**Ghi chú áp dụng hiện tại:** JDK 25 là bản LTS nhưng **Structured Concurrency vẫn preview cả ở JDK 25 lẫn JDK 27**. Khi dùng những API này, phải bật `--enable-preview` đúng phiên bản compile/runtime và kiểm tra lại chữ ký API mỗi lần nâng JDK. Không coi đây là API Java SE đã chuẩn hóa như Stream Gatherers hay Class-File API của Java 24.

Mục tiêu bài học:

1. Hiểu `joinUntil(Instant)` trong **JDK 24** và cách chuyển thành **timeout ở lúc `open(...)`** trên JDK hiện hành.
2. Phân biệt **deadline tuyệt đối**, **timeout tương đối**, **subtask failure**, **owner interruption** và **scope cancellation**.
3. Viết tác vụ con **hủy hợp tác** qua `Thread.interrupt()`, giải phóng tài nguyên và tránh nuốt `InterruptedException`.
4. Nắm ranh giới quan trọng: **`join()`/`joinUntil()` có thể ngừng chờ theo chính sách, nhưng `close()` vẫn đợi các subtask chưa kết thúc**.
5. Thực hiện kiểm thử timeout, failure, race, interruption và chọn phương án không preview khi cần tương thích lâu dài.

## 2. Bốn khái niệm không được đánh đồng

| Khái niệm | Ý nghĩa | Điều nó **không** bảo đảm |
| --- | --- | --- |
| **Deadline** | Thời điểm tuyệt đối, ví dụ `Instant deadline` của request. | Không tự động gửi tín hiệu dừng tới subtask. |
| **Timeout** | Khoảng thời gian cho phép kể từ một thời điểm bắt đầu, ví dụ `Duration.ofMillis(300)` khi mở scope. | Không bắt buộc mã chạy trong subtask phải dừng trước mốc đó. |
| **Interruption** | Cơ chế gửi tín hiệu qua trạng thái interrupt của `Thread`; nhiều API blocking ném `InterruptedException` để phản ứng. | Không phải cơ chế ép dừng thread hoặc rollback giao dịch. |
| **Cancellation** | Chính sách không cần/không cho phép thực thi tiếp các subtask và **interrupt** các subtask chưa xong. | Không bảo đảm thread đang kẹt trong thao tác không thể bị interrupt sẽ thoát tức khắc. |

Khi một subtask thất bại, chính sách *all successful or throw* có thể hủy các subtask còn lại. Khi hết timeout, scope bị hủy và các subtask chưa hoàn tất nhận yêu cầu ngừng. Khi **owner đang chờ** bị interrupt, `join` ném `InterruptedException`; khối `try-with-resources` sau đó đóng scope, hủy subtask còn chạy và chờ kết thúc.

```mermaid
flowchart TD
    A["Owner mở scope với timeout"] --> B["Fork service A + service B"]
    B --> C["join theo chính sách"]
    C --> D{"Kết quả nhóm"}
    D -->|Tất cả thành công| E["Dùng các kết quả"]
    D -->|Một subtask lỗi| F["Joiner yêu cầu cancel nhóm"]
    D -->|Timeout| G["Scope bị cancel; join báo lỗi timeout"]
    D -->|Owner bị interrupt| H["join ném InterruptedException"]
    E --> I["close scope"]
    F --> I
    G --> I
    H --> I
    I --> J["Đợi các subtask còn lại kết thúc"]
    J --> K["Thoát phạm vi công việc"]
```

**Cốt lõi:** Một deadline là yêu cầu về **khi nào không nên đợi kết quả nữa**; cancellation là yêu cầu về **tác vụ con nên dừng công việc**; và `close` là cam kết về **vòng đời có cấu trúc**. Ba điều này liên quan nhưng không đồng nhất.

## 3. Java 24: hiểu đúng `joinUntil(Instant)` (chỉ dùng với JDK 24)

Trên JDK 24, `StructuredTaskScope.ShutdownOnFailure` là policy tích hợp: khi một subtask thất bại, scope **shutdown**, interrupt những subtask chưa hoàn tất và đánh thức owner. Owner sử dụng:

```java
scope.joinUntil(deadline);
scope.throwIfFailed();
```

Lời gọi `joinUntil(Instant)` đợi đến khi **mọi subtask xong**, **một subtask lỗi làm scope shutdown**, **scope được shutdown**, **owner bị interrupt**, hoặc **deadline đến**, tùy điều kiện nào đến trước.

- **Hoàn tất trong hạn:** `joinUntil` trả về; `throwIfFailed` không ném nếu các subtask thành công; khi đó đọc kết quả.
- **Subtask lỗi:** `ShutdownOnFailure` shutdown scope, đánh thức owner; sau `joinUntil` phải gọi `throwIfFailed()` để chuyển nguyên nhân lỗi thành ngoại lệ tới caller. `joinUntil` **không tự biến mọi subtask failure thành `TimeoutException`**.
- **Hết hạn:** `joinUntil` ném `java.util.concurrent.TimeoutException`; điều này **không có nghĩa subtask đã dừng xong**. `close()` sẽ shutdown và chờ kết thúc khi rời `try-with-resources`.
- **Owner bị interrupt:** `joinUntil` ném `InterruptedException`. Cần cho scope đóng đúng cấu trúc và propagate/hủy hợp lý; không được âm thầm dùng kết quả chưa xác nhận.

### 3.1. Ví dụ đầy đủ cho bản Java 24

Tệp **`JoinUntilJdk24Demo.java`** sau đây **dành riêng cho JDK 24 preview**, không phải mẫu code để biên dịch bằng JDK 27:

```java
import java.time.Instant;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.TimeoutException;
import java.util.function.Supplier;

public final class JoinUntilJdk24Demo {
    private static String request(String service, long delayMillis)
            throws InterruptedException {
        Thread.sleep(delayMillis); // tác vụ hợp tác với interruption
        return service + "-ok";
    }

    static String fetchBoth()
            throws InterruptedException, ExecutionException, TimeoutException {
        // Deadline tính trước khi mở scope và fork các tác vụ.
        Instant deadline = Instant.now().plusMillis(500);

        try (var scope = new StructuredTaskScope.ShutdownOnFailure()) {
            Supplier<String> user = scope.fork(() -> request("user", 80));
            Supplier<String> quota = scope.fork(() -> request("quota", 120));

            scope.joinUntil(deadline);
            scope.throwIfFailed();

            // Chỉ đọc kết quả sau khi join và kiểm tra failure.
            return user.get() + " | " + quota.get();
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(fetchBoth());
    }
}
```

Dùng **chính JDK 24**:

```bash
java -version
javac -version
javac --enable-preview --release 24 JoinUntilJdk24Demo.java
java --enable-preview JoinUntilJdk24Demo
```

Trong điều kiện máy không quá tải, đầu ra mong đợi:

```text
user-ok | quota-ok
```

Thời gian thực thi của ví dụ **không có SLA cứng**, vì độ trễ lập lịch phụ thuộc hệ thống. Nếu muốn kiểm thử timeout, có thể đổi một tác vụ thành `Thread.sleep(2000)` trong khi deadline vẫn là 500 ms. Khi đó owner có thể nhận `TimeoutException`, scope đóng và tác vụ ngủ phản ứng với interrupt. Nhưng điều kiện timeout cuối cùng vẫn phụ thuộc thời điểm thực thi và scheduling.

**Không dùng** đoạn này khi xây mới trên JDK 25/26/27. Ở các bản đó, `StructuredTaskScope` đã thay đổi API; `joinUntil` cùng các subclass `ShutdownOnFailure`/`ShutdownOnSuccess` không phải mô hình hiện hành.

### 3.2. Lỗi hay gặp trong JDK 24

```java
// KHÔNG ĐỦ: bỏ qua lỗi subtask sau joinUntil.
scope.joinUntil(deadline);
// owner tưởng rằng cả hai đều thành công rồi đọc result...
```

`joinUntil` chỉ hoàn tất thao tác chờ theo chính sách; phải kiểm tra lỗi theo policy bằng `throwIfFailed()` trước khi dùng kết quả. Ngược lại, khi chính `joinUntil` ném `TimeoutException`, không nên gọi `get()` trên kết quả của các subtasks chưa hoàn tất.

## 4. Java 27: cách hiện hành dùng `withTimeout(Duration)` và `join()`

Trên JDK 27, **`StructuredTaskScope` là interface preview**. Mở scope bằng `StructuredTaskScope.open(...)`, đặt timeout bằng cấu hình `withTimeout(Duration)`, fork subtasks, rồi gọi `join()`.

Đối với hai tác vụ **cùng trả về `String`**, dùng policy `Joiner.<String>allSuccessfulOrThrow()`:

```java
try (var scope = StructuredTaskScope.open(
        StructuredTaskScope.Joiner.<String>allSuccessfulOrThrow(),
        config -> config.withTimeout(Duration.ofMillis(500)))) {

    scope.fork(() -> fetchUser());
    scope.fork(() -> fetchQuota());

    List<String> results = scope.join();
    // Nếu cả hai thành công, results giữ đúng thứ tự fork.
}
```

Điểm khác so với JDK 24:

- **`joinUntil(Instant)` biến mất khỏi workflow này**. Timeout được cấu hình khi `open` scope và bắt đầu tính **từ khi scope được mở**, không đợi tới lúc gọi `join()` mới bắt đầu.
- Với `allSuccessfulOrThrow()`, `join()` **trả `List<String>`** nếu mọi subtask thành công; nếu một subtask thất bại, `join()` ném `ExecutionException`.
- Nếu timeout kích hoạt, scope bị hủy; `join()` ném **`ExecutionException` có cause là `StructuredTaskScope.CancelledByTimeoutException`** cho policy trên. Không bắt `TimeoutException` trực tiếp như đoạn JDK 24.
- `join()` cũng có thể ném **`InterruptedException` nếu owner đang đợi bị interrupt**, độc lập với lỗi của một subtask.
- `close()` vẫn đợi các subtask còn chạy, kể cả khi `join()` đã trả kết quả do một policy short-circuit hoặc ném exception.

### 4.1. Ví dụ độc lập cho JDK 27

Lưu tệp **`DeadlineScopeJdk27Demo.java`**:

```java
import java.time.Duration;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public final class DeadlineScopeJdk27Demo {
    static String callService(String name, long millis)
            throws InterruptedException {
        try {
            // Mô phỏng tác vụ blocking có thể bị interrupt.
            Thread.sleep(millis);
            return name + "-ok";
        } catch (InterruptedException ex) {
            System.out.println(name + ": cancelled cooperatively");
            throw ex;
        } finally {
            // Nếu có tài nguyên theo request, giải phóng ở đây.
        }
    }

    static List<String> fetchBoth(Duration timeout)
            throws InterruptedException, ExecutionException {
        if (timeout.isNegative() || timeout.isZero()) {
            throw new IllegalArgumentException("timeout must be positive");
        }

        try (var scope = StructuredTaskScope.open(
                Joiner.<String>allSuccessfulOrThrow(),
                config -> config.withTimeout(timeout))) {

            scope.fork(() -> callService("user", 80));
            scope.fork(() -> callService("quota", 140));

            return scope.join();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        try {
            System.out.println(fetchBoth(Duration.ofMillis(500)));
        } catch (ExecutionException ex) {
            if (ex.getCause()
                    instanceof StructuredTaskScope.CancelledByTimeoutException) {
                System.out.println("Request timed out");
            } else {
                System.out.println("A subtask failed: " + ex.getCause());
            }
        }
    }
}
```

Biên dịch và chạy **chính JDK 27**:

```bash
java -version
javac -version
javac --enable-preview --release 27 DeadlineScopeJdk27Demo.java
java --enable-preview DeadlineScopeJdk27Demo
```

Kết quả dự kiến khi đủ thời gian thực thi:

```text
[user-ok, quota-ok]
```

Để quan sát timeout, giảm `Duration.ofMillis(500)` xuống `Duration.ofMillis(40)`. Trong trường hợp timeout thực sự xảy ra, scope gửi interrupt cho subtasks chưa xong và owner đi vào nhánh thông báo `Request timed out`. Thứ tự các dòng thông báo từ subtask **không được đảm bảo** vì công việc chạy đồng thời.

**Lưu ý về phiên bản:** Đây là ví dụ dùng **JEP 533 / Java 27 Seventh Preview**, nhất là kiểu tham số hóa `Joiner<T, R, R_X>` và `CancelledByTimeoutException`. Khi build trên JDK 25 hoặc 26, phải xem Javadoc **đúng phiên bản đó**; không coi chữ ký preview của JDK 27 là tương thích nguồn tuyệt đối với các vòng preview cũ.

### 4.2. Trường hợp hai loại kết quả khác nhau

Nếu một subtask trả `Customer` còn subtask kia trả `Quota`, ta cần giữ handle riêng. **JDK 27** hỗ trợ `StructuredTaskScope.open()` mặc định đợi tất cả thành công hoặc thất bại sớm:

```java
// Minh họa trong method trên JDK 27, giả định có fetchCustomer/fetchQuota.
try (var scope = StructuredTaskScope.open()) {
    var customerTask = scope.fork(() -> fetchCustomer());
    var quotaTask = scope.fork(() -> fetchQuota());

    scope.join();  // thành công cả hai hoặc ném ExecutionException
    return new Result(customerTask.get(), quotaTask.get());
}
```

Đây là code minh họa, không phải một tệp độc lập: `Customer`, `Quota`, `Result` và hai hàm fetch phải do ứng dụng định nghĩa. `StructuredTaskScope.open()` trực tiếp cho kiểu kết quả khác nhau là cách tiện trên **JDK 27**. Nếu cần timeout, dùng overload `open(config -> config.withTimeout(...))`. Không dùng lại kiểu `StructuredTaskScope.ShutdownOnFailure` của JDK 24.

## 5. Deadline tuyệt đối khi hệ thống có nhiều tầng xử lý

Deadline request thường là một **`Instant` tuyệt đối**: “toàn request phải xong trước 14:30:00.000”. Nếu mỗi tầng tự đặt `Duration.ofSeconds(1)` từ đầu, toàn request có thể vượt xa hạn mức vì thời gian được **reset** ở mỗi tầng.

Trên JDK 24, `joinUntil(deadline)` nhận trực tiếp mốc thời gian tuyệt đối. Trên JDK 27, `withTimeout(Duration)` nhận **thời gian còn lại** tính tại thời điểm mở scope:

```java
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.TimeoutException;

static Duration remainingBudget(Instant deadline) throws TimeoutException {
    Duration remaining = Duration.between(Instant.now(), deadline);
    if (remaining.isZero() || remaining.isNegative()) {
        throw new TimeoutException("deadline already expired");
    }
    return remaining;
}
```

Sau đó:

```java
Duration remaining = remainingBudget(requestDeadline);

try (var scope = StructuredTaskScope.open(
        StructuredTaskScope.Joiner.<String>allSuccessfulOrThrow(),
        config -> config.withTimeout(remaining))) {

    scope.fork(() -> callServiceA());
    scope.fork(() -> callServiceB());
    return scope.join();
}
```

Đây là **mã minh họa tích hợp**: `requestDeadline`, `callServiceA()` và `callServiceB()` do ứng dụng định nghĩa.

Nguyên tắc triển khai:

1. **Cả request dùng một deadline chung**, hoặc một chính sách phân bổ ngân sách con rõ ràng.
2. Ở mỗi bước tạo scope, tính **thời gian còn lại**; không đặt lại một timeout đủ dài từ đầu cho mọi tầng.
3. Kiểm tra `remaining` **dương** trước khi mở scope; deadline đã qua phải thất bại nhanh, tránh fork việc không cần thiết.
4. `withTimeout` tính từ **thời điểm mở scope**. Thời gian gọi `fork`, xây dựng danh sách tác vụ và các xử lý trước `join` đều tiêu tốn ngân sách.
5. `Instant.now()` dựa trên đồng hồ thực; nếu cần đo khoảng thời gian cực chính xác, xét `System.nanoTime()`/clock phù hợp, và đừng tự viết phép tính dễ tràn `long`. Với deadline do API cung cấp, cần phân biệt mốc giờ tuyệt đối với khoảng thời gian.
6. Một timeout trong scope **không thay thế timeout của HTTP/JDBC client, socket hoặc cơ sở dữ liệu**. Phải cấu hình các giới hạn riêng để tác vụ con có thể giải phóng kết nối.

**Quan trọng:** Deadline này đặt giới hạn cho **thời gian chờ một kết quả có ích**, không tạo cam kết cứng rằng method chứa `try-with-resources` luôn trả về trước deadline. `close()` vẫn phải đợi các subtasks kết thúc.

## 6. Interruption: tín hiệu hủy cần được subtask hợp tác xử lý

`Thread.interrupt()` là tín hiệu trong Java, không phải “kill thread”. Nhiều API blocking như `Thread.sleep(...)`, `BlockingQueue.take()` hoặc `Condition.await()` ném `InterruptedException` khi chờ bị hủy. Các tác vụ CPU-bound cũng có thể kiểm tra cờ interrupt ở những điểm phù hợp.

### 6.1. Với tác vụ blocking

Mẫu an toàn:

```java
String fetchWithCleanup() throws InterruptedException {
    Resource resource = openResource();  // lớp giả định của ứng dụng
    try {
        return blockingOperation(resource); // cần hỗ trợ hủy/timeout
    } catch (InterruptedException ex) {
        // Đang propagate InterruptedException, không nuốt tín hiệu.
        throw ex;
    } finally {
        resource.close(); // dọn tài nguyên kể cả khi hủy
    }
}
```

Đây là **mẫu minh họa**, không phải một tệp độc lập: `Resource` và `blockingOperation` phải được định nghĩa trong dự án. Nếu đơn giản chỉ cần cleanup, có thể bỏ khối `catch` và để `InterruptedException` đi lên tự nhiên trong khi `finally` vẫn chạy.

Khi **không thể propagate checked exception** nhưng policy yêu cầu dừng, thông thường:

```java
try {
    interruptibleOperation();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt(); // khôi phục trạng thái đã bị clear
    throw new IllegalStateException("operation interrupted", ex);
}
```

Không “bắt `InterruptedException` rồi ghi log, lặp lại vô hạn”. Làm vậy khiến cancellation kéo dài, thậm chí khiến `close()` không thể hoàn tất nếu task cứ tiếp tục công việc.

### 6.2. Với tác vụ CPU-bound

```java
long countUntilInterrupted(long limit) throws InterruptedException {
    long total = 0;
    for (long i = 0; i < limit; i++) {
        if (Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("CPU task cancelled");
        }
        total += i;
    }
    return total;
}
```

Code ví dụ kiểm tra cờ ở mỗi vòng để dễ quan sát; với vòng lặp hiệu năng cao nên **kiểm tra định kỳ** theo kích thước batch có kiểm soát để cân bằng chi phí và độ trễ hủy. Logic trên không giải quyết vấn đề tràn `long` khi `limit` lớn; cần chọn miền số/`Math.addExact` nếu nghiệp vụ yêu cầu.

### 6.3. Có những việc không phản ứng nhanh với interrupt

- Native/JNI/foreign function calls không có đường hủy phù hợp.
- I/O hoặc driver ngoài JDK thiếu timeout/hỗ trợ interruption.
- Code bận chờ, khóa tự viết hoặc vòng lặp bỏ qua cờ interrupt.
- Thao tác remote đã được gửi; interrupt ở local **không chắc** khiến server từ xa dừng hoặc hoàn tác.

Với những thư viện này, dùng timeout ở tầng network/database, cơ chế cancel riêng của driver (nếu được hỗ trợ) và kiểm tra tính **idempotent** của các lệnh ghi. Không có cơ chế Structured Concurrency nào bảo đảm rollback tự động.

## 7. Phân biệt hủy chủ động, lỗi subtask và owner interruption

### 7.1. Hủy do chính sách nhóm

Trong JDK 27:

- `Joiner.allSuccessfulOrThrow()`: cần **mọi** kết quả; nếu một subtask thất bại, scope hủy các tác vụ còn lại và `join()` ném `ExecutionException`.
- `Joiner.anySuccessfulOrThrow()`: chỉ cần **một** kết quả thành công; sau khi có kết quả, scope hủy các tác vụ chưa cần thiết. Nếu tất cả thất bại, `join()` ném `ExecutionException`.
- `Joiner.awaitAllSuccessfulOrThrow()`: phù hợp khi các subtask trả về các kiểu khác nhau và owner giữ các `Subtask` handles; `join()` không trả danh sách giá trị.
- `Joiner.allUntil(predicate)`: chính sách tùy biến để dừng theo điều kiện; cần thiết kế rõ cách xử lý những kết quả chưa sẵn sàng và lỗi.

**Chọn policy theo nghiệp vụ**, không chỉ chọn thứ “chạy nhanh nhất”. Ví dụ request cập nhật hai backend bắt buộc phải thành công cả hai không được dùng `anySuccessfulOrThrow` rồi bỏ qua backend còn lại.

### 7.2. Owner bị interrupt

Giả sử thread xử lý request chính bị interrupt lúc đang đợi `join()`. `join()` ném `InterruptedException` và xóa interrupt status tại thời điểm ném; việc thoát `try-with-resources` khiến scope `close()` được gọi, hủy và chờ tác vụ chưa hoàn thành.

Lựa chọn xử lý:

- **Propagate** `InterruptedException` nếu method khai báo `throws InterruptedException`, để tầng caller quyết định cách xử lý request.
- Nếu chuyển sang exception unchecked hoặc kết quả thất bại, **khôi phục cờ interrupt** tại ranh giới thích hợp bằng `Thread.currentThread().interrupt()` và giữ nguyên nguyên nhân.
- Không truy cập `Subtask.get()` khi chưa có `join` thành công và chính sách chưa xác nhận subtask đó hoàn tất thành công.
- Không mở một scope mới để “chạy lại cho chắc” nếu chưa xác định request còn deadline và nghiệp vụ có thể retry an toàn.

### 7.3. Vì sao hủy không nhất thiết có phản hồi nhanh?

Khi policy hủy scope, nó gửi interrupt tới những thread con chưa hoàn tất. `join()` có thể trở về/throw vì đã có **quyết định kết quả nhóm**, nhưng `close()` vẫn **chờ các thread thực sự kết thúc**.

Ví dụ thời gian:

```text
t=0ms      scope.open -> fork A, fork B
t=40ms     A lỗi -> Joiner quyết định thất bại nhóm
t=40ms     scope cancel -> interrupt B
t=41ms     owner join() ném ExecutionException
t=41ms     try-with-resources bắt đầu close()
t=46ms     B xử lý interrupt, đóng resource, kết thúc
t=46ms     close hoàn tất; caller bắt lỗi
```

Các mốc chỉ là **minh họa diễn biến**, không phải giới hạn thời gian do JVM bảo đảm. Nếu B không phản ứng với interrupt, `close()` có thể chờ lâu hơn rất nhiều, thậm chí vô thời hạn. Đó là **chủ đích về structured lifetime**, không phải lỗi của `join()`.

## 8. Có nên tự gọi `shutdown()` hoặc `cancel()`?

**Phải tách phiên bản:**

- Trong **JDK 24**, `StructuredTaskScope.shutdown()` là API public và `ShutdownOnFailure` tự shutdown khi phát hiện một failure. Với policy này, **thường không cần tự gọi `shutdown()`** vì policy đã thực hiện; `close()` cũng tự shutdown scope nếu cần.
- Trong **JDK 27**, API đã chuyển sang **`Joiner`/`scope cancellation`**. Không bê nguyên câu lệnh `scope.shutdown()` vào bản 27 rồi mong biên dịch. Các kết quả policy và `withTimeout` tự kích hoạt cancellation phù hợp; khi owner thoát block, `close()` đảm nhận việc hủy phần còn lại và chờ.
- Không gọi `Thread.stop()`, không dùng `Future.cancel(true)` vào các handle `Subtask` như thể chúng là `Future`: chúng có mô hình và vòng đời khác nhau.

Tình huống cần “một tác vụ thành công thì hủy các tác vụ khác” nên chọn **`Joiner.anySuccessfulOrThrow()`**, không tự viết một thread giám sát gọi `interrupt()` vào các worker. Nếu policy hủy phức tạp, thiết kế `Joiner` riêng với hợp đồng thread-safe và kiểm thử trạng thái race; đừng dùng một biến static để điều phối các scope của các request khác nhau.

### 8.1. Vòng đời owner và luật scope có cấu trúc

Quy tắc của JDK 27:

1. Thread **mở scope** sở hữu scope.
2. Chỉ owner được gọi `fork()`, `join()` và `close()` trên scope đó; không đưa scope vào thread nền khác để đóng.
3. Fork các subtasks **trước** `join()`. Một khi đã join thì không fork thêm vào cùng scope.
4. Gọi `join()` sau khi fork để lấy outcome; nếu bỏ qua, `close()` có thể ném `IllegalStateException` sau khi đã dọn dẹp.
5. Sử dụng `try-with-resources` bảo đảm cleanup khi có ngoại lệ; **không coi `close()` là thao tác hủy tức thì**.

Nếu một subtask cần tạo nhóm tác vụ con khác, nó có thể **tự mở scope lồng** trong thread của chính nó và đóng trước khi kết thúc, giúp cây tác vụ có ranh giới rõ. Đây là lợi thế về theo dõi và trách nhiệm cleanup, không phải lời đảm bảo mọi subtask luôn hoàn thành trước deadline.

## 9. Kiểm thử deadline, lỗi và interruption có tính quyết định

Nên kiểm thử cả happy path và những trường hợp bất lợi, nhưng không dựa vào `Thread.sleep(100)` rồi khẳng định một lịch trình tuyệt đối. Khi cần kiểm thử chính xác cơ chế phối hợp, dùng `CountDownLatch`/`BlockingQueue`/`Phaser` để điều phối các sự kiện, và đặt thời hạn dự phòng để test không treo vô hạn.

| Kịch bản | Thiết lập | Kỳ vọng |
| --- | --- | --- |
| Cả hai thành công | Hai tác vụ hoàn tất trong thời hạn | JDK 27 `allSuccessfulOrThrow` trả danh sách theo **thứ tự fork**, không nhất thiết theo thứ tự hoàn thành. |
| Một tác vụ thất bại | A ném ngoại lệ, B đang blocking | JDK 27 `join` ném `ExecutionException`, B nhận interrupt nếu chưa xong; `close` chờ B kết thúc. |
| Hết timeout | Timeout ngắn hơn thời gian cần thiết | Scope hủy; `join` ném `ExecutionException` với cause `CancelledByTimeoutException` cho policy mặc định/allSuccessfulOrThrow. |
| Timeout JDK 24 | `joinUntil` tới `Instant deadline` trước khi xong | `TimeoutException` trực tiếp; đóng scope làm cleanup. |
| Owner interruption | Interrupt owner lúc đang `join` | `InterruptedException`; sau đó scope được đóng và subtasks còn lại bị yêu cầu dừng. |
| Subtask bỏ qua interrupt | B bắt `InterruptedException` nhưng tiếp tục vòng lặp | `close` bị trì hoãn; test phải có chặn an toàn để không treo CI. |
| Deadline đã qua | `Duration.between(now, deadline) <= 0` | Từ chối **trước** khi fork, không tạo việc vô ích. |
| Hai subtasks cùng lỗi gần như đồng thời | Dùng cơ chế đồng bộ để gây race | Không dựa vào một thứ tự failure cố định; log/correlation phù hợp. |
| Một subtask đã có side effect bên ngoài | A ghi DB, B lỗi sau đó | Hủy B/A **không rollback tự động**; cần giao dịch/compensation/idempotency ở tầng nghiệp vụ. |
| Vài ngàn requests đồng thời | Scope độc lập cho mỗi request | Không chia sẻ `Joiner` mutable hoặc task state giữa scopes, giới hạn tài nguyên backend. |

Đối với code demo, có thể dùng test theo dõi thời gian nhưng **không khẳng định `close` sẽ trở về đúng ngưỡng timeout**. Nếu muốn test việc cleanup, cho subtask phát một tín hiệu sau khi giải phóng tài nguyên rồi xác minh tín hiệu đó xuất hiện trước khi phương thức chứa scope trả về.

### 9.1. Quan sát cây tác vụ

Structured concurrency giúp thread dump/JFR biểu diễn các mối quan hệ **owner → subtasks** thuận tiện hơn so với một tập futures không còn ranh giới. Khi debug:

- Đặt tên cho scope qua cấu hình `withName(...)` (JDK 27), hoặc dùng logger theo request ID.
- Quan sát số subtask đang chạy, các thao tác blocking và thời gian chờ cleanup.
- Kiểm tra thread dump/JFR khi `close()` chờ lâu: subtask nào không xử lý interrupt hoặc còn giữ tài nguyên?
- Phân biệt *timeout outcome* trong `join` với *độ trễ end-to-end* sau `close`.
- Giới hạn HTTP/database concurrency bằng connection pools, semaphore hoặc backpressure; **không tạo một pool virtual threads để hạn chế tài nguyên**.

## 10. Phương án ổn định khi không chấp nhận preview

Với hệ thống cần **Java 21/25 LTS nhưng không bật preview**, có thể dùng `Executors.newVirtualThreadPerTaskExecutor()` (virtual threads đã final từ JDK 21) kết hợp `ExecutorService.invokeAll(..., timeout, unit)` hoặc `Future.get` có timeout. Đây là API chuẩn và ổn định, nhưng **bạn phải tự quản lý nhóm future, lỗi và cancel**, không có đầy đủ hợp đồng của `StructuredTaskScope`.

Ví dụ tự chứa dùng executor trên **JDK 21+**, không cần preview:

```java
import java.util.List;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class StableDeadlineFallback {
    static String fetch(String id, long millis) throws InterruptedException {
        Thread.sleep(millis);
        return id + "-ok";
    }

    static List<String> fetchBoth(long timeoutMillis)
            throws InterruptedException, ExecutionException, TimeoutException {
        if (timeoutMillis <= 0) {
            throw new IllegalArgumentException("timeout must be positive");
        }

        List<Callable<String>> tasks = List.of(
                () -> fetch("user", 80),
                () -> fetch("quota", 140)
        );

        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            // invokeAll(timeout) hủy những tác vụ chưa hoàn tất khi hết hạn.
            List<Future<String>> futures =
                    executor.invokeAll(tasks, timeoutMillis, TimeUnit.MILLISECONDS);

            // Không gọi get() trên future bị hủy.
            if (futures.stream().anyMatch(Future::isCancelled)) {
                throw new TimeoutException("request timed out");
            }

            return List.of(futures.get(0).get(), futures.get(1).get());
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(fetchBoth(500));
    }
}
```

Biên dịch bằng **JDK 21 trở lên** (chọn target 21 để hỗ trợ Java 21):

```bash
javac --release 21 StableDeadlineFallback.java
java StableDeadlineFallback
```

So với Structured Concurrency, đoạn này:

- `invokeAll` có thể hủy future chưa hoàn thành khi quá timeout, nhưng không có cùng cơ chế *failure-first* như `Joiner.allSuccessfulOrThrow()`: nếu một task lỗi sớm nhưng task khác chạy lâu, `invokeAll` có thể vẫn đợi đến khi các task xong hoặc timeout.
- `Future.get()` ném `ExecutionException` nếu tác vụ lỗi; các hành vi retry/huỷ tác vụ còn lại phải được thiết kế thêm nếu yêu cầu nghiệp vụ.
- `ExecutorService.close()` trong `try-with-resources` **cũng có thể đợi các task còn lại dừng**, nên không được coi đây là hard real-time cutoff.
- `Thread.sleep` là ví dụ blocking có thể bị interrupt; với API ngoài như HTTP/JDBC cần timeout ở phía client/driver.
- Một executor mới theo request có thể phù hợp ví dụ nhỏ, nhưng với ứng dụng phức tạp phải đánh giá vòng đời executor, quan sát và overhead. **Không pool virtual threads để giới hạn nguồn lực**; nếu cần giới hạn concurrent requests, dùng semaphore/connection pool.

Đây là phương án **không phụ thuộc preview**; nó không phải bản thay thế 1:1 về semantics. Không nên ghép `Future` và `StructuredTaskScope.Subtask` như cùng một kiểu.

## 11. Những ngộ nhận nguy hiểm

| Ngộ nhận | Quy tắc đúng |
| --- | --- |
| “`joinUntil` là API chuẩn của JDK 27.” | Nó thuộc vòng preview JDK 24. JDK 27 dùng `open(...)`, `withTimeout(Duration)` và `join()`. |
| “JDK 25 LTS nên Structured Concurrency đã final.” | JDK 25 là **Fifth Preview**, JDK 27 vẫn **Seventh Preview**. |
| “Hết timeout tức toàn method và mọi thread đã dừng ngay.” | Timeout hủy scope; `close()` vẫn đợi subtask không phản ứng với interrupt. |
| “`cancel` giống ép dừng thread hoặc rollback transaction.” | Đây là yêu cầu **hủy hợp tác**, không bảo đảm dừng tức thì hay hoàn tác I/O/DB. |
| “Chỉ cần `joinUntil` hoặc `join`, không cần đọc outcome.” | JDK 24 phải `throwIfFailed` với ShutdownOnFailure; JDK 27 xử lý result/`ExecutionException` theo Joiner. |
| “`TimeoutException` được ném trực tiếp trên mọi bản Java.” | JDK 24 `joinUntil` ném `TimeoutException`; JDK 27 policy phổ biến ném `ExecutionException` có cause `CancelledByTimeoutException`. |
| “Bắt và bỏ `InterruptedException` giúp chương trình chịu lỗi.” | Nuốt interrupt có thể làm request không hủy được và `close` chờ mãi. |
| “`join()` trả về thì các subtask đã thực sự kết thúc.” | Với policy short-circuit, `join` có thể kết thúc khi scope cancel; `close` vẫn đợi thread đang chạy. |
| “Dùng `Duration.ofSeconds(1)` ở mọi tầng sẽ giữ SLA request 1 giây.” | Mỗi scope tính timeout từ lúc **open**; cần truyền deadline/budget còn lại giữa các tầng. |
| “`Scope.shutdown()` từ JDK 24 áp dụng trên JDK 27.” | API đổi qua các vòng preview; dùng Joiner/cancellation/close hiện hành trên JDK 27. |
| “Mọi subtasks trả kết quả theo thứ tự hoàn thành.” | `Joiner.allSuccessfulOrThrow` trả danh sách theo **thứ tự fork**; execution order không được bảo đảm. |
| “ExecutorService.invokeAll là Structured Concurrency.” | Nó là giải pháp ổn định dựa trên futures; trách nhiệm và policy hủy khác với scope cấu trúc. |

## 12. Checklist triển khai và bài tập

### Checklist trước khi phát hành

- [ ] Xác định **JDK thực tế** của compile, tests, runtime; bật `--enable-preview` đúng bản nếu dùng Structured Concurrency.
- [ ] Chọn đúng policy: **all successful**, **any successful** hoặc custom policy.
- [ ] Chọn một **deadline chung** cho toàn request; các scope con dùng ngân sách còn lại.
- [ ] Mọi subtask có điểm **quan sát interrupt**, timeout I/O/driver và cleanup tài nguyên.
- [ ] Không có retry vô hạn khi `InterruptedException` xảy ra.
- [ ] Log/metrics phân biệt *subtask failure*, *timeout*, *owner interruption*, *cancelled sibling*.
- [ ] Không có side effect nghiệp vụ được coi là rollback chỉ vì hủy task.
- [ ] Thử nghiệm `close()` khi subtask chậm phản ứng với interrupt; có phương án xử lý rủi ro.
- [ ] Giới hạn nguồn lực khan hiếm bằng connection pool/semaphore, không giới hạn bằng cách pool virtual threads.
- [ ] Khi nâng JDK preview, **biên dịch lại** và chỉnh API theo Javadoc/JEP của bản đích; không chạy bytecode preview cũ trực tiếp trên JDK mới.

### Bài tập thực hành

1. Trong ví dụ **JDK 24**, đặt `deadline = Instant.now().plusMillis(40)` và tăng một tác vụ lên 500 ms. Quan sát `TimeoutException` và `close`; giải thích vì sao không có thời gian hoàn thành tuyệt đối.
2. Trong ví dụ **JDK 27**, đổi timeout 500 ms thành 40 ms. Bắt `ExecutionException` và kiểm tra `getCause()` thuộc `CancelledByTimeoutException`; giải thích khác biệt với JDK 24.
3. Cho subtask A ném `IllegalStateException` sau 30 ms, B ngủ 2 giây. Xác nhận chính sách `allSuccessfulOrThrow` hủy B và owner thấy lỗi A nếu nó xảy ra trước timeout.
4. Sửa B để **nuốt `InterruptedException` và tiếp tục chạy thêm 1 giây** (chỉ trong test cô lập). Đo thời gian `close`, sau đó sửa đúng bằng propagate/cleanup.
5. Tạo một `Instant requestDeadline` và hai scope lồng nhau. Mỗi tầng tính lại `Duration.between(now, deadline)`, không tự reset timeout. Kiểm tra trường hợp deadline đã qua.
6. Mô phỏng owner interruption bằng một điều phối có kiểm soát (`CountDownLatch`); quan sát `join` ném `InterruptedException` và scope cleanup. Tránh test dựa hoàn toàn vào sleep.
7. So sánh JDK 21 stable fallback `ExecutorService.invokeAll` với JDK 27 Joiner: nếu một task lỗi ngay và task còn lại chậm, hai lựa chọn hủy vào lúc nào?
8. Với một tác vụ gọi HTTP hoặc JDBC, cấu hình timeout ở client/driver và giới hạn connection pool. Giải thích tại sao `withTimeout` của scope không thay thế các giới hạn này.

## 13. Nguồn chính thức và ghi nhớ

- [OpenJDK JEP 499 — Structured Concurrency (Fourth Preview)](https://openjdk.org/jeps/499): cú pháp, chính sách và `joinUntil` của **JDK 24**.
- [Oracle JDK 24 — Structured Concurrency](https://docs.oracle.com/en/java/javase/24/core/structured-concurrency.html): thao tác fork/join/close và `ShutdownOnFailure`.
- [Oracle JDK 24 — `StructuredTaskScope` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): `joinUntil(Instant)`, `shutdown`, `close`.
- [Oracle JDK 24 — `StructuredTaskScope.ShutdownOnFailure` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.ShutdownOnFailure.html): `joinUntil` và `throwIfFailed`.
- [OpenJDK JEP 505 — Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505): bước đổi API ở JDK 25.
- [OpenJDK JEP 525 — Structured Concurrency (Sixth Preview)](https://openjdk.org/jeps/525): các cập nhật trên JDK 26.
- [OpenJDK JEP 533 — Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): trạng thái mới nhất trong **JDK 27** tại thời điểm viết.
- [Oracle JDK 27 — Structured Concurrency](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html): quy trình open/fork/join/close và policy hiện hành.
- [Oracle JDK 27 — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html), [`Configuration`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Configuration.html), [`Joiner`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): `withTimeout`, các kết quả `join` và cancellation.
- [Oracle JDK 27 — `Thread` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html): semantics của interruption và virtual threads.
- [OpenJDK JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): API virtual threads đã final và nền tảng cho giải pháp không preview.

**Ghi nhớ:** `joinUntil(Instant)` có giá trị để hiểu và bảo trì **Structured Concurrency preview của JDK 24**, nhưng không phải API hiện hành trên JDK 27. Với Java 27, hãy dùng `StructuredTaskScope.open(... withTimeout(Duration))` cùng `join()` và một `Joiner` phù hợp; khi timeout, policy thường báo `ExecutionException` có cause `CancelledByTimeoutException`. Hủy tác vụ vẫn **dựa vào interruption và sự hợp tác của subtask**, còn `close()` **phải chờ subtasks kết thúc**. Đến JDK 27 Structured Concurrency vẫn preview, vì vậy nếu cần API ổn định trên Java 21/25 mà không bật preview, hãy dùng các công cụ `ExecutorService`/`Future` và tự thực thi chính sách hủy có kiểm soát.
