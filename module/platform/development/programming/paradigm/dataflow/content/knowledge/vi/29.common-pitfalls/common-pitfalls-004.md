# Cho rằng đồ thị có thể song song thì luôn chạy nhanh hơn

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt khả năng chạy song song của graph với speedup thực tế.
- Giải thích work, critical path, parallelism và giới hạn tài nguyên.
- Áp dụng định luật Amdahl và Gustafson để hiểu giới hạn tăng tốc.
- Nhận diện scheduling, task creation, synchronization và merge overhead.
- Chọn task granularity và mức concurrency phù hợp.
- Phân tích contention, lock, queue, false sharing và memory bandwidth.
- Phân biệt CPU-bound với I/O-bound workload.
- Nhận diện oversubscription, thread starvation và giới hạn connection pool.
- Hiểu tác động của partition skew, data movement và backpressure.
- Đánh giá throughput, latency, tail latency, speedup và efficiency.
- Dùng CompletableFuture/ForkJoinPool đúng cách và benchmark có kiểm soát.

Trong **Dataflow Programming**, graph cho biết những phép tính nào độc lập về dữ liệu và có thể sẵn sàng cùng lúc. Nhưng khả năng sẵn sàng không có nghĩa là runtime có đủ CPU, memory, network, connection hoặc worker để chạy tất cả đồng thời. Ngay cả khi có đủ tài nguyên, chi phí tạo task, lập lịch, đồng bộ, truyền dữ liệu và ghép kết quả vẫn có thể lớn hơn phần thời gian tiết kiệm được.

Một graph có nhiều nhánh song song chỉ cho biết có cơ hội khai thác concurrency. Hiệu năng cuối cùng còn phụ thuộc vào tổng lượng công việc, đường phụ thuộc dài nhất, kích thước task, tài nguyên thực tế và cách runtime lập lịch.

Vì vậy, câu hỏi đúng không phải là “graph có thể chạy song song không?” mà là “với workload và giới hạn tài nguyên này, phần công việc nào có thể chồng lấp, overhead là bao nhiêu và critical path có giảm không?”.

## 1. Khả năng song song và tốc độ thực tế

Xét graph có hai nhánh độc lập rồi ghép kết quả:

```mermaid
flowchart TD
    INPUT["Input"] --> A["Task A"]
    INPUT --> B["Task B"]
    A --> JOIN["Combine"]
    B --> JOIN
    JOIN --> OUTPUT["Output"]
```

Task A và B không phụ thuộc output của nhau. Nếu chạy tuần tự, thời gian gần bằng thời gian A cộng B. Nếu chạy đồng thời, thời gian lý tưởng gần bằng task lâu hơn cộng chi phí combine.

Nhưng runtime có thể:

- Chỉ có một worker khả dụng.
- Đang chạy các task khác.
- Phải chờ connection hoặc lock.
- Phải copy/serialize input cho từng nhánh.
- Bị giới hạn bởi memory bandwidth hoặc I/O.
- Tốn thời gian tạo, dispatch và ghép task.

### 1.1. Parallelism là cơ hội, không phải cam kết

Một node có thể ready nhưng vẫn chờ scheduler hoặc resource. Hai node không có data dependency vẫn có thể tranh cùng một lock, connection pool, rate limit hoặc buffer.

### 1.2. Concurrency khác parallel execution

- **Concurrency:** nhiều công việc có tiến độ chồng lấp; một công việc có thể chờ I/O trong khi công việc khác chạy.
- **Parallel execution:** nhiều công việc thực sự chạy cùng thời điểm trên nhiều execution resource/core.

Một event loop có thể xử lý nhiều request concurrent trên một thread mà không thực hiện nhiều CPU instruction song song. Ngược lại, một parallel compute pool có thể chạy nhiều task CPU-bound trên nhiều core.

### 1.3. Thời gian graph không chỉ là tổng thời gian các node

Với các node độc lập, runtime có thể chồng lấp thời gian. Với các node có dependency, node sau phải đợi input. Đường phụ thuộc dài nhất quyết định giới hạn dưới của thời gian thực thi, ngay cả khi có rất nhiều worker.

## 2. Work, critical path và giới hạn lý tưởng

Hai khái niệm giúp phân tích graph:

- **Work (W):** tổng lượng công việc của tất cả node, giả sử chạy tuần tự.
- **Critical path (D):** tổng thời gian/chi phí trên đường dependency dài nhất trong graph.

Với p worker đồng nhất, một cận dưới đơn giản cho thời gian thực thi là:

\[
T_p \geq \max\left(\frac{W}{p}, D\right)
\]

Đây là cận lý tưởng bỏ qua nhiều overhead và giới hạn tài nguyên khác. Thời gian thực tế còn có scheduling, synchronization, data movement, contention và idle time.

### 2.1. Ví dụ có critical path dài

