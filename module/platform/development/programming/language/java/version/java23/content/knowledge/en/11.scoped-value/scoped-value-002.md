# Phần thực hành dùng `ScopedValue` chính thức của Java 25 trở lên

## Mục tiêu

Sau bài này, bạn có thể:

- Tạo một `ScopedValue` và bind giá trị bằng `ScopedValue.where(...).run(...)` hoặc `call(...)`.
- Đọc giá trị trong các phương thức được gọi trực tiếp hoặc gián tiếp trong dynamic scope.
- Dùng `Carrier` để bind nhiều giá trị, lồng binding và hiểu cơ chế khôi phục binding bên ngoài.
- Chọn `get()`, `isBound()`, `orElse()` hoặc `orElseThrow()` theo yêu cầu.
- Sử dụng Scoped Values với virtual threads mà không dựa vào cơ chế preview.
- Phân biệt API ổn định từ JDK 25 với các ví dụ cũ và Structured Concurrency vẫn đang preview.

## Trạng thái tính năng trong Java hiện đại

`ScopedValue` cho phép một phương thức truyền dữ liệu đến các phương thức ở sâu hơn trong call chain mà không cần thêm tham số vào mọi phương thức trung gian. Dữ liệu được bind trong một khoảng thực thi có giới hạn; các phương thức được gọi trong khoảng đó có thể đọc giá trị nếu chúng có quyền truy cập vào đối tượng `ScopedValue` tương ứng.

Scoped Values đã trải qua giai đoạn incubator ở JDK 20, bốn lần preview từ JDK 21 đến JDK 24 và được hoàn tất bằng JEP 506 trong JDK 25. Từ JDK 25, API thuộc `java.lang` là API ổn định, không cần `--enable-preview`.

| Phiên bản | JEP | Trạng thái |
|---|---|---|
| JDK 20 | JEP 429 | Incubator với tên Scoped Values. |
| JDK 21 | JEP 446 | Preview lần đầu. |
| JDK 22 | JEP 464 | Preview lần hai. |
| JDK 23 | JEP 481 | Preview lần ba. |
| JDK 24 | JEP 487 | Preview lần bốn; API được làm theo hướng fluent qua `Carrier`. |
| JDK 25 trở đi | JEP 506 | API ổn định. |

Vì API đã thay đổi trong các vòng preview, khi nâng cấp mã cũ cần chú ý các ví dụ dùng `runWhere(...)` hoặc `callWhere(...)`. Đây là các phương thức của những bản preview trước và không thuộc API ổn định hiện hành. Cách viết hiện tại là `ScopedValue.where(key, value).run(...)` hoặc `.call(...)`.

## Tạo một ScopedValue

`ScopedValue<T>` là một key có kiểu. Ban đầu key chưa được bind trong bất kỳ thread nào. Cách khai báo thường dùng là một field `private static final`:

```java
private static final ScopedValue<String> USER_ID =
    ScopedValue.newInstance();
```

`newInstance()` tạo một key mới. Từ thời điểm đó, code có quyền truy cập vào key có thể đọc giá trị khi key đang được bind trong thread hiện tại.

Nên giữ key ở phạm vi hẹp, thường là `private static final` trong lớp sở hữu ngữ cảnh. Đối tượng `ScopedValue` hoạt động như một capability: code phải có quyền truy cập key mới đọc được giá trị. Không công khai key nếu không muốn mọi phần của ứng dụng có thể truy cập ngữ cảnh đó.

## Bind giá trị với `run()` và `call()`

`ScopedValue.where(key, value)` tạo một `ScopedValue.Carrier` chứa mapping giữa key và value. Gọi `run(...)` khi thao tác không trả về kết quả; gọi `call(...)` khi thao tác cần trả về kết quả.

```java
private static final ScopedValue<String> USER_ID =
    ScopedValue.newInstance();

static void writeAuditLog() {
    System.out.println("Audit user: " + USER_ID.get());
}

static void handleRequest() {
    ScopedValue.where(USER_ID, "user-42")
               .run(() -> writeAuditLog());
}
```

