# Tách kiểm thử kết quả khỏi kiểm thử hiệu năng

Một phép biến đổi dataflow có thể trả kết quả chính xác trong một lần chạy nhưng vẫn làm hệ thống chậm khi có hàng nghìn packet đồng thời. Ngược lại, một pipeline có throughput cao vẫn có thể làm mất, nhân đôi hoặc biến đổi sai dữ liệu. Vì vậy, kiểm thử kết quả và kiểm thử hiệu năng cần trả lời hai nhóm câu hỏi riêng biệt, với mục tiêu, workload và cách đánh giá riêng.

**Kiểm thử kết quả** xác nhận logic và contract: với input đã cho, output, error, ordering, identity và state có đúng không. **Kiểm thử hiệu năng** đo hệ thống xử lý workload trong điều kiện xác định: throughput đạt bao nhiêu, latency phân bố thế nào, queue có tăng không, tài nguyên bị sử dụng ra sao và hệ thống còn ổn định khi tải tăng không.

Hai loại kiểm thử bổ trợ nhau. Một bài performance test vẫn phải kiểm tra số packet nhận/gửi, lỗi và dữ liệu bị mất để tránh đo một hệ thống chạy nhanh vì bỏ qua công việc. Nhưng assertion correctness không nên bị thay bằng một ngưỡng thời gian tùy tiện trong unit test.

Bài thuộc chương **Kiểm thử** của module **DATAFLOW_PROGRAMMING**. Nội dung phân biệt functional/result testing với performance testing; giải thích microbenchmark, component benchmark, load/stress/soak/spike/capacity testing; xây workload đại diện cho graph dataflow; đo throughput, latency percentile, queue/backpressure và resource pressure; thiết lập baseline và môi trường tái lập; phân tích kết quả và profiling. Ví dụ Java 17 dùng JMH đo một phép tính độc lập, đồng thời chỉ ra cách đưa cùng phép tính vào load test ở cấp pipeline.

## 1. Hai mục tiêu kiểm thử khác nhau

| Khía cạnh | Kiểm thử kết quả | Kiểm thử hiệu năng |
| --- | --- | --- |
| Câu hỏi | Kết quả có đúng theo contract không? | Hệ thống xử lý tải nhanh và ổn định tới đâu? |
| Đầu vào | Bộ dữ liệu có expected result rõ | Workload mô phỏng volume, rate, burst và concurrency |
| Đầu ra | Giá trị, error, ordering, state | Throughput, latency, resource usage, queue pressure |
| Thời gian chạy | Thường ngắn và xác định | Có warmup, thời gian đo và nhiều lần chạy |
| Môi trường | Có thể chạy trong unit test thông thường | Cần môi trường được kiểm soát và ghi nhận |
| Kết quả | Pass/fail theo assertion | Số đo, phân bố, baseline và ngưỡng vận hành |
| Công cụ | JUnit, assertions, test fixtures | JMH, load generator, profiler, metrics |

### 1.1. Kiểm thử kết quả

Với một transformation `normalizeOrder`, test có thể xác nhận:
- `orderId` được trim.
- Currency được chuẩn hóa.
- Dòng hàng giữ đúng thứ tự.
- Field bắt buộc null tạo lỗi theo contract.
- Input không bị mutate.
- Cùng input và dependency snapshot cho cùng output.

Các assertion này không cần đo xem hàm chạy trong bao nhiêu microsecond. Nếu test vừa xác nhận output vừa yêu cầu chạy dưới một ngưỡng thời gian rất nhỏ, kết quả dễ dao động do JVM warmup, garbage collection, CPU scheduling hoặc máy CI đang bận.

### 1.2. Kiểm thử hiệu năng

Performance test dùng workload có quy mô và phân bố được mô tả rõ. Nó đo:
- Bao nhiêu packet hoặc byte được xử lý mỗi giây.
- Latency của một packet từ source tới sink.
- P95/P99 có tăng mạnh khi tải tăng không.
- Queue có liên tục đầy hoặc tăng độ sâu không.
- Executor, CPU, heap, GC và connection pool có bị bão hòa không.
- Error, retry, reject hoặc drop có xuất hiện không.

Performance test có thể kiểm tra invariants ở mức tổng hợp, ví dụ số packet output bằng số packet input sau khi tính các filter có chủ đích. Nhưng expected value chi tiết cho từng trường hợp vẫn nên nằm trong correctness tests.

### 1.3. Vì sao không gộp thành một test?

Một test có thể thất bại vì:
- Output sai do transformation bug.
- Output đúng nhưng chậm vì queueing.
- Output đúng ở tải thấp nhưng lỗi khi concurrency cao.
- Throughput cao nhưng sink drop packet.
- Latency trung bình tốt nhưng P99 rất xấu.
- Tải không đạt mục tiêu vì load generator trở thành bottleneck.

Tách mục tiêu giúp xác định failure domain. Khi correctness test fail, sửa logic hoặc contract. Khi performance test regression, phân tích workload, scheduling, queue, allocation, I/O và resource contention.

## 2. Các lớp performance test

