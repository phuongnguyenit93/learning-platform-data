# Kế thừa binding qua StructuredTaskScope và giới hạn truyền giữa thread

> **Module:** `JAVA_VERSION_JAVA24` · **Chương:** Scoped Values.
>
> **Mục tiêu:** hiểu vì sao binding của `ScopedValue` gắn với *phạm vi động* của một thread, khi nào `StructuredTaskScope.fork(...)` cho phép thread con kế thừa binding, vì sao thread độc lập không mặc nhiên kế thừa, và cách sử dụng API đúng trên JDK 24 cũng như các phiên bản mới hơn.

**Điểm cần nhớ:** `ScopedValue` cho phép truyền ngữ cảnh **chỉ đọc theo binding** qua các lời gọi hàm mà không cần thêm một tham số vào mọi chữ ký method. Binding thông thường là **theo thread**, có thời hạn trong lời gọi `ScopedValue.where(KEY, value).run(...)` hoặc `.call(...)`. Một thread mới được tạo qua `StructuredTaskScope.fork(...)` sẽ kế thừa những binding mà scope đã **chụp lúc mở scope**, với điều kiện cấu trúc scope hợp lệ. **Không có quy tắc tự động truyền cùng binding** qua `new Thread(...)`, `Thread.ofVirtual().start(...)`, `ExecutorService.submit(...)` hay một tác vụ bất đồng bộ tùy ý.

## 1. Chọn tài liệu theo đúng bản JDK

| Phiên bản | `ScopedValue` | `StructuredTaskScope` | Hệ quả khi viết mã |
| --- | --- | --- | --- |
| **JDK 24** | **JEP 487 — fourth preview** | **JEP 499 — fourth preview** | Dùng `--enable-preview` khi biên dịch/chạy; tạo scope bằng `new StructuredTaskScope<T>()` |
| **JDK 25** | **JEP 506 — chuẩn** | **JEP 505 — fifth preview** | `ScopedValue` không cần preview; `StructuredTaskScope.open()` vẫn cần preview |
| **JDK 26** | **Chuẩn** | **JEP 525 — sixth preview** | `ScopedValue` ổn định; phải dùng đúng API preview của Structured Concurrency 26 |
| **JDK 27** | **Chuẩn** | **JEP 533 — seventh preview** | `StructuredTaskScope.open()` có API theo bản 27; vẫn cần preview nếu dùng scope |

Bảng phản ánh các JDK **đã phát hành tính đến 29/11/2026**. Việc Structured Concurrency được đề xuất chuẩn hóa trong một bản JDK tương lai không làm API preview JDK 24 trở thành hợp đồng bất biến. Khi nâng JDK, phải đối chiếu **cả hai API** và biên dịch lại mã dùng preview thay vì cố nạp bytecode preview của bản cũ.

Đặc biệt, ví dụ dùng `ScopedValue.runWhere(...)` hoặc `ScopedValue.callWhere(...)` trong bài viết cũ không còn phù hợp: hai tiện ích đó đã bị loại khỏi API từ giai đoạn JDK 24. Cú pháp nên dùng trên JDK 24 và hiện nay là `ScopedValue.where(KEY, value).run(...)` hoặc `.call(...)`.

## 2. Binding là một quan hệ theo thread và phạm vi động

Giả sử một request có `requestId` và `tenantId`. Thay vì truyền hai giá trị qua mọi tầng `controller → service → repository`, ta dùng một khóa ngữ cảnh:

```java
record RequestContext(String requestId, String tenantId) {}

private static final ScopedValue<RequestContext> CONTEXT =
        ScopedValue.newInstance();
```

Trong một method:

```java
RequestContext context = new RequestContext("req-123", "tenant-A");

ScopedValue.where(CONTEXT, context).run(() -> {
    service();
    // Trong luồng gọi service() -> repository(), CONTEXT.get()
    // trả về context nếu không có rebinding ở phạm vi trong.
});
```

Phạm vi của binding là **động**: bắt đầu khi operation chạy trong `run/call`, có hiệu lực xuyên qua các lời gọi method đồng bộ, và kết thúc khi operation trả về hoặc ném ngoại lệ. Sau đó binding được khôi phục về binding trước đó hoặc về trạng thái unbound.

