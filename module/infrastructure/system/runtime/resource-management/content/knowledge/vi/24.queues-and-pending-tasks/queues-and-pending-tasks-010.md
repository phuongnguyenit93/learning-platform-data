# Drain hàng đợi khi shutdown và quy tắc xử lý phần còn lại

## 1. Shutdown phải quản lý cả queue lẫn task đang chạy

Một service có thể nhận công việc từ HTTP request, message broker, scheduler, event loop hoặc producer nội bộ. Sau khi nhận, công việc có thể nằm trong queue, đang được worker xử lý, chờ retry hoặc được lên lịch cho thời điểm tương lai.

Khi process dừng, hệ thống phải quyết định rõ:

- Công việc nào được phép hoàn tất trong thời gian shutdown?
- Công việc nào chưa chạy và cần lưu lại để instance khác tiếp tục?
- Công việc nào được hủy vì không còn ý nghĩa?
- Công việc nào phải trả lại broker hoặc chuyển sang dead-letter queue?
- Resource nào đang được task giữ và ai chịu trách nhiệm cleanup?
- Khi hết grace period, hành động cưỡng bức nào được phép?

Drain là quá trình ngừng nhận việc mới, cho phần việc đã được chấp nhận tiến tới trạng thái kết thúc, rồi xử lý phần còn lại theo policy. Drain thành công không chỉ có nghĩa queue size bằng 0; còn phải tính task in-flight, delayed task, callback cleanup, acknowledgement và dữ liệu đã được lưu bền.

Trong module RUNTIME_RESOURCE_MANAGEMENT, queue cũng là resource. Mỗi phần tử có thể giữ heap object graph, payload, buffer, reference tới request context, file handle hoặc lease tới downstream resource. Queue tăng không kiểm soát có thể làm cạn heap trước cả khi worker bị quá tải.

## 2. Phân biệt các trạng thái công việc

Không gộp mọi task vào một con số pending. Một queue-based worker thường có các trạng thái:

~~~mermaid
flowchart LR
    A[Producer] --> B[Accepted]
    B --> C[Ready queue]
    B --> D[Delayed / retry]
    C --> E[In flight]
    D --> C
    E --> F{Outcome}
    F -->|Success| G[Completed]
    F -->|Retryable failure| D
    F -->|Permanent failure| H[Dead-letter]
    F -->|Cancelled| I[Cancelled]
    F -->|Shutdown handoff| J[Persisted / requeued]
~~~

| Trạng thái | Ý nghĩa | Cần làm khi shutdown |
|---|---|---|
| Ready/queued | Đã nhận nhưng worker chưa bắt đầu | Drain, persist, requeue hoặc discard theo policy |
| In-flight | Worker đang thực thi | Chờ hoàn tất hoặc yêu cầu cancellation |
| Delayed | Chưa tới thời điểm chạy | Giữ bền, reschedule hoặc bỏ nếu không còn hợp lệ |
| Retry pending | Chờ lần thử tiếp theo | Giữ attempt count/deadline và quyết định nơi retry |
| Completed | Đã xử lý thành công | Không xử lý lại |
| Dead-letter | Không thể xử lý theo policy | Giữ payload và nguyên nhân để điều tra |
| Cancelled | Đã hủy có xác nhận | Đảm bảo resource cleanup và trạng thái cuối được ghi nhận |
| Persisted/requeued | Đã bàn giao cho nơi khác | Instance hiện tại không còn quyền thực thi |

Một task chỉ nên được coi là hoàn tất khi side effect cần thiết đã commit và acknowledgement tương ứng đã được thực hiện. Đưa task ra khỏi queue chưa đồng nghĩa task hoàn tất.

## 3. Graceful drain và immediate shutdown

Graceful shutdown cho task đã được chấp nhận một khoảng thời gian để hoàn thành. Immediate shutdown yêu cầu dừng nhanh, có thể interrupt worker và bỏ các task chưa bắt đầu khỏi executor queue.

