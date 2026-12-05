# So sánh platform thread và virtual thread với cùng ngân sách downstream

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát và thu hồi, đặt timeout và giới hạn tải; theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Virtual threads giúp tạo nhiều tác vụ blocking I/O với chi phí thread thấp hơn, nhưng không làm tăng capacity của database, HTTP dependency, socket, CPU hoặc memory.

Lab này so sánh hai cách thực thi cùng một workload: platform thread pool và virtual thread per task. Cả hai dùng chung admission cap, downstream concurrency permits, outbound rate budget, timeout/deadline, retry policy và fault profile. Mục tiêu là đo lợi ích về thread scheduling và khả năng giữ nhiều tác vụ chờ I/O, đồng thời chứng minh downstream resource vẫn bị giới hạn như nhau.

## 1. Kết quả học tập

Sau lab, người học có thể:

- Giải thích khác biệt giữa platform thread và virtual thread trong JVM.
- Thiết kế benchmark giữ nguyên workload và downstream budget.
- Giới hạn số operation được nhận, số downstream call đồng thời và attempt rate.
- So sánh queueing, throughput, p95/p99, CPU, heap/RSS, thread count và connection usage.
- Chèn downstream latency, reset, blackhole và recovery.
- Xác minh timeout/cancellation giải phóng connection lease và semaphore permit đúng lúc.
- Nhận biết khi virtual threads cải thiện scalability và khi bottleneck vẫn nằm ở dependency.
- Phát hiện pinning, unbounded task creation và resource retention.

## 2. Câu hỏi cần kiểm chứng

Giả thuyết chính: với workload chủ yếu blocking I/O, virtual threads có thể phục vụ nhiều operation đang chờ mà không cần một platform thread cho mỗi operation. Tuy nhiên, nếu downstream chỉ cho phép 64 call đồng thời và 250 attempt/giây, cả hai mô hình vẫn phải tuân thủ đúng ngân sách đó.

Cần trả lời:

1. Với cùng offered load, mô hình nào đạt throughput hữu ích cao hơn?
2. p95/p99 và timeout rate thay đổi ra sao khi downstream chậm?
3. Platform thread count, virtual thread count, RSS và heap thay đổi thế nào?
4. Có bao nhiêu operation đang chờ downstream permit?
5. Downstream active calls và attempt rate có vượt cap không?
6. Khi dependency blackhole/reset, resource có được release trong deadline không?
7. Khi gỡ fault, pool, queue và latency phục hồi trong bao lâu?

Không đặt trước kết luận rằng virtual threads luôn nhanh hơn. Với CPU-bound workload, CPU quota và thuật toán thường quyết định throughput; virtual threads không tạo thêm CPU cores.

## 3. Platform thread và virtual thread

| Thuộc tính | Platform thread | Virtual thread |
|---|---|---|
| Mapping | Thường gắn với native OS thread trong phần lớn vòng đời | Được JVM schedule trên một số carrier platform threads |
| Chi phí tạo | Cao hơn; mỗi thread cần native thread/stack resources | Thấp hơn đáng kể cho nhiều tác vụ blocking |
| Blocking I/O | Thường giữ platform thread trong lúc chờ | Nhiều blocking operation có thể park/unmount và nhường carrier |
| CPU-bound task | Vẫn cạnh tranh CPU như mọi thread khác | Không tăng số CPU cores; vẫn cạnh tranh CPU |
| Giới hạn | OS thread, stack, pids, scheduler và pool size | Heap/object state, scheduler/carriers, downstream resources |
| Quản lý concurrency | Thường dùng bounded thread pool | Có thể dùng virtual thread per task nhưng vẫn cần admission limits |

Virtual thread là abstraction concurrency, không phải resource quota. Một triệu virtual tasks vẫn có thể giữ payload, timer, future, trace context hoặc chờ một connection pool nhỏ; điều đó có thể làm heap và queue pressure tăng.

## 4. Nguyên tắc so sánh công bằng

Chỉ thay execution model. Giữ cố định:

- Cùng JDK build, JVM flags, heap size, GC và container CPU/memory limits.
- Cùng downstream test server/proxy và protocol.
- Cùng request trace, payload size, arrival rate và concurrency ramp.
- Cùng global in-flight admission cap.
- Cùng downstream concurrency semaphore/bulkhead.
- Cùng outbound rate limit và retry budget.
- Cùng connect/read/overall deadline.
- Cùng timeout, cancellation và response-body cleanup.
- Cùng metrics, tracing sampling và warm-up duration.