```text
Thread xử lý request
    |
    | CONTEXT chưa được bind
    v
ScopedValue.where(CONTEXT, ctx).call/run(...)
    |
    +-- service() ----------------> CONTEXT.get() == ctx
    |       |
    |       +-- repository() -----> CONTEXT.get() == ctx
    |
    +-- operation hoàn tất hoặc ném exception
    v
CONTEXT lại unbound hoặc trở về binding bên ngoài
```

**Đây không phải field toàn cục lưu giá trị dùng chung.** Đối tượng `ScopedValue` (key) thường là `private static final`, nhưng giá trị được tra theo **binding của thread đang chạy**. Hai request ở hai thread có thể dùng cùng `CONTEXT` mà đọc hai giá trị riêng.

### 2.1. Ví dụ kiểm tra binding, unbound và rebinding

Đoạn code chỉ dùng `ScopedValue` (không dùng `StructuredTaskScope`), do đó chạy với preview trên JDK 24 và dùng trực tiếp từ JDK 25:

```java
public class BindingLifecycle {
    private static final ScopedValue<String> REQUEST =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        System.out.println(REQUEST.isBound()); // false

        ScopedValue.where(REQUEST, "outer").run(() -> {
            System.out.println(REQUEST.get()); // outer

            ScopedValue.where(REQUEST, "inner").run(() -> {
                System.out.println(REQUEST.get()); // inner
            });

            System.out.println(REQUEST.get()); // outer
        });

        System.out.println(REQUEST.isBound()); // false
    }
}
```

Khi unbound, `REQUEST.get()` sẽ ném `NoSuchElementException`. Kiểm tra `isBound()`, dùng `orElse(...)` hoặc thiết kế API bắt buộc có request context thay vì đọc vô điều kiện ở một thread có thể không có binding.

**Không được nhầm rebinding với mutation:** `where` tạo một binding mới trong scope bên trong, **không gán lại key** và không sửa giá trị đang được bind ở scope ngoài. Nếu giá trị là một object mutable thì chính object đó **vẫn có thể bị sửa**; `ScopedValue` không biến object thành immutable.

## 3. Kế thừa qua StructuredTaskScope: điều kiện và cơ chế

Một `StructuredTaskScope` bao bọc các subtask trong một **vòng đời có cấu trúc**:

1. Parent thread tạo một vùng binding bằng `ScopedValue.where(...).call(...)`.
2. **Bên trong vùng binding**, parent mở `StructuredTaskScope`; lúc này scope **chụp** các binding hiện hành.
3. Parent gọi `scope.fork(task)`; thread thực thi subtask **kế thừa** các binding được chụp, nếu binding tại lúc fork phù hợp với khi scope được tạo.
4. Parent gọi `scope.join()` để chờ; xử lý kết quả/thất bại phù hợp API của bản JDK.
5. Parent đóng scope **trước khi ra khỏi** `where(...).call/run(...)`, bảo đảm các subtask kết thúc trước khi binding cha bị tháo.

```text
Parent thread
│
├── where(CONTEXT, ctx).call(...)
│   │  binding của parent = ctx
│   │
│   ├── mở StructuredTaskScope
│   │      chụp binding: CONTEXT -> ctx
│   │
│   ├── fork(child A) ───────> Thread A: CONTEXT.get() == ctx
│   ├── fork(child B) ───────> Thread B: CONTEXT.get() == ctx
│   │
│   ├── join() / lấy kết quả
│   └── close scope (đảm bảo không còn subtask đang chạy)
│
└── kết thúc call(): binding của parent được tháo/khôi phục
```

Đây là **ngoại lệ có kiểm soát** đối với tính chất per-thread của binding: các thread con trong cấu trúc sẽ được cài binding tương ứng, không phải mọi thread được tạo trong lúc parent đang bind đều nhận được nó.

## 4. Ví dụ hoàn chỉnh cho JDK 24: fork kế thừa request context

**Tệp:** `ScopedValueInheritance24.java`. Ví dụ có một context bất biến `record`, hai subtask mặc định chạy bằng virtual threads của scope, và phần parent lấy kết quả sau `join()`.

