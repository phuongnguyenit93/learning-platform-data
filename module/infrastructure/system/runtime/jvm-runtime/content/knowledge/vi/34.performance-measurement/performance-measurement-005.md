# Tránh loại bỏ mã chết, gộp hằng và kết quả không được sử dụng

Một benchmark Java có thể báo thời gian gần bằng không dù đoạn code bạn định đo nhìn có vẻ tốn nhiều công việc. Nguyên nhân thường là JVM đã chứng minh rằng một phần computation không ảnh hưởng đến kết quả quan sát được, rồi loại bỏ hoặc rút gọn phần đó. Nếu benchmark không sử dụng kết quả, dùng input hằng số hoặc chỉ tạo object không thoát khỏi method, JIT có thể biến workload thành một đoạn code rất nhỏ.

Đây là hành vi tối ưu hợp lệ của Java runtime. JVM phải giữ nguyên hành vi có thể quan sát theo quy tắc ngôn ngữ và Java Memory Model, nhưng không phải giữ nguyên từng câu lệnh trong source. Vì vậy, source code không cho biết chính xác số instruction CPU đã thực thi.

Bài học này giải thích dead-code elimination, dead-store elimination, constant folding, constant propagation, loop optimization và escape analysis; sau đó hướng dẫn thiết kế benchmark sao cho computation thực sự cần đo vẫn có ý nghĩa quan sát được. Trọng tâm là hiểu semantics trước khi thêm Blackhole, volatile hoặc side effect.

Sau bài học, bạn có thể:

- Giải thích vì sao JVM có thể bỏ computation không tạo ra kết quả quan sát được.
- Phân biệt dead-code elimination, dead-store elimination và constant folding.
- Nhận diện constant propagation, loop-invariant code motion và tối ưu vòng lặp.
- Giải thích escape analysis và scalar replacement khi đo allocation.
- Thiết kế benchmark dùng return value hoặc JMH Blackhole đúng cách.
- Tránh input hằng số, loop giả và volatile sink làm sai workload.
- Kiểm tra kết quả bằng JMH, JIT compilation diagnostics, JFR và profiler.

## 1. Vì sao source code không phải là workload thực thi?

Java source được biên dịch thành bytecode. Khi chương trình chạy, JVM có thể diễn giải bytecode, thu thập profile và biên dịch hot methods thành machine code. JIT compiler phân tích luồng điều khiển, dữ liệu và các side effect để tạo code nhanh hơn.

Ví dụ:

~~~java
int result = 20 * 30;
return result;
~~~

Compiler có thể thay toàn bộ phép tính bằng hằng số 600. Hai dòng source không nhất thiết trở thành một phép nhân ở runtime.

Một ví dụ khác:

~~~java
int value = calculate(input);
return 42;
~~~

Nếu `calculate(input)` không có side effect quan sát được và kết quả không được sử dụng, JVM có thể loại bỏ lời gọi. Khi đó benchmark không còn đo computation mà bạn nghĩ đang đo.

### 1.1. Nguyên tắc observable behavior

Compiler được phép thay đổi cách thực thi nếu chương trình vẫn giữ hành vi quan sát được theo các quy tắc Java. Một số hành vi có thể quan sát gồm:

- Giá trị trả về từ method.
- Thay đổi trạng thái bên ngoài method mà caller có thể quan sát.
- I/O và tương tác với hệ thống bên ngoài.
- Hành vi đồng bộ và quan hệ happens-before theo Java Memory Model.
- Exception có thể xảy ra và thứ tự các side effect được bảo đảm.

Ngược lại, một phép tính thuần chỉ tạo giá trị local rồi bỏ đi thường không tạo ra hành vi quan sát được. JVM không có nghĩa vụ thực hiện nó.

### 1.2. Tối ưu hóa không phải lỗi của JVM

Nếu benchmark bỏ qua kết quả, việc JIT loại bỏ computation là đúng. Một benchmark đo code đã bị tối ưu mất không thể dùng để kết luận hiệu năng của source ban đầu.

Mục tiêu là tạo benchmark phản ánh đúng operation cần đo, để computation ảnh hưởng tới kết quả observable mà không thêm overhead giả làm thay đổi bản chất operation.

## 2. Dead-code elimination (DCE)

Dead-code elimination loại bỏ computation hoặc statement mà kết quả không thể ảnh hưởng tới hành vi quan sát được.

