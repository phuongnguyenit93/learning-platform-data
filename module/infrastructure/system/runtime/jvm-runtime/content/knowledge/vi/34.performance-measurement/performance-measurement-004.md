# JMH, warm-up, measurement và tiến trình fork độc lập

Đo hiệu năng Java bằng một vòng lặp tự viết và `System.nanoTime()` thường cho kết quả khó tin cậy. JIT có thể tối ưu khác nhau giữa các lần chạy; code có thể bị loại bỏ vì không tạo ra kết quả quan sát được; dữ liệu và cache thay đổi theo thời gian; một lần chạy có thể chịu ảnh hưởng của compilation, garbage collection, OS scheduling hoặc CPU frequency scaling.

**Java Microbenchmark Harness (JMH)** là bộ công cụ thiết kế để đo các đoạn code Java ở cấp độ microbenchmark. JMH cung cấp warm-up iterations, measurement iterations, forked JVM processes, thread groups, state scopes, Blackhole và cơ chế tổng hợp kết quả. Các thành phần này giúp giảm sai lệch phổ biến và làm cho phép đo có thể lặp lại.

Bài học này tập trung vào cách cấu hình JMH đúng: hiểu benchmark mode, warm-up, measurement và fork; chuẩn bị state; tránh dead-code elimination và constant folding; đọc kết quả; chạy profiler; và xây dựng một thí nghiệm có thể so sánh giữa các phiên bản code hoặc cấu hình JVM.

## 1. Microbenchmark là gì và khi nào nên dùng?

Microbenchmark đo một operation nhỏ hoặc một đoạn code được cô lập, ví dụ:

- So sánh hai cách parse một chuỗi.
- Đo chi phí tạo object hoặc chuyển đổi collection.
- So sánh thuật toán tìm kiếm trên cùng input.
- Đo throughput của một hàm encode/decode thuần CPU.
- Kiểm tra allocation của một đoạn code.

Microbenchmark phù hợp để trả lời câu hỏi hẹp về code path. Nó không tự đại diện cho hiệu năng của toàn bộ service, vì service thực còn có request distribution, concurrency, network, database, queueing, cache, GC và giới hạn container.

### 1.1. Vì sao không chỉ dùng System.nanoTime()?

Một phép đo đơn giản:

~~~java
long start = System.nanoTime();
for (int i = 0; i < 1_000_000; i++) {
    calculate(i);
}
long elapsed = System.nanoTime() - start;
System.out.println(elapsed);
~~~

có thể gặp nhiều vấn đề:

- JVM có thể đang warm-up hoặc biên dịch method trong lúc đo.
- Kết quả có thể bị dead-code elimination nếu không được sử dụng.
- Compiler có thể constant-fold phép tính nếu input là hằng số.
- Vòng lặp bên ngoài có thể khiến compiler tối ưu khác với từng invocation thực tế.
- Một lần chạy không thể hiện độ biến thiên giữa process.
- Startup, class loading và GC có thể làm nhiễu phép đo.
- Timer và logging trong vùng đo có thể tạo overhead đáng kể.

JMH quản lý phần lớn các vấn đề harness phổ biến, nhưng không thể sửa một benchmark có workload sai hoặc thiết kế không đại diện.

### 1.2. Phân biệt ba cấp độ đo

| Cấp độ | Câu hỏi | Công cụ phù hợp |
|---|---|---|
| Microbenchmark | Operation nhỏ nào nhanh hơn hoặc allocation ít hơn? | JMH |
| Component benchmark | Một component xử lý workload thực tế ra sao? | Harness/load generator, profiler, JFR |
| End-to-end/load test | Service chịu tải, dependency và latency thực ra sao? | Load testing, application metrics, JFR, GC/thread diagnostics |

Không lấy kết quả JMH của một method rồi suy ra trực tiếp số request/giây của production.

## 2. JMH tổ chức một benchmark như thế nào?

JMH dùng annotation để mô tả workload và harness điều khiển vòng đời thực thi.

Các thành phần chính:

- **Benchmark method:** method được đo, đánh dấu bằng `@Benchmark`.
- **State:** dữ liệu và object mà benchmark sử dụng, khai báo bằng `@State`.
- **Setup/teardown:** chuẩn bị và dọn dữ liệu ở các giai đoạn xác định.
- **Mode:** định nghĩa đại lượng đo như throughput hoặc thời gian mỗi operation.
- **Warm-up:** các iteration chạy trước, kết quả không đưa vào measurement score.
- **Measurement:** các iteration được dùng để tính kết quả.
- **Fork:** process JVM riêng để chạy một trial benchmark.
- **Thread configuration:** số thread và cách chia sẻ state.

~~~mermaid
flowchart TD
    A["JMH launcher"] --> B["Fork JVM process"]
    B --> C["Trial setup"]
    C --> D["Warm-up iterations"]
    D --> E["Measurement iterations"]
    E --> F["Trial teardown"]
    F --> G["Fork result"]
    G --> H["Aggregate across forks"]
~~~

Sơ đồ mô tả vòng đời khái quát. Một lần chạy JMH có thể chứa nhiều benchmark method, parameter combination và fork; mỗi trial được điều khiển theo cấu hình của harness.

## 3. Tạo project JMH

JMH thường được tích hợp vào project Maven hoặc Gradle. Ví dụ dưới đây dùng Maven và JMH 1.37 làm phiên bản minh họa. Chọn phiên bản phù hợp với JDK và build system của project.

### 3.1. Cấu hình Maven tối thiểu

