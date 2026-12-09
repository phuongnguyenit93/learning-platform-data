# Tách tác vụ bảo trì khỏi luồng xử lý yêu cầu chính

## Mục tiêu của bài học

Ứng dụng lưu trữ bằng tệp cần phục vụ request trực tuyến và chạy maintenance như compaction, backup, index rebuild, checksum scan và cleanup. Các tác vụ này có thể kéo dài, dùng nhiều I/O và giữ lock. Nếu chạy trong request thread, chúng làm tăng latency, chiếm worker và có thể khiến request bình thường bị nghẽn.

Bài học này thiết kế cách chuyển công việc sang background worker với queue có giới hạn, task intent bền vững, coordination giữa process, retry, checkpoint, shutdown và recovery. Ví dụ dùng Java 11 trở lên.

## 1. Phân biệt request work và maintenance work

Request work tạo kết quả trực tiếp cho caller: lookup, read, write, publish một record hoặc đọc manifest. Maintenance work phục vụ sức khỏe store: compaction, backup, rebuild index, checksum scan, cleanup, WAL checkpoint, migration và restore preparation.

Request có deadline ngắn. Maintenance thường có thể chạy lâu hơn, chia chunk và được schedule. Request chỉ nên validate, authorize và tạo task intent; worker thực hiện công việc tốn thời gian.

## 2. Vì sao chạy maintenance trong request thread gây vấn đề?

Compaction có thể đọc nhiều segment, ghi output lớn, cấp phát buffer và giữ metadata lock. Nếu endpoint thực hiện trực tiếp, HTTP worker bị chiếm; client timeout rồi retry có thể tạo thêm compaction trùng. Khi pool đầy, cả lookup nhỏ cũng phải chờ.

Tách luồng giúp đặt concurrency và priority riêng, nhưng không tự cô lập disk, page cache, CPU, heap hoặc file handles. Vẫn cần resource budget.

## 3. Kiến trúc tổng quát

~~~text
Request -> validate/authorize -> persist task intent -> accepted(taskId)
                                           |
                                           v
                                  durable task queue
                                           |
                                    scheduler/claim
                                           |
                                    bounded workers
                                           |
                                  storage coordinator
                                           |
                                       file store
~~~

Durable queue là nguồn sự thật. Scheduler chỉ đánh thức worker; in-memory executor không phải nơi duy nhất giữ task.

## 4. Handoff và response contract

Dùng trạng thái rõ ràng:

| Trạng thái | Ý nghĩa |
|---|---|
| ACCEPTED | Task intent đã được ghi bền vững |
| DUPLICATE | Idempotency key trùng, trả task ID hiện có |
| REJECTED | Queue/budget không cho nhận task |
| RUNNING | Worker đã claim |
| SUCCEEDED | Công việc hoàn tất |
| FAILED | Thất bại cuối |
| NEEDS_REVIEW | Cần operator xử lý |

Không báo backup hoàn tất khi mới enqueue. Chỉ trả ACCEPTED sau khi task intent đã được persist theo durability policy.

## 5. Bounded queue và admission control

Giới hạn queue theo task count, bytes in flight, disk reserve, worker concurrency và oldest task age. Khi queue đầy, từ chối hoặc trì hoãn task với trạng thái rõ. Không âm thầm bỏ task đã accepted.

CallerRunsPolicy không phù hợp nếu submit từ request thread vì nó có thể chạy maintenance ngay trên request thread. Dùng AbortPolicy hoặc rejection handler không thực thi task tại caller.

## 6. Java: executor có giới hạn

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

static ThreadPoolExecutor newMaintenanceExecutor() {
    return new ThreadPoolExecutor(
        2,
        4,
        30,
        TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(128),
        new ThreadPoolExecutor.AbortPolicy()
    );
}
~~~

Sizing phải dựa trên workload. Một pool riêng vẫn có thể làm nghẽn disk nếu số worker hoặc byte budget quá lớn.

## 7. Durable task intent và outbox

Nếu request cập nhật lifecycle metadata rồi enqueue cleanup, hai thay đổi phải có consistency protocol. Ghi metadata thành công nhưng mất task sẽ để lại orphan; ghi task trước nhưng metadata thất bại có thể khiến worker xóa object active.

