# ThreadLocal và tài nguyên gắn với luồng được tái sử dụng

ThreadLocal cho phép mỗi thread giữ một giá trị riêng mà không cần truyền giá trị đó qua mọi method parameter. Cách này hữu ích cho request context, transaction context hoặc một số object phục vụ thao tác cục bộ theo thread. Nhưng khi dùng thread pool, một thread thường phục vụ nhiều task nối tiếp nhau. ThreadLocal value có thể tồn tại sau khi task kết thúc và được task tiếp theo nhìn thấy.

Đây là một nguồn gây memory retention, resource leak và rò rỉ dữ liệu giữa các request. Một ThreadLocal chứa buffer lớn có thể giữ heap memory trong suốt thời gian worker sống. Một ThreadLocal chứa JDBC connection có thể giữ connection bị mượn khỏi pool. Một ThreadLocal chứa tenant, user hoặc security context có thể khiến task sau chạy với danh tính của task trước nếu không dọn đúng cách.

Bài học này giải thích cách ThreadLocal lưu value, vì sao thread reuse làm thay đổi vòng đời của value, cách dùng `remove()` trong `finally`, cách xử lý nested context và asynchronous execution, cũng như các lựa chọn khác như Scoped Values. Trọng tâm là quản lý ownership và lifecycle của giá trị được gắn với thread.

Sau bài học, bạn có thể:

- Giải thích quan hệ giữa ThreadLocal, Thread và ThreadLocalMap.
- Nhận diện vì sao thread pool làm value tồn tại qua nhiều task.
- Phân biệt `remove()`, `set(null)` và thread termination.
- Ngăn memory/resource leak bằng cleanup trong `finally`.
- Thiết kế context scope có thể lồng nhau và khôi phục giá trị trước đó.
- Tránh rò rỉ security/tenant context giữa các request.
- Hiểu giới hạn của InheritableThreadLocal và context propagation qua executor.
- Đánh giá ThreadLocal trong ứng dụng dùng virtual threads.
- Biết khi nào nên dùng Scoped Values hoặc truyền context tường minh.

## 1. ThreadLocal giải quyết vấn đề gì?

Thông thường, dữ liệu được truyền giữa các method bằng parameter hoặc object field. Với một call chain sâu, một số context có thể phải đi qua nhiều method chỉ để tới một nơi cần dùng.

ThreadLocal cung cấp một binding riêng cho mỗi thread:

~~~java
private static final ThreadLocal<String> REQUEST_ID =
        new ThreadLocal<>();

static void handle(String requestId) {
    REQUEST_ID.set(requestId);
    try {
        process();
    } finally {
        REQUEST_ID.remove();
    }
}

static void process() {
    System.out.println("request=" + REQUEST_ID.get());
}
~~~

Thread gọi `set()` sẽ nhìn thấy value của chính nó qua `get()`. Thread khác dùng cùng ThreadLocal object sẽ có binding riêng.

### 1.1. ThreadLocal không phải biến toàn cục chia sẻ

Một ThreadLocal object thường được khai báo static để các lớp cùng truy cập một key. Nhưng value không được chia sẻ giữa mọi thread. Mỗi thread có entry riêng.

~~~mermaid
flowchart TD
    K["ThreadLocal key"] --> T1["Thread A"]
    K --> T2["Thread B"]
    K --> T3["Thread C"]
    T1 --> V1["Value A"]
    T2 --> V2["Value B"]
    T3 --> V3["Value C"]
~~~

Các thread dùng cùng key nhưng mỗi thread có value riêng. Nếu Thread A đặt request ID A, Thread B không đọc được request ID A qua cùng key đó.

### 1.2. ThreadLocal không tự tạo task context

ThreadLocal gắn dữ liệu với thread đang thực thi. Nó không tự gắn dữ liệu với:

- Một HTTP request bất kể request chạy trên thread nào.
- Một CompletableFuture chain.
- Một reactive pipeline.
- Một task được submit sang executor khác.
- Một transaction logic có thể đi qua nhiều thread.

Khi task đổi thread, ThreadLocal không tự đi theo task. Khi worker được tái sử dụng, value cũ có thể còn trên worker đó.

## 2. Cách ThreadLocal lưu trữ value

Trong OpenJDK, mỗi Thread có một ThreadLocalMap riêng để lưu các entry của những ThreadLocal đã được dùng trên thread đó. ThreadLocal object là key; value được lưu trong entry.

Mô hình khái quát:

~~~text
Thread
  |
  +-- threadLocals
        |
        +-- Entry(key = ThreadLocal A, value = value A)
        +-- Entry(key = ThreadLocal B, value = value B)
        +-- Entry(key = ThreadLocal C, value = value C)
~~~

Đây là chi tiết triển khai phổ biến của OpenJDK, không phải cấu trúc API mà ứng dụng nên phụ thuộc trực tiếp.

### 2.1. Key là weak reference, value là strong reference

Trong implementation OpenJDK, key của ThreadLocalMap entry được giữ bằng weak reference. Value được giữ bằng strong reference.

Hệ quả quan trọng:

- Nếu ThreadLocal key không còn strong reference ở nơi khác, key có thể bị GC làm cleared.
- Entry có key đã cleared trở thành stale entry.
- Value vẫn có thể được giữ bởi entry cho đến khi ThreadLocalMap dọn entry đó.
- Cleanup thường diễn ra khi map thực hiện các thao tác tiếp theo; không nên dựa vào một thời điểm cleanup xác định.

Vì vậy, weak key không có nghĩa value tự được thu hồi ngay khi key biến mất.

### 2.2. Static ThreadLocal key

Một pattern phổ biến:

~~~java
private static final ThreadLocal<byte[]> BUFFER =
        ThreadLocal.withInitial(() -> new byte[1024 * 1024]);
~~~

Static field giữ ThreadLocal key sống trong suốt vòng đời class loader. Mỗi worker thread có thể giữ một buffer 1 MiB. Nếu pool có 200 worker và mỗi worker đã gọi `get()`, tổng buffer có thể lên tới khoảng 200 MiB.

Vì key vẫn sống, entry không phải stale entry. Value chỉ được giải phóng khi gọi `remove()`, thread kết thúc và map trở nên unreachable, hoặc có lifecycle cleanup khác phù hợp.

### 2.3. Non-static ThreadLocal key

Nếu tạo ThreadLocal trong method:

~~~java
void process() {
    ThreadLocal<byte[]> local =
            ThreadLocal.withInitial(() -> new byte[4 * 1024 * 1024]);
    local.get();
}
~~~

Sau khi method kết thúc, local key có thể không còn strong reference. Nhưng value có thể vẫn nằm trong ThreadLocalMap của worker thread qua một stale entry cho tới khi map dọn nó. Đây là lý do tạo ThreadLocal tạm trong method không tự giải quyết resource retention.

Không nên dựa vào weak key để thay `remove()`.

## 3. Vì sao thread pool làm thay đổi lifecycle?

Với thread tạo mới cho mỗi task, thread thường kết thúc sau task. Khi thread kết thúc, các object gắn với thread có thể trở nên unreachable cùng thread. Thread pool lại giữ worker sống để tái sử dụng.

~~~mermaid
flowchart TD
    A["Worker thread được tạo"] --> B["Task A: set ThreadLocal"]
    B --> C["Task A hoàn tất"]
    C --> D["Worker vẫn sống trong pool"]
    D --> E["Task B chạy trên cùng worker"]
    E --> F["Task B đọc được value còn sót"]
~~~

Task hoàn tất không làm worker thread kết thúc. Vì vậy, ThreadLocal value có thể tồn tại qua ranh giới task.

### 3.1. Ví dụ rò rỉ request context

~~~java
private static final ThreadLocal<String> CURRENT_USER =
        new ThreadLocal<>();

static void handleRequest(String user) {
    CURRENT_USER.set(user);
    processRequest();
    // Lỗi: không xóa value khi task kết thúc.
}

static void processRequest() {
    audit(CURRENT_USER.get());
}
~~~

Nếu worker xử lý request tiếp theo nhưng code path đó không gọi `set()`, `get()` có thể trả về user của request trước. Đây là lỗi correctness và có thể trở thành vấn đề bảo mật nếu context quyết định quyền truy cập hoặc tenant.

### 3.2. Ví dụ memory retention

~~~java
private static final ThreadLocal<byte[]> REQUEST_BUFFER =
        new ThreadLocal<>();

static void handleLargeRequest() {
    REQUEST_BUFFER.set(new byte[32 * 1024 * 1024]);
    parseRequest(REQUEST_BUFFER.get());
    // Nếu không remove, worker giữ buffer sau khi request xong.
}
~~~

Nếu nhiều worker từng xử lý request lớn, mỗi worker có thể giữ một buffer lớn dù không còn task nào cần nó. Heap sau GC có thể vẫn cao vì buffer còn reachable từ ThreadLocalMap của worker.

### 3.3. Ví dụ resource leak

~~~java
private static final ThreadLocal<Connection> CONNECTION =
        new ThreadLocal<>();

static void handleTransaction(DataSource dataSource)
        throws SQLException {
    Connection connection = dataSource.getConnection();
    CONNECTION.set(connection);
    performDatabaseWork(connection);
    // Lỗi: connection chưa được trả về pool và binding chưa được xóa.
}
~~~

Connection vẫn bị pool xem là borrowed. Việc request kết thúc hoặc local variable hết scope không trả connection về pool. Cần đóng connection theo ownership contract rồi xóa binding.

## 4. remove(), set(null) và thread termination

Ba hành động này không tương đương.

| Hành động | Kết quả | Khi dùng |
|---|---|---|
| `remove()` | Xóa binding của key trên thread hiện tại | Kết thúc scope và muốn bỏ value |
| `set(null)` | Giữ entry nhưng value là null | Chỉ khi null là trạng thái có ý nghĩa theo contract |
| Thread kết thúc | Thread và map của nó có thể trở nên unreachable | Lifecycle thread kết thúc; không phù hợp làm cleanup trong pool |

### 4.1. Vì sao set(null) không thay remove?

