# Warm-up, JIT compilation và ảnh hưởng đến phép đo CPU

## 1. Vì sao phép đo CPU trên JVM thay đổi theo thời gian?

Một chương trình Java thường không chạy với cùng một dạng mã máy ngay từ lần gọi đầu tiên. JVM có thể bắt đầu bằng thông dịch bytecode, thu thập thông tin về hành vi thực tế, rồi biên dịch những đoạn mã được thực thi thường xuyên thành mã máy tối ưu. Quá trình này được gọi là **Just-In-Time compilation (JIT)**.

Vì vậy, cùng một thao tác có thể tiêu tốn CPU và thời gian khác nhau giữa giai đoạn khởi động, giai đoạn warm-up và giai đoạn chạy ổn định. Nếu đo ngay sau khi tiến trình khởi động, kết quả có thể bao gồm chi phí nạp lớp, khởi tạo, thông dịch, thu thập profile và biên dịch JIT. Nếu chỉ đo sau warm-up dài, kết quả lại có thể bỏ qua chi phí cold-start mà người dùng thật sự phải chịu.

Trong quản lý CPU và chi phí tính toán của `RUNTIME_RESOURCE_MANAGEMENT`, cần phân biệt rõ mục tiêu đo:

- **Cold-start:** chi phí từ lúc khởi chạy tiến trình đến khi ứng dụng sẵn sàng phục vụ.
- **Warm-up:** giai đoạn đưa runtime và workload tới trạng thái đại diện cho hoạt động bình thường.
- **Steady-state:** trạng thái sau khi các đường thực thi thường dùng đã ổn định tương đối.
- **Warm-up cost:** CPU và thời gian mà ứng dụng tiêu thụ để đạt trạng thái ổn định.
- **Steady-state cost:** CPU, throughput và latency khi hệ thống đã chạy ổn định.

Không có một con số warm-up cố định đúng cho mọi ứng dụng. Thời gian cần thiết phụ thuộc workload, dữ liệu, số luồng, JVM, phần cứng, quota CPU và cách triển khai.

## 2. JVM thực thi bytecode và JIT compilation như thế nào?

Java source được biên dịch thành bytecode trong file class. JVM nạp và thực thi bytecode; JIT có thể biên dịch những đoạn nóng thành mã máy phù hợp với nền tảng đang chạy.

```mermaid
flowchart TD
    A[Java source] --> B[Bytecode trong class file]
    B --> C[Class loading, linking và initialization]
    C --> D[Interpreter thực thi bytecode]
    D --> E[Thu thập profile và hotness]
    E --> F{Đoạn mã đủ nóng?}
    F -->|Chưa| D
    F -->|Rồi| G[JIT compiler tạo mã máy]
    G --> H[Thực thi mã đã biên dịch]
    H --> I{Giả định tối ưu còn đúng?}
    I -->|Có| H
    I -->|Không| J[Deoptimization và quay về mức thực thi phù hợp]
    J --> D
```

### 2.1. Interpreter

Interpreter thực thi bytecode mà không cần biên dịch trước toàn bộ chương trình thành mã máy. Cách này giúp JVM bắt đầu chạy nhanh và thu thập thông tin về hành vi thực tế. Tuy nhiên, với những đoạn mã được gọi nhiều lần, thông dịch thường tốn CPU hơn mã máy đã được tối ưu.

Một phép đo chỉ gồm vài lần gọi method có thể chủ yếu đo chi phí interpreter và khởi tạo. Điều đó không phản ánh steady-state nếu production giữ tiến trình chạy lâu và JIT có đủ cơ hội tối ưu các đường nóng.

### 2.2. JIT compiler và tiered compilation

JIT compiler phân tích các method hoặc loop được thực thi thường xuyên và biên dịch chúng thành mã máy. Các tối ưu có thể gồm inlining, loại bỏ kiểm tra dư thừa khi có đủ bằng chứng, constant folding, escape analysis, scalar replacement và tối ưu nhánh.

