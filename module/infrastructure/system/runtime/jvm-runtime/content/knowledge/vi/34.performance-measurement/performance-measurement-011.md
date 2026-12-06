# Tối ưu một giả thuyết rồi đo lại cả lợi ích lẫn chi phí

Tối ưu hiệu năng JVM nên bắt đầu bằng một giả thuyết có thể kiểm chứng. Một profile cho thấy method X chiếm nhiều CPU, allocation tăng theo request hoặc p99 latency tăng khi concurrency cao. Từ quan sát đó, ta dự đoán một thay đổi cụ thể sẽ cải thiện một chỉ số xác định. Sau khi thay đổi, cần đo lại trong cùng workload và kiểm tra cả những chi phí phát sinh.

Một tối ưu chỉ có ích khi lợi ích đủ lớn trong điều kiện sử dụng thật và không làm các giới hạn quan trọng khác xấu đi. Giảm thời gian CPU cho một request nhưng làm heap tăng mạnh có thể khiến GC chạy dày hơn. Tăng cache hit có thể giảm I/O nhưng làm tăng retained heap, lock contention và thời gian warm-up. Giảm average latency nhưng làm p99 xấu hơn cũng có thể là một kết quả không chấp nhận được.

Vì vậy, quy trình đúng là: xác định vấn đề, lập giả thuyết, ghi baseline, chọn workload đại diện, thay đổi một yếu tố có kiểm soát, đo lợi ích và chi phí, kiểm tra tính đúng đắn, rồi rollout theo từng bước. Nếu dữ liệu không ủng hộ giả thuyết, hãy quay lại quan sát và thử một giả thuyết khác thay vì giữ thay đổi chỉ vì nó trông có vẻ nhanh hơn.

Bài học thuộc chương **Đo hiệu năng** của module **RUNTIME_JVM_RUNTIME**. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên; đồng thời thực hành đọc GC log, thread dump, heap dump và Java Flight Recorder để giải thích lỗi và tối ưu runtime.

Sau bài học, bạn có thể:

- Viết một giả thuyết tối ưu có thể đo và bác bỏ.
- Xác định baseline, workload và điều kiện thử nghiệm đại diện.
- Chọn chỉ số latency, throughput, CPU, allocation, GC và memory phù hợp.
- Phân biệt bottleneck thực sự với triệu chứng hoặc tương quan.
- Dùng JMH để đo code-level performance và JFR/profiler để tìm nguyên nhân.
- Kiểm soát warm-up, JIT compilation, dead-code elimination và benchmark noise.
- Đánh giá cả lợi ích, chi phí tài nguyên, tail latency và độ phức tạp vận hành.
- Hiểu Amdahl's law và việc bottleneck dịch chuyển sau tối ưu.
- Thiết kế thử nghiệm A/B, canary và tiêu chí rollback.
- Ghi lại kết quả đủ để người khác tái lập và quyết định có nên giữ thay đổi.

## 1. Bắt đầu từ vấn đề người dùng hoặc hệ thống đang gặp

Không phải mọi đoạn code có thể làm nhanh hơn đều đáng tối ưu. Hãy bắt đầu bằng tác động quan sát được:

- Request p99 vượt SLA.
- Throughput không tăng khi thêm CPU.
- CPU utilization cao nhưng lượng request hoàn thành thấp.
- Allocation rate cao làm GC chạy thường xuyên.
- Heap hoặc native memory tăng theo thời gian.
- Queue depth tăng khi tải tăng.
- Startup hoặc warm-up quá lâu.
- Chi phí compute trên mỗi request tăng.
- Một dependency hoặc lock làm nhiều thread phải chờ.

### Phân biệt triệu chứng và nguyên nhân

Ví dụ, p99 tăng có thể đi cùng GC pause, nhưng không có nghĩa GC là nguyên nhân duy nhất. Queueing, lock contention, CPU throttling, network latency hoặc một downstream service chậm cũng có thể làm p99 tăng.

Hãy xác định request path và đo thời gian ở từng tầng trước khi sửa. Nếu chỉ quan sát CPU tổng của process, bạn có thể bỏ sót thread đang chờ I/O hoặc lock.

### Chọn một mục tiêu có ý nghĩa

Mục tiêu tốt mô tả kết quả cần cải thiện và giới hạn cần giữ:

- Giảm p99 của endpoint tìm kiếm dưới tải đại diện.
- Tăng throughput mà không làm CPU/request hoặc error rate vượt ngưỡng.
- Giảm allocation bytes/request trong khi giữ heap live set ổn định.
- Giảm thời gian startup mà không làm steady-state latency xấu đi.

Mục tiêu như “làm code nhanh hơn” quá mơ hồ để đánh giá thành công.

## 2. Viết giả thuyết tối ưu có thể kiểm chứng

Một giả thuyết tốt nối quan sát, nguyên nhân có thể có, thay đổi dự kiến và kết quả đo.

Có thể dùng cấu trúc:

~~~text
Quan sát:
  Chỉ số nào đang xấu và trong workload nào?

Giả thuyết:
  Cơ chế nào đang tạo ra chi phí?

Thay đổi:
  Ta sẽ thay đúng yếu tố nào?

