# ThreadLocal và việc quản lý ngữ cảnh với số lượng tác vụ lớn

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Giải thích `ThreadLocal` lưu giá trị riêng theo thread và phân biệt vòng đời giá trị với vòng đời task/request.
- Nhận diện rủi ro giữ dữ liệu cũ khi worker thread được tái sử dụng trong thread pool.
- Dùng `remove()` và `try/finally` để quản lý context an toàn qua ranh giới tác vụ.
- Phân biệt `ThreadLocal` với `InheritableThreadLocal` và hiểu vì sao cơ chế kế thừa không giải quyết propagation qua executor.
- Đánh giá chi phí bộ nhớ khi hàng nghìn hoặc hàng triệu virtual thread giữ ThreadLocal value.
- Chọn giữa truyền context tường minh, `ThreadLocal`, `ScopedValue` và cơ chế context propagation của framework.
- Chẩn đoán context bị rò rỉ, sai tenant/request, sai trace ID hoặc tăng bộ nhớ do ThreadLocal.

## 1. Context là gì và vì sao ứng dụng cần quản lý nó?

Trong một ứng dụng server, nhiều tác vụ đồng thời có thể cần truy cập một số thông tin xuyên suốt call stack:

- Request ID hoặc trace ID để liên kết log và distributed trace.
- User identity, tenant ID hoặc quyền truy cập.
- Locale, timezone hoặc thông tin định dạng.
- Transaction context hoặc thông tin kết nối hiện hành.
- Metadata dùng bởi logging framework, chẳng hạn MDC.

Nếu mọi method đều nhận các giá trị này qua tham số, chữ ký method có thể dài hơn. Một số framework vì thế dùng context gắn với thread để code ở sâu trong call stack có thể truy cập thông tin mà không phải truyền tham số qua từng tầng.

`ThreadLocal` cung cấp một biến có giá trị riêng cho từng thread. Mỗi thread đọc và ghi giá trị của chính nó thông qua cùng một đối tượng `ThreadLocal`.

Điểm quan trọng là **ThreadLocal gắn dữ liệu với thread, không gắn dữ liệu với request hoặc task**. Nếu một thread xử lý nhiều request liên tiếp, giá trị của request trước có thể vẫn còn khi request sau bắt đầu, trừ khi ứng dụng chủ động thay thế hoặc xóa nó.

## 2. Cách `ThreadLocal` hoạt động

### 2.1. Mỗi thread có một giá trị riêng

Ví dụ đơn giản:

```java
private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

void handle(String requestId) {
    REQUEST_ID.set(requestId);
    try {
        serviceCall();
    } finally {
        REQUEST_ID.remove();
    }
}

void serviceCall() {
    String requestId = REQUEST_ID.get();
    System.out.println("request=" + requestId);
}
```

Hai thread gọi `handle()` đồng thời có thể lưu hai request ID khác nhau trong cùng biến `REQUEST_ID`. Việc một thread gọi `set()` không ghi đè giá trị của thread khác.

### 2.2. `ThreadLocal` không phải một biến static có một giá trị dùng chung

Trường `REQUEST_ID` trong ví dụ là static để các tầng code có thể truy cập cùng một key. Giá trị thực tế được quản lý riêng theo từng thread. Có thể hình dung:

```text
Thread A  -> REQUEST_ID = "req-101"
Thread B  -> REQUEST_ID = "req-202"
Thread C  -> REQUEST_ID = null / chua set
```

Đây là cách nhìn khái niệm. Trong OpenJDK/HotSpot, mỗi `Thread` có cấu trúc `ThreadLocalMap` riêng để lưu các entry của ThreadLocal. Đây là chi tiết triển khai; ứng dụng nên dựa vào contract của `ThreadLocal`, không phụ thuộc layout hoặc thuật toán nội bộ của map.

### 2.3. `get()`, `set()`, `remove()` và `withInitial()`

- `set(value)` đặt giá trị cho thread hiện tại.
- `get()` lấy giá trị của thread hiện tại. Nếu thread chưa có entry, `initialValue()` được gọi để tạo giá trị ban đầu.
- `remove()` xóa entry của thread hiện tại. Lần `get()` tiếp theo có thể gọi lại `initialValue()`.
- `ThreadLocal.withInitial(supplier)` tạo ThreadLocal với hàm cung cấp giá trị ban đầu.

Ví dụ:

```java
private static final ThreadLocal<StringBuilder> BUFFER =
        ThreadLocal.withInitial(StringBuilder::new);

void format() {
    StringBuilder buffer = BUFFER.get();
    buffer.setLength(0);
    buffer.append("hello");
    consume(buffer.toString());
}
```

`StringBuilder` được tạo lần đầu khi thread gọi `get()`. Với platform thread pool, giá trị có thể tồn tại suốt thời gian worker sống và được dùng lại qua nhiều task. Với virtual thread, mỗi virtual thread có thể tạo một `StringBuilder` riêng; điều này cần được cân nhắc khi số lượng tác vụ đồng thời rất lớn.

## 3. Vòng đời ThreadLocal value và vòng đời task không giống nhau

### 3.1. Worker thread được tái sử dụng

Một thread pool thường tạo một số worker rồi dùng lại chúng cho nhiều task:

```mermaid
flowchart TD
    A[Worker thread duoc tao] --> B[Task A: set context A]
    B --> C[Task A ket thuc]
    C --> D{Da remove context?}
    D -->|Co| E[Worker san sang voi context sach]
    D -->|Khong| F[Context A van con tren worker]
    E --> G[Task B: set context B]
    F --> H[Task B co the doc nham context A]
    G --> I[Task B ket thuc va cleanup]
```

Nếu task A đặt request ID nhưng không xóa, worker có thể giữ request ID đó sau khi task kết thúc. Khi task B chạy trên cùng worker và code B đọc ThreadLocal trước khi đặt giá trị mới, nó có thể quan sát context cũ.

Hậu quả có thể là:

- Log của request B mang request ID của request A.
- Một tenant hoặc user identity bị sử dụng nhầm trong task tiếp theo.
- Dữ liệu request hoặc object graph lớn bị giữ trong worker lâu hơn dự kiến.
- Test chạy riêng lẻ thành công nhưng test chạy song song hoặc chạy lặp lại thất bại.

### 3.2. Xóa ở ranh giới tác vụ

Với context chỉ có ý nghĩa trong một task, đặt và xóa trong `try/finally`:

```java
void executeRequest(Request request) {
    REQUEST_CONTEXT.set(RequestContext.from(request));
    try {
        application.handle(request);
    } finally {
        REQUEST_CONTEXT.remove();
    }
}
```

`finally` chạy cả khi xử lý thành công lẫn khi có exception hoặc return sớm. Đặt cleanup ở ranh giới lifecycle của task, nơi chắc chắn bao quanh toàn bộ code cần context.

Không nên chỉ xóa trong nhánh thành công. Nếu exception bỏ qua cleanup, worker vẫn có thể giữ context của request lỗi.

### 3.3. Context lồng nhau cần khôi phục giá trị trước đó

Một method có thể tạm thay context trong khi vẫn nằm bên trong một context rộng hơn. Trong trường hợp đó, xóa vô điều kiện khi method con kết thúc sẽ làm mất context của caller. Hãy lưu và khôi phục giá trị cũ:

```java
private static final ThreadLocal<RequestContext> CURRENT = new ThreadLocal<>();

static void withContext(RequestContext next, Runnable action) {
    RequestContext previous = CURRENT.get();
    CURRENT.set(next);
    try {
        action.run();
    } finally {
        if (previous == null) {
            CURRENT.remove();
        } else {
            CURRENT.set(previous);
        }
    }
}
```

Mẫu này giả định `null` có nghĩa là không có context. Nếu `null` là một giá trị hợp lệ trong domain, hãy dùng một sentinel hoặc abstraction lưu cả trạng thái bound/unbound. Khi context có thể lồng nhau, khôi phục giá trị trước đó là điều cần thiết.

## 4. Rủi ro bộ nhớ trong `ThreadLocalMap`

### 4.1. Weak key không đồng nghĩa value tự động được giải phóng ngay

Trong implementation OpenJDK, entry của `ThreadLocalMap` giữ key bằng weak reference đến đối tượng `ThreadLocal`, nhưng giữ value bằng strong reference. Có thể mô tả đơn giản:

```text
Thread
  -> ThreadLocalMap
       -> Entry
            -> weak key: ThreadLocal
            -> strong value: RequestContext / Buffer / Object graph
```

Nếu đối tượng `ThreadLocal` không còn strong reference ở nơi khác, weak key có thể được thu gom. Tuy nhiên, value không tự biến mất ngay tại thời điểm đó; entry stale có thể tiếp tục giữ value cho đến khi map dọn entry trong các hoạt động nội bộ tiếp theo hoặc thread kết thúc.

