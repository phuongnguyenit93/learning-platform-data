# Quan sát warm-up, biên dịch JIT và thay đổi hiệu năng theo thời gian

Một Java service thường không đạt hiệu năng ổn định ngay từ request đầu tiên. Khi JVM mới khởi động, code có thể chạy qua interpreter; các method được gọi thường xuyên dần được biên dịch bởi JIT compiler; profile thu thập trong lúc chạy giúp compiler chọn tối ưu phù hợp. Cùng lúc đó, ứng dụng còn tải class, khởi tạo cache, mở connection pool và trải qua các chu kỳ garbage collection. Những hoạt động này làm throughput và latency thay đổi theo thời gian.

Bài thực hành này hướng dẫn quan sát một workload Java từ lúc khởi động đến steady state, thu thập JFR và JIT compilation logs, đọc các dấu hiệu interpreter/C1/C2, OSR và deoptimization, rồi phân biệt tác động của JIT với GC, class loading và các yếu tố bên ngoài JVM.

Mục tiêu không phải chỉ tìm một con số benchmark cao nhất. Bạn sẽ xây dựng một chuỗi bằng chứng để trả lời:

- Hiệu năng thay đổi ở thời điểm nào sau startup?
- Method nào được biên dịch, ở tier nào và khi nào?
- Warm-up kết thúc khi số liệu ổn định hay chỉ vì workload thay đổi?
- Compilation/deoptimization có trùng với latency spike không?
- GC, class loading, cache hoặc downstream I/O có giải thích được biến động không?
- Làm thế nào để so sánh hai cấu hình JVM một cách có kiểm soát?

## 1. Bối cảnh: vì sao hiệu năng thay đổi theo thời gian?

JVM tối ưu dần dựa trên hành vi thực tế. Một request đầu tiên có thể phải trả chi phí khởi tạo class, resolve symbol, nạp thư viện, khởi tạo framework và tạo connection. Sau đó, những method được gọi thường xuyên trở thành ứng viên biên dịch JIT. Compiler dùng profile về kiểu dữ liệu, nhánh và call site để tạo mã máy phù hợp với workload đã quan sát.

Một timeline khái quát:

~~~mermaid
flowchart LR
    A["Startup"] --> B["Class loading / initialization"]
    B --> C["Interpreter + profiling"]
    C --> D["C1 compilation"]
    D --> E["C2 optimized code"]
    E --> F["Steady-state candidate"]
    F --> G["Profile changes / deoptimization"]
    G --> H["Recompile or new steady state"]
~~~

Đây là mô hình khái niệm. Một method không nhất thiết đi qua mọi tier theo cùng một trình tự; tiering, thresholds, OSR và compiler policy phụ thuộc JDK, flags, workload và trạng thái VM.

### 1.1. Những nguồn biến động khác ngoài JIT

| Nguồn | Biểu hiện theo thời gian | Bằng chứng nên kiểm tra |
|---|---|---|
| Class loading/initialization | Request đầu chậm, startup CPU cao | Class load events/log, JFR |
| JIT warm-up | Throughput tăng hoặc CPU/method latency giảm sau một thời gian | Compilation events/log, execution samples |
| GC | Latency spike hoặc CPU tăng theo chu kỳ | GC log, JFR GC events |
| Cache warm-up | Latency giảm sau khi dữ liệu được truy cập lần đầu | Cache hit/miss, application metrics |
| Connection pool | Request đầu chậm do mở kết nối | Pool metrics, downstream logs |
| JIT deoptimization | Code compiled bị invalidated, có thể xuất hiện recompilation | Deoptimization events/log, compiler events |
| CPU throttling/noisy neighbor | Throughput dao động theo tải host/container | OS/container CPU metrics |
| JIT code cache pressure | Compilation bị hạn chế hoặc code cache gần đầy | Code cache/compiler logs, VM flags |

Không được quy mọi thay đổi hiệu năng sau startup cho JIT. Phải đối chiếu nhiều nguồn dữ liệu trong cùng cửa sổ thời gian.

## 2. Mô hình thực thi và tiered compilation

HotSpot có interpreter và JIT compiler. Khi bật tiered compilation (thường là mặc định trên nhiều cấu hình server hiện đại), JVM có thể sử dụng C1 để biên dịch nhanh và thu thập profile, sau đó C2 tạo mã tối ưu hơn cho các method đủ nóng.

### 2.1. Các execution level thường gặp

| Level | Tên thường dùng | Vai trò khái quát |
|---:|---|---|
| 0 | Interpreter | Thực thi bytecode và thu thập thông tin profiling theo policy |
| 1 | Simple C1 | Biên dịch nhanh, ít profiling |
| 2 | Limited-profile C1 | C1 với mức profiling hạn chế |
| 3 | Full-profile C1 | C1 thu thập profile đầy đủ hơn |
| 4 | C2 | Biên dịch tối ưu dựa trên profile và phân tích sâu hơn |

