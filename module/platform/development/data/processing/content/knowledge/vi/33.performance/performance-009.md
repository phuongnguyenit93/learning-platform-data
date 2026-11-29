# Dùng JMH khi đo phép tính nhỏ trong JVM

## 1. Đặt đúng câu hỏi hiệu năng

Trong module **DATA_PROCESSING**, người học xây dựng pipeline dữ liệu bằng các thao tác **chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp**, kết hợp Java Collections với Stream API. Các pipeline có thể hoạt động theo **batch**, **streaming** hoặc chạy **phân tán**, kèm trạng thái, cửa sổ thời gian, điều tiết tải, xử lý lỗi và kiểm chứng kết quả.

Khi một pipeline chậm, câu hỏi thường xuất hiện là: “Dùng vòng lặp `for` hay `Stream` để lọc và tính tổng nhanh hơn?”, “Hàm chuẩn hóa chuỗi nào tốn ít CPU hơn?”, hoặc “Một phép biến đổi nhỏ có tạo nhiều object không?”. Đây là những câu hỏi về **chi phí của một đơn vị xử lý nhỏ trong JVM**. **JMH (Java Microbenchmark Harness)** là công cụ phù hợp để đo chúng trong điều kiện được kiểm soát.

Mục tiêu bài học thuộc chương **Hiệu năng** là biết khi nào cần JMH, cách tổ chức benchmark tránh các phép tối ưu làm sai lệch kết quả, và cách đọc số đo để ra quyết định phù hợp với hiệu năng thực tế của pipeline.

Sau bài này, người học có thể:

- Giải thích vì sao `System.nanoTime()` đặt quanh một đoạn code chạy vài lần chưa đủ để so sánh hiệu năng nhỏ trong JVM.
- Tạo benchmark JMH cho hai cách xử lý dữ liệu có **kết quả nghiệp vụ tương đương**.
- Dùng warmup, measurement iteration, fork, input state, tham số kích thước dữ liệu và kết quả trả về/`Blackhole` đúng mục đích.
- Đọc `Score`, `Error`, `Mode`, `Units` và số byte cấp phát; phát hiện benchmark so sánh không công bằng.
- Phân biệt kết luận từ **microbenchmark** với thông lượng, độ trễ và mức sử dụng tài nguyên của pipeline hoàn chỉnh.

## 2. JMH đo điều gì và không đo điều gì?

JMH là bộ khung benchmark cho code trên JVM. Nó tạo vòng lặp đo phù hợp, thực hiện **khởi động nóng (warmup)**, chạy nhiều **lượt đo (measurement iterations)**, có thể tách thành nhiều **JVM fork** độc lập, đồng thời thu thập thống kê thời gian hoặc thông lượng.

Một phép đo JMH thường trả lời câu hỏi: **Với đầu vào và môi trường JVM cụ thể, một lần gọi phép tính này tiêu tốn bao nhiêu thời gian hoặc bao nhiêu tài nguyên?**

| Cần tìm hiểu | Phép đo phù hợp | Vì sao |
| --- | --- | --- |
| Chi phí lọc + tính tổng mảng 128 phần tử bằng `for` so với `IntStream` | JMH microbenchmark | Cô lập hai đoạn tính toán nhỏ |
| Hàm parse/normalize chuỗi có cấp phát thêm object không | JMH với GC profiler | Đo thời gian và lượng cấp phát trong phạm vi JVM |
| Toàn pipeline batch xử lý được bao nhiêu bản ghi/giây | Benchmark tích hợp hoặc end-to-end | Cần tính đọc nguồn, ghi đích, serialize, GC và I/O |
| Consumer streaming có bị backpressure và tăng p99 latency không | Kiểm thử tải hệ thống và quan sát thời gian thực | Phụ thuộc broker, queue, state store, cửa sổ và điều tiết tải |
| Join phân tán có bị network shuffle hoặc skew không | Benchmark hệ thống phân tán và profiler | Chi phí chính có thể nằm ngoài JVM method nhỏ |
| Kết quả xử lý có đúng sau retry/replay không | Unit test, integration test, property-based test | Benchmark hiệu năng không thay thế kiểm chứng tính đúng |