Trong thời gian `run` thực thi, `writeAuditLog()` và các phương thức mà nó gọi có thể đọc `USER_ID`. Khi `run` kết thúc, binding được khôi phục về trạng thái trước đó. Nếu trước đó key chưa được bind, nó trở lại trạng thái chưa bind.

Với thao tác cần trả về giá trị, dùng `call`:

```java
static String currentUser() {
    return USER_ID.get();
}

static String handleRequest() {
    return ScopedValue.where(USER_ID, "user-42")
                      .call(() -> "Handled by " + currentUser());
}
```

`call` trả về kết quả của lambda. Cả `run` và `call` đều khôi phục binding khi thao tác kết thúc bình thường hoặc ném exception; không cần tự gọi `remove()` hay viết `finally` để xóa binding.

## Ví dụ thực hành: truyền request context qua nhiều lớp

Trong một ứng dụng web, nhiều lớp có thể cần biết request ID và user ID để ghi log, kiểm tra quyền hoặc truy vấn dữ liệu. Nếu truyền hai giá trị này qua mọi phương thức trung gian, chữ ký của nhiều phương thức sẽ phải thay đổi. Scoped Value cho phép bind một object ngữ cảnh ở điểm vào request rồi đọc ở các phương thức sâu hơn.

```java
public class RequestContextDemo {
    record RequestContext(String requestId, String userId) {}

    private static final ScopedValue<RequestContext> REQUEST_CONTEXT =
        ScopedValue.newInstance();

    static String handle(String requestId, String userId) {
        var context = new RequestContext(requestId, userId);

        return ScopedValue.where(REQUEST_CONTEXT, context)
                          .call(() -> controller());
    }

    static String controller() {
        return service();
    }

    static String service() {
        var context = REQUEST_CONTEXT.get();
        return "request=" + context.requestId()
            + ", user=" + context.userId();
    }

    public static void main(String[] args) {
        System.out.println(handle("req-100", "alice"));
        System.out.println(REQUEST_CONTEXT.isBound());
    }
}
```

Kết quả:

```text
request=req-100, user=alice
false
```

`handle` tạo context và bind nó trước khi gọi controller. Controller gọi service mà không cần nhận context làm tham số. Service đọc context thông qua key. Sau khi `call` kết thúc, `REQUEST_CONTEXT.isBound()` ở `main` trả về `false` vì binding chỉ tồn tại trong dynamic scope của lời gọi `call`.

Đây là cách phù hợp cho request metadata, trace ID, thông tin người dùng đã xác thực hoặc locale của một thao tác. Các giá trị nên được đóng gói trong một record hoặc object bất biến để dễ quản lý.

## Đọc giá trị: `get`, `isBound`, `orElse` và `orElseThrow`

Các phương thức đọc có mục đích khác nhau:

| Phương thức | Hành vi |
|---|---|
| `get()` | Trả về giá trị đang bind trong thread hiện tại; ném `NoSuchElementException` nếu key chưa bind. |
| `isBound()` | Kiểm tra key có đang bind trong thread hiện tại hay không. |
| `orElse(other)` | Trả về giá trị đang bind hoặc giá trị mặc định nếu chưa bind. |
| `orElseThrow(supplier)` | Trả về giá trị đang bind hoặc ném exception do supplier tạo ra. |

Ví dụ:

```java
static String currentUserOrGuest() {
    return USER_ID.orElse("guest");
}

static String requireUser() {
    return USER_ID.orElseThrow(
        () -> new IllegalStateException("No user is bound")
    );
}
```

Chọn `get()` khi binding là điều kiện bắt buộc và thiếu binding thể hiện lỗi luồng xử lý. Chọn `orElse()` khi có giá trị mặc định hợp lệ. Chọn `orElseThrow()` khi muốn thông báo lỗi nghiệp vụ cụ thể. `isBound()` hữu ích khi một nhánh xử lý thực sự cần phân biệt có binding hay không.

## Bind nhiều giá trị bằng `Carrier`

`Carrier` gom nhiều mapping trước khi chạy một thao tác. Phương thức `where(...)` của Carrier trả về một Carrier mới; Carrier là immutable và thread-safe.

