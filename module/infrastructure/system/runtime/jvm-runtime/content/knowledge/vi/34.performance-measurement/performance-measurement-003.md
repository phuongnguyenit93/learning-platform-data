# Phân biệt đo vi mô với kiểm thử toàn ứng dụng

Một method Java chạy nhanh hơn chưa chắc làm service nhanh hơn. Một microbenchmark có thể cho thấy parser giảm 20% CPU time, nhưng endpoint thực tế vẫn chậm vì request phải chờ connection pool, database, network hoặc executor queue. Ngược lại, load test có thể cho thấy throughput giảm nhưng không chỉ ra method nào đang tiêu thụ CPU. Hai loại phép đo bổ sung cho nhau, nhưng chúng có ranh giới, giả định và cách diễn giải khác nhau.

**Đo vi mô (microbenchmark)** cô lập một operation nhỏ như method, thuật toán, cấu trúc dữ liệu hoặc đoạn xử lý để đo chi phí trong một JVM. **Kiểm thử toàn ứng dụng (end-to-end hoặc service-level performance test)** đưa workload qua đường xử lý thực tế của service, bao gồm nhiều thành phần và dependency, để đo latency, throughput, error rate, tài nguyên và hành vi dưới tải. Giữa hai đầu còn có component benchmark, integration test và load test theo phạm vi.

Bài học thuộc chương **Đo hiệu năng** của module **RUNTIME_JVM_RUNTIME**. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên; đồng thời thực hành đọc GC log, thread dump, heap dump và Java Flight Recorder để giải thích lỗi và tối ưu runtime.

Sau bài học, bạn có thể:

- Phân biệt microbenchmark, component benchmark, integration test, load test và end-to-end performance test.
- Chọn cấp độ đo phù hợp với câu hỏi kỹ thuật.
- Hiểu vòng đời benchmark trong JVM: warm-up, JIT, measurement, fork và state.
- Dùng JMH đúng cách và tránh dead-code elimination, constant folding, loop distortion và profile contamination.
- Hiểu vì sao một method benchmark tốt chưa chứng minh toàn service tốt hơn.
- Thiết kế kiểm thử service với request mix, dữ liệu, dependency và concurrency đại diện.
- Đo latency distribution, throughput, CPU, memory, GC và queue ở cấp ứng dụng.
- Kết hợp microbenchmark với profiler, JFR, GC log và production telemetry.
- Đánh giá noise, tính lặp lại và mức độ áp dụng của kết quả.
- Viết báo cáo performance có phạm vi kết luận và giới hạn rõ ràng.

## 1. Hai cấp độ đo trả lời hai câu hỏi khác nhau

Microbenchmark hỏi: **operation này tốn bao nhiêu thời gian hoặc tài nguyên trong điều kiện được cô lập?**

End-to-end test hỏi: **người dùng hoặc hệ thống gọi service sẽ quan sát điều gì khi toàn bộ đường xử lý nhận workload thực tế?**

| Khía cạnh | Microbenchmark | Kiểm thử toàn ứng dụng |
|---|---|---|
| Đơn vị đo | Method, operation, algorithm | Request, transaction, job hoặc workflow |
| Phạm vi | Hẹp, có kiểm soát | Nhiều component và dependency |
| Môi trường | Thường trong một JVM process | Service, container, network và dependency |
| Metric chính | ns/op, ops/s, allocation/op | p50/p95/p99, throughput, error, CPU, memory |
| Khả năng cô lập | Cao hơn | Thấp hơn, nhiều biến cùng tác động |
| Câu hỏi phù hợp | Cách triển khai A có nhanh hơn B? | Service có đạt SLO dưới tải không? |
| Rủi ro | Kết quả không đại diện đường chạy thật | Khó quy nguyên nhân cho một method |

### Ví dụ

Một hàm parse JSON có hai implementation. JMH có thể so sánh CPU time và allocation của hai implementation trên cùng payload.

Nhưng API dùng hàm đó còn phải nhận request, xác thực, lấy connection, gọi database, serialize response và trả qua network. Nếu database chiếm 90% latency, parser nhanh hơn 20% có thể chỉ làm p99 toàn endpoint thay đổi rất ít.

### Không thay thế lẫn nhau

Microbenchmark không mô phỏng đầy đủ queue, network, dependency và concurrency. End-to-end test không cô lập được chi phí của một method khi nhiều thành phần cùng hoạt động. Chọn công cụ theo câu hỏi, rồi nối kết quả giữa các cấp độ.

## 2. Thang đo hiệu năng từ nhỏ đến lớn

Có thể chia hoạt động đo thành nhiều cấp:

~~~text
Algorithm / method
       |
       v
Microbenchmark (JMH)
       |
       v
Component / library benchmark
       |
       v
Integration performance test
       |
       v
Service load / stress / soak test
       |
       v
End-to-end workflow / production telemetry
~~~

### Microbenchmark

Đo một operation nhỏ trong JVM. Ví dụ: parse một payload, lookup trong map, encode buffer hoặc transform collection.

### Component benchmark

Đo một component có ranh giới lớn hơn như repository, serializer, cache client hoặc batch processor. Component có thể dùng fake dependency hoặc embedded service, nhưng vẫn cần ghi rõ phạm vi.

### Integration performance test

Đo tương tác giữa các component thật hoặc gần thật, ví dụ application với database, broker hoặc cache. Nó giúp tìm chi phí serialization, protocol, connection pool và query behavior.

### Service load test