Ví dụ, JMH có thể xác nhận một phép tính giảm chi phí từ mức A xuống mức B trên máy thử nghiệm. Nhưng không đủ cơ sở để kết luận toàn hệ thống tăng cùng tỷ lệ: một pipeline có thể bị giới hạn bởi đĩa, mạng, hàng đợi, checkpoint, ghi database hoặc GC. **Kết quả JMH chỉ có ý nghĩa trong phạm vi hàm và dữ liệu đã đo.**

## 3. Vì sao cách đo thủ công dễ đánh lừa?

Cách tiếp cận tưởng hợp lý:

~~~java
long start = System.nanoTime();
long result = data.stream().filter(x -> x % 2 == 0).count();
long elapsed = System.nanoTime() - start;
System.out.println(result + " took " + elapsed + " ns");
~~~

Đo một lần như trên thường phản ánh cả tác động của những thứ ngoài phép tính:

| Nguyên nhân | Hệ quả thường gặp | JMH giúp kiểm soát như thế nào |
| --- | --- | --- |
| Biên dịch JIT và tối ưu hóa chưa ổn định | Những lần chạy đầu chậm hơn hẳn | Tách lượt warmup khỏi lượt đo |
| JVM có nhiều giai đoạn biên dịch; deoptimization có thể xảy ra | Thời gian thay đổi theo thời điểm | Lặp lại nhiều iteration và có thể dùng nhiều fork |
| Kết quả tính không được sử dụng | JIT có thể xóa bớt hoặc toàn bộ phép tính | JMH hỗ trợ tiêu thụ giá trị trả về hoặc `Blackhole` |
| Input là hằng số đơn giản | Compiler có thể rút gọn, constant folding | Sinh dữ liệu runtime trong trạng thái benchmark |
| Benchmark tự cấp phát hoặc tạo dữ liệu trong vòng đo | Đo cả khâu chuẩn bị ngoài mục tiêu | Dùng `@Setup` cho dữ liệu không muốn đo |
| GC, thread khác, CPU turbo, nhiệt độ, tải nền | Nhiễu, biến động giữa các lần thử | Thống kê nhiều lần; ghi rõ điều kiện chạy |
| Hai phương án có kết quả khác nhau | “Nhanh hơn” có thể chỉ vì làm ít việc hơn | Kiểm chứng tính đúng trước khi benchmark |
| Gộp phép xử lý nhỏ với logging, I/O | Thời gian đo bị thao tác bên ngoài lấn át | Cô lập phần tính toán cần so sánh |

JMH không loại bỏ hoàn toàn nhiễu của hệ điều hành, scheduler, thay đổi xung CPU hoặc dữ liệu không đại diện. Nó giúp **thiết kế phép đo tốt hơn**, còn người viết benchmark vẫn phải chọn input, trạng thái và phương pháp so sánh đúng.

## 4. Thiết kế thí nghiệm công bằng

Giả sử pipeline cần tính **tổng các giá trị chẵn** của một mảng `int[]`. Hai cách triển khai có cùng hợp đồng:

~~~java
// Cách 1: vòng lặp.
long sum = 0;
for (int value : values) {
    if ((value & 1) == 0) {
        sum += value;
    }
}

// Cách 2: Stream API trên primitive.
long streamSum = Arrays.stream(values)
        .filter(value -> (value & 1) == 0)
        .asLongStream()
        .sum();
~~~

Hai đoạn đều duyệt tập đầu vào, lọc số chẵn và cộng bằng `long` để hạn chế rủi ro tràn số khi tổng lớn. Phải xác nhận cả hai trả cùng kết quả trước khi so thời gian. Tránh vô tình so một `Stream<Integer>` cần boxing với vòng lặp trên `int[]` rồi suy ra kết luận về **mọi** cách dùng Stream API; khi muốn đo boxing, hãy coi đó là một thí nghiệm riêng.