```java
import java.util.concurrent.StructuredTaskScope;

public class ScopedValueInheritance24 {
    record RequestContext(String requestId, String tenantId) {}

    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    static String loadProfile() {
        RequestContext ctx = CONTEXT.get();
        return "profile@" + ctx.tenantId()
                + " [" + ctx.requestId() + "]";
    }

    static String loadOrders() {
        RequestContext ctx = CONTEXT.get();
        return "orders@" + ctx.tenantId()
                + " [" + ctx.requestId() + "]";
    }

    static String handle(RequestContext request) throws Exception {
        return ScopedValue.where(CONTEXT, request).call(() -> {
            // Scope được tạo trong vùng binding.
            try (var scope = new StructuredTaskScope<String>()) {
                var profile = scope.fork(
                        ScopedValueInheritance24::loadProfile);
                var orders = scope.fork(
                        ScopedValueInheritance24::loadOrders);

                scope.join(); // Chờ các subtask.
                return profile.get() + " | " + orders.get();
            } // close trước khi CONTEXT bị unbind.
        });
    }

    public static void main(String[] args) throws Exception {
        var request = new RequestContext("req-42", "tenant-A");
        System.out.println(handle(request));
        System.out.println("Parent still bound? " + CONTEXT.isBound());
    }
}
```

Kết quả mong đợi:

```text
profile@tenant-A [req-42] | orders@tenant-A [req-42]
Parent still bound? false
```

Biên dịch và chạy **bằng đúng JDK 24**:

```bash
java --version
javac --enable-preview --release 24 ScopedValueInheritance24.java
java --enable-preview ScopedValueInheritance24
```

**Vì sao đúng:**

- Hai subtask thấy `CONTEXT.get()` vì chúng được tạo **bởi `scope.fork`**, không phải vì sử dụng virtual thread nói chung.
- `RequestContext` có các component bất biến là `String`; hai subtask chỉ đọc dữ liệu, không cần một lock để đồng bộ chính context.
- `scope.join()` và `close()` giữ subtask bên trong lifetime của binding.
- `CONTEXT.isBound()` ở parent sau `call` là `false` trong ví dụ này vì trước đó không có binding ngoài.
- Trong ứng dụng thật, kết quả của `Subtask.get()` chỉ nên lấy sau khi scope đã join và subtask thành công; mã minh họa có hai hàm đơn giản không ném lỗi.

**Quan trọng khi nâng cấp:** cú pháp `new StructuredTaskScope<String>()` là API **JDK 24 preview**, không nên được chép nguyên vào source nhắm JDK 25–27. Phần kế thừa binding vẫn còn nhưng API tạo scope, chính sách join và xử lý lỗi thay đổi.

## 5. Thời điểm chụp binding và quy tắc khớp lúc fork

Đặc tả `StructuredTaskScope` quy định **binding được chụp khi scope được mở**, không phải mỗi khi task tự gọi `get()`. Khi parent gọi `fork()`, các binding hiện hành phải **khớp** với binding đã chụp.

| Thao tác | Có hợp lệ để kế thừa ngữ cảnh? | Vì sao |
| --- | --- | --- |
| `where(CTX, a)` → mở scope → `fork` | Có | Scope chụp `CTX = a` |
| `where(CTX, a)` → mở scope → `fork` nhiều lần | Có | Các thread con cùng kế thừa ngữ cảnh đã chụp |
| Mở scope khi `CTX` unbound → sau đó `where(CTX, a)` → `fork` | **Không** | Binding khi fork khác binding lúc mở scope |
| Mở scope trong `CTX = a` → tạm rebind `CTX = b` → gọi `fork` từ parent | **Không** | Binding tại fork không khớp snapshot khi mở scope |
| Subtask kế thừa `a`, tự rebind `b` trong một lời gọi con | Có | Rebinding giới hạn ở phạm vi động của chính subtask |
| Parent kết thúc binding trước khi đóng scope chứa các subtasks | **Sai cấu trúc** | Không bảo toàn vòng đời; runtime phát hiện vi phạm cấu trúc |

Trên các phiên bản Structured Concurrency preview, mismatch ở `fork` có thể dẫn đến `StructureViolationException`; không nên viết code phụ thuộc vào kiểu exception cụ thể nếu định mang sang JDK preview khác mà chưa xem API release đó. Đây là cơ chế phòng ngừa: nó ngăn một subtask tham chiếu đến binding mà owner đã tháo trong khi subtask còn chạy.

