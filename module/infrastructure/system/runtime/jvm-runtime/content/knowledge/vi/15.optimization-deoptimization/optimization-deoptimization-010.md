# Đọc kết quả đo mà không suy diễn trực tiếp từ hình dạng mã nguồn

Hai đoạn Java có hình thức rất khác nhau có thể tạo ra hiệu năng gần như nhau sau khi JIT tối ưu. Ngược lại, hai đoạn mã nhìn gần giống nhau có thể chạy rất khác khi dữ liệu đầu vào, kiểu receiver, mức đồng thời hoặc trạng thái runtime thay đổi. Vì vậy, không thể kết luận một đoạn code nhanh hay chậm chỉ bằng cách nhìn số dòng, số vòng lặp, số lần gọi method hoặc việc có dùng collection, lambda và stream hay không.

Khi phân tích hiệu năng JVM, cần đi từ **hành vi quan sát được** đến **bằng chứng runtime**, rồi mới giải thích bằng cơ chế thực thi. Nguồn bằng chứng có thể gồm latency, throughput, CPU profile, allocation profile, GC log, JFR, compilation log và kết quả benchmark được thiết kế đúng. Bytecode và mã máy giúp giải thích điều gì đã xảy ra, nhưng chúng cũng cần được đặt trong đúng workload và trạng thái JVM.

Bài học này trình bày cách đọc kết quả đo một cách có căn cứ: phân biệt giả thuyết với kết luận, tránh các bẫy benchmark, hiểu ảnh hưởng của JIT và deoptimization, chọn công cụ theo câu hỏi, và kiểm chứng thay đổi bằng thí nghiệm có thể lặp lại.

## 1. Hình dạng source code không phải mô hình chi phí runtime

Source code mô tả ý định và cấu trúc logic. Runtime cost còn phụ thuộc compiler, JVM, dữ liệu, CPU, bộ nhớ, GC, thread scheduling và môi trường triển khai.

Ví dụ, một vòng lặp tường minh:

~~~java
long total = 0;
for (int i = 0; i < values.length; i++) {
    total += values[i];
}
~~~

và một lời gọi API:

~~~java
long total = Arrays.stream(values).asLongStream().sum();
~~~

có thể có chi phí khác nhau ở cold execution và steady state. JIT có thể inline một số method, loại bỏ abstraction hoặc tối ưu loop; nhưng không nên giả định mọi stream đều được tối ưu thành cùng mã máy với vòng lặp tường minh. Kết quả phải được đo trên JDK và workload mục tiêu.

Một số suy luận dễ mắc:

| Quan sát source | Suy luận vội vàng | Cách đánh giá đúng |
|---|---|---|
| Có nhiều method call | Chắc chắn nhiều call overhead | JIT có thể inline method |
| Có tạo object bằng `new` | Chắc chắn có heap allocation | Escape analysis/scalar replacement có thể loại allocation |
| Dùng lambda | Chắc chắn tạo object mỗi lần | Lambda có thể được tái sử dụng hoặc tối ưu; cần đo allocation thực tế |
| Dùng stream | Luôn chậm hơn loop | Phụ thuộc pipeline, dữ liệu, JIT và mức song song |
| Có `synchronized` | Luôn có lock contention | Lock có thể không tranh chấp hoặc được tối ưu |
| Có nhánh `if` | Branch luôn gây chậm | CPU dự đoán nhánh; profile và phân bố dữ liệu quyết định |
| Dùng collection tiện ích | Chắc chắn có nhiều allocation | Cần xem implementation, escape và call path |
| Code ngắn hơn | Chắc chắn nhanh hơn | Độ dài source không biểu thị số instruction hay cache miss |

Nguyên tắc: **source code tạo ra giả thuyết; số đo runtime kiểm chứng giả thuyết**.

## 2. Phân biệt câu hỏi đo lường

Trước khi chạy profiler hoặc benchmark, hãy xác định chính xác câu hỏi. “Đo hiệu năng” quá chung chung để chọn metric.

| Câu hỏi | Metric hoặc bằng chứng phù hợp |
|---|---|
| Một thao tác mất bao lâu? | Latency, thường kèm p50/p95/p99 |
| Hệ thống xử lý được bao nhiêu việc? | Throughput, ví dụ requests/s hoặc operations/s |
| CPU đang dành thời gian ở đâu? | CPU profile, execution samples, flame graph |
| Method nào tạo nhiều object? | Allocation profile, JFR allocation events |
| Object nào còn sống và ai giữ nó? | Heap dump, dominator tree, Path to GC Roots |
| GC ảnh hưởng pause và CPU ra sao? | GC log, JFR GC events |
| Thread đang chờ điều gì? | Thread dump, JFR monitor/park events |
| JIT đã biên dịch method nào? | Compilation log, JFR compilation events |
| Một thay đổi có cải thiện thật không? | A/B benchmark hoặc load test có baseline và lặp lại |

