# JEP 499: Structured Concurrency — preview lần 4 trong Java 24 và cách sử dụng hiện nay

## 1. Mục tiêu bài học và tình trạng phiên bản

**Structured Concurrency (lập trình đồng thời có cấu trúc)** là cách tổ chức nhiều tác vụ liên quan thành một **nhóm có vòng đời nằm bên trong một phạm vi rõ ràng**. Thay vì tạo các thread hoặc future rồi để chúng hoạt động độc lập, tác vụ cha mở một *scope*, khởi động các tác vụ con (*fork*), chờ và xử lý kết quả (*join*), sau đó đóng scope. Cấu trúc mã phản ánh quan hệ cha–con của công việc.

Bài học thuộc chương **Structured Concurrency** của học phần `JAVA_VERSION_JAVA24`. Đề bài là **“JEP 499: Structured Concurrency, preview lần 4”**. Phần kiến thức còn có giá trị hiện nay là mô hình vòng đời, truyền lỗi, hủy tác vụ có phối hợp và khả năng quan sát. **Không nên sao chép nguyên cú pháp API Java 24 vào dự án chạy JDK mới**, bởi API đã có những thay đổi lớn.

### Tình trạng chính xác tại tháng 11/2026

| Phiên bản | JEP | Trạng thái | Điểm API cần nhớ |
| --- | --- | --- | --- |
| Java 21–23 | JEP 453, 462, 480 | Các lần preview trước | Cơ sở hình thành khái niệm; không dùng nguyên API cũ cho mã mới |
| **Java 24** | **JEP 499** | **Preview lần 4** | `StructuredTaskScope` là **class**, có `ShutdownOnFailure` và `ShutdownOnSuccess` |
| **Java 25** | **JEP 505** | Preview lần 5 | Thay đổi lớn: `StructuredTaskScope` là **interface**, tạo bằng `open(...)`, chính sách được tách thành `Joiner` |
| **Java 26** | **JEP 525** | Preview lần 6 | Tiếp tục điều chỉnh cách cấu hình scope, timeout và joiner |
| **Java 27** | **JEP 533** | **Preview lần 7** | `StructuredTaskScope<T,R,R_X>`, `join()` có kiểu ngoại lệ khai báo theo joiner; chính sách mặc định ném `ExecutionException` khi thất bại |

**Điểm cần ưu tiên:** tính đến Java 27, Structured Concurrency **vẫn chưa là API chuẩn, chưa có cam kết tương thích qua các phiên bản như một API ổn định**. Ngược lại, **virtual threads đã chuẩn hóa từ Java 21** (JEP 444); **Stream Gatherers được chuẩn hóa từ Java 24** (JEP 485). Đừng đánh đồng trạng thái của các tính năng này chỉ vì chúng thường được dùng cùng nhau.

> **Hướng dẫn thực hành:** Ví dụ chạy được theo API **Java 27** được đặt ở phần chính, với các cờ preview và JDK đúng phiên bản. Java 24/JEP 499 chỉ được giải thích để nhận diện và **nâng cấp mã cũ**, không được trình bày như API cần bắt đầu dự án mới. Nếu dự án không chấp nhận preview, dùng virtual threads với các công cụ `ExecutorService` đã chuẩn hóa, hoặc tiếp tục thiết kế tương thích trên phiên bản JDK đang hỗ trợ.

Sau bài học, bạn có thể giải thích tại sao một nhóm request đồng thời cần vòng đời có cấu trúc; viết ví dụ `fork → join → close` theo API mới; hiểu chính sách “cần tất cả” hoặc “chỉ cần một kết quả thành công”; xử lý hủy hợp tác, ngoại lệ và timeout; đánh giá chi phí trước khi áp dụng cho production.

## 2. Vấn đề: thread và future dễ vượt ra khỏi vòng đời request

Xét một endpoint tổng hợp hồ sơ người dùng. Một request cần gọi **hai dịch vụ độc lập**:

- Dịch vụ A lấy tên và thông tin người dùng.
- Dịch vụ B lấy số điểm hoặc số dư.

Gọi tuần tự dễ hiểu nhưng tổng độ trễ có thể gần bằng **tổng** hai lần chờ. Chạy song song có thể giảm độ trễ, nhưng nếu quản lý thread/future rời rạc sẽ có những câu hỏi:

1. Nếu tác vụ A thất bại, ai yêu cầu tác vụ B dừng?
2. Nếu request cha bị hủy, những tác vụ con đang chờ mạng còn chạy không?
3. Trước khi trả response, có chắc mọi công việc con đã kết thúc?
4. Quan hệ giữa request cha và các tác vụ con có hiển thị khi debug/thread dump không?
5. Timeout được kiểm soát ở cấp từng lời gọi hay trên **cả nhóm tác vụ**?

**Structured Concurrency** đặt tất cả tác vụ con vào cùng một scope. Tác vụ cha không được coi nhóm là hoàn tất khi còn các tác vụ con chạy bên trong scope chưa đóng. Đây là **quy tắc quản lý vòng đời**, không phải thuật toán làm CPU chạy nhanh hơn.

```text
Request / tác vụ cha
└── Scope: tổng hợp hồ sơ
    ├── Subtask A: gọi dịch vụ hồ sơ
    └── Subtask B: gọi dịch vụ điểm

open → fork A và B → join theo chính sách → xử lý kết quả/lỗi → close
```

Mối quan hệ này quan trọng hơn việc có bao nhiêu thread thực tế: **một scope có thể sử dụng virtual threads mặc định**, nhưng tính “có cấu trúc” đến từ phạm vi và chính sách chờ/hủy.

## 3. Những nguyên tắc còn áp dụng từ JEP 499

### 3.1. Một scope có một *owner*

Thread mở `StructuredTaskScope` là **scope owner**. Owner điều phối `fork`, `join` và `close` theo các quy tắc của API; những thread chạy subtasks không được tùy ý điều khiển scope của owner. Một subtask có thể mở **scope lồng nhau** cho công việc con của chính nó.

Nếu dùng `try`-with-resources, `close()` được gọi kể cả khi logic gặp ngoại lệ. Phạm vi và tài nguyên đi cùng cấu trúc khối:

```text
try (var scope = StructuredTaskScope.open()) {
    scope.fork(taskA);
    scope.fork(taskB);
    scope.join();
} // close() luôn được gọi khi rời khối
```

**Không dùng đoạn phác thảo này như một chương trình độc lập**; mã hoàn chỉnh theo JDK 27 nằm ở phần 5.

### 3.2. Vòng đời: fork → join → close

| Giai đoạn | Ý nghĩa | Trách nhiệm người viết |
| --- | --- | --- |
| `open()` | Tạo scope do thread hiện tại sở hữu | Chọn chính sách, cấu hình và timeout phù hợp |
| `fork(Callable)` | Khởi động subtask; mặc định chạy bằng virtual thread | Subtask phải xử lý ngắt/hủy và quản lý tài nguyên của chính mình |
| `join()` | Chờ hoặc kết thúc theo **chính sách của scope** | Kiểm tra kết quả/ngoại lệ, không suy đoán mọi task đều thành công |
| `Subtask.get()` | Lấy kết quả của subtask thành công sau khi join hợp lệ | Chỉ đọc theo quy tắc trạng thái và quyền owner |
| `close()` | Chặn công việc con thoát khỏi vòng đời scope | Đảm bảo đóng qua `try`-with-resources; hiểu rằng close có thể phải chờ |

**Đóng scope không có nghĩa công việc bị hủy ngay lập tức.** Khi cần hủy, scope yêu cầu dừng bằng **interrupt**; subtask cần hợp tác, ví dụ thao tác chờ có hỗ trợ ngắt hoặc tự kiểm tra trạng thái ngắt. `close()` **đợi các thread con thực sự kết thúc**. Nếu một subtask bị kẹt trong lời gọi không hỗ trợ hủy, `close()` có thể bị trì hoãn đáng kể, thậm chí không kết thúc nếu công việc kẹt vĩnh viễn.

### 3.3. Kết quả là chính sách của cả nhóm

Có ít nhất hai nhu cầu nghiệp vụ khác nhau:

- **Cần tất cả:** chỉ trả kết quả nếu **mọi** subtask thành công. Nếu một subtask thất bại, hủy các subtask chưa cần thiết.
- **Chỉ cần một:** nhiều nguồn cung cấp dữ liệu tương đương, chọn **một kết quả thành công**; yêu cầu các tác vụ còn lại dừng.

Trong API mới, các lựa chọn này được diễn đạt bằng **`StructuredTaskScope.Joiner`**. Không cố ánh xạ từng constructor của `ShutdownOnFailure`/`ShutdownOnSuccess` từ Java 24 sang một constructor Java 27, vì chúng không còn là kiểu API hiện hành.

## 4. Thay đổi API từ JEP 499 sang JEP 533

Đây là bảng **đối chiếu để đọc mã nguồn và lập kế hoạch nâng cấp**, không phải gợi ý dùng lại các API preview cũ:

| Việc cần làm | JDK 24 / JEP 499 — cú pháp cũ | JDK 27 / JEP 533 — cách mới |
| --- | --- | --- |
| Khai báo phạm vi | Khởi tạo `new StructuredTaskScope<>()` hoặc một scope subclass theo chính sách | Gọi `StructuredTaskScope.open(...)` |
| Cần tất cả, lỗi thì hủy | `new StructuredTaskScope.ShutdownOnFailure()` | `open()` mặc định hoặc `open(Joiner.allSuccessfulOrThrow())` |
| Chọn một kết quả thành công | `new StructuredTaskScope.ShutdownOnSuccess<T>()` | `open(Joiner.anySuccessfulOrThrow())` |
| Chờ và kiểm tra lỗi | `scope.join().throwIfFailed()` ở scope kiểu `ShutdownOnFailure` | `scope.join()`; kết quả và exception do joiner quyết định |
| Cấu hình thời hạn | `joinUntil(Instant)` trên kiểu scope cũ | `open(joiner, cf -> cf.withTimeout(Duration))` |
| Cấu trúc kiểu | `StructuredTaskScope<T>` là class | `StructuredTaskScope<T,R,R_X extends Throwable>` là interface |
| Ngoại lệ thất bại mặc định | `throwIfFailed()` ném `ExecutionException` | `join()` ném checked `ExecutionException` trên JDK 27 |

**Chú ý:** Java 25–26 có API trung gian dùng `open/Joiner`, nhưng khác Java 27 ở cách tham số hóa kiểu và ngoại lệ. Ví dụ Java 27 **không được giả định biên dịch trên Java 25/26** nếu không điều chỉnh. Ở Java 25–26, `join()` thất bại thường ném `StructuredTaskScope.FailedException` theo preview tương ứng; từ Java 27, JEP 533 điều chỉnh contract để có typed exception/`ExecutionException`. Luôn đọc Javadoc của **đúng JDK target**, không ghép snippet từ nhiều thế hệ preview.

> **Hướng nâng cấp hợp lý:** Giữ mô hình request → scope → subtasks → kết quả; thay lớp con `ShutdownOnFailure/ShutdownOnSuccess` bằng **joiner tương ứng**, thay cách cấu hình timeout, cập nhật các `catch` của `join()` và chạy lại kiểm thử interrupt/cancel. **Không thể chỉ xóa cờ preview** khi nâng cấp JDK 24 lên JDK 27.

## 5. Ví dụ hiện hành trên JDK 27: cần cả hai kết quả

Ví dụ độc lập sau sử dụng **JEP 533**; hai thao tác `Thread.sleep` chỉ mô phỏng chờ I/O, không yêu cầu mạng. Tạo tệp `ProfileDemo27.java`:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

public class ProfileDemo27 {
    record Profile(String name, int points) {}

    static String fetchName() throws InterruptedException {
        Thread.sleep(250); // Mô phỏng dịch vụ hồ sơ
        return "An";
    }

    static int fetchPoints() throws InterruptedException {
        Thread.sleep(150); // Mô phỏng dịch vụ điểm
        return 120;
    }

