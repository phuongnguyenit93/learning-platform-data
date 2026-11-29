# JEP 487: Scoped Values, preview lần 4

> **Chương:** Scoped Values — **JAVA_VERSION_JAVA24**. Bài học giới thiệu cách truyền ngữ cảnh theo phạm vi thực thi bằng `ScopedValue`, phân tích **JEP 487 (Fourth Preview trong JDK 24)** và đối chiếu với cách dùng **đã chuẩn hóa từ JDK 25 theo JEP 506**. Kiến thức hỗ trợ thiết kế ứng dụng nhiều tác vụ, đặc biệt khi khai thác virtual threads và structured concurrency trong quá trình nâng cấp JDK.

**Trạng thái tính đến tháng 11/2026:** `ScopedValue` **chưa phải API chuẩn trong Java 24**: chương trình tham chiếu API cần bật `--enable-preview`. Từ **Java 25**, `ScopedValue` được chuẩn hóa và tiếp tục xuất hiện trong Javadoc Java 26–27, nên **không cần cờ preview chỉ để sử dụng Scoped Values** trên những JDK đó. Ngược lại, `StructuredTaskScope` trong các ví dụ truyền ngữ cảnh cho tác vụ con là **một API preview riêng**, có phiên bản và cú pháp thay đổi; không nhầm hai trạng thái.

## 1. Học được gì sau bài này?

Sau bài học, bạn có thể:

1. Giải thích vì sao ứng dụng cần **ngữ cảnh ngầm** (*implicit context*) và tại sao `ScopedValue` phù hợp với kiểu dữ liệu truyền **một chiều từ caller xuống các callee**.
2. Tạo key bằng `ScopedValue.newInstance()`; bind bằng `ScopedValue.where(...).run(...)` hoặc `.call(...)`; đọc bằng `get()`, `isBound()`, `orElse()` và `orElseThrow()`.
3. Phân biệt **phạm vi động của lời gọi** với phạm vi biến cục bộ hoặc thời gian sống của thread.
4. Hiểu **rebinding** trong phạm vi lồng nhau, tự động khôi phục binding dù xảy ra ngoại lệ và cách ghép nhiều key bằng `ScopedValue.Carrier`.
5. Phân biệt các binding độc lập theo thread với trường hợp tác vụ con **kế thừa trong structured concurrency**.
6. Nhận diện thay đổi API từ JDK 23 sang JDK 24 và trạng thái chuẩn hóa trong Java 25.
7. Đưa ra lựa chọn phù hợp giữa tham số tường minh, `ScopedValue` và `ThreadLocal`, đặc biệt khi dùng virtual threads.

**Điều kiện đầu vào:** Biết Java records/lambda cơ bản, có JDK 24 hoặc mới hơn, terminal và trình soạn thảo UTF-8. Các ví dụ chính chỉ cần JDK; bài mở rộng về `StructuredTaskScope` dùng thêm một preview API khác.

## 2. Vì sao cần Scoped Values?

Giả sử xử lý một HTTP request. Bạn cần mang theo `requestId` và `locale` qua nhiều lớp:

~~~text
HTTP handler(requestId, locale)
    └── OrderService.process(...)
          └── OrderRepository.find(...)
                └── DiagnosticLog.write(...)
~~~

Nếu dùng tham số tường minh, mọi phương thức trung gian phải khai báo và truyền tiếp dữ liệu, ngay cả khi nó không trực tiếp sử dụng. Điều này đôi khi gây nhiễu các API hoặc khó tích hợp callback do framework gọi.

Một `ScopedValue<T>` đóng vai trò như **key** của ngữ cảnh. Caller tạo **binding** tạm thời giữa key và value, sau đó chạy mã trong phạm vi đó. Những phương thức sâu hơn, **nếu có quyền truy cập cùng key**, có thể đọc giá trị mà không cần nhận một tham số mới. Binding chỉ tồn tại trong **phạm vi động** của thao tác.

~~~mermaid
flowchart TD
    A["Handler tạo context<br/>requestId = req-42"] --> B["ScopedValue.where(KEY, ctx)<br/>.run(...)"]
    B --> C["Service xử lý request"]
    C --> D["Repository / Logger<br/>KEY.get()"]
    D --> E["Kết thúc run"]
    E --> F["Khôi phục binding trước đó<br/>hoặc trở về unbound"]
~~~

### Phân biệt key, binding và giá trị

