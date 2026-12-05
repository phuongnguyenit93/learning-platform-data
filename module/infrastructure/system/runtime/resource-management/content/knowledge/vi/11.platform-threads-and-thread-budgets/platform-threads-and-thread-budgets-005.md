# ThreadFactory, tên thread và nhận diện thành phần sở hữu

## 1. Vì sao cần nhận diện thread?

Trong ứng dụng Java server, thread có thể được tạo bởi nhiều thành phần: HTTP server, executor xử lý request, scheduler, client database, thư viện messaging, GC, JIT compiler và các tác vụ nền. Khi số thread tăng, một thread bị treo hoặc một tác vụ không kết thúc, người vận hành cần trả lời:

- Thread này được tạo cho thành phần nào?
- Nó thuộc executor/pool nào và phục vụ loại công việc gì?
- Ai chịu trách nhiệm shutdown executor và chờ thread kết thúc?
- Thread đang chạy, chờ queue, block I/O hay chờ lock?
- Có bao nhiêu thread được phép tồn tại trong ngân sách của thành phần đó?

Tên mặc định như Thread-7 hoặc pool-2-thread-1 không cung cấp đủ ngữ cảnh. Một naming convention rõ ràng giúp nhận diện thread trong thread dump, log, JFR và dashboard. **ThreadFactory** là điểm chuẩn để áp dụng quy tắc tạo thread cho executor và các API nhận factory.

Trong module **RUNTIME_RESOURCE_MANAGEMENT**, platform thread là tài nguyên runtime có chi phí native và có giới hạn từ JVM, hệ điều hành và container. ThreadFactory giúp đặt tên, thiết lập thuộc tính lúc tạo và gắn thread với component; executor mới là nơi kiểm soát số worker, queue, admission và lifecycle.

## 2. ThreadFactory là gì?

**ThreadFactory** là interface trong package **java.util.concurrent** dùng để tạo thread cho một tác vụ Runnable:

~~~java
public interface ThreadFactory {
    Thread newThread(Runnable r);
}
~~~

Executor gọi phương thức này khi cần tạo worker thread. Factory trả về một Thread chưa được start; executor chịu trách nhiệm khởi chạy và quản lý worker theo implementation của nó.

Một ThreadFactory thường chịu trách nhiệm:

- Đặt tên thread theo service, component, role và số thứ tự.
- Chọn daemon hay non-daemon theo lifecycle của công việc.
- Gắn UncaughtExceptionHandler để ghi nhận lỗi thoát khỏi thread.
- Chọn context class loader theo chính sách ứng dụng.
- Thiết lập priority nếu có yêu cầu đã được kiểm chứng.
- Tạo thread thuộc loại phù hợp với API đang dùng, ví dụ platform thread.

ThreadFactory không tự giới hạn số thread, không giới hạn queue, không quản lý timeout của task và không tự shutdown pool. Những chính sách đó thuộc executor hoặc component sở hữu executor.

### 2.1. Vòng đời tạo worker

~~~mermaid
flowchart TD
    A[Component tạo Executor] --> B[Executor cần worker]
    B --> C[Gọi ThreadFactory.newThread]
    C --> D[Factory đặt tên và thuộc tính]
    D --> E[Trả về Thread chưa start]
    E --> F[Executor start worker]
    F --> G[Worker nhận và chạy task]
    G --> H{Pool shutdown hoặc worker kết thúc?}
    H -->|Worker còn được dùng| G
    H -->|Không còn worker| I[Executor quản lý kết thúc]
    I --> J[Component xác nhận shutdown hoàn tất]
~~~

Một executor có thể gọi factory nhiều lần trong suốt vòng đời. Với ThreadPoolExecutor, worker thường được tạo khi cần đáp ứng core pool size hoặc tải vượt khả năng hiện tại. Khi worker chết do lỗi không được xử lý, executor có thể tạo worker thay thế nếu chính sách và trạng thái pool cho phép.

### 2.2. Hợp đồng của newThread

Factory nên trả về một Thread mới, chưa được start và gắn với đúng Runnable được truyền vào. Không start thread bên trong factory vì executor cần quản lý thời điểm worker bắt đầu. Không trả về cùng một Thread instance cho nhiều lần gọi.

