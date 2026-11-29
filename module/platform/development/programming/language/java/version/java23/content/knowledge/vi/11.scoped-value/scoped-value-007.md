# Phạm vi động, ràng buộc lồng nhau và khôi phục giá trị

`ScopedValue` truyền một giá trị từ nơi gọi đến các phương thức được gọi sâu bên dưới mà không cần thêm tham số vào mọi phương thức trung gian. Giá trị được bind trong thời gian một thao tác `run()` hoặc `call()` thực thi. Phạm vi của binding đi theo chuỗi lời gọi thực tế trên luồng hiện tại; khi thao tác kết thúc bình thường hoặc ném exception, binding tự động trở về trạng thái trước đó.

Một phương thức có thể tạo binding mới cho cùng `ScopedValue` trong một thao tác lồng bên trong. Giá trị mới che giá trị bên ngoài trong phạm vi lồng đó. Khi thao tác trong kết thúc, giá trị bên ngoài được khôi phục. Cơ chế này gọi là *rebinding* và là nền tảng để tạo ngữ cảnh tạm thời như chuyển sang tenant, principal hoặc chế độ xử lý khác trong một phần công việc.

## Trạng thái và phiên bản

Scoped Values được preview trước khi trở thành API ổn định:

| Phiên bản Java | JEP | Trạng thái |
|---|---|---|
| Java 20 | JEP 429 | Incubator API |
| Java 21 | JEP 446 | Preview lần đầu |
| Java 22 | JEP 464 | Preview lần thứ hai |
| Java 23 | JEP 481 | Preview lần thứ ba |
| Java 24 | JEP 487 | Preview lần thứ tư |
| Java 25 | JEP 506 | Chính thức, không còn preview |
| Java 26 và Java 27 | — | API ổn định được kế thừa từ Java 25 |

`ScopedValue` thuộc `java.base`, package `java.lang`. Từ Java 25, các ví dụ `where()`, `run()` và `call()` trong bài không cần `--enable-preview`. Đây là API nên dùng khi cần truyền dữ liệu ngữ cảnh theo một chiều trong phạm vi thực thi có giới hạn.

`StructuredTaskScope` là chủ đề riêng của Structured Concurrency. Trong JDK 27, API này vẫn ở trạng thái preview; phần kế thừa binding sang tác vụ con ở cuối bài được đánh dấu rõ để tránh nhầm với tính năng ScopedValue đã ổn định.

## Phạm vi động là gì?

Phạm vi động (*dynamic scope*) được xác định bởi chuỗi phương thức thực sự được thực thi trong lúc một binding đang hoạt động. Nó khác với phạm vi từ vựng (*lexical scope*), vốn được xác định bởi vị trí khai báo trong mã nguồn.

Giả sử một request đi qua các phương thức:

```text
handleRequest()
    └── service()
          └── repository()
                └── writeAuditLog()
```

Nếu `handleRequest()` chạy bên trong `ScopedValue.where(REQUEST_ID, id).run(...)`, các phương thức `service()`, `repository()` và `writeAuditLog()` có thể đọc `REQUEST_ID.get()` trên cùng luồng, miễn là chúng có quyền truy cập đối tượng khóa `REQUEST_ID`. Các phương thức trung gian không cần nhận `requestId` làm tham số.

Phạm vi động bắt đầu khi `run()` hoặc `call()` bắt đầu thực thi thao tác được truyền vào. Nó kết thúc khi thao tác đó trả về hoặc ném exception. Chỉ gọi `where()` chưa tạo binding đang hoạt động; `where()` tạo một `Carrier` mô tả các ánh xạ, còn `run()`/`call()` mới thực thi thao tác với các ánh xạ ấy.

### Ví dụ: đọc ngữ cảnh từ phương thức được gọi sâu

