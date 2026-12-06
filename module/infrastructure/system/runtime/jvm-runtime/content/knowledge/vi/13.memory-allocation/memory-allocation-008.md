# Phân biệt loại bỏ đối tượng với giả định mọi đối tượng được chuyển lên stack

## 1. Hiểu đúng nơi lưu trữ object trong Java

Một hiểu lầm phổ biến về Java là: nếu object chỉ được dùng trong một phương thức hoặc chỉ được tham chiếu bởi biến cục bộ, JVM sẽ tự động chuyển object đó lên stack. Cách giải thích này không chính xác.

Trong mô hình thực thi Java thông thường:

- Object và array được cấp phát trên **heap**.
- Mỗi luồng có JVM stack riêng, chứa các frame lời gọi phương thức.
- Frame có các vùng khái niệm như local variables và operand stack. Một local variable có thể chứa primitive value hoặc reference đến object.
- Trong mã đã JIT biên dịch, biến cục bộ có thể nằm trong thanh ghi CPU, được spill ra stack của máy hoặc bị tối ưu bỏ hoàn toàn.

Reference nằm trong local variable không có nghĩa object mà nó trỏ tới nằm trên stack.

```text
JVM stack của thread T                 Java heap
┌──────────────────────────┐           ┌─────────────────────┐
│ Frame: calculate()       │           │ Point object        │
│  local variable p ───────┼──────────>│  x = 10             │
│  operand stack           │           │  y = 20             │
└──────────────────────────┘           └─────────────────────┘
```

Đây là mô hình dễ hình dung khi object còn tồn tại. Khi JIT tối ưu, object có thể không còn được cấp phát vật lý; khi đó cũng không có một object hoàn chỉnh được chuyển từ heap sang stack.

## 2. Cấp phát object bình thường: heap và TLAB

Trong HotSpot, một object mới thường được cấp phát trên Java heap. Đường cấp phát nhanh phổ biến sử dụng **Thread-Local Allocation Buffer (TLAB)**: mỗi luồng có một vùng cấp phát nhỏ nằm bên trong heap. Khi tạo object, JVM có thể tăng con trỏ cấp phát trong TLAB nếu còn đủ chỗ và object đáp ứng điều kiện phù hợp.

TLAB giúp nhiều luồng cấp phát object với ít tranh chấp hơn. Tuy nhiên:

- TLAB là vùng con của Java heap, không phải JVM stack.
- Object được cấp phát trong TLAB vẫn là object trên heap và vẫn thuộc phạm vi quản lý của garbage collector.
- Nếu TLAB không đủ chỗ hoặc không phù hợp, JVM có thể cấp phát theo đường khác trong heap.
- Object có thể tồn tại lâu hơn phương thức đã tạo ra nó nếu còn reference giữ object.

Vì vậy, không nên suy luận rằng “cấp phát nhanh theo luồng” đồng nghĩa với “cấp phát trên stack”.

## 3. Escape analysis: JVM phân tích object có thoát khỏi phạm vi sử dụng không?

**Escape analysis** là kỹ thuật phân tích của compiler để xác định object có thể được quan sát từ bên ngoài một phạm vi thực thi hay không. Nó giúp JVM biết liệu object có cần tồn tại như một object heap đầy đủ hay một số thao tác có thể được tối ưu.

Ví dụ:

```java
class Point {
    int x;
    int y;
}

static int sumCoordinates(int x, int y) {
    Point point = new Point();
    point.x = x;
    point.y = y;
    return point.x + point.y;
}
```

`point` chỉ được dùng bên trong phép tính. Nó không được trả về, lưu vào trường static, gán vào object sống lâu hay chia sẻ với luồng khác. Nếu phương thức trở thành mã nóng và được JIT tối ưu, compiler có thể chứng minh object không thoát khỏi phạm vi cần quan sát.

Trong HotSpot, escape analysis có thể phân loại mức độ thoát của object theo các nhóm nội bộ như:

- **NoEscape:** object không thoát khỏi phạm vi phân tích.
- **ArgEscape:** object có thể được truyền qua lời gọi phương thức hoặc thoát trong phạm vi đối số, nhưng chưa nhất thiết được công bố toàn cục.
- **GlobalEscape:** object có thể được quan sát ngoài phạm vi phân tích, chẳng hạn được lưu vào trạng thái dùng chung.

