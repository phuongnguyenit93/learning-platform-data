# Cân bằng hạt công việc với chi phí điều phối

Trong dataflow, một phép biến đổi có thể được chia thành nhiều task nhỏ để chạy song song. Tuy nhiên, tạo task, đưa vào queue, lập lịch, chuyển context, truyền metadata, đồng bộ và thu gom kết quả đều tốn chi phí. Nếu task quá nhỏ, runtime dành nhiều thời gian điều phối hơn xử lý dữ liệu. Nếu task quá lớn, số task song song không đủ, worker bị nhàn rỗi và một task chậm có thể kéo dài toàn pipeline.

**Hạt công việc (work granularity)** là lượng công việc được gom vào một đơn vị lập lịch: một record, một batch, một partition, một window hoặc một đoạn dữ liệu. Thiết kế tốt cân bằng chi phí cố định cho mỗi task với khả năng chia tải, độ trễ, memory và khả năng hủy/retry.

Bài này thuộc chương **Hiệu năng** của module `DATAFLOW_PROGRAMMING`. Ta sẽ xây dựng mô hình chi phí, chọn kích thước batch/chunk, phân biệt CPU-bound với I/O-bound, xử lý skew và backpressure, sau đó áp dụng bằng Java executor, `ForkJoinPool` và `CompletableFuture`.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích trade-off giữa task nhỏ và task lớn trong dataflow.
2. Ước lượng scheduling/coordination overhead và tỷ lệ chi phí trên mỗi task.
3. Chọn batch/chunk size theo compute cost, số worker, skew và latency budget.
4. Phân biệt batching để giảm overhead với parallelism để tăng capacity.
5. Sử dụng work stealing và bounded executor phù hợp với loại workload.
6. Nhận diện oversubscription, nested parallelism, false sharing và head-of-line blocking.
7. Điều chỉnh granularity dựa trên throughput, tail latency, queue depth và memory.
8. Benchmark các mức granularity bằng phép đo đáng tin cậy.

## 1. Hạt công việc là gì?

Một graph có thể chia input thành các đơn vị xử lý khác nhau:

```mermaid
flowchart LR
    S["Input stream"] --> P["Partition / batch"]
    P --> T1["Task 1"]
    P --> T2["Task 2"]
    P --> T3["Task 3"]
    T1 --> M["Merge results"]
    T2 --> M
    T3 --> M
    M --> K["Sink"]
```

Granularity mô tả kích thước của task, không phải số lượng worker. Một pool có 8 worker vẫn có thể xử lý hàng triệu task nhỏ hoặc vài task lớn. Hai cấu hình có cùng worker count nhưng granularity khác nhau có thể cho throughput và latency rất khác.

### Các mức granularity thường gặp

| Mức | Đơn vị task | Ví dụ |
| --- | --- | --- |
| Per-record | Một record | Validate một event, tính một dòng. |
| Micro-batch | Một nhóm nhỏ record | Xử lý 100–1.000 event mỗi task. |
| Batch | Một nhóm lớn record | Ghi 10.000 dòng theo một transaction/bulk request. |
| Partition | Một phân vùng dữ liệu | Một worker xử lý một Kafka partition hoặc key range. |
| Window | Một khoảng event-time | Aggregate toàn bộ event trong cửa sổ 1 phút. |
| Stage/task bundle | Một chuỗi operator được gom | Deserialize → validate → transform trong một task. |

Không có mức granularity tối ưu chung. Một record có thể rất rẻ khi chỉ tăng counter nhưng rất đắt khi gọi remote API; cùng một batch size có thể hợp lý cho CPU transform nhưng quá lớn cho database write.

### Granularity khác với parallelism và concurrency

- **Granularity:** mỗi task làm bao nhiêu công việc.
- **Parallelism:** có bao nhiêu task có thể thực thi đồng thời.
- **Concurrency:** có bao nhiêu operation đang tồn tại/in-flight, kể cả operation đang chờ I/O.
- **Batch size:** số record được gom vào một lần xử lý hoặc I/O; thường liên quan granularity nhưng không nhất thiết giống hệt task scheduling unit.

Có thể tăng concurrency mà không tăng CPU parallelism, ví dụ nhiều HTTP request đang chờ response. Cũng có thể giảm task count bằng batching mà vẫn giữ nhiều batch chạy song song.

## 2. Hai cực: quá mịn và quá thô

### Task quá mịn

Một task cho mỗi record tạo ra nhiều đơn vị scheduling. Điều này có lợi khi mỗi record có thời gian xử lý rất khác nhau, nhưng overhead có thể lấn át computation:

- Nhiều lần submit/poll/complete future.
- Queue node, task object, callback và metadata allocation tăng.
- Nhiều synchronization/atomic operation và context switching.
- Trace/log/metrics per-task có thể tốn đáng kể.
- Merge kết quả và quản lý cancellation/retry có thêm chi phí.

### Task quá thô

Gom quá nhiều record vào một task làm giảm số task có thể phân phối:

- Số task ít hơn worker khiến CPU không được sử dụng hết.
- Task dài nhất quyết định thời gian hoàn tất toàn bộ batch (straggler).
- Một task giữ nhiều dữ liệu, tăng memory footprint và GC pressure.
- Cancellation/retry phải chờ hoặc lặp lại cả batch lớn.
- Latency của record đầu tiên tăng nếu phải chờ batch đủ đầy.

### Hình dung trade-off

```mermaid
flowchart TB
    A["Task quá mịn"] --> B["Nhiều task / scheduling overhead cao"]
    B --> C["CPU tốn cho điều phối"]
    D["Task quá thô"] --> E["Ít task / load balance kém"]
    E --> F["Worker nhàn rỗi, straggler kéo dài"]
    G["Granularity phù hợp"] --> H["Đủ task để phân phối"]
    H --> I["Overhead nhỏ so với computation"]
```

## 3. Mô hình chi phí đơn giản

Giả sử có `N` record, mỗi record tốn trung bình `c` đơn vị thời gian compute. Mỗi task có chi phí điều phối cố định `h` (submit, scheduling, bookkeeping, completion). Nếu gom `g` record vào một task, số task là:

\[
M = \left\lceil \frac{N}{g} \right\rceil
\]

Tổng công việc hữu ích là xấp xỉ `N × c`; tổng scheduling overhead là:

\[
H = M \times h \approx \frac{N}{g}h
\]

Tỷ lệ overhead trên mỗi batch so với compute:

\[
r = \frac{h}{g c + h}
\]

Khi `g` tăng, overhead tỷ lệ giảm. Nhưng số task `M` cũng giảm, nên nếu `M` không đủ lớn để lấp đầy worker và cân bằng tải, parallel efficiency giảm.

### Chọn g theo overhead budget

Nếu muốn overhead không vượt quá tỷ lệ `ε` của tổng thời gian mỗi task, từ:

\[
\frac{h}{g c + h} \leq \varepsilon
\]

suy ra:

\[
g \geq \frac{h(1-\varepsilon)}{\varepsilon c}
\]

Đây chỉ là điểm khởi đầu. `h` và `c` phải đo trên runtime/workload thực tế; cache, allocation, serialization, contention và task scheduling không luôn là chi phí cố định. Công thức cũng chưa tính skew, queue wait, memory và latency budget.

## 4. Số task cần đủ để lấp đầy worker và cân bằng tải

Giả sử có `P` worker và `M` task độc lập. Nếu `M < P`, ít nhất `P - M` worker không có task để chạy. Nếu `M = P`, mỗi worker chỉ nhận một task; một task chậm sẽ trở thành straggler mà scheduler không còn task khác để giao cho worker rảnh.

Trong thực tế, thường tạo nhiều task hơn worker để scheduler có cơ hội phân phối lại khi task có thời gian chạy khác nhau. Một heuristic khởi đầu là vài task trên mỗi worker (ví dụ 2–8), sau đó benchmark. Đây không phải quy tắc cứng: workload đồng đều có thể cần ít task hơn; workload skew mạnh hoặc task có thời lượng biến thiên có thể cần nhiều task nhỏ hơn.

### Giới hạn dưới của thời gian thực thi

Với tổng computation hữu ích `W = N × c`, `P` worker và overhead `H`, thời gian thực thi lý tưởng không thể nhỏ hơn:

\[
T_P \geq \max\left(\frac{W}{P},\; T_{critical}\right)
\]

`T_critical` là thời gian của đường phụ thuộc dài nhất. Với task chunk độc lập có kích thước gần `g`, straggler có thể làm makespan tiến gần `g × c` cộng overhead. Vì vậy, chia task đủ nhỏ giúp scheduler lấp worker rảnh và giảm tác động của chunk chậm, nhưng chia quá nhỏ lại làm `H` tăng.

Một ước lượng thô cho thời gian song song là:

\[
T_P \approx \max\left(\frac{N c + M h}{P},\; T_{critical}\right) + T_{imbalance}
\]

`T_imbalance` biểu diễn thời gian dư do task duration không đều, worker idle và scheduling không hoàn hảo. Công thức chỉ dùng để suy luận xu hướng; trong runtime thực tế, overhead có thể chồng lấp với computation và không hoàn toàn tuyến tính.

### Amdahl's Law và phần tuần tự

Ngay cả khi granularity tốt, phần tuần tự của graph giới hạn speedup. Nếu tỷ lệ công việc tuần tự là `s`, speedup tối đa trên `P` worker theo Amdahl:

\[
Speedup(P) \leq \frac{1}{s + \frac{1-s}{P}}
\]

Nếu một stage merge, global lock hoặc sink commit chỉ chạy tuần tự, tăng số task upstream không thể vượt giới hạn đó. Hãy đo từng stage và critical path trước khi tăng parallelism.

## 5. Batching: giảm overhead mà vẫn giữ khả năng phân phối

Batching gom nhiều record vào một lần gọi xử lý hoặc I/O để chia sẻ chi phí cố định như network round trip, transaction setup, serialization header và scheduler submission.

