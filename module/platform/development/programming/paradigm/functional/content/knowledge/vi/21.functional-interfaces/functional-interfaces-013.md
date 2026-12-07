# Bộ chuyển đổi cho ngoại lệ và chính sách bảo toàn nguyên nhân lỗi

Một hàm Java đọc nội dung tệp có thể ném `IOException`. Nhưng khi đưa hàm đó vào `Stream.map`, trình biên dịch lại yêu cầu một `Function<T,R>` không khai báo checked exception. Ta có thể viết `try/catch` ngay trong lambda, tạo một **adapter** để tái sử dụng, hoặc chuyển lỗi thành **dữ liệu** như `Result`. Mỗi cách có tác động khác nhau đến hợp đồng API, khả năng kiểm thử và việc truy vết lỗi.

Vấn đề quan trọng nhất không phải làm cho đoạn mã “biên dịch được”, mà là **chọn chính sách chuyển lỗi đúng ranh giới và bảo toàn nguyên nhân gốc**. Một `IOException` do mạng bị ngắt không được âm thầm trở thành chuỗi rỗng; `InterruptedException` không nên bị che giấu như lỗi nghiệp vụ thông thường; và một lỗi đã được bọc qua nhiều tầng không nên mất chuỗi `cause` khiến người vận hành không thể tìm được nguyên nhân thật.

Bài thuộc chương **Giao diện hàm Java** của module **FUNCTIONAL_PROGRAMMING**. Chủ đề nối tiếp tư duy lập trình hàm ở mức mô hình ngôn ngữ: functional interface và SAM, hàm bậc cao, hợp thành, hàm thuần, dữ liệu bất biến và cách cô lập tác dụng phụ. Mục tiêu là thiết kế các **bộ chuyển đổi ngoại lệ** (*exception adapters*) an toàn, hiểu rõ điểm mạnh/giới hạn của chúng và biết khi nào nên trả lỗi có kiểu thay vì ném ngoại lệ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao lambda dùng với `Function`, `Consumer` hoặc `Supplier` không thể tự ném checked exception không có trong `throws` của SAM.
2. Phân biệt checked exception, unchecked exception, `Error`, lỗi nghiệp vụ dự kiến và tín hiệu ngắt/hủy.
3. Tạo một `IOFunction<T,R>` có `throws IOException` và adapter chuyển sang `Function<T,R>` bằng `UncheckedIOException`.
4. Xây adapter cho `Consumer` và `Supplier`, xác định đúng thời điểm bắt và chuyển lỗi.
5. Bọc lỗi bằng constructor nhận `cause`, giữ nguyên exception gốc và thêm ngữ cảnh hữu ích mà không lộ thông tin nhạy cảm.
6. Phân biệt **nguyên nhân gốc** (`cause`), **lỗi bị đính kèm** (`suppressed exceptions`) và lớp bọc từ `CompletionException`/`ExecutionException`.
7. Bảo toàn trạng thái ngắt khi xử lý `InterruptedException` và không nuốt `CancellationException` hoặc lỗi runtime không liên quan.
8. Chọn giữa `throws` tường minh, wrapper unchecked, kiểu `Result/Either`, hoặc xử lý tại ranh giới.
9. Kiểm thử các nhánh thành công, lỗi, `cause`, chính sách ngắt, thời điểm chạy và hành vi với Stream/CompletableFuture.

## 2. Bài toán mở đầu: checked exception trong lambda

Java cung cấp `Function<T,R>` với một phương thức chức năng:

```java
// Trong java.util.function.Function:
R apply(T value);
```

Phương thức này **không** khai báo `throws IOException`. Vì vậy, đoạn sau không biên dịch:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

class CannotCompile {
    static void example() {
        // Không hợp lệ: Files.readString(Path) có throws IOException.
        // Function<Path, String> reader = path -> Files.readString(path);
    }
}
```

`Files.readString` có từ **Java 11**. Chữ ký của nó có thể ném `IOException`, còn `Function.apply` không cho checked exception ấy thoát ra trực tiếp.

Nếu dùng một phương thức với `throws IOException` riêng:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

class DirectRead {
    static String read(Path path) throws IOException {
        return Files.readString(path);
    }
}
```

thì hoàn toàn hợp lệ. Vấn đề chỉ xuất hiện khi ta cần chuyển hành vi đó vào **một functional interface không có khai báo ngoại lệ tương ứng**.

### Không phải lambda “không hỗ trợ ngoại lệ”

Lambda **có thể** ném checked exception nếu SAM của kiểu đích cho phép:

```java
import java.io.IOException;

@FunctionalInterface
interface IOFunction<T, R> {
    R apply(T input) throws IOException;
}

class IOExample {
    static void example() {
        IOFunction<java.nio.file.Path, String> reader =
            path -> java.nio.file.Files.readString(path);
    }
}
```

Lý do là `IOFunction.apply` công bố `throws IOException`. **Target typing** quyết định hợp đồng exception của lambda; cú pháp `->` không tự thay đổi hệ thống checked exception của Java.

## 3. Phân biệt các loại lỗi trước khi tạo adapter

Một hệ thống có nhiều loại thất bại, không nên dồn chúng vào một thông điệp `"Có lỗi"`.

| Tình huống | Ví dụ | Hướng xử lý thường gặp |
| --- | --- | --- |
| Checked exception dự kiến ở I/O | `IOException` khi đọc tệp | Khai báo `throws`, bọc có `cause`, hoặc trả lỗi có kiểu |
| Lỗi nghiệp vụ dự kiến | Mã đơn không tồn tại, số tiền âm | `Result` hoặc loại lỗi miền được công bố |
| Unchecked exception do điều kiện bất thường | `IllegalStateException` | Thường truyền tiếp, không đổi thành lỗi nhập liệu |
| Lỗi lập trình | `NullPointerException` do bug | Sửa nguồn gốc; không âm thầm che thành fallback |
| `Error` của JVM | `OutOfMemoryError`, `StackOverflowError` | Không dùng adapter thông thường để nuốt hoặc chuyển thành kết quả hợp lệ |
| Ngắt luồng | `InterruptedException` | Bảo toàn tín hiệu, dừng hoặc chuyển tại ranh giới có chính sách |
| Hủy tác vụ | `CancellationException` | Giữ ý nghĩa hủy, không tự coi là sự cố cần retry |
| Thất bại trong Future | `CompletionException` / `ExecutionException` | Nhìn chuỗi nguyên nhân, phân loại tại ranh giới async |

**Checked** và **unchecked** là phân loại theo hợp đồng ngôn ngữ, không đồng nghĩa với “lỗi nhẹ” và “lỗi nặng”. Một `IllegalArgumentException` có thể diễn đạt lỗi gọi API, nhưng một `IOException` chưa được khôi phục có thể là sự cố nghiêm trọng của hệ thống.

Hãy xác định rõ: *lỗi này có phải kết quả nghiệp vụ bình thường không; tầng nào có đủ ngữ cảnh để quyết định retry, phục hồi hoặc trả phản hồi; và người dùng cuối được phép biết thông tin gì?*

## 4. Adapter là gì trong ngữ cảnh functional interface?

Một **adapter** là hàm chuyển từ một hợp đồng gọi sang một hợp đồng gọi khác. Ví dụ:

\[
IOFunction<T,R> \longrightarrow Function<T,R>
\]

Trong đó `IOFunction.apply` khai báo `throws IOException`, còn `Function.apply` thì không.

```mermaid
flowchart LR
    A["Lambda có throws IOException"] --> B["IOFunction<T,R>"]
    B --> C["Adapter có chính sách lỗi"]
    C --> D["Function<T,R>"]
    D --> E["Stream.map / API callback"]
    C -.->|khi lỗi| F["UncheckedIOException với cause"]
```

Một adapter đúng cần quy định **cả nhánh thành công lẫn nhánh thất bại**:

- Thành công: trả lại đúng giá trị của hàm nguồn, không đổi nghiệp vụ.
- Ngoại lệ đã biết: chuyển sang hình thức mà API đích có thể truyền tiếp.
- Lỗi khác: không nuốt hoặc ghi đè tùy tiện.
- Nguyên nhân: giữ throwable gốc dưới dạng `cause`.
- Ngữ cảnh: thêm thông tin vận hành đủ dùng, nhưng không lộ bí mật.
- Thời điểm chạy: nếu adapter trả callback, tác dụng phụ thường chỉ xảy ra khi callback được gọi.

Chỉ chuyển kiểu hàm không khiến nó trở thành hàm thuần. Một lambda đọc file vẫn làm I/O khi được gọi, dù được chứa trong `Function`.

## 5. Adapter chuyên biệt cho `IOException`: một lựa chọn rõ nghĩa

Vì `IOException` là lỗi checked thường gặp, Java có `UncheckedIOException` để bọc một `IOException` thành unchecked exception **mà vẫn giữ nguyên cause**.

Tạo một bộ adapter có tên riêng:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.Objects;
import java.util.function.Function;

@FunctionalInterface
interface IOFunction<T, R> {
    R apply(T value) throws IOException;
}

final class IOAdapters {
    private IOAdapters() {}

    static <T, R> Function<T, R> uncheckedFunction(
            IOFunction<? super T, ? extends R> action,
            String operation) {
        Objects.requireNonNull(action, "action");
        Objects.requireNonNull(operation, "operation");

        return value -> {
            try {
                return action.apply(value);
            } catch (IOException cause) {
                throw new UncheckedIOException(
                    "I/O failed while " + operation,
                    cause
                );
            }
        };
    }
}
```

Giải thích:

1. `IOFunction` là một functional interface có SAM `apply` cho phép `IOException`.
2. `uncheckedFunction` nhận hàm này và **trả một `Function` mới**.
3. Việc gọi `uncheckedFunction` **chỉ tạo callback**; chưa gọi `action.apply`.
4. Khi callback được gọi, adapter trả kết quả nếu thành công.
5. Khi gặp `IOException`, adapter ném `UncheckedIOException` với `cause` chính là đối tượng lỗi ban đầu.

Kiểu tổng quát `IOFunction<? super T, ? extends R>` cho phép một action nhận kiểu đầu vào rộng hơn `T` hoặc trả kiểu con của `R` mà vẫn an toàn theo hợp đồng generic.

### Sử dụng trong Stream

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Collectors;

class ReadExample {
    static List<Integer> lengths(List<Path> paths) {
        return paths.stream()
            .map(IOAdapters.uncheckedFunction(
                (Path path) -> Files.readString(path),
                "reading document"
            ))
            .map(String::length)
            .collect(Collectors.toList());
    }
}
```

Hàm `lengths` trả danh sách độ dài nội dung tệp nếu mọi lần đọc thành công. Nếu đọc một tệp thất bại, Stream terminal operation sẽ ném `UncheckedIOException`.

**Điểm quan trọng:** `Stream.map` là thao tác trung gian thường được đánh giá **lười**. Tạo pipeline không đồng nghĩa đã đọc tệp; công việc xảy ra khi terminal operation như `collect` thực sự duyệt phần tử.

### Giới hạn của `UncheckedIOException`

Nó chỉ phù hợp khi **cause là `IOException`**. Không dùng nó làm wrapper chung cho `SQLException`, `ParseException` hoặc mọi kiểu `Exception` khác. Với những loại lỗi đó, cần chính sách chuyển đổi phù hợp hoặc trả lỗi có kiểu.

## 6. Bảo toàn nguyên nhân lỗi: khác biệt giữa hai cách wrap

Một cách làm mất lỗi gốc:

```java
import java.io.IOException;

// Sai về mặt truy vết nguyên nhân:
static RuntimeException badWrap(IOException error) {
    return new IllegalStateException("Không đọc được tài liệu");
}
```

Lỗi mới không có liên kết tới `error`, nên `getCause()` trả `null`. Nếu chỉ giữ chuỗi thông báo, ta mất **kiểu exception ban đầu, stack trace và các dữ liệu chẩn đoán**.

Cách đúng khi cần wrap:

```java
import java.io.IOException;
import java.io.UncheckedIOException;

static RuntimeException goodWrap(IOException error) {
    return new UncheckedIOException(
        "Không đọc được nội dung tài liệu",
        error
    );
}
```

Khi đó:

```java
IOException original = new IOException("disk offline");

UncheckedIOException wrapped =
    new UncheckedIOException("read failed", original);

System.out.println(wrapped.getCause() == original); // true
System.out.println(wrapped.getMessage().contains("read failed")); // true
```

**Bảo toàn cause** nghĩa là giữ **chính đối tượng Throwable gốc** trong chuỗi nguyên nhân, không chỉ sao chép `error.getMessage()` sang một chuỗi mới.

### Tại sao nên thêm thông điệp ngữ cảnh?

Thông điệp `"disk offline"` có thể không đủ để biết **đang đọc báo cáo nào** hoặc **đang thực hiện công đoạn nào**. Wrapper ở ranh giới có thể thêm ngữ cảnh như “reading document”, “loading configuration” hoặc một mã thao tác đã được kiểm soát.

Không nên đưa mật khẩu, access token, số thẻ, nội dung tài liệu nhạy cảm hoặc đường dẫn bí mật vào thông điệp chỉ để debug. Context giúp phân tích lỗi; nó không thay thế chính sách lọc dữ liệu log.

## 7. Dùng `UncheckedIOException` hay exception riêng của miền?

Không phải mọi lỗi đọc tệp đều nên lọt qua đến tầng giao diện dưới tên `UncheckedIOException`.

Ví dụ, tầng lưu trữ biết nguyên nhân hạ tầng là `IOException`; tầng nghiệp vụ cần nói “không thể tải biểu mẫu cấu hình”. Khi đó có thể tạo một exception có ý nghĩa miền:

```java
class ConfigurationLoadException extends RuntimeException {
    ConfigurationLoadException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

Chuyển tại ranh giới có ngữ cảnh:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

final class ConfigurationStore {
    static String load(Path file) {
        try {
            return Files.readString(file);
        } catch (IOException cause) {
            throw new ConfigurationLoadException(
                "Cannot load application configuration",
                cause
            );
        }
    }
}
```

Với mã lỗi đã được wrap:

```java
import java.io.UncheckedIOException;

static ConfigurationLoadException toDomainError(
        UncheckedIOException failure) {
    return new ConfigurationLoadException(
        "Cannot load application configuration",
        failure
    );
}
```

Chuỗi nguyên nhân bây giờ có thể là:

```text
ConfigurationLoadException
    cause -> UncheckedIOException
        cause -> IOException
```

Đây là một chuỗi hợp lệ **nếu cả hai ranh giới thật sự bổ sung thông tin cần thiết**. Nhưng liên tục bọc lỗi ở mọi hàm nhỏ mà không thêm ý nghĩa sẽ tạo chuỗi dài, làm log ồn và khó đọc. Hãy wrap **khi đổi ngôn ngữ lỗi, hợp đồng API hoặc phạm vi trách nhiệm**, không phải sau mỗi lần gọi phương thức.

### Nên chuyển trực tiếp hay giữ lớp trung gian?

Nếu đang xử lý trực tiếp `IOException` tại ranh giới miền, có thể tạo `ConfigurationLoadException(..., cause)` ngay, không cần thêm `UncheckedIOException`. Nếu lỗi đã đi qua Stream và trở thành `UncheckedIOException`, có thể giữ wrapper đó trong cause chain để không mất đường thực thi đã dẫn đến lỗi.

## 8. Adapter cho `Consumer` và `Supplier`