Đây là cách mô tả khái niệm và phân loại nội bộ của compiler HotSpot, không phải API Java mà ứng dụng có thể truy vấn trực tiếp. Chi tiết phân tích phụ thuộc phiên bản JDK và compiler.

Escape analysis tự nó không có nghĩa JVM đã chuyển object sang stack. Nó cung cấp thông tin để compiler quyết định có thể loại bỏ allocation, thay thế object bằng các giá trị riêng lẻ hoặc áp dụng tối ưu hóa khác hay không.

## 4. Scalar replacement: loại bỏ object thay vì chuyển object lên stack

Khi compiler chứng minh object không cần tồn tại như một thực thể có thể quan sát, nó có thể áp dụng **scalar replacement**. Thay vì tạo một object chứa nhiều field, compiler giữ các giá trị field như những scalar riêng lẻ.

Với ví dụ `Point` ở trên, compiler có thể biến ý tưởng thực thi thành dạng tương đương:

```java
static int sumCoordinatesOptimized(int x, int y) {
    int pointX = x;
    int pointY = y;
    return pointX + pointY;
}
```

Đây là dạng minh họa sau tối ưu, không phải mã Java mà compiler nhất thiết sinh ra. Điểm chính là object `Point` có thể không được cấp phát; các giá trị `x` và `y` được dùng trực tiếp trong phép tính.

Các giá trị scalar có thể được giữ trong thanh ghi CPU, trong vị trí lưu tạm của frame hoặc bị gộp vào biểu thức. Không có yêu cầu rằng chúng phải nằm trong một object trên stack.

```mermaid
flowchart TD
    A[Bytecode: new Point] --> B[Escape analysis]
    B --> C{Object co the thoat?}
    C -->|Khong| D[Compiler co the scalar replace]
    D --> E[Bo allocation va thao tac object khong can thiet]
    E --> F[Gia tri field duoc xu ly rieng]
    C -->|Co| G[Can bao toan object semantics]
    G --> H[Thuong van cap phat object tren heap]
```

Scalar replacement có thể loại bỏ cả header, allocation và một phần công việc liên quan đến object. Đây là cơ chế khác với việc tạo object hoàn chỉnh trong stack memory.

## 5. Ví dụ đối chiếu: object không thoát và object thoát

### 5.1. Object chỉ dùng nội bộ

```java
class Pair {
    int left;
    int right;
}

static int calculate(int a, int b) {
    Pair pair = new Pair();
    pair.left = a;
    pair.right = b;
    return pair.left * 31 + pair.right;
}
```

Object `pair` không được trả về hoặc lưu ra ngoài. Nếu đoạn code đủ nóng và JIT chứng minh các thao tác có thể thay thế, allocation có thể bị loại bỏ.

### 5.2. Object được trả về cho caller

```java
static Pair createPair(int a, int b) {
    Pair pair = new Pair();
    pair.left = a;
    pair.right = b;
    return pair;
}
```

Việc trả object ra ngoài phương thức làm object thoát khỏi phạm vi cục bộ của phương thức đó. Tuy nhiên, điều này không chứng minh object chắc chắn phải tồn tại trong mọi lần chạy. Nếu caller được inline vào cùng vùng mã tối ưu và object chỉ được dùng nội bộ sau đó, compiler có thể phân tích xuyên qua ranh giới lời gọi và vẫn loại bỏ allocation.

Nếu caller lưu object vào trường sống lâu hoặc trả nó tiếp cho bên ngoài, object cần được giữ theo ngữ nghĩa có thể quan sát và thường phải tồn tại trên heap.

### 5.3. Object được công bố ra trạng thái dùng chung

```java
class Registry {
    static volatile Pair lastCreated;

    static void publish(int a, int b) {
        Pair pair = new Pair();
        pair.left = a;
        pair.right = b;
        lastCreated = pair;
    }
}
```

Object được gán vào trường static `volatile`. Một luồng khác có thể đọc `lastCreated`, nên object đã được công bố ra ngoài phạm vi cục bộ. Compiler phải bảo toàn object identity và hành vi chia sẻ mà chương trình có thể quan sát; không thể đơn giản thay object bằng hai biến local rồi bỏ object.

## 6. Điều gì khiến object thoát khỏi phạm vi?

