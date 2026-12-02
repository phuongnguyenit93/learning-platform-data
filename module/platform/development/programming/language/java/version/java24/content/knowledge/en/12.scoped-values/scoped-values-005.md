# Nested scope, rebinding và khôi phục ngữ cảnh khi có ngoại lệ

> **Chương: Scoped Values — Java 24.** `java.lang.ScopedValue<T>` truyền ngữ cảnh theo **dynamic scope**: một lời gọi ở tầng trên gắn giá trị với key, các phương thức chạy bên trong phạm vi đó có thể đọc binding mà không phải truyền tham số qua mọi lớp trung gian. **JDK 24: JEP 487 — Scoped Values (Fourth Preview)**, phải bật `--enable-preview`. **Từ JDK 25: JEP 506 — Scoped Values đã final**, không cần preview chỉ để dùng `ScopedValue`. Bài tập trung vào **nested scope**, **rebind cùng key** và việc **tự phục hồi giá trị sau khi callback thành công hoặc ném exception**, đều là những nguyên tắc vẫn còn được áp dụng. Đối với triển khai mới, ưu tiên bản phân phối JDK còn nhận bản vá (ví dụ JDK 25 LTS) thay vì giữ JDK 24 non-LTS đã hết chu kỳ cập nhật phổ biến.

## 1. Vì sao cần một ngữ cảnh có phạm vi rõ ràng?

Trong hệ thống web hoặc công cụ xử lý tác vụ, một request có thể đi qua nhiều tầng:

```text
HTTP handler
  → application service
    → business service
      → audit/logger/repository
```

Những tầng sâu có thể cần `requestId`, `tenantId`, `locale` hay thông tin truy vết mà không muốn mọi method phải nhận thêm một tham số chỉ để chuyển tiếp.

Hai cách truyền ngữ cảnh phổ biến trước đây là:

- **Tham số tường minh:** dễ hiểu và kiểm thử, nhưng có thể tạo chuỗi tham số dài khi dữ liệu chỉ được dùng sâu trong cây lời gọi.
- **`ThreadLocal`:** có giá trị gắn với thread, nhưng thường phải tự `set/remove` hoặc khôi phục giá trị cũ; code tầng sâu cũng có thể gọi `set`, và giá trị có nguy cơ tồn tại lâu hơn request nếu quản lý sai.

`ScopedValue` được thiết kế cho **truyền ngữ cảnh một chiều** từ caller xuống các phương thức được gọi bên dưới: việc **bind** chỉ có hiệu lực trong một phạm vi thực thi có biên rõ ràng. Dữ liệu được truy cập bằng **key**; không có `KEY.set(...)` để thay binding giữa chừng.

Ví dụ:

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

static void logAction() {
    System.out.println("requestId=" + REQUEST_ID.get());
}

static void handleRequest(String requestId) {
    ScopedValue.where(REQUEST_ID, requestId)
            .run(() -> logAction());
}
```

`logAction()` không nhận tham số nhưng nhìn thấy binding được tạo bởi `handleRequest`. **Khi `run` trả về, binding do lần `run` này tạo không còn hiệu lực**.

## 2. Mô hình: key, binding và dynamic scope

| Khái niệm | Vai trò |
| --- | --- |
| `ScopedValue<T>` | **Key** được tạo bằng `ScopedValue.newInstance()`, thường giữ trong `private static final` |
| Binding | Ánh xạ **key → value** có hiệu lực khi thực thi một operation bên trong scope |
| Dynamic scope | **Chuỗi lời gọi thực tế** bắt đầu từ `run`/`call` cho đến khi operation kết thúc, bao gồm method gọi gián tiếp |
| `ScopedValue.where(key, value)` | Tạo `ScopedValue.Carrier` chứa ánh xạ sẽ được bind khi `run` hoặc `call` bắt đầu |
| `Carrier.run(Runnable)` | Chạy operation **không trả kết quả**, tự dỡ binding sau khi kết thúc |
| `Carrier.call(CallableOp)` | Chạy operation **có trả kết quả**, có thể khai báo và chuyển tiếp checked exception |
| `key.get()` | Đọc giá trị bound trong dynamic scope của thread hiện tại |
| `key.isBound()` | Kiểm tra key có binding trong thread hiện tại không |
| `key.orElse(fallback)` | Lấy binding hoặc giá trị dự phòng khi chưa bound |

**Không giống lexical scope của biến cục bộ.** Một method được định nghĩa ở nơi khác vẫn có thể truy cập binding nếu nó được **gọi trong thời gian** dynamic scope đang hoạt động, đồng thời có quyền truy cập đối tượng key.

```mermaid
flowchart TD
    A["Chưa có binding của REQUEST_ID"] --> B["where(REQUEST_ID, A).run(...)"]
    B --> C["Scope A: get() = A"]
    C --> D["where(REQUEST_ID, B).run(...)"]
    D --> E["Scope B: get() = B"]
    E --> F["Thoát scope B: khôi phục A"]
    F --> G["Thoát scope A: key không còn bound"]