Lợi ích dự kiến:
  Chỉ số nào sẽ cải thiện và vì sao?

Chi phí/rủi ro:
  Tài nguyên, latency hoặc độ phức tạp nào có thể tăng?

Tiêu chí quyết định:
  Mức cải thiện tối thiểu và guardrail nào phải giữ?
~~~

### Ví dụ giả thuyết

Quan sát: JFR cho thấy một endpoint parse cùng schema lặp lại; CPU profile có nhiều thời gian ở bước dựng metadata và allocation profile cho thấy nhiều object metadata ngắn hạn.

Giả thuyết: cache metadata đã biên dịch theo schema có thể giảm CPU và allocation trên request nóng.

Thay đổi: thêm cache có giới hạn kích thước, eviction và quy tắc invalidation rõ ràng.

Lợi ích dự kiến: giảm CPU/request và allocation bytes/request ở workload có schema lặp lại.

Chi phí cần đo: retained heap, cache miss, lock contention, thời gian warm-up, chi phí eviction và hành vi khi cardinality schema tăng.

Tiêu chí quyết định: chỉ giữ nếu throughput hoặc latency cải thiện đủ mức đặt trước, trong khi heap, GC, p99 và error rate vẫn nằm trong guardrail.

### Giả thuyết phải có khả năng bị bác bỏ

Nếu mọi kết quả đều có thể được diễn giải là “tốt hơn”, giả thuyết chưa đủ rõ. Hãy nêu trước dữ liệu nào sẽ khiến bạn kết luận thay đổi không có ích hoặc gây tác hại.

## 3. Đặt baseline trước khi thay đổi

Baseline là tập kết quả đo của phiên bản hiện tại trong điều kiện đã xác định. Không có baseline, bạn không thể biết thay đổi cải thiện bao nhiêu hoặc chỉ trùng với biến động môi trường.

Baseline nên ghi:

- Commit/build hoặc artifact version.
- JDK vendor, version và JVM flags.
- Collector và heap settings.
- Máy, CPU model, số core, memory và storage.
- Container CPU/memory limits và quota.
- OS/kernel hoặc môi trường chạy.
- Dataset và phân bố input.
- Request mix, concurrency và arrival rate.
- Warm-up duration và thời gian đo.
- Throughput, latency distribution và error rate.
- CPU, allocation, GC, heap và native memory.
- Thread/queue/lock metrics khi liên quan.

### Cùng điều kiện mới so sánh được

Nếu bản mới chạy trên máy nhanh hơn, có heap lớn hơn hoặc nhận input dễ hơn, kết quả không thể quy hết cho code change.

Cố định môi trường khi có thể. Nếu không thể cố định hoàn toàn, ghi rõ khác biệt và dùng thiết kế thử nghiệm giảm ảnh hưởng của chúng.

### Baseline cần có nhiều lần chạy

Một lần chạy có thể bị ảnh hưởng bởi background process, JIT warm-up, cache state, CPU frequency hoặc noise của môi trường chia sẻ. Lặp lại các lần chạy và xem độ biến thiên trước khi quyết định một thay đổi nhỏ có ý nghĩa.

## 4. Xây workload đại diện

Benchmark chỉ có ý nghĩa trong phạm vi workload mà nó mô phỏng. Một microbenchmark tốt có thể trả lời câu hỏi hẹp, nhưng không tự dự đoán hiệu năng của toàn service.

Mô tả workload bằng các yếu tố:

- Tỷ lệ request theo endpoint hoặc operation.
- Kích thước và phân bố input.
- Tỷ lệ cache hit/miss.
- Tỷ lệ thành công/lỗi.
- Số thread/concurrency.
- Arrival rate và burst.
- Tỷ lệ read/write.
- Phân bố tenant/key/schema.
- Warm/cold cache.
- Kích thước dữ liệu và live set.
- Hành vi dependency.

### Open-loop và closed-loop load

Trong closed-loop load test, client gửi request tiếp theo sau khi request trước hoàn tất. Khi service chậm, tốc độ gửi cũng giảm; điều này có thể che khuất queueing và overload.

Trong open-loop test, arrival rate được giữ độc lập hơn với response time. Cách này giúp mô phỏng traffic đến liên tục, nhưng cần xử lý đúng thời điểm gửi, queueing và coordinated omission.

Không chỉ ghi “concurrency = 100”. Hãy mô tả cách request được phát, phân bố thời gian đến và cách hệ thống xử lý backlog.

### Workload bình thường và workload biên

Ngoài workload trung bình, hãy thử:

- Payload nhỏ và lớn.
- Cache cold và cache warm.
- Peak concurrency.
- Traffic burst.
- Cardinality cao.
- Dependency chậm.
- Error path tăng.
- Long-running request.
- Dữ liệu lệch phân bố so với benchmark.

Tối ưu chỉ tốt ở một trường hợp hẹp có thể làm các trường hợp khác tệ hơn.

## 5. Chọn chỉ số để đo cả lợi ích lẫn chi phí

Không có một metric duy nhất mô tả đầy đủ hiệu năng.

