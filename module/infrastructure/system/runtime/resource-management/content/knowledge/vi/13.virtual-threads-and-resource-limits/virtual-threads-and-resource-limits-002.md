# Phân biệt virtual thread, carrier thread và platform thread

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Java hiện đại có hai mô hình thread chính: **platform thread** gắn với thread của hệ điều hành và **virtual thread** do JVM quản lý, được lập lịch chạy trên platform thread. Platform thread đang thực thi một virtual thread được gọi là **carrier thread**.

Ba thuật ngữ này mô tả các vai trò khác nhau. Platform thread là loại thread gắn với OS thread. Carrier thread là một platform thread đang vận chuyển/thực thi virtual thread. Virtual thread là đối tượng `Thread` nhẹ hơn, có thể được mount lên một carrier khi chạy và unmount khi tạm dừng ở một số thao tác blocking được hỗ trợ. Một virtual thread không bị gắn cố định với một carrier trong suốt vòng đời.

Virtual thread giúp mô hình một task một thread trở nên khả thi cho workload nhiều I/O đồng thời. Nó không tạo thêm CPU core, không làm database có thêm connection và không loại bỏ giới hạn socket, file descriptor, heap hay downstream. Hiểu đúng quan hệ giữa ba loại thread là nền tảng để chọn mô hình thực thi và đặt ngân sách tài nguyên phù hợp.

## 1. Platform thread là gì?

**Platform thread** là Java thread được JVM triển khai bằng một thread của hệ điều hành. Khi tạo một platform thread, JVM yêu cầu OS tạo thread tương ứng; thread đó có stack native và được OS scheduler lập lịch trên CPU logic.

Ví dụ tạo platform thread:

```java
Thread worker = Thread.ofPlatform()
    .name("report-worker")
    .start(() -> generateReport());

worker.join();
```

Platform thread phù hợp với công việc cần chạy lâu, tương tác với native code hoặc cần kiểm soát số worker rõ ràng. Nó cũng là lựa chọn phổ biến cho pool xử lý CPU-bound task với số lượng worker gần năng lực CPU hiệu dụng.

### Đặc điểm của platform thread

- Mỗi platform thread thường tương ứng một OS thread.
- OS scheduler lập lịch trực tiếp thread native trên CPU.
- Stack native có chi phí bộ nhớ và tài nguyên hệ điều hành.
- Blocking I/O hoặc chờ lock thường giữ OS thread trong trạng thái chờ.
- Số thread thực tế bị giới hạn bởi bộ nhớ, OS limits, cấu hình stack và khả năng scheduler.
- Thread pool giúp tái sử dụng worker và giới hạn số thread đồng thời.

Khi một platform thread bị block, OS thread đó vẫn tồn tại và không thể chạy một task Java khác trong lúc chờ. Nếu ứng dụng có hàng chục nghìn tác vụ I/O cùng chờ, mô hình một platform thread cho mỗi tác vụ có thể tiêu thụ quá nhiều native thread và stack.

## 2. Virtual thread là gì?

**Virtual thread** là Java thread do JVM quản lý và lập lịch trên một nhóm platform thread. Virtual thread vẫn là một đối tượng `java.lang.Thread`, có stack trace, tên, trạng thái, interruption và ThreadLocal riêng. Điểm khác biệt là nó không cần một OS thread riêng trong toàn bộ vòng đời.

Ví dụ tạo virtual thread:

```java
Thread task = Thread.ofVirtual()
    .name("load-customer")
    .start(() -> loadCustomer());

task.join();
```

Hoặc dùng executor tạo một virtual thread cho mỗi task:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

try (ExecutorService executor =
         Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> loadCustomer());
    executor.submit(() -> loadOrders());
}
```

`newVirtualThreadPerTaskExecutor()` tạo virtual thread mới cho từng task được submit. Executor này không phải pool tái sử dụng một nhóm virtual thread cố định. Khi executor được đóng, nó ngừng nhận task mới và chờ các task đã submit hoàn tất theo semantics của `ExecutorService`.

Virtual thread được thiết kế cho task có thời gian chờ I/O hoặc synchronization đáng kể. Khi virtual thread thực hiện thao tác blocking mà JVM có thể park/unmount, carrier thread được trả lại scheduler để chạy virtual thread khác. Nhờ vậy, số virtual thread có thể lớn hơn nhiều so với số carrier.

## 3. Carrier thread là gì?

**Carrier thread** là platform thread mà scheduler dùng để chạy virtual thread tại một thời điểm. Carrier là một vai trò của platform thread, không phải một loại thread Java thứ ba độc lập.

Quan hệ cơ bản:

```text
Virtual thread A ── mount ──> Carrier platform thread 1
Virtual thread B ── mount ──> Carrier platform thread 2