Tên gọi và cách sử dụng level là chi tiết của HotSpot. Không nên suy rộng bảng này thành hợp đồng của mọi JVM implementation.

### 2.2. Vì sao không biên dịch tất cả method ngay từ đầu?

Biên dịch có chi phí CPU và memory. Nếu biên dịch mọi method ngay lúc startup:

- Startup sẽ lâu hơn.
- Method hiếm khi chạy vẫn tiêu tốn compiler time và code cache.
- Compiler có thể chưa có profile để chọn tối ưu phù hợp.
- Mã tối ưu theo giả định sai có thể phải deoptimize sau đó.

JVM ưu tiên các method/call site có hoạt động đủ nóng theo policy. Method ít được gọi có thể tiếp tục chạy bằng interpreter hoặc C1 đơn giản.

### 2.3. Profile-guided optimization

Trong lúc chạy, JVM có thể thu thập:

- Tần suất method được gọi.
- Kiểu receiver xuất hiện tại virtual/interface call site.
- Nhánh nào thường được đi qua.
- Loop và back-edge activity.
- Một số thông tin về exception và type profile.

Compiler dùng dữ liệu này để inline method, loại bỏ nhánh không phổ biến, tối ưu kiểm tra kiểu hoặc tạo mã chuyên biệt. Đây là lý do cùng một bytecode có thể chạy nhanh hơn sau warm-up.

### 2.4. Inlining

Inlining thay một lời gọi method bằng phần thân method được gọi tại call site khi compiler đánh giá có lợi và hợp lệ. Nó có thể giảm call overhead và mở ra tối ưu liên thủ tục.

Inlining không phải lúc nào cũng tốt:

- Method lớn có thể làm code tăng kích thước.
- Inlining quá nhiều có thể tăng code cache pressure.
- Type profile thay đổi có thể làm assumption không còn đúng.
- Một call site đa hình có thể khó tối ưu như call site đơn hình.

Khi đọc compilation log, xem inlining decision như bằng chứng giải thích lựa chọn compiler, không phải chỉ tiêu hiệu năng độc lập.

## 3. OSR và vòng lặp chạy lâu

On-Stack Replacement (OSR) cho phép JVM chuyển một activation đang chạy, thường là trong loop, từ interpreter hoặc tier thấp sang compiled code mà không cần đợi method kết thúc rồi mới gọi lại.

Ví dụ:

~~~java
long total = 0;
for (int i = 0; i < 1_000_000_000; i++) {
    total += transform(i);
}
~~~

Nếu loop đủ nóng trong một invocation dài, JVM có thể biên dịch loop entry bằng OSR. Compilation log có thể đánh dấu OSR entry hoặc BCI (bytecode index) liên quan.

OSR giải thích vì sao một invocation bắt đầu chậm có thể tăng tốc ngay trong lúc loop vẫn đang chạy. Nó cũng có nghĩa không phải mọi method compilation đều áp dụng cho invocation mới từ đầu method.

## 4. Deoptimization và recompilation

Compiler thường dựa trên các giả định được suy ra từ profile hoặc class hierarchy. Khi một giả định không còn đúng, JVM có thể deoptimize compiled code, quay về interpreter hoặc tier khác để tiếp tục thực thi an toàn.

Ví dụ:

- Một call site trước đó chỉ thấy một implementation, sau đó xuất hiện subtype mới.
- Class hierarchy thay đổi do class loading.
- Một speculative type assumption không còn đúng.
- Một nhánh hiếm trước đó nay trở nên phổ biến.

Deoptimization không tự động có nghĩa ứng dụng có bug. Nó là cơ chế duy trì tính đúng đắn khi assumptions của optimized code thay đổi. Tuy nhiên, deoptimization/recompilation lặp lại có thể tạo CPU overhead hoặc biến động latency.

### 4.1. Phân biệt deoptimization với compilation failure

- **Deoptimization:** code đang compiled bị rời khỏi trạng thái tối ưu vì assumption/condition không còn hợp lệ.
- **Compilation failure:** compiler không tạo được code theo một lý do cụ thể; method có thể tiếp tục ở tier khác hoặc interpreter.
- **Recompilation:** JVM biên dịch lại method/call site với profile hoặc điều kiện mới.

Đọc log của đúng JDK để phân biệt các trường hợp; một dòng “made not entrant” không phải lúc nào cũng đủ để kết luận toàn bộ nguyên nhân.

## 5. Chuẩn bị môi trường thực hành

Bạn cần:

- JDK có HotSpot và JFR.
- Công cụ `jcmd` và `java` cùng JDK hoặc tương thích với JVM đích.
- Java Mission Control (JMC) để xem recording.
- Một máy hoặc container có CPU/memory limit ổn định.
- Workload lặp lại đủ lâu để quan sát warm-up và steady state.

Kiểm tra:

~~~bash
java -version
jcmd -h
jcmd <pid> help
~~~

JFR và JMC có thể được phân phối khác nhau theo vendor/JDK. Hãy xác nhận các command có sẵn trên runtime thật.

