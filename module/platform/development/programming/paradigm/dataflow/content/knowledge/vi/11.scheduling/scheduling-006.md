# Chia hạt tác vụ và chi phí điều phối

Trong **dataflow programming**, đồ thị mô tả các phép tính và quan hệ phụ thuộc giữa chúng. Scheduler quyết định khi nào một tác vụ đủ điều kiện được đưa vào thực thi, worker nào nhận nó và bao nhiêu tác vụ được chạy đồng thời. Một quyết định có ảnh hưởng lớn đến hiệu năng là **độ hạt tác vụ (task granularity)**: mỗi tác vụ nên làm bao nhiêu công việc trước khi trả quyền điều khiển cho runtime?

Nếu chia quá nhỏ, thời gian tạo task, đưa vào hàng đợi, đánh thức worker, đồng bộ và thu kết quả có thể lớn hơn thời gian tính toán hữu ích. Nếu chia quá lớn, số tác vụ độc lập có thể không đủ để tận dụng nhiều worker; một tác vụ chậm cũng có thể giữ cả nhánh pipeline lại. Vì vậy, thiết kế độ hạt là bài toán cân bằng giữa **chi phí điều phối, mức song song, khả năng cân bằng tải và độ trễ**.

Bài này giải thích mô hình chi phí, cách chọn kích thước chunk/batch, ảnh hưởng của dữ liệu lệch tải và locality, đồng thời minh họa bằng Java `ForkJoinPool`, `RecursiveTask` và `CompletableFuture`.

## 1. Độ hạt tác vụ là gì?

**Task granularity** mô tả lượng công việc hữu ích mà một task thực hiện trước khi hoàn tất hoặc nhường quyền cho scheduler. Có thể chia công việc ở nhiều mức:

| Mức độ hạt | Ví dụ | Đặc điểm |
| --- | --- | --- |
| Rất nhỏ | Một phép cộng, một bản ghi đơn giản | Nhiều task; overhead dễ chiếm tỷ lệ lớn |
| Theo phần tử | Xử lý một sự kiện hoặc một dòng dữ liệu | Dễ phân phối, nhưng có thể tạo quá nhiều task |
| Theo chunk/batch | Xử lý 500 hoặc 10.000 bản ghi mỗi task | Giảm số lần điều phối; cần chọn kích thước phù hợp |
| Theo partition | Một task xử lý một phân vùng dữ liệu | Tận dụng locality; có thể mất cân bằng nếu partition lệch |
| Theo stage/operator | Một task chạy một chuỗi toán tử hoặc một giai đoạn lớn | Ít overhead; giảm khả năng scale từng bước độc lập |

Ví dụ pipeline đọc 1 triệu bản ghi rồi chuẩn hóa:

```mermaid
flowchart TD
    S["1.000.000 records"] --> A["Chia công việc"]
    A --> T1["Task 1: records 0..999"]
    A --> T2["Task 2: records 1000..1999"]
    A --> T3["..."]
    A --> TN["Task N"]
    T1 --> M["Gom kết quả"]
    T2 --> M
    T3 --> M
    TN --> M
```

Nếu mỗi task xử lý 1 bản ghi, runtime phải quản lý tới 1 triệu task. Nếu mỗi task xử lý 1.000 bản ghi, số task chỉ còn 1.000. Nhưng nếu mỗi chunk có 100.000 bản ghi, chỉ có 10 task; trên máy có 32 worker, nhiều worker có thể không có việc để chạy.

Không có kích thước chunk tốt cho mọi workload. Một task phải đủ lớn để chi phí điều phối nhỏ so với công việc hữu ích, nhưng đủ nhỏ để có nhiều đơn vị độc lập và phân phối tải hợp lý.

## 2. Mô hình chi phí: công việc hữu ích và overhead

Ký hiệu:

- \(g\): thời gian tính toán hữu ích của một task.
- \(h\): chi phí tạo, xếp lịch, chuyển giao và hoàn tất task (ước lượng trung bình).
- \(n\): số task.
- \(W\): tổng công việc hữu ích của toàn bộ pipeline.
- \(P\): số worker có thể thực thi đồng thời.