Một `pom.xml` cơ bản:

~~~xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
         https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>com.example</groupId>
    <artifactId>jmh-lab</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
        <jmh.version>1.37</jmh.version>
    </properties>

    <dependencies>
        <dependency>
            <groupId>org.openjdk.jmh</groupId>
            <artifactId>jmh-core</artifactId>
            <version>${jmh.version}</version>
        </dependency>
        <dependency>
            <groupId>org.openjdk.jmh</groupId>
            <artifactId>jmh-generator-annprocess</artifactId>
            <version>${jmh.version}</version>
            <scope>provided</scope>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
                <configuration>
                    <annotationProcessorPaths>
                        <path>
                            <groupId>org.openjdk.jmh</groupId>
                            <artifactId>jmh-generator-annprocess</artifactId>
                            <version>${jmh.version}</version>
                        </path>
                    </annotationProcessorPaths>
                </configuration>
            </plugin>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-shade-plugin</artifactId>
                <version>3.6.0</version>
                <executions>
                    <execution>
                        <phase>package</phase>
                        <goals><goal>shade</goal></goals>
                        <configuration>
                            <finalName>benchmarks</finalName>
                            <transformers>
                                <transformer implementation="org.apache.maven.plugins.shade.resource.ManifestResourceTransformer">
                                    <mainClass>org.openjdk.jmh.Main</mainClass>
                                </transformer>
                            </transformers>
                        </configuration>
                    </execution>
                </executions>
            </plugin>
        </plugins>
    </build>
</project>
~~~

Trong ví dụ, `maven.compiler.release` là 17 để minh họa project baseline. Có thể chọn JDK release khác nếu phù hợp với API và runtime cần đo. JMH cần annotation processor để sinh metadata/harness cho benchmark.

### 3.2. Build và chạy

Đặt source benchmark trong `src/main/java`, sau đó:

~~~bash
mvn clean package
java -jar target/benchmarks.jar
~~~

Lọc một benchmark:

~~~bash
java -jar target/benchmarks.jar '.*ArrayBenchmark.*'
~~~

Không nên chạy benchmark bằng cách gọi method trực tiếp từ IDE hoặc viết một `main()` tự đo thời gian. Hãy chạy qua JMH harness để có warm-up, measurement và fork đúng cấu hình.

## 4. Benchmark method và State

Ví dụ đầu tiên đo thời gian tính tổng một mảng số nguyên.

~~~java
package com.example;

import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
@State(Scope.Thread)
public class ArrayBenchmark {
    @Param({"64", "1024", "16384"})
    public int size;

    private int[] values;

    @Setup(Level.Trial)
    public void setup() {
        values = new int[size];
        for (int i = 0; i < values.length; i++) {
            values[i] = (i * 31) ^ (i >>> 2);
        }
    }

    @Benchmark
    public long sumArray() {
        long sum = 0;
        for (int value : values) {
            sum += value;
        }
        return sum;
    }
}
~~~

### 4.1. @Benchmark

Method được đánh dấu `@Benchmark` là operation mà JMH sẽ gọi và đo. JMH sinh harness để gọi method theo mode, iteration và thread configuration.

Method nên thể hiện operation cần đo, không chứa:

- Logging mỗi invocation.
- Tạo timer thủ công quanh từng lời gọi.
- Đọc input từ file/network trong mỗi lần gọi nếu mục tiêu là đo thuật toán thuần.
- Warm-up loop tự viết thay cho harness.

Nếu I/O là chính điều cần đo, hãy thiết kế benchmark riêng và kiểm soát server, dữ liệu, connection và môi trường.

### 4.2. @State

`@State` khai báo phạm vi chia sẻ state:

| Scope | Vòng đời/chia sẻ | Khi phù hợp |
|---|---|---|
| `Scope.Thread` | Mỗi benchmark thread có một state instance riêng | Tránh contention state; đo operation độc lập |
| `Scope.Benchmark` | Một state instance dùng chung trong benchmark | Đo shared structure hoặc contention có chủ ý |
| `Scope.Group` | State chia sẻ trong nhóm thread | Mô hình producer/consumer hoặc nhóm operation phối hợp |

Scope ảnh hưởng semantics và contention. Nếu muốn đo chi phí truy cập shared map, dùng `Scope.Benchmark`; nếu muốn đo thuật toán độc lập trên dữ liệu riêng, `Scope.Thread` thường phù hợp.

### 4.3. @Param

`@Param` tạo nhiều trial với các giá trị input khác nhau. Trong ví dụ, JMH chạy benchmark với size 64, 1024 và 16384.

Parameter hữu ích để trả lời:

- Thuật toán có đổi độ phức tạp khi input lớn lên không?
- Allocation tăng ra sao theo payload size?
- Một cấu trúc dữ liệu có điểm crossover ở kích thước nào?

Không thêm quá nhiều parameter combination nếu số trial/fork trở nên quá lớn. Ghi rõ parameter trong kết quả để không so nhầm các workload khác nhau.

## 5. Setup và teardown

JMH có ba mức vòng đời thường dùng:

| Level | Thời điểm | Công dụng |
|---|---|---|
| `Level.Trial` | Một lần cho mỗi state instance trong trial của fork (phụ thuộc Scope) | Tạo dữ liệu, cấu trúc hoặc fixture dùng xuyên các iteration |
| `Level.Iteration` | Trước/sau mỗi iteration | Reset state cần thiết giữa các iteration |
| `Level.Invocation` | Trước/sau mỗi invocation | Chuẩn bị/cleanup cho từng operation khi thật sự cần |

