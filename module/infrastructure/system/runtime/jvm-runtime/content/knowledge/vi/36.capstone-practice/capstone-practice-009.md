# So sánh luồng nền tảng với luồng ảo dưới giới hạn tài nguyên

Platform thread và virtual thread đều là Java thread mà ứng dụng có thể dùng để thực thi task, nhưng chúng có mô hình quản lý tài nguyên khác nhau. Platform thread thường gắn với một OS thread trong phần lớn vòng đời; virtual thread là thread do JVM quản lý và có thể được mount lên một platform thread (carrier) khi chạy, rồi unmount khi thực hiện một số thao tác blocking được JVM hỗ trợ.

Virtual thread giúp mô hình thread-per-task mở rộng tốt cho workload có nhiều thao tác chờ như socket, database hoặc file I/O. Tuy nhiên, virtual thread không làm CPU có thêm core, không tự tăng số connection của database và không loại bỏ giới hạn file descriptor, memory hay rate limit của downstream. Nếu ứng dụng tạo hàng nghìn task nhưng tất cả cùng chờ một connection pool 50 connection, giới hạn thật vẫn là 50 connection.

Bài thực hành này so sánh platform thread với virtual thread trong cùng workload, sau đó đặt các giới hạn tài nguyên ở đúng ranh giới: giới hạn số request đang được nhận, giới hạn số thao tác tới dependency, timeout, backpressure và đo lường. Bạn sẽ quan sát scheduler/carrier, blocking, pinning theo phiên bản JDK, heap/native memory và latency khi tải tăng.

## 1. Platform thread và virtual thread khác nhau ở đâu?

### 1.1. Platform thread

Platform thread là Java thread được JVM ánh xạ tới một native/OS thread. OS scheduler quyết định thread nào được chạy trên CPU. Mỗi thread thường cần native stack và các tài nguyên hệ điều hành tương ứng.

Đặc điểm:

- Số lượng thực tế chịu ảnh hưởng bởi OS, native memory, stack size và khả năng scheduler.
- Một thread bị block ở I/O hoặc monitor thường vẫn chiếm OS thread trong lúc chờ.
- Thread pool giúp tái sử dụng số lượng thread hữu hạn.
- Phù hợp với nhiều workload CPU-bound, worker pool có giới hạn và thư viện native/thread-affinity.

### 1.2. Virtual thread

Virtual thread là Java thread nhẹ do JVM quản lý. Nó không gắn cố định với một OS thread. Khi chạy Java code, virtual thread được mount lên một platform thread gọi là **carrier thread**. Khi thực hiện một số thao tác blocking được JVM hỗ trợ, virtual thread có thể unmount khỏi carrier để carrier chạy virtual thread khác.

~~~mermaid
flowchart TD
    V1["Virtual thread A"] --> M["JVM scheduler"]
    V2["Virtual thread B"] --> M
    V3["Virtual thread C"] --> M
    M --> C1["Carrier platform thread 1"]
    M --> C2["Carrier platform thread 2"]
    C1 --> CPU1["CPU core / OS scheduler"]
    C2 --> CPU2["CPU core / OS scheduler"]
    V1 -. "blocking được hỗ trợ: unmount" .-> M
~~~

Sơ đồ khái quát việc nhiều virtual thread được multiplex trên một nhóm carrier. Một virtual thread không sở hữu carrier cố định; carrier có thể chạy nhiều virtual thread khác nhau theo thời gian.

Đặc điểm:

- Có thể tạo số lượng virtual thread lớn hơn nhiều so với số platform thread trong nhiều workload I/O-bound.
- Khi virtual thread unmount, carrier có thể chạy virtual thread khác trong lúc tác vụ trước chờ.
- Stack và trạng thái virtual thread được JVM quản lý, phần lớn lưu trong heap dưới dạng stack chunks khi cần; nó không cần một native stack riêng có kích thước cố định như platform thread.
- Virtual thread vẫn tiêu thụ memory, CPU, object state và tài nguyên của tác vụ.

Virtual thread được chuẩn hóa trong JDK 21 (JEP 444). Hãy kiểm tra JDK tối thiểu của ứng dụng trước khi dùng API này.

### 1.3. So sánh nhanh

| Tiêu chí | Platform thread | Virtual thread |
|---|---|---|
| Quản lý | JVM + OS thread | JVM scheduler, mount lên carrier |
| Quan hệ với OS thread | Thường 1:1 trong vòng đời | Nhiều virtual thread chia sẻ carrier |
| Chi phí tạo | Cao hơn tương đối | Thấp hơn đáng kể trong workload phù hợp |
| Blocking I/O | Thường giữ OS thread | Nhiều API blocking của JDK có thể unmount |
| CPU-bound | Chạy trên OS thread | Cũng chạy trên carrier; không tăng số core |
| Số lượng lớn | Bị giới hạn sớm hơn bởi OS/native memory | Có thể scale số lượng lớn hơn, nhưng vẫn bị giới hạn bởi heap và dependency |
| Thread pool | Thường dùng pool để tái sử dụng | Thường dùng một virtual thread cho mỗi task |
| Giới hạn DB/API | Pool và admission control | Vẫn phải giới hạn rõ bằng pool/semaphore/rate limiter |

