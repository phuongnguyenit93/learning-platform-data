# Rủi ro tích tụ tác vụ trong executor có hàng đợi không giới hạn

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Một executor giúp giới hạn số worker thread và tách việc nhận tác vụ khỏi việc thực thi. Tuy nhiên, nếu executor dùng hàng đợi không giới hạn, tác vụ có thể tích tụ nhanh hơn tốc độ xử lý, giữ lại payload và object graph, làm heap tăng, thời gian chờ kéo dài và cuối cùng khiến ứng dụng cạn bộ nhớ hoặc mất khả năng phục vụ.

Rủi ro này thường không xuất hiện ngay khi tải thấp. Khi tốc độ gửi tác vụ cao hơn tốc độ worker hoàn thành, backlog tăng dần. Nếu mỗi task giữ request, byte array, entity hoặc context lớn, queue trở thành một vùng lưu trữ trong heap. Tăng số worker không phải lúc nào cũng giải quyết được vấn đề: CPU, database, connection pool hoặc dịch vụ downstream có thể đã bão hòa. Cần hiểu cơ chế queue, giới hạn số tác vụ đang chờ, tạo backpressure và từ chối công việc có kiểm soát.

## 1. Executor, worker và task queue

Executor nhận một tác vụ, lưu hoặc chuyển tác vụ đến nơi thực thi, rồi để worker chạy tác vụ đó. Với `ThreadPoolExecutor`, các thành phần chính gồm:

- **Core pool size:** số worker mục tiêu được duy trì trong điều kiện bình thường.
- **Maximum pool size:** số worker tối đa executor có thể tạo.
- **Work queue:** nơi giữ các task đang chờ worker.
- **RejectedExecutionHandler:** chính sách xử lý khi executor không thể nhận thêm task.
- **Worker thread:** thread lấy task từ queue và thực thi `Runnable`/`Callable`.

Một task đang nằm trong queue chưa chạy nhưng vẫn là object sống. Nó có thể giữ closure, lambda capture, request body, context, buffer, entity hoặc các object mà task tham chiếu. Vì vậy, queue có chi phí bộ nhớ tỷ lệ với số task và kích thước object graph được giữ.

### Luồng xử lý của ThreadPoolExecutor

Với `ThreadPoolExecutor`, thứ tự xử lý khi nhận một task mới về cơ bản là:

1. Nếu số worker hiện tại nhỏ hơn `corePoolSize`, thử tạo worker mới để chạy task.
2. Nếu đã đạt core size, thử đưa task vào queue.
3. Nếu queue không nhận được task (ví dụ queue đã đầy), thử tạo worker mới cho đến `maximumPoolSize`.
4. Nếu không thể thêm worker hoặc executor đã shutdown, gọi `RejectedExecutionHandler`.

Điểm này quan trọng khi queue không giới hạn: queue gần như luôn nhận được task, nên executor thường không cần tăng worker vượt `corePoolSize`. `maximumPoolSize` vì thế hầu như không có tác dụng mở rộng trong trường hợp này. Đây là hành vi dễ bị hiểu nhầm khi cấu hình core nhỏ, max lớn nhưng queue lại không giới hạn.

## 2. Hàng đợi không giới hạn trong Java