### 5.1. Level.Trial

Dùng cho dữ liệu tương đối ổn định và chi phí setup không thuộc operation cần đo:

~~~java
@Setup(Level.Trial)
public void setupTrial() {
    values = createDataset();
}
~~~

Setup trial không được tính vào benchmark method score. Tuy nhiên, setup vẫn có thể ảnh hưởng trạng thái process như heap, class loading và cache. Nếu setup tạo một lượng object rất lớn, GC trong measurement có thể bị ảnh hưởng.

### 5.2. Level.Iteration

Dùng khi cần reset state giữa các iteration:

~~~java
@Setup(Level.Iteration)
public void resetIteration() {
    cursor = 0;
}
~~~

Chi phí setup/teardown iteration thường nằm ngoài phần thời gian invocation được đo, nhưng có thể ảnh hưởng trạng thái runtime và cache. Hãy thiết kế reset sao cho iteration tiếp theo bắt đầu ở trạng thái đã định nghĩa.

### 5.3. Level.Invocation

Invocation setup/teardown chạy rất thường xuyên. Nếu operation chỉ mất vài nanosecond, chi phí quản lý invocation và state reset có thể lớn hơn operation.

Chỉ dùng khi cần bảo đảm mỗi invocation có state riêng hoặc bắt đầu từ điều kiện xác định. Không dùng invocation setup như cách reset mọi object mà không tính tác động tới cache, GC và phân phối memory.

### 5.4. Tránh setup làm sai workload

Nếu mục tiêu là đo chi phí tạo object, không tạo object trong setup rồi chỉ đo getter. Nếu mục tiêu là đo lookup trên collection đã xây dựng, hãy tạo collection ở trial setup để loại chi phí khởi tạo khỏi operation.

Hãy viết rõ:

- Chi phí nào nằm trong benchmark method?
- Chi phí nào được setup trước?
- State có bị thay đổi giữa invocation không?
- Operation có cùng input distribution qua các iteration không?

## 6. Benchmark modes

JMH có các mode phổ biến:

| Mode | Đại lượng đo | Cách đọc |
|---|---|---|
| `Throughput` | Operations trên một đơn vị thời gian | Score càng cao thường càng tốt |
| `AverageTime` | Thời gian trung bình mỗi operation | Score càng thấp thường càng tốt |
| `SampleTime` | Phân phối thời gian sample của operation | Xem percentile và tail behavior |
| `SingleShotTime` | Thời gian một lần thực thi | Hữu ích với operation khởi tạo hoặc batch đặc biệt |
| `All` | Chạy tất cả mode | Dùng khi cần khảo sát nhiều góc nhìn, tốn thời gian hơn |

Ví dụ cấu hình:

~~~java
@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
public class ThroughputBenchmark {
    @Benchmark
    public int calculate() {
        return 17 * 31;
    }
}
~~~

Đây chỉ là ví dụ syntax. Phép tính hằng số này không phải workload tốt để so sánh thuật toán; compiler có thể đơn giản hóa mạnh. Benchmark thực cần input/state phù hợp.

### 6.1. Throughput

Throughput đo số operation hoàn thành trên đơn vị thời gian. Nó phù hợp khi muốn so sánh capacity của operation trong điều kiện thread count và state được kiểm soát.

Khi tăng số benchmark threads, throughput có thể tăng đến điểm bão hòa rồi giảm vì contention, CPU saturation hoặc memory bandwidth. Luôn ghi số thread khi báo kết quả.

### 6.2. AverageTime

AverageTime đo thời gian trung bình trên một operation. Dùng khi câu hỏi là latency trung bình của một operation cô lập.

AverageTime không thay thế p99 của service. Microbenchmark có thể ít biến động hơn production vì không có network, queueing và nhiều nguồn nhiễu bên ngoài.

### 6.3. SampleTime

SampleTime lấy mẫu thời gian operation để quan sát distribution. Nó hữu ích khi muốn thấy tail trong microbenchmark, nhưng sampling cũng có overhead và không phải histogram production.

### 6.4. SingleShotTime

SingleShotTime phù hợp với operation có tính khởi tạo hoặc một lần chạy, ví dụ parse một cấu trúc lớn từ trạng thái mới. Cần cấu hình fork/iteration phù hợp và tránh tái sử dụng state khiến lần chạy sau không còn cùng điều kiện.

## 7. Warm-up iterations

Warm-up là các iteration chạy trước measurement. Mục đích là đưa JVM và code path tới trạng thái đại diện hơn cho workload sau startup:

- Class được load và initialize.
- Method được gọi đủ để thu thập profile.
- JIT có cơ hội biên dịch các hot methods.
- Runtime caches có thể được khởi tạo.
- Một phần allocation/GC behavior ban đầu được làm nóng.

Warm-up không có nghĩa “chờ đủ năm giây là JVM đã ổn định”. Số iteration và thời gian cần phụ thuộc workload, JDK, compiler policy, input và machine.

### 7.1. Cấu hình warm-up

~~~java
@Warmup(
    iterations = 5,
    time = 1,
    timeUnit = TimeUnit.SECONDS
)
~~~

JMH sẽ chạy năm warm-up iterations, mỗi iteration kéo dài khoảng một giây theo cấu hình. Kết quả của warm-up không được dùng làm measurement score.

### 7.2. Nhìn dấu hiệu warm-up đã đủ

Không nên chọn warm-up chỉ bằng thói quen. Hãy xem:

- Score giữa các warm-up iterations có xu hướng ổn định chưa?
- Compilation activity có còn thay đổi mạnh không?
- Allocation rate và GC có biến động lớn không?
- Workload có đi qua cùng code paths như measurement không?
- Có method nào chỉ được gọi sau một số iteration không?

Nếu score còn xu hướng tăng hoặc giảm rõ rệt qua các iteration, có thể warm-up chưa đủ hoặc workload không ổn định.

### 7.3. Warm-up và steady state

Warm-up trong JMH nhằm giảm ảnh hưởng startup/JIT tới measurement. Nó không nhất thiết mô phỏng toàn bộ lifecycle của production service. Service thực có cache, connection pool, class loading động, request mix và traffic pattern phức tạp hơn.

Nếu mục tiêu là đo startup performance, không nên bỏ startup bằng warm-up. Hãy tạo một benchmark hoặc integration experiment riêng cho startup time.

### 7.4. Warm-up phải đại diện

Warm-up với input khác measurement có thể tạo profile không đại diện. Ví dụ warm-up chỉ dùng chuỗi ASCII nhưng measurement dùng Unicode đa dạng; compiler có thể thấy type/value distribution khác nhau.

Dùng cùng phân phối input, state shape và call path giữa warm-up và measurement, trừ khi đang chủ ý kiểm tra profile transition.

## 8. Measurement iterations

Measurement iterations là các iteration được dùng để tính score.

~~~java
@Measurement(
    iterations = 8,
    time = 1,
    timeUnit = TimeUnit.SECONDS
)
~~~

Ví dụ trên đo tám iteration, mỗi iteration khoảng một giây. Tổng measurement time của một trial xấp xỉ tám giây, chưa tính setup, warm-up và teardown.

### 8.1. Chọn thời lượng

Measurement quá ngắn có thể bị ảnh hưởng bởi:

- JIT compilation còn diễn ra.
- Timer granularity và harness overhead.
- OS scheduling/noise.
- GC cycle không xuất hiện đều trong các iteration.
- Operation count quá nhỏ.

Measurement quá dài có thể:

- Tốn thời gian khi có nhiều parameter/fork.
- Làm thermal throttling hoặc CPU frequency thay đổi.
- Đưa workload vào trạng thái memory/GC khác.
- Che giấu drift theo thời gian nếu chỉ xem một score tổng hợp.

Chọn thời lượng đủ để có nhiều operation và nhiều iteration ổn định, nhưng vẫn phù hợp mục tiêu thí nghiệm.

### 8.2. Iteration variance

So sánh score từng iteration để tìm:

- Xu hướng tăng/giảm.
- Outlier.
- GC spike.
- Compilation activity.
- Thay đổi CPU load hoặc thermal state.

Không tự ý loại bỏ outlier chỉ vì nó làm kết quả kém đẹp. Nếu loại, phải có nguyên nhân đo được và ghi rõ tiêu chí.

## 9. Fork — tiến trình JVM độc lập

Fork là một process JVM riêng được JMH khởi chạy để chạy benchmark trial. Đây là cơ chế quan trọng để tránh trạng thái JVM của benchmark trước làm nhiễu benchmark sau.

~~~java
@Fork(3)
public class ArrayBenchmark {
    // benchmark methods
}
~~~

Hoặc command line:

~~~bash
java -jar target/benchmarks.jar -f 3
~~~

Với ba forks, JMH chạy benchmark trong ba JVM process độc lập. Mỗi fork có warm-up và measurement riêng theo cấu hình.

### 9.1. Vì sao cần fork?

JVM process giữ nhiều trạng thái có thể ảnh hưởng phép đo:

- JIT profile và compiled code.
- Code cache contents.
- Class loading/initialization state.
- Heap layout và GC history.
- Static state và runtime caches.
- Runtime flags và compiler decisions.

Nếu chạy nhiều benchmark trong cùng process mà không tách fork, benchmark sau có thể được hưởng profile hoặc state do benchmark trước tạo ra. Fork mới tạo môi trường JVM sạch hơn cho từng trial.

### 9.2. Fork không xóa mọi yếu tố nhiễu

Fork tạo process JVM mới nhưng không tạo máy vật lý mới. Các yếu tố vẫn có thể được chia sẻ:

- CPU cache và memory controller.
- OS page cache.
- Host CPU frequency/thermal state.
- Container CPU quota.
- Background processes.
- Filesystem và network.
- Database hoặc remote service.

Fork giảm contamination từ trạng thái JVM; nó không thay thế kiểm soát môi trường và nhiều lần lặp.

### 9.3. Vì sao không dùng -f 0?

`-f 0` yêu cầu chạy benchmark trong JVM hiện tại thay vì fork process mới. Điều này có thể hữu ích cho debugging hoặc thử nghiệm nhanh, nhưng dễ bị ảnh hưởng bởi class loading, profile, state và các benchmark đã chạy trước đó.

Không dùng `-f 0` cho kết quả benchmark cần so sánh hoặc công bố, trừ khi có lý do rõ ràng và đã kiểm soát process state.

### 9.4. Fork count và độ tin cậy

Nhiều fork giúp quan sát biến thiên giữa process. Tuy nhiên:

- Một fork duy nhất không cho biết độ ổn định giữa JVM process.
- Quá ít fork có thể làm kết quả nhạy với trạng thái host.
- Quá nhiều fork làm thời gian thí nghiệm tăng đáng kể.
- Số fork cần cân bằng với variance, runtime và số parameter combinations.