| Hành động | Graceful drain | Immediate/forced shutdown |
|---|---|---|
| Admission | Ngừng nhận việc mới | Ngừng nhận việc mới |
| Queued task | Cho worker lấy và xử lý | Có thể bị loại khỏi executor queue |
| In-flight task | Cho chạy tới deadline | Yêu cầu cancellation/interrupt |
| Delayed task | Reschedule hoặc persist theo policy | Không tự chạy task có thời điểm ở tương lai |
| Side effect | Chờ commit/ack | Có thể cần reconcile nếu kết quả không rõ |
| Resource cleanup | Thực hiện theo finally/close lifecycle | Vẫn phải cleanup; interrupt không tự đóng mọi resource |
| Kết quả | Hoàn thành phần việc trong budget | Handoff hoặc ghi nhận phần chưa hoàn tất |

Không có một policy phù hợp cho mọi task. Email gửi lại có thể tạo duplicate; thanh toán cần idempotency và reconciliation; telemetry có thể được phép drop; tác vụ cập nhật index có thể được rebuild từ nguồn chuẩn.

Hãy phân loại task trước khi viết shutdown code. Nếu không xác định được phần việc nào có thể bỏ, mặc định phải giữ lại hoặc chuyển giao phần chưa chạy thay vì xóa âm thầm.

## 4. Thứ tự shutdown: quiesce trước, drain sau

Một trình tự phổ biến:

~~~mermaid
flowchart TD
    A[Nhận tín hiệu shutdown] --> B[Đánh dấu service closing]
    B --> C[Đóng admission và readiness]
    C --> D[Dừng producer, scheduler và consumer fetch]
    D --> E[Chờ in-flight task]
    E --> F{Drain xong trước deadline?}
    F -->|Có| G[Flush, commit và ack]
    F -->|Không| H[Cancel task quá deadline]
    H --> I[Persist/requeue phần chưa chạy]
    I --> J[Cleanup resource còn giữ]
    G --> K[Đóng queue, client và executor]
    J --> K
    K --> L[Release runtime resources]
~~~

Các bước cần được điều phối theo dependency:

1. Đánh dấu service đang đóng để các endpoint và producer nội bộ không nhận công việc mới.
2. Đưa readiness xuống để load balancer ngừng gửi traffic mới.
3. Dừng scheduler, polling loop và consumer fetch trước khi drain queue.
4. Đợi các request/producer đang trong giai đoạn submit kết thúc để không có enqueue muộn.
5. Drain task đã được chấp nhận.
6. Flush hoặc commit output, acknowledgement và offset theo contract.
7. Khi hết deadline, cancel hoặc handoff phần còn lại.
8. Đóng resource mà task đã dùng, sau đó shutdown executor/runtime owner.

Nếu chỉ gọi executor.shutdown() mà scheduler vẫn submit task, các lần submit mới sẽ bị từ chối. Nếu consumer broker vẫn fetch message, queue có thể tiếp tục được lấp đầy trong lúc drain. Vì vậy, admission và producer lifecycle phải được đóng trước.

## 5. Quy tắc cho từng loại phần việc còn lại

Trước shutdown, mỗi task class nên có một disposition rõ ràng.

Một task bị drop phải có reason code, số lượng và metric. Nếu business yêu cầu bảo đảm giao nhận, task phải được persist trước khi producer coi là accepted.

| Task class | Ví dụ | Khi không kịp hoàn tất |
|---|---|---|
| Must complete | Ghi ledger, commit metadata | Persist state và handoff; reconcile nếu kết quả mơ hồ |
| Retryable | Gọi dependency lỗi tạm thời | Giữ attempt/deadline và schedule lại |
| Best effort | Metrics, analytics phụ | Có thể drop có đếm và log |
| Rebuildable | Tạo search index từ nguồn chuẩn | Lưu checkpoint hoặc để job rebuild |
| Expired | Notification đã quá deadline | Hủy và ghi reason |
| Poison/permanent failure | Payload sai schema | Dead-letter với nguyên nhân |
| In-flight non-interruptible | Native call hoặc transaction không hỗ trợ cancel | Chờ bounded deadline rồi reconcile/terminate theo owner |

Không dùng chung một queue cho task có priority và disposition khác nhau nếu chúng có thể làm starvation lẫn nhau. Task quan trọng không nên bị giữ phía sau hàng loạt best-effort task có thời gian xử lý dài.

