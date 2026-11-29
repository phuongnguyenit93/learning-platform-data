# Phân phối công việc không đều và tác vụ kéo dài bất thường

> **Chương:** Đồng thời và song song  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API; phân biệt batch, streaming và xử lý phân tán, đồng thời xử lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện **phân phối tải không đều** (*load imbalance*), **dữ liệu lệch** (*data skew*), **khóa nóng** (*hot key*) và **tác vụ chậm bất thường** (*straggler*), phân biệt với một task bị treo hoặc lỗi thật.
2. Giải thích tại sao tổng số bản ghi chia đều không đồng nghĩa với **thời gian và chi phí xử lý** được chia đều.
3. Đọc các chỉ số `task duration`, `queue wait`, `records/bytes`, `max/median`, `CPU/GC`, `I/O` và `stage completion time` để tìm nguyên nhân.
4. So sánh phân công tĩnh, hàng đợi task động, work stealing, chia nhỏ chunk, phân vùng theo khóa, salting và partial aggregation.
5. Viết Java 17 dùng `ExecutorService`, `Future` và `ExecutorCompletionService` để so sánh cách cấp việc tĩnh với cách nhận task động có giới hạn in-flight, rồi đối chiếu kết quả với baseline.
6. Thiết kế timeout, retry, cancellation hoặc speculative execution mà không bỏ sót hay cộng hai lần một phần dữ liệu.
7. Áp dụng kiểm soát skew/straggler cho batch, streaming theo cửa sổ và hệ phân tán; cân bằng hiệu năng với tính đúng, bộ nhớ, độ trễ và khả năng khôi phục.

## 2. Vấn đề: nhiều worker nhưng một worker làm hết phần khó

Giả sử job `DATA_PROCESSING` có 12 chunk thanh toán, ba worker và mục tiêu tính `SUM/COUNT` theo khách hàng. Nếu mỗi worker nhận cố định bốn chunk, nhưng vài chunk đầu chứa nhiều bản ghi khó parse, join tốn kém hoặc phải chờ dịch vụ ngoài, thời gian có thể lệch mạnh:

```text
Thời gian tương đối →
Worker A: [ 80 ][ 60 ][10][10]                    tổng 160
Worker B: [ 40 ][10][10][10]                       tổng  70
Worker C: [10][10][10][10]                         tổng  40

Thời điểm job kết thúc: khi worker CHẬM NHẤT xong = 160 đơn vị.
```

Các số 80, 60, 40 và 10 chỉ là **chi phí giả định** (đơn vị minh họa), không phải số đo benchmark. Trong ví dụ này, hai worker có thể rảnh từ lâu trong khi worker A vẫn đang xử lý.

Nếu các chunk nhỏ được đưa vào một **hàng đợi chung có giới hạn** để worker rảnh lấy tiếp, công việc còn lại có thể được chia đều hơn. Nhưng nếu bản thân một task duy nhất mất 150 đơn vị và **không thể chia nhỏ**, không thuật toán xếp lịch nào làm thời gian hoàn tất task đó nhỏ hơn 150 chỉ bằng cách tăng số worker.

### Câu hỏi thiết kế cốt lõi

**Có thực sự cần giảm số lượng tác vụ hay cần giảm độ lệch của công việc nằm trên đường găng?** Một hệ có 100 worker không đạt mục tiêu nếu 99 worker xong sớm và một worker phải xử lý một phân vùng nặng gấp 1.000 lần.

```mermaid
flowchart LR
    S[(Nguồn batch / stream)] --> P["Partition / chunk"]
    P --> Q["Scheduler và bounded queue"]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    Q --> W3["Worker 3"]
    W1 --> M["Merge partial / checkpoint"]
    W2 --> M
    W3 --> M
    M --> V["Đối soát và publish"]
    V --> O[(Sink)]
    Q -. "metrics, task timeout, retry" .-> D[(Giám sát)]
    W1 -. "duration, CPU, I/O, GC" .-> D
    W2 -. "duration, CPU, I/O, GC" .-> D
    W3 -. "duration, CPU, I/O, GC" .-> D
```

Đây vừa là bài toán **lập lịch**, vừa là bài toán **cách chia dữ liệu**, **chi phí thuật toán** và **quản lý trạng thái**.

## 3. Phân biệt imbalance, skew, hot key, straggler và hung task

| Thuật ngữ | Định nghĩa thực dụng | Dấu hiệu thường gặp |
|---|---|---|
| **Load imbalance** | Tổng lượng việc hoặc thời gian xử lý phân bố không đều giữa worker | Một số worker rảnh, số khác còn bận |
| **Data skew** | Số bản ghi/byte hoặc phân bố khóa lệch giữa partition | Một partition chứa phần lớn dữ liệu |
| **Hot key** | Một khóa nhận số lượng sự kiện hoặc phép cập nhật rất lớn | `customerId=c-01` chiếm 50% nguồn |
| **Straggler** | Task hoàn tất chậm nổi bật so với những task tương đương | `p99 task duration` rất cao, stage chờ vài task cuối |
| **Hung/stuck task** | Task ngừng tiến triển hoặc không có giới hạn chờ hợp lý | Không tăng số bản ghi, giữ lock/I/O vô hạn |
| **Head-of-line blocking** | Một task chậm cản công việc/kết quả phía sau do thứ tự chờ | Coordinator chờ task đầu dù task sau xong |
| **Resource contention** | Các task tranh CPU, RAM, lock, disk hoặc kết nối | Thêm worker làm throughput giảm |

**Không đồng nhất skew với straggler.** Partition có nhiều dữ liệu hơn có thể luôn chậm — đây là bất cân bằng có tính hệ thống. Một task có cùng kích thước với task khác nhưng chạy trên node đang GC dài, ổ đĩa lỗi hoặc API timeout cũng có thể thành straggler.

**Không mặc định task lâu là hỏng.** Một task hợp lệ có thể tốn thời gian vì input nhiều, phép join có fan-out hoặc xử lý một bản ghi đặc biệt đắt. Ngược lại, task treo có thể cần hủy và retry, nhưng quyết định này phải dựa trên tiến độ và deadline thay vì một ngưỡng ngẫu nhiên.

## 4. “Chia đều số hàng” không phải “chia đều chi phí”

Một bản ghi có thể tốn 0,1 ms để chuẩn hóa, bản ghi khác cần vài giây vì:

- JSON lồng sâu, chuỗi dài, regex phức tạp hoặc giải nén tốn CPU.
- Lookup hồ sơ khách hàng mất nhiều thời gian do cache miss, retry hoặc `429`.
- Một payment join với hàng nghìn bản ghi tham chiếu khiến **fan-out** tăng.
- Một customer có nhiều giao dịch khiến `groupBy` hoặc state store phân vùng theo key bị nóng.
- Dữ liệu thời gian không đều: một giờ có rất nhiều event, giờ khác gần như rỗng.
- Disk spill, GC, page fault hoặc network shuffle diễn ra ở một số worker.

### Ba đại lượng khác nhau

