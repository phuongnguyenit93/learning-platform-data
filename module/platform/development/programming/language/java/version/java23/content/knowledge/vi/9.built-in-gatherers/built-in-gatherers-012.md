# Đo bộ nhớ và hiệu năng trên dữ liệu thực tế

Khi đưa Gatherer vào một Stream pipeline, cần đo hai nhóm chi phí: **thời gian xử lý** và **bộ nhớ mà pipeline cấp phát hoặc giữ lại**. Một phép biến đổi có thể chạy nhanh hơn nhưng tạo nhiều object tạm hơn; ngược lại, giảm cấp phát có thể làm tăng thời gian CPU. Vì vậy, cần đo trên cùng một workload và đọc các chỉ số theo đúng ý nghĩa của chúng.

Class `Gatherers`, interface `Gatherer` và `Stream.gather(...)` là API ổn định từ **JDK 24** theo JEP 485. Bài này sử dụng JDK 24 trở lên và tài liệu Java SE 26. Gatherers ở JDK 23 từng là preview; không dùng các cờ preview cũ khi đo trên JDK hiện đại.

## 1. Xác định chính xác điều cần đo

Trước khi viết benchmark, hãy mô tả workload bằng những câu hỏi có thể kiểm tra:

- Nguồn có bao nhiêu phần tử: vài trăm, vài nghìn, hàng triệu hay luồng dài liên tục?
- Phần tử là primitive, object nhỏ hay object chứa nhiều field và reference?
- Dữ liệu có phân bố như thế nào: đều, lệch mạnh, có giá trị trùng, có phần tử thiếu hoặc kích thước không đồng nhất?
- Pipeline dùng Gatherer nào: `windowFixed`, `windowSliding`, `fold`, `scan` hay `mapConcurrent`?
- Kết quả được xử lý ngay ở downstream hay thu thập vào `List`?
- Ứng dụng chạy tuần tự, nhiều request đồng thời hay có nhiều tác vụ I/O đang chờ?
- Mục tiêu là giảm thời gian cho một lần xử lý, tăng số request mỗi giây, giảm cấp phát hay giảm heap giữ lại?

Cần tách biệt ba loại workload:

| Loại workload | Phạm vi được đo | Ví dụ |
|---|---|---|
| Microbenchmark | Chi phí CPU và cấp phát của đoạn biến đổi nhỏ | Vòng lặp chia lô so với `windowFixed` |
| Benchmark pipeline | Toàn bộ chuỗi Stream, gồm bước trước và sau Gatherer | `filter → gather(windowSliding) → map → sum` |
| End-to-end/load test | Hành vi trong ứng dụng với request, I/O, concurrency và dữ liệu thật | Một batch job hoặc API xử lý giao dịch |

Một microbenchmark giúp tìm khác biệt nhỏ giữa các cách triển khai. Nó không thay thế load test khi bottleneck nằm ở database, mạng, lock, giới hạn dịch vụ ngoài hoặc áp lực từ nhiều request cùng lúc.

## 2. Thiết kế phép so sánh công bằng

Khi so sánh Gatherer với vòng lặp hoặc pipeline hiện có, hai nhánh phải thực hiện cùng một công việc và tạo ra kết quả tương đương.

Ví dụ, nếu cần chia giao dịch thành các lô rồi tính tổng từng lô, hãy so sánh:

- Vòng lặp chia dữ liệu thành từng đoạn và cộng các phần tử trong đoạn.
- `windowFixed(size)`, sau đó cộng các phần tử trong từng cửa sổ.

Nếu một nhánh thu thập tất cả cửa sổ bằng `toList()` còn nhánh kia xử lý từng lô ngay lập tức, benchmark đang đo cả khác biệt về lưu trữ kết quả. Điều đó có thể phù hợp nếu đúng với ứng dụng, nhưng phải ghi rõ trong mục tiêu đo.

Các nguyên tắc quan trọng:

1. Dùng cùng một bộ dữ liệu, cùng thứ tự phần tử, cùng kích thước cửa sổ và cùng logic đầu ra.
2. Tạo hoặc nạp dữ liệu trong bước chuẩn bị của benchmark nếu muốn đo riêng phép biến đổi. Nếu ứng dụng thực tế phải đọc file hoặc parse JSON, tạo thêm một benchmark end-to-end để đo phần đó.
3. Không để JVM loại bỏ phép tính vì kết quả không được sử dụng. Trả kết quả từ phương thức benchmark hoặc đưa kết quả vào `Blackhole` của JMH.
4. Thực hiện warm-up để JIT biên dịch code trước giai đoạn đo.
5. Dùng nhiều measurement iterations và nhiều fork để giảm ảnh hưởng của trạng thái JVM, biên dịch JIT và lần chạy trước.
6. Giữ ổn định JDK, JVM arguments, heap, garbage collector, hệ điều hành và phần cứng giữa các lần so sánh.

Không nên tự viết vòng lặp `System.nanoTime()` để đo một đoạn code rất ngắn. Độ nhiễu của timer, JIT, dead-code elimination và cách chia vòng lặp có thể làm kết quả sai lệch. JMH được thiết kế để xử lý những vấn đề này.

## 3. Dùng JMH để đo thời gian và cấp phát

**Java Microbenchmark Harness (JMH)** là công cụ benchmark dành cho JVM. Dự án OpenJDK khuyến nghị tạo benchmark project độc lập bằng Maven archetype, build thành JAR chạy được và thực thi từ command line. Chạy benchmark trực tiếp trong IDE thường làm môi trường khó kiểm soát hơn.

### Ví dụ: vòng lặp so với windowFixed và scan

Ví dụ sau tạo một bộ dữ liệu xác định trong `@Setup`, ngoài vùng đo. Hai cặp benchmark thực hiện cùng phép tính:

- `loopBatchSum` và `gatherWindowFixedBatchSum`: chia dữ liệu thành lô và tính tổng.
- `loopPrefixTotal` và `gatherScanPrefixTotal`: tính tổng của tất cả các tổng lũy kế.

~~~java
package benchmark;