### 5.1. Ghi lại cấu hình nền

Trước khi chạy workload, lưu các thông tin:

- JDK vendor, version và build.
- OS/architecture.
- Số CPU khả dụng và container CPU quota.
- Heap min/max và collector.
- JVM flags.
- Application build và dependency versions.
- Workload input, concurrency và duration.
- Host/container identity và timestamp.

Nếu hai lần chạy khác JDK, CPU quota hoặc workload thì không thể quy chênh lệch cho một flag JIT duy nhất.

## 6. Tạo workload quan sát được

Để quan sát warm-up, workload phải lặp lại cùng một nhóm operation trong đủ lâu. Tránh benchmark chỉ chạy một lần rồi thoát trước khi JIT có cơ hội tích lũy profile.

Ví dụ workload đơn giản:

~~~java
import java.util.concurrent.ThreadLocalRandom;

public final class WarmupWorkload {
    private static volatile long sink;

    private static long transform(long value) {
        long x = value;
        x ^= (x << 13);
        x ^= (x >>> 7);
        x ^= (x << 17);
        return x * 31 + 17;
    }

    private static long runBatch(int operations) {
        long result = 0;
        ThreadLocalRandom random = ThreadLocalRandom.current();
        for (int i = 0; i < operations; i++) {
            result += transform(random.nextLong());
        }
        return result;
    }

    public static void main(String[] args) throws Exception {
        int operations = args.length > 0
                ? Integer.parseInt(args[0]) : 2_000_000;
        int batches = args.length > 1
                ? Integer.parseInt(args[1]) : 120;

        for (int batch = 1; batch <= batches; batch++) {
            long start = System.nanoTime();
            long result = runBatch(operations);
            long elapsed = System.nanoTime() - start;
            sink = result;

            double seconds = elapsed / 1_000_000_000.0;
            double opsPerSecond = operations / seconds;
            System.out.printf(
                    "batch=%d elapsed_ms=%.3f ops_per_sec=%.0f checksum=%d%n",
                    batch, elapsed / 1_000_000.0, opsPerSecond, sink);
            Thread.sleep(250);
        }
    }
}
~~~

Đây là workload học tập để tạo hoạt động lặp lại. Nó không phải benchmark thay thế JMH:

- `ThreadLocalRandom` và `System.out` tạo overhead riêng.
- Một thread không đại diện cho mọi service.
- Kích thước batch và sleep ảnh hưởng profile.
- Một method tổng hợp có thể được tối ưu khác workload thực tế.

Hãy dùng nó để thực hành quan sát compilation timeline. Khi cần đo microbenchmark nghiêm túc, dùng JMH.

### 6.1. Biên dịch và chạy

~~~bash
javac WarmupWorkload.java
java WarmupWorkload 2000000 120
~~~

Nếu dùng JDK mới, có thể chạy source-file mode:

~~~bash
java WarmupWorkload.java 2000000 120
~~~

Giữ cùng binary, input và tham số giữa các lần thử.

## 7. Đo hiệu năng theo từng khoảng thời gian

Một số đo tổng thời gian toàn bộ process không cho thấy quá trình warm-up. Hãy chia workload thành các batch hoặc time window và ghi:

- Timestamp hoặc batch index.
- Operation count.
- Elapsed time.
- Throughput.
- p50/p95/p99 latency nếu workload có request.
- CPU utilization.
- Heap usage và GC activity.

Với service thật, đo latency từng request bằng histogram có độ phân giải đủ; không chỉ lấy average. Average có thể che giấu một nhóm request bị pause hoặc queue wait dài.

### 7.1. Tìm warm-up interval

Một dấu hiệu thường gặp:

- Các batch đầu có throughput thấp.
- Throughput tăng dần khi method được compile/inlining.
- Sau một khoảng, số đo dao động quanh một mức tương đối ổn định.

Không dùng quy tắc “batch 1–10 là warm-up” cho mọi workload. Xác định interval bằng dữ liệu và cùng workload conditions.

### 7.2. Warm-up chưa chắc đã kết thúc

Một workload có thể tiếp tục thay đổi do:

- Request mix thay đổi.
- Cache chưa đủ nóng.
- Class được load muộn.
- Compilation/deoptimization tiếp tục xảy ra.
- GC cycle hoặc heap occupancy thay đổi.
- Downstream dependency thay đổi latency.

Chỉ gọi là steady state khi các metric quan trọng ổn định trong một khoảng đủ dài dưới workload tương đương, và không còn xu hướng thay đổi có ý nghĩa.

## 8. Thu thập JIT compilation log

Compilation log giúp quan sát method nào được biên dịch và trạng thái compilation. Cách bật phụ thuộc JDK.

### 8.1. HotSpot trên JDK 8

Các flag thường dùng:

~~~bash
java -XX:+PrintCompilation -XX:+UnlockDiagnosticVMOptions -XX:+PrintInlining WarmupWorkload
~~~