Gửi workload vào service qua interface gần production để đo capacity, latency, queueing, resource usage và overload behavior.

### End-to-end workflow

Đo hành trình xuyên nhiều service hoặc hệ thống từ điểm bắt đầu đến kết quả nghiệp vụ. Kết quả phản ánh trải nghiệm tổng thể nhưng khó quy nguyên nhân nếu thiếu tracing.

### Production measurement

Telemetry/canary phản ánh traffic thật và môi trường thật. Nó bổ sung bằng chứng cho test có kiểm soát, nhưng cần rollout an toàn và kiểm soát confounders.

## 3. Khi nào nên dùng microbenchmark?

Dùng microbenchmark khi câu hỏi đủ hẹp và có thể cô lập.

Ví dụ:

- So sánh hai thuật toán sort/filter trên cùng dữ liệu.
- Đo chi phí parse/serialize một định dạng.
- So sánh collection hoặc data structure.
- Đo allocation của một operation.
- Đánh giá một thay đổi code có giảm CPU time không.
- Xác định một method có trở thành hot path sau profiling hay không.

### Điều kiện phù hợp

- Operation có thể gọi lặp lại với input xác định.
- Setup có thể tách khỏi phần timed.
- Có thể tránh dependency không kiểm soát.
- Output có thể quan sát để tránh compiler loại bỏ công việc.
- JVM có đủ thời gian warm-up và measurement.
- Kết quả có thể lặp lại trên cùng môi trường.

### Khi microbenchmark không phù hợp

Nếu câu hỏi liên quan queue, network, database, thread scheduling, autoscaling, cache cluster hoặc end-to-end SLO, một method benchmark không đủ. Dùng component/integration/load test phù hợp.

## 4. Khi nào cần kiểm thử toàn ứng dụng?

Dùng service-level hoặc end-to-end test khi muốn biết hành vi của toàn đường xử lý.

Các câu hỏi điển hình:

- p95/p99 có đạt SLO ở peak traffic không?
- Service xử lý được bao nhiêu request thành công mỗi giây?
- Queue có tăng liên tục khi arrival rate tăng không?
- CPU/memory có nằm trong container budget không?
- Database pool, broker hoặc downstream có thành bottleneck không?
- Autoscaling có theo kịp burst không?
- Khi dependency chậm, timeout/retry/backpressure hoạt động thế nào?
- Sau soak test, heap/RSS/thread/queue có drift không?

### End-to-end không có nghĩa phải chạy cả production

Có thể dùng staging hoặc performance environment có topology và cấu hình gần production. Điều quan trọng là ghi rõ dependency nào thật, dependency nào giả lập, giới hạn tài nguyên và sai khác môi trường.

### Kiểm thử toàn ứng dụng cần observability

Nếu chỉ nhìn tổng response time, khó biết thời gian nằm ở gateway, queue, application, database hay network. Cần tracing, service metrics, JFR, GC logs và resource metrics để phân rã.

## 5. Microbenchmark đo điều gì?

Một microbenchmark thường đo thời gian thực thi một operation qua nhiều invocation. Trong JVM, kết quả chịu ảnh hưởng bởi interpreter, JIT compilation, inlining, escape analysis, garbage collection, CPU cache và runtime profile.

### Latency và throughput của operation

- Average time/op: thời gian trung bình cho mỗi operation theo cách harness tính.
- Throughput: số operation hoàn tất mỗi đơn vị thời gian.
- Sample time: phân phối thời gian của từng invocation nếu benchmark mode hỗ trợ.
- Allocation/op: lượng allocation gắn với operation.
- CPU/op: CPU time phân bổ cho operation khi công cụ đo được.

Các metric không tương đương nhau. Throughput mode có thể cho thấy ops/s; average-time mode cho thời gian trung bình; sample-time mode cho phân phối sample. Chọn mode theo câu hỏi.

### Operation boundary

Xác định chính xác phần nào được tính vào timed method. Nếu benchmark đo cả object construction, file read hoặc network call trong khi production tái sử dụng object/connection, kết quả không còn là phép so sánh operation dự kiến.

### Setup và teardown

Setup có thể tạo dữ liệu hoặc trạng thái trước khi đo. Teardown có thể giải phóng resource sau measurement. Nếu production thực sự thực hiện setup trong mỗi request, hãy đo riêng hoặc tạo benchmark bao gồm chi phí đó.

## 6. JMH và vòng đời benchmark trong JVM

JMH là harness dành cho microbenchmark JVM. Nó xử lý nhiều vấn đề mà một vòng lặp System.nanoTime() tự viết thường bỏ qua: warm-up, measurement iteration, fork, state scope và cách tiêu thụ kết quả.

Một benchmark JMH thường có các phase:

1. **Setup:** chuẩn bị state và input.
2. **Warm-up:** chạy đủ để JVM thu thập profile và có thể JIT compile hot code.
3. **Measurement:** thu sample hoặc throughput theo cấu hình.
4. **Fork:** chạy benchmark trong JVM process mới để cô lập runtime state.
5. **Teardown:** dọn tài nguyên nếu cần.

### Warm-up không chỉ là chạy vài lần

JVM có thể chuyển method từ interpreter sang các tầng compiled code, inline method và tối ưu dựa trên profile. Benchmark bắt đầu đo quá sớm có thể trộn nhiều trạng thái execution khác nhau.

### Fork