Interface cho phép factory trả về null nếu không thể tạo thread. Một executor có thể không tạo được worker mới trong trường hợp này; task có thể tiếp tục nằm trong queue hoặc không được thực thi tùy trạng thái và chính sách executor. Với factory do ứng dụng quản lý, nên ghi nhận lỗi tạo thread và thiết kế giới hạn để failure có thể quan sát được.

## 3. Naming convention cho platform thread

Tên thread nên trả lời được ba câu hỏi: service nào, component nào và thread đảm nhận role gì. Một định dạng ngắn, ổn định thường dễ dùng hơn tên chứa quá nhiều metadata.

Ví dụ:

~~~text
checkout-api-http-worker-1
checkout-api-db-pool-2
checkout-api-cache-refresh-1
checkout-api-report-scheduler-3
~~~

Có thể định nghĩa quy ước:

~~~text
<service>-<component>-<role>-<sequence>
~~~

| Thành phần tên | Ý nghĩa | Ví dụ |
|---|---|---|
| service | Tên ứng dụng hoặc service | checkout-api |
| component | Thành phần tạo/đăng ký pool | db, http, report |
| role | Loại công việc chính | worker, scheduler, listener |
| sequence | Số thứ tự trong phạm vi factory/pool | 1, 2, 3 |

Tên thread cần ổn định trong suốt vòng đời worker. Không đặt tên theo request ID, user ID, email hoặc dữ liệu cá nhân vì tên có thể xuất hiện trong log, dump và công cụ giám sát. Thông tin request/trace nên được ghi ở task log hoặc tracing context theo từng công việc.

### 3.1. Một factory cho mỗi component hoặc pool

Tạo factory riêng cho từng pool giúp prefix thể hiện owner rõ ràng. Nếu nhiều executor không liên quan dùng chung một factory, tên thread có thể không cho biết pool nào đang sở hữu worker.

Ví dụ, pool truy vấn database và pool gửi email nên có prefix khác nhau dù cùng thuộc một service. Cách đặt tên này hỗ trợ:

- Lọc thread dump theo prefix.
- Nhận diện pool tạo quá nhiều worker.
- Đối chiếu thread với metric của executor.
- Tìm thread giữ connection, buffer hoặc context quá lâu.
- Phân biệt worker ứng dụng với thread do JVM hoặc thư viện tạo.

Tên là nhãn chẩn đoán, không phải bằng chứng quyền sở hữu hay ranh giới bảo mật. Ownership vẫn phải được thể hiện bằng tham chiếu executor, component lifecycle và registry/metric của ứng dụng.

### 3.2. Sequence và tính duy nhất

Dùng bộ đếm nguyên tử nếu factory có thể được nhiều thread gọi đồng thời. Bộ đếm nên thuộc factory hoặc pool cần nhận diện. Nếu factory được chia sẻ giữa nhiều pool, sequence có thể liên tục nhưng prefix không còn thể hiện rõ từng owner.

Không cần giữ sequence toàn cục qua nhiều lần khởi động process. Thread name chỉ cần duy nhất đủ để phân biệt worker trong phạm vi process và hỗ trợ điều tra. Khi cần nhận diện instance qua nhiều process, kết hợp tên service/pool với instance ID trong log hoặc telemetry, không nhét toàn bộ ID dài vào tên từng thread.

## 4. Tạo ThreadFactory tùy chỉnh

Có thể triển khai ThreadFactory bằng cách tạo Thread, đặt tên và cấu hình thuộc tính trước khi trả về.

~~~java
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.atomic.AtomicInteger;

public final class NamedPlatformThreadFactory implements ThreadFactory {
    private final String prefix;
    private final AtomicInteger sequence = new AtomicInteger();
    private final boolean daemon;
    private final Thread.UncaughtExceptionHandler exceptionHandler;

    public NamedPlatformThreadFactory(
            String prefix,
            boolean daemon,
            Thread.UncaughtExceptionHandler exceptionHandler) {
        this.prefix = prefix;
        this.daemon = daemon;
        this.exceptionHandler = exceptionHandler;
    }

    @Override
    public Thread newThread(Runnable task) {
        Thread thread = new Thread(
            task, prefix + "-" + sequence.incrementAndGet());

        thread.setDaemon(daemon);
        if (exceptionHandler != null) {
            thread.setUncaughtExceptionHandler(exceptionHandler);
        }
        return thread;
    }
}
~~~

