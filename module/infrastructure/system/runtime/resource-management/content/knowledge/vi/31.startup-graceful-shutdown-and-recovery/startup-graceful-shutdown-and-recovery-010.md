# Giới hạn cleanup khi thread hoặc downstream không phản hồi

Graceful shutdown chỉ có ý nghĩa khi quá trình dừng có giới hạn thời gian. Một thread bị kẹt trong lời gọi I/O, một task bỏ qua interrupt hoặc một downstream không trả lời có thể khiến ứng dụng giữ connection, worker, buffer và file descriptor cho tới khi nền tảng buộc kết thúc process. Nếu mỗi phase cleanup tự chờ vô hạn, shutdown deadline ở cấp ứng dụng sẽ không còn tác dụng.

Vì vậy, cleanup cần một deadline chung, được chia thành ngân sách nhỏ cho từng phase. Khi hết ngân sách, hệ thống phải ngừng chờ, hủy công việc còn lại theo khả năng của API, đóng resource có thể đóng an toàn và để supervisor kết thúc process khi hết termination grace period. Interrupt và cancel là yêu cầu hợp tác; chúng không thể bảo đảm dừng một thread đang mắc trong native call, deadlock hoặc thư viện không hỗ trợ cancellation.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, bài học tập trung vào giới hạn thời gian khi dừng ứng dụng: drain request và message, dừng executor, xử lý thread không phản hồi, đóng downstream client, giải phóng pool/buffer và giữ đủ thời gian cho JVM thoát. Mục tiêu là không để cleanup vô hạn, đồng thời không cắt ngang công việc đang ghi dữ liệu mà thiếu cơ chế phục hồi.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Thiết kế một shutdown deadline chung và phân bổ cleanup budget theo phase.
- Phân biệt graceful drain, cancellation, interruption và forced termination.
- Hiểu giới hạn của Thread.interrupt(), Future.cancel(true) và ExecutorService.shutdownNow().
- Dừng executor với awaitTermination có timeout và xử lý task chưa được chạy.
- Xử lý task đang block trên I/O, lock hoặc native code.
- Đặt deadline cho pool acquire, connect, TLS, response, read và close.
- Dừng retry, consumer và scheduler trước khi dependency bị đóng.
- Đóng resource theo thứ tự phụ thuộc và ownership.
- Hiểu shutdown hook của JVM và termination grace period của container.
- Thiết kế recovery cho task bị ngắt giữa chừng.
- Đo thời gian từng cleanup phase và phát hiện shutdown bị treo.
- Kiểm thử thread/downstream không phản hồi mà vẫn giữ được giới hạn dừng.

## 1. Vì sao cleanup cần deadline?

Khi process nhận tín hiệu dừng, nhiều loại công việc có thể vẫn đang chạy:

- HTTP request đang chờ response hoặc đang stream body.
- Worker đang xử lý message và giữ database connection.
- Scheduled task đang chạy hoặc chuẩn bị chạy.
- Executor queue còn task chưa bắt đầu.
- Client đang retry một downstream đã mất kết nối.
- Thread đang chờ lock, socket, file I/O hoặc native library.
- Buffer/direct memory đang được giữ bởi callback hoặc task chưa hoàn tất.

Nếu shutdown chỉ gọi close() hoặc awaitTermination() mà không giới hạn thời gian, một thành phần không phản hồi có thể giữ cả process sống mãi. Trong container, điều này thường kết thúc bằng SIGKILL khi termination grace period hết; JVM không có cơ hội chạy cleanup còn lại.

### 1.1. Ba loại kết thúc

| Cơ chế | Ý nghĩa | Giới hạn |
|---|---|---|
| Graceful drain | Ngừng nhận việc mới, cho việc đang chạy hoàn tất | Có thể không hoàn tất trước deadline |
| Cooperative cancellation | Báo task dừng qua interrupt/token/cancel | Task phải kiểm tra và phản hồi |
| Forced termination | Supervisor kết thúc process sau grace period | Không chạy finally/shutdown hook khi bị SIGKILL |

Graceful shutdown là quy trình có deadline, không phải lời hứa rằng mọi task sẽ hoàn tất.

### 1.2. Deadline phải bao trùm mọi phase

Nếu mỗi phase có timeout riêng 10 giây và có 6 phase tuần tự, tổng thời gian có thể lên tới 60 giây. Nếu platform chỉ cho process 30 giây, ứng dụng vẫn bị kill giữa cleanup.

Dùng một deadline tuyệt đối cho toàn bộ shutdown. Mỗi phase chỉ được sử dụng phần thời gian còn lại sau khi trừ thời gian đã tiêu thụ và safety margin.

### 1.3. Timeout không tự đóng resource

Caller timeout khi chờ Future không nhất thiết dừng operation bên dưới. Nếu operation vẫn chạy, nó có thể tiếp tục giữ socket, connection, buffer và permit. Timeout phải được nối với cancellation/close của resource owner hoặc với deadline ở transport/downstream.

## 2. Lập shutdown budget chung

