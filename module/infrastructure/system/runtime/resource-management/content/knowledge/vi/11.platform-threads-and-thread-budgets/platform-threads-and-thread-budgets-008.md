# Context classloader và dữ liệu ngữ cảnh giữ theo thread

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Một platform thread không chỉ tiêu thụ CPU và stack. Nó còn có thể giữ context classloader, `ThreadLocal`, MDC, thông tin bảo mật, tenant, transaction và các object gắn với request. Nếu thread được tái sử dụng trong pool mà ngữ cảnh không được thiết lập và dọn dẹp đúng cách, ứng dụng có thể rò rỉ classloader, giữ bộ nhớ lâu hơn dự kiến hoặc làm dữ liệu request này xuất hiện trong request khác.

Bài học này phân biệt **context classloader** với **dữ liệu ngữ cảnh theo thread**, giải thích vì sao chúng tồn tại qua nhiều tác vụ, cách truyền context qua executor và cách dọn dẹp an toàn. Trọng tâm là vòng đời của thread và các object nó giữ, vì một thread sống lâu có thể vô tình giữ cả một ứng dụng đã dừng hoặc một graph dữ liệu request lớn.

## 1. Thread giữ những gì ngoài stack?

Một Java platform thread có trạng thái thực thi và các tham chiếu gắn với đối tượng `Thread`. Ngoài stack và dữ liệu runtime, một thread có thể giữ:

- **Context classloader (TCCL):** classloader mà thư viện/framework có thể dùng để tìm class hoặc resource theo ngữ cảnh hiện tại.
- **ThreadLocal values:** dữ liệu riêng của thread như request context, security context, locale, transaction context hoặc buffer tạm.
- **InheritableThreadLocal values:** giá trị được kế thừa khi tạo thread con, theo quy tắc của `InheritableThreadLocal`.
- **MDC/logging context:** các trường log gắn với thread để thêm request ID, trace ID hoặc tenant ID vào log.
- **Tham chiếu từ task đang chạy:** closure, `Runnable`, `Callable`, callback và các object mà task đang xử lý.
- **Thread context và trạng thái thư viện:** một số framework lưu trạng thái tạm theo thread hoặc gắn resource với thread.

Các tham chiếu này có thể kéo dài lâu hơn request ban đầu. Trong thread pool, một worker thread có thể phục vụ hàng nghìn request trong suốt vòng đời của process. Nếu một request đặt context vào thread rồi không xóa, request tiếp theo có thể nhìn thấy dữ liệu cũ.

Một thread sống lâu cũng có thể giữ classloader của ứng dụng web/plugin sau khi ứng dụng đã undeploy. Vì vậy, ngân sách thread không chỉ là số lượng thread và stack memory; cần tính cả context object, task queue và classloader/resource mà thread đang giữ.

## 2. Classloader trong Java

Classloader chịu trách nhiệm nạp định nghĩa class và resource vào JVM. Một class trong Java không chỉ được xác định bởi tên đầy đủ; danh tính runtime của class còn gắn với defining classloader đã nạp nó. Hai class cùng tên nhưng do hai classloader khác nhau định nghĩa có thể là hai kiểu không tương thích.

### Delegation và classloader hierarchy

Mô hình phổ biến là delegation: classloader con hỏi parent trước khi tự tìm class. Cách này giúp các class nền tảng và thư viện dùng chung có một định nghĩa nhất quán. Tuy nhiên, một số container/plugin framework dùng child-first hoặc quy tắc ưu tiên riêng cho một số package để cô lập dependency.

Các classloader thường gặp:

- Bootstrap/platform/application classloader của JVM và ứng dụng.
- Classloader của application server hoặc servlet container.
- Classloader riêng cho web application, plugin, module hoặc deployment.
- Classloader do framework tạo để nạp script, bytecode hoặc module động.

Chi tiết tên và quan hệ classloader phụ thuộc JDK, framework và container. Không nên giả định mọi ứng dụng có cùng một cây classloader.