import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.stream.Gatherers;
import java.util.stream.IntStream;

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
@OutputTimeUnit(TimeUnit.MILLISECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
public class GathererBenchmark {

    @Param({"1000", "100000"})
    public int elementCount;

    @Param({"32", "128"})
    public int windowSize;

    private List<Integer> values;

    @Setup(Level.Trial)
    public void setup() {
        values = IntStream.range(0, elementCount)
                .boxed()
                .toList();
    }

    @Benchmark
    public long loopBatchSum() {
        long total = 0;

        for (int from = 0; from < values.size(); from += windowSize) {
            int end = Math.min(from + windowSize, values.size());
            long batchSum = 0;

            for (int i = from; i < end; i++) {
                batchSum += values.get(i);
            }

            total += batchSum;
        }

        return total;
    }

    @Benchmark
    public long gatherWindowFixedBatchSum() {
        return values.stream()
                .gather(Gatherers.windowFixed(windowSize))
                .mapToLong(batch -> batch.stream()
                        .mapToLong(Integer::longValue)
                        .sum())
                .sum();
    }

    @Benchmark
    public long loopPrefixTotal() {
        long running = 0;
        long total = 0;

        for (int value : values) {
            running += value;
            total += running;
        }

        return total;
    }

    @Benchmark
    public long gatherScanPrefixTotal() {
        return values.stream()
                .gather(Gatherers.scan(
                        () -> 0L,
                        (running, value) -> running + value
                ))
                .mapToLong(Long::longValue)
                .sum();
    }
}
~~~

`@Param` cho phép chạy cùng benchmark với nhiều kích thước nguồn và cửa sổ. `@Setup(Level.Trial)` chuẩn bị dữ liệu một lần cho mỗi trial, nên thời gian tạo danh sách không nằm trong vùng đo của các phương thức benchmark. Các phương thức trả về kết quả để JMH quan sát phép tính.

Dữ liệu số nguyên tăng dần ở đây chỉ tạo một baseline có thể lặp lại. Khi áp dụng vào ứng dụng, hãy thay dữ liệu này bằng record hoặc object gần với dữ liệu thật, giữ nguyên phân bố và kích thước giữa các nhánh. Có thể bổ sung các trường hợp dữ liệu lệch, nhiều giá trị trùng, payload lớn hoặc nguồn có kích thước thay đổi.

### Build và chạy benchmark

Tạo benchmark project theo hướng dẫn JMH, thêm class benchmark và dependency của ứng dụng cần đo. Sau khi build thành executable JAR, chạy:

~~~shell
mvn clean verify
java -jar target/benchmarks.jar GathererBenchmark
~~~

Để đo thêm chi phí cấp phát và hoạt động GC:

~~~shell
java -jar target/benchmarks.jar GathererBenchmark -prof gc
~~~

Có thể lưu kết quả để so sánh giữa các lần chạy:

~~~shell
java -jar target/benchmarks.jar GathererBenchmark -prof gc -rf json -rff gatherer-results.json
~~~

Các giá trị warm-up, measurement và fork trong ví dụ là điểm bắt đầu, không phải cấu hình tối ưu cho mọi workload. Nếu một phép biến đổi có thời gian xử lý dài hoặc dao động lớn, cần điều chỉnh thời lượng iteration và số fork để kết quả ổn định.

## 4. Đọc các chỉ số JMH

Chọn benchmark mode theo câu hỏi:

| Mode | Chỉ số chính | Dùng khi |
|---|---|---|
| `AverageTime` | Thời gian trung bình cho một operation | So sánh thời gian xử lý một batch hoặc một pipeline |
| `Throughput` | Số operation trong một đơn vị thời gian | Đo khả năng xử lý nhiều batch/request |
| `SampleTime` | Phân bố thời gian mẫu của operation | Quan sát độ dao động và các percentile trong benchmark |

Khi dùng `-prof gc`, các chỉ số thường cần quan sát gồm:

| Chỉ số | Ý nghĩa | Cách đọc |
|---|---|---|
| `gc.alloc.rate.norm` | Lượng cấp phát chuẩn hóa cho mỗi operation, thường tính bằng B/op | Hữu ích để so sánh lượng object/byte tạo ra cho cùng một công việc |
| `gc.alloc.rate` | Tốc độ cấp phát theo thời gian, thường tính bằng MB/s | Phản ánh tổng áp lực cấp phát; có thể tăng khi throughput tăng |
| `gc.count` | Số lần GC trong thời gian đo | Xem cùng lượng công việc và thời lượng chạy |
| `gc.time` | Tổng thời gian GC trong thời gian đo | Giúp nhận diện thời gian dành cho thu gom rác |

Ví dụ, nếu `gc.alloc.rate.norm` của Gatherer thấp hơn nhưng `gc.alloc.rate` cao hơn, có thể throughput của nó cũng cao hơn. Vì vậy, không đọc tốc độ cấp phát theo giây tách rời khỏi số operation hoàn thành.

`gc.alloc.rate.norm` đo lượng cấp phát, **không đo lượng heap còn sống sau GC**. Một pipeline có thể tạo nhiều object tạm nhưng giải phóng nhanh; một pipeline khác có thể cấp phát ít hơn nhưng giữ lại một collection lớn trong thời gian dài. Hai tình huống này cần cách đo khác nhau.

## 5. Quan sát cấp phát và GC bằng JFR

**Java Flight Recorder (JFR)** được tích hợp trong JDK để thu thập sự kiện JVM và ứng dụng theo thời gian. Có thể dùng JDK Mission Control (JMC) để phân tích recording, xem các vùng CPU, allocation, garbage collection, thread, lock và I/O.

Khi ứng dụng đang chạy, dùng `jcmd` để bắt đầu recording có cấu hình profiling trong một khoảng thời gian giới hạn:

~~~shell
jcmd <pid> JFR.start name=GathererProfile settings=profile duration=60s filename=gatherer-profile.jfr
~~~

Thay `<pid>` bằng process ID của JVM cần quan sát. Sau khi recording hoàn tất, mở file `gatherer-profile.jfr` trong JMC.

Trong JMC, tập trung vào:

- **Allocation:** class nào được cấp phát nhiều, stack trace nào tạo ra chúng và thread nào tạo chúng.
- **Garbage Collections:** tần suất GC, thời gian pause, loại collection và mức thay đổi heap.
- **CPU Usage / Method Profiling:** phương thức nào chiếm nhiều CPU; xác nhận chi phí nằm trong Gatherer hay trong downstream.
- **Threads và Locks:** thread có bị block hoặc chờ lock trong mapper, callback hay bước xử lý tiếp theo không?
- **I/O:** thời gian chờ file, socket hoặc dịch vụ ngoài có lấn át chi phí của Gatherer không?

JFR có thể dùng các sự kiện allocation dạng sample để ước lượng áp lực cấp phát. Đọc chúng như dữ liệu profiling có trọng số, không coi mỗi sample là một phép đếm chính xác từng object được tạo.

Cấu hình `default` phù hợp cho recording liên tục với lượng sự kiện và overhead thấp. Cấu hình `profile` thu thập nhiều dữ liệu hơn và phù hợp cho khoảng profiling ngắn khi cần tìm bottleneck. Khi cần so sánh hai phiên bản, hãy dùng cùng cấu hình recording và thời lượng quan sát.

## 6. Theo dõi GC bằng Unified Logging

Khi cần biết thời điểm và thời lượng các lần GC trong một lần chạy ứng dụng, có thể bật Unified JVM Logging:

~~~shell
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar application.jar
~~~

File `gc.log` chứa các sự kiện GC cùng timestamp và thông tin liên quan. Khi so sánh hai cách xử lý, hãy dùng cùng heap size, collector, JVM flags và workload.

Đọc log để tìm:

- Tần suất các lần young/old/full collection.
- Thời gian pause và các giai đoạn GC kéo dài.
- Heap trước và sau collection.
- Dấu hiệu heap tăng liên tục hoặc thường xuyên cần collection lớn.

Unified Logging với `-Xlog:gc*` là cơ chế hiện hành. Các cờ GC logging cũ như `-XX:+PrintGCDetails` và `-XX:+PrintGC` không nên dùng trong hướng dẫn mới.

GC log cho biết áp lực và thời gian thu gom. Nó không tự chỉ ra object nào đang giữ tham chiếu khiến heap không giảm; cần JFR hoặc heap dump để điều tra sâu hơn.

## 7. Phân biệt allocation với retained heap

Hai khái niệm này trả lời hai câu hỏi khác nhau:

- **Allocation:** ứng dụng tạo bao nhiêu object và bao nhiêu byte trong một khoảng thời gian hoặc trên mỗi operation?
- **Retained heap:** sau khi các object không còn được tham chiếu có thể thu gom, những object nào vẫn được giữ lại và vì sao?

JMH `-prof gc` phù hợp để so sánh allocation giữa các implementation. JFR giúp tìm stack trace cấp phát và xu hướng heap. Khi cần tìm object còn sống hoặc nghi ngờ rò rỉ tham chiếu, có thể tạo heap dump và phân tích object graph trong công cụ hỗ trợ HPROF.

Ví dụ tạo heap dump từ JVM đang chạy:

~~~shell
jcmd <pid> GC.heap_dump filename=gatherer-heap.hprof
~~~

Lệnh này có impact cao và mặc định yêu cầu full GC trước khi dump. Nên thực hiện trong môi trường staging hoặc cửa sổ bảo trì có kiểm soát, đặc biệt khi heap lớn. Khi phân tích, xem dominator tree, retained size và đường tham chiếu tới GC roots để xác định collection hoặc object nào giữ dữ liệu lâu hơn dự kiến.

Không nên dùng heap dump như bước đo thời gian thường xuyên. Nó là công cụ điều tra trạng thái bộ nhớ tại một thời điểm, có thể gây pause đáng kể.

## 8. Những điểm riêng cần đo với từng Gatherer

### windowFixed

`windowFixed(size)` tạo các nhóm theo encounter order; cửa sổ cuối có thể nhỏ hơn kích thước yêu cầu. Mỗi cửa sổ được trả về là một danh sách không thể sửa đổi.

API ghi rõ các cửa sổ có thể được cấp phát liên tiếp và sớm để tối ưu hiệu năng. Do đó, cửa sổ quá lớn có thể làm tăng bộ nhớ sử dụng ngay trong thời gian đánh giá. Đo nhiều giá trị `size` và cả nguồn ngắn hơn kích thước cửa sổ.

Nếu downstream xử lý ngay từng batch, đo pipeline kết thúc ở bước xử lý batch. Nếu ứng dụng lưu tất cả cửa sổ vào `toList()`, hãy đo riêng cả lượng output được giữ lại.

### windowSliding

`windowSliding(size)` tạo các cửa sổ chồng lấp; mỗi cửa sổ mới bỏ phần tử cũ nhất và thêm phần tử tiếp theo. Với nguồn ngắn hơn kích thước cửa sổ, chỉ có một cửa sổ chứa toàn bộ phần tử. Danh sách cửa sổ cũng không thể sửa đổi.

Số cửa sổ phát ra có thể tăng gần theo số phần tử đầu vào khi kích thước cửa sổ nhỏ so với nguồn. Nếu downstream thu thập mọi cửa sổ, tổng số tham chiếu trong kết quả có thể lớn hơn đáng kể so với kích thước của một cửa sổ đang hoạt động. Không giả định các danh sách dùng chung backing storage hoặc có một kiểu triển khai cụ thể.

Khi benchmark, đo các kích thước cửa sổ đại diện và kiểm tra cả trường hợp xử lý ngay từng cửa sổ lẫn trường hợp thu thập toàn bộ kết quả.

### fold

`fold(initial, folder)` tích lũy theo thứ tự và phát tối đa một kết quả khi xử lý hoàn tất bình thường. Supplier tạo trạng thái ban đầu mới cho mỗi lần đánh giá. Với nguồn rỗng, giá trị ban đầu là kết quả của fold.

Nếu dùng accumulator mutable như `StringBuilder`, chỉ dùng object đó trong phạm vi lần xử lý hiện tại. Đo cả kích thước kết quả và chi phí của hàm folder. Với phép ghép chuỗi lớn, so sánh accumulator mutable với cách tạo chuỗi bất biến để thấy chi phí cấp phát.

`fold` dành cho phép tích lũy có thứ tự hoặc trường hợp không thể cung cấp combiner. Không coi nó như một parallel reduction tương đương với `Stream.reduce`.

### scan

`scan(initial, scanner)` phát ra giá trị tích lũy sau mỗi phần tử đầu vào; giá trị ban đầu chỉ làm seed và không tự phát ra như một kết quả riêng. Với nguồn rỗng, không có prefix nào được phát.

Nếu downstream thu thập tất cả prefix vào `toList()`, kết quả tăng theo số phần tử. Khi accumulator là object lớn hoặc mỗi bước tạo một cấu trúc mới, allocation có thể tăng đáng kể. Đo trường hợp chỉ tiêu thụ kết quả tuần tự và trường hợp giữ toàn bộ prefix nếu ứng dụng thực tế có cả hai cách.

### mapConcurrent

`mapConcurrent(maxConcurrency, mapper)` chạy mapper đồng thời bằng virtual threads với giới hạn concurrency đã đặt và giữ encounter order ở đầu ra.

Khi đo, hãy tách hai kịch bản:

- **CPU-bound mapper:** đo phép tính CPU thực tế; concurrency cao không nhất thiết tăng throughput nếu CPU đã bận.
- **I/O-bound mapper:** dùng dịch vụ thử nghiệm hoặc bản ghi tải đại diện với latency, lỗi và giới hạn kết nối gần môi trường thật. Đo end-to-end, bao gồm thời gian chờ, số request hoàn tất, timeout và mức tải dịch vụ đích.

Không dùng một `Thread.sleep` cố định làm đại diện cho mọi dịch vụ thật. Nếu cần mô phỏng, ghi rõ đây là workload tổng hợp và kiểm tra nhiều mức latency, độ lệch và tỷ lệ lỗi. Tăng `maxConcurrency` có thể tăng số yêu cầu đang bay, áp lực bộ nhớ, kết nối và tải lên dịch vụ downstream.

## 9. Một quy trình đo trên dữ liệu thực tế

Có thể thực hiện theo trình tự sau để kết quả dễ tái lập:

1. **Chọn dữ liệu đại diện:** lấy mẫu đã ẩn thông tin nhạy cảm hoặc tạo dữ liệu tổng hợp có cùng phân bố, kích thước và tỷ lệ trường hợp biên. Ghi lại số phần tử, kích thước payload và đặc điểm phân bố.
2. **Chốt hành vi:** xác nhận các implementation tạo cùng kết quả, cùng encounter order và cùng cách xử lý nguồn rỗng, cửa sổ cuối hoặc lỗi mapper.
3. **Đo microbenchmark:** dùng JMH để so sánh implementation của đúng bước cần tối ưu. Giữ dữ liệu ngoài timed region nếu không đo bước nạp dữ liệu.
4. **Đo allocation:** chạy thêm `-prof gc`; ghi lại B/op, allocation rate, GC count và GC time.
5. **Đo pipeline hoàn chỉnh:** thêm các bước upstream/downstream mà ứng dụng thực sự sử dụng, bao gồm cách tiêu thụ hoặc lưu kết quả.
6. **Profile bằng JFR:** chạy workload đại diện đủ lâu để quan sát CPU, allocation, GC, thread, lock và I/O.
7. **Load test:** chạy nhiều request hoặc batch đồng thời trong môi trường gần triển khai để kiểm tra throughput, latency distribution, timeout, queueing và áp lực lên dịch vụ phụ thuộc.
8. **Lặp lại và lưu môi trường:** ghi JDK build, JVM flags, heap, collector, CPU, OS, dataset, kích thước cửa sổ, concurrency và cấu hình profiler.

Một bảng ghi nhận kết quả nên giữ cả cấu hình lẫn số đo:

| Trường | Giá trị cần ghi |
|---|---|
| Implementation | Loop / Stream / Gatherer |
| JDK và JVM flags | Phiên bản build, heap, GC, các cờ liên quan |
| Dataset | Số phần tử, phân bố, kích thước payload |
| Gatherer | Loại và tham số như window size hoặc maxConcurrency |
| Benchmark mode | AverageTime, Throughput hoặc SampleTime |
| Thời gian | Score và error/confidence interval từ JMH |
| Allocation | B/op, MB/s |
| GC | Count, time, pause |
| End-to-end | Throughput, latency distribution, error/timeout rate |
| Ghi chú | Môi trường, profiler, điều kiện bất thường |

Không điền số đo giả định vào báo cáo. Chỉ kết luận implementation nhanh hơn hoặc tiết kiệm bộ nhớ hơn sau khi kết quả được lặp lại trong cùng điều kiện và khác biệt đủ lớn so với độ dao động của phép đo.

## 10. Những sai lầm thường làm kết quả sai lệch

- **Đo một lần rồi kết luận:** kết quả JVM chịu ảnh hưởng của JIT, GC, CPU frequency và tác vụ nền. Dùng warm-up, forks và nhiều iterations.
- **Chuẩn bị dữ liệu trong benchmark không chủ ý:** tạo dữ liệu ở trong vùng đo có thể khiến benchmark chủ yếu đo việc sinh dữ liệu. Dùng `@Setup` nếu mục tiêu là đo phép biến đổi.
- **Không quan sát kết quả:** JIT có thể loại bỏ phép tính không tạo side effect có thể quan sát. Trả kết quả hoặc dùng `Blackhole`.
- **So sánh khác semantics:** một nhánh tạo tất cả cửa sổ, nhánh kia chỉ tính tổng; một nhánh giữ output, nhánh kia bỏ output. Hãy làm cho công việc tương đương.
- **Chỉ nhìn thời gian:** pipeline nhanh hơn có thể tạo nhiều object hơn và làm tăng GC. Đọc đồng thời thời gian, allocation và GC.
- **Nhầm allocation với heap giữ lại:** B/op không phải retained heap. Dùng heap dump khi cần tìm object sống lâu.
- **Nhầm throughput của mapper với throughput ứng dụng:** `mapConcurrent` có thể đẩy tải sang dịch vụ phụ thuộc. Cần đo toàn bộ đường đi và tỷ lệ lỗi.
- **Dùng dữ liệu quá nhỏ hoặc quá sạch:** dataset vài chục phần tử không đại diện cho batch lớn, payload thật hoặc dữ liệu lệch.
- **Bật profiler quá nặng khi so thời gian:** profiler có overhead. Đo baseline không profiler, rồi profile riêng để tìm nguyên nhân.
- **Chạy trong IDE hoặc máy đang tải không kiểm soát:** môi trường nhiễu làm kết quả khó lặp lại. Ưu tiên JMH executable JAR và máy đo ổn định.

## 11. Checklist trước khi kết luận

- [ ] Đang dùng API Gatherer ổn định từ JDK 24 trở lên, không bật preview.
- [ ] Đã mô tả kích thước, phân bố và hình dạng dữ liệu.
- [ ] Các implementation xử lý cùng một công việc và tạo kết quả tương đương.
- [ ] Dữ liệu được chuẩn bị ngoài timed region nếu không đo bước nạp dữ liệu.
- [ ] JMH có warm-up, measurement iterations và nhiều fork phù hợp.
- [ ] Kết quả benchmark được quan sát để tránh dead-code elimination.
- [ ] Đã ghi cả thời gian, allocation và chỉ số GC.
- [ ] Đã phân biệt allocation rate với retained heap.
- [ ] Đã kiểm tra JFR khi cần tìm CPU/allocation/GC/thread bottleneck.
- [ ] Đã kiểm tra load test khi mapper gọi dịch vụ ngoài hoặc workload chạy đồng thời.
- [ ] Đã lưu JDK, JVM flags, heap, GC, phần cứng và dataset cùng kết quả.

## Tài liệu tham khảo

- [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485)
- [Gatherers — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/stream/Gatherers.html)
- [Java Microbenchmark Harness (JMH) — OpenJDK](https://openjdk.org/projects/code-tools/jmh/)
- [JMH Repository and Usage Guide](https://github.com/openjdk/jmh)
- [JMH Sample 35 — Profilers](https://github.com/openjdk/jmh/blob/master/jmh-samples/src/main/java/org/openjdk/jmh/samples/JMHSample_35_Profilers.java)
- [Diagnostic Tools — Java SE 26](https://docs.oracle.com/en/java/javase/26/troubleshoot/diagnostic-tools.html)
- [The jcmd Command — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/jcmd.html)
- [The java Command and Unified Logging — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html)
- [Troubleshoot Memory Leaks — Java SE 26](https://docs.oracle.com/en/java/javase/26/troubleshoot/troubleshooting-memory-leaks.html)