    static Profile loadProfile()
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open()) {
            var nameTask = scope.fork(ProfileDemo27::fetchName);
            var pointsTask = scope.fork(ProfileDemo27::fetchPoints);

            // Chính sách mặc định: tất cả phải thành công.
            scope.join();

            return new Profile(nameTask.get(), pointsTask.get());
        } // close() bao trọn vòng đời các subtask
    }

    public static void main(String[] args) throws Exception {
        System.out.println(loadProfile());
    }
}
```

**Chạy bằng JDK 27**, không phải JDK 24 hay JDK 25:

```bash
java --version
java --enable-preview --source 27 ProfileDemo27.java
```

Hoặc biên dịch và chạy bằng đúng JDK 27:

```bash
javac --enable-preview --release 27 ProfileDemo27.java
java --enable-preview ProfileDemo27
```

Kết quả:

```text
Profile[name=An, points=120]
```

Tại sao chương trình hợp lệ?

1. `open()` tạo scope mặc định; `fork` khởi động hai subtasks trên virtual threads.
2. Tác vụ cha tiếp tục đến `join()` và đợi cả hai **thành công**, hoặc thất bại theo chính sách.
3. Khi `join()` thành công, `nameTask.get()` và `pointsTask.get()` được phép lấy kết quả.
4. Nếu một subtask thất bại, mặc định `join()` ném **`ExecutionException`**; subtask còn lại bị yêu cầu dừng, và `close()` đảm bảo các thread con kết thúc trước khi khối kết thúc.
5. Tổng thời gian chờ trong ví dụ thường gần thời gian tác vụ **chậm hơn**, cộng chi phí lập lịch, chứ không phải tổng hai thời gian. Đó không phải SLA được bảo đảm.

**Tránh lỗi:** không gọi `nameTask.get()` trước `join()`; không đặt `join()` bên ngoài khối `try`; không nuốt ngoại lệ mà vẫn trả một hồ sơ “đầy đủ” với dữ liệu trống.

### 5.1. Ví dụ “cần cả ba kết quả” với Joiner

Khi các subtasks có **cùng kiểu kết quả**, `Joiner.allSuccessfulOrThrow()` tạo danh sách kết quả theo **thứ tự fork**, không phải thứ tự hoàn tất. Ví dụ JDK 27:

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public class AllResults27 {
    static List<String> lookupAll()
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>allSuccessfulOrThrow())) {

            scope.fork(() -> {
                Thread.sleep(200);
                return "A";
            });
            scope.fork(() -> {
                Thread.sleep(60);
                return "B";
            });
            scope.fork(() -> "C");

            return scope.join();
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(lookupAll());
    }
}
```

Kết quả:

```text
[A, B, C]
```

**Phân biệt:** subtasks có thể kết thúc theo C–B–A, nhưng joiner này trả `List` theo thứ tự **đăng ký fork**. Không suy ra rằng log, thao tác ghi tệp hay yêu cầu mạng bên trong các subtasks cũng chạy đúng thứ tự ấy.

## 6. Ví dụ JDK 27: chỉ cần một subtask thành công

