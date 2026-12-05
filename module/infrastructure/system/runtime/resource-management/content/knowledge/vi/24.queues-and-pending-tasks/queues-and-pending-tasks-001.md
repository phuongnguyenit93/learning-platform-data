# Bounded queue và ngân sách bộ nhớ của backlog

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Hàng đợi là nơi request, task hoặc message chờ worker xử lý. Khi tốc độ nhận việc lớn hơn tốc độ xử lý, backlog tăng và giữ lại payload, object graph, context, future, buffer cùng tham chiếu tới resource khác.

Một queue không giới hạn có thể biến sự cố downstream chậm thành heap exhaustion. Chỉ giới hạn số task cũng chưa đủ nếu kích thước payload khác nhau rất lớn. Thiết kế cần giới hạn cả **số phần tử**, **tổng byte đang được giữ**, **thời gian chờ**, **số worker đang xử lý** và **tốc độ nhận việc**. Khi hết capacity, hệ thống phải có chính sách rõ ràng: backpressure, reject, drop, coalesce hoặc chuyển sang durable queue có quota.

## 1. Queue và backlog là gì?

Queue là cấu trúc giữ công việc chờ được xử lý theo một chính sách thứ tự, thường là FIFO. Backlog là lượng công việc đã được nhận nhưng chưa hoàn tất; nó có thể gồm task đang nằm trong queue và task đang chạy.

Một pipeline phổ biến:

```text
Producer / request ingress
          |
          v
  Admission control
          |
          v
  Bounded queue  -----> reject / defer / shed load
          |
          v
  Worker threads / consumers
          |
          v
  Downstream resource
          |
          v
  Completion / cleanup
```

Ví dụ producer nhận HTTP request và đưa công việc vào executor. Nếu worker gọi database hoặc API chậm, task chờ trong queue vẫn giữ object, payload, tracing context, callback và có thể cả buffer. Khi queue đầy, request mới phải chờ hoặc bị từ chối theo policy.

### Queue không tạo thêm capacity xử lý

Queue hấp thụ burst trong một khoảng thời gian; nó không làm worker xử lý nhanh hơn và không tăng sustainable throughput. Nếu đầu vào lâu dài nhanh hơn đầu ra, backlog vẫn tăng cho đến khi queue đầy. Một queue lớn chỉ trì hoãn thời điểm overload và làm thời gian chờ dài hơn.

## 2. Vì sao backlog tiêu thụ bộ nhớ?

Mỗi task có thể giữ nhiều hơn phần payload nhìn thấy:

- Payload byte array, decoded body, DTO hoặc object graph.
- Lambda closure và biến local được capture.
- Request metadata, authentication context và tracing/span state.
- Future, callback, promise, timer và cancellation token.
- Buffer heap/direct, Netty `ByteBuf` hoặc reference-counted object.
- Queue node, wrapper object và executor bookkeeping.
- Reference tới connection, file, stream hoặc resource owner.

Một task nhỏ trong code có thể giữ một request body lớn hoặc một object graph của hàng nghìn entity. Do đó, không nên ước lượng backlog bằng `queue.size() × kích thước class task` nếu task giữ payload biến thiên.

### Backlog còn giữ resource ngoài heap

Task đang chờ có thể giữ file handle, socket, direct buffer hoặc lease từ pool. Đây là dấu hiệu thiết kế ownership sai: thường nên giữ dữ liệu nhỏ/checkpoint trong queue và chỉ mượn resource đắt tiền khi worker bắt đầu chạy. Không giữ JDBC connection, HTTP response stream hoặc lock trong lúc task chỉ đang chờ.

## 3. Bounded queue theo số phần tử

Queue bounded đặt giới hạn `Q` cho số item được giữ:

\[
0 \leq queueDepth \leq Q
\]

Ví dụ Java `ArrayBlockingQueue` có capacity cố định:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