Với các task có chi phí tương tự, tổng thời gian lý tưởng để làm phần tính toán là xấp xỉ \(W/P\). Nếu có \(n\) task và mỗi task chịu overhead trung bình \(h\), tổng overhead có thể xấp xỉ \(nh\), chưa kể tranh chấp queue, đồng bộ và chi phí ghép kết quả:

\[
T \approx \frac{W}{P} + nh + T_{\text{coordination}}.
\]

Đây là mô hình đơn giản để suy nghĩ, không phải công thức dự đoán chính xác cho mọi scheduler. Trên thực tế, overhead có thể chồng lấp giữa các worker; một số task được tạo lười; và thời gian chờ tài nguyên có thể thay đổi theo tải.

### 2.1. Overhead chiếm tỷ lệ bao nhiêu?

Nếu xét một task riêng lẻ, tỷ lệ thời gian không làm công việc hữu ích là:

\[
\text{overhead ratio}=\frac{h}{g+h}.
\]

Giả sử chi phí điều phối trung bình là \(h=10\,\mu s\):

| Công việc hữu ích \(g\) | Tổng thời gian \(g+h\) | Tỷ lệ overhead |
| ---: | ---: | ---: |
| 10 \(\mu s\) | 20 \(\mu s\) | 50% |
| 90 \(\mu s\) | 100 \(\mu s\) | 10% |
| 190 \(\mu s\) | 200 \(\mu s\) | 5% |
| 990 \(\mu s\) | 1.000 \(\mu s\) | 1% |

Nếu muốn overhead dưới 5% theo mô hình này, \(g\) cần lớn hơn khoảng \(19h\). Con số đó chỉ là **minh họa**, vì \(h\) phải được đo trong môi trường thực tế và còn phụ thuộc cách tạo task, executor, contention, kích thước dữ liệu và runtime.

### 2.2. Vì sao chia quá nhỏ làm chậm?

Giả sử một triệu phần tử, mỗi phần tử chỉ cần \(2\,\mu s\) để xử lý, còn chi phí tạo/điều phối task là \(8\,\mu s\). Nếu tạo một task cho mỗi phần tử, mỗi task dành 80% thời gian cho overhead theo mô hình đơn giản. Gộp 500 phần tử vào một task làm phần tính toán hữu ích khoảng \(1.000\,\mu s\), trong khi chi phí điều phối task vẫn chỉ phát sinh một lần.

Gộp task không làm biến mất toàn bộ overhead: vẫn có chi phí phân chia dữ liệu, queue, đồng bộ và thu kết quả. Nhưng nó giảm số lần runtime phải quản lý công việc nhỏ.

## 3. Vì sao chia quá lớn cũng không tốt?

Task quá lớn làm giảm số đơn vị công việc độc lập. Nếu chỉ có 4 task trên máy 16 worker, tối đa 4 worker có việc ở giai đoạn đó; phần còn lại rảnh. Ngoài ra, nếu ba task hoàn thành nhanh và task cuối chậm gấp mười lần, thời gian hoàn tất toàn stage bị quyết định bởi task chậm.

Một cách nhìn hữu ích là **work/span model**:

- \(W\) (work): tổng lượng công việc cần thực hiện nếu cộng thời gian tính toán của tất cả task.
- \(S\) (span hoặc critical path): thời gian của đường phụ thuộc dài nhất nếu bỏ qua giới hạn số worker.

Với \(P\) worker, thời gian hoàn thành không thể nhỏ hơn:

\[
T_P \geq \max\left(\frac{W}{P}, S\right).
\]

Đây là cận dưới lý tưởng. Thời gian thật còn cộng overhead lập lịch, chờ dữ liệu, truyền mạng và tranh chấp tài nguyên.

**Parallelism tối đa theo lý thuyết** thường được biểu diễn bằng \(W/S\). Nếu chỉ tạo một vài task rất lớn, ta có thể không khai thác được mức song song vốn có trong bài toán.