Không có một loại benchmark nào đại diện cho mọi khía cạnh của hệ thống.

| Loại kiểm thử | Phạm vi | Câu hỏi chính |
| --- | --- | --- |
| Microbenchmark | Một function/operation nhỏ | Một phép tính hoặc transform tốn bao nhiêu thời gian? |
| Component benchmark | Một component hoặc operator | Component xử lý packet với tốc độ nào? |
| Pipeline benchmark | Một đoạn graph trong process | Chi phí truyền packet và phối hợp stage là bao nhiêu? |
| Load test | Hệ thống dưới tải mục tiêu | SLO có được đáp ứng ở tải dự kiến không? |
| Stress test | Tăng tải vượt mức mục tiêu | Điểm bão hòa và cách suy giảm là gì? |
| Soak/endurance test | Tải ổn định trong thời gian dài | Có leak, queue tích lũy hoặc degradation không? |
| Spike test | Tăng tải đột ngột | Hệ thống hấp thụ burst và phục hồi ra sao? |
| Capacity test | Tăng tải có kiểm soát | Capacity tối đa trước khi vi phạm SLO là bao nhiêu? |
| Scalability test | Thay đổi tài nguyên/nodes | Tăng tài nguyên có cải thiện throughput tương ứng không? |

### 2.1. Microbenchmark

Microbenchmark đo một thao tác nhỏ, chẳng hạn:
- Parse hoặc normalize một record.
- Tính tổng một batch.
- Serialize một packet.
- Tra cứu key trong map.
- Chuyển đổi một object thành event.

Microbenchmark giúp so sánh implementation A/B và tìm chi phí của function. Nó không thể đại diện cho latency end-to-end vì chưa tính queue, scheduling, network, storage hoặc contention.

### 2.2. Component benchmark

Đo một operator cùng adapter và serialization cần thiết. Ví dụ benchmark `OrderEnricher` khi nhận packet từ một input port và phát packet ra output port.

Phạm vi này có thể phát hiện:
- Chi phí encode/decode.
- Allocation mỗi packet.
- Buffer handoff.
- Lock contention.
- Chi phí dispatch callback.

Cần ghi rõ component benchmark có bao gồm queue hay chỉ gọi method trực tiếp.

### 2.3. Pipeline benchmark

Đo một đoạn graph như source → map → filter → aggregate → sink. Nó cho thấy chi phí phối hợp giữa các stage và hiệu ứng của queue hữu hạn.

Pipeline benchmark trong một JVM vẫn chưa đo được network hoặc broker bên ngoài. Không gọi nó là end-to-end nếu connector thật, persistence và network chưa nằm trong phạm vi.

### 2.4. Load, stress, soak và spike

- **Load test:** chạy workload đại diện ở tải dự kiến và xác nhận SLO.
- **Stress test:** tăng tải vượt capacity để tìm điểm bão hòa, queue runaway, rejection và recovery behavior.
- **Soak test:** duy trì tải lâu để tìm memory leak, resource leak, state growth, GC degradation và timer tồn đọng.
- **Spike test:** chuyển đột ngột từ tải thấp sang burst lớn để kiểm tra admission control, buffering và khả năng phục hồi.

Mỗi test cần một câu hỏi rõ ràng. Không dùng stress test như bằng chứng rằng hệ thống đáp ứng tải production thường ngày.

## 3. Xây workload đại diện cho dataflow

Một con số “1.000 packet/giây” chưa mô tả đầy đủ workload. Hai graph có cùng input rate nhưng có thể có chi phí rất khác nếu payload size, fan-out, join key skew hoặc sink latency khác nhau.

Workload nên mô tả ít nhất:

| Thuộc tính | Ví dụ |
| --- | --- |
| Arrival rate | 5.000 event/giây |
| Concurrency | 100 request in-flight |
| Payload size | 1 KB median, 64 KB P99 |
| Distribution | 80% record nhỏ, 20% record lớn |
| Key distribution | Uniform hoặc một vài key nóng |
| Fan-out | Mỗi input tạo 1–4 output |
| Filter ratio | 15% packet bị loại |
| Join ratio | 90% event có matching record |
| Sink latency | Median 5 ms, tail 100 ms |
| Error rate | Tỷ lệ lỗi transient được mô phỏng |
| Burst | 3 lần arrival rate trong 10 giây |
| Duration | 30 phút load, 4 giờ soak |

Các con số chỉ là ví dụ. Workload thật phải xuất phát từ traffic profile, SLO, payload distribution và hành vi downstream của hệ thống cần đánh giá.

### 3.1. Input rate và processing rate

Phân biệt:
- **Offered rate:** tốc độ load generator/source cố gửi.
- **Accepted rate:** tốc độ hệ thống chấp nhận packet.
- **Completed rate:** tốc độ packet hoàn tất ở sink.
- **Dropped/rejected rate:** packet bị drop hoặc reject theo policy.
- **Backlog growth:** số packet chờ tăng hoặc giảm theo thời gian.

