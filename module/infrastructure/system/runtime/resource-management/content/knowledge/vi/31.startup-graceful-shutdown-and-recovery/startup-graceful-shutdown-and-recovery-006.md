# Shutdown executor, awaitTermination và xử lý khi hết hạn

## 1. Vì sao shutdown executor cần có quy trình?

Executor quản lý worker thread và hàng đợi task. Khi ứng dụng dừng, nếu chỉ kết thúc request nhận vào mà không đóng executor đúng cách, worker có thể tiếp tục chạy, giữ thread, connection, file, socket, buffer hoặc transaction. Ngược lại, nếu dừng executor quá sớm, task đang xử lý có thể bị ngắt giữa chừng và để lại trạng thái nghiệp vụ chưa hoàn tất.

Graceful shutdown cần thực hiện theo thứ tự:

1. Ngừng nhận công việc mới và dừng các producer đang submit task.
2. Yêu cầu executor ngừng nhận task mới nhưng cho task đã nhận chạy xong.
3. Chờ trong một khoảng thời gian có giới hạn.
4. Nếu hết thời gian, yêu cầu dừng mạnh hơn bằng interrupt và xử lý task chưa bắt đầu.
5. Chờ thêm một grace period hữu hạn để worker cleanup.
6. Báo cáo những task/resource chưa kết thúc và tiếp tục shutdown theo policy của service.

`ExecutorService.shutdown()`, `shutdownNow()` và `awaitTermination()` là ba thao tác có semantics khác nhau. Hiểu đúng từng thao tác giúp không nhầm việc caller hết thời gian chờ với việc worker đã dừng thật.

## 2. Vòng đời của ExecutorService

Một `ExecutorService` thường đi qua các trạng thái sau:

```mermaid
stateDiagram-v2
    [*] --> Running
    Running --> Shutdown: shutdown()
    Running --> Stop: shutdownNow()
    Shutdown --> Terminated: all accepted tasks complete
    Shutdown --> Stop: shutdownNow() after grace timeout
    Stop --> Terminated: workers actually exit
```

- **Running:** chấp nhận task mới và thực thi task theo capacity.
- **Shutdown:** không nhận task mới; các task đã được nhận tiếp tục chạy.
- **Stop:** executor cố gắng dừng task đang chạy và không thực thi các task đang chờ.
- **Terminated:** toàn bộ task đã kết thúc và worker thread của executor đã dừng.

Các method kiểm tra trạng thái:

| Method | Ý nghĩa |
|---|---|
| `isShutdown()` | Executor đã nhận yêu cầu shutdown hay chưa |
| `isTerminated()` | Executor đã kết thúc hoàn toàn hay chưa |
| `awaitTermination(timeout, unit)` | Chờ executor terminated trong thời gian tối đa |

`isShutdown()` không có nghĩa mọi task đã xong. Chỉ `isTerminated()` mới cho biết executor đã kết thúc. Nếu cần chờ worker dừng, hãy dùng `awaitTermination()` sau khi gọi shutdown.

## 3. shutdown(): ngừng nhận task mới và drain task đã nhận

`shutdown()` khởi tạo orderly shutdown:

- Executor từ chối các task submit sau thời điểm shutdown.
- Task đã được executor chấp nhận tiếp tục chạy.
- Worker được kết thúc sau khi các task đã nhận hoàn tất.
- Method không chờ cho toàn bộ task kết thúc; caller cần gọi `awaitTermination()` nếu cần đợi.

Ví dụ:

```java
ExecutorService executor = Executors.newFixedThreadPool(8);

// Submit các task trong thời gian service đang hoạt động.
executor.submit(this::processBatch);

// Khi component dừng nhận task mới:
executor.shutdown();

boolean terminated = executor.awaitTermination(30, TimeUnit.SECONDS);
if (!terminated) {
    // Áp dụng policy khi graceful period hết hạn.
}
```

Không gọi `shutdown()` trước khi dừng producer nếu producer còn cần submit task con. Sau shutdown, các submission mới có thể bị `RejectedExecutionException`. Với một pipeline nhiều stage, hãy dừng đầu vào/producer trước, sau đó drain consumer/executor theo dependency order.

## 4. shutdownNow(): yêu cầu dừng mạnh hơn

`shutdownNow()` thực hiện best-effort stop:

- Ngăn task mới được nhận.
- Cố gắng interrupt các worker đang chạy.
- Ngừng lấy task đang chờ để thực thi.
- Trả về danh sách `Runnable` chưa từng bắt đầu chạy, nếu có.

Ví dụ:

```java
List<Runnable> neverStarted = executor.shutdownNow();
System.out.println("Tasks not started: " + neverStarted.size());
```

`shutdownNow()` không cưỡng bức giết Java thread. Thông thường nó dùng `Thread.interrupt()` để yêu cầu worker dừng hợp tác. Task bỏ qua interrupt, mắc trong native call không thể cancel hoặc chờ I/O không có timeout có thể tiếp tục chạy; executor khi đó chưa terminated.

Danh sách trả về chỉ gồm task chưa bắt đầu. Task đang chạy không nằm trong danh sách. Caller cần quản lý handle/Future hoặc cancellation token riêng nếu muốn theo dõi và phối hợp dừng task đang chạy.

## 5. awaitTermination(): chờ, không khởi tạo shutdown

`awaitTermination(timeout, unit)` chờ cho executor terminated sau khi đã có yêu cầu shutdown. Kết quả:

- `true`: executor đã terminated.
- `false`: thời gian chờ đã hết mà executor chưa terminated.
- `InterruptedException`: thread đang chờ bị interrupt; interrupt status bị xóa khi exception được ném.

Method này không tự gọi `shutdown()` hoặc `shutdownNow()`. Nó cũng không trả kết quả của từng task; muốn lấy kết quả cần giữ `Future`, dùng `CompletionService` hoặc cơ chế kết quả riêng.

Ví dụ:

```java
executor.shutdown();
if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
    List<Runnable> pending = executor.shutdownNow();
    // Cleanup các task chưa bắt đầu theo ownership contract.
}
```

Nếu `awaitTermination()` trả `false`, điều đó chỉ cho biết thời gian chờ đã hết. Nó không chứng minh task bị deadlock hoặc executor không thể kết thúc; hãy xem thread dump, task duration, queue và resource mà worker đang giữ.

## 6. Phân biệt ba mốc thời gian

Một shutdown policy thường cần ba khoảng thời gian:

| Khoảng thời gian | Mục tiêu |
|---|---|
| Intake stop/drain start | Ngừng nhận request/message và dừng producer |
| Graceful wait | Cho task đang chạy và task đã queue hoàn tất bình thường |
| Forced-stop grace | Sau interrupt, chờ worker phản ứng và cleanup resource |

Ví dụ service dành 20 giây để drain và thêm 5 giây sau `shutdownNow()`. Tổng ngân sách shutdown của executor là tối đa khoảng 25 giây, chưa tính thời gian dừng producer và đóng dependency.

Không dùng một timeout dài không giới hạn. Container orchestrator thường có termination grace period; shutdown của ứng dụng phải hoàn tất trước khi runtime gửi `SIGKILL`. Chừa thời gian cho log, metrics flush và đóng các resource còn lại.

## 7. Mẫu shutdown hai giai đoạn

Mẫu thường dùng là orderly shutdown trước, sau đó best-effort forced shutdown nếu hết grace period:

```java
static boolean shutdownAndAwaitTermination(
        ExecutorService executor,
        Duration gracefulWait,
        Duration forcedWait) {

    long gracefulNanos = checkedNanos(gracefulWait);
    long forcedNanos = checkedNanos(forcedWait);

    executor.shutdown();
    try {
        if (executor.awaitTermination(gracefulNanos, TimeUnit.NANOSECONDS)) {
            return true;
        }

        List<Runnable> neverStarted = executor.shutdownNow();
        cleanupNeverStarted(neverStarted);

        if (executor.awaitTermination(forcedNanos, TimeUnit.NANOSECONDS)) {
            return true;
        }

        reportNonTerminated(executor);
        return false;
    } catch (InterruptedException interrupted) {
        List<Runnable> neverStarted = executor.shutdownNow();
        cleanupNeverStarted(neverStarted);
        Thread.currentThread().interrupt();
        boolean terminated = executor.isTerminated();
        if (!terminated) {
            reportNonTerminated(executor);
        }
        return terminated;
    }
}

static long checkedNanos(Duration duration) {
    if (duration == null || duration.isNegative()) {
        throw new IllegalArgumentException("duration must be non-negative");
    }
    try {
        return duration.toNanos();
    } catch (ArithmeticException tooLarge) {
        throw new IllegalArgumentException("duration is too large", tooLarge);
    }
}
```

