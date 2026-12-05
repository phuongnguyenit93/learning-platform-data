# Triển khai graceful shutdown và kiểm chứng không mất ownership

Graceful shutdown là quá trình đưa một instance ra khỏi phục vụ, ngừng nhận công việc mới, hoàn tất hoặc bàn giao công việc đang sở hữu, rồi giải phóng tài nguyên trong một khoảng thời gian có giới hạn. Với ứng dụng JVM, shutdown phải phối hợp HTTP server, consumer, executor, queue, connection pool, buffer, lease và dependency. Đóng process đúng cách chỉ là một phần; điều quan trọng là không làm mất công việc đã nhận và không để hai worker cùng ghi kết quả như thể họ vẫn là chủ sở hữu hợp lệ.

Bài thực hành này xây dựng một quy trình shutdown có thể kiểm chứng cho ứng dụng JVM chạy trong container hoặc trên máy chủ. Người học triển khai tín hiệu dừng, readiness, drain, checkpoint, commit/ack, release ownership và đóng tài nguyên theo thứ tự. Sau đó, các kịch bản fault injection sẽ kiểm tra rằng công việc đang xử lý được hoàn tất hoặc có thể được worker khác tiếp quản an toàn.

## 1. Mục tiêu và định nghĩa ownership

Trong bài này, ownership là quyền xử lý một công việc hoặc một phân vùng dữ liệu tại một thời điểm. Quyền đó có thể được biểu diễn bằng consumer assignment, lease trong database, lock có thời hạn, claim token hoặc một bản ghi trạng thái có version. Worker sở hữu công việc có trách nhiệm xử lý, lưu kết quả và chuyển trạng thái theo giao thức đã định.

Ownership không chỉ là một biến **ownerId** trong bộ nhớ. Nó phải được hệ thống lưu trữ hoặc broker xác nhận để sau khi process dừng, worker khác có thể biết công việc đang ở trạng thái nào và có được phép tiếp quản hay không.

### 1.1. Phân biệt các trạng thái công việc

| Trạng thái | Ý nghĩa | Hành động khi shutdown |
|---|---|---|
| READY | Công việc đã được nhận bền vững, chưa có worker claim | Để lại trong queue hoặc ngừng nhận thêm |
| CLAIMED | Worker đã nhận quyền xử lý, chưa bắt đầu side effect | Hoàn tất claim an toàn hoặc release có điều kiện |
| RUNNING | Worker đang thực thi | Drain, checkpoint hoặc hủy hợp tác |
| CHECKPOINTED | Tiến độ đã được lưu bền vững | Bàn giao để worker khác tiếp tục từ checkpoint |
| COMMITTING | Đang lưu kết quả hoặc commit offset | Hoàn tất giao dịch có giới hạn; xác minh kết quả |
| COMPLETED | Kết quả đã được lưu bền vững | Ack/commit theo giao thức |
| RETRYABLE | Công việc chưa hoàn tất và có thể thử lại | Nack/requeue hoặc chờ lease hết hạn |
| FAILED/DEAD_LETTER | Đã đạt chính sách lỗi cuối cùng | Lưu lỗi và bằng chứng trước khi kết thúc |

Không được coi trạng thái RUNNING trong heap là bằng chứng duy nhất rằng công việc đã được nhận. Nếu process chết, trạng thái trong bộ nhớ biến mất. Queue hoặc store phải có thông tin bền vững để phân biệt công việc chưa xử lý, đang được claim và đã hoàn tất.

### 1.2. Các bất biến cần bảo vệ

Một triển khai đạt yêu cầu cần giữ các bất biến sau:

1. Mỗi công việc đã được chấp nhận vẫn có bản ghi bền vững cho đến khi đạt trạng thái terminal theo chính sách.
2. Công việc chưa hoàn tất không bị ack, commit hoặc xóa khỏi queue.
3. Ownership được cấp và chuyển giao bằng thao tác nguyên tử hoặc giao thức có version/lease tương đương.
4. Worker cũ không thể ghi kết quả sau khi quyền ownership đã chuyển sang worker mới.
5. Checkpoint chỉ tiến về phía trước sau khi dữ liệu tương ứng đã được lưu bền vững.
6. Retry hoặc redelivery có thể xảy ra; side effect phải idempotent hoặc được bảo vệ bằng fencing/version.
7. Shutdown có deadline; nếu không drain kịp, công việc còn lại phải có đường recovery rõ ràng.
8. Tài nguyên được đóng sau khi tác vụ cần chúng đã hoàn tất hoặc đã được checkpoint/bàn giao.

Trong hệ thống phân tán, không thể mặc định có exactly-once execution chỉ nhờ graceful shutdown. Một tác vụ có thể thực thi xong side effect rồi process chết trước khi ack. Broker sẽ giao lại tác vụ và side effect có thể được gọi lần nữa. Thiết kế an toàn thường kết hợp at-least-once delivery, idempotency, transaction/outbox hoặc fencing token để đạt kết quả nghiệp vụ không bị nhân đôi.

## 2. Vòng đời graceful shutdown

Một shutdown có kiểm soát cần chuyển trạng thái theo thứ tự. Các bước có thể chạy song song khi đã xác định rõ dependency, nhưng không được đóng một tài nguyên mà công việc đang drain vẫn cần.

~~~mermaid
flowchart TD
    A["RUNNING: nhận request và task"] --> B["DRAINING: readiness=false"]
    B --> C["Ngừng nhận request và claim mới"]
    C --> D["Drain công việc đang sở hữu"]
    D --> E{"Đã hoàn tất trong deadline?"}
    E -->|Có| F["Commit/ack kết quả đã bền vững"]
    E -->|Không| G["Checkpoint hoặc cooperative cancel"]
    G --> H["Release claim an toàn / chờ lease recovery"]
    F --> I["Đóng executor và dependency"]
    H --> I
    I --> J["TERMINATED"]
~~~

### 2.1. Các giai đoạn

**Giai đoạn 1 — Đánh dấu instance đang dừng**

- Chuyển trạng thái nội bộ sang **DRAINING**.
- Đánh readiness thành false để bộ cân bằng tải ngừng gửi request mới.
- Ngừng lịch tạo công việc mới, scheduled producer và job định kỳ.
- Ghi timestamp và lý do shutdown.

**Giai đoạn 2 — Ngừng tiếp nhận**

- Dừng listener hoặc yêu cầu HTTP server ngừng nhận kết nối/request mới.
- Consumer pause/stop polling hoặc ngừng fetch batch mới.
- Ngừng claim lease mới.
- Đợi thời gian ngắn để thay đổi readiness lan tới load balancer nếu môi trường cần propagation delay.

