# Đóng executor, pool và tác vụ nền khi ứng dụng dừng

Một ứng dụng Java có thể đang chạy nhiều loại công việc cùng lúc: request handlers, scheduled jobs, message consumers, background workers, tác vụ gửi telemetry, thread pools, connection pools và các client giữ socket. Khi ứng dụng dừng, chỉ kết thúc thread chính là chưa đủ. Những thành phần này cần ngừng nhận công việc mới, hoàn tất hoặc hủy công việc đang chạy, giải phóng tài nguyên theo đúng thứ tự và kết thúc trong một khoảng thời gian có giới hạn.

Shutdown thiếu trật tự có thể gây ra nhiều lỗi: task tiếp tục truy cập database pool đã đóng, scheduler gửi việc vào executor đã dừng, message bị acknowledge trước khi xử lý xong, future không bao giờ hoàn tất, thread không phản hồi interrupt, hoặc native/client resources bị giải phóng trong lúc worker còn sử dụng. Ngược lại, nếu chờ mọi task vô hạn, tiến trình có thể vượt quá thời gian shutdown của container hoặc service manager rồi bị kill.

Bài học thuộc chương **Vòng đời tài nguyên** của module RUNTIME_JVM_RUNTIME. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ và GC đến cơ chế luồng và quản lý tài nguyên; bài này tập trung vào việc đóng executor, pool và tác vụ nền khi ứng dụng dừng, phối hợp graceful shutdown với giới hạn thời gian và bảo đảm ownership rõ ràng.

Sau bài học, bạn có thể:

- Mô tả các giai đoạn quiesce, drain, cancel, terminate và release.
- Phân biệt ExecutorService.shutdown(), shutdownNow() và awaitTermination().
- Viết quy trình two-phase termination có timeout và xử lý InterruptedException đúng cách.
- Thiết kế task có khả năng dừng hợp tác khi nhận interrupt.
- Dừng scheduler và producer trước khi đóng worker executors.
- Đóng database/HTTP/message pools sau khi các task phụ thuộc đã kết thúc.
- Quản lý ScheduledFuture, CompletableFuture và tác vụ định kỳ.
- Hiểu giới hạn của shutdown hooks, daemon threads và ExecutorService.close().
- Đặt shutdown deadline phù hợp với container/orchestrator.
- Kiểm tra shutdown bằng thread dump, metrics, logs và test có kiểm soát.

## 1. Shutdown là một quy trình vòng đời

Shutdown đúng là một chuỗi chuyển trạng thái, không phải một lệnh duy nhất.

~~~mermaid
flowchart TD
    A[RUNNING] --> B[QUIESCING: ngừng nhận việc mới]
    B --> C[DRAINING: hoàn tất việc đã nhận]
    C --> D{Task hoàn tất trong grace window?}
    D -->|Có| F[TERMINATED]
    D -->|Không| E[TERMINATING: interrupt/cancel]
    E --> G{Task đã dừng?}
    G -->|Có| F
    G -->|Không| H[Log trạng thái chưa dừng, bảo toàn dependency]
    F --> I[RELEASING: đóng pool/client/resources]
    I --> J[CLOSED]
~~~

Các bước thường là:

1. **Quiesce:** dừng nhận request hoặc message mới; báo cho các producer không tạo thêm task.
2. **Stop producers:** hủy lịch chạy định kỳ, ngừng polling, ngừng background loops và đóng admission gates.
3. **Drain:** cho các task đã được nhận hoàn tất trong một khoảng thời gian.
4. **Terminate:** nếu hết thời gian, yêu cầu hủy task và gửi interrupt cho worker threads.
5. **Verify:** kiểm tra executor và worker đã thực sự kết thúc hay chưa.
6. **Release:** đóng client, connection pool, native resources và các dependency sau khi không còn task sử dụng.
7. **Report:** ghi lại task còn tồn, thời gian shutdown, lỗi close và trạng thái cuối.

Thứ tự có ý nghĩa vì các thành phần thường phụ thuộc lẫn nhau. Worker có thể cần database connection, HTTP client hoặc message producer để hoàn tất công việc. Nếu đóng pool trước khi worker dừng, task đang chạy có thể lỗi giữa chừng.

## 2. Phân biệt executor, pool và background task

Các từ “pool” và “executor” thường bị dùng lẫn nhau, nhưng chúng quản lý các loại tài nguyên khác nhau.

| Thành phần | Quản lý | Ví dụ | Công việc shutdown |
|---|---|---|---|
| Executor/thread pool | Worker threads và hàng đợi task | ThreadPoolExecutor, fixed thread pool | Ngừng nhận task, drain hoặc cancel, chờ worker kết thúc. |
| Scheduler | Lịch và worker chạy task định kỳ | ScheduledThreadPoolExecutor | Hủy future định kỳ, ngừng lịch mới, chờ task đang chạy. |
| Connection pool | Kết nối tới dịch vụ ngoài | JDBC pool, Redis pool | Ngừng cấp kết nối mới và đóng theo contract của pool. |
| Client pool | Socket, event loops, connection managers | HTTP client, messaging client | Ngừng nhận operation, chờ operation hoàn tất, đóng transport. |
| Background worker | Vòng lặp xử lý công việc | Queue consumer, file watcher | Ngừng polling, xử lý/hoàn trả công việc dở dang, kết thúc loop. |
| Buffer/resource pool | Buffer hoặc native handles | Direct buffer pool, native handle pool | Ngừng cấp lease, chờ lease đang dùng, giải phóng/recycle. |

