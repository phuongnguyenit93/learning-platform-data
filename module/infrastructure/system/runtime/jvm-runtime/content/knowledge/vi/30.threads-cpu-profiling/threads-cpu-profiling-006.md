# Phân biệt nghẽn luồng, nghẽn pool và nghẽn dịch vụ phụ thuộc

Khi một Java service chậm, biểu đồ CPU cao hoặc thread dump có nhiều thread WAITING chưa đủ để kết luận nguyên nhân. Request có thể đang chờ worker thread trong executor, chờ connection từ pool, chờ lock, chờ CPU được scheduler cấp, hoặc chờ database/HTTP service trả lời. Các tình huống này có biểu hiện bề ngoài giống nhau nhưng cần cách điều tra và cách xử lý khác nhau.

Muốn chẩn đoán đúng, cần xác định request đang tiêu thụ thời gian ở đâu:

1. **Nghẽn luồng (thread contention):** nhiều threads tranh chấp CPU, monitor/lock hoặc một tài nguyên đồng bộ; threads có thể RUNNABLE, BLOCKED, PARKED hoặc bị scheduler trì hoãn.
2. **Nghẽn pool (pool saturation):** công việc không lấy được worker, connection hoặc resource lease vì pool đã hết capacity; request phải chờ trong queue hoặc chờ acquire.
3. **Nghẽn dịch vụ phụ thuộc (downstream bottleneck):** thread đã được cấp để thực hiện operation nhưng đang chờ database, HTTP service, broker, filesystem hoặc một hệ thống khác phản hồi.

Một request có thể gặp nhiều dạng nghẽn nối tiếp. Ví dụ executor có queue tăng vì các worker đang chờ database; nguyên nhân gốc có thể là database chậm, còn executor saturation là hệ quả lan truyền. Phải lần theo critical path và timestamp thay vì chỉ nhìn nơi queue xuất hiện.

Bài học thuộc chương **Phân tích luồng và CPU** của module RUNTIME_JVM_RUNTIME. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên; bài này tập trung vào cách phân biệt nghẽn luồng, nghẽn pool và nghẽn dịch vụ phụ thuộc bằng thread dumps, metrics, JFR và tracing.

Sau bài học, bạn có thể:

- Phân biệt CPU saturation, lock contention, blocking wait và scheduler delay.
- Đọc trạng thái RUNNABLE, BLOCKED, WAITING và TIMED_WAITING trong thread dump.
- Nhận biết executor queue saturation, worker starvation và nested-task deadlock.
- Phân biệt chờ worker thread với chờ connection/client resource.
- Đo thời gian acquire, queue wait, service time và end-to-end latency.
- Dùng thread dump nhiều thời điểm, JFR, pool metrics và distributed traces để xác định bottleneck.
- Áp dụng Little's Law để hiểu quan hệ giữa throughput, concurrency và thời gian chờ.
- Chọn biện pháp xử lý phù hợp mà không chỉ tăng pool size một cách mù quáng.
- Phân biệt tác động của platform threads và virtual threads đối với pool saturation.
- Xây dựng quy trình điều tra có thể lặp lại và kiểm chứng.

## 1. Ba nơi request có thể phải chờ

Một request đi qua nhiều lớp thực thi. Ví dụ:

~~~mermaid
flowchart TD
    A[Request đến] --> B[Ingress / request executor]
    B --> C[Application code]
    C --> D{Cần worker hoặc resource?}
    D -->|Worker| E[Executor queue / worker]
    D -->|Connection| F[Connection pool]
    E --> G[Database / HTTP / broker]
    F --> G
    G --> H[Response về]
    H --> I[Hoàn tất request]
~~~

Trong thực tế, application có thể dùng cùng thread xuyên suốt hoặc chuyển sang executor khác. Điểm quan trọng là tách thời gian:

| Khoảng thời gian | Câu hỏi | Ví dụ dấu hiệu |
|---|---|---|
| Ingress queue wait | Request chờ được dispatch bao lâu? | Request executor queue tăng. |
| Worker queue wait | Task chờ worker bao lâu? | Executor active count chạm max, queue tăng. |
| Lock wait | Thread chờ monitor/lock nào? | BLOCKED hoặc JFR monitor contention. |
| Resource acquire wait | Chờ connection/permit/buffer bao lâu? | Pool pending borrowers hoặc acquire latency cao. |
| Downstream service time | External operation mất bao lâu? | DB query/HTTP span dài. |
| CPU execution time | Thread thực sự dùng CPU bao lâu? | CPU samples và thread CPU time cao. |
| Scheduler delay | Thread runnable nhưng không được chạy kịp? | Run queue/CPU throttling/CPU pressure. |

Nếu chỉ đo end-to-end latency, tất cả các khoảng này bị gộp lại. Cần instrumentation ở các ranh giới để tìm đúng phần chiếm thời gian.

## 2. Nghẽn luồng là gì?

Nghẽn luồng là tình huống tiến độ của công việc bị hạn chế bởi khả năng thực thi hoặc phối hợp của threads. Có nhiều nguyên nhân khác nhau:

- **CPU saturation:** threads cần CPU nhiều hơn capacity hiện có.
- **Lock contention:** nhiều threads tranh cùng monitor, ReentrantLock hoặc synchronization primitive.
- **Thread starvation:** task cần worker nhưng worker bị chiếm bởi task khác hoặc pool không có capacity.
- **Blocking I/O:** thread giữ worker trong lúc chờ socket, file, database hoặc remote call.
- **Scheduler delay:** thread runnable nhưng bị trì hoãn do CPU contention, quota hoặc host scheduling.
- **Deadlock/livelock:** threads không tiến triển hoặc liên tục tranh chấp mà không hoàn thành công việc.