```java
public final class DynamicScopeDemo {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    private DynamicScopeDemo() { }

    public static void main(String[] args) {
        ScopedValue.where(REQUEST_ID, "req-2048")
                .run(DynamicScopeDemo::handleRequest);

        System.out.println("Bound after request: " + REQUEST_ID.isBound());
    }

    private static void handleRequest() {
        service();
    }

    private static void service() {
        repository();
    }

    private static void repository() {
        writeAuditLog();
    }

    private static void writeAuditLog() {
        System.out.println("Audit request " + REQUEST_ID.get());
    }
}
```

Kết quả:

```text
Audit request req-2048
Bound after request: false
```

`writeAuditLog()` không nhận `requestId`, nhưng vẫn đọc được binding vì nó được gọi trong dynamic scope của `run()`. Khi `run()` kết thúc, khóa trở về trạng thái chưa bind trên luồng hiện tại.

## Rebinding: tạo binding mới trong phạm vi lồng

Giả sử request hiện tại đang chạy dưới người dùng `alice`. Trong một đoạn xử lý cần thực hiện thao tác bằng tài khoản dịch vụ `support-bot`. Có thể bind lại cùng khóa trong một `run()` lồng nhau:

```java
private static final ScopedValue<String> USER = ScopedValue.newInstance();

static void handleRequest() {
    ScopedValue.where(USER, "alice").run(() -> {
        System.out.println(USER.get()); // alice

        runAsService();

        System.out.println(USER.get()); // alice
    });
}

static void runAsService() {
    ScopedValue.where(USER, "support-bot").run(() -> {
        System.out.println(USER.get()); // support-bot
        writeAuditLog();
    });
}

static void writeAuditLog() {
    System.out.println("Audit user: " + USER.get());
}
```

Output:

```text
alice
support-bot
Audit user: support-bot
alice
```

Trong `runAsService()`, binding `support-bot` che binding `alice`. `writeAuditLog()` được gọi bên trong phạm vi lồng nên đọc `support-bot`. Sau khi `run()` bên trong kết thúc, binding `alice` của phạm vi ngoài được khôi phục tự động.

Rebinding không sửa giá trị đã bind ở phạm vi ngoài. Nó tạo một binding khác cho một đoạn thực thi lồng nhau. Không cần lưu giá trị cũ vào biến rồi tự gán lại bằng `finally`.

## Nhiều khóa trong cùng một phạm vi

Một thao tác có thể cần nhiều giá trị ngữ cảnh, chẳng hạn tenant và người dùng. Có thể tích lũy các ánh xạ trong một `Carrier`:

```java
private static final ScopedValue<String> TENANT = ScopedValue.newInstance();
private static final ScopedValue<String> USER = ScopedValue.newInstance();

static void processRequest() {
    ScopedValue.where(TENANT, "tenant-acme")
            .where(USER, "alice")
            .run(() -> {
                System.out.println(TENANT.get()); // tenant-acme
                System.out.println(USER.get());   // alice
                loadOrders();
            });
}

static void loadOrders() {
    System.out.printf("Load orders for %s in %s%n", USER.get(), TENANT.get());
}
```

`Carrier` là bất biến và thread-safe. Mỗi lần gọi `where()` trên một `Carrier` tạo một `Carrier` mới; đối tượng ban đầu không bị sửa. Nếu `Carrier` đã có mapping cho một khóa, `where()` tiếp theo trên chính `Carrier` đó thay mapping trong Carrier mới.

Điều này khác với rebinding ở dynamic scope:

- `carrier.where(KEY, value)` xây dựng một tập mapping mới trước khi thực thi thao tác.
- `ScopedValue.where(KEY, value).run(...)` bên trong một thao tác đang chạy tạo phạm vi động lồng và tạm thời che binding đang hoạt động.

Nên gom các trường liên quan vào một `record` bất biến rồi bind một ScopedValue nếu ngữ cảnh có nhiều thuộc tính:

```java
record RequestContext(String requestId, String tenantId, String userId) { }

private static final ScopedValue<RequestContext> CONTEXT =
        ScopedValue.newInstance();

static void handle(RequestContext context) {
    ScopedValue.where(CONTEXT, context).run(() -> service());
}

static void service() {
    RequestContext context = CONTEXT.get();
    repository(context.tenantId());
}
```