Executor shutdown không tự động đóng database pool hay HTTP client. Tương tự, đóng connection pool không tự dừng thread đang cố lấy connection. Mỗi abstraction có contract riêng; cần xác định rõ ai sở hữu và ai gọi close.

## 3. Thứ tự shutdown theo dependency graph

Nguyên tắc hữu ích là dừng consumer trước dependency mà consumer cần, rồi giải phóng dependency sau cùng.

Ví dụ:

~~~mermaid
flowchart BT
    DB[Database pool]
    HTTP[HTTP client]
    WORKERS[Worker executor]
    SCHED[Scheduler]
    PRODUCERS[Scheduled/background producers]
    INGRESS[HTTP/message ingress]
    INGRESS --> PRODUCERS
    PRODUCERS --> SCHED
    SCHED --> WORKERS
    WORKERS --> DB
    WORKERS --> HTTP
~~~

Một thứ tự phổ biến:

1. Đánh dấu application đang stopping và từ chối request mới.
2. Ngừng message polling hoặc producer tạo task mới.
3. Hủy scheduled jobs và chờ scheduler dừng.
4. Drain worker executor.
5. Nếu cần, cancel task còn lại và interrupt worker.
6. Khi worker đã dừng, đóng HTTP client, database pool, message clients và các dependency.
7. Flush metrics/logs và hoàn tất lifecycle.

Thứ tự thực tế phải theo dependency của ứng dụng. Nếu scheduler chỉ ghi metrics và không dùng worker pool, có thể đóng độc lập. Nếu một client phụ thuộc event loop riêng, cần dừng operation trên client trước khi đóng event loop. Hãy vẽ dependency graph thay vì áp dụng một danh sách cố định cho mọi ứng dụng.

### 3.1. Ngừng nhận việc mới trước khi drain

Nếu ingress vẫn nhận request trong khi executor đang shutdown, các lần submit mới có thể bị từ chối. Điều này dễ tạo lỗi 500, retry storm hoặc task bị bỏ sót.

Quiesce cần có một tín hiệu rõ ràng:

- Load balancer/readiness probe ngừng gửi traffic.
- HTTP server ngừng nhận request mới hoặc chuyển sang chế độ draining.
- Message consumer dừng poll hoặc pause partitions.
- Producer/background scheduler ngừng enqueue công việc.
- API nội bộ từ chối task mới khi trạng thái application không còn RUNNING.

Việc từ chối task cần có semantics rõ ràng: trả lỗi retryable, persist vào queue hoặc để upstream retry theo chính sách. Không nên âm thầm bỏ task.

### 3.2. Dừng producer trước consumer

Scheduler, timer và background loop thường tạo task cho worker executor. Hãy dừng producer trước để hàng đợi không tiếp tục tăng trong lúc drain.

Nếu producer và worker dùng chung executor, không để một task trong executor tự chờ executor đó terminate; điều này có thể tạo self-deadlock. Một coordinator thread riêng nên điều phối shutdown.

## 4. Ba thao tác chính của ExecutorService

Java ExecutorService cung cấp ba phương thức thường dùng để điều khiển shutdown.

| API | Tác dụng | Có interrupt task đang chạy? |
|---|---|---|
| shutdown() | Ngừng nhận task mới; task đã submit tiếp tục được thực thi. | Không. |
| shutdownNow() | Cố gắng dừng task đang chạy bằng interrupt và trả về các task đang chờ chưa bắt đầu. | Có gửi interrupt tới worker threads; task phải hợp tác. |
| awaitTermination(timeout, unit) | Chờ executor kết thúc sau shutdown. | Không tự gửi interrupt. |

### 4.1. shutdown()

~~~java
executor.shutdown();
~~~

Phương thức này không chờ worker hoàn tất. Nó chuyển executor sang trạng thái shutdown và từ chối task mới. Các task đã được submit trước đó được phép chạy đến hết.

Sau khi gọi shutdown:

- isShutdown() trả về true.
- isTerminated() chỉ trả về true khi mọi task đã hoàn tất và executor kết thúc.
- Task mới submit thường bị từ chối bằng RejectedExecutionException.

### 4.2. shutdownNow()

~~~java
List<Runnable> neverStarted = executor.shutdownNow();
~~~

Đây là yêu cầu dừng mạnh hơn nhưng không phải lệnh kill thread. Executor cố gắng interrupt các worker đang chạy và trả lại những task đang chờ chưa được bắt đầu.

Điều đó có nghĩa:

- Task đang chạy có thể kết thúc nếu kiểm tra interrupt hoặc đang ở blocking operation có phản hồi interrupt.
- Task bỏ qua interrupt có thể tiếp tục chạy.
- Native call, I/O hoặc thư viện bên thứ ba có thể không phản hồi interrupt đúng hạn.
- Task nằm trong queue có thể không được thực thi; nếu là FutureTask, caller có thể cần cancel để future không ở trạng thái pending mãi.

### 4.3. awaitTermination()

~~~java
boolean stopped = executor.awaitTermination(10, TimeUnit.SECONDS);
~~~

Phương thức chờ tối đa khoảng thời gian chỉ định. Nó trả true khi executor đã terminate, false khi hết timeout mà executor vẫn chưa kết thúc. Nó chỉ có ý nghĩa sau khi đã gọi shutdown hoặc shutdownNow.