Không nên gọi mọi thread WAITING là nghẽn. WAITING có thể là trạng thái bình thường khi thread chờ queue, condition hoặc event. Cần xem stack trace, số lượng threads, thời gian chờ và tác động tới request.

### 2.1. CPU-bound thread

CPU-bound thread dành phần lớn thời gian thực thi instructions. Trong thread dump, nó thường xuất hiện RUNNABLE với stack trace nằm trong vòng lặp tính toán, parser, compression, cryptography hoặc xử lý dữ liệu.

Dấu hiệu bổ sung:

- Process/container CPU usage cao hoặc chạm quota.
- CPU samples tập trung vào một số method.
- Throughput không tăng khi tăng concurrency.
- Run queue hoặc CPU pressure tăng.
- Thread CPU time cao so với wall-clock time.

RUNNABLE không có nghĩa thread đang chạy trên CPU tại đúng thời điểm chụp dump; thread có thể đang runnable nhưng chưa được scheduler cấp CPU. Ghép dump với OS/cgroup metrics và JFR.

### 2.2. Lock contention

Khi một thread giữ lock lâu, các threads khác có thể phải chờ vào monitor hoặc explicit lock. Với monitor intrinsic, thread chờ lấy monitor thường có trạng thái BLOCKED. Với LockSupport/Condition, thread có thể WAITING hoặc TIMED_WAITING.

Ví dụ:

~~~java
public final class SharedCache {
    private final Map<String, String> values = new HashMap<>();

    public synchronized String getOrLoad(String key) {
        String value = values.get(key);
        if (value != null) {
            return value;
        }

        // Giả sử loadFromRemote có thể mất hàng trăm ms.
        value = loadFromRemote(key);
        values.put(key, value);
        return value;
    }

    private String loadFromRemote(String key) {
        return key;
    }
}
~~~

Nếu loadFromRemote thực hiện I/O trong synchronized method, lock bị giữ trong suốt thời gian I/O. Các threads khác muốn đọc cache cũng phải chờ. Một downstream chậm có thể biến thành lock contention và làm nghẽn toàn bộ cache.

Cách thiết kế thường tốt hơn là chỉ giữ lock cho thao tác cập nhật ngắn, hoặc dùng cơ chế cache/loading có concurrency semantics phù hợp. Không đưa remote call, sleep hoặc công việc không giới hạn thời gian vào critical section.

### 2.3. Deadlock và starvation

Deadlock xảy ra khi các threads giữ tài nguyên và chờ lẫn nhau theo một chu trình không thể phá vỡ. Starvation xảy ra khi một thread/task liên tục không được cấp tài nguyên hoặc cơ hội thực thi đủ để tiến triển.

Thread dump có thể báo Java-level deadlock khi JVM phát hiện monitor cycle. Tuy nhiên, không phải mọi deadlock liên quan native locks hoặc external resources đều được phát hiện như vậy.

Nếu một task giữ lock A rồi chờ lock B, trong khi task khác giữ B rồi chờ A, cả hai có thể dừng vĩnh viễn. Giữ thứ tự lock nhất quán, giảm phạm vi lock và đặt timeout/cancellation cho thao tác chờ khi phù hợp.

## 3. Đọc thread states đúng cách

Java thread dump thường hiển thị các trạng thái:

| State | Ý nghĩa | Điều cần xem |
|---|---|---|
| RUNNABLE | Thread có thể đang chạy hoặc sẵn sàng chạy; một số native I/O cũng có thể hiện RUNNABLE. | CPU samples, stack, OS scheduling, throttling. |
| BLOCKED | Thread chờ monitor intrinsic để vào synchronized region. | Lock owner, monitor address, thời gian giữ lock. |
| WAITING | Thread chờ vô thời hạn một điều kiện/event. | Object/condition/park point và thread nào có thể đánh thức. |
| TIMED_WAITING | Thread chờ với timeout. | Sleep, timed park, timed wait, socket/client timeout. |
| TERMINATED | Thread đã kết thúc; thường không còn xuất hiện trong dump sống. | Lifecycle và task completion. |

State là snapshot, không phải root cause. Một thread WAITING trong LinkedBlockingQueue.take() có thể chỉ là worker rảnh chờ task. Nếu toàn bộ worker đều WAITING trên downstream future trong khi queue chứa task mới, đó có thể là starvation hoặc thiết kế async bị block.

### 3.1. Stack trace quan trọng hơn tên state đơn lẻ

Ví dụ các stack patterns:

~~~text
java.lang.Thread.State: BLOCKED
  at com.example.Cache.update(Cache.java:82)
  - waiting to lock <0x00000000...> (a com.example.Cache)
~~~

Đây là dấu hiệu thread chờ monitor. Cần tìm thread đang giữ monitor đó và xem critical section làm gì.

~~~text
java.lang.Thread.State: WAITING
  at jdk.internal.misc.Unsafe.park(Native Method)
  at java.util.concurrent.locks.LockSupport.park(...)
  at java.util.concurrent.ArrayBlockingQueue.take(...)
~~~

Stack này có thể chỉ là worker rảnh chờ task trong queue. Không nên xem nó là lỗi nếu queue và worker utilization bình thường.

~~~text
java.lang.Thread.State: TIMED_WAITING
  at java.net.SocketInputStream.socketRead0(Native Method)