| Nhóm | Chỉ số | Câu hỏi |
|---|---|---|
| User latency | p50, p95, p99, max | Người dùng chờ bao lâu? Tail có xấu đi không? |
| Throughput | requests/second, operations/second | Hệ thống hoàn thành bao nhiêu việc? |
| Correctness | error rate, timeout, retry | Tối ưu có làm sai hoặc thất bại nhiều hơn không? |
| CPU | CPU time/request, utilization, throttling | Có giảm công việc CPU thật không? |
| Allocation | bytes/op, objects/op, allocation rate | Có giảm tạo object không? |
| GC | pause, frequency, CPU time, reclaimed bytes | Tối ưu ảnh hưởng collector thế nào? |
| Heap | used, committed, live set, retained heap | Bộ nhớ sống và headroom thay đổi ra sao? |
| Native memory | direct buffer, thread stacks, NMT | Chi phí có chuyển ra ngoài heap không? |
| Concurrency | lock wait, queue depth, active threads | Có thêm contention hoặc backlog không? |
| Operations | startup, warm-up, code cache, recovery | Có chi phí ở vòng đời khác không? |

### Đo theo đơn vị công việc

CPU tổng thấp hơn có thể chỉ vì hệ thống xử lý ít request hơn. Hãy đo CPU/request hoặc CPU/operation bên cạnh utilization và throughput.

Tương tự, heap used thấp hơn không nhất thiết là tốt nếu cache hit giảm và downstream I/O tăng.

### Theo dõi guardrail

Chọn các ngưỡng không được vi phạm, ví dụ:

- Error rate không tăng vượt mức cho phép.
- p99 không xấu hơn ngưỡng.
- Heap retained không tăng quá budget.
- CPU/request không tăng đáng kể.
- GC pause và allocation không vượt giới hạn.
- Queue depth không tăng liên tục.

Guardrail giúp phát hiện trade-off trước khi thay đổi được rollout rộng.

## 6. Phân biệt latency, throughput và utilization

**Latency** là thời gian một operation hoàn thành. **Throughput** là số operation hoàn thành trong một đơn vị thời gian. **Utilization** mô tả mức dùng tài nguyên.

Ba đại lượng có liên hệ nhưng không thay thế nhau.

Ví dụ, tăng concurrency có thể làm throughput tăng tới một điểm, sau đó queueing và contention làm latency tăng nhanh. CPU utilization cao có thể là dấu hiệu CPU-bound, nhưng cũng có thể là GC hoặc spin loop đang tiêu thụ CPU.

### Percentile quan trọng hơn average trong service

Average latency có thể che khuất một nhóm request rất chậm. Hãy xem p50, p95 và p99 cùng error rate. Đừng lấy percentile của từng instance rồi tính trung bình đơn giản để tạo percentile tổng; cần gộp histogram hoặc dữ liệu phân phối phù hợp.

### Throughput phải đi cùng chất lượng

Một service báo 20.000 request/second nhưng trả nhiều lỗi hoặc timeout không có hiệu năng hữu ích. Chỉ tính operation hoàn tất đúng theo semantics mong muốn.

### Little's Law

Trong hệ thống ổn định, quan hệ cơ bản là:

\[
L = \lambda W
\]

Trong đó L là số request trung bình đang ở trong hệ thống, λ là arrival/completion rate trung bình và W là thời gian trung bình trong hệ thống. Khi arrival rate giữ nguyên mà latency tăng, số request đang chờ hoặc xử lý thường tăng theo.

Quan hệ này giúp hiểu vì sao concurrency và queue depth có thể tăng khi service chậm.

## 7. Tìm bottleneck trước khi tối ưu

CPU profile, allocation profile, thread dump, JFR và metric hệ thống giúp xác định chi phí thực sự.

### CPU-bound

Dấu hiệu:

- CPU gần giới hạn.
- Hot method chiếm phần lớn CPU samples.
- Throughput tăng ít khi tăng concurrency.
- Thread chủ yếu RUNNABLE và tiêu thụ CPU.

Hãy tìm method hot, thuật toán có độ phức tạp cao, serialization, parsing, hashing hoặc tính toán lặp.

### Allocation/GC-bound

Dấu hiệu:

- Allocation rate cao.
- Nhiều object ngắn hạn.
- GC chạy dày hoặc pause/CPU tăng.
- Throughput giảm khi heap pressure tăng.

JFR allocation events, GC log và profiler có thể chỉ ra allocation site. Giảm allocation có thể có lợi, nhưng hãy đo xem object đó có thực sự nằm trên hot path.

### Lock/contention-bound

Dấu hiệu:

- Nhiều thread BLOCKED hoặc chờ monitor.
- JFR ghi nhận monitor contention.
- Throughput không tăng theo số thread.
- Một lock hoặc queue trở thành điểm tuần tự.

Tăng thread count thường không giải quyết contention và có thể làm tình hình tệ hơn.

### I/O hoặc dependency-bound

Dấu hiệu:

- CPU không bận nhưng latency cao.
- Thread WAITING/TIMED_WAITING ở network, database hoặc filesystem.
- Queue tăng ở dependency.
- Response time tương quan với downstream latency.

Tối ưu CPU ở service không giải quyết được một database đang chậm.

### Không tối ưu theo cảm giác