Một số factory tiện dụng trong `Executors` tạo executor với queue không giới hạn:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService fixed = Executors.newFixedThreadPool(8);
ExecutorService single = Executors.newSingleThreadExecutor();
```

`newFixedThreadPool(8)` dùng số worker cố định và một `LinkedBlockingQueue` không giới hạn theo cấu hình mặc định của factory. `newSingleThreadExecutor()` dùng một worker và queue không giới hạn. Nếu producer gửi task nhanh hơn worker hoàn thành, task chờ có thể tăng liên tục.

`LinkedBlockingQueue` có constructor cho phép chỉ định capacity. Khi dùng constructor không truyền capacity, giới hạn thực tế là `Integer.MAX_VALUE`, tức rất lớn đối với ứng dụng thông thường. Nó không có nghĩa bộ nhớ vật lý vô hạn; heap vẫn hữu hạn.

### Queue không giới hạn không đồng nghĩa executor có vô hạn worker

Với `newFixedThreadPool`, số worker là cố định. Khi tất cả worker đang bận, task mới được đưa vào queue. Queue tiếp tục nhận task cho đến khi heap hoặc giới hạn thực tế khác bị chạm. Executor không tự tạo thêm worker để rút backlog vì queue vẫn còn khả năng nhận.

Điều này tạo ra hai hiện tượng cùng lúc:

- Số thread nhìn có vẻ ổn định, nên dashboard thread count không cảnh báo sớm.
- Số task chờ và lượng object bị giữ tăng theo thời gian.

### Cached thread pool có rủi ro khác

`Executors.newCachedThreadPool()` dùng `SynchronousQueue`, một cơ chế chuyển giao trực tiếp không giữ backlog task theo cách queue thông thường. Khi không có worker sẵn sàng, executor có thể tạo thêm thread, với maximum rất lớn. Rủi ro chính khi tải tăng là số thread và stack/native memory phình ra, không phải backlog tích tụ trong một queue không giới hạn. Vì vậy, không nên đánh đồng mọi executor factory với cùng một dạng quá tải.

## 3. Vì sao backlog tăng không tự dừng?

Gọi:

- \(\lambda\): tốc độ task được submit, tính bằng task/giây.
- \(\mu\): tốc độ task hoàn thành của toàn bộ worker, tính bằng task/giây.
- \(Q(t)\): số task đang chờ trong queue tại thời điểm \(t\).

Khi producer gửi nhanh hơn tốc độ xử lý, queue tăng xấp xỉ:

\[
\frac{dQ}{dt} \approx \lambda - \mu \quad (\lambda > \mu)
\]

Nếu tốc độ submit duy trì cao hơn tốc độ hoàn thành, queue không có trạng thái ổn định hữu hạn. Một khoảng burst ngắn có thể được worker xử lý bù sau đó nếu hệ thống có headroom. Nhưng nếu chênh lệch kéo dài, backlog sẽ tiếp tục tăng.

### Ví dụ tính backlog

Một service nhận 800 task/giây, nhưng 8 worker chỉ hoàn thành tổng cộng 500 task/giây trong workload hiện tại. Phần backlog tăng mỗi giây là:

\[
800 - 500 = 300\ task/giây
\]

Sau 10 phút nếu chênh lệch không đổi:

\[
300 \times 600 = 180.000\ task
\]

Nếu mỗi task giữ trung bình 16 KiB object graph (request metadata, payload reference, context và wrapper), phần dữ liệu được giữ bởi backlog có thể xấp xỉ:

\[
180.000 \times 16\ KiB \approx 2,75\ GiB
\]

Con số này chưa tính node của queue, object header, reference, alignment, task wrapper, allocator overhead và các object được task giữ gián tiếp. Một task capture một request lớn có thể giữ nhiều MiB dù bản thân `Runnable` chỉ nhỏ vài chục byte.

## 4. Queue là vùng giữ bộ nhớ, không chỉ là bộ đếm công việc

Một task trong queue thường chứa reference tới dữ liệu cần dùng khi task bắt đầu. Ví dụ:

```java
Request request = readRequest();
executor.execute(() -> process(request));
```

Lambda giữ reference tới `request`. Nếu request giữ byte array 2 MiB, một task chờ có thể làm 2 MiB đó vẫn reachable. 1.000 task tương tự có thể giữ khoảng 2 GiB payload, chưa tính overhead.

Các dữ liệu thường bị giữ trong task:

- Request/response body hoặc DTO đã deserialize.
- Byte array, `ByteBuffer`, ảnh hoặc file chunk.
- Entity và persistence context của ORM.
- User/session/security context hoặc tenant metadata.
- Callback, closure và object service được capture.
- Future, tracing span, logging context và retry state.
- Buffer pooled hoặc tài nguyên native mà task đang mượn.

Queue không chỉ giữ object task trực tiếp. Một closure nhỏ có thể giữ cả graph lớn qua một field. Khi queue giữ task, GC không thể thu gom những object còn reachable từ task đó.

### Phân biệt queue backlog và memory leak

Backlog không nhất thiết là leak theo nghĩa object bị giữ sai sau khi không còn cần. Task đang chờ vẫn còn công việc hợp lệ nên cần được giữ. Tuy nhiên, queue không giới hạn có thể làm live set tăng đến mức vận hành không an toàn. Nếu task đã bị hủy nhưng vẫn còn trong queue, hoặc executor không bao giờ xử lý được task, backlog còn có thể trở thành retention kéo dài tương tự leak.

## 5. Hậu quả của queue không giới hạn

### Heap tăng và OutOfMemoryError

Queue giữ task cùng object graph. Khi backlog lớn, live set tăng và GC không thể thu hồi các object đó. GC có thể chạy thường xuyên nhưng thu hồi ít vì task vẫn reachable. Cuối cùng JVM có thể gặp `OutOfMemoryError: Java heap space`.

### Độ trễ tăng dù request vẫn được nhận

Task phải chờ lâu trước khi worker bắt đầu xử lý. Request có thể timeout ở caller trong khi task vẫn nằm trong queue. Tác vụ bắt đầu khi kết quả đã hết giá trị, ví dụ gửi email xác nhận sau khi người dùng đã retry hoặc chạy job theo dữ liệu đã lỗi thời.

### Hiệu ứng retry làm tải tăng thêm

Caller timeout rồi retry có thể submit một task mới trong khi task cũ vẫn đang chờ hoặc đang chạy. Một request logic vì thế tạo nhiều bản sao công việc. Nếu retry không có idempotency key hoặc deduplication, downstream có thể nhận thao tác trùng và queue tăng nhanh hơn.

### Downstream bị quá tải

Khi backlog được giải phóng, nhiều worker có thể cùng gọi database, HTTP service hoặc connection pool. Downstream vốn đã chậm lại có thể bị dồn tải lớn hơn, khiến latency tăng thêm và tạo vòng lặp quá tải.

### Tài nguyên bị giữ quá lâu

Nếu task giữ connection, file handle, buffer, transaction hoặc permit ngay từ lúc submit, thời gian chờ trong queue cũng kéo dài thời gian giữ tài nguyên. Thiết kế tốt thường chỉ acquire resource đắt tiền khi worker thực sự bắt đầu xử lý, rồi release ngay sau khi hoàn tất.

### Shutdown kéo dài hoặc không hoàn tất

`shutdown()` cho phép task đã submit tiếp tục chạy. Nếu queue chứa hàng triệu task, graceful shutdown có thể kéo dài rất lâu. `shutdownNow()` yêu cầu ngắt worker và trả về các task chưa bắt đầu, nhưng không tự bảo đảm mọi task đang chạy dừng ngay.

## 6. Little's Law: liên hệ giữa queue size và thời gian chờ

Little's Law mô tả hệ thống ổn định:

\[
L = \lambda W
\]

Trong đó:

- \(L\) là số phần tử trung bình trong hệ thống (có thể là queue hoặc toàn bộ hệ thống tùy phạm vi đo).
- \(\lambda\) là throughput trung bình của hệ thống ổn định.
- \(W\) là thời gian trung bình một phần tử ở trong phạm vi đó.

Nếu hệ thống hoàn thành 400 task/giây và queue trung bình có 4.000 task, thời gian chờ trung bình xấp xỉ 10 giây nếu phạm vi `L` chỉ tính queue và `W` chỉ tính queue wait:

\[
W_q = \frac{Q}{\lambda} = \frac{4.000}{400} = 10\ giây
\]

Đây là quan hệ trung bình trong trạng thái ổn định, không dự báo chính xác p99 hoặc hệ thống đang tăng backlog. Khi \(\lambda\) lớn hơn khả năng phục vụ và queue tăng không ngừng, không tồn tại steady state để áp dụng Little's Law như một cam kết thời gian chờ.

Queue dài làm tăng latency ngay cả khi worker vẫn chạy ở mức CPU cao. Giới hạn queue là cách đặt trần cho số công việc đang chờ, từ đó giới hạn một phần thời gian chờ và lượng bộ nhớ có thể bị giữ.

## 7. Vì sao chỉ tăng số worker thường không đủ?

Tăng worker có thể tăng throughput nếu CPU còn headroom và tác vụ thực sự có thể chạy song song. Nhưng nó không tạo thêm năng lực cho tài nguyên downstream.

Ví dụ, executor tăng từ 8 lên 64 worker trong khi database pool chỉ có 20 connection. Nhiều worker có thể chờ connection, giữ request object và tăng số task đang hoạt động. Nếu database đã bão hòa, throughput có thể không tăng, trong khi context switch, queue chờ connection và heap footprint đều tăng.

Các giới hạn cần xem cùng nhau:

- CPU quota và số CPU hiệu dụng.
- Số platform thread và stack memory.
- Database connection pool, HTTP connection pool và giới hạn downstream.
- Memory budget cho active task và queued task.
- Lock contention, rate limit và throughput của sink.
- Thời gian xử lý trung bình và phân phối tail latency.

Worker count, queue capacity và downstream concurrency phải được sizing cùng nhau. Không chọn queue lớn để che giấu downstream chậm.

## 8. Bounded queue: đặt giới hạn cho backlog

Một cách phổ biến là cấu hình `ThreadPoolExecutor` với queue có capacity hữu hạn:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

int coreWorkers = 8;
int maxWorkers = 16;
int queueCapacity = 2_000;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
    coreWorkers,
    maxWorkers,
    30L,
    TimeUnit.SECONDS,
    new ArrayBlockingQueue<>(queueCapacity),
    new ThreadPoolExecutor.AbortPolicy()
);
```