```mermaid
flowchart LR
    A["A: 8 ms"] --> C["C: 20 ms"]
    B["B: 7 ms"] --> C
    C --> D["D: 10 ms"]
```

A và B có thể chạy đồng thời. C phải đợi cả hai. D phải đợi C. Thời gian lý tưởng xấp xỉ 8 + 20 + 10 = 38 ms, không phải tổng 45 ms của mọi node và cũng không phải 20 ms chỉ vì có nhiều worker.

### 2.2. Thêm worker không rút ngắn dependency

Nếu graph có chuỗi A → B → C → D, mỗi node cần output node trước, tăng số worker không rút ngắn critical path. Muốn cải thiện phải tối ưu node trên critical path, giảm I/O/latency của nó hoặc thay đổi thuật toán/dependency.

### 2.3. Graph rộng nhưng node nhỏ

Một graph có hàng nghìn node độc lập có thể tạo nhiều task nhỏ. Nếu mỗi task chỉ làm vài microsecond nhưng scheduling/queue overhead cũng vài microsecond, parallel execution có thể chậm hơn chạy tuần tự hoặc xử lý theo batch.

### 2.4. Graph rộng nhưng dữ liệu bị skew

Nếu phần lớn partition nhỏ và một partition rất lớn, các worker khác hoàn tất sớm rồi chờ partition nóng. Số worker cao không khắc phục được phân bố công việc lệch nếu thuật toán không chia lại workload.

## 3. Định luật Amdahl: phần tuần tự giới hạn speedup

Định luật Amdahl mô tả giới hạn tăng tốc khi một phần workload không thể song song hóa.

Gọi f là tỷ lệ công việc có thể chạy song song, còn 1-f là phần tuần tự. Với p worker, speedup lý tưởng:

\[
S(p)=\frac{1}{(1-f)+\frac{f}{p}}
\]

Khi p tiến đến vô hạn:

\[
S_{\max}=\frac{1}{1-f}
\]

### 3.1. Ví dụ 90% song song

Nếu 90% công việc có thể song song và 10% vẫn tuần tự:

| Worker p | Speedup lý tưởng theo Amdahl |
| ---: | ---: |
| 1 | 1,00x |
| 2 | 1,82x |
| 4 | 3,08x |
| 8 | 4,71x |
| 16 | 6,40x |
| Vô hạn | 10,00x |

Tăng worker từ 8 lên 16 chỉ cải thiện từ khoảng 4,71x lên 6,40x. Phần tuần tự chi phối ngày càng nhiều.

### 3.2. Overhead làm kết quả thấp hơn

Công thức Amdahl cơ bản không tính đầy đủ chi phí task scheduling, lock, queue, serialization và contention. Trong thực tế, các chi phí này có thể tăng theo p, khiến speedup thấp hơn dự đoán hoặc thậm chí giảm.

### 3.3. Cách dùng Amdahl

Dùng mô hình để hỏi:

- Phần nào thật sự không thể song song?
- Có thể giảm critical path hoặc phần tuần tự không?
- Có nên đầu tư tối ưu một node nhỏ khi nó không nằm trên critical path?
- Thêm worker còn mang lại lợi ích biên đáng kể không?

Không dùng công thức như dự báo chính xác nếu chưa đo workload và overhead.

## 4. Định luật Gustafson: workload có thể tăng theo tài nguyên

Định luật Gustafson xem xét trường hợp khi có thêm processor, ta giải quyết bài toán lớn hơn trong thời gian gần cố định thay vì giữ nguyên workload.

Với α là tỷ lệ tuần tự trong thời gian chạy trên p processor, scaled speedup lý tưởng:

\[
S(p)=p-\alpha(p-1)
\]

### 4.1. Ý nghĩa

Trong data processing, khi cluster lớn hơn, hệ thống có thể xử lý nhiều record hơn, nhiều partition hơn hoặc cửa sổ dữ liệu lớn hơn trong cùng khoảng thời gian. Khi đó lợi ích không chỉ là giảm thời gian cho một input cố định; nó còn là tăng quy mô công việc xử lý được.

### 4.2. Amdahl và Gustafson không mâu thuẫn

- Amdahl hỏi: với cùng một workload, tăng tài nguyên cải thiện thời gian được bao nhiêu?
- Gustafson hỏi: nếu tăng workload cùng tài nguyên, có thể giải quyết bài toán lớn hơn bao nhiêu trong thời gian tương tự?

Cả hai đều giả định mô hình lý tưởng hóa. Network, storage, skew, coordination và chi phí vận hành vẫn có thể giới hạn scalability.

## 5. Scheduling và coordination overhead

Mỗi task có thể phát sinh:

- Tạo task/future/callback.
- Đưa task vào queue.
- Scheduler chọn worker.
- Context switch hoặc handoff.
- Đồng bộ trạng thái và completion.
- Truyền input/output.
- Ghép kết quả và propagate exception.