HotSpot thường sử dụng tiered compilation: mã có thể đi qua interpreter và các mức biên dịch C1 trước khi được C2 tối ưu sâu hơn. Các mức cụ thể, ngưỡng hotness và chính sách biên dịch là chi tiết triển khai, có thể thay đổi theo phiên bản JVM và cấu hình; chúng không phải hợp đồng chung của mọi JVM.

Biên dịch JIT có thể chạy trên compiler thread ở nền. Vì vậy, trong lúc ứng dụng đang phục vụ request, CPU còn được dùng cho compiler thread. Khi workload thay đổi hoặc code mới trở nên nóng, hoạt động biên dịch có thể tăng trở lại.

### 2.3. Profile-guided optimization

JIT có thể thu thập profile như:

- Method hoặc nhánh nào được gọi thường xuyên.
- Kiểu đối tượng thực tế xuất hiện tại một điểm gọi ảo.
- Nhánh điều kiện nào thường được chọn.
- Vòng lặp có tần suất thực thi cao.
- Các giả định về kiểu, nhánh hoặc đường gọi có thể giúp tạo mã máy nhanh hơn.

Profile chỉ đại diện cho workload đã quan sát. Nếu warm-up chỉ chạy một loại dữ liệu hoặc một nhánh, JIT có thể tối ưu theo hình dạng đó. Khi production xuất hiện kiểu đối tượng hoặc nhánh khác, hiệu năng có thể thay đổi.

### 2.4. Deoptimization và recompilation

JIT có thể tạo mã máy dựa trên các giả định đã quan sát, chẳng hạn một call site thường chỉ gặp một kiểu đối tượng. Nếu giả định không còn đúng, JVM có thể deoptimize: rời mã đã tối ưu, khôi phục trạng thái thực thi phù hợp và tiếp tục bằng mức thực thi khác. Sau khi thu thập profile mới, JVM có thể biên dịch lại.

Deoptimization là cơ chế đúng đắn của runtime, không mặc nhiên là lỗi. Tuy nhiên, workload thay đổi liên tục có thể khiến chi phí biên dịch, deoptimization và tái biên dịch xuất hiện trong lúc phục vụ. Một benchmark chỉ chạy một loại input ổn định có thể không phát hiện được hiện tượng này.

## 3. Warm-up bao gồm những chi phí nào?

Warm-up không chỉ là “gọi method vài lần”. Trong một ứng dụng thực tế, nhiều hoạt động có thể xảy ra cùng lúc:

| Hoạt động | Chi phí có thể xuất hiện | Ảnh hưởng đến phép đo |
|---|---|---|
| Class loading | Đọc class, tạo metadata và nạp dependency | CPU, I/O và độ trễ khởi động |
| Verification, linking và initialization | Kiểm tra bytecode, liên kết symbol, chạy static initializer | Chi phí thường tập trung ở lần dùng đầu |
| Interpreter | Thực thi bytecode trước khi method được biên dịch | CPU và latency ban đầu cao hơn |
| Profile collection | Ghi nhận tần suất gọi, kiểu và nhánh | Có overhead trong giai đoạn đầu |
| JIT compilation | Compiler thread phân tích và tạo mã máy | Tiêu thụ CPU và code cache |
| Cache warm-up | Nạp dữ liệu vào cache ứng dụng, CPU cache hoặc page cache | Latency ban đầu khác steady-state |
| Connection/pool initialization | Tạo kết nối, chuẩn bị statement hoặc worker | Chi phí tài nguyên và độ trễ lần đầu |
| Garbage collection | Thu gom object tạo ra trong warm-up | Có thể làm nhiễu thời gian và CPU |

Một số chi phí thuộc JVM, một số thuộc ứng dụng hoặc môi trường. Khi báo cáo kết quả, cần xác định rõ benchmark có bao gồm class loading, connection initialization, cache fill và GC hay không.

## 4. Vì sao warm-up ảnh hưởng đến phép đo CPU?

### 4.1. Đo quá sớm có thể đo chi phí thông dịch và biên dịch

Trong những lần chạy đầu, method có thể còn được thông dịch. Khi method trở nên nóng, JVM có thể bắt đầu biên dịch. CPU lúc này vừa thực thi workload vừa chạy compiler thread. Nếu lấy toàn bộ thời gian này làm steady-state cost, phép đo có thể cao hơn mức hoạt động ổn định.