| Đại lượng | Ví dụ | Có đủ để dự đoán thời gian? |
|---|---|---|
| `rows` | 10.000 dòng/task | Không, vì dòng có chi phí khác nhau |
| `bytes` | 20 MB/task | Chưa đủ, vì thuật toán và lookup khác nhau |
| `estimatedCost` | CPU ước tính, join fan-out, cache miss, I/O | Tốt hơn nếu mô hình được đo và cập nhật |

Khi chưa biết chi phí chính xác, dùng **chunk nhỏ vừa phải + lịch lấy việc động** thường linh hoạt hơn gán sẵn một tập lớn cho từng worker. Tuy nhiên, quá nhiều chunk nhỏ cũng tạo overhead scheduling, serialize, merge và checkpoint.

## 5. Đường găng và thời gian hoàn thành cả stage

Gọi `w_i` là thời gian xử lý task `i`, `P` là số worker giống nhau và `T` là thời gian hoàn tất stage, bỏ qua overhead và phụ thuộc giữa task.

Hai cận dưới hữu ích:

\[
T\ge\max\left(\frac{\sum_i w_i}{P},\ \max_i w_i\right).
\]

- `(\sum_i w_i)/P` là cận do **tổng công việc**.
- `max_i w_i` là cận do **task nặng nhất không thể chia**.

Trong ví dụ 12 task ở mục 2:

\[
\sum_i w_i=270,\quad P=3,\quad
\frac{270}{3}=90,\quad\max_i w_i=80.
\]

Vậy cận dưới lý tưởng là **90 đơn vị**. Cách chia tĩnh đã minh họa cần 160 đơn vị vì worker A mang phần lớn công việc. Điều phối động có cơ hội giảm khoảng cách đến cận dưới, nhưng không bảo đảm đạt 90 vì các task không chia được tùy ý và có overhead.

### Các chỉ số cần hiểu riêng

- **Makespan/stage duration:** thời gian từ lúc stage bắt đầu đến lúc **mọi task cần thiết** hoàn tất và đủ điều kiện merge.
- **Task latency:** thời gian một task mất sau khi bắt đầu chạy.
- **Queue wait:** thời gian task nằm trong hàng chờ trước khi chạy.
- **End-to-end latency:** còn bao gồm đọc nguồn, shuffle, merge, ghi sink và commit.
- **Tail latency:** các giá trị cao như p95/p99; một vài task cuối có thể quyết định makespan.

Đừng lấy trung bình task duration rồi suy rằng stage sẽ kết thúc khi “trung bình x số chunk / số worker”. Đuôi phân phối và ranh giới phụ thuộc cũng quan trọng.

## 6. Phân công tĩnh và điều phối động

### Phân công tĩnh (static assignment)

Mỗi worker nhận trước một tập partition/chunk cố định:

```text
Worker 1 ← Chunk [0..3]
Worker 2 ← Chunk [4..7]
Worker 3 ← Chunk [8..11]
```

**Ưu điểm:** đơn giản, có thể giữ locality, phù hợp khi cần một owner ổn định cho state theo key, dễ dự đoán số file/partition của mỗi worker.

**Hạn chế:** nếu chi phí mỗi nhóm lệch nhau, worker nhanh không dễ lấy bớt phần chưa xử lý của worker chậm. Một phần rất nặng có thể quyết định thời gian toàn job.

### Điều phối động (dynamic task scheduling)

Thay vì gán một danh sách lớn cố định, coordinator tạo **nhiều task nhỏ đủ độc lập**, đưa vào queue có hạn. Worker nào hoàn thành sẽ nhận task kế tiếp:

```text
Queue: [C1][C2][C3][C4][C5][C6]...
         ↓    ↓    ↓
       Worker A/B/C lấy việc khi có slot

Worker nào xong trước → lấy chunk tiếp theo.
```

Dynamic scheduling có thể san đều nhiều task tốn thời gian khác nhau, nhưng **không tự tách** một task đang chạy kéo dài và không giải quyết một khóa có trạng thái bắt buộc xử lý tuần tự.

### Work stealing khác “queue task động”

**Work stealing** là một thuật toán lập lịch trong đó worker có thể lấy task từ hàng công việc của worker khác khi rảnh. `ForkJoinPool` là cơ chế Java thường gắn với kiểu work stealing cho các tác vụ thích hợp.

Ngược lại, `Executors.newFixedThreadPool` với nhiều tác vụ trong **queue chung** có thể cấp việc động nhưng **không phải ví dụ chứng minh cơ chế work stealing**. Không gọi hai thuật toán là một chỉ vì task được phân phối lại theo thời gian.

| Chiến lược | Khi phù hợp | Điểm cần bảo vệ |
|---|---|---|
| Static partition ownership | Keyed state, thứ tự per key, locality cao | Skew/hot key, worker chậm |
| Dynamic bounded queue | Các chunk độc lập, chi phí khó đoán | Backpressure, trùng task, memory budget |
| Work stealing | Nhiều tác vụ có thể chia nhỏ, thường CPU-bound | Overhead, locality, task blocking dài |
| Adaptive chunk splitting | Task lớn có thể tách phần chưa xử lý | Exactly-once ownership và commit |
| Salting + two-stage merge | Hot key có phép tổng kết hợp | Bảo toàn khóa gốc và chống double-count |

## 7. Ví dụ tính tay: điều phối động có thể giúp bao nhiêu?

Giả sử 12 task có chi phí theo thứ tự nguồn:

```text
Task:  T1 T2 T3 T4 | T5 T6 T7 T8 | T9 T10 T11 T12
Cost:  80 60 10 10 | 40 10 10 10 | 10  10  10  10
```

Nếu gán bốn task liên tiếp cho từng worker, tổng chi phí là:

| Worker | Tổng chi phí | Tình trạng |
|---|---:|---|
| A | 160 | Chậm nhất, quyết định thời gian hoàn tất |
| B | 70 | Rảnh sớm |
| C | 40 | Rảnh sớm nhất |

Nếu cấp 12 task riêng biệt, ba worker có thể nhận các task nhỏ khi rảnh. Công việc tổng vẫn là **270 đơn vị**, không đổi; cải thiện đến từ việc giảm **thời gian nhàn rỗi** chứ không phải bỏ bớt dữ liệu.

Kết quả thực phụ thuộc thứ tự xếp hàng, thời gian thực tế, overhead và các ràng buộc state. Một thuật toán lịch động không bắt buộc ra đúng cận 90, và nếu task 80 tốn I/O trên một disk chung, thêm concurrency có thể gây tranh chấp thay vì giúp.

**Lưu ý về benchmark:** nếu mô phỏng chi phí bằng `Thread.sleep`, thời gian tường chỉ minh họa việc xen kẽ **chờ**, không mô phỏng độ bão hòa CPU thật. Không dùng kết quả sleep để khẳng định speedup khi parse/hash nặng CPU.

## 8. Java 17 hoàn chỉnh: so sánh static và dynamic bounded scheduling

Chương trình dùng 12 giao dịch có thời gian chờ giả lập khác nhau. Mục tiêu nghiệp vụ là tổng `SUM/COUNT` cho các giao dịch `PAID` theo `customerId`. Cả hai chế độ phải cho cùng kết quả như cách tính tuần tự từ nguồn.