Với cấu hình này, executor tạo worker đến core size trước, sau đó ưu tiên queue. Khi queue đầy, executor mới thử tăng worker đến max size. Khi cả queue và worker capacity đều hết, task bị từ chối bằng `RejectedExecutionException` thông qua `AbortPolicy`.

`ArrayBlockingQueue` có capacity cố định và dùng một backing array. `LinkedBlockingQueue` cũng có thể được giới hạn bằng constructor nhận capacity. Chọn loại queue theo throughput, fairness, memory layout và semantics cần thiết; điều quan trọng là capacity hữu hạn và được tính theo ngân sách.

### Chọn queue capacity theo bộ nhớ

Một ước lượng đơn giản:

\[
Q_{max} \leq \frac{M_{queue\ budget}}{S_{task\ retained}}
\]

Trong đó `S_task retained` là kích thước object graph trung bình hoặc percentile bảo thủ mà một task giữ, không phải chỉ kích thước wrapper `Runnable`.

Ví dụ, nếu ngân sách dành cho task chờ là 128 MiB và mỗi task giữ khoảng 32 KiB:

\[
Q_{max} \leq \frac{128\ MiB}{32\ KiB} = 4.096\ task
\]

Nên dùng headroom vì kích thước task biến động và còn queue node/object overhead. Nếu một số task giữ payload lớn, có thể cần giới hạn theo byte hoặc chia queue theo loại tác vụ thay vì chỉ đếm số task.