### Classloader và vòng đời ứng dụng

Trong application server, mỗi web application có thể có classloader riêng. Khi undeploy, container cần giải phóng classloader và các class của ứng dụng để có thể thu hồi bộ nhớ. Nếu một thread sống lâu do container hoặc thư viện quản lý vẫn giữ tham chiếu tới classloader của ứng dụng, classloader cũ không thể được thu gom.

Một số đường giữ tham chiếu thường gặp:

- `Thread.contextClassLoader` trỏ tới classloader của web application.
- ThreadLocal trên thread sống lâu chứa object được định nghĩa bởi classloader ứng dụng.
- Thread đang chạy hoặc task trong executor giữ class, lambda, callback hoặc context của ứng dụng.
- Static registry của thư viện parent-loaded giữ listener/driver do ứng dụng đăng ký.
- Timer, scheduler, shutdown hook hoặc native callback giữ class/object của deployment cũ.

Đây là một dạng classloader leak: thread hoặc registry có lifetime dài hơn application classloader nhưng vẫn giữ object thuộc classloader ngắn hạn.

## 3. Context classloader (TCCL) là gì?

Mỗi Java `Thread` có một **context classloader**, truy cập qua:

```java
ClassLoader loader = Thread.currentThread().getContextClassLoader();
Thread.currentThread().setContextClassLoader(loader);
```

TCCL là classloader được cung cấp như một ngữ cảnh cho code đang chạy trên thread. Một số API và framework dùng TCCL để tìm class hoặc resource thay vì dùng classloader của chính class gọi API. Điều này hữu ích khi một thư viện chung được nạp bởi parent classloader nhưng cần tìm provider hoặc resource thuộc ứng dụng/plugin cụ thể.

TCCL không thay đổi defining classloader của class đã nạp, cũng không thay thế classloader hierarchy. Nó chỉ là một tham chiếu ngữ cảnh mà code có thể lựa chọn sử dụng.

### Những API có thể sử dụng TCCL

Ví dụ phổ biến:

- `ServiceLoader.load(Service.class)` thường dùng TCCL của thread để tìm provider.
- Framework/plugin loader có thể dùng TCCL để tìm file cấu hình, service provider hoặc resource.
- Một số thư viện logging, serialization, XML, JDBC hoặc JNDI có thể dùng TCCL theo cách triển khai/API cụ thể.
- Code gọi `ClassLoader.getSystemResource()` hoặc classloader cụ thể có semantics khác; không phải mọi API tìm resource đều dùng TCCL.

Khi cần xác định chính xác, đọc hợp đồng API hoặc source của thư viện. Có thể truyền classloader rõ ràng để tránh phụ thuộc ngữ cảnh ngầm, ví dụ `ServiceLoader.load(MyService.class, pluginLoader)`.

### TCCL được kế thừa khi tạo thread

Thread mới thường nhận context classloader từ thread tạo ra nó, trừ khi được thiết lập rõ ràng qua API builder/constructor phù hợp. Vì vậy, nếu một ứng dụng tạo worker thread khi TCCL đang trỏ tới classloader của deployment, worker đó có thể giữ classloader này trong toàn bộ vòng đời.

Thread pool thường tạo worker khi khởi tạo hoặc khi có tải. TCCL của worker có thể phản ánh thread đã tạo worker, không tự động thay đổi theo từng request sau đó. Nếu một task cần TCCL riêng, phải thiết lập và khôi phục trong phạm vi task.

## 4. Thiết lập và khôi phục TCCL an toàn

Nếu một tác vụ cần chạy với classloader cụ thể, hãy lưu classloader hiện tại, đặt classloader cần dùng trong thời gian ngắn và khôi phục trong `finally`:

```java
import java.util.concurrent.Callable;

public <T> T withContextClassLoader(
        ClassLoader target,
        Callable<T> action) throws Exception {
    Thread thread = Thread.currentThread();
    ClassLoader previous = thread.getContextClassLoader();

    try {
        thread.setContextClassLoader(target);
        return action.call();
    } finally {
        thread.setContextClassLoader(previous);
    }
}
```