```

**Key dùng chung không có nghĩa giá trị chung:** binding của `ScopedValue` là **per-thread**. Hai request chạy trên hai thread có thể dùng cùng một `private static final ScopedValue<String>` nhưng thấy **hai giá trị khác nhau**.

## 3. Nested scope: lớp bên trong kế thừa các binding nào?

Một method có thể được gọi trong scope đang chứa binding, rồi tạo thêm **một scope lồng nhau**. Nếu scope mới chỉ bind một key khác, các binding từ outer scope tiếp tục nhìn thấy được.

```java
import java.lang.ScopedValue;

public class NestedScopesDemo {
    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();
    private static final ScopedValue<String> LOCALE =
            ScopedValue.newInstance();

    static void printContext(String stage) {
        System.out.println(stage
                + ": tenant=" + TENANT.get()
                + ", locale=" + LOCALE.orElse("default"));
    }

    public static void main(String[] args) {
        ScopedValue.where(TENANT, "shop-a").run(() -> {
            printContext("outer");

            ScopedValue.where(LOCALE, "vi-VN").run(() -> {
                printContext("inner");
            });

            printContext("outer again");
        });

        System.out.println("tenant bound after run? " + TENANT.isBound());
    }
}
```

Kết quả:

```text
outer: tenant=shop-a, locale=default
inner: tenant=shop-a, locale=vi-VN
outer again: tenant=shop-a, locale=default
tenant bound after run? false
```

**Vì sao?** Trong scope `LOCALE`, `TENANT` không được rebind nên vẫn nhìn thấy `shop-a` từ outer scope. Khi scope `LOCALE` kết thúc, binding `LOCALE` được dỡ, còn `TENANT` của outer scope vẫn tồn tại. Chỉ khi scope `TENANT` kết thúc, `TENANT` mới quay về trạng thái ban đầu.

Thứ tự thao tác là **last active dynamic binding wins for each key**, nhưng không phải mọi key bị thay cùng lúc.

## 4. Rebinding cùng key: tạm thời thay giá trị và tự quay lại

**Rebinding** là tạo một dynamic scope mới với **cùng key** nhưng **value khác**. Bên trong scope mới, `get()` nhìn thấy giá trị mới. Khi scope đó kết thúc, value trước đó **tự được phục hồi**.

```java
import java.lang.ScopedValue;

public class RebindingDemo {
    private static final ScopedValue<String> ROLE =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(ROLE, "viewer").run(() -> {
            System.out.println("1. outer: " + ROLE.get());

            ScopedValue.where(ROLE, "reviewer").run(() -> {
                System.out.println("2. inner: " + ROLE.get());

                ScopedValue.where(ROLE, "temporary-admin").run(() -> {
                    System.out.println("3. deepest: " + ROLE.get());
                });

                System.out.println("4. restored inner: " + ROLE.get());
            });

            System.out.println("5. restored outer: " + ROLE.get());
        });

        System.out.println("6. unbound: " + ROLE.isBound());
    }
}
```

Kết quả:

```text
1. outer: viewer
2. inner: reviewer
3. deepest: temporary-admin
4. restored inner: reviewer
5. restored outer: viewer
6. unbound: false
```

Lưu ý: tên `ROLE` ở đây chỉ để minh họa **dữ liệu ngữ cảnh**. Không dùng việc rebind một chuỗi `"temporary-admin"` như một cơ chế **nâng quyền bảo mật**. Phân quyền phải dựa trên xác thực/ủy quyền đáng tin cậy; một `ScopedValue` không tự kiểm soát giá trị mà mã ứng dụng được phép truyền vào.

### Khác biệt giữa rebind và sửa nội dung value

```java
ScopedValue.where(ROLE, "viewer")
        .run(() -> ScopedValue.where(ROLE, "reviewer")
                .run(() -> System.out.println(ROLE.get())));
```

Ở đây **binding mới che binding cũ** trong một đoạn thực thi. API không gán lại field của `ROLE`. Nếu `ROLE` giữ tham chiếu đến một object **mutable**, các method vẫn có thể sửa **trạng thái bên trong object**; `ScopedValue` chỉ hạn chế **cách thay binding**, không tự biến mọi value thành immutable.

Vì lý do này, hãy dùng `record`, `String`, cấu hình bất biến, danh sách không thể chỉnh sửa... để làm value khi có thể.

## 5. Khôi phục ngữ cảnh khi callback ném exception

Điểm mạnh nhất của Scoped Values là **khôi phục binding theo cấu trúc**: `Carrier.run` và `Carrier.call` dỡ binding do scope tạo khi callback kết thúc, **dù return bình thường hay ném ngoại lệ**.

### Ví dụ đầy đủ: exception bên trong scope lồng nhau

Tạo **`ScopedValueExceptionDemo.java`**:

```java
import java.lang.ScopedValue;