`set(null)` đặt value thành null nhưng không có nghĩa entry được xóa khỏi ThreadLocalMap. Key vẫn được map giữ như entry đang tồn tại.

Nếu mục tiêu là bỏ binding và cho phép value trước đó được giải phóng khi không còn reference khác, hãy dùng:

~~~java
THREAD_LOCAL.remove();
~~~

### 4.2. remove() chỉ tác động thread hiện tại

Gọi `remove()` trên Thread A không xóa value của Thread B. Nếu một context được thiết lập trên nhiều worker, mỗi worker phải dọn binding của chính nó.

### 4.3. remove() không tự close resource

Nếu value là `Connection`, `InputStream` hoặc resource khác, `remove()` chỉ bỏ binding trong ThreadLocal. Nó không thay thế:

- `Connection.close()`.
- `InputStream.close()`.
- `Socket.close()`.
- Trả permit về semaphore.

Nếu value sở hữu resource, phải đóng resource trước rồi mới xóa binding.

## 5. Pattern cơ bản: set và remove trong finally

Pattern an toàn nhất cho context có lifecycle theo một task:

~~~java
private static final ThreadLocal<String> REQUEST_ID =
        new ThreadLocal<>();

static void handle(String requestId) {
    REQUEST_ID.set(requestId);
    try {
        process();
    } finally {
        REQUEST_ID.remove();
    }
}
~~~

`finally` chạy khi method kết thúc bình thường hoặc do exception. Điều này ngăn binding của task hiện tại bị để lại trên worker.

### 5.1. Đừng chỉ remove ở happy path

Không nên:

~~~java
REQUEST_ID.set(requestId);
process();
REQUEST_ID.remove();
~~~

Nếu `process()` ném exception, dòng remove không chạy. Luôn đặt cleanup trong `finally` hoặc dùng một scope abstraction tự đóng.

### 5.2. Với value có resource

Nếu ThreadLocal thực sự phải giữ một resource theo thread:

~~~java
private static final ThreadLocal<Connection> CURRENT_CONNECTION =
        new ThreadLocal<>();

static void inTransaction(DataSource dataSource) throws SQLException {
    Connection connection = dataSource.getConnection();
    CURRENT_CONNECTION.set(connection);
    try {
        connection.setAutoCommit(false);
        performWork(connection);
        connection.commit();
    } catch (SQLException | RuntimeException e) {
        try {
            connection.rollback();
        } catch (SQLException rollbackFailure) {
            e.addSuppressed(rollbackFailure);
        }
        throw e;
    } finally {
        try {
            connection.close();
        } finally {
            CURRENT_CONNECTION.remove();
        }
    }
}
~~~

Ví dụ minh họa ownership: method acquire connection, do đó method chịu trách nhiệm trả nó về pool và xóa binding. Code production cần quyết định chính xác exception contract, transaction manager và hành vi khi close thất bại. Nếu không cần truy cập connection ngầm qua call chain, truyền connection tường minh hoặc dùng transaction manager thường dễ kiểm soát hơn.

### 5.3. Đảm bảo cleanup khi acquire thất bại

Nếu việc acquire resource thất bại trước khi ThreadLocal được set, không có resource để close. Khi code có nhiều bước khởi tạo, cần cấu trúc try/finally sao cho chỉ đóng resource đã acquire thành công và luôn remove binding nếu binding có thể đã được tạo.

Với tài nguyên implement AutoCloseable, try-with-resources thường rõ ràng hơn việc tự quản lý close. ThreadLocal chỉ nên lưu reference khi thật sự cần truy cập theo thread; nó không thay thế ownership model.

## 6. Context lồng nhau và khôi phục giá trị trước đó

Một helper có thể được gọi trong context khác. Nếu helper luôn gọi `remove()` ở cuối, nó có thể xóa context của caller.

Ví dụ:

1. Caller đặt tenant A.
2. Caller gọi helper tạm đặt tenant B.
3. Helper hoàn tất.
4. Caller cần tiếp tục thấy tenant A.

### 6.1. Lưu và khôi phục context

~~~java
private static final ThreadLocal<String> TENANT =
        new ThreadLocal<>();

static void runWithTenant(String tenant, Runnable action) {
    String previous = TENANT.get();
    if (tenant == null) {
        TENANT.remove();
    } else {
        TENANT.set(tenant);
    }

    try {
        action.run();
    } finally {
        if (previous == null) {
            TENANT.remove();
        } else {
            TENANT.set(previous);
        }
    }
}
~~~

Helper lưu giá trị trước khi thay đổi và khôi phục sau khi action hoàn tất. Nếu context có thể chứa null như một giá trị nghiệp vụ thật, cần một sentinel hoặc abstraction lưu cả trạng thái “không có binding” và “có binding với null”.

### 6.2. Scope abstraction

Có thể đóng gói việc khôi phục thành AutoCloseable:

~~~java
final class TenantScope implements AutoCloseable {
    private static final ThreadLocal<String> CURRENT =
            new ThreadLocal<>();

    private final String previous;

