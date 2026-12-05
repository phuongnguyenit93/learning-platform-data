# Kiểm chứng hiệu quả tối ưu bằng phép đo trước và sau

## 1. Vì sao phải đo trước và sau?

Một thay đổi code có thể trông đơn giản hoặc làm giảm số dòng lệnh nhưng chưa chắc làm ứng dụng chạy nhanh hơn. Tối ưu một vòng lặp có thể giảm CPU cho mỗi request, nhưng nếu cache miss tăng hoặc lock contention nặng hơn thì latency tổng thể vẫn xấu đi. Tăng số worker có thể làm throughput tăng trong một khoảng tải, nhưng cũng có thể làm CPU bão hòa, queue dài hơn và p99 tăng mạnh.

Để xác định một thay đổi có hiệu quả hay không, cần đo hệ thống trước và sau trong điều kiện có thể so sánh. Phép đo phải trả lời được:

- Công việc có được xử lý nhanh hơn hoặc nhiều hơn không?
- Chi phí CPU, bộ nhớ và các tài nguyên runtime cho mỗi đơn vị công việc có giảm không?
- Độ trễ ở phần lớn request và ở đuôi phân phối thay đổi thế nào?
- Tỷ lệ lỗi, timeout, retry hoặc mức sử dụng dependency có tăng không?
- Kết quả có lặp lại được hay chỉ xuất hiện trong một lần chạy thuận lợi?

Hiệu quả tối ưu là sự cải thiện có thể quan sát và tái lập trong workload đại diện, đồng thời vẫn đáp ứng các giới hạn vận hành. Không nên kết luận chỉ dựa vào một con số như CPU trung bình hoặc latency trung bình.

## 2. Bắt đầu bằng giả thuyết có thể kiểm chứng

Trước khi sửa code, hãy mô tả vấn đề và dự đoán tác động của thay đổi. Một giả thuyết tốt nêu rõ nguyên nhân nghi ngờ, chỉ số dự kiến thay đổi và điều kiện giữ nguyên.

Ví dụ:

> Parser đang tạo nhiều object tạm cho mỗi request. Thay đổi bộ phân tích để tái sử dụng buffer có thể giảm allocation bytes/request và GC pressure. Với cùng tốc độ request và cùng dữ liệu đầu vào, CPU/request không được tăng, p95/p99 không xấu đi và kết quả phân tích phải giống trước.

Giả thuyết nên có:

1. **Triệu chứng:** CPU cao, allocation rate lớn, queue tăng, latency cao hoặc connection bị giữ lâu.
2. **Nguyên nhân dự kiến:** method tốn CPU, object churn, lock contention, I/O thừa hoặc cấu hình pool không phù hợp.
3. **Thay đổi:** mô tả chính xác code hoặc cấu hình sẽ được sửa.
4. **Chỉ số chính:** ví dụ CPU-seconds/request, allocation bytes/request, throughput hoặc p99.
5. **Chỉ số bảo vệ:** tỷ lệ lỗi, kết quả nghiệp vụ, heap, GC pause, connection usage và các latency khác.
6. **Tiêu chí thành công:** ngưỡng cải thiện đủ lớn để vượt nhiễu đo và không vi phạm guardrail.

Không chọn tiêu chí thành công sau khi đã nhìn thấy kết quả. Việc định nghĩa trước giúp tránh chọn riêng chỉ số có vẻ tốt và bỏ qua các chỉ số xấu đi.

## 3. Thiết kế phép đo có thể so sánh

### 3.1. Cố định workload

Workload phải đại diện cho công việc thực tế mà tối ưu hướng tới. Ghi lại các đặc điểm sau:

- Loại request, tỷ lệ từng endpoint và tỷ lệ cache hit/miss.
- Kích thước payload, số bản ghi, độ phân bố dữ liệu và các trường hợp biên.
- Tốc độ request đến, số client đồng thời, thời gian chạy và mô hình burst.
- Tỷ lệ lỗi, retry, timeout và số lời gọi downstream.
- Trạng thái cache, dữ liệu database, kết nối đã warm hay chưa.

Nếu phiên bản trước chạy với payload nhỏ và phiên bản sau chạy với payload lớn, kết quả không thể dùng để kết luận thay đổi code làm chậm hơn. Tương tự, chỉ dùng một endpoint đơn giản để đánh giá tối ưu cho toàn hệ thống có thể bỏ qua workload nặng nhất.

