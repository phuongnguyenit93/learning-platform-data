# Tránh loại bỏ mã không dùng và tính toán hằng trong phép đo

Một vòng lặp trông như đang tính hàng triệu lần có thể được đo với thời gian gần bằng không. Điều đó không nhất thiết chứng minh thuật toán rất nhanh: **trình biên dịch có thể loại bỏ những phép tính không tạo kết quả quan sát được hoặc tính sẵn biểu thức chỉ phụ thuộc vào hằng số**. Nếu dùng kết quả này để quyết định chuyển một ứng dụng từ AoS sang SoA, chia ECS theo chunk hay áp dụng SIMD, ta có thể đang chọn kiến trúc dựa trên **công việc đã biến mất khỏi mã máy**.

Bài thuộc chương **Đo hiệu năng** của module **DATA_ORIENTED_PROGRAMMING**. Trong module, tư duy dữ liệu đặt hợp đồng lên trước, giảm trạng thái biến đổi không kiểm soát và tách xử lý khỏi mô hình dữ liệu; các kỹ thuật bố trí bộ nhớ, locality, ECS, batching và SIMD được đánh giá bằng những thí nghiệm có ý nghĩa. Trọng tâm ở đây là **dead-code elimination (DCE)**, **constant folding**, những tối ưu liên quan của compiler/JIT và cách thiết kế phép đo đại diện cho workload thật.

Điểm khởi đầu: **tối ưu của compiler không phải lỗi cần vô hiệu hóa**. Nếu công việc thật sự không cần làm, xóa nó là đúng. Benchmark sai khi chúng ta muốn đo một việc cần làm nhưng lại đưa cho compiler chương trình mà kết quả của việc đó **không có ý nghĩa đối với hành vi quan sát**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **dead-code elimination**, **constant folding**, **constant propagation**, **loop-invariant code motion** và cách chúng ảnh hưởng benchmark.
2. Phân biệt **mã có thể tối ưu hợp lệ** với **phép đo đã vô tình thay đổi workload**.
3. Xác định **đầu ra quan sát được** của phép tính và cách consume nó ở phạm vi phù hợp.
4. Hiểu vì sao `@Benchmark` trả giá trị, `Blackhole.consume`, `@State`, `@Param`, warm-up và fork có ích trong JMH.
5. Thiết kế benchmark Node.js với đầu vào tạo tại runtime, đối chiếu kết quả, nhiều mẫu thời gian và sink được đọc.
6. Sử dụng khái niệm `benchmark::DoNotOptimize` và `benchmark::ClobberMemory` đúng mức trong C++.
7. Phân biệt **kernel-only benchmark** với **end-to-end benchmark** có chuyển layout, cấp phát, I/O hoặc GC.
8. Kiểm tra các tối ưu AoS/SoA/ECS/batch/SIMD bằng **tính đúng theo ID**, không chỉ checksum tổng.
9. Chọn input, cỡ working set và phân bố nhánh mang tính đại diện.
10. Phân tích nhiều mẫu kết quả, chuẩn bị cách tái lập và biết khi nào cần profiler hoặc mã máy.

## 2. Benchmark là thí nghiệm về một hợp đồng công việc

Một benchmark hữu ích có cấu trúc:

~~~mermaid
flowchart TD
    A["Định nghĩa công việc và đơn vị đo"] --> B["Tạo input có miền và phân bố rõ"]
    B --> C["Xác minh tính đúng"]
    C --> D["Warm-up / chuẩn bị runtime"]
    D --> E["Chạy workload và thu thời gian"]
    E --> F["Kết quả được consume/quan sát"]
    F --> G["Nhiều mẫu, thống kê và diễn giải"]
    G --> H["Đối chiếu với end-to-end"]
~~~

**Định nghĩa một operation** là điều cần làm trước khi đọc đồng hồ. Nó có thể là một lần tính giá trị, một lần quét 65.536 phần tử, một batch 4.096 entity hoặc một request từ lúc nhận đến lúc commit. Nếu hai phiên bản có số operation khác nhau, so trực tiếp thời gian trên một lời gọi sẽ vô nghĩa.

| Thành phần | Câu hỏi |
| --- | --- |
| Input | Dữ liệu có khác nhau theo từng phần tử/ca? Có giống sản phẩm? |
| Công việc | Cần đọc, tính, ghi, kiểm tra và trả lại những gì? |
| Observation | Kết quả có đi tới ranh giới mà compiler/runtime phải bảo toàn? |
| Timing scope | Setup, chuyển đổi, cấp phát, mã hóa hoặc I/O nằm ở trong hay ngoài vùng đo? |
| State | Mỗi lần đo có dùng cùng snapshot hay trạng thái bị tiến hóa? |
| Statistics | Có bao nhiêu sample, fork/process, độ dao động? |
| Correctness | Có oracle kiểm tra đầy đủ từng ID/trường, không chỉ tổng? |

Trong DOP, sự khác biệt **đúng dữ liệu và đúng kết quả** đặc biệt quan trọng: một kernel chỉ tính tổng có thể nhanh hơn kernel cập nhật toàn bộ state, nhưng không phải vì layout tốt hơn — **hai phép tính không cùng công việc**.

## 3. Dead-code elimination: công việc không có người sử dụng

**Dead-code elimination** là phép tối ưu loại những tính toán mà kết quả và side effect của chúng không thể ảnh hưởng tới hành vi quan sát được theo mô hình ngôn ngữ.

~~~cpp
// C++: phản ví dụ, không phải benchmark hợp lệ.
int transform(int x) {
    return x * x + 17;
}

void broken() {
    for (int i = 0; i < 1'000'000; ++i) {
        transform(7); // Bỏ giá trị trả về.
    }
}
~~~

Với tối ưu hóa phù hợp, compiler có thể inline `transform`, phát hiện giá trị không dùng, xóa phép nhân và thậm chí bỏ cả vòng lặp. **Không được suy từ một triệu lượt trong source code ra một triệu lượt tính trong binary**.

Tình huống Java tương tự:

~~~java
static long transform(long x) {
    return x * x + 17;
}

static void broken() {
    for (int i = 0; i < 1_000_000; i++) {
        transform(7); // Không trả, lưu hoặc consume.
    }
}
~~~

JIT có thể bỏ những phép tính thuần khi kết quả không được dùng; quyết định thực tế phụ thuộc JVM, trạng thái profiling và mã xung quanh. **Không khẳng định tất cả JVM hoặc tất cả bản build luôn xóa hoàn toàn đoạn code** — vấn đề là benchmark không tạo được điều kiện để tin vào lượng việc đã thực thi.

### Có ba lý do khiến thời gian gần bằng không

1. Tính toán thực sự bị bỏ.
2. Compiler rút gọn công việc thành một biểu thức rẻ hơn nhưng tương đương.
3. Thời gian nằm dưới độ phân giải hữu ích của phép đo, bị nhiễu bởi overhead đồng hồ/runner.

Đồng hồ tự nó **không chứng minh lệnh nào đã chạy**. Nếu kết quả bất thường, xem lại observation, dữ liệu, harness và khi cần cả mã đã biên dịch.

## 4. Làm kết quả quan sát được mà không thay bài toán

Đối với phép tính thuần, cách thông dụng là **trả về một giá trị phụ thuộc input** hoặc đưa kết quả cho một **sink mà harness tiêu thụ**:

~~~java
static long sumSquares(int[] data) {
    long sum = 0;
    for (int value : data) {
        sum += (long) value * value;
    }
    return sum;
}
~~~

Nếu một harness thích hợp sử dụng kết quả của `sumSquares`, compiler khó xóa toàn bộ reduction chỉ vì không ai đọc nó. Nhưng chỉ đổi hàm từ `void` sang `long` **không bảo vệ phép đo** khi caller lại bỏ kết quả.

### Đừng ghi log ở mỗi vòng

Một cách chống DCE thô là gọi `System.out.println` hoặc `console.log` cho từng phần tử. Khi đó benchmark lại đo phần lớn **I/O và khóa/đồng bộ hóa của log** chứ không phải kernel.

Với reduction N phần tử, thường nên:

1. Đọc dữ liệu và tính vào biến cục bộ trong vòng nóng.
2. Trả/consume **một kết quả mỗi lần gọi kernel**.
3. Kiểm tra correctness ở bước riêng không bấm giờ.

Nếu yêu cầu sản phẩm **phải xuất từng kết quả**, một benchmark end-to-end cần tính cả chi phí đó. Không có sink duy nhất phù hợp mọi workload; **granularity của observation là một phần của định nghĩa công việc**.

## 5. Constant folding: ngay cả kết quả được dùng vẫn có thể tính sẵn

**Constant folding** rút một biểu thức chứa các giá trị đã biết thành kết quả tương đương ngay khi compile hoặc khi JIT có đủ thông tin.

