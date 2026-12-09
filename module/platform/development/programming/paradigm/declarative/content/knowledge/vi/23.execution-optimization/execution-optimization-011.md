# Đo độ trễ, thông lượng và tài nguyên để kiểm chứng kế hoạch

Một kế hoạch thực thi được cho là tương đương với đặc tả vẫn cần được đánh giá trong điều kiện vận hành thực tế. Optimizer có thể chọn một physical plan hợp lệ, nhưng kế hoạch đó có thể chậm, tiêu tốn bộ nhớ, tạo nhiều I/O hoặc không chịu được tải đồng thời. Ngược lại, một benchmark cho thấy kế hoạch nhanh hơn cũng không chứng minh rằng nó giữ nguyên semantics.

Để kiểm chứng kế hoạch, cần đo ít nhất ba nhóm chỉ số: **độ trễ** (*latency*) cho biết một đơn vị công việc mất bao lâu; **thông lượng** (*throughput*) cho biết hệ thống hoàn thành bao nhiêu công việc trong một đơn vị thời gian; **tài nguyên** cho biết CPU, bộ nhớ, lưu trữ và mạng được tiêu thụ ra sao. Các chỉ số này phải được thu thập trên workload đại diện, với môi trường và phương pháp đo có thể lặp lại.

Bài học tập trung vào cách thiết kế phép đo, đọc execution plan, so sánh baseline với kế hoạch mới và diễn giải kết quả mà không nhầm benchmark hiệu năng với bằng chứng tính đúng.

## 1. Ba câu hỏi mà phép đo cần trả lời

Khi đánh giá một kế hoạch thực thi, hãy xác định rõ:

1. **Nó phản hồi nhanh đến đâu?** Đo thời gian từ lúc nhận công việc đến khi hoàn thành, bao gồm cả phân phối và tail latency.
2. **Nó xử lý được bao nhiêu công việc?** Đo số request, query, record hoặc task hoàn thành trong một đơn vị thời gian.
3. **Nó tiêu tốn bao nhiêu tài nguyên?** Đo CPU, memory, I/O, network, số thread, kết nối và chi phí hạ tầng liên quan.

Ví dụ, một kế hoạch join mới có thể giảm latency của một truy vấn từ 800 ms xuống 300 ms, nhưng tăng memory từ 200 MB lên 3 GB. Nếu hệ thống chạy một truy vấn thì có thể chấp nhận; nếu chạy hàng trăm truy vấn đồng thời thì memory mới là giới hạn.

Không có một chỉ số duy nhất đủ để kết luận kế hoạch tốt hơn. Cần đánh giá các chỉ số cùng nhau và theo mục tiêu của workload.

## 2. Độ trễ: không chỉ nhìn thời gian trung bình

Latency là thời gian một đơn vị công việc cần để hoàn tất. Tùy ranh giới đo, nó có thể gồm:

- Thời gian chờ trong hàng đợi.
- Thời gian parse và validate đặc tả.
- Thời gian lập kế hoạch hoặc lấy plan từ cache.
- Thời gian đọc dữ liệu và thực thi operator.
- Thời gian truyền kết quả về caller.
- Thời gian serialize hoặc ghi output.

Hãy xác định rõ điểm bắt đầu và kết thúc. Nếu chỉ đo thời gian chạy operator mà bỏ thời gian chờ, kết quả không đại diện cho trải nghiệm request end-to-end.

### 2.1. Mean, median và percentile

Các thống kê thường dùng:

| Chỉ số | Ý nghĩa |
| --- | --- |
| Mean | Trung bình cộng của các mẫu. |
| Median / p50 | Một nửa mẫu có latency nhỏ hơn hoặc bằng giá trị này. |
| p90 | 90% mẫu hoàn thành không lâu hơn giá trị này. |
| p95 | 95% mẫu hoàn thành không lâu hơn giá trị này. |
| p99 | 99% mẫu hoàn thành không lâu hơn giá trị này. |
| Max | Mẫu chậm nhất trong tập đo; nhạy với outlier và số lượng mẫu. |

Ví dụ:

<text color="secondary" size="sm">Latency của một workload trong một cửa sổ đo minh họa</text>

| Chỉ số | Baseline | Kế hoạch mới |
| --- | ---: | ---: |
| p50 | 80 ms | 55 ms |
| p95 | 240 ms | 110 ms |
| p99 | 900 ms | 650 ms |
| Mean | 125 ms | 82 ms |

Kế hoạch mới cải thiện rõ median và p95, nhưng p99 vẫn cao. Có thể một nhóm request gặp partition lớn, cache miss hoặc tranh chấp tài nguyên. Nếu chỉ nhìn mean, vấn đề tail latency dễ bị bỏ qua.

### 2.2. Tail latency

Tail latency là phần đuôi chậm của phân phối, thường được quan tâm ở p95, p99 hoặc percentile cao hơn. Nó có thể bị chi phối bởi:

- Garbage collection hoặc memory pressure.
- I/O chậm, cache miss hoặc page fault.
- Data skew khiến một partition lớn hơn các partition khác.
- Lock contention, thread pool hoặc connection pool cạn.
- Retry, timeout hoặc dịch vụ phụ thuộc phản hồi chậm.
- Hàng đợi tăng khi hệ thống gần bão hòa.

Một hệ thống có p50 tốt nhưng p99 rất xấu vẫn có thể vi phạm SLO của người dùng. Cần xem phân phối latency, không chỉ một con số tổng hợp.

### 2.3. Histogram và percentile

Histogram chia latency thành các bucket. Chúng hữu ích khi tổng hợp từ nhiều instance hoặc nhiều tiến trình. Không nên lấy trung bình các p99 riêng lẻ để tạo p99 toàn hệ thống; cần histogram có bucket tương thích hoặc dữ liệu mẫu phù hợp để tính lại phân vị.

Khi so sánh, hãy dùng cùng đơn vị, cùng ranh giới bucket và cùng cửa sổ thời gian. Với workload có đuôi dài, biểu đồ log scale có thể giúp nhìn rõ cả phần latency thấp lẫn phần rất cao.

## 3. Thông lượng: số công việc hoàn thành trong một đơn vị thời gian

Throughput có thể được đo bằng:

- Requests per second (req/s).
- Queries per second (QPS).
- Transactions per second (TPS).
- Rows hoặc records per second.
- Bytes per second.
- Jobs hoàn thành mỗi phút.

Đơn vị phải phù hợp với công việc. Một query trả một dòng và một query quét hàng tỷ dòng không nên được xem như cùng một đơn vị khối lượng nếu chỉ báo cáo QPS.

### 3.1. Offered load và achieved throughput

- **Offered load:** lượng công việc client cố gắng gửi vào hệ thống.
- **Achieved throughput:** lượng công việc hệ thống thực sự hoàn thành.

Khi offered load thấp, hệ thống có thể hoàn thành gần như toàn bộ request. Khi tải tăng vượt khả năng xử lý, hàng đợi dài ra, latency tăng và achieved throughput có thể chững lại hoặc giảm.

Đừng nhầm số request được gửi với số request đã hoàn tất thành công. Báo cáo cần phân biệt completed, failed, rejected, timed out và still queued.

### 3.2. Throughput phải đi cùng chất lượng dịch vụ

Một hệ thống có thể tăng throughput bằng cách xếp hàng nhiều request hơn. Nếu latency tăng vượt SLO, đó không phải cải thiện hữu ích.

Khi báo cáo throughput, hãy kèm:

- Latency p50/p95/p99.
- Tỷ lệ lỗi và timeout.
- Số request đang chờ.
- Mức sử dụng tài nguyên.
- Điều kiện concurrency và kích thước dữ liệu.

### 3.3. Throughput ổn định khác với throughput đỉnh

Throughput đỉnh trong vài giây có thể cao hơn mức hệ thống duy trì lâu dài. Benchmark cần có giai đoạn đủ dài để quan sát queue growth, GC, cache churn, compaction, checkpoint hoặc các tác vụ nền.

## 4. Mức sử dụng và hiệu quả tài nguyên

Tài nguyên cần đo tùy kiến trúc, nhưng thường gồm:

| Tài nguyên | Chỉ số gợi ý | Điều cần quan sát |
| --- | --- | --- |
| CPU | CPU time, utilization, cycles, instructions | Tính toán, serialization, lock hoặc busy waiting. |
| Memory | Heap, RSS, allocation rate, peak memory | Buffer, cache, object churn, spill và GC. |
| Storage | Read/write bytes, IOPS, queue depth, latency | Full scan, random I/O, temporary files, spill. |
| Network | Bytes/s, packets, round-trip latency | Shuffle, remote scan, transfer giữa service. |
| Threads | Active/blocked threads, context switches | Thread pool saturation và contention. |
| Connections | Pool usage, wait time, timeout | Database hoặc remote service bị nghẽn. |
| Accelerator | GPU utilization, transfer, device memory | Chi phí copy dữ liệu và mức sử dụng thiết bị. |

### 4.1. Peak memory quan trọng hơn trung bình trong nhiều workload

Một hash join có thể cần memory lớn theo số dòng ở build side. Mức memory trung bình thấp không bảo đảm không có spike khi xử lý partition lớn.

Hãy đo peak hoặc high-water mark theo query/task, đồng thời xem số lần spill ra disk. Spill có thể giúp tránh lỗi hết bộ nhớ nhưng thường làm latency và I/O tăng đáng kể.

### 4.2. CPU utilization cao không tự động là xấu

