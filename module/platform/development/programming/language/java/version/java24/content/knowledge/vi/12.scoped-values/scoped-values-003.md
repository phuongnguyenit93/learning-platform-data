# Trả kết quả bằng `Carrier.call` và `ScopedValue.CallableOp`

## 1. Mục tiêu và phạm vi phiên bản

Trong chương **Scoped Values** thuộc học phần `JAVA_VERSION_JAVA24`, chúng ta tìm hiểu cách truyền **ngữ cảnh chỉ đọc theo phạm vi thực thi** đến các phương thức sâu trong call stack mà không phải chuyển tham số qua mọi tầng. Bài này tập trung vào trường hợp **thao tác cần trả về kết quả**, bằng hai thành phần trong `java.lang`:

- `ScopedValue.Carrier.call(...)`: thực thi một tác vụ **trong các binding được chỉ định**, nhận kết quả tác vụ và khôi phục binding sau khi kết thúc.
- `ScopedValue.CallableOp<R, X>`: functional interface cho tác vụ **trả về `R`** và có thể khai báo **ném ngoại lệ kiểu `X`**.

Bạn sẽ biết cách tạo, sử dụng và lồng nhiều binding, nhận giá trị từ `call`, truyền tiếp checked exception mà không tự bọc thành `RuntimeException`, kiểm tra tính bất biến của `Carrier` và xử lý các lỗi khi binding kết thúc.

### Trạng thái tính năng cần nhớ

| JDK | Trạng thái Scoped Values | Cách chạy ví dụ |
| --- | --- | --- |
| **Java 24** | **JEP 487 — Scoped Values (Fourth Preview)** | Cần `--enable-preview` cùng mức nguồn 24 |
| **Java 25** | **JEP 506 — Scoped Values (chuẩn hóa)** | Không cần preview cho API này |
| **Java 26 trở lên** | API chuẩn vẫn hiện diện và các quy tắc `Carrier.call` còn áp dụng | Biên dịch/chạy như API thông thường |

**Lưu ý về kiến thức còn hiệu lực:** `Carrier` và `CallableOp` không phải API legacy. Cả hai vẫn được dùng sau khi Scoped Values chuẩn hóa trong Java 25. Bài học giải thích hành vi của Java 24 nhưng **ưu tiên ví dụ chạy trực tiếp với JDK 25+**, thay vì phụ thuộc preview của một bản JDK không LTS. Không nhầm trạng thái chuẩn hóa của Scoped Values với **Structured Concurrency**, vốn vẫn là preview ở các JDK gần đây. Các tính năng khác của học phần Java 24 như Stream Gatherers, Class-File API, cải tiến virtual threads, AOT và mật mã hậu lượng tử có vòng đời riêng; không suy ra cờ preview chung chỉ từ số phiên bản JDK.

## 2. Vấn đề: phương thức sâu trong stack cần ngữ cảnh và phải trả dữ liệu

Giả sử một request có mã theo dõi `requestId`. Controller gọi service, rồi service gọi bộ tạo báo cáo. Chỉ bộ tạo báo cáo cần đọc mã đó; việc truyền `requestId` qua từng chữ ký phương thức có thể khiến API rườm rà:

```text
controller(requestId)
    └── service(requestId)
            └── reportBuilder(requestId) → String
```

Với `ScopedValue`, controller ràng buộc một khóa với dữ liệu trong một **dynamic scope**. Các phương thức được gọi trực tiếp hoặc gián tiếp trong cùng luồng có quyền truy cập khóa có thể đọc giá trị:

```text
ScopedValue.where(REQUEST_ID, "req-42").call(...)
    └── service()
            └── reportBuilder() → đọc REQUEST_ID.get()

call(...) → nhận String và kết thúc binding
```

Khác việc chỉ thực hiện side effect, mục tiêu ở đây là **trả kết quả trực tiếp** về caller. Đó là lý do dùng `Carrier.call` thay vì `Carrier.run`.

**Quan trọng:** `call` thực thi tác vụ **đồng bộ trên luồng hiện tại**, không tự tạo virtual thread, executor hay chạy bất đồng bộ. Scoped Values giúp tổ chức ngữ cảnh; nếu cần chạy các tác vụ đồng thời, phải phối hợp với công cụ concurrency phù hợp.

