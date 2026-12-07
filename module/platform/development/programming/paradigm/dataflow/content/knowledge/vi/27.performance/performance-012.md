# Dùng JMH cho phép tính cục bộ và phép thử tải cho toàn pipeline

## 1. Hai cấp độ đo hiệu năng

Khi tối ưu một dataflow system, cần trả lời hai câu hỏi khác nhau:

- Một phép toán, operator hoặc đoạn code trong JVM tốn bao nhiêu thời gian và tài nguyên?
- Toàn pipeline xử lý được bao nhiêu dữ liệu mỗi giây, với latency, error rate và resource usage nào khi có tải thực?

**JMH (Java Microbenchmark Harness)** dùng để đo các phép tính cục bộ trong JVM một cách có kiểm soát. JMH quản lý warmup, measurement iteration, fork, thread và cách tổng hợp kết quả để giảm các sai lệch thường gặp khi tự viết vòng lặp đo thời gian.

**Load test** tạo tải lên toàn pipeline từ source tới sink để đo throughput, end-to-end latency, queue/lag, backpressure, lỗi và mức sử dụng tài nguyên. Nó kiểm tra cả operator, scheduler, channel, serialization, partitioning, state backend, checkpoint, network và dependency bên ngoài.

JMH không thay thế load test; load test cũng không thay thế microbenchmark. JMH giúp xác định một operator có đắt không. Load test cho biết chi phí đó có thực sự giới hạn pipeline trong cấu hình triển khai hay không.

```mermaid
flowchart TD
    Q["Performance question"] --> M{"Scope?"}
    M -->|Local JVM operation| J["JMH microbenchmark"]
    M -->|End-to-end pipeline| L["Load test"]
    J --> R["Per-operation cost, allocation, GC"]
    L --> S["Throughput, p95/p99, lag, errors, resources"]
    R --> D["Locate expensive operator"]
    S --> D
    D --> O["Optimize and rerun both levels"]
```

Bài học thuộc chương **Hiệu năng** của module **DATAFLOW_PROGRAMMING**. Module học mô hình lập trình dataflow, nơi quan hệ phụ thuộc được biểu diễn bằng đồ thị; đồng thời học thiết kế pipeline, ghép luồng, lập lịch, backpressure, xử lý phân tán và hiện thực bằng CompletableFuture hoặc Reactive Streams. Bài này hướng dẫn dùng JMH cho phần việc cục bộ và thiết kế load test để đánh giá toàn graph trong điều kiện gần production.

Sau bài học, bạn có thể:

- Chọn đúng phạm vi cho JMH và load test.
- Viết JMH benchmark có state, parameter, setup, warmup, measurement và fork.
- Tránh dead-code elimination, constant folding và benchmark harness overhead.
- Đo throughput, average time, sample time, allocation và GC.
- Thiết kế open-loop và closed-loop load model.
- Đo offered/accepted/completed rate, p50/p95/p99 và coordinated omission.
- Tìm saturation point, bottleneck, backpressure và partition skew.
- Tạo workload đại diện, kiểm soát concurrency và giới hạn in-flight request.
- Xây quy trình benchmark có thể lặp lại và so sánh trước/sau tối ưu.

## 2. Chọn đúng công cụ theo câu hỏi

| Câu hỏi | Công cụ/phương pháp phù hợp | Phạm vi kết luận |
|---|---|---|
| Hàm transform một record tốn bao nhiêu? | JMH | Chi phí hàm trong JVM |
| Parser nào nhanh hơn trên payload đại diện? | JMH | So sánh parser trong điều kiện benchmark |
| Serializer tạo bao nhiêu allocation? | JMH + GC profiler | Allocation/GC của đoạn code |
| Batch size ảnh hưởng operator thế nào? | JMH cho operator; load test cho pipeline | Chi phí cục bộ và tác động tích hợp |
| Pipeline xử lý tối đa bao nhiêu event/s? | End-to-end load test | Năng lực hệ thống trong môi trường thử |
| p99 tăng ở tải nào? | Open-loop load test + histogram | Tail latency theo offered load |
| Backpressure lan truyền ra sao? | Load test + runtime metrics | Hành vi graph và queue |
| Checkpoint ảnh hưởng throughput thế nào? | Load test có checkpoint và restore test | Chi phí vận hành tích hợp |

### 2.1. Đo đúng ranh giới

Một JMH benchmark gọi trực tiếp `operator.transform(event)` không đo broker, network, queue, scheduler hoặc sink. Một load test chỉ đo HTTP endpoint có thể không đo thời gian event được xử lý và commit trong pipeline nếu response trả về trước khi sink hoàn tất.

Hãy xác định rõ điểm bắt đầu và điểm kết thúc:

- **Operator latency:** từ lúc operator nhận input tới khi tạo output.
- **Queue wait:** từ lúc record được enqueue tới lúc consumer bắt đầu xử lý.
- **Sink commit latency:** từ lúc sink bắt đầu ghi tới khi commit/ack.
- **End-to-end latency:** từ lúc source chấp nhận event tới lúc kết quả được xác nhận ở sink.

### 2.2. Không dùng JMH để giả lập cả cluster

JMH chạy benchmark trong JVM và phù hợp với workload cục bộ. Nó không tự tạo broker cluster, network topology, partition rebalance hay nhiều process như production. Dùng JMH để đo primitive operation; dùng load harness hoặc công cụ tải tích hợp để kiểm tra toàn hệ thống.

## 3. JMH hoạt động như thế nào?

JMH cung cấp harness để chạy benchmark theo các iteration:

- **Trial:** một lần chạy benchmark với state/parameter đã khởi tạo.
- **Warmup:** các vòng chạy để JVM JIT compile và ổn định code path.
- **Measurement:** các vòng được dùng để tính kết quả.
- **Fork:** JVM process mới để giảm ảnh hưởng từ profile/JIT state của lần chạy trước.
- **Thread:** số benchmark thread chạy đồng thời.

JMH kiểm soát vòng đời và đo lường thay cho việc tự viết một vòng lặp rồi lấy thời gian. Kết quả vẫn phụ thuộc hardware, JVM, GC, OS scheduling và workload được chọn.

### 3.1. Warmup

Lần gọi đầu có thể chạy interpreter hoặc code chưa được tối ưu. Warmup cho JIT thời gian biên dịch và tối ưu các đường chạy nóng. Warmup quá ngắn có thể đo lẫn compilation; warmup quá dài làm benchmark tốn thời gian mà không nhất thiết tăng độ tin cậy.

### 3.2. Measurement

Measurement cần đủ dài và đủ iteration để kết quả không phụ thuộc một khoảng ngắn bất thường. Theo dõi độ phân tán giữa iteration và fork; nếu kết quả dao động lớn, tìm nguyên nhân thay vì chỉ tăng số lần chạy.

### 3.3. Fork

Fork tạo JVM process mới. Điều này giúp giảm ảnh hưởng của benchmark trước tới profile/JIT và tránh một số hiện tượng state bị dùng chung giữa các phép đo. Một fork không đủ để đánh giá độ ổn định; thường cần nhiều fork.

### 3.4. Benchmark mode

| Mode | Kết quả | Dùng khi |
|---|---|---|
| `Throughput` | Operations/second | Muốn biết tốc độ xử lý |
| `AverageTime` | Thời gian trung bình mỗi operation | So sánh chi phí một operation |
| `SampleTime` | Phân bố mẫu thời gian operation | Quan sát phân bố trong microbenchmark |
| `SingleShotTime` | Thời gian một lần chạy | Đo thao tác một lần hoặc cold path có chủ đích |

`SampleTime` trong JMH không thay thế p99 end-to-end của pipeline. Nó chỉ mô tả operation được benchmark trong điều kiện harness; queue, network, scheduler và external dependency không tự xuất hiện trong kết quả.

## 4. Những lỗi benchmark JVM thường gặp

Một microbenchmark tự viết có thể cho kết quả rất đẹp nhưng không phản ánh code thật vì JVM tối ưu biểu thức hoặc loại bỏ công việc không tạo ra kết quả quan sát được.

### 4.1. Dead-code elimination

Nếu kết quả tính toán không được sử dụng, JIT có thể loại bỏ phép tính. Benchmark cần trả về kết quả hoặc đưa kết quả vào `Blackhole`.

### 4.2. Constant folding

Nếu input và biểu thức đều là hằng số có thể biết trước, JIT có thể tính kết quả một lần hoặc tối ưu toàn bộ biểu thức. Dùng input từ `@State`/`@Param` và dữ liệu đại diện thay vì chỉ benchmark một literal.

### 4.3. Loop hoisting và unrolling

JIT có thể chuyển phép tính invariant ra ngoài loop hoặc unroll loop. Một vòng lặp tự viết quanh operation có thể đo hiệu ứng tối ưu của loop nhiều hơn operation cần đo. Để JMH quản lý invocation và tránh nhân số lần gọi bằng loop thủ công.

### 4.4. Benchmark quá nhỏ

Nếu operation chỉ vài nanosecond, timer/harness, method dispatch và nhiễu hệ thống có thể chiếm tỷ trọng lớn. Đo operation ở cấp phù hợp, xem throughput và nhiều fork, tránh kết luận quá chính xác từ một con số rất nhỏ.

### 4.5. Dữ liệu không đại diện

Một payload rỗng, một key duy nhất hoặc một chuỗi luôn nằm trong cache có thể làm parser/lookup nhanh hơn nhiều so với production. Chọn phân bố kích thước, key, schema và cache hit/miss gần thực tế.

### 4.6. Không kiểm soát allocation

Hai implementation có thời gian gần nhau nhưng một bên cấp phát object nhiều hơn, làm GC và tail latency tăng khi pipeline chịu tải. Dùng profiler để đo allocation rate và GC, không chỉ nhìn ns/op.

## 5. Các annotation JMH cần biết

| Annotation | Vai trò |
|---|---|
| `@Benchmark` | Đánh dấu method được đo |
| `@State` | Khai báo state và phạm vi chia sẻ |
| `@Param` | Chạy benchmark với nhiều giá trị tham số |
| `@Setup` | Chuẩn bị dữ liệu/tài nguyên |
| `@TearDown` | Dọn dẹp tài nguyên |
| `@BenchmarkMode` | Chọn throughput/latency mode |
| `@OutputTimeUnit` | Đơn vị thời gian báo cáo |
| `@Warmup` | Cấu hình warmup iterations |
| `@Measurement` | Cấu hình measurement iterations |
| `@Fork` | Số JVM fork |
| `@Threads` | Số benchmark thread |
| `@OperationsPerInvocation` | Khai báo một invocation đại diện cho nhiều operation |

### 5.1. State scope

- `Scope.Thread`: mỗi benchmark thread có state riêng.
- `Scope.Benchmark`: các thread chia sẻ một state instance.
- `Scope.Group`: state được chia sẻ trong một benchmark group.

Chọn scope theo semantics của code. Nếu production có contention trên shared map/queue mà benchmark dùng `Scope.Thread`, kết quả sẽ không phản ánh contention đó.

### 5.2. Setup level