CPU 90% có thể là dấu hiệu hệ thống đang tận dụng tốt CPU nếu throughput cao và latency ổn định. Cũng có thể là dấu hiệu một query tiêu tốn CPU quá mức hoặc một vòng lặp không hiệu quả.

Hãy kết hợp utilization với throughput, latency, CPU time trên mỗi request và profile. Mục tiêu không nhất thiết là CPU thấp nhất; mục tiêu là hoàn thành công việc đúng với chi phí và SLO phù hợp.

### 4.3. Chuẩn hóa tài nguyên theo đơn vị công việc

So sánh tổng CPU giữa hai lần chạy có thể gây hiểu lầm nếu throughput khác nhau. Có thể tính:

\[
CPU\ per\ request = \frac{Total\ CPU\ time}{Completed\ requests}
\]

Tương tự:

- Bytes đọc trên mỗi query.
- MB peak memory trên mỗi concurrent task.
- Chi phí compute trên mỗi triệu record.
- Network bytes trên mỗi kết quả trả về.

Các chỉ số chuẩn hóa giúp đánh giá hiệu quả khi workload hoặc throughput khác nhau.

## 5. Quan hệ giữa concurrency, latency và throughput

Khi tăng số công việc đồng thời, throughput thường tăng cho đến khi một tài nguyên trở thành nút thắt. Sau điểm đó, thêm concurrency có thể chỉ làm hàng đợi và latency tăng.

Một quan hệ hữu ích là định luật Little:

\[
L = \lambda W
\]

Trong đó:

- `L`: số công việc trung bình đang ở trong hệ thống, gồm cả đang xử lý và chờ.
- `λ`: throughput trung bình, tính theo công việc mỗi giây.
- `W`: thời gian trung bình một công việc ở trong hệ thống.

Ví dụ, nếu hệ thống hoàn thành 200 request/giây và trung bình có 1.000 request đang trong hệ thống, thời gian trung bình tương ứng là khoảng 5 giây theo mô hình ổn định. Nếu latency tăng mà throughput không tăng, số request đang chờ có thể đang tích lũy.

### 5.1. Saturation point

Saturation point là vùng tải mà một tài nguyên hoặc thành phần gần đạt giới hạn. Dấu hiệu có thể là:

- CPU duy trì gần tối đa và throughput không tăng.
- Queue depth hoặc wait time tăng nhanh.
- Connection pool thường xuyên cạn.
- Storage latency tăng khi IOPS đạt giới hạn.
- Memory pressure gây GC liên tục hoặc spill.
- Error/timeout rate tăng theo offered load.

Benchmark nên tìm vùng saturation, không chỉ đo một mức concurrency tùy ý.

### 5.2. Amdahl's Law và giới hạn tăng tốc

Nếu một phần công việc bắt buộc tuần tự, tăng số worker không thể tăng tốc toàn bộ chương trình vô hạn.

\[
Speedup(N) = \frac{1}{(1-P) + \frac{P}{N}}
\]

Trong đó `P` là phần có thể song song và `N` là số worker. Nếu 80% công việc có thể song song, phần 20% tuần tự vẫn giới hạn speedup tối đa ở mức 5 lần trong mô hình lý tưởng.

Chi phí điều phối, đồng bộ và truyền dữ liệu thực tế còn làm speedup thấp hơn.

## 6. Thiết kế workload đại diện

Một benchmark chỉ có ý nghĩa khi workload phản ánh công việc thực tế hoặc giả thuyết cần kiểm tra.

Hãy mô tả:

- Phân bố kích thước input.
- Số dòng, số cột, kiểu dữ liệu và tỷ lệ null.
- Data skew, cardinality và duplicate.
- Tỷ lệ cache hit/miss.
- Tỷ lệ đọc/ghi.
- Tỷ lệ truy vấn ngắn/dài.
- Concurrency và burst pattern.
- Tỷ lệ lỗi hoặc dữ liệu bất thường.
- Tần suất thay đổi schema, partition hoặc thống kê.

### 6.1. Không chỉ benchmark một dataset nhỏ

Dataset nhỏ có thể nằm hoàn toàn trong cache, không đại diện cho workload production cần đọc từ disk hoặc remote storage. Dataset lớn có thể bộc lộ memory pressure, spill, shuffle và data skew.

Hãy chọn nhiều kích thước phù hợp, chẳng hạn small, typical và large, đồng thời ghi rõ kích thước và cách tạo dữ liệu.

### 6.2. Data skew

Nếu một key xuất hiện trong 70% record, một số partition hoặc nhóm aggregate có thể lớn hơn hẳn các nhóm khác. Workload phân bố đều sẽ che giấu vấn đề này.

Benchmark nên có cả dữ liệu cân bằng và dữ liệu lệch nếu skew có thể xảy ra trong thực tế.

### 6.3. Dữ liệu nhạy cảm

