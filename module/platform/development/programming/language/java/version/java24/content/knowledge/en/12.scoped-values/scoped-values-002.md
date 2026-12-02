# Tạo `ScopedValue` và ràng buộc bằng `where(...).run(...)`

## 1. Scoped Values giải quyết vấn đề gì?

Trong ứng dụng Java, thông tin như **request ID**, **tenant ID**, ngữ cảnh quan sát hoặc cấu hình của một lượt xử lý thường được truyền qua nhiều tầng:

```text
HTTP handler → service → repository → hàm ghi log
       |           |           |
    requestId   requestId   requestId
```

Nếu mọi phương thức đều truyền `requestId` dưới dạng tham số, chữ ký có thể dài và những tầng trung gian buộc phải biết dữ liệu mà chúng không thực sự sử dụng. `ScopedValue<T>` cho phép **ràng buộc một khóa với một giá trị trong phạm vi lời gọi động**, để các phương thức được gọi trực tiếp hoặc gián tiếp bên trong phạm vi đó có thể đọc giá trị bằng `get()`.

**Ví dụ hình dung:** Thay vì truyền `requestId` qua từng tầng, handler mở một phạm vi với `ScopedValue.where(REQUEST_ID, "req-42").run(...)`. Service và repository có thể đọc cùng giá trị trong lúc xử lý request. Khi `run` kết thúc, binding được **gỡ tự động**, kể cả khi có ngoại lệ.

Đây là một cách **truyền dữ liệu một chiều từ caller đến callee**, phù hợp với context chỉ đọc. Nó không phải biến toàn cục có thể thay đổi tùy ý, không phải khóa đồng bộ và không thay thế việc truyền tham số rõ ràng trong mọi API.

### Trạng thái tính năng và lựa chọn JDK hiện nay

Trong module **`JAVA_VERSION_JAVA24`**, Scoped Values là một khả năng cần phân biệt rõ phiên bản, tương tự cách phân biệt các tính năng Java 24 đã chuẩn hóa (Stream Gatherers, Class-File API, cải tiến virtual threads) với các cơ chế thử nghiệm hoặc phụ thuộc phiên bản.

| Phiên bản | Trạng thái Scoped Values | Cách sử dụng cho bài này |
| --- | --- | --- |
| **Java 24** | **JEP 487 – Fourth Preview** | Dùng `ScopedValue.newInstance()` và `ScopedValue.where(...).run(...)`, bật `--enable-preview` khi biên dịch/chạy. |
| **Java 25** | **JEP 506 – chuẩn hóa chính thức** | Giữ cú pháp `where(...).run(...)`; không cần preview cho Scoped Values. |
| **Java 26 và JDK mới hơn có API này** | API `java.lang.ScopedValue` được duy trì | Dùng API chính thức; đối chiếu Javadoc phiên bản đang triển khai. |

> **Lưu ý đến tháng 11/2026:** JDK 24 là bản **non-LTS** cũ và đã qua chu kỳ cập nhật thông thường của Oracle; với dự án mới cần hỗ trợ lâu dài, ưu tiên một JDK được hỗ trợ như **Java 25 LTS**. Kiến thức về binding qua `where(...).run(...)` vẫn có giá trị. Tránh dùng lại các ví dụ API thử nghiệm từ các vòng preview cũ như `runWhere(...)` hoặc `callWhere(...)`: các phương thức tiện ích này không còn là cách gọi hiện hành ở Java 24/25.

## 2. Ba thao tác cốt lõi: tạo khóa, binding, đọc giá trị

`ScopedValue` nằm trong `java.lang`, nên không cần import tường minh.

```java
// 1. Tạo một khóa, ban đầu chưa gắn với giá trị nào.
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

// 2. Ràng buộc khóa với một giá trị cho thời gian chạy của Runnable.
ScopedValue.where(REQUEST_ID, "req-42").run(() -> {
    // 3. Đọc giá trị bên trong phạm vi đã ràng buộc.
    System.out.println(REQUEST_ID.get()); // req-42
});
```

Đây là **đoạn minh họa**; dòng khai báo field nằm trong một class, còn `where(...).run(...)` nằm trong phương thức. Chương trình độc lập ở mục 3 có đủ cấu trúc để biên dịch.

Các thành phần có vai trò khác nhau:

| Thành phần | Ý nghĩa thực tế |
| --- | --- |
| `ScopedValue.newInstance()` | Tạo một **khóa** `ScopedValue<T>`. Bản thân lệnh này **chưa gắn giá trị** cho thread nào. |
| `ScopedValue.where(KEY, value)` | Tạo một **`ScopedValue.Carrier`** mô tả ánh xạ khóa → giá trị; riêng lệnh này **chưa mở phạm vi binding**. |
| `Carrier.run(Runnable)` | Thực thi `Runnable` **trên thread hiện tại** với các binding của carrier được kích hoạt. |
| `KEY.get()` | Đọc giá trị của binding hiện hành trong thread đang thực thi; ném `NoSuchElementException` nếu không được bind. |
| `KEY.isBound()` | Kiểm tra khóa có binding trên thread hiện tại hay không. |
| `KEY.orElse(fallback)` | Trả giá trị hiện hành khi đã bind; nếu chưa bind, trả `fallback`. |

**Thứ tự rất quan trọng:**

```text
Tạo key:              REQUEST_ID.isBound() = false
Tạo Carrier:          chưa làm KEY.isBound() thành true
Carrier.run bắt đầu: KEY.isBound() = true
Trong helper:         KEY.get() đọc giá trị đang bind
Carrier.run kết thúc: KEY.isBound() trở lại false
```

*Dynamic scope* là **chuỗi lời gọi xảy ra trong khi `run` đang thực thi**. Không phải mọi lệnh viết cùng một file, cùng class hay cùng package đều tự động nhìn thấy giá trị.

## 3. Ví dụ hoàn chỉnh: request ID đi qua nhiều lớp lời gọi

Tạo tệp **`ScopedValueRunDemo.java`**:

```java
public class ScopedValueRunDemo {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    private static void log(String message) {
        System.out.printf("[%s] %s%n",
                REQUEST_ID.orElse("NO-REQUEST"), message);
    }

    private static void repository() {
        log("repository đọc dữ liệu");
    }

    private static void service() {
        log("service xử lý");
        repository();
    }

    private static void handler() {
        log("handler bắt đầu");
        service();
    }

    public static void main(String[] args) {
        System.out.println("Trước run: " + REQUEST_ID.isBound());

        ScopedValue.where(REQUEST_ID, "req-42")
                .run(ScopedValueRunDemo::handler);

        System.out.println("Sau run: " + REQUEST_ID.isBound());
        log("đã kết thúc request");
    }
}
```

### Chạy bằng **JDK 24** (Scoped Values vẫn là preview)

```bash
java -version
javac -version
javac --enable-preview --release 24 ScopedValueRunDemo.java
java --enable-preview ScopedValueRunDemo
```

Hai lệnh `java -version` và `javac -version` phải xác nhận **nhánh 24** nếu muốn kiểm thử đúng preview Java 24. Kết quả mong đợi:

```text
Trước run: false
[req-42] handler bắt đầu
[req-42] service xử lý
[req-42] repository đọc dữ liệu
Sau run: false
[NO-REQUEST] đã kết thúc request
```

Không phương thức nào trong `service` hoặc `repository` nhận `requestId` làm tham số; chúng đọc qua **cùng khóa `REQUEST_ID`** trong phạm vi lời gọi.

### Chạy trên **JDK 25 LTS** hoặc phiên bản mới còn hỗ trợ

Ví dụ này vẫn dùng cùng API. Khi chạy với chính JDK 25:

```bash
javac --release 25 ScopedValueRunDemo.java
java ScopedValueRunDemo
```

**Không bật `--enable-preview` chỉ để dùng Scoped Values** trên JDK 25 trở lên. Những tính năng khác (ví dụ một phiên bản `StructuredTaskScope` còn preview) vẫn có yêu cầu cờ riêng. `--release 24 --enable-preview` dùng với compiler JDK 25 **không phải** cách để biên dịch lại preview Java 24: preview chỉ áp dụng cho phiên bản của compiler đang chạy.

## 4. `where(...).run(...)` là binding theo thời gian, không phải phép gán

Xét ví dụ:

```java
var carrier = ScopedValue.where(REQUEST_ID, "req-99");

// Chưa mở binding trên thread hiện tại.
System.out.println(REQUEST_ID.isBound()); // false

carrier.run(() -> {
    System.out.println(REQUEST_ID.get()); // req-99
});

System.out.println(REQUEST_ID.isBound()); // false
```

`ScopedValue.where(...)` tạo một **Carrier bất biến**. `run(...)` mới tạo phạm vi ràng buộc động. Một carrier có thể được dùng để chạy nhiều operation; mỗi lần gọi `run` có vòng đời binding riêng.

### Nơi nào nhìn thấy binding?

| Thao tác | Có đọc được `REQUEST_ID` đang bind không? |
| --- | --- |
| Đọc trực tiếp trong lambda truyền cho `run` | **Có** |
| Hàm được lambda gọi, rồi các hàm phía sâu hơn | **Có**, nếu cùng thread trong phạm vi động |
| Lệnh chạy **sau** khi `run` đã trả về | **Không**, trừ khi có binding bên ngoài |
| Một thread khác tự khởi tạo bằng `new Thread(...)` hoặc `Thread.startVirtualThread(...)` | **Không tự kế thừa** chỉ nhờ được tạo bên trong `run` |
| Thread con do `StructuredTaskScope.fork(...)` hợp lệ tạo và quản lý | **Có thể kế thừa** binding của scope theo quy tắc structured concurrency; API scope tùy phiên bản |

**Tránh nhầm `ScopedValue` với biến static thông thường:** field `REQUEST_ID` có thể là `static final`, nhưng **giá trị được bind có phạm vi theo thread và cuộc gọi**, không trở thành một giá trị chung toàn chương trình.

## 5. Đọc an toàn: `get`, `isBound`, `orElse` và `orElseThrow`

`get()` là cách đọc thuận tiện **khi chắc chắn** đã có binding. Bên ngoài `run`, `get()` ném `java.util.NoSuchElementException`:

```java
if (REQUEST_ID.isBound()) {
    System.out.println(REQUEST_ID.get());
} else {
    System.out.println("Không có request hiện hành");
}
```

Khi có giá trị mặc định hợp lý, dùng:

```java
String label = REQUEST_ID.orElse("NO-REQUEST");
```

Nếu thiếu binding phải là **lỗi nghiệp vụ**, nên báo lỗi rõ ràng:

```java
String required = REQUEST_ID.orElseThrow(
        () -> new IllegalStateException("Thiếu request context"));
```

| API | Khi có binding | Khi chưa bind |
| --- | --- | --- |
| `get()` | Trả giá trị | `NoSuchElementException` |
| `isBound()` | `true` | `false` |
| `orElse("unknown")` | Trả giá trị | `"unknown"` |
| `orElseThrow(...)` | Trả giá trị | Ném ngoại lệ do supplier cung cấp |

**Binding bằng `null` có ý nghĩa riêng:** `ScopedValue.where(KEY, null).run(...)` là cú pháp được cho phép trong Javadoc Java 24/25. Trong phạm vi này `KEY.isBound()` là **`true`**, còn `KEY.get()` trả về **`null`**. Vì vậy không nên dùng `KEY.get() == null` để suy ra “chưa bind”.

Để viết mã dễ hiểu và tương thích khi nâng cấp, **nên dùng giá trị context khác null** (record, chuỗi hoặc đối tượng bất biến). Tránh dựa vào `orElse(null)` của preview Java 24: đối số `null` từng được cho phép nhưng quy tắc tham số của `orElse` thay đổi khi API chính thức trong Java 25; dùng một fallback không null hoặc `isBound()` để thể hiện ý định.

## 6. Ràng buộc lồng nhau: `where` mới tạm che binding cũ

Scoped Values cho phép **rebind**: trong một `run` đang có binding, gọi `where(KEY, newValue).run(...)` để tạo một binding mới, có thời gian sống **chỉ bằng lời gọi lồng bên trong**.

```java
private static final ScopedValue<String> ROLE =
        ScopedValue.newInstance();

static void nestedExample() {
    System.out.println(ROLE.isBound()); // false

    ScopedValue.where(ROLE, "viewer").run(() -> {
        System.out.println(ROLE.get()); // viewer

        ScopedValue.where(ROLE, "admin").run(() -> {
            System.out.println(ROLE.get()); // admin
        });

        System.out.println(ROLE.get()); // viewer
    });

    System.out.println(ROLE.isBound()); // false
}
```