### 5.1. Rebinding trong subtask không làm thay đổi parent

Ví dụ riêng bên trong một `ScopedValue.where(KEY, "parent").call(...)` và một `StructuredTaskScope` được mở tại đó:

```java
var child = scope.fork(() -> {
    String inherited = KEY.get(); // "parent"

    String temporary = ScopedValue.where(KEY, "child").call(
            () -> KEY.get());    // "child"

    String restored = KEY.get(); // "parent"
    return inherited + "/" + temporary + "/" + restored;
});
```

Ví dụ chỉ là **một đoạn** trong một scope đã mở (không phải một file biên dịch độc lập). Binding `"child"` chỉ có hiệu lực trong lời gọi `call` của thread con; parent và các sibling subtasks vẫn thấy `"parent"`. Nếu subtask đó mở một scope con mới **trong thời gian đang rebind**, các subtask của scope con có thể kế thừa binding bên trong theo cùng quy tắc.

## 6. Giới hạn truyền qua các thread độc lập

**Một `ScopedValue` được bind trên thread A không tự trở thành bound trên thread B.** Việc tạo thread B bằng virtual thread builder, platform thread builder, `new Thread`, executor, `CompletableFuture` hoặc một callback bất đồng bộ tùy ý không tạo thành mối quan hệ kế thừa `ScopedValue` như `StructuredTaskScope.fork`.

Ví dụ **dùng API chuẩn của JDK 25+** (trên JDK 24 dùng cùng source nhưng bật preview cho `ScopedValue`):

```java
public class NoImplicitInheritance {
    private static final ScopedValue<String> TRACE =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(TRACE, "trace-123").run(() -> {
            System.out.println("Parent: " + TRACE.get());

            Thread child = Thread.ofVirtual().start(() -> {
                System.out.println("Child bound? " + TRACE.isBound());
            });

            try {
                child.join();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new RuntimeException(e);
            }
        });
    }
}
```

Kết quả:

```text
Parent: trace-123
Child bound? false
```

Ví dụ này cần **`Thread.ofVirtual()` từ JDK 21** và `ScopedValue` từ JDK 24 preview/JDK 25 chuẩn. Việc `join()` thread con **không tự bật kế thừa**: nó chỉ đảm bảo đã đợi kết thúc. Điều kiện để inheritance có cấu trúc là cách mở scope và `fork` được API định nghĩa.

### 6.1. `InheritableThreadLocal` không giống `ScopedValue`

`InheritableThreadLocal` là cơ chế khác của Java, có thể sao chép một số giá trị khi tạo thread mới theo quy tắc của nó. Nó **không** làm `ScopedValue` tự kế thừa; không thể đổi tên từ `InheritableThreadLocal` sang `ScopedValue` rồi kỳ vọng propagation y hệt.

Đặc biệt, executor có thể tái sử dụng worker threads, khiến việc dựa vào thread creation để truyền ngữ cảnh trở nên sai hoặc thiếu nhất quán. Với request context, cần thiết kế đường đi của dữ liệu rõ ràng thay vì dựa vào việc task được schedule trên thread nào.

## 7. Nếu buộc phải dùng ExecutorService: truyền context tường minh

Đôi khi API chưa hỗ trợ structured concurrency hoặc callback được quản lý bởi thư viện bên ngoài. Trong trường hợp này, **chụp giá trị context** ở thread hiện tại, sau đó **bind lại bên trong task** trên thread thực thi.

```java
import java.util.concurrent.Executors;

public class ExplicitContextBridge {
    record Context(String traceId) {}

    private static final ScopedValue<Context> CURRENT =
            ScopedValue.newInstance();

    static String work() {
        return "handled " + CURRENT.get().traceId();
    }

    public static void main(String[] args) throws Exception {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            String result = ScopedValue.where(
                    CURRENT, new Context("trace-A")).call(() -> {

                // Chụp VALUE khi parent đang có binding.
                Context captured = CURRENT.get();

                // Rebind trên chính worker thread, không nhờ thread inheritance.
                var future = executor.submit(() ->
                        ScopedValue.where(CURRENT, captured)
                                .call(ExplicitContextBridge::work));

                return future.get();
            });

            System.out.println(result); // handled trace-A
        }
    }
}
```

