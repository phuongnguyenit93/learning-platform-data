# Tạo khóa bằng `ScopedValue.newInstance()`

`ScopedValue<T>` là API trong `java.lang` để truyền một giá trị đến các phương thức được gọi trực tiếp hoặc gián tiếp mà không phải thêm tham số vào từng phương thức trung gian. Để sử dụng, trước tiên ta tạo một **key có kiểu** bằng `ScopedValue.newInstance()`, sau đó bind key với một giá trị trong một phạm vi thực thi bằng `ScopedValue.where(key, value).run(...)` hoặc `.call(...)`.

Key thường được khai báo một lần trong trường `private static final`. Mỗi yêu cầu hoặc tác vụ sẽ bind một giá trị khác nhau vào cùng key. Key không phải vùng chứa mutable như `ThreadLocal`; nó là quyền truy cập vào giá trị đang được bind trong dynamic scope hiện tại.

## 1. Trạng thái tính năng trong các phiên bản Java

Scoped Values trải qua các giai đoạn sau:

| Phiên bản | JEP | Trạng thái |
| --- | --- | --- |
| JDK 20 | JEP 429 | Incubator API |
| JDK 21 | JEP 446 | Preview lần đầu |
| JDK 22 | JEP 464 | Preview lần hai |
| JDK 23 | JEP 481 | Preview lần ba |
| JDK 24 | JEP 487 | Preview lần thứ tư |
| **JDK 25** | **JEP 506** | **API ổn định** |

Scoped Values đã ổn định từ **JDK 25** và tiếp tục có trong JDK 26, JDK 27. Khi dùng JDK 25 trở lên, không cần `--enable-preview` để gọi `ScopedValue.newInstance()`, `ScopedValue.where(...)`, `Carrier.run(...)` hoặc `Carrier.call(...)`.

Các ví dụ preview cũ có thể dùng cách gọi API khác, chẳng hạn `ScopedValue.runWhere(...)` hoặc `ScopedValue.callWhere(...)`. Hai cách gọi này không thuộc API ổn định hiện hành. API hiện tại sử dụng dạng fluent trên Carrier:

```java
ScopedValue.where(KEY, value).run(() -> doWork());
```

Hãy dùng API trong Javadoc của JDK mục tiêu. Đừng sao chép nguyên ví dụ từ bản preview cũ nếu ví dụ đó dùng các phương thức đã bị loại khỏi API trước khi tính năng được chuẩn hóa.

## 2. `ScopedValue.newInstance()` tạo ra điều gì?

Khai báo phương thức trong API:

```java
public static <T> ScopedValue<T> newInstance()
```

Phương thức tạo một đối tượng `ScopedValue<T>` mới, ban đầu **chưa được bind trên bất kỳ thread nào**. Tham số kiểu `T` cho biết kiểu dữ liệu mà key sẽ đại diện. Kiểu này được kiểm tra tại thời điểm biên dịch, giúp mã đọc giá trị không cần ép kiểu thủ công.

Ví dụ tạo key cho thông tin yêu cầu:

```java
record RequestContext(String requestId, String tenantId) { }

final class RequestContextKeys {
    private static final ScopedValue<RequestContext> REQUEST_CONTEXT =
        ScopedValue.newInstance();
}
```

Trong khai báo trên:

- `ScopedValue<RequestContext>` quy định key gắn với giá trị kiểu `RequestContext`.
- `newInstance()` tạo một key mới và chưa có giá trị.
- `static` tạo một key dùng chung trong phạm vi class, thay vì tạo key cho từng request.
- `final` bảo đảm biến tham chiếu luôn trỏ đến cùng key.
- `private` giới hạn code nào có thể truy cập key trực tiếp.

Java suy luận `T` từ kiểu ở vế trái. Nếu không có ngữ cảnh để suy luận, có thể ghi rõ kiểu:

```java
ScopedValue<RequestContext> contextKey =
    ScopedValue.<RequestContext>newInstance();
```