Không dùng một metric để trả lời câu hỏi khác. Ví dụ, CPU profile cho biết nơi tiêu thụ CPU, nhưng không trực tiếp cho biết object nào đang giữ heap. Heap histogram cho biết class nào có nhiều instance, nhưng không chỉ ra method đã tạo chúng.

## 3. Từ giả thuyết đến kết luận

Một phép đo tốt bắt đầu bằng giả thuyết có thể kiểm chứng:

> “Việc tạo chuỗi trung gian trong đường xử lý request làm tăng allocation rate và khiến young GC chạy thường xuyên.”

Giả thuyết này có thể kiểm tra bằng:

1. Đo allocation bytes/s trong workload đại diện.
2. Dùng JFR hoặc allocation profiler để xác định class và call path tạo object.
3. Đối chiếu GC log để xem tần suất collection và pause.
4. Thay đổi riêng cách tạo chuỗi.
5. Chạy lại cùng workload, so sánh allocation, GC, latency và throughput.

Nếu allocation giảm nhưng latency không đổi, kết quả vẫn có giá trị: allocation có thể không phải bottleneck hiện tại. Nếu latency cải thiện nhưng CPU tăng mạnh, cần đánh giá trade-off thay vì chỉ nhìn một con số.

### 3.1. Phân biệt ba mức phát biểu

- **Quan sát:** “p95 giảm từ 42 ms xuống 35 ms trong lần chạy này.”
- **Giải thích:** “CPU profile cho thấy thời gian ở parser giảm, phù hợp với thay đổi.”
- **Kết luận có điều kiện:** “Trong workload, JDK và môi trường đã thử, thay đổi làm p95 thấp hơn qua các lần lặp; cần xác nhận thêm dưới tải production.”

Không nên nhảy từ quan sát đơn lẻ sang kết luận nhân quả. Hai sự kiện xảy ra cùng lúc chưa chứng minh sự kiện này gây ra sự kiện kia.

## 4. JIT làm thay đổi mã thực thi so với source

HotSpot thường bắt đầu thực thi bytecode bằng interpreter, thu thập profiling và biên dịch các method nóng qua các tier. Mã máy có thể khác đáng kể với cách source được viết.

Các tối ưu thường gặp:

- **Inlining:** chèn thân method được gọi vào caller.
- **Constant folding:** tính trước biểu thức có giá trị không đổi.
- **Dead code elimination:** loại bỏ phép tính không ảnh hưởng kết quả quan sát được.
- **Loop optimizations:** biến đổi vòng lặp, loại kiểm tra dư thừa hoặc hoist biểu thức.
- **Escape analysis:** phân tích object có thoát khỏi phạm vi quan sát hay không.
- **Scalar replacement:** thay object không thoát bằng các giá trị field riêng lẻ khi điều kiện cho phép.
- **Register allocation:** giữ giá trị trong CPU register.
- **Devirtualization:** dùng profile và guard để tối ưu lời gọi đa hình.

~~~mermaid
flowchart TD
    A["Java source"] --> B["Compiler tạo bytecode"]
    B --> C["Interpreter và profiling"]
    C --> D["JIT tối ưu theo dữ liệu runtime"]
    D --> E["Mã máy"]
    E --> F["CPU thực thi"]
    F --> G{"Giả định profile còn đúng?"}
    G -- "Có" --> F
    G -- "Không" --> H["Guard failure / deoptimization"]
    H --> C
~~~

Sơ đồ mô tả chu trình thích nghi. Các chi tiết cụ thể phụ thuộc JVM implementation và phiên bản JDK.

### 4.1. Method call có thể biến mất khỏi đường thực thi

~~~java
static int square(int value) {
    return value * value;
}

static int calculate(int input) {
    return square(input) + 1;
}
~~~

JIT có thể inline `square` vào `calculate`. Khi đó, số lần gọi method ở source không tương ứng với số lần thực hiện một lệnh call trong mã máy. Một profiler có thể hiển thị stack frame đã inline hoặc quy thời gian về method theo metadata của compiler.

Đừng kết luận rằng method call overhead là bottleneck chỉ vì source có nhiều lời gọi. Hãy xem compilation/inlining log hoặc profile có hỗ trợ inline frame.

