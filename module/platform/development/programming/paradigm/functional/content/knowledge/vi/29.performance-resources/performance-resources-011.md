# Đo bằng JMH, làm nóng JVM và tránh kết quả benchmark sai lệch

Hai phiên bản Java dưới đây cùng thực hiện một ý tưởng: duyệt danh sách số, bỏ số lẻ và cộng bình phương các số chẵn:

~~~java
long total = numbers.stream()
    .filter(n -> n % 2 == 0)
    .mapToLong(n -> (long) n * n)
    .sum();
~~~

~~~java
long total = 0L;
for (int n : numbers) {
    if (n % 2 == 0) {
        total += (long) n * n;
    }
}
~~~

Phiên bản nào nhanh hơn? Câu trả lời **không thể suy ra chỉ từ việc dùng Stream hay vòng lặp**. Kích thước dữ liệu, kiểu collection, mức độ boxing, tối ưu hóa của JIT, trạng thái bộ nhớ đệm, số luồng và cả cách đo đều có thể thay đổi kết quả. Đo bằng một vòng lặp gọi `System.nanoTime()` rồi kết luận “Stream chậm hơn 4 lần” thường chưa đủ cơ sở.

**JMH (Java Microbenchmark Harness)** là công cụ chuyên dụng trong hệ sinh thái OpenJDK để đo các đoạn mã Java nhỏ dưới sự điều khiển của một harness. Nó hỗ trợ làm nóng JVM, đo nhiều lượt, chạy nhiều JVM process riêng, chống một số lỗi đo phổ biến và báo số liệu thống kê. Nhưng JMH **không thể tự cứu** một benchmark có workload sai, đầu vào không đại diện hoặc assertion chưa chứng minh hai thuật toán có cùng ngữ nghĩa.

Bài thuộc chương **Hiệu năng và tài nguyên** của module **FUNCTIONAL_PROGRAMMING**, với mục tiêu nắm tư duy pure function, dữ liệu bất biến, hàm bậc cao, composition, lazy evaluation và đánh đổi khi áp dụng trong Java. Ta dùng **Java 17** để tập trung vào cách kiểm chứng bằng dữ liệu: những abstraction hàm có thể làm chương trình dễ suy luận, song hiệu năng cần được **đo đúng, giải thích đúng và đặt trong bối cảnh đúng**.

Ví dụ chạy JMH sử dụng API `org.openjdk.jmh`. Cần tạo một project benchmark có dependency/annotation processor JMH đúng phiên bản đã chọn. Bài không khẳng định bất kỳ phiên bản JMH cụ thể nào là mới nhất; phiên bản phải được cố định theo build của dự án để có thể tái lập kết quả.

## 1. Mục tiêu học tập

Sau bài, bạn cần có thể:

- Phân biệt **microbenchmark**, **macrobenchmark**, load test, profiling và kiểm thử tính đúng đắn.
- Thiết lập benchmark bằng `@Benchmark`, `@State`, `@Param`, `@Setup` và `@TearDown`.
- Giải thích **làm nóng JVM (warmup)**, tiered compilation, JIT, class loading và tại sao những lần gọi đầu có thể khác trạng thái ổn định.
- Hiểu **fork** là chạy một JVM riêng, khác với iteration hoặc benchmark thread.
- Chọn **Throughput, AverageTime, SampleTime, SingleShotTime** và đơn vị đo phù hợp với câu hỏi.
- Nhận diện **dead-code elimination**, constant folding, escape analysis, benchmark dùng đầu vào quá dễ, cache/branch prediction và tác dụng phụ ngoài ý muốn.
- Sử dụng **giá trị trả về hoặc `Blackhole`** để đảm bảo kết quả được quan sát.
- Kiểm tra cùng ngữ nghĩa giữa `Stream`, primitive stream, vòng lặp và parallel stream trước khi đo.
- Đọc báo cáo **score, error, confidence interval, allocation/op, GC và độ phân tán**, không kết luận dựa trên một con số duy nhất.
- Phân biệt độ trễ một lời gọi với throughput dưới tải và biết khi nào JMH **không phải công cụ đủ để đánh giá hệ thống**.

## 2. Trước khi đo: ta đang muốn trả lời câu hỏi nào?

Đừng bắt đầu bằng `@Benchmark`. Hãy viết câu hỏi có thể bác bỏ:

> “Với 8.192 số nguyên, đã nằm trong bộ nhớ, phiên bản dùng `IntStream` có chi phí trung bình khác phiên bản dùng vòng lặp bao nhiêu trên Java 17, cùng dữ liệu và cùng kết quả?”

Hoặc:

> “Khi nguồn có một triệu phần tử và tính toán mỗi phần tử đủ nặng, `parallelStream()` cải thiện throughput so với xử lý tuần tự trong điều kiện còn CPU rảnh hay không?”

Chưa đủ rõ:

- “Lập trình hàm chậm không?”
- “`map` có tốt hơn `for` không?”
- “Java có nhanh hơn ngôn ngữ X không?”

Những câu ấy trộn nhiều biến số chưa được kiểm soát.

### Phân biệt các kiểu đo

| Loại đo | Mục tiêu | Công cụ/phương pháp thường phù hợp |
| --- | --- | --- |
| **Microbenchmark** | Chi phí của đoạn logic nhỏ, tương đối cô lập | JMH |
| **Macrobenchmark** | Hiệu năng một tác vụ lớn hoặc quy trình hoàn chỉnh | Harness chuyên biệt, dữ liệu thật |
| **Load test** | Throughput, latency, bão hòa, lỗi dưới tải đồng thời | Công cụ sinh tải, hệ thống test cô lập |
| **Profiling** | Nơi CPU, allocation, lock hoặc I/O thực sự tiêu tốn | JFR, async-profiler hoặc profiler phù hợp |
| **Correctness test** | Input/Output và bất biến đúng hay không | JUnit/test thuần/property test |

JMH trả lời những câu hỏi mà workload và harness thật sự mô phỏng. Nó **không tự chứng minh** rằng một lựa chọn sẽ giảm p99 latency của HTTP service nhiều tầng.

## 3. Latency, throughput, allocation và footprint là những đại lượng khác nhau

**Latency** là khoảng thời gian một công việc cần để hoàn tất. **Throughput** là số công việc hoàn tất trong một đơn vị thời gian. **Allocation rate** là lượng bộ nhớ được cấp phát trong một khoảng hoặc cho mỗi operation; **memory footprint** mô tả bộ nhớ đang giữ.

Ví dụ hai cách cài đặt:

- A xử lý 1.000.000 phần tử trong 100 ms và cấp phát ít object.
- B xử lý trong 90 ms nhưng cấp phát một lượng rất lớn object tạm.

Không thể kết luận B “tốt hơn” nếu ứng dụng đang có áp lực GC hoặc giới hạn heap. Cũng không thể suy B tăng throughput của server 11% nếu server bị chặn bởi database.

### Một số đại lượng cần phân biệt

| Đại lượng | Cách hiểu | Bẫy thường gặp |
| --- | --- | --- |
| `ns/op` hoặc `µs/op` | Thời gian trên operation theo định nghĩa benchmark | Không nhất thiết là end-to-end request latency |
| `ops/s` | Số operation mỗi giây | “Operation” phải cùng ngữ nghĩa giữa các benchmark |
| `B/op` | Bytes được cấp phát trên mỗi operation | Không phải heap footprint giữ lại sau GC |
| `alloc.rate` | Tốc độ cấp phát trong giai đoạn đo | Không phải tổng RAM sử dụng |
| `gc.count` / `gc.time` | Sự kiện và thời gian GC trong lần đo | 0 sự kiện không chứng minh không cấp phát |
| p95/p99 latency | Đuôi phân phối thời gian phản hồi | Cần mẫu, workload và cách thu mẫu phù hợp |

Một benchmark có thể **ít allocation hơn nhưng chậm hơn**, hoặc ngược lại. Hãy công bố đại lượng được tối ưu và những đại lượng không được phép xấu đi quá mức.

## 4. Vì sao tự dùng `System.nanoTime()` dễ sai?

Một đoạn đo thường gặp:

~~~java
long start = System.nanoTime();

for (int i = 0; i < 1_000_000; i++) {
    calculate(i);
}

long elapsed = System.nanoTime() - start;
System.out.println(elapsed);
~~~

Đoạn này chưa trả lời đáng tin chi phí `calculate` vì:

1. JVM có thể còn đang **nạp class, khởi tạo dữ liệu và biên dịch JIT**.
2. `calculate(i)` trả kết quả nhưng kết quả bị bỏ, compiler có thể loại bỏ công việc.
3. Giá trị `i` và việc lặp quá đều có thể tạo tình huống khác dữ liệu thực.
4. Một số tối ưu có thể **gộp, thay đổi hoặc đơn giản hóa** vòng lặp.
5. Một lần chạy chịu nhiễu từ GC, OS scheduling, CPU frequency và các process khác.
6. Không có phân tách rõ **warmup** với **measurement**.
7. Một phép đo tổng không cho biết độ phân tán giữa các iteration/JVM process.
8. In kết quả/tạo fixture cũng có thể bị trộn vào vùng đo.

`System.nanoTime()` hữu ích trong nhiều tác vụ đo thời gian thông thường, nhưng một **microbenchmark đáng tin** cần harness và thiết kế thí nghiệm sâu hơn chỉ lấy hiệu hai mốc thời gian.

### Sai nhất là đo một thuật toán không còn chạy

~~~java
// Ví dụ không nên dùng làm bằng chứng hiệu năng:
for (int i = 0; i < 10_000_000; i++) {
    int value = i * 2;
}
~~~

Nếu `value` không bao giờ được dùng, compiler có quyền bỏ công việc không tạo hiệu ứng quan sát. Một benchmark đo “rất nhanh” có thể thực tế đang đo **vòng lặp đã được tối ưu gần như biến mất**.

## 5. JMH quản lý thí nghiệm như thế nào?

JMH tách một phép đo thành các thành phần:

~~~text
Chọn benchmark và tham số
           │
           ▼
       JVM fork 1
           │
       @Setup(Level.Trial)
           │
       warmup iterations
           │
       measurement iterations
           │
       @TearDown(Level.Trial)
           │
           ▼
       JVM fork 2
           │
     (quy trình tương tự)
           │
           ▼
   Tổng hợp thống kê và báo cáo
~~~

Tùy cấu hình, mỗi JVM fork có những thread benchmark và nhiều iteration. JMH giữ **thời gian làm nóng và thời gian đo tách biệt**, điều phối lời gọi `@Benchmark`, thu số liệu và hỗ trợ chạy lại giữa các process để giảm phụ thuộc một trạng thái JVM.

Nó không “vô hiệu hóa mọi tối ưu” — tối ưu JIT là một phần điều ta muốn đo. JMH chỉ giúp đo **công việc thực sự có ý nghĩa và được thiết kế đúng** trong môi trường có thể tái lập hơn.

### Năm khái niệm cần ghi nhớ

- **Benchmark method:** thao tác hoặc lô thao tác được JMH thực thi để đo.
- **Iteration:** một khoảng thực thi benchmark cho warmup hoặc measurement.
- **Fork:** một **JVM process riêng**, với JIT, heap và runtime state riêng.
- **Benchmark thread:** thread chạy benchmark trong một fork.
- **State/fixture:** dữ liệu hoặc tài nguyên được tạo theo một scope và lifecycle.

