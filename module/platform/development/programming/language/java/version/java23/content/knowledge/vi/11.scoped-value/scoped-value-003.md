# Bài toán truyền ngữ cảnh xuyên qua chuỗi lời gọi

Trong một ứng dụng Java, dữ liệu của một yêu cầu thường cần được sử dụng ở nhiều tầng: bộ điều khiển nhận yêu cầu, service xử lý nghiệp vụ, repository truy cập dữ liệu và thành phần ghi log. Những dữ liệu như mã yêu cầu, người dùng hiện tại, tenant hoặc thông tin tracing có thể cần đến ở một phương thức nằm sâu trong chuỗi lời gọi.

Cách truyền trực tiếp là thêm dữ liệu đó vào tham số của mọi phương thức trung gian. Cách này rõ ràng nhưng có thể khiến nhiều chữ ký phương thức phải mang theo một tham số mà bản thân chúng không sử dụng. `ThreadLocal` từng được dùng để tránh việc truyền tham số qua nhiều tầng, nhưng có thể bị thay đổi từ bất kỳ mã nào có quyền truy cập và có thời gian sống gắn với thread. Với ngữ cảnh chỉ cần truyền một chiều từ nơi bắt đầu xử lý đến các lời gọi bên dưới trong một khoảng thời gian xác định, `ScopedValue` cung cấp mô hình phù hợp hơn.

`ScopedValue` là API chính thức từ Java 25 theo JEP 506 và tiếp tục ổn định trong Java 26. Tính năng này được giới thiệu trong quá trình phát triển Project Loom, qua các vòng preview từ Java 21 đến Java 24. Bài viết sử dụng API cuối cùng, không dùng các phương thức hoặc ví dụ chỉ tồn tại trong những bản preview cũ.

## 1. Vì sao truyền ngữ cảnh qua chuỗi lời gọi trở nên khó khăn?

Giả sử một yêu cầu cần mã `requestId` để ghi log tại tầng repository. Nếu truyền tham số tường minh, mỗi phương thức trung gian phải khai báo và chuyển tiếp tham số:

```java
Response handle(RequestContext context) {
    return orderService.loadOrders(context);
}

List<Order> loadOrders(RequestContext context) {
    return orderRepository.findOrders(context);
}

List<Order> findOrders(RequestContext context) {
    logger.info("requestId={}", context.requestId());
    return queryDatabase();
}
```

Cách viết này có ưu điểm là dependency được thể hiện rõ trong chữ ký phương thức. Tuy nhiên, nếu nhiều tầng chỉ chuyển tiếp `context` mà không đọc nó, chữ ký của chúng bị mở rộng vì một nhu cầu nằm ở tầng sâu hơn. Khi ngữ cảnh có thêm `tenantId`, `traceId`, `principal` hoặc locale, số lượng tham số có thể tiếp tục tăng.

Một lựa chọn khác là dùng `ThreadLocal` để lưu ngữ cảnh theo thread. Mã bên dưới có thể đọc dữ liệu mà không cần nhận tham số, nhưng phải tự quản lý thời điểm đặt và xóa giá trị. Nếu quên `remove()` trong môi trường thread pool, dữ liệu của yêu cầu trước có thể còn lại trên thread và bị đọc nhầm trong tác vụ tiếp theo.

`ScopedValue` giải quyết trường hợp truyền dữ liệu một chiều trong một phạm vi thực thi có giới hạn. Phương thức bắt đầu xử lý thiết lập binding; các phương thức được gọi trực tiếp hoặc gián tiếp có thể đọc giá trị bằng cùng một key. Khi phạm vi thực thi kết thúc, binding tự động được khôi phục.

## 2. `ScopedValue` hoạt động như một tham số ngầm định

Một `ScopedValue<T>` là một key có kiểu dữ liệu `T`. Key thường được khai báo `static final` để các phương thức trong cùng lớp hoặc nhóm lớp được phép truy cập có thể đọc ngữ cảnh.

Ví dụ sau truyền `RequestContext` từ điểm bắt đầu xử lý đến tầng repository mà không cần thêm tham số vào các phương thức trung gian:

```java
public class RequestContextDemo {
    private record RequestContext(String requestId, String userId) { }

    private static final ScopedValue<RequestContext> REQUEST_CONTEXT =
            ScopedValue.newInstance();

    public static void main(String[] args) {
        RequestContext context = new RequestContext("req-42", "user-17");
        System.out.println(handle(context));
    }

    private static String handle(RequestContext context) {
        return ScopedValue.where(REQUEST_CONTEXT, context)
                .call(RequestContextDemo::serviceLayer);
    }

    private static String serviceLayer() {
        return repositoryLayer();
    }

    private static String repositoryLayer() {
        RequestContext context = REQUEST_CONTEXT.get();
        return "request=" + context.requestId()
                + ", user=" + context.userId();
    }
}
```

Kết quả:

```text
request=req-42, user=user-17
```

`handle()` mở một phạm vi mới bằng `ScopedValue.where(...).call(...)`. Trong thời gian hàm `serviceLayer()` và các hàm được gọi từ nó thực thi, `REQUEST_CONTEXT.get()` trả về ngữ cảnh đã bind. `serviceLayer()` không cần biết `RequestContext` tồn tại; chỉ phương thức thực sự cần dữ liệu mới đọc key.

`ScopedValue` có thể được xem như một tham số ngầm định: dữ liệu đi theo chuỗi lời gọi trong phạm vi động, còn những phương thức không cần dữ liệu không phải thay đổi chữ ký.

## 3. Các thao tác chính của API

### Tạo key bằng `newInstance()`

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();
```

Key mới ban đầu chưa được bind trên bất kỳ thread nào. `ScopedValue` thuộc package `java.lang`, vì vậy không cần khai báo import.

### Bind dữ liệu bằng `where()`

`where(key, value)` tạo một `ScopedValue.Carrier` chứa ánh xạ giữa key và giá trị. Sau đó, gọi `run()` nếu thao tác không trả kết quả hoặc `call()` nếu thao tác cần trả kết quả:

```java
ScopedValue.where(REQUEST_ID, "req-100")
        .run(() -> processRequest());

String result = ScopedValue.where(REQUEST_ID, "req-101")
        .call(() -> loadResponse());
```

Có thể bind nhiều key trong cùng một carrier bằng cách nối nhiều lần gọi `where()`:

```java
private static final ScopedValue<String> CURRENT_TENANT =
        ScopedValue.newInstance();

ScopedValue.where(REQUEST_ID, "req-102")
        .where(CURRENT_TENANT, "tenant-a")
        .run(() -> processRequest());
```

`Carrier` là đối tượng bất biến và an toàn luồng. Mỗi lần gọi `where()` tạo một carrier mới với ánh xạ bổ sung hoặc thay thế mapping của key tương ứng.

### Đọc giá trị bằng `get()`

```java
String requestId = REQUEST_ID.get();
```

`get()` trả về giá trị đang bind cho thread hiện tại. Nếu key chưa được bind, phương thức ném `NoSuchElementException`. Vì vậy, chỉ gọi `get()` khi luồng thực thi bảo đảm binding đã tồn tại, hoặc kiểm tra trước bằng `isBound()`.

### Kiểm tra hoặc cung cấp giá trị dự phòng

```java
if (REQUEST_ID.isBound()) {
    log(REQUEST_ID.get());
}

String requestId = REQUEST_ID.orElse("background-task");
```

`orElse(value)` trả về giá trị đang bind hoặc giá trị dự phòng nếu key chưa được bind. `orElseThrow(...)` cho phép ném ngoại lệ do ứng dụng chỉ định khi thiếu binding:

```java
String requestId = REQUEST_ID.orElseThrow(
        () -> new IllegalStateException("Thiếu request context"));
```

Trong API ổn định từ Java 25, đối số dự phòng của `orElse()` không được là `null`.

## 4. Phạm vi động và binding lồng nhau

Binding của Scoped Value có phạm vi động (*dynamic scope*). Nó tồn tại trong thời gian thao tác được truyền cho `run()` hoặc `call()` thực thi, bao gồm các phương thức được gọi trực tiếp và gián tiếp trong thời gian đó.

Khi thao tác kết thúc bình thường hoặc ném ngoại lệ, binding tự động trở về trạng thái trước đó. Nếu trước đó key chưa được bind, nó trở lại trạng thái chưa bind. Lập trình viên không cần gọi `remove()`.

```java
private static final ScopedValue<String> CURRENT_USER =
        ScopedValue.newInstance();