### 4.2. Object allocation có thể bị loại bỏ

~~~java
class Point {
    int x;
    int y;
}

static int distanceSquared() {
    Point point = new Point();
    point.x = 3;
    point.y = 4;
    return point.x * point.x + point.y * point.y;
}
~~~

Nếu JIT chứng minh object không thoát và không có hành vi quan sát nào yêu cầu nó tồn tại như một object riêng, compiler có thể scalar-replace object. Không nên đếm `new Point()` trong source rồi kết luận chắc chắn có một heap allocation.

Ngược lại, nếu object được trả về, lưu vào field sống lâu, truyền qua một đường không thể phân tích hoặc được dùng qua native boundary, allocation có thể vẫn cần thiết.

## 5. Deoptimization và profile thay đổi

JIT thường dùng giả định dựa trên profiling để tối ưu. Ví dụ, một call site ban đầu chỉ nhận receiver thuộc `FastParser`; compiler có thể inline implementation đó và đặt guard kiểm tra kiểu.

Nếu workload sau này truyền thêm `StrictParser`, giả định cũ có thể không còn đúng. JVM có thể deoptimize frame, tiếp tục bằng interpreter hoặc tier thấp hơn, thu thập profile mới và biên dịch lại.

Hệ quả khi đo:

- Một method có thể được biên dịch nhiều lần ở các tier khác nhau.
- Compiled code có thể trở thành not entrant hoặc bị thay thế.
- Hiệu năng có thể dao động khi profile thay đổi.
- Warm-up bằng một kiểu dữ liệu duy nhất có thể không đại diện cho production.

Nếu benchmark chỉ dùng một input cố định, JIT có thể tối ưu rất mạnh theo input đó. Kết quả nhanh không nhất thiết áp dụng cho dữ liệu đa dạng.

## 6. Các bẫy thường gặp trong microbenchmark

### 6.1. Dead code elimination

Nếu kết quả tính toán không được sử dụng, compiler có thể loại bỏ toàn bộ phép tính.

~~~java
@Benchmark
public void wrongBenchmark() {
    calculate(100);
}
~~~

Nếu kết quả của `calculate` không có side effect quan sát được, benchmark có nguy cơ đo ít công việc hơn dự kiến. Với JMH, trả kết quả hoặc tiêu thụ qua `Blackhole` để kết quả được quan sát:

~~~java
@Benchmark
public int benchmark() {
    return calculate(input);
}
~~~

### 6.2. Constant folding và constant propagation

Một benchmark luôn gọi:

~~~java
int result = calculate(10);
~~~

có thể cho phép compiler tính trước hoặc tối ưu dựa trên hằng số. Điều đó có thể hợp lệ nếu production luôn dùng 10, nhưng không đại diện cho workload có input thay đổi.

Sử dụng input đến từ state hoặc tham số benchmark. Đừng thêm random number generator vào phần đo nếu mục tiêu không phải đo random generation; nó sẽ tạo thêm chi phí và nhiễu.

### 6.3. Loop hoisting và phép đo lặp sai

Đo thời gian một vòng lặp lớn có thể khiến JIT hoist phép tính bất biến ra ngoài loop, unroll loop hoặc loại bỏ công việc không quan sát được. Kết quả không nhất thiết là chi phí của một lần gọi method như người viết benchmark tưởng.

Nếu cần đo operation latency, dùng harness chuyên dụng và cấu trúc benchmark theo một operation rõ ràng. Nếu cần đo throughput của batch, định nghĩa batch size và báo cáo đơn vị nhất quán.

### 6.4. Warm-up không đủ hoặc không đại diện

Đo ngay từ request đầu trộn class loading, initialization, interpreter, JIT compilation, cache miss và kết nối. Đó có thể là phép đo cold start, nhưng không phải steady-state benchmark.

Ngược lại, warm-up quá đơn điệu có thể tạo profile không giống production. Hãy chọn dữ liệu, kiểu receiver, nhánh và kích thước payload đại diện.

### 6.5. Không fork process

Chạy nhiều biến thể trong cùng một JVM có thể khiến compiled code, profile, heap, cache và trạng thái class loading của biến thể trước ảnh hưởng biến thể sau. JMH dùng fork để tạo process JVM độc lập; đây là một lý do quan trọng để không tự viết harness tùy tiện.

### 6.6. Đo bằng đồng hồ không phù hợp