Với hệ thống có nhiều nhóm request, có thể đo riêng từng nhóm và thêm một phép đo tổng hợp theo tỷ lệ lưu lượng thực tế. Giữ cùng tỷ lệ request giữa các lần chạy để tránh thay đổi thành phần workload làm sai kết quả.

### 3.2. Cố định môi trường

Giữ các điều kiện sau giống nhau khi có thể:

- Cùng loại máy, CPU, số core, memory, storage và network.
- Cùng giới hạn container: CPU quota, cpuset và memory limit.
- Cùng phiên bản JDK, JVM flags, garbage collector và cấu hình heap.
- Cùng dependency, database schema, index, dữ liệu và cấu hình connection pool.
- Cùng cấu hình thread pool, queue, timeout, cache và logging.
- Cùng phiên bản load generator và vị trí chạy load generator.

Ghi lại commit/build ID, cấu hình runtime và thông tin môi trường cho từng lần đo. Nếu một yếu tố bắt buộc phải khác, hãy ghi rõ và đánh giá xem nó có ảnh hưởng đến chỉ số đang so sánh không.

Không chạy benchmark CPU nặng đồng thời với tác vụ nền không liên quan trên cùng máy nếu muốn đo chính xác. Nếu không thể cô lập máy, hãy ghi nhận CPU nền, mức sử dụng tài nguyên của các tiến trình khác và lặp lại phép đo để đánh giá nhiễu.

### 3.3. Chọn mô hình tải phù hợp

Có hai câu hỏi hiệu năng thường gặp:

- **Tại tải cố định:** với cùng tốc độ request đến, phiên bản mới có giảm latency hoặc tài nguyên sử dụng không?
- **Tại giới hạn năng lực:** phiên bản mới có thể xử lý bao nhiêu request/giây trước khi latency hoặc error rate vượt ngưỡng?

Đây là hai phép đo khác nhau. Khi kiểm tra tải cố định, giữ offered load giống nhau giữa trước và sau. Khi tìm năng lực tối đa, tăng tải theo từng mức và ghi lại điểm bắt đầu bão hòa.

Load generator cần đủ năng lực để không trở thành nút thắt. Với tải mở (open-loop), generator phát request theo tốc độ định trước, kể cả khi server chậm; cách này giúp quan sát queue và tail latency dưới áp lực ổn định. Với tải đóng (closed-loop), client chỉ gửi request tiếp theo sau khi request trước hoàn tất; khi server chậm, tốc độ đến tự giảm và có thể che khuất độ trễ thực tế. Hãy chọn mô hình theo mục tiêu và ghi rõ cách tạo tải.

## 4. Đo baseline trước khi thay đổi

Baseline là bộ số liệu đại diện cho trạng thái trước tối ưu. Không nên chỉ chạy một lần rồi lưu một con số.

Quy trình baseline:

1. Triển khai build hiện tại vào môi trường đo.
2. Khởi động ứng dụng và kiểm tra readiness, dependency cùng cấu hình.
3. Chạy warm-up cho đến khi JIT, cache và connection pool đạt trạng thái ổn định phù hợp với workload.
4. Chạy tải đại diện trong khoảng thời gian đủ dài để số liệu ổn định.
5. Thu thập throughput, latency, CPU, memory, GC, thread, queue, connection pool và error rate.
6. Lặp lại phép đo nhiều lần, lưu dữ liệu thô cùng timestamp và build ID.

Warm-up đặc biệt quan trọng với JVM. Lần chạy đầu có thể bao gồm class loading, JIT compilation, tạo connection, nạp cache và các hoạt động khởi tạo. Nếu chỉ đo ngay sau startup, ta có thể đang đo chi phí khởi động thay vì hiệu năng ổn định. Ngược lại, nếu mục tiêu là đo cold start thì phải giữ trạng thái cold giống nhau và không bỏ qua giai đoạn đó.

Không loại bỏ các lần đo bất lợi chỉ vì chúng không phù hợp kỳ vọng. Chỉ loại một lần chạy khi có nguyên nhân ngoại lệ được ghi nhận, chẳng hạn load generator bị quá tải hoặc môi trường bị một tiến trình khác chiếm CPU; ghi rõ lý do và giữ lại dữ liệu gốc.

## 5. Đo lại sau tối ưu

Sau khi thay đổi, chạy lại cùng quy trình với cùng workload, cấu hình và cách thu thập số liệu. Kiểm tra cả tính đúng đắn chức năng trước khi so sánh hiệu năng.