`PrintCompilation` ghi các compilation event; `PrintInlining` in thêm quyết định inline khi diagnostic option được bật. Output có thể rất lớn.

### 8.2. HotSpot trên JDK 9+

Unified logging có thể bật JIT compilation log:

~~~bash
java -Xlog:jit+compilation=debug WarmupWorkload
~~~

Để xem tag/level hỗ trợ trên đúng runtime:

~~~bash
java -Xlog:help
~~~

Có thể thêm output file và decorator theo unified logging syntax. Bật mức debug/trace trong thời gian dài có thể làm tăng I/O và overhead; dùng recording ngắn có kiểm soát.

### 8.3. Đọc compilation output

Compilation output HotSpot có thể bao gồm:

- Compile ID.
- Tier/level.
- Method name và signature.
- Bytecode size.
- OSR marker/BCI.
- Trạng thái code như entrant/not entrant.
- Thông tin inlining khi bật log tương ứng.

Định dạng cụ thể thay đổi theo JDK. Hãy xem một dòng như bằng chứng cho một lần compile, không phải một phép đo trực tiếp về latency của method.

### 8.4. Theo dõi code cache

JIT compiled code được lưu trong code cache. Nếu code cache chịu áp lực, JVM có thể gặp khó khăn trong việc giữ hoặc tạo compiled methods. Kiểm tra:

~~~bash
jcmd <pid> Compiler.codecache
~~~

Command có thể khác theo JDK. Có thể xem danh sách:

~~~bash
jcmd <pid> help
~~~

Code cache usage cần được đọc cùng compilation activity và warning. Đừng tăng code cache chỉ vì thấy nhiều compilation; xác định có dấu hiệu code cache full/segmentation trước.

## 9. Thu thập JFR

JFR cho phép đặt compilation, execution samples, GC và thread activity trên cùng một trục thời gian. Đây là nguồn dữ liệu hữu ích để ghép thay đổi hiệu năng với hoạt động runtime.

### 9.1. Bắt recording trong lúc chạy

~~~bash
jcmd <pid> JFR.start name=warmup settings=profile duration=5m filename=warmup.jfr
~~~

Nếu muốn điều khiển từng bước:

~~~bash
jcmd <pid> JFR.start name=warmup settings=profile
jcmd <pid> JFR.check
jcmd <pid> JFR.dump name=warmup filename=warmup-snapshot.jfr
jcmd <pid> JFR.stop name=warmup
~~~

Kiểm tra syntax bằng:

~~~bash
jcmd <pid> JFR.help
jcmd <pid> help JFR.start
~~~

Recording settings `profile` thường thu thập chi tiết hơn `default`, nhưng event set và threshold phụ thuộc JDK. Kiểm tra recording metadata và lost events sau khi mở trong JMC.

### 9.2. Event nên quan sát

Tên event và availability phụ thuộc JDK; các nhóm hữu ích gồm:

| Nhóm | Dữ liệu cần tìm |
|---|---|
| Compilation | Method compilation, compiler, duration, level nếu event cung cấp |
| Execution sampling | Stack của thread đang chạy |
| Thread | CPU load, thread start/end, park hoặc state-related activity |
| GC | Collection, phases, pause và heap summary |
| Allocation | Allocation samples/events, class và stack |
| Class loading | Class load/unload và duration |
| Deoptimization | Method/trigger nếu runtime ghi event tương ứng |
| Code cache | Usage/statistics nếu có event hoặc VM metric phù hợp |

Không thấy một event trong recording không chứng minh hoạt động đó không xảy ra. Có thể event không được bật, bị threshold, không được hỗ trợ hoặc không xuất hiện trong profile preset.

## 10. Đọc JFR trong JMC theo timeline

Mở `warmup.jfr` bằng Java Mission Control:

1. Xác minh JDK vendor/version và recording duration.
2. Kiểm tra recording settings và lost events.
3. Mở overview để thấy CPU, heap, GC và thread activity.
4. Chọn range từ startup qua warm-up đến steady-state candidate.
5. Mở compiler/compilation view để xem compilation theo thời gian.
6. Đối chiếu execution samples và GC events trong cùng range.
7. Thu hẹp range quanh một throughput/latency transition hoặc spike.

### 10.1. Dấu hiệu warm-up

Ví dụ timeline có thể cho thấy:

- Compilation events tập trung trong giai đoạn đầu.
- Execution samples ban đầu có nhiều interpreter/C1 hoặc method chưa được tối ưu.
- Sau compilation, throughput tăng và CPU per operation giảm.
- Compilation activity giảm khi workload ổn định.

Không phải recording nào cũng hiển thị interpreter execution samples theo cách trực tiếp. Có thể cần kết hợp compilation logs và profile data.

### 10.2. Dấu hiệu compilation spike

Compilation có thể tiêu thụ CPU trong compiler threads. Nếu compilation burst trùng với request latency tăng, hãy kiểm tra:

- Compiler thread CPU.
- Compilation duration và số method.
- Application CPU/throughput trong cùng range.
- GC và CPU throttling.
- Startup class loading và cache warm-up.