Nếu chỉ báo accepted rate, một hệ thống có thể trông rất nhanh dù queue tăng liên tục và sink chưa xử lý kịp.

### 3.2. Workload phải giữ đúng semantics

Khi benchmark filter, phải ghi tỷ lệ record bị loại. Khi benchmark fan-out, phải ghi số output trung bình trên một input. Khi benchmark join, phải ghi key cardinality, match ratio và state retention.

Không so sánh hai implementation nếu chúng xử lý lượng công việc khác nhau. Ví dụ implementation B bỏ qua validation hoặc giảm fan-out thì throughput cao hơn không chứng minh nó tối ưu cùng một behavior.

### 3.3. Payload size và key skew

Payload lớn làm tăng:
- Serialization/deserialization time.
- Network bytes.
- Memory allocation.
- Buffer footprint.
- GC pressure.

Key skew làm một partition hoặc worker nóng hơn phần còn lại. Workload phân phối đều có thể che giấu bottleneck theo key. Nên có cả dữ liệu phân phối đều và dữ liệu skew gần với thực tế.

## 4. Chỉ số cần đo

### 4.1. Throughput

Throughput là lượng công việc hoàn tất trong một đơn vị thời gian.

\[
throughput = \frac{completedItems}{measurementDuration}
\]

Đơn vị nên rõ:
- Events/second.
- Records/second.
- Batches/second.
- Bytes/second.
- Orders/second.

Không chỉ ghi “throughput = 10.000” mà thiếu đơn vị, thời gian đo và phạm vi.

### 4.2. Latency

Latency là thời gian một item đi từ điểm bắt đầu được chọn tới điểm hoàn tất được chọn.

Cần xác định:
- Start timestamp được ghi ở source, khi enqueue hay khi consumer bắt đầu?
- End timestamp được ghi sau transformation, sau persistence hay sau ACK?
- Có bao gồm queue wait không?
- Có bao gồm retry không?

Với latency end-to-end, start nên được ghi tại ingress và end tại completion boundary mà người dùng hoặc downstream thực sự quan tâm.

### 4.3. Percentiles quan trọng hơn chỉ average

Latency phân bố thường lệch phải. Average có thể trông tốt dù một phần nhỏ request rất chậm.

| Chỉ số | Cách hiểu |
| --- | --- |
| P50 | Median; một nửa request nhanh hơn hoặc bằng giá trị này |
| P90 | 90% request nhanh hơn hoặc bằng giá trị này |
| P95 | 95% request nhanh hơn hoặc bằng giá trị này |
| P99 | 99% request nhanh hơn hoặc bằng giá trị này |
| P99.9 | Tail rất cao, nhạy với outlier và tải bất thường |
| Max | Mức chậm nhất đã quan sát; dễ bị ảnh hưởng bởi một outlier |

Ví dụ P50 = 8 ms, P99 = 420 ms có nghĩa phần lớn request nhanh nhưng tail vẫn rất chậm. Đừng kết luận hệ thống đáp ứng latency chỉ từ average.

### 4.4. Queue và backpressure

Theo dõi:
- Queue depth theo từng connection.
- Queue bytes.
- Thời gian packet chờ trong queue.
- Số lần producer block/suspend.
- Số lần reject/drop/spill.
- In-flight packet ngoài queue.
- Thời gian từ khi downstream chậm tới khi source giảm tốc.

Queue tăng liên tục trong steady load là dấu hiệu processing capacity thấp hơn offered load. Buffer lớn có thể trì hoãn biểu hiện quá tải nhưng không loại bỏ nó.

### 4.5. Resource metrics

Đo đồng thời:
- CPU utilization và per-core saturation.
- Heap used/committed, allocation rate.
- GC count, pause duration và promotion.
- Thread count, active workers và blocked time.
- File descriptor, socket và connection pool.
- Network bytes/packets.
- Disk throughput, IOPS và queue.
- Lock contention và context switching.
- Retry, timeout, rejection và error rate.

Throughput tăng cùng allocation rate hoặc GC pause tăng có thể là dấu hiệu tối ưu một phần nhưng làm chi phí hệ thống cao hơn.

## 5. Little's Law và cách đọc queue

Trong hệ thống ổn định, Little's Law mô tả quan hệ:

\[
L = \lambda W
\]

Trong đó:
- \(L\): số item trung bình đang ở trong hệ thống.
- \(\lambda\): throughput trung bình.
- \(W\): thời gian trung bình một item ở trong hệ thống.

Ví dụ nếu throughput là 2.000 event/giây và thời gian trung bình trong hệ thống là 0,05 giây, số event trung bình in-flight xấp xỉ 100.

Công thức hữu ích để kiểm tra tính hợp lý giữa throughput, latency và in-flight count. Nó không tự cho biết queue capacity tối ưu và chỉ nên áp dụng khi đo trên cùng phạm vi và trong điều kiện ổn định.

### 5.1. Backlog tăng nghĩa là mất ổn định

Nếu offered rate cao hơn completed rate trong một khoảng dài, backlog sẽ tăng. Một queue hữu hạn cuối cùng sẽ:
- Block producer.
- Reject packet.
- Drop theo policy.
- Spill ra storage.
- Hoặc làm source bị pause.