### Lợi ích

- Ít task/future hơn cho cùng số record.
- Amortize chi phí kết nối, protocol, transaction và syscall.
- Tăng hiệu quả vectorization/compression và bulk API.
- Giảm số lần đồng bộ hoặc commit.

### Chi phí

- Phải chờ đủ batch hoặc hết flush interval, làm tăng latency record đầu tiên.
- Batch lớn giữ nhiều payload trong memory và có thể tăng GC.
- Một lỗi có thể làm cả batch thất bại; cần xác định partial failure và retry granularity.
- Một batch lớn có thể tạo straggler và giảm khả năng load balancing.

### Batch size và flush interval

Một batch thường được flush khi đạt một trong hai điều kiện:

```mermaid
flowchart TD
    A["Record arrives"] --> B["Add to batch"]
    B --> C{"Batch size reached?"}
    C -->|"Yes"| F["Flush batch"]
    C -->|"No"| D{"Flush timer expired?"}
    D -->|"Yes"| F
    D -->|"No"| B
    F --> G["Submit / write / process"]
```

Chọn cả `maxBatchSize` và `maxWaitTime`. Size bảo vệ throughput; time bảo vệ latency khi traffic thấp. Với burst traffic, cần thêm giới hạn bytes vì 1.000 record nhỏ khác xa 1.000 payload lớn.

### Ví dụ ước lượng amortization

Giả sử một lần ghi database có overhead cố định 4 ms và mỗi record cần 0,05 ms công việc riêng. Ghi từng record tốn khoảng 4,05 ms/record. Batch 100 record có tổng chi phí gần `4 + 100 × 0,05 = 9 ms`, tương đương 0,09 ms/record, nếu driver và database thật sự hỗ trợ bulk write hiệu quả.

Con số trên chỉ minh họa; batch lớn có thể làm tăng lock duration, transaction log pressure, packet size và tail latency. Cần đo ở database thực và kiểm tra giới hạn request.

### Batch size không nhất thiết bằng task granularity

Một batch I/O có thể được tạo bởi nhiều task transform song song; ngược lại một task có thể xử lý nhiều batch nhỏ. Tách hai khái niệm giúp tuning độc lập:

- **Compute chunk size:** số record một task CPU xử lý trước khi trả kết quả.
- **I/O batch size:** số record gửi trong một request/transaction.
- **Flush interval:** thời gian tối đa một record chờ trong buffer trước khi gửi.

## 6. Chọn granularity theo loại workload

### CPU-bound

CPU-bound task chủ yếu tính toán. Mục tiêu là giữ các core hữu ích bận nhưng không tạo scheduling overhead và contention quá lớn.

- Chunk đủ lớn để compute time vượt đáng kể task overhead.
- Có nhiều chunk hơn worker để cân bằng khi thời lượng task khác nhau.
- Tránh tạo task lồng nhau không cần thiết hoặc submit một future cho từng phép toán rất nhỏ.
- Đo allocation và cache locality; task nhỏ không tự động nhanh hơn nếu truy cập dữ liệu rời rạc.
- Với workload thuần CPU, bắt đầu từ parallelism gần số CPU quota thực tế rồi đo.

### I/O-bound

I/O-bound task dành nhiều thời gian chờ database, network hoặc file. Tăng số operation in-flight có thể che latency, nhưng không làm downstream capacity tăng vô hạn.

- Chọn concurrency theo connection pool, rate limit và capacity của dependency.
- Batch request nếu API hỗ trợ và semantics cho phép.
- Đặt timeout, cancellation và retry budget; task lớn không nên giữ nhiều request cùng lúc vô thời hạn.
- Dùng executor riêng cho blocking I/O hoặc API non-blocking; không để blocking task chiếm worker cần cho CPU stage.
- Theo dõi queue wait, in-flight, pool pending và remote latency.

### Mixed workload

Nếu một task vừa parse/transform CPU-bound vừa gọi blocking I/O, nó có thể chiếm worker CPU trong lúc chờ. Tách graph thành stage CPU và I/O với executor/capacity riêng giúp tuning độc lập, nhưng cần tính chi phí queue handoff và serialization giữa stage.

| Workload | Granularity thường khởi đầu | Ràng buộc quan trọng |
| --- | --- | --- |
| CPU transform đồng đều | Chunk vừa/lớn, nhiều chunk hơn worker | CPU quota, cache locality, task overhead. |
| CPU transform skew mạnh | Chunk nhỏ hơn và work stealing | Straggler, partition/key skew. |
| Database bulk write | Batch I/O vừa phải | Transaction size, pool, lock, max packet. |
| HTTP fan-out | Request/batch có concurrency giới hạn | Rate limit, timeout, downstream capacity. |
| Event per-key state | Task/partition theo key hoặc shard | Ordering, state ownership và hot key. |
| Window aggregation | Task theo key/window/partition | State size, window close, watermark. |

## 7. Work stealing và scheduler