~~~

Đây có thể là blocking network read. Cần kiểm tra socket timeout, remote service latency và call site.

Các tên lớp/stack cụ thể phụ thuộc JDK và thư viện; dùng chúng như dấu hiệu để điều tra chứ không phải kết luận độc lập.

## 4. Nghẽn pool: worker pool và resource pool

Pool là tập tài nguyên hữu hạn được tái sử dụng hoặc cấp phát theo giới hạn. Hai nhóm pool dễ nhầm:

1. **Execution pool:** quản lý threads hoặc workers để chạy tasks.
2. **Resource pool:** quản lý connection, session, buffer hoặc handle tới một hệ thống/tài nguyên.

Một request có thể chờ ở executor queue trước khi có worker, sau đó lại chờ connection pool, rồi tiếp tục chờ database. Mỗi chặng cần metric riêng.

### 4.1. Executor saturation

Executor bị bão hòa khi không còn worker capacity để nhận thêm task ngay lập tức và queue bắt đầu tăng hoặc tasks bị reject.

Các dấu hiệu:

- active thread count gần maximum pool size trong thời gian dài.
- queue size/queue wait time tăng.
- task completion rate thấp hơn task submission rate.
- RejectedExecutionException hoặc rejection counter tăng.
- request latency tăng trước khi task bắt đầu chạy.
- Worker threads bị block trên I/O, lock hoặc future.

Pool đầy là triệu chứng. Cần xem worker đang làm gì. Nếu workers bị giữ bởi database calls chậm, tăng executor size có thể tạo thêm connection demand và làm database quá tải hơn.

### 4.2. Resource pool saturation

Ví dụ database connection pool:

- active connections chạm max.
- idle connections bằng 0.
- pending borrowers tăng.
- acquire latency tăng.
- acquire timeout hoặc connection timeout xuất hiện.

Điều này có nghĩa các request đã đến code cần database nhưng chưa lấy được connection. Chúng có thể đang giữ worker thread trong lúc chờ pool. Vì vậy, thread pool saturation có thể là hậu quả của connection pool saturation.

### 4.3. Pool metrics cần có

| Metric | Executor | Connection/client pool |
|---|---|---|
| Capacity/max | max workers | max connections/leases |
| Active/in-use | active workers | active connections |
| Idle | thường không áp dụng trực tiếp | idle connections |
| Pending/queue | queued tasks | pending borrowers/acquirers |
| Wait duration | time from submit to task start | acquire latency |
| Completion/release | completed tasks | returned/closed leases |
| Timeout/rejection | rejected task, queue timeout | acquire timeout, connection failure |
| Utilization | active/max | in-use/max |

Đo p50/p95/p99 wait duration hữu ích hơn chỉ xem average. Một pool có utilization trung bình 50% vẫn có thể có burst ngắn làm pending wait tăng.

## 5. Executor queue saturation và worker starvation

### 5.1. Queue tăng vì arrival rate vượt service rate

Nếu task đến nhanh hơn tốc độ workers hoàn thành, queue sẽ tăng. Trong một khoảng ngắn, queue hấp thụ burst; nếu mất cân bằng kéo dài, queue tăng không giới hạn có thể dẫn đến memory pressure, timeout và latency cao.

Giới hạn queue giúp tạo backpressure và giới hạn memory, nhưng queue quá nhỏ có thể làm reject sớm. Chọn capacity dựa trên latency budget, task size và khả năng xử lý downstream.

### 5.2. Little's Law

Little's Law mô tả quan hệ ổn định giữa số lượng công việc trong hệ thống, throughput và thời gian lưu lại:

~~~text
L = λ × W
~~~

Trong đó:

- L: số lượng trung bình công việc trong hệ thống.
- λ: arrival/completion rate trung bình trong trạng thái ổn định.
- W: thời gian trung bình một công việc ở trong hệ thống.

Ví dụ, service xử lý 200 tasks/s và mỗi task nằm trong executor queue trung bình 0.1 s:

~~~text
L = 200 × 0.1 = 20 tasks
~~~

Nếu queue trung bình tăng lên 100 tasks ở cùng throughput 200/s, queue wait trung bình có thể gần 0.5 s theo quan hệ trên. Đây là cách đọc trạng thái trung bình; không thay thế latency distribution hoặc mô hình queueing khi hệ thống không ổn định.

### 5.3. Queue dài làm tăng latency

Queue không làm service xử lý nhanh hơn. Nó chỉ giữ công việc chờ. Nếu request có deadline 300 ms nhưng phải chờ queue 500 ms, task có thể đã hết giá trị trước khi bắt đầu.

Giới hạn queue, timeout khi submit/acquire, cancellation và load shedding giúp hệ thống từ chối sớm thay vì giữ backlog vô hạn.

### 5.4. Worker starvation do nested task

Một lỗi phổ biến là task chạy trong bounded executor submit task con vào chính executor đó rồi block chờ Future:

~~~java
ExecutorService pool = Executors.newFixedThreadPool(2);

Future<Integer> parent = pool.submit(() -> {
    Future<Integer> child = pool.submit(() -> 42);
    return child.get();
});
~~~

Nếu cả hai worker đều chạy parent tasks theo cùng kiểu và mỗi parent chờ child, không còn worker để chạy child. Đây là thread starvation deadlock.

Không block worker của một bounded pool để chờ task khác cần chính pool đó. Có thể compose bằng CompletableFuture/asynchronous pipelines, dùng executor tách biệt có capacity phù hợp hoặc thiết kế task không phụ thuộc nested blocking.