## 2. Virtual thread không phải thread pool mới

Một nguyên tắc quan trọng là không cần pool virtual thread để tái sử dụng. Virtual thread được thiết kế theo mô hình tạo một thread cho mỗi task rồi kết thúc thread đó khi task hoàn tất.

Tạo executor:

~~~java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    executor.submit(() -> handleRequest());
}
~~~

Mỗi task được submit sẽ chạy trên một virtual thread riêng. Executor này không phải fixed-size pool và không tự giới hạn số task đồng thời.

Đối với platform thread, fixed pool thường là lựa chọn quen thuộc:

~~~java
try (var executor = Executors.newFixedThreadPool(100)) {
    executor.submit(() -> handleRequest());
}
~~~

Nếu dùng virtual thread nhưng vẫn tạo pool nhỏ chỉ để tái sử dụng thread, bạn có thể làm mất lợi ích của mô hình thread-per-task và tạo hàng đợi chờ không cần thiết. Hãy giới hạn **tài nguyên cần bảo vệ** thay vì giới hạn số virtual thread bằng một pool tùy tiện.

## 3. Scheduler, carrier và khả năng mở rộng

HotSpot dùng scheduler để phân phối virtual thread lên carrier platform threads. Scheduler mặc định được triển khai dựa trên ForkJoinPool với parallelism thường liên quan đến số processor khả dụng.

Một số thuộc tính có thể ảnh hưởng scheduler trên HotSpot, ví dụ:

- `jdk.virtualThreadScheduler.parallelism`
- `jdk.virtualThreadScheduler.maxPoolSize`

Đây là thuộc tính triển khai HotSpot và có thể thay đổi theo JDK. Không nên chỉnh chúng để biến virtual thread thành một pool giới hạn concurrency của business. Trước tiên hãy đo carrier utilization, CPU và loại blocking thực tế.

### 3.1. Khi virtual thread blocking

Với thao tác blocking được JVM hỗ trợ, virtual thread có thể unmount:

1. Virtual thread gọi một API blocking như một số socket I/O hoặc `Thread.sleep()`.
2. JVM lưu trạng thái cần thiết của virtual thread.
3. Virtual thread unmount khỏi carrier.
4. Carrier được trả về scheduler để chạy virtual thread khác.
5. Khi thao tác hoàn tất, virtual thread đủ điều kiện được mount lại và tiếp tục.

Điều này giúp một số workload có hàng nghìn tác vụ đang chờ vẫn dùng số carrier nhỏ hơn nhiều.

### 3.2. Khi virtual thread không blocking

Nếu virtual thread thực hiện tính toán liên tục, nó vẫn chiếm carrier trong lúc chạy. Virtual thread không làm phép tính song song hơn số CPU core khả dụng.

Ví dụ workload CPU-bound:

~~~java
long result = 0;
for (long i = 0; i < 1_000_000_000L; i++) {
    result += i * 31;
}
~~~

Chạy hàng nghìn bản sao phép tính này bằng virtual thread không tạo thêm CPU capacity. Nó có thể làm scheduler phải quản lý nhiều task hơn trong khi tổng throughput vẫn bị giới hạn bởi CPU.

Với CPU-bound tasks, fixed platform-thread pool có kích thước được đo theo số CPU khả dụng thường là baseline phù hợp. Với I/O-bound tasks, virtual thread có thể giúp tăng concurrency mà không cần tạo một OS thread cho mỗi request.

## 4. Blocking, pinning và phiên bản JDK

Không phải mọi blocking operation đều cho phép virtual thread unmount. Khi virtual thread không thể unmount trong lúc cần chờ, carrier bị giữ lại; hiện tượng này gọi là **pinning**.

### 4.1. JDK 21 đến JDK 23

Trên các phiên bản HotSpot trước JDK 24, hai trường hợp phổ biến có thể pin virtual thread:

- Virtual thread blocking khi đang thực thi trong một `synchronized` method hoặc block và giữ monitor.
- Virtual thread đang ở native method hoặc một số native/foreign call.

Nếu nhiều virtual thread cùng pin carrier trong thời gian dài, scheduler có thể thiếu carrier để chạy các virtual thread khác. Điều này làm mất một phần lợi ích mở rộng của virtual thread.

### 4.2. JDK 24 trở lên

JEP 491 trong JDK 24 thay đổi cách monitor được quản lý để virtual thread có thể unmount khi blocking bên trong `synchronized` method/block trong các trường hợp trước đây bị pin. Điều này loại bỏ phần lớn trường hợp pinning do intrinsic monitor.

Native method và foreign function vẫn có thể pin virtual thread vì JVM không thể luôn tách trạng thái thực thi native khỏi carrier. Các chi tiết khác còn phụ thuộc JDK và implementation.

Vì vậy, khi đọc cảnh báo pinning, luôn ghi rõ JDK vendor/version. Không áp dụng kết luận từ JDK 21–23 cho JDK 24+ mà không kiểm tra.