## 6. Shutdown deadline và grace period

Shutdown thường có một deadline tổng, ví dụ orchestrator cho process một khoảng thời gian trước khi terminate cưỡng bức. Không được dùng toàn bộ thời gian đó cho drain rồi mới bắt đầu flush, close connection hoặc cleanup.

Chia ngân sách:

- Admission stop và dừng producer.
- Drain in-flight và queued task.
- Handoff/persist task chưa chạy.
- Flush output và commit/ack.
- Close resource và đợi termination.
- Headroom cho runtime hook và process exit.

Dùng deadline monotonic. Ghi lại thời điểm bắt đầu bằng System.nanoTime(), rồi ở mỗi phase tính thời gian còn lại bằng deadline trừ thời điểm monotonic hiện tại. Không dùng wall-clock để đo duration vì đồng hồ hệ thống có thể nhảy.

Không cấp mỗi phase một timeout đầy đủ độc lập. Nếu drain 20 giây, flush 20 giây và close 20 giây trong khi tổng budget chỉ 30 giây, process sẽ vượt deadline.

Nếu task có deadline riêng, effective deadline là thời điểm sớm hơn giữa task deadline và service shutdown deadline. Không kéo dài task chỉ vì service đang dừng.

## 7. Ước lượng thời gian drain

Một ước lượng thô cho queue đồng nhất là số task đang chờ chia cho completion rate đo được. Nếu có nhiều worker tương đương, throughput tổng có thể xấp xỉ tổng throughput từng worker khi không bị nghẽn downstream.

Đây chỉ là ước lượng. Nó không tính task đang chạy, task có cost rất khác nhau, retry, rate limit, queue partition, lock contention hoặc dependency slowdown.

Little's Law mô tả quan hệ giữa số công việc trung bình trong hệ thống, throughput và thời gian trung bình trong hệ thống khi hệ thống ổn định. Không dùng quan hệ này như cam kết drain khi arrival rate vẫn lớn hơn completion rate.

Để dự đoán shutdown thực tế, theo dõi:

- Queue depth và oldest task age.
- In-flight task count.
- Completion rate trong khoảng gần nhất.
- Processing duration p50/p95/p99.
- Retry/delayed count.
- Dependency latency và rate limit.
- Thời gian flush/commit/ack.
- Số worker còn hoạt động.

Nếu oldest task age tăng dù queue depth ổn định, task có thể bị starvation hoặc worker bị block. Queue size một mình không cho biết hệ thống có đang tiến triển hay không.

## 8. Java ExecutorService: shutdown và awaitTermination

Với ExecutorService, shutdown() ngừng nhận task mới và cho các task đã submit tiếp tục thực thi. awaitTermination() chờ executor kết thúc. shutdownNow() best-effort yêu cầu dừng task đang chạy, thường thông qua interrupt, và trả về các Runnable chưa bắt đầu.

Ví dụ graceful rồi forced shutdown:

~~~java
import java.util.List;
import java.util.concurrent.TimeUnit;

executor.shutdown();

boolean terminated =
    executor.awaitTermination(20, TimeUnit.SECONDS);

if (!terminated) {
    List<Runnable> neverStarted = executor.shutdownNow();
    handoffNeverStarted(neverStarted);

    terminated =
        executor.awaitTermination(5, TimeUnit.SECONDS);
}

if (!terminated) {
    reportExecutorDidNotTerminate();
}
~~~

Ý nghĩa:

- shutdown() đóng admission ở executor.
- Task đang chạy có thể hoàn tất và task trong queue tiếp tục được worker lấy.
- Nếu hết grace period, shutdownNow() yêu cầu dừng nhanh.
- Runnable được trả về chưa bắt đầu; ứng dụng phải quyết định persist, requeue hoặc discard.
- awaitTermination() false có nghĩa executor chưa kết thúc trong thời hạn chờ.

Không giả định shutdownNow() có thể giết một thread đang chạy. Java không cung cấp cơ chế an toàn để cưỡng bức dừng tùy ý một thread. Task cần hợp tác với interruption hoặc deadline.