Mỗi lần gọi `newInstance()` tạo một key khác nhau. Hai key có cùng tham số kiểu `String` vẫn là hai key riêng biệt:

```java
private static final ScopedValue<String> USER_ID = ScopedValue.newInstance();
private static final ScopedValue<String> TENANT_ID = ScopedValue.newInstance();
```

`USER_ID` và `TENANT_ID` cùng lưu giá trị kiểu `String`, nhưng binding của chúng độc lập. Đừng gọi `newInstance()` mỗi lần xử lý request nếu các phương thức được gọi cần cùng truy cập một key; hãy tạo key ổn định một lần và chỉ thay đổi giá trị được bind theo từng scope.

## 3. Key là một capability

Đối tượng `ScopedValue` vừa là key trong mapping, vừa là capability để đọc giá trị được bind. Code phải có quyền truy cập tham chiếu key mới gọi được `get()` trên key đó. Vì vậy, quyền truy cập Java thông thường như `private`, package-private, `protected` và `public` cũng là một phần của thiết kế bảo mật.

Mẫu khai báo thường dùng:

```java
record RequestContext(String requestId, String tenantId) { }

final class RequestContextAccess {
    private static final ScopedValue<RequestContext> CURRENT =
        ScopedValue.newInstance();

    static RequestContext current() {
        return CURRENT.get();
    }

    static void with(RequestContext context, Runnable action) {
        ScopedValue.where(CURRENT, context).run(action);
    }
}
```

Chỉ class và các code được class cho phép mới đọc được key trực tiếp. Nếu công khai key ra ngoài, bất kỳ code nào giữ tham chiếu đều có thể đọc giá trị trong scope tương ứng. Nếu cần chia sẻ dữ liệu có kiểm soát, hãy cung cấp phương thức truy cập có chủ đích thay vì công khai key rộng rãi.

## 4. Bind key bằng `ScopedValue.where(...)`

`newInstance()` chỉ tạo key. Để gắn key với một giá trị, dùng:

```java
ScopedValue.where(KEY, value).run(operation);
```

`ScopedValue.where(key, value)` tạo một `ScopedValue.Carrier` chứa mapping giữa key và value. `run(Runnable)` thực thi operation với mapping đó được bind cho thread hiện tại. Trong thời gian operation chạy, phương thức có quyền truy cập key có thể gọi `KEY.get()` để đọc giá trị.

Ví dụ hoàn chỉnh:

```java
public class RequestContextDemo {

    private record RequestContext(String requestId, String tenantId) { }

    private static final ScopedValue<RequestContext> CURRENT =
        ScopedValue.newInstance();

    private static void processRequest() {
        RequestContext context = CURRENT.get();
        System.out.println("Request: " + context.requestId());
        auditTenant();
    }

    private static void auditTenant() {
        // Phương thức này không cần nhận RequestContext làm tham số.
        System.out.println("Tenant: " + CURRENT.get().tenantId());
    }

    public static void main(String[] args) {
        var context = new RequestContext("req-42", "acme");

        ScopedValue.where(CURRENT, context).run(RequestContextDemo::processRequest);
    }
}
```

`processRequest()` gọi `auditTenant()`, nhưng không cần truyền `RequestContext` qua từng chữ ký phương thức. Cả hai phương thức đều có thể đọc cùng binding vì chúng chạy trong dynamic scope do `run(...)` thiết lập.

## 5. Phạm vi binding tự kết thúc

Binding tồn tại trong thời gian operation truyền cho `run(...)` hoặc `call(...)` thực thi. Khi operation kết thúc bình thường hoặc ném exception, binding được gỡ; nếu key đã có binding bên ngoài thì giá trị trước đó được khôi phục.