Virtual thread A ── unmount khi park/block được hỗ trợ
Carrier 1          ── được scheduler dùng cho virtual thread C

Virtual thread A ── có thể được mount lại trên Carrier 2 hoặc carrier khác
```

Một carrier chỉ thực thi một virtual thread tại một thời điểm. Khi virtual thread unmount, carrier có thể nhận virtual thread khác. Khi virtual thread tiếp tục chạy, scheduler có thể mount nó lên carrier khác với carrier trước đó.

### Carrier không phải tên khác của virtual thread

- Virtual thread là đơn vị task/thread mà ứng dụng tạo và quản lý.
- Carrier là OS-backed platform thread dùng để thực thi virtual thread.
- Carrier có thể thực thi nhiều virtual thread khác nhau ở các thời điểm khác nhau.
- Virtual thread không sở hữu cố định một carrier.
- Một platform thread chạy code trực tiếp mà không có virtual thread đang mount vẫn là platform thread thông thường, không phải carrier tại thời điểm đó.

Trong code chạy bên trong virtual thread, `Thread.currentThread()` trả về virtual thread. Java không cung cấp API công khai, ổn định để ứng dụng lấy trực tiếp carrier thread đang chạy nó; không dựa vào internal API của JDK để suy luận carrier.

## 4. So sánh ba thuật ngữ

| Thuộc tính | Platform thread | Carrier thread | Virtual thread |
|---|---|---|---|
| Bản chất | Java thread gắn với OS thread | Platform thread đang chạy virtual thread | Java thread do JVM quản lý |
| Có OS thread riêng | Có | Có, vì carrier là platform thread | Không có OS thread riêng cố định |
| Ai lập lịch | OS scheduler | OS scheduler cho carrier; JVM scheduler chọn virtual thread | JVM scheduler chọn carrier để mount |
| Lifetime | Thường tồn tại qua nhiều task nếu là worker | Tồn tại theo scheduler/worker pool | Thường gắn với một task và kết thúc khi task xong |
| Blocking được hỗ trợ | OS thread thường bị block | Carrier được giải phóng khi virtual thread unmount thành công | Có thể park/unmount để nhường carrier |
| Stack | Stack native của OS thread | Stack native của platform carrier | Stack/chunk do JVM quản lý, có thể mở rộng theo nhu cầu |
| Số lượng phù hợp | Thường giới hạn theo tài nguyên | Nhỏ hơn nhiều so với virtual thread | Có thể rất lớn, nhưng vẫn bị giới hạn bởi memory và workload |
| Trường hợp dùng | Worker pool, CPU-bound, native integration | Hạ tầng scheduler; ứng dụng thường không quản lý trực tiếp | Nhiều task đồng thời, đặc biệt là blocking I/O |

Carrier thread luôn là platform thread. Nhưng không phải mọi platform thread đều là carrier; thread do ứng dụng tạo bằng `Thread.ofPlatform()` là platform thread thông thường.

## 5. Mount và unmount

Khi virtual thread bắt đầu thực thi, JVM scheduler mount nó lên một carrier. Code ứng dụng chạy trên carrier nhưng `Thread.currentThread()` vẫn đại diện virtual thread.

Khi virtual thread đến một điểm có thể park, ví dụ `Thread.sleep`, `LockSupport.park` hoặc một số thao tác blocking I/O được JDK hỗ trợ, JVM có thể lưu trạng thái thực thi của virtual thread và unmount nó khỏi carrier. Carrier trở lại scheduler và có thể chạy virtual thread khác.

Khi điều kiện chờ được đáp ứng, virtual thread được đưa về trạng thái runnable. Scheduler chọn một carrier để mount lại và tiếp tục từ điểm đã park.

### Ví dụ hai virtual thread cùng chờ I/O

```java
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