Không chờ vô hạn trong shutdown path của service. Dùng deadline hữu hạn và ghi log nếu executor chưa dừng.

## 5. Two-phase termination có giới hạn thời gian

Một pattern thường dùng là graceful shutdown trước, sau đó forced shutdown nếu hết thời gian.

~~~java
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class ExecutorsShutdown {
    private ExecutorsShutdown() {}

    public static boolean stop(
            ExecutorService executor,
            long gracefulSeconds,
            long forcedSeconds) {

        executor.shutdown();

        try {
            if (executor.awaitTermination(gracefulSeconds, TimeUnit.SECONDS)) {
                return true;
            }

            List<Runnable> pending = executor.shutdownNow();
            cancelNeverStarted(pending);

            if (executor.awaitTermination(forcedSeconds, TimeUnit.SECONDS)) {
                return true;
            }

            return false;
        } catch (InterruptedException interrupted) {
            List<Runnable> pending = executor.shutdownNow();
            cancelNeverStarted(pending);
            Thread.currentThread().interrupt();
            return false;
        }
    }

    private static void cancelNeverStarted(List<Runnable> pending) {
        for (Runnable task : pending) {
            if (task instanceof Future<?>) {
                ((Future<?>) task).cancel(false);
            }
        }
    }
}
~~~

Pattern trên thực hiện:

1. Gọi shutdown để ngừng nhận task mới.
2. Chờ task đang chạy và task đã xếp hàng hoàn tất trong graceful window.
3. Nếu hết thời gian, gọi shutdownNow để gửi interrupt và lấy task chưa bắt đầu.
4. Cancel các Future còn nằm trong queue để caller không chờ chúng mãi.
5. Chờ thêm một forced window.
6. Trả false nếu executor vẫn chưa terminate.

Nếu thread điều phối shutdown bị interrupt, code yêu cầu shutdownNow, khôi phục interrupt status và báo chưa thể xác nhận executor đã dừng.

### 5.1. Vì sao khôi phục interrupt status?

Các blocking methods như awaitTermination có thể ném InterruptedException và clear interrupt status khi ném. Nếu tầng hiện tại không xử lý interruption bằng một cơ chế khác, cần gọi:

~~~java
Thread.currentThread().interrupt();
~~~

Việc khôi phục flag cho phép tầng gọi cao hơn biết thread đã bị interrupt và quyết định dừng tiếp. Nuốt exception hoặc tiếp tục chờ như chưa có gì xảy ra sẽ làm mất tín hiệu shutdown.

### 5.2. Kết quả false phải được xử lý

Nếu helper trả false, không nên giả định worker đã dừng. Ghi lại:

- Executor nào chưa terminate.
- Số active threads và queue size nếu có.
- Task names/IDs còn hoạt động.
- Thời gian graceful và forced đã dùng.
- Interrupt có được gửi không.

Nếu task còn chạy đang sử dụng database/client/native buffer, không đóng dependency đó một cách mù quáng. Có thể cần giữ dependency cho đến khi process teardown, hoặc tiếp tục điều tra task không hợp tác. Việc bỏ qua task có thể làm hỏng dữ liệu hoặc gây use-after-close.

## 6. Thiết kế task có thể dừng hợp tác

Shutdown chỉ hiệu quả nếu task có thể phản hồi cancellation. Interrupt là tín hiệu yêu cầu dừng, không phải cưỡng chế kết thúc.

Một background loop nên kiểm tra interrupt và thoát có kiểm soát:

~~~java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

public final class QueueWorker implements Runnable {
    private final BlockingQueue<String> queue;

    public QueueWorker(BlockingQueue<String> queue) {
        this.queue = queue;
    }

    @Override
    public void run() {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                String item = queue.poll(250, TimeUnit.MILLISECONDS);
                if (item == null) {
                    continue;
                }

                process(item);
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        } finally {
            releaseWorkerResources();
        }
    }

    private void process(String item) {
        // Xử lý một item; operation dài cần timeout/cancellation riêng.
    }

    private void releaseWorkerResources() {
        // Đóng resource chỉ thuộc quyền sở hữu của worker này.
    }
}
~~~

Khi poll bị interrupt, InterruptedException được ném và interrupt status bị clear; catch block khôi phục flag rồi thoát khỏi loop. finally luôn chạy để giải phóng resource thuộc quyền sở hữu của worker.

### 6.1. Không nuốt InterruptedException

Mẫu sai:

~~~java
try {
    Thread.sleep(1000);
} catch (InterruptedException ignored) {
    // Tiếp tục vòng lặp như bình thường.
}
~~~

Nếu task tiếp tục chạy, shutdownNow có thể không bao giờ làm executor terminate. Mẫu phù hợp hơn là thoát hoặc truyền interruption lên:

~~~java
try {
    Thread.sleep(1000);
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Nếu method có thể khai báo throws InterruptedException, thường nên để exception truyền lên tầng gọi để tầng đó quyết định cleanup.

### 6.2. Interrupt không thay thế timeout

Không phải mọi operation đều interruptible. Ví dụ:

- Native method có thể không kiểm tra interrupt.
- Một số thư viện I/O dùng timeout riêng.
- Driver hoặc client bên thứ ba có thể có cancellation semantics riêng.
- Một task có thể bị kẹt trong lock hoặc chờ resource không có deadline.

Đặt connect timeout, read timeout, query timeout và deadline cho remote calls. Với native operation, cần API cancellation/completion của thư viện native; không free buffer trong lúc native call vẫn chạy.

### 6.3. Cleanup phải idempotent

Task có thể bị dừng sau một phần công việc. Cleanup cần an toàn khi:

- Đã release một resource trước đó.
- Một phần initialization thất bại.
- Cancellation đến giữa workflow.
- close được gọi lặp lại.

Dùng try-with-resources cho resource có lexical scope; với resource chia sẻ, dùng state/ownership protocol để bảo đảm close đúng một lần.

## 7. Dừng ScheduledExecutorService và tác vụ định kỳ

Scheduler là producer của task. Nếu chỉ shutdown worker executor mà scheduler vẫn chạy, scheduler có thể tiếp tục submit task và nhận RejectedExecutionException.

Với ScheduledThreadPoolExecutor, có thể cấu hình rõ hành vi khi shutdown:

~~~java
ScheduledThreadPoolExecutor scheduler = new ScheduledThreadPoolExecutor(2);
scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);
~~~

Hai policy trên thể hiện ý định không chạy các delayed tasks hoặc periodic tasks tiếp tục sau shutdown. Hãy kiểm tra API/JDK đang dùng và chọn policy phù hợp nếu một số delayed tasks cần được drain.

Giữ ScheduledFuture để hủy lịch:

~~~java
ScheduledFuture<?> refresh = scheduler.scheduleWithFixedDelay(
        this::refreshCache,
        0,
        30,
        TimeUnit.SECONDS);

// Khi bắt đầu shutdown:
refresh.cancel(false);
scheduler.shutdown();
~~~

cancel(false) ngăn các lần chạy tiếp theo nhưng để lần chạy hiện tại hoàn tất. cancel(true) có thể interrupt thread đang chạy task; chỉ dùng khi task hỗ trợ interruption và cleanup đúng cách.

Sau khi cancel lịch, vẫn cần awaitTermination để xác nhận scheduler đã dừng. Hủy future không tự động bảo đảm một task đang chạy đã kết thúc.

### 7.1. Đừng để scheduled task tạo backlog vô hạn

Nếu task chạy lâu hơn chu kỳ, lịch có thể tạo áp lực hoặc làm task bị chồng lấn tùy loại schedule/API. Khi shutdown, cần xác định:

- Task hiện tại có cần hoàn tất không?
- Delayed executions có cần bỏ không?
- Periodic task có đang submit công việc sang executor khác không?
- Task đã enqueue có cần drain hay cancel?

Không đóng executor downstream trước khi scheduler đã ngừng submit.

## 8. Quản lý CompletableFuture và task bất đồng bộ

Khi dùng CompletableFuture, hãy truyền executor do application sở hữu nếu cần kiểm soát lifecycle:

~~~java
CompletableFuture<Result> result =
        CompletableFuture.supplyAsync(this::compute, workerExecutor);
~~~

Các overload async không nhận executor có thể dùng ForkJoinPool.commonPool() hoặc executor mặc định theo API. Nếu application cần quản lý shutdown riêng, truyền executor tường minh giúp biết task thuộc pool nào.

### 8.1. Cancellation không bảo đảm task đã dừng

Với CompletableFuture, tham số mayInterruptIfRunning của cancel(boolean) không điều khiển interrupt cho computation đang chạy. Cancellation thay đổi trạng thái future; underlying computation có thể vẫn tiếp tục nếu không có cancellation protocol riêng.

Nếu cần dừng task thật sự:

- Giữ handle tới operation/task.
- Thiết kế cooperative cancellation token hoặc interrupt-aware task.
- Dùng timeout cho I/O/native operations.
- Chờ completion hoặc xác nhận cancellation trước khi đóng dependency.

### 8.2. Theo dõi task đang hoạt động

Một service có thể duy trì registry các task quan trọng để:

- Ngừng nhận task mới.
- Gọi cancel theo policy.
- Chờ completion trong shutdown deadline.
- Ghi log task còn pending.

Không giữ registry vô hạn; remove completed tasks và giới hạn số future được theo dõi. Với message processing, persist/requeue công việc chưa hoàn tất theo semantics của broker thay vì chỉ giữ trong bộ nhớ.

## 9. Connection pool, HTTP client và messaging client

Executor quản lý task; pool/client quản lý tài nguyên mà task sử dụng. Đóng các pool này sau khi consumer/worker đã dừng.

### 9.1. Database connection pool

Một quy trình thường là:

1. Ngừng nhận request/job mới cần database.
2. Chờ transaction và query đang chạy hoàn tất trong deadline.
3. Dừng worker có thể lấy connection mới.
4. Đóng datasource/pool theo contract của implementation.
5. Ghi lại transaction còn mở hoặc connection leak nếu pool cung cấp metrics.

Không giả định mọi pool close đều chờ active borrowers. Một số implementation có thể đóng idle connections, chặn acquisition mới hoặc xử lý active connections theo policy riêng. Đọc contract của pool được dùng.

### 9.2. HTTP client và connection manager

Ngừng tạo outbound requests mới, chờ requests đang chạy hoặc cancel chúng theo deadline, rồi đóng client/connection manager/event loops nếu application sở hữu chúng.

Nếu client dùng chung giữa nhiều component, chỉ component owner mới nên close. Một consumer không sở hữu shared client không được tự đóng nó khi dừng.

### 9.3. Message consumers và producers

Với consumer:

- Pause/stop polling để không nhận message mới.
- Hoàn tất hoặc hủy processing đang chạy.
- Commit offset/ack sau khi xử lý thành công theo semantics broker.
- Requeue/nack hoặc để visibility timeout xử lý message chưa hoàn tất.
- Đóng consumer sau khi workers không còn sử dụng nó.

Với producer:

- Ngừng nhận publish requests mới.
- Flush buffered messages trong deadline.
- Chờ broker acknowledgement nếu contract yêu cầu.
- Đóng producer/client sau khi flush thành công hoặc deadline hết.

Không acknowledge message trước khi side effect được commit nếu điều đó có thể làm mất công việc khi process bị dừng.

### 9.4. Đóng theo thứ tự dependency ngược

Nếu worker dùng HTTP client và database pool, hãy dừng worker trước rồi đóng các dependency. Nếu client dùng event loop riêng, đóng client theo thứ tự mà API của nó yêu cầu. Resource được chia sẻ cần có một owner rõ ràng để tránh component này đóng tài nguyên trong khi component khác vẫn dùng.

## 10. Ví dụ coordinator đóng scheduler, workers và dependencies

Ví dụ dưới đây minh họa một coordinator đơn giản. Giả định scheduler tạo task cho worker executor; workers sử dụng hai dependency được truyền vào. Application đã ngừng ingress trước khi gọi close.

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.ScheduledThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ApplicationResources implements AutoCloseable {
    private final ScheduledThreadPoolExecutor scheduler;
    private final ExecutorService workers;
    private final AutoCloseable httpClient;
    private final AutoCloseable databasePool;
    private final ScheduledFuture<?> maintenanceTask;
    private final AtomicBoolean closing = new AtomicBoolean();

    public ApplicationResources(
            ScheduledThreadPoolExecutor scheduler,
            ExecutorService workers,
            AutoCloseable httpClient,
            AutoCloseable databasePool,
            ScheduledFuture<?> maintenanceTask) {
        this.scheduler = scheduler;
        this.workers = workers;
        this.httpClient = httpClient;
        this.databasePool = databasePool;
        this.maintenanceTask = maintenanceTask;
    }

    @Override
    public void close() {
        if (!closing.compareAndSet(false, true)) {
            return;
        }

        scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
        scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);

        // Ngừng producer định kỳ trước khi dừng executor downstream.
        if (maintenanceTask != null) {
            maintenanceTask.cancel(false);
        }

        boolean schedulerStopped =
                ExecutorsShutdown.stop(scheduler, 5, 3);
        boolean workersStopped =
                ExecutorsShutdown.stop(workers, 20, 5);

        if (!schedulerStopped || !workersStopped) {
            System.err.println(
                    "Shutdown incomplete: schedulerStopped=" + schedulerStopped
                            + ", workersStopped=" + workersStopped);
            // Các task có thể vẫn dùng dependencies. Không close chúng mù quáng.
            return;
        }

        // Đóng theo dependency order; ví dụ này giả định workers dùng cả hai.
        closeQuietly(httpClient);
        closeQuietly(databasePool);
    }

    private static void closeQuietly(AutoCloseable resource) {
        try {
            resource.close();
        } catch (Exception failure) {
            System.err.println("Resource close failed: " + failure);
        }
    }
}
~~~

Coordinator gọi helper two-phase termination ở phần trước. Nếu scheduler hoặc workers chưa terminate, nó ghi nhận trạng thái chưa hoàn tất và không đóng dependencies mà task có thể vẫn đang sử dụng. Trong ứng dụng thực tế, có thể chia resource thành các nhóm độc lập để đóng những resource không liên quan đến task còn chạy.

Ví dụ dùng System.err chỉ để minh họa; production nên dùng logger có thể flush trong shutdown path. Coordinator cũng cần được gọi từ lifecycle manager riêng, không nên gọi từ một worker đang nằm trong chính executor mà nó chờ.

## 11. ExecutorService.close() và khác biệt phiên bản Java

Từ Java 19, ExecutorService triển khai AutoCloseable. Có thể dùng try-with-resources:

~~~java
try (ExecutorService executor = Executors.newFixedThreadPool(4)) {
    executor.submit(this::work);
}
~~~

close() bắt đầu orderly shutdown và chờ task đã submit hoàn tất. Vì vậy, close() có thể chờ không giới hạn nếu task bị kẹt. Nếu thread gọi close bị interrupt trong lúc chờ, contract của ExecutorService.close() sẽ chuyển sang hành vi tương tự shutdownNow và tiếp tục chờ các task kết thúc; thread được đánh dấu interrupt khi phương thức trả về.

Điều đó tiện cho scope ngắn và task có thời lượng kiểm soát được. Với application shutdown cần deadline rõ ràng, explicit shutdown/awaitTermination/shutdownNow thường giúp kiểm soát từng giai đoạn tốt hơn.

Trên Java 8–17, ExecutorService chưa có close() theo contract AutoCloseable của Java 19; dùng shutdown và awaitTermination. Luôn xác nhận source/target JDK của dự án.

## 12. Virtual-thread executors và common pool

### 12.1. Virtual-thread-per-task executor

Java 21 cung cấp Executors.newVirtualThreadPerTaskExecutor(). Executor này tạo virtual thread cho từng task và vẫn là ExecutorService do application sở hữu:

~~~java
ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor();
try {
    executor.submit(this::callRemoteService);
} finally {
    ExecutorsShutdown.stop(executor, 10, 5);
}
~~~