Một scheduler đơn giản có thể đưa mọi task vào một global queue. Khi nhiều worker cùng push/poll queue, contention trên queue có thể trở thành bottleneck. Work stealing giảm contention bằng cách cho worker lấy task từ queue cục bộ của mình; worker rảnh có thể steal task từ worker khác.

`ForkJoinPool` của Java sử dụng work-stealing scheduler và phù hợp với task có thể chia nhỏ đệ quy thành các subtask CPU-bound.

`parallelStream()` cũng dùng cơ chế parallel execution và mặc định thường dựa trên common `ForkJoinPool`. Tránh gọi blocking I/O trong parallel stream hoặc lồng nhiều lớp parallelism mà không kiểm soát; chúng có thể tranh worker với các tác vụ khác trong JVM. Khi cần executor/capacity riêng, dùng API cho phép chỉ định executor hoặc xây dựng pipeline có ownership rõ.

```mermaid
flowchart LR
    subgraph W1["Worker 1"]
      Q1["Local deque: A, B, C"]
    end
    subgraph W2["Worker 2"]
      Q2["Local deque: D"]
    end
    subgraph W3["Worker 3"]
      Q3["Local deque: empty"]
    end
    Q3 -. "steal task" .-> Q1
```

### Khi work stealing hữu ích

- Task có thể chia nhỏ độc lập.
- Thời gian xử lý mỗi task không đồng đều.
- Có nhiều task nhỏ hơn số worker để scheduler phân phối lại.
- Chi phí steal thấp hơn chi phí worker bị idle chờ một task lớn.

### Khi work stealing không giải quyết được vấn đề

- Một task lớn không thể split: không worker nào steal được phần bên trong.
- Task đang block lâu trên I/O hoặc lock; pool có thể hết worker hữu ích.
- Tất cả task cùng tranh một lock, hot key hoặc remote service; phân phối lại không tăng capacity.
- Task quá nhỏ khiến overhead queue/steal lớn.

### Blocking trong ForkJoinPool

`ForkJoinPool` được tối ưu cho task fork/join ngắn và có thể chia nhỏ. Blocking I/O tùy tiện trong worker có thể làm giảm parallelism hữu ích. Nếu buộc phải block, cân nhắc tách sang executor I/O chuyên dụng hoặc dùng `ForkJoinPool.ManagedBlocker` trong trường hợp phù hợp; không mặc định pool sẽ bù worker cho mọi loại blocking.

## 8. Partitioning, skew và straggler

Granularity chỉ hiệu quả nếu công việc được chia tương đối cân bằng. Một partition/key nóng có thể chứa phần lớn dữ liệu; nhiều task nhỏ ở partition rỗng không bù được task nóng.

### Dấu hiệu skew

- Một số partition lag tăng trong khi partition khác gần như rỗng.
- Worker utilization lệch lớn.
- P50 task duration thấp nhưng p99 rất cao.
- Một key/tenant chiếm phần lớn state hoặc request.
- Stage cuối chờ một task straggler trước khi merge/emit.

### Cách giảm skew

- Chia partition lớn thành subrange hoặc shard phụ khi semantics cho phép.
- Dùng two-stage aggregation: local combine rồi global merge.
- Tách hot key và xử lý bằng chiến lược chuyên biệt.
- Đặt giới hạn state/window và kiểm tra cardinality key.
- Cho scheduler nhiều chunk độc lập thay vì một task cho mỗi partition lớn.

Không thể tùy tiện chia một key thành nhiều shard nếu thứ tự hoặc state transition của key phải tuần tự. Khi cần, thêm local aggregation rồi merge theo một quy tắc associative/commutative đã được chứng minh.

## 9. Ví dụ Java: chia nhỏ CPU work bằng ForkJoinPool

Ví dụ sau tính tổng mảng số nguyên. `threshold` quyết định một task xử lý trực tiếp bao nhiêu phần tử trước khi chia đôi. Threshold quá nhỏ tạo nhiều `RecursiveTask`; threshold quá lớn làm giảm khả năng cân bằng giữa worker.

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;

public class GranularitySum {
    static final class SumTask extends RecursiveTask<Long> {
        private final long[] values;
        private final int start;
        private final int end;
        private final int threshold;

        SumTask(long[] values, int start, int end, int threshold) {
            this.values = values;
            this.start = start;
            this.end = end;
            this.threshold = threshold;
        }

        @Override
        protected Long compute() {
            int length = end - start;
            if (length <= threshold) {
                long sum = 0;
                for (int i = start; i < end; i++) {
                    sum += values[i];
                }
                return sum;
            }

            int middle = start + length / 2;
            SumTask left = new SumTask(values, start, middle, threshold);
            SumTask right = new SumTask(values, middle, end, threshold);
            left.fork();
            long rightResult = right.compute();
            long leftResult = left.join();
            return leftResult + rightResult;
        }
    }