    private TenantScope(String tenant) {
        previous = CURRENT.get();
        if (tenant == null) {
            CURRENT.remove();
        } else {
            CURRENT.set(tenant);
        }
    }

    static TenantScope open(String tenant) {
        return new TenantScope(tenant);
    }

    static String current() {
        return CURRENT.get();
    }

    @Override
    public void close() {
        if (previous == null) {
            CURRENT.remove();
        } else {
            CURRENT.set(previous);
        }
    }
}
~~~

Dùng:

~~~java
try (TenantScope ignored = TenantScope.open("tenant-A")) {
    service.handle();
}
~~~

Ví dụ này giả định scope được mở và đóng trên cùng thread, theo thứ tự LIFO. Không truyền scope sang thread khác hoặc đóng sai thứ tự. Với nhiều context key và nested scopes phức tạp, dùng một context object/stack có contract rõ ràng.

## 7. ThreadLocal.withInitial và lifecycle của value

`ThreadLocal.withInitial(supplier)` tạo value khi thread gọi `get()` lần đầu sau khi chưa có binding hoặc sau `remove()`.

~~~java
private static final ThreadLocal<StringBuilder> BUILDER =
        ThreadLocal.withInitial(StringBuilder::new);
~~~

Mỗi thread có StringBuilder riêng. Điều này có thể giảm allocation lặp lại trong worker pool, nhưng value tiếp tục được giữ giữa các task cho tới khi bị xóa hoặc thread kết thúc.

### 7.1. Initializer có thể tạo object lớn

Nếu supplier tạo buffer, parser hoặc formatter lớn, mọi worker từng gọi get có thể giữ một instance. Hãy tính tổng theo số worker và lifecycle thread.

### 7.2. remove() khiến initializer chạy lại

Sau:

~~~java
BUILDER.remove();
StringBuilder next = BUILDER.get();
~~~

`get()` sẽ gọi initializer để tạo value mới. Đây là hành vi hữu ích khi mỗi task cần state sạch, nhưng có thể làm mất lợi ích tái sử dụng nếu value được tạo lại thường xuyên.

### 7.3. Reset hay remove?

Có hai chiến lược khác nhau:

- **Reset:** giữ object và đặt lại nội dung/trạng thái giữa các task. Giảm allocation nhưng phải xóa sạch mọi dữ liệu nhạy cảm và trạng thái cũ.
- **Remove:** bỏ binding để value không còn được ThreadLocalMap giữ. Có thể tăng allocation khi task tiếp theo cần value mới.

Chọn theo memory budget, object cost và yêu cầu bảo mật. Nếu object có resource bên ngoài, reset phải theo contract; không giữ resource chỉ để tiết kiệm allocation nếu lifecycle khó kiểm soát.

## 8. ThreadLocal và các loại dữ liệu thường gặp

| Dữ liệu | Lợi ích | Rủi ro/lưu ý |
|---|---|---|
| Request ID | Logging/tracing thuận tiện | Phải clear ở cuối task |
| User/tenant/security context | Truy cập context trong call chain | Rò rỉ identity/authorization giữa request |
| Locale/time zone | Format theo request | Phải reset khi worker tái sử dụng |
| JDBC Connection | Truy cập transaction ngầm | Resource leak, pool exhaustion, transaction cross-talk |
| Parser/formatter | Tái sử dụng object mutable | State phải reset; nhiều worker giữ nhiều instance |
| ByteBuffer/byte array | Giảm allocation | Giữ buffer lớn trong toàn vòng đời worker |
| SimpleDateFormat | Tránh chia sẻ object không thread-safe | Có thể giữ lâu; DateTimeFormatter immutable thường tốt hơn |
| Security principal | Truyền danh tính ngầm | Rủi ro bảo mật nghiêm trọng nếu không cleanup |

ThreadLocal phù hợp nhất với dữ liệu nhỏ, có lifecycle rõ, thực sự cần gắn theo thread. Không dùng nó như kho lưu trữ tổng quát cho request hoặc resource.

## 9. ThreadLocal và tài nguyên có thể đóng

Đặt resource trong ThreadLocal tạo hai lifecycle cần đồng bộ:

1. Lifecycle của resource: acquire, use, close/release.
2. Lifecycle của binding: set, get, remove.

Nếu chỉ remove binding, resource có thể bị leak. Nếu chỉ close resource, ThreadLocal vẫn giữ object wrapper hoặc reference tới resource đã đóng.

### 9.1. Pattern cleanup đúng

~~~java
Resource resource = acquire();
RESOURCE.set(resource);
try {
    use(resource);
} finally {
    try {
        resource.close();
    } finally {
        RESOURCE.remove();
    }
}
~~~

Đây là pattern khái quát. Nếu `close()` ném exception, exception đó có thể ảnh hưởng exception đang được propagate; với nhiều resource hoặc body exception, try-with-resources xử lý suppressed exceptions tốt hơn.

### 9.2. Không dùng ThreadLocal để che giấu resource ownership

Một API kiểu `Database.currentConnection()` có thể làm code ngắn hơn nhưng khiến caller khó biết:

- Ai mở connection?
- Ai commit/rollback?
- Ai close?
- Connection có được dùng trong thread khác không?
- Nested transaction hoạt động ra sao?

