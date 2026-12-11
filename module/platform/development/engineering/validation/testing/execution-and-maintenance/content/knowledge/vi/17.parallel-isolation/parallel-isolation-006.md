# Thread-local, static state và rò rỉ trạng thái giữa test

Khi test chạy riêng lẻ thì Pass nhưng chạy cùng suite lại Fail, nguyên nhân thường nằm ở trạng thái dùng chung hoặc tài nguyên chưa được dọn sạch. Một test có thể để lại giá trị trong ThreadLocal, thay đổi static field, ghi đè system property, giữ cache trong singleton hoặc tạo dữ liệu mà test sau vô tình đọc được. Khi bật chạy song song, các lỗi này xuất hiện khó đoán hơn vì thứ tự thực thi và thread được tái sử dụng thay đổi giữa các lần chạy.

Muốn test suite ổn định, cần xác định **ai sở hữu trạng thái**, **phạm vi sống của trạng thái**, **test nào có thể truy cập nó** và **khi nào trạng thái được khôi phục**. ThreadLocal giúp tách giá trị theo thread nhưng không tự cleanup; static field có thể được chia sẻ trong toàn bộ JVM; executor có thể tái sử dụng thread qua nhiều test; transaction hoặc request context có thể không tự truyền sang thread bất đồng bộ.

Bài viết tập trung vào ThreadLocal, static state và rò rỉ trạng thái giữa test trong môi trường Java/JUnit và CI/CD. Mục tiêu là thiết kế test độc lập, chạy song song an toàn, có thể tái lập và có đủ bằng chứng để điều tra khi xảy ra race condition hoặc test order dependency.

## 1. Trạng thái dùng chung và test isolation

Một test độc lập khi kết quả của nó chỉ phụ thuộc vào input được khai báo và fixture do chính test sở hữu. Kết quả không được thay đổi chỉ vì một test khác đã chạy trước, chạy sau hoặc chạy đồng thời.

### 1.1. Các phạm vi trạng thái thường gặp

| Phạm vi | Ví dụ | Rủi ro |
|---|---|---|
| Local variable | Biến trong method test | Thường an toàn nếu không chia sẻ reference mutable. |
| Instance field | Field của test class | Có thể bị chia sẻ nếu test instance dùng chung. |
| Thread-local | Request context, user identity, trace ID | Có thể còn sót trên thread được tái sử dụng. |
| Static field | Cache, counter, singleton, mutable map | Chia sẻ trong cùng classloader/JVM. |
| System/global state | System properties, default timezone, Locale, default charset | Ảnh hưởng nhiều test trong process. |
| External resource | Database, file, queue, port, browser session | Có thể xung đột giữa worker hoặc pipeline. |

Không phải mọi static field đều nguy hiểm. Hằng số bất biến và immutable object dùng chung thường an toàn. Rủi ro xuất hiện khi trạng thái có thể thay đổi, hoặc một object được xem là immutable nhưng chứa thành phần mutable.

### 1.2. Test isolation có nhiều lớp

Cần xem xét đồng thời:

- **Data isolation:** mỗi test có dữ liệu riêng.
- **State isolation:** test không đọc/ghi state của test khác.
- **Thread isolation:** context gắn với đúng execution thread.
- **Resource isolation:** file, port, database schema và browser context không đụng nhau.
- **Time isolation:** test kiểm soát clock và timeout.
- **Process isolation:** test thay đổi global state được chạy trong process riêng khi cần.

Tách thread không đồng nghĩa tách dữ liệu. Hai thread vẫn có thể cập nhật cùng một static map hoặc cùng một database row.

### 1.3. Dấu hiệu test bị nhiễm trạng thái

Một số triệu chứng thường gặp:

- Test Pass khi chạy riêng nhưng Fail khi chạy toàn suite.
- Chạy theo thứ tự khác nhau cho kết quả khác nhau.
- Chạy tuần tự Pass, chạy parallel Fail.
- Retry lần hai lại Pass mà không có thay đổi code.
- Test nhận user, tenant hoặc correlation ID của test trước.
- Cache trả dữ liệu cũ dù database đã reset.
- Một test làm thay đổi timezone hoặc system property khiến test khác format sai.
- Thread pool worker xử lý request mới nhưng vẫn giữ context cũ.

Khi thấy các dấu hiệu này, cần tìm state owner và lifecycle trước khi tăng retry hoặc timeout.

## 2. Static state trong JVM

Static field thuộc về class được nạp trong một classloader. Trong cùng classloader, mọi instance của class đều truy cập cùng field đó.

### 2.1. Static immutable và static mutable

Ví dụ static immutable:

~~~java
public final class TestDefaults {
    public static final Duration REQUEST_TIMEOUT =
        Duration.ofSeconds(5);

    private TestDefaults() {
    }
}
~~~

Giá trị Duration là immutable nên có thể dùng chung.