Không cần dùng dữ liệu production có thông tin cá nhân hoặc bí mật để benchmark. Có thể tạo fixture tổng hợp giữ lại phân bố kích thước, cardinality, skew và null rate mà không sao chép giá trị nhạy cảm.

## 7. Mô hình tải: closed-loop và open-loop

Cách load generator gửi công việc ảnh hưởng mạnh đến kết quả đo.

### 7.1. Closed-loop load

Client gửi một request, chờ hoàn thành rồi mới gửi request tiếp theo. Với nhiều virtual users, mỗi user duy trì số request đang bay cố định.

Ưu điểm:

- Dễ mô phỏng client chờ kết quả rồi mới làm tiếp.
- Dễ kiểm soát số request đồng thời.

Hạn chế:

- Khi server chậm, client tự giảm tốc độ gửi.
- Có thể che giấu độ trễ tăng dưới tải cao vì offered load giảm theo phản hồi.

### 7.2. Open-loop load

Load generator phát request theo lịch hoặc tốc độ mục tiêu, độc lập với thời gian phản hồi trước đó.

Ưu điểm:

- Phù hợp với hệ thống nhận sự kiện hoặc traffic có arrival rate bên ngoài.
- Giúp quan sát queue buildup khi server không theo kịp tải.

Hạn chế:

- Cần giới hạn queue và theo dõi request chưa hoàn thành.
- Load generator phải đủ năng lực phát tải.

### 7.3. Coordinated omission

Coordinated omission xảy ra khi load generator không ghi nhận các request lẽ ra phải được gửi trong thời gian hệ thống bị chậm, vì nó đang chờ request trước hoàn tất. Kết quả latency có thể trông tốt hơn thực tế.

Để giảm rủi ro:

- Chọn load model phù hợp với traffic thật.
- Với open-loop, ghi nhận cả độ trễ so với thời điểm dự kiến gửi và thời điểm hoàn thành.
- Dùng công cụ có cách xử lý coordinated omission được tài liệu hóa.
- Báo cáo offered load, achieved throughput và số request bị queue/drop.

## 8. Đo execution plan thay vì chỉ đo tổng thời gian

Khi tối ưu SQL hoặc pipeline, cần xem operator nào tiêu tốn thời gian và dữ liệu trung gian ở đâu.

Các thông tin hữu ích trong execution plan:

- Estimated rows và actual rows.
- Số lần operator được gọi/loop.
- Rows vào và ra từng operator.
- Actual time hoặc elapsed time theo node.
- Buffer/cache hit, disk read hoặc bytes scan nếu engine cung cấp.
- Memory peak, spill và temporary data.
- Network/shuffle bytes.
- Join strategy và aggregate strategy.
- Wait time hoặc blocking operator.

### 8.1. Estimated cardinality và actual cardinality

Optimizer dùng thống kê để ước lượng số dòng. Nếu estimated rows khác actual rows nhiều bậc độ lớn, nó có thể chọn join order hoặc memory grant không phù hợp.

Ví dụ:

| Operator | Estimated rows | Actual rows |
| --- | ---: | ---: |
| Scan orders | 1.000.000 | 980.000 |
| Filter status = PAID | 10.000 | 420.000 |
| Join customers | 12.000 | 510.000 |

Ước lượng filter thấp hơn thực tế nhiều lần có thể khiến optimizer chọn nested loop hoặc cấp memory không phù hợp. Cần kiểm tra statistics, histogram, correlation giữa cột hoặc parameter sensitivity.

### 8.2. Thời gian operator không nhất thiết cộng trực tiếp

Trong plan có parallel execution hoặc pipeline execution, thời gian operator có thể chồng lấp. Cộng tất cả node time có thể lớn hơn elapsed time tổng. Hãy hiểu cách engine định nghĩa từng trường trước khi so sánh.

### 8.3. EXPLAIN và EXPLAIN ANALYZE

Nhiều database cung cấp `EXPLAIN` để xem kế hoạch ước lượng và `EXPLAIN ANALYZE` hoặc cơ chế tương tự để chạy query và thu thập số liệu thực tế.

Ví dụ cú pháp phổ biến, tùy database:

```sql
EXPLAIN ANALYZE
SELECT customer_id, SUM(amount)
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
```

`EXPLAIN ANALYZE` thường thực sự thực thi truy vấn. Với câu lệnh ghi dữ liệu, function có side effect hoặc query tốn tài nguyên, cần đánh giá môi trường và tác động trước khi chạy. Cú pháp, mức chi tiết và semantics khác nhau giữa PostgreSQL, MySQL, SQL Server, Oracle và các engine phân tích.

## 9. Kiểm chứng kế hoạch SQL bằng một quy trình có kiểm soát

Ví dụ truy vấn:

```sql
SELECT c.region, SUM(o.amount) AS revenue
FROM customers c
JOIN orders o ON o.customer_id = c.id
WHERE c.active = TRUE
  AND o.status = 'PAID'
GROUP BY c.region;
```