Fork tạo process JVM mới cho lần chạy. Nó giảm ảnh hưởng từ profile/JIT/heap state của benchmark trước. Cần đủ fork để hiểu biến thiên giữa process, không chỉ lặp measurement iteration trong một JVM.

### State scope

JMH hỗ trợ state theo thread, benchmark hoặc group. Chọn scope phù hợp với object ownership và contention cần đo. Một state dùng chung có thể tạo synchronization/false sharing khác với mục tiêu ban đầu.

## 7. Ví dụ JMH đúng ranh giới

Ví dụ dưới đây đo một phép lookup trong map đã được chuẩn bị trước. Setup không nằm trong timed operation.

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class LookupBenchmark {
    private Map<Integer, String> values;
    private int key;

    @Setup(Level.Trial)
    public void setup() {
        values = new HashMap<>();
        for (int i = 0; i < 10_000; i++) {
            values.put(i, "value-" + i);
        }
        key = 4_321;
    }

    @Benchmark
    public String lookup() {
        return values.get(key);
    }
}
~~~

Ví dụ này trả về kết quả để JMH quan sát. Nếu benchmark chỉ gọi values.get(key) rồi bỏ kết quả, compiler có thể loại bỏ công việc nếu không có side effect quan sát được.

### Cần kiểm tra

- Dataset có đại diện cho kích thước và locality muốn đo không?
- Key cố định có tạo constant/branch profile quá đặc biệt không?
- Scope thread có phù hợp production không?
- Có đo cả map construction hay chỉ lookup?
- Kết quả có ổn định qua fork không?

Một benchmark có thể đúng kỹ thuật nhưng chỉ đại diện cho một key, một map size và một thread. Hãy ghi phạm vi đó.

## 8. Các lỗi phổ biến trong microbenchmark

### Dead-code elimination

Nếu kết quả không được sử dụng, JIT có thể loại bỏ computation không ảnh hưởng observable behavior. Dùng return value hoặc Blackhole để khiến kết quả được tiêu thụ.

### Constant folding

Nếu input là hằng số và biểu thức có thể tính trước, JIT có thể thay computation bằng kết quả đã biết. Dùng input/state thay đổi có kiểm soát, tránh để benchmark đo việc dùng một hằng số thay vì operation dự định.

### Loop distortion

Tự viết vòng lặp lớn trong một benchmark có thể làm thay đổi inlining, loop optimization và amortization. JMH đã quản lý invocation/iteration; đừng thêm loop chỉ để tăng thời gian chạy nếu không có lý do.

### Profile contamination

Chạy nhiều implementation trong cùng JVM hoặc cùng method call site có thể làm profile trở nên polymorphic, khiến JIT tối ưu khác so với từng implementation chạy riêng. Fork và benchmark tách biệt giúp giảm contamination.

### Setup nằm trong timed path

Nếu mỗi invocation tạo dataset lớn, benchmark đo cả setup. Điều đó có thể đúng nếu production cũng tạo dataset mỗi lần, nhưng sai nếu mục tiêu chỉ là lookup.

### Một lần chạy và một con số

JIT, CPU frequency, GC và OS scheduling tạo noise. Cần nhiều fork, lặp lại và báo cáo dispersion/uncertainty, không chỉ một average.

## 9. Dùng Blackhole và kiểm soát kết quả

Blackhole là cơ chế JMH để tiêu thụ kết quả mà không buộc benchmark phải thực hiện side effect giả.

~~~java
@Benchmark
public void parse(Blackhole blackhole) {
    Parsed value = parser.parse(input);
    blackhole.consume(value);
}
~~~

Nếu benchmark method trả về object hoặc primitive, JMH cũng có thể tiêu thụ return value. Dùng Blackhole khi cần tiêu thụ nhiều kết quả hoặc method trả void.

### Không thêm side effect làm méo benchmark

Ghi log, ghi file hoặc cập nhật shared counter trong mỗi invocation có thể trở thành bottleneck. Side effect chỉ nên xuất hiện nếu đó là chi phí thật cần đo.

### Kiểm tra kết quả đúng

Performance không có ý nghĩa nếu implementation trả output sai. Thực hiện correctness tests riêng với edge cases, Unicode, null/missing, overflow và input biên. Không để benchmark thay thế correctness validation.
## 10. Benchmark mode và cách đọc kết quả JMH

JMH có nhiều benchmark mode. Chọn mode theo loại câu hỏi, không chọn theo thói quen.

| Mode | Đầu ra chính | Dùng khi |
|---|---|---|
| Throughput | Operations per time unit | So sánh tốc độ xử lý liên tục |
| AverageTime | Average time per operation | Quan tâm chi phí trung bình mỗi operation |
| SampleTime | Phân phối sample time | Muốn xem variation/tail ở phạm vi microbenchmark |
| SingleShotTime | Thời gian một lần thực thi | Đo operation one-shot hoặc cold-ish path có kiểm soát |
| All | Nhiều mode | Khám phá, nhưng cần hiểu từng kết quả |

### Throughput không phải latency percentile

Throughput mode cho biết số operation trên đơn vị thời gian trong điều kiện benchmark. Nó không trực tiếp trả lời p99 của API toàn service.

SampleTime trong JMH cũng không tương đương latency histogram của production: invocation boundary, harness, concurrency và workload rất khác. Đừng dùng p99 của microbenchmark làm cam kết p99 của endpoint.

### Đơn vị và scale

Luôn đọc output cùng unit, benchmark mode, thread count, fork, warm-up và measurement settings. 100 ns/op và 100 ops/s không thể so trực tiếp nếu chưa biết mode và concurrency.

