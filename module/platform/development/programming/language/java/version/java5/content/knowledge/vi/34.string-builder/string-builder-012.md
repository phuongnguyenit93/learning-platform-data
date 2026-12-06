# Chi phí nối chuỗi trong vòng lặp và cách đo phù hợp

Nối chuỗi bằng toán tử `+` rất dễ đọc khi ghép một số ít thành phần cố định. Nhưng khi tích lũy kết quả qua nhiều vòng lặp, biểu thức như `result += part` thường phải tạo chuỗi kết quả mới và sao chép phần nội dung đã có ở mỗi lần lặp. Tổng lượng dữ liệu bị sao chép có thể tăng theo bình phương số phần tử.

`StringBuilder` là API mutable có từ Java 5, giải quyết kiểu tích lũy này bằng một vùng đệm có thể mở rộng: mỗi phần tử được append vào cuối, vùng đệm chỉ cần mở rộng khi capacity không đủ, rồi ứng dụng chuyển kết quả sang `String` một lần ở cuối. Tuy vậy, không nên thay mọi phép nối `+` bằng builder. Các biểu thức nối ngắn, cố định thường đã được compiler/runtime tối ưu tốt.

Muốn chọn đúng cách viết, cần hiểu chi phí theo kích thước dữ liệu và đo bằng benchmark có kiểm soát. Với microbenchmark Java, `JMH` là công cụ phù hợp hơn một vòng lặp tự viết quanh `System.nanoTime()`.

## 1. Chi phí của phép nối trong vòng lặp

Xét ví dụ tích lũy tên từ một mảng:

```java
String result = "";
for (String part : parts) {
    result += part;
}
```

Mỗi vòng lặp tạo ra giá trị mới từ toàn bộ `result` hiện tại và `part`. Chuỗi cũ là immutable nên không thể mở rộng tại chỗ. Nếu có N phần tử với độ dài trung bình M ký tự, lượng ký tự phải xử lý có thể xấp xỉ:

\[
M(1 + 2 + \ldots + N)
= M\frac{N(N+1)}{2}
= O(MN^2)
\]

Đây là mô hình chi phí để hiểu xu hướng, không phải số byte cấp phát chính xác cho mọi JDK. Độ dài từng phần tử, cách biểu diễn chuỗi, tối ưu của JIT và việc cấp phát object ảnh hưởng số đo thực tế.

Ví dụ với 5 phần tử:

```text
Vòng 1: ""          + "A"  -> "A"
Vòng 2: "A"         + "BB" -> "ABB"
Vòng 3: "ABB"       + "C"  -> "ABBC"
Vòng 4: "ABBC"      + "DD" -> "ABBCDD"
Vòng 5: "ABBCDD"    + "E"  -> "ABBCDDE"
```

Ở mỗi vòng, phần prefix đã tích lũy phải được đưa vào kết quả mới. Khi N tăng, tổng prefix được xử lý tăng nhanh hơn tổng số ký tự đầu vào.

## 2. Vì sao StringBuilder phù hợp với tích lũy?

`StringBuilder` giữ nội dung trong vùng đệm mutable. `append()` thêm dữ liệu vào cuối; nếu vùng đệm còn đủ chỗ, không cần tạo một chuỗi tích lũy mới ở mỗi vòng. Khi vượt capacity, builder mở rộng vùng đệm rồi tiếp tục:

```java
StringBuilder builder = new StringBuilder();
for (String part : parts) {
    builder.append(part);
}
String result = builder.toString();
```

Với tổng cộng L ký tự đầu vào, quá trình append thường có chi phí tỷ lệ với L, cộng chi phí của những lần mở rộng và sao chép vùng đệm. Đây là hành vi tăng trưởng khấu hao (amortized): không phải mọi lần append đều có chi phí hằng số tuyệt đối, nhưng tổng chi phí mở rộng được phân bổ trên nhiều lần append.

Nếu biết gần đúng kích thước kết quả, có thể cấp capacity ban đầu:

```java
StringBuilder builder = new StringBuilder(estimatedCharacters);
for (String part : parts) {
    builder.append(part);
}
String result = builder.toString();
```

Việc ước lượng capacity có thể giảm số lần mở rộng và lượng dữ liệu phải sao chép trong lúc tăng vùng đệm. Không cần đoán chính xác tuyệt đối; một ước lượng hợp lý thường đủ. Tránh cấp một vùng đệm quá lớn khi kết quả thường nhỏ, vì điều đó giữ bộ nhớ không cần thiết.