Đây là một **đoạn minh họa nằm trong class**, không phải file chạy độc lập. Cấu trúc quan sát:

```text
Ngoài phạm vi:   ROLE chưa bind
  scope outer:   ROLE = viewer
    scope inner: ROLE = admin
  về outer:      ROLE = viewer
Ngoài phạm vi:   ROLE chưa bind
```

**Rebinding không phải mutation** của biến `ScopedValue` hoặc giá trị của binding ngoài. Nó là **phạm vi mới**, kết thúc sẽ khôi phục binding trước đó. Do đó `static final ScopedValue<T>` vẫn phù hợp.

### Khi operation ném ngoại lệ

`run` **khôi phục binding khi hoàn thành bình thường hoặc bất thường**, vì vậy không cần `finally` để gọi `remove()` như với `ThreadLocal`:

```java
try {
    ScopedValue.where(ROLE, "editor").run(() -> {
        System.out.println(ROLE.get()); // editor
        throw new IllegalStateException("Lỗi xử lý");
    });
} catch (IllegalStateException e) {
    System.out.println(e.getMessage()); // Lỗi xử lý
}

System.out.println(ROLE.isBound()); // false
```

Ngoại lệ vẫn được ném ra ngoài `run`; API **không nuốt lỗi**. Điều nó bảo đảm là binding trong phạm vi của `run` được kết thúc đúng lúc. Nếu có binding ngoài, binding ngoài được khôi phục thay vì chuyển thành unbound.

## 7. Ràng buộc nhiều khóa bằng `Carrier.where(...)`

Trong một request có thể cần cả request ID và tenant ID. `ScopedValue.Carrier` cho phép tạo nhiều mapping trước khi chạy một operation:

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();
private static final ScopedValue<String> TENANT_ID =
        ScopedValue.newInstance();

static void multiBinding() {
    ScopedValue.where(REQUEST_ID, "req-202")
            .where(TENANT_ID, "tenant-blue")
            .run(() -> {
                System.out.println(REQUEST_ID.get()); // req-202
                System.out.println(TENANT_ID.get());  // tenant-blue
            });
}
```

Lưu ý:

- `ScopedValue.where(KEY, value)` trả về **`ScopedValue.Carrier`**.
- `carrier.where(OTHER_KEY, otherValue)` trả về **Carrier mới**, không sửa Carrier cũ.
- `run(...)` kích hoạt **tất cả binding của carrier** cho cùng một lời gọi.
- Nếu đặt **cùng một khóa nhiều lần trong cùng chuỗi Carrier**, mapping sau cùng được dùng trong carrier kết quả.

Ví dụ chứng minh Carrier bất biến:

```java
var first = ScopedValue.where(REQUEST_ID, "req-old");
var second = first.where(REQUEST_ID, "req-new");

first.run(() -> System.out.println(REQUEST_ID.get()));
// req-old

second.run(() -> System.out.println(REQUEST_ID.get()));
// req-new
```

**Không cần tạo một `ScopedValue` mới cho mỗi request.** Phương án thường thấy là tạo **một khóa `private static final`** có thể tái sử dụng và bind **giá trị mới cho mỗi lượt xử lý**.

## 8. Ví dụ thực tế: gom request context thành một record bất biến

Khi có nhiều thông tin liên quan, thay vì tạo hàng chục khóa `ScopedValue`, có thể dùng **một record context bất biến**. Cách này giúp mã dễ hiểu và giảm số lượng khóa cần tra cứu.

Tạo file **`RequestContextDemo.java`**:

```java
public class RequestContextDemo {
    // Record có các thành phần final, không cho sửa sau khi khởi tạo.
    record RequestContext(String requestId, String tenantId) {}

    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    private static void repository() {
        var ctx = CONTEXT.get();
        System.out.printf("Repository: request=%s tenant=%s%n",
                ctx.requestId(), ctx.tenantId());
    }

    private static void service() {
        repository(); // Không cần truyền request context tường minh.
    }

    private static void handleRequest(String id, String tenant) {
        var context = new RequestContext(id, tenant);
        ScopedValue.where(CONTEXT, context).run(() -> service());
    }