### Error margin

Output JMH thường thể hiện score và error estimate. Error estimate không thay thế phân tích đầy đủ về variance, outlier và môi trường. Lưu raw output để so nhiều run.

## 11. State, thread và contention trong microbenchmark

Microbenchmark mặc định dễ vô tình đo một state khác với production.

### Scope.Thread

Mỗi benchmark thread có state riêng. Phù hợp khi production mỗi worker sở hữu object riêng hoặc muốn đo operation không tranh chấp.

### Scope.Benchmark

Các thread chia sẻ một state. Phù hợp khi muốn đo cấu trúc dùng chung, nhưng cần hiểu synchronization, cache coherence và contention.

### Group benchmark

Có thể mô phỏng nhiều operation cùng truy cập state chung, ví dụ reader/writer. Cần xác định tỷ lệ operation và số thread cho từng group.

### False sharing

Các thread cập nhật field khác nhau nhưng nằm trên cùng cache line có thể gây cache-line bouncing. Nếu production có layout như vậy thì đây là chi phí thật; nếu benchmark vô tình tạo ra nó, kết quả có thể gây hiểu nhầm.

### Thread count

Một benchmark chạy một thread không chứng minh cấu trúc dữ liệu hoạt động tốt khi nhiều thread cùng truy cập. Ngược lại, benchmark nhiều thread trên một CPU quota thấp có thể đo scheduler/throttling hơn là thuật toán.

## 12. Component benchmark và integration performance test

Khi operation cần một số component thật, mở rộng phạm vi từng bước.

### Component benchmark

Ví dụ đo repository hoặc serializer cùng in-memory fixture. Nó giữ được phần lớn application code nhưng có thể bỏ qua network, database server hoặc broker.

Ghi rõ component nào thật, component nào fake, và chi phí setup/fixture có nằm trong timed path không.

### Integration performance test

Kết nối application với database, cache hoặc broker thật trong môi trường test. Điều này đưa vào protocol, serialization, connection pool, query plan và scheduling của dependency.

### Embedded dependency

Embedded database/broker dễ dựng và lặp lại, nhưng có thể khác cấu hình, disk, concurrency, network và storage engine của hệ thống production. Không mặc định embedded performance đại diện managed service.

### Mock và fake

Mock rất hữu ích để kiểm tra logic và tạo lỗi có kiểm soát. Nhưng mock thường trả kết quả nhanh, không có queue, disk, network, contention hoặc resource limits giống dependency thật. Dùng mock để cô lập application path, không dùng nó làm bằng chứng duy nhất về end-to-end capacity.

## 13. Thiết kế kiểm thử toàn ứng dụng

Service-level test cần đưa request qua entry point gần production nhất và đo cả kết quả lẫn tài nguyên.

### Các thành phần

- Load generator phát workload.
- Gateway/load balancer nếu nằm trong đường chạy.
- Service JVM trong container.
- Database/cache/broker/downstream.
- Metrics, logs và distributed tracing.
- Dataset và state management.
- Test controller điều khiển ramp, spike, soak và stop condition.

### Các metric cần thu

| Nhóm | Metric |
|---|---|
| User-facing | p50/p95/p99, error rate, timeout |
| Load | Offered/accepted/completed/successful rate |
| Queue | Queue depth, wait time, backlog |
| JVM | Heap/live set, allocation, GC pause/CPU |
| Native | RSS/PSS, direct buffer, NMT categories |
| CPU | Process/container CPU, throttling, CPU/request |
| Threads | Thread count, pool active/queue, lock wait |
| Dependency | Connection wait, query latency, broker lag |
| Lifecycle | Startup, readiness, warm-up, recovery |

### End-to-end tracing

Trace giúp phân rã thời gian theo service/span. Bảo đảm sampling policy giữ đủ request chậm hoặc có cơ chế tail-based sampling nếu phù hợp. Nếu chỉ sample ngẫu nhiên thấp, có thể bỏ lỡ hiếm nhưng quan trọng.

## 14. Workload và dữ liệu ở cấp service

Service test phải tái hiện request mix, payload, tenant/key distribution, cache state, concurrency và arrival pattern.

### Request mix

Một endpoint nhanh chiếm 90% traffic có thể che endpoint chậm nếu chỉ nhìn average. Báo cáo theo route/operation và theo toàn service.

### Payload distribution

Dùng kích thước và cấu trúc payload theo percentile. Include malformed/edge input nếu production phải xử lý; đo riêng error path nếu nó không nằm trong mục tiêu chính.

### Data scale và cardinality

Dataset nhỏ có thể vừa trong memory hoặc cache, làm giảm disk/network/database work. Giữ cardinality, index size, tenant mix và working set phù hợp câu hỏi.

### Cache state

Đo cold cache, warm cache và cache churn nếu cả ba xảy ra trong vòng đời dịch vụ. Ghi hit ratio, eviction và invalidation.

### Dependency behavior

Dependency nên có latency, throughput và error behavior gần môi trường đích. Nếu không thể dùng dependency thật, mô phỏng phân phối latency và lỗi, ghi rõ model và giới hạn.

## 15. Concurrency và load model trong end-to-end test

Một load test có thể dùng closed-loop user model hoặc open-loop arrival rate. Mỗi mô hình trả lời một câu hỏi khác nhau.

### Closed-loop user model

Một user gửi request tiếp theo sau khi nhận response, có thể có think time. Hữu ích khi mô phỏng số user đang hoạt động cố định.