Một trình tự hữu ích:

1. Chạy unit/integration test phù hợp để xác nhận kết quả nghiệp vụ không đổi ngoài dự kiến.
2. Triển khai build mới và ghi lại commit/build ID.
3. Xác nhận cấu hình, dữ liệu và dependency giống baseline.
4. Warm-up theo cùng điều kiện.
5. Chạy cùng các mức tải và cùng thời gian đo.
6. Thu thập cùng bộ metrics, cùng độ phân giải và cùng định nghĩa.
7. Lặp lại nhiều lần và lưu kết quả thô.
8. Tính mức thay đổi, khoảng biến thiên và kiểm tra guardrail.

Nếu có thể, chạy phiên bản trước và sau theo thứ tự xen kẽ hoặc ABBA (A-B-B-A) để giảm ảnh hưởng của drift theo thời gian như nhiệt độ CPU, thay đổi tải nền hoặc trạng thái cache. Với môi trường nhiều biến động, chạy nhiều cặp thử nghiệm và so sánh các cặp trong cùng điều kiện.

## 6. Chọn đúng chỉ số

### 6.1. Throughput và latency

Throughput là số đơn vị công việc hoàn tất trong một đơn vị thời gian, ví dụ request/giây. Latency là thời gian một request đi qua ranh giới đã chọn.

Luôn xem ít nhất:

- Throughput hoặc completed operations/second.
- Latency p50, p95 và p99.
- Error rate, timeout và retry rate.
- Queue depth và thời gian chờ trong queue.

Latency trung bình có thể che khuất một nhóm request rất chậm. Ví dụ, p50 giảm nhưng p99 tăng mạnh có thể cho thấy phần lớn request nhanh hơn trong khi một số request bị starvation hoặc tranh chấp tài nguyên. Một tối ưu không nên được xem là thành công nếu nó cải thiện median nhưng làm vi phạm SLO ở tail latency.

So sánh latency tại cùng offered load. Nếu phiên bản sau nhận ít request hơn vì client chờ lâu, latency thấp hơn không nhất thiết có nghĩa server tốt hơn.

### 6.2. CPU và chi phí trên mỗi request

CPU utilization của toàn tiến trình hữu ích để xem mức bão hòa, nhưng có thể gây hiểu nhầm nếu throughput thay đổi. Một phiên bản có thể dùng CPU nhiều hơn tổng thể vì xử lý nhiều request hơn, trong khi chi phí cho mỗi request lại giảm.

Một chỉ số hữu ích là CPU time trên mỗi đơn vị công việc hoàn tất:

\[
CPU/op = \frac{\Delta CPU\ time}{\text{Số operation hoàn tất}}
\]

Ví dụ, nếu tiến trình dùng 2 CPU-seconds để hoàn tất 1.000 request, chi phí là 2 ms CPU/request. Hãy tính CPU time từ cùng khoảng đo và cùng ranh giới tiến trình.

Nếu dùng CPU core-equivalent, một core bận trong một giây tương đương một CPU-second. Cần ghi rõ công cụ đo, số core và cách tính; không trộn phần trăm một core với phần trăm toàn máy.

### 6.3. Heap, allocation và GC

Theo dõi:

- Heap used sau GC và xu hướng tăng theo thời gian.
- Allocation bytes/operation hoặc allocation rate.
- GC frequency, tổng thời gian pause và p95/p99 pause.
- Số object được tạo, retained heap và cache size khi có profiling phù hợp.
- RSS, direct memory và native memory nếu tối ưu liên quan off-heap.

Giảm allocation bytes/request có thể làm giảm GC pressure, nhưng không đảm bảo heap footprint hoặc RSS giảm ngay. Hãy đo cùng trạng thái warm-up, cùng tải và đủ thời gian để quan sát xu hướng sau nhiều chu kỳ GC.

### 6.4. Thread, lock và pool

Với tối ưu liên quan concurrency, thu thập:

- Số platform thread và virtual thread nếu runtime hỗ trợ quan sát.
- Active worker, queue depth, rejected task và queue wait time.
- Lock contention, monitor wait và thời gian giữ lock.
- Active/idle connection, pending borrower, acquire latency và thời gian giữ connection.
- Số socket/file descriptor và buffer đang được giữ nếu có liên quan.

Throughput tăng trong khi queue depth và pending connection tăng liên tục có thể là dấu hiệu hệ thống đang tích lũy backlog. Đừng đánh giá chỉ ở vài giây đầu của bài tải; quan sát đến khi trạng thái ổn định hoặc bộc lộ mất ổn định.