`Level.Trial` chạy một lần cho trial; `Level.Iteration` chạy trước mỗi iteration; `Level.Invocation` chạy trước mỗi invocation. Setup càng gần invocation càng dễ làm chi phí chuẩn bị lọt vào kết quả. Chỉ dùng invocation setup khi semantics thực sự cần reset mỗi operation và hiểu rõ overhead của nó.

### 5.3. Blackhole

`Blackhole` cho phép tiêu thụ kết quả mà không biến phép tính thành công việc có thể bị loại bỏ. Nếu benchmark method trả về kết quả, JMH cũng tiêu thụ return value; dùng Blackhole khi cần tiêu thụ nhiều intermediate result.

## 6. Ví dụ JMH: benchmark một operator

Ví dụ sau đo transform một batch event. `@Param` thay đổi batch size; dữ liệu được tạo ở trial setup để không tính thời gian tạo fixture vào operation chính.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(org.openjdk.jmh.annotations.Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class OperatorBenchmark {
    @Param({"128", "1024", "4096"})
    public int batchSize;

    private List<Event> input;
    private LocalOperator operator;

    @Setup(Level.Trial)
    public void setup() {
        input = new ArrayList<>(batchSize);
        for (int i = 0; i < batchSize; i++) {
            input.add(new Event(i, i * 17L, "type-" + (i % 4)));
        }
        operator = new LocalOperator();
    }

    @Benchmark
    public Result transformBatch() {
        return operator.transform(input);
    }

    @Benchmark
    public void transformEach(
            org.openjdk.jmh.infra.Blackhole blackhole) {
        for (Event event : input) {
            blackhole.consume(operator.transformOne(event));
        }
    }
}
```

`Event`, `LocalOperator` và `Result` là kiểu của ứng dụng. Ví dụ so sánh transform theo batch với từng event. `transformEach` cố ý tiêu thụ từng kết quả; `transformBatch` trả kết quả để JMH tiêu thụ. Hãy bảo đảm hai method thực hiện cùng semantics trước khi so sánh.

### 6.1. Không tạo fixture trong benchmark method nếu không đo việc đó

Nếu mục tiêu là đo transform, hãy tạo batch ở `@Setup(Level.Trial)`. Nếu mục tiêu là đo end-to-end chi phí parse + transform + allocation, hãy tạo benchmark riêng có chủ đích. Đừng vô tình trộn thời gian setup vào operation.

### 6.2. Benchmark state chia sẻ

Nếu operator dùng cache hoặc state chung, có thể cần `Scope.Benchmark` và nhiều thread để đo contention. Nhưng khi state mutation làm kết quả phụ thuộc thứ tự, cần reset hoặc thiết kế input/operation để mỗi invocation vẫn hợp lệ.

## 7. Ví dụ JMH: serializer và allocation

Benchmark serializer nên dùng payload đại diện, kiểm tra cả byte output và allocation.

```java
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class SerializerBenchmark {
    @Param({"SMALL", "MEDIUM", "LARGE"})
    public String payloadClass;

    private Event event;
    private EventSerializer serializer;

    @Setup(Level.Trial)
    public void setup() {
        event = Fixtures.eventFor(payloadClass);
        serializer = new EventSerializer();
    }

    @Benchmark
    public byte[] serialize() {
        return serializer.serialize(event);
    }
}
```

Nếu serializer tái sử dụng buffer nội bộ hoặc giữ mutable state, benchmark cần mô phỏng đúng lifecycle và thread-safety contract. Không dùng cùng một serializer mutable giữa nhiều thread trừ khi production cũng chia sẻ nó như vậy.

### 7.1. GC profiler

JMH có profiler tích hợp để đo allocation/GC trên mỗi operation:

```bash
java -jar target/benchmarks.jar SerializerBenchmark -prof gc
```

Kết quả profiler có thể cho biết bytes/op, allocation rate và GC activity tùy JVM/profiler. So sánh các implementation trên cùng JVM, heap, GC và payload.

### 7.2. Blackhole và return value

Không cần vừa trả về kết quả vừa tiêu thụ cùng một kết quả nếu không có lý do. Chọn một cách rõ ràng. Benchmark nhiều kết quả trung gian thì dùng Blackhole; benchmark một giá trị cuối có thể return.

## 8. Benchmark mode, tham số và độ tin cậy

### 8.1. Throughput

Throughput mode báo operations/second. Với batch operation, một operation có thể là một batch; phải ghi rõ batch size để diễn giải số liệu. Không so sánh ops/s giữa batch size khác nhau mà quên quy đổi sang records/s.

### 8.2. AverageTime

AverageTime hữu ích để so sánh chi phí trung bình của một invocation. Average không cho biết tail latency của hệ thống phân tán và không bao gồm queueing ngoài benchmark scope.

### 8.3. SampleTime

SampleTime lấy mẫu thời gian invocation để quan sát phân bố. Sampling và harness vẫn có overhead; kết quả không tương đương histogram end-to-end của production.

### 8.4. Parameter sweep

Dùng `@Param` để thử batch size, payload class, compression level hoặc key distribution. Chỉ thay đổi một yếu tố tại một lần so sánh nếu muốn xác định nguyên nhân.

### 8.5. Fork và confidence

Chạy nhiều fork, xem kết quả từng fork và độ phân tán. Nếu một fork lệch mạnh, kiểm tra CPU throttling, background process, thermal state, GC hoặc JIT profile. Đừng chỉ báo một con số trung bình không có độ biến thiên.

### 8.6. Benchmark method trả CompletableFuture

Nếu benchmark method chỉ gọi API và trả về một `CompletableFuture`, JMH thường đo thời gian tạo/nhận future rồi kết thúc invocation; nó không tự chờ phần computation bất đồng bộ hoàn tất. Nếu gọi `join()` bên trong benchmark, phép đo bao gồm thời gian chờ completion nhưng có thể biến benchmark thành kiểu chờ tuần tự, không còn mô phỏng concurrency của pipeline.

Hãy chọn rõ câu hỏi:

- Chi phí tạo future/compose stage: benchmark method trả future và ghi rõ đây là submission/setup cost.
- Thời gian hoàn tất một operation đơn lẻ: chờ future hoàn tất, nhưng mô tả rõ concurrency và executor.
- Throughput khi nhiều future cùng in-flight, queueing và backpressure: dùng load test hoặc harness bất đồng bộ chuyên dụng với giới hạn concurrency.

Không gọi thời gian trả future là operator completion latency.

## 9. Chạy JMH và lưu kết quả

Với project Maven đã cấu hình JMH dependency và shade plugin để tạo executable benchmark jar, có thể chạy:

```bash
mvn clean verify
java -jar target/benchmarks.jar '.*OperatorBenchmark.*' -f 3 -wi 5 -i 8 -t 4 -prof gc -rf json -rff operator-results.json
```

Ý nghĩa các tùy chọn:

- `-f 3`: ba fork JVM;
- `-wi 5`: năm warmup iteration;
- `-i 8`: tám measurement iteration;
- `-t 4`: bốn benchmark thread;
- `-prof gc`: thu thập thông tin allocation/GC;
- `-rf json -rff ...`: lưu kết quả JSON để so sánh.

Các thông số trên là điểm khởi đầu, không phải cấu hình tối ưu cho mọi benchmark. Với benchmark CPU-bound, thử số thread phù hợp với core được cấp. Với shared state, đo cả một thread và nhiều thread.

### 9.1. Ghi metadata

Mỗi lần chạy nên lưu:

- Git commit và benchmark version;
- Java vendor/version, JVM flags và GC;
- CPU model, core/quota, memory;
- OS, container limit và CPU throttling;
- benchmark parameters, fork, warmup, measurement và thread count;
- payload fixture/version;
- kết quả thô và profiler output.

### 9.2. So sánh trên cùng môi trường

Không so kết quả của hai commit nếu một lần chạy trên laptop idle và lần khác trong container bị CPU quota hoặc background load. Giữ môi trường ổn định và chạy nhiều lần khi thay đổi nhỏ gần mức nhiễu.

### 9.3. Benchmark không phải test correctness

Benchmark cần xác nhận output đúng ở ngoài hoặc trong setup/test fixture. Nếu implementation nhanh vì bỏ qua validation, mất record hoặc thay đổi semantics, đó không phải tối ưu hợp lệ.

## 10. Thiết kế workload cho toàn pipeline

Load test phải đại diện cho dữ liệu và cách hệ thống được sử dụng:

- event size và schema distribution;
- key cardinality và hot-key ratio;
- số partition và phân bố input;
- batch size và flush interval;
- fan-out/fan-in topology;
- state size, TTL, window và timer;
- serialization/compression;
- checkpoint interval và backend;
- dependency latency/error/rate limit;
- sink commit behavior.

### 10.1. Open-loop load

Open-loop generator phát request/event theo tốc độ mục tiêu độc lập với thời gian phản hồi. Ví dụ: gửi 5.000 event/s dù pipeline đang mất 100 ms hay 2 giây để xử lý.

Ưu điểm là nhìn thấy hệ thống phản ứng ra sao khi offered load tăng. Nó phù hợp để tìm saturation point và tail latency. Generator phải đo được lịch phát thực tế; nếu generator tự chậm, offered rate thấp hơn mục tiêu sẽ làm kết quả sai.

### 10.2. Closed-loop load

Closed-loop client gửi request tiếp theo sau khi request trước hoàn tất hoặc có slot concurrency. Khi hệ thống chậm, tốc độ phát tự giảm. Cách này mô phỏng client bị giới hạn bởi response time nhưng có thể che giấu saturation vì offered load giảm cùng lúc latency tăng.

### 10.3. Chọn load model theo thực tế

| Workload thực tế | Load model nên cân nhắc |
|---|---|
| Event source phát đều theo rate | Open-loop |
| API client chờ response rồi gửi tiếp | Closed-loop |
| Nhiều client có giới hạn in-flight | Closed-loop với concurrency cố định |
| Broker tiếp tục nhận event trong khi consumer chậm | Open-loop producer + đo lag |
| Traffic có burst và khoảng nghỉ | Arrival-rate profile có burst |

Có thể chạy cả hai để hiểu tác động của arrival pattern và concurrency.

### 10.4. Chọn load generator

- Với pipeline nhận HTTP request, có thể dùng công cụ HTTP load test như k6, Gatling hoặc JMeter; cần xác minh response chỉ được tính completed khi đúng ranh giới nghiệp vụ.
- Với pipeline nhận event từ broker, dùng producer harness hoặc load generator nói cùng protocol với source, ghi offered rate, broker acknowledgement, consumer lag và sink completion.
- Với pipeline chạy nhiều worker, giữ topology và partition count gần production; một test gọi thẳng operator trong process không đại diện network shuffle hoặc remote state.

Load tool cần đủ năng lực CPU/network để phát tải mục tiêu. Có thể dùng nhiều generator node, nhưng phải tổng hợp offered rate, schedule delay và kết quả latency từ tất cả node.

## 11. Coordinated omission và cách đo latency

Một load generator closed-loop có thể không ghi nhận những khoảng thời gian đáng lẽ phải phát request nhưng không phát được vì đang chờ request trước. Hiện tượng này gọi là **coordinated omission**.

Ví dụ generator muốn gửi một event mỗi 10 ms. Một request mất 2 giây; nếu generator chỉ gửi request tiếp theo sau khi request đó xong, khoảng 2 giây không có mẫu latency mới. Histogram chỉ chứa các request thực sự được gửi có thể đánh giá thấp tail latency mà hệ thống sẽ gặp dưới arrival rate cố định.

### 11.1. Open-loop và scheduled time

Với open-loop, ghi cả thời điểm dự kiến phát và thời điểm thực sự phát. Độ trễ của generator cho biết load tool có theo kịp arrival schedule không. Nếu generator lag, kết quả không đại diện offered load yêu cầu.

### 11.2. Corrected histogram

Một số histogram/load tool hỗ trợ correction cho coordinated omission khi biết expected interval. Cần ghi rõ histogram có correction hay không; không cộng số liệu corrected và uncorrected như cùng một loại.

### 11.3. Đo end-to-end

Ghi timestamp ở ranh giới source accepted và xác nhận ở sink commit/ack. Nếu cùng process, dùng `System.nanoTime()` cho elapsed time. Không trừ hai giá trị `nanoTime()` từ hai máy khác nhau vì clock này chỉ có ý nghĩa trong cùng JVM/host. Với distributed trace, dùng span duration và clock synchronization theo tracing system.

### 11.4. Percentile

Theo dõi p50, p90, p95, p99 và có thể p99.9 khi sample volume đủ lớn. Không lấy trung bình p99 của nhiều instance để tạo p99 toàn hệ thống; cần histogram merge hoặc raw sample phù hợp.

## 12. Throughput, latency và Little's Law

Ba nhóm số liệu phải được đọc cùng nhau:

- **Offered rate:** generator muốn gửi bao nhiêu event/s.
- **Accepted rate:** source/pipeline chấp nhận bao nhiêu event/s.
- **Completed/committed rate:** sink xác nhận bao nhiêu event/s.

Nếu offered rate cao hơn completed rate kéo dài, backlog sẽ tăng. Nếu accepted rate thấp hơn offered rate, source hoặc admission control có thể đang từ chối/pause.

Little's Law:

\[
L=\lambda W
\]

Trong đó L là số công việc trung bình đang in-flight, λ là throughput trung bình và W là thời gian lưu trú trung bình, với điều kiện đo cùng một ranh giới và hệ thống ổn định.

Ví dụ: pipeline hoàn tất 2.000 event/s và trung bình có 4.000 event đang nằm trong hệ thống:

\[
W=\frac{L}{\lambda}=\frac{4.000}{2.000}=2\ seconds
\]

Nếu queue đang tăng liên tục, không dùng snapshot này để suy ra latency ổn định. Đọc xu hướng queue, oldest event age và chênh lệch input/output rate.

### 12.1. Queueing và service time

End-to-end latency gồm queue wait, processing, network, retry và commit. Một operator có service time 5 ms vẫn có thể có latency 500 ms nếu queue wait lớn.

### 12.2. Throughput không thể tách khỏi semantics

Một pipeline có throughput cao hơn vì drop record, bỏ validation hoặc giảm durability là kết quả sai. Luôn kiểm tra completed output, duplicate/missing count và business invariant cùng hiệu năng.

## 13. Tìm saturation point và capacity knee

Saturation point là vùng mà tăng offered load không còn làm completed throughput tăng tương ứng; queue và latency thường tăng nhanh.

Dấu hiệu:

- completed throughput bắt đầu plateau;
- p95/p99 tăng dốc;
- queue depth, lag hoặc in-flight tăng liên tục;
- CPU, disk, network, connection pool hoặc một partition tiến gần giới hạn;
- error, timeout, retry hoặc rejected request tăng.

### 13.1. Capacity knee

Capacity knee là vùng bắt đầu có chi phí latency lớn khi tăng thêm throughput. Nên chọn sustainable operating point dưới vùng knee, có headroom cho burst, checkpoint và dependency degradation.

### 13.2. Không lấy maximum throughput làm capacity vận hành

Maximum throughput có thể đạt được với p99 rất cao, queue không ổn định hoặc error rate vượt SLO. Capacity vận hành là throughput cao nhất vẫn đáp ứng latency, error, durability và resource constraints đã định.

### 13.3. Tìm bottleneck theo từng stage

Khi end-to-end throughput plateau, drill down:

- source fetch/producer rate;
- operator input/output rate;
- queue depth/age và backpressure;
- per-partition lag/skew;
- sink commit rate;
- CPU/GC/network/disk;
- external dependency latency và quota.

Một partition nóng có thể giới hạn cả graph dù tổng CPU còn dư.

## 14. Backpressure, queue và giới hạn in-flight

Load test phải kiểm tra hệ thống phản ứng khi producer nhanh hơn consumer.

### 14.1. Bounded queue

Queue không giới hạn có thể làm test trông như throughput cao trong thời gian ngắn nhưng backlog và memory tăng vô hạn. Dùng queue có giới hạn, ghi nhận reject/pause/spill và đo queue age.

### 14.2. In-flight limit

Giới hạn số request/event đang xử lý để bảo vệ downstream. Nếu limit quá thấp, không khai thác hết concurrency; quá cao có thể làm tăng memory, contention và timeout.

### 14.3. Backpressure signal

Đo thời gian source bị pause, thời gian submit bị block, requested demand, rejected count và queue capacity. Không chỉ đo CPU để kết luận pipeline khỏe.

### 14.4. Retry trong load test

Retry làm amplification tăng. Ghi offered logical event rate và physical attempt rate riêng. Nếu 1.000 event/s tạo 3.000 attempt/s, cần biết retry có làm sink quá tải hơn không.

## 15. Các pha của một load test

Một bài test toàn pipeline nên có các pha tách biệt:

1. **Smoke:** tải nhỏ để xác nhận graph, source, sink và telemetry hoạt động.
2. **Warm-up:** cho cache/JIT/connection pool và state backend ổn định.
3. **Ramp-up:** tăng tải từng bước để quan sát queue, latency và resource.
4. **Steady state:** giữ tải mục tiêu đủ lâu để đo ổn định.
5. **Stress:** vượt capacity có kiểm soát để tìm saturation và failure behavior.
6. **Spike:** tăng tải nhanh để đo phản ứng với burst.
7. **Soak:** giữ tải dài để phát hiện leak, state growth, compaction và checkpoint degradation.
8. **Recovery:** giảm tải hoặc khôi phục dependency, đo backlog drain và thời gian trở lại bình thường.

Không gộp tất cả pha thành một con số throughput trung bình.

### 15.1. Ramp-up

Tăng arrival rate theo các nấc có thời gian ổn định. Ví dụ 25%, 50%, 75%, 90%, 100%, 110% tải mục tiêu. Ở mỗi nấc ghi throughput, latency percentile, queue và resource.

### 15.2. Steady-state duration

Thời gian cần đủ để quan sát checkpoint, GC, periodic flush và workload cycle. Một bài test 30 giây có thể bỏ qua state growth hoặc checkpoint interval dài.

### 15.3. Soak test

Soak test tìm memory leak, thread/connection leak, timer accumulation, state growth, compaction backlog và degradation theo thời gian. So sánh metric đầu/cuối ở cùng load.

### 15.4. Recovery test

Sau khi tạo backlog, giảm hoặc dừng input theo kịch bản, khôi phục dependency rồi đo tốc độ drain. Nếu live input vẫn tiếp tục, năng lực dư mới quyết định backlog giảm nhanh hay chậm.

## 16. Thiết kế dữ liệu và môi trường thử

Workload đại diện quan trọng không kém số lượng request.

### 16.1. Event distribution

Giữ gần thực tế:

- payload size distribution;
- schema/version distribution;
- key cardinality và hot-key ratio;
- event type và validation outcome;
- event-time disorder và late event;
- duplicate/retry ratio;
- partition count và routing key.

### 16.2. State và checkpoint

Nếu production giữ keyed state, test cần state size gần thực tế. State rỗng làm operator nhanh hơn nhiều và không đại diện snapshot/restore. Bật checkpoint theo cấu hình cần đánh giá; đo checkpoint duration, state bytes, storage I/O và p99.

### 16.3. Dependency

Dùng service thật trong staging hoặc dependency giả lập có latency/error distribution rõ ràng. Một mock trả lời tức thì không mô phỏng quota, connection pool hoặc tail latency của database thật.

### 16.4. Môi trường và tài nguyên

Ghi CPU quota, memory limit, disk class, network, JVM flags, GC, worker count và partition count. Container bị throttling có thể tạo kết quả rất khác máy bare metal.

### 16.5. Cô lập và an toàn

Chạy tải lớn trên môi trường test/staging có giới hạn. Dùng dữ liệu giả lập hoặc đã được phê duyệt; tránh tạo side effect lên khách hàng thật. Có ngưỡng dừng khi error rate, queue, memory hoặc dependency usage vượt giới hạn.

## 17. Java 17: open-loop load generator có giới hạn

Ví dụ sau phát event theo chu kỳ cố định, giới hạn số event in-flight bằng Semaphore và đo thời gian từ submit tới completion. `PipelineClient`, `Event`, `LoadMetrics` là abstraction của test harness.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;

interface PipelineClient {
    CompletableFuture<Void> submit(Event event);
}

interface LoadMetrics {
    void offered();
    void accepted();
    void rejectedAtGenerator();
    void generationFailed(Throwable error);
    void completed(long latencyNanos);
    void failed(long latencyNanos, Throwable error);
    void generatorDelay(long delayNanos);
}

final class OpenLoopLoad {
    private final PipelineClient pipeline;
    private final LoadMetrics metrics;
    private final ScheduledExecutorService scheduler =
            Executors.newSingleThreadScheduledExecutor();
    private final Semaphore inFlightLimit;
    private final AtomicLong sequence = new AtomicLong();

    OpenLoopLoad(
            PipelineClient pipeline,
            LoadMetrics metrics,
            int maxInFlight) {
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException(
                    "maxInFlight must be positive");
        }
        this.pipeline = pipeline;
        this.metrics = metrics;
        this.inFlightLimit = new Semaphore(maxInFlight);
    }

    void start(long eventsPerSecond) {
        if (eventsPerSecond <= 0) {
            throw new IllegalArgumentException(
                    "eventsPerSecond must be positive");
        }
        long periodNanos =
                TimeUnit.SECONDS.toNanos(1) / eventsPerSecond;
        if (periodNanos == 0) {
            throw new IllegalArgumentException(
                    "eventsPerSecond is too large");
        }
        long scheduleStart = System.nanoTime();

        scheduler.scheduleAtFixedRate(() -> {
            long id = sequence.getAndIncrement();
            long plannedAt =
                    scheduleStart + id * periodNanos;
            long now = System.nanoTime();
            metrics.generatorDelay(Math.max(0L, now - plannedAt));
            metrics.offered();

            if (!inFlightLimit.tryAcquire()) {
                metrics.rejectedAtGenerator();
                return;
            }

            Event event;
            try {
                event = Event.synthetic(id);
            } catch (RuntimeException generationFailure) {
                inFlightLimit.release();
                metrics.generationFailed(generationFailure);
                return;
            }

            long sentAt = System.nanoTime();
            try {
                CompletableFuture<Void> completion = pipeline.submit(event);
                metrics.accepted();
                completion.whenComplete((ignored, error) -> {
                    long latency = System.nanoTime() - sentAt;
                    try {
                        if (error == null) {
                            metrics.completed(latency);
                        } else {
                            metrics.failed(latency, error);
                        }
                    } finally {
                        inFlightLimit.release();
                    }
                });
            } catch (RuntimeException submitFailure) {
                inFlightLimit.release();
                metrics.failed(
                        System.nanoTime() - sentAt, submitFailure);
            }
        }, 0, periodNanos, TimeUnit.NANOSECONDS);
    }

    void stop() {
        scheduler.shutdown();
    }
}
```

Ví dụ dùng một scheduler thread để phát tick và không chờ future hoàn tất. Nếu generator không đủ CPU, metric `generatorDelay` sẽ tăng và offered rate thực tế không còn đúng mục tiêu; khi đó kết quả load test không hợp lệ. Generator thực tế cũng cần kiểm tra overflow của phép tính thời điểm dự kiến và theo dõi số tick bị trễ.

Metrics adapter trong ví dụ phải non-blocking và không ném exception vào scheduler thread. Nếu metrics exporter bị block, chính load generator sẽ bị chậm và làm sai offered rate.

### 17.1. Vì sao cần in-flight limit?

Nếu pipeline chậm, future pending có thể tăng không giới hạn. Semaphore tạo giới hạn rõ ràng; khi hết permit, generator ghi nhận rejected-at-generator thay vì giữ thêm event trong memory.

### 17.2. Ý nghĩa latency trong ví dụ

Latency được đo từ lúc client submit tới khi future hoàn tất. Chỉ gọi đó là end-to-end latency nếu contract của `submit` chỉ hoàn tất sau khi sink đã commit/ack. Nếu future chỉ báo enqueue thành công, đây mới là enqueue latency.

### 17.3. Dừng test và drain

`shutdown()` ngừng scheduler nhưng các future đang pending vẫn có thể chạy. Harness thực tế cần chờ in-flight về 0 với deadline, sau đó đóng pipeline client và ghi số event chưa hoàn tất. Không dùng shutdownNow nếu muốn đo graceful drain.

## 18. Đọc kết quả và xác định bottleneck

### 18.1. Bộ số liệu tối thiểu

| Nhóm | Metric |
|---|---|
| Load generator | Target/offered rate, actual scheduled rate, generator delay, rejected |
| Pipeline | Accepted, completed/committed, throughput |
| Latency | p50, p95, p99, max, queue wait, end-to-end |
| Flow control | In-flight, queue depth/age, backpressure time, dropped |
| Reliability | Error, retry, timeout, duplicate, missing |
| Runtime | CPU, memory, GC, thread, executor queue |
| Distributed | Per-partition rate/lag/skew, network, rebalance |
| Storage | State size, checkpoint duration/age, read/write latency |
| Sink/dependency | Commit latency, connection pool, quota, error rate |

### 18.2. Input lớn hơn output

Nếu input/accepted rate cao hơn completed rate, backlog sẽ tăng. Kiểm tra queue, consumer lag và output stage. Nếu offered lớn nhưng accepted thấp, xem source throttling/admission control hoặc generator rejection.

### 18.3. Latency tăng trước throughput plateau

Đây thường là dấu hiệu queueing bắt đầu tăng. Sustainable capacity có thể thấp hơn maximum throughput đo trong một thời gian ngắn.

### 18.4. CPU thấp nhưng throughput thấp

Có thể pipeline đang chờ I/O, lock, network, dependency, partition hoặc source. Xem thread state, queue wait, connection pool và per-stage traces.

### 18.5. CPU cao và allocation cao

Kiểm tra serialization, object churn, GC, parsing và operator compute. JMH có thể giúp cô lập phép toán nghi ngờ; load test xác nhận tối ưu có cải thiện toàn pipeline không.

## 19. So sánh JMH với load test trong một vòng tối ưu

Quy trình phối hợp:

1. Load test phát hiện pipeline p99 tăng khi offered rate vượt một ngưỡng.
2. Metrics/trace chỉ ra operator parse chiếm phần lớn processing time.
3. JMH benchmark parser với payload nhỏ/vừa/lớn và các implementation khác nhau.
4. GC profiler cho thấy implementation mới giảm allocation bytes/op.
5. Thay đổi parser trong pipeline.
6. Chạy lại load test với cùng arrival profile, key distribution, state và hardware.
7. Xác minh throughput, p99, error, queue, GC và output correctness.

Nếu JMH nhanh hơn nhưng load test không cải thiện, parser có thể không phải bottleneck chính, hoặc chi phí đã bị network/queue/sink chi phối.

### 19.1. Amdahl's Law

Nếu phần code được tối ưu chỉ chiếm tỷ lệ nhỏ trong tổng latency, speedup end-to-end sẽ bị giới hạn. Ví dụ operator parse chiếm 10% thời gian và được tăng tốc 2 lần:

\[
Speedup=\frac{1}{(1-0.1)+\frac{0.1}{2}}
=\frac{1}{0.95}\approx1.053
\]

Toàn pipeline chỉ nhanh hơn khoảng 5,3% trong mô hình đơn giản. Đây là lý do cần profile/load test để tìm phần có tác động lớn.

### 19.2. Không tối ưu metric không phải SLO

JMH giảm ns/op 20% là hữu ích, nhưng nếu end-to-end p99, throughput và error không cải thiện thì lợi ích production chưa được chứng minh. Ngược lại, tối ưu queueing hoặc partitioning có thể cải thiện pipeline mà JMH không thể hiện.

## 20. Checklist benchmark và load test

Trước khi chạy:

- [ ] Xác định câu hỏi và metric thành công.
- [ ] Xác định ranh giới operation hoặc end-to-end completion.
- [ ] Chọn JMH hay load test, hoặc dùng cả hai theo thứ tự.
- [ ] Kiểm soát JVM, hardware, CPU quota, GC và dependency.
- [ ] Chọn payload/key/state distribution đại diện.
- [ ] Xác định open-loop/closed-loop và target arrival rate.
- [ ] Đặt max in-flight, queue bound và stop condition.
- [ ] Bật metrics, traces, logs và lưu graph/config version.
- [ ] Chạy smoke/warmup/ramp/steady-state/stress/soak/recovery phù hợp.
- [ ] Theo dõi generator lag để bảo đảm load tool không là bottleneck.
- [ ] Đo p50/p95/p99, offered/accepted/completed, backlog và resource.
- [ ] Kiểm tra missing/duplicate event và business correctness.
- [ ] Lưu raw result, metadata và lệnh chạy để tái hiện.

## 21. Bài tập tự thực hành

**Bài 1 — Chọn công cụ.** Bạn muốn so sánh hai hàm serialize một event trong JVM. Dùng công cụ nào và vì sao?

**Bài 2 — Dead-code elimination.** Một JMH benchmark gọi `operator.transform(event)` nhưng bỏ kết quả. Vì sao số đo có thể sai? Sửa bằng cách nào?

**Bài 3 — Warmup và fork.** Vì sao cần warmup và nhiều fork thay vì chạy một vòng lặp dài trong một JVM?

**Bài 4 — Throughput batch.** JMH báo 2.000 operations/s, mỗi operation transform batch 500 record. Throughput tương đương bao nhiêu record/s?

**Bài 5 — Open-loop và closed-loop.** Khi cần tìm saturation point theo arrival rate cố định, vì sao open-loop thường phù hợp hơn?

**Bài 6 — Coordinated omission.** Client chỉ gửi request mới sau khi request trước hoàn tất. Một request chậm 3 giây làm latency report thiếu thông tin nào?

**Bài 7 — Little's Law.** Pipeline ổn định hoàn tất 1.500 event/s và có 3.000 event in-flight trung bình. Ước lượng thời gian lưu trú trung bình.

**Bài 8 — Capacity knee.** Khi tăng offered rate từ 8.000 lên 9.000 event/s, completed throughput chỉ tăng 1% nhưng p99 tăng gấp 4 và queue tiếp tục tăng. Bạn kết luận gì?

**Bài 9 — Generator overload.** Load generator có `generatorDelay` tăng mạnh và actual offered rate thấp hơn target. Có thể dùng kết quả để kết luận pipeline đạt capacity không? Cần làm gì?

**Bài 10 — Kết hợp hai cấp độ.** Load test chỉ ra operator JSON parse là bottleneck. Hãy thiết kế một JMH benchmark và mô tả cách xác minh tối ưu trong pipeline.

### Gợi ý đáp án

- **Bài 1:** JMH, vì cần đo chi phí operation trong JVM với warmup, measurement và fork có kiểm soát.
- **Bài 2:** JIT có thể loại bỏ phép tính không tạo observable result. Return kết quả hoặc consume bằng Blackhole.
- **Bài 3:** Warmup cho JIT ổn định code path; fork tạo JVM process độc lập, giảm ảnh hưởng profile/JIT từ lần chạy trước.
- **Bài 4:** 2.000 × 500 = 1.000.000 record/s, nếu mỗi invocation xử lý đủ 500 record và không có filter.
- **Bài 5:** Open-loop giữ arrival rate độc lập với response time, nên quan sát được queue/latency khi hệ thống không theo kịp tải.
- **Bài 6:** Các arrival đáng lẽ diễn ra trong thời gian chờ không được gửi/đo; latency tail dưới offered load cố định có thể bị đánh giá thấp.
- **Bài 7:** W = L/λ = 3.000/1.500 = 2 giây, với cùng ranh giới đo và hệ thống ổn định.
- **Bài 8:** Hệ thống đã gần/vượt capacity knee; không nên lấy 9.000 event/s làm sustainable capacity nếu p99 và backlog vi phạm SLO.
- **Bài 9:** Không. Generator là bottleneck nên offered load thực tế thấp hơn mục tiêu. Tối ưu/scale generator hoặc dùng nhiều load agent, rồi xác nhận actual schedule rate.
- **Bài 10:** Dùng JMH với payload size/schema distribution đại diện, `@State`, `@Param`, warmup/fork, return/Blackhole và GC profiler. Sau tối ưu, chạy lại load test cùng workload/hardware và so throughput, p99, allocation/GC, queue, error và correctness.

## 22. Tổng kết

JMH và load test trả lời hai câu hỏi ở hai cấp độ khác nhau. JMH đo phép tính cục bộ trong JVM bằng harness quản lý warmup, measurement, fork, state và kết quả; load test đo toàn pipeline dưới arrival pattern và concurrency thực tế, bao gồm queue, backpressure, partition, state, checkpoint, network và sink.

Trong **DATAFLOW_PROGRAMMING**, hãy bắt đầu từ SLO và xác định ranh giới đo. Dùng JMH để cô lập operator/serializer nghi ngờ, tránh dead-code elimination và constant folding, ghi rõ payload/parameter và profiler. Dùng load test với workload đại diện, open-loop hoặc closed-loop phù hợp, in-flight bound, latency percentile và offered/accepted/completed rate. Tìm capacity knee dưới các ràng buộc latency/error/resource; kiểm tra generator không bị nghẽn và xác minh output đúng. Chỉ kết luận tối ưu thành công khi kết quả JMH và tác động end-to-end được đo lại trong cùng điều kiện có thể tái hiện.