Ví dụ static mutable:

~~~java
public final class CurrentTenant {
    public static String tenantId;
}
~~~

Nếu hai test cùng ghi tenantId, giá trị cuối phụ thuộc thứ tự và timing. Một test có thể gửi request dưới tenant của test khác.

### 2.2. Static collection thường là nguồn nhiễm test

~~~java
public final class FeatureCache {
    public static final Map<String, Boolean> FLAGS =
        new ConcurrentHashMap<>();
}
~~~

ConcurrentHashMap bảo vệ cấu trúc map khỏi một số race ở mức collection, nhưng không tạo isolation giữa test. Test A có thể thêm feature flag và test B đọc thấy nó. Nếu value trong map mutable, race còn có thể xảy ra bên trong value.

Thread-safe không đồng nghĩa test-isolated.

### 2.3. Static singleton và dependency injection

Một singleton có thể giữ cache, session, current user hoặc kết quả lần chạy trước. Nếu singleton sống suốt JVM, teardown của test instance không tự reset trạng thái của singleton.

Ưu tiên:

- Inject dependency có lifecycle theo test hoặc scenario.
- Dùng immutable configuration.
- Tách cache theo tenant/test namespace khi cần.
- Cung cấp API reset rõ ràng cho test nếu singleton bắt buộc tồn tại.
- Tạo application context riêng khi isolation yêu cầu và chi phí cho phép.

Tránh dùng reflection để xóa mọi static field trong teardown. Cách đó dễ phá invariant, che giấu thiết kế stateful và phụ thuộc implementation.

### 2.4. Classloader cũng ảnh hưởng phạm vi static

Static field không nhất thiết chỉ có một bản duy nhất cho toàn process. Nếu cùng class được nạp bởi hai classloader khác nhau, mỗi classloader có thể có một bản static riêng. Điều này thường gặp trong application server, plugin hoặc test framework có classloader isolation.

Khi điều tra, ghi class name và classloader identity nếu nghi ngờ trạng thái bị giữ bởi context cũ.

## 3. ThreadLocal hoạt động như thế nào?

ThreadLocal cung cấp một giá trị riêng cho từng thread. Nhiều thread có thể dùng cùng một ThreadLocal object nhưng mỗi thread nhìn thấy giá trị riêng của nó.

### 3.1. Ví dụ request context

~~~java
public final class RequestContextHolder {
    private static final ThreadLocal<String> REQUEST_ID =
        new ThreadLocal<>();

    private RequestContextHolder() {
    }

    public static void setRequestId(String requestId) {
        REQUEST_ID.set(requestId);
    }

    public static String getRequestId() {
        return REQUEST_ID.get();
    }

    public static void clear() {
        REQUEST_ID.remove();
    }
}
~~~

Thread A có thể giữ request ID A trong khi thread B giữ request ID B. Việc set ở thread A không làm thay đổi giá trị của thread B.

### 3.2. ThreadLocal không tự dọn giá trị

Khi một thread kết thúc, giá trị gắn với thread có thể được thu hồi cùng thread. Nhưng trong server và test runner, thread thường được giữ trong pool và tái sử dụng. Nếu test không gọi remove, giá trị có thể còn lại khi thread xử lý test hoặc task tiếp theo.

Đây là nguồn phổ biến của stale context và memory retention.

### 3.3. Gọi remove trong finally

~~~java
RequestContextHolder.setRequestId("test-run-42");

try {
    service.execute();
} finally {
    RequestContextHolder.clear();
}
~~~

Cleanup phải chạy cả khi assertion hoặc service ném exception. Đặt clear sau câu lệnh có thể thất bại sẽ để lại state nếu control flow thoát sớm.

Nếu ThreadLocal có giá trị mặc định, remove sẽ làm thread quay về trạng thái chưa khởi tạo; lần get tiếp theo có thể gọi initialValue lại.

### 3.4. Dùng scope wrapper để tránh quên cleanup

Có thể đóng gói lifecycle trong AutoCloseable:

~~~java
public final class RequestContextScope implements AutoCloseable {
    private final String previous;

    public RequestContextScope(String requestId) {
        previous = RequestContextHolder.getRequestId();
        RequestContextHolder.setRequestId(requestId);
    }

    @Override
    public void close() {
        if (previous == null) {
            RequestContextHolder.clear();
        } else {
            RequestContextHolder.setRequestId(previous);
        }
    }
}
~~~

Sử dụng:

~~~java
try (RequestContextScope ignored =
         new RequestContextScope("test-run-42")) {
    service.execute();
}
~~~

Pattern lưu và khôi phục giá trị trước đó phù hợp khi scope có thể lồng nhau. Nếu contract yêu cầu context luôn bắt đầu rỗng, có thể assert trước khi set để phát hiện state leak.

## 4. Thread pool và rò rỉ ThreadLocal