Đừng đánh đồng “5 warmup iterations” với “5 lời gọi phương thức”: mỗi iteration thông thường gọi benchmark **nhiều lần** trong khoảng thời gian đã chọn.

## 6. Thiết lập một project JMH với Java 17

Một cách thuận tiện là tạo **project JMH riêng** bằng Maven archetype `jmh-java-benchmark-archetype` của OpenJDK JMH. Project mẫu thường cung cấp annotation processing, build plugin và jar chạy benchmark:

~~~text
jmh-study/
  pom.xml
  src/main/java/
    example/
      LoopVsStreamBenchmark.java
  target/
    benchmarks.jar          ← sau khi build bằng cấu hình archetype phù hợp
~~~

Trong build Maven, những thành phần cần có là:

- `org.openjdk.jmh:jmh-core` — API/harness.
- `org.openjdk.jmh:jmh-generator-annprocess` — annotation processor sinh metadata benchmark.
- Cấu hình compiler cho **Java 17** và công cụ đóng gói phù hợp để chạy harness.
- Các phiên bản dependency **được khóa trong `pom.xml`**, tránh tự thay version giữa hai lần đo.

**Không nên chỉ thêm dependency JMH rồi chạy một phương thức `main` gọi trực tiếp benchmark**: như vậy ta bỏ qua lifecycle của harness. Nên dùng archetype, bản build đã cấu hình đầy đủ hoặc thiết lập annotation processing/packaging theo tài liệu của phiên bản JMH được dự án chọn.

Với project mẫu build thành công, quy trình phổ biến là:

~~~bash
mvn clean verify
java -jar target/benchmarks.jar -l
java -jar target/benchmarks.jar LoopVsStreamBenchmark -f 2 -wi 5 -i 5 -w 1s -r 1s -t 1
~~~

Ý nghĩa các cờ:

| Cờ | Ý nghĩa |
| --- | --- |
| `-l` | Liệt kê benchmark harness nhìn thấy |
| `-f 2` | Chạy 2 JVM forks cho mỗi cấu hình tương ứng |
| `-wi 5` | 5 warmup iterations |
| `-i 5` | 5 measurement iterations |
| `-w 1s` | Thời lượng warmup iteration |
| `-r 1s` | Thời lượng measurement iteration |
| `-t 1` | Một benchmark thread |

Tham số dòng lệnh có thể **ghi đè annotation**; hãy giữ cấu hình được dùng trong báo cáo kết quả. Build/jar thực tế tùy project: đường dẫn `target/benchmarks.jar` đúng với cấu hình archetype thông dụng, không phải một tính chất tự có của mọi project Maven.

### Dữ liệu đầu vào và kết quả phải có thể tái lập

Trong repository chuyên dùng để benchmark, nên ghi rõ:

~~~text
JDK: Java 17 (distribution và phiên bản update cụ thể)
JMH: phiên bản cố định trong build
Command line: đầy đủ cờ
CPU/OS/container: môi trường chạy
Input: seed, kích thước, phân bố dữ liệu
Output: score/error, B/op, GC nếu có
~~~

Từ đó, người khác mới biết chính xác **điều kiện của kết luận** thay vì chỉ được xem một bảng số.

## 7. Benchmark tối thiểu: trả kết quả cho harness

~~~java
package example;

import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Warmup;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(2)
public class MinimalJmhBenchmark {

    @Benchmark
    public long arithmetic() {
        long a = System.nanoTime();
        long x = a ^ (a << 7);
        return x + 42L;
    }
}
~~~

Đây là một **mẫu cú pháp JMH**, không phải thí nghiệm có ý nghĩa để so thuật toán: `System.nanoTime()` chính nó là thao tác đọc đồng hồ với chi phí và đặc điểm nền tảng, nên benchmark đang đo cả việc đọc thời gian. Ta sử dụng nó ở đây để làm rõ annotation và việc **trả một giá trị cho harness**; benchmark thực về sau sẽ dùng dữ liệu fixture có kiểm soát.

`@Benchmark` đánh dấu phương thức đo. `@Warmup`, `@Measurement`, `@Fork` và `@BenchmarkMode` quy định harness chạy thế nào. `@OutputTimeUnit` quyết định đơn vị báo cáo thời gian, không biến phép toán thành chạy nanosecond.

## 8. `@State`: dữ liệu fixture thuộc về phạm vi nào?

Một benchmark thường cần dữ liệu được chuẩn bị sẵn **ngoài đoạn đo**:

~~~java
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Level;

@State(Scope.Thread)
public static class InputState {
    @Param({"128", "8192", "262144"})
    public int size;

    public int[] values;

    @Setup(Level.Trial)
    public void prepare() {
        java.util.Random random = new java.util.Random(12345L);
        values = new int[size];

        for (int i = 0; i < size; i++) {
            values[i] = random.nextInt(1000);
        }
    }
}
~~~

Đây là **một lớp `static` lồng bên trong class benchmark** (hoặc có thể viết thành class top-level công khai). `@Param` yêu cầu JMH chạy các cấu hình kích thước khác nhau. `@Setup(Level.Trial)` chuẩn bị array và dữ liệu pseudo-random với seed cố định **trước giai đoạn đo**.

### Các scope quan trọng

| Scope | Ý nghĩa tổng quát | Tình huống |
| --- | --- | --- |
| `Scope.Thread` | Mỗi benchmark thread có state riêng | Tránh tranh chấp mutable state ngoài mục đích test |
| `Scope.Benchmark` | State dùng chung trong một cấu hình benchmark trong fork | Đo cùng một read-only dataset hoặc contention được chủ ý |
| `Scope.Group` | State được chia sẻ giữa các thread cùng group | Kiểm tra tương tác producer–consumer hoặc tranh chấp theo nhóm |

**Scope không biến object mutable thành thread-safe.** Nếu dùng `Scope.Benchmark` và nhiều thread cùng sửa `ArrayList`, benchmark có thể chứa race condition ngay từ thiết kế. Hãy chọn state theo hành vi thực cần đo.

### Không đưa việc tạo data vào benchmark nếu chỉ muốn đo xử lý

Nếu mục tiêu là so tốc độ xử lý mảng đã có, đừng để một phương án cấp phát Random/array trong thân `@Benchmark` còn phương án kia dùng mảng chuẩn bị sẵn. Việc tạo fixture phải giống nhau hoặc tách thành câu hỏi đo khác.

## 9. `@Setup` và `@TearDown`: chọn mức vòng đời chính xác

JMH cung cấp các mức lifecycle:

| Level | Khi nào gọi? | Cảnh báo |
| --- | --- | --- |
| `Level.Trial` | Ở đầu/cuối một trial của cấu hình | Thích hợp dữ liệu cố định, tài nguyên có vòng đời dài |
| `Level.Iteration` | Trước/sau từng iteration | Dùng để reset dữ liệu giữa các khoảng đo |
| `Level.Invocation` | Trước/sau từng lời gọi `@Benchmark` | Overhead và cơ chế đo có thể ảnh hưởng kết quả rất nhỏ |

Ví dụ state mutable cần reset:

~~~java
@State(Scope.Thread)
public static class MutableState {
    int counter;

    @Setup(Level.Iteration)
    public void reset() {
        counter = 0;
    }
}

@Benchmark
public int increment(MutableState state) {
    return ++state.counter;
}
~~~

Benchmark này đo phép tăng trên **state thay đổi theo nhiều lời gọi trong một iteration**, không phải luôn tăng từ 0. Nếu muốn đo chính xác “tạo counter mới rồi tăng một lần”, thiết kế workload khác; đừng chỉ đặt `@Setup(Level.Invocation)` rồi tin rằng mọi chi phí setup đều biến mất khỏi hiệu ứng vi mô.

### Tránh `Level.Invocation` khi đo thao tác quá nhỏ

`Level.Invocation` có thể hữu ích cho các phép thử đòi hỏi reset rất chính xác, nhưng setup/teardown giữa mỗi lời gọi có chi phí và làm biến dạng việc CPU/JIT quan sát workload. Nếu benchmark chỉ mất vài nanosecond, thao tác lifecycle này cần được phân tích đặc biệt cẩn thận.

### Đóng tài nguyên ở đúng owner

~~~java
@State(Scope.Thread)
public static class ResourceState {
    java.util.concurrent.ExecutorService executor;

    @Setup(Level.Trial)
    public void open() {
        executor = java.util.concurrent.Executors
            .newSingleThreadExecutor();
    }

    @TearDown(Level.Trial)
    public void close() {
        executor.shutdownNow();
    }
}
~~~

Đoạn này minh họa lifecycle (cần import annotation tương ứng). Nó **không** có nghĩa nên tạo executor riêng cho từng thread nếu ứng dụng thật dùng một pool chia sẻ. Fixture phải mô phỏng **ownership và concurrency thật** của hệ thống.

## 10. Warmup: JVM không thực thi cùng một kiểu máy ngay từ lời gọi đầu

Khi bắt đầu chạy mã Java, JVM có thể cần:

- Load, link và initialize các class.
- Khởi tạo nhiều thành phần runtime.
- Diễn dịch bytecode trong giai đoạn đầu.
- Thu thập thông tin tần suất và type profile của đường chạy.
- Biên dịch/tối ưu hóa các đoạn nóng bằng JIT.
- Thay phiên bản mã máy khi có thêm profile hoặc giả định tối ưu không còn đúng.
- Kích hoạt GC, cấp phát các vùng bộ nhớ và làm nóng cache CPU.

Trên HotSpot thường gặp, **tiered compilation** có thể dùng các tầng biên dịch khác nhau, trong đó C1 và C2 đóng vai trò khác nhau. Các chi tiết và ngưỡng phụ thuộc cấu hình JVM; không có một số lần gọi cố định nào bảo đảm “JIT đã tối ưu xong”.

~~~text
Khởi động JVM
  │
  ├── class loading / initialization
  ├── interpreter / compilation mức đầu
  ├── profiling đường chạy nóng
  ├── optimized machine code
  └── recompile/deoptimization (nếu profile thay đổi)
                             │
                             ▼
                  measurement ổn định hơn
~~~

Vì vậy JMH tách **warmup iterations** khỏi **measurement iterations**. Mục tiêu thường là đo trạng thái steady-state, không trộn thời gian khởi động vào giá trị microbenchmark.

### Warmup không đảm bảo hệ thống đã tuyệt đối ổn định

- Workload có quá nhiều path, các nhánh hiếm chưa được warmup.
- Bộ nhớ đầu vào vượt cache theo một số cấu hình nhưng không theo cấu hình khác.
- GC chưa xảy ra trong warmup nhưng lại xuất hiện trong measurement.
- Compiler có thể tối ưu/deopt sau khi measurement bắt đầu.
- CPU frequency, nhiệt độ và OS scheduler vẫn thay đổi.

Hãy **nhìn kết quả từng iteration**, log/profiling khi cần, không tự coi “5 warmup” là một định luật.

## 11. Fork: JVM mới, không phải thread mới

`@Fork(2)` thường yêu cầu chạy benchmark trong **hai JVM process riêng**, mỗi process có JIT profile, heap và nhiều trạng thái runtime riêng.