## 3. Hiểu chữ ký API chuẩn từ Java 25

### 3.1. `ScopedValue` và `Carrier`

Các phương thức liên quan:

```java
// Tạo khóa mới; ban đầu không được bind trên bất kỳ thread nào.
static <T> ScopedValue<T> ScopedValue.newInstance()

// Tạo Carrier chứa một ánh xạ khóa → giá trị.
static <T> ScopedValue.Carrier ScopedValue.where(
    ScopedValue<T> key, T value
)

// Thêm hoặc thay một ánh xạ vào Carrier mới; không sửa Carrier cũ.
<T> ScopedValue.Carrier Carrier.where(ScopedValue<T> key, T value)

// Thực thi một tác vụ trả kết quả trong dynamic scope tương ứng.
<R, X extends Throwable> R Carrier.call(
    ScopedValue.CallableOp<? extends R, X> op
) throws X

// Thực thi công việc không trả kết quả.
void Carrier.run(Runnable op)
```

Đây là **chữ ký trình bày giản lược** nhằm nêu ý nghĩa kiểu; các khai báo thực tế nằm trên những kiểu tương ứng trong thư viện Java.

Một `Carrier` là **tập ánh xạ bất biến, thread-safe**. Tạo `Carrier` **chưa làm khóa được bind trong luồng**; chỉ khi gọi `run` hoặc `call`, các binding mới có hiệu lực trong thời gian thực thi thao tác.

### 3.2. `ScopedValue.CallableOp<R, X>`

Functional interface được định nghĩa về mặt ý nghĩa như sau (bên dưới **lược bỏ lớp bao ngoài `ScopedValue`**; tên đầy đủ khi sử dụng là `ScopedValue.CallableOp`):

```java
@FunctionalInterface
public interface CallableOp<R, X extends Throwable> {
    R call() throws X;
}
```

Trong đó:

| Thành phần | Vai trò |
| --- | --- |
| `R` | Kiểu dữ liệu trả về của operation: `String`, `int` được boxing, `record`, `List`… |
| `X extends Throwable` | Kiểu ngoại lệ operation được phép khai báo |
| `call() throws X` | Phương thức trừu tượng duy nhất, dùng được lambda hoặc method reference |
| `Carrier.call(op)` | Trả trực tiếp giá trị `R`; truyền tiếp ngoại lệ do operation ném |

Đây **không phải** `java.util.concurrent.Callable<V>`: kiểu `Callable` của package concurrent khai báo `call() throws Exception`, còn `ScopedValue.CallableOp<R, X>` giữ **tham số kiểu ngoại lệ `X`** để bộ biên dịch suy luận chính xác hơn. Bạn cũng không cần tạo `Future` hoặc gọi `get()` như với executor.

### 3.3. `run` khác `call` thế nào?

| Khía cạnh | `Carrier.run(Runnable)` | `Carrier.call(CallableOp<R,X>)` |
| --- | --- | --- |
| Giá trị trả về | `void` | `R` |
| Functional interface | `Runnable`, phương thức `run()` | `ScopedValue.CallableOp<R,X>`, phương thức `call()` |
| Checked exception | `Runnable.run()` không khai báo checked exception | `CallableOp.call()` có thể khai báo `throws X` |
| Binding tự khôi phục | Có | Có |
| Tác vụ chạy trên thread hiện tại | Có | Có |
| Dùng cho | Ghi log, gọi phương thức `void` | Tính toán, đọc dữ liệu, tổng hợp và **trả kết quả** |

Chọn theo yêu cầu đầu ra, không dựa vào suy đoán rằng `call` “chạy song song” còn `run` “chạy tuần tự”: **cả hai không tự sinh thread**.

## 4. Ví dụ đầu tiên: trả `String` mà không phải truyền ngữ cảnh qua mọi hàm

Tạo tệp `RequestMessage.java`:

```java
public class RequestMessage {
    private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

    private static String buildMessage() {
        // Chỉ mã có quyền truy cập khóa REQUEST_ID mới đọc được binding.
        return "Báo cáo của " + REQUEST_ID.get();
    }

    private static String generateReport() {
        // Không cần nhận requestId qua tham số.
        return buildMessage();
    }

    static String handle(String requestId) {
        return ScopedValue.where(REQUEST_ID, requestId)
            .call(RequestMessage::generateReport);
    }

    public static void main(String[] args) {
        System.out.println(handle("req-42"));
        System.out.println("Bên ngoài scope: " + REQUEST_ID.isBound());
    }
}
```

Với **JDK 25 trở lên**:

```bash
java --version
java RequestMessage.java
```

Kết quả:

```text
Báo cáo của req-42
Bên ngoài scope: false
```

Phân tích tuần tự:

1. `ScopedValue.newInstance()` tạo một **khóa**, không cung cấp giá trị mặc định.
2. `ScopedValue.where(REQUEST_ID, requestId)` tạo một `Carrier` chứa mapping.
3. `Carrier.call(RequestMessage::generateReport)` bind khóa **trong luồng gọi** và gọi method reference.
4. `generateReport()` gọi `buildMessage()`; method sâu bên trong đọc `REQUEST_ID.get()` theo binding đang hoạt động.
5. `generateReport()` trả chuỗi; `call()` trả **chính chuỗi đó** cho `handle()`.
6. Khi `call()` rời scope, binding được khôi phục; `REQUEST_ID.isBound()` trả về `false` bên ngoài.

**Không có cơ chế gán `REQUEST_ID.set(...)`:** Scoped Values không cho thay trực tiếp binding hiện tại như `ThreadLocal.set`. Khi muốn một giá trị khác, bạn mở **scope lồng nhau** với binding mới rồi để scope kết thúc tự khôi phục.

## 5. Xử lý checked exception bằng `CallableOp<R, X>`

Khả năng giữ kiểu ngoại lệ là đặc điểm chính của `Carrier.call`. Giả sử một tác vụ xử lý dữ liệu có thể ném `IOException`.

Tạo `CheckedResult.java`:

```java
import java.io.IOException;

public class CheckedResult {
    private static final ScopedValue<String> SOURCE =
        ScopedValue.newInstance();

    static String readRecord() throws IOException {
        String source = SOURCE.get();
        if (source.isBlank()) {
            throw new IOException("Nguồn dữ liệu trống");
        }
        return "Đã đọc: " + source;
    }

    static String process(String source) throws IOException {
        // Interface này khai báo R=String và X=IOException.
        ScopedValue.CallableOp<String, IOException> action =
            CheckedResult::readRecord;

        return ScopedValue.where(SOURCE, source).call(action);
    }

    public static void main(String[] args) {
        try {
            System.out.println(process("inbox"));
            System.out.println(process(""));
        } catch (IOException e) {
            System.out.println("Lỗi I/O: " + e.getMessage());
        }
        System.out.println("Đã khôi phục: " + !SOURCE.isBound());
    }
}
```

Kết quả:

```text
Đã đọc: inbox
Lỗi I/O: Nguồn dữ liệu trống
Đã khôi phục: true
```

**Những điều quan trọng:**

- `CallableOp<String, IOException>` mô tả phép xử lý **trả `String` hoặc ném `IOException`**. Nó không biến exception thành một giá trị kiểu `String`.
- `Carrier.call(action)` khai báo `throws X`, vì vậy `process(...)` có thể khai báo `throws IOException` và caller bắt đúng loại. **Không cần `ExecutionException`, `Future.get()` hay bọc thành `RuntimeException`**.
- Ngay cả khi `readRecord()` ném `IOException`, binding `SOURCE` vẫn được khôi phục trước khi ngoại lệ đi ra `call()`.
- Ví dụ dùng exception giả lập để kiểm chứng hợp đồng; trong ứng dụng thật, `readRecord()` có thể gọi `Files.readString(...)` hoặc API I/O khác có checked exception.

Bạn cũng có thể truyền lambda trực tiếp nếu bộ biên dịch có đủ ngữ cảnh:

```java
static String processInline(String source) throws java.io.IOException {
    return ScopedValue.where(SOURCE, source)
        .call(() -> readRecord());
}
```