### 8.1. Bảo toàn interrupt

Nếu thread điều phối shutdown bị interrupt, đừng nuốt tín hiệu:

~~~java
try {
    executor.shutdown();
    if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
        List<Runnable> pending = executor.shutdownNow();
        handoffNeverStarted(pending);
        executor.awaitTermination(5, TimeUnit.SECONDS);
    }
} catch (InterruptedException interrupted) {
    List<Runnable> pending = executor.shutdownNow();
    handoffNeverStarted(pending);
    Thread.currentThread().interrupt();
}
~~~

Trong code production, cleanup/handoff trong catch cũng phải bounded và không được block vô hạn. Sau khi khôi phục interrupt flag, caller ở tầng cao hơn cần quyết định cách kết thúc.

### 8.2. Runnable chưa bắt đầu không tự được lưu bền

Danh sách trả về từ shutdownNow() chỉ chứa task chưa bắt đầu theo contract của executor. Nó không tự persist payload và cũng không nhất thiết cung cấp metadata nghiệp vụ đủ để requeue.

Nếu cần handoff, mỗi task nên có envelope chứa task ID, payload reference, attempt count, deadline, idempotency key và disposition. Không dựa vào toString() của Runnable để tái tạo công việc.

Với submit(), task có thể được bọc trong FutureTask. Nếu task chưa chạy bị loại khỏi queue, Future của caller có thể không tự hoàn tất như business mong đợi. Hãy giữ registry/task handle và hoàn tất/cancel Future rõ ràng khi handoff.

## 9. Bounded queue và admission control

Một queue không giới hạn có thể giữ hàng triệu task, mỗi task giữ payload và object graph lớn. Khi producer nhanh hơn consumer, heap tăng cho tới khi GC thrash hoặc OutOfMemoryError.

Bound queue theo cả số lượng và byte estimate nếu payload có kích thước biến thiên:

- Max queued task.
- Max retained payload bytes.
- Max waiters/producers đang chờ.
- Max task age hoặc deadline.
- Max in-flight concurrency.
- Per-tenant hoặc per-priority quota.

Khi queue đầy, lựa chọn phải rõ:

- Block producer trong một timeout ngắn.
- Reject task để caller retry hoặc trả overload.
- Persist task vào durable queue.
- Drop task best-effort theo policy.
- Coalesce task trùng key nếu chỉ cần trạng thái mới nhất.

Không block event-loop thread để chờ queue capacity. Không dùng CallerRunsPolicy tùy tiện nếu task blocking có thể chạy trên thread nhận request và làm nghẽn toàn bộ ingress.

### 9.1. Admission phải đóng nguyên tử với shutdown

Có race khi một producer kiểm tra service chưa closing rồi bị preempt, shutdown bắt đầu drain, sau đó producer tiếp tục enqueue. Task mới có thể xuất hiện sau khi queue tưởng đã rỗng.

Dùng admission gate/producer registry để phối hợp:

1. Chuyển state sang CLOSING.
2. Từ chối producer mới.
3. Chờ các submit đang ở critical section hoàn tất.
4. Sau đó mới xác nhận queue snapshot và bắt đầu drain.

Executor shutdown vẫn cần bắt RejectedExecutionException vì race hoặc component khác có thể submit muộn. Rejection phải được chuyển thành kết quả nghiệp vụ rõ ràng, không bị bỏ qua.
### 9.2. Ví dụ executor có queue giới hạn

Một ThreadPoolExecutor có thể dùng ArrayBlockingQueue để giới hạn số task chờ:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
    8,
    8,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(500),
    new ThreadPoolExecutor.AbortPolicy());
~~~

Khi queue đầy và worker đã đạt giới hạn, AbortPolicy ném RejectedExecutionException. Caller phải biến rejection thành overload response, retry có backoff hoặc durable handoff theo task policy. Không bỏ exception rồi coi task đã được nhận.

ThreadPoolExecutor.getQueue().size() hữu ích cho metric và chẩn đoán nhưng chỉ là snapshot tại một thời điểm. Queue có thể thay đổi ngay sau khi đọc; không dùng snapshot này để quyết định rằng drain đã hoàn tất hoặc tự ý remove task khi executor vẫn đang chạy.