Ví dụ:

~~~java
@Benchmark
public void badBenchmark() {
    int result = expensiveCalculation();
}
~~~

Nếu `expensiveCalculation()` chỉ tính một giá trị và không có side effect, biến `result` không được đọc ở đâu. JIT có thể bỏ lời gọi và cả computation bên trong.

Một ví dụ tương tự trong code ứng dụng:

~~~java
void prepareReport(Input input) {
    Report report = buildReport(input);
    // report không được trả về, lưu lại hoặc gửi đi.
}
~~~

Nếu `buildReport` không tạo side effect nào khác, toàn bộ việc xây dựng report có thể trở thành dead code sau inlining và phân tích của JIT.

### 2.1. DCE có thể xảy ra sau inlining

Giả sử:

~~~java
static int calculate(int x) {
    return x * 31 + 7;
}

static void caller(int input) {
    int result = calculate(input);
}
~~~

JIT có thể inline `calculate` vào `caller`, thấy kết quả không được dùng rồi loại bỏ cả phần thân. Không cần có một method call còn nguyên trong machine code để DCE xảy ra.

### 2.2. Cách giữ kết quả có ý nghĩa

Nếu operation trả về một giá trị, cách đơn giản trong JMH là trả trực tiếp giá trị đó từ benchmark method:

~~~java
@Benchmark
public int calculate() {
    return expensiveCalculation();
}
~~~

JMH harness tiêu thụ giá trị trả về theo cơ chế của nó, giúp kết quả không bị xem là dead chỉ vì benchmark method không dùng nó.

Nếu cần giữ nhiều kết quả trong cùng method, có thể dùng JMH `Blackhole`:

~~~java
import org.openjdk.jmh.infra.Blackhole;

@Benchmark
public void calculateSeveral(Blackhole blackhole) {
    blackhole.consume(calculateA());
    blackhole.consume(calculateB());
}
~~~

Không cần thêm Blackhole cho mọi benchmark. Ưu tiên return value nếu một kết quả là đủ và phù hợp với semantics.

## 3. Dead-store elimination (DSE)

Dead-store elimination loại bỏ thao tác ghi vào một vị trí nhớ khi giá trị ghi đó bị ghi đè trước khi có thể được quan sát.

Ví dụ:

~~~java
int value;
value = 10;
value = 20;
return value;
~~~

Giá trị 10 không được đọc trước khi bị thay bằng 20. Compiler có thể loại bỏ lần ghi đầu:

~~~java
int value = 20;
return value;
~~~

### 3.1. Ghi vào object không thoát

~~~java
@Benchmark
public int badObjectBenchmark() {
    Point point = new Point();
    point.x = 10;
    point.y = 20;
    return 0;
}
~~~

Nếu object chỉ được dùng nội bộ và các field không ảnh hưởng tới kết quả trả về, JVM có thể loại bỏ object allocation cùng các lần ghi field. Benchmark này không đo chi phí tạo và khởi tạo `Point` như mong muốn.

### 3.2. Ghi đè nhiều lần

~~~java
int[] values = new int[1];
values[0] = 10;
values[0] = 20;
return values[0];
~~~

Tùy khả năng chứng minh của compiler và việc object có thoát hay không, lần ghi đầu có thể bị loại. Đừng giả định mỗi phép gán source đều tương ứng một memory write thật.

### 3.3. Không nhầm DSE với mọi phép ghi

Một lần ghi vào `volatile` field hoặc một side effect quan sát được có quy tắc khác với local assignment thông thường. Tuy vậy, thêm volatile chỉ để ngăn DSE có thể khiến benchmark đo chi phí volatile access thay vì operation gốc.

## 4. Constant folding

Constant folding là tối ưu hóa tính trước biểu thức có toán hạng là hằng số.

Ví dụ:

~~~java
static final int WIDTH = 640;
static final int HEIGHT = 480;

static int pixelCount() {
    return WIDTH * HEIGHT;
}
~~~

Các field trên là constant variables theo quy tắc Java vì chúng là `static final` primitive được khởi tạo bằng constant expression. Compiler có thể đưa giá trị hằng vào bytecode; JIT cũng có thể rút gọn biểu thức thành 307200.

### 4.1. Constant expression

Ví dụ:

~~~java
int a = 100 + 200;
int b = 1 << 10;
String label = "runtime-" + "jvm";
~~~