## 3. Không phải mọi phép nối bằng + đều cần StringBuilder

Với biểu thức có số lượng thành phần cố định:

```java
String message = "User " + userId + " has " + count + " tasks";
```

đây thường là cách viết dễ đọc và phù hợp. Compiler có thể kết hợp các phép nối trong một biểu thức thành một lần tạo kết quả; không cần tự viết builder chỉ để thay biểu thức ngắn.

Từ Java 9, javac thường biên dịch phép nối chuỗi qua `invokedynamic` và `StringConcatFactory` theo cơ chế được chuẩn hóa trong JEP 280. Các JDK cũ hơn thường chuyển phép nối thành chuỗi thao tác builder. Cả hai cách đều nhằm tối ưu phép nối trong biểu thức.

Tối ưu biểu thức nối không đồng nghĩa compiler tự chuyển mọi vòng lặp `result += part` thành một builder duy nhất sống qua tất cả vòng lặp. Mỗi lần lặp vẫn tạo giá trị tích lũy mới theo semantics của chuỗi immutable. Vì vậy, khi tích lũy số lượng phần tử không cố định, `StringBuilder` vẫn là lựa chọn rõ ràng.

Quy tắc thực tế:

| Tình huống | Cách viết nên bắt đầu |
| --- | --- |
| Ghép vài giá trị cố định trong một biểu thức | Toán tử `+` |
| Nối nội dung trong vòng lặp | `StringBuilder` |
| Tạo chuỗi theo nhiều nhánh hoặc nhiều bước | `StringBuilder` nếu dễ đọc hơn |
| Nối các phần tử có delimiter | `String.join()` hoặc `StringJoiner` nếu phù hợp |
| Cần format số/ngày theo locale hoặc precision | `Formatter` hoặc API format chuyên dụng |

`String.join()` và `StringJoiner` có từ Java 8. Chúng phù hợp với bài toán nối phần tử có delimiter; không thay thế mọi trường hợp cần điều khiển nội dung từng bước.

## 4. So sánh ba cách tích lũy

Giả sử đầu vào là một mảng String đã có sẵn và cần tạo ra một String chứa tất cả phần tử theo đúng thứ tự:

```java
static String concatenateWithPlus(String[] parts) {
    String result = "";
    for (String part : parts) {
        result += part;
    }
    return result;
}

static String concatenateWithBuilder(String[] parts) {
    StringBuilder result = new StringBuilder();
    for (String part : parts) {
        result.append(part);
    }
    return result.toString();
}

static String concatenateWithCapacity(
        String[] parts, int estimatedCharacters) {
    StringBuilder result =
            new StringBuilder(estimatedCharacters);
    for (String part : parts) {
        result.append(part);
    }
    return result.toString();
}
```

Ba phương thức thực hiện cùng một công việc và giữ nguyên thứ tự. Khi benchmark, cần đảm bảo đầu vào và kết quả tương đương; nếu một phương thức thêm delimiter, lọc phần tử null hoặc format dữ liệu khác phương thức còn lại, kết quả đo không còn là so sánh công bằng.

### 4.1. Capacity nên dựa trên dữ liệu nào?

Có thể tính tổng độ dài đầu vào trước khi tạo builder:

```java
static int totalLength(String[] parts) {
    int total = 0;
    for (String part : parts) {
        int partLength = part == null ? 4 : part.length();
        if (total > Integer.MAX_VALUE - partLength) {
            throw new IllegalArgumentException("Combined text is too large");
        }
        total += partLength;
    }
    return total;
}

static String concatenateWithExactCapacity(String[] parts) {
    StringBuilder result = new StringBuilder(totalLength(parts));
    for (String part : parts) {
        result.append(part);
    }
    return result.toString();
}
```

Hàm tính độ dài tính `null` thành 4 ký tự vì `append(String)` nối chữ `"null"` cho phần tử null. Nó cũng kiểm tra overflow trước khi cộng; code production vẫn nên đặt giới hạn kích thước phù hợp để tránh yêu cầu cấp phát quá lớn. Ngoài ra, lượt duyệt để tính tổng cũng có chi phí. Nếu độ dài đã biết từ schema, metadata hoặc thống kê đáng tin cậy, dùng trực tiếp ước lượng đó có thể rẻ hơn lượt duyệt bổ sung.

Không nhất thiết phải tính chính xác tổng độ dài trước mọi lần nối. Hãy đo cả builder mặc định capacity và builder có capacity ước lượng để biết việc pre-size có ý nghĩa với workload thực tế hay không.