Thread pool giữ thread sống qua nhiều task để giảm chi phí tạo thread. Điều đó khiến ThreadLocal có vòng đời dài hơn task đã đặt giá trị.

### 4.1. Ví dụ rò rỉ giữa hai task

~~~java
ExecutorService executor = Executors.newSingleThreadExecutor();

Future<String> first = executor.submit(() -> {
    RequestContextHolder.setRequestId("request-A");
    return RequestContextHolder.getRequestId();
});

Future<String> second = executor.submit(
    RequestContextHolder::getRequestId
);
~~~

Vì executor chỉ có một worker thread và task đầu không clear, task thứ hai có thể đọc request ID A. Test thứ hai bị ảnh hưởng dù không tự set context.

Ví dụ này cố ý bỏ cleanup để minh họa lỗi. Trong code ứng dụng, mọi task thiết lập ThreadLocal cần có finally hoặc wrapper chịu trách nhiệm clear/restore.

### 4.2. Bọc task tại ranh giới executor

Một cách là bọc task để đảm bảo cleanup:

~~~java
static Runnable withCleanRequestContext(Runnable task) {
    return () -> {
        try {
            task.run();
        } finally {
            RequestContextHolder.clear();
        }
    };
}
~~~

Khi submit, dùng wrapper:

~~~java
executor.submit(withCleanRequestContext(() -> {
    RequestContextHolder.setRequestId("request-B");
    service.execute();
}));
~~~

Wrapper chỉ clear nếu task sở hữu context theo contract. Nếu có context lồng nhau hoặc executor nhận task từ framework đã thiết lập context, cần snapshot và restore thay vì clear mù quáng.

### 4.3. ThreadLocal có thể giữ object lớn

Nếu giá trị là request object, security principal hoặc một object graph lớn, thread pool có thể giữ tham chiếu sau khi request hoàn tất. Điều này làm tăng memory retention và có thể giữ cả dữ liệu nhạy cảm.

Chỉ lưu dữ liệu tối thiểu trong ThreadLocal. Xóa ngay sau khi scope kết thúc và không dùng ThreadLocal làm kho lưu trữ lâu dài.

### 4.4. InheritableThreadLocal không giải quyết context propagation cho pool

InheritableThreadLocal sao chép giá trị sang thread con tại thời điểm thread được tạo. Thread pool thường tạo worker một lần rồi tái sử dụng, nên giá trị có thể không phản ánh context của task được submit sau đó.

Nó cũng có thể truyền object mutable theo reference hoặc tạo bản sao nông. Không dùng InheritableThreadLocal như cơ chế propagation tổng quát cho executor.

## 5. Context propagation qua tác vụ bất đồng bộ

ThreadLocal gắn với thread hiện tại. Khi code chuyển sang thread khác, context không tự động đi theo, trừ khi framework cung cấp cơ chế propagation riêng.

### 5.1. Truyền context một cách tường minh

Cách dễ hiểu nhất là đưa context thành tham số:

~~~java
public record ExecutionContext(
    String requestId,
    String tenantId,
    String actorId
) {
}

public void process(ExecutionContext context, Command command) {
    auditService.record(context.actorId(), command.id());
    handler.handle(context.tenantId(), command);
}
~~~

Context immutable giúp biết dữ liệu đến từ đâu và giảm phụ thuộc vào global state.

### 5.2. Capture và restore quanh task

Nếu thư viện legacy yêu cầu ThreadLocal, có thể capture context khi submit và restore trong worker:

~~~java
ExecutionContext captured = contextProvider.current();

executor.submit(() -> {
    ExecutionContext previous = contextProvider.currentOrNull();
    try {
        contextProvider.set(captured);
        service.execute();
    } finally {
        contextProvider.restore(previous);
    }
});
~~~

Điểm quan trọng là capture ở thread gửi task, sau đó restore/clear ở thread thực thi. Chỉ đọc ThreadLocal bên trong lambda chạy ở worker sẽ không lấy được context của caller.

### 5.3. Dùng wrapper hoặc executor decorator

Một wrapper tập trung có thể áp dụng cho Runnable, Callable hoặc executor được cấu hình. Cần bảo đảm:

- Capture snapshot tại thời điểm submit.
- Không chia sẻ mutable context giữa task nếu có thể thay đổi.
- Restore trạng thái trước đó trong finally.
- Không làm mất exception của task.
- Không ghi đè context của framework khác.
- Test trường hợp task thất bại và task bị cancel.

Framework như Spring có cơ chế task decorator hoặc context propagation riêng theo phiên bản. Hãy dùng cơ chế chính thức của framework đang chạy và xác minh lifecycle thay vì tự tạo một propagation layer chồng lấn.

### 5.4. Tránh propagation quá rộng