Để đo elapsed time trong Java, thường dùng `System.nanoTime()`, không dùng `System.currentTimeMillis()` để đo khoảng thời gian ngắn. Tuy nhiên, độ phân giải của API không đồng nghĩa phép đo có độ chính xác nanosecond; scheduling, timer và overhead vẫn ảnh hưởng.

## 7. Dùng JMH đúng mục tiêu

JMH là framework microbenchmark dành cho JVM. Nó hỗ trợ warm-up, measurement iteration, fork, state và tiêu thụ kết quả để giảm các sai lệch phổ biến.

Ví dụ:

~~~java
import org.openjdk.jmh.annotations.*;
import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class ParserBenchmark {
    @Param({"small", "medium", "large"})
    public String size;

    private String input;

    @Setup(Level.Trial)
    public void setup() {
        input = TestData.forSize(size);
    }

    @Benchmark
    public Object parse() {
        return Parser.parse(input);
    }
}
~~~

Ý nghĩa:

- `@State(Scope.Thread)` tạo state riêng cho mỗi benchmark thread.
- `@Param` chạy nhiều trường hợp input.
- `@Setup(Level.Trial)` chuẩn bị dữ liệu ngoài phần đo.
- `@Warmup` định nghĩa iteration warm-up.
- `@Measurement` định nghĩa iteration lấy kết quả.
- `@Fork(3)` chạy các JVM process độc lập.
- Trả kết quả giúp tránh loại bỏ phép tính nếu kết quả được tiêu thụ đúng.

Các con số chỉ là ví dụ. Chọn số fork và iteration dựa trên thời gian warm-up, độ nhiễu và chi phí chạy.

### 7.1. Chọn benchmark mode

| Mode | Ý nghĩa |
|---|---|
| Throughput | Số operation hoàn tất trên đơn vị thời gian |
| AverageTime | Thời gian trung bình cho một operation |
| SampleTime | Lấy mẫu phân phối thời gian operation |
| SingleShotTime | Đo một lần chạy cho mỗi iteration, hữu ích với một số bài toán cold path |
| All | Chạy các mode mà JMH hỗ trợ trong cấu hình |

Microbenchmark thường không mô phỏng đầy đủ latency distribution của HTTP service. Với tail latency ở production, cần load test hoặc tracing ở cấp request.

### 7.2. Tránh benchmark nhiều thứ cùng lúc

Nếu benchmark vừa parse JSON, vừa cấp phát buffer, vừa ghi log, vừa gọi DB giả lập, kết quả không cho biết thay đổi nào gây ra chi phí. Tách benchmark theo câu hỏi, sau đó xác nhận bằng workload tích hợp.

## 8. Đọc kết quả benchmark có xét độ biến thiên

Một kết quả như “A nhanh hơn B 3%” chưa đủ để kết luận. Cần biết:

- Số fork và iteration.
- Phân phối kết quả giữa các fork.
- Độ lệch chuẩn hoặc confidence interval nếu công cụ cung cấp.
- CPU frequency, thermal throttling và background load.
- JDK, JVM flags, GC, heap size và phần cứng.
- Input distribution và concurrency.

Ví dụ giả định:

| Phiên bản | Mean | Sai số/độ biến thiên |
|---|---:|---:|
| A | 120 ns/op | ±8 ns |
| B | 116 ns/op | ±9 ns |

Chênh lệch 4 ns nhỏ hơn nhiều so với độ biến thiên được báo cáo. Không nên khẳng định B nhanh hơn một cách chắc chắn nếu phép đo không đủ sức phân biệt hai kết quả.

Đối với benchmark micro, chạy nhiều fork độc lập và xem kết quả từng fork. Đối với service, chạy nhiều lần với cùng tải, quan sát percentile và dùng khoảng thời gian đủ dài.

## 9. Đọc CPU profile mà không nhầm với thời gian request

CPU profile thường lấy mẫu stack khi thread đang tiêu thụ CPU. Một flame graph biểu diễn nơi CPU sample tập trung:

- Chiều rộng của frame thể hiện tỷ lệ sample tương đối trong ngữ cảnh biểu đồ.
- Chiều cao thể hiện stack depth.
- Một frame rộng gợi ý nhiều CPU time được lấy mẫu ở đường đó.

Flame graph CPU không trực tiếp biểu diễn elapsed time của request. Một method chờ socket hoặc lock có thể làm request rất chậm nhưng không tiêu thụ CPU trong lúc chờ, nên có thể hẹp hoặc không xuất hiện trong CPU flame graph.

Khi latency cao nhưng CPU thấp, hãy kiểm tra:

- Socket/file I/O wait.
- DB và downstream latency.
- Thread park, lock contention và queue wait.
- Thread pool starvation.
- GC pause hoặc safepoint.