```java
private static final ScopedValue<String> USER_ID =
    ScopedValue.newInstance();
private static final ScopedValue<String> TRACE_ID =
    ScopedValue.newInstance();

static void process() {
    System.out.println(USER_ID.get());
    System.out.println(TRACE_ID.get());
}

static void handle() {
    var bindings = ScopedValue.where(USER_ID, "alice")
                              .where(TRACE_ID, "trace-2026-001");

    bindings.run(() -> process());
}
```

Carrier không thay đổi khi gọi `where` lần tiếp theo. Điều này giúp có thể xây dựng trước một tập mapping rồi dùng nó với `run` hoặc `call`. Không nên tạo quá nhiều ScopedValue riêng lẻ nếu các giá trị thường được truyền cùng nhau; gom các trường liên quan vào một record context thường dễ quản lý hơn.

## Lồng binding và khôi phục giá trị trước đó

Scoped Values hỗ trợ rebinding trong dynamic scope lồng nhau. Khi một key đã được bind, code bên trong có thể bind key đó sang giá trị mới cho một lời gọi con. Khi lời gọi con kết thúc, giá trị bên ngoài được khôi phục.

```java
private static final ScopedValue<String> REGION =
    ScopedValue.newInstance();

static void showRegion() {
    System.out.println(REGION.get());
}

static void nestedExample() {
    ScopedValue.where(REGION, "apac").run(() -> {
        showRegion(); // apac

        ScopedValue.where(REGION, "eu").run(() -> {
            showRegion(); // eu
        });

        showRegion(); // apac
    });
}
```

Binding bên trong chỉ có hiệu lực trong lời gọi lồng nhau. Khi `run` bên trong kết thúc, binding quay lại `apac`; khi `run` bên ngoài kết thúc, key trở lại trạng thái chưa bind. Cơ chế khôi phục cũng hoạt động khi lambda ném exception.

## Làm việc với virtual threads

ScopedValue binding thuộc về thread hiện tại. Nó hoạt động với platform thread và virtual thread; khi một virtual thread thực thi trong dynamic scope, code trên call chain của chính virtual thread đó có thể đọc giá trị.

Không giả định một binding tự động được truyền sang mọi thread hoặc mọi tác vụ của executor. Nếu tự tạo task bằng `ExecutorService` hoặc virtual thread thông thường, hãy bind context ngay bên trong task:

```java
record RequestContext(String requestId) {}

private static final ScopedValue<RequestContext> REQUEST =
    ScopedValue.newInstance();

static void processRequest() {
    System.out.println(REQUEST.get().requestId());
}

static void submitTask(RequestContext context) throws InterruptedException {
    Thread worker = Thread.ofVirtual().start(() ->
        ScopedValue.where(REQUEST, context).run(() -> processRequest())
    );

    worker.join();
}
```

Ở đây, virtual thread tự bind context trước khi gọi `processRequest`. Đây là cách rõ ràng để truyền dữ liệu khi dùng virtual thread độc lập.

Javadoc Java 27 mô tả cơ chế kế thừa binding khi tạo child thread bằng `StructuredTaskScope`. Tuy nhiên, `StructuredTaskScope` vẫn được đánh dấu preview trong JDK 27. Nếu dự án yêu cầu chỉ dùng API ổn định, không phụ thuộc cơ chế preview này; hãy bind rõ ràng bên trong task như ví dụ trên. Khi một phiên bản JDK tương lai hoàn tất Structured Concurrency, có thể đánh giá lại theo Javadoc của chính phiên bản đó.

Khi chia sẻ giá trị giữa các thread, object được bind nên bất biến. `ScopedValue` làm cho binding có phạm vi và chỉ đọc qua API của nó, nhưng không tự biến object được bind thành immutable. Một record có field tham chiếu đến `ArrayList` vẫn có thể chứa một danh sách mutable.

## So sánh ScopedValue với ThreadLocal

