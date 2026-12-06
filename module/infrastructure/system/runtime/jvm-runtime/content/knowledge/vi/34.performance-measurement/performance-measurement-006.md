# Đo tốc độ cấp phát cùng hiệu năng thực thi

Khi đánh giá hiệu năng Java, thời gian chạy của một thao tác chỉ là một phần của bức tranh. Một method có thể hoàn tất nhanh nhưng tạo rất nhiều object; một method khác có thể chạy lâu hơn một chút nhưng gần như không cấp phát. Allocation cao làm tăng áp lực lên heap, TLAB refill và garbage collection, từ đó có thể ảnh hưởng throughput, CPU usage và tail latency khi workload đủ lớn.

Đo đúng cần trả lời đồng thời hai nhóm câu hỏi:

1. **Hiệu năng thực thi:** một operation mất bao lâu, xử lý được bao nhiêu operation mỗi giây và latency phân bố ra sao?
2. **Hành vi cấp phát:** mỗi operation tạo bao nhiêu byte, tổng allocation rate là bao nhiêu, object nào tạo ra allocation và phần allocation đó dẫn đến GC như thế nào?

Không thể dùng heap usage sau GC để thay thế allocation rate. Heap usage là trạng thái tại một thời điểm; allocation rate là lượng byte được tạo ra trong một đơn vị thời gian. Một service có thể giữ live set ổn định nhưng vẫn tạo hàng GB object mỗi phút và thu gom liên tục.

Bài học thuộc chương **Đo hiệu năng** của module RUNTIME_JVM_RUNTIME. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên; bài này tập trung vào cách đo tốc độ cấp phát cùng hiệu năng thực thi để tìm trade-off giữa CPU, allocation, GC và latency.

Sau bài học, bạn có thể:

- Phân biệt latency, throughput, CPU time, allocation per operation và allocation rate.
- Đọc các metric ns/op, ops/s, B/op, MB/s, GC count và GC time.
- Hiểu TLAB, allocation fast path, refill và slow path ở mức cần thiết cho đo lường.
- Nhận biết escape analysis và scalar replacement có thể làm benchmark allocation khác với source code.
- Viết benchmark JMH có warm-up, measurement iterations, forks và state phù hợp.
- Dùng JMH GC profiler để đo bytes/op và allocation rate.
- Dùng JFR và allocation profiling để xác định class/method tạo nhiều object.
- Phân biệt allocation rate với retained heap, live set và native memory.
- So sánh object reuse, pooling và allocation mới mà không tạo benchmark sai lệch.
- Ghép benchmark, GC logs, JFR và production metrics để giải thích tác động thực tế.
- Báo cáo kết quả có môi trường, sai số và giới hạn rõ ràng.

## 1. Hai trục đo phải đi cùng nhau

Hiệu năng thực thi và hành vi cấp phát có liên quan nhưng không phải cùng một metric.

| Metric | Câu hỏi trả lời | Đơn vị thường gặp |
|---|---|---|
| Latency / average time | Một operation mất bao lâu? | ns/op, µs/op, ms/request |
| Throughput | Xử lý được bao nhiêu operation trong một khoảng thời gian? | ops/s, requests/s |
| CPU time | Thread/process tiêu thụ bao nhiêu CPU time? | ns, ms, CPU-seconds |
| Allocation per operation | Một operation tạo bao nhiêu byte? | B/op, KB/op |
| Allocation rate | Mỗi giây tạo bao nhiêu byte? | MB/s, GB/min |
| GC frequency | Bao lâu xảy ra một collection hoặc có bao nhiêu collection? | collections/s, count |
| GC time | GC tiêu thụ bao nhiêu thời gian? | ms, % wall time |
| Retained/live heap | Bao nhiêu object còn được giữ sau collection? | bytes, MB, GiB |

Một benchmark chỉ báo 120 ns/op không cho biết mỗi operation tạo 16 byte hay 16 KB. Ngược lại, 40 B/op không cho biết operation mất 100 ns hay 10 µs.

### 1.1. Allocation per operation

Allocation per operation là số byte trung bình được cấp phát để hoàn thành một operation theo cách đo cụ thể. Trong JMH GC profiler, metric thường được hiển thị là gc.alloc.rate.norm với đơn vị B/op.

Ví dụ:

- Benchmark A: 64 B/op.
- Benchmark B: 1,024 B/op.

Nếu cả hai thực hiện cùng một nghiệp vụ và có throughput tương đương, A tạo ít allocation hơn. Tuy nhiên, B có thể dùng object tạm thời giúp code đơn giản hoặc giảm CPU work; cần đánh giá toàn bộ kết quả và maintainability.

### 1.2. Allocation rate

Allocation rate là tổng byte được cấp phát trong một đơn vị thời gian:

~~~text
allocation rate = allocated bytes / elapsed time
~~~

Nếu biết allocation per operation và throughput:

~~~text
allocation rate (B/s) = B/op × ops/s
~~~

Ví dụ benchmark xử lý 50,000 ops/s và tạo 800 B/op:

~~~text
800 B/op × 50,000 ops/s = 40,000,000 B/s
                           ≈ 38.1 MiB/s
~~~

Đây là tốc độ tạo object bytes, không phải tốc độ tăng heap retained. Phần lớn object có thể chết nhanh và được thu gom.

### 1.3. Vì sao cần cả hai trục?

Giả sử một thay đổi giảm execution time 10% nhưng tăng allocation từ 100 B/op lên 2 KB/op. Với throughput cao, allocation rate có thể tăng đáng kể và tạo thêm GC work. Nếu service CPU-bound, thay đổi có thể vẫn có lợi; nếu service đã GC-bound hoặc heap headroom thấp, tail latency có thể xấu đi.

Không kết luận một thay đổi tốt chỉ từ ns/op hoặc ops/s. Đọc cùng B/op, allocation rate, GC time và latency distribution.