```java
// Đặt trong một phương thức của RequestContextDemo ở ví dụ trước.
// nơi CURRENT và RequestContext đã được khai báo.
var outerContext = new RequestContext("req-outer", "acme");
var innerContext = new RequestContext("req-inner", "beta");

ScopedValue.where(CURRENT, outerContext).run(() -> {
    System.out.println(CURRENT.get().requestId()); // outerContext

    ScopedValue.where(CURRENT, innerContext).run(() -> {
        System.out.println(CURRENT.get().requestId()); // innerContext
    });

    System.out.println(CURRENT.get().requestId()); // outerContext được khôi phục
});
```

Việc bind lại cùng key trong scope lồng nhau gọi là *rebinding*. Khi scope bên trong kết thúc, binding bên ngoài tự xuất hiện trở lại. Không cần tự gọi `remove()` hoặc khôi phục thủ công như với `ThreadLocal`.

Phạm vi này cũng được đóng khi operation ném exception. `run(...)` và `call(...)` truyền exception của operation ra phía gọi sau khi binding được khôi phục.

## 6. Đọc giá trị bằng `get()`, `isBound()` và các phương thức dự phòng

Sau khi key được tạo, có thể đọc binding hiện tại bằng các phương thức sau:

| Phương thức | Hành vi |
| --- | --- |
| `get()` | Trả về giá trị đang bind trên thread hiện tại; ném `NoSuchElementException` nếu key chưa được bind |
| `isBound()` | Trả về `true` nếu key đang có binding trên thread hiện tại |
| `orElse(other)` | Trả về giá trị đã bind, nếu chưa bind thì trả về `other` |
| `orElseThrow(exceptionSupplier)` | Trả về giá trị đã bind, nếu chưa bind thì ném exception do supplier tạo |

Ví dụ kiểm tra binding tùy chọn:

```java
// Trong RequestContextDemo ở ví dụ trên:
if (CURRENT.isBound()) {
    System.out.println(CURRENT.get().requestId());
} else {
    System.out.println("No request context");
}
```

Nếu ngữ cảnh là bắt buộc, `get()` trực tiếp giúp phát hiện lỗi gọi code ngoài scope. Nếu có giá trị mặc định hợp lý, có thể dùng `orElse(...)`:

```java
final class CorrelationContext {
    private static final ScopedValue<String> CORRELATION_ID =
        ScopedValue.newInstance();

    static String current() {
        return CORRELATION_ID.orElse("system-operation");
    }
}
```

`where(key, value)` cho phép bind `null`. Trong trường hợp đó, `isBound()` vẫn trả về `true`, còn `get()` trả về `null`. Vì thế, `isBound()` giúp phân biệt trạng thái chưa bind với trạng thái đã bind một giá trị `null`. Trong thiết kế ứng dụng, nên ưu tiên giá trị context không null để tránh nhập nhằng giữa thiếu dữ liệu và dữ liệu rỗng.

## 7. Dùng `call(...)` khi operation trả về kết quả

`run(...)` phù hợp với `Runnable`, tức operation không trả về giá trị. Nếu cần trả kết quả, dùng `call(...)` trên Carrier:

```java
// Đặt trong một phương thức của RequestContextDemo ở ví dụ trên:
String tenant = ScopedValue.where(CURRENT,
        new RequestContext("req-42", "acme"))
    .call(() -> CURRENT.get().tenantId());
```

`call(...)` nhận `ScopedValue.CallableOp`, là functional interface cho operation có kết quả và có thể ném exception. Kiểu trả về được suy luận từ biểu thức lambda. Binding vẫn chỉ tồn tại trong lúc operation chạy và được khôi phục khi operation kết thúc.

## 8. Bind nhiều key bằng `Carrier`

Một operation có thể cần nhiều thông tin, chẳng hạn request context và locale. Có thể tạo nhiều key riêng và nối các mapping bằng `where(...)`:

```java
import java.util.Locale;

record RequestContext(String requestId, String tenantId) { }

final class ResponseRenderer {
    private static final ScopedValue<RequestContext> CURRENT_REQUEST =
        ScopedValue.newInstance();
    private static final ScopedValue<Locale> CURRENT_LOCALE =
        ScopedValue.newInstance();

    static void render(RequestContext requestContext) {
        var bindings = ScopedValue.where(CURRENT_REQUEST, requestContext)
            .where(CURRENT_LOCALE, Locale.forLanguageTag("vi-VN"));

        bindings.run(ResponseRenderer::renderResponse);
    }

    private static void renderResponse() {
        System.out.println(CURRENT_REQUEST.get().tenantId());
        System.out.println(CURRENT_LOCALE.get());
    }
}
```

`ScopedValue.Carrier` là immutable và thread-safe. Gọi `where(...)` trên một Carrier trả về Carrier mới với mapping bổ sung hoặc thay mapping của key đã có; Carrier ban đầu không bị thay đổi. Có thể dùng Carrier để gom các binding rồi thực thi operation bằng `run(...)` hoặc `call(...)`.

Nếu phải truyền nhiều giá trị có liên quan, hãy cân nhắc gom chúng vào một `record` như `RequestContext` rồi bind một key duy nhất. Cách này làm context rõ nghĩa và giảm số scoped value đang hoạt động.

## 9. ScopedValue và ThreadLocal khác nhau thế nào?

`ScopedValue` phù hợp khi cần truyền một giá trị theo một chiều từ caller đến các callee trong một phạm vi thực thi. `ThreadLocal` phù hợp hơn với trạng thái gắn với thread cần được cập nhật trong suốt vòng đời của thread.

| Tiêu chí | `ScopedValue` | `ThreadLocal` |
| --- | --- | --- |
| Cách gán | Bind qua `where(...).run(...)` hoặc `.call(...)` | `set(...)` trên thread hiện tại |
| Thời gian sống | Giới hạn bởi dynamic scope | Có thể tồn tại đến khi gọi `remove()` hoặc thread kết thúc |
| Thay đổi từ callee | Callee chỉ đọc binding qua key | Callee có thể thay đổi giá trị bằng `set(...)` |
| Lồng scope | Rebinding tự khôi phục giá trị trước | Phải tự quản lý khôi phục hoặc xóa |
| Mục tiêu | Truyền context một chiều, có giới hạn thời gian | Trạng thái có thể thay đổi theo thread |

Với context request, principal xác thực, correlation ID hoặc locale cần được đọc xuyên qua nhiều tầng gọi, `ScopedValue` thường là lựa chọn phù hợp hơn `ThreadLocal`. Không nên chuyển mọi `ThreadLocal` sang `ScopedValue` một cách máy móc nếu logic thật sự cần thay đổi trạng thái theo thread.

## 10. Chia sẻ qua thread con và tính bất biến của value

Binding được xác định theo thread. Scoped Values hỗ trợ kế thừa binding trong các cấu trúc đồng thời có phạm vi rõ ràng, nơi thread con được tạo và kết thúc trong thời gian scope của thread cha còn tồn tại. Với `StructuredTaskScope`, binding được chụp khi tạo scope và được kế thừa bởi các tác vụ con được fork.

Trong JDK 27, `StructuredTaskScope` vẫn là API preview riêng. Điều đó không làm `ScopedValue` trở thành preview: `ScopedValue` đã ổn định từ JDK 25, còn việc dùng Structured Concurrency cần tuân theo trạng thái preview của chính API đó và cấu hình JDK tương ứng.

Khi value được chia sẻ giữa các thread, hãy dùng object immutable hoặc bảo đảm mọi truy cập mutable được đồng bộ đúng cách. `ScopedValue` giới hạn thời gian và phạm vi binding của tham chiếu; nó **không tự làm object được bind trở thành immutable**.

## 11. Các lỗi thường gặp khi tạo và sử dụng key