## 7. Ví dụ tính mức cải thiện

Giả sử cùng một workload và cùng khoảng đo cho hai build:

| Chỉ số | Trước | Sau |
|---|---:|---:|
| Throughput | 1.000 request/s | 1.200 request/s |
| CPU trung bình | 2,0 core | 2,1 core |
| CPU/request | 2,00 ms | 1,75 ms |
| Latency p50 | 80 ms | 72 ms |
| Latency p95 | 180 ms | 150 ms |
| Latency p99 | 350 ms | 330 ms |
| Error rate | 0,10% | 0,10% |
| Allocation | 48 KiB/request | 32 KiB/request |

Trong ví dụ, throughput tăng 20%, trong khi CPU tổng chỉ tăng 5%. CPU/request giảm từ 2,00 ms xuống 1,75 ms, tương đương giảm 12,5%. Allocation/request giảm một phần ba. Các percentile latency đều giảm và error rate giữ nguyên.

Tính mức thay đổi tương đối:

\[
\text{Mức thay đổi (\%)} =
\frac{\text{Sau} - \text{Trước}}{\text{Trước}} \times 100
\]

Với chỉ số mà giá trị thấp hơn là tốt hơn, số âm biểu thị mức giảm. Với throughput, số dương thường biểu thị mức tăng. Khi báo cáo, hãy ghi cả giá trị tuyệt đối và phần trăm để người đọc không mất ngữ cảnh.

Đây là ví dụ minh họa cách tính, không phải kết quả benchmark của một ứng dụng thực tế. Kết luận cuối cùng còn phụ thuộc số lần lặp, độ phân tán, tải đỉnh và giới hạn SLO.

## 8. Lặp lại và đánh giá nhiễu đo

Hiệu năng JVM thay đổi theo JIT, GC, scheduler, CPU frequency scaling, cache, network và trạng thái dependency. Một lần chạy có thể tốt hoặc xấu bất thường.

Để giảm nhiễu:

- Chạy nhiều lần độc lập sau warm-up.
- Dùng cùng thời gian đo và cùng số lượng operation nếu phù hợp.
- Giữ máy và container không bị tải nền bất thường.
- Ghi nhận CPU throttling, GC pause và hoạt động của dependency trong từng lần.
- So sánh median và độ phân tán; không chỉ so sánh một giá trị trung bình.
- Khi cần kết luận chặt chẽ, tính confidence interval cho chênh lệch hoặc dùng phương pháp thống kê phù hợp với phân phối dữ liệu.

Không nhầm “khác biệt nhìn thấy” với “khác biệt có ý nghĩa”. Nếu latency dao động tự nhiên 5–8% giữa các lần chạy mà thay đổi chỉ cải thiện 2%, chưa đủ bằng chứng để tuyên bố tối ưu. Cần tăng số lần lặp, giảm nguồn nhiễu hoặc dùng một phương pháp đo nhạy hơn.

Không chỉ loại outlier bằng quy tắc máy móc. Hãy kiểm tra nguyên nhân: một lần GC dài có thể là nhiễu môi trường, nhưng cũng có thể là tác động thật của thay đổi allocation. Nếu outlier là một phần của hành vi ứng dụng dưới tải thực tế, phải giữ nó trong đánh giá.

## 9. Microbenchmark và benchmark hệ thống

### 9.1. Khi nào dùng JMH?

JMH (Java Microbenchmark Harness) phù hợp để đo một đoạn code nhỏ như thuật toán, thao tác collection, parsing hoặc chuyển đổi dữ liệu. JMH xử lý nhiều vấn đề của benchmark JVM như warm-up, JIT, fork process và đo lặp.

Ví dụ cấu trúc benchmark:

```java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Mode;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class ParserBenchmark {
    private final String input = "id=42;name=runtime;active=true";

    @Benchmark
    public ParsedRecord parse() {
        return Parser.parse(input);
    }
}
```

JMH quản lý vòng đời benchmark và tiêu thụ kết quả trả về để giảm nguy cơ dead-code elimination. Dữ liệu đầu vào cần đủ đại diện; tránh chỉ benchmark một giá trị cố định nếu nó khiến JIT tối ưu hóa theo một trường hợp không đại diện. Với phép đo allocation, có thể dùng profiler phù hợp của JMH để đo bytes/op.