Những biểu thức có thể xác định tại compile time có thể được tính trước. Điều này tốt cho ứng dụng nhưng có thể làm benchmark vô nghĩa nếu mục tiêu là đo phép cộng, phép dịch bit hoặc nối chuỗi.

### 4.2. Runtime value và constant propagation

Constant propagation thay thế một biến bằng giá trị đã biết khi compiler chứng minh giá trị đó không đổi trên đường thực thi.

~~~java
int multiplier = 31;
int result = input * multiplier;
~~~

Nếu compiler biết `multiplier` luôn bằng 31 trong vùng code, nó có thể thay biến bằng hằng số. Đây là tối ưu hợp lệ ngay cả khi source không viết literal ở biểu thức.

Dùng field state hoặc parameter được chuẩn bị lúc runtime có thể làm input ít dễ bị constant-fold hơn:

~~~java
@State(Scope.Thread)
public class MultiplyState {
    @Param({"17", "31", "47"})
    public int multiplier;

    @Param({"101", "1009", "10007"})
    public int input;

    @Benchmark
    public int multiply() {
        return input * multiplier;
    }
}
~~~

JMH tạo các trial theo parameter. Tuy nhiên, compiler vẫn có thể tối ưu dựa trên profile và những gì nó chứng minh được trong từng trial. Không nên coi `@Param` là một rào cản tuyệt đối chống mọi constant propagation; hãy thiết kế dataset và operation phù hợp.

## 5. Loop optimization và vòng lặp biến mất

JIT có thể tối ưu vòng lặp theo nhiều cách:

- Loop-invariant code motion: đưa biểu thức không đổi ra ngoài vòng lặp.
- Induction-variable optimization: đơn giản hóa biến đếm và phép tính liên quan.
- Loop unrolling: mở rộng một vòng lặp thành nhiều bản sao thân vòng lặp.
- Vectorization: xử lý nhiều phần tử trong một instruction vector khi phù hợp.
- Range-check elimination: loại bỏ kiểm tra biên khi có thể chứng minh an toàn.
- Dead loop elimination: loại vòng lặp nếu toàn bộ công việc của nó không ảnh hưởng observable behavior.

Ví dụ vòng lặp có thể bị loại:

~~~java
@Benchmark
public void badLoop() {
    long sum = 0;
    for (int i = 0; i < 1_000_000; i++) {
        sum += i;
    }
}
~~~

Biến `sum` không được dùng. Compiler có thể loại cả loop.

Nếu trả kết quả:

~~~java
@Benchmark
public long sumLoop() {
    long sum = 0;
    for (int i = 0; i < 1_000_000; i++) {
        sum += i;
    }
    return sum;
}
~~~

thì kết quả có thể quan sát được. Tuy nhiên, vì giới hạn vòng lặp và phép tính đều rất dễ biết, compiler vẫn có thể rút gọn hoặc vectorize mạnh. Đây là một benchmark về phép tính tổng hằng số, không phải cách đo chung cho một thuật toán với dữ liệu thực.

### 5.1. Loop-invariant code motion

~~~java
for (int i = 0; i < values.length; i++) {
    int limit = values.length * 2;
    if (values[i] < limit) {
        count++;
    }
}
~~~

`values.length * 2` không đổi trong vòng lặp. Compiler có thể tính một lần ngoài loop. Nếu benchmark muốn đo chi phí tính biểu thức đó ở mỗi iteration, source code không bảo đảm điều này.

### 5.2. Không tự tạo loop chỉ để amortize harness overhead

Một vòng lặp lớn trong `@Benchmark` có thể đo batch processing, nhưng không nhất thiết đo latency của một invocation. JIT có thể tối ưu toàn bộ loop như một đơn vị.

Nếu operation production thực sự là batch, hãy benchmark batch và báo score theo batch. Nếu muốn đo một operation riêng, để JMH điều khiển invocation và dùng state/input phù hợp.

## 6. Escape analysis và scalar replacement

Escape analysis là kỹ thuật compiler phân tích object reference có thoát khỏi phạm vi nơi object được tạo hay không. Với object không escape, JVM có thể áp dụng tối ưu hóa như scalar replacement, trong đó object không cần tồn tại như một object heap hoàn chỉnh.

Ví dụ:

~~~java
final class Point {
    int x;
    int y;
}

