# Đọc bằng `get` và xử lý khi chưa có ràng buộc

`ScopedValue<T>` cho phép truyền một giá trị qua các lời gọi phương thức trong cùng dynamic scope mà không phải thêm tham số vào mọi phương thức trung gian. Khi mã cần đọc giá trị, nó gọi `get()`. Nếu key chưa được bind trong thread hiện tại, `get()` ném `NoSuchElementException`; phương thức không tự trả về `null` hay một giá trị mặc định.

Scoped Values được preview lần thứ ba trong Java 23 theo JEP 481 và được hoàn tất trong Java 25 theo JEP 506. Vì vậy, hướng dẫn hiện hành nên dùng API ổn định từ JDK 25 trở lên, không dùng cú pháp preview cũ hoặc bật `--enable-preview` cho tính năng này.

## 1. Một ScopedValue có thể đang được bind hoặc chưa được bind

Tạo một key bằng `ScopedValue.newInstance()` sẽ tạo ra một `ScopedValue` ban đầu chưa được bind. Việc bind được thiết lập trong một phạm vi thực thi bằng `ScopedValue.where(key, value).run(...)` hoặc `.call(...)`:

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

ScopedValue.where(REQUEST_ID, "req-42").run(() -> {
    // REQUEST_ID được bind trong phần thực thi này.
    System.out.println(REQUEST_ID.get());
});

// Phạm vi run đã kết thúc, REQUEST_ID lại chưa được bind.
```

Binding có hiệu lực trên thread đang thực thi phần thân `run` hoặc `call`. Các phương thức được gọi trực tiếp hoặc gián tiếp trong phạm vi đó có thể đọc cùng giá trị nếu chúng truy cập được key. Khi phần thân hoàn tất bình thường hoặc ném exception, binding kết thúc và giá trị trước đó được khôi phục; nếu không có binding bên ngoài thì key trở về trạng thái chưa bind.

Trạng thái này là theo từng thread. `isBound()` trả lời câu hỏi key có đang được bind trên thread hiện tại hay không, không phải key đã từng được bind ở đâu đó trong ứng dụng.

## 2. `get()` khi chưa được bind sẽ ném `NoSuchElementException`

`get()` là lựa chọn phù hợp khi hợp đồng của phương thức đảm bảo rằng caller luôn gọi nó trong một scope đã bind key. Nếu điều kiện đó không được đáp ứng, API ném `java.util.NoSuchElementException`:

```java
import java.util.NoSuchElementException;

private static final ScopedValue<String> USER =
        ScopedValue.newInstance();

static void printUser() {
    System.out.println(USER.get());
}