**Giai đoạn 3 — Drain công việc đang sở hữu**

- Tiếp tục phục vụ các request đã được nhận nếu còn trong deadline.
- Giữ những connection, executor và buffer mà tác vụ đang chạy cần.
- Gia hạn lease/heartbeat khi worker vẫn còn quyền sở hữu và còn đang xử lý.
- Không cấp thêm việc mới cho worker đang drain.
- Theo dõi số tác vụ in-flight và thời gian còn lại.

**Giai đoạn 4 — Hoàn tất hoặc bàn giao**

- Tác vụ hoàn tất: lưu side effect bền vững, cập nhật trạng thái hoàn tất, rồi mới ack/commit.
- Tác vụ dài: lưu checkpoint tại ranh giới an toàn, dừng tác vụ hợp tác và release ownership bằng điều kiện đúng owner/token.
- Không thể checkpoint: ngừng gia hạn lease một cách có chủ đích và để cơ chế expiry/recovery cấp lại quyền sau khi lease hết hạn.
- Nếu broker hỗ trợ revoke callback hoặc cooperative rebalance, hoàn tất phần commit hợp lệ trước khi trả assignment.

**Giai đoạn 5 — Đóng tài nguyên**

- Đợi task runner kết thúc.
- Đóng consumer/producer, HTTP client, connection pool, scheduler và executor theo thứ tự dependency.
- Flush log/metric cần thiết và đóng file/socket.
- Xác nhận không còn worker hoạt động trước khi process kết thúc.

### 2.2. Thứ tự đóng tài nguyên

Một nguyên tắc thực tế là đóng từ đầu vào về phía xử lý, rồi đóng các dependency ở cuối:

1. Readiness và ingress.
2. Producer/scheduler tạo công việc mới.
3. Consumer/poller và cơ chế claim mới.
4. Task đang chạy và checkpoint/commit.
5. Executor sau khi task đã hoàn tất.
6. Connection pool, HTTP client và các dependency được task sử dụng.
7. Buffer pool, file, socket và telemetry exporter.
8. Log cuối cùng và process exit.

Thứ tự chính xác phụ thuộc kiến trúc. Ví dụ, consumer có thể cần connection pool để commit offset hoặc ghi checkpoint, nên pool phải còn mở đến sau commit. Không đóng database trước khi tác vụ đang drain đã lưu kết quả.

## 3. Quản lý deadline shutdown

Graceful shutdown luôn có giới hạn thời gian. Container orchestrator, process supervisor hoặc nền tảng triển khai có thể gửi tín hiệu kết thúc rồi buộc dừng process khi hết grace period.

Gọi:

- T_grace: tổng thời gian được phép từ khi bắt đầu termination.
- T_preStop: thời gian hook preStop hoặc thao tác trước tín hiệu dừng tiêu thụ.
- T_propagation: thời gian readiness thay đổi lan tới routing layer.
- T_drain: thời gian tối đa dành cho request/task đang chạy.
- T_cleanup: thời gian commit, đóng resource và flush telemetry.
- T_margin: phần dự phòng cho scheduler, GC, network và sai số vận hành.

Ngân sách phải thỏa:

\[
T_{preStop} + T_{propagation} + T_{drain} + T_{cleanup} + T_{margin} \leq T_{grace}
\]

Trong Kubernetes, countdown của **terminationGracePeriodSeconds** bắt đầu trước khi chạy **preStop**; do đó thời gian preStop tiêu thụ cùng ngân sách termination. Không cộng thêm một khoảng preStop bên ngoài grace period.

Dùng monotonic clock như **System.nanoTime()** để tính thời gian còn lại trong process. Đồng hồ wall-clock có thể nhảy do NTP hoặc thay đổi giờ hệ thống; nó phù hợp cho log/audit nhưng không phù hợp làm bộ đếm deadline.

### 3.1. Deadline lồng nhau

Mỗi request/task cần có deadline riêng ngắn hơn thời gian drain còn lại. Nếu một request có thể chờ pool 30 giây trong khi shutdown chỉ còn 10 giây, tác vụ sẽ không thể hoàn tất đúng hạn.

Ví dụ một ngân sách minh họa:

| Khoản thời gian | Ngân sách |
|---|---:|
| Tổng grace period | 45 giây |
| Propagation và hook | 5 giây |
| Drain request/task | 30 giây |
| Commit và cleanup | 5 giây |
| Safety margin | 5 giây |

Các giá trị trên chỉ là ví dụ. Hãy đo p95/p99 của thời gian drain thực tế và đặt giới hạn dựa trên SLO, thời gian tác vụ, thời gian commit và chính sách nền tảng.

### 3.2. Khi deadline sắp hết

Không nên đợi đến giây cuối mới xử lý task chưa hoàn tất. Đặt hai mốc:

- **drainDeadline**: ngừng chờ hoàn tất tự nhiên khi còn đủ thời gian cho checkpoint/cancel.
- **hardDeadline**: thời điểm process phải kết thúc trước khi orchestrator cưỡng chế dừng.

Khi tới drainDeadline:

1. Ngừng nhận thêm task.
2. Gửi cooperative cancellation tới tác vụ dài.
3. Yêu cầu checkpoint nếu tác vụ hỗ trợ.
4. Đợi checkpoint/commit trong khoảng cleanup đã dành.
5. Release ownership có điều kiện hoặc ngừng renew lease để recovery tiếp quản.
6. Đóng resource và kết thúc trước hardDeadline.

Nếu một tác vụ không hỗ trợ interruption, không được giả định **Thread.interrupt()** sẽ dừng nó ngay. Thiết kế task phải kiểm tra cancellation token ở các điểm an toàn và dùng timeout cho I/O.

## 4. Triển khai tín hiệu dừng trong ứng dụng JVM

JVM có thể nhận **SIGTERM** hoặc **SIGINT** và chạy shutdown hook. Hook không chạy trong mọi tình huống: **SIGKILL**, crash của process, mất điện hoặc **Runtime.halt()** có thể bỏ qua hook. Vì vậy, shutdown hook chỉ là đường graceful; lease expiry, durable queue và recovery là lớp bảo vệ khi process biến mất đột ngột.

### 4.1. Nguyên tắc của shutdown coordinator

Tạo một coordinator có trạng thái một chiều:

- **RUNNING**: nhận request và claim task.
- **DRAINING**: không nhận mới, chỉ hoàn tất/bàn giao việc đã sở hữu.
- **STOPPED**: resource đã đóng.

Chuyển trạng thái phải idempotent. Nếu nhận hai tín hiệu shutdown, coordinator không được chạy cleanup hai lần hoặc release một claim đã được worker khác tiếp quản.

Ví dụ pseudocode Java:

~~~java
public final class ShutdownCoordinator {
    private final AtomicReference<State> state =
        new AtomicReference<>(State.RUNNING);

    private final Readiness readiness;
    private final Ingress ingress;
    private final WorkConsumer consumer;
    private final WorkRunner runner;
    private final ResourceRegistry resources;

    public void beginDrain() {
        if (!state.compareAndSet(State.RUNNING, State.DRAINING)) {
            return; // Idempotent: đã bắt đầu dừng
        }

        readiness.markNotReady();
        ingress.stopAcceptingNewRequests();
        consumer.stopPollingAndNewClaims();
        runner.stopSchedulingNewWork();
    }

    public void shutdown(Duration totalBudget) throws InterruptedException {
        long hardDeadline = System.nanoTime() + totalBudget.toNanos();
        beginDrain();

        Duration cleanupReserve = Duration.ofSeconds(5);
        long drainDeadline = hardDeadline - cleanupReserve.toNanos();

        boolean drained = runner.awaitInFlight(remaining(drainDeadline));

        if (!drained) {
            runner.requestCooperativeCheckpointAndCancel();
            boolean safeToStop = runner.awaitCheckpointOrSafeStop(
                remaining(hardDeadline)
            );
            if (!safeToStop) {
                runner.stopRenewingUncheckpointedClaimsForLeaseRecovery();
            }
        }

        consumer.commitOnlyCompletedWork(remaining(hardDeadline));
        consumer.releaseIdleClaimsConditionally(remaining(hardDeadline));

        resources.closeInDependencyOrder(remaining(hardDeadline));
        state.set(State.STOPPED);
    }

    private Duration remaining(long deadline) {
        return Duration.ofNanos(
            Math.max(0L, deadline - System.nanoTime())
        );
    }
}
~~~

Các interface trong ví dụ là abstraction cần ánh xạ sang framework đang dùng. **commitOnlyCompletedWork()** phải biết chính xác công việc nào đã hoàn tất bền vững. **releaseIdleClaimsConditionally()** phải kiểm tra owner và fencing token. Không gọi commit chung cho toàn bộ batch nếu trong batch còn task chưa hoàn tất.

### 4.2. Dùng shutdown hook

Ví dụ đăng ký hook ở mức process:

~~~java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    try {
        shutdownCoordinator.shutdown(Duration.ofSeconds(35));
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    }
}, "graceful-shutdown"));
~~~

Hook nên gọi coordinator đã được khởi tạo trước đó. Tránh khởi tạo dependency mới trong hook hoặc phụ thuộc vào thứ tự giữa nhiều hook vì thứ tự chạy không được bảo đảm. Hook cần có deadline và log được giai đoạn đang thực hiện.

Nếu shutdown bị interrupt, ghi nhận trạng thái và tiếp tục bảo vệ tính bền vững của công việc. Không đánh dấu tất cả task hoàn tất chỉ để kết thúc nhanh.

### 4.3. Dừng ExecutorService

Với executor, **shutdown()** ngừng nhận task mới nhưng cho phép task đã submit hoàn tất. **awaitTermination()** đợi trong một khoảng thời gian. **shutdownNow()** yêu cầu dừng bằng interrupt và trả về danh sách task chưa bắt đầu; nó không bảo đảm task đang chạy lập tức kết thúc.

~~~java
executor.shutdown();

if (!executor.awaitTermination(drainTimeout.toMillis(),
                              TimeUnit.MILLISECONDS)) {
    taskRegistry.requestCooperativeCancellation();
    boolean checkpointed = taskRegistry.awaitSafeCheckpoint(cleanupTimeout);

    List<Runnable> neverStarted = executor.shutdownNow();
    taskRegistry.requeueUnstarted(neverStarted);

    if (!checkpointed) {
        taskRegistry.leaveUnfinishedWorkRecoverableByLeaseExpiry();
    }

    if (!executor.awaitTermination(cleanupTimeout.toMillis(),
                                   TimeUnit.MILLISECONDS)) {
        log.error("Executor still has active tasks at hard deadline");
    }
}
~~~

Trước **shutdownNow()**, cần biết các task chưa bắt đầu có được giữ bền vững ở queue hay chỉ tồn tại trong executor memory. Nếu queue chỉ ở heap, task bị trả về từ **shutdownNow()** phải được requeue hoặc lưu lại trước khi process kết thúc. Không bỏ qua danh sách task chưa chạy.

Không đóng pool database trong khi task còn cần connection để commit/checkpoint. Đối với virtual thread executor, việc tạo thread nhẹ hơn không thay đổi yêu cầu drain, deadline và ownership.

## 5. Ngừng nhận việc mới và drain request

### 5.1. Readiness khác liveness

- **Readiness** trả lời instance có nên nhận traffic mới hay không.
- **Liveness** trả lời process có còn hoạt động và cần restart hay không.

Khi bắt đầu shutdown, readiness nên chuyển false. Không nhất thiết đánh liveness false; làm vậy có thể khiến orchestrator restart process ngay trong lúc đang drain.

Một endpoint readiness có thể trả trạng thái không sẵn sàng khi coordinator ở DRAINING. Load balancer cần thời gian cập nhật backend. Với kết nối keep-alive, WebSocket hoặc long polling, cần chính sách riêng để kết thúc hoặc cho phép hoàn tất trong deadline.

### 5.2. HTTP ingress

Quy trình cho HTTP server:

1. Đánh readiness false.
2. Đợi routing layer ngừng gửi request mới trong thời gian propagation đã đo.
3. Ngừng accept kết nối/request mới.
4. Cho request đang chạy hoàn tất trong deadline.
5. Với request vượt deadline, hủy hợp tác và trả trạng thái phù hợp nếu kết nối còn mở.
6. Đóng listener và client resource sau khi request đã kết thúc.

Không coi việc readiness trả 503 là bằng chứng rằng không còn request mới. Hãy đo số request được nhận sau thời điểm bắt đầu drain và kiểm tra ingress thực tế.

### 5.3. Scheduled job và producer

Scheduler có thể tạo task mới trong khi shutdown đang drain. Dừng scheduler/producer trước khi đợi in-flight. Nếu không, số task đang hoạt động có thể không bao giờ về 0.