Virtual threads nhẹ hơn platform threads, nhưng task vẫn có thể giữ socket, connection, direct buffer hoặc lock. Shutdown vẫn cần ngừng nhận task mới, cancel/chờ task đang chạy và đóng downstream resources đúng thứ tự. Không để số lượng task vô hạn chỉ vì virtual thread rẻ hơn.

Nếu task bị block trong operation không có timeout/cancellation, executor vẫn có thể không terminate đúng deadline.

### 12.2. ForkJoinPool.commonPool()

ForkJoinPool.commonPool() là pool dùng chung ở cấp process/runtime cho nhiều API. Application thông thường không sở hữu pool này và không nên shutdown nó khi một component riêng dừng.

Nếu component cần lifecycle độc lập, tạo executor riêng và truyền tường minh vào API async. Đừng đóng global common pool trong shutdown hook của một module.

## 13. Shutdown hooks của JVM

Có thể đăng ký hook để điều phối cleanup khi JVM bắt đầu shutdown:

~~~java
Runtime.getRuntime().addShutdownHook(
        new Thread(applicationResources::close, "application-shutdown"));
~~~

Shutdown hook hữu ích như lớp bảo vệ cuối cùng, nhưng không thay thế lifecycle management của server/framework.

### 13.1. Giới hạn của shutdown hook

- Nhiều hooks có thể chạy đồng thời; không dựa vào thứ tự đăng ký để suy ra thứ tự thực thi.
- Hook không được bảo đảm chạy khi process bị kill cưỡng bức, máy bị crash hoặc JVM dùng Runtime.halt().
- Hook có thể bị chặn nếu chờ resource vô hạn hoặc chờ một hook khác.
- Không gọi System.exit() bên trong hook.
- Không đăng ký quá nhiều hook độc lập cùng đóng các shared resources.

Tốt hơn là có một shutdown coordinator duy nhất điều phối dependency order. Hook chỉ gọi coordinator đó; framework lifecycle callback có thể là nơi phù hợp hơn khi application server đã cung cấp lifecycle.

### 13.2. Daemon threads không phải giải pháp cleanup

Daemon threads không ngăn JVM kết thúc khi không còn non-daemon threads. Nhưng JVM có thể kết thúc mà daemon task chưa hoàn tất, không flush dữ liệu và không đóng resource đúng cách.

Đánh dấu thread là daemon không thay thế shutdown protocol. Dùng daemon chỉ khi công việc thực sự có thể bị bỏ dở mà không làm hỏng dữ liệu hoặc tài nguyên.

## 14. Shutdown deadline và container/orchestrator

Container orchestrator hoặc service manager thường gửi tín hiệu dừng trước, rồi chờ một grace period; sau thời gian đó process có thể bị kill cưỡng bức. JVM shutdown hooks cần hoàn tất trước khi deadline bên ngoài hết.

Hãy chia ngân sách thời gian:

| Giai đoạn | Ví dụ ngân sách | Mục tiêu |
|---|---:|---|
| Quiesce ingress | 3 giây | Ngừng nhận request/message mới. |
| Stop scheduler/producers | 3 giây | Không enqueue thêm task. |
| Drain workers | 15 giây | Hoàn tất task đang chạy và queue quan trọng. |
| Forced cancellation | 5 giây | Interrupt/cancel task còn lại. |
| Close dependencies | 3 giây | Đóng client/pool và flush. |
| Final logs/metrics | 1 giây | Ghi trạng thái shutdown. |

Đây chỉ là ví dụ chia ngân sách, không phải giá trị khuyến nghị chung. Tổng thời gian phải thấp hơn grace period của platform và chừa headroom cho scheduling, logging, hook coordination và process exit.

### 14.1. Deadline lồng nhau

Nếu application có deadline tổng 30 giây, đừng để từng executor tự chờ 30 giây nối tiếp. Ba executor mỗi executor chờ 30 giây có thể làm shutdown vượt xa deadline.

Nên tính một absolute deadline hoặc chia budget từ coordinator. Mỗi bước dùng phần thời gian còn lại:

~~~java
long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(25);

long remainingNanos = deadline - System.nanoTime();
if (remainingNanos > 0) {
    executor.awaitTermination(remainingNanos, TimeUnit.NANOSECONDS);
}
~~~

System.nanoTime() phù hợp đo elapsed time vì không phụ thuộc wall clock bị điều chỉnh. Khi dùng deadline chung, các component không tiêu hết budget của component sau.

### 14.2. Không chờ vô hạn trong hook

Một task treo có thể khiến shutdown hook không kết thúc trước grace period của container. Hãy đặt timeout cho executor, network, database và flush operations; khi hết deadline, ghi rõ việc nào chưa hoàn tất để có thể điều tra.

## 15. Queue draining và tính toàn vẹn dữ liệu

Shutdown không chỉ là đóng thread. Nếu task đại diện cho công việc cần bền vững, phải xác định nơi công việc đang được lưu.

### 15.1. In-memory queue

Task chỉ nằm trong memory có thể mất khi process bị kill. Có thể drain queue trong graceful window, nhưng không thể bảo đảm durability nếu node chết trước khi task hoàn tất.

### 15.2. Durable broker

Với Kafka, RabbitMQ hoặc broker khác, dùng semantics acknowledgement/offset phù hợp:

- Dừng fetch/poll mới.
- Cho in-flight messages hoàn tất trong deadline.
- Commit/ack sau khi xử lý thành công.
- Message chưa xử lý được để lại hoặc requeue theo contract broker.
- Đóng consumer sau khi workers không còn dùng consumer resources.