Code này dùng **Scoped Values chuẩn trên JDK 25+**; với JDK 24 cần `--enable-preview`. Mẫu bridge hữu ích khi tích hợp nhưng **không thay thế** structured concurrency: parent phải quản lý `Future`, cancellation, timeout và việc hoàn tất của task; không thể trông chờ tự động đóng vòng đời cùng dynamic scope.

Để tránh nhầm lẫn, phân biệt hai hành vi:

- **Tự động kế thừa**: `StructuredTaskScope` chụp binding và áp dụng vào subtask do chính nó `fork`.
- **Truyền tường minh**: code đọc `CURRENT.get()` ở parent, giữ một giá trị riêng và tạo một **binding mới** tại bên trong worker.

Không nên dùng bridge để gửi credentials, quyền truy cập hoặc dữ liệu tenant sang một worker không tin cậy chỉ vì thao tác này “tiện”. Context cần được xác thực theo nghiệp vụ và giới hạn key/giá trị được chia sẻ.

## 8. Mẫu API hiện hành trên JDK 25–27: StructuredTaskScope.open()

Từ JDK 25, `ScopedValue` đã chuẩn hóa theo **JEP 506**. Riêng `StructuredTaskScope` tiếp tục preview đến JDK 27 nên ví dụ tương tác với nó **vẫn cần `--enable-preview`**. Trong các bản này, cấu trúc tạo scope đã chuyển sang **`StructuredTaskScope.open()`**, không phải constructor dạng JDK 24.

Ví dụ nhắm **JDK 27** (cũng minh họa dạng API sau JDK 24; cần đối chiếu chi tiết khi dùng JDK 25/26):

```java
import java.util.concurrent.StructuredTaskScope;

public class ScopedInheritance27 {
    record Context(String requestId) {}

    private static final ScopedValue<Context> CURRENT =
            ScopedValue.newInstance();

    public static void main(String[] args) throws Exception {
        String result = ScopedValue.where(
                CURRENT, new Context("req-27")).call(() -> {

            try (var scope = StructuredTaskScope.open()) {
                var a = scope.fork(
                        () -> "A:" + CURRENT.get().requestId());
                var b = scope.fork(
                        () -> "B:" + CURRENT.get().requestId());

                scope.join();
                return a.get() + " " + b.get();
            }
        });

        System.out.println(result); // A:req-27 B:req-27
    }
}
```

Biên dịch và chạy bằng **JDK 27** (không dùng compiler JDK 24 để biên dịch mẫu này):

```bash
java --version
javac --enable-preview --release 27 ScopedInheritance27.java
java --enable-preview ScopedInheritance27
```

Với mã chỉ sử dụng `ScopedValue.where(...).run/call(...)`, **không có `StructuredTaskScope` hoặc preview khác**, JDK 25+ không cần `--enable-preview`.

**Giới hạn của ví dụ:** các subtask minh họa luôn thành công. Một ứng dụng thật phải chọn chính sách lỗi của `StructuredTaskScope` và `Joiner` phù hợp với API của **đúng JDK** và xác định behavior khi một subtask thất bại, bị cancel hoặc timeout. Tránh sao chép mọi ví dụ về `Joiner`, exception hoặc `join()` giữa JDK 25, 26 và 27; API Structured Concurrency vẫn đang preview nên một số signature đã thay đổi.

## 9. Vì sao structured lifetime quan trọng hơn sao chép một giá trị?

Giả sử một request bind `CONTEXT`, sinh subtask để đọc database, sau đó request trả về. Nếu task chạy lâu hơn request nhưng vẫn đang dựa vào context cũ, ứng dụng có thể tạo ra các vấn đề:

- Lỗi phân ranh tenant/request khi một task dùng ngữ cảnh đã hết hạn nghiệp vụ.
- Task vẫn sử dụng connection, transaction, token hoặc đối tượng request đã đóng.
- Khó xử lý thất bại và cancellation cùng nhịp sống của request cha.
- Không thể suy luận rõ thời điểm cleanup hoặc gỡ thông tin nhạy cảm.