Không truyền toàn bộ request object hoặc security context vào background job dài hạn nếu task chỉ cần tenant ID và actor ID. Context nên chứa dữ liệu tối thiểu cần thiết, có thời hạn và không mang credential không cần thiết.

## 6. ThreadLocal trong framework và logging

Nhiều framework dùng ThreadLocal để cung cấp context tiện lợi. Test cần biết framework nào chịu trách nhiệm thiết lập và cleanup.

### 6.1. Logging MDC

MDC thường gắn correlation ID hoặc request ID với logging context. Nếu worker thread được tái sử dụng mà MDC không được clear hoặc restore, log của test sau có thể mang request ID của test trước.

Ví dụ:

~~~java
String previous = MDC.get("requestId");
try {
    MDC.put("requestId", "test-42");
    service.execute();
} finally {
    if (previous == null) {
        MDC.remove("requestId");
    } else {
        MDC.put("requestId", previous);
    }
}
~~~

MDC API và propagation behavior phụ thuộc logging backend/version. Với async logging hoặc executor, kiểm tra cơ chế context propagation của thư viện đang dùng.

### 6.2. Spring SecurityContextHolder

Spring Security thường lưu SecurityContext theo strategy, mặc định phổ biến là thread-local. Khi test tự set context, cần clear hoặc restore trong teardown. Test chạy async phải dùng cơ chế delegation/propagation được hỗ trợ và tránh mang quyền của request sang task không liên quan.

Không chỉ kiểm tra ThreadLocal đã rỗng; cần xác minh user/role hiện tại đúng cho từng test và không bị giữ từ test trước.

### 6.3. Transaction context

Một số transaction manager gắn transaction resource với thread hiện tại. Chuyển sang executor thread không có nghĩa transaction của caller tự động được truyền sang worker.

Không giả định một task bất đồng bộ nằm trong cùng transaction chỉ vì nó được submit bên trong method có annotation transaction. Nếu cần một transaction riêng, định nghĩa boundary ở worker và test commit/rollback độc lập.

### 6.4. Request scope và framework context

Request-scoped bean, locale context và tracing context có thể được framework gắn với thread. Khi dùng async executor, dùng cơ chế propagation phù hợp và xác minh cleanup khi request bị cancel, timeout hoặc ném exception.

## 7. State leak từ static cache và singleton

Cache giúp tăng tốc nhưng dễ khiến test phụ thuộc thứ tự. Reset database không xóa cache trong JVM.

### 7.1. Cache key phải chứa đúng phạm vi

Nếu cache phụ thuộc tenant, locale, user hoặc feature configuration, key cần chứa các dimension ảnh hưởng kết quả. Nếu thiếu tenant ID, test tenant B có thể nhận dữ liệu tenant A.

Dùng cache namespace riêng cho test hoặc tạo cache instance theo test context. Không dùng một key cố định cho mọi test nếu value mutable.

### 7.2. Invalidate và reset có chủ đích

Nếu singleton cache là thành phần cần test, cung cấp API rõ để:

- Xóa entry theo key.
- Xóa namespace của test.
- Đặt lại cache state.
- Chờ refresh hoàn tất nếu refresh bất đồng bộ.

Không gọi clear toàn bộ cache dùng chung trong khi test khác đang chạy. Việc reset global state có thể khiến test khác nhận cache miss hoặc dữ liệu thiếu giữa chừng.

### 7.3. Phân biệt cache production và test fixture

Fixture là dữ liệu đầu vào do test sở hữu. Cache là state phát sinh từ hoạt động của ứng dụng. Hai lớp này có lifecycle khác nhau. Test setup cần nạp fixture; teardown có thể cần invalidate cache sau khi fixture bị xóa.

Nếu test chỉ xóa row trong database nhưng cache vẫn giữ object, lần đọc tiếp theo có thể tạo false pass.

## 8. Global JVM state ngoài static field

Một test có thể thay đổi môi trường toàn process mà không chạm vào static field của ứng dụng.

### 8.1. System properties và environment

System properties có thể được thay trong JVM bằng System.setProperty. Các test dùng chung process sẽ nhìn thấy giá trị mới. Environment variables thường được cố định khi process khởi động, nhưng thư viện có thể cache giá trị đã đọc.

Nếu test phải thay system property:

1. Lưu giá trị cũ.
2. Đặt giá trị cho test.
3. Chạy thao tác.
4. Khôi phục trong finally.
5. Tránh chạy song song với test đọc cùng property.

### 8.2. Default timezone và locale

TimeZone.setDefault và Locale.setDefault thay đổi default ở cấp process. Test thay đổi các giá trị này có thể làm formatter hoặc parser trong test khác trả kết quả khác.

Ưu tiên truyền ZoneId và Locale tường minh. Nếu cần kiểm tra behavior dựa trên default, chạy trong process riêng hoặc khóa tài nguyên toàn suite.

### 8.3. Default uncaught exception handler và global registry

