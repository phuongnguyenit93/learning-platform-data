# ThreadLocal và việc dọn dẹp trong môi trường tái sử dụng thread

`ThreadLocal` cho phép mỗi thread giữ một giá trị riêng mà không cần truyền giá trị đó qua mọi lời gọi hàm. Cách làm này thường được dùng cho request context, thông tin tracing, locale hoặc trạng thái tạm thời của thư viện. Với platform thread chạy độc lập cho một tác vụ rồi kết thúc, vòng đời giá trị thường gắn với vòng đời thread. Nhưng trong ứng dụng server, platform thread thường được tái sử dụng qua thread pool: một worker có thể xử lý hàng nghìn request trong suốt thời gian process chạy.

Khi một tác vụ ghi dữ liệu vào `ThreadLocal` mà không xóa sau khi hoàn tất, worker thread có thể giữ object graph của request cũ. Điều này gây tăng heap, giữ dữ liệu nhạy cảm ngoài phạm vi request và thậm chí làm request sau đọc nhầm context của request trước. Vì vậy, với thread pool, **mỗi tác vụ phải quản lý ThreadLocal theo scope của chính tác vụ và dọn nó trên mọi đường thoát**.

Bài học này nằm trong phạm vi quản lý tài nguyên runtime: thread là tài nguyên có chi phí stack và scheduler; dữ liệu gắn với thread cũng có vòng đời và ngân sách bộ nhớ riêng. Việc tái sử dụng worker giúp giảm chi phí tạo thread, nhưng đồng thời khiến trạng thái thread tồn tại lâu hơn từng request.

## 1. ThreadLocal lưu dữ liệu ở đâu?

Một biến `ThreadLocal<T>` không lưu một giá trị dùng chung cho mọi thread. Mỗi thread có vùng `ThreadLocalMap` riêng; map đó liên kết đối tượng `ThreadLocal` với giá trị của thread hiện tại.

```mermaid
flowchart TD
    A[Thread pool] --> B[Platform thread worker-1]
    A --> C[Platform thread worker-2]
    B --> D[ThreadLocalMap của worker-1]
    C --> E[ThreadLocalMap của worker-2]
    D --> F[RequestContext A]
    E --> G[RequestContext B]
```

Cùng một biến `ThreadLocal<RequestContext>` có thể ánh xạ tới `RequestContext A` trên worker-1 và `RequestContext B` trên worker-2. Hai worker không tự động chia sẻ giá trị đó.

Ví dụ:

```java
private static final ThreadLocal<String> CURRENT_USER = new ThreadLocal<>();

void handle(String userId) {
    CURRENT_USER.set(userId);
    processRequest();
}
```

Mỗi thread gọi `handle()` sẽ có giá trị riêng. `static` ở đây chỉ làm cho đối tượng `ThreadLocal` được chia sẻ như một khóa truy cập; giá trị vẫn được lưu riêng trong map của từng thread.

## 2. Vì sao thread pool dễ giữ lại dữ liệu cũ?

Thread pool giữ một số worker sống lâu để nhận nhiều task liên tiếp. Khi task kết thúc, worker quay lại trạng thái rảnh thay vì bị hủy. `ThreadLocalMap` thuộc worker nên vẫn tồn tại giữa các task.

```mermaid
sequenceDiagram
    participant P as Thread pool
    participant W as Worker thread
    participant T as ThreadLocalMap
    P->>W: Chạy request A
    W->>T: set(RequestContext A)
    W-->>P: Request A hoàn tất
    Note over W,T: Worker vẫn sống, context A vẫn còn nếu chưa remove
    P->>W: Chạy request B
    W->>T: get() có thể trả context A nếu B chưa set giá trị mới
    W-->>P: Request B hoàn tất
```

Nếu request A đặt context rồi kết thúc mà không gọi `remove()`, request B có thể gặp ba vấn đề:

1. **Giữ bộ nhớ:** context A và các object mà nó tham chiếu tiếp tục sống cùng worker.
2. **Rò rỉ trạng thái giữa request:** code của B đọc được user, tenant, locale hoặc transaction context của A nếu B không ghi đè giá trị trước khi đọc.
3. **Rò rỉ dữ liệu nhạy cảm:** token, thông tin người dùng hoặc dữ liệu request có thể tồn tại trên worker sau khi request đã kết thúc.

Đây là lý do `ThreadLocal` trong môi trường tái sử dụng thread cần một ranh giới cleanup rõ ràng.

## 3. ThreadLocalMap: weak key nhưng value được giữ mạnh

Trong các implementation OpenJDK phổ biến, `ThreadLocalMap.Entry` giữ khóa `ThreadLocal` thông qua weak reference, nhưng field value là tham chiếu mạnh. Điều này có hệ quả quan trọng:

- Thread còn sống sẽ giữ `ThreadLocalMap` của nó.
- Map giữ các entry.
- Entry giữ value bằng tham chiếu mạnh.
- Nếu `ThreadLocal` key bị GC clear, value vẫn có thể còn trong entry cũ cho tới khi map dọn stale entry.

```text
GC root: live platform thread
  -> threadLocals
    -> ThreadLocalMap
      -> Entry
        -> value (strong reference)
          -> RequestContext
            -> Request
              -> body / headers / byte[]
```

Weak key không đồng nghĩa value được thu hồi ngay. Việc dọn stale entry trong `ThreadLocalMap` diễn ra khi map thực hiện một số thao tác tiếp theo; không có deadline cleanup mà ứng dụng có thể dựa vào. Nếu worker sống lâu và không có hoạt động khiến stale entry được dọn, value có thể tiếp tục bị giữ.

Với `ThreadLocal` được khai báo `static final`, bản thân key thường còn được class giữ mạnh, nên vấn đề phổ biến hơn là value cũ vẫn nằm trong map của worker vì code quên `remove()`. Với `ThreadLocal` tạo cục bộ rồi bỏ tham chiếu, weak key giúp key có thể bị clear nhưng không bảo đảm value được loại tức thì.

## 4. Quy tắc cơ bản: set trong try, remove trong finally

Ở ranh giới một tác vụ độc lập, hãy đặt giá trị trước khi xử lý và gọi `remove()` trong `finally`:

```java
private static final ThreadLocal<RequestContext> CURRENT = new ThreadLocal<>();

void handle(Request request) {
    RequestContext context = buildContext(request);
    CURRENT.set(context);
    try {
        process(request);
    } finally {
        CURRENT.remove();
    }
}
```

`finally` chạy khi xử lý bình thường, có exception hoặc có `return` sớm. Vì vậy, giá trị được dọn kể cả khi request thất bại.

Không viết cleanup chỉ ở cuối đường thành công:

```java
CURRENT.set(context);
process(request);       // Nếu ném exception, dòng sau không chạy
CURRENT.remove();
```

Đoạn này để lại context trên worker nếu `process()` ném exception. Mọi đường thoát cần đi qua cleanup.

### 4.1. remove() khác set(null)

`CURRENT.set(null)` ghi một giá trị `null` vào entry hiện tại; nó không xóa entry khỏi `ThreadLocalMap`. `CURRENT.remove()` xóa liên kết của thread hiện tại với key đó.

Khác biệt còn quan trọng với `ThreadLocal.withInitial()` hoặc `initialValue()`: sau `remove()`, lần `get()` tiếp theo có thể gọi lại `initialValue()` để tạo giá trị mới. Nếu chỉ `set(null)`, entry vẫn tồn tại với value null và lần `get()` không có cùng semantics với trạng thái chưa từng có entry.

Do đó, khi mục tiêu là kết thúc vòng đời context của một tác vụ, dùng `remove()`.

### 4.2. Cleanup phải nằm trong cùng worker thread

Giá trị của `ThreadLocal` thuộc thread gọi `set()`. Gọi `remove()` từ thread điều phối hoặc thread khác không xóa giá trị trong worker. Đặt và dọn context trong cùng task wrapper hoặc cùng worker execution scope.