Quy trình đo:

1. Chạy `EXPLAIN` để ghi lại plan được chọn.
2. Chạy cơ chế actual plan trên dữ liệu thử nghiệm an toàn.
3. Ghi estimated/actual rows tại từng operator.
4. Xác định scan, join, aggregate hoặc sort gây chi phí chính.
5. Ghi CPU, I/O, memory và spill nếu engine cung cấp.
6. Thay đổi một yếu tố, ví dụ index hoặc thống kê, rồi đo lại.
7. So sánh kết quả và semantics của truy vấn trước/sau.

### 9.1. Index có thể giảm I/O nhưng tăng chi phí ghi

Một index giúp query đọc nhanh hơn nhưng tốn dung lượng và phải được cập nhật khi insert/update/delete. Benchmark chỉ query đọc có thể bỏ qua chi phí ghi phát sinh.

Nếu workload có cả đọc và ghi, hãy đo hỗn hợp operation và chi phí duy trì index.

### 9.2. Cache nóng và cache lạnh

Lần chạy đầu có thể đọc disk; lần sau dữ liệu đã nằm trong buffer cache. Cần xác định mục tiêu benchmark là cold-start, warm steady-state hay cả hai.

Không được so baseline ở cache lạnh với candidate ở cache nóng. Nếu cần đo cold cache, phải có quy trình reset hợp lệ và ghi rõ tác động tới môi trường.

### 9.3. Parameter sensitivity

Một query có thể chạy rất nhanh với parameter chọn ít dòng nhưng chậm với parameter chọn phần lớn bảng. Hãy benchmark nhiều giá trị đại diện, không chỉ một parameter thuận lợi.

## 10. Đo Java và Java Stream một cách đáng tin cậy

Java chạy trên JVM có JIT compilation, garbage collection và runtime optimization. Đo một lần bằng `System.nanoTime()` quanh một method ngắn thường không đủ để đánh giá.

Các yếu tố cần quan tâm:

- Warmup để JVM biên dịch code nóng.
- Fork process để tránh nhiễu trạng thái runtime giữa benchmark.
- Nhiều iteration và sample đủ lớn.
- Ngăn dead-code elimination bằng cách tiêu thụ kết quả.
- Tránh benchmark chỉ đo setup hoặc allocation không thuộc mục tiêu.
- Kiểm soát dữ liệu, GC, heap và thread count.

### 10.1. Dùng JMH cho microbenchmark

JMH là framework phổ biến để benchmark code JVM. Ví dụ minh họa:

```java
@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(2)
public class StreamBenchmark {
    private List<Integer> values;

    @Setup
    public void setup() {
        values = IntStream.range(0, 100_000)
            .boxed()
            .toList();
    }

    @Benchmark
    public long sequentialStream() {
        return values.stream()
            .filter(value -> (value & 1) == 0)
            .mapToLong(Integer::longValue)
            .sum();
    }

    @Benchmark
    public long parallelStream() {
        return values.parallelStream()
            .filter(value -> (value & 1) == 0)
            .mapToLong(Integer::longValue)
            .sum();
    }
}
```

Benchmark này so sánh hai pipeline trên một list được chuẩn bị trước. Nó không đại diện cho mọi workload: dữ liệu nằm trong memory, phép tính nhẹ và không có I/O. Cần chạy trên môi trường JMH được cấu hình đúng và xem cả allocation, GC, CPU và độ biến thiên giữa fork.

### 10.2. Tránh dead-code elimination và constant folding không mong muốn

Nếu kết quả không được sử dụng, compiler/JIT có thể loại bỏ phần tính toán. JMH cung cấp cơ chế như trả về kết quả hoặc `Blackhole` để làm kết quả được tiêu thụ.

Không nên dùng một input hằng duy nhất nếu muốn đo công việc thực tế; JIT có thể tối ưu đặc biệt cho trường hợp đó. Dùng state/parameter đại diện và hiểu điều gì đang được benchmark.

### 10.3. Microbenchmark khác với benchmark ứng dụng

JMH phù hợp để so sánh một method hoặc phép tính cô lập. Nó không tự đo database latency, HTTP overhead, serialization, queueing hay hành vi của toàn hệ thống.

Đối với ứng dụng end-to-end, cần load test hoặc benchmark tích hợp trên môi trường gần production và đo đầy đủ các tầng.

## 11. Profiling để giải thích vì sao kế hoạch chậm

Benchmark cho biết điều gì xảy ra; profiling giúp tìm nguyên nhân.

Các kỹ thuật thường dùng:

- CPU sampling hoặc flame graph để tìm method chiếm CPU.
- Allocation profiling để tìm object churn.
- Heap analysis để tìm retained object hoặc leak.
- GC log để xem pause, allocation rate và promotion.
- I/O profiling để tìm file hoặc block device chậm.
- Network tracing để đo transfer và round-trip.
- Lock profiling để tìm contention.
- Query plan analysis để tìm operator và cardinality sai.