Performance test phải ghi nhận policy thực tế. Không thể tuyên bố throughput ổn định chỉ vì producer submit được nhiều packet vào queue.

### 5.2. Đo queue wait riêng với processing time

Tổng latency có thể được phân rã:

\[
endToEndLatency =
queueWait + processingTime + downstreamWait
\]

Nếu processing time thấp nhưng queue wait cao, tối ưu function sẽ ít tác dụng. Nếu downstream wait cao, cần xem pool, dependency latency hoặc connection limit.

## 6. Tránh các phép đo sai lệch

### 6.1. Không assert thời gian trong unit test thông thường

Ví dụ dễ gây flaky:

~~~java
@Test
void transformMustFinishWithinOneMillisecond() {
    long start = System.nanoTime();
    transform(input);
    long elapsed = System.nanoTime() - start;

    assertTrue(elapsed < 1_000_000);
}
~~~

Test này chịu ảnh hưởng của JVM compilation, GC, scheduler, CPU load và môi trường CI. Nó không tạo ra benchmark đáng tin cậy.

Unit test nên xác nhận output. Dùng benchmark harness riêng cho thời gian và throughput.

### 6.2. Warmup và JIT compilation

Java là runtime có JIT compilation. Những lần chạy đầu có thể bao gồm class loading, interpreter execution và compilation. Đo ngay một lần chạy rồi kết luận thường không phản ánh steady-state.

Benchmark cần:
- Warmup iterations.
- Measurement iterations.
- Nhiều fork JVM độc lập.
- Ghi rõ JVM và flags.
- Tránh benchmark quá ngắn.
- Không chạy các benchmark khác cạnh tranh cùng CPU trong cùng thời điểm.

### 6.3. Dead-code elimination và constant folding

Nếu benchmark tính toán nhưng bỏ kết quả, compiler có thể loại bỏ phần công việc không quan sát được. Nếu input là constant quá dễ đoán, JIT có thể tối ưu mạnh và tạo số đo không giống workload thực.

Dùng state có dữ liệu được chuẩn bị ngoài vùng đo, trả kết quả hoặc dùng `Blackhole` khi cần. Đảm bảo benchmark thực hiện đúng công việc cần đo.

### 6.4. Không tạo fixture trong vùng đo nếu không muốn đo allocation đó

Nếu mục tiêu là đo transformation, tạo input trong `@Setup`. Nếu mục tiêu là đo parse/allocate, việc tạo object phải nằm trong benchmark. Phạm vi đo cần được quyết định có chủ ý.

### 6.5. Coordinated omission

Một load generator dạng closed-loop thường đợi request trước hoàn tất rồi mới gửi request tiếp theo. Khi hệ thống chậm, generator tự giảm tốc độ gửi. Nó có thể che giấu độ trễ mà người dùng sẽ thấy khi request vẫn tiếp tục đến theo một arrival rate cố định.

Khi cần mô phỏng arrival rate độc lập với response time, dùng open-loop load model hoặc công cụ có hỗ trợ ghi nhận latency theo lịch gửi dự kiến. Theo dõi cả offered rate và completed rate.

### 6.6. Load generator không được trở thành bottleneck

Load generator cần đủ CPU, network và connection để tạo offered load. Nếu generator bão hòa trước SUT, kết quả chỉ đo khả năng của generator.

Theo dõi CPU, memory và network của cả generator lẫn system under test. Với tải lớn, có thể cần nhiều load generator.

## 7. JMH cho microbenchmark Java

JMH (Java Microbenchmark Harness) là công cụ chuyên dụng để benchmark code JVM. Nó quản lý warmup, measurement, fork, state và cách tiêu thụ kết quả nhằm giảm một số sai lệch phổ biến.

JMH phù hợp để so sánh:
- Hai cách normalize record.
- Hai cấu trúc collection.
- Cách serialize/parse packet.
- Một phép tính aggregate.
- Allocation và throughput của một transformation.

JMH không thay thế load test cho pipeline có queue, broker, database hoặc nhiều service.

### 7.1. Cấu trúc benchmark

Một benchmark cơ bản thường có:
- `@State`: dữ liệu và dependency của benchmark.
- `@Setup`: chuẩn bị input trước khi đo.
- `@Benchmark`: operation cần đo.
- `@Warmup`: số vòng warmup.
- `@Measurement`: số vòng đo.
- `@Fork`: số JVM process độc lập.
- `@BenchmarkMode`: throughput hoặc latency/time.
- `@OutputTimeUnit`: đơn vị báo cáo.

### 7.2. Java 17: benchmark phép tính order