Giả sử hai nguồn tìm kiếm có thể thay thế nhau. Khi một nguồn trả dữ liệu hợp lệ, có thể dừng chờ nguồn còn lại. Dùng `Joiner.anySuccessfulOrThrow()`:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public class FirstSuccess27 {
    static String search(String source, long delayMs)
            throws InterruptedException {
        Thread.sleep(delayMs);
        return "Kết quả từ " + source;
    }

    static String searchFirst()
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>anySuccessfulOrThrow())) {

            scope.fork(() -> search("nguồn A", 400));
            scope.fork(() -> search("nguồn B", 100));

            return scope.join();
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(searchFirst());
    }
}
```

Trong điều kiện thực thi thông thường, nguồn B xong trước và chương trình in:

```text
Kết quả từ nguồn B
```

Nhưng **thứ tự hoàn tất phụ thuộc scheduler**, nên unit test không nên khẳng định “B luôn thắng” nếu không dùng cơ chế đồng bộ kiểm soát được. API cam kết **trả một kết quả thành công**; nếu **tất cả** subtasks thất bại thì joiner ném `ExecutionException`. Khi đã chọn được kết quả, scope yêu cầu subtasks còn lại dừng bằng interrupt; **đóng scope vẫn phải đợi các thread còn hoạt động kết thúc**.

### Chọn chính sách đúng bài toán

| Nghiệp vụ | Chính sách phù hợp |
| --- | --- |
| Tổng hợp đơn hàng cần cả tên khách và giá | `open()` hoặc `Joiner.allSuccessfulOrThrow()` |
| Quét nhiều nguồn dữ liệu tương đương, lấy một kết quả thành công | `Joiner.anySuccessfulOrThrow()` |
| Chạy nhiều tác vụ, cần trả về cả trạng thái thành công/thất bại của từng tác vụ | Chọn joiner/thiết kế tập hợp kết quả riêng, không dùng fail-fast một cách mặc định |
| Một nguồn thất bại nhưng nguồn khác cần hoàn tất để trả bản báo cáo đầy đủ | Xác định chính sách dữ liệu thiếu và gom kết quả có kiểu, thay vì tự giả định mọi lỗi phải hủy cả nhóm |

Đừng sử dụng “thành công đầu tiên” nếu hai tác vụ có **side effect không thể hoàn tác**, chẳng hạn thanh toán hai nơi hoặc ghi hai bản ghi. Hủy qua interrupt không đồng nghĩa undo một lệnh đã gửi tới dịch vụ ngoài.

## 7. Timeout và cancellation: hiểu đúng hợp đồng

Một request web thường có deadline. Nếu các subtask có thể chờ quá lâu, giới hạn thời gian ở **scope** giúp kiểm soát thời gian chờ của **cả nhóm**, song vẫn cần timeout tại từng API I/O.

Ví dụ **JDK 27**:

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public class ScopeTimeout27 {
    static void run() throws InterruptedException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>allSuccessfulOrThrow(),
                cf -> cf.withTimeout(Duration.ofMillis(150)))) {

            scope.fork(() -> {
                Thread.sleep(2_000);
                return "Hoàn tất";
            });

            System.out.println(scope.join());
        } catch (ExecutionException e) {
            if (e.getCause()
                    instanceof StructuredTaskScope.CancelledByTimeoutException) {
                System.err.println("Hết thời gian chờ của scope");
            } else {
                System.err.println("Subtask lỗi: " + e.getCause());
            }
        }
    }

    public static void main(String[] args) throws Exception {
        run();
    }
}
```

Đối với JDK 27 và joiner này, nếu timeout xảy ra trước khi các tác vụ hoàn tất, `join()` ném **`ExecutionException` có cause là `CancelledByTimeoutException`**. Đây là một chi tiết **phụ thuộc preview JDK 27**; cách ném ngoại lệ ở Java 25–26 khác nên phải cập nhật `catch` khi nâng cấp.

**Timeout không bảo đảm kết thúc tác vụ đúng sau 150 ms.** Scope bị hủy, subtasks được interrupt và `close()` phải chờ cho đến khi các thread con thực sự kết thúc. Với tác vụ chờ bằng `Thread.sleep`, interrupt thường giúp kết thúc nhanh. Với I/O/driver/native call không hỗ trợ interrupt, cần cấu hình timeout riêng và hiểu hành vi của client.

### 7.1. Subtask phải hợp tác với interrupt

Đoạn sau là một mẫu cơ bản khi tác vụ có vòng lặp:

```java
static void doWork() throws InterruptedException {
    while (!Thread.currentThread().isInterrupted()) {
        // Thực hiện một bước nhỏ và có thể bị ngắt.
        Thread.sleep(100);
    }
}
```

Nếu phương thức bắt `InterruptedException` mà không ném lại, hãy **khôi phục cờ ngắt** khi thích hợp, giải phóng tài nguyên và ngừng công việc. Tránh bắt mọi `Exception` rồi tiếp tục chạy vô hạn. Dữ liệu được ghi ra hệ thống ngoài trước khi hủy có thể đã được xử lý: dùng **idempotency key, giao dịch, timeout, retry có giới hạn** khi nghiệp vụ đòi hỏi.

### 7.2. Parent bị interrupt khi đang join

`join()` có thể ném `InterruptedException`. Với `try`-with-resources, phần đóng scope vẫn xảy ra, hủy tác vụ chưa xong và đợi chúng kết thúc. Quy trình xử lý nên **tôn trọng tín hiệu hủy**: ném lại `InterruptedException` nếu chữ ký cho phép; không biến nó thành “thành công” hay nuốt rồi tiếp tục gửi response.