### 11.1. CPU-bound và I/O-bound

Nếu CPU thấp nhưng latency cao, có thể task đang chờ disk, network, lock hoặc remote service. Tăng số CPU worker không giải quyết được nút thắt này và có thể làm tăng queue ở dependency.

Nếu CPU cao và profile tập trung ở một expression, tối ưu biểu thức hoặc giảm dữ liệu trước đó có thể hiệu quả hơn tăng concurrency.

### 11.2. Flame graph không phải biểu đồ thời gian tuyệt đối

Flame graph thường biểu diễn tỷ lệ mẫu stack theo thời gian CPU hoặc một loại event được thu thập. Nó giúp tìm hot path, nhưng cần đọc đúng loại profile. CPU flame graph không cho biết toàn bộ thời gian request chờ I/O.

### 11.3. Profiling có overhead

Instrumentation, tracing hoặc sampling có thể ảnh hưởng kết quả. Hãy dùng cấu hình phù hợp, đo overhead nếu cần và không so benchmark có profiler nặng với benchmark không profiler như thể chúng cùng điều kiện.

## 12. Thiết kế phép thử A/B giữa hai kế hoạch

Khi so baseline và candidate, thay đổi càng ít yếu tố càng dễ diễn giải.

Một quy trình cơ bản:

1. Chọn workload và fixture cố định.
2. Xác nhận hai kế hoạch trả kết quả tương đương.
3. Chạy warmup theo cùng quy trình.
4. Đo baseline và candidate trong điều kiện tương đương.
5. Lặp nhiều lần hoặc dùng nhiều fork.
6. Ghi latency distribution, throughput và tài nguyên.
7. Báo cáo độ biến thiên và khoảng tin cậy khi phù hợp.
8. Lặp lại trên kích thước dữ liệu và mức concurrency khác.

### 12.1. Tránh thay đổi môi trường giữa hai lượt

CPU frequency, thermal throttling, background jobs, network load, cache state, database statistics và GC có thể thay đổi kết quả. Hãy giữ môi trường ổn định hoặc luân phiên thứ tự chạy để giảm bias.

Ví dụ, chạy tất cả baseline trước rồi tất cả candidate sau có thể khiến candidate được đo trong thời điểm máy ít tải hơn. Có thể xen kẽ hoặc randomize thứ tự chạy nếu setup cho phép.

### 12.2. Lặp lại và báo cáo độ không chắc chắn

Một lần chạy nhanh hơn 3% có thể nằm trong nhiễu. Hãy xem phân phối qua nhiều lần chạy, độ lệch, confidence interval hoặc bootstrap khi phù hợp. Không nên chỉ chọn lần tốt nhất.

### 12.3. Dùng cùng điều kiện dừng

Hai kế hoạch cần cùng số lượng công việc hoàn thành hoặc cùng cửa sổ đo, cùng cách xử lý warmup và cùng tiêu chí loại bỏ outlier. Nếu một candidate bị timeout nhiều hơn, không thể chỉ so latency của các request thành công.

## 13. Chọn chỉ số theo loại hệ thống

Không phải workload nào cũng ưu tiên cùng một mục tiêu.

| Loại workload | Chỉ số quan trọng |
| --- | --- |
| API tương tác | p50/p95/p99 latency, error rate, req/s, queue time |
| Batch processing | Total completion time, records/s, CPU hours, peak memory, spill |
| SQL analytics | Query latency, rows scanned, bytes read, shuffle, memory, spill |
| Stream processing | Event throughput, end-to-end lag, checkpoint time, backpressure |
| Build/compiler | Build time, incremental time, CPU, peak RSS, cache hit |
| Java Stream in-process | Time/op, throughput, allocation/op, GC, CPU utilization |
| Desired-state controller | Reconcile duration, queue depth, API calls, convergence time, retries |

### 13.1. Batch workload

Với batch, thời gian hoàn tất toàn bộ job có thể quan trọng hơn latency từng record. Cần đo cả throughput dài hạn, peak memory và khả năng phục hồi khi retry.

### 13.2. Interactive workload

Với API hoặc truy vấn tương tác, p95/p99 và error rate thường quan trọng. Throughput cao nhưng tail latency vượt SLO vẫn là thất bại.

### 13.3. Streaming workload

Với stream, throughput có thể bằng tốc độ nhận event nhưng lag vẫn tăng nếu consumer xử lý chậm hơn tốc độ đến trong các khoảng thời gian cao điểm. Đo end-to-end lag và backlog, không chỉ event/s.

## 14. SLO và ngưỡng chấp nhận

Benchmark cần được đánh giá theo mục tiêu dịch vụ (*Service Level Objective*, SLO) hoặc ngưỡng sản phẩm.