## 9. Rejection policy: làm gì khi executor đã đầy?

Bounded queue chỉ tạo ra giá trị khi ứng dụng có chính sách xử lý lúc queue đầy. Java cung cấp một số `RejectedExecutionHandler`:

| Policy | Hành vi | Phù hợp khi | Rủi ro |
|---|---|---|---|
| `AbortPolicy` | Ném `RejectedExecutionException` | Cần từ chối rõ ràng để caller trả 429/503 hoặc retry có kiểm soát | Caller phải bắt và xử lý exception |
| `CallerRunsPolicy` | Thread gọi `execute()` tự chạy task nếu executor chưa shutdown | Có thể làm chậm producer để tạo backpressure | Có thể chặn event loop, request thread hoặc thread quan trọng |
| `DiscardPolicy` | Bỏ task mới bị từ chối | Chỉ dùng khi mất task được phép và có metric rõ | Mất công việc âm thầm |
| `DiscardOldestPolicy` | Loại task đầu queue rồi thử submit task mới | Một số workload chỉ quan tâm dữ liệu mới nhất và có semantics rõ | Có thể bỏ công việc cũ; retry có thể lặp nếu không xử lý đúng |

Không có policy nào phù hợp cho mọi workload. Với tác vụ nghiệp vụ cần bảo đảm thực hiện, `AbortPolicy` thường dễ quan sát và kiểm soát hơn; caller có thể từ chối sớm hoặc ghi vào durable queue. Với pipeline batch, `CallerRunsPolicy` có thể làm producer chậm lại nếu thread submit được phép thực hiện công việc đó.

### Cẩn trọng với CallerRunsPolicy

Nếu task được submit từ Netty event loop, servlet request thread hoặc thread quản lý heartbeat, chạy task nặng ngay trên caller có thể làm nghẽn cả nhóm thread đó. Điều này có thể gây timeout dây chuyền. Chỉ dùng CallerRuns khi caller thread có thể chấp nhận thực thi task và thời gian chạy được giới hạn.

### Không bỏ task một cách âm thầm

`DiscardPolicy` và `DiscardOldestPolicy` có thể làm mất công việc. Nếu dùng, cần có metric rejection/discard, dead-letter hoặc cơ chế báo caller. Không nên dùng chúng cho thanh toán, cập nhật dữ liệu, gửi lệnh điều khiển hoặc tác vụ cần bảo đảm nếu không có semantics bù trừ rõ ràng.

## 10. Backpressure ở tầng gọi

Backpressure làm producer giảm tốc khi executor không còn capacity. Có nhiều cách triển khai:

- Từ chối request mới với HTTP 429 hoặc 503 khi queue vượt ngưỡng.
- Giới hạn số request đồng thời bằng semaphore hoặc bulkhead.
- Dùng bounded queue và chờ trong thời gian hữu hạn trước khi từ chối.
- Giảm tốc consumer/producer theo tín hiệu downstream.
- Đưa tác vụ cần xử lý bền vững vào broker có quota/disk capacity và consumer rate được kiểm soát.
- Dùng rate limiter để giới hạn tốc độ submit theo khả năng phục vụ.

Backpressure nên xuất hiện gần producer để tránh dữ liệu được đọc, deserialize và cấp phát xong rồi mới bị từ chối. Nếu payload lớn, có thể kiểm tra capacity trước khi đọc body hoặc giới hạn request body ngay tại ingress.

### Chờ có giới hạn

Đôi khi producer có thể chờ queue capacity trong một khoảng ngắn. Không nên block vô hạn. Cần timeout, interrupt handling và deadline của request. Nếu hết thời gian, từ chối hoặc chuyển sang durable queue theo semantics nghiệp vụ.

Một lưu ý: `ThreadPoolExecutor` không cung cấp API `submit` có timeout chờ queue capacity. Nếu tự viết `RejectedExecutionHandler` để gọi `queue.put`, cần xem xét shutdown race, deadlock và thread bị block; thường nên dùng admission control/semaphore ở tầng submit hoặc một queue/pipeline có API backpressure rõ hơn.

## 11. Submit task có kiểm soát

Ví dụ fail-fast khi executor đầy:

```java
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;

public boolean trySubmit(ThreadPoolExecutor executor, Runnable task) {
    try {
        executor.execute(task);
        return true;
    } catch (RejectedExecutionException rejected) {
        // Ghi metric rejection và trả kết quả overload cho caller.
        recordRejectedTask();
        return false;
    }
}
```

Không nên chỉ log rồi bỏ qua nếu caller cần biết task chưa được nhận. API có thể trả HTTP 429/503, kết quả `OVERLOADED` hoặc ghi task vào durable queue. Nếu retry, cần backoff, jitter, deadline và idempotency key để tránh retry storm.

### Giới hạn số task in-flight

Một semaphore có thể giới hạn tổng số task đang chạy và đang chờ qua một tầng submit:

```java
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadPoolExecutor;

public final class BoundedSubmitter {
    private final Semaphore permits;
    private final ThreadPoolExecutor executor;

    public BoundedSubmitter(ThreadPoolExecutor executor, int maxInFlight) {
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException("maxInFlight must be positive");
        }
        this.executor = executor;
        this.permits = new Semaphore(maxInFlight);
    }

    public boolean trySubmit(Runnable task) {
        if (!permits.tryAcquire()) {
            return false;
        }

        try {
            executor.execute(() -> {
                try {
                    task.run();
                } finally {
                    permits.release();
                }
            });
            return true;
        } catch (RejectedExecutionException rejected) {
            permits.release();
            throw rejected;
        }
    }
}
```

Ví dụ này giới hạn số task đã được nhận nhưng chưa hoàn tất. Nếu task bị hủy trước khi bắt đầu, wrapper vẫn phải có đường giải phóng permit; nếu không, permit có thể bị rò rỉ. Trong production cần định nghĩa rõ cancellation, shutdown, task rejection và exception semantics. Có thể dùng `FutureTask` hoặc wrapper có trạng thái để bảo đảm permit được trả đúng một lần khi task hoàn tất hoặc bị loại khỏi queue.

Ví dụ `BoundedSubmitter` giả định executor dùng `AbortPolicy` để task bị từ chối trước khi chạy. Nó chưa cung cấp handle hủy task đang chờ; nếu bổ sung cancellation hoặc lấy task từ `shutdownNow()`, cần một wrapper có trạng thái để trả permit đúng một lần ngay cả khi `run()` chưa bắt đầu. Không dùng nguyên mẫu này với rejection handler tự chạy task trên caller mà không xem xét exception từ task và semantics trả permit.

Semaphore không thay thế bounded queue. Nó là admission control bổ sung, hữu ích khi cần giới hạn tổng in-flight qua nhiều executor hoặc nhiều tầng.

## 12. Deadline và task hết hạn trong queue

Một task có thể đã hết giá trị trước khi worker bắt đầu chạy. Ví dụ, task gửi thông báo trạng thái cũ hoặc xử lý giá chứng khoán sau deadline. Chỉ timeout ở caller không tự loại task khỏi queue.

Một task có deadline nên kiểm tra thời hạn trước khi bắt đầu công việc tốn tài nguyên:

```java
import java.time.Duration;

public final class DeadlineTask implements Runnable {
    private final long deadlineNanos;
    private final Runnable action;

    public DeadlineTask(Duration budget, Runnable action) {
        this.deadlineNanos = System.nanoTime() + budget.toNanos();
        this.action = action;
    }

    @Override
    public void run() {
        if (System.nanoTime() >= deadlineNanos) {
            recordExpiredTask();
            return;
        }
        action.run();
    }
}
```

Đây là ví dụ minh họa; constructor cần import `Duration` và các hàm metric phải được cung cấp bởi ứng dụng. Kiểm tra deadline lúc bắt đầu giúp bỏ task đã hết hạn, nhưng không thay thế timeout trong khi task đang chạy. Tác vụ đang chạy cần timeout/cancel hợp tác ở các bước I/O hoặc computation có thể kiểm soát.

Nếu dùng `Future.get(timeout)`, timeout chỉ giới hạn thời gian caller chờ kết quả. Nó không tự dừng task. Có thể gọi `future.cancel(true)` để yêu cầu interrupt, nhưng task phải kiểm tra interrupt và các API đang gọi phải hỗ trợ hủy. Cần tránh để task hết hạn tiếp tục giữ connection hoặc buffer trong thời gian dài.

## 13. Cancellation và loại bỏ task đã hủy

Một `Future` bị cancel chưa chắc task đã được xóa ngay khỏi queue. Với `ThreadPoolExecutor`, task đang chờ có thể còn nằm trong queue cho đến khi worker lấy ra hoặc queue được dọn. Nếu task wrapper giữ payload lớn, bộ nhớ vẫn bị giữ.

Các biện pháp:

- Dùng `ThreadPoolExecutor.remove(task)` nếu có reference chính xác tới task đang chờ.
- Gọi `purge()` định kỳ hoặc theo sự kiện để loại các `Future` đã cancel khỏi queue; cân nhắc chi phí quét queue.
- Dùng queue/pipeline hỗ trợ hủy theo key hoặc coalesce task trùng.
- Không submit task sớm hơn nhiều so với thời điểm có thể xử lý.
- Đặt deadline để bỏ task lỗi thời khi worker lấy ra.

`ScheduledThreadPoolExecutor` có `setRemoveOnCancelPolicy(true)` để loại scheduled task bị cancel khỏi queue theo chính sách tương ứng. Đây là API riêng của scheduled executor; không áp dụng nhầm cho mọi `ThreadPoolExecutor`.

## 14. Shutdown khi queue đang tích tụ

Hai phương thức quan trọng:

- `shutdown()`: ngừng nhận task mới; task đã submit được xử lý tiếp theo chính sách executor.
- `shutdownNow()`: cố gắng interrupt worker đang chạy và trả về danh sách task chưa bắt đầu; không bảo đảm task đang chạy dừng ngay.

Một trình tự shutdown có kiểm soát:

1. Ngừng nhận request hoặc ngừng producer submit task mới.
2. Đặt trạng thái hệ thống thành draining để caller nhận overload/maintenance response phù hợp.
3. Gọi `shutdown()` và chờ trong thời hạn graceful shutdown.
4. Nếu hết hạn, gọi `shutdownNow()` và xử lý danh sách task chưa bắt đầu theo semantics nghiệp vụ.
5. Hủy hoặc ghi nhận task chưa thực hiện; giải phóng payload/reference trong queue.
6. Chờ task đang chạy kết thúc/cancel theo chính sách.
7. Đóng connection pool, client và tài nguyên mà worker phụ thuộc sau khi worker đã dừng.

Ví dụ:

```java
executor.shutdown();
try {
    if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
        List<Runnable> neverStarted = executor.shutdownNow();
        recordTasksNotStarted(neverStarted.size());

        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            recordExecutorDidNotTerminate();
        }
    }
} catch (InterruptedException e) {
    List<Runnable> neverStarted = executor.shutdownNow();
    recordTasksNotStarted(neverStarted.size());
    Thread.currentThread().interrupt();
}
```

Đoạn mã minh họa cần import `List`, `Runnable`, `TimeUnit` và có các hàm metric tương ứng. Nếu task chưa bắt đầu đại diện cho nghiệp vụ cần bảo đảm, phải persist hoặc requeue chúng một cách an toàn trước khi process kết thúc. Không được giả định `shutdownNow()` tự hoàn tất công việc chưa chạy.

## 15. Queue bền vững và queue trong bộ nhớ