```mermaid
flowchart LR
    subgraph COARSE["Hạt quá lớn"]
        A1["Task A"] --- A2["Task B"]
        A2 --- A3["Task C"]
    end
    subgraph FINE["Hạt nhỏ hơn"]
        B1["A1"] --- B2["A2"]
        B2 --- B3["A3"]
        B3 --- B4["A4"]
        B4 --- B5["A5"]
        B5 --- B6["A6"]
    end
```

Sơ đồ minh họa nhiều task độc lập hơn, không có nghĩa cứ tăng số task là tốt. Nếu các task quá nhỏ, lợi ích song song có thể bị overhead triệt tiêu.

## 4. Độ hạt và khả năng cân bằng tải

Trong một pipeline, thời gian xử lý mỗi phần tử có thể khác nhau. Ví dụ một số file có vài KB, file khác có vài GB; một số khách hàng có ít sự kiện, một khách hàng nóng có hàng triệu sự kiện.

### 4.1. Chunk cố định

Chia dữ liệu thành các chunk có cùng số phần tử:

```text
Chunk 1: 0..999
Chunk 2: 1000..1999
Chunk 3: 2000..2999
...```

Ưu điểm là đơn giản, dễ tính số task và giảm overhead. Nhược điểm là số phần tử bằng nhau không bảo đảm thời gian xử lý bằng nhau. Nếu chunk 3 chứa nhiều bản ghi phức tạp, worker xử lý chunk đó có thể kéo dài hơn nhiều.

### 4.2. Chunk động và work stealing

Với workload không đồng đều, có thể tạo nhiều chunk vừa phải và cho worker lấy việc khi rảnh. Trong work stealing, worker hết việc có thể lấy task từ hàng đợi worker khác (theo chính sách của runtime). Điều này cải thiện cân bằng tải, nhưng có thêm chi phí đồng bộ và có thể làm giảm locality nếu task bị chuyển xa dữ liệu.

### 4.3. Task quá nhỏ và task quá lớn

| Đặc điểm | Task quá nhỏ | Task quá lớn |
| --- | --- | --- |
| Overhead scheduler | Cao | Thấp |
| Cân bằng tải | Linh hoạt hơn | Khó san bằng task chậm |
| Mức song song | Nhiều task sẵn có | Có thể thiếu task |
| Bộ nhớ quản lý task | Có thể tăng mạnh | Ít metadata task hơn |
| Độ trễ khởi động | Nhiều lần dispatch | Ít dispatch |
| Locality | Dễ phân tán khỏi dữ liệu | Có thể giữ dữ liệu gần worker |
| Khả năng hủy/retry | Phạm vi nhỏ | Một task hỏng có thể phải làm lại nhiều việc |

**Độ hạt tốt** phụ thuộc phân bố thời gian xử lý, không chỉ số phần tử. Nếu thời gian mỗi bản ghi rất lệch, chunk động có thể tốt hơn chunk cố định; nếu công việc đều và dữ liệu đã partition tốt, chunk cố định thường dễ tối ưu.

## 5. Chọn độ hạt theo loại công việc

Không nên áp dụng một kích thước task cho mọi loại operator.

| Loại công việc | Cách chia thường phù hợp | Lý do |
| --- | --- | --- |
| CPU-bound, phép tính nhỏ lặp lại | Chunk đủ lớn để giảm dispatch | Tận dụng cache và giảm overhead |
| CPU-bound, thời gian mỗi phần tử lệch | Nhiều chunk vừa phải, dynamic scheduling | Worker rảnh có thể lấy phần còn lại |
| I/O-bound, gọi API/DB | Giới hạn số request đồng thời; batch nếu API hỗ trợ | Tránh cạn connection, quota và worker |
| Đọc/ghi file lớn | Chunk theo block hoặc partition | Tận dụng tuần tự I/O và locality |
| Streaming sự kiện | Batch theo kích thước hoặc thời gian, kết hợp backpressure | Cân bằng throughput và latency |
| Stateful theo khóa | Chia theo key/partition và giữ ownership | Tránh đồng bộ state không cần thiết |
| Tác vụ có side effect | Hạt đủ nhỏ để retry an toàn, dùng idempotency | Giảm phạm vi làm lại và tránh tác dụng phụ trùng |