Ví dụ này giả định `target` còn hợp lệ trong toàn bộ thời gian `action` chạy. Khôi phục `previous` quan trọng hơn đặt TCCL thành `null`, vì caller có thể đã có context classloader hợp lệ trước đó. Nếu bỏ qua khôi phục, thread pool có thể giữ classloader của request/deployment vừa xử lý và dùng nó cho task tiếp theo.

### Không đổi TCCL ở phạm vi rộng hơn cần thiết

Không nên đặt TCCL của toàn bộ worker pool thành classloader của một plugin nếu pool còn phục vụ tác vụ của plugin khác. Nếu mỗi task cần classloader khác nhau, hãy wrap từng task và khôi phục sau khi hoàn thành.

Nếu `action` submit tác vụ async rồi return ngay, `finally` sẽ khôi phục TCCL trước khi tác vụ async chạy xong. Trong trường hợp đó, phải truyền classloader vào wrapper của tác vụ async và giữ classloader sống cho đến khi tác vụ kết thúc; không dựa vào TCCL của thread submit.

## 5. ThreadLocal: dữ liệu riêng theo thread

`ThreadLocal<T>` cung cấp một giá trị riêng cho mỗi thread. Nhiều thread dùng cùng một biến `ThreadLocal` nhưng mỗi thread có value riêng. Nó thường được dùng cho:

- Request context hoặc correlation ID.
- Security principal/authorization context.
- Tenant ID hoặc locale.
- Transaction/session context trong framework.
- Formatter hoặc buffer tạm không thread-safe.
- MDC hoặc thông tin bổ sung cho logging.

Ví dụ đơn giản:

```java
public final class RequestContextHolder {
    private static final ThreadLocal<RequestContext> CURRENT =
        new ThreadLocal<>();

    public static RequestContext current() {
        return CURRENT.get();
    }

    public static void set(RequestContext context) {
        CURRENT.set(context);
    }

    public static void clear() {
        CURRENT.remove();
    }
}
```

`ThreadLocal` không tự hiểu ranh giới request. Nếu code gọi `set()` nhưng không gọi `remove()` hoặc khôi phục giá trị cũ, value có thể tồn tại đến khi thread kết thúc hoặc được thay thế/xóa.

### `remove()` khác `set(null)`

`remove()` xóa entry của thread hiện tại khỏi map nội bộ của `ThreadLocal`. `set(null)` vẫn có thể để lại entry với value null. Khi kết thúc scope, `remove()` thường thể hiện rõ ý định dọn dẹp và giúp map loại bỏ entry theo cơ chế của JVM.

Không gọi `remove()` trên một thread khác để xóa value của thread đó; mỗi thread quản lý map ThreadLocal riêng. Muốn dọn context ở worker, cleanup phải chạy trên chính worker hoặc dùng cơ chế context propagation/cleanup do framework cung cấp.

## 6. Dùng ThreadLocal trong thread pool: nguy cơ rò rỉ và nhiễm chéo

Thread pool tái sử dụng worker. Giá trị ThreadLocal không tự được reset khi một task kết thúc. Nếu task A đặt tenant `alpha` nhưng không xóa, task B chạy trên cùng worker có thể đọc nhầm tenant `alpha`.

Ví dụ lỗi:

```java
private static final ThreadLocal<String> TENANT = new ThreadLocal<>();

void handle(Request request) {
    TENANT.set(request.tenantId());
    process(request);
    // Không remove: worker có thể giữ tenant của request này.
}
```

Hậu quả có thể gồm:

- Log của request mới mang request ID/tenant ID cũ.
- Logic truy vấn chọn nhầm tenant hoặc schema.
- Security context cũ ảnh hưởng authorization của request sau.
- Transaction/session context bị sử dụng nhầm hoặc giữ connection lâu.
- Object request lớn vẫn reachable từ ThreadLocal và làm heap tăng.
- Classloader của ứng dụng bị giữ qua value thuộc deployment cũ.