~~~java
@Fork(3)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
public class ForkExample {
    @Benchmark
    public int work() {
        return 3 * 7;
    }
}
~~~

Đây vẫn là **ví dụ hình thức annotation**: `3 * 7` có thể constant-fold thành `21`, không phải benchmark phép nhân thực. Nó cho thấy ba khái niệm khác nhau:

| Thành phần | Giá trị minh họa | Ý nghĩa |
| --- | --- | --- |
| Fork | 3 | Số JVM process cho cấu hình |
| Warmup iteration | 5 mỗi fork | Khoảng làm nóng không dùng làm score chính |
| Measurement iteration | 8 mỗi fork | Khoảng thu điểm đo |

### Tại sao một JVM process duy nhất có thể đánh lừa?

- JIT đã có profile từ lần đo trước.
- Các benchmark chạy trong cùng process có thể ảnh hưởng heap, cache hoặc các class đã load.
- Một fork gặp GC/OS noise ngẫu nhiên.
- Thứ tự benchmark vô tình tạo điều kiện thuận lợi cho một phương án.

Chạy nhiều fork **không loại bỏ mọi nhiễu**, nhưng tạo cơ hội đánh giá chênh lệch giữa các trạng thái JVM độc lập.

JMH có thể hỗ trợ **warmup forks** riêng hoặc JVM arguments theo cấu hình; khi dùng, phải báo rõ vì mỗi lựa chọn thay đổi thí nghiệm. Với các kết quả nghiêm túc, tránh đặt `-f 0` theo thói quen rồi mặc nhiên coi số đo là độc lập.

## 12. Chọn `@BenchmarkMode` theo câu hỏi

~~~java
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Mode;

@BenchmarkMode(Mode.Throughput)
public class ThroughputExample {
    // Các phương thức @Benchmark được định nghĩa tại đây.
}
~~~

JMH có nhiều chế độ đo:

| Mode | Báo cáo thường gặp | Câu hỏi phù hợp |
| --- | --- | --- |
| `Mode.Throughput` | `ops/s` (hoặc operations/đơn vị thời gian) | Trong khoảng đo, hoàn thành bao nhiêu operation? |
| `Mode.AverageTime` | `ns/op`, `µs/op`, ... | Thời gian trung bình cho một operation là bao nhiêu? |
| `Mode.SampleTime` | Phân bố mẫu thời gian, percentiles khi được xuất phù hợp | Có độ phân tán/đuôi thời gian thế nào? |
| `Mode.SingleShotTime` | Thời gian cho một lần thực thi/lô thực thi | Khảo sát thao tác dài hoặc cold-start khi thiết kế phù hợp |
| `Mode.All` | Nhiều kiểu đo | Chi phí lớn; không dùng vô tội vạ |

### Throughput không phải nghịch đảo của latency end-to-end trong mọi tình huống

Với một thread chạy operation tuần tự không chồng lấp và một định nghĩa operation thống nhất, có quan hệ xấp xỉ giữa thời gian trung bình và throughput. Nhưng khi có **nhiều benchmark threads**, task bất đồng bộ, queue hoặc I/O, không thể lấy `1 / throughput` rồi tự gọi đó là latency của một request hoàn chỉnh.

Ví dụ một benchmark chỉ đo lời gọi:

~~~java
@Benchmark
public java.util.concurrent.CompletableFuture<String> submit() {
    return client.loadAsync("item");
}
~~~

Nếu phép gọi chỉ **gửi tác vụ rồi trả future**, JMH có thể đo chủ yếu **chi phí submit**, không phải lúc kết quả từ network hoàn thành. Benchmark này cũng có nguy cơ tích lũy nhiều task chưa hoàn tất, thay đổi workload và tiêu tốn bộ nhớ.

Muốn đo latency truy vấn bất đồng bộ, cần xác định thời điểm tính từ lúc gửi đến lúc hoàn tất, hạn mức in-flight, kết quả được tiêu thụ và bộ điều phối riêng. JMH không tự biến `Future` được trả về thành “đã chờ truy vấn xong”.

## 13. Số thread của JMH và số thread bên trong thuật toán

JMH có cấu hình số benchmark thread (ví dụ `-t 4` hoặc annotation `@Threads`). Điều này cho phép nhiều thread **gọi cùng benchmark method** theo mô hình harness. Nhưng nếu chính benchmark method cũng gọi `parallelStream()`, có **hai mức song song**:

~~~text
JMH benchmark threads
     ├── Thread A ──► parallelStream() ──► Fork/Join workers
     ├── Thread B ──► parallelStream() ──► Fork/Join workers
     └── Thread C ──► parallelStream() ──► Fork/Join workers
~~~

Không nên hiểu `-t 4` là “stream chỉ có bốn worker”, cũng không nên giả định tăng JMH threads sẽ làm phép tính per-operation nhanh hơn. Có thể nó làm tăng **tranh chấp common pool, cache, băng thông bộ nhớ và contention**.

Khi muốn so **thời gian xử lý một tập dữ liệu** của `stream` và `parallelStream`, một phép thử khởi đầu hợp lý là `-t 1`. Khi muốn đo **throughput của nhiều request đồng thời**, cấu hình nhiều benchmark threads có thể hữu ích, nhưng phải mô hình hóa workload giống hệ thống thật.

### `@State` phải phù hợp mức concurrency

`Scope.Thread` cấp state riêng theo benchmark thread. `Scope.Benchmark` chia sẻ state giữa threads. Với mảng chỉ đọc, chia sẻ có thể hợp lệ; với bộ đếm mutable, nó tạo contention hoặc race nếu không có đồng bộ thích hợp.

Đừng vô tình chuyển `Scope.Thread` thành `Scope.Benchmark` rồi tuyên bố throughput của thuật toán giảm vì “lập trình hàm chậm”; có thể benchmark đã đưa vào một nút cổ chai **không tồn tại trong thuật toán gốc**.

## 14. Dead-code elimination: benchmark đo một phép tính đã bị bỏ

Compiler được phép loại những việc không ảnh hưởng hành vi quan sát được. Đặc biệt, nếu một kết quả được tạo ra rồi **không sử dụng**, đoạn code đo có thể bị đơn giản hóa quá mức.

~~~java
@Benchmark
public void wrongIgnoredResult() {
    long total = 0L;
    for (int i = 0; i < 1_000; i++) {
        total += i * 7L;
    }
    // Không dùng total: công việc có thể bị loại bỏ.
}
~~~

Đừng lấy số liệu của benchmark này làm tốc độ tính tổng. Cách sửa đơn giản nhất là **trả kết quả**:

~~~java
@Benchmark
public long returnResult() {
    long total = 0L;
    for (int i = 0; i < 1_000; i++) {
        total += i * 7L;
    }
    return total;
}
~~~

JMH có cơ chế nhận kết quả trả về nhằm tránh một dạng loại bỏ kết quả, nhưng ví dụ trên vẫn có thể được compiler **constant-fold** vì nội dung vòng lặp hoàn toàn xác định. Trả giá trị là **điều kiện cần** trong nhiều trường hợp, **không phải lá chắn chống mọi tối ưu**.

### Không sửa bằng cách in ra mỗi vòng lặp

~~~java
@Benchmark
public void wrongWithPrint() {
    System.out.println(expensiveCalculation());
}
~~~

Khi đó ta đo cả **đồng bộ hóa và I/O của `System.out`**; khác biệt giữa hai thuật toán có thể bị chi phí console lấn át. Ghi log, cập nhật DB và mở file trong benchmark cũng làm thay đổi workload.

## 15. Constant folding và input quá dễ đoán

Một benchmark:

~~~java
@Benchmark
public int fixedArithmetic() {
    return (10 + 20) * 30;
}
~~~

có thể chỉ trả **hằng số 900** sau tối ưu. Nó không chứng minh mọi phép nhân Java trong ứng dụng diễn ra với chi phí gần bằng không.

Tương tự:

~~~java
@Benchmark
public int fixedStringLength() {
    return "FUNCTIONAL".length();
}
~~~

chuỗi là literal cố định và `String.length()` có thể được tối ưu mạnh. Nếu ứng dụng thật xử lý chuỗi từ request hoặc dữ liệu file, benchmark trên **không đại diện**.

### Sử dụng `@Param` và fixture có dữ liệu thực sự

~~~java
@State(Scope.Thread)
public static class LengthState {
    @Param({"alpha", "functional-programming", "benchmark"})
    public String input;
}

@Benchmark
public int measuredLength(LengthState state) {
    return state.input.length();
}
~~~

Chú ý: `@Param` không có nghĩa compiler **không thể tối ưu gì**. JVM có thể inlining, hoist hoặc tối ưu khi điều kiện cho phép; đó chính là hành vi cần quan sát nếu workload thật tương tự. Mục tiêu là **đầu vào đủ đại diện và kết quả được sử dụng**, không phải ép Java phải chạy chậm để trông “thật”.

### Không làm dữ liệu quá ngẫu nhiên nếu ứng dụng thật có cấu trúc

Nếu một parser production thường gặp 95% input hợp lệ, benchmark chỉ dùng chuỗi ngẫu nhiên lỗi trong mọi lần sẽ đo **đường đi exception** thay vì đường phổ biến. Nếu dữ liệu phần lớn đã được cache, benchmark chỉ tạo object mới toàn bộ thời gian có thể đo một workload khác.

Phân bố đầu vào, tỷ lệ hit/miss, độ dài chuỗi, kích thước collection và tỷ lệ nhánh đúng/sai cần phản ánh **câu hỏi đã đặt ra**.

## 16. `Blackhole`: dùng kết quả mà không trộn I/O vào phép đo

Khi benchmark cần tạo nhiều giá trị khác nhau, JMH cung cấp `org.openjdk.jmh.infra.Blackhole`:

~~~java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.infra.Blackhole;

@Benchmark
public void consumeItems(Blackhole blackhole) {
    for (int i = 0; i < 100; i++) {
        long candidate = ((long) i + 17L) * 31L;
        blackhole.consume(candidate);
    }
}
~~~

`Blackhole.consume(...)` cho JMH một nơi **tiêu thụ các kết quả**, để compiler không tự do coi chúng là hoàn toàn không quan sát được. Nó có chi phí và cơ chế triển khai riêng, nên không phải lúc nào dùng `Blackhole` cũng tốt hơn **trả kết quả cuối**.

### Khi nào ưu tiên trả về?

Nếu benchmark thực sự là “tính một checksum từ mảng”, có thể viết:

~~~java
@Benchmark
public long checksum(InputState state) {
    long hash = 0L;
    for (int value : state.values) {
        hash = hash * 31L + value;
    }
    return hash;
}
~~~

Điều này rõ ràng và giúp JMH quan sát kết quả. `InputState` ở đây là state định nghĩa trong một lớp benchmark như mục 8; code là đoạn minh họa riêng.

### Không lạm dụng `Blackhole.consumeCPU`

JMH có phương tiện tạo tiêu thụ CPU nhân tạo để kiểm soát một số kịch bản, nhưng **đừng thay thuật toán thực bằng thao tác bận chờ** rồi suy ra tốc độ của parser, mapper hay database. Công việc giả có thể thích hợp để kiểm tra harness hoặc mô hình hóa tỷ lệ CPU, nhưng không thay workload thực khi đánh giá lựa chọn thiết kế.