Khi dùng các scope lồng nhau, cần đóng đúng thứ tự và không làm sai cấu trúc binding của `ScopedValue`. Vi phạm quy tắc cấu trúc có thể dẫn tới `StructureViolationException`.

## 8. Virtual threads, Scoped Values và khả năng quan sát

### 8.1. Structured Concurrency và virtual threads không đồng nghĩa

**Virtual thread** là cơ chế chạy tác vụ nhẹ, hữu ích cho công việc đợi I/O; đã là tính năng chính thức từ Java 21. **Structured Concurrency** là **cách gắn vòng đời và lỗi của các tác vụ** với tác vụ cha; API tiếp tục preview ở JDK 27.

- `StructuredTaskScope.open()` theo mặc định tạo virtual thread cho mỗi subtask được fork.
- Có thể cấu hình `ThreadFactory` phù hợp nếu thực sự cần. Điều đó không xóa các nguyên tắc scope/owner.
- Virtual threads không tăng tốc bản chất của tính toán CPU-bound khi số core cố định.
- **Một scope không phải rate limiter hay giới hạn toàn cục cho số subtask.** Nếu fork hàng chục nghìn request đồng thời, hệ thống ngoài vẫn có thể quá tải; cần semaphore, giới hạn request và connection pool độc lập.

### 8.2. Scoped Values trong cây tác vụ

**Scoped Values** đã là API **chuẩn từ Java 25 (JEP 506)**, dùng để truyền ngữ cảnh bất biến theo phạm vi. Khi scope được mở trong một vùng có binding `ScopedValue`, các subtask có thể **thừa hưởng binding** theo quy tắc API; scope lồng nhau cũng phản ánh cây ngữ cảnh đó. Đây là giải pháp phù hợp khi cần truyền request ID hoặc metadata đọc-only mà không sao chép `ThreadLocal` thủ công qua từng virtual thread.

**Không đặt đối tượng mutable chia sẻ không đồng bộ vào scoped context** rồi giả định mọi truy cập sẽ an toàn. Cơ chế truyền binding không thay thế đồng bộ dữ liệu hay chính sách sở hữu tài nguyên.

### 8.3. Gỡ lỗi theo cây công việc

Một ưu điểm thực tế của cấu trúc cha–con là công cụ giám sát có thể thể hiện scope và các subtasks dưới dạng cây. Với JVM hỗ trợ, kiểm tra thread dump bằng `jcmd` và dùng JDK Flight Recorder khi cần phân tích độ trễ, tác vụ chậm hoặc chờ I/O. Gắn tên scope khi được hỗ trợ giúp quản trị dễ hơn; **tên thread, thứ tự log và thời điểm kết thúc không phải kết quả nghiệp vụ có tính xác định**.

## 9. Khi nào chọn StructuredTaskScope hay một giải pháp đã chuẩn hóa?

| Nhu cầu | Lựa chọn |
| --- | --- |
| Một request phân nhánh 2–10 tác vụ I/O độc lập, cần hủy nhóm khi có lỗi | **Structured Concurrency** phù hợp về mô hình, nhưng API `StructuredTaskScope` vẫn preview; chỉ triển khai sau khi chấp nhận ràng buộc phiên bản |
| Ánh xạ nhiều phần tử stream bằng virtual threads, có giới hạn số mapper và giữ encounter order | `Gatherers.mapConcurrent` (**chuẩn Java 24+**) |
| Quản lý virtual threads nhưng không sử dụng API preview | `Executors.newVirtualThreadPerTaskExecutor()` (**chuẩn Java 21+**), kết hợp `Future` và xử lý hủy/chờ tường minh |
| Pipeline bất đồng bộ nhiều bước, tích hợp với API `CompletionStage` | `CompletableFuture` hoặc thư viện được bảo trì phù hợp |
| Nhiều lời gọi tới một dịch vụ có hạn mức QPS | Rate limiter, semaphore và timeout I/O; không chỉ dựa vào scope |

**Ví dụ `ExecutorService` ổn định trên Java 21+:**