Đây là chi tiết triển khai OpenJDK, không phải cấu trúc mà ứng dụng được phép truy cập trực tiếp. Quy tắc thực hành vẫn là: khi một task kết thúc, xóa giá trị ThreadLocal mà task đã đặt.

### 4.2. Value có thể giữ cả object graph lớn

Một value nhỏ có thể tham chiếu đến nhiều object:

```text
ThreadLocal value
   -> RequestContext
       -> AuthenticatedUser
       -> Request DTO
       -> Parsed payload
       -> Cache / buffer
```

Nếu worker thread sống lâu, chỉ một entry ThreadLocal cũng có thể giữ toàn bộ đồ thị này. Heap dump có thể cho thấy đường tham chiếu từ thread đến ThreadLocal value; MAT có thể giúp lần theo GC roots và retained heap.

### 4.3. ClassLoader leak trong ứng dụng container

Trong application server, thread pool của container có thể sống lâu hơn web application được deploy. Nếu ThreadLocal value hoặc key tham chiếu đến class do application class loader tải, worker thread còn giữ tham chiếu có thể khiến class loader cũ không được thu hồi sau undeploy/redeploy.

Khi điều tra Metaspace tăng sau nhiều lần redeploy, hãy kiểm tra:

- ThreadLocal của thư viện hoặc ứng dụng.
- Worker thread của container còn sống.
- Context class loader (TCCL) bị thay đổi nhưng không khôi phục.
- Listener, static registry, timer hoặc executor chưa shutdown.
- Object value giữ class, callback hoặc class loader của deployment cũ.

Không phải mọi Metaspace tăng đều do ThreadLocal; cần xem heap dump, class loader statistics và class unloading log để xác nhận.

## 5. `InheritableThreadLocal` không phải context propagation tổng quát

### 5.1. Kế thừa khi tạo thread con

`InheritableThreadLocal` cho phép thread con nhận giá trị được kế thừa từ thread cha tại thời điểm thread con được tạo:

```java
private static final InheritableThreadLocal<String> TRACE_ID =
        new InheritableThreadLocal<>();

void parent() {
    TRACE_ID.set("trace-123");
    Thread child = new Thread(() -> {
        System.out.println(TRACE_ID.get()); // trace-123
    });
    child.start();
}
```

Mặc định, `childValue(parentValue)` trả về chính tham chiếu value của thread cha. Nó không tự deep-copy object. Nếu value mutable và cả hai thread cùng sửa, chúng có thể đang chia sẻ cùng object.

### 5.2. Thread pool làm lộ giới hạn của cơ chế kế thừa

Worker thread của pool thường được tạo trước khi task được submit. `InheritableThreadLocal` sao chép giá trị lúc tạo thread, không sao chép lại context mỗi khi pool nhận task mới.

Do đó, một task được submit sau này không tự động truyền context hiện tại của thread submit sang worker đã tồn tại. Ngược lại, worker được tạo trong lúc parent đang mang context có thể giữ context đó suốt vòng đời worker, kể cả khi chạy task của request khác.

Đây là lý do không nên dùng `InheritableThreadLocal` như một cơ chế truyền context tổng quát cho executor, scheduler hoặc hệ thống async.

### 5.3. Cần hiểu semantics khi dùng virtual thread

Virtual thread được tạo như một thread Java mới và có thể kế thừa `InheritableThreadLocal` theo cấu hình builder. Có thể tắt kế thừa khi tạo virtual thread:

```java
Thread thread = Thread.ofVirtual()
        .inheritInheritableThreadLocals(false)
        .start(() -> processTask());
```

Kế thừa có thể hữu ích với một số context nhỏ, bất biến và có chủ đích. Nhưng nếu mỗi task mang một object graph lớn, việc sao chép hoặc giữ reference qua nhiều virtual thread có thể làm tăng bộ nhớ đáng kể. Hãy quyết định dựa trên semantics của task và cấu hình thread creation thực tế.

## 6. `ThreadLocal` trong ứng dụng dùng virtual thread

### 6.1. Virtual thread vẫn hỗ trợ ThreadLocal

Virtual thread là thread Java thực thụ ở cấp API và có thể dùng `ThreadLocal`. Giá trị được gắn với virtual thread, không phải với carrier thread đang chạy nó tại một thời điểm.