Các tình huống sau thường khiến object không còn là ứng viên dễ loại bỏ:

- Trả reference cho caller hoặc trả qua API bên ngoài phạm vi tối ưu.
- Lưu reference vào trường instance của object sống lâu, trường static hoặc cấu trúc dùng chung.
- Đưa reference vào collection/cache được giữ lại sau khi phương thức kết thúc.
- Công bố reference cho luồng khác qua trường, queue, callback hoặc cơ chế đồng bộ.
- Truyền object đến phương thức mà compiler không thể phân tích đủ để chứng minh không escape.
- Đưa reference qua JNI hoặc API native có thể giữ reference.

Không phải mọi lời gọi phương thức đều làm object escape. JIT có thể inline phương thức, phân tích implementation và chứng minh object không bị giữ lại. Ngược lại, lời gọi qua interface, reflection, native code hoặc dependency chưa được tối ưu có thể hạn chế khả năng phân tích.

### 6.1. Chia sẻ giữa các luồng

Nếu một object được công bố cho luồng khác, object phải tuân theo ngữ nghĩa chia sẻ và đồng bộ hóa của Java. Compiler không thể loại bỏ object nếu thao tác đó làm thay đổi kết quả mà luồng khác có thể quan sát.

Tuy nhiên, “được dùng bởi nhiều luồng” không phải lúc nào cũng đồng nghĩa với escape theo một quy tắc cú pháp đơn giản. Compiler phân tích đường truyền reference và khả năng quan sát thực tế. Với lập trình ứng dụng, nên coi object được công bố qua trạng thái dùng chung là object cần tồn tại và không dựa vào một tối ưu hóa escape analysis để bảo đảm tính đúng đắn.

## 7. Object identity và các thao tác ảnh hưởng đến scalar replacement

Java object có identity. Hai object khác nhau có thể chứa cùng giá trị field nhưng vẫn không phải cùng một object. Một số thao tác làm identity trở nên quan sát được:

- So sánh reference bằng `==`.
- Gọi `System.identityHashCode(object)`.
- Đồng bộ hóa trên object bằng `synchronized (object)`.
- Trả object ra ngoài hoặc lưu reference vào cấu trúc khác.
- Dùng reflection, JNI hoặc API khác có thể quan sát identity/monitor.

Compiler phải bảo toàn kết quả của các thao tác này. Trong một số trường hợp, nó có thể chứng minh identity không thể bị quan sát và vẫn tối ưu; trong trường hợp khác, object phải được materialize thành object thực.

### 7.1. Lock elimination

Nếu object được đồng bộ hóa không thể thoát và không luồng nào khác có thể nhìn thấy monitor của nó, compiler có thể loại bỏ lock/unlock không cần thiết. Đây là **lock elimination**, một tối ưu hóa liên quan đến thông tin escape analysis.

Ví dụ:

```java
static int updateLocalValue(int input) {
    StringBuilder builder = new StringBuilder();
    synchronized (builder) {
        builder.append(input);
        return builder.length();
    }
}
```

Nếu `builder` không thoát và không thể được luồng khác truy cập, lock có thể không cần thiết về mặt quan sát. JIT có thể loại bỏ đồng bộ hóa cùng với allocation nếu các điều kiện tối ưu hóa đáp ứng. Đây là quyết định của compiler, không phải bảo đảm của ngôn ngữ Java.

### 7.2. Identity hash code

`System.identityHashCode()` yêu cầu giá trị hash gắn với identity của object. Nếu object chưa được materialize và identity trở nên quan sát được, runtime phải bảo toàn kết quả đúng. Tùy compiler và tình huống, thao tác này có thể hạn chế scalar replacement hoặc khiến object được materialize khi cần.

Không nên dùng `identityHashCode()` để suy luận vị trí bộ nhớ của object. Giá trị hash không phải địa chỉ object.

## 8. Deoptimization và materialization: object có thể được tái tạo khi cần

JIT có thể loại bỏ object vật lý trong mã tối ưu nhưng vẫn giữ metadata để tái dựng trạng thái Java. Một object đã được scalar replace đôi khi được gọi là **virtual object** trong mô tả compiler: chương trình có thể được diễn giải như thể object tồn tại, dù không có allocation tương ứng trong đường chạy máy hiện tại.