### 2.1. Xác định hard deadline

Hard deadline thường đến từ môi trường chạy:

- Kubernetes terminationGracePeriodSeconds.
- Docker/container runtime stop timeout.
- systemd TimeoutStopSec.
- Orchestrator hoặc service manager policy.
- Deadline vận hành nội bộ của ứng dụng.

Ứng dụng nên kết thúc trước hard deadline một khoảng dự phòng để log/metrics flush, JVM exit và supervisor không phải kill process trong tình huống bình thường.

### 2.2. Tính thời gian còn lại

Dùng monotonic clock như System.nanoTime() để đo duration. Wall clock có thể nhảy do NTP hoặc thay đổi giờ hệ thống.

\[
T_{\text{remaining}} = T_{\text{deadline}} - T_{\text{now}}
\]

Mọi phase phải nhận phần thời gian còn lại; không cấp lại nguyên timeout ban đầu cho mỗi phase.

### 2.3. Ví dụ phân bổ ngân sách

Giả sử termination grace period là 30 giây và preStop hook tiêu thụ 3 giây. Ứng dụng có khoảng 27 giây sau khi nhận SIGTERM. Dành 2 giây safety margin, shutdown coordinator có thể lập ngân sách minh họa như sau:

| Phase | Budget |
|---|---:|
| Ngừng nhận request mới và đánh dấu not-ready | 1 giây |
| Dừng consumer, scheduler và producer | 2 giây |
| Drain request/task đang chạy | 12 giây |
| Cancel và interrupt phần còn lại | 3 giây |
| Đóng downstream client và resource pool | 5 giây |
| Flush telemetry và log | 1 giây |
| Safety margin | 2 giây |
| **Tổng** | **26 giây** |

Một giây còn lại là phần linh hoạt cho điều phối và sai số. Đây chỉ là ví dụ; cần đo startup/shutdown thực tế, thời gian drain và contract của từng client.

### 2.4. Phân bổ theo dependency

Không chia đều timeout cho mọi resource. Ưu tiên theo thứ tự:

- Ngừng tạo công việc mới.
- Hoàn tất công việc có side effect cần commit/ack.
- Hủy công việc có thể retry an toàn.
- Đóng connection/buffer/file theo owner.
- Flush log/metric.

Một downstream quan trọng nhưng hay treo có thể nhận ngân sách ngắn hơn, kèm cancellation mạnh hơn. Không để một dependency chiếm toàn bộ shutdown window.

### 2.5. Dùng deadline tuyệt đối trong code

Ví dụ helper:

~~~java
import java.time.Duration;

final class ShutdownDeadline {
    private final long deadlineNanos;

    ShutdownDeadline(Duration budget) {
        this.deadlineNanos = System.nanoTime() + budget.toNanos();
    }

    long remainingNanos() {
        return Math.max(0L, deadlineNanos - System.nanoTime());
    }

    boolean expired() {
        return remainingNanos() == 0L;
    }
}
~~~

Các phase dùng remainingNanos() để chờ. Nếu deadline đã hết, bỏ qua thao tác chờ mới và chuyển sang bước mitigation tiếp theo. Với budget thực tế ngắn, phép cộng deadline cần tránh duration quá lớn gây overflow; có thể giới hạn input hoặc lưu start time và so sánh elapsed time.

## 3. Shutdown sequence có kiểm soát

Thứ tự cleanup ảnh hưởng trực tiếp tới khả năng drain. Đóng database pool trước khi worker dừng có thể làm các task đang chạy lỗi hàng loạt; để consumer tiếp tục nhận message trong lúc executor đã shutdown có thể làm mất khả năng xử lý.

### 3.1. Một trình tự điển hình

~~~mermaid
flowchart TD
    A["Nhận SIGTERM / stop request"] --> B["Đặt trạng thái STOPPING"]
    B --> C["Readiness false, ngừng nhận việc mới"]
    C --> D["Dừng listener, consumer và scheduler"]
    D --> E["Drain in-flight work tới deadline"]
    E --> F{"Còn task sau deadline?"}
    F -->|Không| G["Shutdown executor có giới hạn"]
    F -->|Có| H["Cancel / interrupt task còn lại"]
    H --> G
    G --> I["Đóng downstream client và resource pool"]
    I --> J["Flush telemetry / log"]
    J --> K["JVM exit trước hard deadline"]
~~~

Sơ đồ là thứ tự logic; một số component có thể chạy cleanup song song nếu chúng độc lập và vẫn dùng chung deadline.

### 3.2. Ngừng nhận việc mới

Đầu tiên:

- Đánh dấu readiness false.
- Ngừng accept connection/request mới.
- Dừng consumer poll hoặc pause subscription.
- Ngừng scheduler tạo task mới.
- Tắt retry loop và background producer.
- Từ chối admission mới bằng response/ack policy phù hợp.

Readiness false không bảo đảm mọi load balancer ngừng gửi request ngay lập tức. Có thể cần drain listener và xử lý request đến trong khoảng propagation.

### 3.3. Drain công việc đang chạy