`StructuredTaskScope` buộc tác vụ con vào vùng thời gian của scope: `join`, chính sách cancel và `close` giúp parent không rời vùng binding trong khi subtasks thuộc scope vẫn chạy. Đây là lý do Scoped Values đặc biệt phù hợp với **structured concurrency**, chứ không đơn thuần vì binding có thể được sao chép nhanh.

**Nhưng scoped value không thực thi deadline nghiệp vụ:** nếu một subtask không chịu interruption hoặc I/O không có timeout, việc đóng scope có thể phải chờ lâu. Cần cấu hình timeout cho I/O, quản lý cancellation và chọn join policy đúng JDK mục tiêu. Một binding gọn nhẹ không thay thế điều phối tác vụ an toàn.

## 10. Chia sẻ giá trị không đồng nghĩa chia sẻ object mutable an toàn

Khi một subtask kế thừa `ScopedValue<Context>`, nó có quyền truy cập **cùng giá trị tham chiếu** đã bind, không được tạo một bản sao sâu của object theo mỗi thread.

Nên dùng context bất biến:

```java
record RequestContext(String requestId, String tenantId) {}

private static final ScopedValue<RequestContext> CONTEXT =
        ScopedValue.newInstance();
```

Cần xem xét kỹ nếu giá trị là:

```java
// Cảnh báo: List mutable dùng chung vẫn có thể bị data race.
ScopedValue<java.util.List<String>> SHARED =
        ScopedValue.newInstance();
```

Nếu các subtask cùng gọi `SHARED.get().add(...)` trên một `ArrayList`, `ScopedValue` **không** giúp thao tác đó thread-safe. Hãy dùng dữ liệu immutable, đồng bộ hóa truy cập hoặc cho mỗi subtask giữ dữ liệu riêng và gộp kết quả qua scope.

**Lưu ý:** `record` không tự tạo *deep immutability*. Nếu record chứa `List`, `Map`, `byte[]` hoặc kiểu mutable, cần defensive copy hoặc cấu trúc immutable theo yêu cầu của hệ thống.

### 10.1. Key là một capability, không phải cơ chế xác thực

Giữ key ở `private static final` để hạn chế mã nào có thể gọi `get()`; chỉ các method có quyền truy cập key mới đọc được binding. Nhưng `ScopedValue` **không tự kiểm tra token, quyền tenant hay an toàn khi chia sẻ thông tin**. Một value bị đóng gói sai hoặc được gửi tường minh đến code không tin cậy vẫn có thể rò rỉ.

Nếu sử dụng context cho audit, tracing hay tenant routing, phải xác thực request và phân quyền tại ranh giới thích hợp; không chỉ tin `CURRENT.get()` là bằng chứng ủy quyền.

## 11. So sánh thực chất với ThreadLocal

| Tiêu chí | `ScopedValue` | `ThreadLocal` |
| --- | --- | --- |
| Truyền context qua các method đồng bộ | Có, từ binding trong dynamic scope | Có |
| Thay binding hiện có | Rebinding trong scope lồng nhau, tự hoàn nguyên | `set` thay giá trị và cần cleanup rõ ràng |
| Tuổi thọ | Giới hạn bởi `run/call` (hoặc scope con có cấu trúc) | Có thể sống lâu trong thread nếu không `remove()` |
| Thread mới thông thường | **Không tự kế thừa** | `ThreadLocal` thường cũng không tự kế thừa |
| Thread con qua `StructuredTaskScope.fork` | Kế thừa binding từ scope | Không suy ra ThreadLocal có cùng cơ chế inheritance |
| Dùng với thread pool | Cần bridge tường minh hoặc cấu trúc tương ứng | Dễ bị rò context giữa task nếu quên cleanup |
| Giá trị được chia sẻ là mutable | Vẫn phải đồng bộ nếu dùng chung | Vẫn phải kiểm tra mutation và ownership |

`ScopedValue` là lựa chọn tốt cho luồng truyền ngữ cảnh **một chiều, chỉ đọc trong một request/task scope**. Không nên thay mọi `ThreadLocal` một cách máy móc; nếu thật sự cần trạng thái được thay đổi nhiều lần trong cùng thread theo vòng đời rõ ràng, cần cân nhắc mô hình khác hoặc giữ `ThreadLocal` với cleanup chính xác.