**Đặc điểm thiết kế:**

- **Static:** ba task, mỗi task sở hữu một đoạn gồm bốn giao dịch liên tiếp.
- **Dynamic:** một giao dịch tương ứng một task nhỏ; ba worker lấy task từ pool, đồng thời coordinator giữ tối đa **6 task in-flight** (gồm đang chạy và đang chờ).
- Mỗi task tạo `Map` riêng, chỉ luồng coordinator hợp nhất partial result.
- Thứ tự hoàn thành **không** ảnh hưởng `SUM/COUNT` vì dùng `BigDecimal` và `Math.addExact` theo hợp đồng.
- Không có lỗi dữ liệu trong ví dụ; mọi `paymentId` khác nhau. Khi có retry hay duplicate, cần thiết kế thêm dedup/commit.
- `Thread.sleep` chỉ mô phỏng độ lệch chi phí, không đại diện cho phép biến đổi CPU.

Lưu thành `SkewedTaskSchedulingExample.java` rồi chạy với Java 17:

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class SkewedTaskSchedulingExample {
    enum Status { PAID, PENDING }

    record Payment(
        String paymentId,
        String customerId,
        Status status,
        BigDecimal amountUsd,
        long simulatedWaitMillis
    ) {}

    record Stats(BigDecimal sum, long count) {
        Stats plus(Stats other) {
            return new Stats(
                sum.add(other.sum()),
                Math.addExact(count, other.count())
            );
        }
    }

    record TaskResult(
        int taskId,
        long scanned,
        long paid,
        Map<String, Stats> byCustomer
    ) {}

    record Summary(
        long scanned,
        long paid,
        Map<String, Stats> byCustomer
    ) {}

    static void validate(Payment payment) {
        Objects.requireNonNull(payment, "payment");
        if (payment.paymentId() == null
                || payment.paymentId().isBlank()
                || payment.customerId() == null
                || payment.customerId().isBlank()
                || payment.status() == null
                || payment.amountUsd() == null
                || payment.amountUsd().signum() < 0
                || payment.amountUsd().scale() != 2
                || payment.simulatedWaitMillis() < 0) {
            throw new IllegalArgumentException("INVALID_PAYMENT");
        }
    }

    static TaskResult processTask(
            int taskId, List<Payment> rows)
            throws InterruptedException {
        Map<String, Stats> local = new HashMap<>();
        long paid = 0;
        for (Payment payment : rows) {
            validate(payment);
            // Mô phỏng chờ I/O. Sleep có thể bị ngắt khi cancel.
            Thread.sleep(payment.simulatedWaitMillis());
            if (payment.status() == Status.PAID) {
                paid = Math.addExact(paid, 1);
                local.merge(
                    payment.customerId(),
                    new Stats(payment.amountUsd(), 1),
                    Stats::plus
                );
            }
        }
        return new TaskResult(
            taskId, rows.size(), paid, Map.copyOf(local)
        );
    }

    static final class Accumulator {
        private final Set<Integer> acceptedTaskIds = new HashSet<>();
        private final Map<String, Stats> totals = new HashMap<>();
        private long scanned;
        private long paid;

        void accept(TaskResult partial) {
            if (!acceptedTaskIds.add(partial.taskId())) {
                throw new IllegalStateException("DUPLICATE_TASK_RESULT");
            }
            scanned = Math.addExact(scanned, partial.scanned());
            paid = Math.addExact(paid, partial.paid());
            partial.byCustomer().forEach((key, stats) ->
                totals.merge(key, stats, Stats::plus)
            );
        }

        Summary snapshot() {
            return new Summary(scanned, paid, Map.copyOf(totals));
        }
    }

    // Mỗi worker được giao trước một đoạn liên tiếp của nguồn.
    static Summary staticSchedule(
            List<Payment> input, int workers) throws Exception {
        if (workers <= 0) {
            throw new IllegalArgumentException("workers > 0");
        }
        ExecutorService pool = Executors.newFixedThreadPool(workers);
        try {
            List<Future<TaskResult>> futures = new ArrayList<>();
            for (int worker = 0; worker < workers; worker++) {
                int from = (int) ((long) worker
                    * input.size() / workers);
                int to = (int) ((long) (worker + 1)
                    * input.size() / workers);
                if (from == to) {
                    continue;
                }
                int taskId = worker;
                List<Payment> chunk =
                    List.copyOf(input.subList(from, to));
                futures.add(pool.submit(
                    () -> processTask(taskId, chunk)
                ));
            }
            Accumulator accumulator = new Accumulator();
            for (Future<TaskResult> future : futures) {
                accumulator.accept(future.get());
            }
            return accumulator.snapshot();
        } finally {
            pool.shutdownNow();
        }
    }

    // Worker rảnh nhận task kế; không submit vô hạn vào queue.
    static Summary dynamicSchedule(
            List<Payment> input,
            int workers,
            int maxInFlight
    ) throws Exception {
        if (workers <= 0 || maxInFlight <= 0) {
            throw new IllegalArgumentException("INVALID_LIMIT");
        }
        ExecutorService pool = Executors.newFixedThreadPool(workers);
        ExecutorCompletionService<TaskResult> done =
            new ExecutorCompletionService<>(pool);
        Accumulator accumulator = new Accumulator();
        int inFlight = 0;
        try {
            for (int i = 0; i < input.size(); i++) {
                // Nếu đủ slot, chờ một kết quả rồi mới nhận task mới.
                if (inFlight == maxInFlight) {
                    accumulator.accept(done.take().get());
                    inFlight--;
                }
                int taskId = i;
                Payment payment = input.get(i);
                done.submit(() ->
                    processTask(taskId, List.of(payment))
                );
                inFlight++;
            }
            while (inFlight > 0) {
                accumulator.accept(done.take().get());
                inFlight--;
            }
            return accumulator.snapshot();
        } finally {
            pool.shutdownNow();
        }
    }

    // Baseline độc lập với lịch thực thi, không mô phỏng chờ.
    static Summary reference(List<Payment> input) {
        Map<String, Stats> totals = new HashMap<>();
        long paid = 0;
        for (Payment payment : input) {
            validate(payment);
            if (payment.status() == Status.PAID) {
                paid = Math.addExact(paid, 1);
                totals.merge(
                    payment.customerId(),
                    new Stats(payment.amountUsd(), 1),
                    Stats::plus
                );
            }
        }
        return new Summary(input.size(), paid, Map.copyOf(totals));
    }

    static Payment payment(
            String id, String customer, Status status,
            String amount, long waitMillis) {
        return new Payment(id, customer, status,
            new BigDecimal(amount), waitMillis);
    }

    public static void main(String[] args) throws Exception {
        List<Payment> source = List.of(
            payment("p-01", "c-01", Status.PAID, "10.00", 80),
            payment("p-02", "c-02", Status.PAID, "20.00", 60),
            payment("p-03", "c-01", Status.PAID, "5.00", 10),
            payment("p-04", "c-03", Status.PAID, "8.00", 10),
            payment("p-05", "c-02", Status.PAID, "3.00", 40),
            payment("p-06", "c-01", Status.PAID, "7.00", 10),
            payment("p-07", "c-03", Status.PAID, "4.00", 10),
            payment("p-08", "c-01", Status.PENDING, "999.00", 10),
            payment("p-09", "c-02", Status.PAID, "12.00", 10),
            payment("p-10", "c-03", Status.PAID, "6.00", 10),
            payment("p-11", "c-02", Status.PAID, "2.00", 10),
            payment("p-12", "c-01", Status.PAID, "11.00", 10)
        );

        long startStatic = System.nanoTime();
        Summary fixed = staticSchedule(source, 3);
        long staticMillis =
            (System.nanoTime() - startStatic) / 1_000_000;

        long startDynamic = System.nanoTime();
        Summary dynamic = dynamicSchedule(source, 3, 6);
        long dynamicMillis =
            (System.nanoTime() - startDynamic) / 1_000_000;

        Summary expected = reference(source);
        if (!fixed.equals(expected) || !dynamic.equals(expected)
                || expected.scanned() != 12
                || expected.paid() != 11) {
            throw new AssertionError("RECONCILIATION_MISMATCH");
        }

        System.out.println("Scanned=" + dynamic.scanned()
            + " Paid=" + dynamic.paid());
        new TreeMap<>(dynamic.byCustomer())
            .forEach((key, stats) ->
                System.out.println(key
                    + " sum=" + stats.sum().toPlainString()
                    + " count=" + stats.count())
            );
        System.out.println("Matches reference: true");
        System.out.println("Static elapsed ms: " + staticMillis);
        System.out.println("Dynamic elapsed ms: " + dynamicMillis);
    }
}
```

Phần **nghiệp vụ** của đầu ra phải là:

```text
Scanned=12 Paid=11
c-01 sum=33.00 count=4
c-02 sum=37.00 count=4
c-03 sum=18.00 count=3
Matches reference: true
Static elapsed ms: <thay đổi theo lần chạy>
Dynamic elapsed ms: <thay đổi theo lần chạy>
```

### Đọc đúng ý nghĩa chương trình

1. Trong `staticSchedule`, mỗi task gồm một đoạn dữ liệu liên tiếp. Mỗi worker xử lý tuần tự các bản ghi thuộc đoạn đó; chi phí chờ `80+60+10+10` của đoạn đầu gây lệch tải.
2. Trong `dynamicSchedule`, từng payment là một task nhỏ. Worker rảnh nhận task tiếp từ queue của pool; coordinator có `maxInFlight=6` để **không submit toàn bộ nguồn vô hạn**.
3. `ExecutorCompletionService.take()` trả một task đã hoàn thành, không theo thứ tự nguồn. Điều này an toàn cho phép `SUM/COUNT` đã chọn vì không có yêu cầu chọn `first/last` theo thứ tự.
4. `Accumulator` chỉ được luồng điều phối sửa. `HashMap` cục bộ của task không bị nhiều worker sửa đồng thời; `Map.copyOf` biểu diễn partial đã hoàn thành.
5. `acceptedTaskIds` phát hiện một task result có cùng ID được merge hai lần trong một lượt chạy. Nó **không phải** giao thức exactly-once sau restart hay giữa các node vì state này chỉ ở RAM.
6. `reference` cộng trực tiếp từ nguồn không dùng `Thread.sleep` và không phụ thuộc chia task; kiểm tra thêm số `PAID` và kết quả từng khách hàng.
7. `staticMillis` và `dynamicMillis` chỉ là số đo một lần bằng đồng hồ monotonic `System.nanoTime()`. Một lần chạy không đủ để kết luận phương án động luôn nhanh hơn; cần warm-up, nhiều lần lặp, kiểm soát môi trường và so theo phân phối.
8. `shutdownNow()` chỉ **yêu cầu ngắt** các task còn lại; production cần deadline, xử lý interruption, chờ termination, dọn state và bảo đảm task thất bại không publish một phần output.

**Giới hạn của ví dụ:** đây là bài tập scheduling cho một `List` nhỏ, không triển khai global dedup theo `paymentId`, nguồn streaming không kết thúc, remote API, checkpoint bền vững, speculative execution hay transactional sink. Trong hệ thật, phải đọc nguồn theo chunk có giới hạn byte và dùng cơ chế commit phù hợp.

## 9. Tăng tốc không đồng nghĩa tăng đúng số worker

Khi có nhiều task độc lập và nhiều lõi sẵn có, parallelism có thể tăng throughput. Nhưng số worker càng lớn không luôn càng tốt:

| Tăng worker trong tình huống | Hệ quả có thể xảy ra |
|---|---|
| CPU đã bão hòa | Context switching, cache miss và GC tăng |
| Nguồn/sink disk đang nghẽn | Tranh I/O, mỗi task chờ lâu hơn |
| Dịch vụ tra cứu có quota | `429`, retry, circuit breaker hoặc giảm throughput |
| HashMap/partial state quá lớn | Nhiều task giữ map cùng lúc làm heap tăng |
| Một hot key phải xử lý tuần tự | Vẫn bị một owner chậm; worker khác rảnh |
| Một task không thể chia | Cận dưới `max_i w_i` không giảm |
| Chunk quá nhỏ | Overhead submit/context/merge vượt lợi ích |

**Công thức định hướng**, không thay thế benchmark: với `f` là tỷ lệ phần việc bắt buộc tuần tự và `P` worker, mô hình Amdahl cho cận tốc độ tăng:

\[
\operatorname{Speedup}(P)
\le \frac{1}{f+\frac{1-f}{P}}.
\]

Nếu 20% thời gian ở merge/commit tuần tự, bốn worker lý tưởng chỉ cho tối đa `2,5x`. Khi phân vùng lệch, cận thực tế có thể thấp hơn nữa.

## 10. Chọn kích thước chunk và giới hạn in-flight

Chunk lớn giúp giảm số task và overhead. Chunk nhỏ giúp worker rảnh nhận việc mới, làm mịn chênh lệch chi phí và retry một phạm vi nhỏ hơn. Cần cân bằng:

| Yếu tố | Chunk quá lớn | Chunk quá nhỏ |
|---|---|---|
| Cân bằng tải | Một task nặng thành straggler | Phân việc động linh hoạt hơn |
| Scheduling overhead | Thấp | Cao |
| Bộ nhớ mỗi task | Có thể lớn | Thường nhỏ, nhưng metadata nhiều |
| Retry cost | Phải làm lại nhiều dữ liệu | Làm lại ít dữ liệu hơn |
| Locality/batch I/O | Có thể tốt | Tăng seek/request overhead |
| Merge/shuffle | Ít partial | Nhiều partial, nhiều commit |

### Đặt ngân sách bằng byte

Nếu có tối đa `Q` chunk in-flight, mỗi chunk dùng tối đa `B` byte dữ liệu, phần bộ nhớ chunk có cận sơ bộ:

\[
\mathrm{memoryChunks}\lesssim Q\times B.
\]

Cần cộng thêm map partial, queue metadata, buffer I/O, object overhead và merge state. `maxRows=10.000` không đủ bảo vệ RAM nếu một row có thể dài vài MB; phải có giới hạn kích thước record/byte.

### Bounded queue là backpressure

Khi đạt `maxInFlight`, coordinator chờ task hoàn thành **trước khi nhận thêm** dữ liệu. Nếu nguồn vẫn đọc vô hạn vào một danh sách khác, backpressure thực tế không hoạt động.

`Executors.newFixedThreadPool` **không tự** đặt giới hạn số task submit: hàng đợi mặc định có thể tăng. Dùng `Semaphore`, bounded queue hoặc vòng cấp việc có số in-flight rõ ràng. Nếu có rate limit dịch vụ ngoài, giới hạn request/giây là lớp **khác** với worker count và in-flight.

## 11. Task kéo dài vì dữ liệu hay vì tài nguyên?

Tình huống “task mất 10 phút thay vì 10 giây” cần điều tra theo nhiều chiều:

| Quan sát | Giả thuyết cần kiểm tra |
|---|---|
| Rows/bytes của task cao vượt trội | Skew do chia dữ liệu hoặc partition lớn |
| Rows bằng nhau nhưng join output cao | Fan-out/độ phức tạp thuật toán khác nhau |
| CPU dùng gần 100% trong task | Phép tính nặng, regex/backtracking, key hot |
| CPU thấp, I/O wait cao | Disk/network, remote service, spill |
| GC pause rất dài | Heap pressure, map nhóm lớn, nhiều object |
| Queue wait cao nhưng execute time thấp | Thiếu worker, queue nghẽn hoặc ưu tiên không công bằng |
| Retry lặp lại, nhiều `429/503` | Quota/sự cố downstream, backoff chưa đúng |
| Cùng partition luôn chậm trên nhiều node | Data skew hoặc dữ liệu đặc biệt |
| Task chậm chỉ trên một node | Disk, CPU contention, network, GC của node đó |
| Không có tiến độ nhiều phút | Có thể hung/deadlock, blocked lock, wait không timeout |

**Không nhìn duy nhất task duration.** Một task có thể mất 5 phút từ lúc submit nhưng chỉ thực thi 10 giây sau khi chờ queue 4 phút 50 giây. Trường hợp này cần chữa nghẽn queue, không phải chia nhỏ phép toán bên trong.

## 12. Đo skew và straggler bằng số liệu

Đối với mỗi task/partition, thu:

- `taskId`, `partitionId`, `attemptId`, `workerId` và thời điểm bắt đầu/kết thúc.
- `recordsIn`, `bytesIn`, `recordsOut`, `joinFanout` và `uniqueKeys`.
- `queueWaitMs`, `processMs`, `shuffleReadMs`, `spillBytes`, `GCpauseMs` và `remoteWaitMs`.
- `retries`, `timeoutCount`, `errorCode`, `progressCounter` và số bản ghi đã commit.
- `heapUsed`, `CPUutilization`, `diskThroughput`, `networkBytes` và lượng queue chờ.

### Chỉ số mất cân bằng

Với task có thời gian dương, có thể quan sát tỷ lệ:

\[
\mathrm{tailRatio}=
\frac{\max(\mathrm{taskDuration})}
{\mathrm{median}(\mathrm{taskDuration})}.
\]

Ví dụ max 600 giây, median 30 giây → `tailRatio=20`. Đây là **tín hiệu điều tra**, không phải tiêu chuẩn chung rằng cứ trên 20 là lỗi: task có thể chứa dữ liệu nhiều hơn có chủ đích.

Để phân biệt, cũng so `bytes/medianBytes`, `records/medianRecords`, cost per row, p95/p99 và tỷ lệ worker nhàn rỗi. Với chỉ một hoặc vài task, median/p99 ít ý nghĩa; nên đo đủ mẫu, phân lớp theo loại công việc và so trên cùng cấu hình.

### Timeline của stage

```text
Worker A: | Task A1 | Task A2 ---------------------- |
Worker B: | Task B1 | B2 | B3 | idle | idle | idle  |
Worker C: | C1 | C2 | C3 | C4 | idle | idle  |
                                             ^
                                  Tất cả chờ A2 xong