Nếu chưa có profile hoặc metric chỉ ra bottleneck, thay đổi code có thể chỉ làm tăng độ phức tạp mà không cải thiện vấn đề thật.

## 8. Chọn công cụ phù hợp: JMH, JFR và profiler

Các công cụ trả lời các câu hỏi khác nhau.

| Công cụ | Dùng để | Không thay thế |
|---|---|---|
| JMH | Microbenchmark Java method/operation có kiểm soát | Load test toàn service |
| JFR | Ghi event runtime: CPU, allocation, GC, lock, compilation | Benchmark có workload và control đầy đủ |
| Async-profiler hoặc profiler tương đương | CPU, allocation, lock hoặc native profiling tùy chế độ | Metric user-facing |
| Thread dump | Trạng thái thread, stack, lock tại snapshot | Timeline chi tiết |
| GC log | Collection, pause, heap occupancy | Object graph và allocation source đầy đủ |
| Heap dump/MAT | Retained object, dominator và path to roots | CPU profile |
| Load test | Hành vi service dưới traffic | Giải thích chính xác method hot nếu không có profiler |

### Dùng JFR

JFR có thể chạy recording trong một khoảng thời gian:

~~~bash
jcmd <pid> JFR.start name=perf-study settings=profile duration=60s filename=perf-study.jfr
~~~

Sau khi recording hoàn tất, xem summary:

~~~bash
jfr summary perf-study.jfr
~~~

Phân tích event trong JDK Mission Control hoặc công cụ tương thích. Recording settings quyết định event nào được ghi và mức chi tiết; profile có overhead nên cần cân nhắc trong production.

### Dùng profiler

CPU sampling thường hữu ích để tìm method tiêu thụ CPU. Allocation profiling giúp xác định nơi tạo object. Lock profiling giúp tìm contention. Sampling có overhead thấp hơn một số dạng instrumentation nhưng vẫn cần hiểu cách profiler thu thập dữ liệu.

### Quan sát trước khi sửa

Hãy lưu recording hoặc profile của baseline. Sau thay đổi, thu thập cùng loại dữ liệu trong cùng workload để so sánh.

## 9. Thiết kế microbenchmark Java bằng JMH

JMH (Java Microbenchmark Harness) được thiết kế để giảm nhiều lỗi thường gặp khi đo code Java.

Ví dụ:

~~~java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class ParseBenchmark {
    @Param({"small", "large"})
    public String inputKind;

    private String input;

    @Setup(Level.Trial)
    public void setup() {
        input = createInput(inputKind);
    }

    @Benchmark
    public int parse() {
        return parseInput(input);
    }
}
~~~

Đây là skeleton minh họa; createInput() và parseInput() đại diện logic ứng dụng. Cần chạy benchmark trong project JMH được cấu hình đúng và giữ input phù hợp với câu hỏi đo.

### Những thành phần quan trọng

- **State:** xác định state được chia sẻ theo thread, group hoặc benchmark.
- **Param:** chạy nhiều loại input hoặc cấu hình.
- **Setup:** chuẩn bị dữ liệu ngoài phần đo nếu setup không thuộc operation cần benchmark.
- **Warmup:** cho JIT và runtime đi tới trạng thái ổn định phù hợp.
- **Measurement:** các iteration dùng để đo.
- **Fork:** chạy JVM process riêng để giảm nhiễu từ state/compilation của benchmark khác.
- **BenchmarkMode:** chọn throughput, average time, sample time hoặc single-shot theo mục tiêu.
- **OutputTimeUnit:** đơn vị hiển thị kết quả.

### Tránh dead-code elimination

Nếu kết quả tính toán không được sử dụng, compiler có thể loại bỏ một phần hoặc toàn bộ công việc. Hãy trả kết quả, tiêu thụ bằng Blackhole hoặc thiết kế benchmark để kết quả có tác động quan sát được.

### Tránh constant folding không đại diện

Nếu input luôn là một hằng số dễ biết, JIT có thể tính trước kết quả. Dùng state/parameter và dữ liệu runtime thích hợp để đo công việc thực sự cần.

### Tránh benchmark chỉ đo setup

Nếu benchmark tạo dữ liệu, mở file hoặc kết nối database trong mỗi invocation, hãy xác định đó có phải chi phí thuộc operation production hay chỉ là setup. Không loại bỏ chi phí thật khỏi benchmark, cũng không vô tình tính cả setup không liên quan.

### Đo allocation với JMH

JMH có profiler GC tích hợp trong nhiều cấu hình:

~~~bash
java -jar benchmarks.jar ParseBenchmark -prof gc
~~~

Output có thể cung cấp allocation rate và bytes/op. Hãy xác minh profiler tương thích với JDK và môi trường chạy.

## 10. Warm-up và tiered compilation

Java method thường bắt đầu thực thi trong interpreter hoặc mức biên dịch thấp, rồi được biên dịch tối ưu khi đủ hot. Vì vậy, thời gian ở giai đoạn đầu có thể khác steady state.

### Vì sao warm-up quan trọng?

Warm-up có thể bao gồm:

- Class loading và initialization.
- JIT compilation.
- Profile collection.
- Cache population.
- Connection pool establishment.
- Runtime initialization.