Javadoc lưu ý ScopedValue được thiết kế để dùng với số lượng khóa tương đối nhỏ. Một context object giúp giảm số khóa phải bind và gom dữ liệu cùng vòng đời vào một kiểu rõ ràng.

## Khôi phục binding khi thao tác kết thúc

`run()` và `call()` bảo đảm các binding trong Carrier được khôi phục khi thao tác kết thúc bình thường hoặc bằng exception. Nếu trước đó khóa chưa bind, sau khi thao tác kết thúc nó trở về trạng thái unbound. Nếu khóa đã có binding từ phạm vi ngoài, binding trước đó được khôi phục.

| Tình huống | Trạng thái sau khi thao tác kết thúc |
|---|---|
| Khóa chưa bind trước `run()` | Unbound |
| Khóa đang bind `outer`, thao tác lồng bind `inner` | Trở lại `outer` |
| `run()` trả về bình thường | Binding do `run()` thiết lập được gỡ |
| `run()` ném exception | Binding do `run()` thiết lập được gỡ; exception được truyền ra |
| `call()` trả về kết quả | Binding được gỡ/khôi phục, kết quả được trả về |
| `call()` ném exception | Binding được gỡ/khôi phục, exception được truyền ra |

### Khôi phục sau exception trong phạm vi lồng

```java
private static final ScopedValue<String> USER = ScopedValue.newInstance();

static void demonstrateExceptionRestore() {
    ScopedValue.where(USER, "alice").run(() -> {
        try {
            ScopedValue.where(USER, "temporary-user").run(() -> {
                System.out.println(USER.get()); // temporary-user
                throw new IllegalStateException("operation failed");
            });
        } catch (IllegalStateException ex) {
            System.out.println("Caught: " + ex.getMessage());
        }

        System.out.println(USER.get()); // alice
    });

    System.out.println(USER.isBound()); // false
}
```

Kết quả:

```text
temporary-user
Caught: operation failed
alice
false
```

Exception thoát khỏi `run()` bên trong, vì vậy binding `temporary-user` kết thúc. Vì exception được bắt bên trong phạm vi ngoài, thao tác ngoài tiếp tục với binding `alice`. Khi `run()` ngoài kết thúc, khóa trở về unbound.

### Dùng `call()` khi cần trả kết quả

```java
private static final ScopedValue<String> USER = ScopedValue.newInstance();

static String greeting() {
    return ScopedValue.where(USER, "alice")
            .call(() -> "Hello, " + USER.get());
}
```

`call()` trả về `Hello, alice`, sau đó binding `USER` được khôi phục như trước khi gọi. `CallableOp` cho phép thao tác trả kết quả và có thể ném exception; `call()` truyền exception đó ra ngoài sau khi phục hồi binding.

## Phân biệt unbound với binding có giá trị `null`

API cho phép `where(key, null)`, vì vậy một ScopedValue có thể đang bound nhưng giá trị là `null`. `get()` trả về giá trị đã bind; nếu key chưa bind, `get()` ném `NoSuchElementException`. Khi cần phân biệt hai trạng thái, dùng `isBound()`:

```java
private static final ScopedValue<String> OPTIONAL_LABEL =
        ScopedValue.newInstance();

ScopedValue.where(OPTIONAL_LABEL, null).run(() -> {
    System.out.println(OPTIONAL_LABEL.isBound()); // true
    System.out.println(OPTIONAL_LABEL.get() == null); // true
});

System.out.println(OPTIONAL_LABEL.isBound()); // false
```

`orElse(other)` trả về giá trị đã bind hoặc giá trị thay thế khi unbound; đối số `other` không được là `null`. Nếu thiếu binding là lỗi, dùng `get()` hoặc `orElseThrow()` thay vì tự tạo giá trị mặc định có thể che giấu lỗi luồng xử lý.

## Phạm vi động là per-thread