Khi CPU cao, flame graph giúp xác định method hoặc call path tiêu thụ CPU; sau đó xem source và compilation để tìm nguyên nhân.

## 10. Đọc allocation profile và GC cùng nhau

Allocation profile trả lời object nào được tạo và call path nào tạo chúng. Nó không tự trả lời object nào còn sống.

Ví dụ:

- JFR cho thấy `byte[]` được cấp phát nhiều trong serializer.
- GC log cho thấy young GC diễn ra thường xuyên.
- Heap after-GC vẫn ổn định.

Điều này có thể là allocation churn: object tạm thời được tạo nhiều rồi chết sớm.

Trường hợp khác:

- Allocation rate không cao.
- Heap after-GC tăng qua các chu kỳ tương đương.
- Heap dump cho thấy một static map dominate nhiều object.

Đây có thể là retention hoặc leak. Cần dùng dominator tree và Path to GC Roots để tìm đường giữ.

Không suy luận memory leak chỉ từ allocation profile; cũng không suy luận allocation thấp từ heap dump nhỏ.

## 11. JFR: ghép nhiều loại bằng chứng trên cùng timeline

Java Flight Recorder giúp quan sát các hoạt động runtime trong một recording. Tùy JDK và event settings, có thể xem:

- Execution samples và CPU load.
- Method compilation và compiler activity.
- Object allocation samples hoặc allocation events.
- GC phases, heap summary và pause.
- Thread park, monitor contention và I/O.
- Class loading và một số hoạt động runtime khác.

Bắt recording bằng jcmd:

~~~bash
jcmd <pid> JFR.start name=runtime-profile settings=profile duration=120s filename=runtime-profile.jfr
~~~

Xem tổng quan:

~~~bash
jfr summary runtime-profile.jfr
~~~

In một nhóm event nếu recording có chứa:

~~~bash
jfr print --events jdk.ExecutionSample,jdk.ObjectAllocationSample runtime-profile.jfr
~~~

Tên event và việc có dữ liệu hay không phụ thuộc phiên bản JDK, cấu hình recording và mức event. Hãy kiểm tra event metadata trước khi viết script phân tích cố định.

JFR giúp tương quan các hiện tượng theo thời gian. Ví dụ, p99 tăng cùng compilation burst và CPU load cao có thể gợi ý cạnh tranh CPU trong warm-up; p99 tăng cùng socket read wait có thể hướng điều tra sang downstream. Tương quan này định hướng bước tiếp theo, chưa tự chứng minh quan hệ nhân quả.

## 12. Compilation log: hiểu mã đã được JIT xử lý

Trên HotSpot, có thể bật:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation -XX:+PrintInlining -jar app.jar
~~~

Compilation log giúp xem method được biên dịch ở tier nào, có OSR compilation hay không và một số quyết định inlining. Nó hữu ích khi giả thuyết liên quan đến:

- Method call overhead.
- Method không được biên dịch.
- Warm-up kéo dài.
- Inlining không xảy ra như dự kiến.
- Deoptimization hoặc compiled code bị thay thế.

Không nên đọc log như một bản ghi đầy đủ từng instruction CPU. Log là bằng chứng về hoạt động compiler; để hiểu native code chi tiết cần công cụ phù hợp và thông tin symbol/metadata tương ứng.

## 13. So sánh source, bytecode và mã máy đúng cách

Ba tầng cung cấp ba loại thông tin:

| Tầng | Trả lời câu hỏi | Công cụ |
|---|---|---|
| Source | Logic và cấu trúc được viết ra sao? | Code review, profiler source view |
| Bytecode | Compiler Java đã tạo instruction JVM nào? | `javap -c -v` |
| JIT/native code | HotSpot đã biên dịch và tối ưu đường thực thi thế nào? | Compilation log, JIT disassembly tooling, profiler có symbol |

Ví dụ:

~~~bash
javap -c -p -classpath app.jar com.example.Parser
~~~

Bytecode giúp xem các lệnh load/store, invoke, branch và allocation opcode. Nhưng bytecode không cho biết đầy đủ mã máy sau JIT. Một lệnh `new` trong bytecode có thể được tối ưu; một method call có thể được inline; một loop có thể được unroll.

Nếu cần xem assembly HotSpot, một số môi trường hỗ trợ `hsdis` hoặc công cụ profiler có khả năng thu thập JIT assembly. Đây là hoạt động phụ thuộc JVM build, kiến trúc và cấu hình; không nên coi assembly của một máy là đại diện cho mọi máy.