Với batch producer, ghi lại batch đã được publish bền vững và batch còn nằm trong memory. Nếu publish có thể thành công nhưng client timeout trước khi nhận response, cần idempotency key hoặc xác minh trạng thái để tránh publish trùng.

## 6. Consumer, queue và offset khi shutdown

Consumer cần phân biệt việc dừng poll với việc hoàn tất message đã nhận. Mỗi hệ thống broker có semantics riêng, nhưng nguyên tắc chung là chỉ ack/commit phần công việc đã hoàn tất bền vững.

### 6.1. Quy trình consumer drain

1. Ngừng poll/fetch batch mới hoặc pause partition.
2. Theo dõi các message đã nhận và task đang xử lý.
3. Cho các task trong deadline hoàn tất.
4. Lưu side effect bền vững.
5. Commit offset/ack cho phần đã hoàn tất theo semantics của broker.
6. Requeue/nack hoặc để visibility timeout/lease hết hạn cho phần chưa hoàn tất.
7. Đóng consumer sau khi không còn commit đang chạy.

Nếu consumer xử lý song song nhiều message trong một partition, không commit vượt qua offset của message chưa hoàn tất ở phía trước. Ví dụ, offset 101 đã xong nhưng 100 còn chạy thì commit đến 102 có thể làm broker bỏ qua 100 sau khi restart. Cần theo dõi contiguous completed offset hoặc dùng cơ chế ack per-message mà broker hỗ trợ.

### 6.2. Ví dụ offset hoàn tất không liên tục

| Offset | Trạng thái xử lý | Có thể commit đến offset tiếp theo? |
|---:|---|---|
| 100 | Đang chạy | Chưa |
| 101 | Hoàn tất bền vững | Chưa, vì 100 chưa xong |
| 102 | Hoàn tất bền vững | Chưa, vì 100 chưa xong |
| 103 | Hoàn tất bền vững | Chưa, vì 100 chưa xong |

Sau khi offset 100 hoàn tất bền vững, có thể commit đến 104 nếu broker dùng semantics commit offset kế tiếp. Hãy xác nhận convention của broker đang sử dụng.

### 6.3. Không ack trước side effect

Thứ tự an toàn thông thường:

1. Thực hiện side effect.
2. Commit dữ liệu/transaction bền vững.
3. Ghi trạng thái hoàn tất hoặc outbox trong cùng transaction nếu có thể.
4. Ack message hoặc commit offset.

Nếu ack trước side effect, process chết có thể làm message biến mất dù dữ liệu chưa được ghi. Nếu side effect hoàn tất nhưng ack chưa kịp chạy, message có thể được giao lại. Dùng idempotency key theo message/business operation để lần xử lý lại không tạo side effect trùng.

## 7. Ownership bằng lease và fencing token

Một worker có thể sở hữu công việc thông qua lease có thời hạn. Lease cho phép worker khác tiếp quản khi chủ sở hữu cũ chết hoặc mất kết nối. Tuy nhiên, chỉ dùng **lease_until** là chưa đủ: worker cũ có thể bị pause lâu, lease hết hạn, worker mới claim rồi worker cũ thức dậy và tiếp tục ghi.

Fencing token giải quyết tình huống stale owner bằng cách gắn mỗi lần claim với một generation tăng đơn điệu. Tài nguyên đích chỉ chấp nhận thao tác từ token mới nhất.

### 7.1. Bản ghi ownership tối thiểu

Một work item có thể lưu:

| Field | Ý nghĩa |
|---|---|
| work_id | Định danh công việc |
| state | READY, RUNNING, CHECKPOINTED, COMPLETED... |
| owner_id | Worker đang giữ claim |
| lease_until | Thời điểm lease hết hạn theo clock của store |
| fencing_token | Generation tăng sau mỗi lần claim |
| checkpoint_version | Phiên bản tiến độ đã lưu |
| updated_at | Thời điểm cập nhật phục vụ audit |

Thời gian lease nên được đánh giá theo clock của hệ thống lưu trữ hoặc broker sở hữu lease. Đồng hồ của hai worker có thể lệch nhau; tránh dựa hoàn toàn vào thời gian local để quyết định worker nào là chủ sở hữu.

### 7.2. Claim nguyên tử

Ví dụ SQL giả định với database hỗ trợ RETURNING; cú pháp cụ thể tùy hệ quản trị:

~~~sql
UPDATE work_item
SET owner_id = :worker_id,
    state = 'RUNNING',
    lease_until = CURRENT_TIMESTAMP + :lease_duration,
    fencing_token = fencing_token + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE work_id = :work_id
  AND (
      (state IN ('READY', 'RETRYABLE', 'CHECKPOINTED')
       AND owner_id IS NULL)
      OR
      (state = 'RUNNING' AND lease_until < CURRENT_TIMESTAMP)
  )
RETURNING fencing_token, checkpoint_version;
~~~

Worker chỉ được xử lý nếu thao tác claim thành công và nhận được fencing_token. Nếu không có row được cập nhật, công việc đang được owner khác giữ hoặc không ở trạng thái có thể claim.

Nếu hệ thống dùng broker có partition ownership hoặc visibility timeout, broker có thể cung cấp token/epoch tương đương. Hãy dùng cơ chế chính thức của broker thay vì tự tạo một owner flag trong bộ nhớ.

### 7.3. Gia hạn lease

Worker chỉ renew khi còn sở hữu đúng token:

~~~sql
UPDATE work_item
SET lease_until = CURRENT_TIMESTAMP + :lease_duration,
    updated_at = CURRENT_TIMESTAMP
WHERE work_id = :work_id
  AND owner_id = :worker_id
  AND fencing_token = :fencing_token
  AND state = 'RUNNING'
  AND lease_until >= CURRENT_TIMESTAMP;
~~~

Nếu số row cập nhật bằng 0, worker phải coi ownership đã mất hoặc trạng thái không còn hợp lệ. Ngừng side effect mới, không tiếp tục ghi theo giả định cũ và chuyển sang recovery/reconciliation.

Heartbeat interval thường nhỏ hơn lease duration đủ để chịu jitter và pause ngắn. Không đặt lease quá ngắn khiến worker khỏe bị thu hồi liên tục; cũng không đặt quá dài khiến recovery sau crash bị trì hoãn. Kiểm thử GC pause, network partition và scheduler delay để chọn giá trị.

### 7.4. Hoàn tất hoặc release có điều kiện

Hoàn tất chỉ khi owner và fencing token còn khớp:

~~~sql
UPDATE work_item
SET state = 'COMPLETED',
    owner_id = NULL,
    lease_until = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE work_id = :work_id
  AND owner_id = :worker_id
  AND fencing_token = :fencing_token
  AND state = 'RUNNING';
~~~

Release claim khi bàn giao cũng phải có điều kiện owner/token:

~~~sql
UPDATE work_item
SET state = 'CHECKPOINTED',
    owner_id = NULL,
    lease_until = NULL,
    checkpoint_version = :checkpoint_version,
    updated_at = CURRENT_TIMESTAMP
WHERE work_id = :work_id
  AND owner_id = :worker_id
  AND fencing_token = :fencing_token
  AND state = 'RUNNING';
~~~

Nếu update không tác động row nào, không được giả định release/complete đã thành công. Có thể worker đã mất lease hoặc một owner khác đã tiếp quản. Ghi lại sự kiện và đọc trạng thái hiện tại qua store trước khi quyết định bước tiếp.

### 7.5. Fencing ở nơi ghi side effect

Fencing token chỉ có tác dụng khi hệ thống nhận side effect cũng kiểm tra token hoặc version. Ví dụ:

- Database lưu **last_fencing_token** và từ chối cập nhật có token nhỏ hơn.
- Một service nội bộ nhận token trong request và kiểm tra generation hiện hành.
- Một operation dùng idempotency key duy nhất và lưu kết quả để request lặp không tạo side effect lần hai.

Khi worker B nhận token 8, nó phải kích hoạt generation 8 tại sink được bảo vệ trước khi tạo side effect. Sink lưu generation lớn nhất đã kích hoạt và từ chối thao tác có token thấp hơn; bước kích hoạt phải nguyên tử tại sink. Nếu yêu cầu là từ chối mọi side effect ngay sau thời điểm lease hết hạn hoặc claim đổi owner, sink phải kiểm tra token cùng quyền sở hữu/lease hiện hành một cách nguyên tử với lần ghi. Khi ownership store và sink là hai hệ thống riêng, cần giao thức đồng bộ fencing rõ ràng; nếu không thể bảo đảm atomicity xuyên hệ thống, dùng transaction/outbox/idempotency và ghi rõ cửa sổ chuyển giao còn lại. Không giả định sink tự biết token mới chỉ vì bảng ownership đã được cập nhật.

Nếu worker A có token 7, lease hết hạn và worker B nhận token 8 rồi kích hoạt token 8 tại sink, mọi ghi tiếp theo từ A với token 7 phải bị từ chối. Nếu chỉ kiểm tra token khi cập nhật bảng ownership nhưng không kiểm tra tại nơi tạo side effect, A vẫn có thể gửi thanh toán hoặc publish message sau khi mất quyền.

## 8. Checkpoint và phục hồi tác vụ dài

Tác vụ dài cần có ranh giới checkpoint để không phải chạy lại toàn bộ khi shutdown. Checkpoint phải mô tả tiến độ đã hoàn tất và đủ thông tin để worker mới tiếp tục.

### 8.1. Checkpoint an toàn

Một checkpoint hợp lệ cần:

- Được lưu bền vững trước khi release ownership.
- Có version tăng đơn điệu hoặc sequence rõ ràng.
- Chỉ bao gồm phần việc đã hoàn tất và side effect tương ứng đã commit.
- Gắn với work_id và fencing token đang sở hữu tại thời điểm ghi.
- Có thể được worker mới đọc và tiếp tục mà không lặp side effect không idempotent.

Không ghi checkpoint trước khi side effect tương ứng commit. Nếu checkpoint nói bước 50 đã xong nhưng side effect của bước 50 chưa bền vững, worker mới có thể bỏ qua bước đó và làm mất kết quả.

### 8.2. Checkpoint theo batch

Ví dụ một công việc xử lý 10.000 bản ghi theo batch 100:

- Lưu checkpoint sau mỗi batch hoàn tất.
- Ghi start/end key hoặc sequence đã commit.
- Khi shutdown, ngừng nhận batch mới.
- Đợi batch hiện tại commit hoặc rollback.
- Ghi checkpoint cuối cùng nếu batch đã hoàn tất.
- Release lease bằng owner/token hiện tại.

Nếu batch đang chạy bị cancel trước commit, rollback transaction và để worker mới xử lý lại batch đó. Nếu side effect nằm ở hệ thống ngoài transaction, dùng idempotency key cho từng bản ghi hoặc từng batch.

### 8.3. Outbox và transaction boundary

Khi một task cập nhật database rồi publish event, có thể xảy ra trường hợp database commit thành công nhưng publish chưa thành công. Transactional outbox lưu business update và event record trong cùng transaction; publisher gửi event sau và đánh dấu đã gửi. Điều này giúp khôi phục khi shutdown giữa hai bước.

Với các side effect không thể đưa vào cùng transaction, thiết kế saga/compensation hoặc idempotency. Không khẳng định exactly-once chỉ vì consumer commit offset sau khi handler trả về.

## 9. Phối hợp với Kubernetes và process supervisor

### 9.1. Kubernetes termination flow

Khi Pod bị terminate, Kubernetes bắt đầu grace period, chạy **preStop** nếu có, rồi gửi tín hiệu dừng tới process trong container. Khi grace period hết, process còn sống có thể bị SIGKILL. Chi tiết có thể thay đổi theo runtime và cấu hình; hãy xác nhận phiên bản nền tảng.

Các trường cần phối hợp:

- **terminationGracePeriodSeconds**: tổng thời gian cho termination.
- **preStop**: thao tác trước tín hiệu dừng; thời gian này tiêu thụ grace period.
- **Readiness probe**: loại Pod khỏi traffic mới.
- **Ứng dụng**: tự chuyển DRAINING, ngừng accept/claim và drain.
- **PodDisruptionBudget**: hạn chế số Pod bị gián đoạn đồng thời trong một số loại voluntary disruption; không thay thế durable ownership hoặc recovery.

Ví dụ manifest minh họa:

~~~yaml
spec:
  terminationGracePeriodSeconds: 60
  containers:
    - name: service
      lifecycle:
        preStop:
          exec:
            command: ["/app/bin/begin-drain"]
      readinessProbe:
        httpGet:
          path: /ready
          port: 8080
~~~

**/app/bin/begin-drain** là lệnh minh họa phải được cung cấp trong image; lệnh này gọi coordinator để đánh readiness false và ngừng nhận việc mới. Có thể thêm một khoảng chờ propagation đã đo sau khi kích hoạt drain. Ứng dụng vẫn cần xử lý SIGTERM idempotent và có deadline nội bộ ngắn hơn grace period để hoàn tất cleanup.