Các helper `cleanupNeverStarted()` và `reportNonTerminated()` là logic của ứng dụng. Mẫu trên dùng hai grace period riêng; tổng thời gian chờ có thể gần bằng tổng hai khoảng này. Trong môi trường có deadline shutdown tổng, hãy truyền remaining budget cho từng phase thay vì cấp lại toàn bộ timeout ở mỗi tầng.

Nếu thread shutdown coordinator bị interrupt trong lúc `awaitTermination()`, code gọi `shutdownNow()` và khôi phục interrupt status trước khi return. Không nuốt `InterruptedException` rồi tiếp tục đợi vô hạn.

## 8. Dùng monotonic deadline cho shutdown tổng

Nhiều component cùng shutdown có thể vô tình cộng dồn timeout. Ví dụ executor chờ 30 giây, HTTP client chờ thêm 30 giây, database pool lại chờ 30 giây trong khi orchestrator chỉ cho 45 giây. Tổng shutdown sẽ vượt termination grace period.

Hãy tạo một deadline monotonic cho toàn bộ shutdown và truyền remaining time tới từng component:

```java
final class ShutdownDeadline {
    private final long endNanos;

    private ShutdownDeadline(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException("budget must be positive");
        }
        long nanos;
        try {
            nanos = budget.toNanos();
        } catch (ArithmeticException tooLarge) {
            throw new IllegalArgumentException("budget is too large", tooLarge);
        }
        if (nanos <= 0 || nanos > Long.MAX_VALUE / 2) {
            throw new IllegalArgumentException("budget is too large");
        }
        endNanos = System.nanoTime() + nanos;
    }

    static ShutdownDeadline after(Duration budget) {
        return new ShutdownDeadline(budget);
    }

    long remainingNanos() {
        return Math.max(0L, endNanos - System.nanoTime());
    }
}
```

`Duration.toNanos()` có thể ném `ArithmeticException` với duration quá lớn; production code nên validate/catch. Phép trừ monotonic hoạt động với budget nhỏ hơn nửa miền `long` như ví dụ giới hạn. Không truyền `endNanos` qua network hoặc process khác vì `System.nanoTime()` chỉ có ý nghĩa trong clock domain hiện tại.

Ví dụ phân bổ remaining budget:

```java
long remaining = deadline.remainingNanos();
if (remaining > 0) {
    executor.awaitTermination(remaining, TimeUnit.NANOSECONDS);
}
```

Sau mỗi phase, tính lại remaining time. Không dùng lại giá trị timeout ban đầu cho component kế tiếp.

## 9. Khi awaitTermination hết hạn

Khi graceful wait hết hạn, cần quyết định rõ bước tiếp theo:

1. Ghi nhận executor chưa terminated và số task/queue còn lại.
2. Gọi `shutdownNow()` để yêu cầu interrupt worker và lấy task chưa bắt đầu.
3. Cleanup reservation/lease của task chưa bắt đầu theo owner.
4. Cho worker đang chạy một forced-stop grace period hữu hạn.
5. Nếu vẫn chưa terminated, thu thập thread dump/stack và báo cáo resource còn bị giữ.
6. Để process lifecycle/orchestrator xử lý bước cuối theo policy đã định.

Không gọi `shutdownNow()` lặp liên tục như một cách ép thread chết. Nếu worker không phản ứng với interrupt, cần xác định nó đang CPU loop, blocking I/O, native call, monitor wait hay code đã nuốt interrupt.

`awaitTermination()` trả `false` là một tín hiệu cần điều tra. Đừng log “shutdown thành công” chỉ vì `shutdownNow()` đã trả về; phải kiểm tra `isTerminated()` hoặc kết quả của lần await cuối.

## 10. Worker phải hỗ trợ interruption

`shutdownNow()` thường interrupt worker thread. Task nên kiểm tra interrupt ở các điểm an toàn:

```java
void processChunks(Iterator<Chunk> chunks) {
    while (chunks.hasNext()) {
        if (Thread.currentThread().isInterrupted()) {
            throw new CancellationException("Worker interrupted");
        }
        process(chunks.next());
    }
}
```