    public static void main(String[] args) {
        handleRequest("req-A", "tenant-one");
        handleRequest("req-B", "tenant-two");
        System.out.println("Context sau cùng còn bind? " + CONTEXT.isBound());
    }
}
```

Kết quả:

```text
Repository: request=req-A tenant=tenant-one
Repository: request=req-B tenant=tenant-two
Context sau cùng còn bind? false
```

**Tại sao nên dùng record?** Các trường `String` trong ví dụ là bất biến và bản record không cho sửa các thành phần. Khi đưa `List`, mảng hoặc một đối tượng mutable vào record, record **không tự làm những đối tượng bên trong bất biến**. Nếu context có thể được đọc từ nhiều thread con, hãy dùng dữ liệu bất biến sâu hoặc có cơ chế đồng bộ phù hợp.

### Định ranh giới binding ở đâu?

Đặt `where(CONTEXT, request).run(handler)` tại **đầu một lượt xử lý có điểm bắt đầu và kết thúc rõ ràng** (ví dụ entrypoint handler). Không bao toàn bộ vòng đời process hoặc dùng một context chung cho nhiều request không liên quan. Context nên chứa thông tin ổn định, mang tính truyền xuống, như correlation ID; những dữ liệu thay đổi trong quá trình xử lý thường nên được quản lý bằng trạng thái riêng hoặc tham số rõ ràng.

## 9. Thread hiện tại, virtual threads và structured concurrency

Một trong những ngộ nhận dễ mắc là “`ScopedValue` tự được kế thừa bởi mọi thread con”. Thực tế, **binding là per-thread**. Khi dùng `run(...)`, chỉ những lời gọi trên thread đó thấy binding; việc tạo một thread độc lập **không mặc nhiên copy** binding.

Ví dụ Java 24:

```java
private static final ScopedValue<String> REQUEST_ID =
        ScopedValue.newInstance();

static void independentVirtualThreadExample()
        throws InterruptedException {
    ScopedValue.where(REQUEST_ID, "req-parent").run(() -> {
        System.out.println("parent bound: " + REQUEST_ID.isBound());

        Thread child = Thread.startVirtualThread(() -> {
            System.out.println("child bound: " + REQUEST_ID.isBound());
        });

        try {
            child.join();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new RuntimeException("Bị ngắt khi đợi thread con", e);
        }
    });
}
```

Kết quả điển hình:

```text
parent bound: true
child bound: false
```

Đoạn mã này minh họa **thread độc lập** được tạo bằng `Thread.startVirtualThread(...)`. Nếu muốn chủ động truyền context cho nó, có thể **bind tường minh bên trong task con**:

```java
String requestId = REQUEST_ID.get(); // đọc trong scope của parent

Thread child = Thread.startVirtualThread(() ->
        ScopedValue.where(REQUEST_ID, requestId).run(() -> {
            System.out.println(REQUEST_ID.get());
        }));