Một số thư viện dùng static registry, shutdown hook hoặc default uncaught exception handler. Test đăng ký listener mà không deregister có thể nhận event lặp ở lần chạy sau.

Mỗi registration cần có counterpart cleanup. Ghi lại số listener/handler trước và sau test khi nghi ngờ leak.

### 8.4. Random seed và UUID

Random dùng chung có thể làm test phụ thuộc thứ tự tiêu thụ số ngẫu nhiên. Dùng generator riêng theo test và ghi seed khi failure. UUID ngẫu nhiên vẫn có thể dùng, nhưng cần lưu ID tạo ra trong log để replay.

Không cố định một UUID duy nhất cho tất cả test nếu dữ liệu được lưu trong database dùng chung.

## 9. JUnit lifecycle và parallel execution

JUnit Jupiter mặc định thường tạo test instance riêng cho mỗi method với lifecycle PER_METHOD. Tuy nhiên, static field vẫn được chia sẻ và cấu hình PER_CLASS làm instance được dùng chung cho các method trong class.

### 9.1. PER_METHOD không bảo vệ static state

Tạo instance mới giúp cô lập instance fields giữa method. Nó không reset static field, singleton, system properties hoặc external resources.

Test cần teardown cho state ngoài instance hoặc dùng dependency có lifecycle riêng.

### 9.2. PER_CLASS và mutable instance fields

Nếu dùng TestInstance.Lifecycle.PER_CLASS, nhiều test method chia sẻ cùng object. Mutable field như currentUser, result hoặc temporary resource có thể bị truy cập song song nếu parallel execution được bật.

Chỉ dùng PER_CLASS khi state bất biến hoặc các method được đồng bộ/không chạy đồng thời theo thiết kế.

### 9.3. Bật parallel execution có chủ đích

JUnit Jupiter có thể bật parallel execution qua cấu hình, ví dụ:

~~~properties
junit.jupiter.execution.parallel.enabled = true
junit.jupiter.execution.parallel.mode.default = concurrent
junit.jupiter.execution.parallel.mode.classes.default = concurrent
~~~

Cấu hình thực tế cần chọn parallelism và strategy theo tài nguyên runner. Bật concurrent cho mọi test trước khi xác định shared state có thể làm suite mất ổn định.

### 9.4. ResourceLock cho global resource

JUnit có @ResourceLock để đánh dấu test cùng sử dụng một resource cần khóa. Ví dụ, test thay default timezone có thể dùng một resource name chung để không chạy đồng thời với test khác cũng thay timezone.

Resource lock chỉ có hiệu lực trong phạm vi test engine và cấu hình tương ứng. Nó không khóa process khác, pipeline khác hoặc service bên ngoài.

### 9.5. Cleanup trong lifecycle callback

Dùng @AfterEach hoặc extension callback để cleanup state mà test tạo. Cleanup nên chạy khi assertion thất bại. Với nhiều loại resource, dùng extension hoặc fixture abstraction để tập trung ownership và teardown.

Không dựa vào @AfterAll để dọn ThreadLocal trên worker thread nếu task đã chạy ở nhiều thread khác nhau. Cleanup phải xảy ra trên đúng thread giữ giá trị hoặc thông qua wrapper bao quanh task.

## 10. Race condition và dữ liệu chia sẻ

Khi hai test chạy đồng thời và cùng đọc/ghi một state, kết quả phụ thuộc interleaving của các thao tác.

### 10.1. Ví dụ lost update

~~~java
static int counter = 0;

@Test
void incrementsCounter() {
    counter++;
}
~~~

Phép tăng không phải thao tác nguyên tử. Hai test có thể đọc cùng giá trị rồi cùng ghi kết quả giống nhau, làm mất một lần tăng. Dùng AtomicInteger có thể làm phép tăng nguyên tử nhưng không tự cô lập test; counter vẫn được chia sẻ và test vẫn phụ thuộc giá trị khởi đầu.

### 10.2. Atomic và synchronization giải quyết tính đúng đồng thời, không giải quyết ownership

- Atomic type bảo vệ thao tác nguyên tử cụ thể.
- synchronized/Lock điều phối vùng critical section.
- Concurrent collection bảo vệ cấu trúc collection theo contract.
- Test isolation bảo đảm dữ liệu và trạng thái thuộc đúng test.

Đây là các mục tiêu khác nhau. Một static AtomicInteger vẫn là state dùng chung giữa test.

### 10.3. Dùng barrier/latch thay vì sleep để tái tạo race

Nếu cần xác minh concurrency, dùng CountDownLatch, CyclicBarrier hoặc cơ chế đồng bộ tương ứng để kiểm soát thứ tự. Không dùng Thread.sleep để hy vọng hai thread chạy đồng thời.

Ví dụ:

~~~java
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch start = new CountDownLatch(1);