static int distanceSquared(int x, int y) {
    Point point = new Point();
    point.x = x;
    point.y = y;
    return point.x * point.x + point.y * point.y;
}
~~~

Nếu object không thoát và compiler có thể chứng minh các field chỉ được dùng nội bộ, JVM có thể thay object bằng các giá trị scalar tương đương. Allocation có thể không xảy ra như source gợi ý.

### 6.1. Các mức độ escape

Có thể phân biệt khái niệm:

- **No escape:** reference không rời method/thread context được phân tích; compiler có cơ hội tối ưu mạnh.
- **Arg escape:** reference được truyền tới method khác; compiler phải phân tích method đó hoặc bảo thủ nếu không chứng minh được.
- **Global escape:** reference được lưu vào static field, object bên ngoài hoặc chia sẻ ra phạm vi rộng.

Đây là cách mô tả khái quát. Quyết định tối ưu cụ thể phụ thuộc compiler, inlining, call graph và JDK.

### 6.2. Scalar replacement

Nếu object chỉ chứa một vài field primitive và không cần tồn tại như object độc lập, JIT có thể giữ các field dưới dạng giá trị scalar trong register/stack hoặc biểu diễn tương đương.

Do đó, benchmark kiểu:

~~~java
@Benchmark
public int allocatePoint() {
    Point p = new Point();
    p.x = 10;
    p.y = 20;
    return p.x + p.y;
}
~~~

có thể không đo allocation heap thực tế. Nếu muốn đo chi phí tạo object quan sát được, hãy làm cho object trở thành kết quả của benchmark hoặc tiêu thụ nó bằng JMH Blackhole:

~~~java
@Benchmark
public Point createPoint() {
    Point p = new Point();
    p.x = 10;
    p.y = 20;
    return p;
}
~~~

hoặc:

~~~java
@Benchmark
public void createAndConsume(Blackhole blackhole) {
    Point p = new Point();
    p.x = 10;
    p.y = 20;
    blackhole.consume(p);
}
~~~

Đây là cách giữ object reference có ý nghĩa với harness. Hãy nhớ rằng việc object escape qua Blackhole có thể làm code được tối ưu khác với object chỉ dùng local; đó chính là một phần của operation được đo. Không có cách đo “allocation source-level” độc lập với semantics của chương trình.

## 7. Observable effects và side effects

Một computation có thể được giữ lại vì nó ảnh hưởng tới trạng thái mà code khác quan sát được. Ví dụ:

- Trả kết quả cho caller.
- Ghi vào một collection được giữ lại và đọc sau đó.
- Gửi dữ liệu qua socket hoặc ghi file.
- Cập nhật volatile/atomic state mà thread khác đọc.
- Thực hiện thao tác đồng bộ có semantics được bảo đảm.

Tuy nhiên, thêm side effect vào benchmark để “đánh lừa JIT” có thể thay đổi thứ đang đo.

### 7.1. Trả về kết quả

Với operation trả về một giá trị, ưu tiên:

~~~java
@Benchmark
public long parseAndCalculate() {
    return parseAndCalculate(input);
}
~~~

Đây thường là cách đơn giản nhất để biểu diễn output của operation.

### 7.2. Blackhole

Khi benchmark có nhiều output hoặc operation không có return value phù hợp:

~~~java
@Benchmark
public void processRecords(Blackhole blackhole) {
    blackhole.consume(process(recordA));
    blackhole.consume(process(recordB));
}
~~~

Blackhole là cơ chế của JMH nhằm làm cho kết quả trở nên observable đối với harness và ngăn một số dạng DCE không mong muốn. Nó không bảo đảm rằng mọi instruction trong source sẽ được giữ nguyên; JIT vẫn được phép tối ưu những phần không ảnh hưởng tới output.

### 7.3. Side effect thực của ứng dụng

Nếu operation thật sự là ghi database hoặc gửi HTTP request, side effect đó là một phần của workload. Nhưng microbenchmark cho network/database thường cần thiết kế riêng: server ổn định, dữ liệu được reset, connection được quản lý, latency được đo đúng và tải không bị giới hạn bởi một dependency ngoài mục tiêu.

Không thay side effect thật bằng một phép ghi giả vào biến global rồi kết luận đã đo được chi phí tương đương.

## 8. Vì sao volatile sink thường là giải pháp tệ?

Một mẹo cũ là gán kết quả vào một biến volatile:

~~~java
static volatile long sink;

@Benchmark
public void benchmark() {
    sink = expensiveCalculation();
}
~~~

Phép ghi volatile tạo observable synchronization effect nên có thể ngăn một phần DCE. Nhưng benchmark lúc này còn đo:

- Chi phí volatile write.
- Memory ordering và visibility semantics.
- Cache-line contention nếu nhiều benchmark thread cùng ghi một field.
- Serialization do tất cả thread chia sẻ cùng sink.

Nếu operation ban đầu chỉ là phép tính thuần, volatile sink có thể trở thành bottleneck lớn hơn phép tính.

Trong JMH, return value hoặc Blackhole thường là cách phù hợp hơn. Dùng volatile chỉ khi volatile access thực sự là một phần của behavior cần đo.

## 9. Input phải đại diện và không bị biến thành hằng

Một benchmark có thể vô tình đo hằng số nếu:

- Dữ liệu được khai báo là compile-time constant.
- Method luôn nhận cùng literal và được inline.
- State không thay đổi và compiler chứng minh giá trị ổn định.
- Dataset quá nhỏ, compiler có thể suy luận toàn bộ nội dung.
- Warm-up và measurement có input khác nhau, tạo profile sai.

### 9.1. Dùng @Param

~~~java
@State(Scope.Thread)
public class HashBenchmark {
    @Param({"64", "1024", "16384"})
    public int size;

    private byte[] data;

    @Setup(Level.Trial)
    public void setup() {
        data = new byte[size];
        new java.util.Random(12345).nextBytes(data);
    }

    @Benchmark
    public int hash() {
        return java.util.Arrays.hashCode(data);
    }
}
~~~

Mỗi parameter tạo trial với input size khác nhau. Dataset được tạo ngoài benchmark method để đo hash computation thay vì đo cả khởi tạo dữ liệu.

### 9.2. Input distribution

Nếu operation production nhận nhiều loại input, benchmark nên dùng distribution phù hợp:

- Chuỗi ASCII và Unicode.
- Giá trị nhỏ/lớn.
- Hit/miss trong map.
- Dữ liệu nén được và khó nén.
- Payload có kích thước khác nhau.

Không benchmark chỉ một input dễ nhất rồi suy rộng sang workload thực tế.

### 9.3. Random trong hot path

Gọi `new Random()` hoặc sinh dữ liệu ngẫu nhiên trong mỗi invocation có thể khiến benchmark đo chi phí random generator và allocation. Nếu randomization là một phần của operation thật, đo nó; nếu không, tạo dataset trước và duyệt theo cách có kiểm soát.

## 10. Tránh đo nhầm harness và operation

Benchmark cần xác định chính xác vùng công việc:

| Mục tiêu | Chuẩn bị trước | Đo trong method |
|---|---|---|
| Lookup trong map đã xây dựng | Tạo/populate map | Lookup và xử lý kết quả |
| Tạo object | Không tạo object trước | Allocation và khởi tạo object |
| Parse payload | Chuẩn bị payload byte/string | Parse payload |
| Hash array | Tạo array trước | Tính hash |
| Batch transform | Chuẩn bị batch đầu vào | Toàn bộ batch transform |
| Class loading/startup | Tạo process/thí nghiệm riêng | Startup và class loading |

### 10.1. Logging và timer

Không đặt `System.out.println`, logger hoặc `System.nanoTime()` quanh từng invocation nếu mục tiêu là đo operation rất nhỏ. Chi phí logging, formatting, lock của logger và timer có thể lớn hơn operation.

JMH harness đã đo thời gian theo mode. Nếu cần log trạng thái, thực hiện ở setup/teardown hoặc ngoài vùng đo.

### 10.2. Setup không được thay operation

Nếu muốn đo chi phí tạo object, không tạo object trong `@Setup` rồi chỉ đo getter. Nếu muốn đo getter trên object đã có, tạo object trong setup và ghi rõ operation chỉ là getter.

Một kết quả có ý nghĩa khi người đọc biết chính xác chi phí nào nằm trong score.

## 11. Ví dụ JMH hoàn chỉnh: DCE và Blackhole

Ví dụ sau so sánh một benchmark sai và hai cách giữ output hợp lệ. Không đưa benchmark sai vào báo cáo hiệu năng; nó chỉ để quan sát vì sao output không đáng tin.

~~~java
package com.example;