## 2. Heap allocation trong HotSpot ở mức cần thiết

Trong HotSpot, nhiều object nhỏ được cấp phát nhanh bằng cách lấy một vùng nhớ liên tiếp từ thread-local allocation buffer (TLAB). TLAB giúp giảm contention vì mỗi Java thread có vùng cấp phát riêng.

Đường fast path thường có thể được tối ưu thành thao tác kiểm tra top/end rồi tăng pointer. Khi TLAB hết chỗ hoặc allocation không phù hợp, thread có thể cần refill TLAB hoặc đi qua slow path do JVM quản lý.

Các chi tiết như TLAB sizing, object alignment, header size, compressed references và allocation paths phụ thuộc JDK, architecture và flags. Không dùng một con số cố định để suy ra mọi object đều có cùng overhead.

### 2.1. TLAB và fast allocation

Mô hình khái niệm:

~~~text
Thread A
  TLAB: [ object ][ object ][ free space ........ ]
                         ^
                         top

Thread B
  TLAB: [ object ][ free space .................. ]
           ^
           top
~~~

Mỗi thread thường cấp phát trong TLAB của chính nó mà không cần tranh chấp global heap pointer cho từng object. Khi TLAB không đủ chỗ, JVM có thể cấp một TLAB mới hoặc xử lý allocation theo đường khác.

### 2.2. Allocation không miễn phí

Ngay cả fast allocation cũng cần:

- Đảm bảo đủ vùng nhớ.
- Khởi tạo object memory theo yêu cầu của JVM.
- Ghi object header/metadata.
- Cập nhật allocation pointer.
- Có thể refill TLAB hoặc xử lý slow path.
- Cuối cùng thu gom object không còn sống.

Chi phí thực tế phụ thuộc object size, alignment, TLAB state, CPU cache, GC barriers, escape analysis và workload.

### 2.3. Object size không chỉ là field payload

Một object có kích thước heap lớn hơn tổng kích thước field do object header, alignment/padding và layout rules. Array có header và length metadata. Reference fields có thể chiếm số byte khác nhau tùy compressed oops và JVM configuration.

Vì vậy, không lấy sizeof của struct C hoặc cộng kích thước field Java để tính chính xác heap allocation. Dùng JOL hoặc heap/allocation profiler phù hợp nếu cần xem layout trên runtime cụ thể; xác nhận JDK, architecture và flags.

## 3. Escape analysis và scalar replacement

JIT compiler có thể phân tích object có thoát khỏi phạm vi method/thread hay không. Nếu object không escape và các điều kiện tối ưu cho phép, compiler có thể loại bỏ allocation bằng scalar replacement hoặc tối ưu object representation.

Ví dụ:

~~~java
final class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }
}

int distanceSquared(int x, int y) {
    Point point = new Point(x, y);
    return point.x * point.x + point.y * point.y;
}
~~~

Trong một context đã được tối ưu, JIT có thể không tạo object Point trên heap mà thay các field bằng scalar values. Đây là quyết định phụ thuộc compilation context và JDK; không được giả định chắc chắn.

### 3.1. Benchmark có thể không đo allocation mà source gợi ý

Nếu benchmark tạo object rồi chỉ đọc một vài field, JIT có thể loại bỏ object. Source code có new không chứng minh runtime thực sự cấp phát object đó.

Hãy xem gc.alloc.rate.norm hoặc allocation profile để xác nhận. Đừng vô hiệu hóa mọi tối ưu JIT chỉ để buộc object được cấp phát nếu production cũng được hưởng tối ưu đó.

### 3.2. Escape analysis không phải pooling

Scalar replacement có thể loại bỏ object allocation trong compiled code. Object pooling giữ object thật trong memory và tái sử dụng nó. Hai kỹ thuật khác nhau:

- Scalar replacement là tối ưu compiler, không cần quản lý object lifecycle bằng application code.
- Pooling là thiết kế application/library, cần quản lý ownership, concurrency, reset state và retention.

Không thêm pool chỉ vì source có nhiều new; trước hết đo allocation sau JIT.

## 4. Chọn đúng cách đo

Đo performance có nhiều cấp độ. Chọn công cụ theo câu hỏi:

| Mục tiêu | Công cụ/phương pháp phù hợp |
|---|---|
| So sánh một method/operation ở mức microbenchmark | JMH |
| Đo allocation bytes/op trong benchmark | JMH -prof gc |
| Tìm class/method tạo allocation trong ứng dụng đang chạy | JFR allocation events hoặc allocation profiler |
| Đo request latency/throughput end-to-end | Load test và service metrics |
| Tìm retained objects sau GC | Heap histogram/dump |
| Xem GC pause/cycle và heap before/after | GC unified logging |
| Xem native memory | NMT và OS/container metrics; NMT không đo từng Java object |

Một microbenchmark trả lời câu hỏi nhỏ trong điều kiện được kiểm soát. Nó không thay thế load test trên ứng dụng đầy đủ, vì production còn network, database, queueing, contention và traffic distribution.

## 5. JMH: công cụ chuẩn cho JVM microbenchmark

JMH (Java Microbenchmark Harness) được thiết kế để giảm các sai lầm phổ biến khi đo code JVM: warm-up, JIT compilation, dead-code elimination, constant folding, loop unrolling và harness overhead.

JMH chạy benchmark trong các fork JVM riêng, có warm-up và measurement iterations. Kết quả cần được đọc theo mode và đơn vị đã chọn.

### 5.1. Các benchmark modes