Nếu thay cả pool size, timeout, payload hoặc downstream connection limit, không thể quy khác biệt cho thread model.

## 5. Ngân sách dùng trong lab

Giá trị dưới đây là cấu hình thực hành minh họa; thay bằng capacity đã đo của môi trường thử nghiệm:

| Budget | Giá trị cố định | Ý nghĩa |
|---|---:|---|
| Max accepted in-flight operations | 256 | Tổng active + queued/parked root operations |
| Downstream concurrent calls | 64 | Hard cap trước khi gọi dependency |
| Downstream attempt rate | 250 attempts/s | Token bucket chung, burst tối đa 50 |
| Platform workers | 64 | Số native worker tối đa của nhánh platform |
| Platform executor queue | 192 | Tổng capacity platform là 64 + 192 = 256 |
| Virtual executor | Per-task | Mỗi accepted operation có virtual thread; admission vẫn tối đa 256 |
| Overall request deadline | 800 ms | Tính từ lúc nhận request, gồm queue/acquire/call/cleanup |
| Connect timeout | 150 ms | Không được vượt remaining deadline |
| Response/read timeout | Tối đa 500 ms | Còn phải nằm trong overall deadline |
| Retry | Tối đa 2 attempts tổng | Chỉ retry operation an toàn và còn deadline/budget |

Downstream cap 64 và attempt rate 250/s được áp dụng độc lập với executor. Platform thread count không phải downstream capacity; virtual thread count cũng không phải downstream capacity.

## 6. Sơ đồ lab

```text
             Same load generator / request trace
                         |
                         v
              Shared rate + admission gate
                  max in-flight = 256
                         |
             +-----------+-----------+
             |                       |
             v                       v
      Platform executor       Virtual executor
      64 workers              virtual thread/task
      queue 192               accepted tasks <= 256
             |                       |
             +-----------+-----------+
                         |
                         v
              Shared downstream policy
              semaphore = 64 active
              token bucket = 250/s
              deadline = 800 ms
                         |
                         v
              Fault proxy / test service
                         |
                         v
                 Downstream dependency
```

Chỉ một nhánh chạy tại một thời điểm để tránh hai benchmark tranh cùng downstream server. Dùng cùng proxy configuration và cùng dataset cho cả hai lượt.

## 7. Yêu cầu môi trường

- JDK 21 trở lên để dùng virtual threads.
- Một máy/VM hoặc container thử nghiệm có CPU và memory limits xác định.
- Downstream test server hoặc fault proxy có thể tạo latency, reset và blackhole.
- Load generator chạy ngoài process được đo hoặc trên node riêng.
- Metrics exporter cho JVM, process, cgroup, executor, pool và downstream.
- Đồng bộ timestamp giữa generator, application, proxy và dependency.

Không chạy fault injection trên production dependency. Nếu test trong Kubernetes, đặt namespace, service, secret, quota và network policy riêng.

## 8. Cấu hình hai executor

Platform executor dùng 64 worker và queue bounded 192. Virtual executor tạo virtual thread cho mỗi accepted task; admission gate bên ngoài giới hạn tổng task đang tồn tại.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

enum Mode { PLATFORM, VIRTUAL }

static ExecutorService createExecutor(Mode mode) {
    if (mode == Mode.PLATFORM) {
        return new ThreadPoolExecutor(
            64,
            64,
            0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(192),
            Thread.ofPlatform().name("platform-worker-", 0).factory(),
            new ThreadPoolExecutor.AbortPolicy());
    }
    return Executors.newVirtualThreadPerTaskExecutor();
}
```

Không dựa vào virtual executor để tự giới hạn concurrency. `newVirtualThreadPerTaskExecutor()` không phải bounded queue; phải giới hạn số task được submit bằng admission gate hoặc một cơ chế tương đương.

## 9. Admission gate giống nhau ở hai chế độ

Admission gate giới hạn tổng số operation được nhận, bao gồm operation đang chạy và operation đang chờ. Gate được acquire trước khi submit và release trong `finally`; nếu executor từ chối submit, phải release ngay.

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ExecutorService;

final class Dispatcher {
    private final Semaphore inFlight = new Semaphore(256);
    private final ExecutorService executor;

    Dispatcher(ExecutorService executor) {
        this.executor = executor;
    }

    boolean submit(Runnable operation) {
        if (!inFlight.tryAcquire()) return false;
        try {
            executor.execute(() -> {
                try {
                    operation.run();
                } finally {
                    inFlight.release();
                }
            });
            return true;
        } catch (RejectedExecutionException rejected) {
            inFlight.release();
            return false;
        }
    }
}
```