```

Một stage có thể không tiến triển vì **barrier**: bước merge/shuffle cần tất cả partition hoàn thành. Tăng tốc các task đã nhanh hơn thường ít giá trị; trước hết phải giảm thời gian của những task nằm trên đường găng.

## 13. Khóa nóng trong `groupBy`, dedup và cập nhật trạng thái

Đối với `groupBy(customerId)`, nếu 60% event thuộc `c-01`, cách `hash(customerId) mod P` có thể chuyển 60% sự kiện vào **một worker**. Đây là skew theo khóa; số partition nhiều hơn không bảo đảm phân đều một khóa.

### Cách 1: partial aggregation trước khi shuffle

Khi phép tổng hợp có thể merge như `SUM/COUNT`, mỗi worker tính partial `(customerId,sum,count)` trên chunk rồi chỉ gửi partial lên bước merge:

```text
Chunk A: c-01 → (100,2)
Chunk B: c-01 → ( 80,3)
Chunk C: c-01 → ( 30,1)
Merge:   c-01 → (210,6)
```

Giảm số bản ghi đi qua shuffle nếu nhiều giao dịch chung khóa, nhưng phải giữ đúng bản ghi nguồn, currency/scale, quy tắc `PAID` và xử lý partial retry.

### Cách 2: salting rồi hợp nhất hai cấp

Tạm mở rộng khóa nóng thành `(customerId, shardId)`:

```text
c-01 → (c-01,0), (c-01,1), (c-01,2)  [partial state]
                             ↓
               merge theo customerId=c-01