| Mode | Cách đo | Khi hữu ích |
|---|---|---|
| Throughput | Số operation trong một đơn vị thời gian. | So sánh thông lượng của operation. |
| AverageTime | Thời gian trung bình mỗi operation. | So sánh average execution time. |
| SampleTime | Lấy mẫu thời gian operation và phân bố. | Quan sát phân bố latency trong harness. |
| SingleShotTime | Đo một lần chạy/iteration theo cấu hình. | Một số tác vụ cold/single execution; cần thiết kế cẩn thận. |
| All | Chạy các modes được JMH hỗ trợ theo cấu hình. | Khảo sát, nhưng tốn thời gian và cần diễn giải riêng từng mode. |

SampleTime của JMH không tương đương p99 latency của HTTP service. Service-level latency còn gồm queueing, scheduling, network và downstream waits.

### 5.2. Cấu trúc benchmark tối thiểu

~~~java
import org.openjdk.jmh.annotations.*;
import java.util.concurrent.TimeUnit;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class ArithmeticBenchmark {

    @Benchmark
    public int add() {
        return 100 + 200;
    }
}
~~~

Đây là ví dụ minh họa cấu trúc. Benchmark thực tế cần có input phù hợp và tránh để compiler biến phép tính thành constant không đại diện cho workload cần đo.

### 5.3. Warm-up

JVM khởi đầu có thể chạy bytecode trong interpreter, sau đó biên dịch một số method qua các mức JIT. Warm-up cho phép runtime đạt trạng thái gần steady-state trước khi lấy số đo chính.

Warm-up cần đủ để:

- Code paths quan trọng được thực thi.
- JIT có cơ hội compile hot methods.
- Runtime/GC đạt trạng thái phù hợp với benchmark.
- Các cache/data structures được khởi tạo theo kịch bản.

Không chọn số warm-up iterations chỉ theo thói quen. Quan sát compilation và độ ổn định của kết quả. Với cold-start benchmark, cần đo cold-start có chủ đích và không trộn với steady-state benchmark.

### 5.4. Measurement iterations

Measurement iterations là khoảng JMH thu thập số đo. Dùng nhiều iterations để xem độ biến thiên và tránh kết luận từ một mẫu. Nếu kết quả tăng/giảm liên tục qua các iterations, benchmark có thể chưa ổn định hoặc workload đang thay đổi.

### 5.5. Forks

Fork tạo JVM process riêng cho benchmark. Nhiều forks giúp giảm ảnh hưởng của trạng thái JVM trước đó, profile contamination và compilation history.

Không nên mặc định một fork đủ cho mọi benchmark. Ngược lại, benchmark rất tốn tài nguyên có thể cần cân đối số forks và thời gian chạy.

## 6. Viết benchmark đo allocation

### 6.1. Benchmark tạo object và trả kết quả

JMH harness sẽ tiêu thụ giá trị trả về của benchmark, giúp tránh dead-code elimination đơn giản:

~~~java
import org.openjdk.jmh.annotations.*;
import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class PayloadAllocationBenchmark {

    @Param({"64", "256", "1024"})
    public int size;

    @Benchmark
    public byte[] allocatePayload() {
        return new byte[size];
    }
}
~~~

Benchmark này đo operation tạo một byte array và trả nó cho harness. Param giúp khảo sát nhiều kích thước. Đo với -prof gc để xác nhận bytes/op thay vì chỉ nhìn source.

### 6.2. Benchmark reuse buffer

~~~java
import org.openjdk.jmh.annotations.*;
import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class BufferReuseBenchmark {

    private byte[] buffer;
    private int cursor;

    @Setup(Level.Trial)
    public void setup() {
        buffer = new byte[1024];
    }

    @Benchmark
    public int reuseBuffer() {
        cursor = (cursor + 1) % buffer.length;
        buffer[cursor] = (byte) (buffer[cursor] + 1);
        return buffer[cursor];
    }
}
~~~

Ở đây buffer được cấp phát trong setup ngoài vùng đo. Benchmark đo operation reuse. Tuy nhiên đây không phải so sánh công bằng cho mọi production workload: reuse buffer có thể cần reset, synchronization, ownership transfer hoặc copy dữ liệu mà ví dụ chưa tính đến.

### 6.3. So sánh phải giữ cùng semantics

Khi so allocation mới với reuse:

- Hai phương án phải thực hiện cùng công việc có ý nghĩa.
- Tính cả reset/copy/validation cần thiết.
- Xem ảnh hưởng concurrency và thread safety.
- Đảm bảo object không bị chia sẻ sai giữa threads.
- Đo allocation và execution time cùng lúc.

Không so một method chỉ tạo buffer với method khác vừa tạo, reset, validate và xử lý payload rồi kết luận reuse chậm hơn.

### 6.4. State scope

| Scope | Ý nghĩa | Dùng khi |
|---|---|---|
| Scope.Thread | Mỗi benchmark thread có state riêng. | Tránh contention ngoài ý muốn, đo per-thread behavior. |
| Scope.Benchmark | Các benchmark threads chia sẻ một state. | Đo shared object, contention hoặc concurrent data structure. |
| Scope.Group | State dùng chung trong một benchmark group. | Mô hình producer/consumer hoặc nhóm threads có vai trò khác nhau. |

Scope ảnh hưởng cả correctness lẫn kết quả. Một benchmark Scope.Benchmark có thể đo lock contention thay vì allocation path thuần nếu nhiều threads cập nhật cùng state.

## 7. Chạy JMH và đọc GC profiler

Sau khi project đã cấu hình JMH dependency và benchmark runner, chạy ví dụ:

~~~bash
java -jar target/benchmarks.jar '.*PayloadAllocationBenchmark.*' \
  -wi 5 -i 8 -f 3 -prof gc
~~~

Các option:

- -wi 5: 5 warm-up iterations.
- -i 8: 8 measurement iterations.
- -f 3: 3 JVM forks.
- -prof gc: thu thập GC/allocation metrics nếu profiler/runtime hỗ trợ.

Có thể lưu kết quả:

~~~bash
java -jar target/benchmarks.jar '.*PayloadAllocationBenchmark.*' \
  -wi 5 -i 8 -f 3 -prof gc -rf json -rff allocation-results.json