public static void main(String[] args) {
    try {
        printUser();
    } catch (NoSuchElementException exception) {
        System.out.println("USER chưa được bind");
    }

    ScopedValue.where(USER, "linh").run(() -> System.out.println(USER.get()));
}
```

Kết quả:

```text
USER chưa được bind
linh
```

Không nên gọi `get()` rồi bắt `NoSuchElementException` ở mọi nơi chỉ để chọn giá trị mặc định. Nếu việc không có binding là một tình huống bình thường, dùng `orElse()` hoặc kiểm tra `isBound()` để diễn đạt ý định rõ hơn. Chỉ bắt exception tại ranh giới cần chuyển lỗi thành phản hồi hoặc thông báo phù hợp.

## 3. Chọn cách đọc theo hợp đồng của phương thức

`ScopedValue` cung cấp ba cách xử lý phổ biến khi key có thể chưa được bind:

| API | Khi key đã bind | Khi key chưa bind | Dùng khi |
| --- | --- | --- | --- |
| `get()` | Trả về giá trị đã bind | Ném `NoSuchElementException` | Binding là điều kiện bắt buộc và caller bảo đảm điều kiện đó |
| `isBound()` | Trả về `true` | Trả về `false` | Cần rẽ nhánh theo sự hiện diện của binding |
| `orElse(other)` | Trả về giá trị đã bind | Trả về `other` | Có giá trị thay thế hợp lệ |
| `orElseThrow(supplier)` | Trả về giá trị đã bind | Ném exception do supplier tạo ra | Binding là bắt buộc và cần exception theo hợp đồng ứng dụng |

### Dùng `isBound()` khi cần hai nhánh xử lý

```java
static void logRequestContext() {
    if (REQUEST_ID.isBound()) {
        System.out.println("Request: " + REQUEST_ID.get());
    } else {
        System.out.println("Không có request context");
    }
}
```

Đọc `get()` bên trong nhánh `isBound()` giúp thể hiện rằng giá trị chỉ được truy cập khi đã có binding. Tránh viết điều kiện `REQUEST_ID.get() != null` để kiểm tra trạng thái: một binding có thể chứa `null`, nên kiểm tra `null` không tương đương với kiểm tra có binding.

### Dùng `orElse()` khi có fallback

```java
static String currentRequestId() {
    return REQUEST_ID.orElse("background-task");
}
```

Nếu `REQUEST_ID` chưa được bind trên thread hiện tại, phương thức trả về `"background-task"`. Nếu key đã bind, phương thức trả về giá trị đã bind. `orElse()` không tạo binding mới và không làm cho key trở thành bound sau khi gọi.

Chọn fallback có ý nghĩa với nghiệp vụ. Ví dụ, có thể dùng nhãn `"anonymous"` cho tác vụ không gắn người dùng, nhưng không nên tự đặt một user ID giả nếu các bước sau dùng ID đó cho phân quyền hoặc ghi nhận kiểm toán.

### Dùng `orElseThrow()` khi thiếu binding là lỗi nghiệp vụ

```java
static String requiredRequestId() {
    return REQUEST_ID.orElseThrow(
            () -> new IllegalStateException("Request context is required"));
}
```

`orElseThrow()` trả về giá trị khi key đã bind. Khi chưa bind, supplier được gọi để tạo exception cần ném. Cách này cho phép phương thức phát ra loại exception phù hợp với hợp đồng của nó, thay vì để `NoSuchElementException` từ `get()` trở thành lỗi mặc định ở sâu bên trong.

Supplier chỉ được gọi khi key chưa bind, vì vậy việc tạo exception không diễn ra ở nhánh thành công. Không truyền `null` làm supplier.

## 4. Ví dụ hoàn chỉnh: đọc request context theo ba chính sách

Ví dụ dưới đây dùng API ổn định trên Java 25 trở lên. Một hàm đọc ID tùy chọn dùng fallback, một hàm khác yêu cầu ID và ném exception nghiệp vụ khi không có binding:

```java
import java.util.NoSuchElementException;

public class ScopedValueReadExample {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static String currentRequestId() {
        return REQUEST_ID.orElse("no-request");
    }

    static String requiredRequestId() {
        return REQUEST_ID.orElseThrow(
                () -> new IllegalStateException("Request ID is required"));
    }

    static void processRequest() {
        System.out.println("Bound: " + REQUEST_ID.isBound());
        System.out.println("get: " + REQUEST_ID.get());
        System.out.println("fallback: " + currentRequestId());
        System.out.println("required: " + requiredRequestId());
    }

    public static void main(String[] args) {
        System.out.println("Initially bound: " + REQUEST_ID.isBound());
        System.out.println("Fallback outside scope: " + currentRequestId());

        try {
            REQUEST_ID.get();
        } catch (NoSuchElementException exception) {
            System.out.println("get outside scope: NoSuchElementException");
        }

        try {
            requiredRequestId();
        } catch (IllegalStateException exception) {
            System.out.println("required outside scope: " + exception.getMessage());
        }

        ScopedValue.where(REQUEST_ID, "req-2026-0042")
                .run(ScopedValueReadExample::processRequest);

        System.out.println("Bound after scope: " + REQUEST_ID.isBound());
    }
}
```

Kết quả:

```text
Initially bound: false
Fallback outside scope: no-request
get outside scope: NoSuchElementException
required outside scope: Request ID is required
Bound: true
get: req-2026-0042
fallback: req-2026-0042
required: req-2026-0042
Bound after scope: false
```

Ví dụ thể hiện rõ ba hợp đồng: `get()` báo lỗi nếu caller vi phạm giả định binding; `orElse()` cho phép tiếp tục với fallback; `orElseThrow()` chuyển trường hợp thiếu binding thành exception có ý nghĩa với ứng dụng. Sau khi `run` kết thúc, binding tự động hết hiệu lực.

## 5. Binding lồng nhau và giá trị được khôi phục

Một scope bên trong có thể bind lại cùng key với giá trị khác. Trong scope trong, `get()` đọc binding gần nhất; khi scope trong kết thúc, binding bên ngoài được khôi phục:

```java
private static final ScopedValue<String> TENANT =
        ScopedValue.newInstance();

ScopedValue.where(TENANT, "tenant-a").run(() -> {
    System.out.println(TENANT.get()); // tenant-a

    ScopedValue.where(TENANT, "tenant-b").run(() -> {
        System.out.println(TENANT.get()); // tenant-b
    });

    System.out.println(TENANT.get()); // tenant-a
});