Một virtual thread có thể unmount khỏi carrier khi thực hiện thao tác blocking có thể suspend, rồi được mount lên carrier khác khi tiếp tục. ThreadLocal value vẫn thuộc về virtual thread đó trong suốt vòng đời của nó.

Không nên nhầm:

- ThreadLocal của virtual thread không trở thành ThreadLocal của carrier.
- Hai virtual thread chạy luân phiên trên cùng carrier không tự chia sẻ ThreadLocal value.
- Carrier thread không phải nơi lưu context của từng virtual task.

### 6.2. Chi phí khi số lượng tác vụ đồng thời rất lớn

Với platform thread pool có 100 worker, một ThreadLocal tạo buffer lớn có thể tạo khoảng 100 buffer được giữ theo worker. Với virtual thread, nếu một triệu virtual thread cùng gọi `ThreadLocal.withInitial()` và giữ value, có thể có tới một triệu value riêng trong cùng giai đoạn hoạt động.

Ví dụ không phù hợp ở quy mô lớn:

```java
private static final ThreadLocal<byte[]> SCRATCH =
        ThreadLocal.withInitial(() -> new byte[256 * 1024]);

void handle() {
    byte[] buffer = SCRATCH.get();
    // Xu ly request...
}
```

Nếu nhiều virtual thread cùng hoạt động và mỗi thread khởi tạo buffer 256 KiB, tổng bộ nhớ có thể tăng rất nhanh. `ThreadLocal` không tạo một buffer dùng chung cho tất cả virtual thread.

### 6.3. Đừng dùng ThreadLocal như object pool theo virtual thread

Một lý do phổ biến để dùng ThreadLocal trên platform thread là giữ một formatter, parser hoặc buffer để tái sử dụng trên worker. Mô hình đó dựa vào số worker tương đối ổn định.

Virtual thread thường được tạo theo task và kết thúc sau task. Nếu mỗi virtual thread giữ một object lớn, việc tái sử dụng gần như không có giữa các task nhưng vẫn có chi phí tạo và giữ object trong suốt task. Đối với virtual thread, hãy cân nhắc:

- Tạo object nhỏ trong phạm vi task và để GC thu hồi khi không còn dùng.
- Dùng buffer có giới hạn và pool độc lập nếu có bằng chứng cần tái sử dụng.
- Dùng API streaming hoặc xử lý theo chunk để tránh buffer lớn.
- Truyền dependency/context tường minh thay vì gắn nhiều object vào ThreadLocal.
- Giới hạn concurrency nếu mỗi task cần giữ lượng bộ nhớ lớn.

Không có quy tắc rằng mọi ThreadLocal đều xấu với virtual thread. ThreadLocal cho context nhỏ, rẻ và có vòng đời rõ ràng vẫn có thể phù hợp. Cần tránh giả định mỗi ThreadLocal value chỉ tồn tại một lần cho cả application.

## 7. `ScopedValue`: context bất biến trong một phạm vi động

### 7.1. Ý tưởng của ScopedValue

`ScopedValue` cung cấp cách truyền một giá trị bất biến qua call stack trong một dynamic scope. Thay vì đặt một giá trị có thể thay đổi trên thread rồi tự nhớ xóa, caller thiết lập binding cho một phạm vi; khi phạm vi kết thúc, binding tự hết hiệu lực.

`ScopedValue` được hoàn thiện trong Java 25 (JEP 506). Trên các JDK trước đó, API này từng xuất hiện dưới dạng preview với cú pháp hoặc semantics có thể thay đổi; cần dùng tài liệu đúng phiên bản.

### 7.2. Ví dụ cơ bản trên Java 25+

```java
import java.lang.ScopedValue;

final class RequestContextHolder {
    static final ScopedValue<RequestContext> CURRENT =
            ScopedValue.newInstance();

    static void handle(RequestContext context) {
        ScopedValue.where(CURRENT, context).run(() -> {
            serviceCall();
        });
    }

    static void serviceCall() {
        RequestContext context = CURRENT.get();
        audit(context.requestId());
    }
}
```

Trong phạm vi callback được chạy bởi `run()`, code có thể đọc binding qua `CURRENT.get()`. Khi callback kết thúc bình thường hoặc bằng exception, binding được khôi phục về phạm vi trước đó.

### 7.3. Đặc tính và giới hạn

