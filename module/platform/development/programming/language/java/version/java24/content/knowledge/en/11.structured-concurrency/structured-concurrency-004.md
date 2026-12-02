# `ShutdownOnFailure` và lan truyền lỗi bằng `throwIfFailed`

> **Chương: Structured Concurrency — Java 24.** Trong **JDK 24**, **JEP 499 (Structured Concurrency, Fourth Preview)** cung cấp `StructuredTaskScope.ShutdownOnFailure` để chạy nhiều tác vụ con và **hủy các tác vụ còn dang dở nếu một tác vụ thất bại**. Sau `join()`, `throwIfFailed()` chuyển lỗi của tác vụ con thành lỗi mà tác vụ cha phải xử lý. **Lưu ý bắt buộc khi áp dụng hiện nay (29/11/2026):** `ShutdownOnFailure` và `throwIfFailed` thuộc **API preview lịch sử của JDK 21–24**, đã **không còn trong thiết kế API từ JDK 25**. Trên **JDK 27**, Structured Concurrency **vẫn preview (JEP 533)** và được sử dụng qua `StructuredTaskScope.open(...)`, `Joiner` và `join()`. Phần JDK 24 dưới đây dùng để hiểu, kiểm thử và di trú mã cũ; **không khuyến nghị bắt đầu dự án mới với API đó**. JDK 28 dự kiến đưa tính năng thành final theo JEP 543 (đã được tích hợp vào nhánh phát triển nhưng **chưa phải bản GA tại thời điểm bài viết**).

## 1. Bài toán: nhiều tác vụ nhưng chỉ một kết quả nghiệp vụ

Giả sử một endpoint cần đồng thời lấy **thông tin tài khoản** và **ưu tiên ngôn ngữ** từ hai dịch vụ. Kết quả cuối cùng chỉ có ý nghĩa khi **cả hai đều thành công**.

Nếu tự tạo các thread hoặc `Future` không có giao thức vòng đời rõ ràng, có thể xảy ra các vấn đề:

- Tác vụ A lỗi nhưng tác vụ B vẫn chạy, tiêu tốn tài nguyên không còn cần thiết.
- Thread cha chỉ quan sát lỗi qua một `Future.get()` được gọi sau cùng; lỗi của tác vụ khác dễ bị bỏ sót.
- Request kết thúc nhưng tác vụ con vẫn hoạt động, tạo **orphan work**.
- Khi hủy request, không rõ có phải chờ tất cả tác vụ con dừng trước khi trả quyền điều khiển hay không.

**Structured concurrency** xem một tập tác vụ con như **một đơn vị có vòng đời lồng trong tác vụ cha**. Mỗi `StructuredTaskScope` có một **owner thread**, và việc đóng scope phải bảo đảm các thread thuộc scope đã kết thúc.

```mermaid
flowchart TD
    A["Request / owner thread"] --> B["Mở StructuredTaskScope"]
    B --> C["fork: lấy tài khoản"]
    B --> D["fork: lấy tùy chọn"]
    C --> E{"Có subtask thất bại?"}
    D --> E
    E -->|"Không"| F["join thành công, lấy cả hai kết quả"]
    E -->|"Có"| G["Báo dừng và interrupt các subtask chưa hoàn tất"]
    G --> H["Owner nhận lỗi"]
    F --> I["Đóng scope: bảo đảm các task đã kết thúc"]
    H --> I
    I --> J["Request kết thúc"]
```

Sơ đồ mô tả **chính sách khi cần toàn bộ kết quả**, không hứa một thứ tự thực thi xác định. Thời điểm một subtask lỗi và việc subtask khác hoàn tất là các sự kiện có thể **race** với nhau.

## 2. API cụ thể của JDK 24: `ShutdownOnFailure`

JEP 499 sử dụng lớp:

```java
java.util.concurrent.StructuredTaskScope.ShutdownOnFailure
```

Đây là một **preview API**. `ShutdownOnFailure` thực hiện chính sách:

1. **Ghi nhận lỗi của subtask đầu tiên thất bại** mà scope quan sát được.
2. **Shutdown scope** để không khởi chạy thêm tác vụ mới và phát **interrupt** đến các subtask đang chạy chưa hoàn tất.
3. **Đánh thức owner** nếu owner đang chờ `join()`/`joinUntil(...)`.
4. Sau khi owner đã join, **`throwIfFailed()` ném lỗi** hoặc không làm gì nếu không có subtask thất bại.
5. Khi ra khỏi `try-with-resources`, **`close()` bảo đảm chờ các subtask còn đang chạy kết thúc**, kể cả khi `join()` được đánh thức sớm.