## 10. Delayed queue và ScheduledExecutorService

Delayed task chưa tới thời điểm chạy không giống ready task. Shutdown cần quyết định có chạy task trễ, reschedule ở instance khác hay bỏ.

Với ScheduledThreadPoolExecutor, hai policy quan trọng:

- setExecuteExistingDelayedTasksAfterShutdownPolicy(false): không chạy các delayed task còn lại sau shutdown theo policy này.
- setContinueExistingPeriodicTasksAfterShutdownPolicy(false): dừng tiếp tục periodic task sau shutdown.

Ví dụ:

~~~java
import java.util.concurrent.ScheduledThreadPoolExecutor;

ScheduledThreadPoolExecutor scheduler =
    new ScheduledThreadPoolExecutor(2);

scheduler.setExecuteExistingDelayedTasksAfterShutdownPolicy(false);
scheduler.setContinueExistingPeriodicTasksAfterShutdownPolicy(false);
~~~

Nếu delayed task mang business work, hãy persist lịch chạy hoặc next-run timestamp trước khi scheduler đóng. Nếu chỉ là refresh cache best-effort, có thể bỏ và để instance mới warm lại.

Không dùng queue nội bộ của scheduler làm durable scheduler. Các task đang nằm trong memory sẽ mất khi process kết thúc.

### 10.1. Retry queue

Retry cần giữ:

- Task ID và idempotency key.
- Attempt count.
- Error class/reason.
- Next eligible time.
- Absolute deadline.
- Retry budget và backoff policy.

Khi shutdown, không reset attempt count hoặc đưa toàn bộ retry về chạy ngay. Điều đó có thể tạo retry storm khi instance mới khởi động.

## 11. Consumer loop và poison pill

Với consumer tự quản lý BlockingQueue, có thể dùng sentinel/poison pill để yêu cầu worker kết thúc sau khi xử lý các phần tử đứng trước sentinel trong FIFO queue.

Điều kiện:

- Dừng producer trước khi gửi sentinel.
- Gửi đủ sentinel theo số consumer cần dừng.
- Sentinel phải được phân biệt rõ với payload hợp lệ.
- Queue bounded có thể khiến việc gửi sentinel block; phải có deadline hoặc cơ chế control channel riêng.
- Với priority queue hoặc nhiều partition, sentinel có thể không nằm sau mọi task cần drain.
- Consumer phải xử lý sentinel trong mọi exit path.

Poison pill không phải lựa chọn phù hợp cho mọi executor. ExecutorService đã có shutdown semantics riêng; không cần nhét sentinel vào Runnable queue của ThreadPoolExecutor.

Nếu consumer chết trước khi nhận sentinel, controller cần phát hiện termination và xử lý các task còn lại. Đừng chỉ đếm số sentinel đã enqueue rồi tuyên bố toàn bộ worker đã dừng.

## 12. Message broker: ack, visibility timeout và drain

Với broker, queue thường nằm ngoài process. Consumer shutdown phải quản lý message đã fetch nhưng chưa ack.

Một flow an toàn:

1. Ngừng fetch/poll message mới hoặc pause consumer.
2. Đợi handler đang chạy trong grace period.
3. Chỉ ack/commit message sau khi side effect thành công theo contract.
4. Nếu hết deadline, cancel handler nếu có thể.
5. Để message chưa ack được redeliver hoặc chủ động nack/requeue.
6. Đảm bảo xử lý lặp an toàn bằng idempotency.
7. Đóng consumer/channel sau khi offset/ack state được quyết định.

Với broker dùng visibility timeout hoặc lease, message có thể được giao lại nếu consumer giữ quá lâu mà không renew lease. Nếu shutdown bắt đầu trong lúc handler còn chạy, phải bảo đảm lease không hết trước khi handler commit, hoặc chủ động dừng và để broker redeliver.

Không ack trước rồi mới xử lý side effect nếu không có transactional protocol bảo đảm. Nếu process crash sau ack nhưng trước commit, message có thể mất khỏi queue dù business action chưa hoàn tất.