import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;
import org.openjdk.jmh.infra.Blackhole;

@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
@Warmup(iterations = 5, time = 1)
@Measurement(iterations = 8, time = 1)
@Fork(3)
@State(Scope.Thread)
public class DeadCodeBenchmark {
    @Param({"256", "4096", "65536"})
    public int size;

    private int[] values;

    @Setup(Level.Trial)
    public void setup() {
        values = new int[size];
        for (int i = 0; i < size; i++) {
            values[i] = (i * 17) ^ (i >>> 3);
        }
    }

    private long calculate() {
        long sum = 0;
        for (int value : values) {
            sum += value;
        }
        return sum;
    }

    // Sai mục tiêu: kết quả không được sử dụng.
    @Benchmark
    public void discardedResult() {
        calculate();
    }

    // Hợp lệ: kết quả được trả cho JMH harness.
    @Benchmark
    public long returnedResult() {
        return calculate();
    }

    // Hợp lệ khi benchmark method cần trả void hoặc nhiều kết quả.
    @Benchmark
    public void consumedResult(Blackhole blackhole) {
        blackhole.consume(calculate());
    }
}
~~~

Chạy:

~~~bash
mvn clean package
java -jar target/benchmarks.jar '.*DeadCodeBenchmark.*'
~~~

Không dùng score của `discardedResult` để kết luận hiệu năng `calculate()`. JIT có thể loại computation và method này chỉ minh họa lỗi benchmark. Hai method còn lại biểu diễn output có thể quan sát được.

Lưu ý: trong cùng một class, JMH chạy từng benchmark method theo trial/fork của nó. Để so sánh nghiêm túc, hãy dùng cấu hình giống nhau và kiểm tra raw result; đừng kỳ vọng score của benchmark sai phải luôn bằng 0 vì chi tiết compiler/harness phụ thuộc JDK.

## 12. Kiểm chứng JIT đã làm gì

Không nên chỉ đo score rồi đoán compiler đã tối ưu ra sao. Có thể kết hợp nhiều công cụ để thu bằng chứng.

### 12.1. PrintCompilation và PrintInlining

Trên HotSpot, các diagnostic options sau có thể giúp xem method được biên dịch và inlining:

~~~bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation -XX:+PrintInlining -jar target/benchmarks.jar '.*HashBenchmark.*'
~~~

Output có thể rất lớn và thay đổi theo JDK. Dùng để quan sát, không dùng cùng run này làm performance baseline vì logging/compiler diagnostics tạo overhead.

### 12.2. Unified logging

Một số HotSpot JDK hỗ trợ unified logging cho compiler:

~~~bash
java -Xlog:help
~~~

Từ danh sách tag của runtime, chọn tag compiler phù hợp, ví dụ:

~~~bash
java -Xlog:jit+compilation=debug -jar target/benchmarks.jar '.*HashBenchmark.*'
~~~

Tag và mức log cụ thể phụ thuộc JDK build. Kiểm tra `-Xlog:help` trước khi dùng.

### 12.3. JFR compilation events

Java Flight Recorder có thể ghi các sự kiện liên quan tới compilation, execution samples, allocation và GC. Dùng recording để đối chiếu thời điểm method được biên dịch với warm-up/measurement.

JFR cho biết hoạt động runtime theo thời gian; nó không tự chứng minh một computation đã bị DCE. Cần kết hợp stack, compiler diagnostics hoặc assembly khi cần xác minh code sinh ra.

### 12.4. Assembly và perfasm

Để xem machine code:

- JMH profiler `perfasm` có thể hiển thị assembly trên môi trường được hỗ trợ.
- Cần Linux perf và khả năng truy cập performance counters phù hợp.
- Một số setup cần hsdis để disassemble code.
- Output phụ thuộc CPU, JDK, compiler tier và flags.

~~~bash
java -jar target/benchmarks.jar '.*HashBenchmark.*' -prof perfasm
~~~

Nếu profiler không khả dụng, đừng suy đoán assembly từ bytecode. `javap -c` hiển thị bytecode, không phải machine code sau JIT.

### 12.5. JITWatch

JITWatch có thể phân tích HotSpot compilation logs và giúp xem inlining/compilation decisions. Dùng nó để hiểu tại sao method được inline hoặc tại sao một code path được biên dịch. Công cụ này bổ trợ phân tích, không thay thế phép đo đúng.