Ví dụ:

```text
Workload: API đọc báo cáo
Load: 250 requests/second trong 30 phút
SLO: p95 < 300 ms
SLO: p99 < 900 ms
SLO: error rate < 0.1%
Resource budget: peak RSS < 4 GB mỗi instance
```

Các con số này chỉ là ví dụ. Ngưỡng thực tế cần xuất phát từ yêu cầu sản phẩm và năng lực hạ tầng.

Một candidate có thể nhanh hơn baseline nhưng vẫn không đạt SLO. Ngược lại, nếu cả hai đều đạt SLO, candidate dùng ít CPU và memory hơn có thể giúp giảm chi phí hoặc tăng capacity.

### 14.1. Error budget và lỗi đo

Khi so sánh, cần tính request lỗi và timeout vào đánh giá. Chỉ tính latency của request thành công có thể khiến candidate trông nhanh hơn vì request chậm đã bị loại.

### 14.2. Capacity headroom

Đừng thiết kế chỉ vừa đủ cho tải trung bình. Cần headroom cho burst, tăng trưởng dữ liệu, failover và tác vụ nền. Benchmark nên thử tải đỉnh dự kiến và kịch bản suy giảm một phần tài nguyên.

## 15. Chi phí và hiệu quả trên mỗi đơn vị công việc

Tối ưu có thể nhắm tới giảm chi phí thay vì chỉ giảm latency.

Ví dụ chỉ số:

- CPU milliseconds trên mỗi query.
- GB-hour memory trên mỗi batch.
- Storage I/O bytes trên mỗi triệu record.
- Chi phí compute trên mỗi báo cáo.
- Network bytes trên mỗi partition shuffle.
- Năng lượng hoặc chi phí accelerator nếu môi trường có đo.

Nếu candidate tăng latency 5% nhưng giảm CPU 40% và vẫn đạt SLO, đó có thể là lựa chọn tốt hơn cho workload batch. Quyết định phụ thuộc mục tiêu, không có một chỉ số thắng tuyệt đối.

## 16. Những sai lệch phổ biến khi benchmark

| Sai lệch | Hậu quả | Cách giảm thiểu |
| --- | --- | --- |
| Chỉ đo một lần | Kết quả chịu nhiễu ngẫu nhiên | Lặp lại và báo cáo phân phối. |
| Chỉ báo mean | Che giấu tail latency | Báo p50/p95/p99 và histogram. |
| Dataset quá nhỏ | Toàn bộ dữ liệu nằm trong cache | Dùng kích thước và skew đại diện. |
| So cache lạnh với cache nóng | So sánh không công bằng | Kiểm soát và ghi rõ cache state. |
| Load generator tự chậm lại | Che giấu latency khi server nghẽn | Chọn open/closed loop có chủ đích; ghi offered load. |
| Không đo request lỗi | Candidate timeout nhiều có vẻ nhanh | Báo success, failure, timeout và rejection. |
| JMH không warmup/fork | JVM chưa ổn định | Dùng cấu hình warmup, measurement và fork phù hợp. |
| Kết quả không được tiêu thụ | JIT loại bỏ phép tính | Trả kết quả hoặc dùng Blackhole. |
| Chỉ benchmark micro | Bỏ qua I/O và queueing | Bổ sung integration/load test. |
| Chỉ benchmark CPU | Bỏ qua memory và I/O | Thu thập profile đa tài nguyên. |
| Chạy nền không kiểm soát | Nhiễu giữa các lượt | Cô lập máy hoặc ghi nhận tải nền. |
| Benchmark plan nhưng không kiểm tra output | Có thể tối ưu sai semantics | Xác nhận equivalence trước và sau. |

## 17. Báo cáo kết quả có thể tái lập

Một báo cáo benchmark nên ghi:

- Mục tiêu và giả thuyết.
- Phiên bản engine, runtime, compiler và connector.
- Hardware, OS, JVM flags, database config và network setup.
- Dataset, schema, cardinality, skew và cách tạo fixture.
- Query/specification và execution plan.
- Warmup, measurement duration, iteration, fork.
- Load model, offered load và concurrency.
- Latency distribution, throughput, error rate.
- CPU, memory, I/O, network, GC và spill.
- Cách xác nhận kết quả tương đương.
- Các giới hạn, yếu tố gây nhiễu và cách tái chạy.

### 17.1. Lưu plan và cấu hình cùng kết quả

Nếu chỉ lưu số latency mà không lưu query, plan, engine version và dataset, người khác khó tái hiện. Nên gắn ID cho workload và artifact của mỗi lần chạy.

### 17.2. Không trộn dữ liệu nhạy cảm vào artifact

Execution plan, logs và benchmark fixture có thể chứa literal, tên bảng hoặc dữ liệu. Hãy lọc secret và thông tin nhạy cảm trước khi chia sẻ báo cáo.