Đây vừa là lỗi correctness/isolation vừa là rủi ro memory retention. Đặc biệt với dữ liệu tenant và security, context phải được xóa hoặc khôi phục ngay cả khi xử lý ném exception.

## 7. Đặt và khôi phục ThreadLocal theo scope

Một pattern an toàn là lưu giá trị trước đó, đặt context cho task, rồi khôi phục trong `finally`. Pattern này hỗ trợ cả trường hợp lồng nhau:

```java
public Response handle(Request request) {
    RequestContext previous = RequestContextHolder.current();
    try {
        RequestContextHolder.set(RequestContext.from(request));
        return process(request);
    } finally {
        if (previous == null) {
            RequestContextHolder.clear();
        } else {
            RequestContextHolder.set(previous);
        }
    }
}
```

Nếu method luôn là điểm vào request độc lập và không cho phép context lồng nhau, có thể chỉ `remove()` trong `finally`. Khi code có thể được gọi bên trong một context khác, khôi phục giá trị cũ tránh xóa context của caller.

### Dùng scope object để tránh quên cleanup

Có thể đóng gói việc thiết lập/khôi phục thành một scope `AutoCloseable`:

```java
public final class RequestContextScope implements AutoCloseable {
    private final RequestContext previous;

    public RequestContextScope(RequestContext next) {
        previous = RequestContextHolder.current();
        RequestContextHolder.set(next);
    }

    @Override
    public void close() {
        if (previous == null) {
            RequestContextHolder.clear();
        } else {
            RequestContextHolder.set(previous);
        }
    }
}
```

Sử dụng:

```java
try (RequestContextScope ignored =
         new RequestContextScope(RequestContext.from(request))) {
    process(request);
}
```

Scope phải được đóng trên cùng thread đã mở nó. Không truyền `RequestContextScope` sang thread khác để đóng, vì thao tác `ThreadLocal.remove/set` chỉ tác động thread hiện tại.

## 8. InheritableThreadLocal và vì sao thread pool dễ dùng sai

`InheritableThreadLocal<T>` truyền giá trị từ thread cha sang thread con tại thời điểm thread con được tạo. Mặc định, giá trị được truyền thường là cùng một reference; đây không phải deep copy. Có thể override `childValue()` để tạo bản sao hoặc biến đổi dữ liệu.

Điểm quan trọng: **kế thừa xảy ra khi tạo thread**, không phải mỗi lần submit một task vào thread pool.

Nếu pool tạo worker từ startup, worker có thể không nhận context của request submit sau này. Ngược lại, nếu worker được tạo trong lúc request đang có context, worker có thể giữ context đó lâu dài qua nhiều task. Vì vậy, `InheritableThreadLocal` thường không phù hợp để tự động truyền request context qua pool dùng chung.

Các rủi ro:

- Giá trị kế thừa là mutable object và nhiều thread cùng sửa reference đó.
- Thread worker giữ context của request tạo worker ban đầu.
- Context chứa security/tenant data bị dùng nhầm ở task khác.
- Object graph lớn hoặc classloader của ứng dụng bị giữ bởi worker sống lâu.
- Không có cleanup tự động khi một task hoàn thành.

Với thread pool, nên truyền context rõ ràng vào task hoặc dùng task decorator/context propagation đã được framework hỗ trợ. Chỉ dùng `InheritableThreadLocal` khi lifetime và semantics kế thừa thực sự phù hợp, chẳng hạn thread con được tạo và kết thúc trong một scope có kiểm soát.

## 9. Truyền context qua Executor và async task

ThreadLocal không tự truyền sang một thread khác. Khi submit `Runnable`/`Callable` vào executor, task chạy trên worker thread và đọc ThreadLocal của worker, không phải value của thread submit.

### Capture snapshot và restore ở worker

Một cách rõ ràng là capture context bất biến tại thời điểm submit, rồi đặt context trong worker và khôi phục sau task:

```java
import java.util.concurrent.Executor;

public void submitWithContext(Executor executor, Runnable action) {
    RequestContext captured = RequestContextHolder.current();

    executor.execute(() -> {
        RequestContext previous = RequestContextHolder.current();
        try {
            if (captured == null) {
                RequestContextHolder.clear();
            } else {
                RequestContextHolder.set(captured);
            }
            action.run();
        } finally {
            if (previous == null) {
                RequestContextHolder.clear();
            } else {
                RequestContextHolder.set(previous);
            }
        }
    });
}
```

Đây là mẫu minh họa. `RequestContext` nên immutable hoặc snapshot các trường cần thiết thay vì chia sẻ object mutable có thể bị thread submit sửa sau đó. Nếu task được queue lâu, captured context cũng được giữ trong queue; cần giới hạn queue và tránh snapshot chứa payload/object graph lớn.

### Task decorator cho executor

Với nhiều task, có thể tạo một decorator chung để áp dụng cùng quy tắc capture/restore. Decorator cần xác định context nào được truyền: request ID, tenant, principal, locale, tracing baggage hoặc classloader. Không nên copy mọi ThreadLocal trong thread một cách mù quáng vì có thể mang theo transaction, lock hoặc resource không được phép sử dụng ở thread khác.

### Không truyền transaction context tùy tiện

Transaction thường gắn với connection/session và thread-bound resource của framework. Chuyển một ThreadLocal transaction sang worker khác không làm transaction trở nên thread-safe. Nếu cần async transaction, dùng cơ chế transaction propagation được framework/database hỗ trợ hoặc tạo transaction riêng cho tác vụ async.

## 10. MDC và logging context

MDC (Mapped Diagnostic Context) cho phép gắn các key/value vào log event, ví dụ `requestId`, `traceId`, `tenantId` hoặc `jobId`. Nhiều implementation lưu MDC theo thread hoặc cung cấp semantics tương tự ThreadLocal.

Trong thread pool, MDC phải được thiết lập và dọn dẹp cho từng task. Nếu không, log của task sau có thể chứa context của task trước. Cần dùng API của logging framework đang triển khai để capture/restore map; không giả định mọi MDC implementation có cùng hành vi.

Một pattern tổng quát:

1. Capture MDC map tại thread submit.
2. Trong worker, lưu MDC map hiện tại.
3. Cài map của task trước khi chạy.
4. Trong `finally`, khôi phục map cũ hoặc clear nếu trước đó rỗng.

Không đưa access token, password, session secret hoặc dữ liệu cá nhân nhạy cảm vào MDC. Log context có thể được sao chép qua nhiều service và lưu lâu hơn request.

## 11. Context classloader và ThreadLocal có thể tạo classloader leak

Hai cơ chế này độc lập nhưng có thể cùng giữ một classloader.

### TCCL giữ classloader

Thread pool do container hoặc thư viện parent-loaded tạo ra có thể sống lâu hơn web application. Nếu TCCL của worker được đặt thành application classloader và không khôi phục, thread tiếp tục giữ classloader sau undeploy.

### ThreadLocal giữ object của ứng dụng

ThreadLocalMap nằm trên đối tượng thread. Key tới `ThreadLocal` được giữ bằng weak reference, nhưng value được giữ mạnh. Nếu key bị thu gom mà thread còn sống, value có thể tiếp tục tồn tại cho đến khi map dọn stale entry. Nếu value thuộc classloader của ứng dụng, value có thể giữ classloader cũ.

### Các đường giữ tham chiếu khác

- Task chưa chạy trong executor queue giữ lambda/callback thuộc classloader ứng dụng.
- Thread đang chạy task của deployment cũ chưa kết thúc.
- Static registry trong thư viện parent-loaded giữ listener hoặc driver do app đăng ký.
- Timer/scheduler hoặc shutdown hook còn giữ object ứng dụng.
- JNI callback/global reference giữ Java object sau khi deployment dừng.