## 14. Ví dụ: stream và loop

Hai cách viết:

~~~java
static long sumLoop(int[] values) {
    long sum = 0;
    for (int value : values) {
        sum += value;
    }
    return sum;
}

static long sumStream(int[] values) {
    return Arrays.stream(values)
            .asLongStream()
            .sum();
}
~~~

Không thể kết luận stream luôn chậm hơn chỉ vì có nhiều method call trong source. Cũng không thể kết luận hai cách luôn giống nhau sau JIT.

Một thí nghiệm hợp lý:

1. Dùng cùng array size và cùng dữ liệu.
2. Đo nhiều kích thước input, không chỉ một kích thước.
3. Dùng JMH với warm-up và fork.
4. Trả kết quả để tránh dead-code elimination.
5. Đo throughput hoặc time/op theo mục tiêu.
6. Dùng allocation profiler để xem pipeline có allocation đáng kể không.
7. Xác nhận bằng workload tích hợp nếu đây là đường code production.

Nếu stream có allocation hoặc overhead lớn ở input nhỏ nhưng throughput gần như tương đương ở input lớn, hãy báo đúng phạm vi thay vì kết luận chung chung “stream chậm”.

## 15. Ví dụ: synchronized không đồng nghĩa luôn có contention

~~~java
class Counter {
    private int value;

    synchronized void increment() {
        value++;
    }
}
~~~

Source cho thấy có synchronized method. Nhưng chi phí thực tế phụ thuộc:

- Có bao nhiêu thread cùng gọi?
- Có tranh chấp monitor không?
- Thời gian giữ lock dài bao lâu?
- JVM có thể tối ưu lock trong ngữ cảnh cụ thể không?
- Thread có bị park hoặc block không?

Nếu chỉ một thread gọi, contention có thể không tồn tại. Nếu hàng trăm thread cùng gọi trên một instance, monitor contention có thể trở thành bottleneck.

Để kiểm chứng, dùng JFR monitor events, thread dump và throughput/latency ở nhiều concurrency. Không loại bỏ synchronization chỉ dựa trên việc nhìn thấy từ khóa `synchronized`; trước hết phải xác nhận chi phí và yêu cầu tính đúng đắn.

## 16. Ví dụ: boxing và allocation

~~~java
static long sumBoxed(List<Integer> values) {
    long sum = 0;
    for (Integer value : values) {
        sum += value;
    }
    return sum;
}
~~~

Không nên kết luận mỗi lần đọc `Integer` chắc chắn tạo một object mới. Boxing có thể diễn ra ở nơi khác, một số giá trị có thể dùng cache theo quy tắc wrapper, và JIT có thể tối ưu một số allocation trong tình huống phù hợp.

Để kiểm tra:

- Xác định dữ liệu được tạo ở đâu.
- Dùng JFR/allocation profiler để xem allocation thực tế.
- So sánh với primitive collection hoặc mảng primitive nếu đó là lựa chọn phù hợp.
- Đo cả CPU, allocation và latency.

Thay `List<Integer>` bằng `int[]` có thể giảm object overhead nhưng cũng thay đổi API, tính linh hoạt và cách quản lý dữ liệu. Quyết định nên dựa trên yêu cầu và số đo.

## 17. Thí nghiệm A/B có thể lặp lại

Khi so sánh hai cách triển khai:

1. Giữ nguyên JDK, JVM flags, phần cứng và cấu hình GC.
2. Giữ nguyên input distribution, concurrency và dữ liệu.
3. Chạy A và B trong JVM fork riêng hoặc môi trường đã reset tương đương.
4. Có warm-up theo cùng chính sách.
5. Đo đủ lâu và lặp lại nhiều lần.
6. Ghi throughput, latency percentiles, CPU, allocation, GC và error rate.
7. So sánh kết quả theo từng lần chạy, không chỉ mean tổng hợp.
8. Xác minh kết quả không bị thay đổi bởi dead-code elimination hoặc input constant.

Nếu thay đổi đồng thời thuật toán, GC, heap size và thread count, rất khó biết yếu tố nào gây ra khác biệt. Thay đổi một yếu tố chính mỗi lần khi mục tiêu là tìm nguyên nhân.

### 17.1. Baseline và môi trường

Ghi lại tối thiểu:

- JDK vendor và version.
- JVM flags, heap size, collector và tiered compilation.
- CPU model, số core, memory và container limit.
- OS, kernel và runtime container.
- Phiên bản ứng dụng và dependency.
- Workload, input size, concurrency và thời lượng.
- Warm-up duration và measurement duration.