`Function<T,R>` chỉ là một trường hợp. `Consumer<T>` có SAM `void accept(T)`, còn `Supplier<T>` có SAM `T get()`. Khi callback có I/O, ta có thể tạo các interface có `throws IOException` tương ứng:

```java
import java.io.IOException;

@FunctionalInterface
interface IOConsumer<T> {
    void accept(T value) throws IOException;
}

@FunctionalInterface
interface IOSupplier<T> {
    T get() throws IOException;
}
```

Các adapter:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.Objects;
import java.util.function.Consumer;
import java.util.function.Supplier;

final class MoreIOAdapters {
    private MoreIOAdapters() {}

    static <T> Consumer<T> uncheckedConsumer(
            IOConsumer<? super T> action,
            String operation) {
        Objects.requireNonNull(action, "action");
        Objects.requireNonNull(operation, "operation");

        return value -> {
            try {
                action.accept(value);
            } catch (IOException cause) {
                throw new UncheckedIOException(operation, cause);
            }
        };
    }

    static <T> Supplier<T> uncheckedSupplier(
            IOSupplier<? extends T> source,
            String operation) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(operation, "operation");

        return () -> {
            try {
                return source.get();
            } catch (IOException cause) {
                throw new UncheckedIOException(operation, cause);
            }
        };
    }
}
```

Sử dụng `Supplier` để trì hoãn việc đọc:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Supplier;

Path configuration = Path.of("config.txt"); // Java 11+.
Supplier<String> loadLater = MoreIOAdapters.uncheckedSupplier(
    () -> Files.readString(configuration),
    "reading configuration"
);

// Ở đây mới đọc tệp:
String content = loadLater.get();
```

Lưu ý `Path.of` và `Files.readString` đều yêu cầu Java 11+. Trên Java 8, có thể dùng `Paths.get` và đọc byte với `Files.readAllBytes` nếu cần.

### Vì sao đặt tên adapter cụ thể?

Không nên overload hàng loạt phương thức cùng tên `unchecked(...)` nhận các interface có SAM gần giống nhau rồi mong compiler luôn suy ra đúng. Một method invocation có thể hợp lệ cho cả callback **trả giá trị** và callback **trả void**, dẫn đến overload mơ hồ.

Tên `uncheckedFunction`, `uncheckedConsumer` và `uncheckedSupplier` làm rõ API đích và giảm nhu cầu ép kiểu lambda. Đây cũng là một ứng dụng của nguyên tắc **target typing** trong Java.

## 9. Khi cần wrapper tổng quát cho nhiều checked exception

`UncheckedIOException` chỉ xử lý `IOException`. Với một API có thể ném nhiều checked exception, ta có thể dùng interface tổng quát:

```java
@FunctionalInterface
interface CheckedFunction<T, R> {
    R apply(T value) throws Exception;
}
```

Tuy nhiên, một adapter kiểu “bắt hết `Exception` rồi bọc `RuntimeException`” cần chính sách rõ về **`InterruptedException`** và **runtime exception đã tồn tại**.

Một lựa chọn có phân nhánh:

```java
import java.util.Objects;
import java.util.function.Function;

class OperationFailure extends RuntimeException {
    OperationFailure(String operation, Throwable cause) {
        super("Operation failed: " + operation, cause);
    }
}

class OperationInterrupted extends RuntimeException {
    OperationInterrupted(String operation, InterruptedException cause) {
        super("Operation interrupted: " + operation, cause);
    }
}

final class CheckedAdapters {
    private CheckedAdapters() {}

    static <T, R> Function<T, R> unchecked(
            CheckedFunction<? super T, ? extends R> action,
            String operation) {
        Objects.requireNonNull(action, "action");
        Objects.requireNonNull(operation, "operation");

        return value -> {
            try {
                return action.apply(value);
            } catch (InterruptedException cause) {
                Thread.currentThread().interrupt();
                throw new OperationInterrupted(operation, cause);
            } catch (RuntimeException cause) {
                throw cause;
            } catch (Exception cause) {
                throw new OperationFailure(operation, cause);
            }
        };
    }
}
```

Các điểm cố ý:

- `InterruptedException` được xử lý riêng, **khôi phục cờ ngắt** và truyền lỗi với cause.
- `RuntimeException` gốc được ném lại, không bị đổi thành `OperationFailure` như thể đã có lỗi checked khác.
- Những checked exception còn lại được wrap với `cause`.
- `Error` không bị bắt, vì adapter chỉ bắt `Exception` và các nhánh con.

Đây chỉ là **một chính sách mẫu**, không phải adapter phổ quát phải dùng ở mọi ứng dụng. Trong một tác vụ nền, ngắt có thể yêu cầu ngừng toàn bộ công việc và truyền trạng thái hủy; ở API khác, tốt nhất là giữ `throws InterruptedException` tường minh đến tầng quản lý thread.

### Vì sao không dùng `catch (Throwable t)`?

`Throwable` bao gồm cả `Error`. Một adapter callback thông thường không nên biến `OutOfMemoryError`, `ThreadDeath` hoặc những lỗi nghiêm trọng khác thành một `Result` thành công giả hay `RuntimeException` nghiệp vụ.

Chỉ các framework có hợp đồng quản lý lỗi rất đặc biệt mới có lý do bắt `Throwable`, và ngay cả khi đó cũng phải có chiến lược xử lý/lan truyền `Error` được công bố rõ. Với adapter ứng dụng thông thường, hãy bắt **loại exception cụ thể nhất mà bạn thực sự biết xử lý**.

## 10. Đừng sửa ý nghĩa bằng “sneaky throw”

Một số kỹ thuật dùng generic, bytecode hoặc thư viện tiện ích để ném checked exception **mà không khai báo `throws`** theo cách thông thường. Chúng thường được gọi là *sneaky throw*.

Điều này có thể làm đoạn mã dùng `Function` trông ngắn hơn, nhưng tạo mâu thuẫn giữa **hợp đồng compile-time** và **loại lỗi runtime**. Người gọi đọc chữ ký có thể không thấy rằng `IOException` có thể xuất hiện; việc bắt một checked exception cụ thể ở tầng trên cũng khó diễn đạt hợp lý theo chữ ký hiện có.

Với mã ứng dụng cần bảo trì, ưu tiên một trong ba hướng minh bạch:

1. **Cho phép `throws`** bằng một functional interface đúng hợp đồng.
2. **Wrap có cause** tại ranh giới không hỗ trợ checked exception.
3. **Trả lỗi như dữ liệu** (`Result`/`Either`) nếu đó là lỗi nghiệp vụ dự kiến.

Không nên dùng thủ thuật ném lén chỉ để tránh viết vài dòng xử lý lỗi, đặc biệt khi cần log, retry và chính sách phục hồi rõ ràng.

## 11. Tại đâu nên chuyển checked thành unchecked?

Không phải cứ có checked exception là phải đổi nó thành unchecked. Hãy cân nhắc tầng nào **chịu trách nhiệm và có khả năng xử lý**.

| Ranh giới | Lựa chọn thường phù hợp | Lý do |
| --- | --- | --- |
| Hàm I/O nội bộ có thể khai `throws IOException` | Giữ checked exception | Hợp đồng trực tiếp và rõ loại lỗi |
| Callback cho `Stream.map` chỉ chấp nhận `Function` | Adapter `UncheckedIOException` | Tương thích SAM nhưng vẫn giữ cause |
| Dịch vụ nghiệp vụ đổi lỗi hạ tầng thành lỗi miền | Exception miền có constructor `cause` | Bổ sung ý nghĩa và giữ truy vết |
| Truy vấn “không tìm thấy” là kết quả bình thường | `Optional`/`Result` theo hợp đồng | Không cần exception cho nhánh dự kiến |
| Kiểm tra nhiều trường độc lập | Kiểu validation tích lũy lỗi | Trả các lỗi người dùng có thể sửa cùng lúc |
| Tầng HTTP/UI tạo phản hồi công khai | Phân loại và ánh xạ lỗi tại biên | Kiểm soát thông tin trả người dùng |
| Tác vụ nền có thể bị ngắt/hủy | Truyền tín hiệu ngắt/hủy theo chính sách | Tránh chạy tiếp sau khi đã yêu cầu dừng |