Vì vậy, chỉ gọi `ThreadLocal.remove()` là chưa đủ nếu TCCL, queue, thread hoặc registry vẫn giữ tham chiếu khác. Cần xử lý toàn bộ lifecycle của executor, listener, driver, callback và thread.

## 12. Dọn dẹp khi kết thúc request và khi shutdown

### Kết thúc mỗi task

Ở ranh giới task/request:

- Khôi phục hoặc xóa ThreadLocal context trong `finally`.
- Khôi phục MDC map và context classloader.
- Kết thúc transaction/session và trả connection về pool theo đúng framework.
- Đóng resource có scope của task.
- Không để callback hoặc task con tiếp tục giữ context sau khi request đã kết thúc nếu không có hợp đồng rõ.

### Shutdown ứng dụng hoặc undeploy

Ở ranh giới application lifecycle:

1. Ngừng nhận công việc mới.
2. Hủy scheduler/consumer hoặc ngừng producer tạo task.
3. Drain hoặc cancel task đang chờ/chạy trong thời hạn graceful shutdown.
4. Chờ worker kết thúc; xử lý task bị timeout theo chính sách.
5. Deregister listener, driver, MBean, callback và hook do ứng dụng đăng ký.
6. Xóa context trên thread do ứng dụng sở hữu; khôi phục TCCL của worker về classloader nền phù hợp trước khi tái sử dụng hoặc kết thúc.
7. Shutdown executor và resource pool do ứng dụng sở hữu.
8. Xác nhận không còn thread, queue task hoặc registry giữ classloader của deployment cũ.

Không nên cố sửa TCCL hoặc ThreadLocal của một thread tùy ý từ thread shutdown khác. Cleanup phải chạy trên thread sở hữu hoặc dùng API quản lý vòng đời do executor/container cung cấp. Nếu worker không thể dừng hoặc task native không thể cancel, cần xác định và xử lý resource đang giữ nó.

## 13. Platform thread, virtual thread và context data

Platform thread thường gắn với native OS thread và có chi phí stack/runtime đáng kể. Thread pool giúp tái sử dụng platform thread, nhưng cũng khiến ThreadLocal/TCCL tồn tại qua nhiều task. Vì vậy, cleanup giữa task là bắt buộc.

Virtual thread có vòng đời thường ngắn theo task và được scheduler chạy trên carrier platform thread. Virtual thread vẫn là đối tượng `Thread` và có thể có ThreadLocal cùng context classloader riêng. Tuy nhiên, tạo rất nhiều virtual thread có thể làm tổng context object tăng nếu mỗi thread giữ dữ liệu lớn.

Một số điểm cần lưu ý:

- ThreadLocal value của virtual thread gắn với virtual thread, không nên nhầm với ThreadLocal của carrier thread.
- InheritableThreadLocal có thể truyền giá trị khi tạo virtual thread theo cấu hình builder; giá trị object mutable vẫn có thể được chia sẻ nếu không copy.
- Không đặt payload lớn, buffer native hoặc transaction/session dài vào ThreadLocal chỉ vì virtual thread rẻ hơn platform thread.
- Không giả định TCCL của carrier và virtual thread là một; code nên dùng context của thread đang thực thi và khôi phục đúng scope.
- Nếu task con cần chia sẻ context, dùng cơ chế truyền context rõ ràng và lifetime phù hợp.

Với các JDK hỗ trợ `ScopedValue` (API chuẩn từ JDK 25), có thể biểu diễn một số dữ liệu context bất biến theo phạm vi thực thi thay vì dùng ThreadLocal có thể thay đổi. Scoped value chỉ phù hợp cho dữ liệu cần truyền theo scope và không thay thế mọi ThreadLocal, transaction context hoặc resource lifecycle. Cần xem API và structured concurrency model của JDK đang dùng trước khi chọn.

## 14. Dữ liệu ngữ cảnh và ngân sách thread