Factory trên phù hợp với JDK hiện đại và các phiên bản Java có constructor Thread nhận Runnable cùng tên. Bộ đếm AtomicInteger bảo đảm tên không trùng khi nhiều lời gọi newThread diễn ra đồng thời.

Cần kiểm tra prefix không rỗng và chỉ chứa thông tin nhận diện thành phần. Trong code production, có thể validate prefix ở constructor để tránh tên null, quá dài hoặc không tuân theo convention.

### 4.1. Thiết lập UncaughtExceptionHandler

Ví dụ tạo handler ghi tên thread và lỗi:

~~~java
Thread.UncaughtExceptionHandler handler = (thread, error) -> {
    System.err.printf(
        "Uncaught exception on %s: %s%n",
        thread.getName(), error);
};

ThreadFactory factory = new NamedPlatformThreadFactory(
    "checkout-api-db-worker",
    false,
    handler);
~~~

Handler này được gọi khi exception thoát khỏi Runnable đang chạy trực tiếp trên thread và làm thread kết thúc. Nó là điểm ghi nhận lỗi cuối cùng, không thay thế xử lý lỗi nghiệp vụ bên trong task.

Có một khác biệt quan trọng với executor:

- Task gửi bằng **execute()** nếu ném RuntimeException/Error thoát khỏi worker loop có thể làm worker kết thúc; UncaughtExceptionHandler có thể được gọi.
- Task gửi bằng **submit()** thường được bọc trong FutureTask; exception được lưu trong Future và không thoát khỏi worker thread theo cách thông thường. Handler không nhất thiết được gọi. Caller cần đọc Future.get(), hoặc có cơ chế quan sát lỗi task riêng.

Không giả định UncaughtExceptionHandler sẽ nhìn thấy mọi exception trong pool. Cần ghi nhận cả lỗi task, lỗi worker và lỗi tạo thread.

### 4.2. Không nuốt lỗi trong handler

UncaughtExceptionHandler nên ghi log có cấu trúc, metric hoặc thông báo tới cơ chế giám sát. Không nên cố tiếp tục sử dụng trạng thái worker đã hỏng. Nếu task có thể phục hồi, xử lý lỗi ở lớp task/service và định nghĩa retry/idempotency rõ ràng.

Không thực hiện thao tác blocking dài trong handler vì thread đang kết thúc. Nếu cần gửi cảnh báo ra hệ thống từ xa, nên đẩy sự kiện sang một kênh có giới hạn và có lifecycle riêng.

## 5. Dùng Thread.ofPlatform() trên JDK 21+

Từ Java 21, Thread Builder API cho phép cấu hình platform thread theo cách dễ đọc hơn. Có thể tạo factory từ builder:

~~~java
import java.util.concurrent.ThreadFactory;

ThreadFactory factory = Thread.ofPlatform()
    .name("checkout-api-db-worker-", 1)
    .daemon(false)
    .uncaughtExceptionHandler((thread, error) ->
        System.err.printf(
            "Uncaught exception on %s: %s%n",
            thread.getName(), error))
    .inheritInheritableThreadLocals(false)
    .factory();
~~~

Với name prefix và start index, builder tạo tên dạng prefix cộng sequence. Factory trả về từ builder có thể được truyền cho executor. Phương thức **inheritInheritableThreadLocals(false)** giúp worker mới không tự động kế thừa InheritableThreadLocal từ thread tạo nó; lựa chọn này hữu ích khi cần tránh vô tình mang context của request hoặc component khởi tạo sang worker sống lâu.

Ví dụ dùng Thread Builder API yêu cầu JDK 21 trở lên. Với JDK cũ hơn, dùng implementation ThreadFactory truyền thống và cấu hình các thuộc tính có API tương ứng.

Không phải mọi thuộc tính đều nên đặt giống nhau cho mọi service. Context class loader, daemon flag và priority cần theo chính sách runtime/framework. Đặc biệt, không ép context class loader về system loader nếu ứng dụng server/plugin cần class loader của ứng dụng để nạp resource hoặc provider.

## 6. Daemon và non-daemon thread

Platform thread có thể là daemon hoặc non-daemon:

- **Non-daemon:** giữ JVM sống khi còn thread non-daemon đang hoạt động.
- **Daemon:** không ngăn JVM kết thúc khi chỉ còn daemon thread.

