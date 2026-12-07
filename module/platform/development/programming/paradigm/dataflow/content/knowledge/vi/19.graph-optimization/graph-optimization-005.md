# Tách toán tử để tăng song song và cô lập nút chậm

Trong **dataflow programming**, pipeline được biểu diễn bằng đồ thị gồm các toán tử (operator) và các cạnh truyền dữ liệu. Một toán tử có thể thực hiện biến đổi CPU, gọi API, đọc database, ghi file hoặc tổng hợp state. Nếu một nút chậm hơn đáng kể so với các nút khác, nó có thể trở thành bottleneck: queue phía trước tăng, worker bị chiếm lâu và toàn pipeline giảm throughput.

**Tách toán tử (operator splitting)** là cách tổ chức lại đồ thị để một phần công việc có thể chạy song song hoặc có tài nguyên thực thi riêng. Ta có thể tạo nhiều instance của một toán tử độc lập, chia dữ liệu theo key/partition, hoặc tách một operator tổng hợp thành các stage nhỏ có ranh giới bất đồng bộ. Khi một nút chậm được đặt trong stage riêng với concurrency và queue được kiểm soát, nó ít chiếm worker của các stage nhanh hơn.

Tách toán tử không tự động làm mọi pipeline nhanh hơn. Nó có thể tăng chi phí queue, serialization, context switching và coordination; stateful operator còn cần bảo đảm state ownership, ordering và consistency. Bài này trình bày cách nhận diện bottleneck, chọn vị trí tách, tăng parallelism đúng cách, cô lập nút chậm bằng bulkhead và bounded queue, rồi kiểm chứng bằng metric.

## 1. Nhận diện bottleneck trong đồ thị

Xét pipeline xử lý đơn hàng:

```mermaid
flowchart LR
    S["Order source"] --> V["Validate"]
    V --> E["Enrich from API"]
    E --> C["Calculate totals"]
    C --> W["Write database"]
    W --> O["Output"]
```

Giả sử thời gian xử lý trung bình:

| Operator | Thời gian mỗi event | Đặc điểm |
| --- | ---: | --- |
| Validate | 2 ms | CPU nhẹ |
| Enrich from API | 120 ms | I/O, phụ thuộc dịch vụ ngoài |
| Calculate totals | 4 ms | CPU |
| Write database | 35 ms | I/O, giới hạn connection |

Nếu pipeline chạy đồng bộ trên cùng luồng thực thi, lời gọi Enrich có thể giữ worker trong suốt thời gian chờ API; các bước nhanh phía trước hoặc phía sau cũng không thể tiếp tục trên worker đó. Khi tách stage và executor, worker CPU được giải phóng sau khi hoàn tất phần CPU, còn thời gian chờ API nằm trong pool I/O riêng.

Trước khi tách, cần đo riêng từng stage:

- **Service time:** thời gian thực thi bên trong operator.
- **Queue wait:** thời gian phần tử chờ trước khi operator bắt đầu.
- **Active concurrency:** số tác vụ đang chạy hoặc đang giữ tài nguyên.
- **Throughput:** số phần tử hoàn tất mỗi giây.
- **Error/timeout rate:** tỷ lệ lỗi và timeout.
- **p50/p95/p99 latency:** phân bố độ trễ, không chỉ giá trị trung bình.

Queue tăng liên tục trong khi stage phía sau bận tối đa thường là dấu hiệu bottleneck. Nếu queue không tăng nhưng latency cao, có thể thời gian xử lý của một operator đơn lẻ đã quá lớn hoặc dependency bên ngoài đang chậm.

## 2. Hai kiểu tách operator

### 2.1. Nhân bản một operator để xử lý song song

Một operator được nhân thành nhiều worker/instance để xử lý các phần dữ liệu độc lập:

```mermaid
flowchart TD
    S["Source"] --> P["Partition / dispatch"]
    P --> A["Operator instance 1"]
    P --> B["Operator instance 2"]
    P --> C["Operator instance 3"]
    A --> M["Merge"]
    B --> M
    C --> M
    M --> O["Downstream"]
```