Thread pool có giới hạn số worker nhưng mỗi worker có thể giữ một graph context sau task. Ngoài ra, queue có thể giữ snapshot context cho các task đang chờ.

Một mô hình ước lượng:

\[
M_{context} \approx N_{workers} \times S_{workerContext} + N_{queued} \times S_{taskSnapshot}
\]

Trong đó:

- `N_workers` là số worker thread đang sống.
- `S_workerContext` là kích thước context còn gắn trên mỗi worker sau task.
- `N_queued` là số task đang chờ trong executor queue.
- `S_taskSnapshot` là kích thước context được capture trong mỗi task.

Ví dụ, 400 worker giữ trung bình 128 KiB context mỗi worker tương đương khoảng 50 MiB object graph. Nếu queue có 2.000 task, mỗi task giữ snapshot 32 KiB, queue có thể giữ thêm khoảng 62,5 MiB. Đây là ước lượng payload/object graph, chưa tính object header, reference, stack, executor node và các vùng nhớ khác.

Thread stack là ngân sách riêng. `-Xss` thường ảnh hưởng kích thước stack cho platform thread; không nên nhân máy móc `Xss × thread count` rồi coi đó là RSS chính xác vì reserve/commit và residency phụ thuộc JVM/OS. Tuy vậy, tăng thread count có thể làm virtual address space, native memory và RSS tăng đáng kể.

### Giới hạn context cũng là giới hạn tài nguyên

- Chỉ lưu các trường thật sự cần trong context.
- Ưu tiên ID hoặc immutable metadata nhỏ thay vì giữ nguyên request/payload lớn.
- Không lưu connection, stream, buffer hoặc transaction trong context qua nhiều task nếu lifetime không rõ.
- Giới hạn queue để task snapshot không tích lũy vô hạn.
- Xóa/khôi phục context ngay khi task hoàn tất.
- Theo dõi thread count, queue depth, heap retained size và classloader count cùng nhau.

## 15. Chẩn đoán context leak và classloader leak

### Dấu hiệu vận hành

- Số thread tăng sau mỗi lần deploy hoặc sau các đợt tải.
- Heap tăng theo số request dù throughput trở về bình thường.
- Classloader count tăng sau mỗi lần redeploy và không giảm.
- TCCL của worker trỏ tới classloader deployment cũ.
- Thread dump có thread của ứng dụng cũ vẫn sống sau undeploy.
- Heap dump cho thấy ThreadLocalMap, executor queue, listener registry hoặc thread giữ object của classloader cũ.
- Log/tenant/security context của request mới có giá trị từ request trước.

### Công cụ điều tra

Xem thread dump:

```bash
jcmd <PID> Thread.print
```

Xem thống kê classloader trên các JDK hỗ trợ:

```bash
jcmd <PID> VM.classloader_stats
```

Có thể dùng JFR để quan sát thread start/end, thread park, task execution và allocation; dùng heap dump với MAT để tìm đường tham chiếu từ thread tới ThreadLocal value hoặc classloader. Tên event và khả năng hiển thị phụ thuộc JDK/JFR configuration.

Trong debugger/heap analyzer, kiểm tra:

- `java.lang.Thread.contextClassLoader` của thread sống lâu.
- `Thread.threadLocals` và `Thread.inheritableThreadLocals`.
- `ThreadLocalMap.Entry.value` và classloader của value.
- Executor queue và task closure.
- Static registry, listener, JDBC driver hoặc callback.
- Classloader cũ và đường đi tới GC root.

Không kết luận leak chỉ vì một thread có TCCL khác system classloader. Trong container, đó có thể là thiết kế bình thường. Cần xác định classloader đó có còn thuộc deployment đang hoạt động không và thread có lifetime dài hơn deployment không.

## 16. Ví dụ tổng hợp: thread pool dùng chung cho nhiều tenant

Một service có pool 32 platform thread phục vụ nhiều tenant. Mỗi request đặt `tenantId` và `requestId` vào ThreadLocal/MDC rồi submit tác vụ xử lý. Một nhánh lỗi ném exception trước khi cleanup, khiến worker giữ context cũ. Request tiếp theo chạy trên worker đó có thể ghi log với tenant sai hoặc đọc nhầm cấu hình tenant.