BlockingQueue<Runnable> queue = new ArrayBlockingQueue<>(500);
```

Queue chỉ nhận tối đa 500 task. Khi đầy, `offer()` trả `false`; `put()` chờ cho tới khi có chỗ hoặc thread bị interrupt; `add()` ném `IllegalStateException` nếu không thể thêm.

### Count limit không phải memory limit

Nếu mỗi task chỉ giữ 1 KiB, 500 task tương đối nhỏ. Nếu mỗi task giữ 8 MiB, 500 task có thể giữ khoảng 4 GiB payload, chưa tính overhead. Với payload có kích thước biến thiên, cần thêm byte budget.

## 4. Các queue Java thường gặp

| Queue | Đặc điểm | Lưu ý resource |
|---|---|---|
| `ArrayBlockingQueue(capacity)` | Mảng cố định, bounded | Capacity rõ, memory cấu trúc queue dự đoán được |
| `LinkedBlockingQueue(capacity)` | Linked nodes, có thể bounded | Constructor không truyền capacity dùng gần `Integer.MAX_VALUE`, gần như unbounded |
| `SynchronousQueue` | Không giữ phần tử; handoff trực tiếp | Producer phải gặp consumer hoặc bị reject/block theo policy |
| `PriorityBlockingQueue` | Lấy theo priority | Không có capacity bound mặc định; có nguy cơ starvation |
| `DelayQueue` | Chỉ lấy phần tử khi delay hết | Không có capacity bound mặc định |
| `LinkedTransferQueue` | Queue/transfer linh hoạt | Không phải bounded queue |

Tên `BlockingQueue` không có nghĩa queue tự bounded. Cần đọc constructor và contract của từng implementation.

## 5. ThreadPoolExecutor và queue không giới hạn

`ThreadPoolExecutor` xử lý task theo thứ tự cơ bản:

1. Tạo worker đến `corePoolSize` nếu chưa đủ.
2. Khi đã đạt core size, thử enqueue task.
3. Nếu queue không nhận task, tạo worker thêm tới `maximumPoolSize`.
4. Nếu không enqueue được và không thể tạo thêm worker, gọi rejection handler.

Với queue không giới hạn, bước 2 gần như luôn thành công, vì vậy pool thường không tăng vượt `corePoolSize`; `maximumPoolSize` ít có tác dụng. Backlog có thể tăng đến khi heap cạn.

Ví dụ cấu hình bounded:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
    8,
    16,
    30,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(400),
    new ThreadPoolExecutor.AbortPolicy()
);
```

Pool có tối đa 16 worker và queue chờ tối đa 400 task. Khi cả worker lẫn queue đều đầy, `execute()` ném `RejectedExecutionException`. Caller phải xử lý kết quả reject, ví dụ trả HTTP 429/503, defer hoặc đưa vào durable queue có quota.

### Không nhầm worker count với queue capacity

Worker count giới hạn số task chạy đồng thời; queue capacity giới hạn số task chờ. Hai giới hạn cần sizing riêng theo CPU, downstream concurrency, thời gian xử lý và memory/task.

## 6. Sizing queue bằng Little's Law

Trong hệ thống ổn định, Little's Law liên hệ số công việc trung bình trong hệ thống `L`, tốc độ đến trung bình `λ` và thời gian lưu lại trung bình `W`:

\[
L = \lambda \times W
\]

Nếu hệ thống nhận 200 task/giây và mỗi task trung bình lưu trong hệ thống 0,5 giây, số task in-flight trung bình xấp xỉ 100. `L` bao gồm task đang chờ và task đang chạy theo phạm vi đo.

Little's Law không cho biết trực tiếp capacity tối đa. Nó giúp hiểu rằng nếu queue depth tăng trong khi throughput không đổi, thời gian chờ cũng tăng. Nếu queue depth là 2.000 và throughput 200 task/giây, thời gian backlog lý tưởng để drain vào khoảng 10 giây, chưa tính task đang chạy, service time biến động và các request mới đến.

### Khi arrival rate lớn hơn service rate

Gọi `λ` là arrival rate và `μ` là throughput xử lý. Nếu:

\[
\lambda > \mu
\]

backlog tăng xấp xỉ `λ - μ` task/giây trong khoảng thời gian đó. Ví dụ nhận 300 task/giây nhưng chỉ xử lý 220 task/giây thì backlog tăng khoảng 80 task/giây. Queue capacity 4.000 task sẽ hết chỗ sau khoảng 50 giây nếu tốc độ này duy trì và chưa có backlog ban đầu.

Queue bounded làm overload hiển thị thành reject/backpressure trước khi backlog tăng vô hạn.

## 7. Sizing queue theo memory budget

Với task có kích thước tương đối đồng đều, mô hình sơ bộ:

\[
M_{backlog} \approx Q \times (B_{payload} + B_{task} + B_{queueNode})
\]

Với payload biến thiên, dùng kích thước retained bytes thực tế hoặc percentile bảo thủ:

\[
Q_{memory} \leq \frac{B_{backlog}}{B_{task,p95} + B_{overhead}}
\]

Đây là ước lượng sizing, không phải bảo đảm heap chính xác. Object header, alignment, reference graph, allocator, compressed oops, duplicate buffer và GC timing làm số thực tế khác.

### Ví dụ

Giả sử dành 256 MiB cho backlog, retained size p95 của một task là 256 KiB và overhead ước lượng 16 KiB:

\[
Q_{memory} \approx \frac{256\ MiB}{272\ KiB} \approx 963
\]

Nếu queue count limit là 2.000, memory budget sẽ giới hạn số task thực tế trước khi đạt count limit. Nếu task có thể giữ 10 MiB, cần per-task max và byte admission để không một task lớn chiếm gần hết ngân sách.