Ví dụ, ba worker cùng thực hiện validate hoặc transform trên các event khác nhau. Cách này tăng parallelism nếu công việc độc lập và tài nguyên có thể mở rộng.

### 2.2. Chia một operator lớn thành nhiều stage

Một operator lớn có thể gồm parse, enrich, calculate và persist. Tách nó thành các stage riêng giúp mỗi phần có executor, concurrency, queue và timeout phù hợp:

```mermaid
flowchart LR
    S["Source"] --> P["Parse / validate"]
    P --> Q1[("Bounded queue")]
    Q1 --> E["Slow API enrichment"]
    E --> Q2[("Bounded queue")]
    Q2 --> C["CPU calculation"]
    C --> W["Database write"]
```

Việc tách stage tạo ranh giới điều phối và quan sát rõ hơn. Nó cũng cho phép cô lập tài nguyên: API chậm không cần chiếm worker dành cho CPU calculation.

Hai kiểu có thể kết hợp: một stage được tách riêng rồi tiếp tục chạy nhiều instance song song.

## 3. Vì sao tăng parallelism có thể tăng throughput?

Giả sử một operator có thời gian xử lý trung bình \(s\) giây cho mỗi event và có \(p\) worker độc lập. Năng lực lý tưởng xấp xỉ:

\[
\mu \approx \frac{p}{s}
\]

Nếu một worker xử lý 50 ms/event:

\[
\mu_1=\frac{1}{0{,}05}=20\ \text{events/s}
\]

Với bốn worker:

\[
\mu_4\approx\frac{4}{0{,}05}=80\ \text{events/s}
\]

Đây là ước lượng lý tưởng khi công việc độc lập, không tranh chấp tài nguyên và có đủ input. Thực tế có thể thấp hơn do lock, cache contention, CPU saturation, network quota, connection pool hoặc chi phí merge.

### 3.1. Năng lực của cả pipeline

Với pipeline tuần tự có các stage chạy song song độc lập, năng lực của stage i có thể ước lượng:

\[
\mu_i\approx\frac{p_i}{s_i}
\]

Throughput bền vững của pipeline không thể vượt năng lực stage yếu nhất:

\[
\mu_{\text{pipeline}}\leq\min_i(\mu_i)
\]

Ví dụ:

| Stage | Workers \(p_i\) | Service time \(s_i\) | Capacity ước lượng |
| --- | ---: | ---: | ---: |
| Validate | 4 | 2 ms | 2.000 events/s |
| API enrichment | 8 | 120 ms | 66,7 events/s |
| Calculate | 4 | 4 ms | 1.000 events/s |
| DB write | 4 | 35 ms | 114,3 events/s |

Trong cấu hình này, API enrichment là stage có capacity thấp nhất. Tăng worker ở Validate hoặc Calculate không làm throughput tổng tăng đáng kể; cần tối ưu hoặc tăng capacity của API stage, nếu dịch vụ ngoài cho phép.

### 3.2. Giới hạn bởi phần tuần tự

Nếu một phần công việc không thể song song hóa, tăng worker có hiệu quả giảm dần. Định luật Amdahl mô tả giới hạn lý tưởng:

\[
Speedup(p)\leq\frac{1}{f+\frac{1-f}{p}}
\]

Trong đó \(f\) là phần công việc không thể song song hóa và \(p\) là số worker. Nếu 30% thời gian bắt buộc tuần tự, dù tăng số worker rất lớn, speedup vẫn bị giới hạn bởi phần 30% đó.

## 4. Cô lập nút chậm bằng bulkhead

Một nút chậm có thể gây ảnh hưởng dây chuyền:

1. Worker nhận event và gọi dependency chậm.
2. Worker bị giữ trong lúc chờ I/O.
3. Ít worker còn lại để xử lý event mới.
4. Queue tăng và latency lan sang upstream.
5. Khi dependency phục hồi, backlog lớn có thể tạo burst mới.