Runnable task = () -> {
    ready.countDown();
    try {
        start.await();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException("Task interrupted before start", e);
    }
    service.updateSharedRecord();
};

Future<?> a = executor.submit(task);
Future<?> b = executor.submit(task);

assertTrue(ready.await(5, TimeUnit.SECONDS));
start.countDown();

a.get(10, TimeUnit.SECONDS);
b.get(10, TimeUnit.SECONDS);
~~~

Ví dụ cần xử lý InterruptedException và timeout theo convention của test. Dữ liệu dùng chung phải được tạo riêng cho scenario và kết quả cần kiểm tra theo invariant nghiệp vụ.

## 11. Cô lập dữ liệu và external resource

Ngay cả khi ThreadLocal và static state đã sạch, test vẫn có thể nhiễm nhau qua database, filesystem, queue hoặc port.

### 11.1. Database

Ưu tiên một database/schema/tenant hoặc namespace riêng theo test run/worker. Nếu dùng transaction rollback, xác minh mọi thao tác nằm trong transaction đó; tác vụ async hoặc connection khác có thể commit độc lập.

Tên resource nên chứa run ID và test ID. Cleanup chỉ xóa namespace thuộc test.

### 11.2. Filesystem

Tạo thư mục tạm riêng theo test. Không dùng file name cố định trong thư mục chung. Đóng stream trước cleanup và giữ artifact thất bại theo retention.

### 11.3. Message broker và consumer

Dùng topic, queue, consumer group hoặc message key riêng khi cần. Nếu dùng chung topic, lọc bằng correlation ID và đảm bảo consumer chỉ xử lý event thuộc scenario.

Không reset offset hoặc xóa queue dùng chung trong lúc test khác đang chạy.

### 11.4. Port và network

Port cố định có thể bị chiếm khi nhiều test worker khởi chạy cùng lúc. Ưu tiên port động và công bố endpoint được cấp qua fixture. Không để test dùng chung một mock server mutable nếu mỗi test thay response mapping.

### 11.5. Browser và session

Mỗi test UI nên có browser context/session riêng khi cần isolation. Cookie, local storage, download directory và user identity không nên được dùng chung giữa scenario nếu test thay đổi chúng.

## 12. Thiết kế test độc lập và deterministic

Test độc lập không nên cần thứ tự chạy cụ thể hoặc trạng thái do test khác tạo ra.

### 12.1. Arrange, Act, Assert, Cleanup

Một test có thể tổ chức:

1. Arrange: tạo fixture và resource riêng.
2. Act: thực hiện hành động cần kiểm tra.
3. Assert: xác minh kết quả.
4. Cleanup: giải phóng resource và khôi phục state.

Mỗi bước cần có owner. Fixture setup không nên thay đổi global state ngoài phạm vi đã khai báo.

### 12.2. Dùng dependency injection thay cho global lookup

Thay vì đọc current tenant từ static field, truyền tenant context qua constructor hoặc method khi có thể. Thay vì gọi system clock trực tiếp, inject Clock. Thay vì lấy singleton cache global, inject cache instance theo scope.

Dependency injection làm lifecycle rõ hơn và cho phép mỗi test tạo dependency riêng.

### 12.3. Dùng immutable context

Nếu context được truyền qua nhiều thread, dùng immutable record/value object. Tránh sửa tenant ID hoặc user ID sau khi task đã được submit. Một snapshot immutable giúp task có dữ liệu nhất quán trong toàn bộ thời gian chạy.

### 12.4. Random seed có thể replay

Nếu test dùng random data, tạo seed riêng và ghi seed khi thất bại. Không dùng một global Random chung cho toàn suite. Với property-based test, giữ seed và shrunk example để tái hiện case.

### 12.5. Không dùng retry để che state leak

Retry có thể làm test Pass do timing thay đổi, nhưng không chứng minh state đã được cleanup. Theo dõi first-attempt failure, chạy lặp và chạy song song để tìm dependency.

## 13. Phát hiện test order dependency và leak

Cần có các cách chạy kiểm tra tính độc lập thay vì chỉ chạy suite một lần theo thứ tự mặc định.

### 13.1. Chạy test riêng và chạy suite

So sánh:

- Test chạy riêng.
- Test chạy sau một test nghi ngờ.
- Cả class chạy tuần tự.
- Suite chạy theo thứ tự ngẫu nhiên.
- Suite chạy song song.
- Lặp lại cùng seed nhiều lần.

Nếu chỉ Fail khi có test cụ thể chạy trước, tập trung vào state mà test trước tạo hoặc thay đổi.

### 13.2. Randomize thứ tự có ghi seed

Random order giúp phát hiện hidden dependency. Luôn lưu seed hoặc thứ tự thực thi để replay. Không randomize mà không ghi metadata vì failure có thể không tái hiện được.