Không có quy tắc “checked luôn tốt hơn unchecked” hoặc ngược lại. Quan trọng là **tầng có thể ra quyết định hợp lý** phải nhận đủ dữ kiện và không mất nguyên nhân.

### Ví dụ tránh wrap không cần thiết

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static String loadTemplate(Path path) throws IOException {
    return Files.readString(path);
}
```

Nếu người gọi đã có `throws IOException` và biết cách xử lý lỗi đọc tệp, đoạn trên rõ hơn việc tự đổi thành ba lớp RuntimeException rồi buộc người gọi bóc chuỗi cause.

## 12. Nguyên nhân gốc, cause chain và stack trace

Java cho phép một Throwable giữ **nguyên nhân** dưới dạng `getCause()`.

```java
import java.io.IOException;
import java.io.UncheckedIOException;

IOException root = new IOException("connection closed");
UncheckedIOException first =
    new UncheckedIOException("read remote config", root);
ConfigurationLoadException second =
    new ConfigurationLoadException(
        "application startup failed",
        first
    );
```

Cấu trúc:

```text
ConfigurationLoadException: application startup failed
  Caused by: UncheckedIOException: read remote config
    Caused by: IOException: connection closed
```

**Nguyên nhân gốc** thường là một exception sâu hơn trong chuỗi `cause`, nhưng không phải lúc nào “exception sâu nhất” cũng tự động đủ để quyết định nghiệp vụ. Ví dụ, `FileNotFoundException` có thể mang ý nghĩa khác nhau tùy việc tệp là cấu hình bắt buộc hay tệp tùy chọn.

### Đọc chuỗi cause với giới hạn phòng thủ

```java
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Set;

static Throwable deepestCause(Throwable error) {
    if (error == null) {
        throw new IllegalArgumentException("error is null");
    }

    Set<Throwable> seen =
        Collections.newSetFromMap(new IdentityHashMap<>());

    Throwable current = error;
    while (current.getCause() != null && seen.add(current)) {
        Throwable next = current.getCause();
        if (seen.contains(next)) break;
        current = next;
    }

    return current;
}
```

Ví dụ này dùng một tập kiểm tra **danh tính tham chiếu** để tránh lặp vô hạn nếu một Throwable được cấu hình cause bất thường hoặc có chuỗi vòng. Trong mã bình thường, có thể để framework logging hiển thị toàn bộ stack/cause; không cần viết helper này nếu không có nhu cầu thực.

**Không nên** sử dụng `getCause().getCause()` cứng để bóc đúng hai lớp: số lớp phụ thuộc cách chương trình thực sự wrap ở các ranh giới.

### Stack trace và cause khác nhau

Wrapper có stack trace tại **vị trí chuyển đổi lỗi**; cause giữ stack trace tại **vị trí lỗi gốc được tạo/throw**. Chúng bổ sung thông tin cho nhau. Nếu chỉ ghi `ex.getMessage()` rồi bỏ Throwable, log thường mất phần quan trọng nhất để truy vết.

## 13. Suppressed exceptions: lỗi khi dọn tài nguyên

Không phải mọi lỗi phụ đều nằm trong `getCause()`. Với `try-with-resources`, lỗi xảy ra khi **đóng tài nguyên** có thể được đưa vào danh sách **suppressed exceptions** của lỗi chính.

```java
import java.io.IOException;

class SuppressedExample {
    static void demo() {
        try (AutoCloseable resource = () -> {
                throw new IOException("close failed");
            }) {
            throw new IllegalStateException("work failed");
        } catch (Exception failure) {
            System.out.println(failure.getMessage()); // work failed

            for (Throwable suppressed : failure.getSuppressed()) {
                System.out.println(suppressed.getMessage());
                // close failed
            }
        }
    }
}
```

Ở đây:

- Lỗi chính: `IllegalStateException("work failed")`.
- Lỗi khi đóng: `IOException("close failed")` trong `getSuppressed()`.
- Lỗi khi đóng **không thay thế** lỗi chính.

Nếu adapter bọc lỗi chính:

```java
throw new OperationFailure("processing document", failure);
```

và giữ `failure` làm cause, các suppressed exception của `failure` vẫn có thể được truy vết qua cause chain. Nếu chỉ tạo lỗi mới từ `failure.getMessage()`, cả cause và suppressed đều có nguy cơ bị mất.

### Không dùng `addSuppressed` để thay cause

`cause` diễn đạt quan hệ **lỗi này do lỗi kia gây ra**; `suppressed` thường diễn đạt lỗi phụ xảy ra khi xử lý hoặc dọn dẹp trong lúc một lỗi chính đang xảy ra. Đừng trộn hai ý nghĩa nếu không có lý do.

Trong code I/O, nên ưu tiên `try-with-resources` thay vì quản lý đóng tài nguyên bằng `finally` phức tạp, vì ngôn ngữ đã hỗ trợ bảo toàn lỗi chính và lỗi đóng phụ.

## 14. InterruptedException: trường hợp phải có chính sách riêng

`InterruptedException` là tín hiệu quan trọng trong Java concurrency. Một thao tác chặn có thể ném nó khi thread bị yêu cầu ngắt. Trong nhiều API chặn, việc ném `InterruptedException` cũng làm **xóa cờ interrupted** của thread.

Nếu tầng hiện tại **không thể truyền `throws InterruptedException`**, một cách xử lý thường gặp là:

```java
try {
    Thread.sleep(1_000);
} catch (InterruptedException cause) {
    Thread.currentThread().interrupt(); // Khôi phục cờ ngắt.
    throw new OperationInterrupted("sleeping before retry", cause);
}
```

**Hai hành động riêng:**

1. `Thread.currentThread().interrupt()` phục hồi tín hiệu ngắt cho những tầng quản lý thread có thể kiểm tra.
2. Exception mới giữ `cause` và buộc đường điều khiển ngừng hoặc chuyển lên tầng có trách nhiệm.

Không nên viết:

```java
try {
    Thread.sleep(1_000);
} catch (InterruptedException ignored) {
    // Không làm gì: mất tín hiệu ngắt, công việc có thể chạy tiếp.
}
```

Nếu chức năng đang ở một API có `throws InterruptedException`, thường **truyền nó lên trực tiếp** còn rõ hơn wrap.

### Khác với CancellationException

`CancellationException` là unchecked exception diễn đạt **tác vụ đã bị hủy** trong nhiều API concurrency. Adapter I/O không nên đổi nó thành `OperationFailure` rồi cho retry như lỗi mạng tạm thời.

Trong hệ thống có cơ chế hủy, cancellation có thể cần đi thẳng đến tầng điều phối. Việc ném lại hay chuyển thành trạng thái riêng là quyết định hợp đồng, nhưng **không được mất ý nghĩa hủy**.

### Không retry tự động sau khi bị ngắt

Nếu thread đã nhận tín hiệu ngắt, việc lặp lại toàn bộ I/O ngay lập tức thường đi ngược ý định dừng tác vụ. Chính sách retry nên phân biệt lỗi tạm thời, hủy, ngắt và lỗi không thể phục hồi.

## 15. Async: CompletionException và ExecutionException

Khi dùng `CompletableFuture` hoặc `Future`, lỗi có thể được bọc thêm ở tầng bất đồng bộ:

- `CompletableFuture.join()` thường ném `CompletionException` nếu tác vụ hoàn thành thất bại.
- `Future.get()` ném checked `ExecutionException` nếu tác vụ thất bại, và còn có thể ném `InterruptedException` khi thread chờ bị ngắt.
- Tác vụ bị hủy có thể gây `CancellationException`.

Ví dụ:

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

class AsyncExample {
    static void demo() {
        CompletableFuture<String> future =
            CompletableFuture.supplyAsync(() -> {
                IOException root = new IOException("service unavailable");
                throw new UncheckedIOException("load content", root);
            });

        try {
            future.join();
        } catch (CompletionException asyncFailure) {
            Throwable original = asyncFailure.getCause();

            if (original instanceof UncheckedIOException) {
                IOException io =
                    ((UncheckedIOException) original).getCause();

                System.out.println(io.getMessage());
                // service unavailable
            } else {
                throw asyncFailure;
            }
        }
    }
}
```