try (ExecutorService executor =
         Executors.newVirtualThreadPerTaskExecutor()) {
    Future<String> first = executor.submit(() -> callServiceA());
    Future<String> second = executor.submit(() -> callServiceB());

    String a = first.get();
    String b = second.get();
    combine(a, b);
}
```

Nếu các lời gọi dùng API blocking được hỗ trợ bởi virtual thread, mỗi virtual thread có thể unmount khi chờ I/O. Một số ít carrier có thể luân phiên thực thi nhiều virtual thread. Số virtual thread đang sống không đồng nghĩa với số OS thread đang chạy.

Không phải mọi lời gọi blocking đều chắc chắn unmount. Native/foreign call, một số vùng runtime và các tình huống pinning có thể giữ carrier. Cần kiểm tra hành vi theo JDK và API thực tế.

## 6. Scheduler của virtual thread

JVM có scheduler dùng để phân phối virtual thread runnable lên carrier platform thread. Trong HotSpot, scheduler mặc định được triển khai dựa trên một work-stealing `ForkJoinPool` nội bộ. Đây là hạ tầng của runtime, không phải `ForkJoinPool.commonPool()` mà ứng dụng thường dùng trực tiếp.

Một số system property liên quan HotSpot gồm:

- `jdk.virtualThreadScheduler.parallelism`: mức parallelism mục tiêu của scheduler.
- `jdk.virtualThreadScheduler.maxPoolSize`: giới hạn số carrier platform thread mà scheduler có thể dùng trong một số điều kiện.

Giá trị mặc định và hành vi chi tiết phụ thuộc JDK/vendor. Không nên chỉnh các property này chỉ dựa trên số virtual thread. Trước tiên cần đo CPU, thời gian chờ, pinning, throughput và tài nguyên downstream.

### Carrier count không phải virtual thread count

Một service có thể có 20.000 virtual thread đang sống nhưng chỉ vài chục carrier platform thread. Một phần lớn virtual thread có thể đang park chờ I/O, semaphore hoặc timer. Ngược lại, nếu nhiều virtual thread runnable và CPU-bound, chúng cạnh tranh trên số carrier hữu hạn.

Scheduler không tạo thêm CPU core. Tăng parallelism có thể tăng số thread native và mức cạnh tranh với quota/container; nếu CPU đã bão hòa, tăng carrier có thể làm context switch và memory tăng mà throughput không cải thiện.

## 7. Blocking I/O và lợi ích của virtual thread

Mô hình thread-per-request bằng platform thread thường bị giới hạn khi mỗi request dành phần lớn thời gian chờ database, HTTP hoặc socket. Virtual thread cho phép giữ mô hình code tuần tự, dễ đọc, trong khi JVM có thể unmount thread ở các điểm blocking được hỗ trợ.

Ví dụ xử lý một request theo cách tuần tự:

```java
public OrderView getOrder(long id) throws Exception {
    Customer customer = customerClient.loadCustomer(id);
    List<OrderLine> lines = orderRepository.loadLines(id);
    Inventory inventory = inventoryClient.check(lines);
    return assemble(customer, lines, inventory);
}
```

Nếu mỗi lời gọi chờ I/O, virtual thread có thể park thay vì chiếm một carrier suốt thời gian chờ. Code vẫn giữ cấu trúc tuần tự và exception flow thông thường.

### Không phải mọi I/O đều giống nhau

- Các API socket/networking của JDK đã được tích hợp với virtual thread có thể unmount khi blocking.
- Một số thao tác file system hoặc native library có thể dùng cơ chế khác, không nhất thiết unmount carrier theo cùng cách.
- JDBC driver có thể block trong native hoặc code synchronized; hành vi phụ thuộc driver/JDK.
- Thư viện cũ có thể giả định thread cố định hoặc dùng ThreadLocal theo cách không phù hợp với virtual thread.

Hãy benchmark với driver, client và JDK thực tế. Không suy ra rằng mọi method có tên `read`, `execute` hoặc `connect` đều giải phóng carrier.

## 8. CPU-bound task và giới hạn song song

Virtual thread không làm tác vụ CPU-bound chạy nhanh hơn chỉ vì có nhiều thread. Một phép tính nặng không có điểm blocking sẽ tiếp tục chiếm carrier trong lúc thực thi. Nếu tạo hàng chục nghìn virtual thread để tính toán song song, phần lớn sẽ chờ scheduler, trong khi tổng năng lực CPU vẫn bị giới hạn bởi số CPU hiệu dụng.

Với CPU-bound workload:

- Dùng số worker platform thread hữu hạn, thường bắt đầu gần số CPU hiệu dụng rồi benchmark.
- Chia task đủ lớn để amortize scheduling overhead.
- Tránh tạo hàng triệu task CPU-bound cùng lúc.
- Theo dõi CPU quota/throttling, run queue, GC và throughput.

Ví dụ dùng platform executor cho CPU-bound work:

```java
int workers = Runtime.getRuntime().availableProcessors();
ExecutorService cpuExecutor = Executors.newFixedThreadPool(workers);
```

Đây là điểm khởi đầu, không phải công thức tối ưu. Container quota, CPU affinity, GC/JIT và workload nền có thể làm số worker phù hợp khác đi. Nếu workload chủ yếu I/O-bound, virtual thread có thể đơn giản hóa concurrency; nếu chủ yếu CPU-bound, cần giới hạn parallelism theo CPU.

## 9. Pinning: khi virtual thread giữ carrier

**Pinning** xảy ra khi virtual thread không thể unmount khỏi carrier tại một điểm blocking, khiến carrier vẫn bị chiếm trong thời gian virtual thread chờ. Pinning làm giảm khả năng scheduler tái sử dụng carrier.

Các trường hợp cần chú ý phụ thuộc JDK:

- Trên JDK 21–23, blocking trong `synchronized` có thể pin virtual thread trong một số tình huống vì virtual thread không thể unmount khỏi monitor đang giữ.
- Từ JDK 24, JEP 491 thay đổi triển khai monitor để virtual thread có thể unmount trong phần lớn trường hợp dùng `synchronized`; vì vậy lời khuyên cũ tránh mọi synchronized chỉ vì virtual thread không còn chính xác cho JDK mới.
- Native method hoặc foreign function call có thể pin carrier khi virtual thread block bên trong lời gọi đó.
- Một số tình huống runtime/JDK cụ thể vẫn có thể làm carrier bị giữ; cần xem JFR và tài liệu phiên bản đang chạy.

Không nên tự động thay mọi `synchronized` bằng `ReentrantLock`. Lock thay thế có chi phí, semantics và rủi ro riêng. Chỉ thay đổi khi profiling xác nhận pinning hoặc lock contention thực sự gây vấn đề và cần cân nhắc JDK version.

### Phát hiện pinning

JFR có thể ghi event `jdk.VirtualThreadPinned` trên JDK hỗ trợ. Trên một số phiên bản JDK cũ, tùy chọn chẩn đoán `-Djdk.tracePinnedThreads=full` có thể giúp in stack khi pinning; tính khả dụng và trạng thái của tùy chọn phụ thuộc phiên bản. Ưu tiên JFR và công cụ được JDK hiện tại hỗ trợ.

Khi thấy pinning, xác định stack trace, thời gian pin, API blocking và tần suất. Một sự kiện pinning ngắn, hiếm không nhất thiết là vấn đề; nhiều carrier bị giữ lâu có thể làm scheduler thiếu năng lực phục vụ virtual thread runnable.

## 10. ThreadLocal trong virtual thread

Virtual thread có `ThreadLocal` riêng giống platform thread. Khi code chạy bên trong virtual thread gọi `Thread.currentThread()`, nó nhận virtual thread và thao tác ThreadLocal trên thread đó. ThreadLocal của carrier không tự động trở thành ThreadLocal của virtual thread.

Điều này giúp code hiện hữu dựa trên ThreadLocal tiếp tục hoạt động theo từng virtual thread, nhưng có một đánh đổi: nếu tạo hàng trăm nghìn virtual thread và mỗi thread giữ một context object lớn, tổng heap có thể tăng đáng kể.

Ví dụ:

```java
private static final ThreadLocal<RequestContext> CONTEXT =
    new ThreadLocal<>();