| Khái niệm | Ý nghĩa |
|---|---|
| `ScopedValue<RequestContext> CONTEXT` | **Key** có kiểu dữ liệu `RequestContext`; thường khai báo `private static final`. |
| `ScopedValue.newInstance()` | Tạo **key mới**, ban đầu chưa có binding trong bất kỳ thread nào. |
| `ScopedValue.where(CONTEXT, ctx)` | Tạo một `Carrier` mô tả ánh xạ key → value. Chưa kích hoạt binding cho thread. |
| `.run(() -> ...)` / `.call(() -> ...)` | **Kích hoạt binding trong thời gian chạy** tác vụ trên thread hiện tại và khôi phục khi kết thúc. |
| `CONTEXT.get()` | Đọc binding hiện có của key trong thread hiện tại; có thể bị chặn nếu chưa bind. |
| **Dynamic scope** | Phạm vi của toàn bộ các lời gọi thực thi bên trong `run`/`call`, không chỉ phần code viết trực tiếp trong lambda. |

**Một hiểu nhầm cần tránh:** `private static final ScopedValue<...> CONTEXT` có key tồn tại suốt vòng đời class, nhưng **giá trị bind không tồn tại suốt vòng đời class**. Nó chỉ có hiệu lực khi thread đang thực thi bên trong `run` hoặc `call` thích hợp.

## 3. Ví dụ cơ bản: request context đi qua nhiều phương thức

Tạo tệp **`ScopedRequestDemo.java`**:

~~~java
public final class ScopedRequestDemo {

    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    record RequestContext(String requestId, String locale) {}

    private static void handleRequest() {
        validate();
        saveOrder();
    }

    private static void validate() {
        System.out.println("Validate: " + CONTEXT.get().requestId());
    }

    private static void saveOrder() {
        log("Saved order");
    }

    private static void log(String message) {
        RequestContext ctx = CONTEXT.get();
        System.out.println(ctx.requestId() + " [" + ctx.locale()
                + "] " + message);
    }

    public static void main(String[] args) {
        RequestContext context =
                new RequestContext("req-42", "vi-VN");

        ScopedValue.where(CONTEXT, context).run(() -> {
            handleRequest();
        });

        System.out.println("Ngoài phạm vi: " + CONTEXT.isBound());
    }
}
~~~

Kết quả:

~~~text
Validate: req-42
req-42 [vi-VN] Saved order
Ngoài phạm vi: false
~~~

**Điểm quan trọng:**

- `validate()` và `log()` không có tham số `RequestContext` nhưng đọc được binding vì chúng chạy trên **cùng luồng gọi động**.
- `RequestContext` là `record` chỉ chứa `String`, giúp minh họa giá trị **bất biến**. Trong hệ thống thực, ưu tiên một context immutable và chỉ chứa dữ liệu cần thiết.
- Sau khi `run` kết thúc, binding mới được **gỡ khỏi scope**; `CONTEXT.isBound()` trả về `false` nếu trước đó không có binding ngoài.
- `ScopedValue` không tự động sao chép dữ liệu vào database, log hay thread khác.

### Lệnh biên dịch và chạy theo phiên bản

Trước tiên:

~~~shell
java --version
javac --version
~~~

**Đúng trên JDK 24 (JEP 487 preview):**

~~~shell
javac --enable-preview --release 24 ScopedRequestDemo.java
java --enable-preview ScopedRequestDemo
~~~

Hoặc chạy source-file mode:

~~~shell
java --enable-preview --source 24 ScopedRequestDemo.java
~~~

**Trên JDK 25 trở lên (JEP 506 đã chuẩn hóa):**

~~~shell
javac ScopedRequestDemo.java
java ScopedRequestDemo
~~~

Không cần thêm `--enable-preview` khi chương trình chỉ dùng `ScopedValue` và những API chuẩn khác trên Java 25+. Nếu project sử dụng **`StructuredTaskScope`**, vẫn phải theo cờ preview và hình dạng API của chính phiên bản JDK đó.

## 4. `run()` và `call()` khác nhau thế nào?

`ScopedValue.where(KEY, value)` trả về `ScopedValue.Carrier`. Carrier này có thể chạy hai loại thao tác:

| Phương thức | Kiểu tác vụ | Kết quả |
|---|---|---|
| `Carrier.run(Runnable)` | Không trả giá trị | Trả `void`, khôi phục binding khi xong. |
| `Carrier.call(ScopedValue.CallableOp<R, X>)` | Trả về một giá trị, có thể ném ngoại lệ | Trả `R`, chuyển tiếp ngoại lệ được ném và khôi phục binding. |

Ví dụ `call`:

~~~java
public class ScopedCallDemo {
    private static final ScopedValue<String> USER =
            ScopedValue.newInstance();

    private static String greet() {
        return "Xin chào " + USER.get();
    }