- Binding có phạm vi động, tự kết thúc khi operation scope kết thúc.
- Giá trị được bind không thể bị thay đổi bằng cách gọi `set()` như ThreadLocal.
- Có thể lồng scope và tạm bind một giá trị khác; khi scope con kết thúc, binding trước đó được khôi phục.
- `ScopedValue` phù hợp với context bất biến như request metadata, security identity hoặc trace context.
- Nó không thay thế mọi nhu cầu của ThreadLocal, đặc biệt khi cần trạng thái mutable riêng cho từng thread.

### 7.4. Structured concurrency và truyền binding

Các API structured concurrency được thiết kế để nhóm task con trong một phạm vi vòng đời. Khi dùng API và phiên bản JDK hỗ trợ semantics kế thừa ScopedValue, task con được tạo trong structured scope có thể đọc binding của scope cha.

Không nên suy rộng điều đó thành mọi `Executor`, `CompletableFuture` hoặc thread bất kỳ đều tự động nhận binding. Với executor không nằm trong structured scope, hãy kiểm tra contract cụ thể và truyền context theo cơ chế được hỗ trợ.

## 8. Chọn cách truyền context phù hợp

| Cách làm | Phù hợp khi | Hạn chế cần nhớ |
|---|---|---|
| Truyền tham số tường minh | Context là dependency nghiệp vụ rõ ràng; cần dễ kiểm thử và theo dõi | Có thể làm chữ ký method dài hơn |
| `ThreadLocal` | Context cần truy cập xuyên call stack trên cùng thread và có lifecycle cleanup rõ | Không tự propagate qua async; dễ rò rỉ trên thread pool |
| `InheritableThreadLocal` | Cần kế thừa lúc tạo thread con theo semantics cụ thể | Không truyền context theo từng task của pool; có thể chia sẻ mutable value |
| `ScopedValue` | Context bất biến, gắn với dynamic scope; JDK hỗ trợ | Không phải storage mutable tổng quát; propagation phụ thuộc API task/scope |
| Framework context propagation | Reactor, tracing, logging hoặc framework có abstraction riêng | Cần hiểu integration và điểm capture/restore context |

### 8.1. Truyền context tường minh

Với logic nghiệp vụ, truyền context qua tham số thường làm dependency dễ thấy:

```java
Response handle(Request request, RequestContext context) {
    return service.process(request, context);
}
```

Nó giúp unit test độc lập với trạng thái thread và tránh context ẩn. Nếu context cần qua nhiều tầng, có thể gom thành một object nhỏ, bất biến.

### 8.2. Context propagation qua executor

Nếu cần truyền context sang task chạy trên worker khác, hãy capture context tại thời điểm submit và restore/cleanup trên worker:

```java
static Runnable wrapWithContext(RequestContext captured, Runnable task) {
    return () -> {
        RequestContext previous = CURRENT.get();
        if (captured == null) {
            CURRENT.remove();
        } else {
            CURRENT.set(captured);
        }

        try {
            task.run();
        } finally {
            if (previous == null) {
                CURRENT.remove();
            } else {
                CURRENT.set(previous);
            }
        }
    };
}
```

Đây là ví dụ minh họa cho một context đơn. Trong production, cần định nghĩa rõ:

- Context nào được capture và có được phép chia sẻ immutable object không?
- Khi task không có context, worker phải xóa context cũ như thế nào?
- Context lồng nhau được khôi phục ra sao?
- Exception, cancellation và task rejection có đi qua cleanup không?
- Context có chứa thông tin nhạy cảm cần được che khỏi log hay không?

Không nên tạo một wrapper riêng cho từng loại context nếu framework đã có cơ chế propagation được hỗ trợ. Với tracing, logging MDC hoặc reactive context, hãy ưu tiên integration chuẩn của thư viện đang dùng.

## 9. Các lỗi context thường gặp trong hệ thống tải lớn

### 9.1. Context của request trước rò sang request sau

Triệu chứng: log của request B mang trace ID hoặc tenant của request A. Nguyên nhân thường là worker thread tái sử dụng nhưng task A không gọi `remove()` hoặc task B không đặt context trước khi đọc.

Cách điều tra:

1. Tìm mọi điểm `ThreadLocal.set()` và `remove()`.
2. Xác định ranh giới task/request thực tế của framework.
3. Kiểm tra nhánh exception, timeout, cancellation và early return.
4. Chạy nhiều request với context khác nhau trên cùng một worker được kiểm soát.
5. Ghi log thread name/ID và context key đã được che phù hợp để xác định việc tái sử dụng.