Nếu dùng transaction context theo thread, cần một transaction manager quản lý nesting, rollback-only state, exception và cleanup. Không tự tạo một static ThreadLocal connection đơn giản rồi dùng như transaction framework.

### 9.3. ThreadLocal resource cache

Một số thư viện có thể tái sử dụng buffer hoặc object theo thread. Nếu chọn cách này:

- Đặt giới hạn kích thước object được giữ.
- Xóa hoặc thay buffer quá lớn sau request bất thường.
- Có lifecycle hook khi worker nghỉ hoặc kết thúc nếu framework hỗ trợ.
- Theo dõi retained heap theo số worker.
- Không lưu file/socket/connection lâu dài nếu resource cần được đóng sớm.

## 10. InheritableThreadLocal

`InheritableThreadLocal` cho phép thread con nhận giá trị từ thread cha khi thread con được tạo. Nó không có nghĩa mọi task được submit vào executor sẽ nhận context tại thời điểm submit.

~~~java
private static final InheritableThreadLocal<String> TRACE_ID =
        new InheritableThreadLocal<>();
~~~

Khi một thread mới được tạo, JVM gọi cơ chế `childValue()` để xác định giá trị ban đầu của thread con. Mặc định, child nhận cùng object reference value; không tự deep-copy object.

### 10.1. Vì sao không phù hợp với thread pool?

Thread pool tạo worker một lần rồi tái sử dụng. Worker có thể được tạo khi chưa có request context hoặc trong một context cũ. Task submit sau đó không tạo thread mới, nên InheritableThreadLocal không tự copy context của thread submit vào worker hiện có.

Nếu worker được tạo trong lúc một context nhạy cảm đang tồn tại, worker có thể giữ context đó lâu hơn mong muốn.

### 10.2. Mutable value có thể bị chia sẻ

Nếu value là một mutable object, thread cha và thread con có thể cùng tham chiếu object đó theo mặc định. Điều này tạo race condition hoặc thay đổi ngoài dự kiến.

Có thể override `childValue()` để copy, nhưng việc copy cần semantics rõ và không bảo đảm mọi nested object được clone.

### 10.3. Không dựa vào InheritableThreadLocal để propagate qua executor

Với executor, hãy dùng context propagation có chủ đích:

- Truyền context tường minh trong task.
- Dùng task decorator/wrapper để capture và restore context.
- Dùng framework có context propagation được hỗ trợ.
- Dọn context trên worker trong mọi đường thực thi.

## 11. Propagate context qua Executor

Khi submit task sang worker khác, ThreadLocal của caller không tự xuất hiện ở worker. Có thể capture context rồi cài đặt trong wrapper.

~~~java
private static final ThreadLocal<String> TRACE_ID =
        new ThreadLocal<>();

static Runnable withCapturedTrace(Runnable task) {
    String captured = TRACE_ID.get();
    return () -> {
        String previous = TRACE_ID.get();
        if (captured == null) {
            TRACE_ID.remove();
        } else {
            TRACE_ID.set(captured);
        }
        try {
            task.run();
        } finally {
            if (previous == null) {
                TRACE_ID.remove();
            } else {
                TRACE_ID.set(previous);
            }
        }
    };
}
~~~

Dùng:

~~~java
executor.execute(withCapturedTrace(() -> service.process()));
~~~

Wrapper này:

1. Capture trace ID tại thời điểm submit.
2. Lưu context cũ trên worker.
3. Cài context đã capture.
4. Chạy task.
5. Khôi phục context cũ hoặc remove.

Đây là ví dụ cho một key. Nếu có nhiều context, tạo một immutable context object và wrapper quản lý toàn bộ binding như một đơn vị.

### 11.1. Exception và cancellation

`finally` trong wrapper chạy khi task kết thúc bằng return hoặc exception. Nếu task bị interrupt, wrapper vẫn cần đi qua cleanup path; task không nên nuốt interrupt rồi treo vô hạn.

### 11.2. Context propagation có thể làm lộ dữ liệu

Chỉ capture những trường cần thiết. Không sao chép toàn bộ security context, credential hoặc mutable request object sang background task nếu task không cần chúng.

Nếu context có credential/token, phải giới hạn lifetime, tránh log value và đảm bảo task không chạy sau khi quyền truy cập đã hết hiệu lực.

### 11.3. Executor do framework quản lý

Framework web, tracing, logging và security có thể có cơ chế context propagation riêng. Không thêm một lớp ThreadLocal propagation song song nếu chưa hiểu cơ chế sẵn có; hai lớp có thể ghi đè hoặc khôi phục sai context.

## 12. ThreadLocal trong CompletableFuture và reactive code

Một chuỗi `CompletableFuture` có thể chạy continuation trên thread khác:

~~~java
CompletableFuture.supplyAsync(this::load, executor)
        .thenApplyAsync(this::transform, executor)
        .thenAcceptAsync(this::store, executor);
~~~

Không có bảo đảm ba stage chạy trên cùng thread. Vì vậy, ThreadLocal set trong stage đầu không tự xuất hiện trong stage tiếp theo.