### 13.3. Lặp suite để phát hiện flaky

Chạy nhiều vòng có thể làm lộ race hiếm. Khi một test fail, ghi worker ID, thread name, run ID, execution order và state snapshot cần thiết.

Không chỉ tăng số lần retry và báo pass cuối cùng. Tỷ lệ first-attempt failure mới phản ánh độ ổn định.

### 13.4. So sánh state trước và sau

Với state global có thể quan sát, ghi snapshot trước/sau test:

- ThreadLocal values thuộc context được quản lý.
- MDC keys.
- System properties liên quan.
- Default timezone/locale.
- Cache entry count hoặc namespace.
- Listener/handler registrations.
- Resource count trong test namespace.

Snapshot cần redaction dữ liệu nhạy cảm và không đọc toàn bộ static fields bằng reflection trong production test.

## 14. Thu thập bằng chứng khi có leak

Khi test thất bại do trạng thái không đúng, log cần giúp xác định thread, test và resource nào sở hữu giá trị.

### 14.1. Metadata nên ghi

- Test run ID, test class và method.
- Worker/process ID.
- Thread name và thread ID.
- Execution start/end time.
- Correlation ID, tenant ID hoặc actor ID ở dạng an toàn.
- Executor/task ID nếu chạy async.
- Resource namespace.
- Random seed và execution order.
- Cleanup result.
- Static/global state liên quan nếu được phép ghi.

Không ghi credential, session token hoặc dữ liệu cá nhân vào log.

### 14.2. Thread dump và heap evidence

Với lỗi treo hoặc memory retention, có thể thu thread dump và heap dump theo chính sách CI. Thread dump giúp thấy worker đang chờ lock hoặc task nào; heap dump có thể giúp tìm object graph được giữ bởi thread hoặc static cache.

Artifact có thể chứa dữ liệu nhạy cảm. Giới hạn quyền truy cập và retention.

### 14.3. Ghi state transition có correlation ID

Nếu context bị lẫn, log mỗi lần set, restore và clear cùng thread ID và correlation ID. Không log toàn bộ object context nếu nó chứa thông tin nhạy cảm; ghi field định danh tối thiểu.

## 15. Ví dụ JUnit kiểm tra ThreadLocal cleanup

Một test đơn giản có thể xác minh scope khôi phục state ngay cả khi code bên trong ném exception:

~~~java
@Test
void restoresPreviousContextAfterFailure() {
    RequestContextHolder.setRequestId("outer");

    try {
        assertThrows(
            IllegalStateException.class,
            () -> {
                try (RequestContextScope ignored =
                         new RequestContextScope("inner")) {
                    assertEquals(
                        "inner",
                        RequestContextHolder.getRequestId()
                    );
                    throw new IllegalStateException("expected");
                }
            }
        );

        assertEquals(
            "outer",
            RequestContextHolder.getRequestId()
        );
    } finally {
        RequestContextHolder.clear();
    }
}
~~~

Test xác minh nested scope khôi phục giá trị trước đó và outer cleanup vẫn xóa state. Cần thêm test riêng cho trường hợp trước đó không có giá trị để xác minh remove được gọi.

### 15.1. Kiểm tra tái sử dụng cùng worker thread

~~~java
@Test
void workerDoesNotRetainContextBetweenTasks() throws Exception {
    ExecutorService executor = Executors.newSingleThreadExecutor();

    try {
        executor.submit(() -> {
            RequestContextHolder.setRequestId("first");
            try {
                service.execute();
            } finally {
                RequestContextHolder.clear();
            }
        }).get();

        String nextValue = executor.submit(
            RequestContextHolder::getRequestId
        ).get();

        assertNull(nextValue);
    } finally {
        executor.shutdownNow();
    }
}
~~~

Một worker thread duy nhất bảo đảm hai task dùng lại cùng thread. Test chứng minh task đầu cleanup đúng trước khi task thứ hai chạy. Trong suite thật, cần đảm bảo service và holder được khởi tạo đúng fixture.

## 16. Chiến lược xử lý và refactor stateful code

Khi phát hiện state leak, xử lý theo ownership và lifecycle thay vì chỉ thêm reset rải rác.

### 16.1. Ưu tiên theo thứ tự

1. Xác định state nào bị chia sẻ và ai thay đổi nó.
2. Xác định phạm vi cần có: method, test, thread, request, application hay process.
3. Thu hẹp scope bằng instance hoặc dependency injection.
4. Dùng immutable value cho context có thể chia sẻ.
5. Nếu cần ThreadLocal, đặt scope wrapper và cleanup trong finally.
6. Nếu cần static cache, thêm namespace hoặc lifecycle/reset API rõ.
7. Với global JVM state, serialize test hoặc chạy process riêng.
8. Thêm regression test chứng minh state không rò rỉ.
9. Bật parallel execution từng nhóm sau khi isolation được xác minh.