### CPU-bound

Với CPU-bound, mỗi task nên làm đủ nhiều phép tính để overhead nhỏ hơn công việc. Có thể dùng `ForkJoinPool` để chia đệ quy một vùng dữ liệu thành các vùng nhỏ hơn đến khi đạt threshold.

### I/O-bound

Với I/O, task có thể dành phần lớn thời gian chờ mạng hoặc đĩa. Chia nhỏ hơn không nhất thiết làm tăng thông lượng nếu dịch vụ ngoài đã đạt quota. Cần giới hạn concurrency, timeout và connection pool. Một task chờ I/O lâu không nên chiếm vô hạn tài nguyên worker.

### Streaming

Trong streaming, batch lớn thường cải thiện throughput nhưng làm tăng thời gian chờ để gom đủ batch và tăng bộ nhớ. Batch nhỏ giảm latency nhưng tăng số lần dispatch và overhead. Có thể flush theo **kích thước tối đa hoặc thời gian tối đa** để tránh một luồng thưa phải chờ mãi mới đủ batch.

## 6. Chọn chunk size có kiểm soát

Một quy trình thực tế:

1. Đo chi phí xử lý một phần tử và chi phí dispatch trong môi trường mục tiêu.
2. Ước lượng thời gian hữu ích mong muốn mỗi task.
3. Chọn chunk đủ lớn để overhead chỉ chiếm phần nhỏ của task.
4. Bảo đảm số chunk lớn hơn số worker đủ nhiều để có cơ hội cân bằng tải.
5. Chạy thử với dữ liệu đại diện, gồm cả phân bố lệch và burst.
6. Đo queue wait, task duration, throughput, latency và bộ nhớ.
7. Thử các kích thước khác nhau; chọn theo mục tiêu SLA thay vì chỉ chọn cấu hình có throughput cao nhất.

### Một ví dụ ước lượng

Giả sử có 2.000.000 bản ghi, mỗi bản ghi cần trung bình \(5\,\mu s\) CPU, máy có 8 worker hiệu dụng. Tổng công việc hữu ích xấp xỉ:

\[
W = 2.000.000 \times 5\,\mu s = 10\,s.
\]

Cận dưới theo work là \(W/P=1,25\,s\), chưa xét critical path và overhead. Nếu chọn chunk 2.000 bản ghi, ta tạo 1.000 task; nếu chọn chunk 100.000 bản ghi, chỉ có 20 task. Cả hai đều nhiều hơn 8 worker, nhưng phương án 20 task có ít cơ hội cân bằng tải hơn khi một số chunk chứa dữ liệu chậm.

Nếu dispatch overhead là \(50\,\mu s\) mỗi task, tổng overhead danh nghĩa lần lượt khoảng 50 ms và 1 ms. Đây không phải dự đoán thời gian thực; nó chỉ cho thấy đánh đổi: chunk nhỏ tăng cơ hội cân bằng tải nhưng có nhiều dispatch hơn.

### Không tối ưu theo một con số duy nhất

| Mục tiêu | Chỉ số cần quan sát |
| --- | --- |
| Throughput cao | Records/second, bytes/second |
| Latency thấp | p50, p95, p99 end-to-end |
| CPU hiệu quả | CPU utilization, useful work, context switching |
| Queue ổn định | Queue depth, queue wait, backpressure time |
| Bộ nhớ ổn định | Heap, allocation rate, GC pause, buffer occupancy |
| Cân bằng tải | Task duration theo worker, idle time, work-steal count |

## 7. Gộp toán tử và ranh giới điều phối