void handle(Request request) {
    try {
        CONTEXT.set(RequestContext.from(request));
        process(request);
    } finally {
        CONTEXT.remove();
    }
}
```

Với virtual thread dùng một lần cho một task, ThreadLocal value thường hết đường giữ khi thread/task kết thúc và không còn reference. Tuy nhiên, nếu task lưu context vào static collection, callback hoặc object khác, dữ liệu vẫn có thể sống lâu. Không nên đặt connection, transaction hoặc buffer native vào ThreadLocal với kỳ vọng virtual thread sẽ tự giải quyết lifecycle.

### ThreadLocal không phải giới hạn tài nguyên

Không dùng ThreadLocal để cấp một database connection cho mỗi virtual thread nếu số virtual thread có thể lớn hơn nhiều số connection. Connection là tài nguyên hữu hạn và cần pool/semaphore/bulkhead riêng. Hãy giữ ThreadLocal cho metadata nhỏ, scope rõ và cleanup xác định.

## 11. Thread count, stack và memory footprint

Platform thread thường có stack native gắn với OS thread. Virtual thread dùng stack được JVM quản lý dưới dạng các chunk có thể phát triển theo nhu cầu; các chunk này được quản lý cùng heap và có thể thu hồi khi virtual thread không còn cần. Vì vậy, virtual thread không cần reserve một native stack lớn cố định giống mỗi platform thread.

Tuy nhiên, virtual thread không miễn phí. Mỗi virtual thread đang sống có thể giữ:

- Object `Thread` và trạng thái scheduler.
- Stack chunk và local variable đang sống.
- ThreadLocal/InheritableThreadLocal values.
- Task closure, request context, payload và future.
- Tài nguyên được mượn như buffer, transaction hoặc handle.

Một triệu virtual thread đang park có thể vẫn giữ một triệu task context và stack state. Nếu mỗi task giữ 64 KiB dữ liệu, riêng phần dữ liệu đó đã xấp xỉ 61 GiB. Virtual thread giảm chi phí OS thread/stack nhưng không loại bỏ ngân sách heap và working set.

### Không so sánh thread count một cách trực tiếp

Dashboard có thể hiển thị số platform thread và virtual thread theo cách khác nhau. Một JVM có ít carrier nhưng nhiều virtual thread là bình thường. Cần đo:

- Số virtual thread đang sống và số đang runnable/parked nếu công cụ cung cấp.
- Số carrier/platform thread và mức sử dụng CPU.
- Heap/stack chunk, ThreadLocal context và task queue.
- Số tác vụ in-flight và kích thước payload.
- Thời gian chờ và số task bị block ở dependency.

## 12. Virtual thread không thay thế resource pool

Virtual thread làm rẻ hơn việc biểu diễn một tác vụ đang chờ, nhưng các tài nguyên bên ngoài vẫn hữu hạn:

| Tài nguyên | Vì sao vẫn cần giới hạn |
|---|---|
| Database connections | Database và connection pool chỉ hỗ trợ số kết nối hữu hạn |
| HTTP connections / downstream concurrency | Dịch vụ đích có rate limit, socket và capacity hữu hạn |
| File descriptors | OS đặt giới hạn số file/socket handle |
| Native buffer / direct memory | Bộ nhớ off-heap và pool có ngân sách riêng |
| CPU | Số CPU hiệu dụng và quota container không tăng theo số virtual thread |
| Heap | Task, stack chunk, context và payload vẫn chiếm heap |
| Rate limit | API ngoài có giới hạn request/second hoặc concurrent request |
| Lock và transaction | Contention và thời gian giữ lock/transaction vẫn có thể làm nghẽn |

Không cần tạo pool virtual thread để giới hạn số virtual thread; hãy tạo virtual thread theo task và giới hạn tài nguyên cụ thể bằng semaphore, connection pool, rate limiter hoặc admission control.

## 13. Giới hạn concurrency bằng semaphore

Ví dụ một service có thể tạo nhiều virtual thread nhưng chỉ cho phép tối đa 20 tác vụ truy cập database cùng lúc:

```java
import java.util.concurrent.Semaphore;