    public static long sum(long[] values, int threshold, int parallelism) {
        if (threshold <= 0) throw new IllegalArgumentException("threshold must be positive");
        ForkJoinPool pool = new ForkJoinPool(parallelism);
        try {
            return pool.invoke(new SumTask(values, 0, values.length, threshold));
        } finally {
            pool.shutdown();
        }
    }
}
```

`left.fork()` đưa một nhánh vào scheduler; worker hiện tại xử lý nhánh còn lại bằng `compute()` rồi mới `join()` nhánh đã fork. Cách này giúp giảm số lần fork và giữ worker bận với công việc hữu ích. Với phép cộng `long`, cần đảm bảo tổng không overflow; ví dụ chỉ tập trung minh họa granularity.

### Chọn threshold

- Threshold quá thấp: task count tăng nhanh, overhead tạo/queue/steal/merge tăng.
- Threshold quá cao: số task ít, worker có thể idle và straggler kéo dài.
- Threshold phù hợp: mỗi leaf task đủ dài để amortize overhead nhưng vẫn có nhiều leaf task để phân phối cho pool.

Không lấy threshold của ví dụ làm giá trị production mặc định. Chọn theo benchmark với kích thước dữ liệu, CPU quota, JVM và workload thật.

## 10. Ví dụ Java: gom record thành batch trước khi submit

Đối với một stage xử lý record độc lập, tạo một `CompletableFuture` cho từng record có thể tạo lượng task/callback lớn. Có thể gom record thành chunk rồi submit một future cho mỗi chunk:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;

public class BatchProcessor {
    record Event(String id, long value) {}
    record Result(String id, long doubled) {}

    static Result transform(Event event) {
        return new Result(event.id(), event.value() * 2);
    }

    static List<Result> process(List<Event> events, int batchSize, Executor executor) {
        if (batchSize <= 0) throw new IllegalArgumentException("batchSize must be positive");

        List<CompletableFuture<List<Result>>> tasks = new ArrayList<>();
        for (int from = 0; from < events.size(); from += batchSize) {
            int start = from;
            int end = Math.min(from + batchSize, events.size());
            List<Event> batch = List.copyOf(events.subList(start, end));

            tasks.add(CompletableFuture.supplyAsync(
                    () -> batch.stream().map(BatchProcessor::transform).toList(),
                    executor));
        }

        return tasks.stream()
                .map(CompletableFuture::join)
                .flatMap(List::stream)
                .toList();
    }
}
```

Ví dụ giữ thứ tự batch trong danh sách future và kết quả được flatten theo thứ tự đó. `List.copyOf` tạo snapshot list để source không thay đổi cấu trúc batch trong lúc task chạy; nếu phần tử mutable, cần immutable payload hoặc copy sâu theo contract.

Nếu một future thất bại, `join()` ném `CompletionException`; các batch khác đã submit vẫn có thể tiếp tục chạy. Production cần quy định batch nào được retry/cancel, cách thu thập partial result và cách tránh duplicate side effect ở sink.

### Giới hạn số batch in-flight

Ví dụ trên lưu một future cho mỗi batch; nếu input có hàng tỷ record, danh sách future và batch vẫn có thể quá lớn. Production nên dùng windowed submission hoặc bounded queue để chỉ giữ một số batch in-flight giới hạn. Khi queue đầy, producer cần block, giảm demand hoặc reject theo backpressure policy; không tạo một backlog vô hạn trong heap.

`List.copyOf` từ chối phần tử null. Ví dụ giả định mỗi event không null; nếu contract cho phép null, hãy validate/route null trước khi tạo batch thay vì để `NullPointerException` xuất hiện ở bước copy.

## 11. Điều chỉnh granularity theo latency và memory

Granularity ảnh hưởng không chỉ throughput mà còn thời gian chờ của record đầu tiên, tail latency và memory footprint.

### Latency do chờ batch

Nếu source phát trung bình `λ` record/giây và batch cần đủ `g` record, record đầu tiên có thể chờ gần `(g - 1) / λ` giây để batch đầy khi arrival đều. Flush timer giới hạn thời gian chờ tối đa, nhưng batch có thể được gửi khi chưa đủ size.

Với traffic thấp, batch lớn làm latency tăng dù throughput không bị giới hạn bởi CPU. Chọn `maxWaitTime` theo latency budget và đo p95/p99 thay vì chỉ đo average.

### Memory footprint

Ước lượng thô:

\[
Memory_{buffer} \approx B \times S
\]

Trong đó `B` là số record đang giữ trong queue/batch/in-flight và `S` là kích thước payload trung bình. Thực tế còn object overhead, wrapper, byte buffer, compressed/uncompressed copy và result đang chờ merge.

Nếu tăng batch size đồng thời tăng số batch in-flight, memory có thể tăng theo tích của hai yếu tố. Giới hạn cả batch size (record và bytes), queue capacity, concurrency và thời gian giữ batch.

## 12. Backpressure và bounded concurrency

Tuning granularity mà không giới hạn in-flight work có thể làm hiệu năng xấu đi. Nếu producer tạo task nhanh hơn consumer hoàn tất, queue và future list tăng liên tục; hệ thống có thể hết memory trước khi throughput cải thiện.