Không tự viết vòng lặp lớn trong một method benchmark rồi chia tổng thời gian cho số vòng lặp nếu không hiểu tác động của JIT, loop unrolling, dead-code elimination và constant folding. Hãy đọc hướng dẫn JMH và chạy nhiều fork để giảm ảnh hưởng trạng thái JVM.

### 9.2. Khi nào cần benchmark tích hợp hoặc tải end-to-end?

Microbenchmark không thể đại diện cho toàn hệ thống. Nó thường không bao gồm network, database, connection pool, queue, contention giữa request, GC của tiến trình thật hoặc CPU quota container.

Để kiểm chứng hiệu quả ở cấp ứng dụng, dùng integration/load test với:

- Cùng build và cấu hình runtime.
- Dữ liệu và dependency gần với production.
- Tải đồng thời và tốc độ request đại diện.
- Metrics ở cả ứng dụng, JVM, container và dependency.
- Thời gian đủ dài để quan sát queue, GC và trạng thái pool.

JMH trả lời “đoạn code này nhanh hơn trong điều kiện microbenchmark không?”; benchmark tích hợp trả lời “thay đổi này cải thiện hành vi của ứng dụng dưới workload thực tế không?”. Cả hai có thể cần thiết nhưng không thay thế nhau.

## 10. Dùng JFR và profiler để giải thích kết quả

Nếu phép đo cho thấy CPU/request giảm nhưng latency không thay đổi, hoặc CPU tăng dù throughput tăng, cần biết chi phí đã dịch chuyển đi đâu. JFR và profiler giúp giải thích call tree, allocation, GC, lock contention, thread scheduling và native frame.

Một quy trình có thể dùng:

1. Ghi baseline ngắn với cấu hình JFR phù hợp.
2. Xác định top method theo CPU self time và allocation.
3. Thực hiện thay đổi.
4. Ghi lại cùng loại workload và cùng cấu hình recording.
5. So sánh call tree, self time, allocation và lock events.
6. Kiểm tra xem chi phí đã giảm thực sự hay chỉ chuyển sang method, thread hoặc dependency khác.

Profiler có overhead và có thể ảnh hưởng kết quả. Không dùng recording nặng cho lần đo chính thức nếu baseline không có cùng overhead. Tách lần profiling để tìm nguyên nhân khỏi lần benchmark dùng để so sánh số liệu cuối cùng.

## 11. Thử nghiệm production có kiểm soát

Benchmark trong môi trường thử nghiệm có thể bỏ sót khác biệt về dữ liệu, traffic và dependency. Khi đủ điều kiện, có thể xác nhận bằng canary hoặc traffic split.

Quy trình an toàn:

1. Triển khai phiên bản mới cho một tỷ lệ nhỏ traffic hoặc một nhóm instance có thể quan sát riêng.
2. Giữ cùng cách định tuyến và so sánh với nhóm baseline trong cùng khoảng thời gian.
3. Theo dõi throughput, p50/p95/p99, error rate, CPU/request, memory, GC và dependency latency.
4. Đặt trước ngưỡng dừng nếu error, latency, CPU throttling hoặc saturation vượt giới hạn.
5. Tăng tỷ lệ traffic theo từng bước khi kết quả ổn định.
6. Rollback nếu guardrail bị vi phạm hoặc kết quả không lặp lại được.

Không so sánh hai nhóm có workload khác nhau mà không phân tầng theo endpoint, kích thước request, khu vực hoặc nhóm người dùng. Nếu traffic split không ngẫu nhiên hoặc nhóm instance có cấu hình khác, khác biệt quan sát được có thể không đến từ phiên bản code.

## 12. Báo cáo kết quả trước và sau

Một báo cáo hiệu năng nên cho người đọc biết thay đổi nào được thử, đo ở đâu, điều kiện ra sao và bằng chứng nào hỗ trợ kết luận.

Mẫu bảng:

| Nhóm | Chỉ số | Trước | Sau | Thay đổi | Đánh giá |
|---|---|---:|---:|---:|---|
| Tải | Offered load | | | | Giữ cùng điều kiện |
| Năng lực | Throughput | | | | Cao hơn/thấp hơn |
| Độ trễ | p50 / p95 / p99 | | | | Đối chiếu SLO |
| CPU | CPU-seconds/operation | | | | Chi phí cho mỗi việc |
| Bộ nhớ | Allocation bytes/operation | | | | Áp lực cấp phát |
| GC | Pause time / frequency | | | | Ảnh hưởng tail latency |
| Đồng thời | Queue depth / active workers | | | | Tìm saturation |
| Dependency | Connection acquire / latency | | | | Phát hiện chuyển nút thắt |
| Độ tin cậy | Error / timeout / retry | | | | Guardrail |