Đây là **phương thức bổ sung cho lớp `CheckedResult`** phía trên, không phải chương trình độc lập. Khi cần tái sử dụng hành vi hoặc muốn thể hiện rõ `X` trong API công khai, khai báo biến `CallableOp<R,X>` tường minh như ví dụ chính dễ đọc hơn.

### `CallableOp` có thể trả `null` không?

**Có.** Tài liệu API cho phép operation trả `null`. Tuy nhiên trong code nghiệp vụ, hãy xem xét trả `Optional<R>`, record thể hiện trạng thái hoặc ngoại lệ có ngữ nghĩa nếu `null` dễ gây hiểu nhầm. Việc trả `null` không ảnh hưởng đến cơ chế khôi phục binding.

## 6. Gắn nhiều giá trị vào cùng một `Carrier`

Một request thực tế thường cần cả **request ID** lẫn **locale**. `Carrier.where(...)` có thể tạo một carrier mới chứa nhiều ánh xạ.

Tạo tệp `ReportContext.java`:

```java
import java.util.Locale;

public class ReportContext {
    private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();
    private static final ScopedValue<Locale> LOCALE =
        ScopedValue.newInstance();

    static String render() {
        return REQUEST_ID.get() + "@" + LOCALE.get().toLanguageTag();
    }

    static String handle(String id, Locale locale) {
        return ScopedValue.where(REQUEST_ID, id)
            .where(LOCALE, locale)
            .call(ReportContext::render);
    }

    public static void main(String[] args) {
        System.out.println(
            handle("req-101", Locale.forLanguageTag("vi-VN"))
        );
        System.out.println(REQUEST_ID.isBound());
        System.out.println(LOCALE.isBound());
    }
}
```

Kết quả:

```text
req-101@vi-VN
false
false
```

`Carrier` không nhất thiết chứa các giá trị cùng kiểu: một khóa có thể là `ScopedValue<String>`, khóa khác là `ScopedValue<Locale>` hoặc `ScopedValue<RequestContext>`. Tất cả được bind **đồng thời và nhất quán** trong operation truyền cho `call`.

**Khuyến nghị:** nếu nhiều trường luôn đi cùng nhau và cùng vòng đời, có thể dùng một `record RequestContext(String id, Locale locale)` rồi bind vào một `ScopedValue<RequestContext>`. Đây là cách giảm số khóa riêng lẻ mà vẫn giữ một cấu trúc ngữ cảnh bất biến.

## 7. `Carrier` bất biến; tạo carrier không đồng nghĩa tạo binding

Tạo `CarrierImmutability.java`:

```java
public class CarrierImmutability {
    private static final ScopedValue<String> MODE =
        ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.Carrier original =
            ScopedValue.where(MODE, "read");

        ScopedValue.Carrier modified =
            original.where(MODE, "write");

        System.out.println(original.get(MODE));
        System.out.println(modified.get(MODE));
        System.out.println(MODE.isBound());

        String result = modified.call(() -> MODE.get());
        System.out.println(result);
        System.out.println(MODE.isBound());
    }
}
```

Kết quả:

```text
read
write
false
write
false
```

Đặc biệt cần phân biệt **hai phương thức `get`**:

| Lời gọi | Đọc ở đâu? | Điều kiện |
| --- | --- | --- |
| `carrier.get(KEY)` | Giá trị **được lưu trong ánh xạ của Carrier** | Carrier phải có KEY; nếu không ném `NoSuchElementException` |
| `KEY.get()` | Giá trị **đang được bind trên luồng hiện tại** | Luồng phải nằm trong scope đã bind KEY; nếu không ném `NoSuchElementException` |
| `KEY.orElse(fallback)` | Binding trên luồng hiện tại, nếu không có thì dùng fallback | Không yêu cầu KEY đã được bind |
| `KEY.isBound()` | Cho biết luồng hiện tại có binding hay không | Trả `boolean` |

Trong ví dụ trên, dù `original.get(MODE)` trả `"read"`, `MODE.isBound()` vẫn là `false` trước khi gọi `call`. Điều này ngăn nhầm lẫn phổ biến rằng `Carrier.where(...)` là thao tác giống `ThreadLocal.set(...)`.