Trong đồ thị dataflow, mỗi cạnh hoặc ranh giới task có thể tạo chi phí truyền dữ liệu, serialize, queue và scheduling. Nếu hai toán tử đơn giản luôn chạy nối tiếp trên cùng một worker, runtime có thể **fusion/chaining** chúng thành một task lớn hơn:

```text
Chưa gộp:
Source -> [Task: Parse] -> queue -> [Task: Filter] -> queue -> [Task: Map]

Sau fusion:
Source -> [Task: Parse -> Filter -> Map]
```

Fusion giảm dispatch và dữ liệu trung gian, nhưng có thể làm mất khả năng scale riêng từng operator. Nếu `Filter` rất nhẹ còn `Map` rất nặng, gộp chúng có thể khiến việc phân phối tải khó hơn. Nếu `Parse` có thể làm nghẽn toàn bộ nhánh, tách stage có thể giúp quan sát và điều chỉnh riêng.

### Khi nào nên tách task?

- Có bước I/O chậm cần pool hoặc giới hạn concurrency riêng.
- Có bước cần partition/shuffle hoặc chuyển dữ liệu sang worker khác.
- Có bước có thể chạy song song độc lập và đủ lớn để bù overhead.
- Cần cô lập lỗi, retry hoặc timeout theo từng bước.
- Cần buffer để hấp thụ burst và backpressure giữa các stage.

### Khi nào nên gộp?

- Các phép biến đổi nhỏ, thuần túy và luôn chạy cùng nhau.
- Dữ liệu trung gian nhỏ nhưng chi phí dispatch/serialize lớn so với tính toán.
- Giữ dữ liệu gần CPU/cache có lợi.
- Không cần scale hoặc quan sát riêng từng operator.

## 8. Ví dụ Java: chia đệ quy với ForkJoinPool

Ví dụ sau tính tổng một mảng số nguyên. Task chia vùng dữ liệu thành hai nửa cho đến khi kích thước vùng nhỏ hơn hoặc bằng **threshold**; khi đó task tính tuần tự. Threshold chính là quyết định độ hạt.

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;

public class GranularityForkJoinDemo {
    static final class SumTask extends RecursiveTask<Long> {
        private static final long serialVersionUID = 1L;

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
            SumTask left = new SumTask(
                    values, start, middle, threshold);
            SumTask right = new SumTask(
                    values, middle, end, threshold);

            left.fork();
            long rightResult = right.compute();
            long leftResult = left.join();
            return leftResult + rightResult;
        }
    }

    public static void main(String[] args) {
        int size = 10_000_000;
        int threshold = 100_000;
        long[] values = new long[size];

        for (int i = 0; i < values.length; i++) {
            values[i] = i % 1_000;
        }

        ForkJoinPool pool = new ForkJoinPool();
        try {
            long result = pool.invoke(
                    new SumTask(values, 0, values.length, threshold));
            System.out.println("elements=" + size);
            System.out.println("threshold=" + threshold);
            System.out.println("sum=" + result);
            System.out.println("parallelism=" + pool.getParallelism());
        } finally {
            pool.shutdown();
        }
    }
}
```

Lưu thành `GranularityForkJoinDemo.java`, biên dịch và chạy trên JDK 17 trở lên:

```text
javac GranularityForkJoinDemo.java
java GranularityForkJoinDemo
```

Tổng mong đợi:

\[
10.000 \times (0+1+\cdots+999)
=10.000\times499.500
=4.995.000.000.
\]

Số worker thực tế phụ thuộc cấu hình môi trường; kết quả tổng không đổi. Với threshold 100.000, cây đệ quy có khoảng 128 leaf task cho mảng 10 triệu phần tử (nếu chia đôi cân bằng). Giảm threshold làm tăng số leaf task và chi phí điều phối; tăng threshold làm giảm số task nhưng có thể giảm mức song song.

### Thử các threshold khác nhau

Hãy chạy lại với các giá trị như 10.000, 50.000, 100.000, 500.000 và 1.000.000. Không kết luận chỉ từ một lần chạy: thời gian còn chịu ảnh hưởng JIT warm-up, GC, tải máy, CPU frequency và các tiến trình khác. Khi benchmark nghiêm túc, nên dùng nhiều lần đo, warm-up và công cụ benchmark phù hợp như JMH.

## 9. Ví dụ CompletableFuture: chia dữ liệu thành batch

Với một executor hữu hạn, có thể tạo một future cho mỗi chunk thay vì mỗi phần tử. Ví dụ dưới đây minh họa phần cốt lõi; `values` và `cpuPool` được khởi tạo ở chương trình gọi:

```java
int batchSize = 50_000;
List<CompletableFuture<Long>> partials = new ArrayList<>();