## 8. Count budget và byte budget phải phối hợp

Một queue an toàn thường có ít nhất:

- `maxItems`: số task tối đa.
- `maxBytes`: tổng retained bytes tối đa.
- `maxItemBytes`: kích thước ước lượng tối đa cho một task.
- `maxWait`: thời gian tối đa task được phép chờ.
- `maxConcurrent`: số task worker xử lý đồng thời.

Count cap ngăn hàng triệu task nhỏ tạo overhead node/future. Byte cap ngăn một số ít task lớn chiếm heap. Per-item cap ngăn một payload đơn lẻ vượt budget. Wait cap loại bỏ task đã hết giá trị trước khi xử lý.

### Ước lượng retained bytes

Không dùng chỉ `payload.length` nếu task còn giữ metadata, parsed object hoặc duplicate buffer. Ước lượng nên phản ánh phần memory task giữ trong thời gian chờ. Nếu không thể đo chính xác, dùng conservative estimate, max payload và telemetry để hiệu chỉnh.

## 9. Reserve memory trước khi nhận payload lớn

Nếu ứng dụng đọc toàn bộ request body rồi mới thử enqueue, memory đã bị tiêu thụ trước admission control. Với upload/stream lớn, nên reserve byte budget trước khi materialize hoặc đọc theo chunk:

1. Kiểm tra declared size nếu có, nhưng không tin tuyệt đối.
2. Reserve một budget tối đa hoặc quota ban đầu.
3. Đọc stream theo chunk, tăng reservation theo byte thực tế.
4. Dừng đọc/reject khi không thể reserve thêm.
5. Chuyển reservation cùng ownership cho queued task.
6. Release khi task hoàn tất, bị reject, cancel hoặc bị loại khỏi queue.

Với streaming, backpressure có thể tạm dừng upstream read khi không còn byte budget. Không buffer vô hạn để chờ reservation.

## 10. Byte budget có ownership rõ ràng

Một reservation phải có owner chịu trách nhiệm release đúng một lần. Có thể biểu diễn bằng `AutoCloseable` token:

```java
import java.util.concurrent.atomic.AtomicBoolean;

final class ByteBudget {
    private final long limit;
    private long used;

    ByteBudget(long limit) {
        if (limit <= 0) throw new IllegalArgumentException("limit must be positive");
        this.limit = limit;
    }

    synchronized Reservation tryReserve(long bytes) {
        if (bytes <= 0) throw new IllegalArgumentException("bytes must be positive");
        if (bytes > limit - used) return null;
        used += bytes;
        return new Reservation(this, bytes);
    }

    private synchronized void release(long bytes) {
        if (bytes > used) throw new IllegalStateException("Budget underflow");
        used -= bytes;
    }

    static final class Reservation implements AutoCloseable {
        private final ByteBudget owner;
        private final long bytes;
        private final AtomicBoolean closed = new AtomicBoolean();

        private Reservation(ByteBudget owner, long bytes) {
            this.owner = owner;
            this.bytes = bytes;
        }

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) owner.release(bytes);
        }
    }
}
```

`tryReserve()` trả `null` khi hết budget. Reservation là token đại diện cho byte quota; owner đóng token khi không còn giữ payload. `AtomicBoolean` ngăn double release qua các đường cleanup cạnh tranh. Ví dụ này giả định mỗi task reserve một lần và không resize reservation; nếu payload tăng trong lúc streaming, cần API reserve thêm/release bớt có kiểm soát.

## 11. Kết hợp byte budget với bounded executor

Ví dụ sau reserve trước khi submit, dùng queue count bounded và `AbortPolicy` để rejection luôn được báo về caller:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

final class BoundedTaskSubmitter {
    private final ByteBudget budget;
    private final ThreadPoolExecutor executor;

    BoundedTaskSubmitter(ByteBudget budget) {
        this.budget = budget;
        this.executor = new ThreadPoolExecutor(
            8, 8, 0, TimeUnit.SECONDS,
            new ArrayBlockingQueue<>(300),
            new ThreadPoolExecutor.AbortPolicy());
    }