Compilation activity đơn thuần không chứng minh là nguyên nhân latency. Một compilation event có duration ngắn có thể không ảnh hưởng đáng kể tới request; cần đánh giá mức cạnh tranh CPU và ảnh hưởng đo được.

### 10.3. Dấu hiệu deoptimization

Nếu recording/log cho thấy deoptimization hoặc method bị đánh dấu not entrant:

- Xác định method/call site.
- Kiểm tra thời điểm class loading hoặc profile change.
- Xem method có được compile lại không.
- Đối chiếu execution samples trước/sau.
- Kiểm tra latency/CPU trong cùng cửa sổ.

Một deoptimization có thể là sự kiện bình thường. Chỉ xem là vấn đề khi nó lặp lại, gây compilation churn hoặc trùng với regression có thể đo.

## 11. Phân biệt JIT warm-up với GC và class loading

Đây là phần quan trọng của capstone. Nhiều hoạt động xảy ra đồng thời sau startup.

### 11.1. So sánh các dấu hiệu

| Quan sát | JIT warm-up | GC pressure | Class loading |
|---|---|---|---|
| Throughput | Có thể tăng dần | Có thể giảm/spike theo pause | Có thể thấp lúc đầu hoặc khi load burst |
| CPU | Compiler thread và app thread thay đổi | GC worker/concurrent GC tăng | Class loader/verification/init có thể dùng CPU |
| JFR | Compilation events, execution samples | GC events, allocation | Class load/unload events |
| Heap | Không nhất thiết tăng theo compilation | Occupancy/after-GC thay đổi | Metaspace/class metadata có thể tăng |
| Tính lặp lại | Theo method hotness/profile | Theo allocation/live set và GC cycle | Theo startup, plugin hoặc lazy loading |

### 11.2. GC pause và latency

Nếu latency spike trùng GC pause:

1. Xác định request nào overlap với pause.
2. Xem pause duration và GC phase.
3. Kiểm tra allocation rate trước pause.
4. Xem heap after-GC và live set.
5. So sánh với compilation activity trong cùng range.

GC có thể giải thích latency dù throughput trước đó đang tăng nhờ JIT. Không ép một nguyên nhân duy nhất nếu có nhiều yếu tố.

### 11.3. Class loading và initialization

Framework có thể load class lười theo request đầu tiên. Điều này gây latency spike chỉ ở một endpoint hoặc một code path. Đối chiếu class loading events và stack với request trace.

Nếu class loading tiếp tục xuất hiện trong steady state, tìm dynamic proxy, generated class, plugin reload hoặc classloader lifecycle.

### 11.4. Cache và connection warm-up

Cache miss, DNS lookup, TLS handshake, database connection creation và JIT có thể cùng xảy ra ở request đầu. Ghi metrics riêng cho cache hit, pool wait, downstream latency và JVM compilation để tránh gán nhầm.

## 12. Đo steady state một cách có kiểm soát

Để so sánh hai lần chạy, giữ ổn định:

- JDK vendor/version/build.
- JVM flags và heap.
- CPU/memory quota.
- Machine type và background load.
- Application build và dependency.
- Input dataset và request mix.
- Concurrency và offered load.
- Recording/logging settings.

### 12.1. Nhiều process fork

Một process chạy lâu có thể tích lũy profile và trạng thái khác với process mới. Benchmark nên có nhiều fork/process độc lập để đánh giá biến thiên giữa lần chạy.

### 12.2. Warm-up và measurement phase

Tách rõ:

- Startup phase.
- Warm-up phase.
- Measurement phase.
- Cooldown/cleanup nếu cần.

Không gộp batch warm-up vào số đo steady-state nếu mục tiêu là đo hiệu năng ổn định. Nhưng nếu mục tiêu là startup performance, phải đo startup/warm-up như một kết quả riêng.

### 12.3. JMH cho microbenchmark

Khi câu hỏi là hiệu năng một method hoặc một đoạn code, dùng JMH thay vì tự viết vòng lặp đo thời gian. JMH hỗ trợ:

- Warm-up iterations.
- Measurement iterations.
- Forks độc lập.
- State setup và teardown.
- Blackhole để tránh dead-code elimination.
- Cấu hình mode và output thống kê.

Ví dụ skeleton:

~~~java
import org.openjdk.jmh.annotations.*;
import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 5, time = 2)
@Measurement(iterations = 5, time = 2)
@Fork(3)
public class TransformBenchmark {
    private long input;

    @Setup
    public void setup() {
        input = System.nanoTime();
    }

    @Benchmark
    public long transform() {
        long x = input++;
        x ^= (x << 13);
        x ^= (x >>> 7);
        x ^= (x << 17);
        return x * 31 + 17;
    }
}
~~~

Skeleton cần được tích hợp vào project có JMH dependencies và annotation processor. Với benchmark có side effect hoặc kết quả không được tiêu thụ, dùng `Blackhole` hoặc cách thiết kế benchmark đúng theo hướng dẫn JMH.