**Ghi chú về `null`:** giá trị mapping có thể là `null`. Một khóa bind vào `null` vẫn được xem là **đã bind**; việc kiểm tra `isBound()` khác với kiểm tra `get() != null`. Đối với khóa chưa bind, `get()` ném `NoSuchElementException`. Không dùng `null` để biểu diễn một cách tùy tiện cả “không có binding” lẫn “có binding nhưng không có dữ liệu”.

## 8. Scope lồng nhau: rebinding và tự động khôi phục

Binding trong Scoped Values có tính chất **động và có thể che khuất tạm thời (rebind)**. Khi scope bên trong kết thúc, giá trị trước đó xuất hiện lại.

Tạo `NestedCalls.java`:

```java
public class NestedCalls {
    private static final ScopedValue<String> ENV =
        ScopedValue.newInstance();

    static String inspect() {
        return ENV.get();
    }

    public static void main(String[] args) {
        String result = ScopedValue.where(ENV, "outer").call(() -> {
            String before = inspect();

            String inner = ScopedValue.where(ENV, "inner")
                .call(NestedCalls::inspect);

            String after = inspect();
            return before + " | " + inner + " | " + after;
        });

        System.out.println(result);
        System.out.println("Ngoài scope: " + ENV.isBound());
    }
}
```

Kết quả:

```text
outer | inner | outer
Ngoài scope: false
```

Giải thích:

1. `call` bên ngoài bind `ENV = "outer"`.
2. `call` bên trong tạm bind `ENV = "inner"` và trả chuỗi tương ứng.
3. Sau khi `call` bên trong kết thúc, binding trước đó `"outer"` được khôi phục.
4. Khi `call` ngoài kết thúc, khóa trở lại trạng thái **không bind**.

**Không dùng rebinding để cập nhật trạng thái toàn cục.** Binding mới chỉ sống trong scope trong, không thay đổi carrier cũ hay binding của những luồng khác.

### Hình dung stack binding

```text
Trước call:           ENV chưa bind
    │
    ├─ call(outer):   ENV → "outer"
    │      │
    │      ├─ call(inner): ENV → "inner"
    │      └─ kết thúc:    ENV → "outer"
    │
    └─ kết thúc:      ENV chưa bind
```

## 9. Ngoại lệ và khôi phục binding: kiểm thử không rò rỉ

`Carrier.call` khôi phục binding dù operation hoàn tất bình thường **hay ném ngoại lệ**. Đây là khác biệt thiết kế quan trọng với `ThreadLocal`, nơi lập trình viên phải tự `remove()` hoặc khôi phục giá trị trong `finally`.

Tạo `ScopeCleanup.java`:

```java
public class ScopeCleanup {
    private static final ScopedValue<String> CONTEXT =
        ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.CallableOp<String, IllegalStateException> failing =
            () -> {
                if (!"active".equals(CONTEXT.get())) {
                    throw new AssertionError("Binding không chính xác");
                }
                throw new IllegalStateException("demo");
            };

        try {
            ScopedValue.where(CONTEXT, "active").call(failing);
        } catch (IllegalStateException e) {
            System.out.println("Đã nhận lỗi: " + e.getMessage());
        }

        System.out.println("Đã cleanup: " + !CONTEXT.isBound());
    }
}
```

Kết quả:

```text
Đã nhận lỗi: demo
Đã cleanup: true
```

**Ranh giới bảo đảm:** cơ chế này dọn **binding**; nó **không** tự hoàn tác những side effect khác (ghi database, gửi HTTP request, chỉnh sửa đối tượng). Nếu operation thay đổi dữ liệu bên ngoài, vẫn cần transaction, quản lý tài nguyên, timeout và chính sách xử lý lỗi tương ứng.

### Vấn đề `StructureViolationException`

Trong trường hợp operation mở một `StructuredTaskScope` (API của Structured Concurrency còn preview ở các JDK hiện hành) nhưng **không đóng scope đó đúng cách**, Javadoc cho biết có thể phát hiện vi phạm cấu trúc và ném `StructureViolationException` khi `call` hoàn tất. Quy tắc này **không đòi phải dùng Structured Concurrency** để gọi `Carrier.call`; tất cả ví dụ độc lập trong bài chỉ sử dụng Scoped Values chuẩn và không cần bật preview trên JDK 25+.