Kèm theo bảng:

- Build ID và commit của hai phiên bản.
- Cấu hình JVM, container và dependency.
- Workload, offered load, thời gian warm-up và thời gian đo.
- Số lần lặp, cách tổng hợp và độ phân tán.
- Các lần chạy bị loại cùng lý do.
- Giới hạn hoặc yếu tố chưa kiểm soát được.
- Quyết định: chấp nhận, cần đo thêm hoặc rollback.

Không chỉ ghi “nhanh hơn 15%”. Hãy ghi rõ chỉ số nào nhanh hơn, tại tải nào, theo phương pháp đo nào và các chỉ số bảo vệ có giữ trong giới hạn không.

## 13. Những sai lầm thường gặp

- **So sánh hai workload khác nhau:** thay đổi payload hoặc tỷ lệ endpoint làm kết quả không còn tương đương. Giữ workload và dữ liệu giống nhau.
- **Đo ngay sau startup:** JIT, class loading và cache warm-up làm lệch số liệu. Tách cold-start test khỏi steady-state test.
- **Chỉ đo một lần:** kết quả có thể bị chi phối bởi GC, scheduler hoặc tải nền. Lặp lại và đánh giá độ phân tán.
- **Chỉ nhìn CPU utilization:** throughput thay đổi làm CPU tổng tăng dù CPU/request giảm. Chuẩn hóa theo operation hoàn tất.
- **Chỉ nhìn latency trung bình:** p95/p99 hoặc error rate có thể xấu đi. Theo dõi percentile và guardrail.
- **Dùng microbenchmark để kết luận toàn hệ thống:** microbenchmark không có network, pool và dependency thật. Bổ sung load test end-to-end.
- **Chạy profiler nặng trong lần đo chính:** overhead không đồng đều làm kết quả sai lệch. Tách profiling và benchmark chính thức.
- **Bỏ qua CPU quota và tải nền:** hai môi trường có năng lực khác nhau. Ghi quota, throttling và tình trạng host.
- **Chọn chỉ số thành công sau khi có kết quả:** dễ dẫn đến kết luận thiên lệch. Đặt giả thuyết và guardrail trước thử nghiệm.
- **Không xác nhận tính đúng đắn:** code nhanh hơn nhưng trả kết quả sai không phải tối ưu. Kiểm thử chức năng trước khi chấp nhận.

## 14. Checklist trước khi chấp nhận tối ưu

- Giả thuyết và chỉ số thành công đã được xác định trước chưa?
- Build, JDK, JVM flags, container và dependency có tương đương không?
- Workload, dữ liệu, offered load và thời gian đo có giống nhau không?
- Warm-up có phù hợp với mục tiêu cold-start hay steady-state không?
- Đã lặp lại đủ số lần và xem độ phân tán chưa?
- Throughput, p50/p95/p99 và error rate có được đo cùng nhau không?
- CPU/request và allocation/request có được chuẩn hóa theo operation hoàn tất không?
- Queue, thread, connection pool, GC và dependency có dấu hiệu bão hòa không?
- Kết quả có được profiler/JFR giải thích khi cần không?
- Có canary, guardrail và kế hoạch rollback khi triển khai production không?
- Báo cáo có ghi build ID, cấu hình, workload, số lần lặp và giới hạn đo không?

## 15. Kết luận

Kiểm chứng tối ưu cần một phép so sánh có kiểm soát giữa baseline và phiên bản mới. Hãy bắt đầu bằng giả thuyết, giữ workload và môi trường tương đương, warm-up JVM phù hợp, lặp lại phép đo và đánh giá đồng thời throughput, latency, CPU, memory, GC, concurrency cùng error rate.

CPU utilization hoặc latency trung bình riêng lẻ không đủ để kết luận. Chuẩn hóa CPU và allocation theo mỗi operation, theo dõi percentile và queue, dùng JMH cho đoạn code nhỏ, dùng load test cho toàn hệ thống và dùng JFR/profiler để giải thích nguyên nhân. Chỉ chấp nhận thay đổi khi cải thiện vượt nhiễu đo, kết quả nghiệp vụ vẫn đúng và các guardrail vận hành được giữ trong giới hạn.