## 5. Dùng ThreadLocal trong task wrapper

Với executor, cách an toàn là bọc phần công việc trong `try/finally` để mọi task có cùng quy tắc cleanup:

```java
static Runnable withRequestContext(
        RequestContext context,
        Runnable task) {
    return () -> {
        CURRENT.set(context);
        try {
            task.run();
        } finally {
            CURRENT.remove();
        }
    };
}

executor.execute(withRequestContext(context, () -> process(request)));
```

Task wrapper giúp cleanup nằm sát ranh giới thực thi. Nếu nhiều loại task dùng chung executor, có thể chuẩn hóa thành decorator hoặc executor wrapper để không phụ thuộc từng caller nhớ gọi `remove()`.

Không nên chỉ dựa vào việc thread pool sẽ thay worker sau một số task. Worker có thể sống lâu, và thay thread định kỳ không phải chính sách cleanup cho dữ liệu request.

### 5.1. Cleanup trong ThreadPoolExecutor

Một `ThreadPoolExecutor` tùy chỉnh có thể dùng `afterExecute()` như một lớp bảo vệ bổ sung:

```java
class CleaningExecutor extends ThreadPoolExecutor {
    CleaningExecutor(int threads, BlockingQueue<Runnable> queue) {
        super(threads, threads, 0L, TimeUnit.MILLISECONDS, queue);
    }

    @Override
    protected void afterExecute(Runnable task, Throwable failure) {
        try {
            super.afterExecute(task, failure);
        } finally {
            CURRENT.remove();
        }
    }
}
```

Hook này chạy sau khi một task kết thúc trên worker và có thể bảo vệ pool khỏi một số giá trị còn sót. Tuy nhiên, nó chỉ dọn các ThreadLocal mà pool biết rõ. Nó không thể tự tìm và xóa mọi ThreadLocal do thư viện khác tạo; các thành phần sở hữu context vẫn phải cleanup theo hợp đồng. Với `submit()`, exception thường được giữ trong `Future`, nên `Throwable failure` truyền tới `afterExecute()` có thể không chứa exception của task; điều đó không ảnh hưởng yêu cầu cleanup trong `finally`.

## 6. Context lồng nhau: khôi phục giá trị trước đó

Mẫu `set()` rồi `remove()` phù hợp với một task boundary độc lập. Nhưng nếu một hàm được gọi lồng bên trong scope đã có context, gọi `remove()` ở hàm con có thể xóa context của caller.

Ví dụ:

```java
void outer(RequestContext outerContext) {
    CURRENT.set(outerContext);
    try {
        callNested();
        continueOuter();
    } finally {
        CURRENT.remove();
    }
}

void callNested() {
    CURRENT.set(buildNestedContext());
    try {
        doNestedWork();
    } finally {
        CURRENT.remove(); // Xóa cả context mà outer đang cần
    }
}
```

Sau khi `callNested()` kết thúc, `outer` không còn thấy `outerContext`. Với scope lồng nhau, cần lưu giá trị trước đó và khôi phục nó khi đóng scope.

```java
@FunctionalInterface
interface ContextScope extends AutoCloseable {
    @Override
    void close();
}

static ContextScope bind(RequestContext next) {
    RequestContext previous = CURRENT.get();
    CURRENT.set(next);

    return () -> {
        if (previous == null) {
            CURRENT.remove();
        } else {
            CURRENT.set(previous);
        }
    };
}

try (ContextScope ignored = bind(context)) {
    process();
}
```

Khi scope kết thúc, context trước đó được khôi phục; nếu trước đó không có context thì entry được remove. Mẫu này giả định `null` biểu thị trạng thái không có context và `CURRENT` không dùng `initialValue()` tạo context mặc định. Nếu ứng dụng có semantics khác, cần lưu cả trạng thái “đã có entry” và giá trị trước đó.