## 17. Ví dụ hoàn chỉnh: vòng lặp so với `IntStream`

Đây là một lớp JMH có thể đặt trong file:

~~~text
src/main/java/example/LoopVsStreamBenchmark.java
~~~

Nó đo cùng một phép tính trên **mảng số nguyên đã chuẩn bị sẵn**. Các phương thức cùng duyệt toàn bộ phần tử, chọn số chẵn, tính bình phương và cộng vào `long`.

~~~java
package example;

import java.util.Arrays;
import java.util.Random;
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
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(2)
public class LoopVsStreamBenchmark {

    @Param({"128", "8192", "262144"})
    public int size;

    private int[] values;

    @Setup(Level.Trial)
    public void prepare() {
        Random random = new Random(2026L);
        values = new int[size];

        for (int i = 0; i < values.length; i++) {
            values[i] = random.nextInt(1000);
        }
    }

    @Benchmark
    public long loop() {
        long sum = 0L;

        for (int n : values) {
            if ((n & 1) == 0) {
                sum += (long) n * n;
            }
        }

        return sum;
    }

    @Benchmark
    public long intStream() {
        return Arrays.stream(values)
            .filter(n -> (n & 1) == 0)
            .mapToLong(n -> (long) n * n)
            .sum();
    }

    @Benchmark
    public long parallelStream() {
        return Arrays.stream(values)
            .parallel()
            .filter(n -> (n & 1) == 0)
            .mapToLong(n -> (long) n * n)
            .sum();
    }
}
~~~

### Vì sao thiết kế này có ý nghĩa?

1. Cùng một `values` và cùng logic chọn số chẵn.
2. `Random` với seed cố định chỉ chạy ở `@Setup(Level.Trial)`.
3. `int[]` tránh khác biệt của boxing khi tập trung đo **vòng lặp vs primitive Stream**.
4. Cả ba phương thức đều trả một `long` có nghĩa.
5. Không có log, mạng, database hay mutex được thêm vào vùng đo.
6. `@Param` cho ba cỡ dữ liệu để quan sát khi overhead của stream/parallel có hoặc không bù được.
7. Tổng lớn nhất của các đầu vào đã tạo nằm rất xa giới hạn `long`, nên kết quả không bị overflow trong phạm vi fixture.

### Vì sao chưa thể kết luận sau khi xem code?

JIT có thể tối ưu vòng lặp hoặc stream khác nhau; parallel stream phải chia và gộp dữ liệu; bộ nhớ đệm có thể ảnh hưởng các kích thước. Câu hỏi “nhanh hơn bao nhiêu” chỉ trả lời được bằng số đo trong môi trường và cấu hình đã công bố.

### Lệnh chạy gợi ý cho project JMH đã build

~~~bash
mvn clean verify
java -jar target/benchmarks.jar LoopVsStreamBenchmark -f 2 -wi 5 -i 5 -w 1s -r 1s -t 1
java -jar target/benchmarks.jar LoopVsStreamBenchmark -f 2 -wi 5 -i 5 -prof gc
~~~

Lệnh thứ hai bật profiler phân bổ/GC của JMH, có thể yêu cầu hỗ trợ/điều kiện tương ứng của JVM. Không chạy ví dụ và tự bịa số liệu benchmark; phần tiếp theo sẽ minh họa **cách đọc kết quả giả định**, không phải kết quả đã đo.

## 18. Test tính đúng đắn trước khi đọc một kết quả benchmark

Benchmark không phải correctness test. Trước khi so tốc độ, hãy kiểm tra cùng đầu vào cho kết quả giống nhau.

Với class ở mục 17, có thể viết một chương trình kiểm tra riêng:

~~~java
package example;

public final class VerifyBenchmarkSemantics {
    public static void main(String[] args) {
        LoopVsStreamBenchmark benchmark =
            new LoopVsStreamBenchmark();

        benchmark.size = 8192;
        benchmark.prepare();

        long expected = benchmark.loop();
        long sequential = benchmark.intStream();
        long parallel = benchmark.parallelStream();

        if (expected != sequential || expected != parallel) {
            throw new AssertionError(
                "implementations differ in result"
            );
        }

        System.out.println("Same result: " + expected);
    }
}
~~~

Đây là **một correctness check sử dụng lại logic**, không dùng `main` này để đo hiệu năng. Trong project thật, có thể chuyển thành test JUnit gọi các hàm thuật toán độc lập khỏi lớp JMH, giảm nguy cơ benchmark và code production lệch nhau.

Các trường hợp cần thử thêm: mảng rỗng, một phần tử, toàn số chẵn, toàn số lẻ, ngưỡng số lớn, nhiều kích thước và một phân bố dữ liệu khác. Nếu so hai cách xử lý có tác dụng phụ hoặc thứ tự quan trọng, còn phải kiểm tra **số lần/ thứ tự hiệu ứng** theo hợp đồng.

## 19. Boxing: `Stream<Integer>` không giống `IntStream`

Một biến thể khác dùng đối tượng `Integer`:

~~~java
import java.util.List;
import java.util.stream.Collectors;

List<Integer> boxed = values.stream()
    .map(n -> n * 2)
    .collect(Collectors.toList());
~~~

Ở đây `values` được giả định là `List<Integer>`, không phải `int[]` của ví dụ trước. `Stream<Integer>` mang các reference tới object wrapper. `IntStream` truyền primitive `int` trong API của nó; hai thiết kế có thể khác **allocation, truy cập bộ nhớ và overhead boxing/unboxing**.

### Đo đúng câu hỏi

Nếu muốn biết “chi phí khi chuyển dữ liệu primitive sang boxed là bao nhiêu?”, thiết kế các benchmark có chủ đích để so:

~~~java
// Duyệt primitive:
Arrays.stream(intArray).map(n -> n * 2).sum();

// Tạo Stream<Integer> bằng boxing:
Arrays.stream(intArray).boxed()
    .map(n -> n * 2)
    .mapToInt(Integer::intValue)
    .sum();
~~~

Không tự suy rằng mỗi phần tử sẽ tạo đúng một object wrapper trong mọi lần chạy: giá trị cache của `Integer`, escape analysis, tối ưu JIT và tình huống sử dụng kết quả có thể làm allocation thực tế khác dự đoán từ cú pháp. Nếu allocation là điều cần biết, hãy **đo với `-prof gc`** và giải thích kết quả theo workload.

### Tránh benchmark “hai thuật toán khác nhau”

Nếu phương án A dùng `IntStream` và B dùng `Stream<Integer>` nhưng một trong hai còn gọi parser, sort hoặc tạo list, kết quả **không chỉ phản ánh overhead boxing**. Muốn kết luận về nguyên nhân cụ thể, hãy thay **một biến mỗi lần** hoặc tách nhiều thí nghiệm.

## 20. Chọn kích thước và phân bố đầu vào có ý nghĩa

Một lớp benchmark chỉ đo `size = 10` có thể cho kết luận khác với `size = 1_000_000`. Một lần chạy trên toàn số chẵn có hành vi nhánh khác với dữ liệu phân bố 50% chẵn và 50% lẻ.

### Bốn chiều dữ liệu thường quan trọng

| Chiều | Ví dụ | Ảnh hưởng |
| --- | --- | --- |
| **Size** | 16, 1.024, 1.000.000 | Overhead cố định vs chi phí theo phần tử |
| **Distribution** | 0%, 50%, 100% lọc giữ | Branch prediction, lượng công việc downstream |
| **Shape** | Array, ArrayList, LinkedList, map, tree | Cache locality, chi phí duyệt |
| **Lifetime** | Object đã tồn tại vs tạo mới | Allocation, cache, GC, escape analysis |

Khi kiểm tra `filter` trên dữ liệu production thường có 90% phần tử đạt điều kiện, một fixture 50/50 chỉ là **một scenario khác**, không phải “ngẫu nhiên nên đại diện mọi thứ”.

### Đừng đưa Random vào mỗi invocation nếu đang đo pipeline

~~~java
@Benchmark
public long wrongRandomInside() {
    java.util.Random random = new java.util.Random();
    int[] input = random.ints(10_000).toArray();
    return java.util.Arrays.stream(input).sum();
}
~~~

Benchmark này đo cả **khởi tạo random, cấp phát mảng, sinh giá trị và tính tổng**. Nó không sai nếu **đó chính là bài toán cần đo**, nhưng sai nếu được giới thiệu như phép đo thuần của `Arrays.stream(input).sum()`.

**Thiết kế đúng là định nghĩa workload trước, rồi chủ động quyết định có tính setup/allocation vào operation hay không.**

## 21. Đo allocation và GC bằng profiler

Một lý do thường được đưa ra khi cân nhắc phong cách hàm trong Java là số lượng **đối tượng trung gian**. Nhưng cú pháp `map`, `filter` hoặc một lambda chưa đủ để xác định **thực tế cấp phát bao nhiêu byte** sau tối ưu JIT.

JMH có profiler liên quan đến GC, thường chạy bằng:

~~~bash
java -jar target/benchmarks.jar LoopVsStreamBenchmark -prof gc -f 2 -wi 5 -i 5
~~~

Tùy JMH/JVM, báo cáo có thể chứa những chỉ số như:

~~~text
gc.alloc.rate
gc.alloc.rate.norm
gc.count
gc.time
~~~

`gc.alloc.rate.norm` thường được dùng để đọc **allocation được chuẩn hóa theo operation**, chẳng hạn `B/op`. `gc.count` và `gc.time` liên quan các sự kiện GC trong phép đo. Tên đơn vị/khả năng profiler có thể khác theo môi trường, vì vậy cần đọc header của output thật.

### Allocation không đồng nghĩa rò rỉ bộ nhớ

Giả sử:

~~~text
Phương án A: 100 B/op, trả kết quả trong 4 µs/op
Phương án B: 800 B/op, trả kết quả trong 3 µs/op
~~~

Đây là **số giả định để minh họa**, không phải kết quả benchmark đã chạy. Phương án B cấp phát nhiều hơn nhưng có thời gian trung bình nhỏ hơn. Nó có thể tốt cho một workload rất ít yêu cầu, song có thể tạo áp lực GC khi throughput tăng.

**Memory leak** là hiện tượng object không còn cần dùng vẫn bị giữ tham chiếu, làm bộ nhớ giữ lại tăng ngoài ý muốn. **Allocation rate cao** có thể có nhiều object ngắn hạn được giải phóng thành công; hai vấn đề không đồng nhất.

### Vì sao `gc.count = 0` không chứng minh không allocation?

Trong một khoảng đo ngắn, heap còn đủ chỗ nên chưa cần GC. Program vẫn có thể tạo rất nhiều object. Hãy kết hợp **B/op, allocation rate, thời gian GC và dữ liệu thực tế** thay vì suy luận từ một counter.

### Profiler cũng ảnh hưởng hệ thống

Một số profiler có overhead hoặc cần quyền truy cập/cấu hình JVM tương ứng. Vì vậy:

1. Dùng profile để **tìm nguyên nhân**.
2. Đo lại baseline với cùng môi trường khi cần so score.
3. Ghi rõ profiler đã bật trong lần đo nào.

Không tự động trộn mọi score khi có profiler với score khi không có profiler mà không công bố điều kiện.

## 22. Escape analysis, scalar replacement và các object “nhìn thấy trong code”