    void submit(Runnable task, long retainedBytes) {
        ByteBudget.Reservation reservation = budget.tryReserve(retainedBytes);
        if (reservation == null) {
            throw new RejectedExecutionException("Backlog byte budget exhausted");
        }

        ReservedTask queued = new ReservedTask(task, reservation);
        try {
            executor.execute(queued);
        } catch (RejectedExecutionException rejected) {
            queued.discard();
            throw rejected;
        }
    }
}
```

Reservation được giữ từ lúc task được nhận cho tới khi task hoàn tất, nên budget bao gồm cả task đang chờ lẫn task đang chạy. Nếu chỉ muốn budget cho queue backlog, có thể chuyển reservation ở thời điểm worker dequeue, nhưng khi đó phải có budget riêng cho active workers. Không dùng `DiscardPolicy` hoặc rejection handler âm thầm bỏ task với mẫu code này vì reservation sẽ không được release nếu handler không báo rejection.

Trong production, task cần có max retained bytes và payload đã được reserve trước khi tạo object graph lớn. Executor cũng cần lifecycle shutdown/drain và policy cleanup cho task còn nằm trong queue khi shutdown.

### Cleanup task chưa chạy khi executor shutdown

`shutdownNow()` trả về danh sách task còn nằm trong queue nhưng không tự chạy `finally` của các task đó. Nếu reservation chỉ được release trong `Runnable.run()`, byte budget sẽ bị giữ mãi cho những task chưa bắt đầu. Dùng wrapper có thao tác `discard()` để release reservation khi task bị loại khỏi queue:

```java
import java.util.concurrent.atomic.AtomicBoolean;

interface DiscardableTask extends Runnable {
    void discard();
}

final class ReservedTask implements DiscardableTask {
    private final Runnable delegate;
    private final ByteBudget.Reservation reservation;
    private final AtomicBoolean finished = new AtomicBoolean();

    ReservedTask(Runnable delegate, ByteBudget.Reservation reservation) {
        this.delegate = delegate;
        this.reservation = reservation;
    }

    @Override
    public void run() {
        try {
            delegate.run();
        } finally {
            discard();
        }
    }