    public static void main(String[] args) {
        String greeting = ScopedValue.where(USER, "Linh")
                .call(ScopedCallDemo::greet);

        System.out.println(greeting);
        System.out.println(USER.orElse("<chưa bind>"));
    }
}
~~~

Đầu ra:

~~~text
Xin chào Linh
<chưa bind>
~~~

Một số tài liệu trước JDK 24 dùng `ScopedValue.runWhere(...)` và `ScopedValue.callWhere(...)`. Đây là cú pháp từ các vòng preview cũ (ví dụ Java 23), **không sử dụng trong mã Java 24/25+**. Kể từ JEP 487, cách diễn đạt phù hợp là **`ScopedValue.where(key, value).run(...)`** hoặc **`.call(...)`**, và cú pháp này tiếp tục có trong API chuẩn Java 25.

## 5. Đọc một binding và xử lý trường hợp chưa bind

API đọc hiện hành:

~~~java
T value = KEY.get();
boolean bound = KEY.isBound();
T fallback = KEY.orElse(otherValue);
T strict = KEY.orElseThrow(
        () -> new IllegalStateException("Thiếu request context"));
~~~

Ví dụ độc lập:

~~~java
import java.util.NoSuchElementException;

public class ScopedLookupDemo {
    private static final ScopedValue<String> TRACE_ID =
            ScopedValue.newInstance();

    private static void show() {
        System.out.println("isBound = " + TRACE_ID.isBound());
        System.out.println("orElse = " + TRACE_ID.orElse("none"));

        try {
            System.out.println("get = " + TRACE_ID.get());
        } catch (NoSuchElementException ex) {
            System.out.println("get: chưa có binding");
        }
    }

    public static void main(String[] args) {
        show();
        ScopedValue.where(TRACE_ID, "trace-1").run(
                ScopedLookupDemo::show);
        show();
    }
}
~~~

Kết quả:

~~~text
isBound = false
orElse = none
get: chưa có binding
isBound = true
orElse = trace-1
get = trace-1
isBound = false
orElse = none
get: chưa có binding
~~~

**Lưu ý `null`:** `ScopedValue.where(KEY, null)` là một binding **hợp lệ** theo Javadoc. Khi bind `null`, `isBound()` vẫn trả `true` và `get()` có thể trả `null`. Vì vậy, không dùng phép kiểm tra `KEY.get() != null` để kết luận “có binding”; dùng `isBound()`. Trong ứng dụng thực, nên hạn chế bind `null` khi có thể để giảm nhập nhằng ý nghĩa.

## 6. Rebinding: tạm thay ngữ cảnh trong scope lồng nhau

Một key có thể được bind lại cho **phạm vi con**. Trong phạm vi đó, `KEY.get()` đọc binding **gần nhất theo dynamic scope**; khi thoát, giá trị ở scope bao ngoài được khôi phục.

Tạo **`ScopedRebindingDemo.java`**:

~~~java
public class ScopedRebindingDemo {
    private static final ScopedValue<String> ROLE =
            ScopedValue.newInstance();

    private static void printRole(String point) {
        System.out.println(point + ": " + ROLE.get());
    }

    public static void main(String[] args) {
        ScopedValue.where(ROLE, "reader").run(() -> {
            printRole("Ngoài");

            ScopedValue.where(ROLE, "admin").run(() -> {
                printRole("Trong");
            });

            printRole("Quay lại");
        });

        System.out.println("Sau tất cả: " + ROLE.isBound());
    }
}
~~~

Kết quả:

~~~text
Ngoài: reader
Trong: admin
Quay lại: reader
Sau tất cả: false
~~~

Sơ đồ:

~~~text
Chưa bind
└── where(ROLE, "reader").run(...)
    ├── ROLE.get() → "reader"
    └── where(ROLE, "admin").run(...)
        └── ROLE.get() → "admin"
    └── ROLE.get() → "reader"
Chưa bind
~~~

**Rebinding khác mutation:** Không có câu lệnh `ROLE.set("admin")`. Mã trong scope con **không sửa** binding ở scope cha; nó chỉ tạo **binding mới tạm thời**, sau đó tự động trở về giá trị cũ. Tuy nhiên, nếu **value là một object mutable**, chính object vẫn có thể bị sửa. Vì vậy, cách dùng an toàn thường là bind record, chuỗi hoặc object bất biến.

### Dùng rebinding cho việc gì?

Rebinding hữu ích khi cần:

- Đổi locale chỉ trong một bước xuất báo cáo.
- Đặt một correlation ID khác cho tác vụ phụ nhưng tự khôi phục correlation ID cha.
- Thử cấu hình cụ thể trong test mà không sửa dữ liệu toàn cục.