Bắt đầu với vài forks (ví dụ ba), xem variance giữa forks rồi tăng nếu cần. Không có một số fork tối ưu cho mọi workload.

## 10. Kết hợp warm-up, measurement và fork

Ví dụ cấu hình hoàn chỉnh:

~~~java
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 8, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(value = 3)
@State(Scope.Thread)
public class ParseBenchmark {
    // @Setup và @Benchmark methods
}
~~~

Thứ tự khái quát:

1. JMH khởi chạy fork JVM.
2. Khởi tạo benchmark state cho trial.
3. Chạy các warm-up iterations.
4. Chạy các measurement iterations.
5. Dọn state và kết thúc trial.
6. Lặp lại trên các fork khác.
7. Tổng hợp kết quả.

### 10.1. Thời gian chạy dự kiến

Nếu có 5 warm-up iterations × 1 giây, 8 measurement iterations × 1 giây và 3 forks, phần thời gian iteration danh nghĩa khoảng:

~~~text
3 forks × (5 s warm-up + 8 s measurement) = 39 s
~~~

Thời gian thực tế dài hơn do startup JVM, compilation, setup/teardown, process launch và kết thúc. Nếu có nhiều benchmark methods hoặc parameters, tổng thời gian tăng theo số trial.

### 10.2. Annotation và command line

Có thể cấu hình trong annotation hoặc override từ command line:

~~~bash
java -jar target/benchmarks.jar \
  '.*ArrayBenchmark.*' \
  -wi 5 -w 1s \
  -i 8 -r 1s \
  -f 3 -t 1
~~~

Ý nghĩa:

- `-wi`: số warm-up iterations.
- `-w`: thời lượng mỗi warm-up iteration.
- `-i`: số measurement iterations.
- `-r`: thời lượng mỗi measurement iteration.
- `-f`: số fork processes.
- `-t`: số benchmark threads.

Các option có thể được override theo cấu hình JMH. Lưu command line đầy đủ cùng kết quả để người khác tái lập.

## 11. Ngăn dead-code elimination và constant folding

JIT tối ưu code dựa trên observable behavior. Nếu kết quả benchmark không được sử dụng, compiler có thể loại bỏ computation. Nếu input là hằng số, compiler có thể tính kết quả trước.

### 11.1. Dead-code elimination

Ví dụ không tốt:

~~~java
@Benchmark
public void badBenchmark() {
    long result = expensiveCalculation();
}
~~~

Nếu result không được quan sát và method không có side effect cần giữ, computation có thể bị loại bỏ hoặc rút gọn.

Cách đơn giản là trả về kết quả:

~~~java
@Benchmark
public long calculation() {
    return expensiveCalculation();
}
~~~

JMH tiêu thụ giá trị trả về để kết quả có thể quan sát được.

### 11.2. Blackhole

Nếu benchmark tạo nhiều kết quả hoặc method trả về void, dùng `Blackhole`:

~~~java
import org.openjdk.jmh.infra.Blackhole;

@Benchmark
public void consumeResults(Blackhole blackhole) {
    blackhole.consume(calculateA());
    blackhole.consume(calculateB());
}
~~~

Blackhole giúp ngăn compiler loại bỏ computation chỉ vì kết quả không được sử dụng. Không tự tạo một Blackhole riêng hoặc gọi `consumeCPU()` như cách thay thế không hiểu rõ semantics; dùng cơ chế JMH cung cấp.

### 11.3. Constant folding

Ví dụ không tốt:

~~~java
@Benchmark
public int constantInput() {
    return 12345 * 67890;
}
~~~

Compiler có thể tính kết quả tại compile time. Đưa input từ state được khởi tạo runtime:

~~~java
@State(Scope.Thread)
public class InputState {
    int left;
    int right;

    @Setup
    public void setup() {
        left = Integer.parseInt(System.getProperty("bench.left", "12345"));
        right = Integer.parseInt(System.getProperty("bench.right", "67890"));
    }

    @Benchmark
    public int multiply() {
        return left * right;
    }
}
~~~

Đây chỉ là minh họa input runtime; nếu các giá trị vẫn cố định trong toàn bộ trial, compiler có thể suy ra thêm điều gì đó tùy cách code và profile. Với thuật toán thực, dùng dataset đại diện và tránh để compiler nhìn thấy toàn bộ kết quả là hằng số.

## 12. Vòng lặp trong benchmark

Không nên tự viết một vòng lặp lớn để gọi operation hàng triệu lần rồi chia tổng thời gian cho số lần lặp mà không cân nhắc tối ưu hóa. JMH đã có harness điều khiển invocation.

Ví dụ dễ sai:

~~~java
@Benchmark
public long looped() {
    long sum = 0;
    for (int i = 0; i < 1_000_000; i++) {
        sum += operation(i);
    }
    return sum;
}
~~~

Compiler có thể tối ưu toàn bộ loop theo cách khác với một operation độc lập. Harness overhead được amortize, nhưng số đo là một batch lớn chứ không phải latency của từng invocation.

Vòng lặp trong benchmark vẫn hợp lý nếu operation thật sự là batch processing hoặc vectorized loop. Khi đó hãy gọi rõ benchmark đo batch nào, dùng input nào và diễn giải score theo batch, không gọi đó là latency một item.

## 13. Thread count và state contention

JMH có thể chạy benchmark với nhiều thread:

~~~bash
java -jar target/benchmarks.jar -t 1
java -jar target/benchmarks.jar -t 4
java -jar target/benchmarks.jar -t 8
~~~