private final Semaphore databasePermits = new Semaphore(20);

public Result loadWithDatabaseLimit() throws InterruptedException {
    databasePermits.acquire();
    try {
        return repository.load();
    } finally {
        databasePermits.release();
    }
}
```

Semaphore giới hạn số tác vụ đang ở trong vùng truy cập database. Nó không tự giới hạn số virtual thread đang chờ lấy permit. Nếu producer tạo vô hạn virtual thread, hàng triệu thread có thể park trên semaphore và vẫn giữ task/context trong heap.

### Giới hạn admission trước khi tạo task

Nếu cần giới hạn tổng số task đang chạy và chờ, đặt admission control trước khi tạo virtual thread hoặc submit task. Có thể dùng semaphore có timeout ở tầng nhận request, bounded queue hoặc rate limiter. Hãy phân biệt:

- **Resource concurrency limit:** giới hạn số tác vụ đồng thời sử dụng một dependency.
- **Task admission limit:** giới hạn tổng số task được chấp nhận và còn sống.
- **Rate limit:** giới hạn số task/request được nhận trong một đơn vị thời gian.

Ba giới hạn này giải quyết các vấn đề khác nhau và có thể cần phối hợp.

Ví dụ admission control đơn giản:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Semaphore;

public final class VirtualTaskSubmitter {
    private final Semaphore inFlight;
    private final ExecutorService executor;

    public VirtualTaskSubmitter(ExecutorService executor, int maxInFlight) {
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException("maxInFlight must be positive");
        }
        this.executor = executor;
        this.inFlight = new Semaphore(maxInFlight);
    }

    public boolean trySubmit(Runnable action) {
        if (!inFlight.tryAcquire()) {
            return false;
        }
        try {
            executor.execute(() -> {
                try {
                    action.run();
                } finally {
                    inFlight.release();
                }
            });
            return true;
        } catch (RuntimeException rejected) {
            inFlight.release();
            throw rejected;
        }
    }
}
```