**Không nên** coi việc rebinding một key chứa vai trò người dùng như một phương thức nâng quyền. Quyết định phân quyền phải dựa trên cơ chế xác thực/ủy quyền phù hợp; tránh cho code không tin cậy truy cập key hoặc tự thiết lập ngữ cảnh đặc quyền.

## 7. Ghép nhiều giá trị bằng `ScopedValue.Carrier`

`ScopedValue.Carrier` là đối tượng immutable chứa một hoặc nhiều ánh xạ key/value. `where(...)` trả về carrier mới và có thể nối tiếp:

~~~java
import java.util.Locale;

public class ScopedCarrierDemo {
    private static final ScopedValue<String> TRACE_ID =
            ScopedValue.newInstance();
    private static final ScopedValue<Locale> LOCALE =
            ScopedValue.newInstance();

    private static String message() {
        return TRACE_ID.get() + " / " + LOCALE.get().toLanguageTag();
    }

    public static void main(String[] args) {
        String result = ScopedValue
                .where(TRACE_ID, "trace-24")
                .where(LOCALE, Locale.forLanguageTag("vi-VN"))
                .call(ScopedCarrierDemo::message);

        System.out.println(result);
        System.out.println(TRACE_ID.isBound()); // false
        System.out.println(LOCALE.isBound());   // false
    }
}
~~~

Kết quả:

~~~text
trace-24 / vi-VN
false
false
~~~

Với `Carrier.where`, nếu cùng key xuất hiện lại, ánh xạ sau cùng thay thế ánh xạ cũ **trong carrier mới**. Carrier chưa gọi `run`/`call` thì **không làm thay đổi binding đang hoạt động**.

| API | Tác dụng |
|---|---|
| `ScopedValue.where(A, a)` | Khởi tạo Carrier chứa ánh xạ `A → a`. |
| `carrier.where(B, b)` | Tạo Carrier mới thêm `B → b`. |
| `carrier.run(...)` | Áp dụng tất cả ánh xạ khi thực thi tác vụ, không trả kết quả. |
| `carrier.call(...)` | Áp dụng tất cả ánh xạ, trả kết quả từ tác vụ. |
| `carrier.get(A)` | Đọc giá trị đã lưu trong Carrier, **khác** với đọc binding động từ `A.get()`. |

Trong hệ thống có nhiều thuộc tính ngữ cảnh, cân nhắc gói chúng vào **một record bất biến** rồi bind qua một `ScopedValue<RequestContext>`; số lượng key thường nên giữ ở mức vừa phải. API được thiết kế để đọc hiệu quả, nhưng không có quy tắc “càng nhiều scoped value càng nhanh”.

## 8. Binding tự động khôi phục cả khi có ngoại lệ

`run` và `call` đảm bảo scope được rời khỏi **cả khi thao tác hoàn thành bình thường lẫn khi nó ném ngoại lệ**. Ví dụ:

~~~java
public class ScopedExceptionDemo {
    private static final ScopedValue<String> TRACE =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        ScopedValue.where(TRACE, "outer").run(() -> {
            try {
                ScopedValue.where(TRACE, "inner").run(() -> {
                    System.out.println("Trong: " + TRACE.get());
                    throw new IllegalStateException("Lỗi thử nghiệm");
                });
            } catch (IllegalStateException ex) {
                System.out.println("Catch: " + ex.getMessage());
            }

            System.out.println("Sau catch: " + TRACE.get());
        });

        System.out.println("Cuối chương trình: " + TRACE.isBound());
    }
}
~~~

Kết quả:

~~~text
Trong: inner
Catch: Lỗi thử nghiệm
Sau catch: outer
Cuối chương trình: false
~~~

Ở đây, ngoại lệ từ scope con được ném ra ngoài; binding `inner` biến mất đúng lúc scope đó kết thúc. Sau khi `catch`, binding `outer` vẫn còn cho phần code nằm trong scope cha. Sau khi scope cha kết thúc, key trở lại unbound.

Đây là lợi ích quan trọng so với cách tự quản lý một `ThreadLocal` bằng `set` và `remove`: bạn không cần nhớ viết logic dọn binding thủ công trong `finally` cho mỗi lời gọi. Tuy vậy, `ScopedValue` không thay thế việc đóng kết nối, rollback giao dịch hoặc quản lý tài nguyên bằng `try-with-resources`.

## 9. Virtual threads và tính độc lập giữa các request