Cho in-flight operation hoàn tất trong một phần deadline. Theo dõi:

- Active request/task count.
- Tuổi của task lâu nhất.
- Queue depth và oldest queued age.
- DB/HTTP pool lease.
- Message đang xử lý và ack state.
- Pending bytes/direct buffers.

Không chờ queue cạn nếu producer chưa dừng; queue có thể tiếp tục được nạp vô hạn.

### 3.4. Cancel phần còn lại

Khi hết drain budget:

- Hủy Future hoặc task token.
- Interrupt worker nếu API hỗ trợ.
- Đóng channel/socket để unblock I/O nếu ownership cho phép.
- Ngừng retry và release reservation.
- Đưa message chưa commit/ack về cơ chế redelivery phù hợp.

Cancellation cần idempotent vì task có thể đã hoàn tất đồng thời với lệnh cancel.

### 3.5. Đóng dependency sau khi drain

Đóng client/pool sau khi worker đã dừng hoặc đã được cancel theo policy. Nếu close dependency quá sớm, operation còn chạy có thể bị lỗi giữa transaction. Nếu chờ vô hạn, downstream không phản hồi có thể giữ process mãi.

Dùng timeout cho close/await, và xác định rõ behavior khi không thể đóng sạch trước deadline.

## 4. Thread.interrupt() là yêu cầu hợp tác

### 4.1. Interrupt không kill thread

Thread.interrupt() đặt interrupt status hoặc làm một số blocking method ném InterruptedException. Nó không cưỡng chế dừng thread đang chạy CPU loop, giữ monitor hoặc ở native code không hỗ trợ interrupt.

Task cần kiểm tra interrupt:

~~~java
while (!Thread.currentThread().isInterrupted()) {
    doOneBoundedUnitOfWork();
}
~~~

Mỗi unit of work nên có giới hạn thời gian/khối lượng để task có cơ hội quan sát cancellation.

### 4.2. Xử lý InterruptedException

Các method như sleep(), wait() và một số blocking queue operation ném InterruptedException và thường clear interrupt status khi ném. Nếu method không thể truyền exception lên caller, khôi phục trạng thái:

~~~java
try {
    queue.take();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Không catch rồi bỏ qua InterruptedException và tiếp tục vòng lặp như không có gì xảy ra. Điều đó làm shutdown signal bị mất.

### 4.3. Interrupt không phá synchronized lock wait

Thread đang chờ vào intrinsic monitor qua synchronized không được bảo đảm thoát chỉ vì bị interrupt. Thread đang deadlock cũng không tự phục hồi. Cần thread dump, lock ownership và thiết kế timeout/lock ordering; không dùng interrupt như giải pháp chữa deadlock.

### 4.4. I/O có interrupt hay không phụ thuộc API

Một số NIO InterruptibleChannel đóng channel khi thread đang block bị interrupt và ném ClosedByInterruptException. Một số API khác cần socket timeout, request cancellation hoặc close channel từ owner. Native call và driver riêng có thể không phản hồi interrupt.

Đọc contract của transport/driver cụ thể. Không suy ra mọi blocking I/O đều được interrupt an toàn.

### 4.5. Thread.stop() không phải phương án cleanup

Thread.stop() đã deprecated từ lâu vì có thể dừng thread tại thời điểm bất kỳ, làm object/lock ở trạng thái không nhất quán. Không dùng Thread.stop() để ép cleanup. Nếu thread không thể dừng an toàn, giới hạn thời gian process và dùng supervisor làm ranh giới cuối.

## 5. Future, CompletableFuture và cancellation

### 5.1. Future.cancel(true)

cancel(true) yêu cầu interrupt thread đang thực thi task nếu implementation có thể làm vậy. Nó không bảo đảm task dừng; task có thể bỏ qua interrupt hoặc đang ở API không interruptible.

Sau cancel, kiểm tra:

- Future state.
- Task thực sự có ngừng chạy không.
- Resource được release chưa.
- Callback hoặc continuation còn giữ reference không.

### 5.2. CompletableFuture.cancel(true)

CompletableFuture.cancel() không dùng interrupt để điều khiển computation đang chạy; tham số mayInterruptIfRunning không bảo đảm interrupt underlying task. Nếu cần dừng I/O hoặc task nền, phải giữ handle tới transport operation/task thật và gọi API cancellation tương ứng.

### 5.3. Timeout của Future không phải timeout của operation

Future.get(timeout) chỉ giới hạn thời gian caller chờ kết quả. Khi timeout, task có thể vẫn tiếp tục. Cần gọi cancel hoặc propagate deadline xuống operation.

~~~java
try {
    return future.get(remaining, TimeUnit.NANOSECONDS);
} catch (TimeoutException timeout) {
    future.cancel(true);
    throw timeout;
}
~~~

Đoạn code chỉ yêu cầu cancellation. Caller vẫn cần quan sát task/resource để xác nhận nó đã dừng.

### 5.4. Structured concurrency và task scope

Nếu dùng structured concurrency hoặc task scope của JDK/framework, đóng scope và cancel child task theo contract của API. Việc đóng scope vẫn cần deadline ở cấp ứng dụng; child task mắc trong non-interruptible operation có thể trì hoãn kết thúc.

## 6. Dừng ExecutorService có giới hạn

### 6.1. shutdown()

shutdown() ngừng nhận task mới nhưng cho task đã submit chạy tiếp. Nó không chờ executor kết thúc.

### 6.2. shutdownNow()

shutdownNow() cố gắng interrupt worker đang chạy và lấy các task chưa bắt đầu ra khỏi queue. Nó không bảo đảm worker dừng. Danh sách trả về chứa task chưa bắt đầu thực thi; ứng dụng phải quyết định cách cancel và giải phóng reservation của chúng.

### 6.3. awaitTermination()

awaitTermination(timeout, unit) chờ executor kết thúc trong thời gian hữu hạn. Nếu timeout trả false, executor chưa kết thúc. Không gọi awaitTermination() với timeout vô hạn trong shutdown path.

### 6.4. Ví dụ bounded shutdown

~~~java
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

static boolean stopExecutor(
        ExecutorService executor,
        long graceNanos,
        long forceWaitNanos) {
    executor.shutdown();
    try {
        if (executor.awaitTermination(
                graceNanos, TimeUnit.NANOSECONDS)) {
            return true;
        }

        List<Runnable> neverStarted = executor.shutdownNow();
        cancelQueuedTasks(neverStarted);

        return executor.awaitTermination(
                forceWaitNanos, TimeUnit.NANOSECONDS);
    } catch (InterruptedException interrupted) {
        List<Runnable> neverStarted = executor.shutdownNow();
        cancelQueuedTasks(neverStarted);
        Thread.currentThread().interrupt();
        return false;
    }
}

static void cancelQueuedTasks(List<Runnable> tasks) {
    for (Runnable task : tasks) {
        if (task instanceof Future<?> future) {
            future.cancel(false);
        }
        // Custom task wrappers must also release their own
        // queue slots, byte reservations and application leases.
    }
}
~~~

Ví dụ này dùng hai ngân sách hữu hạn. Trong triển khai thật, graceNanos và forceWaitNanos phải được lấy từ cùng shutdown deadline, không được cấp lại toàn bộ timeout cho mỗi executor.

### 6.5. ExecutorService.close() và giới hạn thời gian

Từ JDK 19, ExecutorService triển khai AutoCloseable và có close() để thực hiện orderly shutdown rồi chờ executor kết thúc. close() không nhận timeout. Nếu task không phản hồi interrupt hoặc bị kẹt trong I/O/native call, lời gọi close có thể chờ lâu hơn shutdown budget của ứng dụng. Khi cần hard deadline, dùng shutdown(), awaitTermination(timeout) và shutdownNow() với phần thời gian còn lại thay vì dựa riêng vào close().

### 6.6. Task bị trả về từ queue

Task chưa bắt đầu có thể giữ:

- Queue slot.
- Byte reservation.
- Semaphore permit.
- Message delivery/ack handle.
- Trace/span hoặc request context.

Khi shutdownNow() lấy task ra khỏi queue, executor không tự biết cách release reservation của ứng dụng. Dùng wrapper có cancel/cleanup idempotent hoặc task registry để hoàn trả các tài nguyên này.

### 6.7. Nhiều executor

Không shutdown tuần tự mỗi executor với cùng grace timeout. Tính deadline chung; executor độc lập có thể được shutdown song song nhưng vẫn phải giới hạn tổng cleanup time. Dừng producer trước consumer worker và dependency pool.

## 7. Thread không phản hồi

### 7.1. Phân loại trạng thái

| Trạng thái/tình huống | Dấu hiệu | Hướng xử lý |
|---|---|---|
| RUNNABLE CPU loop | CPU cao, không kiểm tra interrupt | Chia nhỏ work, polling cancellation |
| WAITING/TIMED_WAITING | Chờ queue/condition/future | Interrupt/cancel theo contract |
| BLOCKED | Chờ monitor | Tìm lock owner, giảm critical section |
| Socket read | Thread chờ I/O | Read timeout, close/cancel transport |
| Native call | Stack nằm trong native method | API-specific timeout hoặc process boundary |
| Deadlock | Vòng chờ lock | Thread dump, lock ordering, timeout |

Thread state là snapshot; lấy nhiều thread dump cách nhau một khoảng để thấy thread có tiến triển hay đứng yên.

### 7.2. Thread dump trước forced termination

Nếu shutdown đang treo và còn thời gian, thu thập thread dump để biết:

- Thread nào không thoát.
- Stack đang ở downstream client, lock hay native code.
- Thread nào giữ connection/buffer.
- Có deadlock hoặc lock contention không.

Không để việc thu dump tiêu thụ toàn bộ shutdown budget. Nếu không thể lấy dump trong thời gian ngắn, ghi nhận timeout và tiếp tục termination path.

### 7.3. Không thể force-stop một thread an toàn

Java không có API an toàn để cưỡng chế kill riêng một thread bất kỳ. Nếu một thư viện không hỗ trợ timeout/cancel và thread không phản hồi, biện pháp đáng tin cậy cuối cùng là kết thúc process qua supervisor/container runtime sau grace period.

Thiết kế side effect idempotent và durable checkpoint để process mới có thể phục hồi công việc.

## 8. Giới hạn cleanup của downstream

### 8.1. Một request có nhiều giai đoạn chờ

Timeout tổng cần bao phủ:

- Connection pool acquire.
- DNS resolution.
- TCP connect.
- TLS handshake.
- Request write.
- Time to first byte/response headers.
- Response body read/stream.
- Decode hoặc callback.

Chỉ đặt read timeout không bảo đảm tổng operation kết thúc đúng deadline nếu pool acquire hoặc retry không có timeout.

### 8.2. Deadline propagation

Truyền remaining deadline tới downstream thay vì truyền timeout cố định cho từng hop. Mỗi hop phải dùng phần thời gian còn lại và giữ reserve cho response/cleanup.

Nếu caller còn 500 ms nhưng downstream được cấp timeout 2 giây, operation có thể tiếp tục sau khi caller đã từ bỏ request.

### 8.3. Dừng retry khi shutdown

Khi trạng thái process chuyển sang STOPPING:

- Không bắt đầu retry mới.
- Hủy scheduled retry chưa chạy.
- Không tạo connection mới chỉ để retry.
- Cho operation idempotent được tiếp tục ở worker khác theo policy.
- Giải phóng retry budget và timer.

Retry storm trong shutdown có thể làm downstream đang lỗi càng quá tải.

### 8.4. Close client có thể block

Một số client close đồng bộ, một số trả về Future/CompletionStage, một số đợi connection/stream kết thúc. Kiểm tra contract thực tế của client version đang dùng.

Nếu close có thể block, chạy trong cleanup coordinator có deadline và không để một close call giữ toàn bộ shutdown path. Cancel việc chờ không đồng nghĩa underlying close đã dừng; process vẫn cần hard deadline.

### 8.5. Connection pool acquire

Pool acquire timeout phải nhỏ hơn overall request deadline. Khi shutdown, ngừng acquire mới và giải phóng lease đang giữ. Không đóng pool trong lúc task còn dùng connection trừ khi đã hết drain budget và chấp nhận operation bị abort.

### 8.6. Response body và stream

Đọc hết hoặc close response body theo contract để connection được reuse hoặc trả về pool. Với streaming, cancellation phải đóng stream và release buffer. Một caller Future đã timeout nhưng body consumer vẫn chạy có thể giữ socket/direct memory.

### 8.7. Database transaction

Không kill process giữa commit rồi giả định transaction chắc chắn rollback. Khi hết deadline:

- Không bắt đầu transaction mới.
- Cho transaction ngắn đang chạy hoàn tất nếu còn ngân sách.
- Đóng/cancel statement theo driver API nếu cần.
- Dùng transaction timeout và idempotency key cho thao tác có thể retry.
- Để database recovery xử lý connection bị mất theo contract.

Kiểm tra driver có phản hồi statement cancel và socket close trong trường hợp query bị treo hay không.

## 9. Đóng resource theo dependency graph

### 9.1. Đóng theo thứ tự ngược dependency

Ví dụ service có HTTP server → application workers → database/HTTP clients → metrics exporter:

1. Ngừng nhận request mới.
2. Dừng producer/consumer/scheduler.
3. Drain application workers.
4. Cancel phần còn lại.
5. Đóng database/HTTP client và buffer allocator.
6. Flush metrics/logging.
7. Đóng telemetry exporter cuối cùng.

Nếu metrics exporter đóng trước, các phase cleanup sau không còn gửi được shutdown metrics.

### 9.2. Close idempotent

Cleanup có thể được gọi từ signal handler, shutdown hook và application lifecycle callback. Đảm bảo chỉ một coordinator thực hiện hoặc close action idempotent:

- Chuyển state RUNNING → STOPPING → TERMINATED.
- Chỉ một caller thắng transition sang STOPPING.
- Caller sau chờ kết quả trong giới hạn deadline hoặc trả trạng thái đang dừng.
- Không đóng cùng resource nhiều lần nếu API không hỗ trợ.

### 9.3. Close có thể ném exception

Một resource close thất bại không nên ngăn mọi resource độc lập còn lại được cleanup. Ghi nhận lỗi, tiếp tục các action độc lập và tổng hợp kết quả cuối. Không nuốt exception mà không metric/log.

### 9.4. Cleanup song song

Resource độc lập có thể đóng song song để tiết kiệm thời gian. Nhưng không chạy song song các thao tác có dependency, ví dụ đóng connection pool trong lúc worker vẫn cần nó để hoàn tất transaction.

Các cleanup task song song phải chia sẻ deadline và có concurrency cap; không tạo vô hạn thread chỉ để cleanup.

## 10. JVM shutdown hooks

### 10.1. Hook chạy khi JVM shutdown bình thường

Runtime.addShutdownHook đăng ký thread chạy khi JVM bắt đầu shutdown theo các cơ chế bình thường như SIGTERM được JVM xử lý. Hooks có thể chạy đồng thời và thứ tự giữa nhiều hook không được bảo đảm.

Không thiết kế hook A phụ thuộc hook B chạy trước. Tốt hơn là một shutdown coordinator duy nhất quản lý thứ tự component.

### 10.2. Hook bị treo sẽ giữ JVM

JVM đợi shutdown hooks kết thúc. Một hook chờ downstream vô hạn có thể làm JVM không thoát trước khi container grace period hết. Mỗi hook phải gọi cleanup coordinator có deadline chung và return đúng hạn.

### 10.3. Hook không chạy trong mọi tình huống

SIGKILL, process crash, OOM kill hoặc node failure không bảo đảm shutdown hook chạy. Không dựa vào hook để ghi dữ liệu duy nhất hoặc giải phóng lease mà không có TTL/recovery phía ngoài.

### 10.4. Không tạo thêm công việc vô hạn trong hook

Hook không nên:

- Tạo thread nền mới rồi chờ vô hạn.
- Bắt đầu retry loop.
- Chờ network call không timeout.
- Gọi System.exit() để điều khiển hook khác.
- Dùng System.gc() như cách cleanup bắt buộc.

Hook nên yêu cầu coordinator dừng các component đã biết và kết thúc trong budget.

### 10.5. Non-daemon thread

Non-daemon thread còn sống có thể giữ JVM không thoát sau khi main thread kết thúc. Daemon thread không giữ JVM sống, nhưng daemon không phải chiến lược cleanup: process có thể thoát mà công việc chưa flush/close. Dừng thread có chủ đích và có deadline.

## 11. Kubernetes termination grace period

### 11.1. preStop và SIGTERM dùng chung ngân sách

Kubernetes thực hiện lifecycle termination theo cấu hình Pod. preStop hook chạy trước khi container process nhận stop signal và thời gian hook tiêu thụ nằm trong termination grace period. Sau đó runtime gửi signal (mặc định thường là SIGTERM); khi grace period hết, process còn sống có thể bị SIGKILL.

Vì vậy không được tính preStop như thời gian miễn phí bên ngoài shutdown budget.

### 11.2. Tính budget ứng dụng

Ví dụ:

- terminationGracePeriodSeconds: 40 giây.
- preStop drain/wait: 5 giây.
- safety margin: 3 giây.

Ứng dụng còn khoảng 32 giây cho shutdown sau khi nhận SIGTERM. Con số thực tế còn phụ thuộc thời điểm hook bắt đầu, runtime và các lifecycle delay khác; đo trong cluster thật.

### 11.3. PID 1 và signal forwarding

Đảm bảo SIGTERM được chuyển tới JVM. Dùng exec-form entrypoint hoặc init process phù hợp; shell wrapper không forward signal có thể khiến JVM không nhận shutdown signal đúng lúc.

### 11.4. Readiness và endpoint drain

Đặt readiness false và ngừng accept request mới. Endpoint propagation và load balancer có thể có độ trễ; server vẫn phải xử lý request đến trong khoảng chuyển tiếp theo policy.

Không dùng preStop sleep dài mà không tính nó vào grace period. Drain nên dựa trên tín hiệu trạng thái và deadline, không chỉ delay cố định.

### 11.5. SIGKILL là hard stop

Khi grace period hết, SIGKILL không cho JVM chạy finally, shutdown hook hay close callback. Mọi dữ liệu quan trọng cần durable commit/checkpoint trước đó hoặc có recovery khi process mất đột ngột.

## 12. Recovery khi task bị cắt giữa chừng

### 12.1. Idempotency

Task có thể bị thực thi lại sau crash. Dùng idempotency key hoặc deduplication để retry không tạo side effect trùng.

### 12.2. Message acknowledgement

Consumer chỉ ack sau khi xử lý/commit theo contract. Khi shutdown:

- Dừng poll message mới.
- Hoàn tất message đang xử lý trong budget.
- Ack những message đã commit.
- Không ack message chưa hoàn tất.
- Để broker redeliver theo visibility/lease timeout.

Đảm bảo ack state phù hợp với transaction và không giữ message lease vô hạn.

### 12.3. Checkpoint và resumable work

Job dài nên ghi checkpoint ở ranh giới an toàn. Khi bị cancel, lưu tiến độ đã commit và cho worker mới resume. Không checkpoint giữa trạng thái không nhất quán.

### 12.4. Distributed lock/lease

Nếu process chết khi giữ lease, TTL có thể thu hồi lease. Nhưng lease expiry không tự dừng owner cũ; dùng fencing token ở downstream để ngăn stale owner ghi dữ liệu sau khi lease đã được cấp cho owner mới.

### 12.5. Resource reservation

Queue slot, byte budget, semaphore permit và connection lease phải được release khi task cancel hoặc process mất. Nếu chỉ process local thì OS/JVM reclaim khi process chết; nếu reservation ở hệ thống ngoài, cần lease TTL/recovery.

## 13. Ví dụ shutdown coordinator

Ví dụ đơn giản dưới đây minh họa một deadline chung và các phase hữu hạn. Production code cần nối các callback stop/drain/close tới API thật của server, consumer và client.

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

final class ShutdownCoordinator {
    private final long deadlineNanos;

    ShutdownCoordinator(Duration totalBudget) {
        this.deadlineNanos = System.nanoTime() + totalBudget.toNanos();
    }

    long remainingNanos() {
        return Math.max(0L, deadlineNanos - System.nanoTime());
    }

    boolean hasTime() {
        return remainingNanos() > 0L;
    }

    boolean await(java.util.concurrent.CountDownLatch latch) {
        long remaining = remainingNanos();
        if (remaining == 0L) {
            return latch.getCount() == 0L;
        }
        try {
            return latch.await(remaining, TimeUnit.NANOSECONDS);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return false;
        }
    }
}
~~~

Mỗi phase kiểm tra hasTime() trước khi bắt đầu và dùng remainingNanos() cho API wait. Không truyền một timeout mới bằng totalBudget cho từng component.

### 13.1. Ghi nhận kết quả từng phase

Kết quả cleanup nên gồm:

- Phase name.
- Start/end time và elapsed duration.
- Budget được cấp và remaining budget.
- Thành công, timeout, interrupted hoặc exception.
- Số task còn lại.
- Số resource chưa đóng được.

Coordinator có thể tiếp tục cleanup các resource độc lập khi một phase timeout, nhưng không vượt hard deadline.

## 14. Ví dụ downstream không phản hồi

Giả sử service gọi HTTP downstream. Khi SIGTERM đến:

1. Readiness chuyển false và server ngừng nhận request mới.
2. HTTP client không được tạo retry mới.
3. In-flight call được chờ trong 4 giây.
4. Call quá hạn bị cancel và request/stream được đóng theo client API.
5. Worker executor được shutdown và await trong phần deadline còn lại.
6. Client pool được close trong ngân sách cleanup cuối.
7. Nếu transport vẫn có thread không phản hồi, coordinator ghi timeout và process thoát trước hard deadline để supervisor không cần SIGKILL trong điều kiện bình thường.

Điểm quan trọng là Future timeout không thay thế connect/read/overall timeout của HTTP client. Nếu socket read vẫn block, cancellation phải tác động tới transport hoặc socket owner.

## 15. Ví dụ thread bỏ qua interrupt

Một worker chạy vòng lặp CPU không kiểm tra interrupt:

~~~java
while (true) {
    calculateLargeBatch();
}
~~~

shutdownNow() có thể gửi interrupt nhưng worker vẫn tiếp tục. Cách sửa:

~~~java
while (!Thread.currentThread().isInterrupted()) {
    calculateOneBoundedChunk();
}
~~~

Mỗi chunk nên có điểm kiểm tra cancellation. Nếu một chunk gọi native method có thể treo, cần API-specific timeout hoặc cô lập công việc trong process riêng.

## 16. Quan sát shutdown

### 16.1. Metrics

Theo dõi:

- Shutdown phase duration.
- Remaining shutdown budget.
- In-flight request/task count.
- Executor active count, queue depth và completed count.
- Cancelled/interrupted task count.
- Task không dừng sau interrupt.
- Downstream close/await timeout.
- Connection/lease còn giữ khi shutdown kết thúc.
- Dropped queued task count.
- Shutdown hook duration.
- SIGKILL/forced termination/restart count.

### 16.2. Logs

Log một event cho mỗi phase: bắt đầu, hoàn tất, timeout, force action. Có PID, instance, phase, budget và elapsed time. Không log payload hoặc secret.

### 16.3. Alert

Alert khi:

- Shutdown thường xuyên dùng hết phần lớn grace period.
- Một phase timeout liên tiếp.
- Pod thường xuyên bị SIGKILL sau SIGTERM.
- Executor còn active worker sau force wait.
- Downstream close/acquire timeout tăng.
- Message redelivery hoặc duplicate side effect tăng sau rollout.

## 17. Kiểm thử giới hạn cleanup

Không chỉ test đường shutdown bình thường. Cần giả lập:

- Worker hoàn tất nhanh.
- Worker chờ interruptible queue.
- Worker bỏ qua interrupt.
- Worker block trên socket với read timeout.
- Downstream không trả response.
- Pool acquire không có connection.
- Database query không kết thúc.
- Client close chậm hoặc treo.
- Executor queue còn task chưa bắt đầu.
- Shutdown bị interrupt lần thứ hai.
- Hai shutdown callback chạy đồng thời.
- Process bị SIGKILL trước khi cleanup xong.

Đo thời gian từ SIGTERM tới process exit và xác nhận không vượt hard deadline. Đồng thời kiểm tra tài nguyên và side effect sau restart.

### 17.1. Test cancellation thực sự

Sau Future.cancel(true), xác nhận thread/task dừng và connection/buffer/permit được release. Không chỉ assert Future.isCancelled().

### 17.2. Test queue cleanup

Sau shutdownNow(), kiểm tra mọi task trả về được cancel hoặc đánh dấu dropped, queue reservation được trả và message chưa ack có thể redeliver.

### 17.3. Test Kubernetes

Chạy rollout hoặc delete Pod trong staging với grace period thực tế. Kiểm tra preStop, signal forwarding, readiness, drain, shutdown hook và SIGKILL event.

## 18. Các lỗi thường gặp

- **awaitTermination vô hạn:** một worker treo giữ process sống.
- **Mỗi phase dùng timeout đầy đủ:** tổng cleanup vượt grace period.
- **Future.get(timeout) được coi là cancel:** task underlying có thể tiếp tục.
- **CompletableFuture.cancel(true) được coi là interrupt:** nó không bảo đảm interrupt computation.
- **shutdownNow() được coi là force kill:** nó chỉ best-effort interrupt và trả queued tasks chưa chạy.
- **Bỏ qua task trả về từ queue:** reservation và message state bị rò rỉ.
- **Nuốt InterruptedException:** worker mất tín hiệu dừng.
- **Thread.stop():** có thể phá invariant và trạng thái lock/object.
- **Đóng DB pool trước drain:** request đang chạy lỗi giữa transaction.
- **Đóng telemetry trước cleanup:** mất log/metric của shutdown.
- **Close client không timeout:** downstream không phản hồi giữ JVM sống.
- **Retry trong shutdown:** tạo tải mới khi dependency đang lỗi.
- **Chỉ timeout ở caller:** socket/native operation vẫn chạy.
- **Dùng daemon thread để né shutdown:** cleanup có thể bị bỏ qua.
- **Shutdown hook phụ thuộc thứ tự hook khác:** thứ tự chạy không được bảo đảm.
- **Coi SIGKILL sẽ chạy finally:** forced termination không chạy Java cleanup.
- **Không có idempotency/checkpoint:** task bị chạy lại tạo side effect trùng.

## 19. Quy trình shutdown bounded

**1. Nhận tín hiệu dừng.** Chuyển lifecycle state sang STOPPING đúng một lần.

**2. Đặt deadline.** Tính budget từ hard grace period, trừ preStop và safety margin.

**3. Ngừng admission.** Readiness false, stop listener, consumer, scheduler và retry producer.

**4. Drain.** Chờ in-flight request/task trong phần ngân sách đã cấp.

**5. Cancel.** Hủy Future/task token, interrupt worker và đóng I/O theo ownership khi hết drain budget.

**6. Shutdown executor.** Gọi shutdown, await hữu hạn, rồi shutdownNow và force wait hữu hạn.

**7. Release queued work.** Cancel task chưa chạy, trả queue/byte/permit reservation và để message chưa ack được redeliver.

**8. Close dependencies.** Đóng client, pool, channel và allocator theo thứ tự ngược dependency, mỗi thao tác có deadline.

**9. Flush telemetry.** Gửi shutdown outcome và log trong phần thời gian còn lại.

**10. Exit hoặc để supervisor force-stop.** Không kéo dài cleanup qua hard deadline; dựa vào durable state để process mới recovery.

## 20. Checklist vận hành

- [ ] Có một hard shutdown deadline và safety margin.
- [ ] preStop/runtime stop time được tính trong grace period.
- [ ] Mỗi phase dùng remaining budget từ cùng deadline.
- [ ] Readiness/admission được dừng trước khi drain.
- [ ] Consumer, scheduler, producer và retry được dừng.
- [ ] In-flight work có deadline và cancellation path.
- [ ] Thread task kiểm tra interrupt và không nuốt InterruptedException.
- [ ] Downstream có acquire/connect/TLS/read/overall timeout.
- [ ] Future timeout không bị nhầm với operation đã dừng.
- [ ] Executor dùng shutdown/awaitTermination/shutdownNow có giới hạn.
- [ ] Task chưa chạy được cancel và release reservation.
- [ ] Resource được close theo dependency order và ownership.
- [ ] Shutdown hook ngắn, không phụ thuộc thứ tự hook khác.
- [ ] SIGTERM được forward đúng tới JVM.
- [ ] Recovery có idempotency, checkpoint và message redelivery.
- [ ] Có metric/log cho từng phase và remaining budget.
- [ ] Đã test thread không phản hồi và downstream không trả lời.
- [ ] Đã test forced termination và recovery sau restart.

Giới hạn cleanup phải được điều khiển bởi một deadline chung, có ngân sách cho drain, cancellation, executor shutdown, downstream close và telemetry. Interrupt, Future cancellation và shutdownNow chỉ là cơ chế hợp tác; chúng không bảo đảm dừng thread mắc trong native call hoặc code không phản hồi. Khi hết budget, ứng dụng cần kết thúc cleanup có kiểm soát, để supervisor áp dụng hard stop nếu cần, và dựa vào idempotency/checkpoint/redelivery để phục hồi công việc sau restart.