### 9.2. Context mất sau khi chuyển sang async

Triệu chứng: request thread có trace ID đúng nhưng callback chạy trong executor không có trace ID. Nguyên nhân: ThreadLocal thuộc thread gọi, còn callback chạy trên worker khác.

`CompletableFuture`, executor, scheduler và reactive pipeline có thể chuyển execution giữa nhiều thread. ThreadLocal không tự đi theo task. Hãy capture context ở điểm submit và dùng context propagation integration phù hợp.

### 9.3. Bộ nhớ tăng do ThreadLocal value

Triệu chứng: heap dump cho thấy worker thread giữ nhiều request context, buffer hoặc object graph lớn. Kiểm tra:

- ThreadLocal value nào còn gắn với worker?
- Worker thread sống bao lâu và có được tái sử dụng không?
- Có `remove()` ở mọi nhánh hoàn tất task không?
- `withInitial()` có tạo object lớn cho từng thread không?
- Value có tham chiếu đến request payload, class loader hoặc cache không?

### 9.4. Context propagation làm lộ dữ liệu giữa tenant/user

Context sai không chỉ là vấn đề logging. Nếu ThreadLocal chứa principal, tenant hoặc quyền truy cập và không được thay thế/xóa đúng lúc, task sau có thể chạy với danh tính không đúng.

Hãy xem context như dữ liệu có ranh giới bảo mật:

- Không fallback sang context cũ khi context mới vắng mặt.
- Không truyền principal hoặc tenant qua executor một cách ngầm định nếu không có policy rõ ràng.
- Xóa hoặc restore context ở mọi completion path.
- Không log token, credential hoặc thông tin nhạy cảm.
- Viết test kiểm tra isolation giữa hai task dùng chung worker.

## 10. Công cụ quan sát và chẩn đoán

### 10.1. Thread dump

Lấy thread dump trên HotSpot:

```bash
jcmd <pid> Thread.print -l
```

Thread dump hữu ích để thấy thread pool, trạng thái worker, stack trace và một số lock. Tuy nhiên, nó thường không hiển thị trực tiếp toàn bộ giá trị ThreadLocal. Không thể chỉ nhìn thread dump rồi kết luận chính xác context object nào đang được giữ.

### 10.2. Heap dump và Eclipse MAT

Tạo heap dump:

```bash
jcmd <pid> GC.heap_dump heap.hprof
```

Trong MAT:

- Dùng histogram để tìm class context/buffer có nhiều instance.
- Dùng dominator tree để tìm thread hoặc cấu trúc đang giữ retained heap lớn.
- Dùng paths to GC roots để lần từ thread đến ThreadLocalMap entry và value nếu graph hiển thị.
- So sánh dump trước/sau một workload hoặc sau khi task hoàn tất.

Heap dump có thể tạm dừng hoặc gây overhead đáng kể tùy tùy chọn và kích thước heap. Hãy chọn thời điểm và cách thu thập phù hợp với môi trường.

### 10.3. Java Flight Recorder

JFR có thể giúp quan sát thread lifecycle, allocation, CPU, park và contention. Nó không mặc định ghi toàn bộ nội dung value của ThreadLocal vì value có thể chứa dữ liệu nhạy cảm và cấu trúc tùy ý.

Có thể ghi một recording ngắn:

```bash
jcmd <pid> JFR.start name=context-diagnosis settings=profile duration=60s filename=context-diagnosis.jfr
```

Kết hợp JFR với custom event hoặc log có kiểm soát nếu cần ghi nhận context lifecycle. Chỉ ghi các ID đã được che hoặc token không nhạy cảm; tránh đưa credential vào recording.

### 10.4. Theo dõi số lượng thread và virtual thread

Khi ứng dụng dùng virtual thread, hãy phân biệt số lượng virtual thread đang sống với số carrier platform thread. Một số JDK cung cấp công cụ và event riêng cho virtual thread; cú pháp `jcmd` và mức hỗ trợ thay đổi theo phiên bản. Dùng `jcmd <pid> help` và JFR metadata của runtime đang chạy để xác nhận.

Không suy ra số ThreadLocal value chỉ từ số carrier thread. ThreadLocal của virtual thread gắn với từng virtual thread, nên lượng value có thể tăng theo số tác vụ đang hoạt động.