```java
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class StableAlternative {
    static String fetchName() {
        return "An";
    }

    static Integer fetchPoints() {
        return 120;
    }

    public static void main(String[] args) throws Exception {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            Future<String> name = executor.submit(
                StableAlternative::fetchName
            );
            Future<Integer> points = executor.submit(
                StableAlternative::fetchPoints
            );

            try {
                System.out.println(name.get() + ": " + points.get());
            } finally {
                name.cancel(true);
                points.cancel(true);
            }
        }
    }
}
```

Đây là **API chuẩn**, nhưng khác Structured Concurrency: `Future` không tự tổ chức quan hệ cha–con và các chính sách fail-fast/first-success như một scope, nên ứng dụng phải chủ động truyền lỗi, hủy công việc không còn cần thiết và xử lý trường hợp `close()` chờ tác vụ bị kẹt. Chỉ nên lựa chọn vì yêu cầu tương thích, không phải vì nó tương đương mọi tính năng của Structured Concurrency.

## 10. Kiểm thử, nâng cấp và lỗi thường gặp

### 10.1. Không trộn snippet của các phiên bản preview

Những lỗi dễ gặp:

- `new StructuredTaskScope.ShutdownOnFailure()`: cách viết Java 24, **không phải** API Java 27.
- `scope.join().throwIfFailed()`: kiểu trả về và chuỗi xử lý cũ, **không phải** cách đọc lỗi của `open()` hiện hành.
- `catch (StructuredTaskScope.FailedException e)`: ví dụ Java 25/26; không phải lỗi mặc định từ `join()` của Java 27.
- Khai báo `StructuredTaskScope<T,R>` từ Java 25/26 rồi đưa nguyên sang Java 27: Java 27 dùng **ba tham số kiểu**.
- Dùng `joinUntil(Instant)` từ Java 24 như API timeout phổ thông: ở JDK 27 nên dùng `Configuration.withTimeout(Duration)` trên factory tương ứng.

**Nguyên tắc:** API ở mức preview chỉ được kiểm chứng với **đúng bản JDK**, không tự giả định source compatibility hoặc binary compatibility khi lên major version.

### 10.2. Cờ biên dịch và chạy

Tính năng **Structured Concurrency trên JDK 27** yêu cầu:

```bash
# Kiểm tra phiên bản công cụ
java --version
javac --version

# Chạy tệp nguồn trực tiếp
java --enable-preview --source 27 ProfileDemo27.java

# Hoặc biên dịch và chạy class
javac --enable-preview --release 27 ProfileDemo27.java
java --enable-preview ProfileDemo27
```

**Chỉ dùng lệnh này khi `java`/`javac` thật sự là JDK 27.** Không dùng `--release 24` trong lệnh biên dịch JDK 27 để mong tái hiện preview Java 24; preview được ràng buộc với phiên bản của chính compiler/JVM.

Khi đối chiếu bài học gốc JEP 499 trên **JDK 24**, cờ phiên bản tương ứng là `--enable-preview --source 24` (source-file mode) hoặc `javac --enable-preview --release 24`. Đó là **cấu hình lịch sử để phục hiện bản JDK 24**, không phải hướng dẫn triển khai hiện hành.

### 10.3. Các kịch bản kiểm thử quan trọng

1. **Tất cả thành công:** hai subtasks lần lượt trả giá trị, `join()` thành công và kết quả được tổng hợp đúng.
2. **Một subtask thất bại:** xác nhận ngoại lệ xuất hiện ở owner, các tác vụ khác được yêu cầu hủy và lỗi nghiệp vụ không bị nuốt.
3. **Nguồn nhanh nhất thành công:** dùng `anySuccessfulOrThrow()`, xác nhận trả đúng **một** kết quả; không mặc định chính xác nguồn nào thắng khi chạy trên scheduler thực.
4. **Tất cả nguồn thất bại:** chính sách “first success” phải báo lỗi, không trả `null` như một kết quả thành công.
5. **Timeout:** đặt timeout nhỏ hơn thời gian chờ giả lập; trên JDK 27 kiểm tra `ExecutionException` có `CancelledByTimeoutException` là cause khi dùng joiner mặc định thích hợp.
6. **Subtask không hợp tác:** dùng môi trường test có kiểm soát để nhận biết một tác vụ không phản ứng interrupt có thể làm `close()` chậm; không tạo vòng lặp vô hạn trong bộ test tự động.
7. **Tải thực tế:** đo throughput, p95/p99, pool kết nối, số request đến dịch vụ đích và rò rỉ tài nguyên; không dùng riêng thời gian `Thread.sleep` để kết luận hiệu quả production.