Một key `static final` có thể được chia sẻ giữa nhiều threads, nhưng **binding là riêng theo thread đang thực thi**. Hai virtual threads độc lập có thể bind cùng key với hai giá trị khác nhau:

~~~java
public class ScopedVirtualThreadsDemo {
    private static final ScopedValue<String> TRACE =
            ScopedValue.newInstance();

    private static Runnable task(String id) {
        return () -> ScopedValue.where(TRACE, id).run(() -> {
            System.out.println(Thread.currentThread().isVirtual()
                    + " / " + TRACE.get());
        });
    }

    public static void main(String[] args)
            throws InterruptedException {
        Thread a = Thread.ofVirtual().start(task("A"));
        Thread b = Thread.ofVirtual().start(task("B"));

        a.join();
        b.join();

        System.out.println("Main bound: " + TRACE.isBound());
    }
}
~~~

Bạn có thể thấy:

~~~text
true / A
true / B
Main bound: false
~~~

Hai dòng đầu có thể **đổi thứ tự**, nhưng virtual thread của `A` không đọc nhầm binding của `B`. Điều này rất hữu ích cho request context, telemetry và trace ID trong máy chủ phục vụ nhiều yêu cầu đồng thời.

**Một giới hạn quan trọng:** Thread mới tạo tự do bằng `Thread.ofVirtual().start(...)` hoặc `new Thread(...)` **không tự động kế thừa scoped-value bindings** từ thread đang tạo nó. Ví dụ trên hoạt động vì **mỗi thread tự bind** trong hàm `task`. Việc truyền binding sang **tác vụ con có cấu trúc** là một cơ chế riêng ở phần tiếp theo.

## 10. Kế thừa ngữ cảnh vào tác vụ con với StructuredTaskScope

Scoped Values cho phép truyền context đến child threads trong **structured concurrency**: khi mở task scope, runtime ghi nhận các binding của thread hiện tại; những subtask được `fork` trong scope có thể kế thừa chúng. Parent không rời task scope trước khi các subtask được giải quyết/đóng đúng cách.

~~~mermaid
flowchart TD
    A["Parent thread<br/>bind TRACE = trace-123"] --> B["Mở StructuredTaskScope<br/>ghi nhận binding"]
    B --> C["fork subtask 1<br/>TRACE.get() = trace-123"]
    B --> D["fork subtask 2<br/>TRACE.get() = trace-123"]
    C --> E["join / close"]
    D --> E
    E --> F["Parent rời binding scope<br/>TRACE trở lại trạng thái trước đó"]
~~~

### Ví dụ dành cho JDK 24: cả hai API đều preview

Tạo **`ScopedChildren24.java`**:

~~~java
import java.util.concurrent.StructuredTaskScope;

public class ScopedChildren24 {
    private static final ScopedValue<String> TRACE =
            ScopedValue.newInstance();

    private static String child() {
        return TRACE.get();
    }

    public static void main(String[] args) throws Exception {
        String result = ScopedValue.where(TRACE, "trace-24").call(() -> {
            try (var scope =
                    new StructuredTaskScope.ShutdownOnFailure()) {

                var first = scope.fork(ScopedChildren24::child);
                var second = scope.fork(ScopedChildren24::child);

                scope.join().throwIfFailed();
                return first.get() + " | " + second.get();
            }
        });

        System.out.println(result);
    }
}
~~~

Chạy **đúng trên JDK 24**:

~~~shell
javac --enable-preview --release 24 ScopedChildren24.java
java --enable-preview ScopedChildren24
~~~

Đầu ra:

~~~text
trace-24 | trace-24
~~~

Code này sử dụng đồng thời **JEP 487 (Scoped Values, preview lần 4)** và **JEP 499 (Structured Concurrency, preview lần 4)**. Hai API có vòng đời riêng: khi chuyển sang Java 25, Scoped Values đã chuẩn, nhưng **Structured Concurrency vẫn preview (JEP 505)** và **API tạo scope đã thay đổi**.

### Ví dụ thích hợp với Java 25: `StructuredTaskScope.open()`

Trong **JDK 25**, thay cách tạo và join scope tương ứng phiên bản, ví dụ tệp **`ScopedChildren25.java`**:

~~~java
import java.util.concurrent.StructuredTaskScope;

public class ScopedChildren25 {
    private static final ScopedValue<String> TRACE =
            ScopedValue.newInstance();

    private static String child() {
        return TRACE.get();
    }

    public static void main(String[] args) throws Exception {
        String result = ScopedValue.where(TRACE, "trace-25").call(() -> {
            try (var scope = StructuredTaskScope.open()) {
                var first = scope.fork(ScopedChildren25::child);
                var second = scope.fork(ScopedChildren25::child);
                scope.join();
                return first.get() + " | " + second.get();
            }
        });
        System.out.println(result);
    }
}
~~~