```mermaid
flowchart TD
    CREATE["Create task"] --> QUEUE["Enqueue"]
    QUEUE --> SCHED["Scheduler dispatch"]
    SCHED --> RUN["Execute work"]
    RUN --> COMPLETE["Publish completion"]
    COMPLETE --> JOIN["Join / merge result"]
```

Nếu phần RUN rất nhỏ, các bước còn lại có thể chiếm tỷ lệ lớn.

### 5.1. Task granularity

Granularity là kích thước công việc của một task.

- Task quá nhỏ: scheduling overhead, queue traffic và coordination tăng.
- Task quá lớn: ít cơ hội phân phối, load imbalance và straggler tăng.
- Task vừa phải: đủ công việc để amortize overhead nhưng vẫn chia đều được.

Không có một kích thước tối ưu cho mọi pipeline. Nó phụ thuộc CPU cost, I/O latency, payload size, scheduler và số worker.

### 5.2. Batching và chunking

Thay vì tạo một task cho từng record, có thể gom record thành chunk:

```mermaid
flowchart LR
    R["Many records"] --> CHUNK["Chunk / batch"]
    CHUNK --> T1["Task 1"]
    CHUNK --> T2["Task 2"]
    CHUNK --> T3["Task 3"]
    T1 --> MERGE["Merge"]
    T2 --> MERGE
    T3 --> MERGE
```

Batching giảm overhead trên mỗi record nhưng tăng memory và latency chờ đủ batch. Cần giới hạn cả số record, byte size và thời gian flush.

### 5.3. Work stealing

Một số scheduler dùng work stealing để worker rảnh lấy task từ queue worker khác. Cách này giúp cân bằng load nhưng không miễn phí: queue contention, locality, task granularity và task dependency vẫn ảnh hưởng hiệu quả.

### 5.4. Fan-out/fan-in quá rộng

Tạo hàng chục nghìn future cho một request có thể gây áp lực lên heap, queue và scheduler. Có thể dùng bounded concurrency, chunking hoặc sliding window để giới hạn số task in-flight.

## 6. Contention: các task độc lập vẫn có thể tranh nhau

Data dependency graph không luôn thể hiện resource contention. Hai task độc lập về input có thể cùng tranh:

- Lock hoặc monitor.
- Shared map/counter.
- Connection pool.
- Thread pool.
- Queue hoặc buffer.
- CPU cache line.
- Memory bandwidth.
- Disk/network throughput.
- Rate limit của external service.

### 6.1. Lock contention

Nếu nhiều worker cùng cần một lock, chúng phải chờ nhau. Thêm worker có thể làm lock contention tăng và throughput giảm.

Giải pháp có thể là:

- Giảm critical section.
- Dùng partition-local state rồi merge.
- Dùng concurrent data structure phù hợp.
- Giảm số lần cập nhật shared state bằng batching.
- Thay đổi thuật toán để tránh shared mutable state.

Không thay synchronized bằng lock-free chỉ vì nghe nhanh hơn; thuật toán lock-free cũng có thể tốn CAS retry và khó kiểm chứng.

### 6.2. False sharing

False sharing xảy ra khi các thread cập nhật biến độc lập nhưng các biến nằm trên cùng cache line. Cache coherence làm cache line di chuyển giữa core, gây giảm hiệu năng dù không có data race.

Nó thường xuất hiện trong counter/metric array hoặc cấu trúc dữ liệu cập nhật thường xuyên. Cần profiler và benchmark để xác nhận; không padding mọi field theo suy đoán.

### 6.3. Shared queue

Một queue trung tâm có thể trở thành bottleneck khi tất cả producer/consumer tranh cùng lock hoặc cache line. Partitioned queue, per-worker queue hoặc batching có thể giảm contention, nhưng tăng complexity và yêu cầu merge/order semantics.

### 6.4. Connection pool và rate limit

Nếu có 100 worker nhưng database chỉ cho 20 connection, tối đa khoảng 20 query có thể dùng connection cùng lúc; phần còn lại chờ. Nếu external API cho 100 request/giây, tăng worker chỉ làm queue dài hơn và có thể tăng timeout/retry.

## 7. Memory bandwidth, cache và data movement

CPU có thể không phải bottleneck. Khi nhiều worker cùng đọc/ghi vùng nhớ lớn, memory bandwidth hoặc cache locality có thể giới hạn throughput.

### 7.1. Copy dữ liệu song song không miễn phí

Thêm worker để copy cùng một lượng dữ liệu có thể làm tăng contention trên memory subsystem. Nếu workload đã đạt bandwidth ceiling, thêm core không làm copy nhanh hơn.

### 7.2. Cache locality

Task truy cập dữ liệu gần nhau trong memory thường hiệu quả hơn task nhảy qua object graph phân tán. Partition theo key hoặc chunk contiguous có thể cải thiện locality.

### 7.3. Data movement giữa node