Nếu benchmark Structured Concurrency, so sánh với giải pháp thay thế theo **cùng chính sách hủy/lỗi và cùng mức concurrency**. Nếu không, chênh lệch thời gian có thể đến từ khác biệt nghiệp vụ, không phải do bản thân API.

## 11. Bài tập thực hành

1. **Phân biệt hai mô hình:** giải thích tại sao `ExecutorService` có virtual threads không tự đảm bảo mọi future gắn với request cha như một scope có cấu trúc.
2. **Tổng hợp kết quả:** sửa `ProfileDemo27` để thêm subtask lấy số lượng đơn hàng; chỉ trả `Profile` khi cả ba thành công.
3. **Fail-fast:** trong `ProfileDemo27`, làm một subtask ném `IllegalStateException`. Kiểm tra `ExecutionException.getCause()` và xác nhận không trả hồ sơ thành công.
4. **First success:** cho nguồn A thất bại trước, nguồn B thành công sau; kiểm tra `anySuccessfulOrThrow()` có chờ nguồn B và trả kết quả B.
5. **Timeout:** chạy `ScopeTimeout27` rồi tăng thời hạn lớn hơn thời gian ngủ; so sánh nhánh thành công và nhánh timeout.
6. **Nâng cấp:** tìm trong mã Java 24 các vị trí dùng `ShutdownOnFailure`, `ShutdownOnSuccess`, `joinUntil` và `throwIfFailed`; lập checklist chuyển sang `open/Joiner/withTimeout`, xử lý ngoại lệ kiểu Java 27 và kiểm thử lại.

**Gợi ý kiểm tra:** (1) khác biệt nằm ở chính sách vòng đời/hủy chứ không phải thread vật lý; (3) với Java 27, `join()` báo lỗi qua `ExecutionException` theo chính sách mặc định; (4) “first success” không có nghĩa “first completion”; (6) không thể chỉ thay tên class hoặc bỏ cờ preview.

## 12. Tài liệu chính thức theo đúng phiên bản

- [OpenJDK — JEP 499: Structured Concurrency (Fourth Preview)](https://openjdk.org/jeps/499): ngữ cảnh gốc của Java 24.
- [Oracle JDK 24 — Structured Concurrency](https://docs.oracle.com/en/java/javase/24/core/structured-concurrency.html): vòng đời fork/join/close và ví dụ API preview lần 4.
- [Oracle JDK 24 — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html), [`ShutdownOnFailure`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.ShutdownOnFailure.html): để nhận diện code **cũ** khi nâng cấp.
- [OpenJDK — JEP 505](https://openjdk.org/jeps/505), [JEP 525](https://openjdk.org/jeps/525): các đợt preview Java 25–26 và thay đổi thiết kế.
- [OpenJDK — JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): trạng thái hiện hành ở Java 27.
- [Oracle JDK 27 — Structured Concurrency](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html): quy trình sử dụng và `Joiner` theo bản Java 27.
- [Oracle JDK 27 API — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html), [`Joiner`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): chữ ký kiểu, chính sách, timeout và ngoại lệ.
- [OpenJDK — JEP 444: Virtual Threads](https://openjdk.org/jeps/444): nền tảng virtual threads chính thức từ Java 21.
- [OpenJDK — JEP 506: Scoped Values](https://openjdk.org/jeps/506): cơ chế binding ngữ cảnh đã chuẩn hóa trong Java 25.

**Tổng kết:** JEP 499 là mốc **preview lần 4 của Java 24**, không phải lời khẳng định rằng API cũ đã ổn định. Giá trị bền vững là mô hình **cha quản lý vòng đời tác vụ con, fork/join/close và chính sách truyền lỗi/hủy**. Nếu thử API hiện đại trên JDK 27, dùng **`StructuredTaskScope.open(...)` + `Joiner`**, bật preview cho **đúng JDK 27**, và xem xét khả năng thay đổi trong các bản Java sau.