Với blocking API ném `InterruptedException`, nếu method có thể khai báo `throws InterruptedException`, hãy truyền exception lên để owner cleanup. Nếu không thể truyền, khôi phục interrupt status:

```java
try {
    blockingQueue.take();
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    return;
}
```

Không bắt `InterruptedException` rồi bỏ qua. Làm vậy khiến shutdown coordinator gửi interrupt nhưng worker tiếp tục giữ thread và resource.

`Thread.interrupted()` kiểm tra rồi xóa interrupt status; `Thread.currentThread().isInterrupted()` chỉ kiểm tra mà không xóa. Dùng đúng API để không vô tình nuốt tín hiệu dừng.

## 11. Blocking I/O cần timeout hoặc cancellation riêng

Interrupt không bảo đảm unblock mọi loại I/O hoặc native call. Worker có thể bị kẹt trong:

- Socket read/write không có timeout.
- JDBC driver call không phản ứng với interrupt.
- Native library call không có cancellation API.
- Lock hoặc monitor do thread khác giữ vô hạn.
- `Future.get()`/queue wait không xử lý interrupt đúng cách.

Để shutdown có thể kết thúc, thiết kế operation với connect/read/query timeout, cancellation handle và close path đúng owner. Nếu close socket/channel có thể unblock I/O theo contract của API, coordinator có thể yêu cầu owner đóng resource; không đóng resource dùng chung khi task khác vẫn sử dụng.

Với JDBC, dùng query timeout/cancel và transaction cleanup theo driver semantics. Không giả định `Statement.cancel()` chắc chắn dừng database ngay lập tức. Với HTTP response body, cancel exchange và đóng body stream khi owner đã nhận ownership.

## 12. Task đang chạy và task chưa bắt đầu cần cleanup khác nhau

Task đang chạy có thể cleanup trong `finally` khi nó thoát:

```java
void runTask() {
    try (Resource resource = acquireResource()) {
        doWork(resource);
    } finally {
        releaseTaskLease();
    }
}
```

Task chưa bắt đầu thì thân `run()` chưa được gọi, vì vậy `finally` trong task không chạy. Nếu caller đã reserve semaphore permit, byte budget, file handle hoặc buffer trước khi submit, phải có cleanup path riêng khi task bị reject hoặc bị trả về bởi `shutdownNow()`.

Không release cùng lease từ cả caller lẫn worker. Ownership phải chuyển đúng một lần: trước khi task nhận ownership, caller/coordinator chịu trách nhiệm; sau khi task bắt đầu và nhận ownership, worker chịu trách nhiệm release trong `finally`.

## 13. Ví dụ task envelope có cleanup exactly-once

Một wrapper có thể phân định race giữa task start và cancellation trước start:

```java
final class OwnedTask implements Runnable {
    private final AtomicBoolean claimed = new AtomicBoolean();
    private final AtomicBoolean released = new AtomicBoolean();
    private final Runnable work;
    private final AutoCloseable lease;

    OwnedTask(Runnable work, AutoCloseable lease) {
        this.work = work;
        this.lease = lease;
    }

    @Override
    public void run() {
        if (!claimed.compareAndSet(false, true)) {
            return; // Đã bị cancel trước khi bắt đầu.
        }
        try {
            work.run();
        } finally {
            releaseOnce();
        }
    }

    void cancelBeforeStart() {
        if (claimed.compareAndSet(false, true)) {
            releaseOnce();
        }
    }

    private void releaseOnce() {
        if (released.compareAndSet(false, true)) {
            try {
                lease.close();
            } catch (Exception cleanupFailure) {
                reportCleanupFailure(cleanupFailure);
            }
        }
    }
}
```

Khi submit wrapper bằng `execute(ownedTask)`, nếu wrapper xuất hiện trong danh sách trả về từ `shutdownNow()`, coordinator có thể gọi `cancelBeforeStart()`. Atomic `claimed` quyết định bên nào thắng race: worker đã claim thì worker cleanup trong `finally`; coordinator claim trước thì task sẽ không chạy và coordinator release lease.

Đây là pattern minh họa. Nếu dùng `submit()`, executor thường bọc task trong `FutureTask`; danh sách `shutdownNow()` có thể chứa wrapper thay vì object gốc. Cần có registry/handle cleanup riêng hoặc wrapper tương thích để coordinator vẫn tìm được ownership record. Không cast task trả về thành loại cụ thể nếu chưa kiểm soát executor implementation.