Với phép tính này, nên cố định những yếu tố sau:

1. **Kích thước dữ liệu:** thử ít nhất một mảng nhỏ và một mảng lớn; chi phí thiết lập stream ảnh hưởng khác nhau theo số phần tử.
2. **Phân bố đầu vào:** cùng dữ liệu cho mọi phương án, với tỷ lệ giá trị chẵn/lẻ đại diện nghiệp vụ.
3. **Kiểu dữ liệu và kết quả:** cả hai cùng xử lý `int[]` và trả `long`; cùng hợp đồng overflow và null.
4. **Phần nằm trong thời gian đo:** chỉ lọc và cộng; chuẩn bị dữ liệu trước vòng đo.
5. **Môi trường:** cùng JDK, cùng JVM options, phần cứng và trạng thái tải hợp lý.
6. **Phương thức thực thi:** đo luồng đơn trước; nếu sản xuất có nhiều luồng, thiết kế thí nghiệm cạnh tranh tài nguyên riêng.

Dữ liệu nhỏ có thể nằm trong cache, trong khi dữ liệu lớn gây áp lực lên bộ nhớ. Vì vậy cần báo cáo **theo từng kích thước**, không lấy một con số để khẳng định lựa chọn luôn nhanh nhất.

## 5. Tạo project JMH

Một cách thuận tiện là tạo project Maven bằng archetype của JMH. Ví dụ dưới đây cố định phiên bản JMH **1.37** để các bước có thể tái hiện; môi trường cần có JDK (ví dụ Java 17) và Maven.

~~~bash
mvn archetype:generate \
  -DinteractiveMode=false \
  -DarchetypeGroupId=org.openjdk.jmh \
  -DarchetypeArtifactId=jmh-java-benchmark-archetype \
  -DarchetypeVersion=1.37 \
  -DgroupId=example \
  -DartifactId=jmh-data-processing \
  -Dversion=1.0-SNAPSHOT
cd jmh-data-processing
~~~

Đặt lớp dưới đây tại `src/main/java/example/SumEvenBenchmark.java`. JMH dùng annotation processor để tạo mã chạy benchmark; với Maven archetype, việc đóng gói sẽ tạo file `target/benchmarks.jar`, dùng để chạy benchmark từ một tiến trình JVM thích hợp.

### Ví dụ hoàn chỉnh: lọc và tổng hợp với `for` và `Stream`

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
import org.openjdk.jmh.annotations.Threads;
import org.openjdk.jmh.annotations.Warmup;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(2)
@Threads(1)
public class SumEvenBenchmark {

    @Param({"128", "100000"})
    public int size;

    private int[] values;

    @Setup(Level.Trial)
    public void prepareData() {
        // Cố định seed giúp các phép thử dùng input có thể tái lập.
        Random random = new Random(42);
        values = new int[size];

        for (int i = 0; i < size; i++) {
            values[i] = random.nextInt(10_000);
        }
    }

    @Benchmark
    public long loopFilterAndSum() {
        long sum = 0L;
        for (int value : values) {
            if ((value & 1) == 0) {
                sum += value;
            }
        }
        return sum;
    }

    @Benchmark
    public long streamFilterAndSum() {
        return Arrays.stream(values)
                .filter(value -> (value & 1) == 0)
                .asLongStream()
                .sum();
    }
}
~~~

Mỗi phương án được JMH gọi nhiều lần theo cấu hình. `@State(Scope.Thread)` cho mỗi worker thread một trạng thái riêng; `@Param` tạo hai trường hợp dữ liệu `128` và `100000` phần tử. `@Setup(Level.Trial)` dựng mảng một lần cho mỗi trial tương ứng, tránh tính thời gian tạo mảng vào chi phí xử lý.

Dữ liệu được sinh khi benchmark chạy, thay vì được định nghĩa là biểu thức hằng mà compiler dễ rút gọn. Dù dùng seed cố định, mỗi phép đo vẫn phải thực sự truy cập và xử lý mảng. Hai phương thức trả kết quả `long` để JMH sử dụng; do đó không cần gọi `Blackhole.consume()` ở từng vòng lặp.