JMH không thay thế profiling production service. Nó đo code path được cô lập trong điều kiện benchmark; service thực có thread contention, request mix, I/O, GC và scheduling khác.

## 13. Một kịch bản capstone đầy đủ

Giả sử một service xử lý cùng một loại request liên tục. Trong vài phút đầu, p99 giảm rõ rệt và throughput tăng. Sau đó có một đợt latency spike, rồi hiệu năng ổn định ở mức thấp hơn dự kiến.

### Bước 1: Viết giả thuyết ban đầu

Ví dụ:

- H1: JIT warm-up làm throughput tăng sau startup.
- H2: Compilation burst gây CPU contention và latency spike.
- H3: GC pause do allocation tăng gây spike.
- H4: Class loading/cache/connection warm-up gây cải thiện ban đầu.
- H5: Sau warm-up, request mix hoặc downstream load thay đổi.

Không chọn H1 chỉ vì hiện tượng xảy ra sau startup. Thu thập bằng chứng để phân biệt các giả thuyết.

### Bước 2: Xác định workload

Ghi:

- Request rate và concurrency.
- Payload size và distribution.
- Tỷ lệ cache hit/miss.
- Downstream dependency.
- Thread pool/connection pool sizes.
- Batch size và duration.

### Bước 3: Bật dữ liệu

Khởi chạy service với GC unified logging phù hợp:

~~~bash
java \
  -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags \
  -jar service.jar
~~~

Thu JFR trong toàn bộ khoảng startup và workload:

~~~bash
jcmd <pid> JFR.start name=capstone settings=profile duration=10m filename=capstone.jfr
~~~

Thu JIT compilation log trong một lần chạy riêng nếu cần chi tiết. Việc bật nhiều diagnostic logs đồng thời có thể làm thay đổi overhead; ghi lại chính xác cấu hình.

### Bước 4: Đo service metrics

Theo time window 1–5 giây hoặc độ phân giải phù hợp:

- Throughput/request rate.
- p50/p95/p99 latency.
- Error/timeout rate.
- CPU process/container.
- Heap used/after-GC.
- GC pause count/duration.
- Thread pool queue/active count.
- Connection pool wait.
- Cache hit/miss.

Dùng histogram phù hợp và đồng bộ timestamp giữa metrics, logs và JFR.

### Bước 5: Xác định warm-up interval

Vẽ throughput và p99 theo thời gian. Tìm khoảng:

- Throughput tăng có xu hướng.
- Compilation events xuất hiện dày.
- Class loading/cache initialization giảm dần.
- Sau đó metric dao động quanh một mức ổn định.

Ghi rõ tiêu chí steady state, ví dụ throughput và p99 không còn xu hướng tăng/giảm đáng kể trong nhiều cửa sổ liên tiếp dưới offered load ổn định. Không dùng một ngưỡng chung cho mọi hệ thống.

### Bước 6: Phân tích JIT

Trong JMC và compilation log:

- Xác định method được compile nhiều.
- Xem tier/level và OSR nếu có.
- Tìm compilation duration dài.
- Xem inlining decisions nếu cần.
- Tìm not-entrant/deoptimization và recompilation.
- Đối chiếu execution samples trước/sau compilation.

Nếu compilation xảy ra ở startup nhưng latency spike xuất hiện muộn hơn nhiều, cần thêm bằng chứng trước khi liên hệ hai sự kiện.

### Bước 7: Phân tích GC/class loading

- Đặt GC pauses lên cùng timeline với p99.
- Xem heap after-GC và allocation rate.
- Kiểm tra class loading/unloading trong range.
- Kiểm tra cache hit rate và connection pool wait.
- Phân loại CPU giữa application, compiler và GC threads.

### Bước 8: Viết kết luận có giới hạn

Một kết luận tốt có dạng:

“Trong 90 giây đầu, throughput tăng khi các hot methods được biên dịch từ tier thấp lên C2. Trong khoảng latency spike, không có GC pause tương ứng; JFR cho thấy compiler thread sử dụng CPU tăng trong cùng cửa sổ. Kết quả gợi ý compilation cạnh tranh CPU là một yếu tố, nhưng cần thử nghiệm với workload và logging tương đương để xác nhận ảnh hưởng.”

Kết luận này nêu bằng chứng, mốc thời gian và giới hạn. Tránh khẳng định nhân quả nếu mới chỉ có correlation.

## 14. Bảng quan sát mẫu

Bảng dưới đây là dữ liệu giả lập để luyện đọc timeline, không phải kết quả đo từ một JVM thật.

| Thời gian từ startup | Throughput (req/s) | p99 (ms) | JIT/GC observation |
|---:|---:|---:|---|
| 0–30 s | 1.200 | 180 | Class loading nhiều, compilation bắt đầu |
| 30–60 s | 2.100 | 120 | Nhiều C1/C2 compilation, cache nóng dần |
| 60–90 s | 2.600 | 95 | Compilation activity giảm |
| 90–120 s | 2.550 | 100 | Candidate steady state |
| 120–150 s | 1.900 | 420 | GC pause và compiler CPU cùng tăng |
| 150–180 s | 2.500 | 105 | Metric phục hồi |