## 14. Xử lý danh sách task trả về từ shutdownNow

Danh sách trả về gồm các `Runnable` chưa bắt đầu. Có thể hủy Future nếu task trong danh sách là `Future`, và gọi cleanup hook của wrapper do ứng dụng sở hữu:

```java
static void cleanupNeverStarted(List<Runnable> tasks) {
    for (Runnable task : tasks) {
        if (task instanceof Future<?>) {
            ((Future<?>) task).cancel(false);
        }
        if (task instanceof OwnedTask) {
            ((OwnedTask) task).cancelBeforeStart();
        }
    }
}
```

Đoạn code chỉ áp dụng khi coordinator biết task trong queue là `Future` hoặc `OwnedTask`. `Future.cancel(false)` đánh dấu Future chưa chạy là cancelled nhưng không tự biết cách trả byte lease/file/buffer mà ứng dụng reserve bên ngoài. Cleanup hook vẫn cần thiết.

Nếu `shutdownNow()` trả về task wrapper khác hoặc custom `Runnable`, hãy dùng registry task ID/ownership record để hoàn tất cleanup. Mỗi cleanup hook phải idempotent vì cancellation, rejection và shutdown có thể cạnh tranh.

## 15. Không shutdown executor dùng chung

Chỉ component sở hữu lifecycle của executor mới được shutdown nó. Ví dụ:

- Service tự tạo `ThreadPoolExecutor` riêng: service có trách nhiệm shutdown.
- Một thư viện nhận `Executor` do application inject: thư viện không được tự shutdown executor đó.
- Nhiều component chia sẻ một executor: application-level owner shutdown sau khi tất cả consumer dừng.
- `ForkJoinPool.commonPool()` hoặc executor global do framework quản lý: không shutdown từ một component nghiệp vụ.

Nếu component A gọi `shutdown()` trên executor được component B chia sẻ, B có thể gặp `RejectedExecutionException` dù B chưa dừng. Ghi rõ ownership trong constructor/configuration và đặt lifecycle ở cấp composition root/application context.

## 16. Dừng producer trước khi shutdown consumer executor

Một executor có thể nhận task từ HTTP handler, message consumer, scheduler, callback hoặc task đang chạy tạo task con. Nếu shutdown executor trong khi producer còn hoạt động, submission sẽ bị reject và có thể làm mất công việc hoặc làm request thất bại.

Thứ tự thường dùng:

1. Đánh dấu service unready và ngừng nhận request mới.
2. Ngừng polling/consuming message và dừng scheduled producer.
3. Chờ hoặc kết thúc các handler đang có quyền submit task.
4. Ngăn task đang chạy tạo child task mới hoặc drain child trước khi đóng executor.
5. Gọi `shutdown()` để executor drain task đã nhận.
6. `awaitTermination()` trong remaining deadline.
7. Nếu hết hạn, `shutdownNow()`, cancel queued task và cleanup reservation.

Nếu một task đang chạy cần submit child task để hoàn tất nghiệp vụ, phải thiết kế drain protocol cho task graph. Đóng executor quá sớm sẽ làm child submission bị reject và có thể khiến parent không thể kết thúc.

## 17. Shutdown ScheduledThreadPoolExecutor

`ScheduledThreadPoolExecutor` có task chạy một lần sau delay và task periodic. Khi shutdown, cần quyết định rõ task delayed/periodic nào được phép tiếp tục:

- `setExecuteExistingDelayedTasksAfterShutdownPolicy(false)`: không thực thi delayed task còn chờ sau shutdown.
- `setContinueExistingPeriodicTasksAfterShutdownPolicy(false)`: không tiếp tục periodic task sau shutdown.
- `setRemoveOnCancelPolicy(true)`: loại task đã cancel khỏi queue để tránh giữ reference lâu.

Ví dụ:

```java
ScheduledThreadPoolExecutor scheduler = new ScheduledThreadPoolExecutor(2);
scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);
scheduler.setRemoveOnCancelPolicy(true);
```

Chọn policy theo semantics nghiệp vụ. Task cleanup/lease renewal có thể cần hoàn tất hoặc được thay thế bằng một protocol khác; không tắt periodic task mà không xem resource nào phụ thuộc vào nó. Sau khi cấu hình, vẫn cần shutdown và await termination như executor khác.