```

Trong trường hợp nghiệp vụ cần **chia sẻ context và vòng đời của các tác vụ con có cấu trúc**, có thể dùng **`StructuredTaskScope`**: các task tạo bằng `fork` trong task scope phù hợp được kế thừa binding đang hoạt động. Tuy nhiên, **Structured Concurrency là API preview riêng**, có thay đổi giữa Java 24 và Java 25 (ví dụ cách tạo task scope). Không copy nguyên code Java 24 dùng `new StructuredTaskScope<>()` sang Java 25 mà bỏ qua JEP của phiên bản đích; cần bật preview và kiểm thử riêng phần Structured Concurrency.

**Đối với bài `where(...).run(...)` hiện tại:** tất cả ví dụ chạy độc lập ở các mục 3 và 8 **không cần StructuredTaskScope**, nhờ đó có thể nâng trực tiếp từ Java 24 preview sang API Scoped Values chính thức trong Java 25.

## 10. So sánh `ScopedValue` và `ThreadLocal` để chọn đúng cơ chế

| Tiêu chí | `ScopedValue` | `ThreadLocal` |
| --- | --- | --- |
| Mục đích phổ biến | Truyền context **theo phạm vi gọi**, chủ yếu một chiều từ caller tới callee | Trạng thái **gắn với thread**, có thể thay đổi trong nhiều vị trí |
| Thời gian tồn tại | Giới hạn trong `run/call` và các dynamic scope lồng nhau | Có thể tồn tại đến khi gọi `remove()` hoặc thread bị thu hồi |
| Cách cấp giá trị | `ScopedValue.where(KEY, value).run(...)` | `THREAD_LOCAL.set(value)` |
| Cách lấy | `KEY.get()` khi đã bind | `THREAD_LOCAL.get()` |
| Đổi giá trị từ callee | Callee không sửa binding hiện có; có thể mở **scope lồng nhau** bằng rebinding nếu có quyền truy cập key | `set(...)` có thể đổi trạng thái thread-local trực tiếp |
| Dọn dẹp | Được thực hiện **tự động** khi scope kết thúc | Người dùng cần chú ý `remove()`/`finally` khi tái sử dụng thread |
| Truyền sang thread con | Hỗ trợ truyền trong **cấu trúc concurrency được quy định**; không tự truyền cho thread tùy ý | `ThreadLocal` thường không kế thừa; `InheritableThreadLocal` có cơ chế sao chép riêng |
| Khi dùng | Trace ID, tenant, context chỉ đọc và ngắn hạn | Trạng thái thực sự cần mutation theo thread hoặc API phụ thuộc ThreadLocal |

Scoped Values **không vô hiệu hóa `ThreadLocal`**. Hai cơ chế cùng có chỗ dùng. Nếu code thật sự cần cập nhật giá trị trong nhiều bước, hãy đánh giá thiết kế truyền trạng thái rõ ràng hoặc cơ chế lưu trữ phù hợp; không biến `ScopedValue` thành vùng chứa một `AtomicReference`/`Map` mutable chỉ để mô phỏng `ThreadLocal`.

### Góc nhìn hiệu năng

`ScopedValue` được thiết kế để hỗ trợ context ngắn hạn với nhiều virtual thread và structured concurrency, thường có chi phí thuận lợi khi số lượng key **nhỏ**. Không tuyên bố “ScopedValue luôn nhanh hơn ThreadLocal” trên mọi workload: kết quả phụ thuộc số key, kiểu dữ liệu, tần suất lookup, JDK, hệ điều hành và kiến trúc ứng dụng.

Javadoc Java 24/25 còn nhắc **cache tra cứu key nhỏ theo thread**, nên không nên tạo hàng nghìn key động rồi truy cập vòng tròn. Với context gồm nhiều field liên quan, cân nhắc **một `ScopedValue<RequestContext>`** như mục 8 và đo bằng công cụ benchmark phù hợp trước khi tối ưu.

## 11. Các lỗi hay gặp và cách xử lý

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `ScopedValue is a preview API and is disabled by default` (JDK 24) | Chưa bật preview ở compiler hoặc runtime | Biên dịch `javac --enable-preview --release 24 ...` và chạy `java --enable-preview ...` bằng JDK 24. |
| `cannot find symbol: ScopedValue` | Compiler JDK quá cũ hoặc `--release` đặt thấp, hoặc chạy một bản JDK có API khác | Kiểm tra `java -version`, `javac -version` và cấu hình toolchain. |
| `NoSuchElementException` tại `KEY.get()` | Đọc trước khi `run` bắt đầu, sau khi kết thúc hoặc trên thread không kế thừa | Dùng `isBound()`/`orElse(...)` hoặc chuyển thao tác đọc vào đúng scope. |
| `KEY.isBound()` vẫn là false sau `ScopedValue.where(KEY, value)` | Chỉ tạo Carrier, chưa chạy operation | Gọi `.run(...)` hoặc `.call(...)` trên Carrier. |
| Giá trị cũ xuất hiện khi kết thúc scope lồng nhau | Đây là **rebinding** có chủ đích | Nhớ scope trong cùng che scope ngoài, khi kết thúc sẽ khôi phục giá trị ngoài. |
| `REQUEST_ID.get()` ở virtual thread con không thấy context | Thread tự tạo không tự được kế thừa ScopedValue | Ràng buộc tường minh trong task con hoặc dùng `StructuredTaskScope` đúng phiên bản. |
| `NoSuchMethodError` với `runWhere/callWhere` | Dùng mã theo vòng API preview cũ, không phù hợp Java 24/25 | Chuyển sang `ScopedValue.where(...).run(...)` hoặc `.call(...)`. |
| Giá trị context bị thay đổi bất ngờ | `ScopedValue` giữ **reference**, không khóa trạng thái mutable của đối tượng | Dùng record/đối tượng bất biến hoặc đồng bộ hóa hợp lý. |
| IDE chạy nhưng CI lỗi preview | IDE dùng JDK 24 với preview, CI dùng release/toolchain khác | Đồng bộ JDK compiler/runtime, flags build và test; cân nhắc nâng lên JDK 25 chính thức. |
| Đối số `null` gây lỗi khi dùng `orElse(null)` trên JDK mới | Quy tắc tham số của API đã thay đổi lúc chuẩn hóa | Dùng fallback **không null**, hoặc `isBound()` cùng xử lý rõ trạng thái chưa bind. |

## 12. Bài tập thực hành và tự kiểm chứng

**Bài 1 – Kiểm tra vòng đời:** Tạo một `ScopedValue<String> TRACE`, in `isBound()` trước, trong và sau `run`. Dự đoán **false → true → false**. Thử cho lambda ném `IllegalStateException`, bắt ngoại lệ và kiểm tra trạng thái bên ngoài.

**Bài 2 – Rebinding:** Ràng buộc `ROLE` = `"viewer"`, ở trong đó ràng buộc lại `ROLE` = `"admin"`. Dự đoán lần lượt `viewer → admin → viewer`, rồi ra ngoài là unbound.

**Bài 3 – Hai khóa:** Sử dụng `ScopedValue.where(TRACE, "trace-1").where(TENANT, "tenant-a").run(...)`. Viết hai helper đọc từng khóa. Chứng minh các helper có cùng context trong một scope.

**Bài 4 – Carrier:** Tạo `first = ScopedValue.where(ROLE, "viewer")`, rồi `second = first.where(ROLE, "admin")`; chạy từng carrier và quan sát `first` vẫn in `viewer`.

**Bài 5 – Hai phiên bản:** Biên dịch demo bằng JDK 24 với preview; biên dịch lại bằng JDK 25 **không** preview. Đối chiếu đầu ra và kiểm tra trong từng lượt chạy `java.version` là bản JDK mong muốn.

### Checklist trước khi áp dụng vào dự án

- [ ] Chọn **JDK đang được hỗ trợ** cho production; dùng JDK 24 để khảo sát preview nếu thật sự cần.
- [ ] Khóa `ScopedValue<T>` được tạo bằng `newInstance()`, thường khai báo `private static final`.
- [ ] Binding được mở **ở ranh giới của một lượt xử lý** bằng `where(...).run(...)`; `Carrier` tự nó không bind.
- [ ] Các method con đọc `get()` khi chắc chắn có binding, hoặc xử lý rõ trường hợp unbound.
- [ ] Không phụ thuộc vào `runWhere/callWhere` cũ; dùng API còn tồn tại trên Java 24/25.
- [ ] Không giả định giá trị tự đến mọi virtual thread; kiểm tra cấu trúc concurrency và phiên bản.
- [ ] Dữ liệu trong context nên bất biến; tránh lạm dụng context cho bí mật hoặc trạng thái mutable.
- [ ] Kiểm thử nested binding, ngoại lệ, kết thúc scope và luồng xử lý song song.

## Tài liệu chính thức

- [OpenJDK — JEP 487: Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487): tình trạng preview trong Java 24 và cách dùng `where(...).run(...)`.
- [Oracle Java SE 24 — `ScopedValue<T>` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.html): `newInstance`, `where`, `get`, `isBound`, `orElse`, binding theo thread, rebinding và kế thừa có cấu trúc.
- [Oracle Java SE 24 — `ScopedValue.Carrier` API](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.Carrier.html): `run`, `call`, `where` thêm khóa và tính bất biến của Carrier.
- [Oracle Java SE 24 — Scoped Values](https://docs.oracle.com/en/java/javase/24/core/scoped-values.html): hướng dẫn tổng quan, yêu cầu bật preview trên Java 24.
- [OpenJDK — JEP 506: Scoped Values](https://openjdk.org/jeps/506) và [Oracle Java SE 25 — `ScopedValue` API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): API trở thành chính thức từ Java 25.
- [Oracle Java SE 26 — `ScopedValue` API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/ScopedValue.html): đối chiếu API đang được duy trì trên phiên bản mới hơn.