### Open-loop arrival model

Generator lên lịch request theo arrival rate độc lập với response. Hữu ích khi traffic đến từ nguồn bên ngoài và không tự giảm chỉ vì service chậm.

### Coordinated omission

Closed-loop hoặc generator bị block có thể không ghi nhận request lẽ ra được gửi trong khoảng service đang chậm. Dùng tool hỗ trợ scheduled arrival/latency correction khi cần và báo cáo cách tính.

### Queueing

Khi arrival rate vượt service rate, queue tăng. Request giữ payload, context và buffer lâu hơn, làm memory tăng. Theo dõi queue depth và wait time cùng latency.

### Backpressure và overload

Test cần xác minh queue bound, rejection, timeout, retry budget và graceful degradation. Không chỉ đo throughput khi hệ thống còn đủ capacity.

## 16. Môi trường test và độ tương đồng với production

Môi trường test không cần giống production từng chi tiết, nhưng các khác biệt có thể ảnh hưởng kết quả phải được ghi nhận.

### Các yếu tố quan trọng

- JDK vendor/version/build và JVM flags.
- CPU model, quota, cpuset và throttling.
- Memory limit, cgroup version và swap policy.
- OS/kernel, container runtime và architecture.
- Replica count và network topology.
- Database instance class, storage và index.
- Cache size, broker partition và replication.
- Observability/profiling agent.
- Autoscaling, readiness và termination settings.

### Shared environment và noisy neighbor

Nếu nhiều test hoặc workload chạy cùng host, CPU, disk, network và cache có thể bị tranh chấp. Ghi resource utilization của host và generator; cô lập tài nguyên khi cần.

### Production-like không đồng nghĩa production data

Có thể dùng synthetic hoặc anonymized data nhưng cần giữ distribution, cardinality, skew, size và temporal patterns. Bảo vệ privacy và không đưa secrets vào artifact.

## 17. Startup, warm-up và steady-state ở hai cấp độ

Microbenchmark và service test đều cần phân biệt phase, nhưng trạng thái cần warm-up khác nhau.

| Phase | Microbenchmark | Service test |
|---|---|---|
| Startup | JVM fork, class loading | Process, framework, dependency readiness |
| Warm-up | JIT profile của operation | JIT, cache, connection pool, data path |
| Measurement | Invocation/iteration sample | Request mix và system metrics |
| Recovery | Thường ít liên quan | Queue drain, cache rebuild, restart |
| Soak | Benchmark process kéo dài | Leak/drift và resource exhaustion |

### Không bỏ qua cold-start objective

Nếu ứng dụng scale-to-zero, chạy ngắn hoặc xử lý job theo batch ngắn, startup/first-request latency có thể là mục tiêu chính. Không được loại warm-up khỏi kết luận nếu production thực sự phải chịu chi phí đó.

### Steady state cần nhiều metric

Service chỉ đạt steady state khi throughput, latency, queue, CPU, memory, cache và dependency không còn drift ngoài tolerance đã định. CPU ổn định nhưng queue tăng liên tục không phải steady state.

## 18. Profiling và diagnostics để nối hai cấp độ đo

Microbenchmark cho biết operation khác nhau ra sao. Profiling giúp xác định operation nào đáng quan tâm trong service.

### JFR

JFR có thể chỉ ra CPU hot methods, allocation, GC, lock contention, thread park và compilation. Chọn recording settings và duration theo câu hỏi.

### GC log

GC log giúp kiểm tra allocation rate, pause, collection cause, heap occupancy và GC CPU. Một method allocation cao trong microbenchmark chỉ quan trọng ở service nếu nó được gọi đủ thường xuyên hoặc tạo object lifetime đáng kể.

### Thread dump

Thread dump cho thấy thread đang chạy, chờ lock, park hoặc chờ I/O. Nhiều snapshot giúp phân biệt trạng thái kéo dài với một thời điểm ngẫu nhiên.

### Heap dump

Heap dump cho thấy object retention, dominator và GC roots. Dùng khi nghi ngờ live set hoặc memory leak; dump có thể lớn và chứa dữ liệu nhạy cảm.

### NMT và OS metrics

NMT theo dõi một phần native memory của HotSpot. Đối chiếu với RSS/PSS, smaps, cgroup memory và BufferPoolMXBean khi heap không giải thích được memory footprint.

### Chọn công cụ theo giả thuyết

Không tạo mọi dump cho mọi test. Một microbenchmark parser có thể chỉ cần JMH allocation profiler; một service RSS tăng cần JMX/NMT/OS metrics; một p99 spike cần tracing/JFR/GC/thread evidence.

## 19. Kết nối microbenchmark với service bottleneck

Để microbenchmark có giá trị, phải chứng minh operation được đo có liên quan tới bottleneck thực tế.

### Quy trình

1. Đo service và xác định request path chậm hoặc CPU-intensive.
2. Dùng trace/JFR/profiler tìm method hoặc operation chiếm đáng kể CPU/allocation.
3. Tạo microbenchmark mô phỏng input và state của operation đó.
4. So sánh implementation hoặc thuật toán.
5. Chạy correctness tests.
6. Tích hợp candidate vào service.
7. Chạy cùng workload end-to-end.
8. Kiểm tra lợi ích có xuất hiện ở SLO/CPU cost hay không.

### Amdahl’s Law

Nếu phần code được tối ưu chỉ chiếm tỷ lệ nhỏ của tổng thời gian, mức tăng tốc toàn ứng dụng bị giới hạn.

