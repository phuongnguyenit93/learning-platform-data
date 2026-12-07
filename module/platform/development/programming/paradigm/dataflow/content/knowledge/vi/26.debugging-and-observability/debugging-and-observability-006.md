# Phân biệt thiếu dữ liệu, nghẽn tài nguyên và bế tắc

Khi một dataflow không tạo ra kết quả như mong đợi, biểu hiện bên ngoài thường giống nhau: output đến chậm, số record giảm, một nhánh ngừng tiến triển hoặc toàn pipeline có vẻ đứng yên. Nhưng nguyên nhân có thể rất khác nhau. Record có thể chưa đến source, bị filter/reject, nằm trong queue, bị drop, bị trễ watermark, đang chờ một dependency, bị nghẽn CPU/I/O, hoặc các worker đang chờ lẫn nhau trong một deadlock.

Chọn sai nhóm nguyên nhân sẽ dẫn đến cách xử lý sai. Tăng số worker không sửa được deadlock do lock ordering; tăng queue capacity không khắc phục được source không phát record; retry không giải quyết được consumer bị starvation; còn restart pipeline có thể làm mất bằng chứng cần thiết để tìm nguyên nhân.

Bài này thuộc chương **Gỡ lỗi và quan sát** của module `DATAFLOW_PROGRAMMING`, tập trung vào ba nhóm vấn đề: **thiếu dữ liệu**, **nghẽn tài nguyên** và **bế tắc**. Ta sẽ dùng các tín hiệu về throughput, queue lag, watermark, utilization, thread state, trace và data lineage để phân biệt chúng, sau đó áp dụng quy trình chẩn đoán từ source tới sink.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt record không được tạo ra, bị loại bỏ, bị trễ và đang bị giữ trong queue.
2. Dùng input/output rate, queue depth, lag, watermark và trace để khoanh vùng stage gây thiếu dữ liệu.
3. Nhận diện resource bottleneck ở CPU, memory/GC, thread pool, network, disk và downstream dependency.
4. Phân biệt backpressure có chủ đích với queue buildup, starvation và deadlock.
5. Nhận diện deadlock, livelock và thread starvation từ thread dump và tiến triển của graph.
6. Thiết kế correlation ID, counters, traces và health indicators để truy vết record.
7. Thực hiện triage có thứ tự, thu thập bằng chứng trước khi thay đổi hệ thống.
8. Chọn biện pháp khắc phục phù hợp và xác minh pipeline đã phục hồi.

## 1. Ba nhóm triệu chứng cần phân biệt

Một pipeline ví dụ:

```mermaid
flowchart LR
    S["Source"] --> V["Validate"]
    V --> F["Filter"]
    F --> Q["Queue"]
    Q --> T["Transform"]
    T --> J["Join / enrich"]
    J --> K["Sink"]
```

Nếu sink nhận ít record hơn source, có ít nhất ba giả thuyết lớn:

| Nhóm | Điều đang xảy ra | Dấu hiệu điển hình |
| --- | --- | --- |
| **Thiếu dữ liệu** | Record chưa được phát, bị loại, drop, không match hoặc chưa tới thời điểm emit | Input/output count lệch, rejection/drop tăng, watermark chưa tiến hoặc source lag tăng. |
| **Nghẽn tài nguyên** | Work có tồn tại nhưng xử lý chậm vì CPU, memory, thread, I/O hoặc dependency không đủ capacity | Queue depth/lag tăng, latency tăng, utilization hoặc wait time cao. |
| **Bế tắc** | Một phần graph không thể tiến triển vì các tác vụ chờ điều kiện do chính graph giữ lại | Queue không đổi, worker ở trạng thái WAITING/BLOCKED, không có progress dù tài nguyên có thể còn rảnh. |

Ba nhóm có thể xuất hiện đồng thời. Ví dụ, một deadlock ở sink làm queue tăng; queue đầy tạo backpressure tới source; source ngừng đọc khiến người vận hành tưởng dữ liệu bị mất. Cần xác định điểm đầu tiên mất tiến triển thay vì chỉ nhìn triệu chứng cuối pipeline.

### Định nghĩa vận hành

- **Thiếu dữ liệu (data gap):** một record được kỳ vọng không xuất hiện tại một boundary hoặc output theo contract. Cần xác định nó chưa đến, bị reject, bị drop, bị deduplicate, bị trễ hay đã mất thật.
- **Nghẽn tài nguyên (resource bottleneck):** tốc độ xử lý bị giới hạn bởi một tài nguyên có capacity hữu hạn. Công việc vẫn tiến triển, nhưng chậm hơn tốc độ đến hoặc SLA.
- **Bế tắc (deadlock):** một tập tác vụ không thể tiếp tục vì mỗi tác vụ đang chờ một điều kiện mà tác vụ khác trong cùng tập không thể tạo ra.
- **Starvation:** một tác vụ liên tục không được cấp CPU, worker, lock hoặc quota cần thiết dù hệ thống vẫn có tiến triển ở nơi khác.
- **Livelock:** các tác vụ vẫn hoạt động và thay đổi trạng thái nhưng không tạo được tiến triển hữu ích, ví dụ retry đồng loạt hoặc hai nhánh liên tục nhường tài nguyên cho nhau.

## 2. Xác định dữ liệu biến mất ở boundary nào

Không bắt đầu bằng câu hỏi “vì sao sink thiếu record?”. Hãy chia graph thành các boundary có thể đo được và tìm boundary đầu tiên mà số lượng/identity record không còn khớp.

### Đếm record theo từng stage

Với mỗi stage, ghi nhận tối thiểu:

- `records_in_total`: số record vào stage.
- `records_out_total`: số record ra stage.
- `records_rejected_total`: record bị từ chối do validation/business rule.
- `records_dropped_total`: record bị drop do overflow, timeout hoặc policy.
- `records_failed_total`: record gặp processing error.
- `records_late_total`: record đến muộn theo event-time policy.
- `records_deduplicated_total`: record bị loại do idempotency/deduplication.

Các counter cần cùng một định nghĩa và cùng phạm vi thời gian. Nếu một operator fan-out một input thành nhiều output hoặc aggregate nhiều input thành một output, không thể yêu cầu `records_in == records_out`; phải so sánh theo transformation contract.

```mermaid
flowchart TD
    A["Source: 10,000 events"] --> B["Validate: 9,980 accepted"]
    B --> C["Filter: 7,500 forwarded"]
    C --> D["Transform: 7,500 outputs"]
    D --> E["Sink: 7,490 committed"]
    B -.-> R["20 rejected"]
    C -.-> X["2,480 filtered by rule"]
    E -.-> F["10 failed / pending"]
```

Trong ví dụ, chênh lệch có thể giải thích được nếu rejection, filter và sink failure đều được đếm đúng. Nếu sink chỉ có 7.490 record nhưng không có counter giải thích 10 record còn lại, đó là một data gap cần điều tra.