public class ScopedValueExceptionDemo {
    private static final ScopedValue<String> TRACE_ID =
            ScopedValue.newInstance();

    static void failInNestedScope() {
        ScopedValue.where(TRACE_ID, "inner-trace").run(() -> {
            System.out.println("inside inner = " + TRACE_ID.get());
            throw new IllegalStateException("downstream failed");
        });
    }

    public static void main(String[] args) {
        System.out.println("before: bound=" + TRACE_ID.isBound());

        ScopedValue.where(TRACE_ID, "outer-trace").run(() -> {
            System.out.println("outer before = " + TRACE_ID.get());

            try {
                failInNestedScope();
            } catch (IllegalStateException error) {
                System.out.println("caught = " + error.getMessage());
            }

            // Exception từ nested scope đã được bắt; outer binding còn hiệu lực.
            System.out.println("outer restored = " + TRACE_ID.get());
        });

        // Khi outer run trả về, không còn binding nào cho TRACE_ID.
        System.out.println("after: bound=" + TRACE_ID.isBound());
    }
}
```

Kết quả dự kiến:

```text
before: bound=false
outer before = outer-trace
inside inner = inner-trace
caught = downstream failed
outer restored = outer-trace
after: bound=false
```

**Diễn giải theo thứ tự:**

1. Trước `run`, `TRACE_ID` chưa bound.
2. Scope ngoài bind `outer-trace`.
3. Scope trong rebind `TRACE_ID` thành `inner-trace` rồi ném `IllegalStateException`.
4. Khi stack unwinding đi qua `Carrier.run` của scope trong, binding **inner** bị dỡ **trước khi** control tới `catch` bên ngoài scope trong.
5. `catch` chạy **bên trong scope ngoài**, vì thế `TRACE_ID.get()` lại thấy `outer-trace`.
6. Scope ngoài kết thúc, `TRACE_ID` trở về unbound.

Đây là điều tương đương về ý nghĩa với một vùng `try/finally` phục hồi ngữ cảnh, nhưng người dùng API **không phải tự viết `finally` để reset binding**.

### Nếu chính scope ngoài ném ngoại lệ thì sao?

```java
try {
    ScopedValue.where(TRACE_ID, "request-123").run(() -> {
        throw new IllegalArgumentException("request rejected");
    });
} catch (IllegalArgumentException error) {
    // Khi đã rời khỏi run(), binding "request-123" không còn tồn tại.
    System.out.println("bound in catch = " + TRACE_ID.isBound());
}
```

Kết quả: `bound in catch = false` (nếu trước đó key chưa bound). Nếu lời gọi đang nằm trong **một scope bao ngoài đã bind key này**, `catch` sẽ nhìn thấy **binding của scope bao ngoài** thay vì unbound.

**Không nhầm restoration với rollback của dữ liệu:** `run/call` chỉ tự phục hồi **binding**. Nó **không rollback** lệnh ghi database, cập nhật collection, side effect I/O hoặc chỉnh sửa một object mutable được trỏ tới bởi value.

## 6. `Carrier.call` và checked exception: vừa trả kết quả, vừa giữ ngữ cảnh đúng

`Carrier.run` nhận `Runnable`, phù hợp operation không có kết quả trả về và không khai báo checked exception. Khi phải **trả một giá trị** hoặc **ném checked exception**, dùng `Carrier.call` với `ScopedValue.CallableOp`.

```java
import java.io.IOException;
import java.lang.ScopedValue;

public class ScopedValueCallDemo {
    private static final ScopedValue<String> REQUEST =
            ScopedValue.newInstance();

    static String readRemoteValue(boolean fail) throws IOException {
        if (fail) {
            throw new IOException("remote endpoint unavailable");
        }
        return "value-for-" + REQUEST.get();
    }

    static String execute(boolean fail) throws IOException {
        return ScopedValue.where(REQUEST, "req-42")
                .call(() -> readRemoteValue(fail));
    }

    public static void main(String[] args) {
        try {
            System.out.println(execute(false));
            execute(true);
        } catch (IOException error) {
            System.out.println("caught: " + error.getMessage());
        }

        System.out.println("bound after call? " + REQUEST.isBound());
    }
}
```

Kết quả:

```text
value-for-req-42
caught: remote endpoint unavailable
bound after call? false
```

**Hành vi chính xác:**

- `call` chuyển giá trị trả về của callback ra caller.
- Checked exception `IOException` được **truyền ra** sau khi scope đã được dỡ.
- `REQUEST` không bị rò ra ngoài operation.
- Nếu callback ném `RuntimeException` hoặc `Error`, binding vẫn được khôi phục trên đường thoát đó (bỏ qua những tình huống JVM dừng đột ngột ngoài cơ chế stack unwinding thông thường).

Đừng dùng `run` để giấu checked exception bằng cách bắt rồi nuốt lỗi. Dùng `call` khi lỗi là một phần của hợp đồng method.

## 7. Nhiều binding trong một `Carrier`: khác nested scope

`ScopedValue.where(key, value)` trả về **`ScopedValue.Carrier`**. Một Carrier có thể chứa **nhiều ánh xạ**, và `where` trên Carrier tạo một **Carrier mới**, không mutate Carrier cũ.

```java
import java.lang.ScopedValue;