Nếu measurement bắt đầu quá sớm, bạn có thể đo startup/warm-up thay vì steady-state. Nếu production thường xuyên scale-to-zero hoặc process sống ngắn, startup/warm-up lại chính là chi phí cần đo.

### Warm-up phải đại diện

Nếu warm-up chỉ dùng input nhỏ hoặc một receiver type, profile JIT có thể không đại diện cho measurement. Dùng workload gần với phân bố thực tế và ghi rõ số iteration, duration và trạng thái cache.

### Không warm-up vô hạn

Warm-up quá dài làm tốn thời gian và có thể che giấu chi phí startup. Hãy xác định câu hỏi: đo cold start, time-to-steady-state hay steady-state throughput?

## 11. Kiểm soát benchmark noise và sai lệch

Kết quả benchmark chịu ảnh hưởng của:

- CPU frequency scaling và thermal throttling.
- Background process.
- Container CPU quota và noisy neighbor.
- GC timing.
- JIT compilation và code cache.
- Page cache, filesystem và network.
- Dataset/cache state.
- Thread scheduling.
- JVM startup và fork differences.

### Quy trình giảm noise

1. Dùng cùng máy hoặc cùng loại instance.
2. Cố định JDK, flags và container limits.
3. Chạy baseline và candidate trong điều kiện tương đương.
4. Có warm-up riêng.
5. Dùng nhiều fork/iteration.
6. Tránh chạy workload cạnh tranh trên cùng host.
7. Ghi lại environment và command line.
8. Lặp lại khi kết quả bất thường.
9. Xem phân phối và biến thiên, không chỉ một con số trung bình.

### Outlier không phải lúc nào cũng nên xóa

Một outlier có thể do noise, nhưng cũng có thể là pause GC, throttling hoặc tail behavior thực tế. Trước khi loại bỏ, tìm nguyên nhân và quy tắc xử lý phải được xác định trước.

### Không so sánh hai lần chạy khác tải

Nếu candidate nhận request ít hơn, payload nhỏ hơn hoặc cache warm hơn, kết quả thấp hơn không chứng minh code tốt hơn.

## 12. Phân tích thống kê và mức cải thiện có ý nghĩa

Một thay đổi 1% có thể nằm trong noise của benchmark. Hãy xem độ biến thiên giữa các fork và lần chạy, không chỉ nhìn delta của một lần.

### So sánh effect size

Ví dụ, nếu baseline trung bình 100 microseconds và candidate 98 microseconds, mức giảm quan sát là 2%. Cần biết độ phân tán và số lần lặp để đánh giá liệu mức chênh này có ổn định hay không.

### Percentile cần đủ mẫu

p99 được ước lượng từ phần đuôi phân phối. Với số lượng request quá ít, p99 có thể rất không ổn định. Hãy dùng đủ samples và histogram phù hợp.

### Không gộp percentile bằng phép trung bình

Nếu instance A có p99 100 ms và instance B có p99 300 ms, trung bình 200 ms không phải p99 tổng. Cần gộp histogram hoặc raw latency observations theo phương pháp đúng.

### Xác định ngưỡng có ý nghĩa trước

Ví dụ:

- Latency p95 phải giảm ít nhất 5%.
- p99 không được tăng quá 2%.
- CPU/request không tăng.
- Heap retained không vượt budget.
- Error rate không tăng.

Các ngưỡng cụ thể phải theo SLA và chi phí của hệ thống, không có một con số chung cho mọi ứng dụng.

## 13. Đo cả chi phí bộ nhớ và GC

Một tối ưu CPU có thể tăng memory footprint. Ví dụ cache hoặc object pooling giảm tính toán/lần cấp phát nhưng giữ object lâu hơn.

Theo dõi:

- Allocation bytes/op.
- Allocation rate theo thời gian.
- Object count và tuổi object.
- Heap used/committed/max.
- Live set sau GC.
- Retained heap và dominator.
- GC frequency, pause và CPU time.
- Promotion rate và old-generation occupancy.
- Direct buffer/native memory.
- Cache size và eviction rate.

### Giảm allocation chưa chắc giảm memory

Object pooling có thể giảm allocation rate nhưng giữ pool lớn suốt vòng đời process. Nếu object hiếm khi được tái sử dụng, pool có thể tăng retained heap và làm cache locality kém.

### Cache cần đo cả hit và cost

Một cache có hit ratio cao nhưng lock contention lớn vẫn có thể làm throughput giảm. Cache không giới hạn cardinality có thể gây memory leak. Cần đo hit/miss, size, eviction, load latency, contention và retained heap.

### GC pause và total GC CPU

Pause thấp không nhất thiết đồng nghĩa GC cost thấp. Collector concurrent có thể dùng nhiều CPU nhưng ít pause. Hãy đo cả pause distribution và GC CPU/throughput.

## 14. Đo chi phí concurrency và contention

Một thay đổi có thể làm code nhanh hơn khi chạy một thread nhưng chậm hơn khi concurrency cao.

Ví dụ, cache dùng synchronized map có thể nhanh ở single-thread benchmark nhưng trở thành bottleneck khi nhiều thread cập nhật cùng lúc.

### Các chỉ số cần xem