## 11. Thiết kế context an toàn cho tải lớn

### 11.1. Giữ context nhỏ và bất biến

Context thường chỉ cần những giá trị định danh hoặc metadata nhỏ. Tránh lưu toàn bộ request, payload, entity graph hoặc buffer lớn trong ThreadLocal nếu chỉ cần request ID, tenant ID hoặc locale.

Một context bất biến giúp tránh chia sẻ mutable state ngoài ý muốn:

```java
record RequestContext(String requestId, String tenantId, Locale locale) {}
```

Nếu context được chia sẻ giữa nhiều thread, các field và object mà nó tham chiếu cũng cần có semantics an toàn. Record chỉ làm các component reference final; nó không tự làm object mutable bên trong trở nên immutable.

### 11.2. Đặt lifecycle boundary rõ ràng

- Đặt context tại entry point của request/task.
- Xóa hoặc restore tại `finally`.
- Khi chuyển executor, capture và cài context trên worker theo wrapper hoặc integration được hỗ trợ.
- Khi task kết thúc, không để worker giữ dữ liệu của task cũ.
- Khi shutdown hoặc undeploy, dọn executor, listener và ThreadLocal liên quan.

### 11.3. Dùng ThreadLocal cho dữ liệu thực sự gắn với thread

ThreadLocal phù hợp với dữ liệu như buffer nhỏ hoặc formatter không thread-safe được dùng riêng bởi từng platform worker, nếu lifecycle và dung lượng được kiểm soát. Nó ít phù hợp khi dữ liệu thực chất thuộc request/task và task có thể đổi thread.

Với virtual thread, không dùng ThreadLocal chỉ để giả lập pool object. Nếu một object đắt tiền cần được chia sẻ, hãy xem xét pool hoặc service quản lý tài nguyên độc lập với thread, có giới hạn và concurrency semantics rõ ràng.

### 11.4. Đo trước khi thay đổi

Khi nghi ngờ ThreadLocal tạo áp lực bộ nhớ, đo:

- Số lượng thread/virtual thread đồng thời.
- Kích thước và số lượng ThreadLocal value.
- Allocation rate khi tạo value qua `withInitial()`.
- Retained heap từ thread đến value.
- Context có được cleanup sau task không.
- Latency và throughput trước/sau khi chuyển sang explicit context hoặc ScopedValue.

Không xóa ThreadLocal hàng loạt chỉ dựa trên giả định. Một số thư viện cần ThreadLocal cho đúng semantics; hãy xác định owner và lifecycle trước khi thay đổi.

## 12. Ví dụ chọn chiến lược theo loại tác vụ

| Tình huống | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Request đồng bộ chạy trọn trên một platform worker | ThreadLocal nhỏ, cleanup ở filter/interceptor cuối request | Context gắn với worker trong suốt call stack và có ranh giới cleanup rõ |
| Nhiều request async chuyển qua executor | Explicit context hoặc framework propagation | Task có thể chạy trên thread khác |
| Context bất biến trong call tree và structured child tasks | ScopedValue trên JDK hỗ trợ | Binding có dynamic scope và không cần remove thủ công |
| Virtual thread theo từng request | Explicit context hoặc ScopedValue; ThreadLocal nhỏ nếu cần | Tránh tạo object lớn riêng cho từng virtual thread |
| Buffer tái sử dụng theo worker platform thread | ThreadLocal có giới hạn và reset rõ ràng | Tái sử dụng theo vòng đời worker có thể có lợi nếu benchmark xác nhận |
| Tài nguyên đắt tiền cần giới hạn số lượng | Pool quản lý tài nguyên độc lập với ThreadLocal | Resource lifetime không nên phụ thuộc số thread |
| Security principal/tenant cần qua nhiều tầng | Explicit context hoặc ScopedValue; propagation có kiểm soát | Cần isolation và audit rõ ràng |

## 13. Quy trình rà soát một ThreadLocal trong production