## 18. Đóng dependency theo đúng thứ tự

Task có thể đang dùng HTTP client, JDBC pool, file channel, buffer allocator hoặc scheduler. Nếu đóng dependency trước khi worker dừng, task đang chạy có thể lỗi giữa chừng và cleanup khó hơn.

Một thứ tự phổ biến:

```mermaid
flowchart TD
    A[Stop intake/readiness] --> B[Stop producers: listener, consumer, scheduler]
    B --> C[Drain active handlers and task submitters]
    C --> D[Executor shutdown]
    D --> E{Terminated in grace period?}
    E -->|Yes| F[Close shared clients, pools and allocators]
    E -->|No| G[shutdownNow and cleanup queued tasks]
    G --> H[Await forced-stop grace]
    H --> I[Report tasks still running / resources held]
    I --> F
    F --> J[Flush telemetry and finish process shutdown]
```

Nếu worker vẫn chạy sau forced-stop grace, quyết định đóng shared dependency cần dựa trên ownership và policy: đóng có thể giúp unblock I/O nhưng cũng có thể gây lỗi cho worker khác. Không giả định một thứ tự duy nhất phù hợp mọi service; mô tả dependency graph và ai sở hữu từng resource.

## 19. Shutdown hook và container termination

JVM shutdown hook có thể chạy khi JVM nhận yêu cầu shutdown bình thường, ví dụ `SIGTERM` theo cách runtime chuyển signal. Hook nên:

- Ngắn gọn và có deadline.
- Ngừng producer trước khi shutdown executor.
- Tránh tạo task mới trong executor đang shutdown.
- Không chờ vô hạn hoặc chờ chính executor chứa hook.
- Không dựa vào hook để xử lý `SIGKILL`, OOM kill hoặc mất điện.

Trong Kubernetes, container thường nhận `SIGTERM` trước khi hết termination grace period và sau đó có thể bị `SIGKILL`. Tổng thời gian stop listener, drain request, shutdown executor, đóng pool và flush log phải nằm trong grace period của platform. Chừa headroom thay vì dùng hết toàn bộ thời gian cho `awaitTermination()`.

Không chạy nhiều shutdown hook có dependency lẫn nhau mà không có coordinator. Thứ tự hook không nên được giả định; hãy điều phối lifecycle trong application context hoặc một shutdown coordinator có thứ tự rõ ràng.

## 20. Không gọi awaitTermination từ worker của chính executor

Một worker gọi `executor.shutdown()` rồi `awaitTermination()` trên chính executor có thể chờ chính thread của nó kết thúc. Thread không thể kết thúc vì đang block chờ executor terminated, tạo self-deadlock cho tới khi timeout.

Shutdown coordinator nên chạy ngoài executor đang được shutdown, ví dụ application lifecycle thread hoặc dedicated control thread. Worker chỉ nên hoàn tất task, trả resource và thoát; không tự chờ pool chứa nó terminated.

Tương tự, tránh để shutdown coordinator chờ một task Future mà task đó lại cần coordinator thực hiện cleanup hoặc release lock. Xem dependency giữa coordinator và worker trước khi chờ.

## 21. Future, task result và exception trong lúc shutdown

`awaitTermination()` chỉ báo executor đã dừng, không tổng hợp kết quả task. Nếu cần biết task nào thành công/thất bại:

- Giữ `Future` khi submit và thu kết quả trước deadline.
- Dùng `CompletionService` để nhận task hoàn tất theo thứ tự completion.
- Với fire-and-forget task, log/metric exception trong wrapper task.
- Khi shutdown, cancel Future chưa chạy và yêu cầu dừng Future đang chạy theo policy.

Một task có thể hoàn tất bằng exception nhưng executor vẫn terminated bình thường. Vì vậy, `awaitTermination() == true` không chứng minh mọi nghiệp vụ thành công. Phải phân biệt executor lifecycle với task outcome.

## 22. Virtual thread executor và executor do framework quản lý

Từ JDK 21, `Executors.newVirtualThreadPerTaskExecutor()` trả về `ExecutorService`; lifecycle của executor vẫn cần được quản lý và task vẫn phải đóng socket, stream, connection hoặc buffer đúng owner. Virtual thread giảm chi phí thread chờ, nhưng không làm database connection, file descriptor, native memory hoặc downstream capacity trở nên vô hạn.