static void demonstrateRebinding() {
    ScopedValue.where(CURRENT_USER, "alice").run(() -> {
        printCurrentUser(); // alice

        ScopedValue.where(CURRENT_USER, "service-account").run(() -> {
            printCurrentUser(); // service-account
        });

        printCurrentUser(); // alice
    });
}

static void printCurrentUser() {
    System.out.println(CURRENT_USER.get());
}
```

Binding bên trong tạm thời thay thế binding bên ngoài cho phần thực thi lồng nhau. Khi `run()` bên trong kết thúc, giá trị bên ngoài được khôi phục. Đây là cơ chế *rebinding*, hữu ích khi một tầng cần tạm thời thay đổi ngữ cảnh cho một thao tác con.

Phạm vi này không phải phạm vi từ vựng của dấu ngoặc nhọn trong mã nguồn. Nó được xác định bởi quá trình thực thi lời gọi bắt đầu từ `run()` hoặc `call()`. Một phương thức chỉ đọc được giá trị nếu nó có quyền truy cập vào key và được thực thi trong phạm vi binding tương ứng.

## 5. So sánh truyền tham số, `ThreadLocal` và `ScopedValue`

| Tiêu chí | Tham số phương thức | `ThreadLocal` | `ScopedValue` |
| --- | --- | --- | --- |
| Cách truy cập | Phải truyền qua chữ ký phương thức | Đọc theo thread hiện tại | Đọc qua key trong phạm vi binding |
| Khả năng thay đổi | Phụ thuộc kiểu và quyền truy cập của đối tượng | Có thể `set()` từ mọi mã có key | Binding không có thao tác `set()`; có thể rebinding trong phạm vi lồng nhau |
| Thời gian sống | Theo tham chiếu được truyền | Theo thread hoặc đến khi `remove()` | Theo phạm vi `run()` hoặc `call()` |
| Quản lý kết thúc | Theo logic của ứng dụng | Phải tự xóa khi cần | Tự khôi phục khi phạm vi kết thúc |
| Phù hợp nhất | Dependency trực tiếp, rõ ràng | Trạng thái mutable gắn với thread | Truyền ngữ cảnh một chiều, có thời hạn |

`ThreadLocal` vẫn là API Java hợp lệ và không bị deprecated. Nó vẫn có thể phù hợp với trạng thái mutable gắn riêng với thread. Tuy nhiên, với dữ liệu ngữ cảnh cần truyền từ caller đến callee mà không muốn cho mã phía dưới thay đổi binding, `ScopedValue` thường dễ kiểm soát hơn.

Một khác biệt quan trọng là thời gian sống. Thread pool tái sử dụng thread cho nhiều tác vụ; nếu một tác vụ đặt giá trị `ThreadLocal` mà không xóa, tác vụ tiếp theo có thể nhìn thấy dữ liệu cũ. Scoped Value được bind cho một phạm vi thực thi và tự khôi phục khi phạm vi đó kết thúc, giảm nguy cơ quên dọn dẹp.

Không nên thay mọi tham số phương thức bằng Scoped Value. Nếu một phương thức có dependency trực tiếp, được sử dụng ở ít tầng và cần thể hiện rõ trong API, truyền tham số vẫn là lựa chọn dễ đọc. Scoped Value hữu ích khi dữ liệu xuyên qua nhiều tầng trung gian mà các tầng đó không cần biết hoặc không cần xử lý dữ liệu ấy.

## 6. Giới hạn về thread và truyền ngữ cảnh bất đồng bộ

Binding của Scoped Value là theo từng thread. Trong một thread, các phương thức được gọi trong phạm vi binding có thể đọc giá trị. Một thread độc lập hoặc tác vụ chạy trên executor không tự động nhận binding chỉ vì nó được tạo trong lúc thread cha đang bind một Scoped Value.

### Kế thừa trong Structured Concurrency

Scoped Values hỗ trợ truyền binding đến các tác vụ con được tạo bằng `StructuredTaskScope`. Khi scope được mở, các binding hiện tại của thread sở hữu được chụp lại. Các thread chạy tác vụ được `fork()` trong scope kế thừa những binding đó. Scope bảo đảm thread cha không rời phạm vi trước khi các tác vụ con kết thúc.

Tuy nhiên, cần phân biệt trạng thái của hai API: `ScopedValue` đã ổn định từ Java 25, còn `StructuredTaskScope` vẫn là Preview trong Java 26 theo JEP 525. Nếu dự án dùng `StructuredTaskScope`, phải chấp nhận và bật preview tương ứng của JDK. Không nên mô tả toàn bộ cơ chế Structured Concurrency là API ổn định chỉ vì Scoped Values đã final.

Khi chia sẻ binding qua nhiều thread, bản thân giá trị nên là đối tượng bất biến. `ScopedValue` không làm cho đối tượng được bind trở thành bất biến sâu. Nếu giá trị là một object mutable, các thread vẫn có thể nhìn thấy thay đổi của object đó; khi cần chia sẻ trạng thái mutable, phải thiết kế đồng bộ phù hợp.

### Executor và thread độc lập

Với `ExecutorService`, `CompletableFuture` hoặc thread được tạo độc lập, hãy truyền ngữ cảnh tường minh hoặc bind lại trong tác vụ được gửi đi. Ví dụ:

```java
RequestContext captured = REQUEST_CONTEXT.get();