**Lưu ý:** Vì mảng được tái sử dụng, benchmark đo thao tác xử lý trên dữ liệu sẵn có. Nếu ứng dụng thực tế phải phân bổ, parse hoặc giải nén dữ liệu **cho mỗi lần xử lý**, hãy đo thêm một trường hợp riêng có các chi phí đó hoặc đo end-to-end. Không tự động cộng gộp hai loại phép đo.

### Biên dịch và chạy

~~~bash
mvn clean verify
java -jar target/benchmarks.jar SumEvenBenchmark
~~~

Chỉ chọn benchmark có tên `SumEvenBenchmark` để tránh chạy các benchmark mẫu khác mà archetype có thể tạo sẵn. Khi cần dữ liệu về cấp phát và báo cáo máy đọc được:

~~~bash
java -jar target/benchmarks.jar SumEvenBenchmark \
  -prof gc \
  -rf json \
  -rff jmh-results.json
~~~

Trong ví dụ này, chú thích cấu hình cho mỗi benchmark là:

| Annotation | Ý nghĩa |
| --- | --- |
| `@Benchmark` | Chỉ ra phương thức cần đo |
| `@State(Scope.Thread)` | Trạng thái riêng cho từng benchmark thread |
| `@Param({"128", "100000"})` | Chạy benchmark với từng kích thước mảng |
| `@Setup(Level.Trial)` | Chuẩn bị input trước khi đo của một trial |
| `@Warmup(iterations = 5, time = 1, …)` | Chạy các lượt làm nóng, không lấy vào score chính |
| `@Measurement(iterations = 5, time = 1, …)` | Đo 5 lượt, mỗi lượt có thời lượng mục tiêu 1 giây |
| `@Fork(2)` | Lặp qua 2 JVM fork độc lập để giảm phụ thuộc trạng thái một JVM |
| `@Threads(1)` | Đo trường hợp một luồng xử lý |
| `@BenchmarkMode(Mode.AverageTime)` | Đo thời gian trung bình cho một lần gọi benchmark |
| `@OutputTimeUnit(MICROSECONDS)` | Trình bày kết quả theo microsecond/operation |

Các giá trị `5`, `1 giây` và `2 fork` là cấu hình **minh họa**, không phải định mức luôn đúng. Benchmark rất ngắn có thể cần điều chỉnh để ổn định; benchmark nặng có thể cần thời lượng khác. Tùy chọn CLI của JMH như `-f`, `-wi`, `-i` có thể dùng để thay đổi fork, warmup và measurement khi chạy.

## 6. Tại sao phải trả về kết quả hoặc dùng Blackhole?

JIT có quyền tối ưu những phép tính không ảnh hưởng hành vi quan sát được. Benchmark sau không có giá trị đáng tin:

~~~java
@Benchmark
public void ignoredCalculation() {
    long sum = 0L;
    for (int value : values) {
        sum += value;
    }
    // Kết quả không được sử dụng: compiler có thể loại bỏ công việc.
}
~~~

Nếu kết quả có thể trả về tự nhiên, ưu tiên:

~~~java
@Benchmark
public long visibleCalculation() {
    long sum = 0L;
    for (int value : values) {
        sum += value;
    }
    return sum;
}
~~~

Với một giá trị cần tiêu thụ mà không thể hoặc không tiện trả trực tiếp, JMH có `org.openjdk.jmh.infra.Blackhole`:

~~~java
@Benchmark
public void consumeResult(org.openjdk.jmh.infra.Blackhole bh) {
    long sum = 0L;
    for (int value : values) {
        sum += value;
    }
    bh.consume(sum);
}
~~~

`Blackhole` giúp kết quả có đường sử dụng quan sát được, chống việc benchmark vô tình đo phép tính đã bị loại bỏ. Tuy nhiên, **đừng gọi Blackhole cho từng phần tử** khi phép tính thực tế chỉ tạo một kết quả tổng: như vậy đang thêm một thao tác vào từng vòng và có thể đo chi phí khác với công việc cần so sánh.