Từ bảng này, không thể kết luận JIT gây spike ở 120–150 giây vì GC cũng tăng. Cần kiểm tra duration/overlap, request traces, compiler thread CPU và GC phases.

## 15. So sánh cấu hình JIT

Có thể thiết kế thí nghiệm so sánh:

- Baseline với tiered compilation mặc định.
- Một cấu hình diagnostic có compilation logs.
- Một lần chạy với tiered compilation thay đổi chỉ để hiểu hành vi trong môi trường thử nghiệm.

Ví dụ một số flag thường được dùng trong thí nghiệm:

~~~bash
-XX:+TieredCompilation
-XX:-TieredCompilation
-Xint
~~~

- `-XX:+TieredCompilation`: bật tiered compilation nếu runtime hỗ trợ.
- `-XX:-TieredCompilation`: tắt tiered compilation; behavior còn lại phụ thuộc compiler/runtime.
- `-Xint`: chạy interpreter-only trên HotSpot, thường làm performance thấp hơn đáng kể.

Không dùng `-Xint` hoặc tắt tiered compilation như một tuning production mặc định. Chúng hữu ích để tạo đối chứng và hiểu phần đóng góp của JIT, nhưng làm thay đổi execution model và throughput.

### 15.1. Nguyên tắc một biến mỗi lần

Nếu đồng thời đổi heap, GC, compiler flags, CPU quota và application code thì không thể xác định thay đổi nào tạo kết quả. Mỗi thí nghiệm chỉ thay một yếu tố, giữ workload và môi trường tương đương.

### 15.2. Nhiều fork và độ biến thiên

Chạy nhiều process độc lập cho mỗi cấu hình. So sánh median và distribution của các fork; ghi cả outlier và lý do loại bỏ nếu có. Không chọn một lần chạy đẹp nhất làm đại diện.

## 16. Những dấu hiệu cần điều tra sâu

| Dấu hiệu | Câu hỏi tiếp theo |
|---|---|
| Compilation tiếp tục tăng trong steady state | Workload/method set có thay đổi? Có dynamic class generation? |
| Một method compile/deoptimize lặp lại | Profile assumptions có biến động? Class hierarchy/call-site có thay đổi? |
| Code cache gần đầy | Có nhiều generated methods hoặc instrumentation? |
| CPU compiler thread tăng đột biến | Startup burst, profile churn hay recompilation? |
| Throughput giảm sau warm-up | Request mix, GC, CPU throttling hoặc downstream thay đổi? |
| p99 tăng nhưng average ổn định | Có pause, queueing hoặc outlier subset? |
| Class loading liên tục | Proxy generation, plugin reload hay classloader leak? |
| GC và JIT cùng tăng CPU | Có CPU contention giữa application, compiler và GC workers? |

### 16.1. Code cache

Nếu code cache gần đầy, compilation có thể bị ảnh hưởng. Xem VM flags, compiler/code cache output và JFR/GC timeline. Đừng tăng `ReservedCodeCacheSize` khi chưa xác định code cache là bottleneck; agent instrumentation có thể làm số compiled methods tăng nhưng không phải nguyên nhân duy nhất.

### 16.2. Deoptimization churn

Nếu cùng method liên tục bị deoptimize và compile lại:

- Xem method và call site.
- Xem profile/type distribution thay đổi ra sao.
- Xác định class loading/plugin activity.
- Xem inlining và uncommon trap information nếu có.
- Đo CPU compiler và application latency.

Một vài deoptimization sau class loading mới có thể bình thường. Chỉ xem là churn khi tần suất và chi phí đáng kể.

## 17. Những sai lầm khi đo warm-up

- Đo một process duy nhất rồi coi kết quả là phổ quát.
- Không tách startup latency khỏi steady-state latency.
- Thay input hoặc request mix trong lúc warm-up.
- Dùng average thay cho latency distribution.
- Đo bằng `System.currentTimeMillis()` cho operation rất ngắn.
- Không tiêu thụ kết quả và để compiler loại bỏ phần code không quan sát được.
- Gộp logging overhead vào một cấu hình mà không có baseline.
- So sánh hai lần chạy có CPU quota hoặc background load khác nhau.
- Dừng workload trước khi profile/compilation ổn định.
- Quy mọi latency spike cho JIT hoặc GC mà không kiểm tra downstream.
- Dùng một microbenchmark để đại diện toàn bộ service.

## 18. Mẫu ghi nhận kết quả capstone

Khi hoàn thành thực hành, ghi báo cáo theo mẫu:

### Bối cảnh

- Application/build:
- JDK vendor/version:
- OS/container/CPU quota:
- JVM flags:
- Collector và heap:
- Workload/input/concurrency:
- Recording settings:

### Quan sát theo thời gian

| Khoảng | Throughput | p95/p99 | CPU | GC | Compilation/class loading |
|---|---|---|---|---|---|
| Startup | | | | | |
| Warm-up | | | | | |
| Steady-state candidate | | | | | |
| Regression/spike | | | | | |
| Recovery | | | | | |

### Bằng chứng

- Method/tier compilation đáng chú ý:
- OSR hoặc deoptimization:
- Execution sample hot paths:
- GC events/pause:
- Class loading:
- Cache/downstream/thread pool:
- Code cache:

### Kết luận

- Warm-up interval ước lượng:
- Steady-state criteria:
- Yếu tố giải thích cải thiện:
- Yếu tố giải thích regression:
- Bằng chứng còn thiếu:
- Thí nghiệm tiếp theo:

Không điền suy đoán thành số liệu. Nếu recording không có event cần thiết, ghi rõ “không có dữ liệu trong recording” và đề xuất recording/settings tiếp theo.

## 19. Checklist thực hành

- [ ] Đã ghi JDK vendor/version và JVM flags.
- [ ] Đã xác định CPU/memory quota và workload.
- [ ] Đã chạy workload lặp lại đủ lâu.
- [ ] Đã ghi throughput và latency theo time window.
- [ ] Đã thu JFR bao phủ startup, warm-up và steady-state candidate.
- [ ] Đã kiểm tra recording metadata và lost events.
- [ ] Đã thu compilation log nếu cần.
- [ ] Đã xác định method/tier compilation và OSR nếu có.
- [ ] Đã kiểm tra deoptimization/recompilation.
- [ ] Đã đối chiếu GC và class loading.
- [ ] Đã xem CPU compiler, GC và application threads.
- [ ] Đã kiểm tra cache/downstream metrics.
- [ ] Đã phân biệt correlation với causation.
- [ ] Đã chạy nhiều fork hoặc lần lặp tương đương.
- [ ] Đã ghi kết luận cùng giới hạn và bước kiểm chứng tiếp theo.

## 20. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| JVM luôn chạy interpreter đến hết method rồi mới JIT | OSR có thể chuyển loop đang chạy sang compiled code |
| Mọi method đều được compile lên C2 | Chỉ method/call site đủ nóng theo policy mới được compile ở tier phù hợp |
| C1 luôn chậm và C2 luôn nhanh trong mọi tình huống | C1 có thời gian compile thấp hơn; C2 tối ưu sâu hơn nhưng compile cost cao |
| Compilation event đồng nghĩa method đã nhanh hơn ngay | Cần xem tier, code path, execution samples và metric sau compile |
| Deoptimization là lỗi JVM | Đây là cơ chế hợp lệ khi assumption không còn đúng |
| Một lần deoptimization chứng minh performance regression | Cần tần suất, chi phí và tương quan với metric |
| Warm-up kết thúc sau một số giây cố định | Phụ thuộc workload, code paths, JDK và môi trường |
| Throughput tăng chứng minh JIT là nguyên nhân | Cache, connection, class loading và tải hệ thống cũng thay đổi |
| Không có compilation log nghĩa là không có JIT | Logging có thể tắt hoặc không hỗ trợ event/tag đã chọn |
| JFR profile ghi mọi method invocation | Execution samples là sampling; event coverage phụ thuộc settings |
| GC pause duy nhất giải thích mọi latency spike | Request có thể chờ downstream hoặc queue trước/sau pause |
| `-Xint` là cấu hình production an toàn để ổn định latency | Nó tắt JIT và thường làm throughput giảm mạnh |
| Một lần chạy benchmark đủ tin cậy | Cần nhiều fork, workload ổn định và phân tích distribution |
| Microbenchmark đại diện service thực | Service có I/O, concurrency, cache, queue và dependency khác |

## Ghi nhớ

Hiệu năng JVM thay đổi theo thời gian do nhiều hoạt động cùng diễn ra: class loading, initialization, interpreter profiling, C1/C2 compilation, OSR, deoptimization, GC, cache và connection warm-up. JIT dùng profile để tạo mã phù hợp với workload; deoptimization cho phép JVM rời compiled code khi assumption không còn đúng.

Để quan sát warm-up, đo throughput và latency theo time window, thu JFR từ startup qua steady-state candidate, và dùng compilation log khi cần biết method/tier/OSR. Đặt compilation, execution samples, GC, class loading và thread activity trên cùng timeline. Xác định steady state bằng dữ liệu ổn định dưới workload tương đương, không dùng một khoảng thời gian cố định.

Khi giải thích thay đổi hiệu năng, phải phân biệt JIT với GC, class loading, cache, I/O, queueing và CPU throttling. Dùng nhiều fork, thay một biến mỗi lần, giữ workload/environment ổn định và ghi rõ giới hạn của recording. JFR và compilation logs cung cấp bằng chứng; benchmark có kiểm soát và metrics của ứng dụng mới giúp kiểm chứng ảnh hưởng thực tế.