Java có thể tối ưu những allocation nếu chứng minh object **không cần tồn tại như một object riêng có danh tính quan sát được** trong một trường hợp cụ thể.

~~~java
record Pair(int a, int b) {}

static int addPair(int left, int right) {
    Pair pair = new Pair(left, right);
    return pair.a() + pair.b();
}
~~~

Về mã nguồn, `new Pair(...)` xuất hiện. Nhưng nếu `Pair` không thoát ra ngoài phương thức hoặc không cần identity thực, JIT có thể dùng kỹ thuật như **escape analysis/scalar replacement** để làm giảm hoặc loại allocation trong mã máy.

Không có lời hứa rằng **mọi record** được loại allocation; điều đó phụ thuộc cách dùng, JIT, inlining và bối cảnh runtime.

### Vì sao benchmark dễ đo sai object allocation?

Nếu tạo object rồi không cho nó thoát:

~~~java
@Benchmark
public int constructAndRead() {
    Pair pair = new Pair(10, 20);
    return pair.a() + pair.b();
}
~~~

compiler có thể tối ưu mạnh cả việc tạo object và phép cộng. Benchmark này trả lời chi phí **của biểu thức trong bối cảnh JIT đó**, không nhất thiết là “chi phí cấp phát mọi Pair trong production”.

Nếu ứng dụng thật lưu các `Pair` vào collection, cache hoặc gửi qua API khác, khả năng object thoát ra khác, có thể khiến allocation thực. Một phép đo về “xây 100.000 record giữ lại” cần đảm bảo dữ liệu thật sự được **giữ làm output**, không bị tối ưu mất.

### Đánh đổi của purity

Phong cách hàm khuyến khích tạo giá trị mới thay vì sửa dữ liệu chia sẻ, thường dễ suy luận và an toàn hơn trong môi trường đồng thời. Chi phí cấp phát cần được đo trên **dạng dữ liệu và vòng đời thực tế**. Không suy “bất biến chậm vì luôn copy toàn bộ” — persistent data structures, sharing và tối ưu JIT có thể thay đổi chi phí đáng kể; cũng không suy “JIT sẽ xóa mọi cấp phát”.

## 23. CPU cache, locality và bộ nhớ có thể lấn át overhead lambda

Một phần quan trọng của hiệu năng hiện đại là cách dữ liệu đi qua các tầng bộ nhớ:

~~~text
CPU register
     │
   L1 cache
     │
   L2 cache
     │
   L3 cache
     │
     RAM
~~~

Dữ liệu liên tiếp trong `int[]` thường có **locality** tốt hơn một mạng object liên kết theo tham chiếu. Nhưng khi benchmark mảng rất nhỏ, mọi thứ có thể nằm trong cache; khi mảng lớn, chi phí truy cập RAM và băng thông có thể chi phối.

### Ví dụ hai cấu trúc có thể khác nhau

~~~java
int[] primitive = new int[100_000];
java.util.List<Integer> objects =
    new java.util.ArrayList<>(100_000);
~~~

`int[]` lưu primitive liên tiếp. `ArrayList<Integer>` có một mảng reference và các giá trị dạng wrapper; cách sử dụng bộ nhớ phụ thuộc wrapper reuse và triển khai. Nếu so một thuật toán xử lý `int[]` với thuật toán xử lý `List<Integer>`, kết quả đã trộn **sự khác nhau về cấu trúc dữ liệu** với **kiểu pipeline**.

### Đừng ép kích thước nhỏ hơn cache chỉ để thấy số đẹp

Nếu workload thật xử lý 50 MB dữ liệu mỗi request, benchmark trên 64 phần tử nằm trong cache chỉ nói về một trường hợp khác. Ngược lại, khi service thật xử lý 20 phần tử, benchmark dữ liệu 50 MB có thể phóng đại tác động memory bandwidth.

### False sharing trong benchmark đồng thời

Khi nhiều thread cập nhật những trường khác nhau nhưng nằm gần nhau trên cùng cache line, có thể phát sinh **false sharing**: các core phải phối hợp bộ nhớ cache dù logic không chia sẻ đúng một biến.

Nó là một nguồn chênh lệch đáng xem xét trong benchmark nhiều thread/counters. Nhưng đừng lập tức thêm padding hoặc annotation nội bộ của JVM để chữa một kết quả chưa được profile; có thể bottleneck thực là lock, heap allocation hoặc I/O.

## 24. Branch prediction và chọn input có phân bố đúng

Hai phiên bản `filter` có cùng số lượng phần tử có thể có tốc độ khác nhau vì thứ tự giá trị tạo **mẫu nhánh** khác nhau.

~~~java
int[] predictable = {0, 2, 4, 6, 8, 10, 12, 14};
int[] mixed = {0, 7, 4, 3, 12, 1, 8, 9};
~~~

Nếu code kiểm tra `(n & 1) == 0`, mảng đầu chỉ vào nhánh true, trong khi mảng thứ hai có các nhánh xen kẽ. Một JIT/CPU có thể tối ưu/đoán nhánh tốt hơn với dữ liệu có quy luật. Điều đó không tự chứng minh cách viết `if` tốt hay xấu; nó chứng minh **phân bố dữ liệu thuộc workload**.

### Thiết kế kịch bản riêng

- Toàn phần tử hợp lệ.
- Toàn phần tử không hợp lệ.
- Tỷ lệ 50/50 nhưng đầu vào trộn.
- Tỷ lệ 50/50 nhưng nhóm liên tiếp.
- Phân bố gần production, được tạo bằng seed cố định.

Nếu mục tiêu là tối ưu một parser gặp 95% yêu cầu thành công, hãy báo kết quả **trong phân bố 95/5** và có thể kèm kịch bản biên. Không nên gộp các scenario có chi phí khác nhau thành một “điểm tốc độ parser” mơ hồ.

## 25. Benchmark có vòng lặp bên trong: một invocation làm bao nhiêu việc?

Trong một phương thức:

~~~java
@Benchmark
public long batch1000(InputState state) {
    long total = 0L;
    for (int i = 0; i < 1_000; i++) {
        total += state.values[i % state.values.length];
    }
    return total;
}
~~~

JMH coi **một lần gọi `batch1000` là một invocation**. Nếu report là `µs/op`, “op” ở đây mặc định là **một lô gồm 1.000 lượt cộng**, không phải một phép cộng riêng lẻ.

### Ngộ nhận cần tránh

~~~text
Benchmark A: một invocation = đọc 1 phần tử
Benchmark B: một invocation = đọc 1.000 phần tử
~~~

So trực tiếp `ops/s` của A và B rồi nói A nhanh hơn 1.000 lần là **so khác đơn vị công việc**.

JMH có annotation `@OperationsPerInvocation` để khai báo số operation logic khi phù hợp, nhưng người viết phải đảm bảo việc chia/chuẩn hóa tương ứng thật với workload. Không tự động gắn giá trị 1.000 nếu mỗi vòng lặp thực hiện một lượng việc khác hoặc có early exit.

### Đừng dùng loop batching để che biến đổi trạng thái

Nếu `state.values` bị sửa mỗi vòng, iteration sau có input khác iteration trước. Benchmark có thể đo một hệ thống đang ấm dần, cache đầy hoặc dữ liệu thay đổi, không phải một operation thống nhất.

Khi batching, hãy thiết kế:

1. **Nội dung một logical operation** là gì?
2. Một invocation chứa bao nhiêu operation logic?
3. Các operation có độc lập không hay chia sẻ state?
4. Kết quả được quan sát và kiểm tra đúng không?
5. Cách báo `B/op`/`ns/op` đã khớp đơn vị chưa?

## 26. `parallelStream`, JMH và sự tranh chấp common pool

Trong triển khai JDK thông dụng, ordinary parallel streams dùng cơ chế Fork/Join và thường sử dụng nhóm luồng dùng chung. Một benchmark đo `parallelStream()` cần đặc biệt lưu ý:

- **Một method invocation** có thể thực thi trên nhiều worker.
- Worker là tài nguyên dùng chung trong JVM; benchmark khác hoặc async task có thể cạnh tranh.
- JMH `-t N` tạo nhiều benchmark threads, mỗi thread có thể khởi tạo pipeline song song riêng.
- Thao tác `sorted`, `distinct`, `limit`, `forEachOrdered` có thể cần phối hợp theo encounter order.
- `Spliterator` của nguồn quyết định khả năng chia dữ liệu.
- Callback có trạng thái mutable dùng chung có thể khiến kết quả **sai**, trước cả chuyện hiệu năng.

### So sánh có ý nghĩa

Chạy `-t 1` cho ba phương án `loop`, `intStream` và `parallelStream` trong ví dụ mục 17 để kiểm tra **latency một lô dữ liệu** khi ít cạnh tranh. Sau đó, nếu ứng dụng production nhận nhiều request đồng thời, chạy một thí nghiệm khác với **số thread, tải hỗn hợp và mức CPU phù hợp**.

Đừng công bố một kết luận duy nhất từ hai thí nghiệm có mục tiêu khác nhau.

### Không tự nhét I/O vào benchmark CPU

~~~java
@Benchmark
public java.util.List<Customer> wrongMixedWorkload() {
    return ids.parallelStream()
        .map(repository::load) // Có thể blocking I/O.
        .toList();
}
~~~

Đây là **mã minh họa** với `ids`, `Customer` và `repository` do ứng dụng cung cấp. Nó đo nhiều yếu tố: I/O, connection pool, thread blocking, server ngoài và phần overhead Stream. Nếu muốn đánh giá một thuật toán FP thuần, tách việc lấy dữ liệu ra khỏi phép biến đổi. Nếu muốn đánh giá **I/O concurrency**, dùng load test hoặc harness riêng có queue, timeout và tài nguyên thật được kiểm soát.

## 27. Đọc kết quả JMH: `Score ± Error` nghĩa là gì?

Một báo cáo **giả định**, chỉ để luyện cách đọc:

~~~text
Benchmark                         (size)   Mode  Cnt   Score   Error   Units
LoopVsStreamBenchmark.loop            128   avgt   10   0.08 ± 0.01  us/op
LoopVsStreamBenchmark.intStream       128   avgt   10   0.22 ± 0.02  us/op
LoopVsStreamBenchmark.loop           8192   avgt   10   4.10 ± 0.40  us/op
LoopVsStreamBenchmark.intStream      8192   avgt   10   4.80 ± 0.50  us/op
~~~

Các con số trên **được bịa để minh họa định dạng**, không phải kết quả thực nghiệm và không được dùng để kết luận Java có tỷ lệ tốc độ như bảng. Trong output thực, JMH trình bày cột và biểu diễn ± theo định dạng của bản JMH tương ứng.

| Trường | Cách đọc |
| --- | --- |
| Benchmark | Phương thức/cấu hình được đo |
| Parameters | Giá trị `@Param`, ví dụ `size` |
| Mode | `avgt`, `thrpt`, `sample`... |
| Cnt | Số lượng điểm đo/iteration tổng hợp trong báo cáo tương ứng |
| Score | Giá trị ước lượng trung tâm theo mode |
| Error | Biên sai số/thông tin tin cậy ước lượng theo cách JMH báo cáo |
| Units | Đơn vị, ví dụ `us/op` hoặc `ops/s` |