**Bulkhead isolation** chia tài nguyên thành các nhóm riêng để sự cố hoặc độ chậm của một nhóm không chiếm toàn bộ capacity của các nhóm khác.

```mermaid
flowchart TD
    S["Source"] --> CPU["CPU stage pool"]
    CPU --> Q[("Bounded handoff queue")]
    Q --> IO["Slow I/O stage pool"]
    IO --> D["External API"]
    IO --> R["Result stage"]
```

CPU stage có worker pool riêng; I/O stage có pool và concurrency riêng. Khi API chậm, các worker I/O có thể bị giữ, nhưng worker CPU vẫn có thể hoàn tất phần việc của chúng cho đến khi bounded handoff queue đạt giới hạn.

Queue hữu hạn rất quan trọng. Nếu dùng unbounded queue, stage CPU có thể tiếp tục tạo kết quả nhanh hơn tốc độ I/O tiêu thụ, khiến memory và queue wait tăng không giới hạn. Khi queue đầy, backpressure hoặc admission policy phải điều tiết upstream.

## 5. Chọn ranh giới tách stage

Không phải mọi operator đều cần một executor hoặc queue riêng. Nên cân nhắc tách tại các ranh giới có đặc điểm thực thi khác nhau:

| Ranh giới | Lý do tách |
| --- | --- |
| CPU-bound → I/O-bound | Tránh worker CPU bị giữ trong lúc chờ network/disk |
| Fast path → slow dependency | Cô lập timeout và concurrency của dependency |
| Stateless → stateful | Định tuyến state rõ ràng theo key |
| Workload nhẹ → workload nặng | Ngăn task nặng chiếm toàn bộ worker |
| Core path → optional path | Cho phép degrade nhánh phụ khi quá tải |
| Tenant/priority khác nhau | Áp dụng quota và fairness riêng |
| Trust/security boundary | Giới hạn quyền truy cập và vùng lỗi |

Một ranh giới tốt thường có:

- Hợp đồng input/output rõ.
- Có thể đo service time và queue wait độc lập.
- Có chính sách retry, timeout và cancellation phù hợp.
- Có thể giới hạn số công việc đang chờ và đang chạy.
- Không làm mất ordering hoặc state semantics cần thiết.

### 5.1. Tách theo chi phí thực thi

CPU-bound operator nên dùng worker pool có kích thước phù hợp số core và mức tranh chấp CPU. I/O-bound operator có thể dùng concurrency cao hơn số core vì nhiều task chủ yếu chờ network; nhưng concurrency phải tôn trọng quota của API, connection pool và memory.

Không nên đặt một pool rất lớn cho mọi operator. Một pool chung khiến các task I/O bị block có thể chiếm worker cần cho CPU; ngược lại, một pool CPU quá lớn có thể tạo context switching và tranh chấp cache.

### 5.2. Tách nhánh optional

Một event có thể đi qua nhánh nghiệp vụ chính và nhánh analytics:

```mermaid
flowchart TD
    E["Order event"] --> P["Validate / commit order"]
    P --> C["Core response"]
    P --> A["Analytics enrichment"]
    A --> R["Analytics sink"]
```

Nếu analytics chậm, không nên để nó giữ worker hoặc transaction của core response nếu nghiệp vụ cho phép tách rời. Có thể ghi event bền vững rồi xử lý analytics bất đồng bộ. Tuy nhiên, việc tách này thay đổi consistency và thời điểm hoàn tất; cần định nghĩa rõ core operation đã thành công trước hay sau khi nhánh phụ hoàn tất.

## 6. Stateless operator và stateful operator

### 6.1. Stateless operator

Operator stateless xử lý từng event độc lập, không cần state giữa các event:

```text
event -> normalize -> validate -> map
```

Đây là loại dễ nhân bản nhất. Có thể chia event round-robin hoặc theo partition để nhiều instance cùng xử lý.

### 6.2. Stateful operator

Stateful operator duy trì dữ liệu theo key hoặc cửa sổ:

```text
event(customerId, amount)
    -> state[customerId].total += amount
```

Không thể tùy tiện gửi event của cùng một key đến nhiều worker độc lập nếu không có cơ chế merge hoặc đồng bộ state. Nếu mỗi worker giữ một bản tổng riêng, kết quả có thể bị phân mảnh hoặc mất cập nhật.

Một cách phổ biến là **keyed partitioning**:

\[
partition=\operatorname{hash}(key)\bmod P
\]

Mọi event cùng key được định tuyến đến cùng partition/owner logic. Các key khác nhau có thể xử lý song song trên các worker khác nhau.

### 6.3. State khi scale hoặc rebalance

Khi tăng/giảm số worker, mapping partition có thể đổi. Runtime cần:

- Snapshot/checkpoint state của partition.
- Chuyển state đến owner mới.
- Phối hợp offset nguồn và state checkpoint.
- Ngăn hai owner cùng ghi state trong giai đoạn chuyển giao.
- Khôi phục đúng version schema/state.

Tăng parallelism của stateful operator thường tốn công hơn stateless operator vì phải quản lý state ownership và recovery.

## 7. Fan-out/fan-in và giới hạn song song

Một operator có thể tách một input thành nhiều task con (fan-out), sau đó gom kết quả (fan-in):

```mermaid
flowchart TD
    I["Input record"] --> F["Fan-out"]
    F --> A["Task A"]
    F --> B["Task B"]
    F --> C["Task C"]
    A --> J["Join / fan-in"]
    B --> J
    C --> J
    J --> O["Combined result"]
```

Fan-out tăng parallelism khi các task con độc lập. Fan-in cần quy tắc:

- Chờ tất cả kết quả hay chỉ kết quả bắt buộc?
- Nếu một nhánh lỗi, fail toàn bộ hay trả partial result?
- Timeout của nhánh chậm có làm hủy các nhánh khác không?
- Có cần giữ thứ tự kết quả theo input hay chấp nhận completion order?
- Có giới hạn số child task để tránh tạo quá nhiều công việc không?

Nếu mỗi event tạo 100 child task và nguồn phát 1.000 event/giây, pipeline có thể tạo 100.000 task/giây. Cần bounded fan-out, semaphore hoặc batch để giới hạn outstanding work.

## 8. Queue, backpressure và hành vi khi stage đầy

Queue giữa hai operator giúp hấp thụ chênh lệch tốc độ tạm thời và tạo ranh giới thực thi. Queue không làm tăng capacity bền vững của consumer.

Nếu arrival rate là \(\lambda\), service rate là \(\mu\), khi \(\lambda>\mu\) trong thời gian dài, backlog tăng xấp xỉ:

\[
\frac{dQ}{dt}\approx\lambda-\mu
\]

Vì vậy mỗi handoff queue cần capacity và overflow policy rõ:

| Chính sách | Hành vi | Phù hợp khi |
| --- | --- | --- |
| Block/backpressure | Producer chờ capacity | Có thể truyền áp lực ngược upstream |
| Timed offer | Chờ tối đa một khoảng rồi báo thất bại | Muốn giới hạn queue wait |
| Reject | Từ chối task mới | Caller có thể retry hoặc trả lỗi |
| Drop | Bỏ dữ liệu theo quy tắc | Dữ liệu có thể mất theo hợp đồng |
| Spill to durable storage | Chuyển backlog sang broker/storage | Cần giữ dữ liệu qua thời gian quá tải |

Không nên dùng drop cho dữ liệu giao dịch hoặc audit bắt buộc. Với queue có block, cần tránh block event loop hoặc worker duy nhất có trách nhiệm giải phóng queue; nếu không có thể deadlock.

### 8.1. Bounded queue và bulkhead

Một slow stage có thể có:

- 2 worker đang gọi API.
- 6 request chờ trong queue.
- Tổng outstanding tối đa 8 request.

Khi đủ 8, stage không nhận thêm. Upstream phải chờ, giảm tốc, ghi durable backlog hoặc trả lỗi theo policy. Điều này giới hạn blast radius của dependency chậm.