Trong distributed dataflow, shuffle hoặc remote fetch có thể tốn nhiều hơn phép tính. Nếu parallelism làm dữ liệu phải serialize và truyền qua network nhiều hơn, thời gian tổng có thể tăng.

### 7.4. Object allocation và GC

Nhiều task song song tạo nhiều object tạm có thể tăng allocation rate. GC phải xử lý nhiều object cùng lúc, pause hoặc CPU overhead tăng. Parallelism có thể chuyển bottleneck từ CPU compute sang allocator/GC.

### 7.5. Vectorization và batching

Xử lý nhiều phần tử cùng lúc có thể tận dụng cache, SIMD/vectorized operator và amortize call overhead. Với một số workload, tăng batch size hiệu quả hơn tăng số task.

## 8. CPU-bound và I/O-bound cần cách song song hóa khác nhau

| Loại workload | Đặc điểm | Hướng chọn concurrency |
| --- | --- | --- |
| CPU-bound | Task liên tục dùng CPU | Gần số core khả dụng thường là điểm bắt đầu để đo |
| I/O-bound | Task thường chờ network/disk/service | Có thể cần nhiều concurrent operation hơn số core, nhưng phải giới hạn theo downstream capacity |
| Mixed | Xen kẽ compute và I/O | Tách executor/pool hoặc stage theo loại công việc khi cần |

### 8.1. CPU-bound

Nếu task tiêu thụ CPU liên tục, tạo nhiều thread hơn core không tạo thêm compute capacity. Nó có thể tăng context switching, cache eviction và scheduling overhead.

### 8.2. I/O-bound

Concurrency giúp che latency: trong khi request A chờ network, request B có thể tiến triển. Nhưng tăng request vô hạn có thể làm cạn connection, tăng queue, gây rate limit và làm p99 tệ hơn.

### 8.3. Blocking call trên compute pool

Nếu task blocking chiếm hết worker của một pool dành cho CPU computation, các continuation khác có thể không có worker để chạy. Dùng executor riêng hoặc API non-blocking cho I/O khi phù hợp.

### 8.4. Thread pool không phải capacity vô hạn

Thread có stack, scheduling và lifecycle cost. Queue của executor cũng có thể tăng không giới hạn nếu producer nhanh hơn consumer. Cần bounded queue, rejection/backpressure policy và metrics.

## 9. Oversubscription và starvation

Oversubscription xảy ra khi số runnable task/thread vượt xa execution capacity. Một mức concurrency cao có thể hữu ích cho I/O-bound workload, nhưng với CPU-bound workload thường làm tăng overhead.

### 9.1. Thread starvation

Một pool có số worker hữu hạn có thể bị chiếm hết bởi task đang block chờ continuation được xếp vào cùng pool. Continuation không có worker để chạy, tạo starvation hoặc deadlock.

### 9.2. ForkJoinPool và blocking

ForkJoinPool phù hợp với task chia nhỏ và work-stealing. Blocking I/O tùy tiện trong worker có thể làm giảm parallelism hữu ích. ForkJoinPool có ManagedBlocker cho một số trường hợp blocking được khai báo, nhưng không thay thế thiết kế executor phù hợp.

### 9.3. CompletableFuture common pool

Các method *Async không truyền Executor thường dùng default async facility, thường là ForkJoinPool.commonPool(). Đây là pool dùng chung trong JVM; workload khác có thể tranh cùng tài nguyên. Với blocking I/O hoặc workload có giới hạn riêng, truyền executor tường minh.

### 9.4. Nested parallelism

Một task đã chạy trên parallel stream lại gọi một thư viện dùng thread pool khác, hoặc một stage tạo thêm parallel tasks, có thể gây oversubscription. Xác định một nơi chịu trách nhiệm quản lý concurrency cho mỗi resource boundary.

## 10. Backpressure và giới hạn downstream

Graph có thể tạo ra nhiều output hơn tốc độ node downstream xử lý. Nếu cứ tiếp tục fan-out, queue và memory sẽ tăng.

```mermaid
flowchart LR
    FAST["Fast producer"] --> Q["Bounded queue"]
    Q --> SLOW["Slow consumer"]
    Q --> BP["Backpressure / reject / drop"]
```

### 10.1. Queue growth

Nếu producer phát 10.000 item/giây nhưng consumer chỉ xử lý 5.000 item/giây, backlog tăng khoảng 5.000 item/giây khi không có điều tiết. Tăng worker upstream có thể làm backlog tăng nhanh hơn.

### 10.2. Bounded queue

Bounded queue giới hạn memory và buộc hệ thống chọn policy khi đầy:

- Block producer.
- Giảm demand/upstream rate.
- Reject task/item.
- Drop theo policy.
- Spill ra disk nếu semantics cho phép.

Mỗi policy có tác động correctness và latency riêng.

### 10.3. Reactive Streams demand