### 4.2. Đo trong lúc JIT đang hoạt động có thể tạo biến động

Một số iteration có thể trùng với thời điểm biên dịch, deoptimization hoặc thay đổi profile. Latency của iteration đó có thể tăng đột biến dù thuật toán nghiệp vụ không đổi. Trung bình của một vài lần chạy không đủ để kết luận.

### 4.3. Cache và dữ liệu cũng thay đổi trong warm-up

Lần gọi đầu có thể đọc dữ liệu từ storage hoặc khởi tạo cache; lần sau đọc từ bộ nhớ. Nếu benchmark không kiểm soát dữ liệu, một phần chênh lệch được gán nhầm cho JIT dù thực tế đến từ cache hoặc I/O.

### 4.4. Warm-up có thể làm thay đổi trạng thái nghiệp vụ

Warm-up có thể làm nóng cache, tăng bộ đếm, ghi dữ liệu, tiêu thụ queue hoặc tạo kết nối. Nếu các lần warm-up dùng chung state với các lần đo, benchmark có thể đo một trạng thái đã bị thay đổi. Cần reset hoặc cô lập state khi mục tiêu yêu cầu mỗi iteration bắt đầu từ điều kiện tương đương.

## 5. Phân biệt CPU time và elapsed time

Để hiểu warm-up, không nên chỉ đo một loại thời gian.

- **Elapsed time (wall-clock time):** thời gian trôi qua từ lúc bắt đầu đến lúc kết thúc. Nó bao gồm CPU execution, chờ I/O, chờ lock, bị scheduler trì hoãn và các khoảng chờ khác.
- **CPU time:** thời gian CPU thực sự được cấp cho một thread hoặc tiến trình. Nó không bao gồm thời gian thread bị block hoặc chờ CPU.
- **Throughput:** số thao tác hoàn tất trong một đơn vị thời gian.
- **Latency:** thời gian một thao tác mất từ lúc bắt đầu đến khi hoàn tất, thường cần xem cả p50, p95 và p99.

Ví dụ, một request có elapsed time 100 ms nhưng chỉ dùng 12 ms CPU. Phần còn lại có thể là chờ database, lock hoặc network. Tối ưu thuật toán CPU có thể giảm 12 ms nhưng không loại bỏ 88 ms chờ.

### 5.1. CPU time theo thread với ThreadMXBean

`ThreadMXBean` có thể cung cấp CPU time của thread hiện tại trên JVM hỗ trợ:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