Với executor do framework/container quản lý, dùng lifecycle callback hoặc API shutdown của framework. Không tự tạo thêm hook cạnh tranh hoặc gọi shutdown một executor shared mà framework còn dùng. Xác định rõ component nào là owner và ai chịu trách nhiệm chờ termination.

Từ JDK 19, `ExecutorService` hỗ trợ `AutoCloseable` và có thể dùng với try-with-resources. `close()` thực hiện orderly shutdown và có thể chờ task hoàn tất; nó không cung cấp riêng hai khoảng graceful/forced có thể cấu hình như ví dụ trên. Hãy kiểm tra Javadoc của JDK target và cân nhắc deadline của ứng dụng trước khi dùng `close()` trong lifecycle production. Khi cần phân biệt graceful wait, forced stop và báo cáo timeout, quy trình `shutdown()`/`awaitTermination()`/`shutdownNow()` tường minh dễ kiểm soát hơn.

## 23. Quan sát tiến độ shutdown

Thu thập metrics/log cho từng phase:

| Metric | Ý nghĩa |
|---|---|
| `executor_shutdown_started_total` | Số lần bắt đầu shutdown |
| `executor_is_shutdown` | Executor đã ngừng nhận task mới |
| `executor_is_terminated` | Executor đã kết thúc hoàn toàn |
| `executor_active_at_shutdown` | Số worker active khi bắt đầu shutdown |
| `executor_queue_at_shutdown` | Số task đang chờ |
| `executor_tasks_never_started` | Số task được trả về từ `shutdownNow()` |
| `executor_graceful_wait_duration` | Thời gian drain phase |
| `executor_forced_wait_duration` | Thời gian chờ sau interrupt |
| `executor_termination_timeout_total` | Số lần hết grace period mà chưa terminated |
| `executor_rejected_during_shutdown_total` | Task bị reject khi lifecycle đang dừng |
| `executor_cleanup_failure_total` | Lỗi cleanup của task/resource |
| `executor_tasks_still_running` | Task/worker còn hoạt động sau forced wait |

Log nên có executor name, service/component, shutdown phase, remaining deadline, active count, queue size và task category. Tránh log payload/credential. Với task lâu, thêm operation ID và thời gian bắt đầu để truy ngược owner.

Đối chiếu executor metrics với thread dump, connection pool active/pending, open FD, socket state và resource lease. Nếu executor chưa terminate vì worker chờ connection, nguyên nhân gốc có thể nằm ở pool hoặc downstream thay vì shutdown API.

## 24. Kiểm thử shutdown

Một bộ test cần xác minh cả lifecycle và cleanup:

1. `shutdown()` từ chối task submit mới và cho task đã nhận chạy xong.
2. `awaitTermination()` trả `true` khi mọi task hoàn tất trước deadline.
3. `awaitTermination()` trả `false` khi task vẫn chạy quá timeout.
4. `shutdownNow()` interrupt worker đang chạy và trả task chưa bắt đầu.
5. Task cooperative dừng và cleanup trong `finally` sau interrupt.
6. Task bỏ qua interrupt làm executor chưa terminated; metric/alert được ghi.
7. Task bị reject trước start cleanup reservation ở caller.
8. Task được trả từ `shutdownNow()` cleanup lease đúng một lần.
9. Race giữa task start và cancel-before-start không double release hoặc leak.
10. Interrupt shutdown coordinator khởi chạy forced stop và khôi phục interrupt status.
11. Producer/scheduler dừng trước executor; không có submission mới ngoài ý muốn.
12. Scheduled delayed/periodic policy đúng với nghiệp vụ.
13. HTTP/JDBC/file resource vẫn mở trong graceful drain và đóng sau khi worker xong.
14. Worker blocking I/O có timeout/cancel path và không giữ thread vô hạn.
15. Shutdown hook hoàn tất trong termination grace period giả lập.
16. Shared executor không bị một consumer đơn lẻ shutdown.
17. Soak test nhiều chu kỳ start/stop không tăng thread, FD, connection hoặc buffer.

Dùng `CountDownLatch`, `Phaser` hoặc controllable task để xác định chính xác lúc task bắt đầu, giữ resource, nhận interrupt và cleanup. Tránh chỉ dùng `Thread.sleep()` vì timing test dễ flaky. Test timeout bằng duration ngắn có kiểm soát và xác minh trạng thái `isTerminated()` cùng resource count sau test.