~~~java
int answer = 2 * 3 * 7; // Có thể được thay bằng 42.
~~~

Trong một phép đo:

~~~java
static int misleadingConstant() {
    int sum = 0;
    for (int i = 0; i < 1_000_000; i++) {
        sum += 2 * 3 * 7;
    }
    return sum;
}
~~~

Mặc dù `sum` được trả về, compiler vẫn có thể thay `2 * 3 * 7` bằng `42`, hoặc biến đổi vòng lặp theo quy tắc hợp lệ. Nếu mục tiêu là đo “một triệu phép nhân trên giá trị runtime”, đây không phải input đúng.

**Đừng đổ lỗi cho compiler.** Nếu nghiệp vụ thật luôn cần `2×3×7`, tính sẵn là hợp lý. Vấn đề chỉ xuất hiện khi benchmark dự định đại diện cho **hàng triệu giá trị khác nhau** nhưng lại luôn cho cùng biểu thức có thể tính sẵn.

### Constant propagation làm tăng cơ hội tính hằng

~~~java
static long calculate(long x, long factor) {
    return x * factor + 5;
}

static long constantCase() {
    return calculate(7, 12);
}
~~~

Nếu compiler inline `calculate`, nó có thể biết cả hai tham số và rút gọn phép tính. Việc tách phép tính thành hàm khác **không tự ngăn tối ưu**, nhất là khi runtime chủ động inline các hàm nhỏ.

## 6. Loop-invariant code motion: không còn tính mỗi lượt

**Loop-invariant code motion (LICM)** đưa phép tính không đổi theo chỉ mục khỏi vòng lặp nếu điều đó giữ nguyên ngữ nghĩa.

~~~java
static double magnitude(double value) {
    return Math.sqrt(value * value + 1.0);
}

static double misleading(int n) {
    double sum = 0;
    for (int i = 0; i < n; i++) {
        double scale = magnitude(3.0); // Không phụ thuộc i.
        sum += scale;
    }
    return sum;
}
~~~

Không thể mặc định mỗi iteration sẽ thực hiện một lần tính căn bậc hai. Runtime có thể tính scale một lần, specialize hoặc rút gọn thêm.

Nếu thuật toán thật tính trên mỗi phần tử:

~~~java
static double magnitudeSum(double[] values) {
    double sum = 0;
    for (double value : values) {
        sum += Math.sqrt(value * value + 1.0);
    }
    return sum;
}
~~~

Lúc này công việc phụ thuộc input. Tuy nhiên, benchmark **bao gồm đọc mảng**; nếu chỉ muốn đo latency một phép toán số học đơn lẻ, phải thiết kế một thí nghiệm khác và công bố overhead/nguồn dữ liệu tương ứng.

### Đẩy phép tính ra ngoài vòng có thể là tối ưu đúng

Nếu sản phẩm thật chỉ cần một scale cho cả batch, tính scale một lần là thiết kế tốt. Đừng cố buộc compiler tính lại một triệu lần chỉ để tạo ra số liệu “nhiều operations”; hãy đo **cách sản phẩm thực dùng dữ liệu**.

## 7. Những cơ chế tối ưu liên quan khác

| Cơ chế | Có thể làm gì? | Bẫy benchmark |
| --- | --- | --- |
| **Inlining** | Đưa thân hàm vào call site để tối ưu chung. | Một hàm gọi cố định không còn tương ứng với lời gọi thực tế. |
| **Common subexpression elimination** | Tái sử dụng kết quả của các biểu thức tương đương. | Hai biểu thức trong source không nhất thiết chạy hai lần. |
| **Strength reduction** | Dùng phép toán rẻ hơn mà giữ ngữ nghĩa. | Đếm phép nhân/chia trong source như instruction thật. |
| **Loop unrolling** | Xử lý nhiều vòng trong một nhóm. | Overhead loop không tỉ lệ tuyến tính theo số iteration. |
| **Auto-vectorization** | Kết hợp nhiều phần tử vào SIMD instructions. | Ít instruction không có nghĩa code bị xóa. |
| **Escape analysis** | Phân tích một object có thoát khỏi phạm vi không. | Đo “cấp phát object” nhưng runtime không thực sự cấp phát. |
| **Scalar replacement** | Thay object bằng các giá trị scalar khi hợp lệ. | Suy chi phí của object ngắn hạn sang object được giữ dài hạn. |
| **Devirtualization** | Biến một số virtual calls thành direct/inlined calls. | Kết quả phụ thuộc phân bố kiểu runtime. |

**Nguyên tắc chung:** không nhìn số dòng code rồi suy số phép toán vật lý. Compiler được phép biến đổi miễn giữ semantics theo ngôn ngữ/môi trường.

## 8. Escape analysis: benchmark cấp phát object cũng có thể đo nhầm

~~~java
record Point(double x, double y) {}

static double createThenRead(double x, double y) {
    Point p = new Point(x, y);
    return p.x() + p.y();
}
~~~

Trong ngữ cảnh thích hợp, JIT có thể chứng minh `p` không thoát ra nơi khác rồi dùng **scalar replacement**; object có thể không xuất hiện như một allocation đầy đủ trên heap.

**Có hai câu hỏi khác nhau:**

- Phần mềm thật tạo một value object ngắn hạn rồi lấy hai field: việc loại bỏ cấp phát có thể là lợi ích hợp lệ.
- Phần mềm thật tạo **một triệu object được giữ trong collection/cache**: phải đo heap occupancy, references, locality, GC và vòng đời object.

Không được suy kết quả trường hợp đầu thành con số “Java object không tốn bộ nhớ”. Ngược lại, ép mọi object vào một global sink chỉ để buộc chúng thoát có thể làm benchmark **không còn mô phỏng code thật**.

## 9. Ranh giới thí nghiệm: setup, measure, verify

~~~text
SETUP (ngoài vùng đo kernel):
  - Tạo input có giá trị biến thiên.
  - Kiểm tra hợp đồng dữ liệu và reference output.
  - Tạo state cần thiết, warm-up runtime.

MEASURE:
  - Chạy cùng một đơn vị công việc rõ ràng.
  - Trả/consume kết quả phụ thuộc input.
  - Không in log hoặc gọi đồng hồ mỗi phần tử.

VERIFY (ngoài vùng đo):
  - Đối chiếu kết quả với oracle.
  - Xác nhận ID và thứ tự đúng theo hợp đồng.
  - Phân tích nhiều mẫu và chỉ số bộ nhớ.
~~~

**Ngoại lệ có chủ đích:** nếu ứng dụng phải decode, allocate, validate, convert hoặc serialize trong mỗi request, hãy đo những bước đó trong **benchmark end-to-end riêng**, thay vì loại chúng khỏi mọi thí nghiệm.

### Tại sao cần hai phép đo?

| Benchmark | Bao gồm | Trả lời |
| --- | --- | --- |
| **Kernel-only** | Input đã có, đo phép tính/đọc/ghi chính. | Cách bố trí hoặc thuật toán nào xử lý data đã có nhanh hơn? |
| **End-to-end** | Nạp, kiểm tra, chuyển layout, tính, xuất kết quả, cấp phát/GC. | Có nên triển khai kiến trúc này trong sản phẩm? |

SoA có thể thắng kernel-only nhưng thua end-to-end nếu mỗi request phải **copy AoS → SoA → AoS**. Đây là khác biệt về workload, không phải mâu thuẫn số liệu.

## 10. Chọn sink đúng phạm vi

Một sink là ranh giới để kết quả không bị xem là vô dụng. Ví dụ:

~~~java
static double reduce(double[] values) {
    double sum = 0;
    for (double value : values) {
        sum += value * 1.25;
    }
    return sum;
}
~~~

Nếu harness biết consume `reduce(values)`, đó là một output cấp **lần gọi kernel**. Nhưng những cách dưới đây dễ tạo kết quả sai lệch:

- Ghi `volatile` mỗi phần tử.
- Gọi `System.out.println` mỗi phần tử.
- Cấp phát một object mới chỉ để bao `double` mỗi iteration.
- Đưa mutex/atomic operations vào vòng nóng dù sản phẩm không cần.
- Đo cả một phép tính hash phức tạp để “bảo vệ output” dù ứng dụng không làm hash đó.

Một `sink = result` ở cuối có thể rẻ hơn sink per-element nhưng vẫn có semantics riêng. Trên JVM, **harness JMH thường phù hợp hơn một biến volatile viết tay**.

## 11. JMH: công cụ chuyên dụng cho microbenchmark JVM

**Java Microbenchmark Harness (JMH)** được thiết kế để hạn chế nhiều sai sót:

- `@Benchmark` mô tả đơn vị công việc được đo.
- Return value hoặc `org.openjdk.jmh.infra.Blackhole` giúp tiêu thụ kết quả.
- `@State` quản lý dữ liệu dùng trong benchmark.
- `@Setup` và `@TearDown` kiểm soát vòng đời state.
- `@Param` cho nhiều kích thước, giá trị đầu vào.
- `@Warmup`, `@Measurement`, `@Fork` tách các giai đoạn chạy.
- Các mode như throughput, average time, sample time theo mục tiêu.

**JMH không biến input sai thành một workload đúng.** Một benchmark có `@Benchmark` và `Blackhole` vẫn có thể bị constant folding, đo sai scope hoặc dùng phân bố dữ liệu không thực tế.

Ví dụ này giả định dự án đã thêm dependency **`jmh-core`** và annotation processor **`jmh-generator-annprocess`** với phiên bản phù hợp. Không thể biên dịch những class import JMH chỉ bằng JDK trần nếu thiếu dependency/harness.

## 12. JMH: return value giúp tránh bỏ kết quả

~~~java
import org.openjdk.jmh.annotations.Benchmark;

public class ReturnBench {
    static long compute(long x) {
        long r = x;
        for (int i = 0; i < 100; i++) {
            r = r * 31 + i;
        }
        return r;
    }

    @Benchmark
    public long measured() {
        return compute(17);
    }
}
~~~

Trong JMH, **giá trị trả về của một benchmark được harness xử lý theo cơ chế tiêu thụ kết quả**, giúp hạn chế xóa toàn bộ phép tính vì output bị bỏ.

Tuy nhiên input `17` vẫn là **hằng số**. Một benchmark đo dữ liệu thay đổi cần đi xa hơn việc thêm return:

1. Tạo dữ liệu thật ở runtime.
2. Lưu trong `@State` có vòng đời rõ.
3. Đọc dữ liệu ấy trong `@Benchmark`.
4. Kiểm tra kết quả theo semantics và đo trên nhiều `@Param`.

## 13. JMH: `Blackhole` là bảo vệ output, không phải khóa tối ưu

~~~java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.infra.Blackhole;

public class BlackholeBench {
    static long compute(long x) {
        long r = x;
        for (int i = 0; i < 100; i++) {
            r = r * 31 + i;
        }
        return r;
    }

    @Benchmark
    public void measure(Blackhole blackhole) {
        long answer = compute(17);
        blackhole.consume(answer);
    }
}
~~~

`Blackhole.consume(answer)` giúp kết quả được dùng theo cách mà harness hiểu. Nó **không yêu cầu CPU giữ đúng mọi phép nhân ở source**, và cũng không tự làm `compute(17)` trở thành input ngẫu nhiên. Compiler vẫn có quyền tạo **một kết quả tương đương với ít công việc hơn**.

### Dùng return hay Blackhole?

| Cách | Khi hợp lý | Lưu ý |
| --- | --- | --- |
| Return một primitive/object từ `@Benchmark` | Kernel có một kết quả cần giữ. | Input không nên chỉ là một hằng số đại diện giả. |
| `Blackhole.consume` ở cuối kernel | Có nhiều output hoặc code trả `void` theo cấu trúc hiện có. | Đừng consume từng phần tử nếu không cần. |
| Side effect thật | Ứng dụng thực cần ghi state, I/O, atomic, commit. | Đo đúng toàn workload và chi phí synchronization. |

Hai cách consume có overhead/điều kiện tối ưu khác nhau; **không so return-benchmark với blackhole-benchmark rồi quy chênh lệch cho dữ liệu**.

## 14. JMH đầy đủ: mảng input runtime, warm-up và forks

Ví dụ dưới đây đo **một invocation quét toàn mảng và trả tổng**. Dữ liệu được tạo ngoài vùng đo, có nhiều kích thước và giá trị `dt` khác nhau:

~~~java
import org.openjdk.jmh.annotations.*;
import java.util.SplittableRandom;
import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 4)
@Measurement(iterations = 6)
@Fork(2)
public class ArrayScanBench {

    @Param({"1024", "65536"})
    public int length;

    @Param({"0.016", "0.25"})
    public double dt;

    private double[] x;
    private double[] velocity;

    @Setup(Level.Trial)
    public void setup() {
        x = new double[length];
        velocity = new double[length];
        SplittableRandom random = new SplittableRandom(1234567L);
        for (int i = 0; i < length; i++) {
            x[i] = random.nextDouble(-1000.0, 1000.0);
            velocity[i] = random.nextDouble(-100.0, 100.0);
        }
    }

    @Benchmark
    public double integrateAndReduce() {
        double sum = 0.0;
        for (int i = 0; i < x.length; i++) {
            sum += x[i] + velocity[i] * dt;
        }
        return sum; // JMH consume output của invocation.
    }
}
~~~

### Những gì ví dụ đã làm đúng

- Mảng có giá trị được điền **tại runtime** bằng một PRNG có seed cố định.
- Mỗi invocation phụ thuộc các phần tử thay vì chỉ tính `f(7)`.
- Kết quả sum được trả để JMH xử lý.
- `@State(Scope.Thread)` tách state theo thread trong cơ chế JMH.
- `@Param` thử nhiều cỡ data và `dt`.
- Setup không được tính vào thời gian mỗi lời gọi kernel.
- Warm-up và fork giúp phân tích trạng thái JIT khác nhau.
- Đơn vị báo cáo là **microseconds/scan**, vì một `@Benchmark` quét cả mảng.

### Những điều chưa được chứng minh

Ví dụ **không** cho biết một ứng dụng thực có tốc độ thế nào khi phải cấp phát mảng, chuyển AoS sang SoA, xây index, ghi output hoặc serialize. Nó cũng không kiểm chứng dữ liệu theo từng ID và không cho phép kết luận SIMD chắc chắn đã được dùng.

**Runtime input không vô hiệu hóa mọi tối ưu**. JIT vẫn được phép tối ưu đúng semantics; mục tiêu là tránh các tình huống cực đoan mà input toàn hằng hoặc output bị bỏ.

## 15. Warm-up và fork: điều kiện của số liệu JVM

JVM có thể bắt đầu bằng interpreter hoặc tiered compilation rồi tối ưu những phần code nóng. Những lần gọi đầu có thể chứa chi phí **class loading, JIT compilation, profiling, khởi tạo và page faults**.

~~~text
Invocation đầu:
  warm caches? class loading? interpreter? compiler đang làm việc?

Invocation sau:
  inline, specialized code, loop optimizations...

Invocation rất lâu sau:
  có thể deopt/recompile, GC, thermal throttling...
~~~

**Warm-up không đơn thuần là bỏ ba mẫu đầu.** Cần quan sát/chọn chế độ đo phù hợp mục tiêu. Một CLI chỉ chạy một lần có thể cần benchmark **cold-start end-to-end**, không phải steady-state sau hàng triệu invocation.

### Fork giải quyết gì?

`@Fork` chạy các lần đo trong những JVM khác nhau theo cấu hình JMH, giảm lệ thuộc vào trạng thái riêng của một tiến trình như profile/type assumptions hoặc heap occupancy. Nó **không loại** nhiễu OS scheduler, nền nhiệt CPU, turbo boost, bộ nhớ hoặc các process nền.

Để so hai phương án cần giữ nhất quán:

1. Runtime/JDK/GC/heap limit.
2. Kích thước và phân bố input.
3. Warm-up, measurement và số fork.
4. Đơn vị công việc và output semantics.
5. Cách thống kê nhiều mẫu và mức độ nhiễu.

## 16. Không đo setup nếu chỉ muốn đo kernel

Ví dụ dễ nhầm:

~~~java
// Chỉ là minh họa một workload KHÁC với kernel-only.
@Benchmark
public double prepareAndSum() {
    double[] values = new double[10_000];
    for (int i = 0; i < values.length; i++) {
        values[i] = Math.random();
    }
    double sum = 0;
    for (double value : values) sum += value;
    return sum;
}
~~~

Đoạn này kết hợp **cấp phát + sinh random + ghi mảng + cộng**, chứ không chỉ đo quét mảng đã có. Nếu đó đúng là công việc mỗi request, hãy giữ nó trong phép đo end-to-end và đặt tên chính xác.

Một lưu ý khác: JIT có thể tối ưu cách cấp phát tùy đối tượng có thoát khỏi phạm vi hay không. **Không suy byte heap thực từ số lệnh `new` trong source**.

## 17. Tách thời gian đo theo đơn vị công việc

Nếu JMH báo `t` microseconds cho một lời gọi quét `N` hàng, số ns trên hàng chỉ là phép quy đổi:

\[
\text{ns/row}=\frac{t\times 1000}{N}.
\]

Ví dụ **giả định** quét 10.000 hàng trong 20 microseconds:

\[
\frac{20\times1000}{10{,}000}=2\text{ ns/row}.
\]