~~~

Tên file, benchmark pattern và build layout tùy project. Chạy java -jar ... -h để xem option của JMH version đang dùng.

### 7.1. Các metric GC profiler thường gặp

| Metric | Ý nghĩa |
|---|---|
| gc.alloc.rate | Tốc độ allocation trung bình theo thời gian, thường hiển thị MB/s. |
| gc.alloc.rate.norm | Allocation được chuẩn hóa theo operation, thường là B/op. |
| gc.count | Số collection trong cửa sổ đo theo collector/runtime profiler. |
| gc.time | Tổng thời gian GC được ghi trong cửa sổ đo. |
| gc.churn.* | Một số phiên bản profiler có thể cung cấp churn theo generation. |

Các tên/đơn vị cụ thể phụ thuộc JMH, JDK và GC profiler. Đọc output thực tế và tài liệu của phiên bản đang chạy.

### 7.2. Ví dụ kết quả minh họa

| Benchmark | Average time | Throughput tương đương gần đúng | B/op | Allocation rate |
|---|---:|---:|---:|---:|
| allocate64 | 80 ns/op | 12.5 M ops/s | 80 B/op | khoảng 1.0 GB/s |
| allocate1024 | 150 ns/op | 6.67 M ops/s | 1,040 B/op | khoảng 6.9 GB/s |
| reuse1024 | 12 ns/op | 83.3 M ops/s | gần 0 B/op | gần 0 trong phần operation |

Đây là số giả lập để luyện cách đọc, không phải benchmark thực tế hay kết quả dự đoán cho mọi JVM. Throughput tương đương từ average time chỉ đúng gần đúng trong điều kiện một operation tuần tự; benchmark concurrency có thể có quan hệ khác.

### 7.3. Vì sao gc.alloc.rate.norm có thể khác kích thước payload?

Nếu benchmark tạo new byte[1024], B/op có thể lớn hơn 1,024 do array header/alignment. Ngoài ra có thể có allocation từ harness, boxing, iterator hoặc code benchmark. JIT optimization có thể làm allocation biến mất hoặc thay đổi.

Đừng đòi B/op phải bằng payload length. Hãy so delta giữa các benchmark và kiểm tra allocation profile.

## 8. Tránh benchmark sai

### 8.1. Không dùng vòng lặp tự viết để thay JMH

Mẫu dễ sai:

~~~java
long start = System.nanoTime();
for (int i = 0; i < 1_000_000; i++) {
    work();
}
long elapsed = System.nanoTime() - start;
~~~

Một loop lớn có thể bị JIT unroll, vectorize, hoist hoặc tối ưu khác với một operation thực tế. Nó cũng không kiểm soát warm-up, forks, dead-code elimination và environment noise. Dùng JMH cho microbenchmark.

### 8.2. Không để kết quả bị loại bỏ

Nếu benchmark tính toán nhưng không dùng kết quả, JIT có thể xóa công việc. Trả kết quả từ benchmark hoặc dùng Blackhole:

~~~java
@Benchmark
public void calculate(Blackhole blackhole) {
    blackhole.consume(compute());
}
~~~

Không dùng Blackhole một cách máy móc nếu benchmark có thể trả kết quả tự nhiên. Harness có thể tiêu thụ return value.

### 8.3. Tránh constant folding

Nếu input là constant và output có thể tính trước, JIT có thể thay computation bằng hằng số. Dùng state và Param phù hợp để mô phỏng dữ liệu biến thiên. Nhưng không tạo randomness nặng trong vùng đo nếu production không làm vậy.

### 8.4. Tránh setup nằm trong vùng đo khi không cần

Khởi tạo dữ liệu lớn trong Setup(Level.Trial) nếu đó là precondition ngoài operation cần đo. Nếu initialization là một phần của use case, hãy đo riêng một benchmark setup/cold-start có mục đích.

Setup(Level.Invocation) chạy trước mỗi invocation và có overhead đáng kể; chỉ dùng khi semantics yêu cầu và hiểu rõ cách JMH tính thời gian. Không đặt công việc nặng vào đó rồi mặc định nó miễn phí.

### 8.5. Không gọi System.gc() để làm sạch giữa mỗi operation

System.gc() có thể tạo collection không đại diện cho production, làm thay đổi heap state và gây pause lớn. Để JMH và GC chạy theo workload; nếu cần khảo sát một kịch bản full-GC, thiết kế benchmark riêng và ghi rõ đó là kịch bản đặc biệt.

### 8.6. Không benchmark một lần rồi kết luận

Kết quả chịu ảnh hưởng của:

- JIT warm-up và compilation state.
- CPU frequency scaling/turbo.
- Thermal throttling.
- Container CPU quota.
- Background processes và noisy neighbors.
- GC state, heap sizing và collector.
- Memory bandwidth/cache effects.
- Fork count và iteration duration.

Chạy nhiều forks, xem variance/error và lặp lại trên môi trường kiểm soát. Nếu kết quả chồng lấn trong sai số, không tuyên bố cải thiện rõ ràng.

## 9. Allocation profiling bằng JFR

JFR (Java Flight Recorder) giúp quan sát allocation trong ứng dụng đang chạy hoặc trong benchmark. Nó có thể ghi các event allocation, GC, thread, CPU và runtime activity tùy JDK/profile.

### 9.1. Ghi một recording

~~~bash
jcmd <pid> JFR.start name=allocation settings=profile duration=120s filename=allocation.jfr
jfr summary allocation.jfr
jfr metadata allocation.jfr
~~~

settings=profile là profile tổng quát; production nên chọn settings phù hợp overhead và nhu cầu. Xem metadata để biết event nào có trong recording và field names trên JDK đó.

### 9.2. Các event allocation

Một số JDK có event như:

- jdk.ObjectAllocationInNewTLAB: allocation liên quan việc cấp phát/refill TLAB theo event semantics của JDK.
- jdk.ObjectAllocationOutsideTLAB: allocation ngoài TLAB.
- jdk.ObjectAllocationSample: sampled allocation event trên các runtime hỗ trợ.
- jdk.ThreadAllocationStatistics: thống kê allocation theo thread nếu được cung cấp/bật.

Event set, tên và field có thể thay đổi theo JDK. Một số allocation events được sample hoặc phát sinh theo điều kiện; recording không nhất thiết liệt kê từng object được cấp phát.

### 9.3. Dùng JFR để tìm allocation hot spots

Khi phân tích, nhóm theo:

- Class được cấp phát.
- Allocation stack trace/call site.
- Thread.
- Thời gian hoặc workload phase.
- Tổng bytes/count nếu event cung cấp hoặc tool tính được.

Ví dụ giả thuyết:

- byte[] lớn xuất hiện trong parser.
- String và backing arrays tăng do format/logging.
- HashMap$Node tăng do tạo map tạm.
- Boxing wrappers tăng do chuyển primitive sang object.
- Buffer objects tăng do copy payload giữa các layers.

Không chỉ xem class name; stack trace giúp tìm call site tạo allocation. Một class được allocate nhiều có thể hoàn toàn hợp lý nếu mỗi instance nhỏ và chết nhanh.

### 9.4. JFR sampling và giới hạn

Allocation sampling giảm overhead so với ghi mọi allocation, nhưng số liệu là mẫu và có thể cần weighting/interpretation. Không lấy số event sample làm số object chính xác nếu event semantics không bảo đảm điều đó.

Nếu cần bytes/op chính xác trong benchmark nhỏ, dùng JMH GC profiler. Nếu cần tìm hot allocation paths trong production, JFR thường phù hợp hơn. Chọn mức recording và thời lượng theo overhead budget.

## 10. Allocation rate, GC và retained heap

Ba khái niệm cần phân biệt:

| Khái niệm | Mô tả | Công cụ quan sát |
|---|---|---|
| Allocation rate | Byte được tạo ra theo thời gian. | JMH GC profiler, JFR allocation events, allocation profiler. |
| GC activity | Collection count, pause/cycle time, reclaimed bytes. | GC logs, JFR GC events. |
| Retained/live heap | Object còn reachable và giữ memory sau collection. | Heap histogram/dump, dominator tree, post-GC metrics. |

### 10.1. Allocation cao nhưng live set thấp

Một parser có thể tạo nhiều object tạm như token, StringBuilder, byte arrays rồi bỏ chúng sau mỗi request. Allocation rate cao nhưng post-GC live set ổn định.

Đây không tự động là leak. Nó có thể làm tăng GC frequency và CPU usage, nhưng cần đo tác động tới throughput/latency trước khi tối ưu.

### 10.2. Allocation thấp nhưng live set tăng

Một cache có thể tạo ít object mới nhưng giữ object lâu hơn qua map/static references. Allocation rate thấp không loại trừ memory leak hoặc retention growth.

### 10.3. GC reclaim không bằng allocation

Trong một cửa sổ thời gian, bytes allocated có thể lớn hơn nhiều so với heap capacity vì object chết được reclaim và vùng nhớ tái sử dụng. Heap không cần tăng tương ứng với tổng bytes đã allocate.

### 10.4. Native memory là một miền khác

JMH GC profiler đo Java heap allocation theo khả năng của profiler. Direct buffers, JNI malloc, native library allocations, thread stacks và metaspace cần công cụ khác. NMT theo dõi một số nhóm native memory của HotSpot nhưng không phải profiler tổng quát cho mọi allocator trong native libraries.

## 11. Tính allocation budget cho workload

Allocation per operation có thể được dùng để ước lượng allocation budget theo traffic.

Ví dụ service có:

- 12,000 requests/s.
- 3.5 KB allocation/request.

Allocation rate xấp xỉ:

~~~text
12,000 × 3.5 KB = 42,000 KB/s ≈ 41 MiB/s
~~~

Nếu traffic tăng gấp đôi và behavior không đổi, allocation rate cũng tăng gần gấp đôi. Đây là ước lượng ban đầu; request mix, cache hits, payload sizes và concurrency có thể làm B/op thay đổi.

### 11.1. Allocation budget không phải heap size

Heap size được chọn theo live set, allocation bursts, GC behavior, latency objective và headroom. Không đặt Xmx bằng allocation rate nhân một số giây. Allocation bytes liên tục được tái sử dụng sau GC; heap cần đủ chứa live objects, allocation buffers và working headroom.

### 11.2. Ước lượng GC pressure

Allocation rate cao có thể làm young collections thường xuyên hơn. Nhưng GC cost còn phụ thuộc:

- Object lifetime distribution.
- Tỷ lệ object sống sót.
- Object size/graph shape.
- Collector và heap configuration.
- CPU capacity và container throttling.
- Concurrent workload và memory bandwidth.

Hai workload có cùng MB/s allocation có thể có GC cost rất khác nhau nếu một workload tạo object chết nhanh còn workload kia giữ nhiều object sống qua nhiều collections.

## 12. Concurrency và allocation

Allocation thường rẻ trong TLAB nhưng throughput allocation không luôn tăng tuyến tính theo thread count. Khi concurrency tăng:

- Mỗi thread có thể cần TLAB riêng.
- TLAB refill frequency có thể tăng.
- Heap pressure và GC work tăng.
- Shared caches/pools có thể gây contention.
- CPU quota hoặc memory bandwidth có thể trở thành bottleneck.

### 12.1. Benchmark per-thread và shared-state

Scope.Thread giúp mỗi benchmark thread có state riêng. Nó hữu ích khi đo allocation path không có contention trên shared state.