Ví dụ sau benchmark hàm tính tổng tiền theo minor currency unit. Input được tạo trong setup, còn benchmark chỉ đo phép tính.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode({Mode.AverageTime, Mode.Throughput})
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class OrderTotalBenchmark {
    @Param({"10", "100", "1000"})
    public int lineCount;

    private List<OrderMath.Line> lines;
    private Map<String, Long> prices;

    @Setup(Level.Trial)
    public void setup() {
        List<OrderMath.Line> preparedLines = new ArrayList<>(lineCount);
        Map<String, Long> preparedPrices = new HashMap<>();

        for (int i = 0; i < lineCount; i++) {
            String sku = "sku-" + i;
            preparedLines.add(new OrderMath.Line(sku, (i % 5) + 1));
            preparedPrices.put(sku, 100L + i);
        }

        lines = List.copyOf(preparedLines);
        prices = Map.copyOf(preparedPrices);
    }

    @Benchmark
    public long calculateTotal() {
        return OrderMath.calculateTotal(lines, prices);
    }
}
~~~

JMH tiêu thụ giá trị trả về của benchmark để tránh loại bỏ phép tính như dead code. `@Param` chạy cùng benchmark với nhiều kích thước đầu vào. `@State(Scope.Thread)` cung cấp state riêng cho từng worker thread; nó không mô phỏng contention trên một shared map.

### 7.3. Đọc kết quả JMH

Với `Mode.AverageTime`, kết quả thường là thời gian trung bình trên một operation theo đơn vị đã chọn. Với `Mode.Throughput`, kết quả là số operation mỗi đơn vị thời gian. Đừng nhầm hai loại đơn vị.

Khi so sánh A/B:
- Dùng cùng JDK, flags và phần cứng.
- Dùng cùng dữ liệu và tham số.
- Chạy nhiều fork.
- So sánh phân bố giữa các lần chạy.
- Kiểm tra output của hai implementation tương đương bằng correctness test riêng.
- Lưu raw result cùng commit và cấu hình benchmark.

Nếu muốn đo allocation hoặc GC, dùng profiler phù hợp của JMH, chẳng hạn GC profiler. Không suy ra allocation chỉ từ thời gian trung bình.

### 7.4. Điều JMH không đo thay cho bạn

Benchmark method trên không bao gồm:
- Queue handoff giữa component.
- Thread scheduling của runtime.
- Network serialization.
- Broker acknowledgment.
- Database connection wait.
- Backpressure end-to-end.
- Retry hoặc checkpoint.
- Sink durability.

Để đo các chi phí này, dùng component/pipeline benchmark hoặc load test trên runtime thực tế.

## 8. Thiết kế load test cho pipeline dataflow

Một load test tốt mô tả rõ graph, nguồn tải, sink và điều kiện kết thúc.

~~~mermaid
flowchart LR
    S["Load source"] --> Q1[["Input queue"]]
    Q1 --> N["Normalize"]
    N --> F["Filter"]
    F --> E["Enrich"]
    E --> J["Join"]
    J --> A["Aggregate"]
    A --> Q2[["Output queue"]]
    Q2 --> K["Sink"]
    K --> M["Metrics"]
~~~

Cần xác định:
- Số source và partition.
- Số instance mỗi component.
- Queue capacity theo packet và byte.
- Worker count và executor type.
- Payload size distribution.
- Fan-out/filter/join ratio.
- Sink throughput và latency.
- Retry/timeout policy.
- Thời gian warmup và measurement.
- Điều kiện dừng và cách xác nhận mọi packet đã được xử lý.

### 8.1. Kịch bản tải cơ bản

| Giai đoạn | Tải | Mục đích |
| --- | --- | --- |
| Warmup | 10–20% tải mục tiêu | Làm nóng runtime/JIT và connection |
| Ramp-up | Tăng dần tới mục tiêu | Quan sát khi resource utilization tăng |
| Steady load | Giữ tải mục tiêu | Đo SLO và throughput ổn định |
| Burst | Tăng đột ngột trong thời gian ngắn | Kiểm tra buffer/admission control |
| Drain | Dừng source, chờ queue rỗng | Đo khả năng xử lý backlog |
| Cooldown | Chờ resource ổn định | Xem hệ thống có phục hồi không |

Không đưa warmup vào measurement nếu mục tiêu là steady-state; nhưng vẫn cần báo cáo cold-start nếu cold-start là yêu cầu sản phẩm.

### 8.2. Open-loop và closed-loop

**Open-loop:** generator phát request theo arrival rate định trước, không chờ request trước hoàn tất. Phù hợp để mô phỏng nguồn event liên tục hoặc traffic đến độc lập với response.

**Closed-loop:** generator giữ một số virtual users/concurrency cố định; mỗi user gửi request tiếp theo sau khi request trước hoàn tất. Phù hợp với workload có concurrency giới hạn bởi client behavior, nhưng offered rate sẽ giảm khi hệ thống chậm.

Ghi rõ mô hình nào được dùng. So sánh hai kết quả chỉ có ý nghĩa nếu load model tương đương.

### 8.3. Kiểm tra correctness trong load test

Dù mục tiêu là hiệu năng, cần có các counter:
- Input accepted.
- Output completed.
- Filtered intentionally.
- Rejected.
- Failed.
- Retried.
- Duplicated (nếu đo được).
- In-flight còn lại khi kết thúc.