Chạy bằng JDK 25:

~~~shell
javac --enable-preview --release 25 ScopedChildren25.java
java --enable-preview ScopedChildren25
~~~

Mặc dù `ScopedValue` **không còn preview** trong Java 25, ví dụ này vẫn cần `--enable-preview` vì **`StructuredTaskScope` còn preview**.

**Hạn chế cần ghi nhớ:**

- Mở task scope khi binding đang có hiệu lực, sau đó `fork` các subtask trong đúng scope đó. Việc `fork` có thể kiểm tra rằng binding tại thời điểm fork phù hợp với binding khi mở scope.
- Subtask có thể tạo **binding lồng mới** cho chính nó; việc đó không sửa binding trong parent hoặc subtask khác.
- Nếu tự tạo thread không theo `StructuredTaskScope`, không mặc định nó kế thừa context.
- Dữ liệu được kế thừa nên là **immutable**, hoặc mọi thao tác với object mutable phải được đồng bộ phù hợp.
- Không giữ task scope chưa đóng khi phạm vi binding kết thúc; API có cơ chế phát hiện **structure violation** trong những trường hợp nhất định.

> **Lưu ý cập nhật:** Cú pháp `new StructuredTaskScope.ShutdownOnFailure()` của JDK 24 là một phần thiết kế **preview cũ của Structured Concurrency**, không phải mẫu mặc định dùng trên Java 25+. Khi nâng cấp, đối chiếu Javadoc `StructuredTaskScope` theo **đúng JDK chạy**.

## 11. So sánh ScopedValue, ThreadLocal và tham số tường minh

| Tiêu chí | Tham số phương thức | `ScopedValue` | `ThreadLocal` |
|---|---|---|---|
| Ai nhận dữ liệu? | Phương thức nào khai báo tham số | Những lời gọi trong dynamic scope có quyền truy cập key | Mã biết đối tượng `ThreadLocal` trong thread |
| Cách cập nhật | Truyền giá trị khác qua lời gọi | **Rebind** trong scope lồng | `set(...)` thay giá trị đang gắn với thread |
| Vòng đời | Theo đối tượng/biến và lời gọi | **Tự động kết thúc theo `run`/`call`** | Thường kéo dài đến `remove()` hoặc vòng đời thread |
| Nguy cơ dữ liệu cũ trong thread pool | Thấp nếu truyền tường minh | Thấp khi dùng đúng scope | Có nếu quên `remove()` trên thread tái sử dụng |
| Child threads | Phải truyền bằng tham số/capture | Kế thừa có cấu trúc qua `StructuredTaskScope` | `InheritableThreadLocal` có cơ chế riêng và giới hạn |
| Trạng thái một chiều | Caller cung cấp binding; callee đọc | **Phù hợp** | Có thể bị callee thay bằng `set` |
| JDK tối thiểu trong bài | Java cơ bản | **JDK 24 preview / JDK 25+ chuẩn** | API lâu đời |

**Dùng tham số tường minh** khi dữ liệu là một phần quan trọng của hợp đồng hàm hoặc chỉ truyền qua vài lớp.

**Dùng `ScopedValue`** khi dữ liệu là ngữ cảnh của một tác vụ: request ID, locale, logging correlation, metadata tracing; một caller xác định ngữ cảnh, nhiều phương thức sâu hơn chỉ **đọc**.

**Dùng `ThreadLocal`** khi thật sự cần trạng thái mutable gắn với thread hoặc tích hợp một thư viện hiện có thiết kế theo `ThreadLocal`. Không phải mọi `ThreadLocal` đều nên tự động chuyển đổi; cần kiểm tra việc cập nhật, dọn dẹp, vòng đời thread và cấu trúc tác vụ trước khi thay.

### Scoped Values có phải kho lưu trữ bảo mật không?

**Không.** Một key `ScopedValue` có thể đóng vai trò *capability* trong thiết kế API nếu phạm vi truy cập key được giữ hẹp, nhưng bản thân nó **không thực hiện xác thực, phân quyền hay mã hóa dữ liệu**. Dữ liệu nhạy cảm cần chính sách truy cập và lưu trữ riêng.

`ScopedValue<T>` không bắt buộc `T` bất biến về mặt ngôn ngữ. Việc chia sẻ object mutable qua các threads là trách nhiệm đồng bộ của ứng dụng. Không dùng `ScopedValue` làm cách tránh mọi vấn đề dữ liệu đồng thời.