## 5. Chi phí không chỉ là thời gian chạy

Khi so sánh cách nối, cần nhìn ít nhất bốn khía cạnh:

1. **Thời gian CPU:** lượng công việc cần để tạo kết quả.
2. **Allocation rate:** số lượng và tổng dung lượng object được cấp phát.
3. **Garbage collection:** object tạm thời làm tăng áp lực thu gom rác.
4. **Bộ nhớ giữ lại:** capacity dự phòng hoặc kết quả trung gian còn được tham chiếu.

Nối bằng `+` trong vòng lặp thường tạo nhiều String trung gian. Chúng nhanh chóng trở thành rác sau mỗi vòng nhưng vẫn tiêu thụ allocation bandwidth và có thể làm GC hoạt động nhiều hơn. Builder giảm số chuỗi tích lũy trung gian, nhưng vẫn cần vùng đệm, có thể mở rộng, và tạo String kết quả khi gọi `toString()`.

Vì vậy không nên chỉ nhìn một con số nanosecond/op. Với workload lớn, allocation bytes/op và GC rate có thể giải thích vì sao độ trễ tăng khi tải cao.

## 6. Đo microbenchmark bằng JMH

`JMH` (Java Microbenchmark Harness) là framework benchmark dành cho JVM. Nó quản lý warmup, measurement iteration, fork JVM và cơ chế tiêu thụ kết quả để giảm các sai lệch thường gặp khi tự đo.

Tạo benchmark trong một project JMH riêng hoặc dùng cấu hình mẫu chính thức của JMH. Project cần dependency `jmh-core` và annotation processor `jmh-generator-annprocess`; không chỉ thêm import annotation vào một project Java thông thường rồi kỳ vọng benchmark tự chạy.

Ví dụ dưới đây so sánh ba cách nối với cùng một mảng dữ liệu:

```java
import java.util.concurrent.TimeUnit;

import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;
import org.openjdk.jmh.annotations.Mode;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 8)
@Fork(2)
public class StringAccumulationBenchmark {

    @Param({"100", "1000", "10000"})
    public int count;

    private String[] parts;

    @Setup(Level.Trial)
    public void setup() {
        parts = new String[count];
        for (int i = 0; i < count; i++) {
            parts[i] = "record-" + i;
        }
    }

    @Benchmark
    public String plusInLoop() {
        String result = "";
        for (String part : parts) {
            result += part;
        }
        return result;
    }

    @Benchmark
    public String builderDefaultCapacity() {
        StringBuilder result = new StringBuilder();
        for (String part : parts) {
            result.append(part);
        }
        return result.toString();
    }

    @Benchmark
    public String builderEstimatedCapacity() {
        StringBuilder result = new StringBuilder(count * 12);
        for (String part : parts) {
            result.append(part);
        }
        return result.toString();
    }
}
```

Trong ví dụ:

- `@State(Scope.Thread)` tạo state riêng cho mỗi benchmark thread.
- `@Setup(Level.Trial)` tạo input ngoài phần được đo.
- `@Param` chạy nhiều kích thước input để thấy xu hướng khi N tăng.
- Mỗi benchmark trả về String; JMH tiêu thụ giá trị trả về để tránh loại bỏ toàn bộ công việc như dead code.
- Cả ba phương thức xử lý cùng mảng `parts` và tạo cùng nội dung.
- Capacity `count * 12` là ước lượng phù hợp cho dữ liệu `record-N` trong phạm vi tham số này; không phải công thức áp dụng cho mọi dữ liệu.

Để chạy, đóng gói project theo cấu hình JMH rồi dùng benchmark runner do JMH tạo ra. Có thể bật profiler GC của JMH, ví dụ `-prof gc`, để quan sát allocation rate và allocation bytes trên mỗi operation. Ghi lại phiên bản JDK, JMH, CPU, hệ điều hành, heap và cấu hình GC cùng kết quả.

## 7. Đọc kết quả benchmark đúng cách

Không có một con số cố định đúng cho mọi máy. Cần đọc kết quả theo câu hỏi:

- Khi số phần tử tăng từ 100 lên 10.000, thời gian tăng theo xu hướng nào?
- `plusInLoop` có tăng nhanh hơn builder không?
- Pre-size có giảm thời gian hoặc allocation so với builder mặc định không?
- Chênh lệch có đủ lớn để ảnh hưởng ứng dụng thật không?
- Allocation bytes/op và GC có giải thích được chênh lệch latency không?