Subscriber request số item theo khả năng xử lý. Nếu upstream không tôn trọng demand hoặc operator nội bộ buffer vô hạn, backpressure bị phá ở boundary đó.

### 10.4. Concurrency limit

Giới hạn số operation in-flight thường hiệu quả hơn tạo task không giới hạn rồi để tất cả chờ. Dùng semaphore, bounded executor, connection pool hoặc operator concurrency limit.

### 10.5. Backpressure ảnh hưởng latency

Khi queue dài, một item có thể chờ lâu trước khi được xử lý. Throughput vẫn có thể cao trong ngắn hạn nhưng tail latency xấu. Theo dõi queue wait và end-to-end latency, không chỉ CPU.

## 11. Partition skew và straggler

Trong distributed dataflow, tổng thời gian stage thường bị chi phối bởi task chậm nhất.

```mermaid
flowchart TD
    INPUT["Partitioned input"] --> P1["Partition 1: 1 MB"]
    INPUT --> P2["Partition 2: 1 MB"]
    INPUT --> P3["Partition 3: 80 MB"]
    P1 --> END["Stage completion"]
    P2 --> END
    P3 --> END
```

Hai task đầu hoàn tất sớm nhưng stage phải chờ partition lớn. Thêm executor không tự chia partition đang chạy.

### 11.1. Dấu hiệu skew

- Một vài task có input/shuffle read lớn bất thường.
- Task duration p99 cao hơn median nhiều lần.
- Một executor bận lâu trong khi executor khác idle.
- Spill/disk/network không đồng đều.

### 11.2. Giảm skew

- Repartition theo key phù hợp.
- Salting hot key rồi merge partial result.
- Pre-aggregate trước shuffle.
- Broadcast bảng nhỏ khi join strategy phù hợp.
- Dùng skew-aware join/AQE nếu runtime hỗ trợ.
- Tách hot key hoặc workload lớn riêng.

### 11.3. Parallelism không thay thế load balancing

Số worker chỉ là số nơi có thể chạy task. Muốn sử dụng chúng hiệu quả, workload phải được chia đủ đều và scheduler phải phân phối được công việc.

## 12. Thứ tự, merge và tail latency

Song song hóa có thể thay đổi thứ tự completion. Nếu sink yêu cầu thứ tự toàn cục, hệ thống có thể phải buffer kết quả sớm để chờ kết quả chậm hơn.

### 12.1. Ordered merge

Ordered merge có thể làm tăng memory và latency vì kết quả hoàn tất sớm phải chờ sequence trước đó. Nếu nghiệp vụ chỉ cần ordering theo key, giữ thứ tự toàn cục là ràng buộc thừa.

### 12.2. Straggler ảnh hưởng p99

Một nhánh rất chậm có thể không ảnh hưởng nhiều đến average nhưng chi phối p99 của request fan-in. Với allOf/thenCombine, kết quả cuối thường chờ nhánh cần thiết hoàn tất.

### 12.3. Timeout và partial result

Nếu có thể trả partial result, cần định nghĩa rõ dữ liệu nào được phép thiếu, cách đánh dấu completeness và cách reconcile sau đó. Không biến timeout thành success im lặng.

### 12.4. Hedged request

Một số hệ thống có thể gửi bản sao request khi request đầu quá chậm để giảm tail latency. Cách này tăng load và chỉ an toàn khi operation idempotent hoặc có deduplication. Không dùng hedging như giải pháp mặc định cho mọi bottleneck.

## 13. Java 17: hai nhánh độc lập không bảo đảm nhanh hơn

Ví dụ này cho thấy hai nhánh được submit độc lập và kết quả được ghép. Executor có thể giới hạn concurrency, và tổng thời gian thực tế phụ thuộc tài nguyên/overhead:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class ParallelBranches {
    static long computeA() {
        return cpuWork(20_000_000);
    }

    static long computeB() {
        return cpuWork(18_000_000);
    }

    static long cpuWork(int iterations) {
        long value = 1;
        for (int i = 1; i <= iterations; i++) {
            value = value * 31 + i;
        }
        return value;
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            CompletableFuture<Long> a =
                CompletableFuture.supplyAsync(ParallelBranches::computeA, executor);
            CompletableFuture<Long> b =
                CompletableFuture.supplyAsync(ParallelBranches::computeB, executor);

            CompletableFuture<Long> combined = a.thenCombine(b, Long::sum);
            System.out.println(combined.get(30, TimeUnit.SECONDS));
        } finally {
            executor.shutdown();
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                executor.shutdownNow();
            }
        }
    }
}
```

Hai operation không phụ thuộc kết quả nhau, nhưng ví dụ không chứng minh parallel version nhanh hơn sequential version. Kết quả còn phụ thuộc core khả dụng, CPU quota, JIT warmup, memory/cache và workload khác trên máy.

### 13.1. Nếu executor chỉ có một worker

Thay newFixedThreadPool(2) bằng pool một worker thì hai task vẫn được submit, nhưng sẽ chạy tuần tự trong pool. Graph có thể song song về dependency nhưng executor không cung cấp parallel execution.

### 13.2. Nếu task là blocking I/O

Không dùng pool CPU nhỏ để chặn worker trên network/database call dài. Dùng client non-blocking hoặc executor dành riêng cho blocking I/O, đồng thời giới hạn concurrency theo downstream capacity.

## 14. Java 17: bounded concurrency cho I/O

Semaphore có thể giới hạn số operation đồng thời đến một service:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.Semaphore;

public class BoundedIoCalls {
    private final Semaphore permits = new Semaphore(20);
    private final Executor ioExecutor;

    public BoundedIoCalls(Executor ioExecutor) {
        this.ioExecutor = ioExecutor;
    }

    public CompletableFuture<String> callAsync(String request) {
        return CompletableFuture.supplyAsync(() -> {
            boolean acquired = false;
            try {
                permits.acquire();
                acquired = true;
                return blockingRemoteCall(request);
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("Interrupted", error);
            } finally {
                if (acquired) {
                    permits.release();
                }
            }
        }, ioExecutor);
    }

    private String blockingRemoteCall(String request) {
        return "response:" + request;
    }
}
```