## 12. Bẫy thường gặp và cách xử lý

| Hiện tượng hoặc giả định sai | Nguyên nhân | Cách xử lý |
|---|---|---|
| `NoSuchElementException` khi gọi `KEY.get()` | Chưa có binding trong thread hiện tại | Chỉ gọi ở trong `run`/`call`, hoặc dùng `isBound`, `orElse`, `orElseThrow`. |
| Có binding ở parent nhưng child thread không thấy | Tự tạo `Thread`/`Executor` nằm ngoài cơ chế kế thừa có cấu trúc | Truyền context tường minh hoặc dùng `StructuredTaskScope` đúng phiên bản. |
| Sau `run` không đọc được giá trị | Binding tự hết khi dynamic scope kết thúc | Đọc trong scope; dùng `call` trả kết quả cần thiết ra ngoài. |
| `runWhere`/`callWhere` báo không tồn tại | Dùng API từ JDK 23 hoặc hướng dẫn preview cũ | Chuyển sang `ScopedValue.where(...).run(...)` hoặc `.call(...)`. |
| JDK 24 báo preview disabled | Thiếu cờ compile/run preview cho `ScopedValue` | `javac --enable-preview --release 24` và `java --enable-preview`. |
| JDK 25 chạy ví dụ `StructuredTaskScope` không được | Structured Concurrency vẫn preview và API thay đổi từ JDK 24 | Dùng `StructuredTaskScope.open()` và cờ preview của JDK 25. |
| Giá trị `KEY.get()` là `null` dù `isBound()` trả `true` | Binding có thể trỏ tới `null` | Tránh dùng null làm sentinel, kiểm tra `isBound()` khi cần. |
| “Rebinding không sửa value” nhưng dữ liệu vẫn đổi | Value là một object mutable và bị sửa nội dung | Ưu tiên immutable record/value, đồng bộ nếu cần chia sẻ mutable object. |
| Một static `ScopedValue` bị cho là “global request context” | Key là static nhưng binding vẫn gắn với thread/scope | Bind riêng cho từng request, không dùng key lưu một object mutable toàn cục. |
| Đo thấy chậm khi có rất nhiều key | Cache per-thread giới hạn, truy cập nhiều key có thể kém hiệu quả | Gom thuộc tính liên quan trong record ngữ cảnh, đo tải trước khi tinh chỉnh runtime. |
| Chạy ví dụ Java 24 với JDK 23 | Phiên bản và chữ ký API preview khác | Dùng JDK đúng mục tiêu; không giả định preview có binary compatibility giữa các bản. |
| Có ngoại lệ, tưởng binding bị rò rỉ | Hiểu nhầm vòng đời | Binding khôi phục khi rời `run`/`call`; kiểm tra tài nguyên khác (connection, file handle) nếu vẫn rò rỉ. |

## 13. Kiểm thử thiết kế Scoped Values

Một bộ kiểm tra tối thiểu nên bao phủ:

1. **Unbound:** `KEY.isBound() == false` trước khi gọi `where(...).run`; `KEY.get()` khi chưa bind phải ném `NoSuchElementException`.
2. **Bound:** Trong `run`, key trả đúng giá trị; sau `run` key trở lại trạng thái cũ.
3. **Rebinding:** Outer là `A`, inner là `B`; kết thúc inner phải đọc lại `A`.
4. **Exception:** Inner ném ngoại lệ, outer vẫn đọc được binding cha sau `catch`; sau outer trở lại unbound.
5. **Isolation:** Hai virtual threads tự bind `A` và `B`; không có giao thoa dữ liệu, không phụ thuộc thứ tự scheduler.
6. **Child inheritance:** Subtasks được fork bởi `StructuredTaskScope` trong binding có thể đọc context; đóng scope đúng quy tắc trước khi thoát binding.
7. **Value mutability:** Với context mutable, kiểm tra thread-safety; ưu tiên immutable.
8. **Phiên bản:** Biên dịch trên JDK 24 với preview, JDK 25+ không preview cho các ví dụ chỉ dùng `ScopedValue`; riêng code StructuredTaskScope dùng compiler và cờ theo từng phiên bản.

### Bài tập 1: Correlation ID

Viết `ScopedValue<String> TRACE_ID`; bind `"trace-007"` trong handler, gọi xuyên qua `service()` và `repository()`. Xác minh logger trong repository đọc cùng ID, còn mã chạy bên ngoài handler không có binding.

### Bài tập 2: Context có nhiều thuộc tính

Tạo:

~~~java
record RequestContext(String requestId, String locale, String tenant) {}
~~~