### 8.2. Không nên queue quá sâu

Queue sâu có thể làm memory tăng và queue wait lớn. Nếu latency budget chỉ 500 ms nhưng queue đã tạo thời gian chờ vài giây, tăng capacity chỉ khiến hệ thống giữ nhiều công việc đã quá hạn. Hãy chọn capacity theo cả memory budget và latency budget.

## 9. Ordering, partitioning và semantics

Tách operator có thể thay đổi thứ tự hoàn tất:

```text
Input order:       A, B, C
Completion order:  B, C, A
```

Nếu downstream cần thứ tự toàn cục, cần sequence number và reorder buffer hoặc một stage tuần tự để phát kết quả theo thứ tự. Reorder buffer cũng phải bounded vì một task đầu chuỗi chậm có thể khiến các kết quả sau phải chờ.

Nhiều hệ thống chỉ cần bảo toàn thứ tự theo key:

- Các event cùng account được xử lý theo sequence.
- Các account khác nhau được xử lý song song.
- Sink dùng version để từ chối update cũ đến sau update mới.

Partition theo key giúp đạt điều này nếu mọi event cùng key được định tuyến ổn định và chỉ có một owner hợp lệ tại một thời điểm.

### 9.1. Side effect và retry

Nếu operator gọi API thanh toán hoặc ghi dữ liệu, retry có thể lặp side effect. Cần:

- Idempotency key cho logical operation.
- Version/sequence để ngăn ghi đè cũ.
- Timeout và retry budget.
- Xác định commit/ACK ở thời điểm nào.
- Cancellation không được hiểu là rollback một side effect đã gửi.

Tách stage không tự bảo đảm exactly-once. Nó chỉ thay đổi topology và concurrency; semantics của side effect vẫn phải được thiết kế riêng.

## 10. Tối ưu hóa operator mà không tách quá mức

Mỗi ranh giới stage có chi phí:

- Queue enqueue/dequeue.
- Context switch và scheduling.
- Serialize/deserialize nếu qua process hoặc network.
- Copy payload và tăng memory pressure.
- Coordination, metrics và tracing.
- Tăng latency do handoff.

Các operator nhỏ, rẻ và luôn chạy cùng nhau có thể **fuse** thành một stage để giảm overhead:

```mermaid
flowchart LR
    A["Map"] --> B["Filter"] --> C["Project"]
    D["Fused operator"]
    A -. "combine" .-> D
    B -. "combine" .-> D
    C -. "combine" .-> D
```

Ngược lại, cần tách khi:

- Một operator chậm hoặc có latency biến động lớn.
- CPU-bound và I/O-bound cần pool khác nhau.
- Cần giới hạn concurrency của dependency.
- Nhánh optional cần failure isolation.
- Stage có scale profile khác nhau.
- Cần quan sát hoặc áp dụng retry/timeout độc lập.

Mục tiêu là chọn số ranh giới vừa đủ để điều phối tài nguyên, không phải tối đa hóa số operator.

## 11. Ví dụ Java: tách CPU stage và slow I/O stage

Ví dụ Java 17 dưới đây dùng hai executor riêng:

- CPU stage có 4 worker để biến đổi dữ liệu.
- Slow I/O stage có 2 worker và queue hữu hạn 6 phần tử.
- Semaphore giới hạn tổng công việc đang tồn tại trong pipeline ở mức 8.
- Producer chỉ tiếp tục gửi khi có permit; permit được trả sau khi slow stage hoàn tất.