### “Error” không phải biên giới tốc độ của JVM

JMH có thể báo khoảng tin cậy thống kê cho score (mặc định thường ở mức tin cậy cao), nhưng các giả định thống kê và số mẫu có giới hạn. `Score ± Error` **không** có nghĩa “mọi lần chạy trong production đều nằm trong khoảng này”, và cũng không bằng min/max.

Nếu hai kết quả có error lớn hoặc biến thiên giữa forks, chưa nên chốt “nhanh hơn 3%”. Cần xem dữ liệu đo từng iteration/fork, loại nhiễu không kiểm soát, tăng mẫu phù hợp và đảm bảo thí nghiệm so cùng điều kiện.

### So tỷ lệ phải cẩn thận với đơn vị

Nếu A mất 10 µs/op và B mất 5 µs/op cho **cùng một operation**, B có thời gian mỗi operation bằng một nửa A, tức speedup theo thời gian là khoảng 2x. Nhưng nếu đo throughput, **điểm cao hơn tốt hơn**, còn với average time, **điểm thấp hơn tốt hơn**.

Đừng so trực tiếp số `100 ops/s` với `10 ms/op` mà không đổi đơn vị và kiểm tra mô hình concurrency.

## 28. Phân biệt noise, regression và cải thiện có ý nghĩa

Một lần chạy JMH có thể có sai số vì:

- Scheduler chuyển thread.
- CPU thay đổi tần số do nhiệt/năng lượng.
- GC hoặc JIT hoạt động trong measurement.
- Background services, antivirus hoặc CI agent tranh CPU.
- Máy ảo/container bị **CPU throttling**.
- Dữ liệu fixture vô tình phân bố khác nhau giữa hai bản code.
- Thay đổi JDK, GC hoặc JVM flags.

### Một so sánh phù hợp hơn

1. Ghi baseline trước khi thay code.
2. Giữ JDK, máy, flags, input, số thread/fork/iteration tương đương.
3. Đo bản mới trên cùng môi trường.
4. Xem chênh lệch **so với biến thiên của cả hai**.
5. Kiểm tra correctness/contract không bị phá.
6. Xác nhận thay đổi đó cải thiện **chỉ số quan trọng của ứng dụng**.

Nếu kết quả cũ là `10.0 ± 1.5 µs/op` và mới là `9.8 ± 1.7 µs/op` trong một output giả định, chưa có cơ sở mạnh để tuyên bố 2% cải thiện bền vững. Ngược lại, nếu hai bản có phân bố tách biệt rõ trên nhiều fork và workload đại diện, đó là chứng cứ tốt hơn.

### Độ tin cậy không phải chỉ có ý nghĩa thống kê

Một cải thiện “có ý nghĩa thống kê” trên một thao tác chiếm 0,01% thời gian request có thể **không có ý nghĩa sản phẩm**. Theo tinh thần Amdahl, cần xác định đoạn code thực sự chiếm bao nhiêu phần tổng tải.

Giá trị của performance work nằm ở **đúng phần bottleneck**, không chỉ ở một con số microbenchmark đẹp.

## 29. Chẩn đoán kết quả bất thường: kiểm tra công việc nào đã chạy

Giả sử benchmark một phép tính có vẻ tốn nhiều CPU nhưng JMH báo thời gian gần như bằng không. Trước khi tin đó là “tối ưu thành công”, cần điều tra:

1. **Có sử dụng kết quả không?** Có trả về/`Blackhole.consume` không?
2. **Input có thực sự thay đổi trong phạm vi đo không?** Có bị constant-fold hoặc hoist không?
3. **Có vô tình đo một thao tác khác?** Ví dụ cache hit, submit Future, hay đọc mảng rỗng?
4. **Dữ liệu có đúng kích thước không?** Kiểm tra fixture và `@Param`.
5. **Có đường xử lý nào chưa được warmup?** Ví dụ exception hoặc branch hiếm.
6. **Số liệu có biến thiên giữa iterations/forks không?**
7. **Có JIT compilation/deoptimization hay GC xảy ra trong measurement không?**

### Kiểm tra môi trường JVM

Java 17 hỗ trợ logging của JVM. Ví dụ khi cần điều tra GC:

~~~bash
java -Xlog:gc* -jar target/benchmarks.jar LoopVsStreamBenchmark -f 2
~~~

Lệnh chỉ là **một cách bật log**, không phải cấu hình benchmark cuối cùng khuyến nghị cho mọi thí nghiệm. Log nhiều có thể gây overhead và biến đổi môi trường đo, nhất là nếu log liên tục ra console.

Một workflow tốt:

~~~text
Kết quả bất thường
       │
       ▼
Kiểm tra correctness + workload
       │
       ▼
Kiểm tra input/fixture và output được tiêu thụ
       │
       ▼
Đọc kết quả theo iteration/fork
       │
       ▼
Chạy profiler / JVM log có chủ đích
       │
       ▼
Đo lại với cấu hình tối thiểu, kiểm soát được
~~~

### Profiling và benchmark không phải một phép đo

Profiler có thể cho thấy **đường gọi CPU nóng hoặc allocation hotspot**. JMH đo **tác động lên operation** trong scenario đã tạo. Dùng profiler để hình thành giả thuyết, rồi dùng benchmark hợp lệ để xác minh giả thuyết ấy — không coi mọi sample profiler như một phép đếm chính xác chi phí của một thao tác Java.

## 30. Benchmark cold start và warm state: đừng trộn hai mục tiêu

Warmup phù hợp khi ta muốn đo **steady-state throughput/latency** của một đoạn mã lặp nhiều lần trong dịch vụ đang chạy lâu. Nhưng một số chương trình quan tâm:

- CLI chỉ chạy một lần rồi thoát.
- Serverless function có cold start.
- Công cụ build/compile khởi động JVM mỗi lần.
- Một parser được nạp động chỉ chạy vài lần.

Khi đó **chi phí khởi động**, class loading hoặc JIT chưa tối ưu có thể là phần quan trọng của sản phẩm. Nếu chỉ công bố số JMH sau warmup, ta có thể **bỏ qua đúng chi phí người dùng phải trả**.

### Hai câu hỏi cần hai phép đo

| Câu hỏi | Phương pháp khởi đầu |
| --- | --- |
| Sau khi JVM chạy ổn định, `map`/`reduce` mất bao lâu? | JMH warmup + measurement, nhiều forks |
| Từ khi mở process tới khi có response đầu tiên mất bao lâu? | Benchmark end-to-end cold start, process mới, nhiều lần |

`Mode.SingleShotTime` có thể hỗ trợ một số phép đo cold-operation trong JMH khi thiết kế và lifecycle phù hợp. Nhưng **JMH khởi chạy và điều phối JVM** không nhất thiết tự trở thành thước đo cold start end-to-end của sản phẩm. Để đo startup thực, thường cần harness **khởi chạy process mới và quan sát điểm readiness/response**.

### Đừng tăng warmup để “chữa” mọi kết quả

Nếu yêu cầu là cold start, tăng warmup làm ta đo một mục tiêu khác. Nếu yêu cầu steady state nhưng dữ liệu không ổn định, phải tìm nguyên nhân ở workload, GC, JIT hoặc hệ thống — không chỉ tăng iterations cho tới khi một kết quả đẹp xuất hiện.

## 31. Benchmark hiệu ứng và I/O: ranh giới phải được mô hình hóa rõ

Microbenchmark tốt có thể đo một bước ánh xạ thuần:

~~~java
static InvoiceView toView(Invoice invoice) {
    return new InvoiceView(
        invoice.id(),
        invoice.totalCents()
    );
}
~~~

Nhưng nếu benchmark tính cả:

~~~java
Invoice invoice = repository.loadInvoice(id);
InvoiceView view = toView(invoice);
httpClient.send(view);
~~~

thì thời gian chứa **database, network, connection pool, serialization, retry và giới hạn từ hệ thống ngoài**. Nếu câu hỏi là “`toView` có nhanh không?”, tách adapter I/O ra và đo hàm thuần trên fixture đã tạo.

Nếu câu hỏi là “API xử lý hóa đơn nhanh không?”, đừng chỉ dùng JMH cho `toView`; cần **integration/load testing** với hạ tầng phù hợp.

### JMH có dùng được cho I/O không?

Không cấm về mặt kỹ thuật: JMH vẫn có thể gọi một thao tác I/O. Nhưng số liệu sẽ chịu ảnh hưởng mạnh của dịch vụ ngoài, thời gian chờ, throttle, contention và việc reset fixture. Các lỗi đo của microbenchmark JVM còn có thể bị **lấn át bởi bottleneck I/O**.

Do đó:

- Có thể dùng JMH khi muốn đo một **abstraction I/O được kiểm soát rất chặt** (ví dụ bộ đệm nội bộ hoặc serialization in-memory).
- Với **HTTP/JDBC thật**, hãy bổ sung load test và hệ thống test cô lập, có deadline và chính sách dọn resource.
- Đừng dùng một fake I/O chỉ `sleep(10)` rồi kết luận thuật toán có throughput production tương ứng.
- Không benchmark thao tác gây **ghi dữ liệu/ gửi yêu cầu** lên production.

### Chi phí chặn có thể ẩn tác động allocation

Nếu mỗi truy vấn DB mất 20 ms, chênh lệch vài nanosecond của một lambda trong bước transform thường không phải ưu tiên tối ưu. Ngược lại, nếu pipeline thuần chạy hàng trăm triệu lần mỗi giây, allocation/copy có thể rất quan trọng.

Mục tiêu là **chọn đúng cấp độ đo theo kích thước bottleneck**.

## 32. Thực nghiệm A/B công bằng: từ giả thuyết đến quyết định

Xét một ứng dụng báo cáo có hai thiết kế:

**A.** Dùng `Stream` với `filter`, `map`, `collect` để tạo kết quả bất biến.

**B.** Dùng vòng lặp và một `ArrayList` mutable cục bộ, rồi gọi `List.copyOf` để trả snapshot.

Điều ta muốn biết không chỉ là “phiên bản nào nhanh”, mà còn:

1. Cùng input thì hai bản có **cùng phần tử, thứ tự và quy tắc lỗi** không?
2. Bản B có thực sự không để mutable list thoát ra ngoài không?
3. Bản A có vô tình boxing và tạo nhiều intermediate object không?
4. Kích thước nguồn và tỷ lệ filter ở production là gì?
5. Số request mỗi giây và ngân sách CPU/GC là bao nhiêu?

### Một kế hoạch đo theo bước

~~~text
Bước 1: Định nghĩa hợp đồng kết quả
            │
            ▼
Bước 2: Correctness tests cho A/B
            │
            ▼
Bước 3: Phân loại workload (CPU/GC/I/O)
            │
            ▼
Bước 4: JMH trên fixture đại diện
            │
            ├── size nhỏ / vừa / lớn
            ├── tỷ lệ filter khác nhau
            └── score + B/op + GC
            │
            ▼
Bước 5: Profiling xác minh hotspot
            │
            ▼
Bước 6: Load test trên luồng ứng dụng thật
            │
            ▼
Bước 7: Quyết định + lưu dữ liệu đo
~~~