Trong lab thực tế, admission gate còn cần state `accepting`, deadline metadata, rejection reason và shutdown coordination. Mẫu trên chỉ minh họa phần giới hạn 256 operation và ownership của permit. Gate này dùng `tryAcquire()` không chờ nên không cung cấp FIFO fairness; mục tiêu của nó là hard cap và fail-fast admission. Nếu cần fairness theo tenant/workload, đặt scheduler/quota công bằng ở lớp admission riêng. Downstream semaphore ở phần tiếp theo dùng timed acquire theo policy của nó.

## 10. Downstream budget chung

Downstream concurrency cap phải nằm trước call và được chia sẻ bởi mọi request trong cùng service instance:

```java
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;

final class DownstreamBudget {
    private final Semaphore permits = new Semaphore(64, true);

    <T> T call(long deadlineNanos, DownstreamOperation<T> operation)
            throws Exception {
        long remaining = deadlineNanos - System.nanoTime();
        if (remaining <= 0) throw new java.util.concurrent.TimeoutException();

        if (!permits.tryAcquire(remaining, TimeUnit.NANOSECONDS)) {
            throw new java.util.concurrent.TimeoutException(
                "downstream concurrency budget exhausted");
        }
        try {
            remaining = deadlineNanos - System.nanoTime();
            if (remaining <= 0) throw new java.util.concurrent.TimeoutException();
            return operation.execute(remaining);
        } finally {
            permits.release();
        }
    }
}

interface DownstreamOperation<T> {
    T execute(long remainingNanos) throws Exception;
}
```

Adapter `operation.execute()` phải chỉ return khi I/O đã kết thúc hoặc cancellation đã hoàn tất. Với async client, permit phải được release trong completion/cancellation callback khi transport thực sự terminal; không release chỉ vì caller đã timeout nếu socket/request vẫn đang hoạt động.

## 11. Giới hạn outbound attempt rate

Ngoài concurrency cap, dùng cùng một token bucket cho cả hai chế độ:

- Refill 250 tokens mỗi giây.
- Burst capacity tối đa 50 tokens.
- Mỗi lần gửi downstream attempt tiêu thụ một token.
- Retry attempt cũng tiêu thụ token như attempt đầu.
- Nếu không có token trong deadline, fail/defer theo policy; không xếp hàng vô hạn.

Token bucket có thể đặt ở shared client adapter hoặc egress policy. Không tạo một limiter riêng cho mỗi virtual thread hoặc mỗi request; điều đó sẽ nhân ngân sách.

## 12. Deadline phải tính từ ingress

Deadline 800 ms bắt đầu khi request được nhận, không bắt đầu lại khi worker bắt đầu chạy. Vì vậy platform queue wait và virtual-thread semaphore wait đều tiêu thụ cùng budget.

```java
long deadlineNanos = System.nanoTime() +
    TimeUnit.MILLISECONDS.toNanos(800);

long remainingNanos = deadlineNanos - System.nanoTime();
if (remainingNanos <= 0) {
    throw new java.util.concurrent.TimeoutException("deadline expired");
}
```

Trong production code, validate budget để tránh duration overflow và truyền deadline qua operation context. Mỗi downstream stage lấy remaining time, không reset lại 800 ms.

## 13. Workload được phát lại

Dùng cùng một request trace hoặc deterministic workload generator:

- Cùng endpoint và payload distribution.
- Cùng request rate và concurrency ramp.
- Cùng thứ tự/seed để tái lập test.
- Cùng tenant mix và priority class.
- Cùng think time hoặc open-loop arrival schedule.
- Cùng warm-up, measurement window và cool-down.

Open-loop generator giữ arrival rate độc lập với response latency; nó giúp quan sát queue buildup khi service chậm. Closed-loop generator chờ response trước khi gửi request tiếp theo, nên offered load tự giảm khi latency tăng và có thể che giấu saturation.

## 14. Tránh coordinated omission

Nếu load generator chỉ gửi request mới sau khi request cũ hoàn tất, khi service chậm nó sẽ tự giảm tốc. Latency histogram khi đó có thể bỏ qua những request lẽ ra đã đến trong lúc hệ thống bận.