## 25. Những sai lầm thường gặp

- **Gọi shutdown rồi nghĩ executor đã dừng:** shutdown chỉ ngừng nhận task mới và bắt đầu drain. Dùng awaitTermination.
- **Bỏ qua task bị trả về từ shutdownNow():** task chưa chạy có thể giữ reservation bên ngoài. Cleanup bằng ownership hook.
- **Nghĩ shutdownNow giết thread:** nó chỉ best-effort interrupt. Task phải hợp tác hoặc có I/O cancellation.
- **Nuốt InterruptedException:** worker không phản ứng với shutdown. Truyền exception hoặc khôi phục interrupt.
- **Release permit khi caller timeout:** worker vẫn có thể chạy. Owner release sau khi task thật sự kết thúc.
- **Chờ vô hạn:** container có thể SIGKILL process. Dùng graceful/forced grace hữu hạn và deadline tổng.
- **Shutdown executor trước producer:** producer submit task bị reject. Dừng intake/producer trước.
- **Đóng pool trước worker:** task đang dùng connection bị lỗi. Drain/cancel worker rồi đóng shared dependency theo ownership.
- **Gọi awaitTermination từ worker cùng pool:** có thể self-deadlock. Dùng coordinator bên ngoài.
- **Coi terminated là mọi task thành công:** task có thể kết thúc bằng exception. Thu outcome riêng.
- **Shutdown executor shared:** component khác mất khả năng submit. Chỉ owner lifecycle mới shutdown.
- **Không xử lý ScheduledThreadPoolExecutor policy:** delayed/periodic task có thể tiếp tục hoặc giữ queue theo policy. Cấu hình rõ.
- **Dùng timeout mỗi component độc lập:** tổng shutdown vượt platform deadline. Truyền remaining deadline.
- **Dựa vào shutdown hook khi bị SIGKILL:** hook không chạy với SIGKILL/OOM kill. Thu telemetry trước shutdown.

## 26. Checklist shutdown executor

- Đã xác định owner của executor và task producer chưa?
- Đã ngừng intake, listener, message consumer và scheduler trước khi shutdown chưa?
- Task đang chạy có được phép hoàn tất trong graceful period không?
- `shutdown()` đã được gọi trước `awaitTermination()` chưa?
- Graceful wait và forced-stop wait có giới hạn rõ ràng không?
- Tổng thời gian có nằm trong shutdown deadline của service/container không?
- Khi hết hạn, `shutdownNow()` có được gọi và danh sách task chưa bắt đầu có được xử lý không?
- Worker có cooperative interruption, timeout và cleanup `finally` không?
- Task cancel/reject trước start có cleanup reservation không?
- Permit/connection/buffer có được release đúng owner và đúng một lần không?
- Interrupt status của shutdown coordinator có được khôi phục không?
- Shared dependency chỉ đóng sau khi consumer/worker dừng hoặc theo policy rõ ràng không?
- Coordinator có chạy ngoài executor đang chờ termination không?
- Có metrics cho queue, active workers, wait duration, rejection và non-termination không?
- Đã kiểm thử timeout, interrupt, task race, shutdown hook và container grace period chưa?

## 27. Kết luận

`shutdown()` ngừng nhận task mới và cho task đã được nhận tiếp tục chạy; `awaitTermination()` chỉ chờ executor kết thúc trong thời gian tối đa; `shutdownNow()` yêu cầu interrupt worker và trả danh sách task chưa bắt đầu nhưng không cưỡng bức giết thread. Ba thao tác cần được kết hợp theo một policy graceful-then-forced có deadline rõ ràng.

Để shutdown an toàn, dừng producer trước consumer, drain task đã nhận, xử lý task chưa bắt đầu bằng cleanup ownership riêng, và yêu cầu worker phản ứng với interrupt hoặc timeout I/O. Nếu hết forced grace mà executor chưa terminated, thu thập bằng chứng về worker/resource còn giữ và báo trạng thái chưa hoàn tất; đừng coi việc gọi `shutdownNow()` là thành công. Chỉ đóng connection pool, client, allocator và shared resource sau khi task không còn sử dụng chúng hoặc theo một cancellation policy đã định. Tổng thời gian mọi phase phải nằm trong termination grace period của runtime/orchestrator.