Dùng journal/outbox hoặc transaction protocol để ghi state transition và task intent cùng một commit logic. Persist trước khi trả accepted. Khi dispatch bị từ chối, task vẫn nằm trong durable queue.

## 8. Idempotency key

Client có thể retry request sau timeout. Dùng key gắn với operation và input generation, ví dụ compact store-primary gen-42. Request trùng nhận task ID hiện có.

Không deduplicate chỉ theo task type: hai backup cùng loại nhưng khác snapshot point là hai task khác nhau. Worker cũng cần commit marker để phát hiện side effect đã hoàn tất trước crash.

## 9. Task state machine

~~~text
PENDING -> CLAIMED -> RUNNING -> SUCCEEDED
                         |  \
                         |   -> FAILED / NEEDS_REVIEW
                         v
                     RETRY_WAIT -> PENDING
~~~

Persist state/version và attempt metadata. Recovery phải reconcile task CLAIMED/RUNNING sau restart, vì side effect có thể đã xảy ra trước khi trạng thái SUCCEEDED được ghi.

## 10. Lease và fencing token

Nhiều process có thể cùng thấy một task. Claim cần atomic version update hoặc lock protocol. Lease cho phép reclaim khi worker crash, nhưng worker cũ có thể thức dậy sau khi lease hết hạn.

Dùng fencing token tăng đơn điệu và kiểm tra token tại điểm publish/commit. Worker stale không được phép cập nhật CURRENT hoặc xóa generation chỉ vì trước đó nó từng sở hữu task.

## 11. Chia công việc thành chunk

Scan checksum hoặc compaction lớn nên chia theo segment, file, byte range hoặc time slice. Mỗi chunk có checkpoint/progress marker. Tại chunk boundary:

1. Hoàn tất record/frame hiện tại.
2. Force/checkpoint theo policy.
3. Release lock không cần giữ xuyên suốt.
4. Kiểm tra cancellation, deadline và disk budget.
5. Schedule chunk tiếp theo.

Không yield giữa một metadata transition chưa commit.

## 12. Giới hạn I/O và disk usage

Thread count không đủ để kiểm soát tải. Đặt max bytes mỗi chunk, max duration, max concurrent streams, max open channels, max temporary disk usage và write-rate budget nếu có.

Compaction cần reserve đủ chỗ cho output trong lúc source vẫn tồn tại. Backup cần pin snapshot và theo dõi generation bytes được giữ lại. Khi disk free xuống thấp, pause task không khẩn cấp trước khi volume đầy.

## 13. Phối hợp compaction với generation

Compaction đọc source generation đã pin và ghi output generation riêng. Sau khi verify checksum/index và force artifact, worker lấy metadata lock, kiểm tra expected CURRENT/fencing token rồi mới publish pointer.

Nếu request đã publish generation mới trong lúc compaction chạy, output dựa trên base cũ có thể stale. Worker phải rebase, abort hoặc merge theo protocol. Không ghi đè CURRENT mù quáng.

## 14. Backup và cleanup có lifecycle gate

Backup pin snapshot/checkpoint và mọi artifact được tham chiếu; ghi high-water mark và WAL range. Cleanup chỉ xóa generation không còn CURRENT, manifest reference, reader pin, backup/restore/migration pin và rollback retention.

Task chứa generation identity bất biến. Worker revalidate trước khi copy hoặc delete, kể cả khi task đã nằm trong queue nhiều giờ.

## 15. Priority và fairness

Có thể chia priority: recovery critical, cleanup disk pressure, backup scheduled, compaction optimization, full integrity scan. Weighted scheduling tránh task low priority bị starvation.

Không cho caller tự đặt priority cao tùy ý. Authorization và policy quyết định. Coalesce trigger trùng nếu chúng cùng target snapshot/generation và semantics cho phép.

## 16. Retry và deadline

Retry task nền cần classifier lỗi, exponential backoff, jitter, max attempts, deadline và retry budget. Persist notBefore và error code. Không retry permission denied như network outage; không retry disk full với tốc độ cao.

Trước mỗi retry, kiểm tra generation/source vẫn hợp lệ và output có thể đã được publish. Task hết budget chuyển NEEDS_REVIEW hoặc dead-letter.

## 17. Scheduled maintenance