Sau drain, xác nhận quan hệ số lượng theo semantics. Ví dụ nếu filter loại 10% và không có lỗi/drop, output count phải khớp với số record được giữ theo test data. Với graph có split/join, dùng expected cardinality theo từng operator.

## 9. Workload chuyên biệt cho dataflow

### 9.1. Map/filter

Đo:
- Processing time mỗi packet.
- Allocation mỗi packet.
- Tỷ lệ record được filter.
- Chi phí branch condition.
- Payload size và schema complexity.

Tạo input đủ đa dạng để JIT không tối ưu dựa trên một giá trị cố định.

### 9.2. Fan-out và fan-in

Fan-out làm số packet output tăng theo số nhánh. Fan-in có thể giữ state và chờ nhánh chậm.

Test:
- Broadcast 1, 2, 4, 8 nhánh.
- Một nhánh chậm hơn các nhánh khác.
- Input đến lệch thứ tự.
- Key skew.
- Join miss/late match.
- Buffer mỗi nhánh khác nhau.
- Một nhánh lỗi hoặc bị reject.

Đo output rate, queue depth từng nhánh, memory state và tail latency.

### 9.3. Aggregate/window

Test với:
- Số key khác nhau.
- Window size và slide.
- Event-time disorder.
- Late event ratio.
- State retention.
- Checkpoint frequency.
- Snapshot size.

Đo state size, checkpoint duration, restore duration, allocation và latency khi window trigger.

### 9.4. Backpressure và slow sink

Cố ý làm sink chậm hơn source:
- Xem queue depth tăng ra sao.
- Xác nhận source có bị pause/throttle không.
- Đo thời gian block producer.
- Xác nhận memory không tăng không giới hạn.
- Đo thời gian drain sau khi sink hồi phục.
- Kiểm tra drop/reject theo policy.

Đây là một trong những workload quan trọng nhất cho pipeline streaming. Benchmark chỉ chạy khi mọi stage nhanh ngang nhau thường không bộc lộ vấn đề backpressure.

## 10. Baseline và regression threshold

Performance regression test so sánh kết quả hiện tại với baseline đã đo trong môi trường tương đương.

Baseline nên lưu:
- Git commit/build ID.
- JDK/vendor/version.
- JVM flags và heap.
- OS/kernel/container limit.
- CPU model/core count.
- Memory limit.
- Dataset/workload version.
- Load model và offered rate.
- Warmup/measurement duration.
- Raw latency histogram.
- Throughput, error rate và resource metrics.

### 10.1. Đặt ngưỡng có cơ sở

Không đặt một ngưỡng chung như “mọi test phải dưới 10 ms”. Mỗi phép đo có phạm vi và noise khác nhau.

Ngưỡng nên dựa trên:
- SLO sản phẩm.
- Baseline ổn định.
- Variance giữa các lần chạy.
- Mức thay đổi có ý nghĩa vận hành.
- Headroom cần cho peak traffic.

Ví dụ policy có thể cảnh báo khi throughput giảm hơn 8% hoặc P99 tăng hơn 15% so với baseline qua nhiều lần chạy tương đương. Đây là ví dụ minh họa, không phải ngưỡng mặc định.

### 10.2. Tránh false positive trong CI

Máy CI dùng chung có thể có CPU contention hoặc noisy neighbor. Cách giảm false positive:
- Chạy correctness test trong CI thông thường.
- Chạy microbenchmark regression trên runner ổn định.
- Lặp lại benchmark và so sánh median/phân bố.
- Dùng ngưỡng lớn hơn noise tự nhiên.
- Lưu raw results để xem lại.
- Không fail build chỉ vì một lần đo ngắn bất thường nếu không có policy xác nhận.

### 10.3. So sánh theo cùng một phạm vi

Không so sánh:
- Microbenchmark của function với end-to-end pipeline latency.
- Average time với P99.
- Offered rate với completed throughput.
- Một payload 1 KB với payload 64 KB.
- Cold-start với steady-state.
- Một thread với 32 worker.
- Kết quả trên máy khác cấu hình mà không chuẩn hóa.

## 11. Phân tích bottleneck và profiling

Số đo cho biết có vấn đề; profiler giúp tìm nguyên nhân.

| Triệu chứng | Điều cần kiểm tra |
| --- | --- |
| CPU gần 100%, throughput không tăng | Hot method, serialization, hashing, contention |
| CPU thấp, latency cao | I/O wait, queue wait, lock hoặc connection pool |
| Queue tăng liên tục | Consumer capacity thấp hơn arrival rate |
| GC pause tăng | Allocation rate, retained object, buffer size |
| Một partition chậm | Key skew, hot key, uneven partitioning |
| P99 tăng nhưng P50 ổn | Tail dependency, retry, lock contention, GC |
| Thread blocked nhiều | Blocking I/O, monitor contention, bounded pool starvation |
| Connection pending tăng | Pool size, leaked response/body, downstream latency |
| Throughput giảm sau thời gian dài | Memory leak, state growth, GC degradation, resource leak |