public final class CpuTimeExample {
    public static long currentThreadCpuTime() {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();
        if (!bean.isThreadCpuTimeSupported()) {
            throw new UnsupportedOperationException(
                "Thread CPU time is not supported");
        }
        if (!bean.isThreadCpuTimeEnabled()) {
            bean.setThreadCpuTimeEnabled(true);
        }
        return bean.getCurrentThreadCpuTime(); // nanoseconds
    }
}
```

Đọc CPU time trước và sau một đoạn xử lý để tính phần CPU time của thread. Cần lưu ý rằng bật hoặc đọc metric có thể có overhead; quyền bật thread CPU time cũng phụ thuộc JVM và môi trường. Kiểm tra hỗ trợ trước khi dùng.

### 5.2. CPU time của tiến trình

Một số JVM cung cấp extension `com.sun.management.OperatingSystemMXBean` với `getProcessCpuTime()`. API này không thuộc phần portable cốt lõi của mọi implementation JVM, nên phải kiểm tra kiểu bean và giá trị trả về. Khi có hỗ trợ, hiệu số CPU time của tiến trình giúp tính tổng CPU được dùng bởi các thread ứng dụng, compiler, GC và runtime trong khoảng đo.

### 5.3. Công thức diễn giải

Với một khoảng đo có elapsed time \(T_e\) và CPU time của tiến trình \(T_c\):

\[
CPU_{cores} = \frac{T_c}{T_e}
\]

Kết quả biểu diễn số core trung bình được sử dụng trong khoảng đo. Ví dụ, 2 giây CPU trong 1 giây elapsed tương đương khoảng 2 core đang được sử dụng trung bình.

Nếu muốn biểu diễn tỷ lệ trên số core hiệu dụng \(N\):

\[
CPU_{utilization} = \frac{T_c}{T_e \times N} \times 100\%
\]

Số core hiệu dụng phải phù hợp với giới hạn thực tế của tiến trình/container, không mặc định bằng số CPU vật lý của máy host. Với container có quota, tiến trình có thể bị throttling dù host còn CPU rảnh.

CPU time trên mỗi thao tác hoàn tất có thể ước lượng bằng:

\[
CPU_{per\ operation} = \frac{\Delta T_c}{completed\ operations}
\]

Khi đo toàn tiến trình, chỉ số này bao gồm cả CPU cho JIT, GC, background task và runtime. Đây là chi phí CPU tổng thể mà ứng dụng tạo ra trong khoảng đo, không phải CPU time thuần của riêng method được benchmark.

## 6. Thiết kế warm-up có ý nghĩa

Warm-up phải đại diện cho workload cần đo. Một quy trình hợp lý gồm:

1. **Xác định mục tiêu:** đo cold-start, warm-up cost hay steady-state CPU/throughput/latency.
2. **Chọn workload đại diện:** dùng input, phân bố kiểu dữ liệu, nhánh và mức concurrency tương tự hoạt động thực tế.
3. **Khởi động runtime:** tạo các object, class và dependency cần thiết theo đúng phạm vi của mục tiêu.
4. **Chạy warm-up:** lặp workload đủ lâu để quan sát xu hướng ổn định, không chọn số iteration tùy ý.
5. **Theo dõi trạng thái JIT:** quan sát hoạt động compilation và biến động CPU để biết warm-up đã đi qua giai đoạn biên dịch chính hay chưa.
6. **Đo nhiều iteration:** chỉ lấy dữ liệu measurement sau khi điều kiện warm-up đạt tiêu chí đã xác định.
7. **Lặp lại ở process/fork mới:** kiểm tra độ biến động giữa các lần khởi chạy JVM độc lập.

### 6.1. Tiêu chí nhận biết trạng thái tương đối ổn định

Không nên xác định warm-up hoàn tất chỉ vì đã chạy đủ một số vòng lặp. Có thể quan sát:

- Throughput và latency của các iteration gần nhau không còn xu hướng tăng/giảm lớn.
- CPU time trên mỗi operation ổn định trong một khoảng dao động chấp nhận được.
- Hoạt động JIT compilation giảm sau giai đoạn biên dịch các đường nóng.
- Cache và connection pool đã đạt trạng thái đại diện.
- GC không liên tục tạo ra các đợt pause lớn làm sai lệch mẫu đo.
- Các đường xử lý quan trọng và hình dạng input đại diện đã được thực thi.

Ổn định là tiêu chí theo workload và SLO, không có nghĩa JVM sẽ không bao giờ biên dịch thêm hoặc deoptimize. Khi input thay đổi, tải tăng hoặc code path mới xuất hiện, runtime có thể tiếp tục thích nghi.

### 6.2. Warm-up phải bao phủ đường thực thi thực tế

Nếu production xử lý nhiều loại request, warm-up chỉ gọi một method với một loại input có thể tạo profile lệch. Ví dụ, một call site bình thường nhận nhiều implementation của interface nhưng benchmark chỉ truyền một implementation. JIT có thể tối ưu mạnh theo kiểu đơn hình; khi production có nhiều kiểu, hiệu năng và hành vi biên dịch có thể khác.

Hãy đưa các nhánh quan trọng, kiểu dữ liệu, kích thước payload và mức concurrency đại diện vào workload warm-up. Tránh warm-up bằng dữ liệu quá nhỏ hoặc quá dễ khiến cache hit gần như tuyệt đối nếu production có phân bố dữ liệu khác.

## 7. Dùng JMH cho microbenchmark JVM

JMH (Java Microbenchmark Harness) là công cụ được thiết kế cho microbenchmark trên JVM. Nó quản lý fork, warm-up, measurement iteration và một số vấn đề tối ưu hóa của JIT mà benchmark tự viết thường bỏ sót.

Ví dụ:

```java
import java.util.Arrays;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@Fork(3)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 5, time = 1)
public class HashBenchmark {
    private byte[] input;