Không commit offset/ack toàn bộ message chỉ vì shutdown bắt đầu.

### 15.3. Flush producer

Producer có thể giữ batch trong buffer. Nếu cần bảo đảm gửi, gọi flush với deadline và kiểm tra acknowledgement/result trước khi close. Nếu flush timeout, log số message pending và policy xử lý; không giả định close tự bảo đảm delivery.

## 16. RejectedExecutionException và task bị từ chối

Sau khi executor shutdown, task submit mới có thể bị từ chối. Điều này là một phần của lifecycle, không nhất thiết là lỗi JVM.

Ứng dụng cần quyết định:

- Từ chối request mới với response retryable.
- Persist task để xử lý sau restart.
- Requeue message.
- Chuyển công việc sang một executor còn sống nếu dependency và deadline cho phép.

Không dùng rejection handler âm thầm bỏ task quan trọng. Ví dụ CallerRunsPolicy chạy task trên thread submit khi executor còn hoạt động, nhưng khi executor đã shutdown, policy không chạy task và có thể bỏ nó. Hãy hiểu rejection policy thực tế của ThreadPoolExecutor và kiểm thử trong shutdown state.

## 17. Những anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ gọi shutdown() rồi thoát | Task có thể chưa hoàn tất khi dependency bị đóng hoặc process kết thúc. | awaitTermination trong deadline. |
| Chỉ gọi shutdownNow() ngay lập tức | Công việc đang chạy bị interrupt dù còn có thể drain an toàn. | Graceful phase trước, forced phase sau. |
| Chờ awaitTermination vô hạn | Shutdown treo và vượt grace period. | Timeout hữu hạn và deadline tổng. |
| Đóng database pool trước executor | Task đang chạy mất dependency. | Dừng worker trước, đóng pool sau. |
| Để scheduler chạy sau khi worker shutdown | Scheduled tasks liên tục bị reject. | Cancel schedule và stop scheduler trước. |
| Nuốt InterruptedException | Worker không phản hồi shutdown. | Thoát hoặc khôi phục interrupt status. |
| Dùng daemon thread để “tự cleanup” | JVM có thể bỏ task khi thoát. | Lifecycle và close rõ ràng. |
| Gọi shutdown từ chính worker đang chờ pool | Có thể tự chờ chính mình và deadlock. | Coordinator bên ngoài executor. |
| Đóng shared client từ component không sở hữu | Component khác đang dùng client bị lỗi. | Ownership một nơi, consumer chỉ release lease. |
| Cancel CompletableFuture rồi cho rằng task đã dừng | Underlying computation có thể vẫn chạy. | Cooperative cancellation và chờ completion. |
| Acknowledge message trước khi xử lý xong | Có thể mất message khi process dừng. | Ack/commit sau success theo broker semantics. |
| Dùng nhiều shutdown hooks đóng cùng resource | Race và double-close. | Một coordinator idempotent. |
| Mỗi executor chờ full timeout riêng | Tổng shutdown vượt deadline. | Chia sẻ absolute deadline. |

## 18. Quan sát và kiểm thử shutdown

Shutdown cũng cần được quan sát như một hoạt động runtime bình thường.

### 18.1. Metrics nên có

- Số request/message đang in-flight khi bắt đầu shutdown.
- Executor active count, queue size và completed task count.
- Số scheduled futures bị cancel.
- Thời gian drain và thời gian forced termination.
- Số task còn pending sau deadline.
- Số connection/lease còn active trước khi close pool.
- Kết quả flush/ack của producer.
- Số resource close thành công/thất bại.

Không ghi payload hoặc credential nhạy cảm trong log shutdown. Dùng task ID và resource names an toàn để điều tra.

### 18.2. Thread dump

Nếu executor không terminate, lấy thread dump trong môi trường có thể thực hiện để xem:

- Worker đang chạy task nào.
- Thread đang BLOCKED, WAITING hay TIMED_WAITING.
- Có deadlock hoặc lock contention không.
- Thread có ở native method hoặc blocking I/O không.
- Có worker đang chờ queue/resource đã đóng không.

Thread dump là snapshot tại một thời điểm. Có thể cần nhiều dump cách nhau một khoảng ngắn để biết thread có tiến triển hay bị treo.

### 18.3. JFR

Java Flight Recorder có thể giúp xem thread activity, CPU samples, monitor contention, socket/file I/O và các runtime events tùy JDK/profile. Dùng recording trước và trong shutdown test để xác định task nào chiếm thời gian.

JFR event names/fields phụ thuộc JDK. Xem metadata của recording trước khi viết filter hoặc kết luận.

### 18.4. Test các tình huống dừng

Tạo integration tests hoặc test harness để kiểm tra:

1. Shutdown khi không có task.
2. Shutdown khi queue có task đang chờ.
3. Shutdown khi task đang xử lý bình thường.
4. Task bị interrupt trong blocking call.
5. Task bỏ qua interrupt và vượt forced timeout.
6. Scheduler đang chạy periodic task.
7. Producer đang submit task trong lúc quiesce.
8. Database/HTTP dependency bị đóng trong thứ tự đúng.
9. Flush/ack timeout.
10. Coordinator close được gọi hai lần.
11. Thread điều phối bị interrupt.
12. Process dừng sát deadline của container.

Kiểm tra cả dữ liệu: không mất message đã ack, không xử lý trùng ngoài semantics cho phép, không để transaction nửa chừng và không dùng resource sau close.