Không phải mọi backlog đều nên giữ trong heap. Với công việc cần tồn tại qua restart hoặc có thể chờ lâu, durable broker/queue có thể phù hợp hơn. Tuy nhiên, chuyển sang message broker không xóa vấn đề capacity: broker cũng cần quota, retention, disk budget, consumer rate, retry policy và dead-letter handling.

| Queue trong process | Durable queue/broker |
|---|---|
| Nhanh, đơn giản, latency thấp | Có thể tồn tại qua restart và tách producer/consumer |
| Dữ liệu backlog giữ trong heap | Backlog thường lưu trên disk hoặc bộ nhớ broker |
| Process restart có thể mất task chưa persist | Có semantics durability tùy cấu hình/ack |
| Giới hạn bằng queue capacity và heap budget | Giới hạn bằng disk/memory quota, retention và broker capacity |
| Phù hợp task ngắn, nội bộ, có thể từ chối | Phù hợp job cần retry, audit hoặc xử lý bất đồng bộ bền vững |

Durable queue vẫn có thể tích tụ vô hạn về mặt nghiệp vụ nếu producer liên tục nhanh hơn consumer. Cần cảnh báo backlog age/depth, giới hạn retention, scale consumer trong giới hạn downstream và có chính sách dừng producer khi hệ thống quá tải.

## 16. Theo dõi executor và queue

Không chỉ đo số worker. Nên thu thập:

| Metric | Ý nghĩa |
|---|---|
| Pool size / active count | Số worker hiện tại và số worker đang thực thi task |
| Queue size | Số task đang chờ |
| Remaining capacity | Capacity còn lại của bounded queue |
| Task submitted/completed/rejected | Tốc độ vào, hoàn tất và bị từ chối |
| Queue wait time | Thời gian từ submit đến lúc task bắt đầu |
| Execution time | Thời gian worker thực thi task |
| Oldest task age | Tuổi của task chờ lâu nhất |
| In-flight count/bytes | Tổng task đang chạy/chờ và lượng dữ liệu được giữ ước lượng |
| Timeout/cancel count | Task hết hạn hoặc bị hủy |
| Downstream latency/error | Database, HTTP, storage hoặc dependency có thể đang giới hạn throughput |

`ThreadPoolExecutor` cung cấp `getPoolSize()`, `getActiveCount()`, `getQueue().size()`, `getQueue().remainingCapacity()`, `getTaskCount()` và `getCompletedTaskCount()`. Các giá trị này là snapshot/ước lượng và có thể thay đổi ngay sau khi đọc; cần dùng để quan sát xu hướng, không để làm điều kiện đồng bộ chính.

### Metric không thể thiếu: queue wait và task age

Queue size có thể thấp nhưng một task rất chậm hoặc bị kẹt. Queue size cũng có thể cao trong một burst ngắn nhưng được xử lý nhanh. Theo dõi p50/p95/p99 queue wait, oldest task age và execution time giúp phân biệt burst có thể hấp thụ với backlog đang kéo dài.

### Cảnh báo theo xu hướng

- Queue size tăng liên tục trong nhiều cửa sổ đo.
- Remaining capacity giảm về 0 thường xuyên.
- Rejection rate tăng.
- Queue wait p95/p99 vượt deadline nghiệp vụ.
- Oldest task age lớn hơn thời gian task còn hữu ích.
- Completed task rate thấp hơn submit rate kéo dài.
- Heap live set, allocation pressure hoặc container memory tăng cùng queue.
- Downstream latency/error tăng cùng active worker.

Ngưỡng nên dựa trên SLO, task size và capacity test. Không đặt cảnh báo chỉ theo một con số queue size cố định mà bỏ qua tốc độ xử lý và tuổi backlog.

## 17. Quy trình điều tra queue tích tụ

Khi executor queue tăng, thực hiện theo thứ tự:

1. **Xác nhận executor:** loại executor, core/max pool size, queue implementation/capacity và rejection policy.
2. **Đo tốc độ:** submit rate, completion rate, rejection rate và queue growth theo thời gian.
3. **Đo độ trễ:** queue wait, execution time, oldest task age và tỷ lệ task hết deadline.
4. **Xác định worker:** active count, thread dump, CPU usage và trạng thái BLOCKED/WAITING/RUNNABLE.
5. **Kiểm tra dependency:** database pool, HTTP client, rate limit, downstream latency và lỗi.
6. **Ước lượng bộ nhớ:** task count × retained bytes/task; dùng heap histogram/dump hoặc allocation profiling để xác định object graph bị giữ.
7. **Kiểm tra retry/cancel:** task trùng, task đã hết hạn, Future cancel nhưng còn trong queue và retry storm.
8. **Đặt giới hạn:** bounded queue, admission control, request limit, task deadline và concurrency cap.
9. **Chọn overload policy:** từ chối, caller-runs, chờ có timeout, durable queue hoặc coalesce theo semantics.
10. **Load test lại:** tăng tải theo nấc, kiểm tra queue có trở về baseline sau burst và hệ thống có giữ SLO không.