public class CarrierDemo {
    private static final ScopedValue<String> TENANT =
            ScopedValue.newInstance();
    private static final ScopedValue<String> LOCALE =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.Carrier tenantOnly =
                ScopedValue.where(TENANT, "north");
        ScopedValue.Carrier both =
                tenantOnly.where(LOCALE, "vi-VN");

        tenantOnly.run(() -> {
            System.out.println("tenantOnly = " + TENANT.get());
            System.out.println("locale bound? " + LOCALE.isBound());
        });

        both.run(() -> {
            System.out.println(TENANT.get() + " / " + LOCALE.get());
        });
    }
}
```

Kết quả:

```text
tenantOnly = north
locale bound? false
north / vi-VN
```

**Phân biệt hai kỹ thuật:**

| Cách dùng | Điều xảy ra |
| --- | --- |
| `ScopedValue.where(A, a).where(B, b).run(op)` | **Một dynamic scope**, cả `A` và `B` cùng bound cho `op` |
| `ScopedValue.where(A, a).run(() -> ScopedValue.where(B, b).run(op))` | **Hai scope lồng nhau**; scope `B` kết thúc trước, sau đó mới scope `A` |
| `ScopedValue.where(A, a).where(A, b).run(op)` | **Một Carrier**; ánh xạ sau của cùng key `A` là `b` |
| `ScopedValue.where(A, a).run(() -> ScopedValue.where(A, b).run(op))` | **Rebinding theo scope lồng nhau**; trong `op` đọc `b`, sau đó khôi phục `a` |

Chaining một Carrier không phải “chạy lần lượt hai scope”: binding chỉ thực sự có hiệu lực **trong `run` hoặc `call`**. `Carrier.get(key)` dùng để tra ánh xạ **có trong Carrier**, không phải là cách truy cập dynamic binding của thread; còn `key.get()` đọc binding **đang hiệu lực** khi callback thực thi.

## 8. Truy cập ngoài scope và lỗi `NoSuchElementException`

Dùng `get()` khi **caller chắc chắn đang trong scope** có binding thích hợp. Nếu key chưa bound trong thread hiện tại, `get()` ném `java.util.NoSuchElementException`.

```java
private static final ScopedValue<String> CORRELATION =
        ScopedValue.newInstance();

static void demonstrate() {
    System.out.println(CORRELATION.isBound());      // false
    System.out.println(CORRELATION.orElse("none"));  // none

    try {
        System.out.println(CORRELATION.get());
    } catch (java.util.NoSuchElementException expected) {
        System.out.println("Không có correlation-id trong scope");
    }
}
```

Đây là snippet phương thức và field để đặt trong một lớp; không phải một file tự chạy.

| API | Dùng khi | Khi chưa bound |
| --- | --- | --- |
| `isBound()` | Muốn phân nhánh theo sự hiện diện | Trả `false` |
| `orElse(value)` | Có default hợp lệ theo nghiệp vụ | Trả default |
| `orElseThrow(exceptionSupplier)` | Muốn báo lỗi domain rõ ràng | Ném exception do supplier tạo |
| `get()` | Binding bắt buộc tồn tại theo hợp đồng | Ném `NoSuchElementException` |

Ví dụ, nếu `TENANT` phải được gán trước khi đọc dữ liệu khách hàng, lựa chọn **throw rõ ràng** tốt hơn việc dùng default tenant tùy tiện. Một default im lặng trong hệ thống đa tenant có thể làm sai phạm vi truy cập dữ liệu.

**Lưu ý:** Carrier cho phép binding `null` theo hợp đồng `where`, nên không suy `key.isBound()` từ việc `key.get() != null`. Trong code nghiệp vụ, nên dùng value non-null đã validate để tránh mơ hồ.

## 9. Per-thread binding và mối quan hệ với virtual threads

`ScopedValue` là cách truyền ngữ cảnh có **thời hạn động trên thread đang thực thi**, **không phải biến toàn cục mutable**. Cùng một key có thể được bind với hai value khác nhau trong hai virtual threads.

```java
import java.lang.ScopedValue;

public class IsolatedThreadsDemo {
    private static final ScopedValue<String> REQUEST =
            ScopedValue.newInstance();