## 10. Dùng `CallableOp` với method reference và kiến trúc nhiều lớp

Điểm mạnh của `CallableOp` là cho phép xử lý nhiều tầng nhưng vẫn giữ kiểu kết quả và ngoại lệ:

```text
HTTP handler
  └─ ScopedValue.where(REQUEST, context).call(service::execute)
         └─ service.execute()
              └─ repository.load()
                   └─ REQUEST.get()
         ← trả Result, hoặc truyền IOException
  ← binding được khôi phục
```

Một mẫu ngắn trong ứng dụng (các lớp `service`, `Result` là phần của ứng dụng):

```java
// Đoạn phác thảo, không phải chương trình độc lập.
Result handle(RequestContext context) throws java.io.IOException {
    ScopedValue.CallableOp<Result, java.io.IOException> task =
        service::execute;
    return ScopedValue.where(REQUEST_CONTEXT, context).call(task);
}
```

Trong mã thực tế, khai báo khóa có phạm vi truy cập **hẹp** (chẳng hạn `private static final ScopedValue<RequestContext>`) và cung cấp API phương thức được kiểm soát thay vì công khai mọi khóa. Bất kỳ mã nào giữ được tham chiếu đến khóa đều có thể gọi `get()` khi có binding; **Scoped Values không tự là ranh giới bảo mật tuyệt đối**.

Nên dùng `record` hoặc đối tượng bất biến cho request metadata; `ScopedValue` không biến đối tượng mutable thành bất biến. Nếu bind một `ArrayList` rồi nhiều tác vụ con cùng sửa nó, bạn vẫn phải giải quyết data race và đồng bộ như bình thường.

## 11. Liên hệ virtual threads và Structured Concurrency

Scoped Values **ràng buộc theo luồng đang thực thi**. Những hàm cùng call stack (gọi trực tiếp hoặc gián tiếp) trong scope có thể đọc bằng `get()`.

**Không phải mọi thread mới đều tự thừa hưởng binding.** Ví dụ gọi `Thread.ofVirtual().start(...)` hoặc gửi việc sang executor không tự tạo quan hệ kế thừa scoped binding như một `StructuredTaskScope`. Nếu cần dữ liệu trên một tác vụ độc lập, hãy bind một scope riêng bên trong tác vụ hoặc thiết kế truyền context tường minh.

Trong **Structured Concurrency**, các subtask được fork từ scope hợp lệ có thể **thừa hưởng scoped bindings**, theo các quy tắc chụp binding khi scope được mở. Đây là cách mở rộng mô hình dynamic scope trên cây tác vụ. Nhưng API `StructuredTaskScope` đang dùng vẫn là **preview và khác nhau giữa Java 24/25/26/27**; không nên ghép một ví dụ `StructuredTaskScope` cũ với `ScopedValue` chuẩn mà không kiểm tra JDK đích.

Hãy phân biệt:

| Công cụ | Giá trị chính | Tình trạng |
| --- | --- | --- |
| `ScopedValue.where(...).call(...)` | Truyền ngữ cảnh ngắn hạn, lấy kết quả có kiểu, tự khôi phục | **Chuẩn từ JDK 25** |
| Virtual threads | Nhiều tác vụ chờ I/O với chi phí thread nhẹ | **Chuẩn từ JDK 21** |
| `Gatherers.mapConcurrent(...)` | Ánh xạ stream đồng thời, giới hạn mapper, bảo toàn thứ tự kết quả của nguồn có thứ tự | **Chuẩn từ JDK 24** |
| `StructuredTaskScope` | Quản lý vòng đời một nhóm tác vụ cha–con, join/cancel | **Vẫn preview** trong JDK mới |

Nếu nhu cầu chỉ là tính báo cáo trong cùng một thread, dùng `Carrier.call` **không cần** Structured Concurrency hay virtual threads. Không thêm concurrency chỉ vì bài học đề cập công nghệ mới.

## 12. Các lỗi thường gặp và cách khắc phục

### Lỗi `NoSuchElementException` khi gọi `KEY.get()`