Số thread ảnh hưởng:

- CPU utilization và parallelism.
- Shared-state contention.
- Lock queue và cache-line bouncing.
- Allocation và GC.
- Throughput và latency.

### 13.1. Scope.Thread

Mỗi benchmark thread có state riêng. Đây là lựa chọn tốt khi đo operation độc lập và không muốn state sharing tạo contention.

### 13.2. Scope.Benchmark

State dùng chung cho tất cả benchmark threads. Hữu ích khi muốn đo concurrent access tới shared map, queue hoặc counter.

### 13.3. Group threads

`@Group` và `@GroupThreads` cho phép định nghĩa nhóm operation khác nhau cùng chạy trên shared state, ví dụ hai reader và một writer.

~~~java
@State(Scope.Group)
public class SharedState {
    private final java.util.concurrent.atomic.AtomicInteger value =
            new java.util.concurrent.atomic.AtomicInteger();

    @Group("readWrite")
    @GroupThreads(2)
    @Benchmark
    public int read() {
        return value.get();
    }

    @Group("readWrite")
    @GroupThreads(1)
    @Benchmark
    public void write() {
        value.incrementAndGet();
    }
}
~~~

Ví dụ này đo shared atomic access trong một group. Nếu muốn đo cấu trúc dữ liệu khác, hãy dùng đúng synchronization semantics của cấu trúc đó; benchmark score không thay thế test concurrency và không chứng minh absence of data race.

## 14. Đọc kết quả JMH

Output thường có các trường:

- Benchmark name.
- Mode.
- Cnt: số measurement results được tổng hợp.
- Score: giá trị đo.
- Error: khoảng sai số được JMH báo theo cấu hình thống kê.
- Units: đơn vị.
- Parameters: giá trị `@Param`.

Ví dụ output minh họa:

~~~text
Benchmark                 Mode  Cnt   Score   Error  Units
ArrayBenchmark.sumArray   avgt   24  12.450 ± 0.310  us/op
~~~

Đây là dữ liệu giả lập để giải thích format, không phải số đo thực.

### 14.1. Score

Score phải được đọc cùng Mode và Units:

- `thrpt`: operations/second; cao hơn thường tốt hơn.
- `avgt`: time/operation; thấp hơn thường tốt hơn.
- `sample`: distribution của thời gian sample; xem percentile.
- `ss`: thời gian single-shot; đọc cùng cấu hình iteration/fork.

Không so sánh score nếu benchmark mode hoặc đơn vị khác nhau mà chưa quy đổi đúng.

### 14.2. Error và variance

`Error` là khoảng bất định thống kê mà JMH in ra cho score, không phải sai số tuyệt đối của từng invocation. Độ rộng phụ thuộc sample/fork variation và thống kê harness.

Nếu hai score chênh lệch nhỏ hơn độ biến thiên, chưa đủ bằng chứng nói một implementation nhanh hơn. Hãy xem fork-level results, iteration behavior và lặp lại trong môi trường ổn định.

### 14.3. So sánh tỷ lệ

Nếu benchmark A có 10 us/op và B có 8 us/op:

```text
speedup = 10 / 8 = 1.25x
relative time reduction = (10 - 8) / 10 = 20%
```

Chỉ kết luận B nhanh hơn trong workload và môi trường đã đo. Không suy rộng sang mọi input size, concurrency hoặc production traffic.

## 15. Profiling bên trong JMH

JMH có thể chạy profiler để bổ sung bằng chứng:

~~~bash
java -jar target/benchmarks.jar -prof gc
~~~

`-prof gc` giúp quan sát allocation rate và GC-related metrics như bytes/op, allocation rate hoặc GC count/time tùy profiler/runtime.

Các profiler khác phụ thuộc OS, JDK và công cụ đã cài. Kiểm tra:

~~~bash
java -jar target/benchmarks.jar -lprof
~~~

### 15.1. Allocation

Nếu hai implementation có score gần nhau nhưng một implementation allocation nhiều hơn, dưới tải lớn nó có thể tạo GC pressure khác. Xem:

- Bytes allocated per operation.
- Allocation rate.
- GC count/time.
- Heap size và collector.

### 15.2. CPU profile

CPU profiler giúp tìm method chiếm CPU trong benchmark. Cần phân biệt sampling overhead và profiler compatibility. So sánh benchmark baseline không profiler với run có profiler nếu overhead đáng kể.

### 15.3. JFR

JFR có thể dùng để xem compilation, execution samples, GC và thread activity trong quá trình benchmark. JMH hỗ trợ profiler tùy phiên bản/distribution; nếu dùng JFR ngoài harness, ghi rõ cách khởi chạy và đảm bảo recording bao phủ đúng fork.

Không bật nhiều profiler nặng trong cùng run rồi coi score đó là baseline.

## 16. Kiểm soát JVM flags và môi trường

JMH fork cho phép truyền JVM arguments:

~~~bash
java -jar target/benchmarks.jar \
  -f 3 \
  -jvmArgsAppend "-Xms2g -Xmx2g -XX:+UseG1GC"
~~~

Ghi lại:

- JDK vendor/version/build.
- JVM flags đầy đủ.
- Heap min/max.
- GC collector.
- CPU model/core và CPU quota.
- OS/kernel.
- RAM và memory limit.
- JMH version.
- Benchmark parameters, mode, threads, warm-up, measurement và forks.

### 16.1. CPU frequency và thermal throttling