ThreadFactory phải đặt daemon status trước khi thread được start. Chọn sai có thể làm ứng dụng thoát khi công việc nền chưa hoàn tất hoặc khiến shutdown bị treo do thread không dừng.

| Loại công việc | Chính sách thường phù hợp | Lý do |
|---|---|---|
| Request worker cần hoàn tất hoặc được shutdown có kiểm soát | Non-daemon | Lifecycle phải được quản lý rõ ràng |
| Scheduler quan trọng cần flush/cleanup | Thường non-daemon | Cần dừng và chờ theo deadline |
| Telemetry best-effort, có thể mất khi process kết thúc | Có thể daemon nếu thư viện hỗ trợ đúng | Không giữ JVM sống chỉ vì công việc phụ |
| Thread do thư viện quản lý | Theo contract và hướng dẫn của thư viện | Tránh can thiệp trái semantics của thư viện |

Daemon không phải cách thay thế shutdown. Daemon thread có thể bị dừng khi JVM kết thúc mà không có cơ hội hoàn tất cleanup. Nếu thread giữ file, socket, connection hoặc native resource, cần lifecycle và cleanup tường minh.

## 7. ThreadFactory và quyền sở hữu executor

Một component tạo executor cần giữ tham chiếu executor và chịu trách nhiệm lifecycle. ThreadFactory chỉ mô tả cách tạo worker.

Một quy tắc ownership rõ ràng:

1. Component khởi tạo executor và factory.
2. Component đăng ký executor vào lifecycle/shutdown hook phù hợp.
3. Executor nhận task và quản lý worker.
4. Khi component dừng, component ngừng nhận task mới.
5. Executor shutdown, chờ task đang chạy trong deadline.
6. Nếu quá deadline, component áp dụng chính sách hủy/interrupt.
7. Component xác nhận executor kết thúc hoặc ghi nhận worker còn sống.

Không để nhiều component cùng nghĩ mình là owner của một executor. Component mượn executor dùng chung không được tự ý shutdown nó; owner phải công bố API submit/close hoặc lifecycle rõ ràng.

### 7.1. Ví dụ bounded ThreadPoolExecutor

ThreadFactory không giới hạn thread count. Giới hạn worker và queue phải được đặt ở executor:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadFactory dbFactory = new NamedPlatformThreadFactory(
    "checkout-api-db-worker",
    false,
    (thread, error) -> System.err.printf(
        "Worker %s terminated: %s%n", thread.getName(), error));

ThreadPoolExecutor dbExecutor = new ThreadPoolExecutor(
    8,
    8,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(256),
    dbFactory,
    new ThreadPoolExecutor.AbortPolicy());
~~~

Ví dụ này tạo tối đa tám worker và queue có sức chứa 256 task. Khi worker bận và queue đầy, AbortPolicy từ chối task bằng RejectedExecutionException. Caller cần xử lý rejection theo semantics nghiệp vụ, chẳng hạn trả lỗi quá tải, retry có giới hạn hoặc backpressure.

Không dùng CallerRunsPolicy một cách máy móc. Policy này có thể khiến thread gửi task thực thi công việc, làm thay đổi latency và có thể đưa request thread vào một tác vụ vốn được tách pool. Chọn rejection policy dựa trên khả năng chịu tải và yêu cầu của caller.

### 7.2. Shutdown executor có deadline

~~~java
import java.util.List;
import java.util.concurrent.TimeUnit;

dbExecutor.shutdown();

try {
    if (!dbExecutor.awaitTermination(30, TimeUnit.SECONDS)) {
        List<Runnable> notStarted = dbExecutor.shutdownNow();
        System.err.printf(
            "Executor stopped waiting; %d queued tasks were not started%n",
            notStarted.size());

        if (!dbExecutor.awaitTermination(10, TimeUnit.SECONDS)) {
            System.err.println("Executor still has active workers");
        }
    }
} catch (InterruptedException interrupted) {
    dbExecutor.shutdownNow();
    Thread.currentThread().interrupt();
}
~~~

Đoạn code minh họa trình tự shutdown và chờ có giới hạn. Trong ứng dụng thực tế, đặt đoạn này trong lifecycle của component, bảo đảm chỉ owner gọi shutdown và ghi nhận task bị từ chối/hủy. shutdownNow() yêu cầu interrupt worker; task phải hợp tác với interruption và không được bỏ qua interrupt một cách tùy tiện.