### Bounded queue

Một executor với queue không giới hạn thường che giấu overload: `submit` vẫn thành công nhưng task wait time tăng, memory tích lũy và latency p99 tăng mạnh. Queue hữu hạn làm overload lộ ra sớm để caller điều tiết.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        4,
        4,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(128),
        new ThreadPoolExecutor.CallerRunsPolicy());
```

`CallerRunsPolicy` có thể tạo backpressure bằng cách chạy task trên thread submit khi queue đầy. Điều này phù hợp với producer thread có thể chậm lại; không dùng tùy tiện nếu submit xảy ra trên event loop hoặc thread cần giữ latency thấp. Rejection policy phải được chọn theo execution context.

Lưu ý `CallerRunsPolicy` không chạy task mới khi executor đã shutdown; caller phải dừng admission và xử lý lifecycle/rejection rõ ràng, không coi handler này là bảo đảm task luôn được thực thi.

### Granularity và demand

Với Reactive Streams/Flow, demand có thể được cấp theo batch. Request quá nhỏ làm nhiều round trip/protocol callback; request quá lớn làm subscriber giữ nhiều item và tăng memory. Một subscriber có thể request theo số slot còn trống trong bounded buffer, sau đó request tiếp khi đã xử lý xong.

### Không tạo batch vô hạn

Các giới hạn cần đặt đồng thời:

- Max records trong batch.
- Max bytes trong batch.
- Max wait/flush interval.
- Max batches hoặc records in-flight.
- Max concurrent requests tới dependency.
- Retry budget và số record giữ trong retry queue.

Nếu bất kỳ giới hạn nào không có, overload có thể chỉ chuyển từ queue này sang queue khác.

## 13. Granularity cho retry, cancellation và failure

Task size cũng quyết định phạm vi retry và khả năng dừng công việc.

### Retry granularity

- Retry per-record giúp cô lập poison record nhưng có thể tăng request overhead.
- Retry per-batch giảm overhead nhưng một record lỗi có thể khiến cả batch chạy lại.
- Với partial batch commit, cần biết record nào đã commit để không lặp side effect.
- Idempotency key và sink upsert giúp retry an toàn hơn.

### Cancellation granularity

Task lớn có thể mất lâu mới kiểm tra cancellation; task nhỏ phản hồi nhanh hơn nhưng tăng overhead. Với CPU loop dài, có thể kiểm tra cancellation flag theo từng block/chunk thay vì mỗi phép toán.

### Failure isolation

Batch lớn mở rộng blast radius: một lỗi serialization hoặc validation có thể làm hỏng nhiều record. Có thể validate trước batch write, split batch khi nhận lỗi không xác định, hoặc route poison record sang DLQ. Không retry toàn batch vô hạn khi lỗi là permanent.

### Ordering

Nếu thứ tự theo key phải được giữ, có thể xử lý tuần tự trong từng key/partition nhưng chạy nhiều key/partition song song. Granularity phải tôn trọng state ownership và ordering contract; chia nhỏ một partition mà không có sequencing có thể làm đảo thứ tự.

## 14. Benchmark và đo lường

Không chọn batch size bằng cảm giác hoặc chỉ dựa vào một lần chạy `System.nanoTime()`. JVM có JIT compilation, warm-up, GC, CPU frequency scaling và background noise; benchmark cần đo nhiều lần và dùng cùng workload.

### Ma trận benchmark

So sánh ít nhất:

| Biến thể | Mục đích |
| --- | --- |
| Sequential loop | Baseline không có scheduling overhead. |
| Task per record | Đo overhead của granularity rất mịn. |
| Chunked tasks | Đo trade-off theo nhiều chunk size. |
| Batch I/O | Đo amortization của network/transaction. |
| Different parallelism | Tìm mức worker phù hợp CPU quota/dependency capacity. |

Chạy nhiều giá trị chunk/batch size theo cấp số nhân (ví dụ 1, 16, 64, 256, 1.024, 4.096) rồi tinh chỉnh quanh vùng tốt nhất. Dải thử phải phù hợp số record, compute cost và memory budget.

### Chỉ số cần đo

- Throughput: record/giây hoặc batch/giây.
- Latency p50/p95/p99 và batch fill wait.
- CPU utilization, CPU throttling và context switches.
- Allocation rate, heap occupancy, GC pause.
- Executor queue depth, task wait time và task run time.
- In-flight requests, connection pool pending và downstream latency.
- Error/retry/drop rate và thời gian recovery.

### JMH cho microbenchmark

Dùng JMH để đo các đoạn compute nhỏ, tránh tự viết vòng lặp benchmark thiếu warm-up/fork. Với end-to-end graph, cần load test/benchmark ở cấp hệ thống vì queue, connector, network và sink có thể chi phối kết quả. Dùng JFR/profiler để xác định CPU hot path và allocation thay vì chỉ nhìn throughput.

### Benchmark phải giữ semantics giống nhau

Khi so sánh các granularity, bảo đảm mọi biến thể:

- Xử lý cùng tập input và tạo cùng logical output.
- Có cùng delivery/retry guarantee.
- Không bỏ qua commit/flush ở một biến thể.
- Có cùng concurrency limit và resource budget.
- Tính cả thời gian submit, queue wait, merge và sink commit nếu các bước đó thuộc SLA.

Nếu một biến thể “nhanh hơn” vì bỏ validation, durability hoặc result collection, phép so sánh không có ý nghĩa.

## 15. Fusion và ranh giới scheduling

Trong một graph, mỗi operator có thể được thực thi như một task riêng hoặc nhiều operator liên tiếp được fuse vào cùng một task. Fusion giảm queue handoff, object allocation và scheduling overhead; tách stage giúp quan sát, scale và cô lập workload độc lập.

### Khi fusion có lợi

- Các operator nhẹ, stateless và cùng loại workload.
- Không cần buffer/async boundary giữa hai operator.
- Dữ liệu có thể đi trực tiếp qua function mà không serialize/deserialize.
- Stage handoff đang chiếm tỷ lệ đáng kể trong profile.

### Khi nên giữ boundary

- Hai stage có workload khác nhau (CPU-bound và blocking I/O).
- Cần buffer/backpressure hoặc retry riêng giữa các stage.
- Cần scale/partition độc lập hoặc isolation theo failure domain.
- Một stage có latency lớn và cần metric/trace riêng.

Fusion quá nhiều có thể tạo task dài và giảm khả năng scheduling lại; tách quá nhiều làm tăng handoff. Tối ưu ranh giới theo profile và yêu cầu vận hành, không fuse chỉ để giảm số node trong sơ đồ.

### Data locality

Chunk liên tiếp trong array hoặc partition thường tận dụng cache locality tốt hơn truy cập ngẫu nhiên. Tuy nhiên, nhiều worker ghi vào các biến nằm gần nhau có thể gây false sharing ở cache line dù biến logic độc lập. Dùng profiler/performance counter khi nghi ngờ; không padding dữ liệu một cách mặc định khi chưa đo.

## 16. Các lỗi tuning thường gặp

| Lỗi | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Tạo task cho từng phép toán rất nhỏ | Scheduling/queue/callback overhead lớn hơn compute | Gom thành chunk hoặc fuse operator nhẹ. |
| Gom toàn bộ input thành một task | Ít parallelism, memory lớn, straggler dài | Chia chunk và giữ đủ task để cân bằng worker. |
| Chọn batch chỉ theo throughput | Latency của record đầu tiên và p99 tăng | Kết hợp max size với flush interval và latency budget. |
| Queue không giới hạn | Backlog/heap tăng đến OOM | Bounded queue, admission control và backpressure. |
| Tăng worker khi downstream đã saturated | Thêm contention và request in-flight, downstream càng quá tải | Giới hạn concurrency theo capacity của dependency. |
| Dùng common pool cho blocking I/O | CPU task bị starvation | Executor riêng hoặc API non-blocking. |
| Nested parallelism | Oversubscription, context switching và contention | Chọn một tầng sở hữu parallelism hoặc đặt budget tổng. |
| Chỉ benchmark một chunk size | Dễ tối ưu nhầm theo một workload/sample | Quét nhiều mức và test dưới nhiều data distribution. |
| Bỏ qua skew | Một hot partition quyết định tail latency | Split/shard khi semantics cho phép; local combine rồi merge. |
| Retry cả batch dù chỉ một record lỗi | Tốn công và có thể duplicate side effect | Partial failure handling, idempotency và retry nhỏ hơn. |
| Fuse cả CPU và I/O stage | Blocking I/O giữ worker CPU | Giữ boundary hoặc tách executor theo workload. |
| Chỉ đo average | Không thấy straggler và tail latency | Theo dõi p95/p99, queue age và per-partition metrics. |

## 17. Quy trình chọn granularity

1. **Xác định workload:** CPU, I/O hay mixed; record size, compute cost và phân phối thời gian xử lý.
2. **Đặt SLA:** throughput, p95/p99 latency, cancellation response và recovery time.
3. **Đo baseline:** sequential và cấu hình hiện tại; tách compute time khỏi queue/scheduling/I/O wait.
4. **Ước lượng overhead:** đo chi phí task/future/queue/serialization và chọn chunk ban đầu để overhead nhỏ hơn budget.
5. **Đảm bảo đủ task:** có nhiều chunk độc lập hơn worker để cân bằng, nhưng không tạo queue vô hạn.
6. **Giới hạn resource:** batch size, bytes, queue capacity, in-flight và concurrency tới dependency.
7. **Quét tham số:** thử nhiều chunk size, batch size, flush interval và parallelism.
8. **Kiểm tra skew:** phân phối record/key/partition và thời gian task; xem p99/straggler.
9. **Kiểm tra correctness:** ordering, retry, partial failure, idempotency và output equality.
10. **Triển khai có kiểm soát:** canary/config rollout, theo dõi metrics, giữ khả năng rollback.

### Heuristic khởi đầu

- CPU task rất rẻ: bắt đầu bằng chunk lớn hơn một record; đo overhead trước khi chia nhỏ.
- CPU task biến thiên mạnh: tạo nhiều chunk nhỏ hơn và dùng scheduler có work stealing.
- I/O bulk API: thử batch size tăng dần nhưng giới hạn bytes và flush wait.
- Latency-sensitive stream: đặt flush timer ngắn và giới hạn batch fill delay.
- Dependency có quota: concurrency không vượt capacity/rate limit đã xác nhận.
- Stateful per-key: giữ tuần tự trong key; song song hóa giữa key/partition.

Các heuristic này chỉ là điểm bắt đầu; benchmark và production telemetry mới quyết định cấu hình.

## 18. Bài tập tự kiểm tra

**Câu 1.** Hạt công việc (granularity) mô tả điều gì?

**Đáp án:** Lượng công việc được gom vào một đơn vị lập lịch, ví dụ một record, batch, partition hoặc chunk.

**Câu 2.** Vì sao task quá nhỏ có thể làm throughput giảm?

**Đáp án:** Scheduling, queue, callback, allocation, synchronization và merge overhead tăng so với lượng compute hữu ích.

**Câu 3.** Vì sao task quá lớn làm load balancing kém?

**Đáp án:** Số task có thể ít hơn worker; worker rảnh không thể lấy phần việc từ task lớn chưa split và straggler quyết định makespan.

**Câu 4.** Nếu task overhead là 2 ms, compute mỗi record là 0,1 ms, muốn overhead dưới 10% thì cần batch tối thiểu khoảng bao nhiêu record theo mô hình đơn giản?

**Đáp án:** `g >= 2 × (1 - 0,1) / (0,1 × 0,1) = 180` record. Đây là ước lượng lý tưởng, cần benchmark để điều chỉnh.

**Câu 5.** Batch size và task granularity có nhất thiết bằng nhau không?

**Đáp án:** Không. Một task có thể xử lý nhiều batch hoặc nhiều task CPU có thể tạo dữ liệu cho một I/O batch.

**Câu 6.** Vì sao batch lớn có thể làm latency tăng dù throughput tốt hơn?

**Đáp án:** Record đầu tiên phải chờ batch đủ size hoặc flush timer; batch lớn cũng có thể tăng queue wait và tail latency.

**Câu 7.** Work stealing hữu ích nhất trong tình huống nào?

**Đáp án:** Nhiều task độc lập có thời gian xử lý biến thiên và có thể split; worker rảnh steal task từ worker bận.

**Câu 8.** Vì sao không nên tăng concurrency vô hạn cho I/O-bound workload?

**Đáp án:** Connection pool, rate limit và downstream capacity hữu hạn; quá nhiều request gây queueing, timeout và overload.

**Câu 9.** Một partition có 80% dữ liệu còn các partition khác gần rỗng. Tăng worker có giải quyết triệt để không?

**Đáp án:** Không nếu hot partition vẫn là một task không thể split. Cần xử lý skew bằng subpartition, hot-key strategy hoặc local combine nếu semantics cho phép.

**Câu 10.** Benchmark granularity cần giữ những điều kiện nào giống nhau?

**Đáp án:** Cùng input/output semantics, delivery/retry guarantee, concurrency/resource budget và tính cả submit, queue wait, merge, commit thuộc SLA.

## Ghi nhớ

- **Granularity** là lượng công việc mỗi task; task nhỏ tăng khả năng cân bằng nhưng tăng scheduling overhead, task lớn amortize overhead nhưng giảm parallelism và tăng straggler/memory.
- Ước lượng overhead theo chi phí mỗi task so với compute hữu ích; công thức chỉ là điểm xuất phát, không thay thế benchmark.
- Tạo đủ chunk để lấp worker và cân bằng tải; không có heuristic số task/worker đúng cho mọi workload.
- Batching giảm chi phí cố định của I/O nhưng cần giới hạn size, bytes, flush time và partial failure.
- CPU-bound và I/O-bound cần executor/concurrency policy khác nhau; không để blocking I/O chiếm worker CPU.
- Work stealing giúp task độc lập có thời lượng biến thiên; không chữa được task lớn không thể split, hot lock hoặc downstream saturation.
- Bounded queue/backpressure bảo vệ memory; giới hạn batch, in-flight và retry ở mọi boundary.
- Chọn granularity theo throughput, p95/p99 latency, queue age, allocation/GC, skew và correctness.
- Benchmark phải giữ semantics giống nhau và đo cả scheduling, queue, merge, I/O và commit nằm trong SLA.

Cấu hình tốt không phải cấu hình có task nhỏ nhất hoặc batch lớn nhất. Đó là cấu hình khiến **chi phí điều phối đủ nhỏ so với công việc hữu ích, trong khi vẫn có đủ đơn vị độc lập để scheduler cân bằng tải và đáp ứng latency/resource budget**.