Ưu tiên open-loop schedule hoặc generator có coordinated-omission correction. Ghi offered rate, accepted rate, completed rate và rejected rate riêng. Không chỉ báo cáo latency của request thành công.

## 15. Kịch bản A: downstream khỏe

Chạy ramp lần lượt 50, 100, 200 và 400 request/s; mỗi mức giữ đủ lâu để ổn định.

Kiểm tra:

- Downstream active calls không vượt 64.
- Attempt rate không vượt 250/s sau khi tính burst window.
- In-flight accepted không vượt 256.
- Platform active workers không vượt 64; queue không vượt 192.
- Virtual outstanding tasks không vượt admission cap.
- Throughput hữu ích, p95/p99 và error rate.
- CPU cores, heap/RSS, platform threads, virtual tasks và connection count.

Ở tải dưới capacity, cả hai mô hình có thể cho kết quả tương tự. Khác biệt rõ hơn khi nhiều request cùng chờ I/O hoặc khi concurrency cao.

## 16. Kịch bản B: downstream latency cố định

Thêm 200–300 ms latency ở test dependency, giữ nguyên offered rate và budgets.

Quan sát:

- Active downstream calls tiến tới 64 hay không.
- Platform queue wait so với virtual permit wait.
- p95/p99 và deadline exceeded.
- Platform worker count và virtual task count.
- CPU usage có tăng do context switching/retries không.
- Heap/RSS có tăng do operation context và payload đang chờ không.

Virtual threads có thể giữ nhiều waiter mà không giữ một platform thread cho mỗi waiter. Tuy nhiên, 256 accepted operations vẫn giữ object/context/payload và không thể vượt 64 downstream calls đồng thời.

## 17. Kịch bản C: tail latency

Giả lập 90% response nhanh, 9% chậm vừa và 1% chậm vượt deadline. Tỷ lệ cụ thể cần dựa trên SLO hoặc failure history.

Đo p50/p95/p99, timeout rate, queue age và connection lease duration. Kiểm tra request chậm không chiếm toàn bộ 64 permits vô thời hạn và các request mới bị reject khi in-flight cap đầy.

Không chỉ so average latency. Một số ít request chậm có thể giữ permit đủ lâu để làm giảm throughput của toàn hệ thống.

## 18. Kịch bản D: connection refused và reset

Fault proxy từ chối connect hoặc reset socket ở các thời điểm khác nhau:

- Trước khi downstream nhận request.
- Sau khi accept nhưng trước khi xử lý.
- Sau khi xử lý side effect nhưng trước response.
- Giữa response body.

Kiểm tra exception mapping, connection eviction/reuse, retry budget và idempotency. Reset sau commit có thể tạo kết quả không xác định cho caller; không retry write operation nếu không có idempotency contract.

## 19. Kịch bản E: blackhole và timeout

Drop packet mà không gửi RST/FIN để call không nhận lỗi ngay. Kiểm tra connect/read/overall timeout và cancellation.

Assertions:

- Operation kết thúc trong overall deadline cộng tolerance đã định.
- Downstream active count giảm sau cancellation completion.
- Semaphore permit không bị giữ sau khi transport terminal.
- In-flight gate được release đúng một lần.
- Platform worker không bị giữ mãi trong blocking call.
- Virtual tasks không tích lũy vô hạn; admission cap vẫn 256.

Caller timeout chưa chắc đồng nghĩa transport đã dừng. Adapter phải expose cancellation completion hoặc giữ permit cho tới khi request thật sự terminal.

## 20. Kịch bản F: downstream 429/503

Trả 429 hoặc 503 theo tỷ lệ đã định. Cả hai mode dùng cùng:

- Retry classification.
- Maximum 2 attempts tổng.
- Exponential backoff với jitter.
- Retry budget theo destination.
- Overall deadline 800 ms.
- Outbound token bucket chung.

Không giữ downstream semaphore permit trong thời gian backoff. Retry phải reacquire permit và consume outbound token cho attempt tiếp theo.

## 21. Kịch bản G: connection pool exhaustion

Giảm capacity pool ở test dependency hoặc giữ connection lease lâu hơn. Mục tiêu là xác minh downstream concurrency cap và client pool limit không mâu thuẫn.

Quan sát pool active/idle/pending, acquire wait, timeout và connection creation. Nếu app semaphore cho 64 call nhưng pool chỉ có 32 connection, tối đa 32 call có thể tiến triển và phần còn lại chờ pool; đó là một budget thứ hai cần đưa vào mô hình.