### 12.1. Truyền context rõ ràng

Một cách dễ hiểu:

~~~java
record RequestContext(String traceId, String tenantId) {}

CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(
                () -> load(context),
                executor
        ).thenApplyAsync(
                value -> transform(context, value),
                executor
        );
~~~

Context trở thành dependency tường minh. Compiler giúp kiểm tra method nào cần context và code không phụ thuộc thread identity.

### 12.2. Reactive pipeline

Reactive framework có thể chuyển execution giữa event-loop thread và worker scheduler. ThreadLocal gắn với event-loop thread có thể bị nhìn thấy bởi nhiều signal/request theo thứ tự khác nhau nếu framework không quản lý context.

Dùng context mechanism của framework (ví dụ Reactor Context trong Reactor) thay vì giả định mỗi request có một thread riêng.

### 12.3. Logging MDC

Một số logging framework dùng ThreadLocal phía dưới để lưu MDC (Mapped Diagnostic Context). Khi dùng thread pool, context cần được clear hoặc propagate bằng integration chính thức. Nếu không, log của request sau có thể mang request ID hoặc user của request trước.

Kiểm tra framework version và task decorator/MDC adapter. Đừng chỉ gọi clear ở một controller nếu task có thể kết thúc ở executor khác.

## 13. ThreadLocal và virtual threads

Virtual thread cũng có ThreadLocal riêng. Value gắn với virtual thread, không phải carrier platform thread. Khi virtual thread unmount khỏi carrier rồi mount lên carrier khác, ThreadLocal binding vẫn thuộc về virtual thread đó.

Điều này khác với mô hình một worker platform thread phục vụ nhiều task nối tiếp:

- Với platform thread pool, một worker sống lâu có thể giữ value từ task trước nếu không remove.
- Với virtual thread-per-task, mỗi task thường có virtual thread riêng và thread kết thúc khi task hoàn tất.
- Value ThreadLocal vẫn tiêu thụ memory trong suốt vòng đời virtual thread.

### 13.1. Virtual threads giảm một dạng rò rỉ nhưng không xóa mọi vấn đề

Vì virtual thread thường không được tái sử dụng cho task tiếp theo, context của task này ít có nguy cơ rò sang task khác qua cùng virtual thread. Nhưng:

- Task dài có thể giữ ThreadLocal value lâu.
- Hàng chục nghìn virtual thread có thể tạo hàng chục nghìn value.
- ThreadLocal value có thể giữ object graph lớn trong lúc virtual thread chờ.
- Resource trong ThreadLocal vẫn phải close.
- Context không tự truyền sang một virtual thread độc lập khác.

### 13.2. Tránh cache lớn trong mỗi virtual thread

Không nên giả định ThreadLocal buffer lớn là miễn phí chỉ vì virtual thread nhẹ. Nếu 50.000 virtual thread mỗi thread tạo một buffer 64 KiB, tổng dung lượng buffer lý thuyết có thể lên tới hơn 3 GiB nếu tất cả cùng được giữ.

Đánh giá memory per task và số task in-flight trước khi dùng ThreadLocal cache.

### 13.3. ThreadLocalRandom

`ThreadLocalRandom` là API được thiết kế để tạo số ngẫu nhiên với contention thấp giữa các thread. Dùng `ThreadLocalRandom.current()` thay vì tạo một `Random` shared gây contention trong nhiều trường hợp. Đây là một trường hợp thư viện quản lý state theo thread; không nên suy ra mọi mutable object đều phù hợp để đặt trong ThreadLocal.

## 14. Scoped Values

Scoped Values là lựa chọn hiện đại cho một số dạng context cần đọc trong một phạm vi thực thi có giới hạn. API này được preview trong các JDK trước và được final trong JDK 25 (JEP 506).

Khác với ThreadLocal mutable binding, Scoped Value:

- Được bind trong một dynamic scope.
- Giá trị được đọc trong phạm vi binding.
- Caller kiểm soát điểm bắt đầu và kết thúc scope.
- Không có thao tác set tùy ý từ mọi method như ThreadLocal.
- Phù hợp với context chỉ đọc được truyền qua call chain.

Ví dụ trên JDK 25:

~~~java
import java.lang.ScopedValue;

public final class ScopedContextDemo {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static void handle(String requestId) {
        ScopedValue.where(REQUEST_ID, requestId).run(() -> process());
    }

    static void process() {
        System.out.println("request=" + REQUEST_ID.get());
    }
}
~~~

Binding chỉ có hiệu lực trong dynamic scope của `run()`. Sau khi scope kết thúc, code bên ngoài không đọc được binding đó như một ThreadLocal còn sót trên worker.

### 14.1. Khi nào Scoped Values phù hợp?

- Request/trace/security context cần đọc trong call chain.
- Giá trị bất biến trong suốt một operation.
- Muốn giới hạn lifetime theo lexical/dynamic scope.
- Dùng structured concurrency hoặc API hỗ trợ propagation của Scoped Values.

### 14.2. Khi nào vẫn cần ThreadLocal?