Đây là **thời gian trung bình quy đổi cho throughput**, không có nghĩa từng hàng độc lập mất 2ns; CPU có pipeline, vectorization, prefetch và nhiều truy cập bộ nhớ đồng thời.

Nếu phương án A xử lý 1.000 hàng/lời gọi và B xử lý 10.000 hàng/lời gọi, **đừng so trực tiếp ns/invocation**. Phải chuẩn hóa đơn vị và xác nhận chúng thực thi cùng lượng việc.

## 18. Kiểm tra tính đúng ở bên ngoài vùng timing

Một kết quả được consume **không đồng nghĩa kết quả đúng**:

~~~text
AoS: x_new[id] = x[id] + vx[id] * dt
SoA: x_new[row] = x[row] + vx[row] * dt
~~~

Nếu SoA vô tình hoán vị cột `vx` sai hàng, tổng tất cả `x_new` vẫn có thể **giống** trong số học lý tưởng:

\[
\sum_i(x_i+v_i\Delta t)
=\sum_i x_i+\Delta t\sum_i v_i.
\]

Phép cộng không phân biệt thứ tự `v_i` ở tổng, nhưng vị trí của từng entity đã **sai**. Vì vậy:

- Chống DCE có thể dùng một sum/result ở ranh giới benchmark.
- **Correctness** cần so **từng giá trị theo persistent ID**, không chỉ tổng.
- Property-based tests nên sinh hoán vị/swap-remove/chunk changes và đối chiếu với model độc lập.
- Golden case cần có giá trị biết trước, ví dụ `x=2, vx=3, dt=0.5` thì `x_new=3.5`.

Đây là hai nghĩa vụ **độc lập nhưng bổ sung nhau**: công việc cần được quan sát và kết quả cần đúng.

## 19. Node.js/V8: kết quả không dùng và đầu vào hằng

Trong JavaScript, việc đặt một vòng lặp trong `console.time`/`performance.now` không tự bảo đảm mọi phép toán trong vòng vẫn được thực hiện.

~~~javascript
function calculate(value) {
  return Math.sqrt(value * value + 17);
}

function suspicious() {
  for (let i = 0; i < 1_000_000; i++) {
    calculate(7); // Không dùng output; input cố định.
  }
}
~~~

V8 **có thể** loại bỏ hoặc chuyên biệt hóa một số phép tính tùy trạng thái JIT. Không nên tuyên bố đoạn này chắc chắn được xóa hoặc chắc chắn thực thi một triệu lần căn bậc hai trong mọi phiên bản Node.js. Điểm chắc chắn là **thiết kế benchmark không có điều kiện để tin nó đang đo đúng một triệu phép tính trên input biến thiên**.

### Một input khác nhau trên từng hàng

~~~javascript
function sumMagnitude(values) {
  let sum = 0;
  for (let i = 0; i < values.length; i++) {
    const value = values[i];
    sum += Math.sqrt(value * value + 17);
  }
  return sum;
}
~~~

Nếu một harness thật sự consume giá trị trả về của `sumMagnitude` và mảng dữ liệu được điền ở runtime, phép đo có cơ sở hơn. Nhưng nó **bao gồm đọc mảng** và ảnh hưởng locality; dữ liệu quá nhỏ có thể hoàn toàn trong cache, không giống một stream lớn.

### Không tạo random bên trong vòng đo nếu không cần

~~~javascript
// Nếu chỉ muốn đo sqrt, đây là benchmark khác:
for (let i = 0; i < n; i++) {
  sum += Math.sqrt(Math.random() + 17);
}
~~~

Chi phí của `Math.random()` là một phần workload. Khi mục tiêu là kernel xử lý dữ liệu có sẵn, hãy **tạo input trước timing** và nói rõ ranh giới phép đo.

## 20. Node.js: ví dụ benchmark có thể chạy

Ví dụ sau chỉ dùng API có sẵn trong Node.js hiện đại. Lưu thành `bench-layout.mjs` rồi chạy bằng `node bench-layout.mjs`. Nó so:

- **AoS:** mảng object, mỗi object có `x` và `vx`.
- **SoA:** hai typed arrays `Float64Array`.

Cả hai dùng đúng cùng phép toán:

\[
S=\sum_{i=0}^{N-1}\left(x_i+v_i\Delta t\right).
\]

Để hạn chế sai lệch do DCE/folding, input được điền bằng PRNG xác định **khi chạy chương trình**, kết quả phụ thuộc input và được đưa vào một sink đọc sau phép đo. Hai phiên bản cũng được kiểm tra tương đương trước và sau timing.

~~~javascript
// bench-layout.mjs
import { performance } from "node:perf_hooks";

const N = 200_000;
const DT = 0.125;
const WARMUP = 12;
const REPEATS = 5;
const ROUNDS = 9;

// PRNG chỉ phục vụ sinh dữ liệu benchmark, không dùng bảo mật.
let state = 0x13579bdf;
function nextU32() {
  state ^= state << 13;
  state ^= state >>> 17;
  state ^= state << 5;
  return state >>> 0;
}

const x = new Float64Array(N);
const vx = new Float64Array(N);
for (let i = 0; i < N; i++) {
  x[i] = ((nextU32() % 2001) - 1000) / 4;
  vx[i] = ((nextU32() % 201) - 100) / 8;
}

// AoS lấy cùng giá trị từ SoA; không dùng hai dataset khác nhau.
const rows = Array.from({ length: N }, (_, i) => ({
  x: x[i],
  vx: vx[i]
}));

function scanSoA() {
  let sum = 0;
  for (let i = 0; i < x.length; i++) {
    sum += x[i] + vx[i] * DT;
  }
  return sum;
}

function scanAoS() {
  let sum = 0;
  for (let i = 0; i < rows.length; i++) {
    const row = rows[i];
    sum += row.x + row.vx * DT;
  }
  return sum;
}

function assertClose(a, b) {
  const tolerance = 1e-12 * Math.max(
    1, Math.abs(a), Math.abs(b)
  );
  if (!Number.isFinite(a) || !Number.isFinite(b) ||
      Math.abs(a - b) > tolerance) {
    throw new Error("AoS và SoA không tương đương");
  }
}

const expected = scanAoS();
assertClose(expected, scanSoA());

// Sink ngoài vòng phần tử; in nó sau khi đo.
let observedSink = 0;
function measureOne(fn) {
  const started = performance.now();
  for (let i = 0; i < REPEATS; i++) {
    observedSink += fn();
  }
  return (performance.now() - started) / REPEATS;
}

function median(samples) {
  const ordered = [...samples].sort((a, b) => a - b);
  return ordered[Math.floor(ordered.length / 2)];
}

// Warm-up riêng hai đường xử lý.
for (let i = 0; i < WARMUP; i++) {
  assertClose(expected, scanAoS());
  assertClose(expected, scanSoA());
}

const aosSamples = [];
const soaSamples = [];

// Đảo thứ tự phép đo theo vòng để giảm drift cố định.
for (let round = 0; round < ROUNDS; round++) {
  if (round % 2 === 0) {
    aosSamples.push(measureOne(scanAoS));
    soaSamples.push(measureOne(scanSoA));
  } else {
    soaSamples.push(measureOne(scanSoA));
    aosSamples.push(measureOne(scanAoS));
  }
}

// Kiểm tra riêng, không làm chậm các timed invocations.
assertClose(expected, scanAoS());
assertClose(expected, scanSoA());

console.log("N:", N, "rows");
console.log("AoS median (ms/scan):", median(aosSamples));
console.log("SoA median (ms/scan):", median(soaSamples));
console.log("AoS samples:", aosSamples);
console.log("SoA samples:", soaSamples);
console.log("Observable sink:", observedSink);
~~~

### Diễn giải chính xác phép đo

1. Một invocation của `scanAoS` hoặc `scanSoA` quét **N hàng**, không phải một hàng.
2. `performance.now()` chỉ được gọi ở ranh giới nhiều invocation; không tạo overhead timer từng phần tử.
3. Kết quả được cộng vào `observedSink` và in cuối chương trình. Chi phí sink là **một phép cộng sau mỗi kernel invocation**, không phải từng phần tử.
4. AoS dùng đúng giá trị đã điền vào SoA, tránh so sánh hai tập input khác nhau.
5. Dữ liệu được sinh ở runtime và có biến thiên; đây **không phải bảo đảm compiler không tối ưu**.
6. Warm-up chạy trước mẫu; vẫn có thể xảy ra JIT deoptimization, GC hoặc cache effects trong đo.
7. Đảo thứ tự thử AoS/SoA giúp giảm **một dạng thiên lệch thứ tự** chứ không khử được mọi nhiễu.
8. Hai cách dùng `Float64`/JavaScript `number` cho cùng biểu thức; ví dụ không lẫn thay đổi precision vào khác biệt layout.
9. Benchmark không đo **thời gian tạo object AoS, cấp phát typed arrays, chuyển đổi layout, GC hay xuất dữ liệu**.
10. Cần chạy nhiều tiến trình, nhiều cỡ N và nhiều phân bố input khi muốn kết luận về ứng dụng.