### Các thao tác và trách nhiệm

| API trong **JDK 24** | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `new StructuredTaskScope.ShutdownOnFailure()` | Mở scope có chính sách dừng khi gặp lỗi | Mặc định tạo **virtual thread** cho mỗi `fork` |
| `scope.fork(Callable<T>)` | Khởi chạy subtask trả về `T` | Trả `Subtask<T>`, trong JDK 24 cũng triển khai `Supplier<T>` |
| `scope.join()` | Owner chờ đến khi mọi subtask kết thúc **hoặc một subtask thất bại/shutdown** | **Không tự ném `ExecutionException`** khi subtask lỗi |
| `scope.throwIfFailed()` | Sau join, chuyển lỗi subtask đầu tiên thành lỗi của owner | Ném `ExecutionException` với **cause** là lỗi gốc |
| `scope.throwIfFailed(mapper)` | Chuyển lỗi gốc thành exception do ứng dụng chọn | Mapper được gọi với `Throwable` đầu tiên |
| `scope.joinUntil(Instant)` | Join có deadline | Có thể ném `TimeoutException` hoặc `InterruptedException` |
| `scope.close()` | Đóng scope, shutdown và chờ subtasks kết thúc | Không đồng nghĩa hủy cưỡng bức tác vụ bất hợp tác |

Điểm cần nhớ: **`join()` và `throwIfFailed()` có hai vai trò khác nhau trong JDK 24**. `join()` là điểm đồng bộ và cho phép owner quan sát kết thúc/chính sách shutdown; `throwIfFailed()` là điểm **kiểm tra và lan truyền lỗi nghiệp vụ**. Chỉ gọi `join()` rồi đọc kết quả của mọi subtask **chưa đủ**.

## 3. Trình tự đúng: `fork → join → throwIfFailed → get`

Đoạn cốt lõi của JDK 24:

```java
try (var scope = new StructuredTaskScope.ShutdownOnFailure()) {
    Supplier<String> name = scope.fork(() -> fetchName());
    Supplier<Integer> score = scope.fork(() -> fetchScore());

    scope.join();          // Đợi tất cả thành công, hoặc bị đánh thức do lỗi.
    scope.throwIfFailed(); // Kiểm tra lỗi TRƯỚC khi đọc kết quả.

    // Chỉ đến đây khi cả hai tác vụ đã thành công.
    return name.get() + ": " + score.get();
}
```

`name` và `score` là các handle do `fork` trả về, không phải `Supplier` tính lười thông thường: **subtask đã được chạy khi fork**. `get()` chỉ trả về kết quả của một subtask đã thành công; nếu subtask chưa hoàn tất, lỗi hoặc owner chưa join, nó có thể ném `IllegalStateException`.

**Vì sao thứ tự quan trọng?** `join()` có thể trở về **trước khi** mọi subtask thực sự kết thúc nếu một tác vụ lỗi và chính sách thực hiện shutdown. `throwIfFailed()` làm owner biết có lỗi **trước** khi truy cập `get()` của một subtask khác có thể đã bị hủy.

### Bảng trạng thái

| Tình huống | `join()` của `ShutdownOnFailure` | `throwIfFailed()` | Có được đọc cả hai `get()`? |
| --- | --- | --- | --- |
| Cả hai thành công | Trả về khi đã hoàn tất | Không ném | Có |
| Một subtask ném exception | Có thể trở về sớm sau khi scope shutdown | **Ném `ExecutionException`** | Không; không đi tiếp tới đoạn đọc |
| Nhiều subtask thất bại gần nhau | Có thể trở về sớm | Chỉ ghi nhận **một lỗi đầu tiên** theo chính sách | Không |
| Owner bị interrupt khi join | `join()` ném `InterruptedException` | Không được gọi trên đường thực thi thông thường | Không |
| Deadline của `joinUntil` hết | `joinUntil` ném `TimeoutException` | Không được gọi trừ khi ứng dụng chủ động xử lý | Không |

**Không dùng `join` như `CompletableFuture.allOf` có thể tự động mang lỗi tương tự.** Chính sách của API JDK 24 tách rõ bước join và bước ném exception.

## 4. Ví dụ đầy đủ: thành công và thất bại với JDK 24

Tạo tệp **`ShutdownOnFailure24.java`**:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.function.Supplier;