Với phép nối lặp, dự kiến builder có xu hướng tăng gần tuyến tính theo tổng dữ liệu; `+` lặp lại có thể tăng nhanh hơn do phải xử lý prefix nhiều lần. Kết quả cụ thể còn tùy JDK, kích thước chuỗi, CPU và GC. Không kết luận chỉ từ một lần chạy hoặc một cấu hình N.

Nếu builder có capacity ước lượng nhanh hơn builder mặc định, điều đó cho thấy mở rộng buffer có chi phí trong workload đang đo. Nếu chênh lệch rất nhỏ, việc tính tổng length trước khi append có thể không đáng thêm độ phức tạp.

## 8. Những sai lầm khi tự đo bằng System.nanoTime()

Một đoạn đo đơn giản như sau không đủ để kết luận:

```java
long start = System.nanoTime();
String result = concatenateWithBuilder(parts);
long elapsed = System.nanoTime() - start;
System.out.println(elapsed);
```

`System.nanoTime()` phù hợp để đo thời gian trôi qua trong ứng dụng, nhưng một lần gọi quanh một thao tác nhỏ không phải microbenchmark đáng tin cậy. Các yếu tố gây sai lệch:

- **JIT warmup:** lần chạy đầu có thể bao gồm class loading, interpreter và biên dịch JIT.
- **Dead-code elimination:** nếu kết quả không được sử dụng, JVM có thể loại bỏ một phần công việc.
- **Constant folding/hoisting:** dữ liệu và phép tính quá dễ dự đoán có thể bị tối ưu khác với workload thật.
- **GC:** một lần đo có thể trùng thời điểm GC, lần khác thì không.
- **Nhiễu hệ thống:** process khác, CPU frequency, thermal throttling và scheduler ảnh hưởng kết quả.
- **Quá ít mẫu:** một phép đo không thể hiện độ phân tán hoặc outlier.
- **Benchmark không tương đương:** một cách tính cả tạo input, cách khác chỉ tính nối chuỗi.

Nếu cần đo thời gian một thao tác nghiệp vụ thật trong ứng dụng, `nanoTime()` là công cụ hợp lý để đo elapsed time. Nếu cần so sánh hiệu năng vi mô giữa hai cách triển khai, dùng JMH và thiết kế benchmark đúng.

## 9. Các nguyên tắc thiết kế benchmark

| Nguyên tắc | Cách áp dụng |
| --- | --- |
| Đo cùng công việc | Cùng input, thứ tự, quy tắc null và output |
| Tách setup khỏi measurement | Tạo mảng input trong `@Setup` |
| Warmup | Cho JVM chạy đủ iteration trước khi lấy số đo |
| Fork | Chạy nhiều JVM độc lập để giảm ảnh hưởng trạng thái JVM trước đó |
| Dùng nhiều kích thước | Quan sát xu hướng, không chỉ một N |
| Giữ kết quả có thể quan sát | Trả kết quả hoặc dùng `Blackhole` |
| Đo allocation | Dùng profiler phù hợp, chẳng hạn JMH `-prof gc` |
| Lặp lại có kiểm soát | Tránh chạy cùng lúc workload nặng khác |
| Ghi môi trường | Ghi JDK, CPU, GC, heap, OS và cấu hình benchmark |
| Kiểm tra tính đúng | Xác nhận output các cách là giống nhau trước khi so sánh |

Không thêm vòng lặp lồng bên ngoài chỉ để kéo dài thời gian đo nếu JMH đã đo được một operation đủ dài. Những vòng lặp tự tạo có thể làm JIT tối ưu khác và che mất chi phí của một lần gọi thực tế.

## 10. Đo trong ứng dụng thật bằng profiling

Microbenchmark trả lời một câu hỏi hẹp: một đoạn code có chi phí tương đối thế nào dưới điều kiện đã kiểm soát? Nó không tự chứng minh rằng nối chuỗi là nút thắt trong hệ thống.

Khi ứng dụng có vấn đề latency hoặc allocation:

1. Dùng metrics để xác định endpoint hoặc tác vụ bị ảnh hưởng.
2. Profile CPU và allocation trong workload đại diện.
3. Tìm stack trace tạo nhiều String hoặc mảng ký tự.
4. Xem số lượng object tạm và GC pause/allocation rate.
5. Thay đổi cách nối ở vùng nóng có bằng chứng.
6. Đo lại cùng workload và kiểm tra kết quả đầu ra.