- Active thread count.
- BLOCKED/WAITING time.
- Monitor contention.
- Lock wait/hold time.
- Queue depth và queue wait.
- Context switch hoặc CPU saturation.
- Throughput theo concurrency.
- p95/p99 khi tăng số client.

### Thread-local optimization

ThreadLocal có thể giảm contention cho state riêng từng thread, nhưng trên thread pool dài hạn nó có thể giữ object qua nhiều request nếu không remove. Hãy đo cả memory retention và số thread.

### Object pooling

Pooling có thể tránh allocation nhưng thêm synchronization, lifecycle và reset cost. Với object nhỏ, allocation và generational GC có thể rẻ hơn pool. Hãy đo trên JDK và collector thực tế.

## 15. Amdahl's law và bottleneck dịch chuyển

Nếu chỉ một phần chương trình được cải thiện, tốc độ tổng thể bị giới hạn bởi phần không thay đổi.

Amdahl's law mô tả speedup tối đa:

\[
S = \frac{1}{(1-P) + \frac{P}{N}}
\]

Trong đó P là phần thời gian có thể cải thiện, N là speedup của phần đó.

Ví dụ, nếu 20% thời gian request nằm trong một method và method đó nhanh hơn gấp đôi, speedup tổng thể tối đa là:

\[
S = \frac{1}{0.8 + 0.2/2} \approx 1.11
\]

Tức khoảng 11% trong điều kiện mô hình đơn giản, không phải 50%.

### Bottleneck chuyển sau tối ưu

Ban đầu service CPU-bound ở JSON parsing. Sau khi giảm parse cost, database latency có thể trở thành phần chiếm ưu thế. Tối ưu tiếp parsing có thể đem lại lợi ích rất nhỏ.

Hãy profile lại sau mỗi thay đổi lớn. Không giả định bottleneck cũ vẫn là bottleneck mới.

## 16. Đánh giá chi phí vận hành và độ phức tạp

Chi phí tối ưu không chỉ là CPU và memory. Một thay đổi có thể làm hệ thống khó vận hành hơn.

Cần cân nhắc:

- Code phức tạp hơn.
- Cache invalidation khó hơn.
- Tăng startup/warm-up.
- Thêm cấu hình cần quản lý.
- Thêm dependency hoặc native component.
- Tăng rủi ro race condition.
- Tăng khó khăn debug.
- Tăng disk/log/telemetry volume.
- Thay đổi behavior khi lỗi hoặc overload.
- Tác động tới portability giữa JDK/vendor.

### Performance budget

Có thể xem ngân sách chi phí theo operation:

| Tài nguyên | Baseline | Sau tối ưu | Guardrail |
|---|---:|---:|---|
| CPU/request | Đo | Đo | Không vượt budget |
| Allocation/request | Đo | Đo | Không tăng ngoài dự kiến |
| Heap retained | Đo | Đo | Trong memory budget |
| p99 latency | Đo | Đo | Không vượt SLA |
| Error rate | Đo | Đo | Không tăng |
| Startup/warm-up | Đo | Đo | Phù hợp scale policy |

Điền dữ liệu đo thực tế; không dùng bảng này để tạo số liệu giả.

## 17. Ví dụ thực hành: thêm cache metadata có giới hạn

Giả sử profile cho thấy parse schema metadata lặp lại. Ta thử cache metadata đã tạo.

### Trước thay đổi

~~~java
Metadata parseMetadata(Schema schema) {
    return expensiveParse(schema);
}
~~~

Mỗi lần gọi đều tạo metadata mới và thực hiện parse.

### Sau thay đổi

~~~java
final class MetadataCache {
    private final Cache<SchemaKey, Metadata> cache =
            createBoundedCache();

    Metadata get(Schema schema) {
        SchemaKey key = SchemaKey.from(schema);
        return cache.get(key, ignored -> expensiveParse(schema));
    }
}
~~~

createBoundedCache() đại diện cache có giới hạn size/weight và eviction; đây không phải API Java chuẩn. Implementation thực tế phải xác định concurrency, expiry và invalidation.

### Lợi ích dự kiến

- Ít parse metadata hơn.
- CPU/request giảm khi schema lặp lại.
- Allocation bytes/request có thể giảm.
- Throughput có thể tăng ở workload có cache hit.

### Chi phí phải đo

- Retained heap tăng do cache giữ metadata.
- Cache miss có thể tăng latency.
- Lock contention hoặc concurrent load có thể xuất hiện.
- Eviction và invalidation tiêu tốn CPU.
- Cardinality schema tăng làm memory tăng.
- Cold start có thể chậm vì cache chưa warm.
- Dữ liệu schema thay đổi có thể tạo stale metadata nếu invalidation sai.

### Thí nghiệm

Chạy cùng workload trên baseline và candidate:

1. Warm cache với phân bố schema đại diện.
2. Đo cache hit/miss và CPU/request.
3. Đo allocation và retained heap.
4. Tăng concurrency để kiểm tra contention.
5. Tăng cardinality để kiểm tra memory budget.
6. Thử schema update để xác nhận invalidation.
7. So sánh p50/p95/p99 và error rate.