## 12. Lỗi thường gặp, cách phát hiện và sửa

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `NoSuchElementException` khi `KEY.get()` | Thread hiện tại không có binding | Xác định ai tạo binding; dùng `isBound()`/`orElse` nếu context là tùy chọn |
| Subtask qua `fork` không thấy context | Scope mở **ngoài** vùng binding, hoặc code chạy trên thread khác không thuộc scope | Mở scope **bên trong** `where(...).call/run(...)` |
| `StructureViolationException` khi fork/close | Binding khi fork khác lúc mở scope hoặc scope bị thoát sai thứ tự | Giữ nguyên binding của owner khi fork; đóng nested scopes theo thứ tự |
| `Thread.ofVirtual().start` không thấy context | Thread độc lập không kế thừa `ScopedValue` tự động | Dùng `StructuredTaskScope.fork` hoặc bridge bằng bind tường minh |
| Kết quả thay đổi ngẫu nhiên giữa subtasks | Giá trị context chứa object mutable không synchronized | Dùng immutable/defensive copy hoặc phối hợp trạng thái đúng |
| JDK 24 báo API preview | `ScopedValue` và `StructuredTaskScope` preview tại 24 | Dùng `--enable-preview --release 24` và `java --enable-preview` |
| JDK 25+ không chấp nhận constructor `new StructuredTaskScope<T>()` | API scope được thay đổi khi preview tiếp diễn | Dùng `StructuredTaskScope.open()`, điều chỉnh join/cancellation cho đúng release |
| JDK 27 không chạy class preview `68.65535` từ Java 24 | Preview class chỉ được JVM cùng phiên bản tương ứng nạp | Biên dịch lại source trên JDK mới, không chỉ thêm `--enable-preview` |
| Trace của request A lẫn vào B | Bridge context sai hoặc context bị chia sẻ ngoài lifecycle | Capture theo request, rebinding trong đúng task, test isolation và cleanup |

## 13. Bộ kiểm thử kiến thức và hành vi

### 13.1. Test binding và thời hạn

- Chưa có binding: `KEY.isBound() == false`.
- Trong `where(KEY, a).run(...)`: `KEY.get() == a`.
- Trong `where(KEY, b)` lồng nhau: `KEY.get() == b`.
- Ra khỏi scope trong: khôi phục `a`; ra khỏi scope ngoài: unbound.
- Khi code trong scope ném ngoại lệ: binding vẫn được khôi phục theo hợp đồng.

### 13.2. Test kế thừa và cô lập đa thread

- Mở `StructuredTaskScope` trong binding `A`; hai subtask fork phải đọc đúng `A`.
- Subtask 1 rebind `B`; subtask 2 và parent vẫn đọc `A`.
- Subtask 1 mở scope con trong binding `B`; grandchild kế thừa `B`.
- Một virtual thread được tạo bằng `Thread.ofVirtual().start` trong parent binding **không tự nhận A**.
- Mở scope ngoài binding rồi fork bên trong binding phải bị từ chối bởi rule cấu trúc.
- Hai request song song với hai `RequestContext` khác nhau không được lẫn `requestId`/`tenantId`.

### 13.3. Test failure, cancellation và thread lifecycle

- Một subtask thất bại: quan sát hợp đồng `join`/`Subtask.get` của **JDK đang dùng**, không mặc định mọi preview có exception type giống nhau.
- Parent bị interrupt: bảo đảm scope được đóng và không có task lạc khỏi vòng đời được dự kiến.
- Workload I/O chậm: áp dụng timeout/cancel phù hợp và đảm bảo context không bị sử dụng ngoài thời gian request hợp lệ.
- Nếu tích hợp với thread pool độc lập, xác minh bridge không để context request trước rò sang request sau.

## 14. Checklist nâng cấp từ JDK 24 lên JDK mới