`Java Flight Recorder` (JFR) là công cụ profiling có trong các JDK hiện đại, hữu ích để quan sát allocation, CPU và GC trong ứng dụng chạy thật. JFR phù hợp để tìm nơi phát sinh chi phí; JMH phù hợp để so sánh các phương án nhỏ trong điều kiện kiểm soát.

Không tối ưu một đoạn nối chuỗi chỉ vì nó trông chưa đẹp. Nếu profiling cho thấy thời gian chủ yếu nằm ở I/O, database hoặc xử lý khác, thay builder có thể không làm latency tổng thể thay đổi đáng kể.

## 11. Các lựa chọn khác khi nối tập hợp phần tử

Nếu mục tiêu là nối các phần tử với delimiter, API chuyên biệt có thể diễn đạt ý định tốt hơn:

```java
List<String> names = Arrays.asList("An", "Binh", "Chi");

String joined = String.join(", ", names);
// An, Binh, Chi
```

`String.join()` có từ Java 8 và nhận `Iterable<? extends CharSequence>`. Với delimiter và prefix/suffix:

```java
StringJoiner joiner = new StringJoiner(", ", "[", "]");
joiner.add("An");
joiner.add("Binh");
joiner.add("Chi");

String result = joiner.toString();
// [An, Binh, Chi]
```

`StringJoiner` cũng có từ Java 8. Nếu cần transform từng phần tử trước khi nối trong Stream, `Collectors.joining()` là một lựa chọn; cân nhắc chi phí và độ rõ ràng thay vì dùng Stream chỉ vì có thể.

Các API joining vẫn phải tạo String kết quả cuối cùng. Điểm khác biệt chính là chúng gói sẵn quy tắc delimiter và biểu đạt ý định, không phải loại bỏ mọi chi phí nối chuỗi.

## 12. Khi nào nên pre-size?

Pre-size hữu ích khi:

- Số phần tử hoặc tổng độ dài ước lượng tương đối ổn định.
- Kết quả đủ lớn để nhiều lần mở rộng buffer tạo chi phí đáng kể.
- Kích thước dự phòng không làm tăng bộ nhớ giữ lại quá mức.
- Benchmark hoặc profiling cho thấy pre-size có cải thiện đo được.

Không cần pre-size trong mọi method. Với một chuỗi ngắn, constructor mặc định thường đủ đơn giản. Với output rất lớn nhưng có thể ước lượng từ dữ liệu đầu vào, capacity ban đầu có thể giảm việc mở rộng. Nếu ước lượng thường sai lớn, hãy cân nhắc lại cách tính hoặc giữ builder mặc định.

Capacity đo bằng UTF-16 code unit, cùng đơn vị với `StringBuilder.length()`, không phải số byte UTF-8 và cũng không phải số grapheme mà người dùng nhìn thấy.

## 13. Lỗi thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| Dùng `+=` để tích lũy hàng nghìn phần tử | Lặp lại việc tạo chuỗi kết quả và xử lý prefix | Dùng một `StringBuilder` ngoài vòng lặp |
| Thay mọi `+` bằng builder | Làm code ngắn, cố định trở nên rườm rà | Giữ `+` cho biểu thức nhỏ, rõ |
| Cho rằng Java 9+ loại bỏ chi phí nối trong loop | Tối ưu concat expression không biến tích lũy qua vòng lặp thành một builder dùng chung | Dùng builder khi tích lũy động |
| Pre-size bằng một con số tùy tiện rất lớn | Giữ bộ nhớ dư không cần thiết | Ước lượng theo dữ liệu hoặc đo |
| Tính tổng length trước mà không tính chi phí lượt duyệt | Phần ước lượng có thể đắt hơn lợi ích | So sánh builder mặc định và pre-size |
| Chỉ đo một lần bằng `nanoTime()` | Bị ảnh hưởng warmup, JIT, GC và nhiễu | Dùng JMH cho microbenchmark |
| Không tiêu thụ kết quả benchmark | JVM có thể loại bỏ công việc không quan sát được | Trả kết quả hoặc dùng Blackhole |
| Tạo input trong method benchmark | Đo cả setup thay vì chỉ phép nối | Tạo input ở `@Setup` |
| So sánh hai thuật toán khác output | Kết quả không tương đương | Xác minh output giống nhau |
| Chỉ đo thời gian, bỏ qua allocation | Bỏ lỡ áp lực GC từ String tạm | Dùng profiler allocation/GC |
| Kết luận từ một kích thước input | Không thấy độ phức tạp tăng theo N | Dùng nhiều giá trị `@Param` |
| Microbenchmark cải thiện nhưng ứng dụng không nhanh hơn | Đoạn code có thể không nằm trên đường nóng | Profile workload thật trước và sau |