Ví dụ minh họa giới hạn tối đa 20 call đang giữ permit. Trong production, cần timeout cho acquire và remote call, metric số permit đang dùng/chờ, policy khi service quá tải và đảm bảo release trong mọi đường đi.

Semaphore không tự giới hạn số task đang nằm trong executor queue. Nếu caller tạo hàng triệu future cùng lúc, queue vẫn có thể tăng. Cần bounded submission hoặc sliding window ở upstream.

## 15. Parallel Stream và common pool

Parallel Stream có thể hữu ích cho collection đủ lớn, phép toán CPU-bound và dễ chia partition. Nhưng không nên chuyển stream() thành parallelStream() mà không kiểm tra:

- Phép toán có stateless và không can thiệp shared mutable state không?
- Combiner có associative và phù hợp với parallel reduction không?
- Có yêu cầu encounter order không?
- Workload đủ lớn để amortize fork/join overhead không?
- Có blocking I/O hoặc gọi service bên ngoài không?
- Common pool có đang bị workload khác sử dụng không?

### 15.1. Shared mutable accumulator

Không nên cập nhật một ArrayList hoặc HashMap mutable dùng chung từ nhiều parallel task nếu không có collector/concurrency semantics phù hợp. Dùng reduction/collector được thiết kế cho parallel execution.

### 15.2. forEach và forEachOrdered

forEach trên parallel stream không bảo đảm encounter order. forEachOrdered giữ thứ tự nhưng có thể thêm coordination và giảm parallelism. Chỉ yêu cầu ordering khi contract cần.

### 15.3. Blocking trong parallel stream

Parallel stream thường dùng ForkJoinPool.commonPool(). Blocking I/O có thể chiếm worker và làm các computation khác bị chậm. Tách I/O sang executor/client phù hợp.

### 15.4. Không benchmark trong unit test

Unit test nên xác minh correctness. Benchmark phải có warmup, measurement iteration, input ổn định và môi trường được kiểm soát.

## 16. Đo speedup và hiệu quả song song

Các chỉ số cơ bản:

\[
Speedup(p)=\frac{T_1}{T_p}
\]

\[
Efficiency(p)=\frac{Speedup(p)}{p}
\]

Trong đó T1 là thời gian baseline tuần tự và Tp là thời gian với p worker, đo trên cùng workload và điều kiện so sánh.

### 16.1. Diễn giải

- Speedup = 1: không nhanh hơn baseline.
- Speedup > 1: có cải thiện.
- Speedup < 1: parallel version chậm hơn.
- Efficiency giảm khi p tăng: tài nguyên bổ sung không chuyển thành speedup tương ứng.

Efficiency không phải mục tiêu duy nhất. Một hệ thống có thể giảm latency tốt dù efficiency thấp, hoặc tăng throughput bằng cách xử lý workload lớn hơn.

### 16.2. Throughput và latency

Throughput đo số record/request mỗi giây. Latency đo thời gian một request/record hoàn tất. Tăng concurrency có thể tăng throughput nhưng cũng tăng queueing và p99 latency.

### 16.3. Đo p50/p95/p99

Average có thể che giấu straggler. Với fan-out/fan-in, p99 của nhánh chậm có thể chi phối p99 end-to-end. Theo dõi latency từng stage và queue wait.

### 16.4. JMH

JMH phù hợp microbenchmark cho CPU operation, transformation, reduction hoặc serialization. Cần warmup, fork, measurement iteration và tránh dead-code elimination.

### 16.5. Load test