**Một lưu ý phương pháp:** hai reduction cùng trả tổng có thể pass dù ánh xạ ID/row bị lỗi ở những thuật toán khác. Khi so kernel thực sự cập nhật vị trí từng entity, phải có test chi tiết theo ID; `assertClose(sumA,sumB)` chỉ bảo vệ oracle của bài toán sum này.

## 21. Vì sao observable sink không đủ để chứng minh đúng?

Giả sử với mọi hàng:

\[
x'_i=x_i+v_i\Delta t.
\]

Nếu candidate vô tình hoán vị `v_i` giữa các entity, tổng `\sum_i x'_i` vẫn có thể giữ nguyên vì:

\[
\sum_i x_i+\Delta t\sum_i v_i
\]

không phụ thuộc hoán vị của vector vận tốc. Nhưng từng entity nhận vận tốc sai.

Vì vậy:

- **Chống DCE:** có thể consume một tổng hoặc một result đại diện cho kernel.
- **Kiểm tra correctness:** cần so từng output theo **ID ổn định** với reference/model.
- **Kiểm tra layout:** hoán vị hàng vật lý phải được thực hiện đồng bộ trên mọi cột; phép so kết quả theo ID phải giữ đúng.
- **Kiểm tra đặc tính số:** nếu candidate dùng float32 hoặc reduction khác thứ tự, cần hợp đồng sai số phù hợp.

Một benchmark có thể hợp lệ về tiêu thụ kết quả mà **thuật toán được benchmark vẫn sai**. Và một thuật toán đúng có thể bị đo sai khi compiler loại phần code không ảnh hưởng output. Hai lớp đảm bảo phải đi cùng nhau.

## 22. C++ Google Benchmark: `DoNotOptimize` và `ClobberMemory`

Trong hệ C++, Google Benchmark cung cấp các công cụ giúp tiêu thụ output và tạo ranh giới quan sát:

~~~cpp
// Ví dụ yêu cầu Google Benchmark dependency và build phù hợp.
#include <benchmark/benchmark.h>
#include <vector>
#include <cstdint>

static void BM_Sum(benchmark::State& state) {
    int n = static_cast<int>(state.range(0));
    std::vector<double> values(n);
    for (int i = 0; i < n; ++i) {
        values[i] = 0.25 * (i % 997);
    }

    for (auto _ : state) {
        double sum = 0.0;
        for (double value : values) {
            sum += value * 1.25;
        }
        benchmark::DoNotOptimize(sum);
    }
    state.SetItemsProcessed(
        state.iterations() * static_cast<int64_t>(n)
    );
}

BENCHMARK(BM_Sum)->Arg(1024)->Arg(65536);
BENCHMARK_MAIN();
~~~

`benchmark::DoNotOptimize(sum)` giúp giữ việc **sản xuất một giá trị sum có thể quan sát ở ranh giới benchmark**. Nó không là lệnh yêu cầu máy tính thực hiện **mọi phép toán nguồn một cách nguyên vẹn**: constant folding, CSE, loop transformations và vectorization vẫn có thể diễn ra nếu hợp lệ.

`benchmark::ClobberMemory()` dùng trong những trường hợp cần ràng buộc compiler về quan sát bộ nhớ. **Nó không flush CPU cache, không phải mutex, không chữa data race và không bảo đảm thao tác chạm DRAM**. Chèn những hàng rào này vào từng phần tử có thể khiến workload không còn giống production.

### C++ có thêm vấn đề undefined behavior

Compiler có thể tối ưu dựa trên giả định chương trình C++ không có **undefined behavior**. Truy cập ngoài mảng, lifetime sai, overflow kiểu số có dấu hoặc data race làm phép đo trở nên vô nghĩa. **DoNotOptimize không sửa được lỗi UB**; cần bảo đảm input và implementation hợp lệ trước.

## 23. Volatile/atomic: đừng biến benchmark số học thành benchmark đồng bộ

Ví dụ Java:

~~~java
private static volatile long sink;

static void badReduction(long[] values) {
    for (long value : values) {
        sink += value; // Volatile read/write theo mỗi phần tử.
    }
}
~~~

Đây **không còn là phép tính tổng trong biến cục bộ**. Chi phí volatile, memory barriers theo quy tắc runtime, cache-coherence và quyền truy cập có thể thống trị phép đo.

~~~java
static long ordinaryReduction(long[] values) {
    long sum = 0;
    for (long value : values) sum += value;
    return sum;
}
~~~

Nếu sản phẩm thật phải thực hiện atomic increments hoặc cập nhật bộ đếm chia sẻ mỗi phần tử, hãy benchmark điều đó. Nhưng **không thêm synchronization nhân tạo chỉ để compiler không xóa một phép cộng**.

**Cẩn thận:** `sink += value` với `volatile` trong Java **không phải atomic increment tổng quát** khi nhiều thread; việc đọc, cộng và ghi có thể bị xen kẽ dẫn tới mất cập nhật. `volatile` không thay thế `AtomicLong`/đồng bộ hóa khi đó là hợp đồng của thuật toán.

## 24. AoS và SoA: cùng công việc, cùng input, cùng output

So sánh sau **không công bằng**:

~~~text
AoS baseline:
  duyệt entity, cập nhật vị trí, kiểm tra collision, ghi log.

SoA candidate:
  chỉ cộng vị trí và vận tốc, trả tổng.
~~~

Candidate có thể nhanh vì **bỏ việc**, không phải vì locality.

### Điều kiện so sánh

| Tiêu chí | Yêu cầu |
| --- | --- |
| Miền dữ liệu | Cùng số entity, ID, tọa độ, vận tốc và units. |
| Kiểu số | Cùng float32/float64 hoặc sai số được định nghĩa rõ. |
| Phép toán | Cùng đọc/ghi và cùng điều kiện lọc. |
| Kết quả | So theo persistent ID, không chỉ row index/tổng. |
| Đơn vị đo | Một scan, một tick hoặc một batch rõ ràng. |
| Ownership | Snapshot input, mutable state và reset được kiểm soát. |
| Setup | Cùng quy tắc đưa convert/allocate vào hoặc ra timed region. |
| Hạ tầng | Cùng CPU/JIT/GC/OS/budget và số worker khi phù hợp. |

**SoA giúp các cột số liền nhau**, nhưng không luôn nhanh hơn AoS: nếu mỗi operation cần đọc hầu hết field của từng record, bố trí AoS có thể có lợi. Nếu chỉ quét 2 trong 20 trường, SoA có thể giảm working set. Cần benchmark cụ thể.

## 25. Cache, working set và kích thước input

Một benchmark quét 1.024 số `double` nhiều lần có thể đo một dữ liệu **nằm gọn trong cache**, trong khi hệ sản phẩm quét hàng chục triệu số thường xuyên phải truyền byte từ RAM.

~~~text
N=1.024 phần tử, hai cột double:
  1.024 × 2 × 8 = 16.384 byte payload.

N=10.000.000 phần tử, hai cột double:
  10.000.000 × 2 × 8 = 160.000.000 byte payload.
~~~

Hai workload có chi phí:

- Cache hit/miss.
- Memory bandwidth.
- Spatial/temporal locality.
- Prefetch.
- Mức đồng thời trên bus/cache.
- NUMA placement và contention.

Nếu một benchmark chỉ lặp trên **cùng mảng nhỏ**, những lần sau thường có cache nóng. Đó là workload hợp lệ khi ứng dụng cũng tái sử dụng cùng working set, nhưng không đại diện cho **streaming dataset mới liên tục**.

### Đừng cố làm cache lạnh bằng hành vi không có thật

Một “mẹo” là chèn một vòng loop quét vài trăm MB dữ liệu khác để đẩy cache trước mỗi invocation. Điều đó tạo một workload mới và có thể làm méo điều kiện CPU/bộ nhớ. Nếu cần đánh giá cold-ish access, hãy thiết kế dataset/batch streaming và báo rõ cách thay đổi working set, không coi “flush cache bằng loop” là phương pháp duy nhất đúng.

## 26. SIMD và vectorization: tối ưu thật khác code bị xóa

Chuyển sang SoA có thể tạo điều kiện compiler vectorize nhiều phép toán trên primitive arrays. Nếu SIMD thực hiện cùng phép tính với ít instruction hơn, đó là **lợi ích đúng**.

Những gì cần kiểm tra:

1. Mọi output phải được giữ/quan sát theo hợp đồng.
2. Input đủ dài và biến thiên; có trường hợp **tail** không chia hết vector width.
3. Cùng độ chính xác float/rounding nếu kết quả bắt buộc bitwise reproducible.
4. Không có overlap/aliasing hoặc dependency làm invalid phép biến đổi.
5. Gộp kết quả qua worker giữ đủ phần tử, không duplicate/missing.
6. Chi phí **packing, scatter, command buffer và copy** được đo riêng.
7. Nếu muốn khẳng định có SIMD, xem mã máy hoặc compiler/vectorization diagnostics phù hợp.

**Một chương trình viết theo SoA không tự đồng nghĩa CPU đã chạy SIMD**, và ít instruction cũng không đồng nghĩa chương trình bị DCE. Cần phân biệt giữa **tối ưu hợp lệ làm đúng việc nhanh hơn** và **tối ưu biến mất một việc đã không được quan sát**.

## 27. Stateful benchmark: input có thể thay đổi sau mỗi iteration

Xét phép cập nhật:

~~~java
for (int i = 0; i < x.length; i++) {
    x[i] += vx[i] * dt;
}
~~~

Nếu cùng `x` được cập nhật hàng nghìn lần, dữ liệu theo thời gian **không còn là snapshot ban đầu**. Nó có thể tăng rất lớn, xuất hiện sai số/overflow hoặc làm đổi phân bố nhánh ở một phần khác của pipeline.

Có ba phương án, mỗi phương án trả lời câu hỏi khác nhau:

1. **Read-only kernel**: dùng dữ liệu bất biến và trả một kết quả reduction.
2. **Reset trạng thái** trước mỗi lần đo theo cơ chế harness; cần nói rõ reset có/không thuộc timed scope.
3. **Workload stateful nhiều tick**: cố ý cho dữ liệu tiến hóa, đo như một mô phỏng thực, kèm kiểm tra miền và phiên bản.

**Đừng so** A cấp phát input mới mỗi invocation với B tái sử dụng input rồi gọi kết quả là “tốc độ phép toán” nếu chưa tách chi phí allocation.

### Benchmark có output ghi phải được quan sát

Một kernel ghi vào mảng khác với reduction chỉ đọc:

~~~java
// Read-only:
sum += x[i] + vx[i] * dt;

// Update in place:
x[i] += vx[i] * dt;
~~~

Chi phí ghi, ownership và cache coherence khác nhau. Nếu update không được quan sát ở đâu, benchmark còn có nguy cơ tối ưu hóa sai scope; nếu để tránh DCE mà thêm checksum toàn mảng mỗi invocation, checksum có thể làm thay đổi workload đo. Chọn **vùng consume/verify theo ranh giới công việc**.

## 28. Đồng thời: worker hoàn thành nhanh không có nghĩa dữ liệu đúng

Khi chia N phần tử cho nhiều worker:

~~~text
Worker A: [0, 40)
Worker B: [40, 80)
Worker C: [80, 100)

Thứ tự finish có thể là B, C, A.
Output phải ghép theo chỉ mục gốc/ID, không theo thời điểm finish.
~~~

Ngoài DCE/folding, phép đo còn phải kiểm tra:

- Mỗi phần tử được xử lý **đúng một lần**.
- Không worker nào ghi vào cùng vùng output nếu cần single writer.
- Worker failure, timeout và retry không làm thiếu/trùng dữ liệu.
- Các output được consume theo **đúng phiên bản snapshot**.
- Chi phí serialize/transfer/merge/lock nằm đúng scope.
- Độ trễ hàng đợi và tail latency được tính khi phù hợp.

Trong Node.js, `Promise.all` phối hợp Promise nhưng **không tự biến một hàm CPU đồng bộ thành nhiều thread CPU**. Muốn đo parallelism phải dùng worker/process hoặc môi trường đa luồng phù hợp, không gọi việc tạo nhiều Promise là bằng chứng tăng tốc đa lõi.

**Số thực lưu ý:** đổi thứ tự merge partial sums có thể tạo rounding khác. Phải có chính sách sai số hoặc phép reduction xác định; không thả lỏng oracle đến mức lỗi mất hàng vẫn pass.

## 29. Metrics cần xem ngoài số nanosecond

Một kernel nhanh hơn 20% có thể không cải thiện ứng dụng nếu nó làm tăng GC, copy hoặc memory peak. Khi đo, cần chọn metric phù hợp với câu hỏi:

| Metric | Giúp giải thích điều gì? |
| --- | --- |
| Thời gian/scan hoặc ops/s | Throughput và chi phí đơn vị công việc. |
| p50/p95/p99 latency | Độ trễ và độ biến thiên ở đường đi thật. |
| Allocation rate | Đã tạo bao nhiêu byte object/buffer theo thời gian? |
| Heap used/retained | Những object nào đang được giữ sống? |
| Peak RSS/container memory | Workload có nguy cơ vượt giới hạn hệ thống? |
| GC pause/CPU | Hiệu năng bị ảnh hưởng bởi cấp phát và thu hồi? |
| Bytes copied/encoded | Chuyển AoS/SoA và serialization có tốn kém? |
| Cache misses/bandwidth | Lợi ích locality thực sự nằm ở đâu? |
| Instructions/cycles | Compiler có thay đổi mật độ công việc ở mức CPU? |
| Branch misses | Dữ liệu và điều kiện có làm nhánh khó đoán? |
| Time in setup/convert | Kernel-only có bỏ qua phần tốn kém chính không? |
| Output mismatch | Có bỏ sót dữ liệu hoặc đổi semantics khi tối ưu? |

**Không cộng các chỉ số khác phạm vi để tạo một “tổng memory” giả.** Ví dụ trong Node.js, `process.memoryUsage().arrayBuffers` là một phần được tính trong `external` theo cơ chế metric tương ứng; cộng cả hai làm đếm trùng. `heapUsed` cũng không bằng RSS.

### Không lấy số lượng bản ghi thay cho byte traffic

Hai kernel cùng quét N entity nhưng một kernel đọc **2 cột `float32`**, kernel kia đọc **20 trường gồm nhiều object references**. N giống nhau không có nghĩa lượng dữ liệu đi qua cache/memory giống nhau.

Để so thiết kế DOP:

\[
B_{\text{payload}}=\sum_{\text{cột được đọc/ghi}}
N\times\text{byte/phần tử},
\]

nhưng đây mới là **payload danh nghĩa**. Cache lines, writes, alignment, page faults, index lookup và allocator còn ảnh hưởng traffic thực. Khi cần kết luận mạnh về băng thông, dùng profiler/hardware counters phù hợp.

## 30. Phân tích thống kê: median, khoảng biến thiên và nhiễu

Một lần gọi có thể bị ảnh hưởng bởi scheduler, GC, JIT deoptimization, nền nhiệt CPU, turbo boost hoặc tiến trình nền.

Ví dụ **số liệu giả định**, chỉ để minh họa:

| Mẫu | Candidate A (ms/scan) | Candidate B (ms/scan) |
| --- | ---: | ---: |
| 1 | 1,20 | 1,04 |
| 2 | 1,16 | 1,01 |
| 3 | 1,18 | 1,03 |
| 4 | 1,51 | 1,36 |
| 5 | 1,17 | 1,02 |

Mẫu 4 có thể bị nhiễu. **Không tùy ý xóa sample không thuận lợi**; thay vào đó báo:

- Trung vị và đầy đủ số mẫu/độ dao động.
- Số fork/process hoặc lần thử độc lập.
- Phân bố input, N, kiểu số và đơn vị thời gian.
- Runtime version, compiler flags, CPU, OS và GC.
- Thay đổi môi trường hoặc những biến cố đã quan sát.

Một báo cáo dùng **giá trị nhanh nhất** của hai phương án có thể đã chọn hai trường hợp đặc biệt khác nhau. Nếu chênh lệch nhỏ so với độ dao động, kết luận phù hợp là **chưa đủ bằng chứng phân biệt ổn định**, không phải buộc chọn một người thắng.

### Speedup và phần trăm tiết kiệm thời gian

Nếu A có thời gian `T_A` và B có `T_B` cho cùng lượng việc:

\[
\text{Speedup của B so với A}=\frac{T_A}{T_B}.
\]

Giả sử `T_A=10ms` và `T_B=8ms`:

- Speedup = `10/8 = 1,25×`.
- Thời gian giảm `(10−8)/10=20%`.
- Thông lượng theo cùng đơn vị công việc lý tưởng tăng `25%` nếu các điều kiện khác không đổi.

**Phải phân biệt phần trăm giảm thời gian và phần trăm tăng throughput**, vì mẫu số khác nhau.

## 31. Amdahl: kernel nhanh chưa chắc ứng dụng nhanh

Giả sử 20% thời gian request nằm ở kernel, còn 80% là parse, validation, I/O, convert và commit. Nếu kernel được tăng tốc bốn lần nhưng các phần khác không đổi, luật Amdahl cho:

\[
S_{\text{total}}
=\frac{1}{(1-0.2)+0.2/4}
=\frac{1}{0.85}\approx1.176.
\]