Nếu JMH cho thấy vòng lặp tiết kiệm 10% chi phí của một hàm nhưng hàm chỉ chiếm 1% tổng latency, lợi ích end-to-end kỳ vọng có thể rất nhỏ. Nếu thay đổi cũng làm code khó kiểm thử hoặc rủi ro sửa state, cần cân bằng **hiệu năng, tính rõ nghĩa và chi phí bảo trì**.

### Đừng tối ưu một trường hợp rồi làm hỏng trường hợp khác

Một cải tiến cho mảng 100.000 phần tử có thể tạo allocation nhiều hơn trên mảng 10 phần tử, trong khi phần lớn request production chỉ chứa 10 phần tử. Nên dùng **ma trận scenario và tần suất workload** để đánh giá tổng giá trị.

## 33. Các luật lập trình hàm giúp đo những biến thể đúng nghĩa

Lập trình hàm cung cấp công cụ suy luận để **tạo những biến thể về implementation nhưng giữ ngữ nghĩa**.

Ví dụ hợp thành:

\[
\operatorname{map}(g,\operatorname{map}(f,xs))
=
\operatorname{map}(g\circ f,xs)
\]

Trong một miền các hàm thuần và collection có cùng quy tắc thứ tự, hai cách thường tạo **giá trị tương đương**:

~~~java
import java.util.List;

List<Integer> first = numbers.stream()
    .map(n -> n + 1)
    .map(n -> n * 2)
    .toList();

List<Integer> second = numbers.stream()
    .map(n -> (n + 1) * 2)
    .toList();
~~~

Nếu `numbers` là `List<Integer>` không null và không bị sửa trong lúc duyệt, hai pipeline biểu diễn cùng phép biến đổi dữ liệu. Một benchmark so chúng có thể khám phá JIT/fusion/overhead, nhưng **đừng tự kết luận fusion xảy ra trong mọi tình huống**.

### Khi luật không còn áp dụng theo quan sát

~~~java
AtomicInteger calls = new AtomicInteger();

List<Integer> values = numbers.stream()
    .map(n -> {
        calls.incrementAndGet(); // Tác dụng phụ.
        return n + 1;
    })
    .map(n -> n * 2)
    .toList();
~~~

Nếu ta bỏ/ghép callback, việc đếm số lời gọi hoặc thứ tự hiệu ứng có thể thay đổi tùy cách biến đổi. Những luật hàm thuần **không tự bảo vệ side effects**, nhất là khi Stream có short-circuit, lazy execution hoặc chạy song song.

### Một số yếu tố phải giữ khi so benchmark hợp thành

- Cùng số phần tử và cùng dữ liệu.
- Cùng kiểu trả và thứ tự output khi contract đòi hỏi.
- Cùng chính sách overflow, null và exception.
- Không có callback sửa state ngoài nếu muốn so các phép biến đổi thuần.
- Không thêm logging/metrics vào một phương án mà bỏ phương án kia.
- Cùng chuẩn “thế nào là một operation” và cùng lượng công việc.

Trong **FUNCTIONAL_PROGRAMMING**, các luật như associativity, identity, map fusion và composition giúp phát hiện **phép biến đổi tương đương về nghĩa**. JMH mới là công cụ kiểm chứng **chi phí thực tế của các lựa chọn ấy trên JVM**, không phải nơi định nghĩa tính đúng đắn thay cho toán học hay test.

## 34. Những sai lầm thường gặp và cách phát hiện

| Sai lầm | Vì sao kết quả sai lệch? | Cách cải thiện |
| --- | --- | --- |
| Chạy `main` với `nanoTime()` một lần | JIT, GC, scheduler và class loading chưa ổn định | Dùng JMH, warmup/measurement và forks |
| Không sử dụng kết quả tính toán | Compiler có thể loại bỏ phép tính | Trả kết quả hoặc `Blackhole.consume` |
| Đo trên literal cố định | Constant folding/inlining có thể làm công việc biến mất | Dữ liệu state/param phản ánh workload |
| Tạo `Random` và mảng trong vùng đo không chủ đích | Đo thêm setup/allocation | Dùng `@Setup(Level.Trial)` khi cần |
| Mỗi benchmark method dùng dữ liệu khác nhau | Không còn so cùng workload | Cùng fixture, seed và phân bố |
| Một phương án dùng `int[]`, phương án kia dùng `List<Integer>` | Trộn tác động boxing/cache với Stream | Tách thí nghiệm cấu trúc dữ liệu |
| Không test correctness trước khi đo | Phương án nhanh có thể trả sai | Test hợp đồng trên cùng input |
| Dùng `@Setup(Level.Invocation)` vô tội vạ | Overhead/lifecycle tác động operation rất nhỏ | Chọn level đúng và xem chi phí |
| Quên rằng `@Benchmark` có thể chạy nhiều lần | State bị tích lũy ngoài ý muốn | Cấu hình reset/fixture có chủ đích |
| Xem warmup là vài lời gọi mẫu | Một iteration có nhiều invocation | Hiểu đúng warmup duration và iterations |
| Tin warmup luôn làm JIT hoàn toàn ổn định | Branch hiếm, GC, deopt vẫn có thể xảy ra | Đọc từng iteration và profile |
| Chỉ dùng một fork rồi công bố speedup nhỏ | Kết quả lệ thuộc JVM state ngẫu nhiên | Nhiều forks, báo biến thiên |
| Đặt `-f 0` để nhanh rồi so như kết quả độc lập | Không cách ly JVM process giữa benchmark | Fork riêng khi cần kết luận vững |
| Nhầm `-t 4` với bốn worker của stream | Hai mức concurrency khác nhau | Tách benchmark threads và parallel workers |
| Thêm `parallelStream` cho tập rất nhỏ | Overhead chia/gộp có thể vượt lợi ích | Đo theo kích thước và workload |
| Đo `CompletableFuture` chỉ lúc submit | Không tính thời gian hoàn tất công việc | Định nghĩa điểm hoàn thành và in-flight |
| Chạy benchmark song song khi máy đang tải hỗn hợp | Contention không kiểm soát | Môi trường kiểm soát hoặc công bố tải |
| In ra console trong `@Benchmark` | I/O/lock lấn át thuật toán | Quan sát kết quả qua return/Blackhole |
| Xem `0 GC` là `0 allocation` | Có thể chưa cần thu gom | Xem `B/op` và alloc rate |
| Xem cấp phát object trong source là cấp phát runtime chắc chắn | Escape analysis/JIT có thể tối ưu | Đo allocation với scenario tương ứng |
| So `ns/op` với `ops/s` như hai con số độc lập | Đơn vị/hướng tối ưu khác nhau | Chuyển đổi, kiểm tra mô hình đo |
| Nhầm `Score ± Error` với min/max production | Khoảng thống kê không bảo đảm mọi lần gọi | Nêu rõ scope/method/uncertainty |
| Kết luận tốc độ từ bảng với error chồng lấp | Nhiễu có thể lớn hơn chênh lệch | Tăng chất lượng đo, xem raw/fork data |
| Tin tốc độ microbenchmark dự đoán p99 API | Bỏ qua DB, queue, thread/GC dưới tải | Bổ sung load test end-to-end |
| Chỉ đo kích thước lớn dù production chủ yếu nhỏ | Chọn sai scenario tối ưu | Đo ma trận size và tần suất thật |
| Đo parser chỉ bằng input hợp lệ nhưng production có nhiều lỗi | Bỏ đường exception và phân bố nhánh | Thêm phân bố đầu vào thực |
| Benchmark map có tác dụng phụ trong parallel stream | Kết quả và thời gian phụ thuộc race | Tách functional core và hiệu ứng |
| Chạy profiler rồi so score như baseline không profiler | Profiler có thể gây overhead | Phân biệt lần chẩn đoán và lần so sánh |
| Không ghi JDK, JMH, flags và dữ liệu | Người khác không tái lập được | Lưu manifest thí nghiệm |
| Đo cold start nhưng bật warmup dài | Đo mục tiêu sai | Tách cold-start và steady-state |
| Chọn phiên bản “nhanh” nhưng phá bất biến | Hiệu năng không bù correctness | Chốt contract trước, đo sau |

**Bất kỳ benchmark nào cũng phải trả lời ba câu hỏi:** “Workload là gì?”, “Kết quả được quan sát ra sao?” và “Những biến số nào đã được kiểm soát?”. Nếu không trả lời được, số liệu dù có rất nhiều chữ số thập phân vẫn chưa đáng tin.

## 35. Bài tập thực hành

Các bài tập hướng tới **Java 17**. Để luyện kỹ năng JMH, dùng một project benchmark riêng đã cấu hình đúng harness. Không cần chạy tất cả bài trên một máy; mỗi bài nên có **giả thuyết, correctness checks, thiết kế input, metric, kết quả đo và giới hạn suy luận**.

### Bài 1 — Phân loại câu hỏi hiệu năng

Phân loại bốn câu hỏi thành microbenchmark, macrobenchmark, load test hoặc profiling:

1. `IntStream.sum()` trên mảng 8.192 số mất bao lâu?
2. Endpoint tạo báo cáo có p95 latency bao nhiêu ở 200 request/s?
3. Vì sao có quá nhiều object `InvoiceDto` được cấp phát?
4. Batch đọc DB, xử lý và xuất file mất bao lâu?

Giải thích vì sao dùng JMH cho tất cả bốn câu có thể đưa ra kết luận sai.

### Bài 2 — Bắt lỗi đo bằng `nanoTime()`

Cho đoạn mã:

~~~java
long start = System.nanoTime();
for (int i = 0; i < 10_000_000; i++) {
    int x = i * 2;
}
System.out.println(System.nanoTime() - start);
~~~

Nêu ít nhất năm nguyên nhân khiến số đo không có ý nghĩa là “chi phí một phép nhân”. Viết lại thành benchmark JMH có input state và output được tiêu thụ.

### Bài 3 — Benchmark có thể biến mất sau JIT

Tạo hai phương thức `@Benchmark`: một phương thức tính tổng rồi bỏ kết quả, phương thức kia trả tổng. Dùng fixture `int[]` có dữ liệu được chuẩn bị. Giải thích dead-code elimination và vì sao ngay cả phép tính trả kết quả vẫn có thể bị constant-fold nếu input cố định quá mức.

### Bài 4 — Phân biệt warmup và measurement

Thiết lập:

~~~java
@Warmup(iterations = 3, time = 2)
@Measurement(iterations = 5, time = 2)
@Fork(2)
~~~

Giải thích có bao nhiêu fork, bao nhiêu iteration ở mỗi nhóm và vì sao **số lời gọi `@Benchmark` không bằng `3 + 5`**. Dự đoán điều gì thay đổi nếu chỉ dùng một fork hoặc bỏ warmup.

### Bài 5 — State scope

So sánh `@State(Scope.Thread)` và `@State(Scope.Benchmark)` khi benchmark bốn thread cập nhật một bộ đếm. Tại sao việc thay scope có thể tạo contention hoặc race? Với dữ liệu mảng chỉ đọc, scope nào phù hợp và điều gì cần đo lại?

### Bài 6 — Thực hành `@Param`

Viết một benchmark `String.trim()` hoặc một phép chuẩn hóa chuỗi thuần với tham số độ dài input 8, 128, 8.192. Tạo dữ liệu bằng seed cố định ở `@Setup(Level.Trial)`. Đảm bảo phân bố whitespace và Unicode có mục đích. Không tạo input mới trong mỗi invocation nếu mục tiêu chỉ là đo phép chuẩn hóa.

