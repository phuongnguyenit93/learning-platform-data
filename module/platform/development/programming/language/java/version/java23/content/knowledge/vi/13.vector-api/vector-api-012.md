# Đo hiệu năng sau khi làm nóng trên phần cứng đích

Vector API chỉ đem lại lợi ích khi JIT biên dịch được các phép toán thành lệnh vector phù hợp và workload thực sự tận dụng được SIMD. Không thể kết luận nhanh hơn chỉ bằng cách đếm số lane hoặc chạy một vòng `System.nanoTime()` quanh đoạn code. Cần đo bằng harness dành cho JVM, cho chương trình đủ thời gian warmup, lặp lại trong nhiều tiến trình JVM độc lập và chạy trên đúng phần cứng dự kiến triển khai.

Trong JDK 27, Vector API vẫn là incubator lần thứ 12 theo JEP 537, thuộc module `jdk.incubator.vector`; API chưa ổn định và có thể thay đổi ở release sau. Phần thực hành dùng JDK 27 và bật module incubator, không dùng `--enable-preview`. Công cụ benchmark trong bài là Java Microbenchmark Harness (JMH), một dự án riêng của OpenJDK.

## 1. Vì sao phải warmup trước khi đo?

Java chạy trên JVM có nhiều tầng tối ưu. Khi một method được gọi lần đầu, JVM có thể thực thi bằng interpreter hoặc mã đã biên dịch ở mức tối ưu thấp. Sau khi thu thập profile, JIT có thể biên dịch lại method với tối ưu phù hợp hơn. Các quyết định này cần thời gian và phụ thuộc dữ liệu đầu vào, nhánh rẽ, call site và mức độ nóng của method.

Warmup giúp benchmark tiến gần trạng thái steady state bằng cách chạy chính workload sẽ được đo trước khi ghi nhận kết quả. Một giai đoạn warmup phù hợp có thể giúp:

- Tải và liên kết các lớp cần thiết.
- Thu thập profile về kiểu dữ liệu, nhánh rẽ và đường gọi method.
- Cho JIT biên dịch và tối ưu các method nóng.
- Làm ổn định hành vi của allocator, GC và các đường chạy thường xuyên.
- Đưa cache và branch predictor đến trạng thái gần với workload lặp lại.

Warmup của JVM không bảo đảm CPU đã đạt một trạng thái nhiệt hoặc tần số cố định. CPU có thể tăng/giảm xung theo tải, nhiệt độ và chính sách năng lượng; hệ điều hành hoặc hypervisor cũng có thể làm thay đổi thời gian chạy. Vì vậy cần warmup đúng cách và đồng thời kiểm soát môi trường đo trên phần cứng đích.

## 2. Dùng JMH thay vì tự bấm giờ

JMH (Java Microbenchmark Harness) là harness của OpenJDK để xây dựng, chạy và phân tích benchmark JVM ở mức nano, micro, milli hoặc macro. JMH quản lý vòng warmup, vòng đo, fork JVM, tham số benchmark và việc tiêu thụ kết quả nhằm giảm một số sai lệch thường gặp.

Không nên đo bằng đoạn code tự viết như sau:

```java
long start = System.nanoTime();
for (int i = 0; i < 1_000_000; i++) {
    calculate(i);
}
long elapsed = System.nanoTime() - start;
```

Đoạn code trên dễ bị ảnh hưởng bởi JIT warmup, dead-code elimination, constant folding, vòng lặp bị biến đổi, chi phí timer, GC và tải nền. Nếu chỉ chạy một lần, kết quả còn phụ thuộc mạnh vào thời điểm chương trình được thực thi.

JMH tạo benchmark method qua annotation processor và chạy các iteration trong các JVM fork riêng. Khuyến nghị của dự án JMH là dùng một Maven project độc lập được tạo từ archetype chính thức; việc chạy trực tiếp từ IDE hoặc tự thêm mỗi `jmh-core` vào dự án thường phức tạp hơn và có thể làm kết quả kém tin cậy.

## 3. Tạo dự án benchmark