Một scope phải được đóng trên đúng thread đã bind context. Không truyền `ContextScope` sang thread khác để đóng, vì ThreadLocal của mỗi thread là độc lập.

## 7. Executor bất đồng bộ và truyền context

ThreadLocal không tự truyền context theo task được submit sang executor. Thread submit và worker chạy task là hai thread khác nhau; mỗi thread có map riêng.

Nếu cần truyền context, hãy capture dữ liệu cần thiết tại nơi submit và cài đặt trên worker trong một scope có cleanup:

```java
RequestContext captured = CURRENT.get();

executor.execute(() -> {
    RequestContext previous = CURRENT.get();
    try {
        if (captured == null) {
            CURRENT.remove();
        } else {
            CURRENT.set(captured);
        }
        processAsync();
    } finally {
        if (previous == null) {
            CURRENT.remove();
        } else {
            CURRENT.set(previous);
        }
    }
});
```

Ví dụ khôi phục trạng thái worker trước khi task chạy giúp task không để lại context mới sau khi hoàn tất. Trong pool được kiểm soát, trạng thái trước đó thường nên rỗng; việc khôi phục vẫn hữu ích nếu task được chạy trong một scope đã bind context.

### 7.1. Capture context cũng có chi phí vòng đời

Khi task được đưa vào queue, object `captured` được task giữ mạnh cho tới khi task chạy hoặc bị loại bỏ. Nếu context chứa request body lớn, authentication object hoặc graph dữ liệu rộng, queue có thể giữ toàn bộ graph đó lâu hơn request gốc.

Vì vậy:

- Chỉ capture những field thực sự cần cho tác vụ nền.
- Ưu tiên context nhỏ, bất biến và không chứa payload lớn.
- Đặt giới hạn queue và timeout cho task chờ.
- Khi task bị hủy, loại task khỏi queue nếu executor/API hỗ trợ và giải phóng tham chiếu tới context.
- Không capture đối tượng request/response lớn chỉ để truyền một trace ID hoặc tenant ID.

### 7.2. Không giả định ThreadLocal hoạt động xuyên qua async boundary

Các callback của `CompletableFuture`, reactive pipeline hoặc framework async có thể chạy trên thread khác tùy executor và thời điểm hoàn tất. Đọc ThreadLocal bên trong callback mà không có context propagation có thể trả về `null`, context cũ của worker hoặc trạng thái không liên quan.

Ưu tiên truyền context tường minh qua tham số hoặc dùng cơ chế context propagation được framework hỗ trợ. Nếu cần cài context vào ThreadLocal để tương thích thư viện, dùng decorator cài đặt/khôi phục trong `try/finally` ở từng async boundary.

## 8. InheritableThreadLocal không phải cơ chế truyền context cho thread pool

`InheritableThreadLocal` sao chép giá trị từ thread cha sang thread con khi thread con được tạo. Việc sao chép diễn ra ở thời điểm tạo thread, không phải mỗi lần submit task.

Điều này dễ gây nhầm trong thread pool:

- Worker có thể được tạo khi request A đang đặt context; worker thừa hưởng context A.
- Worker sau đó được tái sử dụng cho request B, nhưng giá trị thừa hưởng không tự đổi theo task B.
- Nếu giá trị thừa hưởng chứa object graph lớn, worker có thể giữ graph đó suốt vòng đời của nó.
- Mặc định việc truyền giá trị có thể chỉ sao chép tham chiếu; object mutable có thể bị chia sẻ giữa cha và con.

Không dùng `InheritableThreadLocal` như một cơ chế truyền context theo từng task vào executor. Hãy capture và cài context tường minh cho mỗi task, hoặc dùng cơ chế propagation phù hợp với framework/runtime.

## 9. ThreadLocal với platform thread và virtual thread

Platform thread trong server thường được tái sử dụng bởi pool. Đây là trường hợp cần chú ý nhất tới cleanup giữa các task. Virtual thread thường gắn với một tác vụ và kết thúc sau khi tác vụ hoàn tất, nên giá trị ThreadLocal gắn với virtual thread thường có vòng đời ngắn hơn.