Tương tự, nếu phép tính luôn được truyền cùng hằng số hoặc precompute tại thời điểm compile, JIT có thể biến benchmark thành một công việc khác với dự định. Muốn đo chi phí runtime, phải giữ dữ liệu và đường chạy đủ thực tế.

## 7. Đọc kết quả JMH đúng cách

Khi đo bằng `Mode.AverageTime`, phần bảng kết quả thường có các cột như:

~~~text
Benchmark                            (size)  Mode  Cnt  Score   Error  Units
SumEvenBenchmark.loopFilterAndSum       128  avgt   ...   ...     ...  us/op
SumEvenBenchmark.streamFilterAndSum     128  avgt   ...   ...     ...  us/op
SumEvenBenchmark.loopFilterAndSum    100000  avgt   ...   ...     ...  us/op
SumEvenBenchmark.streamFilterAndSum  100000  avgt   ...   ...     ...  us/op
~~~

Dấu `...` biểu thị **kết quả được điền khi chạy**, không phải số đo đã thực hiện. Ý nghĩa:

- **Benchmark:** tên phương án; **(size):** tham số dữ liệu. Chỉ so sánh hai phương án tại **cùng một `size`**.
- **Mode = avgt:** average time, thời gian trung bình trên một lần gọi method benchmark; **càng nhỏ càng nhanh** trong cùng điều kiện.
- **Score:** ước lượng giá trị trung bình qua các phép đo; **Error:** biên sai số thống kê do JMH báo theo cấu hình.
- **Cnt:** số mẫu/iteration thống kê được báo trong kết quả (cách diễn giải phụ thuộc chế độ đo).
- **Units = us/op:** microsecond cho **một lần gọi method**, ở đây là xử lý **cả mảng**. `op` không tự động mang nghĩa “một bản ghi”.

Nếu cần so chi phí trên mỗi phần tử, có thể xem `Score / size` như một phép chuẩn hóa sơ bộ, nhưng cần giữ rõ overhead cố định của mỗi lời gọi và tránh suy diễn tuyến tính khi kích thước mảng thay đổi.

**Đọc chênh lệch với sai số và tính ổn định.** Một lần có `Score` nhỏ hơn chưa đủ kết luận: phải xem độ biến động qua iterations, forks, môi trường, và kích thước dữ liệu. Hai khoảng sai số chồng lấn cũng không tự động chứng minh hai phương án bằng nhau; nếu cần quyết định từ chênh lệch nhỏ, hãy tăng độ tin cậy của thí nghiệm hoặc thu thêm phép đo.

### Đo cấp phát với `-prof gc`

Profiler GC của JMH thường cung cấp các metric như `gc.alloc.rate.norm` (byte cấp phát ước lượng trên một benchmark operation) và hoạt động thu gom rác. Với phép tính trả về `long` và xử lý `int[]`, điều này giúp kiểm tra liệu việc tạo pipeline Stream có gây chi phí cấp phát khác vòng lặp hay được JIT tối ưu.

Cẩn thận với cách diễn giải:

- `B/op` là byte cấp phát theo *một lần gọi benchmark*, không phải byte trên một bản ghi nếu method xử lý cả mảng.
- “Không thấy cấp phát” tại một cấu hình không có nghĩa chương trình luôn không cấp phát; JIT có thể loại bỏ object trong một điều kiện cụ thể.
- Benchmark dành riêng cho allocation chỉ có ý nghĩa nếu mô hình dữ liệu và đường chạy tương đương thực tế.
- Thông số GC chịu ảnh hưởng collector, JVM flags, heap, tần suất cấp phát và các process cạnh tranh.

Ghi nhận ít nhất phiên bản JDK/JMH, model CPU, hệ điều hành, số thread, kích thước heap và cờ JVM liên quan khi lưu kết quả để đồng đội có thể kiểm tra lại.

## 8. Các bẫy khi đo phần xử lý dữ liệu bằng JVM