\[
Speedup = \frac{1}{(1-P)+P/S}
\]

Trong đó P là phần thời gian có thể tối ưu và S là mức tăng tốc của phần đó. Nếu chỉ 10% tổng thời gian nằm trong parser và parser nhanh gấp đôi, speedup tổng lý tưởng chỉ khoảng 1,053 lần, tức gần 5,3%.

Công thức giả định phần còn lại không thay đổi và không có bottleneck dịch chuyển; hệ thống thực tế có thể phức tạp hơn do queueing và contention.

## 20. Kiểm soát noise và tính lặp lại

Microbenchmark nhạy với JIT, GC, CPU frequency, thermal state, OS scheduling và background activity. Service test còn nhạy với dependency, network, autoscaling và dataset state.

### Quy tắc so sánh

- Dùng cùng artifact/dependency khi chỉ so một code path.
- Ghi JDK, flags, OS, CPU và container limits.
- Chạy đủ fork/repetition.
- Giữ dataset, seed và workload mix.
- Kiểm soát warm-up và cache state.
- Randomize hoặc xen kẽ thứ tự baseline/candidate khi có drift.
- Lưu raw output và logs.
- Không chỉ báo cáo best run.

### Noise và effect size

Một cải thiện nhỏ hơn biến thiên giữa các lần chạy không phải bằng chứng chắc chắn. Báo cáo median/mean phù hợp, dispersion, confidence interval nếu có phương pháp thống kê và số lần chạy.

### Không loại outlier tùy tiện

Outlier có thể là noise của môi trường, nhưng cũng có thể là GC pause, lock convoy hoặc dependency tail thật. Xác định nguyên nhân trước khi loại khỏi phân tích. Nếu metric mục tiêu là p99, những outlier đó chính là dữ liệu quan trọng.

## 21. Báo cáo kết quả micro và macro riêng biệt

Báo cáo nên giữ hai cấp độ riêng để người đọc không suy luận vượt phạm vi.

### Báo cáo microbenchmark

Ghi:

- Câu hỏi và operation boundary.
- JMH version, benchmark mode, state scope.
- Warm-up, measurement, fork và thread count.
- Input distribution và setup.
- JDK/flags/OS/CPU.
- Score, unit, error/dispersion và raw output.
- Correctness checks.
- Phạm vi áp dụng và giới hạn.

### Báo cáo service test

Ghi:

- Service artifact/image/JDK.
- Topology và dependency.
- Dataset/request mix/load model.
- Warm-up/steady-state gate.
- p50/p95/p99, throughput, error rate.
- CPU, memory, GC, queue, thread và dependency metrics.
- Measurement window và sample count.
- Environment differences.
- Rollback/guardrail status.

### Kết luận có giới hạn

Có thể kết luận “implementation B giảm average time của operation parse trong JMH với payload distribution X”. Chưa thể kết luận “API nhanh hơn 20%” nếu chưa đo API dưới workload đại diện.


## 22. Ví dụ: tối ưu parser từ microbenchmark đến service test

Giả sử một API nhận JSON request và gọi database. JFR cho thấy parser chiếm một phần CPU đáng kể trong application span.

### Giai đoạn 1: xác định operation

Chọn parse method và input payload đại diện. Tách setup payload khỏi timed section nếu production nhận payload đã có sẵn từ network layer.

### Giai đoạn 2: microbenchmark

Dùng JMH so sánh parser A và B với:

- Payload nhỏ/trung bình/lớn theo phân bố quan sát.
- Nested object, array và Unicode.
- Warm-up, measurement và fork nhất quán.
- Allocation profiler hoặc JMH GC profiler nếu phù hợp.
- Correctness test riêng để xác nhận output giống nhau.

Giả sử parser B giảm average time 18% và allocation/op 12% trong các payload đã thử.

### Giai đoạn 3: tích hợp và đo component

Chạy parser trong request handler hoặc component benchmark để xác minh object mapping, validation và serialization không tạo chi phí mới lớn hơn.

### Giai đoạn 4: end-to-end load test

Chạy cùng request mix, database dataset, concurrency và CPU/memory limit. Đo p50/p95/p99, successful throughput, CPU/request, GC và error rate.

Nếu p99 chỉ giảm 2%, đó có thể là kết quả hợp lý khi database/queue chiếm phần lớn request time. Nếu CPU/request giảm rõ nhưng latency không đổi, thay đổi vẫn có thể có giá trị cost nếu không vi phạm guardrail.

### Kết luận

Microbenchmark chứng minh parser B rẻ hơn trong phạm vi input đã thử. Service test mới cho biết lợi ích đó có đủ lớn để thay đổi SLO hoặc chi phí vận hành hay không.

## 23. Ví dụ: microbenchmark nhanh hơn nhưng service chậm hơn

Một nhóm thay HashMap bằng cấu trúc dữ liệu mới. JMH một thread cho thấy lookup nhanh hơn 25%.

Sau khi deploy canary, p99 tăng và CPU utilization cao hơn.

### Các giả thuyết

- Cấu trúc mới có contention khi nhiều thread cùng truy cập.
- Allocation hoặc resize behavior khác ở production cardinality.
- Cache locality của workload thật khác microbenchmark.
- Object footprint lớn hơn làm tăng GC hoặc cache misses.
- Request mix có write/update, trong khi benchmark chỉ đo read.
- JIT profile hoặc branch distribution khác.