Ví dụ chỉ minh họa các lớp lỗi; trong hệ thống thật, người xử lý cần biết **tác vụ nào**, **có nên retry không** và **có đủ ngữ cảnh để chuyển lỗi không**. Không nên “bóc” mọi `CompletionException` và gán mặc định thành `IOException`.

### CompletionStage có thêm đường xử lý lỗi

`CompletableFuture.exceptionally`, `handle` hoặc `whenComplete` có thể giúp quan sát và chuyển lỗi, nhưng ý nghĩa khác nhau:

- `exceptionally`: chỉ dùng khi pipeline trước đó hoàn thành thất bại và có thể cung cấp giá trị thay thế.
- `handle`: nhìn cả kết quả thành công hoặc lỗi, có thể chuyển cả hai.
- `whenComplete`: thường dùng quan sát/ghi nhận, không phải đường chính để đổi kết quả.

Cẩn thận: nếu callback của `exceptionally` trả một giá trị mặc định mà không có chính sách nghiệp vụ, một lỗi dịch vụ có thể bị biến thành kết quả “thành công” giả.

### Xử lý ngắt khi dùng `get()`

`Future.get()` có thể ném `InterruptedException` cho thread đang chờ, kể cả khi tác vụ nền vẫn tiếp tục chạy. Nếu bắt lỗi này mà không thể truyền lên, hãy khôi phục cờ ngắt và chuyển theo chính sách; không mặc định rằng ngắt chờ đồng nghĩa đã hủy thành công tác vụ nền.

## 16. Exception không phải lựa chọn duy nhất: lỗi như dữ liệu

Trong lập trình hàm, những thất bại **dự kiến và có ý nghĩa nghiệp vụ** thường dễ hợp thành khi biểu diễn bằng kiểu `Result<T,E>` hoặc `Either<E,T>`.

Ví dụ:

- Không tìm thấy hồ sơ là một kết quả có thể dự kiến.
- Mã giảm giá không hợp lệ là một lỗi nghiệp vụ cần trả về rõ ràng.
- Không thể đọc tệp cấu hình bắt buộc có thể là một lỗi hạ tầng khiến ứng dụng dừng khởi động.

Nếu mọi lỗi được ném như exception, chữ ký `User lookup(String id)` không chỉ ra trực tiếp các nhánh “không tìm thấy” hoặc “dữ liệu sai”. Có thể định nghĩa kiểu kết quả:

```text
Result<User, LookupError>
    Success(User)
    Failure(LookupError)
```

Trong một thiết kế như vậy:

\[
map(Result<A,E>, A\to B) \to Result<B,E>
\]

Callback thuần chỉ biến đổi nhánh thành công; nhánh lỗi giữ `E` nguyên vẹn cho đến khi tầng có trách nhiệm xử lý.

### Ví dụ Outcome đơn giản, không phụ thuộc thư viện

```java
import java.util.Objects;
import java.util.function.Function;

final class FailureInfo {
    final String code;
    final String message;

    FailureInfo(String code, String message) {
        this.code = Objects.requireNonNull(code);
        this.message = Objects.requireNonNull(message);
    }
}

final class Outcome<T> {
    private final T value;
    private final FailureInfo failure;

    private Outcome(T value, FailureInfo failure) {
        this.value = value;
        this.failure = failure;
    }

    static <T> Outcome<T> ok(T value) {
        return new Outcome<>(Objects.requireNonNull(value), null);
    }

    static <T> Outcome<T> err(FailureInfo error) {
        return new Outcome<>(null, Objects.requireNonNull(error));
    }

    boolean isOk() {
        return failure == null;
    }

    <R> Outcome<R> map(Function<? super T, ? extends R> fn) {
        Objects.requireNonNull(fn);
        return failure == null
            ? Outcome.ok(fn.apply(value))
            : Outcome.err(failure);
    }

    FailureInfo failure() {
        return failure;
    }

    T valueOrThrow() {
        if (failure != null) {
            throw new IllegalStateException(
                "Outcome is a failure: " + failure.code
            );
        }
        return value;
    }
}
```

Ví dụ:

```java
Outcome<Integer> amount = Outcome.ok(100_000);
Outcome<String> label =
    amount.map(n -> "Tổng: " + n + " VND");

System.out.println(label.valueOrThrow()); // Tổng: 100000 VND

Outcome<Integer> invalid = Outcome.err(
    new FailureInfo("INVALID_AMOUNT", "Số tiền không hợp lệ")
);

Outcome<String> stillInvalid =
    invalid.map(n -> "Tổng: " + n + " VND");

System.out.println(stillInvalid.isOk()); // false
```

`Outcome` ở đây chỉ là ví dụ tối thiểu; muốn dùng trong hệ thống thật, có thể cần kiểu lỗi generic, so sánh giá trị, `flatMap`, API xử lý hai nhánh và quy tắc không nhận null rõ ràng. Điểm chính: **ngữ cảnh lỗi là dữ liệu**, nên có thể truyền qua các phép biến đổi thuần mà không cần ném lại exception ở từng bước.

### Không chuyển vô tội vạ từ Throwable sang lỗi người dùng

Nếu cần đặt cause vào thông tin lỗi ở tầng nội bộ, có thể lưu một Throwable gốc trong một kiểu nội bộ hoặc một mã tham chiếu chẩn đoán. Nhưng không nên đưa toàn bộ stack trace hoặc thông điệp hạ tầng ra API công khai.

Một lựa chọn thường tốt là:

- **Lõi nghiệp vụ:** dùng `Result<Success, DomainError>` có lỗi phân loại rõ.
- **Ranh giới I/O:** chuyển `IOException` thành lỗi hạ tầng hoặc exception phù hợp.
- **Biên API/UI:** quyết định mã phản hồi và thông điệp công khai.
- **Log/giám sát nội bộ:** ghi thông tin nguyên nhân đầy đủ với quyền truy cập phù hợp.

## 17. Vì sao `Optional.empty()` không phải adapter lỗi tổng quát?

`Optional` diễn đạt **có hoặc không có giá trị**, không mang nguyên nhân thất bại:

```java
import java.util.Optional;

Optional<String> absent = Optional.empty();
```

Nếu đọc tệp thất bại và chương trình đổi thành `Optional.empty()`:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Optional;

static Optional<String> unsafeRead(Path file) {
    try {
        return Optional.of(Files.readString(file));
    } catch (IOException ignored) {
        return Optional.empty();
    }
}
```

thì người gọi không thể phân biệt:

- Tệp tùy chọn thực sự không tồn tại theo quy tắc chấp nhận.
- Tệp tồn tại nhưng thiếu quyền.
- Thiết bị I/O gặp lỗi.
- Nội dung không thể đọc do lỗi hạ tầng.

Chỉ trả `Optional.empty()` nếu **hợp đồng nghiệp vụ xác định rõ những trường hợp cụ thể nào được xem là vắng mặt bình thường**. Các lỗi khác phải được truyền tiếp hoặc mô hình hóa riêng.

### Ví dụ về phân loại lỗi cụ thể

Đối với tệp cấu hình tùy chọn, nếu chính sách nói “không có tệp thì sử dụng cấu hình mặc định”, có thể bắt `NoSuchFileException` và trả empty **chỉ cho loại lỗi đó**, còn `IOException` khác vẫn phải lan truyền.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.util.Optional;

static Optional<String> readOptionalFile(Path file)
        throws IOException {
    try {
        return Optional.of(Files.readString(file));
    } catch (NoSuchFileException notFound) {
        return Optional.empty();
    }
}
```