1. **Xác định bản Java thực tế** bằng `java --version`, `javac --version`, build toolchain và runtime test/container.
2. **Phân loại từng preview:** `ScopedValue` đã chuẩn hóa từ JDK 25; `StructuredTaskScope` vẫn preview đến JDK 27, vì vậy không gỡ `--enable-preview` nếu code còn dùng scope.
3. **Thay API constructor của scope**: bỏ mẫu `new StructuredTaskScope<T>()` của JDK 24 khi chuyển sang các bản sử dụng `StructuredTaskScope.open()`.
4. **Kiểm tra thay đổi join/result/error handling** theo tài liệu của chính JDK đích; tránh bê nguyên chính sách `ShutdownOnFailure` hay exception của JDK 24.
5. **Biên dịch lại bytecode preview:** class JDK 24 được đánh dấu preview không chạy trên JDK 25+ cho dù bật flag preview ở JDK mới.
6. **Kiểm thử thread propagation** ở cả ba đường: gọi đồng bộ, `scope.fork`, thread/executor độc lập (có hoặc không bridge).
7. **Kiểm thử thất bại và kết thúc vòng đời**: có `join`, `close`, cancellation và xử lý timeout tương ứng.
8. **Dữ liệu context cần immutable và đúng ranh giới quyền**; không dùng ScopedValue thay thế authentication, authorization hoặc synchronization.
9. **Xem tình trạng phiên bản mới khi áp dụng**: đặc biệt với Structured Concurrency vẫn có thể thay đổi giữa các bản preview.

## 15. Câu hỏi tự đánh giá

1. Vì sao một `ScopedValue` có thể là `static final` mà vẫn cho hai request đọc hai giá trị khác nhau?
2. Binding được chụp khi **mở** `StructuredTaskScope` hay khi một subtask gọi `KEY.get()`?
3. Nếu mở scope trước `where(KEY, value)`, rồi fork trong scope bên trong, điều gì không hợp lệ?
4. Tại sao `Thread.ofVirtual().start` không tự kế thừa binding, dù thread cha đang `run` trong một `ScopedValue.where`?
5. Cách nào khác nhau giữa tự động kế thừa qua `scope.fork` và bridge context tường minh khi dùng `ExecutorService`?
6. Vì sao context được bind vào `ScopedValue<List<String>>` vẫn có thể gây race condition?
7. Vì sao ví dụ tạo scope của JDK 24 cần được cập nhật API khi chuyển sang JDK 27?
8. Khi nào có thể gỡ `--enable-preview` khỏi ứng dụng Java 25+ có ScopedValues?

## 16. Tài liệu chính thức

- [OpenJDK JEP 487 — Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487): trạng thái và cách sử dụng trên JDK 24.
- [OpenJDK JEP 506 — Scoped Values](https://openjdk.org/jeps/506): chuẩn hóa Scoped Values trên JDK 25.
- [Oracle JDK 24 — `ScopedValue` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.html): binding per-thread, rebinding, inheritance và hạn chế chia sẻ object mutable.
- [Oracle JDK 24 — `ScopedValue.Carrier` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.Carrier.html): cú pháp `where(...).run/call`, đời sống binding và kiểm tra cấu trúc.
- [Oracle JDK 24 — `StructuredTaskScope` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): snapshot khi mở scope, ràng buộc fork, `join`, `close` và kế thừa qua thread con.
- [OpenJDK JEP 499 — Structured Concurrency (Fourth Preview)](https://openjdk.org/jeps/499): phạm vi structured concurrency ở JDK 24.
- [Oracle JDK 25 — `ScopedValue` API chuẩn](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): mã không dùng StructuredTaskScope không còn cần preview.
- [Oracle JDK 27 — `StructuredTaskScope` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) và [OpenJDK JEP 533](https://openjdk.org/jeps/533): API của bản preview thứ bảy, kế thừa và những thay đổi cần xem xét khi nâng JDK.
- [Oracle JDK 27 — `ScopedValue` API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html): đối chiếu hiện trạng API `ScopedValue` đã chuẩn hóa.

**Kết luận:** binding của `ScopedValue` được giới hạn theo **thread và dynamic scope**, nhưng có thể được **kế thừa có cấu trúc** khi `StructuredTaskScope` mở trong binding và dùng `fork` để tạo subtasks. Đây là cơ chế khác với tự động truyền context qua thread/executor bất kỳ. Với code mới, ưu tiên value bất biến, lifetime có `join/close`, kiểm soát failure/cancellation và sử dụng **API của đúng JDK mục tiêu**, thay vì sao chép các ví dụ Structured Concurrency preview cũ.
