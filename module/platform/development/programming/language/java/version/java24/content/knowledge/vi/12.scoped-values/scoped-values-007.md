# Chọn `ScopedValue` hoặc `ThreadLocal` theo chiều truyền và vòng đời dữ liệu

## 1. Câu hỏi thiết kế quan trọng hơn việc chọn một API mới

Trong Java, đôi khi một phương thức ở sâu trong call stack cần đọc **ngữ cảnh của yêu cầu** (request ID, tenant ID, thông tin định tuyến hoặc tracing), dù nhiều phương thức trung gian không cần biết tới ngữ cảnh đó. Truyền ngữ cảnh qua tham số tường minh là lựa chọn rõ ràng nhất trong nhiều trường hợp. Nhưng với một chuỗi lời gọi sâu hoặc callback qua nhiều lớp framework, hai cơ chế Java thường được cân nhắc là `ThreadLocal<T>` và `ScopedValue<T>`.

Đề bài của chương **Scoped Values** trong module Java 24 là: **chọn `ScopedValue` hoặc `ThreadLocal` theo chiều truyền và vòng đời dữ liệu**. Điểm quyết định là **ai được quyền đặt/thay giá trị**, **ai chỉ đọc**, **giá trị cần tồn tại trong bao lâu** và **có cần truyền qua các tác vụ con không** — không phải API nào có tên mới hơn.

> **Trạng thái phiên bản, cập nhật 29/11/2026:** `ScopedValue` trong **Java 24** là **preview lần thứ tư (JEP 487)** và cần `--enable-preview` khi biên dịch/chạy. Từ **Java 25**, **JEP 506 đã chuẩn hóa `ScopedValue`**; Java 26 và 27 tiếp tục có API chuẩn này. Do đó, **đây là một thiết kế còn áp dụng hiện nay**, nhưng không được mô tả `ScopedValue` như tính năng vẫn đang preview trên JDK 25+. Ngược lại, `StructuredTaskScope` dùng để kế thừa scoped values cho các subtasks là **một tính năng riêng** và vẫn preview trên JDK 27: hãy kiểm tra đúng release trước khi kết hợp hai API.

### Lộ trình API

| JDK | Trạng thái `ScopedValue` | Hàm ý |
| --- | --- | --- |
| Java 20 | JEP 429 — Incubator | Chỉ là mốc lịch sử, không lấy ví dụ incubator để làm code mới |
| Java 21 | JEP 446 — Preview lần 1 | API chưa có cam kết ổn định |
| Java 22 | JEP 464 — Preview lần 2 | Tiếp tục thử nghiệm |
| Java 23 | JEP 481 — Preview lần 3 | Tiếp tục thử nghiệm |
| **Java 24** | **JEP 487 — Preview lần 4** | Sử dụng `ScopedValue.where(...).run/call(...)` với `--enable-preview` |
| **Java 25 trở đi** | **JEP 506 — Chuẩn hóa** | `ScopedValue` là API chính thức, **không cần preview chỉ vì dùng nó** |

Đọc xong bài này, bạn có thể phân tích một luồng dữ liệu, lựa chọn API thích hợp, thực hành cả hai cách, nhận biết việc truyền ngữ cảnh qua virtual threads/structured concurrency và thiết kế quy trình chuyển đổi an toàn.