### Cách điều tra

1. So sánh JMH single-thread và group/multi-thread benchmark.
2. Dùng dataset/cardinality gần production.
3. Dùng JFR để xem CPU, allocation và lock.
4. Dùng GC log để kiểm tra heap/collection behavior.
5. So sánh p99 theo endpoint và request mix.
6. Đối chiếu RSS/heap và CPU/request.
7. Rollback nếu guardrail canary bị vi phạm.

### Bài học

Microbenchmark đúng với một thread và một input vẫn có thể không đại diện cho service concurrency và data distribution.

## 24. Ví dụ: end-to-end test chỉ ra bottleneck nhưng không tìm ra method

Một service load test cho thấy throughput đi ngang ở 700 request/second và p99 tăng nhanh khi offered load vượt mức đó. CPU application chỉ 45%, nhưng database connection wait và queue depth tăng.

### Diễn giải

Service đang bị giới hạn bởi connection pool hoặc database capacity. Tăng JVM heap, đổi collector hoặc tối ưu parser có thể không tăng capacity.

### Cách đi tiếp

- Trace request để xác định thời gian chờ connection và query.
- Kiểm tra active/idle connection, pool wait và database saturation.
- Dùng JFR/thread dump để xác định thread đang park hoặc block.
- Kiểm tra query plan và index.
- Thử load profile với concurrency giới hạn và connection pool khác nhau trong budget database.
- Chạy lại end-to-end test để xác nhận capacity.

### Vai trò microbenchmark

Sau khi tracing chỉ ra một query mapping hoặc serialization method tiêu thụ CPU đáng kể, microbenchmark có thể kiểm tra implementation. Nhưng service capacity vẫn phải được xác minh ở cấp integration/load.

## 25. Ma trận chọn cấp độ kiểm thử

| Câu hỏi | Cấp độ phù hợp | Bằng chứng cần có |
|---|---|---|
| Thuật toán A hay B ít CPU hơn? | Microbenchmark | JMH score, allocation, correctness |
| Serializer có tạo quá nhiều object? | Micro/component benchmark | Allocation/op, CPU/op |
| Repository gọi database tốn bao lâu? | Integration test | Query timing, pool wait, DB metrics |
| API đạt p99 ở peak không? | Service load test | Histogram, throughput, error, queue |
| Workflow xuyên nhiều service có đạt deadline? | End-to-end test | Distributed trace và business completion |
| Candidate có cải thiện traffic thật? | Canary/production telemetry | SLO, resource metrics, controlled rollout |
| Vì sao request bị chậm? | Profiling/tracing/diagnostics | JFR, trace, thread dump, GC log |

### Chọn cấp độ nhỏ nhất đủ trả lời câu hỏi

Nếu chỉ cần so sánh một thuật toán, không cần dựng cả hệ thống. Nếu cần đánh giá p99 của API, không thể dừng ở JMH. Bắt đầu với phạm vi nhỏ nhất có thể kiểm tra giả thuyết, sau đó mở rộng để xác minh tác động.

## 26. Quy trình kết hợp microbenchmark và end-to-end test

1. **Xác định mục tiêu dịch vụ:** SLO, throughput, CPU cost, memory và error guardrail.
2. **Đo baseline toàn service:** load test/tracing/metrics để tìm bottleneck.
3. **Chọn operation có ảnh hưởng:** dựa trên CPU profile, allocation hoặc trace.
4. **Thiết kế microbenchmark:** input, state, operation boundary và JMH configuration.
5. **Kiểm tra correctness:** xác nhận candidate cho cùng kết quả.
6. **Đo micro:** nhiều fork, warm-up, measurement và phân tích noise.
7. **Tích hợp candidate:** chạy unit/component/integration tests.
8. **Đo lại toàn service:** cùng workload và môi trường, so p99/throughput/CPU/memory.
9. **Triangulate evidence:** JFR, GC, thread, heap/NMT và dependency metrics.
10. **Rollout có kiểm soát:** canary, guardrail và rollback criteria.
11. **Ghi kết luận:** tách rõ kết quả micro và kết quả service-level.

## 27. Các anti-pattern khi so sánh micro và macro

| Anti-pattern | Vì sao sai | Cách sửa |
|---|---|---|
| Dùng JMH để tuyên bố API nhanh hơn | Không đo queue/network/dependency | Chạy service-level test |
| Dùng load test để kết luận method nào chậm | Nhiều component cùng tác động | Profile rồi microbenchmark operation |
| Benchmark một input cố định | JIT/cache tối ưu cho trường hợp hẹp | Dùng input distribution đại diện |
| Không warm-up hoặc fork | Trộn JIT/runtime state | Dùng JMH lifecycle |
| Tự viết vòng lặp nanoTime | Dễ dead-code/loop distortion | Dùng JMH |
| Bỏ kết quả benchmark | JIT có thể loại bỏ computation | Return value/Blackhole |
| Chỉ benchmark một thread | Bỏ contention/concurrency | Group/multi-thread và service test |
| Mock mọi dependency rồi kết luận capacity | Bỏ network/DB/pool behavior | Integration/load test với dependency phù hợp |
| Chỉ xem average | Che tail latency | Percentile/histogram |
| Không ghi workload/data state | Không thể tái lập | Test manifest và dataset version |
| Tối ưu method không phải bottleneck | Lợi ích toàn service rất nhỏ | Dựa trên profile/trace |
| Loại outlier tùy tiện | Có thể bỏ GC/lock/dependency tail thật | Điều tra nguyên nhân |
| Thay nhiều yếu tố cùng lúc | Không biết thay đổi nào gây kết quả | Controlled experiment |