```

Sharding chỉ đúng nếu có thể hợp nhất partial mà không đổi ngữ nghĩa. Với `AVG`, giữ `(sum,count)`; với `COUNT(DISTINCT)`, không được chỉ cộng distinct count từ các shard nếu cùng ID xuất hiện ở nhiều shard.

### Khi không được chia một khóa tùy ý

Trong CDC, các revision `UPSERT/DELETE` cùng `paymentId` có thể yêu cầu **thứ tự** và before image. Chia ngẫu nhiên những revision đó cho nhiều worker có thể gây lost update, chọn sai version hoặc phát lại dữ liệu đã bị xóa.

Các lựa chọn là giữ **một owner theo key**, xây hệ thống state phân vùng có giao thức ordering/version, hoặc tách giai đoạn cập nhật theo key khỏi giai đoạn aggregate có thể merge. Tăng tốc không được đổi nghĩa “bản ghi hiện hành”.

## 14. Join skew, fan-out và spill

Đối với `orders JOIN customers`:

- **Build-side skew:** một partition của bảng tham chiếu quá lớn để dựng hash table trong RAM.
- **Probe-side skew:** một `customerId` được dùng bởi rất nhiều đơn, khiến cùng một partition phải đọc phần lớn input.
- **Join fan-out:** một khóa bên trái khớp nhiều bản ghi bên phải, làm số hàng đầu ra tăng mạnh.

Ví dụ 10.000 đơn cùng `customerId`, bảng customer chứa 20 bản ghi lịch sử cùng khóa. Nếu inner join không có điều kiện thời gian hiệu lực, có thể tạo **200.000 hàng**, dù input bên trái chỉ có 10.000 hàng. Phân phối lại task không sửa được **lỗi cardinality**.

### Hướng xử lý

1. Kiểm tra hợp đồng join: một-một, nhiều-một hay một-nhiều; nếu lịch sử, chọn profile đúng `validFrom/validTo` hoặc as-of time.
2. Nếu bảng tham chiếu nhỏ và ổn định, cân nhắc broadcast snapshot để giảm shuffle.
3. Nếu hash partition lệch, cân nhắc salting khóa nóng và nhân bản bên tham chiếu một cách **có kiểm soát**; kiểm chứng không nhân đôi bản ghi kết quả ngoài dự kiến.
4. Nếu build side không vừa RAM, chọn partitioned hash join hoặc sort-merge join có spill; quản lý disk quota/fan-in.
5. Đo `outputRows/inputRows` và số bản ghi theo khóa join, không chỉ tổng byte đầu vào.

**Skew theo dữ liệu** có thể kết hợp **skew theo tác dụng của phép toán**: một key chỉ xuất hiện ít lần nhưng mỗi bản ghi kích hoạt xử lý đắt tiền. Vì vậy phân tích `hot key` và `expensive key` không phải lúc nào cũng trùng.

## 15. Tác vụ kéo dài bất thường: timeout, retry và cancellation

Một task có thể chậm vì nguyên nhân tạm thời (node nghẽn, API timeout) hoặc vì bản thân dữ liệu nặng. Hành động xử lý cần dựa trên khả năng tiến triển và SLA:

| Trường hợp | Cách tiếp cận |
|---|---|
| Task vẫn có tiến độ và chi phí hợp lý | Cho chạy tiếp trong deadline; đo progress theo bản ghi/byte |
| Task chờ I/O không timeout | Đặt timeout tại I/O, không giữ worker vô hạn |
| Node có dấu hiệu lỗi tài nguyên | Retry ở node khác nếu dữ liệu/task có thể tái thực hiện an toàn |
| Task nhận chunk quá lớn nhưng có thể chia | Tách phần chưa xử lý, checkpoint vị trí; không lặp phần đã commit |
| Nhiều task lỗi do quota chung | Giảm concurrency/rate, backoff và jitter; không khởi động retry storm |
| Dữ liệu sai định dạng | Quarantine/fail theo hợp đồng; retry y hệt không tự sửa dữ liệu |
| Không còn tiến độ và quá deadline | Cancel/mark failed và chuyển sang retry/quy trình điều tra |

### Timeout không đồng nghĩa công việc đã dừng

`future.get(1, TimeUnit.SECONDS)` có thể ném `TimeoutException`, nhưng task phía sau **vẫn chạy**. `future.cancel(true)` chỉ yêu cầu hủy/ngắt trong những điều kiện được hỗ trợ; tác vụ CPU/I/O không hợp tác có thể tiếp tục.

`CompletableFuture.orTimeout(...)` cũng không bảo đảm I/O hay tác vụ nền đã bị dừng. Với HTTP, cần timeout ở client và chính sách hủy request phù hợp, không chỉ đánh dấu future hoàn thành lỗi.

Sau khi time out, nếu retry tạo bản sao công việc, phải kiểm soát **hai attempt có thể cùng tồn tại** và chỉ một kết quả được chấp nhận/commit.

## 16. Speculative execution: chạy bản sao của task chậm

Một số hệ xử lý phân tán có thể chạy thêm **bản sao** của task nghi là straggler ở worker khác. Attempt nào hoàn tất hợp lệ trước sẽ được chọn, attempt thua bị hủy hoặc bỏ kết quả.

```mermaid
flowchart TD
    T["Task partition 17"] --> A["Attempt A: node 1, rất chậm"]
    T --> B["Attempt B: node 3, chạy lại có điều kiện"]
    A --> C{"Commit coordinator"}
    B --> C
    C -->|Chọn một attempt hợp lệ| O[(Một partial có hiệu lực)]
    C -->|Bỏ attempt thua| X["Cancel / cleanup"]