Scheduler cần timezone, missed-run policy, overlap policy và idempotency key theo scheduled window. Nếu lần backup trước chưa xong, policy có thể skip hoặc coalesce trigger mới thay vì tạo backlog vô hạn.

Jitter lịch giữa nhiều instance để tránh cùng lúc chạy backup/compaction. Ghi audit mỗi lần schedule, skip, start và finish.

## 18. Cancellation

Cancellation chỉ có hiệu lực tại safe checkpoint. Trước start, task có thể CANCELLED. Giữa chunk, worker persist progress rồi dừng. Trong atomic publish, worker phải hoàn tất hoặc ghi recovery state rõ.

Không xem Thread.interrupt là rollback. I/O có thể không dừng ngay; worker cần cancellation flag và checkpoint.

## 19. Shutdown và startup recovery

Shutdown: ngừng nhận task mới, persist intent, ngừng dispatch, chờ chunk hiện tại trong timeout, checkpoint, release lock/pin và để task chưa xong trong durable queue.

Startup: replay queue, validate checksum/schema, reconcile RUNNING/CLAIMED, kiểm tra commit marker, phục hồi lease/fencing và dispatch theo concurrency/rate limit. Không chạy toàn bộ backlog cùng lúc.

## 20. Metrics bảo vệ request path

Theo dõi đồng thời:

| Request | Maintenance |
|---|---|
| p50/p95/p99 latency | Queue depth/oldest age |
| Throughput/error rate | Active workers theo type |
| Request worker saturation | Bytes read/written |
| Timeout/rejected request | Lock wait/hold |
| Cache hit/miss | Disk free/temp usage |
|  | Retry/dead-letter/pin age |

Nếu request p99 tăng khi maintenance I/O tăng, giảm worker hoặc byte budget. Alert theo tác động và SLO, không chỉ theo task count.

## 21. Operator controls

Cần pause/resume theo task type hoặc root, nhưng pause phải bền vững và không bỏ qua task đang commit. Có thể cung cấp cancel, retry, inspect, quarantine và dead-letter review với audit trail.

Alert khi queue age vượt deadline, disk reserve thấp, backup miss window, lease stale, fencing conflict hoặc retry budget cạn.

## 22. Java: dispatcher không chạy task trên caller

~~~java
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;

final class MaintenanceDispatcher {
    private final ThreadPoolExecutor executor;

    MaintenanceDispatcher(ThreadPoolExecutor executor) {
        this.executor = executor;
    }

    boolean submit(Runnable task) {
        try {
            executor.execute(task);
            return true;
        } catch (RejectedExecutionException full) {
            return false;
        }
    }
}
~~~

Với durable task, dispatcher nhận task ID. Nếu executor từ chối, task vẫn pending trong journal và scheduler sẽ thử dispatch lại. Chỉ bắt rejection theo contract; lỗi khác phải được ghi nhận.

## 23. Java: worker chạy một chunk

~~~java
interface ChunkedTask {
    String taskId();
    boolean runNextChunk() throws Exception;
    void checkpoint() throws Exception;
    boolean isCancelled();
}

final class ChunkWorker implements Runnable {
    private final ChunkedTask task;
    private final Runnable reschedule;

    ChunkWorker(ChunkedTask task, Runnable reschedule) {
        this.task = task;
        this.reschedule = reschedule;
    }

    @Override
    public void run() {
        try {
            if (task.isCancelled()) {
                task.checkpoint();
                return;
            }

            boolean complete = task.runNextChunk();
            task.checkpoint();

            if (!complete && !task.isCancelled()) {
                reschedule.run();
            }
        } catch (Exception failure) {
            throw new RuntimeException(
                "Maintenance failed: " + task.taskId(),
                failure
            );
        }
    }
}
~~~

Đây là skeleton. Coordinator phải persist claim, progress và retry state. Mỗi lần dispatch nên tạo invocation mới từ task ID; không submit cùng mutable Runnable đồng thời.

## 24. Kiểm thử isolation và saturation

Test cần xác minh:

- Queue đầy không làm request thread chạy maintenance.
- Rejected task không bị mất nếu đã accepted.
- Worker concurrency không vượt giới hạn.
- Request p95/p99 đo được khi maintenance chạy.
- Pause giữa chunk không làm hỏng state.
- Restart phục hồi task pending/running.
- Stale worker không publish.
- Backup pin generation.
- Cleanup không xóa generation còn reader pin.