- Thư viện legacy yêu cầu ThreadLocal.
- State mutable thật sự gắn với một thread.
- API cũ dựa trên thread context.
- Một số cache nhỏ theo thread có lifecycle kiểm soát.

Scoped Values không phải replacement cho mọi ThreadLocal. Chúng phù hợp nhất với context read-only có scope; tài nguyên cần đóng vẫn cần ownership và close protocol.

## 15. Chẩn đoán ThreadLocal retention

Khi nghi ThreadLocal gây leak, tìm cả object graph và thread lifecycle.

### 15.1. Dấu hiệu

- Heap after-GC tăng theo số worker hoặc theo số request lớn từng xử lý.
- Heap dump có nhiều byte array, buffer, formatter hoặc context object được giữ từ ThreadLocalMap.
- Worker thread sống lâu và có ThreadLocal value không cần nữa.
- Request log có tenant/user/trace ID sai sau khi worker tái sử dụng.
- JDBC pool active tăng và không giảm sau khi request kết thúc.
- Connection acquisition timeout dù request load không tăng tương ứng.

### 15.2. Heap dump

Trong heap analyzer, tìm:

- Thread objects.
- ThreadLocalMap/Entry (tên implementation phụ thuộc JDK).
- Value lớn được giữ từ entry.
- Path to GC roots qua worker thread.
- Static ThreadLocal key hoặc stale entry.

Nếu value là resource wrapper, heap dump có thể giúp tìm ai đang giữ reference. Nhưng heap dump không nhất thiết chứng minh trạng thái file descriptor/socket ở kernel.

### 15.3. JFR và thread dump

JFR có thể giúp xác định thread activity, allocation, GC và blocking trong cùng time window. Thread dump cho biết worker đang chạy task nào và stack có đang giữ context/resource không.

Không có một event JFR chuẩn duy nhất báo “ThreadLocal leak”. Cần dùng heap evidence và code path analysis.

### 15.4. Pool metrics

Với JDBC hoặc resource pool, theo dõi:

- Active/borrowed resource count.
- Idle/available count.
- Pending acquisition.
- Acquire latency.
- Usage duration.
- Leak detection warning nếu pool hỗ trợ.

Nếu active connection không giảm sau khi task hoàn tất, kiểm tra close path và ThreadLocal binding.

## 16. Lab A — tái hiện context leak trên reused worker

Ví dụ này dùng một thread duy nhất để bảo đảm hai task chạy trên cùng worker. Task đầu set value nhưng không remove; task thứ hai không set value mà đọc value còn sót.

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class ThreadLocalLeakLab {
    private static final ThreadLocal<String> USER =
            new ThreadLocal<>();

    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newSingleThreadExecutor()) {

            executor.submit(() -> {
                USER.set("alice");
                System.out.println("task A user=" + USER.get());
                // Cố ý thiếu USER.remove().
            }).get();

            executor.submit(() -> {
                System.out.println("task B user=" + USER.get());
            }).get();
        }
    }
}
~~~

Kết quả minh họa:

~~~text
task A user=alice
task B user=alice
~~~

Task B nhìn thấy value của task A vì cùng worker thread được tái sử dụng.

### 16.1. Sửa

Đặt cleanup trong finally:

~~~java
executor.submit(() -> {
    USER.set("alice");
    try {
        System.out.println("task A user=" + USER.get());
    } finally {
        USER.remove();
    }
}).get();
~~~

Task B sau đó sẽ nhận null nếu nó không tự set context. Đây là trạng thái mong muốn khi task B không có user context.

## 17. Lab B — kiểm tra memory retention

Thí nghiệm sau giữ một buffer lớn trên worker thread:

~~~java
import java.util.concurrent.*;

public final class ThreadLocalBufferLab {
    private static final ThreadLocal<byte[]> BUFFER =
            new ThreadLocal<>();

    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newFixedThreadPool(4)) {
            for (int i = 0; i < 4; i++) {
                executor.submit(() -> {
                    BUFFER.set(new byte[16 * 1024 * 1024]);
                    System.out.println(BUFFER.get().length);
                    // Cố ý không remove để quan sát retention.
                }).get();
            }

            System.out.println("workers are idle but still alive");
            Thread.sleep(60_000);
        }
    }
}
~~~

Vì mỗi task có thể được chạy trên cùng một worker nếu submit/await tuần tự, kết quả có thể chỉ tạo buffer trên một số worker. Để phân bổ chắc chắn cho bốn worker, dùng barrier/latch để chạy đồng thời bốn task và xác nhận worker count. Đây là thí nghiệm memory retention, không phải benchmark.

Sửa bằng `BUFFER.remove()` trong finally và so sánh heap sau GC. Không yêu cầu `System.gc()` trong production; trong lab có thể dùng heap dump hoặc profiler để quan sát reference path.

## 18. Lab C — resource phải close trước remove

Mô hình resource theo thread:

~~~java
final class ResourceScope implements AutoCloseable {
    private static final ThreadLocal<AutoCloseable> CURRENT =
            new ThreadLocal<>();

    private final AutoCloseable previous;