## 14. Bài tập thực hành

### Bài 1 — Ước lượng độ phức tạp

Một vòng lặp nối N chuỗi, mỗi chuỗi dài trung bình M ký tự, bằng `result += part`. Vì sao lượng dữ liệu prefix phải xử lý có thể tăng theo O(MN²)?

**Đáp án:** vòng thứ k tạo kết quả có độ dài xấp xỉ kM; tổng độ dài các prefix qua N vòng là M(1 + 2 + ... + N), bằng M·N(N+1)/2.

### Bài 2 — Chọn cách nối

Một log line ghép cố định ba giá trị: tên service, request ID và trạng thái. Có cần tạo `StringBuilder` thủ công không?

**Đáp án:** không nhất thiết. Biểu thức `+` ngắn và cố định thường rõ ràng, compiler/runtime hiện đại có thể tối ưu.

### Bài 3 — Tích lũy trong vòng lặp

Một batch có 5.000 phần tử và cần nối tất cả vào một String. Cách triển khai nên bắt đầu là gì?

**Đáp án:** tạo một `StringBuilder` trước vòng lặp, append từng phần tử và gọi `toString()` một lần sau vòng lặp.

### Bài 4 — Pre-size

Bạn đã biết tổng độ dài các phần tử từ metadata đầu vào. Điều đó có thể giúp gì?

**Đáp án:** truyền tổng độ dài làm capacity ban đầu để giảm số lần builder mở rộng. Cần đo để xác nhận lợi ích và cân nhắc chi phí tính tổng nếu phải duyệt dữ liệu thêm lần nữa.

### Bài 5 — JMH setup

Vì sao mảng `parts` nên được tạo trong `@Setup` thay vì bên trong từng benchmark method?

**Đáp án:** để phần measurement tập trung vào cách nối, không cộng thêm chi phí tạo dữ liệu đầu vào vào một phương án hoặc tất cả phương án ngoài ý muốn.

### Bài 6 — Dead-code elimination

Một benchmark nối chuỗi nhưng bỏ kết quả và không quan sát nó. Có rủi ro gì?

**Đáp án:** JVM có thể loại bỏ công việc nếu kết quả không ảnh hưởng hành vi quan sát được. Trả kết quả từ benchmark hoặc dùng `Blackhole` để JMH tiêu thụ kết quả.

### Bài 7 — Phân biệt JMH và profiling

JMH cho thấy builder nhanh hơn `+` trong một test. Điều đó có chứng minh nối chuỗi là bottleneck của production không?

**Đáp án:** không. JMH so sánh đoạn code trong điều kiện kiểm soát; cần profiling workload thật để xác định đoạn nối có nằm trên đường nóng và có ảnh hưởng đáng kể đến latency/allocation hay không.

## Ghi nhớ

- `result += part` trong vòng lặp thường tạo chuỗi tích lũy mới ở mỗi lần lặp; tổng prefix được xử lý có thể tăng theo O(MN²).
- Một `StringBuilder` dùng xuyên suốt vòng lặp thường giảm chi phí tích lũy xuống gần tỷ lệ với tổng số ký tự, cộng chi phí mở rộng buffer và tạo kết quả cuối.
- Giữ toán tử `+` cho biểu thức nối ngắn, cố định; Java 9+ tối ưu concat expression qua `invokedynamic`/`StringConcatFactory`, nhưng điều đó không biến mọi vòng lặp `+=` thành một builder duy nhất.
- Pre-size khi có ước lượng hợp lý và lợi ích được đo; capacity dùng đơn vị UTF-16 code unit.
- Đo cùng input và output, tách setup, warmup, fork và nhiều kích thước dữ liệu; JMH giúp kiểm soát các yếu tố này.
- Dùng kết quả benchmark hoặc `Blackhole` để tránh dead-code elimination; đo allocation/GC bên cạnh thời gian.
- `System.nanoTime()` phù hợp đo elapsed time của thao tác thực, không đủ cho microbenchmark một lần chạy.
- Dùng JFR/profiling để xác định allocation và CPU trong ứng dụng thật; JMH để so sánh các phương án nhỏ.
- Với nối có delimiter, cân nhắc `String.join()`, `StringJoiner` hoặc `Collectors.joining()` khi semantics phù hợp.