1. **Xác định mục đích:** value đại diện cho thread state, request context hay tài nguyên có thể tái sử dụng?
2. **Tìm điểm set/get/remove:** ghi lại mọi đường gọi và nơi context được khởi tạo.
3. **Xác định thread model:** platform thread pool, virtual thread, scheduler hay reactive execution?
4. **Xác định lifecycle:** task bắt đầu/kết thúc ở đâu, exception và cancellation đi qua nhánh nào?
5. **Kiểm tra propagation:** async task có chạy trên thread khác không; context được capture/restore bằng cách nào?
6. **Kiểm tra value:** có mutable không, có giữ request payload/class loader/buffer lớn không?
7. **Kiểm tra cleanup:** có `finally`, restore nested context và remove sau task không?
8. **Đo bộ nhớ:** dùng heap dump/MAT và JFR để tìm retention hoặc allocation bất thường.
9. **Kiểm tra isolation:** chạy hai task với context khác nhau trên cùng worker và xác nhận không rò chéo.
10. **Chọn phương án:** giữ ThreadLocal, chuyển sang explicit context, ScopedValue hoặc framework propagation dựa trên semantics và phép đo.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| ThreadLocal lưu một giá trị static dùng chung | Mỗi thread có giá trị riêng cho cùng một ThreadLocal key |
| ThreadLocal value tự mất khi request kết thúc | Value tồn tại theo entry/thread cho đến khi bị thay thế, remove hoặc thread kết thúc |
| Worker thread mới cho mỗi request | Thread pool tái sử dụng worker qua nhiều task |
| Weak key bảo đảm value được thu hồi ngay | Entry stale có thể vẫn giữ strong value cho đến khi được dọn |
| `InheritableThreadLocal` truyền context mỗi lần submit task | Nó kế thừa khi tạo thread, không phải khi executor nhận task |
| Inherited value luôn là bản sao độc lập | Mặc định child có thể nhận cùng object reference |
| Virtual thread dùng ThreadLocal của carrier | ThreadLocal value thuộc virtual thread, không thuộc carrier |
| Một ThreadLocal buffer chỉ tạo một lần cho toàn ứng dụng | `withInitial()` tạo value riêng theo từng thread gọi `get()` lần đầu |
| ScopedValue là ThreadLocal có tên mới | ScopedValue có binding bất biến theo dynamic scope và semantics riêng |
| Thread dump luôn hiển thị ThreadLocal value | Thread dump thường không cung cấp nội dung đầy đủ của các value |
| Xóa ThreadLocal chỉ cần ở nhánh thành công | Cleanup phải chạy cả khi exception, timeout hoặc return sớm |

## 15. Tự kiểm tra sau bài học

1. `ThreadLocal` lưu giá trị theo thread hay theo task? Điều gì xảy ra khi worker xử lý nhiều request?
2. Vì sao cần gọi `remove()` trong `finally` ở ranh giới request?
3. Khi context lồng nhau, vì sao cần khôi phục giá trị trước đó thay vì luôn remove?
4. Trong OpenJDK, weak key và strong value của ThreadLocalMap tạo ra rủi ro retention như thế nào?
5. Vì sao `InheritableThreadLocal` không phải cơ chế truyền context đáng tin cậy cho thread pool?
6. Khi virtual thread gọi `ThreadLocal.withInitial()` để tạo buffer 256 KiB, điều gì xảy ra khi có rất nhiều virtual thread đồng thời?
7. ThreadLocal value có đi theo virtual thread khi nó unmount khỏi carrier không?
8. `ScopedValue` khác ThreadLocal ở lifecycle và khả năng thay đổi binding như thế nào?
9. Vì sao không được giả định mọi `CompletableFuture` hoặc executor tự động nhận ScopedValue/ThreadLocal context?
10. Dùng heap dump và MAT để tìm đường tham chiếu từ worker thread đến một value đang giữ request object như thế nào?

## Ghi nhớ

`ThreadLocal` gắn value với thread, không gắn với task. Điều này tiện cho call stack đồng bộ nhưng dễ gây rò context và giữ object lâu khi worker được tái sử dụng. Hãy đặt context ở entry point, cleanup hoặc restore trong `finally`, và không xem `InheritableThreadLocal` là giải pháp propagation cho executor. Virtual thread cũng có ThreadLocal riêng; nếu mỗi task tạo value lớn, tổng bộ nhớ tăng theo số virtual thread đang hoạt động. Với context bất biến có phạm vi rõ, `ScopedValue` trên JDK 25+ là một lựa chọn phù hợp; với logic nghiệp vụ hoặc async flow phức tạp, truyền context tường minh hoặc dùng framework propagation có contract rõ ràng. Khi điều tra, kết hợp heap dump/MAT, JFR, thread dump và test isolation để xác định chính xác lifecycle của context.