Nhưng nếu hệ thống yêu cầu phân biệt tệp bị xóa giữa quá trình vận hành và tệp chưa từng tồn tại, còn cần quy định thời điểm kiểm tra và đường lỗi phù hợp. Ví dụ chỉ thể hiện nguyên tắc **không biến mọi IOException thành absence**.

## 18. Retry không được làm mất hoặc nhân đôi tác dụng phụ

Sau khi chuyển checked thành unchecked, exception vẫn là tín hiệu thất bại. Việc retry hay không phải dựa trên **loại lỗi, tính idempotent, trạng thái yêu cầu và chính sách vận hành**, không chỉ dựa trên việc exception thuộc `RuntimeException`.

Một callback có thể ghi dữ liệu ra ngoài:

```java
@FunctionalInterface
interface RemoteWrite {
    void save(String data) throws java.io.IOException;
}
```

Nếu một lời gọi `save` đã thành công ở dịch vụ nhưng phản hồi bị mất, gọi lại có thể **ghi trùng**. Adapter `UncheckedIOException` không giải quyết được vấn đề này.

### Khi nào retry tương đối an toàn?

- Thao tác có hợp đồng idempotency hoặc mã yêu cầu ổn định.
- Hệ thống có cơ chế phát hiện/khử trùng lặp.
- Lỗi được nhận diện là có thể khôi phục tạm thời.
- Đã xét backoff, giới hạn số lần, timeout và khả năng bị hủy.
- Việc chạy lại không làm mất ngữ nghĩa thứ tự của pipeline.

Đặc biệt, `InterruptedException` và `CancellationException` thường không nên bị phân loại thành lỗi retry tự động. Một `IOException` do sai quyền cũng không tự trở thành vấn đề giải quyết được bằng việc thử lại nhiều lần.

### Log một lỗi nhiều lần cũng là một tác dụng phụ

Nếu mỗi adapter đều ghi `logger.error` rồi ném wrapper, một lỗi có thể tạo nhiều log stack trace giống nhau ở các tầng. Nên thống nhất **tầng chịu trách nhiệm ghi lỗi cuối cùng**; các tầng dưới truyền cause và bổ sung context khi thật sự cần.

## 19. Thông điệp lỗi, bảo mật và ranh giới quan sát

Một exception có thể xuất hiện trong log, telemetry, phản hồi HTTP hoặc email cảnh báo. Mỗi nơi có **đối tượng người đọc và mức độ tin cậy khác nhau**.

Một nguyên tắc thực hành:

- **Log nội bộ có kiểm soát:** chứa lớp exception, thông điệp thao tác, cause chain và correlation ID khi phù hợp.
- **Thông điệp người dùng:** mã lỗi/ngôn ngữ nghiệp vụ an toàn, không lộ chi tiết tài khoản, khóa hay cấu trúc nội bộ.
- **Dữ liệu theo dõi:** có thể dùng loại lỗi, tên tác vụ đã chuẩn hóa, request ID và số lần retry; tránh dùng đường dẫn hoặc thông điệp chứa dữ liệu nhạy cảm làm nhãn có số lượng giá trị không giới hạn.
- **Tại ranh giới chuyển lỗi:** chỉ thêm ngữ cảnh đã xác thực, không ghép tùy tiện dữ liệu từ input người dùng vào message.

Ví dụ:

```java
class UserFacingError {
    final String code;
    final String message;

    UserFacingError(String code, String message) {
        this.code = code;
        this.message = message;
    }
}

static UserFacingError publicError(ConfigurationLoadException cause) {
    return new UserFacingError(
        "CONFIGURATION_UNAVAILABLE",
        "Tạm thời không thể tải cấu hình"
    );
}
```

Đoạn này **không đưa `cause` vào phản hồi công khai**. Nhưng trong hệ thống thật, tầng log/giám sát nội bộ vẫn nên giữ được Throwable gốc và mã tương quan để truy tìm sự cố.

### Không dựa trên văn bản message để phân loại lỗi

`ex.getMessage().contains("not found")` không phải phân loại đáng tin cậy. Thông điệp có thể thay đổi theo thư viện, locale hoặc ngữ cảnh. Ưu tiên **kiểu exception, mã lỗi có cấu trúc hoặc trường đã được định nghĩa trong hợp đồng**.

## 20. Kiểm thử bộ chuyển đổi: không chỉ kiểm tra có throw

Một adapter đạt yêu cầu cần kiểm tra nhiều thuộc tính:

1. Callback tạo ra giá trị bình thường khi thao tác thành công.
2. Việc **tạo adapter** không thực hiện I/O ngay.
3. `IOException` được chuyển sang loại unchecked đã công bố.
4. `getCause()` trỏ tới **đúng Throwable gốc**.
5. Runtime exception không liên quan không bị bọc lại theo chính sách không đổi.
6. Với adapter tổng quát, `InterruptedException` khôi phục cờ ngắt và truyền cause.
7. Các tác vụ dùng trong Stream thất bại **khi pipeline được duyệt**, không phải khi chỉ tạo pipeline.
8. Không nuốt `CancellationException` hoặc `Error`.
9. Lỗi được phân loại và hiển thị an toàn tại ranh giới công khai.

### Ví dụ thử nghiệm bằng JUnit 5

Giả sử `IOAdapters` của phần trước đã được định nghĩa, kiểm tra trực tiếp:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.function.Function;
import org.junit.jupiter.api.Test;

class IOAdaptersTest {
    @Test
    void preservesOriginalCause() {
        IOException original = new IOException("disk unavailable");

        Function<String, Integer> adapted =
            IOAdapters.uncheckedFunction(
                text -> { throw original; },
                "reading input"
            );

        UncheckedIOException thrown = assertThrows(
            UncheckedIOException.class,
            () -> adapted.apply("sample")
        );

        assertSame(original, thrown.getCause());
        assertTrue(thrown.getMessage().contains("reading input"));
    }

    @Test
    void returnsSuccessfulValue() {
        Function<String, Integer> adapted =
            IOAdapters.uncheckedFunction(String::length, "counting");

        assertEquals(4, adapted.apply("Java"));
    }

    @Test
    void runtimeExceptionIsNotReplaced() {
        IllegalArgumentException original =
            new IllegalArgumentException("invalid");

        Function<String, Integer> adapted =
            IOAdapters.uncheckedFunction(
                text -> { throw original; },
                "counting"
            );

        IllegalArgumentException thrown = assertThrows(
            IllegalArgumentException.class,
            () -> adapted.apply("Java")
        );

        assertSame(original, thrown);
    }
}
```

Trong ví dụ, JUnit 5 là **phụ thuộc kiểm thử**, không phải thành phần Java SE. Nếu dự án không dùng JUnit, có thể viết kiểm tra tương đương với `try/catch` và assertions phù hợp.

### Kiểm tra tính trì hoãn

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

AtomicInteger calls = new AtomicInteger();

Function<String, Integer> adapted =
    IOAdapters.uncheckedFunction(text -> {
        calls.incrementAndGet();
        return text.length();
    }, "counting");

System.out.println(calls.get()); // 0
System.out.println(adapted.apply("abc")); // 3
System.out.println(calls.get()); // 1
```

`AtomicInteger` ở đây chỉ là **bộ đếm thử nghiệm để quan sát số lần gọi**, không khiến callback trở thành hàm thuần. Trong code nghiệp vụ, nên tách việc đọc I/O khỏi phần biến đổi giá trị thuần khi có thể.