Gói vào một `ScopedValue<RequestContext>`. Dùng `call(...)` để trả về thông điệp từ một phương thức sâu hơn. Thử thay locale bằng rebinding `RequestContext` mới rồi kiểm tra binding ban đầu được phục hồi.

### Bài tập 3: Lỗi và dọn dẹp

Trong outer scope, tạo inner scope rồi ném `IllegalArgumentException`. Viết `catch` và khẳng định `KEY.get()` ở outer vẫn mang giá trị cũ.

### Bài tập 4: Virtual threads và structured concurrency

Dùng ví dụ `ScopedVirtualThreadsDemo` để chứng minh thread tự bind không giao thoa. Nếu có JDK 24 và đã bật preview, dùng `ScopedChildren24` để chứng minh kế thừa có cấu trúc. Nếu có JDK 25, dùng `ScopedChildren25` với các cờ tương ứng. Giải thích vì sao không nên thay `StructuredTaskScope` bằng một thread độc lập rồi giả định binding tự truyền.

### Bài tập 5: Chọn cơ chế

Với 3 luồng dữ liệu khác nhau — tham số phép tính, request ID và cache mutable theo thread — giải thích khi nào dùng tham số, `ScopedValue` hoặc `ThreadLocal`. Nêu hậu quả nếu chọn sai và đưa ra kế hoạch kiểm thử sau khi nâng cấp JDK.

**Tiêu chí hoàn thành:** Bạn giải thích được key/binding/dynamic scope, chạy đúng ví dụ `run`/`call`, dự đoán kết quả rebinding và ngoại lệ, phân biệt thread isolation với structured inheritance, và nêu chính xác vì sao Scoped Values **preview trong JDK 24 nhưng chuẩn từ JDK 25**.

## 14. Ghi nhớ khi áp dụng thực tế

- **JEP 487** là **Scoped Values — Fourth Preview trong Java 24**, không phải lần đầu xuất hiện `ScopedValue`; các bản preview trước có thể có API khác.
- Cú pháp tiếp tục có giá trị là **`ScopedValue.where(KEY, value).run(...)`** hoặc **`.call(...)`**; tránh sao chép `runWhere/callWhere` từ tài liệu JDK 23.
- `ScopedValue` phù hợp với **ngữ cảnh immutable truyền một chiều**, scope tự dọn ngay cả khi ngoại lệ, và không cho phép callee tùy ý `set` binding.
- Binding là **riêng theo thread**, chỉ được kế thừa tự động trong các cơ chế **structured** được hỗ trợ. Không gán khả năng kế thừa này cho mọi thread hoặc executor.
- Từ **Java 25 (JEP 506)**, `ScopedValue` đã **chuẩn hóa**. `StructuredTaskScope` trong ví dụ tác vụ con vẫn có trạng thái/cú pháp riêng theo JDK; kiểm tra đúng Javadoc khi nâng cấp.
- Với môi trường vận hành lâu dài, nên chọn **dòng JDK còn được hỗ trợ**, biên dịch và kiểm thử trên chính JDK đích. Không coi bytecode/API preview của Java 24 là hợp đồng tương thích lâu dài.

## 15. Tài liệu tham khảo chính thức

1. OpenJDK, [JEP 487: Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487) — mục tiêu và trạng thái preview trong JDK 24.
2. Oracle, [`ScopedValue` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.html) — tạo key, bind, đọc, rebinding, phạm vi động và inheritance trong preview lần 4.
3. Oracle, [`ScopedValue.Carrier` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.Carrier.html) — chuỗi `where`, `run`, `call` và ánh xạ immutable.
4. Oracle, [Scoped Values — JDK 24 Core Libraries](https://docs.oracle.com/en/java/javase/24/core/scoped-values.html) — hướng dẫn tính năng preview.
5. Oracle, [JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) — xác nhận JEP 487 là Fourth Preview.
6. OpenJDK, [JEP 506: Scoped Values](https://openjdk.org/jeps/506) — chuẩn hóa từ JDK 25.
7. Oracle, [`ScopedValue` — Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html) — xác nhận API chuẩn, cú pháp `where/run/call` và inheritance.
8. Oracle, [`ScopedValue` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html) — đối chiếu API vẫn còn được dùng trên JDK hiện hành.
9. Oracle, [`StructuredTaskScope` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) và [Java SE 25](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — sự khác nhau của preview API khi truyền context đến subtasks.
10. Oracle, [`ScopedValue` — Java SE 23](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/lang/ScopedValue.html) — tham chiếu lịch sử để nhận diện `runWhere`/`callWhere` trong ví dụ cũ, **không dùng làm mẫu API mới**.