Ví dụ dưới đây dùng JMH 1.37. Hãy kiểm tra phiên bản được phát hành hiện tại trên Maven Central khi tạo dự án mới; không nên cố định phiên bản cũ nếu đã có bản tương thích mới hơn.

Tạo dự án từ archetype JMH:

```bash
mvn archetype:generate \
  -DinteractiveMode=false \
  -DarchetypeGroupId=org.openjdk.jmh \
  -DarchetypeArtifactId=jmh-java-benchmark-archetype \
  -DarchetypeVersion=1.37 \
  -DgroupId=example.benchmark \
  -DartifactId=vector-benchmarks \
  -Dversion=1.0
```

Archetype thiết lập JMH core, annotation processor và cách đóng gói benchmark jar. Dùng JDK 27 làm JDK chạy Maven và compiler. Vì `jdk.incubator.vector` không thuộc Java SE API chuẩn, không dùng `--release 27` để cố truy cập module incubator; hãy biên dịch trực tiếp bằng JDK 27 và thêm module bằng compiler argument.

Trong `maven-compiler-plugin`, cấu hình module cho compiler:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <configuration>
        <source>27</source>
        <target>27</target>
        <compilerArgs>
            <arg>--add-modules</arg>
            <arg>jdk.incubator.vector</arg>
        </compilerArgs>
    </configuration>
</plugin>
```

Nếu dự án benchmark có `module-info.java`, khai báo `requires jdk.incubator.vector;` và cấu hình module graph phù hợp. Với archetype classpath mặc định, compiler argument ở trên là phần cần thiết để biên dịch mã tham chiếu Vector API.

## 4. Xây dựng benchmark so sánh scalar loop và Vector API

Ta dùng cùng một kernel xử lý mảng:

\[
out[i] = \alpha \times a[i] + b[i]
\]

Hai cách triển khai nhận cùng dữ liệu, dùng cùng độ dài mảng và ghi vào mảng kết quả đã cấp phát trước. Phần cấp phát và khởi tạo dữ liệu nằm trong `@Setup(Level.Trial)`, không nằm trong vùng đo. Kết quả được trả về từ benchmark method để JMH tiêu thụ, tránh việc JVM loại bỏ các phép ghi không được quan sát.

Tạo `src/main/java/example/benchmark/VectorKernelBenchmark.java`:

```java
package example.benchmark;

import java.util.concurrent.TimeUnit;

import jdk.incubator.vector.FloatVector;
import jdk.incubator.vector.VectorSpecies;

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
@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 8, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(value = 3,
      jvmArgsAppend = {"--add-modules=jdk.incubator.vector"})
public class VectorKernelBenchmark {

    private static final VectorSpecies<Float> SPECIES =
            FloatVector.SPECIES_PREFERRED;

    @Param({"1024", "16384", "1048576"})
    public int size;

    private float[] a;
    private float[] b;
    private float[] out;
    private float alpha;

    @Setup(Level.Trial)
    public void setup() {
        a = new float[size];
        b = new float[size];
        out = new float[size];
        alpha = 1.25f;

        for (int i = 0; i < size; i++) {
            a[i] = (i % 1009) * 0.125f - 40.0f;
            b[i] = (i % 257) * -0.0625f;
        }
    }

    // Baseline: Java loop thông thường; JIT vẫn có thể tự vectorize loop này.
    @Benchmark
    public float[] scalarLoop() {
        for (int i = 0; i < size; i++) {
            out[i] = alpha * a[i] + b[i];
        }
        return out;
    }