Không chỉ tăng queue capacity để “hết báo đỏ”. Queue lớn hơn có thể trì hoãn thời điểm từ chối nhưng đồng thời tăng memory budget và queue wait. Cần tìm vì sao completion rate thấp: CPU, lock, connection pool, downstream hoặc task execution bị chậm.

## 18. Ví dụ tổng hợp: API submit tác vụ gửi báo cáo

Một API nhận yêu cầu tạo báo cáo. Mỗi task giữ request filter, danh sách ID và metadata người dùng; worker đọc database rồi xuất file. Ban đầu API dùng `Executors.newFixedThreadPool(8)`. Khi database chậm, worker hoàn thành 40 task/giây nhưng API submit 120 task/giây. Queue tăng 80 task/giây.

Sau 5 phút:

\[
80 \times 300 = 24.000\ task
\]

Nếu mỗi task giữ trung bình 24 KiB object graph, queue có thể giữ khoảng 562,5 MiB dữ liệu task, chưa tính overhead. Thời gian chờ cũng tăng khiến client timeout và retry, làm số task tăng nhanh hơn.

Thiết kế lại:

1. Dùng `ThreadPoolExecutor` với worker count phù hợp database pool và CPU budget.
2. Dùng bounded queue được sizing từ heap budget và retained size/task.
3. Từ chối request mới khi executor đầy bằng kết quả overload rõ ràng hoặc ghi job vào durable queue.
4. Trả job ID để client polling trạng thái thay vì giữ HTTP request mở trong toàn bộ thời gian xử lý.
5. Dùng idempotency key để retry không tạo báo cáo trùng.
6. Đặt deadline cho job; task đã hết hạn trước khi chạy được bỏ qua theo nghiệp vụ.
7. Chỉ đọc dữ liệu theo page/batch khi worker bắt đầu, tránh capture danh sách lớn ngay lúc submit.
8. Theo dõi queue depth/age, completion rate, rejection, heap retained size và database latency.

Sau load test, cần xác nhận queue ổn định dưới tải mục tiêu, burst có thể drain trong thời gian chấp nhận được, memory không tăng không giới hạn và database không bị quá tải bởi worker concurrency.

## 19. Những điểm cần ghi nhớ

- Queue không giới hạn giữ task và toàn bộ object graph mà task tham chiếu; backlog có thể trở thành nguyên nhân heap tăng và OOM.
- Với `ThreadPoolExecutor`, queue không giới hạn thường khiến executor không tăng worker vượt core size vì queue luôn nhận task.
- Khi submit rate kéo dài cao hơn completion rate, backlog tăng; Little's Law liên hệ queue length, throughput và thời gian chờ trong hệ thống ổn định.
- Queue dài làm tăng latency, task hết hạn, retry storm và thời gian giữ connection/buffer/context.
- Tăng worker không giúp nếu CPU hoặc downstream đã bão hòa; có thể làm contention và tải dependency nặng hơn.
- Dùng bounded queue, giới hạn in-flight và admission control để đặt trần memory/backlog.
- Rejection policy phải phù hợp nghiệp vụ; CallerRuns có thể gây nghẽn event loop, còn discard có thể làm mất công việc.
- Timeout ở caller không tự hủy task; cần cancellation hợp tác, deadline và dọn task đã hủy khỏi queue khi phù hợp.
- Shutdown cần ngừng producer, drain/cancel task, xử lý task chưa chạy và đóng dependency sau khi worker kết thúc.
- Theo dõi queue depth, remaining capacity, submit/completion/rejection rate, queue wait, oldest task age, heap và downstream latency.

Executor có hàng đợi không giới hạn có thể làm ứng dụng tiếp tục nhận việc trong khi năng lực xử lý đã cạn. Giới hạn backlog, truyền áp lực ngược về producer và đo cả bộ nhớ lẫn thời gian chờ giúp hệ thống từ chối hoặc trì hoãn công việc có kiểm soát, giữ heap ổn định và bảo vệ các dependency phía sau.