### Dùng event ID để truy vết record cụ thể

Counter phát hiện chênh lệch tổng thể nhưng không xác định record nào biến mất. Mỗi event quan trọng nên có `eventId` ổn định xuyên suốt graph. Log/trace tại boundary ghi event ID cùng stage, outcome và correlation ID.

```text
eventId=evt-8f2a stage=source outcome=emitted
eventId=evt-8f2a stage=validate outcome=accepted
eventId=evt-8f2a stage=transform outcome=completed
eventId=evt-8f2a stage=sink outcome=committed
```

Nếu một event có nhiều nhánh, thêm `branch` hoặc `consumer` để phân biệt. Không dùng event ID làm metric label vì cardinality sẽ tăng theo từng record; ID phù hợp với log/trace.

### Phân biệt chưa đến, bị loại và bị trễ

| Trường hợp | Cách kiểm tra | Cách diễn giải |
| --- | --- | --- |
| Source chưa đọc record | Offset/sequence, source lag, ingestion log | Record chưa vào graph; kiểm tra upstream, partition assignment và source polling. |
| Validation reject | Rejection counter và error reason theo schema/field | Record đã tới boundary nhưng không được chấp nhận. |
| Filter loại có chủ đích | Predicate decision/reason và filter count | Không phải mất dữ liệu nếu rule đúng contract. |
| Deduplication bỏ bản lặp | Event ID/key và dedup state | Cần xác minh duplicate thực sự hay key collision. |
| Queue đang giữ record | Queue depth, oldest age và consumer progress | Record chưa mất; đang chờ xử lý. |
| Late event | Event timestamp, watermark và late counter | Record đến sau thời điểm window đã emit hoặc bị policy loại. |
| Sink chưa commit | In-flight write, transaction state, ack/offset | Record có thể đã xử lý nhưng chưa được xác nhận bền vững. |
| Sink commit nhưng query không thấy | Commit log, read replica lag, query filter/cache | Kiểm tra consistency và cách đọc kết quả. |

Một record chỉ nên được gọi là “mất” sau khi đã loại trừ các trạng thái pending, filtered, rejected, deduplicated, late và committed-but-not-visible.

### Đối chiếu theo key/partition/sequence

Tổng count có thể bằng nhau dù một số key bị thiếu và key khác bị duplicate. Với stream có ordering hoặc partition, kiểm tra gap theo key/partition/sequence:

```text
partition=3 key=account-42 sequence=101
partition=3 key=account-42 sequence=102
partition=3 key=account-42 sequence=104  # sequence 103 chưa thấy
```

Gap sequence là tín hiệu để điều tra, không phải bằng chứng mất record: event 103 có thể đang in-flight hoặc đến muộn. Chỉ kết luận sau khi xét watermark/offset và delivery guarantee.

### Event time và watermark

Trong xử lý window, output có thể chưa được emit dù record đã được nhận. Watermark ước lượng tiến triển của event time và giúp runtime quyết định khi nào window đủ điều kiện đóng.

```mermaid
sequenceDiagram
    participant S as Source
    participant W as Window operator
    participant K as Sink
    S->>W: event time 10:02
    S->>W: event time 10:01
    Note over W: Watermark vẫn ở 10:00
    W-->>K: Chưa emit window
    S->>W: watermark 10:05
    W->>K: Emit window đã đủ điều kiện
```

Nếu watermark không tiến triển, window có thể giữ state và output chậm. Kiểm tra source idle partition, out-of-order event, watermark strategy, allowed lateness và clock skew. Không nên tăng timeout của sink khi nguyên nhân là event-time watermark không tiến.

## 3. Dùng throughput và queue lag để tìm điểm nghẽn

Với mỗi stage, đo input rate `λ`, output/processing rate `μ`, queue depth `q` và tuổi của record cũ nhất. Đây là bộ tín hiệu cơ bản để phân biệt thiếu nguồn với consumer không theo kịp.

| Quan sát | Khả năng | Hướng kiểm tra tiếp |
| --- | --- | --- |
| Input rate thấp, queue rỗng, upstream cũng thấp | Source/upstream không phát dữ liệu | Source schedule, offset, partition, upstream health. |
| Input rate bình thường, output rate thấp, queue tăng | Stage đang nghẽn hoặc bị block | CPU, I/O, executor, dependency latency, lock wait. |
| Input và output rate đều thấp, queue rỗng | Không có demand hoặc graph chưa được kích hoạt | Subscription demand, source polling, graph lifecycle. |
| Output rate cao nhưng sink commit rate thấp | Sink/ack path bị nghẽn | Database/broker latency, transaction, connection pool. |
| Queue tăng rồi giảm theo burst | Tải đến không đều, consumer catch up được | Peak capacity, batch size và buffer budget. |
| Queue không đổi, worker không hoạt động | Có thể deadlock, paused state hoặc không có demand | Thread dump, subscription state, scheduler state. |

### Little's Law để ước lượng độ trễ

Trong hệ thống ổn định, Little's Law cho biết:

\[
L = \lambda W
\]

Trong đó `L` là số công việc trung bình đang ở trong hệ thống, `λ` là throughput trung bình và `W` là thời gian trung bình một công việc ở trong hệ thống. Ví dụ 200 event/giây với trung bình 1.000 event đang in-flight tương ứng khoảng 5 giây residence time, nếu hệ thống ổn định và đơn vị đo cùng phạm vi.

Nếu backlog tăng liên tục thì hệ thống chưa ở trạng thái ổn định; không dùng Little's Law như dự báo chính xác trong giai đoạn đó. Khi ấy, theo dõi tốc độ backlog tăng và tuổi event cũ nhất.

### Queue growth

Nếu arrival rate `λ` lớn hơn service rate `μ`, backlog tăng xấp xỉ:

\[
\frac{dq}{dt} = \lambda - \mu
\]

Với queue capacity `C` và backlog hiện tại `q₀`, thời gian đầy ước lượng khi tốc độ tương đối ổn định:

\[
t_{full} \approx \frac{C-q_0}{\lambda-\mu}, \quad \lambda > \mu
\]

Ví dụ source phát 800 record/giây, stage xử lý 500 record/giây và queue còn 60.000 slot: backlog tăng 300 record/giây, queue có thể đầy sau khoảng 200 giây nếu tốc độ không đổi. Đây là cảnh báo sớm để điều tiết hoặc tăng capacity đúng chỗ.

## 4. Nhận diện nghẽn tài nguyên

Resource bottleneck xuất hiện khi một tài nguyên giới hạn tốc độ của stage. Pipeline thường vẫn có progress: counter output tăng, nhưng chậm; queue/lag có xu hướng tăng nếu arrival rate vượt service rate.