    @Setup
    public void setup() {
        input = new byte[4096];
        for (int i = 0; i < input.length; i++) {
            input[i] = (byte) (i * 31);
        }
    }

    @Benchmark
    public int hashBytes() {
        return Arrays.hashCode(input);
    }
}
```

Trong ví dụ:

- `@State(Scope.Thread)` tạo state riêng cho mỗi benchmark thread.
- `@Setup` chuẩn bị input ngoài phần đo của benchmark method.
- `@Warmup` cấu hình số iteration và thời lượng warm-up.
- `@Measurement` cấu hình các iteration dùng để lấy kết quả.
- `@Fork(3)` yêu cầu chạy nhiều JVM fork độc lập để giảm ảnh hưởng từ trạng thái runtime của một lần chạy.
- Kết quả trả về được harness tiêu thụ, giúp tránh việc compiler loại bỏ toàn bộ phép tính như dead code.

Các giá trị 5 iteration, 1 giây và 3 fork chỉ là ví dụ cấu hình. Cần điều chỉnh theo độ dài workload, độ ổn định và thời gian benchmark cho phép. JMH có nhiều mode như throughput, average time và sample time; chọn mode phù hợp với câu hỏi cần trả lời.

Điểm số chuẩn của JMH thường là throughput hoặc thời gian theo mode đã chọn; không nên tự gọi `Score` đó là CPU time. Nếu cần CPU time/op, hãy thu thập CPU time của thread/tiến trình trong cùng phạm vi, chia cho số operation hoàn tất và ghi rõ số đo có bao gồm compiler, GC hoặc thread nền hay không.

### 7.1. Tránh benchmark tự viết bằng vòng lặp đơn giản

Đo thời gian bằng `System.nanoTime()` quanh một vòng lặp lớn có thể tạo kết quả sai vì:

- JIT có thể tối ưu hoặc loại bỏ phần tính toán không tạo observable result.
- Constant folding có thể thay phép tính bằng kết quả đã biết.
- Loop unrolling hoặc hoisting có thể thay đổi lượng công việc thực sự.
- Phần overhead đo và vòng lặp có thể chiếm tỷ lệ lớn so với operation.
- Các lần chạy liên tiếp dùng chung profile, code cache và heap state.
- Benchmark có thể vô tình đo allocation hoặc setup thay vì operation cần so sánh.

Không tự thêm một vòng lặp bên trong benchmark method chỉ để “tăng thời gian đo” nếu harness đã kiểm soát iteration. Dùng JMH và đọc kết quả theo đúng mode thay vì tự suy ra thời gian mỗi lần gọi từ một phép đo thô.

### 7.2. Dead code elimination và Blackhole

Nếu kết quả tính toán không được sử dụng, JIT có thể loại bỏ phần công việc đó. Trả kết quả từ benchmark method hoặc dùng `Blackhole` cho kết quả trung gian cần tiêu thụ:

```java
import org.openjdk.jmh.infra.Blackhole;