Dùng latch/barrier để điều khiển interleaving; tránh sleep cố định.

## 25. Fault injection

Inject crash hoặc lỗi tại các điểm:

- Sau persist task, trước response.
- Sau claim, trước RUNNING.
- Giữa chunk, trước checkpoint.
- Sau output write, trước force.
- Sau force, trước publish.
- Sau publish, trước SUCCEEDED.
- Lease hết hạn khi worker cũ vẫn chạy.
- Shutdown khi worker đang commit.
- Disk full, permission denied, filesystem unavailable.
- Durable queue record bị truncate/corrupt.

Sau restart, xác minh accepted task không mất, side effect không bị nhân đôi và state được reconcile đúng.

## 26. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chạy compaction trong request | Latency tăng | Durable handoff |
| Queue không giới hạn | Heap/backlog tăng | Bounded queue |
| CallerRunsPolicy | Request chạy maintenance | Abort/reject |
| Chỉ dùng memory queue | Mất task khi restart | Durable journal |
| ACK trước persist | Task biến mất | Persist intent rồi ACK |
| Lease không fencing | Worker stale publish | Fencing tại commit |
| Chỉ giới hạn thread | I/O vẫn bão hòa | Byte/time/disk budget |
| Giữ lock xuyên task dài | Request bị block | Chunk và release |
| Backup không pin snapshot | Backup inconsistent | Pin generation/checkpoint |
| Cleanup không revalidate | Xóa active data | Lifecycle gate |
| Không checkpoint | Restart làm lại quá nhiều | Durable progress |
| Shutdown bỏ queue | Mất accepted work | Persist và reconcile |

## 27. Quy trình triển khai

1. Phân loại task và resource profile.
2. Định nghĩa accepted/rejected/completed.
3. Tạo task ID, idempotency key và input reference bất biến.
4. Persist intent trước response.
5. Dùng bounded queue/executor và rejection policy phù hợp.
6. Đặt concurrency, byte, time và disk budget.
7. Claim bằng lease/version và fencing tại commit.
8. Chia task dài thành chunk có checkpoint.
9. Pin snapshot/generation và revalidate trước publish/delete.
10. Retry với classifier, backoff, deadline và budget.
11. Expose progress, metrics và operator controls.
12. Shutdown có trật tự, recover queue khi startup.
13. Test saturation, concurrency, crash và filesystem failure.
14. Đo request SLO trong khi maintenance chạy.

## Checklist thiết kế

- Request chỉ handoff và trả trạng thái accepted rõ ràng?
- Task intent durable trước ACK?
- Queue giới hạn task count và byte backlog?
- Rejection không chạy maintenance trên request thread?
- Có idempotency key?
- Task input gắn generation/snapshot bất biến?
- Claim có lease/version và fencing?
- Task dài chia chunk và checkpoint?
- Có byte/time/disk budget?
- Backup pin snapshot và cleanup revalidate?
- Lock được nhả giữa chunk khi an toàn?
- Retry có classification, jitter, deadline và budget?
- Durable queue là source of truth?
- Shutdown/restart reconcile task?
- Metrics thể hiện request SLO và maintenance backlog?
- Có pause/resume, dead-letter và operator review?
- Fault injection bao phủ write/force/publish/ACK?

## Kết luận

Tách maintenance khỏi request path giúp request có latency dễ dự đoán và cho phép công việc nền chạy theo resource budget riêng. Một executor riêng nhưng queue không giới hạn hoặc I/O không được điều tiết vẫn có thể làm nghẽn disk, heap và file handles.

Với task cần sống qua restart, persist intent trước khi trả accepted, dùng idempotency key, lease và fencing token, chia công việc thành chunk có checkpoint rồi reconcile sau crash. Backup phải pin snapshot; compaction phải publish theo expected base; cleanup phải kiểm tra lifecycle trước khi xóa.

Đo request latency cùng maintenance backlog và I/O utilization để điều chỉnh budget. Khi handoff, task state, coordination, shutdown và recovery được thiết kế rõ, ứng dụng có thể bảo trì store liên tục mà không biến request path thành nơi chờ các công việc dài.