Công cụ phân tích JVM có thể gồm Java Flight Recorder, Java Mission Control, async-profiler, GC logs và thread dumps. Chọn công cụ theo câu hỏi; không bật profiling nặng trong mọi lần đo chính thức nếu overhead của profiler làm thay đổi workload.

### 11.1. Tối ưu theo bằng chứng

Quy trình:
1. Xác định metric vi phạm.
2. Xác định stage/queue/dependency liên quan.
3. Dùng profiler hoặc trace để tìm chi phí.
4. Thay đổi một yếu tố.
5. Chạy lại correctness tests.
6. Chạy cùng performance workload.
7. So sánh throughput, latency, resource và error.
8. Giữ thay đổi chỉ khi cải thiện có ý nghĩa và không phá semantics.

Không tối ưu một microbenchmark rồi giả định end-to-end throughput sẽ tăng tương ứng.

## 12. Java 17: correctness test và benchmark tách riêng

Một phép tính có thể được kiểm thử đúng bằng JUnit và đo thời gian bằng JMH.

**Correctness test** kiểm tra expected value:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class OrderTotalTest {
    @Test
    void calculatesTotalInMinorUnits() {
        var lines = List.of(
            new OrderMath.Line("sku-a", 2),
            new OrderMath.Line("sku-b", 3)
        );
        var prices = Map.of(
            "sku-a", 125L,
            "sku-b", 80L
        );

        assertEquals(490L, OrderMath.calculateTotal(lines, prices));
    }
}
~~~

**Function được benchmark** có cùng logic nhưng không chứa assertion hoặc timer thủ công:

~~~java
import java.util.List;
import java.util.Map;

public final class OrderMath {
    private OrderMath() {}

    public record Line(String sku, int quantity) {}

    public static long calculateTotal(
            List<Line> lines,
            Map<String, Long> prices) {
        long total = 0;

        for (Line line : lines) {
            Long unitPrice = prices.get(line.sku());
            if (unitPrice == null || line.quantity() <= 0) {
                throw new IllegalArgumentException("Invalid order line");
            }

            total = Math.addExact(
                total,
                Math.multiplyExact(unitPrice, line.quantity())
            );
        }

        return total;
    }
}
~~~

Trong một project thật, đặt `OrderMath` trong source chính, JUnit test trong test source set và JMH benchmark trong benchmark source set/module riêng. Ví dụ test ở trên gọi cùng `OrderMath` được benchmark; không tạo một implementation khác trong test.

### 12.1. Đọc đúng phạm vi đo

JUnit test xác nhận total là 490 minor units. JMH đo thời gian hoặc throughput của `calculateTotal` với nhiều số dòng hàng. Nếu JMH cho thấy một implementation nhanh hơn, vẫn cần correctness test xác nhận hai implementation cho cùng kết quả trên cả boundary và invalid input.

### 12.2. Từ microbenchmark tới pipeline test

Sau khi benchmark function, hãy đo pipeline có queue và worker:
- Source tạo packet theo arrival rate.
- Worker gọi `OrderMath.calculateTotal`.
- Queue có capacity xác định.
- Sink đếm output và kiểm tra checksum/count.
- Metrics ghi offered/completed rate, latency histogram và queue depth.

Kết quả pipeline sẽ bao gồm scheduling, queue handoff và concurrency. Nó trả lời câu hỏi khác với JMH microbenchmark.

## 13. Cách lập báo cáo performance test

Một báo cáo ngắn nhưng hữu ích nên có:

| Mục | Nội dung |
| --- | --- |
| Mục tiêu | SLO hoặc giả thuyết cần kiểm tra |
| Build | Commit/build ID |
| Environment | JDK, CPU, memory, container và JVM flags |
| Workload | Payload, rate, concurrency, fan-out, key distribution |
| Test profile | Warmup, ramp-up, steady, burst, drain |
| Correctness | Input/output/error/retry/drop counts |
| Performance | Throughput, P50/P95/P99, queue wait |
| Resources | CPU, heap, allocation, GC, threads, connections |
| Findings | Bottleneck được quan sát |
| Comparison | Baseline và mức thay đổi |
| Limitations | Phần chưa nằm trong phạm vi test |

Đính kèm raw result, histogram và cấu hình chạy để người khác tái hiện. Chỉ ghi “nhanh hơn 20%” mà không ghi workload, máy và phạm vi đo thì khó có giá trị review.