    public static void main(String[] args) throws InterruptedException {
        Thread t1 = Thread.ofVirtual().start(() ->
                ScopedValue.where(REQUEST, "request-1").run(() ->
                        System.out.println("t1=" + REQUEST.get())));

        Thread t2 = Thread.ofVirtual().start(() ->
                ScopedValue.where(REQUEST, "request-2").run(() ->
                        System.out.println("t2=" + REQUEST.get())));

        t1.join();
        t2.join();

        System.out.println("main bound? " + REQUEST.isBound());
    }
}
```

Có thể in `t1` và `t2` theo thứ tự khác nhau, nhưng mỗi thread vẫn đọc đúng value **của chính nó**. Main thread không nhận binding của hai virtual threads.

### Không mặc định thừa kế vào thread tự tạo

```java
ScopedValue.where(REQUEST, "parent-request").run(() -> {
    Thread child = Thread.ofVirtual().start(() ->
            System.out.println("child bound? " + REQUEST.isBound()));
    child.join();
});
```

Đoạn trên **chỉ mang tính minh họa**: `Thread.join()` ném `InterruptedException`, nên phải đặt trong method có `throws` phù hợp hoặc bắt lỗi. Nếu chỉ dùng `Runnable` trong `run()`, hãy xử lý checked exception bên trong lambda hoặc dùng `call()` để truyền tiếp exception.

Điều quan trọng là **thread khởi tạo độc lập không tự động thừa kế scoped-value bindings** chỉ vì cha đang trong `ScopedValue.where(...).run`. Trường hợp được hỗ trợ có cấu trúc là **`StructuredTaskScope`**, nơi bindings được **capture khi mở scope**, và các subtask được `fork` trong scope thừa kế những binding đó.

## 10. Kế thừa binding vào Structured Concurrency: đúng cấu trúc mới an toàn

Ví dụ sau dùng **`StructuredTaskScope` của JDK 24**, vốn là một **API preview riêng** (JEP 499). Mục tiêu là minh họa scope thừa kế binding, **không khuyến nghị giữ cú pháp của API Structured Concurrency JDK 24 trên JDK 25+**.

```java
import java.lang.ScopedValue;
import java.util.concurrent.StructuredTaskScope;

public class InheritedScopedValue24 {
    private static final ScopedValue<String> TRACE =
            ScopedValue.newInstance();

    static String query() throws InterruptedException {
        return ScopedValue.where(TRACE, "trace-parent").call(() -> {
            try (var scope = new StructuredTaskScope<String>()) {
                var child = scope.fork(() -> {
                    // Subtask được fork từ scope đã capture binding.
                    String inherited = TRACE.get();

                    return ScopedValue.where(TRACE, "trace-child")
                            .call(() -> TRACE.get() + " <- " + inherited);
                });

                scope.join();
                return child.get();
            }
        });
    }