### 5.5. Rejection policy

Khi queue đầy và pool đạt maximum, ThreadPoolExecutor áp dụng rejection handler. Các policy như AbortPolicy, CallerRunsPolicy, DiscardPolicy và DiscardOldestPolicy có semantics khác nhau.

CallerRunsPolicy có thể tạo backpressure bằng cách chạy task trên caller thread khi executor còn hoạt động; nhưng nó có thể làm thread submit bị block và làm lan truyền latency tới upstream. Khi executor đã shutdown, policy có thể không chạy task. Discard policies có thể làm mất công việc nếu không có accounting.

Chọn policy theo semantics của task, durability và khả năng retry; không để rejection âm thầm biến thành mất dữ liệu.

## 6. Chờ dịch vụ phụ thuộc: database, HTTP và broker

Downstream bottleneck xảy ra khi service phụ thuộc phản hồi chậm hoặc không đủ capacity. Thread trong ứng dụng có thể bị giữ trong socket read, JDBC call, client future hoặc retry/backoff.

### 6.1. Database chậm

Dấu hiệu:

- DB query duration tăng trong tracing/DB metrics.
- Connection active cao và pending borrowers tăng.
- JDBC threads có stack trong driver/socket read.
- DB CPU, lock waits, I/O hoặc connection count tăng.
- Application executor active count cũng có thể tăng vì workers giữ connection hoặc chờ query.

Tách thời gian acquire connection khỏi query execution time. Nếu acquire wait cao nhưng query duration bình thường, pool capacity hoặc connection leak có thể là vấn đề. Nếu acquire nhanh nhưng query duration cao, điều tra database/query/lock/network.

### 6.2. HTTP service chậm

Dấu hiệu:

- HTTP client spans có duration cao.
- Socket read hoặc response body consumption kéo dài.
- Connection pool pending acquire tăng.
- Remote status/error/timeout tăng.
- Retry attempts và in-flight requests tăng.

Tách connection acquisition, DNS/connect/TLS, time-to-first-byte, response transfer và application processing. Không gộp mọi thời gian thành “HTTP chậm”.

### 6.3. Message broker hoặc queue chậm

Consumer lag tăng có thể do:

- Message rate đến vượt processing rate.
- Consumer threads/pool thiếu capacity.
- Handler chậm do DB/HTTP downstream.
- Partition/ordering constraint giới hạn parallelism.
- Broker/network fetch latency.
- Retry hoặc poison messages làm giảm tiến độ.

Kiểm tra lag, fetch rate, processing duration, ack/commit latency, retry count và partition assignment.

### 6.4. Downstream timeout và retry amplification

Khi dependency chậm, caller có thể retry. Retry làm tăng request rate tới dependency đang quá tải, giữ nhiều in-flight operations và tiêu thụ thêm worker/connection capacity.

Áp dụng:

- Deadline end-to-end và timeout từng hop.
- Retry có giới hạn, exponential backoff và jitter.
- Circuit breaker hoặc load shedding khi phù hợp.
- Bulkhead để cô lập dependency.
- Giới hạn concurrency tới downstream.
- Idempotency cho operation có side effects.

Timeout không tự dừng mọi operation ở server phía bên kia. Client cancellation và server-side cancellation cần contract rõ ràng.

## 7. Phân biệt ba loại nghẽn qua bằng chứng

| Quan sát | Nghẽn luồng/CPU/lock | Nghẽn executor/resource pool | Downstream bottleneck |
|---|---|---|---|
| CPU usage | Có thể cao nếu CPU-bound; thấp nếu lock/blocking. | Có thể thấp nếu workers đang chờ; cao nếu task CPU-bound. | Thường thấp hoặc dao động khi threads chờ I/O. |
| Thread dump | RUNNABLE trong compute, BLOCKED ở lock, hoặc nhiều park/wait. | Workers bận/queue chờ; caller chờ acquire/submit. | Stack trong socket/JDBC/client wait. |
| Queue/pending | Có thể không tăng nếu lock cục bộ. | Executor queue hoặc pool pending tăng rõ. | Downstream in-flight/remote queue/lag tăng. |
| Pool utilization | Không nhất thiết cao. | Active/in-use chạm max. | Có thể cao thứ cấp vì calls giữ worker/connection. |
| Trace spans | Lock/CPU span hoặc app processing dài. | Queue/acquire wait span dài. | External dependency span dài. |
| Root cause cần kiểm tra | CPU, lock owner, scheduler, critical section. | Capacity, queue, leaks, worker behavior. | Remote service, query, network, timeout/retry. |

Không có một dấu hiệu đơn lẻ đủ để phân loại. Hãy ghép ít nhất thread dump, pool metrics và trace/remote metrics trong cùng cửa sổ thời gian.

## 8. Chụp và đọc thread dump

Trên HotSpot, jcmd là công cụ thường dùng:

~~~bash
jcmd <pid> Thread.print -l
~~~

Option -l yêu cầu thông tin lock bổ sung trên các phiên bản hỗ trợ. Có thể dùng:

~~~bash
jcmd <pid> help Thread.print
jcmd <pid> VM.version
~~~

Trên một số môi trường có thể dùng kill -3 <pid> để yêu cầu JVM dump threads ra standard output/error; hành vi và nơi ghi phụ thuộc OS/runtime/container logging.

### 8.1. Lấy nhiều dump

Một dump chỉ là snapshot. Lấy 3–5 dumps cách nhau vài giây trong lúc incident để quan sát:

- Thread nào luôn ở cùng stack?
- Thread nào tiến triển qua các stack frames?
- Lock owner có thay đổi không?
- Pool workers có cùng chờ một dependency không?
- Có thread nào bị kẹt trong cùng native call?

Không lấy dump quá dày làm tăng overhead hoặc tạo lượng log lớn trong incident nghiêm trọng.

### 8.2. Nhóm threads theo stack

Nhóm thread theo:

- Thread name/pool prefix.
- State.
- Top application frame.
- Lock/monitor identity.
- Socket/JDBC/client library frame.
- Executor worker queue take/park.

Nếu hàng trăm request threads có cùng stack chờ một connection pool acquire, đó là bằng chứng pool saturation. Nếu chúng đều nằm trong socket read tới cùng dependency, điều tra downstream.

### 8.3. Tìm deadlock

Thread dump HotSpot có thể có phần Found one Java-level deadlock. Ngoài ra có thể dùng ThreadMXBean:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;
import java.util.Arrays;

public final class DeadlockCheck {
    public static void main(String[] args) {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        long[] ids = bean.findDeadlockedThreads();
        if (ids != null) {
            Arrays.stream(ids).forEach(System.out::println);
        }
    }
}
~~~

findDeadlockedThreads có thể phát hiện deadlocks liên quan monitor và ownable synchronizers mà JVM hỗ trợ. Nó không phát hiện mọi dạng distributed deadlock hoặc resource cycle nằm ngoài JVM.

## 9. JFR để phân biệt CPU, lock và blocking

JFR ghi nhận nhiều loại runtime events với overhead có thể kiểm soát theo recording settings. Event names và fields phụ thuộc JDK.

Một số event có thể hữu ích:

- jdk.ExecutionSample: sampled Java execution stack.
- jdk.NativeMethodSample: native execution samples trên runtime hỗ trợ.
- jdk.JavaMonitorEnter: monitor contention.
- jdk.ThreadPark: thread park/wait.
- jdk.ThreadCPULoad: CPU load theo thread nếu runtime/profile cung cấp.
- jdk.SocketRead và jdk.SocketWrite: socket I/O duration/data theo event semantics.
- jdk.JavaThreadStatistics: thống kê thread theo runtime.
- jdk.GarbageCollection: collection events để kiểm tra pause/GC overlap.

Xác nhận event availability bằng:

~~~bash
jcmd <pid> JFR.start name=thread-analysis settings=profile duration=120s filename=thread-analysis.jfr
jfr summary thread-analysis.jfr
jfr metadata thread-analysis.jfr
~~~

Đọc metadata trước khi lọc event. Recording profile có thể không bật mọi event hoặc có threshold/sampling; không coi việc thiếu event là bằng chứng operation không xảy ra.

### 9.1. CPU-bound signature

Nếu ExecutionSample tập trung vào một method tính toán và thread CPU time cao, khả năng CPU-bound tăng. Đối chiếu CPU usage/cgroup throttling và throughput.

### 9.2. Lock contention signature

Nếu JavaMonitorEnter duration cao hoặc nhiều threads chờ cùng monitor, xác định lock owner và critical section. Với explicit locks dùng park, xem ThreadPark và stack frames của synchronizer.

### 9.3. I/O wait signature

Nếu socket read/write durations cao và trace span tương ứng dài, điều tra remote endpoint, network và client timeout. Nếu thread đang chờ pool acquire trước khi socket operation bắt đầu, bottleneck nằm ở client pool capacity.

### 9.4. Thread park không tự động là nghẽn

ThreadPark có thể là queue idle, condition wait, synchronizer hoặc backoff bình thường. Đánh giá số thread, duration, stack, throughput và queue state. Không tối ưu chỉ vì JFR ghi nhiều park events.

## 10. Metrics và tracing ở cấp ứng dụng

Thread dump cho biết threads đang ở đâu tại một thời điểm; metrics cho biết xu hướng; distributed traces cho biết thời gian từng hop của request.

### 10.1. Executor metrics

Theo dõi:

- pool size và maximum pool size.
- active workers.
- queue size và remaining capacity.
- task submission/completion rate.
- queue wait duration.
- task execution duration.
- rejection count.
- task timeout/cancellation count.

ThreadPoolExecutor cung cấp một số counters như getActiveCount, getPoolSize, getQueue().size(), getCompletedTaskCount và getTaskCount. Các giá trị này có thể là snapshot/ước lượng trong lúc concurrency; không coi chúng như transactionally consistent counters.

Ví dụ instrumentation đơn giản:

~~~java
long submittedAt = System.nanoTime();
executor.execute(() -> {
    long startedAt = System.nanoTime();
    recordQueueWaitNanos(startedAt - submittedAt);
    try {
        process();
    } finally {
        recordExecutionNanos(System.nanoTime() - startedAt);
    }
});
~~~

Trong production, tránh tạo một Runnable wrapper mới theo cách làm thay đổi allocation đáng kể nếu đang đo chính allocation; dùng instrumentation của framework/metrics library khi phù hợp. Bảo đảm thời điểm submit/start được lưu thread-safe và task cancellation/rejection cũng được tính.

### 10.2. Resource pool metrics

Với connection pool, thu thập:

- total/max connections.
- active/idle.
- pending borrowers.
- acquire latency histogram.
- acquire timeout count.
- connection usage duration.
- leak detection warnings.
- validation/creation failures.