## 18. Ví dụ: so sánh hai kế hoạch tổng hợp

Giả sử cần tính tổng doanh thu theo khu vực từ 100 triệu đơn hàng.

**Kế hoạch A:** quét toàn bộ bảng, lọc trạng thái, sau đó hash aggregate.

**Kế hoạch B:** dùng index/partition pruning để chỉ đọc đơn đã thanh toán, rồi partial aggregate theo partition và combine.

Benchmark minh họa:

| Chỉ số | Kế hoạch A | Kế hoạch B |
| --- | ---: | ---: |
| Elapsed time | 42 s | 19 s |
| Rows scanned | 100 triệu | 28 triệu |
| CPU time | 95 CPU-s | 52 CPU-s |
| Peak memory | 2.1 GB | 1.4 GB |
| Spill to disk | 8 GB | 0 GB |
| Output rows | 120 | 120 |

Kế hoạch B có vẻ tốt hơn về latency và tài nguyên. Trước khi kết luận:

1. Xác nhận 120 dòng output tương đương theo giá trị và multiplicity.
2. Kiểm tra null, duplicate và decimal precision.
3. Xác nhận fixture có cả partition rỗng và partition skew.
4. Chạy nhiều lần với cache state được kiểm soát.
5. Thử concurrency dự kiến để kiểm tra memory tổng.
6. So sánh actual rows với estimates và kiểm tra plan có ổn định theo parameter.

Nếu kết quả đúng và lợi ích lặp lại trên workload đại diện, có cơ sở chấp nhận kế hoạch B. Một lần chạy nhanh hơn chưa đủ.

## 19. Quy trình kiểm chứng kế hoạch từ đầu đến cuối

1. **Xác định mục tiêu:** latency, throughput, tài nguyên, chi phí hay capacity?
2. **Chọn workload:** kích thước, skew, null, concurrency và phân bố request đại diện.
3. **Xác nhận semantics:** output, duplicate, order, error và side effect phải đúng.
4. **Thu baseline:** lưu plan, latency distribution, throughput và tài nguyên.
5. **Đọc plan:** tìm estimated/actual cardinality, operator tốn kém và wait/spill.
6. **Thay một yếu tố:** index, rewrite, parallelism, partition hoặc configuration.
7. **Đo candidate:** dùng cùng môi trường, fixture, load model và thời gian đo.
8. **Phân tích tail và saturation:** xem p95/p99, queue, error và resource ceiling.
9. **Profile nguyên nhân:** CPU, allocation, GC, I/O, network hoặc lock contention.
10. **Lặp và đánh giá độ tin cậy:** nhiều iteration, fork và workload size.
11. **Đối chiếu SLO/cost:** candidate có đạt mục tiêu và còn headroom không?
12. **Lưu báo cáo:** đủ artifact để tái lập và theo dõi regression.

## 20. Liên hệ với lập trình khai báo

Trong lập trình khai báo, đặc tả logic mô tả điều cần đạt; engine chọn cách thực hiện. Người dùng không nhất thiết biết engine dùng index scan, hash join, vectorized execution hay parallel reduction. Nhưng họ cần có cách kiểm chứng kế hoạch được chọn có hiệu quả trong workload thực tế.

Đo lường bổ sung cho kiểm chứng semantics:

- **Correctness check** xác nhận plan giữ nguyên kết quả và hành vi được cam kết.
- **Performance measurement** cho biết plan cần bao lâu và tiêu tốn bao nhiêu tài nguyên.
- **Profiling** giải thích phần nào tạo ra chi phí.
- **Load/capacity test** xác định hệ thống chịu được mức tải nào mà vẫn đạt SLO.

Các hoạt động này trả lời những câu hỏi khác nhau. Benchmark không thay thế kiểm thử tương đương; kiểm thử tương đương cũng không chứng minh kế hoạch đáp ứng yêu cầu hiệu năng.

## Kết luận

Để kiểm chứng kế hoạch thực thi, cần đo latency distribution, throughput và mức tiêu thụ CPU, memory, storage, network trong workload đại diện. Percentile và histogram giúp nhìn tail latency; offered load, achieved throughput và queue giúp nhận biết saturation; chỉ số tài nguyên chuẩn hóa giúp so sánh hiệu quả trên mỗi đơn vị công việc.

Execution plan và actual metrics cho biết operator nào đang tốn chi phí, còn profiling giúp tìm nguyên nhân. JMH phù hợp với microbenchmark JVM; load test và benchmark tích hợp cần thiết để đánh giá toàn hệ thống. Hãy xác nhận semantics trước, đo baseline và candidate trong điều kiện công bằng, lặp lại, đối chiếu SLO/cost và lưu đủ artifact để tái lập. Một kế hoạch chỉ đáng chọn khi vừa giữ đúng hợp đồng, vừa đáp ứng mục tiêu vận hành.