executor.execute(() ->
        ScopedValue.where(REQUEST_CONTEXT, captured)
                .run(() -> performBackgroundWork()));
```

Đoạn mã lấy ngữ cảnh trong thread hiện tại rồi tạo binding mới ngay bên trong tác vụ chạy trên executor. Việc gọi `executor.execute(...)` bên trong một `run()` đang bind Scoped Value không tự động truyền binding sang thread pool.

Không nên dùng Scoped Value như một kênh gửi kết quả ngược từ tác vụ con về caller. Nó phù hợp với dữ liệu một chiều từ phạm vi cha đến các lời gọi bên dưới. Kết quả, trạng thái thay đổi và thông điệp giữa các tác vụ vẫn cần cơ chế trả về, queue hoặc đồng bộ phù hợp.

## 7. Chọn dữ liệu nào để bind?

Scoped Value phù hợp với thông tin ngữ cảnh tương đối ổn định trong một thao tác:

- Mã yêu cầu (`requestId`) hoặc mã tương quan (`correlationId`).
- Danh tính người dùng đã xác thực hoặc principal bất biến.
- Mã tenant và thông tin định tuyến theo tenant.
- Ngữ cảnh tracing hoặc locale của yêu cầu.
- Metadata cần cho logging, auditing hoặc chính sách xử lý xuyên nhiều tầng.

Nên thiết kế kiểu dữ liệu ngữ cảnh bất biến, ví dụ dùng `record` với các thành phần cũng bất biến:

```java
record RequestContext(
        String requestId,
        String tenantId,
        String userId) { }