### 9.2. Process supervisor và systemd

Với systemd hoặc process supervisor, xác định tín hiệu gửi khi stop, thời gian chờ, hành vi khi timeout và cách restart. Đảm bảo ứng dụng nhận được SIGTERM, không bị shell wrapper nuốt tín hiệu. Nếu chạy qua shell script, dùng **exec** để process JVM thay thế shell khi phù hợp.

Cần thử shutdown qua đúng đường vận hành: rollout, scale down, node drain, service stop và restart. Chỉ gọi shutdown method trực tiếp trong unit test không xác nhận được tín hiệu từ orchestrator đã đi đến JVM.

## 10. Lab 1 — Drain HTTP request đang chạy

**Mục tiêu:** xác nhận instance ngừng nhận request mới nhưng request đã nhận được hoàn tất trong deadline.

**Thiết lập:**

- Chạy hai replica của một HTTP service thử nghiệm.
- Một endpoint test giữ request trong vài giây rồi ghi kết quả.
- Endpoint readiness phản ánh trạng thái RUNNING/DRAINING.
- Metrics ghi active request và request được nhận sau khi drain bắt đầu.

**Thực hiện:**

1. Gửi một nhóm request có thời gian xử lý dài vào replica A.
2. Đánh readiness A thành false và bắt đầu shutdown A.
3. Tiếp tục gửi request qua load balancer.
4. Quan sát request mới được chuyển sang replica B.
5. Đợi request đang chạy trên A hoàn tất.
6. Xác nhận A đóng listener và process kết thúc trước hard deadline.

**Kết quả mong đợi:**

- Không có request mới được phân phối cho A sau thời gian propagation.
- Request đã nhận trên A hoàn tất hoặc trả kết quả hủy có kiểm soát theo hợp đồng.
- Active request giảm về 0 trước khi đóng dependency.
- Replica B tiếp tục phục vụ bình thường.
- Không có lỗi do pool bị đóng trước khi request hoàn tất.

**Biến thể:** làm request dài hơn drain deadline. Xác nhận cancellation xảy ra, client nhận kết quả phù hợp và không có side effect dở dang bị báo thành công.

## 11. Lab 2 — Consumer drain không mất message

**Mục tiêu:** chứng minh message đang xử lý được hoàn tất/ack hoặc được giao lại sau shutdown.

**Thiết lập:**

- Dùng một queue/broker thử nghiệm có delivery bền vững.
- Chạy hai consumer worker A và B.
- Mỗi message có message_id duy nhất và side effect ghi vào bảng kết quả với idempotency key.
- Ghi trạng thái nhận, bắt đầu, hoàn tất, ack và redelivery.

**Thực hiện:**

1. Publish một batch message.
2. Để A nhận một số message và bắt đầu xử lý.
3. Trigger graceful shutdown A khi một message đang chạy.
4. A ngừng poll message mới và drain message hiện tại.
5. Với message hoàn tất, lưu side effect rồi ack.
6. Với message không kịp hoàn tất, không ack; release/requeue hoặc để visibility timeout hết hạn.
7. B nhận message được giao lại và tiếp tục xử lý.
8. Đối chiếu số message đã publish với số message ở trạng thái completed, retryable hoặc dead-letter.

**Kết quả mong đợi:**

- Không có message biến mất khỏi cả queue và durable store.
- Message chưa hoàn tất được giao lại hoặc có lease expiry recovery.
- Message hoàn tất có side effect bền vững trước ack.
- Message redelivery không tạo side effect trùng nhờ idempotency.
- A không ack message đang chạy dở chỉ để shutdown nhanh.

**Đối chiếu:** published = completed + retryable/queued + dead_letter + currently_owned, tính trên cùng tập message và loại trừ bản ghi trùng theo message_id. Nếu broker có trạng thái in-flight riêng, phải đưa trạng thái đó vào đối chiếu.

## 12. Lab 3 — Lease, checkpoint và fencing token

**Mục tiêu:** kiểm tra owner cũ không thể tiếp tục ghi sau khi lease hết hạn và worker mới nhận ownership.

**Thiết lập:**

- Một bảng work item có owner_id, lease_until, fencing_token, state và checkpoint_version.
- Hai worker A/B có ID riêng.
- Một sink kiểm tra fencing token trước khi chấp nhận ghi.
- Lease duration ngắn trong môi trường test để có thể quan sát recovery.

**Thực hiện:**

1. A claim work item và nhận token 1.
2. A xử lý một số bước, lưu checkpoint bền vững.
3. Trigger shutdown A; A dừng nhận việc mới và thử release claim có điều kiện.
4. Biến thể fault: kill A trước khi release; chờ lease hết hạn.
5. B claim lại work item và nhận token mới lớn hơn token của A.
6. Cố tình cho A tiếp tục gửi một side effect với token cũ.
7. Sink phải từ chối ghi từ A; B tiếp tục từ checkpoint và hoàn tất.
8. Đối chiếu owner, token, checkpoint và kết quả cuối cùng.

**Kết quả mong đợi:**

- Chỉ một token hiện hành được store chấp nhận.
- Worker A không thể renew, complete hoặc ghi side effect với token cũ.
- B đọc được checkpoint đã commit và tiếp tục đúng vị trí.
- Claim/release có điều kiện; update không khớp owner/token phải thất bại rõ ràng.
- Lease hết hạn là đường recovery khi shutdown hook không chạy.

**Biến thể race:** cho A và B cùng cố claim tại thời điểm lease hết hạn. Chỉ một thao tác claim nguyên tử được thành công. Nếu cả hai cùng ghi được, fencing/claim protocol chưa bảo vệ ownership.

## 13. Lab 4 — Shutdown khi side effect và ack nằm giữa hai bước

**Mục tiêu:** chứng minh hệ thống xử lý đúng khoảng thời gian side effect đã commit nhưng ack chưa hoàn tất.

**Thực hiện:**

1. Consumer nhận message M.
2. Handler ghi side effect vào database bằng idempotency key M.
3. Dừng process ngay sau database commit nhưng trước ack.
4. Khởi động consumer mới và để broker giao lại M.
5. Consumer mới thử thực hiện side effect lần nữa.
6. Kiểm tra idempotency store trả kết quả cũ hoặc ngăn ghi trùng.
7. Ack message sau khi xác nhận kết quả bền vững.