### CPU-bound

Dấu hiệu:

- CPU utilization của process hoặc container duy trì cao.
- Runnable thread nhiều, CPU time tăng; queue của stage tăng.
- Latency tăng khi input rate tăng; giảm khi giảm concurrency hoặc workload.
- Profile cho thấy thời gian tập trung ở serialization, compression, regex, parsing, aggregation hoặc transformation.

Cách kiểm tra:

1. So sánh CPU process/container với CPU host và quota cgroup; container có thể bị throttling dù host còn CPU.
2. Đo CPU time theo stage/operator nếu runtime hỗ trợ.
3. Dùng profiler/sampling để tìm hot method và allocation pressure.
4. Kiểm tra parallelism có vượt số core/quota hữu ích hay không.
5. So sánh throughput khi thay đổi batch size hoặc concurrency trong môi trường kiểm thử.

Tăng worker không luôn tăng throughput. Khi CPU đã bão hòa, thêm worker có thể tăng context switching, contention và GC, khiến latency xấu hơn.

### Memory pressure và GC

Dấu hiệu:

- Heap occupancy cao hoặc liên tục tăng sau mỗi chu kỳ GC.
- GC pause dài, allocation rate cao, promotion/old-generation pressure tăng.
- Queue/buffer lớn, state/window/join cache tăng theo thời gian.
- Latency có spike trùng thời điểm GC; có thể xuất hiện `OutOfMemoryError`.

Kiểm tra nguồn giữ object:

- Queue không giới hạn hoặc buffer quá lớn.
- Window/state TTL không đúng hoặc state cleanup không chạy.
- Join chờ phía còn lại nhưng không có retention/timeout policy.
- Cache không eviction, collection static hoặc subscriber giữ reference lâu.
- Batch giữ toàn bộ payload thay vì stream từng phần.

Tăng heap chỉ trì hoãn vấn đề nếu object bị giữ không giới hạn. Trước tiên tìm object retention, queue growth và state lifetime; sau đó mới quyết định heap, buffer hay TTL cần điều chỉnh.

### Thread pool starvation

Dấu hiệu:

- Executor queue tăng nhưng worker đều bận hoặc blocked.
- Task mới không được chạy dù CPU utilization thấp.
- Worker đang chờ future/lock/I/O mà chính executor đó cần thực thi để hoàn tất.
- Latency tăng theo số task in-flight; một số task không bao giờ bắt đầu.

Ví dụ starvation: một fixed thread pool chỉ có một worker; task cha gọi `join()` trên child task được submit vào chính pool đó. Worker duy nhất bị block, child không có worker để chạy.

```java
ExecutorService pool = Executors.newFixedThreadPool(1);

CompletableFuture<Integer> parent = CompletableFuture.supplyAsync(() -> {
    CompletableFuture<Integer> child = CompletableFuture.supplyAsync(() -> 42, pool);
    return child.join(); // có thể chiếm worker chờ child
}, pool);
```

Parent giữ worker duy nhất trong lúc chờ; child nằm trong queue và không thể chạy. Tránh blocking wait trong executor cần để thực thi dependency; dùng `thenCompose`/`thenApply` để nối bất đồng bộ hoặc tách executor phù hợp.

### I/O và downstream dependency

Một stage có thể không tốn CPU nhưng vẫn chậm vì network, database, filesystem hoặc remote API.

| Tài nguyên | Tín hiệu | Kiểm tra |
| --- | --- | --- |
| Database | Query latency, lock wait, connection pool exhausted | Slow query, index, transaction duration, pool active/pending. |
| Network | RTT, retransmit, timeout, socket pending | Network metrics, DNS, TLS, connection reuse và service mesh. |
| Disk/object storage | I/O wait, queue depth, write latency | Device saturation, fsync, throughput và throttling. |
| HTTP dependency | Request latency, 429/5xx, in-flight count | Rate limit, retry storm, timeout và connection pool. |
| Broker | Consumer lag, fetch latency, partition skew | Partition assignment, broker health, fetch/commit rate. |

Nếu stage dùng blocking I/O trên worker pool dùng chung với CPU transformation, worker có thể bị giữ trong lúc chờ network. Tách workload hoặc dùng API non-blocking có thể cải thiện isolation; vẫn cần giới hạn concurrency để không tạo quá nhiều request cùng lúc.

### Lock contention

Dấu hiệu:

- Nhiều thread ở trạng thái `BLOCKED` trên cùng monitor.
- CPU không cao nhưng throughput thấp.
- Thread dump lặp lại cho thấy nhiều stack chờ cùng lock.
- Latency tăng khi số worker tăng, vì tranh chấp critical section.

Cách xử lý có thể gồm giảm phạm vi synchronized, partition state theo key, dùng cấu trúc concurrent phù hợp hoặc serialize thao tác state theo actor/partition. Không thay lock bằng concurrent collection một cách máy móc nếu invariant cần atomicity trên nhiều field.

### Phân biệt bottleneck và deadlock

Bottleneck thường vẫn có progress: một số task hoàn tất, counter/offset tiến lên, chỉ chậm hơn bình thường. Deadlock có một tập task không thể hoàn tất do vòng chờ. Nếu một stage có throughput rất thấp nhưng vẫn tăng đều, ưu tiên kiểm tra resource/queue trước; nếu progress bằng 0 trong thời gian dài và thread chờ tạo thành dependency cycle, điều tra deadlock.

## 5. Nhận diện deadlock, starvation và livelock

### Deadlock

Deadlock xảy ra khi các task tạo thành một vòng chờ: mỗi task giữ một resource hoặc điều kiện mà task khác cần, và không task nào có thể tiếp tục để giải phóng thứ đang giữ.

Bốn điều kiện kinh điển thường cùng xuất hiện:

1. **Mutual exclusion:** resource chỉ được một task dùng tại một thời điểm.
2. **Hold and wait:** task đang giữ resource này trong khi chờ resource khác.
3. **No preemption:** resource không thể bị thu hồi cưỡng bức an toàn.
4. **Circular wait:** có vòng phụ thuộc chờ giữa các task/resource.

```mermaid
flowchart LR
    A["Task A holds Lock 1"] -->|"waits for"| L2["Lock 2"]
    B["Task B holds Lock 2"] -->|"waits for"| L1["Lock 1"]
    L1 -. "held by" .-> A
    L2 -. "held by" .-> B
```

Ví dụ hai thread khóa hai monitor theo thứ tự ngược nhau:

```java
import java.util.concurrent.CountDownLatch;

public class LockOrderDeadlockDemo {
    private static final Object lockA = new Object();
    private static final Object lockB = new Object();
    private static final CountDownLatch bothInsideFirstLock = new CountDownLatch(2);

    private static void awaitBothThreads() {
        try {
            bothInsideFirstLock.await();
        } catch (InterruptedException error) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(error);
        }
    }

    public static void main(String[] args) {
        Thread first = new Thread(() -> {
            synchronized (lockA) {
                bothInsideFirstLock.countDown();
                awaitBothThreads();
                synchronized (lockB) {
                    System.out.println("first completed");
                }
            }
        }, "lock-order-first");

        Thread second = new Thread(() -> {
            synchronized (lockB) {
                bothInsideFirstLock.countDown();
                awaitBothThreads();
                synchronized (lockA) {
                    System.out.println("second completed");
                }
            }
        }, "lock-order-second");

        first.start();
        second.start();
    }
}
```

Latch bảo đảm cả hai thread đã giữ lock riêng trước khi thử lấy lock còn lại, nên demo tạo circular wait một cách lặp lại được. Chỉ chạy ví dụ trong process thử nghiệm riêng vì hai thread sẽ không tự kết thúc.

Cách phòng tránh:

- Quy định một thứ tự lock toàn cục và luôn lấy lock theo thứ tự đó.
- Giảm số lock cần giữ đồng thời; không gọi callback/I/O khi đang giữ lock.
- Dùng timeout/tryLock khi có thể xử lý trường hợp không lấy được lock, nhưng không coi timeout là cách sửa invariant sai.
- Ưu tiên ownership rõ theo partition/actor thay vì nhiều thread cùng sửa state dùng chung.
- Với resource nhiều cấp, thiết kế protocol acquire/release và cancellation rõ ràng.

### Deadlock trong graph và bounded queue

Deadlock không chỉ do `synchronized`. Một dataflow graph có thể deadlock khi các stage giữ item/resource trong khi chờ queue khác có capacity.

Ví dụ: stage A giữ slot trong queue A và chờ ghi sang queue B; stage B giữ slot trong queue B và chờ ghi sang queue A. Nếu cả hai queue đầy và không stage nào có thể consume để giải phóng slot, graph ngừng tiến triển.

```mermaid
flowchart LR
    QA["Queue A full"] --> A["Stage A waits for B"]
    A --> QB["Queue B full"]
    QB --> B["Stage B waits for A"]
    B --> QA
```

Trong graph có feedback loop, cần xác định initial token/capacity và thứ tự consume/produce. Backpressure protocol phải cho phép một stage giải phóng input trước khi chờ output nếu thiết kế yêu cầu; nếu giữ resource trong lúc chờ downstream, có thể tạo circular wait.

### Starvation

Starvation là một task không được cấp tài nguyên cần thiết trong thời gian dài, dù các task khác vẫn chạy. Nguyên nhân thường gặp:

- Một nhóm task liên tục chiếm worker/lock; task ít ưu tiên không có cơ hội chạy.
- Một partition nóng chiếm phần lớn capacity, partition khác bị đói.
- Executor queue FIFO chứa task chậm/blocked ở đầu, làm task nhẹ phía sau chờ lâu.
- Rate limiter/semaphore được chia sẻ không công bằng.

Dấu hiệu là tổng throughput vẫn có nhưng một partition/task không tiến triển. Theo dõi progress theo partition/key và thời gian chờ của task, không chỉ đo throughput toàn graph.

### Livelock

Livelock xảy ra khi task vẫn chạy và thay đổi trạng thái nhưng không đạt được kết quả. Ví dụ hai worker liên tục phát hiện conflict, rollback rồi retry cùng lúc; hoặc hai nhánh liên tục nhường tài nguyên và retry đồng bộ.

Dấu hiệu:

- CPU/attempt counter tăng nhưng commit/progress counter không tăng.
- Retry rate cao, cùng một key/event lặp đi lặp lại.
- Task không đứng yên như deadlock nhưng output hữu ích gần bằng 0.

Biện pháp gồm exponential backoff có jitter, retry budget, giới hạn attempt, phân vùng contention và phát hiện poison event. Retry vô hạn không phải recovery policy.

## 6. Metrics, logs và traces để phân biệt nguyên nhân

Không một metric đơn lẻ nào đủ kết luận. Kết hợp counters, gauges, histograms, structured logs và distributed traces để thấy cả lượng công việc, thời gian chờ lẫn trạng thái tiến triển.

### Metrics theo stage

| Metric | Loại | Dùng để trả lời |
| --- | --- | --- |
| `records_in_total{stage}` | Counter | Bao nhiêu record tới stage? |
| `records_out_total{stage}` | Counter | Bao nhiêu record rời stage? |
| `records_rejected_total{stage,reason}` | Counter | Bao nhiêu record bị từ chối và vì sao? |
| `records_dropped_total{stage,reason}` | Counter | Bao nhiêu record bị drop? |
| `stage_processing_seconds{stage}` | Histogram | Thời gian xử lý mỗi record/batch là bao nhiêu? |
| `stage_queue_depth{stage}` | Gauge | Có bao nhiêu record đang chờ? |
| `stage_oldest_item_age_seconds{stage}` | Gauge/Histogram | Record cũ nhất đã chờ bao lâu? |
| `stage_in_flight{stage}` | Gauge | Có bao nhiêu task đang xử lý/chờ? |
| `stage_utilization{stage}` | Gauge | Capacity worker/slot đang được dùng bao nhiêu? |
| `source_lag{source,partition}` | Gauge | Source còn cách head bao xa? |
| `watermark_lag_seconds{operator}` | Gauge | Event time đang chậm hơn processing time bao lâu? |

Counter nên tăng đơn điệu và reset theo process lifecycle; rate được tính trên cửa sổ thời gian. Gauge biểu diễn trạng thái hiện tại. Histogram cho biết phân phối latency; chỉ nhìn average có thể bỏ sót tail latency.

### Resource metrics

Theo dõi ít nhất:

- CPU utilization, throttled time và runnable thread count.
- Heap used/committed, allocation rate, GC pause và GC frequency.
- Executor active threads, queue size, completed task rate và rejected task count.
- Lock contention, blocked/waiting thread count và monitor wait time.
- Network RTT, socket errors, retransmit và connection pool pending.
- Disk I/O wait, queue depth, read/write latency và storage throttling.
- Database pool active/idle/pending, query latency và lock wait.

### Log có cấu trúc

Một log hữu ích nên có các trường ổn định:

```json
{
  "eventId": "evt-8f2a",
  "correlationId": "req-71c9",
  "stage": "inventory-enrich",
  "partition": 3,
  "sequence": 104,
  "outcome": "rejected",
  "reason": "missing-product-id",
  "schemaVersion": "order-v2"
}
```

Không ghi toàn bộ payload nếu có thông tin nhạy cảm. Ghi field cần thiết, error code, schema version và correlation ID; dùng redaction hoặc hash phù hợp cho dữ liệu cần đối chiếu.

### Distributed tracing