System.out.println(TENANT.isBound()); // false
```

Vì vậy, không cần lưu giá trị cũ rồi tự gán lại như cách thường làm với biến trạng thái mutable. Ranh giới scope đảm nhiệm việc khôi phục binding ngay cả khi phần thân scope kết thúc bằng exception.

## 6. Phân biệt chưa bind với bind giá trị `null`

API cho phép `ScopedValue.where(key, null)`. Trường hợp này khác với key chưa được bind:

```java
private static final ScopedValue<String> LABEL =
        ScopedValue.newInstance();

ScopedValue.where(LABEL, null).run(() -> {
    System.out.println(LABEL.isBound());       // true
    System.out.println(LABEL.get() == null);   // true
    System.out.println(LABEL.orElse("other") == null); // true
});
```

Khi key đã bind `null`, `isBound()` vẫn trả về `true`; `get()` và `orElse("other")` trả về `null` vì binding đang tồn tại. Vì thế, không dùng phép kiểm tra null để suy ra trạng thái bound/unbound.

Trong thiết kế ứng dụng, thường nên tránh bind `null` nếu `null` không có ý nghĩa nghiệp vụ rõ ràng. Có thể biểu diễn sự vắng mặt bằng cách không tạo binding, hoặc bind một kiểu rõ ràng như `Optional<T>` nếu cần phân biệt nhiều trạng thái. Trên API Java 25+, tham số fallback `other` của `orElse()` không được là `null`; `orElse(null)` ném `NullPointerException`.

## 7. Những lỗi thường gặp

- **Cho rằng `get()` trả `null` khi chưa bind:** thực tế nó ném `NoSuchElementException`.
- **Gọi `get()` ngoài dynamic scope:** chỉ gọi trực tiếp khi hợp đồng phương thức bảo đảm binding tồn tại; nếu không, chọn `isBound`, `orElse` hoặc `orElseThrow`.
- **Dùng `get() != null` để kiểm tra binding:** binding có thể chứa `null`; dùng `isBound()`.
- **Dùng `orElse(null)`:** fallback `null` không hợp lệ trên API ổn định từ Java 25; chọn giá trị fallback có ý nghĩa hoặc dùng `orElseThrow`.
- **Cho rằng binding tồn tại toàn ứng dụng:** binding được tra theo thread hiện tại và dynamic scope đang hoạt động.
- **Cho rằng binding còn hiệu lực sau `run` hoặc `call`:** khi phần thực thi kết thúc, binding được khôi phục về trạng thái trước đó.
- **Dùng fallback che mất lỗi cấu hình:** nếu request context hoặc security principal bắt buộc phải có, dùng `orElseThrow` để lỗi xuất hiện rõ ràng thay vì âm thầm chạy với giá trị mặc định.
- **Dùng cú pháp từ bản preview Java 23:** API đã được hoàn tất ở Java 25; code mới nên dùng chữ ký và cách bind ổn định hiện hành.

## 8. Chọn phương thức phù hợp

| Câu hỏi | Cách đọc |
| --- | --- |
| Phương thức chỉ hợp lệ bên trong scope đã bind? | `get()` |
| Binding có thể có hoặc không và cần hai nhánh xử lý? | `isBound()` rồi đọc bằng `get()` trong nhánh bound |
| Thiếu binding có thể dùng giá trị thay thế? | `orElse(fallback)` |
| Thiếu binding là vi phạm hợp đồng và cần exception riêng? | `orElseThrow(() -> exception)` |
| Cần phân biệt bound-null với unbound? | `isBound()`; tránh dùng null làm tín hiệu trạng thái |

Hãy chọn chính sách đọc ngay tại nơi tiêu thụ dữ liệu. Điều đó làm rõ liệu binding là bắt buộc, tùy chọn hay có thể mang giá trị `null`, đồng thời giúp lỗi thiếu context xuất hiện đúng tại ranh giới phù hợp.

## Tài liệu tham khảo

- [ScopedValue — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): hợp đồng chính thức của `get`, `isBound`, `orElse`, `orElseThrow` và phạm vi binding.
- [ScopedValue — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html): API hiện hành, exception khi chưa bind và semantics của binding theo thread.
- [JEP 506: Scoped Values](https://openjdk.org/jeps/506): tính năng được hoàn tất trong Java 25.
- [JEP 481: Scoped Values (Third Preview)](https://openjdk.org/jeps/481): trạng thái preview của Scoped Values trong Java 23.
- [Scoped Values — Java SE 25 Core Libraries Developer's Guide](https://docs.oracle.com/en/java/javase/25/core/scoped-values.html): khái niệm và cách sử dụng Scoped Values trong thư viện Java.