Nguồn nền tảng: [JEP 487 — Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487), [JEP 506 — Scoped Values](https://openjdk.org/jeps/506), [Javadoc `ScopedValue` Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.html), [Javadoc `ThreadLocal` Java 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ThreadLocal.html).

## 2. Quy tắc lựa chọn trong một câu

- **`ScopedValue`**: *caller thiết lập một binding, các callee đọc nó, giá trị chỉ cần tồn tại trong **phạm vi thực thi hữu hạn***. Phù hợp truyền **một chiều xuống call stack**, nhất là metadata bất biến của một request.
- **`ThreadLocal`**: *mỗi thread sở hữu một ô trạng thái có thể `get`/`set` nhiều lần, cần tồn tại cho đến khi ứng dụng thay đổi hoặc xóa*. Phù hợp khi **chính thread cần cập nhật trạng thái**, hoặc phải tương thích framework/API đang quản lý state bằng thread-local.
- **Tham số tường minh**: nên ưu tiên nếu ngữ cảnh là phần quan trọng của hợp đồng hàm, ít tầng gọi, hoặc đường đi bất đồng bộ không tuân theo một cấu trúc scope rõ ràng.

```text
                           Chiều truyền của dữ liệu

Caller (nhận request)
   │  bind một RequestContext bất biến
   ▼
Service               <─── chỉ đọc RequestContext
   ▼
Repository            <─── chỉ đọc RequestContext
   ▼
External API client   <─── chỉ đọc RequestContext

→ ScopedValue: binding sống đúng trong lời gọi xử lý request.

Worker thread
   │  set state=START
   ├─ update state=WORKING
   ├─ update state=DONE
   └─ finally: remove / restore

→ ThreadLocal: state thay đổi trên chính thread, do mã sử dụng quản lý.
```

**Chú ý:** `ScopedValue` cho phép **rebind trong scope lồng nhau**, nhưng **không có `set()` để sửa binding hiện tại**. Vì vậy “truyền một chiều” nghĩa là callee không tùy ý cập nhật giá trị **của binding bên ngoài**; nó không phải một lệnh cấm tuyệt đối đối với mọi lần gắn giá trị mới ở scope con.

## 3. So sánh theo chiều truyền, vòng đời và cập nhật trạng thái

| Tiêu chí | `ScopedValue<T>` | `ThreadLocal<T>` |
| --- | --- | --- |
| Ai thiết lập giá trị? | Caller thiết lập binding bằng `ScopedValue.where(KEY, value).run/call(...)` | Bất kỳ code nào có tham chiếu tới key có thể gọi `set(value)` trong thread hiện tại |
| Ai đọc? | Code được gọi trực tiếp/gián tiếp khi binding còn hiệu lực; có thể kế thừa qua subtasks *có cấu trúc* | Code chạy trên **cùng thread** (trừ cơ chế thừa kế riêng của `InheritableThreadLocal`) |
| Mô hình thay đổi giá trị | Không có `set`; tạo **binding lồng nhau** và tự phục hồi binding trước | `set`, `get`, `remove` thay đổi ô dữ liệu của thread hiện tại |
| Vòng đời | Có **ranh giới động** của `run/call`; tự hết hiệu lực khi thoát, kể cả có exception | Có thể tồn tại trong suốt đời sống thread nếu không `remove`/khôi phục |
| Dữ liệu nên chứa | Metadata bất biến, ngữ cảnh chỉ đọc như request ID, tenant, tracing | Trạng thái thread cần cập nhật, tích hợp legacy, bộ đệm per-thread *khi thực sự hợp lý* |
| Nested context | Binding bên trong **che** binding ngoài, rồi tự phục hồi | Phải lưu giá trị cũ và tự khôi phục; `remove` vô điều kiện có thể phá context bên ngoài |
| Thread con | Kế thừa khi tạo subtasks qua `StructuredTaskScope` trong binding (theo đúng API phiên bản) | `ThreadLocal` thường **không tự kế thừa**; `InheritableThreadLocal` kế thừa theo thời điểm tạo thread nhưng khác ngữ nghĩa |
| Virtual threads số lượng lớn | Thường phù hợp cho context một chiều, có cơ chế chia sẻ hiệu quả | Vẫn hoạt động; nhiều trạng thái thread-local lớn gây áp lực bộ nhớ/chi phí khởi tạo |
| Rủi ro đặc trưng | Nhầm tưởng tự truyền qua mọi executor, lưu object mutable rồi chia sẻ không đồng bộ | Quên cleanup trên thread được tái sử dụng, sửa context ở tầng sâu, thừa kế state không chủ đích |
| Hỗ trợ phiên bản | Preview JDK 21–24; **chuẩn từ JDK 25** | API Java ổn định từ lâu, có trên các JDK hiện hành |

**Không phải mọi `ThreadLocal` đều xấu hoặc cần thay thế.** Nó vẫn là API hợp lệ và hữu ích khi cần **state mutable per-thread**. Cũng không mặc định biến mọi parameter thành scoped value: một phần quan trọng trong yêu cầu nghiệp vụ nên đi qua chữ ký hàm để dễ kiểm thử và đọc mã.

## 4. Cơ chế `ScopedValue`: binding có giới hạn động

### 4.1. Key và value là hai thực thể khác nhau

Một key thường được giữ trong field `private static final`:

```java
private static final ScopedValue<RequestContext> CURRENT =
        ScopedValue.newInstance();
```

`ScopedValue.newInstance()` tạo **key ban đầu chưa có binding**. Nó không tạo request context và không tự cấp phát một object `RequestContext` cho từng thread. Chỉ khi thực thi:

```java
ScopedValue.where(CURRENT, requestContext).run(() -> processRequest());
```

thì lời gọi `processRequest()` và các lời gọi con trong **cùng dynamic extent** mới có thể đọc `CURRENT.get()`. `where(...)` trước tiên tạo ra một `ScopedValue.Carrier` (mô tả ánh xạ); **binding thật sự chỉ có hiệu lực trong `run/call`**.

### 4.2. Một binding không phải ô biến có thể ghi

`ScopedValue` không có các phương thức `set` hoặc `remove`. Khi code đi sâu vào hàm callee và có quyền nhìn thấy key, nó có thể gọi `get()` nhưng không thay binding đang hoạt động bằng phép `set`.

Để thay đổi giá trị **tạm thời** theo một nhánh xử lý, sử dụng scope lồng nhau:

```java
ScopedValue.where(CURRENT, outer).run(() -> {
    // CURRENT.get() là outer
    ScopedValue.where(CURRENT, inner).run(() -> {
        // CURRENT.get() là inner
    });
    // CURRENT.get() tự trở lại outer
});
// CURRENT không còn binding của lời gọi này
```

Nesting theo *dynamic scope*: binding của `inner` chỉ che `outer` trong quá trình chạy nhánh con. Không có yêu cầu gọi `remove` hoặc sửa field. Khi nhánh con ném exception, Java cũng phục hồi binding trước đó khi thoát.

**Giới hạn quan trọng:** binding không đổi **không có nghĩa object được bind là immutable**. Nếu `CURRENT` trỏ tới `ArrayList` hoặc một object có setter, code có quyền truy cập vẫn có thể thay nội dung object. Để dùng đúng mô hình “dữ liệu truyền một chiều”, ưu tiên `record`/đối tượng bất biến; khi phải chia sẻ mutable object giữa subtasks, cần đồng bộ và thiết kế thread-safety riêng.

### 4.3. Các phương thức đọc

| API JDK 24 | Khi dùng | Nếu key không được bind |
| --- | --- | --- |
| `CURRENT.get()` | Bắt buộc phải có ngữ cảnh | Ném `NoSuchElementException` |
| `CURRENT.isBound()` | Kiểm tra trước khi đọc | `false` |
| `CURRENT.orElse(fallback)` | Có giá trị mặc định rõ nghĩa | Trả về `fallback` |
| `CURRENT.orElseThrow(supplier)` | Đổi sang exception nghiệp vụ | Ném exception do supplier tạo |
| `ScopedValue.where(KEY, value).run(Runnable)` | Thực thi block không có giá trị trả về | Tự phục hồi binding sau khi chạy |
| `ScopedValue.where(KEY, value).call(CallableOp)` | Thực thi block có kết quả hoặc checked exception | Tự phục hồi binding sau khi chạy |

Có thể gắn nhiều key cùng lúc:

```java
ScopedValue.where(REQUEST_ID, "req-42")
           .where(TENANT_ID, "tenant-A")
           .run(() -> serve());
```

`Carrier` là immutable: gọi `where` trên carrier trả về một carrier mới với mapping được mở rộng/thay thế, không sửa carrier cũ. Theo Javadoc, binding cho phép giá trị `null`, nên `isBound()` và `get() != null` **không phải cùng một câu hỏi**. Với metadata quan trọng, nên tránh `null` ngay từ thiết kế dữ liệu.

## 5. Thực hành Java 24: truyền request context một chiều

Tạo file `ScopedRequest24.java`:

```java
public class ScopedRequest24 {
    // Record chỉ chứa String, giữ context bất biến.
    record RequestContext(String requestId, String tenantId) { }

    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    private static String repository() {
        RequestContext context = CONTEXT.get();
        return context.tenantId() + "/" + context.requestId();
    }

    private static String service() {
        // Không cần chuyển RequestContext qua tham số cho hàm trung gian.
        return "read=" + repository();
    }

    public static void main(String[] args) {
        System.out.println("before=" + CONTEXT.isBound());

        ScopedValue.where(CONTEXT,
                new RequestContext("req-100", "tenant-A")).run(() -> {
            System.out.println(service());

            ScopedValue.where(CONTEXT,
                    new RequestContext("req-200", "tenant-B")).run(() -> {
                System.out.println("nested=" + repository());
            });

            // Binding ban đầu tự phục hồi sau nhánh nested.
            System.out.println("restored=" + repository());
        });

        System.out.println("after=" + CONTEXT.isBound());
    }
}
```

Trên **JDK 24**, biên dịch/chạy với preview:

```bash
java --version
javac --version
javac --enable-preview --release 24 ScopedRequest24.java
java --enable-preview ScopedRequest24
```

Kết quả:

```text
before=false
read=tenant-A/req-100
nested=tenant-B/req-200
restored=tenant-A/req-100
after=false
```

**Trên JDK 25 trở đi**, `ScopedValue` đã là API chuẩn. Với file chỉ dùng `ScopedValue` và `record` như ví dụ này, không cần `--enable-preview`:

```bash
javac ScopedRequest24.java
java ScopedRequest24
```

Tên file giữ hậu tố `24` để đối chiếu bài học; không có nghĩa cú pháp `ScopedValue` đã cũ hoặc không còn sử dụng. Nếu chạy trên JDK 27, có thể dùng `javac --release 25` để nhắm API chuẩn Java 25 khi build system cần hỗ trợ runtime đó.

### 5.1. Trường hợp có kết quả trả về và exception

`Carrier.call` có ích khi handler phải trả giá trị:

```java
static String handle(String requestId) {
    return ScopedValue.where(CONTEXT,
            new RequestContext(requestId, "tenant-A"))
            .call(() -> service());
}
```

Nếu cần ném checked exception từ logic nghiệp vụ, `CallableOp` hỗ trợ truyền exception type qua `call`; phương thức gọi phải `throws` hoặc `catch` thích hợp. Dù `run` hay `call` hoàn tất bằng exception, **binding vẫn được phục hồi**. Không tự gọi `CONTEXT.get()` ngoài phạm vi mà không kiểm tra, nếu không sẽ nhận `NoSuchElementException`.

## 6. `ThreadLocal`: khi cần một ô trạng thái cập nhật trên từng thread

`ThreadLocal<T>` giữ một giá trị **riêng cho mỗi thread**, không phải một field toàn cục dùng chung. Bất kỳ code nào có tham chiếu `ThreadLocal` đều có thể `get`, `set` hoặc `remove` **ô dữ liệu của thread đang chạy**. Cơ chế này không giới hạn giá trị bởi một lời gọi hàm như `ScopedValue.where(...).run(...)`.

### 6.1. Ví dụ có dọn dẹp đúng cách

Tạo file `ThreadLocalRequest.java`:

```java
public class ThreadLocalRequest {
    private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

    private static void repository() {
        System.out.println("repo=" + REQUEST_ID.get());
    }

    private static void handleRequest(String id) {
        REQUEST_ID.set(id);
        try {
            repository();
        } finally {
            REQUEST_ID.remove(); // Bắt buộc khi thread có thể được tái sử dụng
        }
    }

    public static void main(String[] args) {
        handleRequest("req-100");
        System.out.println("after=" + REQUEST_ID.get());
    }
}
```

Chạy bằng cú pháp Java chuẩn, không cần preview:

```bash
javac ThreadLocalRequest.java
java ThreadLocalRequest
```

Kết quả:

```text
repo=req-100
after=null
```

`remove()` quan trọng đặc biệt với **platform threads trong thread pool**, vì cùng thread có thể xử lý nhiều request khác nhau. Nếu quên dọn dẹp, request sau có thể nhìn thấy dữ liệu từ request trước, gây lỗi phân tách tenant hoặc lộ metadata. Với mô hình **virtual thread-per-task**, một thread thường kết thúc sau một request nên nguy cơ tồn đọng trên thread được tái sử dụng thấp hơn, nhưng nhiều giá trị thread-local lớn vẫn làm tăng tiêu thụ bộ nhớ, và việc quản lý trạng thái không trở thành không cần thiết.

### 6.2. Lỗi khó phát hiện: `remove` làm mất context của scope ngoài

Ví dụ một framework đã thiết lập `REQUEST_ID` rồi gọi hàm con. Nếu hàm con chạy `REQUEST_ID.set("nested")` và kết thúc bằng `remove()`, binding **của hàm ngoài không tự quay lại**. Để giữ đúng trạng thái nested khi bắt buộc dùng `ThreadLocal`, phải lưu và phục hồi giá trị cũ:

```java
static void nestedLegacyAction(String id) {
    String previous = REQUEST_ID.get();
    REQUEST_ID.set(id);
    try {
        repository();
    } finally {
        if (previous == null) {
            REQUEST_ID.remove();
        } else {
            REQUEST_ID.set(previous);
        }
    }
}
```

Mẫu này giả định `null` có nghĩa là **không có request ID**. Nếu ứng dụng phân biệt “không có mapping” với “mapping có giá trị null”, `ThreadLocal.get()` một mình không giữ đủ trạng thái; hãy thiết kế sentinel/holder rõ nghĩa hoặc không dùng null cho ngữ cảnh. `ScopedValue` loại bỏ phần lớn gánh nặng restore thông thường nhờ lexical binding động.

### 6.3. Khi nào vẫn nên chọn `ThreadLocal`?

`ThreadLocal` vẫn hợp lệ nếu có **state thật sự gắn với một thread và cần thay đổi theo thời gian**, chẳng hạn một thư viện cũ có cơ chế per-thread được đóng gói chặt, một trạng thái phục vụ chẩn đoán tạm thời trong phạm vi thread, hoặc hệ thống tích hợp bắt buộc dùng `ThreadLocal`/MDC. Nhưng cần xác định:

- Có phải **nhiều callee cần viết ngược trạng thái cho caller** không? `ScopedValue` không hỗ trợ `set` ngược lên binding; nếu đây là hợp đồng cần thiết, hãy dùng một object trạng thái được quản lý rõ, kết quả trả về, hoặc `ThreadLocal` khi đúng là per-thread state.
- **Ai chịu trách nhiệm cleanup?** Đặt `set` và `remove` trong một helper hoặc boundary có `try/finally`, không rải rác khắp call stack.
- **Thread có được tái sử dụng không?** Nếu có, phải bảo đảm request context không còn tồn tại sau request.
- **Có rất nhiều virtual threads không?** Không đưa một object nặng vào mỗi thread chỉ vì kỹ thuật cho phép; benchmark bộ nhớ và startup chi phí khởi tạo.

Không thay thế `ThreadLocal` một cách máy móc nếu thư viện đang cần khả năng ghi hoặc nếu việc thay đổi cơ chế truyền ngữ cảnh có thể làm mất logging/tracing.

## 7. Truyền ngữ cảnh qua virtual threads: giới hạn của kế thừa

### 7.1. `ScopedValue` không tự chạy theo mọi thread hoặc executor

Một binding `ScopedValue` gắn với **thread hiện tại** trong `run/call`. Nếu code thực thi trên **thread hoàn toàn độc lập**, như worker có sẵn của một `ExecutorService` hay một `CompletableFuture.supplyAsync(...)`, **không mặc định có binding ấy**. Ngay cả `Thread.ofVirtual().start(...)` đứng trong scope cũng không phải cách được đặc tả để tự kế thừa mọi scoped values.

Đừng dựa vào kết quả thử ngẫu nhiên từ một executor để kết luận context đã được truyền đúng. Với tác vụ chạy tách khỏi structured task scope, hãy **chuyển context tường minh** và bind lại ở điểm bắt đầu của tác vụ:

```java
// Mã minh họa nguyên tắc khi đã ở bên trong một binding hợp lệ.
RequestContext snapshot = CONTEXT.get();
try (var executor = java.util.concurrent.Executors
        .newVirtualThreadPerTaskExecutor()) {
    var future = executor.submit(() ->
            ScopedValue.where(CONTEXT, snapshot)
                       .call(() -> service()));
    System.out.println(future.get());
}
```

Đoạn minh họa sử dụng `Future.get()`, nên phương thức bao ngoài phải khai báo hoặc xử lý `InterruptedException`/`ExecutionException`. Việc capture `snapshot` có chủ đích, **không** có nghĩa executor tự sao chép scoped values. Nếu `RequestContext` chứa dữ liệu nhạy cảm, việc truyền nó sang tác vụ async cần được kiểm soát quyền và thời gian giữ tham chiếu.

### 7.2. Kế thừa **có cấu trúc** qua `StructuredTaskScope` của Java 24

Đây là điểm kết hợp đáng giá nhất với virtual threads: khi một `StructuredTaskScope` được **tạo trong lúc một binding đang hoạt động**, các subtasks được `fork` từ scope đó **kế thừa** tập scoped-value bindings của owner đã được capture lúc mở scope. Việc `close` chờ các subtasks kết thúc giữ cho vòng đời thread con **nằm trong** dynamic extent của binding cha.

Ví dụ **chỉ dành cho JDK 24**, vì `StructuredTaskScope.ShutdownOnFailure` là API preview theo JEP 499:

```java
import java.util.concurrent.StructuredTaskScope;

public class ScopedStructured24 {
    record RequestContext(String requestId, String tenant) { }
    private static final ScopedValue<RequestContext> CONTEXT =
            ScopedValue.newInstance();

    private static String loadAccount() {
        return CONTEXT.get().tenant() + ":account";
    }

    private static String loadPermissions() {
        return CONTEXT.get().requestId() + ":permissions";
    }

    static String handle(RequestContext request) throws Exception {
        return ScopedValue.where(CONTEXT, request).call(() -> {
            try (var scope = new StructuredTaskScope.ShutdownOnFailure()) {
                var account = scope.fork(ScopedStructured24::loadAccount);
                var permissions = scope.fork(ScopedStructured24::loadPermissions);

                scope.join().throwIfFailed();
                return account.get() + " | " + permissions.get();
            }
        });
    }

    public static void main(String[] args) throws Exception {
        System.out.println(handle(new RequestContext("req-100", "tenant-A")));
    }
}
```

Trên **JDK 24**:

```bash
javac --enable-preview --release 24 ScopedStructured24.java
java --enable-preview ScopedStructured24
```

Kết quả logic:

```text
tenant-A:account | req-100:permissions
```

Hai subtasks có thể chạy trên **hai virtual threads khác nhau** mà vẫn đọc cùng context bất biến. Nếu một subtask rebind `CONTEXT` bên trong dynamic extent riêng, binding ngoài mà subtask đã kế thừa không bị thay đổi. **Không** dựa vào `ThreadLocal` thuần để tự cho phép hành vi kế thừa như vậy.

> **Ranh giới phiên bản:** Từ **Java 25**, `ScopedValue` đã chuẩn hóa; **nhưng** `StructuredTaskScope` chuyển sang API `StructuredTaskScope.open(...)` và `Joiner` (JEP 505), tiếp tục preview trên các JDK kế tiếp. Ví dụ `ShutdownOnFailure` của JDK 24 **không** phải mã source-compatible mặc định với JDK 25–27. Đọc Javadoc của chính JDK đích khi chuyển.

### 7.3. `InheritableThreadLocal` là cơ chế khác

`InheritableThreadLocal` có thể cung cấp một giá trị ban đầu cho child thread **vào thời điểm thread được tạo** (và Thread.Builder có thể cấu hình không kế thừa). Nó **không** tự giới hạn các giá trị theo thời gian sống của một `run/call`, cũng không đảm bảo cùng mô hình parent-child lifetime như `StructuredTaskScope`. Kế thừa có thể tốn chi phí khi tạo rất nhiều threads và có thể vô tình mang theo ngữ cảnh không mong muốn.

Vì vậy, đừng thay `ScopedValue` bằng `InheritableThreadLocal` chỉ vì cả hai có từ “kế thừa”. Với virtual-thread-per-request, chọn rõ **đâu là request boundary**, **ai tạo subtasks**, **khi nào kết thúc và dọn dẹp**, và những dữ liệu nào được phép truyền sang task con.

## 8. Ma trận quyết định theo use case

| Tình huống | Lựa chọn thường hợp lý | Vì sao |
| --- | --- | --- |
| Truyền `requestId`/`tenantId` từ controller xuống nhiều tầng read-only | **`ScopedValue`** trên JDK 25+ | Caller sở hữu binding, callee chỉ đọc, tự hết hiệu lực cuối request |
| Một method có 1–2 tầng và cần ID để ra quyết định nghiệp vụ | **Tham số tường minh** | Dễ kiểm thử; dependency quan trọng nhìn thấy trong chữ ký |
| Mã cũ dùng `ThreadLocal` để thay đổi state ở nhiều bước trên cùng thread | **`ThreadLocal`** hoặc refactor sang state object | `ScopedValue` không có `set` vào binding hiện tại |
| Log correlation ID trong callback sâu với nhiều framework layers | **`ScopedValue`** nếu tự kiểm soát boundary/các integration | Tránh quên remove; cần adapter nếu logging framework vẫn đọc MDC thread-local |
| Framework logging legacy dùng MDC/`ThreadLocal` | **Giữ adapter/`ThreadLocal` khi cần** | Không làm mất context chỉ vì sửa một phía của pipeline |
| Truyền context tới nhiều subtasks do `StructuredTaskScope` quản lý | **`ScopedValue` + task scope phiên bản phù hợp** | Kế thừa binding có cấu trúc, con kết thúc trước khi cha rời binding |
| `CompletableFuture`/executor tùy ý, không có parent-child scope | **Truyền tường minh rồi bind lại** | Không thể giả định có kế thừa từ thread gọi |
| Mỗi thread cần scratch state mutable, giới hạn rõ ràng | **`ThreadLocal`** nếu thực sự cần per-thread | Cho phép cập nhật nhưng bắt buộc cleanup; cân nhắc bộ nhớ khi dùng virtual threads |
| Context là object mutable chia sẻ cho nhiều subtasks | **Thiết kế synchronization/ownership riêng** | Không API nào tự biến một mutable object thành thread-safe |
| Dữ liệu là biến đếm toàn request, cần tổng hợp từ subtasks | **Kết quả trả về hoặc concurrency primitives phù hợp** | `ScopedValue` truyền tham chiếu đọc một chiều; `ThreadLocal` không tự tổng hợp dữ liệu của nhiều thread |

### Chọn theo câu hỏi thay vì theo cú pháp

1. **Dữ liệu có phải tham số bắt buộc của hành vi không?** Nếu có, cân nhắc tham số tường minh.
2. **Giá trị do caller quyết định và callee chỉ cần đọc?** Nếu có, nghiêng về `ScopedValue`.
3. **Callee cần `set` trạng thái mà caller đọc lại?** Nếu có, dùng kết quả trả về/state object hoặc `ThreadLocal` trong đúng trường hợp per-thread.
4. **Giá trị nên biến mất ở cuối lời gọi hay còn tồn tại sau đó?** Nếu ở cuối lời gọi, dynamic scope có lợi thế; nếu tồn tại theo đời thread, `ThreadLocal` có cơ chế tương ứng nhưng cần lifecycle contract.
5. **Có thread mới, executor hay nested tasks?** Xác định **cách truyền context** tường minh; chỉ giả định kế thừa scoped values trong trường hợp có cấu trúc được API hỗ trợ.
6. **JDK nào đang chạy thực tế?** JDK 24 cần preview; JDK 25+ không cần preview riêng cho `ScopedValue`. Đừng nhầm trạng thái với `StructuredTaskScope`.

## 9. Các lỗi thường gặp và cách chẩn đoán

| Dấu hiệu | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `ScopedValue.get()` ném `NoSuchElementException` | Chưa bind, đã thoát `run/call` hoặc đang chạy trên thread không thừa kế binding | Đặt `where(...).run/call(...)` đúng request boundary; xét `isBound`/`orElse` và đường truyền async |
| Code gọi `ScopedValue.where(...)` rồi `get()` ở câu lệnh tiếp theo vẫn lỗi | `where(...)` tạo **carrier**, không tự bind cho thread | Phải gọi `run` hoặc `call` trên carrier |
| `ScopedValue` bên ngoài thay đổi sau nhánh nested | Hiểu nhầm việc rebind là `set` vĩnh viễn | Binding trong nested tự quay lại; kiểm tra giá trị **object** có bị mutate không |
| Một subtask không thấy `ScopedValue` của owner | Scope được mở ngoài binding, hoặc task được tạo bởi executor không có cấu trúc | Mở `StructuredTaskScope` **trong** binding; với executor độc lập, truyền/bind lại rõ ràng |
| Request sau đọc `ThreadLocal` của request trước | Quên `remove` trên thread pool hoặc cleanup không chạy khi ném exception | `try/finally` ở request boundary, cleanup hoặc restore đúng ngữ nghĩa |
| Nested `ThreadLocal` làm mất giá trị outer | Callee `remove()` thay vì phục hồi giá trị cũ | Lưu previous state và restore, hoặc chuyển sang scoped binding nếu chỉ đọc |
| Dữ liệu `ScopedValue` bị thay đổi giữa subtasks | Đã bind mutable object và có các phép ghi chia sẻ | Dùng record/immutable value hoặc đồng bộ hợp lệ |
| Code `ScopedValue` không build trên JDK 24 | Chưa bật preview hoặc compiler/runtime lệch phiên bản | `javac --enable-preview --release 24`, `java --enable-preview`; kiểm tra `java --version` |
| Code Java 24 dùng `ShutdownOnFailure` không build trên JDK 27 | `StructuredTaskScope` đổi API độc lập với `ScopedValue` | Cập nhật sang `StructuredTaskScope.open(...)` và `Joiner` theo Javadoc đích |
| Dùng quá nhiều scoped-value keys làm code khó kiểm soát | Phân tán nhiều bindings và key có phạm vi rộng | Gom metadata liên quan thành một `record RequestContext`, giới hạn visibility của key |

## 10. An toàn dữ liệu, hiệu năng và quy tắc triển khai

### 10.1. Context bảo mật cần biên rõ

Javadoc coi một `ScopedValue` key như một **capability**: mã phải truy cập được key mới có thể đọc binding. Vì vậy thường khai báo `private static final` và cung cấp các method đọc giới hạn cho tầng được phép. Nhưng đây **không phải** cơ chế phân quyền thay cho authentication/authorization. Nếu phát tán key hoặc bind một object quyền hạn mutable, nguy cơ sửa/xem dữ liệu vẫn tồn tại.

Với `ThreadLocal`, nguy cơ đáng chú ý là **rò ngữ cảnh sang request sau** trên platform thread trong pool nếu bỏ quên cleanup. Với `ScopedValue`, cần ngăn **dùng binding ở sai boundary** hoặc truyền context sang async task ngoài vòng đời dự kiến. Cả hai phải tuân thủ logging policy, tránh ghi token/secret vào log, và kiểm tra mọi đường exception.

### 10.2. Hiệu năng là lý do phụ, semantics là lý do chính

`ScopedValue` được thiết kế cho một số lượng **khóa tương đối nhỏ**, sử dụng cache lookup và kế thừa có cấu trúc hiệu quả, đặc biệt trong ứng dụng có rất nhiều virtual threads. **Không** suy ra mọi lời gọi `get` trên mọi workload luôn nhanh hơn `ThreadLocal`. Benchmark theo workload thực tế, số key và mô hình tạo thread.

Ghi nhớ: nếu dùng một trăm scoped value khác nhau cho một request, bạn có thể làm giảm hiệu quả cache và độ rõ ràng thiết kế. Một `record RequestContext` gói metadata liên quan thường đơn giản và dễ quản lý hơn.

`ThreadLocal` không bị cấm trong virtual threads; chỉ là số lượng threads lớn khiến mô hình lưu per-thread state nặng có thể tốn bộ nhớ. Những thay đổi khác của Java 24 như Stream Gatherers, Class-File API, cải tiến carrier/synchronization của virtual threads, AOT và mật mã hậu lượng tử không tự thay đổi hợp đồng semantics của `ScopedValue` hay `ThreadLocal`. Hãy đánh giá từng tính năng riêng khi nâng cấp.

### 10.3. Ba bước di trú từ `ThreadLocal` sang `ScopedValue`

1. **Phân loại mọi phép dùng `ThreadLocal`:** chỉ `get` hay có nhiều `set`/`remove`? Nếu có ghi, xác định chúng là **cập nhật nghiệp vụ** hay chỉ thiết lập/cleanup context.
2. **Đưa chỗ thiết lập về boundary:** thay `set(context)` ở đầu request và `remove()` ở cuối bằng `ScopedValue.where(KEY, immutableContext).run/call(...)`. Chuyển dữ liệu cần được cập nhật thành kết quả trả về, thông điệp hoặc object có ownership riêng.
3. **Kiểm tra các nhánh async và integration:** Structured Concurrency có thể kế thừa binding; với thread pool, `CompletableFuture`, callback hay logger dựa trên MDC, cần adapter hoặc chuyển context tường minh. Đối chiếu cả kết quả và tính an toàn dữ liệu, không chỉ xem code compile được.

Mọi thay đổi nên được thử trên JDK đích, bởi `ScopedValue` chuẩn từ 25 nhưng companion API Structured Concurrency có vòng đời preview khác.

## 11. Checklist kiểm thử nhanh

1. **Phiên bản:** chạy `java --version` và `javac --version`; JDK 24 phải bật preview, JDK 25+ không cần preview chỉ vì `ScopedValue`.
2. **Đúng chiều truyền:** caller bind, callee chỉ đọc; ghi rõ khi nào một callee có quyền rebind trong nested scope.
3. **Đúng vòng đời:** sau khi `run/call` kết thúc (bình thường hoặc lỗi), binding phải được phục hồi hoặc hết hiệu lực.
4. **Nesting:** kiểm thử `outer → inner → outer` và ngữ cảnh không bị lưu lại sau request.
5. **Không có binding:** kiểm thử `get()`, `isBound()`, `orElse(...)` theo yêu cầu nghiệp vụ.
6. **Đa thread:** kiểm thử hai request đồng thời có context khác nhau; không lấy nhầm tenant/request ID.
7. **Task con:** kiểm thử subtasks thuộc `StructuredTaskScope` **đúng JDK**, phân biệt với executor không tự kế thừa binding.
8. **ThreadLocal compatibility:** kiểm tra `finally` cleanup trên success/error, nested restoration, trạng thái thread pool tái sử dụng và MDC.
9. **Data safety:** ưu tiên immutable request context; tránh giá trị chứa mutable map được nhiều thread ghi không đồng bộ.
10. **Nâng cấp:** đối chiếu riêng Javadoc `ScopedValue` và `StructuredTaskScope` theo JDK đích, không dùng mẫu constructor preview Java 24 cho Java 25–27.

## 12. Tài liệu chính thức theo phiên bản

1. [JEP 487 — Scoped Values (Fourth Preview)](https://openjdk.org/jeps/487): mục tiêu và trạng thái **preview của JDK 24**.
2. [Javadoc JDK 24 — `ScopedValue`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.html) và [`ScopedValue.Carrier`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ScopedValue.Carrier.html): `where`, `run`, `call`, `get`, `isBound`, rebinding và inheritance đúng JDK 24.
3. [Oracle JDK 24 — Scoped Values](https://docs.oracle.com/en/java/javase/24/core/scoped-values.html): xác nhận yêu cầu preview và liên kết đặc tả.
4. [Javadoc JDK 24 — `ThreadLocal`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ThreadLocal.html) và [`InheritableThreadLocal`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/InheritableThreadLocal.html): giá trị per-thread, `set/remove`, inheritance.
5. [Javadoc JDK 24 — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): kế thừa binding vào subtasks được tạo trong scope (JEP 499 preview).
6. [JEP 506 — Scoped Values](https://openjdk.org/jeps/506) và [Javadoc JDK 25 — `ScopedValue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ScopedValue.html): **mốc chuẩn hóa từ Java 25**.
7. [Javadoc JDK 27 — `ScopedValue`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html) và [`StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): đối chiếu kiến thức còn áp dụng trên JDK mới, phân biệt trạng thái chuẩn của scoped values với preview của structured concurrency.