Ví dụ này giả định executor từ chối task trước khi wrapper bắt đầu chạy và không có cơ chế cancellation task đang chờ. Nếu thêm cancellation hoặc shutdown trả task chưa chạy, cần wrapper có trạng thái để permit được trả đúng một lần kể cả khi `run()` chưa bắt đầu. Trong hệ thống web, `trySubmit` có thể trả overload để caller phản hồi 429/503 thay vì tạo thêm virtual thread.

## 14. Không pool virtual thread, nhưng vẫn giới hạn công việc

Virtual thread được thiết kế theo mô hình tạo một thread cho mỗi task; tái sử dụng một pool virtual thread cố định thường không đem lại lợi ích tương tự pool platform thread. Chi phí tạo virtual thread thấp, và việc tái sử dụng có thể làm context/thread-local state khó quản lý hơn.

Tuy nhiên, “không pool virtual thread” không có nghĩa “submit task không giới hạn”. Cần giới hạn số task được nhận, kích thước payload, concurrency trên dependency và thời gian chờ. Nếu task có thể tích tụ, dùng admission control hoặc queue có capacity hữu hạn ở tầng phù hợp.

### Mẫu kiến trúc thường dùng

- I/O-bound request: virtual thread cho từng request/task.
- CPU-bound computation: bounded platform-thread executor.
- Database: connection pool và/hoặc semaphore giới hạn concurrent query.
- HTTP downstream: connection pool, concurrency limit và rate limit.
- Task cần durability: message broker với retention/quota và consumer rate được kiểm soát.
- Request overload: admission control, deadline và phản hồi từ chối rõ ràng.

## 15. Interruption, cancellation và timeout

Virtual thread hỗ trợ interruption như các thread Java khác. Khi task bị cancel, `Future.cancel(true)` có thể gửi interrupt tới thread thực thi. Tác vụ cần tôn trọng interrupt và dùng API I/O có semantics hủy phù hợp.

Timeout của caller không tự động dừng công việc. Ví dụ `future.get(2, SECONDS)` có thể ném `TimeoutException` khi hết thời gian chờ, nhưng task vẫn chạy nếu caller không cancel và task không kiểm tra interrupt.

Khi dùng virtual thread cho nhiều I/O:

- Đặt deadline tổng cho request và timeout riêng cho từng dependency.
- Propagate cancellation khi request bị client ngắt hoặc hết deadline.
- Dùng `finally` để release semaphore, connection, buffer và context.
- Không giữ native resource sau khi task đã timeout nếu operation thực tế vẫn chạy.
- Theo dõi task bị cancel nhưng vẫn tiếp tục chạy hoặc chờ dependency.

## 16. Quan sát virtual thread và carrier

Các công cụ chỉ quan sát platform thread có thể không phản ánh đầy đủ virtual thread. `ThreadMXBean` truyền thống không hỗ trợ giám sát/quản lý virtual thread; không dùng thread count từ API này làm tổng số virtual thread đang sống.