Scope.Benchmark mô phỏng shared state. Nếu nhiều threads cùng mutate object, kết quả có thể phản ánh lock/cache-line contention thay vì allocation cost thuần.

### 12.2. Allocation rate theo concurrency

Khi tăng JMH threads, throughput có thể tăng nhưng B/op gần như không đổi. Khi đó allocation rate tổng tăng do ops/s tăng.

Ví dụ:

| Threads | Throughput | B/op | Allocation rate |
|---:|---:|---:|---:|
| 1 | 100k ops/s | 500 B/op | 50 MB/s |
| 2 | 180k ops/s | 500 B/op | 90 MB/s |
| 4 | 300k ops/s | 500 B/op | 150 MB/s |

Số liệu giả lập. Nếu ở 8 threads throughput chỉ tăng nhẹ nhưng throttling/GC time tăng, hệ thống có thể đã chạm CPU hoặc memory bandwidth limit.

### 12.3. Đừng dùng JMH để giả lập toàn bộ service concurrency

JMH đo operation ở harness. Để đo request queueing, network, connection pools và p99 end-to-end, dùng load test hoặc production traffic replay có kiểm soát. Có thể dùng cả hai: JMH xác định cost nhỏ; load test xác nhận hiệu quả ở cấp hệ thống.

## 13. Object pooling và reuse: khi nào có lợi?

Object pooling có thể giảm allocation cho resource đắt tiền hoặc có lifecycle đặc biệt, nhưng pooling object nhỏ thường không tự động nhanh hơn allocation mới trên JVM.

### 13.1. Chi phí của pool

- Acquire/release synchronization.
- Queue hoặc free-list management.
- Reset state và xóa dữ liệu cũ.
- Retention memory khi pool giữ object rảnh.
- Contention khi nhiều threads dùng chung pool.
- Ownership bugs và use-after-return.
- Pool sizing và eviction policy.

Một object mới có thể được cấp phát rất nhanh trong TLAB. Pool có thể làm giảm B/op nhưng tăng execution time hoặc retained heap.

### 13.2. Khi pooling thường hợp lý

- Connection/socket/file handles có chi phí tạo và teardown lớn.
- Buffer lớn cần reuse có kiểm soát.
- Native resources có allocation/free đắt và ownership rõ ràng.
- Library đã cung cấp pool được thiết kế/benchmark cho workload.

### 13.3. Khi reuse object nhỏ có thể phản tác dụng

Object nhỏ, ngắn hạn và thread-confined thường phù hợp với generational GC. Pooling có thể kéo dài lifetime, tăng old-generation retention và thêm synchronization.

Đo cả B/op, ns/op, throughput, GC và retained heap trước khi quyết định.

## 14. Đo trong production mà không làm sai hệ thống

Microbenchmark giúp hiểu operation nhỏ; production profiling xác nhận workload thật. Chọn công cụ và thời lượng phù hợp với overhead budget.

### 14.1. JFR

JFR có thể ghi allocation, GC, CPU, thread, lock và I/O events. Bắt đầu với profile phù hợp, recording có giới hạn thời gian và xem metadata trước khi phân tích.

### 14.2. Allocation profiler

Các profiler như async-profiler có thể hỗ trợ allocation profiling trên các nền tảng/runtime phù hợp. Chọn mode/option theo phiên bản tool; xác nhận overhead và sampling semantics. Không trộn kết quả của profiler khác nhau mà không hiểu cách chúng tính bytes/count.

### 14.3. GC logs

Trên HotSpot JDK 9+, có thể bật unified logging:

~~~bash
java -Xlog:gc*=info:file=logs/gc.log:time,uptime,level,tags -jar app.jar
~~~

Khi cần phase detail:

~~~bash
java -Xlog:gc*=info,gc+phases=debug,gc+heap=debug:file=logs/gc-detail.log:time,uptime,level,tags -jar app.jar
~~~

Kiểm tra tags bằng java -Xlog:help. JDK 8 dùng legacy GC logging flags; cú pháp unified logging không áp dụng cho runtime đó.

### 14.4. Correlate với application metrics

Ghép allocation/GC evidence với:

- Request rate và request mix.
- p50/p95/p99 latency.
- Throughput và error rate.
- Queue depth/time-in-queue.
- CPU usage và throttling.
- Heap used/committed và post-GC occupancy.
- Thread count và pool saturation.

Một allocation hot spot chỉ quan trọng khi có ảnh hưởng đo được tới mục tiêu sản phẩm hoặc tài nguyên vận hành.

## 15. Thiết kế benchmark so sánh trước và sau

Một benchmark hữu ích cần có hypothesis và một biến chính được thay đổi.

### 15.1. Ví dụ hypothesis

“Thay cách ghép String trong parser sẽ giảm allocation từ 1.8 KB/op xuống dưới 1 KB/op mà không làm tăng average time hoặc p99 của service.”

Hypothesis này có:

- Metric allocation: B/op.
- Metric execution: ns/op hoặc throughput.
- Metric hệ thống: p99 latency.
- Điều kiện workload: cùng input distribution.

### 15.2. Baseline và candidate

Giữ nguyên:

- JDK vendor/version và flags.
- CPU/OS/container quota.
- Heap size/collector.
- Input data và benchmark state.
- Warm-up/measurement/forks.
- Concurrency.

Chỉ thay đổi phần implementation đang kiểm tra. Nếu đổi nhiều thứ cùng lúc, khó xác định nguyên nhân cải thiện hoặc regression.

### 15.3. Báo cáo sai số

Ghi mean/error hoặc confidence interval do JMH cung cấp, variance giữa forks và các điều kiện chạy. Nếu chênh lệch nhỏ hơn noise, hãy nói kết quả chưa phân biệt được thay vì khẳng định nhanh hơn.

### 15.4. Không chỉ tối ưu B/op