Giữ cùng pool configuration giữa hai mode. Không tăng pool size cho virtual threads để làm kết quả đẹp hơn.

## 22. Kịch bản H: phục hồi sau fault

Giữ workload, gỡ fault rồi quan sát:

- Circuit breaker half-open/closed.
- Connection pool loại bỏ stale/broken connections và refill.
- Retry backlog không tạo reconnect storm.
- Queue/in-flight count giảm về baseline.
- p95/p99 và successful throughput phục hồi.
- Thread count và RSS ổn định sau nhiều chu kỳ.

Virtual threads không tự giải quyết stale connection hoặc retry backlog. Recovery policy và connection lifecycle phải giống nhau.

## 23. Đo throughput và latency

Thu thập riêng:

| Metric | Ý nghĩa |
|---|---|
| Offered requests/s | Tải generator phát ra |
| Accepted requests/s | Operation qua admission gate |
| Completed success/s | Throughput hữu ích |
| Rejected requests/s | Admission/rate/deadline rejection |
| Downstream attempts/s | Số attempt thực sự gửi |
| Timeout/error rate | Failure theo loại |
| p50/p95/p99 | Phân phối latency |
| Queue/acquire wait | Thời gian chờ trước downstream |
| Cancellation completion | Thời gian từ timeout tới transport terminal |

Không cộng retry attempts vào successful logical throughput. Report logical request và downstream attempt riêng để nhìn retry amplification.

## 24. Đo platform và virtual thread counts

Platform thread count có thể lấy qua `ThreadMXBean`/JMX hoặc OS `NLWP`. Virtual thread count cần application instrumentation/JFR/JDK diagnostics phù hợp; `ThreadMXBean.getThreadCount()` truyền thống chủ yếu đếm platform threads.

Trong JDK 21, không giả định thread dump truyền thống hiển thị đầy đủ mọi virtual thread. Dùng JFR virtual-thread events và công cụ hỗ trợ theo đúng JDK build; xác minh tính năng trước khi dựa vào metric.

Quan sát:

- Platform thread count và peak.
- Virtual task started/ended và outstanding count từ application instrumentation.
- Carrier thread count và scheduler utilization.
- Executor queue size hoặc số waiter trên downstream semaphore.
- Pinned virtual thread events nếu JDK/JFR version hỗ trợ.

## 25. Pinning và blocking behavior

Virtual threads có thể unmount khỏi carrier khi park trong các blocking operations được JVM hỗ trợ. Một số native/foreign calls hoặc monitor interactions trên JDK cũ hơn có thể pin carrier; hành vi phụ thuộc JDK version.

Kiểm tra JFR pinned-thread events nếu runtime hỗ trợ, và xem các critical sections có thực hiện blocking I/O bên trong không. Trên JDK 21–23, tránh giữ monitor `synchronized` trong khi gọi blocking I/O nếu điều đó gây pinning; kiểm tra hướng dẫn của JDK cụ thể. Các JDK mới hơn đã thay đổi một số monitor pinning behavior.

Không kết luận virtual threads kém chỉ từ platform carrier count. Cần đo pinning duration, scheduler behavior và throughput.

## 26. Đo CPU và context switching

Virtual threads giảm chi phí platform thread khi nhiều task chờ, nhưng vẫn có CPU cost cho:

- Business logic và serialization.
- TLS, compression và protocol parsing.
- Scheduling/parking/unparking.
- Allocation và GC.
- Retry/reconnect storm.

Đo process CPU cores, cgroup throttling, runnable threads và context switches. Nếu workload CPU-bound, số virtual threads lớn có thể chỉ làm tăng runnable work và queue, không tăng throughput.

## 27. Đo heap, RSS và allocation

Virtual thread objects và captured task context vẫn dùng heap. Một virtual task đang chờ có thể giữ request payload, tracing context, buffers hoặc references tới session.

Đo:

- Heap used/post-GC occupancy.
- Allocation rate và GC pause.
- RSS và cgroup memory.
- Direct buffer capacity.
- In-flight payload bytes.
- Number of outstanding virtual tasks.

Không so sánh chỉ RSS hoặc chỉ heap. Nếu virtual mode tạo nhiều task chờ, heap có thể tăng dù platform thread count thấp. Admission cap và byte budget vẫn cần thiết.

## 28. Downstream connection và socket budget

Giữ cùng:

- Max active downstream operations = 64.
- Client pool/stream limit và protocol version.
- Keep-alive/idle timeout/max lifetime.
- Connection acquire timeout.
- Connect/TLS/read timeout.
- Connection creation rate và reconnect policy.