## 19. Quy trình triển khai shutdown cho một service

1. **Liệt kê resource owners:** executor, scheduler, connection pools, clients, message consumers, direct/native resources.
2. **Vẽ dependency graph:** task nào dùng resource nào; component nào tạo task cho component khác.
3. **Định nghĩa application states:** RUNNING, QUIESCING, DRAINING, TERMINATING, CLOSED.
4. **Đóng admission:** ngừng nhận request/message/job mới và xác định semantics retry/requeue.
5. **Dừng producers:** cancel periodic tasks, stop polling và background loops.
6. **Drain workers:** chờ task hoàn tất trong phần deadline được cấp.
7. **Force terminate:** shutdownNow, cancel queued futures và gửi interrupt khi hết grace period.
8. **Verify termination:** kiểm tra executor/task thực sự đã kết thúc.
9. **Close dependencies:** chỉ đóng resource mà không còn active consumer; theo reverse dependency order.
10. **Flush/report:** hoàn tất message/metrics/log flush trong budget.
11. **Test timeout/failure paths:** đặc biệt task không interruptible và resource close thất bại.
12. **Đo lại:** shutdown duration, pending tasks, dropped/requeued messages và process exit time.

## 20. Checklist review shutdown code

- Application có ngừng nhận công việc mới trước khi shutdown executor không?
- Scheduler/producers có dừng trước worker executor không?
- Task queue có policy drain/cancel rõ ràng không?
- Có graceful timeout và forced timeout không?
- Có xử lý InterruptedException và khôi phục interrupt status không?
- Task có kiểm tra interrupt hoặc cancellation token không?
- I/O/database/native calls có timeout riêng không?
- CompletableFuture cancellation có được hiểu đúng không?
- Common pool có bị component không sở hữu shutdown nhầm không?
- Connection/client pools có đóng sau khi consumers kết thúc không?
- Shared resource có một owner duy nhất không?
- Resource close có idempotent và có log failure không?
- Shutdown hook có coordinator duy nhất và deadline hữu hạn không?
- Tổng deadline có thấp hơn grace period của platform không?
- Có metrics/thread dump/JFR để điều tra shutdown chậm không?
- Có test cho message durability, interruption, timeout và double close không?

## 21. Tự kiểm tra

**Tình huống 1:** Sau khi gọi shutdown(), executor vẫn có active threads. Đây có phải lỗi không?

**Gợi ý:** Không nhất thiết. shutdown() chỉ ngừng nhận task mới và cho task đã submit hoàn tất; dùng awaitTermination để chờ.

**Tình huống 2:** shutdownNow() đã được gọi nhưng executor không terminate. Vì sao?

**Gợi ý:** Task có thể bỏ qua interrupt, kẹt trong native/I/O call hoặc chờ resource không có timeout. Interrupt là yêu cầu hợp tác, không phải kill thread.

**Tình huống 3:** Scheduler submit task vào worker executor sau khi worker đã shutdown. Cần sửa thứ tự nào?

**Gợi ý:** Cancel scheduled futures và dừng scheduler/producer trước khi shutdown worker executor.

**Tình huống 4:** Một task bắt InterruptedException rồi tiếp tục loop. Điều gì xảy ra?

**Gợi ý:** Task có thể không phản hồi shutdown và khiến executor không terminate. Hãy thoát hoặc khôi phục interrupt status.

**Tình huống 5:** Database pool được đóng trước khi worker kết thúc. Rủi ro là gì?

**Gợi ý:** Worker đang chạy có thể mất connection, query hoặc transaction giữa chừng. Drain worker trước rồi đóng dependency.

**Tình huống 6:** CompletableFuture.cancel(true) trả true. Có thể chắc chắn native operation đã dừng không?

**Gợi ý:** Không. Future state cancellation không bảo đảm underlying native work bị interrupt. Cần cancellation/completion contract của operation.

**Tình huống 7:** Một component muốn shutdown ForkJoinPool.commonPool() khi component dừng. Có nên không?

**Gợi ý:** Không. Common pool là shared runtime pool; component không sở hữu nó. Dùng executor riêng nếu cần lifecycle riêng.

**Tình huống 8:** Shutdown hook chờ 60 giây nhưng container chỉ cho 30 giây. Điều gì có thể xảy ra?

**Gợi ý:** Platform có thể kill process trước khi hook hoàn tất. Chia deadline tổng và chừa headroom cho process exit.

## Kết luận

Đóng executor, pool và tác vụ nền cần phối hợp theo dependency order. Trước hết quiesce ingress và dừng các producer như scheduler/message pollers; tiếp theo drain task trong graceful window; khi hết thời gian mới cancel/interrupt và chờ forced window; cuối cùng chỉ close các client, connection pools và native resources sau khi consumer đã kết thúc. shutdown() không chờ, shutdownNow() chỉ yêu cầu interrupt và trả task chưa chạy, còn awaitTermination() xác nhận executor đã terminate trong timeout. Task phải hợp tác với interruption và đặt timeout cho I/O/native operations. CompletableFuture cancellation, daemon threads và shutdown hooks đều có giới hạn riêng. Một coordinator idempotent, deadline tổng hữu hạn, ownership rõ ràng và metrics/thread dumps/JFR giúp ứng dụng dừng có kiểm soát mà không làm mất công việc hoặc giải phóng resource khi vẫn còn consumer sử dụng.