@Benchmark
public void calculate(Blackhole blackhole) {
    int first = computeFirst();
    long second = computeSecond();
    blackhole.consume(first);
    blackhole.consume(second);
}
```

Không dùng `volatile` một cách máy móc để ngăn mọi tối ưu hóa. `volatile` thay đổi semantics bộ nhớ và có thể thêm chi phí không tồn tại trong production. Hãy bảo đảm benchmark phản ánh cách kết quả được sử dụng thực tế.

### 7.3. State và setup phải phù hợp với mục tiêu

`@Setup(Level.Trial)` chuẩn bị state cho toàn bộ trial; `@Setup(Level.Iteration)` chạy trước mỗi iteration; `@Setup(Level.Invocation)` chạy trước mỗi invocation. Chọn mức phù hợp vì setup ở mức invocation có thể thêm overhead đáng kể và làm thay đổi cache hoặc GC behavior.

Nếu production bao gồm chi phí tạo object, parse input hoặc khởi tạo client, đừng loại bỏ chi phí đó khỏi benchmark mà không nói rõ. Có thể tạo benchmark riêng cho setup và operation để tách hai thành phần.

## 8. Các yếu tố làm sai lệch phép đo CPU

| Yếu tố | Vì sao gây nhiễu | Cách kiểm soát |
|---|---|---|
| JIT compilation | Compiler thread dùng CPU và code path thay đổi | Tách warm-up và measurement; quan sát compilation |
| Deoptimization | Rời mã tối ưu khi giả định không còn đúng | Dùng input đại diện; quan sát profile và biến động |
| GC | Thu gom object tạo ra trong benchmark | Theo dõi GC, allocation rate và heap; giữ workload giống nhau |
| Class loading/initialization | Lần đầu dùng class có thêm chi phí | Quy định rõ có đo cold path hay không |
| CPU frequency/turbo | Xung nhịp thay đổi theo nhiệt độ và tải | Lặp lại, ghi nhận môi trường phần cứng và điều kiện chạy |
| CPU contention | Tiến trình khác cạnh tranh core | Chạy trong môi trường ít nhiễu, ghi nhận CPU usage |
| Container throttling | Cgroup quota giới hạn thời gian CPU | Theo dõi quota và throttling metrics |
| Cache/page cache | Dữ liệu đã được nạp ở lần chạy trước | Chuẩn hóa dữ liệu và phân biệt cold/warm cache |
| Background task | GC, JIT, scheduler hoặc telemetry dùng CPU | Quan sát toàn tiến trình và thread |
| Instrumentation | Profiler, agent hoặc logging thêm overhead | Đo overhead công cụ và dùng cùng cấu hình khi so sánh |

Một benchmark đáng tin cậy cần giữ môi trường, JVM flags, phiên bản JDK, workload và dữ liệu có thể so sánh. Nếu thay đổi nhiều yếu tố cùng lúc, khó xác định nguyên nhân của chênh lệch.

## 9. Đo JIT compilation và hoạt động runtime

Có thể dùng Java Flight Recorder (JFR) để quan sát sự kiện liên quan đến compilation, CPU, thread, allocation và GC. JFR hữu ích khi cần xác định giai đoạn warm-up có bao nhiêu hoạt động JIT, compiler thread tiêu thụ CPU ra sao và thời điểm nào xuất hiện biến động.

Một số lựa chọn điều tra khác:

- `-XX:+PrintCompilation` có thể hiển thị thông tin biên dịch trên một số HotSpot JVM; đây là cờ chẩn đoán phụ thuộc implementation và có thể tạo nhiều output.
- JFR event về compilation giúp liên hệ thời điểm biên dịch với latency và CPU.
- GC log giúp phát hiện pause hoặc allocation pressure trùng với iteration.
- Thread dump giúp tìm thread bị block hoặc chờ; nó không thay thế profile CPU.
- Profiler sampling có thể chỉ ra method tiêu thụ CPU nhiều trong warm-up hoặc steady-state.

Không nên bật mọi công cụ cùng lúc trong phép đo chính thức nếu overhead chưa được đánh giá. Có thể dùng một lần chạy chẩn đoán để hiểu hành vi runtime và một lần chạy benchmark sạch hơn để lấy số liệu so sánh.

## 10. Warm-up trong container và môi trường giới hạn CPU

Trong container, JVM có thể nhận biết số CPU khả dụng theo cgroup và cấu hình runtime, nhưng hành vi phụ thuộc phiên bản JDK, container support và flags. `Runtime.getRuntime().availableProcessors()` không nên được xem là phép đo đầy đủ cho quota và năng lực CPU thực tế.

Nếu container có quota thấp, JIT compiler thread, GC thread và application thread cùng chia sẻ ngân sách CPU đó. Warm-up có thể kéo dài hơn vì compiler thread ít thời gian chạy. Khi bị throttling, elapsed time tăng dù số CPU time thực tế không tăng tương ứng.

Với cgroup v2, `cpu.stat` có thể cung cấp các trường như `usage_usec`, `nr_periods`, `nr_throttled` và `throttled_usec`. Các trường này giúp nhận biết tiến trình/container bị giới hạn CPU. Tên và cách thu thập metric phụ thuộc hệ điều hành và runtime container.

Khi benchmark trong container:

- Ghi lại CPU request/limit hoặc quota, số core được cấp và phiên bản JDK.
- Theo dõi CPU usage và throttling cùng lúc với throughput/latency.
- Tránh chạy nhiều benchmark fork song song vượt quá ngân sách CPU nếu mục tiêu là đo một tiến trình độc lập.
- Dùng cùng quota, memory limit và node class khi so sánh hai phiên bản.
- Xác định warm-up có phải hoàn thành trong giới hạn thời gian startup của nền tảng hay không.

## 11. Cold-start và steady-state là hai mục tiêu đo khác nhau

Một ứng dụng server chạy liên tục có thể ưu tiên steady-state throughput và CPU cost. Một function hoặc workload khởi tạo tiến trình cho từng request lại nhạy với cold-start. Không nên loại bỏ warm-up khỏi phép đo nếu người dùng thật phải trả chi phí đó.

| Mục tiêu | Phần cần đo | Câu hỏi chính |
|---|---|---|
| Cold-start | Từ process start đến readiness và request đầu tiên | Bao lâu để sẵn sàng phục vụ? |
| First-request latency | Request đầu hoặc nhóm request đầu | Lần đầu có tốn thêm class loading, initialization hoặc JIT không? |
| Warm-up cost | CPU time và elapsed time trong giai đoạn warm-up | Cần bao nhiêu tài nguyên để đạt trạng thái mục tiêu? |
| Steady-state | Throughput, CPU/op, p95/p99 sau warm-up | Chi phí khi chạy ổn định là bao nhiêu? |
| Recovery/re-warm | Sau deploy, scale-out hoặc thay đổi workload | Hệ thống mất bao lâu để ổn định lại? |

Nếu ứng dụng thường xuyên scale từ 0 hoặc có vòng đời ngắn, tổng chi phí warm-up có thể chiếm tỷ lệ lớn. Khi đó cần cân nhắc startup optimization, class data sharing, ahead-of-time options hoặc native image tùy nền tảng và trade-off. Những công nghệ này có semantics và giới hạn khác nhau; không nên giả định chúng loại bỏ toàn bộ warm-up hoặc mọi chi phí runtime.

## 12. Ví dụ đọc kết quả benchmark

Giả sử một benchmark đo cùng một phép tính trên một JVM fork và thu được số liệu sau:

| Giai đoạn | Throughput | CPU time/op | p95 latency |
|---|---:|---:|---:|
| Iteration đầu | 0,8 triệu op/s | 1.250 ns | 1.8 µs |
| Warm-up giữa | 2,1 triệu op/s | 476 ns | 0.9 µs |
| Warm-up cuối | 3,0 triệu op/s | 333 ns | 0.7 µs |
| Measurement 1 | 3,1 triệu op/s | 323 ns | 0.68 µs |
| Measurement 2 | 3,0 triệu op/s | 333 ns | 0.70 µs |

Các số liệu giả định này cho thấy throughput tăng và CPU time trên mỗi operation giảm khi runtime tối ưu code path. Hai measurement iteration gần nhau hơn, gợi ý trạng thái đã ổn định tương đối. Tuy vậy, chưa thể kết luận benchmark đại diện cho production nếu input, concurrency, cache và dependency không tương ứng.

Nếu measurement iteration vẫn dao động lớn, cần xem JIT compilation, GC, CPU throttling, background task, input distribution và contention trước khi chọn một giá trị trung bình duy nhất.

Một báo cáo benchmark nên ghi:

- CPU model, core topology, quota và môi trường chạy.
- JDK vendor/version, JVM flags và collector.
- Workload, dữ liệu, concurrency và cách chuẩn bị state.
- Warm-up iterations/time, measurement iterations/time và số fork.
- Throughput, CPU time/op, latency percentile và error/rejection rate.
- GC, JIT compilation và throttling nếu có.
- Cách xử lý outlier và độ biến động giữa các fork.

## 13. Quy trình đo CPU có thể lặp lại

1. **Viết câu hỏi đo:** xác định đang tối ưu cold-start, warm-up hay steady-state.
2. **Định nghĩa operation:** mô tả rõ đơn vị công việc hoàn tất và phần code nằm trong phạm vi đo.
3. **Chọn workload đại diện:** dữ liệu, nhánh, kiểu object, concurrency và dependency.
4. **Chuẩn hóa môi trường:** JDK, JVM flags, CPU quota, memory limit, node và background process.
5. **Chạy nhiều fork độc lập:** giảm ảnh hưởng của profile, code cache và heap state từ lần chạy trước.
6. **Warm-up có tiêu chí:** quan sát xu hướng throughput, CPU/op, latency và compilation.
7. **Đo nhiều iteration:** lấy phân bố, không chỉ một giá trị trung bình.
8. **Thu thập telemetry:** JFR, GC, process/thread CPU, container CPU và throttling khi cần.
9. **Kiểm tra tính hợp lệ:** bảo đảm kết quả được sử dụng, input không bị tối ưu thành hằng số và setup không vô tình nằm trong hoặc ngoài phạm vi đo.
10. **Lặp lại và so sánh:** chỉ thay đổi một yếu tố mỗi lần; báo cáo cả điều kiện và độ biến động.

## 14. Những lỗi thường gặp khi đo CPU trên JVM

- **Đo ngay lần gọi đầu rồi kết luận:** có thể đang đo interpreter, class loading và JIT compilation.
- **Warm-up bằng một input quá đơn giản:** profile không đại diện cho nhiều nhánh và kiểu dữ liệu production.
- **Chọn số vòng lặp tùy ý:** warm-up có thể chưa đủ hoặc tốn thời gian không cần thiết.
- **Chỉ nhìn elapsed time:** không phân biệt CPU work với thời gian chờ.
- **Chỉ nhìn process CPU:** không biết method hoặc thread nào tạo ra chi phí.
- **Bỏ qua compiler thread và GC:** CPU của runtime có thể làm thay đổi số đo toàn tiến trình.
- **Tự viết microbenchmark bằng `nanoTime()` và loop:** dễ bị dead code elimination, constant folding và sai số đo.
- **Không dùng fork độc lập:** các benchmark trước làm nóng profile và code cache cho benchmark sau.
- **Chạy benchmark trên container bị throttling nhưng không ghi nhận:** kết quả phản ánh quota và contention, không chỉ thuật toán.
- **Chỉ báo cáo steady-state:** bỏ qua startup/warm-up cost dù workload thực tế có vòng đời ngắn.
- **So sánh hai bản build ở môi trường khác nhau:** không thể quy chênh lệch cho code nếu CPU, JDK hoặc quota thay đổi.

## 15. Nguyên tắc áp dụng

- JIT làm hiệu năng và CPU cost thay đổi theo thời gian; phân biệt interpreter, compilation và steady-state.
- Warm-up phải phản ánh input, nhánh, kiểu dữ liệu và concurrency của workload cần đánh giá.
- Tách cold-start, warm-up cost và steady-state thành các mục tiêu đo riêng.
- Dùng JMH cho microbenchmark JVM; dùng load test hoặc benchmark cấp hệ thống cho throughput và latency production-like.
- Đo CPU time cùng elapsed time, throughput và latency percentile.
- Quan sát JIT compilation, GC, background thread và container throttling khi kết quả biến động.
- Dùng nhiều fork và iteration, giữ môi trường nhất quán, ghi lại cấu hình và dữ liệu.
- Không loại bỏ warm-up cost khỏi báo cáo nếu người dùng thật phải chịu chi phí đó.

Warm-up và JIT compilation là một phần của hành vi runtime JVM. Hiểu chúng giúp tránh nhầm chi phí khởi động với chi phí xử lý ổn định, thiết kế benchmark có ý nghĩa và dự báo đúng ngân sách CPU cho cả giai đoạn scale-out lẫn vận hành dài hạn.