Một benchmark có thể lặp lại trên cùng máy nhưng vẫn khác giữa laptop và production do CPU frequency, NUMA, container quota, network và storage.

## 18. Đọc kết quả load test của service

Microbenchmark không thay thế load test. Với service, hãy đo:

- Request rate offered và completed.
- Throughput thực tế.
- p50/p95/p99 latency.
- Error rate và timeout.
- Queue depth và concurrency.
- CPU, heap, allocation, GC và thread pool.
- DB/downstream latency và connection pool.

Một hệ thống có thể báo throughput cao hơn nhưng error rate tăng hoặc p99 xấu đi. Chỉ số cần được đọc cùng nhau.

### 18.1. Open-loop và closed-loop load

- **Closed-loop:** client gửi request mới sau khi request trước hoàn tất. Khi server chậm, tốc độ gửi tự giảm.
- **Open-loop:** client phát request theo lịch độc lập với thời gian hoàn tất request trước. Cách này giúp bộc lộ queueing và overload theo offered load, nhưng cần kiểm soát để không làm hệ thống quá tải ngoài mục tiêu.

Closed-loop có thể che khuất một phần tail latency do coordinated omission. Khi báo cáo, ghi rõ mô hình phát tải, offered rate và cách công cụ xử lý request bị trễ.

## 19. Khi số đo trái với trực giác

Nếu một thay đổi “trông có vẻ nhanh hơn” nhưng benchmark chậm hơn, đừng lập tức bác bỏ phép đo. Hãy kiểm tra:

- JIT có biên dịch hai biến thể ở tier khác nhau không?
- Một biến thể có bị inline hoặc constant-fold nhiều hơn không?
- Input có khác phân bố hoặc kích thước không?
- Có GC, compilation hoặc background task trong measurement window không?
- CPU có bị throttling hoặc process khác tranh tài nguyên không?
- Kết quả có được tiêu thụ như dự định không?
- Allocation hoặc cache behavior có khác không?
- Có lock, false sharing hoặc memory locality khác không?

Nếu số đo thay đổi mạnh giữa các lần chạy, cần giảm nhiễu và tăng số lần lặp trước khi giải thích. Có thể chạy thêm profiler để xác định bottleneck, nhưng nhớ profiler cũng có overhead và có thể thay đổi timing.

## 20. Tránh tối ưu theo một metric duy nhất

Một thay đổi có thể cải thiện một metric nhưng làm xấu metric khác:

| Thay đổi | Có thể cải thiện | Có thể làm xấu |
|---|---|---|
| Cache thêm dữ liệu | Latency, downstream load | Live set, eviction pressure |
| Object pooling | Một số allocation | Retention, contention, lifecycle complexity |
| Tăng concurrency | Throughput đến một điểm | Queueing, p99, downstream saturation |
| Tăng heap | GC frequency trong một số workload | RSS, pause tiềm năng, thời gian thu hồi |
| Parallel stream | Throughput với workload phù hợp | Scheduling, contention, oversubscription |
| Giảm logging | CPU và allocation | Khả năng quan sát vận hành |
| Thêm precomputation | Latency đường nóng | Startup time, memory footprint |

Chọn metric theo mục tiêu dịch vụ. Ví dụ, hệ thống interactive thường quan tâm tail latency và error rate; batch job có thể ưu tiên throughput và tổng thời gian hoàn tất. Không tối ưu một con số riêng lẻ mà bỏ qua SLA và chi phí vận hành.

## 21. Quy trình điều tra hiệu năng từ đầu đến cuối

### Bước 1: Mô tả triệu chứng

Ghi rõ request nào chậm, từ thời điểm nào, ở mức tải nào và chỉ số nào bị ảnh hưởng. Phân biệt startup, warm-up và steady state.

### Bước 2: Đặt giả thuyết

Ví dụ: CPU-bound, allocation churn, retention, lock contention, I/O wait, JIT warm-up hoặc downstream bottleneck.

### Bước 3: Chọn metric phân biệt giả thuyết

CPU profile để tìm CPU hotspot; JFR allocation để tìm producer; heap dump để tìm retention; thread dump để xem thread state; GC log để xem pause và live data.

### Bước 4: Thu thập baseline

Dùng cùng workload, cấu hình và thời gian đo. Ghi version và JVM flags.

### Bước 5: Kiểm tra runtime

Xem compilation log, profile, GC, thread, allocation và code cache khi liên quan. Đối chiếu source với bytecode/mã máy nếu cần.