    ResourceScope(AutoCloseable resource) {
        previous = CURRENT.get();
        CURRENT.set(resource);
    }

    static AutoCloseable current() {
        return CURRENT.get();
    }

    @Override
    public void close() throws Exception {
        AutoCloseable current = CURRENT.get();
        try {
            if (current != null) {
                current.close();
            }
        } finally {
            if (previous == null) {
                CURRENT.remove();
            } else {
                CURRENT.set(previous);
            }
        }
    }
}
~~~

Đây là minh họa ownership đơn giản cho scope lồng nhau. Nếu resource lồng nhau, close order, exception suppression và ownership transfer cần được định nghĩa chính xác. Không dùng class này như transaction manager production.

Điểm cần quan sát: binding được restore/remove sau khi resource close được gọi. Nếu chỉ remove binding, resource có thể vẫn đang mở.

## 19. Checklist thiết kế ThreadLocal an toàn

### Trước khi dùng

- [ ] Dữ liệu có thực sự cần gắn với thread không?
- [ ] Có thể truyền context tường minh bằng parameter không?
- [ ] Dữ liệu có immutable và nhỏ không?
- [ ] Có resource bên ngoài cần close không?
- [ ] Thread có được tái sử dụng trong pool không?
- [ ] Task có thể chuyển thread qua executor/reactive stage không?

### Khi thiết lập

- [ ] Chỉ set context ở boundary có lifecycle rõ.
- [ ] Ghi nhận previous value nếu scope có thể lồng nhau.
- [ ] Chỉ capture các context field cần thiết.
- [ ] Không đặt credential/token hoặc object graph lớn nếu không cần.
- [ ] Không giả định InheritableThreadLocal propagate theo submit time.

### Khi cleanup

- [ ] Cleanup trong finally.
- [ ] Close resource trước khi remove binding.
- [ ] Dùng remove thay set(null) khi muốn xóa entry.
- [ ] Khôi phục previous context trong nested scope.
- [ ] Cleanup mọi worker tham gia, không chỉ thread submit.
- [ ] Không để exception trong task bỏ qua cleanup.

### Khi vận hành

- [ ] Theo dõi heap after-GC và retained object graph.
- [ ] Theo dõi active/idle/pending resource pool.
- [ ] Kiểm tra request identity/tenant context trong log.
- [ ] Kiểm tra worker reuse và executor boundaries.
- [ ] Đo memory per thread/task.
- [ ] Đánh giá Scoped Values hoặc explicit context cho code mới.

## 20. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| ThreadLocal value tự mất khi task kết thúc | Task kết thúc không làm pooled worker thread kết thúc |
| Weak key bảo đảm value được thu hồi ngay | Value là strong reference trong entry và stale entry có thể tồn tại tới khi cleanup |
| set(null) giống remove() | set(null) giữ binding/entry; remove xóa binding của thread hiện tại |
| remove() đóng Connection | remove chỉ xóa reference khỏi ThreadLocalMap; resource vẫn phải close |
| Static ThreadLocal chia sẻ value giữa các thread | Static key có thể dùng chung, nhưng mỗi thread có binding riêng |
| InheritableThreadLocal propagate theo executor submit | Nó copy khi thread con được tạo, không phải mỗi lần task được submit |
| CompletableFuture giữ nguyên ThreadLocal | Continuation có thể chạy trên thread khác |
| Virtual thread dùng ThreadLocal của carrier | Binding thuộc virtual thread và theo nó khi mount/unmount |
| Virtual thread làm ThreadLocal miễn phí | Mỗi virtual thread vẫn giữ value và object graph trong lifecycle của nó |
| Cleaner/GC thay cleanup ThreadLocal | Phải remove và close theo ownership contract |
| Mọi context nên lưu trong ThreadLocal | Explicit context hoặc Scoped Values có thể an toàn và dễ kiểm tra hơn |

## Ghi nhớ

ThreadLocal gắn value với thread, không gắn với request hoặc task. Trong thread pool, worker sống lâu và được tái sử dụng; value của task trước có thể còn tồn tại khi task kết thúc. Trong OpenJDK, ThreadLocalMap dùng weak reference cho key nhưng giữ value bằng strong reference; stale entry có thể giữ value tới khi map dọn nó. Vì vậy, weak key không thay thế cleanup tường minh.

Với context theo task, set value ở boundary và gọi `remove()` trong `finally`. Nếu scope lồng nhau, lưu và khôi phục value trước đó. Nếu value sở hữu file, socket, connection hoặc resource khác, close/release resource trước rồi mới remove binding. `set(null)` không tương đương `remove()`.

InheritableThreadLocal chỉ copy khi tạo thread, không tự propagate context mỗi lần submit task vào pool. CompletableFuture/reactive pipeline có thể đổi thread; hãy truyền context rõ ràng hoặc dùng cơ chế propagation của framework. Virtual thread có ThreadLocal riêng nhưng value vẫn tiêu thụ memory. Với context bất biến có phạm vi rõ, cân nhắc Scoped Values (final từ JDK 25) hoặc explicit parameters. Theo dõi heap retention, pool metrics và request identity để phát hiện leak và context contamination.