CPU có thể thay đổi frequency theo nhiệt độ và power policy. Một benchmark kéo dài có thể chạy nhanh lúc đầu rồi chậm khi máy nóng. Giữ môi trường ổn định, tránh chạy các workload nền và theo dõi nhiệt/CPU frequency nếu cần.

### 16.2. Container CPU quota

Một container có thể nhìn thấy nhiều CPU nhưng chỉ được cấp một quota nhỏ. JVM ergonomics và scheduler behavior có thể phụ thuộc số processor khả dụng mà runtime nhận diện. Ghi quota và kiểm tra CPU throttling khi benchmark trong container.

### 16.3. Không so sánh giữa máy khác nhau mà thiếu ngữ cảnh

Hai score đo trên CPU/JDK khác nhau không thể được coi là so sánh trực tiếp. Nếu cần so sánh môi trường, hãy chạy cùng benchmark trên từng máy với metadata đầy đủ và diễn giải như phép đo hệ thống, không chỉ phép đo code.

## 17. So sánh hai implementation đúng cách

Ví dụ so sánh hai cách tính tổng:

~~~java
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@State(Scope.Thread)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(3)
public class SumImplementations {
    @Param({"128", "4096", "65536"})
    public int size;

    int[] values;

    @Setup
    public void setup() {
        values = new int[size];
        for (int i = 0; i < size; i++) {
            values[i] = i * 17 + 3;
        }
    }

    @Benchmark
    public long loopSum() {
        long sum = 0;
        for (int i = 0; i < values.length; i++) {
            sum += values[i];
        }
        return sum;
    }

    @Benchmark
    public long enhancedForSum() {
        long sum = 0;
        for (int value : values) {
            sum += value;
        }
        return sum;
    }
}
~~~

JMH chạy hai method với cùng state/parameters và cấu hình. Kết quả có thể khác theo size, JDK và CPU. Không giả định enhanced for hoặc indexed loop luôn nhanh hơn; compiler có thể tối ưu chúng tương tự.

### 17.1. Một biến mỗi lần

Khi so sánh implementation:

- Giữ input và state tương đương.
- Giữ JDK, flags, mode và thread count giống nhau.
- Thay đổi một yếu tố mỗi lần.
- Dùng nhiều forks.
- Kiểm tra kết quả có đúng và tương đương semantics.
- Chạy profiler khi cần giải thích chênh lệch.

Nếu implementation A làm ít công việc hơn hoặc bỏ qua validation mà B thực hiện, score không phải so sánh công bằng.

## 18. Warm-up, fork và benchmark state trong thực tế

Một số tình huống cần lựa chọn cẩn thận:

### 18.1. Benchmark có cache

Nếu operation đọc cache:

- Warm-up có thể làm cache nóng.
- Trial setup có thể pre-populate cache.
- Measurement có thể chỉ đo cache hit.
- Cache miss path cần benchmark riêng.

Hãy quyết định đang đo cold cache, warm cache hay tỷ lệ hit/miss thực tế. Không để kết quả phụ thuộc ngẫu nhiên vào thứ tự benchmark.

### 18.2. Benchmark allocation

Nếu đo allocation:

- Tạo object trong benchmark method nếu đó là operation cần đo.
- Không giữ tất cả object trong collection nếu mục tiêu là allocation ngắn hạn.
- Dùng `-prof gc` để xem bytes/op.
- Theo dõi GC để hiểu ảnh hưởng của allocation rate.

Không ép GC thủ công trong mỗi invocation để tạo kết quả “sạch”; điều đó thay đổi workload thành benchmark GC.

### 18.3. Benchmark synchronization

Nếu muốn đo contention:

- Chọn `Scope.Benchmark` để các thread chia sẻ state.
- Cấu hình `-t` hoặc `@Threads`.
- Có workload đủ dài để contention xuất hiện.
- Dùng profiler/JFR để xem lock và CPU.

Nếu dùng `Scope.Thread`, mỗi thread có state riêng và có thể vô tình loại bỏ contention mà bạn muốn đo.

### 18.4. Benchmark code phụ thuộc class loading

JMH warm-up thường làm class được load trước measurement. Nếu mục tiêu là đo class loading/startup, cần thiết kế thí nghiệm process-level hoặc single-shot phù hợp thay vì đo method đã warm-up.

## 19. Lỗi benchmark thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Không có warm-up | Score chịu ảnh hưởng startup/JIT | Cấu hình warm-up đủ và kiểm tra iteration trend |
| Không fork | JVM state giữa benchmark bị chia sẻ | Dùng fork process độc lập |
| Dùng một fork duy nhất | Không thấy variance giữa process | Dùng nhiều forks |
| Không consume result | Compiler có thể loại computation | Return value hoặc Blackhole |
| Input là hằng số | Constant folding | Dùng state/input runtime đại diện |
| Setup sai level | Đo nhầm chi phí hoặc state bị lệch | Chọn Trial/Iteration/Invocation theo mục tiêu |
| Tự viết loop quá lớn | Compiler tối ưu batch khác operation | Đo invocation riêng hoặc định nghĩa rõ batch |
| Log trong benchmark method | Đo I/O/logging thay vì operation | Loại logging khỏi hot path |
| So sánh số đo khác mode | Diễn giải sai đơn vị | Giữ mode/unit giống nhau |
| Đổi nhiều JVM flags cùng lúc | Không biết biến nào tạo khác biệt | Thay một biến mỗi thí nghiệm |
| Chỉ chạy một lần | Dễ bị host noise | Lặp nhiều fork và kiểm tra variance |
| Dùng microbenchmark làm service capacity | Bỏ qua queue, I/O, dependency | Thực hiện load test riêng |
| Bỏ qua GC/allocation | Hiểu sai nguyên nhân score | Chạy profiler và xem allocation |
| Warm-up input khác measurement | JIT profile không đại diện | Dùng cùng input distribution |
| Loại outlier tùy ý | Báo cáo thiên lệch | Ghi tiêu chí loại và nguyên nhân |