### 16.2. Không reset quá rộng

Reset toàn bộ singleton hoặc cache trước mỗi test có thể phá state của test khác đang chạy. Chỉ reset namespace do test sở hữu. Nếu không thể xác định ownership, cần xem xét chạy test trong process riêng.

### 16.3. Khi process isolation phù hợp

Một số test phải thay đổi system default, native library state, static registry không reset được hoặc singleton framework toàn cục. Khi đó chạy test class/suite trong forked JVM có thể tạo ranh giới sạch hơn.

Forked process tốn tài nguyên và khởi động chậm hơn. Dùng cho test thực sự cần global isolation, không thay thế việc cô lập mọi fixture thông thường.

## 17. Ma trận kiểm thử isolation

| Kịch bản | Cách kích hoạt | Assertion chính |
|---|---|---|
| ThreadLocal cleanup | Task set context rồi kết thúc | Task kế tiếp trên cùng worker không thấy context cũ. |
| Nested scope | Set outer rồi inner, đóng inner | Outer context được khôi phục. |
| Exception path | Ném exception trước cleanup | finally/AutoCloseable vẫn restore. |
| Async propagation | Submit task từ caller có context | Worker nhận đúng snapshot hoặc context được truyền rõ. |
| Async isolation | Hai task có tenant khác nhau | Không đọc nhầm tenant của task còn lại. |
| Static cache | Hai test dùng cùng key nhưng namespace khác | Kết quả không lẫn giữa test. |
| Global timezone | Một test thay default timezone | Test khác không chạy đồng thời hoặc không bị ảnh hưởng. |
| Parallel database | Nhiều worker tạo dữ liệu | Namespace/record của từng worker tách biệt. |
| Test order | Randomized order với seed cố định | Có thể replay và không phụ thuộc thứ tự. |
| Cleanup failure | Cố ý làm cleanup lỗi | Failure được báo riêng và resource tồn dư được ghi nhận. |

Không nhất thiết chạy toàn bộ matrix ở mỗi pull request. Chọn test nhanh cho mỗi thay đổi; chạy stress/repeat/parallel suite theo lịch hoặc trước release.

## 18. Checklist vận hành

### Trước khi chạy

- [ ] Xác định static mutable field, singleton, cache và global state có liên quan.
- [ ] Xác định ThreadLocal nào được framework hoặc ứng dụng sử dụng.
- [ ] Mỗi context có owner và lifecycle rõ.
- [ ] Task async có context propagation/restore được định nghĩa.
- [ ] Executor worker được cleanup sau mỗi task.
- [ ] Database, file, queue, port và browser resource có namespace riêng.
- [ ] Global state test được serialize hoặc chạy trong process riêng.
- [ ] Random seed và execution order có thể replay.

### Trong khi chạy

- [ ] ThreadLocal được set và remove/restore trong finally.
- [ ] MDC, SecurityContext và transaction context theo đúng lifecycle.
- [ ] Không dùng InheritableThreadLocal như propagation mặc định cho thread pool.
- [ ] Static collection không được xem là isolated chỉ vì thread-safe.
- [ ] Parallel test không sửa cùng global property hoặc resource.
- [ ] Race test dùng latch/barrier thay vì sleep.
- [ ] Log có test ID, worker ID và thread ID.

### Sau khi chạy

- [ ] Context không còn sót trên worker thread.
- [ ] Cache/listener/registry được cleanup theo namespace.
- [ ] System property, timezone và locale được restore nếu có thay đổi.
- [ ] Executor và browser context do test tạo được đóng.
- [ ] External resource chỉ được xóa trong phạm vi test sở hữu.
- [ ] Failure evidence lưu execution order, seed và thread metadata.
- [ ] First-attempt failure rate và retry count được theo dõi.
- [ ] Test order và parallel matrix được chạy theo lịch phù hợp.

## Kết luận

ThreadLocal, static field và singleton là các cơ chế quản lý state có phạm vi sống khác nhau. ThreadLocal tách giá trị theo thread nhưng vẫn có thể rò rỉ khi worker được tái sử dụng; static mutable state được chia sẻ trong classloader; context không tự truyền qua executor; transaction và security context có thể gắn với thread hiện tại. Thread-safe collection chỉ bảo vệ thao tác dữ liệu theo contract, không bảo đảm test isolation.

Một test suite đáng tin cậy cần xác định ownership, truyền context tường minh, dùng immutable value, cleanup trong finally hoặc scope wrapper, cô lập external resource và kiểm tra cả thứ tự ngẫu nhiên lẫn chạy song song. Khi mỗi test sở hữu dữ liệu và state của mình, còn global state được quản lý bằng lock hoặc process boundary phù hợp, lỗi phụ thuộc thứ tự và race condition sẽ dễ tái hiện, điều tra và ngăn tái phát hơn.