    // Explicit SIMD: Vector API với preferred species của nền tảng.
    @Benchmark
    public float[] vectorApi() {
        int upperBound = SPECIES.loopBound(size);
        int i = 0;

        for (; i < upperBound; i += SPECIES.length()) {
            FloatVector va = FloatVector.fromArray(SPECIES, a, i);
            FloatVector vb = FloatVector.fromArray(SPECIES, b, i);
            va.mul(alpha).add(vb).intoArray(out, i);
        }

        // Phần tử còn dư được xử lý bằng cùng công thức scalar.
        for (; i < size; i++) {
            out[i] = alpha * a[i] + b[i];
        }
        return out;
    }
}
```

Các annotation thiết lập phép đo:

| Annotation | Vai trò trong ví dụ |
| --- | --- |
| `@State(Scope.Thread)` | Mỗi benchmark thread có bộ mảng riêng, tránh nhiều thread cùng ghi vào một output array |
| `@Param` | Chạy cùng benchmark với nhiều kích thước dữ liệu |
| `@Setup(Level.Trial)` | Cấp phát và khởi tạo mảng một lần cho mỗi trial, trước warmup và measurement |
| `@Warmup` | Chạy 5 iteration, mỗi iteration 1 giây để JVM làm nóng |
| `@Measurement` | Ghi 8 iteration, mỗi iteration 1 giây sau warmup |
| `@Fork(3)` | Chạy 3 JVM fork độc lập để giảm phụ thuộc vào một tiến trình duy nhất |
| `@BenchmarkMode(Mode.Throughput)` | Đo số lần xử lý kernel trong một giây |
| `@OutputTimeUnit` | Hiển thị throughput theo giây |

`@Fork` thêm `--add-modules=jdk.incubator.vector` vào các JVM con do JMH tạo. JVM chạy chính JMH cũng cần module này vì benchmark class tham chiếu đến `FloatVector`.

Ví dụ chọn `Mode.Throughput` để quan sát số kernel hoàn tất mỗi giây. Nếu câu hỏi là thời gian trung bình cho một lần xử lý, có thể đổi sang `Mode.AverageTime` và chọn đơn vị như microsecond hoặc millisecond. Hãy xác định metric trước khi so sánh và không so score của hai benchmark mode khác nhau như thể chúng cùng đơn vị.

## 5. Biên dịch và chạy benchmark trên JDK 27

Đảm bảo `java`, `javac` và Maven đều dùng JDK 27. Kiểm tra trước khi build:

```bash
java -version
javac -version
mvn -version
```

Build benchmark jar:

```bash
mvn clean verify
```

Chạy tất cả benchmark trong class với ba kích thước dữ liệu:

```bash
java --add-modules jdk.incubator.vector \
  -jar target/benchmarks.jar '.*VectorKernelBenchmark.*' \
  -p size=1024,16384,1048576 \
  -rf json \
  -rff target/vector-jdk27-results.json
```

JMH lấy warmup, measurement và fork từ annotation của class. Có thể ghi đè tham số khi chạy, ví dụ:

```bash
java --add-modules jdk.incubator.vector \
  -jar target/benchmarks.jar '.*VectorKernelBenchmark.*' \
  -wi 8 -w 2s -i 10 -r 2s -f 5 \
  -p size=1048576 \
  -rf json -rff target/vector-long-run.json