    public static void main(String[] args) throws InterruptedException {
        System.out.println(query());
        System.out.println("outside bound? " + TRACE.isBound());
    }
}
```

Biên dịch/chạy với JDK 24:

```sh
javac --enable-preview --release 24 InheritedScopedValue24.java
java --enable-preview InheritedScopedValue24
```

Kết quả:

```text
trace-child <- trace-parent
outside bound? false
```

**Ba điểm cần nhớ:**

1. Scope được mở **trong lúc `TRACE=trace-parent` còn bound**.
2. Subtask được `fork` thừa kế binding `trace-parent`, rồi có thể **rebind riêng** thành `trace-child` trong phạm vi con.
3. Rebind ở subtask **không sửa binding của owner**. `try-with-resources` đóng task scope **trước khi** outer binding bị dỡ.

**Giới hạn bắt buộc:** opening `StructuredTaskScope` capture các bindings hiện có. Nếu owner mở task scope rồi cố `fork` trong một scope mới có bindings **khác** với lúc mở task scope, có thể bị **`StructureViolationException`**. Đây là kiểm tra chống lại việc cho subtask kế thừa binding mà cha có thể dỡ trong khi subtask còn chạy.

### Structured Concurrency khác version thì dùng API khác

- **JDK 24:** `new StructuredTaskScope<>()`, `fork`, `join` — **preview JEP 499**.
- **JDK 25:** mở bằng `StructuredTaskScope.open(...)` và `Joiner` — **preview JEP 505**.
- **JDK 27:** tiếp tục `open`/`Joiner` — **preview JEP 533**, có khác biệt về kiểu lỗi `join` so với các preview trước.

Từ JDK 25, **`ScopedValue` đã final**, nhưng **Structured Concurrency vẫn preview** trong JDK 27. Khi ví dụ dùng cả hai, **có cần bật `--enable-preview` hay không phụ thuộc API khác đang sử dụng**, không phải bản thân `ScopedValue`.

## 11. Exception, cleanup và structured scopes: nguyên tắc nên giữ

Khi triển khai scoped context trong request handling, cần phân biệt ba việc:

| Cơ chế | Điều được bảo đảm | Điều **không** được bảo đảm |
| --- | --- | --- |
| `ScopedValue.where(...).run/call` | Binding được khôi phục khi callback kết thúc bình thường hoặc bằng exception | Không rollback side effects ở DB, file, HTTP |
| Nested rebinding | Sau nested scope, binding trước đó của cùng key hiện lại | Không reset trạng thái bên trong object mutable |
| `try-with-resources` của `StructuredTaskScope` | Vòng đời subtask được đóng theo cấu trúc, tránh task vượt thời hạn scope | Không hủy ngay lập tức một task không hợp tác với interruption |
| `ThreadLocal.remove()` | Có thể xóa value nếu được gọi đúng đường đi | Không tự được gọi khi method ném exception nếu quên `finally` |
| Exception propagation qua `Carrier.call` | Checked/runtime exception đi ra caller sau khi khôi phục binding | Không tự chuyển lỗi domain hay retry |

Với code xử lý request:

```java
static String withRequest(String requestId)
        throws java.io.IOException {
    return ScopedValue.where(REQUEST_ID, requestId).call(() -> {
        try (var connection = openConnection()) {
            return loadData(connection);
        }
    });
}
```

Đây là **mẫu minh họa**, giả định `openConnection` và `loadData` được định nghĩa ở nơi khác. Binding được phục hồi bởi `call`; tài nguyên kết nối được đóng nhờ `try-with-resources`. Hai cơ chế **bổ sung nhau** chứ không thay thế nhau.

**Rủi ro khi cố tình phá cấu trúc:** `Carrier.run/call` có thể phát hiện **scope tác vụ có cấu trúc chưa được đóng trước khi dynamic scope kết thúc**, đóng scope liên quan và báo **`StructureViolationException`**. Không viết code cố cho task chạy lâu hơn request rồi hy vọng binding vẫn hợp lệ. Mỗi phạm vi công việc con phải kết thúc hoặc được hủy/đóng đúng giao thức trước khi thoát phạm vi binding.

## 12. Khi nào dùng ScopedValue, khi nào truyền tham số, khi nào dùng ThreadLocal?

| Nhu cầu | Lựa chọn phù hợp |
| --- | --- |
| Tham số dùng trực tiếp trong một vài method | Truyền **tham số tường minh** |
| Truyền context một chiều qua cây lời gọi nhiều tầng | **ScopedValue** |
| Temporarily override context trong một method con | **ScopedValue nested rebinding** |
| Context phải được phục hồi sau checked exception | **`ScopedValue.where(...).call(...)`** |
| Context cần kế thừa có cấu trúc vào subtasks virtual threads | **ScopedValue + StructuredTaskScope** theo JDK đích |
| Thư viện cũ đòi hỏi API `ThreadLocal` | Có thể giữ **ThreadLocal** ở boundary tương thích với `try/finally` |
| Trạng thái mutable cần cập nhật từ nhiều nơi | Dùng object/state management phù hợp; **ScopedValue không thay mô hình đồng bộ** |
| Công việc nền độc lập tiếp tục sau khi request kết thúc | Truyền snapshot/context **tường minh** vào message/task, không kéo dài dynamic scope |

`ScopedValue` không phải “`ThreadLocal` mới thay thế mọi `ThreadLocal`”. Điểm mạnh là **binding có thời hạn rõ ràng, truyền một chiều và restoration tự động**. Nếu nhu cầu là ghi/sửa trạng thái thread-local từ một method sâu, phải xem lại thiết kế thay vì cố giả lập `set` bằng nested scopes.

## 13. Quy tắc thiết kế cho tenant, trace và dữ liệu nhạy cảm

1. **Key nên `private static final`:** chỉ những class có quyền truy cập key mới có thể gọi `get()`. Đừng công khai key chứa ngữ cảnh nhạy cảm cho mã không tin cậy.
2. **Dùng value immutable:** ví dụ `record RequestContext(String traceId, String tenantId)`. Rebinding không tạo bản sao object.
3. **Validate tại biên:** xác thực tenant và quyền truy cập **trước khi bind**; không dùng `ScopedValue` như một hàng rào phân quyền.
4. **Một scope cho một request:** bind trước khi gọi service, kết thúc scope khi request kết thúc.
5. **Bắt lỗi đúng tầng:** dùng `call` để giữ checked exception; chuyển exception sang mã lỗi dịch vụ sau khi đã đảm bảo cleanup.
6. **Không giữ key/value gắn với request trong cache global** hoặc callback chạy lâu hơn request nếu không có hợp đồng lifetime tường minh.
7. **Đừng log toàn bộ object context:** chỉ đưa thông tin trace/correlation phù hợp vào log; tránh token, khóa, dữ liệu cá nhân.
8. **Chỉ dùng `StructuredTaskScope` để thừa kế có cấu trúc**, không ngầm giả định mọi `CompletableFuture`, executor hoặc virtual thread tự nhận binding.

### Ví dụ thiết kế context bất biến

```java
record RequestContext(String requestId, String tenantId) {}

private static final ScopedValue<RequestContext> CONTEXT =
        ScopedValue.newInstance();