Nếu JVM cần quay về trạng thái có thể diễn giải bằng interpreter hoặc cần cung cấp trạng thái cho một tình huống runtime đặc biệt, nó có thể **deoptimize**. Trong quá trình đó, JVM dùng metadata và các giá trị scalar hiện có để materialize object nếu cần.

Ví dụ khái niệm:

1. JIT loại bỏ allocation `new Point()` và giữ `x`, `y` như scalar values.
2. Một giả định tối ưu không còn đúng hoặc runtime cần trạng thái interpreter-compatible.
3. JVM deoptimize vùng mã liên quan.
4. JVM dựng lại frame Java và có thể tạo object thực từ các scalar values để bảo toàn trạng thái quan sát được.

Deoptimization không có nghĩa mọi object bị loại bỏ sẽ luôn được tái tạo. Nó chỉ xảy ra khi runtime cần trạng thái tương ứng và metadata có thể hỗ trợ việc tái dựng.

## 9. Khi nào tối ưu hóa allocation thực sự xảy ra?

Không phải cứ viết `new` trong một phương thức là allocation sẽ bị loại bỏ. Một số điều kiện thường ảnh hưởng:

- Phương thức hoặc đường chạy phải đủ nóng để được JIT biên dịch tối ưu.
- Compiler phải có đủ thông tin để phân tích đường đi của reference.
- Object không được sử dụng theo cách làm identity hoặc trạng thái của nó quan sát được ngoài phạm vi tối ưu.
- Các lời gọi liên quan có thể cần được inline để compiler nhìn thấy toàn bộ đường truyền object.
- Kích thước và cấu trúc object phải nằm trong khả năng tối ưu của compiler.
- Phiên bản JDK, tiered compilation, compiler và các cờ runtime có thể ảnh hưởng quyết định.

Một lần chạy ngắn có thể chủ yếu dùng interpreter hoặc mã biên dịch chưa đạt mức tối ưu. Vì vậy, kết quả từ vài vòng lặp đầu không đủ để kết luận escape analysis có hoặc không hoạt động.

## 10. Đo lường: allocation đã giảm hay object chỉ còn trên stack?

Không có API Java chuẩn nào cho phép hỏi trực tiếp “object này đã được chuyển lên stack chưa?”. Việc kiểm tra phải dựa trên nhiều loại bằng chứng:

| Công cụ/phương pháp | Có thể cho biết | Không chứng minh được |
|---|---|---|
| JMH benchmark | Allocation rate, throughput và latency dưới workload được kiểm soát | Một object cụ thể đã nằm trên stack |
| JFR allocation events | Loại lớp và vị trí allocation được ghi nhận theo cấu hình | Mọi allocation đã bị loại bỏ hoặc không tồn tại |
| Allocation profiler | Các call site tạo allocation còn quan sát được | Vị trí vật lý của mọi object trong từng thời điểm |
| Heap dump | Object còn sống và được giữ lại tại thời điểm dump | Object tạm thời đã được allocate rồi thu gom hoặc đã bị scalar replace |
| `PrintInlining`/compilation log | Phương thức được biên dịch và quyết định inline trên HotSpot | Tự nó chứng minh allocation cụ thể đã bị loại bỏ |
| JOL | Object layout của object thực được tạo trong JVM đó | Compiler sẽ scalar replace object trong workload khác |

### 10.1. Dùng JMH để đo allocation rate

JMH là framework benchmark Java giúp kiểm soát warm-up, fork, measurement và dead-code elimination. Một benchmark minh họa:

```java
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Fork;
import java.util.concurrent.TimeUnit;

@State(Scope.Thread)
@Warmup(iterations = 5)
@Measurement(iterations = 5)
@Fork(3)
@OutputTimeUnit(TimeUnit.NANOSECONDS)
public class EscapeAnalysisBenchmark {
    static class Pair {
        int left;
        int right;
    }

    @Benchmark
    public int localPair() {
        Pair pair = new Pair();
        pair.left = 10;
        pair.right = 20;
        return pair.left + pair.right;
    }

    @Benchmark
    public Pair returnedPair() {
        Pair pair = new Pair();
        pair.left = 10;
        pair.right = 20;
        return pair;
    }
}
```