## 13. Thí nghiệm: DCE, constant folding và input runtime

Thực hiện các bước sau trong project JMH:

### Bước 1: Tạo benchmark bỏ kết quả

Tạo method gọi một computation thuần rồi bỏ kết quả. Chạy thử và ghi score. Không xem score đó là thời gian thật của computation.

### Bước 2: Trả kết quả

Thay method thành trả về giá trị computation. Chạy lại cùng cấu hình warm-up, measurement và forks.

### Bước 3: Thử constant input

Viết một benchmark chỉ tính biểu thức từ literal. Quan sát compiler có thể rút gọn code. Không dùng kết quả đó để đánh giá phép tính trên input thực.

### Bước 4: Dùng @Param và dataset

Đưa size/input vào state, tạo dataset ở Trial setup và dùng cùng distribution trong warm-up/measurement. Trả kết quả hoặc consume bằng Blackhole.

### Bước 5: So sánh profiler

Chạy baseline không profiler, sau đó chạy riêng `-prof gc` hoặc profiler CPU phù hợp. So sánh allocation/GC và stack với score.

### Bước 6: Xem compiler diagnostics

Chạy một lần riêng với PrintCompilation/PrintInlining hoặc JFR. Không dùng kết quả của run có diagnostics làm baseline.

## 14. Phân tích kết quả thí nghiệm

| Quan sát | Cách diễn giải |
|---|---|
| Benchmark bỏ kết quả nhanh bất thường | Có thể computation đã bị DCE hoặc rút gọn |
| Return value có score ổn định hơn | Kết quả đã trở thành observable đối với harness |
| Input literal cho score gần như không đổi theo size | Có thể workload không thực sự phụ thuộc size |
| Dataset runtime làm score thay đổi theo input size | Có thể benchmark đang đo operation thực tế hơn |
| Allocation benchmark báo bytes/op gần 0 | Có thể allocation đã được scalar-replace hoặc object không escape |
| Blackhole consume làm score tăng | Chi phí harness/consume có thể đáng kể; so sánh với return value |
| Volatile sink làm score xấu đi khi nhiều thread | Có thể volatile write và cache-line contention chi phối |
| JFR cho thấy compilation trong measurement | Warm-up có thể chưa đủ hoặc workload thay đổi code path |

Không có một dấu hiệu đơn lẻ nào chứng minh DCE. Hãy đối chiếu benchmark code, output semantics, JIT diagnostics và profiler.

## 15. Cẩn thận với benchmark allocation

Đo allocation khó hơn việc đếm `new` trong source. JIT có thể:

- Inline constructor.
- Chứng minh object không escape.
- Thay object bằng scalar values.
- Loại field writes không được quan sát.
- Eliminate allocation nếu object không ảnh hưởng output.

Nếu mục tiêu là đo allocation thật:

1. Xác định object có được trả về hoặc tiêu thụ không.
2. Dùng JMH Blackhole hoặc return value khi phù hợp.
3. Kiểm tra `-prof gc` và bytes/op.
4. Đảm bảo benchmark không giữ toàn bộ object mãi mãi nếu mục tiêu là allocation ngắn hạn.
5. So sánh với workload thực có object lifetime tương đương.

Không dùng `System.gc()` trong mỗi invocation. Explicit GC làm thay đổi workload và không bảo đảm collection xảy ra đúng lúc.

## 16. Cẩn thận với benchmark synchronization

Thêm synchronization có thể khiến code trở nên observable, nhưng cũng thay đổi semantics và chi phí:

- `synchronized` có monitor enter/exit.
- `volatile` có memory-ordering semantics.
- `AtomicLong` có atomic read-modify-write.
- Lock dùng chung có thể tạo contention.

Không dùng các thao tác này chỉ để giữ computation sống nếu operation cần đo không có chúng. Nếu mục tiêu là đo synchronization, hãy benchmark synchronization như một workload riêng và cấu hình state sharing đúng.

Ví dụ đo atomic increment có chủ đích:

~~~java
@State(Scope.Benchmark)
public class AtomicCounterBenchmark {
    private final java.util.concurrent.atomic.AtomicLong counter =
            new java.util.concurrent.atomic.AtomicLong();

    @Benchmark
    public long increment() {
        return counter.incrementAndGet();
    }
}
~~~