    @Override
    public void discard() {
        if (finished.compareAndSet(false, true)) reservation.close();
    }
}
```

Khi submit, truyền `ReservedTask` vào executor; nếu `execute()` ném `RejectedExecutionException`, gọi `discard()` trước khi trả lỗi. Khi shutdown cưỡng bức, duyệt các task trả về từ `shutdownNow()` và gọi `discard()` cho những task implement `DiscardableTask`. `AtomicBoolean` bảo đảm task không release hai lần nếu đường cleanup và completion cùng gọi. Với task đã được worker lấy khỏi queue, worker chịu trách nhiệm kết thúc và release trong `finally`. Rejection handler âm thầm bỏ task như `DiscardPolicy` hoặc `DiscardOldestPolicy` cần được bọc để gọi `discard()` cho task bị bỏ; nếu không, byte reservation sẽ rò rỉ. `CallerRunsPolicy` cũng cần xử lý riêng khi executor đã shutdown vì handler không chạy task trong trường hợp đó.

## 12. Không chỉ giới hạn queue: active work cũng giữ memory

Khi worker lấy task khỏi queue, queue depth giảm nhưng payload có thể vẫn được giữ trong task đang chạy. Nếu release byte reservation ngay lúc dequeue, số liệu backlog giảm nhưng tổng memory chưa giảm.

Phân biệt:

- **Queued bytes:** memory của task đang chờ.
- **Active bytes:** memory của task đang chạy.
- **In-flight bytes:** tổng queued + active + buffer trung gian.
- **Completed-but-retained bytes:** kết quả đã xong nhưng còn nằm trong cache/response/queue downstream.

Nếu mục tiêu là giới hạn memory của pipeline, reservation nên sống cho tới khi ownership của payload được chuyển hoặc giải phóng thật sự, không chỉ tới lúc task bắt đầu chạy.

## 13. Backpressure: làm chậm producer

Backpressure truyền tín hiệu rằng consumer không thể nhận thêm công việc ở tốc độ hiện tại. Tùy kiến trúc:

- Blocking producer chờ queue có chỗ.
- Non-blocking producer dùng `offer()` và xử lý khi `false`.
- Reactive Streams giảm demand/requested elements.
- Network ingress tạm dừng đọc hoặc trả 429/503.
- Broker consumer giảm số message fetch hoặc pause partition.
- Scheduler giảm tốc độ phát task.

Backpressure nên được truyền về nguồn càng sớm càng tốt. Nếu queue đã đầy nhưng ingress vẫn đọc toàn bộ body vào heap rồi mới reject, phần lớn memory cost đã phát sinh.

### Tránh block nhầm thread

Không gọi `BlockingQueue.put()` trên event loop hoặc thread phục vụ callback latency-sensitive. Blocking có thể làm ngừng xử lý các connection khác và tạo thread starvation. Dùng `offer()`/admission result hoặc API async phù hợp; chỉ block trên worker dành riêng cho blocking work.

## 14. Rejection và overload policy

Khi queue đầy, hệ thống phải chọn hành vi rõ:

| Policy | Hành vi | Phù hợp khi |
|---|---|---|
| Reject | Trả lỗi ngay, ví dụ 429/503 | Caller có thể retry/backoff hoặc báo bận |
| Block producer | Chờ có capacity | Producer là worker có thể block an toàn và có timeout |
| Caller-runs | Thread submit tự chạy task | Có thể tạo backpressure có kiểm soát và caller thread phù hợp |
| Drop newest | Bỏ task mới | Dữ liệu mới ít quan trọng hoặc có thể lấy lại |
| Drop oldest | Bỏ task cũ nhất | Chỉ cần trạng thái gần nhất; task cũ đã stale |
| Coalesce | Gộp nhiều task cùng key thành một | Refresh/cache update/state sync có thể hợp nhất |
| Shed by priority | Từ chối workload ưu tiên thấp trước | Có class/service tier rõ ràng |
| Durable defer | Ghi vào broker/disk-backed queue có quota | Cần chờ lâu và chấp nhận latency cao hơn |

Không có policy an toàn cho mọi loại task. Không drop payment, audit event hoặc command quan trọng nếu chưa có durability/idempotency contract. `DiscardOldestPolicy` và `DiscardPolicy` của executor có thể làm mất công việc; chỉ dùng khi semantics cho phép và có metric/log.

## 15. CallerRunsPolicy: backpressure nhưng có điều kiện

`CallerRunsPolicy` chạy task trên thread gọi `execute()` khi executor đầy. Nó làm producer chậm lại vì thread submit phải xử lý công việc.

Rủi ro:

- Nếu caller là HTTP request thread, latency request tăng và thread bị chiếm.
- Nếu caller là event loop, chạy task blocking có thể làm nghẽn toàn bộ event loop.
- Nếu task submit thêm task vào cùng executor, có thể tạo recursion hoặc deadlock tùy thiết kế.
- Nếu executor đã shutdown, `CallerRunsPolicy` không chạy task; với task giữ byte reservation, cần custom handler gọi cleanup `discard()` hoặc chọn `AbortPolicy` để caller xử lý rejection.

Chỉ dùng khi thread submit được phép thực thi task và task có thời gian/cost bounded. Với ingress HTTP, explicit reject thường dễ kiểm soát hơn.

## 16. Queue capacity và latency budget

Queue quá lớn có thể khiến task chờ lâu hơn deadline. Với `Q` task đang chờ và throughput trung bình `μ` task/giây, thời gian drain lý tưởng gần đúng:

\[
W_{queue} \approx \frac{Q}{\mu}
\]

Nếu có 1.000 task chờ và worker xử lý 100 task/giây, task mới ở cuối backlog có thể chờ khoảng 10 giây trong điều kiện throughput ổn định. Nếu deadline còn 2 giây, nhận thêm task đó chỉ tạo stale work.

Chọn capacity theo cả memory budget và latency SLO. Queue không nên chứa nhiều công việc hơn lượng có thể xử lý trong thời gian hữu ích của chúng.

### Deadline và enqueue timestamp

Gắn deadline hoặc enqueue timestamp vào task. Trước khi bắt đầu, worker kiểm tra task còn hạn hay không; task hết hạn có thể bị bỏ và cleanup payload. Không dùng `System.currentTimeMillis()` để đo elapsed time nếu clock có thể điều chỉnh; dùng monotonic time như `System.nanoTime()` cho timeout nội bộ.

## 17. Loại bỏ stale task và cancellation

Task có thể mất giá trị khi chờ lâu, ví dụ refresh cache cho key đã có version mới hơn hoặc request client đã disconnect. Biện pháp:

- Đính kèm deadline/TTL.
- Kiểm tra cancellation trước khi bắt đầu và giữa các bước dài.
- Coalesce task cùng key để chỉ giữ phiên bản mới nhất.
- Hủy task chưa chạy và remove khỏi queue khi có thể.
- Release byte reservation và resource ownership khi task bị loại.
- Với task đang chạy, yêu cầu cooperative cancellation; chỉ release buffer khi consumer thực sự dừng.

`Future.cancel(true)` yêu cầu interrupt nhưng không bảo đảm mọi code hoặc native call dừng ngay. Cleanup phải gắn với điểm task kết thúc thực tế.

## 18. Retry không nên tạo backlog vô hạn

Khi dependency lỗi, mỗi task có thể tạo retry task mới. Nếu retry được enqueue ngay vào cùng queue, backlog tăng thêm đúng lúc worker đang giảm throughput.

Kiểm soát:

- Retry budget theo logical operation và theo destination.
- Exponential backoff với jitter.
- Giới hạn delayed-retry queue riêng.
- Không giữ payload lớn hoặc connection lease trong lúc chờ retry.
- Hết deadline thì bỏ retry.
- Circuit breaker để từ chối sớm khi dependency unavailable.
- Không retry operation có side effect nếu không có idempotency/deduplication.

Delayed retry nên được schedule bằng timer/priority structure bounded hoặc broker có delay/retention quota. Một `ScheduledThreadPoolExecutor` có delayed queue không tự giới hạn số task pending; cần admission control riêng.

## 19. Fairness và queue theo class

Một workload lớn có thể chiếm hết queue và làm task quan trọng bị starvation. Có thể dùng:

- Queue riêng theo service/destination hoặc workload class.
- Per-tenant count/byte quota.
- Weighted fair scheduling hoặc priority có aging.
- Reserved capacity cho critical work.
- Max concurrent tasks theo dependency.

Priority queue đơn giản có thể khiến task ưu tiên thấp không bao giờ được chạy nếu high-priority task liên tục đến. Aging tăng dần priority theo thời gian chờ, nhưng cần đảm bảo comparator ổn định và không mutate priority khi phần tử đang nằm trong heap.

Không tạo queue riêng cho từng tenant không giới hạn; số queue và scheduler cũng là resource. Có thể dùng shared queue với quota/accounting theo tenant.

## 20. Durable queue không loại bỏ memory và disk budget

Nếu công việc phải tồn tại qua restart, dùng message broker hoặc persistent queue thay vì chỉ giữ trong heap. Tuy vậy, durable queue cần giới hạn riêng:

- Max message size và total retained bytes.
- Retention/TTL và số message pending.
- Disk quota, replication factor và storage headroom.
- Consumer prefetch/in-flight limit.
- Dead-letter queue và retry retention.
- Max redelivery count và poison-message policy.
- Backpressure khi broker disk hoặc consumer lag tăng.

Broker có thể giữ message trên disk nhưng consumer prefetch vẫn đưa nhiều payload vào heap. Ack quá sớm có thể mất message khi consumer crash; ack quá muộn có thể redeliver. Chọn ack semantics theo durability contract và giữ consumer in-flight bounded.

## 21. Queue nhiều tầng và tổng ngân sách

Một request có thể đi qua nhiều queue: ingress, executor, per-destination, retry, broker consumer và downstream batch. Nếu mỗi queue có capacity riêng nhưng không có tổng budget, cùng một payload có thể được copy và giữ ở nhiều tầng.

Lập sơ đồ ownership và tính:

\[
M_{pipeline} \approx \sum_i Q_i \times B_i + M_{active} + M_{buffers}
\]

Trong đó `Q_i` là số item ở queue tầng `i`, `B_i` là retained bytes/item tại tầng đó. Nếu các tầng cùng giữ một object reference, không cộng byte payload nhiều lần như thể có bản copy; nhưng vẫn tính queue node/wrapper overhead. Nếu mỗi tầng serialize/copy, tính từng representation.

Ưu tiên truyền reference/ownership khi an toàn, release buffer sau khi consumer cuối cùng xong và tránh duplicate payload giữa các queue.

## 22. Queue và virtual threads

Virtual threads làm chi phí tạo thread thấp hơn platform thread trong nhiều workload blocking, nhưng không làm biến mất giới hạn database connection, socket, heap hoặc downstream concurrency. Một triệu virtual thread đang chờ có thể giữ request context, payload, stack state và object reference đáng kể.

`Executors.newVirtualThreadPerTaskExecutor()` không phải bounded admission queue cho workload. Nếu producer submit task không giới hạn, số task chờ và memory vẫn có thể tăng. Đặt semaphore/admission gate theo downstream capacity, byte budget và deadline trước khi tạo/submit task hàng loạt.

Không dùng thread count làm proxy duy nhất cho backlog. Theo dõi queued/active/in-flight task và bytes.

## 23. Admission control trước queue

Admission control quyết định có nhận thêm công việc hay không trước khi nó chiếm resource đáng kể. Một quyết định có thể dựa trên:

- Queue depth và queued bytes.
- Active workers và downstream concurrency.
- Estimated task bytes.
- Tenant/service priority quota.
- Deadline còn lại.
- Dependency health/circuit breaker.
- CPU, heap, GC pause, direct memory và FD headroom.

Ví dụ logic:

```java
AdmissionResult admit(TaskMetadata task) {
    if (task.deadlineExpired()) return AdmissionResult.EXPIRED;
    if (task.estimatedBytes() > MAX_TASK_BYTES) return AdmissionResult.TOO_LARGE;
    if (!tenantQuota.tryAcquire(task.tenantId(), task.estimatedBytes())) {
        return AdmissionResult.TENANT_LIMIT;
    }
    if (!globalByteBudget.tryReserve(task.estimatedBytes())) {
        tenantQuota.release(task.tenantId(), task.estimatedBytes());
        return AdmissionResult.BACKLOG_FULL;
    }
    return AdmissionResult.ACCEPTED;
}
```

Đây là pseudocode minh họa; kết quả `ACCEPTED` phải đi kèm reservation token được chuyển cho task và release đúng một lần khi hoàn tất/reject/cancel. Không trả về accepted nếu quota đã reserve nhưng task chưa có owner chịu trách nhiệm cleanup.

## 24. Observability cho queue và backlog

Theo dõi theo queue/workload class/destination:

| Metric | Ý nghĩa |
|---|---|
| Queue depth | Số task đang chờ |
| Queue capacity/utilization | Tỷ lệ capacity đã dùng |
| Queued bytes | Tổng retained bytes ước lượng của task chờ |
| Active/in-flight tasks | Task đang chạy và tổng task chưa hoàn tất |
| Active bytes | Memory budget của task đang xử lý |
| Oldest task age | Tuổi task chờ lâu nhất |
| Enqueue/dequeue rate | Arrival và processing rate |
| Queue wait p50/p95/p99 | Thời gian chờ trước worker |
| Task service time | Thời gian worker xử lý |
| Rejected/dropped/coalesced count | Overload policy được kích hoạt |
| Expired/cancelled count | Stale work bị loại |
| Worker utilization | Worker bận/chờ |
| Downstream latency/error | Nguyên nhân consumer chậm |
| Heap/GC/RSS/direct memory | Tác động runtime |
| Retry queue depth/age | Backlog do retry |

Queue depth đơn lẻ không đủ: depth thấp nhưng một task 500 MiB vẫn nguy hiểm; depth cao nhưng task nhỏ và service rate tốt có thể chấp nhận được. Theo dõi cả bytes, oldest age, wait time và reject rate.

### Alert hữu ích

- Queue utilization cao kéo dài, không chỉ spike ngắn.
- Oldest task age tiến gần deadline/SLO.
- Arrival rate vượt dequeue rate liên tục.
- Queued bytes hoặc in-flight bytes vượt budget.
- Rejection/drop tăng cùng downstream latency/error.
- Heap/GC tăng cùng queue bytes.
- Worker utilization cao nhưng throughput giảm.
- Retry backlog tăng nhanh trong outage.

## 25. Quy trình điều tra backlog tăng liên tục

1. Đo enqueue rate và dequeue/completion rate.
2. Xác định queue nào tăng: ingress, executor, retry, broker hay downstream.
3. Đo queue depth, bytes, oldest age và wait-time percentiles.
4. Phân tích retained size của task: payload, closure, buffer, context và object graph.
5. Kiểm tra worker count, service time, CPU throttling và GC pause.
6. Kiểm tra downstream latency, rate limit, connection pool và lỗi.
7. Xem có retry amplification hoặc task stale không.
8. Kiểm tra producer có block trên event loop/request thread không.
9. Áp reject/backpressure, giảm concurrency hoặc shed workload ưu tiên thấp.
10. Drain backlog theo rate an toàn và theo dõi dependency recovery.
11. Sau sự cố, chỉnh queue count/byte cap, deadline, task payload và admission policy.

Không tăng queue capacity ngay khi backlog đầy mà chưa xác định service rate và memory/task. Queue lớn hơn có thể chỉ làm heap tăng và latency kéo dài.

## 26. Kiểm thử overload và cleanup

Test cần bao gồm:

1. Producer rate thấp hơn, bằng và cao hơn consumer throughput.
2. Burst ngắn rồi trở về normal rate.
3. Payload nhỏ, payload p95 và payload sát max task bytes.
4. Queue count đầy trước byte budget và ngược lại.
5. Byte budget hết trước queue capacity.
6. Worker chậm, downstream timeout hoặc unavailable.
7. Rejection handler từng loại và xác minh caller nhận kết quả đúng.
8. Task hết deadline khi còn nằm trong queue.
9. Cancellation trước khi chạy và trong lúc chạy.
10. Executor shutdown khi queue còn task và cleanup reservation.
11. Retry storm và delayed queue đầy.
12. Tenant lớn không chiếm hết capacity của tenant khác.
13. Virtual-thread task submission có admission cap.
14. Broker consumer prefetch/ack/retry và dead-letter quota.

Đo heap peak, retained bytes, GC, queue age, rejection, active worker, downstream throughput và thời gian drain sau burst. Xác minh reservation, buffer, file/socket và tracing context được release ở mọi đường success/error/cancel/reject.

## 27. Ví dụ tổng hợp: API nhận report generation jobs

Một API nhận 1.000 yêu cầu tạo report trong một phút. Mỗi task giữ filter, tenant context và dữ liệu đã parse khoảng 300 KiB; worker chỉ xử lý 20 report/giây. Nếu hệ thống nhận 16,7 task/giây trung bình, tải ổn định có thể đáp ứng. Nhưng khi burst lên 100 task/giây trong 30 giây, backlog tăng khoảng 80 task/giây, tương đương 2.400 task chờ. Chỉ riêng payload 300 KiB đã xấp xỉ 703 MiB, chưa tính object overhead và task đang chạy.

Thiết kế có kiểm soát:

1. Giới hạn request body và parse trước admission.
2. Reserve byte budget theo retained size ước lượng trước khi giữ task.
3. Dùng queue count bounded và global/tenant byte cap.
4. Giới hạn worker theo CPU và downstream/report engine capacity.
5. Gắn deadline; report hết hạn khi chờ lâu được loại và cleanup.
6. Khi queue đầy, trả 429/503 kèm retry guidance hoặc ghi durable job nếu contract hỗ trợ.
7. Không retry ngay; dùng delayed retry có jitter và budget riêng.
8. Theo dõi queue depth, bytes, oldest age, enqueue/dequeue rate và report duration.
9. Khi burst qua đi, drain backlog ở tốc độ không làm nghẽn downstream.
10. Nếu cần xử lý qua restart, chuyển sang broker persistent với message size, retention, prefetch và disk quota rõ ràng.

Queue capacity được chọn từ memory budget và thời gian chờ tối đa. Nếu chỉ có 256 MiB dành cho backlog và mỗi task giữ 300 KiB, capacity byte thực tế chỉ khoảng 873 task trước overhead; count cap nên thấp hơn sau khi tính headroom và active work. Hệ thống phải từ chối hoặc defer phần còn lại thay vì giữ chúng trong heap.

## 28. Checklist review

Khi review queue/backlog, hãy kiểm tra:

1. Queue implementation có bounded count thật không?
2. Capacity có được sizing theo retained bytes/task và memory headroom không?
3. Có `maxItemBytes`, aggregate byte budget và per-tenant quota không?
4. Byte reservation được acquire trước materialization và release đúng một lần không?
5. Budget bao gồm queued, active hay cả hai; ownership được chuyển ở đâu?
6. ThreadPoolExecutor queue có unbounded khiến `maximumPoolSize` mất tác dụng không?
7. Rejection policy có phù hợp semantics; có âm thầm drop task không?
8. Producer có block trên event loop/request thread không?
9. Có deadline/TTL và xử lý stale task không?
10. Retry/delayed queue có bounded, backoff, jitter và retry budget không?
11. Có queue fairness và tenant isolation không?
12. Resource đắt tiền có bị giữ trong lúc task chờ không?
13. Durable broker có message/disk/retention/prefetch quota không?
14. Virtual thread/task submission có admission cap không?
15. Có metric queue depth/bytes/age/wait, arrival/dequeue, reject và downstream latency không?
16. Shutdown/cancel/reject có cleanup payload, reservation và buffer không?

## 29. Những điểm cần ghi nhớ

- Backlog giữ payload, task context, future, buffer và reference tới resource; queue không giới hạn có thể làm heap cạn.
- Queue bounded theo count cần đi cùng byte budget khi kích thước task biến thiên.
- `LinkedBlockingQueue` không truyền capacity có giới hạn gần `Integer.MAX_VALUE`; `PriorityBlockingQueue` và `DelayQueue` cũng không tự bounded.
- Queue lớn chỉ hấp thụ burst trong thời gian ngắn; nếu arrival rate lớn hơn service rate, backlog vẫn tăng.
- Little's Law `L = λ × W` liên hệ số task in-flight, arrival rate và thời gian lưu lại.
- ThreadPoolExecutor với unbounded queue thường không tăng worker vượt core size; `maximumPoolSize` không cứu được backlog vô hạn.
- Sizing cần cả queue count, retained bytes, active work, latency budget và downstream capacity.
- Reserve byte budget trước materialization; chuyển reservation cùng ownership và release ở mọi đường success/error/reject/cancel.
- Backpressure/reject sớm tốt hơn đọc và giữ payload rồi mới phát hiện queue đầy.
- Không block event loop; chọn overload policy theo semantics và không âm thầm drop task quan trọng.
- Deadline/TTL loại stale work; retry cần delayed queue bounded, backoff, jitter và retry budget.
- Durable queue chuyển một phần backlog sang disk/broker nhưng vẫn cần message, retention, disk và prefetch limits.
- Virtual threads không thay thế admission control hoặc downstream resource limits.
- Theo dõi queue depth, queued bytes, oldest age, wait time, arrival/dequeue rate, active work, rejection, heap/GC và downstream health.

Bounded queue và memory budget phải được thiết kế cùng nhau. Khi giới hạn count lẫn bytes, nhận việc theo admission policy, truyền backpressure, loại stale task và release ownership đúng lúc, backlog có thể hấp thụ burst mà không biến dependency chậm thành sự cố heap, thread hoặc connection pool trên toàn hệ thống.