| Tiêu chí | `ScopedValue` | `ThreadLocal` |
|---|---|---|
| Mục tiêu chính | Truyền dữ liệu một chiều từ caller xuống callee trong một dynamic scope. | Lưu dữ liệu gắn với từng thread; có thể đọc và cập nhật. |
| Thay đổi binding | Không có `set`; tạo binding qua `Carrier.run/call`. | Có `set`, `get`, `remove`. |
| Vòng đời | Tự khôi phục khi `run/call` kết thúc, kể cả khi có exception. | Có thể tồn tại lâu hơn tác vụ nếu không dọn dẹp. |
| Phạm vi | Theo thread và dynamic scope. | Theo thread. |
| Dữ liệu phù hợp | Context bất biến như request metadata, identity, trace ID. | Trạng thái mutable thực sự gắn với thread khi có nhu cầu rõ ràng. |

ScopedValue thường phù hợp hơn khi chỉ cần truyền context theo một chiều, đặc biệt trong ứng dụng dùng nhiều virtual threads. ThreadLocal vẫn có chỗ dùng cho trạng thái mutable gắn với thread; không nên thay thế máy móc khi mã thực sự cần cập nhật giá trị theo vòng đời thread.

## Nguyên tắc thiết kế và lỗi thường gặp

- **Bind ở ranh giới thao tác:** đặt `where(...).run/call(...)` tại điểm vào request, transaction hoặc tác vụ để dynamic scope phản ánh đúng vòng đời nghiệp vụ.
- **Giữ key ở phạm vi cần thiết:** dùng `private static final` khi nhiều lớp trong cùng một module cần đọc context; tránh công khai key rộng hơn yêu cầu bảo mật.
- **Ưu tiên object bất biến:** record là lựa chọn tốt để đóng gói nhiều giá trị liên quan, nhưng phải bảo đảm các component cũng có đặc tính bất biến phù hợp.
- **Không dùng ScopedValue như biến có thể cập nhật:** không có `set` hay `remove`; khi cần context khác trong lời gọi con, dùng rebinding qua một Carrier mới.
- **Không đọc ngoài scope:** `get()` ném `NoSuchElementException` nếu chưa bind. Chọn `orElse` hoặc `orElseThrow` khi cần xử lý trạng thái chưa bind.
- **Không giả định tự động truyền sang executor:** bind lại trong task nếu task chạy trên thread khác và không thuộc cơ chế kế thừa có cấu trúc.
- **Không dùng ví dụ preview cũ:** bỏ `runWhere`/`callWhere` và kiểm tra import, chữ ký API theo JDK 25 trở lên.
- **Không bind quá nhiều key rời rạc:** gộp các giá trị thường đi cùng nhau vào một record để call site rõ ràng và tránh lạm dụng ScopedValue.

## Kết luận

ScopedValue là API ổn định từ JDK 25, phù hợp để truyền context bất biến xuống các phương thức trong một dynamic scope mà không phải chuyển tiếp tham số qua mọi tầng gọi. Tạo key bằng `newInstance`, bind bằng `where(...).run/call`, đọc bằng `get` hoặc các phương thức kiểm tra mặc định, và để runtime khôi phục binding khi thao tác kết thúc. Với virtual thread độc lập, bind context trong task; không dựa vào StructuredTaskScope khi dự án chỉ chấp nhận API stable vì tính năng đó vẫn preview trong JDK 27. Đây là cách dùng thực tế phù hợp với Java hiện đại.

## Tài liệu tham khảo

- [JEP 506: Scoped Values](https://openjdk.org/jeps/506) — hoàn tất Scoped Values trong JDK 25.
- [Java SE 27 API — `ScopedValue`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html) — hợp đồng API, dynamic scope, per-thread binding, rebinding, inheritance và các phương thức đọc.
- [Java SE 27 API — `ScopedValue.Carrier`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.Carrier.html) — `where`, `run`, `call`, tính immutable và thread-safe của Carrier.
- [JEP 487: Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487) — thay đổi preview cuối cùng trong JDK 24, trước khi API được hoàn tất.
- [Oracle JDK 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) — xác nhận Scoped Values được đưa vào JDK 25.