## 28. Checklist thực hành

### Trước microbenchmark

- [ ] Câu hỏi đủ hẹp và operation boundary rõ.
- [ ] Operation có liên quan tới bottleneck đã quan sát.
- [ ] Input distribution và state được mô tả.
- [ ] Setup/teardown tách đúng khỏi timed section.
- [ ] JMH mode, state scope, thread, warm-up, measurement và fork được chọn.
- [ ] Kết quả được tiêu thụ bằng return value hoặc Blackhole.
- [ ] Correctness được kiểm tra riêng.

### Trước service/end-to-end test

- [ ] Request mix, payload, dataset và cache state đại diện.
- [ ] Dependency thật/fake được ghi rõ.
- [ ] CPU/memory/container limits được xác minh.
- [ ] Load model, concurrency, arrival rate và burst được chọn.
- [ ] Load generator đủ capacity.
- [ ] Observability có latency, throughput, error, queue, CPU và memory.
- [ ] Warm-up/steady-state gate được định nghĩa.
- [ ] Canary/rollback guardrail có sẵn nếu thử trên production.

### Khi phân tích

- [ ] Micro result và service result được báo cáo riêng.
- [ ] p50/p95/p99 và sample count được xem.
- [ ] CPU/request và memory peak được đối chiếu.
- [ ] JFR/GC/thread/heap/NMT được dùng theo giả thuyết.
- [ ] Noise và nhiều lần chạy được xem xét.
- [ ] Kết luận không vượt quá phạm vi workload đã thử.

## 29. Bài tập tự kiểm tra

### Bài 1: Chọn đúng cấp độ đo

Bạn muốn biết hai implementation của hàm encode có khác nhau về CPU time và allocation không.

**Câu hỏi:** Chọn loại benchmark, công cụ và metric nào? Cần kiểm soát input gì?

**Gợi ý:** JMH, mode phù hợp, payload distribution, warm-up/fork và allocation/op.

### Bài 2: JMH tốt nhưng p99 API không đổi

JMH cho thấy parser nhanh hơn 30%, nhưng p99 API gần như không thay đổi.

**Câu hỏi:** Điều đó có chứng minh benchmark sai không? Hãy phân tích tỷ lệ thời gian parser trong toàn request.

**Gợi ý:** Amdahl’s Law, database/network/queue và CPU cost/request.

### Bài 3: Microbenchmark một thread tốt, production regression

Candidate nhanh hơn 20% ở một thread nhưng p99 tăng khi canary chạy.

**Câu hỏi:** Các khác biệt về state, contention, allocation và data distribution nào cần kiểm tra?

**Gợi ý:** Multi-thread/group benchmark, JFR lock/CPU, GC và request mix.

### Bài 4: Load test với mock database

Service đạt 2.000 request/second trong test dùng mock database, production chỉ đạt 500.

**Câu hỏi:** Những chi phí nào mock đã bỏ qua? Cần test integration nào tiếp theo?

**Gợi ý:** Network, query, connection pool, disk, transaction và database capacity.

### Bài 5: Kết quả JMH dao động

Ba fork cho kết quả lần lượt 80, 82 và 120 ns/op.

**Câu hỏi:** Có nên lấy 80 ns/op làm kết luận? Hãy tìm nguyên nhân và thiết kế phép đo tiếp.

**Gợi ý:** Outlier, GC, CPU frequency, background activity, profile và dispersion.

### Bài 6: Service throughput tăng nhưng p99 xấu

Candidate tăng successful throughput 8% nhưng p99 tăng 40% và memory peak sát limit.

**Câu hỏi:** Có thể giữ candidate không? Guardrail và evidence nào cần xem?

**Gợi ý:** SLO, tail distribution, queue, GC, native memory và container budget.

### Bài 7: Lập kế hoạch từ bottleneck đến microbenchmark

JFR cho thấy một transform method chiếm 25% CPU của request path. Hãy thiết kế microbenchmark và service validation.

**Câu hỏi:** Input, state, JMH setup, correctness, load profile, metric và rollback criteria là gì?

**Gợi ý:** Bắt đầu từ evidence, cô lập method, rồi xác nhận ở integration/load test.

## 30. Ghi nhớ khi phân biệt đo vi mô và kiểm thử toàn ứng dụng

Microbenchmark trả lời operation nhỏ có chi phí bao nhiêu trong điều kiện được kiểm soát. End-to-end test trả lời toàn service hoặc workflow hoạt động thế nào dưới workload và dependency thực tế. Component và integration test nối hai cấp độ đó.

Hãy dùng JMH để kiểm tra giả thuyết hẹp về method, thuật toán, allocation hoặc cấu trúc dữ liệu. Dùng tracing, JFR và profiling để chứng minh operation đó có liên quan tới bottleneck. Sau khi thay đổi, dùng integration/load/end-to-end test để xác minh p99, successful throughput, CPU, memory, GC và reliability có cải thiện trong điều kiện đại diện hay không.

Không suy ra hiệu năng toàn ứng dụng từ một con số microbenchmark; cũng không mong một load test tự chỉ ra method cần tối ưu. Kết quả đáng tin cậy đến từ việc chọn đúng ranh giới đo, kiểm soát workload, hiểu trạng thái JVM và kết nối bằng chứng giữa các cấp độ.