Với nhiều benchmark threads, tất cả cùng truy cập một counter. Score phản ánh atomic contention và cache coherence, không chỉ chi phí phép cộng.

## 17. Những kỹ thuật chống tối ưu không nên lạm dụng

| Kỹ thuật | Vấn đề |
|---|---|
| Ghi kết quả vào volatile static field | Thêm volatile cost và có thể tạo contention |
| Gọi `System.out.println` | Đo logging, formatting và I/O |
| Gọi `Thread.sleep` để kéo dài benchmark | Đo scheduler/timer wait thay vì operation |
| Tạo random input trong mỗi invocation | Đo thêm random generator và allocation |
| Dùng reflection để ngăn inline | Làm thay đổi call path và overhead |
| Dùng `@CompilerControl(DONT_INLINE)` không có lý do | Ép compiler tránh tối ưu vốn có thể xảy ra trong ứng dụng |
| Tạo một mảng khổng lồ chỉ để tránh constant folding | Đổi workload thành memory bandwidth/cache benchmark |
| Dùng `-f 0` để giữ state | Làm benchmark phụ thuộc trạng thái JVM hiện tại |
| Thêm side effect giả | Đo side effect giả thay vì operation mục tiêu |

Các công cụ như `@CompilerControl` có thể hữu ích trong thí nghiệm compiler có chủ đích, nhưng không phải giải pháp mặc định để sửa benchmark sai.

## 18. Quy trình thiết kế benchmark an toàn trước tối ưu hóa

1. Xác định operation và output semantics.
2. Chọn input/runtime state đại diện.
3. Tạo dữ liệu ở setup nếu chi phí tạo dữ liệu nằm ngoài operation.
4. Để benchmark method trả kết quả hoặc dùng Blackhole cho nhiều output.
5. Kiểm tra object lifetime nếu đo allocation.
6. Chọn state scope và số thread theo contention cần đo.
7. Cấu hình warm-up, measurement và fork.
8. Chạy baseline không profiler.
9. Kiểm tra allocation/GC bằng `-prof gc` khi liên quan.
10. Dùng JFR/JIT diagnostics/assembly trong run riêng để hiểu compiler.
11. Lưu JDK, flags, command line và raw output.
12. Xác minh kết quả bằng component benchmark hoặc load test nếu cần kết luận về service.

## 19. Checklist trước khi tin vào microbenchmark

- [ ] Kết quả computation có được return hoặc consume không?
- [ ] Có biến local nào được ghi nhưng không đọc?
- [ ] Có object nào chỉ được tạo rồi bỏ, không escape?
- [ ] Có hằng số compile-time trong đường code cần đo?
- [ ] Input có thực sự đại diện và ảnh hưởng đến kết quả?
- [ ] Loop có đang đo batch hay một operation?
- [ ] Có side effect giả làm thay đổi semantics?
- [ ] Có volatile/static sink tạo contention?
- [ ] Setup/teardown có nằm ngoài operation đúng mục tiêu?
- [ ] Warm-up có dùng input distribution tương đương measurement?
- [ ] Có nhiều fork và iteration phù hợp?
- [ ] Có kiểm tra bytes/op khi đo allocation?
- [ ] Có phân biệt JMH score với end-to-end latency?
- [ ] Compiler diagnostics/profilers có được chạy riêng khỏi baseline?
- [ ] Kết luận có giới hạn trong workload và môi trường đã đo?

## Ghi nhớ

JIT không bảo toàn từng câu lệnh source; nó bảo toàn hành vi có thể quan sát. Dead-code elimination bỏ computation không ảnh hưởng kết quả; dead-store elimination bỏ lần ghi bị ghi đè trước khi được quan sát; constant folding và constant propagation tính trước biểu thức có giá trị đã biết. Loop optimization có thể rút gọn hoặc loại vòng lặp; escape analysis và scalar replacement có thể khiến object trong source không trở thành allocation heap thực tế.

Khi benchmark, hãy làm output có ý nghĩa: trả về kết quả hoặc dùng JMH Blackhole cho nhiều output. Dùng input/state runtime đại diện, kiểm tra object lifetime và không thêm volatile sink, logging hay side effect giả nếu chúng không thuộc operation. Dùng JMH warm-up, measurement và fork; kiểm tra allocation bằng profiler và xem JIT diagnostics trong run riêng. Một score chỉ có giá trị khi benchmark thực sự đo operation bạn định đo.