Trace biểu diễn một request/event đi qua các stage. Mỗi span nên ghi stage, operator, partition, outcome và dependency call; child span giúp phân biệt thời gian xử lý với thời gian chờ queue hoặc remote service.

```mermaid
flowchart LR
    A["source span"] --> B["validate span"]
    B --> C["queue wait span"]
    C --> D["transform span"]
    D --> E["database write span"]
```

Nếu trace bị đứt giữa hai stage, kiểm tra context propagation qua executor, message headers và async callback. Không phải mọi record đều cần trace đầy đủ; có thể sampling theo error, latency hoặc tỷ lệ nhỏ, nhưng cần giữ correlation ID để truy vết khi có sự cố.

### Metric cardinality

Không dùng `eventId`, `orderId`, `customerId`, raw URL hoặc exception message làm metric label. Chúng tạo cardinality lớn và làm metrics backend quá tải. Dùng label có tập giá trị hữu hạn như `stage`, `branch`, `outcome`, `error_type`, `partition_group`; ID chi tiết đặt trong log/trace.

## 7. Thread dump và chẩn đoán deadlock trong Java

Thread dump là ảnh chụp trạng thái thread tại một thời điểm. Lấy nhiều dump cách nhau vài giây giúp phân biệt task đang chậm nhưng có tiến triển với task bị kẹt ở cùng một stack.

### Trạng thái thread thường gặp

| State | Ý nghĩa thường gặp | Điều cần xem tiếp |
| --- | --- | --- |
| `RUNNABLE` | Đang chạy hoặc sẵn sàng chạy; trong Java có thể bao gồm thread đang chờ native I/O | CPU time, stack, syscall/native wait và profiling. |
| `BLOCKED` | Đang chờ monitor lock để vào synchronized block/method | Thread nào giữ lock, lock order và chuỗi lock dependency. |
| `WAITING` | Chờ vô thời hạn một điều kiện như `join`, `wait`, `park` | Ai sẽ signal/unpark/complete điều kiện đó? |
| `TIMED_WAITING` | Chờ có thời hạn như sleep, timed wait hoặc timed park | Timeout có thực sự dẫn tới progress/recovery không? |

Một thread `WAITING` không tự động là deadlock; worker bình thường có thể đang đợi queue hoặc future. Cần xác định dependency và kiểm tra liệu task có thể được scheduler khác hoàn tất hay không.

### Lấy thread dump

Trên JVM có thể dùng `jcmd <pid> Thread.print` hoặc `jstack <pid>` để lấy thread dump. Trong container, cần bảo đảm dùng đúng PID/namespace và có quyền attach. Lấy ít nhất hai hoặc ba dump cách nhau vài giây khi sự cố đang diễn ra; giữ timestamp và correlation với metrics/trace.

### Phát hiện monitor deadlock bằng ThreadMXBean

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

public class DeadlockProbe {
    public static void reportDeadlocks() {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        long[] ids = bean.findDeadlockedThreads();
        if (ids == null || ids.length == 0) {
            System.out.println("No monitor/synchronizer deadlock detected");
            return;
        }

        ThreadInfo[] infos = bean.getThreadInfo(ids, true, true);
        for (ThreadInfo info : infos) {
            System.err.println(info);
        }
    }
}
```

`findDeadlockedThreads()` phát hiện deadlock liên quan monitor và ownable synchronizers mà JVM có thể quan sát. Nó không phát hiện mọi dạng logical deadlock trong graph, queue protocol hoặc distributed dependency. Vì vậy kết quả `null` không chứng minh graph không bị bế tắc.

### Cách đọc thread dump

1. Tìm `Found one Java-level deadlock` hoặc output từ deadlock detector.
2. Xác định thread ID/name, stack trace và monitor/lock đang giữ/chờ.
3. Vẽ wait-for graph: task nào giữ resource, task nào chờ resource nào.
4. Kiểm tra nhiều dump: stack và lock owner có đứng yên không?
5. Ghép thread name với executor/stage/partition để xác định operator liên quan.
6. Kiểm tra worker cần thiết có đang bị block trong `join`, `get`, synchronous callback hoặc I/O không.

Thread name nên có prefix theo pool/stage, ví dụ `df-inventory-3`, `df-sink-1`, để map thread dump về graph nhanh hơn. Tránh tên thread chung chung như `pool-1-thread-4` khi có nhiều executor.

## 8. Instrument stage để xác định record đi đâu

Một stage nên ghi nhận outcome theo một tập trạng thái hữu hạn. Đừng chỉ tăng `processed` khi handler kết thúc; cần phân biệt accepted, filtered, rejected, failed và emitted để reconciliation có ý nghĩa.

### Ví dụ Java với LongAdder

```java
import java.util.concurrent.atomic.LongAdder;
import java.util.function.Predicate;

public class StageCounters<T> {
    private final LongAdder input = new LongAdder();
    private final LongAdder accepted = new LongAdder();
    private final LongAdder filtered = new LongAdder();
    private final LongAdder rejected = new LongAdder();
    private final LongAdder failed = new LongAdder();
    private final LongAdder output = new LongAdder();

    public boolean process(T item, Predicate<T> valid, Predicate<T> keep) {
        input.increment();
        try {
            if (!valid.test(item)) {
                rejected.increment();
                return false;
            }
            accepted.increment();
            if (!keep.test(item)) {
                filtered.increment();
                return false;
            }
            output.increment();
            return true;
        } catch (RuntimeException error) {
            failed.increment();
            throw error;
        }
    }