static void dispatch(RequestContext validatedContext) {
    ScopedValue.where(CONTEXT, validatedContext).run(() -> {
        serviceLayer();
    });
}

static void serviceLayer() {
    String tenant = CONTEXT.get().tenantId();
    // Sử dụng tenant đã được xác thực từ boundary.
}
```

Đây là snippet để đặt vào class thích hợp. `record` chỉ bảo đảm các field final, còn nếu record chứa object mutable thì không có bất biến sâu; với hai `String` như ví dụ, có thể chia sẻ value an toàn hơn.

## 14. Cách chạy đúng theo phiên bản Java

| JDK | Trạng thái `ScopedValue` | Cách build/run |
| --- | --- | --- |
| Java 21–24 | Preview (Java 24 là **JEP 487, fourth preview**) | Dùng cờ preview **đúng phiên bản compiler/runtime** |
| **Java 25 LTS** | **Final, JEP 506** | Không cần `--enable-preview` **chỉ để dùng ScopedValue** |
| Java 26, Java 27 | API `ScopedValue` chính thức | Không dùng lại cú pháp preview cũ; kiểm tra API riêng của JDK đích |
| Dùng thêm Structured Concurrency trong Java 25–27 | Structured Concurrency vẫn preview | Vẫn cần cờ preview **cho StructuredTaskScope** |

### Tái hiện bài này với JDK 24

```sh
java --version
javac --version

javac --enable-preview --release 24 ScopedValueExceptionDemo.java
java --enable-preview ScopedValueExceptionDemo
```

**Hai lệnh `java` và `javac` phải thật sự thuộc JDK 24.** Cờ `--release 24` không tự bật preview; `--enable-preview` trên compiler JDK 25 cũng không hồi sinh bản preview của Java 24.

### Chạy cú pháp ổn định trên JDK 25

```sh
java --version
javac --version