HTTP/2 có thể multiplex nhiều stream trên một socket; số socket không đồng nghĩa số active calls. Dùng application semaphore để giới hạn logical downstream concurrency và metric của client pool để đo transport resources.

## 29. So sánh queueing behavior

| Vấn đề | Platform pool | Virtual per-task |
|---|---|---|
| 64 worker slots bận | Task mới chờ trong executor queue | Virtual task có thể được schedule và park ở semaphore |
| Downstream permit hết | Worker có thể block khi chờ permit | Virtual thread park, thường nhường carrier |
| Queue cap | Executor queue bounded 192 | Admission gate 256 là hard bound; không dùng unbounded submission ngoài gate |
| Queue memory | Runnable/task + queue node | Virtual thread/task + captured context |
| Thread count | Tối đa khoảng 64 worker + JVM threads | Virtual task count cao hơn; carrier platform threads được scheduler quản lý |

Queue wait và semaphore wait phải được đo riêng. Đừng so executor queue time ở platform với tổng task age ở virtual mode rồi gọi chúng là cùng một metric.

## 30. Kiểm tra fairness

Dùng cùng một fair semaphore hoặc cùng admission policy cho cả hai mode. Nếu có nhiều tenant, giữ cùng quota/weight và workload mix.

Đo per-class accepted/rejected, wait time và downstream share. Virtual threads không tự cung cấp fairness theo tenant; fairness phải nằm ở scheduler/admission layer.

Fair semaphore có thể giảm starvation theo thứ tự acquire nhưng không thay thế weighted fair scheduling. Các lời gọi `tryAcquire()` không tham số có semantics fairness khác với acquire có queue; chọn API có chủ đích.

## 31. Đọc kết quả khi downstream là bottleneck

Nếu cả hai mode đều đạt đúng 64 active calls và 250 attempts/s, throughput có thể gần nhau khi dependency là bottleneck. Virtual mode có thể dùng ít platform threads hơn và giữ nhiều waiter với chi phí thấp hơn.

Nếu p99 vẫn cao, queue wait tăng và downstream latency chiếm phần lớn end-to-end time, đổi thread model không làm dependency nhanh hơn. Cần giảm offered load, tăng capacity downstream có căn cứ hoặc cải thiện query/service.

## 32. Đọc kết quả khi platform threads là bottleneck

Virtual mode có thể cải thiện nếu platform pool bị chiếm bởi nhiều blocking I/O trong khi CPU còn headroom và downstream vẫn còn capacity. Dấu hiệu:

- Platform workers gần như đều đang chờ socket/DB.
- Executor queue age tăng.
- CPU utilization thấp hoặc vừa phải.
- Downstream active calls chưa đạt giới hạn do worker starvation.
- Virtual mode tăng accepted/completed throughput mà downstream cap không đổi.

Xác minh không phải do khác biệt queue, arrival rate, timeout hoặc pool configuration.

## 33. Đọc kết quả khi CPU là bottleneck

Nếu CPU quota đã bão hòa, runnable work tăng và throttling cao, virtual threads không tạo thêm CPU. Với CPU-heavy code, bounded platform pool có thể cho behavior dễ dự đoán hơn; virtual tasks vẫn cần giới hạn concurrency để tránh oversubscription.

Đo CPU time theo request/class, JFR CPU profile, throttling và p99. Thử giảm CPU-heavy concurrency hoặc batch size trước khi tăng task count.

## 34. Đọc kết quả khi memory là bottleneck

Virtual threads rẻ hơn platform threads nhưng không miễn phí. Nếu mỗi task giữ 1 MiB payload và có 256 tasks đang chờ, payload retention có thể chiếm khoảng 256 MiB ngoài overhead object/context.

Giữ cùng max in-flight và byte budget. Đo retained payload bytes, heap post-GC, RSS và direct buffers. Nếu workload có body lớn, streaming và byte reservation có thể quan trọng hơn thread model.

## 35. Retry và failure isolation giống nhau

Đảm bảo hai mode dùng cùng retry executor/policy và không để retry tạo concurrency vượt cap:

- Mỗi attempt phải reacquire downstream permit.
- Mỗi attempt phải consume outbound rate token.
- Backoff không giữ worker/permit nếu có thể schedule non-blocking.
- Deadline gốc không được reset.
- Cancel request phải ngăn retry tiếp theo.
- Side-effecting call phải idempotent hoặc có deduplication.