## 8. Nhận diện owner qua thread dump và log

Tên thread giúp tìm nhóm worker, nhưng cần đối chiếu với trạng thái thực tế.

Ví dụ các tên:

~~~text
checkout-api-db-worker-1
checkout-api-db-worker-2
checkout-api-http-worker-1
checkout-api-report-scheduler-1
~~~

Trong thread dump, có thể lọc theo prefix để kiểm tra:

- Bao nhiêu worker thuộc pool database?
- Worker nào đang RUNNABLE, BLOCKED, WAITING hoặc TIMED_WAITING?
- Có nhiều worker cùng chờ một monitor/lock không?
- Worker nào đang chờ socket hoặc database?
- Có thread tên của pool nhưng không còn component owner tương ứng không?

Tên thread thường được giữ trong log và dump, nên dùng tên ổn định, dễ tìm. Không thay tên thread theo từng task; điều đó làm mất khả năng nhận diện worker và có thể gây nhiễu khi điều tra.

### 8.1. Thread name và log context

Thread name mô tả worker lâu dài. Request ID, trace ID, tenant hoặc user context thay đổi theo từng task. Hai loại thông tin này không nên trộn lẫn.

Với executor dùng lại worker, cần truyền context ở ranh giới submit task. Một wrapper có thể capture trace context khi submit, restore trước khi chạy và clear trong finally. Nếu chỉ đặt context vào ThreadLocal lúc worker được tạo, context đó không thay đổi theo từng task và có thể bị stale.

~~~java
Runnable contextualTask(Runnable task, TraceContext captured) {
    return () -> {
        TraceContext previous = TraceContextHolder.get();
        try {
            TraceContextHolder.set(captured);
            task.run();
        } finally {
            if (previous == null) {
                TraceContextHolder.clear();
            } else {
                TraceContextHolder.set(previous);
            }
        }
    };
}
~~~

Đây là ví dụ khái niệm; TraceContextHolder là abstraction do ứng dụng cung cấp. Trong code thật, cần xác định semantics khi lồng context và bảo đảm cleanup kể cả khi task ném exception.

### 8.2. ThreadLocal và InheritableThreadLocal

ThreadLocal gắn giá trị với thread. Khi worker sống lâu và được tái sử dụng, giá trị có thể tồn tại qua nhiều task nếu không remove hoặc reset. Điều này có thể giữ object graph lớn và gây rò rỉ dữ liệu giữa các request.

InheritableThreadLocal sao chép giá trị theo quy tắc kế thừa khi thread con được tạo. Với thread pool, worker thường được tạo một lần rồi tái sử dụng; nó không tự nhận context mới cho mỗi task. Vì vậy, context propagation phải được thực hiện khi submit/chạy task, không dựa vào việc tạo worker.

## 9. Context class loader và thread ownership

Thread có context class loader (TCCL), thường được dùng bởi ServiceLoader, framework, logging hoặc thư viện để tìm class/resource. Thread mới có thể kế thừa context class loader từ thread tạo nó.

Một worker sống lâu có thể giữ classloader của ứng dụng/plugin ngay cả khi component đã dừng. Trong môi trường redeploy, điều này có thể ngăn classloader được thu gom.

Chính sách nên rõ ràng:

- Chọn classloader phù hợp với component cần chạy trên worker.
- Nếu task cần context classloader khác, thiết lập quanh task và khôi phục trong finally.
- Khi executor dừng, bảo đảm worker kết thúc và không còn callback/listener giữ classloader.
- Không đặt system classloader cho mọi thread nếu ứng dụng cần TCCL riêng.

ThreadFactory là nơi phù hợp để đặt giá trị ban đầu cho worker; task decorator phù hợp để thay đổi context theo từng tác vụ.

## 10. Priority và các thuộc tính thread khác

Thread priority là gợi ý cho scheduler của JVM/hệ điều hành, không phải bảo đảm rằng thread ưu tiên cao sẽ hoàn thành trước. Cách ánh xạ priority phụ thuộc nền tảng và JVM.

Không tăng priority để chữa thread pool quá tải hoặc latency xấu. Việc đó có thể làm các thread khác thiếu CPU và khiến hệ thống khó dự đoán. Tối ưu admission, queue, concurrency và dependency trước.