### Bước 6: Thay đổi nhỏ, có mục tiêu

Thay một yếu tố chính và giữ các yếu tố khác ổn định.

### Bước 7: Đo lại và lặp lại

Chạy nhiều lần, kiểm tra phân phối và độ biến thiên. Xác nhận cải thiện không chỉ xuất hiện ở một input đặc biệt.

### Bước 8: Kiểm chứng trên workload tích hợp

Microbenchmark giúp cô lập chi phí nhỏ; load test và production telemetry xác nhận tác động ở cấp ứng dụng.

~~~mermaid
flowchart TD
    A["Triệu chứng hiệu năng"] --> B["Đặt giả thuyết"]
    B --> C["Chọn metric và công cụ"]
    C --> D["Thu thập baseline"]
    D --> E["Phân tích runtime evidence"]
    E --> F["Thay đổi có mục tiêu"]
    F --> G["Đo lại nhiều lần"]
    G --> H{"Kết quả ổn định và đạt mục tiêu?"}
    H -- "Không" --> B
    H -- "Có" --> I["Xác nhận bằng workload tích hợp"]
~~~

## 22. Checklist trước khi kết luận một đoạn code nhanh hơn

- [ ] Hai biến thể thực hiện cùng chức năng và cùng lượng công việc.
- [ ] Input distribution và kích thước dữ liệu tương đương.
- [ ] JDK, JVM flags và môi trường giống nhau.
- [ ] Có warm-up phù hợp và measurement window rõ ràng.
- [ ] Kết quả không bị dead-code elimination.
- [ ] Không vô tình benchmark constant folding ngoài mục tiêu.
- [ ] Có nhiều fork/lần lặp và đã xem độ biến thiên.
- [ ] Đã phân biệt latency với throughput.
- [ ] Đã kiểm tra CPU, allocation, GC hoặc contention khi có liên quan.
- [ ] Đã xác nhận JIT tier, inlining hoặc deoptimization nếu giả thuyết phụ thuộc compiler.
- [ ] Đã xác nhận bằng workload tích hợp nếu thay đổi ảnh hưởng production.
- [ ] Báo cáo giới hạn của phép đo và phạm vi có thể áp dụng.

## 23. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Source có nhiều method call nên chắc chắn chậm | JIT có thể inline; cần xem mã thực thi và profile. |
| Có `new` nghĩa là luôn có allocation heap | Escape analysis và scalar replacement có thể loại allocation. |
| Stream luôn chậm hơn loop | Phụ thuộc pipeline, input, JDK và workload. |
| CPU flame graph giải thích toàn bộ latency | Nó chủ yếu phản ánh CPU samples; I/O wait và queue wait cần metric khác. |
| Allocation profile chỉ ra object nào bị leak | Nó chỉ ra producer; heap dump và GC roots mới giúp tìm retention. |
| Một lần benchmark đủ kết luận | Cần nhiều fork/lần chạy và xem độ biến thiên. |
| Đo ngay sau startup đại diện steady state | Đó có thể là cold start/warm-up measurement. |
| JIT luôn giữ nguyên một phiên bản compiled code | Profile thay đổi có thể dẫn đến deoptimization và recompilation. |
| Không thấy method trong compilation log nghĩa là không được tối ưu | Method có thể được inline vào caller. |
| Mean latency đủ để đánh giá service | Cần percentiles, throughput, error rate và offered load. |
| Tăng throughput đồng nghĩa trải nghiệm tốt hơn | p99 hoặc error rate có thể xấu đi khi queueing tăng. |
| Kết quả nhanh hơn 1–2% luôn là cải thiện thật | Chênh lệch có thể nằm trong noise và sai số đo. |

## Ghi nhớ

Hình dạng source code không cho biết trực tiếp chi phí runtime. JIT có thể inline method, loại allocation, biến đổi loop và tối ưu dựa trên profiling; khi giả định không còn đúng, JVM có thể deoptimize và biên dịch lại. Vì vậy, hãy dùng source để hình thành giả thuyết, bytecode và compilation log để hiểu compiler, profiler/JFR để quan sát runtime, và benchmark có kiểm soát để đo tác động.

Một kết luận đáng tin cần nêu rõ workload, JDK, JVM flags, môi trường, metric, số lần lặp và độ biến thiên. Phân biệt latency với throughput, CPU time với wait time, allocation với retention, cold start với steady state. Chỉ coi thay đổi là cải thiện khi kết quả lặp lại, giải thích được bằng bằng chứng và vẫn đáp ứng mục tiêu ở workload tích hợp.