Nhờ đó, producer bị backpressure khi pipeline đầy, trong khi CPU worker không phải chờ bằng cách block trực tiếp trên API chậm. Slow I/O có pool riêng nên không chiếm worker của CPU stage.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class OperatorIsolationDemo {
    record Event(int id, String customerId, long amountCents) {}

    record EnrichedEvent(
            int id,
            String customerId,
            long amountCents,
            long score
    ) {}

    private static final AtomicInteger threadNumber =
            new AtomicInteger();
    private static final AtomicInteger completed =
            new AtomicInteger();

    private static ThreadFactory namedFactory(String prefix) {
        return task -> new Thread(
                task, prefix + "-" + threadNumber.incrementAndGet());
    }

    private static final ThreadPoolExecutor CPU_POOL =
            new ThreadPoolExecutor(
                    4, 4, 0, TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<>(8),
                    namedFactory("cpu"),
                    new ThreadPoolExecutor.AbortPolicy());

    private static final ThreadPoolExecutor SLOW_IO_POOL =
            new ThreadPoolExecutor(
                    2, 2, 0, TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<>(6),
                    namedFactory("slow-io"),
                    new ThreadPoolExecutor.AbortPolicy());

    // At most 8 jobs exist across both stages (running or queued).
    private static final Semaphore PIPELINE_SLOTS =
            new Semaphore(8);

    private static EnrichedEvent cpuTransform(Event event) {
        long score = 0;
        for (int i = 0; i < 20_000; i++) {
            score += (event.amountCents() + i) % 97;
        }
        return new EnrichedEvent(
                event.id(),
                event.customerId(),
                event.amountCents(),
                score);
    }

    private static void slowIo(EnrichedEvent event) {
        try {
            // Replace with an actual bounded API/database call.
            Thread.sleep(80);
            completed.incrementAndGet();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new CompletionException(ex);
        }
    }

    private static CompletableFuture<Void> submit(Event event)
            throws InterruptedException {
        PIPELINE_SLOTS.acquire();
        try {
            return CompletableFuture
                    .supplyAsync(
                            () -> cpuTransform(event), CPU_POOL)
                    .thenAcceptAsync(
                            OperatorIsolationDemo::slowIo, SLOW_IO_POOL)
                    .whenComplete(
                            (ignored, error) -> PIPELINE_SLOTS.release());
        } catch (RuntimeException ex) {
            PIPELINE_SLOTS.release();
            throw ex;
        }
    }

    public static void main(String[] args) throws InterruptedException {
        List<Event> events = new ArrayList<>();
        for (int i = 1; i <= 24; i++) {
            events.add(new Event(
                    i, "customer-" + (i % 4), i * 1_000L));
        }

        List<CompletableFuture<Void>> futures = new ArrayList<>();
        try {
            for (Event event : events) {
                // Blocks the producer when all 8 pipeline slots are occupied.
                futures.add(submit(event));
            }

            CompletableFuture.allOf(
                    futures.toArray(CompletableFuture[]::new)).join();
        } finally {
            CPU_POOL.shutdown();
            SLOW_IO_POOL.shutdown();
            CPU_POOL.awaitTermination(10, TimeUnit.SECONDS);
            SLOW_IO_POOL.awaitTermination(10, TimeUnit.SECONDS);
        }

        System.out.println("completed=" + completed.get());
        System.out.println("pipelineSlotsAvailable="
                + PIPELINE_SLOTS.availablePermits());
    }
}
```

Lưu thành `OperatorIsolationDemo.java`, biên dịch và chạy trên JDK 17+:

```text
javac OperatorIsolationDemo.java
java OperatorIsolationDemo
```

Kết quả khi mọi tác vụ hoàn tất thành công:

```text
completed=24
pipelineSlotsAvailable=8
```

Thứ tự thực thi và thời gian hoàn tất của từng event không cố định vì hai stage chạy song song. Số event hoàn tất và số permit được trả lại sau khi pipeline kết thúc là các giá trị có thể kiểm tra ổn định.

### Phân tích ví dụ

- `CPU_POOL` và `SLOW_IO_POOL` tách biệt nên I/O chậm không chiếm CPU worker.
- Queue của slow stage có 6 slot; cộng 2 worker đang chạy tạo capacity 8.
- `PIPELINE_SLOTS` giới hạn tổng job đang chạy hoặc chờ qua cả hai stage ở mức 8.
- Producer gọi `acquire()` trước khi submit; khi đủ 8 job, producer chờ cho đến khi một job hoàn tất.
- `whenComplete` trả permit cả khi stage hoàn tất bình thường hoặc exceptional.
- Queue hữu hạn và semaphore giúp tránh tích lũy vô hạn công việc trong heap.

Đây là ví dụ trong một JVM, không phải distributed flow-control protocol. Trong production cần bổ sung timeout cho API, retry có giới hạn, metrics theo stage, cancellation, graceful shutdown và idempotency cho side effect. Nếu slow stage có nhiều dependency với quota khác nhau, mỗi dependency cần concurrency budget riêng.

## 12. Quan sát từng stage sau khi tách

Sau khi tách, cần đo riêng từng stage để biết bottleneck đã dịch chuyển hay chưa:

| Metric | Ý nghĩa |
| --- | --- |
| `operator_input_rate` | Tốc độ event đi vào stage |
| `operator_output_rate` | Tốc độ event hoàn tất stage |
| `operator_service_time` | Thời gian xử lý bên trong stage |
| `operator_queue_depth` | Số event đang chờ |
| `operator_queue_wait` | Thời gian chờ trước khi chạy |
| `operator_active_workers` | Số worker đang hoạt động |
| `operator_rejected_total` | Số task bị từ chối |
| `operator_error_total` | Số lỗi theo stage |
| `operator_timeout_total` | Số timeout |
| `operator_in_flight` | Số task đang chạy/chờ theo scope |
| `backpressure_time` | Thời gian producer bị điều tiết |
| `downstream_latency` | Độ trễ dependency ngoài |

### Cách đọc metric

- Queue stage tăng liên tục, active workers luôn đạt giới hạn: stage có thể thiếu capacity.
- Service time tăng nhưng queue nhỏ: dependency hoặc logic bên trong đang chậm.
- CPU thấp, I/O pool đầy: có thể đang chờ dependency ngoài.
- CPU cao và queue tăng ở CPU stage: cần profile thuật toán hoặc tăng worker trong giới hạn core.
- Queue giảm nhưng end-to-end latency vẫn tăng: kiểm tra queue wait ở các stage khác, retry và fan-in.
- Sau khi scale một stage, bottleneck có thể chuyển sang stage kế tiếp; cần đo lại toàn graph.

Không nên dùng nhãn metric có cardinality cao như từng order ID hoặc customer ID. Dùng operator name, partition, tenant tier hoặc dependency class; truy vết event cụ thể bằng log/trace.

## 13. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Tăng worker cho mọi stage | Tranh chấp CPU, connection và memory | Đo capacity từng stage rồi chỉ scale bottleneck |
| Dùng chung một pool cho CPU và I/O | Task chậm chiếm worker của task nhanh | Bulkhead bằng executor riêng |
| Tách stage nhưng dùng unbounded queue | Backlog và heap tăng không giới hạn | Bounded queue và backpressure |
| Tăng queue để che bottleneck | Latency tăng nhưng throughput không đổi | Tăng service capacity hoặc giảm arrival rate |
| Chia stateful operator tùy tiện | State trùng, mất update hoặc kết quả sai | Partition theo key và quản lý state ownership |
| Fan-out không giới hạn | Số child task bùng nổ | Semaphore, bounded fan-out hoặc batch |
| Không xét ordering | Kết quả hoàn tất sai thứ tự nghiệp vụ | Sequence, per-key ordering hoặc reorder stage |
| Retry không idempotent | Side effect bị lặp | Idempotency key và version |
| Quá nhiều ranh giới async | Queue/scheduling overhead và latency tăng | Fuse các operator nhỏ, rẻ và luôn đi cùng nhau |
| Không đo từng stage | Bottleneck chỉ chuyển vị trí mà không được nhận ra | Metrics và trace theo operator |

## 14. Bài tập áp dụng

### Bài 1 — Xác định bottleneck

Một pipeline có Validate 3 ms, API enrichment 150 ms, Transform 5 ms và DB write 40 ms. Nếu mỗi stage chỉ có một worker, stage nào có capacity thấp nhất?

**Gợi ý:** API enrichment có service time lớn nhất và capacity xấp xỉ 6,7 event/s với một worker, giả sử không có overlap nội bộ.

### Bài 2 — Tăng parallelism

API enrichment có giới hạn 100 request đồng thời từ nhà cung cấp. Có nên tăng pool từ 100 lên 300 worker để tăng throughput không?

**Gợi ý:** Không nếu quota vẫn là 100. Cần giữ concurrency budget phù hợp; thêm worker chỉ tạo thêm request chờ hoặc lỗi quota.

### Bài 3 — Stateless hay stateful?

Một operator chuẩn hóa JSON có thể nhân bản dễ dàng. Một operator tính tổng theo accountId thì cần điều kiện gì trước khi nhân bản?

**Gợi ý:** Partition theo accountId để mọi event cùng key đến đúng owner, hoặc dùng state store/atomic update và quy tắc merge phù hợp.

### Bài 4 — Chọn queue capacity

Slow stage có 2 worker, queue 6 phần tử. Tổng outstanding tối đa của stage là bao nhiêu nếu không có prefetch khác?

**Gợi ý:** 8 (2 active + 6 queued). Khi đầy cần backpressure/reject/spill theo hợp đồng.

### Bài 5 — Ordering sau fan-out

Input A, B, C được xử lý song song và hoàn tất B, C, A. Downstream cần thứ tự ban đầu. Cần thêm cơ chế gì?

**Gợi ý:** Gắn sequence number và reorder buffer bounded; hoặc partition/serialize theo phạm vi cần bảo toàn thứ tự.

### Bài 6 — Tách nhánh optional

Đơn hàng đã được commit nhưng analytics service đang chậm. Có nên giữ request tạo đơn chờ analytics hoàn tất không?

**Gợi ý:** Nếu analytics không thuộc điều kiện thành công của đơn hàng, có thể ghi event bền vững và xử lý bất đồng bộ. Cần định nghĩa retry, observability và semantics eventual consistency.

## 15. Checklist tách operator

Trước khi thay đổi graph, hãy xác định:

1. Stage nào đang giới hạn throughput hoặc tạo p95/p99 latency cao?
2. Bottleneck là CPU, I/O, lock, queue, state hay dependency ngoài?
3. Có thể nhân bản operator stateless không?
4. Nếu stateful, partition key và state ownership được bảo đảm thế nào?
5. Có nên tách CPU-bound và I/O-bound thành executor riêng?
6. Ranh giới mới có cần bounded queue và capacity bao nhiêu?
7. Backpressure/overflow policy là block, reject, drop hay durable spill?
8. Ordering cần bảo toàn toàn cục hay chỉ theo key?
9. Fan-out/fan-in có giới hạn và timeout không?
10. Retry, cancellation và side effect có idempotent không?
11. Có cần fuse các operator nhỏ để giảm handoff overhead?
12. Metric nào chứng minh throughput tăng và latency giảm mà không tăng lỗi?

## 16. Tổng kết

**Tách toán tử** giúp tăng parallelism bằng cách nhân bản công việc độc lập hoặc chia operator lớn thành các stage có tài nguyên thực thi riêng. **Cô lập nút chậm** bằng executor riêng, bounded queue và giới hạn concurrency giúp một dependency chậm không chiếm toàn bộ worker của pipeline.

Hãy bắt đầu từ metric từng stage, xác định bottleneck thực sự, rồi chọn cách partition hoặc ranh giới bất đồng bộ phù hợp. Stateless operator thường dễ nhân bản; stateful operator cần key partitioning và state ownership. Queue phải hữu hạn, backpressure phải có chủ đích, và ordering/retry/side effect phải giữ đúng semantics.

Tách quá ít có thể khiến nút chậm kéo cả pipeline xuống; tách quá nhiều tạo overhead và làm graph khó vận hành. Một graph tốt cân bằng **parallelism, isolation, state correctness và chi phí điều phối**.