Chỉ giữ cache nếu lợi ích thực tế lớn hơn memory/complexity cost và không vi phạm guardrail.

## 18. Thiết kế A/B và thử nghiệm production

Microbenchmark và load test có thể không phản ánh hoàn toàn production. Với thay đổi quan trọng, hãy xác minh trên traffic thực tế theo cách kiểm soát.

### A/B hoặc canary

- Chọn một nhóm instance nhỏ cho candidate.
- Giữ nhóm control chạy baseline.
- Phân phối traffic tương đương.
- Theo dõi cùng metric và cùng cửa sổ thời gian.
- Ghi nhận khác biệt về host, zone, tenant và traffic mix.
- Tăng tỷ lệ candidate khi guardrail vẫn tốt.
- Rollback nếu có regression.

### Tránh bias

Nếu candidate chạy trên host tốt hơn hoặc nhận traffic dễ hơn, kết quả A/B có thể bị lệch. Cân bằng instance, randomize routing khi phù hợp và so sánh theo cùng loại workload.

### Canary phải có tiêu chí dừng

Định nghĩa trước:

- Error rate tối đa.
- p95/p99 tối đa.
- CPU/memory budget.
- GC pause hoặc OOME threshold.
- Queue depth/backlog.
- Thời gian quan sát tối thiểu.

Không đợi tới khi toàn bộ fleet bị ảnh hưởng mới rollback.

## 19. Quy trình quyết định giữ hay loại bỏ một tối ưu

Sau khi đo, phân loại kết quả:

| Kết quả | Quyết định |
|---|---|
| Lợi ích rõ, chi phí trong guardrail, correctness giữ nguyên | Có thể giữ và rollout |
| Lợi ích nhỏ hơn noise | Chưa có bằng chứng; không tuyên bố thành công |
| Latency tốt hơn nhưng memory vượt budget | Điều chỉnh hoặc loại bỏ |
| Throughput tăng nhưng p99/error rate xấu | Đánh giá theo SLA; có thể không chấp nhận |
| Microbenchmark tốt nhưng service không cải thiện | Kiểm tra workload và bottleneck tổng thể |
| Kết quả không lặp lại | Thiết kế lại thử nghiệm |
| Correctness hoặc data integrity thay đổi | Rollback ngay và điều tra |
| Lợi ích chỉ có ở workload hiếm | Đánh giá giá trị nghiệp vụ trước khi giữ complexity |

### Đừng giữ thay đổi chỉ vì đã đầu tư công sức

Kết quả thử nghiệm là dữ liệu, không phải đánh giá công sức. Một giả thuyết bị bác bỏ vẫn hữu ích nếu nó giúp loại bỏ một hướng tối ưu không hiệu quả.

### Lưu lại cả kết quả âm

Ghi rõ thay đổi nào không giúp, workload nào đã thử và lý do loại bỏ. Điều này tránh lặp lại cùng thử nghiệm và giúp người khác hiểu quyết định.

## 20. Ghi chép thí nghiệm để tái lập

Một experiment record nên có:

- Tên và mục tiêu.
- Vấn đề quan sát được.
- Giả thuyết.
- Commit baseline và candidate.
- JDK, flags, collector và môi trường.
- Workload/dataset/concurrency.
- Command và tool version.
- Warm-up/fork/measurement configuration.
- Baseline metrics.
- Candidate metrics.
- Chi phí và guardrail.
- Correctness result.
- Kết luận: keep, revise, reject hoặc inconclusive.
- Người thực hiện và thời điểm.
- Link tới JFR, profile, log và raw results.

Không chỉ lưu screenshot của một con số. Hãy lưu dữ liệu thô hoặc artifact đủ để tái phân tích.

## 21. Những sai lầm thường gặp khi tối ưu

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Tối ưu trước khi profile | Sửa sai bottleneck | Đo và tìm hot path trước |
| Chỉ đo average latency | Bỏ qua tail regression | Xem p50/p95/p99 và error rate |
| Chạy benchmark một lần | Dễ nhầm noise với cải thiện | Nhiều fork/iteration và lặp lại |
| Không kiểm soát warm-up | Đo lẫn startup/JIT | Xác định cold-start hay steady-state |
| Input là hằng số | JIT có thể constant-fold | Dùng dữ liệu đại diện và state phù hợp |
| Kết quả không được tiêu thụ | Dead-code elimination | Trả kết quả hoặc dùng Blackhole |
| Chỉ dùng microbenchmark | Không thấy queue/dependency/GC toàn service | Kết hợp load test và production metrics |
| Tăng thread để tăng throughput | Có thể tăng contention và queue | Đo scaling theo concurrency |
| Thêm cache không giới hạn | Retained heap và leak | Bound size/weight, eviction và invalidation |
| Pool mọi object | Giữ memory, thêm lock/reset cost | Đo allocation so với pooling |
| Giảm allocation nhưng tăng live set | GC/heap cost có thể tăng | Đo cả allocation và retained memory |
| Thay nhiều biến cùng lúc | Không biết nguyên nhân kết quả | Thay một yếu tố mỗi experiment |
| Không đo correctness | Tối ưu có thể làm sai behavior | Chạy test và invariant checks |
| Không có rollback | Regression lan rộng | Canary và rollback threshold |
| Chỉ ghi kết quả tốt | Mất tri thức từ thử nghiệm thất bại | Ghi cả kết quả âm và điều kiện đo |