    public String snapshot() {
        return "input=" + input.sum()
                + ", accepted=" + accepted.sum()
                + ", filtered=" + filtered.sum()
                + ", rejected=" + rejected.sum()
                + ", failed=" + failed.sum()
                + ", output=" + output.sum();
    }
}
```

Đây là ví dụ instrumentation đơn giản. Trong hệ thống thực, metrics backend nên quản lý counter lifecycle và stage label; cần định nghĩa outcome sao cho không đếm hai lần khi retry hoặc callback được gọi lại. Với fan-out, output count có thể lớn hơn input; với aggregation, output count có thể nhỏ hơn input.

### Reconciliation theo event identity

Đối với pipeline yêu cầu không mất event, có thể đối chiếu tập event ID ở các boundary hoặc dùng sequence/offset range. Reconciliation thường chạy theo batch/window để tránh giữ toàn bộ ID trong memory. Khi mismatch, xuất danh sách ID thiếu/duplicate tới secure diagnostic store, không tạo metric label riêng cho từng ID.

Nếu delivery là at-least-once, một event có thể xuất hiện nhiều lần; kiểm tra chỉ theo count sẽ gây hiểu nhầm. Dùng event ID và idempotency key để phân biệt missing với duplicate.

## 9. Quy trình triage: từ triệu chứng tới nguyên nhân

Dùng quy trình sau khi dashboard báo output giảm, lag tăng hoặc pipeline không tiến triển.

### Bước 1: xác nhận phạm vi sự cố

- Sự cố ảnh hưởng toàn graph, một stage, một partition, một key hay một sink?
- Bắt đầu từ lúc nào? Có trùng deployment, config/schema change, traffic spike hoặc dependency incident không?
- Dữ liệu thiếu là một khoảng thời gian, một loại event hay một nhóm key?
- Có ảnh hưởng correctness/data loss hay chỉ latency/SLA?

### Bước 2: kiểm tra source và đầu vào

- Source có phát/đọc record không? Offset, sequence, partition assignment và source lag thay đổi thế nào?
- Producer upstream có lỗi, throttling hoặc authentication failure không?
- Có event bị giữ do poll interval, watermark, source idle detection hoặc connector pause không?

### Bước 3: tìm boundary đầu tiên có mismatch

- So sánh input/output/reject/drop/fail counters theo stage.
- Truy event ID/sequence qua logs/traces.
- Xác minh filter/dedup/window semantics trước khi kết luận mất dữ liệu.
- Nếu output chưa commit, kiểm tra in-flight transaction và acknowledgement.

### Bước 4: xác định có backlog hay không

- Queue depth và oldest item age có tăng không?
- Input rate có lớn hơn service rate không?
- Consumer có demand không; subscriber có bị cancel/paused không?
- Backpressure có truyền ngược về source như thiết kế không?

### Bước 5: kiểm tra tài nguyên

- CPU có saturated/throttled không?
- Heap/GC có spike; queue/state có tăng không?
- Executor worker active, queue và rejected task ra sao?
- Có nhiều BLOCKED/WAITING thread, connection pool pending hoặc I/O wait không?
- Dependency latency/timeout/429/5xx có tăng không?

### Bước 6: xác định deadlock hay starvation

- Progress counter có đứng yên hoàn toàn hay vẫn tăng chậm?
- Nhiều thread dump có cùng stack/lock wait không?
- Có vòng wait-for giữa lock, queue, future hoặc bounded buffer không?
- Có task bị đói worker/partition trong khi task khác vẫn chạy không?

### Bước 7: khắc phục có kiểm soát

- Điều tiết source hoặc giảm admission khi queue sắp đầy.
- Khôi phục dependency, tăng capacity đúng tài nguyên hoặc giảm chi phí stage.
- Sửa lock order, blocking wait hoặc queue cycle; không chỉ restart để che triệu chứng.
- Quarantine poison record hoặc bật DLQ theo policy thay vì retry vô hạn.
- Ghi lại offset/checkpoint trước khi replay; xác minh idempotency để tránh side effect trùng.

### Bước 8: xác minh recovery

- Queue/lag giảm và oldest age trở lại bình thường.
- Input/output rate cân bằng theo transformation contract.
- Không còn reject/drop bất thường hoặc deadlock signature.
- Record bị ảnh hưởng đã được replay/reconcile và sink commit đúng.
- Theo dõi đủ lâu để chắc rằng backlog không tăng trở lại.

## 10. Dashboard và cảnh báo có ích

Dashboard nên phản ánh graph theo chiều source → stage → sink và hiển thị cả throughput lẫn progress. Một dashboard chỉ có CPU/Memory tổng không đủ để phát hiện data gap hoặc deadlock.

### Bố cục dashboard

1. **Graph overview:** input/output rate, end-to-end latency, error/drop rate và health state.
2. **Stage detail:** per-stage throughput, processing latency p50/p95/p99, queue depth, oldest age và in-flight count.
3. **Source/sink:** source lag/offset, sink commit rate, retry, transaction failure và connector health.
4. **Resources:** CPU/throttling, heap/GC, executor saturation, thread states, network, disk và connection pool.
5. **Event-time:** watermark lag, late event count, window state size và idle partition.
6. **Trace/log links:** điều hướng từ stage/partition/error đến trace và event identity.

### Alert theo triệu chứng

| Alert | Điều kiện gợi ý | Ý nghĩa cần điều tra |
| --- | --- | --- |
| Input/output gap | Output thấp hơn expected ratio trong nhiều cửa sổ | Filter/reject/drop, stage failure hoặc sink commit lag. |
| Queue age high | Oldest item age vượt SLA | Consumer chậm hoặc dependency không phản hồi. |
| Source lag rising | Lag tăng liên tục qua nhiều cửa sổ | Graph không theo kịp source hoặc source partition mất consumer. |
| No progress | In/out counters không tăng trong khi source đang có dữ liệu | Deadlock, paused/cancelled subscription hoặc worker starvation. |
| GC pressure | Pause time/heap occupancy vượt ngưỡng kéo dài | Allocation/retention hoặc queue/state tăng. |
| Executor saturation | Queue/rejected tasks tăng và active worker chạm giới hạn | Pool quá nhỏ, blocking task hoặc task deadlock. |
| Late event spike | Late/drop counter tăng đột biến | Watermark strategy, clock skew hoặc upstream disorder. |

Dùng alert duration và nhiều tín hiệu kết hợp để giảm false positive. Ví dụ `CPU > 90%` đơn lẻ không chứng minh có sự cố nếu throughput/latency vẫn đạt SLA; ngược lại CPU thấp không có nghĩa pipeline khỏe nếu tất cả worker đang deadlock.

### SLO cho dataflow

SLO nên gắn với hành vi người dùng hoặc hợp đồng dữ liệu:

- Tỷ lệ event hợp lệ được commit trong deadline.
- End-to-end event latency theo percentile.
- Tỷ lệ record bị reject/drop theo reason được cho phép.
- Độ trễ source lag hoặc event-time watermark.
- Thời gian phục hồi sau dependency outage.

Không định nghĩa SLO chỉ bằng “process còn sống”. Một graph có thể health check thành công nhưng không xử lý được event nào.

## 11. Ví dụ tình huống và cách suy luận

### Tình huống A: Sink thiếu record nhưng queue rỗng

Quan sát:

- Source rate bình thường.
- `validate.records_rejected_total` tăng.
- Filter rate tăng mạnh sau một config change.
- Queue depth và stage latency bình thường.

Suy luận: record đã vào graph nhưng bị validation/filter loại trước queue. So sánh rule/schema version mới với payload fixture; truy event ID để xác nhận. Không tăng worker vì không có backlog cần xử lý.

### Tình huống B: Queue tăng, CPU thấp, database pool pending

Quan sát:

- Transform input rate lớn hơn output rate.
- Queue age tăng liên tục.
- CPU thấp, GC bình thường.
- Database connection pool pending tăng và query latency cao.

Suy luận: bottleneck nằm ở I/O/database, không phải CPU. Kiểm tra slow query, transaction/lock, pool capacity và downstream health. Tăng thread pool có thể làm nhiều query đồng thời hơn và khiến database quá tải; chỉ tăng concurrency sau khi xác nhận database còn capacity.

### Tình huống C: Queue đứng yên, worker WAITING và không có progress

Quan sát:

- Source có dữ liệu và queue không rỗng.
- Output counter không tăng.
- Executor worker đều WAITING trong `CompletableFuture.join()`.
- Child tasks nằm trong queue của chính executor đó.

Suy luận: thread starvation do worker chờ child task cùng pool. Chuyển chain sang composition bất đồng bộ (`thenCompose`) hoặc thiết kế executor/task ownership phù hợp. Chỉ tăng pool size có thể che triệu chứng nhưng không sửa mô hình blocking; nếu có task lồng sâu, pool vẫn có thể cạn.

### Tình huống D: Thread dump báo circular lock wait

Quan sát:

- Hai worker BLOCKED trên hai monitor khác nhau.
- Dump chỉ rõ thread A giữ lock X chờ Y; thread B giữ Y chờ X.
- Progress counter không tăng.

Suy luận: deadlock thực sự. Dừng/khôi phục theo runbook để giải phóng service, giữ dump/log làm bằng chứng, sau đó sửa lock ordering và bổ sung test concurrency. Restart chỉ khôi phục tạm thời; nếu code path không đổi, deadlock có thể lặp lại.

## 12. Backpressure: tín hiệu bảo vệ hay triệu chứng nghẽn?

Backpressure là cơ chế điều tiết producer khi consumer không theo kịp. Nó có thể là hành vi đúng và có chủ đích, không phải lỗi tự thân. Tuy nhiên, backpressure kéo dài có thể là tín hiệu một downstream stage bị nghẽn hoặc một queue gần đầy.

### Backpressure hoạt động đúng

- Consumer giảm demand khi buffer/in-flight đạt giới hạn.
- Producer giảm tốc hoặc tạm dừng phát theo protocol.
- Queue không tăng vượt capacity đã cấu hình.
- Latency có thể tăng nhưng memory ổn định và hệ thống vẫn có progress.
- Khi consumer phục hồi, demand tăng và backlog giảm.

### Backpressure do bottleneck

- Một stage liên tục xử lý chậm hơn arrival rate.
- Queue age và source lag tăng.
- Downstream dependency latency hoặc resource saturation có tín hiệu tương ứng.
- Throughput có thể vẫn dương nhưng thấp hơn tải đến.

### Backpressure do deadlock

- Demand bằng zero hoặc queue đầy và không có consumer giải phóng slot.
- Worker giữ input/resource trong khi chờ output capacity.
- Progress counter đứng yên và wait-for graph tạo vòng phụ thuộc.
- Tăng capacity chỉ có thể trì hoãn deadlock nếu circular wait vẫn tồn tại.

| Quan sát | Backpressure bình thường | Bottleneck | Deadlock |
| --- | --- | --- | --- |
| Queue | Bounded, dao động theo tải | Tăng kéo dài hoặc sát capacity | Thường đầy/đứng yên ở capacity |
| Progress | Vẫn có | Chậm nhưng có | Không có trong tập task bị kẹt |
| Resource | Có capacity dự phòng hoặc consumer đang điều tiết | Một resource/dependency bão hòa | Có thể CPU thấp; task chờ điều kiện vòng |
| Phục hồi khi tải giảm | Thường nhanh | Khi resource/dependency được giải phóng | Không tự phục hồi nếu cycle vẫn tồn tại |

### Cần quan sát demand và cancellation

Với Reactive Streams/Flow, theo dõi số item requested, emitted và outstanding demand theo subscriber. Demand không tăng có thể do subscriber đang xử lý chậm, bị pause/cancel hoặc callback bị block. Không suy luận deadlock chỉ từ `request(0)`/demand bằng zero; cần xem lifecycle và progress của subscriber.

## 13. Checkpoint, replay và đối chiếu sau sự cố

Sau khi sửa lỗi, cần biết record nào đã được xử lý và record nào phải replay. Checkpoint/offset chỉ có ý nghĩa khi hiểu rõ consistency boundary giữa source state, operator state và sink commit.

### Các câu hỏi khi phục hồi

- Source offset/checkpoint cuối cùng đã commit là gì?
- Operator state/window/join state có được snapshot nhất quán với source offset không?
- Sink đã commit record nhưng source offset chưa commit chưa?
- Có thể replay event nào và từ partition/sequence nào?
- Sink có idempotent theo event ID hoặc business key không?
- Có thể chạy replay song song với traffic mới mà vẫn giữ ordering không?

Nếu sink commit trước source checkpoint, crash có thể khiến event được replay và tạo duplicate; sink idempotency giúp tránh side effect trùng. Nếu source offset commit trước sink commit, crash có thể làm mất event. Cần dùng connector/runtime transaction hoặc outbox/inbox pattern phù hợp để định nghĩa consistency.

### Reconciliation sau recovery

1. Chụp lại offset/checkpoint và phạm vi thời gian bị ảnh hưởng.
2. Xác định record đã commit, pending, rejected, dropped và duplicate.
3. Replay đúng partition/sequence range; không replay mù toàn bộ topic nếu không cần.
4. Theo dõi sink idempotency, duplicate counter và output count.
5. Đối chiếu business total/key-level sequence trước khi đóng incident.

### Không xóa bằng chứng quá sớm

Trước khi restart, scale, clear queue hoặc reset offset, lưu thread dump, queue/lag metrics, error logs, trace IDs và checkpoint/offset. Những thao tác này có thể làm mất trạng thái cần thiết để xác định root cause hoặc gây mất dữ liệu.

## 14. Những sai lầm khi chẩn đoán

| Sai lầm | Vì sao sai | Cách làm tốt hơn |
| --- | --- | --- |
| Kết luận mất dữ liệu chỉ từ sink count | Có thể filter, reject, deduplicate, late hoặc pending | Truy boundary đầu tiên và outcome counters. |
| Chỉ nhìn CPU utilization | I/O wait, lock wait, queue và deadlock có thể xảy ra khi CPU thấp | Kết hợp resource, queue, progress và thread state. |
| Tăng worker ngay khi lag tăng | Có thể tăng contention hoặc làm downstream quá tải | Tìm stage/resource giới hạn trước khi scale. |
| Tăng queue capacity vô hạn | Chỉ trì hoãn overload và tăng memory pressure | Bounded buffer, admission control và policy overflow. |
| Restart trước khi thu bằng chứng | Thread/queue/offset state có thể biến mất | Chụp dump, metrics, logs, traces và checkpoint trước. |
| Gọi mọi WAITING thread là deadlock | Worker bình thường có thể đang chờ input hoặc completion | Vẽ wait-for graph và kiểm tra progress nhiều thời điểm. |
| Retry không giới hạn | Có thể tạo livelock/retry storm và duplicate effect | Retry budget, backoff+jitter, idempotency và DLQ. |
| Chỉ đo average latency | Tail latency và partition nóng bị che khuất | Histogram p50/p95/p99 và metrics theo partition group. |
| Dùng event ID làm metric label | Cardinality bùng nổ | ID ở log/trace; label hữu hạn ở metrics. |
| Xóa queue/reset offset để “làm sạch” | Có thể biến backlog thành data loss | Reconcile, snapshot và replay theo phạm vi có kiểm soát. |

## 15. Checklist vận hành khi pipeline bất thường

**Xác định dữ liệu**

- [ ] Xác định event ID, key, partition, sequence và khoảng thời gian bị ảnh hưởng.
- [ ] Kiểm tra source offset/lag và upstream emission.
- [ ] Đối chiếu input/output/reject/filter/drop/fail/dedup/late theo từng stage.
- [ ] Kiểm tra queue depth, oldest item age, in-flight và sink commit.
- [ ] Xác minh event-time watermark và allowed lateness nếu có window.

**Xác định tài nguyên**

- [ ] Kiểm tra CPU quota/throttling, runnable threads và stage processing latency.
- [ ] Kiểm tra heap, allocation, GC pause, queue/state retention và OOM signal.
- [ ] Kiểm tra executor active/queue/rejected tasks và blocking waits.
- [ ] Kiểm tra lock contention, database/network/disk và connection pool.
- [ ] So sánh arrival rate với service rate để xác định backlog growth.

**Xác định bế tắc**

- [ ] Xác minh progress counter có đứng yên hay vẫn tăng chậm.
- [ ] Lấy nhiều thread dump và tìm lock owner/waiter.
- [ ] Kiểm tra `join/get`, synchronous callback, bounded queue và circular wait.
- [ ] Phân biệt deadlock với starvation, paused/cancelled subscriber và livelock.

**Phục hồi và xác minh**

- [ ] Thu thập log/trace/thread dump/metrics/checkpoint trước thay đổi phá hủy trạng thái.
- [ ] Chọn biện pháp đúng bottleneck; điều tiết admission nếu queue gần đầy.
- [ ] Replay có giới hạn và idempotency; không commit offset quá sớm.
- [ ] Xác minh queue/lag giảm, throughput cân bằng và output reconciliation đạt.
- [ ] Ghi root cause, trigger, phạm vi ảnh hưởng và biện pháp ngăn tái diễn.

## 16. Bài tập tự kiểm tra

**Câu 1.** Source rate bình thường, queue rỗng, nhưng sink count thấp và reject counter tăng. Nên kiểm tra điều gì trước?

**Đáp án:** Validation/schema/business rules ở boundary đầu tiên; truy event ID và reason reject. Không cần tăng worker khi không có backlog.

**Câu 2.** Queue tăng đều, input rate cao hơn output rate và database pool pending tăng. Nhóm nguyên nhân nào có khả năng nhất?

**Đáp án:** Nghẽn tài nguyên ở database/I/O hoặc connection pool; kiểm tra query latency, lock, pool và dependency capacity.

**Câu 3.** CPU thấp, queue không đổi, worker chờ nhau qua hai lock. Đây có thể là gì?

**Đáp án:** Deadlock; dựng wait-for graph từ thread dump để xác định circular wait.

**Câu 4.** Vì sao không thể kết luận record mất chỉ từ việc sink chưa nhìn thấy nó?

**Đáp án:** Record có thể còn trong queue/in-flight, bị late theo watermark, đang chờ commit, bị filter/reject hoặc sink read replica chưa cập nhật.

**Câu 5.** `λ = 900 records/s`, `μ = 600 records/s`, backlog tăng khoảng bao nhiêu mỗi giây?

**Đáp án:** Khoảng 300 records/s nếu tốc độ tương đối ổn định.

**Câu 6.** Little's Law `L = λW` giúp ước lượng điều gì?

**Đáp án:** Số công việc trung bình trong hệ thống bằng throughput trung bình nhân với thời gian residence trung bình, trong trạng thái ổn định.

**Câu 7.** Một thread ở trạng thái WAITING có chứng minh deadlock không?

**Đáp án:** Không. Nó có thể chờ queue/future bình thường; cần xác định dependency và kiểm tra progress/wait-for cycle.

**Câu 8.** Hai task retry conflict liên tục, CPU và attempt counter tăng nhưng commit không tăng. Đây là hiện tượng gì?

**Đáp án:** Có thể là livelock hoặc retry storm; dùng backoff có jitter, retry budget và giảm contention.

**Câu 9.** Vì sao tăng thread pool có thể làm pipeline chậm hơn?

**Đáp án:** CPU/context switching, lock contention, downstream overload và số request in-flight có thể tăng; cần tìm bottleneck trước khi scale.

**Câu 10.** Trước khi restart một pipeline đang deadlock, nên lưu những bằng chứng nào?

**Đáp án:** Thread dump nhiều thời điểm, queue/lag metrics, logs/traces, event IDs, source offset/checkpoint và trạng thái sink commit.

## Ghi nhớ

- **Thiếu dữ liệu** cần được truy tới boundary đầu tiên: chưa đến, rejected, filtered, dropped, deduplicated, late, pending hay committed.
- **Nghẽn tài nguyên** thường vẫn có progress nhưng queue/lag/latency tăng; xác định CPU, memory/GC, executor, lock, network, disk hoặc dependency đang giới hạn throughput.
- **Deadlock** là vòng chờ không thể tự tiến triển; dùng thread dump và wait-for graph để tìm lock/queue/future dependency cycle.
- **Starvation** là một task không được cấp tài nguyên dù hệ thống vẫn chạy; **livelock** là hoạt động liên tục nhưng không có progress hữu ích.
- Đo input/output/reject/drop/fail, queue depth/age, source lag, watermark, in-flight và sink commit theo stage/partition.
- Kết hợp metrics với event ID trong logs và distributed traces; tránh cardinality cao trong metric labels.
- Backpressure có thể là cơ chế bảo vệ đúng; phân biệt nó với bottleneck kéo dài và deadlock bằng progress, queue và wait state.
- Trước khi restart/clear queue/reset offset, thu bằng chứng; phục hồi bằng replay có kiểm soát và idempotency.
- Xác minh recovery bằng throughput, queue/lag, output reconciliation và business invariants, không chỉ process health.

Khi pipeline có dấu hiệu bất thường, hãy xác định **record dừng ở boundary nào, stage nào không theo kịp và task nào đang chờ điều kiện gì**. Ba câu hỏi này tách được data gap, resource bottleneck và deadlock, giúp chọn biện pháp khắc phục có căn cứ và xác minh dữ liệu đã được phục hồi.