## 13. At-least-once, duplicate delivery và idempotency

Nhiều queue/broker thực tế cung cấp at-least-once delivery. Sau timeout, reconnect hoặc shutdown, một message có thể được giao lại dù lần xử lý trước có thể đã hoàn tất side effect.

Thiết kế handler để chịu duplicate:

- Dùng message ID hoặc idempotency key ổn định.
- Ghi kết quả và trạng thái xử lý trong cùng transaction khi có thể.
- Dùng unique constraint/deduplication store.
- Đảm bảo retry không tạo side effect lặp.
- Ack sau khi trạng thái đã được commit.
- Có reconciliation cho kết quả không rõ.

Không tuyên bố exactly-once chỉ vì broker có transaction hoặc consumer có ack. Exactly-once end-to-end còn phụ thuộc side effect downstream và transaction boundary.

## 14. Dead-letter queue và poison message

Một message không thể xử lý vì payload sai, schema không tương thích hoặc vi phạm invariant không nên retry vô hạn.

Quy tắc:

- Phân loại lỗi retryable và permanent.
- Giới hạn attempt count.
- Áp dụng backoff và jitter.
- Sau ngưỡng, chuyển DLQ kèm original payload/reference, message ID, attempt count và failure reason.
- Giữ correlation ID và timestamp để điều tra.
- Không đưa secret hoặc dữ liệu nhạy cảm vào log không kiểm soát.
- Có quy trình replay DLQ sau khi lỗi được sửa.

Shutdown không nên biến mọi message đang lỗi thành DLQ. Chỉ chuyển những message thỏa policy permanent/attempt limit; task bị dừng vì process shutdown có thể cần requeue mà không tăng business failure count.

## 15. Persist task trước khi xác nhận accepted

Nếu task phải sống qua restart, in-memory queue không đủ. Producer chỉ nên coi task đã được chấp nhận khi durable store/broker xác nhận đã ghi.

Các mẫu phổ biến:

- Durable broker queue.
- Database task table với trạng thái READY/LEASED/COMPLETED.
- Transactional outbox để commit business change và event intent cùng transaction.
- Write-ahead log hoặc append-only task journal.

Task record nên lưu ID, payload hoặc payload reference, createdAt, deadline, attempt, priority, idempotency key và state version.

Khi shutdown, queued task đã durable có thể được để lại cho instance khác. In-flight task cần xác định có commit, rollback hay requeue. Nếu outcome không rõ, reconciliation và idempotency là bắt buộc.

## 16. Task đang chạy: cooperative cancellation

Task in-flight có thể đang giữ socket, file, direct buffer, lock, transaction hoặc permit. Interrupt chỉ là tín hiệu; mỗi task phải có cancellation path.

Task dài nên:

- Kiểm tra interruption tại boundary hợp lý.
- Dùng blocking API có timeout.
- Propagate deadline xuống downstream call.
- Đóng stream/socket khi cancellation yêu cầu.
- Không swallow InterruptedException.
- Cleanup resource trong finally/try-with-resources.
- Không commit partial result như thành công nếu chưa đạt invariant.

Ví dụ:

~~~java
import java.io.InputStream;

void process(Task task) throws InterruptedException {
    try (InputStream input = openInput(task)) {
        while (true) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Shutdown requested");
            }

            int count = input.read();
            if (count < 0) {
                break;
            }

            processChunk(count);
        }
        commitResult(task);
    }
}
~~~

Ví dụ đơn giản hóa; nếu read() có thể block lâu, cần socket/read timeout hoặc cơ chế close input để đánh thức operation. Kiểm tra interrupt giữa các lần read không giúp ích nếu read không trả về.

Không dùng Thread.stop() hoặc cơ chế cưỡng bức thread không an toàn. Nếu một native call không thể hủy, cần deadline ở tầng process/orchestrator và reconciliation cho side effect chưa rõ.

## 17. Không giữ resource khi task đã được handoff

Khi task được persist/requeue, resource local của instance cũ phải được release:

- Trả semaphore/permit.
- Đóng response body và stream.
- Release buffer về owner.
- Đóng file handle.
- Rollback hoặc commit transaction theo policy.
- Hủy timer/callback local.
- Gỡ request context và tracing scope.

Không persist Java Runnable hoặc object graph tùy ý như payload durable. Serialize một task envelope có schema/version rõ ràng; không serialize resource handle, thread, socket hay object chứa live reference.

## 18. Queue fairness, priority và starvation trong drain

Nếu queue có priority, task low-priority có thể không bao giờ được xử lý khi high-priority liên tục tới. Khi shutdown, starvation làm drain không kết thúc dù throughput vẫn có.

Các biện pháp:

- Dừng admission trước khi drain.
- Dùng aging hoặc quota giữa priority class.
- Drain từng partition với budget rõ.
- Theo dõi oldest age theo từng class/partition.
- Có deadline hoặc expiry cho task đã lỗi thời.
- Không để retry storm chiếm toàn bộ worker.

Nếu queue FIFO nhưng task đầu rất chậm, tail task có thể bị head-of-line blocking. Có thể tách workload theo cost hoặc dependency để một task lớn không chặn tất cả.

## 19. Observability cho queue drain

Theo dõi metric theo trạng thái và theo thời gian:

| Metric | Ý nghĩa |
|---|---|
| queue_ready_depth | Số task sẵn sàng |
| queue_delayed_depth | Số task đang chờ thời điểm chạy |
| queue_oldest_age | Tuổi task cũ nhất |
| queue_wait_duration | Thời gian từ accepted tới start |
| task_processing_duration | Thời gian xử lý |
| task_end_to_end_duration | Tổng thời gian từ enqueue tới terminal state |
| task_in_flight | Task đang chạy |
| task_completed_total | Task hoàn tất |
| task_cancelled_total | Task bị hủy |
| task_rejected_total | Task bị từ chối |
| task_requeued_total | Task được handoff/requeue |
| task_dead_letter_total | Task chuyển DLQ |
| task_retry_total | Số lần retry |
| queue_drain_remaining | Số task còn lại trong drain |
| queue_drain_duration | Thời gian drain |
| shutdown_deadline_remaining | Thời gian shutdown còn lại |

Queue depth giảm nhưng in-flight tăng có thể nghĩa worker đang nhận thêm task. Queue depth bằng 0 nhưng in-flight còn 10 thì drain chưa xong.

Oldest age tăng trong khi depth không đổi có thể cho thấy worker bị block hoặc task starvation. Completion rate giảm cùng dependency latency tăng có thể chỉ ra downstream đang làm chậm drain.

Không gắn payload, task ID hoặc tenant ID không giới hạn vào metric label. Dùng bounded task type, queue name, priority class và dependency.

## 20. Runbook khi queue không drain

Khi shutdown gần deadline nhưng queue còn backlog:

1. Kiểm tra admission đã đóng chưa.
2. Xác minh producer, scheduler và broker fetch đã dừng.
3. So sánh ready, delayed, retry và in-flight count.
4. Kiểm tra oldest task age và completion rate.
5. Tìm worker bị block bằng thread dump/JFR.
6. Kiểm tra dependency timeout, connection pool và rate limit.
7. Xác định task nào có thể cancel, task nào phải persist/requeue.
8. Kiểm tra acknowledgement/offset/visibility lease.
9. Handoff task chưa chạy trước khi đóng executor.
10. Đóng resource task đang giữ và xác nhận termination.
11. Nếu outcome side effect không rõ, ghi reconciliation record thay vì đánh dấu thành công.

Không tăng grace period vô hạn để che backlog. Nếu drain thường xuyên vượt deadline, cần sửa capacity, task cost, dependency latency hoặc admission policy.

## 21. Kiểm thử shutdown và phần việc còn lại

Các kịch bản cần kiểm tra:

- Shutdown khi queue rỗng.
- Shutdown khi queue đầy.
- Producer submit đồng thời với admission stop.
- Worker hoàn tất đúng trước và đúng sau deadline.
- Task bị interrupt trong blocking I/O.
- Task bỏ qua interrupt và không kết thúc.
- Delayed/periodic task còn lịch chạy.
- Retry queue có task gần hết deadline.
- Message broker redelivery sau consumer close.
- Duplicate delivery sau khi side effect đã commit nhưng ack chưa hoàn tất.
- DLQ khi đạt attempt limit.
- Persist/requeue task chưa bắt đầu.
- Cleanup buffer/file/socket khi task bị cancel.
- Shutdown lặp lại hoặc nhiều tín hiệu shutdown.
- Executor không terminate và process phải báo trạng thái rõ.

Dùng latch/fake clock/test broker để điều khiển thứ tự và thời gian. Tránh sleep dài không xác định. Kiểm tra cả queue state, task terminal state, side effect và resource count sau shutdown.

## 22. Những sai lầm thường gặp

- **Chỉ gọi shutdown() rồi exit:** không chờ task kết thúc hoặc flush output.
- **Cho producer tiếp tục enqueue khi drain:** queue không bao giờ về 0.
- **Coi queue empty là drain complete:** task in-flight vẫn có thể đang giữ resource.
- **Dùng shutdownNow() như lệnh kill thread:** interrupt không cưỡng bức dừng task.
- **Bỏ danh sách Runnable chưa bắt đầu:** task bị mất khi executor đóng.
- **Requeue mà không idempotency:** side effect có thể chạy hai lần.
- **Ack trước commit:** message có thể mất khi process crash.
- **Retry mọi lỗi vô hạn:** poison message giữ capacity và gây tải lặp.
- **Đưa delayed task vào ready queue khi restart:** tạo burst ngoài ý muốn.
- **Không tính thời gian flush/close vào grace period:** vượt shutdown deadline.
- **Dùng queue không giới hạn:** backlog giữ heap và có thể gây OOM.
- **Block event loop để chờ queue capacity:** làm nghẽn ingress và callback.
- **Nuốt InterruptedException:** task không hợp tác với shutdown.
- **Đóng buffer/socket khi task vẫn đang dùng:** tạo use-after-release hoặc lỗi I/O khó đoán.
- **Coi task handoff là completed:** mất phân biệt giữa completed và persisted/requeued.

## 23. Checklist drain queue khi shutdown

- [ ] Xác định task class và disposition khi shutdown.
- [ ] Có state CLOSING và admission gate.
- [ ] Dừng readiness, producer, scheduler và broker fetch.
- [ ] Chờ submit đang diễn ra hoàn tất trước khi chốt drain.
- [ ] Theo dõi ready, delayed, retry và in-flight riêng biệt.
- [ ] Dùng deadline monotonic tổng cho mọi phase.
- [ ] Chờ task trong grace period có giới hạn.
- [ ] Task in-flight hỗ trợ cooperative cancellation và cleanup.
- [ ] Persist/requeue task chưa bắt đầu trước khi đóng executor.
- [ ] Chỉ ack/commit sau side effect theo contract.
- [ ] Có idempotency cho duplicate delivery/retry.
- [ ] Có attempt limit, backoff và DLQ cho permanent failure.
- [ ] Scheduled/delayed task có policy rõ khi restart.
- [ ] Không dùng queue không giới hạn hoặc waiter không giới hạn.
- [ ] Không block event loop trong lúc drain.
- [ ] Ghi metric queue age, completion rate và drain remaining.
- [ ] Xác minh executor/consumer terminated và resource đã release.
- [ ] Kiểm thử deadline, interrupt, duplicate và handoff path.

## 24. Nguyên tắc áp dụng

Drain queue là một quy trình điều phối lifecycle: đóng admission, dừng producer, chờ công việc đã nhận, rồi quyết định rõ số phận của task chưa chạy hoặc chưa hoàn tất. Executor shutdown, broker acknowledgement, delayed task và durable handoff có contract khác nhau; cần xử lý theo đúng owner của từng loại queue.

Hãy dùng deadline tổng có thể đo, queue có capacity bound, task có cancellation/timeout và idempotency, đồng thời phân biệt completed với persisted/requeued. Chỉ kết thúc shutdown khi task đã ở terminal state hoặc được bàn giao bền vững, resource được cleanup và trạng thái còn lại được ghi nhận có thể quan sát.