## 22. Checklist thực hành cho một giả thuyết tối ưu

Trước khi sửa:

- [ ] Vấn đề và tác động đã được xác định.
- [ ] Có profile/metric hỗ trợ giả thuyết.
- [ ] Giả thuyết và tiêu chí bác bỏ đã được viết.
- [ ] Baseline và workload được lưu.
- [ ] Chỉ số lợi ích và guardrail được chọn.
- [ ] Correctness expectation đã rõ.

Trong khi thử nghiệm:

- [ ] Chỉ thay đổi một yếu tố chính.
- [ ] JDK, flags, môi trường và input được ghi lại.
- [ ] Warm-up và measurement phù hợp câu hỏi.
- [ ] Có đủ fork/iteration hoặc sample.
- [ ] Ghi cả latency, throughput và tài nguyên.
- [ ] Theo dõi allocation, GC, memory và contention liên quan.

Trước khi rollout:

- [ ] Correctness tests pass.
- [ ] Lợi ích vượt noise và đạt ngưỡng đặt trước.
- [ ] Không vi phạm guardrail.
- [ ] Có canary và rollback criteria.
- [ ] Có dashboard/alert theo dõi sau deploy.
- [ ] Experiment record đủ để tái lập.

## 23. Bài tập tự kiểm tra

### Bài 1: Viết giả thuyết

Một endpoint có p99 cao; JFR cho thấy CPU tập trung ở serialization.

**Câu hỏi:** Viết giả thuyết tối ưu, thay đổi dự kiến, lợi ích và ít nhất ba chi phí cần đo.

**Gợi ý:** Xem CPU/request, allocation, payload size, p99 và correctness.

### Bài 2: Baseline không công bằng

Candidate chạy trên máy có CPU nhanh hơn và nhận payload nhỏ hơn baseline.

**Câu hỏi:** Vì sao không thể kết luận candidate nhanh hơn? Hãy thiết kế lại phép đo.

**Gợi ý:** Cùng môi trường, workload và điều kiện warm-up.

### Bài 3: Microbenchmark tốt, production không đổi

Một method nhanh hơn 40% trong JMH nhưng service throughput chỉ tăng 1%.

**Câu hỏi:** Dùng Amdahl's law để giải thích. Cần profile bottleneck mới nào?

**Gợi ý:** Method có thể chiếm phần nhỏ tổng thời gian; bottleneck có thể dịch chuyển.

### Bài 4: Cache giảm CPU nhưng tăng heap

Cache metadata làm CPU/request giảm nhưng retained heap tăng nhanh theo tenant count.

**Câu hỏi:** Những metric và guardrail nào quyết định có giữ cache không?

**Gợi ý:** Size/cardinality, eviction, hit ratio, retained heap, GC và p99.

### Bài 5: Pooling làm chậm khi concurrency cao

Object pool nhanh ở một thread nhưng throughput giảm ở 64 thread.

**Câu hỏi:** Cơ chế nào có thể gây regression? Cần đo lock contention và allocation ra sao?

**Gợi ý:** Shared lock, reset cost, false sharing hoặc pool contention.

### Bài 6: Average tốt, p99 xấu

Candidate giảm average latency nhưng p99 tăng gấp đôi.

**Câu hỏi:** Vì sao average không đủ? Hãy nêu các nguyên nhân có thể và cách kiểm tra.

**Gợi ý:** Queueing, lock, GC, cache miss, outlier và dependency tail.

### Bài 7: Canary rollback

Một tối ưu tăng throughput 8% nhưng error rate và CPU throttling cùng tăng.

**Câu hỏi:** Bạn có giữ thay đổi không? Hãy xác định guardrail và cách rollback.

**Gợi ý:** Throughput phải được đánh giá cùng correctness, resource cost và SLA.

## 24. Ghi nhớ khi tối ưu một giả thuyết

Một quyết định tối ưu đáng tin cậy cần trả lời bốn câu hỏi:

1. **Vấn đề nào đang được giải quyết?** Dùng metric và profile để chỉ ra bottleneck trong workload cụ thể.
2. **Thay đổi dự kiến tác động bằng cơ chế nào?** Viết giả thuyết có thể kiểm chứng và tiêu chí bác bỏ.
3. **Lợi ích và chi phí thay đổi ra sao?** Đo latency distribution, throughput, CPU, allocation, GC, heap, native memory, contention và correctness.
4. **Kết quả có lặp lại và an toàn khi rollout không?** Dùng baseline, nhiều lần đo, workload đại diện, canary, guardrail và rollback.

Không tối ưu chỉ vì một đoạn code trông chưa gọn hoặc một microbenchmark cho kết quả đẹp. Hãy bắt đầu từ dữ liệu, thay một yếu tố có kiểm soát, đo cả lợi ích lẫn chi phí và ghi lại kết quả âm. Một tối ưu chỉ nên được giữ khi nó cải thiện mục tiêu thực tế, không làm vi phạm giới hạn hệ thống và có thể được tái lập trong điều kiện đã mô tả.

