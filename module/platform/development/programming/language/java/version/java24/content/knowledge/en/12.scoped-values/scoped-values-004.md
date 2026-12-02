# Đọc binding bằng `get`, `isBound`, `orElse` và `orElseThrow`

> **Cập nhật ngày 29/11/2026.** `ScopedValue<T>` xuất hiện trong **Java 24** dưới dạng **preview lần bốn** ([JEP 487](https://openjdk.org/jeps/487)). Từ **Java 25 (JEP 506)**, Scoped Values đã trở thành **API chính thức**, và vẫn có trong **JDK 26–27**. Bài này sử dụng cú pháp ổn định trên **JDK 25 LTS trở lên**, **không** cần `--enable-preview`. Các cú pháp preview đời cũ chỉ được nhắc để nhận diện mã cần nâng cấp; không nên chọn Java 24 không LTS làm nền tảng cho dự án mới nếu không có ràng buộc đặc biệt.

## 1. Bối cảnh: binding là gì và vì sao cần đọc đúng cách?

Giả sử ứng dụng xử lý một request qua nhiều tầng: controller → service → repository → logger. Một giá trị như **request ID**, **tenant ID** hoặc ngữ cảnh quan sát cần được truyền xuống các phương thức nằm sâu trong call stack. Có thể truyền qua tham số tường minh, nhưng đôi khi làm như vậy khiến những phương thức trung gian nhận dữ liệu mà chính chúng không cần sử dụng.

`ScopedValue` giúp truyền **ngữ cảnh đọc một chiều** tới những phương thức được gọi trong một **phạm vi động** (*dynamic scope*), không cần gắn thêm tham số cho mọi tầng trung gian.

```text
Request handler
  └─ ScopedValue.where(REQUEST_ID, "req-42").run(...)
       ├─ service()
       │    └─ audit() ──► REQUEST_ID.get() == "req-42"
       └─ repository()
            └─ log() ────► REQUEST_ID.get() == "req-42"
  └─ sau run(...): REQUEST_ID trở lại unbound
```

**Phân biệt hai khái niệm:**

- **`ScopedValue<T>` là khóa** (*key*) để tra cứu; tạo bằng `ScopedValue.newInstance()`. Khóa thường được giữ trong một field `private static final`.
- **Binding** là ánh xạ **khóa → giá trị** trong một khoảng thực thi và đối với **thread hiện tại**. Nó được thiết lập khi thực thi `ScopedValue.where(key, value).run(...)` hoặc `.call(...)`, không phải bằng cách đặt lại nội dung của khóa.

Các phương thức `get()`, `isBound()`, `orElse(T)` và `orElseThrow(Supplier)` đều **đọc binding hiện hành** của chính khóa đó trong thread đang chạy. Chúng **không** tạo binding mới, không chờ tác vụ khác, không đọc toàn cục từ một bảng dữ liệu dùng chung.

### Mục tiêu học tập

Sau bài này, bạn sẽ:

1. Chọn đúng giữa **`get`**, **`isBound`**, **`orElse`** và **`orElseThrow`** theo hợp đồng nghiệp vụ.
2. Phân biệt **unbound**, **bound tới giá trị thường**, **bound tới `null`**.
3. Dùng `where(...).run/call` để tạo binding, hiểu **rebind** lồng nhau và tự khôi phục khi thoát scope, kể cả khi có exception.
4. Thiết kế ngữ cảnh request theo hướng ít mutable state, có ranh giới truy cập và kiểm thử rõ ràng.
5. Phân biệt **Scoped Values đã chính thức từ Java 25** với **Structured Concurrency vẫn preview trong JDK 27** khi trao đổi binding giữa các thread.

## 2. Bảng API: bốn cách đọc binding

Các chữ ký sau thuộc `java.lang.ScopedValue<T>` trong [Java SE 25 Javadoc](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html), và tiếp tục có trong [JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html).

| Phương thức | Nếu **bound** | Nếu **unbound** | Dùng khi |
|---|---|---|---|
| `T get()` | Trả về giá trị hiện hành. | Ném **`NoSuchElementException`**. | Binding **bắt buộc**; thiếu binding là lỗi lập trình hoặc cấu hình. |
| `boolean isBound()` | `true`, kể cả khi giá trị bound là `null`. | `false`. | Phải biết **có hay không có binding**, không chỉ giá trị. |
| `T orElse(T other)` | Trả về giá trị bound, **không** dùng `other`. | Trả về `other`. | Ngữ cảnh **tùy chọn** có fallback rõ ràng. |
| `<X extends Throwable> T orElseThrow(Supplier<? extends X>) throws X` | Trả về giá trị bound, **không gọi supplier**. | Gọi supplier để tạo và ném exception loại `X`. | Cần một **loại exception có ý nghĩa nghiệp vụ** khi thiếu binding. |

Ví dụ:

```java
private static final ScopedValue<String> TRACE_ID = ScopedValue.newInstance();

String id = TRACE_ID.get(); // yêu cầu bound; nếu unbound thì NoSuchElementException
boolean available = TRACE_ID.isBound();
String label = TRACE_ID.orElse("no-trace");
String required = TRACE_ID.orElseThrow(
        () -> new IllegalStateException("Missing trace ID"));
```

Đây là các **đoạn lệnh độc lập** minh họa chữ ký. Nếu chạy chúng khi `TRACE_ID` chưa bound, dòng `get()` sẽ ném exception trước khi đến những dòng sau. Chương trình đầy đủ bên dưới minh họa cách kiểm thử từng nhánh.

### Lưu ý quan trọng: `orElse` không giống `Optional.ofNullable(...).orElse(...)`

**Binding có thể chứa `null`.** Khi `ScopedValue.where(TRACE_ID, (String) null).run(...)` đang thực thi:

| Cách đọc | Kết quả |
|---|---|
| `TRACE_ID.isBound()` | `true` |
| `TRACE_ID.get()` | `null` |
| `TRACE_ID.orElse("fallback")` | **`null`**, không phải `"fallback"` |
| `TRACE_ID.orElseThrow(() -> new IllegalStateException())` | **`null`**, không ném exception |

Điều kiện của fallback là **không có binding**, **không phải “giá trị bằng null”**. Để bảo đảm một giá trị **không null**, hãy kiểm tra rõ và tránh binding `null` ở ranh giới tạo context, ví dụ sử dụng `Objects.requireNonNull(value)` trước `where(...)`.

## 3. Tạo binding trước khi đọc: `newInstance`, `where`, `run` và `call`

Tạo khóa:

```java
private static final ScopedValue<String> REQUEST_ID = ScopedValue.newInstance();
```

Khi vừa tạo, khóa ở trạng thái **unbound đối với mọi thread**. Để bound cho một đoạn xử lý:

```java
ScopedValue.where(REQUEST_ID, "req-42").run(() -> {
    System.out.println(REQUEST_ID.isBound()); // true
    System.out.println(REQUEST_ID.get());     // req-42
});

System.out.println(REQUEST_ID.isBound());     // false (nếu trước đó unbound)
```

`ScopedValue.where(...)` tạo một `ScopedValue.Carrier` biểu diễn ánh xạ khóa → giá trị. Binding chỉ **có hiệu lực khi thực thi** `Carrier.run(Runnable)` hoặc `Carrier.call(CallableOp)`, và ở trong các phương thức gọi sâu hơn từ đó; chỉ tạo một `Carrier` mà chưa `run/call` **không** làm binding hiện hữu.

Hai lựa chọn:

| Cách gọi | Kết quả | Khi dùng |
|---|---|---|
| `ScopedValue.where(KEY, value).run(() -> { ... })` | Thực thi hành động không trả kết quả. | Ghi log, xử lý một request không cần trả trực tiếp từ scope. |
| `ScopedValue.where(KEY, value).call(() -> expression)` | Trả về kết quả do lambda tính, có thể truyền exception hợp lệ. | Tính response/result hoặc gọi code có checked exception. |

```java
String message = ScopedValue.where(REQUEST_ID, "req-42")
        .call(() -> "Đang xử lý " + REQUEST_ID.get());

System.out.println(message); // Đang xử lý req-42
```

Có thể bound **nhiều khóa cùng lúc**, thuận tiện cho request ID và tenant ID:

```java
ScopedValue.where(REQUEST_ID, "req-42")
        .where(TENANT_ID, "tenant-a")
        .run(() -> handleRequest());
```

Mã trên giả định `TENANT_ID` là một `ScopedValue<String>` đã được khai báo và `handleRequest()` là phương thức ứng dụng. Mọi nơi có khả năng truy cập khóa và nằm **trong phạm vi động** có thể đọc giá trị. Sau khi phạm vi kết thúc, các binding cũ được khôi phục.

### Binding không phải biến toàn cục có thể chỉnh sửa tùy ý

- `ScopedValue` **không có phương thức `set` hoặc `remove`** như `ThreadLocal`.
- Code con muốn dùng giá trị khác phải tạo **nested scope** bằng `where(...).run/call` (*rebinding*).
- Khi nested scope thoát, binding bên ngoài xuất hiện trở lại; khi outer scope thoát, khóa trở lại trạng thái trước đó.
- Nếu có exception ném ra khỏi `run/call`, việc khôi phục binding vẫn xảy ra theo cấu trúc scope; không phải viết `finally` để gọi `remove()` cho chính ScopedValue.

## 4. Ví dụ đầy đủ: mọi phương thức đọc, rebind, `null` và cleanup

Tạo tệp **`ScopedReadDemo.java`** (UTF-8):

```java
import java.util.NoSuchElementException;

public final class ScopedReadDemo {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();
    private static final ScopedValue<String> TENANT_ID =
            ScopedValue.newInstance();

    static void show(String label) {
        System.out.println(label + ": bound=" + REQUEST_ID.isBound()
                + ", value=" + REQUEST_ID.orElse("guest"));
    }

    static String requireRequestId() {
        return REQUEST_ID.orElseThrow(
                () -> new IllegalStateException("Missing request ID"));
    }

    static void service() {
        show("service");
        System.out.println("tenant=" + TENANT_ID.orElse("public"));
        System.out.println("required=" + requireRequestId());
    }

    public static void main(String[] args) {
        show("outside");

        try {
            REQUEST_ID.get();
        } catch (NoSuchElementException ex) {
            System.out.println("unbound get -> "
                    + ex.getClass().getSimpleName());
        }

        try {
            requireRequestId();
        } catch (IllegalStateException ex) {
            System.out.println("unbound orElseThrow -> "
                    + ex.getClass().getSimpleName());
        }

        ScopedValue.where(REQUEST_ID, "req-42")
                .where(TENANT_ID, "shop-a")
                .run(() -> {
                    show("outer");
                    service();
                    ScopedValue.where(REQUEST_ID, "req-inner")
                            .run(() -> show("inner"));
                    show("restored outer");
                });

        show("after run");

        ScopedValue.where(REQUEST_ID, (String) null).run(() -> {
            System.out.println("null bound=" + REQUEST_ID.isBound());
            System.out.println("null get=" + REQUEST_ID.get());
            System.out.println("null orElse="
                    + REQUEST_ID.orElse("fallback"));
            System.out.println("null orElseThrow="
                    + REQUEST_ID.orElseThrow(
                            () -> new IllegalStateException("unbound")));
        });

        try {
            ScopedValue.where(REQUEST_ID, "req-failed").run(() -> {
                show("before failure");
                throw new IllegalStateException("simulated");
            });
        } catch (IllegalStateException ex) {
            System.out.println("caught=" + ex.getMessage());
        }

        show("after failure");
    }
}
```

Chạy trên **JDK 25 LTS trở lên** (không cần bật preview):

```bash
java -version
javac -version
javac --release 25 ScopedReadDemo.java
java ScopedReadDemo
```

Kết quả:

```text
outside: bound=false, value=guest
unbound get -> NoSuchElementException
unbound orElseThrow -> IllegalStateException
outer: bound=true, value=req-42
service: bound=true, value=req-42
tenant=shop-a
required=req-42
inner: bound=true, value=req-inner
restored outer: bound=true, value=req-42
after run: bound=false, value=guest
null bound=true
null get=null
null orElse=null
null orElseThrow=null
before failure: bound=true, value=req-failed
caught=simulated
after failure: bound=false, value=guest
```

**Phân tích:** trước `run(...)`, `REQUEST_ID` unbound; trong outer scope, hai khóa cùng bound; trong inner scope, chỉ `REQUEST_ID` được **rebind** và `TENANT_ID` vẫn giữ giá trị cũ; sau inner scope quay lại outer; sau outer scope quay về unbound. Khi bound tới `null`, cả bốn cách đọc tuân thủ quy tắc **có binding nhưng giá trị null**. Trong phần ném exception, binding cũng được khôi phục.

## 5. Chọn phương thức đọc đúng theo hợp đồng sử dụng

Không có một phương thức “tốt nhất cho mọi trường hợp”. Lựa chọn phụ thuộc vào **ngữ cảnh bắt buộc hay tùy chọn**, và muốn báo lỗi như thế nào.

### 5.1. `get()` cho giả định bắt buộc đã được thiết lập

```java
static String currentRequestId() {
    return REQUEST_ID.get();
}
```

Phù hợp khi phương thức được gọi **chỉ bên trong request scope**, thiếu binding chứng tỏ chương trình đã gọi sai hợp đồng. `get()` không cần xử lý fallback hay tạo exception riêng, nhưng nó ném **`NoSuchElementException`**, không phải `IllegalStateException` hay `NullPointerException`, nếu key đang unbound.

**Không** nên viết:

```java
// SAI về cách hiểu: get không bao giờ chờ ai bind ở thread khác.
String id = REQUEST_ID.get(); // bên ngoài where(...).run(...) -> lỗi
```

Nếu một hàm có thể được gọi **ngoài** request scope (ví dụ từ scheduler, CLI hoặc background job), cân nhắc `orElse` hoặc `orElseThrow` để thể hiện chính sách rõ ràng.

### 5.2. `isBound()` để nhận diện trạng thái binding

```java
static void auditIfAvailable() {
    if (REQUEST_ID.isBound()) {
        System.out.println("trace=" + REQUEST_ID.get());
    } else {
        System.out.println("trace=unavailable");
    }
}
```

Kỹ thuật này hợp lý khi **sự tồn tại của binding** là điều cần kiểm tra. Ở cùng thread và khi không thoát/đổi dynamic scope giữa hai phép gọi, `isBound()` cho biết có thể gọi `get()` mà không bị **`NoSuchElementException` vì unbound**. Nhưng giá trị nhận được **vẫn có thể là `null`**. Nếu muốn chuỗi không null, phải áp dụng ràng buộc dữ liệu riêng.

Không dùng `isBound()` như phép “khóa” để đồng bộ nhiều thread hoặc đoán trạng thái toàn cục: mỗi thread có binding hiện hành của riêng nó.

### 5.3. `orElse(other)` cho default đơn giản

```java
static String traceLabel() {
    return REQUEST_ID.orElse("no-trace");
}
```

Hợp lý cho **giá trị tùy chọn** như nhãn log, tùy chọn ngôn ngữ, hoặc request ID có fallback. Khi bound, giá trị bound luôn thắng. Khi unbound, `"no-trace"` được sử dụng.

**Lưu ý về tính eager của đối số:** `orElse(T other)` nhận **giá trị**, không phải `Supplier`. Vì vậy:

```java
String value = REQUEST_ID.orElse(expensiveDefault());
```

`expensiveDefault()` được đánh giá **trước khi** gọi `orElse`, kể cả khi `REQUEST_ID` đang bound. Nếu fallback tốn kém, hãy dùng điều kiện rõ ràng:

```java
String value = REQUEST_ID.isBound()
        ? REQUEST_ID.get()
        : expensiveDefault();
```

Ở đây `expensiveDefault()` là hàm minh họa, cần do ứng dụng định nghĩa. Nếu có thể bound `null`, cách chọn này cũng trả `null` khi bound, đúng với nghĩa của binding.

### 5.4. `orElseThrow(exceptionSupplier)` cho lỗi nghiệp vụ có ý nghĩa

```java
static String requireTenant() {
    return TENANT_ID.orElseThrow(
            () -> new IllegalStateException("Tenant context is missing"));
}
```

Lợi thế là lỗi nêu rõ nguyên nhân: code đã yêu cầu tenant context mà caller chưa thiết lập. `Supplier` chỉ được gọi **khi không có binding**; không nên tính toán đắt đỏ hoặc làm tác động phụ trong supplier nếu chỉ nhằm tạo exception.

Chữ ký generic cho phép trả về **checked exception**:

```java
static String requiredToken() throws java.io.IOException {
    return REQUEST_ID.orElseThrow(
            () -> new java.io.IOException("Missing token binding"));
}
```

Ở đây ví dụ chỉ minh họa **khả năng ném checked exception**, không khuyến nghị đặt token nhạy cảm vào khóa có thể truy cập rộng. Method khai báo `throws IOException` vì khi unbound, supplier tạo một `IOException`. Khi bound, phương thức trả giá trị mà **không gọi supplier**.

| Mong muốn | Lựa chọn nên ưu tiên |
|---|---|
| Binding là điều kiện tiên quyết đã được caller bảo đảm | `get()`; xử lý lỗi lập trình khi unbound |
| Phải phân biệt “được bind tới null” với “không có binding” | `isBound()` và sau đó `get()` khi cần |
| Thiếu binding thì dùng một giá trị mặc định có sẵn | `orElse(defaultValue)` |
| Thiếu binding là lỗi riêng có mô tả rõ | `orElseThrow(() -> new ...Exception(...))` |
| Giá trị có thể bound nhưng không được là null | Kiểm tra ở đầu vào `Objects.requireNonNull(value)` trước `where`, hoặc validate giá trị sau khi đọc |

## 6. Trường hợp thực tế: ngữ cảnh request bất biến

Mô hình tốt cho một ứng dụng dùng nhiều virtual thread là tạo một **record bất biến** chứa các trường liên quan đến cùng request, rồi bind record ấy vào một `ScopedValue`. Việc này vừa gom các trường thành một đơn vị có nghĩa, vừa tránh duy trì nhiều key không cần thiết.

Tạo file **`RequestContextDemo.java`**:

```java
import java.util.Objects;

public final class RequestContextDemo {
    record RequestContext(String requestId, String tenantId) {
        RequestContext {
            Objects.requireNonNull(requestId, "requestId");
            Objects.requireNonNull(tenantId, "tenantId");
            if (requestId.isBlank() || tenantId.isBlank()) {
                throw new IllegalArgumentException("Context must not be blank");
            }
        }
    }

    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    static String persistOrder(String orderCode) {
        RequestContext ctx = CONTEXT.orElseThrow(
                () -> new IllegalStateException("No request context"));
        return "[" + ctx.tenantId() + "] order=" + orderCode
                + " trace=" + ctx.requestId();
    }

    static void handle(String requestId, String tenantId, String orderCode) {
        var ctx = new RequestContext(requestId, tenantId);
        ScopedValue.where(CONTEXT, ctx).run(() -> {
            System.out.println(persistOrder(orderCode));
        });
    }

    public static void main(String[] args) {
        handle("req-100", "shop-a", "A01");
        System.out.println("context still bound=" + CONTEXT.isBound());
    }
}
```

Chạy:

```bash
javac --release 25 RequestContextDemo.java
java RequestContextDemo
```

Kết quả:

```text
[shop-a] order=A01 trace=req-100
context still bound=false
```

Điểm thiết kế cần bảo toàn:

- **Tạo context ở ranh giới tin cậy** sau khi đã kiểm tra request và nhận diện tenant. Binding không thay thế **xác thực/ủy quyền**: một giá trị lấy từ header do người dùng cung cấp không tự trở thành danh tính đáng tin.
- **Khóa là `private static final`:** chỉ code có quyền tham chiếu tới khóa mới đọc được binding. Đừng công khai khóa cho thư viện không có nhu cầu.
- **Giá trị được bind là bất biến:** record chứa `String` và không có bộ dữ liệu mutable nội bộ. Nếu record chứa `Map` hoặc `List`, nên tạo bản sao bất biến thay vì nghĩ rằng field `final` tự làm nội dung bên trong bất biến.
- **Không ghi bí mật vào log:** request ID là ví dụ về dữ liệu quan sát; nếu context chứa token, mật khẩu hoặc thông tin định danh nhạy cảm, phải áp dụng chính sách bảo mật dữ liệu phù hợp.
- **Không giữ context quá scope:** đừng trả về một callback sẽ chạy sau khi `run(...)` kết thúc rồi kỳ vọng callback vẫn đọc được binding của request cũ.

## 7. Per-thread binding: có tự truyền sang virtual thread khác không?

`ScopedValue` **đọc binding của thread hiện hành**, không phải một giá trị global. Binding của thread A không mặc nhiên có hiệu lực ở thread B chỉ vì cả hai cùng có reference tới khóa.

Ví dụ hai thread tự lập có thể bind **cùng một khóa** với hai giá trị khác nhau và không ảnh hưởng lẫn nhau:

```java
private static final ScopedValue<String> REGION =
        ScopedValue.newInstance();

// Thread A
ScopedValue.where(REGION, "hcm").run(() -> process());

// Thread B (trong một tác vụ độc lập khác)
ScopedValue.where(REGION, "hn").run(() -> process());
```

`process()` là hàm ứng dụng đọc `REGION.get()`; hai đoạn mã chỉ là **ví dụ khái niệm**, không phải một file Java chạy độc lập. Trong mỗi thread, giá trị được lấy theo binding trong chính dynamic scope của nó.

### Không kỳ vọng kế thừa tự động ở thread bất kỳ

Không nên giả định:

```java
ScopedValue.where(REGION, "hcm").run(() -> {
    Thread.ofVirtual().start(() -> {
        // Không được giả định REGION.get() == "hcm".
        // Một virtual thread tạo theo cách này không nhận binding tự động.
    });
});
```

**Virtual threads là API chính thức từ Java 21**, nhưng việc tự tạo một virtual thread bằng `Thread.ofVirtual().start(...)` hoặc gửi việc vào `ExecutorService` **không tự truyền** mọi ScopedValue binding từ thread gửi sang thread nhận. Nếu cần dữ liệu đó ở thread khác mà không dựa vào preview API, hãy **truyền dữ liệu tường minh** cho tác vụ, rồi bind lại bên trong tác vụ khi phù hợp.

### Kế thừa binding qua Structured Concurrency

`StructuredTaskScope` hỗ trợ **kế thừa ScopedValue binding** có cấu trúc: khi mở scope, binding hiện tại của owner được ghi nhận; các subtask được `fork` trong scope kế thừa các binding ấy. Các thread con phải kết thúc trước khi cha rời khỏi scope hoàn chỉnh, vì vậy không có chuyện binding cha biến mất khi subtask còn phụ thuộc vào nó.

Tuy nhiên, cần phân biệt **hai mức độ ổn định**:

| Khả năng | Trạng thái tại ngày 29/11/2026 | Cách áp dụng |
|---|---|---|
| `ScopedValue`, `where`, `get`, `isBound`, `orElse`, `orElseThrow` | **Chính thức từ Java 25**; còn áp dụng trên JDK 27. | Code chính của bài chạy với `javac --release 25`, không cần preview. |
| Virtual threads (`Thread.ofVirtual`, executor cho virtual threads) | **Chính thức từ Java 21**. | Dùng ổn định; phải tự xác định cách truyền ngữ cảnh giữa các task. |
| `StructuredTaskScope` | **Vẫn là preview trên JDK 27**, JEP 533; chữ ký API đã thay đổi qua nhiều JDK. | Chỉ dùng khi chấp nhận `--enable-preview` và kiểm thử trên đúng phiên bản JDK. |

Không đưa một ví dụ `StructuredTaskScope` preview vào chương trình chạy `--release 25` không preview trong bài này. Nếu ứng dụng dùng Structured Concurrency, hãy xem Javadoc **đúng JDK đang biên dịch**, đồng thời bảo đảm giá trị chia sẻ **bất biến hoặc có đồng bộ phù hợp**. Kế thừa reference tới object **không làm object trở thành thread-safe**.

## 8. So sánh `ScopedValue` với `ThreadLocal` và truyền tham số

Không cần chuyển mọi chương trình dùng tham số hoặc `ThreadLocal` sang `ScopedValue`. Mục tiêu là chọn mô hình có **vòng đời, quyền truy cập và khả năng thay đổi trạng thái** phù hợp nhất.

| Khía cạnh | Truyền tham số tường minh | `ScopedValue` | `ThreadLocal` |
|---|---|---|---|
| Cách đọc | Qua tham số của phương thức. | Dùng khóa `get`, `orElse`, ... trong dynamic scope. | `ThreadLocal.get()` theo thread. |
| Cách đưa giá trị vào | Đưa đối số ở từng lời gọi. | `where(key, value).run/call` tạo binding trong phạm vi. | `set(value)` trên thread hiện tại. |
| Thay đổi trong hàm con | Theo thiết kế object/tham số; không nhất thiết thay tham số caller. | **Không có `set`**; có thể **rebind lồng nhau** cho một dynamic scope hẹp. | Hàm con có reference tới key có thể `set` lại và thay trạng thái thread hiện tại. |
| Dọn dẹp | Theo vòng đời đối tượng/tham số. | Binding tự khôi phục khi thoát `run/call`, kể cả có exception. | Cần quản lý `remove`/`finally` hoặc cleanup đúng thời điểm. |
| Khả năng quan sát | Rõ trong chữ ký, dễ phân tích tĩnh. | Phụ thuộc vào việc có khóa và đang nằm đúng dynamic scope. | Phụ thuộc thread-local state; có thể khó kiểm soát nếu tái sử dụng thread. |
| Kế thừa giữa thread | Chỉ khi chủ động chuyển đối số. | Kế thừa có cấu trúc qua `StructuredTaskScope` (hiện vẫn preview). | `InheritableThreadLocal` có quy tắc riêng nhưng không tương đương structured inheritance. |
| Khi ưu tiên | Dữ liệu nghiệp vụ quan trọng mà API cần thể hiện rõ. | Ngữ cảnh chỉ-đọc truyền qua nhiều tầng, lifecycle có điểm vào/ra rõ. | Cần mutable thread-local state trong trường hợp đã được đánh giá phù hợp. |

`ScopedValue` thường thích hợp cho **one-way transmission** của dữ liệu ngữ cảnh: caller bind → hàm con đọc. Nó không phải sự thay thế tuyệt đối cho **tham số method**, **biến trạng thái**, **transaction manager**, hay **cơ chế phân quyền**. Nếu một hàm cần thay đổi dữ liệu làm cho caller thấy được, hãy sử dụng mô hình trả kết quả, đối tượng có đồng bộ hoặc abstraction khác; đừng gán cho ScopedValue khả năng `set` mà nó không có.

### Vòng đời phải giới hạn ở một request/thao tác

Với server nhiều request, tạo `ScopedValue` key **một lần** nhưng bind **khác nhau cho từng request**:

```text
Key REQUEST_ID (static final)
  ├─ Request A: where(REQUEST_ID, "A").run(...) ──► "A"
  ├─ Request B: where(REQUEST_ID, "B").run(...) ──► "B"
  └─ Ngoài hai run scope                         ──► unbound
```

Không tạo một key mới ở mỗi dòng log rồi mong mọi layer khác biết key đó; `ScopedValue` là **định danh để tra cứu**, và người đọc phải dùng **đúng instance key**. Nhưng cũng không giữ **binding** sống vô thời hạn trong một tác vụ nền: làm như vậy mất đi ưu điểm vòng đời có giới hạn.

## 9. Ma trận kiểm thử bốn phương thức đọc

Những ca sau nên được đưa vào unit test khi viết thư viện hoặc ứng dụng dùng `ScopedValue`:

| Đầu vào / trạng thái ở **thread hiện tại** | `get()` | `isBound()` | `orElse("fallback")` | `orElseThrow(() -> custom)` |
|---|---|---|---|---|
| Không có binding | Ném `NoSuchElementException` | `false` | `"fallback"` | Ném `custom` do supplier tạo |
| Bound `"A"` | `"A"` | `true` | `"A"` | `"A"`; supplier **không chạy** |
| Bound `""` (chuỗi rỗng) | `""` | `true` | `""` | `""` |
| Bound `null` | `null` | **`true`** | **`null`** | **`null`**, không ném |
| Rebind từ `"A"` sang `"B"` trong scope lồng | `"B"` | `true` | `"B"` | `"B"` |
| Sau khi scope `"B"` thoát, outer `"A"` còn mở | `"A"` | `true` | `"A"` | `"A"` |
| Sau khi outer scope thoát và trước đó unbound | Ném `NoSuchElementException` | `false` | `"fallback"` | Ném `custom` |

### Kiểm thử tính lazy của `orElseThrow`

Để bảo đảm supplier không bị gọi khi bound, có thể dùng `AtomicInteger` trong một phép kiểm thử ngắn:

```java
import java.util.concurrent.atomic.AtomicInteger;

static void checkSupplierIsLazy() {
    ScopedValue<String> key = ScopedValue.newInstance();
    AtomicInteger calls = new AtomicInteger();

    ScopedValue.where(key, "ok").run(() -> {
        String value = key.orElseThrow(() -> {
            calls.incrementAndGet();
            return new IllegalStateException("Should not be called");
        });
        if (!"ok".equals(value)) {
            throw new AssertionError("Wrong value");
        }
    });

    if (calls.get() != 0) {
        throw new AssertionError("Supplier ran for a bound key");
    }
}
```

Đây là **phương thức thử nghiệm**, cần đặt vào một class và gọi từ test runner. `AtomicInteger` ở đây chỉ giúp xác minh số lần gọi supplier, **không** phải state cần chia sẻ xuyên thread trong sản phẩm.

### Kiểm thử thoát scope khi có lỗi

```java
ScopedValue<String> key = ScopedValue.newInstance();
try {
    ScopedValue.where(key, "working").run(() -> {
        if (!key.isBound()) throw new AssertionError();
        throw new IllegalArgumentException("bad input");
    });
} catch (IllegalArgumentException expected) {
    // Chỉ xử lý lỗi nghiệp vụ trong ví dụ.
}
if (key.isBound()) throw new AssertionError("Binding leaked");
```

Mẫu này kiểm tra invariant quan trọng: exception **không** để binding treo sau khi `run` kết thúc. Nếu ứng dụng có nhiều scope lồng, kiểm thử thêm việc **khôi phục binding của outer scope**.

### Những sai lầm thường gặp

| Dấu hiệu / suy nghĩ | Vì sao sai? | Cách sửa |
|---|---|---|
| “`get()` trả `null` khi chưa bind.” | `get` ném `NoSuchElementException` nếu unbound. | Dùng `orElse`, `orElseThrow` hoặc kiểm tra `isBound`. |
| “`isBound() == true` nghĩa là có chuỗi khác null.” | Có thể bound tới `null`. | Kiểm tra null riêng hoặc validate trước khi bind. |
| “`orElse("guest")` dùng guest nếu bound tới null.” | Fallback chỉ dùng **khi unbound**. | Xác định ngữ nghĩa null cần thiết, tránh tự động coi null là thiếu binding. |
| “`orElseThrow(...)` luôn chạy supplier.” | Supplier chỉ chạy nếu unbound. | Dùng nó cho exception cần tạo khi thiếu binding; không dựa vào tác dụng phụ của supplier. |
| “`ScopedValue.where(...)` lập tức cập nhật thread.” | `where` tạo carrier; binding có hiệu lực khi `run/call` thực thi. | Bao toàn bộ xử lý cần context trong `run` hoặc `call`. |
| “Giá trị trong `ScopedValue` bất biến tuyệt đối.” | Binding không có `set`, **nhưng object được tham chiếu vẫn có thể mutable**. | Ưu tiên immutable record/data, hoặc đồng bộ nếu thật sự chia sẻ mutable object. |
| “Có thể dùng plain virtual thread để tự kế thừa mọi binding.” | Không có quy tắc kế thừa tự động cho thread bất kỳ. | Truyền context tường minh hoặc dùng `StructuredTaskScope` đúng version nếu chấp nhận preview. |
| “Scoped Values của Java 24 vẫn là preview trên JDK 25+.” | JEP 506 đã chuẩn hóa API từ Java 25. | Dùng API ổn định JDK 25+, không thêm `--enable-preview` chỉ vì Scoped Values. |

## 10. Từ Java 24 preview sang JDK còn được duy trì

| Môi trường | Trạng thái Scoped Values | Cách sử dụng hợp lý hiện nay |
|---|---|---|
| **JDK 24** | **JEP 487 — Fourth Preview** | Chỉ khi cần kiểm thử code lịch sử trên đúng JDK 24; biên dịch với `javac --enable-preview --release 24 ...` và chạy `java --enable-preview ...`. Không coi thiết kế preview là hợp đồng ổn định liên phiên bản. |
| **JDK 25 LTS** | **JEP 506 — Final** | Biên dịch `javac --release 25 ...`, chạy `java ...`. Không cần bật preview cho `ScopedValue`. |
| **JDK 26, 27** | `ScopedValue` tiếp tục là **API chuẩn** | Giữ `--release 25` nếu cần binary/API baseline Java 25; đối chiếu chính sách hỗ trợ và kiểm thử runtime ứng dụng. |
| **JDK 21 LTS** | Chưa có **ScopedValue API chính thức** (chỉ từng có preview đời cũ) | Nếu cam kết Java 21 mà không dùng preview, hãy dùng truyền tham số tường minh hoặc `ThreadLocal` đúng cách; không đưa `ScopedValue` chuẩn Java 25 vào mã build target `--release 21`. |

**Lưu ý khi cập nhật:** các phương thức đọc `get`, `isBound`, `orElse` và `orElseThrow` vẫn có tên và ý nghĩa ổn định trong Javadoc JDK 25–27, nhưng **không thể** dùng `--release 24` để xây dựng bản tương thích với preview JDK 24 từ một chương trình phụ thuộc API final Java 25. Hãy biên dịch và thử trên đúng **runtime tối thiểu** được cam kết.

Đánh giá nâng cấp cũng cần nhìn ngoài `ScopedValue`: nếu ứng dụng kết hợp Structured Concurrency, phần StructuredTaskScope **vẫn preview trên JDK 27** và phải có kế hoạch đổi API/flag riêng. Tính chính thức của **Stream Gatherers** và **Class-File API** từ Java 24, hay cải tiến virtual threads, AOT và mật mã hậu lượng tử, **không** thay đổi ngữ nghĩa đọc một binding của ScopedValue.

## 11. Bài tập tự kiểm tra

1. Cho `ScopedValue<String> key = ScopedValue.newInstance();`, bạn sẽ dùng phương thức nào nếu thiếu binding cần ném `IllegalStateException("Missing tenant")` thay vì `NoSuchElementException`?
2. Trong `ScopedValue.where(key, null).run(...)`, `key.isBound()` có trả `false` không? `key.orElse("fallback")` trả về gì? Giải thích.
3. Viết một hàm `currentLanguage()` trả `"vi"` khi khóa chưa được bound, nhưng trả giá trị đang bound khi có.
4. Dùng `where(key, "outer").run(...)` và một `where(key, "inner").run(...)` lồng nhau để chứng minh `get` luôn trả binding **gần nhất** trong dynamic scope.
5. Thử ném exception trong inner scope rồi kiểm tra binding khi quay lại outer và sau khi outer hoàn thành. Có cần gọi `remove` không?
6. Viết test chứng minh `orElseThrow` **không gọi supplier khi bound** nhưng có gọi khi unbound; chú ý phân biệt lỗi từ supplier với `NoSuchElementException` của `get`.
7. Vì sao một key `private static final ScopedValue<Map<String,Object>>` **không** tự làm nội dung `Map` bất biến hoặc thread-safe?
8. Một ứng dụng tạo virtual thread bằng `Thread.ofVirtual().start(...)` có nên mặc nhiên gọi `key.get()` trong thread đó không? Nếu không, có những cách truyền context nào phù hợp với baseline Java 25 LTS?
9. Khi thư viện vẫn nhắm Java 21 LTS, bạn có thể dùng `ScopedValue` chính thức từ Java 25 bằng cách thêm `--enable-preview` mà không tăng baseline không? Vì sao?

## 12. Tài liệu chính thức

- [Oracle — `ScopedValue` API, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): hợp đồng `get`, `isBound`, `orElse`, `orElseThrow`, binding, rebinding, null và per-thread behavior.
- [Oracle — `ScopedValue` API, Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html): đối chiếu bốn phương thức vẫn áp dụng trên JDK hiện hành.
- [Oracle — `ScopedValue.Carrier`, Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html): cách dùng `run`, `call`, nhiều binding và tính chất scope.
- [Oracle — Scoped Values, Java SE 25 Core Libraries](https://docs.oracle.com/en/java/javase/25/core/scoped-values.html): hướng dẫn tổng quan và đường dẫn tới JEP final.
- [Oracle — Significant Changes in JDK 25](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html): xác nhận Scoped Values trở thành tính năng chính thức theo [JEP 506](https://openjdk.org/jeps/506).
- [Oracle — JDK 24 Preview API List](https://docs.oracle.com/en/java/javase/24/docs/api/preview-list.html): xác nhận JEP 487, Scoped Values **Fourth Preview** trong Java 24.
- [OpenJDK — JEP 487: Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487): nguồn lịch sử cho Java 24, không phải hướng dẫn dùng preview ở JDK mới.
- [Oracle — `StructuredTaskScope`, JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): quy định inheritance của ScopedValue vào subtask; lưu ý đây là API **preview**, không đồng nhất với `ScopedValue` final.
- [OpenJDK — JEP 444: Virtual Threads](https://openjdk.org/jeps/444): phân biệt virtual threads ổn định với structured inheritance còn phụ thuộc Structured Concurrency preview.

**Ghi nhớ:** Bốn cách đọc kiểm tra **binding hiện hành trong thread**, không tra một giá trị toàn cục. `get()` trả giá trị hoặc ném `NoSuchElementException` nếu unbound; `isBound()` chỉ kiểm tra sự tồn tại của binding; `orElse(default)` chỉ fallback khi **unbound**; `orElseThrow(supplier)` chỉ tạo exception khi **unbound**. **Bound tới `null` vẫn là bound.** Từ **JDK 25**, các API này đã chính thức và có thể sử dụng không cần preview; hãy thiết kế scope ngắn, context tin cậy và hạn chế shared mutable data.