### 4.3. Cách giảm pinning

- Ưu tiên nâng lên JDK có hỗ trợ phù hợp nếu ứng dụng và dependency cho phép.
- Trên JDK 21–23, tránh giữ monitor trong lúc gọi thao tác blocking dài.
- Rút ngắn synchronized critical section.
- Tránh gọi native/foreign code blocking từ virtual thread nếu có lựa chọn khác.
- Kiểm tra thư viện bên thứ ba có giữ monitor trong lúc I/O không.
- Dùng JFR để xác định pinning có thật sự đáng kể hay không.

Không thay mọi `synchronized` bằng `ReentrantLock` theo phản xạ. Với JDK 24+, monitor pinning đã được cải thiện; việc đổi lock phải dựa trên semantics, contention và yêu cầu timeout/interruptibility.

## 5. Giới hạn tài nguyên vẫn tồn tại

Virtual thread giảm chi phí của thread chờ, nhưng không làm biến mất tài nguyên mà task đang dùng.

| Tài nguyên | Giới hạn thực tế | Cách bảo vệ |
|---|---|---|
| Database connections | Connection pool size, DB capacity | Pool, semaphore, timeout |
| HTTP connections | Connection pool, remote capacity | Connection limits, per-host limits |
| File descriptors | OS process limit | Connection/file lifecycle, admission control |
| Memory per request | Heap, buffers, payload, context | Request size limit, bounded in-flight work |
| Downstream rate | API quota, service capacity | Rate limiter, retry budget |
| CPU | Core count, container quota | CPU pool, admission control, load shedding |
| Native memory | Direct buffers, TLS, native library | Pool sizing, metrics, process memory budget |
| Queue | Heap và latency budget | Bounded queue, backpressure |

Một ứng dụng có thể tạo 100.000 virtual thread nhưng không thể mở 100.000 connection tới database nếu pool chỉ có 100 connection và DB chỉ chịu được mức tải thấp hơn.

## 6. Phân biệt concurrency với parallelism

- **Concurrency:** nhiều task có thể cùng tiến triển trong một khoảng thời gian, có thể luân phiên chờ và chạy.
- **Parallelism:** nhiều task thực sự chạy đồng thời trên nhiều CPU core.

Virtual thread làm mô hình concurrency cho I/O-bound work dễ mở rộng hơn. Nó không làm tăng parallelism của CPU-bound code.

Ví dụ:

- 10.000 request chờ response từ remote service: virtual thread có thể giúp mỗi request có luồng thực thi riêng mà không cần 10.000 OS threads.
- 10.000 request thực hiện hash CPU-intensive: số core và CPU quota vẫn là giới hạn chính.

Không dùng số virtual thread đang sống như thước đo trực tiếp của throughput. Hãy đo active work, queue, wait time, CPU và dependency utilization.

## 7. Giới hạn concurrency ở đúng ranh giới

Cần phân biệt ít nhất hai loại giới hạn:

1. **Admission control:** giới hạn số request/task toàn hệ thống được chấp nhận cùng lúc để bảo vệ heap, queue và latency.
2. **Resource concurrency limit:** giới hạn số tác vụ đang sử dụng một tài nguyên cụ thể như DB connection hoặc downstream API.

Semaphore đặt bên trong task có thể giới hạn số thao tác DB đồng thời nhưng không giới hạn số virtual thread đã được tạo và đang chờ semaphore. Nếu tải đầu vào không kiểm soát, hàng chục nghìn virtual thread vẫn có thể giữ request context, payload và stack state trong heap.

### 7.1. Admission control trước khi submit

Ví dụ giới hạn tổng số task đang được nhận:

~~~java
import java.util.concurrent.*;

final class RequestDispatcher {
    private final ExecutorService executor =
            Executors.newVirtualThreadPerTaskExecutor();
    private final Semaphore inFlight = new Semaphore(500);

    void submit(Runnable requestTask) {
        if (!inFlight.tryAcquire()) {
            throw new RejectedExecutionException(
                    "Too many requests in flight");
        }

        try {
            executor.submit(() -> {
                try {
                    requestTask.run();
                } finally {
                    inFlight.release();
                }
            });
        } catch (RuntimeException e) {
            inFlight.release();
            throw e;
        }
    }

    void close() {
        executor.close();
    }
}
~~~

Permit được lấy trước khi submit, nên tổng số task đã nhận không vượt giới hạn 500. Trong ứng dụng thật, cần quyết định cách trả HTTP 429/503, thời gian retry và shutdown lifecycle. Nếu executor bị đóng hoặc submit thất bại, permit được trả lại.

Đây là ví dụ minh họa. Một server framework có thể đã có admission control, request limit hoặc lifecycle riêng; tránh tạo hai tầng giới hạn chồng chéo mà không hiểu semantics.

### 7.2. Giới hạn tài nguyên cụ thể bằng semaphore

Ví dụ chỉ cho phép tối đa 40 thao tác gọi dependency đồng thời:

~~~java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final class RemoteGateway {
    private final Semaphore permits = new Semaphore(40);

    Response callRemote(Request request) throws Exception {
        if (!permits.tryAcquire(200, TimeUnit.MILLISECONDS)) {
            throw new IllegalStateException(
                    "Remote capacity is exhausted");
        }

        try {
            return performRemoteCall(request);
        } finally {
            permits.release();
        }
    }
}
~~~

Semaphore bảo vệ dependency, không phải toàn bộ request. Nếu có 5.000 virtual thread gọi method này, tối đa 40 thread vào remote call cùng lúc, còn những thread khác có thể đang chờ permit. Admission control ở upstream vẫn cần thiết để giới hạn số task chờ.

### 7.3. Khi đã có connection pool

Connection pool đã giới hạn số connection đang được sử dụng. Không phải lúc nào cũng cần thêm semaphore có cùng giới hạn. Hãy kiểm tra:

- Pool maximum size.
- Connection acquisition timeout.
- Pool pending/awaiting count.
- DB server capacity.
- Transaction duration.
- Retry và connection leak.

Một semaphore riêng có thể hữu ích để đặt giới hạn thấp hơn pool hoặc chia quota theo tenant/operation. Nhưng hai cơ chế giới hạn không nhất quán có thể tạo queue kép và tăng latency khó giải thích.

## 8. Timeout, deadline và cancellation

Virtual thread giúp việc chờ dễ mở rộng hơn, nhưng chờ vô hạn vẫn giữ task state và request context. Mọi boundary bên ngoài nên có timeout hoặc deadline phù hợp.

### 8.1. Timeout ở nhiều tầng

Ví dụ một request có deadline 2 giây:

- Admission wait: tối đa 100 ms.
- Connection acquisition: tối đa 200 ms.
- Remote call: tối đa phần deadline còn lại.
- Retry: chỉ khi còn ngân sách thời gian.

Không cộng các timeout độc lập mà quên tổng deadline. Một request có thể chờ 2 giây ở mỗi tầng và kéo dài nhiều lần deadline mong muốn.

### 8.2. Interrupt

Virtual thread hỗ trợ interrupt theo Java thread semantics. Một số blocking operation của JDK phản hồi interrupt bằng cách kết thúc chờ và ném `InterruptedException` hoặc exception phù hợp.

Khi bắt `InterruptedException`, nếu không chuyển tiếp interrupt qua API khác, thường nên khôi phục trạng thái:

~~~java
try {
    Thread.sleep(1_000);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Không nuốt interrupt rồi tiếp tục chờ vô hạn. Đảm bảo resource được giải phóng trong `finally` hoặc try-with-resources.

### 8.3. Cancellation không phải kill thread cưỡng bức

`Future.cancel(true)` hoặc interrupt yêu cầu task dừng theo cơ chế hợp tác. Code không kiểm tra interrupt và native call không phản hồi có thể tiếp tục chạy. Hãy thiết kế cancellation path và timeout trong dependency client.

## 9. Memory và số lượng thread

Platform thread thường cần native stack reservation và OS resource. Virtual thread có footprint nhỏ hơn đáng kể trong nhiều trường hợp, nhưng hàng chục/hàng trăm nghìn virtual thread vẫn có chi phí.

Các yếu tố memory của virtual thread:

- Thread object và trạng thái scheduler.
- Stack chunks khi thread chạy hoặc bị suspend.
- Local variables còn reachable trong stack.
- ThreadLocal/InheritableThreadLocal values.
- Request context, payload và object graph.
- Future, callback và queue entries.

### 9.1. ThreadLocal

Virtual thread hỗ trợ `ThreadLocal`, nhưng pattern cache lớn gắn với mỗi thread có thể rất tốn memory nếu tạo nhiều virtual thread.

Tránh:

- Gắn buffer lớn vào ThreadLocal trên mọi request thread.
- Dùng ThreadLocal như cache toàn cục.
- Giữ request context sau khi task hoàn tất.
- Dùng InheritableThreadLocal để sao chép object graph lớn mà không cần thiết.

Nếu dữ liệu có thể truyền tường minh qua method parameter hoặc context scope, hãy cân nhắc cách đó. Scoped Values được bổ sung qua các phiên bản JDK mới hơn; kiểm tra trạng thái hỗ trợ và API của baseline trước khi chọn.

### 9.2. Stack và local variables

Virtual thread có thể unmount và giữ stack state trong heap. Local variable tham chiếu tới payload lớn vẫn có thể giữ payload sống trong lúc thread chờ. Do đó, virtual thread đang chờ không miễn phí.

Giải phóng reference sớm khi không còn cần, tránh giữ cả request body trong stack frame của một task đang chờ remote response.

## 10. Lab — so sánh platform thread và virtual thread

Thí nghiệm dưới đây mô phỏng một workload I/O-bound: mỗi task chờ 25 ms, trong khi một semaphore giới hạn tối đa 100 thao tác downstream đồng thời. Ta so sánh fixed pool 100 platform threads với virtual-thread-per-task executor.

Ví dụ dùng JDK 21 trở lên:

~~~java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public final class ThreadModelComparison {
    private static final int TASKS = 5_000;
    private static final int DOWNSTREAM_LIMIT = 100;

    private static void run(
            String label,
            ExecutorService executor) throws Exception {

        Semaphore downstream = new Semaphore(DOWNSTREAM_LIMIT);
        AtomicInteger active = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();
        AtomicInteger virtualTasks = new AtomicInteger();
        Future<?>[] futures = new Future<?>[TASKS];

        long started = System.nanoTime();

        for (int i = 0; i < TASKS; i++) {
            futures[i] = executor.submit(() -> {
                if (Thread.currentThread().isVirtual()) {
                    virtualTasks.incrementAndGet();
                }

                boolean acquired = false;
                try {
                    downstream.acquire();
                    acquired = true;

                    int now = active.incrementAndGet();
                    peak.accumulateAndGet(now, Math::max);

                    // Mô phỏng một thao tác I/O đang chờ.
                    Thread.sleep(25);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                } finally {
                    if (acquired) {
                        active.decrementAndGet();
                        downstream.release();
                    }
                }
            });
        }

        for (Future<?> future : futures) {
            future.get();
        }

        long elapsed = System.nanoTime() - started;
        System.out.printf(
                "%s: tasks=%d, elapsed_ms=%.1f, "
                + "peak_downstream=%d, virtual_tasks=%d%n",
                label,
                TASKS,
                elapsed / 1_000_000.0,
                peak.get(),
                virtualTasks.get());
    }

    public static void main(String[] args) throws Exception {
        try (ExecutorService platform =
                     Executors.newFixedThreadPool(100)) {
            run("platform", platform);
        }

        try (ExecutorService virtual =
                     Executors.newVirtualThreadPerTaskExecutor()) {
            run("virtual", virtual);
        }
    }
}
~~~

Biên dịch và chạy:

~~~bash
javac ThreadModelComparison.java
java ThreadModelComparison
~~~

### 10.1. Cách đọc kết quả

- Cả hai chế độ đều có `peak_downstream` không vượt quá 100.
- Platform executor dùng tối đa 100 worker platform thread.
- Virtual executor tạo một virtual thread cho mỗi task được submit.
- Các virtual thread chờ permit hoặc `Thread.sleep()` có thể unmount khỏi carrier trên các thao tác được hỗ trợ.
- Thời gian chạy phụ thuộc máy, JDK, scheduler và load; không có một con số cố định để kỳ vọng.

Thí nghiệm này minh họa mô hình, không chứng minh virtual thread luôn nhanh hơn. Với semaphore limit 100 và thao tác giả lập 25 ms, dependency capacity là giới hạn throughput chính. Nếu workload CPU-bound, kết quả có thể rất khác.

### 10.2. Giới hạn của ví dụ

- `Thread.sleep()` mô phỏng chờ, không thay thế network/database I/O thật.
- Future array và 5.000 task tạo overhead heap; không dùng cách submit không giới hạn trong production.
- Một semaphore dùng chung mô phỏng quota của một dependency.
- Không đo p99 request, CPU throttling, GC hoặc connection pool thực.
- Không dùng một lần chạy để kết luận hiệu năng tổng quát.

## 11. Lab mở rộng — giới hạn admission và downstream độc lập

Thử sửa thí nghiệm để có hai semaphore:

- `inFlightLimit`: giới hạn tổng số request được nhận, ví dụ 500.
- `downstreamLimit`: giới hạn số thao tác dependency đang hoạt động, ví dụ 40.

Luồng xử lý:

~~~mermaid
flowchart TD
    A["Request đến"] --> B{"Còn admission permit?"}
    B -- "Không" --> R["Reject / load shed"]
    B -- "Có" --> C["Tạo task"]
    C --> D{"Có downstream permit?"}
    D -- "Chưa" --> W["Chờ có timeout"]
    D -- "Có" --> E["Gọi dependency"]
    E --> F["Release downstream permit"]
    W --> D
    F --> G["Hoàn tất task"]
    G --> H["Release admission permit"]
~~~

Điểm quan trọng:

- Admission permit được lấy trước khi task được submit.
- Downstream permit chỉ được lấy khi task chuẩn bị dùng dependency.
- Mỗi permit phải được trả trong `finally`.
- Nếu submit thất bại, phải trả admission permit ngay.
- Khi không có permit, hệ thống phải chờ có giới hạn hoặc từ chối có kiểm soát.

Không giữ downstream permit trong lúc xử lý phần không liên quan tới dependency. Không giữ monitor khi chờ semaphore.

## 12. Virtual thread với server request-per-thread

Một lợi ích của virtual thread là có thể viết code đồng bộ theo luồng điều khiển quen thuộc:

~~~java
Response handle(Request request) {
    User user = userService.load(request.userId());
    Account account = accountService.load(user.accountId());
    return remoteClient.fetch(account.reference());
}
~~~

Với virtual thread, các thao tác blocking được hỗ trợ có thể nhường carrier khi chờ. Code vẫn đọc tuần tự và dễ debug hơn một số callback chain, nhưng mỗi request vẫn cần timeout, cancellation và resource limits.

### 12.1. Không cần biến mọi task thành virtual thread

Giữ platform thread pool cho:

- CPU-bound work cần giới hạn parallelism.
- Thư viện native có thread affinity hoặc không tương thích với virtual threads.
- Thành phần cần giới hạn worker rõ ràng.
- Các tác vụ dài giữ carrier hoặc resource native đặc biệt.

Dùng virtual thread cho:

- Request-per-thread với nhiều blocking I/O.
- Nhiều tác vụ độc lập chờ remote response.
- Workload có concurrency cao nhưng thời gian CPU mỗi task tương đối thấp.

Có thể kết hợp cả hai mô hình trong một ứng dụng.

## 13. Thread pinning và JFR

Để tìm pinning trên JDK có hỗ trợ, thu JFR:

~~~bash
jcmd <pid> JFR.start name=virtual-thread-check settings=profile duration=2m filename=virtual-thread-check.jfr
~~~

Trong JMC, kiểm tra event `jdk.VirtualThreadPinned` nếu event có trong JDK/recording settings:

- Thread nào bị pin.
- Duration của event.
- Stack trace tại vị trí pin.
- Tần suất event và time range.

Trên một số JDK 21–23, có thể dùng diagnostic option `-Djdk.tracePinnedThreads=full` để in stack khi pinning được phát hiện. Đây là công cụ chẩn đoán phụ thuộc phiên bản; kiểm tra tài liệu JDK đang chạy và không để logging chi tiết bật lâu trong production.

JDK 24 trở lên thay đổi monitor pinning theo JEP 491. Vì vậy, event pinning còn lại cần được phân tích theo đúng runtime; native/foreign calls vẫn là nhóm cần chú ý.

## 14. Thread dump với virtual threads

Thread dump truyền thống có thể không thuận tiện khi process có số lượng virtual thread rất lớn. Trên JDK 21+, có thể dùng command chuyên biệt:

~~~bash
jcmd <pid> Thread.dump_to_file -format=json virtual-threads.json
~~~

Kiểm tra syntax:

~~~bash
jcmd <pid> help Thread.dump_to_file
~~~

Command và định dạng phụ thuộc JDK. File dump có thể lớn nếu có rất nhiều virtual thread; lưu trữ và xử lý cẩn thận.

Khi phân tích:

- Tìm virtual thread đang chờ dependency hoặc semaphore.
- Xác định stack frame giữ payload/context trong lúc chờ.
- Nhóm theo endpoint/task name nếu thread được đặt tên có ý nghĩa.
- Tìm thread bị pin nếu dump/JFR cung cấp dữ liệu tương ứng.
- Đối chiếu với executor, connection pool và queue metrics.

Không nên chỉ đếm tổng số thread. Hàng nghìn virtual thread ở trạng thái chờ có thể là bình thường nếu admission và memory được kiểm soát; vài chục platform thread bị block trên critical resource cũng có thể làm service ngừng tiến triển.

## 15. Quan sát bằng metrics

Để so sánh hai mô hình, thu thập cùng một nhóm metrics:

| Nhóm | Metrics |
|---|---|
| Request | In-flight requests, arrival rate, rejection, timeout |
| Latency | p50, p95, p99 và queue wait |
| Executor | Active workers, queued tasks, task completion |
| Virtual threads | Số virtual thread đang sống, start/end, pinning nếu có |
| CPU | Process CPU, container throttling, carrier utilization |
| Memory | Heap used/after-GC, RSS, native memory |
| GC | Pause count/duration, allocation rate, live set |
| Dependency | Active/pending connections, pool wait, remote latency |
| OS | File descriptors, socket count, thread count |

Metrics phải có cùng time base hoặc được đồng bộ để đối chiếu với JFR. Không dùng thread count làm proxy duy nhất cho concurrency hoặc throughput.

### 15.1. Dấu hiệu nghẽn ở từng tầng

- Virtual thread tăng nhanh, heap cũng tăng: có thể admission control thiếu hoặc request context giữ nhiều memory.
- Pending DB acquisition tăng, active connections chạm pool max: database pool là bottleneck.
- CPU gần quota, latency tăng cả khi không có I/O wait: CPU-bound hoặc throttling.
- Pinning events dài và carrier thiếu: kiểm tra native/foreign call hoặc JDK cũ giữ monitor trong lúc blocking.
- File descriptor gần giới hạn: cần giới hạn connection/socket và đóng resource đúng cách.
- Queue tăng liên tục: offered load vượt capacity; cần backpressure/load shedding.

## 16. Benchmark công bằng

So sánh platform và virtual threads cần workload tương đương. Giữ cố định:

- JDK vendor/version/build.
- CPU model, core count và container quota.
- Heap size, GC và JVM flags.
- Application build và dependency.
- Input/payload distribution.
- Request rate, concurrency và duration.
- Database/API capacity.
- Timeout, retry và connection pool.
- JFR/logging settings.

### 16.1. Không so sánh bằng một lần chạy

Chạy nhiều lần và đổi thứ tự thử nghiệm để giảm ảnh hưởng warm-up, cache và host noise. Ghi distribution của latency/throughput, không chỉ average. Nếu dùng benchmark micro-level, cân nhắc JMH; nếu dùng service end-to-end, dùng load generator và metrics hệ thống.

### 16.2. Phân biệt workload CPU-bound và I/O-bound

Tạo ít nhất hai loại thử nghiệm:

1. **I/O-bound:** task chờ socket/database hoặc mô phỏng blocking có thời lượng ổn định.
2. **CPU-bound:** task thực hiện phép tính liên tục và không block.

Virtual thread thường có lợi thế rõ hơn ở I/O-bound workload nhiều concurrency. Với CPU-bound workload, số core và CPU quota quyết định phần lớn throughput; platform pool có kích thước phù hợp có thể đơn giản và hiệu quả hơn.

### 16.3. Không tăng tải vô hạn

Một load test phải có offered load được kiểm soát. Tăng dần request rate và quan sát điểm mà:

- p99 bắt đầu tăng nhanh.
- Queue/pending count tăng.
- Rejection/timeout xuất hiện.
- CPU, heap hoặc dependency đạt ngưỡng.

Điểm bão hòa cho biết capacity thực tế. Virtual threads có thể cho phép ứng dụng nhận nhiều task hơn, nhưng nếu không có load shedding, chúng có thể biến một bottleneck dễ nhận biết thành một lượng task chờ lớn trong heap.

## 17. Các lỗi thiết kế thường gặp với virtual threads

### 17.1. Dùng virtual thread thay semaphore

Sai lầm: tạo một virtual thread cho mọi request và cho tất cả gọi database đồng thời.

Hậu quả: DB connection pool cạn, pending acquisition tăng, request giữ context trong heap và latency tăng.

Sửa: giữ virtual thread cho mô hình request-per-task nhưng đặt giới hạn ở connection pool, semaphore, rate limiter và admission control.

### 17.2. Tạo queue không giới hạn

Executor virtual-thread-per-task tạo thread cho mỗi task được submit. Nó không tự giới hạn lượng task đang chờ. Nếu producer nhanh hơn consumer, memory và latency vẫn tăng.

Sửa: bounded ingress, semaphore admission, bounded queue ở boundary phù hợp, timeout và load shedding.

### 17.3. Giữ monitor trong lúc blocking

Trên JDK 21–23, điều này có thể pin carrier. Trên JDK 24+, monitor pinning được cải thiện nhưng critical section dài vẫn gây contention giữa các thread.

Sửa: không giữ khóa khi gọi network/DB hoặc chờ future nếu không cần bảo vệ state trong suốt thời gian đó.

### 17.4. Dùng ThreadLocal làm cache lớn

Với rất nhiều virtual thread, cache gắn với từng thread có thể nhân bản memory theo số request.

Sửa: dùng cache có scope và capacity rõ ràng; dọn context; cân nhắc dữ liệu immutable hoặc context truyền tường minh.

### 17.5. Cho rằng virtual thread giải quyết CPU saturation

Virtual thread không thêm CPU core. Nếu task tính toán liên tục, chúng vẫn chiếm carrier và scheduler không thể làm CPU chạy nhiều instruction hơn capacity vật lý.

Sửa: profile hot path, tối ưu thuật toán, giới hạn CPU parallelism và kiểm tra container throttling.

## 18. Kịch bản capstone: service nhiều I/O nhưng database có quota thấp

Giả sử service nhận 4.000 request đồng thời. Mỗi request:

1. Đọc context người dùng.
2. Gọi database.
3. Gọi một HTTP dependency.
4. Kết hợp kết quả và trả response.

Database chỉ cho phép service dùng 60 connection; HTTP dependency có quota 150 request đồng thời.

### 18.1. Câu hỏi thiết kế

- Có nên tạo một virtual thread cho mỗi request?
- Admission limit nên đặt ở đâu?
- DB và HTTP cần quota độc lập không?
- Thời gian chờ connection được giới hạn bao lâu?
- Nếu dependency quá tải, trả lỗi hay queue?
- Payload/request context giữ bao nhiêu memory?

### 18.2. Một thiết kế có giới hạn

~~~mermaid
flowchart TD
    A["HTTP ingress"] --> B{"In-flight < 500?"}
    B -- "No" --> X["Reject / 503"]
    B -- "Yes" --> C["Virtual thread per request"]
    C --> D{"DB permit < 60?"}
    D -- "No" --> W1["Wait with deadline"]
    D -- "Yes" --> E["DB call"]
    E --> F["Release DB permit"]
    F --> G{"HTTP permit < 150?"}
    G -- "No" --> W2["Wait with deadline"]
    G -- "Yes" --> H["HTTP call"]
    H --> I["Release HTTP permit"]
    I --> J["Response"]
    W1 --> D
    W2 --> G
~~~

Các con số 500/60/150 chỉ minh họa. Capacity phải dựa trên load test, memory budget, pool sizing và quota của dependency.

### 18.3. Quy trình điều tra khi p99 tăng

1. Xem in-flight requests và rejection.
2. Xem pending DB acquisition và active connections.
3. Xem HTTP dependency latency/quota.
4. Xem số virtual thread đang chờ và heap retained.
5. Thu JFR để xem pinning, thread park, CPU và GC.
6. Lấy thread dump phù hợp để kiểm tra stack đang chờ.
7. Đối chiếu timeout/deadline và retry.
8. Xác định bottleneck trước khi tăng concurrency.

Nếu DB pool đang full, tăng virtual thread count không giải quyết vấn đề. Có thể cần giảm request admission, rút ngắn transaction, tối ưu query hoặc tăng DB capacity có kiểm soát.

## 19. Checklist vận hành

- [ ] Xác nhận JDK hỗ trợ virtual threads (JDK 21+).
- [ ] Phân loại workload CPU-bound hay I/O-bound.
- [ ] Đo baseline platform-thread implementation.
- [ ] Đo virtual-thread implementation dưới cùng workload.
- [ ] Đặt admission limit trước khi tạo quá nhiều task.
- [ ] Giới hạn DB/API/socket concurrency riêng.
- [ ] Có timeout/deadline cho mọi dependency wait.
- [ ] Trả permit trong `finally` kể cả khi exception/interrupt.
- [ ] Kiểm tra queue và pending count không tăng vô hạn.
- [ ] Đánh giá ThreadLocal và memory per request.
- [ ] Kiểm tra pinning theo JDK version.
- [ ] Thu JFR/thread dump trong time range có vấn đề.
- [ ] Đo CPU throttling, heap, RSS và file descriptors.
- [ ] Chạy load test có kiểm soát và ghi p95/p99.
- [ ] Có load shedding và cancellation policy.

## 20. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Virtual thread là OS thread nhỏ hơn | Virtual thread do JVM quản lý và được multiplex trên carrier platform threads |
| 100.000 virtual thread chạy song song trên 100.000 core | Parallelism vẫn bị giới hạn bởi CPU core và scheduler |
| Virtual thread làm CPU-bound code nhanh hơn | Nó chủ yếu giúp concurrency cho workload có blocking |
| `newVirtualThreadPerTaskExecutor()` giới hạn số task | Nó tạo virtual thread theo task và không phải fixed-size pool |
| Có thể bỏ connection pool khi dùng virtual thread | DB/API/socket vẫn có capacity và quota riêng |
| Semaphore trong task giới hạn tổng số request được nhận | Nó chỉ giới hạn đoạn tài nguyên được bảo vệ; task chờ vẫn có thể được tạo |
| Hàng nghìn virtual thread không dùng memory | Thread, stack chunks, locals, context và task state vẫn tiêu thụ heap |
| Platform thread pool luôn lỗi thời | Pool vẫn phù hợp với CPU-bound và giới hạn worker có chủ đích |
| Mọi blocking operation đều unmount | Native/foreign call và một số trường hợp phụ thuộc JDK có thể pin carrier |
| synchronized luôn pin virtual thread ở mọi JDK | JDK 24 cải thiện monitor pinning theo JEP 491 |
| Thay synchronized bằng ReentrantLock luôn tốt hơn | Cần dựa vào semantics, contention và JDK version |
| ThreadLocal giống nhau về chi phí khi có nhiều virtual thread | Cache lớn theo từng virtual thread có thể nhân memory rất nhanh |
| Tăng scheduler parallelism giải quyết DB bottleneck | DB connection/quota vẫn là giới hạn riêng |
| Thread count thấp nghĩa là hệ thống khỏe | Queue, wait duration, CPU, memory và dependency metrics mới mô tả capacity |
| Một lần benchmark chứng minh virtual thread nhanh hơn | Cần workload tương đương, nhiều lần chạy và phân tích distribution |

## Ghi nhớ

Platform thread thường gắn với OS thread và native stack; virtual thread do JVM quản lý, được mount lên carrier khi chạy và có thể unmount khi thực hiện blocking operation được hỗ trợ. Virtual thread giúp mở rộng concurrency cho I/O-bound workload, nhưng không tạo thêm CPU core và không tự giới hạn số task được submit.

Thiết kế đúng cần tách admission control khỏi resource concurrency limit. Giới hạn tổng request trước khi tạo quá nhiều task; giới hạn DB/API/socket ở boundary của từng dependency; dùng timeout, deadline, cancellation, backpressure và load shedding. Semaphore bên trong task không ngăn hàng nghìn task chờ cùng lúc nếu ingress không có giới hạn.

Khi so sánh, giữ JDK, workload, CPU quota, heap, dependency capacity và logging tương đương. Đo throughput, p95/p99, queue, pending connections, CPU, heap, RSS và file descriptors. Kiểm tra pinning theo JDK: JDK 21–23 có thể pin khi blocking trong synchronized; JDK 24 cải thiện trường hợp monitor theo JEP 491, nhưng native/foreign calls vẫn cần chú ý. Chọn platform hay virtual threads theo đặc tính workload và giới hạn tài nguyên thực tế, không theo số lượng thread đơn thuần.