### Bài 7 — So sánh vòng lặp với primitive Stream

Sử dụng lớp `LoopVsStreamBenchmark` của bài, chạy các phương án:

- `loop`.
- `intStream`.
- `parallelStream`.

Với mỗi kích thước, trước hết kiểm tra tổng bằng nhau. Sau đó đo `avgt`, lưu **score, error, threads, forks, warmup, iteration và JDK**. Không tuyên bố phương án thắng nếu dữ liệu còn nhiễu lớn.

### Bài 8 — Boxing và allocation

Viết hai biến thể dùng `int[]`:

~~~java
Arrays.stream(values).map(n -> n + 1).sum();

Arrays.stream(values).boxed()
    .map(n -> n + 1)
    .mapToInt(Integer::intValue)
    .sum();
~~~

Chạy cùng data/seed và `-prof gc`. So `B/op`, `avgt`. Trình bày vì sao **số object tạo ra không thể suy từ mỗi lambda một cách cơ học**, và tại sao primitive/boxed thuộc loại biến số riêng.

### Bài 9 — Đọc số liệu giả định

Giả sử cùng workload:

~~~text
Method A: 10.0 ± 1.5 us/op
Method B:  9.8 ± 1.7 us/op
~~~

Giải thích vì sao chưa có bằng chứng mạnh để chọn B vì “nhanh hơn 2%”. Thiết kế phép đo tiếp theo có thể giúp phân biệt chênh lệch thật với noise.

### Bài 10 — GC không xảy ra trong iteration

Một benchmark trả `gc.count = 0` nhưng có `gc.alloc.rate.norm = 256 B/op`. Có mâu thuẫn không? Phân biệt **allocation rate**, **GC event** và **memory footprint**. Nêu tình huống tăng throughput làm allocation tích lũy và gây áp lực GC.

### Bài 11 — Escape analysis

Viết một benchmark tạo record `Pair` rồi chỉ dùng tổng hai field, và một benchmark tạo 1.000 `Pair` lưu vào danh sách trả về. Tại sao JIT có cơ hội tối ưu hai trường hợp khác nhau? Sử dụng profiler allocation để kiểm chứng, không mặc định rằng mọi `new` đều là allocation heap.

### Bài 12 — Branch prediction

Tạo ba mảng cùng kích thước: toàn số chẵn, xen kẽ chẵn/lẻ và 50/50 đã trộn bằng seed cố định. Chạy cùng `filter` và phép cộng. Giải thích vì sao cùng tỷ lệ giữ phần tử nhưng trật tự có thể ảnh hưởng tốc độ, và xác định phân bố đại diện nhất cho sản phẩm.

### Bài 13 — Benchmark operation và batching

Một benchmark trả tổng của 1.000 phép cộng mỗi invocation, benchmark khác trả kết quả một phép cộng. So `ops/s` nguyên gốc có hợp lý không? Thử thiết kế lại để một operation có cùng nghĩa, hoặc giải thích khi nào `@OperationsPerInvocation` phù hợp.

### Bài 14 — Concurrency bên trong và bên ngoài JMH

Benchmark `parallelStream()` với `-t 1` và `-t 4`. Tại sao bốn JMH threads **không** đồng nghĩa stream chỉ dùng bốn worker? Vẽ sơ đồ tài nguyên; kiểm tra throughput, CPU và contention nếu có. Đừng assert số tên thread quan sát được.

### Bài 15 — Cold start khác steady state

Thiết kế hai thí nghiệm cho một CLI:

1. Từ khởi chạy process tới khi hoàn thành lệnh.
2. Thời gian thuật toán thuần sau JIT warmup.

Xác định công cụ, điểm bắt đầu/kết thúc, số lần lặp và điều kiện runtime. Vì sao kết luận của thí nghiệm 2 không thay thế thí nghiệm 1?

### Bài 16 — Tác dụng phụ trong pipeline

Đặt một callback ghi log trong `Stream.map` rồi đo JMH. Tháo log và thấy kết quả khác hẳn. Giải thích benchmark ban đầu đo gì. Thiết kế lại theo **functional core / imperative shell** để phép tính thuần được đo riêng, còn chi phí logging được đo ở quy trình tích hợp.

### Bài 17 — Benchmark API bất đồng bộ

Một benchmark trả về ngay một `CompletableFuture` từ `supplyAsync` mà không chờ hoàn thành. Nó có đo latency của tác vụ không? Nêu nguy cơ backlog không giới hạn và đề xuất một harness có **giới hạn in-flight, deadline và điểm ghi nhận khi future hoàn tất**.

### Bài 18 — Chọn phương án sản xuất

Hai thiết kế biến đổi danh sách `Order` có kết quả giống nhau:

- A: `Stream.filter.map.collect`, dễ đọc.
- B: vòng lặp với `ArrayList` mutable cục bộ, rồi `List.copyOf`.

Hãy thiết kế ma trận benchmark size 16/1.024/100.000 và tỷ lệ lọc 10%/90%, đo thời gian + B/op, kiểm tra kết quả bất biến. Sau đó cho biết cần thêm **dữ liệu profiling và load test nào** trước khi chấp nhận một refactor phức tạp hơn.

### Bài 19 — Thay đổi JDK và JVM flags

Chạy cùng benchmark trên hai bản cập nhật của JDK 17 hoặc với hai cấu hình GC khác nhau (nếu có môi trường thích hợp). Những biến số nào bắt buộc ghi trong báo cáo? Tại sao không được gọi khác biệt quan sát được là “do thuật toán” nếu đồng thời thay cả JDK và source code?

### Bài 20 — Review một báo cáo hiệu năng

Một đồng nghiệp gửi:

~~~text
Stream nhanh hơn vòng lặp 6x!
Máy cá nhân, System.nanoTime, chạy một lần, đầu vào 100 số.
Không có nguồn code, không có checksum, không có version JVM.
~~~

Hãy viết phản hồi kỹ thuật mang tính xây dựng: liệt kê những bằng chứng còn thiếu, đề xuất một benchmark JMH có correctness test và workload đại diện, cùng các điều kiện cần trước khi đưa ra kết luận.

## 36. Checklist trước khi công bố kết quả JMH

1. **Câu hỏi đo đã rõ chưa?** Đo một phép tính, throughput một operation hay latency end-to-end?
2. **Hai phương án có cùng nghĩa không?** Đã kiểm tra input/output, thứ tự, exception và tác dụng phụ?
3. **Operation được định nghĩa giống nhau chưa?** Một invocation tương ứng bao nhiêu công việc?
4. **Input có đại diện không?** Size, distribution, cache hit/miss, tỷ lệ branch, kiểu collection?
5. **Dữ liệu được chuẩn bị ở đúng lifecycle chưa?** Setup và allocation có nằm đúng vùng cần đo?
6. **Kết quả có được sử dụng không?** Return value hoặc `Blackhole`, tránh dead-code elimination?
7. **Có nguy cơ constant folding quá mức không?** Literal, input cố định, nhánh không thể xảy ra?
8. **JIT có cơ hội làm nóng phù hợp không?** Warmup iteration/time đã chọn theo workload?
9. **Đã nhìn từng iteration và fork chưa?** Có compilation/GC/noise bất thường?
10. **Có nhiều fork khi cần không?** Đã phân biệt fork với iteration/thread?
11. **Mode đúng câu hỏi chưa?** `avgt`, `thrpt`, `sample` hay `ss`?
12. **Đơn vị đúng chưa?** `ns/op`, `µs/op`, `ops/s`, `B/op` và ý nghĩa của “op”?
13. **Số benchmark threads phù hợp chưa?** Có tạo tải đồng thời ngoài mục tiêu không?
14. **Parallel pipeline có tài nguyên riêng hay dùng chung?** Đã xét common pool/CPU contention?
15. **Có callback chặn hoặc có hiệu ứng không?** Nếu có, JMH có còn là công cụ phù hợp?
16. **Đã đo allocation/GC nếu quan trọng chưa?** Không suy từ số từ khóa `new` hay `lambda`.
17. **Đã xem locality/boxing/branch predictability chưa?** Có đang so hai cấu trúc dữ liệu khác nhau?
18. **JVM/JDK/JMH và flags đã ghi đủ chưa?** Build, version, OS, CPU, GC, heap, container limits?
19. **Môi trường có được kiểm soát không?** Background load, thermal throttling, CPU governor, VM?
20. **Có đủ measurement/fork để thấy biến thiên không?** Không chỉ dùng một score duy nhất?
21. **Score ± Error được giải thích đúng chưa?** Không xem là bảo đảm latency production.
22. **Có thử lại khi kết quả bất thường không?** Check DCE, constant folding, profiler, JIT/GC.
23. **Có phân biệt cold-start và steady-state không?** Đừng dùng warmup cho mục tiêu cold start.
24. **Có dữ liệu workload production để ưu tiên không?** Một tối ưu nanosecond có thể vô nghĩa ở API bị chặn DB.
25. **Tác động bảo trì và correctness có được tính đến không?** Không hy sinh hợp đồng vì một số đo mong manh.
26. **Kết quả có thể tái lập không?** Có command, fixture, seed, số liệu và diễn giải giới hạn?

## 37. Ghi nhớ

**JMH là công cụ điều phối microbenchmark Java, không phải cỗ máy tự động tạo ra kết luận hiệu năng đúng.** Nó giúp kiểm soát warmup, measurement iterations, forks, benchmark threads, state và báo cáo score/error, nhưng người viết vẫn phải bảo đảm **công việc có thật, kết quả được quan sát, input đại diện và hai phương án cùng ngữ nghĩa**.

**Warmup** giúp tránh trộn nhiều chi phí khởi động/JIT vào phép đo steady-state; **fork** cho thêm bằng chứng từ các JVM process độc lập. `@State` và `@Setup` đặt fixture vào lifecycle thích hợp. Giá trị trả về hoặc `Blackhole` giúp giảm nguy cơ dead-code elimination, nhưng không bảo đảm mọi dạng constant folding/inlining đều biến mất. Các tối ưu của JVM là điều cần nghiên cứu trong **workload có nghĩa**, không phải thứ phải tắt bằng mọi giá.

Khi đọc kết quả, hãy phân biệt **latency, throughput, allocation và GC**, nhìn độ biến thiên, lưu JDK/JMH/flags và không tự coi một cải thiện microbenchmark là cải thiện end-to-end. Stream, primitive Stream, vòng lặp, lambdas và dữ liệu bất biến có những đánh đổi phụ thuộc **size, phân bố, bộ nhớ và JVM**; không có thứ tự tốc độ đúng cho mọi trường hợp.

Trong **FUNCTIONAL_PROGRAMMING**, tính thuần, dữ liệu bất biến và luật hợp thành giúp tạo ra những implementation **đúng nghĩa và dễ so sánh**. Sau khi xác minh correctness, dùng JMH để kiểm tra chi phí trên JVM, profiling để tìm bottleneck và load test để xác nhận tác động lên hệ thống. **Tối ưu đúng là chọn phép biến đổi giữ nguyên hợp đồng, đo bằng thí nghiệm có thể tái lập và chỉ chấp nhận đánh đổi khi kết quả thực sự có ích.**