Tuy vậy, không nên coi virtual thread là lý do để bỏ qua quản lý vòng đời:

- ThreadLocal value vẫn được giữ trong suốt thời gian virtual thread sống.
- Một số tác vụ có thể chạy lâu hoặc bị treo, giữ context và object graph lâu hơn dự kiến.
- Tạo rất nhiều virtual thread cùng giữ object lớn có thể làm tổng heap tăng mạnh.
- ThreadLocal không tự giải phóng tài nguyên native, connection hoặc file theo deadline nghiệp vụ.
- Thư viện dùng ThreadLocal để giữ cache lớn có thể làm chi phí bộ nhớ tăng theo số virtual thread.

Nếu context chỉ cần truyền trong một phạm vi lời gọi có cấu trúc, cân nhắc truyền tham số hoặc API scoped context phù hợp với phiên bản JDK/framework. Dù dùng platform hay virtual thread, tài nguyên có yêu cầu đóng xác định vẫn cần cleanup tường minh.

## 10. Chẩn đoán ThreadLocal retention bằng heap dump

Khi nghi ngờ ThreadLocal giữ object, heap dump có thể cho thấy chuỗi tham chiếu tương tự:

```text
GC Root: Java Thread "http-worker-12"
  -> Thread.threadLocals
    -> ThreadLocalMap.table
      -> ThreadLocalMap.Entry.value
        -> RequestContext
          -> Request
            -> byte[] body
```

Quy trình điều tra:

1. Dùng thread dump hoặc metric để xác định worker pool có thread sống lâu và được tái sử dụng.
2. Thu heap dump ở thời điểm heap tăng và mở bằng Eclipse MAT hoặc công cụ tương đương.
3. Tìm `ThreadLocalMap`, `ThreadLocalMap$Entry`, `RequestContext` hoặc class payload lớn trong Histogram.
4. Mở dominator tree để xác định thread/entry nào giữ retained heap đáng kể.
5. Xem Path to GC Roots và lần qua `Thread.threadLocals` tới `Entry.value`.
6. Xác định ThreadLocal key, class sở hữu nó và nơi gọi `set()`.
7. Kiểm tra mọi đường thoát của task có `remove()` hoặc khôi phục context không.
8. So sánh heap dump sau khi sửa dưới cùng workload để xác nhận object request cũ không còn tích lũy.

`ThreadLocalMap` có thể chứa stale entry với key đã clear nhưng value vẫn còn. Vì vậy, đừng chỉ tìm class `ThreadLocal` của ứng dụng; hãy lần từ worker thread qua map và kiểm tra value được giữ.

### 10.1. Metric hỗ trợ

Không có một metric JVM tiêu chuẩn duy nhất đếm chính xác mọi ThreadLocal value. Có thể theo dõi gián tiếp:

- Số platform thread và kích thước từng pool.
- Queue depth, active worker và thời gian task chờ.
- Heap used, post-GC occupancy và retained heap theo class.
- Số lượng `RequestContext`, request payload hoặc class nghiệp vụ sau khi request đã kết thúc.
- Số worker sống lâu, thời gian sống task và tỷ lệ task bị timeout/cancel.

Kết hợp heap dump với code review tại ranh giới task để tìm nơi thiếu cleanup.

## 11. Kiểm thử cleanup trên thread được tái sử dụng

Một test hữu ích là dùng single-thread executor để bảo đảm hai task chạy trên cùng worker. Task đầu đặt context; task tiếp theo xác nhận không nhìn thấy context cũ.

```java
private static final ThreadLocal<String> CURRENT = new ThreadLocal<>();

@Test
void contextIsRemovedBeforeWorkerRunsNextTask() throws Exception {
    ExecutorService executor = Executors.newSingleThreadExecutor();
    try {
        executor.submit(() -> {
            CURRENT.set("request-A");
            try {
                assertEquals("request-A", CURRENT.get());
            } finally {
                CURRENT.remove();
            }
        }).get();

        String nextValue = executor.submit(CURRENT::get).get();
        assertNull(nextValue);
    } finally {
        executor.shutdown();
        assertTrue(executor.awaitTermination(5, TimeUnit.SECONDS));
    }
}
```