Nếu active connections luôn chạm max và pending tăng, xem connection usage duration và downstream query time. Nếu connection giữ lâu vì transaction mở hoặc application quên close, đây có thể là resource leak thay vì pool quá nhỏ.

### 10.3. Distributed tracing

Mỗi request nên có spans cho các bước quan trọng:

- ingress/dispatch.
- executor queue wait nếu có.
- connection acquire.
- database query.
- outbound HTTP.
- broker publish/consume.
- application processing.

Ghi trace IDs, dependency names và timeout/retry information. Không đưa credentials, payload nhạy cảm hoặc dữ liệu cá nhân vào span attributes.

### 10.4. Đo riêng queue wait và service time

Một external call có thể được chia thành:

~~~text
total dependency latency
  = client pool acquire wait
  + DNS/connect/TLS (nếu có)
  + remote service processing / network wait
  + response read / decode
~~~

Tương tự executor task:

~~~text
task lifecycle
  = submit-to-start queue wait
  + task execution
  + completion/dispatch overhead
~~~

Nếu chỉ đo tổng duration, khó phân biệt pool acquire với remote service processing.

## 11. Phân tích ví dụ thực tế

### 11.1. Executor queue tăng, CPU thấp

Quan sát:

- Executor max workers = 100.
- Active workers = 100.
- Queue size tăng liên tục.
- CPU usage = 25%.
- Thread dump cho thấy đa số workers đang ở socket read tới một HTTP dependency.
- Trace cho thấy outbound HTTP p99 tăng từ 80 ms lên 2 s.

Diễn giải:

Workers không thiếu vì CPU-bound work; chúng bị giữ trong blocking I/O. Executor saturation là hậu quả của HTTP dependency chậm. Tăng max workers có thể làm tăng số outbound requests và áp lực lên dependency. Cần kiểm tra remote latency, concurrency limit, timeout, retry và bulkhead.

### 11.2. Connection pool pending tăng, query duration bình thường

Quan sát:

- DB pool max = 30, active = 30, idle = 0.
- Pending borrowers tăng.
- Query p95 vẫn gần baseline.
- Connection usage duration tăng.
- Thread dump cho thấy nhiều request threads chờ pool acquire.

Diễn giải:

Vấn đề có thể là connection được giữ quá lâu, transaction scope rộng hoặc code chờ một thao tác khác trong lúc giữ connection. Kiểm tra connection lease duration, transaction boundaries, close paths và leak detection. Chỉ tăng max pool khi database còn capacity và connection demand thực sự cần tăng.

### 11.3. BLOCKED threads trên một monitor

Quan sát:

- Nhiều request threads BLOCKED trên cùng monitor.
- Một thread giữ monitor và nằm trong method có remote call.
- CPU usage thấp.
- Remote span dài.

Diễn giải:

Remote call nằm trong critical section. Downstream latency giữ lock lâu, biến thành monitor contention. Tách remote call khỏi synchronized section và chỉ khóa phần cập nhật state ngắn.

### 11.4. CPU cao, queue tăng, không có downstream span dài

Quan sát:

- CPU gần giới hạn container.
- JFR ExecutionSample tập trung vào parser/compression.
- Threads RUNNABLE.
- Executor active và queue tăng.
- External spans bình thường.

Diễn giải:

Đây là dấu hiệu CPU-bound hoặc CPU throttling. Tối ưu hot methods, giảm công việc trên request path, điều chỉnh concurrency/CPU limit sau khi đo. Không tăng worker count nếu CPU đã bão hòa.

## 12. Virtual threads thay đổi điều gì?

Virtual threads cho phép tạo nhiều concurrent tasks với chi phí thread thấp hơn platform threads trong nhiều workload blocking. Chúng giảm nhu cầu dùng một platform thread cho mỗi task đang chờ I/O, nhưng không làm downstream capacity vô hạn.

### 12.1. Không dùng virtual threads để bỏ giới hạn dependency

Nếu service chỉ có 30 database connections, tạo 10,000 virtual threads không làm database xử lý được 10,000 queries đồng thời. Cần semaphore, connection pool hoặc concurrency limiter để bảo vệ dependency.

### 12.2. Pooling platform threads và limiting concurrency là hai việc khác nhau

Với platform threads, pool thường giới hạn cả số worker threads lẫn số task đồng thời. Với virtual-thread-per-task executor, không nên pool virtual threads chỉ để tái sử dụng; thay vào đó giới hạn resource thực sự khan hiếm như DB connections, remote requests hoặc CPU-intensive work.

### 12.3. Pinning và blocking

Virtual thread có thể bị pin vào carrier thread trong một số tình huống tùy JDK, ví dụ một số synchronized/native interactions trên các phiên bản cụ thể. Dùng JFR events hoặc diagnostics của JDK mục tiêu để điều tra pinning. Không suy ra mọi synchronized block đều gây pinning trên mọi phiên bản.

### 12.4. Thread dump và tooling

Khả năng hiển thị virtual threads trong thread dumps, jcmd và monitoring APIs phụ thuộc JDK version và command. Dùng công cụ phù hợp với runtime; thread count lớn không nhất thiết đồng nghĩa platform thread exhaustion.

## 13. Các biện pháp xử lý theo loại bottleneck