Đây là ví dụ để bắt đầu kiểm tra, không phải benchmark hoàn chỉnh cho mọi ứng dụng. `localPair()` có khả năng được scalar replace cao hơn vì object không thoát khỏi phương thức. `returnedPair()` trả object về harness nên allocation thường còn quan sát được. JMH có thể dùng kết quả trả về để tránh dead-code elimination, nhưng cần xem kết quả allocation profiler thay vì chỉ nhìn thời gian.

Chạy JMH với GC profiler (sau khi cấu hình dependency/plugin JMH phù hợp):

```bash
java -jar target/benchmarks.jar EscapeAnalysisBenchmark -prof gc
```

Các chỉ số như `gc.alloc.rate` và `gc.alloc.rate.norm` giúp quan sát lượng allocation trong benchmark. Kết quả phụ thuộc JDK, compiler, fork, workload và môi trường; hãy so sánh nhiều lần chạy có cấu hình giống nhau.

### 10.2. Dùng JFR để xem allocation còn tồn tại

Trên HotSpot có hỗ trợ JFR, có thể ghi recording:

```bash
jcmd 24680 JFR.start name=allocation-check settings=profile duration=60s filename=allocation-check.jfr
```

Mở file `.jfr` bằng Java Mission Control và xem các sự kiện allocation, ví dụ `ObjectAllocationSample`; một số phiên bản/cấu hình còn có các event liên quan đến allocation trong TLAB và ngoài TLAB. Event sampling không ghi mọi allocation và có thể bỏ qua allocation đã bị compiler loại bỏ trước khi tạo object thực.

JFR cho biết allocation thực tế còn được quan sát trong runtime theo cấu hình recording. Nó không cho thấy object đã bị scalar replace như một object nằm trên stack, vì object đó không có allocation vật lý để ghi nhận.

### 10.3. Log JIT trên HotSpot

Có thể xem compilation và inlining bằng:

```bash
java -XX:+UnlockDiagnosticVMOptions -XX:+PrintCompilation -XX:+PrintInlining -jar app.jar
```

Log giúp xác định phương thức có được biên dịch và các lời gọi có được inline hay không. Tuy nhiên, `PrintInlining` không phải báo cáo đầy đủ cho mọi phép loại bỏ allocation. Output thay đổi theo phiên bản HotSpot và có thể rất dài.

Một số build HotSpot có các cờ chẩn đoán nội bộ liên quan đến escape analysis hoặc allocation elimination, nhưng chúng không có sẵn trong mọi bản phân phối, đặc biệt ở product build. Không nên phụ thuộc vào các cờ nội bộ đó như một giao diện ổn định.

## 11. Tắt escape analysis để làm thí nghiệm có kiểm soát

Trên một số HotSpot, có thể chạy cùng benchmark với `-XX:-DoEscapeAnalysis` để quan sát ảnh hưởng của escape analysis:

```bash
java -XX:-DoEscapeAnalysis -jar target/benchmarks.jar EscapeAnalysisBenchmark -prof gc
```

So sánh với lần chạy mặc định, nhưng phải giữ cùng phiên bản JDK, số fork, warm-up, heap và môi trường. Cờ này tác động đến một nhóm tối ưu hóa và có thể ảnh hưởng các đường chạy khác, nên chênh lệch không phải lúc nào cũng chỉ do một allocation cụ thể.

Không dùng việc tắt escape analysis như cấu hình production chỉ để buộc object “nằm trên heap”. Đây là thí nghiệm chẩn đoán, không phải cách điều khiển vị trí object theo hợp đồng Java.

## 12. Vì sao heap dump không chứng minh object đã được chuyển lên stack?

Heap dump chủ yếu mô tả các object đang tồn tại và reachable trong heap tại thời điểm dump. Nó có thể không chứa:

- Object tạm thời đã được tạo rồi thu gom trước khi dump.
- Allocation đã bị JIT loại bỏ bằng scalar replacement.
- Giá trị scalar mà compiler giữ trong thanh ghi hoặc vị trí lưu tạm.
- Trạng thái object ảo chưa được materialize trong mã tối ưu.

Ngược lại, object có trong heap dump chứng minh object tồn tại trong heap tại thời điểm dump, nhưng không cho biết mọi lần chạy của cùng phương thức đều phải cấp phát object đó. JIT có thể chọn đường thực thi khác nhau tùy profile và trạng thái biên dịch.