Tổng request **chỉ nhanh hơn khoảng 1,176×**, không phải 4×. Nếu muốn dùng SoA còn phải chuyển layout mỗi request thì lợi ích thực có thể nhỏ hơn.

### Hai mục tiêu bổ sung

**Kernel-only:** giải thích **tại sao** một bố trí hoặc thuật toán có tiềm năng.

**End-to-end:** trả lời **có đáng triển khai** khi tính cả chi phí phối hợp, conversion, memory và correctness không.

Một benchmark đúng không nhất thiết là benchmark đo mọi thứ. Quan trọng là **đặt tên và diễn giải đúng phạm vi**.

## 32. Khi nào nên xem profiler hoặc mã đã biên dịch?

Không cần xem assembly cho mọi phép đo. Nhưng nếu thấy:

- Thời gian **gần bằng 0** cho một đoạn có vẻ tính rất nhiều.
- Một refactor nhỏ tạo tăng tốc **hàng trăm/hàng nghìn lần**.
- Kết quả thay đổi lớn khi chỉ chuyển `return` thành `void`.
- Benchmark Java nhanh bất thường khi object không thoát.
- JMH hoặc Node.js chạy nhanh hơn hẳn khi mọi input giống nhau.
- SoA/ SIMD có kết quả sai hoặc chênh khác giải thích không được.

thì nên thực hiện:

1. Kiểm tra output có thật sự được consume.
2. Đổi input hằng sang dữ liệu runtime có phân bố rõ.
3. Xác minh golden cases và semantic equivalence.
4. Tách setup, conversion và timed region.
5. Warm-up/lấy mẫu/đo lại trên nhiều fork/process.
6. Dùng profiler phân tích CPU, allocation, GC hoặc cache/bandwidth.
7. Nếu cần biết instruction, xem bytecode/JIT optimized code/assembly bằng công cụ tương thích runtime.

### Cẩn thận khi bật instrumentation

Profiler và tracing có thể tạo overhead, thay lịch thread hoặc ảnh hưởng thời điểm compiler/JIT tối ưu. **Đừng so thời gian có instrumentation với thời gian không instrumentation rồi quy mọi khác biệt cho thuật toán**. Dùng profiler để trả lời những câu hỏi chẩn đoán phù hợp, benchmark riêng để xác nhận tác động tới hiệu năng.

## 33. Một báo cáo benchmark có thể tái lập cần gì?

~~~text
Mục tiêu:
  So scan Position/Velocity bằng AoS và SoA.

Đơn vị:
  Một scan N hàng, có output phụ thuộc từng hàng.

Đầu vào:
  N nhỏ/vừa/lớn, nhiều phân bố, seed, kiểu số, units.

Correctness:
  Golden examples + differential test + so theo ID.

Chống DCE/folding:
  Input được tạo tại runtime; result được consume;
  tránh hằng số giả và log mỗi phần tử.

Ranh giới đo:
  Kernel-only; setup/convert trong benchmark khác.

JIT và môi trường:
  Runtime, version, compiler options, warm-up, fork,
  GC, CPU, OS, memory limits.

Thống kê:
  Nhiều mẫu, median, biến thiên, đơn vị chính xác.

End-to-end:
  Conversion, copy, allocation, GC, I/O, commit,
  latency và memory peak nếu thuộc ứng dụng.

Kết luận:
  Chỉ khẳng định trong phạm vi workload đã đo.
~~~

Một báo cáo như vậy có giá trị học thuật và kỹ thuật hơn một câu “SoA nhanh hơn 2×” không có input, kết quả, công cụ và phạm vi.

## 34. Những cạm bẫy cần nhận ra ngay

| Triệu chứng | Giả thuyết cần kiểm tra | Hành động |
| --- | --- | --- |
| Gần 0 ns/op | Kết quả bị bỏ; tính hằng; đồng hồ quá thô. | Consume output, dùng input runtime, đo đủ lâu, xem mã máy khi cần. |
| Tăng tốc hàng nghìn lần | Hai benchmark không cùng công việc. | So semantics, field đọc/ghi và correctness. |
| Thời gian tăng khi thêm log | I/O chi phối workload. | Chuyển log ngoài vòng nóng nếu không thuộc chức năng. |
| V8 nhanh với chỉ một object shape | JIT chuyên biệt hóa call site. | Thử hỗn hợp kiểu/hình dạng như production. |
| Java không thấy allocation | Escape analysis/scalar replacement. | Xác định object thật có thoát/giữ sống không. |
| Benchmark cấp phát một bên, bên kia không | Setup không đồng nhất. | Đo kernel và conversion/end-to-end tách biệt. |
| Kết quả bằng tổng nhưng per-ID sai | Oracle quá yếu, cột có thể bị hoán vị. | So từng entity theo stable ID. |
| Bench chỉ ở N=1.024 | Cache/loop overhead khác workload lớn. | Thử nhiều cỡ và working set. |
| Benchmark sau nhiều lần update bị lạ | State bị trôi, overflow, deopt. | Reset hoặc mô tả workload stateful đúng. |
| Benchmark parallel bỏ mất task | Coverage/merge chưa đúng. | Property test [begin,end), output per-ID, retry. |
| SoA thắng kernel nhưng ứng dụng chậm | Pack/scatter/copy hoặc GC che lợi ích. | Benchmark end-to-end, đo peak memory. |
| Kết quả thay đổi liên tục | JIT, GC, OS, nhiệt độ, workload khác. | Nhiều fork/mẫu và báo uncertainty. |
| Dùng `volatile` trong mỗi vòng | Đã đổi workload sang memory barriers. | Consume một kết quả ở đúng cấp hoặc dùng JMH. |
| Trình biên dịch vectorize vòng lặp | Tối ưu hợp lệ, không nhất thiết benchmark sai. | Kiểm tra output và ghi rõ điều kiện SIMD. |

## 35. Bài tập vận dụng

### Bài tập 1 — Nhận diện DCE

Một chương trình C++ gọi `hash(1234)` một triệu lần trong vòng lặp nhưng bỏ toàn bộ giá trị trả về. Vì sao thời gian đo không đủ chứng minh một triệu lần hash đã chạy?

**Định hướng:** Compiler có thể inline và xóa các phép toán thuần, hoặc rút gọn vòng lặp theo quy tắc as-if. Cần output được consume và input đúng với bài toán.

### Bài tập 2 — Return chưa đủ để tránh folding

So hai benchmark:

~~~text
A: r = f(7); bỏ r
B: r = f(7); trả r cho harness
~~~

**Câu hỏi:** B có bảo đảm đo đủ phép tính khi ứng dụng thật dùng `f(input[i])` không?

**Đáp án:** Không. B giải quyết một phần DCE, nhưng `f(7)` vẫn có thể được tính sẵn/chuyên biệt hóa. Cần dữ liệu runtime có biến thiên và ranh giới observation.

### Bài tập 3 — Loop invariant

Một vòng chạy `sqrt(3*3+1)` cho mỗi phần tử dù không phụ thuộc chỉ mục. Phép đo đang cố tính gì, và điều gì có thể xảy ra?

**Định hướng:** Compiler có thể đưa phép căn ra khỏi vòng hoặc tính hằng. Nếu bài toán thật cần `sqrt(x[i]*x[i]+1)`, hãy cung cấp `x[i]` của từng hàng.

### Bài tập 4 — Tác động của log

Người đo thêm `console.log(result)` cho mọi phần tử để “chống xóa code” rồi thấy runtime chậm hơn 100 lần. Kết luận nào đúng?

**Đáp án:** Phép đo đã thêm I/O nặng vào vòng nóng; không thể lấy chênh lệch đó làm hiệu năng của kernel số học. Consume một kết quả cấp invocation nếu phù hợp.

### Bài tập 5 — JMH input toàn số 0

Một JMH benchmark tạo `new double[1000]` chứa toàn số 0, cộng các phần tử rồi `Blackhole.consume` kết quả. Những nguy cơ nào còn lại?

**Định hướng:** Dữ liệu không đại diện, compiler/JIT có thể tận dụng trường hợp đơn giản; chỉ một size/input regime. Tạo mảng runtime có giá trị biến thiên và đo nhiều kích thước.

### Bài tập 6 — Đơn vị đo

Một `@Benchmark` quét 10.000 hàng trong 20 microseconds mỗi invocation. Viết số nanosecond quy đổi trên hàng.

**Đáp án:** `20×1000/10000 = 2 ns/row`. Đây là throughput quy đổi, không phải độ trễ riêng từng hàng.

### Bài tập 7 — Hai implementation không cùng việc

AoS baseline cập nhật vị trí và tính collision; SoA candidate chỉ trả tổng vị trí. Có thể lấy tỷ số thời gian làm speedup layout không?