### Thread dump

JDK hiện đại có thể tạo thread dump hỗ trợ virtual thread bằng `jcmd`:

```bash
jcmd <PID> Thread.dump_to_file -format=json threads.json
```

Định dạng và khả năng dump phụ thuộc phiên bản JDK. Thread dump giúp xem virtual thread đang chạy, park hoặc chờ ở đâu; với số lượng rất lớn, file dump có thể lớn và tốn thời gian.

### Java Flight Recorder

JFR trên JDK hỗ trợ virtual thread có thể ghi các event như:

- `jdk.VirtualThreadStart` và `jdk.VirtualThreadEnd`.
- `jdk.VirtualThreadPinned`.
- `jdk.VirtualThreadSubmitFailed`.
- Các event thread park, socket I/O, monitor và execution sample liên quan.

Tên event, cấu hình mặc định và trường dữ liệu phụ thuộc phiên bản JDK. Dùng JFR để xem lifecycle, pinning và thời gian chờ, sau đó đối chiếu với CPU, queue, dependency latency và heap.

Ví dụ ghi JFR trong một khoảng thời gian:

```bash
jcmd <PID> JFR.start name=virtual-thread-profile settings=profile duration=120s filename=virtual-threads.jfr
```

### Metric nên theo dõi

| Nhóm | Metric | Mục đích |
|---|---|---|
| Virtual thread | Started, live, terminated, failed submit | Xem tốc độ tạo, số lượng đang sống và lỗi scheduler |
| Carrier/platform | Carrier count, active/runnable, CPU usage | Xem scheduler có đủ carrier và CPU không |
| Pinning | Số event và duration `VirtualThreadPinned` | Phát hiện carrier bị giữ trong lúc blocking |
| I/O | Database/HTTP latency, connection wait, socket wait | Xác định thời gian virtual thread park ở dependency |
| Admission | In-flight task, rejected, semaphore wait, queue age | Phát hiện tạo quá nhiều task hoặc chờ resource |
| Memory | Heap live set, stack chunk, ThreadLocal/context size, RSS | Phát hiện context/payload giữ quá nhiều bộ nhớ |
| CPU | CPU usage, quota, throttling, run queue | Phân biệt I/O wait với CPU saturation |

## 17. Các hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
|---|---|
| Virtual thread là OS thread | Virtual thread do JVM quản lý và chạy trên carrier platform thread |
| Carrier thread là một loại thread độc lập | Carrier là platform thread trong vai trò chạy virtual thread |
| Một virtual thread luôn chạy trên cùng carrier | Virtual thread có thể unmount và mount lại trên carrier khác |
| Tạo nhiều virtual thread làm CPU mạnh hơn | CPU song song vẫn bị giới hạn bởi CPU core/quota và carrier scheduler |
| Virtual thread không tốn bộ nhớ | Thread object, stack chunk, ThreadLocal, task và payload vẫn chiếm heap |
| Virtual thread loại bỏ connection pool | Database/socket/downstream vẫn có capacity hữu hạn |
| `ThreadLocal` thuộc carrier | ThreadLocal được truy cập qua `Thread.currentThread()`, trong code virtual thread đó là virtual thread |
| Mọi blocking call đều unmount | Native/foreign call và một số tình huống pinning có thể giữ carrier |
| Phải tránh toàn bộ `synchronized` | Hành vi pinning phụ thuộc JDK; JDK 24 cải thiện đáng kể monitor pinning |
| Dùng virtual thread thì không cần backpressure | Admission control và resource limit vẫn cần thiết |

## 18. Ví dụ tổng hợp: service gọi nhiều dependency

Một API cần lấy hồ sơ khách hàng, đơn hàng và tồn kho từ ba dịch vụ. Mỗi request có thể chờ I/O phần lớn thời gian. Virtual thread cho phép viết luồng xử lý tuần tự dễ đọc hoặc chạy các lời gọi độc lập đồng thời mà không cần một platform thread riêng cho mỗi request.

Thiết kế cần các giới hạn riêng:

1. Virtual thread cho mỗi request hoặc task, với admission limit tổng để tránh tạo task vô hạn.
2. Semaphore hoặc connection pool giới hạn số truy vấn database đồng thời.
3. HTTP client có connection pool và concurrency limit phù hợp capacity của dịch vụ đích.
4. Deadline tổng và timeout riêng cho từng dependency.
5. Cancellation và cleanup khi client disconnect hoặc request hết hạn.
6. CPU-bound transformation chạy trên executor có số platform worker giới hạn.
7. Theo dõi virtual thread live count, carrier utilization, pinning, queue wait, dependency latency, heap và CPU throttling.

Nếu service nhận 10.000 request đồng thời nhưng database chỉ cho phép 50 query đồng thời, 9.950 tác vụ còn lại có thể chờ permit. Điều đó có thể hợp lệ trong một thời gian ngắn, nhưng nếu request đến liên tục và không có admission limit, số virtual thread parked và context được giữ vẫn tăng. Giới hạn database concurrency bảo vệ database; giới hạn admission bảo vệ heap, latency và toàn bộ service.

## 19. Quy trình chọn và kiểm chứng mô hình thread

1. **Phân loại workload:** CPU-bound, I/O-bound hay hỗn hợp; đo thời gian CPU và thời gian chờ.
2. **Xác định JDK:** phiên bản hỗ trợ virtual thread, hành vi pinning và API thư viện/driver.
3. **Chọn đơn vị thực thi:** platform pool cho CPU-bound; virtual thread per task cho nhiều tác vụ blocking phù hợp.
4. **Đặt resource budget:** CPU, heap, task admission, database connection, HTTP concurrency, file descriptor và native buffer.
5. **Đặt deadline/cancellation:** tránh task sống lâu hơn request và giữ resource sau timeout.
6. **Kiểm tra context:** ThreadLocal, TCCL, MDC và transaction propagation có đúng theo task không.
7. **Đo scheduler:** carrier count/utilization, virtual thread live/parked, pinning và JFR events.
8. **Load test:** tăng concurrency theo nấc, kiểm tra throughput, p95/p99, CPU, heap, connection wait và downstream latency.
9. **Stress/soak test:** kiểm tra backlog, task cancellation, shutdown, burst và workload kéo dài.
10. **Điều chỉnh theo bằng chứng:** thay đổi admission limit, dependency concurrency hoặc carrier settings khi metric chỉ ra nút thắt cụ thể.

Không chọn số virtual thread tối đa chỉ từ số CPU core. Hãy xác định tài nguyên thực sự giới hạn hệ thống và đặt ngưỡng tại tầng đó.

## 20. Những điểm cần ghi nhớ

- Platform thread là Java thread gắn với OS thread; carrier thread là platform thread đang thực thi virtual thread.
- Virtual thread là Java thread do JVM quản lý, không có OS thread riêng cố định trong suốt lifetime.
- JVM mount virtual thread lên carrier để chạy và có thể unmount khi thread park ở thao tác blocking được hỗ trợ.
- Một virtual thread có thể tiếp tục trên carrier khác; carrier không phải định danh cố định của virtual thread.
- Virtual thread đặc biệt hữu ích cho I/O-bound concurrency; CPU-bound task vẫn cần parallelism hữu hạn theo CPU.
- Pinning có thể giữ carrier; hành vi `synchronized` thay đổi đáng kể từ JDK 24, còn native/foreign call vẫn cần được xem xét.
- ThreadLocal thuộc virtual thread đang chạy, nhưng hàng triệu context lớn vẫn có thể làm heap tăng.
- Virtual thread không thay thế connection pool, semaphore, rate limit, deadline, admission control hoặc backpressure.
- ThreadMXBean truyền thống không phản ánh đầy đủ virtual thread; dùng thread dump/JFR và metric runtime phù hợp với JDK.
- Ngân sách phải bao gồm task count, stack chunk, context, CPU, carrier, connection, socket, file descriptor và memory.

Phân biệt virtual thread, carrier thread và platform thread giúp lựa chọn đúng mô hình thực thi. Virtual thread giảm chi phí duy trì nhiều tác vụ đang chờ, carrier cung cấp năng lực thực thi thực tế, còn platform thread vẫn là đơn vị OS-backed quan trọng cho CPU và native integration. Hệ thống chỉ đạt hiệu quả khi kết hợp mô hình thread với giới hạn tài nguyên, admission control và quan sát vận hành.