Khi phân tích allocation, nên kết hợp heap dump (object còn sống), JFR/allocation profiler (allocation được quan sát theo thời gian) và JMH (allocation rate trong workload kiểm soát).

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Biến local chứa object nên object nằm trên stack | Local variable thường giữ reference; object vẫn được cấp phát trên heap nếu còn allocation vật lý |
| Escape analysis chuyển mọi object không escape lên stack | Escape analysis cung cấp thông tin; HotSpot thường dùng scalar replacement để loại bỏ object allocation |
| TLAB là một phần của thread stack | TLAB là vùng cấp phát riêng cho luồng nhưng nằm trong Java heap |
| Object được tạo trong một phương thức luôn bị thu gom khi phương thức kết thúc | Object sống theo reachability, không theo phạm vi cú pháp của phương thức |
| Phương thức trả object luôn ngăn scalar replacement | Inlining có thể cho phép compiler phân tích xuyên qua caller và vẫn loại bỏ allocation |
| Mọi object không escape đều chắc chắn được loại bỏ | JIT chỉ tối ưu khi code đủ nóng và compiler/heuristics hỗ trợ |
| Scalar replacement có nghĩa object hoàn chỉnh nằm trong register hoặc stack | Các field có thể trở thành scalar riêng; không nhất thiết còn một object vật lý |
| Heap dump không thấy object nghĩa là nó đã nằm trên stack | Object có thể chưa từng được allocate, đã bị thu gom hoặc không còn reachable tại thời điểm dump |
| JFR không ghi object nghĩa là object nằm trên stack | Có thể do sampling, cấu hình event hoặc allocation đã bị loại bỏ; không xác định vị trí vật lý |

## 14. Quy trình phân tích allocation trong ứng dụng

1. **Xác định workload:** tìm đường code tạo nhiều object và xác định object có thật sự gây áp lực GC hay không.
2. **Đo baseline:** dùng JFR, allocation profiler hoặc JMH để ghi allocation rate và call site.
3. **Kiểm tra JIT:** xác định phương thức đã nóng và được biên dịch chưa; xem inline decision nếu cần.
4. **Đọc đường truyền reference:** kiểm tra object có được trả về, lưu vào field, đưa vào collection, chia sẻ qua luồng hoặc truyền tới API bên ngoài không.
5. **Tìm cơ hội scalar replacement:** xem object có thể chỉ được dùng nội bộ và các field có thể xử lý riêng không.
6. **So sánh có kiểm soát:** benchmark mặc định và, nếu cần, thử với escape analysis tắt trên HotSpot để đánh giá tác động.
7. **Đo lại trong workload thực:** xác nhận allocation rate, GC activity, CPU và latency sau thay đổi.
8. **Giữ code dễ hiểu:** không thêm object pooling hoặc cấu trúc phức tạp chỉ dựa trên giả định rằng JVM không tối ưu allocation.

## 15. Tự kiểm tra kiến thức

1. Phân biệt JVM stack, Java heap và TLAB.
2. Vì sao reference nằm trong local variable không chứng minh object nằm trên stack?
3. Escape analysis giúp compiler biết điều gì?
4. Scalar replacement khác stack allocation như thế nào?
5. Vì sao HotSpot có thể loại bỏ allocation dù phương thức tạo object trả về object đó cho caller?
6. Các thao tác nào khiến object identity trở nên quan sát được?
7. Lock elimination liên quan gì đến escape analysis?
8. Deoptimization có thể materialize một virtual object trong trường hợp nào?
9. Vì sao heap dump không thể chứng minh object đã được chuyển lên stack?
10. JMH, JFR và JIT compilation log bổ sung cho nhau như thế nào khi điều tra allocation?

## 16. Ghi nhớ

Object Java thường được cấp phát trên heap; reference của nó có thể nằm trong local variable của frame hoặc trong thanh ghi khi JIT tối ưu. Escape analysis giúp compiler xác định object có thoát khỏi phạm vi quan sát hay không. HotSpot có thể dùng scalar replacement để loại bỏ object allocation và xử lý các field như giá trị riêng lẻ. Đây không phải việc chuyển mọi object không escape lên stack. Muốn xác nhận hiệu quả, hãy đo allocation bằng JMH/JFR, kiểm tra JIT và đối chiếu với workload thực tế thay vì suy luận từ vị trí biến local hoặc heap dump đơn lẻ.