Không để virtual mode retry từ một virtual thread không giới hạn trong khi platform mode dùng bounded retry executor; đó là hai workload khác nhau.

## 36. Shutdown và cancellation trong hai mode

Test SIGTERM/drain hoặc application shutdown khi downstream đang chậm:

- Đóng admission gate trước.
- Không submit root operation mới.
- Hủy hoặc drain operation trong deadline.
- Cancel downstream transport thật sự.
- Đợi operation terminal trước khi release permit.
- Đóng shared client sau khi mọi user đã dừng.

Virtual thread interrupt có thể hỗ trợ cancellation ở nhiều blocking APIs, nhưng không đảm bảo mọi native call hoặc client library dừng ngay. Platform worker cũng cần cooperative cancellation. Đo thời gian từ cancel tới resource release cho cả hai mode.

## 37. Thực hiện từng lượt chạy

1. Build một binary/config duy nhất với mode được chọn bằng flag.
2. Khởi động downstream test service và fault proxy.
3. Xác minh budgets: in-flight 256, downstream permits 64, attempt rate 250/s.
4. Warm-up JVM và client pools; không đưa warm-up vào measurement.
5. Chạy platform mode với workload trace đã lưu.
6. Cool-down tới khi in-flight, pool và queue về baseline.
7. Reset downstream/test proxy state.
8. Chạy virtual mode với cùng trace và budgets.
9. Lặp ít nhất vài lượt và đổi thứ tự mode để giảm bias do warm cache/host drift.
10. Chạy từng fault scenario riêng.
11. So sánh percentile, resource peaks, errors và recovery.

Không chạy hai mode đồng thời trên cùng downstream nếu mục tiêu là so sánh độc lập.

## 38. Bảng kết quả cần điền

| Metric | Platform | Virtual | Ghi chú |
|---|---:|---:|---|
| Offered requests/s | | | Cùng generator profile |
| Accepted requests/s | | | Admission cap 256 |
| Successful requests/s | | | Logical requests |
| Rejected/timeout % | | | Theo reason |
| p50 / p95 / p99 | | | End-to-end |
| Downstream active peak | | | Không vượt 64 |
| Downstream attempts/s peak | | | Không vượt 250/s ngoài burst policy |
| In-flight peak | | | Không vượt 256 |
| Platform thread peak | | | Bao gồm JVM/client threads |
| Virtual outstanding peak | | | Chỉ ở virtual mode |
| Executor queue peak | | | Platform mode |
| Heap post-GC / peak | | | Cùng heap config |
| RSS / cgroup memory peak | | | Cùng container limit |
| CPU cores / throttled time | | | Cùng CPU quota |
| FD/socket peak | | | Cùng client/pool config |
| Cancellation-to-release p99 | | | Resource cleanup |
| Recovery time | | | Sau khi gỡ fault |

Không điền số liệu giả định. Lưu raw run artifacts, config hash, JDK version và timestamp để có thể tái lập.

## 39. Acceptance criteria

Lab đạt khi:

1. Cả hai mode tuân thủ in-flight cap 256.
2. Cả hai mode không vượt 64 active downstream calls.
3. Outbound attempt rate tuân thủ token bucket chung.
4. Mọi request dùng cùng 800 ms overall deadline.
5. Timeout/cancel cuối cùng release downstream lease và in-flight permit đúng một lần.
6. Queue/task count không tăng vô hạn dưới sustained overload.
7. Fault reset/blackhole không làm FD/thread/connection count tăng mãi.
8. Khi fault được gỡ, successful throughput và latency phục hồi theo recovery criteria.
9. Kết quả ghi rõ bottleneck là thread scheduling, CPU, memory, queue hay downstream.
10. So sánh lặp lại cho kết quả đủ ổn định để giải thích.

Không yêu cầu virtual mode phải có latency thấp hơn trong mọi scenario. Acceptance tập trung vào budgets, correctness và giải thích kết quả.

## 40. Lỗi thường gặp trong benchmark