**Đáp án:** Không. Phải đo cùng fields/algorithms/output, rồi so theo ID và chạy benchmark end-to-end nếu cần.

### Bài tập 8 — Tổng bằng nhau nhưng mapping sai

Một candidate đổi thứ tự `vx[]` mà giữ `x[]` nguyên. Tại sao checksum tổng `sum(x[i]+vx[i]*dt)` có thể vẫn giống baseline?

**Định hướng:** Tổng có thể bất biến với hoán vị cột velocity. Cần property test **giá trị từng entity sau update** theo persistent ID.

### Bài tập 9 — Thay đổi trạng thái

Benchmark chạy `x[i] += vx[i]*dt` trên cùng mảng 100.000 lần không reset. Hai nguy cơ về kết quả/điều kiện đo là gì?

**Định hướng:** State và phân bố số thay đổi, có thể overflow/trôi độ chính xác; mỗi lần đo không còn cùng input. Reset theo hợp đồng hoặc coi đây là workload nhiều tick.

### Bài tập 10 — Kích thước cache

Kernel quét hai cột `double` dài 1.024 phần tử, lặp lại nhiều lần. Có thể suy hiệu năng sang batch mới gồm 10 triệu phần tử không?

**Đáp án:** Không. Working set, cache residency và memory bandwidth khác nhau; cần đo nhiều cỡ và mức tái sử dụng.

### Bài tập 11 — Amdahl

Pipeline mất 30% thời gian trong kernel; kernel nhanh hơn 2×. Tính mức tăng tốc toàn pipeline lý tưởng nếu phần khác không đổi.

**Đáp án:**

\[
S=\frac{1}{0.7+0.3/2}
=\frac{1}{0.85}\approx1.176.
\]

Toàn pipeline nhanh khoảng 1,176×, không phải 2×.

### Bài tập 12 — Cold-start và warm-up

CLI chỉ chạy một lần, nhưng nhóm benchmark code sau 100.000 lần warm-up rồi báo thời gian thấp. Có đại diện cho người dùng CLI không?

**Đáp án:** Không. Cold-start phải tính khởi động tiến trình, load module/class, I/O và thời gian chưa JIT tối ưu. Có thể giữ microbenchmark làm chẩn đoán riêng.

### Bài tập 13 — Bẫy compiler barrier

Vì sao `benchmark::DoNotOptimize(sum)` không chứng minh CPU đã thực hiện từng phép nhân xuất hiện trong source?

**Định hướng:** Nó giúp giữ giá trị sum quan sát được, nhưng compiler vẫn có thể folding, hoisting, CSE hoặc vectorize những phép tính có output tương đương.

### Bài tập 14 — Benchmark nhiều worker

Một batch có 100.000 phần tử chia cho 8 worker; một task lỗi bị bỏ qua nhưng tổng thời gian vẫn nhỏ hơn bản tuần tự. Phép đo có hợp lệ không?

**Đáp án:** Không nếu công việc yêu cầu xử lý đầy đủ. Cần xác nhận mỗi index đúng một lần, kết quả đủ theo ID, chính sách retry/commit và chi phí điều phối.

### Bài tập 15 — Chênh lệch nhỏ hơn nhiễu

Hai kernel có trung vị 1,02 và 1,00 ms nhưng các sample dao động 0,8–1,4 ms. Có đủ bằng chứng để khẳng định kernel thứ hai chắc chắn nhanh hơn không?

**Định hướng:** Chưa. Cần thêm mẫu/forks, giảm nhiễu, thống kê phù hợp và đánh giá mức chênh lệch theo ứng dụng.

### Bài tập 16 — Thử mutation của oracle

Cố ý sửa candidate SoA thành `x[i] + vx[i]`, bỏ nhân `dt`. Những test nào có thể phát hiện lỗi, những test nào có thể bỏ sót?

**Định hướng:** Golden case với `dt≠1` và `vx≠0`, cùng differential/property test theo ID sẽ phát hiện. Input toàn `vx=0` hoặc `dt=1` có thể bỏ sót.

### Bài tập 17 — Input biến thiên nhưng không đại diện

Benchmark sinh số đều trong [-1,1], còn production có 95% số 0 và 5% giá trị cực lớn. Những kết luận nào không nên suy rộng?

**Định hướng:** Tần suất nhánh, compression, cache, số học/sai số và khả năng chuyên biệt hóa có thể khác. Tạo nhiều input regimes và báo kết quả theo từng điều kiện.

### Bài tập 18 — Thiết kế đề xuất tối ưu

Một nhóm muốn chuyển mỗi request từ `List<Entity>` sang SoA để chạy kernel SIMD nhanh hơn. Hãy đề xuất **hai benchmark** và một bộ test tính đúng.

**Định hướng:**

- Benchmark kernel-only trên state AoS và SoA đã chuẩn bị.
- Benchmark end-to-end gồm chuyển AoS → SoA, kernel, ánh xạ kết quả theo ID và chuyển/commit khi cần.
- Test property-based cho số hàng, ID, miền số, swap-remove, thứ tự và tương đương kết quả trong dung sai đã chọn.

## 36. Checklist chống DCE và constant folding

1. **Mục tiêu rõ?** Một invocation xử lý bao nhiêu phần tử và có tác dụng gì?
2. **Output được consume?** Return, Blackhole hoặc sink thích hợp với cấp phép đo?
3. **Đầu vào biến thiên?** Không chỉ gọi một hàm với hằng số lặp lại?
4. **Compiler có thể hoist?** Phép toán có thật sự phụ thuộc vào mỗi phần tử?
5. **Có loại bỏ công việc nghiệp vụ nào không?** Validation, collision, commit, ID mapping?
6. **Không đưa I/O/volatile/atomic giả vào loop?** Sink có làm thay đổi bottleneck?
7. **Golden/reference properties pass?** Đúng từng ID, không chỉ tổng?
8. **Kiểu số và đơn vị tương đương?** Float32/float64 và rounding có hợp đồng?
9. **Warm-up/fork hợp lý?** Đang đo steady-state hay cold-start?
10. **Tạo input ở phạm vi đúng?** Setup ngoài kernel, conversion đo end-to-end riêng?
11. **State mutable được kiểm soát?** Reset hay workload tiến hóa có chủ đích?
12. **Đa dạng size và dữ liệu?** Có chunk tails, cache, branch skew và hot keys?
13. **Chi phí bộ nhớ được xét?** Allocation rate, GC, RSS peak, copy bytes?
14. **Concurrency đúng semantics?** Worker ranges, ownership, retry và merge?
15. **Đủ số mẫu và thông tin môi trường?** Không chỉ kết quả nhanh nhất?
16. **Kết luận giới hạn đúng phạm vi?** Không dùng kernel-only thay cho toàn ứng dụng?

## 37. Tổng kết

- **Dead-code elimination** có thể bỏ phép tính khi output không được sử dụng. **Constant folding/propagation** có thể tính sẵn kết quả hằng; **hoisting/CSE** có thể giảm số lần tính ngay cả khi output được dùng.
- **Một sink ở đúng granularity** giúp bảo vệ output mà không biến kernel thành phép đo I/O hoặc đồng bộ hóa. Trên JVM, trả kết quả từ `@Benchmark` hoặc dùng `Blackhole.consume` trong JMH thường thích hợp hơn một vòng `volatile` tự viết.
- **Có output không có nghĩa không còn tính hằng.** Input phải phụ thuộc dữ liệu runtime, có kích thước và phân bố đại diện; JIT vẫn được phép tối ưu hợp lệ.
- **Tính đúng độc lập với chống DCE.** Một checksum sum có thể pass dù các giá trị theo từng entity bị tráo; cần so theo ID, golden examples và property tests.
- **AoS, SoA, ECS, batching và SIMD** chỉ được so khi giải cùng bài toán, cùng kiểu số/đơn vị và cùng phạm vi đọc/ghi; những tối ưu compiler hợp lệ không nên bị vô hiệu hóa bằng công việc nhân tạo.
- **Kernel-only và end-to-end bổ sung nhau.** Chuyển layout, cấp phát, GC, copy, synchronization và I/O có thể quyết định lợi ích thật.
- **Warm-up, fork/process, nhiều mẫu và thống kê** giúp diễn giải kết quả nhưng không sửa benchmark sai ngữ nghĩa.
- **Nếu thấy tăng tốc bất thường**, kiểm tra output, input, scope, semantic equality và khi cần cả profiler/mã đã biên dịch trước khi công bố.

**Câu hỏi chốt:** Khi một phiên bản SoA hoặc SIMD được báo nhanh hơn AoS rất nhiều, bạn có thể chỉ ra **kết quả của mọi phép tính cần thiết vẫn được quan sát, input không bị rút thành hằng số, hai bên làm cùng công việc và chi phí toàn pipeline đã được đo riêng** hay không?