| Loại nghẽn | Hướng xử lý có thể phù hợp | Rủi ro cần xem |
|---|---|---|
| CPU saturation | Tối ưu hot path, giảm serialization/copy, điều chỉnh CPU capacity/concurrency. | Tăng threads có thể tăng contention và queueing. |
| Lock contention | Rút ngắn critical section, giảm shared state, dùng concurrent structures phù hợp. | Thay lock có thể làm phức tạp consistency. |
| Executor saturation do blocking I/O | Đặt timeout, bulkhead, tách executor theo workload, async I/O hoặc virtual threads. | Tách pool có thể tăng tổng resource usage. |
| Executor queue overload | Bounded queue, backpressure, load shedding, deadline-aware rejection. | Reject sớm cần retry/durability semantics rõ. |
| Connection pool saturation | Kiểm tra lease duration/leak, query latency, transaction scope; điều chỉnh pool nếu downstream đủ capacity. | Pool lớn hơn có thể làm DB quá tải. |
| Downstream latency | Query/index tuning, remote capacity, cache, timeout/retry budget, circuit breaker. | Cache consistency và retry amplification. |
| Worker starvation | Tránh nested blocking trên cùng pool, tách execution domains, compose async. | Thêm executor có thể che giấu dependency cycle. |
| CPU throttling | Xem cgroup quota/period, CPU request/limit và JVM ergonomics. | Nâng limit có chi phí cluster và node capacity. |

Không áp dụng nhiều thay đổi cùng lúc. Thay một biến, chạy lại cùng workload và so sánh cùng metrics.

## 14. Quy trình điều tra có hệ thống

1. **Xác định symptom:** latency, throughput, timeout, error rate hay consumer lag tăng?
2. **Chọn cửa sổ incident:** thống nhất timestamps giữa application, JVM, database, broker và node.
3. **Đọc request traces:** xác định span nào chiếm thời gian lớn nhất.
4. **Đọc pool metrics:** executor active/queue/rejection; connection pool active/idle/pending/acquire wait.
5. **Chụp nhiều thread dumps:** nhóm theo thread name, state và stack trace.
6. **Xác định CPU/lock/I/O:** ghép JFR ExecutionSample, JavaMonitorEnter, ThreadPark và socket events.
7. **Kiểm tra downstream:** query latency, remote service p95/p99, broker lag, connection errors.
8. **Kiểm tra scheduler/container:** CPU usage, cgroup throttling, run queue và memory pressure.
9. **Lập causal chain:** ví dụ DB query chậm → connection giữ lâu → pending borrowers tăng → request threads chờ → executor queue tăng.
10. **Đề xuất một thay đổi có mục tiêu:** sửa query, timeout, lock scope, queue policy hoặc concurrency limit.
11. **Canary/load test:** giữ workload và môi trường gần tương đương.
12. **Xác nhận cả symptom lẫn root cause:** latency giảm, queue/pending giảm và downstream vẫn khỏe.

## 15. Những kết luận sai thường gặp

| Kết luận vội | Vì sao sai | Bằng chứng cần thêm |
|---|---|---|
| Nhiều WAITING threads nghĩa thread leak. | Worker idle có thể chờ queue bình thường. | Stack, queue size, thread lifecycle và task completion. |
| RUNNABLE nghĩa CPU-bound. | Thread có thể chờ scheduler hoặc nằm trong native I/O. | CPU samples, thread CPU time và stack. |
| Executor queue tăng nghĩa pool quá nhỏ. | Workers có thể bị downstream giữ lâu. | Worker stacks, task duration và dependency spans. |
| Connection pool đầy nghĩa tăng max connections. | Có thể connection bị leak hoặc giữ trong transaction quá lâu. | Lease duration, query time, close paths, DB capacity. |
| CPU thấp nghĩa không có nghẽn. | Lock, I/O và pool waits thường tiêu thụ ít CPU. | Thread states, queue/acquire wait và traces. |
| BLOCKED luôn là deadlock. | Có thể chỉ là contention tạm thời. | Lock owner, duration và progress qua nhiều dumps. |
| Tăng thread count luôn tăng throughput. | CPU/downstream capacity có thể không tăng; context switching và queueing tăng. | Throughput scaling, CPU, downstream load và latency. |
| Virtual threads giải quyết mọi pool saturation. | Chúng không tăng DB/HTTP/broker capacity. | Dependency concurrency, semaphore/pool pending và remote metrics. |
| Một thread dump đủ để tìm root cause. | Snapshot không cho biết tiến triển hoặc duration. | Nhiều dumps, JFR, metrics và traces cùng thời điểm. |
| Downstream span dài luôn do remote server. | Client pool acquire, network hoặc response decoding có thể chiếm thời gian. | Tách acquire/connect/remote/read/decode timings. |

## 16. Checklist chẩn đoán

- Request latency tăng ở bước nào trong trace?
- Thời gian queue wait đã được tách khỏi task execution chưa?
- Executor active count, queue size và rejection rate ra sao?
- Resource pool active/idle/pending và acquire latency ra sao?
- Thread dump có nhiều RUNNABLE, BLOCKED hay WAITING threads?
- Stack traces có trỏ tới cùng lock, queue, socket hoặc JDBC call không?
- Lock owner đang làm gì và giữ lock bao lâu?
- Worker có block chờ task con trong cùng executor không?
- CPU usage, CPU throttling và run queue có thay đổi không?
- JFR cho thấy CPU samples, monitor contention, parks hay socket waits nào?
- Database query duration có tách khỏi connection acquire wait không?
- HTTP spans có tách pool acquire, connect và response read không?
- Retry/timeout có làm tăng in-flight requests không?
- Có connection/resource leak hoặc lease duration bất thường không?
- Thay đổi đề xuất có bảo vệ downstream capacity và deadline không?
- Sau canary, cả queue, pool wait, downstream latency và p99 có cải thiện không?