- **Tạo key ở mỗi lần gọi:** các lần `newInstance()` tạo các key khác nhau. Code đọc phải giữ đúng cùng key đã được bind; hãy tạo key ổn định trong trường `static final`.
- **Nghĩ `newInstance()` đồng thời gán giá trị:** phương thức chỉ tạo key chưa bind. Giá trị được cung cấp bằng `ScopedValue.where(key, value)`.
- **Gọi `get()` ngoài scope:** nếu key chưa bind trên thread hiện tại, `get()` ném `NoSuchElementException`. Dùng `isBound()`, `orElse()` hoặc `orElseThrow()` khi cần xử lý trường hợp chưa bind.
- **Công khai key không cần thiết:** bất kỳ code nào giữ key đều có thể đọc binding. Giới hạn quyền truy cập bằng `private` hoặc phạm vi phù hợp.
- **Dùng object mutable mà không đồng bộ:** binding không bảo vệ nội dung object. Ưu tiên record và object immutable cho context.
- **Dùng `ScopedValue` như một biến toàn cục có thể thay đổi:** giá trị chỉ tồn tại trong dynamic scope; callee không thể cập nhật binding bằng `set()`.
- **Dùng API từ preview cũ:** dùng cú pháp fluent hiện hành `ScopedValue.where(key, value).run(...)` hoặc `.call(...)`.
- **Tạo quá nhiều key đang hoạt động:** Scoped Values được thiết kế để dùng với số lượng tương đối nhỏ. Gom nhiều trường liên quan vào một context record khi phù hợp.

## 12. Cấu hình và tương thích

`ScopedValue` nằm trong module `java.base` và package `java.lang`, nên không cần thêm dependency hoặc câu lệnh `import` để sử dụng trong Java thông thường.

Ví dụ biên dịch với API ổn định:

```bash
javac --release 25 -d out RequestContextDemo.java
java -cp out RequestContextDemo
```

Có thể dùng JDK 25, JDK 26 hoặc JDK 27. Không bật `--enable-preview` cho `ScopedValue` khi dùng các API ổn định này. Nếu kết hợp với một API preview khác như Structured Concurrency, hãy bật preview chỉ vì API đó và dùng đúng JDK tương ứng.

## 13. Quy trình thiết kế một ScopedValue key

1. Xác định loại context cần truyền và khai báo kiểu `T` cụ thể.
2. Tạo key một lần bằng `ScopedValue.newInstance()`; thường dùng `private static final`.
3. Giữ quyền truy cập key trong phạm vi nhỏ nhất phù hợp với kiến trúc.
4. Tại điểm bắt đầu request hoặc tác vụ, tạo binding bằng `ScopedValue.where(key, value)`.
5. Chọn `run(...)` cho operation không trả kết quả hoặc `call(...)` cho operation có kết quả.
6. Trong các callee, dùng `get()` hoặc API dự phòng phù hợp để đọc context.
7. Ưu tiên value immutable; nếu cần nhiều trường liên quan, gom chúng vào một record.
8. Chỉ dùng kế thừa binding qua StructuredTaskScope khi chấp nhận trạng thái preview riêng của Structured Concurrency trong JDK mục tiêu.

`ScopedValue.newInstance()` tạo một key có kiểu và chưa bind. Khi key được giữ ổn định, quyền truy cập được giới hạn hợp lý và giá trị được bind qua `where(...).run(...)` hoặc `.call(...)`, các phương thức sâu trong call chain có thể đọc context mà không cần truyền thêm tham số. Binding tự kết thúc theo scope, giúp vòng đời dữ liệu rõ ràng và dễ kiểm soát hơn.

## Tài liệu tham khảo

- [ScopedValue — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html) — `newInstance`, `get`, `isBound`, `where`, binding per-thread, rebinding và quyền truy cập key.
- [ScopedValue.Carrier — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html) — mapping immutable, `where`, `run` và `call`.
- [JEP 506: Scoped Values](https://openjdk.org/jeps/506) — đưa Scoped Values thành API ổn định trong JDK 25.
- [JDK 25 Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) — xác nhận Scoped Values là tính năng thư viện của JDK 25.
- [JEP 487: Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487) — trạng thái preview trước khi API được ổn định.