## 20. Quy trình benchmark có thể tái lập

Một quy trình thực tế:

1. Viết câu hỏi đo cụ thể và xác định operation.
2. Xác nhận hai implementation có semantics tương đương.
3. Chọn state scope, input distribution và parameter.
4. Chọn benchmark mode và output unit.
5. Chọn warm-up iterations dựa trên convergence.
6. Chọn measurement iterations đủ dài và đủ mẫu.
7. Chọn số fork để quan sát process variance.
8. Ghi JDK, JVM flags, JMH version và hardware/container.
9. Chạy baseline không profiler.
10. Chạy profiler riêng khi cần giải thích allocation/CPU/GC.
11. Lưu command line và raw output.
12. So sánh score cùng error/variance, không chỉ điểm trung bình.
13. Lặp lại khi thay đổi một biến.
14. Xác minh kết quả bằng benchmark cấp component hoặc load test nếu cần suy luận về service.

### 20.1. Ví dụ command tái lập

~~~bash
java -jar target/benchmarks.jar \
  '.*SumImplementations.*' \
  -p size=128,4096,65536 \
  -bm avgt \
  -tu us \
  -wi 5 -w 1s \
  -i 8 -r 1s \
  -f 3 \
  -t 1
~~~

Lưu output vào file cùng metadata:

~~~bash
java -jar target/benchmarks.jar '.*SumImplementations.*' -f 3 > result.txt
~~~

Trên PowerShell có thể dùng redirect tương tự. Đảm bảo giữ cả stderr nếu cần compiler warnings hoặc startup diagnostics.

## 21. Mẫu báo cáo kết quả

### Bối cảnh

- Benchmark question:
- Application/source revision:
- JMH version:
- JDK vendor/version/build:
- OS/CPU:
- Container quota:
- Heap/GC/JVM flags:
- Benchmark mode/unit:
- State scope:
- Parameters:
- Threads:
- Warm-up:
- Measurement:
- Forks:

### Kết quả

| Implementation | Mode/unit | Fork count | Score | Error/variance | Allocation |
|---|---|---:|---:|---:|---:|
| A | | | | | |
| B | | | | | |

### Diễn giải

- Chênh lệch score:
- Variance giữa forks:
- Iteration trend:
- GC/allocation evidence:
- CPU profile:
- Input sizes có crossover:
- Giới hạn của thí nghiệm:

### Kết luận

Nêu implementation nào tốt hơn trong điều kiện đã đo, mức chênh lệch, độ biến thiên và những workload chưa được kiểm tra. Nếu khoảng sai số chồng lấn hoặc variance lớn, ghi rằng dữ liệu chưa đủ để kết luận.

## 22. Checklist trước khi tin vào kết quả

- [ ] Benchmark method thực hiện đúng operation cần đo.
- [ ] Hai implementation có semantics tương đương.
- [ ] Input/state đại diện và không bị constant-fold ngoài ý muốn.
- [ ] Kết quả được return hoặc consume bằng Blackhole.
- [ ] Setup/teardown ở đúng Level.
- [ ] State Scope phù hợp với contention cần đo.
- [ ] Benchmark mode và unit được ghi rõ.
- [ ] Warm-up đủ để score không còn drift rõ rệt.
- [ ] Measurement có đủ iteration và thời lượng.
- [ ] Có nhiều fork process độc lập.
- [ ] Không chạy `-f 0` cho kết quả cần so sánh nghiêm túc.
- [ ] JVM flags, JDK và machine/container được ghi lại.
- [ ] Không có logging hoặc I/O ngoài mục tiêu trong hot path.
- [ ] Allocation/GC được kiểm tra khi liên quan.
- [ ] Raw output và command line được lưu.
- [ ] Kết luận không suy rộng từ microbenchmark sang production nếu chưa có load test.

## Ghi nhớ

JMH là harness dành cho microbenchmark Java. Benchmark method được đánh dấu bằng `@Benchmark`, state được quản lý qua `@State`, setup/teardown có các level Trial, Iteration và Invocation. Mode quyết định đo throughput, average time, sample time hay single-shot time. Return value hoặc Blackhole giúp giữ computation observable và tránh dead-code elimination.

Warm-up iterations cho JVM cơ hội load class, thu profile và biên dịch hot methods trước measurement. Measurement iterations tạo score; hãy xem xu hướng giữa các iteration để phát hiện drift. Fork tạo JVM process độc lập, giúp tránh profile, code cache, heap và static state từ trial trước làm nhiễu trial sau. Fork không loại bỏ host noise, CPU throttling hoặc OS cache; cần nhiều fork và môi trường được ghi nhận.

Một benchmark đáng tin cậy phải giữ input, semantics, mode, JDK, flags và môi trường tương đương; dùng warm-up/measurement/fork hợp lý; kiểm tra variance, allocation và GC; lưu raw output cùng command line. JMH trả lời câu hỏi về operation cô lập. Muốn kết luận về component hoặc service, cần benchmark cấp cao hơn và load test với traffic, dependency và giới hạn tài nguyên thực tế.