```

`record` giúp các thành phần không thể được gán lại sau khi tạo, nhưng không tự làm bất biến sâu những object mutable được tham chiếu bên trong. Khi context được chia sẻ qua nhiều thread, hãy dùng dữ liệu bất biến hoặc bảo vệ mọi truy cập mutable bằng đồng bộ phù hợp.

Một `ScopedValue` object cũng nên được xem là một capability hoặc key để truy cập dữ liệu. Chỉ mã có quyền truy cập key mới đọc được giá trị. Vì vậy, thường nên khai báo key là `private static final` trong lớp quản lý ngữ cảnh và cung cấp các phương thức truy cập có kiểm soát, thay vì công khai key cho toàn bộ ứng dụng.

Không nên bind một object mutable dùng làm kho trạng thái chung, một bộ tích lũy có nhiều nơi cập nhật, hoặc một tài nguyên cần truyền quyền sở hữu giữa các thread. Những nhu cầu đó cần thiết kế vòng đời và đồng bộ riêng.

## 8. Trạng thái theo phiên bản Java và lưu ý khi dùng mã hiện hành

Scoped Values đã trải qua các mốc phát triển sau:

| Phiên bản | JEP | Trạng thái |
| --- | --- | --- |
| Java 20 | JEP 429 | Incubator |
| Java 21 | JEP 446 | Preview lần đầu |
| Java 22 | JEP 464 | Preview lần thứ hai |
| Java 23 | JEP 481 | Preview lần thứ ba |
| Java 24 | JEP 487 | Preview lần thứ tư |
| Java 25 | JEP 506 | Chính thức, không cần bật preview |
| Java 26 | — | API ổn định |

Một số ví dụ trên mạng được viết cho các vòng preview cũ. Khi dùng JDK hiện đại, cần lưu ý:

- Từ Java 24, `callWhere()` và `runWhere()` đã bị loại bỏ. Dùng API fluent `ScopedValue.where(key, value).call(...)` hoặc `.run(...)`.
- Từ Java 25, `orElse(null)` không còn hợp lệ. Hãy cung cấp một giá trị dự phòng không null hoặc dùng `orElseThrow()`.
- Từ Java 25, không cần `--enable-preview` để dùng `ScopedValue`.
- Nếu dự án dùng mức biên dịch Java 23, Scoped Values vẫn là Preview lần thứ ba và phải bật preview. Không thể chỉ cài JDK mới hơn mà dùng cú pháp ổn định khi source/release level của dự án vẫn là 23.

Ví dụ lệnh khi thử nghiệm preview trên JDK 23:

```shell
javac --enable-preview --release 23 Main.java
java --enable-preview Main
```

Với JDK 25 hoặc mới hơn, dùng API chính thức mà không bật preview:

```shell
javac Main.java
java Main
```

## 9. Khi nào nên sử dụng Scoped Values?

| Tình huống | Hướng lựa chọn |
| --- | --- |
| Một vài phương thức cần cùng dữ liệu và dependency nên hiển thị rõ | Truyền tham số tường minh |
| Dữ liệu ngữ cảnh cần đi qua nhiều tầng gọi mà không cần thay đổi chữ ký trung gian | `ScopedValue` |
| Dữ liệu mutable riêng cho từng thread, có vòng đời gắn với thread | Có thể dùng `ThreadLocal` và quản lý vòng đời rõ ràng |
| Dữ liệu ngữ cảnh cần đến các tác vụ con trong Structured Concurrency | `ScopedValue` kết hợp `StructuredTaskScope`, lưu ý StructuredTaskScope vẫn Preview trong Java 26 |
| Tác vụ chạy trên executor hoặc thread độc lập | Truyền context tường minh hoặc bind lại trong tác vụ |
| Cần chia sẻ trạng thái mutable hoặc gửi kết quả giữa các thread | Dùng cơ chế đồng bộ, queue hoặc kiểu trả về phù hợp |

Scoped Values làm cho việc truyền ngữ cảnh một chiều qua chuỗi lời gọi trở nên có giới hạn và dễ dự đoán hơn. Hãy bind tại ranh giới xử lý, dùng kiểu context bất biến, giữ key trong phạm vi truy cập cần thiết và chỉ đọc giá trị trong phạm vi binding. Với những dependency trực tiếp, tham số phương thức vẫn là cách biểu đạt rõ ràng; với trạng thái mutable gắn với thread, `ThreadLocal` vẫn có chỗ dùng riêng.

## Tài liệu tham khảo

- [JEP 506: Scoped Values](https://openjdk.org/jeps/506) — trạng thái chính thức của tính năng trong Java 25.
- [ScopedValue (Java SE 26 API)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ScopedValue.html) — ngữ nghĩa binding, dynamic scope, rebinding, quyền truy cập key và giới hạn kế thừa giữa thread.
- [ScopedValue.Carrier (Java SE 26 API)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ScopedValue.Carrier.html) — cách kết hợp nhiều binding và thực thi bằng `run()` hoặc `call()`.
- [Oracle Java 26 Core Libraries Guide: Structured Concurrency](https://docs.oracle.com/en/java/javase/26/core/structured-concurrency.html) — vòng đời task scope và cách các tác vụ con kế thừa Scoped Value.
- [StructuredTaskScope (Java SE 26 API)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — trạng thái Preview và quy tắc kế thừa binding khi mở scope, fork tác vụ.
- [JDK 26 Preview API List](https://docs.oracle.com/en/java/javase/26/docs/api/preview-list.html) — xác nhận Structured Concurrency vẫn là Preview trong Java 26.
- [Oracle Java 25 Migration Guide: Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html) — xác nhận Scoped Values là thư viện chính thức từ Java 25.