for (int start = 0; start < values.length; start += batchSize) {
    final int from = start;
    final int to = Math.min(start + batchSize, values.length);

    partials.add(CompletableFuture.supplyAsync(() -> {
        long partial = 0;
        for (int i = from; i < to; i++) {
            partial += values[i];
        }
        return partial;
    }, cpuPool));
}

CompletableFuture<Long> total =
        CompletableFuture.allOf(
                partials.toArray(CompletableFuture[]::new))
                .thenApply(ignored -> partials.stream()
                        .mapToLong(CompletableFuture::join)
                        .sum());
```

Đây là đoạn mã minh họa, cần các import `java.util.ArrayList`, `java.util.List` và `java.util.concurrent.CompletableFuture`. `values` là mảng đã có, còn `cpuPool` là executor được tạo và đóng bởi ứng dụng.

Nếu mảng có \(N\) phần tử và batch size là \(B\), số future được tạo xấp xỉ:

\[
\left\lceil\frac{N}{B}\right\rceil.
\]

Batch lớn giảm số future nhưng có thể làm giảm số task sẵn sàng và kéo dài thời gian chờ một batch. Batch nhỏ tăng khả năng cân bằng tải nhưng tạo nhiều future và callback hơn.

**Lưu ý về giới hạn:** ví dụ trên tạo tất cả future ngay trong vòng lặp. Nó phù hợp với dữ liệu hữu hạn có số chunk vừa phải; với hàng triệu chunk hoặc nguồn không kết thúc, không nên xếp toàn bộ future vào bộ nhớ. Khi đó cần producer có giới hạn, semaphore, hàng đợi bounded hoặc xử lý theo từng đợt.

## 10. Batch size và backpressure trong streaming

Trong streaming, batch thường được hình thành từ một luồng phần tử liên tục. Có hai ngưỡng hay dùng:

- **Max batch size:** phát batch khi đủ \(B\) phần tử.
- **Max wait time:** phát batch khi đã chờ đủ thời gian \(t\), kể cả khi chưa đủ \(B\) phần tử.

Quy tắc flush theo kích thước **hoặc** thời gian giúp cân bằng throughput và latency. Nếu chỉ đợi đủ kích thước, một nguồn ít dữ liệu có thể giữ phần tử trong buffer quá lâu.

Trong Reactive Streams, demand được biểu diễn bằng `Subscription.request(n)`. Khi một toán tử gom batch, cần xác định:

- Demand ở downstream tính theo **batch** hay **phần tử**?
- Một batch chứa tối đa bao nhiêu phần tử?
- Bao nhiêu batch có thể đang chờ hoặc đang xử lý?
- Khi hủy subscription, batch chưa đủ kích thước được bỏ, flush hay lưu lại?
- Khi lỗi xảy ra, phần tử trong batch có được phát lại không?

**Backpressure không thay thế giới hạn concurrency.** Demand giới hạn phần tử được truyền theo giao thức; giới hạn concurrency kiểm soát số tác vụ đang chạy; bounded buffer kiểm soát dữ liệu đang chờ. Pipeline có thể cần cả ba.

## 11. Độ hạt, locality và chi phí truyền dữ liệu

Một task nhỏ dễ chuyển cho worker khác, nhưng việc di chuyển task có thể kéo theo dữ liệu hoặc state. Nếu dữ liệu lớn hơn nhiều so với công việc tính toán, chi phí truyền dữ liệu có thể vượt lợi ích song song.

Ví dụ:

- Task A đọc partition 0 và tính toán ngay tại worker có dữ liệu.
- Nếu scheduler chuyển task sang worker khác, phải truyền dữ liệu qua mạng hoặc đọc lại từ storage.
- Nếu task chỉ thực hiện phép tính rất nhỏ trên dữ liệu lớn, việc di chuyển task là quyết định tốn kém.

Đây là lý do scheduler phân tán thường cân nhắc **data locality**: ưu tiên chạy task gần dữ liệu hoặc state. Độ hạt quá nhỏ có thể làm tăng số lần di chuyển, serialization và quản lý metadata. Độ hạt quá lớn lại khiến partition nặng không thể chia cho nhiều worker.

### Data skew

Giả sử 8 partition có số bản ghi:

```text
P0: 100.000
P1: 100.000
P2: 100.000
P3: 100.000
P4: 100.000
P5: 100.000
P6: 100.000
P7: 1.300.000
```

Nếu một task xử lý mỗi partition, worker nhận P7 có thể chậm hơn hẳn. Chia P7 thành nhiều chunk nhỏ hơn giúp phân phối tải, nhưng nếu partition có state theo khóa, việc chia cần giữ đúng semantics và có bước hợp nhất state/kết quả.

## 12. Cách đo để tìm độ hạt phù hợp

Nên thu thập:

| Chỉ số | Dấu hiệu cần xem |
| --- | --- |
| Task duration (p50/p95/p99) | Task quá ngắn có thể bị overhead; đuôi dài cho thấy mất cân bằng |
| Scheduler queue wait | Task chờ lâu dù thời gian tính toán ngắn |
| Worker idle time | Có quá ít task hoặc phụ thuộc chưa sẵn sàng |
| Task count / allocation rate | Quá nhiều task nhỏ có thể tăng GC và metadata |
| Work-steal count | Có mất cân bằng hoặc hàng đợi cục bộ lệch không? |
| CPU utilization | CPU thấp có thể do I/O, lock, queue hoặc thiếu task |
| Backpressure time | Downstream không theo kịp hay buffer bị giới hạn? |
| Data movement / serialization bytes | Chi phí locality và exchange có quá lớn? |
| End-to-end latency | Batch lớn có làm tăng thời gian chờ gom dữ liệu? |

Đừng chỉ đo tổng thời gian chạy một lần. Hãy dùng dữ liệu đại diện, warm-up runtime/JIT, lặp nhiều lần và so sánh p50/p95. Nếu workload thay đổi mạnh theo thời gian, cần đánh giá lại cấu hình hoặc dùng adaptive batching nếu framework hỗ trợ.

## 13. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Một task cho mỗi phép toán rất nhỏ | Scheduling overhead lớn hơn phần tính hữu ích | Gộp thao tác hoặc tăng chunk |
| Một task cho toàn bộ dataset | Không đủ parallelism, khó retry và scale | Chia partition/chunk |
| Chunk quá lớn với dữ liệu lệch | Một worker trở thành straggler | Chunk nhỏ hơn hoặc dynamic scheduling |
| Tạo mọi future cùng lúc | Tốn heap, queue và callback | Giới hạn số future in-flight |
| Tăng worker mà không đo | Contention, context switch hoặc I/O saturation | Đo bottleneck trước khi scale |
| Chọn batch chỉ theo throughput | Latency có thể vượt SLA | Đo cả throughput và p95/p99 |
| Chia stateful operator tùy tiện | Race condition hoặc sai thứ tự theo key | Xác định state ownership và key partition |
| Bỏ qua locality | Tốn network/serialization | Đặt task gần dữ liệu khi có thể |

## 14. Bài tập áp dụng

### Bài 1 — Chọn kích thước chunk

Một pipeline xử lý 4 triệu bản ghi, mỗi bản ghi mất khoảng \(20\,\mu s\) CPU. Máy có 16 worker. Bạn cân nhắc chunk 100, 1.000, 10.000 và 100.000 bản ghi.

**Gợi ý:** chunk 100 tạo 40.000 task; chunk 1.000 tạo 4.000; chunk 10.000 tạo 400; chunk 100.000 chỉ tạo 40. Cần đo dispatch overhead, thời gian mỗi task và độ lệch dữ liệu. 40 task vẫn có thể song song trên 16 worker nhưng ít dư địa cân bằng tải hơn 400 task.

### Bài 2 — Dữ liệu lệch

Một partition có 70% dữ liệu, các partition còn lại rất nhỏ. Tăng số worker có giải quyết triệt để không?

**Gợi ý:** Không nếu mỗi partition chỉ được giao cho một task và partition nóng không thể chia. Cần xem xét sub-partition/chunk, salting key hoặc partial aggregation, nhưng phải giữ đúng ngữ nghĩa state và thứ tự.

### Bài 3 — Streaming batch

Nguồn chỉ phát 5 sự kiện/giây nhưng batch size là 1.000. Điều gì xảy ra nếu chỉ flush khi đủ batch?

**Gợi ý:** Batch có thể chờ rất lâu; latency cao dù buffer không đầy. Cần thêm max wait time hoặc cơ chế flush theo watermark/window.

### Bài 4 — Một future mỗi phần tử

Một danh sách có 10 triệu phần tử. Vì sao tạo 10 triệu `CompletableFuture` cùng lúc là rủi ro?

**Gợi ý:** Tốn bộ nhớ cho future/callback, queue có thể phình, tăng GC và gây áp lực scheduler. Chia batch, giới hạn in-flight hoặc dùng stream có demand.

### Bài 5 — Task duration không đều

Một số task mất 1 ms, một số mất 5 giây. Static chunk cố định có thể gặp vấn đề gì?

**Gợi ý:** Worker nhận chunk nặng trở thành straggler trong khi worker khác rảnh. Dynamic scheduling/work stealing với task đủ nhỏ có thể cải thiện cân bằng, nếu chi phí di chuyển và locality chấp nhận được.

## 15. Checklist chọn độ hạt

Trước khi chốt granularity cho một operator, hãy xác định:

1. Công việc hữu ích trung bình và phân bố thời gian mỗi phần tử.
2. Chi phí dispatch, queue, callback và ghép kết quả.
3. Số worker, mức song song tối đa và độ dài critical path.
4. Số chunk cần có để worker không bị thiếu việc.
5. Mức lệch tải giữa partition, key hoặc batch.
6. Dung lượng buffer, số task in-flight và giới hạn heap.
7. CPU, I/O, network và data locality.
8. Yêu cầu latency, throughput và fairness.
9. Khả năng retry, hủy và xử lý side effect theo từng task.
10. Cách đo và benchmark nhiều cấu hình trên dữ liệu đại diện.

## 16. Tổng kết

**Độ hạt tác vụ** quyết định scheduler phải quản lý bao nhiêu đơn vị công việc và mỗi đơn vị làm được bao nhiêu tính toán hữu ích. Task quá nhỏ làm tăng scheduling overhead, allocation và đồng bộ; task quá lớn làm giảm parallelism, khó cân bằng tải và tăng phạm vi retry.

Hãy bắt đầu từ mô hình chi phí và workload thực tế: đo thời gian hữu ích, overhead, phân bố task, critical path và giới hạn tài nguyên; sau đó thử nhiều chunk size, batch size hoặc threshold. Với CPU-bound, chia đệ quy và work stealing có thể hữu ích; với I/O-bound, giới hạn concurrency và connection quan trọng hơn; với streaming, batch phải đi cùng demand, buffer bounded và backpressure.

Không có một con số tối ưu cố định cho mọi pipeline. Một độ hạt phù hợp là độ hạt giúp **overhead đủ nhỏ, worker có đủ việc, tải được phân phối tốt và latency vẫn nằm trong yêu cầu**.