Binding của ScopedValue gắn với luồng hiện tại. Các lời gọi đồng bộ sâu bên dưới trên cùng luồng đọc được binding đang hoạt động. Việc tạo `Thread` mới, gửi tác vụ sang một `ExecutorService` hoặc chạy callback trên một executor không tự động truyền binding sang luồng đó.

JDK hỗ trợ kế thừa binding trong structured concurrency: khi `StructuredTaskScope` được mở trong lúc binding đang hoạt động, scope chụp các binding đó và các tác vụ con được fork trong scope có thể đọc chúng. Cấu trúc này giữ tác vụ con nằm trong vòng đời của thao tác cha. Tuy nhiên, `StructuredTaskScope` vẫn là preview trong JDK 27; chỉ phần ScopedValue tự thân là API ổn định. Nếu ứng dụng chưa chấp nhận API preview, hãy truyền context tường minh hoặc dùng cơ chế context propagation của framework.

Đối tượng được bind nên bất biến nếu được chia sẻ với nhiều tác vụ. ScopedValue kiểm soát vòng đời binding; nó không tự làm một object mutable trở nên thread-safe.

## Thực hành nên áp dụng

1. **Bind tại ranh giới thao tác.** Ví dụ, thiết lập request context ở đầu request hoặc principal ở đầu một đơn vị công việc.
2. **Giữ khóa có phạm vi truy cập phù hợp.** Thường khai báo `private static final ScopedValue<Context>`; đối tượng khóa là quyền truy cập vào dữ liệu đã bind.
3. **Dùng rebinding cho thay đổi tạm thời.** Bind lại cùng key trong `run()`/`call()` lồng nhau khi một phần công việc cần context khác; sau đó để API khôi phục giá trị ngoài.
4. **Không tự quản lý việc khôi phục.** Không cần `remove()` hoặc tự gán lại giá trị cũ; `run()` và `call()` xử lý cả normal exit lẫn exceptional exit.
5. **Gom context có liên quan.** Dùng `record` bất biến nếu có nhiều thuộc tính cùng vòng đời, thay vì tạo quá nhiều ScopedValue riêng.
6. **Ưu tiên dữ liệu bất biến.** Nếu giá trị được kế thừa trong structured tasks, mọi luồng đọc chung nên thấy một object bất biến hoặc có đồng bộ thích hợp.
7. **Không giả định binding tự truyền qua executor.** Xác định rõ ranh giới thread và cách truyền context cho tác vụ bất đồng bộ.
8. **Dùng tham số khi dữ liệu là đầu vào trực tiếp.** ScopedValue hữu ích cho ngữ cảnh xuyên nhiều lớp; nó không thay thế mọi tham số phương thức.
9. **Dùng `isBound()` khi null có ý nghĩa.** `get() == null` không đủ để kết luận key chưa bind.

## Biên dịch và chạy

ScopedValue là API chính thức từ Java 25. Ví dụ chỉ dùng `ScopedValue`, `Carrier`, `run()` và `call()` có thể biên dịch mà không bật preview:

```bash
javac --release 25 ScopedValueScopeDemo.java
java ScopedValueScopeDemo
```

Nếu dùng JDK 26 hoặc 27, thay mức `--release` bằng phiên bản tương thích dự án. Chỉ ví dụ có dùng `StructuredTaskScope` mới cần bật preview trên JDK 27; không bật preview cho các ví dụ ScopedValue thông thường.

## Tài liệu tham khảo

- [JEP 506: Scoped Values](https://openjdk.org/jeps/506) — hoàn tất Scoped Values trong Java 25.
- [ScopedValue — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html) — dynamic scope, per-thread binding, rebinding, null và API đọc giá trị.
- [ScopedValue.Carrier — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html) — Carrier bất biến, `where()`, `run()` và `call()`; bao gồm quy tắc khôi phục khi hoàn tất hoặc ném exception.
- [StructuredTaskScope — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — giới hạn và quy tắc kế thừa scoped-value binding sang subtasks; API vẫn preview.