public class ShutdownOnFailure24 {

    record Account(String owner, int id) {}

    static Account fetchAccount(boolean fail) throws InterruptedException {
        Thread.sleep(30);
        if (fail) {
            throw new IllegalStateException("Không truy cập được Account Service");
        }
        return new Account("An", 42);
    }

    static String fetchLocale() throws InterruptedException {
        Thread.sleep(100);
        return "vi";
    }

    static String assemble(boolean fail)
            throws InterruptedException, ExecutionException {
        try (var scope = new StructuredTaskScope.ShutdownOnFailure()) {
            Supplier<Account> account = scope.fork(() -> fetchAccount(fail));
            Supplier<String> locale = scope.fork(ShutdownOnFailure24::fetchLocale);

            scope.join();
            scope.throwIfFailed();

            // Chỉ truy cập khi cả hai subtasks thành công.
            return account.get().owner() + "#" + account.get().id()
                    + ", locale=" + locale.get();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        try {
            System.out.println("OK: " + assemble(false));
            assemble(true);
        } catch (ExecutionException e) {
            Throwable original = e.getCause();
            System.out.println("ERROR: " + original.getClass().getSimpleName()
                    + " - " + original.getMessage());
        }
    }
}
```

**Chỉ biên dịch và chạy đoạn này trên JDK 24 (preview lần 4):**

```sh
java --version
javac --version

javac --enable-preview --release 24 ShutdownOnFailure24.java
java --enable-preview ShutdownOnFailure24
```

Một kết quả hợp lệ:

```text
OK: An#42, locale=vi
ERROR: IllegalStateException - Không truy cập được Account Service
```

Giải thích:

- Lần `assemble(false)`, cả hai lời gọi thành công; `join` hoàn tất, `throwIfFailed` không làm gì và dữ liệu được kết hợp.
- Lần `assemble(true)`, `fetchAccount` ném `IllegalStateException`; `ShutdownOnFailure` ghi nhận lỗi, shutdown và **interrupt** `fetchLocale` nếu chưa hoàn tất.
- `throwIfFailed` ném **`ExecutionException`** chứa lỗi gốc. Caller lấy `e.getCause()` để xác định lỗi nghiệp vụ.
- `try-with-resources` vẫn **đợi các subtasks kết thúc** trước khi thoát khỏi scope. Không phụ thuộc vào tốc độ hủy chính xác hoặc việc `fetchLocale` có bị interrupt trên mọi lần chạy.

`Thread.sleep` chỉ mô phỏng I/O có thể bị interrupt. Khi đưa sang HTTP/DB thật, phải kiểm tra API I/O, timeout của client, khả năng hủy và chính sách đóng tài nguyên của thư viện đang sử dụng.

## 5. `throwIfFailed()` lan truyền lỗi như thế nào?

### Dạng không tham số

```java
scope.join();
scope.throwIfFailed(); // throws ExecutionException
```

Nếu không có lỗi, phương thức **trả về bình thường**. Nếu một subtask đã thất bại, scope ném `ExecutionException` với:

- `e.getCause()`: **`Throwable` mà subtask đã ném**.
- Stack trace bao gồm vị trí owner kiểm tra lỗi và cause của subtask. Đây là cách tránh lỗi bị giấu trong thread con.
- Lỗi được chọn là **lỗi đầu tiên được ghi nhận**, không phải danh sách tất cả lỗi; thứ tự các tác vụ chạy song song không được đảm bảo.

Khi ứng dụng cần phân loại lỗi:

```java
try {
    scope.join();
    scope.throwIfFailed();
} catch (ExecutionException e) {
    Throwable cause = e.getCause();
    if (cause instanceof java.io.IOException) {
        // Chuyển thành lỗi dịch vụ phụ thuộc không sẵn sàng.
    }
    throw e;
}
```

Đoạn mã trên giả định đang nằm trong method **có khai báo `throws ExecutionException, InterruptedException`**; việc `IOException` có xuất hiện hay không phụ thuộc các `Callable` thực tế.

### Dạng cung cấp exception factory

```java
scope.join();
scope.throwIfFailed(cause ->
        new IllegalStateException("Không tổng hợp được dữ liệu", cause));
```

Overload `throwIfFailed(Function<Throwable, ? extends X>)` sử dụng **lỗi gốc** làm đầu vào và ném exception **do ứng dụng tạo**. Cách này hữu ích khi tầng service muốn chuyển lỗi subtask thành một exception domain rõ ràng.

**Đừng làm mất cause** khi tạo exception mới:

```java
// Không nên: làm mất mối liên hệ nhân quả.
scope.throwIfFailed(cause -> new IllegalStateException("Thất bại"));

// Tốt hơn: giữ lỗi gốc làm cause.
scope.throwIfFailed(cause -> new IllegalStateException("Thất bại", cause));
```

Với hệ thống production, nên ghi **một lỗi đủ bối cảnh ở biên request**, tránh mỗi subtask cùng log cả stack trace gây trùng log. Không in token, dữ liệu cá nhân hay request payload nhạy cảm khi tạo exception message.

## 6. `joinUntil`, timeout và `InterruptedException`

Có thể áp dụng deadline cho việc đợi các subtask trong **JDK 24**:

```java
import java.time.Instant;
import java.util.concurrent.TimeoutException;

// Bên trong try-with-resources của ShutdownOnFailure:
scope.joinUntil(Instant.now().plusSeconds(2));
scope.throwIfFailed();
```

`joinUntil` có thể:

- Trả về khi mọi subtask hoàn thành hoặc khi scope shutdown vì lỗi.
- Ném `TimeoutException` nếu deadline đến trước khi có kết quả.
- Ném `InterruptedException` nếu owner bị interrupt.

Khi một exception làm luồng thoát khỏi `try-with-resources`, **`close()` vẫn phải chờ** các subtask được dừng; điều này có thể **kéo dài hơn deadline** nếu tác vụ con không hợp tác với interruption. Vì thế **deadline của `joinUntil` không phải bảo đảm tổng thời gian request có giới hạn cứng**.

### Tác vụ con phải hợp tác khi bị hủy

```java
static String queryService() throws InterruptedException {
    // Đoạn ví dụ mô phỏng một thao tác có thể bị interrupt.
    Thread.sleep(2_000);
    return "DONE";
}
```

Nếu code tầng dưới bắt `InterruptedException`, có thể:

- **Truyền tiếp** `InterruptedException` khi chữ ký cho phép; hoặc
- **Khôi phục cờ ngắt** bằng `Thread.currentThread().interrupt()` rồi thoát công việc theo hợp đồng ứng dụng.

Không viết vòng lặp vô hạn `while (true) { try { Thread.sleep(...); } catch (InterruptedException ignored) {} }` trong subtask: nó có thể làm scope không bao giờ đóng xong.

### Hủy theo chính sách khác với cưỡng bức dừng thread

`ShutdownOnFailure` phát **interrupt** đến thread đang chạy, nhưng **không** bảo đảm một thao tác native, socket driver hay thư viện bên ngoài đang chờ sẽ kết thúc ngay. Thực hành đúng là phối hợp:

1. Deadline ở tầng request/scope.
2. Timeout của client HTTP/DB/queue.
3. Interrupt handling của subtask.
4. Cleanup qua `try-with-resources` ở từng subtask.
5. Metric theo dõi số request hủy và thời gian từ khi hủy tới khi mọi subtask thực sự kết thúc.

## 7. Owner thread, đóng scope và tính cấu trúc

Structured concurrency không chỉ là cách dễ hơn để tạo virtual threads. Nó đặt **quy tắc sở hữu và vòng đời**:

- **Owner thread** là thread đã tạo scope; `join` và `close` chỉ do owner thực hiện. Vi phạm có thể gây `WrongThreadException`.
- Scope phải được **đóng** trước khi phương thức cấp trên coi công việc hoàn tất. Dùng `try-with-resources`.
- Khi có subtask được fork, owner phải thực hiện `join`/`joinUntil` theo hợp đồng trước khi lấy outcome; nếu không, `get` có thể ném `IllegalStateException` và việc đóng scope có thể báo lỗi dùng sai giao thức.
- Subtask có thể mở **nested scopes**. Các scope tạo cây parent-child, giúp lifetime và kế thừa một số ngữ cảnh được quản lý theo cấu trúc.
- Một scope được đóng **đợi subtasks thật sự kết thúc** trước khi owner thoát khối. Đây là ưu điểm về tính đúng đắn nhưng cũng là lý do subtask không hợp tác với cancellation nguy hiểm.

```mermaid
sequenceDiagram
    participant P as Owner
    participant S as ShutdownOnFailure scope
    participant A as Subtask A
    participant B as Subtask B
    P->>S: Mở try-with-resources
    P->>S: fork(A), fork(B)
    S->>A: Chạy virtual thread
    S->>B: Chạy virtual thread
    P->>S: join()
    A-->>S: Ném exception
    S->>B: Interrupt nếu còn chạy
    S-->>P: join thức dậy
    P->>S: throwIfFailed()
    S-->>P: ExecutionException(cause=A lỗi)
    P->>S: close()
    Note over P,S: Chờ B thực sự kết thúc
    S-->>P: Scope đã đóng
```

**Cẩn thận:** `ShutdownOnFailure` chỉ là một **chính sách**. Dùng nó khi **tất cả subtask phải thành công**. Khi chỉ cần kết quả nhanh nhất thành công, chính sách `ShutdownOnSuccess` của **JDK 24** có ý nghĩa khác; trong API mới có các `Joiner` tương ứng. Không dùng fail-fast cho công việc phải ghi đủ tất cả sự kiện/đảm bảo hoàn thành từng tác vụ.

## 8. So sánh với `Future`, `CompletableFuture` và `ExecutorService`

| Khía cạnh | `ShutdownOnFailure` trong JDK 24 | `Future`/`ExecutorService` | `CompletableFuture` |
| --- | --- | --- | --- |
| Phạm vi tác vụ | Các subtasks nằm trong lexical scope | Cần quản lý executor và từng future | Có thể tạo chuỗi bất đồng bộ vượt phạm vi gọi |
| Hủy khi một subtask lỗi | Chính sách tự shutdown và interrupt các subtasks chưa xong | Thường phải tự `cancel(true)` các future còn lại | Có chính sách completion riêng; `cancel` không tương đương interrupt mọi tác vụ đang chạy |
| Lỗi | `throwIfFailed` chuyển lỗi sang owner, dạng `ExecutionException` | `Future.get()` ném `ExecutionException` từng future | Thường dùng `CompletionException`/`ExecutionException` tùy API truy cập |
| Kết thúc vòng đời | `close` đợi subtasks thật sự xong | Caller phải chịu trách nhiệm đóng/đợi executor | Không mặc định gắn lifetime của tất cả chuỗi vào scope gọi |
| Mức ổn định API | **Preview JDK 24, bị thay từ JDK 25** | **API chuẩn, ổn định** | **API chuẩn, ổn định** |

Không phải mọi async workflow đều nên chuyển sang structured concurrency. **Background worker sống lâu** hoặc công việc được giao cho hàng đợi độc lập có thể cần `ExecutorService`, scheduler hoặc message broker với lifecycle riêng. Structured concurrency phù hợp với **các subtasks gắn chặt một request/call**, kết quả cha chỉ có ý nghĩa sau khi subtasks được giải quyết.

## 9. Tình trạng API từ Java 24 đến Java hiện nay

Phần này quyết định cách dùng kiến thức **không lỗi thời**.

| JDK | JEP | Trạng thái | Cách xử lý lỗi trong API |
| --- | --- | --- | --- |
| Java 21 | JEP 453 | Preview lần 1 | `ShutdownOnFailure` + `throwIfFailed` |
| Java 22 | JEP 462 | Preview lần 2 | Cùng mô hình lớp chính sách |
| Java 23 | JEP 480 | Preview lần 3 | Cùng mô hình lớp chính sách |
| **Java 24** | **JEP 499** | **Preview lần 4** | `new ShutdownOnFailure()`, `join()`, **`throwIfFailed()`** |
| **Java 25 LTS** | **JEP 505** | **Preview lần 5**, **thay đổi API lớn** | `StructuredTaskScope.open(...)` + `Joiner`, **lỗi qua `join()`**, có `FailedException` |
| Java 26 | JEP 525 | Preview lần 6 | `open` + `Joiner`; có thay đổi chữ ký/kiểu kết quả so với Java 25 |
| **Java 27** | **JEP 533** | **Preview lần 7** | `open()`/`Joiner`; **`join()` ném `ExecutionException`** theo chính sách mặc định |
| Java 28 (đang phát triển) | JEP 543 | **Đã tích hợp kế hoạch final**, **chưa phát hành GA ngày 29/11/2026** | Dự kiến API final như JDK 27; không coi build thử nghiệm là release production |

**Cảnh báo di trú quan trọng:** không thể sao chép `new StructuredTaskScope.ShutdownOnFailure()` hoặc `scope.throwIfFailed()` vào mã Java 25, 26 hay 27 và mong vẫn biên dịch. Chúng đã được thay bằng **`StructuredTaskScope.open` và chính sách `Joiner`**. `FailedException` có trong preview Java 25/26 nhưng **không phải kiểu lỗi mặc định của Java 27**; Java 27 dùng `ExecutionException` và có generic type thứ ba cho exception mà `join()` ném. Phải xem **Javadoc đúng phiên bản**.

Tại thời điểm bài viết, JDK 27 là phiên bản GA mới hơn, nhưng **không phải LTS**. Java 25 LTS có ý nghĩa hơn về vòng đời cập nhật nếu nhà cung cấp của bạn hỗ trợ; **đổi phiên bản dựa trên chính sách bảo trì, bản vá và các API preview mà ứng dụng chấp nhận**.

## 10. API thay thế trong Java 27: lỗi đi ra từ `join()`

Đây là **mẫu nên học cho JDK đang sử dụng hiện nay**, không phải một biến thể cú pháp của `ShutdownOnFailure`. Với **JDK 27 preview**, `StructuredTaskScope.open()` tạo scope có chính sách mặc định **đợi tất cả subtasks thành công hoặc dừng khi có subtask lỗi**, và `join()` **tự ném `ExecutionException`**.

Tạo tệp **`Scope27Demo.java`**:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

public class Scope27Demo {
    record Result(String account, int points) {}

    static String fetchAccount() throws InterruptedException {
        Thread.sleep(50);
        return "An";
    }

    static int fetchPoints(boolean fail) throws InterruptedException {
        Thread.sleep(30);
        if (fail) {
            throw new IllegalArgumentException("Không nhận được điểm");
        }
        return 100;
    }

    static Result query(boolean fail)
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open()) {
            var account = scope.fork(Scope27Demo::fetchAccount);
            var points = scope.fork(() -> fetchPoints(fail));

            scope.join(); // JDK 27: ném ExecutionException khi subtask lỗi.

            // Chỉ chạy khi join thành công; không có throwIfFailed().
            return new Result(account.get(), points.get());
        }
    }

    public static void main(String[] args) throws InterruptedException {
        try {
            System.out.println(query(false));
            query(true);
        } catch (ExecutionException e) {
            System.err.println("Lỗi nguồn: " + e.getCause());
        }
    }
}
```

**Lệnh sử dụng với compiler và runtime thật sự là JDK 27:**

```sh
javac --enable-preview --release 27 Scope27Demo.java
java --enable-preview Scope27Demo
```

Dự kiến sẽ có một kết quả `Result[account=An, points=100]` và một thông báo lỗi nêu `IllegalArgumentException`; các sự kiện scheduler/interrupt nội bộ không có thứ tự log cố định.

### `Joiner` hiện đại dùng khi nào?

Trong JDK 27, chính sách mặc định của `open()` tương đương một joiner dạng **`awaitAllSuccessfulOrThrow()`**. Khi cần điều chỉnh chính sách, dùng `StructuredTaskScope.Joiner`:

```java
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

// Đoạn mã JDK 27, bên trong một method có thể throws Exception.
try (var scope = StructuredTaskScope.open(Joiner.<String>allSuccessfulOrThrow())) {
    scope.fork(() -> "left");
    scope.fork(() -> "right");

    java.util.List<String> results = scope.join();
    System.out.println(results); // [left, right]
}
```

Trong Java 27:

- `Joiner.awaitAllSuccessfulOrThrow()`: cần **tất cả** thành công, trả `null` từ `join` và người gọi giữ các `Subtask` để lấy kết quả.
- `Joiner.allSuccessfulOrThrow()`: cần **tất cả** thành công, trả **`List<T>`** theo thứ tự `fork`; thích hợp khi subtasks có cùng kiểu `T`.
- `Joiner.anySuccessfulOrThrow()`: cần **một** kết quả thành công; có thể hủy các tác vụ còn lại.

Không dùng danh sách trên để kết luận tên/kiểu kết quả joiner ở **Java 25** giống hệt Java 27; các preview đã có thay đổi API đáng kể qua từng release.

## 11. Đối chiếu JDK 24 với JDK 27: tránh ghép nhầm phương thức

| Nhu cầu | Java 24 — JEP 499 | Java 27 — JEP 533 |
| --- | --- | --- |
| Mở phạm vi và chính sách fail-fast | `new StructuredTaskScope.ShutdownOnFailure()` | `StructuredTaskScope.open()` |
| Tạo subtask | `scope.fork(callable)` | `scope.fork(callable)` |
| Đợi và phát hiện subtask lỗi | `scope.join(); scope.throwIfFailed();` | **`scope.join();`** — ném `ExecutionException` |
| Tùy biến exception khi subtask lỗi | `scope.throwIfFailed(cause -> new MyException(cause))` | `Joiner.awaitAllSuccessfulOrThrow(cause -> new MyException(cause))` khi mở scope |
| Nhận kết quả | Handle `Subtask`/`Supplier.get()` sau thành công | `Subtask.get()` sau `join` thành công, hoặc kết quả trả trực tiếp từ `Joiner` |
| Deadline | `scope.joinUntil(Instant)` | Cấu hình `withTimeout(Duration)` khi `open`; timeout được báo qua outcome của `join()` |
| Cờ build/run | `--enable-preview --release 24` / `--enable-preview` | `--enable-preview --release 27` / `--enable-preview` |
| Mã đã compile preview | Class-file preview Java 24 | **Phải biên dịch lại từ source** cho Java 27 |

Một **`.class` preview Java 24 (major 68, minor 65535)** không được mang sang JVM Java 25–27 để chạy bằng cách chỉ thêm `--enable-preview`. Preview class file được ràng buộc với release. Khi nâng cấp, **thay đổi API trong mã nguồn**, biên dịch lại và chạy test.

## 12. Kiểm thử cần thực hiện trước khi đưa vào dự án

| Test | Cách gây tình huống | Kỳ vọng |
| --- | --- | --- |
| Cả hai subtasks thành công | Mock hai service trả dữ liệu | Owner nhận đủ kết quả |
| A lỗi trước | A ném `IllegalArgumentException` | Scope báo lỗi và phát interrupt đến tác vụ còn lại nếu chưa xong |
| B lỗi trước | B ném `IOException` | Cause là lỗi B, không suy thứ tự hoàn tất |
| Hai lỗi gần nhau | Cả hai task có thể ném | Chỉ dựa vào chính sách **lỗi đầu tiên được ghi nhận**; không giả định thứ tự xác định |
| Subtask chậm có thể bị interrupt | `sleep`, wait hoặc I/O hỗ trợ hủy | Scope thoát và tài nguyên được đóng sau hủy |
| Subtask không hợp tác | Mock driver chặn và bỏ qua interrupt | Kiểm tra rủi ro scope `close` bị kéo dài; phải có timeout của resource |
| Caller bị interrupt | Interrupt owner khi đang `join` | `InterruptedException` được xử lý đúng; subtasks được cleanup |
| Deadline | Dùng `joinUntil` của JDK 24 hoặc `withTimeout` của JDK 27 | Kết quả timeout đúng, không hứa hard deadline nếu task bất hợp tác |
| Cờ preview sai | Bỏ `--enable-preview` hoặc dùng compiler sai release | Compiler/runtime báo lỗi có kiểm soát |
| Di trú sang API mới | Build sạch từ source trên JDK 27 | Không còn `ShutdownOnFailure`/`throwIfFailed`; `join()` lan truyền lỗi đúng |

Không kiểm thử cancellation bằng cách **chỉ chờ một khoảng thời gian cố định rồi hy vọng thread đã dừng**. Sử dụng `CountDownLatch`, các task giả có điều kiện chờ rõ ràng, timeout ở tầng test và kiểm tra tài nguyên đóng đúng để giảm tính ngẫu nhiên của test.

## 13. Những ngộ nhận cần tránh

| Ngộ nhận | Thực tế |
| --- | --- |
| “`join()` của Java 24 tự ném lỗi từ subtask.” | Với `ShutdownOnFailure` **JDK 24**, cần gọi **`throwIfFailed()` sau `join()`** |
| “`ShutdownOnFailure` là API hiện hành của Java 27.” | **Sai**: đã thay bằng `open` + `Joiner` từ JDK 25 |
| “`throwIfFailed` trả về kết quả của subtask.” | **Sai**: trả `void`, chỉ kiểm tra/ném lỗi |
| “Shutdown giết mọi thread con ngay lập tức.” | **Sai**: hủy qua **interrupt**, đòi hỏi subtask hợp tác |
| “`join()` đã trở về nghĩa là mọi thread con đã dừng.” | Có thể trở về sớm do lỗi; **`close()` mới chờ mọi subtask kết thúc** |
| “Một subtask lỗi là scope trả về mọi lỗi.” | Chính sách fail-fast giữ **lỗi đầu tiên**, không tự tổng hợp tất cả |
| “Virtual threads hoặc JEP 491 làm việc hủy luôn tức thì.” | Khả năng unmount carrier khác với phản hồi interrupt/cancellation |
| “Java 28 đã GA vì JEP 543 đã integrated.” | **Chưa đúng ở 29/11/2026**: Integrated là trạng thái phát triển, không phải phát hành GA |
| “Preview Java 24 chạy được trên Java 27 chỉ với flag.” | **Sai**: bytecode preview gắn phiên bản và API đã đổi |
| “Structured concurrency là bắt buộc cho Stream Gatherers, Class-File API hay AOT.” | **Sai**: đây là các khả năng Java độc lập |

## 14. Checklist khi áp dụng và nâng cấp

- [ ] Đã xác định **một request cần tất cả kết quả**, nên lựa chọn fail-fast phù hợp.
- [ ] Với mã **JDK 24**, đã dùng đúng `fork → join → throwIfFailed → get` và `try-with-resources`.
- [ ] Đã bảo toàn **cause** của subtask khi ánh xạ exception; không làm mất stack trace nhân quả.
- [ ] Đã xử lý **`InterruptedException`**, timeout, cancellation và cleanup của các thư viện I/O.
- [ ] Không giả định `close` dừng tức thì một subtask không hợp tác.
- [ ] Không giữ trạng thái mutable dùng chung giữa subtasks nếu chưa có giao thức đồng bộ rõ ràng.
- [ ] Khi chuyển sang Java 25/26/27, đã **viết lại API theo Javadoc đúng bản**; không sao chép lớp `ShutdownOnFailure` đã bị thay.
- [ ] Đã kiểm tra `--enable-preview`, `--release`, JDK compiler và runtime đồng nhất cho mỗi phiên bản.
- [ ] Đã biên dịch lại **mã nguồn** và kiểm thử fail-fast, timeout, interrupt, logging, tài nguyên thực.
- [ ] Với production, đã chọn JDK **còn nhận bản vá**, xác định rõ rủi ro API preview và kế hoạch chuyển sang phiên bản final khi đã GA.

**Kết luận:** `ShutdownOnFailure` và `throwIfFailed()` của JDK 24 thể hiện một quy tắc quan trọng vẫn còn giá trị: **các tác vụ con phải được sở hữu, chờ, hủy và báo lỗi như một đơn vị công việc**. Nhưng **tên API và thời điểm ném lỗi đã thay đổi** từ JDK 25; trong thiết kế hiện hành, hãy dùng **`StructuredTaskScope.open(...)`, `Joiner` và `join()`** theo JDK mục tiêu thay vì phụ thuộc vào cú pháp preview cũ.

## Nguồn tham khảo chính thức

- [JEP 499 — Structured Concurrency (Fourth Preview)](https://openjdk.org/jeps/499): đặc tả và chính sách JDK 24.
- [Java SE 24 — `StructuredTaskScope.ShutdownOnFailure`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.ShutdownOnFailure.html): `join`, `throwIfFailed`, `joinUntil`, semantics lỗi.
- [Java SE 24 — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): `fork`, `close`, tree structure, owner và cancellation.
- [Java SE 24 — `StructuredTaskScope.Subtask`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html): `Supplier<T>`, `get`, `state`, `exception`.
- [Oracle Java 24 — Structured Concurrency](https://docs.oracle.com/en/java/javase/24/core/structured-concurrency.html): hướng dẫn dựa trên API preview JDK 24.
- [JEP 505 — Structured Concurrency (Fifth Preview)](https://openjdk.org/jeps/505): thay đổi thiết kế sang `open`/`Joiner` trong JDK 25.
- [Java SE 25 — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): `open`, `Joiner`, `FailedException` của phiên bản 25.
- [JEP 533 — Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): trạng thái preview trong JDK 27.
- [Java SE 27 — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): `open`, `join`, `ExecutionException`, timeout và ownership.
- [Java SE 27 — `StructuredTaskScope.Joiner`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): các chính sách `awaitAllSuccessfulOrThrow`, `allSuccessfulOrThrow`, `anySuccessfulOrThrow`.
- [Oracle Java 27 — Structured Concurrency](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html): hướng dẫn API hiện hành và cách xử lý lỗi.
- [JEP 543 — Structured Concurrency](https://openjdk.org/jeps/543): kế hoạch final trong nhánh JDK 28; cần phân biệt **Integrated** và **GA**.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): lựa chọn JDK non-LTS/LTS và bảo trì cho môi trường triển khai.