javac --release 25 ScopedValueExceptionDemo.java
java ScopedValueExceptionDemo
```

Đây là một ví dụ chỉ sử dụng **`ScopedValue`**, không dùng `StructuredTaskScope`; vì vậy **không cần preview** từ Java 25. Ví dụ `InheritedScopedValue24.java` ở mục 10 **vẫn cần preview trên JDK 24** và phải **viết lại phần StructuredTaskScope** khi nâng sang JDK 25+.

Class file biên dịch bằng preview JDK 24 có thể mang **major 68, minor 65535**. Không lấy nguyên class preview từ JDK 24 rồi chạy trên JVM mới bằng cách thêm `--enable-preview`; hãy **biên dịch lại mã nguồn** và kiểm thử trên JDK đích.

## 15. Ma trận kiểm thử và lỗi thường gặp

| Ca kiểm thử | Thao tác | Kỳ vọng |
| --- | --- | --- |
| Key chưa bound | `KEY.isBound()` | `false` |
| Đọc key chưa bound | `KEY.get()` | `NoSuchElementException` |
| Scope đơn | `where(KEY, A).run(...)` | Trong scope đọc A, sau scope trở về trạng thái trước đó |
| Hai key lồng nhau | Bind A trước, B bên trong | Trong scope B thấy cả A/B, sau đó chỉ A |
| Rebind cùng key | A → B → C bằng nested run | C → B → A → trạng thái trước ban đầu |
| Nested exception | Scope B ném `IllegalStateException` | Ngoài B nhưng trong A, key lại đọc A |
| Outer exception | Scope A ném ngoại lệ và bị bắt bên ngoài | Binding của A được dỡ |
| Checked exception | `Carrier.call` ném `IOException` | Lỗi lan ra caller, binding đã khôi phục |
| Hai virtual threads | Mỗi thread bind key cùng tên với value khác | Mỗi thread đọc đúng value của mình |
| Tạo thread độc lập | Child được tạo trong parent binding nhưng không có StructuredTaskScope | Không dựa vào thừa kế ngầm |
| StructuredTaskScope inheritance | Mở scope trong binding, fork rồi join/close | Subtask thừa kế binding, sau scope không rò ngữ cảnh |
| Structure violation | Fork khi binding không khớp lúc mở task scope | Phát hiện sai cấu trúc, không dùng như cách truyền context |
| Nâng cấp JDK | Clean build từ JDK 24 sang 25+ | `ScopedValue` final, bỏ flag không còn cần; riêng API khác kiểm tra tiếp |

### Triệu chứng và hướng xử lý

| Triệu chứng | Nguyên nhân có thể xảy ra | Hành động |
| --- | --- | --- |
| `NoSuchElementException` khi gọi `get()` | Đọc ngoài dynamic scope, thread khác không được truyền context | Bind ở boundary thích hợp hoặc dùng `orElseThrow` rõ nghĩa |
| Sau nested call vẫn thấy giá trị cũ | **Đúng thiết kế**: nested rebind đã kết thúc | Nếu cần value mới lâu hơn, thay phạm vi bind ở caller; không kỳ vọng `set` lâu dài |
| Bắt exception rồi `get()` thấy binding ngoài | **Đúng thiết kế**: inner binding đã khôi phục | Xem lại nơi đặt `catch` trong/ngoài scope |
| `Carrier.where(...)` không thay đổi carrier cũ | Carrier là **immutable** | Giữ Carrier mới trả về bởi `where` |
| Context không xuất hiện ở `CompletableFuture` | Không có hợp đồng thừa kế binding qua executor bất kỳ | Truyền snapshot tường minh hoặc dùng StructuredTaskScope có cấu trúc |
| `StructureViolationException` | Scope task bị thoát sai lifetime hoặc bindings không khớp tại fork | Đóng/join task scope trước khi dynamic scope kết thúc |
| Compiler Java 24 từ chối `ScopedValue` | Thiếu `--enable-preview` hoặc JDK sai | Dùng JDK 24 và cờ compile/run đầy đủ |
| Compiler Java 25+ báo `StructuredTaskScope` preview | ScopedValue final nhưng Structured Concurrency vẫn preview | Xem lại đúng JDK và JEP cho `StructuredTaskScope` |

## 16. Checklist áp dụng trong dự án

- [ ] Xác định rõ **key nào** sẽ được bind, **giá trị gì** và **lifetime nào**.
- [ ] Dùng **`private static final ScopedValue<T>`** khi khả thi; không cho phép mã không tin cậy truy cập key chứa dữ liệu nhạy cảm.
- [ ] Giá trị nên là **immutable**; nếu mutable, tự chịu trách nhiệm đồng bộ.
- [ ] Hiểu rằng **nested scope che binding ngoài**, và khi ra khỏi scope trong sẽ **khôi phục** binding ngoài.
- [ ] Đã kiểm tra cả đường **thành công** lẫn **exception**; không viết cleanup binding thủ công.
- [ ] Dùng **`call`** khi operation trả giá trị hoặc có checked exception.
- [ ] Xác định hành vi khi chưa bound bằng `get`, `isBound`, `orElse`, `orElseThrow`.
- [ ] Với virtual threads và subtasks, dùng **structured inheritance** hoặc truyền context tường minh; không mặc định thừa kế vào mọi thread.
- [ ] Không giữ `StructuredTaskScope` mở quá phạm vi binding; `fork` phải tương thích binding tại lúc scope được mở.
- [ ] Đã tách trạng thái của hai API: **Scoped Values final từ Java 25**, **Structured Concurrency vẫn preview trong Java 27**.
- [ ] Biên dịch lại từ source khi nâng cấp và chạy test về nested rebinding, exception, cancellation và không rò request context.
- [ ] Chọn JDK/vendor/patch còn cập nhật bảo mật, không giữ Java 24 non-LTS chỉ để dùng Scoped Values.

**Kết luận:** `ScopedValue` được thiết kế để **bind ngữ cảnh trong một khoảng thực thi hữu hạn**; nested scope cho phép **rebind tạm thời**, và JVM/API **tự phục hồi binding trước đó** bất kể callback hoàn tất thành công hay ném exception. Từ Java 25, cơ chế này đã là API Java chuẩn. Khi dùng cùng tác vụ song song, cần tuân thủ quy tắc structured concurrency riêng của JDK đích để tránh context thoát phạm vi.

## Tài liệu tham khảo chính thức

- [JEP 487 — Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487) — trạng thái và thiết kế API ở JDK 24.
- [Java SE 24 — `ScopedValue<T>`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.html) — dynamic scope, per-thread binding, rebinding, unbound access và inheritance.
- [Java SE 24 — `ScopedValue.Carrier`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.Carrier.html) — `where`, `run`, `call`, restore cả khi exception và tính bất biến của Carrier.
- [Oracle JDK 24 — Scoped Values](https://docs.oracle.com/en/java/javase/24/core/scoped-values.html) — hướng dẫn preview đúng phiên bản.
- [JEP 506 — Scoped Values](https://openjdk.org/jeps/506) — chuẩn hóa trong Java 25.
- [Java SE 25 — `ScopedValue<T>`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html) — API final và các quy tắc còn áp dụng.
- [Java SE 25 — `ScopedValue.Carrier`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.Carrier.html) — `run/call` restoration, chained bindings.
- [Oracle JDK 25 — Scoped Values](https://docs.oracle.com/en/java/javase/25/core/scoped-values.html) — hướng dẫn cho bản API chính thức.
- [Java SE 26 — `ScopedValue<T>`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ScopedValue.html) — xác nhận hành vi nested rebinding và phạm vi.
- [Java SE 24 — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — inheritance, quy tắc fork và vòng đời task scope trên Java 24.
- [Java SE 27 — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — binding inheritance và API preview hiện hành.
- [Oracle Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — đối chiếu vòng đời JDK và chính sách cập nhật.