### Kiểm tra interruption mà không làm ô nhiễm luồng kiểm thử

Nếu kiểm thử adapter khôi phục interrupt flag, hãy **dọn cờ trong `finally`** để không gây ảnh hưởng đến các bài kiểm thử tiếp theo:

```java
import java.util.function.Function;

static void verifyInterruptPolicy() {
    Function<String, String> operation =
        CheckedAdapters.unchecked(
            ignored -> { throw new InterruptedException("stop"); },
            "waiting"
        );

    try {
        operation.apply("ignored");
        throw new AssertionError("Expected interruption");
    } catch (OperationInterrupted failure) {
        if (!(failure.getCause() instanceof InterruptedException)) {
            throw new AssertionError("Cause lost");
        }

        if (!Thread.currentThread().isInterrupted()) {
            throw new AssertionError("Interrupt flag lost");
        }
    } finally {
        // Thread.interrupted() đọc và xóa cờ ngắt.
        Thread.interrupted();
    }
}
```

Trong kiểm thử đa luồng thực tế, nên đặt thử nghiệm ngắt trên **thread riêng** nếu framework test runner có các yêu cầu nghiêm ngặt về trạng thái thread; ví dụ trên minh họa hợp đồng cơ bản.

## 21. Thiết kế pipeline rõ ràng hơn với lõi thuần và shell I/O

Một quy trình có thể tách thành ba phần:

1. **Đọc dữ liệu**: I/O có thể thất bại.
2. **Biến đổi dữ liệu**: ưu tiên hàm thuần.
3. **Trình bày hoặc lưu kết quả**: I/O khác, có chính sách riêng.

```mermaid
flowchart LR
    A["Nguồn dữ liệu"] --> B["Đọc qua adapter I/O"]
    B --> C["Biến đổi thuần"]
    C --> D["Tạo kết quả"]
    B -.->|IOException| E["UncheckedIOException + cause"]
    E --> F["Ranh giới xử lý lỗi"]
    D --> G["Tầng trả kết quả / I/O đích"]
```

Ví dụ:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;
import java.util.function.Function;

final class DocumentPipeline {
    static String normalize(String content) {
        return content.trim().toUpperCase(Locale.ROOT);
    }

    static Function<Path, String> loadAndNormalize() {
        Function<Path, String> read =
            IOAdapters.uncheckedFunction(
                Files::readString,
                "reading document"
            );

        return read.andThen(DocumentPipeline::normalize);
    }

    static String load(Path path) {
        return loadAndNormalize().apply(path);
    }
}
```

Chú ý:

- `normalize` là hàm thuần theo đầu vào chuỗi và locale xác định.
- `Files.readString` là I/O, được bọc tại ranh giới phải tương thích `Function`.
- `Function.andThen` ghép các hành vi; nó **không tự xử lý lỗi**.
- Nếu đọc tệp thất bại, `normalize` không chạy, exception có cause đi lên.
- Nếu muốn xử lý lỗi thành dữ liệu, có thể chuyển ở ranh giới cao hơn thành một `Result` phù hợp.

`Files::readString` dùng Java 11+ và có overload; target type cùng các tham số đã chọn giúp compiler xác định overload phù hợp. Với những API phức tạp, viết `(Path p) -> Files.readString(p)` thường dễ hiểu hơn.

### Nếu đầu vào hoặc đầu ra cần xác thực nghiệp vụ?

Không nên chuyển lỗi parse hoặc sai quy tắc thành `IOException` chỉ để dùng chung adapter I/O. Ví dụ:

- `IOException`: không đọc được dữ liệu đầu vào.
- `NumberFormatException`: chuỗi không biểu diễn số hợp lệ.
- `ValidationError`: số đã parse nhưng vi phạm miền giá trị.
- `PersistenceFailure`: không lưu được kết quả.

Mỗi loại lỗi thuộc một **tầng ý nghĩa**. Thiết kế pipeline tốt giữ rõ những ranh giới đó thay vì ép mọi nhánh thành một RuntimeException chung không còn cấu trúc.

## 22. Những sai lầm phổ biến và cách sửa

| Sai lầm | Hậu quả | Cách làm tốt hơn |
| --- | --- | --- |
| `catch (IOException e) { return ""; }` | Biến lỗi thành dữ liệu hợp lệ giả | Trả lỗi có kiểu hoặc truyền lỗi |
| `new RuntimeException(e.getMessage())` | Mất cause và stack gốc | `new RuntimeException(context, e)` |
| Bao mọi lỗi trong `UncheckedIOException` | Không phù hợp cho lỗi không phải `IOException` | Dùng wrapper đúng loại lỗi |
| Bắt `Exception` rồi đổi mọi thứ thành lỗi nghiệp vụ | Che cả bug và cancellation/ngắt | Bắt chính xác, phân loại riêng |
| Bắt `Throwable` trong adapter thường | Có thể nuốt `Error` nghiêm trọng | Tránh bắt `Throwable` nếu không có hợp đồng đặc biệt |
| Bắt `InterruptedException` mà không xử lý cờ | Mất tín hiệu dừng | Truyền lên hoặc `interrupt()` trước khi wrap |
| Tự retry `CancellationException` | Vi phạm yêu cầu hủy | Giữ ngữ nghĩa hủy |
| Chỉ log message, bỏ Throwable | Không có cause chain để debug | Log Throwable ở boundary nội bộ |
| Wrap ở mọi bước không thêm context | Cause chain dài và log khó đọc | Chỉ wrap ở ranh giới đổi ý nghĩa |
| Chuyển mọi `IOException` thành `Optional.empty()` | Không phân biệt absent với sự cố | Chỉ coi lỗi vắng mặt đã xác định là empty |
| Gọi `exceptionally` rồi trả mặc định vô điều kiện | Chuyển thất bại thành thành công giả | Định nghĩa chính sách fallback |
| Dùng `getCause().getCause()` cố định | Sai khi số lớp wrapper thay đổi | Xét chuỗi cause an toàn |
| Bỏ qua suppressed exceptions | Mất thông tin lỗi đóng tài nguyên | Dùng try-with-resources và ghi Throwable đầy đủ |
| Retry lời gọi ghi dữ liệu mà không idempotent | Nhân đôi tác dụng phụ | Mã yêu cầu ổn định và kiểm tra tại dịch vụ |
| Tạo adapter nhưng quên terminal operation | Stream chưa duyệt, I/O chưa xảy ra | Hiểu ngữ nghĩa đánh giá Stream |
| Tạo `Supplier` rồi cho rằng có cache | Gọi nhiều lần có thể lặp I/O | Cache/memoization là chính sách riêng |
| Dùng cast/sneaky throw thay chính sách lỗi | Hợp đồng runtime khó nhìn từ chữ ký | Chọn `throws`, wrapper có cause hoặc Result |

## 23. Quy trình lựa chọn adapter cho một API thật

Trước khi viết một bộ chuyển đổi ngoại lệ, hãy trả lời:

**Bước 1 — Xác định SAM đích.** API đòi `Function`, `Consumer`, `Supplier`, `Callable` hay một interface riêng? SAM có `throws` không?

**Bước 2 — Xác định loại lỗi nguồn.** Đó là `IOException`, `SQLException`, `InterruptedException`, `RuntimeException` hay lỗi nghiệp vụ được dự kiến?

**Bước 3 — Đánh giá phương án giữ `throws`.** Có thể sửa API hoặc dùng callback interface có throws không? Nếu có, cách này thường đơn giản và minh bạch hơn.

**Bước 4 — Xác định ranh giới chuyển lỗi.** Nên dùng `UncheckedIOException`, exception miền, hay `Result`? Tầng nào có đủ thông tin để phục hồi hoặc báo lỗi?

**Bước 5 — Bảo toàn nguyên nhân.** Exception mới phải giữ `cause`. Nếu có suppressed exceptions, đừng làm mất chúng bằng cách chỉ lưu message.

**Bước 6 — Bảo vệ ngắt và hủy.** Nếu có thể gặp `InterruptedException`, quy định re-interrupt/truyền lên; giữ `CancellationException` theo hợp đồng.

**Bước 7 — Quy định đánh giá.** Adapter chỉ tạo callback hay khởi chạy tác vụ? Stream có terminal operation chưa? CompletableFuture đã bắt đầu công việc chưa?

**Bước 8 — Kiểm tra tài nguyên và retry.** Ai đóng stream/file/connection? Có quyền retry không? Lệnh có idempotency không?

**Bước 9 — Thiết kế thông điệp và log.** Thêm ngữ cảnh hữu ích, che dữ liệu nhạy cảm, tránh log lặp ở từng tầng.

**Bước 10 — Kiểm thử.** Kiểm tra nhánh thành công, lỗi, danh tính `getCause()`, runtime exception không bị đổi, ngắt/hủy và thời điểm thực thi.

Mục tiêu cuối cùng không phải dùng một adapter “thông minh” cho mọi tình huống. Mục tiêu là có **một hợp đồng lỗi hiểu được và giữ đủ thông tin để xử lý**.

## 24. Bài tập thực hành

### Bài 1 — Vì sao lambda không biên dịch?

Xét:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

// Function<Path, String> read = path -> Files.readString(path);
```