```

**Speculation không phải retry sau lỗi:** các attempt có thể **chạy đồng thời**, làm tăng CPU, network và tải lên nguồn. Nó chỉ hữu ích nếu nguyên nhân chậm thuộc node/tài nguyên nhất thời; nếu task chậm do chính dữ liệu hoặc khóa nóng, bản sao có thể chậm tương tự và chi phí tăng gấp đôi.

### Điều kiện an toàn

- Task phải có danh tính ổn định: `(jobId,partitionId,taskId)`; mỗi lần chạy thêm `attemptId`.
- Đầu vào các attempt phải là **cùng snapshot và cùng khoảng dữ liệu**, không vô tình chạy trên version khác.
- Side effect không được xảy ra vô kiểm soát trong lúc tính partial: không gửi email, ghi thanh toán hoặc cộng trực tiếp `UPDATE total = total + delta` từ mọi attempt.
- Kết quả nên ghi vào staging theo attempt; coordinator **chọn một attempt có hiệu lực** với giao thức atomic compare-and-set/transaction.
- Sink và checkpoint phải đồng ý về attempt đã chọn. Không ghép cả hai partial nếu chúng đại diện cho cùng dữ liệu.
- API bên ngoài phải có quota/idempotency; speculation có thể nhân đôi lượt gọi, làm nghẽn hơn.

**Chỉ hủy attempt thua là chưa đủ** nếu attempt đó đã ghi trực tiếp vào sink trước khi bị hủy. Giao thức publish phải chặn hoặc thu hồi tác dụng phụ ngay từ thiết kế.

## 17. Head-of-line blocking và kết quả không theo thứ tự hoàn thành

Một cách chờ kém linh hoạt:

```java
for (Future<ChunkResult> future : futures) {
    merge(future.get());
}
```

Đoạn trên là phác thảo, giả định `ChunkResult`, `futures` và `merge` đã được khai báo. Nếu future đầu tiên rất chậm, coordinator sẽ chờ nó dù những future sau đã hoàn tất. Các worker vẫn có thể tiếp tục chạy, nhưng bước xử lý kết quả bị **head-of-line blocking**.

`ExecutorCompletionService` cho phép lấy result theo thứ tự hoàn thành:

```java
for (int i = 0; i < taskCount; i++) {
    ChunkResult finished = completionService.take().get();
    merge(finished);
}
```

Điều này hữu ích khi merge có tính kết hợp/giao hoán và **không phụ thuộc thứ tự nguồn**. Nếu output phải theo `sourceOrdinal` hay chọn bản ghi đầu tiên, việc merge/emit theo completion order có thể sai nghiệp vụ. Khi đó cần reorder buffer **có giới hạn**, timeout cho gap và cơ chế bảo toàn sequence.

**Không chuyển vấn đề HOL blocking từ coordinator sang RAM:** nếu task ordinal 0 bị treo và hàng nghìn task sau hoàn thành, giữ tất cả kết quả sau để phát theo thứ tự có thể làm đầy bộ nhớ. Cần giới hạn in-flight và result bytes, thậm chí xử lý theo từng partition.

## 18. Batch, streaming và phân tán: cùng vấn đề nhưng cách giải khác

| Khía cạnh | Batch hữu hạn | Streaming liên tục | Phân tán nhiều node |
|---|---|---|---|
| Phạm vi | File/chunk/partition đã đóng | Event, key, cửa sổ và checkpoint | Stage/task/shuffle partition |
| Dấu hiệu skew | Một chunk/file lớn, task cuối chạy lâu | Một key/window có throughput quá cao, lag tăng | Một executor/task chậm hoặc shuffle partition lớn |
| Scheduling | Static/dynamic chunks, bounded queue | Keyed scheduling, async I/O, backpressure | Scheduler, data locality, work stealing/speculation nếu engine hỗ trợ |
| State | Partial aggregate rồi merge | Keyed/window state, watermark, TTL | Distributed state, checkpoint và rescale |
| Cân bằng | Chia chunk, task cost, local combine | Hot-key mitigation, coalescing, keyed state | Repartition, salting, shuffle, node replacement |
| Lỗi/retry | Chunk ID và staged result | Replay event, late data, updates | Attempt ID, speculative copies, transactional commit |
| Đối soát | Full snapshot vs partial merge | Window snapshot/changelog theo version | Global result vs partition/attempt manifest |

### Batch

Với nguồn hữu hạn, có thể chia nhiều chunk nhỏ đủ độc lập rồi để worker rảnh lấy việc. Nếu `customerId` xuất hiện ở nhiều chunk, local `SUM/COUNT` vẫn an toàn khi merge theo key với `BigDecimal` chính xác. Nếu cần exact dedup hoặc as-of join, việc chia chunk chỉ đúng khi có bước toàn cục tương ứng.

### Streaming

Không thể đợi “xong toàn bộ stream” rồi cân bằng. Key nóng có thể khiến một partition lag liên tục, kéo watermark hoặc checkpoint chậm. Gắn event theo `eventTime`, không dùng thời điểm task async lookup hoàn thành để đổi cửa sổ. Nếu cập nhật cửa sổ đã phát, cần upsert/retraction theo version.

Với một key cần thứ tự revision `UPSERT/DELETE`, di chuyển nó giữa owner phải đi kèm chuyển state/checkpoint và đảm bảo ordering. Không salting ngẫu nhiên mọi event rồi hy vọng `last-write-wins` vẫn đúng.

### Phân tán

Một node chậm do disk/GC/network có thể gây straggler dù partition nhỏ. Chạy lại task trên node khác có thể giúp, nhưng khi nguồn hoặc sink là dịch vụ giới hạn quota, concurrent attempts có thể làm quá tải toàn cụm.

**Quota tính toàn hệ thống:** 20 worker, mỗi worker cho tối đa 10 request/giây có thể tạo 200 request/giây. Nếu API chỉ cho 100 request/giây tổng, phải có cơ chế phân phối quota hoặc limiter chung.

## 19. Kế hoạch kiểm chứng khi đổi cách chia hoặc xếp lịch

Một tối ưu scheduling chỉ đạt khi **cùng kết quả nghiệp vụ** với cách chạy đúng ban đầu.

### Đối soát đầu vào

Với nguồn hữu hạn theo snapshot và chunk không chồng lặp:

\[
\mathrm{recordsRead}
=\sum_i \mathrm{recordsAssignedToChunk}_i.
\]

Nếu có validation, lọc và dedup thì công thức phải thể hiện đúng từng stage:

\[
\mathrm{recordsRead}
=\mathrm{recordsAccepted}+\mathrm{recordsRejected}.
\]

\[
\mathrm{recordsAccepted}
=\mathrm{recordsUnique}+\mathrm{recordsDuplicate}
\]

trong phạm vi đã định; sau đó:

\[
\mathrm{recordsUnique}
=\mathrm{recordsPaid}+\mathrm{recordsOther}.
\]

Với mỗi payment `PAID` góp đúng một nhóm:

\[
\sum_k \mathrm{groupCount}[k]=\mathrm{recordsPaid}.
\]

Chỉ so tổng tiền chung không đủ: một chunk mất 10 USD và chunk khác cộng trùng 10 USD có thể làm tổng vẫn khớp.

### Kiểm chứng theo khóa

So `Map<Key,Stats>` từ cách tuần tự với kết quả song song sau merge. Kiểm tra:

1. Tập khóa giống nhau, không thiếu hoặc thừa nhóm.
2. `sum`, `count`, currency và quy tắc rounding khớp theo từng khóa.
3. Đúng record identity và dedup scope, không coi retry là payment mới.
4. Nếu có `first/last`, top K hoặc sort, giữ comparator, tie-break và source order.
5. Nếu có window, giữ `[start,end)`, origin, timezone, watermark và late-data policy.
6. Thử thay `workerCount`, `chunkSize`, thứ tự hoàn thành và chiến lược scheduling; kết quả phải không đổi khi ngữ nghĩa phép toán cho phép.

### So sánh output chuẩn hóa

Để so file, sắp thứ tự khóa, chuẩn hóa số `BigDecimal` theo scale, format thời gian và newline, rồi so từng hàng hoặc checksum. Thứ tự duyệt `HashMap` hay thứ tự completion của task không phải canonical order.

## 20. Ma trận kiểm thử lỗi và tải lệch

| Ca | Input/hành vi | Kỳ vọng |
|---|---|---|
| Input rỗng | Không có task | Output rỗng, không submit thừa |
| Ít task hơn worker | Hai task, bốn worker | Không tạo bản ghi giả, không deadlock |
| Số bản ghi không chia hết chunk | 11 dòng, chunk size 4 | Chunk cuối 3 dòng, không mất/nhân bản |
| Chi phí task không đều | Một vài task chờ lâu | Dynamic scheduling có thể san tải; kết quả vẫn đúng |
| Một task rất nặng không thể chia | Cost vượt trội | Không hứa speedup chỉ vì tăng worker |
| Hot key | `c-01` chiếm 60% input | Theo dõi skew, cân nhắc partial combine/salting đúng |
| Join fan-out | Một ID khớp nhiều profile | Bảo toàn cardinality nghiệp vụ |
| Worker bị GC chậm | Cùng size nhưng duration lớn | Thu metrics GC/node; không tự gán data skew |
| Queue dài | Submit nhanh hơn thực thi | In-flight/queue/byte giữ đúng giới hạn |
| Task timeout nhưng vẫn chạy nền | `get(timeout)` ném lỗi | Không coi timeout là đã ngừng tác vụ |
| Retry cùng task | Hai attempt một chunk | Chỉ một partial được commit |
| Speculative copy | Attempt A và B chạy cùng input | Không ghi trùng sink; một winner |
| Task có side effect không idempotent | Gọi API ghi hai lần | Không bật speculation vô điều kiện |
| Task đầu rất chậm | Future khác xong sớm | Không làm coordinator HOL khi không cần thứ tự |
| Output cần encounter order | Completion đảo thứ tự | Reorder có giới hạn theo ordinal |
| Đổi worker count/chunk size | Cùng snapshot | Các nhóm và `SUM/COUNT` không đổi |
| Late event trong streaming | EventTime cũ đến sau | Theo chính sách window/watermark, không chuyển ngày tùy ý |
| Crash giữa merge/commit | Partial đã ghi staging | Không publish report thiếu chunk |
| Scale/precision khác | Worker parse tiền khác | Fail/đối soát, không chấp nhận tổng khác |

## 21. Quy trình điều tra và khắc phục thực tế

1. **Xác nhận tính đúng trước:** có thiếu/đúp dữ liệu, sai nhóm, bản ghi lỗi hay retry chưa được tính riêng không?
2. **Đo stage hoàn tất:** xác định những task cuối kéo dài, bao nhiêu worker rảnh khi stage chưa xong.
3. **Tách queue wait khỏi processing time:** task chậm vì chưa được chạy hay vì bản thân xử lý lâu?
4. **So cost theo task:** rows, bytes, unique keys, join fan-out, remote calls, CPU, GC, I/O và spill.
5. **Nhận diện cơ chế:** data skew/key hot, partition quá lớn, node chậm, deadline thiếu, lock/deadlock hay lỗi downstream.
6. **Chọn điều phối phù hợp:** dynamic bounded queue cho chunk độc lập; keyed ownership cho state có thứ tự; work stealing cho bài toán thích hợp.
7. **Giảm task nặng:** chia chunk chưa xử lý, local combine, salting hai cấp, repartition hoặc spill khi thích hợp.
8. **Bảo vệ lỗi:** timeout đúng tầng, retry budget, cancellation, attempt ID, idempotent/transactional commit và không phát kết quả nửa vời.
9. **Thử nhiều cấu hình:** workerCount, chunkSize, maxInFlight, mức skew và số attempt; đo throughput, p95/p99, makespan, queue và memory.
10. **Đối soát sau thay đổi:** cùng snapshot, cùng business rules, cùng output theo khóa; ghi lại kết quả và chi phí để quyết định triển khai.

Đừng chỉ “tăng số thread” hay “bật speculative execution” khi chưa biết **đường găng** nằm ở dữ liệu, tài nguyên, thuật toán hay cách phân công việc. Một thay đổi đúng phải giảm nút thắt **và** giữ nguyên hợp đồng kết quả.

## 22. Bài tập vận dụng

**Bài 1 — Tính cận dưới makespan.** Có 12 task với chi phí `[80,60,10,10,40,10,10,10,10,10,10,10]` và ba worker. Tính tổng chi phí, cận dưới `sum/P`, cận `maxTask` và thời gian của cách phân công bốn task liên tiếp cho mỗi worker. Giải thích tại sao lịch động có thể tốt hơn mà không bảo đảm chạm cận dưới.

**Bài 2 — Thực nghiệm Java 17.** Chạy `SkewedTaskSchedulingExample` nhiều lần với hai, ba và bốn worker; thay `maxInFlight=1,3,6`. Đối chiếu từng `customerId` với `reference()`, ghi trung vị/p95 thời gian chạy thay vì chỉ kết luận từ một lần đo. Thử thay simulated wait bằng CPU work có chi phí kiểm soát và mô tả sự khác nhau.

**Bài 3 — Chia lại chunk.** Một file có một chunk chứa 80% dữ liệu, các chunk khác rất nhỏ. Thiết kế cách chia theo khoảng `[start,end)`, bảo vệ ranh giới dòng UTF-8 và checkpoint để không bỏ hoặc đọc đôi một record khi chia task nặng.

**Bài 4 — Hot key.** Nguồn 10 triệu payment, trong đó `c-01` chiếm 60%. Nếu dùng `hash(customerId) mod 8`, hãy mô tả worker bị nóng. Đề xuất local combine và salting theo `(customerId,shardId)` rồi merge về khách hàng, đồng thời nêu vì sao `COUNT(DISTINCT)` không thể cộng trực tiếp partial count.

**Bài 5 — Retry/speculative execution.** Task `partition=17` chạy 40 giây, hệ thống tạo attempt thứ hai sau 20 giây. Hai attempt đều ghi được partial `sum=100,count=2`. Thiết kế staging key/attempt winner/commit sao cho output chỉ nhận một đóng góp, ngay cả khi attempt thua tiếp tục chạy sau cancellation.

**Bài 6 — Phân biệt straggler do node và skew.** Trên hai lần chạy, cùng partition chậm ở mọi node; trong kịch bản khác, chỉ task chạy trên một node nhất định chậm dù số row tương đương. Nêu metric cần thu và hướng tối ưu phù hợp cho từng trường hợp.

**Bài 7 — Join fan-out.** Một bảng order có 100.000 dòng, một số customer khớp nhiều profile lịch sử. Nếu một customer tạo 1.000 order và có 20 hồ sơ cùng khóa, inner join naive sinh bao nhiêu hàng cho customer đó? Đề xuất temporal join và cách phát hiện việc nhân bản doanh thu trước khi nghĩ tới tăng worker.

**Bài 8 — Streaming và window.** Một `customerId` tạo 20.000 event/giây, những khách khác chỉ 10 event/giây. Thiết kế keyed state, watermark, TTL và phương án giảm tải. Nếu revision `UPDATE/DELETE` phải giữ đúng thứ tự, hãy giải thích giới hạn của việc salting ngẫu nhiên.

**Bài 9 — Backpressure.** Source tạo 5.000 task/giây nhưng downstream chỉ xử lý 3.000 task/giây. Tính tốc độ backlog tăng nếu không có giới hạn, sau đó thiết kế bounded queue, max in-flight, timeout/retry budget và signal giảm tốc lên upstream.

**Bài 10 — Đối soát khi đổi lịch chạy.** Chạy cùng input một lần với static assignment, một lần với dynamic queue và một lần với local partial aggregation nhiều cấp. Viết phép kiểm tra `recordsRead`, `accepted/rejected`, `sum(groupCount)`, `sumAmount` và từng `customerId`. Cố ý phát lại một task và xác nhận commit không double-count.

### Ghi nhớ

**Phân phối công việc không đều và các tác vụ kéo dài bất thường có thể quyết định thời gian hoàn thành cả pipeline dù nhiều worker đã rảnh.** Hãy phân biệt skew theo dữ liệu, hot key, task chi phí cao và node/I/O chậm; đo queue wait, processing time và đuôi phân phối trước khi tối ưu. Dùng dynamic scheduling, chia chunk, partial aggregation hoặc salting khi phép toán cho phép; giữ keyed ownership khi cần thứ tự. Với timeout, retry hay speculative execution, phải bảo đảm mỗi phần dữ liệu chỉ có một đóng góp được commit. Kết quả song song chỉ đáng tin khi đối soát được với nguồn và phiên bản xử lý chuẩn.