Candidate có thể giảm B/op nhưng tăng CPU time do copy hoặc reset. Candidate khác có thể tăng allocation nhẹ nhưng giảm lock contention và cải thiện throughput. Quyết định dựa trên mục tiêu: latency, throughput, CPU budget, GC headroom và code complexity.

## 16. Quy trình đo allocation cùng execution performance

1. **Xác định operation:** mô tả input/output và workload distribution.
2. **Chọn execution metric:** average time, throughput hoặc sample time.
3. **Chọn allocation metric:** B/op và bytes/second.
4. **Thiết kế JMH state:** chọn Scope.Thread/Benchmark/Group theo semantics.
5. **Đặt warm-up/measurement/forks:** đủ để quan sát ổn định và JIT compilation.
6. **Tránh benchmark artifacts:** dead-code elimination, constant folding, loop distortion và setup leakage.
7. **Chạy GC profiler:** ghi B/op, allocation rate, GC count/time.
8. **Kiểm tra JIT effects:** xác nhận object có bị scalar-replaced hoặc tối ưu khác.
9. **Profile allocation hot spots:** dùng JFR hoặc allocation profiler trong workload đại diện.
10. **Đối chiếu GC/heap:** phân biệt allocation rate với retained/live heap.
11. **Đo concurrency:** xem throughput scaling, B/op và quota/CPU pressure.
12. **Xác nhận end-to-end:** chạy load test hoặc canary để đo p95/p99 và error rate.
13. **Báo cáo giới hạn:** ghi runtime, hardware, flags, input, forks và sai số.
14. **Quyết định theo trade-off:** tối ưu allocation khi có bằng chứng nó ảnh hưởng mục tiêu.

## 17. Ví dụ phân tích kết quả

Giả sử một parser có hai phiên bản:

| Metric | Baseline | Candidate |
|---|---:|---:|
| Average time | 2.4 µs/op | 2.2 µs/op |
| Throughput | 416k ops/s | 455k ops/s |
| Allocation | 2.4 KB/op | 1.1 KB/op |
| GC time trong benchmark window | 120 ms | 70 ms |
| Post-GC live heap | Gần như ổn định | Gần như ổn định |

Các số trên là ví dụ giả lập. Candidate có dấu hiệu tốt hơn ở cả execution time và allocation. Nhưng cần hỏi:

1. Nhiều forks có cho kết quả cùng chiều không?
2. JMH error/variance có nhỏ hơn chênh lệch không?
3. Input mix có giống production không?
4. Allocation profiler có xác nhận call site giảm allocation không?
5. Load test có cải thiện p95/p99 không?
6. Có thay đổi CPU quota, heap hoặc JDK giữa hai lần chạy không?

Nếu load test không cải thiện latency, có thể parser không phải bottleneck end-to-end hoặc downstream dominates. Nếu throughput tăng nhưng p99 xấu đi do concurrency/queueing, cần đánh giá lại.

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Heap usage thấp nghĩa allocation rate thấp. | Live heap và allocation rate là hai đại lượng khác nhau. |
| Source có new nghĩa object chắc chắn được allocate. | JIT có thể loại bỏ allocation bằng escape analysis/scalar replacement. |
| B/op bằng payload size. | Object header, array header, alignment và các allocation phụ có thể làm số lớn hơn. |
| Giảm B/op luôn làm code nhanh hơn. | Reuse/reset/pooling có thể tăng CPU hoặc contention. |
| JMH average time là p99 HTTP latency. | JMH microbenchmark không mô hình hóa đầy đủ queueing/network/downstream. |
| Một fork đủ cho mọi benchmark. | Nhiều forks giúp giảm ảnh hưởng compilation/profile state. |
| Gọi System.gc() trước mỗi iteration làm kết quả chuẩn hơn. | Nó tạo workload GC nhân tạo và có thể làm méo kết quả. |
| JFR allocation samples đếm chính xác mọi object. | Event có thể được sample; đọc semantics và metadata. |
| NMT đo allocation của từng Java object. | NMT theo dõi một số nhóm native memory của HotSpot, không phải Java object profiler. |
| Allocation rate cao chứng minh memory leak. | Object có thể chết nhanh; cần heap retention evidence để tìm leak. |
| Retained heap ổn định nghĩa không có GC pressure. | Allocation churn vẫn có thể cao dù live set ổn định. |
| Benchmark reuse và allocate có thể dùng input khác nhau. | Phải giữ semantics/workload tương đương để so sánh có ý nghĩa. |

## 19. Checklist review benchmark

- Benchmark có đo đúng operation của menu topic không?
- Có tách execution metrics và allocation metrics không?
- JMH version, JDK vendor/version và flags đã được ghi lại chưa?
- Có warm-up, measurement iterations và forks phù hợp không?
- State scope có phản ánh đúng concurrency cần đo không?
- Kết quả có được tiêu thụ để tránh dead-code elimination không?
- Input có biến thiên phù hợp để tránh constant folding không?
- Setup có bị tính nhầm vào operation không?
- Có dùng -prof gc để xác nhận B/op và allocation rate không?
- Có xem JIT/escape analysis có thể loại bỏ allocation không?
- Có profile allocation hot spots trên workload đại diện không?
- Có phân biệt allocation rate với live/retained heap không?
- Có ghép GC count/time và application latency không?
- Có kiểm soát CPU quota, CPU throttling và background load không?
- Có nhiều forks/lần chạy và báo sai số không?
- Candidate có giữ cùng semantics với baseline không?
- Có xác nhận bằng load test/canary trước khi triển khai không?

## 20. Bài thực hành: đo cấp phát và thời gian của parser nhỏ

Mục tiêu là so sánh một implementation tạo nhiều object tạm với implementation giảm allocation, đồng thời giữ nguyên kết quả xử lý.

### 20.1. Tạo benchmark project

Tạo project JMH theo hướng dẫn của JMH version đang dùng. Thêm benchmark source vào source set tương ứng và tạo executable benchmark JAR. Không đưa benchmark harness vào production artifact.