Thiết kế an toàn cần:

1. Capture context nhỏ, immutable khi submit task.
2. Worker lưu context hiện tại trước khi cài context của task.
3. Cài context và TCCL cần thiết trong phạm vi task.
4. Chạy công việc.
5. Trong `finally`, khôi phục MDC, ThreadLocal và TCCL.
6. Không truyền transaction/connection sang worker khác nếu framework không hỗ trợ.
7. Giới hạn queue và kích thước context snapshot.
8. Kiểm thử hai tenant liên tiếp trên cùng worker, bao gồm cả success, exception, timeout và cancellation.

Nếu service chạy trong application server, executor và worker có thể thuộc container thay vì ứng dụng. Khi đó ứng dụng phải tuân thủ API quản lý executor của container, không tự ý shutdown thread pool dùng chung. Đồng thời phải bảo đảm context classloader được khôi phục sau mỗi task.

## 17. Checklist review code

Khi review code tạo thread, dùng ThreadLocal hoặc đổi TCCL, hãy hỏi:

1. Thread được tạo bởi ứng dụng, container hay framework; ai sở hữu lifecycle của nó?
2. TCCL hiện tại đến từ đâu và API nào đang dựa vào nó?
3. Nếu thay TCCL, có lưu và khôi phục trong `finally` không?
4. ThreadLocal value có được xóa/khôi phục trên mọi đường success, exception, timeout và cancel không?
5. Context có chứa object mutable, payload lớn, connection, transaction hoặc native buffer không?
6. Task async có capture context rõ ràng hay đang dựa vào ThreadLocal của thread submit?
7. Queue có giới hạn để snapshot không tích lũy vô hạn không?
8. `InheritableThreadLocal` có bị dùng nhầm với thread pool không?
9. Context security/tenant có thể rò sang request khác không?
10. Shutdown/undeploy có dừng task, cleanup listener và giải phóng classloader không?
11. Có kiểm thử reuse cùng worker cho nhiều context khác nhau không?
12. Có metric hoặc diagnostic để phát hiện thread/classloader/context tăng bất thường không?

## 18. Những điểm cần ghi nhớ

- TCCL là classloader ngữ cảnh của thread; một số API như `ServiceLoader.load(service)` dùng nó để tìm provider.
- TCCL không đổi defining classloader của class; nó là tham chiếu ngữ cảnh được thư viện/framework sử dụng khi cần.
- Thread mới thường kế thừa TCCL từ thread tạo nó; worker pool có thể giữ TCCL cũ qua nhiều task.
- `ThreadLocal` giữ value riêng theo thread và không tự xóa khi task kết thúc.
- `InheritableThreadLocal` truyền giá trị lúc tạo thread, không phải mỗi lần submit task vào pool; value mặc định có thể là cùng một reference.
- Trong thread pool, luôn đặt và khôi phục/xóa context trong `finally`; bảo đảm cleanup trên chính worker thread.
- Capture context cho async task một cách tường minh; chỉ truyền các trường nhỏ, immutable và không chuyển transaction/resource tùy tiện.
- TCCL, ThreadLocal value, task queue, listener và callback có thể giữ classloader của ứng dụng sau undeploy.
- Virtual thread vẫn có context riêng; số lượng lớn virtual thread có thể làm tăng memory nếu mỗi thread giữ context lớn.
- Ngân sách thread cần tính cả stack, ThreadLocal context, task snapshot và queue; theo dõi thread count cùng heap/classloader.

Quản lý TCCL và dữ liệu theo thread đúng cách giúp worker pool tái sử dụng an toàn, ngăn rò rỉ context giữa request và tránh giữ classloader sau khi ứng dụng kết thúc vòng đời. Hãy xem context như một tài nguyên có owner, scope và thời điểm cleanup rõ ràng.