**Nguyên nhân:** khóa chưa được bind trong thread hiện tại, hoặc đã rời dynamic scope. **Cách sửa:** bảo đảm phép đọc nằm bên trong `where(KEY,value).call(...)` hoặc `run(...)`; nếu giá trị tùy chọn, dùng `isBound()`/`orElse(...)` theo hợp đồng ứng dụng.

### Nhầm `Carrier.get(KEY)` với `KEY.get()`

**Nguyên nhân:** `Carrier.get` chỉ đọc dữ liệu cấu hình của carrier, **không yêu cầu đang trong scope**. `KEY.get` đọc binding động của thread hiện tại. **Cách sửa:** dùng `carrier.get` để kiểm tra mapping trước khi chạy; dùng `KEY.get` trong hàm xử lý bên trong scope.

### Dùng `run` nhưng muốn trả kết quả

**Nguyên nhân:** `Runnable.run()` trả `void`. **Cách sửa:** dùng `call(() -> compute())`, trả một kết quả có kiểu, không lấy dữ liệu bằng cách ghi vào biến mutable từ lambda chỉ để “truyền kết quả ra ngoài”.

### Tưởng `call` tự chuyển sang virtual thread

**Nguyên nhân:** API không tự sinh thread. **Cách sửa:** nếu muốn chạy song song, thiết kế chiến lược task/executor hoặc Structured Concurrency riêng và quyết định cách mang context qua các ranh giới luồng.

### Đọc được key sau khi `call` đã kết thúc

**Nguyên nhân:** nhầm dữ liệu trong `Carrier` với binding đang còn hiệu lực. **Cách sửa:** kết quả trả về từ `call` là dữ liệu bình thường và có thể giữ lại; **binding thì tự khôi phục**. Nếu cần dữ liệu context sau scope, truyền nó như một phần giá trị kết quả.

### Lỗi preview trên JDK 24

**Nguyên nhân:** Scoped Values vẫn là preview ở JDK 24. **Cách sửa:** bật preview khi biên dịch/chạy trên **đúng JDK 24**. **Không giữ các cờ này cho riêng Scoped Values trên JDK 25+**.

### Exception bị bọc sai hoặc bị nuốt

**Nguyên nhân:** cố dùng `Runnable` cho thao tác ném checked exception, hoặc bọc tất cả thành `RuntimeException` vì hiểu nhầm chữ ký. **Cách sửa:** khai báo `CallableOp<R, IOException>` và để `Carrier.call` truyền ngoại lệ theo kiểu `X`; caller vẫn chịu trách nhiệm xử lý lỗi.

## 13. Kiểm thử và bài tập

Các kiểm thử tối thiểu nên có trước khi dùng trong môi trường nhiều request:

1. **Kết quả:** `call` trả đúng kiểu và giá trị; không phụ thuộc vào biến toàn cục mutable.
2. **Cleanup thành công:** sau `call` không còn binding khi ban đầu khóa chưa bind.
3. **Cleanup thất bại:** operation ném checked exception; caller bắt được đúng loại và binding vẫn được khôi phục.
4. **Rebinding:** scope ngoài `"outer"`, scope trong `"inner"`; sau scope trong phải đọc lại `"outer"`.
5. **Carrier bất biến:** `carrier.where(KEY,newValue)` trả carrier mới, không thay đổi mapping trong carrier cũ.
6. **Ngữ cảnh ở luồng khác:** xác nhận không mặc định thừa hưởng binding qua việc tạo thread tùy ý, kể cả virtual thread.
7. **Khả năng tương thích:** ví dụ chạy không cần preview trên JDK 25+, trong khi JDK 24 yêu cầu đúng cờ preview.

### Bài tập 1 — Trả về một record

Tạo `record Report(String requestId, int itemCount)`. Sử dụng `ScopedValue<String> REQUEST_ID` và `Carrier.call` để gọi phương thức tạo `Report`; trong phương thức đó, lấy request ID từ `REQUEST_ID.get()` và nhận `itemCount` từ tham số hoặc logic nghiệp vụ. In report rồi kiểm tra `REQUEST_ID.isBound() == false`.

### Bài tập 2 — Hai giá trị, một kết quả