```

Lệnh thứ hai tăng warmup lên 8 iteration × 2 giây, measurement lên 10 iteration × 2 giây và chạy 5 fork. Đây là cấu hình thử nghiệm dài hơn, không phải thông số tối ưu cho mọi kernel. Hãy tăng thời gian khi kết quả chưa ổn định hoặc workload cần thời gian dài để đạt steady state.

## 6. Hiểu warmup, measurement và fork

Một trial JMH gồm setup, warmup, measurement và teardown. Warmup iteration chạy benchmark method giống measurement nhưng không được tính vào kết quả cuối. Fork là một tiến trình JVM riêng, giúp mỗi lần đo có profile JIT, heap và trạng thái runtime độc lập hơn.

| Giai đoạn | Mục tiêu | Điều cần tránh |
| --- | --- | --- |
| Setup | Tạo dữ liệu và cấp phát cấu trúc dùng trong benchmark | Đặt phần khởi tạo tốn kém vào method được đo |
| Warmup | Cho JIT thu thập profile và tối ưu code path | Đo ngay sau khi JVM khởi động |
| Measurement | Thu thập nhiều mẫu sau warmup | Chọn một lần chạy nhanh nhất làm kết quả |
| Fork | Lặp trial trong JVM độc lập | Dùng duy nhất một JVM rồi kết luận tổng quát |

Không nên gọi kernel hàng triệu lần trong một vòng lặp thủ công bên trong một benchmark method để “giảm overhead gọi hàm”. JIT có thể gộp hoặc biến đổi vòng lặp theo cách làm sai lệch đơn vị đo. Hãy để JMH gọi benchmark method lặp lại và dùng tham số kích thước dữ liệu để thay đổi lượng công việc mỗi invocation.

Warmup không phải lúc nào cũng đạt steady state sau đúng năm iteration. Quan sát score theo iteration, thử tăng warmup và fork, đồng thời kiểm tra workload có pha khởi động hoặc thay đổi dữ liệu theo thời gian hay không. Nếu score tiếp tục tăng/giảm qua các iteration, cần tìm nguyên nhân thay vì chỉ tăng số vòng một cách máy móc.

## 7. Chạy trên đúng phần cứng đích

Benchmark trên laptop phát triển không đại diện chắc chắn cho máy chủ triển khai. Vector API chọn species dựa trên nền tảng đang chạy; khả năng thực thi lệnh SIMD phụ thuộc CPU, hệ điều hành, JDK build và cấu hình runtime.

Trước mỗi đợt đo, ghi lại ít nhất:

- Model CPU, kiến trúc, số core/vCPU và tập lệnh vector được hỗ trợ (ví dụ AVX2, AVX-512 hoặc NEON).
- Hệ điều hành, phiên bản kernel hoặc build, môi trường vật lý/VM/container và giới hạn CPU của container.
- Phiên bản đầy đủ của JDK 27, vendor, build number, JVM flags, GC và cấu hình heap.
- Species được chọn, số lane và kích thước vector theo bit.
- Kích thước dữ liệu, số thread, cấu hình warmup/measurement/fork và commit của mã benchmark.
- Chế độ nguồn/hiệu năng, tình trạng thermal throttling và tải nền trong thời gian đo.

Có thể in thông tin runtime trước khi chạy benchmark bằng một chương trình chẩn đoán nhỏ:

```java
import jdk.incubator.vector.FloatVector;

public class VectorEnvironment {
    public static void main(String[] args) {
        var species = FloatVector.SPECIES_PREFERRED;

        System.out.println("Java runtime: " + Runtime.version());
        System.out.println("VM: " + System.getProperty("java.vm.name"));
        System.out.println("OS: " + System.getProperty("os.name"));
        System.out.println("Architecture: " + System.getProperty("os.arch"));
        System.out.println("Available processors: "
                + Runtime.getRuntime().availableProcessors());
        System.out.println("Preferred species: " + species);
        System.out.println("Vector bits: " + species.vectorBitSize());
        System.out.println("Lanes: " + species.length());
    }
}
```

Chạy chương trình chẩn đoán với module incubator:

```bash
javac --add-modules jdk.incubator.vector -d out \
  src/VectorEnvironment.java

java --add-modules jdk.incubator.vector \
  -cp out VectorEnvironment