Vì sao dòng gán không hợp lệ? Có cần bỏ lambda không?

**Đáp án:** `Function.apply` không khai `throws IOException`, còn `Files.readString` có thể ném checked `IOException`. Không cần bỏ lambda; có thể dùng `IOFunction<Path,String>` có `throws IOException`, hoặc dùng adapter bọc `IOException` thành `UncheckedIOException` có cause.

### Bài 2 — Giữ nguyên cause

Đoạn nào giữ nguyên nguyên nhân gốc?

```java
IOException original = new IOException("connection closed");

// A:
RuntimeException a = new RuntimeException(original.getMessage());

// B:
RuntimeException b = new RuntimeException("Cannot load config", original);
```

**Đáp án:** B. `b.getCause() == original` là true. A chỉ sao chép text, không giữ tham chiếu Throwable ban đầu.

### Bài 3 — Chọn wrapper phù hợp

Một lambda có thể ném `SQLException`. Có nên luôn dùng `new UncheckedIOException(...)` để wrap không?

**Đáp án:** Không. `UncheckedIOException` dành cho `IOException`. Với `SQLException`, dùng exception tầng lưu trữ hoặc miền có `cause`, tiếp tục khai `throws SQLException`, hoặc chuyển sang kiểu lỗi tùy hợp đồng.

### Bài 4 — Consumer và Function

Một callback thực hiện ghi tệp nhưng không trả giá trị. Nên tạo adapter cho `Function<T,R>` hay `Consumer<T>`?

**Gợi ý đáp án:** `Consumer<T>` phù hợp nếu API đích cần thao tác `void accept(T)`. Có thể định nghĩa `IOConsumer<T>` với `throws IOException` rồi chuyển sang `Consumer<T>` có chính sách lỗi rõ.

### Bài 5 — Ngắt luồng

Một adapter bắt `InterruptedException` nhưng chỉ ném `new RuntimeException("failed")`. Có vấn đề gì?

**Đáp án:** Có. Nó làm mất cause và có thể mất cờ ngắt của thread. Nếu không thể truyền checked exception lên, thường cần `Thread.currentThread().interrupt()` và ném một exception có `cause` phù hợp; hoặc thiết kế API cho phép truyền `InterruptedException`.

### Bài 6 — Future và cause chain

Một `CompletableFuture.join()` ném `CompletionException`; cause là `UncheckedIOException`; cause tiếp theo là `IOException`. Có nên chỉ lấy `ex.getMessage()` để phân loại?

**Đáp án:** Không. Cần xem loại lỗi theo chuỗi cause và ngữ cảnh của tác vụ. Giữ cause đầy đủ để log và chuyển lỗi tại ranh giới; không giả định mọi future thất bại đều do I/O.

### Bài 7 — Suppressed exceptions

Một thao tác xử lý tài liệu thất bại và việc đóng stream cũng ném lỗi. Với `try-with-resources`, lỗi đóng nằm ở đâu khi lỗi chính được giữ làm exception chính?

**Đáp án:** Trong `getSuppressed()` của exception chính. Nếu wrap exception chính làm cause, nên giữ Throwable đó để không mất các lỗi suppressed liên quan.

### Bài 8 — Optional không phải lỗi

Một hàm đọc cấu hình bắt mọi `IOException` và trả `Optional.empty()`. Vì sao cách này nguy hiểm?

**Đáp án:** Nó đánh đồng “không tồn tại như một tình huống hợp lệ” với thiếu quyền, lỗi I/O hoặc lỗi hệ thống. Chỉ trả empty cho điều kiện absent được hợp đồng cho phép, chẳng hạn một `NoSuchFileException` cụ thể; còn lỗi khác cần truyền tiếp hoặc chuyển đúng kiểu lỗi.

### Bài 9 — Retry sau lỗi

Một callback gửi hóa đơn có thể đã hoàn tất ở dịch vụ nhận nhưng client chưa nhận phản hồi. Adapter chuyển lỗi thành `UncheckedIOException` rồi hệ thống tự retry ba lần. Có an toàn không?

**Đáp án:** Không thể kết luận. Cần idempotency key, kiểm tra trạng thái, giới hạn retry và chính sách điều phối. Chuyển kiểu exception không làm thao tác gửi trở nên an toàn khi chạy lại.

### Bài 10 — Chọn cách thiết kế

Có ba bước: đọc tệp có `IOException`, parse dữ liệu thành cấu trúc miền có thể không hợp lệ, rồi tính tổng thuần. Hãy đề xuất vị trí xử lý lỗi.

**Gợi ý đáp án:** Giữ bước đọc ở ranh giới I/O với `throws IOException` hoặc adapter có cause; bước parse dùng lỗi miền có kiểu hoặc ngoại lệ phân loại; bước tính tổng là hàm thuần chỉ nhận dữ liệu hợp lệ. Chuyển lỗi sang thông điệp UI hoặc HTTP ở tầng có trách nhiệm, không biến lỗi đọc thành chuỗi rỗng để parse tiếp.

## 25. Ghi nhớ

**Bộ chuyển đổi ngoại lệ giúp một lambda có checked exception làm việc với API nhận functional interface không khai `throws`.** Nhưng adapter đúng không chỉ làm cho mã biên dịch: nó phải có **chính sách chuyển lỗi rõ ràng**, giữ nguyên nhân gốc bằng `cause`, phân loại lỗi thích hợp, không nuốt ngắt/hủy và không tự tạo kết quả thành công giả.

`UncheckedIOException` là lựa chọn chuyên biệt hữu ích cho `IOException`; exception miền có constructor nhận `Throwable cause` phù hợp khi chuyển sang ngôn ngữ lỗi nghiệp vụ; `Result/Either` hữu ích khi thất bại là một nhánh dữ liệu dự kiến. Dùng `try-with-resources` để bảo toàn suppressed exceptions, thận trọng với `CompletionException` và `ExecutionException` trong quy trình bất đồng bộ, và chỉ retry khi hợp đồng I/O cho phép.

Trong thiết kế bằng hàm, hãy giữ **lõi biến đổi dữ liệu càng thuần càng tốt**, cô lập I/O ở các ranh giới có thể kiểm thử, dùng tên adapter thể hiện mục đích và chỉ wrap ở nơi thật sự bổ sung ý nghĩa. **Thông tin nguyên nhân lỗi là một phần quan trọng của hợp đồng vận hành**, không phải chi tiết có thể xóa bỏ chỉ để làm một chuỗi lambda ngắn hơn.