**Kết quả mong đợi:** message có thể được xử lý lại nhưng business side effect chỉ có một kết quả hiệu lực. Nếu không thể bảo vệ side effect bằng idempotency hoặc transaction, phải ghi rõ rủi ro duplicate và có cơ chế reconciliation.

## 14. Lab 5 — Deadline cạn và forced termination

**Mục tiêu:** chứng minh hệ thống vẫn recover khi graceful shutdown không có đủ thời gian.

**Thực hiện:**

1. Chạy tác vụ dài hơn grace period.
2. Trigger shutdown và ghi các mốc readiness, stop intake, drain, checkpoint, cleanup.
3. Đến drainDeadline, yêu cầu cooperative cancellation.
4. Xác nhận checkpoint hoặc trạng thái retryable được lưu.
5. Nếu cần, kết thúc process trước hard deadline; biến thể khác mô phỏng crash không chạy hook.
6. Khởi động instance mới và kiểm tra claim/lease recovery.
7. Xác nhận không có tác vụ mất khỏi durable store và stale worker bị fencing.

**Kết quả mong đợi:** task chưa hoàn tất được tiếp quản theo chính sách, không bị đánh dấu COMPLETED, không mất checkpoint và không có hai owner hợp lệ cùng ghi.

Không dùng SIGKILL trên production để thử nghiệm. Dùng môi trường cô lập và giới hạn số message/test data.

## 15. Đo lường và bằng chứng

Một lần shutdown chỉ được coi là thành công khi có bằng chứng ở cả tầng lifecycle, ownership và tài nguyên.

### 15.1. Metrics cần có

| Nhóm | Metric | Câu hỏi |
|---|---|---|
| Lifecycle | shutdown_started, shutdown_phase, shutdown_duration | Shutdown đi qua các giai đoạn nào và mất bao lâu? |
| Ingress | readiness, accepted_after_drain, active_requests | Instance có còn nhận request mới không? |
| Consumer | poll_enabled, in_flight_messages, ack/nack, lag | Message nào đang được giữ và đã commit chưa? |
| Ownership | active_claims, lease_renew_success/failure, lease_expired, reassigned | Có khoảng trống ownership hoặc nhiều owner không? |
| Fencing | stale_token_rejected, token_generation | Worker cũ có bị từ chối không? |
| Checkpoint | checkpoint_version, checkpoint_age, checkpoint_write_failure | Tiến độ có được lưu bền vững không? |
| Executor | active_threads, queued_tasks, rejected_tasks, termination_time | Task nào còn chạy hoặc chưa bắt đầu? |
| Pool | active, pending, acquire_timeout, close_state | Dependency còn được giữ đến khi drain xong không? |
| Buffer | in_use_bytes, outstanding_buffers, release_count | Buffer có được trả sau cancellation không? |
| Recovery | redelivery, retry, duplicate_suppressed, recovery_delay | Công việc có được tiếp quản đúng không? |

### 15.2. Log và trace

Mỗi log lifecycle nên có:

- instance_id, process_id, deployment/revision.
- shutdown_id hoặc correlation_id cho một lần shutdown.
- work_id/message_id, owner_id và fencing_token khi liên quan ownership.
- giai đoạn, timestamp UTC và thời gian còn lại trong deadline.
- kết quả claim/renew/release/commit/ack và số row được cập nhật.
- checkpoint version và vị trí đã commit.
- lý do cancellation hoặc timeout.

Không log payload nhạy cảm, token xác thực hoặc nội dung message đầy đủ. Log ownership cần đủ dữ liệu để đối chiếu nhưng phải tuân thủ quyền truy cập và retention.

### 15.3. Đối soát không mất ownership

Dùng một bảng đối soát sau mỗi lần test:

| Đại lượng | Nguồn | Điều kiện |
|---|---|---|
| Tổng work item được chấp nhận | Durable queue/store | Không thay đổi trong cửa sổ đối soát |
| COMPLETED | Store kết quả | Side effect đã commit |
| READY/RETRYABLE | Queue/store | Có thể được worker khác claim |
| RUNNING/CLAIMED | Ownership store | Có owner và lease còn hiệu lực |
| CHECKPOINTED | Store checkpoint | Có version và tiến độ bền vững |
| DEAD_LETTER | Dead-letter store | Có lý do và chính sách xử lý |
| Missing | Phép đối chiếu | Phải bằng 0 |

Tùy mô hình, trạng thái có thể loại trừ lẫn nhau hoặc một work item có checkpoint kèm state RUNNING. Định nghĩa tập đếm rõ ràng để không cộng trùng.

Invariant tổng quát:

\[
Accepted = Completed + Recoverable + Active + DeadLetter
\]

Trong đó Recoverable gồm READY, RETRYABLE hoặc CHECKPOINTED chưa có owner; Active gồm claim còn hiệu lực. Đếm theo work_id duy nhất và một snapshot nhất quán. Nếu kết quả đối chiếu lệch, không kết luận không mất dữ liệu cho đến khi giải thích được chênh lệch.

## 16. Runbook vận hành graceful shutdown

### Bước 1 — Xác nhận lý do và ngân sách

- Xác định shutdown do rollout, scale-down, node drain, restart hay sự cố.
- Xác nhận grace period của orchestrator/process supervisor.
- Kiểm tra thời gian drain p95/p99 gần nhất và số task in-flight.
- Đảm bảo replica còn lại có capacity tiếp nhận tải.

### Bước 2 — Đánh dấu DRAINING

- Đặt readiness false.
- Ghi shutdown_id và timestamp.
- Dừng scheduler/producer.
- Xác nhận routing layer bắt đầu loại instance khỏi traffic mới.

### Bước 3 — Dừng poll và claim mới

- Pause consumer hoặc ngừng fetch.
- Không claim lease mới.
- Giữ heartbeat cho task còn sở hữu nếu task vẫn tiến triển.
- Ghi danh sách work_id đang in-flight.

### Bước 4 — Drain và checkpoint

- Đợi task hoàn tất trong drain budget.
- Kiểm tra deadline lồng nhau của request và dependency.
- Với task dài, lưu checkpoint sau commit.
- Khi hết drain budget, yêu cầu cooperative cancellation.
- Không ack/commit task chưa hoàn tất.

### Bước 5 — Commit và bàn giao

- Commit side effect trước ack.
- Chỉ commit offset liên tục đã hoàn tất theo semantics broker.
- Release claim bằng owner_id và fencing_token hiện tại.
- Nếu release không thành công, đọc lại trạng thái; không tự nhận rằng ownership đã chuyển.
- Nếu process crash, để lease expiry/recovery xử lý và fencing stale worker.