Test này xác nhận cleanup trên worker được tái sử dụng. Có thể bổ sung trường hợp `process()` ném exception, return sớm, task bị interrupt hoặc context lồng nhau. Với async context propagation, kiểm tra cả việc context được cài đúng trong task và được khôi phục/xóa sau task.

Không chỉ kiểm tra `ThreadLocal.get()` trên thread test chính, vì mỗi thread có map riêng. Phần xác nhận phải chạy trên cùng worker đã xử lý task đầu.

## 12. Các lỗi thường gặp

- **Set nhưng không remove.** Worker giữ object graph qua nhiều request.
- **Cleanup chỉ ở đường thành công.** Exception, return hoặc cancellation bỏ qua cleanup.
- **Dùng `set(null)` thay cho `remove()`.** Entry vẫn tồn tại và semantics khác trạng thái chưa có giá trị.
- **Gọi remove từ thread điều phối.** Không xóa được giá trị trong worker thread.
- **Cho rằng weak key sẽ tự giải phóng value ngay.** Value được giữ mạnh và stale entry chỉ được dọn khi map thực hiện cleanup phù hợp.
- **Dùng ThreadLocal như context propagation cho executor.** Worker không tự nhận giá trị từ thread submit.
- **Dùng InheritableThreadLocal với pool.** Giá trị được sao chép lúc tạo worker, không cập nhật theo từng task.
- **Nested scope luôn remove.** Hàm con có thể xóa context mà caller vẫn cần; phải khôi phục giá trị trước đó.
- **Capture cả request object cho task nền.** Queue có thể giữ payload lớn sau khi request kết thúc.
- **Giả định virtual thread không cần cleanup.** ThreadLocal vẫn giữ giá trị trong lifetime của virtual thread; tài nguyên ngoài heap vẫn cần đóng tường minh.
- **Dùng afterExecute như biện pháp duy nhất.** Hook chỉ dọn những key mà executor biết; từng thành phần vẫn cần ownership rõ ràng.

## 13. Checklist vận hành

- [ ] Mỗi ThreadLocal có mục đích và owner rõ ràng.
- [ ] Giá trị chỉ được đặt trong scope cần thiết.
- [ ] Task boundary có `try/finally` và gọi `remove()`.
- [ ] Nested scope khôi phục giá trị trước đó thay vì xóa context của caller.
- [ ] Cleanup chạy trên chính worker đã đặt giá trị.
- [ ] Async task capture context nhỏ, bất biến và có giới hạn lifetime.
- [ ] Queue có giới hạn để context của task chờ không giữ heap vô hạn.
- [ ] Không dùng InheritableThreadLocal để giả lập truyền context theo từng task.
- [ ] ThreadLocal value không giữ request/body/credential lâu hơn yêu cầu.
- [ ] Có test hai task liên tiếp trên cùng worker, bao gồm đường exception.
- [ ] Khi nghi ngờ leak, đã xem ThreadLocalMap và Entry.value trong heap dump.
- [ ] Đã xác nhận post-GC heap và retained object ổn định sau khi sửa.

ThreadLocal hữu ích khi cần trạng thái riêng theo thread, nhưng thread pool khiến thread sống lâu hơn từng request. Vì vậy, dữ liệu gắn với worker phải được xem như tài nguyên có vòng đời: đặt trong scope, dùng trong task và xóa hoặc khôi phục trước khi worker nhận task tiếp theo. `remove()` trong `finally` là quy tắc cơ bản; với scope lồng nhau cần khôi phục giá trị cũ; với async boundary cần capture/install/restore có kiểm soát. Khi heap tăng, lần từ worker thread qua `ThreadLocalMap` tới `Entry.value`, đối chiếu với code và xác nhận bằng heap dump sau sửa.