Load test phù hợp cho pipeline có broker, network, database, backpressure và sink. Đo throughput, p95/p99, error rate, queue depth, CPU, memory, GC và downstream saturation.

### 16.6. Baseline phải công bằng

So sánh tuần tự và song song phải dùng:

- Cùng input và output semantics.
- Cùng JDK/JVM flags và phần cứng.
- Cùng warmup và số lần đo.
- Không để một bản chạy trong lúc bản kia tranh CPU.
- Tính cả thời gian setup/merge nếu nó thuộc đường thực thi production.

## 17. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Coi node độc lập là sẽ chạy đồng thời | Bỏ qua worker/resource limit | Kiểm tra executor capacity và scheduler |
| Thêm worker cho chuỗi dependency | Critical path không giảm | Tối ưu node trên critical path |
| Tạo task quá nhỏ | Scheduling overhead vượt compute | Batch/chunk và đo granularity |
| Tạo task quá lớn | Load imbalance và straggler | Chia task đủ nhỏ để cân bằng |
| Oversubscribe CPU-bound work | Context switch/cache contention tăng | Đo theo core/quota và giới hạn worker |
| Dùng chung lock trong hot path | Worker chờ nhau | Partition-local state, giảm critical section |
| Bỏ qua false sharing | Cache coherence overhead | Profile và bố trí state khi có bằng chứng |
| Dùng pool nhỏ cho blocking I/O | Thread starvation | Executor riêng hoặc non-blocking client |
| Gửi vô hạn future | Queue/memory tăng | Bounded submission và sliding window |
| Tăng concurrency vượt DB/API capacity | Timeout, rate limit và retry storm | Giới hạn theo downstream capacity |
| Bỏ qua memory bandwidth | Thêm core không tăng throughput | Giảm copy, tăng locality, batch |
| Không xét data skew | Một vài task chi phối stage | Repartition, salting, pre-aggregate |
| Yêu cầu global ordering không cần thiết | Buffering và latency tăng | Ordering theo key/partition nếu đủ |
| Tin parallelStream luôn nhanh hơn | Common pool contention hoặc overhead | Benchmark workload thực tế |
| Đo bằng một lần chạy | Kết quả nhiễu do JIT/GC/load | JMH hoặc load test có warmup |
| Chỉ đo average latency | Che p99 và straggler | Đo percentile và stage breakdown |
| Quên merge/serialization cost | Bỏ sót chi phí cuối graph | Đo end-to-end |

## 18. Quy trình quyết định có nên song song hóa

1. **Đo baseline:** thời gian tuần tự, throughput, p95/p99, CPU, memory và I/O.
2. **Vẽ dependency graph:** xác định nhánh độc lập và critical path.
3. **Kiểm tra side effect:** shared state, transaction, ordering và idempotency.
4. **Xác định workload:** CPU-bound, I/O-bound hay mixed.
5. **Xác định capacity:** core/quota, executor slots, connection pool, rate limit và memory.
6. **Ước lượng overhead:** task creation, queue, synchronization, copy và merge.
7. **Chọn granularity:** batch/chunk để amortize overhead mà không tạo straggler.
8. **Giới hạn in-flight:** bounded executor, semaphore, demand hoặc sliding window.
9. **Kiểm tra partition skew:** kích thước input và thời gian task theo partition.
10. **Triển khai thay đổi nhỏ:** thêm concurrency ở boundary có lợi ích rõ.
11. **Benchmark công bằng:** cùng workload, warmup, nhiều iteration và percentile.
12. **Quan sát downstream:** queue, connection, network, disk và error rate.
13. **So sánh speedup/efficiency:** xác định điểm lợi ích biên bắt đầu giảm.
14. **Kiểm tra correctness:** ordering, exception, cancellation, retry và output equality.
15. **Giữ mức concurrency có kiểm soát:** cấu hình theo capacity, có metric và giới hạn.

## 19. Bài tập thực hành

### Bài 1: critical path

Graph có A = 10 ms và B = 8 ms chạy độc lập; C = 20 ms cần cả A và B; D = 5 ms cần C.

1. Thời gian lý tưởng khi chạy A và B song song là bao nhiêu?
2. Thời gian nếu chạy A rồi B rồi C rồi D là bao nhiêu?
3. Vì sao thêm 16 worker không làm C bắt đầu trước khi A/B hoàn tất?

### Bài 2: Amdahl

Một workload có 20% phần tuần tự và 80% phần song song.

1. Speedup tối đa theo Amdahl là bao nhiêu?
2. Speedup lý tưởng với 4 worker là bao nhiêu?
3. Vì sao kết quả thực tế thường thấp hơn?

### Bài 3: task granularity

Mỗi record xử lý 2 microsecond, tạo/dispatch task tốn 5 microsecond.

1. Vì sao một task cho mỗi record có thể chậm?
2. Batch 100 record thay đổi overhead trên mỗi record thế nào?
3. Batch quá lớn gây rủi ro gì?