ThreadFactory cũng có thể thiết lập tên, daemon status và exception handler. Với thread group, cần nhớ rằng group không thay thế ownership của executor và một số API ThreadGroup đã cũ. Không dựa vào group để lập ngân sách thread hoặc quản lý shutdown.

## 11. Platform thread và ngân sách tài nguyên

Mỗi platform thread thường gắn với một native thread của hệ điều hành. Nó có chi phí tạo, scheduling, stack và cấu trúc runtime. Nhiều platform thread có thể làm tăng:

- Native memory dành cho stack và cấu trúc thread.
- Số PID/thread mà container hoặc hệ điều hành cho phép.
- Context switching và scheduler overhead.
- Số kết nối, socket hoặc request đồng thời mà ứng dụng có thể mở.
- Chi phí shutdown và điều tra thread dump.

Stack size được cấu hình qua JVM, thường bằng **-Xss** cho platform thread. Stack có thể được reserve trong không gian địa chỉ và commit dần theo mức sử dụng; không nên nhân -Xss với số thread rồi coi kết quả là RSS chính xác. Tuy vậy, số thread tăng vẫn có thể làm native memory và virtual address space tăng đáng kể.

### 11.1. Ngân sách thread tổng thể

Thread budget không chỉ là tổng số worker do ứng dụng tự tạo. Cần tính cả:

- HTTP server/client thread.
- Executor và scheduler của ứng dụng.
- Database driver, messaging client và thư viện nền.
- GC worker, JIT compiler, reference handler, cleaner và thread runtime khác.
- Agent, profiler hoặc telemetry thread.
- Thread tạm thời do tác vụ native/JNI tạo.

Một mô hình khái niệm:

\[
T_{process} =
T_{application} + T_{libraries} + T_{JVM} + T_{agents} + T_{temporary}
\]

Với giới hạn PID/thread của container hoặc hệ điều hành, cần dành headroom thay vì cấp hết ngân sách cho pool ứng dụng.

### 11.2. Tính thread budget theo component

Lập bảng theo owner giúp phát hiện pool nào chiếm phần lớn:

| Component | Max worker | Queue limit | Loại công việc | Dependency/giới hạn |
|---|---:|---:|---|---|
| HTTP application | 32 | Theo server | Xử lý request | CPU, downstream |
| Database pool worker | 8 | 256 | Query/transaction | Số connection database |
| Report worker | 4 | 32 | Batch/CPU + I/O | Storage và memory |
| Scheduler | 2 | Theo lịch | Tác vụ định kỳ | Số job đồng thời |
| Event listener | 6 | 128 | Consume message | Broker và partition |

Số liệu chỉ là ví dụ. Cần cộng worker tối đa với thread nền của JVM/thư viện và so sánh với PID limit. Không để mỗi component tự đặt pool size mà không có ngân sách tổng.

## 12. Chọn concurrency theo loại công việc

Với công việc CPU-bound, số worker runnable quá lớn so với CPU hiệu dụng có thể làm context switching tăng mà throughput không cải thiện. Có thể bắt đầu thử nghiệm quanh số CPU hiệu dụng rồi đo throughput, latency và CPU.

Với công việc I/O-bound, worker có thể chờ network, disk hoặc database nên số thread có thể lớn hơn số core. Tuy nhiên, không được tăng vô hạn: concurrency vẫn bị giới hạn bởi connection pool, rate limit, memory, queue và khả năng phục vụ của dependency.

Cần phân biệt:

- **CPU capacity:** số core/quota thực tế mà process có thể dùng.
- **Concurrency:** số tác vụ đang chạy hoặc đang chờ đồng thời.
- **Parallelism:** số tác vụ thực sự chạy song song trên CPU tại một thời điểm.
- **Queue capacity:** số tác vụ được phép chờ trước khi từ chối hoặc backpressure.

ThreadFactory đặt tên và thuộc tính cho worker; executor giới hạn concurrency; queue và rejection policy kiểm soát backlog. Cả ba cần được thiết kế cùng nhau.

## 13. ThreadFactory với ScheduledExecutorService

Scheduler cũng cần tên thread thể hiện owner và role. Ví dụ:

~~~java
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.TimeUnit;