Tạo `ScopedValue<String> USER` và `ScopedValue<java.util.Locale> LOCALE`; sử dụng `ScopedValue.where(USER, "An").where(LOCALE, Locale.forLanguageTag("vi-VN")).call(...)` để trả về chuỗi `"An/vi-VN"`. Đảm bảo cả hai binding đều đã khôi phục khi return.

### Bài tập 3 — Ngoại lệ kiểm tra

Tạo `ScopedValue.CallableOp<Integer, java.io.IOException>`. Nếu dữ liệu đã bind không hợp lệ, ném `IOException`; nếu hợp lệ, trả kết quả `Integer`. Xác nhận phương thức gọi phải khai báo `throws IOException` hoặc xử lý bằng `catch`.

### Bài tập 4 — So sánh với `ThreadLocal`

Viết lại một tiện ích hiện đang dùng `ThreadLocal<String>` để mang request ID qua ba lớp hàm. Đánh giá: ai được phép gán giá trị mới, điểm khôi phục, hành vi khi có exception, khả năng lộ ngữ cảnh khi sử dụng thread pool, và lựa chọn API ổn định theo JDK.

**Đáp án định hướng:** `call` trả về trực tiếp kết quả operation; `CallableOp<R, X>` giữ kiểu checked exception; `Carrier` không bị mutate khi gọi `where`; rebinding tạo một dynamic scope mới và tự rollback về binding trước đó; `call` không tự tạo thread.

## 14. Chạy theo phiên bản và nguồn tham khảo chính thức

### JDK 24 (bản preview để đối chiếu)

Với tệp `RequestMessage.java`:

```bash
# Chỉ khi đang dùng JDK 24.
java --version
java --enable-preview --source 24 RequestMessage.java

# Hoặc biên dịch trước rồi chạy bằng JDK 24.
javac --enable-preview --release 24 RequestMessage.java
java --enable-preview RequestMessage
```

### JDK 25 trở lên (API chuẩn)

```bash
java --version
java RequestMessage.java

# Hoặc:
javac RequestMessage.java
java RequestMessage
```

**Lưu ý:** lệnh `--enable-preview --release 24` chỉ phù hợp khi compiler là JDK 24, vì Java chỉ hỗ trợ kích hoạt preview tương ứng với **bản compiler hiện tại**. Trên JDK 25+, `ScopedValue`/`Carrier`/`CallableOp` đã là chuẩn nên không cần cờ này.

Tài liệu tham khảo:

- [OpenJDK — JEP 487: Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487): trạng thái tính năng trên JDK 24.
- [Oracle JDK 24 — `ScopedValue`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.html) và [`ScopedValue.Carrier`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.Carrier.html): chữ ký API và quy tắc rollback ở bản preview.
- [Oracle JDK 24 — `ScopedValue.CallableOp`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.CallableOp.html): tham số kiểu kết quả và exception ở preview.
- [OpenJDK — JEP 506: Scoped Values](https://openjdk.org/jeps/506): JDK 25 chuẩn hóa API.
- [Oracle JDK 25 — `ScopedValue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html), [`Carrier`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html), [`CallableOp`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.CallableOp.html): quy tắc chính thức về binding, kiểu kết quả, ngoại lệ và thực thi.
- [Oracle JDK 26 — `ScopedValue.Carrier`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ScopedValue.Carrier.html): xác nhận `call` và `where` vẫn tồn tại trong JDK mới.
- [Oracle JDK 25 — Scoped Values trong Core Libraries Guide](https://docs.oracle.com/en/java/javase/25/core/scoped-values.html): mô hình sử dụng cho các phương thức và tác vụ con có cấu trúc.

**Ghi nhớ:** `ScopedValue.where(KEY,value)` tạo một **Carrier bất biến**; `Carrier.call(CallableOp<R,X>)` bind ngữ cảnh cho thời gian thực thi **đồng bộ**, **trả trực tiếp `R` hoặc truyền ngoại lệ `X`**, rồi tự khôi phục các binding dù thành công hay lỗi. Đây là cơ chế **chuẩn từ Java 25**, thích hợp cho dữ liệu ngữ cảnh chỉ đọc có vòng đời rõ ràng.