| Sai lệch | Vì sao làm kết quả sai |
|---|---|
| Virtual mode không có admission cap | Tạo vô hạn task và memory pressure |
| Tăng downstream pool chỉ cho virtual mode | So sánh hai capacity khác nhau |
| Dùng offered load khác nhau | Không thể so throughput/latency trực tiếp |
| Closed-loop load generator | Che giấu queue buildup khi latency tăng |
| Không tính queue wait vào deadline | Một mode có thêm thời gian chờ miễn phí |
| Retry khác policy | Attempt rate và downstream load khác nhau |
| Không warm-up JIT/pool | Kết quả chịu startup noise |
| Chỉ đo platform threads | Bỏ qua số virtual tasks và retained context |
| Release permit ngay khi caller timeout | Over-admit khi I/O vẫn đang chạy |
| Không kiểm tra recovery | Bỏ sót stale connections và retry backlog |

## 41. Mở rộng lab: thay đổi một biến

Sau khi baseline công bằng hoàn tất, chạy các biến thể riêng:

- Tăng downstream cap từ 64 lên 96 trong môi trường test và xem dependency có chịu được không.
- Giảm in-flight cap từ 256 xuống 128 để đo tác động queue/heap.
- Giảm overall deadline để xem stale work bị loại sớm hơn.
- Thay payload nhỏ bằng streaming payload lớn và thêm byte budget.
- Chèn 1% hoặc 5% tail latency.
- Thêm CPU-heavy stage trước downstream.
- Thêm nhiều tenant với weighted admission.

Mỗi run chỉ đổi một biến và ghi rõ config diff. Không dùng kết quả của biến thể để thay thế baseline so sánh platform/virtual.

## 42. Câu hỏi phân tích sau lab

1. Khi downstream khỏe và latency thấp, mode nào đạt throughput cao hơn? Khác biệt có ý nghĩa thống kê không?
2. Khi downstream chậm, queue nằm ở platform executor hay semaphore wait? Hai loại wait được đo riêng thế nào?
3. Platform workers có bị chiếm bởi blocking I/O trong khi CPU còn rảnh không?
4. Virtual mode có giữ nhiều request context/payload hơn và làm heap tăng không?
5. Downstream active peak có giống nhau ở hai mode không?
6. Retry attempts có vượt rate budget hoặc amplification threshold không?
7. Blackhole có làm operation giữ permit quá deadline không?
8. JFR có ghi nhận virtual-thread pinning hoặc scheduler contention không?
9. Khi CPU-bound, virtual threads có tăng throughput hay chỉ tăng runnable work?
10. Khi dependency là bottleneck, thay thread model có thay đổi giới hạn throughput không?

## 43. Những điểm cần ghi nhớ

- Platform threads thường map tới native OS threads; virtual threads được JVM schedule trên carrier platform threads.
- Virtual threads phù hợp nhiều blocking I/O tasks nhưng không tạo thêm CPU, connection hoặc downstream capacity.
- So sánh công bằng phải giữ nguyên workload, admission cap, downstream concurrency/rate budget, timeout, retry và fault profile.
- Một admission gate giới hạn tổng accepted in-flight operations; virtual executor per-task tự nó không phải bounded.
- Dùng cùng semaphore 64 permits và token bucket 250 attempts/s cho cả hai mode.
- Deadline bắt đầu từ ingress và bao gồm queue/acquire/call/cleanup; không reset ở mỗi stage/retry.
- Release permit khi transport thực sự terminal, không chỉ khi caller ngừng chờ.
- Đo offered/accepted/completed/rejected rates, p95/p99, queue wait, CPU, heap/RSS, threads, FD, connections và recovery.
- Virtual tasks vẫn giữ heap/context/payload; unbounded task creation có thể gây memory pressure.
- Kiểm tra pinning và scheduler behavior theo đúng JDK version.
- Fault injection phải bao gồm latency, tail latency, refused, reset, blackhole và recovery.
- Kết luận phải chỉ ra bottleneck thực tế; không kết luận virtual threads luôn nhanh hơn.

## 44. Kết luận thực hành

So sánh platform thread và virtual thread chỉ có ý nghĩa khi hai mode chịu cùng workload và cùng ngân sách downstream. Nếu cả hai đều bị giới hạn bởi 64 concurrent calls hoặc 250 attempts/giây, virtual threads không làm dependency xử lý nhanh hơn; lợi ích có thể nằm ở việc giảm số native threads bị giữ khi chờ I/O và cải thiện khả năng quản lý nhiều operation đồng thời.

Lab thành công khi chứng minh được hard caps vẫn có hiệu lực, timeout/cancellation giải phóng resource, queue không tăng vô hạn và recovery ổn định. Chọn execution model dựa trên workload, CPU/memory profile, thư viện đang dùng và số liệu đo được, đồng thời luôn giữ admission control và downstream budgets độc lập với thread model.