```

`SPECIES_PREFERRED` được chọn theo nền tảng hiện tại; không hard-code kết quả quan sát trên một máy vào thuật toán chung. Vector API có implementation scalar dự phòng nếu một phép toán không thể được biên dịch thành instruction vector phù hợp. Do đó, code vẫn có thể chạy đúng nhưng không nhất thiết được tăng tốc trên mọi CPU.

Khi đo trên máy đích, tránh chạy đồng thời các workload nặng khác. Với máy dùng chính sách tần số động, hãy ghi nhận power mode và nhiệt độ/tần số nếu có công cụ quan sát. Không ép affinity hoặc tắt các cơ chế tiết kiệm năng lượng nếu môi trường triển khai thực tế cũng không làm như vậy; chỉ thay đổi khi đó là một phần của cấu hình vận hành cần đánh giá và phải ghi lại.

Ví dụ dùng `Scope.Thread` để mỗi thread có dữ liệu và output riêng. Bắt đầu với một benchmark thread để hiểu hiệu năng của một luồng xử lý; nếu ứng dụng thực tế chạy nhiều worker, chạy thêm cấu hình `-t` phù hợp số worker dự kiến. Khi tăng thread count, working set và băng thông bộ nhớ tổng cũng tăng; throughput tổng có thể bão hòa dù throughput trên mỗi thread giảm.

## 8. Chọn kích thước dữ liệu và hiểu cache

Ví dụ dùng ba kích thước:

| `size` | Dung lượng một mảng `float` | Mục tiêu quan sát |
| ---: | ---: | --- |
| 1.024 | khoảng 4 KiB | Workload nhỏ, dữ liệu có thể nằm trong cache gần CPU |
| 16.384 | khoảng 64 KiB | Workload trung bình, có thể vượt L1 tùy CPU |
| 1.048.576 | khoảng 4 MiB | Workload lớn, có thể chịu ảnh hưởng cache cấp cao và băng thông bộ nhớ |

Benchmark dùng hai mảng input và một mảng output, nên tổng working set xấp xỉ ba lần dung lượng một mảng, chưa tính object/header và dữ liệu khác. Các mức cache khác nhau theo model CPU; không gán cứng một kích thước cho L1, L2 hoặc LLC. Chọn thêm kích thước theo phân bố dữ liệu thực tế của ứng dụng.

Trong benchmark này, mỗi phần tử đọc hai `float` và ghi một `float`, tương đương tối thiểu khoảng 12 byte dữ liệu logic mỗi phần tử. Nếu throughput đo được là `opsPerSecond`, có thể ước tính băng thông logic:

\[
\text{bytesPerSecond} \approx
\text{opsPerSecond} \times \text{size} \times 12
\]

Đây chỉ là ước lượng dữ liệu logic. Traffic thực tế trên bus/cache có thể khác do write-allocate, cache line, prefetch, reuse và cơ chế bộ nhớ. Không dùng con số này thay cho bộ đếm phần cứng khi cần phân tích băng thông vật lý.

Nếu workload sản xuất tái sử dụng một vùng dữ liệu nhỏ, benchmark hot-cache có thể đại diện tốt. Nếu workload đọc tập dữ liệu lớn hoặc thay đổi liên tục, hãy thêm kịch bản working set lớn hoặc nhiều bộ dữ liệu để tránh chỉ đo một trường hợp cache quá thuận lợi.

## 9. Đọc kết quả và xác định speedup

JMH thường in score cùng sai số (error) và đơn vị. Với `Mode.Throughput`, score cao hơn nghĩa là nhiều invocation hơn mỗi giây. Có thể tính speedup của Vector API so với loop Java:

\[
\text{speedup} =
\frac{\text{throughput}_{vector}}{\text{throughput}_{loop}}
\]

Ví dụ giả định:

| Cách triển khai | Throughput |
| --- | ---: |
| Java loop | 8.000 ops/s |
| Vector API | 12.000 ops/s |

Speedup là `12.000 / 8.000 = 1,5x`. Đây chỉ là phép tính minh họa, không phải kết quả đo hay cam kết hiệu năng của Vector API.

Khi đọc báo cáo:

- So sánh đúng cùng `size`, JDK, CPU, flags, fork và benchmark mode.
- Xem cả score lẫn error/confidence interval; chênh lệch nhỏ hơn độ dao động có thể không có ý nghĩa.
- Kiểm tra độ ổn định giữa các fork. Một fork bất thường có thể phản ánh tải nền, nhiệt độ hoặc sự kiện GC.
- Lưu JSON/CSV để so sánh các commit và JDK sau này; không chỉ chép số tốt nhất vào báo cáo.
- Đo lại nhiều lần trên phần cứng đích và ghi rõ mọi thay đổi môi trường.
- Kiểm tra correctness độc lập trước khi chấp nhận một bản tối ưu.

Đừng chỉ báo cáo phần trăm tăng tốc. Cần nêu kích thước dữ liệu, throughput hoặc latency tuyệt đối, error, phần cứng, JDK và cấu hình benchmark để người khác có thể diễn giải kết quả.

## 10. Scalar loop cũng có thể được JIT vectorize

Tên benchmark `scalarLoop` mô tả cách viết source code theo từng phần tử; nó không khẳng định CPU thực sự chạy từng phép toán scalar. HotSpot có thể tự động vector hóa một số vòng lặp Java thông thường. Vì vậy, phép so sánh trong bài trả lời câu hỏi thực tế: *viết kernel bằng Vector API có tốt hơn vòng lặp Java mà JIT được quyền tối ưu hay không?*

Không nên tắt auto-vectorization trong lần benchmark chính để làm baseline yếu đi. Nếu mục tiêu nghiên cứu là xác định JIT đã sinh instruction nào, dùng profiler hoặc xem assembly như một phép chẩn đoán riêng. Trên một số Linux/JDK phù hợp, JMH có profiler `perfasm`; profiler cần quyền truy cập perf và công cụ hệ thống tương ứng. Kiểm tra profiler khả dụng bằng `-lprof` và đọc hướng dẫn của profiler trước khi dùng.

Vector API cũng không bảo đảm mọi operation đều có instruction SIMD tối ưu trên mọi CPU. Shape không được hỗ trợ có thể rơi về implementation scalar; preferred species giúp chọn shape phù hợp hơn. Các phép toán phức tạp, dữ liệu không liên tục, nhánh rẽ khó dự đoán hoặc kernel bị giới hạn bởi băng thông bộ nhớ có thể không tăng tốc tương ứng với số lane.

## 11. Những lỗi làm benchmark sai lệch

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Đo ngay sau khi JVM khởi động | Đo cả chi phí khởi động và mã chưa tối ưu | Dùng warmup iteration của JMH |
| Chỉ chạy một fork | Kết quả phụ thuộc profile và trạng thái một JVM | Dùng nhiều fork độc lập |
| Tính toán rồi bỏ kết quả | JIT có thể loại bỏ công việc không quan sát được | Trả kết quả hoặc dùng `Blackhole` của JMH |
| Đầu vào là hằng số dễ suy luận | JIT có thể constant-fold hoặc hoist phép tính | Dùng dữ liệu trong state, khởi tạo ở setup và kiểm soát tính đại diện |
| Cấp phát mảng trong benchmark method | Đo thêm allocator/GC thay vì chỉ kernel | Cấp phát trong `@Setup(Level.Trial)` nếu ứng dụng không cấp phát mỗi lần |
| Tự lặp hàng triệu lần trong benchmark method | JIT có thể gộp/biến đổi vòng lặp và làm sai đơn vị đo | Để JMH lặp benchmark invocation |
| Chỉ dùng một kích thước mảng | Kết luận không đại diện các working set khác | Dùng nhiều `@Param` bao phủ cache và dữ liệu lớn |
| Chạy trên máy khác với máy triển khai | Species, CPU, cache và tần số khác nhau | Đo trên phần cứng đích và ghi lại môi trường |
| Máy đang nóng hoặc có tải nền | Tần số CPU và thời gian chạy dao động | Để máy ổn định, theo dõi nhiệt độ và giảm tải nền |
| So sánh hai cấu hình JVM khác nhau | Không biết chênh lệch do code hay flags | Giữ nguyên JDK, GC, heap và JVM options |
| So sánh số thực bằng `==` khi thứ tự phép toán khác | Có thể báo sai dù sai số nằm trong dung sai cho phép | Đặt tolerance theo yêu cầu số học và kiểm thử dữ liệu biên |

Không thêm `System.out.println`, logging, random generation hoặc cấp phát không cần thiết vào benchmark method. Các thao tác này làm thay đổi workload và có thể chi phối thời gian đo.

## 12. Dùng profiler để tìm nguyên nhân

Khi Vector API chậm hơn hoặc không có cải thiện, cần biết kernel bị giới hạn ở đâu trước khi sửa code. Có thể thử profiler JMH phù hợp:

- `-prof gc`: theo dõi allocation rate và hoạt động GC; hữu ích khi benchmark vô tình cấp phát trong vùng đo.
- `-prof perfasm`: trên môi trường Linux hỗ trợ perf, quan sát assembly và bộ đếm liên quan để kiểm tra có instruction vector hay không.
- Các profiler khác: liệt kê bằng `-lprof`; khả năng dùng phụ thuộc OS, quyền và công cụ được cài đặt.

Profiler làm thay đổi overhead và có thể ảnh hưởng kết quả. Dùng profiler để giải thích hành vi, sau đó chạy lại benchmark không profiler để báo cáo hiệu năng chính. Không so sánh score của lần chạy có profiler với lần chạy không profiler.

## 13. Khi nào chấp nhận Vector API trong ứng dụng?

Chỉ cân nhắc đưa kernel Vector API vào ứng dụng khi tất cả điều kiện sau được đáp ứng:

1. Kernel là phần nóng đã được profiler của ứng dụng thực tế xác định, không phải tối ưu một đoạn code ít ảnh hưởng tổng thể.
2. Benchmark JMH cho thấy lợi ích lặp lại trên phần cứng đích và với dữ liệu đại diện.
3. Kết quả số học đáp ứng hợp đồng về sai số, overflow, NaN, infinity và thứ tự reduction.
4. Có fallback hoặc chiến lược triển khai phù hợp cho nền tảng không hỗ trợ instruction vector cần thiết.
5. Đội ngũ chấp nhận rủi ro tương thích của module incubator và có kế hoạch kiểm tra lại khi nâng JDK.

JDK 27 vẫn đánh dấu `jdk.incubator.vector` là incubating API theo JEP 537. Với phần mềm yêu cầu API ổn định dài hạn, hãy giữ ranh giới Vector API bên trong implementation, không xuất các kiểu incubator ra public API. Nếu chưa chứng minh được lợi ích, vòng lặp Java thông thường là lựa chọn đơn giản hơn và JIT có thể tự tối ưu.

## 14. Checklist cho một báo cáo benchmark có thể tái lập

- [ ] Dùng JMH project được thiết lập đúng, có annotation processor.
- [ ] Compiler và JVM fork đều chạy trên JDK 27 và được thêm module `jdk.incubator.vector`.
- [ ] Warmup, measurement, fork và benchmark mode được ghi rõ.
- [ ] Dữ liệu được tạo ngoài vùng đo và đại diện workload thật.
- [ ] Có baseline Java loop và implementation Vector API với cùng hợp đồng.
- [ ] Benchmark tiêu thụ kết quả; không có dead-code elimination hoặc constant folding ngoài ý muốn.
- [ ] Có nhiều kích thước dữ liệu và xử lý đúng phần tử đuôi.
- [ ] Chạy trên phần cứng đích trong điều kiện tải/nhiệt độ được ghi lại.
- [ ] Lưu JSON/CSV và metadata về JDK, CPU, OS, species, JVM flags và commit.
- [ ] Kiểm tra correctness độc lập; không chỉ dựa trên score benchmark.
- [ ] Đo lại không profiler sau khi hoàn tất phân tích.

## Tài liệu tham khảo

- [JEP 537: Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537): trạng thái incubator lần thứ 12 trong JDK 27.
- [JDK 27 Release Notes — Vector API](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): xác nhận Vector API là incubating API trong JDK 27.
- [Package `jdk.incubator.vector` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/package-summary.html): performance notes, implementation scalar dự phòng và hướng dẫn chọn preferred species.
- [Vector — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/Vector.html): lane, shape, species, SIMD và yêu cầu tương thích giữa vector.
- [VectorSpecies — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/jdk/incubator/vector/VectorSpecies.html): `SPECIES_PREFERRED`, `length`, `vectorBitSize` và `loopBound`.
- [OpenJDK JMH project](https://github.com/openjdk/jmh): cách thiết lập benchmark project, archetype và khuyến nghị chạy JMH.
- [JMH Sample 08: Dead-Code Elimination](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_08_DeadCode.java): cách tiêu thụ kết quả để tránh loại bỏ phép tính.
- [JMH Sample 10: Constant Folding](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_10_ConstantFold.java): tránh benchmark đầu vào có thể bị constant-fold.
- [JMH Sample 11: Loops](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_11_Loops.java): lý do tránh tự tạo vòng lặp lồng trong benchmark method.
- [JMH Sample 35: Profilers](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_35_Profilers.java): cách dùng profiler và các giới hạn khi diễn giải kết quả.
- [Maven Central — `org.openjdk.jmh:jmh-core`](https://central.sonatype.com/artifact/org.openjdk.jmh/jmh-core): kiểm tra phiên bản JMH được phát hành.