### Bài 4: I/O concurrency

Một service chỉ cho phép 30 request đồng thời. Pipeline tạo 500 future cùng lúc.

1. Vì sao 500 future không có nghĩa 500 request có thể tiến triển?
2. Có thể giới hạn concurrency bằng cách nào?
3. Cần metric nào để phát hiện queueing?

### Bài 5: contention

8 worker cùng cập nhật một HashMap mutable không đồng bộ.

1. Những lỗi correctness nào có thể xảy ra?
2. Vì sao thêm worker không giúp?
3. Nêu hai thiết kế thay thế.

### Bài 6: partition skew

Một stage có 99 task hoàn tất trong 2 giây và một task hoàn tất trong 40 giây.

1. Stage hoàn tất sớm nhất sau bao lâu?
2. Vì sao thêm executor có thể không giải quyết?
3. Nêu hai cách giảm skew.

### Bài 7: CompletableFuture

Hai future độc lập được tạo bằng supplyAsync nhưng cùng dùng executor một thread.

1. Chúng có thể được submit độc lập không?
2. Chúng có thực sự chạy CPU song song không?
3. Nếu task blocking, điều gì có thể xảy ra?

### Bài 8: đánh giá benchmark

Parallel version tăng throughput 30% nhưng p99 latency tăng gấp đôi và queue depth tăng liên tục.

1. Có thể kết luận hệ thống tốt hơn không?
2. Những dấu hiệu nào cho thấy overload?
3. Điều chỉnh nào cần thử?

### Đáp án tham khảo

- **Bài 1:** A và B hoàn tất sau max(10, 8) = 10 ms; sau đó C 20 ms và D 5 ms, tổng 35 ms. Tuần tự là 10 + 8 + 20 + 5 = 43 ms. C cần cả hai input nên dependency không thay đổi khi tăng worker.
- **Bài 2:** Phần tuần tự 20%, nên speedup tối đa là 1/0,2 = 5x. Với 4 worker: 1/(0,2 + 0,8/4) = 2,5x. Thực tế có scheduling, synchronization, data movement, contention và resource limit.
- **Bài 3:** Overhead 5 microsecond lớn hơn compute 2 microsecond nên task quá nhỏ. Batch 100 record amortize 5 microsecond còn khoảng 0,05 microsecond/record nếu chi phí dispatch một lần cho batch. Batch quá lớn tăng memory, wait latency, retry cost và có thể làm load imbalance.
- **Bài 4:** 500 future chỉ là 500 công việc được biểu diễn; service chỉ phục vụ 30 request đồng thời, số còn lại chờ queue/permit. Dùng semaphore, bounded executor, client connection limit hoặc sliding window. Theo dõi in-flight, queue wait, pool pending, timeout và downstream latency.
- **Bài 5:** HashMap có thể mất update, corrupt internal state hoặc trả kết quả không nhất quán. Worker tranh shared mutable state và có data race. Dùng ConcurrentHashMap với operation phù hợp, hoặc partition-local map rồi merge; có thể dùng lock nếu critical section nhỏ và semantics cần atomic.
- **Bài 6:** Stage cần ít nhất 40 giây vì phải chờ task chậm nhất. Thêm executor không tự chia task/partition đang xử lý. Repartition, salting hot key, pre-aggregate hoặc tách partition nóng.
- **Bài 7:** Có, hai future được submit độc lập. Với executor một thread, chúng không chạy CPU đồng thời; worker thực hiện từng task. Nếu task blocking, task sau và continuation có thể phải chờ, tạo starvation/latency.
- **Bài 8:** Chưa thể kết luận tốt hơn; throughput tăng nhưng p99 và backlog tăng cho thấy overload/queueing. Thử giảm concurrency, giới hạn in-flight, tăng capacity đúng bottleneck, batch phù hợp hoặc cải thiện downstream; theo dõi error rate và end-to-end latency.

## Tổng kết

Một dataflow graph có nhiều node độc lập chỉ cho biết hệ thống có cơ hội chạy song song. Speedup thực tế bị giới hạn bởi critical path, phần tuần tự, scheduling/coordination overhead, task granularity, contention, memory bandwidth, network, I/O và partition skew. Amdahl giúp hiểu giới hạn với workload cố định; Gustafson mô tả khả năng xử lý workload lớn hơn khi tài nguyên tăng. Thêm worker có thể làm throughput tăng nhưng cũng làm queue, p99 latency và downstream contention xấu đi. Hãy xác định CPU-bound hay I/O-bound, giới hạn concurrency theo capacity, dùng batch/chunk phù hợp và giữ backpressure. Cuối cùng, đo baseline và benchmark công bằng bằng throughput, speedup, efficiency, percentile latency, queue depth và resource metrics; chỉ giữ thay đổi khi lợi ích end-to-end được chứng minh mà correctness vẫn được bảo toàn.