## 17. Bài thực hành: tìm nguyên nhân của một request chậm

Mục tiêu là phân loại một incident giả lập thành thread contention, pool saturation hoặc downstream bottleneck.

### 17.1. Kịch bản A: executor bão hòa

Metrics:

- pool size: 40/40.
- queue size: 600 và đang tăng.
- CPU: 30%.
- task p95 execution: 1.8 s.

Thread dump cho thấy phần lớn workers đang chờ socket read. Trace cho thấy outbound HTTP p99 là 1.5 s.

Câu hỏi:

1. Executor queue wait hay HTTP span đang chiếm thời gian?
2. Tăng worker count có thể làm remote dependency chịu thêm tải không?
3. Timeout, concurrency limiter và bulkhead nên đặt ở đâu?

Kết quả mong đợi: xác định executor saturation là triệu chứng, HTTP dependency là bottleneck chính cần điều tra.

### 17.2. Kịch bản B: connection pool cạn

Metrics:

- DB pool max: 20.
- active: 20.
- idle: 0.
- pending: 70.
- query p95: 30 ms.
- connection lease p95: 1.2 s.

Câu hỏi:

1. Vì sao lease duration cao hơn query duration?
2. Có transaction hoặc application work nào đang giữ connection ngoài query không?
3. Có đường code nào không close/release connection?

Kết quả mong đợi: điều tra connection ownership, transaction scope và thời gian giữ lease trước khi tăng pool size.

### 17.3. Kịch bản C: lock contention

Metrics:

- CPU: 15%.
- request p99: 2.4 s.
- 80 request threads BLOCKED trên cùng monitor.
- lock owner đang gọi remote configuration service.

Câu hỏi:

1. Remote call nằm trong critical section nào?
2. Có thể lấy remote value trước khi vào lock không?
3. Có thể cập nhật immutable snapshot hoặc dùng lock ngắn hơn không?

Kết quả mong đợi: rút remote call khỏi critical section và đo lại monitor contention.

### 17.4. Viết kết luận có bằng chứng

Với mỗi kịch bản, ghi:

- Symptom.
- Evidence từ traces.
- Evidence từ pool metrics.
- Evidence từ thread dumps/JFR.
- Root cause hoặc giả thuyết còn cần kiểm chứng.
- Thay đổi nhỏ nhất để kiểm chứng.
- Metrics xác nhận sau canary.

Không ghi “thiếu thread” hoặc “database chậm” nếu chưa có bằng chứng phân biệt wait ở pool với service time.

## 18. Tự kiểm tra

**Tình huống 1:** Executor active threads chạm max, queue tăng, CPU thấp và workers nằm trong socket read. Nên điều tra gì trước?

**Gợi ý:** Outbound dependency, socket timeout, remote latency và concurrency; executor saturation có thể là hệ quả của I/O wait.

**Tình huống 2:** DB pool pending tăng nhưng query duration ổn định. Nên kiểm tra gì?

**Gợi ý:** Connection lease duration, transaction scope, connection release/close paths và các thao tác giữ connection ngoài query.

**Tình huống 3:** Một thread BLOCKED trên monitor. Có thể kết luận deadlock không?

**Gợi ý:** Không. Tìm lock owner, xem critical section và lấy nhiều dumps để xác định có tiến triển hay chu trình deadlock.

**Tình huống 4:** Nhiều worker WAITING trong queue take. Đây có phải pool saturation?

**Gợi ý:** Có thể là workers rảnh bình thường. Kiểm tra queue, active tasks, throughput và latency.

**Tình huống 5:** Hai parent tasks chiếm hết fixed pool rồi block chờ child tasks trong cùng pool. Đây là lỗi gì?

**Gợi ý:** Thread starvation deadlock do nested blocking; compose async hoặc tách execution resources.

**Tình huống 6:** Virtual threads tăng từ 1,000 lên 20,000 nhưng DB pool chỉ có 20 connections. Điều gì vẫn giới hạn throughput?

**Gợi ý:** Database connection capacity và query service time; cần giới hạn concurrency tới DB.

**Tình huống 7:** Trace cho thấy outbound span dài 800 ms. Có thể kết luận remote server xử lý 800 ms không?

**Gợi ý:** Chưa. Tách client pool acquire, DNS/connect/TLS, remote processing/network, response read và decode.

**Tình huống 8:** CPU thấp, p99 cao, nhiều threads BLOCKED trên một lock. Nên xem metric nào?

**Gợi ý:** Monitor contention duration, lock owner stack, critical section time và request traces.

## Kết luận

Nghẽn luồng, nghẽn pool và nghẽn dịch vụ phụ thuộc có thể tạo cùng một triệu chứng là request chậm, nhưng nằm ở những đoạn khác nhau của critical path. Nghẽn luồng cần phân biệt CPU execution, lock contention, blocking và scheduler delay; nghẽn pool cần đo worker/resource utilization, queue, pending acquire và wait duration; downstream bottleneck cần tách client acquire, network và remote service time. Thread dump cho snapshot, JFR cho CPU/lock/park/I/O events, pool metrics cho capacity và tracing cho thời gian từng hop. Hãy ghép các nguồn trong cùng cửa sổ incident, lấy nhiều snapshots, lần theo causal chain và thay đổi một yếu tố có mục tiêu. Tăng thread hoặc pool size chỉ phù hợp khi capacity phía sau còn đáp ứng được; nếu không, nó có thể khuếch đại tải, queueing và tail latency.