### 8.1. Đánh đồng “đã chạy qua Stream” với “đã thực hiện phép tính”

Stream là **lazy** cho đến khi gặp terminal operation. Code sau chỉ dựng pipeline:

~~~java
Arrays.stream(values).filter(v -> (v & 1) == 0);
~~~

Không có `sum()`, `count()`, `toArray()` hoặc terminal operation tương đương thì chưa thực sự duyệt dữ liệu theo phép lọc. So sánh đoạn này với vòng lặp duyệt toàn mảng là không công bằng.

### 8.2. Đổi luôn thuật toán hoặc kiểu dữ liệu

Ví dụ so `HashMap` có boxing, cấp phát với mảng nguyên thủy và kết luận “Stream chậm hơn vòng lặp” là đánh tráo đối tượng đo. Cần tách câu hỏi: chi phí **thuật toán**, chi phí **data structure**, chi phí **boxing**, chi phí **API biểu đạt**. Nếu mục tiêu nghiệp vụ là group/join/aggregate, cả hai phương án phải có cùng quy tắc key, duplicate, null, overflow và sắp xếp.

### 8.3. Trạng thái bị tích lũy qua các lần benchmark

Benchmark bị thay đổi trạng thái qua mỗi invocation:

~~~java
@Benchmark
public int mutatingBenchmark() {
    counter++; // Đầu vào lần sau khác lần trước.
    return counter;
}
~~~

Nếu đo một thao tác thực sự cập nhật state, phải xác định rõ đó là **steady-state workload** hay phép cập nhật độc lập cần reset. `@Setup(Level.Invocation)` có thể reset mỗi invocation, nhưng chính chi phí setup ở mức invocation và cách framework thực thi có thể ảnh hưởng độ chính xác với phép đo rất nhỏ; ưu tiên thiết kế trạng thái bất biến trong vòng đo hoặc cân nhắc batch/thiết kế benchmark chuyên biệt.

### 8.4. Dữ liệu quá thuận lợi

Một mảng toàn số chẵn có thể giúp dự đoán nhánh khác đáng kể mảng phân bố ngẫu nhiên. Mảng 128 phần tử có thể nằm trong cache, còn mảng lớn cần truy cập nhiều bộ nhớ hơn. Khi pipeline thực tế nhận đầu vào có phân bố lệch, null, chuỗi dài hay bản ghi với key trùng, phải đo thêm các phân bố tương ứng.

### 8.5. Microbenchmark tự tạo nhiều thread

`parallelStream()` hoặc `@Threads` thay đổi mức song song, tiêu thụ CPU và tác động contention; đây là một thí nghiệm khác so với loop/stream tuần tự. Chỉ so sánh khi đã định nghĩa rõ tổng CPU, số luồng, throughput, độ trễ và bối cảnh cạnh tranh tài nguyên trong ứng dụng thực.

### 8.6. Benchmark trên máy đang chạy tác vụ nặng

Cập nhật hệ thống, IDE index, container và những benchmark khác có thể làm nhiễu. Nên chạy trên môi trường ít tải, giữ điều kiện càng đồng nhất càng tốt và ghi nhận thông số. Với kết luận cần độ tin cậy cao, chạy thêm trên môi trường gần sản xuất.

## 9. Từ số đo JMH đến quyết định cải tiến pipeline

Một quy trình thực dụng gồm các bước:

1. **Xác định bottleneck từ quan sát thực tế.** Dựa vào profile CPU, allocation, GC, throughput, latency hoặc số liệu job; không tối ưu tùy hứng một method hiếm khi được gọi.
2. **Định nghĩa phép tính và oracle.** Cùng đầu vào phải cho cùng đầu ra nghiệp vụ; chuẩn hóa dữ liệu và dùng kiểm thử tính đúng riêng với benchmark.
3. **Thiết kế JMH có tham số.** Bao phủ kích thước, tỷ lệ lọc, phân bố key và kiểu dữ liệu có ý nghĩa; giữ điều kiện so sánh giống nhau.
4. **Đo và lưu kết quả có ngữ cảnh.** Xem thời gian, sai số, fork, cấp phát, JDK, heap và hardware; lặp lại nếu kết luận phụ thuộc chênh lệch nhỏ.
5. **Đánh giá chi phí thay đổi.** Một đoạn code nhanh hơn vài nanosecond nhưng khó bảo trì, làm sai ngữ nghĩa hoặc tăng allocation ở data size khác chưa chắc đáng thay.
6. **Kiểm chứng trên pipeline hoàn chỉnh.** Chạy benchmark batch/streaming thực tế, theo dõi records/s, p95/p99 latency, memory, GC, backpressure, correctness khi retry/replay và ảnh hưởng lên nguồn/đích.

Ví dụ, nếu JMH cho thấy phần **filter + sum** cải thiện ở mảng nhỏ, cần đo trên dữ liệu ứng dụng xem nó có chiếm bao nhiêu phần trăm CPU. Nếu CPU của phép đó chỉ chiếm 2% thời gian pipeline, ngay cả làm phép đó nhanh gấp đôi thì lợi ích toàn hệ thống cũng có giới hạn. Với giả thiết phần thời gian còn lại giữ nguyên, công thức Amdahl cho mức tăng tốc toàn pipeline là:

\[
S = \frac{1}{(1-f) + \frac{f}{s}}
\]

Trong đó `f` là tỷ trọng thời gian của phần được tối ưu trước thay đổi, `s` là mức tăng tốc của phần đó. Ví dụ `f = 0{,}02` và `s = 2` cho:

\[
S = \frac{1}{0.98 + 0.01} \approx 1.0101
\]

Tức toàn pipeline có thể chỉ nhanh hơn khoảng 1%. Phép tính này là **ước lượng trong giả thiết lý tưởng**, không phải bảo đảm tăng tốc; hệ thống có thể đổi bottleneck, kích thước batch, lịch chạy hay lượng GC khi đưa thay đổi vào thật.

## 10. Bài tập thực hành và tiêu chí hoàn thành

**Bài tập 1 – benchmark có thể tái lập.** Tạo project JMH, chạy hai benchmark `loopFilterAndSum` và `streamFilterAndSum` với `size=128` và `size=100000`. Lưu kết quả JSON và ghi chú JDK, CPU, mode, score, error và dữ liệu GC. Đối chiếu kết quả của hai phương án tại cùng kích thước.

**Bài tập 2 – kiểm tra tính đúng.** Tạo một test Java độc lập xác nhận hai cách lọc/tổng hợp trả cùng kết quả trên mảng rỗng, một phần tử, nhiều phần tử, số âm và dữ liệu cận giới hạn `int`. Dùng `long` thống nhất. Nếu muốn coi số âm hợp lệ, bảo đảm dữ liệu benchmark cũng đại diện cho yêu cầu đó.

**Bài tập 3 – phát hiện benchmark sai.** Viết một benchmark không tiêu thụ kết quả, một benchmark chỉ dựng stream mà không có terminal operation, và một benchmark tạo mảng mới trong mỗi lần gọi. Giải thích vì sao từng benchmark đo khác mục tiêu ban đầu; sửa lại trước khi so sánh.

**Bài tập 4 – liên hệ pipeline.** Chọn một phần tính toán thật của pipeline chuẩn hóa/lọc/join/aggregate, đo với JMH rồi chạy thử trên bộ dữ liệu batch hoặc streaming đại diện. Viết nhận xét: microbenchmark có dự báo được thay đổi throughput và GC end-to-end không? Nếu không, nguyên nhân chính có thể là gì?

**Tiêu chí đạt:** Người học tạo được benchmark JMH có warmup, fork, state và kết quả được sử dụng; hai phương án có cùng ngữ nghĩa; giải thích đúng đơn vị `us/op` và tác động của size; trình bày kết luận có sai số, cấu hình và phạm vi áp dụng; kiểm chứng được hiệu quả trên pipeline thật trước khi quyết định thay đổi code.