### 20.2. Xác định workload

Chọn một tập input có:

- Payload nhỏ, vừa và lớn.
- ASCII và Unicode nếu parser xử lý text.
- Input hợp lệ và trường hợp biên theo use case.
- Distribution gần với traffic thật.

Không chỉ dùng một chuỗi constant nếu production nhận dữ liệu đa dạng.

### 20.3. Viết hai benchmark

Một benchmark có thể dùng implementation baseline, benchmark còn lại dùng candidate. Cả hai phải trả cùng output hoặc consume cùng kết quả và dùng cùng input state.

~~~java
import org.openjdk.jmh.annotations.*;
import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class ParserBenchmark {

    @Param({"small", "medium", "large"})
    public String profile;

    private String input;
    private final Parser parser = new Parser();

    @Setup(Level.Trial)
    public void setup() {
        input = InputFixtures.forProfile(profile);
    }

    @Benchmark
    public Parsed baseline() {
        return parser.parseWithTemporaryObjects(input);
    }

    @Benchmark
    public Parsed candidate() {
        return parser.parseWithFewerAllocations(input);
    }
}
~~~

Parser, Parsed và InputFixtures là các lớp giả định của bài thực hành. Trong project thật, kiểm tra hai method trả cùng semantics và parser có thread-safety phù hợp với Scope.Thread.

### 20.4. Chạy với GC profiler

~~~bash
java -jar target/benchmarks.jar '.*ParserBenchmark.*' \
  -wi 5 -i 8 -f 3 -prof gc -rf json -rff parser-results.json
~~~

Ghi lại average time, throughput nếu chạy mode throughput, gc.alloc.rate.norm, gc.alloc.rate, gc.count và gc.time.

### 20.5. Profile allocation hot spots

Chạy workload đại diện trong một recording JFR hoặc allocation profiler. Xác định class và call sites tạo object nhiều nhất. Kiểm tra xem allocation đến từ parser, input conversion, logging, collection growth hay framework.

### 20.6. So sánh và báo cáo

Viết báo cáo gồm:

- Hypothesis.
- JDK/OS/CPU/container limits.
- Heap/GC flags.
- JMH warm-up, measurement và forks.
- Input profiles.
- Execution metrics.
- Allocation metrics.
- GC metrics.
- Sai số/variance.
- Kết quả load test nếu có.
- Trade-offs và giới hạn.

Không đưa ra kết luận nếu candidate chỉ nhanh hơn trong một fork hoặc input không đại diện.

## 21. Tự kiểm tra

**Tình huống 1:** Benchmark có throughput 100,000 ops/s và allocation 600 B/op. Allocation rate xấp xỉ bao nhiêu?

**Gợi ý:** 60,000,000 B/s, tương đương khoảng 57.2 MiB/s.

**Tình huống 2:** Heap used sau GC ổn định nhưng JMH/JFR cho thấy allocation rate cao. Có mâu thuẫn không?

**Gợi ý:** Không. Object được tạo rồi chết nhanh và được reclaim; live set ổn định vẫn có thể đi kèm allocation churn cao.

**Tình huống 3:** Source tạo new Point(...) nhưng JMH báo gần 0 B/op. Có thể do đâu?

**Gợi ý:** JIT có thể tối ưu object bằng escape analysis/scalar replacement nếu object không escape và context cho phép.

**Tình huống 4:** Candidate giảm B/op nhưng average time tăng. Có nên chọn candidate không?

**Gợi ý:** Chưa thể quyết định. Xem mục tiêu latency/throughput, GC pressure, CPU budget, retained memory và end-to-end behavior.

**Tình huống 5:** JFR chỉ có một số allocation samples. Có thể kết luận đó là toàn bộ allocations không?

**Gợi ý:** Không. Event có thể được sample; đọc metadata và semantics, dùng JMH GC profiler nếu cần B/op cho benchmark.

**Tình huống 6:** Vì sao không nên gọi System.gc() giữa mỗi benchmark iteration?

**Gợi ý:** Nó tạo collection nhân tạo, làm thay đổi heap/GC behavior và không phản ánh workload production.

**Tình huống 7:** Một pool làm B/op giảm nhưng throughput cũng giảm. Nguyên nhân có thể là gì?

**Gợi ý:** Acquire/release contention, reset cost, synchronization hoặc retained pool memory có thể lớn hơn chi phí TLAB allocation.

**Tình huống 8:** JMH average time cải thiện nhưng p99 service latency không đổi. Điều gì có thể giải thích?

**Gợi ý:** Operation được benchmark có thể không phải bottleneck; queueing, network, database, CPU throttling hoặc concurrency có thể chi phối end-to-end latency.

## Kết luận

Đo tốc độ cấp phát cùng hiệu năng thực thi đòi hỏi hai nhóm metric: thời gian/throughput của operation và lượng byte được cấp phát trên mỗi operation hoặc mỗi giây. JMH giúp đo microbenchmark có kiểm soát; -prof gc cung cấp B/op, allocation rate và GC metrics; JFR/allocation profiler giúp tìm class và call site tạo object trong workload thật. TLAB khiến nhiều allocation nhỏ rất nhanh, còn escape analysis có thể loại bỏ allocation mà source code biểu diễn. Vì vậy, phải xác nhận allocation thực tế thay vì suy ra từ số lần xuất hiện new. Allocation rate cao không đồng nghĩa live heap tăng; retained heap thấp cũng không loại trừ GC churn. So sánh allocate, reuse và pooling trên cùng semantics, cùng runtime và workload, rồi đối chiếu GC, CPU, latency distribution và load test trước khi chọn tối ưu. Một kết quả tốt cần cải thiện mục tiêu hệ thống mà không đánh đổi bằng contention, retention hoặc độ phức tạp không cần thiết.