## 14. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đo thời gian trong unit test | Test flaky theo môi trường | Dùng benchmark harness riêng |
| Chỉ báo average latency | Che giấu tail latency | Báo P50/P95/P99 |
| Chỉ đo producer submit rate | Không biết sink xử lý được bao nhiêu | Đo completed throughput và backlog |
| Không có warmup/fork | Số đo bị ảnh hưởng bởi JIT | Cấu hình JMH đúng |
| Benchmark input constant | JIT tối ưu không giống workload | Dùng state và input đa dạng |
| Bỏ kết quả benchmark | Dead-code elimination | Return result hoặc Blackhole |
| Tạo fixture trong vùng đo ngoài ý muốn | Đo nhầm chi phí | Chuẩn bị bằng setup hoặc đo rõ allocation |
| Chạy load test closed-loop nhưng nghĩ là open-loop | Che giấu latency khi hệ thống chậm | Ghi rõ load model |
| Load generator bị bão hòa | Đo generator thay vì SUT | Theo dõi và scale generator |
| Workload không có key skew | Bỏ qua hot partition | Dùng distribution thực tế |
| Buffer quá lớn | Che backlog và tăng memory | Đo queue depth/bytes và latency |
| Tối ưu một function rồi suy ra toàn graph | Bỏ qua queue/network/I/O | Benchmark component và end-to-end |
| Chỉ so sánh một lần chạy | Dễ kết luận sai do noise | Lặp lại và lưu raw data |
| Performance cao nhưng không kiểm tra loss | Hệ thống có thể drop packet | Đối soát count/checksum/error |

## 15. Checklist trước khi chạy performance test

**Mục tiêu và workload**
1. Đã chọn metric chính: throughput, latency hoặc capacity?
2. Đã định nghĩa SLO và workload đại diện?
3. Đã ghi payload size, distribution, fan-out, key skew và sink behavior?
4. Đã chọn open-loop hay closed-loop?
5. Đã xác định thời gian warmup, measurement và drain?

**Môi trường**
6. JDK/JVM flags và resource limits có được ghi lại?
7. Load generator đủ capacity?
8. Không có benchmark khác cạnh tranh tài nguyên?
9. Dataset và build version có cố định?

**Đo lường**
10. Có throughput hoàn tất và offered rate?
11. Có P50/P95/P99 và histogram?
12. Có queue depth/bytes, queue wait và backpressure?
13. Có CPU, heap, GC, allocation, thread và connection metrics?
14. Có error/retry/reject/drop counters?

**Độ đúng**
15. Có xác nhận output count/checksum theo contract?
16. Có phát hiện duplicate/lost packet?
17. Có đối chiếu behavior trước và sau tối ưu?
18. Có giữ correctness suite độc lập với benchmark?

## 16. Bài tập tự luyện

**Bài 1 — Phân biệt mục tiêu.**

Một test xác nhận `normalizeOrder` trả currency `USD` nhưng đôi khi chạy 5 ms, đôi khi 12 ms. Test nên fail vì thời gian không?

*Gợi ý:* Không nếu test chỉ kiểm tra correctness. Đo thời gian bằng benchmark ổn định riêng.

**Bài 2 — Throughput.**

Source gửi 8.000 packet/giây, sink hoàn tất 6.500 packet/giây và backlog tăng. Throughput nào nên báo cáo?

*Gợi ý:* Báo cả offered rate và completed throughput; chênh lệch cho thấy backlog đang tăng.

**Bài 3 — Tail latency.**

P50 là 10 ms, P99 là 900 ms. Average latency có đủ để kết luận SLO không?

*Gợi ý:* Không. Cần so percentile được SLO quy định và phân tích tail.

**Bài 4 — JMH.**

Một benchmark gọi function nhưng không dùng kết quả. Vì sao số đo có thể không đáng tin?

*Gợi ý:* JIT có thể loại bỏ công việc không quan sát được. Return kết quả hoặc dùng `Blackhole`.

**Bài 5 — Load model.**

Một virtual user chỉ gửi request mới sau khi request trước hoàn tất. Khi server chậm, offered rate thay đổi ra sao?

*Gợi ý:* Offered rate giảm theo response time; đó là closed-loop load model.

**Bài 6 — Queue.**

Queue depth tăng đều dù CPU chỉ 40%. Những thành phần nào cần xem xét?

*Gợi ý:* Consumer có thể chờ I/O, connection pool hoặc lock; kiểm tra queue wait, downstream latency và blocked threads.

**Bài 7 — Soak test.**

Pipeline chạy tốt 10 phút nhưng P99 và GC pause tăng sau 3 giờ. Cần điều tra gì?

*Gợi ý:* Memory/retained state growth, allocation, queue accumulation, resource leak và GC behavior.

**Bài 8 — So sánh A/B.**

Implementation B nhanh hơn A 15% nhưng bỏ qua một bước validation. Có thể kết luận B tốt hơn không?

*Gợi ý:* Không. Hai implementation không thực hiện cùng semantics; phải giữ behavior tương đương trước khi so sánh hiệu năng.

## Kết luận

Kiểm thử kết quả xác nhận transformation và graph tuân thủ contract. Kiểm thử hiệu năng đo throughput, latency, resource usage và khả năng giữ ổn định dưới workload đã mô tả. Không dùng ngưỡng thời gian tùy tiện trong unit test để thay benchmark.

Dùng JMH cho phép đo nhỏ trong JVM; dùng component, pipeline và load test để đo queue, scheduling, I/O, backpressure và behavior end-to-end. Workload phải đại diện về payload, arrival rate, fan-out, key skew và sink latency. Báo cáo cả offered/completed rate, latency percentiles, backlog, errors và resource metrics để biết hệ thống thực sự xử lý được bao nhiêu công việc và còn bao nhiêu capacity.