### Bước 6 — Đóng tài nguyên

- Đợi executor/task runner kết thúc.
- Đóng consumer, connection pool và client theo dependency.
- Release buffer/file/socket.
- Flush telemetry/log.
- Đảm bảo process kết thúc trước hard deadline.

### Bước 7 — Xác nhận sau shutdown

- Kiểm tra instance đã rời routing.
- Kiểm tra không còn claim thuộc instance cũ, trừ lease được phép tồn tại để expiry.
- Đối soát work item theo invariant.
- Kiểm tra redelivery/retry và duplicate suppression.
- Xác nhận replica mới nhận được công việc cần recovery.
- Ghi kết quả và các trường hợp vượt deadline.

## 17. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ đóng HTTP listener | Consumer vẫn nhận việc mới | Điều phối mọi ingress/producer/consumer |
| Đánh readiness false quá muộn | Instance tiếp tục nhận traffic trong lúc đóng | Đưa readiness lên đầu shutdown |
| Ack trước khi commit side effect | Message có thể mất khi process chết | Commit bền vững trước ack |
| Commit offset vượt message chưa hoàn tất | Bỏ qua message sau restart | Chỉ commit contiguous completed offset |
| Release lease không kiểm tra owner/token | Worker cũ có thể release claim của worker mới | Conditional update bằng owner và fencing token |
| Không có fencing | Stale worker ghi sau khi lease hết hạn | Kiểm tra generation tại nơi nhận side effect |
| Dừng heartbeat ngay khi bắt đầu drain | Lease hết hạn khi task vẫn đang chạy | Renew khi còn sở hữu và đang tiến triển |
| Renew lease mãi dù task treo | Chặn recovery vô thời hạn | Deadline, progress check và cancellation |
| shutdownNow() ngay lập tức | Task đang chạy bị ngắt giữa side effect | Cooperative checkpoint trước, interrupt sau |
| Đóng pool quá sớm | Task không thể commit/checkpoint | Đóng theo dependency order |
| Chỉ dựa vào shutdown hook | Crash/SIGKILL làm mất đường graceful | Durable queue, lease expiry, idempotency |
| Không tính preStop vào grace period | Process bị SIGKILL trước cleanup | Tính một deadline tổng có safety margin |
| Checkpoint trước commit | Worker mới bỏ qua side effect chưa bền vững | Commit side effect rồi mới checkpoint |
| Không kiểm tra tác vụ chưa submit trong executor | Task trong memory biến mất khi process thoát | Requeue hoặc lưu durable trước exit |

## 18. Tiêu chí nghiệm thu

Một triển khai graceful shutdown và ownership chỉ được nghiệm thu khi:

- [ ] Readiness chuyển false trước khi ngừng phục vụ request mới.
- [ ] HTTP ingress, scheduler, producer và consumer đều ngừng nhận công việc mới.
- [ ] Số task in-flight được theo dõi và drain trong deadline.
- [ ] Lease được renew khi worker còn hợp lệ và được release có điều kiện khi bàn giao.
- [ ] Worker cũ không thể renew, complete hoặc ghi side effect bằng fencing token cũ.
- [ ] Side effect bền vững xảy ra trước ack/commit.
- [ ] Offset commit không vượt qua message chưa hoàn tất.
- [ ] Task chưa hoàn tất được checkpoint, requeue hoặc recovery qua lease expiry.
- [ ] Executor task chưa bắt đầu được lưu/requeue trước khi process kết thúc.
- [ ] Connection pool và buffer chỉ đóng sau khi tác vụ cần chúng đã hoàn tất.
- [ ] Shutdown hook có deadline và có thể chạy idempotent.
- [ ] Kịch bản crash không chạy hook vẫn recover được.
- [ ] Đối soát Accepted = Completed + Recoverable + Active + DeadLetter không có work item bị thiếu.
- [ ] Các test race, redelivery, duplicate side effect và stale owner đều có kết quả được ghi lại.
- [ ] Process kết thúc trước hard deadline với safety margin.

## 19. Mẫu báo cáo lab

~~~text
LAB ID:
Service / version / commit:
JVM / container image:
Environment / orchestrator:
Replica count:
Grace period:
Shutdown trigger:
Thời điểm bắt đầu và kết thúc (UTC):

Lifecycle:
  readiness_false_at:
  stop_ingress_at:
  stop_polling_at:
  drain_started_at:
  drain_completed_at:
  cleanup_completed_at:
  process_exit_at:

Work ownership:
  accepted_count:
  completed_count:
  recoverable_count:
  active_claim_count:
  dead_letter_count:
  missing_count:
  old_owner_id / fencing_token:
  new_owner_id / fencing_token:
  lease_renew_failures:
  stale_write_rejections:

Message handling:
  ack_count:
  nack_or_requeue_count:
  redelivery_count:
  duplicate_suppressed_count:
  committed_offset:
  highest_contiguous_completed_offset:

Checkpoint:
  checkpoint_version_before:
  checkpoint_version_after:
  checkpoint_write_failures:
  resume_position:

Resources:
  active_requests_at_exit:
  active_threads_at_exit:
  pool_active_at_close:
  outstanding_buffers_at_exit:
  open_files_or_sockets:
  cleanup_duration:

Acceptance criteria:
Observed evidence:
PASS / FAIL / INVALID / ABORTED:
Missing or duplicate work:
Deadline overrun:
Root cause / follow-up:
Owner / due date:
Evidence links:
~~~

Báo cáo phải gắn work_id/message_id với trạng thái cuối và fencing token. Một con số tổng bằng nhau chưa đủ nếu một work item bị mất và một work item khác bị đếm trùng.

## 20. Kết luận thực hành

Graceful shutdown an toàn là một giao thức chuyển giao ownership có deadline. Instance cũ ngừng nhận việc mới, hoàn tất phần việc có thể commit, checkpoint hoặc trả lại phần chưa hoàn tất, rồi mới đóng tài nguyên. Durable queue/store và lease expiry bảo vệ trường hợp process chết đột ngột; fencing token ngăn owner cũ tiếp tục ghi sau khi quyền đã chuyển; idempotency bảo vệ side effect khi message được giao lại.

Bài lab chỉ đạt khi kiểm chứng được cả đường graceful lẫn đường crash recovery, đối soát không có work item bị thiếu và chứng minh worker cũ không thể ghi bằng ownership đã hết hiệu lực.