ThreadFactory schedulerFactory = new NamedPlatformThreadFactory(
    "checkout-api-cache-refresh",
    false,
    (thread, error) -> System.err.printf(
        "Scheduler %s failed: %s%n", thread.getName(), error));

ScheduledExecutorService scheduler =
    Executors.newScheduledThreadPool(2, schedulerFactory);

scheduler.scheduleWithFixedDelay(
    this::refreshCache,
    0,
    30,
    TimeUnit.SECONDS);
~~~

Trong ví dụ, hai worker được tạo khi cần. Nếu một task định kỳ ném exception mà không được xử lý, hành vi tiếp tục của lịch phụ thuộc phương thức schedule được dùng; với scheduleAtFixedRate/scheduleWithFixedDelay, exception có thể ngăn các lần chạy tiếp theo của task đó. Nên xử lý lỗi bên trong task, ghi metric và xác định chính sách retry.

Scheduler có lifecycle riêng. Khi component dừng, hủy lịch và shutdown scheduler; không dựa vào daemon thread để bỏ qua cleanup.

## 14. Virtual thread khác platform thread ở đâu?

Virtual thread (được chuẩn hóa trong JDK 21) có mô hình chi phí khác platform thread. Nhiều virtual thread có thể được multiplex trên một số platform thread carrier. Do đó, không áp dụng nguyên xi công thức ngân sách platform thread cho virtual thread.

Với bài học này, ThreadFactory và naming convention vẫn cần gắn đúng loại thread:

- Dùng **Thread.ofPlatform().factory()** khi cần tạo platform thread.
- Dùng **Thread.ofVirtual().factory()** khi chủ đích tạo virtual thread và runtime hỗ trợ.
- Không dùng virtual thread để bỏ qua giới hạn database connection, file descriptor, rate limit hoặc memory.
- Không tạo một platform thread cho mỗi request chỉ vì ThreadFactory làm việc đó thuận tiện.

Virtual thread không loại bỏ nhu cầu đặt giới hạn cho tài nguyên downstream. Khi nhiều virtual thread cùng chờ một pool connection nhỏ, connection pool vẫn là giới hạn thực tế.

## 15. Quan sát thread count và trạng thái

### 15.1. ThreadMXBean

JVM cung cấp **ThreadMXBean** qua ManagementFactory để quan sát số thread:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean threadBean =
    ManagementFactory.getThreadMXBean();

int current = threadBean.getThreadCount();
int peak = threadBean.getPeakThreadCount();
long totalStarted = threadBean.getTotalStartedThreadCount();

System.out.printf(
    "current=%d peak=%d totalStarted=%d%n",
    current, peak, totalStarted);
~~~

Các metric này cho biết tổng thread của JVM, không chỉ worker của một pool. Muốn nhận diện owner, cần kết hợp thread name, executor metrics và component registry.

ThreadMXBean còn hỗ trợ tìm deadlock và lấy thread information/dump theo API phù hợp. Một thread dump có thể giúp xác định trạng thái RUNNABLE, BLOCKED, WAITING hoặc TIMED_WAITING và stack trace hiện tại.

### 15.2. Công cụ chẩn đoán

- **jcmd <pid> Thread.print:** lấy thread dump trên JVM hỗ trợ.
- **jstack <pid>:** công cụ tạo thread dump.
- **JFR:** quan sát ThreadStart/ThreadEnd, park, monitor contention, execution sample và sự kiện runtime khác tùy cấu hình.
- **Executor metrics:** pool size, active count, queue size, completed task count và rejected task.
- **Container metrics:** PID/thread count, CPU throttling và memory pressure.

Không chỉ đếm thread. Một pool có 20 worker nhưng queue tăng liên tục có thể quá tải; pool có 100 worker chủ yếu WAITING có thể đang giữ tài nguyên không cần thiết. Kết hợp số thread với trạng thái, queue wait, task duration và downstream latency.

### 15.3. Metric theo owner

Metric nên có nhãn bounded như service, component và pool. Tránh đưa request ID hoặc user ID thành label vì cardinality có thể tăng không giới hạn.

Các metric hữu ích:

| Metric | Ý nghĩa |
|---|---|
| pool_size | Số worker hiện có |
| active_workers | Số worker đang thực thi task |
| queue_depth | Số task đang chờ |
| queue_wait_time | Thời gian task chờ trước khi chạy |
| task_duration | Thời gian thực thi task |
| completed_tasks | Tổng task hoàn tất |
| rejected_tasks | Task bị từ chối |
| thread_creation_failures | Lỗi tạo worker nếu ứng dụng ghi nhận |
| shutdown_duration | Thời gian executor kết thúc |

Tên thread hỗ trợ điều tra từng worker; metric theo pool hỗ trợ theo dõi xu hướng và ngân sách.

## 16. Những lỗi thường gặp

- **Dùng tên mặc định:** khó nhận diện owner khi có nhiều executor và thư viện.
- **Dùng một factory chung cho mọi pool:** prefix không còn chỉ ra component cụ thể.
- **Nghĩ ThreadFactory giới hạn số worker:** số lượng thuộc executor, queue và admission policy.
- **Start thread bên trong newThread:** phá vỡ hợp đồng để executor quản lý worker.
- **Trả lại cùng một Thread instance:** thread không thể được start lại sau khi đã kết thúc.
- **Dùng daemon thay cho shutdown:** công việc và cleanup có thể bị bỏ dở khi JVM thoát.
- **Chờ UncaughtExceptionHandler bắt lỗi của submit():** exception thường nằm trong Future và cần được đọc.
- **Đặt request ID vào thread name:** worker được tái sử dụng cho nhiều task và tên không còn ổn định.
- **Dựa vào InheritableThreadLocal để truyền context cho từng task:** pool worker chỉ kế thừa lúc tạo, không tự cập nhật mỗi lần chạy.
- **Không remove ThreadLocal:** worker sống lâu có thể giữ object hoặc context cũ.
- **Tăng priority để sửa quá tải:** priority không thay thế concurrency budget và backpressure.
- **Cấp pool size độc lập ở từng component:** tổng thread có thể vượt PID limit hoặc memory budget.
- **Không shutdown executor:** worker giữ thread, classloader, socket hoặc tài nguyên khác lâu hơn vòng đời component.

## 17. Checklist thiết kế ThreadFactory và thread ownership

- [ ] Mỗi executor quan trọng có ThreadFactory và prefix thể hiện component/role.
- [ ] Tên thread ngắn, ổn định, không chứa dữ liệu cá nhân hoặc request-specific ID.
- [ ] Factory tạo Thread mới, chưa start và gắn đúng Runnable.
- [ ] Sequence an toàn khi factory được gọi đồng thời.
- [ ] Daemon, context class loader và exception handler được chọn theo lifecycle.
- [ ] Task exception được quan sát cả với execute() và submit()/Future.
- [ ] Component owner giữ executor và chịu trách nhiệm shutdown.
- [ ] Executor có giới hạn worker, queue và rejection policy.
- [ ] Tổng thread budget gồm application, library, JVM và agent threads.
- [ ] CPU-bound và I/O-bound workload có concurrency budget riêng.
- [ ] ThreadLocal/context được clear hoặc restore sau mỗi task.
- [ ] Thread count, pool size, queue depth, task latency và rejection được theo dõi.
- [ ] Shutdown có deadline và xử lý interruption đúng cách.

## 18. Nguyên tắc áp dụng

- Dùng ThreadFactory để chuẩn hóa cách tạo và nhận diện worker thread.
- Dùng naming convention theo service, component, role và sequence.
- Tạo factory riêng cho pool cần phân biệt ownership.
- Xem tên thread là tín hiệu chẩn đoán; ownership thật nằm ở component lifecycle và executor reference.
- Dùng executor để giới hạn worker, queue và chính sách từ chối.
- Đặt exception handler cho lỗi thoát khỏi thread, đồng thời quan sát exception nằm trong Future.
- Chọn daemon và context class loader theo contract của công việc.
- Lập ngân sách tổng cho platform thread, stack/native memory và PID limit.
- Truyền context theo task boundary và dọn ThreadLocal trong finally.
- Theo dõi thread dump cùng pool metrics, CPU, queue và dependency latency.

ThreadFactory tạo nền tảng nhất quán để đặt tên và cấu hình platform thread. Khi mỗi pool có naming convention và owner rõ ràng, thread dump, log và metric trở nên dễ diễn giải hơn; kết hợp với giới hạn executor và lifecycle shutdown, ứng dụng có thể kiểm soát thread count, native resource và trách nhiệm của từng component trong runtime.
